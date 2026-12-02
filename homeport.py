#!/usr/bin/env python3
"""Homeport: a live page for your local model service, on this PC only.

`python homeport.py --once` prints the verdict and the readings and exits. `python homeport.py` starts the
page on 127.0.0.1 and prints the address actually used. Ports are scanned: the saved `port` setting (or
11436) first, then the next 19 when one is busy. Nothing here changes Ollama.
"""
import argparse
import os
import sys
import time
import types

from agl.app import homeport
from agl.core import homeport_settings, homeport_view, relay_trim
from agl.platform import gpu, homeport_server, homeport_store, ollama, ollama_live
from agl.ui import homeport_deck

DEFAULT_PORT = 11436
PORT_SCAN = 19  # try this many ports after the first one
WEB_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "agl", "ui", "homeport_web")


def _ports():
    """The platform facts the snapshot reads, wired here and nowhere else."""
    return types.SimpleNamespace(
        ollama=types.SimpleNamespace(check_service=ollama.check_service,
                                     installed_details=ollama.installed_details,
                                     loaded_models=ollama_live.loaded_models),
        gpu=types.SimpleNamespace(read_gpu=gpu.read_gpu),
        store=types.SimpleNamespace(load=homeport_store.load, save=homeport_store.save),
    )


def _start_port(args, ports):
    """--port wins, then the saved port setting when it is a number, then the default."""
    if args.port:
        return args.port
    saved = homeport_settings.merge(ports.store.load())["port"]
    return saved if isinstance(saved, int) else DEFAULT_PORT


def _print_once(ports, out):
    view = homeport_view.build(homeport.snapshot(ports))
    out(f"{view['word']}. {view['verdict']}")
    for line in view["lines"]:
        out(f"- {line['plain']}")
        if line["raw"]:
            out(f"  {line['raw']}")
    return 0


def _deck(ports, args, out, sleep, plain):
    """Draw the terminal deck once per refresh until Ctrl+C: one out() call per frame, no key reading."""
    clear = "" if plain else "\x1b[H\x1b[2J"
    try:
        while True:
            view = homeport_view.build(homeport.snapshot(ports))
            out(clear + "\n".join(homeport_deck.render(view, drawer=args.drawer, plain=plain)))
            sleep(view["refresh_s"])
    except KeyboardInterrupt:
        return 0


def main(argv=None, out=print, wait=None, sleep=None):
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
        return _deck(ports, args, out, sleep or time.sleep, args.plain or bool(os.environ.get("NO_COLOR")))
    start = _start_port(args, ports)
    snap = homeport_server.cached(lambda: homeport.snapshot(ports))
    handlers = {"snapshot": snap, "view": lambda: homeport_view.build(snap())}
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
    out(f"Homeport on http://{homeport_server.HOST}:{port}. Ctrl+C stops it.")
    try:
        if wait:
            wait()
        else:
            while True:
                time.sleep(3600)
    except KeyboardInterrupt:
        out("Homeport stopped.")
    finally:
        server.shutdown()
        server.server_close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
