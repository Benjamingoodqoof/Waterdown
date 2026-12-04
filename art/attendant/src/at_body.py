"""The Attendant's uniform: jacket (with the glass side windows), collar, epaulettes, buttons, emblem, coat tails,
sleeves and cuffs, trousers and loafers. Every builder returns pieces: (object, roblox part, weight spec).
Needs at_common, at_shapes, at_geo, at_look, at_rig loaded. Heights are given above the floor (H() converts).
"""
import math
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

MATS = {}


def _new(name, b, mat="uniform"):
    return b.build(name, get_col(), [MATS[mat]])


def merge(ob, d=1e-5):
    import bmesh
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=d)
    bm.to_mesh(ob.data)
    bm.free()


# ============================================================================ torso
# h: (half-width, front depth, back depth, centre y, superellipse exponent)
TORSO = Prof([
    (5.48, 0.30, 0.21, 0.22, 0.00, 2.1),
    (5.72, 0.265, 0.205, 0.21, 0.00, 2.0),     # the waist: as narrow as the concept's corset
    (5.95, 0.345, 0.30, 0.25, 0.01, 2.0),
    (6.20, 0.51, 0.44, 0.32, 0.03, 2.05),
    (6.45, 0.625, 0.49, 0.385, 0.05, 2.1),     # a lean chest pushing forward, fullest around the second button
    (6.70, 0.71, 0.465, 0.485, 0.065, 2.15),   # row, and a rounded, hunched upper back; the sides fill out under
    (6.92, 0.81, 0.42, 0.51, 0.065, 2.25),     # the arm so the chest runs into the sleeve without a notch
    (7.06, 0.88, 0.375, 0.485, 0.05, 2.5),     # broad, square shoulders: a near-level shoulder line from the
    (7.16, 0.885, 0.33, 0.42, 0.03, 2.5),      # collar out to the epaulettes, turning down over the sleeve heads
    (7.24, 0.83, 0.285, 0.34, 0.0, 2.35),
    (7.30, 0.69, 0.24, 0.27, -0.035, 2.2),
    (7.34, 0.44, 0.21, 0.22, -0.06, 2.0),
])


def torso_pt(phi, h, scale=1.0):
    """phi: 0 = his left side (+x), pi/2 = front (-y), pi = right side, 3pi/2 = back."""
    a, df, db, cy, p = TORSO(h)
    e = 2.0 / p
    c, s = math.cos(phi), math.sin(phi)
    x = a * sgnpow(c, e)
    dy = -df * abs(s) ** e if s >= 0 else db * abs(s) ** e
    return Vector((x * scale, cy + dy * scale, H(h)))


def torso_nrm(phi, h):
    P = torso_pt(phi, h)
    out = P - Vector((0, TORSO(h)[3], P.z))
    return num_normal(lambda u, v: torso_pt(u, v), phi, h, out)


def front_phi(x, h):
    lo, hi = 0.0, math.pi
    for _ in range(40):
        mid = (lo + hi) / 2
        if torso_pt(mid, h).x > x:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2


def back_phi(x, h):
    lo, hi = math.pi, 2 * math.pi
    for _ in range(40):
        mid = (lo + hi) / 2
        if torso_pt(mid, h).x < x:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2


def on_front(x, h, lift=0.0):
    ph = front_phi(x, h)
    n = torso_nrm(ph, h)
    return torso_pt(ph, h) + n * lift, n


def on_back(x, h, lift=0.0):
    ph = back_phi(x, h)
    n = torso_nrm(ph, h)
    return torso_pt(ph, h) + n * lift, n


# side windows: open from the waist (W_H0) up under the arm (W_H1), half-angle win_g(h) around each side.
# Widest at the waist (so the front panel is a narrow corset there), tapering to a point under the armpit.
W_H0, W_H1 = 5.79, 6.56
# |x| of the window's front edge (the white bodice is everything inside it) and of its back edge. The front edge
# on his right is the double-breasted flap edge carried down to the waist. Both run out to the side at the top,
# closing the window in a point under the arm, and the bottom closes in a point at the waist.
# Measured on the concept: from the front the white bodice runs out to about 0.7 of the half-width, so each window
# shows only as a slim curved sliver at the side; it wraps round under the arm and closes at about 6.45.
WIN_XF = Prof([(5.79, 0.22), (5.90, 0.225), (6.00, 0.25), (6.10, 0.283), (6.20, 0.335), (6.30, 0.425),
               (6.38, 0.53), (6.45, 0.635), (6.56, 0.71)])
WIN_XB = Prof([(5.79, 0.25), (6.00, 0.27), (6.20, 0.282), (6.30, 0.348), (6.40, 0.434), (6.47, 0.549),
               (6.52, 0.635), (6.56, 0.71)])


def win_g(h, back=False):
    if h <= W_H0 or h >= W_H1:
        return 0.0
    a, df, db, cy, p = TORSO(h)
    xe = (WIN_XB if back else WIN_XF)(h)[0]
    g = math.acos(min(1.0, (xe / a) ** (p / 2)))
    t = (h - W_H0) / (W_H1 - W_H0)
    return g * math.sqrt(ss(0.0, 0.07, t)) * math.sqrt(ss(1.0, 0.97, t))


def _smooth2d(pts, per=5):
    return [(p.x, p.y) for p in catmull([Vector((x, h, 0)) for x, h in pts], per)]


# ============================================================================ the sculpted jacket shell
# The jacket and both upper sleeves are one signed distance field: the torso's superellipse sections, smooth-joined
# to the sleeves (the blend only opens above the armpit, so the shoulder rounds over into the sleeve head in one
# surface while the arm hangs free of the side), the side windows cut through the shell to the lime body inside,
# and a neck opening sunk inside the collar.
_TH = np.linspace(5.25, 7.34, 210)
_TAB = {}


def _ssn(a, b, x):
    t = np.clip((x - a) / (b - a), 0.0, 1.0)
    return t * t * (3 - 2 * t)


def _torso_tab():
    if "T" not in _TAB:
        _TAB["T"] = np.array([TORSO(h) for h in _TH])
        _TAB["WH"] = np.linspace(W_H0, W_H1, 160)
        _TAB["XF"] = np.array([WIN_XF(h)[0] for h in _TAB["WH"]])
        _TAB["XB"] = np.array([WIN_XB(h)[0] for h in _TAB["WH"]])
    return _TAB["T"]


def torso_F(P, scale=1.0):
    """Approximate signed distance to the torso surface (scaled in about its centre line by `scale`)."""
    T = _torso_tab()
    h = P[:, 2] - FLOOR
    hc = np.clip(h, _TH[0], _TH[-1])
    a, df, db, cy, p = (np.interp(hc, _TH, T[:, i]) for i in range(5))
    dy = P[:, 1] - cy
    d = np.where(dy < 0, df, db) * scale
    a = a * scale
    x = np.abs(P[:, 0]) / a
    y = np.abs(dy) / d
    rho = (x ** p + y ** p) ** (1.0 / p)
    rr = np.maximum(rho, 1e-6)
    g = np.hypot((x / rr) ** (p - 1) / a, (y / rr) ** (p - 1) / d)
    dist = (rho - 1.0) / np.maximum(g, 1e-6)
    top = 7.345 - (1.0 - scale) * 0.25
    return np.maximum(dist, np.maximum(h - top, 5.27 - h))


def window_W(P):
    """Negative inside the side-window prisms (front edge at |x| = WIN_XF, back edge at WIN_XB)."""
    T = _torso_tab()
    h = P[:, 2] - FLOOR
    hc = np.clip(h, _TH[0], _TH[-1])
    a = np.interp(hc, _TH, T[:, 0])
    cy = np.interp(hc, _TH, T[:, 3])
    hw = np.clip(h, W_H0, W_H1)
    xf = np.interp(hw, _TAB["WH"], _TAB["XF"])
    xb = np.interp(hw, _TAB["WH"], _TAB["XB"])
    close = (a + 0.15) * (1.0 - _ssn(W_H0, W_H0 + 0.10, h))      # closes to a point at the waist
    s_ = np.where(P[:, 1] < cy, xf, xb) + close - np.abs(P[:, 0])
    return np.maximum(s_, np.maximum(W_H0 - h, h - W_H1))


