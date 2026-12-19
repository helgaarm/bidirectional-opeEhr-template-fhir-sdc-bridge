"""Offline controls for absent terms and the boundaries of the two context packages."""
import csv
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import check


class ContextRightsTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.records = json.loads((check.HERE / "evidence.json").read_bytes())["packages"]
        cls.pins = check.packages.load_lock()[0]["packages"][1:]
        cls.components = json.loads((check.SUPPLY / "bridge.cdx.json").read_bytes())["components"]
        with (check.SUPPLY / "licences.tsv").open(encoding="utf-8") as f:
            cls.rows = list(csv.DictReader(f, delimiter="\t"))

    def test_checkout_only_replay(self):
        with patch.object(check.packages, "archive_bytes") as read:
            check.check()
            read.assert_not_called()

    def test_unreviewed_source_edits(self):
        with TemporaryDirectory() as folder, patch.object(check, "HERE", Path(folder)):
            record = {**self.records[0], "sources": self.records[1]["sources"]}
            (check.HERE / "evidence.json").write_text(
                json.dumps({"packages": [record, self.records[1]]}), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "observations"):
                check.check()

    def test_no_inherited_project_guide_or_dependency_terms(self):
        for record, pin in zip(self.records, self.pins, strict=True):
            for key, value in [("manifestLicense", "MIT"), ("manifestLicense", "CC0-1.0"),
                               ("finding", "content"), ("disposition", "approved"),
                               ("archiveSha256", "0" * 64), ("manifestSha256", "f" * 64),
                               ("archiveUrl", "https://example.invalid"),
                               ("purl", record["purl"] + "-beta"), ("role", "draft-sdf")]:
                with self.subTest(key=key, value=value), self.assertRaises(ValueError):
                    check.verify_record({**record, key: value}, pin, self.rows, self.components)
            with self.assertRaisesRegex(ValueError, "terms"):
                check.verify_record(record, {**pin, "license": "MIT"}, self.rows, self.components)

    def test_scope_and_duplicate_controls(self):
        record, pin = self.records[0], self.pins[0]
        component = next(c for c in self.components if c["purl"] == record["purl"])
        for rows in ([], self.rows * 2):
            with self.assertRaisesRegex(ValueError, "Licence report"):
                check.verify_record(record, pin, rows, self.components)
        for items in ([], [component, component], [{**component, "scope": "optional"}],
                      [{**component, "hashes": []}], [{**component, "licenses": ["MIT"]}]):
            with self.assertRaisesRegex(ValueError, "SBOM"):
                check.verify_record(record, pin, self.rows, items)

    def test_cache_errors_never_download(self):
        with TemporaryDirectory() as folder, patch.object(check.packages.subprocess, "run") as run:
            cache = Path(folder)
            with self.assertRaisesRegex(SystemExit, "Missing"):
                check.check(cache)
            (cache / self.pins[0]["archive"]).write_bytes(b"synthetic")
            with self.assertRaisesRegex(SystemExit, "digest mismatch"):
                check.check(cache)
            run.assert_not_called()

    def test_reference_and_filter_do_not_count_as_embedded_concepts(self):
        docs = [
            {"resourceType": "ImplementationGuide", "license": "CC0-1.0", "version": "1"},
            {"resourceType": "CodeSystem", "content": "not-present"},
            {"resourceType": "ValueSet", "compose": {"include": [
                {"system": check.SNOMED, "filter": [{}]},
                {"system": "https://example.org", "concept": [{"code": "a", "display": "A"}]}
            ]}}
        ]
        entries = [(str(i), json.dumps(doc).encode()) for i, doc in enumerate(docs)]
        with patch.object(check.packages, "members", return_value=entries):
            facts = check.archive_facts(b"")
        self.assertEqual(facts["membersWithRightsFields"], 1)
        self.assertEqual(facts["guides"][0]["license"], "CC0-1.0")
        self.assertEqual(facts["codeSystemsNotPresent"], 1)
        self.assertEqual(facts["topLevelConcepts"], 0)
        self.assertEqual(facts["snomedValueSetFilters"], 1)
        self.assertEqual(facts["snomedValueSetCodesWithDisplay"], 0)


if __name__ == "__main__":
    unittest.main()
