"""Offline evidence and negative controls. Synthetic archives contain no executable code."""
import importlib.util
import io
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location('java_rights', HERE / 'check.py')
check = importlib.util.module_from_spec(spec)
spec.loader.exec_module(check)


def inspect(extra, patterns=None):
    stream = io.BytesIO()
    with ZipFile(stream, 'w') as jar:
        jar.writestr('META-INF/MANIFEST.MF', 'Bundle-License: fi\r\n xture\r\n')
        for path, content in extra.items():
            jar.writestr(path, content)
    with ZipFile(stream) as jar:
        return check.inspect(jar, 'pkg:maven/test/outer@1', patterns or {})


class Review(unittest.TestCase):
    def setUp(self):
        self.data = (HERE / 'evidence.json').read_bytes()
        self.report = check.reviewed(self.data)

    def test_coverage(self):
        rows = check.verify(self.report)
        self.assertEqual((len(rows), sum(len(r['uses']) for r in rows.values())), (87, 88))
        shared = [key for key, row in rows.items() if len(row['uses']) == 2]
        self.assertEqual(shared, ['pkg:maven/com.fasterxml.jackson.core/jackson-annotations@2.22'])
        self.assertIn('pkg:maven/org.xmlresolver/xmlresolver@6.0.23?classifier=data', rows)
        observed = list(self.report['archives'].values())
        self.assertEqual(sum(bool(r['files']) for r in observed), 35)
        self.assertEqual(sum(len(r['files']) for r in observed), 65)
        self.assertEqual(len(self.report['fileReview']), 38)
        self.assertEqual(sum(len(r.get('embedded', {})) for r in observed), 21)
        self.assertEqual(len(self.report['embeddedPurls']), 20)
        self.assertEqual(len(self.report['references']), 145)

    def test_stale_inputs_and_review(self):
        def changed(path):
            return (check.ROOT / path).read_bytes().replace(b'\n', b'\r\n')
        with self.assertRaisesRegex(ValueError, 'Stale lock'):
            check.verify(self.report, changed)
        with self.assertRaisesRegex(ValueError, 'pin'):
            check.reviewed(self.data.replace(b'blocked', b'allowed'))

    def test_conflicting_shared_pin(self):
        def changed(path):
            raw = (check.ROOT / path).read_bytes()
            return raw.replace(b'21ddb598', b'deadbeef') if path.startswith('comparison/') else raw
        with self.assertRaisesRegex(ValueError, 'conflicting'):
            check.locked(changed)

    def test_dropped_notice(self):
        self.report['fileReview'].popitem()
        with self.assertRaisesRegex(ValueError, 'Missing notice'):
            check.verify(self.report)

    def test_inventory_disagreement(self):
        def changed(path):
            raw = (check.ROOT / path).read_bytes()
            return raw.replace(b'CDDL+GPL License', b'example') if path.endswith('licences.tsv') else raw
        with self.assertRaisesRegex(ValueError, 'Inconsistent declaration'):
            check.verify(self.report, changed)

    def test_dropped_embedded_identity(self):
        self.report['embeddedPurls'].pop()
        with self.assertRaisesRegex(ValueError, 'Missing embedded'):
            check.verify(self.report)

    def test_source_not_bound_to_host(self):
        source = next(iter(self.report['sourceReview'].values()))
        source['purl'] = 'pkg:maven/unreviewed/module@0'
        with self.assertRaisesRegex(ValueError, 'Unbound source'):
            check.verify(self.report)

    def test_declaration_follows_parent(self):
        files = {
            'test/a/1/a-1.pom': b'<project><parent><groupId>test</groupId><artifactId>p</artifactId>'
                               b'<version>1</version></parent></project>',
            'test/p/1/p-1.pom': b'<project><licenses><license><name>Example</name></license>'
                               b'</licenses></project>',
        }
        self.assertEqual(check.declaration('pkg:maven/test/a@1', files.__getitem__),
                         {'licencePom': 'test/p/1/p-1.pom', 'declaration': 'Example'})

    def test_named_files_and_manifest(self):
        files = {'nested/third-party.txt': b'a', 'LICENSE-addon.md': b'b', 'ExampleLicense.class': b'c'}
        result = inspect(files)
        self.assertEqual(result['manifest'], ['Bundle-License: fixture'])
        self.assertEqual(result['files'], {'nested/third-party.txt': check.digest(b'a'),
                                           'LICENSE-addon.md': check.digest(b'b')})

    def test_relocation_needs_bytes_and_version(self):
        key = 'pkg:maven/test/shaded@2'
        files = {
            'META-INF/maven/test/outer/pom.properties': b'groupId=test\nartifactId=outer\nversion=1',
            'META-INF/maven/test/outer/pom.xml': b'<project><dependencies><dependency><groupId>test</groupId>'
                                                b'<artifactId>shaded</artifactId><version>2</version>'
                                                b'</dependency></dependencies></project>'
        }
        self.assertNotIn('embedded', inspect(files))
        with self.assertRaisesRegex(ValueError, 'Missing embedded'):
            inspect(files, {key: '^local/'})
        files['local/Example.class'] = b'fixture'
        self.assertEqual(inspect(files, {key: '^local/'})['embedded'][key]['dependencyIn'],
                         'pkg:maven/test/outer@1')
        with self.assertRaisesRegex(ValueError, 'POM dependency'):
            inspect(files, {'pkg:maven/test/shaded@3': '^local/'})

    def test_unknown_archive_or_inconsistent_properties(self):
        with self.assertRaisesRegex(ValueError, 'nested'):
            inspect({'subdirectory/library.JAR': b'fixture'})
        with self.assertRaisesRegex(ValueError, 'identity mismatch'):
            inspect({'META-INF/maven/test/outer/pom.properties': b'groupId=test\nartifactId=other\nversion=1'})

    def test_changed_bytes_and_link(self):
        with TemporaryDirectory() as tmp:
            path = Path(tmp).resolve() / 'fixture'
            path.write_bytes(b'fixture')
            with self.assertRaisesRegex(ValueError, 'changed'):
                check.pinned(path, check.digest(b'other'), 10)
            link = path.with_name('linked')
            link.symlink_to(path)
            with self.assertRaisesRegex(ValueError, 'cache path'):
                check.pinned(link, check.digest(b'fixture'), 10)


if __name__ == '__main__':
    unittest.main()
