"""Replay synthetic 0.3.0 definition mappings offline with the prebuilt Java CLI."""
import argparse
from collections import Counter
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

from lxml import etree

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from test_constraints import clinical_hash, validator
import validate
from verify import DATE, ROOT, compact, digest, launcher, record, require

EXAMPLES = ROOT / "examples"
SUFFIX = {"sdc": "json", "opt": "opt"}
CASES = ("episode-review", "paired-measurements", "family-history", "activity-window")
FAMILY_REFUSAL = {"sdc": "FHIR_EMPTY_GROUP", "opt": "OPT_COLLECTION"}


def canonical(value):
    # Preserve array order and distinguish JSON false from 0, even in nested objects.
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()


def checked(raw, refusal=None):
    result = json.loads(raw)
    report = result["report"]
    require(report["status"] == ("blocked" if refusal else "review")
            and report["clinicalApproval"] is report["standaloneEquivalent"] is report["sourceReconstruction"] is False
            and report["semanticEquivalence"] == report["behaviouralEquivalence"] == "not-assessed")
    if refusal:
        require(set(result) == {"schemaVersion", "report"})
        require(report["issues"][-1]["code"] == refusal)
    return result


def coverage(report, model):
    require(report["definitionSha256"] == digest(canonical(model)) and report["clinicalSha256"] == clinical_hash(model))
    paths = {"/" + k for k in model if k != "clinical"}
    paths.update(f"/clinical/{i}/{k}" for i, node in enumerate(model["clinical"]) for k in node)
    ledger = report["properties"]
    require(len(paths) == len(ledger) and paths == {row["path"] for row in ledger})
    counts = Counter(row["carrier"] for row in ledger)
    require(counts.keys() <= {"contract", "native", "combined", "companion"})
    size = len(model["clinical"])
    require(report["coverage"] == {"clinicalNodes": size, "structurallyBound": size,
                                   "verifiedClinicalBindings": 0, **counts})
    return dict(sorted(counts.items()))


def opt_paths(raw, model):
    """Read paths and labels from the actual XML for these preorder fixtures."""
    root = validate.OPT["parse"](raw)
    require(root is not None)
    for element in root.iter():
        element.tag = etree.QName(element).localname
    evaluation = root.find("definition/attributes/children")
    labels = {term.get("code"): term.findtext("items[@id='text']") for term in evaluation.findall("term_definitions")}
    paths = {}

    def visit(tree, path, parent):
        children = [n for n in model["clinical"] if n.get("parentId") == parent]
        for node, obj in zip(children, tree.findall("attributes/children"), strict=True):
            code = obj.findtext("node_id")
            key = f"{path}/items[{code}]"
            require(node["label"] == labels[code])
            if node["kind"] == "group":
                require(obj.findtext("rm_type_name") == "CLUSTER")
                visit(obj, key, node["id"])
            else:
                require(obj.findtext("attributes/children/rm_type_name") == "DV_" + node["valueType"].upper())
                key += "/value"
            paths[node["id"]] = key

    prefix = "/content[" + evaluation.findtext("archetype_id/value") + "]/data[at0001]"
    visit(evaluation.find("attributes/children"), prefix, None)
    return paths


def companion(fmt, raw, model, origin):
    """Build an exact allowlist. Neither companion can carry a copied source or native tree."""
    expected = {"schemaVersion": "1.0.0", "policy": "scoped-review/1.0.0", "origin": origin,
                "format": fmt, "modelId": model["id"], "nativeSha256": digest(raw), "context": model["context"],
                "links": []}
    if origin == "projection":
        expected.update(clinicalSha256=clinical_hash(model), definitionSha256=digest(canonical(model)))
    fields = {"id", "definition", "subject", "timing", "scopeId", "scope", "terms", "absence"}
    if fmt == "opt":
        keys = opt_paths(raw, model)
        expected.update(layout="clinical", **{k: model[k] for k in ("version", "presentation", "bindings", "rules")})
        fields.update(("units", "countRange"))
    else:
        keys = {b["clinicalId"]: b["presentationId"] for b in model["bindings"]}
        expected.update(layout="authored" if keys else "clinical-order",
                        itemOrder=[i["id"] for i in model["presentation"]],
                        bindingOrder=[b["clinicalId"] for b in model["bindings"]],
                        ruleOrder=[r["targetId"] for r in model["rules"]])
        fields.add("collection")
        if keys:
            fields.add("label")
    for node in model["clinical"]:
        link = {k: node[k] for k in fields if k in node}
        link["key"] = keys[node["id"]] if keys else node["id"]
        if fmt == "sdc":
            absence = node.get("absence", {})
            if absence.get("allowEmpty") or absence.get("reasons"):
                link["presentMin"] = node["occurs"]["min"]
            if "units" in node:
                link["unitLimits"] = [{k: v for k, v in unit.items() if k not in ("system", "version", "symbol")}
                                      for unit in node["units"]]
        expected["links"].append(link)
    return expected


