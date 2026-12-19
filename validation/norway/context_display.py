"""Non-answerable R4 review notes for the two checked private copies only."""
from copy import deepcopy
from xml.etree import ElementTree as ET

from r4_review import KINDS, compact, heading, narrative, put, walk
from terms import digest, require


POLICY = 'ckm-context-review/0.1.0'
INTRO = ('Bare til faglig gjennomgang. Ingen verdier er valgt. '
         'Ikke fyll ut skjemaet eller bruk det i pasientbehandling.')
LOCAL_LISTS = ('Lokale koder gjelder bare den angitte listen. Samme kode kan ha ulik betydning i ulike lister. '
               'Koblinger til andre kodeverk er ikke bekreftet.')
ACTION = ('Skjemaet viser bare deler av handlingsbeskrivelsen. To alternative tilstandsoverganger, '
          'tidspunkt og protokoll er ikke gjengitt som spørsmål. Ingen overgang er valgt. '
          'Svar bekrefter verken utført handling, registrering eller innsending. '
          'Hold gjentatte grupper atskilt. Manglende svar betyr ikke nei.')


def description(owner):
    fact = owner['domain']
    if fact['kind'] == 'external-code':
        options = ' eller '.join('«' + o['display'] + '»' for o in fact['options'])
        detail = f'Malen begrenser kodene. Kildens ordliste viser {options}. Ekstern koding er ikke bekreftet.'
    elif fact['kind'] == 'fixed-text':
        detail = f"Ved utfylling tillates bare «{fact['literal']}»."
    else:
        detail = 'Kildetype ' + ' eller '.join(fact['types']) + '. Se kilden for vilkårene.'
    return f"«{owner['label']}» ({owner['ownerId']}). {detail}"


def explain(owners, action):
    sentences = []
    if action:
        sentences.append(ACTION)
    for owner in owners:
        if owner['role'] == 'requiredSibling':
            intro = ('Kontekst for neste spørsmål. I denne gruppeforekomsten må naboelementet finnes. '
                     'Verdien kan mangle. Ingen verdi er valgt.')
        elif owner['role'] == 'sharedCollection':
            intro = ('Utelatt fra samme samling i kilden. Samlingen kan mangle. '
                     'Ingen svarregel er overført.')
        else:
            intro = 'Annen utelatt gren i kilden. Ingen direkte kobling til et enkelt svar er fastslått.'
        sentences.append(intro + ' ' + description(owner))
    return ' '.join(sentences)


def plan(source, inventory, action=None):
    """A group note goes first. A specific note goes immediately before the one question."""
    questions = {q['questionId']: q for q in inventory['questions']}
    groups, slots, seen = {}, {}, set()
    for owner in inventory['elements']:
        key, group = owner['ownerId'], owner['groupLink']
        require(key not in seen and not owner['applied'] and owner['valueExistence'] == {'min': 0, 'max': 1}
                and groups.setdefault(owner['groupId'], group) == group, 'Duplicate or inconsistent review owner')
        seen.add(key)
        before = owner.get('beforeLink')
        if owner['role'] == 'requiredSibling':
            question, = owner['relatedQuestions']
            q = questions[question]
            require(before and before == q['linkId'] and q['siblingIds'] == [key]
                    and q['groupId'] == owner['groupId'] and owner['itemsExistence']['min'] == 1
                    and owner['occurrences']['min'] == 1, 'Wrong question or sibling')
        else:
            require(before is None and owner['role'] in ('sharedCollection', 'separateBranch')
                    and (owner['role'] != 'sharedCollection' or owner['itemsExistence']['min'] == 0),
                    'Unverified context role or presence')
        slots.setdefault((group, before), []).append(owner)
    if action:
        require((groups[action['actionId']], None) in slots and len(action['transitionIds']) == 2,
                'Missing ACTION context')
    notes = {}
    for (group, before), owners in slots.items():
        workflow = bool(action and not before and action['actionId'] == owners[0]['groupId'])
        identity = [POLICY, source, group, before, [r['ownerPointer'] for r in owners]]
        display = {'type': 'display', 'linkId': 'ctx-' + digest(compact(identity))[:32],
                   'text': explain(owners, workflow)}
        notes[group, before] = {'groupLink': group, 'beforeLink': before, 'display': display,
                                'workflowWarning': workflow, 'ownerIds': [o['ownerId'] for o in owners]}
    return notes


