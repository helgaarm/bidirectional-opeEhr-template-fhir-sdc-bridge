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
            item.mtime, item.size = clock, len(payload)
            out.addfile(item, io.BytesIO(payload))
    return stream.getvalue()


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
