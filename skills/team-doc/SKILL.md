---
name: team-doc
description: Interactive HTML doc for a team (guide, runbook, research, catalogue), EN with UK translation. Use for "подготовь документ для команды", "сделай гайд", "оформи исследование".
argument-hint: "[ topic or source material ]"
---

Write one self-contained HTML page for people on the team. The page has a neutral look, an
English text and a Ukrainian translation. You write the content from a template;
`build.py` inlines the shared style and script and checks the page. Run it from this
skill's folder.

## Pick the template

A template shows blocks with sample content. It is not a list of sections to fill. A block
stays only when a collected fact meets its "Add it when" condition in "Blocks". A section
with no row there stays when the sources give it content. Do not write content to fill a
block. Take a block from another template when the content needs it.

| Template | Use it when | Start set of blocks |
|---|---|---|
| `templates/guide.html` | A tool, a package or a process that several audiences use. | Tabs per audience → Overview (idea, process strip, words) → steps per audience → install routes → questions. |
| `templates/runbook.html` | A setup or a procedure: several roles do steps in order. | Role cards → one stage per role and step group → "After this" → sources line. A role card hides the stages of other roles, so one page is the full version and the version for one role. |
| `templates/research.html` | Options to compare, then one decision. | Summary tiles → checked facts → options on sub-tabs → screen mockup → work per side → team decision → sources. |
| `templates/catalogue.html` | A map of many similar items: what leads where, what each item has, what is missing. | Summary as a table of status tags → catalogue with filters, search and detail rows → second table (what each target needs) → what-if picker → points to review → sources. |

For mixed content, use the template of the primary goal and add the blocks it lacks.

## Blocks

| Block | Add it when | Markup |
|---|---|---|
| Summary tiles | 2–4 short verdicts for a reader in a hurry. | `.summary > .sum (.k, .v, p)` |
| Summary table | Findings that each have a status. | `table.facts`, a `.tag` in the first cell |
| Blocker | One fact stops the decision. | `p.callout.bad` |
| Words | The text uses 2 or more terms a reader may not know. | `details.explain > dl.kv` |
| Section links | The page has 5 or more sections and no tabs. | `nav.toc > a[href="#id"]` |
| Facts with sources | A claim needs proof. | `table.stack` with a "Source" column |
| Options | Two or more routes to compare. | `.subtabs` + `.subpanel`, `.pc > .plus + .minus`, `.flow` |
| Catalogue | 6 or more items of the same kind. | see "Catalogue" below |
| What-if picker | The reader asks "what if X opens Y" and the answer follows from data. | `.pick` with selects + `p.callout` for the result, page script |
| Screen mockup | The look of a screen matters for the decision. | `.phones > .phone-col` |
| Work per side | The decision gives work to more than one side. | `.work > div > h3 + ul` |
| Ready message | Someone must send a text to a person outside the page. | `.msg` |
| Question to the vendor | The team cannot choose or start work without the answer. The docs, the vendor account and a prototype cannot give it. | `dl.kv` + `.msg` |
| Questions and answers | The sources show that readers ask this or meet this failure. | `details.explain` |
| Team decision, point to review | A choice is open, and only the team can make it. | `dl.kv`: Problem / Now / Proposal / Cost / Alternative |
| Sources | Always, when the page states facts. | `p.src` or `.sources` |

An open point that does not stop the work gets no question block and no message. Write it as
one line where someone will check it: the work list of a side or the prototype checks.

## Catalogue

- Rows are HTML in `table.stack.catalogue` inside a `section[data-catalogue]`. Each row has
  one `data-<key>` attribute for each filter; several values go space-separated.
- A filter is a `button.chip` with `data-key` and `data-value`. Chips of one key combine
  with OR. Different keys and the search combine with AND.
- A `tr.more` right after a row holds its details; a click or Enter opens it.
- A `.legend` explains each status tag. A status tag names who must act: "app only",
  "backend", "works".
- `.count` in the section head shows the visible rows.
- A what-if picker or another calculation is a second `<script>` after the
  `<script data-team-doc>`. It keeps its data in arrays, text in both languages, and
  watches `<html lang>` to redraw.

