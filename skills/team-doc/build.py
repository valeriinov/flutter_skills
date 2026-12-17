"""Build or refresh a team document and check it.

python3 build.py <page.html> [<out.html>]

A page with %%STYLE%% / %%SCRIPT%% gets assets/doc.css and assets/doc.js inlined.
A built page gets the content of its <style data-team-doc> and <script data-team-doc>
replaced with the current assets. Each cell of a table.stack gets its column name in both
languages (data-label-en, data-label-uk) for the phone layout, so it needs no script. Out defaults to the input path. The checks run on the
result; on any error nothing is written and the exit code is 1.
"""
import html as htmllib
import re
import sys
from html.parser import HTMLParser
from pathlib import Path

HERE = Path(__file__).parent
CODE_LINK = re.compile(r'/(-/)?(blob|tree)/|\.(dart|kt|kts|swift|java|ts|tsx|py|go|rb|gradle)(#|\?|$)')
VOID = {'area', 'base', 'br', 'col', 'embed', 'hr', 'img', 'input', 'link', 'meta', 'source', 'track', 'wbr'}


class Node:
    def __init__(self, tag, attrs, parent):
        self.tag, self.attrs, self.parent, self.children = tag, dict(attrs), parent, []
        self.line = 0
        self.col = 0
        self.start_text = ''
        self.texts = []

    def classes(self):
        return (self.attrs.get('class') or '').split()

    def walk(self):
        yield self
        for c in self.children:
            yield from c.walk()

    def text(self):
        return ''.join(t if isinstance(t, str) else t.text() for t in self.texts)

    def has_link(self):
        return any((n.tag == 'a' and n.attrs.get('href')) or (n.tag == 'button' and 'data-go' in n.attrs) for n in self.walk())


