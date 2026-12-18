"""Offline inventory and tamper checks. Run directly from the checkout with -B."""

from dataclasses import replace
from hashlib import sha256, sha512
import io
import json
from pathlib import Path
import tarfile
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from zipfile import ZipFile

import inventory as inv
import verify


class InventoryTests(unittest.TestCase):
    def test_inventory_matches_every_selected_lock(self):
        records = list(inv.core(False)) + list(inv.others(False))
        for directory, role in inv.NPM.items():
            records.extend(inv.npm(directory, role, False))
        files = inv.render(records)
        self.assertEqual(files, inv.render(reversed(records)))
        for name, text in files.items():
            self.assertEqual((inv.HERE / name).read_bytes(), text.encode())
        bom = json.loads(files["bridge.cdx.json"])
        self.assertEqual(bom["compositions"][0]["aggregate"], "incomplete")
        refs = [c["purl"] for c in bom["components"]]
        self.assertEqual(refs, sorted({p.purl for p, _ in records}))
        self.assertEqual(refs, [r.split("\t")[0] for r in files["licences.tsv"].splitlines()[1:]])

    def test_runtime_separate_from_readers_and_harnesses(self):
        rows = inv.read("validation/readiness/supply/bridge.cdx.json")["components"]
        required = [c for c in rows if c["scope"] == "required"]
        self.assertEqual(len(required), 13)
        self.assertEqual({c["name"] for c in required if c["purl"].startswith("pkg:npm/")},
                         {"@fontsource-variable/inter", "@fontsource/ibm-plex-mono",
                          "react", "react-dom", "lucide-react", "scheduler"})
        self.assertTrue(all(c["licenses"] and c["hashes"] for c in required))
        self.assertEqual(sum(c["scope"] == "optional" for c in rows), 78)
        self.assertTrue(all(c["scope"] == "excluded" for c in rows if c["name"] in {
            "@types/react", "csstype", "structor", "@helsenorge/refero", "validator_cli"}))
        self.assertTrue(all("hashes" not in c for c in rows if c["purl"].startswith("pkg:nuget/")))

    def test_matching_classpath_and_pom_required(self):
        tree = inv.read("core/dependencies.json")
        with patch.object(inv, "read", return_value=tree):
            tree["children"][0]["children"][0]["version"] = "999"
            with self.assertRaisesRegex(ValueError, "classpath"):
                list(inv.core(False))
            tree["children"][0]["version"] = "999"
            with self.assertRaisesRegex(ValueError, "POM"):
                list(inv.core(False))

    def test_web_metadata_cannot_hide_a_transitive_runtime_package(self):
        root = inv.read("web/package.json")
        lock = inv.read("web/package-lock.json")
        entry = lock["packages"]["node_modules/scheduler"]
        with patch.object(inv, "read", side_effect=[root, lock]):
            entry["dev"] = True
            with self.assertRaisesRegex(ValueError, "runtime"):
                list(inv.npm("web", "web", False))

    def test_web_manifest_registry_digest_and_licence_drift(self):
        with patch.object(Path, "read_bytes", return_value=b'{"packages": {}, "packages": {}}'):
            with self.assertRaisesRegex(ValueError, "Duplicate"):
                inv.read("web/package-lock.json")
        for key, value, reason in [
            ("version", "9.9.9", "exact npm pin"),
            ("resolved", "https://example.invalid/archive", "registry"),
            ("integrity", "sha512-AA==", "SHA-512"),
            ("license", "unknown", "licence"),
        ]:
            with self.subTest(field=key):
                root = inv.read("web/package.json")
                lock = inv.read("web/package-lock.json")
                lock["packages"]["node_modules/react"][key] = value
                with patch.object(inv, "read", side_effect=[root, lock]):
                    with self.assertRaisesRegex(ValueError, reason):
                        list(inv.npm("web", "web", False))

    def test_classifier_and_exact_digest(self):
        pkg = inv.jar("com/test/lib/1/lib-1-data.jar", "f" * 64, "MIT")
        self.assertEqual(pkg.purl, "pkg:maven/com.test/lib@1?classifier=data")
        with self.assertRaisesRegex(ValueError, "Invalid digest"):
            inv.render([(replace(pkg, digest="abc"), "core")])
        with self.assertRaisesRegex(ValueError, "Invalid JAR path"):
            inv.jar("../test/lib/1/lib-1.jar", pkg.digest, "MIT")
        for conflict in (replace(pkg, digest="0" * 64), replace(pkg, licence="ISC")):
            with self.assertRaisesRegex(ValueError, "Conflicting"):
                inv.render([(pkg, "core"), (conflict, "reader-java")])

    def test_uncertainty_preserved(self):
        report = (inv.HERE / "licences.tsv").read_text().splitlines()
        for name, finding in [("DotnetOpenEhr.Terminology", "conflict"), ("validator_cli", "missing"),
                              ("hl7.fhir.no.basis", "missing"), ("%40lhncbc/ucum-lhc", "file-reference"),
                              ("lucide-react", "embedded"), ("fontsource-variable/inter", "font")]:
            self.assertTrue(any(name + "@" in row and row.endswith("\t" + finding) for row in report))


class CacheTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.temp = Path(tmp.name)

    def test_bad_jar_and_wrong_licence(self):
        jar = self.temp / "test.jar"
        with ZipFile(jar, "w") as archive:
            archive.writestr("META-INF/maven/org.slf4j/slf4j-api/pom.xml",
                             "<project><artifactId>slf4j-api</artifactId></project>")
            archive.writestr("META-INF/maven/org.slf4j/slf4j-api/pom.properties",
                             "artifactId=slf4j-api\ngroupId=org.slf4j\nversion=1\n")
            archive.writestr("META-INF/LICENSE.txt", "changed")
        pkg = inv.Package("maven", "slf4j-api", "1", sha256(jar.read_bytes()).hexdigest(), "MIT", "org.slf4j")
        with self.assertRaisesRegex(ValueError, "identity"):
            verify.core(replace(pkg, version="2"), self.temp, jar.name)
        with self.assertRaisesRegex(ValueError, "notice evidence"):
            verify.core(pkg, self.temp, jar.name)
        jar.write_bytes(b"altered")
        with self.assertRaisesRegex(ValueError, "Digest mismatch"):
            verify.core(pkg, self.temp, jar.name)

    def test_built_notices_and_font_required(self):
        pkg = inv.Package("npm", "font", "2", "0" * 128, "OFL-1.1")
        assets = self.temp / "dist/assets"
        folder = self.temp / "node_modules/font"
        assets.mkdir(parents=True)
        (folder / "files").mkdir(parents=True)
        (folder / "LICENSE").write_text("complete terms")
        (folder / "files/font.woff2").write_bytes(b"original")
        (assets / "bundle.js").write_text("font 2 · OFL-1.1\ncomplete terms")
        (assets / "font.woff2").write_bytes(b"original")
        verify.bundle(self.temp, [pkg])
        (assets / "font.woff2").write_bytes(b"modified")
        with self.assertRaisesRegex(ValueError, "WOFF2"):
            verify.bundle(self.temp, [pkg])
        (assets / "bundle.js").write_text("font 2 · OFL-1.1\n")
        with self.assertRaisesRegex(ValueError, "complete licence"):
            verify.bundle(self.temp, [pkg])

    def test_web_archive_hash_and_installed_files(self):
        manifest = b'{"name":"fixture","version":"1","license":"MIT"}'
        files = {"package.json": manifest, "LICENSE": b"Copyright Permission is hereby granted, free of charge"}
        folder = self.temp / "fixture"
        folder.mkdir()
        stream = io.BytesIO()
        with tarfile.open(fileobj=stream, mode="w:gz") as archive:
            for name, data in files.items():
                (folder / name).write_bytes(data)
                member = tarfile.TarInfo("package/" + name)
                member.size = len(data)
                archive.addfile(member, io.BytesIO(data))
        digest = sha512(stream.getvalue()).hexdigest()
        pkg = inv.Package("npm", "fixture", "1", digest, "MIT")
        path = self.temp / "_cacache/content-v2/sha512" / digest[:2] / digest[2:4] / digest[4:]
        path.parent.mkdir(parents=True)
        path.write_bytes(stream.getvalue())
        with patch.dict("os.environ", npm_config_cache=str(self.temp)):
            verify.npm(pkg, folder)
            with self.assertRaisesRegex(ValueError, "differs from lock"):
                verify.npm(replace(pkg, licence="ISC"), folder)
            (folder / "LICENSE").write_bytes(b"altered")
            with self.assertRaisesRegex(ValueError, "differs from archive"):
                verify.npm(pkg, folder)
            (folder / "LICENSE").unlink()
            with self.assertRaisesRegex(ValueError, "missing"):
                verify.npm(pkg, folder)
            path.write_bytes(b"altered")
            with self.assertRaisesRegex(ValueError, "Digest mismatch"):
                verify.npm(pkg, folder)


if __name__ == "__main__":
    unittest.main()
