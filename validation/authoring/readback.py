"""Read two synthetic drafts independently. Use the manifest only to join identities."""
from collections import Counter
from hashlib import sha256
from html import escape
import json
import re
from typing import NamedTuple

from lxml import etree

NS = "http://schemas.openehr.org/v1"
TYPE = "{http://www.w3.org/2001/XMLSchema-instance}type"
FHIR = {"group": "group", "display": "display", "boolean": "boolean", "text": "text", "integer": "count"}
OPT = {"DV_BOOLEAN": "boolean", "DV_TEXT": "text", "DV_COUNT": "count"}
WARNINGS = {"en": "Draft for review. No clinical use.", "nb": "Utkast til vurdering. Ikke til klinisk bruk.",
            "nn": "Utkast til vurdering. Ikkje til klinisk bruk."}
PURPOSE = {"en": "Generated draft for review only. No clinical approval.",
           "nb": "Generert utkast kun for vurdering. Ingen klinisk godkjenning.",
           "nn": "Generert utkast berre for vurdering. Inga klinisk godkjenning."}
XML_ATTRIBUTES = {"original_author": "id", "other_details": "id", "items": "id",
                  "term_definitions": "code", "attributes": TYPE, "children": TYPE}
XML_CHILDREN = {
    "template": ["language", "description", "template_id", "concept", "definition"],
    "language": ["terminology_id", "code_string"],
    "description": ["original_author", "lifecycle_state", "other_details", "other_details", "details"],
    "details": ["language", "purpose"],
    "terminology_id": ["value"], "template_id": ["value"], "archetype_id": ["value"],
    "term_definitions": ["items", "items"],
    "cardinality": ["is_ordered", "is_unique", "interval"],
}


class Row(NamedTuple):
    parent: str | None
    order: int
    kind: str
    text: str
    bounds: tuple[int, int | None] | None


def _check(ok):
    if not ok:
        raise ValueError("draft-mismatch")


def _unique(pairs):
    result = dict(pairs)
    _check(len(result) == len(pairs))
    return result


def _questionnaire(raw):
    _check(len(raw) <= 262_144)
    q = json.loads(raw.decode("utf-8"), object_pairs_hook=_unique)
    lang = q["language"]
    narrative = (f'<div xmlns="http://www.w3.org/1999/xhtml" lang="{lang}" xml:lang="{lang}">'
                 f'<p>{escape(q["title"], quote=False)}</p><p>{WARNINGS[lang]}</p></div>')
    _check(q.keys() == {"resourceType", "status", "experimental", "language", "title", "text", "item"}
           and q["resourceType"] == "Questionnaire" and q["status"] == "draft" and q["experimental"] is True
           and q["text"] == {"status": "additional", "div": narrative})
    rows, rules = {}, {}

    def visit(items, parent):
        _check(isinstance(items, list) and items)
        for order, item in enumerate(items):
            key, kind = item["linkId"], FHIR[item["type"]]
            _check(key not in rows)
            keys = {"linkId", "type", "text"}
            bounds = None
            if kind != "display":
                keys.update(("required", "repeats"))
                _check(type(item["required"]) is bool and type(item["repeats"]) is bool)
                bounds = (int(item["required"]), None if item["repeats"] else 1)
            rows[key] = Row(parent, order, kind, item["text"], bounds)
            if kind == "group":
                keys.add("item")
                visit(item["item"], key)
            if "enableWhen" in item:
                keys.add("enableWhen")
                condition, = item["enableWhen"]
                _check(condition.keys() == {"question", "operator", "answerBoolean"}
                       and condition["operator"] == "=" and type(condition["answerBoolean"]) is bool)
                source = rows[condition["question"]]
                _check(source.parent == parent and source.order < order and source.kind == "boolean"
                       and source.bounds == (1, 1) and kind not in ("display", "group") and bounds[0] == 0)
                rules[key] = (condition["question"], condition["answerBoolean"])
            _check(keys == item.keys())

    visit(q["item"], None)
    return (q["title"], q["language"]), rows, rules


def _interval(node):
    low = node.findtext("lower")
    _check(low in ("0", "1"))
    unbounded = node.findtext("upper_unbounded") == "true"
    fields = {"lower_included": "true"}
    if not unbounded:
        fields["upper_included"] = "true"
    fields.update(lower_unbounded="false", upper_unbounded="true" if unbounded else "false", lower=low)
    if not unbounded:
        fields["upper"] = "1"
    _check([(v.tag, v.text) for v in node] == list(fields.items()))
    return int(low), None if unbounded else 1


