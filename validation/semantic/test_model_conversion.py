"""Synthetic coding controls and counterexamples for generic definition conversion."""
import json
import os
from pathlib import Path
import runpy
import subprocess
from tempfile import TemporaryDirectory
import unittest

ROOT = Path(__file__).resolve().parents[2]
FORMATS = runpy.run_path(str(ROOT / "scripts/formats.py"))
DATE = "2026-12-19"


def losses(doc):
    return {row["code"] for row in doc["report"]["losses"]}


class ModelConversion(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        tmp = TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        cls.work = Path(tmp.name)
        cls.runtime = FORMATS["Runtime"](cls.work, Path(os.environ["COMPARISON_CACHE"]),
                                         Path(os.environ.get("BRIDGE_M2", ROOT / ".cache/m2")))

    def cli(self, *args, expected=0):
        run = subprocess.run([*self.runtime.java, "org.openehr.bridge.Main", *args], cwd=ROOT,
                             capture_output=True, timeout=45)
        self.assertEqual(run.returncode, expected)
        self.assertFalse(run.stderr)
        return json.loads(run.stdout)

    def variant(self, data):
        path = self.work / "synthetic.json"
        path.write_bytes(data if isinstance(data, bytes) else FORMATS["compact"](data))
        return path

    def same_draft(self, first, second):
        self.assertNotEqual(first["report"]["canonicalSha256"], second["report"]["canonicalSha256"])
        self.assertEqual(FORMATS["compact"](first["questionnaire"]), FORMATS["compact"](second["questionnaire"]))
        for doc in (first, second):
            self.assertEqual(doc["report"]["status"], "review")
            self.assertEqual(doc["report"]["coverage"]["semantic"]["status"], "not-assessed")

    def test_web_template_unit_change(self):
        raw = (ROOT / "examples/conversion/measurements.json").read_bytes()
        drafts = []
        for symbol in ("mg", "g"):
            # Edit just the symbol and matching label without rounding the original decimal constraints.
            source = raw.replace(b'"u"', json.dumps(symbol).encode())
            doc = self.cli("convert", self.variant(source), "extended", DATE)
            leaf, = (n for n in doc["canonical"]["clinical"]["nodes"] if n["rmClass"] == "DV_QUANTITY")
            unit = leaf["quantity"]["units"][0]
            self.assertEqual(unit["symbol"], symbol)
            self.assertEqual(unit["range"]["min"], {"value": "-0.0100", "inclusive": True})
            self.assertEqual(unit["range"]["max"], {"value": "1.000000000000000001", "inclusive": False})
            self.assertIn("QUANTITY_CONSTRAINTS_NOT_EXPORTED", losses(doc))
            drafts.append(doc)
        self.same_draft(*drafts)

    def test_oet_dependency_changes_observation_time(self):
        template = (ROOT / "formats/oet/inspection.oet").read_bytes()
        dependency = (ROOT / "formats/adl/inspection.adl").read_bytes()
        drafts = []
        for when in ("before transport", "after transport"):
            altered = dependency.replace(b"seal is intact.", f"seal is intact {when}.".encode())
            doc = self.runtime.convert("oet", template, "4.3.0", "extended", DATE, dependency=altered)
            node, = (n for n in doc["canonical"]["clinical"]["nodes"] if n.get("nodeId") == "at0002")
            self.assertIn(when, node["semantics"]["description"])
            self.assertEqual(node["occurrences"], {"min": 1, "max": 1})
            self.assertEqual(doc["evidence"][1]["utf8"], altered.decode())
            drafts.append(doc)
        self.same_draft(*drafts)
        with self.assertRaises(ValueError):
            self.runtime.replay("oet", template, FORMATS["compact"](drafts[0]), dependency=altered)

    def test_local_opt_answer_descriptions(self):
        raw = FORMATS["OPT"]["FIXTURES"]["synthetic"]("06-codes")
        drafts = []
        for when in (b"Only before service", b"Only after service"):
            source = raw.replace(b"Synthetic Option A", when)
            doc = self.runtime.convert("opt14", source, "5.0.0", "extended", DATE)
            self.assertIn(when, doc["evidence"][0]["utf8"].encode())
            leaf, = (i for i in doc["canonical"]["form"]["items"] if i["kind"] == "question")
            option = leaf["options"][0]
            self.assertEqual((option["purpose"], option["archetypeId"], option["code"]),
                             ("answer", "openEHR-EHR-OBSERVATION.bridge_sample.v1", "at0005"))
            item = doc["questionnaire"]["item"][0]["item"][0]["item"][0]["item"][0]
            self.assertEqual((item["type"], item["answerConstraint"]), ("coding", "optionsOnly"))
            self.assertEqual(item["answerOption"][0]["valueCoding"], {"code": "at0005", "display": "Option A"})
            self.assertIn("LOCAL_ANSWER_SCOPE_IN_MANIFEST", losses(doc))
            drafts.append(doc)
        self.same_draft(*drafts)

    def test_translated_boolean_polarity(self):
        raw = (ROOT / "formats/adl/inspection.adls").read_bytes()
        changed = raw.replace(b"Forseglingen er intakt", b"Forseglingen er ikke intakt")
        first, second = (self.runtime.convert("adl2", data, "4.3.0", "extended", DATE, "nb")
                         for data in (raw, changed))
        before, after = (d["questionnaire"]["item"][0]["item"][0] for d in (first, second))
        self.assertEqual(before["linkId"], after["linkId"])
        self.assertEqual(before["type"], "boolean")
        self.assertEqual(before["text"], "Forseglingen er intakt")
        self.assertEqual(after, {**before, "text": "Forseglingen er ikke intakt"})
        self.assertEqual(second["report"]["coverage"]["semantic"]["status"], "not-assessed")

    def test_duplicate_answer_identity(self):
        for release, name in (("4.3.0", "r4b"), ("5.0.0", "r5")):
            with self.subTest(release=release):
                form = json.loads((ROOT / f"examples/formats/fhir/choices-{name}.json").read_bytes())
                form["item"][0]["answerOption"][0]["valueCoding"]["code"] = "phone"
                result = self.cli("reverse-fhir", release, self.variant(form), "extended", DATE, expected=3)
                self.assertNotIn("opt", result)
                self.assertNotIn("options", result["canonical"]["form"]["items"][0])
                collision, = (i for i in result["report"]["losses"] if i["code"] == "Q_DUPLICATE_CODING")
                self.assertEqual((collision["document"], collision["pointer"]), ("source", "/item/0/answerOption"))
                raw = json.loads(result["canonical"]["constructs"][1]["payload"])
                self.assertEqual(raw, form["item"][0])

    def test_discovery_keeps_conflicting_wording_out_of_reuse(self):
        form = json.loads((ROOT / "mappings/openehr/reuse-demo-questionnaire.json").read_bytes())
        item = form["item"][0]["item"][0]
        item["prefix"] = "Before cleaning"
        item["code"][0]["display"] = "Has the equipment been checked AFTER cleaning?"
        path = self.variant(form)
        storage = self.cli("reverse", path, "extended", DATE)
        self.assertEqual(storage["report"]["coverage"]["structural"]["projected"], 3)
        self.assertTrue({"Q_PREFIX_METADATA_ONLY", "CODES_NOT_BOUND_IN_OPT"} <= losses(storage))
        self.assertNotIn("cleaning", storage["opt"]["xml"])
        self.assertEqual(json.loads(storage["canonical"]["constructs"][2]["payload"]), item)
        args = [path, "examples/semantic/catalog.json", "examples/semantic/concept-map.json",
                "examples/poc/template.json"]
        result = self.cli("semantic-discover", *args)
        self.assertEqual(result["status"], "unresolved")
        self.assertEqual(len(result["candidates"]), 4)
        self.assertFalse(any(c["eligible"] for c in result["candidates"]))
        self.assertTrue(any(c["lexicalScore"] == 100 and c["terminology"]["kind"] == "equivalent"
                            for c in result["candidates"]))
        pointers = {(i["code"], i["pointer"]) for i in result["losses"] if i["document"] == "questionnaire"}
        self.assertIn(("UNACCOUNTED_ITEM_PREFIX", "/item/0/item/0/prefix"), pointers)
        self.assertIn(("UNACCOUNTED_CODING_DISPLAY", "/item/0/item/0/code/0/display"), pointers)
        self.assertFalse(self.cli("semantic-request", *args)["candidates"])


if __name__ == "__main__":
    unittest.main()
