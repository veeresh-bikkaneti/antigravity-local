"""Build the Homeport island in 3D with Blender: a round little world with a workshop, a boat and a jetty.

Run headless from the repo root (no window pops up):
    blender -b --factory-startup --python-exit-code 1 --python assets/island/build_island.py

It is the 2D picture on the Homeport page (agl/ui/homeport_web/components/island.js), stood up and
softened. Nothing here has a sharp corner: boxes get a bevel, blobs get a subdivision, and even the
sea is a plump slab with a rounded rim. The colors come from the page tokens (styles/tokens.css), so
the day picture matches the light page and the night picture matches the dark one.

Axes: Z is up, the camera looks toward +Y, and the house faces the camera (-Y).
Writes: assets/island/renders/island-day.png, island-night.png, island-day-transparent.png and
assets/island/island.glb (the day palette, modifiers applied, Draco squeezed).
"""
import math
import sys
from pathlib import Path

import bmesh
import bpy
from mathutils import Vector, noise

HERE = Path(__file__).resolve().parent
RENDERS = HERE / "renders"
GLB = HERE / "island.glb"
V = Vector
WIDE, HIGH = 1600, 900  # the same 16:9 shape as the 2D scene

# Page token colors (styles/tokens.css): light value first, dark value second.
PALETTE = {
    "sea": ("46958a", "0a2c28"),
    "slab": ("2c6e65", "081f1c"),
    "hill": ("47875f", "1a4a3a"),
    "sand": ("e7dcc0", "6f7a68"),
    "wall": ("f3ead8", "cfc6b3"),
    "roof": ("c4553b", "8a3a29"),
    "door": ("7a4b2a", "5a3720"),
    "hull": ("7a4b2a", "5a3720"),
    "sail": ("ffffff", "d8e0e6"),
    "frame": ("e3d8c2", "b9af9b"),
    "bush": ("3a7552", "163d2f"),
    "rock": ("8f9c97", "55605c"),
    "wood": ("a77a4a", "6b4d2f"),
    "glass": ("f2b24a", "f2b24a"),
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


def paint(name, rough=0.6, glow=False):
    """One paint pot per name. Night recolors the same pot, so every part stays in step."""
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    node = mat.node_tree.nodes["Principled BSDF"]
    node.inputs["Roughness"].default_value = rough
    node.inputs["Metallic"].default_value = 0.0
    MATS[name] = (mat, node, glow)
    return mat


def recolor(night):
    for name, (_, node, glow) in MATS.items():
        r, g, b = rgb(PALETTE[name][1 if night else 0])
        node.inputs["Base Color"].default_value = (r, g, b, 1)
        if glow:  # the window: a gentle glow by day, a proper lamp at night
            node.inputs["Emission Color"].default_value = (r, g, b, 1)
            node.inputs["Emission Strength"].default_value = 14.0 if night else 0.3
    sea = MATS["sea"][1]
    sea.inputs["Roughness"].default_value = 0.4 if night else 0.34


def make_materials():
    for name, rough in (("sea", 0.34), ("slab", 0.3), ("hill", 0.85), ("sand", 0.9), ("wall", 0.7),
                        ("roof", 0.55), ("door", 0.6), ("hull", 0.5), ("sail", 0.8), ("frame", 0.6),
                        ("bush", 0.9), ("rock", 0.85), ("wood", 0.7)):
        paint(name, rough)
    paint("glass", 0.2, glow=True)
    recolor(False)


# ---------------------------------------------------------------- shapes
def put(name, bm, mat, loc=(0, 0, 0), rot=(0, 0, 0), bevel=0.0, segs=4, soft=0):
    """Turn a bmesh into an object. Bevel rounds the edges, soft subdivides the whole blob."""
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.scene.collection.objects.link(obj)
    obj.location, obj.rotation_euler = loc, rot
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
    """A flat shape in the X/Z plane (a roof end, a sail), pushed out along Y."""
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


def cylinder(radius, depth, segs=40):
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=segs, radius1=radius, radius2=radius, depth=depth)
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


def hill_z(x, y):
    t = 1 - (x / HILL[0]) ** 2 - ((y - HILL_Y) / HILL[1]) ** 2
    return HILL[2] * math.sqrt(t) if t > 0 else 0.0


