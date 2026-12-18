"""Bounded FHIR R4 QuestionnaireResponse wire codec. The Java plan checks clinical context."""
from decimal import Decimal
import json
import re

from lxml import etree as xml

ROOT = "QuestionnaireResponse"
URI = "http://hl7.org/fhir"
NS = "{" + URI + "}"
LIMIT = 1024 * 1024
ELEMENTS = 4096
DEPTH = 20
ARRAYS = {"item", "answer"}
FIELDS = {
    ROOT: ("questionnaire", "status", "subject", "authored", "item"),
    "subject": ("reference",),
    "item": ("linkId", "text", "answer", "item"),
    "answer": ("valueBoolean", "valueInteger", "valueString", "valueQuantity"),
    "valueQuantity": ("value", "unit", "system", "code"),
}


class _Number(str):
    """A JSON number token, never a quoted string or binary float."""


def _require(condition):
    if not condition:
        raise ValueError("QR_WIRE_REFUSED")


def _bounded(data):
    _require(isinstance(data, bytes) and 0 < len(data) <= LIMIT)
    return data


def _unique(pairs):
    result = dict(pairs)
    _require(len(result) == len(pairs))
    return result


def _fields(name, obj):
    _require(isinstance(obj, dict))
    ordered = [key for key in FIELDS[name] if key in obj]
    _require(len(obj) == len(ordered))
    if name == "answer":
        _require(len(obj) == 1)
    elif name == "item":
        _require("linkId" in obj and ("answer" in obj) != ("item" in obj))
    else:
        _require(len(obj) == len(FIELDS[name]))
    if name == ROOT:
        _require(obj["status"] == "completed")
    if name == "valueQuantity":
        _require(obj["system"] == "http://unitsofmeasure.org" and obj["unit"] == obj["code"])
    return ordered


def _primitive(name, value):
    if name == "valueBoolean":
        _require(type(value) is bool)
        return "true" if value else "false"
    if name == "valueInteger":
        _require(type(value) is _Number and re.fullmatch(r"0|-?[1-9][0-9]{0,9}", value))
        _require(-(2**31) <= int(value) < 2**31)
    elif name == "value":
        _require(type(value) is _Number and re.fullmatch(r"-?(0|[1-9][0-9]{0,11})(\.[0-9]{1,4})?", value))
        number = Decimal(value)
        _require(len(number.as_tuple().digits) <= 12 and not (number.is_zero() and number.is_signed()))
    else:
        _require(type(value) is str and value.strip() and len(value.encode("utf-8")) <= 65536)
    return value


def _emit(element, name, value, depth, count):
    _require(depth <= DEPTH and count <= ELEMENTS)
    if name not in FIELDS:
        element.set("value", _primitive(name, value))
        return count
    for key in _fields(name, value):
        rows = value[key] if key in ARRAYS else [value[key]]
        _require(isinstance(rows, list) and rows)
        for row in rows:
            child = xml.SubElement(element, NS + key)
            count = _emit(child, key, row, depth + 1, count + 1)
    return count


def to_xml(data: bytes) -> bytes:
    """Encode only the completed-response subset, in R4 element order."""
    try:
        doc = json.loads(_bounded(data).decode("utf-8"), object_pairs_hook=_unique,
                         parse_float=_Number, parse_int=_Number, parse_constant=_Number)
        _require(isinstance(doc, dict) and doc.pop("resourceType", None) == ROOT)
        root = xml.Element(NS + ROOT, nsmap={None: URI})
        _emit(root, ROOT, doc, 1, 1)
        return _bounded(xml.tostring(root, encoding="UTF-8", xml_declaration=True, pretty_print=True))
    except (ValueError, RecursionError, xml.LxmlError):
        raise ValueError("QR_WIRE_REFUSED") from None


def _parse(data):
    text = _bounded(data).decode("utf-8-sig")
    # Refuse DTDs, entity declarations, comments, CDATA and processing instructions
    # before the parser runs. No alternative encoding may hide a declaration.
    _require("\0" not in text and "<!" not in text and text.count("<") <= 2 * ELEMENTS + 1)
    decl = re.match(r"<\?xml[ \t\r\n][^?]*\?>", text)
    if decl:
        if "encoding" in decl[0]:
            _require(re.search(r"""encoding\s*=\s*['"]utf-8['"]""", decl[0], re.I))
        text = text[decl.end():]
    _require("<?" not in text)
    # Raw attribute whitespace would be normalized to a space by XML 1.0.
    # Newlines and tabs in clinical strings must use character references.
    for quoted in re.finditer(r"""(?:"[^"]*"|'[^']*')""", text):
        _require(not re.search(r"[\r\n\t]", quoted[0]))
    parser = xml.XMLParser(encoding="utf-8", no_network=True, load_dtd=False,
                           resolve_entities=False, huge_tree=False, recover=False)
    root = xml.fromstring(data, parser)
    _require(root.tag == NS + ROOT and root.getroottree().docinfo.xml_version == "1.0")
    _require(sum(1 for _ in root.iter()) <= ELEMENTS)
    return root


def _decode(element, name, depth):
    _require(depth <= DEPTH and not (element.text or "").strip(" \t\n\r"))
    if name not in FIELDS:
        _require(not len(element) and set(element.attrib) == {"value"})
        value = element.get("value")
        if name in ("value", "valueInteger"):
            value = _Number(value)
        elif name == "valueBoolean":
            _require(value in ("true", "false"))
            value = value == "true"
        _primitive(name, value)
        return value
    _require(not element.attrib)
    obj = {}
    for child in element:
        _require(child.tag.startswith(NS) and not (child.tail or "").strip(" \t\n\r"))
        key = child.tag[len(NS):]
        _require(key in FIELDS[name])
        if key in ARRAYS:
            obj.setdefault(key, []).append(_decode(child, key, depth + 1))
        else:
            _require(key not in obj)
            obj[key] = _decode(child, key, depth + 1)
    _require(list(obj) == _fields(name, obj))
    return obj


def _json(value):
    # Only _primitive-checked number tokens bypass the standard JSON encoder.
    if type(value) is _Number:
        return str(value)
    if isinstance(value, list):
        return "[" + ",".join(_json(v) for v in value) + "]"
    if isinstance(value, dict):
        return "{" + ",".join(json.dumps(k) + ":" + _json(v) for k, v in value.items()) + "}"
    return json.dumps(value, ensure_ascii=False)


def from_xml(data: bytes) -> bytes:
    """Decode R4 XML without resolving input references or exposing parser diagnostics."""
    try:
        doc = {"resourceType": ROOT, **_decode(_parse(data), ROOT, 1)}
        return _bounded((_json(doc) + "\n").encode("utf-8"))
    except (ValueError, RecursionError, xml.LxmlError):
        raise ValueError("QR_WIRE_REFUSED") from None
