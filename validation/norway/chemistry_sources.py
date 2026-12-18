"""Closed request inventory. Neither a downloaded URL nor a model selects a request."""
import json
from pathlib import Path

import ckm
from terms import require

LOCK = Path(__file__).with_name('chemistry-sources.json')
BASE = 'https://arketyper.no/ckm/rest/v1/'
TEMPLATE = BASE + 'templates/1078.60.678'
DEPENDENCIES = ((23, 7), (27, 12), (893, 2), (895, 4), (1533, 1), (1533, 2))
# CKM permutes these two arrays between requests. Compare only those arrays in
# first-capture order, then verify the full original SHA-256. Keep raw bytes.
CAPTURE_ORDER = {'v1-requires.json': (27, 895, 893, 23, 1533),
                 'v2-requires.json': (1533, 893, 23, 27, 895)}


def comparison(name):
    if name not in CAPTURE_ORDER:
        return None
    ids = [f'1078.36.{n}' for n in CAPTURE_ORDER[name]]

    def ordered(raw):
        require(len(raw) < 4096 and raw.count(b'{') == 5 and raw.count(b'[') == 1,
                'Unexpected dependency response')
        rows = json.loads(raw)

        def compact(sequence):
            return json.dumps(sequence, ensure_ascii=False, separators=(',', ':'), allow_nan=False).encode()

        require(isinstance(rows, list) and len(rows) == 5 and compact(rows) == raw
                and all(isinstance(row, dict) for row in rows), 'Expected five unchanged records')
        by_id = {row.get('cid'): row for row in rows}
        require(set(by_id) == set(ids), 'Missing or duplicate dependency')
        return compact([by_id[key] for key in ids])

    return ordered


def endpoints():
    def entry(url, accept, status=200, lang=None):
        return {'url': url, 'accept': accept, 'httpStatus': status, **({'acceptLanguage': lang} if lang else {})}

    result = {}
    for v in (1, 2):
        version = f'?asset-version={v}'
        result[f'v{v}.json'] = entry(TEMPLATE + version, 'application/json')
        result[f'v{v}.status'] = entry(TEMPLATE + f'/status/{v}', 'text/plain')
        result[f'v{v}-requires.json'] = entry(TEMPLATE + '/required-archetypes' + version, 'application/json')
        result[f'v{v}.oet'] = entry(TEMPLATE + '/oet' + version, 'application/xml')
        result[f'set{v}.txt'] = entry(TEMPLATE + '/file-set-url' + version, 'text/plain', 400)
    result['v1-status-response.txt'] = entry(TEMPLATE + '/opt?asset-version=1', 'application/xml', 404)
    result['v2.opt'] = entry(TEMPLATE + '/opt?asset-version=2', 'application/xml')
    for lang in ('nb-NO', 'en-US'):
        for kind in ('oet', 'opt'):
            result[f'v2-{lang}.{kind}'] = entry(result[f'v2.{kind}']['url'], 'application/xml', lang=lang)
    for cid, asset in DEPENDENCIES:
        result[f'a{cid}-v{asset}.adl'] = entry(BASE + f'archetypes/1078.36.{cid}/adl?asset-version={asset}', '*/*')
    return result


def requests():
    lock = json.loads(LOCK.read_bytes())
    entries = lock['requests']
    require(all(isinstance(q.get('sha256'), str) and len(q['sha256']) == 64
                and set(q['sha256']) <= set('0123456789abcdef') for q in entries.values()),
            'Missing chemistry source digest')
    actual = {name: {k: v for k, v in req.items() if k != 'sha256'} for name, req in entries.items()}
    require(actual == endpoints() and lock['apiSha256'] == ckm.LOCK['sources']['openapi.json']['sha256'],
            'Unexpected chemistry request inventory')
    return entries


def read(folder):
    return {name: ckm.checked_bytes(folder / name, req['sha256'], comparison=comparison(name))
            for name, req in requests().items()}
