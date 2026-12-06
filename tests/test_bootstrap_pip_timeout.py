"""The venv bootstrap's pip self-upgrade has a time limit and never blocks first run. No real processes."""
import subprocess
import unittest
from types import SimpleNamespace
from unittest import mock

import agl.app.bootstrap as bootstrap


class FakeProcess:
    CalledProcessError = subprocess.CalledProcessError
    TimeoutExpired = subprocess.TimeoutExpired
    DEVNULL = subprocess.DEVNULL

    def __init__(self, upgrade_error=None):
        self.calls = []
        self.upgrade_error = upgrade_error

    def check_call(self, cmd, **kwargs):
        self.calls.append((cmd, kwargs))
        if "-c" in cmd:  # the "import google.antigravity" probe: fail so the install branch runs
            raise subprocess.CalledProcessError(1, cmd)
        if "--upgrade" in cmd and self.upgrade_error is not None:
            raise self.upgrade_error

    def call(self, cmd, **kwargs):
        return 0


def run_bootstrap(process):
    ports = SimpleNamespace(
        stage=lambda *a: None, process=process, IS_WIN=False,
        PROJECT_DIR="proj", VENV_DIR="proj/venv", VENV_PYTHON="proj/venv/bin/python",
        script_path="proj/run.py",
    )
    out = mock.Mock()
    relaunch = None
    with mock.patch.object(bootstrap.os.path, "exists", return_value=True), \
            mock.patch.object(bootstrap.os, "execv", side_effect=SystemExit(0)):
        try:
            bootstrap.bootstrap_venv(ports=ports, out=out)
        except SystemExit as e:
            relaunch = e
    return relaunch, out


def upgrade_calls(process):
    return [kw for cmd, kw in process.calls if "--upgrade" in cmd]


class PipSelfUpgradeTimeLimit(unittest.TestCase):
    def test_the_self_upgrade_passes_a_time_limit(self):
        process = FakeProcess()
        run_bootstrap(process)
        kwargs = upgrade_calls(process)
        self.assertEqual(len(kwargs), 1)
        self.assertIn("timeout", kwargs[0])
        self.assertTrue(0 < kwargs[0]["timeout"] <= 300, kwargs[0])

    def test_the_self_upgrade_skips_the_shared_http_cache(self):
        process = FakeProcess()
        run_bootstrap(process)
        cmds = [cmd for cmd, _ in process.calls if "--upgrade" in cmd]
        self.assertEqual(len(cmds), 1)
        self.assertIn("--no-cache-dir", cmds[0])

    def test_the_requirements_install_skips_the_shared_http_cache_too(self):
        process = FakeProcess()
        run_bootstrap(process)
        cmds = [cmd for cmd, _ in process.calls if "-r" in cmd]
        self.assertEqual(len(cmds), 1)
        self.assertIn("--no-cache-dir", cmds[0])

    def test_a_hung_upgrade_is_skipped_and_first_run_still_installs_and_relaunches(self):
        process = FakeProcess(upgrade_error=subprocess.TimeoutExpired(["pip"], 120))
        exit_, out = run_bootstrap(process)
        self.assertIsNotNone(exit_, "bootstrap must reach the relaunch")
        self.assertTrue(any("-r" in cmd for cmd, _ in process.calls), "requirements install skipped")
        said = " ".join(str(c[0][0]) for c in out.call_args_list)
        self.assertIn("pip", said)

    def test_a_failed_upgrade_does_not_stop_the_install(self):
        process = FakeProcess(upgrade_error=subprocess.CalledProcessError(1, ["pip"]))
        exit_, _ = run_bootstrap(process)
        self.assertIsNotNone(exit_)
        self.assertTrue(any("-r" in cmd for cmd, _ in process.calls))


if __name__ == "__main__":
    unittest.main()
