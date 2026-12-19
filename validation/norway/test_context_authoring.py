"""Invented authoring selectors, XML occurrences, dictionary and annotation controls."""
from copy import deepcopy
import json
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

from lxml import etree as ET

sys.path.insert(0, str(Path(__file__).resolve().parent))
import context_authoring as audit
from review_items import TYPE, objects
from terms import digest


def example(nested=False, missing=True):
    sub = ET.SubElement

    def attr(parent, role, optional=False):
        a = sub(parent, 'attributes')
        sub(a, 'rm_attribute_name').text = role
        existence = sub(a, 'existence')
        sub(existence, 'lower').text = '0' if optional else '1'
        sub(existence, 'upper').text = '1'
        return a

    def obj(parent, rm, node_id='', scope=None, name=None):
        e = sub(parent, 'children', {TYPE: 'C_COMPLEX_OBJECT'})
        sub(e, 'rm_type_name').text = rm
        sub(e, 'node_id').text = node_id
        sub(sub(e, 'occurrences'), 'lower').text = '1'
        if scope:
            sub(sub(e, 'archetype_id'), 'value').text = scope
        if name:
            text(obj(attr(e, 'name'), 'DV_TEXT'), name)
        return e

    def text(parent, literal):
        primitive = obj(attr(parent, 'value'), 'STRING')
        sub(sub(primitive, 'item'), 'list').text = literal

    def name_rule(path, name):
        return sub(block, 'Rule', path=path, name=name, min='1', max='1')

    oet = ET.Element('template', nsmap={'tem': audit.ckm.NS[1:-1]})
    root = sub(oet, 'definition', archetype_id='fixture')
    block = sub(root, 'Content', path='/outer', archetype_id='part', name='private-block')
    opt = ET.Element('template')
    definition = sub(opt, 'definition')
    sub(definition, 'rm_type_name').text = 'COMPOSITION'
    scope = obj(attr(definition, 'outer'), 'OBSERVATION', scope='part', name='private-block')
    prefix = '[fixture]/outer[part]'
    if nested:
        block = sub(block, 'Items', path='/inner[slot]', archetype_id='private-inner')
        scope = obj(attr(scope, 'inner'), 'CLUSTER', scope='private-inner')
        prefix += '/inner[private-inner]'
    for code in ('private-a', 'private-b'):
        term = sub(scope, 'term_definitions', code='private-system::' + code)
        sub(term, 'items', id='text').text = 'private-' + code
    group = obj(attr(scope, 'groups'), 'CLUSTER', 'level', name='private-upper')
    name_rule('/groups[level]', 'private-upper')
    base = '/groups[level]' if missing else "/groups[level, 'private-upper']"
    children = attr(group, 'children')
    pairs = []
    for i, label in enumerate(('private/left arm', 'private/right')):
        parent = obj(children, 'CLUSTER', 'group', name=label)
        declaration = name_rule(base + '/children[group]', label)
        if i:
            declaration.set('clone', 'true')
        rule = sub(block, 'Rule', path=base + f"/children[group, '{label}']/items[sibling]")
        constraint = sub(rule, 'constraint', {TYPE: 'tem:textConstraint'})
        items = attr(parent, 'items')
        question = obj(items, 'ELEMENT', 'question')
        obj(attr(question, 'value', True), 'DV_TEXT')
        owner = obj(items, 'ELEMENT', 'sibling')
        value = obj(attr(owner, 'value', True), 'DV_CODED_TEXT' if i else 'DV_TEXT')
        pairs.append((question, owner, value))
        if not i:
            text(value, 'private-literal')
            sub(constraint, 'includedValues').text = 'private-literal'
        else:
            leaf = obj(attr(value, 'defining_code'), 'CODE_PHRASE')
            sub(sub(leaf, 'terminology_id'), 'value').text = 'private-system'
            for code in ('private-a', 'private-b'):
                sub(leaf, 'code_list').text = code
                sub(constraint, 'includedValues').text = f'private-system::{code}::private-{code}'

    path = prefix + '/groups[level]/children[group]/items[elsewhere]'
    a = sub(oet, 'annotations', path=path)
    b = sub(opt, 'annotations', path=path)
    items = sub(a, 'items')
    for key in ('private-first', 'private-second'):
        item = sub(items, 'item')
        sub(item, 'key').text = key
        sub(item, 'value').text = 'private-info'
        sub(b, 'items', id=key).text = 'private-info'
    oet.append(deepcopy(a))
    sha = digest(ET.tostring(opt))
    index = {e: (f'opt-{i}', p) for i, (e, p, *_) in enumerate(objects(definition), 1)}
    trace = []
    for i, (q, owner, value) in enumerate(pairs):
        sibling = {'ownerId': index[owner][0], 'ownerPointer': index[owner][1],
                   'valueId': index[value][0], 'valuePointer': index[value][1],
                   'kind': 'external-code' if i else 'fixed-text', 'domainSize': i + 1,
                   'optionalValue': True, 'applied': False}
        trace.append({'questionId': index[q][0], 'questionPointer': index[q][1],
                      'linkId': 'oe-' + digest(f'opt-review|{sha}|{index[q][1]}'.encode())[:32],
                      'siblings': [sibling]})
    return oet, opt, trace, sha


