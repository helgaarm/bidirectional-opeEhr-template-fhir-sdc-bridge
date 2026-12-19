"""Structural evidence for the blocked 1078.60.678 asset 2 review only.

Call after review_items.check on the pinned source and envelope. No instance
selection, inheritance resolution, default application or form construction.
"""
from collections import Counter

import ckm
from review_items import STEP, TYPE, differential_trace, fixed_name, local_xml, objects, refs, require, term


REASONS = {
    'DV_QUANTITY': 'No explicit unit list or per-unit bounds. A default cannot establish the domain.',
    'DV_PROPORTION': 'The proportion subtype is unconstrained. Do not infer it from a default.',
    'DV_DATE_TIME': 'The date-time is under a repeating specimen cluster. It cannot establish event time.',
    'DV_TEXT': 'A single constrained answer literal cannot become a free-text question.',
}


def ancestry(owner):
    return list(reversed([p for p in owner.iterancestors() if p.tag in ('definition', 'children')]))


def selectors(xml, nodes, names, losses):
    """Compare every bare candidate in document order, including nonmatching types.

    differential_trace validates the complete grammar and walks down the definition.
    Check its unique literal match independently from each candidate back to the root.
    """
    trace = differential_trace(xml, nodes, names)
    root = nodes[xml.find('definition')]['id']
    expected = [('OPT_DIFFERENTIAL', '/template/constraints')]
    public, private, seen = [], [], set()
    for row, attr in zip(trace, xml.findall('constraints/attributes'), strict=True):
        child, = attr.findall('children')
        path, = attr.findall('differential_path')
        index, target = row['attributeIndex'], row['candidateOwner']
        require(target not in seen and row['rmClass'] in REASONS and child.find('default_value') is not None,
                'Duplicate or unexpected differential target')
        seen.add(target)
        base = f'/template/constraints/attributes[{index}]'
        path_ref, default_ref = base + '/differential_path', base + '/children[1]/default_value'
        expected.extend([('OPT_UNRESOLVED_DIFFERENTIAL_PATH', path_ref), ('OPT_DEFAULT_WITHHELD', default_ref)])

        steps = STEP.findall(path.text.partition(']')[2])
        bare = ''.join(f'/{role}[{key}]' for role, key, _ in steps)
        candidates, exact, unresolved = [], [], []
        without_last = 0
        for owner, node in nodes.items():
            if node['path'] != bare:
                continue
            tests = []
            for (_, _, label), part in zip(steps, ancestry(owner)[1:] + [owner], strict=True):
                if label:
                    match = 'missing'
                    if part in names:
                        match = 'exact' if names[part][0] == label else 'different'
                    tests.append({'node': nodes[part]['id'], 'outcome': match})
            outcomes = [test['outcome'] for test in tests]
            without_last += all(test == 'exact' for test in outcomes[:-1])
            if 'different' not in outcomes:
                (unresolved if 'missing' in outcomes else exact).append(node['id'])
            candidates.append({'owner': node['id'], 'tests': tests})
        require(exact == [target] and len(candidates) == row['unqualifiedMatches'], 'Selector ancestry changed')
        summary = dict(row, withoutLastName=without_last, unresolvedNames=unresolved, reason=REASONS[row['rmClass']])
        public.append(summary)
        private.append(dict(summary, pathPointer=path_ref, defaultPointer=default_ref, candidates=candidates))

    codes = {code for code, _ in expected}
    actual = [(l['code'], l['pointer'], l['sourceId'], l['document'], l['required'])
              for l in losses if l['code'] in codes]
    require(actual == [(code, pointer, root, 'source', True) for code, pointer in expected],
            'Differential loss order, scope or location changed')
    return public, private


def only(owner, role):
    attr, = (a for a in owner.findall('attributes') if a.findtext('rm_attribute_name') == role)
    child, = attr.findall('children')
    return child


def interval(bounds):
    upper = '*' if bounds.findtext('upper_unbounded') == 'true' else bounds.findtext('upper')
    return bounds.findtext('lower') + '..' + upper


