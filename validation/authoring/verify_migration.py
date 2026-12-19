"""Compare two pinned independent imports and review-only controls offline. No migration writer."""
import argparse
from collections import Counter
import csv
import os
from pathlib import Path
import runpy
import subprocess
import sys
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from test_constraints import validator
from verify import DATE, ROOT, compact, digest, launcher, record, require
from verify_scoped import EXAMPLES, SUFFIX, canonical, checked, companion, coverage

FORMATS = runpy.run_path(str(ROOT / "scripts/formats.py"))
decode = FORMATS["decode"]
NORWAY = ROOT / "validation/norway"
ONE = {"min": 1, "max": 1}


def read(path):
    return decode(FORMATS["read_file"](path))


def old_opt(raw, folder):
    """Use the original XML v1 reader with its locked XSD. Keep SDK classes isolated."""
    cache = Path(os.environ.get("COMPARISON_CACHE", ROOT.parent / "bridge-comparison-cache"))
    schema, jars = FORMATS["OPT"]["prepare"](cache.resolve(), False)
    root = FORMATS["OPT"]["parse"](raw)
    require(root is not None and schema.validate(root))
    run = FORMATS["run"]
    run([*FORMATS["JAVAC"], "-d", folder, "-cp", jars, ROOT / "formats/java/OptReader.java"], folder)
    return decode(run([*FORMATS["JAVA"], "-cp", str(folder) + os.pathsep + jars, "OptReader"], folder, raw))


def compare_form(raw, prior, model):
    """Resolve each old form ID to the exact native item, including the excluded question."""
    old = prior["model"]
    form = decode(raw)
    group, = form["item"]
    items = old["form"]["items"]
    require(not old["clinical"]["nodes"] and form["version"] == old["sources"][0]["artifactVersion"]
            == model["version"] == "1.2.0")
    require(prior["excluded"] == [items[2]["id"]])
    require([(i["code"], i["required"], i["pointer"]) for i in prior["issues"]] == [
        ("Q_METADATA_ONLY", False, ""), ("Q_CONDITIONAL", True, "/item/0/item/1/enableWhen")])
    pointers = ["", "/item/0", "/item/0/item/0", "/item/0/item/1"]
    native = [form, group, *group["item"]]
    for source, pointer, construct in zip(native, pointers, old["constructs"], strict=True):
        fields = {k: v for k, v in source.items() if k != "item"}
        require(construct["sourceRefs"] == [{"sourceId": "q", "pointer": pointer, "syntax": "json-pointer"}]
                and digest(construct["payload"].encode()) == construct["sha256"]
                and canonical(decode(construct["payload"].encode())) == canonical(fields))
    excluded = old["constructs"][-1]
    require(excluded["modifier"] is excluded["required"] is True and excluded["preservation"] == "unsupported")
    ids = []
    for index, (item, source, view, link, node) in enumerate(zip(
            items, native[1:], model["presentation"], model["bindings"], model["clinical"], strict=True)):
        construct = old["constructs"][index + 1]
        require(item["sourceRefs"] == construct["sourceRefs"] and item["constructIds"] == [construct["id"]])
        require(item["linkId"] == source["linkId"] == view["id"] == link["presentationId"]
                and link["clinicalId"] == node["id"])
        require(item["order"] == (0, 0, 1)[index] and item["kind"] == view["kind"]
                and item["labels"] == [{"language": "en", "text": view["label"]}] and view["label"] == source["text"])
        require(item.get("parentId") == (items[0]["id"] if index else None)
                and view.get("parentId") == ("visit" if index else None)
                and node.get("parentId") == ("session" if index else None))
        require(item.get("required") is source.get("required") is (True, True, None)[index]
                and "repeats" not in item and "repeats" not in source)
        require(node["occurs"] == {"min": 1 if index < 2 else 0, "max": 1})
        if index:
            require(item["answerType"] == source["type"] == node["valueType"])
        else:
            require(node["kind"] == source["type"] == "group" and node["collection"] == {
                "required": True, "count": {"min": 1, "max": 2}})
        ids.append({"oldId": item["id"], "locator": pointers[index + 1], "construct": construct["id"], **link})
    condition, = native[-1]["enableWhen"]
    rule, = model["rules"]
    require(condition["operator"] == "=" and condition["answerBoolean"] is rule["expected"] is True
            and rule["kind"] == "enable-when-boolean" and rule["targetId"] == items[2]["linkId"]
            and rule["sourceId"] == condition["question"] == items[1]["linkId"])
    return {"items": ids, "metadataOnly": old["constructs"][0]["id"], "excluded": prior["excluded"],
            "behaviourFromNative": rule}


