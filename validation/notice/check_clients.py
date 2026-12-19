"""Offline parity and refusal checks for the three local conversion notice clients."""
from copy import deepcopy
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[2]
PROBES = ROOT / "validation/notice/clients"
NOTICE = json.loads((ROOT / "contracts/conversion-warning.json").read_bytes())
CODE = b"BRIDGE_CONVERSION_REVIEW\n"
OK, REFUSED = (0, CODE, b""), (1, b"", b"")


def build(folder):
    deps = subprocess.check_output([sys.executable, "scripts/core.py", "classpath"],
                                   cwd=ROOT, timeout=30, text=True).strip()
    cp = os.pathsep.join([str(ROOT / ".cache/core/classes"), deps])
    subprocess.run(["java", "-m", "jdk.compiler/com.sun.tools.javac.Main", "-proc:none",
                    "-source", "21", "-target", "21", "-encoding", "UTF-8", "-cp", cp, "-d", folder,
                    ROOT / "examples/notice/BridgeNotice.java", PROBES / "java/NoticeProbe.java"],
                   cwd=ROOT, timeout=60, check=True)
    env = dict(os.environ, DOTNET_CLI_TELEMETRY_OPTOUT="1", DOTNET_NOLOGO="1",
               DOTNET_CLI_WORKLOAD_UPDATE_NOTIFY_DISABLE="1")
    subprocess.run(["dotnet", "build", PROBES / "dotnet/NoticeProbe.csproj", "--artifacts-path", folder / "dotnet",
                    f"-p:RestoreSources={folder}", "-p:NuGetAudit=false", "--nologo"],
                   cwd=ROOT, env=env, timeout=90, check=True, stdout=sys.stderr)
    return {
        "Java": ["java", "-Xmx128m", "-cp", str(folder) + os.pathsep + cp, "NoticeProbe"],
        "Node.js": ["node", PROBES / "node.mjs"],
        ".NET": ["dotnet", folder / "dotnet/bin/NoticeProbe/debug/NoticeProbe.dll"],
    }


def encoded(outcome):
    return json.dumps({"operationOutcome": outcome}, separators=(",", ":"), ensure_ascii=False).encode()


def cases():
    raw = encoded(NOTICE)
    yield "exact", raw, OK
    view = json.loads((ROOT / "examples/notice/narrative.json").read_bytes())
    yield "standalone narrative substituted for receipt", encoded(view), REFUSED
    yield "member order and escaped text", json.dumps(
        {"operationOutcome": NOTICE}, sort_keys=True, ensure_ascii=True, indent=2).encode(), OK
    yield "byte limit", raw.ljust(8192), OK
    yield "over limit", raw.ljust(8193), REFUSED
    yield "missing", b"{}", REFUSED
    yield "null", encoded(None), REFUSED
    yield "trailing token", raw + b"{}", REFUSED
    yield "duplicate key", raw.replace(b'"system":', b'"system":"other","system":'), REFUSED
    yield "truncated", raw[:-1], REFUSED

    # Mutate only one field at a time. Most refusals still carry the expected code.
    for key, wrong in [
        ("resourceType", "Observation"), ("severity", "error"), ("code", "processing"),
        ("system", "https://example.invalid/other"), ("version", "1.0.1"),
        ("text", "DO-NOT-ECHO <script>"), ("local-code", "OTHER"),
    ]:
        for change in ("omit", "replace"):
            value = deepcopy(NOTICE)
            issue = value["issue"][0]
            details = issue["details"]
            if key == "resourceType":
                parent = value
            elif key in {"severity", "code"}:
                parent = issue
            elif key == "text":
                parent = details
            else:
                parent = details["coding"][0]
            field = "code" if key == "local-code" else key
            if change == "omit":
                del parent[field]
            else:
                parent[field] = wrong
            yield f"{change} {key}", encoded(value), REFUSED

    for name in ("issue", "coding"):
        for count in (0, 2):
            value = deepcopy(NOTICE)
            parent = value if name == "issue" else value["issue"][0]["details"]
            parent[name] *= count
            yield f"{name} count {count}", encoded(value), REFUSED
    value = deepcopy(NOTICE)
    value["issue"][0]["details"]["coding"][0]["code"] += "\u200b"
    yield "invisible code suffix", encoded(value), REFUSED
    value = deepcopy(NOTICE)
    value["issue"][0]["diagnostics"] = "DO-NOT-ECHO"
    yield "injected diagnostics", encoded(value), REFUSED


def main():
    checks = list(cases())
    with TemporaryDirectory() as folder:
        for name, args in build(Path(folder)).items():
            for title, raw, expected in checks:
                run = subprocess.run(args, cwd=ROOT, timeout=20, capture_output=True, input=raw)
                if (run.returncode, run.stdout, run.stderr) != expected:
                    raise SystemExit(f"{name} conversion notice check failed: {title}")
            print(f"{name} passed {len(checks)} conversion notice checks.", flush=True)


if __name__ == "__main__":
    main()
