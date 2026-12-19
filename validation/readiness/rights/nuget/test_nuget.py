"""Offline controls use synthetic ZIPs and never restore or execute third-party code."""

from base64 import b64encode
from hashlib import sha256, sha512
from io import BytesIO
import json
from pathlib import Path
import struct
from tempfile import TemporaryDirectory
import unittest
from zipfile import ZipFile, ZipInfo

import check as nuget


def synthetic_archive(signature=b"mock", license_file=b"sample", declaration="MIT"):
    xml = f"""<package><metadata>
        <id>Example</id><version>1</version>
        <license type="expression">{declaration}</license>
        <repository url="example" commit="abc" />
        </metadata></package>"""
    buf = BytesIO()
    with ZipFile(buf, "w") as archive:
        archive.writestr(ZipInfo("Example.nuspec"), xml)
        archive.writestr(ZipInfo("LICENSE"), license_file)
    unsigned = buf.getvalue()
    with ZipFile(buf, "a") as archive:
        archive.writestr(ZipInfo(nuget.SIGNATURE), signature)
    return unsigned, buf.getvalue()


class NuGetReviewTests(unittest.TestCase):
    def setUp(self):
        self.review = nuget.read_review(nuget.HERE / "evidence.json")

    def test_checked_in_review(self):
        nuget.check()
        self.assertEqual(len(self.review["schemaResources"]["files"]), 10)
        self.assertEqual(len(self.review["terminologyResources"]["files"]), 14)
        self.assertFalse(self.review["terminologyResources"]["packagedNotice"])

    def test_changed_disposition_fails_offline(self):
        with TemporaryDirectory() as directory:
            path = Path(directory) / "modified.json"
            self.review["terminologyResources"]["disposition"] = "cleared"
            path.write_text(json.dumps(self.review))
            with self.assertRaisesRegex(ValueError, "review changed"):
                nuget.read_review(path)

    def test_wrong_finding_or_missing_item(self):
        lock = nuget.ROOT / "comparison/dotnet/packages.lock.json"
        locked = json.loads(lock.read_bytes())["dependencies"]["net10.0"]
        result = json.loads((nuget.ROOT / "comparison/results/dotnet.json").read_bytes())
        self.review["packages"][-1]["finding"] = "notices"
        with self.assertRaisesRegex(ValueError, "Terminology"):
            nuget.reconcile(self.review, locked, result, [])
        self.review["packages"].pop()
        with self.assertRaisesRegex(ValueError, "package set"):
            nuget.reconcile(self.review, locked, result, [])

    def test_signed_and_unsigned_hashes_have_different_scope(self):
        unsigned, raw = synthetic_archive()
        with ZipFile(BytesIO(raw)) as archive:
            self.assertEqual(nuget.content_hash(raw, archive), b64encode(sha512(unsigned).digest()).decode())
        _, changed = synthetic_archive(signature=b"changed")
        with self.assertRaisesRegex(ValueError, "Wrong signed archive"):
            nuget.check_archive(changed, "Example", {}, {"signedArchiveSha256": sha256(raw).hexdigest()}, {})

    def test_repacked_or_misdeclared_package(self):
        unsigned, raw = synthetic_archive()
        item = {"signedArchiveSha256": sha256(raw).hexdigest(), "declaration": "MIT"}
        dep = {"resolved": "1", "contentHash": b64encode(sha512(unsigned).digest()).decode()}
        review = {"licenseFile": {"sha256": sha256(b"sample").hexdigest()},
                  "repository": "example", "sourceRevision": "abc"}
        nuget.check_archive(raw, "Example", dep, item, review)
        item["declaration"] = "Apache-2.0"
        with self.assertRaisesRegex(ValueError, "declaration"):
            nuget.check_archive(raw, "Example", dep, item, review)
        _, altered = synthetic_archive(license_file=b"changed")
        item["signedArchiveSha256"] = sha256(altered).hexdigest()
        with self.assertRaisesRegex(ValueError, "lock contentHash"):
            nuget.check_archive(altered, "Example", dep, item, review)

    def test_unsigned_archive_fails(self):
        unsigned, _ = synthetic_archive()
        with ZipFile(BytesIO(unsigned)) as archive, self.assertRaisesRegex(ValueError, "signature layout"):
            nuget.content_hash(unsigned, archive)

    def test_resource_name_alone_cannot_match(self):
        data = b"synthetic"
        pin = {"item": {"size": len(data), "gitBlob": nuget.git_blob(data)}}
        payload = b"test.item" + struct.pack("<I", len(data)) + data
        nuget.check_resources(payload, "test.", pin)
        with self.assertRaisesRegex(ValueError, "Resource bytes"):
            nuget.check_resources(payload[:-1] + b"X", "test.", pin)
        with self.assertRaisesRegex(ValueError, "Missing resource"):
            nuget.check_resources(payload, "other.", pin)

    def test_cache_is_explicit_and_rejects_links(self):
        with TemporaryDirectory() as directory:
            base = Path(directory)
            with self.assertRaises(FileNotFoundError):
                nuget.check(base)
            (base / "dotnetopenehr.archetypes").symlink_to(base, target_is_directory=True)
            version = self.review["packages"][0]["purl"].split("@")[1]
            target = base / version / f"dotnetopenehr.archetypes.{version}.nupkg"
            target.parent.mkdir()
            target.write_bytes(b"dummy")
            with self.assertRaisesRegex(ValueError, "Unsafe archive"):
                nuget.check(base)


if __name__ == "__main__":
    unittest.main()