def independent_readback(fmt, facts, model):
    """Hand-checked native properties of the two small, independently written drafts."""
    one = {"min": 1, "max": 1}
    require(model["language"] == facts["language"] == "en" and model["title"] == facts["title"])
    if fmt == "opt":
        require(model["title"] == "Synthetic activity review" and facts["templateId"] == "activity-review.v0")
        fields = [{"kind": "field", "valueType": "boolean", "occurs": one, "label": "Walked outdoors"}]
        require(not (model["presentation"] or model["bindings"] or model["rules"]))
    else:
        require(model["title"] == "Synthetic activity interview" and model["version"] == facts["version"] == "1.2.0")
        fields = [{"kind": "group", "occurs": one},
                  {"kind": "field", "valueType": "boolean", "occurs": one, "parentId": "session"},
                  {"kind": "field", "valueType": "text", "occurs": {"min": 0, "max": 1}, "parentId": "session"}]
        require(model["presentation"] == [
            {"id": "visit", "kind": "group", "label": "Interview"},
            {"id": "walking", "parentId": "visit", "kind": "question", "label": "Did you walk outdoors?"},
            {"id": "where", "parentId": "visit", "kind": "question", "label": "Where did you walk?"}])
        require(model["rules"] == [{"kind": "enable-when-boolean", "sourceId": "walking",
                                    "targetId": "where", "expected": True}])
        require(facts["nodes"][-1]["condition"] == {"sourceKey": "walking", "expected": True})
    for expected, fact, node in zip(fields, facts["nodes"], model["clinical"], strict=True):
        require(all(node[k] == v for k, v in expected.items()))
        require(all(fact[k] == v for k, v in expected.items() if k != "parentId"))


