"""Offline fixtures, OET schema controls and one independent ADL dependency."""
import argparse
from copy import deepcopy
import csv
from hashlib import sha256
import json
import os
from pathlib import Path
import runpy
import subprocess
import tempfile
import unittest
from unittest.mock import patch

import jsonschema
from lxml import etree

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
CACHE = Path(os.getenv("COMPARISON_CACHE", "/workspace/bridge-comparison-cache"))
READER = runpy.run_path(str(HERE / "reader.py"))
READ = READER["read"]
PREPARE = READER["prepare"]
SIMPLE = (HERE / "inspection.oet").read_bytes()
NESTED = (HERE / "constraints.oet").read_bytes()
ADL = (ROOT / "formats/adl/inspection.adl").read_bytes()
MODEL = jsonschema.Draft202012Validator(json.loads((ROOT / "schemas/canonical-model.schema.json").read_bytes()))


def dependency():
    cache = CACHE.resolve()
    if cache.is_relative_to(ROOT) or os.pathsep in str(cache):
        raise ValueError("Unsafe library directory")
    sdk = runpy.run_path(str(ROOT / "scripts/comparison-java.py"))
    with sdk["LOCK"].open(encoding="utf-8") as lock:
        jars = [sdk["jar"](row, cache / "java-m2", False) for row in csv.DictReader(lock, delimiter="\t")]
    result = subprocess.run(["java", "-Xmx512m", "-Duser.language=en", "-Duser.country=US",
                             "-cp", os.pathsep.join(jars), ROOT / "formats/java/AdlReader.java", "adl14"],
                            input=ADL, capture_output=True, check=True, timeout=90)
    return json.loads(result.stdout)


