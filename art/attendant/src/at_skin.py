"""Weights. Each piece gets weights from the bones it should follow, before the pieces are joined into parts:
the nearest bone of the piece's candidates wins, and within a blend distance of a joint it shares with the parent
or child bone (so elbows, knees and finger joints bend smoothly). The trim lying on the jacket copies the jacket's
weights under it. The coat follows the hips, and below the waist its four flaps (never the legs)."""
import math
from mathutils import Vector

FINGERS = ("Index", "Middle", "Ring", "Pinky", "Thumb")


def bone_table():
    T = {}
    for n_, (h, t, p) in all_bones().items():
        h, t = Vector(h), Vector(t)
        T[n_] = (h, t, p, (t - h).length, (t - h).normalized())
    return T


def seg_dist(p, h, t):
    ht = t - h
    L2 = ht.dot(ht)
    u = max(0.0, min(1.0, (p - h).dot(ht) / L2))
    return (p - (h + ht * u)).length


def _bw(name, bw):
    if name in bw:
        return bw[name]
    g = name.replace("Left", "").replace("Right", "")
    if g in bw:
        return bw[g]
    if any(g.startswith(f) for f in FINGERS):
        return bw.get("finger", 0.035)
    return bw.get("default", 0.1)


def chain_w(p, cands, T, bw):
    best = min(cands, key=lambda n_: seg_dist(p, T[n_][0], T[n_][1]))
    h, t, par, L, d = T[best]
    s = (p - h).dot(d)
    b0 = _bw(best, bw)
    if par in cands and s < b0:
        k = ss(-b0, b0, s)
        return {best: k, par: 1.0 - k}
    kids = [c for c in cands if T[c][2] == best]
    if kids and s > L - b0:
        c = min(kids, key=lambda n_: seg_dist(p, T[n_][0], T[n_][1]))
        k = ss(-b0, b0, s - L)
        return {best: 1.0 - k, c: k}
    return {best: 1.0}


def spec_fn(spec, T):
    if spec == "skirt":
        # the coat hangs from the hips; below its hinge (at the waist) it bends onto its four flaps, front and back,
        # left and right, which only swing out when a thigh pushes them (the legs never pull it about)
        def fn(p):
            f = ss(COAT_HINGE, COAT_HINGE - 0.5, p.z - FLOOR)
            w = {"LowerTorso": 1.0 - f}
            if f > 1e-4:
                front = ss(0.10, -0.10, p.y - 0.03)
                lf = ss(-0.24, 0.0, p.x)            # the front seam is a little to his right of centre
                lb = ss(-0.12, 0.12, p.x)
                w["CoatFrontLeft"] = f * front * lf
                w["CoatFrontRight"] = f * front * (1 - lf)
                w["CoatBackLeft"] = f * (1 - front) * lb
                w["CoatBackRight"] = f * (1 - front) * (1 - lb)
            return w
        return fn
    if spec == "head":
        return lambda p: {"Head": 1.0}
    if spec == "mask":
        return lambda p: chain_w(p, ["Head", "MaskLeft" if p.x >= 0 else "MaskRight"], T, {"default": 0.10})
    simple = {
        "spine": (["LowerTorso", "UpperTorso", "Neck"], {"default": 0.28}),
        "collar": (["UpperTorso", "Neck"], {"default": 0.10}),
        "seat": (["LowerTorso", "LeftUpperLeg", "RightUpperLeg"], {"default": 0.15}),
        "neck": (["UpperTorso", "Neck", "Head"], {"default": 0.05}),
    }
    if spec in simple:
        c, bw = simple[spec]
        return lambda p: chain_w(p, c, T, bw)
    kind, side = spec
    if kind == "rigid":
        return lambda p: {side: 1.0}
    sd = "Left" if side > 0 else "Right"
    if kind == "arm":
        c, bw = ["UpperTorso", sd + "UpperArm", sd + "LowerArm", sd + "Hand"], {"UpperArm": 0.16, "LowerArm": 0.12, "Hand": 0.08}
    elif kind == "hand":
        c = [sd + "LowerArm", sd + "Hand"] + [f"{sd}{f}{i}" for f in FINGERS for i in (1, 2, 3)]
        bw = {"Hand": 0.06, "LowerArm": 0.06, "finger": 0.035}
    elif kind == "leg":
        c, bw = ["LowerTorso", sd + "UpperLeg", sd + "LowerLeg"], {"UpperLeg": 0.18, "LowerLeg": 0.14}
    elif kind == "leaf":
        c, bw = ["Head", sd.replace("Left", "LeafLeft").replace("Right", "LeafRight")], {"default": 0.15}
    else:
        raise ValueError(spec)
    return lambda p: chain_w(p, c, T, bw)


SURFACE = {}       # "jacket": the jacket shell, whose weights the pieces lying on it copy


def transfer(ob, src):
    """Copies weights from the surface of src: each vertex takes the weights at the nearest point on src (blended
    across that face), so trim lying on a surface moves exactly with it."""
    from mathutils.bvhtree import BVHTree
    from mathutils.interpolate import poly_3d_calc
    sv = [v.co.copy() for v in src.data.vertices]
    polys = [list(p.vertices) for p in src.data.polygons]
    tree = BVHTree.FromPolygons(sv, polys)
    names = {vg.index: vg.name for vg in src.vertex_groups}
    sw = [{names[g.group]: g.weight for g in v.groups} for v in src.data.vertices]
    groups = {}
    for v in ob.data.vertices:
        loc, _, fi, _ = tree.find_nearest(v.co)
        ids = polys[fi]
        w = {}
        for i, b in zip(ids, poly_3d_calc([sv[i] for i in ids], loc)):
            for g, x in sw[i].items():
                w[g] = w.get(g, 0.0) + b * x
        for g, x in w.items():
            if x < 1e-4:
                continue
            vg = groups.get(g) or ob.vertex_groups.get(g) or ob.vertex_groups.new(name=g)
            groups[g] = vg
            vg.add([v.index], x, "REPLACE")


def assign(ob, spec, T=None):
    if spec == "pre":                 # weighted when it was built
        return
    if spec == "surface":             # lies on the jacket: moves with it
        return transfer(ob, SURFACE["jacket"])
    T = T or bone_table()
    fn = spec_fn(spec, T)
    groups = {}
    for v in ob.data.vertices:
        for g, w in fn(v.co).items():
            if w < 1e-4:
                continue
            vg = groups.get(g) or ob.vertex_groups.get(g) or ob.vertex_groups.new(name=g)
            groups[g] = vg
            vg.add([v.index], w, "REPLACE")


def unweighted(ob):
    return sum(1 for v in ob.data.vertices if not any(g.weight > 1e-4 for g in v.groups))


def bind(ob, rig_ob):
    ob.parent = rig_ob
    ob.matrix_parent_inverse.identity()
    m = ob.modifiers.get("Armature") or ob.modifiers.new("Armature", "ARMATURE")
    m.object = rig_ob
    m.use_vertex_groups = True
    m.use_bone_envelopes = False


def limit_normalise(ob):
    import bpy
    for o in list(bpy.context.view_layer.objects):
        if o is not None:
            o.select_set(False)
    ob.select_set(True)
    bpy.context.view_layer.objects.active = ob
    bpy.ops.object.vertex_group_limit_total(group_select_mode="ALL", limit=4)
    bpy.ops.object.vertex_group_normalize_all(group_select_mode="ALL", lock_active=False)
