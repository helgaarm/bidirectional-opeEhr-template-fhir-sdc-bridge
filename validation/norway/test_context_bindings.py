"""Invented answer dictionaries, assertions and review occurrences."""
from copy import deepcopy
import json
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
from context_bindings import analyse
from review_items import NS, local_xml, objects, refs
from terms import digest


def assertion(local, target, system='private-system'):
    return (f'<items code="{local}"><value><terminology_id><value>{system}</value></terminology_id>'
            f'<code_string>{target}</code_string></value></items>')


def example(other_system=False, alter=None):
    """One path and archetype ID, three scopes. An outer assertion must not fill the third."""
    codes = ['at791234', 'at791235']
    question = ('<children><rm_type_name>ELEMENT</rm_type_name>'
                '<attributes><rm_attribute_name>value</rm_attribute_name>'
                '<existence><lower>0</lower><upper>1</upper></existence><children>'
                '<rm_type_name>DV_CODED_TEXT</rm_type_name><attributes>'
                '<rm_attribute_name>defining_code</rm_attribute_name>'
                '<children xsi:type="C_CODE_PHRASE"><rm_type_name>CODE_PHRASE</rm_type_name>'
                '<terminology_id><value>local</value></terminology_id>'
                + ''.join(f'<code_list>{c}</code_list>' for c in codes)
                + '</children></attributes></children></attributes></children>')
    scopes = []
    for i in range(3):
        dictionary = ''.join(f'<term_definitions code="{c}"><items id="text">private-display-{j}</items>'
                             f'<items id="description">private-description-{i}-{j}</items></term_definitions>'
                             for j, c in enumerate(codes))
        if i < 2:
            system = 'private-other' if other_system and i else 'private-system'
            dictionary += (f'<term_bindings terminology="{system}">'
                           + assertion(codes[0], f'private-target-{i}', system)
                           + assertion(codes[1], 'private-shared', system) + '</term_bindings>')
        scopes.append('<children><rm_type_name>CLUSTER</rm_type_name>'
                      '<archetype_id><value>private-repeated</value></archetype_id>'
                      '<attributes><rm_attribute_name>items</rm_attribute_name>' + question * (2 if i == 0 else 1)
                      + '</attributes>' + dictionary + '</children>')
    xml = (f'<template xmlns="{NS}" xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance">'
           '<definition><rm_type_name>COMPOSITION</rm_type_name><archetype_id><value>private-root</value>'
           '</archetype_id><attributes><rm_attribute_name>content</rm_attribute_name>' + ''.join(scopes)
           + '</attributes><term_bindings terminology="private-system">' + assertion(codes[0], 'private-outer')
           + '</term_bindings></definition></template>')
    if alter:
        xml = xml.replace(*alter)
    raw = xml.encode()
    nodes, rows, losses, forms, items = {}, [], [], [], []
    for i, (obj, pointer, path, parent, _) in enumerate(objects(local_xml(raw).find('definition')), 1):
        key, rm = f'opt-{i}', obj.findtext('rm_type_name')
        node = {'id': key, 'rmClass': rm, 'sourceRefs': refs(pointer)}
        if parent is not None:
            node['parentId'] = nodes[parent]['id']
        nodes[obj] = node
        row = {'sourceId': key, 'rmClass': rm, 'pointer': pointer, 'path': path, 'disposition': 'projected'}
        rows.append(row)
        if rm == 'ELEMENT':
            link = 'oe-' + digest(f'opt-review|{digest(raw)}|{pointer}'.encode())[:32]
            row['linkId'] = link
        if rm == 'CODE_PHRASE':
            row['linkId'] = link
            terms = [{'purpose': 'answer', 'scope': 'local', 'archetypeId': 'private-repeated', 'code': c,
                      'language': 'nb', 'display': f'private-display-{j}', 'status': 'unresolved'}
                     for j, c in enumerate(codes)]
            node['semantics'] = {'terms': terms}
            forms.append({'linkId': link, 'answerType': 'choice', 'options': deepcopy(terms)})
            items.append({'linkId': link, 'type': 'choice', 'answerOption': [
                {'valueCoding': {'code': t['code'], 'display': t['display']}} for t in terms]})
            if len(items) <= 3:
                for j in (1, 2):
                    losses.append({'code': 'OPT_ANSWER_BINDING', 'required': False, 'sourceId': key,
                                   'pointer': f'{pointer}/code_list[{j}]', 'document': 'source',
                                   'property': 'termBindings'})
    return raw, {'report': {'source': {'sha256': digest(raw)}, 'losses': losses}, 'manifest': {'nodes': rows},
                 'canonical': {'clinical': {'nodes': list(nodes.values())}, 'form': {'items': forms}},
                 'questionnaire': {'item': items}}


