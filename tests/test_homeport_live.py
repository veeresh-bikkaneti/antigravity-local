"""Homeport with the pass-through live: requests reach the snapshot and the view, the hooks count and log,
and the launcher starts the pass-through beside the page. Ports and servers are fakes: no sockets, no processes."""

import json
import re
import unittest
from datetime import datetime, timezone
from unittest import mock

import homeport
import relay
from agl.app import homeport as app_homeport
from agl.core import homeport_view, requests, usage
from agl.platform import homeport_log
from test_homeport_launcher import isolate_state
from test_homeport_launcher import FakeServer, _fake_ports

NOW = datetime(2026, 12, 2, 10, 0, 0, tzinfo=timezone.utc)
MODEL = {"name": "demo:7b", "size": 5_000_000_000, "size_vram": 5_000_000_000, "context_length": 8192,
         "expires_at": "2026-12-02T10:02:05Z"}
ROW = {"t": "2026-12-02T10:00:05+00:00", "agent": "aider", "endpoint": "/api/chat", "model": "demo:7b",
       "prompt": 400, "reused": 100, "answer": 60, "read_s": 0.5, "write_s": 3.0, "status": "Done"}
FINAL = {"done": True, "prompt_eval_count": 7, "eval_count": 3, "prompt_eval_cached_count": 2,
         "prompt_eval_duration": 1_000_000_000, "eval_duration": 2_000_000_000}


def _view(rows, in_flight=0, pass_port=11435):
    ports = _fake_ports(up=True, rows=[MODEL])
    snap = app_homeport.snapshot(ports, requests=rows, in_flight=in_flight, pass_port=pass_port)
    return homeport_view.build(snap, now=NOW)


class ViewFromRequests(unittest.TestCase):
    def test_requests_panel_holds_rows_bars_and_the_newest_numbers(self):
        panel = _view([ROW])["requests"]
        self.assertEqual(panel["rows"][0]["agent"], "aider")
        self.assertEqual(panel["bars"], [100])
        self.assertEqual((panel["selected"]["speed"], panel["selected"]["reuse_pct"]), (20.0, 25.0))

    def test_newest_row_comes_first(self):
        older = dict(ROW, endpoint="/v1/chat/completions")
        self.assertEqual(_view([older, ROW])["requests"]["rows"][0]["endpoint"], "/api/chat")

    def test_state_goes_idle_then_gen_then_idle(self):
        self.assertEqual([_view([], n)["state"] for n in (0, 1, 0)], ["IDLE", "GEN", "IDLE"])

    def test_context_fill_is_unknown_without_a_request_and_real_after_one(self):
        ports = _fake_ports(up=True, rows=[MODEL])
        self.assertIsNone(app_homeport.snapshot(ports)["context_fill"])
        after = app_homeport.snapshot(ports, requests=[ROW])["context_fill"]
        self.assertEqual(after, usage.context_fill(460, 8192))

    def test_pass_station_shows_the_port_and_what_is_in_flight(self):
        station = {s["id"]: s for s in _view([], in_flight=1)["stations"]}["pass"]
        self.assertEqual((station["value"], station["sub"], station["dot"]), ("port 11435", "1 answering now", "ok"))
        off = {s["id"]: s for s in _view([], pass_port=None)["stations"]}["pass"]
        self.assertEqual((off["value"], off["dot"]), ("not reported", "off"))

    def test_one_event_per_finished_request_and_a_cut_one_warns(self):
        events = _view([ROW, dict(ROW, status="Cut")])["events"]
        self.assertEqual([e["level"] for e in events], ["INFO", "WARN"])
        self.assertIn("cut off", events[1]["text"])

    def test_plain_sentences_hold_no_digit(self):
        view = _view([ROW, dict(ROW, agent="other", status="Error")])
        sentences = [line["plain"] for line in view["lines"]] + [e["text"] for e in view["events"]]
        self.assertFalse([s for s in sentences if re.search(r"\d", s)])

    def test_slow_answers_are_called_slow_and_a_missing_speed_leaves_the_line_out(self):
        slow = {line["key"]: line for line in _view([dict(ROW, answer=10, write_s=10.0)])["lines"]}
        self.assertEqual((slow["faster"]["tone"], slow["faster"]["raw"]), ("amber", "1 tokens per second, last request"))
        keys = [line["key"] for line in _view([dict(ROW, write_s=None)])["lines"]]
        self.assertNotIn("faster", keys)

    def test_an_unknown_agent_reads_as_an_unknown_app(self):
        lines = {line["key"]: line for line in _view([dict(ROW, agent="other")])["lines"]}
        self.assertIn("does not know yet", lines["agent"]["plain"])


