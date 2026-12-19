#!/usr/bin/env python3
"""Measure exact membership and a separate narrative copy with the offline HL7 CLI."""
import argparse
from collections import Counter
from copy import deepcopy
from html import escape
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
PROFILE = runpy.run_path(str(HERE / "validate_profile.py"))
BASE, HL7, FHIR = PROFILE["BASE"], PROFILE["HL7"], PROFILE["FHIR"]
read, decode, child = PROFILE["read"], PROFILE["decode"], PROFILE["child"]
require, digest = HL7["require"], HL7["digest"]
OO, DETAILS, CODING = PROFILE["OUTCOME"], PROFILE["DETAILS"], PROFILE["CODING"]
PROFILES = PROFILE["PROFILES"]
TERMS = PROFILES / "ValueSet-bridge-conversion-notices.json"
VIEW = ROOT / "examples/notice/narrative.json"
ORIGINAL = read(BASE["NOTICE"])
APPROVED = decode(ORIGINAL)
DOM6 = ("warning", HL7["BASE"] + "DomainResource#dom-6", OO)
MEMBERSHIP = ("error", "Terminology_TX_NoValid_1_CC", DETAILS)
OK = [{"severity": "information", "code": "informational", "details": {"text": "All OK"}}]


def review_copy(raw):
    """Only a verified fixed warning may supply an issue. Never accept incoming markup."""
    require(0 < len(raw) <= 8192 and decode(raw) == APPROVED, "Expected the complete original warning")
    issue, = APPROVED["issue"]
    text = escape(issue["details"]["text"])
    narrative = {"status": "generated", "div": '<div xmlns="http://www.w3.org/1999/xhtml">'
                 f'<p><b>Warning</b></p><p>{text}</p></div>'}
    return (b'{"resourceType":"OperationOutcome","text":' + json.dumps(narrative).encode()
            + b',"issue":' + child(raw, "issue") + b'}')


def binding_for(terms):
    expansion = terms["expansion"]
    require(terms["resourceType"] == "ValueSet" and "compose" not in terms and terms["version"] == "1.0.0"
            and terms["url"] == PROFILE["PREFIX"].removesuffix("StructureDefinition/") + "ValueSet/bridge-conversion-notices"
            and expansion["total"] == 1 and expansion["contains"] == APPROVED["issue"][0]["details"]["coding"],
            "Untrusted review expansion")
    return {"strength": "required", "valueSet": terms["url"] + "|1.0.0"}


def definitions(version):
    release = PROFILE["RELEASES"][version]
    parent, original_url = PROFILE["profile"](version)
    files = {"StructureDefinition-source.json": parent, TERMS.name: read(TERMS)}
    binding = binding_for(decode(files[TERMS.name]))
    for kind in ("bound", "view"):
        raw = read(PROFILES / kind / (release + ".json"))
        sd = decode(raw)
        base = original_url + "|1.0.0" if kind == "bound" else HL7["BASE"] + OO
        element, = (e for e in sd["differential"]["element"] if e["path"] == "OperationOutcome.issue.details")
        require(sd["resourceType"] == "StructureDefinition" and sd["type"] == OO and sd["version"] == "1.0.0"
                and sd["url"] == PROFILE["PREFIX"] + f"bridge-warning-{kind}-{release}"
                and sd["fhirVersion"] == version and sd["baseDefinition"] == base and element["binding"] == binding,
                "Wrong release, parent or membership rule")
        files[f"StructureDefinition-{kind}.json"] = raw

    # Experimental control. Remove the original profile's constraints to isolate membership alone.
    control = decode(files["StructureDefinition-bound.json"])
    control.update(id="membership-control", name="MembershipControl", url=PROFILE["PREFIX"] + "membership-control",
                   baseDefinition=HL7["BASE"] + OO, title="Membership control",
                   description="Experimental check of the required binding alone.",
                   text={"status": "generated", "div": '<div xmlns="http://www.w3.org/1999/xhtml">'
                         "<p>Test only. Required binding on issue details without the bridge constraints.</p></div>"})
    files["StructureDefinition-control.json"] = json.dumps(control).encode()
    return files


