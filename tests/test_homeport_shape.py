"""Shape guard for homeport.py: the root shell stays thin.

Lane A slims the file, then removes the expectedFailure mark.
"""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from shell_shape import shape_problems  # noqa: E402


class HomeportShellShape(unittest.TestCase):
    @unittest.expectedFailure
    def test_the_shell_is_thin(self):
        self.assertEqual(shape_problems("homeport.py"), [])


if __name__ == "__main__":
    unittest.main()
