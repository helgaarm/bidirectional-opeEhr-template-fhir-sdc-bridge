"""Offline tests for the synthetic comparison inputs and probe checks."""
import json
from pathlib import Path
import runpy
import tempfile
import unittest
from unittest.mock import patch

from lxml import etree

HERE = Path(__file__).resolve().parent
fixture = runpy.run_path(str(HERE.parents[1] / "scripts" / "comparison-fixtures.py"))
cases = {c["id"]: c for c in json.loads((HERE / "manifest.json").read_bytes())["cases"]}
synthetic = fixture["synthetic"]


class ComparisonTests(unittest.TestCase):
    def test_synthetic_digests(self):
        for case_id in fixture["CASE_IDS"]:
            with self.subTest(case_id=case_id):
                self.assertEqual(fixture["digest"](synthetic(case_id)), cases[case_id]["sha256"])

    def test_doctype_stopped_before_xml_parsing(self):
        name = "10-doctype"
        data = synthetic(name)
        self.assertIn(b'urn:bridge:inert-sentinel', data)
        with patch.object(etree, "fromstring", side_effect=AssertionError("parser invoked")):
            result = fixture["validate"](data, None, cases[name]["expect"])
        self.assertEqual(result, {"xml": "doctype-blocked", "xsd": "not-run"})

    def test_malformed_never_reaches_schema(self):
        name = "09-malformed"
        result = fixture["validate"](synthetic(name), None, cases[name]["expect"])
        self.assertEqual(result, {"xml": "malformed", "xsd": "not-run"})

    def test_independent_oracle_detects_constraint_loss(self):
        for name, before, after in (
            ("03-finite", b"<upper>4</upper>", b"<upper>3</upper>"),
            ("04-units", b"<units>cm</units>", b"<units>mm</units>"),
            ("06-codes", b"<code_list>at0005</code_list>", b"<code_list>at0007</code_list>"),
        ):
            with self.subTest(case_id=name):
                xml = synthetic(name)
                check = fixture["verify_probes"]
                check(etree.fromstring(xml), cases[name]["expect"])
                with self.assertRaisesRegex(ValueError, "Mismatch"):
                    check(etree.fromstring(xml.replace(before, after)), cases[name]["expect"])

    def test_changed_source_address_rejected_without_download(self):
        lock = json.loads((HERE / "sources.lock.json").read_bytes())
        lock["pins"]["inputs/multi_occurrence.json"]["url"] = "urn:bridge:inert-sentinel"
        with tempfile.TemporaryDirectory() as cache, patch("subprocess.check_output") as curl:
            with self.assertRaisesRegex(ValueError, "Unexpected source list"):
                fixture["prepare_sources"](Path(cache), lock, True)
            curl.assert_not_called()

    def test_changed_cached_bytes_rejected_without_download(self):
        lock = json.loads((HERE / "sources.lock.json").read_bytes())
        with tempfile.TemporaryDirectory() as cache, patch("subprocess.check_output") as curl:
            path = Path(cache) / "inputs" / "ehrbase_multi_occurrence.de.opt"
            path.parent.mkdir()
            path.write_bytes(b"synthetic mismatch")
            with self.assertRaisesRegex(ValueError, "Hash mismatch"):
                fixture["prepare_sources"](Path(cache), lock, True)
            curl.assert_not_called()


if __name__ == "__main__":
    unittest.main()