class Hooks(unittest.TestCase):
    def _done(self, final, append):
        tracker = homeport_log.Tracker()
        on_request, on_done = homeport._hooks(tracker)
        meta = requests.meta_for("/api/chat", b'{"model":"demo:7b"}', "aider/1", 1.0)
        meta["end"] = 2.0
        on_request(meta)
        self.assertEqual(tracker.in_flight, 1)
        with mock.patch.object(homeport.homeport_log, "append", append):
            on_done(meta, final)
        return tracker

    def test_a_request_counts_in_is_logged_and_counts_out(self):
        append = mock.Mock(side_effect=lambda row: dict(row, t="2026-12-02T10:00:00+00:00"))
        tracker = self._done(FINAL, append)
        self.assertEqual(tracker.in_flight, 0)
        self.assertEqual((tracker.recent()[0]["status"], tracker.recent()[0]["answer"]), ("Done", 3))
        append.assert_called_once()

    def test_the_logged_row_holds_no_prompt_or_answer_text(self):
        append = mock.Mock(side_effect=lambda row: row)
        self._done(dict(FINAL, message={"content": "SECRET PROMPT"}), append)
        self.assertNotIn("SECRET PROMPT", json.dumps(append.call_args.args[0]))

    def test_a_full_disk_still_counts_the_request_out(self):
        tracker = self._done(FINAL, mock.Mock(side_effect=OSError("disk full")))
        self.assertEqual(tracker.in_flight, 0)
        self.assertEqual(len(tracker.recent()), 1)

    def test_history_from_the_log_comes_before_this_runs_rows(self):
        tracker = homeport_log.Tracker()
        tracker.finished({}, dict(ROW, endpoint="/api/generate"))
        live = homeport.Live(tracker, [ROW])
        self.assertEqual([r["endpoint"] for r in live.rows()], ["/api/chat", "/api/generate"])

    def test_history_reads_the_log_for_the_saved_number_of_days(self):
        with mock.patch.object(homeport.homeport_log, "load", return_value=[ROW]) as load:
            self.assertEqual(homeport._history(_fake_ports({"log_days": 3})), [ROW])
        load.assert_called_once_with(3)


class Launcher(unittest.TestCase):
    def setUp(self):
        isolate_state(self)

    def _run(self, rows=(), relay_serve=None):
        lines, page, passthrough = [], FakeServer(), FakeServer()
        relay_serve = relay_serve or mock.Mock(return_value=(passthrough, 11437))
        with mock.patch.object(homeport, "_ports", return_value=_fake_ports(up=True, rows=rows)), \
                mock.patch.object(homeport.homeport_server, "serve", return_value=(page, 11436)), \
                mock.patch.object(homeport.homeport_log, "load", return_value=[]), \
                mock.patch.object(homeport.relay_server, "serve", relay_serve):
            code = homeport.main([], out=lines.append, wait=lambda: None)
        return code, lines, relay_serve, page, passthrough

    def test_prints_both_urls_and_stops_both_servers(self):
        code, lines, _serve, page, passthrough = self._run()
        self.assertEqual(code, 0)
        self.assertIn("Homeport on http://127.0.0.1:11436. Pass-through on http://127.0.0.1:11437. "
                      "Ctrl+C stops it.", lines)
        self.assertTrue(page.shut and page.closed and passthrough.shut and passthrough.closed)

    def test_the_pass_through_scans_from_its_own_port_with_the_real_window(self):
        _code, _lines, serve, _page, _pass = self._run(rows=[dict(MODEL, context_length=16384)])
        self.assertEqual((serve.call_args.args[0], serve.call_args.args[2]()), (relay.PORT, 16384))
        self.assertEqual(serve.call_args.kwargs["scan"], relay.SCAN)

    def test_no_loaded_model_uses_the_relay_default_window(self):
        serve = self._run()[2]
        self.assertEqual(serve.call_args.args[2](), relay.WINDOW)

    def test_a_busy_pass_through_range_never_stops_homeport(self):
        code, lines, _serve, page, _pass = self._run(relay_serve=mock.Mock(side_effect=OSError("busy")))
        self.assertEqual(code, 0)
        self.assertTrue(any("could not start" in line for line in lines))
        self.assertIn("Homeport on http://127.0.0.1:11436. Ctrl+C stops it.", lines)
        self.assertTrue(page.shut)


if __name__ == "__main__":
    unittest.main()
