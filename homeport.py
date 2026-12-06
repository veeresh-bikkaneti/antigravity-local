#!/usr/bin/env python3
"""Homeport: a live page for your local model service, on this PC only.

`python homeport.py --once` prints the verdict and the readings and exits. `python homeport.py` starts the
page on 127.0.0.1 and prints the address actually used. Ports are scanned: the saved `port` setting (or
11436) first, then the next 19 when one is busy. `python homeport.py stop` ends a running Homeport. Homeport
only restarts or stops an Ollama that run.py (or Homeport itself) started; any other Ollama is left alone.
"""
import argparse
import collections
import contextlib
import functools
import os
import pathlib
import signal
import sys
import threading
import time
import types

import agent_setup
import download_size
import probe
import relay
import runlog
from agl.app import homeport, homeport_actions
from agl.app import homeport_life as life_app
from agl.core import agent_config, homeport_commands, homeport_settings, homeport_tiles, homeport_view, pull_gate
from agl.core import relay_trim, requests, usage, window_fit
from agl.app import home_chat_http
from agl.core import home_chat as home_chat_core
from agl.platform import config, home_chat_model, homeport_log, homeport_server, homeport_wiring, ollama, relay_server
from agl.platform.home_chat_store import PersonaStore
from agl.platform import homeport_life as life
from agl.platform import state as ledger
from agl.ui import homeport_deck

DEFAULT_PORT = 11436
PORT_SCAN = 19  # try this many ports after the first one
HISTORY_KEEP = 50  # request rows the page and the deck read on each refresh
STOP_LOOKS = 200  # `homeport.py stop` looks every half second for 100 s: answers in flight (30) plus the index save (60)
WEB_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "agl", "ui", "homeport_web")


class Live:
    """The running pass-through as the snapshot sees it: its tracker, the rows logged before this run, its port."""

    def __init__(self, tracker, history):
        self.tracker = tracker
        self.history = history
        self.port = None

    def rows(self):
        """Logged rows from earlier runs plus this run's finished ones, oldest first."""
        return (self.history + self.tracker.recent(HISTORY_KEEP))[-HISTORY_KEEP:]


def _ports():
    """The platform facts the snapshot reads, wired here and nowhere else."""
    return homeport_wiring.wire()


def _snapshot(ports, live=None):
    """Start this refresh's platform reads, then build the snapshot from them."""
    ports.begin()
    if live is None:
        return homeport.snapshot(ports)
    return homeport.snapshot(ports, requests=live.rows(), in_flight=live.tracker.in_flight, pass_port=live.port)


def _history(ports):
    """The rows the request log kept from earlier runs, so the timeline survives a restart."""
    days = homeport_settings.merge(ports.store.load())["log_days"]
    try:
        return homeport_log.load(days)
    except OSError:
        return []


def _hooks(tracker):
    """The pass-through's two hooks: count a request in, then log its row and count it out."""
    def on_request(meta):
        tracker.started(meta)

    def on_done(meta, final):
        row = requests.row_for(meta, final)
        with contextlib.suppress(OSError):  # a full disk must not leave the request counted as running
            row = homeport_log.append(row)
        tracker.finished(meta, row)

    return on_request, on_done


def home_chat_store_default():
    """The personas folder for a real run (tests pass their own folder to PersonaStore)."""
    from agl.platform import home_chat_store
    return home_chat_store.default_dir()


def _base():
    """Where Ollama answers, with a localhost name swapped for 127.0.0.1 (the same rule the reads use)."""
    return homeport_wiring.loopback_base(config.ollama_api_base())


class Control:
    """What one running Homeport remembers for its stop path: that a stop was asked for, and the model it loaded."""

    def __init__(self, project=None):
        self.stopping = threading.Event()
        self.loaded = None
        self.cut = False  # `stop now`: do not wait for an answer being written
        self.project = project  # --project: whose memory index the stop path saves


def _state():
    """The state file, with owns_ollama cleared when the Ollama pid it records is gone."""
    saved = life.read_state() or {}
    if saved.get("owns_ollama") and not life.pid_alive(saved.get("ollama_pid")):
        saved = dict(saved, owns_ollama=False)
    return saved


