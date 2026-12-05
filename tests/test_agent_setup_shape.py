"""Shape guard for agent_setup.py: the root shell stays thin.

Lane C slims the file, then removes the expectedFailure mark.
"""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from shell_shape import shape_problems  # noqa: E402


class AgentSetupShellShape(unittest.TestCase):
    @unittest.expectedFailure
    def test_the_shell_is_thin(self):
        self.assertEqual(shape_problems("agent_setup.py"), [])


if __name__ == "__main__":
    unittest.main()
