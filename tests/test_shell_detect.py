"""G1: the failure message must name the shell the user is actually in and the exact
commands for that shell (Kenny ran Activate.ps1 inside Command Prompt and got silence)."""
import types
import unittest

import agl.app.agent
from agl.core import shell_detect


class Detect(unittest.TestCase):
    def test_powershell_when_psmodulepath_is_set(self):
        name, launch, activate = shell_detect.windows_shell("win32", {"PSModulePath": "C:\\x"})
        self.assertEqual(name, "PowerShell")
        self.assertEqual(launch, ".\\run.bat")
        self.assertEqual(activate, ".\\venv\\Scripts\\Activate.ps1")

    def test_command_prompt_without_psmodulepath(self):
        name, launch, activate = shell_detect.windows_shell("win32", {})
        self.assertEqual(name, "Command Prompt")
        self.assertEqual(launch, "run.bat")
        self.assertEqual(activate, "venv\\Scripts\\activate.bat")

    def test_not_windows_is_none(self):
        self.assertIsNone(shell_detect.windows_shell("linux", {"PSModulePath": "x"}))
        self.assertIsNone(shell_detect.windows_shell("darwin", {}))


class ExplainIncludesShellHint(unittest.TestCase):
    def test_windows_powershell_hint_is_printed(self):
        ports = types.SimpleNamespace(
            PROJECT_DIR="proj", path_join=lambda *a: "/".join(a),
            runlog=types.SimpleNamespace(log_path=lambda d: d + "/run.log"),
            os=types.SimpleNamespace(environ={"PSModulePath": "C:\\x"}),
            sys=types.SimpleNamespace(platform="win32"))
        lines = []
        agl.app.agent._explain_open_failure(ValueError("boom"), ports=ports, out=lines.append)
        text = "\n".join(lines)
        self.assertIn("PowerShell", text)
        self.assertIn(".\\run.bat", text)


if __name__ == "__main__":
    unittest.main()
