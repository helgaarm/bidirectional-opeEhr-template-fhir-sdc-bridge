#!/usr/bin/env python3
"""Run the locked R4 validator on fixed synthetic SDC runtime fixtures, offline."""
import argparse
from collections import Counter
from decimal import Decimal, InvalidOperation
import json
import os
from pathlib import Path
import re
import runpy
import shutil
import subprocess
import sys
import tarfile
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[3]
DATA = ROOT / "examples/sdc"
INSTANCE = runpy.run_path(str(ROOT / "validation/instances/fhir/check.py"))
FORMATS = runpy.run_path(str(ROOT / "formats/validation/validate.py"))
HL7 = FORMATS["BASE"]
read = INSTANCE["read"]
decode = INSTANCE["decode"]
require = HL7["require"]
digest = HL7["digest"]
QR = INSTANCE["QR"]
R4 = "4.0.1"
STU3, STU4 = "3.0.0", "4.0.0"
SD = HL7["BASE"]
EXT = "Questionnaire.item[0].extension[0]"
BUNDLES = {"observations": ["Observation"] * 3, "statements": ["MedicationStatement", "Condition"]}
SEPARATOR = re.compile(r"[\s,]*")
COLON = re.compile(r"\s*:\s*")


def select(cache, folder, package, names):
    """Load only named resources from a hash-verified local archive."""
    name = FORMATS["filename"](package)
    source = cache / name
    require(source.is_file() and not source.is_symlink(), "Missing or unsafe package")
    archive = Path(shutil.copyfile(source, folder / name))
    require(HL7["file_digest"](archive) == package["sha256"], "Package hash mismatch")
    hashes = {}
    with tarfile.open(archive, "r:gz") as tar:
        for filename in names:
            member = tar.getmember("package/" + filename)
            require(member.isfile() and member.size <= HL7["LIMIT"], "Invalid package member")
            with tar.extractfile(member) as stream:
                raw = stream.read()
            resource = decode(raw)
            kind = filename.split("-", 1)[0]
            require(resource["resourceType"] == kind and resource["version"] == package["version"],
                    "Wrong definition type or release")
            if kind == "StructureDefinition":
                require(resource["fhirVersion"] == R4 and resource["type"] == "Extension",
                        "Expected an R4 extension")
            (folder / "definitions" / filename).write_bytes(raw)
            hashes[filename] = digest(raw)
    return {**package, "definitions": hashes}


def prepare(cache, folder, version):
    FORMATS["prepare"](cache, folder, FORMATS["packages"](R4), None)
    (folder / "definitions").mkdir()
    extensions = ["launchContext", "initialExpression", "calculatedExpression",
                  "enableWhenExpression", "observationExtract"]
    terms = ["launchContext"]
    if version == STU4:
        extensions += ["definitionExtract", "definitionExtractValue"]
        terms += ["observation-extract-relationship"]
    names = ["StructureDefinition-sdc-questionnaire-" + stem + ".json" for stem in extensions]
    names += [kind + "-" + stem + ".json" for stem in terms for kind in ("CodeSystem", "ValueSet")]
    packages = [select(cache, folder, FORMATS["SDC"][version], names)]
    if version == STU4:
        # The R4 artifact-versionAlgorithm extension binds to this later vocabulary.
        # No R5 resource definitions, profiles or package cache are installed.
        r5 = next(p for p in FORMATS["NEW"]["packages"] if p["name"] == "hl7.fhir.r5.core")
        packages.append(select(cache, folder, r5, ["CodeSystem-version-algorithm.json",
                                                   "ValueSet-version-algorithm.json"]))
    return packages


