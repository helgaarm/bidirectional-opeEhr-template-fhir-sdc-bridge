"""Compare literal evidence in one pinned OET and OPT. The OET failed the XSD.

No expression evaluation, slot resolution, default application or conversion.
Only indexed pointers and redacted observations leave this check.
"""
from decimal import Decimal, localcontext
from pathlib import Path
import re
from xml.etree import ElementTree as ET

import ckm
from terms import digest, require


CID = '1078.60.678'
TYPE = '{http://www.w3.org/2001/XMLSchema-instance}type'
SLOT = re.compile(r'((?:/[a-z_]+\[[a-z0-9]+\])*/[a-z_]+)\[[a-z0-9]+\]')
RULE = re.compile(r"(?:(/[a-z_]+\[[a-z0-9]+) and name/value='([^']+)'\])?/[a-z_]+\[[a-z0-9]+\]")


def _scope(node):
    key = node.get('archetype_id')
    require(key and re.fullmatch(r'[A-Za-z0-9_.-]+', key), 'Unexpected archetype scope')
    if 'name' in node.attrib:
        name = node.get('name')
        require(name and "'" not in name, 'Unexpected fixed name')
        key += f" and name/value='{name}'"
    return '[' + key + ']'


def _locations(root):
    """Spell the observed differential literally, replacing the final Items slot key
    with the declared archetype. Check the local named sibling and clone order.
    """
    for i, content in enumerate(root.findall('Content'), 1):
        role = content.get('path', '')
        require(re.fullmatch('/[a-z_]+', role), 'Unexpected Content scope')
        for j, item in enumerate(content.findall('Items'), 1):
            rules = item.findall('Rule')
            named = [r for r in rules if 'name' in r.attrib]
            if named:
                require(len({r.get('name') for r in named}) == len(named)
                        and len({r.get('path') for r in named}) == 1
                        and [r.get('clone') for r in named] == [None] + ['true'] * (len(named) - 1),
                        'Ambiguous named rule or clone')
            for k, rule in enumerate(rules, 1):
                if 'default' not in rule.attrib:
                    continue
                slot = SLOT.fullmatch(item.get('path', ''))
                step = RULE.fullmatch(rule.get('path', ''))
                require(slot and step, 'Unexpected default scope')
                path = _scope(root) + role + _scope(content) + slot[1] + _scope(item) + step[0]
                pointer = f'/template/definition/Content[{i}]/Items[{j}]/Rule[{k}]/@default'
                facts = {'oetPointer': pointer, 'fixedNameTests': path.count(" and name/value='")}
                if step[2] is not None:
                    owner, = [r for r in named if r.get('path') == step[1] + ']' and r.get('name') == step[2]]
                    index = rules.index(owner) + 1
                    require(index < k, 'Unexpected named rule order')
                    facts.update(nameRuleIndex=index, clone=owner.get('clone') == 'true')
                yield path, rule, facts


def _compare(rule, child):
    """Compare literal evidence. A conditional decimal-comma check cannot select a locale."""
    default, = child.findall('default_value')
    rm = default.get(TYPE)
    require(rm == child.findtext('rm_type_name') and rm in ('DV_DATE_TIME', 'DV_PROPORTION', 'DV_QUANTITY'),
            'Unexpected default type')
    hints = rule.findall('constraint/includedTypes')
    require(len(hints) == (rm != 'DV_DATE_TIME') and
            (not hints or hints[0].text == rm.removeprefix('DV_').title()), 'Unexpected OET type hint')
    facts = {'rmClass': rm, 'includedTypePresent': bool(hints)}
    literal = rule.attrib['default']
    if rm == 'DV_DATE_TIME':
        return dict(facts, lexicalMatch=literal == default.findtext('value'))
    facts['optPrecisionPresent'] = default.find('precision') is not None
    if rm == 'DV_QUANTITY':
        token, unit = literal.split(' ')
        number = default.findtext('magnitude')
        facts['unitLexicalMatch'] = unit == default.findtext('units')
    else:
        require(literal.endswith('%') and default.findtext('type') and default.findtext('denominator'),
                'Unexpected proportion notation')
        token, number = literal[:-1], default.findtext('numerator')
        facts['numeratorOnly'] = True
    require(number and max(len(token), len(number)) <= 24 and re.fullmatch(r'[0-9]+(?:[.,][0-9]+)?', token)
            and re.fullmatch(r'[0-9]+(?:\.[0-9]+)?', number),
            'Unexpected numeric token')
    if ',' in token:
        with localcontext() as context:
            context.prec = 26
            hypothetical = Decimal(token.replace(',', '.'))
            facts.update(digitsAfterComma=len(token.partition(',')[2]),
                         matchesWithoutComma=token.replace(',', '') == number,
                         tenfoldIfDecimalComma=hypothetical != 0 and Decimal(number) == 10 * hypothetical)
    return dict(facts, lexicalMatch=token == number)


