#!/usr/bin/env python3
"""Review locked, public dependency coordinates locally. Only --scan contacts OSV."""
import argparse
from collections import Counter, defaultdict
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import re
import sys
from urllib.request import HTTPRedirectHandler, Request, build_opener
from xml.etree import ElementTree
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
MANIFEST = 'validation/readiness/advisories/validator-classpath.txt'
HL7 = 'scripts/hl7-validator.lock.json'
ENDPOINT = 'https://api.osv.dev/v1/querybatch'
BATCH_SIZE = 100
# Verbatim advisory evidence at 0038b74fb0364858ad98e4e394d8eaf59e0b0a88.
BASELINE = 'validation/readiness/advisories/baseline.json'
BASELINE_SHA256 = '1de2117c11379052f664294f5ac5bca9f949397f1af223bc1a300a2ae4b5a611'
# Binds the ordered list of public coordinates, input digests and scope counts.
# Review new coordinates locally before changing this.
REVIEWED_SHA256 = 'a673f48cc6fa62991aac11074c86fa0f1e0693920031c5afa36ac53ad3ba072e'
RETIRED = ROOT / 'validation/helsenorge/refero/structor'
EMBEDDED = {'embedded-java': 'java', 'embedded-validator': 'validator', 'wheel-crates': 'wheels'}
NPM = {
    'web': 'web-dev',
    'contracts/typescript': 'contracts',
    'comparison/typescript': 'comparison-ts',
    'validation/helsenorge/refero': 'refero',
    'validation/helsenorge/structor': 'structor-mapper',
}
REQUIRED_SCOPES = {
    'core', 'web', 'web-dev', 'readers', 'instance-checks', 'schema-checks', 'contracts',
    'comparison-ts', 'comparison-net', 'refero', 'structor-mapper', 'build', 'actions',
    'validator', 'validator-classpath', 'baseline', *EMBEDDED,
}
# Public tags for actual workflow pins, checked against GitHub on 2026-12-18.
ACTIONS = {
    'actions/checkout@11d5960a326750d5838078e36cf38b85af677262': '4.4.0',
    'actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1': '7.0.1',
    'actions/setup-node@49933ea5288caeca8642d1e84afbd3f7d6820020': '4.4.0',
    'actions/setup-node@8fccf151e3ba8038c300f83b40c8fd1e94f9c5ce': '7.2.0',
    'actions/setup-dotnet@0f4a354dd5547a28c70b7853dbd95d5b67886e73': '6.1.0',
    'actions/setup-java@d1374f8ac74474200d16ef8ecee22c7ae7a51880': '6.3.0',
    'actions/setup-python@6d4fd22b20465ccc0f7354476588e8df7c9ca0e0': '7.1.0',
}


class Incomplete(ValueError):
    """Safe diagnostic with a fixed message and no input text."""


def require(condition, error):
    if not condition:
        raise Incomplete(error)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def encode(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':')).encode()


def unique(pairs):
    value = dict(pairs)
    require(len(value) == len(pairs), 'ambiguous response')
    return value


def classpath(jar):
    """Extract the declared classpath only from a digest-checked local CLI."""
    pin = json.loads((ROOT / HL7).read_bytes())['validator']
    require(not jar.is_symlink() and jar.is_file(), 'missing validator')
    with jar.open('rb') as f:
        require(hashlib.file_digest(f, 'sha256').hexdigest() == pin['sha256'],
                'validator digest mismatch')
        with ZipFile(f) as archive:
            manifest = archive.read('META-INF/MANIFEST.MF').decode()
    fields = manifest.replace('\r\n ', '').splitlines()
    value, = [line.removeprefix('Class-Path: ') for line in fields if line.startswith('Class-Path: ')]
    return '\n'.join([pin['sha256'], *value.split()]) + '\n'


def maven(path):
    *group, artifact, version, jar = path.split('/')
    require(group and jar.startswith(artifact + '-' + version) and jar.endswith('.jar'),
            'unexpected Maven path')
    return 'Maven', '.'.join(group) + ':' + artifact, version


