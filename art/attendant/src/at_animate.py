#!/usr/bin/env python3
"""Keyframes the Attendant's animations into his .blend: in place, 30 fps, looping (the last frame equals the first),
plain rotation keys (LowerTorso also has location keys). So far: Idle, Walk and Run.

None of them is played from the bind pose (arms hanging out stiffly, legs locked). Each has its own pose, set in
the tables below. He is a predator keeping up a professional front: upright, chest up and shoulders square, but
hinged forward at the hips and leaning in, his neck pushed forward and his head held level, locked on whoever is in
front of him.

Idle (180 frames, 6 s): what he plays whenever he stands still between moves, an even loop with no one-off moment.
Soft knees, the right foot back, the arms carried forward of the coat with the claws fanned and half-hooked.
  - he swells twice, slowly: the chest lifts, the hips rise, and the arms and head ride with it a little
    (controlled, not a heaving human breath);
  - his claws flex, one hand then the other: the fingers hook in one after another, little finger first, hold,
    and ease back open, the wrist flexing a touch with them.

Walk (48 frames, 1.6 s, two steps): long, measured strides. Each foot lands on its heel, rolls flat, and peels off
over the toe of its stiff shoe; the hips rise and fall just enough for the legs to reach, so the knees never lock.
The pelvis turns and dips a little with each step and the shoulders turn against it; the head stays level and
locked ahead. The arms swing only a little, from the shoulder, the elbow following late; the hands hang loose and
trail the swing at the wrist, and the claws trail it further still, curling as the arm comes forward and opening
as it goes back.

Run (20 frames, 0.67 s, two steps): the chase, where the professional front drops. He pitches further forward from
the hips and runs in long, low strides with a moment in the air between them: each foot lands flat on its stiff
shoe just ahead of him and pushes off well behind, the heel kicks up behind and the knee drives through. The hips
are lowest as each foot takes his weight and highest in the middle of the time in the air. The pelvis turns with the legs and the shoulders against
it, and each landing jolts through the chest, but the head stays level and locked on whoever he is chasing. The
long arms swing loose from the shoulder, the forearms, hands and claws dragging behind the swing, the claws fanned
open and hooking as they go.

Run it after build.py, which rebuilds the .blend from scratch without any actions:
    python3 at_animate.py ../Attendant.blend [OUT.blend]
"""
import math
import os
import sys

import bpy
import numpy as np
from mathutils import Matrix, Quaternion, Vector
from mathutils.bvhtree import BVHTree

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.normpath(os.path.join(HERE, "..", "..", "shared")))
import anim_core as A  # noqa: E402
from anim_core import cwave, ease, wave  # noqa: E402

RIG = "Attendant_Rig"
SIDES = ("Left", "Right")
FINGERS = ("Pinky", "Ring", "Middle", "Index")      # the order the claws hook in
FLOOR = -4.3
IDLE_T, WALK_T, RUN_T = 180, 48, 20
CURL = {}          # (side, bone) -> the axis (rest armature space) that curls that bone toward the palm
PALM = {}          # side -> the way his palm faces at rest (the way the claws curl), armature space
SPREAD = {}        # (side, finger) -> the axis that fans that finger away from the middle one
ANKLE, HIP, LEG = {}, {}, {}   # side -> the ankle and hip joints at rest, and the leg's length (hip to ankle)
SOLE = {}          # side -> the shoe's underside at rest, relative to the ankle (y, z)
ARMS = {}          # (action, side) -> the arm's resting rotations (upper arm, forearm, hand) in that action
HIP_Z = []         # the walk's pelvis height at each frame
RUN_Z = []         # the run's
SPEEDS = {}        # action -> ground speed (studs/s)
# the coat: its four flaps hang from the hips and only swing out as far as a thigh pushes them
FLAPS = {"CoatFrontLeft": (-1, 1), "CoatFrontRight": (-1, -1), "CoatBackLeft": (1, 1), "CoatBackRight": (1, -1)}
COAT = {}          # what the clearance test needs: the coat lining's heightfields and the trousers' points and weights
COAT_ANG = {}      # (action, frame) -> {flap: deg it swings out}
COAT_GAP = 0.03    # studs kept between the trousers and the coat's lining
COAT_SEAM = -0.12  # x of the front seam, between the front flaps

# Armature space, studs: +x is his left, -y his front, the floor at z = -4.3, the hips at the origin.
POSE = {   # the idle
    "drop": 0.022,           # the hips sink this much, so the knees soften (about 12 deg)
    "ankle": {"Left": Vector((0.24, -0.06, -4.0)), "Right": Vector((-0.24, 0.13, -4.0))},     # right foot back
    "toe_out": {"Left": 4.0, "Right": 11.0},                                                   # deg
    "hips": 3.0,             # deg the hips hinge forward (the legs keep the feet planted)
    "chest": 7.0,            # deg about x (+ tips forward), on top of the 3 deg lean in the rest pose
    "neck": 12.0,            # the neck pushed forward...
    "head": -14.0,           # ...and the head tipped back against it, so it stays level and looks ahead
    "wrist": {"Left": Vector((1.26, -0.88, -0.40)), "Right": Vector((-1.26, -0.84, -0.42))},
    "elbow": {"Left": Vector((0.6, 1.0, 0.0)), "Right": Vector((-0.6, 1.0, 0.0))},            # elbows back and out
    "hand": {"Left": Vector((-0.02, -0.42, -1.0)), "Right": Vector((0.02, -0.42, -1.0))},      # wrist to knuckles
    "palm": {"Left": Vector((-0.50, 0.86, 0.0)), "Right": Vector((0.50, 0.86, 0.0))},           # the way palms face
    "finger": (6.0, 10.0, 14.0),    # the claws' half-hook, deg at each joint from the knuckle
    "thumb": (4.0, 6.0, 8.0),
    "spread": {"Pinky": 7.0, "Ring": 3.0, "Middle": 0.0, "Index": 5.0},      # deg each claw fans out
    # the swell, twice a loop
    "breath": 2.4,           # deg the chest lifts back
    "rise": 0.016,           # studs the hips rise
    "carry": 0.45,           # how much of the chest's lift the arms ride (the rest is taken back at the shoulder)
    "head_ride": 0.5,        # how much of it the head rides
}

