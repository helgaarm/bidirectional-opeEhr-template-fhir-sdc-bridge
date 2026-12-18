#!/usr/bin/env python3
"""Offline checks of the two synthetic instance contracts and their local evidence."""

from calendar import isleap
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
import unittest

from jsonschema import Draft202012Validator, FormatChecker


ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "examples/data"
PINS = {
    "medicines": "0c2c2b3de80e67efab3f11b7a9cda2bb07512ba2ba8f297ffa17660549e2f5c1",
    "measurements": "a85e8add528042e900ec4cd0ec730a5682db7f0f4d3d6f29ee9837d1be29d18c",
}


def load(path):
    return json.loads(path.read_bytes())


def validator(name):
    schema = load(ROOT / "schemas" / f"instance-{name}.schema.json")
    if schema["$schema"] != Draft202012Validator.META_SCHEMA["$id"]:
        raise ValueError("Unexpected schema dialect")
    if schema["$id"] != f"urn:openehr-fhir-bridge:instance-{name}:0.1.0":
        raise ValueError("Unexpected schema identity")
    Draft202012Validator.check_schema(schema)
    return Draft202012Validator(schema, format_checker=FormatChecker())


class InstanceContracts(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.context = validator("context")
        cls.mapping = validator("mapping")
        cls.execution = load(DATA / "medicines/context.json")
        cls.spec = load(DATA / "measurements/mapping.json")

    def test_examples_and_byte_pins(self):
        for name, pin in PINS.items():
            with self.subTest(name=name):
                folder = DATA / name
                self.context.validate(load(folder / "context.json"))
                raw = (folder / "mapping.json").read_bytes()
                spec = json.loads(raw)
                self.mapping.validate(spec)
                self.assertEqual(spec["id"], f"synthetic-{name}")
                self.assertEqual(sha256(raw).hexdigest(), pin)
                if name == "medicines":
                    form = ROOT / "examples/reverse/inputs/medication-intake.json"
                    model = ROOT / "examples/reverse/generated-intake.json"
                else:
                    form, model = folder / "questionnaire.json", folder / "model.json"
                question = load(form)
                opt = load(model)["opt"]
                self.assertEqual(spec["questionnaire"], question["url"] + "|" + question["version"])
                self.assertEqual(spec["questionnaireSha256"], sha256(form.read_bytes()).hexdigest())
                self.assertEqual(spec["templateId"], opt["templateId"])
                self.assertEqual(spec["optSha256"], sha256(opt["xml"].encode("utf-8")).hexdigest())

    def test_shape_does_not_establish_trust(self):
        # Both changes are structurally valid. Neither can match DataPlan's mapping digest.
        raw = (DATA / "measurements/mapping.json").read_bytes()
        changed = dict(self.spec, questionnaireSha256="0" * 64)
        for sample in (raw + b" ", json.dumps(changed).encode("utf-8")):
            self.mapping.validate(json.loads(sample))
            self.assertNotEqual(sha256(sample).hexdigest(), PINS["measurements"])
        # A Questionnaire business version never selects the wire release.
        canonical = self.spec["questionnaire"].split("|")[0] + "|5.0.0"
        self.mapping.validate(dict(self.spec, questionnaire=canonical))
        self.assertFalse(self.mapping.is_valid(dict(self.spec, fhir="5.0.0")))

    def test_closed_objects(self):
        for name in PINS:
            for contract, schema in (("context", self.context), ("mapping", self.mapping)):
                source = load(DATA / name / f"{contract}.json")
                for index in range(-1, len(source.get("items", []))):
                    changed = deepcopy(source)
                    target = changed if index == -1 else changed["items"][index]
                    for field in list(target):
                        with self.subTest(name=name, contract=contract, index=index, field=field):
                            original = target.pop(field)
                            self.assertFalse(schema.is_valid(changed))
                            target[field] = None
                            self.assertFalse(schema.is_valid(changed))
                            target[field] = original
                    target["unknown"] = "synthetic"
                    self.assertFalse(schema.is_valid(changed))

    def test_fixed_context_and_composer(self):
        for key in self.execution.keys() - {"composerName", "authored", "startTime"}:
            with self.subTest(key=key):
                self.assertFalse(self.context.is_valid(self.execution | {key: "changed"}))
        for suffix in ("A", "Recorder 2-B", "R" * 80):
            self.context.validate(dict(self.execution, composerName="Synthetic " + suffix))
        for name in ("Recorder", "Synthetic ", "Synthetic " + "a" * 81, "Synthetic A\n", "Synthetic A:B", 1):
            self.assertFalse(self.context.is_valid(dict(self.execution, composerName=name)))

    def test_timestamp_boundaries(self):
        good = ("0001-01-01T00:00:00Z", "9999-12-31T23:59:59+00:00", "2000-02-29T00:00:00-14:00",
                "2024-04-30T23:59:59+14:00", "2024-12-31T01:02:03-00:01", "2024-12-31T01:02:03+13:59")
        bad_dates = ("0000-01-01", "0001-00-01", "1900-02-29", "2000-02-30", "2023-02-29", "2024-02-31",
                     "2024-04-31", "2024-06-31", "2024-09-31", "2024-11-31", "2024-12-00", "2024-13-01")
        bad_times = ("24:00:00Z", "00:60:00Z", "23:59:60Z", "12:00Z", "12:00:00.0Z", "12:00:00",
                     "12:00:00z", "12:00:00Z\n", "12:00:00-00:00", "12:00:00-14:01", "12:00:00+14:01",
                     "12:00:00+15:00", "12:00:00+01:60", "12:00:00+0000")
        for key in ("authored", "startTime"):
            for value in good:
                self.context.validate(self.execution | {key: value})
            for value in [d + "T12:00:00Z" for d in bad_dates] + ["2024-01-01T" + t for t in bad_times]:
                with self.subTest(key=key, timestamp=value):
                    self.assertFalse(self.context.is_valid(self.execution | {key: value}))

    def test_leap_cycle_without_optional_format_dependencies(self):
        timestamp = Draft202012Validator(self.context.schema["$defs"]["Timestamp"])
        for year in range(1800, 2200):
            with self.subTest(year=year):
                self.assertEqual(timestamp.is_valid(f"{year:04d}-02-29T00:00:00Z"), isleap(year))

    def test_mapping_identity_and_digests(self):
        for field in self.spec.keys() - {"questionnaireSha256", "optSha256", "items"}:
            with self.subTest(field=field):
                self.assertFalse(self.mapping.is_valid(self.spec | {field: "changed"}))
        for field in ("questionnaireSha256", "optSha256"):
            for digest in ("0" * 63, "a" * 65, "A" * 64, "g" * 64, "f" * 64 + "\n", 0):
                self.assertFalse(self.mapping.is_valid(self.spec | {field: digest}))
        canonical = self.spec["questionnaire"]
        for value in (canonical.split("|")[0], canonical + "|other", canonical + "\n", canonical.replace("https", "file")):
            self.assertFalse(self.mapping.is_valid(dict(self.spec, questionnaire=value)))
        self.assertFalse(self.mapping.is_valid(dict(self.spec, templateId=self.spec["templateId"] + "\n")))

    def test_item_shape_and_units(self):
        types = {"group": "CLUSTER", "integer": "DV_COUNT", "boolean": "DV_BOOLEAN",
                 "string": "DV_TEXT", "text": "DV_TEXT", "quantity": "DV_QUANTITY"}
        for name in PINS:
            spec = load(DATA / name / "mapping.json")
            for row in spec["items"]:
                with self.subTest(name=name, link=row["linkId"]):
                    bad = [{"linkId": link} for link in ("", " A", "A  B", "a" * 256, "a\n", "a\tb")]
                    bad += [{"nodeId": code} for code in ("at0000", "at0001", "at01", "id0002", "at0002\n")]
                    bad += [{"rmClass": rm} for rm in set(types.values()) if rm != types[row["type"]]]
                    bad += [{"required": 1}, {"repeats": "false"}, {"type": "choice"}]
                    path = row["path"]
                    bad += [{"path": value} for value in (path + "\n", path.replace("EVALUATION", "OBSERVATION"),
                                                          path.replace("at0001", "at0002"), "/items[at0002]",
                                                          path.removesuffix("/value") if path.endswith("/value")
                                                          else path + "/value")]
                    if row["type"] == "quantity":
                        bad += [{"unit": "CM"}, {"unit": "m"}, {"system": "https://unitsofmeasure.org"}]
                    else:
                        bad += [{"unit": "cm"}, {"system": "http://unitsofmeasure.org"}]
                    for mutation in bad:
                        self.assertFalse(self.mapping.is_valid(dict(spec, items=[row | mutation])))

    def test_item_count_and_uniqueness(self):
        group = self.spec["items"][0]
        self.assertFalse(self.mapping.is_valid(dict(self.spec, items=[])))
        self.assertFalse(self.mapping.is_valid(dict(self.spec, items=[group, group])))
        rows = [dict(group, linkId=f"row-{i}", nodeId=f"at{i:04d}",
                     path=group["path"].replace("at0002", f"at{i:04d}")) for i in range(2, 259)]
        self.mapping.validate(dict(self.spec, items=rows[:256]))
        self.assertFalse(self.mapping.is_valid(dict(self.spec, items=rows)))


if __name__ == "__main__":
    unittest.main()
