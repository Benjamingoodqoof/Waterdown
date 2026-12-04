"""Geometry toolkit on top of at_common / at_shapes: profile splines, ring grids with per-face colour cells,
piping tubes (open or closed loops), domes (buttons, studs), small flat leaves, surface normals."""
import math
import bisect
import numpy as np
from mathutils import Vector, Quaternion


def sgnpow(v, e):
    return math.copysign(abs(v) ** e, v)


def ss(a, b, x):
    """Smoothstep from a to b (a may be greater than b)."""
    if a == b:
        return 1.0 if x >= b else 0.0
    t = max(0.0, min(1.0, (x - a) / (b - a)))
    return t * t * (3 - 2 * t)


class Prof:
    """Cubic Hermite spline through rows (x, v1, v2, ...), x ascending. Call with x to get (v1, v2, ...)."""

    def __init__(self, rows):
        rows = sorted(rows, key=lambda r: r[0])
        self.x = [float(r[0]) for r in rows]
        self.y = [tuple(float(v) for v in r[1:]) for r in rows]

    def _m(self, j):
        xs, ys = self.x, self.y
        if j == 0:
            return [(b - a) / (xs[1] - xs[0]) for a, b in zip(ys[0], ys[1])]
        if j == len(xs) - 1:
            return [(b - a) / (xs[j] - xs[j - 1]) for a, b in zip(ys[j - 1], ys[j])]
        return [(b - a) / (xs[j + 1] - xs[j - 1]) for a, b in zip(ys[j - 1], ys[j + 1])]

    def __call__(self, x):
        xs, ys = self.x, self.y
        if x <= xs[0]:
            return ys[0]
        if x >= xs[-1]:
            return ys[-1]
        i = bisect.bisect_right(xs, x) - 1
        x0, x1 = xs[i], xs[i + 1]
        g = x1 - x0
        t = (x - x0) / g
        t2, t3 = t * t, t * t * t
        h00, h10, h01, h11 = 2 * t3 - 3 * t2 + 1, t3 - 2 * t2 + t, -2 * t3 + 3 * t2, t3 - t2
        m0, m1 = self._m(i), self._m(i + 1)
        return tuple(h00 * a + h10 * g * ma + h01 * b + h11 * g * mb for a, b, ma, mb in zip(ys[i], ys[i + 1], m0, m1))


def resample(pts, step):
    """Polyline resampled to roughly even spacing `step` (keeps the ends)."""
    pts = [Vector(p) for p in pts]
    d = [0.0]
    for i in range(1, len(pts)):
        d.append(d[-1] + (pts[i] - pts[i - 1]).length)
    L = d[-1]
    n = max(2, int(math.ceil(L / step)) + 1)
    out = []
    j = 0
    for k in range(n):
        s = L * k / (n - 1)
        while j < len(d) - 2 and d[j + 1] < s:
            j += 1
        seg = d[j + 1] - d[j]
        t = 0.0 if seg < 1e-12 else (s - d[j]) / seg
        out.append(pts[j].lerp(pts[j + 1], t))
    return out


def frames(pts, hint=None, closed=False):
    """Parallel-transport frames (T, N, B) along a polyline. Closed loops get their twist spread evenly."""
    n = len(pts)
    T = []
    for i in range(n):
        if closed:
            a, c = pts[(i - 1) % n], pts[(i + 1) % n]
        else:
            a, c = pts[max(0, i - 1)], pts[min(n - 1, i + 1)]
        t = c - a
        T.append(t.normalized() if t.length > 1e-12 else Vector((0, 0, 1)))
    h = Vector(hint) if hint is not None else Vector((0, 0, 1))
    if abs(T[0].dot(h)) > 0.95:
        h = Vector((1, 0, 0)) if abs(T[0].x) < 0.9 else Vector((0, 1, 0))
    N = (h - T[0] * h.dot(T[0])).normalized()
    out = []
    for i in range(n):
        N = N - T[i] * N.dot(T[i])
        if N.length < 1e-9:
            N = T[i].orthogonal()
        N.normalize()
        out.append([T[i], N.copy(), T[i].cross(N)])
    if closed and n > 2:
        T0, N0 = out[0][0], out[0][1]
        Nl = out[-1][1]
        Nt = (Nl - T0 * Nl.dot(T0)).normalized()
        ang = math.atan2(T0.dot(Nt.cross(N0)), Nt.dot(N0))
        for i in range(n):
            t_, n_, _ = out[i]
            q = Quaternion(t_, ang * i / n)
            n2 = q @ n_
            out[i] = [t_, n2, t_.cross(n2)]
    return out


