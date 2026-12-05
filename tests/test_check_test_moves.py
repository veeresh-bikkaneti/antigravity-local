"""The R13 guard lets a test call follow its function to a new module, and nothing else.

We feed it small hand-written diffs, so no git and no real process is needed.
"""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import check_test_moves  # noqa: E402

NEW_SOURCE = "import shell\nfrom agl.app import homeport\n"


def flagged(removed, added):
    """The lines the guard objects to when one hunk swaps `removed` for `added`."""
    diff = ["diff --git a/tests/test_x.py b/tests/test_x.py", "--- a/tests/test_x.py",
            "+++ b/tests/test_x.py", "@@ -1 +1 @@", "-import run", "+import shell",
            "@@ -9 +9 @@", *("-" + line for line in removed), *("+" + line for line in added)]
    return check_test_moves.offenders("\n".join(diff), lambda path: NEW_SOURCE)[1]


class ModulePathOfACall(unittest.TestCase):
    def test_only_the_module_path_changed(self):
        self.assertEqual(flagged(["    self.assertEqual(run.main(['a']), 0)"],
                                 ["    self.assertEqual(shell.main(['a']), 0)"]), [])

    def test_a_longer_new_home_is_fine_too(self):
        self.assertEqual(flagged(["    run.main([])"], ["    homeport.cli.main([])"]), [])

    def test_a_changed_assertion_is_flagged(self):
        self.assertEqual(len(flagged(["    self.assertEqual(run.main([]), 0)"],
                                     ["    self.assertNotEqual(shell.main([]), 0)"])), 1)

    def test_a_changed_argument_is_flagged(self):
        self.assertEqual(len(flagged(["    self.assertEqual(run.main([]), 0)"],
                                     ["    self.assertEqual(shell.main([]), 1)"])), 1)

    def test_a_changed_string_that_looks_like_a_call_is_flagged(self):
        self.assertEqual(len(flagged(['    self.assertEqual(text, "run.main()")'],
                                     ['    self.assertEqual(text, "shell.main()")'])), 1)

    def test_swapping_the_object_under_test_is_flagged(self):
        self.assertEqual(len(flagged(["    self.assertTrue(good.ok())"],
                                     ["    self.assertTrue(bad.ok())"])), 1)

    def test_one_new_line_cannot_cover_two_old_ones(self):
        self.assertEqual(len(flagged(["    run.main([])", "    run.main([])"],
                                     ["    shell.main([])"])), 1)

    def test_a_deleted_call_is_flagged(self):
        self.assertEqual(len(flagged(["    run.main([])"], [])), 1)


if __name__ == "__main__":
    unittest.main()
