"""The guard itself. sys.audit() fires the hook, so nothing is ever started here."""

import sys
import unittest

import real_tool


def pretend_start():
    sys.audit("subprocess.Popen", "tool", ["tool"], None, None)


class Guard(unittest.TestCase):
    def test_an_unmarked_start_is_refused(self):
        seen = len(real_tool.offences)
        with self.assertRaises(real_tool.RealProcessStart):
            pretend_start()
        del real_tool.offences[seen:]

    def test_a_swallowed_start_still_fails_the_test(self):
        class Sneaky(unittest.TestCase):
            def test_it(self):
                try:
                    pretend_start()
                except Exception:
                    pass

        seen = len(real_tool.offences)
        result = unittest.TestResult()
        Sneaky("test_it").run(result)
        del real_tool.offences[seen:]
        self.assertEqual(len(result.failures), 1)
        self.assertIn("unmarked real process start", result.failures[0][1])

    def test_a_marked_test_may_start(self):
        seen = len(real_tool.offences)
        real_tool._wrap(pretend_start)()
        self.assertEqual(real_tool.offences[seen:], [])


if __name__ == "__main__":
    unittest.main()
