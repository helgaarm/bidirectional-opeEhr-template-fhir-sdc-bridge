"""Check the family-history oracle and validator outcomes without running external tools."""
from pathlib import Path
import runpy
import unittest

V = runpy.run_path(str(Path(__file__).with_name("validate_absence.py")))


class AbsenceValidation(unittest.TestCase):
    def setUp(self):
        self.model, self.sample = (V["decode"](V["read"](V["ROOT"] / "examples" / folder / "family-history.json"))
                                   for folder in ("clinical-models", "clinical-samples"))
        self.structure, self.wanted = V["expected"](self.model, self.sample)

    def test_original_parent_and_reason_are_indispensable(self):
        statement = self.sample["occurrences"][3]
        statement["parentId"] = self.sample["occurrences"][4]["id"]
        with self.assertRaisesRegex(ValueError, "sample"):
            V["expected"](self.model, self.sample)
        statement["parentId"] = self.sample["occurrences"][2]["id"]
        statement["absentReason"]["version"] = "other"
        with self.assertRaisesRegex(ValueError, "sample"):
            V["expected"](self.model, self.sample)

    def test_false_answer_is_valid_but_false_marker_and_numeric_zero_fail(self):
        check = V["check_answers"]
        personal, reason, absent = [[v] for v in self.wanted]
        self.assertEqual(personal, [("personal", False)])
        check([personal, reason, absent], self.wanted)
        for case, code in (([personal, [("bridge-reason-1", False)], absent], "false-marker"),
                           ([[("personal", 0)], reason, absent], "answer-type"),
                           ([personal, absent, reason], "occurrence-order"),
                           ([personal, reason + absent, []], "branch-count"),
                           ([personal, [("related", True)], absent], "occurrence-order")):
            with self.assertRaisesRegex(ValueError, code):
                check(case, self.wanted)

    def test_xml_guard_precedes_typed_readback(self):
        for case in (b"<!DOCTYPE items><items/>", b"<items/>\0", b" " * 65537):
            with self.assertRaisesRegex(ValueError, "unsafe-xml"):
                V["item_tree"](self.structure, case)

    def test_only_exact_linked_outcome_is_accepted(self):
        def observe(location, copies=1):
            base = V["SD"]
            outcome = {"resourceType": "OperationOutcome", "extension": [
                {"url": base + "operationoutcome-file", "valueString": "empty-group.json"}],
                "issue": [{"severity": severity, "expression": [path], "extension": [
                    {"url": base + "operationoutcome-message-id", "valueCode": code}]}
                    for severity, code, path in (
                        ("warning", "TERMINOLOGY_TX_WARNING", "QuestionnaireResponse.language"),
                        ("warning", base + "DomainResource#dom-6", "QuestionnaireResponse"),
                        ("error", "QUESTIONNAIRE_QR_ITEM_GROUP_REQUIRED", location))]}
            bundle = {"resourceType": "Bundle", "type": "collection", "entry": [{"resource": outcome}] * copies}
            return V["collect"](bundle, ["empty-group"])

        path = "QuestionnaireResponse.item[0].item[1]"
        self.assertEqual(len(observe(path)["empty-group"]), 3)
        for location, copies in ((path, 2), (path, 0), (path.replace("[1]", "[2]"), 1)):
            with self.assertRaises((ValueError, KeyError)):
                observe(location, copies)


if __name__ == "__main__":
    unittest.main()
