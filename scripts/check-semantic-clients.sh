#!/usr/bin/env bash
# Compare embedded Java and two local CLI clients against the prebuilt discovery engine.
set -euo pipefail
cd "$(dirname "$0")/.."
test -f .cache/core/classes/org/openehr/bridge/SemanticBridge.class || {
  echo 'Build the Java core before testing semantic clients.' >&2
  exit 1
}
dependencies="$(python3 scripts/core.py classpath)"
export BRIDGE_CLASSPATH="$PWD/.cache/core/classes:$dependencies"
export DOTNET_CLI_TELEMETRY_OPTOUT=1 DOTNET_NOLOGO=1 DOTNET_CLI_WORKLOAD_UPDATE_NOTIFY_DISABLE=1

python3 - <<'PY'
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

examples = Path('examples/semantic-clients')
questionnaire = Path('mappings/openehr/reuse-demo-questionnaire.json')
catalog = Path('examples/semantic/catalog.json')
concept_map = Path('examples/semantic/concept-map.json')
template = Path('examples/poc/template.json')
cp = os.environ['BRIDGE_CLASSPATH']
cli = ['java', '-Xmx256m', '-cp', cp, 'org.openehr.bridge.Main', 'semantic-discover']


def run(command, paths):
    try:
        result = subprocess.run([*command, *paths], capture_output=True, timeout=45)
    except (OSError, subprocess.TimeoutExpired):
        sys.exit('Discovery process did not complete')
    return result.returncode, result.stdout, result.stderr


def check(clients, paths, status=None, eligible=0):
    code, out, err = run(cli, paths)
    if status:
        if code or err:
            sys.exit('Discovery CLI failed on a valid fixture')
        result = json.loads(out)
        # The equipment fixtures contain only integer number tokens. Preserve the engine's key order.
        discovery_id = result.pop('discoveryId')
        raw = json.dumps(result, ensure_ascii=False, separators=(',', ':')).encode()
        candidates = result['candidates']
        matches = [c for c in candidates if c['eligible'] is True]
        if (result['status'] != status or result['clinicalApproval'] is not False
                or hashlib.sha256(raw).hexdigest() != discovery_id or len(candidates) != 4
                or len(matches) != eligible or len({c['questionId'] for c in matches}) != eligible):
            sys.exit('Unexpected CLI discovery result')
        summary = {'status': status, 'discoveryId': discovery_id, 'candidates': 4, 'eligible': eligible,
                   'eligibleQuestions': eligible, 'clinicalApproval': False}
        wanted = (0, (json.dumps(summary, separators=(',', ':')) + '\n').encode(), b'')
    else:
        if code != 3 or b'DO-NOT-ECHO' in out + err:
            sys.exit('Unexpected CLI refusal')
        wanted = (1, b'', b'Semantic discovery refused.\n')
    for language, client in clients.items():
        if run(client, paths) != wanted:
            sys.exit(f'{language} returned unexpected output for {status or "refusal"}')
    if status:
        print(wanted[1].decode(), end='', flush=True)


with TemporaryDirectory() as directory:
    work = Path(directory)
    subprocess.run(['java', '-m', 'jdk.compiler/com.sun.tools.javac.Main', '-proc:none', '-source', '21',
                    '-target', '21', '-encoding', 'UTF-8', '-cp', cp, '-d', work, examples / 'SemanticClient.java'],
                   check=True)
    subprocess.run(['dotnet', 'build', examples / 'dotnet/SemanticClient.csproj', '--artifacts-path', work / 'dotnet',
                    f'-p:RestoreSources={work}', '-p:NuGetAudit=false', '--nologo'], check=True, stdout=sys.stderr)
    clients = {
        'Java': ['java', '-Xmx256m', '-cp', f'{work}:{cp}', 'SemanticClient'],
        'Node.js': ['node', examples / 'client.mjs'],
        '.NET': ['dotnet', work / 'dotnet/bin/SemanticClient/debug/SemanticClient.dll'],
    }
    check(clients, [questionnaire, catalog, concept_map, template], 'proposed', 2)
    check(clients, [questionnaire, catalog, '-', template], 'unresolved')

    invalid = work / 'DO-NOT-ECHO input.json'
    # Still valid JSON, but no longer the exact bytes pinned by the catalog.
    invalid.write_bytes(template.read_bytes() + b'\n')
    check(clients, [questionnaire, catalog, concept_map, invalid])
    invalid.write_bytes(b'{"resourceType":"QuestionnaireResponse","id":"DO-NOT-ECHO","status":"completed"}')
    check(clients, [invalid, catalog, concept_map, template])
PY
