"""Offline CLI checks against the exact synthetic sources, reviews and HL7 test controls."""
from hashlib import sha256
import json
from pathlib import Path
import runpy
from tempfile import TemporaryDirectory
import unittest

from jsonschema import Draft202012Validator
from referencing import Registry

if __package__:
    from .local_bridge import ROOT, command
else:
    from local_bridge import ROOT, command

EX = ROOT / "examples/semantic"
DEMO = [ROOT / "mappings/openehr/reuse-demo-questionnaire.json", EX / "catalog.json",
        EX / "concept-map.json", ROOT / "examples/poc/template.json"]
RULES = ROOT / "mappings/openehr/semantic-equipment-test.json"
REVIEW = EX / "fixture-review.json"
PIN = "55708127de014bb4399a4e30cb0f75eb4f697757e06788fff95e249cadd2c12e"
MAPPING_PIN = "45b6d8acd2a72c4b22185da5371e0b52e9c77da329b716655acf12939ee4b0b7"


def load(path):
    return json.loads(path.read_bytes())


def digest(data):
    return sha256(data).hexdigest()


def compact(value):
    return json.dumps(value, ensure_ascii=False, separators=(",", ":")).encode()


def validator(name):
    schema = load(ROOT / f"schemas/semantic-{name}.schema.json")
    Draft202012Validator.check_schema(schema)
    return Draft202012Validator(schema, registry=Registry())


