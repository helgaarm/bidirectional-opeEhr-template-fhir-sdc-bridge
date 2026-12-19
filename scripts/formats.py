#!/usr/bin/env python3
"""Read local openEHR definitions, project a draft Questionnaire or inspect R4 SDC behaviour."""
import argparse
from datetime import date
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
from referencing import Registry, Resource

ROOT = Path(__file__).resolve().parents[1]
FORMATS = ROOT / "formats"
OPT = runpy.run_path(str(ROOT / "scripts/validate-reverse-opt.py"))
OET = runpy.run_path(str(FORMATS / "oet/reader.py"))
SDC = runpy.run_path(str(FORMATS / "sdc/reader.py"))
POLICY = ROOT / "mappings/openehr/definition-forms.json"
PIN = "b10e9b72be7c57291c0befc4d8f96c089bdfec5ff5239c92c3f0feed70eeb4d8"
REVIEW_POLICY = POLICY.with_name("opt-review.json")
REVIEW_PIN = "009ef3ff950d058b88452f09536aa4c870c12d0e97c446644d373c01c37a023f"
LIMIT = 1024 * 1024
VERSION = "0.1.1"
READERS = {"opt14": "openEHR-OPT", "oet": "openEHR-OET", "adl14": "openEHR-ADL",
           "adl2": "openEHR-ADL", "opt2": "openEHR-OPT"}
TARGETS = ("4.0.1", "4.3.0", "5.0.0")
JAVA = ["java", "-Xmx384m", "-XX:+ExitOnOutOfMemoryError", "-Duser.language=en", "-Duser.country=US",
        "-Djavax.xml.accessExternalDTD=", "-Djavax.xml.accessExternalSchema=", "-Djavax.xml.accessExternalStylesheet="]
JAVAC = ["java", "-m", "jdk.compiler/com.sun.tools.javac.Main", "-proc:none", "-encoding", "UTF-8",
         "-source", "21", "-target", "21"]


def require(condition):
    if not condition:
        raise ValueError("invalid")


def digest(data):
    return sha256(data).hexdigest()


def compact(obj):
    return json.dumps(obj, ensure_ascii=False, separators=(",", ":"), allow_nan=False).encode()


def read_file(path, limit=LIMIT):
    with os.fdopen(os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK), "rb") as stream:
        require(stat.S_ISREG(os.fstat(stream.fileno()).st_mode))
        data = stream.read(limit + 1)
    require(0 < len(data) <= limit and b"\0" not in data)
    data.decode("utf-8", errors="strict")
    return data


def decode(data):
    def reject(_):
        raise ValueError("non-integer")
    return json.loads(data.decode("utf-8"), object_pairs_hook=OPT["unique"],
                      parse_float=reject, parse_constant=reject)


def run(cmd, work, data=b""):
    result = subprocess.run(cmd, cwd=work, input=data, capture_output=True, check=True, timeout=90)
    require(len(result.stdout) <= LIMIT)
    return result.stdout


