"""Package integration controls using fictional identifiers and definitions only."""
from copy import deepcopy
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_r4_review import example
import context_display
import verify_package as check
from verify_package import package_validator as validator, r4_review as r4


def hl7():
    """Exercise both real validator invocations without the national archive."""
    raw, result = example()
    q, systems, _ = r4.enrich(raw, result, [])
    with TemporaryDirectory() as work:
        report = validator.validate({'1078.60.1': r4.compact(q)},
                                    {k: r4.compact(v) for k, v in systems.items()}, Path(work),
                                    display_probes=context_display.display_probes())
    for part, size in (('standalone', 5), ('local', 10)):
        cases = report[part]['cases']
        check.require(len(cases) == size and all(c['matchedExpectation'] for c in cases), 'HL7 check failed')
    probes = [c for c in report['local']['cases'] if 'bridgeAccepted' in c]
    check.require(len(probes) == 6 and not any(c['bridgeAccepted'] for c in probes)
                  and [c['case'] for c in probes if c['expectedInvariant'] is None] == ['display-misplaced'],
                  'Changed display control count or disposition')
    print('Verified synthetic Questionnaire, both dictionaries and 11 controls including a misplaced note.')


class PackageTests(unittest.TestCase):
    def test_warning_locations_must_match_even_if_counts_match(self):
        base = validator.HL7['BASE']
        _, result = example()
        q = result['questionnaire']
        case = {'case': 'input-3', 'answerOptionSystemWarnings': 2}

        def warning(code, path):
            return {'severity': 'warning', 'expression': [path],
                    'extension': [{'url': base + 'operationoutcome-message-id', 'valueCode': code}]}

        issues = [warning(base + 'DomainResource#dom-6', 'Questionnaire')]
        paths = [p for _, p in validator.options(q)]
        issues.extend(warning('TERMINOLOGY_TX_SYSTEM_NO_CODE', path) for path in paths)
        entry = {'resource': {'issue': issues, 'extension': [
            {'url': base + 'operationoutcome-file', 'valueString': 'input-3.json'}]}}
        self.assertEqual(check.input_warnings({'entry': [entry]}, case, q), paths)
        for bad in (issues[1:], [issues[0], issues[1], issues[1]], issues + [issues[0]]):
            changed = deepcopy(entry)
            changed['resource']['issue'] = bad
            with self.assertRaises(ValueError):
                check.input_warnings({'entry': [changed]}, case, q)

    def test_export_requires_private_new_directory_and_complete_manifest(self):
        with TemporaryDirectory() as tmp, patch.object(check, 'HERE', Path(tmp)):
            base = Path(tmp)
            root = base / 'export'
            data = {'fixture.json': b'{}'}
            manifest = 'package-evidence.json'
            payload = check.pretty({'fileSha256': {k: r4.digest(v) for k, v in data.items()}})
            (base / manifest).write_bytes(payload)
            with self.assertRaises(ValueError):
                check.export(root, payload + b' ', data)
            for bad in ({}, {'fixture.json': b'changed'}, {'../bad': b'{}'}, {manifest: b'{}'}):
                with self.assertRaises(ValueError):
                    check.export(root, payload, bad)
            self.assertFalse(root.exists())
            trap = base / 'link'
            trap.symlink_to(check.ROOT, target_is_directory=True)
            for path in (check.ROOT / 'forbidden', trap / 'forbidden'):
                with self.assertRaises(ValueError):
                    check.export(path, payload, data)
            check.export(root, payload, data)
            with self.assertRaises(FileExistsError):
                check.export(root, payload, data)
            self.assertEqual(root.stat().st_mode & 0o777, 0o700)
            self.assertEqual((root / manifest).read_bytes(), payload)
            self.assertEqual((root / 'fixture.json').stat().st_mode & 0o777, 0o600)


if __name__ == '__main__':
    if sys.argv[1:] == ['--hl7']:
        hl7()
    else:
        unittest.main()
