"""Checked EHRbase SDK FLAT codec for the two reviewed synthetic OPTs.

Callers supply a verified SDK classpath and run the bridge's model, context
and answer checks around this adapter. No input selects a dependency or URL.
"""
from copy import deepcopy
from decimal import Decimal, DecimalException
from hashlib import sha256
import json
from pathlib import Path
import re
import subprocess
import tempfile

CODEC = Path(__file__).resolve().with_name("FlatCodec.java")
OPT_HASHES = {
    "75a299a0c86bab6f3b149ab81ad207b208b3cd7200d4a5e755b94b4adc16db1e",  # medicines
    "70823489ca71bf23d2f3edf38cd949a3cde9544f8e8c8834f239fb92150c1e3f",  # measurements
}
TYPES = {
    "COMPOSITION", "EVALUATION", "ITEM_TREE", "CLUSTER", "ELEMENT", "ARCHETYPED",
    "ARCHETYPE_ID", "TEMPLATE_ID", "CODE_PHRASE", "TERMINOLOGY_ID", "DV_TEXT",
    "DV_BOOLEAN", "DV_COUNT", "DV_QUANTITY", "DV_CODED_TEXT", "DV_DATE_TIME",
    "PARTY_IDENTIFIED", "PARTY_SELF", "EVENT_CONTEXT",
}
# No raw subtrees, ctx defaults, alternate spellings or unbounded repeat indices.
KEY = re.compile(r"[a-z][a-z0-9_]*(?:/[a-z][a-z0-9_]*(?::(?:0|[1-9][0-9]?))?){1,6}"
                 r"(?:\|(?:name|code|value|terminology|magnitude|precision|unit))?")


def require(ok):
    if not ok:
        raise ValueError("Unsupported or lossy FLAT conversion")


def dump(obj):
    """Stable UTF-8 JSON bytes, including the supplied decimal scale."""
    def encode(value):
        if isinstance(value, dict):
            return "{" + ",".join(encode(k) + ":" + encode(value[k]) for k in sorted(value)) + "}"
        if isinstance(value, list):
            return "[" + ",".join(map(encode, value)) + "]"
        if isinstance(value, Decimal):
            require(value.is_finite() and -16 <= value.as_tuple().exponent <= 16)
            return format(value, "f")
        require(type(value) in (str, bool, int, type(None)))
        return json.dumps(value, ensure_ascii=False, allow_nan=False)

    return encode(obj).encode("utf-8")


def unique(pairs):
    result = dict(pairs)
    require(len(result) == len(pairs))
    return result


def number(token):
    require(re.fullmatch(r"(0|[1-9][0-9]{0,11})(\.[0-9]{1,4})?", token))
    return Decimal(token) if "." in token else int(token)


def load(data, *, sdk_output=False):
    require(len(data) <= 262144)
    return json.loads(data.decode("utf-8"), object_pairs_hook=unique, parse_constant=number,
                      parse_int=number, parse_float=Decimal if sdk_output else number)


def scaled(number, precision):
    # SDK uses double. Restore trailing zeros from explicit precision only
    # when no rounding occurs. The final byte comparison also checks scale.
    require(type(number) in (int, Decimal) and type(precision) is int and 0 <= precision <= 4)
    result = Decimal(number).quantize(Decimal(1).scaleb(-precision))
    require(result == number and result > 0 and len(result.as_tuple().digits) <= 12)
    return result if precision else int(result)


def guard_flat(flat):
    require(isinstance(flat, dict) and 0 < len(flat) <= 512)
    indices = {}
    for key, value in flat.items():
        require(len(key) <= 512 and not key.startswith("ctx/") and KEY.fullmatch(key))
        for match in re.finditer(r":([0-9]+)", key):
            indices.setdefault(key[:match.start()], set()).add(int(match[1]))
        if key.endswith("|magnitude"):
            base = key.removesuffix("|magnitude")
            require(flat[base + "|unit"] == "cm")
            require(dump(value) == dump(scaled(value, flat[base + "|precision"])))
        elif key.endswith("|precision"):
            require(type(value) is int and 0 <= value <= 4)
            require(key.removesuffix("|precision") + "|magnitude" in flat)
        elif type(value) is str:
            require(0 < len(value) <= 4096 and value.strip())
        else:
            require(type(value) is bool or type(value) is int and 0 <= value < 2**31)
    for positions in indices.values():
        require(positions == set(range(len(positions))))


