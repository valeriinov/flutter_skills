# flutter_skills

Personal AI agent config: skills, subagents, and AGENTS.md conventions.
Flutter-focused, but most of the workflow skills are language-agnostic.

Interactive guide (EN/UK) to every skill, its loops and its models:
[`docs/flutter_skills_guide.html`](docs/flutter_skills_guide.html).

## Install

Two routes. Pick one.

| Route | Installs into | Can replace files you already have |
|---|---|---|
| Claude Code plugin | `~/.claude/plugins/cache/…` | **No.** Skills are `/flutter-skills:<skill>`, agents `flutter-skills:<agent>`. Your own `naming` skill and `flutter-skills:naming` coexist. |
| `npx skills add -g` | `~/.claude/skills/<name>`, plus every other agent directory it detects | **Yes.** A skill of the same name is replaced. |
| Rules files and subagent `.md` files | nothing | Neither route copies them. Placing them by hand can overwrite — see [Rules files](#rules-files). |

### Claude Code (recommended)

Skills and subagents in one step:

```
/plugin marketplace add valeriinov/flutter_skills
/plugin install flutter-skills@flutter-skills
```

Skills appear as `/flutter-skills:<skill>`, agents as
`flutter-skills:code-reviewer`, `flutter-skills:plan-reviewer` and
`flutter-skills:visual-reviewer`. Nothing is
written to `~/.claude/skills/` or `~/.claude/agents/`, so your own skills and
agents keep their names and their content.

Update:

```bash
claude plugin update flutter-skills@flutter-skills
```

Remove:

```bash
claude plugin uninstall flutter-skills@flutter-skills
```

### Other agents (Codex, Cursor, etc.)

Via [npx skills](https://github.com/vercel-labs/skills):

```bash
npx skills add -g valeriinov/flutter_skills
```

Skills only — no subagents. The four review-dispatching skills then run the
review inline and say so.

This route installs by plain name, and the names here are generic — `naming`,
`make-plan`, `commit-changes`. If `~/.claude/skills/naming/` is your own skill,
`-g` replaces it. The installation summary prints an `overwrites:` line before
it acts; with `-y`, or in a non-interactive shell, it proceeds without asking.

Two ways to stay clear of that:

```bash
ls ~/.claude/skills                                   # see what you already have
npx skills add -g valeriinov/flutter_skills -a codex  # install for one agent only
```

Single skill:

```bash
npx skills add -g valeriinov/flutter_skills --skill naming
```

Update:

```bash
npx skills update -g
```

Remove:

```bash
npx skills remove naming -g
```

## Use only some of it

### Plugin

Run `/skills`, highlight an entry, press `Space` to cycle its state: `on` →
`name-only` → `user-invocable-only` → `off`. That writes `skillOverrides` for
you.

By hand, in `~/.claude/settings.json`:

```json
{
  "skillOverrides": {
    "flutter-skills:backend-contract": "off",
    "flutter-skills:naming": "user-invocable-only"
  }
}
```

Plugin entries are namespaced. `"naming": "off"` in that block turns off *your*
`naming` skill; only `"flutter-skills:naming"` touches this one.

### npx skills

Name the skills you want, repeating the flag:

```bash
npx skills add -g valeriinov/flutter_skills --skill naming --skill review-changes
```

## Skills

| Skill | Purpose | Scope | Needs subagent |
|---|---|---|---|
| `backlog` | Park deferred work and tech debt in `docs/BACKLOG.md`, harvest TODOs, groom the list | any | — |
| `backend-contract` | Write or extend a backend contract from the client implementation and acceptance criteria | any | — |
| `clarifier` | Turn a document into a short text read in 3–5 minutes (RU, UK, EN) without losing facts; checks text for `make-plan` and `visualize` | any | — |
| `codemap` | Index Dart symbols with resolved references in SQLite; hooks add the declaration, uses and call tree to an agent's prompt, grep and file reads | Dart | — |
| `commit-changes` | Split the working tree into logical local commits in a fixed message format; never pushes | any | — |
| `dart-documentation` | Dartdoc for public interfaces and extensions | Dart | — |
| `dart-flutter-tests` | Create, update, or refactor Dart/Flutter tests | Dart/Flutter | — |
| `implement-plan` | Implement a plan file, verify, then review the diff | any | `code-reviewer` |
| `make-plan` | Draft an implementation plan: scout precedent, write, auto-review | any | `plan-reviewer`, `visual-reviewer` |
| `naming` | Check one name against the project's vocabulary | any | — |
| `naming-conventions` | Record the project's naming conventions into `AGENTS.md` | any | — |
| `review-changes` | Review uncommitted changes before committing | any | `code-reviewer` |
| `review-plan` | Review a plan file before any code is written | any | `plan-reviewer`, `visual-reviewer` |
| `review-pr` | Review a GitHub PR against its base branch into a document pasted back as comments | any | `code-reviewer` |
| `team-doc` | Write an interactive HTML document for a team — guide, runbook by role, research or catalogue — in English with a Ukrainian translation, neutral style | any | — |
| `ux-approval` | Run UI text approval rounds in a shared artifact: create, next round from editors' answers and the project, finalize | any | — |
| `ux-translate` | Translate app UI strings as a UX writer: localization brief, translation, review; deep uk and en packs | any | — |
| `visualize` | Turn a plan, brief or contract into an HTML page: one overall diagram plus a small diagram per point | any | `visual-reviewer` |

`implement-plan` carries `flutter_worktree_setup.sh`, which prepares a fresh
git worktree of a Flutter project: it copies the ignored files the project's
`.worktreeinclude` lists, then runs `fvm install`, `pub get` and `pod install`.
`review-pr` runs the same script from the `implement-plan` folder, so the two
skills are installed together.
`make-plan` and `visualize` run `clarify.py` from the `clarifier` folder to check
the text they write for the reader, so `clarifier` is installed with them.

### `codemap` hook

The hook puts the codemap answer into the agent's context. Neither install
route sets it up, because the plugin keeps the script under a versioned cache
path. Install the skill with `npx skills`, then add the hook:

```bash
npx skills add -g valeriinov/flutter_skills --skill codemap
python3 ~/.claude/skills/codemap/codemap.py install-hook
```

`install-hook` adds three entries to `~/.claude/settings.json` and keeps the
rest of the file. A second run changes nothing. The entries point at
`~/.claude/skills/codemap/`, so they stay valid after an update of the skill.
`remove-hook` deletes them.

Each project needs `python3`, a Dart SDK (`.fvm/flutter_sdk` or `dart` on
`PATH`) and `.dart_tool/package_config.json`: run `pub get` once. The first
search in a project builds the index in the background; `codemap.py build .`
builds it at once. The index is in `.codemap/`, which git ignores.
`CODEMAP_HOOK=off` turns the hook off.

## Subagents

Six Claude Code subagents live in `agents/`:

- **`code-reviewer`** — reviews uncommitted changes for correctness, simplicity,
  consistency with project conventions, architectural fit, duplication, risks,
  and plan compliance when given a plan.
- **`plan-reviewer`** — reviews an implementation plan *before* code is written,
  including an audit of unbacked assumptions.
- **`visual-reviewer`** — reviews a `visualize` page against its source: whether
  the overall diagram alone retells the document, every point's diagram adds to
  it, and every fact appears once without being invented.
- **`worker`** — applies a change the caller already decided (files, change and
  check command in the brief) or runs a mechanical check; returns a question
  instead of a design choice.
- **`device-worker`** — runs one task on a running app on a device or simulator
  and reports the verdict with evidence; never edits product code.
- **`committer`** — splits the tree into local commits by the `commit-changes`
  skill; never pushes.

The plugin installs all six under the `flutter-skills:` prefix. To do it by hand
instead:

```bash
git clone https://github.com/valeriinov/flutter_skills.git
cp flutter_skills/agents/*.md ~/.claude/agents/
```

That `cp` overwrites `~/.claude/agents/code-reviewer.md`,
`plan-reviewer.md`, `visual-reviewer.md`, `worker.md`, `device-worker.md` and `committer.md` if you have agents by those names — check first, or rename
the copies. Use `<project>/.claude/agents/` instead of `~/.claude/agents/` to
scope them to one project.

## Rules files

Neither install route copies these. They are yours to place by hand, and each
command below writes over the destination — check what is there first.

### `templates/AGENTS.global.md` — cross-project rules

Behavior, Dart/Flutter style, member ordering.

Additive, if you already keep a `~/.claude/CLAUDE.md`:

```bash
cp templates/AGENTS.global.md ~/.claude/AGENTS.global.md
printf '\n@AGENTS.global.md\n' >> ~/.claude/CLAUDE.md
```

The `@` line imports the file; everything you wrote in `CLAUDE.md` stays where
it is.

With no `~/.claude/CLAUDE.md` of your own, the file can be the whole thing:

```bash
cp templates/AGENTS.global.md ~/.claude/CLAUDE.md
```

For other agents, install it as `~/.agents/AGENTS.md`.

### `templates/AGENTS.project.md` — one project's rules

Architecture and naming rules for a single project. Copy it to your project root
as `AGENTS.md` and adapt it. This is the file the naming skills operate on:
`naming-conventions` writes a `## Naming Conventions` section into it, and
`naming` reads that section back when judging a name. Other skills read it too —
`dart-documentation` honors a `## Documentation` section, and `review-changes`
treats `## Review Conventions` as mandatory context.

## Helper tooling

[`docs/helpers.md`](docs/helpers.md) covers the tooling around the skills: a
token-saving CLI proxy, output-shaping plugins, a statusline, worktree
hooks. Config examples live in [`docs/examples/`](docs/examples/).
