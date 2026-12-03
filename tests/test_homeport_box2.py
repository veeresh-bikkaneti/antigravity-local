"""Box 2: reindex, rewire, log, get, argument completion, real tiles, and run.py's --project. Fakes only."""
import argparse
import json
import tempfile
import types
import unittest
from pathlib import Path
from unittest import mock

import homeport
from agl.app import homeport_actions
from agl.app import homeport_life as life_app
from agl.core import homeport_commands as hc
from agl.core import homeport_tiles as tiles
from agl.core import homeport_view
from agl.platform import homeport_life as plat

FACTS = {"state": "IDLE", "in_flight": 0, "loaded": "qwen:7b", "owns_ollama": False, "project": "p",
         "pass_port": 11437, "installed": [{"name": "qwen:7b", "fit": "gpu"}, {"name": "big:70b", "fit": "too big"}],
         "plan": lambda tag: {"ok": True, "raw": "size: 2.0 GB; free disk: 90 GB"}}


def _ports(calls, **facts):
    def note(name, value=None):
        return lambda *args: calls.append((name, *args)) or value

    return types.SimpleNamespace(facts=lambda: dict(FACTS, **facts), reindex=note("reindex", True),
                                 rewire=note("rewire", True), pull=note("pull"),
                                 read_log=note("log", {"path": "~/x.log", "lines": ["one"]}))


def _run(line, calls, confirm=False, **facts):
    return homeport_actions.run(line, confirm, ports=_ports(calls, **facts))


class Reindex(unittest.TestCase):
    def test_it_rebuilds_without_asking_and_says_whether_it_worked(self):
        calls = []
        self.assertIn("rebuilt", _run("reindex", calls)["msg"])
        self.assertEqual(calls, [("reindex",)])
        for failing in (lambda: False, mock.Mock(side_effect=OSError)):
            ports = _ports([])
            ports.reindex = failing
            self.assertIn("didn't", homeport_actions.run("reindex", False, ports=ports)["msg"])

    def test_without_a_project_it_says_how_to_get_one(self):
        calls = []
        self.assertIn("--project", _run("reindex", calls, project=None)["msg"])
        self.assertEqual(calls, [])


class Rewire(unittest.TestCase):
    def test_it_asks_first_and_shows_the_actual_port(self):
        calls = []
        ask = _run("rewire pi", calls)
        self.assertIn("http://127.0.0.1:11437/v1", ask["raw"])
        self.assertEqual(calls, [])
        _run("rewire pi", calls, confirm=True)
        self.assertEqual(calls, [("rewire", "pi")])

    def test_it_refuses_what_it_cannot_point(self):
        for line, facts in (("rewire codex", {}), ("rewire pi", {"pass_port": None}), ("rewire pi", {"loaded": None})):
            calls = []
            self.assertNotIn("ask", _run(line, calls, True, **facts))
            self.assertEqual(calls, [])

    def test_the_writer_gets_the_pass_through_url(self):
        seen = {}

        def write(name, model, base_url):
            seen.update(name=name, model=model, url=base_url)
            return types.SimpleNamespace(changed=True)

        self.assertTrue(homeport._rewire(write, "pi", "m:1", 11437))
        self.assertEqual(seen, {"name": "pi", "model": "m:1", "url": "http://127.0.0.1:11437/v1"})

    def test_the_real_writer_keeps_a_backup_and_the_tile_reads_the_result(self):
        with tempfile.TemporaryDirectory() as folder:
            def real(name, model, base_url):
                return homeport.agent_setup.write_config(name, model, base_url, home=folder)

            homeport._rewire(real, "opencode", "m:1", 11437)
            first = next(Path(folder).rglob("opencode.json"))
            homeport._rewire(real, "opencode", "m:1", 11499)
            self.assertIn("127.0.0.1:11499/v1", first.read_text(encoding="utf-8"))
            self.assertTrue(list(Path(folder).rglob("opencode.json.bak-antigravity-local")))
            texts = {"opencode": [first.read_text(encoding="utf-8")], "pi": [None]}
            self.assertEqual(tiles.agent_rows(texts, 11499), [{"name": "opencode", "wired": True}])
            self.assertEqual(tiles.agent_rows(texts, 11437), [{"name": "opencode", "wired": False}])


class Log(unittest.TestCase):
    def test_at_most_fifty_lines_and_no_home_path(self):
        home = "C:" + chr(92) + "Users" + chr(92) + "someone"
        text = chr(10).join(f"{n} {home}/x" for n in range(80))
        got = tiles.log_tail(home + "/logs/run.log", text, home)
        self.assertEqual(len(got["lines"]), 50)
        self.assertEqual(got["path"], "~/logs/run.log")
        self.assertNotIn("someone", json.dumps(got))

    def test_the_command_returns_the_path_and_lines_without_asking(self):
        reply = _run("log", [])
        self.assertIn("~/x.log", reply["msg"])
        self.assertEqual(reply["log"]["lines"], ["one"])
        message, _ = homeport._deck_command("log", None, _ports([]))
        self.assertIn("one", message)


