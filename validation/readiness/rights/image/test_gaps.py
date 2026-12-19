"""Offline controls for unlisted packages, version comparisons and versionless signals."""
from hashlib import sha256
import json
import lzma
import unittest
from unittest.mock import patch

import gaps


class CoverageTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.image = (gaps.HERE / "evidence.json").read_bytes()
        cls.usn = (gaps.HERE / "usn.json").read_bytes()
        cls.raw = gaps.RECORD.read_bytes()

    def test_complete_inventory_and_signals(self):
        summary = gaps.review(self.image, self.usn, self.raw)
        self.assertEqual(summary, {"packages": 62, "sources": 50, "cveExistenceOnly": 3, "cveUnlisted": 59,
                         "cveRecords": 6, "versionThresholds": 0,
                         "nobleDecisions": {"deferred": 4, "ignored": 2},
                         "exactBySuite": {"noble": 38, "noble-security": 1, "noble-updates": 24}})
        report = json.loads(self.raw)
        self.assertEqual(report["assessment"], "unresolved")
        rows = report["packages"]
        self.assertEqual(set(rows), set(json.loads(self.usn)["withoutThreshold"]))
        self.assertEqual(rows["tzdata"]["exactIn"], ["noble-security", "noble-updates"])
        self.assertEqual({n: p["cves"] for n, p in rows.items() if p["cves"]}, {
            "libacl1": {"CVE-2026-54369": "medium", "CVE-2026-54370": "medium"},
            "dash": {"CVE-2026-102473": "medium", "CVE-2026-102474": "medium"},
            "librtmp1": {"CVE-2026-112060": "medium", "CVE-2026-112061": "medium"}})

    def test_triage_must_match_package_release_and_decision(self):
        status = {"status": "deferred", "pocket": "security", "release_codename": "noble"}
        record = {"id": "test", "priority": "medium", "status": "active", "updated_at": "date",
                  "packages": [{"name": "fixture", "statuses": [status]}]}
        self.assertEqual(gaps.triage(record, "fixture", "test", "medium")["noble"], "deferred")
        for field, value in (("release_codename", "other"), ("status", "released")):
            with patch.dict(status, {field: value}), self.assertRaises(ValueError):
                gaps.triage(record, "fixture", "test", "medium")
        with self.assertRaises(ValueError):
            gaps.triage(record, "other", "test", "medium")

    def test_missing_signals_changed_image_and_changed_receipts(self):
        data = json.loads(self.raw)
        data["packages"]["dash"]["cves"].clear()
        for values in ((self.image, self.usn, gaps.encode(data)), (self.image + b" ", self.usn, self.raw),
                       (self.image, self.usn + b" ", self.raw)):
            with self.assertRaises(ValueError):
                gaps.review(*values)

    def test_newer_version_cannot_hide_behind_exact_release_match(self):
        data = json.loads(self.raw)
        data["packages"]["dash"]["indexVersions"]["noble-updates"] = "9999"
        changed = gaps.encode(data)
        with patch.object(gaps, "REPORT_SHA256", sha256(changed).hexdigest()), self.assertRaises(ValueError):
            gaps.review(self.image, self.usn, changed)

    def test_signed_index_binding_and_binary_identity(self):
        raw = b"Package: demo\nArchitecture: all\nSource: example (2)\nVersion: 2+b1\n"
        archive = lzma.compress(raw)
        signed = ("Origin: Ubuntu\nCodename: noble\nSuite: noble\nSHA256:\n "
                  f"{sha256(archive).hexdigest()} {len(archive)} {gaps.INDEX}\n").encode()
        pkg = {"arch": "all", "source": "example", "sourceVersion": "2", "version": "2+b1"}
        self.assertEqual(gaps.index_versions("noble", signed, archive, {"demo": pkg}), {"demo": "2+b1"})
        for key in ("arch", "source", "sourceVersion"):
            with self.subTest(field=key), self.assertRaises(ValueError):
                gaps.index_versions("noble", signed, archive, {"demo": {**pkg, key: "other"}})
        with self.assertRaises(ValueError):
            gaps.index_versions("noble", signed, archive + b" ", {"demo": pkg})
        with self.assertRaises(ValueError):
            gaps.index_versions("noble-security", signed, archive, {"demo": pkg})


if __name__ == "__main__":
    unittest.main()
