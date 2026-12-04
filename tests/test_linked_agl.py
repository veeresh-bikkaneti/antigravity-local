"""C5: `<project>/.agl` may be a link (a symlink, or a junction on Windows). We follow it, but never write outside."""

import asyncio
import os
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from agl.app import checkpoint_offer, step_shell  # noqa: E402
from agl.platform import agent_files, step_io  # noqa: E402


def link_folder(target, link):
    """A folder link made without starting a program. Windows junctions need no admin rights."""
    if os.name == "nt":
        import _winapi
        _winapi.CreateJunction(str(target), str(link))
    else:
        os.symlink(target, link, target_is_directory=True)


class LinkedAgl(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name).resolve()
        self.ws, self.outside = root / "project", root / "outside"
        self.ws.mkdir()
        self.outside.mkdir()
        (self.outside / "checkpoint.md").write_text("old notes\n", encoding="utf-8")
        self.lines = []

    def _offer(self):
        checkpoint_offer.offer(self.ws, app="claude", files=agent_files, is_tracked=lambda *_: False,
                               input_fn=lambda _: "y", out=self.lines.append)

    def test_link_inside_the_project_is_followed(self):
        real = self.ws / "notes"
        real.mkdir()
        link_folder(real, self.ws / ".agl")
        step_io.write_checkpoint(self.ws, "hello\n")
        self.assertEqual(step_io.read_checkpoint(self.ws), "hello\n")
        self.assertEqual((real / "checkpoint.md").read_text(encoding="utf-8"), "hello\n")
        self._offer()
        self.assertIn("agl-checkpoint", (real / "checkpoint.md").read_text(encoding="utf-8"))

    def test_link_outside_the_project_is_read_but_never_written(self):
        link_folder(self.outside, self.ws / ".agl")
        self.assertEqual(step_io.read_checkpoint(self.ws), "old notes\n")
        with self.assertRaises(OSError):
            step_io.write_checkpoint(self.ws, "new\n")
        self._offer()
        self.assertEqual((self.outside / "checkpoint.md").read_text(encoding="utf-8"), "old notes\n")
        self.assertEqual([p.name for p in self.outside.iterdir()], ["checkpoint.md"])
        self.assertFalse((self.ws / "CLAUDE.md").exists())
        self.assertIn("outside the project", "\n".join(self.lines))

    def test_step_mode_says_so_and_writes_nothing(self):
        link_folder(self.outside, self.ws / ".agl")
        with mock.patch.object(step_io, "is_tracked", return_value=False):  # the git guard is not under test
            result = asyncio.run(step_shell.handle(
                "/steps add a page", new_agent=None, workspace=self.ws, window=8000,
                ports=SimpleNamespace(step_io=step_io), out=self.lines.append, input_fn=lambda _: "y"))
        self.assertEqual(result, "outside")
        self.assertIn("outside the project", "\n".join(self.lines))


if __name__ == "__main__":
    unittest.main()
