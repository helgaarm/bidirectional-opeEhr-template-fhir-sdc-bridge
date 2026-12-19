"""Replay the synthetic family-history definition and sample through both absence adapters offline."""
import argparse
from copy import deepcopy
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
from verify_scoped import canonical, companion, coverage

EXAMPLES = ROOT / "examples"
MODEL = EXAMPLES / "clinical-models/family-history.json"
SAMPLE = EXAMPLES / "clinical-samples/family-history.json"
FILES = {"sdc": ("family-history.json", "response.json"), "opt": ("family-history.opt", "items.xml")}
PARTS = {"project": {"native", "manifest"}, "import": {"model"}, "encode": {"native", "context"}, "decode": {"sample"},
         "transfer": {"model", "sample", "definition", "manifest", "data", "context"}}
MARKERS = {"bridge-absent": "[Bridge] Details collection absent",
           "bridge-reason-1": "[Bridge] Absence reason 1: withheld"}


def expected_manifest(fmt, native, model):
    """Construct the two synthetic alternatives from the original declaration."""
    original_group, original_field = model["clinical"][2:]
    expanded = deepcopy(model)
    expanded["id"] = "bridge-absence-" + digest(canonical(model))[:24]
    expanded["context"].remove("missingness")
    group, field = expanded["clinical"][2:]
    group["collection"] = {"required": True, "count": {"min": 1, "max": 1}}
    field["occurs"] = {"min": 0, "max": 1}
    field["absence"] = {"allowEmpty": False}
    for key, label in MARKERS.items():
        expanded["clinical"].append({**field, "id": key, "label": label, "definition": label})
    structure = companion(fmt, native, expanded, "projection")
    keys = {link["id"]: link["key"] for link in structure["links"]}
    markers = [{"id": "bridge-absent", "key": keys["bridge-absent"], "state": "collection-absent"},
               {"id": "bridge-reason-1", "key": keys["bridge-reason-1"], "state": "reason", "reasonIndex": 0}]
    branch = {"groupId": "family", "fieldId": "related", "markers": markers,
              "collection": original_group["collection"], "occurs": original_field["occurs"],
              "absence": original_field["absence"]}
    return {"schemaVersion": "1.0.0", "policy": "absence-review/1.0.0", "modelId": model["id"],
            "clinicalSha256": clinical_hash(model), "definitionSha256": digest(canonical(model)),
            "context": model["context"], "structure": structure, "branch": branch}


def expected_context(fmt, manifest, data, sample):
    # The external rows may supply identities and contexts only. Answers and branch choices must be native.
    rows = [{k: row[k] for k in ("id", "context") if k in row} for row in sample["occurrences"]]
    return {"schemaVersion": "1.0.0", "policy": "absence-sample/1.0.0", "format": fmt,
            "manifestSha256": digest(manifest), "nativeSha256": digest(data),
            "sampleSha256": digest(canonical(sample)), "rows": rows}