def _vram_after(loaded, total_mb, tokens):
    """The "VRAM after" raw line for a window of `tokens`: the loaded model's weights (its size less the cache it
    holds now) plus the cache for the new window, from the model's own shape. "not reported" when any part is missing."""
    shown = ollama.show(loaded["name"], _base()) if loaded else None
    per_token = window_fit.kv_bytes_per_token((shown or {}).get("model_info"))
    size, now = (loaded or {}).get("size"), (loaded or {}).get("context_length")
    weights = size - per_token * now if per_token and isinstance(size, int) and isinstance(now, int) else None
    return homeport_commands.vram_line(weights, per_token, tokens, total_mb)


def _facts(ports, live, state=None):
    """What the command engine decides from: state, requests in flight, the loaded model, installed models and
    their fit on this card, and whether run.py (or Homeport) started the Ollama that is running."""
    state = state or {}
    ports.begin()
    rows = ports.ollama.loaded_models()
    loaded = rows[0] if rows else None
    in_flight = live.tracker.in_flight if live else 0
    total_mb = ports.gpu.read_gpu().get("vram_total_mb")
    installed = _installed(ports, _vram_gb(total_mb))
    owns = bool(state.get("owns_ollama"))
    return {"state": usage.state(ports.ollama.check_service(), loaded, in_flight), "in_flight": in_flight,
            "loaded": loaded.get("name") if loaded else None, "owns_ollama": owns,
            "ollama_pid": state.get("ollama_pid") if owns else None, "installed": installed,
            "vram_after": functools.partial(_vram_after, loaded, total_mb),
            "pass_port": _pass_port(live, state), "plan": _pull_plan}


def _pass_port(live, state):
    """This process's pass-through, else the one a running Homeport recorded (the deck has none of its own)."""
    if live:
        return live.port
    pid = state.get("pid")
    return state.get("pass_port") if pid and life.pid_alive(pid) else None


def _installed(ports, vram_gb):
    return [{"name": d["name"], "fit": homeport_commands.fit_of(d.get("size_gb"), vram_gb)}
            for d in ports.ollama.installed_details().values()]


def _vram_gb(total_mb):
    return total_mb / 1024 if isinstance(total_mb, (int, float)) and not isinstance(total_mb, bool) else None


def _pull_plan(tag, resolve=None, disk=None):
    """Size and free disk for the question `get` asks, through the same disk rule the download gate uses."""
    found = (resolve or download_size.resolve)(tag, None)
    free, total = (disk or life.disk_gb)()
    if free is None:
        return {"ok": False, "why": "The free disk space could not be read, so nothing is downloaded.", "raw": ""}
    ok, _after = pull_gate.check_disk({"free_disk_gb": free, "disk_total_gb": total, "size_gb": found and found["gb"]})
    size = pull_gate.size_line(found["gb"], found["source"]) if found else "not reported"
    return {"ok": ok, "why": "There isn't enough free disk space for that model, so nothing is downloaded.",
            "raw": f"size: {size}; free disk: {free:.0f} GB"}


def _rewire(write, name, model, port):
    """Point one agent's config at the pass-through's actual port. True when a file changed."""
    return bool(write(name, model, f"http://{homeport_server.HOST}:{port}/v1").changed)


def _read_log():
    path = runlog.log_path(str(life.ROOT / "logs"))
    return homeport_tiles.log_tail(path, life.read_text(path), os.path.expanduser("~"))


def _agent_texts():
    home = pathlib.Path.home()
    return {name: [life.read_text(path) for path, _merge in agent_config.targets(
        name, home, None, agent_setup.OPENCODE_SCHEMA, None)] for name in homeport_commands.REWIRABLE}


def _rewirable():
    """The agents already set up for a local model, else every agent Homeport can set up."""
    found = homeport_tiles.agent_rows(_agent_texts(), None)
    return [row["name"] for row in found] or homeport_commands.REWIRABLE


def _extras(ports, snap, project, pass_port):
    """What the tiles, the completion lists and the log tab draw, read fresh for each snapshot. Read-only."""
    saved = life.read_text(os.path.join(project, ".agl", "checkpoint.md")) if project else None
    return dict(snap, installed=_installed(ports, _vram_gb((snap.get("gpu") or {}).get("vram_total_mb"))),
                window=(snap.get("model") or {}).get("context_length"), log=_read_log(),
                checkpoint=homeport_tiles.progress(saved) if saved else None,
                agents=homeport_tiles.agent_rows(_agent_texts(), pass_port))


