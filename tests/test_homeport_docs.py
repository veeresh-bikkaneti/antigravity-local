"""The Homeport guide and the run.py lines in README, FLOWS and the site (DONE LIST rows 20 and 21)."""
import pathlib
import unittest

from agl.app import homeport_life
from agl.core import homeport_commands

ROOT = pathlib.Path(__file__).resolve().parent.parent
# The fixed words run.py prints, up to the address.
LINE = homeport_life.ADDRESS_LINE.split("{url}")[0].strip()


def read(rel):
    return (ROOT / rel).read_text(encoding="utf-8")


class HomeportGuide(unittest.TestCase):
    def test_the_guide_names_every_command_and_way_to_run(self):
        guide = read("docs/HOMEPORT.md")
        for command in homeport_commands.COMMANDS:
            self.assertIn(f"`{command}", guide, command)
        for words in ("python homeport.py --once", "python homeport.py --deck", "python homeport.py stop",
                      "--monitor", "--no-monitor", "11435", "11436", "127.0.0.1", "record_prompts",
                      "Start at login", "knownfolderid"):
            self.assertIn(words, guide, words)


class RunSaysHomeport(unittest.TestCase):
    def test_readme_flows_and_site_describe_the_line_and_both_flags(self):
        for rel in ("README.md", "docs/FLOWS.md", "site/index.html"):
            text = read(rel)
            for words in (LINE, "--monitor", "--no-monitor"):
                self.assertIn(words, text, f"{rel}: {words}")

    def test_readme_links_the_guide(self):
        self.assertIn("docs/HOMEPORT.md", read("README.md"))


if __name__ == "__main__":
    unittest.main()
