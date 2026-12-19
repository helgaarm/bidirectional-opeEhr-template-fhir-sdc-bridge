#!/usr/bin/env python3
"""Check the exact conversion warning and two omissions against offline FHIR R4, R4B and R5."""
import argparse
from collections import Counter
from copy import deepcopy
import json
import os
from pathlib import Path
import runpy
import subprocess
import sys
import tarfile
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[2]
NOTICE = ROOT / "contracts/conversion-warning.json"
FHIR = runpy.run_path(str(ROOT / "formats/validation/validate.py"))
HL7 = FHIR["BASE"]
require = HL7["require"]
ISSUE = "OperationOutcome.issue[0]"
MINIMUM = ("error", "Validation_VAL_Profile_Minimum", ISSUE)


def diagnostics(outcome):
    require(outcome["resourceType"] == "OperationOutcome", "Unexpected validator resource")
    result = Counter()
    for issue in outcome["issue"]:
        message = HL7["extension"](issue, "operationoutcome-message-id", "valueCode")
        path, = issue["expression"]
        result[issue["severity"], message, path] += 1
    return result


def validate(cache, folder, version, raw):
    FHIR["prepare"](cache, folder, FHIR["packages"](version), None)
    notice = json.loads(raw, object_pairs_hook=HL7["unique_object"])
    issue, = notice["issue"]
    require(notice["resourceType"] == "OperationOutcome" and issue["severity"] == "warning"
            and issue["code"] == "informational", "Unexpected conversion warning")
    warnings = [
        ("warning", HL7["BASE"] + "DomainResource#dom-6", "OperationOutcome"),
        ("warning", "UNKNOWN_CODESYSTEM_VERSION_NONE", ISSUE + ".details.coding[0].system"),
    ]
    if version == "4.3.0":
        warnings.append(("warning", "Terminology_TX_ValueSet_NotFound", ISSUE + ".details"))

    (folder / NOTICE.name).write_bytes(raw)
    expected = {NOTICE.name: Counter(warnings)}
    for field in ("severity", "code"):
        control = deepcopy(notice)
        del control["issue"][0][field]
        name = f"missing-{field}.json"
        (folder / name).write_text(json.dumps(control), encoding="utf-8")
        expected[name] = Counter([*warnings, MINIMUM])

    subprocess.run(["java", "-Xmx2g", f"-Duser.home={folder}", f"-Djava.io.tmpdir={folder}",
                    "-jar", HL7["JAR"], "-version", version, "-tx", "n/a", "-no-http-access",
                    "-output", "results.json", *expected], cwd=folder, timeout=180, check=True,
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    # The CLI can exit successfully with validation errors. Match every issue by file.
    bundle = json.loads((folder / "results.json").read_bytes(), object_pairs_hook=HL7["unique_object"])
    require(bundle["resourceType"] == "Bundle" and bundle["type"] == "collection", "Missing validator bundle")
    for entry in bundle["entry"]:
        outcome = entry["resource"]
        name = HL7["extension"](outcome, "operationoutcome-file", "valueString")
        require(name in expected and diagnostics(outcome) == expected.pop(name),
                f"Unexpected {version} conversion warning validation results")
    require(not expected, "Missing validator outcome")
    return {"errors": 0, "warnings": [message for _, message, _ in warnings],
            "missingSeverity": MINIMUM[1], "missingCode": MINIMUM[1]}


def main():
    cli = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    cli.add_argument("--cache", type=Path, default=os.environ.get("POC_CACHE", ".cache/hl7"))
    args = cli.parse_args()
    os.umask(0o077)
    require(NOTICE.is_file() and not NOTICE.is_symlink(), "Expected a local conversion warning")
    raw = NOTICE.read_bytes()
    checks = {}
    for version in ("4.0.1", "4.3.0", "5.0.0"):
        with TemporaryDirectory() as work:
            checks[version] = validate(args.cache, Path(work), version, raw)
    print(json.dumps({"validator": HL7["PIN"]["validator"], "warningSha256": HL7["digest"](raw),
                      "http": False, "terminologyServer": False, "checks": checks}, indent=2))


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, TypeError, LookupError, AttributeError, RecursionError, tarfile.TarError,
            subprocess.SubprocessError):
        sys.exit("Conversion warning validation failed. Check the contract, pinned cache and Java installation.")
