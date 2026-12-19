"""Synthetic occurrence and refusal controls for the withheld sibling trace."""
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
from owner_context import analyse
from review_items import NS, local_xml, objects, refs


def example(text=False, optional=False, extra='', entries=1):
    """Two questions with the same RM path in distinct collection occurrences."""
    one = '<lower>1</lower><upper>1</upper>'
    zero = '<lower>0</lower><upper>1</upper>'

    def obj(rm, content='', kind='C_COMPLEX_OBJECT'):
        return (f'<children xsi:type="{kind}"><rm_type_name>{rm}</rm_type_name>'
                f'<occurrences>{one}</occurrences>{content}</children>')

    def attribute(role, content, presence=one):
        kind = 'C_MULTIPLE_ATTRIBUTE' if role == 'items' else 'C_SINGLE_ATTRIBUTE'
        return (f'<attributes xsi:type="{kind}"><rm_attribute_name>{role}</rm_attribute_name>'
                f'<existence>{presence}</existence>{content}</attributes>')

    if text:
        constraint = '<item xsi:type="C_STRING"><list>private-literal</list>' + extra + '</item>'
        value = obj('DV_TEXT', attribute('value', obj('STRING', constraint, 'C_PRIMITIVE_OBJECT')))
    else:
        constraint = ('<terminology_id><value>private-system</value></terminology_id>'
                      '<code_list>private-code</code_list>' + extra)
        value = obj('DV_CODED_TEXT', attribute('defining_code', obj('CODE_PHRASE', constraint, 'C_CODE_PHRASE')))
    sibling = obj('ELEMENT', attribute('value', value, zero))
    question = obj('ELEMENT')
    identity = '<archetype_id><value>fixture</value></archetype_id>'
    entry = ('<term_definitions code="private-system::private-code">'
             '<items id="text">private-name</items></term_definitions>')
    clusters = obj('CLUSTER', identity + attribute('items', question + sibling, zero if optional else one)
                   + entry * entries)
    clusters += obj('CLUSTER', identity + attribute('items', question) + entry)
    raw = (f'<template xmlns="{NS}" xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance">'
           '<definition><rm_type_name>ITEM_TREE</rm_type_name>' + identity + attribute('items', clusters) + entry
           + '</definition></template>').encode()
    digest = sha256(raw).hexdigest()
    nodes, rows, losses = {}, [], []
    for i, (e, pointer, path, parent, _) in enumerate(objects(local_xml(raw).find('definition')), 1):
        key = f'opt-{i}'
        rm = e.findtext('rm_type_name')
        node = {'id': key, 'rmClass': rm, 'sourceRefs': refs(pointer), 'occurrences': {'min': 1, 'max': 1},
                'existence': {'min': 0 if i == 5 else 1, 'max': 1}}
        if parent is not None:
            node['parentId'] = nodes[parent]['id']
        nodes[e] = node
        row = {'sourceId': key, 'pointer': pointer, 'path': path, 'rmClass': rm, 'disposition': 'metadata-only'}
        if i in (3, 8):
            row.update(disposition='projected', linkId='oe-' + sha256(
                f'opt-review|{digest}|{pointer}'.encode()).hexdigest()[:32])
        rows.append(row)
        if rm == 'CODE_PHRASE':
            node['semantics'] = {'terms': [{'code': 'private-code', 'scope': 'system', 'system': 'private-system',
                                            'purpose': 'answer', 'language': 'nb', 'status': 'unresolved'}]}
    if not optional:
        for index, warning in [(2, 'OPT_OMITTED_SIBLING_OWNER'), (3, 'OPT_UNPROJECTED_ELEMENT_OWNER')]:
            losses.append({'sourceId': rows[index]['sourceId'], 'code': warning, 'document': 'canonical',
                           'pointer': f'/clinical/nodes/{index}', 'required': True})
        row = rows[4 if text else 5]
        losses.append({'sourceId': row['sourceId'], 'code': 'OPT_VALUE_CONSTRAINT' if text else 'OPT_EXTERNAL_CODES',
                       'document': 'source', 'pointer': row['pointer'] + ('' if text else '/code_list[1]'),
                       'required': True})
    return raw, {'report': {'source': {'sha256': digest}, 'losses': losses}, 'manifest': {'nodes': rows},
                 'canonical': {'clinical': {'nodes': list(nodes.values())}}, 'questionnaire': {}}


class OwnerContextTests(unittest.TestCase):
    def test_identical_paths_do_not_share_context_or_fill_answers(self):
        for text, kind in [(True, 'fixed-text'), (False, 'external-code')]:
            raw, result = example(text)
            before = deepcopy(result)
            public, private = analyse(raw, result)
            rows = result['manifest']['nodes']
            self.assertEqual(rows[2]['path'], rows[7]['path'])
            self.assertEqual(public, {'questions': 2, 'affectedQuestions': 1, 'omittedOwners': 1,
                                      'optionalValues': 1, 'ownerKinds': {kind: 1}, 'affectedSourceIds': ['opt-3']})
            self.assertEqual(private[0]['linkId'], rows[2]['linkId'])
            owner, = private[0]['siblings']
            self.assertFalse(owner['applied'])
            self.assertEqual(owner['ownerPointer'], rows[3]['pointer'])
            pointer = rows[5]['pointer'] + ('/item/list[1]' if text else '/code_list[1]')
            self.assertEqual(owner['sourceRefs'][-1], refs(pointer)[0])
            nearest = rows[1]['pointer'] + '/term_definitions[1]/items[1]'
            self.assertEqual(owner['dictionaryRefs'], [] if text else refs(nearest))
            self.assertNotIn('private-', json.dumps([public, private]))
            self.assertEqual(result, before)

    def test_optional_collection_does_not_require_context(self):
        public, private = analyse(*example(optional=True))
        self.assertEqual((public['omittedOwners'], private), (0, []))

    def test_no_outer_dictionary_fallback_or_duplicate_terms(self):
        for count in (0, 2):
            with self.assertRaises(ValueError):
                analyse(*example(entries=count))

    def test_refuse_changed_domains_or_defaults(self):
        for text, extra in [(True, '<list>second</list>'), (False, '<code_list>extra</code_list>'),
                            (True, '<assumed_value/>'), (False, '<default_value/>')]:
            with self.assertRaises(ValueError):
                analyse(*example(text, extra=extra))

    def test_refuse_swapped_pointers_changed_presence_or_fabricated_answers(self):
        raw, result = example()
        rows = result['manifest']['nodes']
        nodes = result['canonical']['clinical']['nodes']
        for obj, key, value in [(rows[2], 'linkId', rows[7]['linkId']), (rows[3], 'pointer', rows[2]['pointer']),
                                (nodes[4], 'values', [{}]), (nodes[4]['existence'], 'min', 1),
                                (nodes[5]['semantics']['terms'][0], 'status', 'approved'),
                                (result['report']['losses'][0], 'pointer', '/clinical/nodes/7')]:
            before = obj.copy()
            obj[key] = value
            with self.assertRaises(ValueError):
                analyse(raw, result)
            obj.clear()
            obj.update(before)


if __name__ == '__main__':
    unittest.main()
