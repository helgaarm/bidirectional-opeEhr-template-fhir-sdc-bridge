"""Exercise cache and acquisition boundaries without loading or downloading Java code."""
from hashlib import sha256
from io import BytesIO
import os
from pathlib import Path
import runpy
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from urllib.error import HTTPError
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[2]
JAVA = runpy.run_path(str(ROOT / "scripts/comparison-java.py"))
JAR = JAVA["jar"]
LOCKED = JAVA["JARS"]
NAME = "org/example/fixture/1.0/fixture-1.0.jar"
URL = JAVA["CENTRAL"] + NAME
fixture = BytesIO()
with ZipFile(fixture, "w") as archive:
    archive.writestr("META-INF/MANIFEST.MF", b"Manifest-Version: 1.0\r\n\r\n")
PIN = {"jar": NAME, "sha256": sha256(fixture.getvalue()).hexdigest()}


def error(code, retry=""):
    return HTTPError(URL, code, "Synthetic HTTP failure", {"Retry-After": retry}, BytesIO())


class AcquisitionTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.base = Path(temp.name).resolve()
        self.sleep = self.enterContext(patch.object(JAVA["time"], "sleep"))
        self.client = self.enterContext(patch("urllib.request.OpenerDirector.open"))

    def test_transient_limit_then_verified_bytes(self):
        self.client.side_effect = [error(429, "6"), error(503), BytesIO(fixture.getvalue())]
        self.assertEqual(JAR(PIN, self.base, True), str(self.base / NAME))
        self.assertEqual([s.args[0] for s in self.sleep.call_args_list], [6, 4])
        self.assertEqual([c.args[0] for c in self.client.call_args_list], [URL] * 3)
        self.assertEqual(JAR(PIN, self.base, False), str(self.base / NAME))
        self.assertEqual(self.client.call_count, 3)

    def test_limit_is_bounded(self):
        self.client.side_effect = [error(429) for _ in range(5)]
        with self.assertRaises(HTTPError):
            JAR(PIN, self.base, True)
        self.assertEqual(self.client.call_count, 5)
        self.assertFalse((self.base / NAME).exists())

    def test_no_retry_on_permanent_error_or_changed_bytes(self):
        self.client.side_effect = [error(404), error(429, "3600"), BytesIO(b"changed")]
        for exception in (HTTPError, HTTPError, ValueError):
            with self.assertRaises(exception):
                JAR(PIN, self.base, True)
        self.sleep.assert_not_called()
        self.assertFalse((self.base / NAME).exists())

    def test_unsafe_classpath_entries_fail_before_fetch(self):
        for name in ("/" + NAME, "../" + NAME, NAME + ":extra.jar", "a/../../b.jar", "a/\nb.jar"):
            with self.assertRaises(ValueError):
                JAR({**PIN, "jar": name}, self.base, True)
        for cache in (Path("."), self.base / "part:other", self.base / "bad\ncache"):
            with self.assertRaises(ValueError):
                JAR(PIN, cache, True)
        (self.base / "org").symlink_to(self.base)
        with self.assertRaises(ValueError):
            JAR(PIN, self.base, True)
        self.client.assert_not_called()

    def test_cache_must_be_a_bounded_regular_archive(self):
        jar = self.base / NAME
        jar.parent.mkdir(parents=True)
        jar.write_bytes(fixture.getvalue())
        with self.assertRaises(ValueError):
            LOCKED["verify"](jar, PIN["sha256"], limit=jar.stat().st_size - 1)
        with self.assertRaises(ValueError):
            JAR({**PIN, "sha256": "0" * 64}, self.base, True)
        for content in (b"", b"not a jar"):
            jar.write_bytes(content)
            with self.assertRaises(ValueError):
                LOCKED["verify"](jar, sha256(content).hexdigest())
        jar.unlink()
        os.mkfifo(jar)
        with self.assertRaises(ValueError):
            JAR(PIN, self.base, True)
        jar.unlink()
        jar.symlink_to(self.base / "missing")
        with self.assertRaises(ValueError):
            JAR(PIN, self.base, True)
        self.client.assert_not_called()

    def test_manifest_refusal_does_not_publish_or_leave_temporary_file(self):
        data = BytesIO()
        with ZipFile(data, "w") as archive:
            archive.writestr("META-INF/MANIFEST.MF",
                             b"Manifest-Version: 1.0\r\ncLaSS-paTh: oth\r\n er.jar\r\n\r\n")
        self.client.return_value = BytesIO(data.getvalue())
        with self.assertRaisesRegex(ValueError, "manifest"):
            JAR({**PIN, "sha256": sha256(data.getvalue()).hexdigest()}, self.base, True)
        self.assertEqual(list((self.base / NAME).parent.iterdir()), [])

    def test_only_locked_jaxb_can_name_an_absent_neighbour(self):
        path = self.base / NAME
        path.parent.mkdir(parents=True)
        with ZipFile(path, "w") as archive:
            archive.writestr("META-INF/MANIFEST.MF", b"Manifest-Version: 1.0\nClass-Path: jaxb-api.jar\n\n")
        digest = sha256(path.read_bytes()).hexdigest()
        with self.assertRaisesRegex(ValueError, "manifest"):
            LOCKED["verify"](path, digest)
        with patch.dict(LOCKED["check_manifest"].__globals__, JAXB_CORE=digest):
            LOCKED["verify"](path, digest)
            neighbour = path.with_name("jaxb-api.jar")
            neighbour.touch()
            with self.assertRaisesRegex(ValueError, "manifest"):
                LOCKED["verify"](path, digest)
            neighbour.unlink()
            neighbour.symlink_to(self.base / "missing")
            with self.assertRaisesRegex(ValueError, "manifest"):
                LOCKED["verify"](path, digest)

    def test_core_hides_invalid_cache_path(self):
        result = subprocess.run([sys.executable, ROOT / "scripts/core.py", "--m2",
                                 self.base / "DO-NOT-ECHO:cache", "classpath"], timeout=10, capture_output=True)
        self.assertEqual(result.returncode, 1)
        self.assertEqual(result.stdout, b"")
        self.assertEqual(result.stderr, b"Invalid locked Java dependency or cache.\n")


if __name__ == "__main__":
    unittest.main()
