"""Literal OET observations for the two checked OPT sibling traces only.

Call after review_items.check and owner_context.analyse. No expression evaluation,
slot resolution, semantic join, default application or terminology lookup.
"""
from collections import Counter
import re

from lxml import etree

import ckm
from review_items import TYPE, answers, local_xml, objects, term
from terms import digest, require


ASSETS = {'1078.60.859': 4, '1078.60.900': 1}
# The observed authoring selectors use a comma and a quoted fixed name.
STEP = re.compile(r"/([a-z_]+)\[([A-Za-z0-9_.-]+)(?:, '([^']+)')?\]")


def _steps(path):
    require(path and len(path) <= 2048, 'Missing or excessive local selector')
    steps, offset = [], 0
    while offset < len(path):
        match = STEP.match(path, offset)
        require(match, 'Unsupported local selector')
        steps.append(match.groups())
        offset = match.end()
    return tuple(steps)


def _scope(role, node):
    key = node.get('archetype_id')
    require(key and re.fullmatch(r'[A-Za-z0-9_.-]+', key), 'Missing archetype identity')
    return role, key, node.get('name')


def _rules(root):
    """Compare the declared Items archetype in place of the final slot key."""
    for content in root.findall('Content'):
        role = content.get('path', '')
        require(re.fullmatch('/[a-z_]+', role), 'Unexpected Content path')
        base = (_scope(role[1:], content),)
        for block in [content, *content.findall('Items')]:
            prefix = base
            if block is not content:
                slot = _steps(block.get('path'))
                require(not slot[-1][2], 'Unexpected named slot')
                prefix += slot[:-1] + (_scope(slot[-1][0], block),)
            for rule in block.findall('Rule'):
                local = _steps(rule.get('path'))
                require(not local[-1][2], 'Unexpected final name test')
                yield rule, prefix + local[:-1] + ((*local[-1][:2], rule.get('name')),)


def _name(node):
    names = node.findall("attributes[rm_attribute_name='name']")
    if not names:
        return None
    attr, = names
    literal, = attr.findall("children/attributes[rm_attribute_name='value']/children/item/list")
    return require(literal.text, 'Missing fixed name')


def _route(element):
    chain = [a for a in element.iterancestors() if a.tag == 'children']
    return tuple((e.getparent().findtext('rm_attribute_name'),
                  e.findtext('archetype_id/value') or e.findtext('node_id'), _name(e))
                 for e in [*reversed(chain), element])


def _bare(steps):
    return tuple(s[:2] for s in steps)


def _possible(left, right):
    # An absent fixed name on either side cannot exclude a candidate.
    return _bare(left) == _bare(right) and all(
        not a[2] or not b[2] or a[2] == b[2] for a, b in zip(left, right))


def _declarations(rule, route, rules):
    """Check separate declarations without inserting their names into the selector."""
    for i, (_, _, name) in enumerate(route[:-1], 1):
        if not name or i == 1:  # Content names are on the scope itself.
            continue
        parent, = [r for r, steps in rules if _possible(steps, route[:i])]
        block = rule.getparent()
        group = [r for r in block.findall('Rule') if r.get('path') == parent.get('path')]
        require(parent in group and parent.get('name') == name and not len(parent)
                and parent.get('min') == parent.get('max') == '1'
                and block.index(parent) < block.index(rule)
                and len({r.get('name') for r in group}) == len(group) and all(r.get('name') for r in group)
                and [r.get('clone') for r in group] == [None] + ['true'] * (len(group) - 1),
                'Missing or ambiguous named ancestor declaration')
        if i == len(route) - 1:
            return parent.get('clone') == 'true'
    return False