def form_text(form):
    root = heading(form['title'])
    put(root, 'p', INTRO)
    put(root, 'p', 'Merknadene beskriver utelatte elementer. De angir verken svar eller standardverdier. '
        'Koder, oversettelser, tid og gjentakelser må vurderes mot originalmalen.')

    if any(i['type'] == 'choice' for i in walk(form)):
        put(root, 'p', LOCAL_LISTS)
    lists = {}

    def show(parent, children):
        listing = ET.SubElement(parent, 'ul')
        for item in children:
            li = put(listing, 'li', item['text'])
            if item['type'] == 'display':
                continue
            put(li, 'p', KINDS[item['type']].capitalize() + ' · ' + ('Obligatorisk' if item['required'] else 'Valgfri') +
                (', kan gjentas.' if item['repeats'] else ', kan ikke gjentas.'))
            if item.get('answerOption'):
                options = ET.SubElement(li, 'ul')
                for opt in item['answerOption']:
                    code = opt['valueCoding']
                    number = lists.setdefault(code['system'], len(lists) + 1)
                    put(options, 'li', f"{code['display']} ({code['code']}, lokal liste {number})")
            if item.get('item'):
                show(li, item['item'])

    show(root, form['item'])
    return narrative(root)


def verify(original, candidate, notes):
    """Compare every non-display byte and all display positions, contents and allowed fields."""
    stripped = deepcopy(candidate)
    remaining = dict(notes)
    items = list(walk(candidate))
    require(len(items) == len({i['linkId'] for i in items}) and candidate['text'] == form_text(candidate),
            'Duplicate review identity or unexpected narrative')

    def compare(parent):
        retained = []
        children = parent['item']
        for index, item in enumerate(children):
            if item['type'] == 'display':
                require(parent.get('type') == 'group' and index + 1 < len(children), 'Misplaced display')
                group = parent['linkId']
                before = None if index == 0 and (group, None) in remaining else children[index + 1]['linkId']
                note = remaining.pop((group, before), None)
                require(note and set(item) == {'linkId', 'type', 'text'} and item == note['display'],
                        'Unexpected display or scope')
                continue
            retained.append(item)
            if 'item' in item:
                compare(item)
        parent['item'] = retained

    compare(stripped)
    stripped['text'] = original['text']
    require(not remaining and compact(stripped) == compact(original), 'Changed draft or missing display')


def apply(original, notes):
    require(original['status'] == 'draft' and original['experimental'] is True
            and original['language'] == 'nb' and original['text']['status'] == 'additional'
            and all(i['type'] != 'display' and 'initial' not in i for i in walk(original)),
            'Expected private review copy')
    candidate = deepcopy(original)
    for group in list(walk(candidate)):
        if group['type'] != 'group':
            continue
        enriched = []
        for key, item in [(None, None)] + [(i['linkId'], i) for i in group['item']]:
            if (group['linkId'], key) in notes:
                enriched.append(deepcopy(notes[group['linkId'], key]['display']))
            if item is not None:
                enriched.append(item)
        group['item'] = enriched
    candidate['text'] = form_text(candidate)
    verify(original, candidate, notes)
    return candidate


def display_probes():
    """Only synthetic values. A swapped note can satisfy all base R4 invariants."""
    sample = {'resourceType': 'Questionnaire', 'status': 'draft', 'experimental': True, 'language': 'nb',
              'title': 'Kontroll', 'item': [
                  {'linkId': 'g', 'type': 'group', 'text': 'Eksempel', 'required': False, 'repeats': False,
                   'item': [{'linkId': 'n', 'type': 'display', 'text': 'Merknad for A'},
                            {'linkId': 'a', 'type': 'boolean', 'text': 'A', 'required': False, 'repeats': False},
                            {'linkId': 'b', 'type': 'boolean', 'text': 'B', 'required': False, 'repeats': False}]}]}
    sample['text'] = form_text(sample)
    base = deepcopy(sample)
    display = base['item'][0]['item'].pop(0)
    base['text'] = form_text(base)
    notes = {('g', 'a'): {'display': display}}
    verify(base, sample, notes)
    for name, mutation, rule in (
            ('required', {'required': True}, 'que-6'), ('readonly', {'readOnly': True}, 'que-9'),
            ('initial', {'initial': [{'valueString': 'probe'}]}, 'que-8'),
            ('code', {'code': [{'system': 'http://hl7.org/fhir/issue-severity', 'code': 'information'}]}, 'que-3'),
            ('child', {'item': [{'linkId': 'c', 'type': 'boolean', 'text': 'C'}]}, 'que-1'),
            ('misplaced', None, None)):
        bad = deepcopy(sample)
        children = bad['item'][0]['item']
        if mutation:
            children[0].update(mutation)
        else:
            children.insert(1, children.pop(0))
        bad['text'] = form_text(bad)
        try:
            verify(base, bad, notes)
        except ValueError:
            pass
        else:
            raise ValueError('Unsafe display control passed the bridge check')
        yield 'display-' + name, compact(bad), rule
