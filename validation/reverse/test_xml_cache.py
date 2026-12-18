"""Offline controls for schema delivery. No downloads and no model inputs."""
from hashlib import sha256
from pathlib import Path
import runpy
import subprocess
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
API = runpy.run_path(str(ROOT / "scripts/prepare-xml-cache.py"))
PREPARE = API["prepare"]
DATA = b"synthetic schema"
DIGEST = sha256(DATA).hexdigest()


class XmlCacheTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.cache = Path(directory.name).resolve() / "new-cache"
        self.fetch = self.enterContext(patch.object(subprocess, "check_output"))

    def test_only_reviewed_revisions_and_expected_sets(self):
        opt, instances, formats = (API["plan"](s) for s in ("opt", "instances", "formats"))
        self.assertEqual(len(opt), 5)
        self.assertEqual(set(instances) - set(opt), {"v1/Composition.xsd", "v1/Content.xsd", "v1/Structure.xsd"})
        self.assertEqual(set(formats) - set(opt), {"CompositionTemplate-1.0.1.xsd"})
        self.assertEqual(set(opt), set(formats) & set(instances))
        for key, (url, digest) in (instances | formats).items():
            self.assertRegex(digest, r"^[0-9a-f]{64}$")
            self.assertRegex(url, r"^https://raw\.githubusercontent\.com/openEHR/specifications-ITS-XML/"
                                  r"[0-9a-f]{40}/components/(ALL|OET/Release-1\.0\.1)/[A-Za-z]+\.xsd$")
        with self.assertRaises(ValueError):
            PREPARE(self.cache, "other")
        self.fetch.assert_not_called()

    def test_verified_complete_set_only(self):
        fake = {"v1/One.xsd": ("https://example.invalid/one", DIGEST),
                "v1/Two.xsd": ("https://example.invalid/two", DIGEST)}
        with patch.dict(PREPARE.__globals__, plan=lambda scope: fake):
            for bad in (b"changed", b"", b"x" * (API["LIMIT"] + 1), subprocess.TimeoutExpired("curl", 1)):
                self.fetch.side_effect = [DATA, bad]
                with self.assertRaises((ValueError, subprocess.TimeoutExpired)):
                    PREPARE(self.cache, "opt")
                self.assertFalse(self.cache.exists())
            self.fetch.side_effect = [DATA, DATA]
            self.assertEqual(PREPARE(self.cache, "opt"), 2)
            self.assertTrue(all((self.cache / path).read_bytes() == DATA for path in fake))
            command = self.fetch.call_args.args[0]
            self.assertEqual(command[1], "-qfsS")
            self.assertEqual(command[command.index("--proto") + 1], "=https")
            self.assertNotIn("-L", command)
            self.assertNotIn("--location", command)

    def test_refuse_existing_linked_or_checkout_cache(self):
        self.cache.mkdir()
        link = self.cache.parent / "linked"
        link.symlink_to(self.cache, target_is_directory=True)
        for path in (self.cache, link, link / "nested", ROOT / ".cache/new", Path("relative")):
            with self.assertRaises(ValueError):
                PREPARE(path, "opt")
        self.fetch.assert_not_called()


if __name__ == "__main__":
    unittest.main()
