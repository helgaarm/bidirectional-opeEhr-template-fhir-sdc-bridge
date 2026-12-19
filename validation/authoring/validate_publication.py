"""Isolate two SDC publication errors without changing either independent activity Questionnaire."""
import argparse
import os
from pathlib import Path
import subprocess
import sys
import tarfile
from tempfile import TemporaryDirectory
from zipfile import BadZipFile

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import validate_activity as activity
import validate_narrative as offline
import validate_scoped as scoped
from validate import decode, read
from verify import ROOT, compact, digest, launcher, record, require

EVIDENCE = HERE / "publication-standards.json"
WINDOW = scoped.ACTIVITY
PROFILE = scoped.PROFILE + "|" + scoped.SDC
COMMON = scoped.PROFILE + "common"
ALGORITHM = scoped.SD + "artifact-versionAlgorithm"
DOM = ("warning", scoped.SD + "DomainResource#dom-6", "Questionnaire")
URL = ("error", "Validation_VAL_Profile_Minimum", "Questionnaire")
RULE = ("error", COMMON + "#sdc-2", "Questionnaire")
DELETIONS = {"no-url": ["url"], "no-algorithm": ["extension"], "neither": ["url", "extension"]}
MESSAGES = {
    URL[1]: ("structure", f"Questionnaire.url: minimum required = 1, but only found 0 (from {PROFILE})"),
    RULE[1]: ("invariant", "Constraint failed: sdc-2: 'If version is present, versionAlgorithm must be present.' "
              f"(defined in {COMMON})"),
}


def review_copy(directory, source, pins):
    names = {"questionnaire.json", "manifest.json", "receipt.json", "model.json"}
    require(not directory.is_symlink() and {p.name for p in directory.iterdir()} == names)
    files = {name: read(directory / name) for name in names}
    require({k: digest(v) for k, v in files.items()} == pins["sha256"])
    original = read(ROOT / "examples/scoped-manifests/independent-sdc.json")
    copy = files["questionnaire.json"]
    require(digest(source) == pins["sourceSha256"] and digest(copy) == pins["copySha256"]
            and digest(original) == pins["manifestSha256"])
    activity.compare(source, copy, original, files["manifest.json"])
    form = decode(source)
    require(form["language"] == "en" and form["version"] == "1.2.0" and "url" not in form and "extension" not in form)
    return copy


def controls(model, raw):
    """Only the separate, pinned activity window has declarations available to remove."""
    form = decode(raw)
    require(model["id"] == WINDOW and form["language"] == "en" and form["version"] == "1.0.0")
    scoped.verify_form(model, form)
    extension, = form["extension"]
    require(extension["url"] == ALGORITHM)
    return {name: compact({k: v for k, v in form.items() if k not in keys}) for name, keys in DELETIONS.items()}


def definitions(folder):
    """Read the constraints directly from the verified packages used for these runs."""
    core = read(folder / f".fhir/packages/hl7.fhir.r4.core#{scoped.R4}/package/StructureDefinition-Questionnaire.json")
    profile = read(folder / "profiles/StructureDefinition-sdc-questionnaire.json")
    common = read(folder / "profiles/StructureDefinition-sdc-questionnairecommon.json")
    base, sdc, parent = map(decode, (core, profile, common))
    require(base["url"] == parent["baseDefinition"] == scoped.SD + "Questionnaire"
            and sdc["baseDefinition"] == parent["url"] == COMMON and sdc["url"] == scoped.PROFILE)

    def element(definition, key, section="snapshot"):
        found, = [e for e in definition[section]["element"] if e["id"] == key]
        return found

    def bounds(definition):
        url = element(definition, "Questionnaire.url")
        return f"{url['min']}..{url['max']}"

    require(bounds(base) == "0..1" and bounds(sdc) == "1..1"
            and element(sdc, "Questionnaire.url", "differential")["min"] == 1)
    rule, = [r for r in element(parent, "Questionnaire", "differential")["constraint"] if r["key"] == "sdc-2"]
    require(rule["source"] == COMMON and rule["severity"] == "error"
            and rule in element(sdc, "Questionnaire")["constraint"]
            and rule["expression"] == f"version.exists() implies extension.where(url='{ALGORITHM}').exists()")
    return {"sha256": {base["url"]: digest(core), sdc["url"]: digest(profile), COMMON: digest(common)},
            "Questionnaire.url": {"baseR4": bounds(base), "sdcQuestionnaire": bounds(sdc)},
            RULE[1]: rule["expression"]}


