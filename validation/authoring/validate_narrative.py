"""Separate the two family-history warnings with controlled, offline HL7 Validator runs."""
import argparse
from collections import Counter
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile, BadZipFile

from lxml import etree

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import validate_absence as linked
import verify_narrative as transfer
from validate import read, decode
from verify import compact, digest, record, require

EVIDENCE = HERE / "narrative-standards.json"
HL7, SCOPED, QR = linked.HL7, linked.SCOPED, linked.QR
SYSTEM = "urn:ietf:bcp:47"
VERSION = "R4-4.0.1"  # Private fragment identifier. No claim to be an IANA or THO release.
PINS = {"ValueSet-languages.json": "5d4faa8eea73d7e1eedde41c2d485d653440efb9c99ef29e349709897adfcec1",
        "CodeSystem-v3-ietf3066.json": "947ebf3611fa5123ff189cbff6a6d42d22e0cf685b5d4a24b223911d10885447",
        "lang.dat.txt": "d9223e52176a1d1422dc33c42562b56eb6bce614262d43cdcd34fb2984081f37"}


def fragment(system, values, registry, code):
    require(code in ("en", "fr") and system["url"] == SYSTEM and system["content"] == "not-present"
            and system["version"] == "2.0.1" and system["caseSensitive"] is True and not system.get("concept"))
    require(values["url"] == "http://hl7.org/fhir/ValueSet/languages" and values["version"] == "4.0.1")
    include, = values["compose"]["include"]
    require(include["system"] == SYSTEM)
    concept, = [v for v in include["concept"] if v["code"] == code]
    entry, = [r for r in registry.split("%%") if f"\nType: language\nSubtag: {code}\n" in r]
    require("\nDescription: " + concept["display"] + "\n" in entry and "Deprecated:" not in entry)
    return compact({"resourceType": "CodeSystem", "id": "bridge-bcp47-fragment", "experimental": True,
                    "status": "draft", "url": SYSTEM, "version": VERSION, "content": "fragment",
                    "caseSensitive": system["caseSensitive"], "concept": [{"code": code, "display": concept["display"]}],
                    "description": "Local validation fragment sourced from " + values["url"] + "|" + values["version"]})


def prepare(folder):
    # definitions() verifies the enclosing archives before any extraction.
    packages = SCOPED["definitions"](folder)
    previous = decode(read(linked.EVIDENCE))["hl7"]
    require(packages == previous["selectedResources"] and HL7["PIN"]["validator"] == previous["validator"]
            and HL7["file_digest"](HL7["LOCK"]) == previous["lockSha256"])

    def member(package, name):
        data = read(folder / ".fhir/packages" / package / "package" / name)
        require(digest(data) == PINS[name])
        return decode(data)

    values = member("hl7.fhir.r4.core#4.0.1", "ValueSet-languages.json")
    system = member("hl7.terminology.r4#6.2.0", "CodeSystem-v3-ietf3066.json")
    with ZipFile(folder / HL7["JAR"]) as jar:
        registry = jar.read("lang.dat.txt")
    require(digest(registry) == PINS["lang.dat.txt"])
    hashes = {}
    for code in ("en", "fr"):
        raw = fragment(system, values, registry.decode(), code)
        (folder / ("only-" + code + ".json")).write_bytes(raw)
        hashes[code] = digest(raw)
    return {"validator": previous["validator"], "lockSha256": previous["lockSha256"],
            "packagesAndBaselineSha256": digest(read(linked.EVIDENCE)), "profile": previous["profile"],
            "fhir": SCOPED["R4"], "http": False, "terminologyServer": False, "allowExampleUrls": True,
            "questionnaire": "required", "membersSha256": PINS, "codeSystem": SYSTEM,
            "sourceVersion": system["version"], "sourceContent": system["content"],
            "privateFragmentVersion": VERSION, "singleCodeFragmentSha256": hashes}


OK = {"severity": "information", "code": "informational", "details": {"text": "All OK"}}
BASE = "TERMINOLOGY_TX_WARNING"
MISSING = "Code_found_in_expansion_however_"
DOM = ("warning", linked.SD + "DomainResource#dom-6", QR)
LANG = ("warning", BASE, QR + ".language")


