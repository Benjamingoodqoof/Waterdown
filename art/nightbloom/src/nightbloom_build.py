#!/usr/bin/env python3
"""Builds Nightbloom, the floor 3 monster: a tall shadow figure that a houseplant has grown
through. Where its head should be, a moonflower has bloomed on a curved stem, and the flower
has a single eye in its throat. Glossy leaves burst out of its collar like a ruff, and vines
grow out of the shadow there and wind down its body and limbs.

- Body: one smooth, matte black shape (no muscles, no anatomy), slender and a little too
  long, with sloped shoulders and long thin fingers. It's modelled as a signed distance field
  (blended capsules and ellipsoids), meshed with marching cubes, then decimated.
- Flower: a moonflower (Ipomoea alba, the one that blooms at night): a wide, shallow white
  dish with five green bands, the panels between them sagging back a little, and a funnel
  behind it into the calyx and the stem. The eye sits in its throat behind a maroon lip.
- Plants: the vines, leaves, little white flowers and tendrils, placed by hand: a dense ruff at
  the collar, thinning out down the vines, leaves growing smaller and younger toward the tips.

It reuses the original model's textures (the atlas, laid out the same way), material names,
object names (except the eye, see below) and rig: the same 57 bones with the same names and
hierarchy, moved to fit the new body. The eye's mesh is called Eyeball, not Eye: Roblox
matches animation tracks to parts and bones by name, and a mesh named like the Eye bone would
take its track.

Usage: python3 nightbloom_build.py OUT_BLEND
Needs scikit-image (for marching cubes) besides bpy.
"""
import math
import os
import random
import sys

import bpy  # noqa: I001  (bpy before mathutils)
import bmesh
import numpy as np
from mathutils import Vector
from skimage.measure import marching_cubes

HERE = os.path.dirname(os.path.abspath(__file__))
TEX = os.path.normpath(os.path.join(HERE, "..", "textures"))
RIG = "Nightbloom_Rig"
SIDES = (("Left", 1.0), ("Right", -1.0))
FINGERS = ("Index", "Middle", "Ring", "Pinky")


def V(*a):
    return Vector(a)


def mx(p, sx):
    """A left-side point or direction, on the side sx (1 left, -1 right)."""
    return Vector((p[0] * sx, p[1], p[2]))


def smoothstep(e0, e1, x):
    t = np.clip((np.asarray(x, dtype=float) - e0) / (e1 - e0), 0.0, 1.0)
    return t * t * (3 - 2 * t)


# ================================================================ signed distance fields
def smin(a, b, k):
    if k <= 0:
        return np.minimum(a, b)
    h = np.maximum(k - np.abs(a - b), 0.0) / k
    return np.minimum(a, b) - h * h * k * 0.25


class Prim:
    """A primitive: its bone (a name, or a function of the points giving weight dicts) and how
    far its influence reaches past the nearest primitive (band) when skinning."""

    def weights(self, P):
        if callable(self.bone):
            return self.bone(P)
        return [{self.bone: 1.0}] * len(P)

    def prims(self):
        return [self]


class Cone(Prim):
    """A round cone: a capsule from a (radius ra) to b (radius rb)."""

    def __init__(self, a, b, ra, rb, bone, band=0.1):
        self.a, self.b = np.array(a, float), np.array(b, float)
        self.ra, self.rb, self.bone, self.band = ra, rb, bone, band
        r = max(ra, rb)
        self.box = (np.minimum(self.a, self.b) - r, np.maximum(self.a, self.b) + r)

    def dist(self, P):
        ba = self.b - self.a
        l2 = ba @ ba
        rr = self.ra - self.rb
        a2 = l2 - rr * rr
        il2 = 1.0 / l2
        pa = P - self.a
        y = pa @ ba
        z = y - l2
        x2 = ((pa * l2 - y[:, None] * ba) ** 2).sum(1)
        y2, z2 = y * y * l2, z * z * l2
        k = np.sign(rr) * rr * rr * x2
        d = (np.sqrt(np.maximum(x2 * a2 * il2, 0.0)) + y * rr) * il2 - self.ra
        d = np.where(np.sign(y) * a2 * y2 < k, np.sqrt(x2 + y2) * il2 - self.ra, d)
        return np.where(np.sign(z) * a2 * z2 > k, np.sqrt(x2 + z2) * il2 - self.rb, d)


class Ellipsoid(Prim):
    def __init__(self, c, r, bone, band=0.14, axes=None):
        self.c, self.r = np.array(c, float), np.array(r, float)
        self.R = np.eye(3) if axes is None else np.array([list(v) for v in axes], float).T
        ext = np.abs(self.R) @ self.r
        self.box = (self.c - ext, self.c + ext)
        self.bone, self.band = bone, band

    def dist(self, P):
        q = (P - self.c) @ self.R
        k0 = np.linalg.norm(q / self.r, axis=1)
        k1 = np.linalg.norm(q / (self.r * self.r), axis=1)
        return k0 * (k0 - 1.0) / np.maximum(k1, 1e-9)


class Union:
    """A smooth union (blend radius k) of primitives and other unions."""

    def __init__(self, k, items):
        self.k, self.items = k, items
        self.box = (np.min([i.box[0] for i in items], 0), np.max([i.box[1] for i in items], 0))

    def dist(self, P):
        lo, hi = P.min(0) - 0.4, P.max(0) + 0.4
        d = None
        for it in self.items:
            if np.any(it.box[0] > hi) or np.any(it.box[1] < lo):
                continue  # too far to matter here
            di = it.dist(P)
            d = di if d is None else smin(d, di, self.k)
        return np.full(len(P), 10.0) if d is None else d

    def prims(self):
        return [p for it in self.items for p in it.prims()]


def prim_weights(prims, P):
    """Skin weights from the primitives nearest each point: every primitive within its band of
    the nearest one shares in, fading with distance."""
    P = np.atleast_2d(np.asarray(P, float))
    D = np.stack([p.dist(P) for p in prims], 1)
    bands = np.array([p.band for p in prims])
    W = np.clip(1.0 - (D - D.min(1, keepdims=True)) / bands, 0.0, 1.0) ** 2
    out = [dict() for _ in range(len(P))]
    for j, p in enumerate(prims):
        idx = np.nonzero(W[:, j] > 1e-4)[0]
        if not len(idx):
            continue
        for ii, bw in zip(idx, p.weights(P[idx])):
            for b, w in bw.items():
                out[ii][b] = out[ii].get(b, 0.0) + W[ii, j] * w
    for o in out:
        s = sum(o.values())
        for b in list(o):
            o[b] /= s
            if o[b] < 0.02:
                del o[b]
        s = sum(o.values())
        for b in o:
            o[b] /= s
    return out


# ================================================================ the body
# joints of the left side (+X); the right side mirrors them. Front is -Y, the pelvis at the origin
J = dict(
    shoulder=V(0.74, 0.05, 2.08), elbow=V(0.9, 0.12, 0.84), wrist=V(0.97, 0.0, -0.4),
    hip=V(0.29, 0.0, -0.18), knee=V(0.31, -0.07, -1.86), ankle=V(0.32, 0.06, -3.32),
    heel=V(0.32, 0.1, -3.48), toe=V(0.34, -0.48, -3.53),
)
NECK_TOP = V(0, 0.02, 2.34)  # where the stem leaves the shadow


def torso_split(P):
    t = smoothstep(0.3, 1.05, P[:, 2])
    return [{"LowerTorso": 1 - ti, "UpperTorso": ti} for ti in t]


