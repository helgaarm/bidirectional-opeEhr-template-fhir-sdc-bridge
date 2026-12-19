"""Test hand-authored records against the exact synthetic family definitions and offline validators."""
import argparse
from copy import deepcopy
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from zipfile import BadZipFile

from lxml import etree

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import review_family
import validate_absence as linked
import validate_composition as clinical
import validate_narrative as hl7
from test_constraints import clinical_hash, validator
from validate import decode, read
from verify import ROOT, compact, digest, launcher, record, require
from verify_absence import expected_context
from verify_scoped import canonical, checked

EVIDENCE = HERE / "independent-records.json"
DAY = "2026-12-19"
POLICY = "absence-record/1.0.0"


def interview(model):
    """Ordered facts supplied separately from either native input. The patient reports every answer."""
    rows = [
        {"id": "period", "clinicalId": "history", "collectionPresent": True,
         "context": {"eventId": "interval", "subjectId": "patient-p", "subjectRole": "patient",
                     "respondent": "patient-p", "provenance": "interview",
                     "effective": {"start": "2022-08-01", "end": "2026-01-01"}}},
        {"id": "patient-answer", "clinicalId": "personal", "parentId": "period", "booleanValue": True},
        {"id": "first", "clinicalId": "family", "parentId": "period", "collectionPresent": True,
         "context": {"eventId": "report-x", "subjectId": "relative-x", "subjectRole": "relative",
                     "respondent": "patient-p", "provenance": "interview", "effective": {"at": "2025-03-20"}}},
        {"id": "answer-x", "clinicalId": "related", "parentId": "first", "booleanValue": False},
        {"id": "second", "clinicalId": "family", "parentId": "period", "collectionPresent": True,
         "context": {"eventId": "report-y", "subjectId": "relative-y", "subjectRole": "relative",
                     "respondent": "patient-p", "provenance": "interview", "effective": {"at": "2022-12-19"}}},
        {"id": "answer-y", "clinicalId": "related", "parentId": "second", "booleanValue": True}]
    sample = {"schemaVersion": "0.3.0", "modelId": "family-history", "modelVersion": "1.0.0",
              "clinicalSha256": clinical_hash(model), "occurrences": rows}
    execution = {"schemaVersion": "1.0.0", "policy": "absence-execution/1.0.0",
                 "definitionSha256": digest(canonical(model)), "sampleSha256": digest(canonical(sample)),
                 "indexSubjectId": "patient-p", "composerName": "Synthetic historian",
                 "startTime": "2026-12-10T11:30:00+01:00", "language": "en", "territory": "NO",
                 "categoryCode": "433", "category": "event", "settingCode": "238", "setting": "other care",
                 "rmVersion": "1.1.0", "subjectRole": "PARTY_SELF", "encoding": "UTF-8"}
    require(validator("clinical-sample").is_valid(sample) and validator("absence-execution").is_valid(execution))
    return sample, compact(execution)


def response():
    """A plain R4 response to the pinned synthetic draft Questionnaire."""
    return {"resourceType": "QuestionnaireResponse", "status": "in-progress",
            "questionnaire": "https://example.org/fhir/Questionnaire/bridge-absence-36527a723da9915493cce8ca|1.0.0",
            "language": "en", "item": [{"linkId": "history", "item": [
                {"linkId": "personal", "answer": [{"valueBoolean": True}]},
                {"linkId": "family", "item": [{"linkId": "related", "answer": [{"valueBoolean": False}]}]},
                {"linkId": "family", "item": [{"linkId": "related", "answer": [{"valueBoolean": True}]}]}]}]}


