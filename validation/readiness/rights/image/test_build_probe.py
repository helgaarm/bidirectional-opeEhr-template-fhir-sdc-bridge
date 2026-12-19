"""Synthetic build identity controls. Do not contact a Docker daemon or registry."""
from copy import deepcopy
import gzip
import io
import json
import os
from pathlib import Path
import tarfile
import tempfile
import unittest
from unittest.mock import patch

import build_probe as probe


def archive(entries):
    stream = io.BytesIO()
    with tarfile.open(fileobj=stream, mode="w") as out:
        for name, payload, clock in entries:
            item = tarfile.TarInfo(name)
            item.mtime = clock
            if payload is None:
                item.type = tarfile.DIRTYPE
                out.addfile(item)
            else:
                item.size = len(payload)
                out.addfile(item, io.BytesIO(payload))
        size = out.offset + 2 * tarfile.BLOCKSIZE
    # Match Docker's two trailing zero blocks instead of Python's full record padding.
    return stream.getvalue()[:size]


def save(path, compressed, changed=False):
    layers = [archive([(key, b"test", 0)]) for key in ["demo", "var/lib/dpkg/status", "demo/code"]]
    config = json.dumps({"os": "linux", "architecture": "amd64",
                         "rootfs": {"diff_ids": ["sha256:" + probe.digest(layer) for layer in layers]}}).encode()
    if changed:
        layers[1] = archive([("var/lib/dpkg/status", b"other", 0)])
    blobs = [config] + [gzip.compress(layer, mtime=0) if compressed else layer for layer in layers]
    names = [probe.PREFIX + probe.digest(blob) for blob in blobs]
    manifest = json.dumps([{"Config": names[0], "Layers": names[1:]}]).encode()
    path.write_bytes(archive([("manifest.json", manifest, 0)] +
                             [(n, v, 0) for n, v in zip(names, blobs, strict=True)]))


