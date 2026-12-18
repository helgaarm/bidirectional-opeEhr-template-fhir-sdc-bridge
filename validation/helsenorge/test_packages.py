"""Offline tests. The integration test uses the documented, prefilled package cache."""
from copy import deepcopy
import gzip
import io
import json
import os
from pathlib import Path
import tarfile
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

if __package__:
    from . import packages
else:
    import packages


def archive(*entries):
    buf = io.BytesIO()
    with tarfile.open(mode="w:gz", fileobj=buf) as tar:
        for path, value in entries:
            member = tarfile.TarInfo(path)
            if value is None:
                member.type = tarfile.SYMTYPE
                member.linkname = "../other"
                tar.addfile(member)
            else:
                member.size = len(value)
                tar.addfile(member, io.BytesIO(value))
    return buf.getvalue()


class PackageChecks(unittest.TestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.cache = Path(directory.name)
        self.lock, _ = packages.load_lock()
        self.sdf, self.basis, self.nhn = self.lock["packages"]
        self.source = self.cache / self.sdf["archive"]

    def test_offline_missing_corrupt_and_symlink_never_download(self):
        with patch.object(packages.subprocess, "run") as run:
            with self.assertRaisesRegex(SystemExit, "Missing"):
                packages.verify(self.cache)
            self.source.write_bytes(b"wrong digest")
            with self.assertRaisesRegex(SystemExit, "digest mismatch"):
                packages.verify(self.cache, fetch=True)
            self.source.rename(self.cache / "other")
            self.source.symlink_to("other")
            with self.assertRaisesRegex(SystemExit, "symlink"):
                packages.verify(self.cache, fetch=True)
            run.assert_not_called()

    def test_download_cannot_replace_cache_before_hash_check(self):
        def fake_curl(args, **kwargs):
            self.assertEqual(args[0:4], ["curl", "-qfsS", "--proto", "=https"])
            self.assertIn("--max-filesize", args)
            self.assertIn("--max-time", args)
            self.assertIn(self.sdf["url"], args)
            Path(args[-1]).write_bytes(b"unverified")

        with patch.object(packages.subprocess, "run", side_effect=fake_curl):
            with self.assertRaisesRegex(SystemExit, "digest mismatch"):
                packages.verify(self.cache, fetch=True)
        self.assertEqual(list(self.cache.iterdir()), [])

    def test_reject_changed_lock_source_before_network(self):
        altered = self.cache / "bad.lock"
        with patch.object(packages, "LOCK", altered), patch.object(packages.subprocess, "run") as run:
            for key, value in [("url", "https://example.invalid/"), ("archive", "../other"),
                               ("version", "latest"), ("role", "draft-sdf")]:
                changed = deepcopy(self.lock)
                changed["packages"][2][key] = value
                altered.write_text(json.dumps(changed))
                with self.assertRaisesRegex(SystemExit, "package source"):
                    packages.verify(self.cache, fetch=True)
                with self.assertRaisesRegex(SystemExit, "package source"):
                    packages.archive_bytes(self.cache, changed["packages"][2], fetch=True)
            run.assert_not_called()

    def test_reject_unsafe_duplicate_and_oversized_members(self):
        good = ("package/a.json", b"{}")
        for raw in (archive(("package/../a.json", b"{}")), archive(("/abs", b"{}")),
                    archive(("package/link", None)), archive(good, good),
                    archive(("package/huge", bytes(262145))), gzip.compress(bytes(2097153))):
            with self.assertRaises(SystemExit):
                list(packages.members(raw))

    def test_duplicate_json_keys(self):
        with self.assertRaisesRegex(SystemExit, "Duplicate JSON key"):
            packages.inspect(archive(("package/x.json", b'{"type":1,"type":2}')), self.basis)

    def test_context_inventory_hash_metadata_and_profile_detection(self):
        # A synthetic, reduced package exercises checks below the archive digest gate.
        pin = deepcopy(self.basis)
        pin["structureDefinitions"] = 1
        manifest = json.dumps({key: pin[key] for key in ("name", "version", "dependencies", "fhirVersions")}).encode()
        pin["manifestSha256"] = packages.digest(manifest)
        art = pin["artifacts"][0]
        definition = {k: v for k, v in art.items() if k not in ("member", "sha256")}
        data = json.dumps({"resourceType": "StructureDefinition", **definition}).encode()
        art["sha256"] = packages.digest(data)
        entries = (("package/package.json", manifest), (art["member"], data))
        raw = archive(*entries)
        self.assertEqual(packages.inspect(raw, pin), {art["member"]: data})
        for key, value in (("dependencies", {}), ("manifestSha256", "-"), ("version", "dev")):
            with self.assertRaisesRegex(SystemExit, "manifest mismatch"):
                packages.inspect(raw, {**pin, key: value})
        for key in ("sha256", "url", "version", "status", "baseDefinition", "fhirVersion"):
            with self.assertRaisesRegex(SystemExit, "StructureDefinition mismatch"):
                packages.inspect(raw, {**pin, "artifacts": [{**art, key: "-"}]})
        form = b'{"resourceType":"StructureDefinition","type":"QuestionnaireResponse"}'
        with self.assertRaisesRegex(SystemExit, "profile inventory"):
            packages.inspect(archive(*entries, ("package/unrelated-name.json", form)),
                             {**pin, "structureDefinitions": 2})

    def test_verified_archives_and_definition_scope(self):
        cache = Path(os.environ.get("POC_CACHE", ".cache/hl7"))
        if not (cache / self.sdf["archive"]).exists():
            self.skipTest("Prepare the package cache with packages.py --fetch")
        with patch.object(packages.subprocess, "run") as run:
            report = packages.verify(cache)
            self.assertEqual(packages.verify(cache, fetch=True), report)
            data = packages.read_sdf(cache)
            run.assert_not_called()
        self.assertEqual([p["verifiedArtifacts"] for p in report["packages"]], [12, 1, 1])
        self.assertEqual([p["structureDefinitions"] for p in report["packages"]], [29, 35, 25])
        self.assertEqual(len(report["unresolvedConflicts"]), 2)
        expected = {a["member"]: a["sha256"] for a in self.sdf["artifacts"]
                    if a["url"].startswith(packages.SDF)}
        self.assertEqual({path: packages.digest(value) for path, value in data.items()}, expected)
        self.assertEqual(len(expected), 11)
        conflicts = self.lock["conflicts"]
        conflicts[0]["prose"] = conflicts[0]["sdf"]
        raw = packages.archive_bytes(cache, self.sdf)
        with self.assertRaisesRegex(SystemExit, "conflict"):
            packages.sdf_definitions(packages.inspect(raw, self.sdf), conflicts)


if __name__ == "__main__":
    unittest.main()
