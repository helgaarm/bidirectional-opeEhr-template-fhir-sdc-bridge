#!/usr/bin/env python3
"""Serve the built synthetic workbench on IPv4 loopback only."""
import argparse
from contextlib import suppress
from datetime import date
from http.server import BaseHTTPRequestHandler
from io import BytesIO
import json
import os
from pathlib import Path
import re
import runpy
import selectors
import signal
import socket
from socketserver import TCPServer, ThreadingMixIn
import stat
import subprocess
import sys
from tempfile import TemporaryDirectory
import threading
from time import monotonic

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
HOST = "127.0.0.1"
MIB = 1024 * 1024
LIMIT = 6 * MIB
FORMATS = ("opt14", "adl14", "adl2", "opt2", "oet")
JSON = "application/json; charset=utf-8"
MIME = {".js": "text/javascript; charset=utf-8", ".css": "text/css; charset=utf-8",
        ".woff2": "font/woff2", ".woff": "font/woff", ".svg": "image/svg+xml", ".ico": "image/x-icon",
        ".png": "image/png", ".webp": "image/webp"}
CSP = ("default-src 'none'; script-src 'self'; style-src 'self' 'unsafe-inline'; "
       "img-src 'self'; font-src 'self'; connect-src 'self'; frame-ancestors 'none'; "
       "form-action 'none'; base-uri 'none'")
JVM = ["-XX:-UsePerfData", "-XX:+ExitOnOutOfMemoryError", "-XX:-CreateCoredumpOnCrash",
       "-XX:ErrorFile=/dev/null", "-Djavax.xml.accessExternalDTD=", "-Djavax.xml.accessExternalSchema="]


def encode(value):
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"), allow_nan=False).encode()


def unique(pairs):
    result = dict(pairs)
    if len(result) != len(pairs):
        raise ValueError
    return result


def snapshot(path, limit=MIB):
    if path.resolve(strict=True) != path:
        raise ValueError
    with os.fdopen(os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK), "rb") as stream:
        if not stat.S_ISREG(os.fstat(stream.fileno()).st_mode):
            raise ValueError
        data = stream.read(limit + 1)
    if not 0 < len(data) <= limit:
        raise ValueError
    return data


def public_files(dist):
    """Build a closed URL table once. Request paths never reach the filesystem."""
    index = ("text/html; charset=utf-8", snapshot(dist / "index.html"))
    files = {"/": index, "/index.html": index}
    for directory in (dist, dist / "assets"):
        for path in directory.iterdir():
            if path.suffix in MIME and re.fullmatch(r"[A-Za-z0-9_-]+[.][a-z0-9]+", path.name):
                files["/" + path.relative_to(dist).as_posix()] = (MIME[path.suffix], snapshot(path, 4 * MIB))
    examples = json.loads(snapshot(HERE / "examples.json"), object_pairs_hook=unique)
    for key, relative in examples.items():
        path = ROOT / relative
        if not re.fullmatch("[a-z0-9-]+", key) or not path.is_relative_to(ROOT):
            raise ValueError
        data = snapshot(path)
        data.decode("utf-8")
        files["/api/v1/examples/" + key] = ("text/plain; charset=utf-8", data)
    return files


def environment(work):
    return {"PATH": os.environ["PATH"], "LANG": "C.UTF-8", "HOME": str(work), "TMPDIR": str(work)}


def cache(name, default):
    path = Path(os.environ.get(name, default)).resolve()
    if os.pathsep in str(path):
        raise ValueError
    return path


