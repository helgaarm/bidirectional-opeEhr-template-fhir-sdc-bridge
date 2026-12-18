#!/usr/bin/env python3
"""Check synthetic reverse outputs, source preservation and independent evidence offline."""
from copy import deepcopy
from hashlib import sha256
from pathlib import Path
import runpy
import unittest

ROOT = Path(__file__).resolve().parents[1]
CHECKS = runpy.run_path(str(ROOT / "scripts/check-conversion-schema.py"))
validator, decode, compact_hash, at = (CHECKS[key] for key in ("validator", "decode", "compact_hash", "at"))
compare = runpy.run_path(str(ROOT / "scripts/roundtrip.py"))["compare"]
EX = ROOT / "examples/reverse"
EVIDENCE = ROOT / "docs/research/evidence"
MAP = ROOT / "mappings/openehr"
INPUTS = [EX / "inputs/medication-intake.json", EX / "inputs/intake-constraints.json",
          MAP / "reuse-demo-questionnaire.json", MAP / "reuse-temperature-questionnaire.json"]
CASES = {"intake": (0, 6, 6), "complex": (1, 12, 5), "strict": (1, 12, 0)}


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def fields(node, pointer=""):
    yield pointer, {key: value for key, value in node.items() if key != "item"}
    for i, child in enumerate(node.get("item", [])):
        yield from fields(child, f"{pointer}/item/{i}")


