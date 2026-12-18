"""Test the fixture boundary and the comparisons independently of the SDK."""
from copy import deepcopy
from decimal import Decimal
from hashlib import sha256
import json
from pathlib import Path
import runpy
import tempfile
import unittest
from unittest.mock import Mock, patch

RUNNER = runpy.run_path(str(Path(__file__).with_name("validate.py")))
VALIDATE = RUNNER["validate"]
CHECKS = RUNNER["CHECKS"]
ROOT = RUNNER["ROOT"]


class FixtureTests(unittest.TestCase):
    def setUp(self):
        work = tempfile.TemporaryDirectory()
        self.addCleanup(work.cleanup)
        base = Path(work.name).resolve()
        self.enterContext(patch.dict(VALIDATE.__globals__, ROOT=base))
        self.model = base / "examples/reverse/generated-intake.json"
        self.composition = base / "examples/data/medicines/composition.json"
        for path in (self.model, self.composition):
            path.parent.mkdir(parents=True)
            path.write_bytes((ROOT / path.relative_to(base)).read_bytes())

    def blocked(self):
        inspect, schema = Mock(), Mock(spec=["assertValid"])
        with self.assertRaises(ValueError):
            VALIDATE("medicines", schema, inspect)
        schema.assertValid.assert_not_called()
        inspect.assert_not_called()

    def test_unknown_type_before_sdk(self):
        raw = self.composition.read_bytes()
        self.composition.write_bytes(raw.replace(b'"DV_BOOLEAN"', b'"OTHER"'))
        self.blocked()

    def test_forged_xml_and_envelope_digest(self):
        data = json.loads(self.model.read_bytes())
        data["opt"]["xml"] = "<other/>"
        data["opt"]["sha256"] = sha256(data["opt"]["xml"].encode()).hexdigest()
        self.model.write_text(json.dumps(data))
        self.blocked()

    def test_no_symlinks(self):
        other = self.composition.with_suffix(".link")
        self.composition.rename(other)
        self.composition.symlink_to(other)
        self.blocked()


class ReadbackTests(unittest.TestCase):
    def setUp(self):
        raw = (ROOT / "examples/data/measurements/composition.json").read_bytes()
        self.original = json.loads(raw, parse_float=Decimal)
        self.restored = deepcopy(self.original)
        for node in [self.restored, *self.restored["content"]]:
            details = node["archetype_details"]
            del details["_type"], details["archetype_id"]["_type"]
        del self.restored["archetype_details"]["template_id"]["_type"]
        self.readings = self.restored["content"][0]["data"]["items"]

    def test_scale_can_change_only_with_exact_value_and_explicit_precision(self):
        height = self.readings[0]["items"][0]["value"]
        height["magnitude"] = Decimal("171.2")
        self.assertEqual(CHECKS["readback"](self.original, self.restored), 1)
        height["precision"] = 1
        with self.assertRaisesRegex(CHECKS["Mismatch"], "scalar-value"):
            CHECKS["readback"](self.original, self.restored)

    def test_repeated_answers_stay_ordered(self):
        items = self.readings[0]["items"]
        items[-1], items[-2] = items[-2], items[-1]
        with self.assertRaisesRegex(CHECKS["Mismatch"], "scalar-value"):
            CHECKS["readback"](self.original, self.restored)

    def test_boolean_does_not_equal_count_zero(self):
        self.readings[0]["items"][1]["value"]["magnitude"] = False
        with self.assertRaisesRegex(CHECKS["Mismatch"], "scalar-type"):
            CHECKS["readback"](self.original, self.restored)


if __name__ == "__main__":
    unittest.main()
