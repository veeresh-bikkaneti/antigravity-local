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


def flagged(removed, added, path="tests/test_x.py"):
    """The lines the guard objects to when one hunk swaps `removed` for `added`."""
    diff = [f"diff --git a/{path} b/{path}", f"--- a/{path}",
            f"+++ b/{path}", "@@ -1 +1 @@", "-import run", "+import shell",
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


class CallOnASubscript(unittest.TestCase):
    """`args[2]` became `args[2]()` when the code began to pass a callable; the compared value stays put."""

    def test_an_empty_call_on_the_same_subscript_is_fine(self):
        self.assertEqual(flagged(["    self.assertEqual(serve.call_args.args[2], relay.WINDOW)"],
                                 ["    self.assertEqual(serve.call_args.args[2](), relay.WINDOW)"]), [])

    def test_a_changed_expected_value_is_still_flagged(self):
        self.assertEqual(len(flagged(["    self.assertEqual(serve.call_args.args[2], relay.WINDOW)"],
                                     ["    self.assertEqual(serve.call_args.args[2](), 0)"])), 1)

    def test_a_call_with_arguments_is_still_flagged(self):
        self.assertEqual(len(flagged(["    self.assertEqual(args[2], 5)"],
                                     ["    self.assertEqual(args[2](1), 5)"])), 1)

    def test_a_call_inside_a_string_is_still_flagged(self):
        self.assertEqual(len(flagged(['    self.assertEqual(text, "a[0]")'],
                                     ['    self.assertEqual(text, "a[0]()")'])), 1)

    def test_taking_the_call_off_is_still_flagged(self):
        self.assertEqual(len(flagged(["    self.assertEqual(args[2](), 5)"],
                                     ["    self.assertEqual(args[2], 5)"])), 1)


class HarnessScripts(unittest.TestCase):
    """tests/e2e.py is a script, not a unittest file: a plain edit passes, a lost check does not."""

    PRINT = '        print("   |", line.rstrip())'
    ECHO = '        echo("   | " + line.rstrip())'

    def test_a_plain_line_may_change_in_a_harness(self):
        self.assertEqual(flagged([self.PRINT], [self.ECHO], path="tests/e2e.py"), [])

    def test_the_same_edit_in_a_unittest_file_is_flagged(self):
        self.assertEqual(len(flagged([self.PRINT], [self.ECHO])), 1)

    def test_a_lost_assert_raise_except_or_exit_is_flagged_in_a_harness(self):
        for line in ("    assert bases[0] != bases[1], bases", "    raise RuntimeError('x')",
                     "    except OSError:", "    sys.exit(1)", "    fail('no')"):
            with self.subTest(line=line):
                self.assertEqual(len(flagged([line], [], path="tests/e2e.py")), 1)

    def test_only_a_top_level_script_counts_as_a_harness(self):
        for path in ("tests/golden/run_help.py", "tests/test_e2e.py", "tests/notes.txt"):
            with self.subTest(path=path):
                self.assertEqual(len(flagged(["    x = 1"], [], path=path)), 1)


class HarnessAllowList(unittest.TestCase):
    """Only tests/e2e.py gets a pass, and only for print/echo lines and pure moves. Everything else is flagged."""

    E2E = "tests/e2e.py"

    def test_a_guard_constant_in_another_top_level_helper_is_flagged(self):
        for path in ("tests/shell_shape.py", "tests/conftest.py", "tests/env_fakes.py"):
            with self.subTest(path=path):
                self.assertEqual(len(flagged(["MAX_LINES = 120"], [], path=path)), 1)

    def test_a_removed_assertEqual_in_the_harness_is_flagged(self):
        self.assertEqual(len(flagged(["    self.assertEqual(code, 0)"], [], path=self.E2E)), 1)

    def test_a_removed_http_check_in_the_harness_is_flagged(self):
        for line in ("            check(base)", "            check(b)"):
            with self.subTest(line=line):
                self.assertEqual(len(flagged([line], [], path=self.E2E)), 1)

    def test_dropping_check_true_from_a_run_is_flagged(self):
        self.assertEqual(len(flagged(['    subprocess.run(["docker", "build", "."], check=True)'],
                                     ['    subprocess.run(["docker", "build", "."])'], path=self.E2E)), 1)

    def test_a_removed_continuation_line_of_an_assert_is_flagged(self):
        self.assertEqual(len(flagged(['        "the page did not load"'], [], path=self.E2E)), 1)

    def test_a_print_turned_into_echo_is_forgiven(self):
        self.assertEqual(flagged(['        print("   |", line.rstrip())'],
                                 ['        echo("   | " + line.rstrip())'], path=self.E2E), [])

    def test_a_pure_move_is_forgiven_even_when_the_indent_changes(self):
        self.assertEqual(flagged(["    check(base)"], ["        check(base)"], path=self.E2E), [])

    def test_one_added_line_cannot_excuse_two_removed_ones(self):
        self.assertEqual(len(flagged(["    check(base)", "    check(base)"], ["    check(base)"],
                                     path=self.E2E)), 1)


if __name__ == "__main__":
    unittest.main()
