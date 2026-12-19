"""Independent scenarios used to assess synthetic family choice exports."""
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import verify_interview as interview
from verify import ROOT
from validate import decode, read


class InterviewScenarios(unittest.TestCase):
    def setUp(self):
        self.subjects = decode(read(ROOT / "examples/clinical-samples/family-history.json"))
        self.form = {"url": "https://example.org/test", "version": "1"}
        self.header = {"content": [{"data": {"items": [{}]}}]}

    def expected(self, order):
        return interview.expected(order, self.subjects, self.form, self.header)

    def test_coverage(self):
        choices = {key: set() for key in "abc"}
        for order in interview.CASES:
            for relative in interview.selections(order)["relatives"]:
                choices[relative["id"]].add(relative["choice"])
        for states in choices.values():
            self.assertEqual(states, {"yes", "no", "withheld", "absent"})
        self.assertEqual(interview.selections("abc"), decode(read(ROOT / "examples/family-interview/choices.json")))

    def test_baseline_and_intact_reorder(self):
        self.assertEqual(self.expected("ab")["sample"], self.subjects)
        events = interview.review.by_event
        forward, backward = (self.expected(key)["sample"] for key in ("abc", "cba"))
        self.assertNotEqual(forward, backward)
        self.assertEqual(events(forward), events(backward))
        backward["occurrences"][3]["booleanValue"] = True
        self.assertNotEqual(events(forward), events(backward))

    def test_event_identity_independent_of_native_answer(self):
        bundle = self.expected("bca")
        rows = bundle["sample"]["occurrences"]
        self.assertIs(rows[1]["booleanValue"], True)
        self.assertEqual([r["id"] for r in rows[2:]], ["family-b", "answer-b", "family-c", "answer-c", "family-a"])
        self.assertIs(rows[3]["booleanValue"], False)
        self.assertEqual(rows[5]["absentReason"], {"system": "urn:example:synthetic-absence",
                                                  "code": "withheld", "version": "1"})
        self.assertIs(rows[6]["collectionPresent"], False)
        qr = bundle["response"]
        items = interview.fixture.relatives("sdc", qr)
        self.assertEqual([f["item"][0]["linkId"] for f in items], ["related", "bridge-reason-1", "bridge-absent"])
        clusters = interview.fixture.relatives("opt", bundle["composition"])
        self.assertEqual([g["items"][0]["archetype_node_id"] for g in clusters], ["at0005", "at0007", "at0006"])
        for group, item, wanted in zip(clusters, items, (False, True, True), strict=True):
            self.assertIs(item["item"][0]["answer"][0]["valueBoolean"], wanted)
            self.assertIs(group["items"][0]["value"]["value"], wanted)
        for i, (day, phrase) in enumerate([("2023-06-01", "No"), ("2025-06-12", "Answer withheld"),
                                            ("2024-05-01", "Details absent")], 1):
            self.assertIn(f"Relative entry {i}. Historical event on {day}. Prior symptom reported? {phrase}.",
                          qr["text"]["div"])


if __name__ == "__main__":
    unittest.main()
