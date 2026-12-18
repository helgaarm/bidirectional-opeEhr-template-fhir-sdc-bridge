"""Compare the OPT review policy with the original seven conversions. Offline only."""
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
import review_items
from terms import require, digest
from verify_templates import verified_opts


def validate(targets, work):
    """Validate exact target bytes and account for the otherwise unclassified coding warnings."""
    api = runpy.run_path(str(ROOT / 'scripts/validate-questionnaires.py'))
    api['prepare'](Path(os.environ['POC_CACHE']).resolve(), work, False)
    inputs = [(digest(raw), json.loads(raw), None) for raw in targets.values()]
    report = api['validate'](work, inputs)
    require(report['http'] is False and report['terminologyServer'] is False
            and all(case['matchedExpectation'] for case in report['cases'])
            and [case['expectedError'] for case in report['cases'][-2:]] == ['que-2', 'que-1'],
            'Unexpected validation outcome')
    outcomes = json.loads((work / 'results.json').read_bytes())
    warnings = Counter()
    for entry in outcomes['entry']:
        outcome = entry['resource']
        name = api['extension'](outcome, 'operationoutcome-file', 'valueString')
        for issue in outcome['issue']:
            if issue['severity'] != 'warning':
                continue
            code = api['extension'](issue, 'operationoutcome-message-id', 'valueCode')
            if code == api['BASE'] + 'DomainResource#dom-6':
                continue
            require(code == 'TERMINOLOGY_TX_SYSTEM_NO_CODE' and len(issue.get('expression', [])) == 1
                    and 'answerOption' in issue['expression'][0], 'Review unclassified warning')
            warnings[name] += 1
    for (cid, raw), case in zip(targets.items(), report['cases'][:-2], strict=True):
        require(case['validatedBytesSha256'] == case['inputSha256'] == digest(raw), 'Target digest mismatch')
        case['ckmId'] = cid
        case['answerOptionSystemWarnings'] = warnings[case['case'] + '.json']
    return report


def review(runtime, raw, old, compact):
    def convert(mode, enabled):
        return runtime.convert('opt14', raw, '4.0.1', mode, ckm.LOCK['date'], 'nb', opt_review=enabled)

    baseline = convert('extended', False)
    before = baseline['report']
    require(before['id'] == old['id'] and before['coverage'] == old['coverage']
            and before['status'] == old['status'] and Counter(l['code'] for l in before['losses']) == old['losses'],
            'Reassess original projection')
    strict = convert('strict', True)
    require(strict['report']['status'] == 'blocked' and 'questionnaire' not in strict
            and not strict['canonical']['bindings'] and not strict['canonical']['form']['items']
            and any(l['code'] == 'STRICT_EQUIVALENCE_UNPROVEN' for l in strict['report']['losses']),
            'Strict mode unexpectedly accepted')
    result = convert('extended', True)
    report = result['report']
    require(report['source'] == before['source'] and report['source']['sha256'] == old['sha256']
            and report['id'] != before['id'] and report['coverage']['semantic']['status'] == 'not-assessed'
            and not report['conformanceClaims'] and report['validation'] == {'target': 'not-run'}
            and strict['canonical']['clinical'] == result['canonical']['clinical'], 'Unexpected review claim')
    items = review_items.check(raw, result)
    losses = Counter(l['code'] for l in report['losses'])
    pointers = {l['pointer'] for l in report['losses'] if l['code'] == 'OPT_DEFAULT_WITHHELD' and l['required']}
    defaults = Counter()
    xml = ckm.operational(raw)
    for i, attr in enumerate(xml.findall('{*}constraints/{*}attributes'), 1):
        for j, child in enumerate(attr.findall('{*}children'), 1):
            default = child.find('{*}default_value')
            if default is not None:
                pointer = f'/template/constraints/attributes[{i}]/children[{j}]/default_value'
                require(pointer in pointers, 'Missing withheld default')
                defaults[default.attrib[review_items.TYPE]] += 1
    require(sum(defaults.values()) == len(pointers) == losses['OPT_DEFAULT_WITHHELD'], 'Default count changed')
    previous = set()
    added = []
    for a, b in zip(baseline['manifest']['nodes'], result['manifest']['nodes'], strict=True):
        require(all(a[k] == b[k] for k in ('sourceId', 'pointer', 'rmClass', 'path')), 'Changed source alignment')
        if a['disposition'] == 'projected':
            require(b['disposition'] == 'projected' and b['linkId'] != a['linkId'], 'Unexpected reuse or omission')
            previous.add(a['pointer'])
        elif b['disposition'] == 'projected' and b['rmClass'] == 'ELEMENT':
            added.append(b['sourceId'])
    record = {k: old[k] for k in ('sha256', 'asset', 'root', 'language', 'xsd', 'sdkWebTemplate')}
    record.update(id=report['id'], status=report['status'], strictStatus=strict['report']['status'],
                  baselineId=before['id'], retainedSourceNodes=len(previous), newQuestionOwners=added,
                  coverage=report['coverage'], items=items, losses=dict(losses), defaultsWithheld=dict(defaults),
                  reviewSha256=digest(compact(result)), requiredLosses=sum(l['required'] for l in report['losses']))
    return record, result