def sleeve_path(side):
    """Upper sleeve centre line and (front-to-back, side-to-side) radii: a round sleeve head capping the end of
    the shoulder, tapering evenly to the elbow. The sleeve is about as deep as it is wide (the concept's upper arm
    is a slim, even tube), and it is centred under the shoulder, not set behind it."""
    B = all_bones()
    sd = "Left" if side > 0 else "Right"
    S, E = Vector(B[sd + "UpperArm"][0]), Vector(B[sd + "UpperArm"][1])
    dU = (E - S).normalized()
    cU = S.lerp(E, 0.5) + Vector((0.012 * side, 0.0, 0))
    S = S + dU * 0.06               # start a little down the arm, so the cap rounds off at the shoulder line
    ts_ = [0.0, 0.04, 0.10, 0.18, 0.28, 0.40, 0.53, 0.66, 0.78, 0.89, 0.96, 1.0]
    rd = [0.150, 0.188, 0.200, 0.197, 0.186, 0.175, 0.168, 0.166, 0.167, 0.168, 0.168, 0.167]
    rl = [0.150, 0.190, 0.203, 0.198, 0.185, 0.172, 0.164, 0.163, 0.165, 0.167, 0.167, 0.166]
    bump = [math.exp(-((t - 0.14) / 0.12) ** 2) for t in ts_]
    rl = [r + 0.012 * bb for r, bb in zip(rl, bump)]
    pts = [_bez(S, cU, E, t) for t in ts_]
    pts[-1] = E + dU * 0.02
    return pts, rd, rl


def sleeve_cones(side):
    pts, rd, rl = sleeve_path(side)
    out = []
    for i in range(len(pts) - 1):
        a_, b_ = pts[i], pts[i + 1]
        ax = (b_ - a_).normalized()
        lat = Vector((side, 0, 0))
        lat = (lat - ax * lat.dot(ax)).normalized()
        q = 0.5 * (rd[i] / rl[i] + rd[i + 1] / rl[i + 1])
        out.append(RoundCone(tuple(a_), tuple(b_), rd[i], rd[i + 1], squash=(tuple(lat), q)))
    # the sleeve head: a sculpted deltoid capping the arm under the end of the shoulder. It is drawn out along
    # the arm (not a ball), fullest at the top and tapering into the upper sleeve, as in the concept
    B = all_bones()
    sd = "Left" if side > 0 else "Right"
    S, E = Vector(B[sd + "UpperArm"][0]), Vector(B[sd + "UpperArm"][1])
    ax = (E - S).normalized()
    lat = Vector((side, 0, 0))
    lat = (lat - ax * lat.dot(ax)).normalized()
    dep = ax.cross(lat).normalized()
    R = np.array([tuple(lat), tuple(dep), tuple(ax)]).T
    out.append(Ellipsoid(tuple(S + Vector((0.095 * side, -0.05, 0.012)) + ax * 0.02), (0.207, 0.218, 0.31), R))
    return out


SLEEVE_HEAD_K = 0.12     # the sleeve head melts into the sleeve below it (no crease where they meet)


def sleeve_sdf(P, side):
    """Distance to the upper sleeve: the chain of cones, smoothly joined to the sleeve head (the last shape)."""
    cs = sleeve_cones(side)
    d = np.full(len(P), 9.0)
    for c in cs[:-1]:
        d = np.minimum(d, c.sdf(P))
    return smin(d, cs[-1].sdf(P), SLEEVE_HEAD_K)


def collar_frame():
    """Collar base centre, axis (tipped forward partway toward the slanting neck) and forward direction."""
    dN = (NECK1 - NECK0).normalized()
    A = (Vector((0, 0, 1)) * 0.55 + dN * 0.45).normalized()
    fwd = Vector((0, -1, 0))
    fwd = (fwd - A * fwd.dot(A)).normalized()
    return NECK0 + A * 0.065, A, fwd       # the collar base sits on the jacket; the neck starts deeper


def neck_well():
    c0, A, fwd = collar_frame()
    return RoundCone(tuple(c0 - A * 0.10), tuple(c0 + A * 0.45), 0.205, 0.215, squash=(tuple(fwd), 1.09))


JACKET = {}


def _grid_axes(f):
    return [f.lo[d] + f.h * np.arange(f.n[d]) for d in range(3)]


def build_jacket_shell():
    vs = 0.0095
    lo, hi = (-1.42, -0.66, H(5.22)), (1.42, 0.80, H(7.44))
    ft = Field(lo, hi, vs)
    xs, ys, zs = _grid_axes(ft)
    X, Y = np.meshgrid(xs, ys, indexing="ij")
    Ft = np.empty(tuple(ft.n), np.float32)
    for k, z in enumerate(zs):
        P = np.stack([X.ravel(), Y.ravel(), np.full(X.size, z)], axis=1)
        Ft[:, :, k] = torso_F(P).reshape(X.shape)
    fa = Field(lo, hi, vs)
    for side in (1, -1):
        cs = sleeve_cones(side)
        for c in cs[:-1]:
            fa.add(c)
        fa.add(cs[-1], k=SLEEVE_HEAD_K)
    Fa = fa.F
    K = (0.20 * _ssn(6.50, 7.00, zs - FLOOR))[None, None, :].astype(np.float32)
    hm = np.maximum(K - np.abs(Ft - Fa), 0) / np.maximum(K, 1e-6)
    F = np.minimum(Ft, Fa) - hm * hm * K * 0.25
    # the side windows: cut through the shell down to the lime body (0.84 of the torso), torso only
    for k, z in enumerate(zs):
        h = z - FLOOR
        if h < W_H0 - 0.03 or h > W_H1 + 0.03:
            continue
        P = np.stack([X.ravel(), Y.ravel(), np.full(X.size, z)], axis=1)
        cut = np.maximum(np.maximum(window_W(P), -torso_F(P, 0.84)), torso_F(P) - 0.03).reshape(X.shape)
        F[:, :, k] = smax(F[:, :, k], -cut, 0.012)
    ft.F = F.astype(np.float32)
    ft.sub(neck_well(), k=0.012)
    JACKET["field"] = ft

    def cells(C):
        # the window lining runs right up to the window's edge, so its edge lies under the frame's piping
        W = window_W(C)
        lin = (W < -0.004) & (torso_F(C) < 0.0)
        # the neck well stays white: its own depth shades it, with no jagged colour edge to show inside the collar
        return ["lining" if l_ else "white" for l_ in lin]
    ob = sdf_object("p_jacket", ft, cells, tris=8500, relax=7)
    # weights: torso chain, plus the sleeve chain where the surface belongs to a sleeve (blended over the
    # shoulder seam), so the shoulder rounds and stretches instead of tearing
    T = bone_table()
    co = np.array([tuple(v.co) for v in ob.data.vertices])
    ftv = torso_F(co)
    fav = {}
    for side in (1, -1):
        fav[side] = sleeve_sdf(co, side)
    groups = {}
    for i, v in enumerate(ob.data.vertices):
        p = v.co
        side = 1 if p.x >= 0 else -1
        wa = ss(-0.05, 0.05, float(ftv[i] - fav[side][i]))
        w = {g: x * (1 - wa) for g, x in chain_w(p, ["LowerTorso", "UpperTorso", "Neck"], T, {"default": 0.28}).items()}
        if wa > 1e-4:
            sd = "Left" if side > 0 else "Right"
            cw = chain_w(p, ["UpperTorso", sd + "UpperArm", sd + "LowerArm"], T, {"UpperArm": 0.16, "LowerArm": 0.12})
            for g, x in cw.items():
                w[g] = w.get(g, 0.0) + x * wa
        for g, x in w.items():
            if x < 1e-4:
                continue
            vg = groups.get(g) or ob.vertex_groups.get(g) or ob.vertex_groups.new(name=g)
            groups[g] = vg
            vg.add([i], x, "REPLACE")
    return ob


