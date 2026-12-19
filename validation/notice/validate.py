#!/usr/bin/env python3
"""Check the notice and distinguish base FHIR validation from the local coding contract."""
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
VALUE_SET = "http://hl7.org/fhir/ValueSet/operation-outcome"


def details_binding(folder, version):
    """Read the verified release package before invoking the validator."""
    package = folder / ".fhir/packages" / (FHIR["CORE"][version] + "#" + version) / "package"
    definition = json.loads((package / "StructureDefinition-OperationOutcome.json").read_bytes())
    element, = (e for e in definition["snapshot"]["element"] if e["path"] == "OperationOutcome.issue.details")
    binding = element["binding"]
    require(definition["version"] == version and binding["strength"] == "example"
            and binding["valueSet"] == VALUE_SET, "Unexpected issue details binding")
    source = package / "ValueSet-operation-outcome.json"
    if version == "4.3.0":
        require(not source.exists(), "Review R4B issue details support")
        return None
    value_set = json.loads(source.read_bytes())
    include, = value_set["compose"]["include"]
    require(value_set["url"] == VALUE_SET and include["system"] == {
        "4.0.1": "http://terminology.hl7.org/CodeSystem/operation-outcome",
        "5.0.0": "http://hl7.org/fhir/operation-outcome",
    }[version], "Unexpected example CodeSystem")
    return include["system"]


def diagnostics(outcome):
    require(outcome["resourceType"] == "OperationOutcome", "Unexpected validator resource")
    result = Counter()
    for issue in outcome["issue"]:
        message = HL7["extension"](issue, "operationoutcome-message-id", "valueCode")
        path, = issue["expression"]
        result[issue["severity"], message, path] += 1
    return result


def run_validator(folder, version, inputs, *options):
    """The CLI can exit successfully with validation errors. Demand one outcome per input."""
    output = folder / "results.json"
    require(len(inputs) >= 2 and not output.exists(), "Expected a fresh validation batch")
    subprocess.run(["java", "-Xmx2g", f"-Duser.home={folder}", f"-Djava.io.tmpdir={folder}",
                    "-Duser.language=en", "-Duser.country=US", "-jar", HL7["JAR"],
                    "-version", version, "-tx", "n/a", "-no-http-access", *options,
                    "-output", output.name, *inputs], cwd=folder, timeout=180, check=True,
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    bundle = json.loads(output.read_bytes(), object_pairs_hook=HL7["unique_object"])
    output.unlink()
    require(bundle["resourceType"] == "Bundle" and bundle["type"] == "collection", "Missing validator bundle")
    results = {}
    for entry in bundle["entry"]:
        outcome = entry["resource"]
        name = HL7["extension"](outcome, "operationoutcome-file", "valueString")
        require(outcome["resourceType"] == "OperationOutcome" and outcome["issue"]
                and name in inputs and name not in results, "Unexpected validator outcome")
        results[name] = outcome
    require(set(results) == set(inputs), "Missing validator outcome")
    return results


def notice_warnings(version):
    warnings = [
        ("warning", HL7["BASE"] + "DomainResource#dom-6", "OperationOutcome"),
        ("warning", "UNKNOWN_CODESYSTEM_VERSION_NONE", ISSUE + ".details.coding[0].system"),
    ]
    if version == "4.3.0":
        warnings.append(("warning", "Terminology_TX_ValueSet_NotFound", ISSUE + ".details"))
    return warnings


def validate(cache, folder, version, raw):
    FHIR["prepare"](cache, folder, FHIR["packages"](version), None)
    system = details_binding(folder, version)
    notice = json.loads(raw, object_pairs_hook=HL7["unique_object"])
    issue, = notice["issue"]
    require(notice["resourceType"] == "OperationOutcome" and issue["severity"] == "warning"
            and issue["code"] == "informational", "Unexpected conversion warning")
    warnings = notice_warnings(version)

    (folder / NOTICE.name).write_bytes(raw)
    expected = {NOTICE.name: Counter(warnings)}
    for field in ("severity", "code"):
        control = deepcopy(notice)
        del control["issue"][0][field]
        name = f"missing-{field}.json"
        (folder / name).write_text(json.dumps(control), encoding="utf-8")
        expected[name] = Counter([*warnings, MINIMUM])

    # Both controls are legal base FHIR but unacceptable to all three bridge clients.
    for field, value in (("version", "1.0.1"), ("code", "OTHER")):
        control = deepcopy(notice)
        control["issue"][0]["details"]["coding"][0][field] = value
        name = "changed-local-" + field + ".json"
        (folder / name).write_text(json.dumps(control), encoding="utf-8")
        expected[name] = Counter(warnings)

    for name, outcome in run_validator(folder, version, expected).items():
        require(diagnostics(outcome) == expected[name],
                f"Unexpected {version} conversion warning validation results")
    return {"errors": 0, "warnings": [message for _, message, _ in warnings],
            "missingSeverity": MINIMUM[1], "missingCode": MINIMUM[1],
            "exampleValueSet": VALUE_SET, "exampleSystemInCore": system,
            "changedLocalCodeOrVersionDetectedByHL7": False}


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
