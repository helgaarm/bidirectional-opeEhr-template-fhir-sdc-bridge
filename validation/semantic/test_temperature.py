"""Review a real SDK definition locally. Never write the model or a derivative into the repository."""
from hashlib import sha256
import json
import os
from pathlib import Path
import unittest

if __package__:
    from .local_bridge import ROOT, command
else:
    from local_bridge import ROOT, command


class Temperature(unittest.TestCase):
    def test_no_implicit_terminology(self):
        cache = Path(os.environ["COMPARISON_CACHE"]).resolve()
        self.assertFalse(cache.is_relative_to(ROOT))
        wt = cache / "inputs/multi_occurrence.json"
        self.assertFalse(wt.is_symlink())
        self.assertLessEqual(wt.stat().st_size, 256 * 1024)
        rule = json.loads((ROOT / "mappings/openehr/reuse-temperature.json").read_bytes())
        self.assertEqual(sha256(wt.read_bytes()).hexdigest(), rule["target"]["sha256"])
        args = ["mappings/openehr/reuse-temperature-questionnaire.json",
                "examples/semantic/temperature-catalog.json", "-", wt]
        evidence = json.loads(command("semantic-discover", *args))
        self.assertEqual(evidence["status"], "unresolved")
        self.assertEqual(evidence["templates"], [rule["target"]])
        self.assertEqual(evidence["source"], rule["source"])
        self.assertFalse(evidence["clinicalApproval"])
        pair, = evidence["candidates"]
        self.assertEqual(pair["target"], rule["rules"][0]["target"])
        self.assertEqual(len(pair["target"]["groups"]), 2)
        self.assertEqual(len(pair["quantity"]["units"]), 2)
        self.assertEqual(pair["lexicalScore"], 100)
        self.assertTrue(pair["indexChecksPassed"])
        self.assertFalse(pair["eligible"])
        self.assertEqual(pair["blockers"], ["INCOMPLETE_CODING"])
        reasons = {item["code"] for item in evidence["losses"]}
        self.assertTrue({"WT_TERMINOLOGY_UNMAPPED", "QUANTITY_DOMAIN_UNVERIFIED",
                         "WT_CONTEXT_REQUIRED", "SUBJECT_AND_EVENT_CONTEXT_UNRESOLVED"} <= reasons)
        self.assertEqual(json.loads(command("semantic-request", *args))["candidates"], [])


if __name__ == "__main__":
    unittest.main()
