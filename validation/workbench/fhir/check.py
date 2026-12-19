#!/usr/bin/env python3
"""Check the workbench's synthetic R4 projection and preview exports offline."""
import argparse
from decimal import InvalidOperation
import json
import os
from pathlib import Path
import runpy
import subprocess
import sys
import tarfile
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
RUNNER = runpy.run_path(str(ROOT / "validation/sdc/fhir/check.py"))
RUNNER["INFORMATION"]["Questionnaire_QR_Q_None"] = "unlinked-response"
HL7 = RUNNER["HL7"]
read, decode, child = RUNNER["read"], RUNNER["decode"], RUNNER["child"]
require, digest = HL7["require"], HL7["digest"]
SD, QR = HL7["BASE"], RUNNER["QR"]
TEMPLATE = ROOT / "web/examples/vital-signs.json"
MEASUREMENTS = ROOT / "examples/data/measurements/questionnaire.json"


def convert():
    """Use the existing build of the same converter called by the local workbench."""
    cp = subprocess.check_output([sys.executable, "scripts/core.py", "classpath"], cwd=ROOT,
                                 stderr=subprocess.DEVNULL, timeout=30, text=True).strip()
    classes = str(ROOT / ".cache/core/classes") + os.pathsep + cp
    return subprocess.check_output(["java", "-Xmx256m", "-cp", classes, "org.openehr.bridge.Main",
                                    "convert", TEMPLATE, "extended", "2026-12-18"],
                                   cwd=ROOT, stderr=subprocess.DEVNULL, timeout=90)


def stage(folder, envelope, unlinked, linked):
    records = {}

    def add(name, raw, kind="fixture", error=None):
        filename = name + ".json"
        require(filename not in records and len(raw) <= HL7["LIMIT"], "Invalid case")
        (folder / filename).write_bytes(raw)
        record = {"case": name, "kind": kind, "validatedBytesSha256": digest(raw)}
        if error:
            record["expectedErrors"] = [{"id": error[0], "expression": error[1]}]
        records[filename] = record
        return record

    # Slice the actual export. Never assign it a canonical URL for the validator.
    source = digest(read(TEMPLATE))
    projection = child(envelope, "questionnaire")
    report = decode(envelope)["report"]
    require(report.get("operationOutcome") == decode(read(ROOT / "contracts/conversion-warning.json")),
            "Unexpected conversion warning")
    q = decode(projection)
    require(report["status"] == "review" and report["mode"] == "extended"
            and report["source"]["version"] == "2.3" and report["source"]["sha256"] == source
            and report["target"]["version"] == "4.0.1" and report["target"]["sha256"] == digest(projection)
            and q["resourceType"] == "Questionnaire" and "url" not in q and "version" not in q,
            "Unexpected Web Template conversion")
    add("vitals-questionnaire", projection).update(sourceSha256=source, containerSha256=digest(envelope))
    draft = decode(unlinked)
    require(draft["resourceType"] == QR and draft["status"] == "in-progress" and "questionnaire" not in draft
            and draft["item"][0]["linkId"] == q["item"][0]["linkId"], "Expected the unlinked preview")
    add("vitals-response", unlinked)

    original = read(MEASUREMENTS)
    form = decode(original)
    require(form["resourceType"] == "Questionnaire" and form["url"] and form["version"]
            and decode(linked)["status"] == "in-progress", "Expected the measurements preview")
    RUNNER["INSTANCE"]["check_link"](linked, False, form["url"] + "|" + form["version"])
    add("measurements-questionnaire", original)
    add("measurements-response", linked)

    # Controls bypass the local checks. Change only the targeted bytes in each response.
    parent = q["item"][0]
    parent["item"][0]["linkId"] = parent["linkId"]
    add("duplicate-link", json.dumps(q, allow_nan=False, separators=(",", ":")).encode(),
        "negative", (SD + "Questionnaire#que-2", "Questionnaire"))

    group = child(child(unlinked, "item"), 0)
    require("item" in decode(group) and "answer" not in decode(group), "Expected a group")
    mixed = b'{"answer":[{"valueBoolean":false}],' + group[1:]
    add("answer-and-items", unlinked.replace(group, mixed, 1),
        "negative", (SD + "QuestionnaireResponse#qrs-1", QR + ".item[0]"))

    token = child(group, "linkId")
    add("unlinked-unknown-group", unlinked.replace(token, b'"unknown-group"', 1), "limit-probe")

    reading = child(child(linked, "item"), 0)
    height = child(child(reading, "item"), 0)
    answer = child(child(height, "answer"), 0)
    require("valueQuantity" in decode(answer), "Expected a Quantity")
    add("quantity-as-boolean", linked.replace(answer, b'{"valueBoolean":false}', 1), "negative",
        ("Questionnaire_QR_Item_WrongType", QR + ".item[0].item[0].answer[0].value.ofType(boolean)"))
    return records


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--cache", type=Path, default=os.environ.get("POC_CACHE", ".cache/hl7"))
    cache = cli.parse_args().cache
    with TemporaryDirectory() as tmp:
        folder = Path(tmp)
        records = stage(folder, convert(), read(HERE / "vitals-response.json"),
                        read(HERE / "measurements-response.json"))
        HL7["prepare"](cache, folder, False)
        subprocess.run(["java", "-Xmx2g", f"-Duser.home={folder}", f"-Djava.io.tmpdir={folder}",
                        "-Duser.language=en", "-Duser.country=US", "-Djavax.xml.accessExternalDTD=",
                        "-Djavax.xml.accessExternalSchema=", "-jar", HL7["JAR"], "-version", "4.0.1",
                        "-tx", "n/a", "-no-http-access", "-allow-example-urls", "true",
                        "-ig", "measurements-questionnaire.json", "-questionnaire", "check",
                        "-output", "results.json", *records], cwd=folder, check=True, timeout=180,
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        RUNNER["collect"](decode(read(folder / "results.json")), records)
    report = {**HL7["PIN"], "lockSha256": HL7["file_digest"](HL7["LOCK"]), "fhir": "4.0.1",
              "http": False, "terminologyServer": False, "allowExampleUrls": True,
              "questionnaire": "check", "fixtures": RUNNER["totals"](records, "fixture"),
              "controls": RUNNER["totals"](records, "negative"),
              "limitProbes": RUNNER["totals"](records, "limit-probe"),
              "cases": list(records.values())}
    print(json.dumps(report, indent=2))
    return 0 if all(case["matchedExpectation"] for case in records.values()) else 1


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (OSError, ValueError, TypeError, LookupError, AttributeError, InvalidOperation,
            RecursionError, tarfile.TarError, subprocess.SubprocessError):
        sys.exit("HL7 validation failed. Check the synthetic fixtures, core build and caches.")
