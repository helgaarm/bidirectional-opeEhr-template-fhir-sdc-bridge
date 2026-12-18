"""Occurrence-local review evidence for two XML-checked OPT envelopes. No inference."""
from collections import Counter

from review_items import GROUPS, TYPE, fixed_name, local_xml, objects, refs, term
from terms import require


def interval(element):
    upper = None if element.findtext('upper_unbounded') == 'true' else int(element.findtext('upper'))
    return {'min': int(element.findtext('lower')), 'max': upper}


def presence(owner, node, values):
    """Collection existence, cardinality, owner occurrence and value presence are independent."""
    items = owner.getparent()
    cardinality, = items.findall('cardinality')
    value, = owner.findall("attributes[rm_attribute_name='value']")
    limits = dict(interval(cardinality.find('interval')), ordered=cardinality.findtext('is_ordered') == 'true',
                  unique=cardinality.findtext('is_unique') == 'true')
    require(items.get(TYPE) == 'C_MULTIPLE_ATTRIBUTE' and items.findtext('rm_attribute_name') == 'items'
            and node['cardinality'] == limits and node['occurrences'] == interval(owner.find('occurrences'))
            and node['existence'] == interval(items.find('existence'))
            and value.get(TYPE) == 'C_SINGLE_ATTRIBUTE' and values == value.findall('children') and values
            and interval(value.find('existence')) == {'min': 0, 'max': 1}
            and all(interval(v.find('occurrences')) == {'min': 1, 'max': 1} for v in values),
            'Unexpected collection, owner or value constraints')
    return {'itemsExistence': node['existence'], 'itemsCardinality': limits,
            'occurrences': node['occurrences'], 'valueExistence': interval(value.find('existence'))}


def domain(values, scope, pointers):
    """Resolve only literal restrictions from the inspected sources. Keep spelling private."""
    kinds = [v.findtext('rm_type_name') for v in values]
    facts = {'types': kinds, 'valuePointers': [pointers[v] for v in values]}
    if kinds == ['DV_CODED_TEXT']:
        attr, = values[0].findall('attributes')
        leaf, = attr.findall('children')
        system = leaf.findtext('terminology_id/value')
        codes = [x.text for x in leaf.findall('code_list')]
        require(attr.findtext('rm_attribute_name') == 'defining_code' and leaf.get(TYPE) == 'C_CODE_PHRASE'
                and system and system != 'local' and all(codes) and 1 <= len(set(codes)) == len(codes) <= 2,
                'Unexpected code restriction')
        options = []
        for i, code in enumerate(codes, 1):
            display, pointer = term(scope, pointers[scope], f'{system}::{code}')
            options.append({'system': system, 'code': code, 'display': display, 'textPointer': pointer,
                            'systemPointer': pointers[leaf] + '/terminology_id/value',
                            'codePointer': f'{pointers[leaf]}/code_list[{i}]', 'verification': 'unresolved'})
        return dict(facts, kind='external-code', options=options)
    if kinds == ['DV_TEXT']:
        attr, = values[0].findall('attributes')
        leaf, = attr.findall('children')
        item, = leaf.findall('item')
        literal, = item
        require(attr.findtext('rm_attribute_name') == 'value' and leaf.get(TYPE) == 'C_PRIMITIVE_OBJECT'
                and item.get(TYPE) == 'C_STRING' and literal.tag == 'list' and literal.text.strip(),
                'Unexpected text restriction')
        return dict(facts, kind='fixed-text', literal=literal.text, literalPointer=pointers[leaf] + '/item/list[1]')
    require(kinds in (['DV_DATE_TIME'], ['DV_DURATION'], ['DV_ORDINAL'], ['DV_TEXT', 'DV_IDENTIFIER'],
                      ['DV_IDENTIFIER']), 'Unknown withheld value type')
    return dict(facts, kind='type-only')


def classify(owner, question_ids):
    """Use XML identity. Never join by bare RM path, name, code or ordinal across templates."""
    attr = owner.getparent()
    adjacent = [key for question, key in question_ids.items() if question.getparent() is attr]
    if adjacent and int(owner.findtext('occurrences/lower')) > 0 and attr.findtext('existence/lower') == '1':
        require(len(adjacent) == 1, 'Reassess sibling multiplicity')
        return 'requiredSibling', adjacent
    related = [key for question, key in question_ids.items() if attr in question.iterancestors()]
    return ('sharedCollection', related) if related else ('separateBranch', [])


def reconcile(record, sibling):
    """The previous trace and our fresh walk must identify the very same source restrictions."""
    part = record['domain']
    ref = part.get('options')
    paths = ([ref[0]['systemPointer']] + [r['codePointer'] for r in ref] if ref else [part['literalPointer']])
    dictionary = [o['textPointer'] for o in ref or []]
    require(sibling['ownerId'] == record['ownerId'] and sibling['ownerPointer'] == record['ownerPointer']
            and part['valuePointers'] == [sibling['valuePointer']] and sibling['kind'] == part['kind']
            and sibling['sourceRefs'] == [refs(p)[0] for p in paths]
            and sibling['dictionaryRefs'] == [refs(p)[0] for p in dictionary]
            and sibling['domainSize'] == len(ref or [None])
            and sibling['optionalValue'] is True and sibling['applied'] is False,
            'Previous sibling trace disagrees')


