"""Check repeated synthetic measurements and their definition mappings with locked offline tools."""
import argparse
from copy import deepcopy
from datetime import datetime, timedelta
import json
import os
from pathlib import Path
import subprocess
import sys
import tarfile
from tempfile import TemporaryDirectory
from zipfile import BadZipFile

from lxml import etree

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import validate_narrative as offline
import validate_scoped as native
import validate_scoped_terms as terms
from test_constraints import clinical_hash, quantity_error, validator
from verify import ROOT, compact, digest, launcher, record, require
from verify_scoped import canonical, checked, companion, coverage

DATE = "2026-12-19"
EVIDENCE = HERE / "repeated-details.json"
# Separately pinned projection companions include the native byte digests.
PINS = {"sdc": "36d05674d80c1b95f8b699e400c81b77fd466fb2ff55f78cc0764b4e9e5a9126",
        "opt": "8357e4261a15f6822fb677867ac952808b4d196a6a2a7cfb22d6db042a5f9d6b"}
VIA_SDC = "99f0412c1bfda8b32462ea0713274270462cc78616e6616616b9eac690b30b5a"
UCUM = {"system": "http://unitsofmeasure.org", "version": "2.2"}
WITHHELD = {"system": "urn:example:synthetic-absence", "version": "1", "code": "withheld"}
SAMPLE_SCHEMA = validator("clinical-sample")


def definition(optional=False, booleans=False):
    """Hand-written constraints, independent of both projections. Bounds are synthetic."""
    shared = {"subject": "patient", "timing": "event", "scopeId": "check"}
    group = {**shared, "id": "check", "kind": "group", "label": "Specimen check",
             "definition": "One independently timed synthetic specimen check.", "occurs": {"min": 2, "max": 4},
             "scope": {"requires": ["performer", "provenance"],
                       "effective": {"kind": "point", "precision": "minute", "zone": "offset"},
                       "recorded": {"kind": "point", "precision": "second", "zone": "offset"}},
             "collection": {"required": not optional, "count": {"min": 2, "max": 2}}}
    child = {**shared, "kind": "field", "parentId": "check", "occurs": {"min": 1, "max": 1}}
    first = {**child, "id": "mass", "label": "Specimen mass", "definition": "Mass at this check.",
             "valueType": "quantity", "absence": {"allowEmpty": False}, "units": [
                 {**UCUM, "code": "g", "symbol": "g", "precision": 0, "precisionMode": "maximum",
                  "lower": {"value": "0", "inclusive": True}, "upper": {"value": "5000", "inclusive": True}},
                 {**UCUM, "code": "kg", "symbol": "kg", "precision": 3, "precisionMode": "exact",
                  "lower": {"value": "0.000", "inclusive": False}, "upper": {"value": "5.000", "inclusive": True}}]}
    if booleans:
        require(optional)
        first = {**child, "id": "labelled", "label": "Container labelled", "valueType": "boolean",
                 "definition": "Was the container labelled?", "absence": {"allowEmpty": False}}
    second = {**child, "id": "sealed", "label": "Container sealed", "definition": "Was the container sealed?",
              "valueType": "boolean", "absence": {"allowEmpty": True, "reasons": [WITHHELD]}}
    name = "optional-booleans" if booleans else "optional-mass" if optional else "repeated-details"
    model = {"schemaVersion": "0.3.0", "id": name, "version": "1.0.0", "status": "draft", "language": "en",
             "title": "Synthetic specimen checks", "clinical": [group, first, second],
             "context": ["subject", "event-time", "recorded-time", "occurrence-identity", "missingness",
                         "performer", "provenance"], "presentation": [], "bindings": [], "rules": []}
    if not optional:
        model["presentation"] = [
            {"id": "visit", "kind": "group", "label": "Check a specimen"},
            {"id": "weight", "kind": "question", "parentId": "visit", "label": "What was the mass?"},
            {"id": "seal", "kind": "question", "parentId": "visit", "label": "Was the container sealed?"}]
        model["bindings"] = [{"clinicalId": key, "presentationId": link} for key, link in
                             (("check", "visit"), ("mass", "weight"), ("sealed", "seal"))]
    return model


