"""Synthetic ACTION controls. No CKM model or clinical dictionary is needed."""
from copy import deepcopy
import json
from pathlib import Path
import sys
import unittest
from unittest.mock import patch
from xml.etree import ElementTree as ET

sys.path.insert(0, str(Path(__file__).resolve().parent))
import context_action as probe
from review_items import NS, TYPE, local_xml, objects, refs


def example(*, same_state=False, time=False, default=False, required_step=False):
    """Fictional workflow with two alternatives and deliberately reordered description items."""
    xml = ET.Element('template', xmlns=NS)
    nodes, rows, items, losses = [], [], [], []

    def limits(owner, tag, low, high=1):
        obj = ET.SubElement(owner, tag)
        ET.SubElement(obj, 'lower').text = str(low)
        ET.SubElement(obj, 'upper' if high else 'upper_unbounded').text = '1' if high else 'true'
        return {'min': low, 'max': high}

    def attribute(owner, role, required=1):
        multiple = role in ('content', 'items')
        obj = ET.SubElement(owner, 'attributes', {TYPE: 'C_MULTIPLE_ATTRIBUTE' if multiple else 'C_SINGLE_ATTRIBUTE'})
        ET.SubElement(obj, 'rm_attribute_name').text = role
        limits(obj, 'existence', required)
        if multiple:
            card = ET.SubElement(obj, 'cardinality')
            limits(card, 'interval', required, None)
        return obj

    def add(attr, rm, count=(1, 1), projected=False, kind='C_COMPLEX_OBJECT'):
        obj = ET.SubElement(attr, 'definition' if attr is xml else 'children', {TYPE: kind})
        ET.SubElement(obj, 'rm_type_name').text = rm
        key = f'opt-{len(nodes) + 1}'
        node = {'id': key, 'rmClass': rm, 'occurrences': limits(obj, 'occurrences', *count)}
        if attr is not xml:
            node['existence'] = {'min': int(attr.findtext('existence/lower')), 'max': 1}
            if attr.get(TYPE) == 'C_MULTIPLE_ATTRIBUTE':
                node['cardinality'] = {'min': node['existence']['min'], 'max': None, 'ordered': False, 'unique': False}
        nodes.append(node)
        rows.append({'sourceId': key, 'rmClass': rm, 'disposition': 'projected' if projected else 'metadata-only'})
        return obj

    root = add(xml, 'COMPOSITION', projected=True)
    action = add(attribute(root, 'content', 0), 'ACTION', (0, 1), True)
    ET.SubElement(ET.SubElement(action, 'archetype_id'), 'value').text = 'fictional-dictionary'
    if time:
        add(attribute(action, 'time'), 'DV_DATE_TIME')
    options = attribute(action, 'ism_transition')
    for n in (1, 2):
        transition = add(options, 'ISM_TRANSITION')
        nodes[-1]['choiceGroup'] = 'opt-2-choice-ism_transition'
        step = f'private-step-{n}'
        definition = ET.SubElement(action, 'term_definitions', code=step)
        ET.SubElement(definition, 'items', id='text').text = 'private-text'
        state = 'private-state' + ('' if same_state else str(n))
        for role, code, system in [('current_state', state, 'openehr'), ('careflow_step', step, 'local')]:
            value = add(attribute(transition, role, int(system != 'local' or required_step)), 'DV_CODED_TEXT')
            leaf = add(attribute(value, 'defining_code'), 'CODE_PHRASE', kind='C_CODE_PHRASE')
            ET.SubElement(ET.SubElement(leaf, 'terminology_id'), 'value').text = system
            ET.SubElement(leaf, 'code_list').text = code
            meaning = {'code': code, 'language': 'nb', 'purpose': 'answer', 'status': 'unresolved'}
            if system == 'local':
                meaning.update(scope='local', archetypeId='fictional-dictionary', display='private-text')
            else:
                meaning.update(scope='system', system=system)
            nodes[-1]['semantics'] = {'terms': [meaning]}

    description = add(attribute(action, 'description'), 'ITEM_TREE')
    direct = attribute(description, 'items', 0)
    group = add(direct, 'CLUSTER', (0, None), True)
    nested = attribute(group, 'items')
    for i, kind in enumerate(['DV_BOOLEAN'] * 2 + ['DV_TEXT'] * 8 + ['DV_COUNT']):
        repeat = i == 9
        question = add(nested if i < 7 else direct, 'ELEMENT', (0, None if repeat else 1), True)
        value = add(attribute(question, 'value', 0), kind, projected=True)
        if default and i == 0:
            ET.SubElement(value, 'default_value').text = 'false'
        rows[-2]['linkId'] = rows[-1]['linkId'] = str(i)
        items.append({'linkId': str(i), 'type': probe.PLAIN[kind], 'required': False, 'repeats': repeat})
    losses.append({'sourceId': nodes[-1]['id'], 'document': 'canonical', 'code': 'COUNT_DOMAIN_NARROWER',
                   'pointer': f'/clinical/nodes/{len(nodes)-1}', 'required': True})
    protocol = add(attribute(action, 'protocol', 0), 'ITEM_TREE')
    fields = attribute(protocol, 'items', 0)
    identifier = add(fields, 'ELEMENT', (0, None))
    add(attribute(identifier, 'value', 0), 'DV_IDENTIFIER')
    add(fields, 'CLUSTER', (0, None), kind='ARCHETYPE_SLOT')
    raw = ET.tostring(xml)
    keys = {}
    for (obj, pointer, _, parent, _), node, row in zip(objects(local_xml(raw).find('definition')), nodes, rows,
                                                      strict=True):
        keys[obj] = node['id']
        node['sourceRefs'] = refs(pointer)
        row['pointer'] = pointer
        if parent is not None:
            node.update(parentId=keys[parent], attribute=obj.getparent().findtext('rm_attribute_name'))
    losses.append({'sourceId': rows[1]['sourceId'], 'document': 'source', 'code': 'OPT_ACTION_WORKFLOW_REQUIRED',
                   'pointer': rows[1]['pointer'], 'required': True})
    return raw, {'report': {'source': {'sha256': probe.ckm.digest(raw)}, 'losses': losses},
                 'canonical': {'clinical': {'nodes': nodes}}, 'manifest': {'nodes': rows},
                 'questionnaire': {'item': [{'type': 'group', 'item': items[:7]}, *items[7:]]}}


