"""Shared helpers for The Attendant build scripts (copied from the Aquarist).

Loaded by at_build.py.

Units: 1 Blender unit = 1 stud, the same as the old StandIn_Roblox.blend.
The character faces -Y. The rig sits at the origin with identity transform.
"""
import bpy
import bmesh
import math
import os
from mathutils import Vector, Matrix
from mathutils.bvhtree import BVHTree

ROOT = globals().get("ROOT") or os.path.dirname(SRC)
NEW_COL = "COL_Attendant"
RIG_NAME = "Attendant_Rig"


# ----------------------------------------------------------------------------- scene

def rig():
    return bpy.data.objects[RIG_NAME]


def bone(name):
    return rig().data.bones[name]


def bhead(name):
    return bone(name).head_local.copy()


def btail(name):
    return bone(name).tail_local.copy()


def bmat(name):
    """Rest matrix of a bone in rig space (x = bone x, y = along bone, z = bone z)."""
    return bone(name).matrix_local.copy()


def get_col(name=NEW_COL, parent=None):
    col = bpy.data.collections.get(name)
    if col is None:
        col = bpy.data.collections.new(name)
        (parent or bpy.context.scene.collection).children.link(col)
    return col


def remove_obj(name):
    ob = bpy.data.objects.get(name)
    if ob is not None:
        me = ob.data if ob.type == "MESH" else None
        bpy.data.objects.remove(ob, do_unlink=True)
        if me is not None and me.users == 0:
            bpy.data.meshes.remove(me)


# ----------------------------------------------------------------------------- mesh building

class MeshBuilder:
    """Collects verts / faces / per-face-corner UVs / material indices, then makes a mesh."""

    def __init__(self):
        self.v = []
        self.f = []
        self.uv = []      # list (per face) of list of (u, v)
        self.mi = []      # material index per face
        self.smooth = []  # per face

    def add_v(self, co):
        self.v.append(tuple(co))
        return len(self.v) - 1

    def add_f(self, idx, uvs=None, mat=0, smooth=True):
        self.f.append(tuple(idx))
        self.uv.append(uvs if uvs is not None else [(0.0, 0.0)] * len(idx))
        self.mi.append(mat)
        self.smooth.append(smooth)

    def grid(self, rows, closed_u=False, uv_rows=None, mat=0, flip=False, smooth=True):
        """rows: list of lists of vertex coords (same length). Faces between consecutive rows.
        uv_rows: matching list of lists of (u, v). Returns 2D index list."""
        ids = [[self.add_v(p) for p in r] for r in rows]
        n = len(rows[0])
        span = n if closed_u else n - 1
        for i in range(len(rows) - 1):
            for j in range(span):
                j2 = (j + 1) % n
                q = [ids[i][j], ids[i][j2], ids[i + 1][j2], ids[i + 1][j]]
                if uv_rows is not None:
                    if closed_u and j2 == 0:
                        u_r = uv_rows[i][j][0] + (uv_rows[i][1][0] - uv_rows[i][0][0])
                        uq = [uv_rows[i][j], (u_r, uv_rows[i][0][1]),
                              (u_r, uv_rows[i + 1][0][1]), uv_rows[i + 1][j]]
                    else:
                        uq = [uv_rows[i][j], uv_rows[i][j2], uv_rows[i + 1][j2], uv_rows[i + 1][j]]
                else:
                    uq = None
                if flip:
                    q = q[::-1]
                    uq = uq[::-1] if uq else None
                self.add_f(q, uq, mat, smooth)
        return ids

    def build(self, name, col=None, mats=None):
        me = bpy.data.meshes.new(name)
        me.from_pydata(self.v, [], self.f)
        me.update()
        if self.uv:
            uvl = me.uv_layers.new(name="UVMap")
            li = 0
            for poly, uvs in zip(me.polygons, self.uv):
                for k, loop_index in enumerate(poly.loop_indices):
                    uvl.data[loop_index].uv = uvs[k]
        for poly, m, s in zip(me.polygons, self.mi, self.smooth):
            poly.material_index = m
            poly.use_smooth = s
        if mats:
            for m in mats:
                me.materials.append(m)
        remove_obj(name)
        ob = bpy.data.objects.new(name, me)
        (col or get_col()).objects.link(ob)
        return ob