def snap(pts, lift=0.009, iters=4):
    """Pull points onto the sculpted jacket surface and lift them off it along its normal."""
    f = JACKET["field"]
    co = f.project(np.array([tuple(p) for p in pts]), iters=iters)
    n = field_normals(f, co)
    return [Vector(tuple(c + nn * lift)) for c, nn in zip(co, n)]


def catmull_closed(pts, per=5):
    """Smooth closed curve through pts (the last point joins back to the first), without a repeated end."""
    n = len(pts)
    c = catmull([pts[-1]] + list(pts) + [pts[0], pts[1]], per)
    return c[per:per + n * per]


def armhole_seam(side):
    """The armhole seam: a closed loop round the top of the arm along the valley where the shoulder turns into the
    sleeve (where the torso's and the sleeve's surfaces cross), running down through the armpit to the top point of
    the side window. Its top passes under the epaulette. Returns (loop, front points, back points), each crossing
    point as (h, Vector)."""
    base = 0.0 if side > 0 else math.pi
    fr, bk = [], []
    for h in np.arange(6.70, 7.30, 0.02):
        ph = base + np.linspace(-1.2, 1.2, 721)
        P = np.array([tuple(torso_pt(q, h)) for q in ph])
        i = np.where(sleeve_sdf(P, side) < 0)[0]
        if len(i) == 0:
            continue
        a_, b_ = Vector(tuple(P[i.min()])), Vector(tuple(P[i.max()]))
        f_, k_ = (a_, b_) if a_.y < b_.y else (b_, a_)
        fr.append((h, f_))
        bk.append((h, k_))
    top = torso_pt(base, W_H1)
    loop = [top] + [p for _, p in fr] + [p for _, p in bk[::-1]]
    return loop, fr, bk


def _at_h(pts, h):
    """Point of a (h, Vector) list at height h (linear)."""
    for (h0, p0), (h1, p1) in zip(pts, pts[1:]):
        if h0 <= h <= h1:
            return p0.lerp(p1, (h - h0) / (h1 - h0))
    return pts[0][1] if h < pts[0][0] else pts[-1][1]


def build_torso():
    pieces = []
    pieces.append((build_jacket_shell(), "Torso", "pre"))

    # ---- trim on the jacket: one connected piping network. Each side window is framed; its top point is where the
    # armhole seam (from the epaulette's foot round the arm and back) comes down; the back yoke ends on the armhole
    # seams; the double-breasted front edge runs from the collar's front edge and merges into his right window's
    # frame, and the coat's front edge carries on down from the frame's bottom corner.
    t = Rigid()
    lift = lambda ph, h, d=0.009: torso_pt(ph, h) + torso_nrm(ph, h) * d
    hs_w = np.linspace(W_H0, W_H1, 40)
    seams = {}
    for side in (1, -1):
        if side > 0:
            fe, be = (lambda h: win_g(h)), (lambda h: -win_g(h, True))
        else:
            fe, be = (lambda h: math.pi - win_g(h)), (lambda h: math.pi + win_g(h, True))
        loop = [lift(fe(h), h) for h in hs_w] + [lift(be(h), h) for h in hs_w[::-1][1:-1]]
        tube(t, loop, 0.026, n=7, closed=True, cell="lime")
        # two lime ribs on the glass inside the window, following its shape and rising into the frame's points
        for fr_ in (0.36, 0.68):
            rib = []
            for h in np.linspace(W_H0, W_H1, 24):
                u = (h - W_H0) / (W_H1 - W_H0)
                gf, gb = win_g(h), win_g(h, True)
                ang = (-gb + (gf + gb) * fr_) if side > 0 else (math.pi + gb - (gf + gb) * fr_)
                rib.append(torso_pt(ang, h, 1.0 - 0.075 * math.sin(math.pi * u) ** 0.5))
            tube(t, rib, 0.012, n=5, cell="lime")
        # the armhole seam: from the foot of the epaulette down the front of the arm to the window's top point, then
        # up the back of the arm to the epaulette again; both ends run into the piping round the epaulette's foot
        sl, fr, bk = armhole_seam(side)
        seams[side] = (fr, bk)
        pts = snap(catmull_closed(sl, 3), iters=12)
        pts[0] = lift(fe(W_H1), W_H1)
        ins = [i for i, p in enumerate(pts) if ep_inside(p, side)]
        ia, ib = min(ins), max(ins)
        foot = ep_base_loop(side)

        def to_foot(p_out, p_in):
            lo_, hi_ = 0.0, 1.0           # the crossing of the board's outline, then the nearest point of its piping
            for _ in range(24):
                m_ = (lo_ + hi_) * 0.5
                lo_, hi_ = (lo_, m_) if ep_inside(p_out.lerp(p_in, m_), side) else (m_, hi_)
            c_ = p_out.lerp(p_in, lo_)
            return min(foot, key=lambda q: (q.x - c_.x) ** 2 + (q.y - c_.y) ** 2)
        path = [to_foot(pts[ib + 1], pts[ib])] + pts[ib + 1:] + pts[:ia] + [to_foot(pts[ia - 1], pts[ia])]
        tube(t, path, 0.021, n=6, cell="lime", step=0.04)
    # back yoke: an arch across the shoulder blades, from one armhole seam to the other
    H_YE, RISE = 6.84, 0.28
    e = _at_h(seams[1][1], H_YE)
    x_e = e.x
    xs = np.linspace(-x_e, x_e, 31)
    tube(t, snap([on_back(x, H_YE + RISE * (1 - (x / x_e) ** 2))[0] for x in xs], iters=12), 0.022, n=6, cell="lime")
    JACKET["flap_end"] = (lift(math.pi - win_g(6.32), 6.32))
    h_c = W_H0 + 0.07 * (W_H1 - W_H0)            # the window's front edge turns into its bottom here
    JACKET["corner_R"] = lift(math.pi - win_g(h_c), h_c)
    # buttons: two columns of four, converging to the waist
    for h, dx in ((6.55, 0.245), (6.27, 0.175), (6.00, 0.13), (5.81, 0.115)):
        for s in (1, -1):
            P, N = on_front(s * dx, h)
            dome(t, P, N, 0.045, 0.032, n=12, cell="gold")
    # chest emblem (three-leaf sprout) and the gold name bar
    P, N = on_front(0.39, 6.85)
    up = (Vector((0, 0, 1)) - N * N.z).normalized()
    for ang, L in ((0, 0.165), (44, 0.135), (-44, 0.135)):      # the concept's emblem is a bold sprout
        D = Quaternion(N, math.radians(ang)) @ up
        leaf3d(t, P - up * 0.02, D, N, L, 0.05, cell="lime")
    P, N = on_front(0.37, 6.67)
    S = N.cross(Vector((0, 0, 1))).normalized()
    loft(t, [P + N * 0.008 - S * 0.13, P + N * 0.008 + S * 0.13], [(0.016, 0.03)] * 2, hints=N, n=16, p=3.2,
         cap0="round", cap1="round", uv=uvrect("gold"))
    pieces.append((_new("p_jacket_trim", t), "Trim", "spine"))

    # ---- glass torso core seen through the windows
    g = Rigid()
    hs_c = np.linspace(5.58, 6.64, 18)
    rings = [[torso_pt(2 * math.pi * k / 48, h, 0.915) for k in range(48)] for h in hs_c]
    rings_grid(g, rings, "glass", closed=True, centers=[Vector((0, TORSO(h)[3], H(h))) for h in hs_c])
    pieces.append((_new("p_core", g, "glass"), "Glass", "spine"))

    # ---- collar: a stand-up collar open at the front, piped along the top and down the front edges
    # centred on the neck and tipped forward with it, rising out of the neck opening sunk in the jacket's top
    c = Rigid()
    c0, A, fwd = collar_frame()
    sx_ = Vector((1, 0, 0))
    HC = 0.27
    c1 = c0 + A * HC
    ts = [-0.45, 0.0, 0.2, 0.4, 0.6, 0.8, 1.0]      # the base (tt < 0) sinks into the jacket, sealing the neck well
    M = 30

    def cpt(tt, j, inner):
        g_ = 0.05 + 0.53 * max(tt, 0.0)            # a V at the front, closed at the foot, opening to let the neck out
        a = g_ + (2 * math.pi - 2 * g_) * j / M
        cc = c0.lerp(c1, tt)
        tp_, tn_ = max(tt, 0.0), max(-tt, 0.0)
        rx = 0.255 + 0.04 * tp_ + 0.02 * tn_ - (0.035 if inner else 0.0)
        ry = 0.235 + 0.035 * tp_ + 0.02 * tn_ - (0.035 if inner else 0.0)
        # the top dips at the front and back; the sunk base dips at the front too, following the chest down, so
        # no gap opens between the collar and the jacket where the chest falls away
        dz = (-0.10 * tp_ - 0.10 * tn_) * ((1 + math.cos(a)) / 2) ** 1.5 - 0.07 * tp_ * ((1 - math.cos(a)) / 2) ** 2
        return cc + sx_ * (rx * math.sin(a)) + fwd * (ry * math.cos(a)) + A * dz
    outer = [[cpt(tt, j, False) for j in range(M + 1)] for tt in ts]
    inner = [[cpt(tt, j, True) for j in range(M + 1)] for tt in ts]
    cen = [c0.lerp(c1, tt) for tt in ts]
    rings_grid(c, outer, "white", closed=False, centers=cen)
    rings_grid(c, inner, "white", closed=False, centers=cen, inward=True)
    rings_grid(c, [outer[-1], inner[-1]], "white", closed=False, ref=(0, 0, 1))
    for j in (0, M):
        strip = [[outer[i][j], inner[i][j]] for i in range(len(ts))]
        mid = (outer[3][j] + inner[3][j]) * 0.5
        front = c0.lerp(c1, 0.5) + fwd * 0.3
        rings_grid(c, strip, "white", closed=False, ref=front - mid)
    mid = lambda p, q: (p + q) * 0.5
    i0 = ts.index(0.0)
    # where his right front edge runs into the chest: the edge's piping ends there, and the double-breasted front
    # edge starts from the same point
    fj = JACKET["field"]
    edge = lambda tt: mid(cpt(tt, M, False), cpt(tt, M, True))
    lo_, hi_ = ts[0], 0.0
    for _ in range(30):
        m_ = (lo_ + hi_) * 0.5
        if fj.sample(np.array([tuple(edge(m_))]))[0] < 0:
            lo_ = m_
        else:
            hi_ = m_
    Pc = edge(hi_)
    # piping: up his left front edge from the foot of the V, round the top, and down his right front edge to the chest
    path = [mid(outer[i][0], inner[i][0]) for i in range(i0, len(ts))]
    path += [mid(outer[-1][j], inner[-1][j]) + Vector((0, 0, 0.008)) for j in range(1, M)]
    path += [mid(outer[i][M], inner[i][M]) for i in range(len(ts) - 1, i0 - 1, -1)] + [Pc]
    tube(c, path, 0.023, n=6, cell="lime", step=0.04)
    pieces.append((_new("p_collar", c), "Torso", "collar"))
    # the double-breasted front edge, carrying on from the collar's edge piping across to his right and down into the
    # frame of his right window
    hc_ = Pc.z - FLOOR
    flap = [Pc] + snap([on_front(x, h)[0] for x, h in ((-0.03, 7.03), (-0.10, 6.93), (-0.25, 6.77), (-0.345, 6.66),
                                                        (-0.378, 6.52), (-0.405, 6.40)) if h < hc_ - 0.06]) \
        + [JACKET["flap_end"]]
    tf = Rigid()
    tube(tf, catmull(flap, 6), 0.023, n=6, cell="lime", step=0.03)
    pieces.append((_new("p_flap", tf), "Trim", "spine"))
    return pieces


