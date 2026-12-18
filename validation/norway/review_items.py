"""Independently check the review projections of the seven pinned Norwegian OPTs.

This is a snapshot test. Reconstruct the expected items from XML in source order,
without using the converter's exclusions, labels or selected bindings as an oracle.
Keep model content private. Only aggregate counts leave the check.
"""
from collections import Counter
from hashlib import sha256
import json
import re

from lxml import etree


TYPE = '{http://www.w3.org/2001/XMLSchema-instance}type'
NS = 'http://schemas.openehr.org/v1'
PLAIN = {'DV_TEXT': 'text', 'DV_BOOLEAN': 'boolean', 'DV_COUNT': 'integer'}
GROUPS = {'COMPOSITION', 'ACTION', 'EVALUATION', 'OBSERVATION', 'EVENT', 'CLUSTER'}


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def refs(pointer):
    return [{'sourceId': 'source', 'syntax': 'xml-path', 'pointer': pointer}]


def objects(node, pointer='/template/definition', path='/', parent=None, order=0):
    """Derive both the indexed XML pointer and the possibly nonunique RM path."""
    yield node, pointer, path, parent, order
    index = 0
    for i, attr in enumerate(node.findall('attributes'), 1):
        for j, child in enumerate(attr.findall('children'), 1):
            key = child.findtext('archetype_id/value') or child.findtext('node_id')
            part = attr.findtext('rm_attribute_name') + (f'[{key}]' if key else '')
            location = f'{pointer}/attributes[{i}]/children[{j}]'
            yield from objects(child, location, path.rstrip('/') + '/' + part, node, index)
            index += 1


def term(scope, pointer, code):
    definition, = (t for t in scope.findall('term_definitions') if t.get('code') == code)
    label, = definition.findall("items[@id='text']")
    i = scope.findall('term_definitions').index(definition) + 1
    j = definition.findall('items').index(label) + 1
    require(label.text and label.text.strip(), 'Empty dictionary label')
    return label.text, f'{pointer}/term_definitions[{i}]/items[{j}]'


def fixed_name(owner, pointers, nodes):
    name, = owner.findall("attributes[rm_attribute_name='name']/children")
    value, = name.findall("attributes[rm_attribute_name='value']/children")
    for obj, rm, kind in ((name, 'DV_TEXT', 'C_COMPLEX_OBJECT'), (value, 'STRING', 'C_PRIMITIVE_OBJECT')):
        attr = obj.getparent()
        require(obj.get(TYPE) == kind and obj.findtext('rm_type_name') == rm
                and attr.get(TYPE) == 'C_SINGLE_ATTRIBUTE'
                and all(obj.findtext('occurrences/' + k) == attr.findtext('existence/' + k) == '1'
                        for k in ('lower', 'upper')), 'Unexpected name constraint')
    primitive, = value.findall('item')
    literal, = primitive
    require(primitive.get(TYPE) == 'C_STRING' and literal.tag == 'list', 'Unexpected name literal')
    pointer = pointers[value] + '/item/list[1]'
    require(nodes[value].get('values') == [{'type': 'STRING', 'purpose': 'fixed',
                                           'lexical': literal.text, 'sourceRefs': refs(pointer)}],
            'Name literal or source reference changed')
    return literal.text, pointer


def check_owner_refs(owner, scope, pointers, node):
    """Check the extra references on nodes with versioned terminology bindings."""
    expected = refs(pointers[owner])
    mappings = []
    for i, group in enumerate(scope.findall('term_bindings'), 1):
        for j, binding in enumerate(group.findall('items'), 1):
            if binding.get('code') != owner.findtext('node_id'):
                continue
            expected.extend(refs(f'{pointers[scope]}/term_bindings[{i}]/items[{j}]'))
            system = group.get('terminology')
            identifier = binding.findtext('value/terminology_id/value')
            version = identifier.removeprefix(system + '(').removesuffix(')')
            require(len(version) == 4 and version.isdigit() and identifier == f'{system}({version})',
                    'Review binding version')
            mappings.append({'scope': 'system', 'system': system, 'version': version,
                             'code': binding.findtext('value/code_string'), 'language': 'nb',
                             'purpose': 'mapping', 'status': 'unresolved', 'equivalence': 'unknown'})
    require(node['sourceRefs'] == expected
            and [t for t in node['semantics']['terms'] if t['purpose'] == 'mapping'] == mappings,
            'Binding scope or source reference changed')


