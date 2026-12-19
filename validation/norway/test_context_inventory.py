"""Synthetic XML evidence and private package controls for the context replay."""
from copy import deepcopy
from pathlib import Path
import json
import os
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from lxml import etree as ET

sys.path.insert(0, str(Path(__file__).resolve().parent))
import context_inventory as inventory
import verify_context as runner
from review_items import local_xml, objects
from terms import digest
from test_owner_context import example


class InventoryTests(unittest.TestCase):
    def test_scope_follows_the_attribute_occurrence_through_nested_groups(self):
        attr = ET.fromstring('<attributes><existence><lower>1</lower></existence>'
                             '<children><occurrences><lower>1</lower></occurrences></children>'
                             '<children/><children><attributes><children/></attributes></children></attributes>')
        owner, direct, branch = attr.findall('children')
        descendant = branch.find('attributes/children')
        outside = deepcopy(direct)
        data = {direct: 'first', descendant: 'second', outside: 'third'}
        self.assertEqual(inventory.classify(owner, data), ('requiredSibling', ['first']))
        attr.find('existence/lower').text = '0'
        self.assertEqual(inventory.classify(owner, data), ('sharedCollection', ['first', 'second']))
        self.assertEqual(inventory.classify(owner, {outside: 'third'}), ('separateBranch', []))
        attr.find('existence/lower').text = '1'
        self.assertEqual(inventory.classify(owner, {descendant: 'q'}), ('sharedCollection', ['q']))
        extra = ET.SubElement(attr, 'children')
        with self.assertRaises(ValueError):
            inventory.classify(owner, data | {extra: 'fourth'})

    def test_independent_limits_and_no_required_value_from_required_owner(self):
        raw, _ = example()
        _, owner = local_xml(raw).find('definition/attributes/children/attributes').findall('children')
        card = ET.SubElement(owner.getparent(), 'cardinality')
        interval = ET.SubElement(card, 'interval')
        ET.SubElement(interval, 'lower').text = '1'
        ET.SubElement(interval, 'upper_unbounded').text = 'true'
        limits = {'min': 1, 'max': 1}
        node = {'existence': limits, 'occurrences': limits,
                'cardinality': {'min': 1, 'max': None, 'ordered': False, 'unique': False}}
        values = owner.findall('attributes/children')
        out = inventory.presence(owner, node, values)
        self.assertEqual(out['valueExistence'], {'min': 0, 'max': 1})
        for k in node:
            with self.assertRaises(ValueError):
                inventory.presence(owner, {**node, k: {**node[k], 'min': 0}}, values)
        owner.find('attributes/existence/lower').text = '1'
        with self.assertRaises(ValueError):
            inventory.presence(owner, node, values)

    def test_domain_preserves_two_terms_in_order_and_requires_the_inner_dictionary(self):
        raw, _ = example(extra='<code_list>other</code_list>')
        top = local_xml(raw).find('definition')
        pointers = {e: p for e, p, *_ in objects(top)}
        scope = top.find('attributes/children')
        values = scope.findall('attributes/children/attributes/children')
        for outside in (top, scope):
            entry = ET.SubElement(outside, 'term_definitions', code='private-system::other')
            ET.SubElement(entry, 'items', id='text').text = 'different' if outside is top else 'inner'
            if outside is top:
                with self.assertRaises(ValueError):
                    inventory.domain(values, scope, pointers)
        part = inventory.domain(values, scope, pointers)
        self.assertEqual([o['display'] for o in part['options']], ['private-name', 'inner'])
        self.assertTrue(all(o['verification'] == 'unresolved' for o in part['options']))
        values[0].find('attributes/children/code_list').text = 'other'
        with self.assertRaises(ValueError):
            inventory.domain(values, scope, pointers)

    def test_no_silent_collapse_of_text_or_alternative_types(self):
        text, _ = example(text=True)
        top = local_xml(text).find('definition')
        scope = top.find('attributes/children')
        values = scope.findall('attributes/children/attributes/children')
        pointers = {e: p for e, p, *_ in objects(top)}
        self.assertEqual(inventory.domain(values, scope, pointers)['literal'], 'private-literal')
        ET.SubElement(values[0].find('attributes/children/item'), 'list').text = 'extra'
        with self.assertRaises(ValueError):
            inventory.domain(values, scope, pointers)
        text, identifier = [ET.fromstring(f'<children><rm_type_name>{v}</rm_type_name></children>')
                            for v in ('DV_TEXT', 'DV_IDENTIFIER')]
        pointers = {text: 'one', identifier: 'two'}
        self.assertEqual(inventory.domain([text, identifier], scope, pointers),
                         {'types': ['DV_TEXT', 'DV_IDENTIFIER'], 'kind': 'type-only',
                          'valuePointers': ['one', 'two']})
        with self.assertRaises(ValueError):
            inventory.domain([identifier, text], scope, pointers)

    def test_aggregate_overlap_must_follow_questions_and_previous_links(self):
        questions = [{'questionId': k, 'linkId': k, 'questionPointer': k,
                      'siblingIds': ['e'] if k in 'ab' else []} for k in 'abcd']
        ledger = {'questions': questions}
        option = {'optionIndex': 1, 'sourceId': 'leaf', 'codePointer': 'code', 'textPointer': 'text',
                  'definitionPointer': 'meaning', 'unverifiedBindings': ['pointer'], 'approval': 'unresolved'}
        rows = [dict(questions[i], options=[option]) for i in (1, 2)]
        previous = {'options': [dict(option, linkId=k) for k in 'bc']}
        self.assertEqual(runner.compare_bindings(ledger, rows, previous),
                         {'both': 1, 'onlySibling': 1, 'onlyAnswerBinding': 1, 'neither': 1})
        with self.assertRaises(ValueError):
            runner.compare_bindings(ledger, rows[::-1], previous)
        previous['options'][0]['approval'] = 'approved'
        with self.assertRaises(ValueError):
            runner.compare_bindings(ledger, rows, previous)


