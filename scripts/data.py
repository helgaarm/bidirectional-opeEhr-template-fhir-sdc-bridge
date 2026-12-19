#!/usr/bin/env python3
"""Cross between two pinned FHIR R4 and openEHR test contracts. Synthetic instances only."""
import argparse
from decimal import Decimal
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import runpy
import stat
import subprocess
import sys
from tempfile import TemporaryDirectory

from jsonschema import Draft202012Validator
from referencing import Registry

ROOT = Path(__file__).resolve().parents[1]
LIB = ROOT / "validation/instances"
CASES = ("medicines", "measurements")
FHIR = ("response", "response-xml")
EHR = ("composition", "flat", "composition-xml")
LIMIT = 256 * 1024
FLAT = runpy.run_path(str(LIB / "flat/adapter.py"))
XML = runpy.run_path(str(LIB / "xml/adapter.py"))
dump = FLAT["dump"]
CACHE = Path(os.environ.get("COMPARISON_CACHE", ROOT.parent / "bridge-comparison-cache"))
M2 = Path(os.environ.get("BRIDGE_M2", ROOT / ".cache/m2"))


class Refused(Exception):
    """Diagnostic code only. No parser or source details cross the CLI boundary."""


def require(condition, code):
    if not condition:
        raise Refused(code)


def digest(data):
    return sha256(data).hexdigest()


def read(path, limit=LIMIT):
    with os.fdopen(os.open(path, os.O_RDONLY | os.O_NONBLOCK | os.O_NOFOLLOW), "rb") as stream:
        require(stat.S_ISREG(os.fstat(stream.fileno()).st_mode), "LOCAL_FILE_REQUIRED")
        data = stream.read(limit + 1)
    require(0 < len(data) <= limit and b"\x00" not in data, "INPUT_SIZE_OR_ENCODING")
    data.decode("utf-8")
    return data


def parse(data):
    def refuse(_):
        raise Refused("INVALID_NUMBER")
    return json.loads(data.decode("utf-8"), object_pairs_hook=FLAT["unique"], parse_float=Decimal, parse_constant=refuse)


def contract(name):
    schema = parse(read(ROOT / "schemas" / ("instance-" + name + ".schema.json")))
    Draft202012Validator.check_schema(schema)
    return Draft202012Validator(schema, registry=Registry())


def inputs(case):
    require(case in CASES, "UNKNOWN_MAPPING")
    folder = ROOT / "examples/data" / case
    if case == "medicines":
        base = ROOT / "examples/reverse"
        pair = (base / "inputs/medication-intake.json", base / "generated-intake.json")
    else:
        pair = (folder / "questionnaire.json", folder / "model.json")
    return (folder / "mapping.json", *pair)


def command(cmd, cwd=ROOT):
    return subprocess.run(cmd, cwd=cwd, stdin=subprocess.DEVNULL, capture_output=True, timeout=90, check=True).stdout


