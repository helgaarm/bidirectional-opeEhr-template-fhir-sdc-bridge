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
        cls.previous = json.loads((scan.HERE / 'baseline.json').read_bytes())
        with (scan.HERE / 'severity.tsv').open() as f:
            cls.details = {line['id']: line for line in csv.DictReader(f, delimiter='\t')}

    def test_replay_scope_and_input_binding(self):
        # The original finding set is independent of the latest OSV file.
        # No lookups or installs. Any active match requires a new review.
        by_key = {(hit['ecosystem'], hit['name'], hit['version']): hit['ids']
                  for hit in self.previous['matches']}
        self.assertEqual(len(by_key), 9)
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
            self.assertIn('vulns', results[0])
            return {'results': results}

        actual = scan.scan(send=replay)
        self.assertEqual(batches, [100, 100, 100, 100, 30])
        self.assertEqual({**actual, 'checkedAt': self.report['checkedAt']}, self.report)
        self.assertIsNotNone(datetime.fromisoformat(self.report['checkedAt']).tzinfo)
        self.assertGreater(datetime.fromisoformat(self.report['checkedAt']),
                           datetime.fromisoformat(self.previous['checkedAt']))
        self.assertEqual(set(self.details), {i for ids in by_key.values() for i in ids})
        self.assertEqual(Counter(row['severity'] for row in self.details.values()),
                         {'HIGH': 10, 'MODERATE': 22, 'LOW': 8})
        totals = Counter()
        for hit in self.previous['matches']:
            for scope in hit['scopes']:
                totals[scope] += len(hit['ids'])
        self.assertEqual(totals, {'readers': 18, 'comparison-ts': 2, 'structor': 20, 'baseline': 7})
        self.assertEqual([hit['scopes'] for hit in actual['matches']], [['baseline']] * 9)

        def new_finding(batch):
            reply = replay(batch)
            for query, result in zip(batch, reply['results'], strict=True):
                if query['package']['name'] == 'fast-xml-parser' and query['version'] == '5.12.1':
                    result['vulns'] = [{'id': 'TEST-1', 'modified': '2026-12-18T12:00:00Z'}]
            return reply

        fresh = scan.scan(send=new_finding)
        self.assertIn(['comparison-ts'], [hit['scopes'] for hit in fresh['matches']])

        # Reintroducing one vulnerable version must keep its active scope and
        # fail the gate even if the lock change was reviewed for disclosure.
        def reintroduce(path):
            raw = scan.source(path)
            if path == 'comparison/typescript/package-lock.json':
                return raw.replace(b'5.12.1', b'5.11.2')
            return raw

        record, *_ = scan.inventory(reintroduce)
        with patch.object(scan, 'REVIEWED_SHA256', scan.digest(scan.encode(record))):
            regression = scan.scan(load=reintroduce, send=replay)
        self.assertIn(['baseline', 'comparison-ts'], [hit['scopes'] for hit in regression['matches']])
        with patch('sys.argv', ['scan.py', '--scan']), patch('builtins.print'), patch.object(scan, 'scan') as run:
            run.return_value = actual
            self.assertEqual(scan.main(), 0)
            run.return_value = fresh
            self.assertEqual(scan.main(), 1)
            run.return_value = regression
            self.assertEqual(scan.main(), 1)

        # Loss of a single historical finding must block even when all nine
        # versions still have other advisory IDs in the results.
        by_key['npm', 'dompurify', '3.3.2'] = by_key['npm', 'dompurify', '3.3.2'][1:]
        with self.assertRaisesRegex(scan.Incomplete, 'controls'):
            scan.scan(send=replay)

    def test_minimal_public_query_shape(self):
        record, scopes, queries, controls = scan.inventory()
        self.assertEqual(set(record['entries']), scan.REQUIRED_SCOPES)
        active = {key for key, uses in scopes.items() if uses != {'baseline'}}
        self.assertEqual(len(active), 421)
        self.assertEqual(Counter(eco for eco, _, _ in active),
                         {'Maven': 204, 'npm': 177, 'NuGet': 9, 'PyPI': 7, 'GitHub Actions': 7, 'crates.io': 17})
        self.assertEqual(scopes['Maven', 'ch.randelshofer:fastdoubleparser', '2.0.1'],
                         {'embedded-java', 'embedded-validator'})
        self.assertEqual(scopes['Maven', 'com.google.code.gson:gson', '2.12.1'], {'embedded-validator'})
        self.assertEqual(scopes['crates.io', 'pyo3', '0.29.0'], {'wheel-crates'})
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
        for key in controls:
            self.assertEqual(scopes[key], {'baseline'})
        for artifact in ('jackson-core', 'jackson-databind'):
            name = 'com.fasterxml.jackson.core:' + artifact
            self.assertIn('core', scopes['Maven', name, '2.22.4'])
            self.assertIn('readers', scopes['Maven', name, '2.18.13'])
        self.assertIn('comparison-ts', scopes['npm', 'fast-xml-parser', '5.12.1'])
        self.assertIn('structor-mapper', scopes['npm', 'lexical', '0.35.0'])
        self.assertIn('refero', scopes['npm', '@helsenorge/refero', '26.0.14'])
        self.assertNotIn(('npm', '@helsenorge/refero', '24.1.2'), scopes)

    def test_review_before_disclosure(self):
        for path, old, new in [('core/dependencies.sha256', b'jackson-core', b'private-name'),
                               ('web/package-lock.json', b'registry.npmjs.org', b'unknown.invalid'),
                               ('workflow-pins', b'actions/', b'elsewhere/'),
                               ('embedded-java', b'1.0.90', b'1.0.91'),
                               ('embedded-validator', b'gson', b'newname'),
                               ('wheel-crates', b'pyo3', b'private'),
                               (scan.BASELINE, b'GHSA-', b'fake-'),
                               (scan.MANIFEST, b'ffbde7e6', b'00000000'),
                               ('contracts/typescript/package-lock.json', b'{', b' {')]:
            def load(name):
                data = scan.source(name)
                return data.replace(old, new) if name == path else data

            send = Mock()
            with self.subTest(path=path), self.assertRaises(ValueError):
                scan.scan(load=load, send=send)
            send.assert_not_called()
        send = Mock()
        with TemporaryDirectory() as folder, patch.object(scan, 'RETIRED', Path(folder)):
            (Path(folder) / 'package-lock.json').touch()
            with self.assertRaisesRegex(scan.Incomplete, 'retired'):
                scan.scan(send=send)
        with self.assertRaisesRegex(scan.Incomplete, 'scope'):
            scan.scan(load=lambda path: b'' if path == 'comparison/java/runtime.tsv' else scan.source(path),
                      send=send)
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
