"""Read a few ODIN dictionaries from this pinned ADL 1.4 corpus only.

Preserve the original on disk. No expression evaluation, language fallback, slot
resolution, terminology lookups or assumptions about which terms are questions.
"""
from hashlib import sha256
import re

TOKEN = re.compile(r'--[^\r\n]*|"(?:[^"\\]|\\.)*"|\s+|[a-zA-Z_]\w*|.', re.S)
LANG = r'[a-zA-Z]{2,3}(?:[-_][a-zA-Z0-9]{1,8}){0,2}'
CODE = r'(?:at|ac|id)\d+(?:\.\d+)*'
MODEL = r'openEHR-[A-Z_]+-[A-Z_]+\.[\w-]+\.v\d+'
MARKER = re.compile(r'\s*\*.*\([a-zA-Z]{2,3}(?:[-_][a-zA-Z]{2,4})?\)\s*', re.S)


def require(value, reason):
    if not value:
        raise ValueError(reason)
    return value


def digest(data):
    return sha256(data).hexdigest()


def block(section, key):
    """Read the named dictionary, ignoring comment and bracket characters in strings."""
    # Some translation details also contain a nested other_details block.
    indent = r'^\t' if key == 'other_details' else r'^[ \t]*'
    hits = list(re.finditer(indent + key + r'\s*=\s*<', section, re.M))
    require(len(hits) == 1, "Missing or duplicate dictionary")
    tokens, depth = [], 1
    for match in TOKEN.finditer(section, hits[0].end()):
        token = match[0]
        if token.isspace() or token.startswith('--'):
            continue
        require(token != '"', "Unclosed quoted token")
        depth += (token == '<') - (token == '>')
        if not depth:
            return tokens
        tokens.append(token)
    raise ValueError("Unclosed dictionary")


def fields(tokens, pattern=None):
    """Parse only the attribute and keyed object forms observed in this snapshot."""
    result, pos = {}, 0
    while pos < len(tokens):
        if pattern:
            require(tokens[pos] == '[' and tokens[pos+2] == ']', "Unexpected dictionary key")
            key = require(re.fullmatch('"(' + pattern + ')"', tokens[pos+1]), "Bad key")[1]
            pos += 3
        else:
            key = tokens[pos]
            require(re.fullmatch(r'[a-zA-Z_]\w*', key), "Bad attribute")
            pos += 1
        require(key not in result and tokens[pos:pos+2] == ['=', '<'], "Duplicate or malformed key")
        start, depth = pos + 2, 1
        pos = start
        while pos < len(tokens):
            depth += (tokens[pos] == '<') - (tokens[pos] == '>')
            if not depth:
                break
            pos += 1
        require(not depth, "Unclosed value")
        result[key] = tokens[start:pos]
        pos += 1
    return result


def value(tokens):
    if not tokens:
        return ''
    require(len(tokens) == 1 and tokens[0].startswith('"'), "Expected one string")
    # Leave ODIN escapes intact. This is evidence for review, never a rendered prompt.
    return tokens[0][1:-1]


def tables(ontology, original):
    result = {}
    for tag, body in fields(block(ontology, 'term_definitions'), LANG).items():
        if tag not in {original, 'nb', 'nn', 'no'}:
            continue
        concepts = fields(fields(body)['items'], CODE)
        entries = result[tag] = {}
        for code, tokens in concepts.items():
            attributes = fields(tokens)
            entries[code] = {k: value(attributes.get(k)) for k in ('text', 'description')}
    require(result.get(original), "Missing original term set")
    return result


def markers(entries, field='text'):
    return sorted(k for k, v in entries.items() if MARKER.fullmatch(v[field]))


def inspect(raw):
    text = raw.decode('utf-8-sig')
    header, language, description, _, ontology = re.split(
        r'(?m)^[ \t]*(?:language|description|definition|ontology)[ \t\r]*$', text)
    model = require(re.match(r'\s*archetype\s*\(adl_version=1\.4[^()]*\)\s*(' + MODEL + r')\s', header),
                    "Unexpected ADL version or identifier")[1]
    parent = re.search(r'(?m)^speciali[sz]e\s+(' + MODEL + r')\s', header)
    original = require(re.fullmatch(r'\[ISO_639-1::(' + LANG + r')\]',
                                   ''.join(block(language, 'original_language'))), "Bad language")[1]
    terms = tables(ontology, original)
    details = fields(block(description, 'other_details'), r'[^"]+')
    def meta(key):
        return value(details.get(key)) or '-'
    licence = re.search(r'Attribution-ShareAlike (3\.0|4\.0)', meta('licence'))
    nb = terms.get('nb', {})
    nn = terms.get('nn', {})
    model_data = {
        'id': model, 'sha256': digest(raw), 'revision': meta('revision'), 'buildUid': meta('build_uid'),
        'custodianNamespace': meta('custodian_namespace'), 'parent': parent[1] if parent else '-',
        'licenceHint': 'CC-BY-SA-' + licence[1] if licence else 'review',
        'original': original, 'originalTerms': len(terms[original]),
        **{lang: len(terms.get(lang, {})) for lang in ('nb', 'nn', 'no')},
        'nbPlaceholders': len(markers(nb)), 'nnPlaceholders': len(markers(nn)),
        'nbBlankDescriptions': sum(not x['description'].strip() for x in nb.values()),
        'nbSameKeys': ('yes' if nb.keys() == terms[original].keys() else 'no') if nb else '-',
        'nbKeysSha256': digest('\n'.join(sorted(nb)).encode()) if nb else '-',
        'cam': meta('MD5-CAM-1.0.1'),
    }
    return model_data, terms
