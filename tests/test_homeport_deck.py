"""Tests for agl/ui/homeport_deck.py (the terminal deck) and the --deck path of the root launcher.
Hand-built views, injected sleep and output: no terminal, no sockets, no subprocess."""

import re
import unittest
from datetime import datetime, timezone
from unittest import mock

import homeport
from agl.core import homeport_settings, homeport_view, usage
from agl.ui import homeport_deck
from test_homeport_launcher import _fake_ports

NOW = datetime(2026, 12, 2, 10, 0, 0, tzinfo=timezone.utc)
GPU_OK = {"util_pct": 10.0, "vram_used_mb": 6000.0, "vram_total_mb": 16000.0,
          "temp_c": 60.0, "power_w": 19.0, "source": "nvidia-smi"}
STATES = ("STOPPED", "UNLOADED", "LOADING", "IDLE", "GEN")
REQUESTS = [{"agent": "demo", "status": "Done"}]
EVENTS = [{"t": "10:00:00", "level": "WARN", "text": "demo event"}]
ESC_SEQ = re.compile(r"\x1b\[[0-9;]*m")
NO_REQUESTS = "No requests yet. The pass-through is not running in this build."


def _visible(line):
    return ESC_SEQ.sub("", line)


def _view(state, requests=(), events=()):
    model = None if state in ("STOPPED", "UNLOADED") else {
        "name": "demo:7b", "size": 5_000_000_000, "size_vram": 5_000_000_000,
        "context_length": 8192, "expires_at": "2026-12-02T10:02:05.123456789Z"}
    size = (model or {}).get("size") or 0
    size_vram = (model or {}).get("size_vram") or 0
    snap = {"state": state, "service_up": state != "STOPPED", "model": model,
            "vram": usage.vram_split(size, size_vram), "context_fill": 20 if model else None,
            "gpu": GPU_OK, "settings": homeport_settings.merge({}), "captions": [], "in_flight": 0}
    view = homeport_view.build(snap, now=NOW)
    view["requests"] = {"rows": list(requests), "bars": [], "selected": None}
    view["events"] = list(events)
    return view


def _frame(view, **kwargs):
    return [_visible(line) for line in homeport_deck.render(view, **kwargs)]


class TestFrame(unittest.TestCase):
    def test_no_line_wider_than_width_for_every_state_and_drawer(self):
        for state in STATES:
            view = _view(state, REQUESTS, EVENTS)
            for drawer in range(6):
                for width in (118, 80):
                    for plain in (False, True):
                        with self.subTest(state=state, drawer=drawer, width=width, plain=plain):
                            frame = homeport_deck.render(view, width=width, drawer=drawer, plain=plain)
                            self.assertTrue(frame)
                            for line in frame:
                                self.assertLessEqual(len(_visible(line)), width)

    def test_plain_is_ascii_and_has_no_escape_code(self):
        for state in STATES:
            for drawer in range(6):
                with self.subTest(state=state, drawer=drawer):
                    text = "\n".join(homeport_deck.render(_view(state, REQUESTS, EVENTS), drawer=drawer, plain=True))
                    self.assertTrue(all(ord(ch) < 128 for ch in text))
                    self.assertNotIn("\x1b", text)

    def test_colour_on_emits_escape_codes(self):
        for state in STATES:
            with self.subTest(state=state):
                text = "\n".join(homeport_deck.render(_view(state, REQUESTS, EVENTS)))
                self.assertIn("\x1b", text)

    def test_verdict_and_plain_lines_match_what_once_prints(self):
        for state in STATES:
            view = _view(state)
            frame = _frame(view, width=118, drawer=0)
            with self.subTest(state=state):
                # --once prints f"{word}. {verdict}", then "- {plain}" and "  {raw}" under it.
                self.assertIn(f"{view['word']}. {view['verdict']}", frame)
                for line in view["lines"]:
                    self.assertIn(line["plain"], frame)
                    if line["raw"]:
                        self.assertIn(f"  {line['raw']}", frame)

    def test_empty_requests_and_events_say_so(self):
        view = _view("IDLE")
        self.assertIn(NO_REQUESTS, _frame(view, drawer=1))
        self.assertIn("No events yet.", _frame(view, drawer=5))

    def test_empty_requests_point_an_app_at_the_pass_through_when_it_runs(self):
        view = _view("IDLE")
        for station in view["stations"]:
            if station["id"] == "pass":
                station.update(value="port 11435", dot="ok")
        self.assertIn("No requests yet. Point a coding app at the pass-through address.", _frame(view, drawer=1))

    def test_tab_line_marks_the_active_drawer_and_prompt_is_there(self):
        frame = _frame(_view("IDLE", REQUESTS, EVENTS), drawer=2)
        self.assertIn("Island | Requests | [Models] | Budget | Hardware | Log", frame)
        self.assertTrue(any(line.startswith("homeport> ") for line in frame))

    def test_drawer_names_are_the_six_tabs(self):
        self.assertEqual(homeport_deck.drawer_names(),
                         ("Island", "Requests", "Models", "Budget", "Hardware", "Log"))

    def test_drawer_outside_0_to_5_is_refused(self):
        with self.assertRaises(ValueError):
            homeport_deck.render(_view("IDLE"), drawer=6)


class TestDeckLauncher(unittest.TestCase):
    def test_deck_prints_one_frame_then_stops_on_ctrl_c(self):
        frames, pauses = [], []

        def interrupt(seconds):
            pauses.append(seconds)
            raise KeyboardInterrupt

        with mock.patch.object(homeport, "_ports", return_value=_fake_ports()):
            code = homeport.main(["--deck", "--plain"], out=frames.append, sleep=interrupt)
        self.assertEqual(code, 0)
        self.assertEqual(len(frames), 1)
        self.assertEqual(pauses, [1])
        self.assertIn("Stopped", frames[0])
        for line in frames[0].split("\n"):
            self.assertLessEqual(len(line), 118)
            self.assertTrue(all(ord(ch) < 128 for ch in line))


if __name__ == "__main__":
    unittest.main()
