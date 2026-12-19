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

    def test_exact_archive_update_set(self):
        installed = json.loads(check.RECORD.read_bytes())["installed"]
        check.verify_updates(installed)
        for pkg in sorted(check.NOBLE["NAMES"] | {"bash"}):
            changed = [dict(row, version="9:99") if row["package"] == pkg else row for row in installed]
            with self.subTest(package=pkg), self.assertRaises(ValueError):
                check.verify_updates(changed)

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
        data = notices.review(check.RECORD.read_bytes())
        self.assertEqual(notices.encode(data), notices.RECORD.read_bytes())
        self.assertEqual(data["dpkgTests"], 1796)
        self.assertEqual(data["testsWithThresholdAndNotice"], 1796)
        self.assertEqual(data["comparisons"], 344)
        self.assertEqual(data["coverage"], 83)
        self.assertEqual(len(data["withoutThreshold"]), 62)
        self.assertEqual(data["candidates"], [])
        self.assertEqual(data["noticeSeverity"], {})

    def test_historical_versions_still_trigger_all_eight_thresholds(self):
        # Restore the observed versions at 029d703 in memory. Perl has two independent fixes.
        rows = [
            ("curl", "8.5.0-2ubuntu10.16", "8.5.0-2ubuntu10.17", "USN-9886-1"),
            ("dpkg", "1.22.6ubuntu6.6", "1.22.6ubuntu6.7", "USN-9815-1"),
            ("libcurl4t64", "8.5.0-2ubuntu10.16", "8.5.0-2ubuntu10.17", "USN-9886-1"),
            ("login", "1:4.13+dfsg1-4ubuntu3.2", "1:4.13+dfsg1-4ubuntu3.4", "USN-9867-1"),
            ("passwd", "1:4.13+dfsg1-4ubuntu3.2", "1:4.13+dfsg1-4ubuntu3.4", "USN-9867-1"),
            ("perl-base", "5.38.2-3.2ubuntu0.7", "5.38.2-3.2ubuntu0.8", "USN-9806-1"),
            ("perl-base", "5.38.2-3.2ubuntu0.7", "5.38.2-3.2ubuntu0.9", "USN-9884-1"),
            ("wget", "1.21.4-1ubuntu4.5", "1.21.4-1ubuntu4.6", "USN-9811-1"),
        ]
        image = json.loads(check.RECORD.read_bytes())
        by_name = {p["package"]: p for p in image["installed"]}
        for name, old, _, _ in rows:
            by_name[name]["version"] = old
        data = notices.review(notices.encode(image))
        self.assertEqual(data["candidates"], [
            {"package": name, "installed": old, "fixed": fixed, "notices": [notice]}
            for name, old, fixed, notice in rows])
        self.assertEqual(data["noticeSeverity"], {
            notice: "High" if notice == "USN-9867-1" else "Medium" for _, _, _, notice in rows})

    def test_changed_feed_projection_and_package_names_are_refused(self):
        raw = check.RECORD.read_bytes()
        with self.assertRaises(ValueError):
            notices.feed(notices.THRESHOLDS)
        altered = json.loads(notices.THRESHOLDS.read_bytes())
        del altered["thresholds"]["perl-base"]["USN-9884-1"]
        with patch.object(notices, "THRESHOLDS") as path, self.assertRaises(ValueError):
            path.read_bytes.return_value = notices.encode(altered)
            notices.review(raw)
        with patch.object(notices, "collect", return_value=altered), self.assertRaises(ValueError):
            notices.review(raw, object())
        for name in ("login", "bash"):  # Include a package without a matching feed threshold.
            image = json.loads(raw)
            entry, = [p for p in image["installed"] if p["package"] == name]
            entry["package"] = "replacement"
            with self.subTest(package=name), self.assertRaises(ValueError):
                notices.review(notices.encode(image))


if __name__ == "__main__":
    unittest.main()
