"""Offline inspection tests. The HL7 validator runs separately."""
import csv
from hashlib import sha256
import json
from pathlib import Path
import unittest
from unittest.mock import patch

if __package__:
    from . import inventory
    from .reader import CORE, INDEX, R4, RELEASES, SDC, TRANSLATION, read
else:
    import inventory
    from reader import CORE, INDEX, R4, RELEASES, SDC, TRANSLATION, read

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
STU3, STU4 = RELEASES
Q = SDC + "sdc-questionnaire"
FIXTURES = {v: (HERE / "fixtures" / f"stu{v[0]}.json").read_bytes() for v in RELEASES}


def inspect(obj, release=STU4):
    return read(json.dumps(obj).encode(), release)


def codes(report):
    return [issue["code"] for issue in report["issues"]]


def form(**item):
    return {"resourceType": "Questionnaire", "status": "draft", "language": "nb",
            "item": [dict({"linkId": "x", "type": "boolean", "text": "Kontroll"}, **item)]}


class InventoryTests(unittest.TestCase):
    def test_published_inventory_against_independent_research(self):
        research = ROOT / "docs/research/evidence"
        with (research / "fhir-sdc-artifacts.csv").open() as file:
            rows = list(csv.DictReader(file))
        with (research / "fhir-sources.csv").open() as file:
            archives = {r["release"]: r["sha256"] for r in csv.DictReader(file)
                        if r["url"].endswith("/package.tgz") and "/uv/sdc/STU" in r["url"]}
        for v, counts in [(STU3, (42, 13)), (STU4, (53, 16))]:
            validation = HERE.parent / "validation" / "evidence" / f"stu{v[0]}.json"
            independent = json.loads(validation.read_bytes())
            self.assertEqual(archives[v], independent["sdcExtensions"]["sha256"])
            self.assertIn(sha256(FIXTURES[v]).hexdigest(),
                          [case.get("inputSha256") for case in independent["cases"] if case["matchedExpectation"]])
            self.assertEqual(archives[v], INDEX[v]["sha256"])
            self.assertEqual(inventory.PINS[v], archives[v])
            self.assertEqual(tuple(len(INDEX[v][k]) for k in ("extensions", "profiles")), counts)
            external = {r["canonical"]: r for r in rows if r["package_version"] == v}
            reviewed = {u: e["status"] for u, e in INDEX[v]["extensions"].items()}
            self.assertEqual(reviewed, {u: r["status"] for u, r in external.items()
                                        if r["base_definition"] == CORE + "Extension"})
            for url, status in INDEX[v]["profiles"].items():
                self.assertEqual(status, external[url]["status"])
        core = json.loads((ROOT / "scripts/hl7-validator.lock.json").read_bytes())["packages"]
        self.assertEqual(INDEX[R4]["sha256"], next(p["sha256"] for p in core if p["name"] == "hl7.fhir.r4.core"))
        self.assertEqual(25, len(INDEX[R4]["extensions"]))

    def test_reject_unpinned_bytes_before_archive_parsing(self):
        with self.assertRaisesRegex(ValueError, "unexpected archive digest"):
            inventory.package(HERE / "inventory.json", STU4)