def compare_opt(raw, prior, model):
    """This fixture has one unbranched RM chain. Match XML occurrences before matching paths."""
    old = prior["canonical"]
    require(prior["blocked"] is False and prior["excluded"] == [] and not old["form"]["items"]
            and not old["constructs"] and model["presentation"] == model["bindings"] == model["rules"] == [])
    require([i["code"] for i in prior["losses"]] == ["OPT_METADATA"])
    xml = FORMATS["OPT"]["parse"](raw)
    ns = {"": FORMATS["OPT"]["NS"]}
    require(xml.findtext("template_id/value", namespaces=ns) == old["sources"][0]["artifactId"])
    obj = xml.find("definition", ns)
    rows = []
    classes = ["COMPOSITION", "EVALUATION", "ITEM_TREE", "ELEMENT", "DV_BOOLEAN"]
    for depth, (node, kind) in enumerate(zip(old["clinical"]["nodes"], classes, strict=True)):
        pointer = "/template/definition" + "/attributes[1]/children[1]" * depth
        require(node["sourceRefs"] == [{"sourceId": "source", "pointer": pointer, "syntax": "xml-path"}])
        require(node["rmClass"] == obj.findtext("rm_type_name", namespaces=ns) == kind
                and node["id"] == f"opt-{depth+1}" and node.get("parentId") == (f"opt-{depth}" if depth else None)
                and node["semantics"]["status"] == "unresolved" and node["occurrences"] == ONE)
        if depth:
            require(node["existence"] == ONE)
        if depth in (1, 3):
            require(node["cardinality"] == {"min": 1, "max": 1 if depth == 1 else None,
                                            "ordered": True, "unique": False})
        rows.append({"oldId": node["id"], "locator": pointer, "class": kind, "path": node["path"]})
        if depth < 4:
            obj, = obj.findall("attributes/children", ns)
    owner, value = old["clinical"]["nodes"][-2:]
    field, = model["clinical"]
    require(field["valueType"] == "boolean" and field["occurs"] == owner["occurrences"]
            and field["label"] == owner["labels"][0]["text"] and owner["nodeId"] == "at0042"
            and value["path"] == owner["path"] + "/value")
    rows[-1]["clinicalId"] = field["id"]
    return {"nodes": rows, "presentation": "none", "behaviour": "none"}


def compare(fmt, raw, prior, mapping, model):
    old = prior["model" if fmt == "sdc" else "canonical"]
    source, = old["sources"]
    require(source["sha256"] == digest(raw) == mapping["nativeSha256"])
    expected = ("q", "FHIR-Questionnaire", "4.0.1") if fmt == "sdc" else ("source", "openEHR-OPT", "XML-v1")
    require((source["id"], source["format"], source["version"]) == expected)
    require(old["schemaVersion"] == old["version"] == "0.1.0" and model["schemaVersion"] == "0.3.0")
    require(old["metadata"]["language"] == model["language"] == "en"
            and old["metadata"]["title"][0]["text"] == model["title"])
    require(old["context"] == old["bindings"] == old["expressions"] == old["dependencies"] == [])
    require(canonical(mapping) == canonical(companion(fmt, raw, model, "independent")))
    require(model["context"] == ["subject", "event-time", "occurrence-identity", "respondent", "provenance"])
    owner = model["clinical"][0]
    require(owner["scope"] == {"requires": ["respondent", "provenance"],
                               "effective": {"kind": "point", "zone": "none", "precision": "day"}})
    for node in model["clinical"]:
        require(node["subject"] == "patient" and node["timing"] == "historical" and node["scopeId"] == owner["id"])
        if node["kind"] == "field":
            require(canonical(node["absence"]) == canonical({"allowEmpty": False}))
    rows = compare_form(raw, prior, model) if fmt == "sdc" else compare_opt(raw, prior, model)
    if fmt == "opt":
        require(rows["nodes"][-1]["path"] == mapping["links"][0]["key"])
    return rows


