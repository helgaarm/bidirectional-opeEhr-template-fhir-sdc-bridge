"""Offline Norwegian CKM snapshot. Read pinned public assets only. No automatic mappings."""
import argparse
from collections import Counter
import csv
import io
import json
import os
from pathlib import Path, PurePosixPath
import re
import stat
import sys
import tarfile
from xml.etree import ElementTree as ET

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import terms
from terms import digest, require

LOCK = json.loads((HERE / 'sources.json').read_bytes())
ARCHIVE = 'arketyper-no.tgz'
NATIONAL = '1078.66.3'
REMOTE = '1078.66.2'
MB = 1024 * 1024
NS = '{openEHR/v1/Template}'


def pinned(path, name):
    return checked_bytes(path, LOCK['sources'][name]['sha256'])


def checked_bytes(path, expected, *, comparison=None):
    with os.fdopen(os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK), 'rb') as stream:
        info = os.fstat(stream.fileno())
        require(stat.S_ISREG(info.st_mode) and 0 < info.st_size <= 5 * MB, "Invalid cached file")
        data = stream.read(5 * MB + 1)
    compared = data if comparison is None else comparison(data)
    require(digest(compared) == expected, "Changed source. Review a new snapshot separately")
    return data


def members(path):
    # Authenticate the entire snapshot before decompressing. Never extract archive paths.
    blob = pinned(path, ARCHIVE)
    prefix = 'ckm-' + LOCK['archiveCommit']
    total, seen = 0, set()
    with tarfile.open(fileobj=io.BytesIO(blob), mode='r|gz') as tar:
        for item in tar:
            key = PurePosixPath(item.name)
            require(key.parts[0] == prefix and '..' not in key.parts, "Unexpected archive root")
            if item.isdir():
                continue
            total += item.size
            require(item.isfile() and item.size <= MB and total <= 20 * MB and key not in seen,
                    "Unexpected archive member")
            seen.add(key)
            if key.parts[1:] == ('README.md',):
                continue
            require(key.parts[1] in ('local', 'remote') and key.suffix in ('.adl', '.oet'), "Unknown model")
            yield key, tar.extractfile(item).read()


def catalogue(rows, size, kind):
    require(len(rows) == size and len({r['cid'] for r in rows}) == size
            and len({r['resourceMainId'] for r in rows}) == size, "Partial or duplicate catalogue")
    result = {}
    for r in rows:
        require(r['resourceType'] == kind and r['cidSubdomain'] in {NATIONAL, REMOTE}
                and r['resourceMainId'] not in result, "Ambiguous catalogue identity")
        if r['status'] != 'INITIAL':
            result[r['resourceMainId']] = r
    return result


def link(resource, key):
    remote = resource['cidSubdomain'] == REMOTE
    require(remote == bool(resource.get('isRemote')) == (key.parts[1] == 'remote')
            and resource['versionAsset'] == resource['versionAssetLatest'], "Scope or version discrepancy")
    kind, suffix = ('archetypes', 'adl') if key.suffix == '.adl' else ('templates', 'oet')
    cid, asset = resource['cid'], resource['versionAsset']
    require(re.fullmatch(r'1078\.(?:36|60)\.\d+', cid) and type(asset) is int and asset > 0,
            "Unexpected resource identifier")
    return {'scope': 'remote' if remote else 'national', 'cid': cid,
            'asset': asset, 'status': resource['status'],
            'ckmExport': f'https://arketyper.no/ckm/rest/v1/{kind}/{cid}/{suffix}?asset-version={asset}'}


def template(data, records, models, key):
    # Only called with bytes from a digest-verified archive. No DTD or entity processing.
    text = data.decode('utf-8-sig')
    require('<!DOCTYPE' not in text and '<!ENTITY' not in text, "Forbidden XML declaration")
    root = ET.fromstring(text)
    require(root.tag == NS + 'template', "Unexpected OET namespace")
    uid = root.findtext(NS + 'id')
    record = records.pop(uid)
    properties = {}
    for item in root.findall(f'{NS}description/{NS}other_details/{NS}item'):
        k, v = item.findtext(NS + 'key'), item.findtext(NS + 'value')
        if k in ('original_language', 'sem_ver', 'build_uid'):
            require(properties.setdefault(k, v) == v, "Conflicting template properties")
    if record.get('buildUid'):
        require(record['buildUid'] == properties.get('build_uid'), "Template build changed")
    language = properties.get('original_language')
    require(language in (None, 'ISO_639-1::nb'), "Unreviewed OET language")
    checks = Counter()
    for entry in root.findall(NS + 'integrity_checks'):
        stamp, = entry.findall(NS + 'digest')
        require(stamp.get('id') == 'MD5-CAM-1.0.1' and re.fullmatch('[A-Fa-f0-9]{32}', stamp.text),
                "Unknown OET check")
        source = models.get(entry.attrib['archetype_id'])
        if source is None:
            checks['absent'] += 1
        elif source['cam'].upper() == stamp.text.upper():
            checks['equal'] += 1
        else:
            checks['different'] += 1
    return {**link(record, key), 'id': uid, 'sha256': digest(data),
            'root': root.find(NS + 'definition').attrib['archetype_id'],
            'original': 'nb' if language else '-', 'semVer': properties.get('sem_ver', '-'),
            'buildUid': properties.get('build_uid') or '-',
            **{k: checks[k] for k in ('equal', 'different', 'absent')}}


