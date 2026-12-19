"""Invented annotation and rule paths only. No private sources required."""
import json
from pathlib import Path
import sys
import unittest
from xml.etree import ElementTree as ET

sys.path.insert(0, str(Path(__file__).resolve().parent))
from chemistry_annotations import analyse


def example():
    first, second, opt = (ET.Element('template') for _ in range(3))
    root_id = ET.SubElement(ET.SubElement(opt, 'definition'), 'archetype_id')
    ET.SubElement(root_id, 'value').text = 'fixture'
    constraints = ET.SubElement(opt, 'constraints')
    prefix = '[fixture]/outer[block]/inner[part'

    def parent(name, scope=None):
        restriction = f" and name/value='{scope}'" if scope else ''
        return prefix + restriction + f"]/group[token and name/value='{name}']"

    for tree in (first, second):
        root = ET.SubElement(tree, 'definition', archetype_id='fixture')
        content = ET.SubElement(root, 'Content', path='/outer', archetype_id='block')
        names = 'ABCDEF' if tree is first else 'ABCFED'
        for name in names:
            item = ET.SubElement(content, 'Items', path='/inner[slot]', archetype_id='part')
            if name == 'D':
                item.set('name', 'before' if tree is first else 'after')
            ET.SubElement(item, 'Rule', path='/group[token]', name=name)
            path = f"/group[token and name/value='{name}']/field[key]"
            ET.SubElement(item, 'Rule', path=path, default='private')
            if tree is second:
                attr = ET.SubElement(constraints, 'attributes')
                ET.SubElement(attr, 'differential_path').text = parent(name, item.get('name')) + '/field[key]'
        for path in [parent('B' if tree is first else 'C'), parent('B', 'extra'), parent('D', 'before')]:
            annotation = ET.SubElement(tree, 'annotations', path=path)
            row = ET.SubElement(ET.SubElement(annotation, 'items'), 'item')
            ET.SubElement(row, 'key').text = 'hidden'
            ET.SubElement(row, 'value').text = 'confidential'
            if tree is second:
                copy = ET.SubElement(opt, 'annotations', path=path)
                ET.SubElement(copy, 'items', id='hidden').text = 'confidential'
    return first, second, opt


class AnnotationTests(unittest.TestCase):
    def test_missing_name_is_unresolved_and_changed_path_is_not_retained(self):
        trees = example()
        original = [ET.tostring(tree) for tree in trees]
        result = analyse(*trees)
        self.assertEqual(result['changedPathIndexes'], [1])
        self.assertEqual(result['unchangedKeyValuePairs'], 3)
        self.assertEqual(result['laterOptMatches'], 3)
        target = result['targets'][0]
        self.assertEqual(target['fullPathComparison'], 'exact')
        missing = {'annotationIndex': 2, 'higherNames': 'missing'}
        self.assertEqual(target['earlier']['sameNamedParentStep'],
                         [{'annotationIndex': 1, 'higherNames': 'exact'}, missing])
        self.assertEqual(target['later']['sameNamedParentStep'], [missing])
        self.assertEqual(target['later']['exactOwnerPaths'], 0)
        self.assertFalse(any(s in json.dumps(result) for s in
                             ('fixture', 'private', 'hidden', 'confidential', 'extra', 'before', '/group')))
        self.assertTrue(original == [ET.tostring(tree) for tree in trees])

    def test_previous_local_path_is_at_four_and_higher_name_conflicts(self):
        target = analyse(*example())['targets'][1]
        self.assertEqual((target['attributeIndex'], target['earlierLocalPathOrdinal']), (6, 4))
        self.assertEqual(target['sameOrdinalLocalPath'], 'different')
        self.assertEqual(target['fullPathComparison'], 'different')
        for asset, outcome in [('earlier', 'exact'), ('later', 'different')]:
            self.assertEqual(target[asset]['sameNamedParentStep'],
                             [{'annotationIndex': 3, 'higherNames': outcome}])

    def test_current_differential_is_located_by_path_even_after_reordering(self):
        first, second, opt = example()
        paths = opt.findall('constraints/attributes/differential_path')
        paths[1].text, paths[5].text = paths[5].text, paths[1].text
        targets = analyse(first, second, opt)['targets']
        self.assertEqual([row['earlierLocalPathOrdinal'] for row in targets], [4, 2])
        paths[1].text = paths[5].text
        with self.assertRaises(ValueError):
            analyse(first, second, opt)

    def test_reject_ambiguous_previous_rule_and_unverified_annotation(self):
        first, second, opt = example()
        items = first.findall('definition/Content/Items')
        items[5].find('Rule').set('name', 'D')
        items[5].find('Rule[@default]').set('path', items[3].find('Rule[@default]').get('path'))
        with self.assertRaises(ValueError):
            analyse(first, second, opt)
        first, second, opt = example()
        opt.find('annotations/items').text = 'different'
        with self.assertRaises(ValueError):
            analyse(first, second, opt)
        for suffix in ('/..', '/a' * 1024):
            first, second, opt = example()
            entry = first.find('annotations')
            entry.set('path', entry.get('path') + suffix)
            with self.assertRaises(ValueError):
                analyse(first, second, opt)


if __name__ == '__main__':
    unittest.main()