def composition():
    """Author the whole RM record, including both archetype roots, without a generated header or tree."""
    def phrase(system, code):
        return {"_type": "CODE_PHRASE", "terminology_id": {"_type": "TERMINOLOGY_ID", "value": system},
                "code_string": code}

    def named(kind, name, node):
        return {"_type": kind, "name": {"_type": "DV_TEXT", "value": name}, "archetype_node_id": node}

    def root(kind, name, node, template=None):
        obj = named(kind, name, node)
        details = obj["archetype_details"] = {
            "_type": "ARCHETYPED", "archetype_id": {"_type": "ARCHETYPE_ID", "value": node}}
        if template:
            details["template_id"] = {"_type": "TEMPLATE_ID", "value": template}
        details["rm_version"] = "1.1.0"
        obj["language"] = phrase("ISO_639-1", "en")
        return obj

    def symptom(node, value):
        return named("ELEMENT", "Prior symptom", node) | {"value": {"_type": "DV_BOOLEAN", "value": value}}

    record = root("COMPOSITION", "Synthetic history by subject", "openEHR-EHR-COMPOSITION.bridge_draft_df64fd6271b88a7d.v0",
                  "bridge-draft-df64fd6271b88a7d.v0")
    record["territory"] = phrase("ISO_3166-1", "NO")
    record["category"] = {"_type": "DV_CODED_TEXT", "value": "event", "defining_code": phrase("openehr", "433")}
    record["composer"] = {"_type": "PARTY_IDENTIFIED", "name": "Synthetic historian"}
    record["context"] = {"_type": "EVENT_CONTEXT",
                         "start_time": {"_type": "DV_DATE_TIME", "value": "2026-12-10T11:30:00+01:00"},
                         "setting": {"_type": "DV_CODED_TEXT", "value": "other care",
                                     "defining_code": phrase("openehr", "238")}}
    entry = root("EVALUATION", "Evaluation", "openEHR-EHR-EVALUATION.bridge_draft_df64fd6271b88a7d.v0")
    entry["encoding"] = phrase("IANA_character-sets", "UTF-8")
    entry["subject"] = {"_type": "PARTY_SELF"}
    history = named("CLUSTER", "Reported history", "at0002")
    history["items"] = [symptom("at0003", True),
                        named("CLUSTER", "A relative", "at0004") | {"items": [symptom("at0005", False)]},
                        named("CLUSTER", "A relative", "at0004") | {"items": [symptom("at0005", True)]}]
    entry["data"] = named("ITEM_TREE", "Data", "at0001") | {"items": [history]}
    record["content"] = [entry]
    return record


def variants(fmt, exact):
    """Vary serialization, native attribution and a clinical value in isolation."""
    other = deepcopy(exact)
    changed = deepcopy(exact)
    if fmt == "sdc":
        patient = {"identifier": {"system": "https://example.org/patients", "value": "patient-q"}}
        other.update(subject=patient, source=patient, authored="2026-12-10T12:15:00+01:00")
        changed["item"][0]["item"][0]["answer"][0]["valueBoolean"] = False
    else:
        other["content"][0]["subject"]["external_ref"] = {
            "_type": "PARTY_REF", "namespace": "local", "type": "PERSON",
            "id": {"_type": "GENERIC_ID", "scheme": "synthetic", "value": "patient-q"}}
        changed["content"][0]["data"]["items"][0]["items"][0]["value"]["value"] = False
    # Keep the resource discriminator first and every array untouched.
    first, *rest = exact
    reordered = {k: exact[k] for k in [first, *reversed(rest)]}
    cases = {"exact": compact(exact), "whitespace": json.dumps(exact, indent=2).encode(),
             "member-order": compact(reordered), "other-patient": compact(other), "changed-answer": compact(changed)}
    require(len(set(cases.values())) == len(cases))
    for key, raw in cases.items():
        require((canonical(decode(raw)) == canonical(exact)) == (key in {"exact", "whitespace", "member-order"}))
    return cases


def match_interview(fmt, raw, sample, form, header):
    """Check paths, ordered typed answers and the whole envelope without a bridge receipt."""
    data = decode(raw)
    root, own, first, x, second, y = sample["occurrences"]
    require(root["id"] == own["parentId"] == first["parentId"] == second["parentId"]
            and x["parentId"] == first["id"] != second["id"] == y["parentId"])
    expected = [(r["clinicalId"], r["booleanValue"]) for r in (own, x, y)]
    if fmt == "sdc":
        linked.check_answers(linked.response_answers(form, data), expected)
        return
    tree = data["content"][0].pop("data")
    require(canonical(data) == canonical(header))

    def unpack(node, kind, code, text):
        prop = "value" if kind == "ELEMENT" else "items"
        require(set(node) == {"_type", "name", "archetype_node_id", prop} and node["_type"] == kind
                and node["name"] == {"_type": "DV_TEXT", "value": text} and node["archetype_node_id"] == code)
        if prop == "items":
            require(type(node[prop]) is list)
            return node[prop]
        value = node[prop]
        require(set(value) == {"_type", "value"} and value["_type"] == "DV_BOOLEAN")
        return value["value"]

    history, = unpack(tree, "ITEM_TREE", "at0001", "Data")
    personal, a, b = unpack(history, "CLUSTER", "at0002", "Reported history")
    answers = [[("personal", unpack(personal, "ELEMENT", "at0003", "Prior symptom"))]]
    for relative in (a, b):
        field, = unpack(relative, "CLUSTER", "at0004", "A relative")
        answers.append([("related", unpack(field, "ELEMENT", "at0005", "Prior symptom"))])
    linked.check_answers(answers, expected)


