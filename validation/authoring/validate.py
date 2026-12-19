#!/usr/bin/env python3
"""Check exact synthetic draft exports offline, independently of the authoring code."""
from decimal import InvalidOperation
import json
import os
from pathlib import Path
import runpy
import subprocess
import sys
import tarfile
from tempfile import TemporaryDirectory

from lxml import etree

ROOT = Path(__file__).resolve().parents[2]
FHIR = runpy.run_path(str(ROOT / "validation/sdc/fhir/check.py"))
OPT = runpy.run_path(str(ROOT / "scripts/validate-reverse-opt.py"))
HL7 = FHIR["HL7"]
read, decode, require, digest = (FHIR[k] for k in ("read", "decode", "require", "digest"))
NS = {"": OPT["NS"]}


def stage(folder, forms):
    records = {}
    for index, raw in enumerate(forms):
        form = decode(raw)
        require(form["resourceType"] == "Questionnaire" and form["status"] == "draft"
                and isinstance(form["item"], list) and form["item"], "Expected a draft Questionnaire")
        name = f"form-{index}.json"
        (folder / name).write_bytes(raw)
        records[name] = {"kind": "fixture", "questionnaireSha256": digest(raw)}

        # Append one duplicate without reserializing any existing decimal or string.
        items = FHIR["child"](raw, "item")
        probe = {"linkId": form["item"][0]["linkId"], "type": "boolean", "text": "Probe"}
        altered = raw.replace(items, items[:-1] + b"," + OPT["compact"](probe) + b"]", 1)
        form["item"].append(probe)
        require(decode(altered) == form, "Unexpected duplicate-link control")
        name = f"duplicate-{index}.json"
        (folder / name).write_bytes(altered)
        records[name] = {"kind": "negative", "expectedErrors": [
            {"id": HL7["BASE"] + "Questionnaire#que-2", "expression": "Questionnaire"}]}
    return records


