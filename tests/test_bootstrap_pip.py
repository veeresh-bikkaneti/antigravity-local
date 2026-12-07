"""The venv bootstrap never upgrades pip itself (a kill mid-swap can leave a venv with no pip) and skips the
shared pip cache. No real processes."""
import subprocess
import unittest
from types import SimpleNamespace
from unittest import mock

import agl.app.bootstrap as bootstrap


class FakeProcess:
    CalledProcessError = subprocess.CalledProcessError
    TimeoutExpired = subprocess.TimeoutExpired
    DEVNULL = subprocess.DEVNULL

    def __init__(self):
        self.calls = []

    def check_call(self, cmd, **kwargs):
        self.calls.append((cmd, kwargs))
        if "-c" in cmd:  # the "import google.antigravity" probe: fail so the install branch runs
            raise subprocess.CalledProcessError(1, cmd)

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
    return [cmd for cmd, _ in process.calls if "--upgrade" in cmd]


class FirstRunInstall(unittest.TestCase):
    def test_pip_is_never_upgraded_so_it_is_never_killed_mid_swap(self):
        process = FakeProcess()
        run_bootstrap(process)
        self.assertEqual(upgrade_calls(process), [])

    def test_the_requirements_install_skips_the_shared_http_cache_too(self):
        process = FakeProcess()
        run_bootstrap(process)
        cmds = [cmd for cmd, _ in process.calls if "-r" in cmd]
        self.assertEqual(len(cmds), 1)
        self.assertIn("--no-cache-dir", cmds[0])

    def test_first_run_installs_the_requirements_and_relaunches(self):
        process = FakeProcess()
        exit_, _ = run_bootstrap(process)
        self.assertIsNotNone(exit_, "bootstrap must reach the relaunch")
        self.assertTrue(any("-r" in cmd for cmd, _ in process.calls), "requirements install skipped")


if __name__ == "__main__":
    unittest.main()