def neck_split(P):
    t = smoothstep(2.12, 2.45, P[:, 2])
    return [{"UpperTorso": 1 - ti, "Neck": ti} for ti in t]


def rot_x(deg):
    c, s = math.cos(math.radians(deg)), math.sin(math.radians(deg))
    return (V(1, 0, 0), V(0, c, -s), V(0, s, c))  # tips +Z toward -Y (forward) for deg > 0


def body_sdf():
    """The shadow: a slender, smooth figure with sloped shoulders and a slight hunch."""
    torso = Union(0.3, [
        Ellipsoid((0, 0.02, -0.06), (0.43, 0.29, 0.34), torso_split),
        Ellipsoid((0, 0.03, 0.6), (0.37, 0.26, 0.52), torso_split),
        Ellipsoid((0, 0.05, 1.5), (0.58, 0.34, 0.64), "UpperTorso", axes=rot_x(8)),
        Ellipsoid((0, 0.15, 1.88), (0.52, 0.28, 0.45), "UpperTorso"),
    ])
    shoulders = Union(0.16, [torso] + [Cone(mx(V(0.16, 0.08, 2.2), sx), mx(V(0.68, 0.06, 2.1), sx), 0.19, 0.165,
                                            "UpperTorso", band=0.12) for _, sx in SIDES])
    upper = Union(0.18, [shoulders, Cone((0, 0.07, 2.0), (0, 0.02, 2.42), 0.28, 0.12, neck_split, band=0.12)])
    arms, legs = [], []
    for side, sx in SIDES:
        j = {k: mx(v, sx) for k, v in J.items()}
        arms.append(Union(0.03, [
            Cone(j["shoulder"], j["elbow"], 0.165, 0.1, f"{side}UpperArm", band=0.1),
            Cone(j["elbow"], j["wrist"], 0.1, 0.064, f"{side}LowerArm", band=0.1)]))
        shin = Union(0.15, [Cone(j["knee"], j["ankle"], 0.135, 0.074, f"{side}LowerLeg", band=0.1),
                            Ellipsoid(mx(V(0.315, 0.02, -2.33), sx), (0.12, 0.13, 0.46), f"{side}LowerLeg")])
        foot = Union(0.08, [Cone(j["ankle"], j["heel"], 0.074, 0.082, f"{side}Foot", band=0.08),
                            Ellipsoid(mx(V(0.33, -0.17, -3.515), sx), (0.1, 0.33, 0.075), f"{side}Foot", band=0.08)])
        legs.append(Union(0.05, [Union(0.04, [Cone(j["hip"], j["knee"], 0.25, 0.135, f"{side}UpperLeg", band=0.12),
                                              shin]), foot]))
    return Union(0.1, [Union(0.07, [upper] + arms)] + legs)


def hand_layout(sx):
    """One hand in rest: hanging, palm to the thigh, thumb forward, fingers a little curled."""
    W = mx(J["wrist"], sx)
    d = mx(V(0.02, -0.05, -1), sx).normalized()
    n = mx(V(-1, 0, 0), sx)
    n = (n - d * n.dot(d)).normalized()  # palm normal, toward the body
    a = V(0, -1, 0)
    a = (a - d * a.dot(d) - n * a.dot(n)).normalized()  # across the knuckles, toward the thumb
    kn = W + d * 0.34
    out = {"wrist": W, "knuckles": kn, "d": d, "n": n, "a": a, "fingers": {}}
    spec = {  # across the knuckles, knuckle set back, splay, segment lengths, base radius
        "Index": (0.068, 0.0, 0.07, (0.2, 0.14, 0.11), 0.033),
        "Middle": (0.022, -0.005, 0.0, (0.22, 0.155, 0.12), 0.034),
        "Ring": (-0.024, 0.0, -0.06, (0.205, 0.145, 0.11), 0.032),
        "Pinky": (-0.066, 0.03, -0.13, (0.165, 0.115, 0.095), 0.028),
        "Thumb": None,
    }
    for fn, s in spec.items():
        if s is None:
            base = W + d * 0.13 + a * 0.065 + n * 0.02
            f = (d * 0.93 + a * 0.3 + n * 0.2).normalized()
            lengths, r0, curls = (0.13, 0.1, 0.085), 0.038, (0, 12, 10)
        else:
            off, back, splay, lengths, r0 = s
            base = kn + a * off - d * back
            f = (d + a * splay).normalized()
            curls = (9, 14, 10)
        pts, p = [base], base
        for L, c in zip(lengths, curls):
            np_ = (n - f * n.dot(f)).normalized()
            cr = math.radians(c)
            f = (f * math.cos(cr) + np_ * math.sin(cr)).normalized()
            p = p + f * L
            pts.append(p)
        out["fingers"][fn] = (pts, [r0, r0 * 0.88, r0 * 0.77, r0 * 0.6])
    return out


def hand_sdf(side, sx):
    h = hand_layout(sx)
    W, d, n, a = h["wrist"], h["d"], h["n"], h["a"]
    palm = Union(0.05, [
        Cone(W - d * 0.2, W, 0.052, 0.054, f"{side}LowerArm", band=0.05),
        Cone(W, W + d * 0.08, 0.054, 0.05, f"{side}Hand", band=0.05),
        Ellipsoid(W + d * 0.2 - n * 0.005, (0.105, 0.042, 0.2), f"{side}Hand", band=0.03, axes=(a, n, d)),
        Ellipsoid(W + d * 0.15 + a * 0.06 + n * 0.022, (0.05, 0.035, 0.09), f"{side}Hand", band=0.03, axes=(a, n, d)),
    ])
    fingers = []
    for fn, (pts, radii) in h["fingers"].items():
        band = 0.02 if fn == "Thumb" else 0.012
        fingers.append(Union(0.006, [Cone(pts[i], pts[i + 1], radii[i], radii[i + 1], f"{side}{fn}{i + 1}", band=band)
                                     for i in range(3)]))
    return Union(0.025, [palm] + fingers)


