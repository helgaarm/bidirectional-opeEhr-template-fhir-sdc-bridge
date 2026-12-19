"""Verify a new activity Questionnaire copy, keeping the independent source and every original issue."""
import argparse
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from zipfile import BadZipFile

from lxml import etree

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import validate_scoped as scoped
import validate_narrative as hl7
from validate import read, decode
from verify import ROOT, compact, digest, launcher, record, require
from verify_scoped import canonical, checked, independent_readback

DAY = "2026-12-19"
EVIDENCE = HERE / "activity-narrative.json"
DIV = ('<div xmlns="http://www.w3.org/1999/xhtml" lang="en" xml:lang="en">'
       '<p>Synthetic activity interview. Draft version 1.2.0.</p><p>Interview (required group)</p>'
       '<p>Did you walk outdoors? Required. Answer yes or no.</p>'
       '<p>Where did you walk? Optional text. Enabled only when the answer to the first question is yes.</p>'
       '<p>For review only. No clinical use.</p></div>')


def compare(source, target, original, revised):
    """Keep strings, JSON scalar types, array order and all metadata. Only two values may differ."""
    form = decode(target)
    require(form.pop("text") == {"status": "additional", "div": DIV})
    require(canonical(form) == canonical(decode(source)))
    expected = {**decode(original), "nativeSha256": digest(target)}
    require(canonical(decode(revised)) == canonical(expected) and digest(source) == decode(original)["nativeSha256"])


def controls(narrated):
    empty = decode(narrated)
    empty["text"]["div"] = '<div xmlns="http://www.w3.org/1999/xhtml" lang="en" xml:lang="en"></div>'
    stale = decode(narrated)
    stale["item"][0]["item"][1]["enableWhen"][0]["answerBoolean"] = False
    inverted = decode(narrated)
    inverted["text"]["div"] = DIV.replace("question is yes", "question is no")
    return {"stale-text": compact(inverted), "stale-condition": compact(stale), "empty-text": compact(empty)}


def generate(source, original, opt, pins, folder):
    run = launcher()

    def write(name, raw):
        path = folder / name
        path.write_bytes(raw)
        return path

    args = (write("source", source), write("mapping", original), digest(original))
    raw = run("scoped", "narrate", "sdc", "extended", DAY, *args)
    copy = checked(raw)
    report = copy["report"]
    form = decode(source)
    header = {key: form[key] for key in ("language", "title", "version")}
    require(report["policy"] == "scoped-narrative/1.0.0" and report["sourceSha256"] == digest(source)
            and report["manifestSha256"] == digest(original) and report["declaredPropertiesEqual"] is True
            and report["nativeMetadata"] == header)
    receipt = write("receipt", raw)
    native, links = [run("scoped", "extract-narrative", *args, receipt, name) for name in ("native", "manifest")]
    require(native == compact(copy["native"]) and links == compact(copy["manifest"])
            and digest(native) == report["targetNativeSha256"] and digest(links) == report["targetManifestSha256"])
    compare(source, native, original, links)
    new_args = (write("target", native), write("revised", links), digest(links))
    model = copy["model"]
    require(digest(canonical(model)) == pins["definitionSha256"])
    for pair in (args, new_args):
        readback = checked(run("scoped", "import", "sdc", "extended", DAY, *pair))
        require(canonical(readback["model"]) == canonical(model) and readback["report"]["nativeMetadata"] == header)
        inspected = checked(run("scoped", "inspect", "sdc", DAY, pair[0]))
        facts = inspected["facts"]
        require(inspected["report"]["nativeMetadata"] == header and {k: v for k, v in facts.items() if k != "nodes"} == header)
        independent_readback("sdc", facts, model)
        transfer = checked(run("scoped", "transfer", "sdc", "extended", DAY, *pair))
        require(transfer["report"]["incoming"]["nativeMetadata"] == header
                and canonical(transfer["model"]) == canonical(model) and transfer["native"].encode() == opt
                and digest(compact(transfer["manifest"])) == pins["opt"]["manifestSha256"])
    denials = {}
    for name, mode, pair, reason in (
            ("strict", "strict", args, "STRICT_REQUIRES_NATIVE"),
            ("existing", "extended", new_args, "FHIR_NARRATIVE_EXISTS"),
            ("manifest", "extended", (*args[:2], digest(links)), "MANIFEST_LOCK")):
        checked(run("scoped", "narrate", "sdc", mode, DAY, *pair, status=3), reason)
        denials[name] = reason
    for name, changed in controls(native).items():
        relink = compact({**decode(links), "nativeSha256": digest(changed)})
        checked(run("scoped", "import", "sdc", "extended", DAY, write("altered", changed),
                    write("relinked", relink), digest(relink), status=3), "FHIR_NARRATIVE")
        denials[name] = "FHIR_NARRATIVE"
    output = {"questionnaire.json": native, "manifest.json": links, "receipt.json": raw, "model.json": compact(model)}
    return output, denials