def _children(obj, name):
    """Check attribute existence separately from collection size and child occurrences."""
    fields = ["rm_type_name", "occurrences", "node_id", "attributes"]
    if name in ("content", "data"):
        fields += ["archetype_id"] + ["term_definitions"] * len(obj.findall("term_definitions"))
    _check([v.tag for v in obj] == fields)
    attr, = obj.findall("attributes")
    children = attr.findall("children")
    multiple = name in ("items", "content")
    parts = ["rm_attribute_name", "existence"] + ["children"] * len(children)
    if multiple:
        parts.append("cardinality")
    _check(attr.findtext("rm_attribute_name") == name and children and (name == "items" or len(children) == 1)
           and attr.get(TYPE) == ("C_MULTIPLE_ATTRIBUTE" if multiple else "C_SINGLE_ATTRIBUTE")
           and [v.tag for v in attr] == parts)
    minimum = int(obj.findtext("rm_type_name") != "ITEM_TREE"
                  or any(_interval(child.find("occurrences"))[0] for child in children))
    _check(_interval(attr.find("existence")) == (minimum, 1))
    if multiple:
        card = attr.find("cardinality")
        _check(card.findtext("is_ordered") == "true" and card.findtext("is_unique") == "false"
               and _interval(card.find("interval")) == (1, 1 if name == "content" else None))
    for child in children:
        _check(child.get(TYPE) == ("C_ARCHETYPE_ROOT" if name == "content" else "C_COMPLEX_OBJECT"))
    return children


def _terms(obj):
    # at0000 is local to each archetype. Descriptions in this draft repeat the label.
    terms = {}
    for term in obj.findall("term_definitions"):
        code = term.get("code")
        text, description = term
        _check(code == f"at{len(terms):04d}" and text.get("id") == "text"
               and description.get("id") == "description" and description.text == text.text)
        terms[code] = text.text
    return terms


def _xml(raw):
    _check(len(raw) <= 65_536 and b"<!DOCTYPE" not in raw and b"\0" not in raw)
    parser = etree.XMLParser(encoding="UTF-8", no_network=True, load_dtd=False, resolve_entities=False)
    root = etree.fromstring(raw, parser)
    _check(not root.getroottree().docinfo.doctype and root.getprevious() is None and root.getnext() is None)
    for element in root.iter():
        _check(isinstance(element.tag, str) and etree.QName(element).namespace == NS)
        element.tag = etree.QName(element).localname
        attr = XML_ATTRIBUTES.get(element.tag)
        _check(list(element.attrib) == ([attr] if attr else []))
        if len(element):
            _check(not (element.text or "").strip() and not any((v.tail or "").strip() for v in element))
    # _children and _interval check variable structures. Everything else has a fixed shape or is a leaf.
    for element in root.iter():
        if element.tag not in ("definition", "children", "attributes", "existence", "occurrences", "interval"):
            _check([v.tag for v in element] == XML_CHILDREN.get(element.tag, []))
    return root


def _opt(raw):
    root = _xml(raw)
    _check(root.tag == "template")
    title, language = root.findtext("concept"), root.findtext("language/code_string")
    desc = root.find("description")
    author, state, status, source, details = desc
    digest = source.text
    _check(author.get("id") == "generator" and author.text == "openEHR bridge" and state.text == "unmanaged"
           and status.get("id") == "status" and status.text == "draft" and source.get("id") == "source_sha256"
           and details.findtext("purpose") == PURPOSE[language]
           and desc.findtext("details/language/code_string") == language and re.fullmatch("[a-f0-9]{64}", digest)
           and root.findtext("template_id/value") == f"bridge-draft-{digest[:16]}.v0")
    for lang in (root.find("language"), desc.find("details/language")):
        _check(lang.findtext("terminology_id/value") == "ISO_639-1")
    composition = root.find("definition")
    evaluation, = _children(composition, "content")
    tree, = _children(evaluation, "data")
    for obj, rm, code in ((composition, "COMPOSITION", "at0000"), (evaluation, "EVALUATION", "at0000"),
                          (tree, "ITEM_TREE", "at0001")):
        _check(obj.findtext("rm_type_name") == rm and obj.findtext("node_id") == code
               and _interval(obj.find("occurrences")) == (1, 1))
        if rm != "ITEM_TREE":
            _check(obj.findtext("archetype_id/value") == f"openEHR-EHR-{rm}.bridge_draft_{digest[:16]}.v0")
    terms = _terms(evaluation)
    _check(_terms(composition) == {"at0000": title} and terms.pop("at0001") == "Data"
           and terms.pop("at0000") == ("Evaluation" if language == "en" else "Vurdering"))
    rows = {}

    def visit(container, prefix, parent):
        for order, obj in enumerate(_children(container, "items")):
            code, rm = obj.findtext("node_id"), obj.findtext("rm_type_name")
            _check(rm in ("CLUSTER", "ELEMENT"))
            path, kind = f"{prefix}/items[{code}]", "group"
            if rm == "ELEMENT":
                value, = _children(obj, "value")
                _check([v.tag for v in value] == ["rm_type_name", "occurrences", "node_id"]
                       and value.findtext("node_id") == ""
                       and _interval(value.find("occurrences")) == (1, 1))
                path += "/value"
                kind = OPT[value.findtext("rm_type_name")]
            rows[path] = Row(parent, order, kind, terms.pop(code), _interval(obj.find("occurrences")))
            if rm == "CLUSTER":
                visit(obj, path, path)

    visit(tree, f"/content[{evaluation.findtext('archetype_id/value')}]/data[at0001]", None)
    _check(not terms)
    return (title, language), rows, digest


