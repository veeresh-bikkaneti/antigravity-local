"""Tests for agl/core/homeport_view.py (Homeport H2 view model). Hand-built snapshots, no I/O."""

import json
import unittest
from datetime import datetime, timezone

from agl.core import homeport_settings, homeport_view, usage

NAME = "demo:7b"
NOW = datetime(2026, 12, 2, 10, 0, 0, tzinfo=timezone.utc)
GPU_OK = {"util_pct": 10.0, "vram_used_mb": 6000.0, "vram_total_mb": 16000.0,
          "temp_c": 60.0, "power_w": 19.0, "source": "nvidia-smi"}
GPU_NONE = {"util_pct": None, "vram_used_mb": None, "vram_total_mb": None,
            "temp_c": None, "power_w": None, "source": "none"}
ALLOWED_CMDS = {"unload", "switch", "keep", "context", "restart", "test", "reindex",
                "rewire", "log", "get", "stop", "start", "help"}


def _row(expires="2026-12-02T10:02:05.123456789Z", context_length=8192):
    return {"name": NAME, "size": 5_000_000_000, "size_vram": 5_000_000_000,
            "context_length": context_length, "expires_at": expires}


def _snap(state="IDLE", fill=20, gpu=GPU_OK, spills=False, settings=None, model=None):
    if model is None and state not in ("STOPPED", "UNLOADED"):
        model = _row()
    if state in ("STOPPED", "UNLOADED"):
        model = None
    size = (model or {}).get("size") or 0
    size_vram = (model or {}).get("size_vram") or 0
    vram = usage.vram_split(size, size_vram)
    if spills and model:
        vram = {"gpu_pct": 40, "spills": True}
    return {"state": state, "service_up": state != "STOPPED", "model": model, "vram": vram,
            "context_fill": fill if model else None, "gpu": gpu,
            "settings": settings or homeport_settings.merge({}), "captions": [], "in_flight": 0}


class TestWordsAndVerdict(unittest.TestCase):
    def test_each_state_has_its_word_and_a_digit_free_verdict(self):
        words = {"STOPPED": "Stopped", "UNLOADED": "Unloaded", "LOADING": "Loading",
                 "IDLE": "Ready", "GEN": "Generating"}
        for state, word in words.items():
            with self.subTest(state=state):
                view = homeport_view.build(_snap(state), now=NOW)
                self.assertEqual(view["state"], state)
                self.assertEqual(view["word"], word)
                self.assertTrue(view["verdict"])
                self.assertNotRegex(view["verdict"].replace(NAME, ""), r"\d")

    def test_stopped_station_and_lines(self):
        view = homeport_view.build(_snap("STOPPED"), now=NOW)
        self.assertEqual([line["key"] for line in view["lines"]], ["workshop"])
        stations = {s["id"]: s for s in view["stations"]}
        self.assertEqual(stations["ollama"]["dot"], "bad")
        self.assertEqual(stations["ollama"]["value"], "not reachable")
        self.assertEqual(view["lines"][0]["action"], {"label": "Start again", "cmd": "start"})

    def test_unloaded_lines_have_no_notebook_or_card(self):
        view = homeport_view.build(_snap("UNLOADED"), now=NOW)
        self.assertEqual([line["key"] for line in view["lines"]], ["workshop"])
        self.assertEqual(view["lines"][0]["tone"], "amber")

    def test_loading_shows_notebook_and_card(self):
        view = homeport_view.build(_snap("LOADING"), now=NOW)
        self.assertEqual([line["key"] for line in view["lines"]], ["workshop", "notebook", "card"])
        self.assertIn(NAME, view["lines"][0]["plain"])
        self.assertIn(NAME, view["verdict"])

    def test_idle_offers_keep_and_shows_countdown(self):
        view = homeport_view.build(_snap("IDLE"), now=NOW)
        self.assertEqual([line["key"] for line in view["lines"]], ["workshop", "notebook", "card"])
        workshop = view["lines"][0]
        self.assertEqual(workshop["action"], {"label": "Keep it loaded", "cmd": "keep"})
        self.assertEqual(workshop["raw"], "unloads in 2:05")

    def test_gen_lines_match_idle_lines(self):
        view = homeport_view.build(_snap("GEN"), now=NOW)
        self.assertEqual([line["key"] for line in view["lines"]], ["workshop", "notebook", "card"])
        self.assertIn("writing", view["lines"][0]["plain"])


