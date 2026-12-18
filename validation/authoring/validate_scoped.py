#!/usr/bin/env python3
"""Check the eight exact staged 0.3.0 synthetic targets and two independent inputs offline."""
import argparse
from collections import Counter
from decimal import InvalidOperation
from functools import lru_cache
from html import escape
from io import BytesIO
import json
import os
from pathlib import Path
import runpy
import subprocess
import sys
import tarfile
from tempfile import TemporaryDirectory

from lxml import etree

HERE = Path(__file__).resolve().parent
DRAFT = runpy.run_path(str(HERE / "validate.py"))
READER = runpy.run_path(str(HERE / "readback.py"))
clinical_hash = runpy.run_path(str(HERE / "test_constraints.py"))["clinical_hash"]
ROOT, FHIR, HL7, OPT = (DRAFT[k] for k in ("ROOT", "FHIR", "HL7", "OPT"))
read, decode, digest = (DRAFT[k] for k in ("read", "decode", "digest"))
GRAPH = runpy.run_path(str(ROOT / "validation/reverse/graph.py"))
check, interval = GRAPH["check"], GRAPH["interval"]
XSI_TYPE = READER["TYPE"]
SD = HL7["BASE"]
PROFILE = "http://hl7.org/fhir/uv/sdc/StructureDefinition/sdc-questionnaire"
R4, SDC = FHIR["R4"], FHIR["STU4"]
# X4 in docs/research/evidence/mapping-standards.tsv. The profile references this exact ballot.
PACK = "5.3.0-ballot-tc1"
PACK_SHA = "5f5d1e88052d615453e6b7a1eb4f885df36590f14b52974e5860485d16819bd9"
EPISODE, MASS, ACTIVITY = "episode-review", "paired-measurements", "activity-window"
INDEPENDENT = ROOT / "examples/scoped-inputs"
EVIDENCE = HERE / "scoped-standards.json"


def nullable(node):
    absence = node.get("absence", {})
    return absence.get("allowEmpty", False) or bool(absence.get("reasons"))


def verify_form(model, q):
    """Read the presentation hierarchy, including the explicitly selected clinical-order view."""
    lang, title = model["language"], model["title"]
    warning = READER["WARNINGS"][lang]
    div = (f'<div xmlns="http://www.w3.org/1999/xhtml" lang="{lang}" xml:lang="{lang}">'
           f'<p>{escape(title, quote=False)}</p><p>{warning}</p></div>')
    check({k: v for k, v in q.items() if k != "item"} == {
        "resourceType": "Questionnaire", "status": "draft", "experimental": True,
        "language": lang, "title": title, "version": model["version"],
        "url": "https://example.org/fhir/Questionnaire/" + model["id"],
        "extension": [{"url": SD + "artifact-versionAlgorithm",
                       "valueCoding": {"system": "http://hl7.org/fhir/version-algorithm", "code": "semver"}}],
        "text": {"status": "additional", "div": div},
    } and q["experimental"] is True, "form-header")
    by_id = {n["id"]: n for n in model["clinical"]}
    links = {b["presentationId"]: by_id[b["clinicalId"]] for b in model["bindings"]}
    layout = model["presentation"] or model["clinical"]
    if not model["presentation"]:
        check(model["id"] == ACTIVITY, "layout")
        links = by_id
    rules = {r["targetId"]: r for r in model["rules"]}
    paths = {}

    def visit(items, parent, prefix):
        siblings = [row for row in layout if row.get("parentId") == parent]
        for row, item in zip(siblings, items, strict=True):
            key = row["id"]
            node = links[key]
            kind = node.get("valueType", "group")
            low = 0 if nullable(node) else node["occurs"]["min"]
            high = node["occurs"]["max"]
            check(item["linkId"] == key and key not in paths and item["text"] == row["label"]
                  and item["type"] == ("integer" if kind == "count" else kind), "form-item")
            paths[key] = prefix + [key]
            keys = {"linkId", "text", "type", "required", "repeats"}
            check(item["required"] is (low > 0)
                  and item["repeats"] is (high is None or high > 1), "form-multiplicity")
            if kind == "group":
                check(node["collection"]["required"] is True, "optional-collection")
                keys.add("item")
                visit(item["item"], key, paths[key])
            if key in rules:
                keys.add("enableWhen")
                rule = rules[key]
                condition, = item["enableWhen"]
                check(condition == {"question": rule["sourceId"], "operator": "=", "answerBoolean": rule["expected"]}
                      and condition["answerBoolean"] is rule["expected"], "condition")
            expected = []
            for name, value in (("min", low), ("max", high)):
                if value is not None and value > 1:
                    expected.append({"url": SD + "questionnaire-" + name + "Occurs", "valueInteger": value})
            if kind == "count":
                for name in ("min", "max"):
                    expected.append({"url": SD + name + "Value", "valueInteger": node["countRange"][name]})
                lower, upper = item["extension"]
                check(lower["valueInteger"] <= upper["valueInteger"], "conflicting-range")
            for unit in node.get("units", []):
                coding = {k: unit[k] for k in ("system", "version", "code")}
                expected.append({"url": SD + "questionnaire-unitOption",
                                 "valueCoding": {**coding, "display": unit["symbol"]}})
            if expected:
                keys.add("extension")
                check(item["extension"] == expected and all(
                    type(e["valueInteger"]) is int for e in item["extension"] if "valueInteger" in e),
                    "form-extension")
            check(item.keys() == keys, "form-properties")

    visit(q["item"], None, [])
    check(len(paths) == len(layout) == len(links) and len(rules) == len(model["rules"]), "form-coverage")
    return paths


