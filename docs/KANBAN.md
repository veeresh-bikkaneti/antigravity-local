# Scrum board

The project board, kept as a markdown table so anyone can edit it on GitHub. The live site renders it as the
Board page: swim lanes (rows), statuses (columns) and the SDLC phase on every card. GitHub Projects is not set
up yet: the `gh` login works for pull requests but lacks the project scope (`gh auth refresh -s project` adds it).
Last updated Dec 10, 2026, after PR 165 merged.

How to read it: a card lives in one lane, has one status, and sits in one phase of the delivery cycle
(Plan, Design, Build, Test, Release, Operate). Size is relative effort for one focused PR (S, M or L). Type is Story, Bug, Task or Spike, and Goal ties a card to a goal below (or `-`).
Move a card by changing its Status cell.

## Iteration

- Dates: Dec 9 to Dec 10, 2026
- Goal: Fix the four reported install and chat problems, and make the fixes provable on Windows CI.
- Next goal: Prove it works end to end, then prove it is worth using.

## Metrics

- Unit tests: 2,000+ | asserted floor; the whole suite runs on every pull request
- Windows CI tests: ~150 | asserted; launcher and path guards run for real on a Windows runner
- Open pull requests: 1 | measured with `gh pr list`; #167, this board, is waiting on review
- Merged this iteration: 8 | measured from git, pull requests 158 to 165 (the tide table counts the same)

## Definition of done

- Tests are added or updated in the same pull request, and green on CI (ubuntu, docker and Windows).
- Features and refactors get an independent review of the diff before they are marked ready.
- The owner merges. Agents never merge.
- Docs and the tech debt ledger are updated where behavior or debt changed.

## Decisions

Newest last. Format: `Date: what we decided | why | revisit when`.

- Dec 10, 2026: The board's charts are goal channels and a tide table; no burnup or velocity chart | Cards carry no closed dates and the iteration is two days, so either chart would be invented | when cards get a closed date, or after three iterations
- Dec 10, 2026: A card belongs to at most one goal, set in the Goal column | Goal progress stays countable from the card table, with no second source to keep in sync | if a card truly serves two goals
- Dec 10, 2026: Cards are typed Story, Bug, Task or Spike, like Jira | The owner asked for a Jira or Azure DevOps look, and the type changes how a card is read | if no one uses the type to decide anything

## Goals

Each goal owns the cards tagged with its ID in the Goal column. The board shows a channel per goal: one segment per card, filling in as cards reach Done.

- G1: Refuse system folders | This iteration | Installs inside Windows or Program Files are refused, in every launcher
- G2: Clean uninstall | This iteration | One command previews, asks, and never touches `workspace/`
- G3: Tool calls keep working | This iteration | Tool calls survive the bigger-context copy, and raw ones get a hint
- G4: Home Chat: how to turn on | This iteration | The Home Chat page tells you how to turn it on instead of looking active
- G5: Provable on Windows | This iteration | Windows-only behavior is tested for real on CI
- G6: End-to-end proof | Next | Prompts written and films shot, then the run itself on a fresh Windows clone
- G7: Prove it is worth using | Next | The usefulness evaluation says whether it finishes real tasks

## Cards

