"""Validate three different answer states in the same repeating family group, in both directions."""
import argparse
from copy import deepcopy
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

from lxml import etree

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import validate_absence as linked
import validate_composition as clinical
from validate import read, decode
from verify import DATE, ROOT, compact, digest, launcher, record, require
from verify_scoped import canonical, checked

EVIDENCE = HERE / "family-repeats.json"


def append_relative(sample, response, suffix, day, answer):
    # Independent synthetic declarations. The absent collection before this answer has no child ID.
    group = "family-" + suffix
    sample["occurrences"].extend([
        {"id": group, "clinicalId": "family", "parentId": "interview", "collectionPresent": True,
         "context": {"eventId": "event-relative-" + suffix, "subjectId": "relative-" + suffix,
                     "subjectRole": "relative", "respondent": "index", "provenance": "interview",
                     "effective": {"at": day}}},
        {"id": "answer-" + suffix, "clinicalId": "related", "parentId": group, "booleanValue": answer}])
    response["item"][0]["item"].append(
        {"linkId": "family", "item": [{"linkId": "related", "answer": [{"valueBoolean": answer}]}]})


def transfer(run, folder, model, sample, fmt, definition, data, header, overflow=False):
    def save(name, value):
        path = folder / name
        path.write_bytes(value)
        return path

    sample_pin = digest(canonical(sample))
    execution = compact({**header, "sampleSha256": sample_pin})
    context = decode(read(ROOT / "examples/absence-contexts" / (fmt + ".json")))
    context.update(nativeSha256=digest(data), sampleSha256=sample_pin,
                   rows=[{k: row[k] for k in ("id", "context") if k in row} for row in sample["occurrences"]])
    manifest = read(ROOT / "examples/absence-manifests" / (fmt + ".json"))
    require(digest(manifest) == context["manifestSha256"])
    layout = ["clinical-order"] if fmt == "opt" else []
    raw = run("absence", "record-transfer", fmt, "extended", DATE, save("definition", definition),
              save("manifest", manifest), digest(manifest), save("data", data), save("context", compact(context)),
              digest(compact(context)), save("execution", execution), digest(execution), *layout,
              status=3 if overflow else 0)
    if overflow:
        return checked(raw, "COLLECTION_COUNT")["report"]["issues"][-1]["code"]
    result = checked(raw)
    require(canonical(result["model"]) == canonical(model) and canonical(result["sample"]) == canonical(sample))
    require(result["report"]["executionSha256"] == digest(execution))
    return result, context


def evaluate(directory, work):
    files, sources = clinical.inputs(directory)
    template, metadata, tree = clinical.expected(files, sources)
    model = decode(sources["sourceSha256"])
    header = decode(sources["executionSha256"])
    form, opt = files["family-history.json"], files["family-history.opt"]
    require(model["clinical"][2]["occurs"]["max"] == 3 and model["clinical"][0]["collection"]["count"]["max"] == 4)
    label = template.findtext(".//term_definitions[@code='at0005']/items[@id='text']")
    require(label == model["clinical"][3]["label"])
    run, cases, records = launcher(), {}, {}
    for answer in (False, True):
        name = "negative" if not answer else "positive"
        sample = decode(sources["sampleSha256"])
        response = decode(files["response.json"])
        append_relative(sample, response, "c", "2025-06-12", answer)
        native = compact(response)
        forward, identities = transfer(run, work, model, sample, "sdc", form, native, header)
        require(forward["definition"].encode() == opt)
        expected = deepcopy(tree)
        rows = expected["items"][0]["items"]
        third = deepcopy(rows[1])
        third["items"] = [{"_type": "ELEMENT", "archetype_node_id": "at0005",
                           "name": {"_type": "DV_TEXT", "value": label},
                           "value": {"_type": "DV_BOOLEAN", "value": answer}}]
        rows.append(third)
        require(clinical.compare(forward["data"], metadata, expected) == "matched")
        data = compact(forward["data"])
        reverse, opt_context = transfer(run, work, model, sample, "opt", opt, data, header)
        require(canonical(forward["context"]) == canonical(opt_context) and compact(reverse["definition"]) == form
                and compact(reverse["data"]) == native and canonical(reverse["context"]) == canonical(identities))
        linked.check_answers(linked.response_answers(decode(form), reverse["data"]),
                             [("personal", False), (linked.WITHHELD, True), (linked.ABSENT, True), ("related", answer)])
        (work / (name + ".json")).write_bytes(native)
        records[name] = data
        cases[name] = {"thirdAnswer": answer, "sampleSha256": digest(canonical(sample)),
                       "responseSha256": digest(native), "compositionSha256": digest(data),
                       "occurrences": len(sample["occurrences"]), "returnedDeclarations": "matched"}
    require(records["negative"] != records["positive"])
    append_relative(sample, response, "d", "2025-07-12", False)
    excess = transfer(run, work, model, sample, "sdc", form, compact(response), header, overflow=True)

    # Run independent readers only on data matched against our separately built expectations.
    cache = Path(os.environ.get("COMPARISON_CACHE", ROOT.parent / "bridge-comparison-cache")).resolve()
    sdk = clinical.SDK
    schema, jars = sdk["prepare"](cache, False)
    schema.assertValid(clinical.OPT["parse"](opt))
    inspect = sdk["compile_probe"](str(work), jars)
    observations = inspect(opt.decode(), {k: v.decode() for k, v in records.items()})
    require(observations["webTemplate"] == "2.3" and observations["templateId"] == template.findtext("template_id/value"))
    (work / "form.json").write_bytes(form)
    linked.SCOPED["definitions"](work)
    issues = linked.run_hl7(work, list(cases), False)
    for name, raw in records.items():
        row = sdk["CHECKS"]["results"](template, raw, observations["samples"][name])
        clinical.check_counts(name, row["rmViolations"], row["templateViolations"])
        require(row["directOpt"] == row["readback"] == row["numericPolicy"] == "matched")
        xml = clinical.xml_readback(cache, jars, decode(raw))
        cases[name].update(rmViolations=row["rmViolations"], templateViolations=row["templateViolations"],
                           directOpt=row["directOpt"], readback=row["readback"], xmlSha256=xml["xmlSha256"],
                           xmlReadback=xml["sdkTypedReadback"], linkedR4Issues=issues[name])
    return {"scope": "synthetic-family-history-repeats", "clinicalApproval": False,
            "semanticEquivalence": "not-assessed", "optSha256": digest(opt), "formSha256": digest(form),
            "order": ["withheld", "collection-absent", "boolean"], "cases": cases, "fourthRelative": excess}


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    cli.add_argument("directory", type=Path, help="Five reviewed files from verify_composition.py --stage")
    mode = cli.add_mutually_exclusive_group(required=True)
    mode.add_argument("--report", action="store_true")
    mode.add_argument("--check", action="store_true")
    args = cli.parse_args()
    os.umask(0o077)
    try:
        with TemporaryDirectory() as work:
            record(EVIDENCE, evaluate(args.directory, Path(work)), args.report)
        if args.check:
            print("Both three-relative histories passed linked response and COMPOSITION checks. A fourth was refused.")
    except (OSError, TypeError, ValueError, LookupError, AttributeError, etree.LxmlError, subprocess.SubprocessError):
        sys.exit("Family history repeat checks failed. Check the staged examples, evidence and offline tools.")
