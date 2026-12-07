"""C-4: the GPU profile is probed once per process, not once per window read."""
import unittest

from agl.app import agent_install


class OnceTests(unittest.TestCase):
    def test_the_probe_runs_once_and_its_value_is_reused(self):
        calls = []

        def probe():
            calls.append(1)
            return {"vram_gb": 8}

        read = agent_install.once(probe)
        self.assertEqual(read(), {"vram_gb": 8})
        self.assertEqual(read()["vram_gb"], 8)
        self.assertEqual(len(calls), 1)


if __name__ == "__main__":
    unittest.main()