def attribute(obj, name, minimum, cardinality=None):
    """Check existence, collection bounds and each nested object's type separately."""
    check([v.tag for v in obj] == ["rm_type_name", "occurrences", "node_id", "attributes"], "object")
    attr = obj.find("attributes")
    children = attr.findall("children")
    fields = ["rm_attribute_name", "existence"] + ["children"] * len(children)
    if cardinality:
        fields.append("cardinality")
    check(children and [v.tag for v in attr] == fields and attr.findtext("rm_attribute_name") == name
          and attr.get(XSI_TYPE) == ("C_MULTIPLE_ATTRIBUTE" if cardinality else "C_SINGLE_ATTRIBUTE")
          and all(v.get(XSI_TYPE) == "C_COMPLEX_OBJECT" for v in children), "attribute")
    interval(attr.find("existence"), minimum, 1, "existence")
    if cardinality:
        card = attr.find("cardinality")
        check(card.findtext("is_ordered") == "true" and card.findtext("is_unique") == "false", "ordering")
        interval(card.find("interval"), *cardinality, "cardinality")
    return children


def verify_xml(model, raw):
    """Read native XML directly. A filtered Web Template alone cannot verify value existence."""
    root = READER["_xml"](raw)
    key, lang = clinical_hash(model), model["language"]
    desc = root.find("description")
    check(root.tag == "template" and root.findtext("concept") == model["title"]
          and root.findtext("template_id/value") == f"bridge-draft-{key[:16]}.v0"
          and [(v.get("id"), v.text) for v in desc[:-1]] == [
              ("generator", "openEHR bridge"), (None, "unmanaged"), ("status", "draft"), ("source_sha256", key)]
          and desc.findtext("details/purpose") == READER["PURPOSE"][lang], "opt-header")
    for language in (root.find("language"), desc.find("details/language")):
        check(language.findtext("code_string") == lang and language.findtext("terminology_id/value") == "ISO_639-1",
              "opt-language")
    composition = root.find("definition")
    evaluation, = READER["_children"](composition, "content")
    tree, = READER["_children"](evaluation, "data")
    for obj, rm, code in ((composition, "COMPOSITION", "at0000"), (evaluation, "EVALUATION", "at0000"),
                          (tree, "ITEM_TREE", "at0001")):
        check(obj.findtext("rm_type_name") == rm and obj.findtext("node_id") == code, "storage")
        interval(obj.find("occurrences"), 1, 1, "storage")
        if rm != "ITEM_TREE":
            check(obj.findtext("archetype_id/value") == f"openEHR-EHR-{rm}.bridge_draft_{key[:16]}.v0", "archetype")
    terms = READER["_terms"](evaluation)
    check(READER["_terms"](composition) == {"at0000": model["title"]}
          and terms.pop("at0000") == ("Evaluation" if lang == "en" else "Vurdering")
          and terms.pop("at0001") == "Data", "storage-terms")
    paths = {}

    def visit(objects, parent, prefix):
        siblings = [node for node in model["clinical"] if node.get("parentId") == parent]
        for obj, node in zip(objects, siblings, strict=True):
            code = obj.findtext("node_id")
            check(code == f"at{len(paths) + 2:04d}" and terms.pop(code) == node["label"], "term")
            group = node["kind"] == "group"
            check(obj.findtext("rm_type_name") == ("CLUSTER" if group else "ELEMENT"), "rm-type")
            interval(obj.find("occurrences"), node["occurs"]["min"], node["occurs"]["max"], "occurrences")
            path = f"{prefix}/items[{code}]" + ("" if group else "/value")
            paths[node["id"]] = path
            if group:
                collection = node["collection"]
                counts = collection["count"]
                children = attribute(obj, "items", int(collection["required"]), (counts["min"], counts["max"]))
                visit(children, node["id"], path)
            else:
                value, = attribute(obj, "value", int(not nullable(node)))
                check([v.tag for v in value] == ["rm_type_name", "occurrences", "node_id"]
                      and value.findtext("node_id") == ""
                      and value.findtext("rm_type_name") == "DV_" + node["valueType"].upper(), "value-domain")
                interval(value.find("occurrences"), 1, 1, "value-occurrences")

    minimum = int(any(n["occurs"]["min"] for n in model["clinical"] if "parentId" not in n))
    visit(attribute(tree, "items", minimum, (1, None)), None,
          f"/content[{evaluation.findtext('archetype_id/value')}]/data[at0001]")
    check(not terms and len(paths) == len(model["clinical"]), "opt-coverage")
    return paths


