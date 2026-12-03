"""The localhost fix lives in config.py: the default is 127.0.0.1, a user's own OLLAMA_API_BASE is kept as typed."""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from agl.app import server  # noqa: E402
from agl.platform import config  # noqa: E402


class OllamaDefaults(unittest.TestCase):
    def test_default_base_is_loopback_ip(self):
        self.assertEqual(config.OLLAMA_BASE_URL, "http://127.0.0.1:11434")

    def test_users_own_base_is_returned_unchanged(self):
        self.assertEqual(config.ollama_api_base({"OLLAMA_API_BASE": "http://localhost:11434"}),
                         "http://localhost:11434")

    def test_no_env_gives_the_default(self):
        self.assertEqual(config.ollama_api_base({}), config.OLLAMA_BASE_URL)

    def test_localhost_spelling_still_counts_as_the_default(self):
        self.assertTrue(server.is_default_ollama_url("http://localhost:11434"))


if __name__ == "__main__":
    unittest.main()
