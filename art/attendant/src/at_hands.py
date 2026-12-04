"""The hands: big, long, bony porcelain hands with five long digits that hook inward into needle claws. Sculpted as
signed distance fields, angular rather than soft, as in the concept: each bone is a straight tapered segment, the
joints show as crisp bends, the metacarpals fan across a flat back of the hand and end in the knuckles, and the last
bone of each digit is a long needle claw.
Needs at_common, at_sdf, at_rig, at_head (sdf_object) loaded."""
import numpy as np
from mathutils import Vector


def _digit(f, A, pts, r0, nv, taper=(0.80, 0.64), k_root=0.03, hook=0.07):
    """A digit along the bone points pts (knuckle, two joints, tip): straight, tapered bones meeting at crisp,
    angular joints (the bend itself shows the joint, as in the concept; no round swellings), the last bone drawn out
    into a long, straight needle claw that hooks a little toward the palm near its point.
    nv: the palm normal (the side the claw hooks toward)."""
    p0, p1, p2, p3 = pts
    t1, t2 = taper
    f.add(RoundCone(A(p0), A(p1), r0, r0 * t1), k=k_root)
    f.add(RoundCone(A(p1), A(p2), r0 * t1 * 0.98, r0 * t2), k=0.012)
    # the claw: a cone to a needle point, bowed slightly away from the palm so the point hooks in
    L = (p3 - p2).length
    ctrl = p2.lerp(p3, 0.5) - nv * (L * hook)
    N = 7
    c = [p2 * ((1 - t) ** 2) + ctrl * (2 * t * (1 - t)) + p3 * (t * t) for t in [i / N for i in range(N + 1)]]
    for i in range(N):
        ra = max(0.0022, r0 * t2 * 0.97 * (1 - i / N))
        rb = max(0.0022, r0 * t2 * 0.97 * (1 - (i + 1) / N))
        f.add(RoundCone(A(c[i]), A(c[i + 1]), ra, rb), k=0.006 if i else 0.012)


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
        f = Field(lo, hi, 0.0068)
        A = lambda v: np.array(tuple(v))
        # wrist (runs up inside the cuff) and a long, thin palm, flat front to back
        f.add(RoundCone(A(Wv - dv * 0.26), A(Wv + dv * 0.08), 0.120, 0.132, squash=(A(nv), 1.45)))
        f.add(RoundCone(A(Wv + dv * 0.06), A(Kv - dv * 0.06), 0.140, 0.180, squash=(A(nv), 2.3)), k=0.07)
        # the heel of the hand under the thumb: lean, so the palm stays bony
        f.add(Ellipsoid(A(Wv + dv * 0.26 + tsv * 0.07 + nv * 0.035), (0.080, 0.092, 0.075)), k=0.06)
        for fname, sc in (("Index", 1.0), ("Middle", 1.05), ("Ring", 0.98), ("Pinky", 0.88)):
            fp = [Vector(B[f"{sd}{fname}1"][0])] + [Vector(B[f"{sd}{fname}{i}"][1]) for i in (1, 2, 3)]
            # the metacarpal: a bone fanning from the wrist to the knuckle along the back of the hand, its head the
            # knuckle (no separate ball), with shallow valleys between the bones
            base = Wv + dv * 0.10 + (fp[0] - Kv) * 0.45 - nv * 0.030
            f.add(RoundCone(A(base), A(fp[0] - nv * 0.012), 0.036, 0.052 * sc), k=0.035)
            _digit(f, A, fp, 0.074 * sc, nv)
        tp = [Vector(B[f"{sd}Thumb1"][0])] + [Vector(B[f"{sd}Thumb{i}"][1]) for i in (1, 2, 3)]
        # the web: a flat sheet of skin from the side of the palm out along the thumb's first bone, so the thumb
        # grows out of the hand
        web_n = (tp[2] - tp[1]).cross(dv).normalized()
        f.add(RoundCone(A(Wv + dv * 0.20 + tsv * 0.05 + nv * 0.02), A(tp[1].lerp(tp[2], 0.45)), 0.100, 0.068,
                        squash=(A(web_n), 1.7)), k=0.06)
        _digit(f, A, tp, 0.100, nv, taper=(0.90, 0.74), k_root=0.05, hook=-0.06)
        pieces.append((sdf_object("p_hand_" + sd[0], f, "hand", tris=4950, relax=4), "Hands", ("hand", side)))
    return pieces