def answers(root):
    """Only the exact question shapes encountered in the pinned definitions."""
    if root.getparent().find('constraints') is not None:
        return {}
    selected = {}
    for owner in root.iter('children'):
        if owner.findtext('rm_type_name') != 'ELEMENT':
            continue
        values = owner.findall("attributes[rm_attribute_name='value']/children")
        if len(values) != 1:
            continue
        value, = values
        rm = value.findtext('rm_type_name')
        if rm in PLAIN and value.get(TYPE) == 'C_COMPLEX_OBJECT' and not value.findall('attributes'):
            selected[owner] = (PLAIN[rm], [owner, value])
        elif rm == 'DV_QUANTITY' and value.get(TYPE) == 'C_DV_QUANTITY' and value.findall('list'):
            selected[owner] = ('quantity', [owner, value])
        elif rm == 'DV_CODED_TEXT':
            codes, = value.findall("attributes[rm_attribute_name='defining_code']/children")
            if codes.get(TYPE) == 'C_CODE_PHRASE' and codes.findtext('terminology_id/value') == 'local':
                selected[owner] = ('choice', [owner, value, codes])
        if owner in selected:
            require(value.getparent().findtext('existence/lower') == '0'
                    and value.getparent().findtext('existence/upper') == '1'
                    and value.find('assumed_value') is None, 'Review optional value')
            for ancestor in owner.iterancestors():
                if ancestor.tag in ('definition', 'children'):
                    rm = ancestor.findtext('rm_type_name')
                    if rm in GROUPS:
                        selected[ancestor] = ('group', [ancestor])
                    else:
                        require(rm in ('HISTORY', 'ITEM_TREE') and ancestor.getparent().findtext(
                            'rm_attribute_name') in ('data', 'description'), 'Unexpected ancestor')
    return selected


def check_options(codes, scope, pointer, node, form):
    """A code string can occur in several archetypes with different displays."""
    local = [code.text for code in codes.findall('code_list')]
    require(local and len(local) == len(set(local)) and codes.find('assumed_value') is None,
            'Expected closed options')
    terms = [{'purpose': 'answer', 'scope': 'local', 'archetypeId': scope.findtext('archetype_id/value'),
              'code': code, 'language': 'nb', 'display': term(scope, pointer, code)[0], 'status': 'unresolved'}
             for code in local]
    require(node['semantics']['terms'] == form['options'] == terms, 'Scoped options changed')
    return [{'valueCoding': {'code': t['code'], 'display': t['display']}} for t in terms]


def check_quantity(value, node):
    units = []
    for unit in value.findall('list'):
        magnitude = unit.find('magnitude')
        bounds = {key: {'value': magnitude.findtext(end),
                        'inclusive': magnitude.findtext(end + '_included') == 'true'}
                  for key, end in [('min', 'lower'), ('max', 'upper')]}
        expected = {'symbol': unit.findtext('units'), 'range': bounds}
        if unit.find('precision') is not None:
            expected['precision'] = {'min': int(unit.findtext('precision/lower')),
                                     'max': int(unit.findtext('precision/upper'))}
        units.append(expected)
    require(node['quantity']['units'] == units, 'Quantity domain changed')
    return len(units)


def check_losses(losses, nodes, names, selected):
    paths = Counter(nodes[e]['path'] for e in selected if nodes[e]['rmClass'] == 'CLUSTER')
    owners = {e for e in nodes if nodes[e]['rmClass'] == 'ELEMENT'
              and int(e.findtext('occurrences/lower')) > 0}
    missing = {e.getparent() for e in owners.difference(selected)
               if e.getparent().findtext('existence/lower') == '1'}
    warnings = {
        'OPT_FIXED_NAME_FOR_REVIEW': names,
        'OPT_ACTION_WORKFLOW_REQUIRED': [e for e in selected if nodes[e]['rmClass'] == 'ACTION'],
        'OPT_AMBIGUOUS_PATH_REVIEW_ONLY': [e for e in selected if paths[nodes[e]['path']] > 1],
        'OPT_UNPROJECTED_ELEMENT_OWNER': owners.difference(selected),
        'OPT_OMITTED_SIBLING_OWNER': [e for e in selected if nodes[e]['rmClass'] == 'ELEMENT'
                                      and e.getparent() in missing],
        'REQUIRED_OWNER_OPTIONAL_VALUE': [e for e in owners.intersection(selected)
                                          if e.getparent().findtext('existence/lower') == '1'],
    }
    for code, expected in warnings.items():
        require(Counter(l['sourceId'] for l in losses if l['code'] == code and l['required'] is True)
                == Counter(nodes[e]['id'] for e in expected), 'Review warnings changed')


