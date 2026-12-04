"""Shape helpers for The Attendant (copied from the Aquarist) (on top of common.py).

Every builder here writes into a `Rigid` mesh builder, which stores a bone-weight dict per vertex
(`b.cur`), so each piece is skinned the moment it's made.
"""
import math
from mathutils import Vector, Matrix


class Rigid(MeshBuilder):
    def __init__(self):
        super().__init__()
        self.w = []
        self.cur = {}

    def add_v(self, co, w=None):
        self.w.append(dict(w if w is not None else self.cur))
        return MeshBuilder.add_v(self, co)

    def build(self, name, col=None, mats=None):
        ob = MeshBuilder.build(self, name, col, mats)
        groups = {}
        for i, wd in enumerate(self.w):
            tot = sum(wd.values()) or 1.0
            for g, val in wd.items():
                if val <= 1e-4:
                    continue
                vg = groups.get(g) or ob.vertex_groups.get(g) or ob.vertex_groups.new(name=g)
                groups[g] = vg
                vg.add([i], val / tot, "REPLACE")
        return ob


V = Vector


def _frame(t, hint):
    t = t.normalized()
    s = hint - t * hint.dot(t)
    if s.length < 1e-6:
        s = V((1, 0, 0)) - t * t.x
        if s.length < 1e-6:
            s = V((0, 1, 0))
    s.normalize()
    return s, t.cross(s)


def _tangents(pts):
    out = []
    for i in range(len(pts)):
        a = pts[max(0, i - 1)]
        c = pts[min(len(pts) - 1, i + 1)]
        out.append((c - a).normalized())
    return out


def ring(c, t, hint, rx, ry, n, p=2.0, phase=0.0):
    s, u = _frame(t, hint)
    pts = []
    for k in range(n):
        a = 2 * math.pi * k / n + phase
        ca, sa = math.cos(a), math.sin(a)
        x = math.copysign(abs(ca) ** (2 / p), ca)
        y = math.copysign(abs(sa) ** (2 / p), sa)
        pts.append(c + s * (x * rx) + u * (y * ry))
    return pts


def _uv_rows(rows, u0, v0, us, vs):
    nr = len(rows)
    n = len(rows[0])
    acc = [0.0]
    for i in range(1, nr):
        acc.append(acc[-1] + (sum(rows[i], V()) / n - sum(rows[i - 1], V()) / n).length)
    L = acc[-1] or 1.0
    return [[(u0 + us * k / (n - 1), v0 + vs * acc[i] / L) for k in range(n)] for i in range(nr)]


def loft(b, pts, radii, hints=None, n=16, p=2.0, cap0="round", cap1="round", mat=0,
         uv=(0, 0, 1, 1), lip=0.86, lip_depth=0.05, twist=0.0):
    """Superellipse tube along `pts`. radii: per point r or (rx, ry). hints: per point (or one)
    vector setting where rx points. Caps: 'round', 'flat', 'lip' (hollow shell end), None."""
    pts = [V(p_) for p_ in pts]
    ts = _tangents(pts)
    if hints is None:
        hints = [V((0, 0, 1)) if abs(ts[0].z) < 0.9 else V((1, 0, 0))] * len(pts)
    elif isinstance(hints, Vector) or (isinstance(hints, tuple) and len(hints) == 3 and not isinstance(hints[0], (tuple, Vector))):
        hints = [V(hints)] * len(pts)
    rows = []
    for i, (c, t) in enumerate(zip(pts, ts)):
        r = radii[i]
        rx, ry = (r, r) if not isinstance(r, (tuple, list)) else r
        rr = ring(c, t, V(hints[i]), rx, ry, n, p, twist * i)
        rows.append(rr + [rr[0]])
    body = list(rows)
    pre, post = [], []
    if cap0 == "lip":
        c, t = pts[0], ts[0]
        inner = [c + (q - c) * lip for q in rows[0]]
        deep = [q + t * lip_depth for q in inner]
        pre = [deep, inner]
    if cap1 == "lip":
        c, t = pts[-1], ts[-1]
        inner = [c + (q - c) * lip for q in rows[-1]]
        deep = [q - t * lip_depth for q in inner]
        post = [inner, deep]
    allrows = pre + body + post
    uvr = _uv_rows(allrows, *uv)
    ids = b.grid(allrows, uv_rows=uvr, mat=mat)
    for which, cap in ((0, cap0), (1, cap1)):
        if cap in (None, "lip"):
            continue
        ri = ids[0] if which == 0 else ids[-1]
        c = pts[0] if which == 0 else pts[-1]
        t = ts[0] if which == 0 else ts[-1]
        sign = -1 if which == 0 else 1
        prev = ri
        if cap == "round":
            r = radii[0 if which == 0 else -1]
            r = r if not isinstance(r, (tuple, list)) else min(r)
            for f_r, f_d in ((0.82, 0.55), (0.45, 0.88)):
                rr = [b.add_v(c + (V(b.v[i]) - c) * f_r + t * (sign * r * f_d)) for i in prev[:-1]]
                rr.append(rr[0])
                for j in range(len(rr) - 1):
                    q = [prev[j], prev[j + 1], rr[j + 1], rr[j]]
                    b.add_f(q if sign > 0 else q[::-1], [(uv[0], uv[1])] * 4, mat)
                prev = rr
            pole = b.add_v(c + t * (sign * r))
        else:
            pole = b.add_v(c)
        for j in range(len(prev) - 1):
            f = [prev[j], prev[j + 1], pole]
            b.add_f(f if sign > 0 else f[::-1], [(uv[0], uv[1])] * 3, mat)
    return ids


