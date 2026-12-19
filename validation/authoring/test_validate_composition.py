"""Test synthetic composition guards and adverse controls without invoking the SDK."""
from copy import deepcopy
from pathlib import Path
import runpy
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock, patch

V = runpy.run_path(str(Path(__file__).with_name("validate_composition.py")))


class CompositionValidation(unittest.TestCase):
    def test_unreviewed_input_never_reaches_an_external_tool(self):
        prepare = Mock()
        with TemporaryDirectory() as tmp, patch.dict(V["SDK"], prepare=prepare):
            stage = Path(tmp)
            for name in ("family-history.opt", "items.xml", "family-history.json", "response.json", "composition.json"):
                (stage / name).write_bytes(b'{"_type":"UNKNOWN"}')
            with self.assertRaisesRegex(ValueError, "fixture-digest"):
                V["validate"](stage)
            path = stage / "composition.json"
            path.unlink()
            path.symlink_to(stage / "response.json")
            with self.assertRaises(OSError):
                V["validate"](stage)
            (stage / "additional.json").touch()
            with self.assertRaisesRegex(ValueError, "staged-files"):
                V["validate"](stage)
            prepare.assert_not_called()

    def test_execution_must_refer_to_the_declared_sample_and_subject(self):
        examples = V["ROOT"] / "examples"
        sources = {key: V["read"](examples / folder / "family-history.json")
                   for key, folder in (("sourceSha256", "clinical-models"), ("sampleSha256", "clinical-samples"),
                                       ("executionSha256", "absence-execution"))}
        execution = V["decode"](sources["executionSha256"])
        for key, value in (("sampleSha256", "0" * 64), ("indexSubjectId", "relative-a"),
                           ("subjectRole", "PARTY_IDENTIFIED"), ("rmVersion", "1.0.4")):
            with self.subTest(key=key), self.assertRaisesRegex(ValueError, "execution"):
                V["expected"]({}, sources | {"executionSha256": V["dump"](execution | {key: value})})

    def test_absent_sdk_result_is_not_zero(self):
        counts = V["check_counts"]
        counts("original", 0, 0)
        counts("missing-composer", 1, None)
        counts("duplicate-entry", 0, 1)
        for case in (("original", 0, None), ("original", False, 0), ("original", 0, False),
                     ("missing-composer", 1, 0), ("duplicate-entry", 0, 0), ("two-markers", 0, 1)):
            with self.assertRaisesRegex(ValueError, "sdk-counts"):
                counts(*case)
        with self.assertRaisesRegex(ValueError, "sdk-coverage"):
            V["outcomes"](None, None, None, {"original": b"{}"}, {})

    def setUp(self):
        # Minimal in-memory shape for testing the comparisons, never submitted to a parser or validator.
        self.metadata = {"archetype_details": {"template_id": {"value": "draft.v0"}, "rm_version": "1.1.0"},
                         "composer": {"name": "Synthetic recorder"},
                         "context": {"start_time": {"value": "2026-12-18T10:00:00+01:00"}},
                         "content": [{"subject": {"_type": "PARTY_SELF"},
                                      "archetype_details": {"archetype_id": {"value": "entry.v0"}}}]}

        def leaf(code, value):
            return {"archetype_node_id": code, "value": {"_type": "DV_BOOLEAN", "value": value}}

        self.tree = {"items": [{"items": [leaf("at0003", False), {"items": [leaf("at0007", True)]},
                                           {"items": [leaf("at0006", True)]}]}]}
        self.record = deepcopy(self.metadata)
        self.record["content"][0]["data"] = deepcopy(self.tree)

    def test_metadata_and_every_ordered_value(self):
        compare = V["compare"]
        candidates = dict(V["controls"](self.record))
        self.assertEqual(len(candidates), 18)
        self.assertEqual(len(set(candidates.values())), len(candidates))
        self.assertEqual(compare(self.record, self.metadata, self.tree), "matched")
        for case, raw in candidates.items():
            with self.subTest(case=case):
                if case == "duplicate-entry":
                    expected = "entry-count"
                elif case in ("wrong-template-id", "wrong-entry-archetype", "wrong-rm-version", "wrong-subject",
                              "wrong-time", "missing-composer"):
                    expected = "metadata"
                else:
                    expected = "ordered-data"
                self.assertEqual(compare(V["decode"](raw), self.metadata, self.tree), expected)

    def test_type_coercion_and_unknown_fields_are_visible(self):
        data = self.record["content"][0]["data"]
        personal, first, _ = data["items"][0]["items"]
        personal["value"]["value"] = 0
        first["items"][0]["value"]["value"] = 1
        self.assertEqual(data, self.tree)
        self.assertEqual(V["compare"](self.record, self.metadata, self.tree), "ordered-data")
        self.record["content"][0]["data"] = self.tree
        self.record["context"]["location"] = "Synthetic"
        self.assertEqual(V["compare"](self.record, self.metadata, self.tree), "metadata")


if __name__ == "__main__":
    unittest.main()
