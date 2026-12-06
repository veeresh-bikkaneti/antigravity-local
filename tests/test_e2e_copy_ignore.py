"""The e2e local copy skips generated and per-run folders, so it never copies a worktree tree or a temp tree."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import e2e  # noqa: E402


class CopyIgnoreList(unittest.TestCase):
    def test_skips_first_run_verify_worktrees_and_claude_tmp(self):
        for name in (".first-run-verify", ".worktrees", ".claude-tmp"):
            self.assertIn(name, e2e.COPY_IGNORE)


if __name__ == "__main__":
    unittest.main()
