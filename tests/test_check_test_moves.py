"""The R13 guard lets a test call follow its function to a new module, and nothing else.

We feed it small hand-written diffs, so no git and no real process is needed.
"""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import check_test_moves  # noqa: E402

NEW_SOURCE = "import shell\nfrom agl.app import homeport\nfrom agl.app.ports import AppPorts\n"
# the repo as the guard sees it: these dotted names are files, nothing else is
MODULES = {"run", "shell", "good", "bad", "agl", "agl.app", "agl.app.homeport", "agl.app.ports"}


def flagged(removed, added):
    """The lines the guard objects to when one hunk swaps `removed` for `added`."""
    diff = ["diff --git a/tests/test_x.py b/tests/test_x.py", "--- a/tests/test_x.py",
            "+++ b/tests/test_x.py", "@@ -1 +1 @@", "-import run", "+import shell",
            "@@ -9 +9 @@", *("-" + line for line in removed), *("+" + line for line in added)]
    return check_test_moves.offenders("\n".join(diff), lambda path: NEW_SOURCE,
                                      MODULES.__contains__)[1]


class ModulePathOfACall(unittest.TestCase):
    def test_only_the_module_path_changed(self):
        self.assertEqual(flagged(["    self.assertEqual(run.main(['a']), 0)"],
                                 ["    self.assertEqual(shell.main(['a']), 0)"]), [])

    def test_a_longer_new_home_is_fine_too(self):
        self.assertEqual(flagged(["    run.main([])"], ["    homeport.main([])"]), [])

    def test_an_object_inside_a_module_is_not_part_of_the_path(self):
        self.assertEqual(len(flagged(["    run.ledger.record(1)"], ["    shell.record(1)"])), 1)

    def test_an_imported_class_is_not_a_module(self):
        self.assertEqual(len(flagged(["    AppPorts.build()"], ["    shell.build()"])), 1)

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


class ExpectedFailureMark(unittest.TestCase):
    def test_taking_the_mark_off_is_fine(self):
        self.assertEqual(flagged(["    @unittest.expectedFailure"], []), [])

    def test_taking_a_skip_off_another_way_is_still_flagged(self):
        self.assertEqual(len(flagged(["    @unittest.skipIf(WINDOWS, 'why')"], [])), 1)

    def test_a_line_that_only_mentions_the_mark_is_flagged(self):
        self.assertEqual(len(flagged(["    x = '@unittest.expectedFailure'"], [])), 1)


if __name__ == "__main__":
    unittest.main()
