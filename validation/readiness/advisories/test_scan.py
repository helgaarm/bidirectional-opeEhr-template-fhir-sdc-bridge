"""Offline regression checks for coverage, evidence, and incomplete scans."""
from collections import Counter
import csv
from datetime import datetime
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock, patch

import scan


class AdvisoryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.report = json.loads((scan.HERE / 'osv.json').read_bytes())
        with (scan.HERE / 'severity.tsv').open() as f:
            cls.details = {line['id']: line for line in csv.DictReader(f, delimiter='\t')}

    def test_replay_scope_and_input_binding(self):
        # Reconstruct batch replies from the historical matches. Run today's
        # inventory logic on them. No online lookups or installs in this test.
        by_key = {(hit['ecosystem'], hit['name'], hit['version']): hit['ids']
                  for hit in self.report['matches']}
        batches = []

        def replay(batch):
            results = []
            batches.append(len(batch))
            for query in batch:
                package = query['package']
                key = package['ecosystem'], package['name'], query['version']
                ids = by_key.get(key, [])
                results.append({'vulns': [{'id': i, 'modified': self.details[i]['modified']}
                                          for i in ids]} if ids else {})
            return {'results': results}

        actual = scan.scan(send=replay)
        self.assertEqual(batches, [100] * 4)
        self.assertEqual({**actual, 'checkedAt': self.report['checkedAt']}, self.report)
        self.assertIsNotNone(datetime.fromisoformat(self.report['checkedAt']).tzinfo)
        self.assertEqual(set(self.details), {i for ids in by_key.values() for i in ids})
        self.assertEqual(Counter(row['severity'] for row in self.details.values()),
                         {'HIGH': 10, 'MODERATE': 22, 'LOW': 8})
        totals = Counter()
        for hit in self.report['matches']:
            for scope in hit['scopes']:
                totals[scope] += len(hit['ids'])
        self.assertEqual(totals, {'readers': 18, 'comparison-ts': 2, 'structor': 20, 'baseline': 7})
        controls = [hit for hit in actual['matches'] if hit['scopes'] == ['baseline']]
        with patch('sys.argv', ['scan.py', '--scan']), patch('builtins.print'), patch.object(scan, 'scan') as run:
            run.return_value = actual
            self.assertEqual(scan.main(), 1)
            run.return_value = {**actual, 'matches': controls}
            self.assertEqual(scan.main(), 0)

    def test_minimal_public_query_shape(self):
        _, scopes, queries = scan.inventory()
        self.assertEqual(len(queries), len(scopes))
        for query in queries:
            self.assertEqual(set(query), {'package', 'version'})
            self.assertEqual(set(query['package']), {'name', 'ecosystem'})
        names = {q['package']['name'] for q in queries}
        for folder in scan.NPM:
            root = json.loads(scan.source(folder + '/package-lock.json'))['name']
            self.assertNotIn(root, names)
        self.assertIn('web-dev', scopes['npm', '@types/react', '19.3.4'])
        self.assertIn('web', scopes['npm', 'react', '19.3.1'])
        self.assertEqual(scopes['Maven', 'com.fasterxml.jackson.core:jackson-core', '2.19.4'], {'readers'})
        self.assertNotIn('core', scopes['Maven', 'com.fasterxml.jackson.core:jackson-core', '2.22.1'])
        self.assertIn('core', scopes['Maven', 'com.fasterxml.jackson.core:jackson-core', '2.22.4'])

    def test_review_before_disclosure(self):
        for path, old, new in [('core/dependencies.sha256', b'jackson-core', b'private-name'),
                               ('web/package-lock.json', b'registry.npmjs.org', b'unknown.invalid'),
                               ('workflow-pins', b'actions/', b'elsewhere/'),
                               (scan.MANIFEST, b'ffbde7e6', b'00000000'),
                               ('contracts/typescript/package-lock.json', b'{', b' {')]:
            def load(name):
                data = scan.source(name)
                return data.replace(old, new) if name == path else data

            send = Mock()
            with self.subTest(path=path), self.assertRaises(ValueError):
                scan.scan(load=load, send=send)
            send.assert_not_called()

    def test_reject_incomplete_or_ambiguous_results(self):
        record = {'id': 'GHSA-test', 'modified': '2026-12-18T12:00:00Z'}
        for reply in [{}, {'error': 'quota'}, {'results': []}, {'results': [{}, {}]},
                      {'results': [{'next_page_token': 'more'}]}, {'results': [{'vulns': None}]},
                      {'results': [{'vulns': [{}]}]}, {'results': [{'vulns': [record, record]}]}]:
            with self.subTest(reply=reply), self.assertRaises(ValueError):
                scan.parse(reply, 1)
        with self.assertRaises(ValueError):
            scan.unique([('results', []), ('results', [{}])])
        with self.assertRaisesRegex(ValueError, 'controls'):
            scan.scan(send=lambda batch: {'results': [{} for _ in batch]})
        with self.assertRaises(TimeoutError):
            scan.scan(send=Mock(side_effect=TimeoutError))

    def test_response_limit_and_endpoint(self):
        with patch.object(scan, 'build_opener') as opener:
            response = opener.return_value.open.return_value.__enter__.return_value
            response.status = 200
            response.headers.get_content_type.return_value = 'application/json'
            response.read.return_value = b' ' * (1024 * 1024 + 1)
            with self.assertRaisesRegex(ValueError, 'oversized'):
                scan.post([])
            args, kwargs = opener.return_value.open.call_args
            self.assertEqual(args[0].full_url, 'https://api.osv.dev/v1/querybatch')
            self.assertEqual(kwargs['timeout'], 25)
            self.assertIsNone(opener.call_args.args[0].redirect_request())

    def test_refuse_unverified_jar(self):
        with TemporaryDirectory() as folder:
            jar = Path(folder) / 'validator_cli.jar'
            with self.assertRaises(ValueError):
                scan.classpath(jar)
            jar.write_bytes(b'unverified')
            with self.assertRaisesRegex(ValueError, 'digest'):
                scan.classpath(jar)


if __name__ == '__main__':
    unittest.main()
