"""Exercise the comparison separately from the receipt hashes and schema relabel checks."""
from copy import deepcopy
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
import verify_migration as review
from test_constraints import clinical_hash


class MigrationComparison(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        run = review.launcher()
        pins = review.read(review.HERE / "scoped-evidence.json")["independentInputs"]
        cls.pairs = {}
        for fmt, suffix in review.SUFFIX.items():
            source = review.EXAMPLES / f"scoped-inputs/independent.{suffix}"
            file = review.EXAMPLES / f"scoped-manifests/independent-{fmt}.json"
            raw = source.read_bytes()
            pin = pins[fmt]
            review.require(review.digest(raw) == pin["nativeSha256"])
            with TemporaryDirectory() as folder:
                prior = (review.decode(run("inspect-r4", source)) if fmt == "sdc"
                         else review.old_opt(raw, Path(folder)))
            model = review.checked(run("scoped", "import", fmt, "extended", review.DATE, source,
                                       file, pin["manifestSha256"]))["model"]
            cls.pairs[fmt] = (raw, prior, review.read(file), model)
            review.compare(fmt, *cls.pairs[fmt])

    def test_form_exclusion_and_locator(self):
        for edit in ("lost-exclusion", "other-question", "changed-identifier", "no-loss"):
            raw, prior, links, model = deepcopy(self.pairs["sdc"])
            item = prior["model"]["form"]["items"][2]
            if edit == "lost-exclusion":
                prior["excluded"].clear()
            elif edit == "other-question":
                item["sourceRefs"][0]["pointer"] = "/item/0/item/0"
            elif edit == "changed-identifier":
                item["linkId"] = "walking"
            else:
                prior["issues"].pop()
            with self.subTest(edit=edit), self.assertRaises(ValueError):
                review.compare("sdc", raw, prior, links, model)

    def test_clinical_digest_misses_view_and_condition_changes(self):
        for field, change in (("presentation", {"label": "Changed?"}), ("rules", {"expected": False})):
            raw, prior, links, model = deepcopy(self.pairs["sdc"])
            before = clinical_hash(model)
            model[field][-1].update(change)
            self.assertEqual(before, clinical_hash(model))
            with self.subTest(field=field), self.assertRaises(ValueError):
                review.compare("sdc", raw, prior, links, model)

    def test_opt_ancestry_and_counts(self):
        for depth, edit in ((1, {"parentId": "opt-3"}), (3, {"occurrences": {"min": 0, "max": 1}}),
                            (4, {"existence": {"min": 0, "max": 1}}), (4, {"path": "/value"})):
            raw, prior, links, model = deepcopy(self.pairs["opt"])
            prior["canonical"]["clinical"]["nodes"][depth].update(edit)
            with self.subTest(depth=depth, edit=edit), self.assertRaises(ValueError):
                review.compare("opt", raw, prior, links, model)

    def test_changed_declarations_even_with_matching_companion(self):
        for change in ({"subject": "relative"}, {"absence": {"allowEmpty": True}},
                       {"scope": {"requires": ["respondent", "provenance"],
                                  "effective": {"kind": "point", "zone": "offset", "precision": "minute"}}}):
            raw, prior, links, model = deepcopy(self.pairs["opt"])
            links["links"][0].update(change)
            model["clinical"][0].update(change)
            with self.subTest(field=next(iter(change))), self.assertRaises(ValueError):
                review.compare("opt", raw, prior, links, model)

    def test_national_provenance_and_unresolved_defaults(self):
        read = review.read
        for file, key, field, value in (("sources.json", "catalogue", "nationalSubdomain", "1078.66.2"),
                                        ("review.json", "opt", "asset", 1),
                                        ("chemistry-history.json", None, "defaultsApplied", 1)):
            def changed(path):
                data = read(path)
                if path.name == file:
                    target = data[key] if key else data
                    if key == "opt":
                        target = target["1078.60.865"]
                    target[field] = value
                return data
            with self.subTest(field=field), patch.object(review, "read", changed), self.assertRaises(ValueError):
                review.national()


if __name__ == "__main__":
    unittest.main()