def compile_worker(work, *, tests=False):
    """Compile the web entry point and optional profile. The core builds separately."""
    core = ROOT / ".cache/core/classes"
    m2 = cache("BRIDGE_M2", ROOT / ".cache/m2")
    if not core.is_dir() or any(os.pathsep in str(path) for path in (work, ROOT)):
        raise ValueError
    options = dict(cwd=ROOT, env=environment(work), timeout=90, check=True,
                   stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
    locked = subprocess.run([sys.executable, "-IB", "scripts/core.py", "--m2", m2, "classpath"],
                            **options).stdout.decode().rstrip("\n")
    classpath = str(core) + os.pathsep + locked
    classes = work / "classes"
    sources = [HERE / "Workbench.java", *sorted((ROOT / "profiles/helsenorge/src").glob("*.java"))]
    if tests:
        sources.append(HERE / "WorkbenchTests.java")
    java = ["java", "-Xmx256m", *JVM, f"-Duser.home={work}", f"-Djava.io.tmpdir={work}"]
    subprocess.run([*java, "-m", "jdk.compiler/com.sun.tools.javac.Main", "-proc:none",
                    "-encoding", "UTF-8", "-source", "21", "-target", "21", "-cp", classpath,
                    "-d", classes, *sources], **options)
    return [*java, "-cp", str(classes) + os.pathsep + classpath, "org.openehr.bridge.Workbench"]


def command(data):
    # The envelope only contains strings and one optional list of strings. Limit
    # structural tokens before allocating containers for a malformed large frame.
    if not 0 < len(data) <= LIMIT:
        raise ValueError
    text = data.decode("utf-8")
    decoder = json.JSONDecoder(object_pairs_hook=unique)
    token = re.compile(r"[^ \t\r\n]")
    pos = 0
    for _ in range(64):
        match = token.search(text, pos)
        if not match:
            break
        if match[0] == '"':
            _, pos = decoder.raw_decode(text, match.start())
        elif match[0] in "{}[]:,":
            pos = match.end()
        else:
            raise ValueError
    else:
        raise ValueError
    obj = decoder.decode(text)
    if not isinstance(obj, dict) or not isinstance(obj.get("op"), str):
        raise ValueError
    return obj


def validate_format(obj):
    if not all(isinstance(v, str) for v in obj.values()):
        raise ValueError
    if obj["op"] == "archetype":
        if (set(obj) != {"op", "source", "result"} or not 0 < len(obj["source"].encode()) <= 256 * 1024
                or not 0 < len(obj["result"].encode()) <= MIB):
            raise ValueError
        return
    keys = {"op", "format", "source", "release", "mode", "date"}
    extras = {"language", "dependency"} if obj.get("format") == "oet" else {"language"}
    if not keys <= obj.keys() <= keys | extras:
        raise ValueError
    if (obj["op"] != "convert" or obj["format"] not in FORMATS or obj["mode"] not in ("strict", "extended")
            or obj["release"] not in ("4.0.1", "4.3.0", "5.0.0")
            or date.fromisoformat(obj["date"]).isoformat() != obj["date"]
            or not re.fullmatch("[A-Za-z0-9-]{0,64}", obj.get("language", ""))):
        raise ValueError
    for name in ("source", "dependency"):
        if name in obj and not 0 < len(obj[name].encode()) <= MIB:
            raise ValueError


def formats_worker():
    """Child process only. Use the checked offline coordinators."""
    obj = command(sys.stdin.buffer.read(LIMIT + 1))
    validate_format(obj)
    m2, sdk = Path(os.environ["BRIDGE_M2"]), Path(os.environ["COMPARISON_CACHE"])
    if obj["op"] == "archetype":
        draft = runpy.run_path(str(ROOT / "scripts/reverse-archetype.py"))
        # The file-based replay and Archie must consume the same snapshots.
        # The parent also removes the private per-run directory on timeout.
        with TemporaryDirectory(dir=Path.cwd()) as directory:
            work = Path(directory)
            source, result = work / "source.json", work / "result.json"
            for path, name in ((source, "source"), (result, "result")):
                with path.open("xb") as stream:
                    stream.write(obj[name].encode("utf-8"))
            draft["replay"](m2, work, source, result, "4.0.1")
            draft["project"](sdk, work, result, test=False)  # Exact ADL2 bytes on stdout
        return
    reader = runpy.run_path(str(ROOT / "scripts/formats.py"))
    runtime = reader["Runtime"](Path.cwd(), sdk, m2)
    dependency = obj["dependency"].encode() if "dependency" in obj else None
    result = runtime.convert(obj["format"], obj["source"].encode(), obj["release"], obj["mode"],
                             obj["date"], obj.get("language", ""), dependency)
    target = reader["compact"](result["questionnaire"]).decode() if "questionnaire" in result else ""
    reply = encode({"result": reader["compact"](result).decode(), "target": target,
                    "explanation": reader["explain"](result).decode()})
    if len(reply) > LIMIT:
        raise ValueError
    sys.stdout.buffer.write(reply)


def exchange(process, data, timeout):
    """Drain replies while sending the request, even if both exceed pipe capacity."""
    deadline = monotonic() + timeout
    pending = memoryview(data)
    output = BytesIO()
    with selectors.DefaultSelector() as pipes:
        os.set_blocking(process.stdin.fileno(), False)
        os.set_blocking(process.stdout.fileno(), False)
        pipes.register(process.stdout, selectors.EVENT_READ)
        if pending:
            pipes.register(process.stdin, selectors.EVENT_WRITE)
        else:
            process.stdin.close()
        while pipes.get_map():
            remaining = deadline - monotonic()
            if remaining <= 0:
                raise subprocess.TimeoutExpired("worker", timeout)
            for key, _ in pipes.select(remaining):
                if key.fileobj is process.stdin:
                    try:
                        sent = os.write(key.fd, pending[:65536])
                    except BlockingIOError:
                        continue
                    except BrokenPipeError:
                        pass  # A worker may refuse without consuming the whole request.
                    else:
                        pending = pending[sent:]
                        if pending:
                            continue
                else:
                    # At the limit, read just one more byte to distinguish EOF from overflow.
                    budget = LIMIT - output.tell()
                    try:
                        chunk = os.read(key.fd, min(65536, budget + 1))
                    except BlockingIOError:
                        continue
                    if len(chunk) > budget:
                        raise ValueError("Worker output limit")
                    if chunk:
                        output.write(chunk)
                        continue
                pipes.unregister(key.fileobj)
                key.fileobj.close()
    # Closing stdout does not imply the worker exited. Keep the original deadline.
    return process.wait(timeout=max(0, deadline - monotonic())), output.getvalue()


def invoke(argv, data, cwd, env, timeout):
    with subprocess.Popen(argv, cwd=cwd, env=env, start_new_session=True, umask=0o077,
                          stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                          bufsize=0) as process:
        try:
            return exchange(process, data, timeout)
        except BaseException:
            # A reader may be waiting on a nested JVM. Signal the private group before
            # the Popen context closes pipes and waits for the direct child.
            if process.returncode is None:
                with suppress(ProcessLookupError):
                    os.killpg(process.pid, signal.SIGKILL)
            raise


def run(worker, formats, data):
    try:
        obj = command(data)
        archetype = obj["op"] == "archetype"
        advanced = archetype or obj.get("format") in FORMATS
        if advanced:
            if not formats:
                return 422, {"error": "FORMATS_DISABLED"}
            validate_format(obj)
    except ValueError:
        return 400, {"error": "INVALID_REQUEST"}

    with TemporaryDirectory() as directory:
        work = Path(directory)
        env = environment(work)
        if advanced:
            if '"' in str(work):
                raise ValueError
            jvm = ["-Xmx384m", *JVM, f'-Duser.home="{work}"', f'-Djava.io.tmpdir="{work}"']
            env.update(BRIDGE_M2=str(cache("BRIDGE_M2", ROOT / ".cache/m2")),
                       COMPARISON_CACHE=str(cache("COMPARISON_CACHE", ROOT.parent / "bridge-comparison-cache")),
                       JAVA_TOOL_OPTIONS=" ".join(jvm))
            status, out = invoke([sys.executable, "-IB", HERE / "serve.py", "--formats-worker"], data, work, env, 180)
        else:
            status, out = invoke(worker, data, ROOT, env, 90)
    if status == 3 and advanced:
        return 422, {"error": "ARCHETYPE_REFUSED" if archetype else "FORMAT_REFUSED"}
    if status == 3 and re.fullmatch(rb'\{"error":"[A-Z0-9_]{3,70}"\}', out):
        return 422, json.loads(out)
    if status != 0 or not 0 < len(out) <= LIMIT:
        raise ValueError
    if archetype:
        if len(out) > MIB or not out.startswith(b"archetype (adl_version=2.0.6; rm_release=1.1.0; generated)\n"):
            raise ValueError
        return 200, {"result": "", "target": out.decode("utf-8"), "explanation": ""}
    reply = json.loads(out.decode("utf-8"), object_pairs_hook=unique)
    if set(reply) != {"result", "target", "explanation"} or not all(isinstance(v, str) for v in reply.values()):
        raise ValueError
    return 200, reply


class Handler(BaseHTTPRequestHandler):
    timeout = 10

    def log_message(self, *args):
        pass  # Never log paths, arguments, request lines or diagnostics.

    def handle(self):
        # Cap total header + body read time as well as per-socket idle time.
        def stop_reading():
            with suppress(OSError):
                self.connection.shutdown(socket.SHUT_RD)
        timer = threading.Timer(self.timeout, stop_reading)
        timer.start()
        try:
            self.handle_one_request()
        finally:
            timer.cancel()

    def reply(self, status, body, mime=JSON):
        if isinstance(body, dict):
            body = encode(body)
        self.send_response_only(status)
        self.send_header("Content-Type", mime)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Connection", "close")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Security-Policy", CSP)
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("X-Frame-Options", "DENY")
        self.send_header("Cross-Origin-Resource-Policy", "same-origin")
        self.send_header("Referrer-Policy", "same-origin")
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)

    def send_error(self, code, message=None, explain=None):
        if code == 501:
            self.reply(405, {"error": "METHOD_REFUSED"})
        else:
            self.reply(code, {"error": "INVALID_REQUEST"})

    def parse_request(self):
        if not super().parse_request():
            return False
        host = self.server.authority
        origin = self.headers.get_all("Origin")
        site = self.headers.get_all("Sec-Fetch-Site")
        if (self.headers.get_all("Host") != [host]
                or (origin is not None or self.command == "POST") and origin != ["http://" + host]
                or site not in (None, ["none"], ["same-origin"])):
            self.reply(403, {"error": "ORIGIN_REFUSED"})
            return False
        if (self.request_version not in ("HTTP/1.0", "HTTP/1.1")
                or self.requestline != f"{self.command} {self.path} {self.request_version}"
                or self.headers.defects or self.headers.get_all("Transfer-Encoding")
                or self.headers.get_all("Content-Encoding") or self.headers.get_all("Expect")):
            self.send_error(400)
            return False
        return True

    def do_GET(self):
        if self.path == "/api/v1/health":
            return self.reply(200, {"formats": self.server.formats})
        if self.path not in self.server.files:
            return self.reply(404, {"error": "NOT_FOUND"})
        mime, data = self.server.files[self.path]
        self.reply(200, data, mime)

    def do_POST(self):
        if self.path != "/api/v1/run":
            return self.reply(404, {"error": "NOT_FOUND"})
        if self.headers.get_all("X-Bridge-Request") != ["1"]:
            return self.reply(403, {"error": "REQUEST_HEADER_REQUIRED"})
        if self.headers.get_all("Content-Type") != ["application/json"]:
            return self.reply(415, {"error": "JSON_REQUIRED"})
        lengths = self.headers.get_all("Content-Length")
        if not lengths:
            return self.reply(411, {"error": "LENGTH_REQUIRED"})
        if len(lengths) != 1 or not re.fullmatch("[1-9][0-9]*", lengths[0]):
            return self.send_error(400)
        if len(lengths[0]) > 7 or int(lengths[0]) > LIMIT:
            return self.reply(413, {"error": "INPUT_TOO_LARGE"})
        if not self.server.slot.acquire(False):
            return self.reply(503, {"error": "BUSY"})
        try:
            size = int(lengths[0])
            body = self.rfile.read(size)
            if len(body) != size:
                return self.send_error(400)
            status, reply = run(self.server.worker, self.server.formats, body)
        except (TimeoutError, subprocess.TimeoutExpired):
            status, reply = 504, {"error": "TIMEOUT"}
        except Exception:
            status, reply = 500, {"error": "WORKER_FAILED"}
        finally:
            self.server.slot.release()
        self.reply(status, reply)


