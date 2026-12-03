"""The launcher's command wiring: facts for the engine, the deck's command line, and the page's run handler.
Ports are fakes; no sockets, no stdin, no processes."""

import unittest
from unittest import mock

import homeport
from agl.platform import homeport_log
from agl.ui import homeport_deck
from test_homeport_launcher import FakeServer, _fake_ports, isolate_state

MODEL = {"name": "demo:7b", "size": 5_000_000_000, "size_vram": 5_000_000_000, "context_length": 8192,
         "expires_at": "2026-12-02T10:02:05Z"}
GPU = {"util_pct": None, "vram_used_mb": None, "vram_total_mb": 16384, "temp_c": None, "power_w": None,
       "source": "none"}


def _ports(**kw):
    ports = _fake_ports(up=True, rows=[MODEL])
    ports.gpu.read_gpu = lambda: dict(GPU)
    ports.ollama.installed_details = lambda: {"a": {"name": "alpha:7b", "size_gb": 5.0},
                                              "b": {"name": "huge:70b", "size_gb": 900.0},
                                              "c": {"name": "odd:1b", "size_gb": None}}
    for key, value in kw.items():
        setattr(ports, key, value)
    return ports


class Facts(unittest.TestCase):
    def test_facts_hold_state_loaded_and_the_fit_of_each_installed_model(self):
        facts = homeport._facts(_ports(), None)
        self.assertEqual((facts["state"], facts["loaded"], facts["in_flight"]), ("IDLE", "demo:7b", 0))
        self.assertEqual({m["name"]: m["fit"] for m in facts["installed"]},
                         {"alpha:7b": "gpu", "huge:70b": None, "odd:1b": None})

    def test_homeport_never_owns_ollama_yet(self):
        self.assertFalse(homeport._facts(_ports(), None)["owns_ollama"])

    def test_in_flight_comes_from_the_tracker_and_turns_the_state_to_generating(self):
        tracker = homeport_log.Tracker()
        tracker.started({})
        facts = homeport._facts(_ports(), homeport.Live(tracker, []))
        self.assertEqual((facts["state"], facts["in_flight"]), ("GEN", 1))

    def test_a_stopped_service_reads_as_stopped(self):
        ports = _fake_ports(up=False)
        ports.gpu.read_gpu = lambda: dict(GPU)
        self.assertEqual(homeport._facts(ports, None)["state"], "STOPPED")


class DeckLine(unittest.TestCase):
    def test_a_question_waits_for_yes_and_then_runs_with_confirm(self):
        with mock.patch.object(homeport.homeport_actions, "run",
                               side_effect=[{"ask": "Sure?"}, {"msg": "Done."}]) as run:
            message, pending = homeport._deck_command("unload", None, "actions")
            self.assertEqual((message, pending), ("Sure? Type y to go ahead, anything else cancels.", "unload"))
            self.assertEqual(homeport._deck_command("Y", pending, "actions"), ("Done.", None))
        self.assertEqual([c.args for c in run.call_args_list], [("unload", False), ("unload", True)])

    def test_anything_but_yes_cancels_and_runs_nothing(self):
        with mock.patch.object(homeport.homeport_actions, "run") as run:
            self.assertEqual(homeport._deck_command("n", "unload", "actions"), ("Cancelled.", None))
        run.assert_not_called()

    def test_the_deck_runs_typed_lines_and_shows_the_answer_under_the_prompt(self):
        frames = []

        def stop(_seconds):
            raise KeyboardInterrupt

        with mock.patch.object(homeport, "_ports", return_value=_ports()):
            code = homeport.main(["--deck", "--plain"], out=frames.append, sleep=stop, commands=lambda: ["help"])
        self.assertEqual(code, 0)
        self.assertIn("Commands: switch, unload", frames[0].splitlines()[-1])

    def test_the_prompt_says_commands_work_and_the_message_is_optional(self):
        view = {"word": "Ready", "verdict": "ok", "stations": [], "state": "IDLE"}
        bare = homeport_deck.render(view, plain=True)
        self.assertTrue(bare[-1].startswith("homeport> "))
        self.assertNotIn("later step", bare[-1])
        self.assertEqual(homeport_deck.render(view, plain=True, message="Hello")[-1], "Hello")


class AgentTest(unittest.TestCase):
    def test_the_agent_test_runs_the_probe_and_writes_the_ledger(self):
        with mock.patch.object(homeport.probe, "run_probe", return_value={"verdict": "pass", "reason": "ok"}) as probe, \
                mock.patch.object(homeport.ledger, "append") as append:
            self.assertEqual(homeport._test_model("http://127.0.0.1:11434", "m:1b")["verdict"], "pass")
        probe.assert_called_once_with("http://127.0.0.1:11434", "m:1b")
        append.assert_called_once_with("m:1b", "pass", "ok")

    def test_restart_is_refused_because_homeport_does_not_own_this_ollama(self):
        with mock.patch.object(homeport, "_state", return_value={}), self.assertRaises(OSError):
            homeport._restart_ollama(_ports(), homeport.Control(), "http://127.0.0.1:11434", "32k")


class PageRunHandler(unittest.TestCase):
    def setUp(self):
        isolate_state(self)

    def test_the_page_server_gets_a_run_handler_wired_to_the_engine(self):
        seen = {}

        def make_handler(**kwargs):
            seen.update(kwargs)
            return object()

        with mock.patch.object(homeport, "_ports", return_value=_ports()), \
                mock.patch.object(homeport.homeport_server, "make_handler", make_handler), \
                mock.patch.object(homeport.homeport_server, "serve", return_value=(FakeServer(), 11436)), \
                mock.patch.object(homeport.homeport_log, "load", return_value=[]), \
                mock.patch.object(homeport.relay_server, "serve", side_effect=OSError("busy")):
            homeport.main([], out=lambda _line: None, wait=lambda: None)
        reply = seen["handlers"]["run"]("help", False)
        self.assertIn("Commands: switch, unload", reply["msg"])

    def test_unload_through_the_page_handler_reaches_the_ollama_port(self):
        calls = []
        actions = homeport._action_ports(_ports(), None)
        actions.unload = lambda name: calls.append(name)
        with mock.patch.object(homeport, "_action_ports", return_value=actions):
            self.assertIn("Unloaded demo:7b", homeport.homeport_actions.run("unload", False, ports=actions)["msg"])
        self.assertEqual(calls, ["demo:7b"])


if __name__ == "__main__":
    unittest.main()
