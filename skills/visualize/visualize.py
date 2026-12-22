#!/usr/bin/env python3
"""Check and render a visualize document (JSON) into a self-contained HTML page."""

import argparse
import base64
import html
import json
import re
import sys
from pathlib import Path

STATUSES = ('new', 'changed', 'same')
FILE_STATUSES = STATUSES + ('moved', 'deleted')
FILE_STATUS_ORDER = ('deleted', 'moved', 'new', 'changed', 'same')
FILE_BADGES = {'new': 'A', 'changed': 'M', 'moved': 'R', 'deleted': 'D'}
EDIT_MARKS = {'add': '+', 'change': '~', 'remove': '−', 'rename': '↺'}
EDIT_KINDS = tuple(EDIT_MARKS)
VIEW_TYPES = ('shape', 'table', 'steps', 'images')
MAX_OVERVIEW_NODES = 8
MAX_OVERVIEW_LINKS = 10
MAX_SECTION_NODES = 6
MAX_FLOW_EDGES = 7
MAX_OVERVIEW_FLOW_NODES = 10
MAX_OVERVIEW_FLOW_EDGES = 12
FLOW_KINDS = ('start', 'step', 'check', 'result', 'fail')
FLOW_GLYPHS = {'start': '▸ ', 'result': '✓ ', 'fail': '✕ '}
BACK_STYLE = 'stroke-width:1.8px,stroke-dasharray:6 4'
MAX_LABEL_CHARS = 40
MAX_LINK_WORDS = 3
MAX_BRANCH_LABEL_WORDS = 6
MAX_SENTENCE_WORDS = 25
MAX_TAKEAWAY_WORDS = 15
MAX_SECTIONS = 6
MAX_CONCEPT_SENTENCES = 5
MAX_OVERVIEW_BRANCHES = 1
VAGUE_VARIANT_RE = re.compile(r'(інакше|решта|і далі|иначе|остальн|и далее|\belse\b|otherwise|the rest|and later)', re.I)
MERMAID_URL = 'https://cdn.jsdelivr.net/npm/mermaid@11.4.1/dist/mermaid.min.js'
LATIN_RE = re.compile(r'[A-Za-z]')
SENTENCE_RE = re.compile(r'[.!?;]\s+')
HEX_RE = re.compile(r'^#[0-9A-Fa-f]{6}$')
UI_KEYS = ('new', 'changed', 'same', 'context', 'overview', 'files')
QUESTION_UI_KEYS = ('decide', 'question', 'recommend')
CYRILLIC_LANGS = ('ru', 'uk', 'be', 'bg', 'sr', 'mk', 'kk')
WIDE_LABELS = {
    'ru': {'swipe': 'Листайте вбок', 'full': 'Целиком'},
    'uk': {'swipe': 'Гортайте вбік', 'full': 'Повністю'},
    'en': {'swipe': 'Scroll sideways', 'full': 'Full screen'},
}
FLOW_LABELS = {
    'ru': {'start': 'вход', 'result': 'итог', 'fail': 'провал', 'back': 'возврат', 'against': 'против слоёв',
           'repo': 'Что меняется в репозитории'},
    'uk': {'start': 'вхід', 'result': 'підсумок', 'fail': 'збій', 'back': 'повернення', 'against': 'проти шарів',
           'repo': 'Що змінюється в репозиторії'},
    'en': {'start': 'entry', 'result': 'outcome', 'fail': 'failure', 'back': 'return', 'against': 'against the layers',
           'repo': 'What changes in the repository'},
}
CONCEPT_LABELS = {
    'ru': {'title': 'Концепт', 'open': 'Развернуть всё', 'close': 'Свернуть всё',
           'hint': 'Нажмите на файл, чтобы увидеть, что в нём изменится.'},
    'uk': {'title': 'Концепт', 'open': 'Розгорнути все', 'close': 'Згорнути все',
           'hint': 'Натисніть на файл, щоб побачити, що в ньому зміниться.'},
    'en': {'title': 'Concept', 'open': 'Expand all', 'close': 'Collapse all',
           'hint': 'Click a file to see what changes in it.'},
}
QUESTION_LABELS = {
    'ru': {'more': 'Подробнее', 'now': 'Сейчас.', 'problem': 'Проблема.', 'proposal': 'Предложение.',
           'recommended': 'рекомендую', 'pros_cons': 'Плюсы и минусы', 'pros': 'Плюсы', 'cons': 'Минусы'},
    'uk': {'more': 'Докладніше', 'now': 'Зараз.', 'problem': 'Проблема.', 'proposal': 'Пропозиція.',
           'recommended': 'рекомендую', 'pros_cons': 'Плюси й мінуси', 'pros': 'Плюси', 'cons': 'Мінуси'},
    'en': {'more': 'More', 'now': 'Now.', 'problem': 'Problem.', 'proposal': 'Proposal.',
           'recommended': 'recommended', 'pros_cons': 'Pros and cons', 'pros': 'Pros', 'cons': 'Cons'},
}
QUESTION_DETAIL_KEYS = ('now', 'problem', 'proposal')
MAX_GIST_SENTENCES = 2
MAX_OPTION_POINTS = 3


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command', choices=('check', 'render'))
    parser.add_argument('doc', type=Path)
    parser.add_argument('-o', '--output', type=Path)
    args = parser.parse_args()

    doc = json.loads(args.doc.read_text(encoding='utf-8'))
    found = problems(doc) + embed_images(doc, args.doc.parent)
    for problem in found:
        print(f'{args.doc}: {problem}', file=sys.stderr)
    if found:
        sys.exit(1)
    if args.command == 'check':
        print('ok')
        return

    output = args.output or args.doc.with_suffix('.html')
    output.write_text(render(doc), encoding='utf-8')
    print(output)


def embed_images(doc, base):
    """Inline every `images` view file as a data URI, so the page stays one file."""
    missing = []
    for section in doc.get('sections', []):
        for view in section.get('views', []):
            if view.get('type') != 'images':
                continue
            for item in view.get('items', []):
                path = base / item.get('src', '')
                if not path.is_file():
                    missing.append(f'image not found: {path}')
                    continue
                item['data'] = 'data:image/png;base64,' + base64.b64encode(path.read_bytes()).decode()
    return missing


# ---------------------------------------------------------------- check

def problems(doc):
    found = []
    entities = {entity['id']: entity for entity in doc.get('entities', [])}
    found += head_problems(doc)
    found += entity_problems(doc.get('entities', []))
    found += link_problems(doc.get('links', []), entities, doc.get('lang', 'ru') in CYRILLIC_LANGS)
    found += section_problems(doc, entities)
    found += overview_flow_problems(doc, entities)
    found += group_problems(doc)
    found += question_problems(doc)
    return found


def head_problems(doc):
    found = [f'missing "{key}"' for key in ('title', 'summary', 'concept', 'ui', 'sections') if key not in doc]
    if 'concept' in doc:
        found += concept_problems(doc['concept'])
    ui = doc.get('ui', {})
    found += [f'ui: missing "{key}"' for key in UI_KEYS if key not in ui]
    if doc.get('questions'):
        found += [f'ui: missing "{key}"' for key in QUESTION_UI_KEYS if key not in ui]
    if has_branch(doc) and 'branch' not in ui:
        found.append('ui: missing "branch"')
    return found


def concept_problems(concept):
    if not isinstance(concept, str) or not concept.strip():
        return ['concept must be a non-empty string']
    sentences = [sentence for sentence in SENTENCE_RE.split(concept.strip()) if sentence]
    found = []
    if len(sentences) > MAX_CONCEPT_SENTENCES:
        found.append(f'concept has {len(sentences)} sentences, limit {MAX_CONCEPT_SENTENCES}')
    found += [f'concept: a sentence over {MAX_SENTENCE_WORDS} words'
              for sentence in sentences if len(sentence.split()) > MAX_SENTENCE_WORDS]
    return found


def has_branch(doc):
    flows = [doc.get('flow') or {}] + [section.get('flow') or {} for section in doc.get('sections', [])]
    return any(node.get('kind') == 'check' for flow in flows for node in flow.get('nodes', []))


def entity_problems(entities):
    found = []
    seen = set()
    for entity in entities:
        name = entity.get('id', '?')
        if name in seen:
            found.append(f'entity {name}: duplicate id')
        seen.add(name)
        if entity.get('status') not in STATUSES:
            found.append(f'entity {name}: status must be one of {STATUSES}')
        for key in ('name', 'code', 'change'):
            if len(entity.get(key, '')) > MAX_LABEL_CHARS:
                found.append(f'entity {name}: {key} over {MAX_LABEL_CHARS} chars')
        if entity.get('status') != 'same' and not entity.get('change'):
            found.append(f'entity {name}: new or changed entity needs "change"')
        found += file_problems(f'entity {name}', entity.get('files', []))
    if len(entities) > MAX_OVERVIEW_NODES:
        found.append(f'{len(entities)} entities, limit {MAX_OVERVIEW_NODES}')
    return found


def file_problems(owner, files):
    found = []
    for file in files:
        where = f'{owner}: file {file.get("path")}'
        found += move_problems(where, file) if file.get('status') == 'moved' else path_problems(where, file)
        if file.get('status') not in FILE_STATUSES:
            found.append(f'{where} has no valid status')
        if file.get('status') not in ('same', 'moved') and not file.get('edits'):
            found.append(f'{where} is {file.get("status")} but has no "edits"')
        found += edit_problems(where, file.get('edits', []))
    return found


def path_problems(where, file):
    found = []
    if not all(file.get('path', '').split('/')):
        found.append(f'{where} is a folder or has an empty segment; name the files, not the folder')
    if file.get('from'):
        found.append(f'{where} has "from" but is not "moved"')
    return found


def move_problems(where, file):
    path, origin = file.get('path', ''), file.get('from', '')
    if not origin:
        return [f'{where} is moved but has no "from"']
    if path == origin:
        return [f'{where} is moved to the same path']
    if path.endswith('/') != origin.endswith('/'):
        return [f'{where}: "path" and "from" must both be files or both be folders with a trailing "/"']
    if not all(path.removesuffix('/').split('/') + origin.removesuffix('/').split('/')):
        return [f'{where}: "path" or "from" has an empty segment']
    return []