def island():
    put("slab", cylinder(6.3, 0.9, 96), "slab", loc=(0, 0, -0.55), bevel=0.2, segs=6)  # its top sits below the water
    put("sea", sea_surface(6.18), "sea", loc=(0, 0, -0.04))
    put("shore", blob(3.4, 2.6, 0.32, 0.0, u=64), "sand", loc=(0, HILL_Y, 0), soft=1)
    mound = blob(*HILL, lumpy=0.07, seed=3.0, u=64, v=36)
    for vert in mound.verts:  # a flat-ish top, so the house has somewhere to stand
        if vert.co.z > PLATEAU - 0.05 and abs(vert.co.x) < 1.6:
            vert.co.z = PLATEAU - 0.05 + (vert.co.z - PLATEAU + 0.05) * 0.2
    put("hill", mound, "hill", loc=(0, HILL_Y, 0), soft=1)
    for i, (x, y, s) in enumerate(((-1.7, -0.7, 0.42), (1.9, -0.35, 0.34), (-0.5, 1.55, 0.38), (2.35, 0.55, 0.26))):
        put(f"bush{i}", blob(s * 1.15, s, s * 0.85, 0.12, seed=i * 4.7, u=24, v=14), "bush",
            loc=(x, y, hill_z(x, y) + s * 0.25), soft=1)
    for i, (x, y, s) in enumerate(((3.1, -1.25, 0.2), (-3.15, 0.45, 0.24), (0.55, -2.55, 0.17), (-2.2, -1.75, 0.15))):
        put(f"rock{i}", blob(s * 1.2, s, s * 0.7, 0.18, seed=i * 2.3, u=20, v=12), "rock", loc=(x, y, 0.06), soft=1)


def house():
    x, y, base = 0.0, HILL_Y, PLATEAU - 0.05
    wide, deep, tall = 2.0, 1.4, 1.2
    put("wall", box(wide, deep, tall), "wall", loc=(x, y, base + tall / 2), bevel=0.1, segs=5)
    roof = [(-wide / 2 - 0.22, 0.0), (wide / 2 + 0.22, 0.0), (0.0, 1.0)]
    put("roof", prism(roof, deep + 0.34), "roof", loc=(x, y, base + tall - 0.02), bevel=0.09, segs=5)
    put("chimney", box(0.32, 0.32, 0.62), "frame", loc=(x + 0.58, y + 0.25, base + tall + 0.62), bevel=0.06, segs=4)
    front = y - deep / 2
    put("door", box(0.46, 0.1, 0.8), "door", loc=(x + 0.58, front - 0.03, base + 0.4), bevel=0.05, segs=4)
    put("frame", box(0.78, 0.1, 0.66), "frame", loc=(x - 0.38, front - 0.03, base + 0.66), bevel=0.05, segs=4)
    put("glass", box(0.6, 0.1, 0.48), "glass", loc=(x - 0.38, front - 0.09, base + 0.66), bevel=0.04, segs=4)
    put("step", box(0.7, 0.34, 0.1), "sand", loc=(x + 0.58, front - 0.2, base + 0.04), bevel=0.04, segs=4)
    return V((x - 0.38, front - 0.3, base + 0.66))  # where the window lamp stands


def jetty():
    for i in range(7):
        put(f"plank{i}", box(0.9, 0.3, 0.07), "wood", loc=(1.6, -2.0 - i * 0.36, 0.17), bevel=0.025, segs=3)
    for i, (px, py) in enumerate(((1.1, -2.2), (2.1, -2.2), (1.1, -4.3), (2.1, -4.3))):
        put(f"post{i}", cylinder(0.075, 0.9, 20), "wood", loc=(px, py, -0.05), bevel=0.02, segs=3)


def boat():
    spot = V((-2.7, -3.7, 0.04))
    hull = [(-0.72, 0.4), (0.88, 0.4), (0.56, 0.0), (-0.52, 0.0)]
    put("hull", prism(hull, 0.62), "hull", loc=spot, rot=(0, 0, math.radians(14)), bevel=0.1, segs=5)
    put("mast", cylinder(0.04, 1.6, 16), "wood", loc=spot + V((0.0, 0.0, 1.1)), rot=(0, 0, 0), bevel=0.01, segs=2)
    sail = [(0.03, 0.0), (0.03, 1.45), (0.8, 0.12)]
    put("sail", prism(sail, 0.06), "sail", loc=spot + V((0.0, 0.0, 0.42)), rot=(0, 0, math.radians(14)), bevel=0.02, segs=3)


