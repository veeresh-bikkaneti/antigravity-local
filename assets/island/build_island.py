"""Build the Homeport island in 3D with Blender: a storybook little world where the mail comes in and goes out.

Needs Blender 5.0 or newer (the .glb was built with 5.3): it sets image_settings.media_type, which older
versions do not have. Run headless from the repo root (no window pops up):
    blender -b --factory-startup --python-exit-code 1 --python assets/island/build_island.py
Quick look while tuning (a few still frames across the story, no video, no .glb):
    blender -b --factory-startup --python-exit-code 1 --python assets/island/build_island.py -- --peek

It is the picture on the Homeport page (agl/ui/homeport_web/components/island.js), stood up and given the
movie treatment: fat friendly shapes, a swoopy roof, golden-hour light with a cool rim, a little depth of field.
Nothing has a sharp corner: boxes get a bevel and blobs get a subdivision.

Homeport is a door for data, so the island tells that as a little story (16 seconds, and the last frame leads
straight back to the first):
  * IN     A mailman sails up in a boat, walks the jetty and the path with a letter, and posts it in the mailbox.
           The mailbox flag pops up.
  * THINK  The resident opens the door, collects the letter and reads it. A thought bubble pops up with a gear
           that turns and a lightbulb that flickers, then flashes: an idea! The resident hops.
  * OUT    The resident writes a reply and posts it. The mailman collects it, tips his cap, walks back to the
           boat and sails away with it.

Axes: Z is up, the camera looks toward +Y, and the house faces the camera (-Y). People face -Y at rest.
Writes: assets/island/renders/island-day.png, island-night.png, island-day-transparent.png, island-loop.mp4
(all git-ignored) and assets/island/island.glb (day palette, modifiers applied, the whole story as one clip).
"""
import math
import random
import sys
from pathlib import Path

import bmesh
import bpy
from mathutils import Vector, noise

HERE = Path(__file__).resolve().parent
RENDERS = HERE / "renders"
GLB = HERE / "island.glb"
V = Vector
FPS = 24
LOOP = 384  # frames: 16 seconds, and the last frame flows back into the first
WIDE, HIGH = 1600, 900  # stills, the same 16:9 shape as the 2D scene
VIDEO_WIDE, VIDEO_HIGH = 1280, 720
HERO = int(0.51 * LOOP) + 1  # the still frame: everyone is out, the boat is docked and the thought bubble is up

# Page token colors (styles/tokens.css) for the things the page draws; the rest are storybook extras.
# Light value first, dark value second.
PALETTE = {
    "sea": ("46958a", "0a2c28"), "slab": ("2c6e65", "081f1c"), "hill": ("47875f", "1a4a3a"),
    "sand": ("e7dcc0", "6f7a68"), "wall": ("f3ead8", "cfc6b3"), "roof": ("c4553b", "8a3a29"),
    "door": ("7a4b2a", "5a3720"), "hull": ("7a4b2a", "5a3720"), "sail": ("ffffff", "d8e0e6"),
    "frame": ("e3d8c2", "b9af9b"), "bush": ("3a7552", "163d2f"), "rock": ("8f9c97", "55605c"),
    "wood": ("a77a4a", "6b4d2f"), "glass": ("f2b24a", "f2b24a"), "lantern": ("f2b24a", "f2b24a"),
    "leaf": ("4fa35c", "1d4d33"), "trunk": ("8a5a36", "4b321f"), "pink": ("ff7fa8", "b0506c"),
    "gold": ("f2c14e", "c2933a"), "mail": ("d6453a", "8a2c26"), "foam": ("f6fbf8", "a9c3bf"),
    "cloud": ("ffffff", "6c8c99"), "stone": ("c9c3b4", "6f6f68"), "star": ("fff6d8", "fff6d8"),
    "skin": ("f1c9a5", "b8957b"), "uniform": ("3b6fb6", "27456f"), "cap": ("f2c14e", "b8913a"),
    "sweater": ("e0883a", "99562a"), "hair": ("5a3a22", "3a2616"), "eye": ("ffffff", "e8e8e8"),
    "pupil": ("1d1d24", "1d1d24"), "cheek": ("f08f8f", "a85a5a"), "mouth": ("9b3b3b", "7a2e2e"),
    "letter": ("fffdf5", "d9d6c8"), "bag": ("8a5a36", "5a3a24"), "pants": ("5b4a8a", "3a2f5a"),
    "gear": ("9aa3a8", "7a8388"), "bubble": ("ffffff", "9fb4bf"), "smoke": ("f4f1ea", "8a9a9d"),
    "bulb": ("ffe27a", "ffe27a"), "spark": ("ffd24a", "ffd24a"),
}
GLOW = {  # emission strength: day, night
    "glass": (1.5, 14.0), "lantern": (1.2, 10.0), "bulb": (0.6, 6.0), "spark": (4.0, 6.0), "star": (6.0, 6.0),
}
MATS = {}


def say(line):
    sys.stdout.write(f"{line}\n")
    sys.stdout.flush()


def linear(channel):
    c = channel / 255.0
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def rgb(hexcode):
    return tuple(linear(int(hexcode[i:i + 2], 16)) for i in (0, 2, 4))


def paint(name, rough=0.6, soft=0.0):
    """One paint pot per name. Night recolors the same pot, so every part stays in step."""
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    node = mat.node_tree.nodes["Principled BSDF"]
    node.inputs["Roughness"].default_value = rough
    node.inputs["Metallic"].default_value = 0.0
    if soft and "Subsurface Weight" in node.inputs:  # a little light bleeds through, like clay and felt
        node.inputs["Subsurface Weight"].default_value = soft
        node.inputs["Subsurface Radius"].default_value = (1.0, 0.45, 0.25)
        node.inputs["Subsurface Scale"].default_value = 0.08
    MATS[name] = (mat, node)
    return mat


def recolor(night):
    for name, (_, node) in MATS.items():
        r, g, b = rgb(PALETTE[name][1 if night else 0])
        node.inputs["Base Color"].default_value = (r, g, b, 1)
        if name in GLOW:
            node.inputs["Emission Color"].default_value = (r, g, b, 1)
            node.inputs["Emission Strength"].default_value = GLOW[name][1 if night else 0]
    MATS["sea"][1].inputs["Roughness"].default_value = 0.4 if night else 0.3


def make_materials():
    flat = {"sea": 0.3, "slab": 0.3, "door": 0.6, "hull": 0.5, "sail": 0.8, "frame": 0.6, "wood": 0.7, "roof": 0.5,
            "gold": 0.3, "mail": 0.45, "foam": 0.5, "stone": 0.8, "rock": 0.85, "star": 0.5, "trunk": 0.8,
            "uniform": 0.7, "cap": 0.6, "sweater": 0.8, "hair": 0.7, "eye": 0.2, "pupil": 0.15, "cheek": 0.7,
            "mouth": 0.5, "letter": 0.8, "bag": 0.7, "pants": 0.7, "gear": 0.4, "bubble": 0.5, "smoke": 0.9}
    cushy = {"hill": 0.8, "sand": 0.9, "wall": 0.65, "bush": 0.85, "leaf": 0.8, "cloud": 0.9, "pink": 0.6, "skin": 0.6}
    for name, rough in flat.items():
        paint(name, rough)
    for name, rough in cushy.items():
        paint(name, rough, soft=0.18)
    for name in ("glass", "lantern", "bulb", "spark"):
        paint(name, 0.2)
    recolor(False)


