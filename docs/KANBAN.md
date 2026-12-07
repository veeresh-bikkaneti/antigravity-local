# Kanban (fallback board)

GitHub Projects could not be used from the build machine: the stored `gh` credential is
invalid (`gh auth status` reports the token for veeresh-bikkaneti is not valid), so no
Project board could be created or read. This file is the board until a valid credential
exists. One card per checklist item from the Kenny first-run report
(`REPORT-keny-walkthrough`, kept outside the repo).

## Done (landed after this board was written)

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
