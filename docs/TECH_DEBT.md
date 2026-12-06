# Tech Debt Ledger

Architecture plan complete: Phases 0 through 6e are closed.

One row per open item, kept short on purpose. Each row says where the debt lives, which layer owns it
in the target design, and when we plan to clear it: "Fixes in" points at phases of the refactor
roadmap and nothing else. The machine-readable copy of today's boundary violations is the
`[lint.per-file-ignores]` baseline in `ruff.toml`; this page is the human one, so the two should
agree. Sizes are relative effort for one focused PR, and Evidence says how firm the number is.

| Where | What | Layer it belongs in | Fixes in | Size | Evidence |
|---|---|---|---|---|---|
| run.py (root) | Closed in Phase 6e (run.py is a 199-line thin shell, black-clean at 100 columns, parts moved to app, core, platform, ui) | shell | Closed in Phase 6e | L | tested |
| run.py shims | Closed in the Phase 6e follow-up (every alias, tuple alias and forwarder deleted; tests/test_run_shell_shape.py fails if one returns) | per the Layer contract | Closed in Phase 6e | M | tested |
| Patch-target-only aliases | Closed in Phase 6e (23 aliases removed across hardware, probe, download_size, model_wizard; the follow-up removed run.py's ~40 tuple and lambda aliases) | tests follow the code | Closed in Phase 6e | S | tested |
| model_wizard.py | Closed in D3: 115 lines (was 693), only HTTP shims and re-exports left. The catalog is in agl/core/menu.py, HTTP in agl/platform/hub.py and registry.py, and the menu with choose() in agl/ui/model_menu.py (318 lines) | core (catalog, menu building) + platform (HTTP) + ui (choose) | Closed in D3 | L | tested: wc -l model_wizard.py agl/ui/model_menu.py |
| memory.py | Closed in Phase 6e (5 shims removed, callers use agl.platform directly, timeout=60 on graphify) | platform + core | Closed in Phase 6e | L | tested |
| Duplicate HTTP helpers | Closed (#118). download_size.py:53 _get_json, hf_search.py:52 fetch_json and ollama_models.py:19 _get_json hand off to agl/platform | platform (one helper, timeout required) | Closed | M | tested: read the three definitions at 4462733 |
| Duplicate hardware probes | Closed. The only definitions are agl/platform/hardware.py:18 get_system_ram_gb and agl/platform/hardware.py:54 get_hardware_profile. Matches in agl/core/ports.py and agl/app/ports.py are port methods | platform | Closed | S | tested: grep def get_hardware_profile or get_system_ram_gb in Python files, tests excluded |
| Small duplicate names | render in handoff.py, agl/ui/model_menu.py and task_report.py; summarize in handoff.py and task_report.py; _stamp in ledger.py and runlog.py | wherever the owner layer lands | Phases 3 to 6 | S | tested |
| Base URL literal | 1 line left in non-test files: agl/core/vscode_models.py:10 (was 4 in 3 files) | platform (one base-URL default) | root-scripts Lane C | S | tested: grep localhost:11434 in Python files, tests excluded, at 4462733 |
| Picker bypass | code_agent.py, agent_with_workspace.py and test_local.py skip the model picker (one path since 6c; menu still skipped) | app (shared session entry) | Phase 6 | M | inferred (known open item) |
| Agent scripts vs the picker | owner call: route agent scripts through the picker (arena B) instead of the one resolve_model path in agl/app/agent_session.py (arena A, since 6c) | shell/app | Phase 6d | S | inferred |
| Site step lists | Closed in Phase S (#73). site/src/steps.js is the one source and site/scripts/check-steps.mjs fails on drift. The check said the 8 guide steps match | site | Closed | S | tested: node site/scripts/check-steps.mjs |
| Site file sizes | scene.js is 861 lines (was 846). site/public/game/index.html is 1498 lines | site | open | L | tested: wc -l site/src/scene.js site/public/game/index.html |
| Test seams | 31 lines under tests still name run.main, run._main, run._SETUP_ONLY, or run._run_shell (was 18). A search for patch("run.") finds 0. None of the 31 are run.PROJECT_DIR | tests follow the code | Phase 1 | S | tested: grep those run names under tests, then wc -l |
| AGENTS.md stale line | Closed. AGENTS.md line 4 now says the site has site/package.json | docs (rule text, needs maintainer approval) | Closed | S | tested: sed -n 4p AGENTS.md |
| Today's boundary violations | Closed in Phase 6e (ratcheted baseline to 16, run.py and memory.py removed from ruff.toml) | per the Layer contract | Closed in Phase 6e | M | tested |
| Audit follow-ups | docs/audit-2026-11-18.md: no open High; its one Medium (the --model docs) was fixed by PR #66; its Lows and Proposed fix PRs stay there - link, do not re-audit | mixed | Phases 2 to 6 | S | tested |

| check_test_moves whitelist | scripts/check_test_moves.py allows only import and patch-target removals; moving `run.X` test calls to the owner module (138 lines in the 6e follow-up, no assertion touched) is flagged | scripts/check_test_moves.py | open | S | tested |
| run.py eager memory import | run.py imports memory at startup so build_ports can pass memory.index_for_probe; it used to import lazily inside the index call | shell | open | S | tested |
| RealSigint test | win32-skipped on this machine; its stand_in now accepts the ports/out/input_fn kwargs, unverified until CI runs it on Linux | tests | CI | S | inferred |
| banner reaches agent_setup via sys.modules | Closed (Dec 4 audit, finding 2): banner and pick_menu no longer look modules up by name | app (pass it in as a port) | Closed | S | inferred |
| banner and launch reads can disagree | the stage 4 banner (agl/ui/banner.py:174) and setup_run (agl/app/agent_session.py:101) each read the Ollama window, so the number shown and the number written can differ if the model reloads between them | app | open | S | inferred |
| hardware probe on every read | agent_setup.py:196 live_window calls hardware.get_hardware_profile() each time with no cache, so every window read pays the GPU probe again | app | open | S | inferred |
| HANDOFF.md vs checkpoint overlap | HANDOFF.md (written at a rate limit or before a compaction) and .agl/checkpoint.md (plan, done, next) both carry hand-off state. Both stay for now, and the checkpoint pointer names HANDOFF.md as extra reading. Decide later whether one should feed the other | app | open | S | judgment |
| Hero chest emblem | The Homeport-mark emblem on the hero's chest was asked for in the redesign and never built; it needs the owner's yes before work starts (assets/hero/build_hero.py torso) | assets | later polish | S | tested |
| Flat hero drawing still shows eight layers | site/index.html hero-art SVG is only seen while the 3D scene loads; redraw it for ten stops or drop it | site | later polish | S | tested |
| Hero side helmet seam | In the side view the helmet's side shell shows a seam and the shoulder pad hides its lower edge (assets/hero/build_hero.py helmet); look approved as-is | assets | later polish | S | inferred |
| Phone guide "On this page" covered | Pre-existing on main: `npm run gate` fails with `guide-coding-apps@phone: something covers summary "On this page"` at 33d653b, before the hero work. Not fixed in PR #112 | site | open | S | tested: npm ci, npm run build, npm run gate in a temp worktree of origin/main, 2026-12-03 |
| Tests that start real programs | Partly closed (feat/vortex-new-ui): tests/real_tool.py refuses unmarked process starts; 37 tests are marked @real_tool because the real tool is their point. Left: 122 real starts on Windows come from those marked tests | tests | Closed for unmarked starts | M | tested: .ai-context popen log, Windows, 156 before, 122 after, 0 with AGL_SKIP_REAL_TOOLS=1; Linux not measured |
| NO_COLOR in the outer shell broke tests | Closed (feat/vortex-new-ui): the tests set or clear NO_COLOR themselves | tests | Closed | S | tested: full run with NO_COLOR set, Windows |
| Linked .agl folder | Closed (feat/vortex-new-ui): a link that stays inside the project is followed; one that leaves it is read but never written | platform (agent_files.leaves_folder) | Closed | S | tested: tests/test_linked_agl.py, Windows junction; Linux symlink waits for CI |
| Relay reply cut mid-answer | Not reproduced: the row logs Cut, in-flight returns to 0, the next request works | platform | no change | S | tested: tests/test_relay_cut.py |
| .env.example LOCAL_LLM_BASE_URL comment | Still open: the file is read-blocked for agent sessions, so a person has to add the comment | docs | open | S | tested: read denied |
| agl/ imports of root modules | Closed (Dec 4 audit, finding 1): root modules arrive through `AppPorts(roots=...)`; scripts/check_root_imports.py runs in CI | app | Closed | M | tested |
| userdata.py under platform | Closed (Dec 4 audit, finding 5): moved to agl/platform/userdata.py, the root file re-exports it | platform | Closed | S | tested |
| Duplicate HTTP helpers | Closed (Dec 4 audit, finding 3): the root functions already delegated to platform; only a private cross-module call remained, now the public `ollama.get_json` | platform | Closed | S | tested |
| RC-01 relay cross-site requests | Closed. A foreign `Origin`, or `Sec-Fetch-Site: cross-site` with no `Origin`, gets 403; a POST with a browser simple type gets 415. A per-run token (arena b) was not built: owner call | platform + core | Closed | S | tested: test_a_foreign_origin_with_a_simple_type_is_refused |
| RC-02 relay path authority | Closed. A target without exactly one leading slash, or with a control character, gets 400; the upstream open follows no redirect to another host | platform + core | Closed | S | tested: test_paths_that_could_name_another_host_are_400, test_the_upstream_open_cannot_follow_a_redirect_to_another_host |
| RC-03 relay body size and threads | Closed. Bad Content-Length is 400, over 32 MiB is 413, more than 16 requests at once is 503, a stalled client times out | platform | Closed | S | tested: test_a_bad_content_length_is_400, test_an_oversize_body_is_413, test_a_full_relay_answers_503_and_frees_its_slot |
| RC-08 live window (relay side) | Half closed. serve() takes a callable window; homeport.py still passes a number (root-script swarm, lane A) | platform | open | S | tested: test_a_callable_window_is_read_on_every_request |
| RC-09 upstream cut logged as Done | Closed. A failed upstream read, a short body, or a stream without its final line is a Cut. /v1/messages streams are only checked for read failures | platform + core | Closed | S | tested: test_native_stream_without_done_is_cut, test_openai_stream_needs_its_done_line, test_a_failed_upstream_read_is_cut |
| RC-21 http helper limits | Closed. open_url takes only http and https, no https-to-http redirect on the same-host opener, get_json and get_text read at most 16 MiB | platform | Closed | S | tested: test_only_http_and_https_urls_are_opened, test_a_redirect_from_https_down_to_http_is_refused, test_a_reply_over_the_cap_is_refused |
| RC-21 default opener | Still open. Callers of open_url, get_json and get_text that pass no opener still follow redirects to any host | platform | open | S | tested: read agl/platform/http.py |
| RC-22 handler catch-all | Still open. agl/platform/homeport_server.py and serve.py have no catch-all for handler errors, so a raised error drops the connection with a traceback | platform | open | S | inferred: read of 4462733 |
| RC-22 relay port reuse | Closed for the relay: port reuse is off on Windows | platform | Closed | S | tested: test_port_reuse_is_off_on_windows_only |
| RC-23 relay method and path allowlist | Closed. Every DELETE and any path off the list gets 403. GET or HEAD: `/` (inferred: health check), `/api/tags` (tests/test_relay.py), `/api/version` (inferred: coding apps), `/api/ps` (inferred: coding apps), `/v1/models` and `/v1/models/<id>` (inferred: coding apps). POST: `/api/chat` and `/v1/chat/completions` (agl/core/relay_trim.py CHAT_PATHS), `/api/show` (tests/test_relay.py, README.md), `/api/generate` (tests/test_homeport_live.py), `/api/embeddings` (agl/platform/embeddings.py), `/api/embed`, `/v1/completions`, `/v1/embeddings` (inferred: coding apps), `/v1/messages` (agl/app/agent_session.py). `/v1/responses` is not on the list | core | Closed | S | tested: test_model_management_and_delete_are_403, test_every_listed_path_still_forwards |
| RC-32 FIT_HEADROOM fallback | Closed. Both fallbacks in agl/app/pick.py use menu.FIT_HEADROOM | app | Closed | S | tested: test_without_the_attribute_the_real_headroom_applies |
| Homeport startup budget | "Homeport didn't come up in time" prints on every fresh Windows clone: run.py waits ten seconds (WAIT_TRIES 25 and WAIT_STEP 0.4, agl/app/homeport_life.py) for the state file, but homeport.py --background writes that file last, after the /api/ps call and an nvidia-smi read, under pythonw with DEVNULL, so the line's own advice (run python homeport.py to see why) has nothing to show and the timed-out child keeps running. The service itself works: a foreground start binds 11435 and 11436 and answers 200 | app (the wait in agl/app/homeport_life.py) + shell (state order in homeport.py) | open | S | tested: five fresh-clone runs all late, foreground run up and 200 |
| Demo window floor | The setup demo only writes workspace/index.html when the model has about 16k tokens of window; at Ollama's default 4k or 8k, with the 16K copy offer declined, the agent answers in text and the run prints one graceful warning. FIRST_RUN_WINDOWS.md and the README do not say this | app (the demo in agl/app/agent.py) + docs | open | S | tested on Windows during PR #123 verification |

## Review of 2026-12-04

Open findings from [audit-security-2026-12-04.md](audit-security-2026-12-04.md). Paths and line
numbers are from `bac6c42` unless a row says it was read later. RC-01, 02, 03, 09, 21, 22, 23 and 32
are not repeated here: [PR #121](https://github.com/veeresh-bikkaneti/antigravity-local/pull/121) handled them, and the audit page lists what RC-21 and RC-22 left over.

| Where | What | Layer it belongs in | Fixes in | Size | Evidence |
|---|---|---|---|---|---|
| serve.py:128-133 | RC-04: `serve.py` has no `Host` header check (DNS rebinding can read `/api/search`) | shell | root-scripts Lane B | S | inferred |
| code_agent.py:85-127, memory.py:34-56 | RC-05: `get_memory_context()` injects raw repo chunks into `<relevant_project_memory>` without delimiter escaping or untrusted-data framing | shell | root-scripts Lane C | S | inferred |
| agl/platform/agent_proc.py:53-72 | RC-06: `claude_install_argv()` runs Anthropic's official install script through bash or PowerShell with no checksum. `ensure_claude` shows the command and asks `[y/N]` first | platform | open (security Low), no code change planned | S | tested: read agl/platform/agent_proc.py |
| agl/core/relay_trim.py:11,19-21,53-71 | RC-07: `trim()` returns oversized payload unchanged when `head + tail > limit`; `CHARS_PER_TOKEN=4` undercounts code/JSON | core | open (AI eng High) | M | inferred |
| homeport.py:274-290, agl/platform/relay_server.py:37,175-176 | RC-08: Relay binds `window` once at startup (default 8192) and never updates after model/context reload (relay side closed in #121; homeport.py still passes a number) | platform | root-scripts Lane A | S | inferred |
| agl/core/menu.py:24-31,84-92, agl/app/pick.py:438-441 | RC-10: VRAM fit ignores KV cache; 8 GB VRAM + 32 GB RAM mislabeled `100% VRAM` for 14B | core | open (AI eng / PO High) | M | inferred |
| tests/test_step_runner.py:34-69,139-146 | RC-11: 8K acceptance test uses synthetic short replies and hardcoded `system_tokens=665` with zero tool-schema overhead | tests | open (AI eng High) | M | tested |
| code_agent.py:157-253 | RC-12: `ZERO_TO_CODING.md:236-238` promises `/steps` under `code_agent.py`, which has no `/steps`, checkpoints, or window guard | app | root-scripts Lane C | M | inferred |
| code_agent.py:322-336 | RC-13: `code_agent.py --base-url` is parsed then overwritten by `resolve_model()` | shell | root-scripts Lane C | S | inferred |
| run.py:58-65, handoff.py:148-159 | RC-14: Default `shell` rejects `--workspace` and `--continue-local`; `CONTINUE_PROMPT` points only to `HANDOFF.md` | app | open (PO High) | M | inferred |
| README.md:149,277,299,454, ZERO_TO_CODING.md:273 | RC-15: Contradictory 64K vs 16K context guidance for `<20 GB VRAM` and stale line 299 claim about `ollama ps` | docs | open (PO High) | S | inferred |
| setup.bat:55-59, setup.sh:52-56 | RC-16: Closing steps tell users to run `ollama run qwen2.5:14b` then `test_local.py` (which exits 2 with unset `.env`) | shell | open (PO High) | S | inferred |
| agl/platform/homeport_server.py:75-94 | RC-17: `GET /` exposes per-run token in `<meta>` to any local process on shared hosts | platform | open (security Medium) | M | inferred |
| serve.py:85-91,110-116 | RC-18: `serve.py` omits `CSP`, `Cache-Control: no-store`, `Referrer-Policy`, and `/diagrams/*` sandbox CSP | shell | root-scripts Lane B | S | inferred |
| Dockerfile:6,12-13 | RC-19: `chmod 777 /app/.memory` and `COPY --chown=app:app` make index world-writable and app code writable by runtime user | docker | open (security Medium) | S | inferred |
| Dockerfile:1,10, requirements.txt:1-2, agl/app/bootstrap.py:64-65 | RC-20: Unpinned `python:3.12-slim`, floating `pip install --upgrade pip`, and no `--require-hashes` lockfile | docker | open (security Medium) | M | inferred |
| agl/app/agent.py:57-76, agent_with_workspace.py:72-91 | RC-24: One-job demo writes model HTML/JS to `workspace/index.html` without external-origin check or CSP | app | open (security Medium) | S | inferred |
| code_agent.py:128-129, agl/app/agent.py:69-70,119-120 | RC-25: Raw streamed model chunks printed without stripping ANSI/OSC terminal escape sequences | ui | open (security Medium) | S | inferred |
| agl/app/agent_session.py:96,121-125,214-227 | RC-26: `HANDOFF.md` persists raw command output (potential secrets/injections) and is auto-indexed with `1.25` boost | app | open (security Medium) | M | inferred |
| agl/core/relay_trim.py:15-16,62-66 | RC-27: Trim notice uses `role: "system"` to direct the model to read untrusted `.agl/checkpoint.md` | core | open (security Medium) | S | inferred |
| agl/app/pick.py:24-27,343,369, hf_search.py:81-84 | RC-28: Model pulls use mutable tags and unvetted community GGUFs without digest/commit pinning | app | open (security Medium) | M | inferred |
| agl/core/requests.py:119-133, agl/app/step_runner.py:71-83,115-120 | RC-29: >64 KB non-streamed replies drop usage; backend errors crash `/steps`; `_check()` fails on chatty yes/no | app | open (AI eng Medium) | M | inferred |
| agl/core/window_fit.py:4,52-73 | RC-31: `room_gib()` omits CUDA/compute-graph reserve before choosing `-ctx16k`/`-ctx32k` | core | open (AI eng Medium) | S | inferred |
| tests/test_relay.py, test_relay_cut.py, test_step_runner.py | RC-33: Missing tests for `head+tail>limit`, bad JSON/`Content-Length`, upstream drops, `step_runner` errors, multi-GPU | tests | open (AI eng Medium) | M | tested |
| run.sh:8-20, agl/app/bootstrap.py:37,49-65 | RC-34: `run.sh` skips `./venv/bin/python`; `bootstrap_venv` checks only 1 import and crashes raw on missing `python3-venv` | shell | open (PO Medium) | S | inferred |
| README.md:29-34, site/public/game/index.html:465-495,622 | RC-35: PowerShell quickstart shows bare `run.bat`; game finale shows Antigravity IDE connected directly to `:11434` | site | open (PO Medium) | S | inferred |
| homeport.py:269-270, docs/HOMEPORT.md:43,78,124 | RC-36: Pass-through is opt-in (blank timeline by default) and `rewire` indexes `loaded_models()[0]` without guard | app | root-scripts Lane A | M | inferred |
| agl/platform/homeport_server.py:105-124,151-152 | RC-37: Silent `403` rejections and `/api/run` audit trail | platform | open (security Low) | S | inferred |
| agl/platform/process.py:5,17-39 | RC-38: No-shell invariant is docstring-only; `**kwargs` forwards `shell=True` | platform | open (security Low) | S | inferred |
| agl/core/memory.py:21-48,150-155 | RC-39: CRC32 fallback embedder is collision-prone and `_clear_gate()` accepts unembedded chunks on BM25 alone | core | open (security Low) | S | inferred |
| agl/platform/hardware.py:60-66,107-122 | RC-40: `get_hardware_profile()` reads `rows[0]` while `get_free_vram_gb()` takes max across GPUs | platform | open (AI eng Low) | S | inferred |

Seed: ruff baseline at c90a615 plus the Phase 0 findings sweep, 2026-11-19. Architecture plan: all refactor roadmap phases (0 through 6e) are closed with the 6e follow-up; the open rows above are the leftovers.
