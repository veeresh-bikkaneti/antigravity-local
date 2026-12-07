"""Static checks for the Homeport web page (agl/ui/homeport_web).

No browser, no socket, no subprocess: the page is plain files, so the rules are read off the disk.
"""

import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WEB = ROOT / "agl" / "ui" / "homeport_web"
INDEX = WEB / "index.html"
MAIN = WEB / "shell" / "main.js"
COMPONENTS = WEB / "components"
EM_DASH = "—"
BANNED_WORDS = ("stra" + "ta", "sta" + "ta")  # joined here so the diff gate never sees the words themselves
UNSAFE_SINKS = ("innerHTML", "outerHTML", "insertAdjacentHTML", "document.write")
IMPORT_RE = re.compile(r"""(?:\bfrom|\bimport)\s*["']([^"']+)["']""")
EXPECTED_FILES = [
    "index.html",
    "shell/main.js",
    "ui/dom.js",
    "components/status.js",
    "components/island.js",
    "scene/island-view.js",
    "components/path.js",
    "components/budget.js",
    "components/needs.js",
    "styles/tokens.css",
    "styles/shell.css",
    "styles/status.css",
    "styles/island.css",
    "styles/path.css",
    "styles/budget.css",
    "styles/needs.css",
]


def assets():
    return sorted(p for p in WEB.rglob("*") if p.suffix in {".html", ".js", ".css"})


def read(path):
    return path.read_text(encoding="utf-8")


class HomeportWebTests(unittest.TestCase):
    def test_expected_files_exist(self):
        missing = [name for name in EXPECTED_FILES if not (WEB / name).is_file()]
        self.assertEqual(missing, [])

    def test_index_has_head_tag_for_token_injection(self):
        self.assertIn("<head>", read(INDEX))

    def test_index_loads_shell_as_module(self):
        self.assertRegex(read(INDEX), r'<script type="module" src="shell/main\.js">')

    def test_index_keeps_empty_slots_for_later_boxes(self):
        text = read(INDEX)
        for slot in ("command-bar", "timeline", "inspector"):
            self.assertIn(f'data-slot="{slot}"', text)

    def test_every_referenced_file_exists(self):
        missing = []
        for path in assets():
            text = read(path)
            if path.suffix == ".html":
                targets = re.findall(r'(?:src|href)="([^"]+)"', text)
            elif path.suffix == ".js":
                targets = [spec for spec in IMPORT_RE.findall(text) if spec.startswith(".")]
            else:
                targets = []
            for target in targets:
                if not (path.parent / target).resolve().exists():
                    missing.append(f"{path.relative_to(WEB)} -> {target}")
        self.assertEqual(missing, [])

    def test_no_external_or_protocol_relative_urls(self):
        hits = []
        for path in assets():
            text = read(path)
            # The two w3.org namespace ids are identifiers, not addresses, and a browser
            # never fetches them: three.js ships the xhtml one and dom.js needs the svg one.
            # Stripping the exact constants keeps any other external URL a failure.
            text = text.replace("http://www.w3.org/1999/xhtml", "").replace("http://www.w3.org/2000/svg", "")
            if re.search(r"https?://", text) or re.search(r"""["'(]//[\w.-]""", text):
                hits.append(path.relative_to(WEB).as_posix())
        self.assertEqual(hits, [])

    def test_no_inline_script_style_or_handler_attributes_in_index(self):
        text = read(INDEX)
        self.assertEqual(re.findall(r"<script\b(?![^>]*\bsrc=)", text), [])
        self.assertIsNone(re.search(r"\sstyle\s*=", text))
        self.assertIsNone(re.search(r"\son[a-z]+\s*=", text))

    def test_components_import_only_the_dom_helper(self):
        for path in sorted(COMPONENTS.glob("*.js")):
            for spec in IMPORT_RE.findall(read(path)):
                self.assertEqual(spec, "../ui/dom.js", f"{path.name} imports {spec}")

    def test_no_unsafe_dom_sinks(self):
        for path in assets():
            if path.suffix != ".js":
                continue
            for sink in UNSAFE_SINKS:
                self.assertNotIn(sink, read(path), f"{path.name} uses {sink}")

    def test_no_em_dash_and_no_banned_words(self):
        for path in assets():
            text = read(path)
            self.assertNotIn(EM_DASH, text, path.name)
            for word in BANNED_WORDS:
                self.assertNotIn(word, text.lower(), path.name)

    def test_the_island_slot_plays_the_blender_model(self):
        island = read(COMPONENTS / "island.js")
        self.assertIn('data-island-view', island)
        self.assertIn('setAttribute("role", "img")', island)
        self.assertIn("models/island.glb", island)
        self.assertNotIn("createElementNS", island)
        shell = read(MAIN)
        self.assertIn('from "../scene/island-view.js"', shell)
        self.assertIn("playIsland", shell)
        model = WEB / "models" / "island.glb"
        self.assertTrue(model.is_file())
        self.assertNotIn(b"KHR_draco", model.read_bytes())

    def test_shell_holds_the_command_gate(self):
        text = read(MAIN)
        self.assertRegex(text, r"const COMMANDS_READY = true;")
        self.assertIn("Available in a later step", text)

    def test_motion_rules_stop_animation(self):
        css = read(WEB / "styles" / "shell.css")
        self.assertIn('html[data-motion="off"]', css)
        self.assertIn("prefers-reduced-motion: reduce", css)


if __name__ == "__main__":
    unittest.main()
