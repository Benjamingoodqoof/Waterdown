#!/usr/bin/env python3
"""Keyframes the Attendant's animations into his .blend: in place, 30 fps, looping (the last frame equals the first),
plain rotation keys. So far: Idle.

Idle (240 frames, 8 s). Standing still, he looks like a decorative statue patiently waiting for someone. Nothing sways
and he doesn't breathe; small, slow movements come one at a time, with complete stillness between them (every bone
holds exactly still):
  0.0-0.6 s   still.
  0.6-3.5 s   the claws of his left hand slowly curl, little finger first, hold, and relax, the wrist flexing a
              touch with them; the chest settles forward by well under a degree and back.
  3.5-4.7 s   still.
  4.7-7.3 s   his head tilts over to his right, bending a little at the neck, with a faint settle as it arrives,
              holds, and comes back upright; meanwhile his right hand's claws curl and relax.
  7.3-8.0 s   still.
The shoulders don't move: while the chest settles, the arms are held hanging exactly as they hang at rest.

Run it after build.py, which rebuilds the .blend from scratch without any actions:
    python3 at_animate.py ../Attendant.blend [OUT.blend]
"""
import os
import sys

import bpy

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.normpath(os.path.join(HERE, "..", "..", "shared")))
import anim_core as A  # noqa: E402
from anim_core import bump, ease  # noqa: E402

RIG = "Attendant_Rig"
SIDES = ("Left", "Right")
FINGERS = ("Pinky", "Ring", "Middle", "Index")      # the order the claws close in
IDLE_T = 240
CURL = {}          # (side, bone) -> the axis (rest armature space) that curls that bone toward the palm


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
        CURL[(side, "Hand")] = h.cross(n).normalized()
        for fn in FINGERS:
            for k in (1, 2, 3):
                CURL[(side, f"{fn}{k}")] = _dir(bones[f"{side}{fn}{k}"]).cross(n).normalized()
        kn = (bones[f"{side}Index1"].head_local + bones[f"{side}Middle1"].head_local) / 2
        for k in (1, 2, 3):
            b = bones[f"{side}Thumb{k}"]
            y = _dir(b)
            t = kn - b.head_local
            t = (t - y * t.dot(y)).normalized()
            CURL[(side, f"Thumb{k}")] = y.cross(t).normalized()


def env(f, s, a, h, r):
    """0 until frame s, eases up to 1 over a frames, holds for h frames, then eases back to 0 over r frames."""
    if f <= s:
        return 0.0
    if f < s + a:
        return ease((f - s) / a)
    if f < s + a + h:
        return 1.0
    return 1.0 - ease((f - s - a - h) / r)


def claws(side, f, start, curl, hold, relax, stagger=3):
    """One slow curl and release of a hand: the claws close one after another (little finger first) by about 33 deg
    from knuckle to tip, the thumb closes a little toward them, and the wrist flexes a touch."""
    pose = {}
    for i, fn in enumerate(FINGERS):
        c = env(f, start + stagger * i, curl, hold, relax)
        for k, deg in zip((1, 2, 3), (7.0, 11.0, 15.0)):
            pose[f"{side}{fn}{k}"] = [(CURL[(side, f"{fn}{k}")], deg * c)]
    c = env(f, start + 2 * stagger, curl, hold + stagger, relax)
    for k, deg in zip((1, 2, 3), (3.0, 5.0, 7.0)):
        pose[f"{side}Thumb{k}"] = [(CURL[(side, f"Thumb{k}")], deg * c)]
    c = env(f, start, curl + 3 * stagger, hold, relax + 3 * stagger)
    pose[f"{side}Hand"] = [(CURL[(side, "Hand")], 2.5 * c)]
    return pose


def idle(an, phi, f):
    pose = {}
    # the chest settles forward a fraction of a degree and back; the arms are held hanging as they do at rest
    settle = 0.7 * env(f, 22, 32, 8, 36)
    pose["UpperTorso"] = [("x", settle)]
    for side in SIDES:
        pose[f"{side}UpperArm"] = [("x", -settle)]
    # the head tilts over to his right with a faint settle as it arrives, holds, and comes back upright
    tilt = env(f, 140, 20, 28, 24) + 0.05 * bump(f, 156, 161, 170)
    pose["Neck"] = [("y", -4.0 * tilt)]
    pose["Head"] = [("y", -8.0 * tilt), ("x", 2.0 * tilt)]
    # the claws: the left hand first, then the right while the head is over
    pose.update(claws("Left", f, 18, 30, 12, 28))
    pose.update(claws("Right", f, 144, 26, 8, 24))
    an.fk(pose)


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