def anchor(e, node, names):
    """Keep the three independent levels of multiplicity at each XML occurrence."""
    facts = {'pointer': node['sourceRefs'][0]['pointer'], 'rmClass': node['rmClass']}
    for key, bounds in [('occurrences', e.find('occurrences')), ('existence', e.getparent().find('existence')),
                        ('cardinality', e.getparent().find('cardinality/interval'))]:
        if bounds is not None:
            limits = node[key]
            upper = '*' if limits['max'] is None else limits['max']
            facts[key] = interval(bounds)
            require(facts[key] == f"{limits['min']}..{upper}", 'Changed multiplicity')
    if e in names:
        facts['fixedNamePointer'] = names[e][1]
    return facts


def observations(root, nodes, names):
    rows = []
    for obs in root.findall("attributes[rm_attribute_name='content']/children"):
        history = only(obs, 'data')
        event = only(history, 'events')
        data = only(event, 'data')
        state, protocol = only(event, 'state'), only(obs, 'protocol')
        withheld, = (e for e in data.findall("attributes[rm_attribute_name='items']/children")
                     if nodes[e]['rmClass'] == 'ELEMENT' and interval(e.find('occurrences')) == '1..1')
        chain = [obs, history, event, data, state, protocol, withheld]
        require([nodes[e]['rmClass'] for e in chain] ==
                ['OBSERVATION', 'HISTORY', 'EVENT', 'ITEM_TREE', 'ITEM_TREE', 'ITEM_TREE', 'ELEMENT']
                and interval(event.find('occurrences')) == '0..*'
                and interval(event.getparent().find('existence')) == '0..1'
                and interval(event.getparent().find('cardinality/interval')) == '1..*'
                and interval(only(withheld, 'value').getparent().find('existence')) == '0..1',
                'Changed event context')
        keys = ['owner', 'history', 'event', 'data', 'state', 'protocol', 'withheldOwner']
        row = {key: nodes[e]['id'] for key, e in zip(keys, chain, strict=True)}
        rows.append(dict(row, fixedName=obs in names, occurrences=interval(obs.find('occurrences')),
                         eventDataElements=sum(nodes[e]['rmClass'] == 'ELEMENT' for e in data.iter('children'))))
    require([(r['occurrences'], r['fixedName']) for r in rows] == [('0..*', False), ('0..1', True)],
            'Changed observation scope')
    return rows


def case(owner, nodes, indexes):
    """Review even the two text results and the alternate date with no differential."""
    value = only(owner, 'value')
    item, target = nodes[owner], nodes[value]
    rm = target['rmClass']
    parents = ancestry(owner)
    roles = ['COMPOSITION', 'OBSERVATION', 'HISTORY', 'EVENT', 'ITEM_TREE', 'CLUSTER']
    require([nodes[e]['rmClass'] for e in parents] == roles + ([] if rm == 'DV_DATE_TIME' else ['CLUSTER'])
            and interval(owner.find('occurrences')) == interval(value.getparent().find('existence')) == '0..1'
            and interval(value.find('occurrences')) == '1..1' and rm in REASONS
            and not target.get('values') and 'quantity' not in target, 'Unexpected candidate shape')
    if rm == 'DV_TEXT':
        literal = only(value, 'value').find('item')
        require(literal is not None and literal.get(TYPE) == 'C_STRING' and [t.tag for t in literal] == ['list']
                and item['id'] not in indexes, 'Changed constrained text')
    else:
        require([t.tag for t in value] == ['rm_type_name', 'occurrences', 'node_id']
                and value.get(TYPE) == ('C_DV_QUANTITY' if rm == 'DV_QUANTITY' else 'C_COMPLEX_OBJECT'),
                'Reassess the explicit domain')
    if rm == 'DV_DATE_TIME':
        require(interval(parents[-1].find('occurrences')) == '0..*', 'Changed specimen repetition')
    return {'owner': item['id'], 'value': target['id'], 'rmClass': rm, 'attributeIndex': indexes.get(item['id']),
            'ancestry': [nodes[e]['id'] for e in parents], 'applied': False, 'reason': REASONS[rm]}


