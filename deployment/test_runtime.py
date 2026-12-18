"""Offline refusal controls for the synthetic runtime wrapper. No daemon or package downloads."""
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import runtime


class RuntimeChecks(unittest.TestCase):
    def test_changed_cache_bytes_do_not_reach_build(self):
        with TemporaryDirectory() as folder:
            work = Path(folder)
            source = work / "jar"
            source.write_bytes(b"different")
            with self.assertRaises(ValueError):
                runtime.copy(source, work / "target", "0" * 64)

    def test_no_staging_from_symlinks(self):
        with TemporaryDirectory() as folder:
            work = Path(folder)
            source = work / "source"
            source.write_bytes(b"synthetic")
            link = work / "alias"
            link.symlink_to(source)
            with self.assertRaises(ValueError):
                runtime.copy(link, work / "target")

    def test_remote_daemon_is_refused_before_build(self):
        with patch.dict(os.environ, DOCKER_HOST="tcp://example.invalid:2376"), \
                patch.object(subprocess, "check_output") as invoke:
            with self.assertRaises(SystemExit):
                runtime.docker(None, False)
            invoke.assert_not_called()

    def test_reproduction_mismatch_prevents_run(self):
        images = ["sha256:" + char * 64 for char in ("a", "b")]
        with TemporaryDirectory() as folder, patch.dict(os.environ, DOCKER_HOST="unix:///local"), \
                patch.object(subprocess, "check_output", side_effect=images), \
                patch.object(subprocess, "run") as run, patch("builtins.print"):
            with self.assertRaises(SystemExit):
                runtime.docker(Path(folder), True)
            run.assert_not_called()

    def test_unexpected_input_is_redacted(self):
        result = subprocess.run(["python3", runtime.__file__, "DO-NOT-ECHO"], capture_output=True, timeout=10)
        self.assertEqual(result.returncode, 2)
        self.assertEqual(result.stdout, b"")
        self.assertNotIn(b"DO-NOT-ECHO", result.stderr)


if __name__ == "__main__":
    unittest.main()
