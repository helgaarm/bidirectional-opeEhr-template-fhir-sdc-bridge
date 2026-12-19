"""Private static reading copy of one checked context_display.apply result."""
from base64 import b64encode
from hashlib import sha256
from html import escape

from context_display import INTRO, LOCAL_LISTS
from r4_review import KINDS, walk
from terms import require


STYLE = """
* {box-sizing:border-box}
body {margin:0; background:#f2f5f5; color:#173247; font:1rem/1.55 system-ui,sans-serif; overflow-wrap:anywhere}
main {max-width:58rem; margin:auto; background:white; padding:clamp(1rem,5vw,3rem)}
header {border-top:.34rem solid #00695e; padding-top:1rem; margin-bottom:2rem}
h1,h2,h3,h4,h5,h6 {margin:.25rem 0; line-height:1.25; text-wrap:pretty}
h1 {font-size:clamp(1.6rem,4vw,2.35rem)}
h2 {font-size:1.6rem}
h3 {font-size:1.4rem}
h4,h5,h6 {font-size:1.2rem}
p,ul {margin:.4rem 0}
small {display:block; color:#465a69; font-size:.85rem}
code {font-size:.93em}
strong {color:#00635a}
section {margin:1.5rem 0; border-top:1px solid #bdcecf; padding-top:.8rem}
section section {border-left:2px solid #d8e5e5; padding-left:1rem}
aside,article {margin:1rem 0; padding:1rem 1.2rem; border-left:4px solid}
aside {background:#fffaed; border-color:#b27114}
aside strong {color:#784805}
article {background:#edf7f5; border-color:#00766b}
article small {margin-top:.5rem}
li+li {margin-top:.3rem}
@media(max-width:40rem) {
  section section {border-left:0; padding-left:0}
  aside,article {padding:.8rem}
}
@media print {
  main,body {margin:0; padding:0; background:white; font-size:10pt}
  section {margin:.7rem 0}
  aside,article {margin:.5rem 0; padding:.5rem}
  aside,article,.heading,li {break-inside:avoid}
  aside,.heading {break-after:avoid}
}
"""
HASH = b64encode(sha256(STYLE.encode()).digest()).decode()
CSP = ("default-src 'none'; base-uri 'none'; form-action 'none'; connect-src 'none'; "
       f"script-src 'none'; style-src 'sha256-{HASH}'")


def presence(row):
    require(row['valueExistence'] == {'min': 0, 'max': 1}, 'Unexpected value constraint')
    if not row['occurrences']['min']:
        return 'Valgfritt element'
    if not row['itemsExistence']['min']:
        return 'Obligatorisk element hvis samlingen finnes'
    return 'Obligatorisk element i samlingen'


def render(cid: str, asset: int, form: dict, ledger: dict) -> bytes:
    """Use the verified hierarchy and source IDs. Never interpret the XHTML narrative or coding addresses."""
    questions = {q['linkId']: q for q in ledger['questions']}
    notes = {}
    for owner in ledger['elements']:
        notes.setdefault((owner['groupLink'], owner.get('beforeLink')), []).append(owner)
    title = escape(form['title'])
    warning = f'<p>{escape(LOCAL_LISTS)}</p>' if any(i['type'] == 'choice' for i in walk(form)) else ''
    lines = [f"""<!doctype html>
<html lang="nb"><head><meta charset="utf-8">
<meta http-equiv="Content-Security-Policy" content="{CSP}">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="format-detection" content="telephone=no, email=no, address=no">
<title>Privat gjennomgang · {title}</title><style>{STYLE}</style></head>
<body><main><header>
<strong>Privat utkast</strong> · CKM-ID {escape(cid)} · Ressursnummer {escape(str(asset))}
<h1>{title}</h1><p><b>{escape(INTRO)}</b></p>
<p>Krav til en gruppe eller et element gjelder når den overordnede delen av malen finnes.
Et obligatorisk element kan mangle verdi. Alle svar er valgfrie.</p>
<p>Merknadene beskriver utelatte elementer. Kontroller kontekst og koder mot originalmalen.
ID-ene gjelder bare denne gjennomgangen.</p>{warning}</header>"""]
    lists = {}

    def show(parent, path, labels):
        children = parent['item']
        level = min(6, len(path) + 2)
        for i, item in enumerate(children):
            kind, link = item['type'], item['linkId']
            ref = f'linkId <code>{escape(link)}</code>'
            text = escape(item['text'])
            if kind == 'display':
                group = parent['linkId']
                before = None if i == 0 and (group, None) in notes else children[i + 1]['linkId']
                lines.append(f'<aside><strong>Merknad</strong><p>{text}</p>')
                for row in notes.pop((group, before)):
                    require(row['groupId'] == path[-1], 'Misplaced owner')
                    chain = ' › '.join(escape(key) for key in row['sourceAncestors'] + [row['ownerId']])
                    lines.append(f'<small>Kilde <code>{chain}</code> · {presence(row)} · Valgfri verdi</small>')
                lines.append(f'<small>{ref}</small></aside>')
                continue

            repeat = 'Kan gjentas' if item['repeats'] else 'Kan ikke gjentas'
            heading = f'<h{level}>{text}</h{level}>'
            if kind == 'group':
                # Every projected group contains a question. Use its path, never its label.
                child = next(x for x in walk(item) if x['type'] not in ('group', 'display'))
                key = questions[child['linkId']]['groupPath'][len(path)]
                required = 'Obligatorisk' if item['required'] else 'Valgfri'
                lines.append(f'<section><div class="heading"><strong>Gruppe {escape(key)}</strong>'
                             f' · {required} · {repeat}{heading}<small>{ref}</small></div>')
                show(item, path + [key], labels + [f'{text} ({escape(key)})'])
                lines.append('</section>')
                continue

            question = questions.pop(link)
            require(question['groupPath'] == path and question['groupId'] == path[-1]
                    and item['required'] is False, 'Unexpected question context')
            lines.append(f'<article><strong>Spørsmål {escape(question["questionId"])}</strong>'
                         f' · {KINDS[kind]} · {repeat}{heading}'
                         f'<p><b>Valgfritt svar</b> · {presence(question)}</p>')
            if item.get('answerOption'):
                lines.append('<ul>')
                for option in item['answerOption']:
                    coding = option['valueCoding']
                    number = lists.setdefault(coding['system'], len(lists) + 1)
                    lines.append(f'<li>{escape(coding["display"])} '
                                 f'<small>Kode <code>{escape(coding["code"])}</code> · Lokal liste {number}</small></li>')
                lines.append('</ul>')
            lines.append(f'<small>Grupper {" › ".join(labels)}</small><small>{ref}</small></article>')

    show(form, [], [])
    require(not questions and not notes, 'Incomplete review page')
    lines.append('</main></body></html>')
    return ('\n'.join(lines) + '\n').encode()
