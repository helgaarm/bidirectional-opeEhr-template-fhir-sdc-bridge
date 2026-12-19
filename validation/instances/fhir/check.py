#!/usr/bin/env python3
"""Check the two local synthetic R4 Questionnaires and their responses with the pinned HL7 CLI."""
import argparse
from collections import Counter
from copy import deepcopy
from decimal import Decimal, InvalidOperation
import json
import os
from pathlib import Path
import runpy
import stat
import subprocess
import sys
import tarfile
from tempfile import TemporaryDirectory
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[3]
HL7 = runpy.run_path(str(ROOT / "scripts/validate-questionnaires.py"))
require = HL7["require"]
DATA = ROOT / "examples/data"
FORMS = {
    "medicines": ROOT / "examples/reverse/inputs/medication-intake.json",
    "measurements": DATA / "measurements/questionnaire.json",
}
QR = "QuestionnaireResponse"
NS = "{http://hl7.org/fhir}"


def read(path):
    with os.fdopen(os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK), "rb") as stream:
        require(stat.S_ISREG(os.fstat(stream.fileno()).st_mode), "Expected a regular fixture")
        raw = stream.read(HL7["LIMIT"] + 1)
    require(0 < len(raw) <= HL7["LIMIT"] and b"\0" not in raw, "Invalid fixture size or encoding")
    return raw


def decode(raw):
    return json.loads(raw.decode("utf-8"), object_pairs_hook=HL7["unique_object"],
                      parse_float=Decimal, parse_constant=HL7["unsupported_number"])


def check_link(raw, xml, canonical):
    if xml:
        require(b"<!" not in raw, "Unsupported XML declaration")
        root = ET.fromstring(raw.decode("utf-8"))
        links = root.findall(NS + "questionnaire")
        require(root.tag == NS + QR and len(links) == 1, "Expected a linked XML response")
        ref = links[0].get("value")
    else:
        response = decode(raw)
        require(response["resourceType"] == QR, "Expected a JSON response")
        ref = response["questionnaire"]
    require(ref == canonical, "Expected the exact local Questionnaire URL and version")


def controls(responses):
    """Derive controls only from authored fixtures. Paths below address these particular examples."""
    medicines = decode(responses["medicines-response.json"])
    review = QR + ".item[0]"
    first = review + ".item[0]"

    def compact(obj):
        return json.dumps(obj, allow_nan=False, separators=(",", ":")).encode()

    bad = deepcopy(medicines)
    bad.pop("questionnaire")
    yield "missing-form.json", compact(bad), "Questionnaire_QR_Q_None", QR

    bad = deepcopy(medicines)
    bad["questionnaire"] = bad["questionnaire"].split("|")[0] + "|9.9.9"
    yield "unknown-version.json", compact(bad), "Questionnaire_QR_Q_NotFound", QR

    bad = deepcopy(medicines)
    bad["item"][1]["linkId"] = "no-such-item"
    yield "unknown-item.json", compact(bad), "Questionnaire_QR_Item_NotFound", QR

    bad = deepcopy(medicines)
    bad["item"][0]["item"][2]["item"][0].pop("answer")
    yield "second-name-unanswered.json", compact(bad), "Questionnaire_QR_Item_Missing", review + ".item[2].item[0]"

    bad = deepcopy(medicines)
    items = bad["item"][0]["item"]
    items.insert(0, deepcopy(items[0]))
    yield "duplicate-item.json", compact(bad), "Questionnaire_QR_Item_OnlyOneI", review

    bad = deepcopy(medicines)
    bad["item"][0]["item"][0]["answer"].append({"valueBoolean": False})
    yield "duplicate-answer.json", compact(bad), "Questionnaire_QR_Item_OnlyOneA", first

    # An XML control also verifies that the validator checks both encodings against the form.
    xml = ET.fromstring(responses["measurements-response.xml"])
    quantity = xml.find(".//" + NS + "valueQuantity")
    require(quantity is not None, "Missing quantity control target")
    quantity.clear()
    quantity.tag = NS + "valueBoolean"
    quantity.set("value", "false")
    ET.register_namespace("", "http://hl7.org/fhir")
    wrong_type = first + ".answer[0].value.ofType(boolean)"
    yield "quantity-as-boolean.xml", ET.tostring(xml, encoding="utf-8"), "Questionnaire_QR_Item_WrongType", wrong_type

    # These two probes demonstrate limits of HL7 validation with this local package set.
    medicines["questionnaire"] = medicines["questionnaire"].split("|")[0]
    yield "unversioned.json", compact(medicines), None, None
    # Preserve the exact decimal tokens, including the trailing zero, in the unit probe.
    raw = responses["measurements-response.json"]
    kg = raw.replace(b'"cm"', b'"kg"', 2)
    expected = decode(raw)
    expected["item"][0]["item"][0]["answer"][0]["valueQuantity"].update(unit="kg", code="kg")
    require(kg != raw and decode(kg) == expected, "Unexpected unit probe input")
    yield "different-unit.json", kg, None, None


