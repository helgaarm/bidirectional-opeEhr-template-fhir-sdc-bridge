"""Evidence boundaries for offline language support and family-history summaries."""
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import validate_narrative as v


def outcome(*issues):
    return {"resourceType": "OperationOutcome", "issue": list(issues),
            "extension": [{"url": v.HL7["BASE"] + "operationoutcome-file", "valueString": "original.json"}]}


def bundle(*outcomes):
    return {"resourceType": "Bundle", "type": "collection", "entry": [{"resource": o} for o in outcomes]}


class LanguageFragment(unittest.TestCase):
    def setUp(self):
        self.system = {"url": v.SYSTEM, "content": "not-present", "version": "2.0.1", "caseSensitive": True}
        self.en = {"code": "en", "display": "English"}
        self.values = {"url": "http://hl7.org/fhir/ValueSet/languages", "version": "4.0.1",
                       "compose": {"include": [{"system": v.SYSTEM, "concept": [
                           {**self.en, "designation": [{}]}, {"code": "fr", "display": "French"}]}]}}
        self.registry = "%%\nType: language\nSubtag: en\nDescription: English\n"

    def test_one_explicit_fragment_only(self):
        fragment = v.decode(v.fragment(self.system, self.values, self.registry, "en"))
        self.assertEqual(fragment["content"], "fragment")
        self.assertNotEqual(fragment["version"], self.system["version"])
        self.assertEqual(fragment["concept"], [self.en])
        self.assertEqual(fragment["status"], "draft")
        self.assertIs(fragment["experimental"], True)

    def test_both_sources_must_agree_on_a_unique_undeprecated_code(self):
        for registry in ("", self.registry.replace("English", "Other"), self.registry * 2,
                         self.registry + "Deprecated: 2020-10-10\n", self.registry.replace("language", "region")):
            with self.assertRaises(ValueError):
                v.fragment(self.system, self.values, registry, "en")
        with self.assertRaises(ValueError):
            v.fragment(self.system, self.values, self.registry, "en-US")
        self.values["compose"]["include"][0]["concept"].append(self.en)
        with self.assertRaises(ValueError):
            v.fragment(self.system, self.values, self.registry, "en")

    def test_metadata_drift_is_not_an_invitation_to_override(self):
        for changed in ({"version": "new"}, {"url": "urn:example:other"}, {"content": "complete"},
                        {"caseSensitive": False}, {"concept": [self.en]}):
            with self.assertRaises(ValueError):
                v.fragment({**self.system, **changed}, self.values, self.registry, "en")


class Outcomes(unittest.TestCase):
    def test_only_one_complete_result_per_file(self):
        good = outcome(v.OK)
        expected = {"original": []}
        self.assertEqual(v.collect(bundle(good), expected), {"original": ["All OK"]})
        for bad in (bundle(), bundle(good, good), bundle(outcome()), bundle(outcome(v.OK, v.OK)),
                    bundle(outcome({**v.OK, "severity": "warning"})),
                    bundle(outcome({**v.OK, "details": {"text": "Other information"}}))):
            with self.assertRaises((ValueError, KeyError)):
                v.collect(bad, expected)

    def test_only_the_specific_language_diagnostic_counts(self):
        warning = {"severity": "warning", "expression": [v.QR + ".language"],
                   "extension": [{"url": v.HL7["BASE"] + "operationoutcome-message-id", "valueCode": v.BASE}],
                   "details": {"text": "Resolved system urn:ietf:bcp:47 (v2.0.1), but the definition "
                               "doesn't include any codes, so the code has not been validated"}}
        expected = {"original": [v.LANG]}
        valid = bundle(outcome(warning))
        self.assertEqual(v.collect(valid, expected)["original"][0]["id"], v.BASE)
        with self.assertRaises(ValueError):
            v.collect(valid, {"original": []})
        for changed in ({"severity": "error"}, {"expression": ["Questionnaire.language"]},
                        {"details": {"text": "Different problem"}}):
            with self.assertRaises(ValueError):
                v.collect(bundle(outcome({**warning, **changed})), expected)
        with self.assertRaises(ValueError):
            v.collect(bundle(outcome(warning, warning)), expected)

    def test_counterexample_changes_only_the_claim_about_withholding(self):
        plain = v.compact({"language": "en", "status": "in-progress", "item": [{"linkId": "test"}]})
        original = v.transfer.expected_response(plain, False)
        changed = v.transfer.misleading(original)
        self.assertNotEqual(v.digest(changed), v.digest(original))
        for data in (original, changed):
            structured = v.decode(data)
            text = structured.pop("text")
            self.assertEqual(v.compact(structured), plain)
            self.assertEqual(text["status"], "additional")
            self.assertIn("Details absent.", text["div"])
            self.assertIn("Relative entry 3. Historical event on 2025-06-12. Prior symptom reported? No.", text["div"])
        self.assertNotIn(b"Answer withheld.", changed)
        with self.assertRaises(ValueError):
            v.transfer.misleading(changed)


if __name__ == "__main__":
    unittest.main()
