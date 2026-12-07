"""The island build script needs Blender to run, so these checks read it as text. They catch a typo, a renamed
output or a story that no longer makes sense before anyone waits on a render, and they keep the picture honest
against the page."""
import ast
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "assets" / "island" / "build_island.py"
PLAY = ROOT / "assets" / "island" / "play.js"
TOKENS = ROOT / "agl" / "ui" / "homeport_web" / "styles" / "tokens.css"


def _source():
    return SCRIPT.read_text(encoding="utf-8")


def _play():
    return PLAY.read_text(encoding="utf-8")


def _play_fn(name):
    """The body of one function inside playIsland, read from the source."""
    body = re.search(rf"^  function {name}\(.*?\n  \}}", _play(), re.MULTILINE | re.DOTALL)
    assert body, f"{name} is not a function in play.js"
    return body.group(0)


def _number(name):
    found = re.search(rf"^{name} = ([0-9.]+)", _source(), re.MULTILINE)
    assert found, f"{name} is not set in build_island.py"
    return float(found.group(1))


def _legs(table):
    """The (start, end) times of each walk or sail in a track table such as MAN_TRACK, read from the source."""
    body = re.search(rf"^{table} = \[(.*?)(?=^[A-Z_]+ = |^def |\Z)", _source(), re.MULTILINE | re.DOTALL)
    assert body, table
    return [(float(a), float(b)) for a, b in re.findall(r"\(([0-9.]+), ([0-9.]+), ", body.group(1))]


class TestIslandScript(unittest.TestCase):
    def test_it_is_valid_python_and_says_how_to_run_it(self):
        tree = ast.parse(_source())
        doc = ast.get_docstring(tree) or ""
        self.assertIn("blender -b --factory-startup --python-exit-code 1 --python assets/island/build_island.py", doc)
        names = {node.name for node in tree.body if isinstance(node, ast.FunctionDef)}
        wanted = {"island", "house", "door", "mailbox", "jetty", "boat", "mailman", "resident", "bubble", "animate",
                  "stage", "export", "movie", "main"}
        self.assertTrue(wanted <= names, sorted(wanted - names))

    def test_it_writes_the_stills_the_movie_and_the_model_it_promises(self):
        source = _source()
        for out in ("island-day.png", "island-day-transparent.png", "island-night.png", "island-loop.mp4", "island.glb"):
            self.assertIn(out, source)
        self.assertTrue((ROOT / "assets" / "island" / "island.glb").is_file())
        self.assertIn("/assets/island/renders/", (ROOT / ".gitignore").read_text(encoding="utf-8"))

    def test_the_scene_colors_are_the_page_colors(self):
        # The things the page draws keep the page's colors. The storybook extras (people, trees, sky) are free.
        tokens = TOKENS.read_text(encoding="utf-8")
        wanted = {"sea": "sea2", "hill": "g2", "wall": "wall", "roof": "roof", "hull": "hull", "glass": "halo"}
        for key, token in wanted.items():
            page = re.search(rf"--{token}:#([0-9a-fA-F]{{6}})", tokens)
            self.assertIsNotNone(page, token)
            row = re.search(rf'"{key}": \("([0-9a-f]{{6}})"', _source())
            self.assertIsNotNone(row, key)
            self.assertEqual(row.group(1), page.group(1).lower(), f"{key} drifted from --{token}")

    def test_nothing_sharp_every_part_goes_through_put(self):
        source = _source()
        self.assertNotIn("bpy.ops.mesh.primitive_", source)  # raw primitives have hard corners
        self.assertIn('obj.modifiers.new("round", "BEVEL")', source)


class TestPlayIsland(unittest.TestCase):
    """play.js is bundled to scene/island-view.js before it ships, so like the Blender script
    above it is checked as source text. The rules here are the boundary contract: the scene
    owns its own failures and reduced motion must never leave a blank canvas."""

    def test_a_webgl_failure_never_reaches_the_shell(self):
        source = _play()
        self.assertRegex(
            source,
            r"let renderer;\s*try \{\s*renderer = new THREE\.WebGLRenderer\(\{ canvas, antialias: true, alpha: false \}\);"
            r"\s*\} catch \(error\) \{\s*console\.warn\(\"[^\"]*\"\);\s*return null;\s*\}",
        )

    def test_a_missing_model_is_one_warn_not_a_crash(self):
        source = _play()
        self.assertRegex(
            source,
            r"loader\.load\(\s*MODEL,\s*\(gltf\) => \{[\s\S]*?\},\s*undefined,\s*\(\) => console\.warn\(\"[^\"]*\"\),\s*\)",
        )
        self.assertEqual(source.count("console.warn"), 2)  # one for WebGL, one for the model

    def test_a_resize_still_paints_while_the_loop_is_parked(self):
        # Regression: under reduced motion draw() never re-arms but fit() cleared the buffer,
        # so a resize blanked the island. fit() must render one frame when nothing is pending.
        fit = _play_fn("fit")
        self.assertIn("renderer.setSize(w, h, false)", fit)
        self.assertRegex(fit, r"if \(!running\)\s*renderer\.render\(scene, camera\);")

    def test_the_loop_parks_and_a_motion_on_toggle_resumes_it(self):
        draw = _play_fn("draw")
        self.assertIn("running = true", draw)
        self.assertRegex(draw, r"if \(off\) \{\s*running = false;\s*return;\s*\}")
        source = _play()
        self.assertIn("MutationObserver(resume)", source)  # the settings flow only flips data-motion
        self.assertNotIn("alive", source)  # the old flag was never set false: dead weight