class ContextBindingTests(unittest.TestCase):
    def test_no_choices_no_binding_evidence(self):
        raw = (f'<template xmlns="{NS}"><definition><rm_type_name>COMPOSITION</rm_type_name>'
               '</definition></template>').encode()
        pointer = '/template/definition'
        node = {'id': 'opt-1', 'rmClass': 'COMPOSITION', 'sourceRefs': refs(pointer)}
        row = {'sourceId': 'opt-1', 'rmClass': 'COMPOSITION', 'pointer': pointer}
        result = {'report': {'source': {'sha256': digest(raw)}, 'losses': []}, 'manifest': {'nodes': [row]},
                  'canonical': {'clinical': {'nodes': [node]}, 'form': {'items': []}}, 'questionnaire': {}}
        public, trace = analyse(raw, result)
        self.assertEqual((set(public.values()), trace), ({0}, []))

    def test_count_occurrences_separately_from_literals_and_assertions(self):
        raw, result = example()
        before = deepcopy(result)
        public, trace = analyse(raw, result)
        self.assertEqual(public, {'choiceQuestions': 4, 'boundQuestions': 3, 'optionOccurrences': 8,
                                  'boundOccurrences': 6, 'unboundOccurrences': 2, 'choiceScopes': 3,
                                  'boundScopes': 2, 'sourceBindingEntries': 5, 'referencedBindingEntries': 4,
                                  'systems': 1, 'versionedOccurrences': 0, 'distinctTargets': 3,
                                  'localCodesWithDifferentTargets': 1, 'localCodesWithAndWithoutBindings': 2,
                                  'targetsWithDifferentDefinitions': 1, 'targetsWithDifferentDisplays': 0,
                                  'approvedMappings': 0})
        first, repeated, other, unbound = trace
        self.assertNotEqual(first['questionId'], repeated['questionId'])
        self.assertEqual(first['scopePointer'], repeated['scopePointer'])
        self.assertNotEqual(first['scopePointer'], other['scopePointer'])
        one, two = first['options']
        self.assertNotEqual(one['codePointer'], repeated['options'][0]['codePointer'])
        self.assertEqual(one['unverifiedBindings'], repeated['options'][0]['unverifiedBindings'])
        binding = first['scopePointer'] + '/term_bindings[1]/items[2]'
        self.assertEqual(two['unverifiedBindings'], [binding])
        self.assertEqual(two['targetPointer'], binding + '/value/code_string')
        self.assertEqual(two['systemPointer'], binding + '/value/terminology_id/value')
        self.assertFalse(two['versionPresent'])
        self.assertTrue(two['targetHasDifferentDefinitions'])
        self.assertFalse(two['localCodeHasDifferentTargets'])
        self.assertTrue(one['localCodeHasDifferentTargets'])
        self.assertTrue(all(o['localCodeHasBoundAndUnboundUses'] and not o['unverifiedBindings']
                            and 'targetPointer' not in o for o in unbound['options']))
        for token in ('private-', 'at79123'):
            self.assertNotIn(token, json.dumps([public, trace]))
        self.assertEqual(result, before)

    def test_same_target_string_in_different_systems(self):
        public, _ = analyse(*example(other_system=True))
        self.assertEqual((public['systems'], public['distinctTargets'], public['targetsWithDifferentDefinitions']),
                         (2, 4, 0))

    def test_review_ambiguous_changed_or_versioned_assertions_again(self):
        entry = assertion('at791234', 'private-target-0')
        for edit in [(entry, entry * 2), ('private-target-0', ' '), ('private-system', 'private-system(2099)'),
                     ('<value>private-system</value>', '<value>private-other</value>'),
                     ('<terminology_id>', '<terminology_id version="2099">'),
                     ('</terminology_id>', '<version>2099</version></terminology_id>')]:
            with self.subTest(edit=edit), self.assertRaises(ValueError):
                analyse(*example(alter=edit))

    def test_diagnostics_are_per_occurrence(self):
        raw, result = example()
        losses = result['report']['losses']
        for field, value in [('document', 'canonical'), ('property', 'other'), ('required', True),
                             ('pointer', losses[1]['pointer']), ('sourceId', losses[2]['sourceId'])]:
            with self.subTest(field=field), self.assertRaises(ValueError):
                changed = deepcopy(result)
                changed['report']['losses'][0][field] = value
                analyse(raw, changed)
        losses.append(losses[0])
        with self.assertRaises(ValueError):
            analyse(raw, result)

    def test_refuse_wrong_source_swapped_links_and_promoted_mappings(self):
        raw, result = example()
        with self.assertRaises(ValueError):
            analyse(raw + b' ', result)
        items = result['questionnaire']['item']
        for obj, field, new in [(items[0], 'linkId', items[1]['linkId']),
                                (items[0]['answerOption'][1]['valueCoding'], 'system', 'private-system'),
                                (result['canonical']['form']['items'][1]['options'][0], 'status', 'approved')]:
            before = obj.copy()
            obj[field] = new
            with self.assertRaises(ValueError):
                analyse(raw, result)
            obj.clear()
            obj.update(before)


if __name__ == '__main__':
    unittest.main()
