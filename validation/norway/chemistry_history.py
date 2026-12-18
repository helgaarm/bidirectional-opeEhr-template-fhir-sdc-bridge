"""Reconcile two Norwegian CKM authoring revisions. Offline, redacted, no form export."""
import argparse
from datetime import datetime
import json
import os
from pathlib import Path
import re
import runpy
import subprocess
import sys
from xml.etree import ElementTree as ET

from lxml import etree

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import chemistry_annotations
import chemistry_oet
import chemistry_sources
import ckm
import terms
import verify_archie
from terms import require, digest

EVIDENCE = HERE / 'chemistry-history.json'
RESULT = '1078.36.895'


def authoring(raw, schema):
    text = raw.decode('utf-8-sig')
    require('<!DOCTYPE' not in text and '<!ENTITY' not in text, 'XML declarations refused')
    tree = ET.fromstring(text)
    require(tree.tag == ckm.NS + 'template', 'Unexpected authoring document')
    parser = etree.XMLParser(resolve_entities=False, load_dtd=False, no_network=True)
    require(not schema.validate(etree.fromstring(raw, parser)) and
            [e.type_name for e in schema.error_log] == ['SCHEMAV_ELEMENT_CONTENT'],
            'OET schema status changed')
    return strip_namespace(tree, ckm.NS)


def strip_namespace(tree, prefix):
    for item in tree.iter():
        require(item.tag.startswith(prefix), 'Unexpected template namespace')
        item.tag = item.tag.removeprefix(prefix)
    return tree


def dependencies(tree, records, adls):
    """A CKM identifier can remain stable while its archetype identifier changes."""
    checks = {}
    for entry in tree.findall('integrity_checks'):
        key = entry.attrib['archetype_id']
        stamp, = entry.findall('digest')
        require(key not in checks and stamp.get('id') == 'MD5-CAM-1.0.1'
                and re.fullmatch('[a-fA-F0-9]{32}', stamp.text), 'Ambiguous integrity reference')
        checks[key] = stamp.text.lower()
    results = []
    for r in sorted(records, key=lambda item: item['cid']):
        cid, asset, key = r['cid'], r['versionAsset'], r['resourceMainId']
        require(type(asset) is int and r['resourceType'] == 'ARCHETYPE', 'Expected versioned ADL')
        adl = adls[cid, asset]
        require(r['revision'] == adl['revision'], 'Revision mismatch')
        stamp = checks.pop(key)
        results.append({'cid': cid, 'asset': asset, 'sameIdentifier': key == adl['id'],
                        'sameDeclaredCam': stamp == adl['cam'].lower(),
                        'root': key == tree.find('definition').get('archetype_id'),
                        'specializationParentInList': (any(x['resourceMainId'] == adl['parent'] for x in records)
                                                       if adl['parent'] != '-' else None)})
    require(not checks and len({r['cid'] for r in results}) == len(records), 'Incomplete dependencies')
    return results


def quantity_history(previous, current, magnitude):
    """Compare lexical witness shapes only. Earlier constraints never flow into a later draft."""
    token, unit = current.attrib['default'].split(' ')
    require(re.fullmatch(r'[0-9]{1,22},[0-9]', token) and token.replace(',', '') == magnitude and unit,
            'Reassess target magnitude')
    hint, = current.findall('constraint')
    require(hint.get(chemistry_oet.TYPE) == 'multipleConstraint' and [e.tag for e in hint] == ['includedTypes']
            and hint.findtext('includedTypes') == 'Quantity', 'Reassess current domain')
    value = previous.attrib['default']
    constraint, = previous.findall('constraint')
    if constraint.get(chemistry_oet.TYPE) == 'multipleConstraint':
        require(re.fullmatch('[0-9]{1,24}', value) and value != magnitude
                and [e.tag for e in constraint] == ['includedTypes'] and constraint[0].text == 'Quantity',
                'Unexpected earlier quantity hint')
        prior = {'notation': 'integer', 'unitSupplied': False}
    else:
        require(constraint.get(chemistry_oet.TYPE) == 'quantityConstraint'
                and re.fullmatch('[0-9]{1,22},[0-9]', value) and value != token
                and constraint.findtext('includedUnits') == constraint.findtext('unitMagnitude/unit') == unit
                and constraint.findtext('unitMagnitude/precision') == '1', 'Unexpected earlier unit evidence')
        prior = {'notation': 'comma', 'unitSupplied': True, 'unitTextMatches': True,
                 'earlierPrecision': 1}
    # Test the decimal-comma hypothesis in tenths without choosing a locale or creating a value.
    tenths = value.replace(',', '') if ',' in value else value + '0'
    require(int(tenths) != int(magnitude), 'Reassess historical magnitude')
    return {'earlier': prior, 'sameNumberIfDecimalComma': False, 'explicitUnitListNow': False,
            'disposition': 'withheld', 'inheritPriorConstraint': False}