def _test_model(base, name):
    """One live agent test through the probe, recorded in the ledger."""
    result = probe.run_probe(base, name)
    ledger.append(name, result["verdict"], result["reason"])
    return result


def _wait_service(base, tries=15, sleep=None):
    """True once Ollama answers on `base`, looking once a second for up to `tries` seconds."""
    sleep = sleep or time.sleep
    for _ in range(tries):
        if ollama.check_service(base, timeout=1):
            return True
        sleep(1)
    return False


def _restart_ollama(ports, control, base, context):
    """Restart the Ollama we started, with the `context` word's size (None for a plain restart), then load the
    model that was loaded. Raises OSError when it is not ours: the engine already refuses that before asking."""
    ports.begin()
    rows = ports.ollama.loaded_models()
    model = rows[0]["name"] if rows else None
    steps = types.SimpleNamespace(
        read_state=_state, pid_alive=life.pid_alive, stop_pid=life.stop_pid, start_ollama=life.start_ollama,
        merge_state=life.merge_state, wait_service=lambda: _wait_service(base),
        preload=functools.partial(ollama.preload, base_url=base))
    keep = homeport_settings.merge(ports.store.load())["keep"]
    life_app.restart_ollama(steps, homeport_commands.CONTEXT_TOKENS.get(context), model=model, keep=keep)
    control.loaded = model or control.loaded


def _start_ollama():
    """Start Ollama when nothing answers; from then on it is ours to stop and restart."""
    life.merge_state({"owns_ollama": True, "ollama_pid": life.start_ollama(None)})


def _set_login(ports, on):
    """Write or remove the Startup-folder file, and keep the `start` setting in step with it."""
    now = life.login_set(on)
    if now["available"]:
        ports.store.save(dict(ports.store.load(), start="boot" if now["on"] else "demand"))
    return now


def _login_view():
    now = life.login_state()
    return {"label": "Start at login", "available": now["available"], "on": now["on"], "reason": now["reason"] or ""}


def _action_ports(ports, live, control=None):
    """The ports the command engine runs through, wired here and nowhere else."""
    base, control = _base(), control or Control()

    def mark_loaded(name):
        control.loaded = name

    return types.SimpleNamespace(
        facts=lambda: dict(_facts(ports, live, _state()), project=control.project), unload=functools.partial(ollama.unload, base_url=base),
        preload=functools.partial(ollama.preload, base_url=base),
        keep=lambda: homeport_settings.merge(ports.store.load())["keep"],
        test_model=functools.partial(_test_model, base),
        restart=lambda context: _restart_ollama(ports, control, base, context),
        request_stop=control.stopping.set, cut_now=functools.partial(setattr, control, "cut", True),
        start=_start_ollama, login=lambda on: _set_login(ports, on),
        mark_loaded=mark_loaded, pull=lambda tag: life.start_pull(tag), read_log=_read_log,
        reindex=lambda: life.index_memory(control.project, timeout=life.REINDEX_TIMEOUT_S),
        rewire=lambda name: _rewire(agent_setup.write_config, name, ports.ollama.loaded_models()[0]["name"],
                                   _pass_port(live, _state())),
        choices=lambda: homeport_commands.choices(_facts(ports, live)["installed"], _rewirable()))


def _window(ports):
    """The loaded model's real window when Ollama reports one the relay can trim to, else relay.py's default."""
    ports.begin()
    rows = ports.ollama.loaded_models()
    length = rows[0].get("context_length") if rows else None
    usable = isinstance(length, int) and not isinstance(length, bool) and length > relay_trim.RESERVE
    return length if usable else relay.WINDOW