def edit_problems(where, edits):
    found = []
    for edit in edits:
        if edit.get('kind') not in EDIT_KINDS:
            found.append(f'{where}: edit kind must be one of {EDIT_KINDS}')
        if not edit.get('text'):
            found.append(f'{where}: edit has no "text"')
        if len(edit.get('text', '').split()) > MAX_TAKEAWAY_WORDS:
            found.append(f'{where}: edit text over {MAX_TAKEAWAY_WORDS} words')
    return found


def link_problems(links, entities, forbid_latin):
    found = []
    if len(links) > MAX_OVERVIEW_LINKS:
        found.append(f'{len(links)} links, limit {MAX_OVERVIEW_LINKS}')
    for link in links:
        label = link.get('label', '')
        where = f'link {link.get("from")} -> {link.get("to")}'
        found += [f'{where}: unknown entity {end}'
                  for end in (link.get('from'), link.get('to')) if end not in entities]
        if len(label.split()) > MAX_LINK_WORDS:
            found.append(f'{where}: label over {MAX_LINK_WORDS} words')
        if forbid_latin and LATIN_RE.search(label):
            found.append(f'{where}: label has Latin letters')
    return found


def section_problems(doc, entities):
    found = []
    covered = set()
    shown = []
    for index, section in enumerate(doc.get('sections', []), start=1):
        where = f'section {index}'
        own = section.get('entities', [])
        unknown = [name for name in own if name not in entities]
        found += [f'{where}: unknown entity {name}' for name in unknown]
        found += takeaway_problems(where, section.get('takeaway', ''))
        if section.get('flow'):
            found += flow_problems(where, section['flow'], entities)
            covered.update(node['entity'] for node in section['flow'].get('nodes', []) if node.get('entity'))
            continue
        if not own:
            found.append(f'{where}: no diagram; give it "entities" or a "flow"')
            continue
        if unknown:
            continue
        covered.update(own)
        if all(entities[name].get('status') == 'same' for name in own):
            found.append(f'{where}: entities are all "same"; a section draws a diagram only for what it creates or changes')
        nodes, _ = section_graph(doc, own)
        if len(nodes) > MAX_SECTION_NODES:
            found.append(f'{where}: diagram shows {len(nodes)} nodes with neighbours, limit {MAX_SECTION_NODES}')
        if frozenset(nodes) in shown:
            found.append(f'{where}: diagram repeats one already shown; drop "entities" or narrow them')
        shown.append(frozenset(nodes))
    for index, section in enumerate(doc.get('sections', []), start=1):
        where = f'section {index}'
        found += [problem for view in section.get('views', []) if view.get('type') == 'shape'
                  for problem in tree_problems(f'{where} · {view.get("title", "shape")}', view.get('root', {}))]
        found += line_problems(where, section.get('lines', []))
        if section.get('flow') and any(view.get('type') == 'steps' for view in section.get('views', [])):
            found.append(f'{where}: a "steps" view repeats the section flow; keep the order in the flow only')
        found += file_problems(where, section.get('files', []))
        found += [f'{where}: view type must be one of {VIEW_TYPES}'
                  for view in section.get('views', []) if view.get('type') not in VIEW_TYPES]
    found += [f'entity {name}: {entity["status"]} but in no section'
              for name, entity in entities.items()
              if entity.get('status') != 'same' and not entity.get('artifact') and name not in covered]
    return found


def overview_flow_problems(doc, entities):
    flow = doc.get('flow')
    if not flow:
        return [f'section {index}: its flow branches, so the document describes behaviour; '
                'draw the overall diagram as a "flow", not entities and links'
                for index, section in enumerate(doc.get('sections', []), start=1)
                if any(node.get('kind') == 'check' for node in section.get('flow', {}).get('nodes', []))]
    found = flow_problems('overview flow', flow, entities, MAX_OVERVIEW_FLOW_NODES, MAX_OVERVIEW_FLOW_EDGES)
    shown = {node.get('entity') for node in flow.get('nodes', [])}
    found += [f'entity {name}: {entity["status"]} but not on the overview flow'
              for name, entity in entities.items()
              if entity.get('status') != 'same' and not entity.get('artifact') and name not in shown]
    found += start_problems(flow)
    branches = [node for node in flow.get('nodes', []) if node.get('kind') == 'check']
    if len(branches) > MAX_OVERVIEW_BRANCHES:
        found.append(f'overview flow has {len(branches)} branches, limit {MAX_OVERVIEW_BRANCHES}; '
                     'draw the secondary one in its section and leave a note on the overview node')
    overview_keys = {flow_node_key(node) for node in flow.get('nodes', [])}
    for index, section in enumerate(doc.get('sections', []), start=1):
        section_flow = section.get('flow')
        if section_flow and {flow_node_key(node) for node in section_flow.get('nodes', [])} <= overview_keys:
            found.append(f'section {index}: its flow only repeats overview nodes; zoom in with at least one node of its own')
    overview_notes = {node['note'] for node in flow.get('nodes', []) if node.get('note')}
    for index, section in enumerate(doc.get('sections', []), start=1):
        found += [f'section {index}: node {node["id"]} repeats the overview note "{node["note"]}"; '
                  'a section node adds what the overview does not show'
                  for node in section.get('flow', {}).get('nodes', []) if node.get('note') in overview_notes]
    overview_variants = {edge.get('label') for edge in branch_edges(flow)}
    for index, section in enumerate(doc.get('sections', []), start=1):
        repeated = sorted(overview_variants & {edge.get('label') for edge in branch_edges(section.get('flow', {}))})
        if repeated:
            found.append(f'section {index}: redraws the overview branch ({", ".join(repeated)}); '
                         'start from one overview node and branch on something the overview does not')
        own = section.get('entities', [])
        if not section.get('flow') and own and set(own) <= shown:
            found.append(f'section {index}: its entity diagram only shows overview nodes; give it a "flow" that zooms in')
    for index, section in enumerate(doc.get('sections', []), start=1):
        if not shown & set(section_entities(section)):
            found.append(f'section {index}: none of its entities is on the overview flow; '
                         'the overview must cover every section')
    return found


def start_problems(flow):
    nodes = flow.get('nodes', [])
    targets = {edge.get('to') for edge in flow.get('edges', []) if not edge.get('hidden')}
    found = []
    if not any(node.get('kind') == 'start' for node in nodes):
        found.append('overview flow has no "start" node; mark the action that begins the flow')
    for node in nodes:
        name = node.get('id', '?')
        if node.get('kind') == 'start' and name in targets:
            found.append(f'overview flow: start {name} has an incoming arrow; a start only begins the flow')
        if node.get('kind') != 'start' and name not in targets:
            found.append(f'overview flow: node {name} has no incoming arrow; make it a "start" '
                         'or a note on the step it feeds')
    return found


def branch_edges(flow):
    branches = {node['id'] for node in flow.get('nodes', []) if node.get('kind') == 'check'}
    return [edge for edge in flow.get('edges', []) if edge.get('from') in branches]


def flow_node_key(node):
    return f'{node.get("entity", "")}|{node.get("label", "")}'


def section_entities(section):
    flow_entities = [node['entity'] for node in section.get('flow', {}).get('nodes', []) if node.get('entity')]
    return list(dict.fromkeys(section.get('entities', []) + flow_entities))


def flow_problems(where, flow, entities, max_nodes=MAX_SECTION_NODES, max_edges=MAX_FLOW_EDGES):
    found = []
    nodes = flow.get('nodes', [])
    ids = [node.get('id') for node in nodes]
    if len(nodes) > max_nodes:
        found.append(f'{where}: flow has {len(nodes)} nodes, limit {max_nodes}')
    if len(flow.get('edges', [])) > max_edges:
        found.append(f'{where}: flow has {len(flow["edges"])} arrows, limit {max_edges}')
    for node in nodes:
        name = node.get('id', '?')
        if node.get('entity') and node['entity'] not in entities:
            found.append(f'{where}: flow node {name} names unknown entity {node["entity"]}')
        if entities.get(node.get('entity'), {}).get('artifact'):
            found.append(f'{where}: flow node {name} is an artifact; a file, link or config takes no step')
        if not node.get('entity') and not node.get('label'):
            found.append(f'{where}: flow node {name} needs "label" or "entity"')
        if visible_length(node.get('label', '')) > MAX_LABEL_CHARS or visible_length(node.get('note', '')) > MAX_LABEL_CHARS:
            found.append(f'{where}: flow node {name} label or note over {MAX_LABEL_CHARS} chars')
        if node.get('kind', 'step') not in FLOW_KINDS:
            found.append(f'{where}: flow node {name} kind must be one of {FLOW_KINDS}')
        if node.get('status', 'same') not in STATUSES:
            found.append(f'{where}: flow node {name} status must be one of {STATUSES}')
    kinds = {node.get('id'): node.get('kind', 'step') for node in nodes}
    for edge in flow.get('edges', []):
        found += [f'{where}: flow arrow names unknown node {end}'
                  for end in (edge.get('from'), edge.get('to')) if end not in ids]
        found += arrow_label_problems(where, edge, kinds)
    return found


def arrow_label_problems(where, edge, kinds):
    label = edge.get('label', '')
    if kinds.get(edge.get('from')) == 'check':
        if VAGUE_VARIANT_RE.search(label):
            return [f'{where}: variant "{label}" is vague; name the exact values it covers']
        if len(label.split()) > MAX_BRANCH_LABEL_WORDS:
            return [f'{where}: flow arrow label "{label}" over {MAX_BRANCH_LABEL_WORDS} words']
        return []
    if is_side_arrow(edge, kinds):
        if len(label.split()) > MAX_LINK_WORDS:
            return [f'{where}: flow arrow label "{label}" over {MAX_LINK_WORDS} words']
        return []
    if label:
        return [f'{where}: arrow {edge.get("from")} → {edge.get("to")} has label "{label}"; a plain arrow '
                'means "then", so drop it, or mark a return with "back": true']
    return []


def is_side_arrow(edge, kinds):
    return bool(edge.get('back')) or kinds.get(edge.get('to')) == 'fail'


def visible_length(text):
    return len(text.replace('`', ''))


def tree_problems(where, node):
    found = []
    name = node.get('name', '?')
    if '·' in name and (node.get('status') != 'same' or node.get('example')):
        found.append(f'{where}: "{name}" merges fields that are not all unchanged; one node per field')
    if node.get('status') == 'changed' and not node.get('values') and not node.get('children'):
        found.append(f'{where}: "{name}" is changed but shows no new values or children; list them in "values"')
    for value in node.get('values', []):
        if value.get('status', 'same') not in STATUSES:
            found.append(f'{where}: value {value.get("value")} has no valid status')
    for child in node.get('children', []):
        found += tree_problems(where, child)
    return found