STEP = re.compile(r"/([a-z_]+)\[([A-Za-z0-9_.-]+)(?: and name/value='([^']+)')?\]")


def differential_trace(xml, nodes, names):
    """Count literal matches on this snapshot only. No XPath evaluation or default application."""
    root = xml.find('definition')
    prefix = '[' + root.findtext('archetype_id/value') + ']'
    trace = []
    for index, attr in enumerate(xml.findall('constraints/attributes'), 1):
        path = attr.findtext('differential_path')
        require(path.startswith(prefix) and len(path) <= 2048 and attr.findtext('rm_attribute_name') == 'value',
                'Unexpected differential scope')
        offset = len(prefix)
        bare = matched = {root}
        predicates = 0
        while offset < len(path):
            step = STEP.match(path, offset)
            require(step is not None, 'Unsupported selector')
            offset = step.end()
            role, key, label = step.groups()
            predicates += label is not None
            pairs = [(owner, child) for owner in bare for a in owner.findall('attributes')
                     if a.findtext('rm_attribute_name') == role for child in a.findall('children')
                     if (child.findtext('archetype_id/value') or child.findtext('node_id')) == key]
            bare = {child for _, child in pairs}
            matched = {child for parent, child in pairs if parent in matched
                       and (label is None or child in names and names[child][0] == label)}
        require(len(matched) == 1 and predicates > 0, 'Differential needs a new review')
        owner, = matched
        target, = owner.findall("attributes[rm_attribute_name='value']/children")
        default, = attr.findall('children/default_value')
        require(nodes[owner]['rmClass'] == 'ELEMENT' and nodes[target]['rmClass'] == default.get(TYPE)
                == attr.findtext('children/rm_type_name'), 'Default type mismatch')
        trace.append({'attributeIndex': index, 'unqualifiedMatches': len(bare), 'fixedNameTests': predicates,
                      'candidateOwner': nodes[owner]['id'], 'candidateValue': nodes[target]['id'],
                      'rmClass': nodes[target]['rmClass'], 'applied': False})
        if nodes[target]['rmClass'] == 'DV_QUANTITY':
            trace[-1]['allowedUnitCount'] = len(target.findall('list'))
    return trace


def local_xml(raw: bytes):
    """Strip only the verified OPT element namespace from a pinned source."""
    xml = etree.fromstring(raw, etree.XMLParser(resolve_entities=False, load_dtd=False, no_network=True))
    require(not xml.getroottree().docinfo.doctype, 'Unexpected DTD')
    for element in xml.iter():
        require(etree.QName(element).namespace == NS, 'Unexpected OPT namespace')
        element.tag = etree.QName(element).localname
    return xml


