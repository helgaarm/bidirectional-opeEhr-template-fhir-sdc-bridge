"""Compare synthetic workbench exports with independently declared choices and both native validators."""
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
import family_fixtures as fixture
import review_family as review
import validate_composition as clinical
import validate_absence as linked
import validate_narrative as hl7
from validate import decode, read
from verify import ROOT, compact, digest, launcher, record, require
from verify_scoped import canonical

EVIDENCE = HERE / "interview-evidence.json"
POLICY = "family-interview/1.0.0"
# Each identity exercises all four states. The first three cases also have prior transfer evidence.
CASES = {"ab": ("no", "withheld", "absent"), "abc": ("no", "withheld", "absent", "no"),
         "cba": ("no", "no", "absent", "withheld"), "c": ("yes", "withheld"),
         "cab": ("yes", "yes", "no", "withheld"), "bca": ("yes", "no", "withheld", "absent"),
         "bac": ("no", "yes", "yes", "absent")}
WORDS = {"yes": "Yes.", "no": "No.", "withheld": "Answer withheld.", "absent": "Details absent."}
# These fixture keys select the four reviewed native *values*, never a person's identity.
VALUES = {"yes": "d", "no": "c", "withheld": "a", "absent": "b"}


def selections(order):
    own, *values = CASES[order]
    return {"policy": POLICY, "personal": own, "relatives": [
        {"id": key, "choice": value} for key, value in zip(order, values, strict=True)]}


def expected(order, original, form, baseline):
    own, *values = CASES[order]
    sample = fixture.declaration("abc", original)
    rows = sample["occurrences"]
    subjects = {r["id"][-1]: r for r in rows if r["clinicalId"] == "family"}
    del rows[2:]
    rows[1]["booleanValue"] = own == "yes"
    fields = {"a": "statement", "b": "answer-b", "c": "answer-c"}
    lines = ["Synthetic family history. In progress for review only.",
             "The patient answered interview questions about themselves and their relatives. "
             "The history covers 2023-01-01 (inclusive) to 2026-03-01 (exclusive).",
             "Patient. Prior symptom reported? " + WORDS[own]]
    for number, (key, value) in enumerate(zip(order, values, strict=True), 1):
        relative = subjects[key]
        relative["collectionPresent"] = value != "absent"
        rows.append(relative)
        if value != "absent":
            answer = {"absentReason": fixture.REASON} if value == "withheld" else {"booleanValue": value == "yes"}
            rows.append({"id": fields[key], "parentId": relative["id"], "clinicalId": "related", **answer})
        lines.append(f"Relative entry {number}. Historical event on {fixture.HISTORY[key].day}. "
                     f"Prior symptom reported? {WORDS[value]}")
    pattern = [VALUES[v] for v in values]
    qr = fixture.response(pattern, form)
    qr["item"][0]["item"][0]["answer"][0]["valueBoolean"] = own == "yes"
    div = '<div xmlns="http://www.w3.org/1999/xhtml" lang="en" xml:lang="en">'
    div += "".join(f"<p>{line}</p>" for line in lines) + "</div>"
    qr["text"] = {"status": "additional", "div": div}
    composition = fixture.record(pattern, baseline)
    composition["content"][0]["data"]["items"][0]["items"][0]["value"]["value"] = own == "yes"
    return {"sample": sample, "response": qr, "composition": composition}


def compare(raw, order, sources, files, pairs):
    bundle = decode(raw)
    report = bundle["report"]
    require(compact(bundle) == raw and bundle["request"] == selections(order) and bundle["policy"] == POLICY
            and bundle["status"] == "review" and bundle["clinicalApproval"] is False
            and report["sourceReconstruction"] is report["standaloneEquivalent"] is False
            and report["semanticEquivalence"] == report["behaviouralEquivalence"] == "not-assessed"
            and report["externalValidation"] == "not-run-in-core" and report["bidirectionalReplay"] is True
            and report["transferPolicy"] == "absence-narrative/1.0.0" and report["verifiedClinicalBindings"] == 0)
    require(report["modelFileSha256"] == digest(sources["sourceSha256"])
            and report["executionTemplateSha256"] == digest(sources["executionSha256"]))
    wanted = expected(order, decode(sources["sampleSha256"]), decode(files["family-history.json"]),
                      decode(files["composition.json"]))
    for name, value in wanted.items():
        require(canonical(bundle[name]) == canonical(value))
    sample = wanted["sample"]
    execution = decode(sources["executionSha256"])
    execution["sampleSha256"] = digest(canonical(sample))
    parts = {"execution": compact(execution), "model": canonical(decode(sources["sourceSha256"])),
             "sample": canonical(sample)}
    for fmt, name, instance in (("sdc", "questionnaire", "response"), ("opt", "opt", "composition")):
        native, manifest = pairs[fmt]
        data = compact(bundle[instance])
        parts.update({name: native, instance: data, fmt + "Manifest": manifest,
                      fmt + "Context": fixture.context(fmt, data, manifest, sample)})
    require(set(bundle) == set(parts) | {"policy", "request", "report", "clinicalApproval", "status"})
    for name, data in parts.items():
        require(data == (bundle[name].encode() if name == "opt" else compact(bundle[name])))
        require(digest(data) == report[("definition" if name == "model" else name) + "Sha256"])
    return bundle


