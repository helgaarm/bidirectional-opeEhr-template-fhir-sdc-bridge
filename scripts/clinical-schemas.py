"""Build two closed 0.3.0 contracts without changing the published 0.2.0 transport types."""
import argparse
from copy import deepcopy
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1] / "schemas"
BASE = json.loads((ROOT / "authoring-model.schema.json").read_text(encoding="utf8"))
V = "0.3.0"
BOOL = {"type": "boolean"}
INTEGER = {"type": "integer", "minimum": -2147483648, "maximum": 2147483647}
NEEDS = ("respondent", "performer", "encounter", "protocol", "state", "provenance")


def ref(name):
    return {"$ref": "#/$defs/" + name}


def record(required, /, **properties):
    return {"type": "object", "additionalProperties": False,
            "required": required.split(), "properties": properties}


def options(*choices):
    return {"type": "string", "enum": list(choices)}


def array(item, size, minimum=0, unique=False):
    result = {"type": "array", "items": item, "minItems": minimum, "maxItems": size}
    if unique:
        result["uniqueItems"] = True
    return result


def when(key, value, *needs):
    return {"if": {"properties": {key: {"const": value}}, "required": [key]},
            "then": {"required": list(needs)}}


def make(name, title, description, root, definitions):
    return {"$schema": BASE["$schema"], "$id": f"urn:openehr-fhir-bridge:{name}:{V}",
            "title": title, "description": description, **root, "$defs": definitions}


IDENT = ref("AuthorId")
ROLE = options("patient", "relative", "respondent")
VERSION = {"type": "string", "const": V}
CODE_FIELDS = {key: BASE["$defs"]["AuthorTerm"]["properties"][key] for key in ("system", "version", "code")}
COMMON = {"AuthorId": BASE["$defs"]["AuthorId"], "AuthorText": BASE["$defs"]["AuthorText"],
          "CareCode": record("system version code", **CODE_FIELDS)}


def definition():
    defs = {**COMMON, **{k: v for k, v in BASE["$defs"].items() if k not in ("AuthorNode", "AuthorUnit")}}
    defs["CareTimeRule"] = record("kind precision zone", kind=options("point", "interval"),
                                  precision=options("day", "minute", "second", "millisecond"),
                                  zone=options("none", "offset"), startInclusive=BOOL, endInclusive=BOOL)
    defs["CareTimeRule"]["allOf"] = [when("kind", "interval", "startInclusive", "endInclusive")]
    defs["CareScope"] = record("requires effective", requires=array(options(*NEEDS), len(NEEDS), unique=True),
                               effective=ref("CareTimeRule"), recorded=ref("CareTimeRule"),
                               withinParent={"type": "boolean", "const": True})
    defs["CareAbsence"] = record("allowEmpty", allowEmpty=BOOL, reasons=array(ref("CareCode"), 16, 1, True))
    defs["CareCollection"] = record("required count", required=BOOL, count=ref("AuthorOccurrences"))
    defs["CareCount"] = record("min max", min=INTEGER, max=INTEGER)
    defs["CareUnit"] = record("symbol system version code", **CODE_FIELDS,
                              **BASE["$defs"]["AuthorUnit"]["properties"],
                              precisionMode=options("exact", "maximum"))
    node = defs["CareNode"] = deepcopy(BASE["$defs"]["AuthorNode"])
    node["required"].append("scopeId")
    node["properties"].update(subject=ROLE, timing=options("current", "historical", "event"),
                              scopeId=IDENT, scope=ref("CareScope"), collection=ref("CareCollection"),
                              absence=ref("CareAbsence"), units=array(ref("CareUnit"), 8, 1),
                              countRange=ref("CareCount"))
    node["allOf"] += [when("kind", "field", "absence"), when("kind", "group", "collection"),
                      when("valueType", "count", "countRange")]
    contexts = ("subject", "event-time", "occurrence-identity", "recorded-time", "missingness", *NEEDS)
    props = dict(BASE["properties"], schemaVersion=VERSION, clinical=array(ref("CareNode"), 64, 1),
                 context=array(options(*contexts), len(contexts), 3, True))
    return make("clinical-model", "ClinicalModel",
                "Scoped clinical authoring. Validate scope, context inventory, constraints and bindings in the graph.",
                record(" ".join(BASE["required"]), **props), defs)


def sample():
    stamp = {"type": "string", "minLength": 1, "maxLength": 40}
    defs = {**COMMON, "CareTime": record("", at=stamp, start=stamp, end=stamp)}
    defs["CareContext"] = record("eventId subjectId subjectRole effective", eventId=IDENT,
                                 subjectId=IDENT, subjectRole=ROLE, effective=ref("CareTime"),
                                 recorded=ref("CareTime"), **dict.fromkeys(NEEDS, IDENT))
    defs["CareQuantity"] = record("system version code magnitude", **CODE_FIELDS,
                                  magnitude=BASE["$defs"]["AuthorLimit"]["properties"]["value"])
    defs["CareOccurrence"] = record("id clinicalId", id=IDENT, clinicalId=IDENT, parentId=IDENT,
                                    context=ref("CareContext"), collectionPresent=BOOL, booleanValue=BOOL,
                                    countValue=INTEGER,
                                    textValue=ref("AuthorText"), quantity=ref("CareQuantity"),
                                    absentReason=ref("CareCode"), empty={"type": "boolean", "const": True})
    root = record("schemaVersion modelId modelVersion clinicalSha256 occurrences", schemaVersion=VERSION,
                  modelId=IDENT, modelVersion=BASE["properties"]["version"],
                  clinicalSha256={"type": "string", "minLength": 64, "maxLength": 64, "pattern": "^[a-f0-9]{64}$"},
                  occurrences=array(ref("CareOccurrence"), 1024))
    return make("clinical-sample", "ClinicalSample",
                "Synthetic occurrences for checking one exact clinical definition. Requires model-aware validation.",
                root, defs)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    for_check = parser.parse_args().check
    for schema in (definition(), sample()):
        path = ROOT / (schema["$id"].split(":")[-2] + ".schema.json")
        text = json.dumps(schema, ensure_ascii=False, indent=2) + "\n"
        if for_check:
            if not path.exists() or path.read_text(encoding="utf8") != text:
                raise SystemExit(f"Regenerate {path.name} with scripts/clinical-schemas.py")
        else:
            path.write_text(text, encoding="utf8")
