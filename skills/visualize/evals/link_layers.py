#!/usr/bin/env python3
"""Check in headless Chrome that a `back` link keeps the layers and points up.

Usage: link_layers.py   (uses link-layers.visual.json beside this script)

The fixture lists its entities bottom-up and has three `back` links from the lowest entity: one to a
neighbour that also has an ordinary link to it, one that closes a cycle, one to an entity with no
other link. On the overall diagram and in each section the upper end of every link stands above the
lower end, every link has one arrowhead, at the end it leads to, and no label covers the arrowhead of
a `back` link. The labels between the two neighbours are too long for one row.
Needs Google Chrome and network access for the Mermaid script and the fonts.
"""

import copy
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import visualize  # noqa: E402
from chrome_page import read_page  # noqa: E402

FIXTURE = Path(__file__).resolve().parent / 'link-layers.visual.json'
DIAGRAMS = """[...document.querySelectorAll('.diagram svg')].map(svg => ({
  tops: Object.fromEntries([...svg.querySelectorAll('g.node')].map(node =>
    [/-n_(.+)-\\d+$/.exec(node.id)[1], node.getBoundingClientRect().top])),
  arrows: [...svg.querySelectorAll('.edgePaths path')].map(path => {
    const style = getComputedStyle(path);
    const [start, end] = [0, path.getTotalLength()].map(at => path.getPointAtLength(at).y);
    const heads = [...(style.markerStart === 'none' ? [] : [start < end]), ...(style.markerEnd === 'none' ? [] : [end < start])];
    // Mermaid's own dotted line has 2px dots.
    return { heads: heads.map(isUp => (isUp ? 'up' : 'down')), dashed: parseFloat(style.strokeDasharray) > 2 };
  }),
  covered: [...svg.querySelectorAll('.edgePaths path')].filter(path => getComputedStyle(path).markerEnd === 'none').flatMap(path => {
    const head = path.getPointAtLength(0).matrixTransform(svg.getScreenCTM());
    return [...svg.querySelectorAll('span.edgeLabel')].filter(label => label.textContent.trim()).filter(label => {
      const box = label.getBoundingClientRect();
      // The arrowhead is 8px long.
      return head.x > box.left && head.x < box.right && head.y > box.top - 8 && head.y < box.bottom;
    }).map(label => label.textContent.trim());
  }),
}))"""


def main():
    doc = json.loads(FIXTURE.read_text(encoding='utf-8'))
    page = visualize.render(copy.deepcopy(doc))
    drawn = [doc['links']] + [visualize.section_graph(doc, section['entities'])[1] for section in doc['sections']]
    results = [('fixture passes check', not visualize.problems(doc), '; '.join(visualize.problems(doc)[:3]))]
    for place, links, diagram in zip(('on the overall diagram', 'in section 1', 'in section 2'), drawn, read_page(page, DIAGRAMS)):
        results += diagram_results(place, links, diagram)
    results += legend_results(doc, page)
    for name, passed, detail in results:
        print(f'{"PASS" if passed else "FAIL"}  {name}' + (f' — {detail}' if detail and not passed else ''))
    failed = sum(1 for _, passed, _ in results if not passed)
    print(f'{len(results) - failed}/{len(results)} passed')
    sys.exit(1 if failed else 0)


def diagram_results(place, links, diagram):
    ends = [(link['to'], link['from']) if link.get('back') else (link['from'], link['to']) for link in links]
    flipped = [f'{upper} is not above {lower}' for upper, lower in ends if diagram['tops'][upper] >= diagram['tops'][lower]]
    expected = [{'heads': ['up' if link.get('back') else 'down'], 'dashed': bool(link.get('back'))} for link in links]
    return [
        (f'the layers keep their order {place}', not flipped, '; '.join(flipped)),
        (f'a back link is dashed and points up {place}', diagram['arrows'] == expected, f'{diagram["arrows"]}'),
        (f'no label covers the arrowhead of a back link {place}', not diagram['covered'], '; '.join(diagram['covered'])),
    ]


def legend_results(doc, page):
    label = 'против слоёв'
    plain = {**doc, 'links': [link for link in doc['links'] if not link.get('back')]}
    return [
        ('the legend names the dashed link', label in page, ''),
        ('the legend is silent without a back link', label not in visualize.render(copy.deepcopy(plain)), ''),
    ]


if __name__ == '__main__':
    main()