def surface_hit(objs, x, y, z0=10.0, d=(0, 0, -1)):
    """Highest hit going down (or along d) from (x, y, z0) on any of objs."""
    best = None
    for ob in objs:
        bvh = BVHTree.FromPolygons([tuple(v.co) for v in ob.data.vertices], [tuple(p.vertices) for p in ob.data.polygons])
        loc, nrm, idx, dist = bvh.ray_cast(Vector((x, y, z0)), Vector(d))
        if loc is not None and (best is None or dist < best[3]):
            best = (loc, nrm, idx, dist)
    return best


EP_Y = 0.12
# the board's plan: stations along x (out from the collar) and its half-width front to back at each; the outer end is
# capped with a rounded tip reaching EP_CAP further out
EP_XS = np.linspace(0.46, 1.01, 14)
EP_RX = [0.10, 0.135, 0.150] + [0.155] * 7 + [0.15, 0.135, 0.105, 0.06]
EP_CAP = 0.035
EP_OUT, EP_IN = 0.026, 0.008       # where the board meets the jacket, beyond its outer and inner end rings


def ep_plan(side, per=3):
    """The line round the foot of the epaulette, where it meets the jacket, as a smooth closed loop of (x, y): along
    the front edge, round the outer tip, back along the back edge and across the inner end."""
    xs, rx = EP_XS, EP_RX
    arc = np.linspace(-math.pi / 2, math.pi / 2, 9)[1:-1]
    pts = [(x, EP_Y - r) for x, r in zip(xs, rx)]
    pts += [(xs[-1] + EP_OUT * math.cos(a), EP_Y + rx[-1] * math.sin(a)) for a in arc]
    pts += [(x, EP_Y + r) for x, r in zip(xs[::-1], rx[::-1])]
    pts += [(xs[0] - EP_IN * math.cos(a), EP_Y - rx[0] * math.sin(a)) for a in arc]
    c = catmull_closed([Vector((x * side, y, 0)) for x, y in pts], per)
    return [(v.x, v.y) for v in c]


def ep_inside(p, side):
    """Is p, a point on the jacket, under the epaulette (inside its footprint seen from above, and on the top of the
    shoulder rather than further down the arm)?"""
    x = p.x * side
    if x < EP_XS[0] - EP_IN or x > EP_XS[-1] + EP_OUT:
        return False
    r = float(np.interp(min(max(x, EP_XS[0]), EP_XS[-1]), EP_XS, EP_RX))
    if x > EP_XS[-1]:
        r *= math.sqrt(max(0.0, 1 - ((x - EP_XS[-1]) / EP_OUT) ** 2))
    if abs(p.y - EP_Y) >= r:
        return False
    z = _surface_z(p.x, p.y)
    return z is not None and p.z > z - 0.06


def ep_base_loop(side):
    """The foot of the epaulette as a closed 3D loop lying on the jacket (its piping runs along it)."""
    return [Vector((x, y, (_surface_z(x, y) or H(7.0)) + 0.005)) for x, y in ep_plan(side)]


def _surface_z(x, y, lo=6.6, hi=7.42):
    """Height of the jacket's surface straight below (x, y), from the jacket's distance field, or None."""
    f = JACKET["field"]
    zs = np.arange(H(hi), H(lo), -0.004)
    v = f.sample(np.stack([np.full(len(zs), x), np.full(len(zs), y), zs], axis=1))
    i = np.where(v < 0)[0]
    if len(i) == 0:
        return None
    k = i[0]
    if k == 0:
        return float(zs[0])
    return float(zs[k - 1] + (zs[k] - zs[k - 1]) * v[k - 1] / (v[k - 1] - v[k]))