def child(raw, key):
    """Slice a member out of valid JSON without rewriting numeric tokens or strings."""
    obj = decode(raw)
    require((isinstance(obj, dict) and key in obj) or
            (isinstance(obj, list) and isinstance(key, int) and 0 <= key < len(obj)),
            "Missing fixture member")
    text = raw.decode("utf-8")
    decoder = json.JSONDecoder(parse_float=Decimal)
    pos = text.index("{" if isinstance(obj, dict) else "[") + 1
    for index in range(len(obj)):
        pos = SEPARATOR.match(text, pos).end()
        if isinstance(obj, dict):
            field, pos = decoder.raw_decode(text, pos)
            pos = COLON.match(text, pos).end()
        else:
            field = index
        _, end = decoder.raw_decode(text, pos)
        if field == key:
            return text[pos:end].encode("utf-8")
        pos = end
    raise SystemExit("Missing fixture member")


def check_bundle(raw, types):
    bundle = decode(raw)
    require(bundle["resourceType"] == "Bundle" and bundle["type"] == "transaction"
            and isinstance(bundle["entry"], list) and len(bundle["entry"]) == len(types),
            "Expected the complete transaction")
    entries = child(raw, "entry")
    for index, kind in enumerate(types):
        entry = bundle["entry"][index]
        require(entry["resource"]["resourceType"] == kind and entry["request"]["method"] == "POST"
                and entry["request"]["url"] == kind, "Unexpected transaction resource or request")
        yield child(child(entries, index), "resource")


def controls(version, response):
    # Run these directly through HL7, bypassing local checks on the positive fixtures.
    bad = decode(response)
    bad["questionnaire"] = bad["questionnaire"].split("|")[0] + "|9.9.9"
    yield "wrong-version", bad, [("Questionnaire_QR_Q_NotFound", QR)]
    bad = decode(response)
    bad["item"] = [{"linkId": "packets", "answer": [{"valueString": "x"}]}]
    yield "wrong-answer", bad, [
        ("Questionnaire_QR_Item_WrongType", QR + ".item[0].answer[0].value.ofType(string)")]
    bad = decode(response)
    bad["item"].append({"linkId": "combined", "answer": [{"valueBoolean": False}]})
    yield "answer-before-enabled", bad, [("Questionnaire_QR_Item_NotEnabled2", QR + ".item[2]")]

    def probe(stem, **value):
        ext = {"url": FORMATS["SDC_URL"] + stem, **value}
        return {"resourceType": "Questionnaire", "status": "draft", "item": [
            {"linkId": "probe", "text": "Probe", "type": "integer", "extension": [ext]}]}

    wrong = probe("calculatedExpression", valueString="1")
    string = EXT + ".value.ofType(string)"
    yield "calculation-as-string", wrong, [
        ("Extension_EXT_Type", EXT), ("Validation_VAL_Profile_Minimum", string),
        (SD + "Expression#exp-1", string)]
    if version == STU3:
        yield "stu4-code-on-stu3", probe("observationExtract", valueCode="independent"), [
            ("Extension_EXT_Type", EXT), ("Type_Specific_Checks_DT_Boolean_Value", EXT + ".value.ofType(code)")]
    else:
        yield "extract-as-string", probe("observationExtract", valueString="independent"), [
            ("Extension_EXT_Type", EXT), ("Validation_VAL_Profile_NoType", EXT)]
        for stem, part in [("definitionExtract", {"url": "fullUrl", "valueString": "example"}),
                           ("definitionExtractValue", {"url": "fixed-value", "valueBoolean": True})]:
            yield stem + "-missing-definition", probe(stem, extension=[part]), [
                ("Validation_VAL_Profile_Minimum_SLICE", EXT)]

    def transaction(kind, **fields):
        entry = {"fullUrl": "urn:uuid:00000000-1111-4222-8333-444444444444",
                 "resource": {"resourceType": kind, **fields},
                 "request": {"method": "POST", "url": kind}}
        return {"resourceType": "Bundle", "type": "transaction", "entry": [entry]}

    bad = transaction("Patient", active=False)
    bad["entry"][0].pop("request")
    yield "missing-request", bad, [(SD + "Bundle#bdl-3", "Bundle")]
    missing = [("Observation", "code", {
        "status": "final", "subject": {"reference": "Patient/probe"},
        "performer": [{"reference": "Practitioner/probe"}], "effectiveDateTime": "2026-01-02"})]
    if version == STU4:
        missing.extend([
            ("Condition", "subject", {"code": {"text": "Probe"}}),
            ("MedicationStatement", "medication", {"status": "active", "subject": {"reference": "Patient/probe"}})
        ])
    for kind, field, fields in missing:
        yield kind + "-missing-" + field, transaction(kind, **fields), [
            ("Validation_VAL_Profile_Minimum", "Bundle.entry[0].resource/*" + kind + "/null*/")]


