"""Replay the Norwegian OPT review and verify separate private R4 review copies."""
import argparse
from collections import Counter, defaultdict
import json
import os
from pathlib import Path
import subprocess
import sys
import tarfile
from tempfile import TemporaryDirectory

from lxml import etree

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(HERE))
import chemistry
import chemistry_oet
import ckm
import owner_context
import package_validator
import r4_review
import verify_review
from terms import digest, require


def pretty(obj):
    return (json.dumps(obj, sort_keys=True, indent=2) + '\n').encode()


def input_warnings(bundle, case, q):
    """Account for each original location, including multiple options on a single question."""
    api = package_validator.HL7
    outcome, = (e['resource'] for e in bundle['entry'] if api['extension'](
        e['resource'], 'operationoutcome-file', 'valueString') == case['case'] + '.json')
    locations = []
    narratives = 0
    for issue in outcome['issue']:
        code = api['extension'](issue, 'operationoutcome-message-id', 'valueCode')
        require(issue['severity'] == 'warning', 'Unexpected baseline severity')
        if code == api['BASE'] + 'DomainResource#dom-6':
            narratives += 1
        else:
            require(code == 'TERMINOLOGY_TX_SYSTEM_NO_CODE', 'Unexpected original warning')
            path, = issue['expression']
            locations.append(path)
    expected = [path for _, path in package_validator.options(q)]
    require(narratives == 1 and Counter(locations) == Counter(expected)
            and case['answerOptionSystemWarnings'] == len(expected), 'Wrong original warning locations')
    return expected


def blocked_chemistry(archive, raw, result):
    clinical, trace = chemistry.analyse(raw, result)
    authoring = chemistry_oet.analyse(archive, raw)
    source = {r['attributeIndex']: r for r in authoring['defaults']}
    for item in trace['selectors']:
        rule = source.pop(item['attributeIndex'])
        require(rule['optPointer'] == item['defaultPointer'] and rule['rmClass'] == item['rmClass']
                and rule['fixedNameTests'] == item['fixedNameTests'] and not item['applied'],
                'Authoring and OPT trace disagree')
        item['authoring'] = rule
    tenfold = [r['attributeIndex'] for r in authoring['defaults'] if r.get('tenfoldIfDecimalComma')]
    require(not source and authoring['blockingDifferences'] == tenfold == [2, 6], 'Review chemistry differences')
    return {'clinical': clinical, 'authoring': authoring}, trace


def counts(trace, systems):
    by_code = defaultdict(set)
    for system in systems.values():
        for term in system['concept']:
            by_code[term['code']].add(term['display'])
    return {'dictionaries': len(systems), 'scopedConcepts': sum(s['count'] for s in systems.values()),
            'distinctCodes': len(by_code), 'codesWithMultipleDisplays': sum(len(v) > 1 for v in by_code.values()),
            'optionOccurrences': len(trace['options']),
            'optionsWithUnverifiedBindings': sum(bool(o['unverifiedBindings']) for o in trace['options']),
            'approvedExternalMappings': 0}


def review_drafts(original, files, outcomes):
    targets, dictionaries, summaries = {}, {}, {}
    for case in original['fhirR4']['cases'][:-2]:
        cid = case['ckmId']
        envelope = files[cid + '.json']
        result = json.loads(envelope)
        raw = result['evidence'][0]['utf8'].encode()
        require(digest(envelope) == original['opt'][cid]['reviewSha256']
                and case['validatedBytesSha256'] == result['report']['target']['sha256'], 'Review mismatch')
        locations = input_warnings(outcomes, case, result['questionnaire'])
        context, siblings = owner_context.analyse(raw, result)
        draft, systems, trace = r4_review.enrich(raw, result, siblings)
        for entry, path in zip(trace['options'], locations, strict=True):
            entry['originalWarningPath'] = path
        targets[cid] = r4_review.compact(draft)
        require(not dictionaries.keys() & systems.keys(), 'Cross-document dictionary reuse')
        dictionaries.update({k: r4_review.compact(v) for k, v in systems.items()})
        summary = {'asset': original['opt'][cid]['asset'], 'sourceSha256': digest(raw),
                   'envelopeSha256': digest(envelope), 'originalSha256': case['validatedBytesSha256'],
                   'reviewCopySha256': digest(targets[cid]), 'status': 'partial', 'context': context,
                   'terminology': counts(trace, systems), 'originalWarnings': 1 + len(locations)}
        summaries[cid] = summary
        files[cid + '.trace.json'] = pretty({'policy': r4_review.POLICY, 'ckmId': cid, **summary,
                                             'omittedSiblings': siblings, **trace})
        files['Questionnaire-' + cid + '.json'] = targets[cid]
    require(len(targets) == 6 and len(dictionaries) == 4
            and sum(s['originalWarnings'] for s in summaries.values()) == 42, 'Changed review cohort')
    for key, data in dictionaries.items():
        files['CodeSystem-' + key + '.json'] = data
    return summaries, targets, dictionaries


