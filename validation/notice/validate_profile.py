#!/usr/bin/env python3
"""Exercise the draft conversion-warning profiles with the locked, offline HL7 validator."""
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

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
BASE = runpy.run_path(str(HERE / "validate.py"))
FHIR, HL7 = BASE["FHIR"], BASE["HL7"]
JSON = runpy.run_path(str(ROOT / "validation/sdc/fhir/check.py"))
read, decode, child = JSON["read"], JSON["decode"], JSON["child"]
require, digest = HL7["require"], HL7["digest"]
RELEASES = {"4.0.1": "r4", "4.3.0": "r4b", "5.0.0": "r5"}
PROFILES = ROOT / "profiles/conversion-warning"
PREFIX = "https://github.com/helgaarm/bidirectional-opeEhr-template-fhir-sdc-bridge/StructureDefinition/"
OUTCOME = "OperationOutcome"
ISSUE = BASE["ISSUE"]
DETAILS = ISSUE + ".details"
CODING = DETAILS + ".coding[0]"
EXAMPLES = {
    "4.0.1": ["conversion/generated-measurements", "conversion/generated-strict",
              "reverse/generated-intake", "reverse/generated-strict", "data/measurements/result"],
    "4.3.0": ["formats/fhir/generated-intake-r4b"],
    "5.0.0": ["formats/fhir/generated-intake-r5"],
}


def profile(version):
    suffix = RELEASES[version]
    raw = read(PROFILES / (suffix + ".json"))
    sd = decode(raw)
    name = "bridge-conversion-warning-" + suffix
    url = PREFIX + name
    require(sd["resourceType"] == "StructureDefinition" and sd["id"] == name and sd["url"] == url
            and sd["version"] == "1.0.0" and sd["fhirVersion"] == version and sd["type"] == OUTCOME
            and sd["baseDefinition"] == HL7["BASE"] + OUTCOME and sd["derivation"] == "constraint"
            and sd["status"] == "draft" and sd["experimental"] is True, "Unexpected warning profile")
    return raw, url


def example_notice(version, name, envelope):
    # A matching notice alone cannot establish the release, direction or status of its receipt.
    report = child(envelope, "report")
    receipt = decode(report)
    expected = "blocked" if name.endswith("/generated-strict") else "review"
    require(receipt["status"] == expected, "Unexpected example status")
    if name.startswith("data/"):
        require(receipt["questionnaire"]["fhirVersion"] == version and receipt["source"]["format"] == "response"
                and receipt["target"]["format"] == "composition", "Unexpected data example")
    else:
        endpoint = receipt["target" if name.startswith("conversion/") else "source"]
        require(endpoint["format"] == "FHIR-Questionnaire" and endpoint["version"] == version,
                "Unexpected model direction or FHIR release")
    return child(report, "operationOutcome")


def positives(version, raw):
    yield "contract", raw
    for name in EXAMPLES[version]:
        notice = example_notice(version, name, read(ROOT / "examples" / (name + ".json")))
        require(decode(notice) == decode(raw), "Unexpected example warning")
        yield name, notice


