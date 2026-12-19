"""Literal comparison controls for the chemistry trace using invented definitions."""
from pathlib import Path
import sys
import unittest
from xml.etree import ElementTree as ET

sys.path.insert(0, str(Path(__file__).resolve().parent))
from review_items import differential_trace, TYPE


def example():
    xml = ET.fromstring("""<template>
      <definition>
        <archetype_id><value>fixture</value></archetype_id>
        <attributes><rm_attribute_name>items</rm_attribute_name></attributes>
      </definition>
      <constraints><attributes><rm_attribute_name>value</rm_attribute_name>
        <children><rm_type_name>DV_QUANTITY</rm_type_name><default_value/></children>
        <differential_path>[fixture]/items[at0001 and name/value='Group B']</differential_path>
      </attributes></constraints>
    </template>""")
    xml.find('constraints/attributes/children/default_value').set(TYPE, 'DV_QUANTITY')
    nodes, names = {}, {}
    for key in ('A', 'B'):
        owner = ET.SubElement(xml.find('definition/attributes'), 'children')
        ET.SubElement(owner, 'node_id').text = 'at0001'
        attr = ET.SubElement(owner, 'attributes')
        ET.SubElement(attr, 'rm_attribute_name').text = 'value'
        value = ET.SubElement(attr, 'children')
        names[owner] = ('Group ' + key, 'source')
        nodes[owner] = {'id': key, 'rmClass': 'ELEMENT'}
        nodes[value] = {'id': key + '-value', 'rmClass': 'DV_QUANTITY'}
    return xml, nodes, names


class DifferentialTests(unittest.TestCase):
    def test_one_candidate_without_applying_a_default(self):
        xml, nodes, names = example()
        original = ET.tostring(xml)
        self.assertEqual(differential_trace(xml, nodes, names), [
            {'attributeIndex': 1, 'unqualifiedMatches': 2, 'fixedNameTests': 1, 'candidateOwner': 'B',
             'candidateValue': 'B-value', 'rmClass': 'DV_QUANTITY', 'applied': False, 'allowedUnitCount': 0}
        ])
        self.assertEqual(ET.tostring(xml), original)

    def test_no_guess_on_missing_or_ambiguous_name_or_changed_type(self):
        xml, nodes, names = example()
        for supplied in ({}, {key: ('Group B', 'source') for key in names}):
            with self.assertRaises(ValueError):
                differential_trace(xml, nodes, supplied)
        xml.find('constraints/attributes/children/default_value').set(TYPE, 'DV_BOOLEAN')
        with self.assertRaises(ValueError):
            differential_trace(xml, nodes, names)

    def test_refuse_other_scopes_and_expression_syntax(self):
        xml, nodes, names = example()
        field = xml.find('constraints/attributes/differential_path')
        original = field.text
        for change in (original.replace('fixture', 'other'), original + '/..',
                       original.replace("'Group B'", "'Group B' or true()"),
                       original.replace(" and name/value='Group B'", ''), '[fixture]' + '/a' * 2048):
            field.text = change
            with self.assertRaises(ValueError):
                differential_trace(xml, nodes, names)


if __name__ == '__main__':
    unittest.main()
