"""Blackbox launcher-guard tests: the real entry points, started as real processes.

The film pass of December 2026 proved the .bat guards' findstr comparison silently misses
paths containing a backslash followed by a dot (findstr regex-interprets the needle even
with /L), so a clone inside this repo's own .ai-context path sailed through setup into a
system folder. findstr is gone from the guards; these tests now run the actual launchers
from a fake system folder whose name starts with a dot, so the guard's behavior - not its
text - is what passes or fails. The Python guard moved to run.py's entry so it also fires
when the venv already exists (the film pass saw a full server run from a system folder).

Every test here starts real processes; AGL_SKIP_REAL_TOOLS=1 skips the module.
"""
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from real_tool import real_tool  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
WIN = sys.platform == "win32"
BAT_GUARD_TEXT = "Homeport is inside a Windows system folder"
PY_GUARD_TEXT = "Homeport cannot set up there"
PS_GUARD_TEXT = "Homeport is inside a Windows system folder"


def _run(args, cwd, env_extra, timeout=90):
    env = dict(os.environ)
    env.update(env_extra)
    return subprocess.run(args, cwd=str(cwd), capture_output=True, text=True,
                          timeout=timeout, env=env)


def _flat(text):
    """Collapse whitespace: PowerShell wraps its error text at the console width."""
    return " ".join(text.split())


def _fake_system_home(tmp, env_var="WINDIR"):
    """A fake system root named with a leading dot, launchers inside System32.

    The path then holds a backslash-dot, the exact sequence findstr regex-misread.
    """
    fake_root = Path(tmp) / ".sys.root"
    blocked = fake_root / "System32" / "homeport"
    blocked.mkdir(parents=True)
    for name in ("run.bat", "setup.bat", "run.ps1"):
        shutil.copy(ROOT / name, blocked / name)
    return fake_root, blocked


@unittest.skipUnless(WIN, "the launchers and the guard are Windows-only")
@real_tool
class BatGuards(unittest.TestCase):
    def test_run_bat_blocks_a_system_folder(self):
        with tempfile.TemporaryDirectory() as tmp:
            fake_root, blocked = _fake_system_home(tmp)
            proc = _run(["cmd", "/c", r".\run.bat"], blocked, {"WINDIR": str(fake_root)})
            out = proc.stdout + proc.stderr
            self.assertIn(BAT_GUARD_TEXT, out)
            self.assertEqual(proc.returncode, 1)

    def test_setup_bat_blocks_a_system_folder(self):
        with tempfile.TemporaryDirectory() as tmp:
            fake_root, blocked = _fake_system_home(tmp)
            proc = _run(["cmd", "/c", r".\setup.bat"], blocked, {"WINDIR": str(fake_root)})
            out = proc.stdout + proc.stderr
            self.assertIn(BAT_GUARD_TEXT, out)
            self.assertEqual(proc.returncode, 1)

    def test_run_bat_blocks_under_program_files_x86(self):
        with tempfile.TemporaryDirectory() as tmp:
            fake_root, blocked = _fake_system_home(tmp)
            proc = _run(["cmd", "/c", r".\run.bat"], blocked, {"WINDIR": os.environ.get("WINDIR", r"C:\Windows"),
                                                            "ProgramFiles(x86)": str(fake_root)})
            self.assertIn(BAT_GUARD_TEXT, proc.stdout + proc.stderr)

    def test_run_bat_blocks_a_case_variant_of_the_root(self):
        with tempfile.TemporaryDirectory() as tmp:
            fake_root, blocked = _fake_system_home(tmp)
            proc = _run(["cmd", "/c", r".\run.bat"], blocked, {"WINDIR": str(fake_root).swapcase()})
            self.assertIn(BAT_GUARD_TEXT, proc.stdout + proc.stderr)

    def test_a_windows_old_style_folder_is_not_blocked(self):
        with tempfile.TemporaryDirectory() as tmp:
            fake_root, _ = _fake_system_home(tmp)
            sibling = Path(tmp) / ".sys.root.old" / "System32" / "homeport"
            sibling.mkdir(parents=True)
            for name in ("run.bat", "setup.bat", "run.ps1"):
                shutil.copy(ROOT / name, sibling / name)
            proc = _run(["cmd", "/c", r".\run.bat"], sibling, {"WINDIR": str(fake_root)})
            out = proc.stdout + proc.stderr
            self.assertNotIn(BAT_GUARD_TEXT, out)
            # past the guard, run.bat falls through to python and fails on the missing run.py
            self.assertIn("run.py", out)


@unittest.skipUnless(WIN, "the launchers and the guard are Windows-only")
@real_tool
class PsGuard(unittest.TestCase):
    def test_run_ps1_blocks_a_system_folder(self):
        with tempfile.TemporaryDirectory() as tmp:
            fake_root, blocked = _fake_system_home(tmp)
            proc = _run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", "run.ps1"],
                        blocked, {"WINDIR": str(fake_root)})
            self.assertIn(PS_GUARD_TEXT, _flat(proc.stdout + proc.stderr))


@unittest.skipUnless(WIN, "the launchers and the guard are Windows-only")
@real_tool
class PythonEntryGuard(unittest.TestCase):
    """run.py's entry guard: fires on every run, venv or not, before any setup starts."""

    def test_run_py_blocks_a_system_folder(self):
        # WINDIR pointed at the repo's parent: this checkout is "inside" it, so the guard must
        # refuse before anything else happens (no venv, no server, no model call).
        proc = _run([sys.executable, "run.py"], ROOT, {"WINDIR": str(ROOT.parent)})
        out = proc.stdout + proc.stderr
        self.assertIn(PY_GUARD_TEXT, out)
        self.assertEqual(proc.returncode, 1)

    def test_run_py_blocks_a_system_folder_from_inside_a_venv(self):
        # The film pass saw a full server run from a system folder because the guard used to
        # live in bootstrap_venv, which run.py skips once the venv exists. A throwaway venv
        # python must be blocked the same way. The venv is built inside the repo tree: this
        # machine refuses venv creation under the Temp folder (WinError 5, measured).
        with tempfile.TemporaryDirectory(prefix=".launcher-guard-", dir=ROOT) as tmp:
            venv = Path(tmp) / "venv"
            subprocess.run([sys.executable, "-m", "venv", str(venv)], check=True, timeout=120,
                           capture_output=True)
            venv_python = venv / "Scripts" / "python.exe"
            proc = _run([str(venv_python), "run.py"], ROOT, {"WINDIR": str(ROOT.parent)})
            out = proc.stdout + proc.stderr
            self.assertIn(PY_GUARD_TEXT, out)
            self.assertEqual(proc.returncode, 1)


if __name__ == "__main__":
    unittest.main()
