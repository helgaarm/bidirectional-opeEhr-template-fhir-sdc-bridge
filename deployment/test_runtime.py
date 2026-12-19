"""Offline refusal controls for the synthetic runtime wrapper. No daemon or package downloads."""
from hashlib import sha256
import io
import json
import lzma
import os
from pathlib import Path
import subprocess
import tarfile
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import noble
import reproducible as pack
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

    def test_double_build_uses_no_cache_and_runs_only_the_verified_identity(self):
        raw = ["sha256:" + char * 64 for char in ("a", "b")]

        def checked(cli, build, repeat, export):
            self.assertTrue(repeat)
            self.assertEqual([build(), build()], raw)
            return "sha256:" + pack.CONFIG

        with TemporaryDirectory() as folder, patch.dict(os.environ, DOCKER_HOST="unix:///local"), \
                patch.object(subprocess, "check_output", side_effect=raw) as invoke, \
                patch.dict(runtime.NOBLE, stage=lambda target: None), \
                patch.object(runtime.runpy, "run_path", return_value={"produce": checked}), \
                patch.object(subprocess, "run") as run:
            runtime.docker(Path(folder), True)
            for call in invoke.call_args_list:
                self.assertIn("--no-cache", call.args[0])
                self.assertIn("--network=none", call.args[0])
            self.assertEqual(run.call_count, 1)
            self.assertEqual(run.call_args.args[0][-1], "sha256:" + pack.CONFIG)
            self.assertIn("--pull=never", run.call_args.args[0])
            self.assertIn("--read-only", run.call_args.args[0])

    def test_unexpected_input_is_redacted(self):
        result = subprocess.run(["python3", runtime.__file__, "DO-NOT-ECHO"], capture_output=True, timeout=10)
        self.assertEqual(result.returncode, 2)
        self.assertEqual(result.stdout, b"")
        self.assertNotIn(b"DO-NOT-ECHO", result.stderr)


class PackagingTests(unittest.TestCase):
    @staticmethod
    def fixture(entries):
        body = io.BytesIO()
        with tarfile.open(fileobj=body, mode="w", format=tarfile.USTAR_FORMAT) as tar:
            for name, value, mtime in entries:
                entry = tarfile.TarInfo(name)
                entry.mtime = mtime
                if value is None:
                    entry.type = tarfile.DIRTYPE
                    tar.addfile(entry)
                else:
                    entry.size = len(value)
                    tar.addfile(entry, io.BytesIO(value))
            size = tar.offset + 1024
        return body.getvalue()[:size]

    def test_only_the_declared_parent_and_workdir_times_change(self):
        demo = ("demo", None, 234)
        live = ("usr", None, 0)
        file = ("usr/file", b"fixture", 56)
        with patch.object(pack, "PARENTS", {"usr": 123}):
            actual, original = pack.stage_bytes("updates", self.fixture([demo, live, file]))
            self.assertEqual(original, 234)
            self.assertEqual(actual, self.fixture([("demo", None, 0), ("usr", None, 123), file]))
            with self.assertRaises(ValueError):
                pack.stage_bytes("updates", self.fixture([demo, ("usr", None, 222), file]))

    def test_directory_duplicates_paths_trailing_bytes_and_extra_files_refused(self):
        item = ("demo", None, 10)
        for data in [self.fixture([item, item]), self.fixture([("../outside", None, 0)]),
                     self.fixture([item, ("added", b"extra", 0)]),
                     self.fixture([item]) + b"extra", self.fixture([item])[:-1]]:
            with self.assertRaises(ValueError):
                pack.stage_bytes("workdir", data)

    def test_archive_order_and_headers_are_reproducible(self):
        with TemporaryDirectory() as directory:
            one, two = Path(directory) / "first", Path(directory) / "second"
            files = {"z": b"z", "alpha": b"x"}
            self.assertEqual(pack.write_archive(one, files), pack.write_archive(two, dict(reversed(files.items()))))
            self.assertEqual(one.read_bytes(), two.read_bytes())
            with tarfile.open(one) as tar:
                self.assertEqual(tar.getnames(), ["alpha", "z"])
                self.assertTrue(all(m.mtime == m.uid == m.gid == 0 for m in tar))
            with self.assertRaises(FileExistsError):
                pack.write_archive(one, files)

    def test_different_archive_prevents_load(self):
        def fake(source, target, raw):
            target.write_bytes(b"test")
            return raw

        with patch.object(pack, "assemble", side_effect=fake), patch("builtins.print"), \
                patch.object(subprocess, "run") as command:
            with self.assertRaises(SystemExit):
                pack.produce(["docker"], iter(["a", "b"]).__next__, True)
            self.assertEqual([c.args[0][2] for c in command.call_args_list], ["save", "save"])

    def test_load_and_export_require_verified_local_identity_and_all_layers(self):
        def fake(source, target, raw):
            target.write_bytes(b"test")
            return pack.digest(b"test")

        identity = "sha256:" + pack.CONFIG
        layers = ["sha256:" + key for key in pack.IDS]
        with TemporaryDirectory() as directory, patch.object(pack, "assemble", side_effect=fake), \
                patch.object(pack, "ARCHIVE", pack.digest(b"test")), patch.object(subprocess, "run"), \
                patch("builtins.print"), patch.object(subprocess, "check_output") as inspect:
            path = Path(directory) / "verified.tar"
            for image, chain in [("wrong", layers), (identity, layers[::-1]), (identity, layers[:-1])]:
                inspect.return_value = image + " " + json.dumps(chain)
                with self.assertRaises(ValueError):
                    pack.produce(["docker"], lambda: "sample", False, path)
                self.assertFalse(path.exists())
            inspect.return_value = identity + " " + json.dumps(layers)
            self.assertEqual(pack.produce(["docker"], lambda: "sample", True, path), identity)
            self.assertEqual(path.read_bytes(), b"test")
            self.assertEqual(path.stat().st_mode & 0o777, 0o600)
            for invalid in (path, pack.ROOT / "forbidden-output.tar"):
                with self.assertRaises(ValueError):
                    pack.produce(["docker"], lambda: self.fail("unexpected build"), False, invalid)


if __name__ == "__main__":
    unittest.main()