class ContextAuthoringTests(unittest.TestCase):
    def test_repeated_names_ordered_domains_and_redaction(self):
        oet, opt, trace, sha = example()
        before = ET.tostring(oet), ET.tostring(opt), deepcopy(trace)
        result = audit._compare(oet, opt, trace, sha)
        self.assertEqual(result, {
            'owners': 2, 'textConstraintRules': 2, 'includedTypeHints': 0,
            'matchingFixedLiterals': 1, 'matchingExternalOwners': 1, 'matchingExternalEntries': 2,
            'repeatedBareOwnerPaths': 2, 'exactNameContexts': 0, 'missingAncestorNameContexts': 2,
            'namedParentsInSelector': 2, 'clonedParents': 1, 'nestedItemsScopes': 0,
            'annotations': {'oet': 2, 'opt': 1, 'matchingDuplicatePairs': 1,
                            'affectedElementPaths': 0, 'sharedBareParentPrefixes': 1},
            'applied': False, 'equivalence': 'not-assessed'})
        self.assertTrue(all(k not in json.dumps(result) for k in ('private', 'fixture', '/groups', 'oe-')))
        self.assertEqual(before, (ET.tostring(oet), ET.tostring(opt), trace))

    def test_named_higher_ancestor_and_nested_declared_scope(self):
        oet, opt, trace, sha = example(nested=True, missing=False)
        result = audit._compare(oet, opt, trace, sha)
        self.assertEqual((result['nestedItemsScopes'], result['exactNameContexts']), (2, 2))
        oet.find('.//Items').set('archetype_id', 'slot')
        with self.assertRaises(ValueError):
            audit._compare(oet, opt, trace, sha)

    def test_missing_name_is_an_ambiguous_candidate_and_never_an_exclusion(self):
        oet, opt, trace, sha = example()
        first, second = oet.findall('.//Rule[constraint]')
        for bad in (first.get('path'), '/groups[level]/children[group]/items[sibling]',
                    second.get('path') + '/..', '/' * 2049):
            second.set('path', bad)
            with self.assertRaises(ValueError):
                audit._compare(oet, opt, trace, sha)

    def test_unnamed_competing_opt_occurrence_is_retained(self):
        oet, opt, trace, sha = example()
        groups = opt.findall(".//children[node_id='group']")
        competitor = deepcopy(groups[0])
        competitor.remove(competitor.find("attributes[rm_attribute_name='name']"))
        items = competitor.find("attributes[rm_attribute_name='items']")
        items.remove(items.find("children[node_id='question']"))
        groups[-1].getparent().append(competitor)
        with self.assertRaisesRegex(ValueError, 'Ambiguous'):
            audit._compare(oet, opt, trace, sha)

    def test_separate_parent_declaration_does_not_complete_the_selector(self):
        oet, opt, trace, sha = example()
        group = opt.findall(".//children[node_id='group']")[1]
        group.getparent().remove(group)
        block = oet.find('definition/Content')
        _, _, rule, clone, other = block.findall('Rule')
        block.remove(other)
        block.remove(clone)
        rule.set('path', '/groups[level]/children[group]/items[sibling]')
        result = audit._compare(oet, opt, trace[:1], sha)
        self.assertEqual(result['namedParentsInSelector'], 0)
        self.assertEqual(result['missingAncestorNameContexts'], 1)
        self.assertFalse(result['applied'])

    def test_changed_clone_and_higher_name_or_order(self):
        for key, value in [('name', 'private/left arm'), ('clone', 'false'), ('min', '0')]:
            oet, opt, trace, sha = example()
            oet.find('.//Rule[@clone]').set(key, value)
            with self.assertRaises(ValueError):
                audit._compare(oet, opt, trace, sha)
        oet, opt, trace, sha = example()
        upper = oet.find('.//Rule')
        upper.set('name', 'changed')
        with self.assertRaises(ValueError):
            audit._compare(oet, opt, trace, sha)
        upper.set('name', 'private-upper')
        upper.getparent().append(upper)
        with self.assertRaises(ValueError):
            audit._compare(oet, opt, trace, sha)

    def test_changed_type_literal_external_order_or_nearest_scope(self):
        for change in ('type', 'hint', 'default', 'literal', 'order', 'dictionary', 'outer-only'):
            oet, opt, trace, sha = example(nested=True)
            first, second = oet.findall('.//constraint')
            if change == 'type':
                first.set(TYPE, 'tem:other')
            elif change == 'hint':
                ET.SubElement(first, 'includedTypes').text = 'private-type'
            elif change == 'default':
                first.getparent().set('default', 'private-literal')
            elif change == 'literal':
                first[0].text += ' '
            elif change == 'order':
                second.append(second[0])
            elif change == 'dictionary':
                opt.find('.//term_definitions/items').text = 'changed'
            else:
                entry = opt.find('.//term_definitions')
                opt.find('definition').append(entry)
            with self.subTest(change=change), self.assertRaises(ValueError):
                audit._compare(oet, opt, trace, sha)

    def test_annotation_multiplicity_content_and_affected_scope(self):
        for change in ('remove', 'value', 'question', 'sibling'):
            oet, opt, trace, sha = example()
            a = oet.find('annotations')
            if change == 'remove':
                oet.remove(a)
            elif change == 'value':
                a.find('items/item/value').text = 'changed'
            else:
                for row in oet.findall('annotations') + opt.findall('annotations'):
                    row.set('path', row.get('path').replace('elsewhere', change))
            with self.subTest(change=change), self.assertRaises(ValueError):
                audit._compare(oet, opt, trace, sha)

    def test_incomplete_or_misbound_trace(self):
        oet, opt, trace, sha = example()
        for bad in ([], trace[:1], trace[::-1], trace * 2):
            with self.assertRaises(ValueError):
                audit._compare(oet, opt, bad, sha)
        for key, value in [('ownerPointer', trace[1]['siblings'][0]['ownerPointer']),
                           ('domainSize', 2), ('applied', True), ('optionalValue', False)]:
            bad = deepcopy(trace)
            bad[0]['siblings'][0][key] = value
            with self.assertRaises(ValueError):
                audit._compare(oet, opt, bad, sha)

    def test_reject_unknown_or_unpinned_pair_before_parsing(self):
        with patch.object(audit.etree, 'fromstring') as parse:
            for cid in [*audit.ASSETS, 'unknown']:
                with self.assertRaises(ValueError):
                    audit.analyse(cid, b'changed', b'changed', [])
            parse.assert_not_called()


if __name__ == '__main__':
    unittest.main()