WALK = {
    "duty": 0.6,             # the part of the cycle each foot is on the ground
    "stride": 3.2,           # studs a foot travels while it is down
    "lift": 0.36,            # how high the ankle rises mid-swing (studs)
    "dangle": 6.0,           # toes down mid-swing (deg)
    "heel": 12.0, "heel_s": 0.14,   # toes up at heel strike (deg), and the part of the stance the heel roll takes
    "toe": 22.0, "toe_s": 0.74,     # heel up at toe-off (deg), and where in the stance it starts
    "heel_y": 0.38, "toe_y": -0.86,  # the shoe's heel and toe tip (y at rest), the two points it rolls over
    "reach": 0.997,          # how near to straight a leg ever gets
    "splay": 0.06,           # knees a touch out
    "hips": 3.0, "chest": 7.0, "neck": 12.0, "head": -14.0,     # the same carriage as the idle
    "yaw": 5.0,              # deg the pelvis turns with each step (the leading leg's hip forward)
    "counter": 8.0,          # deg the chest turns back against it (so the shoulders turn 3 deg the other way)
    "roll": 2.0,             # deg the pelvis dips toward the swinging leg
    "sway": 0.035,           # studs the hips shift over the standing foot
    "pitch": 1.0,            # deg the chest rocks with the bob
    "wrist": {"Left": Vector((1.38, -0.60, -0.66)), "Right": Vector((-1.38, -0.60, -0.66))},  # elbows bent ~30 deg
    "elbow": {"Left": Vector((0.6, 1.0, 0.0)), "Right": Vector((-0.6, 1.0, 0.0))},
    "hand": {"Left": Vector((-0.02, -0.22, -1.0)), "Right": Vector((0.02, -0.22, -1.0))},
    "palm": {"Left": Vector((-0.55, 0.84, 0.0)), "Right": Vector((0.55, 0.84, 0.0))},
    "arm": 7.0, "arm_lag": 0.04,         # deg each way the arm swings from the shoulder, and how late after the leg
    "elbow_amp": 4.0, "elbow_lag": 0.08,  # the elbow bends a little more as the arm comes forward, a little late
    "hand_amp": 9.0, "hand_lag": 0.08,   # deg the loose hand trails the swing at the wrist
    "finger_amp": (4.0, 6.0, 8.0), "finger_lag": (0.12, 0.15, 0.18),   # and the claws, joint by joint, later still
}

RUN = {
    "duty": 0.25,            # the part of the cycle each foot is on the ground (both are off between steps)
    "stride": 3.33,          # studs a foot travels while it is down
    "behind": 0.42,          # studs the foot's time down is set back: it lands just ahead of him, pushes off well behind
    "lift": 1.9,             # how high the heel kicks up behind (studs, at the ankle)
    "kick": 0.8,             # > 0: the foot rises early in the swing (the heel kicked up behind), comes down late
    "out": 0.12,             # studs the swinging foot swings out, to pass clear of the other leg
    "dangle": 16.0,          # toes down mid-swing (deg)
    "land": 5.0, "land_s": 0.2,     # toes down at landing (deg: he lands flat, a touch onto the ball), settling flat
    "toe": 30.0, "toe_s": 0.45,     # heel up at toe-off (deg), and where in the stance it starts
    "toe_y": -0.86,                 # the shoe's toe tip (y at rest), the point it rolls over
    "tangent": 0.5,          # how much of the ground speed the foot keeps as it leaves the floor and comes back to it
    "bounce": 0.24,          # studs the hips rise and fall: lowest as a foot takes his weight, highest in the air
    "low": 0.45,             # when in a foot's time down the hips are lowest
    "reach": 0.99,           # how near to straight the standing leg ever gets
    "splay": 0.06, "swing_splay": 0.25,   # knees a touch out, and further out as a leg swings through (to pass clear)
    "hips": 15.0, "chest": 15.0, "neck": 12.0,   # pitched well forward of the walk; the head keeps level
    "yaw": 6.0,              # deg the pelvis turns with each step
    "counter": 11.0,         # deg the chest turns back against it
    "roll": 2.5,             # deg the pelvis dips toward the swinging leg
    "sway": 0.02,            # studs the hips shift over the standing foot
    "jolt": 3.0,             # deg each landing jolts the chest forward
    # the arms hang long and loose (elbows bent ~35 deg), swinging from the shoulder
    "wrist": Vector((0.62, -0.55, -3.18)),      # the wrist from the shoulder, in the world (left; the right mirrors)
    "elbow": Vector((0.5, 1.0, 0.0)),           # elbows back and out
    "hand": Vector((-0.04, -0.30, -1.0)),       # wrist to knuckles (left)
    "palm": Vector((-0.85, 0.50, 0.0)),         # palms in and back (left)
    "arm_fwd": 27.0, "arm_back": 24.0, "arm_lag": 0.03,   # deg the arm swings forward and back, and how late
    "elbow_amp": 16.0, "elbow_lag": 0.08,  # the forearm drags: it bends in as the arm comes forward, late
    "hand_amp": 16.0, "hand_lag": 0.11,    # deg the loose hand trails the swing at the wrist
    "claw": (9.0, 13.0, 17.0), "spread": 1.5,   # the claws hooked and fanned wider than at rest
    "finger_amp": (6.0, 9.0, 12.0), "finger_lag": (0.13, 0.16, 0.19),
}