def analyse(raw: bytes, result: dict) -> tuple[dict, dict]:
    """Return a public summary and a separate, private source index."""
    digest = ckm.digest(raw)
    require(digest == ckm.LOCK['sources']['678.opt']['sha256'] == result['report']['source']['sha256']
            and result['report']['status'] == 'blocked' and 'questionnaire' not in result
            and not result['canonical']['bindings'] and not result['canonical']['form']['items'],
            'Expected the pinned blocked chemistry review')
    xml = local_xml(raw)
    root = xml.find('definition')
    nodes = {obj[0]: node for obj, node in zip(objects(root), result['canonical']['clinical']['nodes'], strict=True)}
    pointers = {e: node['sourceRefs'][0]['pointer'] for e, node in nodes.items()}
    names = {e: fixed_name(e, pointers, nodes) for e in nodes
             if e.find("attributes[rm_attribute_name='name']") is not None}
    name_values = {only(only(owner, 'name'), 'value') for owner in names}
    require({e for e, n in nodes.items() if n.get('values')} == name_values, 'Unexpected value in the graph')

    label, source = term(root, pointers[root], 'at0000.1')
    base, base_source = term(root, pointers[root], 'at0000')
    require(nodes[root]['nodeId'] == 'at0000.1' and label != base
            and nodes[root]['labels'] == [{'language': 'nb', 'text': label, 'sourceRefs': refs(source)}],
            'Specialized root dictionary changed')
    losses = result['report']['losses']
    trace, details = selectors(xml, nodes, names, losses)
    indexes = {s['candidateOwner']: s['attributeIndex'] for s in trace}
    candidates = {c['owner'] for s in details for c in s['candidates']}
    cases = [case(e, nodes, indexes) for e in nodes if nodes[e]['id'] in candidates]
    results = [c for c in cases if c['rmClass'] != 'DV_DATE_TIME']
    result_types = Counter(c['rmClass'] for c in results)
    require(len(trace) == 8 and len(cases) == 11
            and result_types == {'DV_QUANTITY': 5, 'DV_PROPORTION': 2, 'DV_TEXT': 2}, 'Changed result cohort')
    units = {d.text for d in xml.findall('constraints/attributes/children/default_value/units')}
    paths = Counter(n['path'] for n in nodes.values())
    obs = observations(root, nodes, names)
    public = {
        'root': {'owner': nodes[root]['id'], 'nodeId': 'at0000.1', 'baseTermDistinct': True,
                 'inheritanceVerified': False},
        'paths': {'nodes': len(nodes), 'distinct': len(paths), 'shared': sum(n > 1 for n in paths.values()),
                  'sharedNodes': sum(n for n in paths.values() if n > 1)},
        'observations': obs, 'selectors': trace, 'defaultUnitSpellings': len(units),
        'resultOwners': [c['owner'] for c in results], 'resultTypes': dict(result_types),
        'withoutDefault': [c['owner'] for c in results if c['attributeIndex'] is None],
        'questions': 0, 'defaultsApplied': 0,
    }
    included = {key for c in cases for key in [*c['ancestry'], c['owner'], c['value']]}
    included.update(r[k] for r in obs for k in ('state', 'protocol', 'withheldOwner'))
    private = {'sourceSha256': digest, 'rootTermPointer': source, 'baseTermPointer': base_source,
               'selectors': details, 'cases': cases,
               'anchors': {n['id']: anchor(e, n, names) for e, n in nodes.items() if n['id'] in included}}
    evidence = Counter((l['sourceId'], l['code'], l['pointer']) for l in losses
                       if l['required'] is True and l['document'] == 'source')
    blockers = {'DV_QUANTITY': 'OPT_UNIT_CONSTRAINT', 'DV_TEXT': 'OPT_VALUE_CONSTRAINT',
                'DV_DATE_TIME': 'OPT_ROLE', 'DV_PROPORTION': 'OPT_ROLE'}
    expected = [(nodes[root]['id'], 'OPT_ARCHETYPE_ID', '/archetype_id/value')]
    expected.extend((o['owner'], 'OPT_AMBIGUOUS_PATH', '') for o in obs)
    for c in cases:
        c['loss'] = blockers[c['rmClass']]
        expected.append((c['value'], c['loss'], ''))
    for key, code, suffix in expected:
        require(evidence[key, code, private['anchors'][key]['pointer'] + suffix] == 1,
                'Missing or misplaced chemistry blocker')
    return public, private
