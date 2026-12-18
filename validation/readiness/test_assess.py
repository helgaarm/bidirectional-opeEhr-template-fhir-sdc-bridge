"""Review evidence must fail closed on missing controls, changed inputs or approval claims."""
import contextlib
import io
import json
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import assess


def load(name):
    return json.loads((assess.ROOT / "validation" / name).read_bytes())


class AssessmentTests(unittest.TestCase):
    def setUp(self):
        self.rows = load("instances/roundtrip.json")
        self.sdk = load("instances/openehr/evidence.json")

    def test_scope(self):
        record = assess.assessment()
        for flag in ("productionReady", "clinicalApproval", "releaseAuthorized"):
            self.assertIs(record[flag], False)
        self.assertEqual(set(record["baseAndSelectedProfiles"]), {"instances", "semantic", "workbench", "sdc"})
        service = record["optionalHelsenorge"]
        self.assertEqual(service["nhnAcceptance"], "unverified")
        self.assertEqual(service["sdf"]["sdf-definitions"]["definition"]["errors"], 15)
        self.assertEqual(record["instanceTrips"]["matched"], 14)
        self.assertEqual(record["instanceTrips"]["byteIdentical"], 6)
        self.assertEqual(record["instanceTrips"]["clinicalEquivalence"], "not-assessed")
        self.assertEqual(record["dependencies"]["matchedAdvisories"], 40)
        self.assertEqual(record["dependencies"]["advisoriesByScope"]["core"], 0)

    def test_validator_boundaries(self):
        case = {"kind": "fixture", "matchedExpectation": True, "messages": {"error/value": 1}}
        for item in (case, {**case, "kind": "negative", "messages": {}},
                     {**case, "matchedExpectation": False, "kind": "definition"},
                     {**case, "kind": "fixture", "messages": {"warning/unknown": -1}}):
            with self.assertRaises(ValueError):
                assess.fhir_counts([item])
        for key in ("http", "terminologyServer"):
            with self.assertRaises(ValueError):
                assess.fhir({**load("instances/fhir/evidence.json"), key: True})

    def test_control_omission(self):
        self.sdk["cases"]["measurements"]["controls"].popitem()
        with self.assertRaises(ValueError):
            assess.instances(self.rows, self.sdk)

    def test_missing_route_or_reconstruction(self):
        for rows in (self.rows[1:], self.rows + self.rows[:1],
                     [{**self.rows[0], "sourceReconstruction": True}] + self.rows[1:]):
            with self.assertRaises(ValueError):
                assess.instances(rows, self.sdk)

    def test_different_inputs(self):
        for field in ("mappingSha256", "sourceSha256", "contextSha256"):
            with self.subTest(field=field), self.assertRaises(ValueError):
                assess.instances([{**self.rows[0], field: "a" * 64}] + self.rows[1:], self.sdk)
        self.sdk["cases"]["medicines"]["compositionSha256"] = "0" * 64
        with self.assertRaises(ValueError):
            assess.instances(self.rows, self.sdk)

    def test_production_refusal_and_changed_record_are_distinct(self):
        with patch.object(sys, "argv", ["assessment", "--require-production"]), contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(assess.main(), 2)
            with TemporaryDirectory() as temp, patch.object(assess, "RECORD", Path(temp) / "record.json"):
                with self.assertRaises(SystemExit):
                    assess.main()
                assess.RECORD.write_text('{"clinicalApproval":true}')
                with self.assertRaises(SystemExit):
                    assess.main()


if __name__ == "__main__":
    unittest.main()
