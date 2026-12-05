"""Program lookup for the agent scripts: a relative PATH hit is refused, and on Windows an extensionless
file never beats the .cmd shim next to it (npm installs both `pi` and `pi.cmd`)."""
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from agl.platform import agent_proc

WIN_EXTS = ".CMD;.EXE"


def _touch(path, mode=0o755):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("x", encoding="utf-8")
    os.chmod(path, mode)
    return path


class ProgramLookupTests(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.root = Path(self._tmp.name)
        self._old_cwd = os.getcwd()
        self.addCleanup(os.chdir, self._old_cwd)

    def _env(self, path_entries):
        return mock.patch.dict(os.environ, {"PATH": os.pathsep.join(str(p) for p in path_entries),
                                            "PATHEXT": WIN_EXTS})

    def test_relative_path_hit_is_refused(self):
        # A relative PATH entry means "whatever folder you are in": a project could plant bin\pi.cmd.
        _touch(self.root / "bin" / "pi.CMD")
        os.chdir(self.root)
        with self._env(["bin"]):
            self.assertIsNone(agent_proc.which("pi"))

    @unittest.skipUnless(os.name == "nt", "PATHEXT lookup is a Windows rule")
    def test_cwd_shim_is_refused_and_absolute_path_wins(self):
        # A pi.CMD in the current folder is refused, and the folder-by-folder search after it must still
        # prefer the .cmd shim over an extensionless file in an earlier PATH folder.
        _touch(self.root / "work" / "pi.CMD")
        os.chdir(self.root / "work")
        earlier = self.root / "earlier"
        global_dir = self.root / "global"
        _touch(earlier / "pi", mode=0o755)
        _touch(global_dir / "pi.CMD")
        with self._env([earlier, global_dir]):
            found = agent_proc.which("pi")
        self.assertIsNotNone(found)
        self.assertEqual(Path(found).resolve(), (global_dir / "pi.CMD").resolve())

    @unittest.skipUnless(os.name == "nt", "PATHEXT lookup is a Windows rule")
    def test_extensionless_file_does_not_beat_the_cmd_shim(self):
        earlier = self.root / "earlier"
        later = self.root / "later"
        _touch(earlier / "pi", mode=0o755)  # the bash shim npm writes next to the .cmd
        _touch(later / "pi.CMD")
        with self._env([earlier, later]):
            found = agent_proc.which("pi")
        self.assertIsNotNone(found)
        self.assertEqual(Path(found).resolve(), (later / "pi.CMD").resolve())

    def test_missing_program_is_none(self):
        with self._env([self.root / "empty"]):
            self.assertIsNone(agent_proc.which("pi"))


if __name__ == "__main__":
    unittest.main()
