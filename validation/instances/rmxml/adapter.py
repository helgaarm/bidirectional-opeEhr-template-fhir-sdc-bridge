"""Restricted RM XML wire format. The caller validates model, context and answers with the bridge."""
from decimal import Decimal, DecimalException
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import runpy
import subprocess
import tempfile

from lxml import etree

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
# Share the bounded JSON reader, exact decimal emitter and loss checks used for FLAT readback.
JSON = runpy.run_path(str(HERE.parent / "flat/adapter.py"))
NS = "http://schemas.openehr.org/v1"
XSI = "http://www.w3.org/2001/XMLSchema-instance"
TYPE = f"{{{XSI}}}type"
BASE = "https://specifications.openehr.org/releases/ITS-XML/Release-1.0.2/components/ALL/"
LIMIT = 262144


def require(ok):
    if not ok:
        raise ValueError("Unsupported COMPOSITION XML")


def prepare(cache, fetch):
    """Acquire only the three additional pinned schema files and the existing BaseTypes pin."""
    cache = cache.resolve()
    require(not cache.is_relative_to(ROOT) and os.pathsep not in str(cache))
    pins = json.loads((HERE / "schemas.lock.json").read_bytes())
    shared = json.loads((ROOT / "comparison/fixtures/sources.lock.json").read_bytes())["pins"]["v1/BaseTypes.xsd"]
    require(shared["url"] == BASE + "BaseTypes.xsd")
    pins["BaseTypes.xsd"] = shared["sha256"]
    require(set(pins) == {"Composition.xsd", "Content.xsd", "Structure.xsd", "BaseTypes.xsd"})
    sources = {}
    for name, digest in pins.items():
        path = cache / "v1" / name
        require(path.resolve() == path)
        if fetch and not path.exists():
            data = subprocess.check_output(["curl", "-qfsS", "--proto", "=https", "--max-time", "60",
                                            "--max-filesize", "2000000", "--retry", "2", BASE + name], timeout=200)
            require(sha256(data).hexdigest() == digest)
            path.parent.mkdir(parents=True, exist_ok=True)
            with path.open("xb") as stream:
                stream.write(data)
        require(path.is_file() and path.stat().st_size <= 2000000)
        data = path.read_bytes()
        require(sha256(data).hexdigest() == digest)
        sources["memory:///" + name] = data

    class Resolver(etree.Resolver):
        def resolve(self, url, public_id, context):
            require(url in sources)
            return self.resolve_string(sources[url], context, base_url=url)

    parser = etree.XMLParser(no_network=True, load_dtd=False, resolve_entities=False)
    parser.resolvers.add(Resolver())
    key = "memory:///Composition.xsd"
    return etree.XMLSchema(etree.fromstring(sources[key], parser, base_url=key))


# Required children in XSD sequence order for the two admitted models.
FIELDS = {
    "COMPOSITION": "name archetype_details language territory category composer context content",
    "EVALUATION": "name archetype_details language encoding subject data",
    "ITEM_TREE": "name items",
    "CLUSTER": "name items",
    "ELEMENT": "name value",
    "ARCHETYPED": "archetype_id template_id rm_version",
    "ARCHETYPE_ID": "value",
    "TEMPLATE_ID": "value",
    "CODE_PHRASE": "terminology_id code_string",
    "TERMINOLOGY_ID": "value",
    "DV_CODED_TEXT": "value defining_code",
    "EVENT_CONTEXT": "start_time setting",
    "PARTY_IDENTIFIED": "name",
    "PARTY_SELF": "",
    "DV_DATE_TIME": "value",
    "DV_BOOLEAN": "value",
    "DV_TEXT": "value",
    "DV_COUNT": "magnitude",
    "DV_QUANTITY": "magnitude units precision",
}
LOCATABLE = {"COMPOSITION", "EVALUATION", "ITEM_TREE", "CLUSTER", "ELEMENT"}
TAGS = {"composition", *(field for fields in FIELDS.values() for field in fields.split())}
TEMPLATES = {
    "bridge-draft-6ce605cf090dac92.v0": ("openEHR-EHR-COMPOSITION.bridge_draft_6ce605cf090dac92.v0",
                                         "openEHR-EHR-EVALUATION.bridge_draft_6ce605cf090dac92.v0"),
    "bridge-draft-8bfaf4238cd722a5.v0": ("openEHR-EHR-COMPOSITION.bridge_draft_8bfaf4238cd722a5.v0",
                                         "openEHR-EHR-EVALUATION.bridge_draft_8bfaf4238cd722a5.v0"),
}
PREFIX = "{" + NS + "}"