def build_epaulettes(objs):
    """Stiff shoulder boards lying on the shoulders: piped all round their foot, two gold studs at the outer end. Each
    cross-section follows the shoulder's curve from front to back, so the board sits down on the shoulder along both
    edges instead of standing off it like a shelf; along its length it stays a little stiffer than the shoulder."""
    pieces = []
    TH = 0.042                                       # half thickness
    NA = 16
    angs = [2 * math.pi * k / NA for k in range(NA)]
    vs = [sgnpow(math.cos(a), 2 / 3.2) for a in angs]       # across the board (front to back)
    ws = [sgnpow(math.sin(a), 2 / 3.2) for a in angs]       # through it (bottom to top)
    for side in (1, -1):
        b = Rigid()
        xs, rx = EP_XS, EP_RX
        vq = np.linspace(-1, 1, 9)
        Z = np.array([[(_surface_z(x * side, EP_Y + v * r) or H(7.0)) for v in vq] for x, r in zip(xs, rx)])
        zc = Z[:, 4]
        zc = np.array([zc[max(0, i - 1):i + 2].mean() for i in range(len(zc))])
        zt = zc.max()
        line = 0.88 * zc + 0.12 * (zt - 0.12 * (xs - xs[0]))       # a touch stiffer than the shoulder along x

        def pt(i, v, w):
            dz = np.interp(v, vq, Z[i]) - Z[i, 4]                    # the shoulder's fall-off front and back
            return Vector((xs[i] * side, EP_Y + v * rx[i], line[i] + dz + TH * 0.40 + w * TH))
        rings = [[pt(i, v, w) for v, w in zip(vs, ws)] for i in range(len(xs))]
        cen = [Vector((x * side, EP_Y, line[i] + TH * 0.40)) for i, x in enumerate(xs)]
        ids = rings_grid(b, rings, "white", closed=True, centers=cen)
        for end, out in ((0, Vector((-side, 0, 0))), (-1, Vector((side, 0, 0)))):
            c_ = cen[end] + out * (0.0 if end == 0 else EP_CAP)
            pole = b.add_v(c_)
            ring = ids[end]
            for k in range(NA):
                b.add_f(_orient(b, [ring[k], ring[(k + 1) % NA], pole], out), uv4("white", 3))
        # piping round the foot of the board, where it meets the jacket (the armhole seam runs into it)
        tube(b, ep_base_loop(side), 0.018, n=5, closed=True, cell="lime", step=0.04)
        for i in (8, 11):
            P = pt(i, 0.0, 1.0)
            T = (pt(i + 1, 0.0, 1.0) - pt(i - 1, 0.0, 1.0)).normalized()
            N = T.cross(Vector((0, 1, 0))).normalized()
            if N.z < 0:
                N = -N
            dome(b, P, N, 0.040, 0.030, n=12, cell="gold")
        pieces.append((_new("p_epaulette_" + ("L" if side > 0 else "R"), b), "Trim", ("epaulette", side)))
    return pieces


# ============================================================================ arms
def _bez(a, c, b, t):
    return a * ((1 - t) ** 2) + c * (2 * t * (1 - t)) + b * (t * t)


def build_arms():
    """The forearms and cuffs (the upper sleeves are part of the sculpted jacket shell). The forearm swells below
    the elbow ring, bows a little forward and narrows into an angled, turned-back cuff."""
    pieces = []
    B = all_bones()
    for side in (1, -1):
        sd = "Left" if side > 0 else "Right"
        S, E = Vector(B[sd + "UpperArm"][0]), Vector(B[sd + "UpperArm"][1])
        W = Vector(B[sd + "LowerArm"][1])
        dU, dF = (E - S).normalized(), (W - E).normalized()
        b = Rigid()
        torus(b, E, (dU + dF).normalized(), 0.172, 0.028, nu=28, nv=8, uv=uvrect("lime"))

        def axis_at(h):
            t = (H(h) - E.z) / (W.z - E.z)
            return E + (W - E) * t
        Ct, Cb = axis_at(3.98), axis_at(3.56)       # the cuff ends just below the wrist, clear of the thumb
        # forearm: swells below the elbow, bows slightly forward, then narrows into the cuff
        cF = E.lerp(Ct, 0.5) + Vector((0.03 * side, -0.045, 0))        # bowed out and forward
        ft = [0.0, 0.08, 0.2, 0.35, 0.5, 0.65, 0.8, 0.92, 1.0]
        fr = [(0.166, 0.158), (0.174, 0.164), (0.184, 0.172), (0.194, 0.180), (0.201, 0.187),
              (0.205, 0.192), (0.205, 0.192), (0.200, 0.188), (0.196, 0.184)]
        fpts = [_bez(E - dF * 0.03, cF, Ct + dF * 0.10, t) for t in ft]
        loft(b, fpts, fr, hints=Vector((0, 1, 0)), n=24, cap0=None, cap1=None, uv=uvrect("white"))
        # turned-back cuff, its top edge slanting up on the outside
        lat = Vector((side, 0, 0))
        lat = (lat - dF * lat.dot(dF)).normalized()
        u = dF.cross(lat)
        n = 32
        TILT = 0.16

        def cring(t, r, extra=0.0):
            c = Ct.lerp(Cb, t) + dF * extra
            return [c + (lat * math.cos(2 * math.pi * k / n) + u * math.sin(2 * math.pi * k / n)) * r
                    - dF * (TILT * (1 - t) * math.cos(2 * math.pi * k / n)) for k in range(n)]
        R0, R1 = 0.232, 0.238
        rings = [cring(0.0, R0 * 0.86, 0.06), cring(0.0, R0 * 0.86), cring(0.0, R0 - 0.01), cring(0.04, R0), cring(0.2, R0 + 0.003),
                 cring(0.5, R0 + 0.006), cring(0.8, R1 - 0.002), cring(0.96, R1), cring(1.0, R1 - 0.01), cring(1.0, R1 * 0.86),
                 cring(1.0, R1 * 0.86, -0.06)]
        cts = [Ct, Ct, Ct, Ct.lerp(Cb, 0.04), Ct.lerp(Cb, 0.2), Ct.lerp(Cb, 0.5), Ct.lerp(Cb, 0.8), Ct.lerp(Cb, 0.96), Cb, Cb, Cb]
        rings_grid(b, rings, "white", closed=True, centers=cts)
        tube(b, cring(0.0, R0 * 0.95), 0.025, n=8, closed=True, cell="lime")
        tube(b, cring(1.0, R1 * 0.95), 0.025, n=8, closed=True, cell="lime")
        P = Ct.lerp(Cb, 0.3) + lat * (R0 + 0.004) - dF * (TILT * 0.7)
        dome(b, P, lat, 0.038, 0.028, n=12, cell="gold")
        pieces.append((_new("p_arm_" + sd[0], b), "Arms", ("arm", side)))
    return pieces


# ============================================================================ coat tails
# h: (half-width, front depth, back depth, centre y)
SKIRT = Prof([
    (3.55, 0.70, 0.49, 0.30, 0.03),
    (3.90, 0.70, 0.48, 0.30, 0.03),
    (4.20, 0.70, 0.465, 0.30, 0.03),
    (4.50, 0.69, 0.43, 0.295, 0.03),          # the front panels angle forward toward their long points;
    (4.80, 0.665, 0.37, 0.29, 0.025),          # the back tails stand a little off the seat
    (5.05, 0.615, 0.295, 0.28, 0.02),          # the panels flare out from the waist like a stiff peplum, out to
    (5.30, 0.53, 0.275, 0.27, 0.015),          # about 0.75 studs at the hem corners (the concept's width), and
    (5.50, 0.45, 0.255, 0.26, 0.01),           # barely deepen, so they read as flaring panels, not round hips
    (5.76, 0.30, 0.215, 0.225, 0.00),
])
SK_TOP = 5.76
SK_E = 2 / 2.5        # broad front and back faces that turn smoothly round the sides
# the front seam carries on from the double-breasted edge (to his right of centre); below GAP_H it opens a little
SEAM_X = Prof([(3.50, -0.10), (5.00, -0.12), (5.35, -0.165), (5.76, -0.20)])
GAP_H, GAP_A = 5.30, 0.17        # the front opens in a narrow inverted V down to two pointed panel tips
VENT_H, VENT_A = 4.80, 0.053     # the back vent
HEM_FRONT, HEM_SIDE, HEM_BACK = 3.95, 4.58, 3.78
HEM_FRONT_L = 3.75             # the overlapping panel (his left) hangs lower than the under panel
TH_SIDE = 1.50
SK_THICK = 0.034