| ID | Lane | Phase | Status | Size | Type | Goal | Card | Proof |
|---|---|---|---|---|---|---|---|---|
| D-01 | Platform | Build | Done | L | Bug | G1 | **Windows install guard.** System folders are refused, with clone-from-home steps, in every launcher | PR 158, 163 |
| D-02 | Product | Build | Done | M | Story | G2 | **Clean uninstall.** `python run.py --uninstall` previews, asks, and always keeps `workspace/` | PR 158 |
| D-03 | Product | Build | Done | M | Bug | G3 | **Tool calls survive the bigger-context copy.** The base chat template carries over, and raw tool text gets a hint in bare, fenced and tagged forms | PR 158, 161 |
| D-04 | Product | Build | Done | S | Bug | G4 | **Home Chat page says how to turn it on** instead of looking active | PR 158 |
| D-05 | Debt | Build | Done | M | Task | G1 | **One path-under-root check** replaces four copies, and fixed two bugs (Program Files, drive roots) | PR 163 |
| D-06 | Platform | Release | Done | M | Task | G5 | **Windows CI job.** Windows-only tests now run for real instead of being skipped | PR 159, 163 |
| D-07 | Quality | Test | Done | L | Task | G6 | **Blackbox film pass.** 17 films of every capability, two re-shot after the guard fix | local films |
| D-08 | Quality | Plan | Done | S | Task | G6 | **Tester prompts** for the blackbox run and the usefulness evaluation | PR 164 |
| D-09 | Docs | Operate | Done | S | Task | - | **Tech debt ledger and board refreshed** | PR 165 |
| R-01 | Docs | Operate | In review | M | Story | - | **This dashboard** on the live site: swim lanes, statuses and SDLC phases | this change |
| N-01 | Quality | Test | Ready | L | Task | G6 | **Run the blackbox end-to-end prompt.** About 60 cases, roughly 3 hours of agent time, never run | `tests/prompts/blackbox-e2e.md` |
| N-02 | Quality | Test | Ready | L | Task | G7 | **Run the usefulness evaluation.** 12 tasks, 4 traps and a chat rubric, roughly 6 hours | `tests/prompts/usefulness-eval.md` |
| N-03 | Quality | Test | Ready | S | Spike | G6 | **Try the model from the bug report**, `qwen2.5-coder:14b-ctx32k`. Never run | ledger |
| N-04 | Product | Build | Ready | S | Bug | G6 | **Startup warning on fresh Windows clones.** "Homeport didn't come up in time" prints because startup waits only 10 seconds | ledger |
| N-05 | Product | Build | Ready | S | Bug | G6 | **Setup demo needs about a 16k window** to write `index.html` | ledger |
| B-01 | Quality | Test | Backlog | M | Task | G6 | **Smoke-test Linux and macOS.** Unit tests only today | none yet |
| B-02 | Quality | Test | Backlog | M | Task | - | **Windows CI beyond a chosen set.** About 150 of roughly 2,050 tests run there | ledger |
| B-03 | Product | Build | Backlog | M | Spike | - | **Novice-surface sweep.** Audit the remaining novice surfaces for raw tracebacks | none yet |
| B-04 | Product | Design | Backlog | M | Story | - | **General `doctor`.** Show the loaded model's live window | none yet |
| B-05 | Platform | Release | Backlog | S | Task | - | **Tag the next release** so fresh clones match main (the owner's call) | none yet |
| B-06 | Platform | Plan | Backlog | S | Task | - | **Real GitHub Projects board.** Needs `gh auth refresh -s project` | none yet |
| B-07 | Debt | Design | Backlog | M | Spike | - | **One containment helper?** Five other path checks answer a different question | ledger |
| B-08 | Debt | Build | Backlog | M | Bug | - | **Agent output safety.** Terminal escape codes, `HANDOFF.md` contents, demo page origin (RC-24, 25, 26) | ledger |
| B-09 | Debt | Build | Backlog | M | Bug | - | **Model fit ignores the KV cache**, so a card can be told a model fits when it does not (RC-10, RC-31) | ledger |
| B-10 | Debt | Build | Backlog | S | Bug | - | **Site gate fails on main** for the phone guide "On this page" check | ledger |

## Testing

- The unit suite (2,000+ tests) and the docker end-to-end run on every pull request, on ubuntu.
- The Windows job runs the launcher and path-guard tests, `test_paths.py`, `test_agent_setup.py`, `test_project_memory.py` and `test_v122_shell.py` for real.
- Local end-to-end: `python tests/e2e.py local`. CI runs the docker one.
- Not measured yet: how often it finishes real coding tasks, speed against a plain model, and Linux or macOS behavior beyond unit tests.
- Known gap: Windows CI covers a chosen set, not the whole suite. `check_test_moves` flags re-pointed assertion lines and needs a reviewer's judgment.

## History: earlier rounds, done

- Track A landed in PR #137: session-open fallback, both-converters test, 4,096 wording, untested auto-pick label, Windows shell detection, `--setup-doctor`.
- Enter on the model menu says "Keeping your pick". A piped or `--yes` run still says most capable.
- Two watch films. Setup: clone, .\run.bat, the model menu, the context line, one file at You >. Then a page walkthrough once the server is up: status, command, Home Chat, the Blender island, request path, timeline, details, budget, needs, and Harbor (create, chat, remember, forget, hard reset).
- Track C Home Chat later landed as the Fridge UI (PR #148). The old card is stale.

## History: review notes

- Track B docs consistency was on `docs/track-b-consistency` (PR #133, closed). Read that PR before reopening the card.

## History: done before that

- Typed `verify_claims` + first-session retry without tools (PR #123)
- LEVEL CLEAR / System Online only after the session opens (PR #123)
- Cmd vs PowerShell split in README and FIRST_RUN_WINDOWS (PR #123)
- `--serve` page labelled "Memory search / This is not chat" (PR #123)
