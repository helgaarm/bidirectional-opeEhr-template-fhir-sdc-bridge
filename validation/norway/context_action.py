"""Offline ACTION evidence for the verified 900 review only.

Run after the source and envelope pins, review_items.check and owner_context.analyse.
An XML occurrence identifies a constraint. It cannot establish an action or its time.
"""
from collections import Counter

import ckm
from r4_review import walk
from review_items import PLAIN, TYPE, local_xml, objects, refs, require, term


def bounds(interval):
    return {'min': int(interval.findtext('lower')),
            'max': None if interval.findtext('upper_unbounded') == 'true' else int(interval.findtext('upper'))}


def index(root, result):
    """Compare indexed occurrences and preserve attribute, collection and child limits separately."""
    nodes, rows, anchors = {}, {}, {}
    graph = result['canonical']['clinical']['nodes']
    manifest = result['manifest']['nodes']
    for i, (entry, node, row) in enumerate(zip(objects(root), graph, manifest, strict=True), 1):
        obj, pointer, _, parent, _ = entry
        require(row['sourceId'] == node['id'] == f'opt-{i}' and row['pointer'] == pointer
                and node['sourceRefs'][:1] == refs(pointer)
                and row['rmClass'] == node['rmClass'] == obj.findtext('rm_type_name')
                and node['occurrences'] == bounds(obj.find('occurrences')), 'Changed ACTION source occurrence')
        ref = {'id': node['id'], 'pointer': pointer, 'occurrences': dict(node['occurrences']),
               'disposition': row['disposition']}
        if parent is not None:
            attr = obj.getparent()
            require(node['parentId'] == nodes[parent]['id'] and node['attribute'] == attr.findtext('rm_attribute_name')
                    and node['existence'] == bounds(attr.find('existence')), 'Changed ACTION parent or presence')
            ref['existence'] = dict(node['existence'])
            if attr.get(TYPE) == 'C_MULTIPLE_ATTRIBUTE':
                card = attr.find('cardinality')
                limits = dict(bounds(card.find('interval')), ordered=card.findtext('is_ordered') == 'true',
                              unique=card.findtext('is_unique') == 'true')
                require(node['cardinality'] == limits, 'Changed collection limits')
                ref['cardinality'] = limits
            else:
                require(attr.get(TYPE) == 'C_SINGLE_ATTRIBUTE' and 'cardinality' not in node,
                        'Unexpected attribute kind')
        nodes[obj], rows[obj], anchors[obj] = node, row, ref
    return nodes, rows, anchors


def children(owner, role, minimum, multiple=False):
    attr, = (a for a in owner.findall('attributes') if a.findtext('rm_attribute_name') == role)
    kind = 'C_MULTIPLE_ATTRIBUTE' if multiple else 'C_SINGLE_ATTRIBUTE'
    require(attr.get(TYPE) == kind and bounds(attr.find('existence')) == {'min': minimum, 'max': 1},
            'Unexpected ACTION attribute')
    return attr.findall('children')


def transitions(action, nodes, anchors):
    """Keep the two alternatives paired with their own state and optional step."""
    alternatives = children(action, 'ism_transition', 1)
    require(len(alternatives) == 2, 'Expected two alternatives in one transition attribute')
    seen = {'current_state': set(), 'careflow_step': set()}
    trace = []
    for option in alternatives:
        require(nodes[option]['rmClass'] == 'ISM_TRANSITION'
                and nodes[option].get('choiceGroup') == nodes[action]['id'] + '-choice-ism_transition',
                'Unpaired transition')
        row = dict(anchors[option])
        for role, key, required in [('current_state', 'currentState', 1), ('careflow_step', 'optionalStep', 0)]:
            value, = children(option, role, required)
            leaf, = children(value, 'defining_code', 1)
            literal, = leaf.findall('code_list')
            system = leaf.findtext('terminology_id/value')
            code = literal.text
            require(nodes[value]['rmClass'] == 'DV_CODED_TEXT' and leaf.get(TYPE) == 'C_CODE_PHRASE'
                    and nodes[leaf]['rmClass'] == 'CODE_PHRASE' and code
                    and system == ('openehr' if required else 'local')
                    and all(nodes[e]['occurrences'] == {'min': 1, 'max': 1} for e in (option, value, leaf)),
                    'Changed transition domain')
            seen[role].add(code)
            meaning = {'code': code, 'language': 'nb', 'purpose': 'answer', 'status': 'unresolved'}
            detail = dict(anchors[value], definingCode=anchors[leaf],
                          codePointer=anchors[leaf]['pointer'] + '/code_list[1]')
            if required:
                meaning.update(scope='system', system=system)
            else:
                scope = next(p for p in leaf.iterancestors() if p.find('archetype_id') is not None)
                require(scope is action, 'Unexpected step dictionary')
                display, detail['dictionaryPointer'] = term(action, anchors[action]['pointer'], code)
                meaning.update(scope='local', archetypeId=action.findtext('archetype_id/value'), display=display)
            require(nodes[leaf]['semantics']['terms'] == [meaning], 'Changed workflow term or scope')
            row[key] = detail
        trace.append(row)
    require(all(len(domain) == 2 for domain in seen.values()), 'Collapsed transition alternatives')
    return trace


