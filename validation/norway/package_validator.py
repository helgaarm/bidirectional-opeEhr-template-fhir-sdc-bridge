"""Validate private R4 companions in isolation and with only their local dictionaries loaded."""
from copy import deepcopy
import json
import os
from pathlib import Path
import re
import runpy
import subprocess

from r4_review import BASE, compact
from terms import digest, require

ROOT = Path(__file__).resolve().parents[2]
HL7 = runpy.run_path(str(ROOT / 'scripts/validate-questionnaires.py'))
SUCCESS = {'severity': 'information', 'code': 'informational', 'details': {'text': 'All OK'}}


def options(resource, path='Questionnaire'):
    for i, item in enumerate(resource.get('item', [])):
        current = f'{path}.item[{i}]'
        for j, option in enumerate(item.get('answerOption', [])):
            yield option['valueCoding'], f'{current}.answerOption[{j}].value.ofType(Coding)'
        yield from options(item, current)


def controls(form):
    # Mutate one field on the first option. All other options must still resolve.
    for name, field, value, severity, kind, reason in (
        ('unknown-code', 'code', 'invalid-probe', 'error', 'code-invalid', 'Unknown_Code_in_Version'),
        ('bad-display', 'display', 'Incorrect probe', 'error', 'invalid',
         'Display_Name_for__should_be_one_of__instead_of'),
        ('unknown-system', 'system', BASE + 'missing', 'information', 'unknown', 'UNKNOWN_CODESYSTEM'),
    ):
        probe = deepcopy(form)
        coding, path = next(options(probe))
        require(coding[field] != value, 'Invalid local control')
        coding[field] = value
        yield name, compact(probe), (severity, kind, reason, path + '.' + field)


def collect(bundle, expected):
    """Reject unrecognized information too. The CLI reports unresolved systems at this severity."""
    def metadata(obj, key, field):
        try:
            return HL7['extension'](obj, key, field)
        except SystemExit as error:
            raise ValueError('Invalid validator metadata') from error

    require(bundle['resourceType'] == 'Bundle' and bundle['type'] == 'collection', 'Invalid result')
    pending, messages = dict(expected), {}
    for entry in bundle['entry']:
        outcome = entry['resource']
        name = metadata(outcome, 'operationoutcome-file', 'valueString')
        require(name in pending and outcome['resourceType'] == 'OperationOutcome', 'Unexpected outcome')
        check = pending.pop(name)
        issue, = outcome['issue']
        if check is None:
            require(issue == SUCCESS, 'Unexpected diagnostic on review resource')
            message = {'severity': 'information', 'category': 'success'}
        else:
            severity, kind, reason, path = check
            require(issue['severity'] == severity and issue['code'] == kind
                    and metadata(issue, 'operationoutcome-message-id', 'valueCode') == reason
                    and issue.get('expression') == [path], 'Unexpected negative control diagnostic')
            message = {'severity': severity, 'messageId': reason, 'expression': path}
        messages[name] = [{**message, 'count': 1}]
    require(not pending, 'Missing validator outcome')
    return messages


def resources(targets, dictionaries):
    """Stage only compact, generated resources, keeping model strings out of evidence keys."""
    require(targets and dictionaries, 'Missing private resources')
    inputs, used, supplied = {}, set(), set()
    for mapping, kind in ((targets, 'Questionnaire'), (dictionaries, 'CodeSystem')):
        for key, raw in sorted(mapping.items()):
            doc = json.loads(raw)
            require(doc['resourceType'] == kind and compact(doc) == raw, 'Expected exact compact resource')
            if kind == 'Questionnaire':
                require(re.fullmatch(r'1078\.60\.[0-9]+', key), 'Invalid review ID')
                used.update((c['system'], c['version']) for c, _ in options(doc))
            else:
                require(re.fullmatch('[a-f0-9]{64}', key) and doc['id'] == key and doc['url'] == BASE + key,
                        'Invalid dictionary identity')
                supplied.add((doc['url'], doc['version']))
            inputs[key] = (digest(raw), doc, None)
    require(supplied == used, 'Missing, unreferenced or wrong-version dictionary')
    return inputs


def validate(targets: dict[str, bytes], dictionaries: dict[str, bytes], work: Path, *, display_probes=()) -> dict:
    """Use the verified offline cache once in a fresh, private working directory."""
    require(work.is_absolute() and not work.is_symlink() and not any(work.iterdir())
            and not work.stat().st_mode & 0o077, 'Expected empty private work directory')
    inputs = resources(targets, dictionaries)
    HL7['prepare'](Path(os.environ['POC_CACHE']).resolve(), work, False)
    standalone = HL7['validate'](work, list(inputs.values()))
    expected, loaded, records, staged = {}, work / 'dictionaries', {}, {}
    loaded.mkdir(mode=0o700)
    for key, case in zip(inputs, standalone['cases'][:-2], strict=True):
        name = case['case'] + '.json'
        expected[name] = None
        sha = inputs[key][0]
        require(sha == case['inputSha256'] == case['validatedBytesSha256'] == digest((work / name).read_bytes()),
                'Changed validator input')
        if key in targets:
            case['ckmId'] = key
            records[name] = {'case': case['case'], 'ckmId': key, 'validatedBytesSha256': sha}
        else:
            case['dictionaryId'] = key
            (loaded / name).write_bytes(dictionaries[key])
            staged[loaded / name] = sha
    for name, code in [('duplicate-link', 'que-2'), ('empty-group', 'que-1')]:
        expected[name + '.json'] = ('error', 'invariant', HL7['BASE'] + 'Questionnaire#' + code,
                                    HL7['ERROR_PATHS'][code])
    collect(json.loads((work / 'results.json').read_bytes()), expected)
    require(all(c['matchedExpectation'] for c in standalone['cases']), 'Standalone validation failed')

    expected = dict.fromkeys(records)
    cid = next(k for k in inputs if k in targets and next(options(inputs[k][1]), None))
    for name, raw, check in controls(inputs[cid][1]):
        file = name + '.json'
        (work / file).write_bytes(raw)
        records[file] = {'case': name, 'ckmId': cid, 'validatedBytesSha256': digest(raw)}
        expected[file] = check
    for name, data, rule in display_probes:
        file = name + '.json'
        require(re.fullmatch(r'display-[a-z]+', name) and file not in records and not (work / file).exists(),
                'Invalid display control')
        (work / file).write_bytes(data)
        expected[file] = (('error', 'invariant', HL7['BASE'] + 'Questionnaire#' + rule,
                           'Questionnaire.item[0].item[0]') if rule else None)
        records[file] = {'case': name, 'validatedBytesSha256': digest(data), 'bridgeAccepted': False,
                         'expectedInvariant': rule}
    subprocess.run(['java', '-Xmx2g', f'-Duser.home={work}', f'-Djava.io.tmpdir={work}',
                    '-jar', HL7['JAR'], '-version', '4.0.1', '-tx', 'n/a', '-no-http-access',
                    '-allow-example-urls', 'true', '-ig', loaded.name, '-output', 'local.json', *records],
                   cwd=work, check=True, timeout=180, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    staged.update((work / file, case['validatedBytesSha256']) for file, case in records.items())
    require(all(not path.is_symlink() and digest(path.read_bytes()) == sha for path, sha in staged.items()),
            'Changed local validator input')
    messages = collect(json.loads((work / 'local.json').read_bytes()), expected)
    for file, case in records.items():
        case.update(matchedExpectation=True, messages=messages[file])
    return {'standalone': standalone, 'local': {'http': False, 'terminologyServer': False,
            'dictionaryCount': len(dictionaries), 'cases': list(records.values())}}
