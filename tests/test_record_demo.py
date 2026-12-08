"""The pure parts of scripts/record_demo.py. No browser, no ffmpeg, no Ollama: fakes only."""
import importlib.util
import pathlib
import re
import tempfile
import unittest
from unittest import mock

ROOT = pathlib.Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("record_demo", ROOT / "scripts" / "record_demo.py")
demo = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(demo)


def boom(*_args, **_kwargs):
    raise AssertionError("must not get this far")


class Preflight(unittest.TestCase):
    def run_main(self, answers, installed, wanted="m:7b"):
        said = []
        code = demo.main(say=said.append, ask=boom, answers=lambda: answers, installed=lambda: installed,
                         wanted=lambda: wanted, tools=boom, shoot=boom)
        return code, said

    def test_quiet_ollama_is_one_line_and_no_recording(self):
        self.assertEqual(self.run_main(False, {"m:7b"}), (1, [demo.NO_OLLAMA]))

    def test_no_model_is_one_line_and_no_recording(self):
        self.assertEqual(self.run_main(True, set()), (1, [demo.NO_MODEL]))

    def test_current_model_missing_is_one_line(self):
        code, said = self.run_main(True, {"other:7b"})
        self.assertEqual((code, said), (1, [demo.MISSING_MODEL.format(name="m:7b")]))

    def test_no_current_model_is_one_line(self):
        self.assertEqual(self.run_main(True, {"m:7b"}, wanted=""), (1, [demo.NO_PICK]))

    def test_current_model_is_found_with_or_without_latest(self):
        self.assertEqual(demo.pick_model("M", {"m:latest"}), ("m:latest", None))

    def test_a_good_preflight_hands_the_model_to_the_recording(self):
        shot = []
        code = demo.main(say=shot.append, ask=boom, answers=lambda: True, installed=lambda: {"m:7b"},
                         wanted=lambda: "m:7b", tools=lambda ask, say: True,
                         shoot=lambda model, say: shot.append(model) or 0)
        self.assertEqual((code, shot), (0, ["m:7b"]))


class Installs(unittest.TestCase):
    def test_no_means_nothing_is_installed(self):
        said, asked = [], []
        ok = demo.ensure_tool(lambda: False, "Install it?", boom, "It is missing.",
                              lambda q: asked.append(q) or "", said.append)
        self.assertEqual((ok, asked, said), (False, ["Install it? [y/N] "], ["It is missing."]))

    def test_no_terminal_counts_as_no(self):
        def gone(_question):
            raise EOFError
        self.assertFalse(demo.ensure_tool(lambda: False, "Install it?", boom, "x", gone, lambda _line: None))

    def test_yes_installs_then_looks_again(self):
        have = []
        self.assertTrue(demo.ensure_tool(lambda: bool(have), "Install it?", lambda: have.append(1), "x",
                                         lambda _q: "y", boom))

    def test_present_tool_asks_nothing(self):
        self.assertTrue(demo.ensure_tool(lambda: True, "q", boom, "x", boom, boom))


class Video(unittest.TestCase):
    def test_limits_are_sixty_seconds_and_eight_megabytes(self):
        self.assertTrue(demo.fits(60.0, 8_000_000))
        self.assertFalse(demo.fits(60.5, 100))
        self.assertFalse(demo.fits(30.0, 8_000_001))

    def test_quality_drops_until_the_file_fits(self):
        tried = []
        ok = demo.convert(tried.append, lambda: (50.0, 9_000_000 if len(tried) < 3 else 1_000))
        self.assertEqual((ok, tried), (True, list(demo.CRFS[:3])))

    def test_gives_up_when_nothing_fits(self):
        self.assertFalse(demo.convert(lambda _crf: None, lambda: (50.0, 9_000_000)))

    def test_ffmpeg_trims_and_writes_h264_at_720p(self):
        cmd = demo.encode_args("ffmpeg", "in.webm", "out.mp4", 30)
        line = " ".join(cmd)
        for part in ("-t 60", "-c:v libx264", "scale=1280:720", "-crf 30", "yuv420p"):
            self.assertIn(part, line)
        self.assertEqual(cmd[-1], "out.mp4")

    def test_the_prompt_is_fixed(self):
        self.assertEqual(demo.PROMPT, "Write a Python function that reverses a string.")
        self.assertEqual(demo.chat_body("m")["messages"], [{"role": "user", "content": demo.PROMPT}])

    def test_the_music_credit_leaves_with_the_old_video(self):
        page = 'a\n      <p class="credit">Music: "x" (<a href="y">z</a>), CC BY 4.0.</p>\n    </section>\n'
        self.assertEqual(demo.drop_credit(page), "a\n    </section>\n")