## Flow

1. **Collect.** Read every source the user gives. Research the open points before you
   write. Keep the URL of every fact.
2. **Copy** the template to the destination: the path the user names, else
   `docs/<topic-slug>.html` in the current repository.
3. **Choose the blocks.** For each section of the copy, name the collected fact that meets its
   condition. When there is no such fact, remove the section and the links to it.
4. **Write** the content in the copy. Keep the class names and the markup of each block.
5. **Build:** `python3 build.py <page>`. Fix each error it prints and build again.
6. **Check without JavaScript.** Quick Look on iOS and the file viewers of mail and chat
   apps run no script. Open the page there or with JavaScript off. The language switch
   must work, and every section must show.
7. **Check the widths.** Serve the folder over http, open the page in a browser, and run
   `overflow.js` in its console. It must print `no overflow`. Look at the page at 320px and at
   desktop width.
8. **Deliver.** When the session can publish an HTML artifact, publish the built page and give
   the link. A new artifact is private: tell the user to share it from its page before they
   send the link. Give the path of the file in all cases.

To restyle an old document after the assets change, run `python3 build.py <page>` on it.

## Language

- English is the primary language: `<html lang="en">`, the radio `#lang-en` first and `checked`.
- Ukrainian is the translation. When the user asks for Ukrainian first, set
  `<html lang="uk">`, put the radio `#lang-uk` first and make it `checked`.
- The language switch is CSS only: two radio inputs `#lang-en` and `#lang-uk` in `.lang`.
  `doc.js` adds the class `js` to `<html>`. Without it, the CSS hides the role cards, the tabs,
  the copy buttons and the filters, and shows every tab panel and detail row.
- Every visible text is a pair of adjacent elements:
  `<span data-l="en">…</span><span data-l="uk">…</span>`. Code, commands, file names and
  product names stay outside the pair.
- Both texts follow ASD-STE100: one statement per sentence, 25 words or fewer, active voice
  with a named actor. The actor is a named side (the client, the backend, the PM), never "we".

## Sources

- Every source is a link. This applies to the sources line (`p.src`), the sources section
  (`.sources li`), the input documents (`p.foot`) and a "Source" column of a table.
- A fact from a letter, a call or a chat links to the place that stores it: a ticket comment,
  a thread, a meeting note.
- Do not cite a fact with no link as a source. Write where the fact came from and that no
  record of it is available.
- When an open question has its own block, its table row links there (`button.link data-go="<id>"`).
- The readers have no access to the project code. The page names no project file, path or
  code line, and links to no repository file. A fact from code is a statement about what the
  app or the backend does; its `file:line` stays in the conversation.

## Look

- The style is neutral. No project logo, project colours or project fonts. The `.logo`
  circle holds two letters of the document topic.
- Only system fonts and the colours in `assets/doc.css`. No remote file.
- Change the shared style in `assets/doc.css` only. Do not change it inside one page.

## Components

| Need | Markup |
|---|---|
| Section title | `section > .stage-head` with `.k` (stage label), `h2`, `.tag` |
| Numbered steps | `ol.steps > li.step > .body > p.t` |
| Card, cards in a row | `.box`, `.cards.two` / `.cards.three` |
| Status label | `.tag` + `ok` / `warn` / `bad` / `app` |
| Note | `p.callout` + `ok` / `warn` / `bad` |
| Command, code, value | `.cmd > code + button.copy`, `.code > pre + button.copy`, `.val > .lab + code + button.copy` |
| Ready message to send | `.msg > .msg-head (label + button.copy data-copy-from) + p.msg-text#id` |
| Hidden detail | `details.explain > summary + div` |
| Process, two sides | `.flow > div (.n, b, span)`, `.arch > .side + .wire + .side.app` |
| Facts table | `table.facts`; a table with a header row: `table.stack` (cards on a phone) |
| Tabs | `.tabs[role=tablist]` + `.panel`; inside a panel `.subtabs` + `.subpanel` |
| Jump to a block | `button.link[data-go="<id>"]` (opens its tab, then scrolls) |
| Roles | `.who > button[data-role]`, `section[data-role="pm dev"]` |