def analyse(raw, result, siblings):
    """Requires review_items.check and owner_context.analyse on the pinned review."""
    xml = local_xml(raw)
    require(not any(xml.find('.//' + tag) is not None for tag in (
        'assumed_value', 'default_value', "attributes[rm_attribute_name='null_flavour']")),
        'Review new default or null constraints')
    entries = list(objects(xml.find('definition')))
    pointers = {e: p for e, p, *_ in entries}
    nodes = dict(zip(pointers, result['canonical']['clinical']['nodes'], strict=True))
    rows = dict(zip(pointers, result['manifest']['nodes'], strict=True))
    require(all(n['id'] == rows[e]['sourceId'] and pointers[e] == rows[e]['pointer']
                for e, n in nodes.items()), 'Changed source index')
    groups = {e: n['id'] for e, n in nodes.items()
              if n['rmClass'] in GROUPS and rows[e]['disposition'] == 'projected'}
    elements = {e: n['id'] for e, n in nodes.items() if n['rmClass'] == 'ELEMENT'}
    questions = {e: key for e, key in elements.items() if rows[e]['disposition'] == 'projected'}
    direct = {r['questionId']: r for r in siblings}
    require(len(direct) == len(siblings), 'Duplicate sibling trace')
    records = []
    question_rows = {}
    for owner, key in elements.items():
        node = nodes[owner]
        values = owner.findall("attributes[rm_attribute_name='value']/children")
        details = presence(owner, node, values)
        ancestors = [e for e in owner.iterancestors() if e in nodes]
        anchor = next(e for e in ancestors if e in groups)
        if owner in questions:
            question_rows[key] = {'questionId': key, 'questionPointer': pointers[owner],
                                  'linkId': rows[owner]['linkId'], 'groupId': groups[anchor],
                                  'groupPath': [groups[e] for e in reversed(ancestors) if e in groups],
                                  **details}
            continue
        require(rows[owner]['disposition'] == 'metadata-only' and 'linkId' not in rows[owner]
                and all(rows[v]['disposition'] == 'metadata-only' for v in values), 'Unexpected mapping')
        scope = next(e for e in ancestors if e.find('archetype_id') is not None)
        original = term(scope, pointers[scope], owner.findtext('node_id'))
        require(node['labels'] == [{'language': 'nb', 'text': original[0], 'sourceRefs': refs(original[1])}],
                'Unexpected dictionary label')
        label = (fixed_name(owner, pointers, nodes)
                 if owner.find("attributes[rm_attribute_name='name']") is not None else original)
        role, affected = classify(owner, questions)
        record = {'ownerId': key, 'ownerPointer': pointers[owner], 'scopeId': nodes[scope]['id'],
                  'groupId': groups[anchor], 'groupLink': rows[anchor]['linkId'],
                  'parentId': node['parentId'], 'role': role, 'relatedQuestions': affected,
                  'sourceAncestors': [nodes[e]['id'] for e in reversed(ancestors)],
                  'dictionaryLabel': original[0], 'dictionaryPointer': original[1],
                  'label': label[0], 'labelPointer': label[1], 'applied': False, **details,
                  'domain': domain(values, scope, pointers)}
        if role == 'requiredSibling':
            match = direct.pop(affected[0])
            sibling, = match['siblings']
            reconcile(record, sibling)
            record['beforeLink'] = match['linkId']
        records.append(record)
    require(not direct, 'Unaccounted prior warning')
    for key, q in question_rows.items():
        q['siblingIds'] = [r['ownerId'] for r in records if r['role'] == 'requiredSibling'
                           and key in r['relatedQuestions']]
        q['sharedCollectionIds'] = [r['ownerId'] for r in records if r['role'] == 'sharedCollection'
                                   and key in r['relatedQuestions']]
    codes = [(c['system'], c['code']) for r in records for c in r['domain'].get('options', [])]
    summary = {'elements': len(elements), 'optionalValueAttributes': len(elements), 'questions': len(questions),
               'withheldElements': len(records), 'roles': dict(Counter(r['role'] for r in records)),
               'domains': dict(Counter(r['domain']['kind'] for r in records)),
               'questionsWithSharedCollection': sum(bool(q['sharedCollectionIds']) for q in question_rows.values()),
               'externalEntries': len(codes), 'distinctExternalPairs': len(set(codes)),
               'repeatedExternalPairs': sum(n > 1 for n in Counter(codes).values()),
               'ownerIdsByGroup': {key: [r['ownerId'] for r in records if r['groupId'] == key]
                                   for key in dict.fromkeys(r['groupId'] for r in records)},
               'unresolvedSlots': sum(x['code'] == 'OPT_UNRESOLVED_SLOT' for x in result['report']['losses'])}
    return summary, {'questions': list(question_rows.values()), 'elements': records}