def compare_rules(first, second, opt, result_id, annotations):
    old, new = (list(chemistry_oet._locations(t.find('definition'))) for t in (first, second))
    paths = opt.findall('constraints/attributes')
    parents = {rule: item for item in second.iter('Items') for rule in item.findall('Rule')}
    targets = []
    for row in annotations['targets']:
        index = row['attributeIndex']
        ordinal = row['earlierLocalPathOrdinal']
        attr = paths[index - 1]
        current, = [r for path, r, _ in new if path == attr.findtext('differential_path')]
        past = old[ordinal - 1][1]
        require(past.get('path') == current.get('path')
                and parents[current].get('archetype_id') == result_id
                and re.fullmatch(r"/items\[at0002 and name/value='[^']+'\]/items\[at0001\]", current.get('path')),
                'Changed result occurrence')
        magnitude = attr.findtext('children/default_value/magnitude')
        targets.append({'attributeIndex': index, 'earlierLocalPathOrdinal': ordinal,
                        'selector': row['fullPathComparison'], **quantity_history(past, current, magnitude)})
    require([(r['attributeIndex'], r['earlierLocalPathOrdinal'], r['selector'], r['earlier']['notation'])
             for r in targets] == [(2, 2, 'exact', 'integer'), (6, 4, 'different', 'comma')],
            'Reassess historical comparisons')
    require(old[5][1].findtext('constraint/includedTypes') == 'Proportion',
            'Reassess earlier sixth default')
    # A dot survived at a sibling quantity. It supplies no scale or unit for the flagged rule.
    fifth, sixth = (next(r for p, r, _ in new if p == paths[i].findtext('differential_path')) for i in (4, 5))
    number, unit = fifth.attrib['default'].split(' ')
    require(parents[fifth] is parents[sixth] and re.fullmatch(r'[0-9]+\.[0-9]', number)
            and number == paths[4].findtext('children/default_value/magnitude')
            and unit != sixth.get('default').split(' ')[1], 'Changed point control')
    return targets


