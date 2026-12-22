#!/usr/bin/env python3
"""Check in headless Chrome that a comment on an arrow of the plan page names the ends of that arrow.

Usage: arrow_quotes.py   (uses cases/ok beside this script and flow-rules.visual.json of visualize)

A click on an arrow label opens the comment popup with the quote «from → to». The brief of cases/ok
gets three links: an ordinary one, a `back` link between the same two entities, and a `back` link
alone. The second brief is a flow with a `back` arrow.
Needs Google Chrome and network access for the Mermaid script and the fonts.
"""

import json
import shutil
import sys
import tempfile
from pathlib import Path

SKILL = Path(__file__).resolve().parent.parent
VISUALIZE_EVALS = SKILL.parent / 'visualize' / 'evals'
sys.path[:0] = [str(SKILL), str(VISUALIZE_EVALS)]
import plan_tool  # noqa: E402
from chrome_page import read_page  # noqa: E402

LINKS = [
    {'from': 'screen', 'to': 'csv', 'label': 'собирает текст'},
    {'from': 'csv', 'to': 'screen', 'label': 'показывает ошибку', 'back': True},
    {'from': 'share', 'to': 'screen', 'label': 'закрывает', 'back': True},
]
QUOTES = """[...document.querySelectorAll('section.overview g.edgeLabel')].filter(label => label.textContent.trim()).map(label => {
  label.dispatchEvent(new MouseEvent('click', { bubbles: true }));
  return `${label.textContent.trim()}: ${document.querySelector('#comment-popup .popup-quote').textContent}`;
})"""


def main():
    links_brief = {**json.loads((SKILL / 'evals/cases/ok/brief.json').read_text(encoding='utf-8')), 'links': LINKS}
    flow_brief = json.loads((VISUALIZE_EVALS / 'flow-rules.visual.json').read_text(encoding='utf-8'))
    results = [quote_result('a link', links_brief), quote_result('a flow arrow', flow_brief)]
    for name, passed, detail in results:
        print(f'{"PASS" if passed else "FAIL"}  {name}' + (f' — {detail}' if not passed else ''))
    failed = sum(1 for _, passed, _ in results if not passed)
    print(f'{len(results) - failed}/{len(results)} passed')
    sys.exit(1 if failed else 0)


def quote_result(kind, brief):
    names = {entity['id']: entity['name'] for entity in brief['entities']}
    names |= {node['id']: node['label'] for node in brief.get('flow', {}).get('nodes', [])}
    arrows = brief['flow']['edges'] if 'flow' in brief else brief['links']
    expected = [f'{arrow["label"]}: Схема · «{names[arrow["from"]]} → {names[arrow["to"]]}»' for arrow in arrows if arrow.get('label')]
    quotes = read_page(plan_page(brief), QUOTES)
    wrong = [f'{quote} instead of {right}' for quote, right in zip(quotes, expected) if quote != right]
    return f'a comment on {kind} names its ends', quotes == expected, '; '.join(wrong) or f'{len(quotes)} of {len(expected)} arrows'


def plan_page(brief):
    with tempfile.TemporaryDirectory() as folder:
        plan = Path(folder) / 'plan'
        shutil.copytree(SKILL / 'evals/cases/ok', plan)
        (plan / 'brief.json').write_text(json.dumps(brief, ensure_ascii=False), encoding='utf-8')
        return plan_tool.build_html(plan / 'plan.md', server=False)


if __name__ == '__main__':
    main()
