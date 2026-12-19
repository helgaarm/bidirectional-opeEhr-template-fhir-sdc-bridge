"""Offline manifest, CLI and three-client contracts. Run from a trusted checkout."""

from copy import deepcopy
from hashlib import sha256
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

from jsonschema import Draft202012Validator

ROOT = Path(__file__).resolve().parents[2]
EX = ROOT / "examples/helsenorge"
CLIENTS = ROOT / "examples/helsenorge-clients"
PROFILE = ROOT / "profiles/helsenorge"
TOOL = [sys.executable, "-IB", "scripts/helsenorge.py"]
OPTIONS = ["--release", "4.0.1", "--mode", "extended", "--date", "2026-12-18"]
PROJECT = ["project", EX / "follow-up.json", "--mapping", EX / "translations.json", "--language", "nb"]


def call(command, **options):
    return subprocess.run(command, cwd=ROOT, capture_output=True, timeout=125, stdin=subprocess.DEVNULL, **options)


def read(path):
    return json.loads(path.read_bytes())


def generic_inspector():
    # Deliberately exclude the optional Helsenorge module from the classpath.
    jars = call([sys.executable, "scripts/core.py", "classpath"], check=True).stdout.decode().rstrip("\n")
    cp = os.pathsep.join((str(ROOT / ".cache/core/classes"), jars))
    return ["java", "-Xmx256m", "-cp", cp, "org.openehr.bridge.Main", "inspect-r4"]