def analyse(raw, result):
    with patch.dict(probe.ckm.LOCK['sources']['900.opt'], sha256=probe.ckm.digest(raw)):
        return probe.analyse(raw, result)


class ActionChecks(unittest.TestCase):
    def test_private_context_is_scoped_and_inert(self):
        raw, result = example()
        before = deepcopy(result)
        public, trace = analyse(raw, result)
        self.assertEqual(result, before)
        self.assertEqual(public['questions'], 11)
        self.assertEqual(public['groupedQuestionIds'], public['questionIds'][:7])
        self.assertEqual(public['optionalBooleanIds'], public['questionIds'][:2])
        self.assertEqual(public['repeatingQuestionIds'], public['questionIds'][9:10])
        self.assertEqual(public['narrowedCountIds'], public['questionIds'][-1:])
        self.assertEqual(trace['protocol']['value']['disposition'], 'metadata-only')
        self.assertEqual(trace['time'], {'constraintRefs': [], 'inferred': False})
        self.assertEqual(trace['selectedTransitions'], [])
        self.assertEqual(trace['appliedDefaults'], [])
        first, second = trace['transitions']
        self.assertNotEqual(first['optionalStep']['dictionaryPointer'], second['optionalStep']['dictionaryPointer'])
        for option in (first, second):
            self.assertEqual(option['currentState']['existence']['min'], 1)
            self.assertEqual(option['optionalStep']['existence']['min'], 0)
            self.assertTrue(option['currentState']['codePointer'].startswith(option['pointer'] + '/'))
        self.assertNotIn('/', json.dumps(public))
        self.assertNotIn('private-', json.dumps([public, trace]))

    def test_no_assumed_workflow_or_unpinned_sources(self):
        with self.assertRaises(ValueError):
            probe.analyse(*example())
        for key in ('default', 'time', 'required_step', 'same_state'):
            with self.subTest(key=key), self.assertRaises(ValueError):
                analyse(*example(**{key: True}))

    def test_reject_crossed_references_preset_false_and_weakened_warnings(self):
        raw, result = example()
        rows = result['manifest']['nodes']
        nodes = result['canonical']['clinical']['nodes']
        boolean = result['questionnaire']['item'][0]['item'][0]
        for obj, key, value in [(rows[2], 'pointer', rows[7]['pointer']), (nodes[7], 'choiceGroup', 'other'),
                                (rows[-1], 'disposition', 'projected'), (nodes[-3]['occurrences'], 'max', 1),
                                (nodes[4]['semantics']['terms'][0], 'status', 'approved'),
                                (boolean, 'initial', [{'valueBoolean': False}]), (boolean, 'required', True),
                                (result['report']['losses'][0], 'required', False),
                                (result['report']['losses'][1], 'pointer', rows[2]['pointer'])]:
            before = obj.copy()
            obj[key] = value
            with self.subTest(key=key), self.assertRaises(ValueError):
                analyse(raw, result)
            obj.clear()
            obj.update(before)


if __name__ == '__main__':
    unittest.main()
