"""Build our armored hero in Blender: plates, paint, bones, moves, stills and a .glb.

Run headless from the repo root (no window pops up):
    blender -b --factory-startup --python-exit-code 1 --python assets/hero/build_hero.py

The suit is made of lofts: rings stacked along a line, like slicing a loaf and then
putting it back together. A full ring makes a limb, part of a ring makes an armor
plate, and a pinched pair of rings makes a panel line.

Axes: Z is up, the hero faces -Y, and the hero's left (".L") is +X.
"""
import math
import sys
from pathlib import Path

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Quaternion, Vector

HERE = Path(__file__).resolve().parent
RENDERS = HERE / "renders"
GLB = HERE.parents[1] / "site" / "public" / "hero" / "hero.glb"
SQUEEZE = {"export_draco_mesh_compression_enable": True}
V = Vector
FPS = 30


# ---------------------------------------------------------------- paint shop
def material(name, color, metallic, rough, coat=0.0, glow=0.0, grain=0.0, flake=0.0, shade=False):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    tree = mat.node_tree
    node = tree.nodes["Principled BSDF"]
    values = {"Base Color": (*color, 1), "Metallic": metallic, "Roughness": rough,
              "Coat Weight": coat, "Coat Roughness": 0.07}
    if glow:
        values.update({"Base Color": (0, 0, 0, 1), "Emission Color": (*color, 1),
                       "Emission Strength": glow})
    for key, value in values.items():
        node.inputs[key].default_value = value

    def add(kind, **inputs):
        made = tree.nodes.new(kind)
        for key, value in inputs.items():
            made.inputs[key].default_value = value
        return made

    coords = add("ShaderNodeTexCoord").outputs["Object"]
    if grain:  # roughness wanders a little, so paint never looks like molded plastic
        noise = add("ShaderNodeTexNoise", Scale=22.0, Detail=6.0)
        span = add("ShaderNodeMapRange")
        span.inputs["From Min"].default_value, span.inputs["From Max"].default_value = 0.3, 0.7
        span.inputs["To Min"].default_value, span.inputs["To Max"].default_value = rough - grain, rough + grain
        tree.links.new(coords, noise.inputs["Vector"])
        tree.links.new(noise.outputs["Fac"], span.inputs["Value"])
        tree.links.new(span.outputs["Result"], node.inputs["Roughness"])
    if shade:  # crevice shading, plus metal flake sparkle when asked
        occl = add("ShaderNodeAmbientOcclusion", Distance=0.06)
        occl.inputs["Color"].default_value = (*color, 1)
        tree.links.new(occl.outputs["Color"], node.inputs["Base Color"])
        if flake:
            cells = add("ShaderNodeTexVoronoi", Scale=900.0)
            lift = add("ShaderNodeMapRange")
            lift.inputs["To Min"].default_value, lift.inputs["To Max"].default_value = 1 - flake, 1 + flake
            tint = add("ShaderNodeVectorMath")
            tint.operation = "SCALE"
            tint.inputs[0].default_value = color
            tree.links.new(coords, cells.inputs["Vector"])
            tree.links.new(cells.outputs["Color"], lift.inputs["Value"])
            tree.links.new(lift.outputs["Result"], tint.inputs["Scale"])
            tree.links.new(tint.outputs["Vector"], occl.inputs["Color"])
    return mat


def build_materials():
    return {
        "red": material("deep_crimson", (0.24, 0.004, 0.015), 0.85, 0.30, coat=1.0, grain=0.025,
                        flake=0.24, shade=True),
        "graphite": material("satin_graphite", (0.068, 0.075, 0.090), 0.7, 0.42, grain=0.09, shade=True),
        "under": material("undersuit_navy", (0.006, 0.010, 0.022), 0.15, 0.66, grain=0.1, shade=True),
        "edge": material("worn_edge", (0.45, 0.43, 0.45), 1.0, 0.36, grain=0.2),
        "decal": material("decal_white", (0.75, 0.78, 0.80), 0.0, 0.5),
        "glow": material("cyan_glow", (0.05, 0.75, 1.0), 0.0, 0.4, glow=3.2),
    }


# ---------------------------------------------------------------- mesh shop
def catmull(points, t):
    """Smooth value at t from [(t, v1, v2, ...)] control rows."""
    n = len(points)
    i = 0
    while i < n - 2 and t > points[i + 1][0]:
        i += 1
    p0, p1 = points[max(i - 1, 0)], points[i]
    p2, p3 = points[i + 1], points[min(i + 2, n - 1)]
    s = 0.0 if p2[0] == p1[0] else min(max((t - p1[0]) / (p2[0] - p1[0]), 0), 1)
    out = []
    for k in range(1, len(p1)):
        a, b, c, d = p0[k], p1[k], p2[k], p3[k]
        val = 0.5 * (2 * b + (c - a) * s + (2 * a - 5 * b + 4 * c - d) * s * s
                     + (3 * b - a - 3 * c + d) * s ** 3)
        out.append(min(max(val, min(b, c) - 0.004), max(b, c) + 0.004))
    return out