def rrect(hw, yb, yt, r, nc=7, ntb=8, ns=6, x0=0.0):
    """Rounded rectangle ring in the XY plane (x = side, y = up), counter-clockwise seen from +Z.
    Starts at bottom centre. Returns list of (x, y) and per-point parameter t in [0,1)."""
    h = (yt - yb)
    r = min(r, hw * 0.999, h * 0.5 * 0.999)
    cy = (yt + yb) * 0.5
    hh = h * 0.5
    pts = []
    # segments: bottom-right half, BR corner, right side, TR corner, top, TL corner, left side, BL corner, bottom-left half
    def lin(a, b, n, include_end=False):
        out = []
        for i in range(n + (1 if include_end else 0)):
            t = i / n
            out.append((a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t))
        return out

    def arc(c, a0, a1, n):
        return [(c[0] + r * math.cos(a0 + (a1 - a0) * i / n), c[1] + r * math.sin(a0 + (a1 - a0) * i / n)) for i in range(n)]

    half_tb = max(1, ntb // 2)
    pts += lin((x0, cy - hh), (x0 + hw - r, cy - hh), half_tb)
    pts += arc((x0 + hw - r, cy - hh + r), -math.pi / 2, 0, nc)
    pts += lin((x0 + hw, cy - hh + r), (x0 + hw, cy + hh - r), ns)
    pts += arc((x0 + hw - r, cy + hh - r), 0, math.pi / 2, nc)
    pts += lin((x0 + hw - r, cy + hh), (x0 - hw + r, cy + hh), ntb)
    pts += arc((x0 - hw + r, cy + hh - r), math.pi / 2, math.pi, nc)
    pts += lin((x0 - hw, cy + hh - r), (x0 - hw, cy - hh + r), ns)
    pts += arc((x0 - hw + r, cy - hh + r), math.pi, 1.5 * math.pi, nc)
    pts += lin((x0 - hw + r, cy - hh), (x0, cy - hh), half_tb)
    return pts


def ring_lengths(pts, closed=True):
    d = [0.0]
    for i in range(1, len(pts)):
        d.append(d[-1] + (Vector(pts[i]) - Vector(pts[i - 1])).length)
    total = d[-1] + ((Vector(pts[0]) - Vector(pts[-1])).length if closed else 0.0)
    return [x / total for x in d], total


def superellipse(a, b, n_pts, p=2.5, start=-math.pi / 2):
    """Closed superellipse ring, x = a cos, y = b sin, exponent p (2 = ellipse, higher = boxier)."""
    out = []
    for i in range(n_pts):
        t = start + 2 * math.pi * i / n_pts
        c, s = math.cos(t), math.sin(t)
        x = a * math.copysign(abs(c) ** (2 / p), c)
        y = b * math.copysign(abs(s) ** (2 / p), s)
        out.append((x, y))
    return out


def tube_along(points, radii, n=12, up=Vector((0, 0, 1)), twist=0.0, flatten=None):
    """Rings around a polyline. radii: per point radius (float) or (rx, ry).
    Returns list of rings (lists of Vector) using parallel-transport frames."""
    pts = [Vector(p) for p in points]
    rings = []
    # initial frame
    t0 = (pts[1] - pts[0]).normalized()
    ref = up if abs(t0.dot(up)) < 0.95 else Vector((1, 0, 0))
    nrm = (ref - t0 * ref.dot(t0)).normalized()
    for i, p in enumerate(pts):
        if i == 0:
            t = (pts[1] - pts[0]).normalized()
        elif i == len(pts) - 1:
            t = (pts[-1] - pts[-2]).normalized()
        else:
            t = (pts[i + 1] - pts[i - 1]).normalized()
        # parallel transport
        nrm = (nrm - t * nrm.dot(t)).normalized()
        bnr = t.cross(nrm).normalized()
        r = radii[i]
        rx, ry = (r, r) if not isinstance(r, (tuple, list)) else r
        ring = []
        for k in range(n):
            a = 2 * math.pi * k / n + twist * i
            ring.append(p + nrm * (math.cos(a) * rx) + bnr * (math.sin(a) * ry))
        rings.append(ring)
    return rings


# ----------------------------------------------------------------------------- materials

def hexcol(h, alpha=1.0):
    h = h.lstrip("#")
    srgb = [int(h[i:i + 2], 16) / 255.0 for i in (0, 2, 4)]
    lin = [c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in srgb]
    return (lin[0], lin[1], lin[2], alpha)


def make_mat(name, color, rough=0.5, metal=0.0, emission=None, emission_strength=0.0,
             coat=0.0, sheen=0.0, subsurface=0.0, bump_noise=0.0, bump_scale=200.0):
    """Principled material. Rebuilt every call so the look stays scripted."""
    m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    out.location = (400, 0)
    b = nt.nodes.new("ShaderNodeBsdfPrincipled")
    b.location = (0, 0)
    b.inputs["Base Color"].default_value = hexcol(color) if isinstance(color, str) else color
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal
    if coat:
        b.inputs["Coat Weight"].default_value = coat
        b.inputs["Coat Roughness"].default_value = 0.08
    if sheen:
        b.inputs["Sheen Weight"].default_value = sheen
        b.inputs["Sheen Roughness"].default_value = 0.4
    if subsurface:
        b.inputs["Subsurface Weight"].default_value = subsurface
        b.inputs["Subsurface Radius"].default_value = (0.04, 0.015, 0.01)
    if emission is not None:
        b.inputs["Emission Color"].default_value = hexcol(emission) if isinstance(emission, str) else emission
        b.inputs["Emission Strength"].default_value = emission_strength
    if bump_noise > 0:
        tc = nt.nodes.new("ShaderNodeTexCoord")
        tc.location = (-800, -200)
        nz = nt.nodes.new("ShaderNodeTexNoise")
        nz.location = (-600, -200)
        nz.inputs["Scale"].default_value = bump_scale
        nz.inputs["Detail"].default_value = 4.0
        bp = nt.nodes.new("ShaderNodeBump")
        bp.location = (-250, -200)
        bp.inputs["Strength"].default_value = bump_noise
        bp.inputs["Distance"].default_value = 0.002
        nt.links.new(tc.outputs["Object"], nz.inputs["Vector"])
        nt.links.new(nz.outputs["Fac"], bp.inputs["Height"])
        nt.links.new(bp.outputs["Normal"], b.inputs["Normal"])
    nt.links.new(b.outputs["BSDF"], out.inputs["Surface"])
    return m


# ----------------------------------------------------------------------------- object utilities

def to_rig_space(ob, M):
    """Bake matrix M (e.g. a bone rest matrix) into the mesh so the object sits at identity."""
    ob.data.transform(M)
    ob.matrix_world = Matrix.Identity(4)


def shade(ob, angle=35.0):
    me = ob.data
    for p in me.polygons:
        p.use_smooth = True
    try:
        me.set_sharp_from_angle(angle=math.radians(angle))
    except Exception:
        pass


def join(objs, name):
    """Join objects into the first one and rename it."""
    objs = [o for o in objs if o is not None]
    ctx = bpy.context
    for o in ctx.view_layer.objects:
        o.select_set(False)
    for o in objs:
        o.select_set(True)
    ctx.view_layer.objects.active = objs[0]
    bpy.ops.object.join()
    ob = ctx.view_layer.objects.active
    remove_obj(name) if (bpy.data.objects.get(name) and bpy.data.objects.get(name) != ob) else None
    ob.name = name
    ob.data.name = name
    return ob


def apply_mods(ob):
    ctx = bpy.context
    for o in ctx.view_layer.objects:
        o.select_set(False)
    ob.select_set(True)
    ctx.view_layer.objects.active = ob
    for m in list(ob.modifiers):
        bpy.ops.object.modifier_apply(modifier=m.name)


def tri_count(ob):
    return sum(len(p.vertices) - 2 for p in ob.data.polygons)


def bvh_of(ob):
    dg = bpy.context.evaluated_depsgraph_get()
    return BVHTree.FromObject(ob, dg)


def fix_normals_outward(ob, flat_up=Vector((0, 0, 1)), small=0):
    """Per connected island: make faces point away from the island's centre.
    Flat islands (laces, badges) are made to face `flat_up`."""
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    bm.faces.ensure_lookup_table()
    seen = set()
    flipped = 0
    for f0 in bm.faces:
        if f0.index in seen:
            continue
        island, stack = [], [f0]
        seen.add(f0.index)
        while stack:
            f = stack.pop()
            island.append(f)
            for e in f.edges:
                for g in e.link_faces:
                    if g.index not in seen:
                        seen.add(g.index)
                        stack.append(g)
        bmesh.ops.recalc_face_normals(bm, faces=island)
        cen = sum((f.calc_center_median() * f.calc_area() for f in island), Vector()) / max(1e-12, sum(f.calc_area() for f in island))
        score = sum(f.normal.dot(f.calc_center_median() - cen) * f.calc_area() for f in island)
        span = max((f.calc_center_median() - cen).length for f in island)
        if span < 1e-9 or abs(score) < 1e-7 or len(island) < small:
            score = sum(f.normal.dot(flat_up) * f.calc_area() for f in island)
        if score < 0:
            bmesh.ops.reverse_faces(bm, faces=island)
            flipped += 1
    bm.to_mesh(ob.data)
    bm.free()
    return flipped


def tag_part(ob, value, attr="part_id"):
    """Integer per-vertex tag so pieces can be told apart after joining."""
    me = ob.data
    a = me.attributes.get(attr) or me.attributes.new(attr, "INT", "POINT")
    vals = [value] * len(me.vertices)
    a.data.foreach_set("value", vals)