def takeaway_problems(where, takeaway):
    if not takeaway:
        return [f'{where}: missing "takeaway"']
    if len(takeaway.split()) > MAX_TAKEAWAY_WORDS:
        return [f'{where}: takeaway over {MAX_TAKEAWAY_WORDS} words']
    return []


def group_problems(doc):
    sections = doc.get('sections', [])
    groups = doc.get('groups', [])
    if len(sections) > MAX_SECTIONS:
        return [f'{len(sections)} sections, limit {MAX_SECTIONS}; merge sections that share a topic']
    if groups:
        return ['"groups" are not used; at most 6 sections, merge the ones that share a topic']
    return []


def question_problems(doc):
    found = []
    for index, question in enumerate(doc.get('questions', []), start=1):
        where = f'question {index}'
        found += [f'{where}: missing "{key}"' for key in ('title', 'gist', 'details', 'options', 'recommendation')
                  if not question.get(key)]
        found += [f'{where}: "details" missing "{key}"' for key in QUESTION_DETAIL_KEYS
                  if question.get('details') and not question['details'].get(key)]
        sentences = [sentence for sentence in SENTENCE_RE.split(question.get('gist', '').strip()) if sentence]
        if len(sentences) > MAX_GIST_SENTENCES:
            found.append(f'{where}: "gist" has {len(sentences)} sentences, limit {MAX_GIST_SENTENCES}; '
                         f'move the rest to "details"')
        options = question.get('options', [])
        if len(options) < 2:
            found.append(f'{where}: needs at least 2 options')
        for option in options:
            found += option_problems(where, option)
        keys = [option.get('key') for option in options]
        if question.get('recommendation', {}).get('key') not in keys:
            found.append(f'{where}: recommendation key must be one of {keys}')
    return found


def option_problems(where, option):
    where = f'{where}: option {option.get("key")}'
    found = [f'{where} missing "{key}"' for key in ('key', 'text', 'consequence') if not option.get(key)]
    if not option.get('pros'):
        found.append(f'{where} has no "pros"; an option with no real advantage is not offered')
    found += [f'{where}: {len(option.get(key, []))} "{key}", limit {MAX_OPTION_POINTS}'
              for key in ('pros', 'cons') if len(option.get(key, [])) > MAX_OPTION_POINTS]
    return found


def line_problems(where, lines):
    found = []
    for line in lines:
        for sentence in SENTENCE_RE.split(line.get('text', '')):
            if len(sentence.split()) > MAX_SENTENCE_WORDS:
                found.append(f'{where}: "{line.get("label")}" has a sentence over {MAX_SENTENCE_WORDS} words')
    return found


# ---------------------------------------------------------------- graph

def section_graph(doc, own):
    """Own entities plus every entity one link away; links touching an own entity."""
    own = set(own)
    links = [link for link in doc.get('links', []) if link['from'] in own or link['to'] in own]
    nodes = set(own)
    for link in links:
        nodes.update((link['from'], link['to']))
    return nodes, links


def mermaid_source(doc, node_ids, links, direction, own=None):
    entities = [entity for entity in doc.get('entities', []) if entity['id'] in node_ids]
    lines = [f'flowchart {direction}']
    for entity in entities:
        is_context = own is not None and entity['id'] not in own
        css_class = 'context' if is_context else entity['status']
        label = node_label(entity, is_context)
        lines.append(f'  {node_id(entity["id"])}["{label}"]:::{css_class}')
    # Mermaid ranks nodes by the direction of an arrow, so a back link is drawn from its upper entity
    # and keeps only the arrowhead at that end.
    for link in links:
        start, arrow, end = (link['to'], '<-.->', link['from']) if link.get('back') else (link['from'], '-->', link['to'])
        lines.append(f'  {node_id(start)} {arrow}|{edge_text(mermaid_text(link["label"]))}| {node_id(end)}')
    back = [str(index) for index, link in enumerate(links) if link.get('back')]
    lines += [f'  linkStyle {",".join(back)} marker-end:none,{BACK_STYLE}'] if back else []
    return '\n'.join(lines)


def node_label(entity, is_context):
    parts = [f'<b>{mermaid_text(entity["name"])}</b>']
    if entity.get('code'):
        parts.append(f"<span class='n-code'>{code_text(entity['code'])}</span>")
    if is_context:
        return '<br/>'.join(parts)
    if entity.get('change'):
        parts.append(f"<span class='n-change'>{mermaid_text(entity['change'])}</span>")
    return '<br/>'.join(parts)


FLOW_SHAPES = {'start': ('(["', '"])'), 'step': ('["', '"]'), 'check': ('{{"', '"}}'),
               'result': ('(["', '"])'), 'fail': ('(["', '"])')}


def flow_source(doc, flow, with_code=True):
    by_id = {entity['id']: entity for entity in doc.get('entities', [])}
    lines = ['flowchart TD']
    starts = [node for node in flow['nodes'] if node.get('kind') == 'start']
    if len(starts) > 1:
        lines += ['  subgraph starts [" "]', '    direction LR']
        lines += [f'  {flow_node_source(node, by_id, with_code)}' for node in starts]
        lines += ['  end', '  style starts fill:transparent,stroke:transparent']
    lines += [flow_node_source(node, by_id, with_code) for node in flow['nodes']
              if len(starts) < 2 or node.get('kind') != 'start']
    lines += [f'  style {node_id(node["id"])} stroke:OK_STROKE,stroke-width:2.2px' for node in flow['nodes']
              if node.get('kind') == 'result' and flow_node_status(node, by_id) != 'same']
    kinds = {node['id']: node.get('kind', 'step') for node in flow['nodes']}
    styles = {'stroke:BRANCH_STROKE,stroke-width:1.8px': [], 'stroke:FAIL_STROKE,stroke-width:1.6px': [], BACK_STYLE: []}
    for index, edge in enumerate(flow.get('edges', [])):
        if edge.get('hidden'):
            lines.append(f'  {node_id(edge["from"])} ~~~ {node_id(edge["to"])}')
            continue
        from_branch = kinds.get(edge['from']) == 'check'
        if from_branch:
            styles['stroke:BRANCH_STROKE,stroke-width:1.8px'].append(str(index))
        if kinds.get(edge['to']) == 'fail':
            styles['stroke:FAIL_STROKE,stroke-width:1.6px'].append(str(index))
        if edge.get('back') and not from_branch:
            styles[BACK_STYLE].append(str(index))
        text = edge_text(flow_text(edge.get('label', '')))
        if text and from_branch:
            text = f"<span class='n-branch'>{text}</span>"
        label = f'|{text}|' if text else ''
        arrow = '-.->' if is_side_arrow(edge, kinds) else '-->'
        lines.append(f'  {node_id(edge["from"])} {arrow}{label} {node_id(edge["to"])}')
    lines += [f'  linkStyle {",".join(indexes)} {style}' for style, indexes in styles.items() if indexes]
    return '\n'.join(lines)


def flow_node_source(node, by_id, with_code):
    entity = by_id.get(node.get('entity'))
    kind = node.get('kind', 'step')
    parts = [f'<b>{FLOW_GLYPHS.get(kind, "")}{flow_text(node.get("label") or entity["name"])}</b>']
    if with_code and entity and entity.get('code'):
        parts.append(f"<span class='n-code'>{code_text(entity['code'])}</span>")
    if node.get('note'):
        parts.append(f"<span class='n-change'>{flow_text(node['note'])}</span>")
    open_shape, close_shape = FLOW_SHAPES[kind]
    return f'  {node_id(node["id"])}{open_shape}{"<br/>".join(parts)}{close_shape}:::{flow_node_class(node, by_id)}'


def flow_node_class(node, by_id):
    kind = node.get('kind', 'step')
    status = flow_node_status(node, by_id)
    if kind == 'check':
        return 'branch'
    if kind in ('result', 'fail') and status == 'same':
        return 'ok' if kind == 'result' else 'fail'
    return status


def flow_node_status(node, by_id):
    return node.get('status') or by_id.get(node.get('entity'), {}).get('status', 'same')


def node_id(name):
    return f'n_{name}'


def flow_text(value):
    return re.sub(r'`([^`]+)`', r"<span class='n-code'>\1</span>", mermaid_text(value))


def code_text(value):
    return re.sub(r'([./])', '\\1\u200b', mermaid_text(value))


def edge_text(value):
    return re.sub(r'[()\[\]{}|]', lambda match: f'#{ord(match.group())};', value)


def mermaid_text(value):
    return value.replace('"', '#quot;').replace('<', '#lt;').replace('>', '#gt;')


# ---------------------------------------------------------------- html

def render(doc):
    body = [
        f'<header><h1>{inline(doc["title"])}</h1><p class="summary">{inline(doc["summary"])}</p></header>',
        overview(doc),
        concept_html(doc),
        sections_html(doc),
        questions_html(doc),
    ]
    replacements = {
        '__LANG__': html.escape(doc.get('lang', 'ru')),
        '__TITLE__': html.escape(doc['title']),
        '__CSS__': f':root {{{TOKENS_CSS}}}\n{PAGE_CSS}{scoped_css(".visual")}',
        '__MERMAID_URL__': MERMAID_URL,
        '__RUNTIME__': RUNTIME_JS,
        '__SECTIONS__': json.dumps(sections_by_overview_node(doc)).replace('<', '\\u003c'),
        '__BODY__': '\n'.join(body),
    }
    page = PAGE
    for key, value in replacements.items():
        page = page.replace(key, value)
    return page


def scoped_css(scope):
    """VISUAL_CSS with every selector prefixed by `scope`, so the page can sit inside another one."""
    rules = re.findall(r'([^{}]+)\{([^{}]*)\}', VISUAL_CSS)
    return '\n'.join(f'{", ".join(f"{scope} {part}" for part in selector_parts(head))} {{{body}}}'
                     for head, body in rules)


def selector_parts(head):
    parts, depth, current = [], 0, ''
    for char in head.strip():
        depth += {'(': 1, ')': -1}.get(char, 0)
        if char == ',' and depth == 0:
            parts.append(current.strip())
            current = ''
            continue
        current += char
    return parts + [current.strip()]


