"""Source-specific review must distinguish same-path siblings without synthesizing clinical paths."""
from copy import deepcopy
import os
from pathlib import Path
import runpy
import subprocess
from tempfile import TemporaryDirectory
import unittest
from xml.etree import ElementTree as ET

HERE = Path(__file__).resolve().parent
HELPERS = runpy.run_path(str(HERE / "test_action_review.py"))
API, DAY, ROOT = (HELPERS[k] for k in ("API", "DAY", "ROOT"))
build = API["OPT"]["FIXTURES"]
field, member = build["field"], build["member"]
fixed_name = HELPERS["fixed_name"]


def repeated(change=None):
    root = ET.Element("template", {"xmlns": build["NS"], "xmlns:xsi": "http://www.w3.org/2001/XMLSchema-instance"})
    lang = field(root, "language")
    field(field(lang, "terminology_id"), "value", "ISO_639-1")
    field(lang, "code_string", "en")
    field(field(root, "template_id"), "value", "bridge.repeated.v1")
    field(root, "concept", "Synthetic review")
    doc = field(root, "definition")
    build["constraint"](doc, "COMPOSITION", "at0000")
    entry = member(doc, "content", "EVALUATION", "at0000", kind="C_ARCHETYPE_ROOT", multiple=True)
    tree = member(entry, "data", "ITEM_TREE", "at0001")
    first = member(tree, "items", "CLUSTER", "at0002", multiple=True)
    answer = member(first, "items", "ELEMENT", "at0003", multiple=True)
    member(answer, "value", "DV_BOOLEAN", optional=True)
    context = ET.Element("children", {"xsi:type": "C_COMPLEX_OBJECT"})
    build["constraint"](context, "ELEMENT", "at0004")
    value = member(context, "value", "DV_TEXT", optional=True)
    string = member(value, "value", "STRING", kind="C_PRIMITIVE_OBJECT")
    field(field(string, "item", **{"xsi:type": "C_STRING"}), "list", "Fixed answer sentinel")
    first.find("attributes").insert(-1, context)
    other = deepcopy(first)
    tree.find("attributes").insert(-1, other)
    fixed_name(first, "Example A")
    if change != "absent":
        fixed_name(other, "Example B")
        name = other.find("attributes[rm_attribute_name='name']")
        item = name.find("children/attributes/children/item")
        if change in ("matching", "invisible"):
            item.find("list").text = "example  a " if change == "matching" else "Example A\u200b"
        if change == "optional":
            name.find("existence/lower").text = "0"
        if change in ("list_open", "list", "assumed_value"):
            field(item, change, "true")
        if change == "repeating":
            other.find("occurrences/upper").text = "2"
    field(field(entry, "archetype_id"), "value", "openEHR-EHR-EVALUATION.example.v1")
    build["terms"](entry, ["Entry", "Tree", "Dictionary label", "Flag", "Context"])
    field(field(doc, "archetype_id"), "value", "openEHR-EHR-COMPOSITION.example.v1")
    build["terms"](doc, ["Document"])
    return ET.tostring(root, encoding="utf-8", xml_declaration=True)


class NameReviewTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        work = TemporaryDirectory()
        cls.addClassCleanup(work.cleanup)
        cls.runtime = API["Runtime"](Path(work.name),
                                     Path(os.environ.get("COMPARISON_CACHE", ROOT.parent / "bridge-comparison-cache")),
                                     Path(os.environ.get("BRIDGE_M2", ROOT / ".cache/m2")))

    def convert(self, raw, mode="extended", enabled=True):
        return self.runtime.convert("opt14", raw, "4.0.1", mode, DAY, opt_review=enabled)

    def test_occurrences_keep_distinct_review_links_and_exact_evidence(self):
        raw = repeated()
        result = self.convert(raw)
        self.assertEqual(result, self.runtime.replay("opt14", raw, API["compact"](result)))
        self.assertNotIn("questionnaire", self.convert(raw, enabled=False))
        self.assertNotIn("questionnaire", self.convert(raw, mode="strict"))
        items = result["questionnaire"]["item"][0]["item"][0]["item"]
        self.assertEqual([x["text"] for x in items], ["Example A", "Example B"])
        self.assertNotIn(b"Fixed answer sentinel", API["compact"](result["questionnaire"]))
        self.assertEqual([x["item"][0]["required"] for x in items], [False, False])
        clusters = [n for n in result["canonical"]["clinical"]["nodes"] if n["rmClass"] == "CLUSTER"]
        self.assertTrue(all(n["labels"][0]["text"] == "Dictionary label" for n in clusters))
        self.assertEqual(len({n["path"] for n in clusters}), 1)
        self.assertEqual(len({n["sourceRefs"][0]["pointer"] for n in clusters}), 2)
        losses = [l["code"] for l in result["report"]["losses"] if l["required"]]
        for code in ("OPT_AMBIGUOUS_PATH_REVIEW_ONLY", "OPT_OMITTED_SIBLING_OWNER", "OPT_UNPROJECTED_ELEMENT_OWNER"):
            self.assertEqual(losses.count(code), 2)
        links = {n["linkId"] for n in result["canonical"]["form"]["items"]}
        self.assertEqual(len(links), 6)
        changed = self.convert(raw + b"\n")
        self.assertTrue(links.isdisjoint(n["linkId"] for n in changed["canonical"]["form"]["items"]))
        self.assertIn(b"Review only", API["explain"](result))
        items.reverse()
        with self.assertRaises(ValueError):
            self.runtime.replay("opt14", raw, API["compact"](result))

    def test_unqualified_set_blocks_both_siblings(self):
        for change in ("absent", "matching", "invisible", "optional", "list", "list_open", "assumed_value", "repeating"):
            with self.subTest(change=change):
                result = self.convert(repeated(change))
                self.assertNotIn("questionnaire", result)
                self.assertEqual([l["code"] for l in result["report"]["losses"]].count("OPT_AMBIGUOUS_PATH"), 2)

    def test_policy_scope_and_downgrade(self):
        with TemporaryDirectory() as temp:
            file = Path(temp) / "example.opt"
            file.write_bytes(repeated())
            attempt = subprocess.run(["python3", ROOT / "scripts/formats.py", "convert", "opt14", file,
                                      "--date", DAY, "--mode", "extended", "--target", "4.0.1", "--opt"],
                                     cwd=ROOT, timeout=60, capture_output=True)
            self.assertEqual((attempt.returncode, attempt.stdout), (1, b""))
        raw = repeated()
        for kind, target in (("opt14", "4.3.0"), ("opt14", "5.0.0"), ("adl14", "4.0.1")):
            with self.assertRaises(ValueError):
                self.runtime.convert(kind, raw, target, "extended", DAY, opt_review=True)
        with self.assertRaises(subprocess.CalledProcessError):
            self.runtime.convert("opt14", raw, "4.0.1", "extended", DAY, "nb", opt_review=True)
        result = self.convert(raw)
        for section, field_name, value in (("report", "engineVersion", "definition-forms-0.1.1"),
                                           ("request", "version", "5.0.0"), ("request", "format", "oet"),
                                           ("report", "reviewRequired", [])):
            bad = deepcopy(result)
            bad[section][field_name] = value
            self.assertFalse(self.runtime.contract.is_valid(bad))
        del result["request"]["projection"]
        self.assertFalse(self.runtime.contract.is_valid(result))


if __name__ == "__main__":
    unittest.main()
