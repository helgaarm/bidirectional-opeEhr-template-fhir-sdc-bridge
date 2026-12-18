"""Only synthetic, partial review inputs. No clinical dictionaries in source control."""
from copy import deepcopy
from pathlib import Path
import sys
import unittest
from xml.etree import ElementTree as ET

sys.path.insert(0, str(Path(__file__).resolve().parent))
import r4_review as r4
from review_items import NS, TYPE
from terms import digest


def example():
    """Two occurrences of one fictional archetype, reusing the same local code."""
    fake = '<img src="x"/> & Ø'
    xml = ET.Element('template', {'xmlns': NS})
    root = ET.SubElement(xml, 'definition')
    rows, items, losses = [], [], []
    for i, display in enumerate([fake, 'Alternativ B'], 1):
        role = ET.SubElement(root, 'attributes')
        ET.SubElement(role, 'rm_attribute_name').text = 'items'
        scope = ET.SubElement(role, 'children')
        ET.SubElement(ET.SubElement(scope, 'archetype_id'), 'value').text = 'fixture'
        term = ET.SubElement(scope, 'term_definitions', code='at0001')
        ET.SubElement(term, 'items', id='description').text = fake
        ET.SubElement(term, 'items', id='text').text = display
        attr = ET.SubElement(scope, 'attributes')
        ET.SubElement(attr, 'rm_attribute_name').text = 'defining_code'
        leaf = ET.SubElement(attr, 'children', {TYPE: 'C_CODE_PHRASE'})
        ET.SubElement(ET.SubElement(leaf, 'terminology_id'), 'value').text = 'local'
        ET.SubElement(leaf, 'code_list').text = 'at0001'
        link = str(i)
        pointer = f'/template/definition/attributes[{i}]/children[1]/attributes[1]/children[1]'
        rows.append({'pointer': pointer, 'sourceId': link, 'linkId': link, 'rmClass': 'CODE_PHRASE'})
        if i == 2:
            ET.SubElement(ET.SubElement(scope, 'term_bindings'), 'items', code='at0001')
            losses.append({'code': 'OPT_ANSWER_BINDING', 'sourceId': link, 'pointer': pointer + '/code_list[1]'})
        items.append({'type': 'choice', 'text': fake, 'linkId': link, 'required': False, 'repeats': False,
                      'answerOption': [{'valueCoding': {'code': 'at0001', 'display': display}}]})
    raw = ET.tostring(xml, encoding='utf-8')
    q = {'resourceType': 'Questionnaire', 'title': fake, 'language': 'nb', 'status': 'draft',
         'experimental': True, 'item': items}
    report = {'source': {'sha256': digest(raw)}, 'target': {'sha256': digest(r4.compact(q))},
              'coverage': {'structural': {'metadataOnly': 17}}, 'losses': losses}
    return raw, {'questionnaire': q, 'report': report, 'manifest': {'nodes': rows}}


class DraftChecks(unittest.TestCase):
    def test_scope_identity_and_no_source_mutation(self):
        raw, result = example()
        before = r4.compact(result)
        draft, systems, trace = r4.enrich(raw, result, [])
        self.assertEqual(r4.compact(result), before)
        self.assertEqual(r4.enrich(raw, result, []), (draft, systems, trace))
        self.assertEqual(len(systems), 2)
        for key, scope in trace['dictionaries'].items():
            for pos in range(4):
                args = [digest(raw), scope['pointer'], scope['archetypeId'], 'nb']
                self.assertEqual(r4.identity(*args), key)
                args[pos] += '2'
                self.assertNotEqual(r4.identity(*args), key)
        for i, item in enumerate(draft['item']):
            c = item['answerOption'][0]['valueCoding']
            entry = trace['options'][i]
            cs = systems[entry['dictionaryId']]
            self.assertEqual((c['system'], c['version']), (cs['url'], cs['version']))
            self.assertEqual((c['code'], c['display']), ('at0001', cs['concept'][0]['display']))
            self.assertEqual(len(entry['unverifiedBindings']), i)
            self.assertEqual(entry['approval'], 'unresolved')
            self.assertTrue(entry['definitionPointer'].endswith('term_definitions[1]/items[1]'))
            self.assertTrue(entry['textPointer'].endswith('term_definitions[1]/items[2]'))
            self.assertEqual(cs['content'], 'complete')
            self.assertTrue(cs['caseSensitive'])

    def test_narrative_keeps_source_as_text_and_marks_affected_question(self):
        raw, result = example()
        draft, systems, _ = r4.enrich(raw, result, [{'linkId': '2'}])
        for resource in [draft, *systems.values()]:
            self.assertEqual(resource['text']['status'], 'additional')
            root = ET.fromstring(resource['text']['div'])
            self.assertEqual(root.tag, '{http://www.w3.org/1999/xhtml}div')
            self.assertEqual(root.get('{http://www.w3.org/XML/1998/namespace}lang'), 'nb')
            self.assertTrue(all(n.tag.partition('}')[2] in ('div', 'p', 'h2', 'ul', 'li') for n in root.iter()))
            self.assertIn(result['questionnaire']['title'], ''.join(root.itertext()))
        rows = ET.fromstring(draft['text']['div']).findall('{*}ul/{*}li')
        self.assertEqual(['naboelement' in ''.join(n.itertext()) for n in rows], [False, True])
        for text in ('a\u202eb', 'a\u0001b', '  '):
            with self.assertRaises(ValueError):
                r4.heading(text)

    def test_wrong_dictionary_version_or_unexplained_edit_fails(self):
        raw, result = example()
        draft, systems, trace = r4.enrich(raw, result, [])
        for change in ('system', 'version', 'option', 'initial', 'structure', 'display', 'dictionary'):
            q, d = deepcopy(draft), deepcopy(systems)
            item = q['item'][0]
            c = item['answerOption'][0]['valueCoding']
            if change == 'system':
                c['system'] = q['item'][1]['answerOption'][0]['valueCoding']['system']
            elif change == 'version':
                c['version'] = '1'
            elif change == 'option':
                item['answerOption'].clear()
            elif change == 'initial':
                item['initial'] = [{'valueCoding': c}]
            elif change == 'structure':
                item['required'] = 0
            elif change == 'display':
                c['display'] = 'Other'
            else:
                next(iter(d.values()))['concept'] *= 2
            with self.subTest(change=change), self.assertRaises((ValueError, KeyError)):
                r4.verify_delta(result['questionnaire'], q, d, trace['options'])

    def test_reject_stale_target_missing_bindings_and_invalid_local_terms(self):
        raw, result = example()
        with self.assertRaises(ValueError):
            r4.enrich(raw + b' ', result, [])
        for bad in (b'at 01', b'AT0001', b'at0001.'):
            altered = raw.replace(b'at0001', bad)
            with self.assertRaises(ValueError):
                r4.source_concept(r4.review_items.local_xml(altered).find('definition/attributes/children'),
                                  '/fixture', bad.decode())
        result['report']['losses'].clear()
        with self.assertRaises(ValueError):
            r4.enrich(raw, result, [])
        result['questionnaire']['item'].clear()
        with self.assertRaises(ValueError):
            r4.enrich(raw, result, [])


if __name__ == '__main__':
    unittest.main()
