---
name: codebase-brain
description: Use for any multi-file work in a codebase (starting, continuing, finishing, onboarding, mapping a repo). Orient with `python3 brain/brain.py brief "<task>"` (~600 tokens), navigate with ctx/find/outline/show/impact instead of reading files, run tests through `run`, keep lessons, handoff and STRUCTURE.md true, and set the brain up in a new repo (`init`). Skip for a trivial one-file edit.
---

# Codebase Brain (v2.4)

The brain = `AI_GUIDE.md` (rules, router, changelog) + `STRUCTURE.md` (every file, one line) + `symbols.idx` (symbol -> file:start-end + params; globals, panels, CSS tokens; nested/common helpers hidden unless `--all`) + `docs/LESSONS.md` + `docs/HANDOFF.md` + `brain/brain.py` (the tool). Goal: **least tokens, most accuracy**. Reading AI_GUIDE+STRUCTURE whole costs 10-50k tokens; `brief` costs ~600-900.

## 0. Output rules (default; the user's own instructions win)
No narration ("let me check..."). No recap of what you just did. No asking permission for obvious steps. Code/diff first. Final reply = **what changed / what could not be verified / what the owner must decide**. Park owner decisions in the plan instead of guessing.

## 1. Detect
`brain/brain.py` exists -> **use mode** (section 2). Missing -> **set-up mode** (section 3); do not start feature work first unless told to. No `python3`? Try `python`; if neither exists, say so and fall back to normal search/read.

## 2. Use mode
1. `python3 brain/brain.py brief "<task in a few words>"` -> rules, project, git status (**if BEHIND: `git fetch origin && git rebase origin/<main>` first**), plan step, last handoff, and the files / symbols / tests / lessons for the task. This replaces reading AI_GUIDE.md and STRUCTURE.md. Never read those, `symbols.idx`, or generated/built files whole.
2. Need more, in this order of cost: `guide <section>` · `map <DIR>` · `ctx "<words>"` (find by meaning) · `find NAME` · `outline FILE` (symbols + line ranges) · `show NAME` (one body, exact range). A name not found? `find NAME --all` also lists nested/common helpers. Then · `Read` with offset/limit.
3. **Before reading or editing a symbol: `explain NAME`**: definition, body, callers with blast radius (HIGH/MEDIUM/LOW), tests and lessons in ONE call (replaces find + show + impact + tests-for). HIGH = say so and keep the change minimal/backward compatible. Every call site: `impact NAME`.
   **After editing: `show NAME --since`** prints only the lines that changed since you last looked.
   **A reply "unchanged since shown N min ago"** means that exact text is already earlier in this conversation: use it, do not ask again (`--again` only if your context was cleared; changed code is never served from this cache).
   Unsure which command? `python3 brain/brain.py when`. Building the system prompt yourself? Put `python3 brain/brain.py prefix` first (byte-identical between sessions, cache-friendly).
4. Big work: copy `docs/PLAN_TEMPLATE.md` to `docs/<NAME>_PLAN.md`; work the first unchecked step; tick + Notes + log. Research facts in 2+ sources; never invent tables/formulas/API behaviour; record links.
5. Edit small and exact, in the feature's own file. A test per feature. UI: screenshot at phone width and LOOK at it.
6. **Run builds/tests with `python3 brain/brain.py run "<cmd>"`**: failures + summary only; the full log is in `brain/.cache/last_run.log` (grep it). Never paste long passing logs. `check --changed` runs only the tests that cover your changes.
7. Finish: `diff` (lists new files not yet in STRUCTURE.md) -> update `STRUCTURE.md` -> one changelog line (AI_GUIDE section 7) -> `learn "what cost time" --ref file` -> `check --changed`.
8. Unfinished or context getting long? `handoff "half done: X; verify Y"` - the next chat starts from it automatically.
9. Commit with attribution, `secrets --staged` (the hook does it), rebase on the base branch, push, verify the remote. Visible UI change: commit locally, wait for approval. Never force-push shared branches.

## 3. Set-up mode (new repo)
1. Install: `python3 <skill folder>/scripts/install.py . --tool auto` (the skill folder is `.claude/skills/codebase-brain` or `~/.claude/skills/codebase-brain`; it bundles the brain). No bundled installer? Follow `INSTALL_FOR_AI.md` of https://github.com/digitalboy69/Brain-kit (clone to a temp folder, run its `install.py`, delete the clone).
   This copies `brain/`, runs `init` (config, AI_GUIDE.md, STRUCTURE.md draft, tool pointer files, pre-commit hook), builds `symbols.idx` and self-tests.
2. `python3 brain/brain.py ready` -> do what it lists until it prints READY: fill AI_GUIDE.md (every bullet of Project in 10 lines + the `(FILL IN)` sections: Architecture in 10 lines, **Router**: one row per feature, user words -> files -> 2-4 symbols, Gotchas) and delete the marker; replace every "describe me" in STRUCTURE.md (what the file DOES, one line); put real build/syntax/test commands in `brain/brain.json` -> `commands` (+ `test_cmd` with `{test}`), or set `commands_checked`.
3. `python3 brain/brain.py audit` has no ERROR. Do not change source code. Commit only if asked.

## 4. Self-improvement loop (every task, cheap, compounding)
- **Mistake or failed command you then fixed** -> `learn "what broke -> the fix" --ref file --test testfile` (one line; `audit` flags it when the file/test vanishes).
- **Same command 3x** -> `recipe add NAME "cmd" --note why --test file`; use `do NAME` afterwards (names are in `brief`: one word instead of a long command).
- **`ctx`/`find` pointed at the wrong file** -> `bench add "the user's words" right/file`; `bench` prints hit@1/hit@5 and the exact Router row that fixes each miss. Accuracy only rises if misses are written down.
- **End of task** -> `retro` (local log `brain/.cache/usage.jsonl`, never sent): unrecorded mistakes, repeated commands, find misses, token-heavy commands (`ctx --max 600`, `show --lines N`). Act on it, then `audit`.
- Keep notes tiny (one line, one path). Never store secrets in lessons or recipes (recipes refuse them).

## 5. Quality bar
- Router rows use the user's words ("PDF export fails"), not jargon. STRUCTURE lines say what a file DOES. A lesson = what went wrong + the fix + `--ref` to the file/symbol (so `audit` can tell when it goes stale).
- Never put secrets, tokens or personal data in any brain file.

More: `references/working-method.md`, `references/prompts.md`.