def coordinates(read):
    for line in read('core/dependencies.sha256').splitlines():
        checksum, jar = line.split()
        require(re.fullmatch('[0-9a-f]{64}', checksum), 'missing JAR checksum')
        yield 'core', maven(jar)
    for scope, folder in [('readers', 'comparison/java'), ('instance-checks', 'validation/instances/openehr')]:
        for line in read(folder + '/runtime.tsv').splitlines()[1:]:
            jar, checksum, *_ = line.split('\t')
            require(re.fullmatch('[0-9a-f]{64}', checksum), 'missing JAR checksum')
            yield scope, maven(jar)

    for folder, scope in NPM.items():
        lock = json.loads(read(folder + '/package-lock.json'))
        require(lock['lockfileVersion'] == 3, 'unexpected npm lock format')
        for key, package in lock['packages'].items():
            if not key:  # Never query the private project root.
                continue
            name = key.rsplit('node_modules/', 1)[1]
            require(package['integrity'] and package['resolved'].startswith(
                f'https://registry.npmjs.org/{name}/-/'), 'expected a public npm dependency')
            runtime = folder == 'web' and not (package.get('dev') or package.get('devOptional'))
            yield 'web' if runtime else scope, ('npm', name, package['version'])

    nuget = json.loads(read('comparison/dotnet/packages.lock.json'))['dependencies']
    for target in nuget.values():
        for name, package in target.items():
            require(package['contentHash'], 'missing NuGet digest')
            yield 'comparison-net', ('NuGet', name, package['resolved'])

    for line in read('scripts/schema-requirements.txt').splitlines():
        if line and not line.startswith('#'):
            name, version = re.fullmatch(r'([\w.-]+)==([\w.-]+) --hash=sha256:[a-f0-9]{64}', line).groups()
            yield 'schema-checks', ('PyPI', name, version)
    for plugin in ElementTree.fromstring(read('core/pom.xml')).findall('./{*}build/{*}plugins/{*}plugin'):
        group, artifact, version = (plugin.findtext('{*}' + k) for k in ('groupId', 'artifactId', 'version'))
        yield 'build', ('Maven', group + ':' + artifact, version)

    pin = json.loads(read(HL7))['validator']
    checksum, *jars = read(MANIFEST).splitlines()
    require(checksum == pin['sha256'] and jars, 'regenerate validator metadata')
    yield 'validator', ('Maven', 'ca.uhn.hapi.fhir:org.hl7.fhir.validation.cli', pin['version'])
    for jar in jars:
        yield 'validator-classpath', maven(jar)

    # These identities come from the reviewed binary inspections, not the
    # dependency resolution. Retain overlaps with every other affected scope.
    for scope, family in EMBEDDED.items():
        purls = json.loads(read(scope))
        require(purls and purls == sorted(set(purls)), 'review embedded identities')
        for purl in purls:
            if family == 'wheels':
                name, version = re.fullmatch(r'pkg:cargo/([\w-]+)@([\d.]+)', purl).groups()
                yield scope, ('crates.io', name, version)
            else:
                group, name, version = re.fullmatch(r'pkg:maven/([\w.-]+)/([\w.-]+)@([\w.-]+)', purl).groups()
                yield scope, ('Maven', group + ':' + name, version)

    for action in read('workflow-pins').splitlines():
        require(action in ACTIONS, 'unreviewed action revision')
        yield 'actions', ('GitHub Actions', action.split('@')[0], ACTIONS[action])


def source(path):
    if path in EMBEDDED:
        data = (HERE.parent / 'rights' / EMBEDDED[path] / 'evidence.json').read_bytes()
        return encode(json.loads(data, object_pairs_hook=unique)['embeddedPurls'])
    if path == 'workflow-pins':
        pins = set()
        for workflow in (ROOT / '.github/workflows').glob('*.y*ml'):
            pins.update(re.findall(r'(?m)^\s*(?:-\s*)?uses:\s+(\S+)', workflow.read_text()))
        return '\n'.join(sorted(pins)).encode()
    return (ROOT / path).read_bytes()


