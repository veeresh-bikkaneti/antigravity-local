"""Shape guard for probe.py: the root shell stays thin (at most 120 lines, no function over 15 lines)."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from shell_shape import shape_problems  # noqa: E402


class ProbeShellShape(unittest.TestCase):
    def test_the_shell_is_thin(self):
        self.assertEqual(shape_problems("probe.py"), [])


if __name__ == "__main__":
    unittest.main()
