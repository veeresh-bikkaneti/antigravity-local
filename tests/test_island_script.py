"""The island build script needs Blender to run, so these checks read it as text. They catch a typo or a
renamed output before anyone waits on a render, and they keep the picture honest against the page."""
import ast
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "assets" / "island" / "build_island.py"
TOKENS = ROOT / "agl" / "ui" / "homeport_web" / "styles" / "tokens.css"


class TestIslandScript(unittest.TestCase):
    def test_it_is_valid_python_and_says_how_to_run_it(self):
        source = SCRIPT.read_text(encoding="utf-8")
        tree = ast.parse(source)
        doc = ast.get_docstring(tree) or ""
        self.assertIn("blender -b --factory-startup --python-exit-code 1 --python assets/island/build_island.py", doc)
        names = {node.name for node in tree.body if isinstance(node, ast.FunctionDef)}
        self.assertTrue({"island", "house", "jetty", "boat", "stage", "export", "main"} <= names)

    def test_it_writes_the_three_stills_and_the_model_it_promises(self):
        source = SCRIPT.read_text(encoding="utf-8")
        for out in ("island-day.png", "island-day-transparent.png", "island-night.png", "island.glb"):
            self.assertIn(out, source)
        self.assertTrue((ROOT / "assets" / "island" / "island.glb").is_file())
        self.assertIn("/assets/island/renders/", (ROOT / ".gitignore").read_text(encoding="utf-8"))

    def test_the_scene_colors_are_the_page_colors(self):
        source = SCRIPT.read_text(encoding="utf-8")
        tokens = TOKENS.read_text(encoding="utf-8")
        wanted = {"sky": "sky1", "sea": "sea2", "hill": "g2", "wall": "wall", "roof": "roof", "hull": "hull", "glass": "halo"}
        for key, token in wanted.items():
            page = re.search(rf"--{token}:#([0-9a-fA-F]{{6}})", tokens)
            self.assertIsNotNone(page, token)
            row = re.search(rf'"{key}": \("([0-9a-f]{{6}})"', source)
            if key == "sky":  # the sky is the world color, not a paint pot
                self.assertIn(page.group(1).lower()[:4], source)
                continue
            self.assertIsNotNone(row, key)
            self.assertEqual(row.group(1), page.group(1).lower(), f"{key} drifted from --{token}")

    def test_nothing_sharp_every_part_goes_through_put(self):
        source = SCRIPT.read_text(encoding="utf-8")
        self.assertNotIn("bpy.ops.mesh.primitive_", source)  # raw primitives have hard corners
        self.assertIn('obj.modifiers.new("round", "BEVEL")', source)


if __name__ == "__main__":
    unittest.main()
