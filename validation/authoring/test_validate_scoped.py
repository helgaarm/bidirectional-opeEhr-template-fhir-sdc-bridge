"""Exercise exact outcome matching and synthetic-only input checks without Java."""
from pathlib import Path
import runpy
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

V = runpy.run_path(str(Path(__file__).with_name("validate_scoped.py")))
SD = V["SD"]
OK = {"severity": "information", "code": "informational", "details": {"text": "All OK"}}


def issue(severity, code, path):
    return {"severity": severity, "expression": [path], "extension": [
        {"url": SD + "operationoutcome-message-id", "valueCode": code}]}


def result(name, issues, profile=False, copies=1):
    outcome = {"resourceType": "OperationOutcome", "issue": issues, "extension": [
        {"url": SD + "operationoutcome-file", "valueString": name + ".json"}]}
    bundle = {"resourceType": "Bundle", "type": "collection", "entry": [{"resource": outcome}] * copies}
    return V["collect"](bundle, [name], profile)[name]


class ScopedValidation(unittest.TestCase):
    def test_no_missing_or_duplicate_outcome_and_no_ignored_warnings(self):
        name = "activity-window"
        warning = issue("warning", "TERMINOLOGY_TX_WARNING", "Questionnaire.language")
        self.assertEqual(result(name, [warning])[0]["severity"], "warning")
        for issues in ([OK], [warning, warning], [{**warning, "severity": "information"}],
                       [{**warning, "expression": ["Questionnaire"]}],
                       [warning, issue("information", "unknown", "Questionnaire.language")]):
            with self.assertRaises(ValueError):
                result(name, issues)
        for copies in (0, 2):
            with self.assertRaises((ValueError, KeyError)):
                result(name, [warning], copies=copies)

    def test_profile_controls_must_pass_base_and_fail_specific_profile_constraint(self):
        error = issue("error", V["PROFILE"] + "common#sdc-2", "Questionnaire")
        self.assertFalse(result("no-algorithm", [OK]))
        self.assertEqual(result("no-algorithm", [error], profile=True)[0]["severity"], "error")
        for name, problem, profile in (("no-algorithm", error, False), ("no-algorithm", OK, True),
                                       ("no-url", error, True), ("episode-review", error, True)):
            with self.assertRaises(ValueError):
                result(name, [problem], profile)

    def test_exact_replay_files_required_before_external_validation(self):
        with TemporaryDirectory() as tmp:
            directory = Path(tmp)
            for name in ("episode-review.json", "paired-measurements.json", "activity-window.json",
                         "episode-review.opt", "paired-measurements.opt", "activity-window.opt",
                         "from-opt.json", "from-sdc.opt"):
                (directory / name).write_bytes(b"{}")
            with self.assertRaisesRegex(ValueError, "fixture-digest"):
                V["inputs"](directory)
            (directory / "family-history.opt").write_bytes(b"<template/>")
            with self.assertRaisesRegex(ValueError, "target-set"):
                V["inputs"](directory)

    def test_wrong_ballot_archive_rejected_before_loading_definitions(self):
        with TemporaryDirectory() as tmp, patch.dict(V["HL7"], prepare=lambda *_: None):
            folder = Path(tmp)
            archive = folder / "ballot.tgz"
            archive.write_bytes(b"untrusted")
            with patch.dict("os.environ", SCOPED_EXTENSIONS=str(archive)):
                with self.assertRaisesRegex(ValueError, "package-digest"):
                    V["definitions"](folder)
            self.assertFalse(list((folder / "profiles").iterdir()))


if __name__ == "__main__":
    unittest.main()