def readback(fmt, definition, data):
    """Check both parent occurrences separately, including the absence of an ordinary answer."""
    if fmt == "sdc":
        form = json.loads(definition)
        require(form["url"] == "https://example.org/fhir/Questionnaire/bridge-absence-36527a723da9915493cce8ca"
                and form["version"] == "1.0.0")
        group = form["item"][0]["item"][1]
        require(group["linkId"] == "family" and group["required"] is True and group["repeats"] is True)
        require([i["linkId"] for i in group["item"]] == ["related", *MARKERS])
        require([i["text"] for i in group["item"][1:]] == list(MARKERS.values()))
        require(all(i["type"] == "boolean" and not i["required"] and not i["repeats"] for i in group["item"]))

        def answer(key, value):
            return {"linkId": key, "answer": [{"valueBoolean": value}]}

        children = [answer("personal", False), {"linkId": "family", "item": [answer("bridge-reason-1", True)]},
                    {"linkId": "family", "item": [answer("bridge-absent", True)]}]
        response = {"resourceType": "QuestionnaireResponse", "status": "in-progress", "language": "en",
                    "questionnaire": form["url"] + "|" + form["version"],
                    "item": [{"linkId": "history", "item": children}]}
        require(canonical(json.loads(data)) == canonical(response))
        response["item"][0]["item"][1]["item"][0]["answer"][0]["valueBoolean"] = False
        return compact(response)

    tree = validate.OPT["parse"](data)
    require(tree is not None)
    for element in tree.iter():
        element.tag = etree.QName(element).localname
    history, = tree.findall("items")
    personal, first, second = history.findall("items")
    reason, = first.findall("items")
    absent, = second.findall("items")
    require([n.get("archetype_node_id") for n in (history, personal, first, reason, second, absent)]
            == ["at0002", "at0003", "at0004", "at0007", "at0004", "at0006"])
    require([n.findtext("name/value") for n in (absent, reason)] == list(MARKERS.values()))
    require([n.findtext("value/value") for n in (personal, reason, absent)] == ["false", "true", "true"])
    return data.replace(b"<value>true</value>", b"<value>false</value>", 1)


