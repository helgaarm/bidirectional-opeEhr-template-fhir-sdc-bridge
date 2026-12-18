"""Offline boundary checks. Use the same trusted caches as validate-reverse-opt.py."""
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "scripts/validate-reverse-opt.py"
INPUT = ROOT / "examples/reverse/inputs/medication-intake.json"
RESULT = ROOT / "examples/reverse/generated-intake.json"


class RefusalTests(unittest.TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.work = Path(folder.name)
        self.envelope = self.work / "sentinel.json"
        self.output = self.work / "templates"

    def refused(self, *args, reason):
        run = subprocess.run([sys.executable, SCRIPT, *args], cwd=ROOT, capture_output=True, timeout=180)
        self.assertNotEqual(run.returncode, 0)
        self.assertEqual(run.stdout, b"")
        self.assertIn(reason, run.stderr)
        self.assertNotIn(b"sentinel", run.stderr.lower())
        self.assertFalse(self.output.exists())

    def test_existing_directory_and_local_export(self):
        self.refused("--wt-dir", self.work, RESULT, reason=b"directory must be new")
        self.refused("--source", INPUT, "--wt-dir", self.output, RESULT, reason=b"No Web Template export")

    def test_symlink(self):
        self.envelope.symlink_to(RESULT)
        self.refused("--wt-dir", self.output, self.envelope, reason=b"regular local files")

    def test_duplicate_input_and_malformed_utf8(self):
        self.envelope.write_bytes(b'{"sentinel":1,"sentinel":2}')
        self.refused("--wt-dir", self.output, self.envelope, reason=b"Duplicate input key")
        self.envelope.write_bytes(b'sentinel\xff')
        self.refused("--wt-dir", self.output, self.envelope, reason=b"OPT validation failed")

    def test_forged_opt_with_recomputed_digest(self):
        draft = json.loads(RESULT.read_bytes())
        opt = draft["opt"]
        opt["xml"] = opt["xml"].replace("Questionnaire responses", "sentinel")
        opt["sha256"] = sha256(opt["xml"].encode()).hexdigest()
        self.envelope.write_text(json.dumps(draft), encoding="utf-8")
        self.refused("--wt-dir", self.output, self.envelope, reason=b"Unexpected synthetic fixture")
        self.refused("--source", INPUT, self.envelope, reason=b"Reverse conversion replay failed")

    def test_edited_source_bytes(self):
        self.envelope.write_bytes(INPUT.read_bytes() + b"\n")
        self.refused("--source", self.envelope, RESULT, reason=b"Reverse conversion replay failed")


if __name__ == "__main__":
    unittest.main()