class Runtime:
    """Compile a private core. Load external SDK libraries only for the selected wire codec."""
    def __init__(self, work, cache=CACHE, m2=M2):
        self.work = Path(work).resolve()
        self.cache = cache.resolve()
        require(all(os.pathsep not in str(p) for p in [ROOT, self.work, m2.resolve(), self.cache]), "CLASSPATH")
        deps = command([sys.executable, ROOT / "scripts/core.py", "--m2", m2.resolve(), "classpath"]).decode().strip()
        classes = self.work / "classes"
        command(["java", "-m", "jdk.compiler/com.sun.tools.javac.Main", "-proc:none", "-encoding", "UTF-8",
                 "-source", "21", "-target", "21", "-cp", deps, "-d", classes,
                 *sorted((ROOT / "core/src/main/java").rglob("*.java"))], self.work)
        self.java = ["java", "-Xmx256m", "-XX:+ExitOnOutOfMemoryError", "-cp", str(classes) + os.pathsep + deps,
                     "org.openehr.bridge.Main"]
        self._jars = None
        self.schemas = {name: contract(name) for name in ("context", "mapping", "result")}

    def jars(self):
        if self._jars is None:
            sdk = runpy.run_path(str(LIB / "openehr/validate.py"))
            self._jars = sdk["classpath"](self.cache, False)
        return self._jars

    def core(self, args):
        result = subprocess.run([*self.java, *args], cwd=ROOT, stdin=subprocess.DEVNULL,
                                capture_output=True, timeout=45)
        if result.returncode == 3:
            code = parse(result.stdout)["code"]
            require(re.fullmatch("[A-Z_]{3,60}", code), "INVALID_DIAGNOSTIC")
            raise Refused(code)
        require(result.returncode == 0 and len(result.stdout) <= 4 * LIMIT, "CORE_REFUSED")
        return parse(result.stdout)

    def convert(self, case, source, target, context, date, raw):
        require((source in FHIR and target in EHR) or (source in EHR and target in FHIR), "INVALID_DIRECTION")
        require(0 < len(raw) <= LIMIT and 0 < len(context) <= 4096, "INPUT_LIMIT")
        mapping, questionnaire, model = map(read, inputs(case))
        require(self.schemas["context"].is_valid(parse(context)), "EXECUTION_CONTEXT_REFUSED")
        require(self.schemas["mapping"].is_valid(parse(mapping)), "MAPPING_SHAPE")
        opt = parse(model)["opt"]["xml"].encode("utf-8")
        with TemporaryDirectory(dir=self.work) as temp:
            # Snapshot once. Neither XML nor FLAT inputs can choose the model, classpath or file locations.
            paths = []
            for index, blob in enumerate((mapping, questionnaire, model, context)):
                path = Path(temp) / f"{index}.json"
                path.write_bytes(blob)
                paths.append(path)
            if "composition-xml" in (source, target):
                rmxml = runpy.run_path(str(LIB / "rmxml/adapter.py"))
            if source == "flat":
                header = self.core(["data-header", "composition", *paths])
                decoded = dump(FLAT["from_flat"](self.jars(), opt, raw, header))
            elif source == "response-xml":
                decoded = XML["from_xml"](raw)
            elif source == "composition-xml":
                decoded = rmxml["from_xml"](self.jars(), raw, self.cache)
            else:
                decoded = raw
            src = Path(temp) / "input.json"
            src.write_bytes(decoded)
            direction = "response" if source in FHIR else "composition"
            result = self.core(["clinical-data", direction, *paths, date, src])
            canonical = dump(result["resource"])
            if target == "flat":
                result["resource"] = FLAT["to_flat"](self.jars(), opt, canonical)
                exported = dump(result["resource"])
            elif target.endswith("-xml"):
                if target == "response-xml":
                    exported = XML["to_xml"](canonical)
                    restored = XML["from_xml"](exported)
                else:
                    exported = rmxml["to_xml"](self.jars(), canonical, self.cache)
                    restored = rmxml["from_xml"](self.jars(), exported, self.cache)
                require(dump(parse(restored)) == canonical, "XML_READBACK")
                result["resource"] = exported.decode("utf-8")
            else:
                exported = canonical
        require(0 < len(exported) <= LIMIT, "OUTPUT_LIMIT")
        # Preserve the Java report and both original transport digests. Trace pointers refer to JSON views.
        run = result["report"]
        wire = {"source": {"format": source, "sha256": digest(raw)},
                "target": {"format": target, "sha256": digest(exported)},
                "normalizations": ["JSON_ORDER_AND_WHITESPACE"]}
        if "flat" in (source, target):
            wire["normalizations"].append("FLAT_PATHS_AND_RM_TYPES")
        if source.endswith("-xml") or target.endswith("-xml"):
            wire["normalizations"].append("XML_SERIALIZATION")
        wire["id"] = "wire-" + digest(dump([run["id"], wire]))[:32]
        result["wire"] = wire
        require(self.schemas["result"].is_valid(result), "RESULT_CONTRACT")
        require(len(dump(result)) <= 4 * LIMIT, "RESULT_LIMIT")
        return result, exported

    def replay(self, saved, *args):
        result, exported = self.convert(*args)
        require(dump(result) == saved, "REPLAY_MISMATCH")
        return result, exported


