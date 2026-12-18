"""Check the first-pass sheets without invoking the engineering harness or Java."""
from decimal import Decimal
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
import packet


class InputTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.raw = packet.checked()
        cls.index = json.loads(packet.INDEX.read_bytes())

    def read(self, name):
        return json.loads(self.raw[name], parse_float=Decimal)

    def test_scope_and_directions(self):
        self.assertEqual(len(self.index["sources"]), 16)
        self.assertEqual(len(self.index["variants"]), 8)
        self.assertEqual(list(packet.SCENARIOS), [f"G{g}.{i+1}" for g, n in [(3, 5), (4, 4), (5, 1), (8, 3)]
                                                  for i in range(n)])
        records = [("composition", "context1"), ("response", "context1"), ("response", "context2"),
                   ("composition", "context2"), ("response", "context3")]
        for i, (source, context) in enumerate(records, 1):
            direction, names = packet.SCENARIOS[f"G3.{i}"]
            self.assertEqual(names, packet.MEASUREMENTS + [source, context])
            self.assertTrue(direction.startswith("Composition" if source == "composition" else "QuestionnaireResponse"))
        operations = [(packet.SCENARIOS[key][0], packet.SCENARIOS[key][1][-1])
                      for key in ("G4.1", "G4.2", "G4.3", "G4.4", "G5.1")]
        self.assertEqual(operations, [("SDC populate", "population"), ("SDC compose", "submission"),
                                      ("SDC compose", "submission1"), ("SDC populate", "population1"),
                                      ("SDC compose", "medicineSubmission1")])
        for i, form in enumerate(("history", "history1", "history2"), 1):
            self.assertEqual(packet.SCENARIOS[f"G8.{i}"][1], [form, "catalog", "personal", "family"])

    def test_context(self):
        base = self.read("context")
        self.assertEqual(self.read("context1"), dict(base, authored="2026-12-18T11:30:00+01:00"))
        event = dict(base, startTime="2026-12-19T10:00:00+01:00")
        self.assertEqual(self.read("context2"), event)
        del event["subject"]
        self.assertEqual(self.read("context3"), event)

    def test_sdc_edits_only(self):
        for base, old, new in [
            ("submission", '"value":171.20}', '"value":171.2}'),
            ("population", '"maxAgeHours":48', '"maxAgeHours":24'),
            ("medicineSubmission", '"valueBoolean":true', '"valueBoolean":false'),
        ]:
            wire = packet.encode(self.read(base))
            self.assertEqual(wire.count(old), 1)
            self.assertTrue(self.raw[base + "1"] == wire.replace(old, new).encode("ascii"))
        self.assertIn(b'"magnitude":171.20,', self.raw["submission1"])

    def test_history(self):
        form = self.read("history")
        question = form["item"][0]["item"][0]
        coding = question.pop("code")
        self.assertEqual(self.read("history1"), form)
        question["code"] = [dict(coding[0], code="family-asthma")]
        self.assertEqual(self.read("history2"), form)

    def test_only_listed_inputs_and_extracted_templates(self):
        for case, (_, names) in packet.SCENARIOS.items():
            content = packet.sheet(case, self.raw)
            self.assertEqual(content.count(b"| SHA-256 "), len(names))
            for name in names:
                self.assertTrue(self.raw[name] in content)
            for key in ("report", "manifest", "trace", "warnings", "candidates", "suggestions", "disposition",
                        "reviewRequired", "clinicalApproval", "expected", "observed", "losses", "refusal"):
                self.assertFalse(f'"{key}"'.encode() in content)
        for prefix in ("medicine", "measurement"):
            template = self.raw[prefix + "Template"]
            self.assertEqual(sha256(template).hexdigest(), self.read(prefix + "Mapping")["optSha256"])

    def test_drift(self):
        original = Path.read_bytes
        for file in (packet.INDEX, packet.ROOT / "examples/data/measurements/context.json"):
            with patch.object(Path, "read_bytes", lambda p: original(p) + (b" " if p == file else b"")):
                with self.assertRaises(ValueError):
                    packet.checked()

    def test_cli(self):
        def invoke(*args):
            return subprocess.run([sys.executable, "-IB", packet.__file__, *args], capture_output=True, timeout=10)

        self.assertEqual(invoke("--check").returncode, 0)
        self.assertTrue(invoke("--emit", "G4.3").stdout == packet.sheet("G4.3", self.raw))
        self.assertNotEqual(invoke("--emit", "file.json").returncode, 0)


if __name__ == "__main__":
    unittest.main()