class BuildIdentityTests(unittest.TestCase):
    def test_replay_preserves_files_and_ignores_only_directory_times(self):
        replay = probe.build_replay

        def layer(demo=3, parent=9, data=b"a", mtime=4):
            return archive([("demo", None, demo), ("var", None, parent), ("var/data", data, mtime)])

        result = replay.directory_variants(layer())
        for job, seconds, _ in replay.BUILDS:
            self.assertEqual(result[job], probe.digest(layer(seconds, 0)))
        self.assertNotEqual(result, replay.directory_variants(layer(data=b"b")))
        self.assertNotEqual(result, replay.directory_variants(layer(mtime=5)))
        with self.assertRaises(ValueError):
            replay.directory_variants(archive([("var", None, 2)]))

    def test_replay_checks_the_full_config_and_layers(self):
        replay = probe.build_replay

        def config(layers):
            return json.dumps({"rootfs": {"diff_ids": ["sha256:" + k for k in layers]}}).encode()

        layers = [str(i) * 64 for i in range(8)]
        workdir, updates = {"test": "a" * 64}, {"test": "b" * 64}
        app = {"test": layers[7]}
        expected = probe.digest(config(layers[:5] + ["a" * 64, "b" * 64, layers[7]]))
        with patch.object(replay, "BUILDS", (("test", 10, expected),)):
            self.assertTrue(replay.reproduce(config(layers), workdir, updates, app)["test"])
            self.assertFalse(replay.reproduce(config(layers) + b" ", workdir, updates, app)["test"])
            self.assertFalse(replay.reproduce(config(layers), updates, workdir, app)["test"])
            self.assertFalse(replay.reproduce(config(layers), workdir, updates, {"test": "c" * 64})["test"])

    def test_archive_layouts_are_reversible_only_for_the_known_directory_headers(self):
        replay = probe.build_replay
        source = [("demo", None, 3), ("etc", None, 0), ("var", None, 0), ("var-old", b"A", 3),
                  ("var/keep", b"B", 4)]
        extra = [(k, None, 0) for k in replay.EXTRA]
        lexical = archive(source)
        path_order = archive(sorted(source + extra, key=lambda r: r[0].split("/")))
        for layer in (lexical, path_order):
            self.assertEqual(replay.layouts(layer, True), (lexical, path_order))
            self.assertEqual(replay.variants("updates", layer), replay.variants("updates", lexical))
        for row in [(extra[0][0], b"unexpected", 0), (extra[0][0], None, 1)]:
            with self.assertRaises(ValueError):
                replay.layouts(archive(sorted(source + [row] + extra[1:], key=lambda r: r[0].split("/"))), True)

    def test_application_order_does_not_hide_changes_to_payload_or_time(self):
        replay = probe.build_replay
        source = [("demo", None, 0), ("demo-a", b"fixture", 0), ("demo/a", b"a", 0)]
        expected = replay.variants("application", archive(source))
        other = archive([source[0], source[2], source[1]])
        self.assertEqual(expected, replay.variants("application", other))
        self.assertEqual(expected[replay.PATH_ORDER_JOB], probe.digest(other))
        self.assertEqual(len(set(expected.values())), 2)
        for changed in [("demo/a", b"b", 0), ("demo/a", b"a", 1)]:
            self.assertNotEqual(expected, replay.variants("application", archive(source[:2] + [changed])))

    def test_wrapping_preserves_content_and_modified_diff_is_refused(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(probe, "BASE", []), \
                patch.object(probe, "LOCAL", {"layers": [None] * 3, "dpkgStatusSha256": probe.digest(b"test")}):
            path = Path(tmp) / "test.tar"
            save(path, False)
            first = probe.analyze(path)
            save(path, True)
            self.assertEqual(probe.analyze(path), first)
            save(path, True, changed=True)
            with self.assertRaises(ValueError):
                probe.analyze(path)

    def test_time_and_content_compare_separately(self):
        def measure(value, clock):
            return probe.summary(probe.members(archive([("demo/a", value, clock)])))
        original = measure(b"synthetic", 0)
        retimed = measure(b"synthetic", 101)
        self.assertEqual(original["payload"], retimed["payload"])
        self.assertNotEqual(original["fileTimes"], retimed["fileTimes"])
        self.assertNotEqual(original["payload"], measure(b"changed", 0)["payload"])

    def test_permission_change_is_separate_and_localized(self):
        path = "var/lib/dpkg/status"
        entries = probe.members(archive([(path, b"fixture", 0)]))
        old = probe.summary(entries)
        groups = probe.update_groups(entries)
        row = entries[path]
        entries[path] = (*row[:2], (0o444, 0, 0), *row[3:])
        self.assertEqual([k for k, v in probe.summary(entries).items() if v != old[k]], ["permissions"])
        self.assertEqual([k for k, v in probe.update_groups(entries).items() if v != groups[k]], ["packages"])

    def test_whiteout_and_unsafe_paths(self):
        tree = probe.members(archive([("folder/leaf", b"sample", 1)]))
        probe.overlay(tree, probe.members(archive([(".wh.folder", b"", 0)])))
        self.assertEqual(tree, {})
        with self.assertRaises(ValueError):
            probe.overlay(tree, {".wh..wh..opq": ()})
        with self.assertRaises(ValueError):
            probe.members(archive([("../outside", b"", 0)]))

    def test_reference_is_bound_to_config_and_base(self):
        data = json.loads(probe.REFERENCE.read_bytes())
        self.assertEqual(probe.compare(data, data)["changedStages"], {})
        other = deepcopy(data)
        other["configFields"]["history"] = "f" * 64
        self.assertEqual(probe.compare(data, other)["changedConfigFields"], {"history": "f" * 64})
        other["diffIds"][0] = "0" * 64
        with self.assertRaises(ValueError):
            probe.compare(data, other)

    def test_reject_untrusted_id_and_nonlocal_engine_before_invocation(self):
        with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ, DOCKER_HOST="tcp://example.invalid"), \
                patch.object(probe.subprocess, "check_output") as command:
            path = Path(tmp) / "job.log"
            for value in ["--help", "sha256:" + "a" * 64, "sha256:" + "a" * 64 + " extra"]:
                path.write_text("Local image " + value + "\n")
                with self.assertRaises(ValueError):
                    probe.probe(path)
            command.assert_not_called()


if __name__ == "__main__":
    unittest.main()