class Profile(unittest.TestCase):
    def test_manifests(self):
        schema = read(ROOT / "schemas/helsenorge-translations-1.0.schema.json")
        Draft202012Validator.check_schema(schema)
        check = Draft202012Validator(schema)
        for name, source in [("translations", EX / "source.json"),
                             ("inspection-translations", ROOT / "examples/formats/generated/translated.json"),
                             ("independent/translations", EX / "independent/contact.json")]:
            doc = read(EX / (name + ".json"))
            check.validate(doc)
            self.assertEqual(doc["sourceSha256"], sha256(source.read_bytes()).hexdigest())
            for change in ({"endpoint": "https://example.invalid"}, {"status": "approved"}, {"variants": []},
                           {"sourceSha256": "X" * 64}):
                self.assertFalse(check.is_valid(doc | change))
            bad = deepcopy(doc)
            bad["variants"][0]["labels"]["/item/0/linkId"] = "n/a"
            self.assertFalse(check.is_valid(bad))

    def test_policy_chain(self):
        lock = (PROFILE / "packages.lock.json").read_bytes()
        policy = read(PROFILE / "policy.json")
        self.assertEqual(policy["packagesSha256"], sha256(lock).hexdigest())
        self.assertEqual([k for k, enabled in policy["capabilities"].items() if enabled], ["generateDraft"])
        self.assertEqual(policy["reviewLocales"], ["nb", "nn", "en"])
        self.assertEqual(policy["scope"], "helsenorge-synthetic-review-only")
        self.assertEqual(policy["version"], "1.1.0")
        self.assertEqual(policy["editorEvidence"]["referoVersions"], ["24.1.2", "26.0.14"])
        self.assertEqual(read(EX / "translations.json")["webTemplateSha256"], sha256((EX / "follow-up.json").read_bytes()).hexdigest())

    def test_generic_r4_keeps_norwegian_forms_independent(self):
        inspect = generic_inspector()
        for lang in ("nb", "nn"):
            source = EX / lang / "questionnaire.json"
            result = call([*inspect, source], check=True)
            model = json.loads(result.stdout)["model"]
            self.assertEqual(model["metadata"]["language"], lang)
            self.assertEqual(model["sources"][0]["sha256"], sha256(source.read_bytes()).hexdigest())
            self.assertNotIn("maxLength", model["form"]["items"][-1])
            for token in (b"helsenorge", b"structor", b"refero", b"authoring_", b"sdf_"):
                self.assertNotIn(token, result.stdout.lower())

    def test_skjema_routes_require_explicit_helsenorge_review(self):
        inspect = generic_inspector()
        tasks = EX / "tasks"
        for name in ("blankett-nummer", "skjema-id", "attached"):
            with self.subTest(name=name):
                rejected = call([*inspect, tasks / (name + ".json")])
                self.assertEqual((rejected.returncode, rejected.stdout), (2, b""))

        # The same identifier on a standalone Questionnaire is metadata, never Task.focus.
        source = tasks / "skjema-id.json"
        identifier = read(source)["focus"]["identifier"]
        form = read(tasks / "attached.json")["entry"][2]["resource"]
        with TemporaryDirectory() as work:
            path = Path(work) / "skjema.json"
            path.write_text(json.dumps(form | {"identifier": [identifier]}))
            result = json.loads(call([*inspect, path], check=True).stdout)
            self.assertEqual(result["model"]["metadata"]["language"], "nn")
            envelope = next(c for c in result["model"]["constructs"] if c["id"] == "q-envelope")
            self.assertEqual(json.loads(envelope["payload"])["identifier"], [identifier])
            self.assertNotIn("task", result)
            self.assertNotIn("policy", result)
            self.assertFalse(any(i["code"].startswith("TASK_") for i in result["issues"]))

        review = json.loads(call([*TOOL, "task", source, *OPTIONS], check=True).stdout)
        self.assertEqual(review["task"]["route"], "skjema-id")
        self.assertIn("TASK_CATALOGUE_UNRESOLVED", {i["code"] for i in review["issues"]})
        self.assertFalse(review["profileAsserted"] or review["policy"]["capabilities"]["submit"])

    def test_structor_replay(self):
        cases = EX / "authoring"
        source, edited = cases / "short-input.json", cases / "short-output.json"
        run = [*TOOL, "authoring", source, "--re-export", edited, *OPTIONS]
        before = read(source)
        self.assertEqual([e["resource"] for e in before["entry"]],
                         [read(EX / tag / "questionnaire.json") for tag in ("nb", "nn", "en")])
        result = call(run)
        self.assertEqual(result.returncode, 2)
        report = json.loads(result.stdout)
        self.assertEqual(report["sourceSha256"], sha256(source.read_bytes()).hexdigest())
        self.assertEqual(report["reExportSha256"], sha256(edited.read_bytes()).hexdigest())
        self.assertEqual(report["status"], "blocked")
        self.assertNotIn("questionnaire", report)
        self.assertEqual([i["code"] for i in report["issues"]].count("AUTHORING_VARIANT_MISSING"), 2)
        self.assertFalse(report["productionReady"] or report["profileAsserted"])
        with TemporaryDirectory() as work:
            saved = Path(work) / "report.json"
            saved.write_bytes(result.stdout)
            replay = call([*run, "--verify", saved, "--output", "markdown"])
            self.assertEqual(replay.returncode, 2)
            self.assertIn(b"AUTHORING_SECURITY_CHANGED", replay.stdout)
            self.assertNotIn(b"example.org", replay.stdout)
            changed = Path(work) / "edited.json"
            changed.write_bytes(edited.read_bytes() + b"\n")
            failure = call([*TOOL, "authoring", source, "--re-export", changed, *OPTIONS, "--verify", saved])
            self.assertEqual((failure.returncode, failure.stdout, failure.stderr), (3, b"", b"HN_REPLAY\n"))
        for args in ([*TOOL, "authoring", source, *OPTIONS], [*run, "--re-export", edited],
                     [*run, "--output", "questionnaire"], [*run, "--response", edited]):
            rejected = call(args)
            self.assertEqual((rejected.returncode, rejected.stdout), (3, b""))

    def test_follow_up_route(self):
        # Construct a separate local case. The checked-in Task refers to a workshop form.
        bundle = read(EX / "tasks/attached.json")
        task, *variants = bundle["entry"]
        self.assertEqual([e["resource"]["language"] for e in variants], ["nb", "nn", "en"])
        for item in variants:
            q = read(EX / item["resource"]["language"] / "questionnaire.json")
            item.update(resource=q, fullUrl="urn:uuid:" + q["id"])
        resource = task["resource"]
        resource.update(code={"text": "Synthetic follow-up"}, description="Try the follow-up form.")
        with TemporaryDirectory() as work:
            path = Path(work) / "sample.json"
            command = [*TOOL, "task", path, *OPTIONS]
            path.write_text(json.dumps(bundle))
            stale = call(command)
            self.assertEqual(stale.returncode, 2)
            self.assertNotIn("focusPointer", json.loads(stale.stdout)["task"])
            resource["focus"]["identifier"]["value"] = variants[1]["fullUrl"]
            path.write_text(json.dumps(bundle))
            resolved = json.loads(call(command, check=True).stdout)["task"]
            self.assertEqual(resolved["focusPointer"], "/entry/2/resource")
            self.assertEqual(resolved["status"], "review")

    def test_cli_replay(self):
        with TemporaryDirectory() as work:
            saved = Path(work) / "review.json"
            result = call([*TOOL, *PROJECT, *OPTIONS], check=True)
            self.assertEqual(json.loads(result.stdout)["status"], "review")
            saved.write_bytes(result.stdout)
            command = [*TOOL, *PROJECT, *OPTIONS, "--verify", saved, "--output", "questionnaire"]
            self.assertEqual(call(command, check=True).stdout, (EX / "nb/questionnaire.json").read_bytes())
            saved.write_bytes(result.stdout + b"\n")
            failure = call(command)
            self.assertEqual((failure.returncode, failure.stdout, failure.stderr), (3, b"", b"HN_REPLAY\n"))
            blocked = call([*TOOL, *PROJECT, *[("strict" if v == "extended" else v) for v in OPTIONS]])
            self.assertEqual(blocked.returncode, 2)
            self.assertNotIn("questionnaire", json.loads(blocked.stdout))

    def test_cli_guards(self):
        for bad in (["--language", "nn"], ["--response", "DO-NOT-ECHO"], ["--output", "xml"]):
            result = call([*TOOL, *PROJECT, *OPTIONS, *bad])
            self.assertEqual((result.returncode, result.stdout, result.stderr),
                             (3, b"", b"HN_ARGUMENTS (see --help)\n"))
        task = call([*TOOL, "task", EX / "tasks/attached.json", *OPTIONS, "--output", "markdown"], check=True)
        self.assertIn(b"TASK_VARIANTS_UNVERIFIED", task.stdout)
        self.assertNotIn(b"example.org", task.stdout)

    def test_pair_clients(self):
        cp = call([sys.executable, "scripts/core.py", "classpath"], check=True).stdout.decode().rstrip("\n")
        with TemporaryDirectory() as directory:
            work = Path(directory)
            cp = os.pathsep.join((directory, str(ROOT / ".cache/core/classes"), cp))
            call(["java", "-m", "jdk.compiler/com.sun.tools.javac.Main", "-proc:none", "-encoding", "UTF-8",
                  "-cp", cp, "-d", work, *sorted((PROFILE / "src").glob("*.java")), CLIENTS / "CheckPair.java"],
                 check=True)
            call(["dotnet", "build", CLIENTS / "dotnet/CheckPair.csproj", "--artifacts-path", work / "dotnet",
                  f"-p:RestoreSources={work}", "-p:NuGetAudit=false", "--nologo"], check=True)
            clients = (["java", "-Xmx256m", "-cp", cp, "CheckPair"], ["node", CLIENTS / "check-pair.mjs"],
                       ["dotnet", work / "dotnet/bin/CheckPair/debug/CheckPair.dll"])
            for tag in ("nb", "nn", "en"):
                q, qr = EX / tag / "questionnaire.json", EX / tag / "response.json"
                baseline = call([*clients[0], q, qr], check=True).stdout
                report = json.loads(baseline)
                self.assertEqual(report["responseSha256"], sha256(qr.read_bytes()).hexdigest())
                self.assertEqual(report["responseCheck"]["answerCount"], 1)
                self.assertNotIn(b"valueBoolean", baseline)
                for client in clients[1:]:
                    self.assertEqual(call([*client, q, qr], check=True).stdout, baseline)
            for client in clients:
                result = call([*client, EX / "nb/questionnaire.json", EX / "nn/response.json"])
                self.assertEqual((result.returncode, result.stdout, result.stderr), (1, b"", b"Pair refused.\n"))


if __name__ == "__main__":
    unittest.main()
