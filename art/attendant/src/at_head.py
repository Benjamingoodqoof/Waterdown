"""The head: a lime glass bulb, the white two-part pod mask with its black slit, two glass leaves, the pillbox cap,
and the chrome-and-glass neck. Needs at_common, at_shapes, at_sdf, at_geo, at_look, at_rig, at_body loaded."""
import math
import numpy as np
from mathutils import Vector, Quaternion


class Func:
    """Any signed distance function over a box (for slits and other cuts)."""

    def __init__(self, fn, lo, hi):
        self.fn = fn
        self._bb = (np.asarray(lo, float), np.asarray(hi, float))

    def bbox(self):
        return self._bb

    def sdf(self, P):
        return self.fn(P)


def Pod(A, B, R, pw=1.8, sx=1.0):
    """A convex, pointed drop from a round end at A (radius R) to a sharp point at B. Its radius falls as
    R * (1 - t^pw), so the sides stay full and convex and only close in near the tip (a cone's sides are straight)."""
    A = np.asarray(A, float)
    B = np.asarray(B, float)
    u = B - A
    L = float(np.linalg.norm(u))
    u = u / L

    def fn(P):
        if sx != 1.0:
            P = P.copy()
            P[:, 0] = A[0] + (P[:, 0] - A[0]) / sx
        v = P - A
        s = v @ u
        t = np.clip(s / L, 0.0, 1.0)
        rho = np.linalg.norm(v - np.outer(s, u), axis=1)
        r = R * (1.0 - t ** pw)
        slope = R * pw * np.maximum(t, 1e-6) ** (pw - 1.0) / L
        d_side = (rho - r) / np.sqrt(1.0 + slope ** 2)
        d_top = np.linalg.norm(v, axis=1) - R
        d_tip = np.linalg.norm(P - B, axis=1)
        return np.where(s < 0.0, d_top, np.where(s > L, d_tip, d_side))
    lo = np.minimum(A, B) - R * max(1.0, sx) - 0.03
    hi = np.maximum(A, B) + R * max(1.0, sx) + 0.03
    return Func(fn, lo, hi)


def field_normals(f, co):
    """Unit surface normals of the field at points co (its gradient)."""
    e = f.h * 0.5
    g = np.stack([(f.sample(co + np.array(d) * e) - f.sample(co - np.array(d) * e)) / (2 * e)
                  for d in ((1, 0, 0), (0, 1, 0), (0, 0, 1))], axis=1)
    return g / np.maximum(np.linalg.norm(g, axis=1), 1e-9)[:, None]


