"""Private, non-clinical R4 companions to the locked opt-review envelopes."""
from collections import Counter
from copy import deepcopy
import json
import re
import unicodedata
from xml.etree import ElementTree as ET

import review_items
from terms import digest, require

VERSION = '0.1.0'
POLICY = 'ckm-review-package/' + VERSION
BASE = 'https://bridge.invalid/CodeSystem/'
KINDS = {'group': 'gruppe', 'quantity': 'måleverdi', 'integer': 'heltall',
         'text': 'tekst', 'boolean': 'ja eller nei', 'choice': 'ett valg'}


def compact(obj):
    return json.dumps(obj, ensure_ascii=False, separators=(',', ':'), allow_nan=False).encode()


def walk(resource):
    for item in resource.get('item', []):
        yield item
        yield from walk(item)


def put(parent, tag, text):
    require(text.strip() and not any(unicodedata.category(c) in ('Cc', 'Cf', 'Cs') and c not in '\t\r\n'
                                     for c in text), 'Unsafe narrative text')
    element = ET.SubElement(parent, tag)
    element.text = text
    return element


def heading(title):
    root = ET.Element('div', {'xmlns': 'http://www.w3.org/1999/xhtml', 'lang': 'nb', 'xml:lang': 'nb'})
    put(root, 'p', 'Ufullstendig utkast til faglig gjennomgang. Skal ikke brukes i pasientbehandling.')
    put(root, 'h2', title)
    return root


def narrative(root):
    return {'status': 'additional', 'div': ET.tostring(root, encoding='unicode')}


def form_text(q, report, contexts, numbers):
    root = heading(q['title'])
    losses = {loss['code'] for loss in report['losses']}
    put(root, 'p', f"Utkastet utelater {report['coverage']['structural']['metadataOnly']} objekter fra skjemaet. "
        'Les originalmalen og tapsrapporten. Ikke registrer svar.')
    if 'OPT_STANDALONE_OBSERVATION' in losses:
        put(root, 'p', 'Observasjonen mangler dokumentkontekst. Kontroller hendelser og tidspunkt.')
    if 'OPT_ACTION_WORKFLOW_REQUIRED' in losses:
        put(root, 'p', 'Bare beskrivelsen er med. Tidspunkt, tilstand og arbeidsflyt mangler. '
            'Svar kan ikke bekrefte at en handling er utført.')
    if numbers:
        put(root, 'p', 'Svarene bruker lokale kodelister i denne pakken. Koblinger til andre kodeverk '
            'er ikke bekreftet. Lik kode kan ha ulik betydning i ulike lister.')
    affected = {row['linkId'] for row in contexts}

    def items(parent, children):
        group = ET.SubElement(parent, 'ul')
        for item in children:
            kind = item['type']
            flags = ['obligatorisk' if item['required'] else 'valgfri',
                     'kan gjentas' if item['repeats'] else 'kan ikke gjentas']
            li = put(group, 'li', f"{item['text']} ({KINDS[kind]}, {', '.join(flags)})")
            if item['linkId'] in affected:
                put(li, 'p', 'Et obligatorisk naboelement mangler i skjemaet. Verdien kan være utelatt.')
            if kind == 'quantity':
                put(li, 'p', 'Skjemaet håndhever ikke krav til måleenhet, verdiområde eller presisjon.')
            if kind == 'choice':
                options = ET.SubElement(li, 'ul')
                for option in item['answerOption']:
                    c = option['valueCoding']
                    put(options, 'li', f"{c['display']} ({c['code']}, lokal liste {numbers[c['system']]})")
            if item.get('item'):
                items(li, item['item'])

    items(root, q['item'])
    return narrative(root)


def identity(source, pointer, archetype, language):
    """Identify a projection dictionary in these exact source bytes and scope."""
    return digest(compact([POLICY, source, pointer, archetype, language]))


def dictionary(key, number, concepts):
    title = f'Lokale svaralternativer fra én mal, liste {number}'
    root = heading(title)
    put(root, 'p', 'Bare svaralternativene i denne gjennomgangen inngår. '
        'Listen gjelder én forekomst i én malversjon. Ingen eksterne koblinger er godkjent.')
    listing = ET.SubElement(root, 'ul')
    for term in concepts:
        li = put(listing, 'li', f"{term['code']} – {term['display']}")
        put(li, 'p', term['definition'])
    return {'resourceType': 'CodeSystem', 'id': key, 'language': 'nb', 'text': narrative(root),
            'url': BASE + key, 'version': VERSION, 'name': 'ReviewAnswers' + key, 'title': title,
            'status': 'draft', 'experimental': True, 'caseSensitive': True,
            'description': 'Lokal liste over svaralternativer for ett utkast. Kun til faglig gjennomgang.',
            'content': 'complete', 'count': len(concepts), 'concept': concepts}