def stage(folder):
    records, responses, ig = {}, {}, []

    def add(name, raw, kind, error=None, expression=None):
        (folder / name).write_bytes(raw)
        record = {"case": name, "kind": kind, "validatedBytesSha256": HL7["digest"](raw)}
        if error:
            record.update(expectedError=error, expectedExpression=expression)
        records[name] = record

    for key, path in FORMS.items():
        raw = read(path)
        form = decode(raw)
        require(form["resourceType"] == "Questionnaire" and form["url"] and form["version"],
                "Expected a versioned Questionnaire")
        canonical = form["url"] + "|" + form["version"]
        name = key + "-questionnaire.json"
        add(name, raw, "fixture")
        ig.extend(["-ig", name])
        for file in ("response.json", "response.xml", "returned.json"):
            raw = read(DATA / key / file)
            check_link(raw, file.endswith(".xml"), canonical)
            add(key + "-" + file, raw, "fixture")
            if file != "returned.json":
                responses[key + "-" + file] = raw
    for name, raw, error, expression in controls(responses):
        add(name, raw, "negative" if error else "limit-probe", error, expression)
    return records, ig


def collect(result, records):
    # With -output, CLI exit status alone cannot distinguish success from validation errors.
    require(result["resourceType"] == "Bundle" and result["type"] == "collection", "Invalid result")
    pending = set(records)
    for entry in result["entry"]:
        outcome = entry["resource"]
        require(outcome["resourceType"] == "OperationOutcome" and outcome["issue"], "Invalid outcome")
        name = HL7["extension"](outcome, "operationoutcome-file", "valueString")
        require(name in pending, "Duplicate or unexpected outcome")
        pending.remove(name)
        record = records[name]
        expected = record.get("expectedError")
        counts, errors = Counter(), []
        for issue in outcome["issue"]:
            severity = issue["severity"]
            require(severity in ("error", "fatal", "warning", "information"), "Invalid severity")
            code = HL7["extension"](issue, "operationoutcome-message-id", "valueCode")
            # Some CLI IDs contain interpolated text. Never propagate unrecognized values or paths.
            category = {
                HL7["BASE"] + "DomainResource#dom-6": "dom-6",
                "Error_validating_code_running_without_terminology_services": "offline-code-warning",
            }.get(code, "other")
            if code == "TERMINOLOGY_TX_WARNING" and issue.get("expression") == ["Questionnaire.language"]:
                category = "language-terminology-warning"
            if severity in ("error", "fatal"):
                errors.append((severity, code, issue.get("expression")))
                if code == expected:
                    category = expected
            counts[severity + "/" + category] += 1
        target = [("error", expected, [record["expectedExpression"]])] if expected else []
        record.update(matchedExpectation=errors == target, messages=dict(sorted(counts.items())))
    require(not pending, "Missing outcome")


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--cache", type=Path, default=os.environ.get("POC_CACHE", ".cache/hl7"))
    cache = cli.parse_args().cache
    with TemporaryDirectory() as directory:
        folder = Path(directory)
        records, ig = stage(folder)
        HL7["prepare"](cache, folder, False)
        subprocess.run(["java", "-Xmx2g", f"-Duser.home={folder}", f"-Djava.io.tmpdir={folder}",
                        "-Duser.language=en", "-Duser.country=US", "-Djavax.xml.accessExternalDTD=",
                        "-Djavax.xml.accessExternalSchema=", "-jar", HL7["JAR"], "-version", "4.0.1",
                        "-tx", "n/a", "-no-http-access", "-allow-example-urls", "true",
                        *ig, "-questionnaire", "required",
                        "-output", "results.json", *records], cwd=folder, check=True, timeout=180,
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        collect(decode((folder / "results.json").read_bytes()), records)
    report = {**HL7["PIN"], "lockSha256": HL7["file_digest"](HL7["LOCK"]), "fhir": "4.0.1",
              "http": False, "terminologyServer": False, "allowExampleUrls": True,
              "questionnaire": "required", "cases": list(records.values())}
    print(json.dumps(report, indent=2))
    return 0 if all(record["matchedExpectation"] for record in records.values()) else 1


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (OSError, ValueError, LookupError, TypeError, InvalidOperation, RecursionError, ET.ParseError,
            tarfile.TarError, subprocess.SubprocessError):
        sys.exit("HL7 validation failed. Check the trusted synthetic fixtures, toolchain and cache.")