def sample(model):
    rows = []
    for key, time, magnitude, unit, state in (
            ("a", "02:30+02:00", "1.200", "kg", {"booleanValue": False}),
            ("b", "02:30+01:00", "0", "g", {"empty": True}),
            ("c", "02:45+01:00", "5.000", "kg", {"absentReason": dict(WITHHELD)}),
            ("d", "02:50+01:00", None, None, None)):
        if state is None and model["clinical"][0]["collection"]["required"]:
            break
        parent = "check-" + key
        rows.append({"id": parent, "clinicalId": "check", "collectionPresent": state is not None,
                     "context": {"subjectId": "synthetic-index", "subjectRole": "patient", "eventId": "event-" + key,
                                 "effective": {"at": "2024-10-27T" + time},
                                 "recorded": {"at": "2024-10-27T03:00:15+01:00"},
                                 "performer": "observer", "provenance": "source-" + key}})
        if state is not None:
            if model["id"] == "optional-booleans":
                rows.append({"id": "label-" + key, "parentId": parent, "clinicalId": "labelled", "booleanValue": True})
            else:
                rows.append({"id": "mass-" + key, "parentId": parent, "clinicalId": "mass",
                             "quantity": {**UCUM, "code": unit, "magnitude": magnitude}})
            rows.append({"id": "seal-" + key, "parentId": parent, "clinicalId": "sealed", **state})
    return {"schemaVersion": "0.3.0", "modelId": model["id"], "modelVersion": model["version"],
            "clinicalSha256": clinical_hash(model), "occurrences": rows}


def save(folder, name, raw):
    path = folder / name
    path.write_bytes(raw)
    return path


def check_template(folder, model, xml):
    paths = native.verify_xml(model, xml)
    cache = Path(os.environ.get("COMPARISON_CACHE", ROOT.parent / "bridge-comparison-cache"))
    schema, jars = native.OPT["prepare"](cache.resolve(), False)
    inspect = native.OPT["compile_probe"](str(folder), jars)
    result = native.DRAFT["validate_opt"](schema, inspect, xml)
    native.verify_sdk(model, paths, inspect(xml)["webTemplate"])
    root = native.OPT["parse"](xml)
    limit = root.find("definition" + "/attributes/children" * 3 + "/occurrences/upper", native.DRAFT["NS"])
    require(limit.text == "4")
    limit.text = "5"
    altered = etree.tostring(root, encoding="UTF-8")
    require(schema.validate(root) and inspect(altered)["status"] == "valid")
    reason = native.rejection(lambda: native.verify_xml(model, altered), "occurrences")
    return {**native.OPT["tool_versions"](), **result, "verifiedPaths": paths,
            "maxFive": {"xsd": "valid", "xmlbeansValidation": "valid", "readbackRefusal": reason}}


def check_form(folder, model, form):
    paths = native.verify_form(model, native.decode(form))
    tools = offline.prepare(folder)
    (folder / "only-en.json").rename(folder / "terms/english.json")
    ucum = terms.units(folder, model, form)
    changed = native.decode(form)
    changed["item"][0]["extension"][1]["valueInteger"] = 5
    reason = native.rejection(lambda: native.verify_form(model, changed), "form-extension")
    duplicate = native.decode(form)
    duplicate["item"][0]["item"][1]["linkId"] = "weight"
    drafts = {"form": form, "max-five": compact(changed), "duplicate-link": compact(duplicate)}
    for name, raw in drafts.items():
        save(folder, name + ".json", raw)
    result = {k: tools[k] for k in ("validator", "lockSha256", "packagesAndBaselineSha256", "fhir",
                                     "profile", "http", "terminologyServer", "allowExampleUrls")}
    for key, profile in (("baseR4", False), ("sdcQuestionnaire", True)):
        information = [i for i in native.expected(native.MASS, profile) if i[0] == "information"]
        expected = {name: information + list(native.expected(name, profile)) for name in drafts}
        result[key] = offline.collect(native.hl7_outcomes(folder, list(drafts), profile), expected)
    return {**result, "englishFragmentSha256": tools["singleCodeFragmentSha256"]["en"], "ucum": ucum,
            "verifiedPaths": paths, "maxFiveReadbackRefusal": reason}