class Suit:
    def __init__(self, mats):
        self.mats = mats
        self.parts = []

    def finish(self, name, verts, faces, mat, bone, solid=0.0, bevel=0.0, subdiv=0,
               edge=False, angle=35, sharp=40):
        """Turn raw points into a finished plate that rides exactly one bone."""
        mesh = bpy.data.meshes.new(name)
        mesh.from_pydata([tuple(v) for v in verts], [], faces)
        obj = bpy.data.objects.new(name, mesh)
        bpy.context.collection.objects.link(obj)
        mesh.materials.append(self.mats[mat])
        if edge:
            mesh.materials.append(self.mats["edge"])
        if solid:
            mod = obj.modifiers.new("thick", "SOLIDIFY")
            mod.thickness, mod.offset, mod.use_even_offset = solid, 1.0, True
        if bevel:
            mod = obj.modifiers.new("bevel", "BEVEL")
            mod.width, mod.segments, mod.limit_method = bevel, 2, "ANGLE"
            mod.angle_limit = math.radians(angle)
            if edge:
                mod.material = 1  # the bevel itself catches the light as bare metal
        if subdiv:
            mod = obj.modifiers.new("sub", "SUBSURF")
            mod.levels = mod.render_levels = subdiv
        graph = bpy.context.evaluated_depsgraph_get()
        done = bpy.data.meshes.new_from_object(obj.evaluated_get(graph))
        obj.modifiers.clear()
        obj.data = done
        for poly in done.polygons:
            poly.use_smooth = True
        done.set_sharp_from_angle(angle=math.radians(sharp))
        group = obj.vertex_groups.new(name=bone)
        group.add(range(len(done.vertices)), 1.0, "REPLACE")
        self.parts.append(obj)
        return obj

    def loft(self, name, p0, p1, profile, mat, bone, arc=None, seg=36, rows=14,
             power=2.4, grooves=(), solid=0.0, bevel=0.0035, depth=0.93):
        """profile rows are (t, half_width, half_depth[, forward_shift])."""
        p0, p1 = V(p0), V(p1)
        axis = (p1 - p0).normalized()
        side = V((1, 0, 0)) if abs(axis.x) < 0.9 else V((0, 0, 1))
        u = (side - axis * side.dot(axis)).normalized()
        front = V((0, -1, 0)) if abs(axis.y) < 0.9 else V((0, 0, 1))
        v = (front - axis * front.dot(axis) - u * front.dot(u)).normalized()
        profile = [tuple(row) + (0.0,) * (4 - len(row)) for row in profile]
        first, last = profile[0][0], profile[-1][0]
        samples = [(first + (last - first) * i / rows, 1.0) for i in range(rows + 1)]
        for g in grooves:
            samples = [s for s in samples if abs(s[0] - g) > 0.03]
            samples += [(g - 0.022, 1.0), (g - 0.012, depth), (g + 0.012, depth), (g + 0.022, 1.0)]
        samples.sort()
        full = arc is None
        lo, hi = (0.0, 2 * math.pi) if full else (math.radians(arc[0]), math.radians(arc[1]))
        steps = seg if full else max(int(seg * (hi - lo) / (2 * math.pi)), 8)
        cols = steps if full else steps + 1
        verts = []
        for t, pinch in samples:
            a, b, shift = catmull(profile, t)
            center = p0.lerp(p1, t) + v * shift
            for j in range(cols):
                th = lo + (hi - lo) * j / steps
                c, s = math.cos(th), math.sin(th)
                x = math.copysign(abs(c) ** (2 / power), c) * a * pinch
                y = math.copysign(abs(s) ** (2 / power), s) * b * pinch
                verts.append(center + u * x + v * y)
        faces = []
        for i in range(len(samples) - 1):
            for j in range(steps):
                k = (j + 1) % cols
                faces.append((i * cols + j, (i + 1) * cols + j, (i + 1) * cols + k, i * cols + k))
        # Make sure the faces look outward, whichever way the limb points.
        mid = faces[(len(samples) // 2 - 1) * steps + steps // 3]
        q = [verts[n] for n in mid]
        normal = (q[1] - q[0]).cross(q[3] - q[0])
        core = p0.lerp(p1, samples[len(samples) // 2 - 1][0])
        if normal.dot((q[0] + q[2]) / 2 - core) < 0:
            faces = [tuple(reversed(f)) for f in faces]
            flipped = True
        else:
            flipped = False
        if full:
            bottom = tuple(range(cols))
            top = tuple((len(samples) - 1) * cols + j for j in range(cols))
            faces += [bottom[::-1], top] if flipped else [bottom, top[::-1]]
        return self.finish(name, verts, faces, mat, bone, solid=0.0 if full else (solid or 0.012),
                           bevel=bevel)

    def ball(self, name, center, rx, ry, rz, mat, bone, seg=24):
        c = V(center)
        prof = []
        for i in range(9):
            ang = math.pi * (0.04 + 0.92 * i / 8)
            prof.append(((1 - math.cos(ang)) / 2, rx * math.sin(ang), ry * math.sin(ang)))
        lo, hi = c - V((0, 0, rz)), c + V((0, 0, rz))
        return self.loft(name, lo, hi, prof, mat, bone, seg=seg, rows=10, power=2.0, bevel=0)

    def ring(self, name, center, axis, rx, ry, tube, mat, bone, seg=36, sides=8):
        c, axis = V(center), V(axis).normalized()
        side = V((1, 0, 0)) if abs(axis.x) < 0.9 else V((0, 0, 1))
        u = (side - axis * side.dot(axis)).normalized()
        v = axis.cross(u)
        verts, faces = [], []
        for i in range(seg):
            a = 2 * math.pi * i / seg
            spot = u * math.cos(a) * rx + v * math.sin(a) * ry
            out = spot.normalized()
            for j in range(sides):
                b = 2 * math.pi * j / sides
                verts.append(c + spot + out * math.cos(b) * tube + axis * math.sin(b) * tube)
        for i in range(seg):
            for j in range(sides):
                n, m = (i + 1) % seg, (j + 1) % sides
                faces.append((i * sides + j, n * sides + j, n * sides + m, i * sides + m))
        return self.finish(name, verts, faces, mat, bone)

    def rod(self, name, p0, p1, r0, r1, mat, bone, power=2.0, seg=16):
        return self.loft(name, p0, p1, [(0, r0, r0), (1, r1, r1)], mat, bone, seg=seg, rows=3,
                         power=power, bevel=min(r0, r1) * 0.25)


# ---------------------------------------------------------------- skeleton map
def mirror(p, s):
    return (p[0] * s, p[1], p[2])


FINGERS = {  # name: (base, knuckle, tip) for the left hand; palm faces the body
    "thumb": ((0.455, -0.058, 0.955), (0.452, -0.083, 0.918), (0.448, -0.097, 0.882)),
    "index": ((0.470, -0.048, 0.912), (0.475, -0.051, 0.868), (0.477, -0.053, 0.832)),
    "fingers": ((0.470, -0.006, 0.912), (0.475, -0.006, 0.866), (0.477, -0.006, 0.828)),
}


WRIST = (0.462, -0.02, 0.995)
HAND_SCALE = 1.5
HEAD_DROP = 0.035
ARM_OUT = 0.028  # wider shoulders for the V-shaped build


HAND_TWIST = 38  # degrees; shows the back of each hand from the front


def spin(sign):
    return Matrix.Rotation(math.radians(-HAND_TWIST * sign), 3, "Z")


def swing(p, sign):
    """Turn a hand point around the vertical line through its own wrist."""
    pivot = V((sign * (WRIST[0] + ARM_OUT), WRIST[1], WRIST[2]))
    return pivot + spin(sign) @ (V(p) - pivot)


def grown(p):
    """Grow a left-hand point away from the wrist."""
    return tuple(w + (c - w) * HAND_SCALE for c, w in zip(p, WRIST))


def bone_table():
    """name -> (head, tail, parent). Clear names, so the site code can read them."""
    bones = {
        "root": ((0, 0, 0.0), (0, 0, 0.25), None),
        "hips": ((0, 0, 1.02), (0, 0, 1.17), "root"),
        "spine": ((0, 0, 1.17), (0, 0, 1.34), "hips"),
        "chest": ((0, 0, 1.34), (0, 0, 1.62), "spine"),
        "neck": ((0, 0, 1.62), (0, 0, 1.735 - HEAD_DROP), "chest"),
        "head": ((0, 0, 1.735 - HEAD_DROP), (0, 0, 2.0 - HEAD_DROP), "neck"),
    }
    for s, tag in ((1, "L"), (-1, "R")):
        def add(name, head, tail, parent):
            wide = 0 if name in ("shoulder", "thigh", "shin", "foot") else ARM_OUT
            head, tail = (head[0] + wide, head[1], head[2]), (tail[0] + wide, tail[1], tail[2])
            head, tail = mirror(head, s), mirror(tail, s)
            if name == "hand" or name.endswith(("_01", "_02")):
                head, tail = tuple(swing(head, s)), tuple(swing(tail, s))
            bones[f"{name}.{tag}"] = (head, tail, parent)

        add("shoulder", (0.07, 0, 1.585), (0.305 + ARM_OUT - 0.01, 0, 1.585), "chest")
        add("upper_arm", (0.305, 0, 1.575), (0.390, 0.005, 1.285), f"shoulder.{tag}")
        add("forearm", (0.390, 0.005, 1.285), (0.462, -0.02, 0.995), f"upper_arm.{tag}")
        add("hand", WRIST, grown((0.472, -0.022, 0.912)), f"forearm.{tag}")
        for finger, (a, b, c) in FINGERS.items():
            add(f"{finger}_01", grown(a), grown(b), f"hand.{tag}")
            add(f"{finger}_02", grown(b), grown(c), f"{finger}_01.{tag}")
        add("thigh", (0.108, 0, 1.01), (0.138, -0.008, 0.57), "hips")
        add("shin", (0.138, -0.008, 0.57), (0.158, 0.012, 0.13), f"thigh.{tag}")
        add("foot", (0.158, 0.012, 0.13), (0.163, -0.14, 0.04), f"shin.{tag}")
    return bones


# ---------------------------------------------------------------- the suit
CORNERS = (0, 32, 62, 82, 98, 118, 148, 180, 212, 242, 270, 298, 328, 360)


class Form:
    """An invisible faceted body part. Armor plates are cut out of its skin."""

    def __init__(self, p0, p1, rows, power=2.7, corners=CORNERS):
        self.corners = corners
        self.p0, self.p1, self.power = V(p0), V(p1), power
        axis = (self.p1 - self.p0).normalized()
        side = V((1, 0, 0)) if abs(axis.x) < 0.9 else V((0, 0, 1))
        self.u = (side - axis * side.dot(axis)).normalized()
        front = V((0, -1, 0)) if abs(axis.y) < 0.9 else V((0, 0, 1))
        self.v = (front - axis * front.dot(axis) - self.u * front.dot(self.u)).normalized()
        self.rows = [tuple(r) + (0.0,) * (4 - len(r)) for r in rows]

    def size(self, t):
        rows = self.rows
        i = 0
        while i < len(rows) - 2 and t > rows[i + 1][0]:
            i += 1
        lo, hi = rows[i], rows[i + 1]
        s = min(max((t - lo[0]) / (hi[0] - lo[0]), 0), 1)
        return [lo[k] + (hi[k] - lo[k]) * s for k in (1, 2, 3)]

    def point(self, th, t, lift=0.0):
        a, b, shift = self.size(t)
        th %= 360
        ring = self.corners
        k = max(i for i in range(len(ring) - 1) if ring[i] <= th)
        ends = []
        for corner in ring[k:k + 2]:
            c, s = math.cos(math.radians(corner)), math.sin(math.radians(corner))
            ends.append(V((math.copysign(abs(c) ** (2 / self.power), c) * (a + lift),
                           math.copysign(abs(s) ** (2 / self.power), s) * (b + lift))))
        xy = ends[0].lerp(ends[1], (th - ring[k]) / (ring[k + 1] - ring[k]))
        return self.p0.lerp(self.p1, t) + self.v * shift + self.u * xy.x + self.v * xy.y


def plate(s, name, form, cols, mat, bone, lift=0.0, thick=0.012, edge=False, steps=3, closed=False):
    """cols are (angle, bottom, top): the outline of one armor plate drawn on a form."""
    first, last = cols[0][0], cols[-1][0]
    angles = {c[0] for c in cols} | {k + turn for turn in (-360, 0, 360) for k in form.corners
                                     if first < k + turn < last}
    breaks = [r[0] for r in form.rows]
    grid = []
    for th in sorted(angles):
        i = 0
        while i < len(cols) - 2 and th > cols[i + 1][0]:
            i += 1
        a, b = cols[i], cols[i + 1]
        f = (th - a[0]) / (b[0] - a[0])
        lo, hi = a[1] + (b[1] - a[1]) * f, a[2] + (b[2] - a[2]) * f
        ts = sorted([lo + (hi - lo) * n / steps for n in range(steps + 1)]
                    + [min(max(x, lo), hi) for x in breaks])
        grid.append([(form.point(th, t, lift), form.p0.lerp(form.p1, t)) for t in ts])
    bm = bmesh.new()
    made = [[bm.verts.new(p) for p, _ in column] for column in grid]
    for j in range(len(made) - 1):
        for i in range(len(made[0]) - 1):
            bm.faces.new((made[j][i], made[j + 1][i], made[j + 1][i + 1], made[j][i + 1]))
    if closed:
        bm.faces.new([column[0] for column in made[:-1]])
        bm.faces.new([column[-1] for column in made[:-1]])
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5)
    bmesh.ops.dissolve_degenerate(bm, edges=bm.edges, dist=1e-6)
    if closed:
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    else:
        bm.normal_update()
        middle = form.p0.lerp(form.p1, 0.5)
        axis = (form.p1 - form.p0).normalized()
        vote = 0.0
        for face in bm.faces:
            out = face.calc_center_median() - middle
            vote += face.normal.dot(out - axis * out.dot(axis)) * face.calc_area()
        if vote < 0:
            bmesh.ops.reverse_faces(bm, faces=bm.faces)
    bm.verts.index_update()
    verts = [v.co.copy() for v in bm.verts]
    faces = [tuple(v.index for v in f.verts) for f in bm.faces]
    bm.free()
    return s.finish(name, verts, faces, mat, bone, solid=0.0 if closed else thick,
                    bevel=0.0032 if edge else 0.0024, edge=edge, angle=50, sharp=24)


def core(s, name, form, mat, bone, lift=0.0, lo=0.0, hi=1.0):
    return plate(s, name, form, [(a, lo, hi) for a in (0, 90, 180, 270, 360)], mat, bone, lift=lift,
                 closed=True)


def flip(cols, sign):
    """Mirror a plate outline for the hero's right side."""
    return cols if sign > 0 else [(180 - a, lo, hi) for a, lo, hi in reversed(cols)]


def slot(s, name, a, b, r, bone, mat="glow"):
    s.rod(name, a, b, r, r, mat, bone, power=4.0, seg=8)


def bellows(s, p0, p1, r, bone, count=3):
    """Ribbed dark undersuit, peeking out at a joint."""
    p0, p1 = V(p0), V(p1)
    for i in range(count):
        s.ring("rib_seal", p0.lerp(p1, i / max(count - 1, 1)), p1 - p0, r, r, 0.009, "under", bone, seg=18, sides=6)


def decal(s, text, form, th, t, lift, size, bone):
    curve = bpy.data.curves.new(text, "FONT")
    curve.body, curve.size, curve.extrude = text, size, 0.0008
    curve.align_x, curve.align_y = "CENTER", "CENTER"
    flat = bpy.data.objects.new(text, curve)
    bpy.context.collection.objects.link(flat)
    mesh = bpy.data.meshes.new_from_object(flat.evaluated_get(bpy.context.evaluated_depsgraph_get()))
    bpy.data.objects.remove(flat)
    spot = form.point(th, t, lift)
    right = (form.point(th - 7, t, lift) - form.point(th + 7, t, lift)).normalized()
    if right.x < 0:
        right = -right
    up = (form.point(th, t - 0.05, lift) - form.point(th, t + 0.05, lift)).normalized()
    if up.z < 0:
        up = -up
    out = right.cross(up).normalized()
    up = out.cross(right)
    frame = Matrix((right, up, out)).transposed().to_4x4()
    frame.translation = spot + out * 0.002
    mesh.transform(frame)
    mesh.materials.clear()
    mesh.materials.append(s.mats["decal"])
    obj = bpy.data.objects.new("decal", mesh)
    bpy.context.collection.objects.link(obj)
    obj.vertex_groups.new(name=bone).add(range(len(mesh.vertices)), 1.0, "REPLACE")
    s.parts.append(obj)


def bolt(s, form, th, t, lift, bone, r=0.0055):
    a, b = form.point(th, t, lift - 0.002), form.point(th, t, lift + 0.005)
    s.rod("bolt", a, b, r, r * 0.8, "edge", bone, seg=8)


def helmet(s):
    h = Form((0, 0, 1.730), (0, 0, 2.006),
             [(0, 0.046, 0.090, 0.022), (0.16, 0.096, 0.132, 0.016), (0.42, 0.118, 0.148, 0.006),
              (0.66, 0.140, 0.152), (0.82, 0.126, 0.142, -0.008), (1.0, 0.030, 0.058, -0.020)],
             power=3.2, corners=(0, 48, 76, 90, 104, 132, 180, 228, 270, 312, 360))
    core(s, "skull", h, "under", "head", lift=-0.012)
    # One shell runs from jaw to crown round the sides and back. Only the face opens for the recessed visor.
    plate(s, "face_brow", h, [(a, t, 1.0) for a, t in ((24, 0.67), (32, 0.67), (62, 0.63), (90, 0.52), (118, 0.63),
                                                       (148, 0.67), (156, 0.67))], "red", "head", thick=0.012, steps=6)
    plate(s, "face_jaw", h, [(a, 0.04, t) for a, t in ((24, 0.53), (32, 0.49), (62, 0.43), (90, 0.30), (118, 0.43),
                                                       (148, 0.49), (156, 0.53))], "red", "head", thick=0.012, steps=5)
    plate(s, "shell", h, [(152, 0.14, 1.0), (180, 0.10, 1.0), (228, 0.18, 1.0), (270, 0.22, 1.0), (312, 0.18, 1.0),
                          (360, 0.10, 1.0), (388, 0.14, 1.0)], "red", "head", lift=0.003, thick=0.012, steps=8)
    plate(s, "visor", h, [(22, 0.51, 0.69), (32, 0.47, 0.69), (62, 0.41, 0.65), (90, 0.28, 0.54), (118, 0.41, 0.65),
                          (148, 0.47, 0.69), (158, 0.51, 0.69)], "glow", "head", lift=-0.007, thick=0.004, steps=4)
    s.loft("crest", (0, -0.098, 1.958), (0, 0.150, 1.978),
           [(0, 0.006, 0.003), (0.25, 0.034, 0.018, 0.020), (0.55, 0.032, 0.026, 0.022), (0.82, 0.024, 0.028, 0.012),
            (1, 0.006, 0.010)], "graphite", "head", seg=8, rows=12, power=1.5)
    bevor = Form((0, 0, 1.690), (0, 0, 1.778), [(0, 0.082, 0.150), (0.5, 0.100, 0.150, 0.006), (1, 0.092, 0.132, 0.016)])
    plate(s, "bevor", bevor, [(34, 0.55, 1.0), (62, 0.18, 0.86), (90, -0.04, 0.74), (118, 0.18, 0.86), (146, 0.55, 1.0)],
          "graphite", "head", lift=0.004, thick=0.011)
    for side in (1, -1):
        # a swept-back panel line, so the side reads as one raked shell instead of stacked bands
        plate(s, "temple_sweep", h, flip([(-66, 0.72, 0.80), (-22, 0.54, 0.66), (24, 0.36, 0.46)], side), "graphite",
              "head", lift=0.014, thick=0.006)
        bolt(s, h, 90 - side * 96, 0.36, 0.012, "head", 0.011)
    for part in s.parts:  # the whole head sits lower, so the neck stops looking like a stalk
        if part.vertex_groups[0].name == "head":
            for vert in part.data.vertices:
                vert.co.z -= HEAD_DROP
    s.rod("neck", (0, 0, 1.62), (0, 0, 1.72), 0.082, 0.072, "under", "neck")
    s.ring("collar", (0, 0, 1.668), (0, 0, 1), 0.104, 0.104, 0.015, "graphite", "chest", sides=6, seg=24)
    g = Form((0, 0, 1.605), (0, 0, 1.712), [(0, 0.176, 0.132), (0.55, 0.132, 0.118), (1, 0.116, 0.110)])
    plate(s, "gorget", g, [(112, 0.0, 0.62), (150, 0.0, 0.92), (210, 0.0, 1.0), (270, 0.0, 1.0), (330, 0.0, 1.0),
                           (390, 0.0, 0.92), (428, 0.0, 0.62)], "red", "chest", thick=0.012)


def torso(s):
    body = Form((0, 0, 1.17), (0, 0, 1.665),
                [(0, 0.134, 0.100), (0.20, 0.134, 0.102), (0.42, 0.200, 0.142), (0.67, 0.288, 0.172),
                 (0.84, 0.292, 0.158), (1.0, 0.140, 0.092)], power=2.9)
    core(s, "under_waist", body, "under", "spine", lift=-0.012, hi=0.46)
    core(s, "under_chest", body, "under", "chest", lift=-0.018, lo=0.42)
    plate(s, "chest_works", body, [(30, 0.60, 0.86), (50, 0.46, 0.93), (90, 0.45, 0.91), (130, 0.46, 0.93), (150, 0.60, 0.86)],
          "graphite", "chest", lift=-0.010, thick=0.008)
    for z in (0.545, 0.705, 0.835):
        slot(s, "piston", body.point(42, z, 0.001), body.point(138, z, 0.001), 0.006, "chest", "graphite")
    plate(s, "sternum_up", body, [(76, 0.72, 0.915), (90, 0.69, 0.875), (104, 0.72, 0.915)], "red", "chest", lift=0.006, thick=0.014, edge=True)
    plate(s, "sternum_low", body, [(75, 0.47, 0.685), (90, 0.445, 0.665), (105, 0.47, 0.685)], "red", "chest", lift=0.004, thick=0.013, edge=True)
    for sign in (1, -1):
        plate(s, "pec_top", body, flip([(31, 0.70, 0.86), (50, 0.72, 0.935), (72, 0.735, 0.945)], sign), "red", "chest", lift=0.002, thick=0.015, edge=True)
        plate(s, "pec_bottom", body, flip([(33, 0.62, 0.675), (50, 0.475, 0.695), (71, 0.44, 0.71)], sign), "red", "chest", thick=0.015, edge=True)
        plate(s, "pec_chip", body, flip([(40, 0.76, 0.82), (52, 0.75, 0.885), (68, 0.775, 0.865)], sign), "red", "chest", lift=0.019, thick=0.008, edge=True)
        plate(s, "pec_tab", body, flip([(44, 0.54, 0.62), (56, 0.51, 0.655), (66, 0.54, 0.63)], sign), "graphite", "chest", lift=0.017, thick=0.007)
        for th, z in ((46, 0.90), (66, 0.50), (35, 0.745)):
            bolt(s, body, 90 - sign * (90 - th), z, 0.017, "chest")
        plate(s, "clavicle", body, flip([(36, 0.875, 0.965), (62, 0.945, 1.0), (84, 0.935, 0.975)], sign),
              "graphite", "chest", lift=0.010, thick=0.010)
        plate(s, "under_pec", body, flip([(40, 0.45, 0.55), (62, 0.385, 0.43), (84, 0.385, 0.425)], sign),
              "red", "chest", lift=0.006, thick=0.010)
        plate(s, "flank", body, flip([(-52, 0.44, 0.74), (-8, 0.54, 0.76), (28, 0.50, 0.58)], sign),
              "red", "chest", thick=0.013)
        plate(s, "flank_low", body, flip([(-52, 0.36, 0.43), (-8, 0.34, 0.46), (30, 0.38, 0.45)], sign),
              "graphite", "chest", lift=0.004, thick=0.011)
        slot(s, "rib_slot", body.point(90 - sign * 100, 0.495, 0.006), body.point(90 - sign * 74, 0.50, 0.006), 0.0045, "chest")
        plate(s, "oblique", body, flip([(8, 0.07, 0.33), (30, 0.02, 0.37), (45, 0.07, 0.30)], sign),
              "graphite", "spine", lift=-0.001, thick=0.011)
    for i, (low, high) in enumerate(((0.245, 0.375), (0.135, 0.27), (0.02, 0.16))):
        plate(s, f"ab_{i}", body, [(52, low + 0.045, high + 0.02), (82, low + 0.012, high), (90, low, high - 0.018),
                                   (98, low + 0.012, high), (128, low + 0.045, high + 0.02)],
              "graphite", "spine", lift=0.001 + i * 0.002, thick=0.011)
    seam_y = body.point(90, 0.575, 0.0175).y
    slot(s, "seam_seat", (-0.064, seam_y + 0.001, 1.455), (0.064, seam_y + 0.001, 1.455), 0.011, "chest", "under")
    slot(s, "sternum_seam", (-0.052, seam_y - 0.008, 1.455), (0.052, seam_y - 0.008, 1.455), 0.0052, "chest")
    back(s, body)


def back(s, body):
    plate(s, "back_main", body, [(202, 0.56, 0.86), (236, 0.50, 0.97), (270, 0.57, 0.93), (304, 0.50, 0.97), (338, 0.56, 0.86)],
          "red", "chest", thick=0.015, edge=True)
    plate(s, "back_low", body, [(214, 0.38, 0.53), (270, 0.30, 0.55), (326, 0.38, 0.53)], "graphite", "chest", thick=0.012)
    for i in range(2):
        plate(s, f"lumbar_{i}", body, [(222, 0.03 + i * 0.13, 0.15 + i * 0.13), (270, 0.0 + i * 0.13, 0.17 + i * 0.13),
                                       (318, 0.03 + i * 0.13, 0.15 + i * 0.13)], "graphite", "spine", lift=i * 0.002)
    s.loft("pack", (0, 0.185, 1.43), (0, 0.172, 1.62), [(0, 0.055, 0.022), (0.3, 0.088, 0.036), (0.8, 0.080, 0.034), (1, 0.050, 0.020)],
           "graphite", "chest", seg=12, rows=6, power=5.0)
    s.loft("pack_cover", (0, 0.213, 1.46), (0, 0.200, 1.59), [(0, 0.038, 0.012), (0.5, 0.060, 0.016), (1, 0.034, 0.010)],
           "red", "chest", seg=12, rows=4, power=5.0)


def waist(s):
    belt = Form((0, 0, 1.125), (0, 0, 1.182), [(0, 0.150, 0.114), (1, 0.134, 0.103)], power=2.9)
    core(s, "belt_core", belt, "graphite", "hips")
    plate(s, "belt_band", belt, [(a, 0.12, 0.86) for a in (0, 90, 180, 270, 360)], "graphite", "hips", lift=0.004, thick=0.007, edge=True)
    plate(s, "buckle", belt, [(74, 0.15, 1.12), (90, -0.25, 1.12), (106, 0.15, 1.12)], "red", "hips", lift=0.013, thick=0.009, edge=True)
    hips = Form((0, 0, 0.925), (0, 0, 1.14), [(0, 0.212, 0.112), (0.45, 0.196, 0.120), (1, 0.150, 0.110)], power=2.9)
    pelvis = Form((0, 0, 0.925), (0, 0, 1.135), [(0, 0.050, 0.058), (0.45, 0.125, 0.096), (1, 0.146, 0.106)])
    core(s, "pelvis", pelvis, "under", "hips")
    for sign in (1, -1):
        plate(s, "hip_guard", hips, flip([(-55, 0.40, 0.96), (-12, 0.02, 0.98), (24, 0.14, 0.98), (42, 0.46, 0.95)], sign),
              "red", "hips", lift=0.008, thick=0.012, edge=True)
        plate(s, "hip_lame", hips, flip([(-45, 0.22, 0.55), (-10, -0.14, 0.40), (30, 0.04, 0.46)], sign),
              "graphite", "hips", lift=-0.004, thick=0.010)
        plate(s, "tasset", hips, flip([(46, 0.50, 0.94), (66, 0.30, 0.95), (79, 0.62, 0.93)], sign),
              "graphite", "hips", thick=0.011)
    for sign in (1, -1):
        for i, (lo, hi, lift, mat) in enumerate(((0.52, 0.84, 0.030, "red"), (0.22, 0.58, 0.024, "graphite"), (-0.16, 0.30, 0.019, "red"))):
            plate(s, f"skirt_{i}", hips, flip([(-62, lo + 0.08, hi), (-14, lo - 0.08, hi + 0.02), (20, lo, hi), (36, lo + 0.14, hi - 0.04)], sign),
                  mat, "hips", lift=lift, thick=0.009, edge=mat == "red")
            plate(s, f"skirt_rear_{i}", hips, flip([(222, lo + 0.08, hi), (252, lo - 0.04, hi), (266, lo + 0.10, hi)], sign),
                  mat, "hips", lift=lift - 0.016, thick=0.009)
    plate(s, "front_tab", hips, [(81, 0.66, 0.92), (90, 0.52, 0.92), (99, 0.66, 0.92)], "graphite", "hips", thick=0.009)
    plate(s, "seat", hips, [(215, 0.52, 0.95), (270, 0.30, 0.96), (325, 0.52, 0.95)], "graphite", "hips", lift=-0.006, thick=0.012)


def arm(s, sign, tag):
    def m(p):
        return V(mirror(p, sign))

    out = V((ARM_OUT * sign, 0, 0))
    shoulder, elbow, wrist = m((0.305, 0, 1.575)) + out, m((0.390, 0.005, 1.285)) + out, m((0.462, -0.02, 0.995)) + out
    upper, fore, hand = f"upper_arm.{tag}", f"forearm.{tag}", f"hand.{tag}"
    s.ball("shoulder_joint", shoulder, 0.066, 0.066, 0.066, "under", f"shoulder.{tag}")
    pad = Form(m((0.248, 0, 1.678)) + out, m((0.412, 0, 1.462)) + out,
               [(0, 0.042, 0.060), (0.24, 0.108, 0.122), (0.58, 0.130, 0.138), (1.0, 0.098, 0.108), (1.12, 0.090, 0.100)], power=3.0)
    core(s, "pad_core", pad, "graphite", upper, lift=-0.012, hi=0.8)
    ring = ((0, 0.70), (62, 0.55), (90, 0.49), (118, 0.55), (180, 0.64), (270, 0.55), (360, 0.70))
    for label, angles in (("pad_front", (0, 62, 90, 106)), ("pad_rear", (116, 180, 270, 360))):
        edges = {a: h for a, h in ring} | {106: 0.52, 116: 0.55}
        plate(s, label, pad, flip([(a, 0.02, edges[a]) for a in angles], sign), "red", upper, lift=0.004, thick=0.014, edge=True)
    plate(s, "pad_seam", pad, flip([(100, 0.02, 0.50), (122, 0.02, 0.55)], sign), "graphite", upper, lift=-0.006, thick=0.006)
    for angles in ((200, 222, 252), (128, 150, 176)):
        plate(s, "pad_chip", pad, flip([(angles[0], 0.22, 0.34), (angles[1], 0.16, 0.44), (angles[2], 0.24, 0.36)], sign),
              "graphite" if angles[0] > 180 else "red", upper, lift=0.019, thick=0.007, edge=angles[0] < 180)
    for th in (128, 150, 168):
        bolt(s, pad, 90 - sign * (90 - th), 0.46, 0.019, upper)
    plate(s, "pad_mid", pad, flip([(a, h - 0.10, h + 0.27) for a, h in ring], sign), "red", upper, lift=-0.007, thick=0.011, edge=True)
    plate(s, "pad_low", pad, flip([(-100, 0.88, 1.06), (-40, 0.82, 1.13), (40, 0.82, 1.13), (100, 0.88, 1.06)], sign),
          "graphite", upper, lift=-0.014, thick=0.010)
    raised = flip([(-52, 0.14, 0.42), (0, 0.10, 0.52), (52, 0.18, 0.40)], sign)
    plate(s, "pad_crown", pad, raised, "red", upper, lift=0.020, thick=0.009, edge=True)
    if sign > 0:
        decal(s, "HP-01", pad, 70, 0.30, 0.021, 0.032, upper)
    s.rod("upper_under", shoulder, elbow, 0.050, 0.042, "under", upper)
    bicep = Form(shoulder, elbow, [(0.20, 0.060, 0.064), (0.52, 0.078, 0.084), (0.76, 0.068, 0.072), (0.92, 0.050, 0.054)])
    plate(s, "bicep", bicep, flip([(28, 0.40, 0.80), (62, 0.30, 0.90), (118, 0.30, 0.90), (152, 0.42, 0.76)], sign), "graphite", upper)
    plate(s, "arm_outer", bicep, flip([(-62, 0.34, 0.82), (-12, 0.24, 0.90), (24, 0.40, 0.76)], sign), "graphite", upper, lift=0.004)
    plate(s, "tricep", bicep, flip([(170, 0.40, 0.76), (225, 0.28, 0.90), (292, 0.36, 0.80)], sign), "graphite", upper)
    bellows(s, shoulder.lerp(elbow, 0.93), elbow.lerp(wrist, 0.09), 0.044, fore, 3)
    s.ball("elbow", elbow, 0.044, 0.044, 0.044, "under", fore)
    lower = Form(elbow, wrist, [(0.10, 0.052, 0.056), (0.30, 0.080, 0.086), (0.55, 0.086, 0.092), (0.80, 0.068, 0.072), (0.97, 0.052, 0.056)])
    core(s, "fore_core", lower, "graphite", fore, lift=-0.012, lo=0.12, hi=0.97)
    plate(s, "fore_front", lower, flip([(34, 0.30, 0.76), (62, 0.18, 0.90), (90, 0.24, 0.84), (118, 0.18, 0.90), (150, 0.30, 0.76)], sign),
          "red", fore, edge=True)
    plate(s, "fore_inner", lower, flip([(160, 0.24, 0.72), (205, 0.16, 0.88), (250, 0.30, 0.80)], sign), "red", fore)
    plate(s, "fore_back", lower, flip([(256, 0.20, 0.66), (285, 0.12, 0.80), (300, 0.24, 0.70)], sign), "red", fore, lift=0.004)
    plate(s, "elbow_guard", lower, flip([(-70, 0.02, 0.24), (0, -0.06, 0.34), (45, 0.06, 0.22)], sign), "red", fore, lift=0.010, edge=True)
    # The signature piece: a chunky holo-gauntlet with its emitter strip and wrist lens.
    plate(s, "gauntlet", lower, flip([(-68, 0.38, 0.90), (-32, 0.27, 1.00), (32, 0.27, 1.00), (68, 0.38, 0.90)], sign),
          "graphite", fore, lift=0.004, thick=0.028, edge=True)
    for th in (-52, 38):
        plate(s, "gauntlet_rail", lower, flip([(th, 0.46, 0.84), (th + 14, 0.40, 0.90)], sign), "graphite", fore, lift=0.033, thick=0.008)
    slot(s, "emitter_seat", lower.point(90 - sign * 112, 0.42, 0.030), lower.point(90 - sign * 70, 0.70, 0.030), 0.012, fore, "under")
    slot(s, "emitter", lower.point(90 - sign * 110, 0.44, 0.040), lower.point(90 - sign * 72, 0.69, 0.040), 0.0065, fore)
    lens = lower.point(90 - sign * 104, 0.86, 0.034)
    face = V((sign, 0, 0.18)).normalized()
    s.rod("lens_body", lens - face * 0.012, lens + face * 0.006, 0.019, 0.017, "under", fore)
    s.ring("lens_ring", lens + face * 0.007, face, 0.013, 0.013, 0.0035, "glow", fore, seg=20, sides=6)
    slot(s, "fore_slot", lower.point(90 - sign * 10, 0.52, 0.004), lower.point(90 - sign * 10, 0.64, 0.004), 0.0045, fore)
    s.rod("wrist_sleeve", elbow.lerp(wrist, 0.90), wrist + V((sign * 0.003, 0, -0.022)), 0.044, 0.038, "under", fore)
    glove(s, sign, tag, wrist)


def glove(s, sign, tag, wrist):
    def m(p):
        return V(mirror(p, sign))

    out = V((ARM_OUT * sign, 0, 0))
    hand = f"hand.{tag}"
    first_hand_part = len(s.parts)
    s.loft("palm", m((0.462, -0.020, 0.993)) + out, m((0.472, -0.022, 0.908)) + out,
           [(0, 0.027, 0.036), (0.4, 0.031, 0.058), (1, 0.022, 0.055)], "graphite", hand, seg=10, rows=5, power=3.6)
    s.loft("hand_plate", m((0.465, -0.020, 0.988)) + out, m((0.476, -0.022, 0.916)) + out,
           [(0, 0.034, 0.040), (0.45, 0.040, 0.064), (1, 0.029, 0.058)], "red", hand,
           arc=(-64, 64) if sign > 0 else (116, 244), seg=22, rows=4, power=3.8, solid=0.008)
    slot(s, "palm_glow", m((0.437, -0.022, 0.950)) + out, m((0.428, -0.022, 0.949)) + out, 0.020, hand)
    for finger, (a, b, c) in FINGERS.items():
        spread = (0.0,) if finger != "fingers" else (-0.021, 0.007, 0.035)
        for i, dy in enumerate(spread):
            a2, b2, c2 = (m((p[0], p[1] + dy, p[2] + i * 0.004)) + out for p in (a, b, c))
            wide = 0.0172 if finger == "thumb" else 0.0138
            s.rod(f"{finger}_a", a2, a2.lerp(b2, 0.90), wide, wide * 0.90, "graphite", f"{finger}_01.{tag}", power=2.7, seg=12)
            s.ball(f"{finger}_k", b2, wide * 0.78, wide * 0.78, wide * 0.78, "under", f"{finger}_02.{tag}", seg=8)
            tip, mid = f"{finger}_02.{tag}", b2.lerp(c2, 0.55)
            s.rod(f"{finger}_b", b2.lerp(c2, 0.10), mid.lerp(b2, 0.08), wide * 0.92, wide * 0.80, "graphite", tip, power=2.7, seg=12)
            s.ball(f"{finger}_j", mid, wide * 0.60, wide * 0.60, wide * 0.60, "under", tip, seg=8)
            s.rod(f"{finger}_c", mid.lerp(c2, 0.12), c2, wide * 0.76, wide * 0.46, "red" if finger == "thumb" else "graphite", tip, power=2.7, seg=12)
            off = V((sign * wide * 0.62, 0, 0))
            s.rod(f"{finger}_knuckle", a2.lerp(b2, 0.05) + off, a2.lerp(b2, 0.62) + off, wide * 0.72, wide * 0.55, "red", f"{finger}_01.{tag}", power=3.0, seg=12)
    s.loft("knuckle_bar", m((0.476, -0.060, 0.914)) + out, m((0.476, 0.034, 0.914)) + out,
           [(0, 0.008, 0.010), (0.2, 0.014, 0.017), (0.8, 0.014, 0.017), (1, 0.008, 0.010)], "red", hand, seg=10, rows=5, power=3.0)
    s.loft("cuff", m((0.463, -0.020, 1.012)) + out, m((0.466, -0.020, 0.978)) + out,
           [(0, 0.046, 0.054), (0.5, 0.052, 0.062), (1, 0.040, 0.052)], "graphite", hand, seg=12, rows=3, power=3.0)
    for part in s.parts[first_hand_part:]:
        for vert in part.data.vertices:
            vert.co = swing(wrist + (vert.co - wrist) * HAND_SCALE, sign)


def leg(s, sign, tag):
    def m(p):
        return V(mirror(p, sign))

    hip, knee, ankle = m((0.108, 0, 1.01)), m((0.138, -0.008, 0.57)), m((0.158, 0.012, 0.13))
    thigh, shin, foot = f"thigh.{tag}", f"shin.{tag}", f"foot.{tag}"
    s.ball("hip", hip, 0.068, 0.066, 0.066, "under", thigh)
    quad = Form(hip, knee, [(0.04, 0.072, 0.076), (0.26, 0.106, 0.112), (0.55, 0.092, 0.100), (0.80, 0.066, 0.074), (0.93, 0.058, 0.064)])
    core(s, "thigh_core", quad, "under", thigh, lift=-0.014, hi=0.93)
    plate(s, "quad", quad, flip([(44, 0.26, 0.76), (68, 0.17, 0.89), (90, 0.22, 0.84), (112, 0.17, 0.89), (136, 0.26, 0.76)], sign), "graphite", thigh, lift=0.001)
    plate(s, "quad_upper", quad, flip([(44, 0.18, 0.44), (68, 0.11, 0.54), (90, 0.17, 0.66), (112, 0.11, 0.54), (136, 0.18, 0.44)], sign),
          "red", thigh, lift=0.013, thick=0.012, edge=True)
    plate(s, "quad_inset", quad, flip([(72, 0.22, 0.34), (90, 0.27, 0.47), (108, 0.22, 0.34)], sign), "graphite", thigh, lift=0.028, thick=0.006)
    plate(s, "thigh_outer", quad, flip([(-58, 0.22, 0.58), (-10, 0.12, 0.80), (36, 0.28, 0.62)], sign), "red", thigh, lift=0.012, thick=0.012, edge=True)
    plate(s, "thigh_low", quad, flip([(-62, 0.64, 0.84), (-12, 0.84, 0.92), (34, 0.69, 0.87)], sign), "graphite", thigh, lift=0.001)
    plate(s, "thigh_inner", quad, flip([(146, 0.22, 0.70), (185, 0.16, 0.84), (214, 0.30, 0.76)], sign), "graphite", thigh)
    plate(s, "thigh_chip", quad, flip([(-40, 0.30, 0.48), (-8, 0.24, 0.60), (22, 0.34, 0.50)], sign), "graphite", thigh, lift=0.026, thick=0.006)
    plate(s, "thigh_chevron", quad, flip([(52, 0.76, 0.84), (74, 0.82, 0.945), (90, 0.87, 0.965), (108, 0.82, 0.945)], sign), "red", thigh, lift=0.012, thick=0.009, edge=True)
    plate(s, "thigh_rear", quad, flip([(190, 0.42, 0.66), (222, 0.34, 0.76), (250, 0.44, 0.68)], sign), "red", thigh, lift=0.012, thick=0.009)
    plate(s, "ham", quad, flip([(222, 0.20, 0.72), (270, 0.14, 0.86), (298, 0.24, 0.78)], sign), "graphite", thigh)
    s.ball("knee", knee, 0.052, 0.054, 0.052, "under", shin)
    bellows(s, knee + V((0, 0.006, 0.045)), knee + V((0, 0.008, -0.040)), 0.050, shin, 3)
    cap = Form(knee + V((0, 0, 0.085)), knee + V((0, 0, -0.080)), [(0, 0.026, 0.068), (0.38, 0.064, 0.090), (0.75, 0.048, 0.082), (1, 0.018, 0.064)])
    plate(s, "knee_cap", cap, [(36, 0.24, 0.76), (66, 0.08, 0.92), (90, 0.0, 1.0), (114, 0.08, 0.92), (144, 0.24, 0.76)], "red", shin, thick=0.014, edge=True)
    calf = Form(knee, ankle, [(0.10, 0.060, 0.064), (0.28, 0.092, 0.104, -0.016), (0.50, 0.086, 0.096, -0.010), (0.76, 0.060, 0.065), (0.99, 0.074, 0.080)])
    core(s, "shin_core", calf, "graphite", shin, lift=-0.013, lo=0.10)
    plate(s, "shin_upper", calf, [(50, 0.20, 0.42), (70, 0.15, 0.47), (90, 0.19, 0.52), (110, 0.15, 0.47), (130, 0.20, 0.42)], "red", shin, lift=0.006, thick=0.013, edge=True)
    plate(s, "shin_lower", calf, [(54, 0.47, 0.66), (70, 0.525, 0.84), (90, 0.575, 0.76), (110, 0.525, 0.84), (126, 0.47, 0.66)], "red", shin, lift=0.003, thick=0.013, edge=True)
    for th in (66, 114):
        slot(s, "shin_piston", calf.point(th, 0.36, -0.002), calf.point(th, 0.66, -0.002), 0.007, shin, "edge")
    plate(s, "shin_chip", calf, [(74, 0.24, 0.34), (90, 0.27, 0.44), (106, 0.24, 0.34)], "graphite", shin, lift=0.022, thick=0.007)
    for side in (1, -1):
        plate(s, "shin_flank", calf, flip([(24, 0.60, 0.72), (44, 0.56, 0.76), (56, 0.68, 0.74)], side), "red", shin, lift=0.011, thick=0.008)
        bolt(s, calf, 90 - side * 28, 0.24, 0.018, shin)
    for side in (1, -1):
        plate(s, "calf_side", calf, flip([(-62, 0.26, 0.56), (-14, 0.16, 0.70), (42, 0.24, 0.62)], side), "red", shin)
    plate(s, "calf_back", calf, [(226, 0.18, 0.54), (270, 0.14, 0.66), (314, 0.18, 0.54)], "red", shin, lift=0.002)
    plate(s, "ankle_guard", calf, [(a, lo, 0.99) for a, lo in ((0, 0.82), (62, 0.76), (90, 0.88), (118, 0.76), (180, 0.82), (270, 0.72), (360, 0.82))],
          "red", shin, lift=0.003, thick=0.012, edge=True)
    side_th = 90 - sign * 90
    slot(s, "calf_slot", calf.point(side_th - sign * 4, 0.73, 0.001), calf.point(side_th + sign * 26, 0.765, 0.001), 0.0045, shin)
    boot(s, sign, tag)


def boot(s, sign, tag):
    def m(p):
        return V(mirror(p, sign))

    foot = f"foot.{tag}"
    s.loft("boot_heel", m((0.160, 0.012, 0.140)), m((0.162, 0.012, 0.030)), [(0, 0.056, 0.064), (0.35, 0.064, 0.072), (0.70, 0.072, 0.090), (1, 0.062, 0.078)],
           "graphite", foot, seg=16, rows=6, power=3.0)
    s.loft("boot_toe", m((0.162, -0.030, 0.062)), m((0.164, -0.182, 0.048)), [(0, 0.068, 0.048), (0.55, 0.070, 0.037), (0.88, 0.058, 0.028), (1, 0.036, 0.016)],
           "graphite", foot, seg=16, rows=8, power=2.9, grooves=(0.45,))
    top = Form(m((0.162, -0.020, 0.066)), m((0.164, -0.188, 0.051)), [(0, 0.072, 0.052), (0.55, 0.074, 0.041), (1, 0.040, 0.019)], power=3.4)
    plate(s, "toe_cap", top, [(18, 0.52, 0.96), (90, 0.40, 1.02), (162, 0.52, 0.96)], "red", foot, lift=0.003, thick=0.009, edge=True)
    plate(s, "instep", top, [(40, 0.04, 0.36), (90, 0.04, 0.46), (140, 0.04, 0.36)], "red", foot, lift=0.007, thick=0.009)
    s.loft("sole", m((0.163, -0.048, 0.030)), m((0.163, -0.048, 0.004)), [(0, 0.070, 0.138), (1, 0.062, 0.124)], "under", foot, seg=12, rows=3, power=4.0)
    for x in (-1, 1):
        slot(s, "boot_vent", (m((0.162, 0, 0)).x + x * 0.071, 0.000, 0.066), (m((0.162, 0, 0)).x + x * 0.071, 0.050, 0.070), 0.0055, foot)
    s.rod("jet", m((0.162, -0.010, 0.008)), m((0.162, -0.010, -0.006)), 0.044, 0.038, "glow", foot)
    heel = Form(m((0.160, 0.012, 0.142)), m((0.162, 0.012, 0.028)),
                [(0, 0.060, 0.068), (0.35, 0.068, 0.076), (0.70, 0.076, 0.094), (1, 0.066, 0.082)], power=3.0)
    plate(s, "heel_counter", heel, [(206, 0.40, 0.86), (236, 0.12, 0.92), (270, 0.04, 0.80), (304, 0.12, 0.92), (334, 0.40, 0.86)],
          "red", foot, lift=0.006, thick=0.010, edge=True)
    plate(s, "ankle_tongue", heel, [(54, 0.02, 0.20), (74, 0.04, 0.42), (90, 0.08, 0.52), (106, 0.04, 0.42), (126, 0.02, 0.20)],
          "red", foot, lift=0.012, thick=0.010, edge=True)
    for side in (1, -1):
        plate(s, "ankle_side", heel, flip([(-48, 0.06, 0.30), (-12, 0.10, 0.52), (36, 0.04, 0.34)], side), "red", foot,
              lift=0.010, thick=0.009, edge=True)
    plate(s, "toe_tip", top, [(44, 0.80, 0.98), (90, 0.70, 1.04), (136, 0.80, 0.98)], "graphite", foot, lift=0.014, thick=0.006)


# ---------------------------------------------------------------- rig
def build_rig(table):
    data = bpy.data.armatures.new("hero_rig")
    rig = bpy.data.objects.new("hero_rig", data)
    bpy.context.collection.objects.link(rig)
    bpy.context.view_layer.objects.active = rig
    bpy.ops.object.mode_set(mode="EDIT")
    for name, (head, tail, parent) in table.items():
        bone = data.edit_bones.new(name)
        bone.head, bone.tail = head, tail
        if parent:
            bone.parent = data.edit_bones[parent]
    bpy.ops.object.mode_set(mode="OBJECT")
    return rig


def skin(rig, parts):
    """Hard plates ride one bone each (weight 1), so the metal never bends like rubber."""
    bpy.ops.object.select_all(action="DESELECT")
    for obj in parts:
        obj.select_set(True)
    bpy.context.view_layer.objects.active = parts[0]
    bpy.ops.object.join()
    body = bpy.context.view_layer.objects.active
    body.name = "hero_suit"
    body.parent = rig
    body.modifiers.new("rig", "ARMATURE").object = rig
    return body


# ---------------------------------------------------------------- moves
def both(name, d):
    """Same direction for both sides, mirrored."""
    return {f"{name}.L": d, f"{name}.R": (-d[0], d[1], d[2])}


def hand_shape(tag, kind):
    """Digit directions, given as if the arm still hung at rest. sx points into the palm."""
    sx = -1 if tag == "L" else 1
    shapes = {
        "relaxed": {"index_01": (0.16, -0.05, -0.99), "index_02": (0.34, -0.05, -0.94),
                    "fingers_01": (0.24, 0.0, -0.97), "fingers_02": (0.48, 0.0, -0.88)},
        "open": {"thumb_01": (0.0, -0.80, -0.60), "thumb_02": (0.0, -0.66, -0.75),
                 "index_01": (-0.04, -0.16, -0.99), "index_02": (0.0, -0.14, -0.99),
                 "fingers_01": (0.02, 0.10, -0.99), "fingers_02": (0.10, 0.10, -0.99)},
        "pinch": {"thumb_01": (0.42, -0.30, -0.86), "thumb_02": (0.50, 0.22, -0.84),
                  "index_01": (0.46, -0.10, -0.88), "index_02": (0.84, -0.04, -0.54),
                  "fingers_01": (0.62, 0.0, -0.78), "fingers_02": (0.98, 0.0, -0.18)},
    }
    turned = spin(-sx)
    return {f"{k}.{tag}": tuple(turned @ V((v[0] * sx, v[1], v[2]))) for k, v in shapes[kind].items()}


def poses():
    base = {"turn": 0, "hover": 0.0,
            **both("upper_arm", (0.34, 0.02, -0.94)), **both("forearm", (0.20, -0.24, -0.95)),
            **both("hand", (0.10, -0.20, -0.97)),
            "thigh.L": (0.09, -0.02, -1), "shin.L": (0.05, 0.05, -1),
            "thigh.R": (-0.09, -0.13, -0.99), "shin.R": (-0.04, 0.17, -0.98),
            **hand_shape("L", "relaxed"), **hand_shape("R", "relaxed")}
    reach = {**base, "chest": (0, 0.05, 1), "head": (-0.05, 0.16, 0.98),
             "upper_arm.R": (-0.40, -0.70, 0.59), "forearm.R": (-0.12, -0.60, 0.79),
             "hand.R": (-0.02, -0.52, 0.85), **hand_shape("R", "open")}
    pinch = {**reach, **hand_shape("R", "pinch")}
    pull = {**pinch, "chest": (0, 0, 1), "head": (-0.06, -0.06, 1),
            "upper_arm.R": (-0.46, -0.20, -0.86), "forearm.R": (0.22, -0.90, 0.38),
            "hand.R": (0.30, -0.88, 0.36)}
    turn = {**pull, "turn": 55, "head": (0, -0.14, 0.99),
            "upper_arm.L": (0.36, -0.30, -0.88), "forearm.L": (0.10, -0.90, -0.12),
            "hand.L": (0.05, -0.98, -0.15)}
    wind = {**turn, "upper_arm.R": (-0.55, -0.02, -0.83), "forearm.R": (0.42, -0.72, 0.55),
            "hand.R": (0.45, -0.45, 0.77)}
    snap = {**turn, "chest": (0, -0.08, 1), "upper_arm.R": (-0.24, -0.70, -0.67),
            "forearm.R": (0.14, -0.99, 0.04), "hand.R": (0.18, -0.74, -0.65), **hand_shape("R", "open")}
    rest = {**turn, "chest": (0, -0.05, 1), "head": (0, -0.22, 0.98),
            **both("upper_arm", (0.33, -0.34, -0.88)), **both("forearm", (-0.08, -0.98, -0.12)),
            **both("hand", (-0.10, -0.97, -0.22)),
            **hand_shape("L", "relaxed"), **hand_shape("R", "relaxed")}
    breathe = {**base, "hover": 0.045, "chest": (0, 0.028, 1), "head": (0, -0.02, 1),
               **both("upper_arm", (0.38, 0.02, -0.92)), **both("forearm", (0.23, -0.27, -0.93))}
    return {  # clip: [(frame, pose)]. Each clip starts where the one before it ended.
        "idle": [(0, base), (45, breathe), (90, base)],
        "reach": [(0, base), (18, reach)],
        "pinch": [(0, reach), (10, pinch)],
        "pull": [(0, pinch), (20, pull)],
        "turn": [(0, pull), (14, turn)],
        "flick": [(0, turn), (5, wind), (10, snap), (16, snap)],
        "rest": [(0, snap), (18, rest)],
    }


def apply_pose(rig, table, pose):
    """Pose by direction: say where a bone should point and we work out the twisty maths."""
    turned, own = {}, {}
    for name, (head, tail, parent) in table.items():  # parents come first in the table
        bone = rig.data.bones[name]
        stem = name.split(".")[0]
        above = turned.get(parent, Quaternion())
        local = Quaternion()
        if name == "root":
            local = Quaternion((0, 0, 1), math.radians(pose["turn"]))
        elif name in pose:
            want = V(pose[name]).normalized()
            if stem.split("_0")[0] not in FINGERS:  # arm and body aims are in body space
                want = above.inverted() @ want
            elif stem.endswith("_02"):  # a fingertip only adds what its knuckle did not
                want = own.get(parent, Quaternion()).inverted() @ want
            local = (V(tail) - V(head)).normalized().rotation_difference(want)
        own[name] = local
        turned[name] = Quaternion() if name == "root" else above @ local
        frame = bone.matrix_local.to_quaternion()
        pb = rig.pose.bones[name]
        pb.rotation_mode = "QUATERNION"
        pb.rotation_quaternion = frame.inverted() @ local @ frame
        pb.location = (0, pose["hover"], 0) if name == "root" else (0, 0, 0)


def animate(rig, table):
    rig.animation_data_create()
    for clip, keys in poses().items():
        action = bpy.data.actions.new(clip)
        action.use_fake_user = True
        rig.animation_data.action = action
        last = {}
        for frame, pose in keys:
            apply_pose(rig, table, pose)
            for pb in rig.pose.bones:
                if pb.name in last:
                    q = pb.rotation_quaternion.copy()
                    q.make_compatible(last[pb.name])
                    pb.rotation_quaternion = q
                last[pb.name] = pb.rotation_quaternion.copy()
                pb.keyframe_insert("rotation_quaternion", frame=frame)
                if pb.name == "root":
                    pb.keyframe_insert("location", frame=frame)


def show(rig, clip, frame):
    action = bpy.data.actions[clip]
    rig.animation_data.action = action
    rig.animation_data.action_slot = action.slots[0]
    bpy.context.scene.frame_set(frame)
    bpy.context.view_layer.update()


# ---------------------------------------------------------------- stills
def studio():
    scene = bpy.context.scene
    scene.render.engine = "BLENDER_EEVEE"
    scene.render.resolution_x, scene.render.resolution_y = 720, 1000
    scene.render.fps = FPS
    scene.view_settings.view_transform = "Standard"
    if hasattr(scene.eevee, "use_raytracing"):
        scene.eevee.use_raytracing = True
    world = bpy.data.worlds.new("room")
    world.use_nodes = True
    back = world.node_tree.nodes["Background"]
    back.inputs["Color"].default_value = (0.004, 0.006, 0.010, 1)
    scene.world = world
    turntable = bpy.data.objects.new("lights", None)
    scene.collection.objects.link(turntable)
    cool, red, white = (0.66, 0.80, 1.0), (1.0, 0.05, 0.03), (1.0, 1.0, 1.0)
    for name, spot, power, wide, tall, color in (
            ("key", (-1.1, -2.9, 2.9), 175, 0.7, 0.7, cool),
            ("fill", (2.4, -2.6, 0.9), 14, 1.8, 1.8, cool),
            ("rim_red_a", (1.9, 1.3, 1.5), 110, 0.30, 1.6, red),
            ("rim_red_b", (-1.9, 1.3, 1.5), 110, 0.30, 1.6, red),
            ("top", (0.0, 0.9, 3.4), 42, 1.1, 1.1, cool),
            ("strip_a", (-2.2, -1.3, 1.3), 30, 0.06, 2.2, white),
            ("strip_b", (2.3, -0.9, 1.5), 22, 0.06, 2.2, white),
            ("floor_kick", (0.0, -2.0, 0.15), 8, 1.2, 0.2, cool)):
        light = bpy.data.lights.new(name, "AREA")
        light.shape, light.size, light.size_y = "RECTANGLE", wide, tall
        light.energy, light.color = power, color
        obj = bpy.data.objects.new(name, light)
        obj.location = spot
        obj.rotation_euler = (V((0, 0, 1.1)) - V(spot)).to_track_quat("-Z", "Y").to_euler()
        obj.parent = turntable
        scene.collection.objects.link(obj)
    cam = bpy.data.cameras.new("cam")
    cam.lens = 60
    eye = bpy.data.objects.new("cam", cam)
    scene.collection.objects.link(eye)
    scene.camera = eye
    return eye


def repaint(path, change):
    """Load a PNG, run a small numpy edit over its pixels, and save it again."""
    img = bpy.data.images.load(str(path), check_existing=False)
    wide, high = img.size
    px = np.empty(wide * high * 4, dtype=np.float32)
    img.pixels.foreach_get(px)
    px = px.reshape(high, wide, 4)
    px = change(px).astype(np.float32)
    img.pixels.foreach_set(px.ravel())
    img.filepath_raw, img.file_format = str(path), "PNG"
    img.save()
    bpy.data.images.remove(img)


def blur(a, r):
    for axis in (0, 1):
        pad = [(r + 1, r) if k == axis else (0, 0) for k in range(a.ndim)]
        total = np.cumsum(np.pad(a, pad, mode="edge"), axis=axis, dtype=np.float64)
        n = a.shape[axis]
        a = (np.take(total, range(2 * r + 1, 2 * r + 1 + n), axis=axis) - np.take(total, range(n), axis=axis)) / (2 * r + 1)
    return a


def bloom(px):
    """A soft halo around the cyan, and only the cyan. The halo carries its own alpha past the suit edge."""
    r, g, b = px[..., 0], px[..., 1], px[..., 2]
    mask = np.clip((np.minimum(g, b) - r - 0.25) * 2.5, 0, 1)[..., None] * px[..., :3]
    halo = np.clip(blur(blur(mask, 4), 4) * 0.9 + blur(blur(mask, 13), 13) * 1.1, 0, 1)
    solid = px[..., 3:4]
    lit = 1 - (1 - px[..., :3] * solid) * (1 - halo)
    px[..., 3:4] = 1 - (1 - solid) * (1 - halo.max(axis=2, keepdims=True))
    px[..., :3] = np.clip(lit / np.maximum(px[..., 3:4], 1e-4), 0, 1)
    return px


def silhouette(px):
    solid = px[..., 3:4] > 0.5
    px[..., :3] = np.where(solid, 0.0, 1.0)
    px[..., 3] = 1.0
    return px


def stills(rig):
    eye = studio()
    scene = bpy.context.scene
    scene.render.film_transparent = True  # no backdrop: the page behind shows through
    show(rig, "idle", 0)
    RENDERS.mkdir(parents=True, exist_ok=True)
    for name, degrees in (("front", 0), ("three_quarter", -38), ("side", -90), ("silhouette", 0)):
        flat = name == "silhouette"
        bpy.data.objects["lights"].rotation_euler = (0, 0, math.radians(degrees))
        target = V((0, 0, 1.03))
        eye.location = target + Matrix.Rotation(math.radians(degrees), 3, "Z") @ V((0, -4.05, -0.52))
        eye.rotation_euler = (target - eye.location).to_track_quat("-Z", "Y").to_euler()
        path = RENDERS / f"{name}.png"
        scene.render.filepath = str(path)
        bpy.ops.render.render(write_still=True)
        repaint(path, silhouette if flat else bloom)


def say(line):
    sys.stdout.write(f"{line}\n")


def report(rig, body):
    tris = sum(len(p.vertices) - 2 for p in body.data.polygons)
    top = max((body.matrix_world @ v.co).z for v in body.data.vertices)
    say(f"HERO height={top:.3f} heads={top / (2.0 - 1.735):.2f} tris={tris} bones={len(rig.data.bones)}")
    say("HERO clips=" + ",".join(poses()))
    for clip, keys in poses().items():
        show(rig, clip, keys[-1][0])
        hand = rig.pose.bones["hand.R"].tail
        say(f"HERO {clip:6s} right_hand x={hand.x:+.2f} y={hand.y:+.2f} z={hand.z:+.2f}")


# ---------------------------------------------------------------- shipping
def flatten_paint(mats):
    """glTF cannot carry Blender's procedural noise, so ship each paint as its plain values."""
    for mat in mats.values():
        tree = mat.node_tree
        for link in list(tree.links):
            if link.to_node.type == "BSDF_PRINCIPLED" and link.to_socket.name in ("Base Color", "Roughness"):
                tree.links.remove(link)


def export_glb(rig, body, path, **squeeze):
    """Write the suit, its bones and every clip into one .glb. Lights and camera stay home."""
    bpy.ops.object.select_all(action="DESELECT")
    rig.select_set(True)
    body.select_set(True)
    show(rig, "idle", 0)
    path.parent.mkdir(parents=True, exist_ok=True)
    bpy.ops.export_scene.gltf(filepath=str(path), export_format="GLB", use_selection=True,
                              export_apply=False, export_animation_mode="ACTIONS", **squeeze)
    say(f"HERO glb={path.name} bytes={path.stat().st_size}")


def main():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    suit = Suit(build_materials())
    helmet(suit)
    torso(suit)
    waist(suit)
    for sign, tag in ((1, "L"), (-1, "R")):
        arm(suit, sign, tag)
        leg(suit, sign, tag)
    table = bone_table()
    rig = build_rig(table)
    body = skin(rig, suit.parts)
    bpy.context.scene.render.fps = FPS
    animate(rig, table)
    report(rig, body)
    stills(rig)
    flatten_paint(suit.mats)
    export_glb(rig, body, GLB, **SQUEEZE)


main()
