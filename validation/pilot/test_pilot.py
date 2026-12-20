"""Offline boundaries of the fixed synthetic pilot. No Docker, Java or network needed."""
from copy import deepcopy
from decimal import Decimal
from pathlib import Path
import runpy
import subprocess
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock, patch

HERE = Path(__file__).resolve().parent
P = runpy.run_path(str(HERE / "run.py"))
B, LAB = P["BRIDGE"], P["LAB"]
dump, parse = B["dump"], B["parse"]
UID = "00000000-0000-4000-8000-000000000001::pilot.ehr.invalid::1"
POLICY = {"height": "read-only", "steps": "when-absent", "remark": "editable"}


class Pilot(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.inputs = B["fixtures"]()
        cls.form = cls.inputs["questionnaire"]
        cls.response = parse(cls.inputs["response"])
        cls.sent = dump(parse(cls.inputs["composition"]))

    def test_only_reviewed_sources(self):
        original = B["read"]
        for name in (*B["PINS"], "conversion-warning"):
            def altered(path):
                return original(path) + (b" " if path.stem == name else b"")

            with self.subTest(name=name), patch.dict(B["fixtures"].__globals__, read=altered):
                with self.assertRaises(ValueError):
                    B["fixtures"]()
        with self.assertRaises(ValueError):
            B["review"]({"report": {"status": "review", "operationOutcome": {}}}, self.inputs)

    def test_version_and_generated_metadata(self):
        etag = 'W/"7"'
        meta = {"versionId": "7", "lastUpdated": "2026-12-20T00:00:00Z"}
        stored = dict(self.response, meta=meta, id="completed")

        def decode(raw):
            return P["unwrap"](raw, "completed", etag, self.response)

        self.assertEqual(decode(dump(stored)), dump(self.response))
        for change in ({"id": "other"}, {"meta": dict(meta, versionId="8")}, {"meta": dict(meta, security=[])},
                       {"meta": dict(meta, lastUpdated="2026-12-20")}, {"extension": []},
                       {"questionnaire": self.response["questionnaire"].replace("|1.0.0", "|2.0.0")},
                       {"subject": {"reference": "Patient/other"}}, {"authored": B["LAUNCH"]},
                       {"item": self.response["item"][::-1]}):
            with self.assertRaises(ValueError):
                decode(dump(dict(stored, **change)))
        for raw in (dump(stored).replace(b"171.20", b"171.2"), dump(stored).replace(b'"cm"', b'"kg"'),
                    dump(stored).replace(b'"valueInteger":0', b'"valueInteger":false'),
                    b'{"id":"other",' + dump(stored)[1:]):
            with self.assertRaises(ValueError):
                decode(raw)

    def test_ehrbase_serialization_only(self):
        stored = dict(parse(self.sent), uid={"_type": "OBJECT_VERSION_ID", "value": UID})
        for node in (stored, stored["content"][0]):
            details = node["archetype_details"]
            del details["_type"], details["archetype_id"]["_type"]
        del stored["archetype_details"]["template_id"]["_type"]
        groups = stored["content"][0]["data"]["items"]
        height = groups[0]["items"][0]["value"]
        height["magnitude"] = Decimal("171.2")

        def restore(body):
            return P["restore"](dump(body), UID, self.sent)

        self.assertEqual(restore(stored), self.sent)
        for change in ({"precision": 1}, {"precision": True}, {"precision": 0}, {"units": "kg"},
                       {"magnitude": Decimal("171.209")}, {"magnitude": Decimal("171.200")}, {"magnitude": 171}):
            with self.assertRaises(ValueError), patch.dict(height, change):
                restore(stored)
        for change in ({"uid": dict(stored["uid"], value=UID[:-1] + "2")}, {"links": []},
                       {"context": {}}, {"composer": {}}, {"content": []}):
            with self.assertRaises(ValueError):
                restore(dict(stored, **change))
        groups.reverse()
        with self.assertRaises(ValueError):
            restore(stored)

    def test_render_both_stages(self):
        render = B["render"]
        captured, before = render(self.inputs, self.form)
        self.assertEqual(dump(captured), dump(self.response))
        draft = dict(self.response, authored=B["LAUNCH"], status="in-progress")
        checked, after = render(self.inputs, self.form, draft, POLICY)
        self.assertEqual(dump(checked), dump(draft))
        self.assertEqual(before, after)
        absent_filled = deepcopy(draft)
        absent_filled["item"][1]["item"].insert(1, draft["item"][0]["item"][1])
        altered = parse(dump(draft).replace(b"171.20", b"171.2"))
        for wrong, rules in ((draft, dict(POLICY, height="editable")), (altered, POLICY), (absent_filled, POLICY),
                             (dict(draft, status="completed"), POLICY), (dict(draft, authored=""), POLICY)):
            with self.assertRaises(subprocess.CalledProcessError) as failure:
                render(self.inputs, self.form, wrong, rules)
            self.assertEqual((failure.exception.stdout, failure.exception.stderr), (b"", b""))

    def test_bootstrap_pin_and_no_fallback(self):
        with TemporaryDirectory() as tmp:
            cache = Path(tmp)
            (cache / "pilot-createdb.sql").write_bytes(b"SELECT 1;")
            with patch.dict(LAB["sandbox"].__globals__, docker=Mock(side_effect=AssertionError)):
                with self.assertRaises(ValueError), LAB["sandbox"](cache):
                    self.fail()
        for image in LAB["IMAGES"].values():
            self.assertRegex(image, r"^[a-z/]+@sha256:[a-f0-9]{64}$")

    def test_no_credentials_to_fhir_or_arguments(self):
        client = LAB["Services"]("container", "generated", "app")
        fake = Mock(return_value=b'[200, {}]\n{}')
        with patch.dict(LAB["Services"].request.__globals__, docker=fake):
            client.request("/fhir/metadata")
            self.assertNotIn(b"Authorization", fake.call_args.kwargs["data"])
            client.request(P["FORMS"])
            self.assertIn(client.auth.encode(), fake.call_args.kwargs["data"])
            self.assertNotIn(client.auth, repr(fake.call_args.args))
            with self.assertRaises(ValueError):
                client.request("https://example.invalid/")
            self.assertEqual(fake.call_count, 2)

    def test_conflicting_or_misrouted_reads(self):
        for result in ((302, {"Location": "https://example.invalid/"}, b""),
                       (200, {"Content-Type": "text/html"}, b"{}")):
            service = Mock()
            service.request.return_value = result
            with self.assertRaises(ValueError):
                P["call"](service, 200, "/fhir/metadata")
            self.assertEqual(service.request.call_count, 1)
        for unsafe in (b"<!DOCTYPE template><template/>", b"<template/>"):
            with self.assertRaises(ValueError):
                P["check_template"](unsafe, parse(self.inputs["model"])["opt"]["xml"].encode())


if __name__ == "__main__":
    unittest.main()
