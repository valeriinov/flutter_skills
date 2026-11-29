# Helpers

Optional tooling the author runs next to the `flutter-skills` plugin. Nothing
here is required by the skills; every section stands on its own.

Paths below are relative to a checkout of this repo:

```bash
git clone https://github.com/valeriinov/flutter_skills.git && cd flutter_skills
```

Snapshots referenced below live in `docs/examples/`:

- `docs/examples/settings.json` — only the `hooks`, `enabledPlugins`, `attribution` and
  `extraKnownMarketplaces` keys. It is not a complete
  settings file: **merge** these keys into your own `~/.claude/settings.json`.
  It also registers the `anthropics/skills` marketplace, unrelated to the
  plugins below — keep or drop it.
- `docs/examples/CLAUDE.md` — the author's personal `~/.claude/CLAUDE.md`, verbatim.
- `docs/examples/model-routing.json` — the author's `~/.claude/model-routing.json`, verbatim.
  It maps a subagent role to a model: `scout` for search in `make-plan` and
  `backend-contract`, `implement-worker` and `fix-worker` for `implement-plan` and
  `review-changes`, and one role per agent type: `worker`, `device-worker`, `committer`,
  `pr-preparer` (a project agent). Copy it to `~/.claude/model-routing.json` to use it. The hook
  `docs/examples/hooks/model-routing.py` reads only `model` and sets it on the `Agent` call. It
  finds the role from the last skill in the transcript, the agent type and the description
  prefix (`Scout…`, `Fix…`). The value `inherit`, any other call or a missing file keeps the
  default model.

## Plugins (Claude Code)

Install pattern, per plugin:

```
/plugin marketplace add <owner/repo>
/plugin install <name>@<name>
```

### claude-hud — `jarrodwatts/claude-hud`

Statusline HUD.

```
/plugin marketplace add jarrodwatts/claude-hud
/plugin install claude-hud@claude-hud
/claude-hud:setup
```

Run `/claude-hud:setup` after install. Do not copy a `statusLine` block from
someone else's settings — it carries machine-specific paths.

### i-have-adhd — `ayghri/i-have-adhd`

Action-first output shaping.

```
/plugin marketplace add ayghri/i-have-adhd
/plugin install i-have-adhd@i-have-adhd
touch ~/.claude/.i-have-adhd-always   # always-on
```

The `UserPromptSubmit` echo hook in the settings example is the author's own
reminder line, in Russian. Optional — edit the text or drop the hook.

## RTK — token-saving CLI proxy

Rewrites shell commands (`git status` → `rtk git status`) and trims their output.

```bash
brew install rtk
rtk --version   # rtk X.Y.Z
rtk gain        # must work; if not, a different "rtk" binary may be on PATH
```

The `PreToolUse` hook on `Bash` in the settings example — `rtk hook claude` —
does the rewriting. Install rtk before merging that entry, or drop the entry.

Give the agent the meta commands:

```bash
cp docs/examples/RTK.md ~/.claude/RTK.md
echo '@RTK.md' >> ~/.claude/CLAUDE.md
```

## Worktree hooks

Three scripts. Two of them put every worktree Claude Code creates in
`<repo>/.worktrees/<name>`. They need `jq` and `rsync` on `PATH`.

```bash
mkdir -p ~/.claude/hooks
cp docs/examples/hooks/*.sh docs/examples/hooks/*.py ~/.claude/hooks/
```

Wired by the two `$HOME/.claude/hooks/...` entries in the settings example:

- `WorktreeCreate` → `worktree-create.sh` fetches `origin`, creates the branch
  `worktree-<name>` from the origin default branch (`HEAD` without a remote),
  and copies into the worktree the gitignored files that `.worktreeinclude`
  lists. Claude Code reads the worktree path from the last line of stdout.
- `WorktreeRemove` → `worktree-remove.sh` removes the worktree and deletes its
  `worktree-*` branch.

`git-post-checkout.sh` is a git hook, not a Claude Code hook. It covers every
plain `git worktree add`: it copies into the new worktree the gitignored files
that the main tree's `.worktreeinclude` lists, and skips files that exist.
Link it per project into the directory that `core.hooksPath` names, or into
`.git/hooks` when the project sets none:

```bash
ln -s ~/.claude/hooks/git-post-checkout.sh .git/hooks/post-checkout
```

A link inside a tracked hooks directory goes into `.git/info/exclude`, so it
stays local.

## Personal CLAUDE.md via `@` imports

Recipe for `~/.claude/CLAUDE.md`:

```markdown
# CLAUDE.md

@AGENTS.global.md

## Personal additions
...

@RTK.md
```

```bash
cp templates/AGENTS.global.md ~/.claude/AGENTS.global.md   # next to CLAUDE.md
```

`docs/examples/CLAUDE.md` is the author's file as-is. Before reusing it:

- "Review Routing" and "Skills and agents" name personal skills — `review-pr`,
  `weekly-retro`, `add-openrouter-picker-model`, `export-flutter-skills`. Drop
  those lines unless you have the same skills.
- "Output Shape" presumes the `i-have-adhd` plugin.