def _targets(definition, trace, sha):
    """Recheck trace coverage and XML occurrences before comparing any authoring evidence."""
    selected = answers(definition)
    index = {e: (f'opt-{i}', p) for i, (e, p, *_) in enumerate(objects(definition), 1)}
    elements = {e: _route(e) for e in index if e.findtext('rm_type_name') == 'ELEMENT'}
    pairs = []
    for q in elements:
        attr = q.getparent()
        if q in selected and attr.findtext('existence/lower') == '1':
            pairs.extend((q, e) for e in attr.findall('children') if e in elements and e not in selected
                         and int(e.findtext('occurrences/lower')) > 0)
    require(pairs and len({e for _, e in pairs}) == len(pairs), 'Unexpected sibling reuse or empty trace')
    targets = []
    for (q, owner), entry in zip(pairs, trace, strict=True):
        sibling, = entry['siblings']
        value, = owner.findall("attributes[rm_attribute_name='value']/children")
        link = 'oe-' + digest(f'opt-review|{sha}|{index[q][1]}'.encode())[:32]
        require((entry['questionId'], entry['questionPointer']) == index[q] and entry['linkId'] == link
                and (sibling['ownerId'], sibling['ownerPointer']) == index[owner]
                and (sibling['valueId'], sibling['valuePointer']) == index[value]
                and sibling['optionalValue'] is True and sibling['applied'] is False
                and value.getparent().findtext('existence/lower') == '0'
                and value.getparent().findtext('existence/upper') == '1'
                and owner.find('.//assumed_value') is None, 'Sibling trace changed')
        targets.append((q, owner, value, sibling))
    return elements, targets


def _domain(rule, owner, value, sibling):
    constraint, = rule
    require(set(rule.attrib) <= {'path', 'name'} and constraint.tag == 'constraint'
            and constraint.attrib == {TYPE: 'tem:textConstraint'}
            and constraint.nsmap.get('tem') == ckm.NS[1:-1]
            and all(v.tag == 'includedValues' and not v.attrib and not len(v) for v in constraint),
            'Unexpected authoring constraint, type hint or default')
    if sibling['kind'] == 'fixed-text':
        literal, = value.findall("attributes[rm_attribute_name='value']/children/item/list")
        require(value.findtext('rm_type_name') == 'DV_TEXT' and literal.text, 'Expected a fixed literal')
        expected = [literal.text]
    else:
        leaf, = value.findall("attributes[rm_attribute_name='defining_code']/children")
        system = leaf.findtext('terminology_id/value')
        codes = [c.text for c in leaf.findall('code_list')]
        require(sibling['kind'] == 'external-code' and value.findtext('rm_type_name') == 'DV_CODED_TEXT'
                and system != 'local' and 1 <= len(codes) == len(set(codes)) <= 2
                and all(v and ':' not in v for v in [system, *codes]), 'Expected an external domain')
        scope = next(a for a in owner.iterancestors() if a.find('archetype_id') is not None)
        expected = []
        for code in codes:
            pair = f'{system}::{code}'
            label, _ = term(scope, '', pair)
            expected.append(f'{pair}::{label}')
    require(type(sibling['domainSize']) is int and len(expected) == sibling['domainSize']
            and [v.text for v in constraint] == expected, 'Ordered authoring domain changed')


def _annotations(oet, opt, elements, targets):
    prefix = '[' + oet.find('definition').get('archetype_id') + ']'

    def rows(tree):
        for a in tree.findall('annotations'):
            path = a.get('path', '')
            require(path.startswith(prefix), 'Wrong annotation scope')
            steps = _steps(path[len(prefix):])
            require(not any(s[2] for s in steps), 'Unexpected named annotation')
            if tree is oet:
                items, = a
                pairs = tuple((i.findtext('key'), i.findtext('value')) for i in items)
                require(items.tag == 'items' and all(i.tag == 'item' and [v.tag for v in i] == ['key', 'value']
                                                     for i in items), 'Unexpected authoring annotation')
            else:
                pairs = tuple((i.get('id'), i.text) for i in a)
                require(all(i.tag == 'items' and not len(i) for i in a), 'Unexpected operational annotation')
            require(len(pairs) == len({k for k, _ in pairs}) == 2 and all(k and v for k, v in pairs),
                    'Changed annotation pairs')
            yield steps, pairs

    before, after = list(rows(oet)), list(rows(opt))
    require(len({s for s, _ in after}) == len(after) and Counter(before) == Counter(after * 2),
            'Unexpected annotation paths, multiplicity or contents')
    affected = {_bare(elements[e]) for q, owner, *_ in targets for e in (q, owner)}
    paths = [_bare(s) for s, _ in after]
    require(not any(p in affected for p in paths), 'New annotation on an affected occurrence')
    shared = sum(any(p[:len(a)-1] == a[:-1] for a in affected) for p in paths)
    return {'oet': len(before), 'opt': len(after), 'matchingDuplicatePairs': len(after),
            'affectedElementPaths': 0, 'sharedBareParentPrefixes': shared}