def sdf_object(name, f, cell, mat="uniform", tris=3000, project=2, relax=6):
    """Mesh a field: surface nets, pulled onto the surface, decimated to `tris`, then the triangles are relaxed
    along the surface (even sizes, no wobble) and re-projected, and the shading normals are taken from the field
    itself, so the glossy porcelain reads as one smooth sculpted surface. cell: a palette cell, or a function
    (face centres Nx3 -> list of cells)."""
    import bpy
    V, Q = f.mesh()
    V = f.project(V, iters=project)
    me = bpy.data.meshes.new(name)
    me.from_pydata([tuple(v) for v in V], [], [tuple(int(i) for i in q) for q in Q])
    me.update()
    remove_obj(name)
    ob = bpy.data.objects.new(name, me)
    get_col().objects.link(ob)
    for o in list(bpy.context.view_layer.objects):
        if o is not None:
            o.select_set(False)
    ob.select_set(True)
    bpy.context.view_layer.objects.active = ob
    m = ob.modifiers.new("Dec", "DECIMATE")
    m.ratio = min(1.0, tris / (2.0 * max(1, len(Q))))
    m.use_collapse_triangulate = True
    bpy.ops.object.modifier_apply(modifier=m.name)
    me = ob.data
    n = len(me.vertices)
    co = np.zeros(n * 3)
    me.vertices.foreach_get("co", co)
    co = co.reshape(-1, 3)
    E = np.zeros(len(me.edges) * 2, np.int64)
    me.edges.foreach_get("vertices", E)
    E = E.reshape(-1, 2)
    deg = np.maximum(np.bincount(E.ravel(), minlength=n), 1)
    for _ in range(relax):
        acc = np.zeros_like(co)
        np.add.at(acc, E[:, 0], co[E[:, 1]])
        np.add.at(acc, E[:, 1], co[E[:, 0]])
        d = acc / deg[:, None] - co
        nr = field_normals(f, co)
        d -= nr * np.einsum("ij,ij->i", d, nr)[:, None]
        co = f.project(co + 0.5 * d, iters=2)
    me.vertices.foreach_set("co", co.ravel())
    me.update()
    uvl = me.uv_layers.new(name="UVMap")
    if callable(cell):
        cen = np.zeros(len(me.polygons) * 3)
        me.polygons.foreach_get("center", cen)
        names = cell(cen.reshape(-1, 3))
        uv = np.zeros((len(me.loops), 2))
        for poly, nm in zip(me.polygons, names):
            uv[poly.loop_start:poly.loop_start + poly.loop_total] = cell_uv(nm)
        uvl.data.foreach_set("uv", uv.ravel())
    else:
        u, v = cell_uv(cell)
        uvl.data.foreach_set("uv", [u, v] * len(uvl.data))
    for p in me.polygons:
        p.use_smooth = True
    me.normals_split_custom_set_from_vertices([tuple(v) for v in field_normals(f, co)])
    me.materials.append(MATS[mat])
    return ob


# the bulb sits high on a visible slanting neck (its bottom at about 7.52, as in the concept's profile)
BULB = [(0.095, 7.52), (0.12, 7.565), (0.19, 7.625), (0.275, 7.705), (0.342, 7.815), (0.385, 7.935), (0.40, 8.05),
        (0.385, 8.16), (0.352, 8.245), (0.305, 8.31), (0.19, 8.36), (0.095, 8.38)]
BULB_SY = 0.93
BULB_C = Vector((0.0, HEAD_Y, HH(8.0)))
_BH = np.array([HH(h) for _, h in BULB])
_BR = np.array([r for r, _ in BULB])


def bulb_sdf_exact(grow=0.0):
    """The bulb as it is really built (its lathe profile, squashed front to back), grown by grow: used to carve
    the mask and slit so they sit just clear of the glass instead of crossing it."""
    top = HH(8.385)

    def fn(P):
        z = P[:, 2]
        rho = np.sqrt(P[:, 0] ** 2 + ((P[:, 1] - HEAD_Y) / BULB_SY) ** 2)
        r = np.interp(z, _BH, _BR)
        d = (rho - r - grow) * BULB_SY
        d = np.where(z > _BH[-1], np.maximum(d, z - top - grow), d)
        return np.where(z < _BH[0] - grow, np.maximum(d, _BH[0] - grow - z), d)
    return Func(fn, (-0.5, HEAD_Y - 0.45, _BH[0] - 0.05), (0.5, HEAD_Y + 0.45, top + 0.05))


def bulb_push(p, clr):
    """Move p radially out of the bulb so it sits at least clr outside its surface."""
    if p.z < _BH[0] or p.z > _BH[-1]:
        return p
    r = float(np.interp(p.z, _BH, _BR)) + clr / BULB_SY
    dx, dy = p.x, (p.y - HEAD_Y) / BULB_SY
    rho = math.hypot(dx, dy)
    if rho >= r or rho < 1e-6:
        return p
    k = r / rho
    return Vector((dx * k, HEAD_Y + dy * k * BULB_SY, p.z))