def _dir(b):
    return (b.tail_local - b.head_local).normalized()


def setup(rig):
    """Works out, from the rig, the axis each finger bone curls about. The fingers curl the way the middle finger
    already bends at rest (from its first bone toward its claw), and the thumb closes toward the knuckles. Also
    reads the leg joints."""
    bones = rig.data.bones
    for side in SIDES:
        h = _dir(bones[f"{side}Hand"])
        n = _dir(bones[f"{side}Middle3"]) - _dir(bones[f"{side}Middle1"])
        n = (n - h * n.dot(h)).normalized()
        PALM[side] = n
        CURL[(side, "Hand")] = h.cross(n).normalized()
        for fn in FINGERS:
            for k in (1, 2, 3):
                CURL[(side, f"{fn}{k}")] = _dir(bones[f"{side}{fn}{k}"]).cross(n).normalized()
            off = bones[f"{side}{fn}1"].head_local - bones[f"{side}Middle1"].head_local
            SPREAD[(side, fn)] = n if n.cross(_dir(bones[f"{side}{fn}1"])).dot(off) >= 0 else -n
        kn = (bones[f"{side}Index1"].head_local + bones[f"{side}Middle1"].head_local) / 2
        for k in (1, 2, 3):
            b = bones[f"{side}Thumb{k}"]
            y = _dir(b)
            t = kn - b.head_local
            t = (t - y * t.dot(y)).normalized()
            CURL[(side, f"Thumb{k}")] = y.cross(t).normalized()
        ANKLE[side] = bones[f"{side}Foot"].head_local.copy()
        a = ANKLE[side]
        SOLE[side] = [(v.co.y - a.y, v.co.z - a.z) for v in bpy.data.objects["Shoes"].data.vertices
                      if v.co.x * (1 if side == "Left" else -1) > 0 and v.co.z < FLOOR + 0.12]
        HIP[side] = bones[f"{side}UpperLeg"].head_local.copy()
        LEG[side] = bones[f"{side}UpperLeg"].length + bones[f"{side}LowerLeg"].length
    coat_setup(rig)


def coat_setup(rig):
    """The coat's lining as two heightfields seen from inside it (how far forward the front flaps' lining is, and how
    far back the back flaps', at each x and height), and the trousers' points round the hips with their weights."""
    me = bpy.data.objects["CoatTails"].data
    tree = BVHTree.FromPolygons([v.co.copy() for v in me.vertices], [list(p.vertices) for p in me.polygons])
    xs, zs = np.arange(-0.80, 0.8001, 0.02), np.arange(-0.80, 0.6201, 0.02)
    fields = {}
    for sgn in (-1, 1):
        Y = np.full((len(xs), len(zs)), np.nan)
        for i, x in enumerate(xs):
            for j, z in enumerate(zs):
                hit = tree.ray_cast(Vector((x, 0.03, z)), Vector((0, sgn, 0)), 1.5)[0]
                if hit is not None:
                    Y[i, j] = hit.y
        fields[sgn] = Y
    legs = bpy.data.objects["Legs"]
    names = ["LowerTorso", "LeftUpperLeg", "RightUpperLeg", "LeftLowerLeg", "RightLowerLeg"]
    gi = {legs.vertex_groups[n].index: k for k, n in enumerate(names) if n in legs.vertex_groups}
    pts, ws = [], []
    for v in legs.data.vertices:
        if -1.4 < v.co.z < 0.55:         # the trouser tops above the hips stay put under the coat
            w = np.zeros(len(names))
            for g in v.groups:
                if g.group in gi:
                    w[gi[g.group]] = g.weight
            if w.sum() > 1e-6:
                pts.append(tuple(v.co) + (1.0,))
                ws.append(w / w.sum())
    bones = rig.data.bones
    COAT.update(xs=xs, zs=zs, fields=fields, names=names, pts=np.array(pts), w=np.array(ws),
                hinge={n: np.array(bones[n].head_local) for n in FLAPS})


# ---------------------------------------------------------------- posing helpers
def align(an, name, y_dir, ref_rest, ref_dir):
    """Turns a bone (in place) so it points along y_dir, rolled so that `ref_rest` (a direction in rest armature
    space, carried along with the bone) faces as nearly along ref_dir as it can."""
    bpy.context.view_layer.update()
    pb = an.pb[name]
    rest = pb.bone.matrix_local.to_3x3()

    def frame(y, r):
        y = y.normalized()
        x = (r - y * r.dot(y)).normalized()
        return Matrix((x, y, x.cross(y))).transposed()

    R = frame(y_dir, ref_dir) @ frame(rest.col[1], ref_rest).transposed()
    m = (R @ rest).to_4x4()
    m.translation = pb.matrix.translation.copy()
    pb.matrix = m
    pb.location = (0, 0, 0)
    pb.scale = (1, 1, 1)
    bpy.context.view_layer.update()