def _orient(b, face, ref):
    """Return face (vertex ids) flipped if its normal points against ref."""
    p = [Vector(b.v[i]) for i in face]
    nrm = Vector((0, 0, 0))
    for k in range(len(p)):
        nrm += p[k].cross(p[(k + 1) % len(p)])
    return face if nrm.dot(ref) >= 0 else face[::-1]


def rings_grid(b, rings, cell, closed=True, centers=None, inward=False, ref=None):
    """Faces between consecutive rings (lists of Vectors, all the same length). cell: a palette name, or a function
    (i, j) -> name for the face between ring i..i+1 and point j..j+1. Faces point away from `centers` (one per ring),
    or along `ref` (a vector), and the other way when inward=True. Returns the vertex id grid."""
    ids = [[b.add_v(p) for p in r] for r in rings]
    n = len(rings[0])
    span = n if closed else n - 1
    faces = []
    for i in range(len(rings) - 1):
        for j in range(span):
            j2 = (j + 1) % n
            faces.append(((i, j), [ids[i][j], ids[i][j2], ids[i + 1][j2], ids[i + 1][j]]))
    if not faces:
        return ids
    # decide the winding once, from the face with the largest area
    flip = False
    best, area = None, -1.0
    for (i, j), f in faces[:: max(1, len(faces) // 64)]:
        p = [Vector(b.v[k]) for k in f]
        a = ((p[2] - p[0]).cross(p[3] - p[1])).length
        if a > area:
            best, area = ((i, j), f), a
    (i, j), f = best
    p = [Vector(b.v[k]) for k in f]
    nrm = (p[2] - p[0]).cross(p[3] - p[1])
    cen = sum(p, Vector()) / 4
    if ref is not None:
        out = Vector(ref)
    elif centers is not None:
        out = cen - Vector(centers[i])
    else:
        out = cen - sum((Vector(q) for r in rings for q in r), Vector()) / (len(rings) * n)
    flip = (nrm.dot(out) < 0) != inward
    for (i, j), f in faces:
        name = cell(i, j) if callable(cell) else cell
        uv = uv4(name)
        b.add_f(f[::-1] if flip else f, uv)
    return ids


def tube(b, pts, r, n=8, closed=False, cell="lime", caps=True, hint=None, step=None):
    """Round tube along a polyline (piping, rods, ribs). r: float or per-point list."""
    pts = [Vector(p) for p in pts]
    if step:
        pts = resample(pts + ([pts[0]] if closed else []), step)
        if closed:
            pts = pts[:-1]
    fr = frames(pts, hint, closed)
    rad = r if isinstance(r, (list, tuple)) else [r] * len(pts)
    rings = []
    for (T, N, B), p, rr in zip(fr, pts, rad):
        rings.append([p + N * (math.cos(2 * math.pi * k / n) * rr) + B * (math.sin(2 * math.pi * k / n) * rr)
                      for k in range(n)])
    uv = uv4(cell)
    ids = [[b.add_v(q) for q in ring] for ring in rings]
    nr = len(rings) + (1 if closed else 0)
    for i in range(nr - 1):
        a_, c_ = ids[i], ids[(i + 1) % len(rings)]
        for k in range(n):
            k2 = (k + 1) % n
            b.add_f([a_[k], a_[k2], c_[k2], c_[k]], uv)
    if not closed and caps:
        for end, sgn in ((0, -1), (-1, 1)):
            T = fr[end][0]
            pole = b.add_v(pts[end] + T * (sgn * rad[end] * 0.7))
            ring = ids[end]
            for k in range(n):
                k2 = (k + 1) % n
                f = [ring[k], ring[k2], pole] if sgn > 0 else [ring[k2], ring[k], pole]
                b.add_f(f, uv4(cell, 3))
    return ids


def dome(b, P, N, r, h, n=10, cell="gold", rows=4):
    """Button / stud: a low dome of radius r and height h standing on P along N."""
    P, N = Vector(P), Vector(N).normalized()
    s = N.orthogonal().normalized()
    u = N.cross(s)
    prof = [(r * math.cos(0.5 * math.pi * k / rows), h * math.sin(0.5 * math.pi * k / rows)) for k in range(rows)]
    rings = [[P - N * 0.01 + s * (r * math.cos(2 * math.pi * j / n)) + u * (r * math.sin(2 * math.pi * j / n)) for j in range(n)]]
    for rr, hh in prof:
        rings.append([P + N * hh + s * (rr * math.cos(2 * math.pi * j / n)) + u * (rr * math.sin(2 * math.pi * j / n)) for j in range(n)])
    ids = rings_grid(b, rings, cell, closed=True, centers=[P - N * 0.05] * len(rings))
    top = b.add_v(P + N * h)
    last = ids[-1]
    for j in range(n):
        j2 = (j + 1) % n
        b.add_f(_orient(b, [last[j], last[j2], top], N), uv4(cell, 3))


def flat_leaf(b, P, D, N, L, W, cell="lime", n=7, thick=0.012):
    """A small two-sided leaf shape lying on a surface: base at P, pointing along D, facing N (emblems)."""
    P, D, N = Vector(P), Vector(D).normalized(), Vector(N).normalized()
    S = N.cross(D).normalized()
    top, bot = [], []
    for k in range(n + 1):
        s = k / n
        w = W * math.sin(math.pi * s ** 0.85) ** 0.9
        c = P + D * (L * s)
        top.append((c + S * w + N * thick, c - S * w + N * thick))
        bot.append((c + S * w, c - S * w))
    rows_t = [[a, c] for a, c in top]
    ids_t = [[b.add_v(q) for q in r] for r in rows_t]
    for k in range(n):
        f = [ids_t[k][0], ids_t[k + 1][0], ids_t[k + 1][1], ids_t[k][1]]
        b.add_f(_orient(b, f, N), uv4(cell))
    # edges down to the surface so it has some body
    ids_b = [[b.add_v(q) for q in r] for r in [[a, c] for a, c in bot]]
    for side in (0, 1):
        for k in range(n):
            f = [ids_t[k][side], ids_t[k + 1][side], ids_b[k + 1][side], ids_b[k][side]]
            out = S if side == 0 else -S
            b.add_f(_orient(b, f, out), uv4(cell))


def num_normal(fn, u, v, out_ref, e=1e-3):
    """Normal of a parametric surface fn(u, v) -> Vector, flipped to agree with out_ref (a Vector)."""
    du = fn(u + e, v) - fn(u - e, v)
    dv = fn(u, v + e) - fn(u, v - e)
    n = du.cross(dv)
    if n.length < 1e-12:
        return out_ref.normalized()
    if n.dot(out_ref) < 0:
        n = -n
    return n.normalized()


def leaf3d(b, P, D, N, L, W, cell="lime", n=9, m=3, thick=0.016, sink=0.006):
    """A raised badge leaf on a surface: base at P, pointing along D, facing N. Its top is domed across the width
    with a ridge down the midrib, and its sides drop into the surface, so it reads as a moulded 3D piece."""
    P, D, N = Vector(P), Vector(D).normalized(), Vector(N).normalized()
    S = N.cross(D).normalized()
    ws = [-1 + k / m for k in range(2 * m + 1)]

    def pt(s, w, h):
        half = W * math.sin(math.pi * s ** 0.85) ** 0.9
        return P + D * (L * s) + S * (w * half) + N * h

    def ht(s, w):
        body = math.sin(math.pi * s ** 0.85) ** 0.6
        return thick * body * ((1 - w * w) ** 0.5 * 0.75 + 0.25 * max(0.0, 1 - abs(w) * 4))
    rows = [[pt(k / n, w, ht(k / n, w) + 0.002) for w in ws] for k in range(n + 1)]
    rings_grid(b, rows, cell, closed=False, ref=N)
    for j, out in ((0, -S), (len(ws) - 1, S)):
        strip = [[rows[k][j], pt(k / n, ws[j], -sink)] for k in range(n + 1)]
        rings_grid(b, strip, cell, closed=False, ref=out)
