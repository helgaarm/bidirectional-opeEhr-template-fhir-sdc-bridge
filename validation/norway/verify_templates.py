"""Replay the 75 OET checks and the seven pinned OPT conversions, entirely offline."""
import argparse
from collections import Counter
import json
import os
from pathlib import Path
import runpy
import subprocess
import sys
from tempfile import TemporaryDirectory

from lxml import etree

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(HERE))
import ckm
from terms import require, digest


def check_oet(cache, archive):
    reader = runpy.run_path(str(ROOT / 'formats/oet/reader.py'))
    schema = reader['_schema'](cache)
    failures = Counter()
    for key, raw in ckm.members(archive):
        if key.suffix != '.oet':
            continue
        parser = etree.XMLParser(load_dtd=False, resolve_entities=False, no_network=True)
        node = etree.fromstring(raw, parser)
        require(not schema.validate(node), "Recheck OET support")
        try:
            reader['read'](raw, cache)
        except ValueError as exc:
            require(str(exc) == 'OET_XSD', "Unexpected reader refusal")
            failures['OET_XSD'] += 1
        else:
            raise ValueError("Recheck OET acceptance")
    require(failures == {'OET_XSD': 75}, "OET scope changed")
    return dict(failures)


def validate_r4(data, work):
    # The fixture validator creates two independent negative controls.
    path = work / 'questionnaire.json'
    path.write_bytes(data)
    result = subprocess.run([sys.executable, '-IB', ROOT / 'scripts/validate-questionnaires.py', path],
                            cwd=ROOT, capture_output=True, timeout=220, check=True)
    report = json.loads(result.stdout)
    case, *controls = report['cases']
    require(case['validatedBytesSha256'] == digest(data) and report['http'] is False
            and report['terminologyServer'] is False and case['matchedExpectation']
            and len(controls) == 2 and all(c['matchedExpectation'] for c in controls), "FHIR validation mismatch")
    return report


def verified_opts(source, sdk_cache, work):
    sdk = runpy.run_path(str(ROOT / 'validation/instances/openehr/validate.py'))
    schema, jars = sdk['prepare'](sdk_cache, False)
    probe = sdk['compile_probe'](str(work), jars)
    for name, pin in ckm.LOCK['sources'].items():
        if not name.endswith('.opt'):
            continue
        raw = ckm.pinned(source / name, name)
        root = ckm.operational(raw)
        require(schema.validate(sdk['OPT']['parse'](raw)), "OPT XSD invalid")
        # No Compositions or patient identifiers enter the SDK probe.
        checked = probe(raw.decode(), {})
        archetype = root.findtext('{*}definition/{*}archetype_id/{*}value')
        require(checked['templateId'] == root.findtext('{*}template_id/{*}value')
                and checked['archetypeId'] == archetype and checked['webTemplate'] == '2.3', "SDK mismatch")
        yield pin['url'].split('/')[-2], pin, raw, archetype


def check_opt(source, sdk_cache, m2, work):
    formats = runpy.run_path(str(ROOT / 'scripts/formats.py'))
    runtime = formats['Runtime'](work, sdk_cache, m2)
    records = {}
    draft = None
    for cid, pin, raw, archetype in verified_opts(source, sdk_cache, work):
        result = runtime.convert('opt14', raw, '4.0.1', 'extended', ckm.LOCK['date'], 'nb')
        report = result['report']
        require(report['source']['sha256'] == digest(raw) and not report['conformanceClaims']
                and report['coverage']['semantic']['status'] == 'not-assessed', "Unexpected claim")
        records[cid] = {'sha256': pin['sha256'], 'asset': int(pin['url'].split('=')[-1]),
                        'root': archetype, 'language': 'nb', 'xsd': 'valid', 'sdkWebTemplate': '2.3',
                        'id': report['id'], 'status': report['status'], 'coverage': report['coverage'],
                        'losses': dict(Counter(row['code'] for row in report['losses']))}
        if 'questionnaire' in result:
            require(draft is None and cid == '1078.60.859' and report['status'] == 'review',
                    "Review new draft before use")
            draft = result
        else:
            require(report['status'] == 'blocked', "Missing blocked report")
    require(len(records) == 7 and draft is not None, "Changed OPT selection")
    questionnaire = draft['questionnaire']
    def types(items):
        for item in items:
            yield item['type']
            yield from types(item.get('item', []))
    counts = Counter(types(questionnaire['item']))
    require(counts == {'group': 7, 'choice': 2} and questionnaire['language'] == 'nb'
            and questionnaire['status'] == 'draft' and questionnaire['experimental'], "Review draft shape")
    validation = validate_r4(formats['compact'](questionnaire), work)
    return {'opt': records, 'draftItemTypes': counts, 'fhirR4': validation}, draft


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument('--cache', type=Path, required=True, help='Verified Norwegian CKM files')
    parser.add_argument('--output', type=Path, help='New private directory for the complete partial draft envelope')
    parser.add_argument('--report', action='store_true', help='Emit metadata for review instead of comparing')
    args = parser.parse_args()
    os.umask(0o077)
    sdk_cache = Path(os.environ['COMPARISON_CACHE']).resolve()
    m2 = Path(os.environ['BRIDGE_M2']).resolve()
    with TemporaryDirectory() as folder:
        oet = check_oet(sdk_cache, args.cache / ckm.ARCHIVE)
        result, draft = check_opt(args.cache, sdk_cache, m2, Path(folder))
    payload = (json.dumps({'oet': oet, **result}, indent=2, sort_keys=True) + '\n').encode()
    if args.report:
        require(args.output is None, "Review metadata first")
        sys.stdout.buffer.write(payload)
        return
    require((HERE / 'validation.json').read_bytes() == payload, "Reassess changed template results")
    if args.output:
        require(not args.output.resolve().is_relative_to(ROOT), "Choose a private directory outside checkout")
        args.output.mkdir(mode=0o700)
        with (args.output / 'partial-review.json').open('x', encoding='utf-8') as stream:
            json.dump(draft, stream, ensure_ascii=False, separators=(',', ':'))
        (args.output / 'validation.json').write_bytes(payload)
    print('75 OET refusals. Seven verified OPTs, six blocked projections and one partial R4 review draft.')


if __name__ == '__main__':
    try:
        main()
    except (KeyError, ValueError, OSError, etree.XMLSyntaxError, subprocess.SubprocessError):
        sys.exit('Cannot reproduce the CKM exercise. Check the pinned cache, dependencies and recorded results.')