class TestTheStory(unittest.TestCase):
    """The picture is about mail coming in and going out, so the cast, the props and the order of events are pinned."""

    def test_the_loop_is_sixteen_seconds_and_the_last_frame_leads_back_to_the_first(self):
        self.assertEqual(_number("LOOP") / _number("FPS"), 16.0)
        self.assertIn("range(1, LOOP + 2)", _source())  # one extra key, equal to the first, so the .glb loops cleanly

    def test_the_cast_and_props_are_all_there(self):
        source = _source()
        for part in ('make_person("mailman"', 'make_person("resident"', '"mail_body"', '"mail_flag"', '"door_hinge"',
                     '"bubble_root"', '"bulb_glass"', '"gear_hub"', '"boat_root"', "SHAPES[\"smoke\"]"):
            self.assertIn(part, source)

    def test_every_walk_ends_before_the_next_begins(self):
        for table in ("BOAT_TRACK", "MAN_TRACK", "RES_TRACK"):
            legs = _legs(table)
            self.assertTrue(legs, table)
            for start, end in legs:
                self.assertTrue(0.0 <= start < end <= 1.0, (table, start, end))
            for (_, first_end), (second_start, _) in zip(legs, legs[1:]):
                self.assertLessEqual(first_end, second_start, table)

    def test_the_mail_is_delivered_before_it_is_read_and_answered_before_it_is_collected(self):
        boat, man, res = _legs("BOAT_TRACK"), _legs("MAN_TRACK"), _legs("RES_TRACK")
        self.assertLess(boat[0][1], man[0][0])    # the boat has docked before the mailman steps off
        self.assertLess(man[1][1], res[0][0])     # the letter is in the mailbox before the resident comes out
        self.assertLess(res[-1][1], man[-1][0])   # the resident is home again before the mailman leaves
        self.assertLess(man[-1][1], boat[-1][0])  # he is aboard before the boat sails away
        self.assertLess(res[2][1], man[3][0])     # the reply is posted before the mailman comes back for it

    def test_the_thought_bubble_flashes_its_idea_while_it_is_on_screen(self):
        source = _source()
        shown = re.search(r"shown = window\(t, ([0-9.]+), ([0-9.]+), ([0-9.]+), ([0-9.]+)\)", source)
        flash = re.search(r"math\.exp\(-\(\(\(t - ([0-9.]+)\) / ", source)
        self.assertIsNotNone(shown)
        self.assertIsNotNone(flash)
        self.assertLess(float(shown.group(2)), float(flash.group(1)))  # the bubble is up before the flash
        self.assertLess(float(flash.group(1)), float(shown.group(3)))  # and still up when it flashes

    def test_the_stills_are_shot_at_a_moment_when_the_story_is_on_screen(self):
        source = _source()
        self.assertIn("scene.frame_set(HERO)", source)
        hero = re.search(r"^HERO = int\(([0-9.]+) \* LOOP\)", source, re.MULTILINE)
        self.assertIsNotNone(hero, "HERO = int(<beat> * LOOP) + 1 is not in build_island.py, so the still frame cannot be checked")
        beat = float(hero.group(1))
        shown = re.search(r"shown = window\(t, ([0-9.]+), ([0-9.]+), ([0-9.]+), ([0-9.]+)\)", source)
        self.assertTrue(float(shown.group(2)) < beat < float(shown.group(3)))  # the thought bubble is up
        man, res, boat = _legs("MAN_TRACK"), _legs("RES_TRACK"), _legs("BOAT_TRACK")
        self.assertTrue(boat[0][1] < beat < boat[-1][0])  # the boat is docked
        self.assertTrue(res[1][1] < beat < res[3][0])     # the resident is out of the house, and not yet writing back

    def test_the_door_flag_window_and_bulb_are_animated(self):
        source = _source()
        for key in ('hinge.keyframe_insert("rotation_euler", frame=f)', 'flag.keyframe_insert("rotation_euler", frame=f)',
                    'glass.keyframe_insert("default_value", frame=f)', 'bulb.keyframe_insert("default_value", frame=f)',
                    'cog.keyframe_insert("rotation_euler", frame=f)'):
            self.assertIn(key, source)

    def test_the_model_carries_the_story_and_leaves_the_night_sky_out(self):
        source = _source()
        self.assertIn("export_animations=True", source)
        self.assertIn('export_animation_mode="ACTIVE_ACTIONS"', source)  # one clip, not one per object
        self.assertIn('obj.type in ("MESH", "EMPTY")', source)  # the pivots the people swing from come along
        self.assertIn('not obj.name.startswith("star")', source)


if __name__ == "__main__":
    unittest.main()
