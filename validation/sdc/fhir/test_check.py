"""Test offline staging and reporting boundaries without Java or any downloads."""
import json
from pathlib import Path
import runpy
from tempfile import TemporaryDirectory
import unittest

CHECK = runpy.run_path(str(Path(__file__).with_name("check.py")))
SD = CHECK["SD"]
STU3, STU4 = CHECK["STU3"], CHECK["STU4"]


class Fixtures(unittest.TestCase):
    def test_preserve_slices_including_escaped_keys_and_decimal_scale(self):
        entry = '{"value": 171.20, "text":"æ , } ]"}'.encode()
        raw = b'{"outside":false, "r\\u0065source" : [0, ' + entry + b' ]}'
        members = CHECK["child"](raw, "resource")
        self.assertEqual(CHECK["child"](members, 1), entry)
        for doc, key in [(b'{"k":1,"k":2}', "k"), (b'{"k":1}', "missing"),
                         (b'[1]', -1), (b'[1]', 1), (b'[NaN]', 0)]:
            with self.assertRaises(SystemExit):
                CHECK["child"](doc, key)

    def test_require_every_post_in_order(self):
        bundle = CHECK["read"](CHECK["DATA"] / "statements/resource.json")
        types = CHECK["BUNDLES"]["statements"]
        for raw in (bundle.replace(b'"POST"', b'"PUT"', 1),
                    bundle.replace(b'"transaction"', b'"collection"', 1)):
            with self.assertRaises(SystemExit):
                list(CHECK["check_bundle"](raw, types))
        for wrong in (types[::-1], types[:-1]):
            with self.assertRaises(SystemExit):
                list(CHECK["check_bundle"](bundle, wrong))

    def test_separate_releases_and_exact_references(self):
        runs = json.loads(Path(__file__).with_name("evidence.json").read_bytes())["runs"]
        self.assertEqual([r["sdcVersion"] for r in runs], [STU3, STU4])
        for run in runs:
            version = run["sdcVersion"]
            with TemporaryDirectory() as tmp:
                folder = Path(tmp)
                records, ig = CHECK["stage"](folder, version)
                self.assertEqual(ig.count("-ig"), 3 if version == STU3 else 6)
                self.assertIn("definitions", ig)
                self.assertEqual("statements-transaction.json" in records, version == STU4)
                self.assertEqual("measurements-prefilled.json" in records, version == STU4)
                self.assertEqual("stu4-code-on-stu3.json" in records, version == STU3)
                recorded = {c["case"] + ".json": c for c in run["cases"]}
                self.assertEqual(list(records), list(recorded))
                self.assertEqual(CHECK["totals"](recorded, "fixture"), run["fixtures"])
                self.assertEqual(CHECK["totals"](recorded, "negative"), run["controls"])
                for filename, case in records.items():
                    self.assertEqual(CHECK["digest"]((folder / filename).read_bytes()),
                                     case["validatedBytesSha256"])
                    for key, value in case.items():
                        self.assertEqual(recorded[filename][key], value)
                qr = (folder / "expressions-output.json").read_bytes()
                canonical = CHECK["decode"](qr)["questionnaire"]
                for wrong in (canonical.split("|")[0], canonical + "1"):
                    with self.assertRaises(SystemExit):
                        CHECK["INSTANCE"]["check_link"](qr, False, wrong)

    def test_reject_unsafe_inputs_and_unverified_archive(self):
        with TemporaryDirectory() as tmp:
            folder = Path(tmp)
            cache = folder / "cache"
            cache.mkdir()
            package = CHECK["FORMATS"]["SDC"][STU4]
            path = cache / CHECK["FORMATS"]["filename"](package)
            path.write_bytes(b"x" * (CHECK["HL7"]["LIMIT"] + 1))
            with self.assertRaises(SystemExit):
                CHECK["read"](path)
            link = folder / "symlink"
            link.symlink_to(path)
            with self.assertRaises(OSError):
                CHECK["read"](link)
            with self.assertRaisesRegex(SystemExit, "hash mismatch"):
                CHECK["select"](cache, folder, package, [])


class Outcomes(unittest.TestCase):
    def collect(self, *, names=("probe",), severity="error", code="expected", paths=("A",), copies=1):
        records = {"probe": {"expectedErrors": [{"id": "expected", "expression": "A"}]}}
        issue = {"severity": severity, "diagnostics": "sentinel", "expression": list(paths),
                 "extension": [{"url": SD + "operationoutcome-message-id", "valueCode": code}]}
        entries = [{"resource": {"resourceType": "OperationOutcome", "issue": [issue] * copies,
                                 "extension": [{"url": SD + "operationoutcome-file", "valueString": name}]}}
                   for name in names]
        CHECK["collect"]({"resourceType": "Bundle", "type": "collection", "entry": entries}, records)
        self.assertNotIn("sentinel", json.dumps(records))
        return records["probe"]

    def test_bijection_and_expected_multiset(self):
        self.assertTrue(self.collect()["matchedExpectation"])
        for names in ((), ("other",), ("probe", "probe")):
            with self.assertRaises(SystemExit):
                self.collect(names=names)
        for mutation in ({"severity": "fatal"}, {"severity": "warning"}, {"copies": 2},
                         {"paths": ("sentinel",)}, {"paths": ("A", "sentinel")}, {"code": "sentinel"}):
            self.assertFalse(self.collect(**mutation)["matchedExpectation"])

    def test_warning_counts_and_redaction(self):
        dom = self.collect(severity="warning", code=SD + "DomainResource#dom-6", copies=2)
        self.assertEqual(dom["messages"], {"warning/dom-6": 2})
        unknown = self.collect(severity="warning", code="sentinel")
        self.assertEqual(unknown["messages"], {"warning/other": 1})


if __name__ == "__main__":
    unittest.main()
