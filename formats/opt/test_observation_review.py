"""Offline checks for explicit review of a synthetic standalone OBSERVATION."""
import os
from pathlib import Path
import runpy
import tempfile
import unittest

from lxml import etree

ROOT = Path(__file__).resolve().parents[2]
API = runpy.run_path(str(ROOT / "scripts/formats.py"))
NS = {"": API["OPT"]["NS"]}
CACHE = Path(os.environ.get("COMPARISON_CACHE", ROOT.parent / "bridge-comparison-cache"))
M2 = Path(os.environ.get("BRIDGE_M2", ROOT / ".cache/m2"))
DAY = "2026-12-18"


def observation(system="Fixture(2024)", lower=1, upper=1):
    """Lift the generated measurement from its COMPOSITION. Keep the original dictionary."""
    xml = etree.fromstring(API["OPT"]["FIXTURES"]["synthetic"]("04-units"))
    root = xml.find("definition", NS)
    root[:] = list(root.find("attributes/children", NS))
    root.find("occurrences/lower", NS).text = str(lower)
    root.find("occurrences/upper", NS).text = str(upper)
    events = root.find(".//attributes[rm_attribute_name='events']", NS)
    events.find("existence/lower", NS).text = "0"
    events.find("children/occurrences/lower", NS).text = "0"
    events.find("children/occurrences/upper", NS).text = "3"
    root.find(".//attributes[rm_attribute_name='value']/existence/lower", NS).text = "0"
    root.find(".//magnitude/upper", NS).text = "10.00"

    binding = etree.SubElement(root, etree.QName(NS[""], "term_bindings"), terminology="Fixture")
    item = etree.SubElement(binding, etree.QName(NS[""], "items"), code="at0000")
    phrase = etree.SubElement(item, etree.QName(NS[""], "value"))
    terminology = etree.SubElement(phrase, etree.QName(NS[""], "terminology_id"))
    etree.SubElement(terminology, etree.QName(NS[""], "value")).text = system
    etree.SubElement(phrase, etree.QName(NS[""], "code_string")).text = "example-01"
    return etree.tostring(xml, encoding="utf-8")


class ObservationReviewTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        work = tempfile.TemporaryDirectory()
        cls.addClassCleanup(work.cleanup)
        cls.runtime = API["Runtime"](Path(work.name), CACHE, M2)

    def assert_blocked(self, result, diagnostic):
        self.assertNotIn("questionnaire", result)
        self.assertEqual(result["report"]["status"], "blocked")
        self.assertEqual(result["canonical"]["form"]["items"], [])
        self.assertEqual(result["canonical"]["bindings"], [])
        self.assertIn(diagnostic, {row["code"] for row in result["report"]["losses"] if row["required"]})

    def test_review_requires_opt_in(self):
        raw = observation()
        default = self.runtime.convert("opt14", raw, "4.0.1", "extended", DAY)
        self.assert_blocked(default, "OPT_ROOT")
        self.assertIn("OPT_BINDING_SYSTEM", {row["code"] for row in default["report"]["losses"]})
        result = self.runtime.convert("opt14", raw, "4.0.1", "extended", DAY, opt_review=True)
        report = result["report"]
        self.assertEqual(report["status"], "review")
        self.assertNotEqual(report["id"], default["report"]["id"])
        self.assertEqual(report["conformanceClaims"], [])
        self.assertEqual(report["coverage"]["semantic"]["status"], "not-assessed")
        required = {row["code"] for row in report["losses"] if row["required"]}
        self.assertIn("OPT_STANDALONE_OBSERVATION", required)
        self.assertIn("OPT_BINDING_VERSION_UNVERIFIED", required)
        self.assertIn("UNITS_RANGE_AND_PRECISION_NOT_ENFORCED", required)
        self.assertEqual(result["evidence"][0]["utf8"].encode(), raw)
        self.assert_measurement(result["canonical"]["clinical"]["nodes"])
        self.assert_questionnaire(result["questionnaire"])

    def assert_measurement(self, nodes):
        root = nodes[0]
        self.assertEqual((root["rmClass"], root["path"]), ("OBSERVATION", "/"))
        mapping, = [t for t in root["semantics"]["terms"] if t["purpose"] == "mapping"]
        self.assertEqual((mapping["system"], mapping["version"], mapping["code"]),
                         ("Fixture", "2024", "example-01"))
        self.assertEqual((mapping["status"], mapping["equivalence"]), ("unresolved", "unknown"))
        self.assertIn("/template/definition/term_bindings[1]/items[1]",
                      {ref["pointer"] for ref in root["sourceRefs"]})
        value, = [n for n in nodes if n["rmClass"] == "DV_QUANTITY"]
        self.assertEqual(value["path"], "/data[at0001]/events[at0002]/data[at0003]/items[at0004]/value")
        self.assertEqual(value["quantity"]["units"], [
            {"symbol": "m", "precision": {"min": 2, "max": 2},
             "range": {"min": {"value": "0", "inclusive": False},
                       "max": {"value": "10.00", "inclusive": True}}},
            {"symbol": "cm", "precision": {"min": 0, "max": 0},
             "range": {"min": {"value": "1", "inclusive": True},
                       "max": {"value": "950", "inclusive": False}}},
        ])

    def assert_questionnaire(self, questionnaire):
        group, = questionnaire["item"]
        event, = group["item"]
        question, = event["item"]
        self.assertEqual([(i["type"], i["required"], i["repeats"]) for i in (group, event, question)],
                         [("group", True, False), ("group", False, True), ("quantity", False, False)])
        for item in (group, event, question):
            self.assertNotIn("code", item)
            self.assertNotIn("initial", item)
        self.assertNotIn("answerOption", question)
        self.assertNotIn(b"example-01", API["compact"](questionnaire))
        self.assertNotIn(b"unitsofmeasure.org", API["compact"](questionnaire))

    def test_root_must_be_singleton(self):
        for lower, upper in ((0, 1), (1, 2)):
            with self.subTest(lower=lower, upper=upper):
                raw = observation(system="Fixture", lower=lower, upper=upper)
                result = self.runtime.convert("opt14", raw, "4.0.1", "extended", DAY, opt_review=True)
                self.assert_blocked(result, "OPT_ROOT")

    def test_binding_requires_exact_identifier_and_version(self):
        for system in ("fixture(2024)", "Fixture(024)", "Fixture(2024)extra"):
            with self.subTest(system=system):
                raw = observation(system)
                result = self.runtime.convert("opt14", raw, "4.0.1", "extended", DAY, opt_review=True)
                self.assert_blocked(result, "OPT_BINDING_SYSTEM")
                self.assertIn("OPT_UNRESOLVED_LABEL", {row["code"] for row in result["report"]["losses"]})


if __name__ == "__main__":
    unittest.main()
