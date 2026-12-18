"""Offline OPT import checks. Keep the pinned public model in the external comparison cache."""
from copy import deepcopy
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import runpy
import subprocess
import tempfile
import unittest

from lxml import etree

ROOT = Path(__file__).resolve().parents[2]
VALIDATION = runpy.run_path(str(ROOT / "scripts/validate-reverse-opt.py"))
NS = {"": VALIDATION["NS"]}
MANIFEST = json.loads((ROOT / "comparison/fixtures/manifest.json").read_bytes())["cases"]


def compile_sources(cp, destination, sources):
    subprocess.run(["java", "-m", "jdk.compiler/com.sun.tools.javac.Main", "-proc:none",
                    "-encoding", "UTF-8", "-cp", cp, "-d", destination, *sources],
                   cwd=ROOT, check=True, timeout=90)


def bounds(expected):
    return {"min": expected["min"], "max": None if expected["max"] == -1 else expected["max"]}


class ReaderTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cache = Path(os.environ["COMPARISON_CACHE"]).resolve()
        cls.schema, jars = VALIDATION["prepare"](cache, False)
        folder = tempfile.TemporaryDirectory()
        cls.addClassCleanup(folder.cleanup)
        work = Path(folder.name)
        compile_sources(jars, work / "reader", [ROOT / "formats/java/OptReader.java"])
        cls.command = ["java", "-Xmx192m", "-cp", str(work / "reader") + os.pathsep + jars, "OptReader"]
        cp = subprocess.check_output(["python3", "scripts/core.py", "classpath"], cwd=ROOT,
                                     timeout=30, text=True).strip()
        compile_sources(cp, work / "core", sorted((ROOT / "core/src/main/java").rglob("*.java")))
        cls.core = ["java", "-Xmx192m", "-cp", str(work / "core") + os.pathsep + cp, "org.openehr.bridge.Main"]
        cls.model = work / "model.json"
        cls.fixtures = {}
        for case in MANIFEST:
            data = (cache / "cases" / case["file"]).read_bytes()
            if sha256(data).hexdigest() != case["sha256"]:
                raise ValueError("Fixture hash mismatch")
            cls.fixtures[case["id"]] = data

    def read(self, data):
        if isinstance(data, etree._Element):
            data = etree.tostring(data, encoding="UTF-8")
        xml = VALIDATION["parse"](data)
        self.schema.assertValid(xml)
        process = subprocess.run(self.command, input=data, capture_output=True, cwd=ROOT, timeout=20)
        self.assertEqual((process.returncode, process.stderr), (0, b""))
        out = json.loads(process.stdout)
        model = out["canonical"]
        self.assertEqual(model["sources"][0]["sha256"], sha256(data).hexdigest())
        self.assertEqual(model["sources"][0]["format"], "openEHR-OPT")
        self.assertEqual(model["sources"][0]["version"], "XML-v1")
        self.assertEqual(model["form"]["items"], [])
        self.assertEqual(model["bindings"], [])
        self.model.write_bytes(VALIDATION["compact"](model))
        check = subprocess.run([*self.core, "validate", "model", self.model], capture_output=True,
                               cwd=ROOT, timeout=20)
        self.assertEqual((check.returncode, json.loads(check.stdout)), (0, []))
        for node in model["clinical"]["nodes"]:
            ref = node["sourceRefs"][0]
            self.assertEqual(ref["syntax"], "xml-path")
            element = xml.find("." + ref["pointer"].removeprefix("/template"), NS)
            self.assertEqual(element.findtext("rm_type_name", namespaces=NS), node["rmClass"])
            self.assertEqual(element.findtext("node_id", namespaces=NS), node.get("nodeId", ""))
            if "cardinality" in node:
                parent = element.getparent()
                for key in ("ordered", "unique"):
                    value = parent.findtext("cardinality/is_" + key, namespaces=NS)
                    self.assertEqual(node["cardinality"][key], value in ("true", "1"))
            for label in node.get("labels", []):
                location = label["sourceRefs"][0]["pointer"]
                self.assertEqual(xml.find("." + location.removeprefix("/template"), NS).text, label["text"])
        for loss in out["losses"]:
            self.assertEqual(loss["document"], "source")
            self.assertIsNotNone(xml.find("." + loss["pointer"].removeprefix("/template"), NS))
        return out

    def test_manifest(self):
        probes = 0
        for case in MANIFEST:
            data = self.fixtures[case["id"]]
            expected = case["expect"]
            if expected["parse"] != "accepted":
                self.refused(data)
                continue
            with self.subTest(case=case["id"]):
                out = self.read(data)
                self.assertFalse(out["blocked"])
                model = out["canonical"]
                self.assertEqual(model["sources"][0]["artifactId"], expected["templateId"])
                nodes = model["clinical"]["nodes"]
                self.assertEqual(nodes[0]["rmClass"], expected["rootRmType"])
                for probe in expected["nodes"]:
                    probes += 1
                    node, = (n for n in nodes if re.sub(r"\[[^\]]+\]", "", n["path"]) == probe["path"])
                    self.assertNotIn(node["id"], out["excluded"])
                    self.assertEqual(node["rmClass"], probe["rmType"])
                    self.assertEqual(node.get("nodeId"), probe.get("nodeId"))
                    self.assertEqual(node["occurrences"], bounds(probe))
                    self.assertEqual(node["existence"], bounds(probe["existence"]))
                    if "cardinality" in probe:
                        self.assertEqual(bounds(node["cardinality"]), bounds(probe["cardinality"]))
                    if "units" in probe:
                        self.assertEqual(node["quantity"]["units"], [
                            {"symbol": u["unit"], "precision": {"min": u["precision"], "max": u["precision"]},
                             "range": {k: {"value": str(u[k]), "inclusive": u[k + "Inclusive"]}
                                       for k in ("min", "max")}} for u in probe["units"]])
                    if "codes" in probe:
                        terms = node["semantics"]["terms"]
                        self.assertEqual([t["code"] for t in terms], probe["codes"])
                        self.assertEqual([t["display"] for t in terms], ["Option A", "Option B"])
                        self.assertTrue(all(t["scope"] == "local" and t["archetypeId"] == nodes[1]["archetypeId"]
                                            and t["purpose"] == "answer" and t["status"] == "unresolved"
                                            for t in terms))
                if case["category"] == "public":
                    self.assertEqual((len(nodes), len(out["excluded"])), (32, 25))
                    self.assertEqual(nodes[11]["path"], "/content[openEHR-EHR-OBSERVATION.body_temperature.v2]"
                                     "/data[at0002]/events[at0003]/data[at0001]/items[at0004]/value")
                    self.assertEqual([t["system"] for t in nodes[10]["semantics"]["terms"]
                                      if t["purpose"] == "mapping"], ["LNC205", "SNOMED-CT"])
                    self.assertIn("OPT_COMPONENT_TEMPLATE_ID", {l["code"] for l in out["losses"]})
                    self.assertEqual(model["constructs"][0]["payload"], "ehrbase_multi_occurence.de.v1")
        self.assertEqual(probes, 29)

    def test_draft_readback(self):
        q = json.loads((ROOT / "examples/conversion/generated-simple.json").read_bytes())["questionnaire"]
        self.model.write_bytes(VALIDATION["compact"](q))
        simple = subprocess.check_output([*self.core, "reverse", self.model, "extended", "2026-12-18"],
                                         cwd=ROOT, timeout=20)
        for name in ("intake", "complex", "simple"):
            envelope = simple if name == "simple" else (ROOT / f"examples/reverse/generated-{name}.json").read_bytes()
            source = json.loads(envelope)
            data = source["opt"]["xml"].encode()
            self.assertIn(sha256(data).hexdigest(), VALIDATION["APPROVED_XML"].values())
            out = self.read(data)
            original = source["canonical"]["clinical"]["nodes"]
            nodes = out["canonical"]["clinical"]["nodes"]
            self.assertEqual(len(nodes), len(original))
            for before, after in zip(original, nodes):
                for key in ("archetypeId", "nodeId", "attribute", "rmClass", "existence", "cardinality", "occurrences"):
                    self.assertEqual(before.get(key), after.get(key))
                self.assertEqual(before.get("path", "/"), after["path"])
                self.assertEqual([v["text"] for v in before.get("labels", [])],
                                 [v["text"] for v in after.get("labels", [])])
            self.assertEqual(out["excluded"], ["opt-7", "opt-8"] if name == "complex" else [])

    def refused(self, data):
        process = subprocess.run(self.command, input=data, capture_output=True, cwd=ROOT, timeout=20)
        self.assertEqual((process.returncode, process.stdout, process.stderr), (2, b"", b""))

    def test_reader_guards(self):
        baseline = self.fixtures["02-synthetic"]
        for bad in (b"\x00", b"\xff", b"x" * 1_048_577, baseline.replace(b"utf-8", b"iso-8859-1"),
                    baseline.replace(b"<lower>1</lower>", b"<lower>2</lower>", 1),
                    baseline.replace(b"<lower_unbounded>false", b"<lower_unbounded>true", 1),
                    baseline.replace(b"<lower_included>true", b"<lower_included>false", 1)):
            self.refused(bad)

    def test_localised_labels_and_decimal_text(self):
        xml = VALIDATION["parse"](self.fixtures["02-synthetic"])
        xml.find(".//magnitude/lower", NS).text = "-0.0100"
        xml.find(".//magnitude/upper", NS).text = "10.12345678901234567890"
        xml.append(etree.fromstring(f"""<component_ontologies xmlns="{NS['']}"
                       archetype_id="openEHR-EHR-OBSERVATION.bridge_sample.v1">
                       <term_definitions language="nb"><items code="at0004">
                       <items id="text">Prøveverdi</items></items></term_definitions>
                       </component_ontologies>""".encode()))
        nodes = self.read(xml)["canonical"]["clinical"]["nodes"]
        self.assertEqual([row["text"] for row in nodes[5]["labels"]], ["Sample value", "Prøveverdi"])
        r = nodes[6]["quantity"]["units"][0]["range"]
        self.assertEqual((r["min"]["value"], r["max"]["value"]), ("-0.0100", "10.12345678901234567890"))

    def test_constraints_and_aggregate_counts(self):
        xml = VALIDATION["parse"](self.fixtures["02-synthetic"])
        xml.find(".//cardinality/interval/lower", NS).text = "2"
        out = self.read(xml)
        self.assertEqual(out["excluded"], ["opt-6", "opt-7"])
        self.assertIn("OPT_INCONSISTENT_COUNTS", {loss["code"] for loss in out["losses"]})
        xml = VALIDATION["parse"](self.fixtures["02-synthetic"])
        etree.SubElement(xml, "{" + NS[""] + "}constraints")
        out = self.read(xml)
        self.assertTrue(out["blocked"])
        self.assertEqual(len(out["excluded"]), 7)

    def test_withholding(self):
        for path, code in ((".//list", "OPT_UNIT_CONSTRAINT"),
                           (".//children[rm_type_name='ELEMENT']", "OPT_AMBIGUOUS_PATH"),
                           (".//children[rm_type_name='DV_QUANTITY']", "OPT_CHOICE"),
                           (".//term_definitions[@code='at0004']", "OPT_UNRESOLVED_LABEL")):
            with self.subTest(path=path):
                xml = VALIDATION["parse"](self.fixtures["02-synthetic"])
                element = xml.find(path, NS)
                element.addnext(deepcopy(element))
                out = self.read(xml)
                self.assertIn(code, {loss["code"] for loss in out["losses"]})
                self.assertIn("opt-6", out["excluded"])
                self.assertIn("opt-7", out["excluded"])
        xml = VALIDATION["parse"](self.fixtures["06-codes"])
        xml.find(".//code_list", NS).text = "unresolved-private-value"
        out = self.read(xml)
        self.assertEqual(out["excluded"], ["opt-6", "opt-7", "opt-8"])
        self.assertNotIn("unresolved-private-value", json.dumps(out["losses"]))


if __name__ == "__main__":
    unittest.main()