class Recording(unittest.TestCase):
    """record() with Homeport, Ollama and the browser faked out."""

    def test_a_homeport_that_comes_up_late_is_stopped(self):
        saved = {"pid": 4242, "page_port": 1}
        states = iter([None, None, None, saved])  # nothing there at first, then it arrives
        stopped = []
        with mock.patch.object(demo.life, "read_state", lambda: next(states, saved)), \
                mock.patch.object(demo.life, "request_stop", lambda s: stopped.append(s) or True), \
                mock.patch.object(demo.life_app, "ensure", lambda *_a, **_k: None), \
                mock.patch.object(demo.time, "sleep", lambda _s: None):
            self.assertEqual(demo.record("m", lambda _line: None), 1)
        self.assertEqual(stopped, [saved])

    def test_a_homeport_that_never_shows_up_gets_one_line(self):
        said = []
        with mock.patch.object(demo.life, "read_state", lambda: None), \
                mock.patch.object(demo.life, "request_stop", boom), \
                mock.patch.object(demo.life_app, "ensure", lambda *_a, **_k: None), \
                mock.patch.object(demo.time, "sleep", lambda _s: None):
            self.assertEqual(demo.record("m", said.append), 1)
        self.assertEqual(said, [demo.STILL_COMING])

    def test_a_test_still_running_blocks_publishing(self):
        page = mock.MagicMock()
        page.get_by_text.return_value.first.wait_for.side_effect = TimeoutError("still going")
        said, published = [], []
        with tempfile.TemporaryDirectory(dir=ROOT) as work, \
                mock.patch.object(demo, "WORK", pathlib.Path(work)), \
                mock.patch.object(demo, "_running", lambda: True), \
                mock.patch.object(demo.life_app, "ensure", lambda *_a, **_k: "http://127.0.0.1:1"), \
                mock.patch.object(demo.life, "read_state", lambda: {"pass_port": 2}), \
                mock.patch.object(demo.ollama, "preload", lambda *_a: None), \
                mock.patch.object(demo.ollama, "chat_json", lambda *_a, **_k: None), \
                mock.patch.object(demo, "_film", lambda _url, send, say: demo._drive(page, send, say)), \
                mock.patch.object(demo, "_publish", lambda *_a: published.append(1) or 0):
            code = demo.record("m", said.append)
        self.assertEqual((code, published, said[-1]), (1, [], demo.TEST_RUNNING))


class WatchSection(unittest.TestCase):
    def setUp(self):
        page = (ROOT / "site" / "index.html").read_text(encoding="utf-8")
        self.watch = re.search(r'<section class="watch".*?</section>', page, re.S).group(0)

    def test_video_and_poster_exist(self):
        found = re.findall(r'(?:src|poster)="(media/[^"]+)"', self.watch)
        found = [name for name in found if not name.endswith(".vtt")]
        self.assertEqual(sorted(set(found)), ["media/brag.jpg", "media/brag.mp4", "media/walk.jpg", "media/walk.mp4"])
        for name in found:
            self.assertTrue((ROOT / "site" / "public" / name).is_file(), name)

    def test_transcript_describes_the_recorded_run(self):
        for words in ("Homeport", "You >", "run.bat", "not chat"):
            self.assertIn(words, self.watch)
        self.assertNotIn("the file does not appear", self.watch)
        self.assertNotIn("Zira", self.watch)
        self.assertNotIn('class="credit"', self.watch)
        self.assertIn('<track kind="captions" srclang="en" label="English" src="media/brag.vtt" default>', self.watch)

    def test_the_music_credit_lives_in_the_media_notice(self):
        notice = (ROOT / "site" / "public" / "media" / "NOTICE.md").read_text(encoding="utf-8")
        for words in ("Carefree", "Kevin MacLeod", "creativecommons.org/licenses/by/4.0"):
            self.assertIn(words, notice)

    def test_captions_match_transcript(self):
        self.assertIn('<track kind="captions" srclang="en" label="English" src="media/brag.vtt" default>', self.watch)
        vtt_path = ROOT / "site" / "public" / "media" / "brag.vtt"
        self.assertTrue(vtt_path.is_file(), "media/brag.vtt")
        cues = []
        for line in vtt_path.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if not line or line.startswith("WEBVTT") or "-->" in line or line.isdigit():
                continue
            cues.append(re.sub(r"<[^>]+>", "", line))
        vtt_text = " ".join(" ".join(cues).split())
        details = re.search(r'<details id="watch-transcript">.*?</details>', self.watch, re.S).group(0)
        paras = re.findall(r"<p>(.*?)</p>", details, re.S)
        transcript = " ".join(re.sub(r"<[^>]+>", "", para).strip() for para in paras)
        transcript = " ".join(transcript.split())
        self.assertEqual(vtt_text, transcript)

    def test_walk_captions_match_transcript(self):
        self.assertIn('<track kind="captions" srclang="en" label="English" src="media/walk.vtt" default>', self.watch)
        vtt_path = ROOT / "site" / "public" / "media" / "walk.vtt"
        self.assertTrue(vtt_path.is_file(), "media/walk.vtt")
        cues = []
        for line in vtt_path.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if not line or line.startswith("WEBVTT") or "-->" in line or line.isdigit():
                continue
            cues.append(re.sub(r"<[^>]+>", "", line))
        vtt_text = " ".join(" ".join(cues).split())
        details = re.search(r'<details id="walk-transcript">.*?</details>', self.watch, re.S).group(0)
        paras = re.findall(r"<p>(.*?)</p>", details, re.S)
        transcript = " ".join(re.sub(r"<[^>]+>", "", para).strip() for para in paras)
        transcript = " ".join(transcript.split())
        self.assertEqual(vtt_text, transcript)
        for words in ("Unloaded", "Blender", "Harbor", "Start at login"):
            self.assertIn(words, self.watch)

    def test_readme_links_the_video(self):
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        self.assertIn("site/public/media/brag.mp4", readme)


if __name__ == "__main__":
    unittest.main()