def sphere(b, c, r, nu=16, nv=10, mat=0, axes=None, uv=(0, 0, 1, 1)):
    """UV sphere (or ellipsoid with axes = (ax, ay, az) vectors)."""
    c = V(c)
    if axes is None:
        axes = (V((r, 0, 0)), V((0, r, 0)), V((0, 0, r)))
    ax, ay, az = axes
    rows = []
    for j in range(1, nv):
        th = math.pi * j / nv
        rr = [c + ax * (math.sin(th) * math.cos(2 * math.pi * k / nu)) + ay * (math.sin(th) * math.sin(2 * math.pi * k / nu)) - az * math.cos(th)
              for k in range(nu)]
        rows.append(rr + [rr[0]])
    uvr = [[(uv[0] + uv[2] * k / nu, uv[1] + uv[3] * j / nv) for k in range(nu + 1)] for j in range(1, nv)]
    ids = b.grid(rows, uv_rows=uvr, mat=mat)
    bot, top = b.add_v(c - az), b.add_v(c + az)
    for k in range(nu):
        b.add_f([ids[0][k + 1], ids[0][k], bot], [(uv[0], uv[1])] * 3, mat)
        b.add_f([ids[-1][k], ids[-1][k + 1], top], [(uv[0], uv[1] + uv[3])] * 3, mat)
    return ids


def lathe(b, centre, axis, profile, n=32, mat=0, uv=(0, 0, 1, 1), closed=False):
    """Revolve profile [(radius, height), ...] around `axis` through `centre`.
    List the profile going up the outside surface (then over and down the inside) so faces point out."""
    centre, axis = V(centre), V(axis).normalized()
    s, u = _frame(axis, V((1, 0, 0)) if abs(axis.x) < 0.9 else V((0, 1, 0)))
    rows = []
    for (r, h) in profile:
        rr = [centre + axis * h + (s * math.cos(2 * math.pi * k / n) + u * math.sin(2 * math.pi * k / n)) * r for k in range(n)]
        rows.append(rr + [rr[0]])
    if closed:
        rows.append(rows[0])
    uvr = _uv_rows(rows, *uv)
    return b.grid(rows, uv_rows=uvr, mat=mat, flip=False)  # profile runs up the outside: faces point out


def torus(b, c, axis, R, r, nu=24, nv=8, mat=0, uv=(0, 0, 1, 1)):
    prof = [(R + r * math.cos(2 * math.pi * j / nv), r * math.sin(2 * math.pi * j / nv)) for j in range(nv)]
    return lathe(b, c, axis, prof, n=nu, mat=mat, uv=uv, closed=True)


def cylinder(b, a, z, r, n=12, mat=0, cap=True, uv=(0, 0, 1, 1)):
    return loft(b, [V(a), V(z)], [r, r], n=n, cap0="flat" if cap else None, cap1="flat" if cap else None, mat=mat, uv=uv)


def smooth01(a, b_, x):
    t = max(0.0, min(1.0, (x - a) / (b_ - a)))
    return t * t * (3 - 2 * t)


def catmull(points, per=6):
    pts = [V(p) for p in points]
    out = []
    for i in range(len(pts) - 1):
        p0 = pts[i - 1] if i > 0 else pts[i] * 2 - pts[i + 1]
        p1, p2 = pts[i], pts[i + 1]
        p3 = pts[i + 2] if i + 2 < len(pts) else pts[i + 1] * 2 - pts[i]
        for k in range(per):
            t = k / per
            t2, t3 = t * t, t * t * t
            out.append(0.5 * ((2 * p1) + (-p0 + p2) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t2 + (-p0 + 3 * p1 - 3 * p2 + p3) * t3))
    out.append(pts[-1])
    return out
