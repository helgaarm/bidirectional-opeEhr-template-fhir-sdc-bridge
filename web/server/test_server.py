"""Exercise the real loopback HTTP and pipe boundaries in a private build directory."""
from contextlib import redirect_stderr, redirect_stdout
from hashlib import sha256
from http.client import HTTPConnection
import io
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
from tempfile import TemporaryDirectory
import threading
import unittest
from unittest.mock import patch

if __package__:
    from . import serve
else:
    import serve


def example(name):
    return (serve.ROOT / name).read_bytes().decode("utf-8")


NOTICE = json.loads(example("contracts/conversion-warning.json"))


def conversion(fmt="wt", path="examples/conversion/measurements.json", release="4.0.1"):
    return dict(op="convert", format=fmt, source=example(path), mode="extended",
                date="2026-12-18", release=release)


class WorkbenchTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        folder = TemporaryDirectory()
        cls.addClassCleanup(folder.cleanup)
        cls.work = Path(folder.name)
        cls.worker = serve.compile_worker(cls.work, tests=True)
        dist = cls.work / "dist"
        assets = dist / "assets"
        assets.mkdir(parents=True)
        (dist / "index.html").write_bytes(b"<!doctype html>")
        (assets / "index-test.js").write_bytes(b'"use strict"')
        (assets / "test.woff2").write_bytes(b"test")
        (assets / "index-test.js.map").write_bytes(b"unpublished")
        cls.server = serve.Server(0, serve.public_files(dist), cls.worker)
        cls.addClassCleanup(cls.server.server_close)
        cls.thread = threading.Thread(target=cls.server.serve_forever, args=(0.05,))
        cls.thread.start()
        cls.addClassCleanup(cls.thread.join)
        cls.addClassCleanup(cls.server.shutdown)

    def request(self, path="/api/v1/run", method="POST", body=b"{}", omit=(), extra=()):
        host = self.server.authority
        headers = [("Host", host)]
        if method == "POST":
            headers += [("Origin", "http://" + host), ("Content-Length", str(len(body))),
                        ("X-Bridge-Request", "1"), ("Content-Type", "application/json")]
        client = HTTPConnection(*self.server.server_address, timeout=195)
        try:
            client.putrequest(method, path, skip_host=True, skip_accept_encoding=True)
            for name, value in headers:
                if name not in omit:
                    client.putheader(name, value)
            for name, value in extra:
                client.putheader(name, value)
            client.endheaders(body if method == "POST" else None)
            response = client.getresponse()
            data = response.read()
            self.assertNotIn("Access-Control-Allow-Origin", response.headers)
            self.assertEqual(response.headers["Cache-Control"], "no-store")
            self.assertEqual(response.headers["X-Content-Type-Options"], "nosniff")
            self.assertEqual(response.headers["Cross-Origin-Resource-Policy"], "same-origin")
            self.assertEqual(response.headers["Referrer-Policy"], "same-origin")
            self.assertIn("script-src 'self';", response.headers["Content-Security-Policy"])
            self.assertIn("frame-ancestors 'none'", response.headers["Content-Security-Policy"])
            if response.status >= 400:
                self.assertRegex(data, rb'^\{"error":"[A-Z0-9_]+"\}$')
            return response.status, data, response.headers["Content-Type"]
        finally:
            client.close()

    def post(self, obj, status=200):
        actual, data, mime = self.request(body=serve.encode(obj))
        self.assertEqual(actual, status)
        self.assertEqual(mime, serve.JSON)
        return json.loads(data)

    def mapping(self, operation, source):
        reply = self.post(dict(op=operation, source=source if isinstance(source, str) else serve.encode(source).decode()))
        result = json.loads(reply["result"])
        self.assertEqual(result["report"]["operationOutcome"], NOTICE)
        self.assertIs(result["report"]["clinicalApproval"], False)
        return reply, result

    @staticmethod
    def mapping_request(direction="forward", name="measurements"):
        return dict(schemaVersion="1.0.0", workspace=example(f"examples/workbench-mapping/{name}-package.json"),
                    routeId=direction, direction=direction, date="2026-12-18", mode="synthetic-only")

    def test_mapping_routes_and_native_execution(self):
        request = self.mapping_request()
        reply, inspected = self.mapping("mapping-inspect", request["workspace"])
        self.assertEqual(inspected["report"]["status"], "review")
        self.assertEqual({row["direction"] for row in inspected["routes"]}, {"forward", "reverse"})
        self.assertEqual(reply["target"], "")
        context = example("examples/data/measurements/context.json")
        for direction, native in (("forward", "composition"), ("reverse", "response")):
            with self.subTest(direction=direction):
                request = self.mapping_request(direction)
                _, planned = self.mapping("mapping-plan", request)
                self.assertEqual(planned["report"]["status"], "review")
                raw = example(f"examples/data/measurements/{native}.json")
                reply, result = self.mapping("mapping-run", dict(request, plan=planned["plan"], input=raw, context=context))
                self.assertEqual(result["report"]["status"], "review")
                self.assertEqual(result["targetSha256"], sha256(reply["target"].encode()).hexdigest())
                target = json.loads(reply["target"])
                self.assertEqual(target.get("resourceType") if direction == "forward" else target.get("_type"),
                                 "QuestionnaireResponse" if direction == "forward" else "COMPOSITION")
                self.assertEqual(result["targetKind"], "native")

    def test_mapping_direction_plan_and_context_are_enforced(self):
        request = self.mapping_request()
        _, planned = self.mapping("mapping-plan", request)
        invocation = dict(request, plan=planned["plan"], input=example("examples/data/measurements/composition.json"),
                          context=example("examples/data/measurements/context.json"))
        for change in ({"plan": planned["plan"] + " "}, {"context": "{}"},
                       {"direction": "reverse"}, {"date": "2026-12-19"}):
            with self.subTest(fields=list(change)):
                reply, refused = self.mapping("mapping-run", invocation | change)
                self.assertEqual(refused["report"]["status"], "blocked")
                self.assertEqual(reply["target"], "")
                self.assertNotIn("outputs", refused)

        workspace = json.loads(request["workspace"])
        document = next(doc for doc in workspace["documents"] if doc["id"] == workspace["revisionRef"]["id"])
        revision = json.loads(document["content"])
        revision["requestedDirections"] = ["forward"]
        revision["routes"] = [route for route in revision["routes"] if route["direction"] == "forward"]
        revision["routes"][0].pop("pairedRouteId", None)
        document["content"] = serve.encode(revision).decode()
        document["sha256"] = sha256(document["content"].encode()).hexdigest()
        workspace["revisionRef"]["sha256"] = document["sha256"]
        reply, refused = self.mapping("mapping-plan", self.mapping_request("reverse") | {"workspace": serve.encode(workspace).decode()})
        self.assertEqual(refused["report"]["status"], "blocked")
        self.assertEqual(reply["target"], "")
        self.assertNotIn("plan", refused)

    def test_mapping_actual_target_roundtrip_and_batch_export(self):
        request = self.mapping_request()
        _, forward = self.mapping("mapping-plan", request)
        _, reverse = self.mapping("mapping-plan", self.mapping_request("reverse"))
        context = example("examples/data/measurements/context.json")
        _, result = self.mapping("mapping-roundtrip", dict(request, plan=forward["plan"], returnPlan=reverse["plan"],
                                input=example("examples/data/measurements/composition.json"),
                                context=context, returnContext=context))
        self.assertEqual(result["report"]["status"], "review")
        self.assertEqual(result["comparison"]["status"], "passed")

        request = self.mapping_request(name="batch")
        _, planned = self.mapping("mapping-plan", request)
        inputs = [dict(inputId=name, eventId="event-1", alias=alias,
                       input=example(f"examples/data/{name}/composition.json"),
                       context=example(f"examples/data/{name}/context.json"))
                  for name, alias in (("measurements", "tp"), ("medicines", "tp2"))]
        reply, result = self.mapping("mapping-run", dict(request, plan=planned["plan"], inputs=inputs))
        self.assertEqual(result["report"]["status"], "review")
        self.assertEqual(result["targetKind"], "mapping-package")
        self.assertEqual(result["targetSha256"], sha256(reply["target"].encode()).hexdigest())
        outputs = json.loads(reply["target"])["outputs"]
        self.assertEqual(len(outputs), 2)
        self.assertEqual(len({output["outputId"] for output in outputs}), 2)
        locks = {output["outputId"]: output for output in result["outputs"]}
        for output in outputs:
            self.assertEqual(output["sha256"], sha256(output["content"].encode()).hexdigest())
            self.assertEqual(output["sha256"], locks[output["outputId"]]["sha256"])
            self.assertEqual(json.loads(output["content"])["resourceType"], "QuestionnaireResponse")
        for incomplete in (inputs[:1], [inputs[0], inputs[1] | {"eventId": "other-event"}]):
            reply, refused = self.mapping("mapping-run", dict(request, plan=planned["plan"], inputs=incomplete))
            self.assertEqual(refused["report"]["status"], "blocked")
            self.assertEqual(reply["target"], "")
            self.assertNotIn("outputs", refused)
        inputs[1]["context"] = inputs[1]["context"].replace("Patient/synthetic-1", "Patient/synthetic-other")
        reply, refused = self.mapping("mapping-run", dict(request, plan=planned["plan"], inputs=inputs))
        self.assertEqual(refused["report"]["status"], "blocked")
        self.assertEqual(reply["target"], "")
        self.assertNotIn("outputs", refused)
        for receipt in refused.get("receipts", []):
            self.assertNotIn("resource", json.loads(receipt["report"]))

    def test_mapping_closed_transport_and_redacted_refusal(self):
        self.assertEqual(self.post(dict(op="mapping-inspect", source="{}", endpoint="NO-ECHO"), 422),
                         {"error": "WORKBENCH_INVALID_REQUEST"})
        for op in ("mapping-inspect", "mapping-plan", "mapping-run", "mapping-roundtrip", "mapping-observe"):
            reply, result = self.mapping(op, '{"NO-ECHO":}')
            self.assertEqual(result["report"]["status"], "blocked")
            self.assertEqual(reply["target"], "")
            self.assertNotIn("NO-ECHO", reply["result"] + reply["explanation"])

    def test_family_choices_only(self):
        source = example("examples/family-interview/choices.json")
        with redirect_stdout(io.StringIO()) as out, redirect_stderr(io.StringIO()) as err:
            reply = self.post(dict(op="family", source=source))
            result = json.loads(reply["result"])
            self.assertEqual(result["request"], json.loads(source))
            self.assertEqual(result["report"]["operationOutcome"], NOTICE)
            self.assertIs(result["clinicalApproval"], False)
            self.assertEqual(result["composition"]["_type"], "COMPOSITION")
            self.assertEqual(result["response"]["status"], "in-progress")
            self.assertEqual((reply["target"], reply["explanation"]), ("", ""))
            bad = source.replace("withheld", "synthetic-secret")
            self.assertEqual(self.post(dict(op="family", source=bad), 422), {"error": "INTERVIEW_REQUEST"})
            self.assertEqual(self.post(dict(op="family", source=source, execution="{}"), 422),
                             {"error": "WORKBENCH_INVALID_REQUEST"})
        self.assertEqual(out.getvalue() + err.getvalue(), "")

    def test_private_java_suite(self):
        tests = [*self.worker[:-1], "org.openehr.bridge.WorkbenchTests"]
        code, result = serve.invoke(tests, b"", serve.ROOT, serve.environment(self.work), 90)
        self.assertEqual(code, 0)
        self.assertTrue(result.startswith(b"Workbench worker checks passed"))

    def test_helsenorge_separate_review_and_identity(self):
        request = dict(op="helsenorge", release="4.0.1", mode="extended", date="2026-12-18",
                       action="project", language="nn", source=example("examples/helsenorge/follow-up.json"),
                       mapping=example("examples/helsenorge/translations.json"))
        out = self.post(request)
        self.assertEqual(out["target"], example("examples/helsenorge/nn/questionnaire.json"))
        self.assertIn("BILINGUAL_REVIEW_REQUIRED", out["explanation"])
        report = json.loads(out["result"])
        self.assertEqual(report["operationOutcome"], NOTICE)
        self.assertEqual(report["projection"]["operationOutcome"], NOTICE)
        self.assertEqual(report["targetSha256"], sha256(out["target"].encode()).hexdigest())
        for changes in ({"release": "5.0.0"}, {"language": " "}, {"response": "NO-ECHO"},
                        {"endpoint": "https://example.invalid"}, {"action": "submit"}):
            self.assertNotIn("NO-ECHO", self.post(request | changes, 422)["error"])
        for changes in ({"mode": "strict"}, {"source": request["source"] + " "}, {"language": "nb-NO"}):
            blocked = self.post(request | changes)
            self.assertEqual(blocked["target"], "")
            self.assertEqual(json.loads(blocked["result"])["status"], "blocked")
            self.assertEqual(json.loads(blocked["result"])["operationOutcome"], NOTICE)
        response = dict(op="helsenorge", release="4.0.1", mode="extended", date="2026-12-18",
                        action="response", source=out["target"], response=example("examples/helsenorge/nn/response.json"))
        result = self.post(response)
        self.assertEqual(json.loads(result["result"])["responseCheck"]["answerCount"], 1)
        self.assertNotIn("operationOutcome", json.loads(result["result"]))
        self.assertEqual(result["target"], "")
        self.assertNotIn("valueBoolean", result["result"] + result["explanation"])

    def test_helsenorge_authoring_pair_and_redaction(self):
        request = dict(op="helsenorge", action="authoring", release="4.0.1", mode="extended", date="2026-12-18",
                       source=example("examples/helsenorge/authoring/short-input.json"))
        exported = example("examples/helsenorge/authoring/short-output.json")
        pair = dict(request, reExport=exported)
        self.assertEqual(self.post(request, 422)["error"], "HN_REQUEST")
        for changes in ({"action": "task"}, {"action": "inspect"}, {"release": "4.3.0"},
                        {"response": "NO-ECHO"}, {"language": "nb"}, {"mapping": "NO-ECHO"}):
            self.assertEqual(self.post(pair | changes, 422)["error"], "HN_REQUEST")
        for field in ("source", "reExport"):
            for value in ("", "ø" * (128 * 1024 + 1)):
                self.assertEqual(self.post(pair | {field: value}, 422)["error"], "INPUT_LIMIT")
        for edited in (exported, '{"NO-ECHO":}'):
            result = self.post(dict(request, reExport=edited))
            self.assertEqual(result["target"], "")
            report = json.loads(result["result"])
            self.assertEqual(report["status"], "blocked")
            self.assertNotIn("questionnaire", report)
            self.assertNotIn("NO-ECHO", result["result"] + result["explanation"])
            for field, data in (("source", request["source"]), ("reExport", edited)):
                digest = sha256(data.encode()).hexdigest()
                self.assertEqual(report[field + "Sha256"], digest)
                self.assertIn(digest, result["explanation"])

    def test_snapshot_routes(self):
        self.assertEqual(self.server.server_address[0], "127.0.0.1")
        self.assertEqual(self.request("/", "GET")[:2], (200, b"<!doctype html>"))
        self.assertEqual(self.request("/assets/test.woff2", "GET"), (200, b"test", "font/woff2"))
        self.assertEqual(self.request("/assets/index-test.js", "GET")[0], 200)
        self.assertEqual(self.request("/api/v1/health", "GET")[:2], (200, b'{"formats":false}'))
        for key, name in json.loads((serve.HERE / "examples.json").read_bytes()).items():
            status, body, mime = self.request("/api/v1/examples/" + key, "GET")
            self.assertEqual(status, 200)
            self.assertEqual(mime, "text/plain; charset=utf-8")
            self.assertTrue(body == (serve.ROOT / name).read_bytes())
        for path in ("/.git/config", "/assets/index-test.js.map", "/../AGENTS.md", "/server/serve.py",
                     "/api/v1/examples/../examples/catalog", "/api/v1/examples/%63atalog",
                     "/api/v1/examples/catalog?file=other", "/api/v1/run", "/assets/", "/index.html?x"):
            self.assertEqual(self.request(path, "GET")[0], 404)
        self.assertEqual(self.request("//api/v1/health", "GET")[0], 400)
        self.assertEqual(self.request("/api/v1/health")[0], 404)
        self.assertEqual(self.request(method="OPTIONS")[0], 405)
        link = self.work / "dist/assets/link.js"
        link.symlink_to(serve.HERE / "serve.py")
        with self.assertRaises(ValueError):
            serve.public_files(self.work / "dist")

    def test_request_headers(self):
        for name in ("Host", "Origin", "X-Bridge-Request", "Content-Type", "Content-Length"):
            with self.subTest(name=name):
                self.assertIn(self.request(omit=[name])[0], [403, 411, 415])
                self.assertIn(self.request(extra=[(name, "other")])[0], [400, 403, 415])
        for name, value in (("Host", "localhost"), ("Origin", "null"), ("Origin", "https://example.org"),
                            ("Sec-Fetch-Site", "cross-site"), ("X-Bridge-Request", "true")):
            self.assertEqual(self.request(omit=[name], extra=[(name, value)])[0], 403)
        self.assertEqual(self.request("/", "GET", extra=[("Origin", "http://example.org")])[0], 403)
        self.assertEqual(self.request(omit=["Content-Type"], extra=[("Content-Type", "text/plain")])[0], 415)
        for name, value in (("Transfer-Encoding", "chunked"), ("Content-Encoding", "gzip"),
                            ("Expect", "100-continue"), ("Content-Length", "-1"), ("Content-Length", "0")):
            self.assertEqual(self.request(omit=[name], extra=[(name, value)])[0], 400)
        too_big = [("Content-Length", str(serve.LIMIT + 1))]
        self.assertEqual(self.request(omit=["Content-Length"], extra=too_big)[0], 413)

    def test_closed_requests_and_redaction(self):
        log = io.StringIO()
        with redirect_stderr(log), redirect_stdout(log):
            self.assertEqual(self.request("/synthetic-secret", "GET")[0], 404)
            for raw in (b"\xff", b'{"op":"inspect","op":"synthetic-secret"}', b'{"op":"inspect"} {}',
                        b'{"op":NaN}', b'{"op":"inspect","templates":[' + b'[],' * 20000 + b'[]]}'):
                self.assertEqual(self.request(body=raw)[0], 400)
            invalid = dict(conversion(), source="synthetic-secret")
            self.assertEqual(self.post(invalid, 422), {"error": "INVALID_JSON"})
            self.assertEqual(self.post(dict(invalid, path="synthetic-secret"), 422),
                             {"error": "WORKBENCH_INVALID_REQUEST"})
            with patch.object(serve, "invoke", return_value=(3, b"synthetic-secret")):
                self.assertEqual(self.post(invalid, 500), {"error": "WORKER_FAILED"})
            with patch.object(serve, "invoke", side_effect=subprocess.TimeoutExpired("synthetic-secret", 1)):
                self.assertEqual(self.post(invalid, 504), {"error": "TIMEOUT"})
        self.assertEqual(log.getvalue(), "")

    def test_timeout_worker_slot_and_environment(self):
        with self.server.slot:
            self.assertEqual(self.post(conversion(), 503), {"error": "BUSY"})
            self.assertEqual(self.request("/api/v1/health", "GET")[0], 200)
        with patch.dict(os.environ, {"SYNTHETIC_SECRET": "private", "JDK_JAVA_OPTIONS": "-invalid"}):
            env = serve.environment(self.work)
            self.assertEqual(set(env), {"PATH", "HOME", "TMPDIR", "LANG"})
            with self.assertRaises(subprocess.TimeoutExpired):
                serve.invoke([sys.executable, "-IB", "-c", "import time; time.sleep(10)"],
                             b"", self.work, env, 0.2)

    def test_full_duplex_worker_at_exact_reply_limit(self):
        # Force the parent to drain stdout before it can finish writing stdin.
        program = """
import sys
sys.stdout.buffer.write(b'a' * int(sys.argv[1]))
sys.stdout.buffer.flush()
sys.stdout.buffer.write(sys.stdin.buffer.read())
"""
        data = bytes(range(256)) * 4096
        prefix = serve.LIMIT - len(data)
        code, out = serve.invoke([sys.executable, "-IB", "-c", program, str(prefix)],
                                 data, self.work, serve.environment(self.work), 10)
        self.assertEqual(code, 0)
        self.assertEqual(len(out), serve.LIMIT)
        self.assertTrue(out == b"a" * prefix + data)

    def test_worker_overflow_and_timeout_reap_and_redact(self):
        # The overflow worker sends one extra byte then holds stdout open. The
        # timeout worker closes stdout early. Neither should expose partial output.
        program = """
import os, sys, time
from pathlib import Path
data = sys.stdin.buffer.read()
Path(sys.argv[1]).write_text(str(os.getpid()))
if os.getpgrp() != os.getpid() or not os.path.samestat(os.fstat(2), os.stat(os.devnull)):
    raise SystemExit(1)
Path(os.environ['TMPDIR'], 'test-input').write_bytes(data)
sys.stderr.buffer.write(data)
sys.stderr.buffer.flush()
sys.stdout.buffer.write(data)
if sys.argv[2] == 'overflow':
    sys.stdout.buffer.write(b'x' * (int(sys.argv[3]) + 1 - len(data)))
sys.stdout.buffer.flush()
if sys.argv[2] == 'timeout':
    os.close(1)
time.sleep(15)
"""
        invoke = serve.invoke
        folders = []

        def short_run(argv, data, cwd, env, timeout):
            folders.append(Path(env["TMPDIR"]))
            return invoke(argv, data, cwd, env, 2)

        for mode, status, error in (("overflow", 500, "WORKER_FAILED"), ("timeout", 504, "TIMEOUT")):
            with self.subTest(mode=mode):
                pid_file = self.work / (mode + ".pid")
                worker = [sys.executable, "-IB", "-c", program, pid_file, mode, str(serve.LIMIT)]
                log = io.StringIO()
                with patch.object(self.server, "worker", worker), patch.object(serve, "invoke", short_run), \
                     patch.object(os, "killpg", wraps=os.killpg) as stop, redirect_stdout(log), redirect_stderr(log):
                    self.assertEqual(self.post(dict(op="inspect", source="synthetic-secret"), status),
                                     {"error": error})
                self.assertEqual(log.getvalue(), "")
                pid = int(pid_file.read_text())
                stop.assert_called_once_with(pid, signal.SIGKILL)
                with self.assertRaises(ChildProcessError):
                    os.waitpid(pid, os.WNOHANG)
                self.assertFalse(folders[-1].exists())
                self.assertTrue(self.server.slot.acquire(False))
                self.server.slot.release()

    def test_conversion_preserves_raw_output_and_blocked_report(self):
        result = self.post(conversion())
        self.assertTrue(result["result"] == example("examples/conversion/generated-measurements.json"))
        self.assertEqual(json.loads(result["target"])["resourceType"], "Questionnaire")
        self.assertTrue(result["explanation"])
        blocked = self.post(dict(conversion(), mode="strict"))
        self.assertEqual(json.loads(blocked["result"])["report"]["status"], "blocked")
        self.assertEqual(json.loads(blocked["result"])["report"]["operationOutcome"], NOTICE)
        self.assertEqual(blocked["target"], "")

    def test_format_guard(self):
        req = conversion("adl2", "formats/adl/inspection.adls")
        self.assertEqual(self.post(req, 422), {"error": "FORMATS_DISABLED"})
        with patch.object(self.server, "formats", True), patch.object(serve, "invoke") as invoke:
            self.assertEqual(self.request("/api/v1/health", "GET")[:2], (200, b'{"formats":true}'))
            for extra in (dict(dependency="x"), dict(language="@file"), dict(op="inspect"), dict(fetch="true"),
                          dict(date="2026-02-29"), dict(source="ø" * (serve.MIB // 2 + 1))):
                self.assertEqual(self.post(dict(req, **extra), 400), {"error": "INVALID_REQUEST"})
            invoke.assert_not_called()

    def test_archetype_guard(self):
        req = dict(op="archetype", source="{}", result="{}")
        self.assertEqual(self.post(req, 422), {"error": "FORMATS_DISABLED"})
        with patch.object(self.server, "formats", True), patch.object(serve, "invoke") as invoke:
            for extra in (dict(source=""), dict(result=""), dict(result=[]), dict(path="example"),
                          dict(release="4.0.1"), dict(source="ø" * (128 * 1024 + 1)),
                          dict(result=" " * (serve.MIB + 1))):
                self.assertEqual(self.post(dict(req, **extra), 400), {"error": "INVALID_REQUEST"})
            invoke.assert_not_called()
            invoke.return_value = (0, b"synthetic diagnostic")
            self.assertEqual(self.post(req, 500), {"error": "WORKER_FAILED"})

    @unittest.skipUnless(os.getenv("BRIDGE_TEST_FORMATS") == "1", "optional Archie export")
    def test_archetype_replay(self):
        intake = dict(op="archetype", source=example("examples/reverse/inputs/medication-intake.json"),
                      result=example("examples/reverse/generated-intake.json"))
        constrained = dict(op="archetype", source=example("examples/reverse/inputs/intake-constraints.json"),
                           result=example("examples/reverse/generated-complex.json"))
        with patch.object(self.server, "formats", True):
            for req, stem in ((intake, "intake"), (constrained, "complex")):
                reply = self.post(req)
                self.assertTrue(reply == dict(target=example(f"validation/archetype/{stem}.adls"),
                                              result="", explanation=""))
            for bad in (dict(intake, result="{"), dict(intake, source=intake["source"] + "\n"),
                        dict(constrained, result=example("examples/reverse/generated-strict.json")),
                        dict(op="archetype", source=example("examples/formats/fhir/intake-r5.json"),
                             result=example("examples/formats/fhir/generated-intake-r5.json"))):
                self.assertEqual(self.post(bad, 422), {"error": "ARCHETYPE_REFUSED"})

    @unittest.skipUnless(os.getenv("BRIDGE_TEST_FORMATS") == "1", "optional offline readers")
    def test_optional_offline_readers(self):
        with patch.object(self.server, "formats", True):
            xml = json.loads(example("examples/reverse/generated-intake.json"))["opt"]["xml"]
            for fmt, raw in (("opt14", xml), ("adl14", example("formats/adl/inspection.adl")),
                             ("adl2", example("formats/adl/inspection.adls")),
                             ("opt2", example("formats/adl/inspection.opt"))):
                with self.subTest(fmt=fmt):
                    reply = self.post(dict(conversion(fmt), source=raw))
                    report = json.loads(reply["result"])["report"]
                    self.assertEqual(report["status"], "review")
                    self.assertEqual(report["operationOutcome"], NOTICE)
                    self.assertEqual(report["source"]["sha256"], sha256(raw.encode()).hexdigest())
                    self.assertEqual(report["target"]["sha256"], sha256(reply["target"].encode()).hexdigest())
            req = conversion("oet", "formats/oet/inspection.oet", "4.3.0")
            bound = self.post(dict(req, dependency=example("formats/adl/inspection.adl")))
            self.assertTrue(bound["result"] == example("examples/formats/inspection-result.json"))
            self.assertTrue(bound["target"] == example("examples/formats/generated/bound.json"))
            unbound = self.post(req)
            self.assertEqual(json.loads(unbound["result"])["report"]["status"], "blocked")
            self.assertEqual(json.loads(unbound["result"])["report"]["operationOutcome"], NOTICE)
            self.assertEqual(unbound["target"], "")
            self.assertEqual(self.post(dict(req, source="<!DOCTYPE test><test/>"), 422),
                             {"error": "FORMAT_REFUSED"})


if __name__ == "__main__":
    unittest.main()
