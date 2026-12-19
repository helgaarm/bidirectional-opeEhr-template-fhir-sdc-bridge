"""Publication diagnostics must identify both fields on the right files, even when paths coincide."""
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import validate_publication as v


def results():
    def issue(identity):
        severity, code, path = identity
        result = {"severity": severity, "expression": [path], "extension": [
            {"url": v.scoped.SD + "operationoutcome-message-id", "valueCode": code}]}
        if severity == "error":
            kind, message = v.MESSAGES[code]
            result.update(code=kind, details={"text": message})
        return result

    cases = {"original": [v.URL, v.DOM, v.RULE], "narrated": [v.RULE, v.URL], "activity-window": [],
             "no-url": [v.URL], "no-algorithm": [v.RULE], "neither": [v.URL, v.RULE]}
    outcomes = {name: {"resourceType": "OperationOutcome", "issue": [issue(i) for i in items] or [v.offline.OK],
                       "extension": [{"url": v.scoped.SD + "operationoutcome-file", "valueString": name + ".json"}]}
                for name, items in cases.items()}
    entries = [{"resource": o} for o in outcomes.values()]
    return {"resourceType": "Bundle", "type": "collection", "entry": entries}, outcomes


class PublicationDiagnostics(unittest.TestCase):
    def test_generic_minimum_at_root_does_not_identify_the_missing_property(self):
        bundle, outcomes = results()
        v.collect(bundle, True)
        message = outcomes["no-url"]["issue"][0]["details"]
        message["text"] = message["text"].replace("Questionnaire.url", "Questionnaire.status")
        with self.assertRaises(ValueError):
            v.collect(bundle, True)

    def test_algorithm_constraint_must_be_exact_and_both_errors_must_remain(self):
        for name in ("original", "narrated", "neither", "no-algorithm"):
            bundle, outcomes = results()
            issues = outcomes[name]["issue"]
            algorithm, = [i for i in issues if i.get("code") == "invariant"]
            algorithm["details"]["text"] = "Unrelated constraint"
            with self.subTest(name=name), self.assertRaises(ValueError):
                v.collect(bundle, True)
            issues.remove(algorithm)
            with self.subTest(name=name), self.assertRaises(ValueError):
                v.collect(bundle, True)

    def test_no_cross_file_or_cross_profile_credit(self):
        bundle, outcomes = results()
        with self.assertRaises(ValueError):
            v.collect(bundle, False)
        a, b = outcomes["no-url"], outcomes["no-algorithm"]
        a["issue"], b["issue"] = b["issue"], a["issue"]
        with self.assertRaises(ValueError):
            v.collect(bundle, True)

    def test_independent_source_cannot_be_a_control_or_stand_in_for_the_verified_stage(self):
        source = v.read(v.scoped.INDEPENDENT / "independent.json")
        model = v.decode(v.read(v.ROOT / "examples/clinical-models/activity-window.json"))
        with self.assertRaises(ValueError):
            v.controls(model, source)
        pins = v.decode(v.read(v.activity.EVIDENCE))
        with TemporaryDirectory() as tmp:
            for name in pins["sha256"]:
                (Path(tmp) / name).write_bytes(source)
            with self.assertRaises(ValueError):
                v.review_copy(Path(tmp), source, pins)


if __name__ == "__main__":
    unittest.main()
