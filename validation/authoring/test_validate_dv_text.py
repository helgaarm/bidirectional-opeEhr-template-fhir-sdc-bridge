"""Exercise the DV_TEXT investigation's fail-closed guards without starting the SDK."""
from copy import deepcopy
from pathlib import Path
import runpy
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock, patch

V = runpy.run_path(str(Path(__file__).with_name("validate_dv_text.py")))


class DvTextInvestigation(unittest.TestCase):
    def setUp(self):
        evidence = V["decode"](V["read"](V["EVIDENCE"]))
        self.observed = {name: {k: evidence[name][k] for k in ("xmlbeans", "webTemplate", "values")}
                         for name in ("original", "compatible")}
        fields = ("jsonParse", "jsonReadback", "rmViolations", "webTemplate", "xmlReadback", "xmlRmViolations")
        self.observed["samples"] = {name: {k: row[k] for k in fields} for name, row in evidence["cases"].items()}

    def test_unpinned_staging_never_reaches_tools(self):
        prepare = Mock()
        with TemporaryDirectory() as tmp, patch.dict(V["SDK"], prepare=prepare):
            folder = Path(tmp)
            for name in ("family-history.opt", "items.xml", "family-history.json", "response.json", "composition.json"):
                (folder / name).write_bytes(b"unreviewed")
            with self.assertRaisesRegex(ValueError, "fixture-digest"):
                V["validate"](folder)
            (folder / "extra").touch()
            with self.assertRaisesRegex(ValueError, "staged-files"):
                V["validate"](folder)
            prepare.assert_not_called()

    def test_no_missing_or_displaced_health_control(self):
        V["check_probe"](self.observed)
        for case in V["CASES"]:
            observed = deepcopy(self.observed)
            del observed["samples"][case]
            with self.subTest(case=case), self.assertRaisesRegex(ValueError, "sdk-coverage"):
                V["check_probe"](observed)
        rows = self.observed["samples"]
        rows["boolean-before"] = rows.pop("boolean-before")
        with self.assertRaisesRegex(ValueError, "sdk-coverage"):
            V["check_probe"](self.observed)

    def test_exception_is_not_a_violation_skip_or_success(self):
        rows = self.observed["samples"]
        expected = rows["personal-false"]["webTemplate"]
        for other in ("boolean-after", "duplicate-entry", "missing-composer", "compatible-text"):
            altered = deepcopy(self.observed)
            altered["samples"]["personal-false"]["webTemplate"] = rows[other]["webTemplate"]
            with self.subTest(other=other), self.assertRaisesRegex(ValueError, "sdk-outcome"):
                V["check_probe"](altered)
        for key, value in (("class", "Other"), ("caller", "Other"), ("location", "Other"),
                           ("violations", 0), ("message", "unexpected")):
            rows["marker-true"]["webTemplate"] = expected | {key: value}
            with self.subTest(key=key), self.assertRaisesRegex(ValueError, "sdk-outcome"):
                V["check_probe"](self.observed)

    def test_partial_failures_and_different_inputs_are_rejected(self):
        for case, key, value in (("boolean-after", "rmViolations", False), ("marker-true", "xmlReadback", "different"),
                                 ("personal-other", "jsonParse", "exception"), ("personal-false", "xmlRmViolations", 1),
                                 ("compatible-text", "unexpectedExceptionAt", "archie")):
            observed = deepcopy(self.observed)
            observed["samples"][case][key] = value
            with self.subTest(case=case), self.assertRaisesRegex(ValueError, "sdk-outcome"):
                V["check_probe"](observed)
        self.observed["original"]["values"]["at0003"]["inputs"].append("TEXT")
        with self.assertRaisesRegex(ValueError, "sdk-projection"):
            V["check_probe"](self.observed)

    def test_binding_changes_only_native_pin_and_wrong_refusal_fails(self):
        digest = V["digest"]
        context = V["read"](V["CONTEXT"])
        records = {"personal-false": b"synthetic", "compatible-text": b"synthetic"}
        files = {"family-history.opt": b"original"}
        sources = {"executionSha256": b"execution"}

        def reject(*args, status):
            self.assertEqual(status, 3)
            self.assertEqual(args[:3], ("absence", "record-decode", V["DATE"]))
            self.assertEqual(args[3].read_bytes(), files["family-history.opt"])
            self.assertEqual(args[6].read_bytes(), records["personal-false"])
            changed = args[7].read_bytes()
            self.assertEqual(V["decode"](changed), V["decode"](context) | {"nativeSha256": digest(args[6].read_bytes())})
            self.assertEqual(args[8], digest(changed))
            self.assertEqual(args[9].read_bytes(), sources["executionSha256"])
            self.assertEqual(args[10], digest(args[9].read_bytes()))
            return V["compact"]({"schemaVersion": "test", "report": {
                "status": "blocked", "clinicalApproval": False, "standaloneEquivalent": False,
                "sourceReconstruction": False, "semanticEquivalence": "not-assessed",
                "behaviouralEquivalence": "not-assessed", "issues": [{"code": "CONTEXT_LOCK"}]}})

        with TemporaryDirectory() as tmp, self.assertRaisesRegex(ValueError, "unexpected-result"):
            V["bridge"](reject, Path(tmp), files, sources, records, b"manifest", context)


if __name__ == "__main__":
    unittest.main()
