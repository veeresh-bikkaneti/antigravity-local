"""The code agent's /wiki reads pages inside the wiki folder only, the same as `memory wiki` does."""
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from agl.app import agent_code


class WikiCommand(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        root = Path(self.tmp.name)
        self.wiki = root / "wiki"
        self.wiki.mkdir()
        (self.wiki / "ports.md").write_text("ports page", encoding="utf-8")
        (root / "secret.md").write_text("not for the wiki", encoding="utf-8")
        self.view = mock.Mock()

    def run_wiki(self, line):
        agent_code._slash_command(line, "ws", memory_search=None, wiki_dir=self.wiki, view=self.view)

    def test_a_topic_inside_the_wiki_is_shown(self):
        """Regression pin: this passed on the old code too. It guards the happy path of the fix."""
        self.run_wiki("/wiki ports")
        self.view.wiki_page.assert_called_once_with("ports", "ports page")

    def test_a_part_of_a_name_finds_the_page(self):
        """Regression pin: this passed on the old code too. It keeps partial-name lookup working."""
        self.run_wiki("/wiki port")
        self.view.wiki_page.assert_called_once_with("ports", "ports page")

    def test_a_topic_that_climbs_out_of_the_wiki_is_missing_not_read(self):
        for topic in ("../secret", "..\\secret", "../wiki/../secret"):
            with self.subTest(topic=topic):
                self.view.reset_mock()
                self.run_wiki("/wiki " + topic)
                self.view.wiki_page.assert_not_called()
                self.view.wiki_missing.assert_called_once_with(topic)

    def test_an_absolute_path_is_missing_not_read(self):
        outside = str(Path(self.tmp.name) / "secret")
        self.run_wiki("/wiki " + outside)
        self.view.wiki_page.assert_not_called()
        self.view.wiki_missing.assert_called_once_with(outside)


if __name__ == "__main__":
    unittest.main()
