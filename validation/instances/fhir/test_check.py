"""Exercise the offline runner's input and reporting boundaries without launching Java."""
import json
from pathlib import Path
import runpy
from tempfile import TemporaryDirectory
import unittest

CHECK = runpy.run_path(str(Path(__file__).with_name("check.py")))
BASE = CHECK["HL7"]["BASE"]


class Fixtures(unittest.TestCase):
    def test_version_required_in_both_encodings(self):
        path = CHECK["DATA"] / "measurements"
        form = CHECK["decode"]((path / "questionnaire.json").read_bytes())
        canonical = form["url"] + "|" + form["version"]
        for xml in (False, True):
            raw = (path / ("response.xml" if xml else "response.json")).read_bytes()
            CHECK["check_link"](raw, xml, canonical)
            bare = raw.replace(canonical.encode(), form["url"].encode())
            with self.assertRaises(SystemExit):
                CHECK["check_link"](bare, xml, canonical)

    def test_duplicate_keys_and_doctype(self):
        with self.assertRaisesRegex(SystemExit, "Duplicate JSON key"):
            CHECK["decode"](b'{"item":1,"item":2}')
        with self.assertRaisesRegex(SystemExit, "Unsupported XML declaration"):
            CHECK["check_link"](b"<!DOCTYPE QuestionnaireResponse><QuestionnaireResponse/>", True, "test")

    def test_size_and_symlink(self):
        with TemporaryDirectory() as folder:
            path = Path(folder) / "test"
            path.write_bytes(b"x" * (CHECK["HL7"]["LIMIT"] + 1))
            with self.assertRaises(SystemExit):
                CHECK["read"](path)
            link = path.with_suffix(".link")
            link.symlink_to(path)
            with self.assertRaises(OSError):
                CHECK["read"](link)


class Outcomes(unittest.TestCase):
    def record(self, files=("control",), severity="error", code="expected", path="A", copies=1):
        records = {"control": {"expectedError": "expected", "expectedExpression": "A"}}
        issue = {"severity": severity, "expression": [path], "diagnostics": "sentinel",
                 "extension": [{"url": BASE + "operationoutcome-message-id", "valueCode": code}]}
        entries = [{"resource": {"resourceType": "OperationOutcome", "issue": [issue] * copies,
                                 "extension": [{"url": BASE + "operationoutcome-file", "valueString": name}]}}
                   for name in files]
        CHECK["collect"]({"resourceType": "Bundle", "type": "collection", "entry": entries}, records)
        self.assertNotIn("sentinel", json.dumps(records))
        return records["control"]["matchedExpectation"]

    def test_all_files_exactly_once(self):
        for files in ((), ("control", "control"), ("other",)):
            with self.assertRaises(SystemExit):
                self.record(files)

    def test_single_error_and_no_raw_diagnostics(self):
        self.assertTrue(self.record())
        self.assertFalse(self.record(severity="fatal"))
        self.assertFalse(self.record(severity="warning"))
        self.assertFalse(self.record(path="sentinel"))
        self.assertFalse(self.record(code="sentinel"))
        self.assertFalse(self.record(copies=2))


if __name__ == "__main__":
    unittest.main()
