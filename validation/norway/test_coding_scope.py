"""Count option occurrences affected by loss of dictionary scope. Never output source terms."""
import argparse
from collections import defaultdict
import json
from pathlib import Path
import sys
import tarfile
from tempfile import TemporaryDirectory
import unittest

from lxml import etree

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import ckm
import context_bindings
import r4_review
import review_items
import verify_context
import verify_package
from terms import digest, require


def collisions(rows, key, field):
    """Count groups, option occurrences and distinct questions with differing field values."""
    groups = defaultdict(list)
    for row in rows:
        # An absent assertion participates in the local-code comparison but cannot identify an external pair.
        if row[key] is not None:
            groups[row[key]].append(row)
    affected = [g for g in groups.values() if len({row[field] for row in g}) > 1]
    return len(affected), sum(map(len, affected)), len({row['question'] for g in affected for row in g})


def counts(raw):
    root = review_items.local_xml(raw).find('definition')
    pointers = {obj: pointer for obj, pointer, *_ in review_items.objects(root)}
    bindings = context_bindings.binding_index(root, pointers)
    rows = []
    for owner, (kind, path) in review_items.answers(root).items():
        if kind != 'choice':
            continue
        leaf = path[-1]
        scope = next(e for e in leaf.iterancestors() if e.find('archetype_id') is not None)
        for literal in leaf.findall('code_list'):
            code = literal.text
            concept, _ = r4_review.source_concept(scope, pointers[scope], code)
            target = bindings.get((scope, code))
            rows.append({**concept, 'scoped': (pointers[scope], code), 'question': pointers[owner],
                         'external': target[0] if target else None})
    return {
        'options': len(rows),
        'questions': len({row['question'] for row in rows}),
        'bound': sum(row['external'] is not None for row in rows),
        'scopedTerms': len({row['scoped'] for row in rows}),
        'codeToAssertion': collisions(rows, 'code', 'external'),
        'displayToDefinition': collisions(rows, 'display', 'definition'),
        'assertionToDefinition': collisions(rows, 'external', 'definition'),
        'scopedToAssertion': collisions(rows, 'scoped', 'external'),
    }


def replay(cache, package):
    # Verify source, original private review, chemistry refusal, and independently rebuilt context notes.
    inputs = verify_context.load_package(package)
    raw = ckm.pinned(cache / '678.opt', '678.opt')
    locked = json.loads(verify_context.BASELINE.read_bytes())
    report, trace = verify_package.blocked_chemistry(cache / ckm.ARCHIVE, raw, json.loads(inputs['1078.60.678.json']))
    require(report == locked['chemistry'] and verify_package.pretty(trace) == inputs['1078.60.678.trace.json'],
            'Changed chemistry evidence')
    summaries, _, _, files = verify_context.assemble(cache, package)
    prior = json.loads((HERE / 'context-evidence.json').read_bytes())
    require(prior['baselineSha256'] == digest(verify_context.BASELINE.read_bytes())
            and prior['fileSha256'] == {k: digest(v) for k, v in files.items()}
            and prior['drafts'] == summaries, 'Changed context evidence')
    stats = counts(ckm.pinned(cache / '859.opt', '859.opt'))
    require(stats == {
        'options': 36, 'questions': 18, 'bound': 34, 'scopedTerms': 10,
        'codeToAssertion': (2, 24, 12), 'displayToDefinition': (2, 32, 16),
        'assertionToDefinition': (2, 32, 16), 'scopedToAssertion': (0, 0, 0),
    }, 'Reassess dictionary scope')
    return stats


class OptionScope(unittest.TestCase):
    def test_repeats_different_definitions_and_unbound_uses(self):
        from test_context_bindings import example
        raw, _ = example()
        stats = counts(raw)
        self.assertEqual(stats, {
            'options': 8, 'questions': 4, 'bound': 6, 'scopedTerms': 6,
            'codeToAssertion': (2, 8, 4), 'displayToDefinition': (2, 8, 4),
            'assertionToDefinition': (1, 3, 3), 'scopedToAssertion': (0, 0, 0),
        })
        raw, _ = example(other_system=True)
        self.assertEqual(counts(raw)['assertionToDefinition'], (0, 0, 0))

    def test_no_invented_target_for_unbound_codes(self):
        rows = [{'question': n, 'definition': n, 'external': None} for n in range(3)]
        self.assertEqual(collisions(rows, 'external', 'definition'), (0, 0, 0))

    def test_refuse_unverified_package(self):
        with TemporaryDirectory() as folder:
            with self.assertRaises((ValueError, OSError)):
                replay(Path(folder), Path(folder))


if __name__ == '__main__':
    if '--cache' in sys.argv:
        parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
        parser.add_argument('--cache', type=Path, required=True)
        parser.add_argument('--package', type=Path, required=True)
        args = parser.parse_args()
        try:
            print(json.dumps(replay(args.cache, args.package), sort_keys=True))
        except (OSError, ValueError, LookupError, TypeError, StopIteration, AttributeError,
                tarfile.TarError, etree.LxmlError):
            sys.exit('Review failed. Verify the locked private inputs and aggregate expectations.')
    else:
        unittest.main()
