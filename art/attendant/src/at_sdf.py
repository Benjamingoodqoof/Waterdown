"""Clay-style sculpting with signed distance fields, meshed with surface nets (numpy only).

    f = Field(lo, hi, h)                  # box and voxel size, in studs
    f.add(Ellipsoid(c, r, R), k=0.08)     # smooth union, blend radius k
    f.sub(RoundCone(a, b, r1, r2), k=0.03)
    verts, quads = f.mesh()

Each primitive is evaluated only inside its own bounding box, so a few hundred of them stay fast.
"""
import numpy as np


def _rot_to(axis):
    """Rotation matrix whose local z is `axis` (unit)."""
    z = np.asarray(axis, float)
    z = z / np.linalg.norm(z)
    x = np.array([1.0, 0, 0]) if abs(z[0]) < 0.9 else np.array([0, 1.0, 0])
    x = x - z * x.dot(z)
    x /= np.linalg.norm(x)
    y = np.cross(z, x)
    return np.stack([x, y, z], axis=1)


class Ellipsoid:
    """c: centre, r: (rx, ry, rz) along the local axes, R: 3x3 local->world (columns), or None."""

    def __init__(self, c, r, R=None):
        self.c = np.asarray(c, float)
        self.r = np.asarray(r, float)
        self.R = np.eye(3) if R is None else np.asarray(R, float)

    def bbox(self):
        e = np.abs(self.R) @ self.r
        return self.c - e, self.c + e

    def sdf(self, P):
        q = (P - self.c) @ self.R
        k0 = np.linalg.norm(q / self.r, axis=-1)
        k1 = np.linalg.norm(q / (self.r * self.r), axis=-1)
        return k0 * (k0 - 1.0) / np.maximum(k1, 1e-9)


def along(a, b, r_side, r_front, r_len, at=0.5, offset=(0, 0, 0), side_hint=(1, 0, 0)):
    """Ellipsoid lying along the segment a->b (a muscle belly). r_side is along side_hint."""
    a, b = np.asarray(a, float), np.asarray(b, float)
    z = (b - a) / np.linalg.norm(b - a)
    x = np.asarray(side_hint, float)
    x = x - z * x.dot(z)
    x /= np.linalg.norm(x)
    y = np.cross(z, x)
    R = np.stack([x, y, z], axis=1)
    return Ellipsoid(a + (b - a) * at + np.asarray(offset, float), (r_side, r_front, r_len), R)


class RoundCone:
    """Capsule with different radii at its ends (iq's exact round cone). squash=(n, q) makes the
    cross-section q times thinner along direction n."""

    def __init__(self, a, b, r1, r2, squash=None):
        self.a, self.b = np.asarray(a, float), np.asarray(b, float)
        self.r1, self.r2 = float(r1), float(r2)
        self.squash = None
        if squash is not None:
            n = np.asarray(squash[0], float)
            self.squash = (n / np.linalg.norm(n), float(squash[1]))

    def bbox(self):
        r = max(self.r1, self.r2)
        return np.minimum(self.a, self.b) - r, np.maximum(self.a, self.b) + r

    def sdf(self, P):
        a, b = self.a, self.b
        if self.squash is not None:
            n, q = self.squash
            m = (a + b) * 0.5
            P = P + np.outer((P - m) @ n, n) * (q - 1.0)
        ba = b - a
        l2 = ba.dot(ba)
        rr = self.r1 - self.r2
        a2 = l2 - rr * rr
        il2 = 1.0 / l2
        pa = P - a
        y = pa @ ba
        z = y - l2
        v = pa * l2 - np.outer(y, ba)
        x2 = np.einsum("ij,ij->i", v, v)
        y2 = y * y * l2
        z2 = z * z * l2
        k = np.sign(rr) * rr * rr * x2
        d3 = (np.sqrt(np.maximum(x2 * a2 * il2, 0)) + y * rr) * il2 - self.r1
        d1 = np.sqrt(x2 + z2) * il2 - self.r2
        d2 = np.sqrt(x2 + y2) * il2 - self.r1
        d = np.where(np.sign(z) * a2 * z2 > k, d1, np.where(np.sign(y) * a2 * y2 < k, d2, d3))
        if self.squash is not None:
            d = d / self.squash[1]
        return d


