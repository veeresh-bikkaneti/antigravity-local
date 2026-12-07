"""Homeport command engine, pure core: parse, complete, decide, fit_of."""
import re
import unittest

from agl.core import homeport_commands as hc

INSTALLED = [{"name": "qwen2.5:14b", "fit": "gpu"}, {"name": "gpt-oss:20b", "fit": "split"},
             {"name": "big:70b", "fit": "too big"}]
IDLE = {"state": "IDLE", "in_flight": 0, "loaded": "qwen2.5:14b", "owns_ollama": False, "installed": INSTALLED}
BUSY = dict(IDLE, in_flight=1)
WORDY = [{"name": "alpha", "fit": "gpu"}, {"name": "beta", "fit": "split"}, {"name": "gamma", "fit": "too big"}]


def _facts(**kw):
    return dict(IDLE, **kw)


class TestParseAndComplete(unittest.TestCase):
    def test_parse_splits_name_and_argument(self):
        self.assertEqual(hc.parse("  Switch   qwen2.5:14b "), ("switch", "qwen2.5:14b"))
        self.assertEqual(hc.parse("unload"), ("unload", ""))
        self.assertEqual(hc.parse(""), ("", ""))

    def test_every_command_is_listed_once(self):
        self.assertEqual(len(hc.COMMANDS), len(set(hc.COMMANDS)))
        self.assertEqual(hc.COMMANDS[0], "switch")
        self.assertIn("help", hc.COMMANDS)

    def test_name_prefix_completes_with_a_space_only_when_args_follow(self):
        self.assertEqual(hc.complete("un"), ["unload"])
        self.assertEqual(hc.complete("sw"), ["switch "])
        self.assertEqual(hc.complete("lo"), ["log"])

    def test_argument_completion_uses_the_given_choices(self):
        choices = {"switch": ["qwen2.5:14b", "gpt-oss:20b"]}
        self.assertEqual(hc.complete("switch q", choices), ["switch qwen2.5:14b"])
        self.assertEqual(hc.complete("switch ", choices), ["switch qwen2.5:14b", "switch gpt-oss:20b"])

    def test_context_and_keep_offer_their_fixed_words(self):
        self.assertEqual(hc.complete("context 1"), ["context 16k", "context 128k"])
        self.assertEqual(hc.complete("keep "), ["keep loaded", "keep 5m"])

    def test_commands_without_words_offer_nothing(self):
        self.assertEqual(hc.complete("log "), [])
        self.assertEqual(hc.complete("get "), [])
        self.assertEqual(hc.complete("unload x"), [])


