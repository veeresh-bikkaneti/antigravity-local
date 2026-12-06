"""Homeport actions (app) with fake ports: asks first, runs through ports only, one command at a time."""

import re
import unittest

from agl.app import homeport_actions as actions

INSTALLED = [{"name": "alpha:7b", "fit": "gpu"}, {"name": "beta:20b", "fit": "split"}, {"name": "gamma:70b", "fit": "too big"}]


class FakePorts:
    def __init__(self, **facts):
        self.calls = []
        self.verdicts = {}
        self._facts = dict(state="IDLE", in_flight=0, loaded="alpha:7b", owns_ollama=False, installed=INSTALLED)
        self._facts.update(facts)

    def facts(self):
        return self._facts

    def unload(self, name):
        self.calls.append(("unload", name))

    def preload(self, name, keep):
        self.calls.append(("preload", name, keep))

    def keep(self):
        return "5m"

    def test_model(self, name):
        self.calls.append(("test", name))
        return {"verdict": self.verdicts.get(name, "pass")}

    def restart(self, context):
        self.calls.append(("restart", context))


def _run(line, ports, confirm=False):
    return actions.run(line, confirm, ports=ports)


class RunThroughPorts(unittest.TestCase):
    def test_unload_calls_the_port_and_answers_in_words(self):
        ports = FakePorts()
        out = _run("unload", ports)
        self.assertEqual(ports.calls, [("unload", "alpha:7b")])
        self.assertIn("Unloaded alpha:7b", out["msg"])

    def test_an_empty_line_does_nothing(self):
        ports = FakePorts()
        self.assertEqual(_run("   ", ports), {"msg": ""})
        self.assertEqual(ports.calls, [])

    def test_a_question_waits_for_yes_and_no_port_is_touched_before_it(self):
        ports = FakePorts(in_flight=1)
        out = _run("unload", ports)
        self.assertIn("ask", out)
        self.assertEqual(ports.calls, [])
        _run("unload", ports, confirm=True)
        self.assertEqual(ports.calls, [("unload", "alpha:7b")])

    def test_switch_frees_the_old_model_then_preloads_with_the_saved_keep(self):
        ports = FakePorts(loaded="beta:20b", installed=INSTALLED[:1] + INSTALLED[1:])
        _run("switch alpha", ports)
        self.assertEqual(ports.calls, [("unload", "beta:20b"), ("preload", "alpha:7b", "5m")])

    def test_switch_to_a_model_that_spills_asks_and_a_missing_one_never_loads(self):
        ports = FakePorts()
        self.assertIn("ask", _run("switch beta", ports))
        self.assertIn("isn't installed", _run("switch wizard", ports, confirm=True)["msg"])
        self.assertEqual(ports.calls, [])

    def test_keep_loaded_sends_minus_one_and_keep_five_minutes_sends_the_time(self):
        ports = FakePorts()
        _run("keep loaded", ports)
        _run("keep 5m", ports)
        self.assertEqual(ports.calls, [("preload", "alpha:7b", -1), ("preload", "alpha:7b", "5m")])

    def test_test_reuses_the_probe_and_all_skips_what_is_too_big(self):
        ports = FakePorts()
        ports.verdicts["beta:20b"] = "fail"
        _run("test alpha", ports)
        out = _run("test all", ports, confirm=True)
        self.assertEqual([c[1] for c in ports.calls], ["alpha:7b", "alpha:7b", "beta:20b"])
        self.assertEqual(out["msg"], "Passed: alpha:7b. Did not pass: beta:20b.")

    def test_context_and_restart_stay_manual_when_homeport_did_not_start_ollama(self):
        ports = FakePorts()
        self.assertIn("won't restart it", _run("context 32k", ports, confirm=True)["msg"])
        self.assertIn("won't restart it", _run("restart ollama", ports, confirm=True)["msg"])
        self.assertEqual(ports.calls, [])

    def test_context_restarts_through_the_port_when_owned(self):
        ports = FakePorts(owns_ollama=True)
        self.assertIn("ask", _run("context 32k", ports))
        _run("context 32k", ports, confirm=True)
        self.assertEqual(ports.calls, [("restart", "32k")])

    def test_a_port_that_fails_comes_back_as_words(self):
        ports = FakePorts()
        ports.unload = lambda name: (_ for _ in ()).throw(OSError("down"))
        out = _run("unload", ports)
        self.assertIn("didn't work", out["msg"])
        self.assertIsNone(re.search(r"\d", out["msg"]))

    def test_stop_asks_first_and_then_asks_homeport_to_stop(self):
        ports = FakePorts()
        ports.request_stop = lambda: ports.calls.append(("request_stop",))
        self.assertIn("ask", _run("stop", ports))
        self.assertEqual(ports.calls, [])
        self.assertIn("Stopping", _run("stop", ports, confirm=True)["msg"])
        self.assertEqual(ports.calls, [("request_stop",)])

    def test_stop_reaches_homeport_when_ollama_is_down(self):
        ports = FakePorts(state="STOPPED")
        ports.request_stop = lambda: ports.calls.append(("request_stop",))
        self.assertIn("ask", _run("stop", ports))
        self.assertIn("Stopping", _run("stop", ports, confirm=True)["msg"])
        self.assertEqual(ports.calls, [("request_stop",)])

    def test_a_second_command_while_one_runs_is_refused_and_the_lock_frees_after(self):
        ports = FakePorts()
        inner = []
        ports.unload = lambda name: inner.append(_run("help", ports))
        _run("unload", ports)
        self.assertEqual(inner, [{"msg": "Another action is still running."}])
        self.assertIn("Commands:", _run("help", ports)["msg"])


if __name__ == "__main__":
    unittest.main()
