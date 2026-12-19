"""Reconcile hand-declared family identities with both native formats and their independent validators."""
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
import validate_absence as linked
import validate_composition as clinical
import validate_narrative as hl7
from validate import decode, read
from verify import ROOT, compact, digest, launcher, record, require
from verify_scoped import canonical, checked

EVIDENCE = HERE / "family-review.json"
DAY = "2026-12-19"
FORMATS = ("sdc", "opt")


def mappings(files):
    pins = decode(read(HERE / "absence-evidence.json"))["formats"]
    pairs = {}
    for fmt, name in zip(FORMATS, ("family-history.json", "family-history.opt"), strict=True):
        raw = read(ROOT / f"examples/absence-manifests/{fmt}.json")
        require(digest(raw) == pins[fmt]["manifestSha256"])
        manifest = decode(raw)
        branch = manifest["branch"]
        require(branch["fieldId"] == "related" and branch["groupId"] == "family"
                and branch["absence"]["reasons"] == [fixture.REASON])
        links = {n["id"]: n["key"] for n in manifest["structure"]["links"]}
        require(links["family"] == ("family" if fmt == "sdc" else fixture.PATH))
        for r in fixture.HISTORY.values():
            require(links[r.link] == (r.link if fmt == "sdc" else fixture.PATH + f"/items[{r.node}]/value"))
        require(branch["markers"] == [
            {"id": "bridge-absent", "state": "collection-absent", "key": links["bridge-absent"]},
            {"id": "bridge-reason-1", "state": "reason", "reasonIndex": 0, "key": links["bridge-reason-1"]}])
        pairs[fmt] = files[name], raw
    return pairs


def by_event(sample):
    """Compare intact repeats independently of sibling order, preserving every field and parent."""
    groups = {}
    group = None
    for row in sample["occurrences"][2:]:
        if row["clinicalId"] == "family":
            group = row
            key = (row["context"]["subjectId"], row["context"]["eventId"])
            require(key not in groups and row["context"]["respondent"] == "index")
            groups[key] = [group]
        else:
            require(group is not None and row["clinicalId"] == "related"
                    and row["parentId"] == group["id"] and len(groups[key]) == 1)
            groups[key].append(row)
    require(groups and all((len(v) == 2) is v[0]["collectionPresent"] for v in groups.values()))
    return {key: canonical(rows) for key, rows in groups.items()}


def transfer(run, folder, pair, fmt, data, identities, execution, refusal=None):
    def save(name, raw):
        target = folder / name
        target.write_bytes(raw)
        return target

    source, manifest = pair
    layout = ["clinical-order"] if fmt == "opt" else []
    raw = run("absence", "record-transfer", fmt, "extended", DAY, save("definition", source),
              save("manifest", manifest), digest(manifest), save("data", data), save("context", identities),
              digest(identities), save("execution", execution), digest(execution), *layout, status=3 if refusal else 0)
    result = checked(raw, refusal)
    report = result["report"]
    require(report["policy"] == "absence-record/1.0.0" and report["contextSha256"] == digest(identities)
            and report["sourceDataSha256"] == digest(data) and report["executionSha256"] == digest(execution))
    if refusal:
        require(report["failedOperation"] in ("encode", "decode")
                and report["failure"]["issues"][0]["code"] == refusal)
    return result


