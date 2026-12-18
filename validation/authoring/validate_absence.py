#!/usr/bin/env python3
"""Offline checks on four exact family-history outputs. Only synthetic fixtures enter Java."""
import argparse
from collections import Counter
from copy import deepcopy
from decimal import InvalidOperation
from functools import lru_cache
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
SCOPED = runpy.run_path(str(HERE / "validate_scoped.py"))
ROOT, HL7, OPT, SD = (SCOPED[k] for k in ("ROOT", "HL7", "OPT", "SD"))
read, decode, digest, check = (SCOPED[k] for k in ("read", "decode", "digest", "check"))
SDK = runpy.run_path(str(ROOT / "validation/instances/openehr/validate.py"))
RM = runpy.run_path(str(ROOT / "validation/instances/rmxml/adapter.py"))
EVIDENCE = HERE / "absence-standards.json"
ABSENT, WITHHELD = "bridge-absent", "bridge-reason-1"
QR = "QuestionnaireResponse"
CHILD = QR + ".item[0].item[1]"
NS, TYPE = SCOPED["DRAFT"]["NS"], SCOPED["XSI_TYPE"]


def inputs(directory):
    pins = decode(read(HERE / "absence-evidence.json"))
    files = {"sdc": ("family-history.json", "response.json"), "opt": ("family-history.opt", "items.xml")}
    check(not directory.is_symlink() and {p.name for p in directory.iterdir()}
          == {name for pair in files.values() for name in pair}, "unexpected-input")

    def trusted(path, expected):
        raw = read(path)
        check(digest(raw) == expected, "fixture-digest")
        return raw

    model, sample = [decode(trusted(ROOT / "examples" / kind / "family-history.json", pins[sha]))
                     for kind, sha in (("clinical-models", "sourceSha256"), ("clinical-samples", "sampleSha256"))]
    cases = {fmt: tuple(trusted(directory / name, pins["formats"][fmt][sha])
                        for name, sha in zip(pair, ("definitionSha256", "dataSha256"), strict=True))
             for fmt, pair in files.items()}
    return model, sample, cases