# ---------------------------------------------------------------- shapes
def empty(name, loc=(0, 0, 0), parent=None):
    """An invisible pivot: parts hang off it, and it is what moves, turns and swings."""
    obj = bpy.data.objects.new(name, None)
    obj.empty_display_size = 0.1
    bpy.context.scene.collection.objects.link(obj)
    obj.location = loc
    if parent:
        obj.parent = parent
    return obj


def put(name, bm, mat, loc=(0, 0, 0), rot=(0, 0, 0), bevel=0.0, segs=4, soft=0, scale=(1, 1, 1), parent=None):
    """Turn a bmesh into an object. Bevel rounds the edges, soft subdivides the whole blob."""
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.scene.collection.objects.link(obj)
    obj.location, obj.rotation_euler, obj.scale = loc, rot, scale
    if parent:
        obj.parent = parent
    obj.data.materials.append(MATS[mat][0])
    mesh.shade_smooth()
    if bevel:
        mod = obj.modifiers.new("round", "BEVEL")
        mod.width, mod.segments, mod.harden_normals = bevel, segs, True
    if soft:
        mod = obj.modifiers.new("soft", "SUBSURF")
        mod.levels = mod.render_levels = soft
    return obj


def box(sx, sy, sz):
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, vec=(sx, sy, sz), verts=bm.verts)
    return bm


def prism(points, depth):
    """A flat shape in the X/Z plane (a roof end, a flag), pushed out along Y."""
    bm = bmesh.new()
    front = [bm.verts.new((x, -depth / 2, z)) for x, z in points]
    back = [bm.verts.new((x, depth / 2, z)) for x, z in points]
    bm.faces.new(front[::-1])
    bm.faces.new(back)
    for i in range(len(points)):
        j = (i + 1) % len(points)
        bm.faces.new((front[i], front[j], back[j], back[i]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return bm


def blob(rx, ry, rz, lumpy=0.0, seed=0.0, u=48, v=28):
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=u, v_segments=v, radius=1.0)
    for vert in bm.verts:
        p = vert.co.copy()
        bump = 1.0 + lumpy * noise.noise(V((p.x * 1.6 + seed, p.y * 1.6, p.z * 1.6)))
        vert.co = V((p.x * rx * bump, p.y * ry * bump, p.z * rz * bump))
    return bm


def cylinder(radius, depth, segs=40, top=None):
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=segs, radius1=radius,
                          radius2=radius if top is None else top, depth=depth)
    return bm


