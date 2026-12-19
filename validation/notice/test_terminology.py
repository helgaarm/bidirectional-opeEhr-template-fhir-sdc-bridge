"""Offline checks for the isolated server probe and its interpretation of FHIR results."""
from copy import deepcopy
import json
from pathlib import Path
import runpy
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
TX = runpy.run_path(str(HERE / "validate_terminology.py"))
DETAILS, EXPANSION, COUNTS = TX["fixtures"]()
CODING, = DETAILS["coding"]
TERMS = TX["decode"](EXPANSION)
DICTIONARY = TX["PROFILE"]["dictionary"](DETAILS)
CS, VS = TX["CS"], TX["VS"]


def success():
    return 200, {"resourceType": "Parameters", "parameter": [
        {"name": "result", "valueBoolean": True},
        {"name": "system", "valueUri": CODING["system"]},
        {"name": "code", "valueCode": CODING["code"]},
        {"name": "version", "valueString": CODING["version"]},
    ]}


class Terminology(unittest.TestCase):
    def test_unchanged_inputs_and_coverage(self):
        self.assertEqual(COUNTS, {"4.0.1": 6, "4.3.0": 2, "5.0.0": 2})
        self.assertEqual(DICTIONARY["url"], CODING["system"])
        self.assertTrue(DICTIONARY["url"].endswith("#conversion-notices"))
        self.assertEqual(DICTIONARY["version"], CODING["version"])
        self.assertEqual(DICTIONARY["concept"], [{"code": CODING["code"], "definition": DETAILS["text"]}])
        self.assertEqual(TERMS["expansion"]["contains"], [CODING])
        self.assertNotIn("display", CODING)
        self.assertEqual(TX["RELEASES"], {"r4": "4.0.1", "r5": "5.0.0"})

    def test_distinguish_code_and_set_versions(self):
        probes = {name: body["parameter"] for name, _, body in TX["requests"](CODING, TERMS)}
        exact = probes["exact.vs"]
        self.assertEqual(exact[-1]["valueCoding"], CODING)
        self.assertEqual(probes["wrongVersion.vs"][1], exact[1])
        self.assertEqual(probes["wrongVersion.vs"][-1]["valueCoding"]["version"], "1.0.1")
        self.assertEqual(probes["set-1.0.1"][-1], exact[-1])
        self.assertNotIn("version", probes["missingVersion.vs"][-1]["valueCoding"])
        self.assertEqual(probes["exact.cs"][0]["valueUri"], CODING["system"])
        self.assertNotIn("#", probes["missingFragment.cs"][0]["valueUri"])
        self.assertNotEqual(probes["missingFragment.cs"], probes["slashInstead.cs"])

    def test_inline_controls_do_not_depend_on_a_preloaded_dictionary(self):
        config, sources = TX["settings"](inline=True)
        self.assertEqual(sources["sources"], ["internal:lang"])
        self.assertFalse(config["tracker"]["post"])
        self.assertNotIn("ecosystem", config["modules"]["tx"])
        steps = {name: body["parameter"] for name, _, body in TX["inline_requests"](CODING, DICTIONARY, TERMS)}
        self.assertEqual(steps["before"], steps["after"])
        self.assertFalse(any("resource" in p for p in steps["before"]))
        self.assertEqual(steps["exact.vs"][:-1], steps["expansionOnly"])
        self.assertEqual(steps["exact.vs"][-1], {"name": "tx-resource", "resource": DICTIONARY})
        self.assertEqual(steps["exact.cs"][0], {"name": "codeSystem", "resource": DICTIONARY})

    def test_http_success_is_insufficient(self):
        validate = TX["validate"]
        self.assertIs(validate(success(), CODING, "exact", VS)["result"], True)
        for invalid in (False, 1, "true", None):
            result = success()
            result[1]["parameter"][0]["valueBoolean"] = invalid
            with self.assertRaises(SystemExit):
                validate(result, CODING, "exact", VS)
        for i in range(4):
            result = success()
            result[1]["parameter"].append(deepcopy(result[1]["parameter"][i]))
            with self.assertRaises(SystemExit):
                validate(result, CODING, "exact", VS)
        for case, altered in TX["cases"](CODING).items():
            if case not in ("missingVersion", "exact"):
                with self.assertRaises(SystemExit):
                    validate(success(), altered, case, VS)
        for result in ((503, success()[1]), (200, {"resourceType": "OperationOutcome"})):
            with self.assertRaises(SystemExit):
                validate(result, CODING, "exact", VS)

    def test_reject_ambiguous_batches_and_unknown_causes(self):
        for raw in (b"", b'["r4","metadata",200,"{}"]', b'["r4","a",200,"{}"]\n["r4","a",200,"{}"]',
                    b'["r4","metadata",200,"{\\"a\\":1,\\"a\\":2}"]'):
            with self.assertRaises((SystemExit, ValueError)):
                TX["responses"](raw, [])
        # A false result requires the right structured diagnostics, even with the expected echo.
        status, body = success()
        body["parameter"][0]["valueBoolean"] = False
        body["parameter"].extend([{"name": "message", "valueString": "Unverified"},
                                  {"name": "issues", "resource": {"resourceType": "OperationOutcome", "issue": [
                                      {"severity": "error", "code": "exception", "details": {"coding": [
                                          {"system": "http://hl7.org/fhir/tools/CodeSystem/tx-issue-type",
                                           "code": "not-found"}]}}]}}])
        with self.assertRaises(SystemExit):
            TX["validate"]((status, body), CODING, "otherCode", VS)

    def test_reject_bad_archives_before_docker(self):
        with TemporaryDirectory() as temp:
            cache = Path(temp)
            name = next(TX["core_packages"]())[0]
            (cache / name).write_bytes(b"incorrect")
            with self.assertRaisesRegex(SystemExit, "hash mismatch"):
                TX["archive"](cache, b"", b"", [])

    def test_only_local_isolated_docker_is_used(self):
        with patch("subprocess.run") as run:
            TX["run"](b"synthetic")
            args, = run.call_args.args
            for arg in ("--host=unix:///var/run/docker.sock", "--network=none", "--pull=never",
                        "--read-only", "--cap-drop=ALL", "--user=1000:1000"):
                self.assertIn(arg, args)
            self.assertNotIn("DOCKER_HOST", run.call_args.kwargs["env"])
            self.assertIn("@sha256:", TX["IMAGE"])

    def test_record_matches_the_reviewed_contract(self):
        evidence = json.loads((HERE / "terminology-evidence.json").read_bytes())
        self.assertEqual(evidence["coding"], CODING)
        self.assertEqual(evidence["warningSha256"], TX["NOTICE_SHA"])
        self.assertEqual(evidence["image"], TX["IMAGE"])
        self.assertEqual(set(evidence["installed"]), set(TX["RELEASES"].values()))
        for release, installed in evidence["installed"].items():
            self.assertEqual(installed["lookup"]["definitionSha256"], TX["digest"](DETAILS["text"].encode()))
            supplied = evidence["inline"][release]
            self.assertEqual(supplied["before"], supplied["after"])
            self.assertEqual(supplied["expansionOnly"], {"result": False, "issues": ["not-found"]})
            for key in TX["cases"](CODING):
                self.assertEqual(supplied["valueSetWithTxResource"][key], installed[VS][key])
                for op in (CS, VS):
                    self.assertIs(installed[op][key]["result"], key in ("exact", "missingVersion"))


if __name__ == "__main__":
    unittest.main()