class Workflow(unittest.TestCase):
    def test_contracts(self):
        cat = validator("catalog")
        for path in [EX / "catalog.json", EX / "history/catalog.json", EX / "temperature-catalog.json"]:
            doc = load(path)
            cat.validate(doc)
            self.assertFalse(cat.is_valid({**doc, "clinicalApproval": True}))
            doc["templates"][0]["bindings"][0]["path"] = ""
            self.assertFalse(cat.is_valid(doc))
        decisions = validator("review")
        decisions.validate(load(REVIEW))
        self.assertFalse(decisions.is_valid({**load(REVIEW), "scope": "clinical"}))
        draft = json.loads(command("semantic-draft", *DEMO))
        self.assertFalse(decisions.is_valid(draft))
        self.assertEqual(draft["discoveryId"], load(REVIEW)["discoveryId"])
        self.assertEqual([d["status"] for d in draft["decisions"]], ["pending", "pending"])
        schema = validator("discovery")
        result = json.loads(command("semantic-discover", *DEMO))
        schema.validate(result)
        self.assertFalse(schema.is_valid({**result, "clinicalApproval": True}))
        result["candidates"][0]["terminology"]["kind"] = "related"
        self.assertFalse(schema.is_valid(result))

    def test_review_and_legacy_consumer(self):
        self.assertEqual(digest(REVIEW.read_bytes()), PIN)
        raw = command("semantic-export", REVIEW, PIN, *DEMO)
        self.assertEqual(digest(raw), MAPPING_PIN)
        self.assertEqual(raw, RULES.read_bytes())
        receipt = json.loads(command("semantic-review", REVIEW, PIN, *DEMO))
        self.assertEqual(receipt["mapping"], load(RULES))
        self.assertEqual(receipt["mappingSha256"], MAPPING_PIN)
        self.assertEqual(receipt["status"], "verified")
        self.assertFalse(receipt["clinicalApproval"])
        replay = json.loads(command("semantic-verify", RULES, REVIEW, PIN, *DEMO))
        self.assertEqual(replay, {"replayVerified": True, "clinicalApproval": False,
                                  "mappingSha256": MAPPING_PIN})
        # No catalog, advisory provider, review engine or ConceptMap needed by the older reader.
        ordinary = json.loads(command("reuse", DEMO[0], DEMO[3], RULES, MAPPING_PIN))
        self.assertEqual(ordinary, receipt["reuse"])
        self.assertEqual(len(ordinary["matches"]), 2)
        self.assertEqual(ordinary["status"], "review")

    def test_rejected_or_changed(self):
        with TemporaryDirectory() as name:
            path = Path(name) / "changed.json"
            path.write_bytes(RULES.read_bytes() + b"\n")
            self.assertEqual(json.loads(command("semantic-verify", path, REVIEW, PIN, *DEMO,
                                                expected=3))["code"], "RULE_REPLAY_MISMATCH")
            record = load(REVIEW)
            record["decisions"][0]["status"] = "rejected"
            path.write_bytes(compact(record))
            self.assertEqual(json.loads(command("semantic-review", path, PIN, *DEMO,
                                                expected=3))["code"], "UNTRUSTED_REVIEW")
            changed_pin = digest(path.read_bytes())
            rejection = json.loads(command("semantic-review", path, changed_pin, *DEMO, expected=3))
            self.assertEqual(rejection["blockers"], ["UNRESOLVED_FORM"])
            self.assertNotIn("mapping", rejection)
            self.assertEqual(json.loads(command("semantic-export", path, changed_pin, *DEMO,
                                                expected=3))["code"], "REVIEW_BLOCKED")

    def test_same_words_different_context(self):
        h = EX / "history"
        inputs = [h / "questionnaire.json", h / "catalog.json", "-", h / "family.json", h / "personal.json"]
        self.assertEqual(command("semantic-explain", *inputs), (h / "review.md").read_bytes())
        self.assertEqual(command("semantic-explain", *DEMO), (EX / "review.md").read_bytes())
        data = json.loads(command("semantic-discover", *inputs))
        chosen, held = data["candidates"]
        self.assertEqual(chosen["lexicalScore"], held["lexicalScore"])
        self.assertEqual(chosen["templateSha256"], digest((h / "personal.json").read_bytes()))
        self.assertEqual(held["templateSha256"], digest((h / "family.json").read_bytes()))
        self.assertTrue(chosen["eligible"])
        self.assertFalse(held["eligible"])

    def test_optional_advice_stays_separate(self):
        reply = EX / "advice-response.json"
        self.assertEqual(command("semantic-sample", *DEMO), reply.read_bytes())
        result = command("semantic-assess", reply, *DEMO)
        self.assertEqual(result, command("semantic-simulate", *DEMO))
        self.assertTrue(all(row["approval"] == "human-review-required"
                            for row in json.loads(result)["suggestions"]))
        self.assertEqual(json.loads(command("semantic-assess", reply, *DEMO[:2], "-", DEMO[3],
                                            expected=3))["code"], "ADVICE_INVALID_RESPONSE")
        self.assertEqual(json.loads(command("semantic-review", reply, digest(reply.read_bytes()), *DEMO,
                                            expected=3))["code"], "INVALID_REVIEW")

    def test_same_bytes_as_independent_hl7_probes(self):
        h = ROOT / "validation/semantic/fhir"
        records = {r["case"]: r for r in load(h / "evidence.json")["cases"]}
        with TemporaryDirectory() as name:
            root = Path(name)
            runpy.run_path(str(h / "check.py"))["stage"](root)
            for case, count in [("changed-equivalence", 1), ("wrong-source-version", 0)]:
                probe = root / f"{case}.json"
                self.assertEqual(digest(probe.read_bytes()), records[case]["validatedBytesSha256"])
                self.assertEqual(records[case]["kind"], "limit-probe")
                self.assertTrue(records[case]["matchedExpectation"])
                evidence = json.loads(command("semantic-discover", *DEMO[:2], probe, DEMO[3]))
                self.assertEqual(evidence["status"], "unresolved")
                self.assertEqual(evidence["coverage"]["withCodeAndStructureEvidence"], count)
                self.assertEqual(json.loads(command("semantic-review", REVIEW, PIN, *DEMO[:2], probe,
                                                    DEMO[3], expected=3))["code"], "STALE_REVIEW")

    def test_local_file_safety_and_redaction(self):
        with TemporaryDirectory() as name:
            invalid = Path(name) / "SYNTHETIC-MARKER"
            invalid.write_bytes(b'{"resourceType":"Questionnaire","id":"SYNTHETIC-MARKER","id":"duplicate"}')
            alias = Path(name) / "alias"
            alias.symlink_to(DEMO[0])
            for path in [invalid, alias]:
                body = command("semantic-discover", path, *DEMO[1:], expected=3)
                self.assertEqual(json.loads(body), {"status": "blocked", "code": "SEMANTIC_INVALID_INPUT"})


if __name__ == "__main__":
    unittest.main()
