"""Integration gate for the Java CLI. Use a private checkout and build the core first."""
from copy import deepcopy
from decimal import Decimal
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

from jsonschema import Draft202012Validator, FormatChecker
from referencing import Registry, Resource

ROOT = Path(__file__).resolve().parents[2]
EXAMPLES = ROOT / "examples/sdc"
DATE = "2026-12-18"


def unique(pairs):
    obj = dict(pairs)
    if len(obj) != len(pairs):
        raise ValueError("Duplicate property")
    return obj


def exact(raw):
    # Compare integer and decimal tokens exactly. Python's normal equality conflates 0 with false.
    return json.loads(raw, object_pairs_hook=unique, parse_int=lambda s: ("int", s),
                      parse_float=lambda s: ("decimal", s))


def cases():
    for operation in ("aql", "statements", "expressions", "observations"):
        directory = EXAMPLES / operation
        yield operation, directory / "request.json", directory / "resource.json", None
        if operation in ("expressions", "observations"):
            target = "resource-stu3.json" if operation == "observations" else "resource.json"
            yield operation, directory / "request-stu3.json", directory / target, None
    for name in ("medicines", "measurements"):
        directory = EXAMPLES / "population" / name
        yield "populate", directory / "request.json", directory / "resource.json", directory / "review.md"
        # Same expected canonical JSON that the separate openEHR SDK and XML traversal check independently.
        yield "compose", directory / "submit.json", ROOT / "examples/data" / name / "composition.json", directory / "submission-review.md"
    folder = EXAMPLES / "population/measurements"
    yield "populate", folder / "request-aql.json", folder / "resource.json", None