class Tree(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.root = Node('#root', [], None)
        self.cur = self.root

    def handle_starttag(self, tag, attrs):
        node = Node(tag, attrs, self.cur)
        node.line, node.col = self.getpos()
        node.start_text = self.get_starttag_text()
        self.cur.children.append(node)
        self.cur.texts.append(node)
        if tag not in VOID:
            self.cur = node

    def handle_data(self, data):
        self.cur.texts.append(data)

    def handle_endtag(self, tag):
        n = self.cur
        while n.parent and n.tag != tag:
            n = n.parent
        if n.parent:
            self.cur = n.parent


def assemble(html):
    css = (HERE / 'assets/doc.css').read_text()
    js = (HERE / 'assets/doc.js').read_text()
    if '%%STYLE%%' in html:
        return label_stack_cells(html.replace('%%STYLE%%', css).replace('%%SCRIPT%%', js))
    html = re.sub(r'(<style data-team-doc>).*?(</style>)', lambda m: m.group(1) + css + m.group(2), html, count=1, flags=re.S)
    html = re.sub(r'(<script data-team-doc>).*?(</script>)', lambda m: m.group(1) + js + m.group(2), html, count=1, flags=re.S)
    return label_stack_cells(html)


def head_label(th, lang):
    part = next((n for n in th.walk() if n.attrs.get('data-l') == lang), None)
    return ' '.join((part or th).text().split())


def label_stack_cells(html):
    tree = Tree()
    tree.feed(html)
    starts = [0]
    for line in html.split('\n'):
        starts.append(starts[-1] + len(line) + 1)
    edits = []
    for table in (n for n in tree.root.walk() if n.tag == 'table' and 'stack' in n.classes()):
        heads = [n for n in table.walk() if n.tag == 'th' and any(a.tag == 'thead' for a in ancestors(n))]
        rows = [n for n in table.walk() if n.tag == 'tr' and 'more' not in n.classes() and any(a.tag == 'tbody' for a in ancestors(n))]
        for tr in rows:
            for i, td in enumerate(c for c in tr.children if c.tag == 'td'):
                th = heads[i] if i < len(heads) else None
                tag = re.sub(r'\s+data-label-(?:en|uk)="[^"]*"', '', td.start_text)
                labels = ''.join(f' data-label-{l}="{htmllib.escape(head_label(th, l) if th else "", quote=True)}"' for l in ('en', 'uk'))
                edits.append((starts[td.line - 1] + td.col, len(td.start_text), tag[:-1] + labels + '>'))
    for pos, size, text in sorted(edits, reverse=True):
        html = html[:pos] + text + html[pos + size:]
    return html


def check(html):
    errors = []
    if '%%' in html:
        errors.append('a %%STYLE%% or %%SCRIPT%% placeholder is left')
    if '<style data-team-doc>' not in html or '<script data-team-doc>' not in html:
        errors.append('no <style data-team-doc> or <script data-team-doc>')
    tree = Tree()
    tree.feed(html)
    nodes = list(tree.root.walk())
    html_node = next((n for n in nodes if n.tag == 'html'), None)
    switch = [n for n in nodes if 'data-set-lang' in n.attrs]
    radios = [n for n in switch if n.tag == 'input' and n.attrs.get('type') == 'radio' and n.attrs.get('id') == 'lang-' + n.attrs['data-set-lang']]
    if sorted(n.attrs['data-set-lang'] for n in radios) != ['en', 'uk'] or len(switch) != 2:
        errors.append('the language switch must be exactly the radio inputs #lang-en and #lang-uk with data-set-lang')
    if html_node is None or html_node.attrs.get('lang') not in ('en', 'uk'):
        errors.append('<html lang> must be en or uk: the primary language')
    elif [n.attrs['data-set-lang'] for n in radios if 'checked' in n.attrs] != [html_node.attrs['lang']]:
        errors.append('the radio of the <html lang> language, and only it, must be checked')
    for n in nodes:
        lang = n.attrs.get('data-l')
        if lang not in ('en', 'uk'):
            continue
        sibs = [c for c in n.parent.children]
        i = sibs.index(n)
        other = 'uk' if lang == 'en' else 'en'
        near = [s for s in (sibs[i - 1] if i else None, sibs[i + 1] if i + 1 < len(sibs) else None) if s is not None]
        if not any(s.attrs.get('data-l') == other for s in near):
            errors.append(f'line {n.line}: <{n.tag} data-l="{lang}"> has no {other} pair next to it')
    for n in nodes:
        cls = n.classes()
        cited = 'src' in cls or 'foot' in cls or (n.tag == 'li' and any('sources' in a.classes() for a in ancestors(n)))
        if cited and not n.has_link():
            errors.append(f'line {n.line}: a source without a link in <{n.tag} class="{" ".join(cls)}">')
        if n.tag == 'a' and CODE_LINK.search(n.attrs.get('href') or ''):
            errors.append(f'line {n.line}: <a> links to a repository file; the readers have no access to the code')
        if n.tag == 'a' and n.attrs.get('target') == '_blank' and 'noopener' not in (n.attrs.get('rel') or ''):
            errors.append(f'line {n.line}: <a target="_blank"> needs rel="noopener"')
        if n.tag in ('script', 'img', 'iframe') and re.match(r'https?:', n.attrs.get('src') or ''):
            errors.append(f'line {n.line}: <{n.tag}> loads a remote file; the page must be self-contained')
        if n.tag == 'link' and re.match(r'https?:', n.attrs.get('href') or ''):
            errors.append(f'line {n.line}: <link> loads a remote file; the page must be self-contained')
    return errors


def ancestors(n):
    while n.parent:
        n = n.parent
        yield n


def main():
    if len(sys.argv) not in (2, 3):
        sys.exit(__doc__)
    src = Path(sys.argv[1])
    out = Path(sys.argv[2]) if len(sys.argv) == 3 else src
    html = assemble(src.read_text())
    errors = check(html)
    if errors:
        print('\n'.join(errors))
        sys.exit(1)
    out.write_text(html)
    print(f'built {out}')


if __name__ == '__main__':
    main()