def sk_gap(h):
    return 0.0 if h >= GAP_H else GAP_A * (GAP_H - h) / (GAP_H - HEM_FRONT_L)


def sk_vent(h):
    return 0.0 if h >= VENT_H else VENT_A * (VENT_H - h) / (VENT_H - HEM_BACK)


def seam_theta(h):
    a = SKIRT(h)[0]
    r = min(0.999, abs(SEAM_X(h)[0]) / a) ** (1 / SK_E)
    return math.asin(r)


def skirt_pt(theta, h, side, off=0.0):
    """theta: 0 = front centre, pi/2 = his side, pi = back centre (negative crosses to the other side).
    side +1 = the panel on his left."""
    a, df, db, cy = SKIRT(h)
    sx, cx = math.sin(theta), math.cos(theta)
    x = a * sgnpow(sx, SK_E) * side
    y = cy - df * abs(cx) ** SK_E if cx >= 0 else cy + db * abs(cx) ** SK_E
    nn = Vector((x / a, (y - cy) / (df if cx >= 0 else db), 0))
    nn = nn.normalized() if nn.length > 1e-9 else Vector((0, -1, 0))
    flare = 0.07 * ss(5.3, 4.5, h)      # the stiff panels kick out toward the hem (the back tails much less)
    if cx < 0:
        flare *= 1.0 - 0.7 * (-cx)
    return Vector((x, y, H(h))) + nn * (flare + off)


def _th_range(h, side):
    """The panel spans theta from its front edge to the back vent. His left panel wraps past the centre to the
    seam on his right; his right panel starts at the seam."""
    t0 = seam_theta(h)
    start = (-t0 + sk_gap(h)) if side > 0 else (t0 + sk_gap(h))
    return start, math.pi - sk_vent(h)


def _xs(theta):
    return sgnpow(math.sin(theta), SK_E)


def hem_at(theta, th_front, side=-1):
    """The hem runs in straight diagonals as seen from the front and the back (linear in the sideways x), so the
    panels meet the sides in sharp corners: front tip -> side corner -> back tip."""
    xs = _xs(TH_SIDE)
    if theta <= TH_SIDE:
        x0 = _xs(th_front)
        t = min(1.0, max(0.0, (_xs(theta) - x0) / (xs - x0)))
        hf = HEM_FRONT_L if side > 0 else HEM_FRONT
        return hf + (HEM_SIDE - hf) * t
    xb = _xs(math.pi - VENT_A)
    t = min(1.0, max(0.0, (xs - _xs(theta)) / (xs - xb)))
    return HEM_SIDE + (HEM_BACK - HEM_SIDE) * t


def _column(u, side):
    """Bottom height of the column u (found by fixed-point iteration, since the hem depends on theta)."""
    hb = 4.2
    for _ in range(6):
        a_, b_ = _th_range(hb, side)
        hb = hem_at(a_ + u * (b_ - a_), a_, side)
    return hb


def _sk(u, v, side, off, hb):
    h = SK_TOP + (hb - SK_TOP) * v
    a_, b_ = _th_range(h, side)
    return skirt_pt(a_ + u * (b_ - a_), h, side, off)


def build_skirt():
    b = Rigid()
    us = list(np.linspace(0, 1, 34))
    vs = list(np.linspace(0, 1, 20))
    cen = [Vector((0, 0.03, H(SK_TOP + (4.2 - SK_TOP) * v))) for v in vs]
    mid = lambda p, q: (p + q) * 0.5
    for side in (1, -1):
        hbs = [_column(u, side) for u in us]
        outer = [[_sk(u, v, side, 0.0, hb) for u, hb in zip(us, hbs)] for v in vs]
        inner = [[_sk(u, v, side, -SK_THICK, hb) for u, hb in zip(us, hbs)] for v in vs]
        rings_grid(b, outer, "white", closed=False, centers=cen)
        rings_grid(b, inner, "lining", closed=False, centers=cen, inward=True)
        rings_grid(b, [outer[-1], inner[-1]], "lining", closed=False, ref=(0, 0, -1))
        hgt = lambda i, j: SK_TOP + (hbs[j] - SK_TOP) * vs[i]
        open_f = [i for i in range(len(vs)) if sk_gap(hgt(i, 0)) > 0]
        open_b = [i for i in range(len(vs)) if sk_vent(hgt(i, -1)) > 0]
        rows_f = [open_f[0] - 1] + open_f
        rows_b = [open_b[0] - 1] + open_b
        rings_grid(b, [[outer[i][0], inner[i][0]] for i in rows_f], "lining", closed=False, ref=(-side, -0.6, 0))
        rings_grid(b, [[outer[i][-1], inner[i][-1]] for i in rows_b], "lining", closed=False, ref=(-side, 0.6, 0))
        # piping: down the front edge, along the hem, up the vent
        path = [mid(outer[i][0], inner[i][0]) for i in rows_f]
        path += [mid(outer[-1][j], inner[-1][j]) for j in range(1, len(us) - 1)]
        path += [mid(outer[i][-1], inner[i][-1]) for i in reversed(rows_b)]
        tube(b, path, SK_THICK * 0.62, n=6, cell="lime", step=0.05)
    # the jacket's front edge carries on from the bottom front corner of his right window's frame, down the seam to
    # where the coat opens
    pts = [JACKET["corner_R"]] + [skirt_pt(seam_theta(h), h, -1, 0.008) for h in np.linspace(SK_TOP, GAP_H, 12)]
    tube(b, catmull(pts, 3), 0.022, n=6, cell="lime")
    # half-belt on the back with two gold buttons
    def back_pt(s, h, off):
        return skirt_pt(math.pi - abs(s) * 0.75, h, 1 if s >= 0 else -1, off)
    ss_ = list(np.linspace(-1, 1, 17))
    hs = [5.66, 5.70, 5.75, 5.80]
    top = [[back_pt(s, h, 0.04) for s in ss_] for h in hs]
    rings_grid(b, top, "white", closed=False, ref=(0, 1, 0))
    base = [[back_pt(s, h, 0.004) for s in ss_] for h in hs]
    rings_grid(b, [top[0], base[0]], "white", closed=False, ref=(0, 0, -1))
    rings_grid(b, [top[-1], base[-1]], "white", closed=False, ref=(0, 0, 1))
    for j, sgn in ((0, -1), (-1, 1)):
        rings_grid(b, [[top[i][j], base[i][j]] for i in range(len(hs))], "white", closed=False, ref=(sgn, 0, 0))
    loop = [back_pt(s, 5.665, 0.04) for s in ss_] + [back_pt(1.0, h, 0.04) for h in (5.70, 5.75)]
    loop += [back_pt(s, 5.795, 0.04) for s in ss_[::-1]] + [back_pt(-1.0, h, 0.04) for h in (5.75, 5.70)]
    tube(b, loop, 0.015, n=6, closed=True, cell="lime")
    for s in (-0.6, 0.6):
        P = back_pt(s, 5.733, 0.04)
        N = (back_pt(s, 5.733, 0.07) - P).normalized()
        dome(b, P, N, 0.036, 0.026, n=12, cell="gold")
    ob = _new("p_skirt", b)
    merge(ob)
    return [(ob, "CoatTails", "skirt")]


