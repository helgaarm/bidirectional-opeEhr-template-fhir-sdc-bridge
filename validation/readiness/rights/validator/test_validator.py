"""Exercise the offline review and failure paths with synthetic archive members."""
from hashlib import sha256
from importlib.util import module_from_spec, spec_from_file_location
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from zipfile import ZipFile

spec = spec_from_file_location("validator_review", Path(__file__).with_name("check.py"))
review = module_from_spec(spec)
spec.loader.exec_module(review)


class ValidatorReview(unittest.TestCase):
    def setUp(self):
        self.evidence = json.loads((review.HERE / "evidence.json").read_bytes())
        self.pin = json.loads(review.LOCK.read_bytes())["validator"]
        self.cp = review.CLASSPATH.read_bytes()
        self.members = (review.HERE / "members.tsv").read_bytes()
        self.licences = (review.SUPPLY / "licences.tsv").read_text()
        self.components = json.loads((review.SUPPLY / "bridge.cdx.json").read_bytes())["components"]
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name)

    def reconcile(self):
        review.reconcile(self.evidence, self.pin, self.cp, self.members, self.licences, self.components)

    def test_checked_in_evidence_needs_no_archive(self):
        with patch.object(review, "archive", side_effect=AssertionError):
            review.check()
            with self.assertRaises(ValueError):
                review.check(references=self.tmp)

    def test_review_digest_and_inventory_pin(self):
        for name, digest in [("evidence.json", review.REVIEW_SHA256), ("members.tsv", review.MEMBERS_SHA256)]:
            copy = self.tmp / name
            copy.write_bytes((review.HERE / name).read_bytes() + b" ")
            with self.assertRaisesRegex(ValueError, "digest"):
                review.read(copy, digest=digest)

    def test_changed_lock_and_classpath(self):
        self.pin["version"] = "7.0.11"
        with self.assertRaisesRegex(ValueError, "pin"):
            self.reconcile()
        self.pin["version"] = "7.0.10"
        self.cp = self.cp.replace(b"2.13.1", b"2.12.1")
        with self.assertRaisesRegex(ValueError, "classpath"):
            self.reconcile()

    def test_project_declaration_does_not_resolve_bundle(self):
        self.evidence["bundleDeclaration"] = "Apache-2.0"
        with self.assertRaisesRegex(ValueError, "rights"):
            self.reconcile()
        self.evidence["bundleDeclaration"] = None
        self.licences = self.licences.replace("validator\t-\tmissing", "validator\tApache-2.0\tnotices")
        with self.assertRaisesRegex(ValueError, "Licence"):
            self.reconcile()

    def test_scope_changed(self):
        next(c for c in self.components if c["purl"] == self.evidence["purl"])["scope"] = "required"
        with self.assertRaisesRegex(ValueError, "SBOM"):
            self.reconcile()

    def test_missing_relocated_gson_or_notice(self):
        old = "pkg:maven/com.google.code.gson/gson@2.12.1"
        self.evidence["embeddedPurls"].remove(old)
        with self.assertRaisesRegex(ValueError, "coordinates"):
            self.reconcile()
        self.members = self.members.replace(b"notice\tLICENSE\t", b"context\tLICENSE\t")
        with self.assertRaisesRegex(ValueError, "count"):
            self.reconcile()

    def test_nonregular_symlink_and_size(self):
        fifo = self.tmp / "pipe"
        os.mkfifo(fifo)
        with self.assertRaises((OSError, ValueError)):
            review.read(fifo)
        link = self.tmp / "link"
        link.symlink_to(review.LOCK)
        with self.assertRaises(OSError):
            review.read(link)
        with self.assertRaisesRegex(ValueError, "size"):
            review.read(review.LOCK, 1)

    def test_wrong_digest_precedes_zip_parser(self):
        path = self.tmp / "bad.jar"
        path.write_bytes(b"test")
        with patch.object(review, "ZipFile", side_effect=AssertionError):
            with self.assertRaisesRegex(ValueError, "digest"):
                review.archive(path, {"size": 4, "sha256": "0" * 64})

    def test_folded_classpath_and_metadata(self):
        path = self.tmp / "sample.jar"
        with ZipFile(path, "w") as z:
            z.writestr(review.MANIFEST, b"Class-Path: a.jar b.\r\n jar\r\n")
            z.writestr("META-INF/maven/test/cli/pom.properties", b"groupId=test\nartifactId=cli\nversion=1\n")
            z.writestr("sample.tgz", b"opaque bytes")
        facts = dict(classes=0, entries=3, terminologyCacheFiles=0, embeddedMavenPurls=["pkg:maven/test/cli@1"])
        with ZipFile(path) as z:
            inventory = review.inventory(z)
            self.assertIn(b"nested\tsample.tgz", inventory)
            review.inspect(z, facts, b"pin\na.jar\nb.jar\n", inventory)
            with self.assertRaisesRegex(ValueError, "Manifest"):
                review.inspect(z, facts, b"pin\na.jar\n", inventory)

    def test_compare_reference_bytes_and_native_files(self):
        ref = self.tmp / "sample.jar"
        with ZipFile(ref, "w") as z:
            for name in review.SAMPLES:
                z.writestr(name, b"synthetic")
            z.writestr("META-INF/maven/test/ref/pom.properties", b"groupId=test\nartifactId=ref\nversion=1\n")
            z.writestr("native.so", b"native")
            z.writestr("module-info.class", b"excluded")
        pin = dict(purl="pkg:maven/test/ref@1", url=ref.as_uri(), size=ref.stat().st_size,
                   sha256=sha256(ref.read_bytes()).hexdigest(),
                   matchedClasses=len(review.SAMPLES), matchedNative=1)
        with ZipFile(ref) as z:
            review.compare(z, [pin], self.tmp)
            with self.assertRaisesRegex(ValueError, "identities"):
                review.compare(z, [dict(pin, purl="pkg:maven/test/ref@2")], self.tmp)
        with ZipFile(self.tmp / "changed.jar", "w") as changed:
            for name in review.SAMPLES:
                changed.writestr(name, b"synthetic")
            changed.writestr("native.so", b"changed")
            with self.assertRaisesRegex(ValueError, "mismatch"):
                review.compare(changed, [pin], self.tmp)


if __name__ == "__main__":
    unittest.main()