def independent(run, folder, fmt, pins):
    source = EXAMPLES / "scoped-inputs" / f"independent.{SUFFIX[fmt]}"
    declarations = EXAMPLES / "scoped-manifests" / f"independent-{fmt}.json"
    raw = FORMATS["read_file"](source)
    pin = pins["manifestSha256"]
    require(digest(raw) == pins["nativeSha256"] and digest(declarations.read_bytes()) == pin)
    prior = decode(run("inspect-r4", source)) if fmt == "sdc" else old_opt(raw, folder)
    old = prior["model" if fmt == "sdc" else "canonical"]
    package = folder / f"{fmt}.json"
    package.write_bytes(compact(old))
    require(decode(run("validate", "model", package)) == [])
    require(not validator("clinical-model").is_valid({**old, "schemaVersion": "0.3.0"}))

    def scoped(mode, lock, status):
        return run("scoped", "import", fmt, mode, DATE, source, declarations, lock, status=status)

    checked(scoped("strict", pin, 3), "STRICT_REQUIRES_NATIVE")
    checked(scoped("extended", "0" * 64, 3), "MANIFEST_LOCK")
    receipt = scoped("extended", pin, 0)
    require(digest(receipt) == pins["importSha256"])
    joined = checked(receipt)
    model, report = joined["model"], joined["report"]
    require(report["definitionSha256"] == pins["definitionSha256"] and report["manifestSha256"] == pin
            and report["nativeSha256"] == digest(raw) and report["origin"] == "independent")
    rows = compare(fmt, raw, prior, read(declarations), model)

    # Compare the separately joined candidate with the previously pinned cross-format draft.
    target = "opt" if fmt == "sdc" else "sdc"
    candidate = folder / f"candidate-{fmt}.json"
    candidate.write_bytes(compact(model))
    layout = ["clinical-order"] if target == "sdc" else []
    strict = run("scoped", "project", target, "strict", DATE, candidate, *layout, status=3)
    checked(strict, "STRICT_REQUIRES_NATIVE")
    draft = run("scoped", "project", target, "extended", DATE, candidate, *layout)
    result = checked(draft)["report"]
    require(digest(draft) == pins[target]["projectionSha256"]
            and result["declaredPropertiesEqual"] is True and result["definitionSha256"] == pins["definitionSha256"]
            and result["coverage"]["verifiedClinicalBindings"] == 0)
    return {"native": old["sources"][0], "manifestSha256": pin,
            "importEvidence": {"id": old["id"], "version": old["version"], "schemaVersion": old["schemaVersion"],
                               "packageSha256": digest(package.read_bytes()), "receiptSha256": digest(canonical(prior)),
                               "issues": prior["issues" if fmt == "sdc" else "losses"]},
            "candidate": {"id": model["id"], "version": model["version"], "schemaVersion": model["schemaVersion"],
                          "definitionSha256": report["definitionSha256"], "clinicalSha256": report["clinicalSha256"],
                          "status": report["status"], "receiptSha256": digest(receipt),
                          "carriers": coverage(report, model), "issues": [i["code"] for i in report["issues"]]},
            "target": {"format": target, "strict": "blocked", "extended": result["status"],
                       "nativeSha256": result["nativeSha256"], "manifestSha256": result["manifestSha256"],
                       "issues": [i["code"] for i in result["issues"]]},
            "comparison": rows, "refused": ["schema-relabel", "STRICT_REQUIRES_NATIVE", "MANIFEST_LOCK"]}


def revision(run, name, receipt):
    before = EXAMPLES / "authoring" / f"{name}.json"
    after = EXAMPLES / "clinical-models" / f"{name}.json"
    first, second = read(before), read(after)
    changes = decode(run("author-diff", before, after))
    require(first["schemaVersion"] == "0.2.0" and second["schemaVersion"] == "0.3.0"
            and changes["sourceSha256"] == digest(before.read_bytes()) == receipt["sourceSha256"]
            and changes["targetSha256"] == digest(after.read_bytes())
            and changes["semanticEquivalence"] == "not-assessed" and changes["declaredPropertiesEqual"] is False)
    for key in ("presentation", "bindings", "rules"):
        require(canonical(first[key]) == canonical(second[key]))
    if name == "episode-review":
        require(first["rules"][0]["expected"] is False)
    original = run("author", before, "extended", DATE, status=0 if name == "episode-review" else 3)
    require(digest(original) == receipt["resultSha256"])
    refusal = decode(run("author", after, "extended", DATE, status=3))
    require(set(refusal) == {"schemaVersion", "report"} and refusal["report"]["status"] == "blocked")
    return {"language": first["language"], "fromVersion": changes["fromVersion"], "toVersion": changes["toVersion"],
            "sourceSha256": changes["sourceSha256"], "targetSha256": changes["targetSha256"],
            "pairedWriterBefore": receipt["status"], "pairedWriterAfter": refusal["report"]["status"],
            "unchanged": ["presentation", "bindings", "rules"],
            "changed": dict(sorted(Counter(row["dimension"] for row in changes["changes"]).items()))}