def _start_relay(ports, tracker, out):
    """Start the pass-through on the first free port from relay.PORT. A busy range never stops Homeport."""
    on_request, on_done = _hooks(tracker)
    try:
        return relay_server.serve(relay.PORT, _base(), _window(ports), trim=relay_trim.trim,
                                  patch_show=relay_trim.patch_show, chat_paths=relay_trim.CHAT_PATHS,
                                  loopback_host=relay_trim.loopback_host, log=out, on_request=on_request,
                                  on_done=on_done, scan=relay.SCAN)
    except OSError:
        out(f"The pass-through could not start: ports {relay.PORT} to {relay.PORT + relay.SCAN} are all in use. "
            "Homeport still runs, without live requests.")
        return None, None


def _address_line(port, relay_port):
    page = f"Homeport on http://{homeport_server.HOST}:{port}."
    if relay_port is None:
        return f"{page} Ctrl+C stops it."
    return f"{page} Pass-through on http://{relay_server.HOST}:{relay_port}. Ctrl+C stops it."


def _start_port(args, ports):
    """--port wins, then the saved port setting when it is a number, then the default."""
    if args.port:
        return args.port
    saved = homeport_settings.merge(ports.store.load())["port"]
    return saved if isinstance(saved, int) else DEFAULT_PORT


def _print_once(ports, out):
    view = homeport_view.build(_snapshot(ports))
    out(f"{view['word']}. {view['verdict']}")
    for line in view["lines"]:
        out(f"- {line['plain']}")
        if line["raw"]:
            out(f"  {line['raw']}")
    return 0


def _stdin_lines():
    """A getter for the lines typed since the last call. A daemon thread reads them; the deck never blocks."""
    waiting = collections.deque()

    def read():
        for raw in sys.stdin:
            waiting.append(raw.rstrip("\n"))

    threading.Thread(target=read, daemon=True).start()
    return lambda: [waiting.popleft() for _ in range(len(waiting))]


def _deck_command(line, pending, actions):
    """(message, pending line) after one typed line. A question waits for y or yes; anything else cancels it."""
    if pending is None and line.endswith(chr(9)):
        found = homeport_commands.complete(line.rstrip(chr(9)), actions.choices())
        return ("  |  ".join(found) if found else "Nothing completes that."), None
    if pending is not None:
        word = line.strip().lower()
        if word == "now" and pending.strip().lower() == "stop":
            line, confirm = "stop now", True
        elif word in ("y", "yes"):
            line, confirm = pending, True
        else:
            return "Cancelled.", None
    else:
        confirm = False
    reply = homeport_actions.run(line, confirm, ports=actions)
    if "ask" in reply:
        more = " Type now to cut it off." if "alt" in reply else ""
        question = f"{reply['ask']} Type y to go ahead, anything else cancels.{more}"
        return ([question, reply["raw"]] if reply.get("raw") else question), line
    if reply.get("log", {}).get("lines"):
        return [reply.get("msg", ""), *reply["log"]["lines"]], None
    return reply.get("msg", ""), None


def _deck(ports, args, out, sleep, plain, commands=None):
    """Draw the terminal deck once per refresh until Ctrl+C or a `stop`: one out() call per frame. Typed lines
    (Enter) run through the command engine; the answer shows under the prompt."""
    clear = "" if plain else "\x1b[H\x1b[2J"
    control = Control(args.project)
    actions, message, pending = _action_ports(ports, None, control), "", None
    try:
        while True:
            for line in commands() if commands else []:
                message, pending = _deck_command(line, pending, actions)
            if control.stopping.is_set():
                life_app.stop(_stop_steps(control, None, {}, _base(), False), _state())
                out("Homeport stopped.")
                return 0
            view = homeport_view.build(_extras(ports, _snapshot(ports), args.project, None))
            out(clear + "\n".join(homeport_deck.render(view, drawer=args.drawer, plain=plain, message=message)))
            sleep(view["refresh_s"])
    except KeyboardInterrupt:
        return 0


