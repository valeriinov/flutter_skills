---
name: implement-plan
description: Implement a plan file step by step, verify, then review the diff. Use for "имплементируй план plan/X.md", "implement the plan"; always in a new session.
---

0. A new session only. If make-plan ran in this conversation, or this
   conversation wrote the plan, do not implement here, whatever the request
   says: start a new session instead: `start_session` with `initiation`
   "user_asked", `context` "fresh", `cwd` = the folder that holds the plan's
   `plan/`, `use_worktree` false, `permission_mode` "auto", the prompt
   `имплементируй план <plan path>` plus the step or stage the user named, a
   `background` naming the plan; then report the session and stop. A refused
   start → an own_initiative card when that folder is this session's,
   otherwise the prompt and the folder for the user. Without session tools →
   the prompt and the folder for the user.
1. Read the plan file the user names (a folder `plan/<name>/` means its
   `plan.md`); ask for the path if none is given. If the user names a step, do
   only that step. If the user names a stage and the plan has `## Stages`, do
   only that stage's steps: refuse while a stage it depends on is not `done`,
   and set its status cell to `in progress` before editing.
2. Worktree: if the front matter sets `worktree:` and that directory does not
   exist, run `git worktree add -b <branch> <worktree> <sha from base>`, or
   `git worktree add <worktree> <branch>` when the branch already exists; then
   run `bash <this skill's base directory>/flutter_worktree_setup.sh
   <worktree>` from the repository root (it copies the files `.worktreeinclude` lists, fetches the SDK,
   packages and pods, and skips what the project lacks); then run the
   project's worktree setup script if the project rules name one. All
   code edits, lint and tests run inside the worktree; without `worktree:`,
   work in the current tree. Plain `git` only, no harness worktree tools.
   The plan and its comments live in `plan/` of the main tree — from inside a
   worktree it is the first `worktree` entry of `git worktree list --porcelain`;
   write every plan status update there, never to a copy in the worktree.
3. Before editing, verify the plan's file references still exist and compare the
   `base` sha with the worktree/branch HEAD; flag drift and divergence.
4. Implement exactly what the plan says — no scope creep. What the plan, the
   requirements, the design, the contract and the code do not answer is a
   blocker: stop the step and ask the user, never work around it. What they
   answer is never a question.
5. Subagents by default; «без субагентов» in the request turns them off. The
   main session splits the steps into at most 4 chunks by change contract —
   steps editing the same files go together, a stage is one chunk — and spawns
   a fresh worker per chunk with the plan path, the chunk's step ids and their
   `verify`, demanding a reply of at most 15 lines: what changed, the verify
   result, blockers or "none". In Claude Code, a hook gives each worker the `model` of
   role `implement-worker` from `~/.claude/model-routing.json`; a worker's
   description never starts with `Fix`. A single chunk (the user named one step, or every step
   edits the same files) → the main session implements it itself, no worker.
   A step with a device run longer than a few minutes is launched by the main
   session in the background with its report written to a file; reading the
   report and the fixes go to the next fresh worker. Without a worker, the
   main session reads the report and makes the fixes.
6. Verify: if the project has a lint skill use it, otherwise run
   format + analyze + tests for the stack. Fix until clean. Each test the diff
   adds for a fix or a behaviour runs once against the code without that change
   and must fail; the failure path the requirements name has a test of its own.
   Then reread every comment line the diff adds and delete each one the comment
   rule does not allow.
7. Dartdoc: when the diff changes `.dart` files, run `python3
   ../clarifier/clarify.py check <worktree or current tree> --dart --base <plan
   base sha>` from this skill's folder (no `base:` in the plan → `--base HEAD`).
   Fix each hint on the lines the diff changes. Then run the check a second time.
8. When the plan or its last stage is done, run the `code-reviewer` agent
   (listed as `<plugin>:code-reviewer` when installed as a plugin; if no such
   agent is available, do the review inline by the same criteria and say so)
   on the range `<plan base sha>...HEAD` plus uncommitted changes (no `base:` in
   the plan → the uncommitted changes), passing the plan file path and content —
   ask it to check plan compliance (every planned step implemented, nothing
   beyond plan scope) alongside its normal criteria.
   The prompt carries no file list and no "out of scope". Depth by the count of
   non-generated files in the range: ≤ 25 — one agent; over 25 — two passes
   as `review-pr` §3: one agent per layer of the project's actual tree, then
   one agent over the whole range. Verify each finding against the code yourself;
   drop the ones that do not hold, naming in one line which and why.
   Before fixing, record a snapshot — `git stash create` (empty output →
   `HEAD`) — and the list `git ls-files --others --exclude-standard`. Fix every
   verified finding, Minor included, yourself; spawn up to 4 workers only when
   there are more findings than you fix yourself.
   A fix that changes behaviour gets a test that fails without the fix and passes with it.
   A fix with no behaviour to test gets no test: docs, comments, names, code format, a moved file.
Each fix passes four checks before the re-review, and each worker brief names them:
a fixed or new test fails with the fix reverted; a fact a changed doc line states matches
the code it names; `python3 ~/.claude/skills/clarifier/clarify.py check <tree> --dart
--base <snapshot> --strict` exits 0; a new helper, widget or style has no match in the
project (grep before you write it).
   These workers take role
   `fix-worker`: each description starts with `Fix`, and the hook from step 5
   gives the model. Then one
   re-review, whatever the size of the fix: one `code-reviewer` over `git diff <snapshot>` plus, read whole,
   the untracked files the fix created (absent from that list) or edited,
   Significant and above; verify and fix what it finds, no third round. When
   running a stage, set its status cell to `done`.
9. Report in Russian, one line each: что теперь работает, результат проверки,
   вердикт ревьюера, блокеры (только если есть). An unapproved deviation never
   lands in a commit. End with a single
   offer to commit — never commit without confirmation. When `brief.json`
   lies beside the plan, the user reads only the brief page. In a question,
   reply or report to the user, name a step by the title of the brief section
   that names it. When that section names more than one step, add ` · ` and
   the step heading text without its `S<n> · ` prefix. Without `brief.json`
   beside the plan, use only the step heading text without its `S<n> · `
   prefix.
   Never show a bare step id (S5, T2) to the user. A question to the user has
   the shape of a brief question. It says what the user must decide and why
   it is important. Then it gives one concrete example, 2–3 options with the
   consequence of each, and a recommendation. Write it in plain words for a
   reader who has not seen the code. Before you send a question, write it to
   a temporary `.md` file and run `python3 ../clarifier/clarify.py check
   <file> --lang ru` from this skill's folder; fix each error and each hint.
