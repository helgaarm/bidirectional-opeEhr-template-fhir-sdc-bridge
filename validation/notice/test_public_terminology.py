"""Offline regression tests for the public vocabulary trial. No remote service required."""
from copy import deepcopy
import json
from pathlib import Path
import runpy
import unittest
from unittest.mock import patch

M = runpy.run_path(str(Path(__file__).with_name("public_terminology.py")))
DETAILS, TERMS = M["vocabulary"]()
CODING, = DETAILS["coding"]
EVIDENCE = M["decode"](M["read"](M["EVIDENCE"]))


def response(**values):
    fields = {"code": ("Code", CODING["code"]), "system": ("Uri", CODING["system"]),
              "version": ("String", CODING["version"]), **values}
    return json.dumps({"resourceType": "Parameters", "parameter": [
        {"name": key, "value" + kind: value} for key, (kind, value) in fields.items()
    ]}).encode()


class PublicTerminology(unittest.TestCase):
    def test_exact_bodies_only(self):
        with patch("socket.socket", side_effect=AssertionError("Unexpected network access")):
            requests = M["checked_requests"]()
        self.assertEqual(set(requests), {"reference", "dictionary", "lookup", "membership"})
        expected = {"reference": ["url", "code", "version"], "dictionary": ["codeSystem", "coding"],
                    "lookup": ["coding", "tx-resource"], "membership": ["valueSet", "coding", "tx-resource"]}
        for name, raw in requests.items():
            body = M["decode"](raw)
            self.assertEqual(body["resourceType"], "Parameters")
            self.assertEqual([p["name"] for p in body["parameter"]], expected[name])
            self.assertNotIn(b"OperationOutcome", raw)
            for p in body["parameter"]:
                if p["name"] == "coding":
                    self.assertEqual(p["valueCoding"], CODING)
                if "resource" in p:
                    resource = p["resource"]
                    if p["name"] == "valueSet":
                        self.assertEqual(resource, TERMS)
                    else:
                        self.assertEqual(resource["resourceType"], "CodeSystem")
                        self.assertEqual(resource["url"], CODING["system"])
                        self.assertEqual(resource["version"], CODING["version"])
                        self.assertEqual(resource["concept"], [{"code": CODING["code"], "definition": DETAILS["text"]}])

    def test_refuse_unreviewed_payloads(self):
        for change in ("version", "code", "system", "text"):
            details = deepcopy(DETAILS)
            (details if change == "text" else details["coding"][0])[change] += "-changed"
            with patch.dict(M["checked_requests"].__globals__, vocabulary=lambda: (details, TERMS)):
                with self.assertRaises(SystemExit):
                    M["checked_requests"]()

    def test_verify_the_returned_coding_and_boolean(self):
        result = M["outcome"]("membership", response(result=("Boolean", True)), DETAILS)
        self.assertEqual(result, {"result": True, "issues": []})
        for values in ({"result": ("Boolean", False)}, {"result": ("Boolean", 1)},
                       {"system": ("Uri", CODING["system"].split("#")[0])}, {"version": ("String", "1.0.1")}):
            fields = {"result": ("Boolean", True), **values}
            with self.assertRaises(SystemExit):
                M["outcome"]("membership", response(**fields), DETAILS)

    def test_observed_endpoints_and_limits(self):
        self.assertEqual(EVIDENCE["warningSha256"], M["TX"]["NOTICE_SHA"])
        self.assertEqual(set(EVIDENCE["observations"]), {"r4", "r5"})
        for release, version in (("r4", "4.0.1"), ("r5", "5.0.0")):
            endpoint = EVIDENCE["observations"][release]
            self.assertEqual(endpoint["base"], "https://tx.fhir.org/" + release)
            self.assertEqual(endpoint["fhirVersion"], version)
            checks = endpoint["checks"]
            self.assertEqual(set(checks), set(M["ROUTES"]))
            self.assertTrue(all(check["http"] == 200 for check in checks.values()))
            self.assertIs(checks["reference"]["result"], False)
            self.assertEqual(checks["reference"]["issues"], ["not-found"])
            self.assertIs(checks["dictionary"]["result"], True)
            self.assertEqual(checks["dictionary"]["issues"], ["status-check"])
            self.assertEqual(checks["lookup"]["definitionSha256"], M["digest"](DETAILS["text"].encode()))
            self.assertIs(checks["membership"]["result"], True)
            self.assertEqual(checks["membership"]["issues"], [])


if __name__ == "__main__":
    unittest.main()
