#!/usr/bin/env bash
# Check the embedded Java example and both local CLI consumers against the same synthetic files.
set -euo pipefail
cd "$(dirname "$0")/.."
work="$(mktemp -d)"
trap 'rm -rf -- "$work"' EXIT

if [[ ! -f .cache/core/classes/org/openehr/bridge/ClinicalData.class ]]; then
  echo "Build the Java bridge with scripts/core.py before checking data clients." >&2
  exit 1
fi
dependencies="$(python3 scripts/core.py classpath)"
export BRIDGE_CLASSPATH="$PWD/.cache/core/classes:$dependencies"
java -m jdk.compiler/com.sun.tools.javac.Main -proc:none -source 21 -target 21 -encoding UTF-8 \
  -cp "$BRIDGE_CLASSPATH" -d "$work/classes" examples/notice/BridgeNotice.java examples/data-clients/DataClient.java

export DOTNET_CLI_TELEMETRY_OPTOUT=1 DOTNET_NOLOGO=1 DOTNET_CLI_WORKLOAD_UPDATE_NOTIFY_DISABLE=1
dotnet build examples/data-clients/dotnet/DataClient.csproj --artifacts-path "$work/dotnet" \
  -p:RestoreSources="$work" -p:NuGetAudit=false --nologo >&2

python3 - "$work" <<'PY'
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys

work = Path(sys.argv[1])
clients = {
    "Java": ["java", "-Xmx256m", "-cp", f"{work}/classes:{os.environ['BRIDGE_CLASSPATH']}", "DataClient"],
    "Node.js": ["node", "examples/data-clients/client.mjs"],
    ".NET": ["dotnet", work / "dotnet/bin/DataClient/debug/DataClient.dll"],
}

def check(args, expected=None):
    # Compare entire streams, so extra output (including data or exception details) fails the check.
    if expected is None:
        wanted = (1, b"", b"Data conversion refused.\n")
    else:
        summary = json.dumps(expected, separators=(",", ":")) + "\n"
        wanted = (0, summary.encode(), b"")
    for name, command in clients.items():
        try:
            result = subprocess.run([*command, *args], capture_output=True, timeout=45)
        except (OSError, subprocess.TimeoutExpired):
            sys.exit(f"{name} data client did not complete")
        if (result.returncode, result.stdout, result.stderr) != wanted:
            sys.exit(f"{name} data client returned an unexpected summary or refusal")
    if expected is not None:
        print(summary, end="", flush=True)

def compact(path):
    # Remove formatting outside JSON strings without re-encoding decimal tokens or changing field order.
    data = path.read_bytes()
    json.loads(data)
    return re.sub(rb'"(?:[^"\\]|\\.)*"|[ \t\r\n]+', lambda m: m[0] if m[0].startswith(b'"') else b"", data)

def sha256(data):
    return hashlib.sha256(data).hexdigest()

medicines = Path("examples/data/medicines")
measurements = Path("examples/data/measurements")
intake = [medicines / "mapping.json", Path("examples/reverse/inputs/medication-intake.json"),
          Path("examples/reverse/generated-intake.json"), medicines / "context.json"]
readings = [measurements / name for name in ("mapping.json", "questionnaire.json", "model.json", "context.json")]

for folder, plan, answers, groups in [(medicines, intake, 5, 3), (measurements, readings, 6, 2)]:
    for direction, target in [("response", "composition.json"), ("composition", "returned.json")]:
        source = folder / f"{direction}.json"
        check([direction, *plan, source], {
            "status": "review", "from": direction, "answers": answers, "groups": groups, "missingOptional": 1,
            "sourceSha256": sha256(source.read_bytes()), "targetSha256": sha256(compact(folder / target)),
            "conversionWarningCode": "BRIDGE_CONVERSION_REVIEW",
        })

invalid = work / "DO-NOT-ECHO input.json"
invalid.write_bytes(b'{"DO-NOT-ECHO":true}')
for direction in ("response", "composition"):
    check([direction, *intake, invalid])

# Preserve the original number tokens while changing only the selected fields.
response = (measurements / "response.json").read_bytes()
invalid.write_bytes(response.replace(b'"cm"', b'"kg"', 2))
check(["response", *readings, invalid])
composition = (measurements / "composition.json").read_bytes()
invalid.write_bytes(composition.replace(b'"precision": 2', b'"precision": 1', 1))
check(["composition", *readings, invalid])
check(["response", intake[0], intake[1], readings[2], intake[3], medicines / "response.json"])
PY