# ---------------------------------------------------------------- stage
def stage():
    scene = bpy.context.scene
    scene.render.engine = "BLENDER_EEVEE"
    scene.render.resolution_x, scene.render.resolution_y = WIDE, HIGH
    scene.view_settings.view_transform = "Standard"
    if hasattr(scene.eevee, "use_raytracing"):
        scene.eevee.use_raytracing = True
    if hasattr(scene.eevee, "taa_render_samples"):
        scene.eevee.taa_render_samples = 96
    world = bpy.data.worlds.new("sky")
    world.use_nodes = True
    scene.world = world
    cam = bpy.data.cameras.new("cam")
    cam.lens = 35
    eye = bpy.data.objects.new("cam", cam)
    eye.location = V((0.0, -15.6, 6.4))
    eye.rotation_euler = (V((0.0, 0.1, 0.55)) - eye.location).to_track_quat("-Z", "Y").to_euler()
    scene.collection.objects.link(eye)
    scene.camera = eye
    lamps = {}
    for name, kind, spot, power in (("sun", "SUN", (-5.0, -7.0, 8.0), 3.2), ("fill", "AREA", (7.0, -6.0, 3.5), 350.0)):
        light = bpy.data.lights.new(name, kind)
        if kind == "SUN":
            light.angle = math.radians(6)
        else:
            light.size = 6.0
        obj = bpy.data.objects.new(name, light)
        obj.location = spot
        obj.rotation_euler = (V((0, 0, 0.8)) - V(spot)).to_track_quat("-Z", "Y").to_euler()
        scene.collection.objects.link(obj)
        lamps[name] = light
    glow = bpy.data.lights.new("window", "POINT")
    glow.shadow_soft_size = 0.25
    lamp = bpy.data.objects.new("window", glow)
    scene.collection.objects.link(lamp)
    lamps["window"] = glow
    return scene, lamp, lamps


def mood(scene, lamp, lamps, spot, night):
    recolor(night)
    back = scene.world.node_tree.nodes["Background"]
    if night:
        back.inputs["Color"].default_value = (*rgb("0b1d1b"), 1)
        back.inputs["Strength"].default_value = 0.6
        lamps["sun"].energy, lamps["sun"].color = 1.7, (0.55, 0.68, 1.0)
        lamps["fill"].energy, lamps["fill"].color = 80.0, (0.5, 0.65, 1.0)
        lamps["window"].energy, lamps["window"].color = 160.0, (1.0, 0.7, 0.3)
    else:
        back.inputs["Color"].default_value = (*rgb("d3e5de"), 1)
        back.inputs["Strength"].default_value = 1.0
        lamps["sun"].energy, lamps["sun"].color = 3.2, (1.0, 0.96, 0.9)
        lamps["fill"].energy, lamps["fill"].color = 350.0, (1.0, 1.0, 1.0)
        lamps["window"].energy = 0.0
    lamp.location = spot


def shoot(scene, name, transparent=False):
    RENDERS.mkdir(parents=True, exist_ok=True)
    scene.render.film_transparent = transparent
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGBA" if transparent else "RGB"
    path = RENDERS / name
    scene.render.filepath = str(path)
    bpy.ops.render.render(write_still=True)
    say(f"ISLAND still={name} bytes={path.stat().st_size}")


def export():
    bpy.ops.object.select_all(action="DESELECT")
    for obj in bpy.data.objects:
        if obj.type == "MESH":
            obj.select_set(True)
    bpy.ops.export_scene.gltf(filepath=str(GLB), export_format="GLB", use_selection=True, export_apply=True,
                              export_draco_mesh_compression_enable=True)
    say(f"ISLAND glb={GLB.name} bytes={GLB.stat().st_size}")


def main():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    make_materials()
    island()
    spot = house()
    jetty()
    boat()
    scene, lamp, lamps = stage()
    mood(scene, lamp, lamps, spot, night=False)
    export()  # the day palette goes into the .glb
    shoot(scene, "island-day.png")
    shoot(scene, "island-day-transparent.png", transparent=True)
    mood(scene, lamp, lamps, spot, night=True)
    shoot(scene, "island-night.png")
    say("ISLAND done")


if __name__ == "__main__":
    main()
