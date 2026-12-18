"""Trace withheld sibling constraints in the six pinned, already checked OPT review drafts.

Run review_items.check first. This comparison never populates an answer, creates
a code system or edits a draft. Only the first return value is public metadata.
"""
from collections import Counter
from hashlib import sha256

from review_items import TYPE, local_xml, objects, refs, require, term


def withheld(owner, nodes, rows, warnings):
    """The two observed domains have a mandatory owner and an optional value."""
    value, = owner.findall("attributes[rm_attribute_name='value']/children")
    attr, = value.findall('attributes')
    leaf, = attr.findall('children')
    require(owner.get(TYPE) == value.get(TYPE) == 'C_COMPLEX_OBJECT'
            and value.getparent().get(TYPE) == attr.get(TYPE) == 'C_SINGLE_ATTRIBUTE'
            and owner.find('.//assumed_value') is None and owner.find('.//default_value') is None,
            'Unexpected sibling constraint or default')
    for obj, lower in ((owner, 1), (value, 0), (leaf, 1)):
        row, node = rows[obj], nodes[obj]
        require(row['disposition'] == 'metadata-only' and 'linkId' not in row and 'formId' not in row
                and 'values' not in node
                and obj.getparent().findtext('existence/lower') == str(lower)
                and obj.getparent().findtext('existence/upper') == '1'
                and obj.findtext('occurrences/lower') == obj.findtext('occurrences/upper') == '1'
                and node['existence'] == {'min': lower, 'max': 1}
                and node['occurrences'] == {'min': 1, 'max': 1}, 'Sibling presence or disposition changed')

    op, vp, lp = (rows[e]['pointer'] for e in (owner, value, leaf))
    require(warnings['OPT_UNPROJECTED_ELEMENT_OWNER', nodes[owner]['id'], op] == 1,
            'Missing owner warning')
    dictionary_refs = []
    if nodes[value]['rmClass'] == 'DV_CODED_TEXT':
        kind, reason = 'external-code', 'OPT_EXTERNAL_CODES'
        system = leaf.findtext('terminology_id/value')
        codes = [v.text for v in leaf.findall('code_list')]
        require(attr.findtext('rm_attribute_name') == 'defining_code' and leaf.get(TYPE) == 'C_CODE_PHRASE'
                and nodes[leaf]['rmClass'] == 'CODE_PHRASE' and system and system != 'local'
                and codes and all(codes) and len(codes) == len(set(codes))
                and all(':' not in part for part in [system, *codes])
                and nodes[leaf]['semantics']['terms'] == [
                    {'purpose': 'answer', 'scope': 'system', 'system': system, 'code': code,
                     'language': 'nb', 'status': 'unresolved'} for code in codes], 'External domain changed')
        domain = [f'{lp}/code_list[{i}]' for i in range(1, len(codes) + 1)]
        require(all(warnings[reason, nodes[leaf]['id'], p] == 1 for p in domain),
                'Missing external code warning')
        pointers = [lp + '/terminology_id/value', *domain]
        # These OPTs key modeller text by the complete pair in the nearest archetype.
        # A dictionary entry supplies neither a FHIR URI nor a validated translation.
        scope = next((e for e in owner.iterancestors() if e.find('archetype_id') is not None), None)
        require(scope in rows, 'Missing external term scope')
        for code in codes:
            _, pointer = term(scope, rows[scope]['pointer'], f'{system}::{code}')
            dictionary_refs.extend(refs(pointer))
    else:
        kind, reason = 'fixed-text', 'OPT_VALUE_CONSTRAINT'
        item, = leaf.findall('item')
        literal, = item
        require(nodes[value]['rmClass'] == 'DV_TEXT' and attr.findtext('rm_attribute_name') == 'value'
                and nodes[leaf]['rmClass'] == 'STRING' and leaf.get(TYPE) == 'C_PRIMITIVE_OBJECT'
                and item.get(TYPE) == 'C_STRING' and literal.tag == 'list' and literal.text
                and warnings[reason, nodes[value]['id'], vp] == 1, 'Unexpected text domain')
        pointers = domain = [lp + '/item/list[1]']
    return {'ownerId': nodes[owner]['id'], 'ownerPointer': op, 'valueId': nodes[value]['id'],
            'valuePointer': vp, 'optionalValue': True, 'kind': kind, 'domainSize': len(domain),
            'sourceRefs': [refs(p)[0] for p in pointers], 'dictionaryRefs': dictionary_refs,
            'reason': reason, 'applied': False}