class Runtime:
    """Compile trusted sources into private directories. Keep the SDK off the core classpath."""
    def __init__(self, work, cache, m2):
        self.work = Path(work).resolve()
        self.cache = cache.resolve()
        require(not self.cache.is_relative_to(ROOT))
        require(all(os.pathsep not in str(p) for p in [ROOT, self.cache, self.work, m2.resolve()]))
        self.sdk = None
        self.policy = read_file(POLICY)
        require(digest(self.policy) == PIN)
        self.warning = read_file(ROOT / "contracts/conversion-warning.json")
        deps = run([sys.executable, ROOT / "scripts/core.py", "--m2", m2.resolve(), "classpath"], ROOT).decode().strip()
        classes = self.work / "core"
        sources = sorted((ROOT / "core/src/main/java").rglob("*.java"))
        run([*JAVAC, "-d", classes, "-cp", deps, *sources, FORMATS / "core/Project.java"], self.work)
        self.java = [*JAVA, "-cp", str(classes) + os.pathsep + deps]
        schema = decode(read_file(ROOT / "schemas/definition-result.schema.json"))
        Draft202012Validator.check_schema(schema)
        canonical = decode(read_file(ROOT / "schemas/canonical-model.schema.json"))
        registry = Registry().with_resource(canonical["$id"], Resource.from_contents(canonical))
        self.contract = Draft202012Validator(schema, registry=registry)

    def tools(self):
        if not self.sdk:
            self.schema, jars = OPT["prepare"](self.cache, False)
            classes = self.work / "sdk"
            sources = sorted((FORMATS / "java").glob("*.java"))
            run([*JAVAC, "-d", classes, "-cp", jars, *sources], self.work)
            self.sdk = [*JAVA, "-cp", str(classes) + os.pathsep + jars]
        return self.sdk

    def source(self, kind, raw, dependency=None, *, opt_review=False):
        require(kind in READERS and (not dependency or kind == "oet"))
        require(type(opt_review) is bool and (not opt_review or kind == "opt14"))
        require(0 < len(raw) <= LIMIT and b"\0" not in raw)
        raw.decode("utf-8")
        if kind == "opt14":
            sdk = self.tools()
            # Fix the interpretation to UTF-8 in both parsers. Only local pinned schemas can be used.
            declaration = raw.removeprefix(b"\xef\xbb\xbf").split(b"?>", 1)[0]
            if declaration.startswith(b"<?xml") and b"encoding" in declaration:
                require(re.search(br"""encoding\s*=\s*['"]utf-8['"]""", declaration, re.I))
            xml = OPT["parse"](raw)
            require(xml is not None and sum(1 for _ in xml.iter()) <= 20000)
            require(self.schema.validate(xml))
            result = decode(run([*sdk, "OptReader", *(["opt-review"] if opt_review else [])], self.work, raw))
        elif kind == "oet":
            adl = self.source("adl14", dependency) if dependency is not None else None
            result = OET["read"](raw, self.cache, dependency=adl)
        else:
            result = decode(run([*self.tools(), "AdlReader", kind], self.work, raw))
        require(set(result) == {"canonical", "losses", "excluded", "blocked"})
        model = result["canonical"]
        sources = model["sources"]
        require(sources[0]["format"] == READERS[kind] and sources[0]["sha256"] == digest(raw))
        if dependency is not None:
            require(len(sources) == 2 and sources[1]["sha256"] == digest(dependency))
        else:
            require(len(sources) == 1)
        require(not model["bindings"] and not model["form"]["items"] and type(result["blocked"]) is bool)
        require(isinstance(result["losses"], list) and isinstance(result["excluded"], list))
        require(len(compact(result)) <= LIMIT)
        return result

    def inspect(self, kind, raw, dependency=None):
        source = self.source(kind, raw, dependency)
        run([*self.java, "Project"], ROOT, compact(source))
        return source

    def sdc(self, raw, release):
        source = self.work / "sdc-input.json"
        with source.open("xb") as out:
            out.write(raw)
        try:
            imported = decode(run([*self.java, "org.openehr.bridge.Main", "inspect-r4", source], ROOT))
            report = SDC["read"](raw, release)
            require(report["sourceSha256"] == imported["model"]["sources"][0]["sha256"])
            report["r4ImportIssues"] = imported["issues"]
            report["storageExcluded"] = sorted(imported["excluded"])
            return report
        finally:
            source.unlink(missing_ok=True)

    def convert(self, kind, raw, target, mode, day, language="", dependency=None, *, opt_review=False):
        require(target in TARGETS and mode in ("strict", "extended") and date.fromisoformat(day).isoformat() == day)
        require(isinstance(language, str) and len(language) <= 64)
        policy, pin = decode(self.policy), PIN
        if opt_review:
            rules = read_file(REVIEW_POLICY)
            require(digest(rules) == REVIEW_PIN)
            policy, pin = decode(rules), REVIEW_PIN
            require(kind == policy["source"] and target == policy["target"] and policy["basePolicySha256"] == PIN)
        read = self.source(kind, raw, dependency, opt_review=opt_review)
        read["blocked"] |= mode == "strict"
        args = ["opt-review"] if opt_review else []
        view = decode(run([*self.java, "Project", target, language, *args], ROOT, compact(read)))
        model, q = view["canonical"], view["questionnaire"]
        require(read["canonical"]["clinical"] == model["clinical"])
        require(not read["blocked"] or q is None)
        losses = read["losses"] + view["losses"]
        if mode == "strict":
            losses.append({"sourceId": model["id"], "property": "semantics", "code": "STRICT_EQUIVALENCE_UNPROVEN",
                           "required": True, "document": "canonical", "pointer": ""})
        items = {i["id"]: i for i in model["form"]["items"]}
        bound = {}
        for binding in model["bindings"]:
            target_id, = binding["targetRefs"]
            item = items[target_id]
            for source_id in binding["sourceRefs"]:
                require(source_id not in bound)
                bound[source_id] = (item, binding)
        nodes = []
        clinical = model["clinical"]["nodes"]
        missing_context = {n["parentId"] for n in clinical if opt_review and n["rmClass"] == "ELEMENT"
                           and n["id"] not in bound and n["occurrences"]["min"] > 0
                           and n.get("existence", {}).get("min") == 1}
        for n in clinical:
            record = {"sourceId": n["id"], "rmClass": n["rmClass"], "pointer": n["sourceRefs"][0]["pointer"],
                      "disposition": "metadata-only"}
            if "path" in n:
                record["path"] = n["path"]
            if n["id"] in bound:
                item, binding = bound[n["id"]]
                if n["rmClass"] == "ELEMENT" and n.get("parentId") in missing_context:
                    losses.append({"sourceId": n["id"], "property": "context", "code": "OPT_OMITTED_SIBLING_OWNER",
                                   "required": True, "document": "canonical", "pointer": "/clinical/nodes/" + str(len(nodes))})
                record.update(disposition="projected", formId=item["id"], linkId=item["linkId"],
                              classification=binding["classification"])
            else:
                if opt_review and n["rmClass"] == "ELEMENT" and n["occurrences"]["min"] > 0:
                    losses.append({"sourceId": n["id"], "property": "occurrences",
                                   "code": "OPT_UNPROJECTED_ELEMENT_OWNER", "required": True,
                                   "document": "canonical", "pointer": "/clinical/nodes/" + str(len(nodes))})
                losses.append({"sourceId": n["id"], "property": "structure", "code": "NO_DIRECT_FORM_ITEM",
                               "required": n.get("occurrences", {}).get("min", 0) > 0, "document": "canonical",
                               "pointer": "/clinical/nodes/" + str(len(nodes))})
            nodes.append(record)
        require(set(bound) <= {r["sourceId"] for r in nodes} and bool(items) == bool(q))
        inputs = [raw] if dependency is None else [raw, dependency]
        # Canonical source fragments and the separate original witnesses never populate the target.
        sources = model["sources"]
        evidence = [{"sourceId": src["id"], "sha256": src["sha256"], "utf8": data.decode("utf-8")}
                    for src, data in zip(sources, inputs, strict=True)]
        params = {"format": kind, "version": target, "language": language, "mode": mode, "date": day}
        if opt_review:
            params["projection"] = policy["id"]
        engine = policy["id"] + "-" + policy["version"]
        identity = compact([engine, pin, params, [s["sha256"] for s in sources]])
        report = {"id": "definition-" + digest(identity)[:32], "engineVersion": engine,
                  "mappingPolicy": {"id": policy["id"], "version": policy["version"], "sha256": pin},
                  "date": day, "source": sources[0], "target": {"format": "FHIR-Questionnaire", "version": target},
                  "mode": mode, "status": "review" if q else "blocked", "canonicalSha256": digest(compact(model)),
                  "coverage": {"structural": {"total": len(nodes), "projected": len(bound),
                                              "metadataOnly": len(nodes) - len(bound), "formItems": len(items)},
                               "semantic": {"status": "not-assessed"}},
                  "losses": losses, "reviewRequired": policy["review"],
                  "validation": {"target": "not-run"}, "conformanceClaims": [],
                  "operationOutcome": decode(self.warning)}
        result = {"schemaVersion": VERSION, "request": params, "canonical": model, "manifest": {"nodes": nodes},
                  "report": report, "evidence": evidence}
        if q:
            report["target"]["sha256"] = digest(compact(q))
            result["questionnaire"] = q
        require(len(compact(result)) <= 4 * LIMIT)
        self.contract.validate(result)
        return result

    def replay(self, kind, raw, saved, dependency=None):
        candidate = decode(saved)
        self.contract.validate(candidate)
        params = candidate["request"]
        expected = self.convert(kind, raw, params["version"], params["mode"], params["date"],
                                params["language"], dependency, opt_review=params.get("projection") == "opt-review")
        # Use canonical JSON comparison to distinguish booleans from 0/1.
        require(json.dumps(candidate, sort_keys=True) == json.dumps(expected, sort_keys=True))
        return expected


