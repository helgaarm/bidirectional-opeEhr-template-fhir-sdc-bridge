#!/usr/bin/env python3
"""Offline Draft 2020-12 checks on synthetic canonical definitions and review records."""

from copy import deepcopy
import hashlib
import json
from pathlib import Path
import runpy
import unittest

from jsonschema import Draft202012Validator
from referencing import Registry

ROOT = Path(__file__).resolve().parents[1]
EXAMPLES = ROOT / "examples"
REGISTRY = EXAMPLES / "registry/draft.json"
MODELS = ("boolean", "temperature", "questionnaire")
REPORTS = {"temperature-strict": "temperature", "boolean-extended": "boolean",
           "questionnaire-reverse": "questionnaire"}
CONTRACTS = ("canonical-model", "mapping-registry", "conversion-report", "authoring-model",
             "clinical-model", "clinical-sample", "scoped-manifest", "absence-manifest", "absence-context",
             "absence-execution", "workbench-mapping-package", "workbench-mapping-revision",
             "workbench-mapping-evidence", "workbench-mapping-request", "workbench-mapping-plan",
             "workbench-mapping-target", "workbench-mapping-result")


def load(path):
    return json.loads(path.read_text(encoding="utf8"))


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def objects(value):
    if isinstance(value, dict):
        yield value
        for child in value.values():
            yield from objects(child)
    elif isinstance(value, list):
        for child in value:
            yield from objects(child)


def at(value, tokens):
    for token in tokens:
        key = token.replace("~1", "/").replace("~0", "~")
        value = value[int(key)] if isinstance(value, list) else value[key]
    return value


class SchemaTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.validators = {}
        for name in CONTRACTS:
            schema = load(ROOT / "schemas" / f"{name}.schema.json")
            if schema["$schema"] != Draft202012Validator.META_SCHEMA["$id"]:
                raise ValueError("Unexpected dialect")
            for definition in objects(schema):
                if "$dynamicRef" in definition:
                    raise ValueError("Unexpected dynamic reference")
                if "$ref" in definition:
                    target = definition["$ref"]
                    if not target.startswith("#/$defs/") or target[8:] not in schema["$defs"]:
                        raise ValueError("Expected a local definition")
            Draft202012Validator.check_schema(schema)
            # An empty registry has no external retrieval callback.
            cls.validators[name] = Draft202012Validator(schema, registry=Registry())

    def test_mapping_packages(self):
        for name in ("measurements", "medicines", "batch"):
            with self.subTest(name=name):
                package = load(EXAMPLES / f"workbench-mapping/{name}-package.json")
                self.validators["workbench-mapping-package"].validate(package)
                files = {doc["id"]: doc for doc in package["documents"]}
                self.assertEqual(len(files), len(package["documents"]))
                for doc in files.values():
                    self.assertEqual(doc["sha256"], hashlib.sha256(doc["content"].encode("utf8")).hexdigest())
                lock = package["revisionRef"]
                self.assertEqual(lock["sha256"], files[lock["id"]]["sha256"])
                revision = json.loads(files[lock["id"]]["content"])
                self.validators["workbench-mapping-revision"].validate(revision)
                for model in revision["models"]:
                    ref = model["documentRef"]
                    self.assertEqual(ref["sha256"], files[ref["id"]]["sha256"])
                self.assertEqual({r["direction"] for r in revision["routes"]}, {"forward", "reverse"})

    def test_mapping_transport_boundaries(self):
        fixtures = runpy.run_path(str(ROOT / "contracts/tests/mapping_fixtures.py"))["fixtures"]()
        for kind, data in fixtures.items():
            with self.subTest(kind=kind):
                contract = self.validators["workbench-mapping-" + kind]
                contract.validate(data)
                self.assertFalse(contract.is_valid({**data, "approved": True}))
                for missing in contract.schema["required"]:
                    self.assertFalse(contract.is_valid({k: v for k, v in data.items() if k != missing}))
        self.rejects("workbench-mapping-package", fixtures["package"], [
            ("/schemaVersion", "0.1.0"), ("/revisionRef", {"id": "revision"}),
            ("/revisionRef/sha256", "A" * 64), ("/documents/0/id", "../file"),
            ("/documents/0/mediaType", "text/javascript"), ("/evidenceRefs", ["test"]),
        ])
        revision = fixtures["revision"]
        self.rejects("workbench-mapping-revision", revision, [
            ("/usage", "production"), ("/requestedDirections", ["forward", "forward"]),
            ("/models/0/documentRef", {"id": "tp"}), ("/models/0/format", "fhir"),
            ("/routes/0/direction", "both"), ("/routes/0/bindings/0/disposition", "approved"),
            ("/routes/0/bindings/0/disposition", "excluded"), ("/routes/0/bindings/0/targetEndpoints", []),
            ("/routes/0/contextRequirements/0/sourceKind", "record"),
            ("/routes/0/implementationRef/id", "https://example.org"),
        ])
        self.validators["workbench-mapping-revision"].validate(
            {**revision, "models": [], "routes": [], "requestedDirections": []})
        self.rejects("workbench-mapping-evidence", fixtures["evidence"], [
            ("/kind", "review"), ("/checks/0/status", "approved"), ("/contextLocks", [{"answers": []}]),
        ])
        self.rejects("workbench-mapping-plan", fixtures["plan"], [
            ("/direction", "both"), ("/mode", "production"), ("/assessment/executionStatus", "approved"),
        ])
        self.rejects("workbench-mapping-request", fixtures["request"], [
            ("/workspace", fixtures["package"]), ("/date", "2024-2-29"), ("/mode", "extended"),
        ])
        self.rejects("workbench-mapping-result", fixtures["result"], [
            ("/report/clinicalApproval", True), ("/report/status", "review"), ("/report/blockers", []),
            ("/report/operationOutcome/issue/0/details/text", "changed"),
            ("/report/operationOutcome/issue/0/details/coding/0/code", "changed"),
        ])
        report = fixtures["result"]["report"]
        del report["operationOutcome"]
        self.assertFalse(self.validators["workbench-mapping-result"].is_valid(fixtures["result"]))
        self.rejects("workbench-mapping-target", fixtures["target"], [
            ("/outputs", fixtures["target"]["outputs"][:1]), ("/outputs/0/sha256", "f" * 63),
        ])

    def test_absence_evidence(self):
        shape = self.validators["absence-manifest"]
        context = self.validators["absence-context"]
        for fmt in ("opt", "sdc"):
            with self.subTest(format=fmt):
                path = EXAMPLES / f"absence-manifests/{fmt}.json"
                manifest = load(path)
                side = load(EXAMPLES / f"absence-contexts/{fmt}.json")
                shape.validate(manifest)
                context.validate(side)
                self.validators["scoped-manifest"].validate(manifest["structure"])
                self.assertEqual(side["manifestSha256"], digest(path))
                self.assertEqual(side["format"], manifest["structure"]["format"])
                for key in ("booleanValue", "absentReason", "collectionPresent", "empty", "parentId", "clinicalId"):
                    altered = deepcopy(side)
                    altered["rows"][0][key] = True
                    self.assertFalse(context.is_valid(altered))
                for index, change in ((0, 0), (1, -1), (1, 16)):
                    altered = deepcopy(manifest)
                    altered["branch"]["markers"][index]["reasonIndex"] = change
                    self.assertFalse(shape.is_valid(altered))
                del manifest["branch"]["markers"][1]["reasonIndex"]
                self.assertFalse(shape.is_valid(manifest))

    def test_absence_execution_evidence(self):
        execution = load(EXAMPLES / "absence-execution/family-history.json")
        self.validators["absence-execution"].validate(execution)
        for fmt in ("opt", "sdc"):
            with self.subTest(format=fmt):
                manifest = load(EXAMPLES / f"absence-manifests/{fmt}.json")
                context = load(EXAMPLES / f"absence-contexts/{fmt}.json")
                self.assertEqual(execution["definitionSha256"], manifest["definitionSha256"])
                self.assertEqual(execution["sampleSha256"], context["sampleSha256"])
                patients = [row["context"]["subjectId"] for row in context["rows"]
                            if row.get("context", {}).get("subjectRole") == "patient"]
                self.assertEqual(patients, [execution["indexSubjectId"]])
                self.assertFalse(self.validators["absence-context"].is_valid(execution))
                self.assertFalse(self.validators["absence-execution"].is_valid(context))

    def test_absence_execution_boundaries(self):
        execution = load(EXAMPLES / "absence-execution/family-history.json")
        contract = self.validators["absence-execution"]
        for key in execution:
            with self.subTest(missing=key):
                self.assertFalse(contract.is_valid({k: v for k, v in execution.items() if k != key}))
        self.rejects("absence-execution", execution, [
            ("/schemaVersion", "0.1.0"), ("/policy", "absence-sample/1.0.0"),
            ("/definitionSha256", "A" * 64), ("/sampleSha256", "0" * 63),
            ("/indexSubjectId", "Patient/index"), ("/indexSubjectId", "i" * 49),
            ("/composerName", "Recorder"), ("/composerName", "Synthetic "),
            ("/composerName", "Synthetic " + "x" * 81), ("/composerName", "Synthetic recorder\n"),
            ("/language", "nb"), ("/territory", "GB"), ("/rmVersion", "1.0.4"),
            ("/encoding", "UTF-16"), ("/subjectRole", "PARTY_RELATED"),
            ("/category", "persistent"), ("/categoryCode", "431"),
            ("/setting", "primary care"), ("/settingCode", "228"),
            ("/subject", "Patient/synthetic-1"), ("/authored", execution["startTime"]),
            ("/status", "completed"), ("/booleanValue", False), ("/rows", []),
            ("/startTime", "2026-02-29T12:00:00Z"), ("/startTime", "2026-04-31T12:00:00Z"),
            ("/startTime", "2026-01-01T12:00:00"), ("/startTime", "2026-01-01T12:00:00.1Z"),
            ("/startTime", "2026-01-01T12:00:00-00:00"), ("/startTime", "2026-01-01T12:00:00+14:01"),
        ])
        for offset in ("Z", "+14:00", "-14:00"):
            contract.validate({**execution, "indexSubjectId": "i" * 48, "composerName": "Synthetic " + "x" * 80,
                               "startTime": "2000-02-29T23:59:59" + offset})

    def test_scoped_mapping_contracts(self):
        contract = self.validators["scoped-manifest"]
        for fmt, suffix in (("opt", "opt"), ("sdc", "json")):
            with self.subTest(fmt=fmt):
                record = load(EXAMPLES / "scoped-manifests" / f"independent-{fmt}.json")
                contract.validate(record)
                self.assertEqual(record["nativeSha256"], digest(EXAMPLES / "scoped-inputs" / f"independent.{suffix}"))
                for extra in ({"origin": "projection"}, {"model": {}}, {"nativeSha256": "0" * 65},
                              {"policy": "scoped-review/2.0.0"}, {"links": []}, {"format": "r5"}):
                    self.assertFalse(contract.is_valid({**record, **extra}))
                record["links"][0]["valueType"] = "boolean"
                self.assertFalse(contract.is_valid(record))

    def test_examples_and_local_evidence(self):
        registry = load(REGISTRY)
        self.validators["mapping-registry"].validate(registry)
        for name in MODELS:
            with self.subTest(model=name):
                model = load(EXAMPLES / "canonical" / f"{name}.json")
                self.validators["canonical-model"].validate(model)
                # Filenames come from this test's manifest, never from model metadata.
                source_path = EXAMPLES / "canonical/evidence" / f"{name}.json"
                source = load(source_path)
                self.assertEqual(len(model["sources"]), 1)
                entry = model["sources"][0]
                self.assertEqual(entry["sha256"], digest(source_path))
                for ref in objects(model):
                    if "pointer" not in ref:
                        continue
                    self.assertEqual(ref["sourceId"], entry["id"])
                    self.assertEqual(ref["syntax"], "json-pointer")
                    pointer = ref["pointer"]
                    self.assertTrue(pointer == "" or pointer.startswith("/"))
                    at(source, pointer.split("/")[1:])
                for construct in model["constructs"]:
                    payload = construct["payload"]
                    self.assertEqual(construct["sha256"], hashlib.sha256(payload.encode("utf8")).hexdigest())
                    pointer = construct["sourceRefs"][0]["pointer"]
                    self.assertEqual(payload, at(source, pointer.split("/")[1:]))
                if "registry" in model:
                    self.assertEqual(model["registry"], {"id": registry["id"], "version": registry["version"],
                                                         "sha256": digest(REGISTRY)})

    def test_reports_and_locks(self):
        for name, model in REPORTS.items():
            with self.subTest(report=name):
                report = load(EXAMPLES / "reports" / f"{name}.json")
                self.validators["conversion-report"].validate(report)
                self.assertEqual(report["modelSha256"], digest(EXAMPLES / "canonical" / f"{model}.json"))
                self.assertEqual(report["registrySha256"], digest(REGISTRY))

    def rejects(self, contract, source, mutations):
        validator = self.validators[contract]
        validator.validate(source)
        for pointer, replacement in mutations:
            with self.subTest(contract=contract, pointer=pointer, value=replacement):
                changed = deepcopy(source)
                parts = pointer.split("/")[1:]
                at(changed, parts[:-1])[parts[-1]] = replacement
                self.assertFalse(validator.is_valid(changed))

    def test_invalid_model_shapes(self):
        self.rejects("canonical-model", load(EXAMPLES / "canonical/questionnaire.json"), [
            ("/expressions/0/executable", True),
            ("/expressions/0/invoke", True),
        ])
        self.rejects("canonical-model", load(EXAMPLES / "canonical/temperature.json"), [
            ("/schemaVersion", "1.0.0"),
            ("/metadata/unknown", False),
            ("/sources/0/sha256", "a" * 64 + "\n"),
            ("/id", "id\n"),
            ("/clinical/nodes/2/existence/max", 2),
            ("/clinical/nodes/2/cardinality/ordered", 1),
            ("/clinical/nodes/5/quantity/units/0/range/min/value", 10),
            ("/clinical/nodes/5/quantity/units/0/range/min/value", "1e0"),
            ("/clinical/nodes/5/quantity/units/0/range/min/value", "1.0\n"),
            ("/clinical/nodes/4/semantics/terms/0/scope", "system"),
            ("/clinical/nodes/4/semantics/terms/0/status", "verified"),
            ("/form/items/0/answerType", "quantity"),
        ])

    def test_authoring_shapes(self):
        validator = self.validators["authoring-model"]
        for name in ("symptom-history", "episode-review", "paired-measurements", "clinical-only"):
            model = load(EXAMPLES / f"authoring/{name}.json")
            validator.validate(model)
            self.assertFalse(self.validators["canonical-model"].is_valid(model))
        self.rejects("authoring-model", load(EXAMPLES / "authoring/episode-review.json"), [
            ("/schemaVersion", "0.1.0"), ("/clinical/1/rmClass", "ELEMENT"),
            ("/clinical/1/occurs/min", -1), ("/clinical/1/occurs/max", False),
            ("/clinical/1/valueType", "quantity"), ("/presentation/1/linkId", "rest"),
            ("/rules/0/expected", "false"), ("/rules/0/kind", "execute"),
            ("/bindings/0/approved", True), ("/status", "active"),
        ])

    def test_scoped_definitions_and_synthetic_samples(self):
        definition = self.validators["clinical-model"]
        sample = self.validators["clinical-sample"]
        for name in ("family-history", "episode-review", "paired-measurements"):
            with self.subTest(name=name):
                m = load(EXAMPLES / f"clinical-models/{name}.json")
                s = load(EXAMPLES / f"clinical-samples/{name}.json")
                definition.validate(m)
                sample.validate(s)
                self.assertEqual((m["id"], m["version"]), (s["modelId"], s["modelVersion"]))
                self.assertFalse(self.validators["authoring-model"].is_valid(m))
                self.assertFalse(definition.is_valid(s))
                self.assertFalse(sample.is_valid(m))
        self.assertFalse(definition.is_valid(load(EXAMPLES / "authoring/paired-measurements.json")))
        self.rejects("clinical-model", load(EXAMPLES / "clinical-models/paired-measurements.json"), [
            ("/schemaVersion", "0.2.0"), ("/clinical/0/scope/effective/zone", "guess"),
            ("/clinical/0/scope/requires", ["state", "state"]), ("/clinical/1/scopeId", "x\n"),
            ("/clinical/1/absence/reasons", []), ("/clinical/1/absence/allowEmpty", 0),
            ("/clinical/1/units/0/precisionMode", "round"), ("/clinical/1/subject", "unspecified"),
            ("/clinical/1/units/0/upper/value", "1,75"), ("/clinical/1/units/0/version", ""),
        ])
        self.rejects("clinical-sample", load(EXAMPLES / "clinical-samples/paired-measurements.json"), [
            ("/clinicalSha256", "a"*63), ("/occurrences/0/context/effective/authored", "2024"),
            ("/occurrences/1/quantity/magnitude", 1), ("/occurrences/1/quantity/magnitude", "1e3"),
            ("/occurrences/3/quantity/magnitude", "72,5"), ("/occurrences/5/empty", False),
            ("/occurrences/5/absentReason/code", None), ("/occurrences/5/default", False),
        ])
        self.rejects("clinical-sample", load(EXAMPLES / "clinical-samples/episode-review.json"), [
            ("/occurrences/1/booleanValue", None), ("/occurrences/2/countValue", 2**31),
            ("/occurrences/1/booleanValue", "false"), ("/occurrences/3/empty", 1),
        ])

    def test_invalid_registry_shapes(self):
        self.rejects("mapping-registry", load(REGISTRY), [
            ("/rules/0/approval/status", "approved"),
            ("/rules/0/preconditions", True),
            ("/rules/0/approval", {"status": "approved", "reviewer": "test-only",
                                   "reviewedAt": "2026-12-18", "evidence": ["test-only"]}),
            ("/rules/0/approval", {"status": "approved", "reviewer": "\u00a0\u3000\ufeff",
                                   "reviewedAt": "2026-12-18", "evidence": ["test-only"], "rationale": "test-only"}),
            ("/rules/0/classification", "equivalent"),
            ("/rules/0/evidence", []),
        ])

    def test_invalid_report_shapes(self):
        self.rejects("conversion-report", load(EXAMPLES / "reports/temperature-strict.json"), [
            ("/status", "accepted"),
            ("/coverage/semantic/covered", 1),
            ("/coverage/semantic/status", "assessed"),
            ("/validation", [{"scope": "syntax", "tool": "test-only", "version": "1",
                              "status": "passed", "evidence": []}]),
        ])


if __name__ == "__main__":
    unittest.main()
