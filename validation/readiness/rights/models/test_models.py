"""Synthetic controls for the external model review. No downloads or private cache required."""
from collections import Counter
import io
from pathlib import Path
import tarfile
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import check as models


class ModelReviewTests(unittest.TestCase):
    def test_snapshot_and_scope(self):
        report = models.check()
        self.assertEqual(report["redistribution"], "blocked")
        assets = report["assets"]
        self.assertEqual(Counter(item["cache"] for item in assets.values()),
                         {"comparison": 11, "archive": 5, "review": 7})
        self.assertEqual(len(report["committedEvidenceSha256"]), 12)
        self.assertEqual(sum(name.endswith(".xsd") for name in assets), 12)
        self.assertEqual(len(report["notices"]), 13)
        self.assertEqual(sum(item.get("originSha256", item["sha256"]) != item["sha256"]
                             for item in assets.values()), 1)
        self.assertIn("3.0", assets["range-previous.adl"]["rightsReview"])
        self.assertIn("4.0", assets["range-previous.adl"]["rightsReview"])
        self.assertNotEqual(assets["Template.xsd"]["sha256"], assets["v1/Template.xsd"]["sha256"])

    def test_unreviewed_or_stale_snapshot(self):
        with TemporaryDirectory() as tmp:
            file = Path(tmp) / "review.json"
            file.write_bytes(models.SNAPSHOT.read_bytes().replace(b"blocked", b"allowed"))
            with patch.object(models, "SNAPSHOT", file), self.assertRaisesRegex(ValueError, "changed"):
                models.check()
        with patch.object(models, "NOTICES", {}), self.assertRaisesRegex(ValueError, "stale"):
            models.check()

    def test_lock_identity_and_coverage(self):
        for key, value in [("url", "https://example.org/schema"), ("sha256", "0" * 64), ("extra", None)]:
            lock = models.read("comparison/fixtures/sources.lock.json")
            if value:
                lock["pins"]["v1/Template.xsd"][key] = value
            else:
                lock["pins"]["v1/Extra.xsd"] = {}
            original = models.read
            with patch.object(models, "read", lambda p: lock if p.endswith("sources.lock.json") else original(p)):
                with self.subTest(key=key), self.assertRaises(ValueError):
                    models.check()

    def test_duplicate_source(self):
        with self.assertRaisesRegex(ValueError, "duplicate"):
            models.unique([("url", "a"), ("url", "b")])

    def test_proposal_cannot_grant_permission(self):
        original = models.read
        mapping = original("mappings/openehr/medication-review.json")
        mapping["executable"] = True
        with patch.object(models, "read", lambda p: mapping if p.endswith("medication-review.json") else original(p)):
            with self.assertRaisesRegex(ValueError, "CKM"):
                models.inventory()

    def test_cache_digest_and_symlink(self):
        with TemporaryDirectory() as tmp:
            cache = Path(tmp).resolve()
            file = cache / "fixture"
            file.write_bytes(b"fixture")
            expected = models.digest(b"fixture")
            self.assertEqual(models.verified(cache, file.name, expected), b"fixture")
            (cache / "alias").symlink_to(file)
            for name, checksum in [("alias", expected), ("missing", expected), ("fixture", "a" * 64)]:
                with self.subTest(name=name), self.assertRaises(ValueError):
                    models.verified(cache, name, checksum)

    def test_cache_requires_both_preview_outputs(self):
        report = models.check()
        with patch.object(models, "verified") as verify:
            models.verify(report, poc=Path("/unused"))
        self.assertEqual([call.args[1] for call in verify.call_args_list],
                         ["multi_occurrence.json", "preview-questionnaire.json", "preview-response.json"])

    def test_archive_digest_before_open(self):
        with TemporaryDirectory() as tmp:
            cache = Path(tmp).resolve()
            report = models.check()
            (cache / report["archive"]["archive"]).write_bytes(b"unverified")
            with patch.object(models, "check_members") as inspect, self.assertRaisesRegex(ValueError, "digest"):
                models.verify(report, comparison=cache)
            inspect.assert_not_called()

    def test_archive_missing_changed_repeated_or_linked_member(self):
        target = {"fixture": dict(member="a", sha256=models.digest(b"data"))}

        def archive(*values):
            data = io.BytesIO()
            with tarfile.open(fileobj=data, mode="w:gz") as tar:
                for content in values:
                    info = tarfile.TarInfo("a")
                    if content is None:
                        info.type = tarfile.SYMTYPE
                        info.linkname = "other"
                        tar.addfile(info)
                    else:
                        info.size = len(content)
                        tar.addfile(info, io.BytesIO(content))
            return data.getvalue()

        models.check_members(archive(b"data"), target)
        for invalid in [archive(), archive(None), archive(b"other"), archive(b"data", b"data")]:
            with self.assertRaises(ValueError):
                models.check_members(invalid, target)


if __name__ == "__main__":
    unittest.main()
