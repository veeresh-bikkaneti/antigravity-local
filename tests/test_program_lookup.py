"""A cloned project must not get to choose which git, node or pi we run.

Windows looks in the current folder for a program before PATH, so a planted `pi.cmd` would win.
"""

import importlib
import os
import tempfile
import unittest
from unittest import mock

import agl
from agl.core.agent_config import AgentSetupError
from agl.platform import agent_proc

SWITCH = "NoDefaultCurrentDirectoryInExePath"
PLANTED = os.path.join(os.curdir, "pi.CMD")


def _program(folder, name):
    path = os.path.join(folder, name)
    with open(path, "w", encoding="utf-8") as f:
        f.write("stub")
    os.chmod(path, 0o755)
    return path


class CurrentFolderSearchIsOff(unittest.TestCase):
    def test_importing_agl_switches_it_off(self):
        with mock.patch.dict(os.environ):
            os.environ.pop(SWITCH, None)
            importlib.reload(agl)
            self.assertEqual(os.environ.get(SWITCH), "1")


class WhichSkipsTheCurrentFolder(unittest.TestCase):
    def _which(self, hit, path=""):
        with mock.patch.dict(os.environ, {"PATH": path, "PATHEXT": ".CMD"}), \
                mock.patch("shutil.which", return_value=hit):
            return agent_proc.which("pi")

    def test_a_planted_hit_is_refused(self):
        self.assertIsNone(self._which(PLANTED))

    def test_the_real_program_on_path_wins(self):
        with tempfile.TemporaryDirectory() as folder:
            real = _program(folder, "pi.CMD")
            self.assertEqual(self._which(PLANTED, folder), real)

    def test_relative_path_entries_are_ignored(self):
        self.assertIsNone(self._which(PLANTED, os.curdir))

    def test_a_normal_hit_passes_through(self):
        hit = os.path.join(os.sep + "tools", "pi")
        self.assertEqual(self._which(hit), hit)

    def test_launch_never_runs_the_planted_hit(self):
        seen = []
        with mock.patch.dict(os.environ, {"PATH": ""}), mock.patch("shutil.which", return_value=PLANTED):
            with self.assertRaises(AgentSetupError):
                agent_proc.launch("pi", "qwen2.5:14b", "ws", call_fn=lambda cmd, **kw: seen.append(cmd) or 0)
        self.assertEqual(seen, [])


if __name__ == "__main__":
    unittest.main()
