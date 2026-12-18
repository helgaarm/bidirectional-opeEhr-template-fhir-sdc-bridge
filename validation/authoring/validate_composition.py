#!/usr/bin/env python3
"""Check the exact synthetic family-history COMPOSITION against its OPT, RM and original sample offline."""
import argparse
from copy import deepcopy
from decimal import InvalidOperation
import json
import os
from pathlib import Path
import runpy
import subprocess
import sys
from tempfile import TemporaryDirectory

from lxml import etree

HERE = Path(__file__).resolve().parent
ABSENCE = runpy.run_path(str(HERE / "validate_absence.py"))
ROOT, SCOPED, SDK, RM, OPT = (ABSENCE[k] for k in ("ROOT", "SCOPED", "SDK", "RM", "OPT"))
read, decode, digest, check = (ABSENCE[k] for k in ("read", "decode", "digest", "check"))
dump = RM["JSON"]["dump"]
EVIDENCE = HERE / "composition-standards.json"


def inputs(directory):
    """Snapshot and pin every staged file before parsing, including in report mode."""
    pins = decode(read(HERE / "composition-evidence.json"))
    prior = read(HERE / "absence-evidence.json")
    check(digest(prior) == pins["absenceEvidenceSha256"], "previous-evidence")
    previous = decode(prior)
    hashes = {"composition.json": pins["compositionSha256"]}
    for fmt, definition, instance in (("sdc", "family-history.json", "response.json"),
                                      ("opt", "family-history.opt", "items.xml")):
        hashes[definition] = previous["formats"][fmt]["definitionSha256"]
        hashes[instance] = previous["formats"][fmt]["dataSha256"]
    check(not directory.is_symlink() and {p.name for p in directory.iterdir()} == hashes.keys(), "staged-files")

    def trusted(path, expected):
        data = read(path)
        check(len(data) <= 65536 and digest(data) == expected, "fixture-digest")
        return data

    files = {name: trusted(directory / name, pin) for name, pin in hashes.items()}
    sources = {}
    for folder, key in (("clinical-models", "sourceSha256"), ("clinical-samples", "sampleSha256"),
                        ("absence-execution", "executionSha256")):
        if folder != "absence-execution":
            check(previous[key] == pins[key], "changed-source")
        sources[key] = trusted(ROOT / "examples" / folder / "family-history.json", pins[key])
    return files, sources


def header(template, execution):
    """Build the exact expected metadata from the execution declaration and both OPT dictionaries."""
    def phrase(system, code):
        return {"_type": "CODE_PHRASE", "terminology_id": {"_type": "TERMINOLOGY_ID", "value": system},
                "code_string": code}

    def coded(name):
        return {"_type": "DV_CODED_TEXT", "value": execution[name],
                "defining_code": phrase("openehr", execution[name + "Code"])}

    def root(node):
        identifier = node.findtext("archetype_id/value")
        label = node.findtext("term_definitions[@code='at0000']/items[@id='text']")
        return {"_type": node.findtext("rm_type_name"), "archetype_node_id": identifier,
                "name": {"_type": "DV_TEXT", "value": label}, "language": phrase("ISO_639-1", execution["language"]),
                "archetype_details": {"_type": "ARCHETYPED", "rm_version": execution["rmVersion"],
                                      "archetype_id": {"_type": "ARCHETYPE_ID", "value": identifier}}}

    composition = root(template.find("definition"))
    entry = root(template.find("definition/attributes/children"))
    entry.update(encoding=phrase("IANA_character-sets", execution["encoding"]),
                 subject={"_type": execution["subjectRole"]})
    composition["archetype_details"]["template_id"] = {
        "_type": "TEMPLATE_ID", "value": template.findtext("template_id/value")}
    return composition | {"territory": phrase("ISO_3166-1", execution["territory"]), "category": coded("category"),
                          "composer": {"_type": "PARTY_IDENTIFIED", "name": execution["composerName"]},
                          "context": {"_type": "EVENT_CONTEXT", "setting": coded("setting"),
                                      "start_time": {"_type": "DV_DATE_TIME", "value": execution["startTime"]}},
                          "content": [entry]}


