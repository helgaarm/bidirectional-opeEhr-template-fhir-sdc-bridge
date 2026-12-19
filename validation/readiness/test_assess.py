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
        self.assertEqual(record["asOf"], "2026-12-19")
        for flag in ("productionReady", "clinicalApproval", "releaseAuthorized", "distributionAuthorized"):
            self.assertIs(record[flag], False)
        self.assertEqual(set(record["openRequirements"]), {
            "qualified-independent-clinical-review", "secure-operating-environment",
            "content-and-redistribution-rights", "ubuntu-image-security-recheck-before-distribution",
            "ubuntu-unresolved-package-review",
            "supported-deployment-and-capacity", "per-mapping-conformance-and-owner-approval",
        })
        for path in ("deployment/noble.py", "deployment/noble.lock.json", "deployment/install-noble.sh",
                     "validation/readiness/rights/image/thresholds.json"):
            self.assertEqual(record["evidenceSha256"][path], assess.digest(assess.ROOT / path))
        self.assertEqual(set(record["baseAndSelectedProfiles"]), {"instances", "semantic", "workbench", "sdc"})
        service = record["optionalHelsenorge"]
        self.assertEqual(service["nhnAcceptance"], "unverified")
        self.assertEqual(service["sdf"]["sdf-definitions"]["definition"]["errors"], 15)
        self.assertEqual(record["instanceTrips"]["matched"], 14)
        self.assertEqual(record["instanceTrips"]["byteIdentical"], 6)
        self.assertEqual(record["instanceTrips"]["clinicalEquivalence"], "not-assessed")
        self.assertEqual(record["clinicalReview"]["inputScenarios"], 13)
        self.assertEqual(record["clinicalReview"]["status"], "independent-review-required")
        deps = record["dependencies"]
        self.assertEqual(deps["matchedAdvisories"], 0)
        self.assertEqual(deps["currentCoordinates"], 421)
        self.assertEqual(deps["registryComponentsChecked"], 280)
        self.assertTrue(all(value == 0 for value in deps["advisoriesByScope"].values()))
        self.assertEqual(deps["historicalControls"], {"versions": 9, "matchedAdvisories": 40,
                         "severity": {"HIGH": 10, "MODERATE": 22, "LOW": 8}})
        review = record["distributionReview"]
        self.assertEqual(review["status"], "redistribution-blocked")
        self.assertEqual(review["registryArchiveChecks"], {"maven": 87, "nuget": 9, "npm": 177, "pypi": 7})
        self.assertEqual(len(review["priorityFindings"]), 6)
        image = review["syntheticImage"]
        self.assertEqual(image["coverage"], "incomplete")
        self.assertEqual(image["componentCount"], 245)
        self.assertEqual(image["ubuntuPackages"], 145)
        self.assertEqual(image["usnScope"], "binary-version-candidates-only")
        self.assertEqual(image["usnFeedTimestamp"], "2026-12-18T09:42:21")
        self.assertEqual(image["usnComparisons"], 344)
        self.assertEqual(image["usnThresholdCoverage"], 83)
        self.assertEqual(image["usnWithoutThreshold"], 62)
        gaps = image["unresolvedUbuntuCoverage"]
        self.assertEqual(gaps["cveUnlisted"] + gaps["cveExistenceOnly"], image["usnWithoutThreshold"])
        self.assertEqual(gaps["nobleDecisions"], {"deferred": 4, "ignored": 2})
        self.assertEqual(image["usnPackageCandidates"], 0)
        self.assertEqual(image["usnCandidateComparisons"], 0)
        self.assertEqual(image["noticeSeverity"], {})
        self.assertEqual(review["workbenchInputs"]["base"]["packages"], 13)
        self.assertEqual(review["workbenchInputs"]["formats"]["packages"], 96)

    def test_regressed_versions_require_updates_and_cannot_be_hidden(self):
        image = load("readiness/rights/image/evidence.json")
        lock = json.loads((assess.ROOT / "deployment/noble.lock.json").read_bytes())["packages"]
        for binary in image["installed"]:
            if binary["package"] in lock:
                binary["version"] = lock[binary["package"]]["from"]
        raw = json.dumps(image).encode()
        findings = assess.RIGHTS["NOTICES"]["review"](raw)
        review = assess.RIGHTS["ubuntu_review"](raw, findings)
        self.assertEqual(review["usnPackageCandidates"], 7)
        self.assertEqual(review["usnCandidateComparisons"], 8)
        self.assertEqual(review["noticeSeverity"], {"High": 1, "Medium": 5})
        requirements = assess.open_requirements(review)
        self.assertIn("ubuntu-image-security-recheck-before-distribution", requirements)
        self.assertIn("ubuntu-image-security-updates", requirements)
        with self.assertRaises(ValueError):
            assess.RIGHTS["ubuntu_review"](raw, {**findings, "candidates": [], "noticeSeverity": {}})

    def test_runtime_inputs_cannot_disappear_or_change_scope(self):
        bom = load("readiness/supply/bridge.cdx.json")
        for mode in ("base", "formats"):
            report = load(f"readiness/supply/workbench-{mode}.cdx.json")
            rows = report["components"]
            for altered in (rows[1:], rows[:-1], rows + rows[:1],
                            [{**rows[0], "hashes": []}, *rows[1:]],
                            [{**rows[0], "scope": "excluded"}, *rows[1:]]):
                with self.assertRaises(ValueError):
                    assess.RIGHTS["workbench"]({**report, "components": altered}, bom, mode == "formats")

    def test_licence_and_archive_joins_fail_closed(self):
        join = assess.RIGHTS
        reports = {k: load(f"readiness/rights/{k}/evidence.json") for k in join["FAMILIES"]}
        bom = load("readiness/supply/bridge.cdx.json")
        for key, rows in (("nuget", "packages"), ("npm", "archives"), ("java", "archives"), ("wheels", "wheels")):
            with self.subTest(key=key), self.assertRaises(ValueError):
                join["match_archives"](bom, {**reports, key: {rows: [] if key in ("nuget", "wheels") else {}}})
        reports["nuget"]["packages"][0]["contentHash"] = "wrong"
        with self.assertRaises(ValueError):
            join["match_archives"](bom, reports)
        with self.assertRaises(ValueError):
            join["reviews"]([], reports)

    def test_distribution_is_refused(self):
        with patch.object(sys, "argv", ["assessment", "--require-distribution"]), contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(assess.main(), 2)

    def test_controls_must_be_complete_unique_and_historical(self):
        def check(osv, bom):
            severity = (assess.HERE / "advisories/severity.tsv").read_text()
            return assess.dependency_counts(osv, severity, bom)
        osv = load("readiness/advisories/osv.json")
        bom = load("readiness/supply/bridge.cdx.json")
        hit, *rest = osv["matches"]
        for matches in (rest, [hit, *osv["matches"]], [{**hit, "ids": []}, *rest],
                        [{**hit, "scopes": ["baseline", "core"]}, *rest]):
            with self.assertRaises(ValueError):
                check({**osv, "matches": matches}, bom)
        with self.assertRaises(ValueError):
            check({**osv, "querySha256": "0" * 64}, bom)
        # An active package may acquire an ID already seen in a historical control.
        match = {"ecosystem": "npm", "name": "fast-xml-parser", "version": "5.12.1",
                 "ids": hit["ids"][:1], "scopes": ["comparison-ts"]}
        with_active = check({**osv, "matches": [match, *osv["matches"]]}, bom)
        self.assertEqual(with_active["matchedAdvisories"], 1)
        self.assertEqual(with_active["advisoriesByScope"]["comparison-ts"], 1)
        self.assertEqual(with_active["historicalControls"]["matchedAdvisories"], 40)
        # A version present only in the historical control cannot cover the current SBOM.
        component = next(c for c in bom["components"] if c["name"] == "fast-xml-parser")
        component.update(version="5.11.2", purl="pkg:npm/fast-xml-parser@5.11.2")
        with self.assertRaises(ValueError):
            check(osv, bom)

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