def correct(run, folder, pairs, sources, inputs):
    model = decode(sources["sourceSha256"])
    original = decode(sources["sampleSha256"])
    header = decode(sources["executionSha256"])
    samples, evidence, exports = {}, {}, {}
    for order in fixture.ORDERS:
        sample = samples[order] = fixture.declaration(order, original)
        if order == "ab":
            require(canonical(sample) == canonical(original))
        execution = compact({**header, "sampleSha256": digest(canonical(sample))})
        sides = {}
        assets = {"sample.json": canonical(sample), "execution.json": execution}
        for fmt in FORMATS:
            data = compact(inputs[fmt][order])
            ctx = fixture.context(fmt, data, pairs[fmt][1], sample)
            sides[fmt] = data, ctx
            assets["response.json" if fmt == "sdc" else "composition.json"] = data
            assets[fmt + "-context.json"] = ctx
        for fmt, target in (FORMATS, FORMATS[::-1]):
            out = transfer(run, folder, pairs[fmt], fmt, *sides[fmt], execution)
            require(canonical(out["model"]) == canonical(model) and canonical(out["sample"]) == canonical(sample)
                    and out["report"]["declaredPropertiesEqual"] is True
                    and out["report"]["sampleDeclarationsEqual"] is True
                    and out["report"]["verifiedClinicalBindings"] == 0)
            require(by_event(out["sample"]) == by_event(sample))
            definition = compact(out["definition"]) if target == "sdc" else out["definition"].encode()
            require((definition, compact(out["manifest"])) == pairs[target]
                    and (compact(out["data"]), compact(out["context"])) == sides[target])
            assets["to-" + target + ".json"] = compact(out)
        exports[order] = assets
        evidence[order] = {"order": list(order), "sha256": {k: digest(v) for k, v in assets.items()}}
    for first, second in (("abc", "cba"), ("acd", "adc")):
        require(by_event(samples[first]) == by_event(samples[second])
                and canonical(samples[first]) != canonical(samples[second]))
        for name in ("composition.json", "response.json", "execution.json", "opt-context.json", "sdc-context.json"):
            require(exports[first][name] != exports[second][name])
    return evidence, exports


def refusals(run, folder, pairs, inputs, exports):
    # Unchanged A,C,D subject order. The exchanged values have precisely the same native bytes
    # as the valid A,D,C review above. The ordered context and the execution record disambiguate.
    required = {"sdc": {"no-value": "QR_ITEM", "omitted": "QR_ITEM"}, "opt": {}}
    common = {"false-marker": "MARKER_MUST_BE_TRUE", "exchanged": "SAMPLE_LOCK"}
    result = {}
    for fmt in FORMATS:
        baseline = exports["acd"]
        swapped = exports["adc"]
        ids = fmt + "-context.json"
        session = baseline["execution.json"]
        details = result[fmt] = {}
        for name, value in inputs[fmt].items():
            if name in fixture.ORDERS:
                continue
            raw = compact(value)
            ctx = compact({**decode(baseline[ids]), "nativeSha256": digest(raw)})
            default = "QR_ANSWER" if fmt == "sdc" else "ABSENCE_COMPOSITION_ITEM"
            reason = common.get(name, required[fmt].get(name, default))
            refusal = transfer(run, folder, pairs[fmt], fmt, raw, ctx, session, reason)
            details[name] = {"sha256": digest(raw), "contextSha256": digest(ctx),
                             "phase": refusal["report"]["failedOperation"], "blocked": reason}
        require(compact(inputs[fmt]["exchanged"]) == compact(inputs[fmt]["adc"]))
        # A real companion for a differently ordered sample cannot be paired with the old execution record.
        failure = transfer(run, folder, pairs[fmt], fmt, compact(inputs[fmt]["adc"]),
                           swapped[ids], session, "EXECUTION_BINDING")
        details["different-session"] = {"phase": failure["report"]["failedOperation"], "blocked": "EXECUTION_BINDING"}
    return result


def cases(files):
    form = decode(files["family-history.json"])
    template = decode(files["composition.json"])
    inputs = {"sdc": {k: fixture.response(k, form) for k in fixture.ORDERS},
              "opt": {k: fixture.record(k, template) for k in fixture.ORDERS}}
    require(compact(inputs["sdc"]["ab"]) == files["response.json"]
            and compact(inputs["opt"]["ab"]) == files["composition.json"])
    for fmt, rows in inputs.items():
        rows.update(fixture.adverse(fmt, rows["acd"]))
    return inputs


def inspect_records(folder, files, template, records):
    """Return measured outcomes. Callers check them against their own independent expectations."""
    cache = Path(os.environ.get("COMPARISON_CACHE", ROOT.parent / "bridge-comparison-cache")).resolve()
    sdk = clinical.SDK
    schema, jars = sdk["prepare"](cache, False)
    opt = files["family-history.opt"]
    schema.assertValid(clinical.OPT["parse"](opt))
    inspect = sdk["compile_probe"](str(folder), jars)
    observed = inspect(opt.decode(), {k: compact(v).decode() for k, v in records.items()})
    require(observed["templateId"] == template.findtext("template_id/value") and observed["webTemplate"] == "2.3"
            and observed["samples"].keys() == records.keys())
    results = {}
    for name, data in records.items():
        row = sdk["CHECKS"]["results"](template, compact(data), observed["samples"][name])
        require(row.pop("readback") == row.pop("numericPolicy") == "matched" and row.pop("decimalScaleChanges") == 0)
        results[name] = row
    return results