def collect(bundle, expected):
    """Check every outcome, even information-only results, before retaining redacted evidence."""
    require(bundle["resourceType"] == "Bundle" and bundle["type"] == "collection")
    pending = {name + ".json": name for name in expected}
    results = {}
    for entry in bundle["entry"]:
        outcome = entry["resource"]
        require(outcome["resourceType"] == "OperationOutcome" and outcome["issue"])
        name = pending.pop(HL7["extension"](outcome, "operationoutcome-file", "valueString"))
        issues = outcome["issue"]
        if not expected[name]:
            require(issues == [OK])
            results[name] = ["All OK"]
            continue
        observed = []
        for issue in issues:
            code = HL7["extension"](issue, "operationoutcome-message-id", "valueCode")
            path, = issue["expression"]
            if code in (BASE, MISSING):
                version, reason = (("2.0.1", "doesn't include any codes") if code == BASE
                                   else (VERSION, "is only a fragment"))
                detail = issue["details"]["text"]
                require(f"{SYSTEM} (v{version})" in detail and reason in detail and "has not been validated" in detail)
            observed.append((issue["severity"], code, path))
        require(Counter(observed) == Counter(expected[name]))
        results[name] = [{"severity": s, "id": i, "expression": p} for s, i, p in sorted(observed)]
    require(not pending)
    return {key: results[key] for key in expected}


def evaluate(directory, folder):
    evidence, staged, form = transfer.replay(directory, folder)
    tools = prepare(folder)
    files = {"form": form}
    baseline = {"form": [("warning", BASE, "Questionnaire.language")]}
    local = {"form": []}
    for name, assets in staged.items():
        files[name] = assets["response.json"]
        files[name + "-plain"] = assets["plain.json"]
        baseline[name], baseline[name + "-plain"] = [LANG], [LANG, DOM]
        local[name], local[name + "-plain"] = [], [DOM]

    # Check the difference between validating XHTML and validating the meaning of its prose.
    files["false-summary"] = transfer.misleading(files["original"])
    local["false-summary"] = []
    evidence["falseSummarySha256"] = digest(files["false-summary"])
    empty = decode(files["original"])
    empty["text"]["div"] = '<div xmlns="http://www.w3.org/1999/xhtml" lang="en" xml:lang="en"></div>'
    files["empty-text"] = compact(empty)
    local["empty-text"] = [("error", linked.SD + "Narrative#txt-2", QR + ".text.div")]
    files["invalid-language"] = compact({**decode(files["original-plain"]), "language": "en_US"})
    local["invalid-language"] = [DOM, ("error", "INVALID_DISPLAY_NAME", QR + ".language"),
                                 ("error", "INVALID_DISPLAY_NAME", QR + ".status"),
                                 ("error", "Terminology_TX_NoValid_16", QR + ".status")]
    altered = dict(linked.response_controls(files["original"]))
    for name in ("wrong-type", "wrong-version"):
        files[name] = altered[name]
        local[name] = [i for i in linked.expected_issues(name) if i[0] == "error"]
    invalid_form = decode(form)
    del invalid_form["extension"]
    files["no-algorithm"] = compact(invalid_form)
    profile = {"form": [], "no-algorithm": [("error", SCOPED["PROFILE"] + "common#sdc-2", "Questionnaire")]}
    missing = {"form": [("warning", MISSING, "Questionnaire.language")],
               "original": [("warning", MISSING, QR + ".language")]}
    for name, raw in files.items():
        (folder / (name + ".json")).write_bytes(raw)

    def check(expected, fragment_code=None, sdc=False):
        outcomes = linked.hl7_outcomes(folder, list(expected), sdc, fragment_code)
        return collect(outcomes, expected)

    evidence.update(tools=tools, baselineLinkedR4=check(baseline), englishLinkedR4=check(local, "en"),
                    withoutEnglishLinkedR4=check(missing, "fr"), englishSdcQuestionnaire=check(profile, "en", True))
    return evidence, staged


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    cli.add_argument("directory", type=Path, help="Five pinned files from verify_composition.py --stage")
    mode = cli.add_mutually_exclusive_group(required=True)
    mode.add_argument("--report", action="store_true")
    mode.add_argument("--check", action="store_true")
    mode.add_argument("--stage", type=Path, help="After evidence comparison write synthetic transfers to a new directory")
    args = cli.parse_args()
    os.umask(0o077)
    try:
        with TemporaryDirectory() as work:
            evidence, outputs = evaluate(args.directory, Path(work))
            record(EVIDENCE, evidence, args.report)
        if args.stage:
            args.stage.mkdir()
            for case, files in outputs.items():
                (args.stage / case).mkdir()
                for name, raw in files.items():
                    (args.stage / case / name).write_bytes(raw)
        if not args.report:
            print("Six transfers reproduced. Baseline, English fragment, omitted code and SDC controls matched.")
    except (OSError, TypeError, ValueError, LookupError, AttributeError, etree.LxmlError, BadZipFile, subprocess.SubprocessError):
        sys.exit("Family narrative checks failed. Check the synthetic pins, outcomes and locked offline dependencies.")
