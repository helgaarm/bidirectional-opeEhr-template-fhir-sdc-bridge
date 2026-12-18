"""Verify recorded comparison integrity and summarize the same-fixture observations."""
import hashlib
import json
from pathlib import Path

root = Path(__file__).resolve().parents[1]
raw = (root / 'comparison/fixtures/manifest.json').read_bytes()
manifest = json.loads(raw)

def subset(expected, observed):
    if isinstance(expected, dict):
        return isinstance(observed, dict) and all(k in observed and subset(v, observed[k]) for k,v in expected.items())
    if isinstance(expected, list):
        return isinstance(observed, list) and len(expected) == len(observed) and all(subset(a,b) for a,b in zip(expected,observed))
    return expected == observed

summary = {'scope': 'ADL 1.4-era OPT XML v1, not namespace v2 or full clinical conformance',
           'fixtureManifestSha256': hashlib.sha256(raw).hexdigest(), 'runners': []}
for name in ('java', 'typescript', 'dotnet'):
    payload = (root / f'comparison/results/{name}.json').read_bytes()
    result = json.loads(payload)
    assert result['fixtureManifestSha256'] == summary['fixtureManifestSha256'], 'manifest mismatch'
    cases = {c['id']: c for c in result['cases']}
    assert len(cases) == len(result['cases']) == len(manifest['cases'])
    counts = {'runner': name, 'resultSha256': hashlib.sha256(payload).hexdigest(),
              'validCases': 0, 'matchingTargetedNodes': 0, 'invalidNativeAccepts': [],
              'nativeRejected': [], 'wrapperBlocked': [], 'schemaBlocked': [], 'projectionErrors': []}
    for fixture in manifest['cases']:
        c = cases[fixture['id']]
        assert c['inputSha256'] == fixture['sha256'], 'input mismatch'
        if fixture['expect']['parse'] == 'accepted':
            assert c['native']['status'] == 'accepted', 'unexpected valid-input rejection'
            counts['validCases'] += 1
            for field in ('templateId', 'rootRmType'):
                if field in fixture['expect']:
                    assert c['observed'][field] == fixture['expect'][field]
            nodes = {n['path']: n for n in c['observed']['nodes']}
            assert len(nodes) == len(c['observed']['nodes'])
            for node in fixture['expect']['nodes']:
                assert subset(node, nodes[node['path']]), f'{name} {fixture["id"]}: constraint mismatch'
                counts['matchingTargetedNodes'] += 1
        elif c['native']['status'] == 'accepted':
            counts['invalidNativeAccepts'].append(c['id'])
        if c['native']['status'] == 'rejected': counts['nativeRejected'].append(c['id'])
        if c['guard']['status'] == 'rejected':
            assert c['native']['status'] == 'not-run'
            counts['wrapperBlocked'].append(c['id'])
        if c.get('xmlBeansValidation') == 'invalid': counts['schemaBlocked'].append(c['id'])
        if c.get('webTemplate', {}).get('status') == 'error': counts['projectionErrors'].append(c['id'])
    summary['runners'].append(counts)
print(json.dumps(summary, indent=2))