def replay(run, folder):
    model, sample = json.loads(MODEL.read_bytes()), json.loads(SAMPLE.read_bytes())
    require(validator("clinical-model").is_valid(model) and validator("clinical-sample").is_valid(sample))
    require(sample["clinicalSha256"] == clinical_hash(model))
    _, own, first, reason, second = sample["occurrences"]
    require(own["booleanValue"] is False and first["collectionPresent"] is True
            and reason["parentId"] == first["id"] and reason["absentReason"]["code"] == "withheld"
            and second["collectionPresent"] is False)
    manifests, contexts = validator("absence-manifest"), validator("absence-context")
    outputs, formats, restored, counts, inputs = {}, {}, {}, {}, {}

    def call(*args, refusal=None):
        result = json.loads(run("absence", *args, status=3 if refusal else 0))
        report = result["report"]
        require(report["status"] == ("blocked" if refusal else "review") and report["clinicalApproval"] is False
                and report["standaloneEquivalent"] is False and report["sourceReconstruction"] is False
                and report["semanticEquivalence"] == report["behaviouralEquivalence"] == "not-assessed")
        require(set(result) == {"schemaVersion", "report"} | (set() if refusal else PARTS[args[0]]))
        if refusal:
            require(report["issues"][0]["code"] == refusal)
        elif args[0] in ("project", "import"):
            properties = coverage(report, model)
            require(counts.setdefault(args[1], properties) == properties)
            require(report["technicalNodes"] == 2 and len(report["nativeBindings"]) == 4)
        return result

    def write(name, raw):
        path = folder / name
        path.write_bytes(raw)
        return path

    def project_and_encode(fmt, source, rows):
        layout = ["clinical-order"] if fmt == "sdc" else []
        projection = call("project", fmt, "extended", DATE, source, *layout)
        definition = native_bytes(fmt, projection)
        manifest = compact(projection["manifest"])
        definition_path = write(FILES[fmt][0], definition)
        manifest_path = write(fmt + "-manifest.json", manifest)
        pair = (definition_path, manifest_path, digest(manifest))
        encoded = call("encode", fmt, DATE, *pair, rows)
        data, context = native_bytes(fmt, encoded), compact(encoded["context"])
        return (definition, manifest, data, context), pair

    for fmt, (definition_name, data_name) in FILES.items():
        layout = ["clinical-order"] if fmt == "sdc" else []
        call("project", fmt, "strict", DATE, MODEL, *layout, refusal="STRICT_REQUIRES_NATIVE")
        parts, pair = project_and_encode(fmt, MODEL, SAMPLE)
        definition, manifest, data, context = parts
        require(manifest == (EXAMPLES / f"absence-manifests/{fmt}.json").read_bytes())
        require(context == (EXAMPLES / f"absence-contexts/{fmt}.json").read_bytes())
        require(manifests.is_valid(json.loads(manifest)) and contexts.is_valid(json.loads(context)))
        require(canonical(json.loads(manifest)) == canonical(expected_manifest(fmt, definition, model)))
        require(canonical(json.loads(context)) == canonical(expected_context(fmt, manifest, data, sample)))
        call("import", fmt, "strict", DATE, *pair, refusal="STRICT_REQUIRES_NATIVE")
        imported = call("import", fmt, "extended", DATE, *pair)["model"]
        inputs[fmt] = (*pair, write(data_name, data), write(fmt + "-context.json", context), digest(context))
        decoded = call("decode", fmt, DATE, *inputs[fmt])["sample"]
        require(canonical(imported) == canonical(model) and canonical(decoded) == canonical(sample))
        restored[fmt] = (write(fmt + "-model.json", compact(imported)), write(fmt + "-sample.json", compact(decoded)))

        # Update both integrity pins. A false technical marker must still be refused on its own merits.
        changed = readback(fmt, definition, data)
        require(changed != data)
        repinned = compact({**json.loads(context), "nativeSha256": digest(changed)})
        call("decode", fmt, DATE, *pair, write("changed", changed), write("repinned", repinned),
             digest(repinned), refusal="MARKER_MUST_BE_TRUE")
        outputs[definition_name], outputs[data_name] = definition, data
        formats[fmt] = {"definitionSha256": digest(definition), "manifestSha256": digest(manifest),
                        "dataSha256": digest(data), "contextSha256": digest(context),
                        "properties": counts[fmt], "clinicalNodes": 4, "technicalNodes": 2,
                        "sameDefinition": True, "sameSample": True, "falseMarker": "MARKER_MUST_BE_TRUE"}

    for source, target in (("sdc", "opt"), ("opt", "sdc")):
        layout = ["clinical-order"] if target == "sdc" else []
        route = call("transfer", source, "extended", DATE, *inputs[source], *layout)
        require(canonical(route["model"]) == canonical(model) and canonical(route["sample"]) == canonical(sample))
        receipt = write("transfer.json", compact(route))
        checked = [run("absence", "extract-transfer", *inputs[source], receipt, part)
                   for part in ("definition", "manifest", "data", "context")]
        parts, _ = project_and_encode(target, *restored[source])
        keys = ("definitionSha256", "manifestSha256", "dataSha256", "contextSha256")
        require(checked == list(parts))
        require([digest(raw) for raw in parts] == [formats[target][k] for k in keys])
        formats[source]["reproducedTarget"] = target
        formats[source]["transferSha256"] = digest(receipt.read_bytes())
    return {"date": DATE, "scope": "synthetic-family-history", "clinicalApproval": False,
            "semanticEquivalence": "not-assessed", "behaviouralEquivalence": "not-assessed",
            "sourceSha256": digest(MODEL.read_bytes()), "sampleSha256": digest(SAMPLE.read_bytes()),
            "strict": "STRICT_REQUIRES_NATIVE", "formats": formats}, outputs


def native_bytes(fmt, result):
    return compact(result["native"]) if fmt == "sdc" else result["native"].encode()


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--report", action="store_true", help="Print proposed evidence without changing pins")
    mode.add_argument("--stage", type=Path, metavar="DIR", help="After verification put four drafts in a new directory")
    args = parser.parse_args()
    os.umask(0o077)
    with TemporaryDirectory() as tmp:
        evidence, outputs = replay(launcher(), Path(tmp))
    record(HERE / "absence-evidence.json", evidence, args.report)
    if args.stage:
        args.stage.mkdir()
        for name, raw in outputs.items():
            with (args.stage / name).open("xb") as file:
                file.write(raw)
    if not args.report:
        print("Both synthetic family-history pairs and cross-format replays reproduced. Clinical use remains blocked.")


if __name__ == "__main__":
    try:
        main()
    except (OSError, TypeError, ValueError, LookupError, AttributeError, etree.LxmlError, subprocess.SubprocessError):
        sys.exit("Absence replay failed. Check the fixtures, pins, local tools and any staging destination.")
