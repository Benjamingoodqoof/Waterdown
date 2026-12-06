"""The Attendant's skeleton (rest pose), in studs. 1 Blender unit = 1 stud.

Hips at the origin, faces -Y, his left is +X, floor at z = FLOOR. 8.6 studs to the top of the cap.
Names follow the other REM CYCLE monsters (Roblox R15 style). Extras:
  Neck                 - the glass neck between the collar and the head
  Head                 - the glass bulb with the cap (Roblox finds a Head)
  MaskLeft/MaskRight   - the two halves of the white pod mask (they can part to open the slit)
  LeafLeft/LeafRight   - the two glass leaves on the sides of the head
  fingers              - three bones each; the claws are the last bone
  CoatFrontLeft/Right, CoatBackLeft/Right - the coat's four flaps, hinged at the waist; they hang from the hips
                         and only swing out when a thigh pushes them
Rest pose: neutral stand, legs side by side, arms hanging a little away from the body, palms turned half back,
long fingers loosely curled.
"""
import math
from mathutils import Vector, Quaternion

FLOOR = -4.3


def H(h):
    """Height above the floor -> z."""
    return h + FLOOR


# head frame
HEAD_AXIS_X = 0.0
HEAD_Y = -0.36          # the bulb's vertical axis sits this far forward of the hips (the head juts forward on a
                        # slanting neck, ahead of the collar, as in the concept's profile)
NECK0 = Vector((0.0, -0.14, H(7.08)))   # in the neck opening inside the collar; the neck rises out of it at a slant
HEAD_DZ = 0.0         # the head (bulb, mask, cap, leaves) sits this much lower than its design heights


def HH(h):
    """Head design height -> z."""
    return H(h) + HEAD_DZ


NECK1 = Vector((0.0, HEAD_Y - 0.02, HH(7.53)))

# name: (head, tail, parent)
BONES = {
    "Root": ((0, 0, 0), (0, 0, 0.6), None),
    "HumanoidRootNode": ((0, 0, 0), (0, 0, 0.6), "Root"),
    "LowerTorso": ((0, 0, 0), (0, 0.0, H(5.75)), "HumanoidRootNode"),
    "UpperTorso": ((0, 0.0, H(5.75)), tuple(NECK0), "LowerTorso"),
    "Neck": (tuple(NECK0), tuple(NECK1), "UpperTorso"),
    "Head": (tuple(NECK1), (0, HEAD_Y, HH(8.62)), "Neck"),
    "MaskLeft": ((0.07, HEAD_Y - 0.30, HH(8.21)), (0.02, HEAD_Y - 0.45, HH(7.33)), "Head"),
    "MaskRight": ((-0.07, HEAD_Y - 0.30, HH(8.21)), (-0.02, HEAD_Y - 0.45, HH(7.33)), "Head"),
    "LeafLeft": ((0.12, HEAD_Y + 0.0, HH(7.53)), (0.50, HEAD_Y + 0.15, HH(8.28)), "Head"),
    "LeafRight": ((-0.12, HEAD_Y + 0.0, HH(7.53)), (-0.50, HEAD_Y + 0.15, HH(8.28)), "Head"),
    # the coat's flaps: each hinged on the coat's surface at the waist (COAT_HINGE above the floor, where the front
    # opens), down to the hem
    "CoatFrontLeft": ((0.30, -0.27, H(5.30)), (0.33, -0.42, H(3.95)), "LowerTorso"),
    "CoatFrontRight": ((-0.30, -0.27, H(5.30)), (-0.33, -0.42, H(3.95)), "LowerTorso"),
    "CoatBackLeft": ((0.28, 0.29, H(5.30)), (0.30, 0.36, H(3.80)), "LowerTorso"),
    "CoatBackRight": ((-0.28, 0.29, H(5.30)), (-0.30, 0.36, H(3.80)), "LowerTorso"),
}
COAT_HINGE = 5.30

_ARM = [  # (bone, head, tail) for his left; the right side mirrors x
    # the arm hangs from the shoulder at the back third of the torso, under the rounded hump of the upper back
    # (overlapping the torso, not set behind it), angling out toward the elbow as in the concept's front view;
    # the forearm angles forward so the hand hangs in front of the thigh
    ("UpperArm", (0.85, 0.26, H(6.90)), (1.20, 0.39, H(5.30))),
    ("LowerArm", (1.20, 0.39, H(5.30)), (1.40, -0.07, H(3.56))),
    ("Hand", (1.40, -0.07, H(3.56)), (1.44, -0.39, H(2.84))),
]
_LEG = [
    ("UpperLeg", (0.22, 0.0, 0.0), (0.185, -0.03, H(2.20))),
    ("LowerLeg", (0.185, -0.03, H(2.20)), (0.18, 0.04, H(0.30))),
    ("Foot", (0.18, 0.04, H(0.30)), (0.30, -0.76, H(0.08))),
]