# ============================================================================ legs and shoes
# (half-width, front depth, back depth). Straight, slightly tapered trousers as in the concept: about 0.42 wide
# at the top of the thigh, 0.35 at the knee and 0.30 at the shin, with a little gap between the legs, falling
# loosely over the shoe at the hem
LEG = Prof([(0.36, 0.165, 0.26, 0.25), (0.48, 0.152, 0.22, 0.215), (0.72, 0.140, 0.165, 0.175),
            (1.02, 0.136, 0.158, 0.176), (1.42, 0.140, 0.158, 0.198), (1.78, 0.146, 0.162, 0.204),
            (2.10, 0.152, 0.176, 0.190), (2.30, 0.156, 0.186, 0.180), (2.62, 0.168, 0.194, 0.190),
            (3.10, 0.190, 0.224, 0.214), (3.70, 0.208, 0.244, 0.228), (4.30, 0.218, 0.248, 0.236),
            (4.80, 0.222, 0.248, 0.240)])
LEG_Y = Prof([(0.36, 0.075), (0.60, 0.05), (1.0, 0.025), (1.5, 0.012), (2.20, -0.03), (4.30, 0.0), (4.80, 0.0)])
LEG_X = Prof([(0.36, 0.178), (1.00, 0.150), (2.00, 0.162), (3.00, 0.206), (4.30, 0.228), (4.80, 0.232)])


_LTAB = {}


def _leg_tab():
    if "h" not in _LTAB:
        hs = np.linspace(0.30, 4.95, 300)
        _LTAB["h"] = hs
        _LTAB["L"] = np.array([LEG(h) for h in hs])
        _LTAB["X"] = np.array([LEG_X(h)[0] for h in hs])
        _LTAB["Y"] = np.array([LEG_Y(h)[0] for h in hs])
    return _LTAB


def leg_F(P, side, scale=1.0, top=None):
    """Signed distance (approx.) to one trouser leg: elliptical sections, fuller behind the calf and knee."""
    t = _leg_tab()
    h = P[:, 2] - FLOOR
    hc = np.clip(h, 0.36, 4.90)
    rx = np.interp(hc, t["h"], t["L"][:, 0]) * scale
    ryf = np.interp(hc, t["h"], t["L"][:, 1]) * scale
    ryb = np.interp(hc, t["h"], t["L"][:, 2]) * scale
    cx = np.interp(hc, t["h"], t["X"]) * side
    cy = np.interp(hc, t["h"], t["Y"])
    dx, dy = P[:, 0] - cx, P[:, 1] - cy
    ry = np.where(dy < 0, ryf, ryb)
    u, v = dx / rx, dy / ry
    rho = np.sqrt(u * u + v * v)
    g = np.sqrt((u / rx) ** 2 + (v / ry) ** 2) / np.maximum(rho, 1e-6)
    d = (rho - 1.0) / np.maximum(g, 1e-6)
    d = np.maximum(d, 0.36 - h)
    if top is not None:
        d = np.maximum(d, h - top)
    return d


def trousers_F(P):
    L, R = leg_F(P, 1), leg_F(P, -1)
    h = P[:, 2] - FLOOR
    k = 0.10 * _ssn(3.85, 4.30, h)                    # the legs run together into the seat above the crotch
    hm = np.maximum(k - np.abs(L - R), 0) / np.maximum(k, 1e-6)
    F = np.minimum(L, R) - hm * hm * k * 0.25
    seat = Ellipsoid((0, 0.02, H(4.85)), (0.39, 0.205, 0.48)).sdf(P)
    F = smin(F, seat, 0.10)
    # open hems: each leg is hollow at the bottom, so it reads as cloth falling over the shoe
    for side in (1, -1):
        F = smax(F, -leg_F(P, side, 0.86, top=0.44), 0.008)
    return F


def build_legs():
    """Trousers as one sculpted piece: two slim legs (knee, calf, a hem that flares over the shoe) that run
    smoothly into one seat and a soft crotch under the coat, with a lime stripe down the outer side of each leg."""
    pieces = []
    vs = 0.0105
    f = Field((-0.50, -0.38, H(0.28)), (0.50, 0.40, H(5.40)), vs)
    xs, ys, zs = _grid_axes(f)
    X, Y = np.meshgrid(xs, ys, indexing="ij")
    F = np.empty(tuple(f.n), np.float32)
    for k_, z in enumerate(zs):
        P = np.stack([X.ravel(), Y.ravel(), np.full(X.size, z)], axis=1)
        F[:, :, k_] = trousers_F(P).reshape(X.shape)
    f.F = F
    ob = sdf_object("p_trousers", f, "white", tris=7400, relax=5)
    T = bone_table()
    groups = {}
    # which leg each vertex belongs to: the nearer trouser leg, not the side of x = 0 it's on (the inner shins
    # nearly touch, and splitting by x left them part-bound to the other leg, so they webbed across when the legs
    # parted). Only up in the seat, where the legs run together, are the two blended.
    co = np.array([v.co[:] for v in ob.data.vertices])
    near = leg_F(co, -1) - leg_F(co, 1)                  # > 0: nearer the left leg
    hgt = co[:, 2] - FLOOR
    width = 0.002 + 0.06 * np.clip((hgt - 3.75) / 0.55, 0.0, 1.0)
    for v in ob.data.vertices:
        p = v.co
        ws = {}
        for side in (1, -1):
            sd = "Left" if side > 0 else "Right"
            left = ss(-width[v.index], width[v.index], near[v.index])
            wl = left if side > 0 else 1.0 - left
            if wl < 1e-4:
                continue
            # no Foot: the cloth hangs from the shin, so the hem doesn't get dragged about when the foot pitches
            cw = chain_w(p, ["LowerTorso", sd + "UpperLeg", sd + "LowerLeg"], T, {"UpperLeg": 0.18, "LowerLeg": 0.14})
            for g, x in cw.items():
                ws[g] = ws.get(g, 0.0) + x * wl
        for g, x in ws.items():
            if x < 1e-4:
                continue
            vg = groups.get(g) or ob.vertex_groups.get(g) or ob.vertex_groups.new(name=g)
            groups[g] = vg
            vg.add([v.index], x, "REPLACE")
    pieces.append((ob, "Legs", "pre"))
    # the lime stripes: flat raised bands down the outer seam, from under the coat to the hem
    for side in (1, -1):
        b = Rigid()
        hs = np.linspace(4.75, 0.40, 60)
        pts = []
        for h in hs:
            rx, ryf, ryb = LEG(h)
            pts.append((LEG_X(h)[0] * side + rx * side, LEG_Y(h)[0], H(h)))
        co = f.project(np.array(pts), iters=5)
        nr = field_normals(f, co)
        P = [Vector(tuple(c + n_ * 0.006)) for c, n_ in zip(co, nr)]
        loft(b, P, [(0.0075, 0.026)] * len(P), hints=[Vector(tuple(n_)) for n_ in nr], n=8, p=4.0,
             cap0="round", cap1="round", uv=uvrect("lime"))
        pieces.append((_new("p_stripe_" + ("L" if side > 0 else "R"), b), "Legs", ("leg", side)))
    return pieces


# dy from the ankle (negative = toward the toe): (half-width, bottom of the upper, top of the upper)
# A chunky, glossy loafer as in the concept: a full, rounded toe box that stands up off the floor, a vamp
# rising steeply to the instep, a heel raised on a dark block, and a little shorter than before
SHOE = Prof([(-0.95, 0.050, 0.080, 0.172), (-0.925, 0.098, 0.072, 0.224), (-0.88, 0.134, 0.066, 0.264),
             (-0.79, 0.160, 0.064, 0.302), (-0.66, 0.175, 0.066, 0.336), (-0.52, 0.180, 0.070, 0.370),
             (-0.38, 0.176, 0.078, 0.408), (-0.24, 0.167, 0.090, 0.441), (-0.08, 0.156, 0.106, 0.458),
             (0.06, 0.147, 0.118, 0.452), (0.18, 0.140, 0.126, 0.431), (0.27, 0.129, 0.130, 0.402),
             (0.33, 0.108, 0.130, 0.371), (0.365, 0.070, 0.130, 0.338)])
