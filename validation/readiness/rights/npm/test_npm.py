"""Offline tests. Simulate acquisition with tiny synthetic tarballs."""
from dataclasses import replace
from hashlib import sha256, sha512
from io import BytesIO
import json
from pathlib import Path
import tarfile
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import check as npm


def tarball(entries):
    raw = BytesIO()
    with tarfile.open(mode="w:gz", fileobj=raw) as tar:
        for name, payload in entries:
            member = tarfile.TarInfo(name)
            if payload is None:
                member.type = tarfile.SYMTYPE
                member.linkname = "../target"
            else:
                member.size = len(payload)
            tar.addfile(member, BytesIO(payload) if payload else None)
    return raw.getvalue()


class ReviewTest(unittest.TestCase):
    def setUp(self):
        temporary = TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.base = Path(temporary.name)

    def test_review_is_offline_and_complete(self):
        with patch.object(npm.request, "build_opener", side_effect=AssertionError):
            record, packages = npm.check()
        self.assertEqual((len(packages), len(record["fetchedPlatform"])), (177, 38))
        self.assertEqual(len(record["licenceFiles"]), 2)
        self.assertEqual(record["coverage"]["lockOnly"], 0)
        self.assertFalse(record["redistributionApproved"])
        self.assertFalse(record["productionApproved"])

    def test_changed_terms_permission_or_observation_fails(self):
        changed = self.base / "evidence.json"
        raw = npm.EVIDENCE.read_text()
        for old, new in [('false', 'true'), ('"LOINC": 458', '"LOINC": 457'),
                         ('"lockOnly": 0', '"lockOnly": 38'), ('LICENSE.md', 'LICENSE.txt')]:
            self.assertIn(old, raw)
            changed.write_text(raw.replace(old, new))
            with patch.object(npm, "EVIDENCE", changed), self.assertRaises(ValueError):
                npm.check()

    def test_changed_input_or_sbom_fails_before_any_download(self):
        with patch.object(npm.inventory, "ROOT", self.base):
            (self.base / "web").mkdir()
            (self.base / "web/package.json").write_text('{"name":"private-package"}')
            with self.assertRaisesRegex(ValueError, "Digest mismatch"):
                npm.check()
        with self.assertRaisesRegex(ValueError, "SBOM"):
            npm.reconcile({}, {})

    def test_changed_review_member_duplicate_link_or_missing_fails(self):
        path = self.base / "sample.tgz"
        name = "package/LICENSE.md"
        pins = {name: sha256(b"notice").hexdigest()}
        for values in ([], [b"alternate"], [b"notice", b"notice"], [None]):
            path.write_bytes(tarball([(name, v) for v in values]))
            with self.assertRaises(ValueError):
                npm.inspect_members(path, pins, {})

    def test_unit_sources_include_blank_labels(self):
        path = self.base / "sample.tgz"
        name = "package/data/ucumDefs.min.json"
        data = json.dumps({"prefixes": {"data": []},
                           "units": {"config": ["source_"], "data": [["LOINC"], [""]]}}).encode()
        path.write_bytes(tarball([(name, data)]))
        pins = {name: sha256(data).hexdigest()}
        observed = {"prefixRows": 0, "unitRows": 2, "sourceLabels": {"LOINC": 1, "": 1}}
        npm.inspect_members(path, pins, observed)
        with self.assertRaisesRegex(ValueError, "provenance"):
            npm.inspect_members(path, pins, dict(observed, sourceLabels={"LOINC": 2}))


class ArchiveTest(unittest.TestCase):
    def setUp(self):
        temporary = TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.base = Path(temporary.name)
        metadata = b'{"name":"sample","version":"1","license":"MIT"}'
        self.data = tarball([("package/package.json", metadata)])
        self.pkg = npm.inventory.Package("npm", "sample", "1", sha512(self.data).hexdigest(), "MIT")
        self.packages = {self.pkg.purl: self.pkg}
        self.record = {"archives": {self.pkg.purl: {"bytes": len(self.data), "sha512": self.pkg.digest}},
                       "fetchedPlatform": [self.pkg.purl], "membersSha256": {}}
        self.path = npm.verify.tarball(self.base, self.pkg.digest)
        self.path.parent.mkdir(parents=True)
        opener = patch.object(npm.request, "build_opener")
        self.addCleanup(opener.stop)
        self.open = opener.start().return_value.open
        self.response = self.open.return_value.__enter__.return_value
        self.response.geturl.return_value = "https://registry.npmjs.org/sample/-/sample-1.tgz"
        self.response.status = 200
        self.response.read.return_value = self.data

    def test_no_implicit_fetch_or_private_packages(self):
        with self.assertRaisesRegex(ValueError, "Missing"):
            npm.replay(self.record, self.packages, [self.base])
        with self.assertRaisesRegex(ValueError, "Missing"):
            npm.replay(dict(self.record, fetchedPlatform=[]), self.packages, [self.base], True)
        with self.assertRaisesRegex(ValueError, "Unreviewed"):
            npm.fetch(replace(self.pkg, name="@private/unreviewed"), self.record, self.base)
        self.open.assert_not_called()

    def test_verified_download_is_temporary(self):
        self.assertEqual(npm.replay(self.record, self.packages, [self.base], True), 1)
        self.open.assert_called_once_with("https://registry.npmjs.org/sample/-/sample-1.tgz", timeout=30)
        self.response.read.assert_called_once_with(len(self.data) + 1)
        self.assertFalse(self.path.exists())

    def test_redirect_wrong_length_and_corruption_fail(self):
        with self.assertRaisesRegex(ValueError, "redirect"):
            npm.NoRedirect().redirect_request()
        self.response.geturl.return_value = "https://elsewhere.invalid/"
        with self.assertRaisesRegex(ValueError, "response"):
            npm.fetch(self.pkg, self.record, self.base)
        self.response.geturl.return_value = "https://registry.npmjs.org/sample/-/sample-1.tgz"
        for invalid in (self.data[:-1], self.data + b"x", bytes(len(self.data))):
            self.response.read.return_value = invalid
            with self.assertRaisesRegex(ValueError, "download"):
                npm.fetch(self.pkg, self.record, self.base)
        self.assertFalse(self.path.exists())

    def test_cached_digest_manifest_and_symlink_fail_closed(self):
        self.path.write_bytes(self.data)
        self.assertEqual(npm.replay(self.record, self.packages, [self.base], True), 0)
        wrong = replace(self.pkg, licence="ISC")
        with self.assertRaisesRegex(ValueError, "metadata"):
            npm.replay(self.record, {wrong.purl: wrong}, [self.base], True)
        self.path.write_bytes(bytes(len(self.data)))
        with self.assertRaisesRegex(ValueError, "Digest"):
            npm.replay(self.record, self.packages, [self.base], True)
        self.path.rename(self.base / "other")
        self.path.symlink_to(self.base / "other")
        with self.assertRaisesRegex(ValueError, "Linked"):
            npm.replay(self.record, self.packages, [self.base], True)
        self.open.assert_not_called()


if __name__ == "__main__":
    unittest.main()