class InspectionTests(unittest.TestCase):
    def test_reproducible_bounded_claims_and_precise_paths(self):
        for release, data in FIXTURES.items():
            report = read(data, release)
            self.assertEqual(report, read(data, release))
            self.assertEqual(report["sourceSha256"], sha256(data).hexdigest())
            self.assertNotEqual(report["sourceSha256"], read(data + b" ", release)["sourceSha256"])
            self.assertEqual(report["issues"], [])
            self.assertEqual(report["profiles"], [])
            self.assertTrue(report["reviewRequired"])
            self.assertFalse(report["clinicalApproval"])
            self.assertEqual(report["igConformance"], "not-assessed")
            self.assertEqual(report["execution"], "disabled")
            self.assertFalse(report["expressions"][0]["executable"])
            self.assertEqual(len(report["definitions"]), 1)
            self.assertEqual({report["language"]} | {t["language"] for t in report["translations"]},
                             {"nb", "nn", "en"})
            for record in report["extensions"]:
                target = json.loads(data)
                for token in record["pointer"].split("/")[1:]:
                    target = target[int(token)] if isinstance(target, list) else target[token]
                self.assertEqual(target["url"], record.get("url", record.get("part")))

    def test_cross_release_review(self):
        self.assertEqual(codes(read(FIXTURES[STU3], STU4)), ["RETIRED_EXTENSION"])
        self.assertEqual(codes(read(FIXTURES[STU4], STU3)), ["EXTENSION_OUTSIDE_RELEASE"])
        obj = form(extension=[{"url": SDC + "sdc-referencesContained", "valueReference": {"reference": "#q"}}])
        self.assertEqual(codes(inspect(obj, STU3)), [])
        self.assertIn("EXTENSION_OUTSIDE_RELEASE", codes(inspect(obj)))

    def test_observation_relationship_changes_and_coding_context(self):
        ext = {"url": Q + "-observationExtract", "valueCode": "member"}
        obj = form(code=[{"system": "https://example.org", "code": "x", "extension": [ext]}])
        self.assertEqual(codes(inspect(obj, STU3)), ["VALUE_TYPE_CONFLICT"])
        self.assertEqual(codes(inspect(obj)), [])
        obj["item"][0]["code"][0]["extension"][0] = {"url": Q + "-observationExtract", "valueBoolean": False}
        self.assertEqual(codes(inspect(obj, STU3)), [])

    def test_profile_canonical_versions_separate_from_business_version(self):
        obj = dict(form(), version="5.0.0", meta={"versionId": STU3, "profile": [Q + "|" + STU4]})
        self.assertEqual(codes(inspect(obj)), [])
        self.assertEqual(codes(inspect(obj, STU3)), ["PROFILE_VERSION_CONFLICT"])
        obj["meta"]["profile"] = [Q + "-extr-template", CORE + "Questionnaire|5.0.0", "urn:private"]
        self.assertEqual(codes(inspect(obj, STU3)), [
            "PROFILE_OUTSIDE_RELEASE", "SDC_PROFILE_UNVERSIONED", "PROFILE_VERSION_CONFLICT", "UNKNOWN_PROFILE"])

    def test_modifier_and_critical_rendering(self):
        ext = {"url": SDC + "sdc-rendering-criticalExtension", "valueCanonical": "urn:example:render"}
        self.assertEqual(codes(inspect(dict(form(), modifierExtension=[ext]))),
                         ["MODIFIER_REVIEW", "CRITICAL_RENDERING_UNSUPPORTED"])
        self.assertIn("MODIFIER_CONFLICT", codes(inspect(dict(form(), extension=[ext]))))
        self.assertIn("CONTEXT_CONFLICT", codes(inspect(form(extension=[ext]))))

    def test_shape_and_context(self):
        url = Q + "-calculatedExpression"
        obj = dict(form(), extension=[{"url": url, "valueString": "1"}])
        self.assertEqual(codes(inspect(obj)), ["CONTEXT_CONFLICT", "VALUE_TYPE_CONFLICT"])
        for value in (1, "true", {"answer": True}, None):
            bad = form(extension=[{"url": Q + "-observationExtract", "valueBoolean": value}])
            self.assertIn("INVALID_EXTENSION_VALUE", codes(inspect(bad)))
        for fields in ({}, {"valueCode": "x", "valueString": "x"},
                       {"extension": [{"url": "x", "valueString": "y"}], "valueBoolean": True}):
            self.assertIn("EXTENSION_SHAPE", codes(inspect(form(extension=[dict(fields, url=url)]))))

    def test_context_invariants_and_behaviour(self):
        calc = {"url": Q + "-calculatedExpression", "valueExpression": {
            "language": "text/fhirpath", "expression": "true"}}
        obj = form(extension=[calc], initial=[{"valueBoolean": False}])
        self.assertEqual(codes(inspect(obj)), ["BEHAVIOUR_CONFLICT"])
        obj = form(extension=[{"url": Q + "-minQuantity", "valueQuantity": {"value": 1}}])
        self.assertEqual(codes(inspect(obj)), ["ITEM_TYPE_CONFLICT"])
        obj = form(type="choice", answerValueSet="urn:example|1", extension=[dict(calc, url=Q + "-answerExpression")])
        self.assertEqual(codes(inspect(obj)), ["BEHAVIOUR_CONFLICT"])
        self.assertTrue(inspect(obj)["terminology"][0]["versionPresent"])

    def test_complex_extension_parts_and_cardinality(self):
        definition = {"url": "definition", "valueCanonical": CORE + "Device"}
        ext = {"url": Q + "-definitionExtract", "extension": [definition, definition]}
        self.assertEqual(codes(inspect(form(extension=[ext]))), ["EXTENSION_REPEATED"])
        ext["extension"] = [{"url": "fullUrl", "valueString": "urn:example"}]
        self.assertEqual(codes(inspect(form(extension=[ext]))), ["REQUIRED_PART_MISSING"])
        ext["extension"] = [{"url": "definition", "valueUri": CORE + "Device"}]
        self.assertEqual(codes(inspect(form(extension=[ext]))), ["VALUE_TYPE_CONFLICT"])
        self.assertEqual(codes(inspect(form(extension=[definition]))), ["UNKNOWN_EXTENSION"])

    def test_translation_metadata(self):
        ext = {"url": TRANSLATION, "extension": [
            {"url": "lang", "valueCode": "nn"}, {"url": "content", "valueString": "Kontroll"}]}
        obj = form(_text={"extension": [ext, ext]})
        self.assertEqual(codes(inspect(obj)), ["DUPLICATE_TRANSLATION_LANGUAGE"])
        del ext["extension"][1]
        self.assertIn("REQUIRED_PART_MISSING", codes(inspect(obj)))
        ext["extension"][0]["valueCode"] = "private"
        self.assertIn("TRANSLATION_LANGUAGE_UNREVIEWED", codes(inspect(obj)))

    def test_no_source_text_and_no_resolvers(self):
        token = "DO-NOT-ECHO"
        expr = {"language": token, "reference": "https://example.org/" + token}
        obj = dict(form(), title=token, language=token, meta={"profile": ["urn:" + token]})
        obj[token] = {"modifierExtension": [{"url": "urn:" + token, "valueExpression": expr}]}
        obj["item"][0].update(linkId=token, text=token, code=[{"code": token}])
        with patch("socket.socket", side_effect=AssertionError), patch("subprocess.Popen", side_effect=AssertionError):
            report = inspect(obj)
        self.assertNotIn(token, json.dumps(report))
        self.assertTrue(report["expressions"][0]["reference"])
        self.assertFalse(report["expressions"][0]["inline"])
        self.assertIsNone(report["extensions"][0]["pointer"])
        self.assertTrue({"UNKNOWN_EXTENSION", "UNLOCATED_EXTENSION", "EXPRESSION_LANGUAGE_UNREVIEWED",
                         "INCOMPLETE_CODING", "MODIFIER_REVIEW"}.issubset(codes(report)))

    def test_terminology_roles_and_earlier_expression_fixture(self):
        a, b = [read(FIXTURES[v], v) for v in RELEASES]
        self.assertEqual(a["terminology"][0]["role"], "Questionnaire.item.code")
        self.assertEqual(len(b["terminology"]), 3)
        self.assertIn("/answerOption/", b["terminology"][0]["pointer"])
        self.assertIn("/enableWhen/", b["terminology"][2]["pointer"])
        self.assertEqual(b["terminologyValidation"], "not-performed")
        data = (ROOT / "examples/reverse/inputs/intake-constraints.json").read_bytes()
        for v in RELEASES:
            self.assertEqual(len(read(data, v)["expressions"]), 2)
            self.assertEqual(codes(read(data, v)), [])

    def test_malformed_and_bounded_inputs(self):
        for bad in ("3", "4.0.1", "STU4", None):
            with self.assertRaisesRegex(ValueError, "unsupported-sdc-release"):
                read(FIXTURES[STU3], bad)
        for bad in (b'{"resourceType":"Questionnaire","k":1,"k":2}', b"[]", b"\xff", b" " * 262145,
                    b'{"resourceType":"QuestionnaireResponse"}', b'{"resourceType":"Questionnaire","k":NaN}'):
            with self.assertRaisesRegex(ValueError, "invalid-questionnaire"):
                read(bad, STU4)
        for ext in ([], None, [{}], [False], [{"url": []}]):
            with self.assertRaisesRegex(ValueError, "invalid-extension"):
                inspect(form(extension=ext))
        with self.assertRaisesRegex(ValueError, "sdc-extension-limit"):
            inspect(form(extension=[{"url": "x", "valueCode": "x"}] * 1025))
        nested = {"extension": [{"url": "x", "valueCode": "x"}]}
        for _ in range(50):
            nested = {"meta": nested}
        with self.assertRaisesRegex(ValueError, "sdc-depth-limit"):
            inspect(dict(form(), **nested))


if __name__ == "__main__":
    unittest.main()
