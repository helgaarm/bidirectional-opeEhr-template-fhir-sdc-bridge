"""Synthetic language, notice, dictionary and source-identity controls."""
from copy import deepcopy
import json
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

from lxml import etree

sys.path.insert(0, str(Path(__file__).resolve().parent))
import ckm
import context_rights as audit
from review_items import NS
from terms import digest


def example():
    auth = etree.fromstring('''<template><id>fixture</id><description>
      <details/><other_details>
        <item><key>licence</key><value>Attribution-ShareAlike 4.0
          https://creativecommons.org/licenses/by-sa/4.0/</value></item>
      </other_details></description><definition archetype_id="private"/></template>''')
    language = '''<language><terminology_id><value>ISO_639-1</value></terminology_id>
      <code_string>nb</code_string></language>'''
    opt = etree.fromstring(f'''<template>{language}<uid><value>fixture</value></uid>
      <description><details>{language}<copyright>hidden</copyright></details>
        <other_details id="original_language">ISO_639-1::nb</other_details>
        <other_details id="terminology_licence">withheld</other_details>
      </description>
      <definition><archetype_id><value>private</value></archetype_id>
        <term_definitions code="at8123"><items id="text">*secret (en)</items>
          <items id="description"> </items></term_definitions>
        <attributes><rm_attribute_name>fixture</rm_attribute_name>
        <children><archetype_id><value>nested</value></archetype_id>
          <term_definitions code="at8123"><items id="text">sensitive</items>
            <items id="description">*confidential (en)</items></term_definitions>
          <term_definitions code="dummy::alpha"><items id="text"> </items>
            <items id="license">restricted</items></term_definitions>
        </children></attributes>
      </definition></template>''')
    return auth, opt


def check(auth, opt, **changes):
    def raw(tree, namespace):
        tree.set('xmlns', namespace)
        return etree.tostring(tree)
    oet_bytes, opt_bytes = raw(auth, ckm.NS[1:-1]), raw(opt, NS)
    cid = '1078.60.859'
    row = {'cid': cid, 'asset': '4', 'scope': 'national', 'original': '-',
           'ckmExport': '/oet?fixture', 'id': 'fixture', 'root': 'private',
           'sha256': digest(oet_bytes), **changes}
    pin = {'url': '/opt?fixture', 'sha256': digest(opt_bytes)}
    with patch.object(ckm, 'index', return_value={'templates': [row]}), \
            patch.dict(ckm.LOCK['sources'], {'859.opt': pin}):
        return audit.analyse(cid, oet_bytes, opt_bytes)


class ContextRightsTests(unittest.TestCase):
    def test_notices_and_language_declarations_stay_at_source(self):
        report = check(*example())
        auth, opt = report['oet'], report['opt']
        self.assertIsNone(auth['originalLanguage'])
        self.assertEqual([opt[k] for k in ('language', 'detailsLanguage', 'originalLanguage')], ['nb'] * 3)
        self.assertTrue(auth['templateLicencePresent'] and auth['templateBySa40Hint'])
        self.assertFalse(opt['templateLicencePresent'] or opt['templateBySa40Hint'])
        self.assertEqual((auth['terminologyLicenceFields'], opt['terminologyLicenceFields']), (0, 1))
        self.assertTrue(opt['detailsCopyrightPresent'])
        output = json.dumps(report)
        for token in ('fixture', 'private', 'hidden', 'secret', 'at8123', 'nested', 'dummy', 'alpha',
                      'withheld', 'restricted', 'creativecommons', 'confidential', 'sensitive'):
            self.assertNotIn(token, output)

    def test_same_key_in_distinct_scopes_and_missing_versus_blank_text(self):
        data = check(*example())['optDictionaries']
        self.assertEqual(data['scopes'], 2)
        self.assertEqual(data['local'], {'entries': 2, 'markedLabels': 1, 'blankLabels': 0,
                         'missingDescriptions': 0, 'blankDescriptions': 1,
                         'markedDescriptions': 1, 'licenceFields': 0})
        external = data['externalPairs']
        self.assertEqual([external[k] for k in ('entries', 'blankLabels', 'missingDescriptions',
                                               'blankDescriptions', 'licenceFields')], [1, 1, 1, 0, 1])

    def test_no_fallback_or_ambiguous_language(self):
        for path, value in [('description/details/language/code_string', 'nn'),
                            ('language/terminology_id/value', 'unknown'),
                            ('description/other_details', 'ISO_639-1::no')]:
            auth, opt = example()
            opt.find(path).text = value
            with self.assertRaises(ValueError):
                check(auth, opt)
        auth, opt = example()
        opt.find('description').append(deepcopy(opt.find('description/other_details')))
        with self.assertRaises(ValueError):
            check(auth, opt)

    def test_duplicate_key_and_unscoped_dictionary_are_rejected(self):
        for path in ('definition', 'description'):
            auth, opt = example()
            opt.find(path).append(deepcopy(opt.find('definition/term_definitions')))
            with self.assertRaises(ValueError):
                check(auth, opt)

    def test_reject_wrong_pin_or_identity(self):
        for changes in ({'scope': 'remote'}, {'asset': '3'}, {'sha256': 'wrong'},
                        {'id': 'other'}, {'root': 'other'}, {'original': 'nb'}):
            with self.assertRaises(ValueError):
                check(*example(), **changes)
        with patch.object(etree, 'fromstring') as parse:
            with self.assertRaises(ValueError):
                audit.analyse('1078.60.900', b'unknown', b'unknown')
            parse.assert_not_called()


if __name__ == '__main__':
    unittest.main()
