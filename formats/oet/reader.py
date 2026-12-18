"""Offline OET 1.0.1 authoring import and guarded, single-entry ADL 1.4 binding."""
from collections import Counter
from copy import deepcopy
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import stat
import tempfile
import urllib.request

from lxml import etree as xml

ROOT = Path(__file__).resolve().parents[2]
VERSION = "1.0.1"
NS = "openEHR/v1/Template"
OET = "{" + NS + "}"
TYPE = "{http://www.w3.org/2001/XMLSchema-instance}type"
SCHEMA = {
    "id": "openEHR-ITS-XML-2.0.0-OET",
    "version": VERSION,
    "canonical": ("https://specifications.openehr.org/releases/ITS-XML/Release-2.0.0/"
                  "components/OET/Release-1.0.1/CompositionTemplate.xsd"),
    "sha256": "9e7241723cb72a13e2ec88e77ff39dcce05426c466ae5c253ec44cd69fdf884a",
}
LIMIT = 1024 * 1024


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args):
        raise ValueError("OET_SCHEMA_REDIRECT")


def _schema_file(cache):
    if cache.is_symlink() or cache.resolve().is_relative_to(ROOT):
        raise ValueError("OET_EXTERNAL_CACHE_REQUIRED")
    path = cache.resolve() / "CompositionTemplate-1.0.1.xsd"
    if path.is_symlink() or (path.exists() and not path.is_file()):
        raise ValueError("OET_SCHEMA_FILE")
    return path


def _verified(data):
    if sha256(data).hexdigest() != SCHEMA["sha256"]:
        raise ValueError("OET_SCHEMA_DIGEST")
    return data


