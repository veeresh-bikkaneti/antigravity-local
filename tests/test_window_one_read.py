"""Item 8 (C-5): the banner and the written window value cannot disagree silently.

The window is read twice on purpose (docs/ARCHITECTURE.md "Context window is read live"): once for the
stage 4 banner, once right before the app's config is written, because an install step can run in between
and the model can unload. So the second read is never cached. When it differs from what the banner showed,
the setup run says so and names the value it writes. Fakes only: no Ollama, no real agent.
"""
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import agent_setup as ags  # noqa: E402
from agl.ui import banner  # noqa: E402


def stage4(window, source, env=None):
    """Run the stage 4 banner check once with a fake live read of `window`. Returns the printed lines."""
    ports = mock.MagicMock()
    ports.environ_copy.return_value = {} if env is None else env
    ports.agent_setup.live_window.return_value = (window, source)
    ports.agent_setup.window_target.return_value = (None, None)
    lines = []
    banner.context_check(False, model="m1", base_url="http://h:11434/v1", ports=ports, out=lines.append)
    return lines


class BannerRecordsWhatItShowed(unittest.TestCase):
    def test_the_check_remembers_the_window_it_printed(self):
        stage4(32768, "model")
        self.assertEqual(banner.shown_window(), (32768, "model"))

    def test_an_openai_server_is_never_read_so_nothing_is_remembered(self):
        stage4(32768, "model")
        stage4(0, "x", env={"LOCAL_LLM_BACKEND": "openai"})
        self.assertIsNone(banner.shown_window())


class SecondReadShownWhenItDiffers(unittest.TestCase):
    def run_setup(self, second_window, second_source="default"):
        lines = []
        with tempfile.TemporaryDirectory() as tmp:
            code = ags.run("pi", "m1", "http://h:11434/v1", tmp, config_only=True, home=Path(tmp), environ={},
                           out=lines.append, window_of=lambda *a: (second_window, second_source))
        self.assertEqual(code, 0)
        return lines

    def test_a_second_read_that_differs_names_the_banner_value_and_the_written_value(self):
        stage4(32768, "model")
        lines = self.run_setup(8192, "default")
        self.assertIn("       Context  : the banner showed 32,768 tokens, but Ollama runs 8,192 now. "
                      "The app is told 8,192 (source: default).", lines)

    def test_the_written_value_is_the_second_read_not_the_banner_value(self):
        stage4(32768, "model")
        lines = self.run_setup(8192, "default")
        told = [line for line in lines if "is told" in line]
        self.assertEqual(len(told), 1, lines)
        self.assertIn("8,192", told[0])
        self.assertNotIn("32,768 tokens (source", told[0])

    def test_a_second_read_that_agrees_says_only_the_usual_line(self):
        stage4(8192, "default")
        lines = self.run_setup(8192, "default")
        self.assertIn("       Context  : the app is told 8,192 tokens (source: default).", lines)
        self.assertFalse(any("banner showed" in line for line in lines), lines)

    def test_no_banner_read_means_nothing_to_compare(self):
        stage4(0, "x", env={"LOCAL_LLM_BACKEND": "openai"})  # the check does not apply: nothing remembered
        lines = self.run_setup(8192, "default")
        self.assertIn("       Context  : the app is told 8,192 tokens (source: default).", lines)
        self.assertFalse(any("banner showed" in line for line in lines), lines)


if __name__ == "__main__":
    unittest.main()
