"""Offline regression checks with synthetic tokens and public metadata only."""
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
import acquire
import ckm
import terms


class NorwegianCkm(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = ckm.index()
        cls.rows = {r['cid']: r for r in cls.data['archetypes']}

    def test_geography_is_explicit_and_separate_from_language(self):
        totals = ckm.summary(self.data)
        self.assertEqual((totals['national'], totals['remote']), (349, 93))
        self.assertEqual(totals['nationalTermTables'], {'nb': 317, 'nn': 1, 'no': 1})
        self.assertEqual(len(self.rows), 442)
        remote = [r for r in self.rows.values() if r['scope'] == 'remote']
        self.assertEqual(sum(int(r['nb']) > 0 for r in remote), 35)
        self.assertEqual(sum(r['status'] == 'PUBLISHED' for r in remote), 1)
        self.assertFalse(totals['clinicalApproval'] or totals['distributionApproved'])

    def test_published_does_not_imply_complete_translation(self):
        national = [r for r in self.rows.values() if r['scope'] == 'national' and r['status'] == 'PUBLISHED']
        self.assertEqual(len(national), 250)
        self.assertTrue(all(int(r['nb']) > 0 for r in national))
        self.assertEqual(sum(r['original'] == 'nb' for r in national), 15)
        self.assertEqual(sum(int(r['nbPlaceholders']) for r in national), 173)
        self.assertEqual(sum(int(r['nbPlaceholders']) > 0 for r in national), 32)
        self.assertEqual(sum(r['nbSameKeys'] == 'yes' for r in national), 249)
        incomplete = self.rows['1078.36.2798']
        self.assertEqual([incomplete[k] for k in ('originalTerms', 'nb', 'nn', 'nnPlaceholders')],
                         ['7', '5', '7', '6'])

    def test_archie_results_are_separate_from_reader_acceptance(self):
        report = json.loads((ckm.HERE / 'archie.json').read_bytes())
        self.assertEqual(report['national']['nationalRowsCompared'], 349)
        self.assertEqual(report['national']['withWarnings'], 55)
        for scope, counts in report.items():
            self.assertEqual(counts['files'], sum(r['scope'] == scope for r in self.rows.values()))
            self.assertEqual(counts['rawReaderRefused'], counts['files'])
            self.assertEqual(counts['withoutBomReaderRefused'], counts['files'])

    def test_export_links_are_bound_to_the_exact_ckm_asset(self):
        for key, suffix in (('archetypes', 'adl'), ('templates', 'oet')):
            for row in self.data[key]:
                expected = f"{acquire.BASE}{key}/{row['cid']}/{suffix}?asset-version={row['asset']}"
                self.assertEqual(row['ckmExport'], expected)
                self.assertRegex(row['sha256'], r'^[a-f0-9]{64}$')

    def test_no_inferred_parent_or_term_language(self):
        ids = {r['id'] for r in self.rows.values()}
        unresolved = [r for r in self.rows.values() if r['scope'] == 'national'
                      and r['parent'] != '-' and r['parent'] not in ids]
        self.assertEqual(len(unresolved), 1)
        self.assertEqual(self.rows['1078.36.1142']['no'], '5')
        self.assertEqual(self.rows['1078.36.2165']['nn'], '0')

    def test_quoted_text_and_untranslated_markers(self):
        ontology = '''
term_definitions = <
  ["nb"] = <items = <
    ["at0000"] = <text = <"A > B -- still text">>
    ["at0001"] = <text = <"*Example (en)">> -- omitted description
  >>
>'''
        data = terms.tables(ontology, 'nb')
        self.assertEqual(data['nb']['at0000']['text'], 'A > B -- still text')
        self.assertEqual(terms.markers(data['nb']), ['at0001'])
        with self.assertRaises(ValueError):
            terms.tables(ontology.replace('at0001', 'at0000'), 'nb')
        with self.assertRaises(ValueError):
            terms.tables(ontology, 'nn')

    def test_variant_never_falls_back_or_changes_the_input(self):
        raw = b'example'
        facts = {'id': 'synthetic', 'original': 'nb', 'sha256': terms.digest(raw), 'nb': 1}
        row = {**{k: str(v) for k, v in facts.items()}, 'scope': 'national', 'cid': '1078.36.1'}
        available = {'nb': {'at0000': {'text': 'A', 'description': ''}}}
        with patch.object(terms, 'inspect', return_value=(facts, available)):
            for tag in ('nn', 'no', 'nb-NO', None):
                with self.assertRaises(ValueError):
                    ckm.variant(row, raw, tag)
            for bad in ({**row, 'scope': 'remote'}, {**row, 'nb': '2'}, {**row, 'sha256': 'x'}):
                with self.assertRaises(ValueError):
                    ckm.variant(bad, raw, 'nb')
            _, report = ckm.variant(row, raw, 'nb')
            self.assertEqual(report['blankDescriptions'], ['at0000'])
            self.assertFalse(report['clinicalApproval'])

    def test_templates_and_history(self):
        totals = ckm.summary(self.data)
        self.assertEqual(totals['templates'], {'DRAFT': 69, 'TEAMREVIEW': 6})
        self.assertEqual(totals['templateChecks'], {'equal': 156, 'different': 71, 'absent': 83})
        self.assertEqual(sum(r['original'] == 'nb' for r in self.data['templates']), 39)
        self.assertEqual(len(self.data['history']), 8)
        matches = [r for r in self.data['history'] if r['sameDeclaredCam'] == 'yes']
        temps = [r for r in matches if r['template'] == '1078.60.824']
        self.assertEqual({r['revision'] for r in temps}, {'2.0.0', '2.0.1'})
        self.assertEqual(len({r['cam'] for r in temps}), 1)
        self.assertEqual(len({r['sha256'] for r in temps}), 2)
        self.assertEqual(len(matches), 5)

    def test_default_policy_has_one_lossy_draft(self):
        report = json.loads((ckm.HERE / 'validation.json').read_bytes())
        self.assertEqual(report['oet'], {'OET_XSD': 75})
        self.assertEqual(len(report['opt']), 7)
        for cid, case in report['opt'].items():
            pin = ckm.LOCK['sources'][cid.rsplit('.', 1)[1] + '.opt']
            self.assertEqual(case['sha256'], pin['sha256'])
            self.assertEqual(case['status'], 'review' if cid == '1078.60.859' else 'blocked')
            self.assertEqual(case['coverage']['semantic']['status'], 'not-assessed')
            self.assertEqual(case['language'], 'nb')
        self.assertEqual(report['opt']['1078.60.859']['coverage']['structural'],
                         {'total': 291, 'projected': 13, 'metadataOnly': 278, 'formItems': 9})
        self.assertEqual(report['draftItemTypes'], {'group': 7, 'choice': 2})
        cases = report['fhirR4']['cases']
        self.assertTrue(all(c['matchedExpectation'] for c in cases))
        self.assertEqual({c.get('expectedError') for c in cases}, {None, 'que-1', 'que-2'})
        self.assertEqual(sum(m['count'] for m in cases[0]['messages'] if m['severity'] == 'warning'), 5)

    def test_review_uses_the_same_pins_and_keeps_strict_blocked(self):
        report = json.loads((ckm.HERE / 'review.json').read_bytes())
        original = (ckm.HERE / 'validation.json').read_bytes()
        policy = ckm.HERE.parents[1] / 'mappings/openehr/opt-review.json'
        self.assertEqual(report['baselineSha256'], terms.digest(original))
        self.assertEqual(report['mappingPolicySha256'], terms.digest(policy.read_bytes()))
        baseline = json.loads(original)['opt']
        self.assertEqual(set(report['opt']), set(baseline))
        for cid, case in report['opt'].items():
            old = baseline[cid]
            for field in ('sha256', 'root', 'language', 'asset', 'xsd', 'sdkWebTemplate'):
                self.assertEqual(case[field], old[field])
            self.assertEqual(case['baselineId'], old['id'])
            self.assertNotEqual(case['id'], old['id'])
            self.assertEqual(case['retainedSourceNodes'], old['coverage']['structural']['projected'])
            self.assertEqual(case['strictStatus'], 'blocked')
            self.assertEqual(case['coverage']['semantic'], {'status': 'not-assessed'})
            self.assertEqual(case['status'], 'blocked' if cid.endswith('.678') else 'review')
            self.assertEqual(case['losses']['OPT_REVIEW_LINKS_UNSUITABLE_FOR_DATA'], 1)
            counts = case['coverage']['structural']
            self.assertEqual(counts['total'], counts['projected'] + counts['metadataOnly'])
            self.assertEqual(counts['metadataOnly'], case['losses']['NO_DIRECT_FORM_ITEM'])

    def test_review_question_domains_and_omissions(self):
        records = json.loads((ckm.HERE / 'review.json').read_bytes())['opt']
        for key, quantity, units in (('848', 2, 2), ('824', 1, 1), ('865', 1, 2), ('868', 1, 1)):
            row = records['1078.60.' + key]
            self.assertEqual(row['items']['itemTypes'], {'group': 2, 'quantity': quantity})
            self.assertEqual(row['items']['quantityUnits'], units)
            self.assertEqual(row['losses']['OPT_STANDALONE_OBSERVATION'], 1)
            self.assertEqual(row['losses']['UNITS_RANGE_AND_PRECISION_NOT_ENFORCED'], quantity)
        self.assertEqual(records['1078.60.848']['losses']['OPT_BINDING_VERSION_UNVERIFIED'], 4)
        action = records['1078.60.900']
        self.assertEqual(action['items']['itemTypes'], {'group': 5, 'boolean': 2, 'text': 8, 'integer': 1})
        self.assertEqual(action['losses']['OPT_ACTION_WORKFLOW_REQUIRED'], 1)
        self.assertEqual(action['losses']['OPT_OMITTED_SIBLING_OWNER'], 1)
        partial = records['1078.60.859']
        self.assertEqual(partial['items']['itemTypes'], {'group': 25, 'choice': 18})
        self.assertEqual(len(partial['newQuestionOwners']), 16)
        self.assertEqual(partial['coverage']['structural'],
                         {'total': 291, 'formItems': 43, 'projected': 79, 'metadataOnly': 212})
        self.assertEqual(partial['losses']['OPT_AMBIGUOUS_PATH_REVIEW_ONLY'], 15)
        self.assertEqual(partial['losses']['OPT_OMITTED_SIBLING_OWNER'], 17)
        self.assertEqual(partial['items']['localOptions'], 36)

    def test_chemistry_is_traceable_and_withheld(self):
        case = json.loads((ckm.HERE / 'review.json').read_bytes())['opt']['1078.60.678']
        self.assertNotIn('targetSha256', case)
        self.assertEqual(case['coverage']['structural']['metadataOnly'], 407)
        self.assertEqual(case['defaultsWithheld'], {'DV_DATE_TIME': 1, 'DV_PROPORTION': 2, 'DV_QUANTITY': 5})
        for code in ('OPT_ARCHETYPE_ID', 'OPT_DIFFERENTIAL', 'OPT_AMBIGUOUS_PATH'):
            self.assertGreater(case['losses'][code], 0)
        for code in ('OPT_UNRESOLVED_DIFFERENTIAL_PATH', 'OPT_DEFAULT_WITHHELD'):
            self.assertEqual(case['losses'][code], 8)
        trace = case['items']['differentialTrace']
        self.assertEqual([r['unqualifiedMatches'] for r in trace], [9, 9, 9, 9, 9, 9, 2, 9])
        self.assertEqual(sum(r['fixedNameTests'] for r in trace), 13)
        self.assertEqual(len({r['candidateValue'] for r in trace}), 8)
        self.assertTrue(all(r['applied'] is False for r in trace))
        self.assertEqual([r['allowedUnitCount'] for r in trace if r['rmClass'] == 'DV_QUANTITY'], [0] * 5)

    def test_review_targets_match_the_independent_r4_checks(self):
        report = json.loads((ckm.HERE / 'review.json').read_bytes())
        validation = report['fhirR4']
        self.assertEqual(validation['fhir'], '4.0.1')
        self.assertIs(validation['http'], False)
        self.assertIs(validation['terminologyServer'], False)
        cases = validation['cases']
        self.assertTrue(all(c['matchedExpectation'] for c in cases))
        self.assertEqual([c['expectedError'] for c in cases[-2:]], ['que-2', 'que-1'])
        drafts = cases[:-2]
        self.assertEqual(len(drafts), 6)
        self.assertEqual({c['ckmId']: c['validatedBytesSha256'] for c in drafts},
                         {k: v['targetSha256'] for k, v in report['opt'].items() if v['status'] == 'review'})
        self.assertEqual(sum(c['answerOptionSystemWarnings'] for c in drafts), 36)
        self.assertEqual(sum(m['count'] for c in drafts for m in c['messages'] if m['severity'] == 'warning'), 42)
        self.assertFalse(any(m['severity'] in ('error', 'fatal') for c in drafts for m in c['messages']))

    def test_reject_changed_archive_before_parsing(self):
        with TemporaryDirectory() as folder, patch.object(ckm.tarfile, 'open') as opened:
            path = Path(folder) / ckm.ARCHIVE
            path.write_bytes(b'wrong')
            with self.assertRaises(ValueError):
                list(ckm.members(path))
            opened.assert_not_called()
            link = Path(folder) / 'link'
            link.symlink_to(path)
            with self.assertRaises(OSError):
                ckm.pinned(link, ckm.ARCHIVE)

    def test_no_discovery_or_arbitrary_network_targets(self):
        with patch.object(acquire.subprocess, 'run') as launched:
            for filename, url in (('a-list', 'https://example.invalid/ckm/rest/v1/archetypes'),
                                  ('a-list', acquire.BASE + 'archetypes?redirect=example.invalid'),
                                  ('../a-list', acquire.BASE + 'openapi.json'),
                                  ('a-list', acquire.BASE + '../openapi.json')):
                with self.assertRaises(ValueError):
                    acquire.obtain(Path('.'), filename, url)
            launched.assert_not_called()

    def test_partial_or_misclassified_catalogues(self):
        row = {'resourceMainId': 'synthetic', 'resourceType': 'ARCHETYPE', 'status': 'DRAFT',
               'cid': '1', 'cidSubdomain': ckm.NATIONAL, 'isRemote': True}
        with self.assertRaises(ValueError):
            ckm.catalogue([row], 2, 'ARCHETYPE')
        with self.assertRaises(ValueError):
            ckm.link(row, Path('root/local/archetypes/item.adl'))
        with self.assertRaises(ValueError):
            ckm.catalogue([row, {**row, 'cid': '2'}], 2, 'ARCHETYPE')

    def test_xml_guards(self):
        for unsafe in (b'<!DOCTYPE template><template/>', b'<template/>'):
            with self.assertRaises(ValueError):
                ckm.operational(unsafe)
            with self.assertRaises(ValueError):
                ckm.template(unsafe, {}, {}, None)


if __name__ == '__main__':
    unittest.main()