def guide(report, trace):
    lines = ['# Private Norwegian CKM review', '',
             '**Keep this directory private. Do not collect answers or use these drafts for care.**',
             'All seven strict conversions remain blocked. Clinical equivalence has not been assessed.',
             'The original OPT bytes, graph, constraints and losses remain together in each CKM ID envelope.',
             'The six separate review copies add narratives and, where needed, scoped local coding identifiers.',
             'Use the four CodeSystem files only in this package. Never resolve their addresses over the network.',
             '', '## Chemistry stays blocked', '',
             'Under a decimal-comma reading, the OPT magnitudes at 2 and 6 would be ten times the authoring '
             'values. Do not choose either interpretation. No defaults were applied.',
             'Compare the [occurrence trace](1078.60.678.trace.json) with the [original](1078.60.678.json). '
             'The name tests identify definitions only. A missing name leaves another possible match at 7.',
             '', '| Default | Candidate | Type | Reason to withhold |', '|---|---|---|---|']
    for row in trace['selectors']:
        warning = '' if row['authoring']['lexicalMatch'] else '**Magnitude differs.** '
        lines.append(f"| {row['attributeIndex']} | {row['candidateOwner']} | {row['rmClass']} | "
                     f"{warning}{row['reason']} |")
    lines += ['', '## Partial R4 copies', '',
              'Read the source report before the draft. Each trace links affected questions to the '
              'omitted owners. A mandatory owner can have an absent value. Validate units, timing, repetition, '
              'workflow and terminology independently.', '',
              '| Source | Copy | Questions | Missing sibling context | Trace |', '|---|---|---|---|---|']
    for cid, row in report['drafts'].items():
        ctx = row['context']
        lines.append(f"| [{cid}]({cid}.json) | [R4](Questionnaire-{cid}.json) | {ctx['questions']} | "
                     f"{ctx['affectedQuestions']} | [Evidence]({cid}.trace.json) |")
    lines += ['', '## Verification', '',
              'The [original validation](review.json) records 42 warnings. The [new evidence](package-evidence.json) '
              'covers the exact copies and local dictionaries. The base R4 validator found no errors or warnings '
              'in the copies. Negative controls are separate. SDC, clinical use and distribution remain unapproved.']
    return ('\n'.join(lines) + '\n').encode()


def run(cache, work):
    with TemporaryDirectory(dir=work) as first:
        original, files = verify_review.run(cache, Path(first))
        outcomes = json.loads((Path(first) / 'validator/results.json').read_bytes())
    baseline = pretty(original)
    require(baseline == (HERE / 'review.json').read_bytes(), 'Review the original conversions first')
    files['review.json'] = baseline
    cid = chemistry_oet.CID
    envelope = files[cid + '.json']
    require(digest(envelope) == original['opt'][cid]['reviewSha256'], 'Wrong chemistry envelope')
    chemistry_report, trace = blocked_chemistry(cache / ckm.ARCHIVE, ckm.pinned(cache / '678.opt', '678.opt'),
                                               json.loads(envelope))
    files[cid + '.trace.json'] = pretty(trace)
    rows, targets, systems = review_drafts(original, files, outcomes)
    folder = work / 'companions'
    folder.mkdir(mode=0o700)
    checks = package_validator.validate(targets, systems, folder)
    report = {'policy': r4_review.POLICY, 'date': ckm.LOCK['date'], 'originalReviewSha256': digest(baseline),
              'clinicalUse': 'blocked', 'semanticEquivalence': 'not-assessed', 'strictRefusals': 7,
              'chemistry': chemistry_report, 'drafts': rows, 'fhirR4': checks}
    files['README.md'] = guide(report, trace)
    report['fileSha256'] = {k: digest(v) for k, v in files.items()}
    return pretty(report), files


def export(output, payload, files, *, manifest='package-evidence.json'):
    require(manifest in ('package-evidence.json', 'context-evidence.json'), 'Unverified package type')
    require(payload == (HERE / manifest).read_bytes(), 'Reassess changed review evidence')
    if output is None:
        return
    destination = output.resolve()
    require(not destination.is_relative_to(ROOT) and not output.is_symlink(), 'Use a new private directory')
    expected = json.loads(payload)['fileSha256']
    require(all(Path(k).name == k and k not in ('', '.', '..', manifest) for k in files)
            and expected == {k: digest(v) for k, v in files.items()}, 'Unexpected package contents')
    destination.mkdir(mode=0o700)
    # Write the verified manifest last. An interrupted export has no completion record.
    for name, data in {**files, manifest: payload}.items():
        with (destination / name).open('xb') as stream:
            os.fchmod(stream.fileno(), 0o600)
            stream.write(data)


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument('--cache', type=Path, required=True, help='Private archive and seven pinned OPT files')
    group = parser.add_mutually_exclusive_group()
    group.add_argument('--report', action='store_true', help='Review proposed metadata without writing any files')
    group.add_argument('--output', type=Path, help='New private directory outside the repository')
    args = parser.parse_args()
    os.umask(0o077)
    with TemporaryDirectory() as directory:
        payload, files = run(args.cache, Path(directory).resolve())
    if args.report:
        sys.stdout.buffer.write(payload)
        return
    export(args.output, payload, files)
    print('Six partial R4 copies and four local dictionaries verified. Chemistry and clinical use remain blocked.')


if __name__ == '__main__':
    try:
        main()
    except (KeyError, ValueError, TypeError, OSError, StopIteration, etree.XMLSyntaxError,
            tarfile.TarError, subprocess.SubprocessError):
        sys.exit('Could not verify the private CKM package. Check pins, caches, evidence and destination.')
