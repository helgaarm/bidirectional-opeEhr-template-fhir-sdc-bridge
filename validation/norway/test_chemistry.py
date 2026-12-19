"""Synthetic controls for the chemistry evidence. No CKM files required."""
from copy import deepcopy
import json
from pathlib import Path
import sys
import unittest

from lxml import etree as ET

sys.path.insert(0, str(Path(__file__).resolve().parent))
from chemistry import analyse, anchor, case, selectors
from review_items import TYPE, objects


def add(parent, role, rm, key=''):
    attr = ET.SubElement(parent, 'attributes')
    ET.SubElement(attr, 'rm_attribute_name').text = role
    obj = ET.SubElement(attr, 'children')
    ET.SubElement(obj, 'rm_type_name').text = rm
    ET.SubElement(obj, 'node_id').text = key
    return obj


def example():
    xml = ET.fromstring('<template><definition><archetype_id><value>fixture</value></archetype_id>'
                        '</definition><constraints/></template>')
    root = xml.find('definition')
    names = {}
    for branch, leaves in [('West', 'AB'), ('East', 'C'), (None, 'A')]:
        obs = add(root, 'content', 'OBSERVATION', 'at0001')
        if branch:
            names[obs] = (branch, 'synthetic')
        for key in leaves:
            owner = add(obs, 'items', 'ELEMENT', 'at0002')
            names[owner] = ('Leaf ' + key, 'synthetic')
            add(owner, 'value', 'DV_TEXT' if key == 'B' else 'DV_QUANTITY')
    nodes = {e: {'id': str(i), 'path': path, 'rmClass': e.findtext('rm_type_name')}
             for i, (e, _, path, _, _) in enumerate(objects(root))}
    expected = [('OPT_DIFFERENTIAL', '/template/constraints')]
    for index, (branch, leaf) in enumerate([('West', 'A'), ('East', 'C')], 1):
        child = add(xml.find('constraints'), 'value', 'DV_QUANTITY')
        default = ET.SubElement(child, 'default_value', {TYPE: 'DV_QUANTITY'})
        ET.SubElement(default, 'units').text = 'private-unit'
        path = ET.SubElement(child.getparent(), 'differential_path')
        path.text = (f"[fixture]/content[at0001 and name/value='{branch}']"
                     f"/items[at0002 and name/value='Leaf {leaf}']")
        base = f'/template/constraints/attributes[{index}]'
        expected.extend([('OPT_UNRESOLVED_DIFFERENTIAL_PATH', base + '/differential_path'),
                         ('OPT_DEFAULT_WITHHELD', base + '/children[1]/default_value')])
    losses = [{'code': code, 'pointer': ref, 'sourceId': '0', 'document': 'source', 'required': True}
              for code, ref in expected]
    return xml, nodes, names, losses


class SelectorTests(unittest.TestCase):
    def test_missing_name_is_unknown_and_other_types_remain_visible(self):
        xml, nodes, names, losses = example()
        before = ET.tostring(xml)
        summary, private = selectors(xml, nodes, names, losses)
        self.assertEqual([r['unqualifiedMatches'] for r in summary], [4, 4])
        self.assertEqual([r['withoutLastName'] for r in summary], [2, 1])
        self.assertEqual([r['unresolvedNames'] for r in summary], [['10'], []])
        self.assertEqual([c['owner'] for c in private[0]['candidates']], ['2', '4', '7', '10'])
        self.assertEqual(private[0]['candidates'][-1]['tests'][0], {'node': '9', 'outcome': 'missing'})
        self.assertEqual([r['candidateOwner'] for r in summary], ['2', '7'])
        self.assertTrue(all(r['applied'] is False and r['allowedUnitCount'] == 0 for r in summary))
        for literal in ('West', 'Leaf', 'private-unit'):
            self.assertNotIn(literal, json.dumps([summary, private]))
        self.assertEqual(ET.tostring(xml), before)

    def test_wrong_ancestor_with_unique_leaf_and_duplicate_target(self):
        xml, *rest = example()
        first, second = xml.findall('constraints/attributes/differential_path')
        second.text = second.text.replace('East', 'West')
        with self.assertRaises(ValueError):
            selectors(xml, *rest)
        second.text = first.text
        with self.assertRaisesRegex(ValueError, 'Duplicate'):
            selectors(xml, *rest)

    def test_multiple_children_even_if_only_one_carries_a_default(self):
        xml, *rest = example()
        child = xml.find('constraints/attributes/children')
        extra = deepcopy(child)
        extra.remove(extra.find('default_value'))
        child.getparent().append(extra)
        with self.assertRaises(ValueError):
            selectors(xml, *rest)

    def test_loss_scope_order_and_exact_path_default_pairing(self):
        xml, nodes, names, losses = example()
        for bad in [losses[:-1], losses[::-1], losses + losses[-1:],
                    [*losses[:2], losses[4], losses[3], losses[2]],
                    [*losses[:-1], dict(losses[-1], required=False)],
                    [*losses[:-1], dict(losses[-1], sourceId='7')]]:
            with self.assertRaises(ValueError):
                selectors(xml, nodes, names, bad)