FINDINGS = {
    "DRAFT_EVALUATION_REQUIRES_REVIEW": "The draft EVALUATION stores form answers. A clinical modeller must review its use.",
    "NO_PATIENT_IDENTITY_VERIFICATION": "The bridge cannot verify a patient's identity.",
    "FORM_SEMANTICS_REQUIRE_MAPPING": "Keep the mapping with the data to interpret the original form items.",
    "PARENT_SCOPED_OCCURRENCES_ONLY": "Match each repeated answer within its own parent group.",
    "COMPOSER_AND_EVENT_FROM_CONTEXT": "The execution context supplied the composer and event details.",
    "SUBJECT_AND_AUTHORED_NOT_STORED_IN_COMPOSITION": "Retain the context for the patient reference, completion status and authored time. The Composition lacks these fields.",
    "MATCHING_ITEM_TEXT_NORMALIZED": "The writer omitted labels that exactly matched the Questionnaire.",
    "SUBJECT_AND_AUTHORED_FROM_CONTEXT": "The execution context supplied the patient reference, completion status and authored time.",
    "COMPOSER_AND_EVENT_NOT_STORED_IN_RESPONSE": "Retain the context for the composer and event details. The response lacks these fields.",
    "UNIT_RESTRICTED_BY_MAPPING_ONLY": "Only the mapping restricts height to centimetres.",
    "JSON_ORDER_AND_WHITESPACE": "JSON object order, spacing and escape spelling may change.",
    "FLAT_PATHS_AND_RM_TYPES": "FLAT conversion adjusts context paths and restores RM header fields from the selected model and context.",
    "XML_SERIALIZATION": "XML serialization may change whitespace, namespaces and escape spelling.",
}


def explain(result):
    r, w = result["report"], result["wire"]
    n = r["coverage"]
    lines = ["# Synthetic instance review", "",
             "**Warning.** " + r["operationOutcome"]["issue"][0]["details"]["text"], "",
             f"Run `{w['id']}` on {r['date']} using {r['engineVersion']} and {r['mapping']['id']} {r['mapping']['version']}.",
             f"From {w['source']['format']} to {w['target']['format']}.",
             f"FHIR {r['questionnaire']['fhirVersion']} Questionnaire `{r['questionnaire']['canonical']}`.",
             f"openEHR RM {r['template']['rmVersion']} with {r['template']['format']} OPT `{r['template']['id']}`.",
             f"Mapping SHA-256 `{r['mapping']['sha256']}`.",
             f"Input SHA-256 `{w['source']['sha256']}`.",
             f"Output SHA-256 `{w['target']['sha256']}`.", "",
             "Readback matched the ordered answers and groups.",
             f"Counts include {n['answers']} answers, {n['groups']} group occurrences and "
             f"{n['missingOptional']} absent optional item{'s' if n['missingOptional'] != 1 else ''}.",
             "Review the synthetic context and mapping. Clinical equivalence is unassessed. Independent validation is separate.",
             "", "## Review findings", ""]
    lines.extend("- " + FINDINGS[code] for code in r["warnings"] + w["normalizations"])
    lines.extend(["", "## Answer and group locations in the JSON views", "",
                  "| Link ID | Response | Composition |", "|---|---|---|"])
    for row in result["trace"]:
        lines.append(f"| {row['linkId']} | `{row['responsePointer']}` | `{row['compositionPointer']}` |")
    return ("\n".join(lines) + "\n").encode("utf-8")


class Parser(argparse.ArgumentParser):
    def error(self, message):
        raise Refused("INVALID_OPTIONS")


def main():
    parser = Parser(description=__doc__)
    parser.add_argument("command", choices=["convert", "export", "explain", "verify"])
    parser.add_argument("--case", choices=CASES, required=True)
    parser.add_argument("--from", dest="source", choices=FHIR + EHR, required=True)
    parser.add_argument("--to", dest="target", choices=FHIR + EHR, required=True)
    parser.add_argument("--context", type=Path, required=True)
    parser.add_argument("--date", required=True)
    parser.add_argument("--result", type=Path, help="Exact previously issued result, required for replay")
    parser.add_argument("input", type=Path)
    args = parser.parse_args()
    require((args.command == "convert") == (args.result is None), "INVALID_OPTIONS")
    params = (args.case, args.source, args.target, read(args.context, 4096), args.date, read(args.input))
    with TemporaryDirectory() as work:
        runtime = Runtime(work)
        if args.command == "convert":
            output = dump(runtime.convert(*params)[0])
        else:
            result, exported = runtime.replay(read(args.result, 4 * LIMIT), *params)
            output = {"verify": b'{"replayVerified":true,"clinicalEquivalence":"not-assessed"}',
                      "explain": explain(result), "export": exported}[args.command]
    sys.stdout.buffer.write(output)


if __name__ == "__main__":
    try:
        main()
    except Exception as error:
        code = str(error) if isinstance(error, Refused) else "LOCAL_INPUT_OR_CODEC_REFUSED"
        sys.stdout.buffer.write(dump({"status": "blocked", "code": code}))
        sys.exit(3)