def verify_sdk(model, paths, wt):
    lang = model["language"]
    check(wt["defaultLanguage"] == lang and wt["languages"] == [lang], "sdk-language")
    seen, actual = set(), []

    def visit(row, parent):
        path, rm = row["aqlPath"], row["rmType"]
        check(path not in seen, "sdk-duplicate")
        seen.add(path)
        if "nodeId" in row and rm not in ("COMPOSITION", "EVALUATION"):
            check(row.get("inputs") == GRAPH["INPUTS"].get(rm)
                  and row["localizedNames"] == row["localizedDescriptions"] == {lang: row["name"]}, "sdk-input")
            actual.append((path, parent, rm, row["nodeId"], row["name"], row["min"], row["max"]))
        for child in row.get("children", []):
            visit(child, path)

    visit(wt["tree"], None)
    for node, row in zip(model["clinical"], actual, strict=True):
        rm = "CLUSTER" if node["kind"] == "group" else "DV_" + node["valueType"].upper()
        path = paths[node["id"]]
        # The Filter drops ITEM_TREE and merges the value into its enclosing ELEMENT.
        parent = paths.get(node.get("parentId"), path.split("/data[")[0])
        code = path.removesuffix("/value").rsplit("[", 1)[1][:-1]
        maximum = node["occurs"]["max"]
        check(row == (path, parent, rm, code, node["label"], node["occurs"]["min"],
                      -1 if maximum is None else maximum), "sdk-projection")


def rejection(fn, reason):
    try:
        fn()
    except ValueError as exc:
        check(str(exc) == reason, "unexpected-rejection")
        return reason
    raise ValueError("missed-alteration")


def validate_templates(models, xml, folder):
    cache = Path(os.environ.get("COMPARISON_CACHE", ROOT.parent / "bridge-comparison-cache"))
    schema, jars = OPT["prepare"](cache.resolve(), False)
    inspect = lru_cache(maxsize=4)(OPT["compile_probe"](str(folder), jars))
    results, controls = {}, {}
    for name, raw in xml.items():
        paths = verify_xml(models[name], raw) if name in models else None
        results[name] = DRAFT["validate_opt"](schema, inspect, raw)
        if paths:
            verify_sdk(models[name], paths, inspect(raw)["webTemplate"])
            results[name]["nativePathsVerifiedInSdk"] = paths
    # The deliberately changed XML passes both structural validators. Two of
    # these edits are also invisible in the SDK's filtered output.
    for reason, path, value in (("occurrences", "occurrences/lower", "3"),
                                ("cardinality", "attributes/cardinality/interval/upper", "2"),
                                ("existence", "attributes/children/attributes/existence/lower", "1")):
        root = OPT["parse"](xml[MASS])
        field = root.find("definition" + "/attributes/children" * 3 + "/" + path, DRAFT["NS"])
        field.text = value
        changed = etree.tostring(root, encoding="UTF-8")
        check(schema.validate(root) and inspect(changed)["status"] == "valid", "altered-structure")
        same = inspect(changed)["webTemplate"] == inspect(xml[MASS])["webTemplate"]
        check(same == (reason != "occurrences"), "altered-sdk")
        controls[reason] = {"xsd": "valid", "xmlbeans": "valid", "sameWebTemplate": same,
                            "rejectedByReadback": rejection(lambda: verify_xml(models[MASS], changed), reason)}
    return {"cases": results, "pairedMeasurementsControls": controls}