class ImportTests(unittest.TestCase):
    def test_independent_jdk_validation(self):
        with READER["_schema_file"](CACHE).open("rb") as stream:
            schema = READER["_verified"](stream.read(65537))
        subprocess.run(["java", "-Xmx128m", "SchemaProbe.java"], input=schema, cwd=HERE,
                       check=True, capture_output=True, timeout=30)

    def test_namespace_and_structure(self):
        with patch("urllib.request.build_opener", side_effect=AssertionError):
            result = READ(NESTED, CACHE)
        model = result["canonical"]
        MODEL.validate(model)
        self.assertTrue(result["blocked"])
        self.assertEqual(result["excluded"], [n["id"] for n in model["clinical"]["nodes"]])
        self.assertEqual(model["metadata"]["language"], "und")
        self.assertEqual(model["sources"][0]["sha256"], sha256(NESTED).hexdigest())
        nodes = model["clinical"]["nodes"]
        self.assertEqual([n["rmClass"] for n in nodes],
                         ["COMPOSITION", "SECTION", "EVALUATION", "EVALUATION", "EVENT_CONTEXT", "ITEM_TREE"])
        self.assertEqual([n.get("parentId") for n in nodes],
                         [None, nodes[0]["id"], nodes[1]["id"], nodes[1]["id"], nodes[0]["id"], nodes[4]["id"]])
        self.assertEqual([n["order"] for n in nodes[2:4]], [0, 1])
        self.assertNotEqual(nodes[2]["id"], nodes[3]["id"])
        self.assertNotIn("occurrences", nodes[1])
        self.assertFalse(model["form"]["items"] or model["bindings"])

    def test_inert_evidence(self):
        result = READ(NESTED, CACHE)
        model = result["canonical"]
        codes = {loss["code"] for loss in result["losses"]}
        self.assertTrue({"OET_RULE_HIDE_ON_FORM", "OET_RULE_CLONE", "OET_RULE_DEFAULT",
                         "OET_RULE_CONSTRAINT", "OET_RULE_NULLFLAVOURCONSTRAINT", "OET_TEMPLATE_ID",
                         "OET_RULE_CONDITIONALNODE", "OET_CONDITIONAL"} <= codes)
        self.assertNotIn("never-resolve", json.dumps(result["losses"]))
        self.assertEqual(len(model["expressions"]), 2)
        self.assertTrue(all(e["executable"] is False for e in model["expressions"]))
        for c in model["constructs"]:
            self.assertEqual(sha256(c["payload"].encode()).hexdigest(), c["sha256"])
        rules = [etree.fromstring(c["payload"].encode()) for c in model["constructs"]
                 if c["namespace"].endswith("#Rule")]
        self.assertEqual([r.get("max") for r in rules], ["1", None, "0"])
        self.assertEqual(rules[1].findtext(".//{*}excludedValues"), "Other")
        self.assertEqual(rules[1].find(".//{*}termQueryId").get("queryName"), "test")

    def test_xsd_rejects_invalid_authoring(self):
        for before, after in [(b' path=', b' bad='), (b'min="1"', b'min="one"'),
                              (b"xsi:type=\"EVALUATION\"", b""), (b"<id>", b"<id/> <id>"),
                              (b"archetype_id=", b"concept_name="), (b"EVALUATION", b"unknown")]:
            with self.subTest(before=before), self.assertRaisesRegex(ValueError, "^OET_XSD$"):
                READ(SIMPLE.replace(before, after), CACHE)

    def test_unsafe_or_oversized(self):
        malicious = b'<!DOCTYPE template [<!ENTITY leak SYSTEM "file:///private-test">]>'
        for data in [SIMPLE.replace(b"<template ", malicious + b"<template "),
                     SIMPLE.replace(b"<id>", b"<?unsafe target?><id>"),
                     SIMPLE.replace(b"<id>", b'<id xsi:schemaLocation="https://example.org">'),
                     SIMPLE.replace(b"UTF-8", b"UTF-16"), SIMPLE.decode().encode("utf-16"),
                     SIMPLE.replace(b"openEHR/v1/Template", b"http://schemas.openehr.org/v1"),
                     SIMPLE.replace(b"<name>", b"<name>" + b" " * 8200),
                     SIMPLE.replace(b"<id>", b"<id>" + b"<x>" * 32 + b"</x>" * 32),
                     SIMPLE.replace(b"<id>", b"<id>" + b"<x/>" * 2048),
                     SIMPLE + b" " * 1048576, SIMPLE[:-10], b"\xff"]:
            with self.subTest(length=len(data)), self.assertRaisesRegex(ValueError, r"^OET_[A-Z0-9_]+$"):
                READ(data, CACHE)

    def test_offline_pins(self):
        with tempfile.TemporaryDirectory() as directory, patch("urllib.request.build_opener", side_effect=AssertionError):
            temp = Path(directory)
            pin = READER["_schema_file"](temp)
            with self.assertRaisesRegex(ValueError, "UNAVAILABLE"):
                READ(SIMPLE, temp)
            pin.write_bytes(b"untrusted")
            with self.assertRaisesRegex(ValueError, "DIGEST"):
                PREPARE(temp)
            with self.assertRaisesRegex(ValueError, "DIGEST"):
                READ(SIMPLE, temp)
            with self.assertRaisesRegex(ValueError, "EXTERNAL_CACHE"):
                PREPARE(ROOT)
            link = temp / "link"
            link.symlink_to(temp, target_is_directory=True)
            with self.assertRaisesRegex(ValueError, "EXTERNAL_CACHE"):
                READ(SIMPLE, link)
            linked = temp / "linked"
            linked.mkdir()
            (linked / pin.name).symlink_to(READER["_schema_file"](CACHE))
            with self.assertRaisesRegex(ValueError, "SCHEMA_FILE"):
                READ(SIMPLE, linked)
            PREPARE(CACHE)

    def test_unbound(self):
        result = READ(SIMPLE, CACHE)
        MODEL.validate(result["canonical"])
        self.assertTrue(result["blocked"])
        self.assertEqual(len(result["excluded"]), 1)
        self.assertEqual(len(result["canonical"]["clinical"]["nodes"]), 1)
        self.assertIn("OET_UNBOUND_REFERENCE", [item["code"] for item in result["losses"]])


class BindingTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.dep = dependency()

    def test_single_narrowing(self):
        snapshot = deepcopy(self.dep)
        result = READ(SIMPLE, CACHE, self.dep)
        self.assertEqual(self.dep, snapshot)
        self.assertEqual(result, READ(SIMPLE, CACHE, self.dep))
        model = result["canonical"]
        MODEL.validate(model)
        self.assertFalse(result["blocked"] or result["excluded"])
        self.assertEqual([s["sha256"] for s in model["sources"]], [sha256(d).hexdigest() for d in (SIMPLE, ADL)])
        selected = [n for n in model["clinical"]["nodes"] if n["rmClass"] == "ELEMENT"]
        self.assertEqual(self.dep["canonical"]["clinical"]["nodes"][2]["occurrences"]["min"], 0)
        self.assertEqual([n["occurrences"] for n in selected], [{"min": 1, "max": 1}] * 2)
        self.assertEqual(model["metadata"], self.dep["canonical"]["metadata"])
        self.assertIn("OET_ENTRY_TITLE_FROM_DEPENDENCY", [loss["code"] for loss in result["losses"]])
        title = next(c for c in model["constructs"] if c["namespace"].endswith("#name"))
        self.assertEqual(json.loads(title["payload"])["text"], "Equipment inspection")
        self.assertEqual(json.loads(title["payload"])["language"], "und")
        self.assertEqual(selected[0]["sourceRefs"][-1]["pointer"], "/template[1]/definition[1]/Rule[1]")
        self.assertEqual(selected[0]["cardinality"], selected[1]["cardinality"])
        self.assertEqual(selected[0]["cardinality"]["max"], 2)
        self.assertEqual(model["clinical"]["nodes"][3]["rmClass"], "DV_BOOLEAN")

    def test_refuse_partial_assembly(self):
        for before, after in [(b"at0002", b"at9999"), (b"at0002", b"at0002]/value[at0002"),
                              (b"inspection.v0", b"inspection.v1"), (b'EVALUATION"', b'OBSERVATION"'),
                              (b' min="1"', b''), (b'min="1"', b'min="0"'), (b'max="1"', b'max="0"'),
                              (b'max="1"', b'max="-1"'), (b' min=', b' hide_on_form="true" min='),
                              (b' min=', b' default="false" min='),
                              (b' archetype_id=', b' from_template="true" archetype_id='),
                              (b'/>', b'/><Rule path="/data[at0001]/items[at0002]" min="1" max="1"/>'),
                              (b'/>', b'/><Conditional><minimumAgeYears>1</minimumAgeYears></Conditional>')]:
            with self.subTest(before=before, after=after):
                result = READ(SIMPLE.replace(before, after), CACHE, self.dep)
                self.assertTrue(result["blocked"])
                self.assertEqual(len(result["excluded"]), 1)
                MODEL.validate(result["canonical"])
                self.assertNotIn("occurrences", result["canonical"]["clinical"]["nodes"][0])

    def test_conflicts_and_adl_guards(self):
        both = SIMPLE.replace(b'/>', b'/><Rule path="/data[at0001]/items[at0003]" min="1" max="1"/>')
        self.assertFalse(READ(both, CACHE, self.dep)["blocked"])
        dep = deepcopy(self.dep)
        for node in dep["canonical"]["clinical"]["nodes"]:
            if node["rmClass"] == "ELEMENT":
                node["cardinality"]["max"] = 1
        result = READ(both, CACHE, dep)
        self.assertTrue(result["blocked"])
        self.assertIn("OET_CARDINALITY_CONFLICT", [item["code"] for item in result["losses"]])
        for key, value in [("blocked", True), ("excluded", ["c3"])]:
            self.assertTrue(READ(SIMPLE, CACHE, self.dep | {key: value})["blocked"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--cache", type=Path, default=CACHE)
    options, rest = parser.parse_known_args()
    CACHE = options.cache
    unittest.main(argv=[__file__, *rest])