def explain(result):
    report = result["report"]
    stats = report["coverage"]["structural"]
    text = ["# Clinical model projection review", "",
            "**Warning.** " + report["operationOutcome"]["issue"][0]["details"]["text"], "",
            f"Run `{report['id']}` on {report['date']} with {report['engineVersion']} and policy {report['mappingPolicy']['version']}.",
            f"Source {result['request']['format']} ({report['source']['version']}) to FHIR {report['target']['version']}.",
            f"Mode {report['mode']}. Result **{report['status']}**.",
            f"Source SHA-256 `{report['source']['sha256']}`.", "",
            f"{stats['projected']} of {stats['total']} clinical nodes contributed to {stats['formItems']} form items.",
            "Semantic equivalence remains unassessed. Validate the target separately and review clinical context,",
            "entry role, units, terms, missingness and repetition before considering reuse.", "",
            "| Clinical index | RM class | Disposition |", "|---:|---|---|"]
    for i, row in enumerate(result["manifest"]["nodes"]):
        text.append(f"| {i} | {row['rmClass']} | {row['disposition']} |")
    text += ["", "| Diagnostic | Count |", "|---|---:|"]
    from collections import Counter
    if result["request"].get("projection") == "opt-review":
        text[4:4] = ["**Review only.** Links identify constraints in these exact bytes. "
                     "Do not use this draft to collect data or infer an action, timing or workflow.",
                     "Fixed names supply presentation text. Inspect the scoped terms, quantity limits, "
                     "repeated paths and omitted owners in the accompanying graph.", ""]
    for code, count in sorted(Counter(l["code"] for l in report["losses"]).items()):
        text.append(f"| {code} | {count} |")
    return ("\n".join(text) + "\n").encode()


