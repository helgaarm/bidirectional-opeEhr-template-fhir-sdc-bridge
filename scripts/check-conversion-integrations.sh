#!/usr/bin/env bash
# Compare one embedded Java call and two local CLI consumers in both directions.
set -euo pipefail
cd "$(dirname "$0")/.."
temp="$(mktemp -d)"
trap 'rm -rf -- "$temp"' EXIT

m2="${BRIDGE_M2:-.cache/m2}"
dependencies="$(python3 scripts/core.py --m2 "$m2" classpath)"
export BRIDGE_CLASSPATH="$PWD/.cache/core/classes:$dependencies"
if [[ ! -f .cache/core/classes/org/openehr/bridge/VersionedFhir.class ]]; then
  echo "Build the Java bridge with scripts/core.py before checking integrations." >&2
  exit 1
fi
forward=examples/conversion/measurements.json
reverse=examples/reverse/inputs/medication-intake.json
forms=examples/formats/fhir
java -m jdk.compiler/com.sun.tools.javac.Main -proc:none -source 21 -target 21 \
  -encoding UTF-8 -classpath "$BRIDGE_CLASSPATH" -d "$temp/classes" \
  examples/notice/BridgeNotice.java examples/integration/JavaBridge.java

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
  "$@" reverse-fhir 4.3.0 "$forms/intake-r4b.json" extended > "$prefix.r4b.json" 2> "$temp/diagnostics"
  test ! -s "$temp/diagnostics"
  "$@" reverse-fhir 5.0.0 "$forms/intake-r5.json" extended > "$prefix.r5.json" 2> "$temp/diagnostics"
  test ! -s "$temp/diagnostics"
  check_refusal "$@" "$invalid"
  check_refusal "$@" reverse "$invalid" extended
  check_refusal "$@" reverse "$reverse" strict
  check_refusal "$@" reverse-fhir 4.3.0 "$forms/intake-r5.json" extended
  check_refusal "$@" reverse-fhir 5.0.0 "$forms/intake-r4b.json" extended
  check_refusal "$@" reverse-fhir 4.3.0 "$forms/intake-r4b.json" strict
  check_refusal "$@" reverse-fhir 5.0.0 "$forms/choices-r5.json" extended
}

check_consumer "$temp/java" java -Xmx256m -cp "$temp/classes:$BRIDGE_CLASSPATH" JavaBridge
check_consumer "$temp/node" node examples/integration/bridge.mjs
check_consumer "$temp/dotnet" dotnet "$temp/dotnet/bin/BridgeExample/debug/BridgeExample.dll"

# Check the underlying CLI result as well. A refusal must withhold the draft itself.
bridge=(java -Xmx256m -cp "$BRIDGE_CLASSPATH" org.openehr.bridge.Main)
"${bridge[@]}" validate-conversion "$forward" examples/conversion/generated-measurements.json > "$temp/forward.verified.json"
"${bridge[@]}" reverse "$reverse" extended 2026-12-18 > "$temp/extended.json"
"${bridge[@]}" verify-reverse "$reverse" "$temp/extended.json" > "$temp/verified.json"
code=0
"${bridge[@]}" reverse "$reverse" strict 2026-12-18 > "$temp/strict.json" || code=$?
test "$code" = 3

# Replay exactly the checked-in envelope with the release selected by the caller.
for release in 4.3.0 5.0.0; do
  name=r4b
  if [[ "$release" == 5.0.0 ]]; then name=r5; fi
  "${bridge[@]}" verify-reverse-fhir "$release" "$forms/intake-$name.json" \
    "$forms/generated-intake-$name.json" > "$temp/$name.verified.json"
done

python3 - "$temp" "$forward" "$reverse" <<'PY'
import hashlib
import json
from pathlib import Path
import sys

temp, forward, reverse = map(Path, sys.argv[1:])
warning = json.loads(Path("contracts/conversion-warning.json").read_bytes())

def read(name):
    return json.loads((temp / name).read_bytes())

def conversion(path):
    result = json.loads(path.read_bytes())
    if result["report"].get("operationOutcome") != warning:
        sys.exit("Missing or changed conversion warning")
    return result

def check(direction, fixture, total, target, projected=6, release=None):
    summaries = [read(f"{client}.{direction}.json") for client in ("java", "node", "dotnet")]
    expected = {
        "status": "review", "projected": projected, "total": total,
        "sourceSha256": hashlib.sha256(fixture.read_bytes()).hexdigest(),
        "targetSha256": target,
        "conversionWarningCode": "BRIDGE_CONVERSION_REVIEW",
    }
    if release is not None:
        expected["fhirVersion"] = release
    if any(summary != expected for summary in summaries):
        sys.exit("Unexpected conversion summary or integration mismatch")
    print(json.dumps(expected, separators=(",", ":")))

strict = conversion(temp / "strict.json")
if ("opt" in strict or strict["report"]["status"] != "blocked" or
        strict["report"]["coverage"]["structural"]["projected"] != 0):
    sys.exit("Unexpected strict conversion result")
if read("forward.verified.json")["replayVerified"] is not True or read("verified.json")["replayVerified"] is not True:
    sys.exit("R4 replay failed")
form = conversion(forward.with_name("generated-measurements.json"))["questionnaire"]
compact = json.dumps(form, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
check("forward", forward, 7, hashlib.sha256(compact).hexdigest())
opt = conversion(temp / "extended.json")["opt"]
digest = hashlib.sha256(opt["xml"].encode("utf-8")).hexdigest()
if opt["sha256"] != digest or opt["xml"] != conversion(Path("examples/reverse/generated-intake.json"))["opt"]["xml"]:
    sys.exit("Unexpected draft XML digest")
check("reverse", reverse, 6, digest)
forms = Path("examples/formats/fhir")
for name, release in (("r4b", "4.3.0"), ("r5", "5.0.0")):
    if read(f"{name}.verified.json")["replayVerified"] is not True:
        sys.exit("Versioned replay failed")
    result = conversion(forms / f"generated-intake-{name}.json")
    digest = hashlib.sha256(result["opt"]["xml"].encode("utf-8")).hexdigest()
    if result["opt"]["sha256"] != digest or result["report"]["source"]["version"] != release:
        sys.exit("Unexpected draft digest or FHIR release")
    check(name, forms / f"intake-{name}.json", 3, digest, projected=3, release=release)
PY
