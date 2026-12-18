"""Check the fixed inputs, profile selection and evidence without Java or downloads."""
import json
from pathlib import Path
import runpy
from tempfile import TemporaryDirectory
import unittest

HERE = Path(__file__).resolve().parent
CHECK = runpy.run_path(str(HERE / "check.py"))
AUTHORING = runpy.run_path(str(HERE / "check_authoring.py"))
DATA = CHECK["DATA"]
Q, QR = CHECK["Q"], CHECK["QR"]
digest = CHECK["digest"]


class Validation(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.evidence = json.loads((HERE / "evidence.json").read_bytes())
        cls.base, cls.defs, cls.questions, cls.responses = cls.evidence["runs"]

    def test_exact_fixtures_controls_and_totals(self):
        with TemporaryDirectory() as temp:
            folder = Path(temp)
            forms, base, questions, responses = CHECK["stage"](folder)
            self.assertEqual(forms, ["-ig", "nb-questionnaire.json", "-ig", "nn-questionnaire.json",
                                     "-ig", "en-questionnaire.json"])
            for recorded, inputs, profile in [(self.base, base, None),
                                              (self.questions, questions, CHECK["PROFILES"][Q]),
                                              (self.responses, responses, CHECK["PROFILES"][QR])]:
                self.assertEqual(recorded["explicitProfile"], profile)
                records = {item["case"] + ".json": item for item in recorded["cases"]}
                self.assertEqual(list(inputs), list(records))
                for name, staged in inputs.items():
                    self.assertEqual(staged["validatedBytesSha256"], digest((folder / name).read_bytes()))
                    self.assertTrue(records[name]["matchedExpectation"])
                    for key, value in staged.items():
                        self.assertEqual(value, records[name][key])
                for kind, counts in recorded["totals"].items():
                    self.assertEqual(CHECK["RUNNER"]["totals"](records, kind), counts)
            for lang in CHECK["LANGUAGES"]:
                for key in ("questionnaire", "response"):
                    self.assertEqual((folder / f"{lang}-{key}.json").read_bytes(),
                                     (DATA / lang / (key + ".json")).read_bytes())
            for field in ("name", "title"):
                file = f"missing-{field}.json"
                self.assertEqual(base[file]["kind"], "limit-probe")
                self.assertEqual(questions[file]["kind"], "negative")
                self.assertNotIn(field, json.loads((folder / file).read_bytes()))
            urls = [json.loads((folder / name).read_bytes())["url"] for name in questions]
            self.assertEqual(len(urls), len(set(urls)))

    def test_local_gate_rejects_ambiguous_or_profiled_pairs(self):
        q, qr = ((DATA / "nb" / file).read_bytes() for file in ("questionnaire.json", "response.json"))
        form, response = json.loads(q), json.loads(qr)
        ref = form["url"] + "|" + form["version"]
        self.assertEqual(CHECK["pair"](q, qr, "nb"), form["url"])
        for changes in ({"questionnaire": form["url"]}, {"questionnaire": ref + "1"},
                        {"language": "nn"}, {"meta": {"profile": [CHECK["PROFILES"][QR]]}}):
            with self.assertRaises(SystemExit):
                CHECK["pair"](q, json.dumps(response | changes).encode(), "nb")
        for changes in ({"url": ref}, {"meta": {"profile": [CHECK["PROFILES"][Q]]}}):
            with self.assertRaises(SystemExit):
                CHECK["pair"](json.dumps(form | changes).encode(), qr, "nb")
        with self.assertRaises(SystemExit):
            CHECK["pair"](q, qr.replace(b'{', b'{"language":"nn",', 1), "nb")

    def test_unmodified_definitions_and_defects_are_separate(self):
        packages = runpy.run_path(str(HERE.parent / "packages.py"))
        lock, sha = packages["load_lock"]()
        self.assertEqual(self.evidence["sdfLockSha256"], sha)
        pin = lock["packages"][0]
        self.assertEqual(self.evidence["sdf"], {k: pin[k] for k in ("name", "version", "sha256")})
        expected = {"defs/" + Path(art["member"]).stem: art["sha256"] for art in pin["artifacts"]
                    if art["url"].startswith(CHECK["SDF"])}
        cases = self.defs["cases"]
        self.assertEqual(len(cases), 11)
        self.assertEqual({case["case"]: case["validatedBytesSha256"] for case in cases}, expected)
        self.assertIsNone(self.defs["explicitProfile"])
        self.assertEqual(self.defs["totals"]["definition"]["error"], 15)
        for case in cases:
            self.assertTrue(case["matchedExpectation"])
            expected_count = {"defs/sdf-questionnaire-profile": 6,
                              "defs/sdf-questionnaireresponse-profile": 0}.get(case["case"], 1)
            self.assertEqual(case["messages"].get("error/" + CHECK["MIN"], 0), expected_count)
            for error in case.get("expectedErrors", []):
                self.assertRegex(error["expression"], r"^StructureDefinition\.differential\.element\[\d+\]\.slicing$")


class Authoring(unittest.TestCase):
    def test_isolated_forms_same_response_and_exact_mutation(self):
        evidence = json.loads((HERE / "authoring-evidence.json").read_bytes())
        self.assertEqual([run["check"] for run in evidence["runs"]], ["original", "reexported"])
        for run in evidence["runs"]:
            with TemporaryDirectory() as tmp:
                folder = Path(tmp)
                staged = AUTHORING["stage"](folder, run["check"])
                self.assertEqual(list(staged), ["form.json", "fresh.json", "wrong-type.json"])
                self.assertEqual([case["case"] + ".json" for case in run["cases"]], list(staged))
                for case in run["cases"]:
                    file = case["case"] + ".json"
                    self.assertTrue(case["matchedExpectation"])
                    self.assertEqual(case["validatedBytesSha256"], digest((folder / file).read_bytes()))
                    for key, value in staged[file].items():
                        self.assertEqual(case[key], value)
                raw = (folder / "fresh.json").read_bytes()
                self.assertEqual(raw, (DATA / "authoring/fresh-response.json").read_bytes())
                changed = json.loads(raw)
                self.assertNotIn("language", changed)
                self.assertNotIn("|", changed["questionnaire"])
                changed["item"][0]["item"][0]["item"][0]["answer"] = [{"valueString": "test"}]
                self.assertEqual(changed, json.loads((folder / "wrong-type.json").read_bytes()))

    def test_security_warnings_must_match_case_id_count_and_location(self):
        with TemporaryDirectory() as tmp:
            records = AUTHORING["stage"](Path(tmp), "reexported")
        expected = records["form.json"]["expectedWarnings"]
        self.assertNotIn("UNKNOWN_CODESYSTEM", CHECK["RUNNER"]["WARNINGS"])
        extension = CHECK["HL7"]["BASE"] + "operationoutcome-message-id"
        issues = [{"severity": "warning", "expression": [path],
                   "extension": [{"url": extension, "valueCode": code}]} for code, path in expected.items()]
        verify = AUTHORING["check_warnings"]
        verify({"issue": issues[::-1]}, expected)
        for bad in [issues[:-1], issues + issues[-1:],
                    issues[:-1] + [dict(issues[-1], extension=issues[1]["extension"])],
                    issues[:-1] + [dict(issues[-1], expression=[Q])],
                    issues[:-1] + [dict(issues[-1], severity="information")]]:
            with self.assertRaises(SystemExit):
                verify({"issue": bad}, expected)
        with self.assertRaises(SystemExit):
            verify({"issue": issues}, records["fresh.json"]["expectedWarnings"])


if __name__ == "__main__":
    unittest.main()