def questions_html(doc):
    questions = doc.get('questions', [])
    if not questions:
        return ''
    ui = doc['ui']
    labels = QUESTION_LABELS.get(doc.get('lang', 'ru'), QUESTION_LABELS['en'])
    cards = [question_card(ui, labels, index, question) for index, question in enumerate(questions, start=1)]
    return f'<section id="decide"><h2>{html.escape(ui["decide"])}</h2>{"".join(cards)}</section>'


def question_card(ui, labels, index, question):
    recommended = question['recommendation']['key']
    options = ''.join(option_item(labels, option, option['key'] == recommended) for option in question['options'])
    return (f'<div class="h2-block decision"><h3>{html.escape(ui["question"])} {index} · {inline(question["title"])}</h3>'
            f'<p>{inline(question["gist"])}</p>{question_details(labels, question)}<ul class="options">{options}</ul>'
            f'<p class="recommendation"><span class="point-label">{html.escape(ui["recommend"])}:</span>'
            f'{html.escape(recommended)} — {inline(question["recommendation"].get("why", ""))}</p></div>')


def question_details(labels, question):
    details = question.get('details', {})
    paragraphs = ''.join(f'<p><b>{html.escape(labels[key])}</b> {inline(details[key])}</p>'
                         for key in QUESTION_DETAIL_KEYS if details.get(key))
    if not paragraphs:
        return ''
    return f'<details class="q-more"><summary>{html.escape(labels["more"])}</summary>{paragraphs}</details>'


def option_item(labels, option, recommended):
    badge = f'<span class="badge-rec">{html.escape(labels["recommended"])}</span>' if recommended else ''
    return (f'<li class="{"recommended" if recommended else ""}">'
            f'<b>{html.escape(option["key"])} · {inline(option["text"])}{badge}</b>'
            f'<span class="consequence">{inline(option["consequence"])}</span>{pros_and_cons(labels, option)}</li>')


def pros_and_cons(labels, option):
    pros = option.get('pros', [])
    cons = option.get('cons', [])
    if not pros and not cons:
        return ''
    lists = ''.join(f'<div class="pc-head">{html.escape(labels[key])}</div><ul>{"".join(f"<li>{inline(point)}</li>" for point in points)}</ul>'
                    for key, points in (('pros', pros), ('cons', cons)) if points)
    return (f'<details class="pc"><summary>{html.escape(labels["pros_cons"])}'
            f' <span class="n">+{len(pros)} / −{len(cons)}</span></summary>{lists}</details>')


def sections_html(doc):
    return ''.join(section_html(doc, index, section) for index, section in enumerate(doc['sections'], start=1))


def sections_by_overview_node(doc):
    by_entity = sections_by_entity(doc)
    if not doc.get('flow'):
        return by_entity
    return {node['id']: by_entity.get(node.get('entity'), []) for node in doc['flow']['nodes']}


def sections_by_entity(doc):
    mapping = {}
    for index, section in enumerate(doc['sections'], start=1):
        for name in section_entities(section):
            mapping.setdefault(name, []).append(f's-{index}')
    return mapping


def legend(doc, flow=None):
    ui = doc['ui']
    keys = ('new', 'changed', 'same', 'branch') if has_branch(doc) else ('new', 'changed', 'same')
    items = [f'<span class="{key}">{html.escape(ui[key])}</span>' for key in keys]
    shapes = flow_labels(doc)
    kinds = {node.get('kind', 'step') for node in (flow or {}).get('nodes', [])}
    if any(edge.get('back') for edge in (flow or {}).get('edges', [])):
        kinds.add('back')
    items += [f'<span class="{key}">{html.escape(FLOW_GLYPHS.get(key, ""))}{html.escape(shapes[key])}</span>'
              for key in ('start', 'result', 'fail', 'back') if key in kinds]
    if not flow and any(link.get('back') for link in doc.get('links', [])):
        items.append(f'<span class="back">{html.escape(shapes["against"])}</span>')
    return f'<div class="legend">{"".join(items)}</div>'


def flow_labels(doc):
    return FLOW_LABELS.get(doc.get('lang', 'ru'), FLOW_LABELS['en'])


def artifacts_html(doc):
    artifacts = [entity for entity in doc.get('entities', []) if entity.get('artifact') and entity['status'] != 'same']
    if not doc.get('flow') or not artifacts:
        return ''
    rows = ''.join(f'<div class="art-row"><span class="mark {entity["status"]}"></span>'
                   f'<span class="art-name">{inline(entity["name"])}'
                   + (f' <code>{html.escape(entity["code"])}</code>' if entity.get('code') else '')
                   + f'</span><span class="art-arrow">→</span><span>{inline(entity["change"])}</span></div>'
                   for entity in artifacts)
    return f'<div class="artifacts"><div class="eyebrow">{html.escape(flow_labels(doc)["repo"])}</div>{rows}</div>'


def overview(doc):
    if not doc.get('entities'):
        return ''
    if doc.get('flow'):
        source = flow_source(doc, doc['flow'], with_code=False)
    else:
        node_ids = {entity['id'] for entity in doc['entities']}
        source = mermaid_source(doc, node_ids, doc.get('links', []), 'TD')
    ui = doc['ui']
    return (f'<section class="overview"><h2>{html.escape(ui["overview"])}</h2>'
            f'{diagram(source, wide_labels(doc))}{legend(doc, doc.get("flow"))}{artifacts_html(doc)}</section>'
            '<div class="zoom" hidden><button type="button" class="zoom-close" aria-label="close">×</button>'
            '<div class="zoom-body"></div></div>')


def section_html(doc, index, section):
    own = section.get('entities', [])
    parts = []
    top = []
    if section.get('flow'):
        top.append(diagram(flow_source(doc, section['flow']), wide_labels(doc)))
    elif own:
        nodes, links = section_graph(doc, own)
        top.append(diagram(mermaid_source(doc, nodes, links, 'TD', own=set(own)), wide_labels(doc)))
    if section.get('lines'):
        top.append(lines_html(section['lines']))
    parts.append(''.join(top))
    parts.append(files_tree_html(doc, section_files(doc, section)))
    parts += [view_html(view) for view in section.get('views', [])]
    summary = (f'<summary><span class="sec-head"><span class="sec-title">{index}. {inline(section["title"])}</span>'
               f'<span class="takeaway">{inline(section["takeaway"])}</span></span></summary>')
    return f'<details class="sec" id="s-{index}">{summary}<div class="sec-body">{"".join(parts)}</div></details>'


def diagram(source, labels):
    wide = (f'<div class="diagram-wide" hidden><span>{html.escape(labels["swipe"])}</span>'
            f'<button type="button" class="diagram-full">{html.escape(labels["full"])}</button></div>')
    return f'<div class="diagram"><pre class="mermaid-src">{html.escape(source)}</pre></div>{wide}'


def wide_labels(doc):
    return WIDE_LABELS.get(doc.get('lang', 'ru'), WIDE_LABELS['en'])


def lines_html(lines):
    rows = [f'<p><span class="point-label">{inline(line["label"])}:</span> {inline(line["text"])}</p>'
            for line in lines]
    return f'<div class="lines">{"".join(rows)}</div>'


def section_files(doc, section):
    by_id = {entity['id']: entity for entity in doc.get('entities', [])}
    flow_entities = [node['entity'] for node in section.get('flow', {}).get('nodes', []) if node.get('entity')]
    names = dict.fromkeys(section.get('entities', []) + flow_entities)
    files = [file for name in names for file in by_id[name].get('files', [])]
    return files + section.get('files', [])


def concept_html(doc):
    if not doc.get('concept'):
        return ''
    files = [file for entity in doc.get('entities', []) for file in entity.get('files', [])]
    files += [file for section in doc.get('sections', []) for file in section.get('files', [])]
    title = html.escape(concept_labels(doc)['title'])
    summary = f'<summary><span class="sec-head"><span class="sec-title">{title}</span></span></summary>'
    body = f'<p class="concept-text">{inline(doc["concept"])}</p>{files_tree_html(doc, files)}'
    return f'<details class="sec concept">{summary}<div class="sec-body">{body}</div></details>'


def concept_labels(doc):
    return CONCEPT_LABELS.get(doc.get('lang', 'ru'), CONCEPT_LABELS['en'])


def files_tree_html(doc, files):
    files = [file for file in files if file['status'] != 'same']
    if not files:
        return ''
    labels = concept_labels(doc)
    merged = merged_files(files)
    stats = ''.join(f'<span class="stat {status}">{mark}{count}</span>'
                    for status, mark in (('new', '+'), ('changed', '~'), ('moved', '→'), ('deleted', '−'))
                    if (count := sum(file['status'] == status for file in merged)))
    summary = (f'<summary><span class="pm"></span>{html.escape(doc["ui"]["files"])}'
               f'<span class="stats">{stats}</span></summary>')
    tools = (f'<div class="tree-tools"><button type="button" data-act="open">{html.escape(labels["open"])}</button>'
             f'<button type="button" data-act="close">{html.escape(labels["close"])}</button></div>')
    hint = (f'<div class="fdetail-hint">{html.escape(labels["hint"])}</div>'
            if any(file_edits(file) for file in merged) else '')
    tree = f'<div class="tree-root">{dir_html(file_tree(merged))}</div>'
    return f'<details class="ftree" open>{summary}{tools}{tree}{hint}<div class="fdetail" hidden></div></details>'


def merged_files(files):
    origins = {file['path']: file['from'] for file in files if file.get('from')}
    by_path = {}
    for file in files:
        origin = file.get('from') or origins.get(file['path'])
        known = by_path.setdefault((file['path'], origin), {'path': file['path'], 'status': file['status'], 'edits': []})
        known['status'] = min(known['status'], file['status'], key=file_status_rank)
        known['edits'] += file.get('edits', [])
        if origin:
            known['from'] = origin
    return list(by_path.values())


def file_status_rank(status):
    return FILE_STATUS_ORDER.index(status) if status in FILE_STATUS_ORDER else len(FILE_STATUS_ORDER)


def file_tree(files):
    root = {'dirs': {}, 'files': []}
    for file in files:
        *folders, name = split_path(file['path'])
        node = root
        for folder in folders:
            node = node['dirs'].setdefault(folder, {'dirs': {}, 'files': []})
        node['files'].append({**file, 'name': name})
    return root


