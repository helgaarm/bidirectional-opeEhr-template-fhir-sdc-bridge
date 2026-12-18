#!/usr/bin/env bash
# Compare one embedded Java call and two local CLI consumers on a synthetic fixture.
set -euo pipefail
cd "$(dirname "$0")/.."
temp="$(mktemp -d)"
trap 'rm -rf -- "$temp"' EXIT

m2="${BRIDGE_M2:-.cache/m2}"
dependencies="$(python3 scripts/core.py --m2 "$m2" classpath)"
export BRIDGE_CLASSPATH="$PWD/.cache/core/classes:$dependencies"
if [[ ! -f .cache/core/classes/org/openehr/bridge/Main.class ]]; then
  echo "Build the Java bridge with scripts/core.py before checking integrations." >&2
  exit 1
fi
fixture=examples/conversion/measurements.json
java -m jdk.compiler/com.sun.tools.javac.Main -proc:none -source 21 -target 21 \
  -encoding UTF-8 -classpath "$BRIDGE_CLASSPATH" -d "$temp/classes" examples/integration/JavaBridge.java

export DOTNET_CLI_TELEMETRY_OPTOUT=1 DOTNET_NOLOGO=1 DOTNET_CLI_WORKLOAD_UPDATE_NOTIFY_DISABLE=1
dotnet build examples/integration/dotnet/BridgeExample.csproj --artifacts-path "$temp/dotnet" \
  -p:RestoreSources="$temp" -p:NuGetAudit=false --nologo >&2

# Also check that invalid input stays out of both output streams, including the file name.
invalid="$temp/DO-NOT-ECHO input.json"
printf '%s\n' '{"DO-NOT-ECHO":true}' > "$invalid"
check_consumer() {
  local summary="$1"
  shift
  "$@" "$fixture" > "$summary"
  if "$@" "$invalid" > "$temp/refused" 2> "$temp/diagnostics"; then
    echo "An integration accepted an invalid fixture." >&2
    exit 1
  fi
  test ! -s "$temp/refused"
  test "$(cat "$temp/diagnostics")" = "No draft available for review."
}

check_consumer "$temp/java.json" java -Xmx256m -cp "$temp/classes:$BRIDGE_CLASSPATH" JavaBridge
check_consumer "$temp/node.json" node examples/integration/bridge.mjs
check_consumer "$temp/dotnet.json" dotnet "$temp/dotnet/bin/BridgeExample/debug/BridgeExample.dll"

python3 - "$fixture" "$temp/java.json" "$temp/node.json" "$temp/dotnet.json" <<'PY'
import hashlib
import json
from pathlib import Path
import re
import sys

fixture, *outputs = map(Path, sys.argv[1:])
summaries = [json.loads(path.read_bytes()) for path in outputs]
target = summaries[0].get("targetSha256")
if not isinstance(target, str) or not re.fullmatch("[0-9a-f]{64}", target):
    sys.exit("Missing or invalid target digest")
expected = {
    "status": "review", "projected": 6, "total": 7,
    "sourceSha256": hashlib.sha256(fixture.read_bytes()).hexdigest(),
    "targetSha256": target,
}
if any(summary != expected for summary in summaries):
    sys.exit("Unexpected conversion summary or integration mismatch")
print(json.dumps(expected, separators=(",", ":")))
PY
