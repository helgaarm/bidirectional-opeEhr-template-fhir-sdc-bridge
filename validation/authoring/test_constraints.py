"""Compare independent checks of synthetic 0.3.0 constraints with the prebuilt Java CLI offline."""
from datetime import date, datetime
from decimal import Decimal
from hashlib import sha256
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

from jsonschema import Draft202012Validator
from referencing import Registry

ROOT = Path(__file__).resolve().parents[2]
MODEL = ROOT / "examples/clinical-models"
SAMPLE = ROOT / "examples/clinical-samples"


def validator(name):
    schema = json.loads((ROOT / f"schemas/{name}.schema.json").read_bytes())
    Draft202012Validator.check_schema(schema)
    return Draft202012Validator(schema, registry=Registry())


def clinical_hash(model):
    def preorder(parent=None):
        for node in model["clinical"]:
            if node.get("parentId") == parent:
                yield node
                yield from preorder(node["id"])

    fields = ("schemaVersion", "id", "version", "status", "language", "title", "context")
    clinical = {key: model[key] for key in fields}
    clinical["clinical"] = list(preorder())
    raw = json.dumps(clinical, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
    return sha256(raw.encode("utf8")).hexdigest()


def quantity_error(units, quantity):
    """Check the fixture's two bounded domains without rounding or converting units."""
    identity = ("system", "version", "code")
    unit = next((u for u in units if all(u[k] == quantity[k] for k in identity)), None)
    if unit is None:
        return "QUANTITY_UNIT"
    number = Decimal(quantity["magnitude"])
    scale = -number.as_tuple().exponent  # 72.5 and 72.500 are equal, their scales differ.
    allowed = [unit["precision"]] if unit["precisionMode"] == "exact" else range(unit["precision"] + 1)
    if scale not in allowed:
        return "QUANTITY_PRECISION"
    low, high = (Decimal(unit[key]["value"]) for key in ("lower", "upper"))
    if (not low <= number <= high
            or number == low and not unit["lower"]["inclusive"]
            or number == high and not unit["upper"]["inclusive"]):
        return "QUANTITY_RANGE"
    return None


class ClinicalConstraints(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.models = validator("clinical-model")
        cls.samples = validator("clinical-sample")
        # As in verify.launcher, but avoid loading the XML and HL7 validation tools.
        jars = subprocess.check_output([sys.executable, "-IB", "scripts/core.py", "classpath"],
                                       cwd=ROOT, text=True, timeout=45).strip()
        cp = os.pathsep.join((str(ROOT / ".cache/core/classes"), jars))
        cls.cli = ["java", "-Xmx256m", "-cp", cp, "org.openehr.bridge.Main"]

    def setUp(self):
        self.load_pair("paired-measurements.json")
        self.folder = Path(self.enterContext(TemporaryDirectory()))

    def load_pair(self, name):
        self.model = json.loads((MODEL / name).read_bytes())
        self.sample = json.loads((SAMPLE / name).read_bytes())
        self.assertEqual(self.sample["clinicalSha256"], clinical_hash(self.model))

    def invoke(self, *args, status):
        result = subprocess.run([*self.cli, *args], cwd=ROOT, stdin=subprocess.DEVNULL,
                                capture_output=True, timeout=60)
        self.assertEqual(result.returncode, status)
        self.assertFalse(result.stderr)
        return json.loads(result.stdout)

    def check(self, code=None, path=None):
        # A structural rejection must never count as detection of a semantic counterexample.
        self.models.validate(self.model)
        self.samples.validate(self.sample)
        model, sample = self.folder / "model.json", self.folder / "sample.json"
        model.write_text(json.dumps(self.model), encoding="utf8")
        sample.write_text(json.dumps(self.sample), encoding="utf8")
        result = self.invoke("check-clinical", model, sample, status=2 if code else 0)
        self.assertIs(result["valid"], code is None)
        if code:
            self.assertIn((code, path), [(d["code"], d["path"]) for d in result["diagnostics"]])
        else:
            self.assertFalse(result.get("diagnostics"))

    def test_clinical_lock_and_withheld_drafts(self):
        source = MODEL / "paired-measurements.json"
        result = self.invoke("author", source, "extended", "2026-12-18", status=3)
        self.assertEqual(set(result), {"schemaVersion", "report"})
        self.assertEqual(result["report"]["status"], "blocked")
        lock = self.sample["clinicalSha256"]
        self.assertEqual(result["report"]["clinicalSha256"], lock)
        self.model["presentation"][1]["label"] = "Kva var vekta?"
        self.assertEqual(clinical_hash(self.model), lock)
        self.check()

        units = self.model["clinical"][1]["units"]
        units[1]["lower"]["inclusive"] = True
        self.assertNotEqual(clinical_hash(self.model), lock)
        self.check("CLINICAL_REVISION_MISMATCH", "")
        self.sample["clinicalSha256"] = clinical_hash(self.model)
        quantity = self.sample["occurrences"][1]["quantity"]
        quantity["magnitude"] = "0.000"
        self.assertIsNone(quantity_error(units, quantity))
        self.check()

    def test_versioned_quantity_limits_and_written_scale(self):
        units = self.model["clinical"][1]["units"]
        rows = self.sample["occurrences"]
        for index, edit in ((1, {"magnitude": "0.001"}), (3, {"magnitude": "999999"}),
                            (1, {"magnitude": "0.000"}), (1, {"magnitude": "1000.000"}),
                            (1, {"magnitude": "72.5"}), (3, {"magnitude": "72540.0"}),
                            (1, {"version": "other"})):
            original = rows[index]["quantity"]
            with self.subTest(index=index, edit=edit):
                rows[index]["quantity"] = original | edit
                code = quantity_error(units, rows[index]["quantity"])
                path = f"/occurrences/{index}/quantity"
                self.check(code, path if code == "QUANTITY_UNIT" else path + "/magnitude")
            rows[index]["quantity"] = original

    def test_interval_compares_instants_across_offsets(self):
        self.load_pair("episode-review.json")
        rows = self.sample["occurrences"]
        self.assertIs(rows[1]["booleanValue"], False)
        self.assertEqual(rows[2]["countValue"], 0)
        self.assertIs(rows[3]["empty"], True)
        self.check()
        self.model["clinical"][0]["scope"]["effective"].update(precision="millisecond", zone="offset")
        self.sample["clinicalSha256"] = clinical_hash(self.model)
        start = "2024-02-29T02:30:00.000+02:00"
        for end in ("2024-02-29T01:30:00.001+01:00", "2024-02-29T01:30:00.000+01:00",
                    "2024-02-29T02:30:00.999+03:00"):
            with self.subTest(end=end):
                rows[0]["context"]["effective"] = {"start": start, "end": end}
                positive = datetime.fromisoformat(end) > datetime.fromisoformat(start)
                self.check(None if positive else "NON_POSITIVE_INTERVAL", "/occurrences/0/context/effective")

    def test_coded_absence_is_a_present_occurrence(self):
        rows = self.sample["occurrences"]
        reason = rows[-1]["absentReason"]
        field = self.model["clinical"][1]
        self.assertEqual(field["occurs"]["min"], 1)
        self.assertIs(field["absence"]["allowEmpty"], False)
        reasons = field["absence"]["reasons"]
        self.assertIn(reason, reasons)
        self.check()
        rows[-1]["absentReason"] = reason | {"version": "other"}
        self.assertNotIn(rows[-1]["absentReason"], reasons)
        self.check("UNKNOWN_ABSENCE_REASON", "/occurrences/5/absentReason")
        del rows[-1]["absentReason"]
        rows[-1]["empty"] = True
        self.check("EMPTY_FIELD_FORBIDDEN", "/occurrences/5")
        rows.pop()
        self.check("OCCURRENCE_COUNT", "/occurrences/4")

    def test_sibling_events_need_separate_context(self):
        first, second = [self.sample["occurrences"][i]["context"] for i in (0, 2)]
        a, b = (datetime.fromisoformat(c["effective"]["at"]) for c in (first, second))
        self.assertEqual(a.time(), b.time())
        self.assertNotEqual(a, b)
        del second["provenance"]
        self.check("MISSING_CONTEXT", "/occurrences/2/context/provenance")

    def test_family_scopes_and_optional_collection(self):
        self.load_pair("family-history.json")
        history, personal, relative, statement, missing = self.sample["occurrences"]
        info = self.invoke("inspect-clinical", MODEL / "family-history.json", status=0)
        self.assertEqual(info["clinicalSha256"], clinical_hash(self.model))
        self.assertEqual(info["minimumStructuralRows"], "3")
        self.assertEqual(self.model["clinical"][1]["label"], self.model["clinical"][3]["label"])
        self.assertFalse(missing["collectionPresent"])
        self.assertEqual(statement["parentId"], relative["id"])
        self.check()
        period = history["context"]["effective"]
        left, right = (date.fromisoformat(period[k]) for k in ("start", "end"))
        self.assertTrue(self.model["clinical"][0]["scope"]["effective"]["startInclusive"])
        self.assertFalse(self.model["clinical"][0]["scope"]["effective"]["endInclusive"])
        for day in (right, left):
            relative["context"]["effective"]["at"] = day.isoformat()
            self.check(None if left <= day < right else "OUTSIDE_PARENT_TIME", "/occurrences/2/context/effective")
        relative["context"]["subjectId"] = history["context"]["subjectId"]
        self.check("SUBJECT_MISMATCH", "/occurrences/2/context/subjectId")
        relative["context"]["subjectId"] = "different-relative"
        missing["collectionPresent"] = True
        self.check("OCCURRENCE_COUNT", "/occurrences/4")

    def evidence(self):
        cases = {}
        for name in ("episode-review", "paired-measurements", "family-history"):
            source = MODEL / (name + ".json")
            sample = SAMPLE / source.name
            self.load_pair(source.name)
            inspected = self.invoke("inspect-clinical", source, status=0)
            self.assertEqual(inspected["clinicalSha256"], self.sample["clinicalSha256"])
            self.assertEqual(inspected["sampleRowLimit"], self.samples.schema["properties"]["occurrences"]["maxItems"])
            self.assertEqual(inspected["sourceSha256"], sha256(source.read_bytes()).hexdigest())
            self.assertFalse(inspected["exceedsSampleRowLimit"])
            self.check()
            layout = "authored" if self.model["presentation"] else "clinical-order"
            projected = self.invoke("author", source, "extended", "2026-12-18", layout, status=3)
            self.assertEqual(set(projected), {"schemaVersion", "report"})
            report = projected["report"]
            self.assertFalse(report["clinicalApproval"])
            self.assertEqual(report["status"], "blocked")
            self.assertEqual(report["clinicalSha256"], inspected["clinicalSha256"])
            self.assertEqual(report["coverage"]["exportedBindings"], 0)
            cases[name] = {
                "sourceSha256": inspected["sourceSha256"], "clinicalSha256": inspected["clinicalSha256"],
                "sampleSha256": sha256(sample.read_bytes()).hexdigest(), "validSample": True,
                "minimumStructuralRows": inspected["minimumStructuralRows"],
                "sampleRows": len(self.sample["occurrences"]), "layout": layout,
                "pairedDrafts": report["status"], "blockingIssues": [
                    [i["path"], i["code"]] for i in report["issues"] if i["blocking"]
                ],
            }
        return {"schemaVersion": "0.3.0", "scope": "synthetic-engineering", "clinicalApproval": False,
                "semanticEquivalence": "not-assessed", "cases": cases}

    def test_pinned_evidence(self):
        record = Path(__file__).with_name("constraints.json")
        self.assertEqual(self.evidence(), json.loads(record.read_bytes()))


if __name__ == "__main__":
    if sys.argv[1:] == ["--report"]:
        ClinicalConstraints.setUpClass()
        test = ClinicalConstraints("test_pinned_evidence")
        try:
            test.setUp()
            print(json.dumps(test.evidence(), indent=2))
        finally:
            test.doCleanups()
    else:
        unittest.main()