def expected(files, sources):
    model, sample, execution = (decode(sources[k]) for k in ("sourceSha256", "sampleSha256", "executionSha256"))
    structure, wanted = ABSENCE["expected"](model, sample)
    check(execution["definitionSha256"] == digest(dump(model)) and execution["sampleSha256"] == digest(dump(sample))
          and execution["indexSubjectId"] == sample["occurrences"][0]["context"]["subjectId"]
          and execution["language"] == model["language"] and execution["subjectRole"] == "PARTY_SELF"
          and execution["rmVersion"] == "1.1.0", "execution")
    form = decode(files["family-history.json"])
    SCOPED["verify_form"](structure, form)
    ABSENCE["check_answers"](ABSENCE["response_answers"](form, decode(files["response.json"])), wanted)
    opt = files["family-history.opt"]
    SCOPED["verify_xml"](structure, opt)
    template = SCOPED["READER"]["_xml"](opt)
    tree, answers = ABSENCE["item_tree"](structure, files["items.xml"])
    ABSENCE["check_answers"](answers, wanted)
    return template, header(template, execution), tree


def compare(source, metadata, tree):
    if len(source["content"]) != 1:
        return "entry-count"
    record = deepcopy(source)
    data = record["content"][0].pop("data")
    # Python equality alone would accept 0 for false and 1 for true.
    if dump(record) != dump(metadata):
        return "metadata"
    return "matched" if dump(data) == dump(tree) else "ordered-data"


def controls(source):
    for name in ("wrong-template-id", "wrong-entry-archetype", "wrong-rm-version", "wrong-subject", "wrong-time",
                 "missing-composer", "duplicate-entry", "wrong-value-type", "string-boolean", "changed-personal",
                 "missing-personal", "duplicate-personal", "swapped", "two-markers", "missing-marker",
                 "missing-marker-value", "false-marker", "unknown-child"):
        record = deepcopy(source)
        entry, = record["content"]
        rows = entry["data"]["items"][0]["items"]
        own, first, second = rows
        marker, = first["items"]
        if name == "wrong-template-id":
            record["archetype_details"]["template_id"]["value"] = "other.v0"
        elif name == "wrong-entry-archetype":
            entry["archetype_details"]["archetype_id"]["value"] = "openEHR-EHR-EVALUATION.other.v0"
        elif name == "wrong-rm-version":
            record["archetype_details"]["rm_version"] = "1.0.4"
        elif name == "wrong-subject":
            entry["subject"] = {"_type": "PARTY_IDENTIFIED", "name": "Other synthetic subject"}
        elif name == "wrong-time":
            record["context"]["start_time"]["value"] = "2026-12-18T11:00:00+01:00"
        elif name == "missing-composer":
            del record["composer"]
        elif name == "duplicate-entry":
            record["content"].append(deepcopy(entry))
        elif name == "wrong-value-type":
            own["value"] = {"_type": "DV_QUANTITY", "magnitude": 1.5, "units": "cm", "precision": 1}
        elif name == "string-boolean":
            own["value"]["value"] = "false"
        elif name == "changed-personal":
            own["value"]["value"] = True
        elif name == "missing-personal":
            del rows[0]
        elif name == "duplicate-personal":
            rows.insert(0, deepcopy(own))
        elif name == "swapped":
            rows[1], rows[2] = second, first
        elif name == "two-markers":
            second["items"].append(marker)
        elif name == "missing-marker":
            del first["items"]
        elif name == "missing-marker-value":
            del marker["value"]
        elif name == "false-marker":
            marker["value"]["value"] = False
        elif name == "unknown-child":
            marker["archetype_node_id"] = "at9999"
        yield name, OPT["compact"](record)


def check_counts(name, rm, template):
    # Archie short-circuits LocatableValidator. Null means the template was never checked.
    if name in {"missing-composer", "missing-marker", "missing-marker-value"}:
        expected = (1, None)
    elif name in {"duplicate-entry", "missing-personal", "duplicate-personal", "unknown-child"}:
        expected = (0, 1)
    else:
        expected = (0, 0)
    check(type(rm) is int and (template is None or type(template) is int)
          and (rm, template) == expected, "sdk-counts")


def outcomes(template, metadata, tree, samples, observed):
    check(observed.keys() == samples.keys(), "sdk-coverage")
    check("original" in samples and len(samples) == len(set(samples.values())) == 19, "control-count")
    results = {}
    for name, raw in samples.items():
        row = SDK["CHECKS"]["results"](template, raw, observed[name])
        check(row.pop("numericPolicy") == "matched" and row.pop("decimalScaleChanges", 0) == 0, "numeric-control")
        row["sampleComparison"] = compare(decode(raw), metadata, tree)
        check((row["sampleComparison"] == "matched") == (name == "original"), "sample-control")
        check(row["readback"] == ("scalar-type" if name == "string-boolean" else "matched"), "sdk-readback")
        check_counts(name, row["rmViolations"], row["templateViolations"])
        if name == "original":
            check(row["directOpt"] == "matched", "original")
        else:
            row["inputSha256"] = digest(raw)
        results[name] = row
    return results


