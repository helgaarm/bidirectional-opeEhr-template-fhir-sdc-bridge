"""Check staging against the prebuilt local converter, without invoking HL7."""
import hashlib
import json
from pathlib import Path
import runpy
from tempfile import TemporaryDirectory
import unittest

HERE = Path(__file__).resolve().parent
CHECK = runpy.run_path(str(HERE / "check.py"))


class Staging(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.envelope = CHECK["convert"]()
        cls.vitals = (HERE / "vitals-response.json").read_bytes()
        cls.measurements = (HERE / "measurements-response.json").read_bytes()

    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name)
        self.records = CHECK["stage"](self.folder, self.envelope, self.vitals, self.measurements)

    def test_evidence_covers_exact_bytes(self):
        fixtures = {
            "vitals-questionnaire.json": CHECK["child"](self.envelope, "questionnaire"),
            "vitals-response.json": self.vitals,
            "measurements-questionnaire.json": CHECK["MEASUREMENTS"].read_bytes(),
            "measurements-response.json": self.measurements,
        }
        self.assertEqual({k for k, v in self.records.items() if v["kind"] == "fixture"}, set(fixtures))
        evidence = json.loads((HERE / "evidence.json").read_bytes())
        self.assertEqual(list(self.records), [case["case"] + ".json" for case in evidence["cases"]])
        for name, recorded in zip(self.records, evidence["cases"], strict=True):
            raw = (self.folder / name).read_bytes()
            if name in fixtures:
                self.assertEqual(raw, fixtures[name])
            self.assertEqual(recorded["validatedBytesSha256"], hashlib.sha256(raw).hexdigest())
            for key, value in self.records[name].items():
                self.assertEqual(recorded[key], value)
        self.assertIn(b"171.20", self.measurements)
        self.assertNotIn("questionnaire", json.loads(self.vitals))

    def test_refuse_changed_provenance_and_reference(self):
        invalid = self.envelope.replace(CHECK["digest"](CHECK["TEMPLATE"].read_bytes()).encode(), b"x")
        with self.assertRaises(SystemExit):
            CHECK["stage"](self.folder, invalid, self.vitals, self.measurements)
        for version in (b"", b"|9.9.9"):
            changed = self.measurements.replace(b"|1.0.0", version)
            with self.assertRaises(SystemExit):
                CHECK["stage"](self.folder, self.envelope, self.vitals, changed)
        with self.assertRaises(SystemExit):
            CHECK["stage"](self.folder, self.envelope, self.measurements, self.measurements)

    def test_warning_is_outside_the_validated_resource(self):
        self.assertNotIn(b"BRIDGE_CONVERSION_REVIEW", CHECK["child"](self.envelope, "questionnaire"))
        for field in (b"operationOutcome", b"BRIDGE_CONVERSION_REVIEW"):
            with self.subTest(field=field):
                self.assertEqual(self.envelope.count(field), 1)
                altered = self.envelope.replace(field, b"unrecognized")
                with self.assertRaisesRegex(SystemExit, "Unexpected conversion warning"):
                    CHECK["stage"](self.folder, altered, self.vitals, self.measurements)

    def test_controls_and_probe(self):
        def case(name):
            return json.loads((self.folder / (name + ".json")).read_bytes())

        parent = case("duplicate-link")["item"][0]
        self.assertEqual(parent["linkId"], parent["item"][0]["linkId"])
        mixed = case("answer-and-items")["item"][0]
        self.assertTrue(mixed["item"] and mixed["answer"])
        height = case("quantity-as-boolean")["item"][0]["item"][0]
        self.assertEqual(height["answer"], [{"valueBoolean": False}])
        changed = case("unlinked-unknown-group")
        self.assertEqual(self.records["unlinked-unknown-group.json"]["kind"], "limit-probe")
        self.assertEqual(changed["item"][0]["linkId"], "unknown-group")
        original = json.loads(self.vitals)
        changed["item"][0]["linkId"] = original["item"][0]["linkId"]
        self.assertEqual(changed, original)


if __name__ == "__main__":
    unittest.main()