def definitions(folder):
    """Only named members of verified local packages. No IG dependency resolution."""
    cache = Path(os.environ.get("POC_CACHE", ".cache/hl7"))
    HL7["prepare"](cache, folder, False)
    sdc = FHIR["FORMATS"]["SDC"][SDC]
    ballot = Path(os.environ.get("SCOPED_EXTENSIONS", cache / f"hl7.fhir.uv.extensions.r4-{PACK}.tgz"))
    for dest in ("terms", "profiles"):
        (folder / dest).mkdir()

    def snapshot(path, sha):
        check(path.is_file() and not path.is_symlink(), "missing-package")
        with path.open("rb") as stream:
            raw = stream.read(2 * HL7["LIMIT"] + 1)
        check(len(raw) <= 2 * HL7["LIMIT"] and digest(raw) == sha, "package-digest")
        return raw

    def select(data, version, members, dest="profiles"):
        hashes = {}
        with tarfile.open(fileobj=BytesIO(data), mode="r:gz") as archive:
            for stem in members:
                name = stem + ".json"
                member = archive.getmember("package/" + name)
                check(member.isfile() and member.size <= HL7["LIMIT"], "package-member")
                with archive.extractfile(member) as handle:
                    raw = handle.read()
                definition = decode(raw)
                kind = stem.split("-", 1)[0]
                check(definition["resourceType"] == kind and definition["version"] == version
                      and (kind != "StructureDefinition" or definition["fhirVersion"] == R4), "definition")
                (folder / dest / name).write_bytes(raw)
                hashes[name] = digest(raw)
        return hashes

    # Both version-algorithm resources are bundled in X4. No R5 core installation.
    archive = snapshot(ballot, PACK_SHA)
    terms = select(archive, "5.0.0", ["CodeSystem-version-algorithm", "ValueSet-version-algorithm"], "terms")
    extensions = select(archive, PACK, ["StructureDefinition-" + stem for stem in (
        "artifact-versionAlgorithm", "artifact-copyrightLabel", "designNote", "preferredTerminologyServer",
        "questionnaire-hidden")])
    profiles = select(snapshot(cache / HL7["SDC_ARCHIVE"], sdc["sha256"]), SDC, [
        "StructureDefinition-sdc-questionnaire", "StructureDefinition-sdc-questionnairecommon",
        "StructureDefinition-sdc-questionnaire-performerType", "StructureDefinition-sdc-questionnaire-optionalDisplay",
        "StructureDefinition-sdc-questionnaire-assemble-expectation", "StructureDefinition-sdc-valueset",
        "StructureDefinition-sdc-questionnaire-answerExpression", "CodeSystem-assemble-expectation",
        "ValueSet-assemble-expectation", "ValueSet-performerType"])
    return {"sdc": {"version": SDC, "sha256": sdc["sha256"], "definitions": profiles},
            "extensionsR4": {"version": PACK, "sha256": PACK_SHA, "definitions": extensions, "terms": terms}}