def _scope(rows, key):
    parent = rows[key].parent
    while parent is not None:
        yield parent
        parent = rows[parent].parent


def _compare(model, questionnaire, opt, paths):
    meta, form, rules = _questionnaire(questionnaire)
    header, clinical, digest = _opt(opt)
    _check(meta == header == (model["title"], model["language"]) and model["status"] == "draft")
    _check(len(clinical) == len(model["clinical"]) == len(paths) and set(paths.values()) == clinical.keys())
    order = Counter()
    for node in model["clinical"]:
        parent = paths[node["parentId"]] if "parentId" in node else None
        kind = "group" if node["kind"] == "group" else node["valueType"]
        bounds = node["occurs"]["min"], node["occurs"]["max"]
        _check(clinical[paths[node["id"]]] == Row(parent, order[parent], kind, node["label"], bounds))
        order[parent] += 1

    bound = {b["presentationId"]: paths[b["clinicalId"]] for b in model["bindings"]}
    mapped = set(bound.values())
    _check(len(mapped) == len(bound) == len(model["bindings"]) and bound.keys() <= form.keys())
    _check(all(clinical[k].kind == "group" and clinical[k].bounds == (1, 1) for k in clinical.keys() - mapped))
    _check(len(form) == len(model["presentation"]))
    order.clear()
    for item in model["presentation"]:
        key, parent, kind = item["id"], item.get("parentId"), item["kind"]
        bounds = None
        if key in bound:
            path = bound[key]
            _check([bound[k] for k in _scope(form, key) if k in bound]
                   == [k for k in _scope(clinical, path) if k in mapped])
            _check(kind == ("group" if clinical[path].kind == "group" else "question"))
            kind, bounds = clinical[path].kind, clinical[path].bounds
        elif kind == "group":
            bounds = (int(any(v.bounds and v.bounds[0] for v in form.values() if v.parent == key)), 1)
        else:
            _check(kind == "display")
        _check(form[key] == Row(parent, order[parent], kind, item["label"], bounds))
        order[parent] += 1
    _check(len(rules) == len(model["rules"]))
    for rule in model["rules"]:
        _check(rule["kind"] == "enable-when-boolean" and type(rule["expected"]) is bool
               and rules[rule["targetId"]] == (rule["sourceId"], rule["expected"]))
    # Source identity is a separate check. No field above is recovered from this digest.
    fields = ("schemaVersion", "id", "version", "language", "title", "status", "clinical", "context")
    subset = {k: model[k] for k in fields}
    # The clinical fingerprint uses preorder with sibling order preserved, independent of view order.
    def preorder(parent):
        for node in model["clinical"]:
            if node.get("parentId") == parent:
                yield node
                yield from preorder(node["id"])
    subset["clinical"] = list(preorder(None))
    _check(len(subset["clinical"]) == len(model["clinical"]))
    source = json.dumps(subset, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
    _check(sha256(source.encode("utf-8")).hexdigest() == digest)
    return {"clinicalNodes": len(clinical), "formItems": len(form), "bindings": len(bound), "enableWhen": len(rules),
            "checks": ["clinical-sha256", "identity", "parent", "sibling-order", "type", "text", "occurrences",
                       "existence", "cardinality", "repeat-scope", "local-boolean-condition"],
            "unverified": ["clinical-semantics", "terminology", "context", "value-domains", "units", "precision",
                           "occurrence-identity", "behavioural-equivalence", "rendering", "source-reconstruction"]}


def compare(model: dict, questionnaire: bytes, opt: bytes, paths: dict[str, str]) -> dict:
    """Compare a validated model with its draft bytes, reporting only counts and check scope."""
    try:
        return _compare(model, questionnaire, opt, paths)
    except (ValueError, LookupError, TypeError, AttributeError, RecursionError, etree.LxmlError):
        raise ValueError("draft-mismatch") from None
