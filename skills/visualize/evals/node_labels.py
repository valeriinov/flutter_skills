#!/usr/bin/env python3
"""Check in headless Chrome that a node holds its whole label and lists no files.

Usage: node_labels.py   (uses node-labels.visual.json beside this script)

Two copies of the fixture are rendered, and a probe reads the box and the content of every node:
- one entity owns 40 files: its node in the section is as tall as on the overall diagram, and the
  tree under it shows all 40 files;
- `code` takes every length from 20 to 40 characters, with slashes and without: no label on the
  overall diagram, in a section or in a flow is larger than its box.
The pages fall back to a font narrower than the code font, so a box measured before the code font
loads is too small.
Needs Google Chrome and network access for the Mermaid script and the fonts.
"""

import copy
import json
import math
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import visualize  # noqa: E402
from chrome_page import read_page  # noqa: E402

FIXTURE = Path(__file__).resolve().parent / 'node-labels.visual.json'
FILE_COUNT = 40
CODES = [text[:length] for length in range(20, 41) for text in (
    'shop/orders, shop/filter, shop/status_list',
    'shop/orders/filter/statuses/status_list.dart',
    'shopOrdersFilterStatusesStatusListController',
    'магазин/заказы/фильтр/статусы/список_статусов',
)]
NODES = """{
  diagrams: [...document.querySelectorAll('.diagram')].map(diagram => [...diagram.querySelectorAll('g.node')].map(node => {
    const box = node.querySelector('foreignObject');
    const label = box.firstElementChild;
    return {
      id: node.id, text: label.textContent, width: box.width.baseVal.value, height: box.height.baseVal.value,
      contentWidth: label.scrollWidth, contentHeight: label.scrollHeight,
    };
  })),
  files: [...document.querySelectorAll('.sec-body')].map(body => body.querySelectorAll('.t-row.file').length),
}"""


def main():
    base = json.loads(FIXTURE.read_text(encoding='utf-8'))
    results = [('fixture passes check', not visualize.problems(base), '; '.join(visualize.problems(base)[:3]))]
    results += file_results(copy.deepcopy(base)) + code_results(copy.deepcopy(base))
    for name, passed, detail in results:
        print(f'{"PASS" if passed else "FAIL"}  {name}' + (f' — {detail}' if detail and not passed else ''))
    failed = sum(1 for _, passed, _ in results if not passed)
    print(f'{len(results) - failed}/{len(results)} passed')
    sys.exit(1 if failed else 0)


def file_results(doc):
    names = [f'part_{index:02}.dart' for index in range(FILE_COUNT)]
    doc['entities'][1]['files'] = [{'path': f'lib/shop/catalog/{name}', 'from': f'lib/catalog/{name}', 'status': 'moved'}
                                   for name in names]
    page = probe(doc)
    overview, section = ([node['height'] for node in nodes if '-n_catalog-' in node['id']] for nodes in page['diagrams'][:2])
    return [
        ('a node with 40 files is as tall as on the overall diagram', section == overview, f'{section} against {overview}'),
        ('the tree under it shows all 40 files', page['files'][1] == FILE_COUNT, f'{page["files"][1]} files'),
    ]


def code_results(doc):
    doc['entities'] = [{**doc['entities'][0], 'id': f'e{index}', 'code': code} for index, code in enumerate(CODES)]
    names = [entity['id'] for entity in doc['entities']]
    step = doc['sections'][1]['flow']['nodes'][0]
    doc['links'] = []
    doc['sections'][0]['entities'] = names
    doc['sections'][1]['flow'] = {'nodes': [{**step, 'id': name, 'entity': name} for name in names]}
    results = []
    for place, nodes in zip(('on the overall diagram', 'in a section', 'in a flow'), probe(doc)['diagrams']):
        cut = cut_labels(nodes)
        results.append((f'no label is cut {place}', len(nodes) == len(CODES) and not cut,
                        f'{len(cut)} of {len(nodes)}: ' + '; '.join(cut[:2])))
    return results


def cut_labels(nodes):
    return [f'"{node["text"]}" takes {node["contentWidth"]}×{node["contentHeight"]} in {node["width"]:g}×{node["height"]:g}'
            for node in nodes
            if node['contentWidth'] > math.ceil(node['width']) or node['contentHeight'] > math.ceil(node['height'])]


def probe(doc):
    return read_page(re.sub(r'(--f-mono: [^,;]+)[^;]*;', r"\1, 'Arial Narrow';", visualize.render(doc)), NODES)


if __name__ == '__main__':
    main()