class Server(ThreadingMixIn, TCPServer):
    allow_reuse_address = True
    request_queue_size = 8

    def __init__(self, port, files, worker, formats=False):
        self.files, self.worker, self.formats = files, worker, formats
        self.slot = threading.BoundedSemaphore(1)
        self.connections = threading.BoundedSemaphore(8)
        super().__init__((HOST, port), Handler)
        self.authority = f"{HOST}:{self.server_address[1]}"

    def process_request(self, request, address):
        if not self.connections.acquire(False):
            return self.shutdown_request(request)
        try:
            super().process_request(request, address)
        except BaseException:
            self.connections.release()
            raise

    def process_request_thread(self, request, address):
        try:
            super().process_request_thread(request, address)
        finally:
            self.connections.release()

    def handle_error(self, request, client_address):
        pass  # The default traceback can disclose request data.


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=4173)
    parser.add_argument("--formats", action="store_true", help="Enable offline definition readers and R4 draft ADL2 export")
    args = parser.parse_args()
    files = public_files(HERE.parent / "dist")
    with TemporaryDirectory() as folder:
        worker = compile_worker(Path(folder))
        with Server(args.port, files, worker, args.formats) as server:
            print(f"Synthetic workbench at http://{server.authority}/", flush=True)
            server.serve_forever()


if __name__ == "__main__":
    os.umask(0o077)
    if sys.argv[1:] == ["--formats-worker"]:
        try:
            formats_worker()
        except (Exception, SystemExit):
            sys.exit(3)
    else:
        try:
            signal.signal(signal.SIGTERM, signal.default_int_handler)
            main()
        except KeyboardInterrupt:
            pass
        except Exception:
            sys.exit("Workbench unavailable. Check the web build, core build, locked dependencies and port.")
