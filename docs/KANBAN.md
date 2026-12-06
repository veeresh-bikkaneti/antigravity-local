# Kanban (fallback board)

GitHub Projects could not be used from the build machine: the stored `gh` credential is
invalid (`gh auth status` reports the token for veeresh-bikkaneti is not valid), so no
Project board could be created or read. This file is the board until a valid credential
exists. One card per checklist item from the Kenny first-run report
(`REPORT-keny-walkthrough`, kept outside the repo).

## Review (built, waiting on the owner's manual test)

- Track A: shell session-open fallback + no traceback on novice surfaces: branch `fix/track-a-first-run`
- Track A: both-converters tool contract test (incl. Gemma no-tools): branch `fix/track-a-first-run`
- Track A: 4,096-window plain wording + options (picker/banner/README): branches `fix/track-a-first-run`, `docs/track-b-consistency`
- Track A: untested labelling on an unproven auto-pick: branch `fix/track-a-first-run`
- Track A: Windows shell detection in the failure message: branch `fix/track-a-first-run`
- Track A: `--setup-doctor` self-check: branch `fix/track-a-first-run`
- Track B: README / `--serve` help / context wording consistency: branch `docs/track-b-consistency`
- Track C: Home Chat: siloed personas, hard reset, PIN-gated opt-in bind: branch `feat/track-c-home-chat`

## Backlog

- Release parity: tag the next release so fresh clones match `main` (owner's call; tagging is a publication)
- G5 sweep: audit every remaining novice surface for raw tracebacks (demo and wizard covered by tests today)
- General `doctor`: extend `--setup-doctor` with the loaded model's live window once Ollama reports it

## Done (already on main before this round)

- Typed `verify_claims` + first-session retry without tools (PR #123)
- LEVEL CLEAR / System Online only after the session opens (PR #123)
- Cmd vs PowerShell split in README and FIRST_RUN_WINDOWS (PR #123)
- `--serve` page labelled "Memory search / This is not chat" (PR #123)
