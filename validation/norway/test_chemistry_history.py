"""Redaction, numeric and provenance controls. All examples are invented."""
from copy import deepcopy
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from xml.etree import ElementTree as ET

sys.path.insert(0, str(Path(__file__).resolve().parent))
import acquire
import chemistry_history as audit
import chemistry_sources as sources
import ckm


def hint(token):
    rule = ET.Element('Rule', default=token)
    constraint = ET.SubElement(rule, 'constraint', {audit.chemistry_oet.TYPE: 'multipleConstraint'})
    ET.SubElement(constraint, 'includedTypes').text = 'Quantity'
    return rule


def constrained():
    rule = ET.Element('Rule', default='16,7')
    node = ET.SubElement(rule, 'constraint', {audit.chemistry_oet.TYPE: 'quantityConstraint'})
    ET.SubElement(node, 'includedUnits').text = 'demo'
    unit = ET.SubElement(node, 'unitMagnitude')
    ET.SubElement(unit, 'unit').text = 'demo'
    ET.SubElement(unit, 'precision').text = '1'
    return rule


class Discrepancies(unittest.TestCase):
    def test_redacted_record_matches_request_and_package_pins(self):
        report = json.loads(audit.EVIDENCE.read_bytes())
        baseline = (audit.HERE / 'package-evidence.json').read_bytes()
        self.assertEqual(report['requestsSha256'], ckm.digest(sources.LOCK.read_bytes()))
        self.assertEqual(report['baselineSha256'], ckm.digest(baseline))
        original = json.loads(baseline)['chemistry']['authoring']
        lock = sources.requests()
        for kind in ('oet', 'opt'):
            expected = original[kind + 'Sha256']
            for suffix in ('', '-en-US', '-nb-NO'):
                self.assertEqual(lock[f'v2{suffix}.{kind}']['sha256'], expected)
        self.assertEqual([q['attributeIndex'] for q in report['quantities']], original['blockingDifferences'])
        self.assertEqual((report['status'], report['defaultsApplied'], report['questions']), ('blocked', 0, 0))
        self.assertEqual(report['clinicalIntent'], 'unresolved')
        for row in report['quantities']:
            self.assertEqual(row['disposition'], 'withheld')
            self.assertFalse(row['inheritPriorConstraint'])

    def test_archie_dependency_checks_fields_without_claiming_national_scope(self):
        reader = audit.verify_archie
        row = {key: '0' for key in reader.FIELDS}
        row.update(id='fixture', scope='dependency', sha256=ckm.digest(b'source'))
        parsed = dict(row, raw='ADLParseException', rawRefused=True, withoutBomRefused=True,
                      withoutBom='parsed', idHash=ckm.digest(b'fixture'), withoutBomWarnings=0)
        counts = reader.compare([(row, b'source')], [parsed])
        self.assertEqual(counts['dependency']['dependencyRowsCompared'], 1)
        self.assertFalse(counts['national'] or counts['remote'])
        with self.assertRaises(SystemExit):
            reader.compare([(row, b'source')], [dict(parsed, nb='1')])

    def test_earlier_evidence_never_licenses_inheritance_or_a_correction(self):
        for old, supplied in ((hint('11'), False), (constrained(), True)):
            current = hint('7,3 demo')
            before = ET.tostring(current)
            row = audit.quantity_history(old, current, '73')
            self.assertEqual(row['disposition'], 'withheld')
            self.assertFalse(row['inheritPriorConstraint'] or row['explicitUnitListNow'])
            self.assertEqual(row['earlier']['unitSupplied'], supplied)
            self.assertEqual(before, ET.tostring(current))
            self.assertFalse(any(s in json.dumps(row) for s in ('7,3', '16,7', 'demo', '73')))

    def test_new_decimal_or_earlier_agreement_requires_reassessment(self):
        for old, new, magnitude in ((hint('14'), '7.3 demo', '73'), (hint('14'), '7,3 demo', '7.3'),
                                    (hint('14'), '7,35 demo', '735'), (hint('73'), '7,3 demo', '73'),
                                    (hint('7'), '7,0 demo', '70'), (hint('11,1'), '7,3 demo', '73'),
                                    (constrained(), '16,7 demo', '167'), (constrained(), '7,3 other', '73')):
            with self.assertRaises(ValueError):
                audit.quantity_history(old, hint(new), magnitude)

    def test_changed_precision_or_units_require_reassessment(self):
        for path, replacement in (('precision', '2'), ('unit', 'other')):
            old = constrained()
            old.find('.//' + path).text = replacement
            with self.assertRaises(ValueError):
                audit.quantity_history(old, hint('7,3 demo'), '73')
        new = hint('7,3 demo')
        ET.SubElement(new.find('constraint'), 'includedUnits').text = 'demo'
        with self.assertRaises(ValueError):
            audit.quantity_history(constrained(), new, '73')

    def test_equal_declared_digest_cannot_hide_changed_identity(self):
        tree = ET.fromstring('<template><definition archetype_id="draft"/><integrity_checks archetype_id="draft">'
                             '<digest id="MD5-CAM-1.0.1">' + 'a'*32 + '</digest></integrity_checks></template>')
        records = [{'cid': 'unit', 'versionAsset': 2, 'resourceType': 'ARCHETYPE', 'resourceMainId': 'draft',
                    'revision': '2'}]
        adls = {('unit', 2): {'revision': '2', 'parent': 'other', 'id': 'published', 'cam': 'A'*32}}
        row, = audit.dependencies(tree, records, adls)
        self.assertTrue(row['sameDeclaredCam'] and row['root'])
        self.assertFalse(row['sameIdentifier'] or row['specializationParentInList'])
        with self.assertRaises(ValueError):
            audit.dependencies(tree, [], adls)
        with self.assertRaises(ValueError):
            audit.dependencies(tree, [dict(records[0], revision='1')], adls)

    def test_no_xml_entities_or_namespaces_outside_the_pinned_context(self):
        with self.assertRaises(ValueError):
            audit.authoring(b'<!DOCTYPE template><template/>', None)
        with self.assertRaises(ValueError):
            audit.strip_namespace(ET.fromstring('<template xmlns="urn:test"><t xmlns=""/></template>'),
                                  '{urn:test}')


