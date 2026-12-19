"""Generate the absence review manifest, sample context and execution inputs from local contracts."""
import argparse
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1] / "schemas"
VERSION = "1.0.0"


def load(name, version):
    schema = json.loads((ROOT / f"{name}.schema.json").read_text(encoding="utf8"))
    if schema["$id"] != f"urn:openehr-fhir-bridge:{name}:{version}":
        raise ValueError(f"Expected {name} {version}")
    return schema


def ref(name):
    return {"$ref": "#/$defs/" + name}


def record(required, /, **properties):
    return {"type": "object", "additionalProperties": False,
            "required": required.split(), "properties": properties}


def make(name, title, description, policy, defs, **fields):
    properties = {"schemaVersion": {"type": "string", "const": VERSION},
                  "policy": {"type": "string", "const": f"{policy}/{VERSION}"}, **fields}
    return {"$schema": "https://json-schema.org/draft/2020-12/schema",
            "$id": f"urn:openehr-fhir-bridge:{name}:{VERSION}", "title": title,
            "description": description, **record(" ".join(properties), **properties), "$defs": defs}


def manifest(scoped):
    # Share the local definitions so the nested contract needs no new resolution scope.
    defs = dict(scoped["$defs"])
    defs["ScopedManifest"] = {k: v for k, v in scoped.items() if k not in ("$schema", "$id", "$defs")}
    props = scoped["properties"]
    ident = props["modelId"]
    reason_count = defs["CareAbsence"]["properties"]["reasons"]["maxItems"]
    marker = defs["AbsenceMarker"] = record(
        "id key state", id=ident, key=defs["ScopedLink"]["properties"]["key"],
        state={"type": "string", "enum": ["collection-absent", "collection-empty", "empty", "reason"]},
        reasonIndex={"type": "integer", "minimum": 0, "maximum": reason_count - 1})
    reason = {"properties": {"state": {"const": "reason"}}, "required": ["state"]}
    indexed = {"required": ["reasonIndex"]}
    marker["allOf"] = [{"if": reason, "then": indexed}, {"if": indexed, "then": reason}]
    defs["AbsenceBranch"] = record(
        "groupId fieldId collection occurs absence markers", groupId=ident, fieldId=ident,
        collection=ref("CareCollection"), occurs=ref("AuthorOccurrences"), absence=ref("CareAbsence"),
        markers={"type": "array", "items": ref("AbsenceMarker"), "minItems": 1, "maxItems": 64})
    return make("absence-manifest", "AbsenceManifest",
                "Review the markers and their indices against one exact scoped definition.",
                "absence-review", defs, modelId=ident, clinicalSha256=props["clinicalSha256"],
                definitionSha256=props["definitionSha256"], context=props["context"],
                structure=ref("ScopedManifest"), branch=ref("AbsenceBranch"))


def context(scoped):
    sample = load("clinical-sample", "0.3.0")
    defs = {name: sample["$defs"][name] for name in ("AuthorId", "CareTime", "CareContext")}
    occurrence = sample["$defs"]["CareOccurrence"]["properties"]
    defs["AbsenceRow"] = record("id", id=occurrence["id"], context=occurrence["context"])
    digest = scoped["properties"]["nativeSha256"]
    return make("absence-context", "AbsenceContext",
                "Occurrence identities and optional clinical contexts for one exact native sample.",
                "absence-sample", defs, format=scoped["properties"]["format"],
                manifestSha256=digest, nativeSha256=digest, sampleSha256=digest,
                rows={**sample["properties"]["occurrences"], "items": ref("AbsenceRow")})


def execution(scoped):
    sample = load("clinical-sample", "0.3.0")
    instance = load("instance-context", "0.1.0")
    props = instance["properties"]
    digest = scoped["properties"]["nativeSha256"]
    # Share only the openEHR inputs. No FHIR subject, authored time or completion status.
    fixed = {key: {"type": "string", "const": props[key]["const"]}
             for key in ("language", "territory", "categoryCode", "category", "settingCode",
                         "setting", "rmVersion", "subjectRole", "encoding")}
    return make("absence-execution", "AbsenceExecution",
                "Synthetic openEHR Composition inputs bound to one clinical definition and sample.",
                "absence-execution", {"AuthorId": sample["$defs"]["AuthorId"]},
                definitionSha256=digest, sampleSha256=digest, indexSubjectId=ref("AuthorId"),
                composerName=props["composerName"], startTime=instance["$defs"]["Timestamp"], **fixed)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="detect stale outputs without writing")
    args = parser.parse_args()
    source = load("scoped-manifest", VERSION)
    for schema in (manifest(source), context(source), execution(source)):
        path = ROOT / (schema["$id"].split(":")[-2] + ".schema.json")
        text = json.dumps(schema, ensure_ascii=False, indent=2) + "\n"
        if args.check:
            if not path.exists() or path.read_text(encoding="utf8") != text:
                raise SystemExit(f"Regenerate {path.name} with scripts/absence-schemas.py")
        else:
            path.write_text(text, encoding="utf8")