def source_concept(scope, pointer, code):
    require(re.fullmatch(r'at[0-9]+(?:\.[0-9]+)*', code), 'Unsupported local code')
    display, label_ref = review_items.term(scope, pointer, code)
    term, = (t for t in scope.findall('term_definitions') if t.get('code') == code)
    definition, = term.findall("items[@id='description']")
    require(definition.text and definition.text.strip(), 'Missing local definition')
    index = term.findall('items').index(definition) + 1
    definition_ref = label_ref.rsplit('/', 1)[0] + f'/items[{index}]'
    bindings = [f'{pointer}/term_bindings[{i}]/items[{j}]'
                for i, group in enumerate(scope.findall('term_bindings'), 1)
                for j, term in enumerate(group.findall('items'), 1) if term.get('code') == code]
    return {'code': code, 'display': display, 'definition': definition.text}, {
        'textPointer': label_ref, 'definitionPointer': definition_ref, 'unverifiedBindings': bindings}


def enrich(raw, result, contexts):
    """Requires the locked, XML-checked envelope. Never change the source target or its manifest."""
    q = deepcopy(result['questionnaire'])
    source = digest(raw)
    require(q['language'] == 'nb' and q['experimental'] is True and q['status'] == 'draft'
            and 'text' not in q and result['report']['source']['sha256'] == source
            and result['report']['target']['sha256'] == digest(compact(q)), 'Unexpected review input')
    root = review_items.local_xml(raw).find('definition')
    pointers = {e: p for e, p, *_ in review_items.objects(root)}
    by_pointer = {p: e for e, p in pointers.items()}
    rows = {r['linkId']: r for r in result['manifest']['nodes']
            if r.get('linkId') and r['rmClass'] == 'CODE_PHRASE'}
    scopes, concepts, trace = {}, {}, []
    warnings = Counter()
    for item in walk(q):
        if item['type'] != 'choice':
            continue
        link = item['linkId']
        row = rows.pop(link)
        codes = by_pointer[row['pointer']]
        scope = next(e for e in codes.iterancestors() if e.find('archetype_id') is not None)
        archetype = scope.findtext('archetype_id/value')
        require(codes.get(review_items.TYPE) == 'C_CODE_PHRASE' and archetype
                and codes.findtext('terminology_id/value') == 'local', 'No exact local scope')
        key = identity(source, pointers[scope], archetype, q['language'])
        scopes.setdefault(key, {'archetypeId': archetype, 'pointer': pointers[scope],
                                'language': 'nb', 'number': len(scopes) + 1})
        terms = concepts.setdefault(key, {})
        for i, (option, literal) in enumerate(zip(item['answerOption'], codes.findall('code_list'), strict=True), 1):
            term, anchors = source_concept(scope, pointers[scope], literal.text)
            coding = option['valueCoding']
            require(coding == {'code': term['code'], 'display': term['display']}
                    and terms.setdefault(literal.text, term) == term, 'Local answer mismatch')
            coding.update(system=BASE + key, version=VERSION)
            ref = f"{row['pointer']}/code_list[{i}]"
            if anchors['unverifiedBindings']:
                warnings[(row['sourceId'], ref)] += 1
            trace.append({'linkId': link, 'optionIndex': i, 'sourceId': row['sourceId'],
                          'codePointer': ref, 'dictionaryId': key, 'approval': 'unresolved', **anchors})
    require(not rows and warnings == Counter((l['sourceId'], l['pointer']) for l in result['report']['losses']
                                            if l['code'] == 'OPT_ANSWER_BINDING'), 'Binding evidence changed')
    systems = {k: dictionary(k, scopes[k]['number'], list(terms.values())) for k, terms in concepts.items()}
    q['text'] = form_text(q, result['report'], contexts, {d['url']: scopes[k]['number'] for k, d in systems.items()})
    verify_delta(result['questionnaire'], q, systems, trace)
    return q, systems, {'dictionaries': scopes, 'options': trace}


def verify_delta(original, packaged, systems, trace):
    """Check the only permitted differences and resolve every exact option locally."""
    restored = deepcopy(packaged)
    require(restored.pop('text')['status'] == 'additional', 'Missing review narrative')
    options = {(item['linkId'], i): option['valueCoding'] for item in walk(restored)
               for i, option in enumerate(item.get('answerOption', []), 1)}
    used = set()
    for entry in trace:
        coding = options.pop((entry['linkId'], entry['optionIndex']))
        key = entry['dictionaryId']
        system = systems[key]
        require(coding.pop('system') == system['url'] == BASE + key and system['id'] == key
                and coding.pop('version') == system['version'] == VERSION, 'Wrong answer scope or version')
        term, = (c for c in system['concept'] if c['code'] == coding['code'])
        require(term['display'] == coding['display'], 'Wrong local display')
        used.add((key, coding['code']))
    require(not options and compact(restored) == compact(original)
            and len(used) == sum(len(d['concept']) for d in systems.values()), 'Unexplained review change')