def expected(model, sample):
    """Independent oracle for this one model and the two relative occurrences, without companion data."""
    check(model["id"] == sample["modelId"] == "family-history" and model["version"] == sample["modelVersion"]
          and SCOPED["clinical_hash"](model) == sample["clinicalSha256"], "revision")
    family, related = model["clinical"][2:]
    check([v["id"] for v in model["clinical"]] == ["history", "personal", "family", "related"]
          and family["collection"] == {"required": False, "count": {"min": 1, "max": 1}}
          and related["occurs"] == {"min": 1, "max": 1} and not related["absence"]["allowEmpty"], "model")
    reason, = related["absence"]["reasons"]
    root, own, first, statement, second = sample["occurrences"]
    check([row["clinicalId"] for row in sample["occurrences"]] == ["history", "personal", "family", "related", "family"]
          and root["collectionPresent"] is True and own["booleanValue"] is False
          and root["id"] == own["parentId"] == first["parentId"] == second["parentId"]
          and first["id"] == statement["parentId"] != second["id"]
          and first["collectionPresent"] is True and second["collectionPresent"] is False
          and statement["absentReason"] == reason == {
              "system": "urn:example:synthetic-absence", "version": "1", "code": "withheld"}, "sample")
    # The technical fields may stand in for absence only under the explicit review convention.
    structure = deepcopy(model)
    canonical = json.dumps(model, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()
    structure["id"] = "bridge-absence-" + digest(canonical)[:24]
    structure["context"].remove("missingness")
    nodes = structure["clinical"]
    nodes[2]["collection"]["required"] = True
    nodes[3].update(occurs={"min": 0, "max": 1}, absence={"allowEmpty": False})
    for key, label in ((ABSENT, "[Bridge] Details collection absent"),
                       (WITHHELD, "[Bridge] Absence reason 1: " + reason["code"])):
        nodes.append(nodes[3] | {"id": key, "label": label, "definition": label})
    # Explicit view for the independent 0.3 readback, never taken from an export report.
    structure["presentation"] = [{k: n[k] for k in ("id", "parentId", "label") if k in n}
                                 | {"kind": "group" if n["kind"] == "group" else "question"} for n in nodes]
    structure["bindings"] = [{"clinicalId": n["id"], "presentationId": n["id"]} for n in nodes]
    return structure, [("personal", own["booleanValue"]), (WITHHELD, True), (ABSENT, True)]


def check_answers(answers, wanted):
    check(len(answers) == len(wanted) and all(len(row) == 1 for row in answers), "branch-count")
    actual = [row[0] for row in answers]
    check(all(type(value) is bool for _, value in actual), "answer-type")
    check(all(value for key, value in actual if key in (ABSENT, WITHHELD)), "false-marker")
    check(actual == wanted, "occurrence-order")


def response_answers(form, qr):
    check({k: v for k, v in qr.items() if k != "item"} == {
        "resourceType": QR, "questionnaire": form["url"] + "|" + form["version"],
        "status": "in-progress", "language": form["language"]}, "response-header")

    def group(item, key):
        check(item.keys() == {"linkId", "item"} and item["linkId"] == key and type(item["item"]) is list, "group")
        return item["item"]

    def answer(item):
        value, = item["answer"]
        check(item.keys() == {"linkId", "answer"} and value.keys() == {"valueBoolean"}, "answer")
        return item["linkId"], value["valueBoolean"]

    history, = qr["item"]
    personal, *relatives = group(history, "history")
    return [[answer(personal)], *[[answer(item) for item in group(group_item, "family")] for group_item in relatives]]


def item_tree(structure, raw):
    """Map the exact fragment to canonical RM fields, then compare with SDK typed readback."""
    check(len(raw) <= 65536 and b"<!DOCTYPE" not in raw and b"\0" not in raw, "unsafe-xml")
    root = OPT["parse"](raw)
    check(root.getprevious() is root.getnext() is None and not root.getroottree().docinfo.doctype, "xml")
    for element in root.iter():
        check(isinstance(element.tag, str) and etree.QName(element).namespace == OPT["NS"], "namespace")
        element.tag = etree.QName(element).localname
        if len(element):
            check(not (element.text or "").strip() and not any((child.tail or "").strip() for child in element),
                  "mixed-content")
    index = {f"at{i:04d}": node for i, node in enumerate(structure["clinical"], 2)}
    index["at0001"] = {"id": None, "label": "Data", "kind": "tree"}

    def visit(item, parent):
        code = item.get("archetype_node_id")
        node = index[code]
        kind = {"field": "ELEMENT", "group": "CLUSTER", "tree": "ITEM_TREE"}[node["kind"]]
        check(item.tag == "items" and item.attrib == {TYPE: kind, "archetype_node_id": code}
              and ((item is root and code == "at0001") or
                   (item is not root and code != "at0001" and parent == node.get("parentId"))), "item-path")
        name, *children = item
        label, = name
        check(name.tag == "name" and not name.attrib and label.tag == "value" and not label.attrib
              and len(label) == 0 and label.text == node["label"], "term")
        result = {"_type": kind, "archetype_node_id": code, "name": {"_type": "DV_TEXT", "value": label.text}}
        if kind == "ELEMENT":
            value, = children
            leaf, = value
            check(value.tag == "value" and value.attrib == {TYPE: "DV_BOOLEAN"} and leaf.tag == "value"
                  and not leaf.attrib and len(leaf) == 0 and leaf.text in ("true", "false"), "boolean")
            result["value"] = {"_type": "DV_BOOLEAN", "value": leaf.text == "true"}
        else:
            result["items"] = [visit(child, node["id"]) for child in children]
        return result

    tree = visit(root, None)
    history, = tree["items"]
    personal, *relatives = history["items"]

    def answer(row):
        return index[row["archetype_node_id"]]["id"], row["value"]["value"]

    return tree, [[answer(personal)], *[[answer(item) for item in repeat["items"]] for repeat in relatives]]


# Compile in the isolated work directory. The existing ValidateComposition driver would
# require a composer and record context that are not present in these synthetic fragments.
JAVA = """
import com.fasterxml.jackson.databind.ObjectMapper;
import com.nedap.archie.rm.datastructures.ItemTree;
import org.apache.xmlbeans.XmlOptions;
import org.ehrbase.openehr.sdk.serialisation.RMDataFormat;
import org.ehrbase.openehr.sdk.validation.LocatableValidator;
import org.openehr.schemas.v1.ItemsDocument;
import org.openehr.schemas.v1.ITEMTREE;
import org.xml.sax.SAXException;

public final class ReadTree {
    public static void main(String[] args) throws Exception {
        var json = new ObjectMapper();
        var out = json.createObjectNode();
        var options = new XmlOptions().setLoadDTDGrammar(false).setLoadExternalDTD(false)
                .setEntityResolver((p, s) -> { throw new SAXException("Blocked"); });
        for (var entry : json.readTree(System.in.readNBytes(1048576)).properties()) {
            var xml = entry.getValue().textValue();
            if (xml.contains("<!DOCTYPE") || xml.indexOf(0) >= 0) throw new IllegalArgumentException();
            var doc = ItemsDocument.Factory.parse(xml, options);
            if (!(doc.getItems() instanceof ITEMTREE)) throw new IllegalArgumentException();
            var row = out.putObject(entry.getKey()).put("xmlbeans", doc.validate());
            if (row.get("xmlbeans").booleanValue()) {
                var tree = RMDataFormat.canonicalXML().unmarshal(xml, ItemTree.class);
                var validator = new LocatableValidator(null, true, true, null);
                row.put("rmViolations", validator.getRmObjectValidator().validate(tree).size());
                row.set("readback", json.readTree(RMDataFormat.canonicalJSON().marshal(tree)));
            }
        }
        json.writeValue(System.out, out);
    }
}
"""


def inspect_trees(folder, jars, cases):
    (folder / "ReadTree.java").write_text(JAVA, encoding="utf-8")
    payload = OPT["compact"]({name: raw.decode("utf-8") for name, raw in cases.items()})
    result = subprocess.run(["java", "-Xmx512m", f"-Duser.home={folder}", f"-Djava.io.tmpdir={folder}",
                             "-Djavax.xml.accessExternalDTD=", "-Djavax.xml.accessExternalSchema=",
                             "-Djdk.xml.maxElementDepth=64", "-cp", jars, "ReadTree.java"],
                            cwd=folder, input=payload, capture_output=True, check=True, timeout=90)
    output = decode(result.stdout)
    check(output.keys() == cases.keys(), "tree-outcomes")
    return output


def tree_controls(raw):
    for name in ("swapped", "two-markers", "false-marker", "empty-group"):
        root = OPT["parse"](raw)
        history = root.find("items", NS)
        _, first, second = history.findall("items", NS)
        if name == "swapped":
            history.append(first)
        elif name == "two-markers":
            second.append(deepcopy(first.find("items", NS)))
        elif name == "false-marker":
            first.find("items/value/value", NS).text = "false"
        else:
            first.remove(first.find("items", NS))
        yield name, etree.tostring(root, encoding="UTF-8")


def response_controls(raw):
    for name in ("swapped", "two-markers", "false-marker", "empty-group", "wrong-version", "wrong-type"):
        qr = decode(raw)
        rows = qr["item"][0]["item"]
        _, first, second = rows
        if name == "swapped":
            rows[1], rows[2] = rows[2], rows[1]
        elif name == "two-markers":
            second["item"].extend(first["item"])
        elif name == "false-marker":
            first["item"][0]["answer"][0]["valueBoolean"] = False
        elif name == "empty-group":
            del first["item"]
        elif name == "wrong-version":
            qr["questionnaire"] = qr["questionnaire"].split("|")[0] + "|9.9.9"
        else:
            first["item"][0]["answer"] = [{"valueInteger": 1}]
        yield name, OPT["compact"](qr)


# These three mutations pass HL7, and the XML variants pass both schema and RM checks.
ALTERED = {"swapped": "occurrence-order", "two-markers": "branch-count", "false-marker": "false-marker"}


def compare_answers(name, answers, wanted):
    if name in ALTERED:
        return SCOPED["rejection"](lambda: check_answers(answers, wanted), ALTERED[name])
    check_answers(answers, wanted)
    return "matched"


def validate_opt(folder, structure, wanted, opt, raw):
    cache = Path(os.environ.get("COMPARISON_CACHE", ROOT.parent / "bridge-comparison-cache")).resolve()
    paths = SCOPED["verify_xml"](structure, opt)
    schema, jars = SDK["prepare"](cache, False)
    inspect = lru_cache(maxsize=2)(OPT["compile_probe"](str(folder), jars))
    result = SCOPED["DRAFT"]["validate_opt"](schema, inspect, opt)
    SCOPED["verify_sdk"](structure, paths, inspect(opt)["webTemplate"])
    # Increasing the total admits multiple choices without changing the individual 0..1 bounds.
    altered = OPT["parse"](opt)
    family = altered.find("definition" + "/attributes/children" * 3 + "/attributes/children[2]", NS)
    family.find("attributes/cardinality/interval/upper", NS).text = "2"
    check(schema.validate(altered), "altered-opt")
    SCOPED["rejection"](lambda: SCOPED["verify_xml"](structure, etree.tostring(altered)), "cardinality")

    rm_schema = RM["prepare"](cache, False)
    cases = {"items": raw, **dict(tree_controls(raw))}
    trees, checks = {}, {}
    for name, xml in cases.items():
        tree, answers = item_tree(structure, xml)
        trees[name] = tree
        valid = rm_schema.validate(OPT["parse"](xml))
        check(valid == (name != "empty-group"), "xsd-control")
        checks[name] = {"xsd": valid}
        if valid:
            checks[name]["answers"] = compare_answers(name, answers, wanted)
    observed = inspect_trees(folder, jars, cases)
    for name, case in checks.items():
        row = observed[name]
        check(row["xmlbeans"] is case["xsd"], "xmlbeans-control")
        if row["xmlbeans"]:
            check(row.pop("readback") == trees[name] and row["rmViolations"] == 0, "typed-item-tree")
            case["sdkTypedReadback"] = "matched"
        case.update(row)
    return {**OPT["tool_versions"](), "archie": "3.13.0", "extraRuntimeLockSha256": digest(SDK["EXTRA"].read_bytes()),
            "rmSchemaLockSha256": digest((RM["HERE"] / "schemas.lock.json").read_bytes()),
            "template": result, "nativePathsVerifiedInSdk": paths, "widerCollection": "xsd-valid+readback-rejected",
            "itemsSha256": digest(raw), "itemTree": checks, "compositionValidation": "not-run"}


def expected_issues(name):
    if name in ("form", "no-algorithm"):
        yield "warning", "TERMINOLOGY_TX_WARNING", "Questionnaire.language"
        if name == "no-algorithm":
            yield "error", SCOPED["PROFILE"] + "common#sdc-2", "Questionnaire"
        return
    yield "warning", "TERMINOLOGY_TX_WARNING", QR + ".language"
    yield "warning", SD + "DomainResource#dom-6", QR
    if name == "wrong-version":
        yield "error", "Questionnaire_QR_Q_NotFound", QR
    if name == "wrong-type":
        yield "error", "Questionnaire_QR_Item_WrongType", CHILD + ".item[0].answer[0].value.ofType(integer)"
    if name == "empty-group":
        yield "error", "QUESTIONNAIRE_QR_ITEM_GROUP_REQUIRED", CHILD


def collect(bundle, names):
    check(bundle["resourceType"] == "Bundle" and bundle["type"] == "collection", "outcome-bundle")
    pending = {name + ".json": name for name in names}
    results = {}
    for entry in bundle["entry"]:
        outcome = entry["resource"]
        check(outcome["resourceType"] == "OperationOutcome" and outcome["issue"], "outcome")
        name = pending.pop(HL7["extension"](outcome, "operationoutcome-file", "valueString"))
        actual = []
        for issue in outcome["issue"]:
            code = HL7["extension"](issue, "operationoutcome-message-id", "valueCode")
            path, = issue["expression"]
            actual.append((issue["severity"], code, path))
        check(Counter(actual) == Counter(expected_issues(name)), "unexpected-hl7-issue")
        results[name] = [{"severity": s, "id": c, "expression": p} for s, c, p in sorted(actual)]
    check(not pending, "missing-outcome")
    return {name: results[name] for name in names}


def run_hl7(folder, names, profile):
    return collect(hl7_outcomes(folder, names, profile), names)


def hl7_outcomes(folder, names, profile, language=None):
    # Never load an altered form sharing the positive form's canonical in the linked response run.
    options = (["-ig", "profiles", "-profile", SCOPED["PROFILE"] + "|" + SCOPED["SDC"]] if profile else
               ["-ig", "form.json", "-questionnaire", "required"])
    output = "profile.json" if profile else "linked.json"
    if language is not None:
        check(language in ("en", "fr"), "diagnostic-fragment")
        options = ["-ig", "only-" + language + ".json", *options]
        output = language + "-" + output
    check(not (folder / output).exists(), "prior-validator-output")
    subprocess.run(["java", "-Xmx2g", f"-Duser.home={folder}", f"-Djava.io.tmpdir={folder}",
                    "-Duser.language=en", "-Duser.country=US", "-Djavax.xml.accessExternalDTD=",
                    "-Djavax.xml.accessExternalSchema=", "-jar", HL7["JAR"], "-version", SCOPED["R4"],
                    "-tx", "n/a", "-no-http-access", "-allow-example-urls", "true", "-ig", "terms", *options,
                    "-output", output, *(name + ".json" for name in names)],
                   cwd=folder, check=True, timeout=180, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return decode(read(folder / output))


def validate_fhir(folder, structure, wanted, raw, response):
    form = decode(raw)
    paths = SCOPED["verify_form"](structure, form)
    cases = {"form": raw, "response": response, **dict(response_controls(response))}
    comparisons = {name: compare_answers(name, response_answers(form, decode(cases[name])), wanted)
                   for name in ("response", *ALTERED)}
    packages = SCOPED["definitions"](folder)
    for name, data in cases.items():
        (folder / (name + ".json")).write_bytes(data)
    linked = run_hl7(folder, list(cases), False)
    del form["extension"]
    (folder / "no-algorithm.json").write_bytes(OPT["compact"](form))
    profile = run_hl7(folder, ["form", "no-algorithm"], True)
    return {"validator": HL7["PIN"]["validator"], "lockSha256": HL7["file_digest"](HL7["LOCK"]),
            "fhir": SCOPED["R4"], "profile": SCOPED["PROFILE"] + "|" + SCOPED["SDC"],
            "http": False, "terminologyServer": False, "allowExampleUrls": True, "questionnaire": "required",
            "selectedResources": packages, "questionnaireSha256": digest(raw), "responseSha256": digest(response),
            "nativeLinkIdPaths": paths, "linkedR4Issues": linked, "sdcQuestionnaireIssues": profile,
            "answers": comparisons}


def validate(directory):
    model, sample, cases = inputs(directory)
    structure, wanted = expected(model, sample)
    with TemporaryDirectory() as tmp:
        check(os.pathsep not in tmp, "temporary-directory")
        opt = validate_opt(Path(tmp), structure, wanted, *cases["opt"])
        fhir = validate_fhir(Path(tmp), structure, wanted, *cases["sdc"])
    return {"scope": "synthetic-family-history", "clinicalApproval": False, "semanticEquivalence": "not-assessed",
            "unverified": ["clinical-meaning", "subject-and-time-context", "terminology", "occurrence-identity",
                           "rendering", "behavioural-equivalence", "record-conversion"],
            "openEhr": opt, "hl7": fhir}


def main():
    cli = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    cli.add_argument("directory", type=Path, help="Synthetic drafts from verify_absence.py --stage")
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
    except (OSError, EOFError, ValueError, TypeError, LookupError, AttributeError, InvalidOperation,
            RecursionError, etree.LxmlError, tarfile.TarError, subprocess.SubprocessError, SystemExit):
        print("Family-history standards evidence differs or locked tools are unavailable.", file=sys.stderr)
        return 1
    print("Checked two synthetic definitions, the linked in-progress response and ITEM_TREE fragment offline.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
