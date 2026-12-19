"""Offline reconciliation of reviewed Java archive, Maven declaration and source evidence."""
import argparse
import csv
from hashlib import sha256
import io
import json
import os
from pathlib import Path
import re
import stat
import sys
from xml.etree import ElementTree
from zipfile import BadZipFile, ZipFile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
sys.path.insert(0, str(ROOT / 'scripts'))
import locked_jars

REVIEWED_SHA256 = '2b3c431e47b5ebc2e87ffcad23e02c603b9bb42c684a0ab9b6e394c6c343e557'
LOCKS = {'core': 'core/dependencies.sha256', 'reader-java': 'comparison/java/runtime.tsv',
         'instance-test': 'validation/instances/openehr/runtime.tsv'}
SIZES = {'core': 7, 'reader-java': 77, 'instance-test': 4}
LEGAL = re.compile(r'(?i)(?:^|[-_.])(licen[cs]es?|notices?|third[-_]?party|copying|copyright|'
                   r'credits|authors|attributions?|legal|terms|patents?|[alm]?gpl|[em]pl|bsd|mit)(?:$|[-_.])')
BINARY = re.compile(r'(?i)\.(?:jar|zip|war|ear|aar|tar|gz|rar|7z|so(?:\.\d+)*|dll|dylib|exe|jnilib|wasm)$')
MIB = locked_jars.MIB


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def digest(data):
    return sha256(data).hexdigest()


def unique(pairs):
    value = dict(pairs)
    require(len(value) == len(pairs), 'Duplicate key')
    return value


def identity(relative):
    *namespace, artifact, version, name = relative.split('/')
    require(namespace and re.fullmatch(r'[\w.-]+(?:/[\w.-]+)+', relative)
            and all(p not in ('.', '..') for p in relative.split('/')), 'Invalid Maven path')
    match = re.fullmatch(re.escape(artifact + '-' + version) + r'(?:-([\w.-]+))?\.jar', name)
    require(match, 'Unexpected classifier')
    return (f'pkg:maven/{".".join(namespace)}/{artifact}@{version}'
            + ('?classifier=' + match[1] if match[1] else ''))


def locked(read=lambda path: (ROOT / path).read_bytes()):
    inputs, rows = {}, {}
    for scope, file in LOCKS.items():
        data = read(file)
        inputs[file] = digest(data)
        lines = data.decode().splitlines()
        if scope != 'core':
            require(lines.pop(0) == 'jar\tsha256\tselectedParent\tdeclaredLicences\tlicencePom',
                    'Unexpected Maven lock header')
        require(len(lines) == SIZES[scope], 'Unexpected lock size')
        for line in lines:
            if scope == 'core':
                pin, relative = line.split()
            else:
                relative, pin, _, label, pom = line.split('\t')
            key = identity(relative)
            require(re.fullmatch('[a-f0-9]{64}', pin), 'Missing digest')
            item = rows.setdefault(key, {'sha256': pin, 'jar': relative, 'uses': []})
            require(item['sha256'] == pin and item['jar'] == relative and scope not in item['uses'],
                    'Duplicate or conflicting dependency')
            item['uses'].append(scope)
            if scope != 'core':
                item.update(declaration=label, licencePom=pom)
    require(len(rows) == 87, 'Unexpected overlap')
    return inputs, rows


def properties(name, data):
    fields = unique([line.split('=', 1) for line in data.decode().splitlines()
                    if line and not line.startswith('#')])
    group, artifact, version = (fields[k] for k in ('groupId', 'artifactId', 'version'))
    require(name == f'META-INF/maven/{group}/{artifact}/pom.properties', 'Embedded identity mismatch')
    return f'pkg:maven/{group}/{artifact}@{version}'