class Runtime(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        temp = TemporaryDirectory()
        cls.addClassCleanup(temp.cleanup)
        cls.work = Path(temp.name)
        jars = subprocess.check_output([sys.executable, ROOT / "scripts/core.py", "classpath"],
                                       timeout=60, cwd=ROOT, text=True).strip()
        cls.java = ["java", "-Xmx256m", "-cp", str(ROOT / ".cache/core/classes") + os.pathsep + jars,
                    "org.openehr.bridge.Main"]
        schema = json.loads((ROOT / "schemas/sdc-result.schema.json").read_bytes())
        Draft202012Validator.check_schema(schema)
        cls.contract = Draft202012Validator(schema, registry=Registry(), format_checker=FormatChecker())

    def invoke(self, cmd, operation, request, *result, code=0, date=DATE):
        p = subprocess.run([*self.java, cmd, operation, request, date, *result], cwd=ROOT,
                           capture_output=True, timeout=40, stdin=subprocess.DEVNULL)
        self.assertEqual(p.returncode, code, (cmd, operation))
        self.assertTrue(not p.stderr)
        if code:
            self.assertTrue(re.fullmatch(rb'\{"status":"blocked","code":"[A-Z0-9_]{3,70}"\}', p.stdout) is not None)
            self.assertNotIn(b"MARKER", p.stdout)
        return p.stdout

    def test_golden_routes(self):
        saved = self.work / "issued.json"
        warning = json.loads((ROOT / "contracts/conversion-warning.json").read_bytes())
        message = warning["issue"][0]["details"]["text"].encode()
        for op, path, target, review in cases():
            with self.subTest(operation=op, fixture=str(path.relative_to(ROOT))):
                issued = self.invoke("sdc", op, path)
                saved.write_bytes(issued)
                envelope = json.loads(issued, object_pairs_hook=unique, parse_float=Decimal)
                errors = [e.json_path for e in self.contract.iter_errors(envelope)]
                self.assertEqual(errors, [])
                report = envelope["report"]
                self.assertEqual(report["sourceSha256"], sha256(path.read_bytes()).hexdigest())
                self.assertEqual(report["operation"], op)
                self.assertEqual(report["traceEntries"], len(envelope["trace"]))
                self.assertEqual(report["sdcVersion"], json.loads(path.read_bytes())["sdcVersion"])
                self.assertEqual(json.loads(self.invoke("sdc-verify", op, path, saved)),
                                 {"replayVerified": True, "clinicalEquivalence":"not-assessed"})
                view = self.invoke("sdc-explain", op, path, saved)
                altered = deepcopy(envelope)
                if op in ("populate", "compose"):
                    self.assertEqual(report["operationOutcome"], warning)
                    self.assertEqual(view.count(message), 1)
                    del altered["report"]["operationOutcome"]
                    if op == "compose":
                        self.assertEqual(envelope["conversion"]["operationOutcome"], warning)
                else:
                    self.assertNotIn("operationOutcome", report)
                    self.assertNotIn(message, view)
                    altered["report"]["operationOutcome"] = warning
                self.assertFalse(self.contract.is_valid(altered))
                if review:
                    self.assertTrue(view == review.read_bytes())
                self.assertIn(report["id"].encode(), view)
                exported = self.invoke("sdc-export", op, path, saved)
                self.assertEqual(sha256(exported).hexdigest(), report["targetSha256"])
                self.assertTrue(exact(exported) == exact(issued)["resource"])
                expected = exact(target.read_bytes())
                if path.name == "request-aql.json":
                    expected["authored"] = "2026-12-18T11:00:00+01:00"
                self.assertTrue(exact(exported) == expected)

    def test_replay_binds_every_field(self):
        source = EXAMPLES / "population/measurements/request.json"
        raw = self.invoke("sdc", "populate", source)
        saved = self.work / "replay.json"
        saved.write_bytes(raw)
        changed = self.work / "new.json"
        changed.write_bytes(source.read_bytes() + b" ")
        self.invoke("sdc-verify", "populate", changed, saved, code=3)
        self.invoke("sdc-export", "populate", source, saved, code=3, date="2026-12-19")
        for change in (raw + b"\n", raw.replace(b"171.20", b"171.2"), raw.replace(b"editable", b"overridden"),
                       raw.replace(b"BRIDGE_CONVERSION_REVIEW", b"REMOVED"),
                       raw.replace(b'"clinicalApproval":false', b'"clinicalApproval":true')):
            self.assertTrue(change != raw)
            saved.write_bytes(change)
            self.invoke("sdc-export", "populate", source, saved, code=3)
        self.invoke("sdc-explain", "populate", source, saved, code=3)

    def test_shape_cannot_claim_approval(self):
        data = json.loads(self.invoke("sdc", "observations", EXAMPLES / "observations/request.json"))
        for key, value in (("status","approved"), ("clinicalApproval",True), ("persisted",True),
                           ("independentValidation","passed"), ("operation","populate"), ("fhirVersion","5.0.0")):
            altered = deepcopy(data)
            altered["report"][key] = value
            self.assertFalse(self.contract.is_valid(altered))
        data["resource"]["entry"][0]["request"]["method"] = "PUT"
        self.assertFalse(self.contract.is_valid(data))

    def test_statement_problem_text(self):
        request = json.loads((EXAMPLES / "statements/request.json").read_bytes())
        problem = request["response"]["item"][1]["item"][0]["answer"][0]
        path = self.work / "synthetic-statement.json"
        # A missing problem must withhold the medication preview as well.
        for value in ("\u00a0", "\u200b", "\u202f", "\u0301", "a\u2028b", "a\u2029b", "a\u202eb"):
            with self.subTest(value=ascii(value)):
                problem["valueString"] = value
                path.write_text(json.dumps(request), encoding="ascii")
                blocked = self.invoke("sdc", "statements", path, code=3)
                self.assertEqual(json.loads(blocked), {"status": "blocked", "code": "STATEMENT_TEXT"})
        problem["valueString"] = "Synthetic e\u0301 and ø"
        path.write_text(json.dumps(request), encoding="ascii")
        result = json.loads(self.invoke("sdc", "statements", path))
        self.assertIs(result["report"]["clinicalApproval"], False)
        self.assertEqual(result["resource"]["entry"][1]["resource"]["code"], {"text": problem["valueString"]})

    def test_condition_versions_cannot_follow_validator_defaults(self):
        path = self.work / "synthetic-coding.json"
        for item, version in ((1, "2.0.1"), (2, "3.0.0")):
            with self.subTest(version=version):
                request = json.loads((EXAMPLES / "statements/request.json").read_bytes())
                coding = request["response"]["item"][1]["item"][item]["answer"][0]["valueCoding"]
                coding["version"] = version  # Same code, different definition in hl7.terminology.r4#6.2.0.
                path.write_text(json.dumps(request), encoding="ascii")
                blocked = self.invoke("sdc", "statements", path, code=3)
                self.assertEqual(json.loads(blocked), {"status": "blocked", "code": "STATEMENT_CODING"})

    def test_population_schema(self):
        context = json.loads((ROOT / "schemas/instance-context.schema.json").read_bytes())
        resources = Registry().with_resource(context["$id"], Resource.from_contents(context))
        schema = json.loads((ROOT / "schemas/sdc-population.schema.json").read_bytes())
        Draft202012Validator.check_schema(schema)
        contract = Draft202012Validator(schema, registry=resources, format_checker=FormatChecker())
        for op, path, _, _ in cases():
            if op not in ("populate", "compose"):
                continue
            data = json.loads(path.read_bytes(), parse_float=Decimal)
            self.assertTrue(contract.is_valid(data))
            population = data if op == "populate" else data["population"]
            for key, value in (("stale","keep"), ("conflict","combine"), ("fields",{}),
                               ("maxAgeHours",-1), ("maxAgeHours",8761)):
                old = population["policy"][key]
                population["policy"][key] = value
                self.assertFalse(contract.is_valid(data))
                population["policy"][key] = old
            population["launch"]["authored"] = "2026-02-29T10:10:00Z"
            self.assertFalse(contract.is_valid(data))

    def test_refusals_withhold_content(self):
        path = self.work / "PRIVATE-MARKER.json"
        valid = (EXAMPLES / "population/measurements/request.json").read_bytes()
        for data in (b'{"sdcVersion":"4.0.0","sdcVersion":"3.0.0"}', b'{"MARKER":null}', b'\xff',
                     b'{}{}', b"[" * 50 + b"]" * 50, b" " * (512 * 1024 + 1),
                     valid.replace(b"171.20", b"1.7120e2"), valid.replace(b"171.20", b"-0"),
                     valid.replace(b'cm"', b'MARKER"'), valid.replace(b"snapshot-1", b"MARKER")):
            self.assertFalse(data == valid)
            path.write_bytes(data)
            self.invoke("sdc", "populate", path, code=3)
        path.write_bytes(valid)
        for day in ("0000-01-01", "2026-02-29", "MARKER"):
            self.invoke("sdc", "populate", path, date=day, code=3)
        link = self.work / "input-link"
        link.symlink_to(path)
        self.invoke("sdc", "populate", link, code=3)
        self.invoke("sdc", "unsupported", path, code=3)


if __name__ == "__main__":
    unittest.main()
