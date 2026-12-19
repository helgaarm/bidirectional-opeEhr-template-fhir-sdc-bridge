"""Fictional display and refusal controls. No cache or terminology service."""
from copy import deepcopy
import json
from pathlib import Path
import sys
import unittest
from xml.etree import ElementTree as ET

sys.path.insert(0, str(Path(__file__).resolve().parent))
import context_display as display
from r4_review import compact, walk


def fixture():
    groups, questions, elements = [], [], []
    for index in ('1', '2'):
        group, q, owner = 'g' + index, 'q' + index, 'e' + index
        questions.append({'questionId': q, 'linkId': q, 'siblingIds': [owner], 'groupId': group})
        groups.append({'linkId': group, 'type': 'group', 'text': 'Like', 'required': False, 'repeats': True,
                       'item': [{'type': 'boolean', 'text': 'Samme', 'linkId': q, 'required': False,
                                 'repeats': False}]})
        elements.append({'ownerId': owner, 'ownerPointer': '/synthetic/' + index, 'groupId': group,
                         'groupLink': group, 'beforeLink': q, 'label': 'Test <img src="x"/> &',
                         'relatedQuestions': [q], 'role': 'requiredSibling', 'applied': False,
                         'itemsExistence': {'min': 1, 'max': 1}, 'occurrences': {'min': 1, 'max': 1},
                         'valueExistence': {'min': 0, 'max': 1},
                         'domain': {'kind': 'external-code', 'options': [{'display': 'A'}, {'display': 'B'}]}})
    elements.append({**elements[0], 'ownerId': 'extra', 'ownerPointer': '/synthetic/extra',
                     'beforeLink': None, 'relatedQuestions': ['q1'], 'role': 'sharedCollection',
                     'itemsExistence': {'min': 0, 'max': 1}, 'domain': {'kind': 'fixed-text', 'literal': 'Test'}})
    form = {'resourceType': 'Questionnaire', 'language': 'nb', 'title': 'Test', 'experimental': True,
            'status': 'draft', 'text': {'status': 'additional', 'div': 'Test'}, 'item': groups}
    return form, {'questions': questions, 'elements': elements}


class ContextDisplayTests(unittest.TestCase):
    def test_same_text_separate_occurrences_and_no_executable_fields(self):
        form, ledger = fixture()
        previous = compact([form, ledger])
        notes = display.plan('a' * 64, ledger)
        copy = display.apply(form, notes)
        self.assertEqual(previous, compact([form, ledger]))
        self.assertEqual(copy, display.apply(form, notes))
        self.assertEqual([i['type'] for i in walk(copy)],
                         ['group', 'display', 'display', 'boolean', 'group', 'display', 'boolean'])
        items = list(walk(copy))
        self.assertEqual(len(set(i['linkId'] for i in items)), len(items))
        for item in items:
            if item['type'] == 'display':
                self.assertEqual(set(item), {'linkId', 'type', 'text'})
                self.assertIn('Test <img', item['text'])
            if item['type'] == 'boolean':
                self.assertFalse(item['required'])
                self.assertNotIn('initial', item)
        self.assertIn('«A» eller «B»', items[2]['text'])
        root = ET.fromstring(copy['text']['div'])
        self.assertFalse(root.findall('.//{*}img'))
        self.assertIn('<img', ''.join(root.itertext()))
        self.assertIn('Kildens ordliste viser', ''.join(root.itertext()))
        self.assertIn('Ja eller nei', ''.join(root.itertext()))
        self.assertNotIn(display.LOCAL_LISTS, ''.join(root.itertext()))
        newer = display.plan('b' * 64, ledger)
        self.assertTrue(all(notes[k]['display']['linkId'] != newer[k]['display']['linkId'] for k in notes))

    def test_preserve_neighbour_identity_presence_and_input_status(self):
        original, ledger = fixture()
        for change in ({'beforeLink': 'q2'}, {'applied': True}, {'itemsExistence': {'min': 0}},
                       {'occurrences': {'min': 0}}, {'valueExistence': {'min': 1, 'max': 1}},
                       {'ownerId': 'e2'}, {'role': 'inferred'}):
            altered = deepcopy(ledger)
            altered['elements'][0].update(change)
            with self.assertRaises(ValueError):
                display.plan('a' * 64, altered)
        notes = display.plan('a' * 64, ledger)
        for key, value in [('language', 'en'), ('status', 'active'), ('experimental', False)]:
            with self.assertRaises(ValueError):
                display.apply({**original, key: value}, notes)
        ledger['elements'][0]['label'] = 'Invisible\u202e'
        with self.assertRaises(ValueError):
            display.apply(original, display.plan('a' * 64, ledger))

    def test_unexpected_answer_fields_lost_or_crossed_notes_and_changed_question_fail(self):
        form, ledger = fixture()
        notes = display.plan('0' * 64, ledger)
        for mutation in ('lost', 'swapped', 'initial', 'changed', 'readonly', 'duplicate', 'text', 'answer'):
            bad = display.apply(form, notes)
            first, second = [g['item'] for g in bad['item']]
            if mutation == 'lost':
                first.pop(1)
            elif mutation == 'swapped':
                first[1], second[0] = second[0], first[1]
            elif mutation == 'changed':
                first[2]['required'] = True
            elif mutation == 'duplicate':
                second[0]['linkId'] = first[1]['linkId']
            elif mutation == 'initial':
                first[1]['initial'] = [{'valueBoolean': False}]
            elif mutation == 'readonly':
                first[1]['readOnly'] = False
            elif mutation == 'text':
                first[1]['text'] = 'Changed'
            else:
                first[2]['initial'] = [{'valueBoolean': False}]
            bad['text'] = display.form_text(bad)
            with self.assertRaises(ValueError, msg=mutation):
                display.verify(form, bad, notes)

    def test_six_display_controls_include_a_structurally_legal_misplacement(self):
        cases = list(display.display_probes())
        self.assertEqual([row[2] for row in cases], ['que-6', 'que-9', 'que-8', 'que-3', 'que-1', None])
        self.assertEqual([i['linkId'] for i in walk(json.loads(cases[-1][1]))], ['g', 'a', 'n', 'b'])


if __name__ == '__main__':
    unittest.main()
