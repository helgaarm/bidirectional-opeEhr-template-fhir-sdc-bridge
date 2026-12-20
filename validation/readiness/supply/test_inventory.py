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
        self.assertEqual(sum(c["scope"] == "optional" for c in rows), 83)
        self.assertEqual(sum(c["scope"] == "excluded" for c in rows), 203)
        self.assertTrue(all(c["scope"] == "excluded" for c in rows if c["name"] in {
            "@types/react", "csstype", "structor", "@helsenorge/refero", "validator_cli"}))
        self.assertTrue(all("hashes" not in c for c in rows if c["purl"].startswith("pkg:nuget/")))

    def test_workbench_modes_require_only_their_own_inputs(self):
        registry = {c["purl"]: c for c in inv.read("validation/readiness/supply/bridge.cdx.json")["components"]}
        for mode, sizes in (("base", (13, 46)), ("formats", (96, 52))):
            report = inv.read(f"validation/readiness/supply/workbench-{mode}.cdx.json")
            self.assertEqual(report["compositions"][0]["aggregate"], "incomplete")
            rows = report["components"]
            self.assertEqual(len({c["bom-ref"] for c in rows}), len(rows))
            self.assertTrue(all(c["scope"] == "required" for c in rows))
            refs = {c["purl"] for c in rows if "purl" in c}
            self.assertEqual((len(refs), len(rows) - len(refs)), sizes)
            examples = {c["bom-ref"].removeprefix("example:"): c["name"] for c in rows
                        if c["bom-ref"].startswith("example:")}
            self.assertEqual(examples, inv.read("web/server/examples.json"))
            scopes = {"required", "optional"} if mode == "formats" else {"required"}
            self.assertEqual(refs, {p for p, c in registry.items() if c["scope"] in scopes})
            self.assertEqual({c["name"] for c in rows if c.get("purl", "").startswith("pkg:pypi/")},
                             set(inv.PYTHON) if mode == "formats" else set())
            for item in rows:
                if "purl" in item:
                    self.assertEqual(item["hashes"], registry[item["purl"]]["hashes"])
                    roles = {p["value"] for p in item["properties"] if p["name"] == "bridge:use"}
                    allowed = {"core", "web"}
                    if mode == "formats":
                        allowed.update(("reader-java", "reader-python"))
                    self.assertTrue(roles and roles <= allowed)
                elif item["bom-ref"].startswith("example:"):
                    self.assertEqual(item["hashes"][0]["content"], sha256((inv.ROOT / item["name"]).read_bytes()).hexdigest())
                else:
                    self.assertEqual(mode, "formats")
                    self.assertTrue(item["bom-ref"].startswith("reader-xsd:"))
                    self.assertNotIn("licenses", item)

    def test_workbench_rejects_untrusted_example_locations(self):
        for bad in ("../outside.json", "/etc/passwd", "web/../README.md"):
            with patch.object(inv, "read", return_value={"example": bad}), self.assertRaises(ValueError):
                list(inv.workbench_files(False))

    def test_shared_annotations_and_distinct_parsers(self):
        rows = inv.read("validation/readiness/supply/bridge.cdx.json")["components"]
        aliases = [c for c in rows if c["name"] == "jackson-annotations"]
        self.assertEqual(len(aliases), 1)
        item = aliases[0]
        self.assertEqual((item["scope"], item["version"]), ("required", "2.22"))
        self.assertEqual({p["value"] for p in item["properties"] if p["name"] == "bridge:use"},
                         {"core", "reader-java"})
        self.assertEqual({p["name"]: p["value"] for p in item["properties"] if p["name"] != "bridge:use"},
                         {"bridge:declared-license:core": "Apache-2.0",
                          "bridge:declared-license:reader-java": "The Apache Software License, Version 2.0"})
        for name in ("jackson-core", "jackson-databind"):
            self.assertEqual({(c["group"], c["version"], c["scope"]) for c in rows if c["name"] == name},
                             {("com.fasterxml.jackson.core", "2.22.4", "required"),
                              ("com.fasterxml.jackson.core", "2.18.13", "optional"),
                              ("tools.jackson.core", "3.1.8", "optional")})

    def test_maven_alias_cannot_mask_conflicts(self):
        core = inv.Package("maven", "lib", "1", "a" * 64, "Apache-2.0", "test")
        alias = replace(core, licence="The Apache Software License, Version 2.0")
        for other in (replace(alias, digest="b" * 64), replace(alias, licence=None),
                      replace(alias, licence="The Apache Software License, Version 2.0; GPL")):
            with self.assertRaisesRegex(ValueError, "Conflicting"):
                inv.render([(core, "core"), (other, "reader-java")])
        with self.assertRaisesRegex(ValueError, "Conflicting"):
            inv.render([(core, "core"), (alias, "core")])

    def test_separate_renderer_and_mapper_locks(self):
        base = "validation/helsenorge/"
        self.assertFalse((inv.ROOT / base / "refero/structor/package-lock.json").exists())
        renderer = list(inv.npm(base + "refero", "refero-test", False))
        mapper = list(inv.npm(base + "structor", "structor-mapper", False))
        self.assertEqual((len(renderer), len(mapper)), (143, 60))
        self.assertEqual([p.version for p, _ in renderer if p.name == "@helsenorge/refero"], ["26.0.14"])
        self.assertFalse({"@helsenorge/refero", "dompurify", "csv-parse"} & {p.name for p, _ in mapper})
        self.assertEqual({(p.name, p.version) for p, _ in renderer if p.finding() == "file-reference"},
                         set(verify.REFERENCES))
        current = inv.read("validation/readiness/supply/bridge.cdx.json")["components"]
        for records, use in [(renderer, "refero-test"), (mapper, "structor-mapper")]:
            refs = {c["purl"] for c in current if c["purl"].startswith("pkg:npm/")
                    and {"name": "bridge:use", "value": use} in c["properties"]}
            self.assertEqual(refs, {p.purl for p, _ in records})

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

    def test_embedded_reader_metadata_drift(self):
        jar = self.temp / "reader.jar"
        with ZipFile(jar, "w") as archive:
            archive.writestr("META-INF/maven/org.sample/library/pom.properties",
                             "groupId=org.sample\nversion=1\nartifactId=library\n")
            archive.writestr("META-INF/maven/org.sample/library/pom.xml",
                             "<project><licenses><license><name>MIT</name></license></licenses></project>")
        pkg = inv.Package("maven", "library", "1", sha256(jar.read_bytes()).hexdigest(), "MIT", "org.sample")
        verify.reader(pkg, jar)
        with self.assertRaisesRegex(ValueError, "identity"):
            verify.reader(replace(pkg, version="2"), jar)
        with self.assertRaisesRegex(ValueError, "POM licence"):
            verify.reader(replace(pkg, licence="ISC"), jar)

    def test_npm_archives_and_licence_reference_drift(self):
        manifest = b'{"name":"test","version":"1","license":"SEE LICENSE IN LICENSE.md"}'
        stream = io.BytesIO()
        with tarfile.open(fileobj=stream, mode="w:gz") as archive:
            for name, data in [("package.json", manifest), ("LICENSE.md", b"terms")]:
                member = tarfile.TarInfo("package/" + name)
                member.size = len(data)
                archive.addfile(member, io.BytesIO(data))
        pkg = inv.Package("npm", "test", "1", sha512(stream.getvalue()).hexdigest(), "SEE LICENSE IN LICENSE.md")
        archives = verify.NpmArchives([self.temp])
        archives.check(pkg, platform_only=True)
        self.assertEqual(archives.absent, {pkg})
        with self.assertRaisesRegex(ValueError, "Missing npm archive"):
            archives.check(pkg, platform_only=False)
        path = verify.tarball(self.temp, pkg.digest)
        path.parent.mkdir(parents=True)
        path.write_bytes(stream.getvalue())
        with self.assertRaisesRegex(ValueError, "Archive metadata"):
            archives.check(replace(pkg, version="2"), False)
        with patch.dict(verify.REFERENCES, {("test", "1"): sha256(b"other terms").hexdigest()}):
            with self.assertRaisesRegex(ValueError, "licence file"):
                archives.check(pkg, False)
        with patch.dict(verify.REFERENCES, {("test", "1"): sha256(b"terms").hexdigest()}):
            archives.check(pkg, False)
        self.assertEqual(archives.checked, {pkg})
        self.assertFalse(archives.absent)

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
