"""One check per live-site fix found by the Dec 2 browser walk. Static reads only: no Node, no browser."""
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SITE = ROOT / "site"


def read(rel):
    return (ROOT / rel).read_text(encoding="utf-8")


HOME = read("site/index.html")
GAME = read("site/public/game/index.html")
CSS = read("site/src/styles.css")
STEPS = read("site/src/steps.js")
MODEL = "qwen2.5-coder:14b"


def media(query):
    """Everything inside each `@media (query) { ... }` block of the site css."""
    out = []
    for m in re.finditer(r"@media \(" + re.escape(query) + r"\) \{", CSS):
        depth, i = 1, m.end()
        while depth:
            depth += {"{": 1, "}": -1}.get(CSS[i], 0)
            i += 1
        out.append(CSS[m.end():i - 1])
    return "\n".join(out)


def text_y(markup, label):
    return float(re.search(r'<text[^>]*\sy="(\d+)"[^>]*>' + re.escape(label) + "</text>", markup).group(1))


class Drawing(unittest.TestCase):
    def test_wide_screens_see_the_drawing_beside_the_guide(self):
        wide = media("min-width: 62em")
        self.assertRegex(wide, r"\.guide \{ background: transparent;")
        self.assertRegex(wide, r"\.arch, \.limits, \.faq \{ background: color-mix\([^;]*transparent\)")
        self.assertRegex(wide, r"\.guide-head, \.zero-cta \{[^}]*background: var\(--sheet\)")
        self.assertIn(".guide, .arch, .limits, .faq { background: var(--sheet);", CSS)  # phones keep it

    def test_cloud_label_is_clear_of_the_editor_label(self):
        shift = float(re.search(r'<g transform="translate\(0,(-\d+)\)"><!-- layers 5-8', HOME).group(1))
        self.assertGreaterEqual(abs(text_y(HOME, "Editor") + shift - text_y(HOME, "cloud: not used")), 60)

    def test_the_caption_is_inside_the_drawing(self):
        height = float(re.search(r'class="ha-svg|class="hero-art-svg" viewBox="0 0 \d+ (\d+)"', HOME).group(1))
        self.assertLessEqual(text_y(HOME, "your machine"), height - 5)


class Words(unittest.TestCase):
    def test_one_model_name_everywhere(self):
        game_step = GAME[GAME.index("{short:'Choose a model"):GAME.index("{short:'Clone the repo")]
        limits = HOME[HOME.index('id="limits"'):HOME.index('id="faq"')]
        step_2 = HOME[HOME.index('id="step-2"'):HOME.index('id="step-3"')]
        self.assertIn("cmd:'ollama pull %s'" % MODEL, game_step)
        self.assertIn("9 GB", game_step)
        self.assertIn(":14b · ~9 GB", GAME)
        self.assertIn(MODEL.upper(), STEPS)
        self.assertIn(MODEL, limits)
        self.assertIn("<code>ollama pull %s</code>" % MODEL, step_2)

    def test_the_folder_is_called_venv(self):
        for text in (HOME, STEPS, GAME):
            self.assertNotRegex(text, r"(?i)(?<![\w/])\.venv\b")

    def test_station_counts_match_the_game(self):
        for rel in ("README.md", "docs/FLOWS.md", "site/index.html", "site/public/game/index.html"):
            self.assertNotRegex(read(rel), r"(?i)\bnine[ -](setup )?(steps|stations|hoops)", rel)
        listed = read("README.md").split("## Play the setup as a game")[1].split("Each station")[0]
        self.assertEqual(len(re.findall(r"(?m)^\d\. ", listed)), len(re.findall(r"\{short:'", GAME)))
        self.assertNotRegex(GAME, r"(?i)>HARNESS<|Antigravity Harness")


class Chrome(unittest.TestCase):
    def test_the_top_bar_is_opaque(self):
        solid = re.findall(r"--solid: ([^;]+);", CSS)
        self.assertTrue(solid)
        for value in solid:
            self.assertRegex(value, r"^#[0-9a-f]{6}$")

    def test_no_dead_readout_without_3d(self):
        rule = re.search(r"(?m)^([^\n{]*html\.no-3d \.hero-controls[^\n{]*)\{ display: none; \}", CSS).group(1)
        self.assertIn("html.no-3d .stack-readout", rule)

    def test_the_game_has_one_pause_control(self):
        controls = GAME[GAME.index('<div class="controls">'):]
        controls = controls[:controls.index("</div>")]
        self.assertEqual(len(re.findall(r"<button[^>]*>[^<]*Pause", controls)), 1)
        self.assertNotIn("'⏸ Pause'", GAME)
        self.assertNotIn("motionToggle", GAME)
        self.assertIn("e.key==='p'||e.key==='P'){ togglePauseScreen(); }", GAME)
        self.assertIn("e.key==='Escape'", GAME)
        self.assertIn("toggleMotion()", GAME)  # motion still switches from Settings

    def test_the_phone_nav_shows_that_it_scrolls(self):
        self.assertRegex(media("max-width: 61.99em"), r"\.bar nav \{[^}]*mask-image: linear-gradient\(")


class DocsPages(unittest.TestCase):
    def test_no_link_to_itself_and_no_contents_heading_in_the_contents(self):
        build = read("site/scripts/build-docs.mjs")
        self.assertIn("Read this guide on the website", build)
        self.assertRegex(build, r"/\^table of contents\$/i")
        self.assertIn('<span aria-current="page">', build)

    def test_the_scrollbars_use_the_site_colors(self):
        self.assertRegex(read("site/src/docs.css"), r"scrollbar-color: var\(--[a-z]+\) var\(--[a-z]+\)")


if __name__ == "__main__":
    unittest.main()