def controls(run, path):
    template = selections("ab")
    first, second = template["relatives"]
    altered = {"missing": {**template, "personal": None}, "duplicate": {**template, "relatives": [first, first]},
               "empty": {**template, "relatives": []}, "rebind": {**template, "execution": {}},
               "false-marker": {**template, "relatives": [first, {**second, "choice": False}]},
               "two-answers": {**template, "relatives": [{**first, "booleanValue": False}, second]}}
    for value in altered.values():
        path.write_bytes(compact(value))
        require(run("family-interview", path, status=3) == compact({"error": "INTERVIEW_REQUEST"}))
    return list(altered)


def evaluate(directory, folder):
    files, sources = clinical.inputs(directory)
    template, metadata, tree = clinical.expected(files, sources)
    require(clinical.compare(decode(files["composition.json"]), metadata, tree) == "matched")
    pairs = review.mappings(files)
    run = launcher()
    bundles, outputs, evidence = {}, {}, {}
    for name in CASES:
        if name == "abc":
            path = ROOT / "examples/family-interview/choices.json"
            require(decode(read(path)) == selections(name))
        else:
            path = folder / "choices"
            path.write_bytes(compact(selections(name)))
        raw = run("family-interview", path)
        bundle = bundles[name] = compare(raw, name, sources, files, pairs)
        report = bundle["report"]
        evidence[name] = {"reviewSha256": digest(raw), **{k + "Sha256": report[k + "Sha256"]
                          for k in ("sample", "response", "composition", "execution", "sdcContext", "optContext")}}
        outputs[name] = raw
    require(review.by_event(bundles["abc"]["sample"]) == review.by_event(bundles["cba"]["sample"]))
    blocked = controls(run, folder / "choices")
    records = review.inspect_records(folder, files, template, {k: b["composition"] for k, b in bundles.items()})
    for result in records.values():
        require(canonical(result) == canonical({"rmViolations": 0, "templateViolations": 0, "directOpt": "matched"}))
    tools = hl7.prepare(folder)
    (folder / "form.json").write_bytes(files["family-history.json"])
    for key, bundle in bundles.items():
        (folder / (key + ".json")).write_bytes(compact(bundle["response"]))
    outcomes = linked.hl7_outcomes(folder, list(bundles), False, "en")
    return {"policy": POLICY, "date": review.DAY, "scope": "synthetic-only", "clinicalApproval": False,
            "semanticEquivalence": "not-assessed", "priorEvidenceSha256": digest(read(review.EVIDENCE)),
            "cases": evidence, "requestRefusals": blocked, "nativeChecks": ["choices", "context", "narrative"],
            "sdk": {"tools": decode(read(clinical.EVIDENCE))["tools"], "results": records},
            "hl7": {"validator": tools["validator"], "fhir": tools["fhir"], "http": False,
                    "englishFragmentSha256": tools["singleCodeFragmentSha256"]["en"],
                    "linkedR4": hl7.collect(outcomes, {name: [] for name in bundles})}}, outputs


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    cli.add_argument("directory", type=Path, help="Five files staged by the absence and composition checks")
    mode = cli.add_mutually_exclusive_group(required=True)
    mode.add_argument("--report", action="store_true")
    mode.add_argument("--check", action="store_true")
    mode.add_argument("--stage", type=Path, help="Write verified synthetic reviews to a new private directory")
    args = cli.parse_args()
    os.umask(0o077)
    try:
        with TemporaryDirectory() as tmp:
            evidence, outputs = evaluate(args.directory, Path(tmp))
            record(EVIDENCE, evidence, args.report)
        if args.stage:
            args.stage.mkdir(mode=0o700)
            for name, raw in outputs.items():
                (args.stage / (name + ".json")).write_bytes(raw)
        if not args.report:
            print("Seven synthetic family interviews matched both validators and the independent readings.")
    except (ValueError, TypeError, KeyError, IndexError, OSError, AttributeError, etree.LxmlError,
            BadZipFile, subprocess.SubprocessError):
        sys.exit("Interview check failed. Verify fixture pins, evidence, build and offline caches.")