def split_path(path):
    parts = path.removesuffix('/').split('/')
    return parts[:-1] + [parts[-1] + '/'] if path.endswith('/') else parts


def dir_html(node):
    rows = []
    for name, child in sorted(node['dirs'].items()):
        while not child['files'] and len(child['dirs']) == 1:
            (sub, child), = child['dirs'].items()
            name = f'{name}/{sub}'
        rows.append(f'<li><details class="dir" open><summary class="t-row"><span class="pm"></span>{DIR_ICON}'
                    f'<span class="d-name">{html.escape(name)}</span><span class="count">{file_count(child)}</span>'
                    f'</summary>{dir_html(child)}</details></li>')
    rows += [file_html(file) for file in sorted(node['files'], key=lambda file: file['name'])]
    return f'<ul>{"".join(rows)}</ul>'


def file_count(node):
    return len(node['files']) + sum(file_count(child) for child in node['dirs'].values())


def file_html(file):
    status = file['status']
    badge = f'<span class="badge {status}">{FILE_BADGES[status]}</span>' if status in FILE_BADGES else ''
    edits = file_edits(file)
    focus = ' tabindex="0"' if edits else ''
    icon = DIR_ICON if file['path'].endswith('/') else FILE_ICON
    row = (f'<div class="t-row file"{focus}><span class="pm leaf"></span>{icon}'
           f'<span class="f-name {status}">{html.escape(file["name"])}</span>{origin_html(file)}{badge}</div>')
    if not edits:
        return f'<li>{row}</li>'
    edits = ''.join(f'<li><span class="kind {html.escape(edit.get("kind", ""))}">'
                    f'{EDIT_MARKS.get(edit.get("kind"), "")}</span>'
                    f'<span>{inline(edit.get("text", ""))}</span></li>' for edit in edits)
    return f'<li>{row}<ul class="edits" hidden>{edits}</ul></li>'


def file_edits(file):
    if not file.get('from'):
        return file['edits']
    return [{'kind': 'rename', 'text': f'`{file["from"]}` → `{file["path"]}`'}] + file['edits']


def origin_html(file):
    if not file.get('from'):
        return ''
    *folders, name = split_path(file['from'])
    *new_folders, new_name = split_path(file['path'])
    if folders == new_folders:
        origin = name
    elif name == new_name:
        origin = '/'.join(folders) + '/'
    else:
        origin = file['from']
    return f'<span class="f-from">← {html.escape(origin)}</span>'


def view_html(view):
    title = f'<div class="eyebrow">{inline(view["title"])}</div>' if view.get('title') else ''
    if view['type'] == 'images':
        return images_html(view)
    body = {'shape': shape_html, 'table': table_html, 'steps': steps_html}[view['type']](view)
    return f'<div class="view {view["type"]}">{title}{body}</div>'


def images_html(view):
    figures = ''.join(f'<figure><img src="{item["data"]}" alt="{html.escape(item.get("caption", ""))}">'
                      f'<figcaption>{inline(item.get("caption", ""))}</figcaption></figure>'
                      for item in view['items'])
    return (f'<details class="view images"><summary class="eyebrow">{inline(view.get("title", ""))}</summary>'
            f'<div class="shots">{figures}</div></details>')


def shape_html(view):
    return f'<ul class="tree">{tree_node(view["root"])}</ul>'


def tree_node(node):
    status = node.get('status', 'same')
    parts = [f'<span class="mark {status}"></span><code class="field">{html.escape(node["name"])}</code>']
    if node.get('type'):
        parts.append(f'<span class="type">{html.escape(node["type"])}</span>')
    if node.get('example'):
        parts.append(f'<span class="example">{value_html(node["example"])}</span>')
    if node.get('note'):
        parts.append(f'<span class="note">{inline(node["note"])}</span>')
    if node.get('values'):
        chips = ''.join(f'<span class="value {value.get("status", "same")}"><code>{html.escape(value["value"])}</code>'
                        + (f'<span class="value-note">{inline(value["note"])}</span>' if value.get('note') else '')
                        + '</span>' for value in node['values'])
        parts.append(f'<div class="values">{chips}</div>')
    children = ''.join(tree_node(child) for child in node.get('children', []))
    nested = f'<ul>{children}</ul>' if children else ''
    return f'<li class="{status}"><div class="row">{"".join(parts)}</div>{nested}</li>'


def table_html(view):
    head = ''.join(f'<th>{inline(column)}</th>' for column in view['columns'])
    rows = ''.join('<tr>' + ''.join(f'<td>{value_html(cell)}</td>' for cell in row) + '</tr>'
                   for row in view['rows'])
    return f'<div class="table-wrap"><table><thead><tr>{head}</tr></thead><tbody>{rows}</tbody></table></div>'


def steps_html(view):
    items = []
    for item in view['items']:
        tag = f'<span class="tag">{html.escape(item["tag"])}</span>' if item.get('tag') else ''
        note = f'<div class="note">{inline(item["note"])}</div>' if item.get('note') else ''
        items.append(f'<li><div class="row">{inline(item["text"])}{tag}</div>{note}</li>')
    return f'<ol class="steps">{"".join(items)}</ol>'


def value_html(value):
    if HEX_RE.match(value):
        return f'<span class="swatch" style="background:{value}"></span><code>{value}</code>'
    return inline(value)


def inline(text):
    escaped = html.escape(text)
    escaped = re.sub(r'`([^`]+)`', r'<code>\1</code>', escaped)
    escaped = re.sub(r'\[([^\]]+)\]\((https?://[^)\s]+)\)',
                     r'<a href="\2" target="_blank" rel="noopener noreferrer">\1</a>', escaped)
    escaped = re.sub(r'~~([^~]+)~~', r'<s>\1</s>', escaped)
    return re.sub(r'\*\*([^*]+)\*\*', r'<b>\1</b>', escaped)


DIR_ICON = ('<svg class="ico" viewBox="0 0 16 16"><path d="M1.5 3.5h4.2l1.5 1.5h7.3v8.5h-13z" fill="none" '
            'stroke="currentColor" stroke-width="1.3" stroke-linejoin="round"/></svg>')
FILE_ICON = ('<svg class="ico" viewBox="0 0 16 16"><path d="M3.5 1.5h6l3 3v10h-9z" fill="none" '
             'stroke="currentColor" stroke-width="1.3" stroke-linejoin="round"/></svg>')

TOKENS_CSS = """
  --ink: #151823; --ink-2: #5B6173; --ink-3: #3E4456;
  --blue: #3F5FD8; --blue-d: #2C47B3; --blue-l: #5577EE; --blue-bg: #E6ECFF; --blue-bg2: #F7F9FF; --blue-line: #C9D4FA;
  --line: #E3E6EE; --line-2: #D5D9E3; --section: #F4F5F9; --card: #FFFFFF; --badge: #E8EAF1;
  --node-new-bg: #DAFBE1; --node-new-border: #1A7F37; --node-new-fg: #116329;
  --node-changed-bg: #DDF4FF; --node-changed-border: #0969DA; --node-changed-fg: #0550AE;
  --node-same-bg: #F6F8FA; --node-same-border: #D0D7DE; --node-same-fg: #57606A;
  --node-deleted-bg: #FFEBE9; --node-deleted-border: #CF222E; --node-deleted-fg: #A40E26;
  --node-branch-bg: #EDE4FF; --node-branch-border: #7A4FD6; --node-branch-fg: #4A2696;
  --node-context-bg: #FFFFFF; --node-context-border: #D5D9E3; --node-context-fg: #8A90A2;
  --node-ok-bg: #FFFFFF; --node-ok-border: #1A7F37; --node-ok-fg: #116329;
  --node-fail-bg: #FFFFFF; --node-fail-border: #CF222E; --node-fail-fg: #A40E26;
  --f-display: 'Unbounded', system-ui, sans-serif;
  --f-body: 'Manrope', system-ui, -apple-system, 'Segoe UI', sans-serif;
  --f-mono: 'JetBrains Mono', ui-monospace, Menlo, monospace;
  color-scheme: light;
"""

PAGE_CSS = """* { box-sizing: border-box; }
html { -webkit-text-size-adjust: 100%; }
body {
  background: var(--section); color: var(--ink); font-family: var(--f-body); font-size: 16px; line-height: 1.55;
  max-width: 792px; margin: 0 auto; padding: 24px 16px 48px; overflow-wrap: anywhere;
}
h1, h2, h3 { line-height: 1.25; }
h1 { font-family: var(--f-display); font-weight: 700; font-size: clamp(28px, 7.4vw, 40px); line-height: 1.15; margin: 0 0 14px; }
h2 { font-family: var(--f-display); font-weight: 700; font-size: clamp(20px, 5.4vw, 24px); margin: 32px 0 14px; }
h3 { font-family: var(--f-body); font-weight: 700; font-size: 18px; margin: 16px 0 8px; }
.summary { color: var(--ink-2); font-size: 17px; margin: 0 0 8px; }
code { font-family: var(--f-mono); font-size: max(12px, .86em); background: var(--badge); color: var(--ink-3); padding: 1px 5px; border-radius: 6px; }
"""