class Get(unittest.TestCase):
    def test_it_always_asks_with_size_and_free_disk_and_never_pulls_on_no(self):
        calls = []
        self.assertEqual(_run("get llama:8b", calls)["raw"], "size: 2.0 GB; free disk: 90 GB")
        homeport._deck_command("n", "get llama:8b", _ports(calls))
        self.assertEqual(calls, [])
        _run("get llama:8b", calls, confirm=True)
        self.assertEqual(calls, [("pull", "llama:8b")])

    def test_bad_names_installed_models_and_a_full_disk_never_pull(self):
        def full(tag):
            return {"ok": False, "why": "Not enough free disk.", "raw": ""}

        for line, facts in (("get", {}), ("get --help", {}), ("get a..b", {}), ("get qwen:7b", {}),
                            ("get llama:8b", {"plan": full})):
            calls = []
            self.assertNotIn("ask", _run(line, calls, True, **facts), line)
            self.assertEqual(calls, [], line)

    def test_the_plan_gives_size_and_free_disk_or_says_not_reported(self):
        def disk():
            return 90.0, 500.0

        plan = homeport._pull_plan("a:1", resolve=lambda tag, size: {"gb": 2.0, "source": "estimate"}, disk=disk)
        self.assertTrue(plan["ok"])
        self.assertIn("2.0 GB", plan["raw"])
        self.assertIn("90 GB", plan["raw"])
        self.assertIn("not reported", homeport._pull_plan("a:1", resolve=lambda *a: None, disk=disk)["raw"])
        self.assertFalse(homeport._pull_plan("a:1", resolve=lambda *a: None, disk=lambda: (None, None))["ok"])

    def test_the_download_starts_through_the_detached_helper(self):
        calls = []
        plat.start_pull("a:1", popen=lambda cmd, **kw: calls.append(cmd) or types.SimpleNamespace(pid=1))
        self.assertEqual(calls, [["ollama", "pull", "a:1"]])


class Completion(unittest.TestCase):
    def test_arguments_complete_from_the_view_choices(self):
        choices = hc.choices(FACTS["installed"], ["pi"])
        self.assertEqual(hc.complete("context ", choices), ["context 16k", "context 32k", "context 64k", "context 128k"])
        self.assertEqual(hc.complete("switch ", choices), ["switch qwen:7b", "switch big:70b"])
        self.assertEqual(hc.complete("rewire ", choices), ["rewire pi"])
        self.assertEqual(hc.complete("get ", choices), [])

    def test_the_deck_completes_on_tab_and_the_view_carries_choices(self):
        ports = _ports([])
        ports.choices = lambda: hc.choices(FACTS["installed"], [])
        message, pending = homeport._deck_command("context 1" + chr(9), None, ports)
        self.assertIn("context 128k", message)
        self.assertIsNone(pending)
        view = homeport_view.build({"installed": FACTS["installed"], "agents": []})
        self.assertEqual(view["choices"]["switch"], ["qwen:7b", "big:70b"])
        self.assertEqual([m["name"] for m in view["models"]], ["qwen:7b", "big:70b"])

    def test_every_command_is_built(self):
        self.assertFalse(hasattr(hc, "NOT_BUILT_MSG"))
        self.assertEqual(set(hc.COMMANDS) - set(hc.DECIDERS), set())


class Tiles(unittest.TestCase):
    def test_window_band_checkpoint_and_agents_from_real_readings(self):
        text = chr(10).join(["## Done", "- a", "- b", "## Next", "- ship it", "- rest"])
        got = tiles.build({"window": 32768, "checkpoint": tiles.progress(text),
                           "agents": [{"name": "pi", "wired": True}]})
        self.assertEqual((got["window"]["raw"], got["window"]["band"]), ("32768 tokens", "amber"))
        self.assertEqual(got["checkpoint"]["raw"], "2 done; next: ship it")
        self.assertIn("pi", got["agents"]["raw"])

    def test_no_tile_without_data(self):
        self.assertEqual(tiles.build({}), {})
        self.assertEqual(tiles.build({"window": None, "checkpoint": None, "agents": []}), {})


class RunPassesProject(unittest.TestCase):
    def _spawned(self, **extra):
        from homeport_fakes import FakeLife
        life = FakeLife()
        ports = types.SimpleNamespace(homeport=life, owned_ollama_pid=None, open_browser=life.open_browser,
                                      time=types.SimpleNamespace(sleep=lambda s: None), **extra)
        args = argparse.Namespace(monitor=False, no_monitor=False, workspace=None)
        life_app.after_step_2(args, None, ports=ports, out=lambda *_: None)
        return [call for call in life.calls if call[0] == "spawn"][0][1]

    def test_the_started_homeport_gets_the_project(self):
        self.assertEqual(self._spawned(homeport_project=lambda workspace: "proj"), ("--background", "--project", "proj"))

    def test_the_real_ports_resolve_the_folder_run_py_was_started_from(self):
        import run
        with tempfile.TemporaryDirectory() as folder, mock.patch("os.getcwd", lambda: folder):
            self.assertEqual(run.build_ports().homeport_project(None), str(Path(folder).resolve()))


if __name__ == "__main__":
    unittest.main()