def check_sample(run, folder, path, data, expected=()):
    valid_shape = SAMPLE_SCHEMA.is_valid(data)
    require(valid_shape == (not any(code == "SCHEMA" for code, _ in expected)))
    rows = save(folder, "sample.json", compact(data))
    result = json.loads(run("check-clinical", path, rows, status=2 if expected else 0))
    actual = [(d["code"], d["path"]) for d in result["diagnostics"]]
    require(result["valid"] is (not expected) and result["stage"] == "sample" and result["clinicalApproval"] is False)
    require(result["diagnosticCount"] == len(actual) and actual == list(expected))
    return actual


def check_source(run, folder, model):
    data = sample(model)
    require(validator("clinical-model").is_valid(model))
    source = save(folder, model["id"] + ".json", compact(model))
    inspected = json.loads(run("inspect-clinical", source))
    required = model["clinical"][0]["collection"]["required"]
    require(inspected["valid"] is True and inspected["clinicalSha256"] == data["clinicalSha256"]
            and inspected["minimumStructuralRows"] == ("6" if required else "2"))
    check_sample(run, folder, source, data)
    rows = data["occurrences"]
    first, second = [datetime.fromisoformat(rows[i]["context"]["effective"]["at"]) for i in (0, 3)]
    require(first.time() == second.time() and second - first == timedelta(hours=1))
    require(rows[2]["booleanValue"] is False and rows[5]["empty"] is True and rows[8]["absentReason"] == WITHHELD)
    require(len(rows) == (9 if required else 10) and (required or rows[9]["collectionPresent"] is False))
    return source, data, {"sourceSha256": digest(source.read_bytes()), "clinicalSha256": data["clinicalSha256"],
                          "sampleSha256": digest(canonical(data)), "sampleRows": len(rows),
                          "minimumStructuralRows": inspected["minimumStructuralRows"], "validSample": True}


