"""Run offline on synthetic inputs after scripts/core.py build. No dependency acquisition."""
from contextlib import redirect_stderr, redirect_stdout
import io
import json
import os
from pathlib import Path
import runpy
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from lxml import etree

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
CORE = ROOT / "scripts/core.py"
MAIN = "org.openehr.bridge.BoundaryChecks"
MARKER = "SYNTHETIC_PRIVATE"


class JavaBoundary(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        temp = TemporaryDirectory()
        cls.addClassCleanup(temp.cleanup)
        work = Path(temp.name)
        classes = ROOT / ".cache/core/classes"
        if not (classes / "org/openehr/bridge/Main.class").is_file():
            raise RuntimeError("Build the Java core first")
        jars = subprocess.check_output([sys.executable, "-IB", CORE, "classpath"],
                                       cwd=ROOT, text=True, timeout=45).strip()
        cls.options = dict(cwd=ROOT, stdin=subprocess.DEVNULL, timeout=60, umask=0o077,
                           env={"PATH": os.environ["PATH"], "LANG": "C.UTF-8", "HOME": temp.name, "TMPDIR": temp.name})
        cls.java = ["java", "-XX:-UsePerfData", "-Xmx256m", f"-Duser.home={work}", f"-Djava.io.tmpdir={work}"]
        cls.cp = os.pathsep.join((temp.name, str(classes), jars))
        subprocess.run([*cls.java, "-m", "jdk.compiler/com.sun.tools.javac.Main", "-proc:none",
                        "-encoding", "UTF-8", "-cp", cls.cp, "-d", work, HERE / "BoundaryChecks.java"],
                       check=True, **cls.options)
        provider = work / "META-INF/services/java.net.spi.InetAddressResolverProvider"
        provider.parent.mkdir(parents=True)
        provider.write_text(MAIN + "$Names\n", encoding="ascii")

    def check_java(self, case):
        result = subprocess.run([*self.java, "-cp", self.cp, MAIN, case], capture_output=True, **self.options)
        self.assertEqual(result.returncode, 0, "Private Java control failed in " + case)
        self.assertTrue(not result.stdout and not result.stderr, "Unexpected diagnostic output")

    def test_offline_capture_population_and_previews(self):
        self.check_java("capture")

    def test_expression_isolation(self):
        self.check_java("expressions")

    def test_bounded_request_mutations(self):
        self.check_java("mutations")

    def test_model_identifiers_and_advice(self):
        self.check_java("discovery")

    def test_local_schema_with_external_reference(self):
        self.check_java("schema")


class XmlBoundary(unittest.TestCase):
    def test_dtd_refused_before_document_parse(self):
        # Observe entry to lxml so rejection by a later schema check alone cannot pass.
        response = runpy.run_path(str(ROOT / "validation/instances/xml/adapter.py"))
        composition = runpy.run_path(str(ROOT / "validation/instances/rmxml/adapter.py"))
        opt = runpy.run_path(str(ROOT / "scripts/validate-reverse-opt.py"))
        oet = runpy.run_path(str(ROOT / "formats/oet/reader.py"))
        with TemporaryDirectory() as work:
            for root, read, code in (
                ("QuestionnaireResponse", response["from_xml"], "QR_WIRE_REFUSED"),
                ("composition", composition["parse"], "Unsupported COMPOSITION XML"),
                ("template", opt["parse"], None),
                ("template", lambda raw: oet["read"](raw, Path(work)), "OET_UNSAFE_XML"),
            ):
                for kind, declaration in (("internal", '"synthetic"'), ("external", 'SYSTEM "urn:synthetic:inert"')):
                    dtd = f'<!DOCTYPE {root} [<!ENTITY note {declaration}>]>'
                    data = f'<?xml version="1.0" encoding="UTF-8"?>{dtd}<{root}>&note;</{root}>'.encode()
                    with self.subTest(root=root, reader=read.__name__, kind=kind), \
                         patch.object(etree, "fromstring", side_effect=AssertionError("Entered XML parser")) as parse:
                        if code is None:
                            self.assertIsNone(read(data))
                        else:
                            with self.assertRaises(ValueError) as exc:
                                read(data)
                            self.assertEqual(str(exc.exception), code)
                        parse.assert_not_called()

    def test_oet_missing_schema_does_not_enable_acquisition(self):
        reader = runpy.run_path(str(ROOT / "formats/oet/reader.py"))["read"]
        source = (ROOT / "formats/oet/inspection.oet").read_bytes()
        with TemporaryDirectory() as work, \
             patch("urllib.request.build_opener", side_effect=AssertionError("Attempted acquisition")), \
             patch.object(etree, "fromstring", wraps=etree.fromstring) as parse:
            with self.assertRaises(ValueError) as exc:
                reader(source, Path(work))
            self.assertEqual(str(exc.exception), "OET_SCHEMA_UNAVAILABLE")
            self.assertEqual(parse.call_count, 1)
            self.assertFalse(list(Path(work).iterdir()))


class Privacy(unittest.TestCase):
    def test_core_argument_redaction(self):
        result = subprocess.run([sys.executable, "-IB", CORE, "inspect", "--" + MARKER],
                                cwd=ROOT, capture_output=True, timeout=10)
        self.assertEqual(result.returncode, 2)
        self.assertTrue(not result.stdout and result.stderr and MARKER.encode() not in result.stderr)

    def test_core_subprocess_redaction(self):
        # Simulate a successful compiler and a failed JVM. Do not rebuild shared classes.
        for failure, expected in ((subprocess.TimeoutExpired(MARKER, 90), "Bridge process timed out."),
                                  (OSError(MARKER), "Bridge process failed."),
                                  (subprocess.CalledProcessError(1, MARKER), "Bridge process failed.")):
            with self.subTest(failure=type(failure).__name__):
                log = io.StringIO()
                with patch.object(sys, "argv", [str(CORE), "inspect", MARKER]), \
                     patch.object(subprocess, "run", side_effect=[subprocess.CompletedProcess([], 0), failure]), \
                     redirect_stdout(log), redirect_stderr(log), self.assertRaises(SystemExit) as exit_info:
                    runpy.run_path(str(CORE), run_name="__main__")
                self.assertEqual(exit_info.exception.code, expected)
                self.assertTrue(not log.getvalue())

    def test_workbench_cleanup_on_success_refusal_and_timeout(self):
        run = runpy.run_path(str(ROOT / "web/server/serve.py"))["run"]
        seen = []

        def worker(argv, data, cwd, env, timeout):
            folder = Path(env["TMPDIR"])
            seen.append(folder)
            self.assertEqual(folder, Path(env["HOME"]))
            self.assertEqual(folder.stat().st_mode & 0o077, 0)
            self.assertNotIn(MARKER, env)
            self.assertTrue(MARKER not in str(argv))
            self.assertIn(MARKER.encode(), data)
            (folder / "test-input").write_bytes(data)
            if outcome == "timeout":
                raise subprocess.TimeoutExpired("synthetic worker", timeout)
            if outcome == "refused":
                return 3, b'{"error":"INVALID_JSON"}'
            return 0, b'{"result":"{}","target":"","explanation":""}'

        with patch.dict(os.environ, {MARKER: MARKER}), patch.dict(run.__globals__, invoke=worker):
            for fmt in ("wt", "opt14"):
                command = dict(op="convert", source=MARKER, format=fmt, release="4.0.1",
                               mode="extended", date="2026-12-18")
                body = json.dumps(command).encode()
                for outcome in ("success", "refused", "timeout"):
                    with self.subTest(fmt=fmt, outcome=outcome):
                        if outcome == "timeout":
                            with self.assertRaises(subprocess.TimeoutExpired):
                                run(["synthetic"], True, body)
                        else:
                            code, _ = run(["synthetic"], True, body)
                            self.assertEqual(code, 200 if outcome == "success" else 422)
                        self.assertFalse(seen[-1].exists())
        self.assertEqual(len(set(seen)), 6)


if __name__ == "__main__":
    unittest.main()