def rotate(an, name, axis, deg):
    """Turns a posed bone about `axis` (armature space, or "X"/"Y"/"Z") through its head; its children go with it."""
    bpy.context.view_layer.update()
    pb = an.pb[name]
    t = pb.matrix.translation.copy()
    pb.matrix = Matrix.Translation(t) @ Matrix.Rotation(math.radians(deg), 4, axis) @ Matrix.Translation(-t) @ pb.matrix
    pb.location = (0, 0, 0)
    pb.scale = (1, 1, 1)
    bpy.context.view_layer.update()


def flex(an, name, axis, deg):
    """Adds a turn of `deg` about `axis` (rest armature space) to a bone, on top of its pose."""
    pb = an.pb[name]
    pb.rotation_quaternion = pb.rotation_quaternion @ A.bone_quat(pb.bone, [(axis, deg)])


def bake_arms(an, key, spine, hips, table):
    """Poses both arms by IK for an action's carriage (spine: an fk pose; hips: the pelvis offset), the forearm
    rolled with the hand so the wrist only bends, and keeps the rotations as that action's resting arms."""
    an.reset()
    an.fk(spine, loc={"LowerTorso": hips})
    for side in SIDES:
        an.two_bone(f"{side}UpperArm", f"{side}LowerArm", table["wrist"][side], table["elbow"][side])
        fore = an.pb[f"{side}LowerArm"]
        align(an, f"{side}LowerArm", fore.tail - fore.head, PALM[side], table["palm"][side])
        align(an, f"{side}Hand", table["hand"][side], PALM[side], table["palm"][side])
        ARMS[(key, side)] = tuple(an.pb[f"{side}{b}"].rotation_quaternion.copy()
                                  for b in ("UpperArm", "LowerArm", "Hand"))
    an.reset()


def set_arm(an, key, side):
    for b, q in zip(("UpperArm", "LowerArm", "Hand"), ARMS[(key, side)]):
        an.pb[f"{side}{b}"].rotation_quaternion = q
    bpy.context.view_layer.update()


def cycle(phi, start, up, hold, down):
    """A looping 0..1 pulse: rises from `start` (a fraction of the loop) over `up`, holds, falls over `down`."""
    u = (phi - start) % 1.0
    if u < up:
        return ease(u / up)
    if u < up + hold:
        return 1.0
    if u < up + hold + down:
        return 1.0 - ease((u - up - hold) / down)
    return 0.0


def claw_pose(side, finger, thumb, fan=1.0):
    """The claws: finger(fn, k) and thumb(k) give each joint's curl (deg); each claw is fanned out as in POSE (times
    fan)."""
    pose = {}
    for fn in FINGERS:
        for k in (1, 2, 3):
            pose[f"{side}{fn}{k}"] = [(CURL[(side, f"{fn}{k}")], finger(fn, k))]
        pose[f"{side}{fn}1"].insert(0, (SPREAD[(side, fn)], fan * POSE["spread"][fn]))
    for k in (1, 2, 3):
        pose[f"{side}Thumb{k}"] = [(CURL[(side, f"Thumb{k}")], thumb(k))]
    return pose


# ---------------------------------------------------------------- Idle
def claws(an, side, phi, start, stagger=0.025):
    """The claws' half-hook, plus one slow flex: the fingers hook in one after another (little finger first) by
    about 36 deg more from knuckle to tip, hold, and ease back; the thumb and the wrist close a little with them."""
    c = {fn: cycle(phi, start + stagger * i, 0.17, 0.10, 0.20) for i, fn in enumerate(FINGERS)}
    ct = cycle(phi, start + 2 * stagger, 0.17, 0.10 + stagger, 0.20)
    an.fk(claw_pose(side, lambda fn, k: POSE["finger"][k - 1] + (8.0, 12.0, 16.0)[k - 1] * c[fn],
                    lambda k: POSE["thumb"][k - 1] + (3.0, 5.0, 7.0)[k - 1] * ct))
    flex(an, f"{side}Hand", CURL[(side, "Hand")], 3.0 * cycle(phi, start, 0.17 + 3 * stagger, 0.10, 0.20 + 3 * stagger))


def idle_spine(lift):
    head = (1.0 - POSE["head_ride"]) * lift / 2       # the neck and head take back part of the chest's lift
    return {"LowerTorso": [("x", POSE["hips"])],
            "UpperTorso": [("x", POSE["chest"] - lift)],
            "Neck": [("x", POSE["neck"] + head)],
            "Head": [("x", POSE["head"] + head)]}