# Safari paints a node-label span that has opacity away from its foreignObject; .n-code dims through color.
VISUAL_CSS = """.eyebrow { font-size: 12px; font-weight: 700; text-transform: uppercase; letter-spacing: .06em; color: var(--blue); margin: 18px 0 8px; }
.diagram { background: var(--card); border: 1px solid var(--line); border-radius: 16px; padding: 20px; overflow-x: auto; text-align: center; }
.h2-block .diagram { background: var(--blue-bg2); border-color: var(--line); padding: 12px; margin: 4px 0 12px; }
.diagram svg { max-width: 100%; height: auto; }
.diagram-wide { display: flex; align-items: center; justify-content: space-between; gap: 12px; margin: 6px 0 0; font-size: 13px; color: var(--ink-2); }
.diagram-wide[hidden] { display: none; }
.diagram-full { min-height: 32px; padding: 2px 12px; border: 1px solid var(--line-2); border-radius: 999px; background: var(--card); font: inherit; font-weight: 600; color: var(--ink-3); cursor: pointer; }
section > .diagram { width: min(1100px, calc(100vw - 32px)); position: relative; left: 50%; transform: translateX(-50%); }
.diagram .node rect { rx: 10px; ry: 10px; }
:is(.diagram, .zoom-body) .node :is(rect, polygon) { filter: drop-shadow(0 2px 3px rgba(21, 24, 35, .10)); }
.mermaid-src { display: none; }
.n-code { color: color-mix(in srgb, currentColor 80%, transparent); }
.legend { display: flex; gap: 16px; flex-wrap: wrap; font-size: 13px; font-weight: 600; color: var(--ink-2); margin: 10px 0 28px; }
.legend span::before { content: ""; display: inline-block; width: 12px; height: 12px; border-radius: 4px; margin-right: 6px; vertical-align: -1px; border: 1.5px solid; }
.legend .new::before, .mark.new { background: var(--node-new-bg); border-color: var(--node-new-border); }
.legend .changed::before, .mark.changed { background: var(--node-changed-bg); border-color: var(--node-changed-border); }
.legend .same::before, .mark.same { background: var(--node-same-bg); border-color: var(--node-same-border); }
.legend .branch::before { background: var(--node-branch-bg); border-color: var(--node-branch-border); }
:is(.diagram, .zoom-body) .edgeLabel span.edgeLabel:has(.n-branch) {
  background: var(--node-branch-bg) !important; border-color: var(--node-branch-border); color: var(--node-branch-fg);
}
:is(.diagram, .zoom-body) .edgeLabel .n-branch, :is(.diagram, .zoom-body) .edgeLabel .n-branch .n-code { color: var(--node-branch-fg); }
.legend .context::before { background: var(--node-context-bg); border-color: var(--node-context-border); border-style: dashed; }
.legend :is(.start, .result, .fail)::before { width: 20px; border-radius: 999px; }
.legend .start::before { background: var(--node-same-bg); border-color: var(--ink-2); }
.legend .result::before { background: var(--node-ok-bg); border-color: var(--node-ok-border); border-width: 2px; }
.legend .fail::before { background: var(--node-fail-bg); border-color: var(--node-fail-border); border-width: 2px; }
.legend .back::before { width: 20px; height: 0; border: none; border-top: 2px dashed var(--ink-2); border-radius: 0; vertical-align: 3px; }
.artifacts { margin: -14px 0 28px; padding: 10px 14px; background: var(--blue-bg2); border: 1px solid var(--blue-line); border-radius: 12px; }
.artifacts .eyebrow { margin: 0 0 6px; }
.art-row { display: grid; grid-template-columns: 12px minmax(0, 1fr) auto minmax(0, 1fr); gap: 8px; align-items: center; padding: 3px 0; }
.art-row .mark { width: 12px; height: 12px; border-radius: 4px; border: 1.5px solid; }
.art-name { font-weight: 600; } .art-arrow { color: var(--ink-2); }
.sec { background: var(--card); border: 1px solid var(--line); border-radius: 16px; margin: 0 0 12px; transition: box-shadow .3s, border-color .3s; }
.sec[open] { border-color: var(--blue-line); }
.sec.flash { border-color: var(--blue-l); box-shadow: 0 0 0 3px var(--blue-bg); }
.sec > summary { display: flex; align-items: center; gap: 12px; padding: 14px 20px; cursor: pointer; list-style: none; }
.sec > summary::-webkit-details-marker { display: none; }
.sec > summary::after { content: ""; flex: none; width: 8px; height: 8px; margin-left: auto; border-right: 2px solid var(--ink-2); border-bottom: 2px solid var(--ink-2); transform: rotate(45deg); transition: transform .15s; }
.sec[open] > summary::after { transform: rotate(-135deg); }
.sec-head { display: flex; flex-direction: column; }
.sec-title { font-weight: 700; font-size: 17px; }
.takeaway { color: var(--ink-2); font-size: 15px; }
.sec > summary .sec-title + .takeaway { margin-top: 2px; }
.sec-body { padding: 0 20px 16px; }
.sec.concept { background: var(--blue-bg2); border-color: var(--blue-line); margin-bottom: 20px; }
.concept .sec-title { color: var(--blue-d); }
.concept-text { margin: 0 0 10px; }
.ftree { background: var(--card); border: 1px solid var(--line); border-radius: 12px; padding: 0; margin: 6px 0 12px; }
.ftree > summary { display: flex; align-items: center; justify-content: flex-start; gap: 10px; min-height: 0; padding: 10px 14px; cursor: pointer; list-style: none; font-weight: 700; font-size: 15px; color: var(--ink); }
.ftree > summary::-webkit-details-marker, .dir > summary::-webkit-details-marker { display: none; }
.ftree > summary::after, .dir > summary::after { content: none; }
.dir { background: none; border: none; border-radius: 0; padding: 0; margin: 0; }
.dir > summary { list-style: none; cursor: pointer; }
.stats { display: flex; gap: 8px; margin-left: auto; font-size: 13px; font-weight: 600; }
.stat { padding: 1px 8px; border-radius: 999px; border: 1.5px solid; }
.stat.new, .kind.add { background: var(--node-new-bg); border-color: var(--node-new-border); color: var(--node-new-fg); }
.stat.changed, .kind.change { background: var(--node-changed-bg); border-color: var(--node-changed-border); color: var(--node-changed-fg); }
.stat.deleted, .kind.remove { background: var(--node-deleted-bg); border-color: var(--node-deleted-border); color: var(--node-deleted-fg); }
.stat.moved, .kind.rename { background: var(--node-branch-bg); border-color: var(--node-branch-border); color: var(--node-branch-fg); }
.tree-tools { display: flex; flex-wrap: wrap; gap: 8px; padding: 0 14px 6px; }
.tree-tools button { font: inherit; font-size: 13px; font-weight: 600; color: var(--ink-3); background: var(--card); border: 1px solid var(--line-2); border-radius: 999px; padding: 2px 10px; cursor: pointer; min-height: 28px; }
.tree-root { padding: 0 8px 10px; overflow-x: auto; }
.tree-root ul { list-style: none; margin: 0; padding: 0; }
.tree-root ul ul { margin-left: 11px; padding-left: 10px; border-left: 1px solid var(--line); }
.t-row { display: flex; align-items: center; justify-content: flex-start; gap: 6px; min-height: 0; padding: 3px 6px; border-radius: 6px; font-family: var(--f-mono); font-size: 13.5px; font-weight: 400; white-space: nowrap; }
.t-row:hover { background: var(--section); }
.pm { flex: none; width: 16px; height: 16px; border: 1px solid var(--line-2); border-radius: 4px; display: inline-flex; align-items: center; justify-content: center; font-size: 13px; line-height: 1; color: var(--ink-2); background: var(--card); font-family: var(--f-mono); }
.pm::before { content: "+"; }
details[open] > summary .pm::before { content: "−"; }
.pm.leaf { border-color: transparent; background: none; }
.pm.leaf::before { content: ""; }
.ico { flex: none; width: 15px; height: 15px; color: var(--ink-2); }
.d-name { color: var(--ink); font-weight: 600; }
.count { color: var(--ink-2); font-family: var(--f-body); font-size: 12.5px; }
.f-name.same { color: var(--ink-2); }
.f-name.new { color: var(--node-new-fg); }
.f-name.changed { color: var(--node-changed-fg); }
.f-name.moved { color: var(--node-branch-fg); }
.f-name { flex: none; }
.f-from { min-width: 0; overflow: hidden; text-overflow: ellipsis; color: var(--ink-2); font-size: 12.5px; }
.f-name.deleted { color: var(--node-deleted-fg); text-decoration: line-through; }
.badge { margin-left: auto; padding-left: 12px; font-weight: 700; font-size: 12px; }
.badge.new { color: var(--node-new-border); }
.badge.changed { color: var(--node-changed-border); }
.badge.moved { color: var(--node-branch-border); }
.badge.deleted { color: var(--node-deleted-border); }
.t-row.file[tabindex] { cursor: pointer; }
.t-row.file.sel { background: var(--blue-bg); box-shadow: inset 2px 0 0 var(--blue); }
.fdetail { margin: 0 8px 10px; border: 1px solid var(--blue-line); background: var(--blue-bg2); border-radius: 10px; padding: 10px 14px; }
.fdetail[hidden] { display: none; }
.fdetail-head { display: flex; align-items: center; gap: 8px; font-family: var(--f-mono); font-size: 13px; font-weight: 600; margin-bottom: 6px; }
.fdetail-head .badge { margin: 0; padding: 0; }
.fdetail ul { list-style: none; margin: 0; padding: 0; display: grid; gap: 6px; }
.fdetail li { display: flex; align-items: baseline; gap: 8px; font-size: 14.5px; }
.fdetail li > span:last-child { min-width: 0; overflow-wrap: anywhere; }
.kind { flex: none; min-width: 22px; text-align: center; font-family: var(--f-mono); font-weight: 700; font-size: 12px; border-radius: 6px; padding: 1px 6px; border: 1.5px solid; }
.fdetail-hint { color: var(--ink-2); font-size: 13px; padding: 0 14px 10px; }
.fdetail-hint[hidden] { display: none; }
#decide h2 { color: #9A4312; }
.decision { border-color: #E08A4F; background: #FFF8F3; }
.options { list-style: none; margin: 8px 0; padding: 0; display: grid; gap: 8px; }
.options > li { background: var(--card); border: 1px solid var(--line-2); border-radius: 14px; padding: 10px 14px; display: flex; flex-direction: column; }
.options > li.recommended { border-color: var(--blue-l); box-shadow: inset 0 0 0 1px var(--blue-l); }
.consequence { color: var(--ink-2); font-size: 15px; }
.badge-rec { font-size: 12px; font-weight: 700; color: var(--blue-d); background: var(--blue-bg); border-radius: 999px; padding: 1px 8px; margin-left: 6px; }
details.q-more { margin: 4px 0 8px; }
details.q-more summary { cursor: pointer; color: var(--blue-d); font-weight: 600; font-size: 14px; }
details.q-more p { margin: 6px 0; }
details.pc { margin-top: 4px; font-size: 14px; color: var(--ink-2); }
details.pc summary { cursor: pointer; font-weight: 600; color: var(--ink-3); }
details.pc .n { font-weight: 500; color: var(--ink-2); }
details.pc .pc-head { font-weight: 600; color: var(--ink-3); margin-top: 4px; }
details.pc ul { margin: 2px 0 0; padding-left: 20px; }
.recommendation { font-size: 15px; }
.diagram g.node { cursor: pointer; }
:is(section.overview, .sec-body) > .diagram { cursor: zoom-in; transition: border-color .15s, box-shadow .15s; }
:is(section.overview, .sec-body) > .diagram:hover { border-color: var(--blue-line); box-shadow: 0 4px 18px rgba(21, 24, 35, .06); }
.sec-body > .diagram g.node { cursor: zoom-in; }
:is(.diagram, .zoom-body) .edgeLabel { background: transparent !important; }
:is(.diagram, .zoom-body) .edgeLabel rect { fill: transparent !important; }
:is(.diagram, .zoom-body) .edgeLabel .labelBkg { background: transparent !important; display: flex !important; justify-content: center; width: 100%; }
:is(.diagram, .zoom-body) .edgeLabel foreignObject { overflow: visible; }
:is(.diagram, .zoom-body) .edgeLabel p { margin: 0; display: inline; background: transparent !important; }
:is(.diagram, .zoom-body) .edgeLabel span.edgeLabel { background: var(--card) !important; color: var(--ink-2); }
:is(.diagram, .zoom-body) .edgeLabel span.edgeLabel:empty { display: none; }
:is(.diagram, .zoom-body) .edgeLabel .n-code { color: var(--blue-d); }
.zoom { position: fixed; inset: 0; z-index: 20; background: var(--section); overflow: auto; padding: 56px 24px 24px; }
.zoom[hidden] { display: none; }
.zoom-body { width: max-content; min-width: 100%; display: flex; justify-content: center; }
.zoom-body svg { max-width: none !important; height: auto; }
.zoom-body g.node { cursor: pointer; }
.zoom-close { position: fixed; top: 12px; right: 16px; width: 40px; height: 40px; border-radius: 999px; border: 1px solid var(--line-2); background: var(--card); font-size: 22px; line-height: 1; cursor: pointer; color: var(--ink-3); }
.h2-block { background: var(--card); border: 1px solid var(--line); border-radius: 16px; padding: 4px 20px 16px; margin: 0 0 16px; }
.lines p { margin: 0 0 8px; }
.point-label { font-weight: 600; margin-right: 6px; }
.mark { width: 12px; height: 12px; border-radius: 4px; border: 1.5px solid; flex: none; display: inline-block; }
.tree, .tree ul { list-style: none; margin: 0; padding: 0; }
.tree ul { margin-left: 6px; padding-left: 18px; border-left: 1.5px solid var(--line-2); }
.tree .row { display: flex; flex-wrap: wrap; align-items: center; gap: 4px 10px; padding: 4px 0; }
.tree li.same > .row .field { color: var(--ink-2); background: none; padding: 0; }
.tree li.new > .row .field { background: var(--node-new-bg); color: var(--node-new-fg); font-weight: 600; }
.tree li.changed > .row .field { background: var(--node-changed-bg); color: var(--node-changed-fg); font-weight: 600; }
.values { flex-basis: 100%; display: flex; flex-wrap: wrap; gap: 6px; padding: 2px 0 4px; }
.value { display: inline-flex; align-items: center; gap: 6px; border: 1.5px solid var(--node-same-border); background: var(--node-same-bg); border-radius: 8px; padding: 2px 8px; font-size: 13px; }
.value code { background: none; padding: 0; color: var(--node-same-fg); }
.value.new { border-color: var(--node-new-border); background: var(--node-new-bg); }
.value.new code { color: var(--node-new-fg); font-weight: 600; }
.value.changed { border-color: var(--node-changed-border); background: var(--node-changed-bg); }
.value.changed code { color: var(--node-changed-fg); font-weight: 600; }
.value-note { color: var(--ink-2); }
.type { font-size: 13px; color: var(--ink-2); }
.note { font-size: 14px; color: var(--ink-2); }
.example { display: inline-flex; align-items: center; }
.swatch { width: 16px; height: 16px; border-radius: 5px; border: 1px solid var(--line-2); display: inline-block; vertical-align: -3px; margin-right: 6px; }
.table-wrap { overflow-x: auto; }
.images summary { cursor: pointer; }
.shots { display: grid; grid-template-columns: repeat(auto-fill, minmax(200px, 260px)); gap: 16px; margin-top: 12px; }
.shots figure { margin: 0; display: grid; gap: 8px; align-content: start; }
.shots img { width: 100%; height: auto; border-radius: 16px; border: 1px solid var(--line); cursor: zoom-in; }
.zoom-body figure { margin: 0; display: grid; gap: 12px; justify-items: center; }
.zoom-body figure img { height: calc(100vh - 140px); width: auto; border-radius: 16px; border: 1px solid var(--line); }
.zoom-body figcaption { max-width: 480px; font-size: 14px; color: var(--ink-2); text-align: center; }
.shots figcaption { font-size: 13px; color: var(--ink-2); }
table { border-collapse: collapse; margin: 4px 0; font-size: 14px; width: 100%; }
th, td { padding: 10px 12px 10px 0; text-align: left; vertical-align: top; border-bottom: 1px solid var(--line); overflow-wrap: break-word; }
th { font-size: 12px; font-weight: 700; text-transform: uppercase; letter-spacing: .06em; color: var(--ink-2); }
tbody tr:last-child td { border-bottom: none; }
.steps { margin: 0; padding-left: 22px; display: grid; gap: 8px; }
.steps .row { display: flex; flex-wrap: wrap; align-items: center; gap: 4px 10px; }
.tag { font-size: 12px; font-weight: 700; padding: 2px 10px; border-radius: 999px; background: var(--blue-bg); color: var(--blue-d); }
a { color: var(--blue); }
"""

