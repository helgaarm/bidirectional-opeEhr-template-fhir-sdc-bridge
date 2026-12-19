#!/usr/bin/env python3
"""Check the committed WT projection examples offline, independently of the Java implementation."""

from copy import deepcopy
from decimal import Decimal
from hashlib import sha256
import json
from pathlib import Path
import unittest

from jsonschema import Draft202012Validator
from referencing import Registry

ROOT = Path(__file__).resolve().parents[1]
FIXTURES = ROOT / "examples/conversion"
CASES = (
    ("simple", ROOT / "examples/poc/template.json", "extended", 4, 4),
    ("measurements", FIXTURES / "measurements.json", "extended", 7, 6),
    ("strict", FIXTURES / "measurements.json", "strict", 7, 0),
)


def unique(pairs):
    result = dict(pairs)
    if len(result) != len(pairs):
        raise ValueError("Duplicate JSON key")
    return result


def decode(data):
    return json.loads(data, object_pairs_hook=unique, parse_float=Decimal)


def validator(name):
    schema = decode((ROOT / f"schemas/{name}.schema.json").read_bytes())
    if schema["$schema"] != Draft202012Validator.META_SCHEMA["$id"]:
        raise ValueError("Unexpected schema dialect")
    Draft202012Validator.check_schema(schema)
    # No external retrieval callback.
    return Draft202012Validator(schema, registry=Registry())


def compact_hash(value):
    # These fixtures use the engine's field order and contain no decimal JSON tokens.
    raw = json.dumps(value, ensure_ascii=False, separators=(",", ":"), allow_nan=False)
    return sha256(raw.encode("utf-8")).hexdigest()


def at(value, pointer):
    if pointer and not pointer.startswith("/"):
        raise ValueError("Invalid JSON pointer")
    for token in pointer.split("/")[1:]:
        key = token.replace("~1", "/").replace("~0", "~")
        if isinstance(value, list):
            if not key.isascii() or not key.isdecimal() or (len(key) > 1 and key.startswith("0")):
                raise ValueError("Invalid JSON pointer array index")
            value = value[int(key)]
        else:
            value = value[key]
    return value


def branches(node, pointer="/tree"):
    yield pointer, node
    for index, child in enumerate(node.get("children", [])):
        yield from branches(child, f"{pointer}/children/{index}")


def items(group):
    for child in group["item"]:
        yield child
        if child["type"] == "group":
            yield from items(child)


class ConversionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.envelope = validator("conversion-result")
        cls.canonical = validator("canonical-model")
        cls.results = {name: decode((FIXTURES / f"generated-{name}.json").read_bytes())
                       for name, *_ in CASES}

    def test_source_and_target_identity(self):
        policy = (ROOT / "mappings/openehr/web-template-r4.json").read_bytes()
        for name, source_path, mode, total, projected in CASES:
            with self.subTest(case=name):
                result = self.results[name]
                self.envelope.validate(result)
                model, report = result["canonical"], result["report"]
                self.canonical.validate(model)
                raw = source_path.read_bytes()
                source = decode(raw)
                self.assertEqual(report["mode"], mode)
                self.assertEqual(report["date"], "2026-12-18")
                self.assertEqual(report["status"], "review" if projected else "blocked")
                self.assertEqual(report["mappingPolicy"]["sha256"], sha256(policy).hexdigest())
                self.assertEqual(report["canonicalSha256"], compact_hash(model))
                self.assertEqual(report["source"]["sha256"], sha256(raw).hexdigest())
                self.assertEqual(report["source"]["templateId"], source["templateId"])
                self.assertEqual(report["source"]["version"], source["version"])
                self.assertEqual(len(model["sources"]), 1)
                origin = model["sources"][0]
                for field in ("format", "version", "sha256"):
                    self.assertEqual(origin[field], report["source"][field])
                self.assertEqual(origin["artifactId"], source["templateId"])
                self.assertEqual(report["coverage"]["structural"],
                                 {"total": total, "projected": projected, "metadataOnly": total - projected})
                self.check_manifest(result, source, total, projected)
                self.check_losses(result, source)
                if projected:
                    self.assertEqual(report["target"]["sha256"], compact_hash(result["questionnaire"]))

    def check_manifest(self, result, source, total, projected):
        model = result["canonical"]
        inventory = list(branches(source["tree"]))
        manifest = result["manifest"]["nodes"]
        self.assertEqual(len(inventory), total)
        self.assertEqual([node["pointer"] for node in manifest], [path for path, _ in inventory])
        self.assertEqual([node["sourceId"] for node in manifest], [n["id"] for n in model["clinical"]["nodes"]])
        self.assertEqual(len({node["sourceId"] for node in manifest}), total)
        form = {item["id"]: item for item in model["form"]["items"]}
        bindings = {(binding["sourceRefs"][0], binding["targetRefs"][0]) for binding in model["bindings"]
                    if binding["direction"] == "forward" and binding["approval"]["status"] == "draft"
                    and len(binding["sourceRefs"]) == len(binding["targetRefs"]) == 1}
        links = []
        for row, clinical, (pointer, raw) in zip(manifest, model["clinical"]["nodes"], inventory, strict=True):
            self.assertEqual(clinical["sourceRefs"][0]["pointer"], pointer)
            self.assertEqual(clinical["rmClass"], raw["rmType"])
            self.assertEqual(row["rmType"], raw["rmType"])
            self.assertEqual(clinical["occurrences"],
                             {"min": raw["min"], "max": None if raw["max"] == -1 else raw["max"]})
            if row["disposition"] == "projected":
                self.assertIn((row["sourceId"], row["formId"]), bindings)
                item = form[row["formId"]]
                self.assertEqual(row["linkId"], item["linkId"])
                self.assertEqual(row["type"], item.get("answerType", item["kind"]))
                links.append((row["linkId"], row["type"]))
        self.assertEqual(len({link for link, _ in links}), projected)
        actual = list(items(result["questionnaire"])) if projected else []
        self.assertEqual(links, [(item["linkId"], item["type"]) for item in actual])

    def check_losses(self, result, source):
        model = result["canonical"]
        ids = {model["id"]} | {row["id"] for row in model["clinical"]["nodes"]}
        docs = {"canonical": model, "source": source}
        losses = result["report"]["losses"]
        self.assertIn("WEB_TEMPLATE_RM_INCOMPLETE", {loss["code"] for loss in losses})
        for loss in losses:
            self.assertIn(loss["sourceId"], ids)
            at(docs[loss["document"]], loss["pointer"])
        for construct in model["constructs"]:
            payload = construct["payload"]
            self.assertEqual(construct["sha256"], sha256(payload.encode("utf-8")).hexdigest())
            pointer = construct["sourceRefs"][0]["pointer"]
            fields = at(source, pointer).copy()
            fields.pop("children" if pointer else "tree", None)
            self.assertEqual(decode(payload), fields)

    def test_reject_invalid_shapes(self):
        # The shape checker runs here without Java replay. Replay checks the content independently.
        review, blocked = self.results["measurements"], self.results["strict"]
        mutations = [
            (review, "/report/mode", "strict"),
            (review, "/report/status", "accepted"),
            (review, "/report/conformanceClaims", ["SDC"]),
            (review, "/report/validation/status", "passed"),
            (review, "/report/coverage/semantic/status", "verified"),
            (review, "/report/coverage/structural/projected", 0),
            (review, "/report/target/version", "5.0.0"),
            (review, "/report/target/sha256", None),
            (review, "/report/canonicalSha256", "a" * 63 + "\n"),
            (review, "/report/source/version", "2.4"),
            (review, "/report/extra", "unexpected"),
            (review, "/report/losses", []),
            (review, "/report/losses/0/pointer", "/bad~2key"),
            (review, "/report/losses/0/document", "questionnaire"),
            (review, "/manifest/nodes/0/linkId", None),
            (review, "/manifest/nodes", blocked["manifest"]["nodes"]),
            (review, "/questionnaire", None),
            (review, "/questionnaire/status", "active"),
            (review, "/questionnaire/experimental", False),
            (review, "/questionnaire/item/0/item", []),
            (review, "/questionnaire/item/0/type", "boolean"),
            (blocked, "/questionnaire", review["questionnaire"]),
            (blocked, "/report/target/sha256", "0" * 64),
            (blocked, "/manifest/nodes", review["manifest"]["nodes"]),
        ]
        for original, pointer, value in mutations:
            with self.subTest(status=original["report"]["status"], pointer=pointer):
                modified = deepcopy(original)
                path, key = pointer.rsplit("/", 1)
                target = at(modified, path)
                if value is None:
                    del target[key]
                else:
                    target[key] = value
                self.assertFalse(self.envelope.is_valid(modified))


if __name__ == "__main__":
    unittest.main()