def r4b_inventory(folder):
    """Search resources by exact canonical URL, including contained and bundled definitions."""
    def urls(resource):
        if not isinstance(resource, dict) or "resourceType" not in resource:
            return
        if resource["resourceType"] == "ValueSet":
            yield resource.get("url", "")
        for item in resource.get("contained", []):
            yield from urls(item)
        if resource["resourceType"] == "Bundle":
            for entry in resource.get("entry", []):
                yield from urls(entry.get("resource"))

    counts = {}
    for package in FHIR["packages"]("4.3.0"):
        key = package["name"] + "#" + package["version"]
        directory = folder / ".fhir/packages" / key
        found = [url for file in directory.rglob("*.json") for url in urls(json.loads(file.read_bytes()))]
        require(BASE["VALUE_SET"] not in found, "Review the newly available R4B example ValueSet")
        counts[key] = len(found)
    return {"canonical": BASE["VALUE_SET"], "matches": 0, "valueSetsExamined": counts}


def check(outcome, expected, url=None):
    if not expected:
        require(outcome["issue"] == OK, "Expected a clean HL7 result")
        return
    for issue in outcome["issue"]:
        context = HL7["extension"](issue, "operationoutcome-issue-context", "valueString")
        require(context == url + "|1.0.0", "Wrong profile context")
        require("Error evaluating FHIRPath" not in issue["details"]["text"], "Invalid profile evaluation")
    require(BASE["diagnostics"](outcome) == Counter(expected), "Unexpected validator findings")


def controls(notice, kind, url, original_url):
    # The bound profile inherits bridge-1. The narrative profile has its own shape rule.
    shape_owner = original_url if kind == "bound" else url
    narrative = ("error", url + "#bridge-view-1", OO + ".text")
    for key, obj, errors in PROFILE["controls"](notice, shape_owner):
        findings = [("error", message, path) for message, path in errors]
        if key in ("changed-code", "changed-system", "changed-fragment", "changed-case",
                   "missing-system", "missing-code", "invisible-suffix"):
            findings.append(MEMBERSHIP)
        if key == "missing-coding":
            findings.append(("error", "Terminology_TX_Code_ValueSet", DETAILS))
        if key == "missing-system":
            findings.append(("warning", "Coding_has_no_system__cannot_validate", CODING))
        if key == "missing-code":
            findings.append(("warning", "NO_CODE_PROVIDED_VERSION", CODING))
        if kind == "view" and key in ("changed-text", "missing-text", "missing-issue", "missing-details"):
            findings.append(narrative)
        yield key, obj, findings

    stripped = deepcopy(notice)
    coding = stripped["issue"][0]["details"]["coding"][0]
    coding["system"] = coding["system"].split("#")[0]
    yield "stripped-fragment", stripped, [MEMBERSHIP, ("error", "_DT_Fixed_Wrong", CODING + ".system")]
    if kind == "bound":
        yield "view-in-receipt", decode(read(VIEW)), [("error", original_url + "#bridge-1", OO)]
        return
    yield "missing-narrative", APPROVED, [DOM6, ("error", "Validation_VAL_Profile_Minimum", OO),
                                         ("error", url + "#bridge-1", OO)]
    div = notice["text"]["div"]
    for key, change in [
        ("different-message", {"div": div.replace("Check the result", "Accept the result")}),
        ("extra-markup", {"div": div.replace("<b>", '<b title="extra">')}),
        ("narrative-id", {"id": "extra"}), ("status-id", {"_status": {"id": "extra"}}),
        ("different-status", {"status": "additional"}),
    ]:
        obj = deepcopy(notice)
        obj["text"].update(change)
        wrong = ("error", "_DT_Fixed_Wrong", OO + ".text.status")
        yield key, obj, [wrong if key == "different-status" else narrative]