def evaluate(directory, folder):
    _, forms, templates = scoped.inputs(directory)
    pins = decode(read(HERE / "scoped-evidence.json"))["independentInputs"]["sdc"]
    source = forms["independent"]
    original = read(ROOT / "examples/scoped-manifests/independent-sdc.json")
    require(digest(original) == pins["manifestSha256"] and digest(source) == pins["nativeSha256"])
    assets, blocked = generate(source, original, templates["from-sdc"], pins, folder)
    native = assets["questionnaire.json"]
    samples = {"original": source, "narrated": native, **controls(native)}
    for name, data in samples.items():
        (folder / (name + ".json")).write_bytes(data)
    tools = hl7.prepare(folder)
    dom = ("warning", scoped.SD + "DomainResource#dom-6", "Questionnaire")
    language = ("warning", hl7.BASE, "Questionnaire.language")
    required = [("error", "Validation_VAL_Profile_Minimum", "Questionnaire"),
                ("error", scoped.PROFILE + "common#sdc-2", "Questionnaire")]

    def validate(expected, profile=False):
        outcomes = scoped.hl7_outcomes(folder, list(expected), profile)
        return hl7.collect(outcomes, expected)

    baseline = validate({"original": [dom, language], "narrated": [language]})
    (folder / "base.json").rename(folder / "baseline.json")
    (folder / "only-en.json").rename(folder / "terms/english.json")
    local = validate({"original": [dom], "narrated": [], "stale-text": [], "stale-condition": [],
                      "empty-text": [("error", scoped.SD + "Narrative#txt-2", "Questionnaire.text.div")]})
    profile = validate({"original": [dom, *required], "narrated": required}, True)
    return {"date": DAY, "scope": "synthetic-independent-activity", "policy": "scoped-narrative/1.0.0",
            "clinicalApproval": False, "semanticEquivalence": "not-assessed", "behaviouralEquivalence": "not-assessed",
            "sourceSha256": digest(source), "manifestSha256": digest(original), "copySha256": digest(native),
            "sha256": {k: digest(v) for k, v in assets.items()}, "definitionSha256": pins["definitionSha256"],
            "sameOptSha256": pins["opt"]["nativeSha256"], "sameOptManifestSha256": pins["opt"]["manifestSha256"],
            "changed": ["Questionnaire.text", "manifest.nativeSha256"], "blocked": blocked,
            "tools": {"validator": tools["validator"], "lockSha256": tools["lockSha256"], "fhir": tools["fhir"],
                      "profile": tools["profile"], "englishFragmentSha256": tools["singleCodeFragmentSha256"]["en"],
                      "http": False, "terminologyServer": False, "allowExampleUrls": True},
            "baselineR4": baseline, "englishR4": local, "englishSdcQuestionnaire": profile}, assets


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    cli.add_argument("directory", type=Path, help="Eight files from verify_scoped.py --stage")
    mode = cli.add_mutually_exclusive_group(required=True)
    mode.add_argument("--report", action="store_true")
    mode.add_argument("--check", action="store_true")
    mode.add_argument("--stage", type=Path, help="Write the verified review copy and supporting files to a new directory")
    args = cli.parse_args()
    os.umask(0o077)
    try:
        with TemporaryDirectory() as tmp:
            evidence, assets = evaluate(args.directory, Path(tmp))
            record(EVIDENCE, evidence, args.report)
        if args.stage:
            args.stage.mkdir()
            for filename, data in assets.items():
                (args.stage / filename).write_bytes(data)
        if not args.report:
            print("Independent R4 copy, original warnings and two outstanding SDC profile errors reproduced.")
    except (ValueError, TypeError, LookupError, OSError, AttributeError, etree.LxmlError, BadZipFile, subprocess.SubprocessError):
        sys.exit("Activity review failed. Check the scoped stage, evidence, core build and pinned validator inputs.")
