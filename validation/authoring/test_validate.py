"""Exercise byte preservation and refusal paths without loading the Java tools."""
from hashlib import sha256
import json
from pathlib import Path
import runpy
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock

CHECK = runpy.run_path(str(Path(__file__).with_name("validate.py")))
FORM = (b'{ "resourceType":"Questionnaire", "status":"draft", "item": ['
        b'{"type":"decimal","text":"Probe","linkId":"id","initial":[{"valueDecimal":1.2300}]} ] }\n')
OPT = json.loads((CHECK["ROOT"] / "examples/reverse/generated-intake.json").read_bytes())["opt"]["xml"].encode()


class DraftValidation(unittest.TestCase):
    def test_validator_outcomes_are_checked_by_file_severity_message_and_location(self):
        base = CHECK["HL7"]["BASE"]
        ok = {"severity": "information", "code": "informational", "details": {"text": "All OK"}}
        warning = {"severity": "warning", "expression": ["Questionnaire.language"],
                   "extension": [{"url": base + "operationoutcome-message-id", "valueCode": "TERMINOLOGY_TX_WARNING"}]}
        error = {"severity": "error", "expression": ["Questionnaire"],
                 "extension": [{"url": base + "operationoutcome-message-id", "valueCode": base + "Questionnaire#que-2"}]}

        def observe(issue, control=False, copies=1):
            record = {"expectedErrors": [{"id": base + "Questionnaire#que-2", "expression": "Questionnaire"}]} if control else {}
            outcome = {"resourceType": "OperationOutcome", "issue": [issue],
                       "extension": [{"url": base + "operationoutcome-file", "valueString": "q.json"}]}
            bundle = {"resourceType": "Bundle", "type": "collection", "entry": [{"resource": outcome}] * copies}
            CHECK["collect"](bundle, {"q.json": record})
            return record

        self.assertTrue(observe(ok)["matchedExpectation"])
        self.assertFalse(observe(ok, True)["matchedExpectation"])
        self.assertTrue(observe(error, True)["matchedExpectation"])
        self.assertFalse(observe(error)["matchedExpectation"])
        self.assertFalse(observe({**error, "expression": ["Questionnaire.item"]}, True)["matchedExpectation"])
        self.assertEqual(observe(warning)["messages"], {"warning/offline-language": 1})
        for args in ((ok, False, 0), (ok, False, 2), ({**warning, "expression": ["Questionnaire.item"]},),
                     ({**warning, "severity": "information"},), ({**error, "severity": "fatal"},)):
            with self.assertRaises(SystemExit):
                observe(*args)

    def test_exact_bytes_and_isolated_control(self):
        with TemporaryDirectory() as tmp:
            folder = Path(tmp)
            records = CHECK["stage"](folder, [FORM, FORM.rstrip()])
            for index, raw in enumerate([FORM, FORM.rstrip()]):
                name = f"form-{index}.json"
                self.assertEqual((folder / name).read_bytes(), raw)
                self.assertEqual(records[name]["questionnaireSha256"], sha256(raw).hexdigest())
                control = (folder / f"duplicate-{index}.json").read_bytes()
                self.assertIn(b"1.2300", control)
                self.assertEqual([item["linkId"] for item in json.loads(control)["item"]], ["id", "id"])

    def test_refuse_ambiguous_or_unsafe_inputs_without_echoing_details(self):
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "private.json"
            failure = {"passed": False, "failedStage": "input"}
            for invalid in (b'{"questionnaire":' + FORM + b'}', FORM.replace(b"draft", b"active"),
                            b'{"status":"draft",' + FORM[1:], b"\xff", b"private"):
                path.write_bytes(invalid)
                self.assertEqual(CHECK["validate"]([path, path]), failure)
            path.write_bytes(FORM)
            link = Path(tmp) / "link"
            link.symlink_to(path)
            self.assertEqual(CHECK["validate"]([link, path]), failure)
            self.assertEqual(CHECK["validate"]([path]), failure)

    def test_xml_guards_before_sdk(self):
        schema, inspect = Mock(), Mock()
        schema.validate.return_value = True
        for xml in (b"<!DOCTYPE template><template/>", OPT.replace(b"unmanaged", b"approved"),
                    OPT.replace(b">draft<", b">active<")):
            with self.assertRaises(SystemExit):
                CHECK["validate_opt"](schema, inspect, xml)
        inspect.assert_not_called()

    def test_sdk_must_preserve_root_identity(self):
        schema, inspect = Mock(), Mock()
        schema.validate.return_value = True
        inspect.return_value = {"status": "valid", "webTemplate": {"version": "2.3", "templateId": "wrong"}}
        with self.assertRaisesRegex(SystemExit, "projection root"):
            CHECK["validate_opt"](schema, inspect, OPT)


if __name__ == "__main__":
    unittest.main()
