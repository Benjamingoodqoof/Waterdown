#!/usr/bin/env python3
"""Keyframes the Attendant's animations into his .blend: in place, 30 fps, looping (the last frame equals the first),
plain rotation keys (LowerTorso also has location keys). So far: Idle.

None of them is played from the bind pose (arms hanging out stiffly, legs locked). Each has its own pose, set in
the tables below.

Idle (180 frames, 6 s): what he plays whenever he stands still between moves, so it is an even, continuous loop with
no one-off moment in it. He is a predator keeping up a professional front. He stands upright, his chest up and his
shoulders square, his neck pushed a little forward with the head held level and locked on, his knees soft, and his
feet a little apart with the right one back, ready to move. His arms are held a little forward of the coat with the
claws half-hooked. Over the loop:
  - his torso swells once, slowly and slightly, and settles (controlled, not a human breath). The head doesn't
    move with it: it stays level and locked ahead, and the shoulders and hands stay put;
  - his claws flex, one hand then the other: the fingers hook in one after another, little finger first, hold,
    and ease back open, the wrist flexing a touch with them.

Run it after build.py, which rebuilds the .blend from scratch without any actions:
    python3 at_animate.py ../Attendant.blend [OUT.blend]
"""
import math
import os
import sys

import bpy
from mathutils import Matrix, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.normpath(os.path.join(HERE, "..", "..", "shared")))
import anim_core as A  # noqa: E402
from anim_core import ease  # noqa: E402

RIG = "Attendant_Rig"
SIDES = ("Left", "Right")
FINGERS = ("Pinky", "Ring", "Middle", "Index")      # the order the claws hook in
IDLE_T = 180
CURL = {}          # (side, bone) -> the axis (rest armature space) that curls that bone toward the palm
PALM = {}          # side -> the way his palm faces at rest (the way the claws curl), armature space
SPREAD = {}        # (side, finger) -> the axis that fans that finger away from the middle one

# The idle stance (armature space, studs; +x is his left, -y his front, the floor at z = -4.3).
POSE = {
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
}


def _dir(b):
    return (b.tail_local - b.head_local).normalized()


def setup(rig):
    """Works out, from the rig, the axis each finger bone curls about. The fingers curl the way the middle finger
    already bends at rest (from its first bone toward its claw), and the thumb closes toward the knuckles."""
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


def turn(an, name, deg):
    """Turns a posed bone about the vertical through its head (+ turns its tip toward +x when it points to -y)."""
    bpy.context.view_layer.update()
    pb = an.pb[name]
    t = pb.matrix.translation.copy()
    pb.matrix = Matrix.Translation(t) @ Matrix.Rotation(math.radians(deg), 4, "Z") @ Matrix.Translation(-t) @ pb.matrix
    pb.location = (0, 0, 0)
    pb.scale = (1, 1, 1)
    bpy.context.view_layer.update()


def flex(an, name, axis, deg):
    """Adds a turn of `deg` about `axis` (rest armature space) to a bone, on top of its pose."""
    pb = an.pb[name]
    pb.rotation_quaternion = pb.rotation_quaternion @ A.bone_quat(pb.bone, [(axis, deg)])


def stance(an, swell=0.0):
    """The idle stance. `swell` (0..1) lifts the chest and the hips a fraction; the head keeps its angle in the world
    and the hands and feet stay exactly where they are."""
    lift = 0.8 * swell                      # deg the chest rises back
    an.fk({"LowerTorso": [("x", POSE["hips"])],
           "UpperTorso": [("x", POSE["chest"] - lift)],
           "Neck": [("x", POSE["neck"] + 0.5 * lift)],
           "Head": [("x", POSE["head"] + 0.5 * lift)]},
          loc={"LowerTorso": (0.0, 0.0, -POSE["drop"] + 0.006 * swell)})
    for side in SIDES:
        an.leg(side, POSE["ankle"][side])
        turn(an, f"{side}Foot", POSE["toe_out"][side] * (1 if side == "Left" else -1))
        an.two_bone(f"{side}UpperArm", f"{side}LowerArm", POSE["wrist"][side], POSE["elbow"][side])
        # the forearm rolls with the hand, so the wrist only bends and never twists
        fore = an.pb[f"{side}LowerArm"]
        align(an, f"{side}LowerArm", fore.tail - fore.head, PALM[side], POSE["palm"][side])
        align(an, f"{side}Hand", POSE["hand"][side], PALM[side], POSE["palm"][side])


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


def claws(an, side, phi, start, stagger=0.025):
    """The claws' half-hook, plus one slow flex: the fingers hook in one after another (little finger first) by
    about 36 deg more from knuckle to tip, hold, and ease back; the thumb and the wrist close a little with them."""
    pose = {}
    for i, fn in enumerate(FINGERS):
        c = cycle(phi, start + stagger * i, 0.17, 0.10, 0.20)
        for k, base, deg in zip((1, 2, 3), POSE["finger"], (8.0, 12.0, 16.0)):
            pose[f"{side}{fn}{k}"] = [(CURL[(side, f"{fn}{k}")], base + deg * c)]
        pose[f"{side}{fn}1"].insert(0, (SPREAD[(side, fn)], POSE["spread"][fn]))
    c = cycle(phi, start + 2 * stagger, 0.17, 0.10 + stagger, 0.20)
    for k, base, deg in zip((1, 2, 3), POSE["thumb"], (3.0, 5.0, 7.0)):
        pose[f"{side}Thumb{k}"] = [(CURL[(side, f"Thumb{k}")], base + deg * c)]
    an.fk(pose)
    flex(an, f"{side}Hand", CURL[(side, "Hand")], 3.0 * cycle(phi, start, 0.17 + 3 * stagger, 0.10, 0.20 + 3 * stagger))


def idle(an, phi, f):
    stance(an, 0.5 - 0.5 * A.cwave(phi))
    claws(an, "Left", phi, 0.02)
    claws(an, "Right", phi, 0.52)


ACTIONS = [("Idle", IDLE_T, idle)]


def main(blend, out):
    bpy.context.preferences.filepaths.save_version = 0      # no .blend1 backups
    bpy.ops.wm.open_mainfile(filepath=os.path.abspath(blend))
    rig = bpy.data.objects[RIG]
    for pb in rig.pose.bones:
        pb.rotation_mode = "QUATERNION"
    setup(rig)
    made = A.build_actions(rig, ACTIONS)
    for name, T, _ in ACTIONS:
        print(f"{name}: {T} frames ({T / A.FPS:.1f} s), loops: {made[name].use_cyclic}")
    bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath(out))


if __name__ == "__main__":
    src = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "..", "Attendant.blend")
    main(src, sys.argv[2] if len(sys.argv) > 2 else src)