def transfer(run, folder, fmt, pair, data, context, execution, refusal=None, missing=()):
    """Empty files stand in for missing attachments. Retain the independently expected pins."""
    definition, manifest = pair

    def save(name, raw):
        path = folder / name
        path.write_bytes(b"" if name in missing else raw)
        return path

    layout = ["clinical-order"] if fmt == "opt" else []
    raw = run("absence", "record-transfer", fmt, "extended", DAY, save("definition", definition),
              save("manifest", manifest), digest(manifest), save("data", data), save("context", context),
              digest(context), save("execution", execution), digest(execution), *layout, status=3 if refusal else 0)
    result = checked(raw, refusal)
    report = result["report"]
    require(report["policy"] == POLICY and report["recordValidation"] == "independent-check-required"
            and report["sourceDataSha256"] == digest(data) and report["sourceSha256"] == digest(definition))
    for part, supplied in (("manifest", manifest), ("context", context), ("execution", execution)):
        require(report[part + "Sha256"] == digest(b"" if part in missing else supplied))
    if refusal:
        require(report["failure"]["issues"][0]["code"] == refusal)
        phase = "import" if refusal == "MANIFEST_LOCK" else (
            "encode" if fmt == "sdc" and refusal == "EXECUTION_LOCK" else "decode")
        require(report["failedOperation"] == phase)
        return {"phase": phase, "blocked": refusal}
    return result


def successful(result, target, pair, data, context, model, sample):
    report = result["report"]
    definition = compact(result["definition"]) if target == "sdc" else result["definition"].encode()
    require(canonical(result["model"]) == canonical(model) and canonical(result["sample"]) == canonical(sample)
            and report["targetFormat"] == target and report["verifiedClinicalBindings"] == 0
            and report["declaredPropertiesEqual"] is report["sampleDeclarationsEqual"] is True
            and report["sampleSha256"] == digest(canonical(sample))
            and (definition, compact(result["manifest"])) == pair
            and (compact(result["data"]), compact(result["context"])) == (data, context))
    require([report[k] for k in ("targetNativeSha256", "targetManifestSha256", "targetDataSha256",
                                 "targetContextSha256")] == [digest(v) for v in (*pair, data, context)])
    return {"to": target, "sameOrderedSample": True, "matchedTarget": ["definition", "manifest", "data", "context"],
            "receiptSha256": digest(compact(result))}


def replay(folder, pairs, inputs, model, sample, execution):
    run = launcher()
    contexts = {fmt: compact(expected_context(fmt, pairs[fmt][1], cases["exact"], sample))
                for fmt, cases in inputs.items()}
    schema = validator("absence-context")
    require(all(schema.is_valid(decode(ctx)) for ctx in contexts.values()))
    directions = {}
    for fmt, target in (("sdc", "opt"), ("opt", "sdc")):
        cases, ctx = inputs[fmt], contexts[fmt]
        args = (run, folder, fmt, pairs[fmt])
        result = transfer(*args, cases["exact"], ctx, execution)
        row = directions[fmt] = successful(result, target, pairs[target], inputs[target]["exact"],
                                            contexts[target], model, sample)
        row["contextSha256"] = digest(ctx)
        row["dataSha256"] = {name: digest(raw) for name, raw in cases.items()}
        blocked = row["refusals"] = {}
        for name, missing, reason in (
                ("no-companions", ("manifest", "context", "execution"), "MANIFEST_LOCK"),
                ("no-context", ("context",), "CONTEXT_LOCK"),
                ("no-execution", ("execution",), "EXECUTION_LOCK")):
            blocked[name] = transfer(*args, cases["exact"], ctx, execution, reason, missing)

        # Unchanged answers for a different patient. First try borrowing the entire original context.
        blocked["borrowed-context"] = transfer(*args, cases["other-patient"], ctx, execution, "DATA_LOCK")
        # Then make transport checks succeed. Retain the declared sample, manifest and execution.
        header = "QR_HEADER" if fmt == "sdc" else "ABSENCE_COMPOSITION_HEADER"
        for name, reason in (("other-patient", header), ("whitespace", "NATIVE_REPLAY"),
                             ("member-order", "NATIVE_REPLAY"), ("changed-answer", "SAMPLE_LOCK")):
            repinned = compact({**decode(ctx), "nativeSha256": digest(cases[name])})
            blocked[name] = transfer(*args, cases[name], repinned, execution, reason)
            blocked[name]["contextSha256"] = digest(repinned)
    return directions