def inspect(archive, purl, patterns):
    names = sorted(i.filename for i in archive.infolist() if not i.is_dir())
    require(len(names) == len(set(names)), 'Duplicate archive path')
    require(not any(BINARY.search(n) for n in names), 'Review nested archives or binaries')
    files, modules, embedded = {}, {}, {}
    for name in names:
        if LEGAL.search(name.rsplit('/', 1)[-1]) and not name.endswith('.class'):
            files[name] = digest(archive.read(name))
        if name.endswith('/pom.properties'):
            raw = archive.read(name)
            key = properties(name, raw)
            pom = name.removesuffix('properties') + 'xml'
            modules[key] = ElementTree.fromstring(archive.read(pom))
            if key != purl.partition('?')[0]:
                embedded[key] = {'propertiesSha256': digest(raw), 'pomSha256': digest(archive.read(pom))}
    require({n for n in names if n.endswith('/pom.xml')} ==
            {n.removesuffix('properties') + 'xml' for n in names if n.endswith('/pom.properties')},
            'Unpaired POM')
    require(not modules or purl.partition('?')[0] in modules, 'Outer metadata mismatch')
    # Only record additional dependency coordinates where a reviewed relocation has matching bytes.
    groups = {}
    for label, pattern in patterns.items():
        members = [n for n in names if re.search(pattern, n)]
        require(members, 'Missing embedded material')
        groups[label] = {'count': len(members), 'sha256': digest(b''.join(
            n.encode() + b'\0' + sha256(archive.read(n)).digest() for n in members))}
        if not label.startswith('pkg:maven/') or label in embedded:
            continue
        sources = set()
        for source, pom in modules.items():
            for dep in pom.findall('./{*}dependencies/{*}dependency'):
                group, artifact, version = (dep.findtext('{*}' + field) for field in
                                            ('groupId', 'artifactId', 'version'))
                if label == f'pkg:maven/{group}/{artifact}@{version}':
                    sources.add(source)
        require(len(sources) == 1, 'Relocated version lacks an unambiguous POM dependency')
        embedded[label] = {'dependencyIn': next(iter(sources))}
    require(embedded.keys() <= groups.keys(), 'Unreviewed embedded module')
    manifest = archive.read('META-INF/MANIFEST.MF').replace(b'\r\n', b'\n').split(b'\n\n', 1)[0]
    terms = [line for line in manifest.replace(b'\n ', b'').decode().splitlines()
             if re.match(r'(?i)Bundle-(?:License|Copyright):', line)]
    return {'members': len(names), 'classes': sum(n.endswith('.class') for n in names),
            'hasIdentity': bool(modules), 'files': files,
            **({'manifest': terms} if terms else {}), **({'embedded': embedded} if embedded else {}),
            **({'material': groups} if groups else {})}


def pinned(path, expected, limit):
    require(path.is_absolute() and path.resolve() == path, 'Invalid cache path')
    with os.fdopen(os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK), 'rb') as stream:
        info = os.fstat(stream.fileno())
        require(stat.S_ISREG(info.st_mode) and 0 < info.st_size <= limit, 'Invalid cache file')
        data = stream.read(limit + 1)
        require(len(data) == info.st_size and digest(data) == expected, 'Pinned bytes changed')
        return data


def observe(rows, patterns, m2, comparison):
    roots = {'core': m2, 'reader-java': comparison / 'java-m2', 'instance-test': comparison / 'instance-sdk'}
    results = {}
    for key, item in rows.items():
        for use in item['uses']:
            path = locked_jars.artifact(roots[use], item['jar'])
            data = pinned(path, item['sha256'], (8 if use == 'core' else 32) * MIB)
            stream = io.BytesIO(data)
            locked_jars.check_manifest(stream, path, item['sha256'])
        with ZipFile(stream) as archive:
            results[key] = inspect(archive, key, patterns.get(key, {}))
    return results


def declaration(key, load):
    group, name = key.removeprefix('pkg:maven/').partition('?')[0].split('/')
    artifact, version = name.split('@')
    for _ in range(12):
        path = f'{group.replace(".", "/")}/{artifact}/{version}/{artifact}-{version}.pom'
        require(re.fullmatch(r'(?:[\w-][\w.-]*/)+[\w-][\w.-]*\.pom', path), 'Invalid POM path')
        model = ElementTree.fromstring(load(path))
        names = model.findall('./{*}licenses/{*}license/{*}name')
        if names:
            return {'declaration': '; '.join(' '.join(n.text.split()) for n in names), 'licencePom': path}
        parent = model.find('{*}parent')
        require(parent is not None, 'No declaration in chain')
        group, artifact, version = (parent.findtext('{*}' + n) for n in ('groupId', 'artifactId', 'version'))
    raise ValueError('Excessive parent chain')


def verify_references(report, cache):
    pins = report['references']
    seen = set()

    def load(path):
        seen.add(path)
        return pinned(cache / path, pins[path], 8 * MIB)

    for key, item in report['archives'].items():
        require(declaration(key, load).items() <= item.items(), 'Maven declaration mismatch')
    for path, source in report['sourceReview'].items():
        with ZipFile(io.BytesIO(load(path))) as archive:
            actual = {name: digest(archive.read(name)) for name in source['members']}
            require(actual == source['members'], 'Reviewed source member changed')
    require(seen == pins.keys(), 'Unused reference')


