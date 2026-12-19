"""Literal annotation comparisons for two pinned OETs and the later OPT.

The caller verifies the bytes and namespaces. A shared local Rule path is
only a comparison point. It establishes neither continuity nor a mapping.
"""
from chemistry_oet import _locations
from review_items import STEP
from terms import require


def _steps(path, prefix):
    require(path and len(path) <= 2048 and path.startswith(prefix), 'Unexpected selector scope')
    offset, steps = len(prefix), []
    while offset < len(path):
        step = STEP.match(path, offset)
        require(step, 'Unsupported selector syntax')
        steps.append(step.groups())
        offset = step.end()
    require(steps, 'Missing selector steps')
    return tuple(steps)


def _annotations(tree, prefix, operational=False):
    rows = []
    for annotation in tree.findall('annotations'):
        items, = annotation
        require(items.tag == 'items', 'Unexpected annotation shape')
        if operational:
            require(len(items) == 0, 'Unexpected operational annotation')
            key, value = items.get('id'), items.text
        else:
            item, = items
            require(item.tag == 'item' and [v.tag for v in item] == ['key', 'value'],
                    'Unexpected authoring annotation')
            key, value = item.findtext('key'), item.findtext('value')
        require(key and value, 'Missing annotation content')
        rows.append((_steps(annotation.get('path'), prefix), key, value))
    require(0 < len(rows) <= 21 and len({row[0] for row in rows}) == len(rows),
            'Unexpected annotation count or duplicate selector')
    return rows


def _compare(left, right):
    if [s[:2] for s in left] != [s[:2] for s in right]:
        return 'differentStructure'
    if any(a and b and a != b for (_, _, a), (_, _, b) in zip(left, right)):
        return 'different'
    return 'exact' if left == right else 'missing'


def _context(rows, owner):
    # Keep the same named final parent step and test higher restrictions
    # separately. Missing fixed names leave instance matches unresolved.
    parent = owner[:-1]
    require(parent and parent[-1][2], 'Expected named parent')
    matches = []
    for i, (path, _, _) in enumerate(rows, 1):
        if path[-1] == parent[-1]:
            status = _compare(path[:-1], parent[:-1])
            if status != 'differentStructure':
                matches.append({'annotationIndex': i, 'higherNames': status})
    return {'exactOwnerPaths': sum(path == owner for path, _, _ in rows),
            'sameNamedParentStep': matches}


def analyse(first, second, opt):
    """All positions are one-based. OET ordinals count only rules with defaults."""
    root = opt.findtext('definition/archetype_id/value')
    require(root, 'Missing root identity')
    prefix = '[' + root + ']'
    before, after = (_annotations(tree, prefix) for tree in (first, second))
    require(after == _annotations(opt, prefix, operational=True), 'Later annotations differ')
    pairs = list(zip(before, after, strict=True))
    old, new = (list(_locations(tree.find('definition'))) for tree in (first, second))
    paths = [a.findtext('differential_path') for a in opt.findall('constraints/attributes')]
    require(6 <= len(old) == len(new) == len(paths) <= 8 and len(set(paths)) == len(paths)
            and set(paths) == {p for p, _, _ in new}, 'Unexpected default selectors')
    targets = []
    for index in (2, 6):
        path = paths[index - 1]
        rule, = [r for p, r, _ in new if p == path]
        # Search all earlier defaults by local path, never by ordinal.
        (ordinal, previous), = [(i, p) for i, (p, r, _) in enumerate(old, 1)
                                if r.get('path') == rule.get('path')]
        prior, current = _steps(previous, prefix), _steps(path, prefix)
        targets.append({
            'attributeIndex': index, 'earlierLocalPathOrdinal': ordinal,
            'sameOrdinalLocalPath': 'exact' if old[index - 1][1].get('path') == rule.get('path') else 'different',
            'fullPathComparison': _compare(prior, current),
            'earlier': _context(before, prior), 'later': _context(after, current),
        })
    return {'annotationsPerAsset': len(after), 'laterOptMatches': len(after),
            'changedPathIndexes': [i for i, (a, b) in enumerate(pairs, 1) if a[0] != b[0]],
            'unchangedKeyValuePairs': sum(a[1:] == b[1:] for a, b in pairs),
            'targets': targets}
