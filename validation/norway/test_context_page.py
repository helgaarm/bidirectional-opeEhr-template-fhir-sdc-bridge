"""Synthetic controls for the private static review pages."""
from base64 import b64encode
from copy import deepcopy
from hashlib import sha256
from pathlib import Path
import sys
import unittest

from lxml import html

sys.path.insert(0, str(Path(__file__).resolve().parent))
from context_page import render
from context_display import LOCAL_LISTS


def example():
    def item(kind, link, text, **extra):
        return dict(type=kind, linkId=link, text=text, required=False, repeats=False, **extra)

    def question(index):
        options = [{'valueCoding': {'system': f'hidden-system-{index}', 'display': word, 'code': str(i)}}
                   for i, word in enumerate(('Først', 'Sist'))]
        return item('choice', f'q{index}', 'Eksempel', answerOption=options)

    children = [{'type': 'display', 'linkId': 'd1', 'text': 'Om gruppen'},
                {'type': 'display', 'linkId': 'd2', 'text': 'Om spørsmålet'}, question(1), question(2)]
    form = {'title': 'Kontroll', 'text': {'div': 'hidden-narrative'},
            'item': [item('group', 'outer', 'Lik', item=[item('group', 'inner', 'Lik', item=children)])]}
    limits = {'itemsExistence': {'min': 1}, 'occurrences': {'min': 1}, 'valueExistence': {'min': 0, 'max': 1}}
    questions = [dict(limits, groupPath=['A', 'B'], groupId='B', questionId=f'S{i}', linkId=f'q{i}') for i in (1, 2)]
    parent = dict(limits, groupId='B', groupLink='inner', sourceAncestors=['A', 'B', 'C'])
    elements = [dict(parent, ownerId='X', itemsExistence={'min': 0}),
                dict(parent, ownerId='Y', beforeLink='q1')]
    questions[1]['occurrences'] = {'min': 0}
    return form, {'questions': questions, 'elements': elements}


class ReviewPageTest(unittest.TestCase):
    def test_exact_order_and_local_scope(self):
        form, ledger = example()
        original = deepcopy((form, ledger))
        page = render('demo', 1, form, ledger)
        self.assertEqual((form, ledger), original)
        self.assertEqual(page, render('demo', 1, *original))
        root = html.fromstring(page.decode())
        self.assertEqual([e.text for e in root.xpath('//small[starts-with(text(),"linkId ")]/code')],
                         ['outer', 'inner', 'd1', 'd2', 'q1', 'q2'])
        self.assertIn(LOCAL_LISTS, root.text_content())
        group, sibling = root.xpath('//aside')
        self.assertIn('A › B › C › X', group.text_content())
        self.assertIn('Obligatorisk element hvis samlingen finnes', group.text_content())
        self.assertIn('A › B › C › Y', sibling.text_content())
        first, second = root.xpath('//article')
        self.assertEqual(sibling.getnext(), first)
        self.assertIn('Valgfritt svar · Obligatorisk element', first.text_content())
        self.assertIn('Valgfritt svar · Valgfritt element', second.text_content())
        for i, row in enumerate((first, second), 1):
            self.assertIn(f'Spørsmål S{i}', row.text_content())
            self.assertIn('Lik (A) › Lik (B)', row.text_content())
            self.assertEqual([e.text_content() for e in row.xpath('.//li')],
                             [f'Først Kode 0 · Lokal liste {i}', f'Sist Kode 1 · Lokal liste {i}'])

    def test_inert_text_and_exact_stylesheet(self):
        attack = """</title><img src=x><script>test</script><form><input></form>&"'<b>"""
        form, ledger = example()
        form['title'] = attack
        children = form['item'][0]['item'][0]['item']
        children[0].update(text=attack, linkId=attack)
        children[-1]['answerOption'][0]['valueCoding'].update(display=attack, code=attack)
        ledger['questions'][0]['questionId'] = attack
        ledger['elements'][0]['ownerId'] = attack
        page = render(attack, 1, form, ledger).decode()
        self.assertNotIn('hidden-', page)
        self.assertNotIn(attack, page)
        root = html.fromstring(page)
        self.assertIn(attack, root.find('.//title').text)
        self.assertEqual(root.find('.//aside/p').text, attack)
        self.assertTrue({e.tag for e in root.iter()} <= {
            'html', 'head', 'meta', 'style', 'title', 'body', 'header', 'main', 'section', 'aside', 'article',
            'div', 'strong', 'b', 'p', 'small', 'code', 'ul', 'li', 'h1', 'h2', 'h3', 'h4'})
        self.assertFalse(root.xpath('//*[@style or @src or @href]'))
        style, = root.xpath('//style/text()')
        token = b64encode(sha256(style.encode()).digest()).decode()
        policy, = root.xpath('//meta[@http-equiv="Content-Security-Policy"]/@content')
        self.assertEqual(policy, "default-src 'none'; base-uri 'none'; form-action 'none'; connect-src 'none'; "
                         f"script-src 'none'; style-src 'sha256-{token}'")

    def test_reject_changed_context(self):
        for change in ({'groupPath': ['Z', 'B']}, {'valueExistence': {'min': 1, 'max': 1}}):
            form, ledger = example()
            ledger['questions'][1].update(change)
            with self.assertRaises(ValueError):
                render('demo', 1, form, ledger)


if __name__ == '__main__':
    unittest.main()