def stage(folder, version):
    records, ig, urls = {}, ["-ig", "definitions"], set()

    def add(name, raw, *, parent=None, expected=None):
        filename = name + ".json"
        require(filename not in records and len(records) < 32 and len(raw) <= HL7["LIMIT"],
                "Invalid fixture set")
        (folder / filename).write_bytes(raw)
        record = {"case": name, "kind": "negative" if expected else "fixture",
                  "validatedBytesSha256": digest(raw)}
        if parent:
            record["containerSha256"] = digest(parent)
        if expected:
            record["expectedErrors"] = [{"id": code, "expression": path} for code, path in expected]
        records[filename] = record

    def form(key, raw, parent=None):
        q = decode(raw)
        require(q["resourceType"] == "Questionnaire" and q["url"] and q["version"] and
                q["url"] not in urls and "|" not in q["url"] and "|" not in q["version"],
                "Expected a unique versioned form")
        urls.add(q["url"])
        add(key + "-questionnaire", raw, parent=parent)
        ig.extend(["-ig", key + "-questionnaire.json"])
        return q["url"] + "|" + q["version"]

    def linked(key, raw, canonical, status, parent=None):
        INSTANCE["check_link"](raw, False, canonical)
        require(decode(raw)["status"] == status, "Unexpected response status")
        add(key, raw, parent=parent)

    suffix = "-stu3" if version == STU3 else ""
    for key in ("expressions", "observations", "statements"):
        if key == "statements" and version == STU3:
            continue
        request = read(DATA / key / ("request" + suffix + ".json"))
        require(decode(request)["sdcVersion"] == version, "Wrong SDC release")
        canonical = form(key, child(request, "questionnaire"), request)
        response = child(request, "response")
        status = "in-progress" if key == "expressions" else "completed"
        linked(key + "-input", response, canonical, status, request)
        if key == "expressions":
            launch = child(child(request, "launch"), "patient")
            require(decode(launch)["resourceType"] == "Patient", "Missing launch patient")
            add(key + "-launch", launch, parent=request)
            linked(key + "-output", read(DATA / key / "resource.json"), canonical, status)
            expression_response = response
        else:
            bundle = read(DATA / key / ("resource" + suffix + ".json"))
            resources = list(check_bundle(bundle, BUNDLES[key]))
            add(key + "-transaction", bundle)
            for index, raw in enumerate(resources):
                add(key + "-" + BUNDLES[key][index] + "-" + str(index + 1), raw, parent=bundle)

    if version == STU4:
        for key, path in INSTANCE["FORMS"].items():
            canonical = form(key, read(path))
            linked(key + "-prefilled", read(DATA / "population" / key / "resource.json"),
                   canonical, "in-progress")
    for name, probe, expected in controls(version, expression_response):
        raw = json.dumps(probe, allow_nan=False, separators=(",", ":")).encode()
        add(name, raw, expected=expected)
    return records, ig


WARNINGS = {
    SD + "DomainResource#dom-6": "dom-6",
    "Error_validating_code_running_without_terminology_services": "offline-code",
    "TERMINOLOGY_TX_WARNING": "terminology",
    "UNKNOWN_CODESYSTEM_VERSION_NONE": "unknown-code-system-version",
    "VALUESET_VALUE_MISMATCH_DEFAULT": "default-version-mismatch",
}
INFORMATION = {"MSG_DRAFT": "draft", "REFERENCE_REF_REL_UNSOLVEABLE": "unresolved-relative-reference"}


