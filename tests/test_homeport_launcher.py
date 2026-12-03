"""Tests for the root launcher homeport.py. Ports are fakes and the page server is mocked: no sockets, no processes."""

import os
import tempfile
import types
import unittest
from unittest import mock

import homeport


def isolate_state(test):
    """Point the data folder at a temp one for one test, so serving never touches the real state file."""
    tmp = test.enterContext(tempfile.TemporaryDirectory())
    test.enterContext(mock.patch.dict(os.environ, {"ANTIGRAVITY_LOCAL_HOME": tmp}))


def _fake_ports(saved=None, up=False, rows=()):
    """Fresh fake ports on every call, so one test's overrides never reach another."""
    return types.SimpleNamespace(
        ollama=types.SimpleNamespace(check_service=lambda *a, **k: up,
                                     loaded_models=lambda *a, **k: list(rows),
                                     installed_details=lambda *a, **k: {}),
        gpu=types.SimpleNamespace(read_gpu=lambda *a, **k: {
            "util_pct": None, "vram_used_mb": None, "vram_total_mb": None,
            "temp_c": None, "power_w": None, "source": "none"}),
        store=types.SimpleNamespace(load=lambda *a, **k: dict(saved or {}), save=lambda *a, **k: None),
        begin=lambda: None,
    )


class FakeServer:
    def __init__(self):
        self.shut = False
        self.closed = False

    def shutdown(self):
        self.shut = True

    def server_close(self):
        self.closed = True


class TestOnce(unittest.TestCase):
    def test_once_prints_the_verdict_and_never_serves(self):
        lines = []
        with mock.patch.object(homeport, "_ports", return_value=_fake_ports()), \
                mock.patch.object(homeport.homeport_server, "serve") as serve:
            code = homeport.main(["--once"], out=lines.append)
        self.assertEqual(code, 0)
        serve.assert_not_called()
        self.assertTrue(lines[0].startswith("Stopped."), lines[0])

    def test_once_indents_raw_text_under_its_line(self):
        row = {"name": "demo:7b", "size": 5_000_000_000, "size_vram": 5_000_000_000,
               "context_length": 8192, "expires_at": None}
        lines = []
        with mock.patch.object(homeport, "_ports", return_value=_fake_ports(up=True, rows=[row])), \
                mock.patch.object(homeport.homeport_server, "serve") as serve:
            self.assertEqual(homeport.main(["--once"], out=lines.append), 0)
        serve.assert_not_called()
        self.assertIn("  GPU not reported, load not reported, VRAM not reported of not reported", lines)


class TestServe(unittest.TestCase):
    def setUp(self):
        isolate_state(self)

    def _run(self, argv, saved=None, serve_result=None, serve_side_effect=None):
        lines = []
        fake = FakeServer()
        serve = mock.Mock(return_value=serve_result or (fake, 11436), side_effect=serve_side_effect)
        with mock.patch.object(homeport, "_ports", return_value=_fake_ports(saved)), \
                mock.patch.object(homeport.homeport_server, "serve", serve), \
                mock.patch.object(homeport.homeport_log, "load", return_value=[]), \
                mock.patch.object(homeport.relay_server, "serve", side_effect=OSError("busy")):
            code = homeport.main(argv, out=lines.append, wait=lambda: None)
        return code, lines, serve, fake

    def test_default_prints_loopback_url_and_scans_nineteen_more(self):
        code, lines, serve, fake = self._run([])
        self.assertEqual(code, 0)
        self.assertIn("Homeport on http://127.0.0.1:11436. Ctrl+C stops it.", lines)
        self.assertEqual(serve.call_args.args[0], 11436)
        self.assertEqual(serve.call_args.kwargs["scan"], 19)
        self.assertTrue(fake.shut and fake.closed)

    def test_prints_the_port_actually_used(self):
        _, lines, _, _ = self._run([], serve_result=(FakeServer(), 11438))
        self.assertIn("Homeport on http://127.0.0.1:11438. Ctrl+C stops it.", lines)

    def test_saved_port_is_the_start_and_flag_wins(self):
        _, _, serve, _ = self._run([], saved={"port": 11500})
        self.assertEqual(serve.call_args.args[0], 11500)
        _, _, serve, _ = self._run(["--port", "12000"], saved={"port": 11500})
        self.assertEqual(serve.call_args.args[0], 12000)

    def test_auto_saved_port_falls_back_to_default(self):
        _, _, serve, _ = self._run([], saved={"port": "auto"})
        self.assertEqual(serve.call_args.args[0], 11436)

    def test_all_ports_taken_returns_one_and_names_the_range(self):
        code, lines, _, _ = self._run([], serve_side_effect=OSError("taken"))
        self.assertEqual(code, 1)
        text = " ".join(lines)
        self.assertIn("11436", text)
        self.assertIn("11455", text)


if __name__ == "__main__":
    unittest.main()
