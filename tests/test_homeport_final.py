"""Box 2a: stop offers "cut now", and the stop path saves the project's memory index. Fakes only."""
import tempfile
import types
import unittest
from pathlib import Path
from unittest import mock

import homeport
from agl.app import homeport_actions
from agl.app import memory as app_memory
from agl.core import homeport_commands as hc
from agl.platform import homeport_life as plat
from agl.platform import memory_store

FACTS = {"state": "WORKING", "in_flight": 1, "loaded": "m", "owns_ollama": False, "installed": []}
CUT = {"label": "Cut now", "line": "stop now"}


def _ports(in_flight, calls):
    return types.SimpleNamespace(facts=lambda: dict(FACTS, in_flight=in_flight),
                                 cut_now=lambda: calls.append("cut"), request_stop=lambda: calls.append("stop"))


class StopOffersCutNow(unittest.TestCase):
    def test_a_busy_stop_offers_cut_now_beside_waiting(self):
        out = hc.decide("stop", "", FACTS)
        self.assertEqual((out["run"], out["arg"], out["alt"]), ("stop", "", CUT))

    def test_an_idle_stop_offers_nothing_extra(self):
        self.assertNotIn("alt", hc.decide("stop", "", dict(FACTS, in_flight=0)))

    def test_stop_now_still_asks_and_carries_the_cut(self):
        out = hc.decide("stop", "now", FACTS)
        self.assertIn("ask", out)
        self.assertEqual((out["run"], out["arg"]), ("stop", "now"))

    def test_the_offer_reaches_the_caller_and_only_stop_now_cuts(self):
        calls = []
        self.assertEqual(homeport_actions.run("stop", False, ports=_ports(1, calls))["alt"], CUT)
        homeport_actions.run("stop", True, ports=_ports(1, calls))
        homeport_actions.run("stop now", True, ports=_ports(1, calls))
        self.assertEqual(calls, ["stop", "cut", "stop"])

    def test_the_deck_takes_now_as_the_answer_to_a_pending_stop(self):
        calls = []
        message, pending = homeport._deck_command("stop", None, _ports(1, calls))
        self.assertIn("Type now to cut it off.", message)
        homeport._deck_command("now", pending, _ports(1, calls))
        self.assertEqual(calls, ["cut", "stop"])

    def test_the_page_draws_the_second_button(self):
        web = Path(homeport.__file__).parent / "agl" / "ui" / "homeport_web"
        self.assertIn("reply.alt", (web / "shell" / "main.js").read_text(encoding="utf-8"))


class WaitingForAnswers(unittest.TestCase):
    def _waited(self, cut):
        control = homeport.Control()
        control.cut = cut
        live = types.SimpleNamespace(tracker=types.SimpleNamespace(in_flight=1))
        clock = [0.0]

        def nap(seconds):
            clock[0] += seconds

        steps = homeport._stop_steps(control, live, {}, "unused", False)
        with mock.patch.object(homeport.time, "monotonic", lambda: clock[0]), mock.patch.object(homeport.time, "sleep", nap):
            steps.wait_idle(30)
        return clock[0]

    def test_waiting_is_the_default(self):
        self.assertGreaterEqual(self._waited(False), 30)

    def test_cut_now_does_not_wait(self):
        self.assertEqual(self._waited(True), 0)


class StopFromTheTerminal(unittest.TestCase):
    def _sent(self, ask, busy=True):
        sent, box = [], {"state": {"pid": 9, "page_port": 11436, "token": "t"}}

        def send(word):
            return lambda saved: sent.append(word) or box.update(state=None) or True

        reply = {"ask": "q", "alt": CUT} if busy else {"ask": "q"}
        fake = types.SimpleNamespace(read_state=lambda: box["state"], pid_alive=lambda pid: True,
                                     delete_state=lambda: None, post_run=lambda saved, line, confirm: reply,
                                     request_stop=send("wait"), request_cut=send("cut"), signal_stop=send("signal"))
        with mock.patch.object(homeport, "life", fake):
            homeport.main(["stop"], out=lambda *_: None, ask=ask)
        return sent

    def test_yes_cuts_and_enter_waits(self):
        self.assertEqual(self._sent(lambda q: "y"), ["cut"])
        self.assertEqual(self._sent(lambda q: ""), ["wait"])

    def test_a_closed_input_waits(self):
        self.assertEqual(self._sent(mock.Mock(side_effect=EOFError)), ["wait"])

    def test_nothing_in_flight_asks_nothing(self):
        self.assertEqual(self._sent(self.fail, busy=False), ["wait"])

    def test_the_cut_request_sends_stop_now(self):
        seen = []
        get_json = lambda url, *, timeout, headers=None, data=None: seen.append(data) or {"msg": "ok"}
        self.assertTrue(plat.request_cut({"page_port": 11436, "token": "t"}, get_json=get_json))
        self.assertIn(b'"stop now"', seen[0])