def idle(an, phi, f):
    swell = 0.5 - 0.5 * cwave(phi, 2)
    lift = POSE["breath"] * swell
    an.fk(idle_spine(lift), loc={"LowerTorso": (0.0, 0.0, -POSE["drop"] + POSE["rise"] * swell)})
    for side in SIDES:
        an.leg(side, POSE["ankle"][side])
        rotate(an, f"{side}Foot", "Z", POSE["toe_out"][side] * (1 if side == "Left" else -1))
        # the arms ride part of the chest's lift: the rest is taken back at the shoulder
        set_arm(an, "Idle", side)
        rotate(an, f"{side}UpperArm", "X", (1.0 - POSE["carry"]) * lift)
    claws(an, "Left", phi, 0.02)
    claws(an, "Right", phi, 0.52)
    coat(an, "Idle", f)


# ---------------------------------------------------------------- Walk
def _roll(p, pivot, deg):
    return pivot + Matrix.Rotation(math.radians(deg), 3, "X") @ (p - pivot)


def on_floor(side, a, p):
    """Sets the ankle's height so the shoe's lowest point, pitched by p (deg, + toes down), is on the floor."""
    c, sn = math.cos(math.radians(p)), math.sin(math.radians(p))
    low = min(y * sn + z * c for y, z in SOLE[side])
    return Vector((a.x, a.y, FLOOR - low)), p


def walk_foot(side, phi):
    """Where the ankle is at walk phase phi (0 = this foot's heel strike), and the foot's pitch (+ toes down).
    On the ground the foot slides back at ground speed, rolling over its heel as it lands and over its toe tip
    as it leaves (the shoe is stiff); in the air it carries on back a moment, swings through and comes in to
    land at ground speed, so it never skids."""
    W, a0 = WALK, ANKLE[side]
    d, L = W["duty"], W["stride"]

    def planted(s):
        slide = Vector((0.0, -L / 2 + L * s, 0.0))
        if s < W["heel_s"]:
            p = -W["heel"] * (1 - ease(s / W["heel_s"]))
            return on_floor(side, _roll(a0, Vector((a0.x, W["heel_y"], FLOOR)), p) + slide, p)
        if s > W["toe_s"]:
            p = W["toe"] * ease((s - W["toe_s"]) / (1 - W["toe_s"]))
            return on_floor(side, _roll(a0, Vector((a0.x, W["toe_y"], FLOOR)), p) + slide, p)
        return a0 + slide, 0.0

    if phi < d:
        return planted(phi / d)
    s = (phi - d) / (1 - d)
    (off, p_off), (on, p_on) = planted(1.0), planted(0.0)
    m = L * (1 - d) / d                                  # ground speed, in this swing's time
    y = ((2 * s ** 3 - 3 * s * s + 1) * off.y + (s ** 3 - 2 * s * s + s) * m
         + (-2 * s ** 3 + 3 * s * s) * on.y + (s ** 3 - s * s) * m)
    z = off.z + (on.z - off.z) * ease(s) + W["lift"] * math.sin(math.pi * s) ** 0.9
    pitch = p_off + (p_on - p_off) * ease(s) + W["dangle"] * math.sin(math.pi * s)
    return Vector((a0.x, y, z)), pitch


def walk_pelvis(phi):
    """The pelvis at phase phi: its turn (x, y, z deg) and its sideways shift. Phase 0 is the left heel strike."""
    W = WALK
    stand = cwave(phi, 1, -0.3)          # +1 halfway through the left foot's time on the ground
    return (W["hips"], -W["roll"] * stand, -W["yaw"] * cwave(phi)), W["sway"] * stand


def walk_hips():
    """The pelvis height through the walk: as high as both legs can reach their feet (never quite straight), smoothed
    to its lowest few harmonics so it rises and falls evenly, then lowered until the legs reach at every frame."""
    W = WALK
    need = []
    for f in range(WALK_T):
        phi = f / WALK_T
        rot, sway = walk_pelvis(phi)
        q = Quaternion()
        for ax, deg in zip("xyz", rot):
            q = Quaternion(A.AX[ax], math.radians(deg)) @ q
        c = math.inf
        for side, off in (("Left", 0.0), ("Right", 0.5)):
            a, _ = walk_foot(side, (phi + off) % 1.0)
            h = q @ HIP[side] + Vector((sway, 0.0, 0.0))
            R = W["reach"] * LEG[side]
            c = min(c, a.z + math.sqrt(R * R - (a.x - h.x) ** 2 - (a.y - h.y) ** 2) - h.z)
        need.append(c)
    n = len(need)
    smooth = []
    for i in range(n):
        v = sum(need) / n
        for k in range(1, 5):
            ck = sum(need[j] * math.cos(2 * math.pi * k * j / n) for j in range(n)) * 2 / n
            sk = sum(need[j] * math.sin(2 * math.pi * k * j / n) for j in range(n)) * 2 / n
            v += ck * math.cos(2 * math.pi * k * i / n) + sk * math.sin(2 * math.pi * k * i / n)
        smooth.append(v)
    low = max(s - c for s, c in zip(smooth, need))
    HIP_Z[:] = [s - low for s in smooth]


def walk_spine(phi):
    W = WALK
    rot, sway = walk_pelvis(phi)
    turn = W["counter"] * cwave(phi)                     # the chest turns back against the pelvis
    croll = 0.7 * W["roll"] * cwave(phi, 1, -0.3)        # and takes back most of its dip, so the shoulders stay level
    pitch = W["pitch"] * cwave(phi, 2, -0.1)
    net_turn, net_roll = turn + rot[2], croll + rot[1]   # the shoulders' turn and tilt in the world
    return ({"LowerTorso": [("x", rot[0]), ("y", rot[1]), ("z", rot[2])],
             "UpperTorso": [("x", W["chest"] + pitch), ("y", croll), ("z", turn)],
             # the neck and head undo it all, so the head stays level and looking straight ahead
             "Neck": [("x", W["neck"]), ("y", -net_roll / 2), ("z", -net_turn / 2)],
             "Head": [("x", W["head"] - pitch), ("y", -net_roll / 2), ("z", -net_turn / 2)]}, sway)


