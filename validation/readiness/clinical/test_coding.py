"""Offline comparison of checked-in synthetic coding evidence. Never apply this list to patient data."""
import json
from pathlib import Path
import unittest

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
EXAMPLES = ROOT / "examples"
UCUM = "http://unitsofmeasure.org"
FIXTURE = "fixture-only-no-human-signoff"


def load(path):
    return json.loads(path.read_bytes())


def identities(value):
    """Treat missing versions literally. Keep identifier systems distinct from coded concepts."""
    if isinstance(value, list):
        for item in value:
            yield from identities(item)
    elif isinstance(value, dict):
        if "code_string" in value:
            yield value["terminology_id"]["value"], None, value["code_string"]
        if isinstance(value.get("system"), str):
            yield value["system"], value.get("version"), value.get("code", value.get("unit"))
        for child in value.values():
            yield from identities(child)


class CodingReview(unittest.TestCase):
    def test_inventory_and_dispositions(self):
        register = load(HERE / "decisions.json")
        self.assertIs(register["clinicalApproval"], False)
        self.assertEqual(register["scope"], "synthetic-evidence-only")
        expected = set()
        for row in register["decisions"]:
            system, version = row["system"], row["version"]
            if system.startswith(("https://example.org/", "urn:example:", "demo(")):
                use = "explicit-absence" if system == "urn:example:synthetic-absence" else "test-only"
            elif system == UCUM:
                use = "unit-only"
            elif system == "urn:oid:2.16.578.1.12.4.1.1.7618":
                use = "service-review"
            elif not row["codes"]:
                use = "identifier-only"
            elif system.endswith(("medication-statement-status", "condition-clinical", "condition-ver-status")):
                use = "status-only"
            else:
                use = "metadata-only"
            self.assertEqual(row["use"], use)
            for code in row["codes"] or [None]:
                identity = system, version, code
                self.assertNotIn(identity, expected)
                expected.add(identity)
        observed = set()
        for folder in (EXAMPLES, ROOT / "mappings", ROOT / "profiles"):
            for file in folder.rglob("*.json"):
                if {".cache", "node_modules", "bin", "obj", "test-results"}.intersection(file.relative_to(folder).parts):
                    continue
                for identity in identities(load(file)):
                    # Never echo unreviewed content to CI.
                    self.assertTrue(identity in expected, "Unreviewed coding or identifier namespace")
                    observed.add(identity)
        self.assertTrue(expected == observed, "Reconcile obsolete evidence with the decision register")

    def test_draft_policies_and_synthetic_approvals(self):
        policies = ROOT / "mappings"
        files = {str(path.relative_to(policies)) for path in policies.rglob("*.json")}
        draft = {"fhir/versioned-generic-storage.json", "openehr/definition-forms.json",
                 "openehr/opt-review.json", "openehr/r4-generic-storage.json",
                 "openehr/reuse-demo-questionnaire.json", "openehr/reuse-temperature-questionnaire.json"}
        reuse = {"openehr/reuse-demo.json", "openehr/reuse-temperature.json"}
        self.assertEqual(files, draft | reuse | {"generic/rules.json", "openehr/web-template-r4.json",
                                               "openehr/medication-review.json", "openehr/semantic-equipment-test.json"})
        for name in draft:
            model = load(policies / name)
            self.assertEqual(model["status"], "draft")
            self.assertIs(model.get("clinicalApproval", False), False)
        self.assertEqual(load(policies / "openehr/web-template-r4.json")["clinicalApproval"], "not-granted")
        for name in ("generic/rules.json", "openehr/medication-review.json"):
            rule = load(policies / name)
            self.assertIs(rule["executable"], False)
            self.assertEqual(rule.get("approval", rule.get("status")), "proposed")
        for name in reuse:
            self.assertEqual({r["approval"]["status"] for r in load(policies / name)["rules"]}, {"proposed"})
        review = load(EXAMPLES / "semantic/fixture-review.json")
        self.assertEqual((review["scope"], review["reviewer"]), ("review-only", FIXTURE))
        exported = load(policies / "openehr/semantic-equipment-test.json")
        self.assertEqual(len(exported["rules"]), 2)
        for rule in exported["rules"]:
            approval = rule["approval"]
            self.assertEqual((approval["scope"], approval["reviewer"]), ("review-only", FIXTURE))
        hn = load(ROOT / "profiles/helsenorge/policy.json")
        self.assertEqual((hn["status"], hn["clinicalEquivalence"]), ("draft", "not-assessed"))

    def test_direction_and_subject(self):
        mapping = load(EXAMPLES / "semantic/concept-map.json")
        self.assertEqual(mapping["status"], "draft")
        self.assertIs(mapping["experimental"], True)
        group, = mapping["group"]
        base = "https://example.org/bridge/CodeSystem/"
        self.assertEqual((group["source"], group["sourceVersion"], group["target"], group["targetVersion"]),
                         (base + "bridge-review", "v1", base + "equipment", "1.0.0"))
        self.assertEqual(group["element"], [
            {"code": "at0002", "target": [{"code": "inspected", "equivalence": "equivalent"}]},
            {"code": "at0003", "target": [{"code": "comment", "equivalence": "equivalent"}]}])
        history = EXAMPLES / "semantic/history"
        question, = load(history / "questionnaire.json")["item"][0]["item"][0]["code"]
        for template in load(history / "catalog.json")["templates"]:
            binding, = template["bindings"]
            self.assertEqual(binding["concept"] == question, "personal_history" in template["templateId"])

    def test_instance_and_observation_roles(self):
        for case in ("medicines", "measurements"):
            definition = load(EXAMPLES / "data" / case / "mapping.json")
            self.assertEqual((definition["status"], definition["approval"], definition["subjectRole"]),
                             ("test-only", "unapproved", "PARTY_SELF"))
            self.assertEqual((definition["missing"], definition["repetitions"]),
                             ("omit-optional", "ordered-within-parent"))
        for suffix in ("", "-stu3"):
            directory = EXAMPLES / "sdc/observations"
            rows = load(directory / f"request{suffix}.json")["mapping"]["items"]
            self.assertEqual([(row["linkId"], row["target"]) for row in rows],
                             [("height", "valueQuantity"), ("steps", "valueInteger"), ("remark", "exclude")])
            self.assertEqual((rows[0]["system"], rows[0]["unit"]), (UCUM, "cm"))
            resources = [e["resource"] for e in load(directory / f"resource{suffix}.json")["entry"]]
            self.assertEqual({r["code"]["coding"][0]["code"] for r in resources}, {"demo-height", "demo-steps"})
            for resource in resources:
                coding, = resource["code"]["coding"]
                row, = [r for r in rows if r.get("coding") == coding]
                self.assertIn(row["target"], resource)
                if row["target"] == "valueQuantity":
                    q = resource["valueQuantity"]
                    self.assertEqual((q["system"], q["code"], q["unit"]), (UCUM, "cm", "cm"))

    def test_verification_is_independent_of_activity(self):
        entries = load(EXAMPLES / "sdc/statements/resource.json")["entry"]
        medication, condition = [e["resource"] for e in entries]
        self.assertEqual((medication["resourceType"], medication["status"]), ("MedicationStatement", "active"))
        self.assertIn("medicationReference", medication)
        self.assertEqual(condition["resourceType"], "Condition")
        self.assertEqual(set(condition["code"]), {"text"})
        for key, system, code in (("clinicalStatus", "condition-clinical", "active"),
                                  ("verificationStatus", "condition-ver-status", "unconfirmed")):
            self.assertEqual(condition[key]["coding"], [
                {"system": "http://terminology.hl7.org/CodeSystem/" + system, "version": "4.0.1", "code": code}])


if __name__ == "__main__":
    unittest.main()
