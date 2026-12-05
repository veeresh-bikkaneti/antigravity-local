"""With no memory engine the search answers None, and /memory has to say so instead of "nothing found"."""
import unittest
from unittest import mock

from agl.app import agent_code


class MemoryEngineMissing(unittest.TestCase):
    def test_slash_memory_says_the_engine_is_not_available(self):
        view = mock.Mock()
        agent_code._slash_command("/memory ports", "ws", memory_search=lambda query, limit: None,
                                  wiki_dir="wiki", view=view)
        view.memory_unavailable.assert_called_once_with()
        view.memory_results.assert_not_called()

    def test_slash_memory_with_no_hits_still_shows_the_results(self):
        view = mock.Mock()
        agent_code._slash_command("/memory ports", "ws", memory_search=lambda query, limit: [],
                                  wiki_dir="wiki", view=view)
        view.memory_results.assert_called_once_with("ports", [])
        view.memory_unavailable.assert_not_called()


if __name__ == "__main__":
    unittest.main()