def collect(bundle, profile):
    errors = [URL, RULE] if profile else []
    expected = {"original": [DOM, *errors], "narrated": errors, WINDOW: [],
                "no-url": [URL] if profile else [], "no-algorithm": [RULE] if profile else [], "neither": errors}
    issues = offline.collect(bundle, expected)
    # The minimum issue ID and expression alone would also match a different missing property.
    for entry in bundle["entry"]:
        for issue in entry["resource"]["issue"]:
            if issue["severity"] != "error":
                continue
            code = scoped.HL7["extension"](issue, "operationoutcome-message-id", "valueCode")
            kind, message = MESSAGES[code]
            require(issue["code"] == kind and issue["details"]["text"] == message)
    return issues


def compare_diagnostics(folder, files, results):
    """Keep the independent verdicts. Check the bridge against the exact same six byte streams."""
    mapping = {URL[1]: ("SDC_URL_REQUIRED", "/url"), RULE[1]: ("SDC_VERSION_ALGORITHM_REQUIRED", "/extension")}
    run = launcher()
    checks = {}
    for name, raw in files.items():
        errors = [mapping[i["id"]] for i in results[name] if isinstance(i, dict) and i["severity"] == "error"]
        path = folder / (name + ".json")
        result = decode(run("scoped", "check-sdc", activity.DAY, path, status=3 if errors else 0))
        report = result["report"]
        require(set(result) == {"schemaVersion", "report"} and report["profile"] == PROFILE
                and report["sourceSha256"] == digest(raw) and read(path) == raw
                and report["externalValidation"] == "not-run-in-core"
                and report["publicationAuthorized"] is report["clinicalApproval"] is False
                and report["status"] == ("blocked" if errors else "review"))
        expected = list(errors)
        if name in (WINDOW, "no-algorithm"):
            expected.insert(0, ("SDC_EXAMPLE_URL", "/url"))
        expected.append(("SDC_REVIEW_ONLY", ""))
        require([(i["code"], i["path"]) for i in report["issues"]] == expected)
        checks[name] = {"status": report["status"], "missing": [code for code, _ in errors]}
    return checks


def evaluate(scoped_directory, activity_directory, folder):
    models, forms, _ = scoped.inputs(scoped_directory)
    previous = read(activity.EVIDENCE)
    pins = decode(previous)
    original = forms["independent"]
    narrated = review_copy(activity_directory, original, pins)
    files = {"original": original, "narrated": narrated, WINDOW: forms[WINDOW],
             **controls(models[WINDOW], forms[WINDOW])}
    tools = offline.prepare(folder)
    settings = {k: tools[k] for k in ("validator", "lockSha256", "fhir", "profile", "http", "terminologyServer",
                                      "allowExampleUrls")}
    settings["englishFragmentSha256"] = tools["singleCodeFragmentSha256"]["en"]
    require(tools["profile"] == PROFILE and tools["validator"]["version"] == "7.0.10" and settings == pins["tools"])
    (folder / "only-en.json").rename(folder / "terms/english.json")
    for name, raw in files.items():
        (folder / (name + ".json")).write_bytes(raw)
    evidence = {"date": activity.DAY, "scope": "synthetic-activity-publication-diagnostics",
                "clinicalApproval": False, "activityEvidenceSha256": digest(previous),
                "questionnaireSha256": {name: digest(raw) for name, raw in files.items()},
                "controlSource": WINDOW, "removedRootProperties": DELETIONS,
                "tools": {**settings, "packagesAndBaselineSha256": tools["packagesAndBaselineSha256"]},
                "definitions": definitions(folder),
                "errorDetails": {k: {"code": c, "text": t} for k, (c, t) in MESSAGES.items()}}
    for key, profile in (("englishR4", False), ("englishSdcQuestionnaire", True)):
        observed = collect(scoped.hl7_outcomes(folder, list(files), profile), profile)
        for name in ("original", "narrated"):
            require(observed[name] == pins[key][name])
        evidence[key] = observed
    evidence["bridgeChecks"] = compare_diagnostics(folder, files, evidence["englishSdcQuestionnaire"])
    return evidence


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    cli.add_argument("scoped", type=Path, help="Eight pinned files from verify_scoped.py --stage")
    cli.add_argument("activity", type=Path, help="Four pinned files from validate_activity.py --stage")
    mode = cli.add_mutually_exclusive_group(required=True)
    mode.add_argument("--report", action="store_true")
    mode.add_argument("--check", action="store_true")
    args = cli.parse_args()
    os.umask(0o077)
    try:
        with TemporaryDirectory() as work:
            record(EVIDENCE, evaluate(args.scoped, args.activity, Path(work)), args.report)
        if args.check:
            print("R4 and SDC checks reproduced. Both independent activity forms retain both SDC errors.")
    except (OSError, TypeError, ValueError, LookupError, AttributeError, BadZipFile, tarfile.TarError,
            subprocess.SubprocessError, SystemExit):
        sys.exit("Publication diagnostics failed. Check the pinned stages, definitions and offline validator results.")
