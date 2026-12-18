"""Offline projection checks using an invented ACTION and the synthetic OPT builders."""
import os
from pathlib import Path
import runpy
import tempfile
import unittest
from xml.etree import ElementTree as ET


ROOT = Path(__file__).resolve().parents[2]
API = runpy.run_path(str(ROOT / "scripts/formats.py"))
FIXTURES = API["OPT"]["FIXTURES"]
CACHE = Path(os.environ.get("COMPARISON_CACHE", ROOT.parent / "bridge-comparison-cache"))
M2 = Path(os.environ.get("BRIDGE_M2", ROOT / ".cache/m2"))
DAY = "2026-12-18"
field, member = FIXTURES["field"], FIXTURES["member"]


def fixed_name(owner, label):
    name = member(owner, "name", "DV_TEXT")
    value = member(name, "value", "STRING", kind="C_PRIMITIVE_OBJECT")
    field(field(value, "item", **{"xsi:type": "C_STRING"}), "list", label)


def action_opt(*, description=True, scope="ACTION", differential=False):
    root = ET.Element("template", {"xmlns": FIXTURES["NS"],
                                   "xmlns:xsi": "http://www.w3.org/2001/XMLSchema-instance"})
    language = field(root, "language")
    field(field(language, "terminology_id"), "value", "ISO_639-1")
    field(language, "code_string", "en")
    field(field(root, "template_id"), "value", "bridge.action_review.v1")
    field(root, "concept", "Synthetic action review")
    composition = field(root, "definition")
    FIXTURES["constraint"](composition, "COMPOSITION", "at0000")
    action = member(composition, "content", "ACTION", "at0000", kind="C_ARCHETYPE_ROOT", multiple=True)
    if description:
        tree = member(action, "description", "ITEM_TREE", "at0001")
        item = member(tree, "items", "ELEMENT", "at0002", multiple=True)
        member(item, "value", "DV_BOOLEAN", optional=True)
        fixed_name(item, "Sample flag")
    # The same value type would be eligible under description.
    protocol = member(action, "protocol", "ITEM_TREE", "at0003", optional=True)
    member(member(protocol, "items", "ELEMENT", "at0004", multiple=True), "value", "DV_TEXT")
    member(action, "time", "DV_DATE_TIME")
    transition = member(action, "ism_transition", "ISM_TRANSITION", "at0005")
    state = member(transition, "current_state", "DV_CODED_TEXT")
    code = member(state, "defining_code", "CODE_PHRASE", kind="C_CODE_PHRASE")
    field(field(code, "terminology_id"), "value", "synthetic")
    field(code, "code_list", "workflow-sentinel")
    fixed_name(action, "Sample action")
    archetype = f"openEHR-EHR-{scope}.action_review.v1"
    field(field(action, "archetype_id"), "value", archetype)
    FIXTURES["terms"](action, ["Entry", "Description", "Flag", "Protocol", "Protocol answer", "Transition"])
    field(field(composition, "archetype_id"), "value", "openEHR-EHR-COMPOSITION.action_review.v1")
    FIXTURES["terms"](composition, ["Document"])
    if differential:
        attr = field(field(root, "constraints"), "attributes")
        field(attr, "rm_attribute_name", "value")
        value = field(attr, "children")
        FIXTURES["constraint"](value, "DV_BOOLEAN")
        field(field(value, "default_value", **{"xsi:type": "DV_BOOLEAN"}), "value", "false")
        field(attr, "differential_path", f"/content[{archetype}]/description[at0001]/items[at0002]")
    return ET.tostring(root, encoding="utf-8", xml_declaration=True)


class ActionReviewTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        temp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(temp.cleanup)
        cls.runtime = API["Runtime"](Path(temp.name), CACHE, M2)

    def assert_blocked(self, result, code):
        self.assertEqual(result["report"]["status"], "blocked")
        self.assertNotIn("questionnaire", result)
        self.assertEqual(result["canonical"]["form"]["items"], [])
        self.assertEqual(result["canonical"]["bindings"], [])
        self.assertIn(code, {loss["code"] for loss in result["report"]["losses"] if loss["required"]})

    def test_action_requires_explicit_review(self):
        legacy = self.runtime.convert("opt14", action_opt(), "4.0.1", "extended", DAY)
        self.assert_blocked(legacy, "OPT_ARCHETYPE_ID")

    def test_only_description_projects_with_fixed_names_and_no_default(self):
        raw = action_opt()
        result = self.runtime.convert("opt14", raw, "4.0.1", "extended", DAY, opt_review=True)
        self.assertEqual(result["evidence"][0]["utf8"].encode(), raw)
        self.assertEqual(result["report"]["status"], "review")
        self.assertEqual(result["report"]["conformanceClaims"], [])
        projected = [n for n in result["manifest"]["nodes"] if n["disposition"] == "projected"]
        self.assertEqual([n["rmClass"] for n in projected], ["COMPOSITION", "ACTION", "ELEMENT", "DV_BOOLEAN"])
        self.assertTrue(projected[-1]["path"].endswith("/description[at0001]/items[at0002]/value"))
        workflow, = (loss for loss in result["report"]["losses"] if loss["code"] == "OPT_ACTION_WORKFLOW_REQUIRED")
        self.assertTrue(workflow["required"])
        self.assertEqual(workflow["sourceId"], projected[1]["sourceId"])
        document, = result["questionnaire"]["item"]
        action, = document["item"]
        question, = action["item"]
        self.assertNotIn(b"workflow-sentinel", API["compact"](result["questionnaire"]))
        self.assertEqual((action["type"], action["text"]), ("group", "Sample action"))
        self.assertEqual((question["type"], question["text"]), ("boolean", "Sample flag"))
        self.assertFalse(question["required"])
        self.assertNotIn("item", question)
        for item in (document, action, question):
            self.assertNotIn("initial", item)
            self.assertNotIn("enableWhen", item)

    def test_unsafe_action_branches_and_differential_stay_blocked(self):
        for raw, code in ((action_opt(description=False), "OPT_ROLE"),
                          (action_opt(scope="EVALUATION"), "OPT_ARCHETYPE_ID"),
                          (action_opt(differential=True), "OPT_DIFFERENTIAL")):
            with self.subTest(code=code):
                result = self.runtime.convert("opt14", raw, "4.0.1", "extended", DAY, opt_review=True)
                self.assert_blocked(result, code)
                if code == "OPT_DIFFERENTIAL":
                    root = "/template/constraints/attributes[1]"
                    self.assertEqual({l["code"]: l["pointer"] for l in result["report"]["losses"]
                                      if l["required"] and l["code"] in
                                      ("OPT_UNRESOLVED_DIFFERENTIAL_PATH", "OPT_DEFAULT_WITHHELD")}, {
                        "OPT_UNRESOLVED_DIFFERENTIAL_PATH": root + "/differential_path",
                        "OPT_DEFAULT_WITHHELD": root + "/children[1]/default_value",
                    })


if __name__ == "__main__":
    unittest.main()