def expected(name, profile):
    if name in (ACTIVITY, "from-opt", "independent"):
        yield "warning", "TERMINOLOGY_TX_WARNING", "Questionnaire.language"
    if name == "independent":
        yield "warning", SD + "DomainResource#dom-6", "Questionnaire"
    if name in (MASS, "unit-version"):
        for index in range(2):
            path = f"Questionnaire.item[0].item[0].extension[{index}].value.ofType(Coding)"
            yield "warning", "Error_validating_code_running_without_terminology_services", path
            if profile:
                info = "Details_for__matching_against_Profile_"
                yield "information", info, f"Questionnaire.item[0].extension[{index}]"
    if name == "duplicate-link":
        yield "error", SD + "Questionnaire#que-2", "Questionnaire"
    if name == "wrong-extension-type":
        for code in ("Extension_EXT_Type", "Validation_VAL_Profile_NoType"):
            yield "error", code, "Questionnaire.item[0].item[2].extension[1]"
    if profile and name == "no-url":
        yield "error", "Validation_VAL_Profile_Minimum", "Questionnaire"
    if profile and name == "no-algorithm":
        yield "error", PROFILE + "common#sdc-2", "Questionnaire"


def collect(bundle, cases, profile):
    """Compare all issues as a multiset, including warning and information paths."""
    check(bundle["resourceType"] == "Bundle" and bundle["type"] == "collection", "outcome-bundle")
    pending = {name + ".json": name for name in cases}
    ok = {"severity": "information", "code": "informational", "details": {"text": "All OK"}}
    results = {}
    for entry in bundle["entry"]:
        outcome = entry["resource"]
        check(outcome["resourceType"] == "OperationOutcome" and outcome["issue"], "outcome")
        name = pending.pop(HL7["extension"](outcome, "operationoutcome-file", "valueString"))
        actual = []
        if outcome["issue"] != [ok]:
            for issue in outcome["issue"]:
                code = HL7["extension"](issue, "operationoutcome-message-id", "valueCode")
                path, = issue["expression"]
                actual.append((issue["severity"], code, path))
        check(Counter(actual) == Counter(expected(name, profile)), "unexpected-hl7-issue")
        results[name] = [{"severity": s, "id": c, "expression": p} for s, c, p in sorted(actual)]
    check(not pending, "missing-outcome")
    return {name: results[name] for name in cases}


def run_hl7(folder, names, profile=False):
    return collect(hl7_outcomes(folder, names, profile), names, profile)