def candidate(rm):
    root = ET.fromstring('<definition><rm_type_name>COMPOSITION</rm_type_name></definition>')
    parent = root
    for role, kind in [('content', 'OBSERVATION'), ('data', 'HISTORY'), ('events', 'EVENT'),
                       ('data', 'ITEM_TREE'), ('items', 'CLUSTER')]:
        parent = add(parent, role, kind)
    parent.append(ET.fromstring('<occurrences><lower>0</lower><upper_unbounded>true</upper_unbounded></occurrences>'))
    if rm != 'DV_DATE_TIME':
        parent = add(parent, 'items', 'CLUSTER')
    owner = add(parent, 'items', 'ELEMENT')
    owner.append(ET.fromstring('<occurrences><lower>0</lower><upper>1</upper></occurrences>'))
    value = add(owner, 'value', rm)
    value.set(TYPE, 'C_DV_QUANTITY' if rm == 'DV_QUANTITY' else 'C_COMPLEX_OBJECT')
    value.getparent().append(ET.fromstring('<existence><lower>0</lower><upper>1</upper></existence>'))
    value.insert(1, ET.fromstring('<occurrences><lower>1</lower><upper>1</upper></occurrences>'))
    nodes = {e: {'id': str(i), 'rmClass': e.findtext('rm_type_name'), 'sourceRefs': [{'pointer': pointer}]}
             for i, (e, pointer, *_) in enumerate(objects(root))}
    return owner, value, nodes


class CaseTests(unittest.TestCase):
    def test_reassess_new_domain_or_prefilled_value(self):
        for rm in ['DV_QUANTITY', 'DV_PROPORTION']:
            owner, value, nodes = candidate(rm)
            self.assertFalse(case(owner, nodes, {})['applied'])
            nodes[value]['values'] = [{'purpose': 'default'}]
            with self.assertRaises(ValueError):
                case(owner, nodes, {})
            del nodes[value]['values']
            ET.SubElement(value, 'list' if rm == 'DV_QUANTITY' else 'attributes')
            with self.assertRaises(ValueError):
                case(owner, nodes, {})

    def test_date_requires_repeating_cluster_under_event_data(self):
        owner, value, nodes = candidate('DV_DATE_TIME')
        self.assertIsNone(case(owner, nodes, {})['attributeIndex'])
        cluster = owner.getparent().getparent()
        cluster.find('occurrences/lower').text = '1'
        with self.assertRaises(ValueError):
            case(owner, nodes, {})
        cluster.find('occurrences/lower').text = '0'
        nodes[cluster]['rmClass'] = 'EVENT'
        with self.assertRaises(ValueError):
            case(owner, nodes, {})

    def test_value_occurrences_are_separate_from_existence(self):
        _, value, nodes = candidate('DV_PROPORTION')
        node = dict(nodes[value], occurrences={'min': 1, 'max': 1}, existence={'min': 0, 'max': 1})
        self.assertEqual(anchor(value, node, {})['existence'], '0..1')
        node['existence']['min'] = 1
        with self.assertRaises(ValueError):
            anchor(value, node, {})

    def test_unpinned_source_refused_before_parsing(self):
        with self.assertRaisesRegex(ValueError, 'pinned'):
            analyse(b'<template/>', {})


if __name__ == '__main__':
    unittest.main()