def controls(notice, url):
    shape = (url + "#bridge-1", OUTCOME)
    wrong = "_DT_Fixed_Wrong"
    minimum = "Validation_VAL_Profile_Minimum"
    maximum = "Validation_VAL_Profile_Maximum"

    def change(parent, key, value=None):
        obj = deepcopy(notice)
        issue = obj["issue"][0]
        details = issue["details"]
        node = {OUTCOME: obj, ISSUE: issue, DETAILS: details, CODING: details["coding"][0]}[parent]
        if value is None:
            del node[key]
        else:
            node[key] = value
        return obj

    for label, parent, key, replacement in [
        ("severity", ISSUE, "severity", "error"), ("issue-code", ISSUE, "code", "processing"),
        ("system", CODING, "system", "https://example.invalid/other"),
        ("version", CODING, "version", "1.0.1"), ("code", CODING, "code", "OTHER"),
        ("text", DETAILS, "text", "Other review message"),
    ]:
        yield "changed-" + label, change(parent, key, replacement), [(wrong, parent + "." + key)]
        yield "missing-" + label, change(parent, key), [(minimum, parent), shape]

    for parent, key in [(OUTCOME, "issue"), (ISSUE, "details"), (DETAILS, "coding")]:
        yield "missing-" + key, change(parent, key), [(minimum, parent), shape]
    issues = notice["issue"]
    coding = issues[0]["details"]["coding"]
    yield "two-issues", change(OUTCOME, "issue", issues * 2), [(maximum, OUTCOME), shape]
    yield "two-codings", change(DETAILS, "coding", coding * 2), [(maximum, DETAILS), shape]
    for label, key, value in [
        ("changed-fragment", "system", coding[0]["system"] + "-other"),
        ("changed-case", "code", coding[0]["code"].lower()),
        ("invisible-suffix", "code", coding[0]["code"] + "\u200b"),
    ]:
        yield label, change(CODING, key, value), [(wrong, CODING + "." + key)]
    for label, parent, key, value in [
        ("extra-id", OUTCOME, "id", "extra"), ("extra-diagnostics", ISSUE, "diagnostics", "extra"),
        ("extra-details-id", DETAILS, "id", "extra"), ("extra-display", CODING, "display", "1.0.0"),
        ("severity-metadata", ISSUE, "_severity", {"id": "extra"}),
        ("issue-code-metadata", ISSUE, "_code", {"id": "extra"}),
        ("text-metadata", DETAILS, "_text", {"id": "extra"}),
        ("system-metadata", CODING, "_system", {"id": "extra"}),
        ("version-metadata", CODING, "_version", {"id": "extra"}),
        ("code-metadata", CODING, "_code", {"id": "extra"}),
    ]:
        yield label, change(parent, key, value), [shape]


def expected_warnings(version, notice):
    """Missing or repeated elements also change the terminology diagnostics."""
    narrative, unknown, *binding = BASE["notice_warnings"](version)
    yield narrative
    for index, issue in enumerate(notice.get("issue", [])):
        path = f"OperationOutcome.issue[{index}].details"
        if "details" in issue and binding:
            yield "warning", binding[0][1], path
        for n, coding in enumerate(issue.get("details", {}).get("coding", [])):
            item = f"{path}.coding[{n}]"
            if "system" not in coding:
                yield "warning", "Coding_has_no_system__cannot_validate", item
            elif "code" not in coding:
                yield "warning", "NO_CODE_PROVIDED_VERSION", item
            else:
                yield "warning", unknown[1] if "version" in coding else "UNKNOWN_CODESYSTEM", item + ".system"


def check_profiled(outcome, url, version, notice, errors):
    # Check which profile actually produced the findings, even for the valid controls.
    for issue in outcome["issue"]:
        context = HL7["extension"](issue, "operationoutcome-issue-context", "valueString")
        require(context == url + "|1.0.0", "Wrong or missing validation profile")
    expected = Counter(expected_warnings(version, notice))
    expected.update(("error", key, path) for key, path in errors)
    require(BASE["diagnostics"](outcome) == expected, f"Unexpected {version} profile diagnostics")

def dictionary(details, label="project"):
    """Experimental only. The fragmentless control is never loaded by the terminology server."""
    require(label in ("project", "control"), "Unexpected dictionary")
    coding, = details["coding"]
    system = coding["system"] if label == "project" else coding["system"].replace("#", "/")
    return {
        "resourceType": "CodeSystem", "id": label, "url": system, "version": coding["version"],
        "name": "Notice" + label.title(), "status": "draft", "experimental": True, "caseSensitive": True,
        "content": "complete", "count": 1, "concept": [{"code": coding["code"], "definition": details["text"]}],
        "text": {"status": "generated", "div": '<div xmlns="http://www.w3.org/1999/xhtml">'
                 f'<p>Experimental {system} | {coding["version"]}</p>'
                 f'<p>{coding["code"]} {details["text"]}</p></div>'},
    }


