"""RC-08 and RC-36 for Homeport's pass-through and rewire.

Fakes only: the relay server is replaced by a recorder and no socket, process or network call starts.
"""
import types
import unittest
from unittest import mock

import homeport
from agl.app import homeport_ops, homeport_serve
from agl.platform import homeport_log, relay_server


def _fake_ports(rows):
    return types.SimpleNamespace(
        ollama=types.SimpleNamespace(loaded_models=lambda *a, **k: list(rows)),
        begin=lambda: None,
    )


class LiveWindow(unittest.TestCase):
    """RC-08: the relay reads the loaded model's window on each request, not once at start."""

    def test_a_window_change_after_start_reaches_the_next_request(self):
        rows = [{"name": "demo:7b", "context_length": 4096}]
        captured = {}

        def record(port, upstream, window, **kwargs):
            captured["window"] = window
            return object(), 11435

        with mock.patch.object(relay_server, "serve", record):
            homeport_serve.start_relay(_fake_ports(rows), homeport._host(), homeport_log.Tracker(), lambda *_: None)

        window = captured["window"]
        self.assertTrue(callable(window), "relay_server.serve must get a callable, not a number fixed at start")
        self.assertEqual(window(), 4096)
        rows[0]["context_length"] = 32768  # the user loads a 32K window while the pass-through runs
        self.assertEqual(window(), 32768)


class RewireWithoutAModel(unittest.TestCase):
    """RC-36: rewire must not index an empty loaded-model list (IndexError at the old homeport.py:269)."""

    def _rewire(self, rows, configured):
        written = []
        host = types.SimpleNamespace(
            base="http://127.0.0.1:11434", configured_model=lambda: configured,
            server=types.SimpleNamespace(HOST="127.0.0.1"),
            write_config=lambda name, model, url: written.append((name, model, url)) or types.SimpleNamespace(changed=True))
        live = types.SimpleNamespace(port=11435)
        with mock.patch.object(homeport_ops.homeport_facts, "saved_state", lambda host: {}):
            result = homeport_ops.rewire(host, _fake_ports(rows), live, "pi")
        return result, written

    def test_nothing_loaded_and_no_configured_model_returns_none_and_writes_nothing(self):
        result, written = self._rewire([], configured=None)
        self.assertIsNone(result)
        self.assertEqual(written, [])

    def test_nothing_loaded_uses_the_configured_model(self):
        result, written = self._rewire([], configured="qwen:7b")
        self.assertTrue(result)
        self.assertEqual(written, [("pi", "qwen:7b", "http://127.0.0.1:11435/v1")])

    def test_a_loaded_model_is_used_before_the_configured_one(self):
        result, written = self._rewire([{"name": "demo:7b"}], configured="qwen:7b")
        self.assertEqual(written[0][1], "demo:7b")


if __name__ == "__main__":
    unittest.main()