def walk(an, phi, f):
    W = WALK
    spine, sway = walk_spine(phi)
    an.fk(spine, loc={"LowerTorso": (sway, 0.0, HIP_Z[f])})
    for side, off in (("Left", 0.0), ("Right", 0.5)):
        ankle, pitch = walk_foot(side, (phi + off) % 1.0)
        an.leg(side, ankle, pitch, W["splay"] * (1 if side == "Left" else -1))
    bpy.context.view_layer.update()
    shoulders = an.pb["UpperTorso"].matrix.to_3x3().col[0].normalized()
    # each arm comes forward with the opposite leg, a touch late
    for side, peak in (("Left", 0.5 + W["arm_lag"]), ("Right", W["arm_lag"])):
        def trail(lag):          # +1 while the arm swings forward (fastest), -1 while it swings back; `lag` late
            return -wave(phi, 1, -(peak + lag))
        set_arm(an, "Walk", side)
        rotate(an, f"{side}UpperArm", shoulders, -W["arm"] * cwave(phi, 1, -peak))
        up, lo = an.pb[f"{side}UpperArm"], an.pb[f"{side}LowerArm"]
        bend = (up.tail - up.head).cross(lo.tail - lo.head).normalized()
        rotate(an, f"{side}LowerArm", bend, W["elbow_amp"] * (0.5 + 0.5 * cwave(phi, 1, -(peak + W["elbow_lag"]))))
        flex(an, f"{side}Hand", CURL[(side, "Hand")], W["hand_amp"] * trail(W["hand_lag"]))
        an.fk(claw_pose(side, lambda fn, k: POSE["finger"][k - 1] + W["finger_amp"][k - 1] * trail(W["finger_lag"][k - 1]),
                        lambda k: POSE["thumb"][k - 1] + 2.0 * trail(W["finger_lag"][k - 1])))
    coat(an, "Walk", f)
    SPEEDS["Walk"] = W["stride"] / (W["duty"] * WALK_T / A.FPS)


# ---------------------------------------------------------------- Run
def _hermite(s, p0, m0, p1, m1):
    return ((2 * s ** 3 - 3 * s * s + 1) * p0 + (s ** 3 - 2 * s * s + s) * m0
            + (-2 * s ** 3 + 3 * s * s) * p1 + (s ** 3 - s * s) * m1)


def run_foot(side, phi):
    """Where the ankle is at run phase phi (0 = this foot lands), and the foot's pitch (+ toes down). On the ground
    the foot slides back at ground speed: it lands flat, a touch onto the ball, settles, and peels off over its toe
    tip. In the air it kicks up behind, swings through under him and reaches down to land, moving back as it
    lands so it doesn't skid."""
    R, a0 = RUN, ANKLE[side]
    d, L = R["duty"], R["stride"]
    toe = Vector((a0.x, R["toe_y"], FLOOR))

    def planted(s):
        slide = Vector((0.0, R["behind"] - L / 2 + L * s, 0.0))
        if s < R["land_s"]:
            p = R["land"] * (1 - ease(s / R["land_s"]))
        elif s > R["toe_s"]:
            p = R["toe"] * ease((s - R["toe_s"]) / (1 - R["toe_s"]))
        else:
            p = 0.0
        return on_floor(side, _roll(a0, toe, p) + slide, p)

    if phi < d:
        return planted(phi / d)
    s = (phi - d) / (1 - d)
    (off, p_off), (on, p_on) = planted(1.0), planted(0.0)
    m = R["tangent"] * L * (1 - d) / d                   # ground speed, in this swing's time
    y = _hermite(s, off.y, m, on.y, m)
    up = math.sin(math.pi * (s + R["kick"] * s * (1 - s)))    # peaks a third of the way through the swing
    # it eases up off the floor, and comes down onto it (rather than skimming in low)
    z = off.z + (on.z - off.z) * ease(s) + R["lift"] * up ** (1.5 - 0.8 * s)
    x = a0.x + R["out"] * up * (1 if side == "Left" else -1)
    pitch = p_off + (p_on - p_off) * ease(s) + R["dangle"] * math.sin(math.pi * s)
    return Vector((x, y, z)), pitch


def run_pelvis(phi):
    """The pelvis at run phase phi: its turn (x, y, z deg) and its sideways shift. Phase 0 is the left foot landing."""
    R = RUN
    stand = cwave(phi, 1, -R["duty"] / 2)       # +1 halfway through the left foot's time on the ground
    return (R["hips"], -R["roll"] * stand, -R["yaw"] * cwave(phi)), R["sway"] * stand


def _pelvis_q(rot):
    q = Quaternion()
    for ax, deg in zip("xyz", rot):
        q = Quaternion(A.AX[ax], math.radians(deg)) @ q
    return q


