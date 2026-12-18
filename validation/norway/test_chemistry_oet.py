"""Offline controls with invented XML nodes. No CKM files required."""
import json
from pathlib import Path
import sys
import unittest
from unittest.mock import patch
from xml.etree import ElementTree as ET

sys.path.insert(0, str(Path(__file__).resolve().parent))
import chemistry_oet as audit


def example():
    root = ET.Element('definition', archetype_id='fixture')
    content = ET.SubElement(root, 'Content', path='/outer', archetype_id='block')
    item = ET.SubElement(content, 'Items', path='/inner[slot]', archetype_id='part', name='synthetic')
    opt = ET.Element('template')
    constraints = ET.SubElement(opt, 'constraints')
    for i, name in enumerate(('first', 'second')):
        owner = ET.SubElement(item, 'Rule', path='/group[token]', name=name)
        if i:
            owner.set('clone', 'true')
        relative = f"/group[token and name/value='{name}']/field[key]"
        rule = ET.SubElement(item, 'Rule', path=relative, default=('413.72 fake', '413,72 fake')[i])
        ET.SubElement(ET.SubElement(rule, 'constraint'), 'includedTypes').text = 'Quantity'
        attr = ET.Element('attributes')
        ET.SubElement(attr, 'rm_attribute_name').text = 'value'
        prefix = "[fixture]/outer[block]/inner[part and name/value='synthetic']"
        ET.SubElement(attr, 'differential_path').text = prefix + relative
        child = ET.SubElement(attr, 'children')
        ET.SubElement(child, 'rm_type_name').text = 'DV_QUANTITY'
        default = ET.SubElement(child, 'default_value', {audit.TYPE: 'DV_QUANTITY'})
        ET.SubElement(default, 'magnitude').text = ('413.72', '41372')[i]
        ET.SubElement(default, 'units').text = 'fake'
        constraints.insert(0, attr)
    return root, opt


class ChemistryOetTests(unittest.TestCase):
    def test_reordered_occurrences_and_lexical_difference_without_correction(self):
        root, opt = example()
        before = [ET.tostring(e) for e in (root, opt)]
        first, second = audit._crosscheck(root, opt)
        self.assertEqual([first['attributeIndex'], second['attributeIndex']], [2, 1])
        self.assertFalse(first['clone'])
        self.assertTrue(first['lexicalMatch'])
        self.assertTrue(second['clone'] and second['matchesWithoutComma'] and second['unitLexicalMatch'])
        self.assertFalse(second['lexicalMatch'])
        self.assertFalse(second['tenfoldIfDecimalComma'])
        self.assertEqual(second['digitsAfterComma'], 2)
        self.assertEqual(second['fixedNameTests'], 2)
        self.assertTrue(second['oetPointer'].endswith('/Rule[4]/@default'))
        self.assertTrue(second['optPointer'].endswith('/attributes[1]/children[1]/default_value'))
        report = json.dumps([first, second])
        self.assertFalse(any(s in report for s in ('fake', '413', 'synthetic', 'fixture', 'first', 'second')))
        self.assertTrue(before == [ET.tostring(e) for e in (root, opt)])

    def test_conditional_tenfold_check_is_exact_and_bounded(self):
        root, opt = example()
        rule = root.findall('.//Rule[@default]')[1]
        child = opt.find('.//children')
        for token, magnitude, expected in (('413,7', '4137', True), ('413,7', '413.7', False),
                                           ('413,7', '4137.00000000000001', False), ('0,0', '0', False)):
            rule.set('default', token + ' fake')
            child.find('default_value/magnitude').text = magnitude
            facts = audit._compare(rule, child)
            self.assertIs(facts['tenfoldIfDecimalComma'], expected)
            self.assertFalse(facts['lexicalMatch'])
        rule.set('default', '4' * 25 + ',7 fake')
        with self.assertRaises(ValueError):
            audit._compare(rule, child)

    def test_scope_clone_and_expression_changes_fail_closed(self):
        for key, new in (('name', 'first'), ('clone', 'false'), ('path', '/group[other]')):
            root, opt = example()
            root.findall('Content/Items/Rule')[2].set(key, new)
            with self.assertRaises(ValueError):
                audit._crosscheck(root, opt)
        root, opt = example()
        paths = opt.findall('.//differential_path')
        for value in (paths[1].text, paths[0].text.replace('block', 'other'), paths[0].text + '/..'):
            paths[0].text = value
            with self.assertRaises(ValueError):
                audit._crosscheck(root, opt)

    def test_units_precision_and_type_hint_are_independent(self):
        root, opt = example()
        default = opt.findall('.//default_value')[1]
        default.find('units').text = 'other'
        ET.SubElement(default, 'precision').text = '2'
        first, _ = audit._crosscheck(root, opt)
        self.assertTrue(first['lexicalMatch'] and first['optPrecisionPresent'])
        self.assertFalse(first['unitLexicalMatch'])
        root.find('.//includedTypes').text = 'Other'
        with self.assertRaises(ValueError):
            audit._crosscheck(root, opt)

    def test_reject_unpinned_opt_before_opening_the_archive(self):
        with patch.object(audit.ckm, 'members') as read:
            with self.assertRaises(ValueError):
                audit.analyse(Path('unused'), b'changed')
            read.assert_not_called()


if __name__ == '__main__':
    unittest.main()