def national():
    """Check committed redacted evidence only. No CKM files, generated forms or services."""
    sources = read(NORWAY / "sources.json")
    base, review = read(NORWAY / "validation.json"), read(NORWAY / "review.json")
    chemistry_sources = read(NORWAY / "chemistry-sources.json")["requests"]
    templates = NORWAY / "templates.tsv"
    require(sources["catalogue"]["nationalSubdomain"] == "1078.66.3"
            and digest(templates.read_bytes()) == sources["indexes"]["templates"]
            and review["baselineSha256"] == digest((NORWAY / "validation.json").read_bytes())
            and review["mappingPolicySha256"] == FORMATS["REVIEW_PIN"])
    with templates.open(encoding="utf8", newline="") as stream:
        index = list(csv.DictReader(stream, delimiter="\t"))
    results = {}
    for number in ("865", "678"):
        cid = "1078.60." + number
        row, = [r for r in index if r["cid"] == cid and r["scope"] == "national" and r["asset"] == "2"]
        original, opt = base["opt"][cid], review["opt"][cid]
        require(original["id"] == opt["baselineId"] and original["asset"] == opt["asset"] == 2
                and original["root"] == opt["root"] == row["root"] and original["language"] == opt["language"] == "nb"
                and opt["coverage"]["semantic"]["status"] == "not-assessed"
                and original["status"] == opt["strictStatus"] == "blocked")
        for kind, sha in (("oet", row["sha256"]), ("opt", opt["sha256"])):
            entry = (chemistry_sources["v2." + kind] if number == "678"
                     else sources["sources"][number + "." + kind])
            require(entry["url"] == f"https://arketyper.no/ckm/rest/v1/templates/{cid}/{kind}?asset-version=2"
                    and entry["sha256"] == sha)
        require(original["sha256"] == opt["sha256"] and opt["status"] == ("review" if number == "865" else "blocked"))
        results[cid] = {"asset": opt["asset"], "oetSha256": row["sha256"], "optSha256": opt["sha256"],
                        "language": opt["language"], "default": original["status"], "optReview": opt["status"],
                        "structural": opt["coverage"]["structural"], "losses": sum(opt["losses"].values()),
                        "requiredLosses": opt["requiredLosses"], "migration": "blocked"}
    weight, chemistry = review["opt"]["1078.60.865"], review["opt"]["1078.60.678"]
    require(weight["losses"]["UNITS_RANGE_AND_PRECISION_NOT_ENFORCED"] == 1
            and weight["losses"]["VALUE_PRESENCE_IS_NOT_NULL_POLICY"] == 1
            and chemistry["losses"]["OPT_DEFAULT_WITHHELD"] == 8)
    history = read(NORWAY / "chemistry-history.json")
    require(history["template"] == "1078.60.678" and history["status"] == "blocked"
            and history["requestsSha256"] == digest((NORWAY / "chemistry-sources.json").read_bytes())
            and history["baselineSha256"] == digest((NORWAY / "package-evidence.json").read_bytes())
            and history["defaultsApplied"] == 0 and history["clinicalIntent"] == "unresolved")
    require([(q["attributeIndex"], q["earlierLocalPathOrdinal"], q["selector"], q["inheritPriorConstraint"])
             for q in history["quantities"]] == [(2, 2, "exact", False), (6, 4, "different", False)])
    return {"redactedOnly": True, "subdomain": sources["catalogue"]["nationalSubdomain"],
            "reviewSha256": digest((NORWAY / "review.json").read_bytes()), "cases": results,
            "chemistryHistorySha256": digest((NORWAY / "chemistry-history.json").read_bytes()),
            "chemistryDefaultsApplied": history["defaultsApplied"]}


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--check", action="store_true")
    mode.add_argument("--report", action="store_true", help="Print proposed evidence without replacing pins")
    args = parser.parse_args()
    os.umask(0o077)
    run = launcher()
    paired = {entry["id"]: entry for entry in read(HERE / "evidence.json")["cases"]}
    pins = read(HERE / "scoped-evidence.json")["independentInputs"]
    with TemporaryDirectory() as folder:
        evidence = {"scope": "synthetic-comparison-and-redacted-metadata", "replayDate": DATE,
                    "migration": "blocked", "clinicalApproval": False, "verifiedClinicalBindings": 0,
                    "semanticEquivalence": "not-assessed", "behaviouralEquivalence": "not-assessed",
                    "independent": {fmt: independent(run, Path(folder), fmt, pins[fmt]) for fmt in SUFFIX},
                    "separateAuthoredRevisions": {name: revision(run, name, paired[name])
                                                  for name in ("episode-review", "paired-measurements")},
                    "norwegianCKM": national()}
    record(HERE / "migration-review.json", evidence, args.report)
    if args.check:
        print("Two independent comparisons, two authored revisions and redacted CKM controls matched. Migration blocked.")


if __name__ == "__main__":
    try:
        main()
    except (KeyError, OSError, TypeError, ValueError, IndexError, subprocess.SubprocessError, StopIteration):
        sys.exit("Import comparison failed. Check the locked inputs, tools and evidence.")
