"""Check transport binding, replay, schema, redaction and refusal in the synthetic CLI."""
from copy import deepcopy
from decimal import Decimal
import json
from pathlib import Path
import runpy
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]
CLI = runpy.run_path(str(ROOT / "scripts/data.py"))
dump, parse = CLI["dump"], CLI["parse"]
DIR = ROOT / "examples/data/medicines"
CONTEXT = (DIR / "context.json").read_bytes()
SOURCE = (DIR / "response.json").read_bytes()
REQUEST = ("medicines", "response", "composition", CONTEXT, "2026-12-18", SOURCE)


class InstanceCliTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        directory = tempfile.TemporaryDirectory()
        cls.addClassCleanup(directory.cleanup)
        cls.work = Path(directory.name)
        cls.runtime = CLI["Runtime"](cls.work)

    def test_source_and_result_binding(self):
        saved = (DIR / "result.json").read_bytes()
        doc, exported = self.runtime.replay(saved, *REQUEST)
        self.assertEqual(CLI["digest"](exported), doc["wire"]["target"]["sha256"])
        self.assertEqual(dump(parse((DIR / "composition.json").read_bytes())), exported)
        self.assertEqual(CLI["explain"](doc), (DIR / "review.md").read_bytes())
        warning = parse((ROOT / "contracts/conversion-warning.json").read_bytes())
        self.assertEqual(doc["report"]["operationOutcome"], warning)
        self.assertEqual(CLI["explain"](doc).count(warning["issue"][0]["details"]["text"].encode()), 1)
        changed = deepcopy(doc)
        del changed["report"]["operationOutcome"]
        self.assertFalse(self.runtime.schemas["result"].is_valid(changed))
        with self.assertRaisesRegex(CLI["Refused"], "REPLAY_MISMATCH"):
            self.runtime.replay(dump(changed), *REQUEST)
        # A valid semantic match with different bytes still has a different replay identity.
        with self.assertRaisesRegex(CLI["Refused"], "REPLAY_MISMATCH"):
            self.runtime.replay(saved, *REQUEST[:-1], SOURCE + b" ")
        with self.assertRaisesRegex(CLI["Refused"], "REPLAY_MISMATCH"):
            self.runtime.replay(saved, *REQUEST[:3], CONTEXT + b" ", *REQUEST[4:])
        doc["resource"]["content"][0]["data"]["items"][1]["value"]["value"] = True
        doc["wire"]["target"]["sha256"] = CLI["digest"](dump(doc["resource"]))
        with self.assertRaisesRegex(CLI["Refused"], "REPLAY_MISMATCH"):
            self.runtime.replay(dump(doc), *REQUEST)

    def test_schema_limits(self):
        original = parse((DIR / "result.json").read_bytes())
        validator = self.runtime.schemas["result"]
        validator.validate(original)
        for path, value in (
                ("report.status", "accepted"), ("report.clinicalApproval", True),
                ("report.validation.independent", "passed"), ("report.coverage.semantic", "verified"),
                ("report.warnings", []), ("report.operationOutcome", {}), ("report.contextSha256", "missing"),
                ("report.source.format", "composition"), ("wire.source.format", "flat"),
                ("report.questionnaire.fhirVersion", "5.0.0"), ("report.mapping.version", "2.0.0"),
                ("wire.target.format", "composition-xml"), ("trace", [])):
            changed = deepcopy(original)
            target = changed
            *prefix, key = path.split(".")
            for part in prefix:
                target = target[part]
            target[key] = value
            self.assertFalse(validator.is_valid(changed), path)

    def test_edited_values_survive(self):
        data = parse(SOURCE)
        data["item"][0]["item"][2]["item"][0]["answer"][0]["valueString"] = "New synthetic label"
        data["item"][1]["answer"][0]["valueBoolean"] = True
        result, actual = self.runtime.convert(*REQUEST[:-1], dump(data))
        self.assertNotIn(b"New synthetic label", dump(result["report"]))
        self.assertNotIn(b"New synthetic label", dump(result["trace"]))
        self.assertIn(b"New synthetic label", actual)
        _, back = self.runtime.convert("medicines", "composition", "response", CONTEXT, REQUEST[4], actual)
        self.assertEqual(back, dump(data))
        self.assertNotEqual(back, dump(parse(SOURCE)))

    def test_file_and_request_boundaries(self):
        link = self.work / "input"
        link.symlink_to(DIR / "response.json")
        with self.assertRaises(OSError):
            CLI["read"](link)
        for params in (
            ("unknown", *REQUEST[1:]), ("medicines", "composition", "flat", *REQUEST[3:]),
            (*REQUEST[:3], b"{}", *REQUEST[4:]), (*REQUEST[:-1], b"x" * (262144 + 1))):
            with self.assertRaises(CLI["Refused"]):
                self.runtime.convert(*params)
        for data in (b'{"a": null, "a": true}', b'{"a": NaN}'):
            with self.assertRaises((ValueError, CLI["Refused"])):
                parse(data)
        self.assertEqual(dump(parse(b'{"a":171.20}')), b'{"a":171.20}')
        self.assertNotEqual(dump(Decimal("171.20")), dump(Decimal("171.2")))

    def test_process_refuses_without_content(self):
        sentinel = self.work / "SENTINEL.json"
        sentinel.write_bytes(SOURCE.replace(b'"linkId": "current-use"', b'"linkId": "SENTINEL"'))
        base = ["python3", ROOT / "scripts/data.py", "convert", "--case", "medicines", "--from", "response",
                "--to", "composition", "--context", DIR / "context.json", "--date", REQUEST[4]]
        for arguments in (["--SENTINEL"], [sentinel]):
            proc = subprocess.run(base + arguments, capture_output=True, cwd=ROOT, timeout=120)
            self.assertEqual(proc.returncode, 3)
            self.assertEqual(proc.stderr, b"")
            self.assertNotIn(b"SENTINEL", proc.stdout)
            self.assertNotIn(b"Training product", proc.stdout)
            self.assertEqual(json.loads(proc.stdout)["status"], "blocked")


if __name__ == "__main__":
    unittest.main()