def build_head():
    pieces = []
    dN = (NECK1 - NECK0).normalized()
    # ---------------------------------------------------------------- glass: bulb and neck tube
    g = Rigid()
    n = 40
    rings = [[Vector((r * math.cos(2 * math.pi * k / n), HEAD_Y + BULB_SY * r * math.sin(2 * math.pi * k / n), HH(h)))
              for k in range(n)] for r, h in BULB]
    ids = rings_grid(g, rings, "glass", closed=True, centers=[Vector((0, HEAD_Y, HH(h))) for _, h in BULB])
    pole = g.add_v(Vector((0, HEAD_Y, HH(8.385))))
    for k in range(n):
        g.add_f(_orient(g, [ids[-1][k], ids[-1][(k + 1) % n], pole], Vector((0, 0, 1))), uv4("glass", 3))
    pieces.append((_new("p_bulb", g, "glass"), "Glass", "head"))
    # ---------------------------------------------------------------- the mechanical neck
    # a dark metal shaft rising out of the collar, a chrome base flange, three stacked rings (the middle one lime)
    # and a flared chrome cup holding the bulb
    c = Rigid()
    loft(c, [NECK0 - dN * 0.18, NECK1 + dN * 0.02], [0.056, 0.056], n=16, cap0=None, cap1=None, uv=uvrect("darkmetal"))
    ax = [-0.04, -0.02, 0.0, 0.035, 0.055, 0.07]
    rr = [0.075, 0.118, 0.132, 0.132, 0.112, 0.064]
    loft(c, [NECK0 + dN * a for a in ax], rr, n=24, cap0=None, cap1=None, uv=uvrect("chrome"))
    # layered collars: a chrome base ring where the neck leaves the uniform collar, a chrome ring either end of a
    # lime glass sleeve (the dark shaft shows through it) and a thin lime ring just under the cup
    for t, r, tb, cell in ((0.50, 0.098, 0.021, "chrome"), (0.66, 0.098, 0.024, "chrome"), (0.895, 0.080, 0.013, "lime")):
        torus(c, NECK0.lerp(NECK1, t), dN, r, tb, nu=20, nv=6, uv=uvrect(cell))
    ax = [-0.055, -0.04, -0.018, 0.0, 0.03]
    rr = [0.060, 0.080, 0.110, 0.128, 0.118]
    loft(c, [NECK1 + dN * a for a in ax], rr, n=24, cap0=None, cap1=None, uv=uvrect("chrome"))
    pieces.append((_new("p_neck", c), "Trim", "neck"))     # in Trim to keep Head under 10k
    gs = Rigid()
    loft(gs, [NECK0.lerp(NECK1, 0.66), NECK0.lerp(NECK1, 0.895)], [0.084, 0.084], n=20, cap0=None, cap1=None,
         uv=uvrect("glass"))
    pieces.append((_new("p_neck_glass", gs, "glass"), "Glass", "neck"))

    # ---------------------------------------------------------------- the pillbox cap
    c = Rigid()
    A = Vector((0, 0.04, 1.0)).normalized()          # a near-level band whose crown slopes down to the back
    C = Vector((0, HEAD_Y - 0.05, HH(8.25)))
    s = Vector((1, 0, 0))
    u = A.cross(s).normalized()
    CH = 0.86                                           # cap height scale (the concept's cap is a squat pillbox)
    prof = [(r, hh * CH) for r, hh in ((0.28, 0.0), (0.294, 0.012), (0.302, 0.05), (0.308, 0.13), (0.309, 0.20),
            (0.306, 0.28), (0.301, 0.33), (0.296, 0.362), (0.284, 0.380), (0.262, 0.389), (0.20, 0.393))]
    n = 32
    TOPH = prof[-1][1]

    def cap_pt(r, hh, k, nn=n):
        ca, sa = math.cos(2 * math.pi * k / nn), math.sin(2 * math.pi * k / nn)
        # shear: the crown drops toward the back (u points back), so the cap is taller at the front, as in profile
        return C + A * (hh - 0.17 * r * sa * (hh / TOPH)) + (s * ca + u * sa) * r
    rings = [[cap_pt(r, hh, k) for k in range(n)] for r, hh in prof]
    ids = rings_grid(c, rings, "white", closed=True, centers=[C + A * hh for _, hh in prof])
    for ring_ids, hh, ref in ((ids[0], -0.002, -A), (ids[-1], 0.394 * CH, A)):
        pole = c.add_v(C + A * hh)  # the crown's centre stays at the mean height
        for k in range(n):
            c.add_f(_orient(c, [ring_ids[k], ring_ids[(k + 1) % n], pole], ref), uv4("white", 3))
    torus(c, C + A * 0.030, A, 0.302, 0.028, nu=32, nv=7, uv=uvrect("lime"))
    tube(c, [cap_pt(0.299, 0.352 * CH, k, 48) for k in range(48)], 0.026, n=7, closed=True, cell="lime")
    F = Vector((0, -1, 0))
    F = (F - A * F.dot(A)).normalized()
    P = C + A * 0.165 * CH + F * 0.307
    for ang, L in ((0, 0.125), (42, 0.10), (-42, 0.10)):
        D = Quaternion(F, math.radians(ang)) @ A
        leaf3d(c, P, D, F, L, 0.034, cell="lime")
    pieces.append((_new("p_cap", c), "HeadShell", "head"))

    # ---------------------------------------------------------------- the pod mask (SDF), split by the slit
    lo = (-0.42, HEAD_Y - 0.72, HH(7.08))
    hi = (0.42, HEAD_Y + 0.05, HH(8.36))
    bulb_sdf = bulb_sdf_exact(0.014)

    def pod(f, shrink=0.0):
        # the crown tucks under the cap brim and the upper half lies on the bulb like a shell; the fullest, most
        # forward point is about 7.86 (as in the concept's profile). Below it the front runs on in one convex
        # curve to a beak-like point under the front of the bulb, and the back of the beak curves up into the
        # bulb's under-side, so the mask reads as one piece with the head instead of a drop hanging in front of it
        f.add(Ellipsoid((0, HEAD_Y - 0.27, HH(7.99)), (0.318 - shrink, 0.285 - shrink, 0.300 - shrink)))
        f.add(Pod((0, HEAD_Y - 0.33, HH(7.86)), (0, HEAD_Y - 0.40, HH(7.31)), 0.222 - shrink, pw=1.6, sx=1.27), k=0.10)
        # fill the wedge between the beak's back and the bulb's under-side
        f.add(Pod((0, HEAD_Y - 0.20, HH(7.80)), (0, HEAD_Y - 0.37, HH(7.36)), 0.150 - shrink * 0.6, pw=1.4, sx=1.15), k=0.06)

    def slit_w(P):
        h = P[:, 2] - FLOOR - HEAD_DZ
        t = np.clip((h - 7.30) / (8.17 - 7.30), 0, 1)
        return 0.006 + 0.052 * np.sin(np.pi * t ** 0.85) ** 1.1
    f = Field(lo, hi, 0.0085)
    pod(f)
    f.sub(bulb_sdf)
    f.cut(Plane((0, HEAD_Y - 0.02, 0), (0, 1, 0), lo, hi), k=0.03)
    f.sub(Func(lambda P: np.abs(P[:, 0]) - slit_w(P), (-0.09, lo[1], lo[2]), (0.09, hi[1], hi[2])), k=0.022)
    pieces.append((sdf_object("p_mask", f, "white", tris=4200, relax=3), "HeadShell", "mask"))
    # the dark inside of the slit: a black wedge set deep behind the mask's front, filling the channel to the bulb
    f = Field(lo, hi, 0.0085)
    pod(f, shrink=0.065)
    f.inter(Func(lambda P: np.abs(P[:, 0]) - (slit_w(P) + 0.012), lo, hi))
    f.sub(bulb_sdf)
    pieces.append((sdf_object("p_slit", f, "black", tris=900), "HeadShell", "head"))

    # ---------------------------------------------------------------- glass leaves with lime rims
    # a calyx of four: on each side a big outer leaf and a smaller inner one. Each rises from under the bulb just
    # behind the mask, cups toward the bulb and sweeps up and back, so the side profile shows the whole mask and
    # the leaf tips trail behind the cap.
    LEAVES = [  # (base, bend, tip, half-width): his left side, mirrored for the right
        ((0.12, -0.08, 7.55), (0.44, 0.02, 7.93), (0.50, 0.40, 8.31), 0.16),   # big outer leaf: a slender blade
        ((0.10, -0.04, 7.57), (0.40, -0.04, 7.87), (0.43, 0.14, 8.11), 0.115), # smaller inner leaf hugging the bulb
    ]
    for side in (1, -1):
        gl, rim = Rigid(), Rigid()
        for (pb, pc, pt, hw) in LEAVES:
            Pb = Vector((pb[0] * side, HEAD_Y + pb[1], HH(pb[2])))
            Pc = Vector((pc[0] * side, HEAD_Y + pc[1], HH(pc[2])))
            Pt = Vector((pt[0] * side, HEAD_Y + pt[1], HH(pt[2])))
            D = (Pt - Pb).normalized()
            mid = Pb * 0.25 + Pc * 0.5 + Pt * 0.25
            Ni = Vector((0, HEAD_Y, mid.z)) - mid          # the cupped face turns toward the bulb
            Ni = (Ni - D * Ni.dot(D)).normalized()
            # twist each leaf about its spine so its outer face turns partly to the front: seen face-on from the
            # side and still broad from the front, as in the concept
            T = Vector((0, 1, 0))
            T = (T - D * T.dot(D) - Ni * T.dot(Ni)).normalized()
            Ni = (Ni * math.cos(math.radians(22)) + T * math.sin(math.radians(22))).normalized()
            S = D.cross(Ni).normalized()
            NS, NW = 22, 10

            def width(t, hw=hw):
                return hw * math.sin(math.pi * min(1.0, t) ** 0.75) ** 0.85 + 0.02 * (1 - t)

            def cpt(t, Pb=Pb, Pc=Pc, Pt=Pt):
                return Pb * ((1 - t) ** 2) + Pc * (2 * t * (1 - t)) + Pt * (t * t)

            def lp(t, w, off, S=S, Ni=Ni, width=width, cpt=cpt):
                wd = width(t)
                m = cpt(t) + S * (w * wd) + Ni * (0.20 * abs(w) * wd)
                return bulb_push(m, 0.055) + Ni * off
            ts_ = [k / NS for k in range(NS + 1)]
            ws_ = [-1 + 2 * k / NW for k in range(NW + 1)]
            def th(t, w):
                return 0.010 + 0.028 * max(0.0, 1 - w * w) ** 0.6 * min(1.0, (1 - t) * 3.5) ** 0.6
            top = [[lp(t, w, th(t, w)) for w in ws_] for t in ts_]
            bot = [[lp(t, w, -th(t, w)) for w in ws_] for t in ts_]
            rings_grid(gl, top, "glass", closed=False, ref=Ni)
            rings_grid(gl, bot, "glass", closed=False, ref=-Ni)
            for j_, ref in ((0, -S), (NW, S)):
                rings_grid(gl, [[top[i][j_], bot[i][j_]] for i in range(NS + 1)], "glass", closed=False, ref=ref)
            rings_grid(gl, [top[0], bot[0]], "glass", closed=False, ref=-D)
            edge = [lp(t, -1, 0) for t in ts_] + [lp(t, 1, 0) for t in ts_[::-1][1:]]
            tube(rim, edge, 0.020, n=5, cell="lime", step=0.06)
            tube(rim, [lp(t, 0, th(t, 0) + 0.002) for t in ts_[1:-2]], 0.010, n=5, cell="lime")
        pieces.append((_new("p_leaf_" + ("L" if side > 0 else "R"), gl, "glass"), "Glass", ("leaf", side)))
        pieces.append((_new("p_leafrim_" + ("L" if side > 0 else "R"), rim), "HeadShell", ("leaf", side)))
    return pieces