def dictionary_check(folder, version, raw, sd):
    """Check the profile itself and isolate what a complete dictionary alone can detect."""
    (folder / "terms").mkdir()
    (folder / "profile.json").write_bytes(sd)
    expected = {"profile.json": []}
    details = decode(raw)["issue"][0]["details"]
    warnings = BASE["notice_warnings"](version)
    for label in ("project", "control"):
        terms = dictionary(details, label)
        system = terms["url"]
        filename = f"{label}-system.json"
        data = json.dumps(terms).encode()
        (folder / "terms" / filename).write_bytes(data)
        (folder / filename).write_bytes(data)
        expected[filename] = []
        if label == "project" and version == "5.0.0":
            expected[filename].append(("warning", HL7["BASE"] + "CodeSystem#cnl-1", "CodeSystem.url"))
        for key, fields in [("exact", {}), ("code", {"code": "OTHER"}), ("version", {"version": "1.0.1"})]:
            obj = decode(raw)
            obj["issue"][0]["details"]["coding"][0].update(system=system, **fields)
            name = f"{label}-{key}.json"
            (folder / name).write_bytes(json.dumps(obj).encode())
            expected[name] = list(warnings)
            if label == "control":
                expected[name].remove(("warning", "UNKNOWN_CODESYSTEM_VERSION_NONE", CODING + ".system"))
                if key == "code":
                    expected[name].append(("error", "Unknown_Code_in_Version", CODING + ".code"))
    for name, outcome in BASE["run_validator"](folder, version, expected, "-ig", "terms").items():
        if expected[name]:
            require(BASE["diagnostics"](outcome) == Counter(expected[name]), "Unexpected dictionary diagnostics")
        else:
            require(outcome["issue"] == [{"severity": "information", "code": "informational",
                                          "details": {"text": "All OK"}}], "Unexpected definition diagnostics")
    return {"originalSystemResolved": False, "changedCodeDetected": False, "changedVersionDetected": False,
            "dictionaryWarnings": [message for _, message, _ in expected["project-system.json"]],
            "fragmentlessControlOnly": {"changedCode": "Unknown_Code_in_Version", "changedVersionDetected": False}}


def verify(cache, folder, version, raw):
    FHIR["prepare"](cache, folder, FHIR["packages"](version), None)
    sd, url = profile(version)
    experiment = dictionary_check(folder, version, raw, sd)
    (folder / "profile").mkdir()
    (folder / "profile/StructureDefinition-warning.json").write_bytes(sd)
    cases, hashes, rejected = {}, {}, {}
    for source, data in positives(version, raw):
        hashes[source] = digest(data)
        name = source.replace("/", "-") + ".json"
        (folder / name).write_bytes(data)
        cases[name] = (decode(data), [])
    for key, obj, errors in controls(decode(raw), url):
        name = key + ".json"
        require(errors and name not in cases, "Unexpected negative control")
        (folder / name).write_bytes(json.dumps(obj).encode())
        cases[name] = (obj, errors)
        rejected[key] = [message.removeprefix(url) for message, _ in errors]
    outcomes = BASE["run_validator"](folder, version, cases, "-ig", "profile", "-profile", url)
    for name, outcome in outcomes.items():
        check_profiled(outcome, url, version, *cases[name])
    return {"profile": url + "|1.0.0", "profileSha256": digest(sd), "profileValidation": "All OK",
            "dictionaryOnly": experiment, "acceptedNoticeSha256": hashes, "errorsPerAcceptedNotice": 0,
            "warningsPerAcceptedNotice": [m for _, m, _ in BASE["notice_warnings"](version)],
            "rejectedControls": rejected}


def main():
    cli = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    cli.add_argument("--cache", type=Path, default=os.environ.get("POC_CACHE", ".cache/hl7"))
    args = cli.parse_args()
    os.umask(0o077)
    raw = read(BASE["NOTICE"])
    checks = {}
    for version in RELEASES:
        with TemporaryDirectory() as work:
            checks[version] = verify(args.cache, Path(work), version, raw)
    print(json.dumps({"validator": HL7["PIN"]["validator"], "http": False, "terminologyServer": False,
                      "checks": checks}, indent=2))


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, TypeError, LookupError, AttributeError, RecursionError, tarfile.TarError,
            subprocess.SubprocessError):
        sys.exit("Profile validation failed. Check the locked cache, fixtures and Java installation.")
