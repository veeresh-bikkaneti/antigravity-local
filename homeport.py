#!/usr/bin/env python3
"""Homeport: a live page for your local model service, on this PC only.

`python homeport.py --once` prints the verdict and the readings and exits. `python homeport.py` starts the
page on 127.0.0.1 and prints the address actually used. Ports are scanned: the saved `port` setting (or
11436) first, then the next 19 when one is busy. Nothing here changes Ollama.
"""
import argparse
import collections
import contextlib
import functools
import os
import sys
import threading
import time
import types

import probe
import relay
from agl.app import homeport, homeport_actions
from agl.core import homeport_commands, homeport_settings, homeport_view, relay_trim, requests, usage
from agl.platform import config, homeport_log, homeport_server, homeport_wiring, ollama, relay_server
from agl.platform import state as ledger
from agl.ui import homeport_deck

DEFAULT_PORT = 11436
PORT_SCAN = 19  # try this many ports after the first one
HISTORY_KEEP = 50  # request rows the page and the deck read on each refresh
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


def _base():
    """Where Ollama answers, with a localhost name swapped for 127.0.0.1 (the same rule the reads use)."""
    return homeport_wiring.loopback_base(config.ollama_api_base())


def _facts(ports, live):
    """What the command engine decides from: state, requests in flight, the loaded model, installed models and
    their fit on this card. Homeport does not start Ollama yet, so it never owns it."""
    ports.begin()
    rows = ports.ollama.loaded_models()
    loaded = rows[0] if rows else None
    in_flight = live.tracker.in_flight if live else 0
    total_mb = ports.gpu.read_gpu().get("vram_total_mb")
    vram_gb = total_mb / 1024 if isinstance(total_mb, (int, float)) and not isinstance(total_mb, bool) else None
    installed = [{"name": d["name"], "fit": homeport_commands.fit_of(d.get("size_gb"), vram_gb)}
                 for d in ports.ollama.installed_details().values()]
    return {"state": usage.state(ports.ollama.check_service(), loaded, in_flight), "in_flight": in_flight,
            "loaded": loaded.get("name") if loaded else None, "owns_ollama": False, "installed": installed}


def _test_model(base, name):
    """One live agent test through the probe, recorded in the ledger."""
    result = probe.run_probe(base, name)
    ledger.append(name, result["verdict"], result["reason"])
    return result


def _cannot_restart(context):
    raise OSError("Homeport did not start Ollama")


def _action_ports(ports, live):
    """The ports the command engine runs through, wired here and nowhere else."""
    base = _base()
    return types.SimpleNamespace(
        facts=lambda: _facts(ports, live), unload=functools.partial(ollama.unload, base_url=base),
        preload=functools.partial(ollama.preload, base_url=base),
        keep=lambda: homeport_settings.merge(ports.store.load())["keep"],
        test_model=functools.partial(_test_model, base), restart=_cannot_restart)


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
    if pending is not None:
        if line.strip().lower() not in ("y", "yes"):
            return "Cancelled.", None
        line, confirm = pending, True
    else:
        confirm = False
    reply = homeport_actions.run(line, confirm, ports=actions)
    if "ask" in reply:
        return f"{reply['ask']} Type y to go ahead, anything else cancels.", line
    return reply.get("msg", ""), None


def _deck(ports, args, out, sleep, plain, commands=None):
    """Draw the terminal deck once per refresh until Ctrl+C: one out() call per frame. Typed lines (Enter) run
    through the command engine; the answer shows under the prompt."""
    clear = "" if plain else "\x1b[H\x1b[2J"
    actions, message, pending = _action_ports(ports, None), "", None
    try:
        while True:
            for line in commands() if commands else []:
                message, pending = _deck_command(line, pending, actions)
            view = homeport_view.build(_snapshot(ports))
            out(clear + "\n".join(homeport_deck.render(view, drawer=args.drawer, plain=plain, message=message)))
            sleep(view["refresh_s"])
    except KeyboardInterrupt:
        return 0


def main(argv=None, out=print, wait=None, sleep=None, commands=None):
    ap = argparse.ArgumentParser(prog="homeport.py", description="Homeport: a live page for your local model service.")
    ap.add_argument("--port", type=int, default=None, help="the first port to try (default: the saved port, else 11436)")
    ap.add_argument("--once", action="store_true", help="print the verdict and the readings once, then exit")
    ap.add_argument("--deck", action="store_true", help="draw the terminal deck and refresh it until Ctrl+C")
    ap.add_argument("--plain", action="store_true", help="no colour, ASCII only (NO_COLOR also sets this)")
    ap.add_argument("--drawer", type=int, choices=range(6), default=0, metavar="N", help="deck drawer 0-5 (default 0)")
    args = ap.parse_args(argv)
    ports = _ports()
    if args.once:
        return _print_once(ports, out)
    if args.deck:
        typed = commands or (_stdin_lines() if sys.stdin.isatty() else None)
        return _deck(ports, args, out, sleep or time.sleep, args.plain or bool(os.environ.get("NO_COLOR")), typed)
    return _serve(args, ports, out, wait)


def _serve(args, ports, out, wait):
    """Serve the page, start the pass-through beside it, and stop both on Ctrl+C."""
    start = _start_port(args, ports)
    tracker = homeport_log.Tracker()
    live = Live(tracker, _history(ports))
    snap = homeport_server.cached(lambda: _snapshot(ports, live))
    actions = _action_ports(ports, live)
    handlers = {"snapshot": snap, "view": lambda: homeport_view.build(snap()),
                "run": lambda line, confirm: homeport_actions.run(line, confirm, ports=actions)}
    handler = homeport_server.make_handler(handlers=handlers, assets=homeport_server.load_assets(WEB_DIR),
                                           token=homeport_server.new_token(),
                                           loopback_host=relay_trim.loopback_host)
    try:
        server, port = homeport_server.serve(start, scan=PORT_SCAN, handler=handler)
    except OSError:
        last = min(start + PORT_SCAN, 65535)
        out(f"Homeport could not start: ports {start} to {last} are all in use. "
            "Close the program that holds one, or pass --port N.")
        return 1
    relay_srv, live.port = _start_relay(ports, tracker, out)
    out(_address_line(port, live.port))
    try:
        if wait:
            wait()
        else:
            while True:
                time.sleep(3600)
    except KeyboardInterrupt:
        out("Homeport stopped.")
    finally:
        for running in (relay_srv, server):
            if running is not None:
                running.shutdown()
                running.server_close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