class Acquisition(unittest.TestCase):
    def test_only_order_can_vary_and_original_bytes_survive(self):
        name = 'v1-requires.json'
        rows = [{'cid': f'1078.36.{n}', 'value': i} for i, n in enumerate(sources.CAPTURE_ORDER[name])]

        def encode(values):
            return json.dumps(values, separators=(',', ':')).encode()

        with TemporaryDirectory() as tmp:
            file = Path(tmp) / name
            original = encode(rows)
            permuted = encode(rows[::-1])
            file.write_bytes(permuted)
            read = lambda: ckm.checked_bytes(file, ckm.digest(original), comparison=sources.comparison(name))
            self.assertEqual(read(), permuted)
            self.assertEqual(file.read_bytes(), permuted)
            with self.assertRaises(ValueError):
                ckm.checked_bytes(file, ckm.digest(original))
            for bad in (encode(rows[:-1]), encode([rows[0], *rows[:-1]]),
                        encode([dict(rows[0], value=999), *rows[1:]]), permuted + b' ',
                        permuted.replace(b'"value":0', b'"value":1,"value":0')):
                file.write_bytes(bad)
                with self.assertRaises(ValueError):
                    read()
        self.assertIsNone(sources.comparison('v1.oet'))

    def test_inventory_only_permits_known_get_requests_and_headers(self):
        req = sources.requests()
        self.assertEqual(len(req), 22)
        for key, value in (('url', 'https://example.invalid/'), ('acceptLanguage', 'nb\r\nInjected: x'),
                           ('httpStatus', 200)):
            wrong = deepcopy(req)
            wrong['v1-status-response.txt'][key] = value
            with patch.object(sources.json, 'loads', return_value={
                    'requests': wrong, 'apiSha256': ckm.LOCK['sources']['openapi.json']['sha256']}):
                with self.assertRaises(ValueError):
                    sources.requests()

    def test_reject_unsafe_filenames_and_parameters_before_network_access(self):
        with TemporaryDirectory() as tmp, patch.object(acquire.subprocess, 'run') as invoke:
            req = sources.requests()['v1.oet']
            for name, url, language in (('../escape', req['url'], None), ('test', req['url'], 'nb\r'),
                                        ('test', 'https://example.invalid/', None)):
                with self.assertRaises(ValueError):
                    acquire._download(Path(tmp), name, url, req['sha256'], req['accept'], language=language)
            invoke.assert_not_called()

    def test_unavailable_earlier_export_cannot_be_treated_as_a_file(self):
        with TemporaryDirectory() as tmp, patch.object(acquire.subprocess, 'run') as invoke:
            invoke.return_value.stdout = b'200'
            req = sources.requests()['v1-status-response.txt']
            with self.assertRaisesRegex(ValueError, 'HTTP status'):
                acquire._download(Path(tmp), 'test.txt', req['url'], req['sha256'], req['accept'], 404)
            self.assertEqual(list(Path(tmp).iterdir()), [])
            command = invoke.call_args.args[0]
            self.assertFalse(any(x in command for x in ('-L', '--location', '--data')))
            self.assertEqual(command[-1], req['url'])


if __name__ == '__main__':
    unittest.main()
