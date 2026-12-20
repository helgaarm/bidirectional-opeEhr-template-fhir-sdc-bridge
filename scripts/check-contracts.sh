#!/usr/bin/env bash
# Compiler and JSON-tree checks for trusted repository fixtures. No registry access.
set -euo pipefail
cd "$(dirname "$0")/.."
python3 scripts/clinical-schemas.py --check
python3 scripts/scoped-schema.py --check
python3 scripts/absence-schemas.py --check
python3 scripts/workbench-mapping-schemas.py --check
python3 scripts/generate-contracts.py --check
temp="$(mktemp -d)"
trap 'rm -rf -- "$temp"' EXIT
# Each contract needs at least one fixture, even if other families have many.
shopt -s failglob
python3 -IB contracts/tests/mapping_fixtures.py "$temp"
fixtures=(examples/canonical/*.json examples/registry/*.json examples/reports/*.json examples/authoring/*.json
          examples/clinical-models/*.json examples/clinical-samples/*.json examples/scoped-manifests/*.json
          examples/absence-manifests/*.json examples/absence-contexts/*.json examples/absence-execution/*.json
          "$temp"/mapping-*/*.json)

BRIDGE_CLASSPATH=$(python3 scripts/core.py --m2 "${BRIDGE_M2:-.cache/m2}" classpath)
java -m jdk.compiler/com.sun.tools.javac.Main -proc:none -source 21 -target 21 \
  -classpath "$BRIDGE_CLASSPATH" -d "$temp/classes" \
  contracts/java/org/openehr/bridge/contracts/Contracts.java contracts/tests/RoundTrip.java
java -cp "$temp/classes:$BRIDGE_CLASSPATH" RoundTrip "${fixtures[@]}"

cp contracts/typescript/contracts.ts "$temp"
# TypeScript's JSON.parse returns any. Check the actual data as typed literals without emitting code.
python3 - "${fixtures[@]}" > "$temp/fixtures.ts" <<'PY'
import json
from pathlib import Path
import sys
types = {"canonical": "ModelPackage", "registry": "MappingRegistry", "reports": "ConversionReport",
         "authoring": "AuthoringModel", "clinical-models": "ClinicalModel", "clinical-samples": "ClinicalSample",
         "scoped-manifests": "ScopedManifest", "absence-manifests": "AbsenceManifest",
         "absence-contexts": "AbsenceContext", "absence-execution": "AbsenceExecution",
         "mapping-package": "MappingWorkspacePackage",
         "mapping-revision": "MappingSetRevision",
         "mapping-evidence": "MappingEvidence",
         "mapping-request": "MappingRequest",
         "mapping-plan": "MappingPlan",
         "mapping-result": "MappingResult",
         "mapping-target": "MappingTargetPackage"}
print('import type { ' + ', '.join(types.values()) + ' } from "./contracts";')
for index, path in enumerate(map(Path, sys.argv[1:])):
    literal = json.dumps(json.loads(path.read_text(encoding="utf8")), allow_nan=False)
    print(f"const example{index}: {types[path.parent.name]} = {literal};")
PY
node contracts/typescript/node_modules/typescript/bin/tsc --noEmit --strict \
  --exactOptionalPropertyTypes --target es2022 "$temp/fixtures.ts"
node - "${fixtures[@]}" <<'JS'
const assert = require('node:assert/strict');
const files = process.argv.slice(2);
for (const path of files) {
  const tree = JSON.parse(require('node:fs').readFileSync(path, 'utf8'));
  assert.deepStrictEqual(JSON.parse(JSON.stringify(tree)), tree);
}
console.log('TypeScript checked ' + files.length + ' literals. Node preserved each JSON tree.');
JS

export DOTNET_CLI_TELEMETRY_OPTOUT=1 DOTNET_NOLOGO=1 DOTNET_CLI_WORKLOAD_UPDATE_NOTIFY_DISABLE=1
dotnet build contracts/tests/RoundTrip.csproj --artifacts-path "$temp/dotnet" \
  -p:RestoreSources="$temp" -p:NuGetAudit=false --nologo
dotnet "$temp/dotnet/bin/RoundTrip/debug/RoundTrip.dll" "${fixtures[@]}"