def questions(description, group, nodes, rows, anchors, losses, questionnaire):
    trace = []
    owners = (o for o, r in rows.items() if r['rmClass'] == 'ELEMENT' and r['disposition'] == 'projected')
    answers = (item for item in walk(questionnaire) if item['type'] != 'group')
    for owner, item in zip(owners, answers, strict=True):
        row = rows[owner]
        parents = [p for p in owner.iterancestors() if p in nodes]
        require(description in parents, 'Question outside ACTION description')
        value, = children(owner, 'value', 0)
        kind = nodes[value]['rmClass']
        require(rows[value]['disposition'] == 'projected' and rows[value]['linkId'] == row['linkId'] == item['linkId']
                and item['type'] == PLAIN.get(kind) and item['required'] is False
                and item['repeats'] is (nodes[owner]['occurrences']['max'] is None)
                and not {'initial', 'extension', 'answerOption'}.intersection(item)
                and value.get(TYPE) == 'C_COMPLEX_OBJECT' and not value.findall('attributes')
                and nodes[value]['occurrences'] == {'min': 1, 'max': 1}
                and not {'range', 'values', 'nullPolicy', 'nullFlavours'}.intersection(nodes[value]),
                'Unexpected projected value or range')
        if kind == 'DV_COUNT':
            i = list(nodes).index(value)
            require(losses['COUNT_DOMAIN_NARROWER', nodes[value]['id'], 'canonical', f'/clinical/nodes/{i}'] == 1,
                    'Missing count domain warning')
        trace.append(dict(anchors[owner], value=anchors[value], rmClass=kind, linkId=row['linkId'],
                          ancestorIds=[nodes[p]['id'] for p in reversed(parents)], inRepeatingGroup=group in parents))
    require(Counter(r['rmClass'] for r in trace) == {'DV_TEXT': 8, 'DV_BOOLEAN': 2, 'DV_COUNT': 1},
            'Changed description cohort')
    return trace


def analyse(raw: bytes, result: dict) -> tuple[dict, dict]:
    digest = ckm.digest(raw)
    require(digest == ckm.LOCK['sources']['900.opt']['sha256'] == result['report']['source']['sha256']
            and 'questionnaire' in result, 'Expected the pinned ACTION draft')
    xml = local_xml(raw)
    root = xml.find('definition')
    nodes, rows, anchors = index(root, result)
    action, = children(root, 'content', 0, multiple=True)
    description, = children(action, 'description', 1)
    protocol, = children(action, 'protocol', 0)
    identifier, slot = children(protocol, 'items', 0, multiple=True)
    value, = children(identifier, 'value', 0)
    require([nodes[e]['rmClass'] for e in (root, action, description, protocol, identifier, value, slot)]
            == ['COMPOSITION', 'ACTION', 'ITEM_TREE', 'ITEM_TREE', 'ELEMENT', 'DV_IDENTIFIER', 'CLUSTER']
            and rows[root]['disposition'] == rows[action]['disposition'] == 'projected'
            and nodes[action]['occurrences'] == {'min': 0, 'max': 1}
            and all(nodes[e]['occurrences'] == {'min': 1, 'max': 1} for e in (description, protocol, value))
            and slot.get(TYPE) == 'ARCHETYPE_SLOT'
            and all(nodes[e]['occurrences'] == {'min': 0, 'max': None} for e in (identifier, slot))
            and action.find("attributes[rm_attribute_name='time']") is None
            and xml.find('.//default_value') is None and xml.find('.//assumed_value') is None,
            'Unexpected ACTION context, time or default')
    for obj, row in rows.items():
        if obj not in (root, action) and description not in obj.iterancestors():
            require(row['disposition'] == 'metadata-only' and 'linkId' not in row and 'formId' not in row,
                    'Projected context outside description')
        if 'values' in nodes[obj]:
            require(any(p.findtext('rm_attribute_name') == 'name' for p in obj.iterancestors()),
                    'Unexpected populated value')
    losses = Counter((l['code'], l['sourceId'], l['document'], l['pointer'])
                     for l in result['report']['losses'] if l['required'] is True)
    require(losses['OPT_ACTION_WORKFLOW_REQUIRED', nodes[action]['id'], 'source', rows[action]['pointer']] == 1,
            'Missing ACTION warning')
    options = transitions(action, nodes, anchors)
    group, = (e for e in description.iter('children') if nodes[e]['rmClass'] == 'CLUSTER'
              and rows[e]['disposition'] == 'projected' and nodes[e]['occurrences']['max'] is None)
    items = questions(description, group, nodes, rows, anchors, losses, result['questionnaire'])
    summary = {'actionId': nodes[action]['id'], 'descriptionId': nodes[description]['id'],
               'questions': len(items), 'questionIds': [r['id'] for r in items],
               'transitionIds': [r['id'] for r in options],
               'currentStateIds': [r['currentState']['id'] for r in options],
               'optionalStepIds': [r['optionalStep']['id'] for r in options],
               'timeConstraints': 0, 'protocolId': nodes[protocol]['id'],
               'protocolItemIds': [nodes[e]['id'] for e in (identifier, slot)],
               'repeatingGroupId': nodes[group]['id'],
               'groupedQuestionIds': [r['id'] for r in items if r['inRepeatingGroup']],
               'repeatingQuestionIds': [r['id'] for r in items if r['occurrences']['max'] is None],
               'optionalBooleanIds': [r['id'] for r in items if r['rmClass'] == 'DV_BOOLEAN'],
               'narrowedCountIds': [r['id'] for r in items if r['rmClass'] == 'DV_COUNT']}
    return summary, {'sourceSha256': digest, 'action': anchors[action], 'description': anchors[description],
                     'transitions': options, 'time': {'constraintRefs': [], 'inferred': False},
                     'protocol': dict(anchors[protocol], identifier=anchors[identifier],
                                      value=anchors[value], slot=anchors[slot]),
                     'repeatingGroup': anchors[group], 'questions': items,
                     'selectedTransitions': [], 'appliedDefaults': []}