def polygonize(sdf, lo, hi, h, name, symmetric=False):
    """Meshes the surface of an SDF with marching cubes, on a grid of about h spacing."""
    lo, hi = np.array(lo, float), np.array(hi, float)
    if symmetric:
        lo[0], hi[0] = -max(-lo[0], hi[0]), max(-lo[0], hi[0])
    n = np.maximum(np.round((hi - lo) / h).astype(int) + 1, 2)
    sp = (hi - lo) / (n - 1)
    xs, ys, zs = (lo[i] + sp[i] * np.arange(n[i]) for i in range(3))
    vol = np.empty(tuple(n), np.float32)
    step = max(1, int(3e5 // (n[0] * n[1])))
    for k0 in range(0, n[2], step):
        X, Y, Z = np.meshgrid(xs, ys, zs[k0:k0 + step], indexing="ij")
        P = np.stack([X, Y, Z], -1).reshape(-1, 3)
        vol[:, :, k0:k0 + X.shape[2]] = sdf.dist(P).reshape(X.shape)
    verts, faces, _, _ = marching_cubes(vol, 0.0, spacing=tuple(sp))
    verts = verts + lo
    me = bpy.data.meshes.new(name)
    me.from_pydata(verts.tolist(), [], faces.tolist())
    bm = bmesh.new()
    bm.from_mesh(me)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5)
    bmesh.ops.dissolve_degenerate(bm, dist=1e-5, edges=bm.edges)
    bmesh.ops.triangulate(bm, faces=bm.faces)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    if bm.calc_volume(signed=True) < 0:
        bmesh.ops.reverse_faces(bm, faces=bm.faces)
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    return ob


def decimate(ob, target_tris, symmetric=False):
    tris = sum(len(p.vertices) - 2 for p in ob.data.polygons)
    m = ob.modifiers.new("Decimate", "DECIMATE")
    m.ratio = min(1.0, target_tris / tris)
    m.use_symmetry, m.symmetry_axis = symmetric, "X"
    dg = bpy.context.evaluated_depsgraph_get()
    me = bpy.data.meshes.new_from_object(ob.evaluated_get(dg))
    ob.modifiers.remove(m)
    old = ob.data
    ob.data = me
    bpy.data.meshes.remove(old)


def merged(name, parts):
    """One object from several, keeping their vertex order (part after part)."""
    co, faces = [], []
    for ob in parts:
        off = len(co)
        co.extend(tuple(ob.matrix_world @ v.co) for v in ob.data.vertices)
        faces.extend(tuple(off + i for i in p.vertices) for p in ob.data.polygons)
    me = bpy.data.meshes.new(name)
    me.from_pydata(co, [], faces)
    me.shade_smooth()
    for ob in parts:
        bpy.data.objects.remove(ob)
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    return ob


# ================================================================ surface helpers (for the plants)
SDF = None  # the whole shadow, hands included: set in main()


def sdf_at(P, sdf=None):
    return (sdf or SDF).dist(np.atleast_2d(np.asarray(P, float)))


def grad(P, e=0.003, sdf=None):
    P = np.atleast_2d(np.asarray(P, float))
    g = np.zeros_like(P)
    for i in range(3):
        dv = np.zeros(3)
        dv[i] = e
        g[:, i] = sdf_at(P + dv, sdf) - sdf_at(P - dv, sdf)
    return g / np.maximum(np.linalg.norm(g, axis=1, keepdims=True), 1e-9)


def project(P, lift):
    """Moves points onto the shadow's surface, lifted off it by lift."""
    P = np.array(P, float)
    lift = np.broadcast_to(np.asarray(lift, float), (len(P),))
    for _ in range(6):
        P = P - grad(P) * (sdf_at(P) - lift)[:, None]
    return P


def push_out(P, clearance):
    """Pushes points that are inside, or too close to, the surface out to clearance."""
    P = np.array(P, float)
    for _ in range(3):
        d = sdf_at(P)
        bad = d < clearance
        if not bad.any():
            break
        P[bad] += grad(P[bad]) * (clearance - d[bad])[:, None]
    return P


# ================================================================ mesh builder
class MB:
    """Vertices with skin weights, faces with UVs."""

    def __init__(self, name):
        self.name, self.co, self.w, self.faces, self.uvs = name, [], [], [], []

    def v(self, co, w):
        self.co.append(Vector(co))
        self.w.append(w)
        return len(self.co) - 1

    def f(self, ids, uvs):
        self.faces.append(tuple(ids))
        self.uvs.append(tuple(uvs))

    def build(self, mat):
        me = bpy.data.meshes.new(self.name)
        me.from_pydata([tuple(c) for c in self.co], [], self.faces)
        uvl = me.uv_layers.new(name="UVMap")
        for poly, uvs in zip(me.polygons, self.uvs):
            for li, uv in zip(poly.loop_indices, uvs):
                uvl.data[li].uv = uv
        me.materials.append(mat)
        me.validate()
        me.shade_smooth()
        ob = bpy.data.objects.new(self.name, me)
        bpy.context.scene.collection.objects.link(ob)
        return ob


# atlas tiles (the original's layout): two leaf tiles (dark, lime), stem stripes, a white blossom
# with a yellow centre, a sepal with a midrib, and the moonflower
UV_STEM = (0.006, 0.244, 0.258, 0.49)
UV_BLOSSOM = (0.125, 0.125)
UV_SEPAL = (0.375, 0.008, 0.242)
UV_FLOWER = (0.75, 0.25)


def frame(fwd, up_hint):
    y = fwd.normalized()
    z = (up_hint - y * up_hint.dot(y))
    if z.length < 1e-6:
        z = V(0, 0, 1) - y * y.z
    z.normalize()
    return y.cross(z), y, z  # x across, y along, z out of the face


def two_sided(mb, rows, uvs, weights, normal_offset, uv_fn=None):
    """Front and back faces of a thin sheet given as rows of points (a row may be one point)."""
    for sign, flip in ((0.0, False), (-1.0, True)):
        ids = [[mb.v(p + normal_offset * sign, w) for p, w in zip(row, wrow)] for row, wrow in zip(rows, weights)]
        for i in range(len(rows) - 1):
            a, b = ids[i], ids[i + 1]
            ua, ub = uvs[i], uvs[i + 1]
            if len(b) == 1:
                for k in range(len(a) - 1):
                    f, u = [a[k], a[k + 1], b[0]], [ua[k], ua[k + 1], ub[0]]
                    mb.f(f[::-1] if flip else f, u[::-1] if flip else u)
                continue
            for k in range(len(a) - 1):
                f, u = [a[k], a[k + 1], b[k + 1], b[k]], [ua[k], ua[k + 1], ub[k + 1], ub[k]]
                mb.f(f[::-1] if flip else f, u[::-1] if flip else u)


def leaf_shape(t):
    """Half-width of a heart-shaped leaf along its length (0 base, 1 tip), 1 at the widest."""
    return (t ** 0.45) * ((1 - t) ** 0.9) / 0.4235


def leaf(mb, base, along, out, length, w, lime, seed, width=0.34, fold=0.16, arch=0.2, clearance=0.012):
    """A glossy heart-shaped leaf: folded along its midrib, arching over, the tip drooping."""
    r = random.Random(seed)
    x_ax, y_ax, z_ax = frame(along, out)
    tw = math.radians(r.uniform(-14, 14))
    W = width * length
    uc = 0.75 if lime else 0.25
    rows, uvs, ny = [], [], 7
    for i in range(ny):
        t = 0.04 + 0.96 * i / (ny - 1)
        xs = (0.0,) if i == ny - 1 else (-1, -0.5, 0, 0.5, 1)
        row, urow = [], []
        hw = leaf_shape(min(t, 0.999)) * W
        c, s = math.cos(tw * t), math.sin(tw * t)
        xa, za = x_ax * c + z_ax * s, z_ax * c - x_ax * s
        for xi in xs:
            x = xi * hw
            z = fold * abs(x) - arch * length * t * t + 0.012 * length * math.sin(9 * t + seed) * abs(xi)
            row.append(base + y_ax * (t * length) + xa * x + za * z)
            urow.append((uc + 0.23 * xi * leaf_shape(min(t, 0.999)), 0.515 + 0.475 * t))
        rows.append(row)
        uvs.append(urow)
    flat = push_out(np.array([tuple(p) for row in rows for p in row]), clearance)
    k = 0
    for row in rows:
        for j in range(len(row)):
            row[j] = Vector(flat[k])
            k += 1
    two_sided(mb, rows, uvs, [[w] * len(row) for row in rows], z_ax * 0.006)


def petiole(mb, a, b, radius, w):
    """A leaf stalk: a thin three-sided tube."""
    ax = (b - a).normalized()
    u = ax.orthogonal().normalized()
    v = ax.cross(u)
    rings = []
    for p, rad in ((a, radius), (b, radius * 0.8)):
        rings.append([mb.v(p + (u * math.cos(k * 2.094) + v * math.sin(k * 2.094)) * rad, w) for k in range(3)])
    u0, u1, v0, v1 = UV_STEM
    for k in range(3):
        k2 = (k + 1) % 3
        mb.f([rings[0][k], rings[0][k2], rings[1][k2], rings[1][k]],
             [(u0 + (u1 - u0) * k / 3, v0), (u0 + (u1 - u0) * (k + 1) / 3, v0),
              (u0 + (u1 - u0) * (k + 1) / 3, v1), (u0 + (u1 - u0) * k / 3, v1)])


def blossom(mb, centre, out, radius, w, seed):
    """A little white star flower (the atlas's blossom tile), slightly cupped."""
    r = random.Random(seed)
    z_ax = out.normalized()
    x_ax = z_ax.orthogonal().normalized()
    y_ax = z_ax.cross(x_ax)
    rot = r.uniform(0, math.tau)
    n = 25
    ring_o, ring_i, uo, ui = [], [], [], []
    for k in range(n):
        ph = rot + math.tau * k / n
        rho = radius * (0.5 + 0.5 * abs(math.cos(2.5 * (ph - rot))) ** 1.4)
        d = x_ax * math.cos(ph) + y_ax * math.sin(ph)
        ring_o.append(centre + d * rho + z_ax * (0.25 * rho))
        ring_i.append(centre + d * (0.35 * rho) + z_ax * (0.05 * radius))
        uo.append((UV_BLOSSOM[0] + 0.1 * rho / radius * math.cos(ph), UV_BLOSSOM[1] + 0.1 * rho / radius * math.sin(ph)))
        ui.append((UV_BLOSSOM[0] + 0.035 * rho / radius * math.cos(ph), UV_BLOSSOM[1] + 0.035 * rho / radius * math.sin(ph)))
    c = centre + z_ax * (0.12 * radius)
    rows = [[c], ring_i + ring_i[:1], ring_o + ring_o[:1]]
    uvs = [[UV_BLOSSOM], ui + ui[:1], uo + uo[:1]]
    for sign, flip in ((0.0, False), (-1.0, True)):
        off = z_ax * 0.004 * sign
        ids = [[mb.v(p + off, w) for p in row] for row in rows]
        for k in range(n):
            f, u = [ids[0][0], ids[1][k], ids[1][k + 1]], [uvs[0][0], uvs[1][k], uvs[1][k + 1]]
            mb.f(f[::-1] if flip else f, u[::-1] if flip else u)
            f = [ids[1][k], ids[2][k], ids[2][k + 1], ids[1][k + 1]]
            u = [uvs[1][k], uvs[2][k], uvs[2][k + 1], uvs[1][k + 1]]
            mb.f(f[::-1] if flip else f, u[::-1] if flip else u)


def tube(mb, path, radii, weights, sides=6, uv=UV_STEM):
    """A tube along a path (rings of `sides` verts), with parallel-transported frames."""
    path = [Vector(p) for p in path]
    tans = []
    for i in range(len(path)):
        a, b = path[max(i - 1, 0)], path[min(i + 1, len(path) - 1)]
        tans.append((b - a).normalized())
    u = tans[0].orthogonal().normalized()
    rings = []
    u0, u1, v0, v1 = uv
    for i, (p, t) in enumerate(zip(path, tans)):
        u = (u - t * u.dot(t)).normalized()
        v = t.cross(u)
        rings.append([mb.v(p + (u * math.cos(math.tau * k / sides) + v * math.sin(math.tau * k / sides)) * radii[i],
                           weights[i]) for k in range(sides)])
    n = len(path)
    for i in range(n - 1):
        va, vb = v0 + (v1 - v0) * i / (n - 1), v0 + (v1 - v0) * (i + 1) / (n - 1)
        for k in range(sides):
            k2 = (k + 1) % sides
            ua, ub = u0 + (u1 - u0) * k / sides, u0 + (u1 - u0) * (k + 1) / sides
            mb.f([rings[i][k], rings[i][k2], rings[i + 1][k2], rings[i + 1][k]], [(ua, va), (ub, va), (ub, vb), (ua, vb)])
    # close the tip with a fan
    tip = mb.v(path[-1] + tans[-1] * radii[-1], weights[-1])
    for k in range(sides):
        k2 = (k + 1) % sides
        mb.f([rings[-1][k], rings[-1][k2], tip], [(u0, v1), (u1, v1), ((u0 + u1) / 2, v1)])


def catmull(pts, per=12):
    pts = [Vector(p) for p in pts]
    pts = [pts[0] * 2 - pts[1]] + pts + [pts[-1] * 2 - pts[-2]]
    out = []
    for i in range(1, len(pts) - 2):
        p0, p1, p2, p3 = pts[i - 1:i + 3]
        for k in range(per):
            t = k / per
            out.append(0.5 * (2 * p1 + (p2 - p0) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t * t
                              + (3 * p1 - p0 - 3 * p2 + p3) * t * t * t))
    out.append(pts[-2])
    return out


def resample(pts, step):
    pts = [Vector(p) for p in pts]
    acc = [0.0]
    for a, b in zip(pts, pts[1:]):
        acc.append(acc[-1] + (b - a).length)
    n = max(2, int(acc[-1] / step) + 1)
    out, j = [], 0
    for i in range(n):
        s = acc[-1] * i / (n - 1)
        while j < len(acc) - 2 and acc[j + 1] < s:
            j += 1
        t = (s - acc[j]) / max(acc[j + 1] - acc[j], 1e-9)
        out.append(pts[j].lerp(pts[j + 1], min(max(t, 0.0), 1.0)))
    return out, acc[-1]


def helix(a, b, turns, prev, r=0.3, n=None):
    """Guide points winding round the axis a→b, starting on the side where prev is."""
    a, b, prev = Vector(a), Vector(b), Vector(prev)
    ax = (b - a).normalized()
    ref = prev - a
    ref = (ref - ax * ref.dot(ax)).normalized()
    side = ax.cross(ref)
    n = n or max(4, int(abs(turns) * 9) + 2)
    out = []
    for i in range(1, n + 1):
        t = i / n
        ph = math.tau * turns * t
        out.append(a + (b - a) * t + (ref * math.cos(ph) + side * math.sin(ph)) * r)
    return out


# ================================================================ the flower
NOD = math.radians(10)  # it nods forward a little, to look down at you
F_FWD = V(0, -math.cos(NOD), -math.sin(NOD))
F_UP = V(0, -math.sin(NOD), math.cos(NOD))
F_RIGHT = V(1, 0, 0)  # the viewer's right, facing it
F_C = V(0, -0.36, 3.32)  # the centre of the face (the eye's lip)
R0 = 0.9  # the face's radius to the tips of the petals
LIP = 0.3
EYE_R, EYE_D, EYE_DEPTH = 0.33, 0.24, 0.14  # the eye: radius across, radius front to back, centre
BAND0 = math.radians(90)  # band (and Petal bone) angles: 90 + 72k, as in the texture
CALYX_DEPTH = 0.51


def band_delta(th):
    d = (th - BAND0) % (math.tau / 5)
    return d - math.tau / 5 if d > math.pi / 5 else d


def outline(th):
    """Five rounded petals, each with a band down its middle, notched apart between them."""
    c = math.cos(2.5 * band_delta(th))
    return R0 * (0.7 + 0.3 * c ** 1.2)


BEND0, BEND_MAX = 0.2, math.radians(70)  # behind the face the flower's axis bends down into the stem


def bend(depth):
    t = min(1.0, max(0.0, (depth - BEND0) / (CALYX_DEPTH + 0.05 - BEND0)))
    return BEND_MAX * t * t


def axis_dir(depth):
    """The direction of the flower's axis at a depth behind the face (pointing back)."""
    phi = bend(depth)
    return -F_FWD * math.cos(phi) - F_UP * math.sin(phi)


def axis_at(depth):
    """The centre of the flower's cross-section at a depth, and its 'up' direction: straight
    back through the face, then bending down behind it, so the stem rises into it like a neck."""
    phi = bend(depth)
    up = F_UP * math.cos(phi) - F_FWD * math.sin(phi)
    if depth <= BEND0:
        return F_C - F_FWD * depth, up
    c, n = F_C - F_FWD * BEND0, 16
    ds = (depth - BEND0) / n
    for i in range(n):
        c = c + axis_dir(BEND0 + (i + 0.5) * ds) * ds
    return c, up


def fpoint(r, th, depth):
    c, up = axis_at(depth)
    return c + F_RIGHT * (r * math.cos(th)) + up * (r * math.sin(th))


# rows of the corolla from the throat (behind the eye) out over the face, round the rim, back
# over the underside and down the funnel into the calyx: (radius, relative to the outline?,
# depth behind the face, uv radius or None to map it from the radius). A relative row's radius
# goes from just outside the lip (0) to the petal's outline (1).
# behind the face the throat swells into a bulb that holds the eye, then narrows into the calyx
FUNNEL = [(0.37, 0.18, 0.09), (0.35, 0.26, 0.07), (0.3, 0.33, 0.052), (0.23, 0.39, 0.038), (0.16, 0.44, 0.027),
          (0.11, 0.48, 0.019), (0.085, CALYX_DEPTH, 0.014), (0.07, CALYX_DEPTH + 0.05, 0.011)]  # (radius, depth, uv radius)
FLOWER_ROWS = [
    (0.27, False, 0.06, 0.006), (LIP, False, 0.005, 0.01), (0.33, False, -0.008, None),
    (0.08, True, -0.012, None), (0.27, True, -0.022, None), (0.45, True, -0.022, None), (0.62, True, -0.012, None),
    (0.77, True, 0.008, None), (0.88, True, 0.03, None), (0.97, True, 0.05, None), (1.0, True, 0.066, None),
    (0.99, True, 0.094, None), (0.93, True, 0.1, None), (0.75, True, 0.1, None), (0.47, True, 0.11, None),
    (0.17, True, 0.14, None),
] + [(r, False, d, u) for r, d, u in FUNNEL]
N_TH = 120


def petal_weights(th, frac):
    """Head in the middle, the nearest two Petal bones toward the rim."""
    k = max(0.0, min(1.0, (frac - 0.5) / 0.35))
    k = k * k * (3 - 2 * k)
    w = {}
    for i in range(5):
        dth = abs((th - (BAND0 + i * math.tau / 5) + math.pi) % math.tau - math.pi)
        if dth < math.tau / 5:
            w[f"Petal{i + 1}"] = k * (1 - dth / (math.tau / 5))
    if k < 1:
        w["Head"] = 1 - k
    return w


def flower(mb):
    ids, last = [], len(FLOWER_ROWS) - 1
    for ri, (r, rel, depth, uvr) in enumerate(FLOWER_ROWS):
        row = []
        for k in range(N_TH):
            th = math.tau * k / N_TH
            R = outline(th)
            rad = 0.33 + (R - 0.33) * r if rel else r
            dep = depth
            frac = rad / R
            if rel:
                dl = band_delta(th)
                dep -= 0.022 * frac * math.exp(-((dl * rad) / 0.06) ** 2)  # the bands stand up a little
                dep += 0.07 * frac ** 3 * (1 - math.cos(5 * dl)) / 2  # the petals part at the notches
                dep += 0.012 * frac ** 6 * math.sin(20 * th + 1.3)  # and their edges ripple
            rho = uvr if uvr is not None else 0.012 + 0.223 * min(1.0, max(0.0, (rad - LIP) / (R - LIP)))
            uv = (UV_FLOWER[0] + rho * math.cos(th), UV_FLOWER[1] + rho * math.sin(th))
            w = petal_weights(th, frac) if rel else {"Head": 1.0}
            row.append((mb.v(fpoint(rad, th, dep), w), uv))
        ids.append(row)
    for i in range(last):
        for k in range(N_TH):
            k2 = (k + 1) % N_TH
            a, b, c, d = ids[i][k], ids[i][k2], ids[i + 1][k2], ids[i + 1][k]
            mb.f([d[0], c[0], b[0], a[0]], [d[1], c[1], b[1], a[1]])


def sepals(mb):
    """Five green sepals wrapping the calyx between the bands, overlapping, pointed, their tips
    lifting off the funnel a little."""
    for i in range(5):
        th = BAND0 + math.tau / 10 + i * math.tau / 5
        rows, uvs = [], []
        n = 7
        for j in range(n):
            t = j / (n - 1)
            depth = CALYX_DEPTH + 0.06 - 0.15 * t
            rad = np.interp(depth, [d for _, d, _ in FUNNEL], [r for r, _, _ in FUNNEL]) + 0.012 + 0.01 * t * t
            hw = 0.072 * (1 - t) ** 0.7
            xs = (0.0,) if j == n - 1 else (-1, -0.5, 0, 0.5, 1)
            row, urow = [], []
            for xi in xs:
                row.append(fpoint(rad, th + xi * hw / rad, depth))
                urow.append((UV_SEPAL[0] + 0.1 * xi, UV_SEPAL[1] + (UV_SEPAL[2] - UV_SEPAL[1]) * t))
            rows.append(row)
            uvs.append(urow)
        out = (fpoint(1, th, CALYX_DEPTH) - fpoint(0, th, CALYX_DEPTH)).normalized()
        two_sided(mb, rows, uvs, [[{"Head": 1.0}] * len(r) for r in rows], out * 0.006)


def stem_curve(t):
    """The stem: out of the shadow's neck and up into the flower from below and behind (a Bezier)."""
    p0 = NECK_TOP
    p3 = axis_at(CALYX_DEPTH + 0.03)[0]
    p1 = p0 + V(0, -0.02, 0.3)
    p2 = p3 + axis_dir(CALYX_DEPTH + 0.03) * 0.3
    s = 1 - t
    return p0 * s ** 3 + p1 * 3 * s * s * t + p2 * 3 * s * t * t + p3 * t ** 3


def stem_weights(t):
    """Neck at the very base, then Stem1-3 along it, the Head at the calyx."""
    if t < 0.06:
        return {"Neck": 1.0}
    seg = [(0.06, "Stem1"), (0.4, "Stem2"), (0.72, "Stem3"), (0.97, "Head")]
    for (t0, b0), (t1, b1) in zip(seg, seg[1:]):
        if t < t1:
            k = (t - t0) / (t1 - t0)
            k = max(0.0, (k - 0.7) / 0.3)
            return {b0: 1 - k, b1: k} if k > 0 else {b0: 1.0}
    return {"Head": 1.0}


def stem(mb):
    ts = [i / 60 for i in range(61)]
    path = [stem_curve(t) for t in ts]
    radii = [0.078 - 0.012 * t for t in ts]
    tube(mb, path, radii, [stem_weights(t) for t in ts], sides=8)


def eyeball():
    me_b = MB("Eyeball")
    c = F_C - F_FWD * EYE_DEPTH
    nl, nr = 32, 16
    rows, uvs = [], []
    for i in range(nr + 1):
        a = math.pi * i / nr  # 0 at the front pole
        row, urow = [], []
        for k in range(nl):
            ph = math.tau * k / nl
            d = F_FWD * math.cos(a) + (F_RIGHT * math.cos(ph) + F_UP * math.sin(ph)) * math.sin(a)
            p = c + F_FWD * (EYE_D * math.cos(a)) + (d - F_FWD * math.cos(a)) * EYE_R
            row.append(p)
            x, y = d.dot(F_RIGHT), d.dot(F_UP)
            if math.cos(a) < 0:  # the back: push it out to the sclera at the edge
                s = 0.98 / max(math.hypot(x, y), 1e-6)
                x, y = x * s, y * s
            urow.append((0.5 + 0.5 * x, 0.5 + 0.5 * y))
        rows.append(row)
        uvs.append(urow)
    # single vertices at the poles, fans round them
    ids = [[me_b.v(row[0], {"Eye": 1.0})] if i in (0, nr) else [me_b.v(p, {"Eye": 1.0}) for p in row]
           for i, row in enumerate(rows)]
    for i in range(nr):
        for k in range(nl):
            k2 = (k + 1) % nl
            if i == 0:
                me_b.f([ids[0][0], ids[1][k], ids[1][k2]], [(0.5, 0.5), uvs[1][k], uvs[1][k2]])
            elif i == nr - 1:
                me_b.f([ids[i][k], ids[nr][0], ids[i][k2]], [uvs[i][k], uvs[nr][k], uvs[i][k2]])
            else:
                me_b.f([ids[i][k], ids[i + 1][k], ids[i + 1][k2], ids[i][k2]],
                       [uvs[i][k], uvs[i + 1][k], uvs[i + 1][k2], uvs[i][k2]])
    return me_b


# ================================================================ the plants
# vines: (object, base radius, leaf size, guide points or helix specs). A guide entry is a point,
# or ("helix", a, b, turns, r). They start sunk in the shadow at the collar and grow out of it.
def vine_specs():
    L = {k: v for k, v in J.items()}
    R = {k: mx(v, -1) for k, v in J.items()}
    return [
        ("legs", 0.033, 0.3, "A", [V(0.08, -0.02, 2.42), V(0.12, -0.2, 2.24), V(0.05, -0.3, 1.86), V(-0.12, -0.3, 1.36),
                                   V(-0.28, -0.24, 0.86), V(-0.37, -0.12, 0.36), V(-0.43, 0.1, -0.02),
                                   ("helix", R["hip"] + V(0, 0, -0.1), R["knee"] + V(0, 0, 0.1), 1.05, 0.3),
                                   ("helix", R["knee"] + V(0, 0, -0.12), R["ankle"] + V(0, 0, 0.32), 0.65, 0.2)]),
        ("arms", 0.029, 0.27, "B", [V(0.1, 0.03, 2.43), V(0.3, 0.0, 2.38), V(0.5, -0.02, 2.31),
                                    ("helix", L["shoulder"] + V(0, 0, -0.08), L["elbow"] + V(0, 0, 0.12), 1.2, 0.25),
                                    ("helix", L["elbow"] + V(0, 0, -0.08), L["wrist"] + V(0, 0, 0.12), -1.0, 0.18),
                                    V(0.94, 0.02, -0.52), V(0.955, 0.0, -0.62)]),
        ("torso", 0.031, 0.29, "C", [V(0.0, 0.1, 2.42), V(0.05, 0.3, 2.14), V(0.15, 0.42, 1.6), V(0.28, 0.36, 0.92),
                                     V(0.38, 0.26, 0.32), V(0.45, 0.06, -0.06),
                                     ("helix", L["hip"] + V(0, 0, -0.12), L["knee"] + V(0, 0, 0.6), 0.7, 0.3)]),
        ("arms", 0.026, 0.25, "D", [V(-0.1, 0.05, 2.43), V(-0.3, 0.05, 2.37), V(-0.52, 0.06, 2.29),
                                    ("helix", R["shoulder"] + V(0, 0, -0.08), R["elbow"] + V(0, 0, 0.3), -0.8, 0.25)]),
        ("torso", 0.022, 0.22, "E", [V(-0.05, -0.06, 2.42), V(-0.18, -0.24, 2.16), V(-0.3, -0.27, 1.76),
                                     V(-0.33, -0.25, 1.46)]),
    ]


def vine_path(guides, radius):
    pts = []
    for g in guides:
        if isinstance(g, tuple) and g[0] == "helix":
            _, a, b, turns, r = g
            pts.extend(helix(a, b, turns, pts[-1], r))
        else:
            pts.append(Vector(g))
    dense = catmull(pts, 10)
    path, length = resample(dense, 0.045)
    n = len(path)
    s = np.linspace(0, length, n)
    # sunk for the first stretch (it grows out of the shadow), then lying on it
    lift = np.where(s < 0.12, -0.05 + (radius * 0.8 + 0.05) * smoothstep(0.0, 0.12, s), radius * 0.8)
    P = np.array([tuple(p) for p in path])
    for _ in range(3):
        P = project(P, lift)
        P[1:-1] = P[1:-1] * 0.5 + (P[:-2] + P[2:]) * 0.25
    P = project(P, lift)
    return [Vector(p) for p in P], length


def grow_vine(mb, guides, radius, size, seed, weights_fn, leaves_out):
    rnd = random.Random(seed)
    path, length = vine_path(guides, radius)
    n = len(path)
    ts = [i / (n - 1) for i in range(n)]
    radii = [radius * (1 - 0.5 * t) * (1 if t < 0.9 else max(0.25, 1 - (t - 0.9) / 0.12)) for t in ts]
    ws = weights_fn([tuple(p) for p in path])
    tube(mb, path, radii, ws)
    # leaves along it, alternating sides, closer together near the collar, smaller toward the tip
    s, side = 0.16 + rnd.uniform(0, 0.05), 1
    normals = grad([tuple(p) for p in path])
    while s < length - 0.05:
        i = min(n - 1, int(s / length * (n - 1)))
        t = s / length
        p, nrm = path[i], Vector(normals[i])
        tan = (path[min(i + 1, n - 1)] - path[max(i - 1, 0)]).normalized()
        sideways = nrm.cross(tan).normalized() * side
        sz = size * (1 - 0.45 * t) * rnd.uniform(0.85, 1.15)
        base = p + (sideways * 0.6 + nrm * 0.55 + tan * 0.3).normalized() * (0.05 * sz / 0.3)
        along = (sideways * 0.85 + tan * 0.5 + nrm * 0.18).normalized()
        lime = t > 0.72 or rnd.random() < 0.25
        leaves_out.append((p, base, along, nrm, sz, ws[i], lime, rnd.randrange(10 ** 6)))
        s += (0.13 + 0.13 * t) * rnd.uniform(0.8, 1.2)
        side = -side
    return path, ws


def collar(leaves_out, blossoms_out, weights_fn):
    """The ruff: big leaves bursting out round the base of the stem, over the shoulders, a few
    rising behind the flower to frame it."""
    rnd = random.Random(11)
    spec = (  # angle round the neck (0 front, + toward the left), elevation, size, young (lime)?
        [(ang + rnd.uniform(-8, 8), rnd.uniform(-44, -28), rnd.uniform(0.5, 0.6), False)
         for ang in (-155, -110, -65, -22, 22, 65, 110, 155, 180)]  # lying over the shoulders and chest
        + [(ang, el, sz, True) for ang, el, sz in ((-75, 18, 0.46), (75, 22, 0.48), (-125, 30, 0.44),
                                                   (125, 26, 0.46), (180, 36, 0.5))]  # rising behind the flower
        + [(ang, 45, 0.26, True) for ang in (-40, 40, 160)]  # young ones by the stem
    )
    for i, (ang, el, sz, lime) in enumerate(spec):
        a, e = math.radians(ang), math.radians(el)
        radial = V(math.sin(a), -math.cos(a), 0)
        p = Vector(project([tuple(NECK_TOP + radial * 0.14 + V(0, 0, -0.05 if el > 0 else -0.1))], 0.02)[0])
        along = (radial * math.cos(e) + V(0, 0, math.sin(e))).normalized()
        out = V(0, 0, 1) if el < 0 else (V(0, -0.7, 0.5) - radial * 0.3)
        w = weights_fn([tuple(p)])[0]
        leaves_out.append((p, p + along * 0.04, along, out, sz, w, lime, 9000 + i))
    for i, (ang, rad, sz) in enumerate([(40, 0.27, 0.085), (-28, 0.3, 0.075), (122, 0.3, 0.08), (-140, 0.28, 0.07),
                                        (200, 0.24, 0.07)]):
        a = math.radians(ang)
        radial = V(math.sin(a), -math.cos(a), 0)
        p = Vector(project([tuple(NECK_TOP + radial * rad + V(0, 0, -0.16))], 0.07)[0])
        out = (Vector(grad([tuple(p)])[0]) + V(0, 0, 0.5)).normalized()
        blossoms_out.append((p, out, sz, weights_fn([tuple(p)])[0]))


# ================================================================ materials
def image(name, colorspace="sRGB"):
    im = bpy.data.images.load(os.path.join(TEX, name), check_existing=True)
    im.colorspace_settings.name = colorspace
    return im


def materials():
    """The original's materials, as they were set up."""
    M = {}

    def principled(name):
        m = bpy.data.materials.new(name)
        m.use_nodes = True
        return m, m.node_tree, m.node_tree.nodes["Principled BSDF"]

    m, nt, p = principled("MAT_NB_Shadow")
    p.inputs["Base Color"].default_value = (0.004, 0.004, 0.005, 1)
    p.inputs["Roughness"].default_value = 1.0
    p.inputs["Specular IOR Level"].default_value = 0.0
    M["shadow"] = m
    for key, name, coat, sss in (("plants", "MAT_NB_Plants", 0.35, 0.0), ("flower", "MAT_NB_Flower", 0.0, 0.12)):
        m, nt, p = principled(name)
        col = nt.nodes.new("ShaderNodeTexImage")
        col.image = image("nightbloom_plants_color.png")
        rough = nt.nodes.new("ShaderNodeTexImage")
        rough.image = image("nightbloom_plants_roughness.png", "Non-Color")
        sep = nt.nodes.new("ShaderNodeSeparateColor")
        nt.links.new(col.outputs["Color"], p.inputs["Base Color"])
        nt.links.new(rough.outputs["Color"], sep.inputs["Color"])
        nt.links.new(sep.outputs["Red"], p.inputs["Roughness"])
        p.inputs["Coat Weight"].default_value = coat
        p.inputs["Subsurface Weight"].default_value = sss
        M[key] = m
    m, nt, p = principled("MAT_NB_Eye")
    tex = nt.nodes.new("ShaderNodeTexImage")
    tex.image = image("nightbloom_eye_color.png")
    nt.links.new(tex.outputs["Color"], p.inputs["Base Color"])
    nt.links.new(tex.outputs["Color"], p.inputs["Emission Color"])
    p.inputs["Emission Strength"].default_value = 0.18
    p.inputs["Roughness"].default_value = 0.08
    p.inputs["Coat Weight"].default_value = 0.8
    M["eye"] = m
    return M


# ================================================================ the rig
def bones():
    """The original's bones (same names and hierarchy), placed on the new body."""
    b = {
        "Root": (V(0, 0, 0), V(0, 0, 0.6), None),
        "HumanoidRootNode": (V(0, 0, 0), V(0, 0, 0.6), "Root"),
        "LowerTorso": (V(0, 0, 0), V(0, 0.03, 0.85), "HumanoidRootNode"),
        "UpperTorso": (V(0, 0.03, 0.85), V(0, 0.05, 2.1), "LowerTorso"),
        "Neck": (V(0, 0.05, 2.1), NECK_TOP, "UpperTorso"),
    }
    st = [stem_curve(t) for t in (0.0, 0.34, 0.68, 1.0)]
    b["Stem1"] = (st[0], st[1], "Neck")
    b["Stem2"] = (st[1], st[2], "Stem1")
    b["Stem3"] = (st[2], st[3], "Stem2")
    b["Head"] = (st[3], F_C, "Stem3")
    b["Eye"] = (F_C - F_FWD * EYE_DEPTH, F_C + F_FWD * 0.22, "Head")
    for i in range(5):
        th = BAND0 + i * math.tau / 5
        R = outline(th)
        b[f"Petal{i + 1}"] = (fpoint(0.5 * R, th, -0.022), fpoint(R, th, 0.066), "Head")
    for side, sx in SIDES:
        j = {k: mx(v, sx) for k, v in J.items()}
        h = hand_layout(sx)
        b[f"{side}UpperArm"] = (j["shoulder"], j["elbow"], "UpperTorso")
        b[f"{side}LowerArm"] = (j["elbow"], j["wrist"], f"{side}UpperArm")
        b[f"{side}Hand"] = (j["wrist"], h["knuckles"], f"{side}LowerArm")
        for fn in ("Index", "Middle", "Ring", "Pinky", "Thumb"):
            pts = h["fingers"][fn][0]
            for i in range(3):
                b[f"{side}{fn}{i + 1}"] = (pts[i], pts[i + 1], f"{side}Hand" if i == 0 else f"{side}{fn}{i}")
        b[f"{side}UpperLeg"] = (j["hip"], j["knee"], "LowerTorso")
        b[f"{side}LowerLeg"] = (j["knee"], j["ankle"], f"{side}UpperLeg")
        b[f"{side}Foot"] = (j["ankle"], mx(V(0.33, -0.5, -3.56), sx), f"{side}LowerLeg")
    return b


ORDER = (["Root", "HumanoidRootNode", "LowerTorso", "UpperTorso", "Neck", "Stem1", "Stem2", "Stem3", "Head", "Eye"]
         + [f"Petal{i}" for i in range(1, 6)]
         + [f"{s}{p}" for s in ("Left", "Right") for p in
            ["UpperArm", "LowerArm", "Hand"] + [f"{f}{i}" for f in ("Index", "Middle", "Ring", "Pinky", "Thumb")
                                                for i in (1, 2, 3)]]
         + [f"{s}{p}" for s in ("Left", "Right") for p in ("UpperLeg", "LowerLeg", "Foot")])


def armature():
    arm = bpy.data.armatures.new(RIG)
    ob = bpy.data.objects.new(RIG, arm)
    bpy.context.scene.collection.objects.link(ob)
    bpy.context.view_layer.objects.active = ob
    bpy.ops.object.mode_set(mode="EDIT")
    spec = bones()
    ebs = {}
    for name in ORDER:
        h, t, _ = spec[name]
        eb = arm.edit_bones.new(name)
        eb.head, eb.tail, eb.roll = h, t, 0.0
        ebs[name] = eb
    for name in ORDER:
        parent = spec[name][2]
        if parent:
            ebs[name].parent = ebs[parent]
            ebs[name].use_connect = (ebs[parent].tail - ebs[name].head).length < 1e-5
        ebs[name].use_deform = name not in ("Root", "HumanoidRootNode")
    bpy.ops.object.mode_set(mode="OBJECT")
    arm.display_type = "STICK"
    return ob


def skin(ob, weights, rig):
    """Vertex groups from weight dicts, at most four bones a vertex (Roblox's limit)."""
    groups = {}
    for vi, ws in enumerate(weights):
        top = sorted(ws.items(), key=lambda kv: -kv[1])[:4]
        tot = sum(w for _, w in top)
        for b, wt in ((b, w / tot) for b, w in top):
            if b not in groups:
                groups[b] = ob.vertex_groups.new(name=b)
            groups[b].add([vi], wt, "REPLACE")
    ob.parent = rig
    ob.modifiers.new("Armature", "ARMATURE").object = rig


# ================================================================ main
def main(out_blend):
    global SDF
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.render.fps = 24
    M = materials()

    # the shadow
    body = body_sdf()
    hands = [hand_sdf(side, sx) for side, sx in SIDES]
    SDF = Union(0.02, [body] + hands)
    prims = SDF.prims()

    def weights_fn(P):
        return prim_weights(prims, P)

    main_ob = polygonize(body, (-1.08, -0.62, -3.64), (1.08, 0.5, 2.72), 0.0125, "BodyMain", symmetric=True)
    decimate(main_ob, 9000, symmetric=True)
    hand_obs = []
    for (side, sx), hsdf in zip(SIDES, hands):
        lo, hi = hsdf.box
        ob = polygonize(hsdf, lo - 0.02, hi + 0.02, 0.0045, f"Hand{side}")
        decimate(ob, 2200)
        hand_obs.append(ob)
    parts = [(main_ob, body)] + list(zip(hand_obs, hands))
    normals = np.concatenate([grad([tuple(v.co) for v in ob.data.vertices], sdf=f) for ob, f in parts])
    body_ob = merged("Body", [ob for ob, _ in parts])
    # shade it from the smooth shape it was made from, not from the decimated triangles
    body_ob.data.normals_split_custom_set_from_vertices([tuple(n) for n in normals])
    body_ob.data.materials.append(M["shadow"])
    floor = min(v.co.z for v in body_ob.data.vertices)
    bw = weights_fn([tuple(v.co) for v in body_ob.data.vertices])

    # the flower, its stem and the eye
    fl = MB("Flower")
    flower(fl)
    sepals(fl)
    stem(fl)
    eye = eyeball()

    # the plants
    plants = {"torso": MB("PlantsTorso"), "arms": MB("PlantsArms"), "legs": MB("PlantsLegs")}
    leaves, blossoms = [], []
    vine_tips = []
    for obj, radius, size, seed, guides in vine_specs():
        leaves_here = []
        path, ws = grow_vine(plants[obj], guides, radius, size, ord(seed), weights_fn, leaves_here)
        leaves.extend((obj, *lf) for lf in leaves_here)
        vine_tips.append((obj, path, ws))
    collar_leaves = []
    collar(collar_leaves, blossoms, weights_fn)
    leaves.extend(("torso", *lf) for lf in collar_leaves)
    for obj, p, base, along, out, sz, w, lime, seed in leaves:
        mb = plants[obj]
        petiole(mb, p, base, 0.012 * sz / 0.3 + 0.004, w)
        leaf(mb, base, along, out, sz, w, lime, seed)
    # blossoms along the vines too, tucked in by a leaf
    rnd = random.Random(3)
    for obj, path, ws in vine_tips:
        for frac in (0.18, 0.47) if len(path) > 60 else (0.4,):
            i = int(frac * (len(path) - 1))
            nrm = Vector(grad([tuple(path[i])])[0])
            blossoms.append((path[i] + nrm * 0.035, nrm, rnd.uniform(0.065, 0.085), ws[i], obj))
    for b in blossoms:
        p, out, sz, w = b[:4]
        blossom(plants[b[4] if len(b) > 4 else "torso"], p, out, sz, w, int(p.x * 1000 + p.z * 77))
    # little curled tendrils at the ends of the vines
    for obj, path, ws in vine_tips:
        p, q = path[-8], path[-1]
        d = (q - p).normalized()
        nrm = Vector(grad([tuple(q)])[0])
        tendril(plants[obj], q - d * 0.02, (d + nrm * 0.6).normalized(), ws[-1], 0.09)
    # two leaves on the stem, hanging off it to either side
    for t, side, sz in ((0.28, 1, 0.3), (0.5, -1, 0.26)):
        p = stem_curve(t)
        sideways = V(side, 0.35, 0).normalized()
        base = p + sideways * 0.07
        petiole(plants["torso"], p, base, 0.01, stem_weights(t))
        leaf(plants["torso"], base, (sideways + V(0, 0, -0.35)).normalized(), V(0, 1, 0.4), sz,
             stem_weights(t), t > 0.4, int(t * 100))

    # objects, rig, skinning
    rig = armature()
    skin(body_ob, bw, rig)
    obs = {"Body": body_ob}
    for key, mb, mat in (("Flower", fl, M["flower"]), ("Eyeball", eye, M["eye"]),
                         ("PlantsTorso", plants["torso"], M["plants"]), ("PlantsArms", plants["arms"], M["plants"]),
                         ("PlantsLegs", plants["legs"], M["plants"])):
        ob = mb.build(mat)
        skin(ob, mb.w, rig)
        obs[key] = ob
    col = bpy.data.collections.new("COL_Nightbloom")
    sc.collection.children.link(col)
    for ob in [rig] + list(obs.values()):
        for c in ob.users_collection:
            c.objects.unlink(ob)
        col.objects.link(ob)
    top = max((ob.matrix_world @ v.co).z for ob in obs.values() for v in ob.data.vertices)
    for name, ob in obs.items():
        print(f"  {name:12s} tris {sum(len(p.vertices) - 2 for p in ob.data.polygons):6d}")
    print(f"floor {floor:.3f}  top {top:.3f}  height {top - floor:.2f} studs  leaves {len(leaves)}  blossoms {len(blossoms)}")
    bpy.context.preferences.filepaths.save_version = 0
    bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath(out_blend), relative_remap=True)


def tendril(mb, start, direction, w, length):
    """A thin curl: a spiral that tightens toward its tip."""
    u = direction.orthogonal().normalized()
    v = direction.cross(u)
    pts, radii = [], []
    n = 36
    for i in range(n + 1):
        t = i / n
        ph = math.tau * 2.3 * t
        rr = 0.035 * (1 - 0.75 * t) * min(1.0, t * 4)
        pts.append(start + direction * (length * (1 - (1 - t) ** 2)) + (u * math.cos(ph) + v * math.sin(ph)) * rr)
        radii.append(0.007 * (1 - 0.6 * t))
    tube(mb, pts, radii, [w] * len(pts), sides=4)


if __name__ == "__main__":
    main(sys.argv[1])
