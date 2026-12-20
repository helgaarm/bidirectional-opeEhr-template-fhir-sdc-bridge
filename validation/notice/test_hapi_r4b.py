"""Offline checks for the bounded HAPI trial. Do not submit fixtures to a public service."""
from pathlib import Path
import runpy
import unittest
from unittest.mock import patch

H = runpy.run_path(str(Path(__file__).with_name("hapi_r4b.py")))
SAVED = H["decode"](H["read"](H["PROOF"]))
CODING = SAVED["coding"]


class HapiR4B(unittest.TestCase):
    def test_approved_inputs_only(self):
        with patch("socket.socket", side_effect=AssertionError("Network access")):
            items = H["requests"]()
        self.assertEqual(set(items), set(SAVED["checks"]))
        for name, previous in H["PUBLIC"]["checked_requests"]().items():
            self.assertEqual(items[name], previous)
        for name, data in items.items():
            self.assertEqual(H["digest"](data), SAVED["checks"][name]["requestSha256"])
        fields = {name: H["decode"](data)["parameter"] for name, data in items.items()}
        self.assertEqual(fields["barelookup"], fields["lookup"][:1])
        self.assertEqual(fields["baremembership"], fields["membership"][:2])
        self.assertEqual(fields["setref"][-1], {"name": "coding", "valueCoding": CODING})
        self.assertEqual(fields["setref"][1]["valueString"], "1.0.0")

    def test_release_and_operation_boundaries(self):
        self.assertEqual(SAVED["fhirVersion"], "4.3.0")
        self.assertEqual(SAVED["software"], H["SERVER"])
        self.assertEqual(SAVED["coding"], H["PUBLIC"]["vocabulary"]()[0]["coding"][0])
        self.assertIs(SAVED["terminologyVerified"], False)
        for op in SAVED["operations"].values():
            self.assertFalse({"codeSystem", "valueSet", "tx-resource"}.intersection(op["inputs"]))
        for control, full in (("barelookup", "lookup"), ("baremembership", "membership"), ("setref", "reference")):
            self.assertEqual(SAVED["checks"][control]["responseSha256"], SAVED["checks"][full]["responseSha256"])

    def test_unknown_system_differs_from_invalid_code(self):
        ref = CODING["system"] + "|" + CODING["version"]
        message = "CodeSystem is unknown and can't be validated: " + ref + " for '" + ref + "#" + CODING["code"] + "'"
        result = {"name": "result", "valueBoolean": False}
        reason = {"name": "message", "valueString": message}
        body = {"resourceType": "Parameters", "parameter": [result, reason]}
        self.assertEqual(H["finding"]("reference", 200, body, CODING), {"result": False, "reason": "unknown-code-system"})
        for change in ([result, result], [dict(result, valueBoolean=0), reason], [result, dict(reason, valueString="Invalid code")],
                       [dict(result, valueBoolean=True), reason], [result, reason, result]):
            with self.assertRaises(SystemExit):
                H["finding"]("reference", 200, dict(body, parameter=change), CODING)

    def test_processing_failures_are_not_membership_decisions(self):
        for name, (status, identifier) in H["ERRORS"].items():
            body = {"resourceType": "OperationOutcome",
                    "issue": [{"severity": "error", "code": "processing", "diagnostics": identifier + ": test"}]}
            observed = H["finding"](name, status, body, CODING)
            self.assertNotIn("result", observed)
            self.assertEqual(observed["diagnosticId"], SAVED["checks"][name]["diagnosticId"])
            for wrong in (200, 429, 503):
                with self.assertRaises(SystemExit):
                    H["finding"](name, wrong, body, CODING)
            with self.assertRaises(SystemExit):
                H["finding"](name, status, dict(body, issue=body["issue"] * 2), CODING)


if __name__ == "__main__":
    unittest.main()