def inventory(load=source):
    inputs = {}

    def read(path):
        data = load(path)
        inputs[path] = digest(data)
        return data.decode()

    for name in ('package.json', 'package-lock.json'):
        require(not (RETIRED / name).exists() and not (RETIRED / name).is_symlink(),
                'retired renderer found, review scan scope')
    previous = read(BASELINE)
    require(inputs[BASELINE] == BASELINE_SHA256, 'baseline report changed')
    controls = {(hit['ecosystem'], hit['name'], hit['version']): set(hit['ids'])
                for hit in json.loads(previous)['matches']}
    scopes, counts = defaultdict(set), Counter()
    for scope, coordinate in coordinates(read):
        scopes[coordinate].add(scope)
        counts[scope] += 1
    # A reintroduced version keeps every active scope, even as a control.
    for coordinate in controls:
        scopes[coordinate].add('baseline')
    counts['baseline'] = len(controls)
    require(set(counts) == REQUIRED_SCOPES, 'missing or unexpected scan scope')
    ordered = sorted(scopes)
    # Put a known-positive query in every batch so a blank batch fails.
    for start, control in zip(range(0, len(ordered), BATCH_SIZE), sorted(controls)):
        index = ordered.index(control)
        ordered[start], ordered[index] = ordered[index], ordered[start]
    queries = [{'package': {'ecosystem': eco, 'name': name}, 'version': version}
               for eco, name, version in ordered]
    return {'sha256': inputs, 'entries': dict(counts), 'queries': len(queries),
            'querySha256': digest(encode(queries))}, scopes, queries, controls


class RefuseRedirects(HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


def post(batch):
    request = Request(ENDPOINT, encode({'queries': batch}), {'Content-Type': 'application/json'})
    with build_opener(RefuseRedirects()).open(request, timeout=25) as response:
        require(response.status == 200 and response.headers.get_content_type() == 'application/json',
                'unexpected HTTP response')
        data = response.read(1024 * 1024 + 1)
        require(len(data) <= 1024 * 1024, 'oversized response')
        return json.loads(data, object_pairs_hook=unique)


def parse(reply, expected):
    require(isinstance(reply, dict) and set(reply) == {'results'} and
            isinstance(reply['results'], list) and len(reply['results']) == expected,
            'incomplete batch response')
    hits = []
    for result in reply['results']:
        # OSV returns {} for zero matches. Pagination and error objects cannot
        # be treated as complete results.
        require(isinstance(result, dict) and set(result) <= {'vulns'} and
                isinstance(result.get('vulns', []), list), 'invalid or paginated result')
        ids = set()
        for item in result.get('vulns', []):
            require(isinstance(item, dict) and set(item) == {'id', 'modified'} and
                    isinstance(item['id'], str) and re.fullmatch('[A-Za-z0-9._-]{1,128}', item['id']) and
                    isinstance(item['modified'], str) and datetime.fromisoformat(item['modified']).tzinfo and
                    item['id'] not in ids,
                    'invalid advisory metadata')
            ids.add(item['id'])
        hits.append(sorted(ids))
    return hits


def scan(load=source, send=post):
    record, scopes, queries, controls = inventory(load)
    require(digest(encode(record)) == REVIEWED_SHA256 and 0 < len(queries) <= 500,
            'review public coordinates before sending')
    matches = []
    for start in range(0, len(queries), BATCH_SIZE):
        batch = queries[start:start + BATCH_SIZE]
        results = parse(send(batch), len(batch))
        for query, ids in zip(batch, results, strict=True):
            name, version = query['package']['name'], query['version']
            eco = query['package']['ecosystem']
            key = (eco, name, version)
            if key in controls:
                require(controls[key].issubset(ids), 'baseline controls missing')
            if ids:
                matches.append({'ecosystem': eco, 'name': name, 'version': version,
                                'scopes': sorted(scopes[key]), 'ids': ids})
    return {**record, 'source': ENDPOINT, 'checkedAt': datetime.now(timezone.utc).isoformat(timespec='seconds'),
            'matches': matches}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_mutually_exclusive_group(required=True)
    modes.add_argument('--plan', action='store_true', help='locally inspect proposed queries and digests')
    modes.add_argument('--classpath', type=Path, help='read metadata from the pinned local validator JAR')
    modes.add_argument('--scan', action='store_true', help='query OSV and report current and baseline matches')
    args = parser.parse_args()
    if args.classpath:
        print(classpath(args.classpath), end='')
    elif args.plan:
        record, _, queries, _ = inventory()
        print(json.dumps({**record, 'reviewSha256': digest(encode(record)), 'coordinatesForReview': queries},
                         sort_keys=True, indent=2))
    else:
        report = scan()
        print(json.dumps(report, sort_keys=True, indent=2))
        return int(any(hit['scopes'] != ['baseline'] for hit in report['matches']))
    return 0


if __name__ == '__main__':
    try:
        sys.exit(main())
    except Exception as error:
        # Errors may contain private paths, input text or remote response bodies.
        reason = str(error) if isinstance(error, Incomplete) else type(error).__name__
        print('Advisory assessment incomplete (' + reason + ')', file=sys.stderr)
        sys.exit(2)
