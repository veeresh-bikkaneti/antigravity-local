# Kanban (fallback board)

GitHub Projects is not set up yet: the `gh` login works for pull requests, but it lacks the
project scope (`gh auth refresh -s project` adds it), so no Project board could be created
or read. This file is the board until then, and the live site shows it as the Board page.
Last updated Dec 10, 2026, after PR 163 and PR 164 merged.

## Next up

- Run the blackbox end-to-end prompt (`tests/prompts/blackbox-e2e.md`). About 60 cases, an agent needs roughly 3 hours. It has never been run.
- Run the usefulness evaluation (`tests/prompts/usefulness-eval.md`). 12 coding tasks, 4 traps and a chat rubric, with pass bars set before the run. About 6 hours. This is what turns "it works" into "it is worth using".
- Try the model from the original bug report, `qwen2.5-coder:14b-ctx32k`. The template fix was proven on `qwen2.5:14b`; this exact model has not been run.
- Smoke-test Linux and macOS. Both have unit-test coverage only today.

## Done this round (Dec 9 to 10, 2026)

- PR #158: the Windows install guard, `python run.py --uninstall`, bigger-context copies that keep the base chat template, and a Home Chat page that says how to turn it on.
- PR #159: the `test_agent_setup` short-path fix, with that test back in the Windows CI job.
- PR #161: raw tool calls are noticed in fenced and tagged forms too, and the demo prints the `--probe` hint.
- PR #163: one path-under-root check (`agl/core/paths.py`) instead of four, which also fixed two bugs: Program Files was never seen on real Windows, and a drive root was not treated as an ancestor.
- PR #164: the two tester prompts above.
- CI: a `windows-guards` job on a Windows runner, so Windows-only tests are no longer skipped.
- Film pass: 17 narrated films of every capability, two re-shot after the guard fix.

## Tech debt

The full ledger is the Tech debt page (`docs/TECH_DEBT.md`). About 37 rows are open. The ones worth knowing first:

- "Homeport didn't come up in time" prints on every fresh Windows clone, because startup waits only 10 seconds (tested, 5 of 5 runs).
- The setup demo only writes `index.html` when the model has about a 16k window (tested).
- Agent output safety: raw terminal escape codes are printed (RC-25), command output lands in `HANDOFF.md` (RC-26) and the demo page has no origin check (RC-24). All inferred from the audit, not yet reproduced.
- Model fit ignores the KV cache, so an 8 GB card can be told a 14B model fits (RC-10, RC-31).
- The site's `npm run gate` fails on main for the phone guide "On this page" check (tested, older than this round).

## Testing

- Unit suite: 2,055 tests when PR 163 merged. CI runs all of them on ubuntu, plus the docker end-to-end run.
- Windows: the `windows-guards` job runs the launcher and path-guard tests, `test_paths.py`, `test_agent_setup.py`, `test_project_memory.py` and `test_v122_shell.py`, about 150 tests, for real.
- Local end-to-end: `python tests/e2e.py local` (CI runs the docker one).
- Not measured yet: how often it actually finishes real coding tasks, speed against a plain model, and Linux or macOS behavior beyond unit tests.
- Known gaps: Windows CI covers a chosen set, not the whole suite; `check_test_moves` flags re-pointed assertion lines and needs a reviewer's judgment.

## Earlier rounds, done (landed after this board was written)

- Track A landed in PR #137: session-open fallback, both-converters test, 4,096 wording, untested auto-pick label, Windows shell detection, `--setup-doctor`.
- Enter on the model menu says "Keeping your pick". A piped or `--yes` run still says most capable.
- Two watch films. Setup: clone, .\run.bat, the model menu, the context line, one file at You >. Then a page walkthrough once the server is up: status, command, Home Chat, the Blender island, request path, timeline, details, budget, needs, and Harbor (create, chat, remember, forget, hard reset).
- Track C Home Chat later landed as the Fridge UI (PR #148). The old card is stale.

## Review

- Track B docs consistency was on `docs/track-b-consistency` (PR #133, closed). Read that PR before reopening the card.

## Backlog

- Release parity: tag the next release so fresh clones match `main` (owner's call; tagging is a publication)
- G5 sweep: audit every remaining novice surface for raw tracebacks (demo and wizard covered by tests today)
- General `doctor`: extend `--setup-doctor` with the loaded model's live window once Ollama reports it

## Done (already on main before this round)

- Typed `verify_claims` + first-session retry without tools (PR #123)
- LEVEL CLEAR / System Online only after the session opens (PR #123)
- Cmd vs PowerShell split in README and FIRST_RUN_WINDOWS (PR #123)
- `--serve` page labelled "Memory search / This is not chat" (PR #123)
