"""Offline checks for the contract, pinned evidence and validator refusal paths."""
from copy import deepcopy
import json
from pathlib import Path
import runpy
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
CHECK = runpy.run_path(str(HERE / "validate_profile.py"))
BASE = CHECK["BASE"]
HL7 = CHECK["HL7"]
RAW = CHECK["read"](BASE["NOTICE"])
NOTICE = CHECK["decode"](RAW)
VERSIONS = ("4.0.1", "4.3.0", "5.0.0")


class WarningProfiles(unittest.TestCase):
    def test_profiles_constrain_all_six_values(self):
        issue, = NOTICE["issue"]
        details = issue["details"]
        coding, = details["coding"]
        expected = {"issue.severity": issue["severity"], "issue.code": issue["code"],
                    "issue.details.text": details["text"],
                    **{"issue.details.coding." + key: value for key, value in coding.items()}}
        self.assertEqual(tuple(CHECK["RELEASES"]), VERSIONS)
        urls = set()
        for version in VERSIONS:
            raw, url = CHECK["profile"](version)
            urls.add(url)
            sd = CHECK["decode"](raw)
            fields = sd["differential"]["element"]
            self.assertEqual({e["path"].removeprefix("OperationOutcome."): value for e in fields
                              for key, value in e.items() if key.startswith("pattern")}, expected)
            self.assertEqual([e["path"] for e in fields if e.get("max") == "1"],
                             ["OperationOutcome.issue", "OperationOutcome.issue.details.coding"])
            rule, = fields[0]["constraint"]
            self.assertEqual((rule["key"], rule["severity"]), ("bridge-1", "error"))
        self.assertEqual(len(urls), len(VERSIONS))

    def test_evidence_is_bound_to_profiles_and_original_members(self):
        evidence = CHECK["decode"]((HERE / "profile-evidence.json").read_bytes())
        self.assertFalse(evidence["http"] or evidence["terminologyServer"])
        self.assertEqual(evidence["validator"], HL7["PIN"]["validator"])
        self.assertEqual(tuple(evidence["checks"]), VERSIONS)
        for version, check in evidence["checks"].items():
            raw, url = CHECK["profile"](version)
            self.assertEqual(check["profile"], url + "|1.0.0")
            self.assertEqual(check["profileSha256"], HL7["digest"](raw))
            self.assertEqual(check["profileValidation"], "All OK")
            self.assertEqual(check["acceptedNoticeSha256"],
                             {k: HL7["digest"](v) for k, v in CHECK["positives"](version, RAW)})
            self.assertEqual(check["errorsPerAcceptedNotice"], 0)
            self.assertEqual(check["warningsPerAcceptedNotice"], [m for _, m, _ in BASE["notice_warnings"](version)])
            self.assertFalse(check["dictionaryOnly"]["originalSystemResolved"])
            self.assertFalse(check["dictionaryOnly"]["fragmentlessControlOnly"]["changedVersionDetected"])
            controls = list(CHECK["controls"](NOTICE, url))
            self.assertEqual(len({json.dumps(obj, sort_keys=True) for _, obj, _ in controls}), 30)
            self.assertEqual(len(check["rejectedControls"]), 30)
            for key, obj, errors in controls:
                self.assertNotEqual(obj, NOTICE)
                self.assertTrue(errors)
                self.assertEqual(check["rejectedControls"][key], [e.removeprefix(url) for e, _ in errors])

    def test_identical_warnings_do_not_prove_the_report_release_or_status(self):
        for version, name, replacement in [
            ("4.3.0", "formats/fhir/generated-intake-r4b", "formats/fhir/generated-intake-r5"),
            ("4.0.1", "conversion/generated-strict", "conversion/generated-measurements"),
            ("4.0.1", "conversion/generated-measurements", "reverse/generated-intake"),
        ]:
            other = CHECK["read"](CHECK["ROOT"] / "examples" / (replacement + ".json"))
            with self.assertRaises(SystemExit):
                CHECK["example_notice"](version, name, other)

    def test_base_validation_or_unrelated_error_cannot_pass(self):
        version = VERSIONS[0]
        _, url = CHECK["profile"](version)
        issues = []
        for severity, message, path in BASE["notice_warnings"](version):
            issues.append({"severity": severity, "expression": [path], "extension": [
                {"url": HL7["BASE"] + "operationoutcome-issue-context", "valueString": url + "|1.0.0"},
                {"url": HL7["BASE"] + "operationoutcome-message-id", "valueCode": message},
            ]})
        outcome = {"resourceType": "OperationOutcome", "issue": issues}
        validate = CHECK["check_profiled"]
        validate(outcome, url, version, NOTICE, [])
        with self.assertRaises(SystemExit):
            validate(outcome, HL7["BASE"] + "OperationOutcome", version, NOTICE, [])
        _, changed, errors = next(case for case in CHECK["controls"](NOTICE, url) if case[0] == "changed-version")
        with self.assertRaises(SystemExit):
            validate(outcome, url, version, changed, errors)
        wrong = deepcopy(issues[0])
        wrong.update(severity="error", expression=[CHECK["CODING"] + ".code"])
        wrong["extension"][1]["valueCode"] = "_DT_Fixed_Wrong"
        issues.append(wrong)
        with self.assertRaises(SystemExit):
            validate(outcome, url, version, changed, errors)

    def test_missing_or_duplicate_outcomes_cannot_pass(self):
        entry = {"resource": {"resourceType": "OperationOutcome", "issue": [{"severity": "information"}],
                              "extension": [{"url": HL7["BASE"] + "operationoutcome-file", "valueString": "a.json"}]}}
        with TemporaryDirectory() as work:
            folder = Path(work)
            for entries in ([entry], [entry, entry]):
                def emit(*args, **kwargs):
                    bundle = {"resourceType": "Bundle", "type": "collection", "entry": entries}
                    (folder / "results.json").write_text(json.dumps(bundle), encoding="utf-8")

                with patch("subprocess.run", side_effect=emit), self.assertRaises(SystemExit):
                    BASE["run_validator"](folder, VERSIONS[0], ["a.json", "b.json"])


if __name__ == "__main__":
    unittest.main()