def xml_readback(cache, jars, source):
    # This validation-only projection is made afresh from the checked JSON. The separate
    # wire adapter still admits only its two reviewed templates for conversion.
    schema = RM["prepare"](cache, False)
    root = RM["encode"](source)
    schema.assertValid(root)
    raw = etree.tostring(root, encoding="UTF-8")
    restored = RM["sdk"](jars, raw)
    RM["compare"](root, RM["encode"](restored))
    check(dump(source) == dump(restored), "typed-xml")
    try:
        RM["parse"](raw[:-1])
    except etree.XMLSyntaxError:
        pass
    else:
        raise ValueError("truncated-xml")
    marker = root.find(".//items[@archetype_node_id='at0007']/value/value", ABSENCE["NS"])
    check(marker.text == "true", "marker")
    marker.text = "false"
    check(schema.validate(root), "false-marker-xsd")
    marker.text = "true"
    root.remove(root.find(RM["PREFIX"] + "composer"))
    check(not schema.validate(root), "missing-composer-xsd")
    return {"xmlSha256": digest(raw), "xsd": "valid", "sdkTypedReadback": "matched", "rmViolations": 0,
            "truncatedXml": "parse-error", "falseMarkerXsd": "valid", "missingComposerXsd": "invalid"}


def validate(directory):
    files, sources = inputs(directory)
    template, metadata, tree = expected(files, sources)
    original = files["composition.json"]
    source = decode(original)
    check(compare(source, metadata, tree) == "matched", "unreviewed-composition")
    RM["JSON"]["guard_canonical"](source)
    opt = files["family-history.opt"]
    cache = Path(os.environ.get("COMPARISON_CACHE", ROOT.parent / "bridge-comparison-cache")).resolve()
    schema, jars = SDK["prepare"](cache, False)
    schema.assertValid(OPT["parse"](opt))
    samples = {"original": original, **dict(controls(source))}
    with TemporaryDirectory() as folder:
        check(os.pathsep not in folder, "temporary-directory")
        inspect = SDK["compile_probe"](folder, jars)
        result = inspect(opt.decode(), {k: raw.decode() for k, raw in samples.items()})
    check(result["templateId"] == template.findtext("template_id/value") and result["webTemplate"] == "2.3"
          and result["archetypeId"] == template.findtext("definition/archetype_id/value"), "sdk-projection")
    rows = outcomes(template, metadata, tree, samples, result["samples"])
    return {"scope": "synthetic-family-history-composition", "clinicalApproval": False,
            "unverified": ["clinical-meaning", "occurrence-identity", "terminology", "EHR-persistence"],
            "inputs": {**{k: digest(v) for k, v in sources.items()}, **{k: digest(v) for k, v in files.items()}},
            "headerSha256": digest(dump(metadata)), "orderedTreeSha256": digest(dump(tree)),
            "tools": {**OPT["tool_versions"](), "archie": "3.13.0",
                      "extraRuntimeLockSha256": digest(SDK["EXTRA"].read_bytes()),
                      "rmSchemaLockSha256": digest((RM["HERE"] / "schemas.lock.json").read_bytes())},
            "opt": {"xsd": "valid", "xmlbeans": "valid", "webTemplate": result["webTemplate"]},
            "xmlProjection": xml_readback(cache, jars, source), "original": rows.pop("original"), "controls": rows}


def main():
    cli = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    cli.add_argument("directory", type=Path, help="Synthetic outputs from verify_composition.py --stage")
    mode = cli.add_mutually_exclusive_group()
    mode.add_argument("--report", action="store_true", help="Print proposed evidence for review")
    mode.add_argument("--check", action="store_true", help="Compare against pinned evidence (default)")
    args = cli.parse_args()
    os.umask(0o077)
    try:
        raw = (json.dumps(validate(args.directory), ensure_ascii=False, indent=2) + "\n").encode()
        if args.report:
            sys.stdout.buffer.write(raw)
            return 0
        check(raw == EVIDENCE.read_bytes(), "evidence-difference")
    except (OSError, ValueError, TypeError, LookupError, AttributeError, InvalidOperation, RecursionError,
            etree.LxmlError, subprocess.SubprocessError, SystemExit):
        print("Composition evidence differs or locked tools are unavailable.", file=sys.stderr)
        return 1
    print("Checked the synthetic COMPOSITION against the RM, OPT, declared metadata and ordered sample offline.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
