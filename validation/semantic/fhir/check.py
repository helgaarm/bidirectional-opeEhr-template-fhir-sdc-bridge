#!/usr/bin/env python3
"""Check fixed synthetic ConceptMap and Questionnaire resources against R4 offline."""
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

ROOT = Path(__file__).resolve().parents[3]
RUNNER = runpy.run_path(str(ROOT / "validation/sdc/fhir/check.py"))
# Extend the private copy of the shared outcome classifier for this resource.
RUNNER["WARNINGS"].update({
    "CONCEPTMAP_GROUP_SOURCE_UNKNOWN": "unknown-source-system",
    "CONCEPTMAP_GROUP_TARGET_UNKNOWN": "unknown-target-system",
})
HL7 = RUNNER["HL7"]
read, decode, require = RUNNER["read"], RUNNER["decode"], RUNNER["require"]
SD = HL7["BASE"]
TARGET = "ConceptMap.group[0].element[0].target[0]"
MAP = ROOT / "examples/semantic/concept-map.json"
FORMS = ROOT / "mappings/openehr"


def controls(raw, demo):
    # Each mutation starts from an independent copy of the submitted fixture.
    for name, value, error in (
        ("missing-equivalence", None, "Validation_VAL_Profile_Minimum"),
        ("narrower-without-comment", "narrower", SD + "ConceptMap#cmd-1"),
        ("changed-equivalence", "wider", None),
    ):
        resource = decode(raw)
        target = resource["group"][0]["element"][0]["target"][0]
        require(target.pop("equivalence") == "equivalent" and "comment" not in target,
                "Unexpected mapping control input")
        if value:
            target["equivalence"] = value
        yield name, resource, (error, TARGET) if error else None

    resource = decode(raw)
    group = resource["group"][0]
    require(group["sourceVersion"] == "v1", "Unexpected source version")
    group["sourceVersion"] = "v2"
    yield "wrong-source-version", resource, None

    form = decode(demo)
    parent = form["item"][0]
    parent["item"][0]["linkId"] = parent["linkId"]
    yield "duplicate-link", form, (SD + "Questionnaire#que-2", "Questionnaire")


def stage(folder):
    records = {}

    def add(name, raw, kind, error=None):
        filename = name + ".json"
        require(filename not in records and len(raw) <= HL7["LIMIT"], "Invalid case")
        (folder / filename).write_bytes(raw)
        case = {"case": name, "kind": kind, "validatedBytesSha256": HL7["digest"](raw)}
        if error:
            case["expectedErrors"] = [{"id": error[0], "expression": error[1]}]
        records[filename] = case

    def fixture(path, expected, *, name=None):
        raw = read(path)
        obj = decode(raw)
        require(obj["resourceType"] == expected and obj["url"] and obj["version"],
                "Expected a versioned resource")
        add(name or path.stem, raw, "fixture")
        return raw

    concept_map = fixture(MAP, "ConceptMap")
    demo = fixture(FORMS / "reuse-demo-questionnaire.json", "Questionnaire")
    fixture(FORMS / "reuse-temperature-questionnaire.json", "Questionnaire")
    fixture(ROOT / "examples/semantic/history/questionnaire.json", "Questionnaire", name="history-questionnaire")
    for name, probe, error in controls(concept_map, demo):
        raw = json.dumps(probe, allow_nan=False, separators=(",", ":")).encode()
        add(name, raw, "negative" if error else "limit-probe", error)
    return records


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--cache", type=Path, default=os.environ.get("POC_CACHE", ".cache/hl7"))
    cache = cli.parse_args().cache
    with TemporaryDirectory() as tmp:
        folder = Path(tmp)
        records = stage(folder)
        HL7["prepare"](cache, folder, False)
        subprocess.run(["java", "-Xmx2g", f"-Duser.home={folder}", f"-Djava.io.tmpdir={folder}",
                        "-Duser.language=en", "-Duser.country=US", "-Djavax.xml.accessExternalDTD=",
                        "-Djavax.xml.accessExternalSchema=", "-jar", HL7["JAR"], "-version", "4.0.1",
                        "-tx", "n/a", "-no-http-access", "-allow-example-urls", "true",
                        "-output", "results.json", *records], cwd=folder, check=True, timeout=180,
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        RUNNER["collect"](decode(read(folder / "results.json")), records)
    report = {**HL7["PIN"], "lockSha256": HL7["file_digest"](HL7["LOCK"]), "fhir": "4.0.1",
              "http": False, "terminologyServer": False, "allowExampleUrls": True,
              "fixtures": RUNNER["totals"](records, "fixture"),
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
        sys.exit("HL7 validation failed. Check the trusted synthetic fixtures, toolchain and cache.")
