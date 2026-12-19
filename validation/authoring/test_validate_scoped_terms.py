"""Test the proof required before building a private UCUM fragment, without invoking Java."""
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
import validate_scoped_terms as terms


class UnitEvidence(unittest.TestCase):
    def setUp(self):
        self.temp = TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.folder = Path(self.temp.name)
        (self.folder / "terms").mkdir()
        self.fragment = self.folder / "terms/units.json"
        codes = [{"system": terms.SYSTEM, "version": "2.2", "code": code, "display": code} for code in ("g", "kg")]
        field = {"extension": [{"valueCoding": q} for q in codes]}
        self.form = terms.compact({"item": [{"item": [field]}]})
        self.model = terms.decode(terms.read(terms.scoped.ROOT / "examples/clinical-models/paired-measurements.json"))
        self.output = ("2.2 " + terms.ESSENCE + "\ng mass g g\nkg mass g kg\nKg invalid\ns other s s\nmg mass g mg\n").encode()

    def build(self, form, evidence):
        with patch.object(terms.subprocess, "run") as run:
            run.return_value.stdout = evidence
            return terms.units(self.folder, self.model, form)

    def test_exact_pair_only(self):
        self.build(self.form, self.output)
        fragment = terms.decode(self.fragment.read_bytes())
        self.assertTrue(fragment["caseSensitive"])
        self.assertEqual(fragment["content"], "fragment")
        self.assertEqual(fragment["concept"], [{"code": c, "display": c} for c in ("g", "kg")])

    def test_altered_forms_cannot_define_the_dictionary(self):
        for case, changed in terms.alterations(self.form):
            with self.subTest(case=case), self.assertRaises(ValueError):
                self.build(changed, self.output)
            self.assertFalse(self.fragment.exists())

    def test_incorrect_dictionary_or_missing_control_fails(self):
        for bad in (self.output.replace(b"2.2 ", b"2.0.1 "), self.output.replace(b"kg mass", b"kg other"),
                    self.output.replace(terms.ESSENCE.encode(), b"other"), self.output.split(b"mg mass")[0]):
            with self.assertRaises(ValueError):
                self.build(self.form, bad)
            self.assertFalse(self.fragment.exists())

    def test_profile_information_and_independent_warning_retained(self):
        names = [terms.MASS, "unit-version", "unit-Kg", "unit-s", "unit-mg"]
        base = terms.expectations(names + ["independent"], False)
        self.assertEqual(base["independent"][0][1].split("#")[-1], "dom-6")
        self.assertEqual(base[terms.MASS], [])
        profile = terms.expectations(names, True)
        self.assertEqual([s for s, _, _ in profile[terms.MASS]], ["information", "information"])
        self.assertEqual(profile["unit-mg"][0][1], "UNKNOWN_CODE_IN_FRAGMENT")


if __name__ == "__main__":
    unittest.main()