def run_hips(n=RUN_T * 8):
    """The pelvis height through the run: an even rise and fall, twice a cycle, lowest as each foot takes his weight
    and highest in the middle of the time in the air, set as high as the standing leg can reach (never quite
    straight)."""
    R = RUN
    d = R["duty"]

    def wave_z(phi):
        return -R["bounce"] / 2 * cwave(phi, 2, -2 * d * R["low"])

    base = math.inf
    for i in range(n):
        phi = i / n
        rot, sway = run_pelvis(phi)
        q = _pelvis_q(rot)
        for side, off in (("Left", 0.0), ("Right", 0.5)):
            ph = (phi + off) % 1.0
            if ph < d:
                a, _ = run_foot(side, ph)
                h = q @ HIP[side] + Vector((sway, 0.0, 0.0))
                flat = (a.x - h.x) ** 2 + (a.y - h.y) ** 2
                base = min(base, a.z + math.sqrt((R["reach"] * LEG[side]) ** 2 - flat) - h.z - wave_z(phi))
    RUN_Z[:] = [base + wave_z(f / RUN_T) for f in range(RUN_T)]


def run_spine(phi):
    R = RUN
    rot, sway = run_pelvis(phi)
    turn = R["counter"] * cwave(phi)
    croll = 0.7 * R["roll"] * cwave(phi, 1, -R["duty"] / 2)
    jolt = R["jolt"] * A.impact(phi, (0.0, 0.5), decay=9.0, freq=1.4, lag=0.01)
    net_turn, net_roll = turn + rot[2], croll + rot[1]
    # the head's pitch in the world is the walk's, so it stays level and looking ahead
    head = WALK["hips"] + WALK["chest"] + WALK["neck"] + WALK["head"] - R["hips"] - R["chest"] - R["neck"]
    return ({"LowerTorso": [("x", rot[0]), ("y", rot[1]), ("z", rot[2])],
             "UpperTorso": [("x", R["chest"] + jolt), ("y", croll), ("z", turn)],
             "Neck": [("x", R["neck"]), ("y", -net_roll / 2), ("z", -net_turn / 2)],
             "Head": [("x", head - jolt), ("y", -net_roll / 2), ("z", -net_turn / 2)]}, sway)


def run(an, phi, f):
    R = RUN
    spine, sway = run_spine(phi)
    an.fk(spine, loc={"LowerTorso": (sway, 0.0, RUN_Z[f])})
    for side, off in (("Left", 0.0), ("Right", 0.5)):
        ph = (phi + off) % 1.0
        ankle, pitch = run_foot(side, ph)
        swing = math.sin(math.pi * (ph - R["duty"]) / (1 - R["duty"])) if ph > R["duty"] else 0.0
        splay = R["splay"] + (R["swing_splay"] - R["splay"]) * swing
        an.leg(side, ankle, pitch, splay * (1 if side == "Left" else -1))
    bpy.context.view_layer.update()
    shoulders = an.pb["UpperTorso"].matrix.to_3x3().col[0].normalized()
    mid, amp = (R["arm_fwd"] - R["arm_back"]) / 2, (R["arm_fwd"] + R["arm_back"]) / 2
    # each arm comes forward with the opposite leg, a touch late
    for side, peak in (("Left", 0.5 + R["arm_lag"]), ("Right", R["arm_lag"])):
        def trail(lag):          # +1 while the arm swings forward (fastest), -1 while it swings back; `lag` late
            return -wave(phi, 1, -(peak + lag))
        set_arm(an, "Run", side)
        rotate(an, f"{side}UpperArm", shoulders, -(mid + amp * cwave(phi, 1, -peak)))
        up, lo = an.pb[f"{side}UpperArm"], an.pb[f"{side}LowerArm"]
        bend = (up.tail - up.head).cross(lo.tail - lo.head).normalized()
        rotate(an, f"{side}LowerArm", bend, R["elbow_amp"] * (0.5 + 0.5 * cwave(phi, 1, -(peak + R["elbow_lag"]))))
        flex(an, f"{side}Hand", CURL[(side, "Hand")], R["hand_amp"] * trail(R["hand_lag"]))
        an.fk(claw_pose(side, lambda fn, k: R["claw"][k - 1] + R["finger_amp"][k - 1] * trail(R["finger_lag"][k - 1]),
                        lambda k: POSE["thumb"][k - 1] + 3.0 * trail(R["finger_lag"][k - 1]), R["spread"]))
    coat(an, "Run", f)
    SPEEDS["Run"] = R["stride"] / (R["duty"] * RUN_T / A.FPS)


