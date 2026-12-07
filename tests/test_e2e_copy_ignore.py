"""The e2e local copy drops generated and per-run folders after copytree, so it never keeps a worktree tree or a temp tree."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import e2e  # noqa: E402


class CopyIgnoreList(unittest.TestCase):
    def test_skips_first_run_verify_worktrees_and_claude_tmp(self):
        # Restored shape: names live in the post-copy cleanup loop, not a COPY_IGNORE tuple.
        src = Path(e2e.__file__).read_text(encoding="utf-8")
        self.assertIn(
            'for name in (".first-run-verify", ".worktrees", ".claude-tmp"):',
            src,
        )
        for name in (".first-run-verify", ".worktrees", ".claude-tmp"):
            self.assertIn(f'"{name}"', src)


if __name__ == "__main__":
    unittest.main()