class TestDecide(unittest.TestCase):
    def test_every_command_gets_one_answer_shape(self):
        for name in hc.COMMANDS:
            out = hc.decide(name, "", _facts())
            self.assertTrue({"msg", "ask", "run"} & set(out), name)

    def test_unknown_command_is_told_so(self):
        self.assertIn("I don't know", hc.decide("frobnicate", "", IDLE)["msg"])

    def test_stopped_means_only_start_help_and_log_run(self):
        self.assertEqual(hc.decide("unload", "", _facts(state="STOPPED"))["msg"], "Everything is stopped. Type start first.")

    def test_stop_still_asks_when_ollama_is_down(self):
        # Ollama down gives state STOPPED, but Homeport itself still runs: stop must reach it, not refuse.
        out = hc.decide("stop", "", _facts(state="STOPPED"))
        self.assertEqual((out.get("run"), out.get("arg")), ("stop", ""))
        self.assertIn("ask", out)

    def test_unload_asks_while_in_flight_and_runs_when_idle(self):
        self.assertIn("ask", hc.decide("unload", "", BUSY))
        self.assertEqual(hc.decide("unload", "", IDLE), {"run": "unload", "arg": ""})

    def test_unload_says_when_nothing_is_loaded(self):
        self.assertEqual(hc.decide("unload", "", _facts(loaded=None))["msg"], "Nothing is loaded.")

    def test_stop_asks_while_in_flight_and_when_idle(self):
        self.assertIn("ask", hc.decide("stop", "", BUSY))
        self.assertEqual(hc.decide("stop", "", IDLE)["run"], "stop")

    def test_box_four_and_five_commands_now_answer_for_themselves(self):
        expected = {"reindex": "Homeport has no project folder. Start it with python homeport.py --project and your folder.",
                    "rewire": "Homeport can rewire pi and opencode. Type rewire and press Tab.",
                    "log": "log", "get": "Downloads aren't available right now."}
        for name in ("reindex", "rewire", "log", "get"):
            out = hc.decide(name, "x", _facts(state="IDLE"))
            self.assertEqual(out.get("msg", out.get("run")), expected[name], name)

    def test_switch_lists_nothing_it_does_not_have(self):
        out = hc.decide("switch", "wizard", IDLE)
        self.assertIn("isn't installed", out["msg"])
        self.assertNotIn("run", out)

    def test_switch_matches_an_installed_prefix(self):
        self.assertEqual(hc.decide("switch", "qwen", _facts(loaded=None)), {"run": "switch", "arg": "qwen2.5:14b"})

    def test_switch_to_the_loaded_model_is_refused(self):
        self.assertIn("already loaded", hc.decide("switch", "qwen2.5:14b", IDLE)["msg"])

    def test_switch_asks_first_when_the_model_spills(self):
        out = hc.decide("switch", "gpt-oss:20b", IDLE)
        self.assertIn("ask", out)
        self.assertEqual((out["run"], out["arg"]), ("switch", "gpt-oss:20b"))

    def test_switch_asks_first_while_in_flight(self):
        self.assertIn("ask", hc.decide("switch", "qwen2.5:14b", _facts(loaded=None, in_flight=2)))

    def test_switch_to_a_too_big_model_is_refused(self):
        self.assertIn("too big", hc.decide("switch", "big:70b", IDLE)["msg"])

    def test_context_gives_the_manual_step_when_not_owned(self):
        out = hc.decide("context", "16k", IDLE)
        self.assertIn("Ollama", out["msg"])
        self.assertNotIn("ask", out)

    def test_context_asks_when_owned_and_rejects_unknown_sizes(self):
        owned = _facts(owns_ollama=True)
        self.assertIn("ask", hc.decide("context", "32k", owned))
        self.assertIn("Pick a size", hc.decide("context", "7k", owned)["msg"])

    def test_restart_gives_the_manual_step_when_not_owned_and_asks_when_owned(self):
        self.assertIn("Ollama", hc.decide("restart", "ollama", IDLE)["msg"])
        self.assertIn("ask", hc.decide("restart", "ollama", _facts(owns_ollama=True)))

    def test_test_all_asks_and_a_named_model_runs(self):
        self.assertIn("ask", hc.decide("test", "all", IDLE))
        self.assertEqual(hc.decide("test", "qwen2.5:14b", IDLE), {"run": "test", "arg": "qwen2.5:14b"})
        self.assertEqual(hc.decide("test", "", IDLE), {"run": "test", "arg": "qwen2.5:14b"})

    def test_keep_needs_no_confirm_even_in_flight(self):
        self.assertEqual(hc.decide("keep", "loaded", BUSY), {"run": "keep", "arg": "loaded"})
        self.assertEqual(hc.decide("keep", "5m", IDLE), {"run": "keep", "arg": "5m"})

    def test_help_lists_every_command(self):
        self.assertIn("unload", hc.decide("help", "", IDLE)["msg"])

    def test_no_digit_in_any_sentence_a_user_reads(self):
        facts = {"state": "IDLE", "in_flight": 0, "loaded": "alpha", "owns_ollama": False, "installed": WORDY}
        lines = [("unload", ""), ("switch", "beta"), ("switch", "gamma"), ("switch", "zeta"), ("context", "16k"),
                 ("context", "7k"), ("restart", "ollama"), ("test", "all"), ("test", "zeta"), ("keep", "x"),
                 ("stop", ""), ("get", "x"), ("help", ""), ("nope", "")]
        for name, arg in lines:
            for busy in (0, 1):
                out = hc.decide(name, arg, dict(facts, in_flight=busy))
                text = out.get("msg") or out.get("ask") or ""
                self.assertIsNone(re.search(r"\d", text), (name, arg, text))


class TestFitOf(unittest.TestCase):
    def test_fit_follows_the_quant_pick_rule(self):
        self.assertEqual(hc.fit_of(5.0, 16.0), "gpu")
        self.assertEqual(hc.fit_of(10.0, 8.0, 32.0), "split")
        self.assertEqual(hc.fit_of(30.0, 8.0, 4.0), "too big")

    def test_missing_reading_gives_no_fit(self):
        self.assertIsNone(hc.fit_of(None, 16.0))
        self.assertIsNone(hc.fit_of(5.0, None))


if __name__ == "__main__":
    unittest.main()