def analyse(raw: bytes, result: dict) -> tuple[dict, list[dict]]:
    """Join by the containing XML attribute occurrence, never by an RM path or a label."""
    digest = sha256(raw).hexdigest()
    require('questionnaire' in result and result['report']['source']['sha256'] == digest,
            'Expected a checked draft for this source')
    xml = local_xml(raw)
    rows, nodes = {}, {}
    source = objects(xml.find('definition'))
    for i, (entry, node, row) in enumerate(zip(source, result['canonical']['clinical']['nodes'],
                                              result['manifest']['nodes'], strict=True), 1):
        obj, pointer, _, parent, _ = entry
        require(row['sourceId'] == node['id'] == f'opt-{i}' and row['pointer'] == pointer
                and node['sourceRefs'][:1] == refs(pointer)
                and row['rmClass'] == node['rmClass'] == obj.findtext('rm_type_name')
                and (parent is None or node['parentId'] == nodes[parent]['id']), 'Source occurrence changed')
        rows[obj], nodes[obj] = row, node
    # Owner diagnostics point to the canonical array. Domain diagnostics point to XML.
    canonical = {(r['sourceId'], f'/clinical/nodes/{i}'): r['pointer'] for i, r in enumerate(rows.values())}
    warnings = Counter()
    for loss in result['report']['losses']:
        code, key, pointer = loss['code'], loss['sourceId'], loss['pointer']
        if code in ('OPT_OMITTED_SIBLING_OWNER', 'OPT_UNPROJECTED_ELEMENT_OWNER'):
            require(loss['document'] == 'canonical' and (key, pointer) in canonical, 'Wrong owner reference')
            pointer = canonical[key, pointer]
        elif code in ('OPT_EXTERNAL_CODES', 'OPT_VALUE_CONSTRAINT'):
            require(loss['document'] == 'source', 'Wrong constraint reference')
        else:
            continue
        require(loss['required'] is True, 'Weakened review warning')
        warnings[code, key, pointer] += 1
    questions = [e for e, r in rows.items() if r['rmClass'] == 'ELEMENT' and r['disposition'] == 'projected']
    trace, owners = [], {}
    for question in questions:
        row = rows[question]
        pointer, key = row['pointer'], row['sourceId']
        link = 'oe-' + sha256(f'opt-review|{digest}|{pointer}'.encode()).hexdigest()[:32]
        attr = question.getparent()
        require(attr.get(TYPE) == 'C_MULTIPLE_ATTRIBUTE' and attr.findtext('rm_attribute_name') == 'items'
                and row['linkId'] == link, 'Unexpected question occurrence')
        siblings = []
        for obj in attr.findall('children'):
            if (nodes[obj]['rmClass'] == 'ELEMENT' and rows[obj]['disposition'] == 'metadata-only'
                    and attr.findtext('existence/lower') == '1' and int(obj.findtext('occurrences/lower')) > 0):
                if obj not in owners:
                    owners[obj] = withheld(obj, nodes, rows, warnings)
                siblings.append(owners[obj])
        if siblings:
            trace.append({'questionId': key, 'questionPointer': pointer, 'linkId': link, 'siblings': siblings})
    code = 'OPT_OMITTED_SIBLING_OWNER'
    require(Counter((r['questionId'], r['questionPointer']) for r in trace)
            == Counter({(k, p): n for (c, k, p), n in warnings.items() if c == code}),
            'Omitted sibling warnings do not match XML occurrences')
    return {'questions': len(questions), 'affectedQuestions': len(trace), 'omittedOwners': len(owners),
            'optionalValues': sum(v['optionalValue'] for v in owners.values()),
            'ownerKinds': dict(Counter(v['kind'] for v in owners.values())),
            'affectedSourceIds': [r['questionId'] for r in trace]}, trace
