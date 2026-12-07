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
        self.assertTrue({"island", "house", "jetty", "boat", "mailbox", "animate", "stage", "export", "movie", "main"} <= names)

    def test_it_writes_the_stills_the_movie_and_the_model_it_promises(self):
        source = SCRIPT.read_text(encoding="utf-8")
        for out in ("island-day.png", "island-day-transparent.png", "island-night.png", "island-loop.mp4", "island.glb"):
            self.assertIn(out, source)
        self.assertTrue((ROOT / "assets" / "island" / "island.glb").is_file())
        self.assertIn("/assets/island/renders/", (ROOT / ".gitignore").read_text(encoding="utf-8"))

    def test_the_scene_colors_are_the_page_colors(self):
        source = SCRIPT.read_text(encoding="utf-8")
        tokens = TOKENS.read_text(encoding="utf-8")
        # The things the page draws keep the page's colors. The storybook extras (trees, mailbox, sky) are free.
        wanted = {"sea": "sea2", "hill": "g2", "wall": "wall", "roof": "roof", "hull": "hull", "glass": "halo"}
        for key, token in wanted.items():
            page = re.search(rf"--{token}:#([0-9a-fA-F]{{6}})", tokens)
            self.assertIsNotNone(page, token)
            row = re.search(rf'"{key}": \("([0-9a-f]{{6}})"', source)
            self.assertIsNotNone(row, key)
            self.assertEqual(row.group(1), page.group(1).lower(), f"{key} drifted from --{token}")

    def test_nothing_sharp_every_part_goes_through_put(self):
        source = SCRIPT.read_text(encoding="utf-8")
        self.assertNotIn("bpy.ops.mesh.primitive_", source)  # raw primitives have hard corners
        self.assertIn('obj.modifiers.new("round", "BEVEL")', source)


class TestDataInAndOut(unittest.TestCase):
    """The picture is about data coming in and going out, so the pieces that tell that story are pinned."""

    def _number(self, name):
        found = re.search(rf"^{name} = ([0-9.]+)", SCRIPT.read_text(encoding="utf-8"), re.MULTILINE)
        self.assertIsNotNone(found, name)
        return float(found.group(1))

    def test_the_loop_is_eight_seconds_and_the_last_frame_leads_back_to_the_first(self):
        source = SCRIPT.read_text(encoding="utf-8")
        self.assertEqual(self._number("LOOP") / self._number("FPS"), 8.0)
        self.assertIn("range(1, LOOP + 2)", source)  # one extra key, equal to the first, so the .glb loops cleanly

    def test_parcels_come_in_to_the_mailbox_and_orbs_leave_by_the_chimney(self):
        source = SCRIPT.read_text(encoding="utf-8")
        for part in ('"mail_body"', '"mail_flag"', '"chimney"', 'f"parcel{i}"', 'f"orb{i}"', "IN_ROUTE", "cloud_goal"):
            self.assertIn(part, source)
        self.assertGreaterEqual(self._number("SENDERS"), 2)  # more than one in flight, so the loop is never empty
        self.assertTrue(0.3 < self._number("ARRIVE") < 0.7)  # a parcel is posted mid-cycle, then its orb has room to leave

    def test_the_house_reacts_when_a_parcel_lands(self):
        source = SCRIPT.read_text(encoding="utf-8")
        self.assertIn('glass.keyframe_insert("default_value", frame=f)', source)  # the round window pulses
        self.assertIn('flag.keyframe_insert("rotation_euler", frame=f)', source)  # the mailbox flag pops up

    def test_the_model_carries_the_animation_and_leaves_the_night_sky_out(self):
        source = SCRIPT.read_text(encoding="utf-8")
        self.assertIn("export_animations=True", source)
        self.assertIn('export_animation_mode="ACTIVE_ACTIONS"', source)  # one clip, not one per object
        self.assertIn('not obj.name.startswith("star")', source)


if __name__ == "__main__":
    unittest.main()
