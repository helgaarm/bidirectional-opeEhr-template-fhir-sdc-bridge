"""Prove that transient rate limits do not bypass the pinned validator cache."""
from hashlib import sha256
from io import BytesIO
from pathlib import Path
import runpy
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from urllib.error import HTTPError

ROOT = Path(__file__).resolve().parents[2]
JAVA = runpy.run_path(str(ROOT / "scripts/comparison-java.py"))
JAR = JAVA["jar"]
NAME = "org/example/fixture/1.0/fixture-1.0.jar"
URL = JAVA["CENTRAL"] + NAME
PIN = {"jar": NAME, "sha256": sha256(b"fixture").hexdigest()}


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
        self.client.side_effect = [error(429, "6"), error(503), BytesIO(b"fixture")]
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


if __name__ == "__main__":
    unittest.main()