def collect(result, records):
    require(result["resourceType"] == "Bundle" and result["type"] == "collection", "Invalid result")
    pending = set(records)
    for entry in result["entry"]:
        outcome = entry["resource"]
        require(outcome["resourceType"] == "OperationOutcome" and outcome["issue"], "Invalid outcome")
        name = HL7["extension"](outcome, "operationoutcome-file", "valueString")
        require(name in pending, "Duplicate or unexpected outcome")
        pending.remove(name)
        record = records[name]
        target = Counter((e["id"], e["expression"]) for e in record.get("expectedErrors", []))
        counts, errors = Counter(), Counter()
        for issue in outcome["issue"]:
            severity = issue["severity"]
            code = HL7["extension"](issue, "operationoutcome-message-id", "valueCode")
            require(severity in ("error", "fatal", "warning", "information"), "Invalid severity")
            category = "other"
            if severity == "error":
                paths = issue.get("expression", [])
                key = (code, paths[0] if len(paths) == 1 else None)
                errors[key] += 1
                if key in target:
                    category = code
            elif severity == "warning":
                category = WARNINGS.get(code, "other")
            elif severity == "information":
                category = INFORMATION.get(code, "other")
            counts[severity + "/" + category] += 1
        # Do not emit untrusted text, interpolated IDs or paths.
        passed = errors == target and not any(k.endswith("/other") for k in counts)
        record.update(matchedExpectation=passed, messages=dict(sorted(counts.items())))
    require(not pending, "Missing outcome")


def totals(records, kind):
    counts = {"cases": 0, "fatal": 0, "error": 0, "warning": 0, "information": 0}
    for case in records.values():
        if case["kind"] == kind:
            counts["cases"] += 1
            for category, count in case["messages"].items():
                counts[category.split("/", 1)[0]] += count
    return counts


def run(cache, version):
    with TemporaryDirectory() as tmp:
        folder = Path(tmp)
        records, ig = stage(folder, version)
        packages = prepare(cache, folder, version)
        subprocess.run(["java", "-Xmx2g", f"-Duser.home={folder}", f"-Djava.io.tmpdir={folder}",
                        "-Duser.language=en", "-Duser.country=US", "-Djavax.xml.accessExternalDTD=",
                        "-Djavax.xml.accessExternalSchema=", "-jar", HL7["JAR"], "-version", R4,
                        "-tx", "n/a", "-no-http-access", "-allow-example-urls", "true",
                        *ig, "-questionnaire", "required", "-output", "results.json", *records],
                       cwd=folder, check=True, timeout=180,
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        collect(decode(read(folder / "results.json")), records)
    return {"sdcVersion": version, "selectedResources": packages,
            "fixtures": totals(records, "fixture"), "controls": totals(records, "negative"),
            "cases": list(records.values())}


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--cache", type=Path, default=os.environ.get("POC_CACHE", ".cache/hl7"))
    cache = cli.parse_args().cache
    runs = [run(cache, version) for version in (STU3, STU4)]
    report = {**HL7["PIN"], "lockSha256": HL7["file_digest"](HL7["LOCK"]),
              "formatsLockSha256": HL7["file_digest"](FORMATS["LOCK"]), "fhir": R4, "http": False,
              "terminologyServer": False, "allowExampleUrls": True, "questionnaire": "required",
              "runs": runs}
    print(json.dumps(report, indent=2))
    return 0 if all(case["matchedExpectation"] for r in runs for case in r["cases"]) else 1


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (OSError, ValueError, TypeError, LookupError, AttributeError, InvalidOperation, RecursionError,
            tarfile.TarError, subprocess.SubprocessError):
        sys.exit("HL7 validation failed. Check the trusted synthetic fixtures, toolchain and cache.")
