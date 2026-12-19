"""Offline engineering counterexamples on the generic synthetic fixtures. No approval workflow."""
from decimal import Decimal
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

ROOT = Path(__file__).resolve().parents[3]
EXAMPLES = ROOT / "examples"
MED = EXAMPLES / "data/medicines"
MEAS = EXAMPLES / "data/measurements"
HISTORY = EXAMPLES / "semantic/history"
SDC = EXAMPLES / "sdc"
DATE = "2026-12-18"


def read(path):
    return json.loads(path.read_bytes(), parse_float=Decimal)


def encode(value):
    """Compare types and decimal scale as well as values, ignoring object order only."""
    if isinstance(value, Decimal):
        return format(value, "f")
    if isinstance(value, list):
        return "[" + ",".join(map(encode, value)) + "]"
    if isinstance(value, dict):
        return "{" + ",".join(json.dumps(k) + ":" + encode(value[k]) for k in sorted(value)) + "}"
    return json.dumps(value, allow_nan=False)


class GenericReview(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        classes = ROOT / ".cache/core/classes"
        if not (classes / "org/openehr/bridge/Main.class").is_file():
            raise RuntimeError("Build the core first with python3 scripts/core.py build")
        deps = subprocess.check_output([sys.executable, "-IB", ROOT / "scripts/core.py", "classpath"],
                                       cwd=ROOT, text=True, timeout=30).strip()
        cls.java = ["java", "-Xmx256m", "-XX:TieredStopAtLevel=1", "-cp", str(classes) + os.pathsep + deps,
                    "org.openehr.bridge.Main"]

    def invoke(self, *args, refusal=None):
        # Only the repository fixtures and in-memory variants below. Keep all records out of logs.
        with TemporaryDirectory() as private:
            paths = []
            for i, arg in enumerate(args):
                if isinstance(arg, dict):
                    path = Path(private) / f"{i}.json"
                    path.write_text(encode(arg), encoding="ascii")
                    arg = path
                paths.append(arg)
            proc = subprocess.run([*self.java, *paths], cwd=ROOT, stdin=subprocess.DEVNULL,
                                  timeout=60, capture_output=True)
        self.assertEqual(proc.returncode, 3 if refusal else 0)
        self.assertFalse(bool(proc.stderr))
        result = json.loads(proc.stdout, parse_float=Decimal)
        if refusal:
            self.assertTrue(result == {"status": "blocked", "code": refusal}, "Expected only " + refusal)
            return
        report = result.get("report", result)
        self.assertIs(report["clinicalApproval"], False)
        if args[0] == "semantic-discover":
            self.assertEqual(report["scope"], "review-only")
            self.assertEqual(report["coverage"]["clinicalEquivalence"], "not-assessed")
            self.assertIn("CLINICAL_CONTEXT_REVIEW", report["reviewRequired"])
        else:
            self.assertEqual(report["status"], "review")
            self.assertEqual(report["mode"], "synthetic-only")
            if args[0] == "sdc":
                self.assertIs(report["persisted"], False)
                self.assertEqual(report["clinicalEquivalence"], "not-assessed")
            else:
                self.assertEqual(report["coverage"]["semantic"], "not-assessed")
        return result

    def data(self, case, direction, record, context=None, refusal=None):
        form, draft = ((EXAMPLES / "reverse/inputs/medication-intake.json", EXAMPLES / "reverse/generated-intake.json")
                       if case == MED else (case / "questionnaire.json", case / "model.json"))
        return self.invoke("clinical-data", direction, case / "mapping.json", form, draft,
                           context if context is not None else case / "context.json", DATE, record, refusal=refusal)

    def sdc(self, operation, request, refusal=None):
        return self.invoke("sdc", operation, request, DATE, refusal=refusal)

    def test_g1_medicines(self):
        response = read(MED / "response.json")
        forward = self.data(MED, "response", MED / "response.json")
        composition = forward["resource"]
        self.assertTrue(encode(composition) == encode(read(MED / "composition.json")))
        review, follow = composition["content"][0]["data"]["items"]
        self.assertTrue(follow["value"]["value"] is False)
        self.assertEqual([len(group["items"]) for group in review["items"][1:]], [2, 1])
        returned = self.data(MED, "composition", composition)
        self.assertTrue(encode(response) == encode(returned["resource"]))
        response["item"].pop()  # omit optional follow-up rather than answering false
        absent = self.data(MED, "response", response)
        self.assertEqual(len(absent["resource"]["content"][0]["data"]["items"]), 1)
        self.assertEqual(absent["report"]["coverage"]["missingOptional"], 2)
        response["item"][0]["item"][0]["answer"][0]["valueBoolean"] = None
        self.data(MED, "response", response, refusal="INVALID_INSTANCE_JSON_OR_NUMBER")

    def test_g2_readings(self):
        response = read(MEAS / "response.json")
        forward = self.data(MEAS, "response", MEAS / "response.json")
        composition = forward["resource"]
        self.assertTrue(encode(composition) == encode(read(MEAS / "composition.json")))
        first, second = composition["content"][0]["data"]["items"]
        self.assertEqual([len(first["items"]), len(second["items"])], [4, 2])
        self.assertTrue(first["items"][1]["value"] == {"_type": "DV_COUNT", "magnitude": 0})
        for group, value, scale in [(first, "171.20", 2), (second, "172.5", 1)]:
            quantity = group["items"][0]["value"]
            self.assertTrue(str(quantity["magnitude"]) == value and quantity["precision"] == scale
                            and quantity["units"] == "cm")
        self.assertEqual([r["occurrence"] for r in forward["trace"] if r["linkId"] == "remark"], [0, 1, 0])
        self.assertTrue(encode(self.data(MEAS, "composition", composition)["resource"]) == encode(response))
        response["item"][0]["item"][0]["answer"][0]["valueQuantity"]["code"] = "m"
        self.data(MEAS, "response", response, refusal="QR_QUANTITY")
        first["items"][0]["value"]["precision"] = 1
        self.data(MEAS, "composition", composition, refusal="COMPOSITION_PRECISION")
        first["items"][0]["value"]["precision"] = 2
        first["items"][1]["null_flavour"] = {"_type": "DV_CODED_TEXT", "value": "unknown"}
        self.data(MEAS, "composition", composition, refusal="COMPOSITION_MISMATCH")

    def test_g3_external_context(self):
        context = read(MEAS / "context.json")
        context["authored"] = "2026-12-18T11:30:00+01:00"
        returned = self.data(MEAS, "composition", MEAS / "composition.json", context)
        self.assertTrue(returned["resource"]["authored"] == context["authored"])
        self.assertIn("SUBJECT_AND_AUTHORED_FROM_CONTEXT", returned["report"]["warnings"])
        self.data(MEAS, "response", MEAS / "response.json", context, "QR_CONTEXT")
        context = read(MEAS / "context.json")
        context["startTime"] = "2026-12-19T10:00:00+01:00"
        self.data(MEAS, "response", MEAS / "response.json", context, "EXECUTION_CONTEXT_REFUSED")
        self.data(MEAS, "composition", MEAS / "composition.json", context, "EXECUTION_CONTEXT_REFUSED")
        del context["subject"]
        self.data(MEAS, "response", MEAS / "response.json", context, "EXECUTION_CONTEXT_REFUSED")
        # Also isolate the missing subject with otherwise valid event chronology.
        context = read(MEAS / "context.json")
        del context["subject"]
        self.data(MEAS, "response", MEAS / "response.json", context, "EXECUTION_CONTEXT_REFUSED")

    def test_g4_carry_forward(self):
        folder = SDC / "population/measurements"
        request = read(folder / "request.json")
        prefill = self.sdc("populate", folder / "request.json")
        self.assertEqual(prefill["sources"][0]["ageSeconds"], 87300)
        submission = read(folder / "submit.json")
        self.assertTrue(prefill["populationId"] == submission["populationId"])
        source = request["source"]["records"][0]["composition"]
        draft = self.sdc("compose", folder / "submit.json")
        self.assertTrue(encode(draft["resource"]["content"]) == encode(source["content"]))
        self.assertTrue(source["context"]["start_time"]["value"] == "2026-12-17T10:00:00+01:00")
        self.assertTrue(draft["resource"]["context"]["start_time"]["value"] == "2026-12-18T10:00:00+01:00")
        self.assertEqual([edit["action"] for edit in draft["edits"]], ["retained"] * 5)
        self.assertIn("CONFIRM_PREFILLED_ANSWERS", draft["warnings"])
        submission["response"]["item"][0]["item"][0]["answer"][0]["valueQuantity"]["value"] = Decimal("171.2")
        self.sdc("compose", submission, "PROTECTED_ANSWER_CHANGED")
        request["policy"]["maxAgeHours"] = 24
        stale = self.sdc("populate", request)
        self.assertTrue("item" not in stale["resource"] and not stale["trace"])
        self.assertIn("NO_ELIGIBLE_SOURCE", stale["warnings"])

    def test_g5_cross_field_consistency(self):
        submission = read(SDC / "population/medicines/submit.json")
        submission["response"]["item"][0]["item"][0]["answer"][0]["valueBoolean"] = False
        draft = self.sdc("compose", submission)
        rows = draft["resource"]["content"][0]["data"]["items"][0]["items"]
        self.assertTrue(rows[0]["value"]["value"] is False)
        original = submission["population"]["source"]["records"][0]["composition"]
        self.assertTrue(rows[1:] == original["content"][0]["data"]["items"][0]["items"][1:])
        names = [edit for edit in draft["edits"] if edit["linkId"] == "medication-name"]
        self.assertEqual([(e["edit"], e["action"]) for e in names], [("read-only", "retained")] * 2)
        self.assertEqual(len(rows), 3)

    def test_g6_observations(self):
        folder = SDC / "observations"
        for suffix in ("-stu3", ""):
            preview = self.sdc("observations", folder / f"request{suffix}.json")
            self.assertIn("PREVIEW_ONLY_DO_NOT_SUBMIT", preview["warnings"])
            self.assertTrue(encode(preview["resource"]) == encode(read(folder / f"resource{suffix}.json")))
            traces = preview["trace"]
            self.assertEqual([t["disposition"] for t in traces].count("excluded-by-mapping"), 3)
            self.assertEqual([t["disposition"] for t in traces].count("omitted-optional"), 1)
            self.assertEqual([t["effectivePointer"] for t in traces if t["disposition"] == "preview-create"],
                             [f"/context/readings/{i}/effectiveDateTime" for i in (0, 0, 1)])
        request = read(folder / "request.json")
        timings = request["context"]["readings"]
        timings.reverse()
        self.sdc("observations", request, "OBS_READING_ID")
        timings.reverse()
        timings[1]["effectiveDateTime"] = "2026-12-18T09:30:01Z"  # one second after issuance
        self.sdc("observations", request, "OBS_EFFECTIVE_AFTER_ISSUE")

    def test_g7_statements(self):
        folder = SDC / "statements"
        request = read(folder / "request.json")
        preview = self.sdc("statements", folder / "request.json")
        self.assertIn("PREVIEW_ONLY_DO_NOT_SUBMIT", preview["warnings"])
        self.assertTrue(encode(preview["resource"]) == encode(read(folder / "resource.json")))
        medicine, problem = [entry["resource"] for entry in preview["resource"]["entry"]]
        self.assertTrue(medicine["informationSource"] == problem["asserter"] == request["response"]["source"])
        self.assertTrue(medicine["effectiveDateTime"] != problem["onsetDateTime"])
        self.assertTrue(problem["verificationStatus"]["coding"][0]["code"] == "unconfirmed")
        request["response"]["item"][1]["item"][1]["answer"][0]["valueCoding"]["code"] = "confirmed"
        self.sdc("statements", request, "STATEMENT_CODING")

    def test_g8_history(self):
        form = read(HISTORY / "questionnaire.json")
        question = form["item"][0]["item"][0]
        personal = question["code"][0]
        for expected in ("personal", None, "family"):
            if expected is None:
                del question["code"]
            elif expected == "family":
                # The parent still says personal history. Change only the asserted concept.
                question["code"] = [dict(personal, code="family-asthma")]
            source = HISTORY / "questionnaire.json" if expected == "personal" else form
            result = self.invoke("semantic-discover", source, HISTORY / "catalog.json", "-",
                                 HISTORY / "personal.json", HISTORY / "family.json")
            self.assertEqual([c["lexicalScore"] for c in result["candidates"]], [100, 100])
            eligible = [c["target"]["archetypeId"] for c in result["candidates"] if c["eligible"]]
            self.assertEqual(eligible, [] if expected is None else [f"openEHR-EHR-EVALUATION.synthetic_{expected}_history.v1"])
            self.assertIn("SUBJECT_AND_EVENT_CONTEXT_UNRESOLVED", [loss["code"] for loss in result["losses"]])


if __name__ == "__main__":
    unittest.main()
