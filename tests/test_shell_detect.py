"""G1: the failure message must name both Windows shells and the exact commands for each.
We do not guess which shell the user is in: PSModulePath is set system-wide, so Command Prompt
users see it too (Kenny ran Activate.ps1 inside Command Prompt and got silence)."""
import types
import unittest

import agl.app.agent
from agl.core import shell_detect

POWERSHELL = ("PowerShell", ".\\run.bat", ".\\venv\\Scripts\\Activate.ps1")
COMMAND_PROMPT = ("Command Prompt", "run.bat", "venv\\Scripts\\activate.bat")


def ports_with(platform, environ):
    return types.SimpleNamespace(
        PROJECT_DIR="proj", path_join=lambda *a: "/".join(a),
        runlog=types.SimpleNamespace(log_path=lambda d: d + "/run.log"),
        os=types.SimpleNamespace(environ=environ),
        sys=types.SimpleNamespace(platform=platform))


class Detect(unittest.TestCase):
    def test_windows_gives_both_shells_in_order(self):
        self.assertEqual(shell_detect.windows_shells("win32"), (POWERSHELL, COMMAND_PROMPT))

    def test_not_windows_is_none(self):
        self.assertIsNone(shell_detect.windows_shells("linux"))
        self.assertIsNone(shell_detect.windows_shells("darwin"))


class ShellHintIgnoresEnvironment(unittest.TestCase):
    def test_psmodulepath_does_not_change_the_hint(self):
        with_psmodulepath = agl.app.agent._shell_hint(ports_with("win32", {"PSModulePath": "C:\\x"}))
        without = agl.app.agent._shell_hint(ports_with("win32", {}))
        self.assertEqual(with_psmodulepath, without)
        self.assertEqual(with_psmodulepath, (POWERSHELL, COMMAND_PROMPT))

    def test_no_hint_off_windows(self):
        self.assertIsNone(agl.app.agent._shell_hint(ports_with("linux", {"PSModulePath": "x"})))


class ExplainNamesBothShells(unittest.TestCase):
    def explained(self, platform, environ=None):
        lines = []
        agl.app.agent._explain_open_failure(ValueError("boom"), ports=ports_with(platform, environ or {}),
                                            out=lines.append)
        return "\n".join(lines)

    def test_windows_prints_one_line_per_shell(self):
        text = self.explained("win32")
        self.assertIn("In PowerShell: start again with .\\run.bat (activate: .\\venv\\Scripts\\Activate.ps1).", text)
        self.assertIn("In Command Prompt: start again with run.bat (activate: venv\\Scripts\\activate.bat).", text)

    def test_windows_hint_is_the_same_with_or_without_psmodulepath(self):
        self.assertEqual(self.explained("win32", {"PSModulePath": "C:\\x"}), self.explained("win32", {}))

    def test_no_shell_lines_off_windows(self):
        self.assertNotIn("In PowerShell", self.explained("linux"))
        self.assertNotIn("In Command Prompt", self.explained("linux"))

    def test_log_path_follows_next_step_then_shell_lines(self):
        """The log path sits right under the 'send the log file' sentence; the shell lines come after it."""
        lines = self.explained("win32").splitlines()
        step = next(i for i, line in enumerate(lines) if "Next step:" in line)
        self.assertEqual(lines[step + 1].strip(), "proj/logs/run.log")
        powershell = next(i for i, line in enumerate(lines) if "In PowerShell" in line)
        command_prompt = next(i for i, line in enumerate(lines) if "In Command Prompt" in line)
        self.assertGreater(powershell, step + 1)
        self.assertGreater(command_prompt, step + 1)


if __name__ == "__main__":
    unittest.main()
