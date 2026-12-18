"""Independent, fixture-specific checks on the XML tree, bridge proposal and SDK projection."""
from copy import deepcopy
from dataclasses import dataclass
from lxml import etree

NS = "http://schemas.openehr.org/v1"
TYPE = "{http://www.w3.org/2001/XMLSchema-instance}type"
VALUES = {"boolean": "DV_BOOLEAN", "text": "DV_TEXT", "string": "DV_TEXT",
          "quantity": "DV_QUANTITY", "integer": "DV_COUNT"}
INPUTS = {"DV_BOOLEAN": [{"type": "BOOLEAN"}], "DV_TEXT": [{"type": "TEXT"}],
          "DV_COUNT": [{"type": "INTEGER"}], "DV_QUANTITY": [
              {"suffix": "magnitude", "type": "DECIMAL"}, {"suffix": "unit", "type": "TEXT"}]}
# Deliberately hand-selected. An omission in the bridge cannot silently redefine this oracle.
CONSTRAINTS = {"scheduled", "scheduled-name", "dose", "as-needed", "doses"}


def check(condition, field):
    if not condition:
        raise ValueError(field)


@dataclass
class Expected:
    rm: str
    text: str | None = None
    children: tuple = ()
    order: int = 0
    lower: int = 1
    upper: int | None = 1


def expected(q, name):
    """Read the source fixtures directly. Only one has items excluded from storage."""
    def entries(parent):
        for order, item in enumerate(parent["item"]):
            if name == "intake-constraints" and item["linkId"] not in CONSTRAINTS:
                continue
            group = item["type"] == "group"
            nested = tuple(entries(item)) if group else (Expected(VALUES[item["type"]]),)
            yield Expected("CLUSTER" if group else "ELEMENT", item["text"], nested, order,
                           int(item.get("required", False)), None if item.get("repeats") else 1)
    tree = Expected("ITEM_TREE", "Answers", tuple(entries(q)))
    evaluation = Expected("EVALUATION", "Questionnaire responses", (tree,))
    return Expected("COMPOSITION", q["title"], (evaluation,))


def interval(element, low, high, field):
    flags = {"lower_included": "true", "lower_unbounded": "false", "lower": str(low),
             "upper_unbounded": "true" if high is None else "false"}
    if high is not None:
        flags.update(upper_included="true", upper=str(high))
    check(len(element) == len(flags) and {v.tag: v.text for v in element} == flags, field)


def metadata(root, key, title):
    check([n.tag for n in root] == ["language", "description", "template_id", "concept", "definition"]
          and root.findtext("template_id/value") == "bridge-draft-" + key[:16] + ".v0"
          and root.findtext("concept") == title, "template")
    desc = root.find("description")
    for lang in (root.find("language"), desc.find("details/language")):
        check(lang.findtext("code_string") == "en" and lang.findtext("terminology_id/value") == "ISO_639-1",
              "language")
    check([(e.tag, e.get("id"), e.text) for e in desc if e.tag != "details"] == [
        ("original_author", "generator", "openEHR bridge"), ("lifecycle_state", None, "unmanaged"),
        ("other_details", "status", "draft"), ("other_details", "source_sha256", key)]
        and len(desc.findall("details")) == 1 and len(desc.find("details")) == 2
        and desc.findtext("details/purpose") == "Generated draft for review only. No clinical approval.",
        "description")