def inspect(cache):
    def read(name):
        return pinned(cache / name, name)
    require(json.loads(read('national.json'))['cid'] == NATIONAL and
            json.loads(read('openapi.json'))['info']['version'] == '1.8.0', "CKM API changed")
    archetypes = catalogue(json.loads(read('a-list')), 746, 'ARCHETYPE')
    templates = catalogue(json.loads(read('t-list')), 373, 'TEMPLATE')
    models, pending, raw = {}, {}, {}
    for key, data in members(cache / ARCHIVE):
        if key.suffix == '.oet':
            pending[key] = data
            continue
        row, _ = terms.inspect(data)
        record = archetypes.pop(row['id'])
        require(key.stem == row['id'] and row['revision'] == record.get('revision', '-')
                and row['buildUid'] == record.get('buildUid', '-'), "ADL identity or revision changed")
        models[row['id']] = {**link(record, key), **row}
        raw[record['cid']] = data
    forms = []
    for key, data in pending.items():
        row = template(data, templates, models, key)
        forms.append(row)
        raw[row['cid']] = data
    require(not archetypes and not templates, "Unmatched catalogue resources")
    history = []
    for name, source in LOCK['sources'].items():
        if name.endswith('.opt'):
            root = operational(read(name))
            cid = source['url'].split('/')[-2]
            form, = [f for f in forms if f['cid'] == cid]
            require(str(form['asset']) == source['url'].split('=')[-1] and
                    root.findtext('{*}uid/{*}value') == form['id'] and
                    root.findtext('{*}definition/{*}archetype_id/{*}value') == form['root'],
                    "OPT and OET identities differ")
            continue
        if not name.endswith(('.oet', '.adl')):
            continue
        cid = source['url'].split('/')[-2]
        data = read(name)
        if '-v' not in name:
            require(raw[cid] == data, "Direct CKM export differs from mirror")
            continue
        old, _ = terms.inspect(data)
        current = models[old['id']]
        asset = int(source['url'].split('=')[-1])
        require(current['cid'] == cid and asset < current['asset'], "Wrong historical revision")
        # These four selected template assets each have one integrity check.
        pair = next(t for t in forms if t['cid'] == HISTORY[cid])
        check, = ET.fromstring(raw[pair['cid']]).findall(NS + 'integrity_checks')
        require(check.attrib['archetype_id'] == old['id'] == pair['root'], "Different archetype in OET")
        history.append({'template': pair['cid'], 'cid': cid, 'asset': asset,
                        **{k: old[k] for k in ('id', 'revision', 'buildUid', 'sha256', 'cam')},
                        'sameDeclaredCam': 'yes' if check.findtext(NS + 'digest').upper() == old['cam'].upper() else 'no'})
    for tag in ('nb', 'en', 'nn'):
        view = json.loads(read(tag + '.json'))
        require(view['cid'] == '1078.36.2798' and view['versionAsset'] == 8 and
                view['buildUid'] == models[view['resourceMainId']]['buildUid']
                and bool(terms.MARKER.fullmatch(view['resourceMainDisplayName'])) == (tag == 'nn'),
                "Translation evidence changed")
    return {'archetypes': list(models.values()), 'templates': forms, 'history': history}


HISTORY = {'1078.36.2165': '1078.60.848', '1078.36.1855': '1078.60.824',
           '1078.36.2273': '1078.60.865', '1078.36.2274': '1078.60.868'}


def operational(raw):
    text = raw.decode('utf-8-sig')
    require('<!DOCTYPE' not in text and '<!ENTITY' not in text, "Forbidden XML declaration")
    root = ET.fromstring(text)
    require(root.tag == '{http://schemas.openehr.org/v1}template' and
            root.findtext('{*}language/{*}code_string') == 'nb', "Unexpected OPT or language")
    return root


def encode(rows):
    output = io.StringIO()
    writer = csv.DictWriter(output, fieldnames=list(rows[0]), delimiter='\t', lineterminator='\n')
    writer.writeheader()
    for row in sorted(rows, key=lambda r: (r['cid'], int(r['asset']))):
        require(all(re.fullmatch(r'[\w./:=? -]+', str(v)) and not str(v).startswith(('=', '+', '@'))
                    for v in row.values()), "Unexpected field in index")
        writer.writerow(row)
    return output.getvalue().encode()