def hand_frame():
    """Left hand: wrist W, knuckle centre K, down d, palm normal n (facing in and back, so the claws, hanging
    from knuckles pitched forward, curl down and back toward the thigh), thumb side ts (forward and in)."""
    W = Vector(_ARM[2][1])
    K = Vector(_ARM[2][2])
    d = (K - W).normalized()
    n = Vector((-0.86, 0.42, -0.10))      # the palm faces the thigh (a little back), as in the concept
    n = (n - d * n.dot(d)).normalized()
    ts = d.cross(n).normalized()
    if ts.dot(Vector((-0.7, -0.7, 0))) < 0:
        ts = -ts
    return W, K, d, n, ts


def _rot(v, axis, deg):
    return Quaternion(axis.normalized(), math.radians(deg)) @ v


def _finger(k, lens, splay, curls, n, ts, d):
    """Knuckle k, three joints; splay rotates toward the thumb side, curls bend toward the palm."""
    pts = [Vector(k)]
    base = _rot(d, d.cross(ts), splay)         # +splay leans toward the thumb side
    ang = 0.0
    for L, c in zip(lens, curls):
        ang += c
        dd = _rot(base, base.cross(n), ang)    # rotate toward the palm normal
        pts.append(pts[-1] + dd * L)
    return [tuple(p) for p in pts]


def finger_points():
    W, K, d, n, ts = hand_frame()
    up = -d
    fingers = {
        # long bony fingers, gently spread and hooking in toward the palm, the curl growing toward the claws
        "Index": _finger(K + ts * 0.165 + up * 0.03 + n * 0.005, (0.48, 0.42, 0.52), 13, (10, 22, 34), n, ts, d),
        "Middle": _finger(K + ts * 0.055 + n * 0.005, (0.53, 0.46, 0.56), 3, (10, 23, 35), n, ts, d),
        "Ring": _finger(K - ts * 0.058 + up * 0.02 + n * 0.005, (0.50, 0.43, 0.52), -7, (11, 24, 36), n, ts, d),
        "Pinky": _finger(K - ts * 0.165 + up * 0.07 + n * 0.005, (0.43, 0.38, 0.45), -16, (12, 25, 38), n, ts, d),
    }
    # the thumb: one smooth arc, like a relaxed thumb. It leaves the palm on the thumb side angled out toward the leg
    # and curls steadily back toward the fingers, each bone turning a little more down than the one before (no sharp
    # turn), so the claw carries on the same curve and its point hooks in toward the fingers
    def tdir(deg, s_):
        a_ = math.radians(deg)
        return (d * math.cos(a_) + n * math.sin(a_) + ts * s_).normalized()
    t0 = W + d * 0.16 + ts * 0.08 + n * 0.02
    t1 = t0 + tdir(38, 0.15) * 0.26
    t2 = t1 + tdir(22, 0.05) * 0.30
    t3 = t2 + tdir(6, -0.12) * 0.46
    fingers["Thumb"] = [tuple(p) for p in (t0, t1, t2, t3)]
    return fingers


def mirror(p):
    return (-p[0], p[1], p[2])


def all_bones():
    bones = dict(BONES)
    fingers = finger_points()
    for side, mx in (("Left", lambda p: tuple(p)), ("Right", mirror)):
        parent = "UpperTorso"
        for name, h, t in _ARM:
            bones[side + name] = (mx(h), mx(t), parent)
            parent = side + name
        for f, pts in fingers.items():
            par = side + "Hand"
            for k in range(3):
                bones[f"{side}{f}{k + 1}"] = (mx(pts[k]), mx(pts[k + 1]), par)
                par = f"{side}{f}{k + 1}"
        parent = "LowerTorso"
        for name, h, t in _LEG:
            bones[side + name] = (mx(h), mx(t), parent)
            parent = side + name
    return bones


def build_rig(name="Attendant_Rig"):
    import bpy
    old = bpy.data.objects.get(name)
    if old:
        bpy.data.objects.remove(old, do_unlink=True)
    arm = bpy.data.armatures.new(name)
    ob = bpy.data.objects.new(name, arm)
    bpy.context.scene.collection.objects.link(ob)
    bpy.context.view_layer.update()
    for o in list(bpy.context.view_layer.objects):
        if o is not None:
            o.select_set(False)
    ob.select_set(True)
    bpy.context.view_layer.objects.active = ob
    bpy.ops.object.mode_set(mode="EDIT")
    eb = arm.edit_bones
    data = all_bones()
    for bname, (h, t, parent) in data.items():
        b = eb.new(bname)
        b.head, b.tail = Vector(h), Vector(t)
        b.roll = 0.0
    for bname, (h, t, parent) in data.items():
        if parent:
            b = eb[bname]
            b.parent = eb[parent]
            b.use_connect = (Vector(eb[parent].tail) - Vector(h)).length < 1e-4
    for b in eb:
        b.align_roll(Vector((0, -1, 0)) if abs(b.vector.normalized().z) > 0.7 else Vector((0, 0, 1)))
    for b in eb:
        b.use_deform = b.name not in ("Root", "HumanoidRootNode")
    bpy.ops.object.mode_set(mode="OBJECT")
    for pb in ob.pose.bones:
        pb.rotation_mode = "QUATERNION"
    arm.display_type = "OCTAHEDRAL"
    ob.show_in_front = True
    return ob
