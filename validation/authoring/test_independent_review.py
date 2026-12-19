"""Tamper with the reading keys themselves. No bridge, browser or external validator required."""
from copy import deepcopy
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import family_fixtures as f
import review_family as review
import validate_activity as activity
from validate import read, decode
from verify import ROOT, compact, digest


class FamilyIdentity(unittest.TestCase):
    def setUp(self):
        self.original = decode(read(ROOT / "examples/clinical-samples/family-history.json"))
        self.form = {"url": "https://example.org/test", "version": "1"}

    def sample(self, order):
        return f.declaration(order, self.original)

    def test_explicit_states_and_missing_child(self):
        self.assertEqual(self.sample("ab"), self.original)
        rows = self.sample("abc")["occurrences"]
        self.assertIs(rows[1]["booleanValue"], False)
        self.assertEqual(rows[3]["absentReason"], f.REASON)
        self.assertFalse(rows[4]["collectionPresent"])
        self.assertFalse(any(row.get("parentId") == "family-b" for row in rows))
        self.assertIs(rows[6]["booleanValue"], False)
        self.assertEqual(rows[6]["parentId"], "family-c")

    def test_unchanged_native_bytes_can_obscure_an_identity_error(self):
        acd, adc = self.sample("acd"), self.sample("adc")
        self.assertEqual(review.by_event(acd), review.by_event(adc))
        wrong = f.adverse("sdc", f.response("acd", self.form))["exchanged"]
        self.assertEqual(compact(wrong), compact(f.response("adc", self.form)))
        self.assertNotEqual(f.context("sdc", compact(wrong), b"fixture", acd),
                            f.context("sdc", compact(wrong), b"fixture", adc))
        changed = deepcopy(acd)
        for field in changed["occurrences"][-3::2]:
            field["booleanValue"] = not field["booleanValue"]
        self.assertNotEqual(review.by_event(changed), review.by_event(adc))

    def test_wrong_parent_missing_identity_and_ambiguous_role(self):
        for mutation in ("parent", "field", "respondent", "duplicate"):
            sample = self.sample("acd")
            rows = sample["occurrences"]
            if mutation == "parent":
                rows[3]["parentId"] = "family-c"
            elif mutation == "field":
                del rows[3]
            elif mutation == "respondent":
                rows[2]["context"]["respondent"] = "relative-a"
            else:
                rows[4]["context"] = deepcopy(rows[2]["context"])
            with self.subTest(mutation=mutation), self.assertRaises(ValueError):
                review.by_event(sample)

    def test_exact_reason_and_event_time_are_part_of_identity_comparison(self):
        original = self.sample("acd")
        for key, value in (("system", "urn:example:other"), ("version", "2"), ("code", "masked")):
            changed = deepcopy(original)
            changed["occurrences"][3]["absentReason"][key] = value
            self.assertNotEqual(review.by_event(original), review.by_event(changed))
        changed = deepcopy(original)
        changed["occurrences"][2]["context"]["effective"]["at"] = "2024-05-02"
        self.assertNotEqual(review.by_event(original), review.by_event(changed))

    def test_primitive_answer_and_item_are_distinct(self):
        base = f.response("acd", self.form)
        changed = f.adverse("sdc", base)
        ext = [{"url": f.DAR, "valueCode": "masked"}]
        expected = {"masked": {"answer": [{"_valueBoolean": {"extension": ext}}]},
                    "item-extension": {"extension": ext},
                    "answer-extension": {"answer": [{"extension": ext}]}}
        for name, value in expected.items():
            a, c, d = f.relatives("sdc", changed[name])
            self.assertEqual(c["item"], [{"linkId": "related", **value}])
            self.assertEqual([a, d], f.relatives("sdc", base)[::2])


class ActivityCopy(unittest.TestCase):
    def setUp(self):
        self.source = read(ROOT / "examples/scoped-inputs/independent.json")
        self.links = read(ROOT / "examples/scoped-manifests/independent-sdc.json")
        self.form = decode(self.source)
        self.form["text"] = {"status": "additional", "div": activity.DIV}

    def verify(self, target, changes=None):
        mapping = {**decode(self.links), "nativeSha256": digest(target), **(changes or {})}
        activity.compare(self.source, target, self.links, compact(mapping))

    def test_summary_and_rule_are_both_required(self):
        self.verify(compact(self.form))
        for name, data in activity.controls(compact(self.form)).items():
            with self.subTest(name=name), self.assertRaises(ValueError):
                self.verify(data)
        self.form["item"][0]["item"][1]["enableWhen"][0]["answerBoolean"] = 1
        with self.assertRaises(ValueError):
            self.verify(compact(self.form))

    def test_manifest_cannot_change_other_facts(self):
        with self.assertRaises(ValueError):
            self.verify(compact(self.form), {"context": ["subject"]})

    def test_existing_text_is_not_overwritten(self):
        self.source = compact(self.form)
        self.links = compact({**decode(self.links), "nativeSha256": digest(self.source)})
        with self.assertRaises(ValueError):
            self.verify(self.source)


if __name__ == "__main__":
    unittest.main()