def _crosscheck(root, opt):
    by_path = {}
    for index, attr in enumerate(opt.findall('constraints/attributes'), 1):
        path, = attr.findall('differential_path')
        child, = attr.findall('children')
        require(attr.findtext('rm_attribute_name') == 'value' and path.text not in by_path,
                'Duplicate or changed differential')
        by_path[path.text] = index, child
    rows = []
    for path, rule, facts in _locations(root):
        require(path in by_path, 'Missing or reused differential')
        index, child = by_path.pop(path)
        pointer = f'/template/constraints/attributes[{index}]/children[1]/default_value'
        rows.append(dict(facts, attributeIndex=index, optPointer=pointer, **_compare(rule, child)))
    require(not by_path and len(rows) == sum('default' in e.attrib for e in root.iter())
            == len(opt.findall('.//default_value')), 'Incomplete default comparison')
    return rows


def analyse(archive: Path, raw: bytes) -> dict:
    """Require the exact national mirror member and original OPT bytes before parsing either."""
    pin = ckm.LOCK['sources']['678.opt']
    row, = [r for r in ckm.index()['templates'] if r['cid'] == CID]
    require(row['scope'] == 'national' and row['asset'] == '2' and row['original'] == '-'
            and pin['url'] == row['ckmExport'].replace('/oet?', '/opt?') and digest(raw) == pin['sha256'],
            'Expected the pinned chemistry asset')
    data, = [b for k, b in ckm.members(archive)
             if k.parts[1] == 'local' and k.suffix == '.oet' and digest(b) == row['sha256']]
    text = data.decode('utf-8-sig')
    require('<!DOCTYPE' not in text and '<!ENTITY' not in text, 'Forbidden XML declaration')
    oet, opt = ET.fromstring(text), ckm.operational(raw)
    for tree, namespace in ((oet, ckm.NS), (opt, '{http://schemas.openehr.org/v1}')):
        for e in tree.iter():
            require(e.tag.startswith(namespace), 'Unexpected namespace')
            e.tag = e.tag.removeprefix(namespace)
    root, = oet.findall('definition')
    require(oet.tag == 'template' and row['id'] == oet.findtext('id') == opt.findtext('uid/value')
            and row['root'] == root.get('archetype_id') == opt.findtext('definition/archetype_id/value')
            and not any(k.text == 'original_language' for k in oet.findall('description/other_details/item/key')),
            'Asset identity or language evidence changed')
    rows = _crosscheck(root, opt)
    blocked = [r['attributeIndex'] for r in rows if not r['lexicalMatch'] or not r.get('unitLexicalMatch', True)]
    return {'ckmId': CID, 'asset': 2, 'oetSha256': digest(data), 'optSha256': digest(raw),
            'oetOriginalLanguagePresent': False, 'optLanguage': 'nb',
            'contentBlocks': len(root.findall('Content')), 'cloneRules': len(root.findall('.//Rule[@clone]')),
            'includedTypes': len(root.findall('.//includedTypes')), 'defaults': rows,
            'blockingDifferences': blocked, 'defaultsApplied': 0, 'equivalence': 'not-assessed'}
