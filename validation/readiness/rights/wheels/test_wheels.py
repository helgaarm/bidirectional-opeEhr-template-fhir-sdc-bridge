"""Negative controls for wheel and nested dependency evidence."""
from io import BytesIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from zipfile import ZipFile

import check


class WheelTests(unittest.TestCase):
    def test_pinned(self):
        data = json.loads(check.RECORD.read_bytes())
        check.validate(data)
        self.assertEqual(sum(row["files"] for row in data["wheels"]), 313)
        self.assertEqual(sum(len(row["declaredCrates"]) for row in data["wheels"]), 17)

    def test_missing_or_duplicate_crate_and_changed_file(self):
        for key in ("drop", "duplicate", "changed"):
            data = json.loads(check.RECORD.read_bytes())
            if key == "drop":
                data["embeddedPurls"].pop()
            elif key == "duplicate":
                data["embeddedPurls"].append(data["embeddedPurls"][0])
            else:
                data["wheels"][0]["sha256"] = "f" * 64
            with self.subTest(key=key), self.assertRaises(ValueError):
                check.validate(data)

    def test_hash_precedes_zip_read(self):
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "changed.whl"
            path.write_bytes(b"untrusted")
            with self.assertRaises(ValueError):
                check.inspect(path, "0" * 64, "MIT")

    def test_reject_unlisted_and_forged_record(self):
        for record in ("dist/RECORD,,\n", "dist/RECORD,,\nmodule.py,sha256=AAAA,1\n"):
            with ZipFile(BytesIO(), "w") as archive:
                archive.writestr("dist/RECORD", record)
                archive.writestr("module.py", b"x")
                with self.assertRaises(ValueError):
                    check.contents(archive, "dist")


if __name__ == "__main__":
    unittest.main()