def hl7_outcomes(folder, names, profile):
    # Separate invocations so the base validation is independent of the profile and ballot definitions.
    options = ["-ig", "profiles", "-profile", PROFILE + "|" + SDC] if profile else []
    output = "profile.json" if profile else "base.json"
    check(not (folder / output).exists(), "prior-validator-output")
    subprocess.run(["java", "-Xmx2g", f"-Duser.home={folder}", f"-Djava.io.tmpdir={folder}",
                    "-Duser.language=en", "-Duser.country=US", "-Djavax.xml.accessExternalDTD=",
                    "-Djavax.xml.accessExternalSchema=", "-jar", HL7["JAR"], "-version", R4, "-tx", "n/a",
                    "-no-http-access", "-allow-example-urls", "true", "-ig", "terms", *options,
                    "-output", output, *(name + ".json" for name in names)],
                   cwd=folder, check=True, timeout=180, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return decode(read(folder / output))


def controls(models, forms):
    episode = decode(forms[EPISODE])
    tests = {"duplicate-link": HL7["controls"](episode)[0][1],
             "no-url": {k: v for k, v in episode.items() if k != "url"},
             "no-algorithm": {k: v for k, v in episode.items() if k != "extension"}}
    tests["wrong-extension-type"] = bad = decode(forms[EPISODE])
    bad["item"][0]["item"][2]["extension"][1] = {"url": SD + "maxValue", "valueString": "12"}

    # HL7 accepts these changes. The authored constraints must still reject each one.
    rejected = {}
    for name, value in (("different-range", 11), ("contradictory-range", -1)):
        tests[name] = bad = decode(forms[EPISODE])
        bad["item"][0]["item"][2]["extension"][1]["valueInteger"] = value
        rejected[name] = rejection(lambda: verify_form(models[EPISODE], bad),
                                   "conflicting-range" if value < 0 else "form-extension")
    tests["inverted-condition"] = bad = decode(forms[EPISODE])
    bad["item"][0]["item"][1]["enableWhen"][0]["answerBoolean"] = True
    rejected["inverted-condition"] = rejection(lambda: verify_form(models[EPISODE], bad), "condition")
    tests["unit-version"] = bad = decode(forms[MASS])
    bad["item"][0]["item"][0]["extension"][0]["valueCoding"]["version"] = "other"
    rejected["unit-version"] = rejection(lambda: verify_form(models[MASS], bad), "form-extension")
    return {name: OPT["compact"](probe) for name, probe in tests.items()}, rejected


def validate_forms(models, forms, folder):
    paths = {name: verify_form(model, decode(forms[name])) for name, model in models.items()}
    probes, rejected = controls(models, forms)
    cases = forms | probes
    for name, raw in cases.items():
        (folder / (name + ".json")).write_bytes(raw)
    packages = definitions(folder)
    base = run_hl7(folder, list(cases))
    profiled = run_hl7(folder, [*models, "from-opt", *probes], profile=True)
    return {"validator": HL7["PIN"]["validator"], "lockSha256": HL7["file_digest"](HL7["LOCK"]),
            "fhir": R4, "profile": PROFILE + "|" + SDC, "http": False, "terminologyServer": False,
            "allowExampleUrls": True, "selectedResources": packages,
            "questionnaireSha256": {name: digest(raw) for name, raw in forms.items()},
            "nativeLinkIdPaths": paths,
            "baseR4Issues": base, "sdcProfileIssues": profiled, "rejectedByReadback": rejected}


def inputs(directory):
    """Only pass synthetic bytes pinned by the independent replay to the external tools."""
    names = (EPISODE, MASS, ACTIVITY)
    files = {name + suffix for name in names for suffix in (".json", ".opt")}
    files.update(("from-opt.json", "from-sdc.opt"))
    check(not directory.is_symlink() and {p.name for p in directory.iterdir()} == files, "target-set")
    evidence = decode(read(HERE / "scoped-evidence.json"))
    drafts, original = evidence["projections"], evidence["independentInputs"]

    def trusted(path, sha):
        raw = read(path)
        check(digest(raw) == sha, "fixture-digest")
        return raw

    def targets(suffix, kind, other):
        cases = {k: trusted(directory / (k + suffix), drafts[k][kind]["nativeSha256"]) for k in names}
        cases["from-" + other] = trusted(directory / ("from-" + other + suffix),
                                         original[other][kind]["nativeSha256"])
        cases["independent"] = trusted(INDEPENDENT / ("independent" + suffix), original[kind]["nativeSha256"])
        return cases

    forms, xml = targets(".json", "sdc", "opt"), targets(".opt", "opt", "sdc")
    models = {k: decode(trusted(ROOT / "examples/clinical-models" / (k + ".json"), drafts[k]["sourceSha256"]))
              for k in names}
    return models, forms, xml


def validate(directory):
    models, forms, xml = inputs(directory)
    with TemporaryDirectory() as tmp:
        check(os.pathsep not in tmp, "temporary-directory")
        targets = validate_templates(models, xml, Path(tmp))
        forms_report = validate_forms(models, forms, Path(tmp))
    return {"scope": "synthetic-native-constraints", "semanticEquivalence": "not-assessed",
            "unverified": ["clinical-meaning", "terminology", "rendering", "behavioural-equivalence",
                           "context", "absence-reasons", "unit-limits-and-precision", "source-reconstruction"],
            **OPT["tool_versions"](), "openEhr": targets, "hl7": forms_report}


def main():
    cli = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    cli.add_argument("directory", type=Path, help="New synthetic target directory from verify_scoped.py --stage")
    mode = cli.add_mutually_exclusive_group()
    mode.add_argument("--report", action="store_true", help="Print proposed evidence for review")
    mode.add_argument("--check", action="store_true", help="Compare against pinned evidence (default)")
    args = cli.parse_args()
    os.umask(0o077)
    try:
        report = validate(args.directory)
        raw = (json.dumps(report, ensure_ascii=False, indent=2) + "\n").encode()
        if args.report:
            sys.stdout.buffer.write(raw)
            return 0
        check(raw == EVIDENCE.read_bytes(), "evidence-difference")
    except (OSError, EOFError, ValueError, TypeError, LookupError, AttributeError, InvalidOperation,
            RecursionError, etree.LxmlError, tarfile.TarError, subprocess.SubprocessError, SystemExit):
        # Never echo parser diagnostics, arbitrary input values or file names.
        print("Scoped standards evidence differs or locked tools are unavailable.", file=sys.stderr)
        return 1
    print("Checked four SDC drafts, four OPT drafts, two independent inputs and adverse controls offline.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
