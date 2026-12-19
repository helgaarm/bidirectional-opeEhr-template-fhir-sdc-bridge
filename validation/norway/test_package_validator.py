"""Synthetic controls for the private R4 package runner. No cache or clinical model needed."""
from copy import deepcopy
import json
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import package_validator as runner


CID = '1078.60.1'
KEY = 'd' * 64
CODING = {'code': 'probe', 'display': 'Hidden', 'system': runner.BASE + KEY, 'version': '1'}
DRAFT = {'status': 'draft', 'experimental': True, 'language': 'nb', 'text': {'status': 'generated',
         'div': '<div xmlns="http://www.w3.org/1999/xhtml" lang="nb" xml:lang="nb">Probe – Hidden</div>'}}
CHOICE = {'linkId': 'q', 'type': 'choice', 'text': 'Probe', 'answerOption': [{'valueCoding': CODING}]}
FORM = {'resourceType': 'Questionnaire', **DRAFT, 'item': [{'linkId': 'g', 'type': 'group', 'item': [CHOICE]}]}
SYSTEM = {'resourceType': 'CodeSystem', **DRAFT, 'id': KEY, 'url': CODING['system'], 'version': '1',
          'caseSensitive': True, 'content': 'complete', 'concept': [{'code': 'probe', 'display': 'Hidden'}]}
PATH = 'Questionnaire.item[0].item[0].answerOption[0].value.ofType(Coding)'


def entry(name, check=None):
    issue = runner.SUCCESS
    if check:
        severity, kind, reason, path = check
        issue = {'severity': severity, 'code': kind, 'expression': [path], 'details': {'text': 'Hidden'},
                 'extension': [{'url': runner.HL7['BASE'] + 'operationoutcome-message-id', 'valueCode': reason}]}
    return {'resource': {'resourceType': 'OperationOutcome', 'issue': [issue], 'extension': [
        {'url': runner.HL7['BASE'] + 'operationoutcome-file', 'valueString': name}]}}


class PackageValidatorTests(unittest.TestCase):
    def test_linkage_and_exact_bytes(self):
        raw = runner.compact(FORM)
        valid = {KEY: runner.compact(SYSTEM)}
        inputs = runner.resources({CID: raw}, valid)
        self.assertEqual(inputs[CID][0], runner.digest(raw))
        self.assertEqual(inputs[KEY][0], runner.digest(valid[KEY]))
        for change in ({'version': '2'}, {'url': runner.BASE + 'other'}, {'id': 'f' * 64}):
            with self.assertRaises(ValueError):
                runner.resources({CID: raw}, {KEY: runner.compact({**SYSTEM, **change})})
        for targets, systems in (({CID: raw}, {}), ({CID: raw + b' '}, valid), ({'Hidden': raw}, valid)):
            with self.assertRaises(ValueError):
                runner.resources(targets, systems)

    def test_controls_change_one_field_and_redact_diagnostics(self):
        expected = {'draft': None}
        original = deepcopy(FORM)
        for name, raw, check in runner.controls(FORM):
            coding, path = next(runner.options(json.loads(raw)))
            field, = [key for key in CODING if coding[key] != CODING[key]]
            self.assertEqual(path, PATH)
            self.assertEqual(check[-1], PATH + '.' + field)
            expected[name] = check
        self.assertEqual(FORM, original)
        self.assertEqual(expected['unknown-code'][2], 'Unknown_Code_in_Version')
        self.assertEqual(expected['bad-display'][2], 'Display_Name_for__should_be_one_of__instead_of')
        self.assertEqual(expected['unknown-system'], ('information', 'unknown', 'UNKNOWN_CODESYSTEM', PATH + '.system'))
        bundle = {'resourceType': 'Bundle', 'type': 'collection',
                  'entry': [entry(k, v) for k, v in reversed(expected.items())]}
        messages = runner.collect(bundle, expected)
        self.assertEqual(set(messages), set(expected))
        self.assertNotIn('Hidden', json.dumps(messages))

    def test_information_is_not_automatically_success(self):
        missing = ('information', 'unknown', 'UNKNOWN_CODESYSTEM', PATH + '.system')
        draft, probe = entry('draft'), entry('probe', missing)
        extra = deepcopy(draft)
        extra['resource']['issue'].append(probe['resource']['issue'][0])
        missing_id = deepcopy(probe)
        missing_id['resource']['issue'][0]['extension'].clear()
        for entries in ([draft], [draft, probe, probe], [extra, probe], [entry('draft', missing), probe],
                        [draft, missing_id], [draft, entry('probe')],
                        [draft, entry('probe', (*missing[:3], PATH + '.code'))],
                        [draft, entry('probe', ('error', *missing[1:]))]):
            with self.assertRaises(ValueError):
                runner.collect({'resourceType': 'Bundle', 'type': 'collection', 'entry': entries},
                               {'draft': None, 'probe': missing})


if __name__ == '__main__':
    unittest.main()