def check_history(inputs, schema):
    first, second = (authoring(inputs[f'v{n}.oet'], schema) for n in (1, 2))
    opt = strip_namespace(ckm.operational(inputs['v2.opt']), '{http://schemas.openehr.org/v1}')
    baseline = json.loads((HERE / 'package-evidence.json').read_bytes())['chemistry']['authoring']
    require(digest(inputs['v2.oet']) == baseline['oetSha256'] and digest(inputs['v2.opt']) == baseline['optSha256']
            and chemistry_oet._crosscheck(second.find('definition'), opt) == baseline['defaults']
            and baseline['blockingDifferences'] == [2, 6] and baseline['defaultsApplied'] == 0,
            'Original default evidence changed')
    for lang in ('en-US', 'nb-NO'):
        for ext in ('opt', 'oet'):
            require(inputs[f'v2-{lang}.{ext}'] == inputs[f'v2.{ext}'], 'Language header changed response')

    adls = {}
    sources = []
    for n, asset in chemistry_sources.DEPENDENCIES:
        data = inputs[f'a{n}-v{asset}.adl']
        row, _ = terms.inspect(data)
        adls[f'1078.36.{n}', asset] = row
        sources.append(({**{k: str(v) for k, v in row.items()}, 'scope': 'dependency'}, data))
    # The locked result archetype leaves this ELEMENT unconstrained. Check only the literal
    # declaration under the reviewed CLUSTER, without interpreting arbitrary ADL or inheritance.
    definition = re.split(r'(?m)^[ \t]*definition[ \t\r]*$', inputs['a895-v4.adl'].decode('utf-8-sig'))[1]
    lines = [line.split('--', 1)[0].strip() for line in definition.splitlines() if line.strip()]
    require(lines[2].startswith('CLUSTER[at0002] ') and lines[3].startswith('items cardinality ')
            and re.fullmatch(r'ELEMENT\[at0001\] occurrences matches \{\d+\.\.\d+\} matches \{\*\}', lines[4]),
            'Reassess result value constraints')

    history = []
    for n, tree in enumerate((first, second), 1):
        meta = json.loads(inputs[f'v{n}.json'])
        require(meta['cid'] == chemistry_oet.CID and meta['cidSubdomain'] == ckm.NATIONAL
                and meta['resourceType'] == 'TEMPLATE' and meta['versionAsset'] == n
                and meta['versionAssetLatest'] == 2 and meta['status'] == inputs[f'v{n}.status'].decode() == 'DRAFT'
                and meta['resourceMainId'] == tree.findtext('id') == opt.findtext('uid/value')
                and tree.find('definition').get('archetype_id') == opt.findtext('definition/archetype_id/value'),
                'Changed template identity or revision')
        records = json.loads(inputs[f'v{n}-requires.json'])
        deps = dependencies(tree, records, adls)
        require(len(deps) == 5 and all(r['sameDeclaredCam'] for r in deps)
                and [r['cid'] for r in deps if not r['sameIdentifier']] == (['1078.36.1533'] if n == 1 else [])
                and any(r['cid'] == RESULT and r['asset'] == 4 for r in deps), 'Dependency evidence changed')
        history.append({'asset': n, 'status': meta['status'], 'modified': meta['modificationTime'],
                        'oetXsd': 'rejected', 'dependencies': deps})
    require(datetime.fromisoformat(history[0]['modified']) < datetime.fromisoformat(history[1]['modified']),
            'Check revision dates')
    checked = verify_archie.compare(sources, verify_archie.inspect(sources))['dependency']
    annotations = chemistry_annotations.analyse(first, second, opt)
    targets = compare_rules(first, second, opt, adls[RESULT, 4]['id'], annotations)
    requests = chemistry_sources.requests()
    return {'template': chemistry_oet.CID, 'requestsSha256': digest(chemistry_sources.LOCK.read_bytes()),
            'baselineSha256': digest((HERE / 'package-evidence.json').read_bytes()),
            'asset1OptHttpStatus': requests['v1-status-response.txt']['httpStatus'],
            'asset1SixthTypeHint': 'Proportion',
            'fileSetHttpStatuses': [requests[f'set{n}.txt']['httpStatus'] for n in (1, 2)],
            'history': history, 'archie': dict(checked), 'annotations': annotations, 'quantities': targets,
            'asset2LanguageProbesIdentical': ['nb-NO', 'en-US'], 'asset2PointControl': 5,
            'resultElementUnconstrainedInAdl': True, 'exporterLocale': 'unknown', 'clinicalIntent': 'unresolved',
            'status': 'blocked', 'defaultsApplied': 0, 'questions': 0}


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument('--cache', required=True, type=Path)
    parser.add_argument('--report', action='store_true', help='Print redacted evidence for separate review')
    args = parser.parse_args()
    inputs = chemistry_sources.read(args.cache)
    reader = runpy.run_path(str(HERE.parents[1] / 'formats/oet/reader.py'))
    report = check_history(inputs, reader['_schema'](Path(os.environ['COMPARISON_CACHE'])))
    payload = (json.dumps(report, sort_keys=True, indent=2) + '\n').encode()
    if args.report:
        sys.stdout.buffer.write(payload)
        return
    require(payload == EVIDENCE.read_bytes(), 'Review changed history separately')
    print('Two draft revisions and six ADLs checked. Both discrepancies remain unresolved. No defaults applied.')


if __name__ == '__main__':
    try:
        main()
    except (KeyError, TypeError, ValueError, StopIteration, IndexError, ET.ParseError,
            etree.LxmlError, OSError, subprocess.SubprocessError):
        sys.exit('Cannot reproduce chemistry history. Check source pins, schema, tools and expected evidence.')