def verify_supply(archives, read):
    folder = 'validation/readiness/supply/'
    components = json.loads(read(folder + 'bridge.cdx.json'), object_pairs_hook=unique)['components']
    queue = csv.DictReader(io.StringIO(read(folder + 'licences.tsv').decode()), delimiter='\t')
    sbom = unique([(row['purl'], row) for row in components if row['purl'] in archives])
    labels = unique([(row['purl'], row) for row in queue if row['purl'] in archives])
    require(archives.keys() == sbom.keys() == labels.keys(), 'Missing supply record')
    for key, item in archives.items():
        label = item['declaration']
        uses = item['uses']
        if 'core' in uses and label in ('Apache License Version 2.0', 'Apache License, Version 2.0',
                                        'The Apache Software License, Version 2.0'):
            label = 'Apache-2.0'
        component = sbom[key]
        require(component['hashes'] == [{'alg': 'SHA-256', 'content': item['sha256']}]
                and [p['value'] for p in component['properties'] if p['name'] == 'bridge:use'] == uses
                and labels[key]['uses'].split(',') == uses, 'Inconsistent inventory pin or uses')
        require(labels[key]['declaration'] == label
                and component['licenses'] in ([{'license': {'name': label}}], [{'license': {'id': label}}]),
                'Inconsistent declaration')


def verify(report, read=lambda path: (ROOT / path).read_bytes()):
    inputs, rows = locked(read)
    archives = report['archives']
    require(inputs == report['locks'] and rows.keys() == archives.keys(), 'Stale lock inventory')
    files, embedded = set(), set()
    for key, item in archives.items():
        require(rows[key].items() <= item.items(), 'Stale pin or declaration')
        files.update(item['files'].values())
        embedded.update(item.get('embedded', {}))
        patterns = report['patterns'].get(key, {})
        require(item.get('material', {}).keys() == patterns.keys()
                and item.get('embedded', {}).keys() == {p for p in patterns if p.startswith('pkg:maven/')},
                'Missing material review')
        require(item['licencePom'] in report['references'] and item['declaration'], 'Missing declaration')
    require(files == report['fileReview'].keys(), 'Missing notice review')
    require(sorted(embedded) == report['embeddedPurls'], 'Missing embedded identity')
    require(report['patterns'].keys() <= archives.keys() and report['findings'].keys() <= archives.keys(),
            'Unbound finding')
    require(report['sourceReview'].keys() == {p for p in report['references'] if p.endswith('.jar')},
            'Missing source review')
    for path, source in report['sourceReview'].items():
        key = source['purl']
        require(key in archives or key in embedded, 'Unbound source review')
        require(source['members'] and source['finding'] and identity(path) == key + '?classifier=sources',
                'Source identity mismatch')
    require(report['redistribution'] == 'blocked', 'Invalid decision')
    verify_supply(archives, read)
    return rows


def reviewed(data):
    require(digest(data) == REVIEWED_SHA256, 'Review Java evidence changes before updating the pin')
    return json.loads(data, object_pairs_hook=unique)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--archives', action='store_true', help='Inspect the three private JAR caches')
    parser.add_argument('--references', type=Path, help='Check local POM and source archive references')
    parser.add_argument('--list-references', action='store_true', help='List Maven Central paths and pins')
    args = parser.parse_args()
    report = reviewed((HERE / 'evidence.json').read_bytes())
    rows = verify(report)
    if args.archives:
        observed = observe(rows, report['patterns'], Path(os.environ['BRIDGE_M2']),
                           Path(os.environ['COMPARISON_CACHE']))
        for key, details in observed.items():
            expected = {k: v for k, v in report['archives'][key].items()
                        if k not in ('jar', 'sha256', 'uses', 'declaration', 'licencePom')}
            require(details == expected, 'Archive evidence changed')
    if args.references:
        verify_references(report, args.references)
    if args.list_references:
        for path, checksum in report['references'].items():
            print(checksum, path, sep='  ')
    else:
        print(f'{len(rows)} Java archives, {len(report["embeddedPurls"])} embedded Maven identities, '
              'redistribution blocked')


if __name__ == '__main__':
    try:
        main()
    except (KeyError, TypeError, ValueError, OSError, ElementTree.ParseError, BadZipFile) as error:
        sys.exit(str(error) if isinstance(error, ValueError) else 'Incomplete Java review')