def main(argv=None, out=print, wait=None, sleep=None, commands=None, ask=None):
    ap = argparse.ArgumentParser(prog="homeport.py", description="Homeport: a live page for your local model service.")
    ap.add_argument("--port", type=int, default=None, help="the first port to try (default: the saved port, else 11436)")
    ap.add_argument("--once", action="store_true", help="print the verdict and the readings once, then exit")
    ap.add_argument("--deck", action="store_true", help="draw the terminal deck and refresh it until Ctrl+C")
    ap.add_argument("--plain", action="store_true", help="no colour, ASCII only (NO_COLOR also sets this)")
    ap.add_argument("--drawer", type=int, choices=range(6), default=0, metavar="N", help="deck drawer 0-5 (default 0)")
    ap.add_argument("command", nargs="?", choices=["stop"], help="stop: end the Homeport that is running")
    ap.add_argument("--background", action="store_true", help="print nothing (run.py and start at login use this)")
    ap.add_argument("--ollama-pid", type=int, default=None, help="the pid of the Ollama run.py started, so Homeport may restart it")
    ap.add_argument("--project", default=None, help="a project folder: its memory index is saved when Homeport stops")
    ap.add_argument("--home-chat", action="store_true", help="turn on Home Chat (family web chat with personas); off by default")
    ap.add_argument("--bind", default=None, help="bind address for the page (default 127.0.0.1, this PC only); a wider address needs --home-chat-pin")
    ap.add_argument("--tailscale", action="store_true", help="bind 0.0.0.0 so other devices (for example over Tailscale) can open the page; needs --home-chat-pin")
    ap.add_argument("--home-chat-pin", default=None, help="access PIN for Home Chat when binding beyond this PC")
    args = ap.parse_args(argv)
    if args.command == "stop":
        return _stop_running(out, ask=ask)
    ports = _ports()
    if args.once:
        return _print_once(ports, out)
    if args.deck:
        typed = commands or (_stdin_lines() if sys.stdin.isatty() else None)
        return _deck(ports, args, out, sleep or time.sleep, args.plain or bool(os.environ.get("NO_COLOR")), typed)
    return _serve(args, ports, out, wait)


def _running_url():
    """The page address of a healthy Homeport the state file points at, or None."""
    saved = life.read_state()
    if saved and life.pid_alive(saved.get("pid")) and life.healthy(saved.get("page_port")):
        return f"http://{homeport_server.HOST}:{saved['page_port']}"
    return None


def _record_state(port, pass_port, token, ollama_pid):
    """Write homeport-state.json: who we are, where we listen, the token, and the Ollama we may restart (the one
    run.py just told us about, else the one an earlier state file recorded). False when the disk refuses."""
    old = life.read_state() or {}
    owned = ollama_pid or (old.get("ollama_pid") if old.get("owns_ollama") else None)
    try:
        life.write_state({"pid": os.getpid(), "page_port": port, "pass_port": pass_port, "token": token,
                          "started": int(time.time()), "owns_ollama": bool(owned), "ollama_pid": owned})
    except OSError:
        return False
    return True


def _stop_steps(control, live, servers, base, wrote_state):
    """The stopping steps wired to what this process holds. `servers` maps "relay" and "page" to running servers."""
    def shut(name, close):
        running = servers.get(name)
        if running is not None:
            (running.server_close if close else running.shutdown)()

    def wait_idle(seconds):
        end = time.monotonic() + seconds
        while not control.cut and live is not None and live.tracker.in_flight and time.monotonic() < end:
            time.sleep(0.25)

    def save_index():
        if control.project:
            life.index_memory(control.project, timeout=life.SAVE_TIMEOUT_S, keep_vectors=True)

    return types.SimpleNamespace(
        refuse_new=lambda: shut("relay", False), wait_idle=wait_idle, close_passthrough=lambda: shut("relay", True),
        loaded_by_us=lambda: control.loaded, unload=functools.partial(ollama.unload, base_url=base),
        stop_ollama=life.stop_pid, save_index=save_index,
        delete_state=life.delete_state if wrote_state else (lambda: None),
        free_ports=lambda: (shut("page", False), shut("page", True)))


def _wait(control, wait):
    """Block until a stop is asked for: a `stop` command, a signal, or Ctrl+C (which raises here)."""
    if wait:
        wait()
        return
    for name in ("SIGTERM", "SIGBREAK"):
        sig = getattr(signal, name, None)
        if sig is not None:
            with contextlib.suppress(ValueError, OSError):
                signal.signal(sig, lambda *_: control.stopping.set())
    while not control.stopping.wait(1.0):  # a timed wait, so Ctrl+C still gets through on Windows
        pass


