"""Exercise the independent interview checks without Java or any external validator."""
from copy import deepcopy
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
import verify_independent_records as study
from verify import ROOT, compact, digest
from verify_scoped import canonical


class HandAuthoredRecords(unittest.TestCase):
    def setUp(self):
        model = study.decode(study.read(ROOT / "examples/clinical-models/family-history.json"))
        self.sample, execution = study.interview(model)
        self.execution = study.decode(execution)
        self.inputs = {"sdc": study.response(), "opt": study.composition()}
        self.form = {"url": "https://example.org/fhir/Questionnaire/bridge-absence-36527a723da9915493cce8ca",
                     "version": "1.0.0", "language": "en"}
        self.header = deepcopy(self.inputs["opt"])
        del self.header["content"][0]["data"]

    def compare(self, fmt, raw):
        study.match_interview(fmt, raw, self.sample, self.form, self.header)

    def test_equivalent_objects_preserve_all_ordered_answers(self):
        for fmt, obj in self.inputs.items():
            cases = study.variants(fmt, obj)
            self.assertEqual(len(set(cases.values())), 5)
            self.assertEqual(compact(study.decode(cases["whitespace"])), cases["exact"])
            self.assertNotEqual(compact(study.decode(cases["member-order"])), cases["exact"])
            for key in ("exact", "whitespace", "member-order"):
                with self.subTest(fmt=fmt, case=key):
                    self.compare(fmt, cases[key])
            for key in ("changed-answer", "other-patient"):
                with self.subTest(fmt=fmt, case=key), self.assertRaises(ValueError):
                    self.compare(fmt, cases[key])

    def test_never_ignore_foreign_identifiers(self):
        other = {fmt: study.decode(study.variants(fmt, obj)["other-patient"]) for fmt, obj in self.inputs.items()}
        qr = other["sdc"]
        self.assertEqual(qr["subject"]["identifier"]["value"], "patient-q")
        self.assertEqual(qr["source"], qr["subject"])
        self.assertNotEqual(qr["authored"], self.execution["startTime"])
        self.assertEqual(qr["item"], self.inputs["sdc"]["item"])
        evaluation = other["opt"]["content"][0]
        self.assertEqual(evaluation["subject"]["external_ref"]["id"]["value"], "patient-q")
        self.assertEqual(evaluation["data"], self.inputs["opt"]["content"][0]["data"])
        # The bare answers cannot distinguish either patient.
        self.assertEqual(self.execution["indexSubjectId"], "patient-p")

    def test_repetition_parent_type_order_and_identity_are_significant(self):
        for fmt, obj in self.inputs.items():
            for change in ("parent", "type", "order", "key"):
                data = deepcopy(obj)
                if fmt == "sdc":
                    items = data["item"][0]["item"]
                    field = items[1]["item"][0]
                    if change == "key":
                        field["linkId"] = "personal"
                    elif change == "type":
                        field["answer"][0]["valueBoolean"] = 0
                else:
                    items = data["content"][0]["data"]["items"][0]["items"]
                    field = items[1]["items"][0]
                    if change == "key":
                        field["archetype_node_id"] = "at0003"
                    elif change == "type":
                        field["value"]["value"] = 0
                if change == "order":
                    items[1], items[2] = items[2], items[1]
                if change == "parent":
                    self.sample["occurrences"][3]["parentId"] = "second"
                with self.subTest(fmt=fmt, change=change), self.assertRaises(ValueError):
                    self.compare(fmt, compact(data))
                self.sample["occurrences"][3]["parentId"] = "first"

    def test_execution_locks_the_separately_declared_context(self):
        rows = self.sample["occurrences"]
        scopes = [r["context"] for r in rows if "context" in r]
        self.assertEqual([s["respondent"] for s in scopes], ["patient-p"] * 3)
        self.assertEqual([s["subjectRole"] for s in scopes], ["patient", "relative", "relative"])
        self.assertEqual([s["effective"]["at"] for s in scopes[1:]], ["2025-03-20", "2022-12-19"])
        self.assertEqual(self.execution["sampleSha256"], digest(canonical(self.sample)))
        for prop, value in (("respondent", "relative-x"), ("eventId", "other"),
                            ("subjectRole", "patient"), ("effective", {"at": "2025-03-21"})):
            changed = deepcopy(self.sample)
            changed["occurrences"][2]["context"][prop] = value
            self.assertNotEqual(self.execution["sampleSha256"], digest(canonical(changed)))

    def test_unpinned_inputs_stop_before_any_submission(self):
        with TemporaryDirectory() as tmp, patch.object(study, "launcher") as launch:
            folder = Path(tmp)
            for name in ("family-history.json", "family-history.opt", "response.json", "items.xml", "composition.json"):
                (folder / name).write_bytes(b"{}")
            with self.assertRaisesRegex(ValueError, "fixture-digest"):
                study.evaluate(folder, folder)
            launch.assert_not_called()


if __name__ == "__main__":
    unittest.main()