class ReverseEvidence(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.schema = validator("reverse-result")
        cls.model = validator("canonical-model")
        cls.examples = {key: decode((EX / f"generated-{key}.json").read_bytes()) for key in CASES}

    def test_envelope_and_identities(self):
        for name, (index, total, projected) in CASES.items():
            with self.subTest(name=name):
                result = self.examples[name]
                self.schema.validate(result)
                model, report = result["canonical"], result["report"]
                self.model.validate(model)
                self.assertEqual([report["source"]], model["sources"])
                self.assertEqual(digest(INPUTS[index]), report["source"]["sha256"])
                self.assertEqual(compact_hash(model), report["canonicalSha256"])
                self.assertEqual(digest(MAP / "r4-generic-storage.json"), report["mappingPolicy"]["sha256"])
                self.assertEqual(report["coverage"]["structural"],
                                 {"total": total, "projected": projected, "metadataOnly": total - projected})
                if projected:
                    opt = result["opt"]
                    self.assertEqual(opt["sha256"], sha256(opt["xml"].encode()).hexdigest())
                else:
                    self.assertNotIn("opt", result)
                    self.assertEqual(model["clinical"]["nodes"], [])
                    self.assertEqual(model["bindings"], [])

    def test_every_original_field_and_item(self):
        for name, (index, total, projected) in CASES.items():
            with self.subTest(name=name):
                source = dict(fields(decode(INPUTS[index].read_bytes())))
                result = self.examples[name]
                model = result["canonical"]
                fragments = {}
                for fragment in model["constructs"]:
                    pointer = fragment["sourceRefs"][0]["pointer"]
                    self.assertNotIn(pointer, fragments)
                    payload = fragment["payload"].encode()
                    self.assertEqual(sha256(payload).hexdigest(), fragment["sha256"])
                    fragments[pointer] = decode(payload)
                self.assertEqual(fragments, source)
                rows = result["manifest"]["items"]
                self.assertEqual([row["pointer"] for row in rows], list(source)[1:])
                self.assertEqual(len(rows), total)
                self.assertEqual(len({r["path"] for r in rows if "path" in r}), projected)
                self.assertEqual(len(model["bindings"]), projected)
                self.assertTrue(all(b["approval"]["status"] == "draft" for b in model["bindings"]))
                self.assertTrue(all(e["executable"] is False for e in model["expressions"]))
                losses = {(entry["pointer"], entry["code"]) for entry in result["report"]["losses"]}
                for row, item in zip(rows, model["form"]["items"], strict=True):
                    original = source[row["pointer"]]
                    self.assertEqual(row["formId"], item["id"])
                    self.assertEqual(row["linkId"], original["linkId"])
                    self.assertEqual(row["required"], original.get("required", False))
                    if row["disposition"] == "metadata-only":
                        code = "UNMAPPED_REQUIRED_ITEM" if row["required"] else "ITEM_NOT_EMITTED"
                        self.assertIn((row["pointer"], code), losses)

    def test_forbidden_claims_and_shapes(self):
        for pointer, value in [
            ("/report/status", "blocked"), ("/report/mode", "strict"), ("/opt/status", "active"),
            ("/report/conformanceClaims", ["sdc"]), ("/report/coverage/semantic/status", "equivalent"),
            ("/report/validation/status", "passed"), ("/report/source/version", "5.0.0"),
            ("/report/target/version", "2"), ("/manifest/items/0/classification", "exact"),
            ("/manifest/items/0/disposition", "metadata-only"), ("/report/losses", []),
            ("/manifest/items/0/path", ""), ("/opt/xml", "x" * 65537), ("/approved", True)
        ]:
            with self.subTest(pointer=pointer):
                bad = deepcopy(self.examples["intake"])
                parent, _, key = pointer.rpartition("/")
                at(bad, parent)[key] = value
                self.assertFalse(self.schema.is_valid(bad))
        bad = deepcopy(self.examples["strict"])
        bad["opt"] = self.examples["intake"]["opt"]
        self.assertFalse(self.schema.is_valid(bad))

    def test_non_executable_clinical_candidate(self):
        candidate = decode((MAP / "medication-review.json").read_bytes())
        self.assertFalse(candidate["executable"])
        self.assertEqual(candidate["status"], "proposed")
        ref = candidate["source"]
        self.assertEqual(ROOT / ref["path"], INPUTS[0])
        self.assertEqual(digest(INPUTS[0]), ref["sha256"])
        source = decode(INPUTS[0].read_bytes())
        self.assertEqual((source["url"], source["version"]), (ref["canonical"], ref["version"]))
        question = at(source, ref["pointer"])
        self.assertEqual([ref["coding"]], question["code"])
        for key in ("linkId", "type", "required", "repeats"):
            self.assertEqual(ref[key], question.get(key, False))
        self.assertNotIn(candidate["target"]["archetypeId"], self.examples["intake"]["opt"]["xml"])

    def test_evidence_chain(self):
        trips = decode((EVIDENCE / "model-roundtrips.json").read_bytes())["cases"]
        checks = decode((ROOT / "validation/reverse/evidence.json").read_bytes())
        self.assertFalse(checks["clinicalApproval"])
        self.assertEqual([c["case"] for c in trips], ["intake", "complex", "forward"])
        for trip, check in zip(trips, checks["cases"], strict=True):
            self.assertEqual(check["optSha256"], trip["optSha256"])
            self.assertEqual(check["wtSha256"], trip["sdkWebTemplateSha256"])
            self.assertFalse(trip["byteEqual"])
            self.assertEqual(trip["semanticEquivalence"], "unproven")
            name = trip["case"]
            if name == "forward":
                self.assertEqual(trip["returnedSha256"], check["wtSha256"])
                self.assertEqual(trip["sourceSha256"], digest(ROOT / "examples/poc/template.json"))
                continue
            adl = ROOT / "validation/archetype" / name
            evidence = decode(adl.with_suffix(".json").read_bytes())
            self.assertEqual(evidence["adlSha256"], digest(adl.with_suffix(".adls")))
            self.assertEqual(evidence["canonicalSha256"], self.examples[name]["report"]["canonicalSha256"])
            self.assertEqual(trip["sourceSha256"], self.examples[name]["report"]["source"]["sha256"])
            self.assertEqual(trip["optSha256"], self.examples[name]["opt"]["sha256"])
            for key in ("sourceSha256", "optSha256"):
                self.assertEqual(check[key], trip[key])
                self.assertEqual(evidence[key], trip[key])
        for prefix, expected in [("reverse", [digest(f) for f in INPUTS]),
                                 ("returned", [c["returnedSha256"] for c in trips[:2]])]:
            cases = decode((EVIDENCE / f"{prefix}-fhir-validation.json").read_bytes())["cases"]
            self.assertEqual(expected, [c["inputSha256"] for c in cases if "inputSha256" in c])
            self.assertTrue(all(c["matchedExpectation"] for c in cases))
            self.assertEqual({c["expectedError"] for c in cases if "expectedError" in c}, {"que-1", "que-2"})

    def test_comparison_detects_different_meanings_under_identical_labels(self):
        source = decode(INPUTS[1].read_bytes())
        left, right = (g["item"][0] for g in source["item"][1:3])
        self.assertEqual(left["text"], right["text"])
        self.assertNotEqual(left["code"], right["code"])
        links = {row["linkId"]: row["linkId"] for row in self.examples["complex"]["manifest"]["items"]}
        target = deepcopy(source)
        target["item"][1]["item"][0]["code"] = right["code"]
        target["item"][5]["extension"][0]["valueExpression"]["expression"] = "0"
        changes = compare(source, target, links, True)
        self.assertEqual(changes["differencesByDimension"], {"terminology": 1, "behaviour": 1})
        self.assertEqual(changes["aligned"], 12)
        links[left["linkId"]] = right["linkId"]
        with self.assertRaises(SystemExit):
            compare(source, target, links, True)


if __name__ == "__main__":
    unittest.main()
