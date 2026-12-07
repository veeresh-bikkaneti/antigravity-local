"""Build the Homeport island in 3D with Blender: a storybook little world where data comes in and goes out.

Run headless from the repo root (no window pops up):
    blender -b --factory-startup --python-exit-code 1 --python assets/island/build_island.py
Quick look while tuning (a few still frames of the loop, no video, no .glb):
    blender -b --factory-startup --python-exit-code 1 --python assets/island/build_island.py -- --peek

It is the picture on the Homeport page (agl/ui/homeport_web/components/island.js), stood up and given the
movie treatment: fat friendly shapes, a swoopy roof, golden-hour light with a cool rim, a little depth of field.
Nothing has a sharp corner: boxes get a bevel and blobs get a subdivision.

The motion is the point. Homeport is a door for data, so the island shows it. Glowing blue parcels sail in from
the sea, hop along the jetty and the path, and drop into the mailbox (its flag pops up). The round window then
pulses, because the house is thinking. Amber orbs leave through the chimney, swirl up and drift into a cloud.
Four parcels are in flight, a quarter of a loop apart, so the loop never looks empty. It is 8 seconds, and the
last frame leads straight back into the first.

Axes: Z is up, the camera looks toward +Y, and the house faces the camera (-Y).
Writes: assets/island/renders/island-day.png, island-night.png, island-day-transparent.png, island-loop.mp4
(all git-ignored) and assets/island/island.glb (day palette, modifiers applied, with the whole loop animated).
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
LOOP = 192  # frames: 8 seconds, and the last frame flows back into the first
WIDE, HIGH = 1600, 900  # stills, the same 16:9 shape as the 2D scene
VIDEO_WIDE, VIDEO_HIGH = 1280, 720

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
    "parcel": ("5ad1ff", "5ad1ff"), "orb": ("ffc24d", "ffc24d"),
    "halo_in": ("5ad1ff", "5ad1ff"), "halo_out": ("ffc24d", "ffc24d"),
}
GLOW = {  # emission strength: day, night
    "glass": (1.5, 14.0), "lantern": (1.2, 10.0), "parcel": (3.2, 5.0), "orb": (3.2, 5.0), "halo_in": (1.4, 2.4), "halo_out": (1.4, 2.4),
    "star": (6.0, 6.0),
}
SOFT_GLOW = ("halo_in", "halo_out")  # see-through glow shells
GLASSY = ("sea",)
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
    for name, (mat, node) in MATS.items():
        r, g, b = rgb(PALETTE[name][1 if night else 0])
        node.inputs["Base Color"].default_value = (r, g, b, 1)
        if name in GLOW:
            node.inputs["Emission Color"].default_value = (r, g, b, 1)
            node.inputs["Emission Strength"].default_value = GLOW[name][1 if night else 0]
        if name in SOFT_GLOW:
            node.inputs["Base Color"].default_value = (0, 0, 0, 1)
            node.inputs["Alpha"].default_value = 0.2
    MATS["sea"][1].inputs["Roughness"].default_value = 0.4 if night else 0.3


def make_materials():
    flat = {"sea": 0.3, "slab": 0.3, "door": 0.6, "hull": 0.5, "sail": 0.8, "frame": 0.6, "wood": 0.7, "roof": 0.5,
            "gold": 0.3, "mail": 0.45, "foam": 0.5, "stone": 0.8, "rock": 0.85, "star": 0.5, "trunk": 0.8}
    cushy = {"hill": 0.8, "sand": 0.9, "wall": 0.65, "bush": 0.85, "leaf": 0.8, "cloud": 0.9, "pink": 0.6}
    for name, rough in flat.items():
        paint(name, rough)
    for name, rough in cushy.items():
        paint(name, rough, soft=0.18)
    for name in ("glass", "lantern", "parcel", "orb", "halo_in", "halo_out"):
        paint(name, 0.2)
    for name in SOFT_GLOW:
        mat, node = MATS[name]
        node.inputs["Roughness"].default_value = 1.0
        if "Specular IOR Level" in node.inputs:
            node.inputs["Specular IOR Level"].default_value = 0.0
        if hasattr(mat, "surface_render_method"):
            mat.surface_render_method = "BLENDED"
    recolor(False)


# ---------------------------------------------------------------- shapes
def put(name, bm, mat, loc=(0, 0, 0), rot=(0, 0, 0), bevel=0.0, segs=4, soft=0, scale=(1, 1, 1)):
    """Turn a bmesh into an object. Bevel rounds the edges, soft subdivides the whole blob."""
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.scene.collection.objects.link(obj)
    obj.location, obj.rotation_euler, obj.scale = loc, rot, scale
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
    random.seed(7)
    spots = ((1.0, -1.0), (1.3, -0.75), (0.2, -1.55), (-0.45, -1.45), (-1.15, -1.0), (0.85, 1.15), (-1.45, 0.8), (1.55, -1.25))
    for i, (x, y) in enumerate(spots):
        z = hill_z(x, y) - 0.02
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
    dx = x + 0.78
    put("door", box(0.58, 0.12, 0.78), "door", loc=(dx, front - 0.03, base + 0.39), bevel=0.05, segs=4)
    put("door_arch", cylinder(0.29, 0.12, 32), "door", loc=(dx, front - 0.03, base + 0.78), rot=turn, bevel=0.03, segs=3)
    put("knob", blob(0.05, 0.05, 0.05, 0.0, u=12, v=8), "gold", loc=(dx + 0.17, front - 0.12, base + 0.42))
    put("step", box(0.9, 0.4, 0.12), "stone", loc=(dx, front - 0.26, base + 0.04), bevel=0.05, segs=4)
    return V((wx, front - 0.3, wz))


def path_and_posts():
    """Stepping stones from the jetty up to the door, and a lantern at the end of the jetty."""
    stones = ((1.5, -1.75), (1.0, -1.55), (0.45, -1.4), (-0.1, -1.3), (-0.65, -1.2), (-1.2, -1.15))
    for i, (x, y) in enumerate(stones):
        put(f"stone{i}", cylinder(0.24, 0.07, 24), "stone", loc=(x, y, max(0.1, hill_z(x, y) + 0.02)), bevel=0.025, segs=3)
    put("lamp_post", cylinder(0.035, 0.85, 12), "wood", loc=(2.1, -4.3, 0.42), bevel=0.01, segs=2)
    put("lamp_ball", blob(0.13, 0.13, 0.13, 0.0, u=16, v=10), "lantern", loc=(2.1, -4.3, 0.92))


def mailbox():
    """Where the parcels land: a plump red mailbox on a post, with a flag that pops up on delivery."""
    x, y = -1.8, -1.15
    z = hill_z(x, y) - 0.04
    put("mail_post", cylinder(0.05, 0.62, 14), "wood", loc=(x, y, z + 0.3), bevel=0.012, segs=2)
    put("mail_body", box(0.5, 0.34, 0.3), "mail", loc=(x, y, z + 0.76), bevel=0.09, segs=5)
    put("mail_dome", cylinder(0.17, 0.5, 24), "mail", loc=(x, y, z + 0.91), rot=(0.0, math.pi / 2, 0.0), bevel=0.02, segs=3)
    flag = put("mail_flag", box(0.04, 0.14, 0.2), "gold", loc=(x + 0.27, y, z + 0.86), bevel=0.02, segs=3)
    flag.rotation_mode = "XYZ"
    SHAPES["flag"] = (flag, V((x + 0.27, y, z + 0.76)))
    return V((x, y, z + 0.8))


def jetty():
    for i in range(7):
        put(f"plank{i}", box(0.95, 0.31, 0.08), "wood", loc=(1.6, -2.0 - i * 0.36, 0.17), bevel=0.03, segs=3)
    for i, (px, py) in enumerate(((1.08, -2.2), (2.12, -2.2), (1.08, -4.3), (2.12, -4.3))):
        put(f"post{i}", cylinder(0.085, 0.9, 20), "wood", loc=(px, py, -0.05), bevel=0.025, segs=3)


def boat():
    spot = V((-2.7, -3.7, 0.04))
    hull = put("hull", blob(0.9, 0.42, 0.34, 0.0, u=32, v=18), "hull", loc=spot + V((0, 0, 0.18)), rot=(0, 0, math.radians(14)), soft=1)
    for vert in hull.data.vertices:  # slice the top off so it has a deck, then round it again
        if vert.co.z > 0.1:
            vert.co.z = 0.1 + (vert.co.z - 0.1) * 0.08
    parts = [hull]
    parts.append(put("mast", cylinder(0.045, 1.7, 16), "wood", loc=spot + V((0.0, 0.0, 1.05)), bevel=0.012, segs=2))
    parts.append(put("sail", sail_cloth(0.9, 1.5, 0.16), "sail", loc=spot + V((0.0, 0.0, 0.34)), rot=(0, 0, math.radians(14)), bevel=0.0))
    cloth = parts[-1].modifiers.new("thick", "SOLIDIFY")
    cloth.thickness, cloth.offset = 0.05, 0.0
    parts[-1].modifiers.new("soft", "SUBSURF").levels = 1
    parts.append(put("pennant", prism([(0, 0), (0.34, 0.1), (0, 0.2)], 0.03), "mail", loc=spot + V((0.0, 0.0, 1.88)), bevel=0.01, segs=2))
    parts.append(put("porthole", cylinder(0.1, 0.06, 20), "gold", loc=spot + V((0.18, -0.4, 0.3)), rot=(math.pi / 2, 0, math.radians(14)), bevel=0.015, segs=2))
    SHAPES["boat"] = (parts, spot)


def clouds():
    SHAPES["clouds"] = []
    for n, (cx, cy, cz, size) in enumerate(((-3.4, 1.4, 4.35, 1.0), (3.7, 3.0, 4.5, 0.8), (0.3, 7.5, 4.3, 1.4))):
        pieces = []
        for k, (dx, dz, r) in enumerate(((0.0, 0.0, 0.62), (0.7, -0.08, 0.5), (-0.7, -0.1, 0.48), (0.28, 0.32, 0.46), (-0.3, 0.3, 0.4))):
            pieces.append(put(f"cloud{n}{k}", blob(r * size, r * size * 0.8, r * size * 0.7, 0.05, seed=n + k, u=28, v=16), "cloud",
                              loc=(cx + dx * size, cy, cz + dz * size), soft=1))
        SHAPES["clouds"].append((pieces, V((cx, cy, cz))))
    SHAPES["cloud_goal"] = V((-3.2, 1.3, 4.35))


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
        spot = along_view(random.uniform(-0.5, 0.5), random.uniform(-12.5, -5.5))
        SHAPES["night"].append(put(f"star{i}", blob(r, r, r, 0.0, u=8, v=6), "star", loc=spot))
    SHAPES["night"].append(put("starmoon", blob(1.2, 1.2, 1.2, 0.0, u=32, v=18), "star", loc=along_view(-0.4, -7.0)))
    for obj in SHAPES["night"]:
        obj.hide_render = True


# ---------------------------------------------------------------- the story: data in, data out
IN_ROUTE = [V(p) for p in ((6.0, -3.4, 0.62), (3.8, -4.8, 0.52), (1.6, -4.75, 0.36), (1.6, -2.1, 0.36),
                           (1.0, -1.55, 0.2), (0.0, -1.3, 0.3), (-1.62, -1.12, 0.42))]
ARRIVE = 0.50  # a parcel reaches the mailbox halfway through its cycle
SHRINK = 0.04  # and is swallowed over the last 4% of its trip
SENDERS = 4                  # four parcels, a quarter of a loop apart


def smooth(t):
    return t * t * (3 - 2 * t)


def clamp(t):
    return max(0.0, min(1.0, t))


def along(route, u):
    lengths = [(route[i + 1] - route[i]).length for i in range(len(route) - 1)]
    left = clamp(u) * sum(lengths)
    for i, seg in enumerate(lengths):
        if left <= seg or i == len(lengths) - 1:
            return route[i].lerp(route[i + 1], clamp(left / seg)), i
        left -= seg
    return route[-1], len(route) - 2


def land_z(x, y):
    return max(0.16, hill_z(x, y) + 0.1)


def pulse(w, centre, width):
    return math.exp(-(((w - centre) / width) ** 2))


def make_travellers(mailbox_spot):
    rows = []
    for i in range(SENDERS):
        parcel = put(f"parcel{i}", box(0.36, 0.36, 0.36), "parcel", loc=(0, 0, -5), bevel=0.09, segs=4)
        halo = put(f"halo_in{i}", blob(0.34, 0.34, 0.34, 0.0, u=20, v=12), "halo_in")
        halo.parent = parcel
        orb = put(f"orb{i}", blob(0.2, 0.2, 0.2, 0.0, u=24, v=14), "orb", loc=(0, 0, -5))
        glow = put(f"halo_out{i}", blob(0.3, 0.3, 0.3, 0.0, u=20, v=12), "halo_out")
        glow.parent = orb
        for ghost in (halo, glow):
            if hasattr(ghost, "visible_shadow"):
                ghost.visible_shadow = False
        rows.append((parcel, orb))
    return rows


def pose_parcel(parcel, w):
    """A parcel sails in, hops along the jetty and the path, and is swallowed by the mailbox."""
    if w >= ARRIVE:
        parcel.scale = (0.001,) * 3
        return
    where, seg = along(IN_ROUTE, w / ARRIVE)
    hop = 0.12 * abs(math.sin(w / ARRIVE * math.pi * 16)) if seg >= 3 else 0.06 * math.sin(w / ARRIVE * math.pi * 6)
    if seg >= 4:
        where.z = land_z(where.x, where.y) + hop
    else:
        where.z += hop
    grow = smooth(clamp(w / 0.05)) * (1 - smooth(clamp((w - (ARRIVE - SHRINK)) / SHRINK)))
    parcel.location, parcel.rotation_euler = where, (0, 0, w * 5.0)
    parcel.scale = (max(0.001, grow),) * 3


def pose_orb(orb, w, chimney, goal):
    """An orb pops out of the chimney, swirls up, and melts into the cloud."""
    u = clamp((w - (ARRIVE + 0.07)) / (1 - ARRIVE - 0.07))
    if u <= 0:
        orb.scale = (0.001,) * 3
        return
    spin = math.sin(math.pi * u)
    swirl = V((0.4 * math.sin(math.pi * 3 * u) * spin, 0.0, 0.18 * math.sin(math.pi * 5 * u) * spin))
    size = smooth(clamp(u / 0.1)) * (1 - smooth(clamp((u - 0.78) / 0.22))) * (0.9 + 0.2 * math.sin(u * 20))
    orb.location, orb.scale = chimney.lerp(goal, u ** 1.15) + swirl, (max(0.001, size),) * 3


def key_travellers(f, t, travellers):
    """Pose every parcel and orb for frame f. Returns how hard the house should react right now (0 to 1)."""
    chimney, goal = SHAPES["chimney_top"], SHAPES["cloud_goal"]
    reaction = 0.0
    for i, (parcel, orb) in enumerate(travellers):
        w = (t - i / SENDERS) % 1.0
        pose_parcel(parcel, w)
        pose_orb(orb, w, chimney, goal)
        reaction += pulse(w, ARRIVE + 0.05, 0.045)
        for obj in (parcel, orb):
            obj.keyframe_insert("location", frame=f)
            obj.keyframe_insert("scale", frame=f)
        parcel.keyframe_insert("rotation_euler", frame=f)
    return min(1.0, reaction)


def key_house(f, up):
    """The round window pulses and the mailbox flag pops up whenever a parcel has just landed."""
    glass = SHAPES["glass_mat"].inputs["Emission Strength"]
    glass.default_value = GLOW["glass"][0] + 9.0 * up
    glass.keyframe_insert("default_value", frame=f)
    flag, foot = SHAPES["flag"]
    flag.rotation_euler = (0, 1.3 * (1 - up), 0)
    flag.location = foot + V((0.1 * (1 - up), 0.0, 0.1 - 0.08 * (1 - up)))  # lying down until a parcel lands
    flag.keyframe_insert("location", frame=f)
    flag.keyframe_insert("rotation_euler", frame=f)


def remember(obj):
    """Where a part sat before any animation, so every frame can be worked out from the same start."""
    if "home_loc" not in obj:
        obj["home_loc"] = tuple(obj.location)
        obj["home_rot"] = tuple(obj.rotation_euler)
    return obj["home_loc"], obj["home_rot"]


def key_world(f, turn):
    """The foam breathes, the boat bobs and rocks (twice per loop), and the clouds drift and come back."""
    foam = SHAPES["foam"]
    breath = 1.0 + 0.025 * math.sin(2 * turn)
    foam.scale = (breath, breath, 1.0)
    foam.keyframe_insert("scale", frame=f)
    for part in SHAPES["boat"][0]:
        (x, y, z), (rx, ry, rz) = remember(part)
        rock = 0.05 * math.sin(2 * turn)
        part.location = (x, y, z + 0.035 * math.sin(2 * turn + 0.6))
        part.rotation_euler = (rx + rock * 0.5, ry + rock, rz)
        part.keyframe_insert("location", frame=f)
        part.keyframe_insert("rotation_euler", frame=f)
    for n, (pieces, _centre) in enumerate(SHAPES["clouds"]):
        for piece in pieces:
            (x, y, z), _ = remember(piece)
            piece.location = (x + 0.45 * math.sin(turn + n * 2.1), y, z + 0.06 * math.sin(2 * turn + n))
            piece.keyframe_insert("location", frame=f)


def key_camera(f, turn):
    """A little hand-held sway, so the shot feels alive."""
    cam = bpy.data.objects["cam"]
    cam.location = V((0.0, -15.6, 6.4)) + V((0.5 * math.sin(turn), 0.0, 0.1 * math.cos(turn)))
    cam.rotation_euler = (V((0.0, 0.1, 0.55)) - cam.location).to_track_quat("-Z", "Y").to_euler()
    cam.keyframe_insert("location", frame=f)
    cam.keyframe_insert("rotation_euler", frame=f)


def animate(travellers):
    prefs = bpy.context.preferences.edit
    prefs.keyframe_new_interpolation_type = "LINEAR"
    scene = bpy.context.scene
    scene.frame_start, scene.frame_end = 1, LOOP
    for f in range(1, LOOP + 2):  # one extra frame, equal to the first, so the last key leads back and the glb loops
        t = ((f - 1) / LOOP) % 1.0
        key_house(f, key_travellers(f, t, travellers))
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
    cam.lens = 35
    cam.dof.use_dof = True
    cam.dof.focus_object = SHAPES["wall"]
    cam.dof.aperture_fstop = 7.0
    eye = bpy.data.objects.new("cam", cam)
    eye.location = V((0.0, -15.6, 6.4))
    eye.rotation_euler = (V((0.0, 0.1, 0.55)) - eye.location).to_track_quat("-Z", "Y").to_euler()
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
    path = RENDERS / name
    scene.render.filepath = str(path)
    bpy.ops.render.render(write_still=True)
    say(f"ISLAND still={name} bytes={path.stat().st_size}")


def peek(scene, frames):
    """A few small stills from across the loop, to check the motion without rendering a movie."""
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
    """The 8 second loop as an H.264 mp4."""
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
        if obj.type == "MESH" and not obj.name.startswith("star"):
            obj.select_set(True)
    bpy.context.scene.frame_set(1)
    bpy.ops.export_scene.gltf(filepath=str(GLB), export_format="GLB", use_selection=True, export_apply=True,
                              export_draco_mesh_compression_enable=True, export_animations=True,
                              export_animation_mode="ACTIVE_ACTIONS", export_frame_range=True)
    say(f"ISLAND glb={GLB.name} bytes={GLB.stat().st_size}")


def main():
    quick = "--peek" in sys.argv
    bpy.ops.wm.read_factory_settings(use_empty=True)
    make_materials()
    island()
    trees()
    flowers()
    spot = house()
    path_and_posts()
    mail = mailbox()
    jetty()
    boat()
    clouds()
    night_sky()
    scene, lamp, lamps = stage()
    travellers = make_travellers(mail)
    animate(travellers)
    mood(scene, lamp, lamps, spot, night=False)
    if quick:
        peek(scene, (1, 30, 60, 95, 130, 160))
        say("ISLAND peeked")
        return
    export()  # the day palette and the whole loop go into the .glb
    shoot(scene, "island-day.png")
    shoot(scene, "island-day-transparent.png", transparent=True)
    mood(scene, lamp, lamps, spot, night=True)
    shoot(scene, "island-night.png")
    mood(scene, lamp, lamps, spot, night=False)
    movie(scene)
    say("ISLAND done")


if __name__ == "__main__":
    main()