RUNTIME_JS = r"""
// Mermaid measures a label inside the rendered svg before it reaches the page, so only
// the svg's own themeCSS shapes the box the layout reserves for it.
// Safari paints a node-label span that is inline with its own font away from its foreignObject;
// .n-code stays inline-block.
const LABEL_SIZE_CSS = `
  .n-code { display: inline-block; font-family: var(--f-mono); font-size: 14px; }
  .n-change { font-size: 15px; font-style: italic; }
  .labelBkg { max-width: none !important; }
  span.edgeLabel { display: inline-block; padding: 0 4px; font-size: 13px; font-weight: 500; font-style: italic; line-height: 1.5; white-space: nowrap; }
  span.edgeLabel:has(.n-branch) { border-width: 1.5px; border-style: solid; border-radius: 999px; padding: 1px 10px; font-style: normal; font-weight: 700; }
  span.edgeLabel .n-code { font-family: var(--f-body); font-size: 13px; }
`;

function bindFileTree(tree) {
  const panel = tree.querySelector('.fdetail');
  const hint = tree.querySelector('.fdetail-hint');
  tree.querySelectorAll('.tree-tools button').forEach(button => button.addEventListener('click', () => {
    tree.querySelectorAll('details.dir').forEach(dir => { dir.open = button.dataset.act === 'open'; });
  }));
  const showEdits = row => {
    const wasSelected = row.classList.contains('sel');
    tree.querySelectorAll('.t-row.sel').forEach(other => other.classList.remove('sel'));
    panel.hidden = wasSelected;
    hint.hidden = !wasSelected;
    if (wasSelected) return;
    row.classList.add('sel');
    const head = document.createElement('div');
    head.className = 'fdetail-head';
    head.append(...[...row.querySelectorAll('.badge, .f-name')].map(part => part.cloneNode(true)));
    const edits = row.nextElementSibling.cloneNode(true);
    edits.hidden = false;
    panel.replaceChildren(head, edits);
  };
  tree.querySelectorAll('.t-row.file[tabindex]').forEach(row => {
    row.addEventListener('click', () => showEdits(row));
    row.addEventListener('keydown', event => { if (event.key === 'Enter') showEdits(row); });
  });
}

function renderVisual(root, options = {}) {
  const cssVar = name => getComputedStyle(root).getPropertyValue(name).trim();
  const classDefs = () => ['new', 'changed', 'same', 'context', 'branch', 'ok', 'fail'].map(name =>
    `  classDef ${name} fill:${cssVar(`--node-${name}-bg`)},stroke:${cssVar(`--node-${name}-border`)},` +
    `color:${cssVar(`--node-${name}-fg`)},stroke-width:${['ok', 'fail'].includes(name) ? '2.2px' : '1.5px'}` +
    (name === 'context' ? ',stroke-dasharray:4 3' : ''));
  const config = {
    startOnLoad: false,
    securityLevel: 'strict',
    theme: 'base',
    themeVariables: {
      background: cssVar('--card'), primaryColor: cssVar('--section'), primaryTextColor: cssVar('--ink'),
      primaryBorderColor: cssVar('--line-2'), lineColor: cssVar('--ink-2'), textColor: cssVar('--ink'),
      edgeLabelBackground: cssVar('--card'), fontFamily: cssVar('--f-body'), fontSize: '17px',
    },
    flowchart: { curve: 'linear', nodeSpacing: 28, rankSpacing: 48, padding: 12, wrappingWidth: 200, htmlLabels: true, useMaxWidth: false },
    themeCSS: LABEL_SIZE_CSS,
  };
  const LABEL_STOPS = [0.5, 0.62, 0.38, 0.72, 0.28, 0.8, 0.2];
  const LABEL_FLOOR = 12 / 13;
  const narrow = matchMedia('(max-width: 560px)');
  const LABEL_GAP = 6;
  const boxesOverlap = (a, b) => a.left < b.right && b.left < a.right && a.top < b.bottom && b.top < a.bottom;
  const pointInBox = (point, box) => point.x > box.left && point.x < box.right && point.y > box.top && point.y < box.bottom;
  const svgBox = (svg, element) => {
    const rect = element.getBoundingClientRect();
    const toSvg = svg.getScreenCTM().inverse();
    const topLeft = new DOMPoint(rect.left, rect.top).matrixTransform(toSvg);
    const bottomRight = new DOMPoint(rect.right, rect.bottom).matrixTransform(toSvg);
    return { left: topLeft.x, right: bottomRight.x, top: topLeft.y, bottom: bottomRight.y };
  };
  const labelShape = (svg, label) => {
    const box = svgBox(svg, label.querySelector('span.edgeLabel') || label);
    if (box.right <= box.left) return null;
    const anchor = label.transform.baseVal.consolidate().matrix;
    return {
      anchor: { x: anchor.e, y: anchor.f },
      dx: (box.left + box.right) / 2 - anchor.e, dy: (box.top + box.bottom) / 2 - anchor.f,
      width: box.right - box.left + LABEL_GAP, height: box.bottom - box.top + LABEL_GAP,
    };
  };
  const labelBox = (shape, point) => {
    const x = point.x + shape.dx;
    const y = point.y + shape.dy;
    return { left: x - shape.width / 2, right: x + shape.width / 2, top: y - shape.height / 2, bottom: y + shape.height / 2 };
  };
  const pathSamples = path => {
    const length = path.getTotalLength();
    return Array.from({ length: Math.ceil(length / 4) + 1 }, (_, step) => path.getPointAtLength(Math.min(step * 4, length)));
  };
  const LABEL_ROWS = [0.5, 0.4, 0.6, 0.3, 0.7, 0.2, 0.8];
  const boxDistance = (box, point) => Math.hypot(Math.max(box.left - point.x, 0, point.x - box.right),
    Math.max(box.top - point.y, 0, point.y - box.bottom));
  const pointAtY = (points, y) => points.reduce((best, point) => (Math.abs(point.y - y) < Math.abs(best.y - y) ? point : best));
  const placeLabelsOnCurves = svg => {
    const paths = [...svg.querySelectorAll('.edgePaths path')];
    const nodes = [...svg.querySelectorAll('g.node')].map(node => svgBox(svg, node));
    const samples = new Map(paths.map(path => [path, pathSamples(path)]));
    const items = [...svg.querySelectorAll('g.edgeLabel')]
      .map((label, index) => ({ label, path: paths[index] }))
      .filter(item => item.path && item.label.getAttribute('transform'))
      .map(item => ({ ...item, shape: labelShape(svg, item.label) }))
      .filter(item => item.shape);
    const placed = [];
    const upperArrowhead = path => (path.style.markerEnd === 'none' ? samples.get(path).slice(0, 3) : []);
    const clearOf = (item, box, strict) => !placed.some(other => boxesOverlap(other, box))
      && !nodes.some(node => boxesOverlap(node, box))
      && !upperArrowhead(item.path).some(point => pointInBox(point, box))
      && (!strict || paths.every(path => path === item.path || !samples.get(path).some(sample => pointInBox(sample, box))));
    const put = (item, point) => {
      placed.push(labelBox(item.shape, point));
      item.label.setAttribute('transform', `translate(${point.x}, ${point.y})`);
      item.placed = true;
    };
    sourceGroups(items, nodes, samples).forEach(group => placeInRows(group, samples, clearOf, put));
    items.filter(item => !item.placed).forEach(item => placeOnCurve(item, clearOf, put));
  };
  const sourceGroups = (items, nodes, samples) => {
    const groups = new Map();
    items.forEach(item => {
      const points = samples.get(item.path);
      if (points[points.length - 1].y <= points[0].y) return;
      const source = nodes.reduce((best, node, index) => (boxDistance(node, points[0]) < boxDistance(nodes[best], points[0]) ? index : best), 0);
      groups.set(source, [...(groups.get(source) || []), item]);
    });
    return [...groups.values()].filter(group => group.length > 1);
  };
  const placeInRows = (group, samples, clearOf, put) => {
    const spans = group.map(item => samples.get(item.path));
    const top = Math.max(...spans.map(points => points[0].y));
    const bottom = Math.min(...spans.map(points => points[points.length - 1].y));
    if (bottom <= top) return;
    const rowY = fraction => top + (bottom - top) * fraction;
    const xAtMiddle = item => pointAtY(samples.get(item.path), rowY(0.5)).x;
    const ordered = [...group].sort((a, b) => xAtMiddle(a) - xAtMiddle(b));
    const layout = rows => ordered.map((item, index) => {
      const point = pointAtY(samples.get(item.path), rowY(rows[index % rows.length]));
      return { item, point, box: labelBox(item.shape, point) };
    });
    const fits = (spots, strict) => spots.every((spot, index) => clearOf(spot.item, spot.box, strict)
      && spots.slice(0, index).every(other => !boxesOverlap(other.box, spot.box)));
    const height = Math.max(...group.map(item => item.shape.height));
    const offCentre = rows => rows.reduce((sum, row) => sum + Math.abs(row - 0.5), 0);
    const pairs = LABEL_ROWS.flatMap(first => LABEL_ROWS.map(second => [first, second]))
      .filter(([first, second]) => Math.abs(rowY(first) - rowY(second)) >= height)
      .sort((a, b) => offCentre(a) - offCentre(b));
    const layouts = [...LABEL_ROWS.map(row => [row]), ...pairs];
    for (const strict of [true, false]) {
      const spots = layouts.map(layout).find(candidate => fits(candidate, strict));
      if (spots) {
        spots.forEach(spot => put(spot.item, spot.point));
        return;
      }
    }
  };
  const placeOnCurve = (item, clearOf, put) => {
    const length = item.path.getTotalLength();
    const candidates = [...LABEL_STOPS.map(stop => item.path.getPointAtLength(length * stop)), item.shape.anchor];
    const fits = strict => candidates.find(point => clearOf(item, labelBox(item.shape, point), strict));
    put(item, fits(true) || fits(false) || item.shape.anchor);
  };
  const openSections = targets => targets.forEach((id, i) => {
    const card = root.querySelector(`#${id}`);
    card.open = true;
    card.classList.add('flash');
    setTimeout(() => card.classList.remove('flash'), 1600);
    if (i === 0) card.scrollIntoView({ behavior: 'smooth', block: 'start' });
  });
  const onNode = options.onNode || ((id, closeZoom) => {
    closeZoom();
    openSections((options.sectionsByNode || {})[id] || []);
  });
  const fitDiagram = svg => {
    const box = svg.parentElement;
    const wide = box.nextElementSibling;
    if (!narrow.matches) {
      svg.style.width = '';
      svg.style.maxWidth = '';
      wide.hidden = true;
      return;
    }
    const style = getComputedStyle(box);
    const room = box.clientWidth - parseFloat(style.paddingLeft) - parseFloat(style.paddingRight);
    const natural = svg.viewBox.baseVal.width;
    svg.style.maxWidth = 'none';
    svg.style.width = `${Math.round(Math.min(natural, Math.max(room, natural * LABEL_FLOOR)))}px`;
    wide.hidden = box.scrollWidth <= box.clientWidth;
    box.scrollLeft = (box.scrollWidth - box.clientWidth) / 2;
  };
  const fittedWidths = new WeakMap();
  const placedLabels = new WeakSet();
  const fitOnResize = new ResizeObserver(entries => entries.forEach(({ target, contentRect }) => {
    const svg = target.querySelector('svg');
    if (!svg || !contentRect.width || fittedWidths.get(target) === contentRect.width) return;
    fittedWidths.set(target, contentRect.width);
    fitDiagram(svg);
    if (placedLabels.has(svg)) return;
    placedLabels.add(svg);
    placeLabelsOnCurves(svg);
  }));
  root.querySelectorAll('.ftree').forEach(bindFileTree);
  return (async () => {
    // fonts.ready waits only for fonts that visible text uses; the code font may first appear inside a diagram.
    await Promise.allSettled([document.fonts.load(`14px ${cssVar('--f-mono')}`, root.textContent), document.fonts.ready]);
    for (const pre of root.querySelectorAll('.mermaid-src')) {
      renderVisual.count = (renderVisual.count || 0) + 1;
      const source = [pre.textContent.replaceAll('BRANCH_STROKE', cssVar('--node-branch-border'))
        .replaceAll('FAIL_STROKE', cssVar('--node-fail-border')).replaceAll('OK_STROKE', cssVar('--node-ok-border')), ...classDefs()].join('\n');
      mermaid.initialize(config);
      const { svg } = await mermaid.render(`visual-${renderVisual.count}`, source);
      pre.insertAdjacentHTML('afterend', svg);
      fitOnResize.observe(pre.parentElement);
    }
    const overview = root.querySelector('section.overview > .diagram svg');
    if (!overview) return;
    const zoom = root.querySelector('.zoom');
    const closeZoom = () => { zoom.hidden = true; zoom.querySelector('.zoom-body').innerHTML = ''; };
    const nodeId = node => (/flowchart-n_(.+)-\d+$/.exec(node.id) || [])[1];
    const bindNodes = svg => svg.querySelectorAll('g.node').forEach(node => {
      const id = nodeId(node);
      if (!id) return;
      node.addEventListener('click', event => {
        event.stopPropagation();
        onNode(id, closeZoom, node);
      });
    });
    const openZoom = svg => {
      const copy = svg.cloneNode(true);
      const natural = svg.viewBox.baseVal.width;
      copy.style.width = `${Math.round(Math.max(natural, Math.min(natural * 1.35, innerWidth - 48)))}px`;
      zoom.querySelector('.zoom-body').append(copy);
      if (svg === overview) bindNodes(copy);
      zoom.hidden = false;
    };
    bindNodes(overview);
    root.querySelectorAll('.diagram-full').forEach(button => {
      button.addEventListener('click', () => openZoom(button.parentElement.previousElementSibling.querySelector('svg')));
    });
    overview.parentElement.addEventListener('click', event => {
      if (event.target.closest('g.node, g.edgeLabel')) return;
      openZoom(overview);
    });
    root.querySelectorAll('.sec-body > .diagram svg').forEach(svg => {
      svg.parentElement.addEventListener('click', () => openZoom(svg));
    });
    root.querySelectorAll('.shots figure').forEach(figure => {
      figure.querySelector('img').addEventListener('click', () => {
        zoom.querySelector('.zoom-body').append(figure.cloneNode(true));
        zoom.hidden = false;
      });
    });
    zoom.querySelector('.zoom-close').addEventListener('click', closeZoom);
    document.addEventListener('keydown', event => { if (event.key === 'Escape') closeZoom(); });
    return overview;
  })();
}
"""

PAGE = """<!doctype html>
<html lang="__LANG__">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>__TITLE__</title>
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Unbounded:wght@500;700&family=Manrope:wght@400;500;600;700&family=JetBrains+Mono:wght@400;500&display=swap" rel="stylesheet">
<style>
__CSS__
</style>
</head>
<body>
<main class="visual">
__BODY__
</main>
<script src="__MERMAID_URL__"></script>
<script>
__RUNTIME__
renderVisual(document.querySelector('.visual'), { sectionsByNode: __SECTIONS__ });
</script>
</body>
</html>
"""


if __name__ == '__main__':
    main()