def check_records(folder, files, template, records):
    results = inspect_records(folder, files, template, records)
    for name, row in results.items():
        rm = int(name in {"omitted", "no-value", "value-and-reason", "wrong-group", "reason-alone"})
        wt = None if rm else int(name in {"masked", "with-reason"})
        direct = ("matched" if name in (*fixture.ORDERS, "exchanged", "false-marker", "value-and-reason")
                  else "existence")
        require(canonical(row) == canonical({"rmViolations": rm, "templateViolations": wt, "directOpt": direct}))
    return results


def check_responses(folder, form, responses):
    tools = hl7.prepare(folder)
    (folder / "form.json").write_bytes(form)
    for name, data in responses.items():
        (folder / (name + ".json")).write_bytes(compact(data))
    expected = {name: [hl7.DOM] for name in responses}
    group = "QuestionnaireResponse.item[0].item[2]"
    expected["omitted"].append(("error", "QUESTIONNAIRE_QR_ITEM_GROUP_REQUIRED", group))
    extension = group + ".item[0].answer[0].value.ofType(boolean).extension[0].value.ofType(code)"
    for code in ("UNABLE_TO_INFER_CODESYSTEM", "Terminology_TX_NoValid_16"):
        expected["local-code"].append(("error", code, extension))
    outcome = linked.hl7_outcomes(folder, list(responses), False, "en")
    return {"validator": tools["validator"], "englishFragmentSha256": tools["singleCodeFragmentSha256"]["en"],
            "fhir": tools["fhir"], "questionnaire": tools["questionnaire"], "terminologyServer": False,
            "http": False, "linkedR4": hl7.collect(outcome, expected)}


def evaluate(directory, folder):
    files, sources = clinical.inputs(directory)
    template, metadata, original_tree = clinical.expected(files, sources)
    require(clinical.compare(decode(files["composition.json"]), metadata, original_tree) == "matched")
    inputs = cases(files)
    pairs = mappings(files)
    run = launcher()
    transfers, exports = correct(run, folder, pairs, sources, inputs)
    blocked = refusals(run, folder, pairs, inputs, exports)
    sdk = check_records(folder, files, template, inputs["opt"])
    fhir = check_responses(folder, files["family-history.json"], inputs["sdc"])
    result = {"scope": "synthetic-family-history-independent-checks", "date": DAY, "clinicalApproval": False,
              "semanticEquivalence": "not-assessed", "behaviouralEquivalence": "not-assessed",
              "policy": "absence-record/1.0.0", "baselineSha256": digest(read(clinical.EVIDENCE)),
              "inputs": {k: digest(v) for k, v in files.items()}, "respondent": "index",
              "patientBoolean": False, "reason": fixture.REASON,
              "relatives": {k: vars(v) for k, v in fixture.HISTORY.items()},
              "reorderedIntact": [["abc", "cba"], ["acd", "adc"]],
              "sameNativeDifferentAttribution": ["adc", "exchanged"],
              "bothDirections": transfers, "blocked": blocked,
              "sdk": {"tools": decode(read(clinical.EVIDENCE))["tools"], "results": sdk}, "hl7": fhir}
    return result, exports


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    cli.add_argument("directory", type=Path, help="Five pinned files staged by verify_composition.py")
    mode = cli.add_mutually_exclusive_group(required=True)
    mode.add_argument("--report", action="store_true")
    mode.add_argument("--check", action="store_true")
    mode.add_argument("--stage", type=Path, help="Write the verified synthetic transfers to a new directory")
    args = cli.parse_args()
    os.umask(0o077)
    try:
        with TemporaryDirectory() as tmp:
            evidence, outputs = evaluate(args.directory, Path(tmp))
            record(EVIDENCE, evidence, args.report)
        if args.stage:
            args.stage.mkdir()
            for name, files in outputs.items():
                (args.stage / name).mkdir()
                for filename, data in files.items():
                    (args.stage / name / filename).write_bytes(data)
        if not args.report:
            print("Five ordered histories transferred both ways. Assignment, absence and native validator controls matched.")
    except (ValueError, TypeError, LookupError, OSError, AttributeError, etree.LxmlError, BadZipFile, subprocess.SubprocessError):
        sys.exit("Family review failed. Check the five pins, evidence, core build and offline validator caches.")
