"""Clinical counterexamples on fixed synthetic inputs. Some hazards pass validation by design."""
from copy import deepcopy
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from test_constraints import clinical_hash, MODEL, SAMPLE
from verify import DATE, ROOT, compact, digest, launcher
from verify_scoped import canonical, checked


class ModelSafety(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.invoke = staticmethod(launcher())

    def setUp(self):
        self.folder = Path(self.enterContext(TemporaryDirectory()))

    def write(self, name, data):
        path = self.folder / name
        path.write_bytes(data if isinstance(data, bytes) else compact(data))
        return path

    def check(self, model, sample, error=None):
        result = json.loads(self.invoke("check-clinical", self.write("model", model), self.write("sample", sample),
                                        status=2 if error else 0))
        self.assertIs(result["valid"], error is None)
        self.assertIs(result["clinicalApproval"], False)
        self.assertEqual(result["stage"], "sample")
        self.assertEqual([item["code"] for item in result["diagnostics"]], [error] if error else [])

    def project(self, model, fmt="sdc", refusal=None):
        return checked(self.invoke("scoped", "project", fmt, "extended", DATE, self.write("model", model),
                                   status=3 if refusal else 0), refusal)

    def test_self_report_example_and_original_counterexample(self):
        model = json.loads((MODEL / "episode-review.json").read_bytes())
        raw = (SAMPLE / "episode-review.json").read_bytes()
        self.assertEqual(model["title"], "Egenrapporterte episoder")
        context = json.loads(raw)["occurrences"][0]["context"]
        self.assertEqual(context["subjectId"], context["respondent"])
        # Reproduce the previous synthetic input exactly. A valid role key alone cannot
        # justify labelling a proxy account as self-reported.
        prior = raw.replace(b'"respondent": "synthetic-one"', b'"respondent": "synthetic-two"')
        self.assertEqual(digest(prior), "8ef19b3e0d29fb2f6f6523b3f8d4f3d97a6f731a669e957fdaced7102722bc4d")
        self.check(model, json.loads(prior))

    def test_prompt_polarity_is_outside_the_clinical_digest(self):
        model = json.loads((MODEL / "episode-review.json").read_bytes())
        sample = json.loads((SAMPLE / "episode-review.json").read_bytes())
        edited = deepcopy(model)
        self.assertEqual(model["presentation"][1]["label"], "Var du i hvile?")
        edited["presentation"][1]["label"] = "Var du ikke i hvile?"
        self.assertIs(sample["occurrences"][1]["booleanValue"], False)
        self.check(model, sample)
        self.check(edited, sample)
        for fmt in ("sdc", "opt"):
            original, changed = [self.project(obj, fmt) for obj in (model, edited)]
            self.assertEqual(original["report"]["clinicalSha256"], changed["report"]["clinicalSha256"])
            self.assertNotEqual(original["report"]["definitionSha256"], changed["report"]["definitionSha256"])
            self.assertNotEqual(original["report"]["manifestSha256"], changed["report"]["manifestSha256"])
            if fmt == "opt":
                self.assertTrue(original["native"] == changed["native"])
            else:
                before, after = original["native"], changed["native"]
                self.assertEqual((before["url"], before["version"]), (after["url"], after["version"]))
                self.assertNotEqual(original["report"]["nativeSha256"], changed["report"]["nativeSha256"])
                details = after["item"][0]["item"][1]
                self.assertEqual(details["linkId"], "activity-detail")
                self.assertEqual(details["enableWhen"], before["item"][0]["item"][1]["enableWhen"])
                self.assertIs(details["enableWhen"][0]["answerBoolean"], False)

    def test_neutral_sample_does_not_establish_runtime_visibility(self):
        model = json.loads((MODEL / "episode-review.json").read_bytes())
        sample = json.loads((SAMPLE / "episode-review.json").read_bytes())
        _, resting, _, activity = sample["occurrences"]
        self.assertIs(model["rules"][0]["expected"], False)
        resting["booleanValue"] = True
        del activity["empty"]
        activity["textValue"] = "Synthetic activity"
        self.check(model, sample)
        # The engine still applies clinical value checks, including visibly empty content.
        activity["textValue"] = "\u2800"
        self.check(model, sample, "INVALID_AUTHORING_TEXT")

    def test_scoped_questionnaire_blocks_conflicting_unit_display(self):
        model = json.loads((MODEL / "paired-measurements.json").read_bytes())
        sample = json.loads((SAMPLE / "paired-measurements.json").read_bytes())
        edited = deepcopy(model)
        edited["clinical"][1]["units"][1]["symbol"] = "g"
        self.check(edited, sample, "CLINICAL_REVISION_MISMATCH")
        # Simulate a newly accepted revision. Never refresh a real sample binding this way.
        sample["clinicalSha256"] = clinical_hash(edited)
        self.check(edited, sample)
        self.assertEqual(sample["occurrences"][1]["quantity"]["code"], "kg")
        self.project(edited, refusal="FHIR_UNIT")
        result = self.project(model)
        options = result["native"]["item"][0]["item"][0]["extension"]
        self.assertEqual([(o["valueCoding"]["code"], o["valueCoding"]["display"]) for o in options],
                         [("g", "g"), ("kg", "kg")])
        self.assertEqual(result["report"]["coverage"]["verifiedClinicalBindings"], 0)

    def test_record_binding_and_respondent_are_distinct_checks(self):
        # The unchanged family fixture always names the patient as respondent for every relative.
        source = MODEL / "family-history.json"
        sample = json.loads((SAMPLE / source.name).read_bytes())
        execution = ROOT / "examples/absence-execution/family-history.json"
        manifest = ROOT / "examples/absence-manifests/opt.json"
        projection = checked(self.invoke("absence", "project", "opt", "extended", DATE, source))
        self.assertTrue(compact(projection["manifest"]) == manifest.read_bytes())
        pair = self.write("template.opt", projection["native"].encode()), manifest, digest(manifest.read_bytes())

        def encode(header, refusal=None):
            return checked(self.invoke("absence", "record-encode", DATE, *pair, self.write("sample", sample),
                                       header, digest(header.read_bytes()), status=3 if refusal else 0), refusal)

        encode(execution)
        relative = sample["occurrences"][2]["context"]
        self.assertEqual(relative["respondent"], "index")
        relative["respondent"] = "other-reporter"
        encode(execution, "EXECUTION_BINDING")
        # Replacing the trusted sample pin must not authorize another reporter.
        header = json.loads(execution.read_bytes())
        header["sampleSha256"] = digest(canonical(sample))
        revised = self.write("execution", header)
        encode(revised, "RECORD_RESPONDENT")


if __name__ == "__main__":
    unittest.main()