def index():
    result = {}
    for name in ('archetypes', 'templates', 'history'):
        data = (HERE / (name + '.tsv')).read_bytes()
        require(digest(data) == LOCK['indexes'][name], "Index digest changed")
        result[name] = list(csv.DictReader(io.StringIO(data.decode()), delimiter='\t'))
    return result


def summary(data):
    national = [r for r in data['archetypes'] if r['scope'] == 'national']
    published = [r for r in national if r['status'] == 'PUBLISHED']
    forms = data['templates']
    return {
        'asOf': LOCK['date'], 'national': len(national),
        'remote': len(data['archetypes']) - len(national),
        'nationalTermTables': {tag: sum(int(r[tag]) > 0 for r in national) for tag in ('nb', 'nn', 'no')},
        'published': len(published),
        'publishedWithBokmal': sum(int(r['nb']) > 0 for r in published),
        'publishedBokmalMarkers': sum(int(r['nbPlaceholders']) for r in published),
        'publishedWithBokmalMarkers': sum(int(r['nbPlaceholders']) > 0 for r in published),
        'templates': dict(Counter(r['status'] for r in forms)),
        'templateChecks': {k: sum(int(r[k]) for r in forms) for k in ('equal', 'different', 'absent')},
        'clinicalApproval': False, 'distributionApproved': False,
    }


def variant(row, raw, tag):
    require(row['scope'] == 'national' and row['sha256'] == digest(raw), "Expected a matching national source")
    kind = 'adl' if 'nb' in row else 'oet'
    report = {'asOf': LOCK['date'], 'archiveCommit': LOCK['archiveCommit'], 'source': row,
              'clinicalApproval': False, 'distributionApproved': False, 'purpose': 'private-source-review',
              'ckm': 'https://arketyper.no/ckm/' + ('archetypes/' if kind == 'adl' else 'templates/') + row['cid']}
    if kind == 'oet':
        require(tag is None, "A template is a source file, not a language variant")
        return kind, report
    require(tag in ('nb', 'nn', 'no'), "Select an explicit term table")
    facts, tables = terms.inspect(raw)
    require(all(str(val) == row[k] for k, val in facts.items()), "ADL evidence differs from the index")
    require(tag in tables, "Requested language is absent. No fallback applied")
    chosen = tables[tag]
    source = tables[facts['original']]
    report.update(language=tag, missingCodes=sorted(source.keys() - chosen.keys()),
                  additionalCodes=sorted(chosen.keys() - source.keys()),
                  markedText=terms.markers(chosen), markedDescriptions=terms.markers(chosen, 'description'),
                  blankDescriptions=sorted(k for k, v in chosen.items() if not v['description'].strip()),
                  termDefinitions=chosen)
    return kind, report


def export(path, data, cid, lang, destination):
    row, = [r for k in ('archetypes', 'templates') for r in data[k] if r['cid'] == cid]
    require(destination.parent.resolve().is_dir() and not destination.resolve().is_relative_to(HERE.parents[1]),
            "Choose a new private directory outside the repository")
    source, = [raw for key, raw in members(path) if key.parts[1] == 'local' and digest(raw) == row['sha256']]
    kind, report = variant(row, source, lang)
    # No platform paths, filenames or download targets come from model fields.
    destination.mkdir(mode=0o700)
    with (destination / ('original.' + kind)).open('xb') as stream:
        stream.write(source)
    with (destination / 'review.json').open('x', encoding='utf-8') as stream:
        json.dump(report, stream, indent=2, ensure_ascii=False, sort_keys=True)
        stream.write('\n')


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    action = parser.add_mutually_exclusive_group(required=True)
    action.add_argument('--check', action='store_true', help='Check the recorded indexes offline')
    action.add_argument('--replay', type=Path, help='Verify all recorded sources in a private cache')
    action.add_argument('--archive', type=Path, help='Read one national source from the pinned mirror')
    parser.add_argument('--cid', help='Exact CKM resource identifier, for example 1078.36.2165')
    parser.add_argument('--language', choices=('nb', 'nn', 'no'), help='Archetype term table only')
    parser.add_argument('--output', type=Path, help='New private review directory outside this checkout')
    args = parser.parse_args()
    if args.archive:
        if not (args.cid and args.output):
            parser.error('--archive requires --cid and --output')
    elif args.cid or args.output or args.language:
        parser.error('Use --archive to select a source')
    try:
        data = index()
        if args.archive:
            os.umask(0o077)
            export(args.archive, data, args.cid, args.language, args.output)
            print('Private source and review metadata saved. No clinical or distribution approval.')
            return
        if args.replay:
            for name, rows in inspect(args.replay).items():
                require(digest(encode(rows)) == LOCK['indexes'][name], "Changed source observations")
        print(json.dumps(summary(data), indent=2, sort_keys=True))
    except (OSError, KeyError, IndexError, TypeError, ValueError, ET.ParseError, tarfile.TarError):
        sys.exit('CKM check failed. Verify the pins, national CID, exact language and unused destination.')


if __name__ == '__main__':
    main()