class TestReadings(unittest.TestCase):
    def test_no_digit_in_any_plain_once_model_name_is_removed(self):
        for state in ("STOPPED", "UNLOADED", "LOADING", "IDLE", "GEN"):
            for fill in (None, 10, 90):
                with self.subTest(state=state, fill=fill):
                    view = homeport_view.build(_snap(state, fill=fill, gpu=GPU_NONE, spills=True), now=NOW)
                    for line in view["lines"]:
                        self.assertNotRegex(line["plain"].replace(NAME, ""), r"\d")
                    for need in view["needs"]:
                        self.assertNotRegex(need["text"], r"\d")

    def test_none_readings_say_not_reported(self):
        view = homeport_view.build(_snap("IDLE", fill=None, gpu=GPU_NONE), now=NOW)
        self.assertIn("not reported", view["lines"][1]["plain"])
        self.assertIsNone(view["budget"]["context"])
        stations = {s["id"]: s for s in view["stations"]}
        self.assertEqual(stations["gpu"]["value"], "not reported")
        self.assertEqual(stations["gpu"]["dot"], "off")

    def test_hot_gpu_adds_vents_sentence_and_turns_card_red(self):
        hot = dict(GPU_OK, temp_c=84.0)
        view = homeport_view.build(_snap("IDLE", gpu=hot), now=NOW)
        card = view["lines"][2]
        self.assertIn("vents", card["plain"])
        self.assertEqual(card["tone"], "red")
        cool = homeport_view.build(_snap("IDLE", gpu=GPU_OK), now=NOW)["lines"][2]
        self.assertNotIn("vents", cool["plain"])
        self.assertEqual(cool["tone"], "teal")

    def test_spill_turns_card_red(self):
        view = homeport_view.build(_snap("IDLE", spills=True, model=_row(context_length=65536)), now=NOW)
        card = view["lines"][2]
        self.assertEqual(card["tone"], "red")
        self.assertIn("spills", card["plain"])
        self.assertEqual(card["action"], {"label": "Use a smaller notebook", "cmd": "context 32k"})

    def test_notebook_at_alert_is_red_with_bigger_notebook_action(self):
        view = homeport_view.build(_snap("IDLE", fill=90), now=NOW)
        notebook = view["lines"][1]
        self.assertEqual(notebook["tone"], "red")
        self.assertEqual(notebook["raw"], "90% of 8192 tokens")
        self.assertEqual(notebook["action"], {"label": "Bigger notebook", "cmd": "context 128k"})

    def test_bad_expires_drops_unload_time_without_raising(self):
        for bad in ("not a time", None, 12, ""):
            with self.subTest(expires=bad):
                snap = _snap("IDLE")
                snap["model"] = dict(snap["model"], expires_at=bad)
                view = homeport_view.build(snap, now=NOW)
                self.assertNotIn("unloads", view["lines"][0]["raw"])
                stations = {s["id"]: s for s in view["stations"]}
                self.assertNotIn("unloads", stations["ollama"]["sub"])
                self.assertIn("not reported", stations["ollama"]["sub"])

    def test_past_expiry_counts_down_to_zero(self):
        snap = _snap("IDLE")
        snap["model"] = dict(snap["model"], expires_at="2026-12-02T09:00:00Z")
        view = homeport_view.build(snap, now=NOW)
        self.assertEqual(view["lines"][0]["raw"], "unloads in 0:00")

    def test_refresh_s_comes_from_settings_and_placeholders_are_empty(self):
        settings = homeport_settings.merge({"refresh_s": 2})
        view = homeport_view.build(_snap("IDLE", settings=settings), now=NOW)
        self.assertEqual(view["refresh_s"], 2)
        self.assertEqual(view["requests"], {"rows": [], "bars": [], "selected": None})
        self.assertEqual(view["tiles"], {})
        self.assertEqual(view["events"], [])
        self.assertIsNone(view["budget"]["ram"])

    def test_naive_now_is_accepted(self):
        view = homeport_view.build(_snap("IDLE"), now=datetime(2026, 12, 2, 10, 0, 0))
        self.assertTrue(view["lines"])


class TestActions(unittest.TestCase):
    def test_every_action_and_need_names_a_known_command(self):
        for state in ("STOPPED", "UNLOADED", "LOADING", "IDLE", "GEN"):
            for fill in (None, 60, 90):
                with self.subTest(state=state, fill=fill):
                    view = homeport_view.build(_snap(state, fill=fill, spills=True), now=NOW)
                    actions = [line["action"] for line in view["lines"]]
                    actions += [need["action"] for need in view["needs"]]
                    for action in actions:
                        if action is not None:
                            self.assertIn(action["cmd"].split(" ", 1)[0], ALLOWED_CMDS)

    def test_unloaded_need_has_no_action_without_a_model_name(self):
        view = homeport_view.build(_snap("UNLOADED"), now=NOW)
        self.assertEqual(view["needs"][0]["text"], "No model is loaded. The next request waits a few seconds.")
        self.assertIsNone(view["needs"][0]["action"])

    def test_nothing_needs_you_when_healthy(self):
        self.assertEqual(homeport_view.build(_snap("IDLE", fill=None), now=NOW)["needs"], [])


class TestBudget(unittest.TestCase):
    def test_budget_shapes_and_notebook_nudge(self):
        view = homeport_view.build(_snap("IDLE", fill=60), now=NOW)
        self.assertEqual(set(view["budget"]), {"vram", "context", "ram"})
        self.assertEqual(view["budget"]["vram"]["pct"], 100)
        self.assertEqual(view["budget"]["context"]["tone"], "amber")
        self.assertEqual(view["lines"][1]["action"], {"label": "Give it a bigger notebook", "cmd": "context 64k"})

    def test_json_dumps_every_state(self):
        for state in ("STOPPED", "UNLOADED", "LOADING", "IDLE", "GEN"):
            with self.subTest(state=state):
                json.dumps(homeport_view.build(_snap(state, fill=None, gpu=GPU_NONE), now=NOW))


if __name__ == "__main__":
    unittest.main()
