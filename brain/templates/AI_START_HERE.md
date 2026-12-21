# AI start here ({{PROJECT}})

**Start prompt the owner pastes in a new chat:**
> Run `python3 brain/brain.py brief "<task>"` and follow docs/AI_START_HERE.md. Task: <continue the plan X / describe the task>. Keep replies short.

## Session loop (the same every time)
1. `python3 brain/brain.py start` - branch, behind the base?, next unchecked plan item. If behind: rebase first.
2. Do NOT read `AI_GUIDE.md`, `STRUCTURE.md` or `symbols.idx` whole: `brief` already carries what you need. Go deeper with `guide <section>`, `map <DIR>`, `ctx "<words>"`, `find NAME`, `outline FILE`, `show NAME` (the index stores exact line ranges; read only that range).
3. Work the next step of the plan. Small edits, own files, a test per feature.
4. `python3 brain/brain.py check --changed` (index, structure, secrets, build, syntax, only the tests that cover your change). Run any command through `run "<cmd>"`.
5. Update `STRUCTURE.md` (files), the plan (tick + Notes + log), `AI_GUIDE.md` section 7 (one line), `learn "..."` for anything that cost time. Unfinished? `handoff "state"`.
6. Commit with the attribution lines, rebase, push, verify the remote. UI changes: screenshots first, wait for approval.
7. Reply: what changed / what could not be verified / what the owner must decide.

## Spend tokens once (v2.4)
- **Before touching X:** `explain X` = definition + body + callers + tests + lessons in one call. Do not chain `find` + `show` + `impact` + `tests-for` by hand.
- **After editing X:** `show X --since` prints only the changed lines, not the whole body again.
- **"unchanged since shown N min ago"** means that exact text is already earlier in this conversation. Use it; do not re-ask. Add `--again` only if your context was cleared or compacted. Changed code is never served from this cache.
- **Unsure which command?** `python3 brain/brain.py when`.
- **Building a system prompt?** Put `python3 brain/brain.py prefix` first; it is byte-identical between sessions, so provider prompt caching applies. Add `brief` (session state) after it.

## Self-improvement loop (this is how the brain gets better the more you use it)
- A command failed and you fixed it, or you made a mistake: `learn "what broke -> the fix" --ref file --test testfile` (one line; `audit` flags it when the file or test vanishes).
- You ran the same command 3 times: `recipe add NAME "cmd" --note why --test file`, then `do NAME` (names are listed in `brief`).
- `ctx` or `find` pointed at the wrong file: `bench add "the words the user used" right/file`; `bench` shows hit@1/hit@5 and prints the Router row that fixes each miss.
- End of every task: `retro` (local log only): mistakes not yet recorded, repeated commands, find misses, token-heavy commands. Act on what it lists, then `audit`.

## Lessons learned (add a line every time something cost time)
-
