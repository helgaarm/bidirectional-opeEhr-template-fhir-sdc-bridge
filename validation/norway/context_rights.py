"""Language and rights fields in two pinned national template pairs.

This checks declarations and marker counts. No language detection, terminology
resolution, interpretation of notices or rights transfer to a derived form.
"""
import re

from context_authoring import checked_pair
from review_items import objects
from terms import CODE, MARKER, require


def _metadata(tree, operational):
    description, = tree.findall('description')
    details, = description.findall('details')
    if operational:
        entries = [(e.get('id'), e.text) for e in description.findall('other_details')]
    else:
        entries = [(e.findtext('key'), e.findtext('value'))
                   for e in description.findall('other_details/item')]
    fields = dict(entries)
    require(len(entries) == len(fields) and all(fields), 'Ambiguous template metadata')
    original = fields.get('original_language')
    if 'original_language' in fields:
        require(original == 'ISO_639-1::nb', 'Unreviewed original language')
    licence = fields.get('licence') or ''
    report = {
        'originalLanguage': 'nb' if original else None,
        'templateLicencePresent': bool(licence.strip()),
        'templateBySa40Hint': ('Attribution-ShareAlike 4.0' in licence and
                               'creativecommons.org/licenses/by-sa/4.0/' in licence),
        'detailsCopyrightPresent': bool((details.findtext('copyright') or '').strip()),
        'terminologyLicenceFields': sum(bool((fields.get(k) or '').strip())
                                        for k in ('terminology_licence', 'terminology_license')),
    }
    if operational:
        for parent, key in ((tree, 'language'), (details, 'detailsLanguage')):
            language, = parent.findall('language')
            require(language.findtext('terminology_id/value') == 'ISO_639-1'
                    and language.findtext('code_string') == 'nb', 'Unreviewed OPT language')
            report[key] = 'nb'
    return report


def _signals(entries):
    # An absent description and a present but empty description are distinct.
    labels = [row['text'] for row in entries]
    descriptions = [row['description'] for row in entries if 'description' in row]
    return {'entries': len(entries), 'blankLabels': sum(not v.strip() for v in labels),
            'markedLabels': sum(bool(MARKER.fullmatch(v)) for v in labels),
            'missingDescriptions': len(entries) - len(descriptions),
            'blankDescriptions': sum(not v.strip() for v in descriptions),
            'markedDescriptions': sum(bool(MARKER.fullmatch(v)) for v in descriptions),
            'licenceFields': sum(bool(row.get(k, '').strip()) for row in entries
                                 for k in ('licence', 'license'))}


def _dictionaries(opt):
    # Count each dictionary occurrence. The same key in two scopes is not a join.
    local, external = [], []
    root, = opt.findall('definition')
    scopes = [obj for obj, *_ in objects(root) if obj.find('archetype_id') is not None]
    for scope in scopes:
        seen = set()
        require(scope.findtext('archetype_id/value') and scope.findall('term_definitions'),
                'Missing dictionary scope')
        for term in scope.findall('term_definitions'):
            code = term.get('code')
            require(code and code not in seen, 'Missing or duplicate scoped key')
            seen.add(code)
            fields = {e.get('id'): e.text or '' for e in term.findall('items')}
            require(len(fields) == len(term) and all(fields) and 'text' in fields,
                    'Ambiguous dictionary fields')
            if re.fullmatch(CODE, code):
                local.append(fields)
            else:
                require(re.fullmatch(r'[^:]+::[^:]+', code), 'Unknown dictionary key shape')
                external.append(fields)
    require(len(local) + len(external) == len(opt.findall('.//term_definitions')),
            'Unscoped dictionary entries')
    return {'scopes': len(scopes), 'local': _signals(local), 'externalPairs': _signals(external)}


def analyse(cid: str, oet_bytes: bytes, opt_bytes: bytes) -> dict:
    """Check both pins before parsing. Return counts, flags and controlled languages only."""
    _, _, oet, opt = checked_pair(cid, oet_bytes, opt_bytes)
    return {'oet': _metadata(oet, False), 'opt': _metadata(opt, True),
            'optDictionaries': _dictionaries(opt)}
