"""Fast failure controls for native outcome handling. No Java, Docker or network."""
from pathlib import Path
import runpy
import unittest

N = runpy.run_path(str(Path(__file__).with_name("clinical_validation.py")))
dump, parse = N["dump"], N["parse"]


class ClinicalValidation(unittest.TestCase):
    def test_link_and_control_have_separate_canonicals(self):
        url, version = N["PAIRED"].split("|")
        form = {"resourceType": "Questionnaire", "url": url, "version": version,
                "status": "draft", "item": [{"extension": []}]}
        response = {"resourceType": "QuestionnaireResponse", "status": "in-progress", "questionnaire": N["PAIRED"]}
        preview = {"resourceType": "Observation", "subject": {"reference": "Patient/synthetic-one"},
                   "performer": [{"reference": "Practitioner/observer"}]}
        observations = tuple(dump(dict(preview, identifier=[{"value": str(i)}])) for i in range(2))
        case = N["Case"](dump(form), dump(response), b"", b"", b"", b"", observations)
        self.assertTrue(N["check_link"](case))
        changed, linked, issues = N["minimum_control"](case)
        self.assertNotEqual(parse(changed)["url"], url)
        self.assertEqual(parse(linked)["questionnaire"], parse(changed)["url"] + "|" + version)
        self.assertEqual(parse(case.questionnaire)["item"][0]["extension"], [])
        self.assertEqual([i[2] for i in issues if i[0] == "error"],
                         [f"QuestionnaireResponse.item[{i}]" for i in range(3)])
        for change in ({"response": dump(dict(response, status="completed"))},
                       {"response": dump(dict(response, questionnaire=url))},
                       {"observations": observations[:1]},
                       {"observations": (observations[0], dump(dict(preview, performer=[])))}):
            with self.assertRaises(ValueError):
                N["check_link"](case._replace(**change))

    def test_only_expected_observation_warnings(self):
        base = N["linked"].SD + "operationoutcome-"
        issues = [{"severity": severity, "expression": [path],
                   "extension": [{"url": base + "message-id", "valueCode": code}]}
                  for severity, code, path in N["OBSERVATION"]]
        outcome = {"resourceType": "OperationOutcome", "issue": issues,
                   "extension": [{"url": base + "file", "valueString": "observation.json"}]}
        bundle = {"resourceType": "Bundle", "type": "collection", "entry": [{"resource": outcome}]}
        expected, collect = {"observation": N["OBSERVATION"]}, N["diagnostics"].collect
        self.assertEqual(len(collect(bundle, expected)["observation"]), 3)
        for change in (issues[:-1], issues * 2, [*issues, dict(issues[0], severity="error")],
                       [dict(issues[0], expression=["Observation"]), *issues[1:]]):
            outcome["issue"] = change
            with self.assertRaises(ValueError):
                collect(bundle, expected)

    def test_no_skipped_validation_or_lossy_readback(self):
        expected = parse(b'{"a":false,"b":1.000}')
        sample = {"rmViolations": 0, "templateViolations": 0, "readback": dump(expected).decode()}
        result = N["sdk_outcome"](sample, expected, 0)
        self.assertEqual(result["readback"], "matched")
        with self.assertRaises(ValueError):
            N["sdk_outcome"](dict(sample, error="unexpected"), expected, 0)
        for key in ("templateViolations", "rmViolations"):
            for bad in (None, 1, False, "0"):
                with self.assertRaises(ValueError):
                    N["sdk_outcome"]({**sample, key: bad}, expected, 0)
        for changed in ('{"a":0,"b":1.000}', '{"a":false,"b":1}', '{"a":false,"b":1.000,"extra":1}'):
            with self.assertRaises(ValueError):
                N["sdk_outcome"](dict(sample, readback=changed), expected, 0)

    def test_sdk_type_boundary(self):
        for invalid in ({"_type": "Unsupported"}, {"_type": "HISTORY", "events": [["wrapped"]]},
                        {"_type": "HISTORY", "events": [{"_type": "Unsupported"}]}):
            with self.assertRaises(ValueError):
                N["guard"](invalid)


if __name__ == "__main__":
    unittest.main()