def _wants_cut(saved, ask):
    """True when an answer is being written and the person at the terminal says cut it. Waiting is the default."""
    if "alt" not in (life.post_run(saved, "stop", False) or {}):
        return False
    try:
        answer = ask("An answer is still being written. Cut it off now instead of waiting? [y/N] ")
    except EOFError:
        return False
    return answer.strip().lower() in ("y", "yes")


def _stop_running(out, sleep=None, ask=None):
    """`python homeport.py stop`: ask the running Homeport through the loopback API with the state file's token,
    fall back to a signal, then wait for its state file to go."""
    sleep = sleep or time.sleep
    saved = life.read_state()
    if not saved or not life.pid_alive(saved.get("pid")):
        life.delete_state()
        out("Homeport isn't running.")
        return 0
    send = life.request_cut if ask and _wants_cut(saved, ask) else life.request_stop
    if not send(saved):
        life.signal_stop(saved["pid"])
    for _ in range(STOP_LOOKS):
        if life.read_state() is None or not life.pid_alive(saved["pid"]):
            out("Homeport stopped.")
            return 0
        sleep(0.5)
    out("Homeport is still stopping. Answers in progress get half a minute; run python homeport.py stop again to check.")
    return 1


def _serve(args, ports, out, wait):
    """Serve the page, start the pass-through beside it, record the state file, and stop in order when a `stop`
    command, a signal or Ctrl+C asks."""
    out = (lambda *_: None) if args.background else out
    running = _running_url()
    if running:
        out(f"Homeport is already running at {running}. Run python homeport.py stop to end it.")
        return 0
    chat_on = home_chat_core.chat_enabled(flag=args.home_chat, env=os.environ)
    pin = args.home_chat_pin or os.environ.get("AGL_HOME_CHAT_PIN") or None
    bind_host = args.bind or ("0.0.0.0" if args.tailscale else homeport_server.HOST)
    try:
        home_chat_core.check_bind(bind_host, pin)
    except ValueError as exc:
        out(str(exc))
        return 2
    start = _start_port(args, ports)
    tracker = homeport_log.Tracker()
    live, control = Live(tracker, _history(ports)), Control(args.project)
    snap = homeport_server.cached(lambda: _extras(ports, _snapshot(ports, live), control.project, live.port))
    actions = _action_ports(ports, live, control)
    handlers = {"snapshot": snap, "view": lambda: {**homeport_view.build(snap()), "login": _login_view()},
                "run": lambda line, confirm: homeport_actions.run(line, confirm, ports=actions)}
    if chat_on:
        store = PersonaStore(home_chat_store_default())
        base = _base()
        handlers["chat"] = lambda m, p, h, b: home_chat_http.handle(
            m, p, h, b, store=store, model_call=lambda req: home_chat_model.ollama_model_call(req, base), pin=pin)
    token = homeport_server.new_token()
    handler = homeport_server.make_handler(handlers=handlers, assets=homeport_server.load_assets(WEB_DIR),
                                           token=token, loopback_host=relay_trim.loopback_host,
                                           chat_pin=pin if chat_on else None)
    try:
        server, port = homeport_server.serve(start, scan=PORT_SCAN, handler=handler, host=bind_host)
    except OSError:
        last = min(start + PORT_SCAN, 65535)
        out(f"Homeport could not start: ports {start} to {last} are all in use. "
            "Close the program that holds one, or pass --port N.")
        return 1
    relay_srv, live.port = _start_relay(ports, tracker, out)
    wrote = _record_state(port, live.port, token, args.ollama_pid)
    out(_address_line(port, live.port))
    if chat_on:
        gate = "PIN gate on" if pin else "this PC only"
        out(f"Home Chat on http://{bind_host}:{port}/ ({gate}). Other devices can open that address when a PIN gate is on.")
    with contextlib.suppress(KeyboardInterrupt):
        _wait(control, wait)
    life_app.stop(_stop_steps(control, live, {"relay": relay_srv, "page": server}, _base(), wrote),
                  _state() if wrote else {})
    out("Homeport stopped.")
    return 0


if __name__ == "__main__":
    sys.exit(main(ask=input if sys.stdin and sys.stdin.isatty() else None))
