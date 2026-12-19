#!/usr/bin/env bash
# Compare local SDC consumers using the already built core and offline dependencies.
set -euo pipefail
cd "$(dirname "$0")/.."
test -f .cache/core/classes/org/openehr/bridge/SdcBridge.class || {
  echo 'Build the Java core before testing SDC clients.' >&2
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
from decimal import Decimal
import subprocess
import sys
from tempfile import TemporaryDirectory

examples = Path('examples/sdc-clients')
fixtures = Path('examples/sdc')
cp = os.environ['BRIDGE_CLASSPATH']


def check(clients, operation, path, expected=None):
    stdout = (json.dumps(expected, separators=(',', ':')) + '\n').encode() if expected else b''
    wanted = (0, stdout, b'') if expected else (1, b'', b'SDC request refused.\n')
    for language, client in clients.items():
        try:
            result = subprocess.run([*client, operation, path], capture_output=True, timeout=45)
        except (OSError, subprocess.TimeoutExpired):
            sys.exit(f'{language} SDC client did not complete')
        if (result.returncode, result.stdout, result.stderr) != wanted:
            sys.exit(f'{language} returned unexpected output for {operation}')
    if expected:
        print(stdout.decode(), end='', flush=True)


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def compact(value):
    # Fixtures use plain decimals. Keep the original scale when emitting number tokens.
    if isinstance(value, Decimal):
        return str(value)
    if isinstance(value, list):
        return '[' + ','.join(map(compact, value)) + ']'
    if isinstance(value, dict):
        return '{' + ','.join(json.dumps(k) + ':' + compact(v) for k, v in value.items()) + '}'
    return json.dumps(value, ensure_ascii=False)


with TemporaryDirectory() as directory:
    work = Path(directory)
    subprocess.run(['java', '-m', 'jdk.compiler/com.sun.tools.javac.Main', '-proc:none', '-source', '21',
                    '-target', '21', '-encoding', 'UTF-8', '-cp', cp, '-d', work,
                    'examples/notice/BridgeNotice.java', examples / 'SdcClient.java'],
                   check=True)
    subprocess.run(['dotnet', 'build', examples / 'dotnet/SdcClient.csproj', '--artifacts-path', work / 'dotnet',
                    f'-p:RestoreSources={work}', '-p:NuGetAudit=false', '--nologo'], check=True, stdout=sys.stderr)
    clients = {
        'Java': ['java', '-Xmx256m', '-cp', f'{work}:{cp}', 'SdcClient'],
        'Node.js': ['node', examples / 'client.mjs'],
        '.NET': ['dotnet', work / 'dotnet/bin/SdcClient/debug/SdcClient.dll'],
    }
    for op, folder, suffix, traces in [
        ('populate', 'population/measurements', '', 8),
        ('observations', 'observations', '', 7),
        ('observations', 'observations', '-stu3', 7),
    ]:
        request = fixtures / folder / f'request{suffix}.json'
        resource = json.loads((fixtures / folder / f'resource{suffix}.json').read_bytes(), parse_float=Decimal)
        if op == 'populate':
            # The population writer emits authored before subject in its compact response.
            fields = ('resourceType', 'questionnaire', 'status', 'authored', 'subject', 'item')
            if resource.keys() != set(fields):
                sys.exit('Unexpected population fixture fields')
            resource = {k: resource[k] for k in fields}
        target_bytes = compact(resource).encode()
        if b'171.20' not in target_bytes:
            sys.exit('Expected a scaled measurement in every SDC target')
        expected = {
            'status': 'review', 'operation': op, 'sdcVersion': '3.0.0' if suffix else '4.0.0',
            'target': resource['resourceType'], 'traceEntries': traces,
            'sourceSha256': digest(request.read_bytes()), 'targetSha256': digest(target_bytes),
        }
        if op == 'populate':
            expected['conversionWarningCode'] = 'BRIDGE_CONVERSION_REVIEW'
        check(clients, op, request, expected)

    # Mutate only the response's first Quantity. The pinned Questionnaire and mapping stay intact.
    raw = (fixtures / 'observations/request.json').read_bytes()
    head, marker, tail = raw.partition(b'"valueQuantity":')
    if not marker or tail.count(b'"cm"') != 4:
        sys.exit('Expected two synthetic quantities')
    invalid = work / 'DO-NOT-ECHO input.json'
    invalid.write_bytes(head + marker + tail.replace(b'"cm"', b'"kg"', 2))
    check(clients, 'observations', invalid)
    invalid.write_bytes(b'{"DO-NOT-ECHO": true}')
    check(clients, 'populate', invalid)
PY