def verify(xml, model, fixture):
    """Walk three trees in lockstep. Derive Web Template expectations after the XML checks."""
    check(xml.getprevious() is None and xml.getnext() is None, "xml")
    root = deepcopy(xml)
    for e in root.iter():
        check(isinstance(e.tag, str) and etree.QName(e).namespace == NS, "namespace")
        e.tag = etree.QName(e).localname
    key = model["sources"][0]["sha256"]
    target = expected(*fixture)
    metadata(root, key, target.text)
    nodes = model["clinical"]["nodes"]
    by_path = {n.get("path", ""): n for n in nodes}
    check(len({n["id"] for n in nodes}) == len(by_path) == len(nodes), "canonical")
    check(model["metadata"]["status"] == "draft" and model["metadata"]["language"] == "en"
          and model["metadata"]["title"][0]["text"] == target.text, "canonical")
    check(sorted((c["kind"], c["status"], c["required"]) for c in model["context"]) == sorted(
        (k, "unresolved", True) for k in ("subject", "respondent", "composer", "event-time",
                                          "missingness", "provenance")), "context")
    projection = []

    def visit(obj, ref, path, parent, terms, sdk_parent, incoming):
        rm = ref.rm
        node = by_path.pop(path)
        check(node["rmClass"] == obj.findtext("rm_type_name") == rm and node["order"] == ref.order
              and node["semantics"] == {"status": "unresolved"}
              and node.get("parentId") == (parent["id"] if parent else None), "canonical")
        check((node.get("attribute"), node.get("existence"), node.get("cardinality")) == incoming, "canonical")
        check(node["occurrences"] == {"min": ref.lower, "max": ref.upper}, "canonical")
        interval(obj.find("occurrences"), ref.lower, ref.upper, "occurrences")
        scope = rm in ("COMPOSITION", "EVALUATION")
        if scope:
            terms = []
        code = f"at{len(terms):04d}" if ref.text else ""
        check(obj.findtext("node_id") == code and node.get("nodeId", "") == code, "node-id")
        check(node.get("labels") == ([{"language": "en", "text": ref.text}] if ref.text else None), "labels")
        if ref.text:
            terms.append((code, [("text", ref.text), ("description", ref.text)]))
        aid = f"openEHR-EHR-{rm}.bridge_draft_{key[:16]}.v0" if scope else None
        check(obj.findtext("archetype_id/value") == node.get("archetypeId") == aid, "archetype")
        check(all(e.tag in {"rm_type_name", "occurrences", "node_id", "attributes",
                               "archetype_id", "term_definitions"} for e in obj), "unsupported")
        # The SDK Filter folds a DV into its ELEMENT and removes the ITEM_TREE wrapper.
        if rm not in ("ELEMENT", "ITEM_TREE"):
            owner = parent if rm in INPUTS else node
            counts = owner["occurrences"]
            projection.append((sdk_parent, path, rm, aid or owner["nodeId"], owner["labels"][0]["text"],
                               counts["min"], counts["max"] if counts["max"] is not None else -1))
            sdk_parent = path
        attrs = obj.findall("attributes")
        check(len(attrs) == int(bool(ref.children)), "attributes")
        if attrs:
            attr = attrs[0]
            name = {"COMPOSITION": "content", "EVALUATION": "data", "ELEMENT": "value"}.get(rm, "items")
            multi = name in ("content", "items")
            check(attr.findtext("rm_attribute_name") == name and
                  attr.get(TYPE) == ("C_MULTIPLE_ATTRIBUTE" if multi else "C_SINGLE_ATTRIBUTE"), "attributes")
            minimum = int(rm != "ITEM_TREE" or any(child.lower for child in ref.children))
            interval(attr.find("existence"), minimum, 1, "existence")
            card = attr.find("cardinality")
            check((card is not None) == multi, "cardinality")
            bounds = None
            if multi:
                check(card.findtext("is_ordered") == "true" and card.findtext("is_unique") == "false", "cardinality")
                maximum = 1 if name == "content" else None
                interval(card.find("interval"), 1, maximum, "cardinality")
                bounds = {"min": 1, "max": maximum, "ordered": True, "unique": False}
            for child, wanted in zip(attr.findall("children"), ref.children, strict=True):
                check(child.get(TYPE) == ("C_ARCHETYPE_ROOT" if name == "content" else "C_COMPLEX_OBJECT"),
                      "object-type")
                predicate = child.findtext("archetype_id/value") or child.findtext("node_id")
                local_path = path + "/" + name + (f"[{predicate}]" if predicate else "")
                visit(child, wanted, local_path, node, terms, sdk_parent, (name, {"min": minimum, "max": 1}, bounds))
        if scope:
            # Never turn a term list or its <items> into a dict. Duplicate keys would disappear.
            observed = [(t.get("code"), [(i.get("id"), i.text) for i in t]) for t in obj.findall("term_definitions")]
            check(observed == terms, "terms")

    visit(root.find("definition"), target, "", None, [], None, (None, None, None))
    check(not by_path, "extra-nodes")
    return lambda wt: verify_sdk(wt, root.findtext("template_id/value"), projection, len(nodes))


def verify_sdk(wt, template, projected, count):
    check(wt["templateId"] == template and wt["version"] == "2.3" and wt["languages"] == ["en"]
          and wt["defaultLanguage"] == "en", "sdk")
    actual, technical = [], []
    entry = projected[1][1]
    paths = set()

    def visit(node, parent):
        path, rm = node["aqlPath"], node["rmType"]
        check(path not in paths, "sdk-path")
        paths.add(path)
        if "nodeId" in node:
            label = node["name"]
            check(node["localizedNames"] == node["localizedDescriptions"] == {"en": label}
                  and node["localizedName"] == label and node.get("inputs") == INPUTS.get(rm), "sdk-values")
            actual.append((parent, path, rm, node["nodeId"], label, node["min"], node["max"]))
        else:
            check(path == parent + "/" + path.rsplit("/", 1)[1], "sdk-parent")
            technical.append((path, rm, node["min"], node["max"], node.get("inContext", False)))
        for child in node.get("children", []):
            visit(child, path)

    visit(wt["tree"], None)
    check(actual == projected, "sdk-projection")
    check(sorted(technical) == sorted([
        (entry + "/subject", "PARTY_PROXY", 1, 1, True), (entry + "/language", "CODE_PHRASE", 1, 1, True),
        (entry + "/encoding", "CODE_PHRASE", 1, 1, True), ("/composer", "PARTY_PROXY", 1, 1, True),
        ("/language", "CODE_PHRASE", 1, 1, True), ("/context", "EVENT_CONTEXT", 0, 1, False),
        ("/context/start_time", "DV_DATE_TIME", 1, 1, False), ("/context/setting", "DV_CODED_TEXT", 1, 1, False),
        ("/category", "DV_CODED_TEXT", 1, 1, True), ("/territory", "CODE_PHRASE", 1, 1, True)]), "sdk-context")
    return {"xmlObjects": count, "sdkModeledNodes": len(actual), "sdkTechnicalNodes": len(technical)}
