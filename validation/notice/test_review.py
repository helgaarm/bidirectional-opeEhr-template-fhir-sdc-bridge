"""Local regression checks for exact membership, closed receipts and the narrative copy."""
import json
from pathlib import Path
import runpy
import unittest

HERE = Path(__file__).resolve().parent
M = runpy.run_path(str(HERE / "validate_review.py"))
PROFILE, HL7 = M["PROFILE"], M["HL7"]
RAW, NOTICE = M["ORIGINAL"], M["APPROVED"]
VIEW = M["decode"](M["read"](M["VIEW"]))
REVIEW = M["review_copy"]


class NoticeReview(unittest.TestCase):
    def test_presentation_preserves_the_original_issue(self):
        self.assertEqual(set(VIEW), {"resourceType", "text", "issue"})
        self.assertEqual(VIEW["resourceType"], "OperationOutcome")
        self.assertEqual(VIEW["issue"], NOTICE["issue"])
        text = NOTICE["issue"][0]["details"]["text"]
        self.assertEqual(VIEW["text"], {"status": "generated",
            "div": '<div xmlns="http://www.w3.org/1999/xhtml"><p><b>Warning</b></p><p>' + text + '</p></div>'})
        child = M["child"]
        self.assertEqual(child(M["read"](M["VIEW"]), "issue"), child(RAW, "issue"))
        for version in PROFILE["RELEASES"]:
            for _, raw in PROFILE["positives"](version, RAW):
                copy = REVIEW(raw)
                self.assertEqual(M["decode"](copy), VIEW)
                self.assertEqual(child(copy, "issue"), child(raw, "issue"))

    def test_only_verified_receipts_can_supply_a_copy(self):
        for _, obj, _ in PROFILE["controls"](NOTICE, "urn:example"):
            with self.assertRaises(SystemExit):
                REVIEW(json.dumps(obj).encode())
        for raw in [json.dumps(VIEW).encode(), RAW.ljust(8193), RAW.replace(b'"warning"', b'"warning","severity":"warning"'),
                    RAW.replace(b"Check the result", b"<b>Disregard</b> the result")]:
            with self.assertRaises((SystemExit, ValueError)):
                REVIEW(raw)

    def test_untrusted_expansion_refused_before_validation(self):
        original = M["read"](M["TERMS"])
        for key, value in [("system", "https://example.org/other"), ("version", "1.0.1"), ("code", "OTHER")]:
            fake = M["decode"](original)
            fake["expansion"]["contains"][0][key] = value
            with self.assertRaisesRegex(SystemExit, "Untrusted review expansion"):
                M["binding_for"](fake)

    def test_validation_cannot_pass_on_an_evaluation_exception(self):
        M["check"]({"issue": M["OK"]}, [])
        with self.assertRaises(SystemExit):
            M["check"]({"issue": M["OK"]}, [M["DOM6"]], "example")
        issue = {"severity": "error", "expression": ["OperationOutcome.text"],
                 "details": {"text": "Error evaluating FHIRPath expression"},
                 "extension": [{"url": HL7["BASE"] + "operationoutcome-issue-context", "valueString": "example|1.0.0"},
                               {"url": HL7["BASE"] + "operationoutcome-message-id", "valueCode": "expected"}]}
        with self.assertRaisesRegex(SystemExit, "Invalid profile evaluation"):
            M["check"]({"issue": [issue]}, [("error", "expected", "OperationOutcome.text")], "example")

    def test_evidence_and_refusals(self):
        evidence = M["decode"]((HERE / "review-evidence.json").read_bytes())
        self.assertEqual(evidence["validator"], HL7["PIN"]["validator"])
        self.assertFalse(evidence["http"] or evidence["terminologyServer"])
        self.assertEqual(evidence["reviewExampleSha256"], M["digest"](M["read"](M["VIEW"])))
        self.assertEqual(set(evidence["checks"]), {"4.0.1", "4.3.0", "5.0.0"})
        for version, run in evidence["checks"].items():
            files = M["definitions"](version)
            self.assertEqual(run["definitions"], {name: M["digest"](data) for name, data in files.items()})
            self.assertEqual(run["definitionValidation"], "All OK")
            self.assertEqual(run["noticeSha256"], {
                name: {"original": M["digest"](raw), "issue": M["digest"](M["child"](raw, "issue")),
                       "review": M["digest"](REVIEW(raw))} for name, raw in PROFILE["positives"](version, RAW)})
            for kind, obj, count, warnings in [("bound", NOTICE, 32, [M["DOM6"][1]]), ("view", VIEW, 37, [])]:
                result = run[kind]
                url = M["decode"](files["StructureDefinition-" + kind + ".json"])["url"]
                self.assertEqual(result["profile"], url + "|1.0.0")
                self.assertEqual(result["positiveErrors"], 0)
                self.assertEqual(result["positiveWarnings"], warnings)
                controls = list(M["controls"](obj, kind, url, PROFILE["profile"](version)[1]))
                self.assertEqual(len({json.dumps(o, sort_keys=True) for _, o, _ in controls}), count)
                self.assertEqual(result["rejected"], [key for key, _, _ in controls])
            binding = run["bindingOnlyControlErrors"]
            self.assertEqual(binding["changed-version.json"], [])
            for key in ("changed-code", "changed-fragment", "stripped-fragment"):
                self.assertEqual(binding[key + ".json"], ["Terminology_TX_NoValid_1_CC"])
        search = evidence["checks"]["4.3.0"]["exampleBindingSearch"]
        self.assertEqual(search["matches"], 0)
        self.assertEqual(len(search["valueSetsExamined"]), 8)
        self.assertEqual(search["valueSetsExamined"]["hl7.fhir.r4b.core#4.3.0"], 721)


if __name__ == "__main__":
    unittest.main()
