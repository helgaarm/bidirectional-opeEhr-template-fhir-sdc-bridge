"""Synthetic refusal controls for offline image and notice reconciliation."""
import io
import json
import tarfile
import unittest
from unittest.mock import patch

import check
import layers
import notices


class ImageTests(unittest.TestCase):
    def test_exact_coverage(self):
        data = json.loads(check.RECORD.read_bytes())
        result = check.sbom(data)
        self.assertEqual(check.encode(result), check.BOM.read_bytes())
        self.assertEqual(len(result["components"]), 245)
        self.assertEqual(sum(x["bom-ref"].startswith("pkg:deb/ubuntu/") for x in result["components"]), 145)
        staged = [x for x in result["components"] if any(p["name"] == "bridge:image-path"
                  for p in x.get("properties", []))]
        self.assertEqual(len(staged), 96)
        self.assertEqual(sum(len(c["properties"]) for c in staged), 97)
        self.assertFalse(any(c["bom-ref"].startswith(("pkg:nuget/", "pkg:npm/")) for c in result["components"]))

    def test_notice_loss_and_digest_drift(self):
        for field in ("nodeLicenceSha256", "nodeSha256", "imageId"):
            data = json.loads(check.RECORD.read_bytes())
            data[field] = "0" * 64
            with self.assertRaises(ValueError):
                check.sbom(data)
        for name in check.NOTICES:
            data = json.loads(check.RECORD.read_bytes())
            data["inputs"].pop(name)
            with self.assertRaises(ValueError):
                check.sbom(data)

    def test_dpkg_documentation_is_virtual(self):
        files = {"usr/share/doc/demo": ("link", "usr/share/doc/base", None),
                 "usr/share/doc/base/copyright": ("file", "notice", None)}
        self.assertEqual(layers.doc(files, "demo"), "notice")
        for dest in ("/etc", "usr/share/doc/demo"):
            files["usr/share/doc/demo"] = ("link", dest, None)
            with self.assertRaises(ValueError):
                layers.doc(files, "demo")
        self.assertIsNone(layers.doc(files, "missing"))

    def test_paths_and_ambiguous_layers(self):
        for names in [("../outside",), ("/outside",), ("demo/value", "demo/value"), ("demo/.wh.value",)]:
            raw = io.BytesIO()
            with tarfile.open(fileobj=raw, mode="w") as writer:
                for name in names:
                    writer.addfile(tarfile.TarInfo(name))
            raw.seek(0)
            with self.subTest(names=names), self.assertRaises(ValueError):
                layers.layer(raw, check.selected)

    def test_changed_shape_and_missing_test_control(self):
        with self.assertRaises(ValueError):
            check.packages(b"Package: demo\nStatus: deinstall ok config-files", {})
        with self.assertRaises(ValueError):
            notices.collect([None, [], [], [], [], []], {})
        with patch.object(notices.subprocess, "run") as run:
            with self.assertRaises(ValueError):
                notices.older("-option", "1")
            run.assert_not_called()

    def test_version_order_and_image_exposure(self):
        self.assertTrue(notices.older("1:4.13+dfsg1-4ubuntu3.2", "1:4.13+dfsg1-4ubuntu3.4"))
        self.assertFalse(notices.older("2:1", "1:99"))
        self.assertFalse(notices.older("1.0", "1.0"))
        data = json.loads(notices.RECORD.read_bytes())
        self.assertEqual(data["comparisons"], 341)
        self.assertEqual(data["coverage"], 83)
        self.assertEqual(len(data["withoutThreshold"]), 62)
        self.assertEqual(data["noticeSeverity"]["USN-9867-1"], "High")
        self.assertEqual({c["package"] for c in data["candidates"]},
                         {"dpkg", "login", "passwd", "perl-base", "wget"})


if __name__ == "__main__":
    unittest.main()
