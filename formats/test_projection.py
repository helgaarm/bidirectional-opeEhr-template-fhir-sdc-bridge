"""Boundary and replay tests for the isolated definition adapters and shared projection."""
from copy import deepcopy
from hashlib import sha256
import json
import os
from pathlib import Path
import runpy
import subprocess
import tempfile
import unittest

from jsonschema import Draft202012Validator, ValidationError
from referencing import Registry

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
API = runpy.run_path(str(ROOT / "scripts/formats.py"))
FIX = ROOT / "examples/formats"
CACHE = Path(os.environ.get("COMPARISON_CACHE", ROOT.parent / "bridge-comparison-cache"))
M2 = Path(os.environ.get("BRIDGE_M2", ROOT / ".cache/m2"))
DAY = "2026-12-18"
ADL = (HERE / "adl/inspection.adl").read_bytes()
OET = (HERE / "oet/inspection.oet").read_bytes()
OPT = API["OPT"]["FIXTURES"]["synthetic"]("03-finite")
SAVED = (FIX / "inspection-result.json").read_bytes()
WARNING = json.loads((ROOT / "contracts/conversion-warning.json").read_bytes())


class ProjectionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        temp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(temp.cleanup)
        cls.work = Path(temp.name)
        cls.runtime = API["Runtime"](cls.work, CACHE, M2)

    def test_blocked_ledger_and_source_evidence(self):
        for name in ["inspection", "constraints"]:
            data = (HERE / f"oet/{name}.oet").read_bytes()
            result = self.runtime.convert("oet", data, "4.0.1", "extended", DAY)
            self.assertEqual(result["report"]["status"], "blocked")
            self.assertNotIn("questionnaire", result)
            self.assertEqual(result["evidence"][0]["utf8"].encode(), data)
            self.assertTrue(all(n["disposition"] == "metadata-only" for n in result["manifest"]["nodes"]))
            self.assertIn("OET_UNBOUND_REFERENCE", {l["code"] for l in result["report"]["losses"]})
        strict = self.runtime.convert("opt14", OPT, "5.0.0", "strict", DAY)
        self.assertEqual(strict["report"]["coverage"]["structural"]["projected"], 0)
        self.assertNotIn("questionnaire", strict)
        self.assertEqual(strict["canonical"]["form"]["items"], [])
        self.assertIn("STRICT_EQUIVALENCE_UNPROVEN", {l["code"] for l in strict["report"]["losses"]})

    def test_conversion_warning_is_separate_and_replay_protected(self):
        for mode, status in (("extended", "review"), ("strict", "blocked")):
            result = self.runtime.convert("oet", OET, "4.3.0", mode, DAY, dependency=ADL)
            self.assertEqual(result["report"]["status"], status)
            warning = result["report"]["operationOutcome"]
            self.assertEqual(warning, WARNING)
            self.assertEqual(API["explain"](result).count(WARNING["issue"][0]["details"]["text"].encode()), 1)
            self.assertEqual(API["compact"](result).count(b"BRIDGE_CONVERSION_REVIEW"), 1)
            if status == "review":
                self.assertEqual(API["compact"](result["questionnaire"]), (FIX / "generated/bound.json").read_bytes())
            else:
                self.assertNotIn("questionnaire", result)
            warning["issue"][0]["details"]["text"] = "changed"
            with self.assertRaises((ValidationError, ValueError)):
                self.runtime.replay("oet", OET, API["compact"](result), ADL)
            del result["report"]["operationOutcome"]
            with self.assertRaises((ValidationError, ValueError)):
                self.runtime.replay("oet", OET, API["compact"](result), ADL)

    def test_replay_and_changed_dependency(self):
        original = self.runtime.replay("oet", OET, SAVED, ADL)
        self.assertEqual(API["compact"](original), SAVED)
        with self.assertRaises(ValueError):
            self.runtime.replay("oet", OET, SAVED, ADL + b"\n")
        with self.assertRaises(ValueError):
            self.runtime.replay("oet", OET, SAVED)
        bad = deepcopy(original)
        bad["questionnaire"]["item"][0]["item"][0]["required"] = False
        bad["report"]["target"]["sha256"] = sha256(API["compact"](bad["questionnaire"])).hexdigest()
        with self.assertRaises(ValueError):
            self.runtime.replay("oet", OET, API["compact"](bad), ADL)
        with self.assertRaises(ValidationError):
            self.runtime.replay("oet", OET, SAVED.replace(b'"required":true', b'"required":1', 1), ADL)

    def test_release_guards_and_languages(self):
        data = (HERE / "adl/inspection.adls").read_bytes()
        doc = self.runtime.convert("adl2", data, "4.3.0", "extended", DAY, "fr")
        self.assertNotIn("questionnaire", doc)
        self.assertIn("TITLE_TRANSLATION_MISSING", {l["code"] for l in doc["report"]["losses"]})
        for kind, data in (("opt2", data), ("adl2", ADL), ("adl14", data)):
            with self.assertRaises(subprocess.CalledProcessError):
                self.runtime.inspect(kind, data)
        for target, mode, day in (("R5","extended",DAY),("4.0.1","semantic",DAY),("4.0.1","strict","2026-02-29")):
            with self.assertRaises(ValueError):
                self.runtime.convert("opt14", OPT, target, mode, day)

    def test_sdc_versions_and_exclusions(self):
        for major, conflict in [("3", "RETIRED_EXTENSION"), ("4", "EXTENSION_OUTSIDE_RELEASE")]:
            data = (HERE / f"sdc/fixtures/stu{major}.json").read_bytes()
            valid = self.runtime.sdc(data, major + ".0.0")
            self.assertTrue(valid["reviewRequired"])
            self.assertEqual(valid["issues"], [])
            self.assertTrue(valid["storageExcluded"])
            cross = self.runtime.sdc(data, "4.0.0" if major == "3" else "3.0.0")
            self.assertIn(conflict, {i["code"] for i in cross["issues"]})
        bad = json.loads(data)
        bad["item"].append(bad["item"][0])
        with self.assertRaises(subprocess.CalledProcessError):
            self.runtime.sdc(API["compact"](bad), "4.0.0")

    def test_source_bounds_and_refusals(self):
        for invalid in (b"", b"\0", b"\xff", b"x" * (API["LIMIT"] + 1)):
            with self.assertRaises((ValueError, UnicodeError)):
                self.runtime.source("opt14", invalid)
        for invalid in (OPT.replace(b"utf-8", b"ISO-8859-1"), OPT.replace(b"<template ", b"<!DOCTYPE template><template "),
                        OPT.replace(b"openehr.org/v1", b"openehr.org/v2")):
            with self.assertRaises(ValueError):
                self.runtime.source("opt14", invalid)
        link = self.work / "link.opt"
        link.symlink_to(HERE / "oet/inspection.oet")
        with self.assertRaises(OSError):
            API["read_file"](link)
        for kind in ("opt14", "sentinel"):
            run = subprocess.run(["python3", ROOT / "scripts/formats.py", "inspect", kind, self.work / "sentinel.opt"],
                                 cwd=ROOT, timeout=15, capture_output=True)
            self.assertNotEqual(run.returncode, 0)
            self.assertFalse(run.stdout)
            self.assertNotIn(b"sentinel", run.stderr)

    def test_public_template_with_exclusions(self):
        path = CACHE / "cases/01-temperature.opt"
        data = path.read_bytes()
        case = json.loads((ROOT / "comparison/fixtures/manifest.json").read_bytes())["cases"][0]
        self.assertEqual(sha256(data).hexdigest(), case["sha256"])
        result = self.runtime.convert("opt14", data, "4.0.1", "extended", DAY)
        self.assertEqual(result["report"]["coverage"]["structural"],
                         {"total": 32, "projected": 5, "metadataOnly": 27, "formItems": 4})
        self.assertEqual(result["report"]["coverage"]["semantic"]["status"], "not-assessed")

    def test_r4_translations_retained_without_executing(self):
        q = FIX / "generated/translated.json"
        result = API["decode"](API["run"]([*self.runtime.java, "org.openehr.bridge.Main", "inspect-r4", q], ROOT))
        self.assertEqual({l["language"] for l in result["model"]["metadata"]["title"]}, {"en", "nb", "nn"})
        self.assertEqual(len(result["excluded"]), 3)
        self.assertEqual(len(result["model"]["form"]["items"][1]["labels"]), 3)

    def test_schema_refuses_unsupported_claims(self):
        doc = json.loads(SAVED)
        schema = self.runtime.contract
        schema.validate(doc)
        for pointer, value in (("status","approved"), ("mode","strict"), ("conformanceClaims", ["SDC"]),
                               ("coverage", {"semantic":{"status":"equivalent"}}), ("validation",{"target":"passed"})):
            mutated = deepcopy(doc)
            mutated["report"][pointer] = value
            self.assertFalse(schema.is_valid(mutated))
        schema = json.loads((ROOT / "schemas/versioned-reverse-result.schema.json").read_bytes())
        Draft202012Validator.check_schema(schema)
        validator = Draft202012Validator(schema, registry=Registry())
        for release in ["r4b", "r5"]:
            result = json.loads((FIX / f"fhir/generated-intake-{release}.json").read_bytes())
            validator.validate(result)
            result["report"]["source"]["version"] = "4.0.1"
            self.assertFalse(validator.is_valid(result))


if __name__ == "__main__":
    unittest.main()
