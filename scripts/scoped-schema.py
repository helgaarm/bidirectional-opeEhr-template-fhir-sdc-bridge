"""Generate the closed scoped review manifest from the local 0.3.0 clinical contract."""
import argparse
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1] / "schemas"
VERSION = "1.0.0"
SHA256 = {"type": "string", "minLength": 64, "maxLength": 64, "pattern": "^[a-f0-9]{64}$"}


def record(required, /, **properties):
    return {"type": "object", "additionalProperties": False,
            "required": required.split(), "properties": properties}


def when(key, value, *needs):
    return {"if": {"properties": {key: {"const": value}}, "required": [key]},
            "then": {"required": list(needs)}}


def manifest():
    model = json.loads((ROOT / "clinical-model.schema.json").read_text(encoding="utf8"))
    props = model["properties"]
    if props["schemaVersion"]["const"] != "0.3.0":
        raise ValueError("Scoped review 1.0.0 requires the 0.3.0 clinical contract")
    defs = dict(model["$defs"])
    node = defs.pop("CareNode")["properties"]
    unit = defs["CareUnit"]["properties"]
    defs["ScopedUnitLimit"] = record("code", **{
        key: unit[key] for key in ("code", "precision", "precisionMode", "lower", "upper")
    })
    link_fields = ("id", "definition", "subject", "timing", "scopeId", "scope", "terms",
                   "absence", "label", "collection", "units", "countRange")
    defs["ScopedLink"] = record(
        "key id definition subject timing scopeId",
        key={**defs["AuthorText"], "maxLength": 1024},
        **{key: node[key] for key in link_fields},
        presentMin=defs["AuthorOccurrences"]["properties"]["min"],
        unitLimits={**node["units"], "items": {"$ref": "#/$defs/ScopedUnitLimit"}})

    def order(collection):
        return {**props[collection], "items": props["id"], "uniqueItems": True}

    root = record(
        "schemaVersion policy origin format layout modelId nativeSha256 context links",
        schemaVersion={"type": "string", "const": VERSION},
        policy={"type": "string", "const": f"scoped-review/{VERSION}"},
        origin={"type": "string", "enum": ["projection", "independent"]},
        format={"type": "string", "enum": ["sdc", "opt"]},
        layout={"type": "string", "enum": ["authored", "clinical-order", "clinical"]},
        modelId=props["id"], nativeSha256=SHA256, clinicalSha256=SHA256, definitionSha256=SHA256,
        context=props["context"], links={**props["clinical"], "items": {"$ref": "#/$defs/ScopedLink"}},
        version=props["version"], presentation=props["presentation"], bindings=props["bindings"],
        rules=props["rules"], itemOrder=order("presentation"), bindingOrder=order("bindings"),
        ruleOrder=order("rules"))
    root["allOf"] = [when("origin", "projection", "clinicalSha256", "definitionSha256"),
                     when("format", "opt", "version", "presentation", "bindings", "rules"),
                     when("format", "sdc", "itemOrder", "bindingOrder", "ruleOrder")]
    return {"$schema": model["$schema"], "$id": f"urn:openehr-fhir-bridge:scoped-manifest:{VERSION}",
            "title": "ScopedManifest",
            "description": "Validate review links and digests against the exact native definition.",
            **root, "$defs": defs}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="detect stale output without writing")
    args = parser.parse_args()
    path = ROOT / "scoped-manifest.schema.json"
    text = json.dumps(manifest(), ensure_ascii=False, indent=2) + "\n"
    if args.check:
        if not path.exists() or path.read_text(encoding="utf8") != text:
            raise SystemExit(f"Regenerate {path.name} with scripts/scoped-schema.py")
    else:
        path.write_text(text, encoding="utf8")