class PackagePinTests(unittest.TestCase):
    def test_cache_must_be_private_complete_unchanged_and_free_of_links(self):
        with TemporaryDirectory() as tmp:
            folder = Path(tmp)
            source = folder / 'data.json'
            baseline = folder / 'manifest.json'
            source.write_bytes(b'{}')
            baseline.write_text(json.dumps({'fileSha256': {'data.json': digest(b'{}')}}))
            with patch.object(runner, 'BASELINE', baseline):
                self.assertEqual(runner.load_package(folder), {'data.json': b'{}'})
                source.write_bytes(b'{ }')
                with self.assertRaises(ValueError):
                    runner.load_package(folder)
                source.unlink()
                with self.assertRaises(ValueError):
                    runner.load_package(folder)
                source.symlink_to(baseline)
                with self.assertRaises(OSError):
                    runner.load_package(folder)
                source.unlink()
                source.write_bytes(b'{}')
                os.chmod(folder, 0o750)
                with self.assertRaises(ValueError):
                    runner.load_package(folder)


class RedactedEvidenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.proof = json.loads((runner.HERE / runner.MANIFEST).read_bytes())

    def test_unchanged_questions_are_tied_to_both_review_packages(self):
        baseline = runner.BASELINE.read_bytes()
        self.assertEqual(self.proof['baselineSha256'], digest(baseline))
        self.assertEqual(self.proof['clinicalUse'], 'blocked')
        self.assertEqual(self.proof['distribution'], 'blocked')
        self.assertEqual(self.proof['semanticEquivalence'], 'not-assessed')
        previous = json.loads(baseline)['drafts']
        cases = self.proof['fhirR4']
        expected = {'1078.60.859': (46, 18, 28, 17, 6), '1078.60.900': (14, 11, 3, 1, 1)}
        self.assertEqual(set(self.proof['drafts']), set(expected))
        for cid, row in self.proof['drafts'].items():
            inv = row['inventory']
            self.assertEqual((inv['elements'], inv['questions'], inv['withheldElements'],
                              row['questionNotes'], row['groupNotes']), expected[cid])
            self.assertEqual(sum(inv['roles'].values()), inv['withheldElements'])
            self.assertEqual(row['questionNotes'], inv['roles']['requiredSibling'])
            self.assertEqual(row['previousCopySha256'], previous[cid]['reviewCopySha256'])
            self.assertEqual(row['contextCopySha256'], self.proof['fileSha256']['Questionnaire-' + cid + '.json'])
            self.assertEqual((row['questionChanges'], row['defaultsApplied'],
                              row['answerBindings']['approvedMappings']), (0, 0, 0))
            for run in cases.values():
                self.assertIn(row['contextCopySha256'], [c['validatedBytesSha256'] for c in run['cases']])

    def test_validator_cannot_detect_a_syntactically_correct_misplaced_note(self):
        controls = {c['case']: c for c in self.proof['fhirR4']['local']['cases']
                    if c['case'].startswith('display-')}
        self.assertEqual(len(controls), 6)
        for key, control in controls.items():
            self.assertFalse(control['bridgeAccepted'])
            self.assertTrue(control['matchedExpectation'])
            if key == 'display-misplaced':
                self.assertEqual(control['messages'], [{'category': 'success', 'count': 1, 'severity': 'information'}])
            else:
                self.assertEqual([m['severity'] for m in control['messages']], ['error'])
                self.assertTrue(control['messages'][0]['messageId'].endswith('#' + control['expectedInvariant']))

    def test_no_private_payload_fields_in_evidence(self):
        private = {'label', 'display', 'code', 'literal', 'text', 'pointer', 'utf8', 'resourceType',
                   'questionnaire', 'questionPointer', 'url', 'linkId', 'answerOption', 'definitionPointer'}

        def inspect(value):
            if isinstance(value, dict):
                self.assertFalse(private.intersection(value))
                for child in value.values():
                    inspect(child)
            elif isinstance(value, list):
                for child in value:
                    inspect(child)

        inspect(self.proof)


if __name__ == '__main__':
    unittest.main()