class Plane:
    """Half-space below a plane (inside where (P - p).n < 0). Use with Field.cut to slice things off."""

    def __init__(self, p, n, lo, hi):
        self.p = np.asarray(p, float)
        self.n = np.asarray(n, float) / np.linalg.norm(n)
        self._bb = (np.asarray(lo, float), np.asarray(hi, float))

    def bbox(self):
        return self._bb

    def sdf(self, P):
        return (P - self.p) @ self.n


def smin(a, b, k):
    if k <= 0:
        return np.minimum(a, b)
    h = np.maximum(k - np.abs(a - b), 0.0) / k
    return np.minimum(a, b) - h * h * k * 0.25


def smax(a, b, k):
    return -smin(-a, -b, k)


class Field:
    def __init__(self, lo, hi, h):
        self.h = float(h)
        self.lo = np.asarray(lo, float) - 2 * h
        n = np.ceil((np.asarray(hi, float) + 2 * h - self.lo) / h).astype(int) + 1
        self.n = n
        self.F = np.full(tuple(n), 1.0, dtype=np.float32)

    def _sub(self, prim, pad):
        lo, hi = prim.bbox()
        i0 = np.clip(np.floor((lo - pad - self.lo) / self.h).astype(int), 0, self.n - 1)
        i1 = np.clip(np.ceil((hi + pad - self.lo) / self.h).astype(int) + 1, 0, self.n)
        if np.any(i1 - i0 <= 0):
            return None, None
        axes = [self.lo[d] + self.h * np.arange(i0[d], i1[d]) for d in range(3)]
        X, Y, Z = np.meshgrid(*axes, indexing="ij")
        P = np.stack([X.ravel(), Y.ravel(), Z.ravel()], axis=1)
        sl = tuple(slice(i0[d], i1[d]) for d in range(3))
        return sl, P

    def add(self, prim, k=0.0):
        sl, P = self._sub(prim, k + 2 * self.h)
        if sl is None:
            return
        d = prim.sdf(P).reshape(self.F[sl].shape)
        self.F[sl] = smin(self.F[sl], d, k)

    def sub(self, prim, k=0.0):
        sl, P = self._sub(prim, k + 2 * self.h)
        if sl is None:
            return
        d = prim.sdf(P).reshape(self.F[sl].shape)
        self.F[sl] = smax(self.F[sl], -d, k)

    def cut(self, plane, k=0.0):
        """Keep only the part inside the plane's half-space (within the plane's box)."""
        sl, P = self._sub(plane, 0.0)
        if sl is None:
            return
        d = plane.sdf(P).reshape(self.F[sl].shape)
        self.F[sl] = smax(self.F[sl], d, k)

    def inter(self, prim, k=0.0):
        """Keep only what is also inside prim (evaluated over the whole field)."""
        axes = [self.lo[d] + self.h * np.arange(self.n[d]) for d in range(3)]
        X, Y, Z = np.meshgrid(*axes, indexing="ij")
        P = np.stack([X.ravel(), Y.ravel(), Z.ravel()], axis=1)
        d = prim.sdf(P).reshape(self.F.shape)
        self.F = smax(self.F, d, k).astype(np.float32)

    def mesh(self):
        """Surface nets. Returns (verts Nx3, quads Mx4) with faces pointing outward."""
        F = self.F
        nx, ny, nz = F.shape
        inside = F < 0
        cell_sum = np.zeros((nx - 1, ny - 1, nz - 1, 3), np.float64)
        cell_cnt = np.zeros((nx - 1, ny - 1, nz - 1), np.int32)
        quads = []
        for ax in range(3):
            s0 = [slice(None)] * 3
            s1 = [slice(None)] * 3
            s0[ax] = slice(0, -1)
            s1[ax] = slice(1, None)
            f0, f1 = F[tuple(s0)], F[tuple(s1)]
            ch = inside[tuple(s0)] != inside[tuple(s1)]
            idx = np.argwhere(ch)
            if len(idx) == 0:
                continue
            a0, a1 = f0[ch].astype(np.float64), f1[ch].astype(np.float64)
            t = a0 / (a0 - a1)
            pos = idx.astype(np.float64)
            pos[:, ax] += t
            # the 4 cells sharing this edge
            o1, o2 = [d for d in range(3) if d != ax]
            for d1 in (-1, 0):
                for d2 in (-1, 0):
                    c = idx.copy()
                    c[:, o1] += d1
                    c[:, o2] += d2
                    ok = (c[:, o1] >= 0) & (c[:, o2] >= 0) & (c[:, o1] < [nx - 1, ny - 1, nz - 1][o1]) & (c[:, o2] < [nx - 1, ny - 1, nz - 1][o2]) & (c[:, ax] < [nx - 1, ny - 1, nz - 1][ax])
                    cc = c[ok]
                    np.add.at(cell_sum, (cc[:, 0], cc[:, 1], cc[:, 2]), pos[ok])
                    np.add.at(cell_cnt, (cc[:, 0], cc[:, 1], cc[:, 2]), 1)
            # quads: only for edges whose 4 surrounding cells exist
            good = (idx[:, o1] >= 1) & (idx[:, o2] >= 1) & (idx[:, o1] <= [nx, ny, nz][o1] - 2) & (idx[:, o2] <= [nx, ny, nz][o2] - 2) & (idx[:, ax] <= [nx, ny, nz][ax] - 2)
            e = idx[good]
            flip = inside[tuple(s0)][ch][good]   # inside at the low end -> normal points +ax
            cs = []
            for d1, d2 in ((-1, -1), (0, -1), (0, 0), (-1, 0)):
                c = e.copy()
                c[:, o1] += d1
                c[:, o2] += d2
                cs.append(c)
            q = np.stack(cs, axis=1)   # M x 4 x 3
            # orientation: (o1, o2, ax) right-handed?  axes order 0,1,2 cyclic
            rh = (o1, o2, ax) in ((0, 1, 2), (1, 2, 0), (2, 0, 1))
            want_rev = flip != rh
            q[want_rev] = q[want_rev][:, ::-1]
            quads.append(q)
        has = cell_cnt > 0
        vid = -np.ones(cell_cnt.shape, np.int64)
        vid[has] = np.arange(has.sum())
        verts = cell_sum[has] / cell_cnt[has][:, None]
        verts = self.lo + (verts) * self.h
        Q = np.concatenate(quads, axis=0)
        faces = vid[Q[..., 0], Q[..., 1], Q[..., 2]]
        faces = faces[(faces >= 0).all(axis=1)]
        return verts, faces

    def sample(self, P):
        """Trilinear field value at points P (Nx3)."""
        g = (np.asarray(P, float) - self.lo) / self.h
        i = np.clip(np.floor(g).astype(int), 0, np.array(self.F.shape) - 2)
        t = g - i
        F = self.F
        out = np.zeros(len(P))
        for dx in (0, 1):
            for dy in (0, 1):
                for dz in (0, 1):
                    w = (t[:, 0] if dx else 1 - t[:, 0]) * (t[:, 1] if dy else 1 - t[:, 1]) * (t[:, 2] if dz else 1 - t[:, 2])
                    out += w * F[i[:, 0] + dx, i[:, 1] + dy, i[:, 2] + dz]
        return out

    def project(self, V, iters=2):
        """Pull surface-net vertices onto the zero level set along the field gradient."""
        V = np.asarray(V, float).copy()
        e = self.h * 0.5
        for _ in range(iters):
            f = self.sample(V)
            g = np.stack([(self.sample(V + np.array(d) * e) - self.sample(V - np.array(d) * e)) / (2 * e)
                          for d in ((1, 0, 0), (0, 1, 0), (0, 0, 1))], axis=1)
            gl = np.maximum(np.einsum("ij,ij->i", g, g), 1e-9)
            step = (f / gl)[:, None] * g
            n = np.linalg.norm(step, axis=1)
            step[n > self.h] *= (self.h / n[n > self.h])[:, None]
            V -= step
        return V