def encode(record):
    root = etree.Element(PREFIX + "composition", nsmap={None: NS, "xsi": XSI})

    def write(node, obj, parent, depth):
        require(depth <= 16 and isinstance(obj, dict))
        kind = obj["_type"]
        fields = FIELDS[kind].split()
        if kind == "ARCHETYPED" and parent == "EVALUATION":
            fields.remove("template_id")
        expected = {"_type", *fields}
        if kind in LOCATABLE:
            expected.add("archetype_node_id")
            node.set("archetype_node_id", obj["archetype_node_id"])
        require(set(obj) == expected)
        field = etree.QName(node).localname
        if field in ("composer", "subject", "content", "data", "items") or (parent, field) == ("ELEMENT", "value"):
            node.set(TYPE, kind)
        for key in fields:
            value = obj[key]
            if key in ("items", "content"):
                require(isinstance(value, list) and 0 < len(value) <= 512)
                for item in value:
                    write(etree.SubElement(node, PREFIX + key), item, kind, depth + 1)
            else:
                child = etree.SubElement(node, PREFIX + key)
                if isinstance(value, dict):
                    write(child, value, kind, depth + 1)
                elif type(value) is str:
                    child.text = value
                else:
                    require(type(value) in (int, bool, Decimal))
                    child.text = JSON["dump"](value).decode()

    write(root, record, None, 1)
    return root


def parse(data):
    require(len(data) <= LIMIT and b"\0" not in data and b"<!" not in data)
    # Only a UTF-8 declaration may precede the root. Block PIs and alternate encoding declarations.
    declaration = br"""^<\?xml\s+version=(['"])1\.0\1(?:\s+encoding=(['"])(?:UTF-8|utf-8)\2)?\s*\?>"""
    require(b"<?" not in re.sub(declaration, b"", data))
    parser = etree.XMLParser(encoding="UTF-8", no_network=True, load_dtd=False, resolve_entities=False)
    return etree.fromstring(data, parser)


def guard(root, schema):
    require(root.tag == PREFIX + "composition")
    count = 0

    def visit(node, depth):
        nonlocal count
        count += 1
        require(count <= 4096 and depth <= 16 and node.nsmap == {None: NS, "xsi": XSI})
        name = etree.QName(node).localname
        require(name in TAGS and node.tag == PREFIX + name)
        require(set(node.attrib) <= {"archetype_node_id", TYPE})
        require(len(node.get("archetype_node_id", "")) <= 128)
        require(TYPE not in node.attrib or node.get(TYPE) in FIELDS)
        require(not (node.tail or "").strip(" \t\r\n") and len(node.text or "") <= 4096)
        if len(node):
            require(not (node.text or "").strip(" \t\r\n"))
            for child in node:
                visit(child, depth + 1)
        elif name in ("precision", "magnitude"):
            JSON["number"](node.text)
        elif name == "units":
            require(node.text == "cm")
        elif name == "rm_version":
            require(node.text == "1.1.0")

    visit(root, 1)
    schema.assertValid(root)
    template_id = root.findtext("archetype_details/template_id/value", namespaces={"": NS})
    require(template_id in TEMPLATES)
    entry, = root.findall(PREFIX + "content")
    for node, expected in zip((root, entry), TEMPLATES[template_id], strict=True):
        require(node.get("archetype_node_id") == expected)
        require(node.findtext("archetype_details/archetype_id/value", namespaces={"": NS}) == expected)
    for value in root.iter(PREFIX + "value"):
        kind = value.get(TYPE)
        if kind == "DV_QUANTITY":
            magnitude = value.findtext(PREFIX + "magnitude")
            precision = value.findtext(PREFIX + "precision")
            require(precision is not None)
            amount = JSON["scaled"](JSON["number"](magnitude), JSON["number"](precision))
            require(JSON["dump"](amount).decode() == magnitude)
        elif kind == "DV_COUNT":
            count = JSON["number"](value.findtext(PREFIX + "magnitude"))
            require(type(count) is int and 0 <= count < 2**31)
        elif kind == "DV_BOOLEAN":
            require(value.findtext(PREFIX + "value") in ("true", "false"))