def _compare(oet, opt, trace, sha):
    root, = oet.findall('definition')
    definition, = opt.findall('definition')
    require(root.get('name') == _name(definition) and opt.find('.//default_value') is None
            and not any('default' in e.attrib for e in root.iter()), 'Changed root name or defaults')
    elements, targets = _targets(definition, trace, sha)
    rules = list(_rules(root))
    require(len(rules) == len(root.findall('.//Rule')), 'Unsupported Rule scope')
    counts = Counter()
    for _, owner, value, sibling in targets:
        route = elements[owner]
        (rule, steps), = [(r, s) for r, s in rules if _possible(route, s)]
        require([e for e, path in elements.items() if _possible(path, steps)] == [owner]
                and steps[-1] == route[-1] and steps[0] == route[0]
                and all(not a[2] or a[2] == b[2] for a, b in zip(steps, route)),
                'Ambiguous or conflicting authoring context')
        counts['clones'] += _declarations(rule, route, rules)
        counts['repeated'] += sum(_bare(p) == _bare(route) for p in elements.values()) > 1
        counts['exact'] += steps == route
        counts['parent'] += bool(steps[-2][2])
        counts['nested'] += rule.getparent().tag == 'Items'
        _domain(rule, owner, value, sibling)
        if sibling['kind'] == 'external-code':
            counts['external'] += 1
            counts['entries'] += sibling['domainSize']
    total = len(targets)
    return {'owners': total, 'textConstraintRules': total, 'includedTypeHints': 0,
            'matchingFixedLiterals': total - counts['external'], 'matchingExternalOwners': counts['external'],
            'matchingExternalEntries': counts['entries'], 'repeatedBareOwnerPaths': counts['repeated'],
            'exactNameContexts': counts['exact'], 'missingAncestorNameContexts': total - counts['exact'],
            'namedParentsInSelector': counts['parent'], 'clonedParents': counts['clones'],
            'nestedItemsScopes': counts['nested'], 'annotations': _annotations(oet, opt, elements, targets),
            'applied': False, 'equivalence': 'not-assessed'}


def checked_pair(cid: str, oet_bytes: bytes, opt_bytes: bytes):
    """Authenticate national bytes, identity and languages. Both returned XML trees are private."""
    require(cid in ASSETS, 'Unsupported sibling comparison')
    row, = [r for r in ckm.index()['templates'] if r['cid'] == cid]
    pin = ckm.LOCK['sources'][cid.split('.')[-1] + '.opt']
    require(row['scope'] == 'national' and row['asset'] == str(ASSETS[cid])
            and pin['url'] == row['ckmExport'].replace('/oet?', '/opt?')
            and row['sha256'] == digest(oet_bytes) and pin['sha256'] == digest(opt_bytes),
            'Expected the pinned national asset pair')
    parser = etree.XMLParser(resolve_entities=False, load_dtd=False, no_network=True)
    oet = etree.fromstring(oet_bytes, parser)
    require(not oet.getroottree().docinfo.doctype, 'Unexpected authoring DTD')
    for e in oet.iter():
        require(e.tag.startswith(ckm.NS), 'Unexpected OET namespace')
        e.tag = e.tag.removeprefix(ckm.NS)
    opt = local_xml(opt_bytes)
    language = [i.findtext('value') for i in oet.findall('description/other_details/item')
                if i.findtext('key') == 'original_language']
    root, = oet.findall('definition')
    require(oet.tag == opt.tag == 'template' and row['id'] == oet.findtext('id') == opt.findtext('uid/value')
            and row['root'] == root.get('archetype_id') == opt.findtext('definition/archetype_id/value')
            and row['original'] in ('-', 'nb')
            and language == ([] if row['original'] == '-' else ['ISO_639-1::nb'])
            and opt.findtext('language/code_string') == 'nb',
            'Changed template identity or language evidence')
    return row, pin, oet, opt


def analyse(cid: str, oet_bytes: bytes, opt_bytes: bytes, trace: list[dict]) -> dict:
    """Return only redacted authoring observations for the two affected assets."""
    row, pin, oet, opt = checked_pair(cid, oet_bytes, opt_bytes)
    return {'ckmId': cid, 'asset': ASSETS[cid], 'oetSha256': row['sha256'], 'optSha256': pin['sha256'],
            'oetOriginalLanguagePresent': row['original'] != '-', 'optLanguage': 'nb',
            **_compare(oet, opt, trace, pin['sha256'])}