def guard_canonical(obj, depth=0):
    # Guard *before* CanonicalJson type resolution. No arbitrary type names
    # or Jackson wrapper arrays can reach the SDK.
    require(depth <= 16 and isinstance(obj, dict) and obj["_type"] in TYPES)
    for key, value in obj.items():
        if isinstance(value, list):
            require(key in ("items", "content") and 0 < len(value) <= 512)
            for child in value:
                guard_canonical(child, depth + 1)
        elif isinstance(value, dict):
            guard_canonical(value, depth + 1)
        elif key == "magnitude" and obj["_type"] == "DV_QUANTITY":
            require(obj["units"] == "cm" and dump(value) == dump(scaled(value, obj["precision"])))
        else:
            require(type(value) in (str, int, bool))


def sdk(jars, request):
    with tempfile.TemporaryDirectory() as folder:
        command = ["java", "-Xmx512m", "-Duser.language=en", "-Duser.country=US", "-Duser.timezone=UTC",
                   f"-Duser.home={folder}", f"-Djava.io.tmpdir={folder}",
                   "-Djavax.xml.accessExternalDTD=", "-Djavax.xml.accessExternalSchema=",
                   "-Djdk.xml.maxElementDepth=128", "-cp", jars, CODEC]
        result = subprocess.run(command, input=dump(request), cwd=folder, check=True,
                                stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, timeout=60)
        return load(result.stdout, sdk_output=True)


def restore_scales(node):
    if node["_type"] == "DV_QUANTITY":
        node["magnitude"] = scaled(node["magnitude"], node["precision"])
    elif node["_type"] == "ELEMENT":
        restore_scales(node["value"])
    elif node["_type"] in ("CLUSTER", "ITEM_TREE"):
        for item in node["items"]:
            restore_scales(item)


def preserve_utc(value, header):
    # The SDK spells an explicit zero offset as Z. Preserve the supplied
    # spelling only when all other timestamp characters match exactly.
    supplied = header["context"]["start_time"]["value"]
    if supplied.endswith("+00:00") and value == supplied[:-6] + "Z":
        return supplied
    return value


def normalize(restored, header):
    # Require the SDK skeleton's known defaults and the caller's explicit
    # target version. No answers can be supplied through the header.
    entry, = restored["content"]
    original, = header["content"]
    for node, source in ((restored, header), (entry, original)):
        details = node["archetype_details"]
        require(details["rm_version"] == "1.0.4" and source["archetype_details"]["rm_version"] == "1.1.0")
        details["rm_version"] = source["archetype_details"]["rm_version"]
        details["_type"] = "ARCHETYPED"
        details["archetype_id"]["_type"] = "ARCHETYPE_ID"
    restored["archetype_details"]["template_id"]["_type"] = "TEMPLATE_ID"
    # SDK canonical output adds a zero fraction to whole-second times.
    start = restored["context"]["start_time"]
    whole_seconds = re.sub(r"\.0(?=Z$|[+-]\d\d:\d\d$)", "", start["value"])
    start["value"] = preserve_utc(whole_seconds, header)
    restore_scales(entry["data"])
    expected = deepcopy(header)
    target = expected["content"][0]["data"]
    target["items"] = entry["data"]["items"]
    require(dump(expected) == dump(restored))


def convert(jars, opt, data, header):
    try:
        require(sha256(opt).hexdigest() in OPT_HASHES)
        source = load(data)
        request = {"opt": opt.decode("utf-8")}
        forward = header is None
        if forward:
            guard_canonical(source)
            header = deepcopy(source)
            header["content"][0]["data"].pop("items")
            request["canonical"] = data.decode("utf-8")
        else:
            guard_flat(source)
            require(header["content"][0]["data"].get("items", []) == [])
            request["flat"] = source
        result = sdk(jars, request)
        restored = load(result["composition"].encode("utf-8"), sdk_output=True)
        normalize(restored, header)
        for flat in (result["flat"], result["replay"]):
            for key in flat:
                if key.endswith("|magnitude"):
                    flat[key] = scaled(flat[key], flat[key.removesuffix("|magnitude") + "|precision"])
                elif key.endswith("/context/start_time"):
                    flat[key] = preserve_utc(flat[key], header)
            guard_flat(flat)
        require(dump(result["flat"]) == dump(result["replay"]))
        if forward:
            require(dump(restored) == dump(source))
            return result["flat"]
        require(dump(result["replay"]) == dump(source))
        return restored
    except (ValueError, LookupError, TypeError, AttributeError, RecursionError, DecimalException,
            OSError, subprocess.SubprocessError):
        raise ValueError("Unsupported or lossy FLAT conversion") from None


def to_flat(jars, opt, composition):
    """Return a FLAT object only after matching the full source COMPOSITION."""
    return convert(jars, opt, composition, None)


def from_flat(jars, opt, flat, header):
    """Return a COMPOSITION only after matching the FLAT object and the supplied blank header."""
    require(isinstance(header, dict))
    return convert(jars, opt, flat, header)
