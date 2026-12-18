"""Audit projected local answers in the two checked context-review drafts.

Call after review_items.check. External constraints on withheld siblings are a
separate domain. Compare literal source assertions only, without resolving any
identifier or promoting a binding. Only the first return value is public.
"""
from collections import Counter, defaultdict

from r4_review import source_concept, walk
from review_items import answers, check_options, local_xml, objects, refs
from terms import digest, require


def binding_index(root, pointers):
    """Index even unused assertions, but never inherit them into nested archetypes."""
    index = {}
    for group in root.iter('term_bindings'):
        scope = group.getparent()
        system = group.get('terminology')
        require(scope in pointers and scope.findtext('archetype_id/value') and len(group) > 0
                and group.keys() == ['terminology'] and system and system != 'local'
                and not any(c.isspace() or c in '()' for c in system), 'Unexpected binding scope or system')
        i = scope.findall('term_bindings').index(group) + 1
        for j, entry in enumerate(group, 1):
            code = entry.get('code')
            value, = entry
            identifier, target = value
            name, = identifier
            # A version qualifier, a second target or a differently named system
            # would need new review. Do not strip qualifiers or infer an edition.
            require(entry.tag == 'items' and entry.keys() == ['code'] and code and (scope, code) not in index
                    and not any(e.attrib for e in value.iter())
                    and value.tag == 'value' and identifier.tag == 'terminology_id'
                    and name.tag == 'value' and name.text == system and len(name) == 0
                    and target.tag == 'code_string' and target.text and target.text.strip() and len(target) == 0,
                    'Ambiguous or changed binding')
            pointer = f'{pointers[scope]}/term_bindings[{i}]/items[{j}]'
            index[scope, code] = (system, target.text), pointer
    return index


def analyse(raw: bytes, result: dict) -> tuple[dict, list[dict]]:
    """Trace every choice, including those without any external assertions."""
    source = digest(raw)
    require('questionnaire' in result and result['report']['source']['sha256'] == source,
            'Expected a checked review draft')
    root = local_xml(raw).find('definition')
    model = result['canonical']
    pointers, rows, nodes = {}, {}, {}
    for i, (entry, node, row) in enumerate(zip(objects(root), model['clinical']['nodes'],
                                              result['manifest']['nodes'], strict=True), 1):
        obj, pointer, _, parent, _ = entry
        require(row['sourceId'] == node['id'] == f'opt-{i}' and row['pointer'] == pointer
                and node['sourceRefs'][:1] == refs(pointer)
                and row['rmClass'] == node['rmClass'] == obj.findtext('rm_type_name')
                and (parent is None or node['parentId'] == nodes[parent]['id']), 'Source occurrence changed')
        pointers[obj], rows[obj], nodes[obj] = pointer, row, node
    index = binding_index(root, pointers)
    losses = Counter()
    for loss in result['report']['losses']:
        if loss['code'] == 'OPT_ANSWER_BINDING':
            require(loss['document'] == 'source' and loss['property'] == 'termBindings'
                    and loss['required'] is False, 'Changed binding diagnostic')
            losses[loss['sourceId'], loss['pointer']] += 1

    choices = ((q, parts[-1]) for q, (kind, parts) in answers(root).items() if kind == 'choice')
    forms = (f for f in model['form']['items'] if f.get('answerType') == 'choice')
    items = (item for item in walk(result['questionnaire']) if item['type'] == 'choice')
    targets, displays, definitions = defaultdict(set), defaultdict(set), defaultdict(set)
    trace, occurrences = [], []
    expected = Counter()
    for (q, leaf), form, item in zip(choices, forms, items, strict=True):
        link = 'oe-' + digest(f'opt-review|{source}|{pointers[q]}'.encode())[:32]
        scope = next((e for e in leaf.iterancestors() if e.find('archetype_id') is not None), None)
        require(scope in pointers and form['linkId'] == item['linkId'] == link
                and all(rows[e]['disposition'] == 'projected' and rows[e]['linkId'] == link for e in (q, leaf))
                and item['answerOption'] == check_options(leaf, scope, pointers[scope], nodes[leaf], form),
                'Changed choice occurrence or answer')
        options = []
        trace.append({'questionId': nodes[q]['id'], 'questionPointer': pointers[q], 'linkId': link,
                      'scopePointer': pointers[scope], 'options': options})
        for i, literal in enumerate(leaf.findall('code_list'), 1):
            code = literal.text
            concept, anchors = source_concept(scope, pointers[scope], code)
            target, pointer = index.get((scope, code), (None, None))
            require(anchors['unverifiedBindings'] == ([pointer] if pointer else []), 'Changed binding evidence')
            ref = f'{pointers[leaf]}/code_list[{i}]'
            option = {'optionIndex': i, 'sourceId': nodes[leaf]['id'], 'codePointer': ref,
                      'approval': 'unresolved', **anchors}
            options.append(option)
            occurrences.append((option, code, target))
            targets[code].add(target)
            if pointer:
                expected[nodes[leaf]['id'], ref] += 1
                displays[target].add(concept['display'])
                definitions[target].add(concept['definition'])
                option.update(systemPointer=pointer + '/value/terminology_id/value',
                              targetPointer=pointer + '/value/code_string', versionPresent=False)
    require(expected == losses, 'Answer binding diagnostics do not match option occurrences')

    # These comparisons concern different strings in different dictionary entries.
    # They establish neither agreement nor disagreement in clinical meaning.
    differing = {code for code, values in targets.items() if len(values - {None}) > 1}
    mixed = {code for code, values in targets.items() if None in values and len(values) > 1}
    for option, code, target in occurrences:
        option.update(localCodeHasDifferentTargets=code in differing,
                      localCodeHasBoundAndUnboundUses=code in mixed)
        if target:
            option.update(targetHasDifferentDisplays=len(displays[target]) > 1,
                          targetHasDifferentDefinitions=len(definitions[target]) > 1)

    bound = [row for row in trace if any(o['unverifiedBindings'] for o in row['options'])]
    referenced = {p for option, _, _ in occurrences for p in option['unverifiedBindings']}
    return {'choiceQuestions': len(trace), 'boundQuestions': len(bound),
            'optionOccurrences': len(occurrences), 'boundOccurrences': expected.total(),
            'unboundOccurrences': len(occurrences) - expected.total(),
            'choiceScopes': len({r['scopePointer'] for r in trace}),
            'boundScopes': len({r['scopePointer'] for r in bound}),
            'sourceBindingEntries': len(index), 'referencedBindingEntries': len(referenced),
            'systems': len({system for system, _ in definitions}), 'versionedOccurrences': 0,
            'distinctTargets': len(definitions), 'localCodesWithDifferentTargets': len(differing),
            'localCodesWithAndWithoutBindings': len(mixed),
            'targetsWithDifferentDefinitions': sum(len(values) > 1 for values in definitions.values()),
            'targetsWithDifferentDisplays': sum(len(values) > 1 for values in displays.values()),
            'approvedMappings': 0}, trace