# ---------------------------------------------------------------- the coat
def coat_need(an):
    """How far (deg) each flap must swing out, in the current pose, to clear the trousers by COAT_GAP: the trousers
    are posed as the mesh is skinned, taken into the pelvis's frame, turned back about each flap's hinge and tested
    against the lining."""
    bpy.context.view_layer.update()
    C = COAT
    M = [np.array(an.pb[n].matrix @ an.pb[n].bone.matrix_local.inverted()) for n in C["names"]]
    P = sum(C["w"][:, k:k + 1] * (C["pts"] @ M[k].T) for k in range(len(M)))
    Q = (P @ np.linalg.inv(M[0]).T)[:, :3]                    # in the pelvis's rest frame, where the coat hangs
    th = np.radians(np.arange(0.0, 60.01, 0.5))
    out = {}
    xs, zs = C["xs"], C["zs"]
    for name, (sgn, side) in FLAPS.items():
        h = C["hinge"][name]
        mine = Q[:, 0] > (COAT_SEAM if sgn < 0 else 0.0) if side > 0 else Q[:, 0] <= (COAT_SEAM if sgn < 0 else 0.0)
        q = Q[mine & (Q[:, 2] < h[2])]
        if not len(q):
            out[name] = 0.0
            continue
        # the flap turns by a about the hinge (x axis), the hem away from the body; turn the trousers back by -a
        a = (sgn * th)[:, None]
        dy, dz = q[None, :, 1] - h[1], q[None, :, 2] - h[2]
        y = h[1] + dy * np.cos(a) + dz * np.sin(a)
        z = h[2] - dy * np.sin(a) + dz * np.cos(a)
        i = np.clip(np.rint((q[None, :, 0] - xs[0]) / 0.02).astype(int), 0, len(xs) - 1)
        j = np.rint((z - zs[0]) / 0.02).astype(int)
        inside = (j >= 0) & (j < len(zs))
        Y = np.where(inside, C["fields"][sgn][np.broadcast_to(i, j.shape), np.clip(j, 0, len(zs) - 1)], np.nan)
        bad = (y < Y + COAT_GAP) if sgn < 0 else (y > Y - COAT_GAP)
        bad &= ~np.isnan(Y)
        clear = np.where(~bad.any(axis=1))[0]
        out[name] = float(np.degrees(th[clear[0]])) if len(clear) else 60.0
    return out


def coat_solve(an):
    """Works out every action's flap angles: each frame's need, then spread a frame each way and softened, so the
    flaps swing out and settle back smoothly, never less than they must."""
    COAT_ANG.clear()
    for name, T, fn in ACTIONS:
        raw = []
        for f in range(T):
            an.reset()
            fn(an, f / T, f)
            raw.append(coat_need(an))
        for f in range(T):
            out = {}
            for flap in FLAPS:
                d = [max(raw[(f + k + o) % T][flap] for o in (-1, 0, 1)) for k in (-1, 0, 1)]
                out[flap] = (d[0] + 2 * d[1] + d[2]) / 4
            COAT_ANG[(name, f)] = out
    an.reset()


def coat(an, action, f):
    """Swings the coat's flaps out as far as the thighs push them (once coat_solve has worked that out)."""
    ang = COAT_ANG.get((action, f % {"Idle": IDLE_T, "Walk": WALK_T, "Run": RUN_T}[action]))
    if not ang:
        return
    bpy.context.view_layer.update()
    across = an.pb["LowerTorso"].matrix.to_3x3().col[0].normalized()     # the hinges run across the pelvis
    for flap, (sgn, _) in FLAPS.items():
        if ang[flap] > 1e-3:
            rotate(an, flap, across, sgn * ang[flap])


ACTIONS = [("Idle", IDLE_T, idle), ("Walk", WALK_T, walk), ("Run", RUN_T, run)]


def prepare(rig):
    """Everything the actions need from the rig before keying: the finger axes, the walk's and run's hip heights,
    each action's resting arms, and how far the coat's flaps swing out in every frame."""
    setup(rig)
    walk_hips()
    an = A.Animator(rig)
    bake_arms(an, "Idle", idle_spine(0.0), (0.0, 0.0, -POSE["drop"]), POSE)
    mean = sum(HIP_Z) / len(HIP_Z)
    table = dict(WALK, wrist={s: w + Vector((0.0, 0.0, mean)) for s, w in WALK["wrist"].items()})
    bake_arms(an, "Walk", {"LowerTorso": [("x", WALK["hips"])], "UpperTorso": [("x", WALK["chest"])]},
              (0.0, 0.0, mean), table)
    # the run's arms: the wrists are placed from where the shoulders are once he leans into the run
    run_hips()
    hips = (0.0, 0.0, sum(RUN_Z) / len(RUN_Z))
    spine = {"LowerTorso": [("x", RUN["hips"])], "UpperTorso": [("x", RUN["chest"])]}
    an.reset()
    an.fk(spine, loc={"LowerTorso": hips})
    bpy.context.view_layer.update()
    flip = Vector((-1.0, 1.0, 1.0))
    table = {k: {} for k in ("wrist", "elbow", "hand", "palm")}
    for side in SIDES:
        m = (lambda v: v.copy()) if side == "Left" else (lambda v: v * flip)
        table["wrist"][side] = an.pb[f"{side}UpperArm"].head + m(RUN["wrist"])
        for k in ("elbow", "hand", "palm"):
            table[k][side] = m(RUN[k])
    bake_arms(an, "Run", spine, hips, table)
    coat_solve(an)


def main(blend, out):
    bpy.context.preferences.filepaths.save_version = 0      # no .blend1 backups
    bpy.ops.wm.open_mainfile(filepath=os.path.abspath(blend))
    rig = bpy.data.objects[RIG]
    for pb in rig.pose.bones:
        pb.rotation_mode = "QUATERNION"
    prepare(rig)
    made = A.build_actions(rig, ACTIONS)
    for name, T, _ in ACTIONS:
        speed = f", {SPEEDS[name]:.2f} studs/s" if name in SPEEDS else ""
        print(f"{name}: {T} frames ({T / A.FPS:.2f} s), loops: {made[name].use_cyclic}{speed}")
    bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath(out))


if __name__ == "__main__":
    src = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "..", "Attendant.blend")
    main(src, sys.argv[2] if len(sys.argv) > 2 else src)