def sail_cloth(width, height, bulge, steps=10):
    """A triangle of cloth that bellies out in the wind. Solidify and bevel give it a soft edge."""
    a, b, c = V((0.03, 0)), V((0.03, height)), V((width, 0.12))
    bm = bmesh.new()
    grid = {}
    for i in range(steps + 1):
        for j in range(steps + 1 - i):
            p = a + (b - a) * (i / steps) + (c - a) * (j / steps)
            belly = bulge * 4 * (i / steps) * (j / steps)
            grid[i, j] = bm.verts.new((p.x, belly, p.y))
    for i in range(steps):
        for j in range(steps - i):
            bm.faces.new((grid[i, j], grid[i + 1, j], grid[i, j + 1]))
            if i + j < steps - 1:
                bm.faces.new((grid[i + 1, j], grid[i + 1, j + 1], grid[i, j + 1]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return bm


def sea_surface(radius, rings=44, segs=120):
    """The water: rings out from the middle, with slow ripples that calm down toward the rim."""
    bm = bmesh.new()
    centre = bm.verts.new((0, 0, 0))
    grid = []
    for i in range(1, rings + 1):
        r = radius * i / rings
        calm = 1.0 - min(1.0, max(0.0, (r - radius * 0.78) / (radius * 0.22)))
        ring = []
        for k in range(segs):
            a = 2 * math.pi * k / segs
            x, y = r * math.cos(a), r * math.sin(a)
            z = 0.012 * calm * (0.5 * math.sin(2.9 * x + 1.1 * y) + 0.5 * math.sin(1.7 * x - 2.6 * y + 1.3))
            ring.append(bm.verts.new((x, y, z)))
        grid.append(ring)
    for k in range(segs):
        bm.faces.new((centre, grid[0][(k + 1) % segs], grid[0][k]))
    for i in range(rings - 1):
        for k in range(segs):
            n = (k + 1) % segs
            bm.faces.new((grid[i][k], grid[i][n], grid[i + 1][n], grid[i + 1][k]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return bm


# ---------------------------------------------------------------- the world
HILL = (3.0, 2.2, 1.25)  # half-widths of the green hill
HILL_Y = 0.3             # the island sits a touch behind the middle
PLATEAU = 1.08           # where the house stands
HOUSE = {"wide": 2.3, "deep": 1.6, "tall": 1.35, "roof": 1.25, "flare": 0.38}
SHAPES = {}              # parts the animation needs to find again


def hill_z(x, y):
    t = 1 - (x / HILL[0]) ** 2 - ((y - HILL_Y) / HILL[1]) ** 2
    return HILL[2] * math.sqrt(t) if t > 0 else 0.0


def ground(x, y):
    """How high the ground is under a pair of feet: jetty boards, boat deck, sand, lawn or doorstep."""
    if abs(x - 1.6) < 0.5 and -4.6 < y < -1.95:
        return 0.21
    if x >= 2.07 and -5.1 < y < -4.1:
        return 0.21 + 0.15 * clamp((x - 2.07) / 0.5)  # a gentle step up onto the boat deck
    z = hill_z(x, y)
    if abs(x) < 1.7 and z > PLATEAU - 0.05:
        z = PLATEAU - 0.05 + (z - (PLATEAU - 0.05)) * 0.2
    on_shore = (x / 3.4) ** 2 + ((y - HILL_Y) / 2.6) ** 2 < 1
    return max(z, 0.1 if on_shore else 0.0)


def island():
    put("slab", cylinder(6.3, 0.9, 96), "slab", loc=(0, 0, -0.55), bevel=0.2, segs=6)  # its top sits below the water
    put("sea", sea_surface(6.18), "sea", loc=(0, 0, -0.04))
    SHAPES["foam"] = put("foam", blob(3.75, 2.9, 0.1, 0.05, seed=9.0, u=64), "foam", loc=(0, HILL_Y, -0.01), soft=1)
    put("shore", blob(3.4, 2.6, 0.32, 0.0, u=64), "sand", loc=(0, HILL_Y, 0), soft=1)
    mound = blob(*HILL, lumpy=0.07, seed=3.0, u=64, v=36)
    for vert in mound.verts:  # a flat-ish top, so the house has somewhere to stand
        if vert.co.z > PLATEAU - 0.05 and abs(vert.co.x) < 1.7:
            vert.co.z = PLATEAU - 0.05 + (vert.co.z - PLATEAU + 0.05) * 0.2
    put("hill", mound, "hill", loc=(0, HILL_Y, 0), soft=1)
    for i, (x, y, s) in enumerate(((-1.8, -0.55, 0.42), (2.2, -0.2, 0.36), (-0.9, 1.7, 0.4), (2.5, 0.75, 0.27))):
        put(f"bush{i}", blob(s * 1.15, s, s * 0.85, 0.12, seed=i * 4.7, u=24, v=14), "bush",
            loc=(x, y, hill_z(x, y) + s * 0.25), soft=1)
    for i, (x, y, s) in enumerate(((3.1, -1.25, 0.2), (-3.15, 0.45, 0.24), (0.55, -2.55, 0.17), (-2.2, -1.75, 0.15))):
        put(f"rock{i}", blob(s * 1.2, s, s * 0.7, 0.18, seed=i * 2.3, u=20, v=12), "rock", loc=(x, y, 0.06), soft=1)


def trees():
    for i, (x, y, s) in enumerate(((-2.0, 0.9, 1.0), (2.15, 1.3, 0.8))):
        z = hill_z(x, y) - 0.05
        put(f"trunk{i}", cylinder(0.14 * s, 0.9 * s, 20, top=0.09 * s), "trunk", loc=(x, y, z + 0.4 * s), bevel=0.03, segs=3)
        for k, (dx, dy, dz, r) in enumerate(((0.0, 0.0, 1.25, 0.62), (0.34, 0.05, 1.0, 0.42), (-0.32, -0.04, 1.02, 0.44))):
            put(f"leaf{i}{k}", blob(r * s, r * s, r * s * 0.92, 0.07, seed=i * 3 + k, u=28, v=16), "leaf",
                loc=(x + dx * s, y + dy * s, z + dz * s), soft=1)


def flowers():
    spots = ((1.15, -0.85), (1.45, -0.7), (-0.25, -1.3), (-0.7, -1.35), (-1.2, -0.95), (0.85, 1.15), (-1.45, 0.8), (1.75, -1.1))
    for i, (x, y) in enumerate(spots):
        z = ground(x, y) - 0.02
        put(f"stem{i}", cylinder(0.018, 0.18, 8), "bush", loc=(x, y, z + 0.08), bevel=0.004, segs=2)
        put(f"flower{i}", blob(0.065, 0.065, 0.05, 0.0, u=14, v=8), "gold" if i % 2 else "pink", loc=(x, y, z + 0.2), soft=1)


def swoop_roof(half, height, flare):
    """The roof's end view: eaves that flare out and sweep up to a soft peak, like a storybook cottage."""
    left = []
    for step in range(9):
        t = step / 8
        left.append((-(half + flare) * (1 - t) ** 1.35, height * t ** 0.8))
    return left + [(-x, z) for x, z in reversed(left[:-1])]


def roof_z(x):
    reach = HOUSE["wide"] / 2 + HOUSE["flare"]
    t = 1 - min(1.0, abs(x) / reach) ** (1 / 1.35)
    return HOUSE["roof"] * t ** 0.8


def house():
    x, y, base = 0.0, HILL_Y, PLATEAU - 0.05
    wide, deep, tall = HOUSE["wide"], HOUSE["deep"], HOUSE["tall"]
    front = y - deep / 2
    put("wall", box(wide, deep, tall), "wall", loc=(x, y, base + tall / 2), bevel=0.16, segs=6, soft=0)
    SHAPES["wall"] = bpy.data.objects["wall"]
    put("roof", prism(swoop_roof(wide / 2, HOUSE["roof"], HOUSE["flare"]), deep + 0.6), "roof",
        loc=(x, y, base + tall - 0.04), bevel=0.11, segs=6, soft=1)
    cx, cy = x + 0.72, y + 0.28
    ctop = base + tall - 0.04 + roof_z(0.72) + 0.7
    put("chimney", cylinder(0.27, 0.95, 28, top=0.21), "frame", loc=(cx, cy, ctop - 0.42), rot=(0.05, 0.1, 0.0), bevel=0.05, segs=4)
    put("chimney_cap", cylinder(0.3, 0.1, 28), "wall", loc=(cx + 0.04, cy, ctop + 0.03), rot=(0.05, 0.1, 0.0), bevel=0.04, segs=4)
    SHAPES["chimney_top"] = V((cx + 0.05, cy, ctop + 0.12))
    wx, wz = x - 0.55, base + 0.88
    turn = (math.pi / 2, 0.0, 0.0)  # cylinders stand up by default; this lays them facing the camera
    put("frame", cylinder(0.43, 0.1, 40), "frame", loc=(wx, front - 0.03, wz), rot=turn, bevel=0.03, segs=3)
    put("glass", cylinder(0.33, 0.1, 40), "glass", loc=(wx, front - 0.08, wz), rot=turn, bevel=0.02, segs=3)
    SHAPES["glass_mat"] = MATS["glass"][1]
    put("bar_v", box(0.05, 0.06, 0.66), "frame", loc=(wx, front - 0.14, wz), bevel=0.01, segs=2)
    put("bar_h", box(0.66, 0.06, 0.05), "frame", loc=(wx, front - 0.14, wz), bevel=0.01, segs=2)
    for side, sx in (("l", wx - 0.62), ("r", wx + 0.62)):
        put(f"shutter_{side}", box(0.3, 0.07, 0.72), "mail", loc=(sx, front - 0.05, wz), bevel=0.04, segs=3)
    door(x + 0.78, front, base, turn)
    put("step", box(0.9, 0.4, 0.12), "stone", loc=(x + 0.78, front - 0.26, base + 0.04), bevel=0.05, segs=4)


def door(dx, front, base, turn):
    """The door hangs from a hinge on its left edge, so it can swing open for the resident."""
    hinge = empty("door_hinge", (dx - 0.29, front - 0.03, base))
    put("door", box(0.58, 0.12, 0.78), "door", loc=(0.29, 0, 0.39), bevel=0.05, segs=4, parent=hinge)
    put("door_arch", cylinder(0.29, 0.12, 32), "door", loc=(0.29, 0, 0.78), rot=turn, bevel=0.03, segs=3, parent=hinge)
    put("knob", blob(0.05, 0.05, 0.05, 0.0, u=12, v=8), "gold", loc=(0.46, -0.09, 0.42), parent=hinge)
    SHAPES["hinge"] = hinge


def path_and_posts():
    """Stepping stones from the jetty up to the door, and a lantern at the end of the jetty."""
    stones = ((1.5, -1.8), (1.2, -1.55), (0.9, -1.3), (0.8, -1.02))
    for i, (x, y) in enumerate(stones):
        put(f"stone{i}", cylinder(0.24, 0.07, 24), "stone", loc=(x, y, ground(x, y) + 0.02), bevel=0.025, segs=3)
    put("lamp_post", cylinder(0.035, 0.85, 12), "wood", loc=(2.12, -3.25, 0.42), bevel=0.01, segs=2)
    put("lamp_ball", blob(0.13, 0.13, 0.13, 0.0, u=16, v=10), "lantern", loc=(2.12, -3.25, 0.92))


def mailbox():
    """Where the letters land: a plump red mailbox on a post, with a flag that pops up on delivery."""
    x, y = 0.1, -1.5
    z = ground(x, y) - 0.04
    put("mail_post", cylinder(0.05, 0.62, 14), "wood", loc=(x, y, z + 0.3), bevel=0.012, segs=2)
    put("mail_body", box(0.5, 0.34, 0.3), "mail", loc=(x, y, z + 0.76), bevel=0.09, segs=5)
    put("mail_dome", cylinder(0.17, 0.5, 24), "mail", loc=(x, y, z + 0.91), rot=(0.0, math.pi / 2, 0.0), bevel=0.02, segs=3)
    flag = put("mail_flag", box(0.04, 0.14, 0.2), "gold", loc=(x + 0.27, y, z + 0.86), bevel=0.02, segs=3)
    SHAPES["flag"] = (flag, V((x + 0.27, y, z + 0.76)))
    SHAPES["mailbox"] = V((x, y, 0.0))


def jetty():
    for i in range(7):
        put(f"plank{i}", box(0.95, 0.31, 0.08), "wood", loc=(1.6, -2.0 - i * 0.36, 0.17), bevel=0.03, segs=3)
    for i, (px, py) in enumerate(((1.08, -2.2), (2.12, -2.2), (1.08, -4.3), (2.12, -4.3))):
        put(f"post{i}", cylinder(0.085, 0.9, 20), "wood", loc=(px, py, -0.05), bevel=0.025, segs=3)


def boat():
    """The little sailboat. Every part hangs off one pivot, so the whole boat can sail, turn and bob."""
    root = empty("boat_root")
    hull = put("hull", blob(0.9, 0.42, 0.34, 0.0, u=32, v=18), "hull", loc=(0, 0, 0.18), soft=1, parent=root)
    for vert in hull.data.vertices:  # slice the top off so it has a deck, then round it again
        if vert.co.z > 0.1:
            vert.co.z = 0.1 + (vert.co.z - 0.1) * 0.08
    put("mast", cylinder(0.045, 1.7, 16), "wood", loc=(0.0, 0.0, 1.05), bevel=0.012, segs=2, parent=root)
    sail = put("sail", sail_cloth(0.9, 1.5, 0.16), "sail", loc=(0.0, 0.0, 0.34), parent=root)
    cloth = sail.modifiers.new("thick", "SOLIDIFY")
    cloth.thickness, cloth.offset = 0.05, 0.0
    sail.modifiers.new("soft", "SUBSURF").levels = 1
    put("pennant", prism([(0, 0), (0.34, 0.1), (0, 0.2)], 0.03), "mail", loc=(0.0, 0.0, 1.88), bevel=0.01, segs=2, parent=root)
    put("porthole", cylinder(0.1, 0.06, 20), "gold", loc=(0.18, -0.4, 0.3), rot=(math.pi / 2, 0, 0), bevel=0.015, segs=2, parent=root)
    SHAPES["boat"] = root


def clouds():
    SHAPES["clouds"] = []
    for n, (cx, cy, cz, size) in enumerate(((-3.4, 1.4, 4.35, 1.0), (3.7, 3.0, 4.5, 0.8), (0.3, 7.5, 4.3, 1.4))):
        pieces = []
        for k, (dx, dz, r) in enumerate(((0.0, 0.0, 0.62), (0.7, -0.08, 0.5), (-0.7, -0.1, 0.48), (0.28, 0.32, 0.46), (-0.3, 0.3, 0.4))):
            pieces.append(put(f"cloud{n}{k}", blob(r * size, r * size * 0.8, r * size * 0.7, 0.05, seed=n + k, u=28, v=16), "cloud",
                              loc=(cx + dx * size, cy, cz + dz * size), soft=1))
        SHAPES["clouds"].append(pieces)


def night_sky():
    # The camera looks down at the island, so every pixel of sky is below the horizon line. A dome above the
    # horizon would sit out of frame, so the stars hang along the camera's own view rays instead.
    random.seed(11)
    SHAPES["night"] = []
    eye = V((0.0, -15.6, 6.4))

    def along_view(yaw, pitch_degrees):
        pitch = math.radians(pitch_degrees)
        return eye + V((math.sin(yaw) * math.cos(pitch), math.cos(yaw) * math.cos(pitch), math.sin(pitch))) * 40

    for i in range(70):
        r = random.uniform(0.05, 0.11)
        spot = along_view(random.uniform(-0.5, 0.5), random.uniform(-15.5, -7.5))
        SHAPES["night"].append(put(f"star{i}", blob(r, r, r, 0.0, u=8, v=6), "star", loc=spot))
    SHAPES["night"].append(put("starmoon", blob(1.2, 1.2, 1.2, 0.0, u=32, v=18), "star", loc=along_view(-0.4, -9.5)))
    for obj in SHAPES["night"]:
        obj.hide_render = True


# ---------------------------------------------------------------- the cast
def make_person(tag, top, trim, pants, size):
    """A little big-headed person: head, torso, two arms and two legs hanging from pivots that swing."""
    root = empty(f"{tag}_root")
    root.scale = (size,) * 3

    def bit(name, bm, mat, loc, parent=root, **kw):
        return put(f"{tag}_{name}", bm, mat, loc=loc, parent=parent, **kw)

    bit("torso", blob(0.21, 0.18, 0.27, 0.0, u=24, v=14), top, (0, 0, 0.52), soft=1)
    head = empty(f"{tag}_head", (0, 0, 0.78), root)
    bit("skull", blob(0.27, 0.25, 0.26, 0.0, u=32, v=18), "skin", (0, 0, 0.2), head, soft=1)
    for sx in (-1, 1):  # big shiny eyes with a sparkle, rosy cheeks
        bit(f"eye{sx}", blob(0.08, 0.05, 0.085, 0.0, u=16, v=10), "eye", (sx * 0.1, -0.22, 0.25), head)
        bit(f"pupil{sx}", blob(0.045, 0.03, 0.05, 0.0, u=12, v=8), "pupil", (sx * 0.1, -0.265, 0.25), head)
        bit(f"spark{sx}", blob(0.016, 0.012, 0.016, 0.0, u=8, v=6), "eye", (sx * 0.09, -0.285, 0.275), head)
        bit(f"cheek{sx}", blob(0.055, 0.02, 0.04, 0.0, u=12, v=8), "cheek", (sx * 0.17, -0.2, 0.1), head)
    bit("nose", blob(0.04, 0.04, 0.04, 0.0, u=12, v=8), "skin", (0, -0.265, 0.17), head)
    bit("mouth", blob(0.06, 0.02, 0.02, 0.0, u=12, v=8), "mouth", (0, -0.255, 0.08), head)
    arms, legs = [], []
    for side, sx in (("l", -1), ("r", 1)):
        arm = empty(f"{tag}_arm_{side}", (sx * 0.24, 0, 0.7), root)
        bit(f"sleeve_{side}", cylinder(0.065, 0.26, 16), top, (0, 0, -0.13), arm, bevel=0.03, segs=3)
        bit(f"hand_{side}", blob(0.075, 0.075, 0.075, 0.0, u=14, v=8), "skin", (0, 0, -0.29), arm)
        arms.append(arm)
        leg = empty(f"{tag}_leg_{side}", (sx * 0.1, 0, 0.28), root)
        bit(f"pants_{side}", cylinder(0.075, 0.26, 16), pants, (0, 0, -0.13), leg, bevel=0.03, segs=3)
        bit(f"shoe_{side}", blob(0.09, 0.14, 0.06, 0.0, u=14, v=8), "door", (0, -0.04, -0.27), leg)
        legs.append(leg)
    letter = bit("letter", box(0.2, 0.02, 0.14), "letter", (0, -0.08, -0.32), arms[1], bevel=0.008, segs=2)
    bit("stamp", box(0.05, 0.022, 0.04), "mail", (0.06, -0.01, 0.04), letter)
    letter.scale = (0.001,) * 3
    return {"root": root, "head": head, "arm_l": arms[0], "arm_r": arms[1], "leg_l": legs[0], "leg_r": legs[1],
            "letter": letter, "size": size, "tag": tag}


def mailman():
    man = make_person("mailman", "uniform", "cap", "uniform", 0.9)
    head, root = man["head"], man["root"]
    put("mailman_cap", blob(0.285, 0.27, 0.15, 0.0, u=28, v=14), "cap", loc=(0, 0.0, 0.4), parent=head, soft=1)
    put("mailman_brim", blob(0.2, 0.15, 0.03, 0.0, u=20, v=8), "cap", loc=(0, -0.22, 0.34), parent=head, soft=1)
    put("mailman_bag", box(0.3, 0.14, 0.24), "bag", loc=(-0.27, 0.02, 0.42), bevel=0.05, segs=3, parent=root)
    put("mailman_flap", box(0.31, 0.15, 0.08), "gold", loc=(-0.27, 0.02, 0.52), bevel=0.03, segs=3, parent=root)
    return man


def resident():
    pal = make_person("resident", "sweater", "hair", "pants", 0.9)
    head = pal["head"]
    for i, (x, z, r) in enumerate(((0.0, 0.47, 0.11), (-0.1, 0.43, 0.09), (0.1, 0.43, 0.09))):
        put(f"resident_hair{i}", blob(r, r, r * 0.9, 0.0, u=14, v=8), "hair", loc=(x, 0.03, z), parent=head, soft=1)
    return pal


def gear():
    """A cog for the thought bubble: a hub with eight teeth, turning about the front-to-back axis."""
    pivot = empty("gear_pivot")
    put("gear_hub", cylinder(0.1, 0.05, 24), "gear", rot=(math.pi / 2, 0, 0), bevel=0.01, segs=2, parent=pivot)
    for k in range(8):
        a = 2 * math.pi * k / 8
        put(f"gear_tooth{k}", box(0.05, 0.05, 0.07), "gear", loc=(0.12 * math.cos(a), 0, 0.12 * math.sin(a)),
            rot=(0, math.pi / 2 - a, 0), bevel=0.01, segs=2, parent=pivot)
    return pivot


def bubble():
    """The thought bubble: a puffy cloud with a turning gear and a lightbulb in it, and three small trail bubbles."""
    root = empty("bubble_root", (1.5, -1.1, 2.75))
    for k, (x, z, r) in enumerate(((0.0, 0.0, 0.55), (0.6, -0.05, 0.42), (-0.6, -0.08, 0.42), (0.3, 0.35, 0.38), (-0.3, 0.33, 0.36))):
        put(f"bubble{k}", blob(r, r * 0.55, r * 0.8, 0.0, u=24, v=14), "bubble", loc=(x, 0, z), soft=1, parent=root)
    for k, (x, z, r) in enumerate(((-0.55, -0.62, 0.12), (-0.82, -0.95, 0.08), (-1.0, -1.2, 0.05))):
        put(f"trail{k}", blob(r, r, r, 0.0, u=14, v=8), "bubble", loc=(x, 0, z), parent=root)
    put("bulb_glass", blob(0.17, 0.17, 0.18, 0.0, u=20, v=12), "bulb", loc=(-0.3, -0.42, 0.1), parent=root)
    put("bulb_neck", cylinder(0.07, 0.1, 16), "gear", loc=(-0.3, -0.42, -0.07), bevel=0.01, segs=2, parent=root)
    put("bulb_base", cylinder(0.06, 0.05, 16), "gear", loc=(-0.3, -0.42, -0.14), bevel=0.01, segs=2, parent=root)
    sparks = []
    for k in range(4):
        a = math.radians(45 + 90 * k)
        sparks.append(put(f"idea_ray{k}", box(0.035, 0.035, 0.13), "spark",
                          loc=(-0.3 + 0.3 * math.cos(a), -0.42, 0.1 + 0.3 * math.sin(a)), rot=(0, math.pi / 2 - a, 0),
                          bevel=0.01, segs=2, parent=root))
    cog = gear()
    cog.parent, cog.location = root, (0.35, -0.42, 0.02)
    SHAPES["bubble"] = (root, cog, sparks)


def smoke():
    puffs = []
    for k in range(4):
        puffs.append(put(f"smoke{k}", blob(0.16, 0.16, 0.14, 0.05, seed=k, u=16, v=10), "smoke", loc=(0, 0, -3)))
    SHAPES["smoke"] = puffs


# ---------------------------------------------------------------- the story: who goes where, and when
E_SEA = V((5.6, -3.7, 0.0))      # where the boat slips into and out of the picture
DOCK = V((3.0, -4.55, 0.0))      # where it ties up, just east of the jetty end
JETTY_END = V((1.6, -4.2, 0.0))
GANGWAY = V((2.3, -4.6, 0.0))  # a step across the water, past the end posts
JETTY_TOP = V((1.55, -2.0, 0.0))
POST_SPOT = V((0.45, -1.5, 0.0))  # where the mailman stands to use the mailbox
WAIT_SPOT = V((0.7, -1.85, 0.0))  # and where he waits while the resident reads
DOORSTEP = V((0.78, -0.9, 0.0))
INSIDE = V((0.78, -0.05, 0.0))    # indoors: hidden inside the wall
READ_SPOT = V((0.38, -1.4, 0.0))  # where the resident stands to use the mailbox
LANE = [V(p) for p in ((1.6, -4.2, 0.0), (1.6, -4.0, 0.0), (1.6, -2.0, 0.0), (1.2, -1.6, 0.0), (0.85, -1.38, 0.0), (0.45, -1.5, 0.0))]
BOAT_TRACK = [(0.0, 0.07, [E_SEA, V((4.4, -4.1, 0.0)), DOCK]),
              (0.91, 0.99, [DOCK, V((4.4, -5.0, 0.0)), E_SEA])]
BOAT_HEADING = math.atan2((DOCK - V((4.4, -4.1, 0.0))).y, (DOCK - V((4.4, -4.1, 0.0))).x)  # the bow points west on arrival
DECK = V((-0.15, 0.0, 0.0))  # where the mailman stands, in the boat's own frame
MAN_TRACK = [(0.075, 0.095, None),  # filled in below: from the deck to the jetty
             (0.095, 0.20, LANE),
             (0.24, 0.27, [POST_SPOT, WAIT_SPOT]),
             (0.73, 0.75, [WAIT_SPOT, POST_SPOT]),
             (0.78, 0.89, LANE[::-1]),
             (0.89, 0.905, None)]  # and from the jetty back to the deck
RES_TRACK = [(0.27, 0.31, [INSIDE, V((0.78, -0.55, 0.0)), DOORSTEP]),
             (0.31, 0.35, [DOORSTEP, V((0.72, -1.15, 0.0)), READ_SPOT]),
             (0.38, 0.42, [READ_SPOT, V((0.72, -1.15, 0.0)), DOORSTEP]),
             (0.67, 0.71, [DOORSTEP, V((0.72, -1.15, 0.0)), READ_SPOT]),
             (0.74, 0.78, [READ_SPOT, V((0.72, -1.15, 0.0)), DOORSTEP]),
             (0.78, 0.80, [DOORSTEP, V((0.78, -0.55, 0.0)), INSIDE])]


def smooth(t):
    return t * t * (3 - 2 * t)


def clamp(t):
    return max(0.0, min(1.0, t))


def mix(a, b, k):
    return a + (b - a) * k


def window(t, a, b, c, d):
    """0 before a, easing up to 1 at b, staying 1 until c, easing back to 0 at d."""
    return smooth(clamp((t - a) / (b - a))) * (1 - smooth(clamp((t - c) / (d - c))))


def along(route, u):
    lengths = [(route[i + 1] - route[i]).length for i in range(len(route) - 1)]
    left = clamp(u) * sum(lengths)
    for i, seg in enumerate(lengths):
        if left <= seg or i == len(lengths) - 1:
            return route[i].lerp(route[i + 1], clamp(left / seg)), i
        left -= seg
    return route[-1], len(route) - 2


def follow(track, t, rest):
    """Where an actor is at time t, which way it is going (None when standing still)."""
    pos = rest
    for t0, t1, pts in track:
        if t < t0:
            break
        if t <= t1:
            where, seg = along(pts, (t - t0) / (t1 - t0))
            return where, pts[seg + 1] - pts[seg]
        pos = pts[-1]
    return pos, None


def turn_toward(now, target, rate):
    return now + ((target - now + math.pi) % (2 * math.pi) - math.pi) * rate


def facing(direction):
    """The turn that points a person's front (-Y) along `direction`."""
    return math.atan2(direction.x, -direction.y)


def deck_spot(boat_pos, boat_heading):
    c, s = math.cos(boat_heading), math.sin(boat_heading)
    return boat_pos + V((DECK.x * c, DECK.x * s, 0.0))


class Mover:
    """Remembers which way a person is turned and how far they have walked, so frames flow into each other."""

    def __init__(self, heading):
        self.heading, self.phase, self.last = heading, 0.0, None

    def step(self, pos, direction, look_at):
        target = facing(direction) if direction is not None else facing(look_at - pos)
        self.heading = turn_toward(self.heading, target, 0.3)
        moved = 0.0 if self.last is None else (pos - self.last).length
        self.phase += moved * 6.0
        self.last = pos.copy()
        return min(1.0, moved * 30.0)


def boat_pose(t, heading):
    """(position, heading, size, bob) for the boat at time t."""
    pos, direction = follow(BOAT_TRACK, t, E_SEA)
    if direction is not None:
        heading = turn_toward(heading, math.atan2(direction.y, direction.x), 0.12)
    size = max(0.001, smooth(clamp(t / 0.02)) * (1 - smooth(clamp((t - 0.97) / 0.02))))
    return pos, heading, size


def mailman_where(t, boat_pos, boat_heading, mover):
    """(position, walk amount) for the mailman: aboard, walking, or waiting."""
    aboard = t < 0.075 or t >= 0.905
    docked = deck_spot(DOCK, BOAT_HEADING)
    track = [(a, b, [docked, GANGWAY, LANE[0]] if i == 0 else [LANE[0], GANGWAY, docked] if i == 5 else pts) for i, (a, b, pts) in enumerate(MAN_TRACK)]
    pos, direction = follow(track, t, docked)
    if aboard:
        pos, direction = deck_spot(boat_pos, boat_heading), None
    pos = V((pos.x, pos.y, ground(pos.x, pos.y)))
    look = SHAPES["mailbox"] if t < 0.24 else V((0.78, -0.5, 0.0)) if t < 0.74 else SHAPES["mailbox"]
    if aboard:
        look = pos + V((math.cos(boat_heading), math.sin(boat_heading), 0.0))
    return pos, mover.step(pos, direction, look)


def resident_where(t, mover):
    pos, direction = follow(RES_TRACK, t, INSIDE)
    pos = V((pos.x, pos.y, ground(pos.x, pos.y)))
    at_mailbox = 0.31 < t < 0.42 or 0.67 < t < 0.78
    look = SHAPES["mailbox"] if at_mailbox else V((0.78, -9.0, 0.0))  # otherwise: facing the camera
    return pos, mover.step(pos, direction, look)


# ---------------------------------------------------------------- the story: what they do with their arms
def man_arms(t):
    """(right arm, left arm, head nod, carrying) for the mailman. None means: just swing while walking."""
    carrying = window(t, 0.07, 0.075, 0.215, 0.22) + window(t, 0.765, 0.77, 2.0, 3.0) > 0.5
    right = -0.6 if carrying else None
    reach = window(t, 0.20, 0.21, 0.225, 0.235) + window(t, 0.75, 0.76, 0.775, 0.785)
    if reach > 0:
        right = mix(right or 0.0, -1.35, reach)
    wave = window(t, 0.47, 0.48, 0.53, 0.54)
    left = mix(0.0, -2.7 + 0.35 * math.sin(t * 420), wave) if wave > 0 else None
    return right, left, 0.0, carrying


def res_arms(t):
    """(right arm, left arm, head nod, carrying, hop) for the resident."""
    carrying = window(t, 0.365, 0.37, 0.545, 0.55) + window(t, 0.655, 0.66, 0.725, 0.73) > 0.5
    right = -0.7 if carrying else None
    reach = window(t, 0.35, 0.36, 0.375, 0.385) + window(t, 0.71, 0.72, 0.735, 0.745)
    if reach > 0:
        right = mix(right or 0.0, -1.35, reach)
    nod = 0.4 * window(t, 0.385, 0.4, 0.53, 0.55)
    think = window(t, 0.44, 0.46, 0.57, 0.585)
    if think > 0:
        right = mix(right or 0.0, -2.05, think)
        nod += 0.12 * math.sin(t * 160) * think
    idea = window(t, 0.58, 0.585, 0.625, 0.645)
    left = None
    if idea > 0:
        right, left = mix(right or 0.0, -2.9, idea), -2.9 * idea
        nod -= 0.2 * idea
    hop = 0.28 * math.sin(math.pi * clamp((t - 0.58) / 0.04))
    return right, left, nod, carrying, hop


def pose_person(person, f, mover, pos, walk, arms, nod, hop, size):
    """Put one person's pivots where they should be on frame f, and key them."""
    right, left = arms
    swing = math.sin(mover.phase) * walk
    root = person["root"]
    root.location = V((pos.x, pos.y, pos.z + hop + 0.025 * abs(swing)))
    root.rotation_euler = (0, 0, mover.heading)
    root.scale = (person["size"] * size,) * 3
    person["head"].rotation_euler = (nod, 0, 0)
    person["arm_r"].rotation_euler = (-0.55 * swing if right is None else right, 0, 0)
    person["arm_l"].rotation_euler = (0.55 * swing if left is None else left, 0, 0)
    person["leg_l"].rotation_euler = (0.65 * swing, 0, 0)
    person["leg_r"].rotation_euler = (-0.65 * swing, 0, 0)
    for part in ("root", "head", "arm_l", "arm_r", "leg_l", "leg_r"):
        person[part].keyframe_insert("rotation_euler", frame=f)
    root.keyframe_insert("location", frame=f)
    root.keyframe_insert("scale", frame=f)


def key_letter(person, f, shown):
    person["letter"].scale = (max(0.001, shown),) * 3
    person["letter"].keyframe_insert("scale", frame=f)


def key_boat(f, t, heading):
    pos, heading, size = boat_pose(t, heading)
    root = SHAPES["boat"]
    bob = math.sin(2 * math.pi * 6 * t)
    root.location = V((pos.x, pos.y, 0.04 + 0.035 * bob))
    root.rotation_euler = (0.04 * bob, 0.05 * math.sin(2 * math.pi * 6 * t + 1.0), heading)
    root.scale = (size,) * 3
    for prop in ("location", "rotation_euler", "scale"):
        root.keyframe_insert(prop, frame=f)
    return pos, heading, size


def key_house(f, t):
    """The door swings, the flag pops up, the window glows when someone is home, and smoke curls from the chimney."""
    door_open = window(t, 0.25, 0.28, 0.31, 0.33) + window(t, 0.76, 0.78, 0.80, 0.82)
    hinge = SHAPES["hinge"]
    hinge.rotation_euler = (0, 0, -1.45 * door_open)
    hinge.keyframe_insert("rotation_euler", frame=f)
    up = window(t, 0.225, 0.235, 0.365, 0.375) + window(t, 0.725, 0.735, 0.755, 0.765)
    flag, foot = SHAPES["flag"]
    flag.rotation_euler = (0, 1.3 * (1 - up), 0)
    flag.location = foot + V((0.1 * (1 - up), 0.0, 0.1 - 0.08 * (1 - up)))  # lying down until a letter lands
    flag.keyframe_insert("location", frame=f)
    flag.keyframe_insert("rotation_euler", frame=f)
    home = 1 - window(t, 0.29, 0.31, 0.78, 0.80)
    glass = SHAPES["glass_mat"].inputs["Emission Strength"]
    glass.default_value = GLOW["glass"][0] + 2.5 * home
    glass.keyframe_insert("default_value", frame=f)
    chimney = SHAPES["chimney_top"]
    for k, puff in enumerate(SHAPES["smoke"]):
        u = (2 * t + k / 4) % 1.0
        puff.location = chimney + V((0.2 * u + 0.05 * math.sin(u * 9), 0.0, 0.1 + 0.55 * u))
        puff.scale = (max(0.001, math.sqrt(math.sin(math.pi * u)) * (0.7 + 0.9 * u)),) * 3
        puff.keyframe_insert("location", frame=f)
        puff.keyframe_insert("scale", frame=f)


def key_bubble(f, t):
    """The thought bubble pops in while the resident thinks, the cog turns, the bulb flickers, then flashes."""
    root, cog, sparks = SHAPES["bubble"]
    shown = window(t, 0.42, 0.45, 0.62, 0.65)
    root.scale = (max(0.001, shown * (1 + 0.1 * math.sin(math.pi * clamp((t - 0.42) / 0.05)))),) * 3
    root.keyframe_insert("scale", frame=f)
    cog.rotation_euler = (0, 2 * math.pi * 3 * clamp((t - 0.42) / 0.22), 0)
    cog.keyframe_insert("rotation_euler", frame=f)
    flash = math.exp(-(((t - 0.585) / 0.012) ** 2))
    bulb = SHAPES["bulb_mat"].inputs["Emission Strength"]
    bulb.default_value = (0.7 + 0.5 * math.sin(t * 300)) if t < 0.58 else 4.0 + 9.0 * flash
    bulb.keyframe_insert("default_value", frame=f)
    rays = window(t, 0.58, 0.588, 0.60, 0.625)
    for ray in sparks:
        ray.scale = (max(0.001, rays),) * 3
        ray.keyframe_insert("scale", frame=f)


def key_world(f, turn):
    """The foam breathes and the clouds drift and come back."""
    foam = SHAPES["foam"]
    breath = 1.0 + 0.025 * math.sin(2 * turn)
    foam.scale = (breath, breath, 1.0)
    foam.keyframe_insert("scale", frame=f)
    for n, pieces in enumerate(SHAPES["clouds"]):
        for piece in pieces:
            if "home_loc" not in piece:
                piece["home_loc"] = tuple(piece.location)
            x, y, z = piece["home_loc"]
            piece.location = (x + 0.45 * math.sin(turn + n * 2.1), y, z + 0.06 * math.sin(2 * turn + n))
            piece.keyframe_insert("location", frame=f)


def key_camera(f, turn):
    """A little hand-held sway, so the shot feels alive."""
    cam = bpy.data.objects["cam"]
    cam.location = V((0.0, -15.6, 6.4)) + V((0.5 * math.sin(turn), 0.0, 0.1 * math.cos(turn)))
    cam.rotation_euler = (V((0.0, 0.1, 0.15)) - cam.location).to_track_quat("-Z", "Y").to_euler()
    cam.keyframe_insert("location", frame=f)
    cam.keyframe_insert("rotation_euler", frame=f)


def animate(man, pal):
    prefs = bpy.context.preferences.edit
    prefs.keyframe_new_interpolation_type = "LINEAR"
    scene = bpy.context.scene
    scene.frame_start, scene.frame_end = 1, LOOP
    boat_heading = BOAT_HEADING
    man_mover, res_mover = Mover(facing(V((0.0, 1.0, 0.0)))), Mover(0.0)
    for f in range(1, LOOP + 2):  # one extra frame, equal to the first, so the last key leads back and the glb loops
        t = (f - 1) / LOOP
        boat_pos, boat_heading, boat_size = key_boat(f, t, boat_heading)
        pos, walk = mailman_where(t, boat_pos, boat_heading, man_mover)
        right, left, nod, carrying = man_arms(t)
        aboard = t < 0.075 or t >= 0.905
        pose_person(man, f, man_mover, pos, walk, (right, left), nod, 0.0, boat_size if aboard else 1.0)
        key_letter(man, f, 1.0 if carrying else 0.0)
        pos, walk = resident_where(t, res_mover)
        right, left, nod, carrying, hop = res_arms(t)
        pose_person(pal, f, res_mover, pos, walk, (right, left), nod, hop, 1.0)
        key_letter(pal, f, 1.0 if carrying else 0.0)
        key_house(f, t)
        key_bubble(f, t)
        key_world(f, 2 * math.pi * t)
        key_camera(f, 2 * math.pi * t)
    scene.frame_set(1)
    prefs.keyframe_new_interpolation_type = "BEZIER"


# ---------------------------------------------------------------- stage
def stage():
    scene = bpy.context.scene
    scene.render.engine = "BLENDER_EEVEE"
    scene.render.fps = FPS
    scene.render.resolution_x, scene.render.resolution_y = WIDE, HIGH
    scene.view_settings.view_transform = "Standard"
    scene.view_settings.exposure = 0.25
    if hasattr(scene.eevee, "use_raytracing"):
        scene.eevee.use_raytracing = True
    world = bpy.data.worlds.new("sky")
    world.use_nodes = True
    tree = world.node_tree
    geometry, split, span = tree.nodes.new("ShaderNodeTexCoord"), tree.nodes.new("ShaderNodeSeparateXYZ"), tree.nodes.new("ShaderNodeMapRange")
    ramp = tree.nodes.new("ShaderNodeValToRGB")
    span.clamp = True
    for name, value in (("From Min", 0.5), ("From Max", 1.0), ("To Min", 0.0), ("To Max", 1.0)):
        span.inputs[name].default_value = value
    tree.links.new(geometry.outputs["Window"], split.inputs[0])
    tree.links.new(split.outputs["Y"], span.inputs["Value"])
    tree.links.new(span.outputs["Result"], ramp.inputs["Fac"])
    tree.links.new(ramp.outputs["Color"], tree.nodes["Background"].inputs["Color"])
    scene.world = world
    cam = bpy.data.cameras.new("cam")
    cam.lens = 36
    cam.dof.use_dof = True
    cam.dof.focus_object = SHAPES["wall"]
    cam.dof.aperture_fstop = 7.0
    eye = bpy.data.objects.new("cam", cam)
    eye.location = V((0.0, -15.6, 6.4))
    eye.rotation_euler = (V((0.0, 0.1, 0.15)) - eye.location).to_track_quat("-Z", "Y").to_euler()
    scene.collection.objects.link(eye)
    scene.camera = eye
    lamps = {}
    for name, kind, spot in (("sun", "SUN", (-6.0, -6.0, 5.0)), ("fill", "AREA", (7.0, -6.0, 3.5)), ("rim", "AREA", (5.5, 9.0, 5.5))):
        light = bpy.data.lights.new(name, kind)
        if kind == "SUN":
            light.angle = math.radians(8)
        else:
            light.size = 6.0 if name == "fill" else 4.0
        obj = bpy.data.objects.new(name, light)
        obj.location = spot
        obj.rotation_euler = (V((0, 0, 0.8)) - V(spot)).to_track_quat("-Z", "Y").to_euler()
        scene.collection.objects.link(obj)
        lamps[name] = light
    glow = bpy.data.lights.new("window", "POINT")
    glow.shadow_soft_size = 0.25
    lamp = bpy.data.objects.new("window", glow)
    scene.collection.objects.link(lamp)
    lamps["window"], lamps["ramp"] = glow, ramp
    return scene, lamp, lamps


def mood(scene, lamp, lamps, spot, night):
    recolor(night)
    ramp = lamps["ramp"].color_ramp
    ramp.elements[0].position, ramp.elements[1].position = 0.0, 1.0
    horizon, top = ("1d4a55", "07131f") if night else ("ffdcb8", "86cfdc")
    ramp.elements[0].color, ramp.elements[1].color = (*rgb(horizon), 1), (*rgb(top), 1)
    for obj in SHAPES.get("night", []):
        obj.hide_render = not night
    if night:
        lamps["sun"].energy, lamps["sun"].color = 1.7, (0.55, 0.68, 1.0)
        lamps["fill"].energy, lamps["fill"].color = 80.0, (0.5, 0.65, 1.0)
        lamps["rim"].energy, lamps["rim"].color = 160.0, (0.6, 0.75, 1.0)
        lamps["window"].energy, lamps["window"].color = 160.0, (1.0, 0.7, 0.3)
    else:  # golden hour: warm sun low in the sky, cool fill, and a bright rim light from behind
        lamps["sun"].energy, lamps["sun"].color = 4.2, (1.0, 0.8, 0.6)
        lamps["fill"].energy, lamps["fill"].color = 260.0, (0.72, 0.86, 1.0)
        lamps["rim"].energy, lamps["rim"].color = 520.0, (1.0, 0.9, 0.78)
        lamps["window"].energy = 0.0
    lamp.location = spot


def shoot(scene, name, transparent=False):
    RENDERS.mkdir(parents=True, exist_ok=True)
    scene.render.film_transparent = transparent
    scene.render.image_settings.media_type = "IMAGE"
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGBA" if transparent else "RGB"
    scene.render.resolution_x, scene.render.resolution_y = WIDE, HIGH
    scene.eevee.taa_render_samples = 96
    scene.frame_set(HERO)
    path = RENDERS / name
    scene.render.filepath = str(path)
    bpy.ops.render.render(write_still=True)
    say(f"ISLAND still={name} bytes={path.stat().st_size}")


def peek(scene, frames):
    """A few small stills from across the story, to check the acting without rendering a movie."""
    RENDERS.mkdir(parents=True, exist_ok=True)
    scene.render.film_transparent = False
    scene.render.image_settings.media_type = "IMAGE"
    scene.render.image_settings.file_format = "PNG"
    scene.render.resolution_x, scene.render.resolution_y = VIDEO_WIDE, VIDEO_HIGH
    scene.eevee.taa_render_samples = 32
    for f in frames:
        scene.frame_set(f)
        scene.render.filepath = str(RENDERS / f"peek-{f:03d}.png")
        bpy.ops.render.render(write_still=True)
        say(f"ISLAND peek={f}")


def movie(scene):
    """The 16 second loop as an H.264 mp4."""
    RENDERS.mkdir(parents=True, exist_ok=True)
    scene.render.film_transparent = False
    scene.render.resolution_x, scene.render.resolution_y = VIDEO_WIDE, VIDEO_HIGH
    scene.eevee.taa_render_samples = 40
    scene.frame_start, scene.frame_end = 1, LOOP
    scene.render.image_settings.media_type = "VIDEO"
    scene.render.ffmpeg.format, scene.render.ffmpeg.codec = "MPEG4", "H264"
    scene.render.ffmpeg.constant_rate_factor = "HIGH"
    scene.render.ffmpeg.ffmpeg_preset = "GOOD"
    for old in RENDERS.glob("island-loop*.mp4"):  # last run's movie goes, so the new one is the only match
        old.unlink()
    scene.render.filepath = str(RENDERS / "island-loop")
    bpy.ops.render.render(animation=True)
    made = sorted(RENDERS.glob("island-loop*.mp4"))
    if made:
        made[-1].replace(RENDERS / "island-loop.mp4")  # Blender adds the frame range to the name; we want a plain one
    say(f"ISLAND movie=island-loop.mp4 bytes={(RENDERS / 'island-loop.mp4').stat().st_size}")


def export():
    bpy.ops.object.select_all(action="DESELECT")
    for obj in bpy.data.objects:
        if obj.type in ("MESH", "EMPTY") and not obj.name.startswith("star"):
            obj.select_set(True)
    bpy.context.scene.frame_set(1)
    bpy.ops.export_scene.gltf(filepath=str(GLB), export_format="GLB", use_selection=True, export_apply=True,
                              export_draco_mesh_compression_enable=True, export_animations=True,
                              export_animation_mode="ACTIVE_ACTIONS", export_frame_range=True)
    say(f"ISLAND glb={GLB.name} bytes={GLB.stat().st_size}")


MIN_BLENDER = (5, 0, 0)  # image_settings.media_type arrived in Blender 5.0; the .glb was built with 5.3


def main():
    if bpy.app.version < MIN_BLENDER:
        found = ".".join(str(part) for part in bpy.app.version)
        need = ".".join(str(part) for part in MIN_BLENDER)
        raise SystemExit(f"build_island.py needs Blender {need} or newer (the .glb was built with 5.3), found {found}.")
    quick = "--peek" in sys.argv
    bpy.ops.wm.read_factory_settings(use_empty=True)
    make_materials()
    SHAPES["bulb_mat"] = MATS["bulb"][1]
    island()
    trees()
    flowers()
    house()
    path_and_posts()
    mailbox()
    jetty()
    boat()
    clouds()
    night_sky()
    smoke()
    bubble()
    man, pal = mailman(), resident()
    scene, lamp, lamps = stage()
    animate(man, pal)
    spot = V((-0.55, -0.9, 1.95))  # where the window lamp stands at night
    mood(scene, lamp, lamps, spot, night=False)
    if quick:
        peek(scene, tuple(int(beat * LOOP) + 1 for beat in (0.04, 0.15, 0.22, 0.32, 0.45, 0.60, 0.72, 0.85, 0.95)))
        say("ISLAND peeked")
        return
    export()  # the day palette and the whole story go into the .glb
    shoot(scene, "island-day.png")
    shoot(scene, "island-day-transparent.png", transparent=True)
    mood(scene, lamp, lamps, spot, night=True)
    shoot(scene, "island-night.png")
    mood(scene, lamp, lamps, spot, night=False)
    movie(scene)
    say("ISLAND done")


if __name__ == "__main__":
    main()
