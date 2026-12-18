"""Exercise pre-execution refusal paths without starting Java or acquiring packages."""
from pathlib import Path
import runpy
from tempfile import TemporaryDirectory
import unittest

CHECK = runpy.run_path(str(Path(__file__).with_name("check.py")))


class Staging(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        self.staged = self.root / "staged"
        self.staged.mkdir()
        self.jar = self.root / CHECK["HL7"]["JAR"]

    def test_edited_expression(self):
        name = "request-stu3.json"
        raw = (CHECK["EXAMPLES"] / name).read_bytes()
        (self.root / name).write_bytes(raw.replace(b"%patient.active", b"%patient.active.exists()"))
        with self.assertRaisesRegex(SystemExit, "Unreviewed fixture"):
            CHECK["stage"](self.root, self.root, self.staged)
        self.assertFalse((self.staged / name).exists())

    def test_fixture_symlink(self):
        name = "request-stu3.json"
        (self.root / name).symlink_to(CHECK["EXAMPLES"] / name)
        with self.assertRaisesRegex(SystemExit, "Invalid fixture path"):
            CHECK["stage"](self.root, self.root, self.staged)

    def test_jar_symlink(self):
        self.jar.symlink_to(CHECK["EXAMPLES"] / "request.json")
        with self.assertRaisesRegex(SystemExit, "Missing or invalid validator JAR"):
            CHECK["stage"](CHECK["EXAMPLES"], self.root, self.staged)

    def test_wrong_jar(self):
        self.jar.write_bytes(b"unexpected artifact")
        with self.assertRaisesRegex(SystemExit, "Validator JAR hash mismatch"):
            CHECK["stage"](CHECK["EXAMPLES"], self.root, self.staged)


if __name__ == "__main__":
    unittest.main()