def sample_controls(run, folder, model, source, data):
    controls = {}

    def probe(name, edit, *errors):
        changed = deepcopy(data)
        edit(changed["occurrences"])
        actual = check_sample(run, folder, source, changed, errors)
        controls[name] = actual or "valid"

    def one_group(rows):
        del rows[3:]

    def two_masses(rows):
        rows[5].pop("empty")
        rows[5].update(clinicalId="mass", quantity=rows[4]["quantity"])

    def overflow(rows):
        for key in ("d", "e"):
            for row in deepcopy(rows[:3]):
                row["id"] = row["id"][:-1] + key
                if "context" in row:
                    row["context"]["eventId"] = "event-" + key
                else:
                    row["parentId"] = "check-" + key
                rows.append(row)

    probe("too-few", one_group, ("OCCURRENCE_COUNT", "/occurrences"))
    probe("too-many", overflow, ("OCCURRENCE_COUNT", "/occurrences"))
    probe("wrong-parent", lambda r: r[5].update(parentId="mass-b"),
          ("WRONG_OCCURRENCE_PARENT", "/occurrences/5/parentId"))
    probe("shift-to-earlier-parent", lambda r: r[5].update(parentId="check-a"),
          ("COLLECTION_COUNT", "/occurrences/0"), ("OCCURRENCE_COUNT", "/occurrences/0"),
          ("COLLECTION_COUNT", "/occurrences/3"), ("OCCURRENCE_COUNT", "/occurrences/3"))
    probe("two-masses-no-seal", two_masses, ("OCCURRENCE_COUNT", "/occurrences/3"))
    probe("duplicate-id", lambda r: r[5].update(id="seal-a"), ("DUPLICATE_OCCURRENCE", "/occurrences/5/id"))
    probe("duplicate-event", lambda r: r[3]["context"].update(eventId="event-a"),
          ("REUSED_EVENT", "/occurrences/3/context/eventId"))
    probe("different-patient", lambda r: r[3]["context"].update(subjectId="other"),
          ("SUBJECT_MISMATCH", "/occurrences/3/context/subjectId"))
    probe("overridden-context", lambda r: r[4].update(context=r[0]["context"]),
          ("EXPECTED_SCOPE_CONTEXT", "/occurrences/4/context"))
    probe("no-recording-time", lambda r: r[3]["context"].pop("recorded"),
          ("MISSING_CONTEXT", "/occurrences/3/context/recorded"))
    probe("substitute-recording-time", lambda r: r[3]["context"].update(effective=r[3]["context"]["recorded"]),
          ("INVALID_EVENT_TIME", "/occurrences/3/context/effective/at"))
    probe("without-offset", lambda r: r[3]["context"]["effective"].update(at="2024-10-27T02:30"),
          ("INVALID_EVENT_TIME", "/occurrences/3/context/effective/at"))
    probe("no-state", lambda r: r[5].pop("empty"), ("ONE_FIELD_STATE_REQUIRED", "/occurrences/5"))
    probe("false-and-withheld", lambda r: r[8].update(booleanValue=False),
          ("ONE_FIELD_STATE_REQUIRED", "/occurrences/8"))
    probe("wrong-reason-version", lambda r: r[8]["absentReason"].update(version="2"),
          ("UNKNOWN_ABSENCE_REASON", "/occurrences/8/absentReason"))

    # A balanced swap of answers is a different valid sample. The definition lock cannot detect it.
    swapped = deepcopy(data)
    rows = swapped["occurrences"]
    rows[2]["absentReason"], rows[8]["booleanValue"] = rows[8].pop("absentReason"), rows[2].pop("booleanValue")
    require(canonical(swapped) != canonical(data))
    check_sample(run, folder, source, swapped)
    controls["swapped-states"] = {"valid": True, "sampleSha256": digest(canonical(swapped))}

    units = model["clinical"][1]["units"]
    for row in data["occurrences"]:
        if "quantity" in row:
            require(quantity_error(units, row["quantity"]) is None)
    for name, index, change in (
            ("kg-just-above-zero", 1, {"magnitude": "0.001"}), ("kg-excluded-zero", 1, {"magnitude": "0.000"}),
            ("kg-short-scale", 1, {"magnitude": "1.2"}), ("kg-extra-zero", 1, {"magnitude": "1.2000"}),
            ("kg-above-limit", 7, {"magnitude": "5.001"}), ("g-decimal-zero", 4, {"magnitude": "0.0"}),
            ("g-upper-limit", 4, {"magnitude": "5000"}), ("g-above-limit", 4, {"magnitude": "5001"}),
            ("different-system", 1, {"system": "urn:example:other"}), ("different-version", 1, {"version": "2.1"}),
            ("wrong-case", 1, {"code": "Kg"}), ("unlisted-mass", 1, {"code": "mg"})):
        error = quantity_error(units, data["occurrences"][index]["quantity"] | change)
        where = f"/occurrences/{index}/quantity" + ("" if error == "QUANTITY_UNIT" else "/magnitude")
        probe(name, lambda r: r[index]["quantity"].update(change), *([(error, where)] if error else []))
    for value, kind, name in (("1,200", "pattern", "comma"), ("1.2E0", "pattern", "exponent"), (1, "type", "number")):
        path = (f"schema:clinical-sample:{kind}:/properties/occurrences/items/$ref/"
                f"properties/quantity/$ref/properties/magnitude/{kind}")
        probe(name, lambda r: r[1]["quantity"].update(magnitude=value), ("SCHEMA", path))
    return controls


def blocked(run, *args, code):
    result = checked(run(*args, status=3), code)
    return result["report"]["issues"][-1]["code"]


