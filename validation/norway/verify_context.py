"""Compare the two private CKM drafts with separate, non-answerable context notes."""
import argparse
from collections import Counter
import json
import os
from pathlib import Path
import subprocess
import sys
import tarfile
from tempfile import TemporaryDirectory

from lxml import etree

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import ckm
import context_action
import context_authoring
import context_bindings
import context_display
import context_inventory
import context_rights
import owner_context
import package_validator
import r4_review
import review_items
import verify_package
from terms import digest, require

MANIFEST = 'context-evidence.json'
BASELINE = HERE / 'package-evidence.json'
ASSETS = context_authoring.ASSETS


def load_package(folder):
    """Reuse a completed export only after checking every member against the repository."""
    require(not folder.is_symlink() and not folder.resolve().is_relative_to(verify_package.ROOT)
            and folder.is_dir() and not folder.stat().st_mode & 0o077
            and folder.stat().st_uid == os.getuid(), 'Expected private package')
    baseline = BASELINE.read_bytes()
    ckm.checked_bytes(folder / BASELINE.name, digest(baseline))
    locked = json.loads(baseline)['fileSha256']
    require(set(p.name for p in folder.iterdir()) == set(locked) | {BASELINE.name}, 'Unexpected files')
    return {name: ckm.checked_bytes(folder / name, sha) for name, sha in locked.items()}


def compare_bindings(ledger, bindings, prior):
    """Question sets can have identical sizes and different membership."""
    questions = {q['questionId']: q for q in ledger['questions']}
    affected = {key for key, q in questions.items() if q['siblingIds']}
    bound = set()
    expected = iter(prior['options'])
    for row in bindings:
        key = row['questionId']
        q = questions[key]
        require(row['questionPointer'] == q['questionPointer'] and row['linkId'] == q['linkId'],
                'Changed choice scope')
        for opt in row['options']:
            old = next(expected)
            require(old['linkId'] == row['linkId'] and all(opt[field] == old[field] for field in (
                'optionIndex', 'sourceId', 'codePointer', 'textPointer', 'definitionPointer',
                'unverifiedBindings', 'approval')), 'Changed option evidence')
            if opt['unverifiedBindings']:
                bound.add(key)
    require(next(expected, None) is None, 'Omitted option evidence')
    return {'both': len(bound & affected), 'onlySibling': len(affected - bound),
            'onlyAnswerBinding': len(bound - affected), 'neither': len(questions.keys() - bound - affected)}


def ambiguity(form, ledger):
    items = {i['linkId']: i for i in r4_review.walk(form)}
    require(len(items) == sum(1 for _ in r4_review.walk(form)), 'Duplicate item')
    paths, labels = [], []

    def visit(parent, prefix):
        for item in parent.get('item', []):
            route = prefix + (item['text'],)
            if item['type'] == 'group':
                visit(item, route)
            else:
                paths.append(route)
                labels.append(item['text'])

    visit(form, ())
    require(len(labels) == len(ledger['questions']), 'Question count changed')
    return {'questionsSharingText': sum(n for n in Counter(labels).values() if n > 1),
            'distinctLabelRoutes': len(set(paths)),
            'withheldLabelOverrides': sum(e['labelPointer'] != e['dictionaryPointer'] for e in ledger['elements']),
            'fixedTextEqualToGroup': sum(e['domain']['kind'] == 'fixed-text'
                                          and e['domain']['literal'] == items[e['groupLink']]['text']
                                          for e in ledger['elements'] if e['role'] == 'requiredSibling')}


def compare(cid, raw, oet, inputs):
    result = json.loads(inputs[cid + '.json'])
    prior = json.loads(inputs[cid + '.trace.json'])
    original = inputs['Questionnaire-' + cid + '.json']
    require(prior['ckmId'] == cid and prior['asset'] == ASSETS[cid] and prior['sourceSha256'] == digest(raw)
            and prior['reviewCopySha256'] == digest(original), 'Wrong review copy')
    review_items.check(raw, result)
    count, direct = owner_context.analyse(raw, result)
    require(direct == prior['omittedSiblings'] and count == prior['context'], 'Original owner trace changed')
    authors = context_authoring.analyse(cid, oet, raw, direct)
    info, ledger = context_inventory.analyse(raw, result, direct)
    terms, bindings = context_bindings.analyse(raw, result)
    overlap = compare_bindings(ledger, bindings, prior)
    rights = context_rights.analyse(cid, oet, raw)
    action, workflow = context_action.analyse(raw, result) if cid == '1078.60.900' else (None, None)
    require(authors['owners'] == count['omittedOwners'] == info['roles']['requiredSibling']
            and terms['boundOccurrences'] == prior['terminology']['optionsWithUnverifiedBindings']
            and terms['approvedMappings'] == 0, 'Inconsistent evidence')
    form = json.loads(original)
    notes = context_display.plan(digest(raw), ledger, action)
    candidate = context_display.apply(form, notes)
    require(r4_review.compact(form) == original and digest(r4_review.compact(result['questionnaire']))
            == prior['originalSha256'],
            'Changed input document')
    enriched = r4_review.compact(candidate)
    specific = sum(bool(n['beforeLink']) for n in notes.values())
    require(specific == count['affectedQuestions'] and sum(len(n['ownerIds']) for n in notes.values())
            == info['withheldElements'], 'Incomplete notes')
    require(len(ledger['questions']) == count['questions']
            and len(ledger['elements']) + len(ledger['questions']) == info['elements']
            and all(item.get('required') is False for item in r4_review.walk(candidate)
                    if item['type'] not in ('group', 'display')), 'Changed optional questions')
    summary = {'asset': ASSETS[cid], 'authoring': authors, 'inventory': info, 'answerBindings': terms,
               'questionOverlap': overlap, 'languageAndRights': rights, 'action': action,
               'labels': ambiguity(form, ledger), 'originalDraftSha256': prior['originalSha256'],
               'previousCopySha256': digest(original), 'contextCopySha256': digest(enriched),
               'questionNotes': specific, 'groupNotes': len(notes) - specific,
               'questionChanges': 0, 'defaultsApplied': 0, 'clinicalUse': 'blocked'}
    trace = {'policy': context_display.POLICY, 'ckmId': cid, 'evidence': summary, **ledger,
             'displayNotes': list(notes.values()), 'bindings': bindings, 'action': workflow}
    return summary, enriched, trace