SHOE_YS = [0.365, 0.35, 0.33, 0.29, 0.24, 0.18, 0.12, 0.06, 0.0, -0.06, -0.12, -0.165, -0.20, -0.245, -0.29, -0.34,
           -0.40, -0.46, -0.52, -0.59, -0.66, -0.73, -0.79, -0.845, -0.89, -0.925, -0.95]
SHOE_P = 2.7
SHOE_PL = 5.0      # the lower half is flatter, so the upper sits flush on its sole


def build_shoes():
    """Chunky penny loafers, toes turned out: a tall, round toe box and a vamp rising to a high instep; a moc-toe
    apron seam; a saddle strap over the instep with its slot and two lime bands down each side; a welt seam; a sole
    that follows the upper from the toe back under a lifted arch, and a dark heel block."""
    pieces = []
    for side in (1, -1):
        b = Rigid()
        x0, y0 = 0.185 * side, 0.04
        splay = math.radians(9.0) * side       # toes turned out, as in the concept's front view
        ax = Vector((math.cos(splay), math.sin(splay), 0))
        fw = Vector((math.sin(splay), -math.cos(splay), 0))      # toward the toe
        M = 26
        angs = [2 * math.pi * k / M for k in range(M)]   # 0 = outer side, pi/2 = top, pi = inner, 3pi/2 = sole

        def centre(dy, hb, ht):
            return Vector((x0 - math.sin(splay) * dy, y0 + math.cos(splay) * dy, H((hb + ht) / 2)))

        def spt(dy, a, lift=0.0, sc=1.0):
            w_, b_, t_ = SHOE(dy)
            rz = (t_ - b_) / 2
            c = centre(dy, b_, t_)
            pe = SHOE_P if math.sin(a) >= 0 else SHOE_PL
            q = c + ax * (w_ * sc * sgnpow(math.cos(a), 2 / pe) * side) + Vector((0, 0, rz * sc * sgnpow(math.sin(a), 2 / pe)))
            if lift:
                e = 0.004
                du = spt(dy, a + e) - spt(dy, a - e)
                dv = spt(dy - e, a) - spt(dy + e, a)
                n = du.cross(dv).normalized()
                if (n.dot(q - c)) < 0:
                    n = -n
                q = q + n * lift
            return q

        def snorm(dy, a):
            return (spt(dy, a, 0.01) - spt(dy, a)).normalized()

        rows = [(centre(dy, SHOE(dy)[1], SHOE(dy)[2]), [spt(dy, a) for a in angs]) for dy in SHOE_YS]
        ids = rings_grid(b, [r for _, r in rows], "white", closed=True, centers=[c for c, _ in rows])
        for end, sgn in ((0, 1), (-1, -1)):
            pole = b.add_v(rows[end][0] + Vector((0, 0.012 * sgn, 0)))
            for j in range(M):
                b.add_f(_orient(b, [ids[end][j], ids[end][(j + 1) % M], pole], Vector((0, sgn, 0))), uv4("white", 3))
        # welt seam where the upper meets the sole, right round the shoe
        def welt_a(dy, outer):
            w_, b_, t_ = SHOE(dy)
            rz = (t_ - b_) / 2
            target = -1.0 + 0.022 / rz
            lo_, hi_ = (-math.pi / 2, 0.0) if outer else (math.pi, 1.5 * math.pi)
            for _ in range(30):
                mid = (lo_ + hi_) / 2
                v = sgnpow(math.sin(mid), 2 / SHOE_PL)
                if (v > target) == outer:
                    hi_ = mid
                else:
                    lo_ = mid
            return (lo_ + hi_) / 2
        ys_w = [y for y in SHOE_YS if -0.925 <= y <= 0.35]
        loop = [spt(dy, welt_a(dy, True), 0.004) for dy in ys_w] + [spt(dy, welt_a(dy, False), 0.004) for dy in ys_w[::-1]]
        tube(b, loop, 0.011, n=5, closed=True, cell="white", step=0.05)
        # moc-toe apron seam: a raised U over the toe box
        U = [(-0.40, 0.62), (-0.57, 0.62), (-0.71, 0.70), (-0.81, 0.98), (-0.845, math.pi / 2), (-0.81, math.pi - 0.98),
             (-0.71, math.pi - 0.70), (-0.57, math.pi - 0.62), (-0.40, math.pi - 0.62)]
        tube(b, catmull([spt(dy, a, 0.006) for dy, a in U], 6), 0.0105, n=6, cell="white")
        # saddle strap across the instep, its penny slot, and two lime bands down each side under it
        arc = np.linspace(-0.30, math.pi + 0.30, 18)
        for dy0, wid, cell, lift in ((-0.30, 0.072, "white", 0.010),):
            P = [spt(dy0, a, lift) for a in arc]
            N = [snorm(dy0, a) for a in arc]
            loft(b, P, [(0.010, wid)] * len(P), hints=N, n=8, p=4.0, cap0="round", cap1="round", uv=uvrect(cell))
        Pt = spt(-0.30, math.pi / 2, 0.021)
        Nt = snorm(-0.30, math.pi / 2)
        loft(b, [Pt - fw * 0.038, Pt + fw * 0.038], [(0.004, 0.0135)] * 2, hints=Nt, n=10, p=3.0, cap0="round",
             cap1="round", uv=uvrect("black"))
        for dy0 in (-0.255, -0.345):
            for a_side in (np.linspace(-0.50, 0.66, 7), np.linspace(math.pi - 0.66, math.pi + 0.50, 7)):
                P = [spt(dy0, a, 0.013) for a in a_side]
                N = [snorm(dy0, a) for a in a_side]
                loft(b, P, [(0.0075, 0.017)] * len(P), hints=N, n=6, p=4.0, cap0="round", cap1="round",
                     uv=uvrect("lime"))

        # sole: one slab under the forefoot and a dark heel block, both with a little lip past the upper
        def slab(ys, sc, hb_, ht_, cell):
            rows_ = []
            for dy in ys:
                w_ = SHOE(dy)[0] * sc + 0.007
                hb = hb_(dy) if callable(hb_) else hb_
                ht = ht_(dy) if callable(ht_) else ht_
                c = Vector((x0 - math.sin(splay) * dy, y0 + math.cos(splay) * dy, H((hb + ht) / 2)))
                rz = (ht - hb) / 2
                rows_.append((c, [c + ax * (w_ * sgnpow(math.cos(a), 2 / 6.0) * side) + Vector((0, 0, rz * sgnpow(math.sin(a), 2 / 6.0)))
                                  for a in angs]))
            ids_ = rings_grid(b, [r for _, r in rows_], cell, closed=True, centers=[c for c, _ in rows_])
            for end, sgn in ((0, 1), (-1, -1)):
                pole = b.add_v(rows_[end][0] + Vector((0, 0.006 * sgn, 0)))
                for j in range(M):
                    b.add_f(_orient(b, [ids_[end][j], ids_[end][(j + 1) % M], pole], Vector((0, sgn, 0))), uv4(cell, 3))
        # the sole runs from the toe back under the arch, its top following the upper and its waist lifting off
        # the floor toward the heel block
        slab([0.09, 0.03, -0.04, -0.12, -0.20, -0.30, -0.42, -0.54, -0.66, -0.76, -0.85, -0.91, -0.94, -0.958], 1.0,
             lambda dy: 0.068 * ss(-0.30, 0.09, dy), lambda dy: SHOE(dy)[1] + 0.008, "sole")
        slab([0.35, 0.33, 0.29, 0.21, 0.13, 0.09], 0.98, 0.0, 0.134, "heel")
        pieces.append((_new("p_shoe_" + ("L" if side > 0 else "R"), b), "Shoes", ("rigid", ("Left" if side > 0 else "Right") + "Foot")))
    return pieces