def sdk(jars, xml):
    require(len(xml) <= LIMIT)
    with tempfile.TemporaryDirectory() as folder:
        command = ["java", "-Xmx512m", "-Duser.language=en", "-Duser.country=US", "-Duser.timezone=UTC",
                   f"-Duser.home={folder}", f"-Djava.io.tmpdir={folder}",
                   "-Djavax.xml.accessExternalDTD=", "-Djavax.xml.accessExternalSchema=",
                   "-Djdk.xml.maxElementDepth=16", "-cp", jars, HERE / "ReadComposition.java"]
        result = subprocess.run(command, input=xml, cwd=folder, check=True, timeout=60,
                                stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
    obj = JSON["load"](result.stdout, sdk_output=True)
    entry, = obj["content"]
    for node in (obj, entry):
        details = node["archetype_details"]
        details["_type"] = "ARCHETYPED"
        details["archetype_id"]["_type"] = "ARCHETYPE_ID"
    obj["archetype_details"]["template_id"]["_type"] = "TEMPLATE_ID"
    JSON["restore_scales"](entry["data"])
    return obj


def compare(a, b):
    # The schema accepts fields outside this subset and JAXB may silently discard them.
    # Compare the entire XML tree after SDK readback, ignoring only layout around nested nodes.
    require(a.tag == b.tag and a.attrib == b.attrib and len(a) == len(b))
    if not len(a):
        require(a.text == b.text)
    for x, y in zip(a, b, strict=True):
        compare(x, y)


def convert(jars, data, cache, forward):
    try:
        if cache is None:
            cache = Path(os.environ.get("COMPARISON_CACHE", ROOT.parent / "bridge-comparison-cache"))
        schema = prepare(cache, False)
        if forward:
            source = JSON["load"](data)
            root = encode(source)
        else:
            root = parse(data)
        guard(root, schema)
        # Pass a fresh serialization to the SDK. Never pass raw input, arbitrary class names or DTDs.
        restored = sdk(jars, etree.tostring(root, encoding="UTF-8"))
        # Preserve an explicit zero offset only when the SDK emitted the identical UTC instant as Z.
        supplied = root.findtext("context/start_time/value", namespaces={"": NS})
        start = restored["context"]["start_time"]
        if supplied.endswith("+00:00") and start["value"] == supplied[:-6] + "Z":
            start["value"] = supplied
        compare(root, encode(restored))
        canonical = JSON["dump"](restored)
        if forward:
            require(canonical == JSON["dump"](source))
            output = etree.tostring(root, encoding="UTF-8", pretty_print=True)
        else:
            output = canonical
        require(len(output) <= LIMIT)
        return output
    except (ValueError, LookupError, TypeError, AttributeError, RecursionError, DecimalException, OSError,
            etree.LxmlError, subprocess.SubprocessError):
        raise ValueError("Unsupported or lossy COMPOSITION XML") from None


def to_xml(jars, data, cache=None):
    return convert(jars, data, cache, True)


def from_xml(jars, data, cache=None):
    return convert(jars, data, cache, False)