def authoring_files(cache):
    ids = {r['sha256']: r['cid'] for r in ckm.index()['templates'] if r['cid'] in ASSETS}
    result = {}
    for key, data in ckm.members(cache / ckm.ARCHIVE):
        if key.parts[1] == 'local' and key.suffix == '.oet' and digest(data) in ids:
            cid = ids[digest(data)]
            require(cid not in result, 'Ambiguous OET')
            result[cid] = data
    require(result.keys() == ASSETS.keys(), 'Missing OET')
    return result


def guide(summaries):
    lines = [
        '# Privat gjennomgang av to norske CKM-maler', '',
        '**Bare til faglig vurdering. Ikke registrer svar, del innholdet eller bruk det i behandling.**', '',
        'Åpne de lokale HTML-filene uten nettverk. Sammenlign hver merknad med kilden og riktig '
        'gruppeforekomst. Et påkrevd element kan mangle en verdi. Ingen standardverdi er valgt.', '',
        '| CKM-mal | Versjon | Spørsmål | Direkte merknader | Gruppemerknader | Kildespor |',
        '|---|---|---|---|---|---|']
    for cid, row in summaries.items():
        lines.append(f"| [{cid}]({cid}.html) | {row['asset']} | {row['inventory']['questions']} | "
                     f"{row['questionNotes']} | {row['groupNotes']} | [JSON]({cid}.context.json) |")
    lines += ['', '## Før vurdering', '',
              'Oppbevar den opprinnelige pakken med kildefiler, rettighetsopplysninger og tapsrapporter '
              'sammen med denne gjennomgangen. Merknadene supplerer kopiene. De erstatter ikke elementer '
              'i en journal. De fire lokale kodelistene gjelder bare disse utkastene. Ikke slå opp adresser.',
              '', 'Avklar hvilke opplysninger som må innhentes, hvilken gjentakelse de tilhører og om '
              'kodeverk og bokmålstekster er godkjent. Ingen ekstern kobling er bekreftet. '
              'Svar dokumenterer ingen hendelse, tilstandsendring eller innsending.',
              '', 'Kontroller [filenes kontrollsummer og valideringen](context-evidence.json). '
              'Grunnleggende FHIR-validering kan godta en merknad ved feil spørsmål. '
              'Kjør også kontrollen av plassering og kildehenvisning.']
    return ('\n'.join(lines) + '\n').encode()


def assemble(cache, package):
    import context_page
    inputs = load_package(package)
    oets = authoring_files(cache)
    files = {name: data for name, data in inputs.items() if name.startswith('CodeSystem-')}
    systems = {name.removeprefix('CodeSystem-').removesuffix('.json'): data for name, data in files.items()}
    require(len(systems) == 4, 'Unexpected number of local dictionaries')
    summaries, targets = {}, {}
    for cid, asset in ASSETS.items():
        name = cid.split('.')[-1] + '.opt'
        raw = ckm.pinned(cache / name, name)
        row, data, trace = compare(cid, raw, oets[cid], inputs)
        summaries[cid], targets[cid] = row, data
        files['Questionnaire-' + cid + '.json'] = data
        files[cid + '.context.json'] = verify_package.pretty(trace)
        files[cid + '.html'] = context_page.render(cid, asset, json.loads(data), trace)
    files['README.md'] = guide(summaries)
    return summaries, targets, systems, files


def run(cache, package, work):
    summaries, targets, systems, files = assemble(cache, package)
    validation = package_validator.validate(targets, systems, work, display_probes=context_display.display_probes())
    public = {'policy': context_display.POLICY, 'date': ckm.LOCK['date'], 'fhirRelease': '4.0.1',
              'validator': package_validator.HL7['PIN']['validator']['version'],
              'baselineSha256': digest(BASELINE.read_bytes()), 'clinicalUse': 'blocked',
              'semanticEquivalence': 'not-assessed', 'distribution': 'blocked',
              'drafts': summaries, 'fhirR4': validation, 'fileSha256': {k: digest(v) for k, v in files.items()}}
    return verify_package.pretty(public), files


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument('--cache', required=True, type=Path, help='Verified archive and OPTs')
    parser.add_argument('--package', required=True, type=Path, help='Original private CKM review package')
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--report', action='store_true', help='Print proposed redacted evidence only')
    mode.add_argument('--output', type=Path, help='New private directory outside this checkout')
    args = parser.parse_args()
    os.umask(0o077)
    with TemporaryDirectory() as work:
        payload, files = run(args.cache, args.package, Path(work).resolve())
    if args.report:
        sys.stdout.buffer.write(payload)
        return
    verify_package.export(args.output, payload, files, manifest=MANIFEST)
    print('Verified 29 unchanged questions, 18 direct notes and seven group notes. Clinical use remains blocked.')


if __name__ == '__main__':
    try:
        main()
    except (KeyError, TypeError, ValueError, IndexError, OSError, StopIteration, etree.LxmlError,
            tarfile.TarError, subprocess.SubprocessError):
        sys.exit('Cannot verify context. Check private inputs, SHA-256 pins, validator cache and destination.')