def replay(run, folder):
    models, manifests = validator("clinical-model"), validator("scoped-manifest")
    outputs, projections, cross, controls = {}, {}, {}, {}
    result, native, manifest = (folder / name for name in ("result.json", "native", "manifest.json"))

    def restore(fmt, source, links, origin):
        raw = source.read_bytes()
        data = links.read_bytes()
        mapping = json.loads(data)
        imported = run("scoped", "import", fmt, "extended", DATE, source, links, digest(data))
        result = checked(imported)
        model, report = result["model"], result["report"]
        require(models.is_valid(model) and manifests.is_valid(mapping))
        require(canonical(mapping) == canonical(companion(fmt, raw, model, origin)))
        require(report["nativeSha256"] == digest(raw) and report["manifestSha256"] == digest(data))
        require(report.get("definitionHashMatched") is (True if origin == "projection" else None))
        return model, {"properties": coverage(report, model),
                       "nativeSha256": digest(raw), "manifestSha256": digest(data),
                       "importSha256": digest(imported), "definitionSha256": digest(canonical(model))}

    def project(fmt, source, name):
        model = json.loads(source.read_bytes())
        layout = ["clinical-order"] if fmt == "sdc" and not model["presentation"] else []
        if name in CASES:
            checked(run("scoped", "project", fmt, "strict", DATE, source, *layout, status=3), "STRICT_REQUIRES_NATIVE")
        refusal = FAMILY_REFUSAL[fmt] if name == "family-history" else None
        raw = run("scoped", "project", fmt, "extended", DATE, source, *layout, status=3 if refusal else 0)
        data = checked(raw, refusal)
        result.write_bytes(raw)
        receipt = {"status": data["report"]["status"], "projectionSha256": digest(raw)}
        if refusal:
            return {**receipt, "reason": refusal}
        # Exercise explicit verification once. Both extracts also replay every successful projection.
        if name == "episode-review" and fmt == "sdc":
            require(json.loads(run("scoped", "verify", source, result))["replayVerified"] is True)
        draft = run("scoped", "extract", source, result, "native")
        links = run("scoped", "extract", source, result, "manifest")
        report = data["report"]
        require(report["declaredPropertiesEqual"] is True and report["nativeSha256"] == digest(draft)
                and report["manifestSha256"] == digest(links))
        require((json.loads(draft) if fmt == "sdc" else draft.decode()) == data["native"])
        require(json.loads(links) == data["manifest"])
        native.write_bytes(draft)
        manifest.write_bytes(links)
        restored, hashes = restore(fmt, native, manifest, "projection")
        require(canonical(model) == canonical(restored))
        require(coverage(report, model) == hashes["properties"])
        outputs[f"{name}.{SUFFIX[fmt]}"] = draft
        return {**receipt, **hashes, "sameDefinition": True}

    for name in CASES:
        source = EXAMPLES / "clinical-models" / f"{name}.json"
        projections[name] = {"sourceSha256": digest(source.read_bytes()), "strict": "blocked",
                             **{fmt: project(fmt, source, name) for fmt in SUFFIX}}
    for fmt, other in (("sdc", "opt"), ("opt", "sdc")):
        source = EXAMPLES / "scoped-inputs" / f"independent.{SUFFIX[fmt]}"
        links = EXAMPLES / "scoped-manifests" / f"independent-{fmt}.json"
        inspection = run("scoped", "inspect", fmt, DATE, source)
        inspected = checked(inspection)
        require(set(inspected) == {"schemaVersion", "report", "facts"})
        require(inspected["report"]["mappingRequired"] is True)
        model, hashes = restore(fmt, source, links, "independent")
        independent_readback(fmt, inspected["facts"], model)
        imported = folder / "clinical.json"
        imported.write_bytes(compact(model))
        cross[fmt] = {**hashes, "inspectionSha256": digest(inspection), other: project(other, imported, f"from-{fmt}")}
        # The direct transfer must perform exactly the same import and projection as the two separate commands.
        layout = ["clinical-order"] if fmt == "opt" else []
        raw = run("scoped", "transfer", fmt, "extended", DATE, source, links, digest(links.read_bytes()), *layout)
        route = checked(raw)
        summary = route["report"]
        require(canonical(route["model"]) == canonical(model))
        require(digest(compact({"schemaVersion": "1.0.0", "report": summary["incoming"], "model": model}))
                == hashes["importSha256"])
        require(summary["outgoing"] == checked(result.read_bytes())["report"])
        require(summary["targetNativeSha256"] == digest(native.read_bytes()))
        require(summary["targetManifestSha256"] == digest(manifest.read_bytes()))
        require(route["native"] == checked(result.read_bytes())["native"] and route["manifest"] == json.loads(manifest.read_bytes()))
        cross[fmt]["transferSha256"] = digest(raw)

        # Both edits leave the native document and the companion well-formed.
        if fmt == "sdc":
            changed = json.loads(source.read_bytes())
            changed["item"][0]["item"][1]["enableWhen"][0]["answerBoolean"] = False
            native.write_bytes(compact(changed))
            source, probe, reason = native, "changed-condition", "NATIVE_HASH_MISMATCH"
        else:
            changed = json.loads(links.read_bytes())
            changed["links"][0]["key"] = changed["links"][0]["key"].replace("at0042", "at0043")
            manifest.write_bytes(compact(changed))
            links, probe, reason = manifest, "unmatched-path", "UNKNOWN_NATIVE_KEY"
        denial = run("scoped", "import", fmt, "extended", DATE, source, links, digest(links.read_bytes()), status=3)
        checked(denial, reason)
        controls[probe] = reason
    evidence = {"date": DATE, "scope": "synthetic-definition-review", "clinicalApproval": False,
                "semanticEquivalence": "not-assessed", "behaviouralEquivalence": "not-assessed",
                "sourceReconstruction": False, "standaloneEquivalent": False, "projections": projections,
                "independentInputs": cross, "controls": controls}
    return evidence, outputs


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--report", action="store_true", help="Print proposed evidence without changing pins")
    mode.add_argument("--stage", type=Path, metavar="DIR", help="After verification put eight drafts in a new directory")
    args = parser.parse_args()
    os.umask(0o077)
    with TemporaryDirectory() as tmp:
        evidence, outputs = replay(launcher(), Path(tmp))
    require(len(outputs) == 8)
    record(HERE / "scoped-evidence.json", evidence, args.report)
    if args.stage:
        args.stage.mkdir()
        for name, raw in outputs.items():
            with (args.stage / name).open("xb") as file:
                file.write(raw)
    if not args.report:
        print("Eight synthetic drafts and both independent inputs reproduced. Clinical use remains blocked.")


if __name__ == "__main__":
    try:
        main()
    except (OSError, TypeError, ValueError, LookupError, AttributeError, etree.LxmlError, subprocess.SubprocessError):
        sys.exit("Scoped replay failed. Check evidence, local tools and any staging destination.")
