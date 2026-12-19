"""Offline refusal controls for the synthetic runtime wrapper. No daemon or package downloads."""
from hashlib import sha256
import lzma
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import noble
import runtime


class NobleChecks(unittest.TestCase):
    def test_fixed_snapshot_and_signer(self):
        data = noble.lock()
        urls = [url for _, url, _ in noble.sources(data)]
        self.assertEqual(len(set(urls)), 9)
        self.assertTrue(all(url.startswith("https://snapshot.ubuntu.com/ubuntu/20261219T070000Z/") for url in urls))
        with patch.object(noble, "LOCK") as altered:
            altered.read_bytes.return_value = (noble.HERE / "noble.lock.json").read_bytes().replace(
                data["signer"].encode(), b"0" * 40)
            with self.assertRaises(ValueError):
                noble.lock()
        data["packages"]["dpkg"]["path"] = "../unreviewed.deb"
        with self.assertRaises(ValueError):
            list(noble.sources(data))

    def test_release_index_and_exact_binary_versions(self):
        data = noble.lock()
        index = "\n\n".join(
            f"Package: {name}\nVersion: {pkg['version']}\nArchitecture: amd64\nFilename: {pkg['path']}\n"
            f"Size: {pkg['size']}\nSHA256: {pkg['sha256']}" for name, pkg in data["packages"].items())

        def verify(text, suite="noble-security", override=None):
            raw = lzma.compress(text.encode())
            checksum = override or sha256(raw).hexdigest()
            release = f"Origin: Ubuntu\nSuite: {suite}\nCodename: noble\nSHA256:\n {checksum} {len(raw)} {noble.INDEX}\n"
            noble.verify_index(data, release.encode(), raw)

        verify(index)
        for text in (index.replace("amd64", "arm64", 1), index.replace("1:4.13", "4.13", 1),
                     index.split("\n\n", 1)[1], index + "\n\n" + index, index.replace("SHA256: ", "SHA256: a", 1)):
            with self.assertRaises(ValueError):
                verify(text)
        with self.assertRaises(ValueError):
            verify(index, suite="noble-updates")
        with self.assertRaises(ValueError):
            verify(index, override="a" * 64)

    def test_cache_is_closed_and_never_repairs_tampering_online(self):
        data = noble.lock()
        content = b"test"
        for _, _, item in noble.sources(data):
            item.update(size=len(content), sha256=sha256(content).hexdigest())
        with TemporaryDirectory() as tmp, patch.object(noble, "verify_index"), \
                patch.object(subprocess, "check_output") as network:
            root = Path(tmp) / "cache"
            root.mkdir()
            for filename, _, _ in noble.sources(data):
                (root / filename).write_bytes(content)
            self.assertEqual(len(noble.verified(data, root)), 9)
            extra = root / "foreign.deb"
            extra.write_bytes(content)
            with self.assertRaises(ValueError):
                noble.verified(data, root)
            extra.unlink()
            target = root / "passwd.deb"
            target.write_bytes(b"fake")
            with self.assertRaises(ValueError):
                noble.verified(data, root, fetch=True)
            target.unlink()
            target.symlink_to(root / "login.deb")
            with self.assertRaises(ValueError):
                noble.verified(data, root)
            network.assert_not_called()

    def test_unverified_updates_never_reach_docker(self):
        with TemporaryDirectory() as folder, patch.dict(os.environ, DOCKER_HOST="unix:///local",
                                                       COMPARISON_CACHE=folder), \
                patch.object(subprocess, "check_output") as invoke:
            with self.assertRaises(FileNotFoundError):
                runtime.docker(Path(folder), False)
            invoke.assert_not_called()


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
                patch.dict(runtime.NOBLE, stage=lambda target: None), \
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
