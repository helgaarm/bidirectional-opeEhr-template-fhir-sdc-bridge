#!/usr/bin/env bash
# Compare one embedded Java call and two local CLI consumers in both directions.
set -euo pipefail
cd "$(dirname "$0")/.."
temp="$(mktemp -d)"
trap 'rm -rf -- "$temp"' EXIT

m2="${BRIDGE_M2:-.cache/m2}"
dependencies="$(python3 scripts/core.py --m2 "$m2" classpath)"
export BRIDGE_CLASSPATH="$PWD/.cache/core/classes:$dependencies"
if [[ ! -f .cache/core/classes/org/openehr/bridge/ReverseConversions.class ]]; then
  echo "Build the Java bridge with scripts/core.py before checking integrations." >&2
  exit 1
fi
forward=examples/conversion/measurements.json
reverse=examples/reverse/inputs/medication-intake.json
java -m jdk.compiler/com.sun.tools.javac.Main -proc:none -source 21 -target 21 \
  -encoding UTF-8 -classpath "$BRIDGE_CLASSPATH" -d "$temp/classes" examples/integration/JavaBridge.java

export DOTNET_CLI_TELEMETRY_OPTOUT=1 DOTNET_NOLOGO=1 DOTNET_CLI_WORKLOAD_UPDATE_NOTIFY_DISABLE=1
dotnet build examples/integration/dotnet/BridgeExample.csproj --artifacts-path "$temp/dotnet" \
  -p:RestoreSources="$temp" -p:NuGetAudit=false --nologo >&2

# Also check that invalid input stays out of both output streams, including the file name.
invalid="$temp/DO-NOT-ECHO input.json"
printf '%s\n' '{"DO-NOT-ECHO":true}' > "$invalid"
check_refusal() {
  local code=0
  "$@" > "$temp/refused" 2> "$temp/diagnostics" || code=$?
  test "$code" = 1
  test ! -s "$temp/refused"
  test "$(cat "$temp/diagnostics")" = "No draft available for review."
}

check_consumer() {
  local prefix="$1"
  shift
  "$@" "$forward" > "$prefix.forward.json" 2> "$temp/diagnostics"
  test ! -s "$temp/diagnostics"
  "$@" reverse "$reverse" extended > "$prefix.reverse.json" 2> "$temp/diagnostics"
  test ! -s "$temp/diagnostics"
  check_refusal "$@" "$invalid"
  check_refusal "$@" reverse "$invalid" extended
  check_refusal "$@" reverse "$reverse" strict
}

check_consumer "$temp/java" java -Xmx256m -cp "$temp/classes:$BRIDGE_CLASSPATH" JavaBridge
check_consumer "$temp/node" node examples/integration/bridge.mjs
check_consumer "$temp/dotnet" dotnet "$temp/dotnet/bin/BridgeExample/debug/BridgeExample.dll"

# Check the underlying CLI result as well. A refusal must withhold the draft itself.
bridge=(java -Xmx256m -cp "$BRIDGE_CLASSPATH" org.openehr.bridge.Main)
"${bridge[@]}" reverse "$reverse" extended 2026-12-18 > "$temp/extended.json"
"${bridge[@]}" verify-reverse "$reverse" "$temp/extended.json" > "$temp/verified.json"
code=0
"${bridge[@]}" reverse "$reverse" strict 2026-12-18 > "$temp/strict.json" || code=$?
test "$code" = 3

python3 - "$temp" "$forward" "$reverse" <<'PY'
import hashlib
import json
from pathlib import Path
import re
import sys

temp, forward, reverse = map(Path, sys.argv[1:])

def read(name):
    return json.loads((temp / name).read_bytes())

def check(direction, fixture, total, target=None):
    summaries = [read(f"{client}.{direction}.json") for client in ("java", "node", "dotnet")]
    if target is None:
        target = summaries[0].get("targetSha256")
    if not isinstance(target, str) or not re.fullmatch("[0-9a-f]{64}", target):
        sys.exit("Missing or invalid target digest")
    expected = {
        "status": "review", "projected": 6, "total": total,
        "sourceSha256": hashlib.sha256(fixture.read_bytes()).hexdigest(),
        "targetSha256": target,
    }
    if any(summary != expected for summary in summaries):
        sys.exit("Unexpected conversion summary or integration mismatch")
    print(json.dumps(expected, separators=(",", ":")))

strict = read("strict.json")
if ("opt" in strict or strict["report"]["status"] != "blocked" or
        strict["report"]["coverage"]["structural"]["projected"] != 0):
    sys.exit("Unexpected strict conversion result")
if read("verified.json")["replayVerified"] is not True:
    sys.exit("Reverse replay failed")
opt = read("extended.json")["opt"]
digest = hashlib.sha256(opt["xml"].encode("utf-8")).hexdigest()
if opt["sha256"] != digest:
    sys.exit("Unexpected draft XML digest")
check("forward", forward, 7)
check("reverse", reverse, 6, digest)
PY