class StopWaitsLongEnough(unittest.TestCase):
    def test_the_terminal_waits_for_answers_and_the_index_save(self):
        slowest = homeport.life_app.STOP_WAIT_S + plat.SAVE_TIMEOUT_S
        self.assertGreater(homeport.STOP_LOOKS * 0.5, slowest)


class SavingTheIndex(unittest.TestCase):
    def _saved(self, project):
        control, seen = homeport.Control(), []
        control.project = project
        with mock.patch.object(homeport.life, "index_memory", lambda p, **kw: seen.append((p, kw)) or True):
            homeport._stop_steps(control, None, {}, "unused", False).save_index()
        return seen

    def test_the_stop_path_saves_the_project_index(self):
        self.assertEqual(self._saved("proj"), [("proj", {"timeout": plat.SAVE_TIMEOUT_S, "keep_vectors": True})])

    def test_without_a_project_there_is_nothing_to_save(self):
        self.assertEqual(self._saved(None), [])

    def test_the_index_child_is_bounded_and_its_exit_code_is_the_answer(self):
        calls = []

        def run(cmd, **kwargs):
            calls.append((cmd, kwargs))
            return types.SimpleNamespace(returncode=len(calls) - 1)

        for expected in (True, False):
            self.assertIs(plat.index_memory("proj", timeout=5, keep_vectors=True, run=run, python="py",
                                            is_windows=False), expected)
        cmd, kwargs = calls[0]
        self.assertEqual(cmd[2:], ["--project", "proj", "index", "--keep-vectors"])
        self.assertEqual(kwargs["timeout"], 5)

    def test_keeping_vectors_leaves_unchanged_files_alone_when_ollama_is_gone(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root / "a.md").write_text("hello", encoding="utf-8")
            store = memory_store.MemoryDatabase(root / "index.sqlite")

            def index(mode, **extra):
                embedder = types.SimpleNamespace(mode=mode, fell_back=False, embed_text=lambda text: [1.0])
                chunk = lambda path: [{"start_line": 1, "end_line": 1, "content": "hello"}]
                return app_memory.index_all(store=store, embedder=embedder, targets=[(root / "a.md", "doc")],
                                            repo_root=root, chunk=chunk, warn=lambda text: None, **extra)

            self.assertEqual(index("ollama (x)")["indexed"], 1)
            self.assertEqual(index("pure_python_tfidf", keep_vectors=True)["skipped"], 1)
            self.assertEqual(index("pure_python_tfidf")["indexed"], 1)


class DeckRewire(unittest.TestCase):
    """The deck runs no pass-through of its own, but a background Homeport may be running one."""

    def _actions(self):
        ollama = types.SimpleNamespace(loaded_models=lambda: [{"name": "m"}], check_service=lambda: True,
                                       installed_details=dict)
        ports = types.SimpleNamespace(begin=lambda: None, ollama=ollama, gpu=types.SimpleNamespace(read_gpu=dict))
        return homeport._action_ports(ports, None)

    def _homeport(self, alive):
        saved = {"pid": 5, "pass_port": 11999}
        return mock.patch.multiple(homeport.life, read_state=lambda: dict(saved), pid_alive=lambda _pid: alive)

    def test_the_running_pass_through_is_the_one_offered_and_written(self):
        urls = []

        def write(_name, _model, url):
            urls.append(url)
            return types.SimpleNamespace(changed=True)

        with self._homeport(True), mock.patch.object(homeport.agent_setup, "write_config", write):
            actions = self._actions()
            self.assertEqual(actions.facts()["pass_port"], 11999)
            self.assertTrue(actions.rewire("pi"))
        self.assertEqual(urls, ["http://127.0.0.1:11999/v1"])

    def test_a_dead_homeport_offers_no_pass_through(self):
        with self._homeport(False):
            self.assertIsNone(self._actions().facts()["pass_port"])

    def test_tab_offers_the_configured_agents_like_the_page_does(self):
        texts = {"pi": ['{"ollama": 1}'], "opencode": [None]}
        with self._homeport(False), mock.patch.object(homeport, "_agent_texts", lambda: texts):
            self.assertEqual(self._actions().choices()["rewire"], ["pi"])


if __name__ == "__main__":
    unittest.main()