def optional_cases(run, folder):
    results = {}
    for booleans in (False, True):
        model = definition(optional=True, booleans=booleans)
        source, data, row = check_source(run, folder, model)
        invalid = deepcopy(data)
        invalid["occurrences"][3]["collectionPresent"] = False
        row["childrenWhileAbsent"] = check_sample(run, folder, source, invalid, [
            ("ABSENT_COLLECTION", "/occurrences/3/collectionPresent")])
        for fmt in ("sdc", "opt"):
            layout = ["clinical-order"] if fmt == "sdc" else []
            args = ("project", fmt, "extended", DATE, source, *layout)
            row[fmt] = {
                "scoped": blocked(run, "scoped", *args, code="FHIR_EMPTY_GROUP" if fmt == "sdc" else "OPT_COLLECTION"),
                "absence": blocked(run, "absence", *args,
                                   code="SINGLE_INHERITED_CHILD" if booleans else "SINGLE_BOOLEAN_ONLY")}
        results[model["id"]] = row
    return results


def native_bytes(fmt, result):
    return compact(result["native"]) if fmt == "sdc" else result["native"].encode()


def project(run, folder, model, source, data, fmt):
    strict = blocked(run, "scoped", "project", fmt, "strict", DATE, source, code="STRICT_REQUIRES_NATIVE")
    draft = checked(run("scoped", "project", fmt, "extended", DATE, source))
    raw = native_bytes(fmt, draft)
    mapping = draft["manifest"]
    content = compact(mapping)
    report = draft["report"]
    require(report["declaredPropertiesEqual"] is True and digest(raw) == report["nativeSha256"]
            and digest(content) == report["manifestSha256"] == PINS[fmt])
    require(validator("scoped-manifest").is_valid(mapping)
            and canonical(mapping) == canonical(companion(fmt, raw, model, "projection")))
    target = save(folder, fmt + ".draft", raw)
    manifest = save(folder, fmt + ".mapping", content)
    inspected = checked(run("scoped", "inspect", fmt, DATE, target))
    require(set(inspected) == {"schemaVersion", "report", "facts"} and inspected["report"]["mappingRequired"] is True)
    group, mass, seal = inspected["facts"]["nodes"]
    require(group["occurs"] == {"min": 2, "max": 4} and mass["parentKey"] == seal["parentKey"] == group["key"]
            and mass["valueType"] == "quantity" and seal["valueType"] == "boolean"
            and all(not {"scope", "units", "unitLimits", "absence"}.intersection(node) for node in (group, mass, seal)))
    if fmt == "sdc":
        require("collection" not in group and seal["occurs"]["min"] == 0
                and [u["code"] for u in mass["unitCodes"]] == ["g", "kg"])
    else:
        require(group["collection"] == model["clinical"][0]["collection"] and "unitCodes" not in mass
                and mass["valueRequired"] is True and seal["valueRequired"] is False and seal["occurs"]["min"] == 1)
    args = ("scoped", "import", fmt, "extended", DATE, target)
    missing = blocked(run, *args, code="MAPPING_REQUIRED")
    restored = checked(run(*args, manifest, PINS[fmt]))
    require(canonical(restored["model"]) == canonical(model) and restored["report"]["definitionHashMatched"] is True)
    counts = coverage(report, model)
    require(counts == coverage(restored["report"], model))
    returned = save(folder, fmt + "-return.json", compact(restored["model"]))
    check_sample(run, folder, returned, data)
    short = deepcopy(data)
    short["occurrences"][1]["quantity"]["magnitude"] = "1.2"
    precision = check_sample(run, folder, returned, short,
                             [("QUANTITY_PRECISION", "/occurrences/1/quantity/magnitude")])

    # Loosen exactly one unit. Even with an updated envelope pin the declaration conflicts with the definition.
    changed = deepcopy(mapping)
    changed["links"][1]["unitLimits" if fmt == "sdc" else "units"][1]["precisionMode"] = "maximum"
    require(validator("scoped-manifest").is_valid(changed))
    tampered = save(folder, "altered.json", compact(changed))
    stale = blocked(run, *args, tampered, PINS[fmt], code="MANIFEST_LOCK")
    conflict = blocked(run, *args, tampered, digest(compact(changed)),
                       code="MANIFEST_CONFLICT" if fmt == "sdc" else "CLINICAL_LOCK")
    evidence = {"nativeSha256": digest(raw), "manifestSha256": digest(content), "properties": counts,
                "nativeNodes": inspected["facts"]["nodes"], "sameDefinition": True, "sampleValidOnReturn": True,
                "shortScaleOnReturn": precision, "strict": strict, "missingCompanion": missing,
                "changedPrecision": {"originalPin": stale, "updatedPin": conflict}}
    return evidence, (target, manifest, PINS[fmt])