def validate_forms(folder, records):
    HL7["prepare"](Path(os.environ.get("POC_CACHE", ".cache/hl7")), folder, False)
    subprocess.run(["java", "-Xmx2g", f"-Duser.home={folder}", f"-Djava.io.tmpdir={folder}",
                    "-Duser.language=en", "-Duser.country=US", "-Djavax.xml.accessExternalDTD=",
                    "-Djavax.xml.accessExternalSchema=", "-jar", HL7["JAR"], "-version", FHIR["R4"],
                    "-tx", "n/a", "-no-http-access", "-allow-example-urls", "true",
                    "-output", "results.json", *records], cwd=folder, check=True, timeout=180,
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    # The CLI can exit zero with errors. Require exactly one outcome per staged file.
    collect(decode(read(folder / "results.json")), records)


def collect(bundle, records):
    """Accept the validator's exact success marker or the known offline language warning."""
    require(bundle["resourceType"] == "Bundle" and bundle["type"] == "collection", "Invalid outcome bundle")
    pending = set(records)
    ok = {"severity": "information", "code": "informational", "details": {"text": "All OK"}}
    for entry in bundle["entry"]:
        outcome = entry["resource"]
        name = HL7["extension"](outcome, "operationoutcome-file", "valueString")
        require(name in pending and outcome["resourceType"] == "OperationOutcome" and outcome["issue"],
                "Unexpected validator result")
        pending.remove(name)
        record = records[name]
        messages, errors = {}, []
        for issue in outcome["issue"]:
            if outcome["issue"] == [ok]:
                break
            code = HL7["extension"](issue, "operationoutcome-message-id", "valueCode")
            path, = issue["expression"]
            if issue["severity"] == "warning" and code == "TERMINOLOGY_TX_WARNING" and path == "Questionnaire.language":
                key = "warning/offline-language"
            else:
                require(issue["severity"] == "error" and code == HL7["BASE"] + "Questionnaire#que-2",
                        "Unexpected validator issue")
                errors.append({"id": code, "expression": path})
                key = "error/que-2"
            messages[key] = messages.get(key, 0) + 1
        record.update(messages=messages, matchedExpectation=errors == record.get("expectedErrors", []))
    require(not pending, "Missing validator result")


def validate_opt(schema, inspect, xml):
    root = OPT["parse"](xml)
    require(root is not None and schema.validate(root), "OPT failed XSD or XML guard")
    status = root.findall("description/other_details[@id='status']", NS)
    require(root.findtext("description/lifecycle_state", namespaces=NS) == "unmanaged"
            and [node.text for node in status] == ["draft"], "Expected an unmanaged draft OPT")
    result = inspect(xml)
    require(result["status"] == "valid", "OPT failed XMLBeans validation")
    wt = result["webTemplate"]
    require(wt["version"] == "2.3" and wt["templateId"] == root.findtext("template_id/value", namespaces=NS)
            and wt["tree"]["rmType"] == root.findtext("definition/rm_type_name", namespaces=NS) == "COMPOSITION"
            and wt["tree"]["nodeId"] == root.findtext("definition/archetype_id/value", namespaces=NS),
            "Unexpected SDK projection root")

    root.remove(root.find("template_id", NS))
    missing = etree.tostring(root, encoding="UTF-8")
    require(not schema.validate(root) and inspect(missing)["status"] == "invalid",
            "Expected XSD and XMLBeans to reject a missing template ID")
    return {"optSha256": digest(xml), "xsd": "valid", "xmlbeansValidation": "valid",
            "sdkProjection": "2.3", "webTemplateSha256": digest(OPT["compact"](wt)),
            "missingTemplateId": "xsd-invalid+xmlbeans-invalid"}


def validate(paths):
    failure = "input"
    try:
        require(2 <= len(paths) <= 32 and len(paths) % 2 == 0, "Expected 1 to 16 pairs")
        with TemporaryDirectory() as tmp:
            require(os.pathsep not in tmp, "Unsupported temporary directory")
            folder = Path(tmp)
            records = stage(folder, (read(path) for path in paths[::2]))
            failure = "opt-tools"
            cache = Path(os.environ.get("COMPARISON_CACHE", ROOT.parent / "bridge-comparison-cache"))
            schema, jars = OPT["prepare"](cache.resolve(), False)
            inspect = OPT["compile_probe"](tmp, jars)
            failure = "opt"
            cases = [validate_opt(schema, inspect, read(path)) for path in paths[1::2]]
            failure = "hl7"
            validate_forms(folder, records)
    except (OSError, EOFError, ValueError, TypeError, LookupError, AttributeError, InvalidOperation,
            RecursionError, etree.LxmlError, tarfile.TarError, subprocess.SubprocessError, SystemExit):
        # Parser diagnostics, command arguments and file names can contain input text.
        return {"passed": False, "failedStage": failure}
    for index, case in enumerate(cases):
        form, control = records[f"form-{index}.json"], records[f"duplicate-{index}.json"]
        case.update(questionnaireSha256=form["questionnaireSha256"], messages=form["messages"],
                    matchedExpectation=form["matchedExpectation"], duplicateLinkId=control)
    return {"scope": "independent-structure-only", **OPT["tool_versions"](),
            "validator": HL7["PIN"]["validator"], "fhirLockSha256": HL7["file_digest"](HL7["LOCK"]),
            "fhir": FHIR["R4"], "http": False, "terminologyServer": False, "allowExampleUrls": True,
            "questionnaires": FHIR["totals"](records, "fixture"),
            "duplicateLinkControls": FHIR["totals"](records, "negative"),
            "cases": cases, "passed": all(record["matchedExpectation"] for record in records.values())}


if __name__ == "__main__":
    if sys.argv[1:] in (["--help"], ["-h"]):
        print("python3 -IB validation/authoring/validate.py questionnaire.json template.opt [more pairs]")
        sys.exit(0)
    report = validate([Path(arg) for arg in sys.argv[1:]])
    print(json.dumps(report, indent=2))
    sys.exit(0 if report["passed"] else 1)
