"""Regression checks for the exact 0.3.0 pilot fixtures. Requires prebuilt Java, no servers."""
from decimal import Decimal
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
import independent as pilot
from observation_case import SAMPLE, context_only, readings
from run import BRIDGE, dump, parse

UID = "00000000-0000-4000-8000-000000000001::pilot.ehr.invalid::1"


def wire(case):
    """Construct the observed server envelope, without persisting any server captures."""
    raw = parse(case.composition)
    raw["uid"] = {"_type": "OBJECT_VERSION_ID", "value": UID}
    for root in (raw, raw["content"][0]):
        details = root["archetype_details"]
        del details["_type"], details["archetype_id"]["_type"]
    del raw["archetype_details"]["template_id"]["_type"]
    if case.name == "paired-measurements":
        history = raw["content"][0]["data"]
        del history["_type"]
        first, second, _ = history["events"]
        first["data"]["items"][0]["value"]["magnitude"] = Decimal("72.5")
        second["data"]["items"][0]["value"]["magnitude"] = Decimal("72540.0")
    return raw


class IndependentPilot(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = TemporaryDirectory()
        cls.addClassCleanup(cls.tmp.cleanup)
        root = Path(cls.tmp.name)
        cls.mass = pilot.Measurements(root / "mass")
        cls.family, cls.authored = pilot.family_case.build(root / "family")

    def test_two_sided_transfers(self):
        for case in (self.family, self.authored, self.mass):
            normalized = pilot.restore(dump(wire(case)), UID, case.composition, case is self.mass)
            returned = case.to_response(normalized)
            self.assertEqual(returned, case.response)
            self.assertEqual(case.to_composition(returned), case.composition)
            if case is self.mass:
                obs = case.previews(normalized)
                self.assertEqual(case.reassemble(obs[::-1], returned), normalized)
            receipt = case.evidence()
            self.assertTrue(receipt["sameOrderedSample"])
            self.assertEqual(receipt["schemaVersion"], "0.3.0")
            self.assertEqual(receipt["warningSha256"], BRIDGE["NOTICE"])
            self.assertFalse(receipt["clinicalApproval"])

    def test_no_cross_family_assignment(self):
        first, second = self.family, self.authored
        self.assertEqual(first.questionnaire, second.questionnaire)
        self.assertEqual(first.opt, second.opt)
        for a, b in ((first, second), (second, first)):
            with self.assertRaises(ValueError):
                a.to_response(b.composition)
            with self.assertRaises(ValueError):
                a.to_composition(b.response)
        qr = parse(first.response)
        own, withheld, absent = qr["item"][0]["item"]
        self.assertIs(own["answer"][0]["valueBoolean"], False)
        self.assertEqual(withheld["item"][0]["linkId"], "bridge-reason-1")
        self.assertEqual(absent["item"][0]["linkId"], "bridge-absent")
        qr["item"][0]["item"] = [own, absent, withheld]
        with self.assertRaises(ValueError):
            pilot.ordered(dump(qr), first.response)

    def test_time_and_context_are_not_interchangeable(self):
        sample = parse(pilot.family_case.read(SAMPLE))
        context = context_only(sample)
        events = [group["context"] for group, _ in readings(context)]
        self.assertEqual([x["effective"]["at"] for x in events][:2],
                         ["2024-10-27T02:30+02:00", "2024-10-27T02:30+01:00"])
        self.assertEqual(len({x["recorded"]["at"] for x in events}), 3)
        self.assertEqual(context, self.mass.context)
        for _, field in readings(context):
            self.assertEqual(set(field), {"clinicalId", "id", "parentId"})
        for name in ("recorded", "effective", "provenance", "eventId"):
            with patch.dict(self.mass.context["occurrences"][0]["context"], {name: events[1][name]}):
                with self.assertRaises(ValueError):
                    self.mass.to_composition(self.mass.response)

    def test_exact_wire_shape_and_precision(self):
        case = self.mass
        stored = wire(case)
        events = stored["content"][0]["data"]["events"]
        kg, grams, reason = [e["data"]["items"][0]["value"] for e in events]
        for part, bad in [(kg, {"magnitude": Decimal("72.500")}), (kg, {"magnitude": Decimal("72.5001")}),
                          (kg, {"precision": 2}), (kg, {"units": "g"}), (grams, {"magnitude": 72540}),
                          (grams, {"precision": False}), (reason, {"value": False}),
                          (events[0], {"time": events[1]["time"]}), (stored, {"links": []})]:
            with patch.dict(part, bad), self.assertRaises(ValueError):
                pilot.restore(dump(stored), UID, case.composition, True)
        with self.assertRaises(ValueError):
            pilot.restore(dump(stored), UID[:-1] + "2", case.composition, True)
        events.reverse()
        with self.assertRaises(ValueError):
            pilot.restore(dump(stored), UID, case.composition, True)

    def test_choice_and_version_refusals_have_the_unchanged_warning(self):
        case = self.mass
        qr = parse(case.response)
        a, b, c = qr["item"]
        for change in ({"item": [a]}, {"item": [a, b, c, c, c]}, {"item": [b, a, c]},
                       {"questionnaire": qr["questionnaire"] + "-stale"},
                       {"item": [a, b, dict(c, item=[])]},
                       {"item": [a, b, dict(c, item=c["item"] + a["item"])]}):
            with self.assertRaises(ValueError):
                case.to_composition(dump(dict(qr, **change)))
            report = case.reports["sdc"]
            self.assertEqual(report["status"], "blocked")
            self.assertEqual(dump(report["operationOutcome"]), dump(parse(BRIDGE["fixtures"]()["warning"])))
            self.assertNotIn("targetSha256", report)
        with patch.dict(c["item"][0]["answer"][0], valueBoolean=False), self.assertRaises(ValueError):
            case.to_composition(dump(qr))

    def test_reject_drift_after_valid_reencoding(self):
        case = self.mass
        qr = parse(case.response)
        a, _, c = qr["item"]
        quantity = a["item"][0]["answer"][0]["valueQuantity"]
        for changed in ({"value": Decimal("72.50")}, {"value": Decimal("72.501")},
                        {"value": 0}, {"value": True}, {"unit": "lb", "code": "lb"}):
            with patch.dict(quantity, changed), self.assertRaises(ValueError):
                case.to_composition(dump(qr))
        with patch.dict(c["item"][0], linkId="bridge-reason-2"), self.assertRaises(ValueError):
            case.to_composition(dump(qr))
        with patch.dict(case.execution, historyOrigin="2024-10-27T02:30+01:00"), self.assertRaises(ValueError):
            case.to_response(case.composition)

    def test_preview_join_requires_full_evidence(self):
        case = self.mass
        a, b = case.previews(case.composition)
        changed = dump(dict(parse(a), subject={"reference": "Patient/other"}))
        for rows in ((a,), (a, a), (a, b, b), (changed, b)):
            with self.assertRaises(ValueError):
                case.reassemble(rows, case.response)
        missing = parse(case.response)
        missing["item"].pop()
        with self.assertRaises(ValueError):
            case.reassemble((a, b), dump(missing))
        self.assertEqual(case.reports["observations"]["status"], "blocked")

    def test_review_is_independent_of_encoded_receipts(self):
        import measurement_review
        case = self.mass
        sample = parse(SAMPLE.read_bytes())
        record = parse(case.composition)
        measurement_review.compare(record, sample)
        a, b, _ = record["content"][0]["data"]["events"]
        a["data"], b["data"] = b["data"], a["data"]
        with self.assertRaises(ValueError):
            measurement_review.compare(record, sample)

    def test_preview_warning_and_receipt_integrity(self):
        case = self.mass
        changed = parse(case.composition)
        changed["content"][0]["data"]["events"].pop()
        with self.assertRaises(ValueError):
            case.previews(dump(changed))
        blocked = case.reports["preview"]
        self.assertEqual(blocked["status"], "blocked")
        self.assertNotIn("targetSha256", blocked)
        self.assertEqual(blocked["operationOutcome"], parse(BRIDGE["fixtures"]()["warning"]))
        raw = case.to_composition(case.response)
        observations = case.previews(raw)
        case.reassemble(observations, case.to_response(raw))
        for bad in ({"operationOutcome": {}}, {"targetSha256": []}, {"clinicalApproval": True}):
            with patch.dict(case.reports["preview"], bad), self.assertRaises(ValueError):
                case.evidence()


if __name__ == "__main__":
    unittest.main()