class PrivateParser(argparse.ArgumentParser):
    def error(self, message):
        # argparse includes user-supplied tokens in diagnostics by default.
        raise ValueError("invalid arguments")


def main():
    parser = PrivateParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--cache", type=Path, default=os.environ.get("COMPARISON_CACHE", ROOT.parent / "bridge-comparison-cache"))
    parser.add_argument("--m2", type=Path, default=os.environ.get("BRIDGE_M2", ROOT / ".cache/m2"))
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("prepare", help="Acquire only the pinned schema, SDK and core dependencies")
    sdc = commands.add_parser("sdc")
    sdc.add_argument("release", choices=SDC["RELEASES"])
    sdc.add_argument("source", type=Path)
    for command in ("inspect", "convert", "verify", "export", "explain"):
        sub = commands.add_parser(command, allow_abbrev=False)
        sub.add_argument("kind", choices=READERS)
        sub.add_argument("source", type=Path)
        sub.add_argument("--dependency", type=Path, help="Single ADL 1.4 dependency for OET")
        if command == "convert":
            sub.add_argument("--target", choices=TARGETS, required=True)
            sub.add_argument("--mode", choices=("strict", "extended"), required=True)
            sub.add_argument("--date", required=True)
            sub.add_argument("--language", default="")
            sub.add_argument("--opt-review", action="store_true", help="OPT XML v1 to R4 source-specific review only")
        elif command != "inspect":
            sub.add_argument("result", type=Path)
    args = parser.parse_args()
    if args.command == "prepare":
        run([sys.executable, ROOT / "scripts/core.py", "--m2", args.m2.resolve(), "--fetch", "classpath"], ROOT)
        OPT["prepare"](args.cache.resolve(), True)
        OET["prepare"](args.cache.resolve())
        print("Verified definition reader dependencies.")
        return 0
    source = read_file(args.source)
    dependency = read_file(args.dependency) if getattr(args, "dependency", None) is not None else None
    status = 0
    with TemporaryDirectory() as work:
        runtime = Runtime(work, args.cache, args.m2)
        if args.command == "sdc":
            output = compact(runtime.sdc(source, args.release))
        elif args.command == "inspect":
            output = compact(runtime.inspect(args.kind, source, dependency))
        elif args.command == "convert":
            result = runtime.convert(args.kind, source, args.target, args.mode, args.date, args.language, dependency,
                                     opt_review=args.opt_review)
            output = compact(result)
            if result["report"]["status"] == "blocked":
                status = 3
        else:
            result = runtime.replay(args.kind, source, read_file(args.result, 4 * LIMIT), dependency)
            if args.command == "export":
                output = compact(result["questionnaire"])
            elif args.command == "explain":
                output = explain(result)
            else:
                output = b'{"replayVerified":true,"clinicalEquivalence":"not-assessed"}'
    sys.stdout.buffer.write(output)
    return status


if __name__ == "__main__":
    try:
        status = main()
    except (Exception, SystemExit) as error:
        if isinstance(error, SystemExit) and error.code == 0:
            raise
        sys.exit("Definition request refused. Check release, local files, validation and locked dependencies.")
    sys.exit(status)