def batch(folder, version, files, kind, cases):
    url = decode(files[f"StructureDefinition-{kind}.json"])["url"]
    for name, (data, _) in cases.items():
        (folder / name).write_bytes(data)
    results = BASE["run_validator"](folder, version, cases, "-ig", "definitions", "-profile", url)
    for name, outcome in results.items():
        try:
            check(outcome, cases[name][1], url)
        except SystemExit as error:
            raise SystemExit(f"{version} {kind} {name}: {error}") from error


def verify(cache, folder, version):
    FHIR["prepare"](cache, folder, FHIR["packages"](version), None)
    files = definitions(version)
    (folder / "definitions").mkdir()
    for name, raw in files.items():
        (folder / name).write_bytes(raw)
        (folder / "definitions" / name).write_bytes(raw)
    for outcome in BASE["run_validator"](folder, version, files, "-ig", "definitions").values():
        check(outcome, [])

    _, original_url = PROFILE["profile"](version)
    sources = dict(PROFILE["positives"](version, ORIGINAL))
    hashes = {}
    for name, raw in sources.items():
        copy = review_copy(raw)
        require(child(copy, "issue") == child(raw, "issue") and decode(copy) == decode(read(VIEW)),
                "Changed review issue or example")
        hashes[name] = {"original": digest(raw), "issue": digest(child(raw, "issue")), "review": digest(copy)}
    membership = {"original.json": (ORIGINAL, [DOM6])}
    evidence = {"exampleBindingSearch": r4b_inventory(folder)} if version == "4.3.0" else {}
    for kind in ("bound", "view"):
        view = kind == "view"
        url = decode(files[f"StructureDefinition-{kind}.json"])["url"]
        standard = decode(read(VIEW)) if view else APPROVED
        cases = {name.replace("/", "-") + ".json": (review_copy(raw) if view else raw, [] if view else [DOM6])
                 for name, raw in sources.items()}
        if view:
            cases["example.json"] = (read(VIEW), [])
        rejected = []
        for key, obj, findings in controls(standard, kind, url, original_url):
            name = key + ".json"
            require(name not in cases and any(level == "error" for level, _, _ in findings), "Invalid refusal control")
            raw = json.dumps(obj).encode()
            if "text" not in obj and DOM6 not in findings:
                findings.append(DOM6)
            cases[name] = (raw, findings)
            rejected.append(key)
            if not view and key in ("changed-code", "changed-fragment", "stripped-fragment", "changed-version"):
                membership[name] = (raw, [DOM6] if key == "changed-version" else [DOM6, MEMBERSHIP])
        batch(folder, version, files, kind, cases)
        evidence[kind] = {"profile": url + "|1.0.0", "positiveErrors": 0,
                          "positiveWarnings": [] if view else [DOM6[1]], "rejected": rejected}

    batch(folder, version, files, "control", membership)
    return {"definitions": {key: digest(value) for key, value in files.items()},
            "definitionValidation": "All OK", "noticeSha256": hashes, **evidence,
            "bindingOnlyControlErrors": {name: [code for level, code, _ in issues if level == "error"]
                                         for name, (_, issues) in membership.items()}}


def main():
    cli = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    cli.add_argument("--cache", type=Path, default=os.environ.get("POC_CACHE", ".cache/hl7"))
    args = cli.parse_args()
    os.umask(0o077)
    checks = {}
    for version in PROFILE["RELEASES"]:
        with TemporaryDirectory() as folder:
            checks[version] = verify(args.cache, Path(folder), version)
    print(json.dumps({"validator": HL7["PIN"]["validator"], "http": False, "terminologyServer": False,
                      "reviewExampleSha256": digest(read(VIEW)), "checks": checks}, indent=2))


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, TypeError, LookupError, AttributeError, RecursionError, tarfile.TarError,
            subprocess.SubprocessError):
        sys.exit("Warning review validation failed. Check the locked cache, fixtures and Java installation.")
