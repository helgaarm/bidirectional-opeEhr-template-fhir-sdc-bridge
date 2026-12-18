"""Offline checks of the validation runner's refusal and evidence rules."""
import json
from pathlib import Path
import runpy
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
RUNNER = runpy.run_path(str(HERE / "validate.py"))
SD = RUNNER["SD"]
INPUT = ROOT / "examples/formats/fhir/intake-r4b.json"


class RunnerTests(unittest.TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.work = Path(folder.name)

    def test_refuse_before_java_or_curl(self):
        for args, message in (
            (["--fetch-only", INPUT], "Acquisition"),
            (["--fhir", "5.0.0", INPUT], "profile release mismatch"),
            (["--fhir", "4.3.0", "--sdc", "3.0.0", INPUT], "require FHIR 4.0.1"),
            (["--fhir", "4.3.0", *([INPUT] * 17)], "local fixtures"),
        ):
            with (self.subTest(reason=message), patch.object(sys, "argv", ["validate.py", *map(str, args)]),
                  patch.object(subprocess, "run") as invoke):
                with self.assertRaisesRegex(SystemExit, message):
                    RUNNER["main"]()
                invoke.assert_not_called()

    def test_changed_archive_and_cache_symlink(self):
        jar = self.work / "validator_cli.jar"
        jar.write_bytes(b"changed")
        local = self.work / "local"
        local.mkdir()
        with self.assertRaisesRegex(SystemExit, "hash mismatch"):
            RUNNER["prepare"](self.work, local, [], None)
        cache = self.work / "cache"
        cache.mkdir()
        (cache / jar.name).symlink_to(jar)
        with self.assertRaisesRegex(SystemExit, "unsafe cache"):
            RUNNER["prepare"](cache, local, [], None)

    def test_refuse_missing_duplicate_and_unexpected_outcomes(self):
        def entry(file):
            return {"resource": {"resourceType": "OperationOutcome", "issue": [{"severity": "warning"}],
                                 "extension": [{"url": SD + "operationoutcome-file", "valueString": file}]}}

        first = entry("input-1.json")
        for entries in ([first], [first, first], [entry("unknown.json")]):
            result = {"resourceType": "Bundle", "type": "collection", "entry": entries}
            (self.work / "results.json").write_text(json.dumps(result))
            with patch.object(subprocess, "run"), self.assertRaisesRegex(SystemExit, "outcome"):
                RUNNER["validate"](self.work, "4.3.0", None, [RUNNER["load"](INPUT, "4.3.0")])

    def test_diagnostic_matching_and_redaction(self):
        expected = [("warning", "que-1b", "Questionnaire.item[0]")]
        for severity, count, path, passed in (
            ("warning", 1, "Questionnaire.item[0]", True),
            ("error", 1, "Questionnaire.item[0]", False),
            ("warning", 2, "Questionnaire.item[0]", False),
            ("warning", 1, "sentinel", False),
        ):
            issue = {"severity": severity, "expression": [path], "diagnostics": "sentinel",
                     "extension": [{"url": SD + "operationoutcome-message-id",
                                    "valueCode": SD + "Questionnaire#que-1b"}]}
            result = RUNNER["summarize"]({"resourceType": "OperationOutcome", "issue": [issue] * count}, expected)
            self.assertEqual(result["matchedExpectation"], passed)
            self.assertNotIn("sentinel", json.dumps(result))

    def test_only_matching_core(self):
        for version, name in RUNNER["CORE"].items():
            cores = [(p["name"], p["version"]) for p in RUNNER["packages"](version)
                     if p["name"].endswith(".core")]
            self.assertEqual(cores, [(name, version)])


if __name__ == "__main__":
    unittest.main()
