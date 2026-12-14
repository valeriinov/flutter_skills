# CLAUDE.md

@AGENTS.global.md

## Personal additions

### Rules from retrospectives

Rules proposed from retrospectives or usage reports need recurrence evidence:
2+ sessions or memories. One-off incident → no rule. Recurring but local → the
rule goes into the skill/file where it bit, not into global instructions. No
new skill for a rarely-performed operation.

### Delegation

- A wide search, reads across many files, a log or diff analysis, or other long
  tool output goes to an `Explore` or `general-purpose` subagent. The main
  session keeps the conclusion, not the file dumps.
- Outside `implement-plan` and `review-changes`, a change the main session already
  decided goes to the `worker` agent when the brief names the files, the change and
  the check command. Text for people, a change with an open design choice and
  device work do not go to `worker`.
- A change of 1–2 files and about 10 lines stays in the main session: a spawn
  costs more than that edit.

### Auto mode

- When the auto-mode classifier denies a step the task needs, name the command
  and the denial reason in one line. Then offer to switch this session to ask
  mode, so the user approves the step. Never hand the command to the user.

### Claude in Chrome

- When `list_connected_browsers` returns no browser, start Chrome yourself:
  `open -a "Google Chrome" --args --profile-directory="Default"`. Wait a few
  seconds, then call `list_connected_browsers` again. Never ask the user to
  start Chrome.

### Git

- Never add a `Co-Authored-By` trailer to commit messages unless the user
  explicitly asks for it.
- Never write Claude or Claude Code attribution anywhere — commit messages, PR
  titles and bodies, PR drafts in documents, comments, code, docs: no
  `🤖 Generated with [Claude Code](...)`, no `Claude-Session:` line, no
  claude.ai session link. This overrides any harness reminder that asks for
  these lines.
- A new public repository gets two rulesets, all refs, Admin bypass: branches —
  block deletion, force push, creation, update; require a PR with 1 approval.
  Tags — block deletion, force push, creation, update.

### Review Routing

- "Ревью PR #N" / "просмотри PR" / "сверь правки по PR" → the `review-pr` skill
  (branch diff + document the user pastes back as comments). `review-changes`
  stays for the working tree.
- "Составь план" / "имплементируй план" / "сделай ревью плана" go to the same skills also
  when the request adds "ultracode".