def check_responses(folder, form, cases):
    """Submit the original bytes of every variation, including the two serialization controls."""
    tools = hl7.prepare(folder)
    (folder / "form.json").write_bytes(form)
    for name, raw in cases.items():
        (folder / (name + ".json")).write_bytes(raw)
    outcomes = linked.hl7_outcomes(folder, list(cases), False, "en")
    return {"validator": tools["validator"], "lockSha256": tools["lockSha256"], "fhir": tools["fhir"],
            "questionnaire": tools["questionnaire"], "englishFragmentSha256": tools["singleCodeFragmentSha256"]["en"],
            "http": False, "terminologyServer": False,
            "linkedR4": hl7.collect(outcomes, {name: [hl7.DOM] for name in cases})}


def check_compositions(folder, opt, template, cases):
    cache = Path(os.environ.get("COMPARISON_CACHE", ROOT.parent / "bridge-comparison-cache")).resolve()
    sdk = clinical.SDK
    schema, jars = sdk["prepare"](cache, False)
    schema.assertValid(clinical.OPT["parse"](opt))
    inspect = sdk["compile_probe"](str(folder), jars)
    observed = inspect(opt.decode(), {k: raw.decode() for k, raw in cases.items()})
    require(observed["templateId"] == template.findtext("template_id/value") and observed["webTemplate"] == "2.3"
            and observed["archetypeId"] == template.findtext("definition/archetype_id/value")
            and observed["samples"].keys() == cases.keys())
    rows = {}
    for name, raw in cases.items():
        row = sdk["CHECKS"]["results"](template, raw, observed["samples"][name])
        require(canonical(row) == canonical({"readback": "matched", "decimalScaleChanges": 0,
                "rmViolations": 0, "templateViolations": 0, "directOpt": "matched", "numericPolicy": "matched"}))
        rows[name] = row
    tools = clinical.OPT["tool_versions"]() | {"archie": "3.13.0", "extraRuntimeLockSha256": digest(read(sdk["EXTRA"]))}
    return {"tools": tools, "webTemplate": observed["webTemplate"], "results": rows}


def evaluate(directory, folder):
    files, sources = clinical.inputs(directory)
    template, metadata, tree = clinical.expected(files, sources)
    require(clinical.compare(decode(files["composition.json"]), metadata, tree) == "matched")
    model = decode(sources["sourceSha256"])
    sample, execution = interview(model)
    pairs = review_family.mappings(files)
    inputs = {"sdc": variants("sdc", response()), "opt": variants("opt", composition())}
    form = decode(files["family-history.json"])
    header = clinical.header(template, decode(execution))
    for fmt, name in (("sdc", "response.json"), ("opt", "composition.json")):
        require(all(raw != files[name] for raw in inputs[fmt].values()))
        for key in ("exact", "whitespace", "member-order"):
            match_interview(fmt, inputs[fmt][key], sample, form, header)
    directions = replay(folder, pairs, inputs, model, sample, execution)
    sdk = check_compositions(folder, files["family-history.opt"], template, inputs["opt"])
    fhir = check_responses(folder, files["family-history.json"], inputs["sdc"])
    return {"date": DAY, "scope": "hand-authored-synthetic-family-records", "policy": POLICY,
            "clinicalApproval": False, "standaloneEquivalent": False, "attributionVerified": False,
            "semanticEquivalence": "not-assessed", "behaviouralEquivalence": "not-assessed",
            "baselineSha256": digest(read(HERE / "composition-evidence.json")),
            "stagedSha256": {k: digest(v) for k, v in files.items()},
            "manifestSha256": {k: digest(v[1]) for k, v in pairs.items()},
            "sampleSha256": digest(canonical(sample)), "executionSha256": digest(execution),
            "occurrences": len(sample["occurrences"]), "equalJson": ["exact", "whitespace", "member-order"],
            "transfers": directions, "sdk": sdk, "hl7": fhir}


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    cli.add_argument("directory", type=Path, help="Five pinned drafts from verify_composition.py --stage")
    mode = cli.add_mutually_exclusive_group(required=True)
    mode.add_argument("--report", action="store_true", help="Print proposed evidence without updating pins")
    mode.add_argument("--check", action="store_true", help="Compare every result against the pinned evidence")
    args = cli.parse_args()
    os.umask(0o077)
    try:
        with TemporaryDirectory() as tmp:
            record(EVIDENCE, evaluate(args.directory, Path(tmp)), args.report)
        if not args.report:
            print("Hand-authored synthetic records transferred both ways. All refusals and validator outcomes matched.")
    except (OSError, TypeError, ValueError, LookupError, AttributeError, etree.LxmlError, BadZipFile,
            subprocess.SubprocessError):
        sys.exit("Record evidence differs. Check the five staged pins, core classes and locked offline validator caches.")
