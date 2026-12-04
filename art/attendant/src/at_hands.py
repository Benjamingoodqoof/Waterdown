"""The hands: big, long, bony porcelain hands with five long digits that hook inward into needle claws. Sculpted as
signed distance fields. Each digit is one smooth curve through its bones (not straight segments), thick at the
knuckle and tapering steadily to a sharp point, with soft bulges at the joints.
Needs at_common, at_sdf, at_rig, at_head (sdf_object) loaded."""
import numpy as np
from mathutils import Vector


def _curve(pts, per=4):
    """A smooth polyline through pts (Catmull-Rom), per samples per span."""
    P = [pts[0] * 2 - pts[1]] + list(pts) + [pts[-1] * 2 - pts[-2]]
    out = []
    for i in range(1, len(P) - 2):
        p0, p1, p2, p3 = P[i - 1], P[i], P[i + 1], P[i + 2]
        for k in range(per):
            t = k / per
            t2, t3 = t * t, t * t * t
            out.append(0.5 * ((2 * p1) + (-p0 + p2) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t2 + (-p0 + 3 * p1 - 3 * p2 + p3) * t3))
    out.append(pts[-1])
    return out


def _digit(f, A, pts, r0, joints=(1, 2), per=5, k_root=0.04):
    """A digit along the bone points pts (knuckle, joints..., tip): radius falls from r0 at the knuckle to a needle
    point, with joint bulges. The last third narrows faster, so the tip reads as a claw."""
    c = _curve(pts, per)
    L = [0.0]
    for a, b in zip(c, c[1:]):
        L.append(L[-1] + (b - a).length)
    tot = L[-1]

    def rad(s):
        # slender and steadily tapering from the knuckle, then the last segment draws out into a long, sharp claw
        u = s / tot
        return max(0.0022, r0 * (1.0 - 0.42 * u) * (1.0 - u ** 2.6) ** 0.85)
    for i in range(len(c) - 1):
        f.add(RoundCone(A(c[i]), A(c[i + 1]), rad(L[i]), rad(L[i + 1])), k=k_root if i == 0 else 0.005)
    for j in joints:
        # bony knuckles: a slight swelling, longer along the digit than across it
        s = L[j * per]
        a_ = A(c[j * per])
        dj = A(c[j * per + 1]) - A(c[j * per - 1])
        f.add(RoundCone(a_ - dj * 0.55, a_ + dj * 0.55, rad(s) * 1.12, rad(s) * 1.12), k=0.014)


def build_hands():
    pieces = []
    B = all_bones()
    W, K, d, n, ts = hand_frame()
    for side in (1, -1):
        sd = "Left" if side > 0 else "Right"
        mx = lambda v: Vector((v.x * side, v.y, v.z))
        Wv, Kv, dv, nv, tsv = mx(W), mx(K), mx(d), mx(n), mx(ts)
        names = [k for k in B if k.startswith(sd) and any(f in k for f in ("Index", "Middle", "Ring", "Pinky", "Thumb"))]
        pts = [Vector(B[k][0]) for k in names] + [Vector(B[k][1]) for k in names] + [Wv - dv * 0.28]
        lo = np.min(np.array([tuple(p) for p in pts]), axis=0) - 0.13
        hi = np.max(np.array([tuple(p) for p in pts]), axis=0) + 0.13
        f = Field(lo, hi, 0.0072)
        A = lambda v: np.array(tuple(v))
        # wrist (runs up inside the cuff) and a big, long, thin palm, flattened front to back
        f.add(RoundCone(A(Wv - dv * 0.26), A(Wv + dv * 0.08), 0.125, 0.14, squash=(A(nv), 1.4)))
        f.add(RoundCone(A(Wv + dv * 0.06), A(Kv - dv * 0.04), 0.158, 0.212, squash=(A(nv), 1.85)), k=0.08)
        # the heel of the hand under the thumb, lean, so the palm has a little meat but stays bony
        f.add(Ellipsoid(A(Wv + dv * 0.22 + tsv * 0.08 + nv * 0.03), (0.098, 0.104, 0.090)), k=0.06)
        for fname, sc in (("Index", 1.0), ("Middle", 1.05), ("Ring", 0.98), ("Pinky", 0.88)):
            fp = [Vector(B[f"{sd}{fname}1"][0])] + [Vector(B[f"{sd}{fname}{i}"][1]) for i in (1, 2, 3)]
            # tendon ridge on the back of the hand, wrist to knuckle
            f.add(RoundCone(A(Wv + dv * 0.14 + (fp[0] - Kv) * 0.3 - nv * 0.040), A(fp[0] - nv * 0.022), 0.028, 0.040), k=0.045)
            f.add(Ellipsoid(A(fp[0] - nv * 0.014), (0.068 * sc, 0.068 * sc, 0.068 * sc)), k=0.028)
            _digit(f, A, fp, 0.078 * sc)
        tp = [Vector(B[f"{sd}Thumb1"][0])] + [Vector(B[f"{sd}Thumb{i}"][1]) for i in (1, 2, 3)]
        # the web: a flat sheet of skin from the side of the palm out along the thumb's first segment, so the thumb
        # grows out of the hand instead of sprouting from the wrist
        web_n = (tp[2] - tp[1]).cross(dv).normalized()          # the web is a sheet in the plane the thumb opens in
        f.add(RoundCone(A(Wv + dv * 0.24 + tsv * 0.05 + nv * 0.02), A(tp[1].lerp(tp[2], 0.42)), 0.105, 0.07,
                        squash=(A(web_n), 1.6)), k=0.07)
        _digit(f, A, tp, 0.090, k_root=0.06)
        pieces.append((sdf_object("p_hand_" + sd[0], f, "hand", tris=4900, relax=8), "Hands", ("hand", side)))
    return pieces
