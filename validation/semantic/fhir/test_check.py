"""Test the synthetic R4 evidence inputs without Java or downloads."""
import hashlib
import json
from pathlib import Path
import runpy
from tempfile import TemporaryDirectory
import unittest

CHECK = runpy.run_path(str(Path(__file__).with_name("check.py")))


class Staging(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name)
        self.records = CHECK["stage"](self.folder)

    def test_exact_inputs_and_recorded_digests(self):
        report = json.loads(Path(__file__).with_name("evidence.json").read_bytes())
        fixtures = {
            "concept-map.json": CHECK["MAP"],
            "reuse-demo-questionnaire.json": CHECK["FORMS"] / "reuse-demo-questionnaire.json",
            "reuse-temperature-questionnaire.json": CHECK["FORMS"] / "reuse-temperature-questionnaire.json",
            "history-questionnaire.json": CHECK["ROOT"] / "examples/semantic/history/questionnaire.json",
        }
        self.assertEqual({k for k, v in self.records.items() if v["kind"] == "fixture"}, set(fixtures))
        self.assertEqual(list(self.records), [c["case"] + ".json" for c in report["cases"]])
        for name, recorded in zip(self.records, report["cases"], strict=True):
            raw = (self.folder / name).read_bytes()
            if recorded["kind"] == "fixture":
                self.assertEqual(raw, fixtures[name].read_bytes())
            self.assertEqual(recorded["validatedBytesSha256"], hashlib.sha256(raw).hexdigest())
            for key, value in self.records[name].items():
                self.assertEqual(recorded[key], value)

    def test_probes_change_one_fact_each(self):
        original = json.loads(CHECK["MAP"].read_bytes())
        for name in ("changed-equivalence", "wrong-source-version"):
            case = self.records[name + ".json"]
            self.assertEqual(case["kind"], "limit-probe")
            self.assertNotIn("expectedErrors", case)
            probe = json.loads((self.folder / (name + ".json")).read_bytes())
            group = probe["group"][0]
            if name == "changed-equivalence":
                target = group["element"][0]["target"][0]
                self.assertEqual(target["equivalence"], "wider")
                target["equivalence"] = "equivalent"
            else:
                self.assertEqual(group["sourceVersion"], "v2")
                group["sourceVersion"] = "v1"
            self.assertEqual(probe, original)

    def test_malformed_controls_are_distinct_from_probes(self):
        def control(name):
            case = self.records[name]
            self.assertEqual(case["kind"], "negative")
            self.assertEqual(len(case["expectedErrors"]), 1)
            return json.loads((self.folder / name).read_bytes())

        missing = control("missing-equivalence.json")
        self.assertNotIn("equivalence", missing["group"][0]["element"][0]["target"][0])
        narrower = control("narrower-without-comment.json")
        target = narrower["group"][0]["element"][0]["target"][0]
        self.assertEqual(target["equivalence"], "narrower")
        self.assertNotIn("comment", target)
        parent = control("duplicate-link.json")["item"][0]
        self.assertEqual(parent["linkId"], parent["item"][0]["linkId"])


if __name__ == "__main__":
    unittest.main()