def check(raw: bytes, result: dict) -> dict:
    """Check an already pinned, schema-validated source and its review envelope."""
    xml = local_xml(raw)
    root = xml.find('definition')
    digest = sha256(raw).hexdigest()
    model = result['canonical']
    require(result['evidence'] == [{'sourceId': 'source', 'sha256': digest, 'utf8': raw.decode()}]
            and model['sources'][0]['sha256'] == result['report']['source']['sha256'] == digest
            and xml.findtext('language/code_string') == 'nb', 'Source evidence changed')
    nodes, pointers, rows = {}, {}, {}
    for i, (obj, node, row) in enumerate(zip(objects(root), model['clinical']['nodes'],
                                             result['manifest']['nodes'], strict=True), 1):
        element, pointer, path, parent, order = obj
        require(node['id'] == row['sourceId'] == f'opt-{i}' and node['order'] == order
                and node['rmClass'] == row['rmClass'] == element.findtext('rm_type_name')
                and node.get('nodeId', '') == element.findtext('node_id')
                and node.get('archetypeId') == element.findtext('archetype_id/value')
                and node['sourceRefs'][:1] == refs(pointer) and row['pointer'] == pointer
                and node['path'] == row['path'] == path, 'Source index changed')
        if parent is not None:
            require(node['parentId'] == nodes[parent]['id']
                    and node['attribute'] == element.getparent().findtext('rm_attribute_name'),
                    'Clinical hierarchy changed')
        nodes[element], pointers[element], rows[element] = node, pointer, row

    names = {e: fixed_name(e, pointers, nodes) for e in nodes
             if e.find("attributes[rm_attribute_name='name']") is not None}
    selected = answers(root)
    check_losses(result['report']['losses'], nodes, names, selected)
    owners = [e for e in nodes if e in selected]
    bound = {e for _, parts in selected.values() for e in parts}
    for element, row in rows.items():
        require(row['disposition'] == ('projected' if element in bound else 'metadata-only')
                and ('linkId' in row) == (element in bound), 'Unexpected projection')
    if len(nodes) == 291 and root.findtext('archetype_id/value') == 'openEHR-EHR-COMPOSITION.encounter.v1':
        choices = [nodes[e]['id'] for e in owners if selected[e][0] == 'choice']
        require(len(names) == 42 and len(choices) == 18 and 'opt-35' in choices, 'Review choice coverage')

    expected = {'resourceType': 'Questionnaire', 'status': 'draft', 'experimental': True,
                'title': xml.findtext('concept'), 'language': 'nb'}
    items, kinds = {}, Counter()
    overrides = options = units = 0
    for owner, form, binding in zip(owners, model['form']['items'], model['bindings'], strict=True):
        kind, parts = selected[owner]
        kinds[kind] += 1
        scope = next(e for e in [owner, *owner.iterancestors()] if e.find('archetype_id') is not None)
        check_owner_refs(owner, scope, pointers, nodes[owner])
        dictionary = term(scope, pointers[scope], owner.findtext('node_id'))
        label, pointer = names.get(owner, dictionary)
        overrides += owner in names
        require(nodes[owner]['labels'] == [{'language': 'nb', 'text': dictionary[0],
                                            'sourceRefs': refs(dictionary[1])}]
                and form['labels'] == [{'language': 'nb', 'text': label, 'sourceRefs': refs(pointer)}]
                and form['sourceRefs'] == nodes[owner]['sourceRefs'], 'Label or reference changed')
        witness = f'opt-review|{digest}|{pointers[owner]}'.encode()
        link = 'oe-' + sha256(witness).hexdigest()[:32]
        parent = next((items[e] for e in owner.iterancestors() if e in items), None)
        siblings = (parent if parent is not None else expected).setdefault('item', [])
        require(form['linkId'] == link and form['id'] == 'f-' + link and form['order'] == len(siblings)
                and form.get('parentId') == ('f-' + parent['linkId'] if parent else None)
                and all(rows[e]['linkId'] == link and rows[e]['formId'] == form['id'] for e in parts)
                and binding['id'] == 'b-' + link and binding['sourceRefs'] == [nodes[e]['id'] for e in parts]
                and binding['targetRefs'] == [form['id']] and binding['direction'] == 'forward'
                and binding['approval']['status'] == 'draft', 'Review occurrence or binding changed')
        required = (kind == 'group' and owner.findtext('occurrences/lower') == '1'
                    and (owner is root or owner.getparent().findtext('existence/lower') == '1'))
        repeats = owner.findtext('occurrences/upper_unbounded') == 'true'
        require(form['kind'] == ('group' if kind == 'group' else 'question')
                and form.get('answerType', 'group') == kind and form['required'] is required
                and form['repeats'] is repeats, 'Review type or multiplicity changed')
        item = {'linkId': link, 'text': label, 'type': kind, 'required': required, 'repeats': repeats}
        if kind == 'choice':
            item['answerOption'] = check_options(parts[2], scope, pointers[scope], nodes[parts[2]], form)
            options += len(item['answerOption'])
        if kind == 'quantity':
            units += check_quantity(parts[1], nodes[parts[1]])
        items[owner] = item
        siblings.append(item)

    # Exact object shape excludes initial values, invented systems and behaviour.
    require(('questionnaire' in result) == bool(owners)
            and (not owners or json.dumps(result['questionnaire'], sort_keys=True)
                 == json.dumps(expected, sort_keys=True)), 'Unexpected R4 items')
    return {'itemTypes': dict(kinds), 'fixedNames': len(names), 'projectedNames': overrides,
            'differentialTrace': differential_trace(xml, nodes, names),
            'localOptions': options, 'quantityUnits': units}
