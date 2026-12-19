"""Check the report boundary offline, without dereferencing the notice system URI."""
from hashlib import sha256
import json
from pathlib import Path
import unittest

from jsonschema import Draft202012Validator
from referencing import Registry, Resource

ROOT = Path(__file__).resolve().parents[2]
NOTICE = json.loads((ROOT / "contracts/conversion-warning.json").read_bytes())
FIXTURES = {
    "conversion": ["conversion/generated-" + name for name in ("measurements", "strict", "simple")],
    "reverse": ["reverse/generated-" + name for name in ("intake", "strict", "complex")]
               + ["data/measurements/model"],
    "versioned-reverse": ["formats/fhir/generated-intake-" + suffix for suffix in ("r4b", "r5")],
    "definition": ["formats/inspection-result"],
    "instance": ["data/measurements/result", "data/medicines/result"],
}


class ConversionWarning(unittest.TestCase):
    def test_release_contract(self):
        self.assertEqual(set(NOTICE), {"resourceType", "issue"})
        self.assertEqual(NOTICE["resourceType"], "OperationOutcome")
        issue, = NOTICE["issue"]
        self.assertEqual(set(issue), {"severity", "code", "details"})
        self.assertEqual((issue["severity"], issue["code"]), ("warning", "informational"))
        details = issue["details"]
        self.assertEqual(set(details), {"coding", "text"})
        self.assertEqual(details["coding"], [{
            "system": "https://github.com/helgaarm/bidirectional-opeEhr-template-fhir-sdc-bridge#conversion-notices",
            "version": "1.0.0", "code": "BRIDGE_CONVERSION_REVIEW",
        }])
        self.assertIn("not intended for use as a medical device", details["text"])
        self.assertIn("Check the result against the source", details["text"])

    def test_localization_and_independent_evidence(self):
        messages = json.loads((ROOT / "contracts/conversion-warning-display.json").read_bytes())
        self.assertEqual(set(messages), {"en", "nb", "nn"})
        self.assertEqual(messages["en"], NOTICE["issue"][0]["details"]["text"])
        self.assertEqual(len(set(messages.values())), 3)
        for message in messages.values():
            self.assertTrue(message and message.isprintable() and len(message) <= 256)
            self.assertNotRegex(message, r"[<>]")
        evidence = json.loads((ROOT / "validation/notice/evidence.json").read_bytes())
        self.assertEqual(evidence["warningSha256"], sha256((ROOT / "contracts/conversion-warning.json").read_bytes()).hexdigest())
        self.assertEqual(set(evidence["checks"]), {"4.0.1", "4.3.0", "5.0.0"})
        for result in evidence["checks"].values():
            self.assertEqual(result["errors"], 0)
            self.assertIs(result["changedLocalCodeOrVersionDetectedByHL7"], False)

    def test_closed_schemas_and_exports(self):
        canonical = json.loads((ROOT / "schemas/canonical-model.schema.json").read_bytes())
        registry = Registry().with_resource(canonical["$id"], Resource.from_contents(canonical))
        for kind, examples in FIXTURES.items():
            schema = json.loads((ROOT / f"schemas/{kind}-result.schema.json").read_bytes())
            Draft202012Validator.check_schema(schema)
            validator = Draft202012Validator(schema, registry=registry)
            for example in examples:
                with self.subTest(example=example):
                    result = json.loads((ROOT / f"examples/{example}.json").read_bytes())
                    validator.validate(result)
                    report = result["report"]
                    self.assertEqual(report["operationOutcome"], NOTICE)
                    report["operationOutcome"]["issue"][0]["details"]["coding"][0]["code"] = "OTHER"
                    self.assertFalse(validator.is_valid(result))
                    del report["operationOutcome"]
                    self.assertFalse(validator.is_valid(result))
                    self.assertNotIn("BRIDGE_CONVERSION_REVIEW", json.dumps(result))

    def test_sdc_boundary(self):
        report = json.loads((ROOT / "schemas/sdc-result.schema.json").read_bytes())["properties"]["report"]
        self.assertEqual(report["properties"]["operationOutcome"], {"const": NOTICE})
        condition = Draft202012Validator({key: report[key] for key in ("if", "then", "else")})
        for operation in report["properties"]["operation"]["enum"]:
            with self.subTest(operation=operation):
                crossing = operation in {"compose", "populate"}
                self.assertEqual(condition.is_valid({"operation": operation}), not crossing)
                self.assertEqual(condition.is_valid({"operation": operation, "operationOutcome": NOTICE}), crossing)

    def test_poc(self):
        poc = json.loads((ROOT / "examples/poc/result.json").read_bytes())
        self.assertEqual(poc.pop("report")["operationOutcome"], NOTICE)
        self.assertNotIn("BRIDGE_CONVERSION_REVIEW", json.dumps(poc))


if __name__ == "__main__":
    unittest.main()