def _schema(cache):
    try:
        fd = os.open(_schema_file(cache), os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
        with os.fdopen(fd, "rb") as stream:
            if not stat.S_ISREG(os.fstat(stream.fileno()).st_mode):
                raise ValueError("OET_SCHEMA_FILE")
            data = _verified(stream.read(65537))
    except OSError:
        raise ValueError("OET_SCHEMA_UNAVAILABLE") from None
    return xml.XMLSchema(xml.fromstring(data, parser=xml.XMLParser(no_network=True)))


def prepare(cache: Path):
    """Explicit acquisition. Never called by read. Refuse to replace a changed pin."""
    path = _schema_file(cache)
    if not path.exists():
        cache.mkdir(parents=True, exist_ok=True)
        opener = urllib.request.build_opener(NoRedirect)
        try:
            with opener.open(SCHEMA["canonical"], timeout=30) as response:
                data = _verified(response.read(65537))
        except OSError:
            raise ValueError("OET_SCHEMA_DOWNLOAD") from None
        with tempfile.TemporaryDirectory(dir=path.parent) as directory:
            staging = Path(directory) / path.name
            staging.write_bytes(data)
            staging.replace(path)
    _schema(cache)


def _parse(data, cache):
    if not isinstance(data, bytes) or not 0 < len(data) <= LIMIT:
        raise ValueError("OET_INPUT_SIZE")
    try:
        text = data.decode("utf-8-sig")
    except UnicodeError:
        raise ValueError("OET_UTF8") from None
    if ("\x00" in text or "<!DOCTYPE" in text or "<!ENTITY" in text
            or re.search(r"<\?(?!xml[ \t\r\n])", text)):
        raise ValueError("OET_UNSAFE_XML")
    declaration = re.match(r"<\?xml\s+[^?]*\?>", text)
    if declaration and "encoding" in declaration[0] and not re.search(
            r"""encoding\s*=\s*['"]utf-8['"]""", declaration[0], re.I):
        raise ValueError("OET_UTF8")
    parser = xml.XMLParser(encoding="utf-8", load_dtd=False, resolve_entities=False,
                           no_network=True, remove_comments=True, huge_tree=False)
    try:
        root = xml.fromstring(data, parser)
    except xml.XMLSyntaxError:
        raise ValueError("OET_XML") from None
    if root.tag != OET + "template":
        raise ValueError("OET_NAMESPACE_OR_ROOT")
    for count, element in enumerate(root.iter(), 1):
        if count > 2048 or sum(1 for _ in element.iterancestors()) >= 32:
            raise ValueError("OET_TREE_LIMIT")
        if any(k.startswith("{") and k != TYPE for k in element.attrib):
            raise ValueError("OET_FOREIGN_ATTRIBUTE")
    if not _schema(cache).validate(root):
        raise ValueError("OET_XSD")
    return root


def _text(value, limit):
    if (not value or len(value.encode("utf-16-le")) > 2 * limit
            or not re.search(r"[^\x00-\x20\x7f-\xa0\s\ufeff]", value)):
        raise ValueError("OET_FIELD")
    return value


def _ref(pointer):
    return {"sourceId": "oet", "pointer": pointer, "syntax": "xml-path"}


def _label(value, pointer):
    # OET 1.0.1 supplies no language declaration for a template name.
    return [{"language": "und", "text": _text(value, 8192), "sourceRefs": [_ref(pointer)]}]


def _local(element):
    return xml.QName(element).localname


def _children(element, pointer):
    indices = Counter()
    for child in element:
        name = _local(child)
        indices[name] += 1
        yield child, f"{pointer}/{name}[{indices[name]}]"


def _type(element):
    # The XSD has already resolved the QName, including any local namespace override.
    return element.get(TYPE, "").strip().split(":")[-1]


def _targets(definition, dependency):
    """Decide the complete binding before changing a single clinical node."""
    if dependency is None:
        return None, "OET_MISSING_ARCHETYPE"
    model = dependency["canonical"]
    adl = model["sources"][0]
    if (adl["format"] != "openEHR-ADL" or adl["version"] != "1.4"
            or dependency["blocked"] or dependency["excluded"]):
        return None, "OET_UNSAFE_DEPENDENCY"
    nodes = model["clinical"]["nodes"]
    if (not nodes or nodes[0].get("archetypeId") != definition.get("archetype_id")
            or nodes[0]["rmClass"] != _type(definition)):
        return None, "OET_ARCHETYPE_MISMATCH"
    if (_type(definition) != "EVALUATION" or set(definition.attrib) != {TYPE, "archetype_id"}
            or any(child.tag != OET + "Rule" for child in definition)):
        return None, "OET_UNSUPPORTED_ASSEMBLY"

    # Single mandatory tree with distinct ELEMENT siblings. Avoid interpreting
    # count rules across alternatives, nested groups or several archetype scopes.
    trees = [n for n in nodes if n["rmClass"] == "ITEM_TREE"]
    elements = [n for n in nodes if n["rmClass"] == "ELEMENT"]
    one = {"min": 1, "max": 1}
    if (len(trees) != 1 or not elements or trees[0].get("parentId") != nodes[0]["id"]
            or trees[0].get("occurrences") != one or trees[0].get("existence") != one
            or any(n.get("parentId") != trees[0]["id"] or n.get("existence") != one
                   or n.get("occurrences") not in (one, {"min": 0, "max": 1})
                   for n in elements)):
        return None, "OET_UNSUPPORTED_SCOPE"
    cardinality = elements[0].get("cardinality")
    by_path = {n.get("path"): n for n in elements}
    if (not cardinality or any(n.get("cardinality") != cardinality for n in elements)
            or len(by_path) != len(elements)):
        return None, "OET_AMBIGUOUS_SCOPE"
    targets = {}
    for rule in definition:
        path = rule.get("path")
        if (len(rule) or set(rule.attrib) != {"path", "min", "max"}
                or rule.get("min") != "1" or rule.get("max") != "1"):
            return None, "OET_UNSUPPORTED_RULE"
        if (not re.fullmatch(r"/data\[at[0-9]+\]/items\[at[0-9]+\]", path)
                or path not in by_path or path in targets):
            return None, "OET_RULE_TARGET"
        targets[path] = by_path[path]["id"]
    minimum = sum(n["occurrences"]["min"] == 1 or n.get("path") in targets for n in elements)
    maximum = cardinality["max"]
    # ADL 1.4 VCOC. Every admitted element has upper bound one.
    if minimum < cardinality["min"] or (maximum is not None and len(elements) > maximum):
        return None, "OET_CARDINALITY_CONFLICT"
    return targets, None


BASE = "/template[1]/definition[1]"


class Inventory:
    """Index the authoring references and retain unsupported constraints in context."""

    def __init__(self, root, digest, dependency):
        definition = root.find(OET + "definition")
        targets, failure = _targets(definition, dependency)
        self.payload_bytes = 0
        self.losses = []
        self.model = {
            "schemaVersion": "0.1.0", "version": "0.1.0",
            "metadata": {"language": "und", "status": "draft",
                         "title": _label(root.findtext(OET + "name"), "/template[1]/name[1]")},
            "sources": [{"id": "oet", "format": "openEHR-OET", "version": VERSION,
                         "dialect": NS, "sha256": digest,
                         "artifactId": _text(root.findtext(OET + "id"), 256)}],
            "dependencies": [dict(SCHEMA)], "clinical": {"nodes": []}, "form": {"items": []},
            "bindings": [], "constructs": [], "expressions": [], "context": [],
        }
        if dependency is not None:
            adl = dependency["canonical"]["sources"][0]
            self.model["sources"].append(deepcopy(adl))
            digest = sha256((digest + adl["sha256"]).encode()).hexdigest()
        self.model["id"] = "oet-" + digest[:24]
        if failure:
            node = self.reference(definition, BASE)
            if dependency is not None:
                self.loss(node, "dependency", failure, BASE)
        else:
            node = self.bind(definition, dependency, targets)
            pointer = "/template[1]/name[1]"
            self.preserve(node, root.find(OET + "name"), pointer, modifier=False,
                          record=self.model["metadata"]["title"][0])
            self.model["metadata"] = deepcopy(dependency["canonical"]["metadata"])
            self.loss(node, "title", "OET_ENTRY_TITLE_FROM_DEPENDENCY", pointer, required=False)
        description = root.find(OET + "description")
        if description is not None:
            pointer = "/template[1]/description[1]"
            self.preserve(node, description, pointer, modifier=False)
            self.loss(node, "description", "OET_DESCRIPTION", pointer, required=False)
        self.result = {
            "canonical": self.model, "losses": self.losses, "blocked": failure is not None,
            "excluded": [n["id"] for n in self.model["clinical"]["nodes"]] if failure else [],
        }

    def loss(self, node, field, code, pointer, required=True):
        self.losses.append({"sourceId": node["id"], "property": field, "code": code,
                            "pointer": pointer, "required": required, "document": "source"})

    def preserve(self, node, element, pointer, *, modifier=True, record=None):
        # Copy each reference's own attributes once, without duplicating descendant
        # subtrees. Other constructs retain the full parsed subtree, including order.
        if record is not None:
            payload = json.dumps(record, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
        else:
            payload = xml.tostring(element, encoding="unicode", with_tail=False)
        # Ancestor namespace declarations may be repeated on every XML fragment.
        self.payload_bytes += len(payload.encode())
        if self.payload_bytes > LIMIT:
            raise ValueError("OET_RESULT_SIZE")
        items = self.model["constructs"]
        ident = f"oet-construct-{len(items) + 1}"
        items.append({"id": ident, "namespace": NS + "#" + _local(element), "version": VERSION,
                      "sourceRefs": [_ref(pointer)], "modifier": modifier, "required": modifier,
                      "preservation": "unsupported" if modifier else "metadata",
                      "mediaType": "application/json" if record is not None else "application/xml",
                      "payload": _text(payload, 65536), "sha256": sha256(payload.encode()).hexdigest()})
        node.setdefault("constructIds", []).append(ident)
        return ident

    def bind(self, definition, dependency, targets):
        adl = deepcopy(dependency["canonical"])
        for key in ("clinical", "context", "constructs", "expressions"):
            self.model[key] = adl[key]
        self.model["dependencies"].extend(adl["dependencies"])
        nodes = adl["clinical"]["nodes"]
        by_id = {n["id"]: i for i, n in enumerate(nodes)}
        for loss in deepcopy(dependency["losses"]):
            # Source is now the template. Resolve ADL evidence via its canonical reference.
            if loss["document"] == "source":
                index = by_id.get(loss["sourceId"], 0)
                loss["document"] = "canonical"
                loss["pointer"] = f"/clinical/nodes/{index}/sourceRefs/0"
            self.losses.append(loss)
        nodes[0]["sourceRefs"].append(_ref(BASE))
        for rule, pointer in _children(definition, BASE):
            element = nodes[by_id[targets[rule.get("path")]]]
            element["sourceRefs"].append(_ref(pointer))
            element["occurrences"] = {"min": 1, "max": 1}
            self.preserve(element, rule, pointer, modifier=False)
        return nodes[0]

    def reference(self, element, pointer, parent=None, order=0):
        nodes = self.model["clinical"]["nodes"]
        context = element.tag == OET + "Context"
        node = {"id": f"oet-node-{len(nodes) + 1}", "order": order,
                "rmClass": "EVENT_CONTEXT" if context else _type(element),
                "sourceRefs": [_ref(pointer)], "semantics": {"status": "unresolved"}}
        if parent:
            node["parentId"] = parent["id"]
        if not context:
            node["archetypeId"] = _text(element.get("archetype_id"), 256)
            self.loss(node, "archetypeId", "OET_UNBOUND_REFERENCE", pointer + "/@archetype_id")
        if "name" in element.attrib:
            node["labels"] = _label(element.get("name"), pointer + "/@name")
        nodes.append(node)
        self.preserve(node, element, pointer, record={
            "element": _local(element), "type": _type(element), "attributes": dict(element.attrib)})
        for field in ("from_template", "template_id", "hide_on_form", "path", "min", "max", "annotation"):
            if field in element.attrib:
                self.loss(node, field, "OET_" + field.upper(), pointer + "/@" + field)
        index = 0
        for child, location in _children(element, pointer):
            if "archetype_id" in child.attrib or child.tag == OET + "Context":
                self.reference(child, location, node, index)
                index += 1
            else:
                self.constraint(node, child, location)
        return node

    def constraint(self, node, element, pointer):
        construct = self.preserve(node, element, pointer)
        name = _local(element)
        self.loss(node, name, "OET_" + name.upper(), pointer)
        if name == "Rule":
            for field in ("min", "max", "default", "hide_on_form", "clone", "exclusive", "name", "annotation"):
                if field in element.attrib:
                    self.loss(node, field, "OET_RULE_" + field.upper(), pointer + "/@" + field)
            for child, location in _children(element, pointer):
                self.loss(node, _local(child), "OET_RULE_" + _local(child).upper(), location)
        if name == "Conditional" or element.find(OET + "conditionalNode") is not None:
            condition = element if name == "Conditional" else element.find(OET + "conditionalNode")
            path = pointer if name == "Conditional" else pointer + "/conditionalNode[1]"
            expressions = self.model["expressions"]
            ident = f"oet-expression-{len(expressions) + 1}"
            expressions.append({"id": ident, "language": "openEHR-OET", "version": VERSION,
                                "purpose": "constraint", "context": node["id"], "required": True,
                                "text": _text(xml.tostring(condition, encoding="unicode", with_tail=False), 16384),
                                "sourceRefs": [_ref(path)], "executable": False, "constructIds": [construct]})
            node.setdefault("expressionIds", []).append(ident)


def read(data: bytes, cache: Path, dependency=None):
    """dependency is trusted AdlReader output from local ADL bytes, never input JSON."""
    try:
        root = _parse(data, cache)
        result = Inventory(root, sha256(data).hexdigest(), dependency).result
        if len(json.dumps(result, separators=(",", ":"))) > LIMIT:
            raise ValueError("OET_RESULT_SIZE")
        return result
    except (xml.LxmlError, TypeError, KeyError, AttributeError, IndexError, UnicodeError):
        raise ValueError("OET_INVALID") from None