def run(source, work):
    api = runpy.run_path(str(ROOT / 'scripts/formats.py'))
    sdk = Path(os.environ['COMPARISON_CACHE']).resolve()
    runtime = api['Runtime'](work, sdk, Path(os.environ['BRIDGE_M2']).resolve())
    baseline = (HERE / 'validation.json').read_bytes()
    originals = json.loads(baseline)['opt']
    records, targets, files = {}, {}, {}
    for cid, pin, raw, archetype in verified_opts(source, sdk, work):
        old = originals[cid]
        require(old['root'] == archetype and old['asset'] == int(pin['url'].split('=')[-1]), 'Source mismatch')
        record, result = review(runtime, raw, old, api['compact'])
        records[cid] = record
        if 'questionnaire' in result:
            targets[cid] = api['compact'](result['questionnaire'])
            record['targetSha256'] = digest(targets[cid])
            require(result['report']['target']['sha256'] == record['targetSha256'], 'Wrong target digest')
        files[cid + '.json'] = api['compact'](result)
        files[cid + '.md'] = api['explain'](result)
    require(len(records) == 7 and set(records) == set(originals)
            and set(records) - set(targets) == {'1078.60.678'}, 'Reassess changed projection set')
    folder = work / 'validator'
    folder.mkdir()
    validation = validate(targets, folder)
    for case in validation['cases'][:-2]:
        require(case['answerOptionSystemWarnings'] == records[case['ckmId']]['items']['localOptions'],
                'Local option diagnostics changed')
    return {'baselineSha256': digest(baseline), 'mappingPolicySha256': api['REVIEW_PIN'],
            'opt': records, 'fhirR4': validation}, files


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument('--cache', type=Path, required=True)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--output', type=Path, help='New private directory for the seven complete reports')
    mode.add_argument('--report', action='store_true', help='Print review metadata without exporting any sources')
    args = parser.parse_args()
    os.umask(0o077)
    with TemporaryDirectory() as directory:
        report, files = run(args.cache, Path(directory))
    payload = (json.dumps(report, indent=2, sort_keys=True) + '\n').encode()
    if args.report:
        sys.stdout.buffer.write(payload)
        return
    require(payload == (HERE / 'review.json').read_bytes(), 'Reassess changed evidence')
    if args.output:
        require(not args.output.resolve().is_relative_to(ROOT), 'Use a private directory')
        args.output.mkdir(mode=0o700)
        for name, data in {**files, 'review.json': payload}.items():
            with (args.output / name).open('xb') as stream:
                stream.write(data)
    print('Seven strict refusals. Six partial R4 drafts verified. Chemistry remains blocked.')


if __name__ == '__main__':
    try:
        main()
    except (KeyError, ValueError, OSError, TypeError, etree.XMLSyntaxError, subprocess.SubprocessError):
        sys.exit('Cannot reproduce OPT review. Check the locked files, tools and expected outcomes.')