def replay(run, folder):
    model = definition()
    source, data, neutral = check_source(run, folder, model)
    drafts, pairs = {}, {}
    for fmt in ("sdc", "opt"):
        drafts[fmt], pairs[fmt] = project(run, folder, model, source, data, fmt)
    for fmt, other in (("sdc", "opt"), ("opt", "sdc")):
        raw = run("scoped", "transfer", fmt, "extended", DATE, *pairs[fmt])
        result = checked(raw)
        require(canonical(result["model"]) == canonical(model))
        target, manifest, direct_pin = pairs[other]
        mapped = compact(result["manifest"])
        require(native_bytes(other, result) == target.read_bytes()
                and canonical(result["manifest"]) == canonical(json.loads(manifest.read_bytes())))
        # On return from SDC the question label precedes parentId in the OPT companion.
        pin = VIA_SDC if fmt == "sdc" else direct_pin
        require(result["report"]["targetNativeSha256"] == drafts[other]["nativeSha256"]
                and result["report"]["targetManifestSha256"] == digest(mapped) == pin)
        args = ("scoped", "import", other, "extended", DATE, target, save(folder, "via.json", mapped))
        receipt = {"sha256": digest(raw), "targetManifestSha256": pin, "sameCompanionTree": True}
        if pin != direct_pin:
            receipt["directPin"] = blocked(run, *args, direct_pin, code="MANIFEST_LOCK")
        require(canonical(checked(run(*args, pin))["model"]) == canonical(model))
        drafts[fmt]["transfer"] = receipt
    return {"date": DATE, "scope": "synthetic-definition-review", "schemaVersion": "0.3.0",
            "clinicalApproval": False, "semanticEquivalence": "not-assessed", "behaviouralEquivalence": "not-assessed",
            "standaloneEquivalent": False, "recordTransfer": False, "requiredDetails": neutral,
            "projections": drafts, "optionalDetails": optional_cases(run, folder),
            "controls": sample_controls(run, folder, model, source, data)}


def main():
    cli = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    mode = cli.add_mutually_exclusive_group(required=True)
    mode.add_argument("--report", action="store_true", help="Print proposed evidence without changing the pin")
    mode.add_argument("--check", action="store_true", help="Compare the results with the reviewed evidence")
    args = cli.parse_args()
    os.umask(0o077)
    with TemporaryDirectory() as tmp:
        folder = Path(tmp)
        require(os.pathsep not in tmp)
        result = replay(launcher(), folder)
        model = definition()
        result["openEHR"] = check_template(folder, model, (folder / "opt.draft").read_bytes())
        result["hl7"] = check_form(folder, model, (folder / "sdc.draft").read_bytes())
        record(EVIDENCE, result, args.report)
    if args.check:
        print("Repeated details, precision controls, definition transfers and both offline validators matched.")


if __name__ == "__main__":
    try:
        main()
    except (OSError, EOFError, TypeError, ValueError, AttributeError, LookupError, etree.LxmlError, BadZipFile,
            tarfile.TarError, subprocess.SubprocessError):
        sys.exit("Repeated details review failed. Check the evidence, prebuilt CLI and offline validator caches.")
