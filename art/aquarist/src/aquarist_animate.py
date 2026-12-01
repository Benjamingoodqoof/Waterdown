#!/usr/bin/env python3
"""Keyframes the Aquarist's Idle, IdleTank, IdleSearch, Walk and Run (in place, looping, the last frame equal to the
first) into his .blend, keeping everything else in it (the model, the rig, the Kill action).

He's a tall jointed doll with a fishbowl for a head and a tank in his chest. The body moves
with weight, but the bowl is carried level, like something full of water: the head holds its
angle in the world while the body bobs, leans and twists under it, so his gaze stays locked
ahead even at a sprint. The koi swims in the chest tank and gets sloshed about when he moves,
and the ribs rattle on every footfall.

How the legs are made:
- Each foot follows a path: planted and sliding back at ground speed (so it doesn't skate),
  rolling heel to toe (the walk) or landing on the ball of the foot (the run), then swinging
  forward through the air. The ankle is placed from whichever point of the foot is on the floor
  (the heel or the toe), so the foot pivots on the floor instead of sinking into it.
- The pelvis is never higher than the planted legs can reach with the knees a little bent:
  its height is worked out per frame from where the planted feet are, then smoothed round the
  loop. That gives the natural rise and fall of a stride and no stretched, snapping legs.
- The legs are solved with a two-bone IK and written out as plain rotation keys, so the actions
  are ordinary FK animation that any exporter reads. Only LowerTorso has translation keys.

The file is kept at 24 fps (as it was), so the Kill action plays at the speed it was made at.

Usage: python3 aquarist_animate.py IN_BLEND OUT_BLEND
"""
import math
import os
import sys

import bpy
from mathutils import Matrix, Quaternion, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.normpath(os.path.join(HERE, "..", "..", "shared")))
import anim_core as A  # noqa: E402
from anim_core import bone_quat, bump, cwave, ease, impact, loop_noise, mirror, wave  # noqa: E402

FPS = 24
RIG = "Aquarist_Rig"
SIDES = (("Left", 1.0), ("Right", -1.0))
FINGERS = ("Thumb", "Index", "Middle", "Ring", "Pinky")
REACH = 0.985  # planted legs never straighten past this fraction of their length
SPEEDS = {}


# ---------------------------------------------------------------- the body's measurements
class Body:
    def __init__(self, rig):
        bones = rig.data.bones
        me = bpy.data.objects["Limbs"]
        self.feet = {}
        floor = 1e9
        for side, _ in SIDES:
            gi = me.vertex_groups[f"{side}Foot"].index
            pts = [me.matrix_world @ v.co for v in me.data.vertices
                   if any(g.group == gi and g.weight > 0.5 for g in v.groups)]
            lo = min(p.z for p in pts)
            floor = min(floor, lo)
            sole = [p for p in pts if p.z < lo + 0.12]
            ankle = bones[f"{side}Foot"].head_local.copy()
            self.feet[side] = {
                "ankle": ankle,
                "toe": Vector((ankle.x, min(p.y for p in sole), lo)),  # the tip of the foot
                "heel": Vector((ankle.x, max(p.y for p in sole), lo)),
            }
        self.floor = floor
        self.leg = {s: bones[f"{s}UpperLeg"].length + bones[f"{s}LowerLeg"].length for s, _ in SIDES}
        h = bones["Head"]
        self.head_y = h.matrix_local.to_3x3().col[1].normalized()
        self.head_z = h.matrix_local.to_3x3().col[2].normalized()
        self.palm = {}
        for side, sx in SIDES:
            m = bones[f"{side}Hand"].matrix_local.to_3x3()
            inward = Vector((-sx, 0, 0))
            self.palm[side] = max((m.col[0], -m.col[0], m.col[2], -m.col[2]), key=lambda v: v.dot(inward)).normalized()


BODY = None


def ankle_at(side, y, lift, pitch, x=0.0):
    """Where the ankle goes for a foot moved `y` along the floor and raised `lift`, pitched
    `pitch` degrees (+ toes down) about whichever end of it is on the floor: the heel when the
    toes are up, the ball of the foot when the heel is up."""
    f = BODY.feet[side]
    piv = f["heel"] if pitch < 0 else f["toe"]
    R = Matrix.Rotation(math.radians(pitch), 3, "X")
    return piv + R @ (f["ankle"] - piv) + Vector((x, y, lift))


def hermite(p0, p1, m0, m1, s):
    s2, s3 = s * s, s * s * s
    return (2 * s3 - 3 * s2 + 1) * p0 + (s3 - 2 * s2 + s) * m0 + (-2 * s3 + 3 * s2) * p1 + (s3 - s2) * m1


def gait_foot(side, ph, g):
    """A foot through one cycle (ph 0 = it lands). g: the gait's numbers. Returns (ankle, pitch,
    planted)."""
    duty, S, y0 = g["duty"], g["stride"], g["centre"]
    p_land, p_off = g["land"], g["toe_off"]

    def stance_pitch(s):
        if g["heel_strike"]:
            if s < 0.15:
                return p_land * (1 - ease(s / 0.15))  # p_land < 0: toes up, the heel down first
            if s > g["roll"]:
                return p_off * ease((s - g["roll"]) / (1 - g["roll"]))
            return 0.0
        flat = g.get("flat", 0.0)
        if s < 0.35:
            return flat + (p_land - flat) * (1 - ease(s / 0.35))  # the ball of the foot first
        if s > g["roll"]:
            return flat + (p_off - flat) * ease((s - g["roll"]) / (1 - g["roll"]))
        return flat

    if ph < duty:
        s = ph / duty
        y = y0 - S / 2 + S * s
        return ankle_at(side, y, 0.0, stance_pitch(s), g.get("width", 0.0) * (1 if side == "Left" else -1)), \
            stance_pitch(s), True
    s = (ph - duty) / (1 - duty)
    v = g["paw"] * S / duty * (1 - duty)  # the foot keeps moving back as it lifts, and paws back as it lands
    y = hermite(y0 + S / 2, y0 - S / 2, v, v, s)
    q = g["lift_peak"]
    lift = g["lift"] * math.sin(math.pi * s ** q) ** 0.8
    pitch = p_off * (1 - s) ** 2 + g["dangle"] * math.sin(math.pi * s) + p_land * s * s
    return ankle_at(side, y, lift, pitch, g.get("width", 0.0) * (1 if side == "Left" else -1)), pitch, False


# ---------------------------------------------------------------- hands
def hand(side, curls, spread=0.0, thumb=None):
    """Curls a hand's fingers toward the palm: curls is one number (degrees per joint) or a
    {finger: degrees} map; spread fans them apart in the plane of the palm."""
    pal = BODY.palm[side]
    bones = bpy.data.objects[RIG].data.bones
    out = {}
    for i, fn in enumerate(FINGERS):
        c = curls.get(fn, 0.0) if isinstance(curls, dict) else curls
        if fn == "Thumb":
            c = thumb if thumb is not None else c * 0.5
        for seg in (1, 2):
            b = bones.get(f"{side}{fn}{seg}")
            if b is None:
                continue
            y = (b.matrix_local.to_3x3() @ Vector((0, 1, 0))).normalized()
            ax = y.cross(pal)
            rots = [(ax.normalized(), c * (1.2 if seg == 2 else 1.0))]
            if seg == 1 and spread and fn != "Thumb":
                rots.append((pal, spread * (i - 2.5) * (1 if side == "Left" else -1)))
            out[f"{side}{fn}{seg}"] = rots
    return out


def head_dirs(pitch, roll, yaw):
    """The bowl's orientation in the world (degrees): pitch + nods forward, roll + tips the top
    to his left, yaw + turns his face to his left."""
    R = (Quaternion((0, 0, 1), math.radians(yaw)) @ Quaternion((1, 0, 0), math.radians(pitch))
         @ Quaternion((0, 1, 0), math.radians(roll)))
    return R @ BODY.head_y, R @ BODY.head_z


# ---------------------------------------------------------------- building
def build(rig, name, T, plan_fn):
    """plan_fn(phi, frame) -> {"pose", "x", "y", "z" (the pelvis height wanted), "feet": {side:
    (ankle, pitch, planted)}, "head": (pitch, roll, yaw) in the world, "splay"}. The pelvis is
    lowered wherever a planted leg couldn't reach, then smoothed round the loop."""
    an = A.Animator(rig, ("LowerTorso",))
    plans = [plan_fn(f / T, f) for f in range(T)]
    allowed = []
    for p in plans:
        an.reset()
        an.fk(p["pose"], {"LowerTorso": (p["x"], p["y"], 0.0)})
        bpy.context.view_layer.update()
        lim = 1e9
        for side, (ank, _, planted) in p["feet"].items():
            if not planted:
                continue
            hip = an.pb[f"{side}UpperLeg"].head
            d = ank - hip
            r = REACH * BODY.leg[side]
            lim = min(lim, ank.z + math.sqrt(max(0.0, r * r - d.x * d.x - d.y * d.y)) - hip.z)
        allowed.append(lim)
    z = [min(p["z"], a) for p, a in zip(plans, allowed)]
    for _ in range(int(plans[0].get("smooth", 4))):
        z = [(z[i - 1] + 2 * z[i] + z[(i + 1) % T]) / 4 for i in range(T)]
        z = [min(v, a) for v, a in zip(z, allowed)]

    old = bpy.data.actions.get(name)
    if old:
        bpy.data.actions.remove(old)
    act = bpy.data.actions.new(name)
    act.use_fake_user = True
    rig.animation_data_create()
    rig.animation_data.action = act
    an.prev = {}
    for f in range(T + 1):
        p = plans[f % T]
        an.reset()
        an.fk(p["pose"], {"LowerTorso": (p["x"], p["y"], z[f % T])})
        for side, sx in SIDES:
            ank, pitch, _ = p["feet"][side]
            an.leg(side, ank, pitch, p.get("splay", 0.1) * sx)
        y_dir, z_dir = head_dirs(*p["head"])
        an.orient("Head", y_dir, "z", z_dir)
        if "after" in p:
            p["after"](an)
        an.key(f)
    act.use_frame_range = True
    act.frame_start, act.frame_end = 0, T
    act.use_cyclic = True
    an.reset()
    return act, z


# ---------------------------------------------------------------- the idles
IDLE_T = 144  # 6 s
TANK_T = 168  # 7 s
SEARCH_T = 132  # 5.5 s


def standing(phi, br, w, turn=0.0, hips=0.0, hunch=0.0, crouch=0.0, ready=0.0):
    """The stance the three idles share; they all start and end on the same pose, so the game
    can switch between them. w: where his weight is (+1 the left leg, -1 the right, 0 both);
    br: the breath (0 out .. 1 in); turn / hips: the chest / hips turned (degrees, + to his
    left); hunch: the chest curled forward (degrees); crouch: the hips lowered (studs); ready:
    0..1, the arms drawn a little forward and out, elbows bent. Returns (pose, feet, x, z)."""
    pose = {
        "LowerTorso": [("x", 2 + 0.3 * hunch), ("y", -3.5 * w), ("z", 2.5 * w + hips)],
        "UpperTorso": [("x", 3 - 2.2 * br + hunch), ("y", 2.8 * w + 0.6 * loop_noise(phi, 7)), ("z", -2 * w + turn)],
        "RibsL": [("z", 1 + 3.5 * br)],
        "RibsR": [("z", -(1 + 3.5 * br))],
        "Mask": [("ly", 0.0)],
        "Koi": [("z", 360 * phi + 25 * wave(phi, 1, 0.1)), ("x", 7 * wave(phi, 3, 0.2))],
    }
    for side, sx in SIDES:
        k = 0.0 if side == "Left" else 0.3
        pose[f"{side}UpperArm"] = mirror([("y", -2 - 1.5 * br - 5 * ready),
                                          ("x", -3 + 1.5 * wave(phi, 2, -0.1 - k) - 7 * ready)], side)
        pose[f"{side}LowerArm"] = [("x", -9 - 2 * wave(phi, 2, -0.2 - k) - 16 * ready)]
        pose[f"{side}Hand"] = [("x", -6 - 3 * wave(phi, 2, -0.3 - k))]
        pose.update(hand(side, 12 + 3 * br, spread=3, thumb=14))
    feet = {
        "Left": (ankle_at("Left", -0.12, 0.0, 0.0, 0.08), 0.0, True),
        "Right": (ankle_at("Right", 0.22, 0.0, 0.0, -0.06), 0.0, True),
    }
    return pose, feet, 0.13 * w, -0.06 + 0.025 * br - crouch


def idle_head(phi, br, pitch=0.0, roll=0.0, yaw=0.0):
    """The bowl's angle in an idle: a slight downward look and a slow drift, plus the given."""
    return (5 - 1.5 * br + pitch, 1.5 * loop_noise(phi, 5) + roll, 2.5 * loop_noise(phi, 3) + yaw)


def idle(phi, f):
    """Standing tall with his weight on one leg, then the other; two slow breaths that open the
    ribcage; a slow look to his right, a sudden doll-like tilt of the bowl, held, then back. His
    long fingers ripple, one hand then the other. The koi swims a lap of the chest tank."""
    br = 0.5 - 0.5 * cwave(phi, 2)  # two breaths, 0 out .. 1 in
    shift = ease((f - 52) / 18) - ease((f - 116) / 20)  # 0: weight on the left leg, 1: on the right
    w = 1 - 2 * shift  # +1 left, -1 right
    look = ease((f - 16) / 22) * (1 - ease((f - 84) / 30))
    tilt = (ease((f - 58) / 3) + 0.25 * bump(f, 58, 61, 68)) * (1 - ease((f - 96) / 20))
    pose, feet, x, z = standing(phi, br, w, turn=-6 * look)
    pose["Mask"] = [("ly", -5 * tilt * (1 - ease((f - 64) / 12)) + 2 * bump(f, 58, 60, 70))]
    # the fingers ripple shut and open, little finger first: the right hand, then the left
    for side, start in (("Right", 24), ("Left", 92)):
        curls = {}
        for i, fn in enumerate(("Pinky", "Ring", "Middle", "Index")):
            s = start + 3 * i
            curls[fn] = 12 + 3 * br + 38 * bump(f, s, s + 5, s + 16) + 30 * bump(f, s + 18, s + 22, s + 32)
        pose.update(hand(side, curls, spread=3, thumb=14 + 10 * bump(f, start + 2, start + 9, start + 30)))
    head = idle_head(phi, br, pitch=3 * look * (1 - tilt), roll=17 * tilt, yaw=-30 * look)
    return {"pose": pose, "x": x, "y": 0.0, "z": z, "feet": feet, "head": head, "splay": 0.15, "smooth": 0}


# the chest tank, in the chest's rest frame: its centre and the glass's outer radius
TANK_C, TANK_R = Vector((0.0, -0.12, 2.02)), 0.48


def palm_axis_name(side):
    m = bpy.data.objects[RIG].data.bones[f"{side}Hand"].matrix_local.to_3x3()
    p = BODY.palm[side]
    return max((("x", m.col[0]), ("-x", -m.col[0]), ("z", m.col[2]), ("-z", -m.col[2])), key=lambda kv: kv[1].dot(p))[0]


def hand_frame(y_dir, axis, axis_dir):
    """The rotation Animator.orient gives a bone pointed along y_dir with `axis` toward axis_dir."""
    y = y_dir.normalized()
    a = (axis_dir - y * axis_dir.dot(y)).normalized()
    sign = -1.0 if axis.startswith("-") else 1.0
    if axis.endswith("x"):
        x = a * sign
        z = x.cross(y)
    else:
        z = a * sign
        x = y.cross(z)
    return Matrix((x, y, z)).transposed()


def point_at(an, side, tip, hand_dir, palm_dir, pole, weight, finger="Index"):
    """Blends an arm (by weight) from the pose it has toward one that puts the tip of `finger`
    (held straight) on `tip`, the hand along hand_dir with its palm toward palm_dir, the elbow
    toward pole (all armature space)."""
    if weight <= 0:
        return
    names = [f"{side}UpperArm", f"{side}LowerArm", f"{side}Hand"]
    q0 = [an.pb[n].rotation_quaternion.copy() for n in names]
    bones = an.rig.data.bones
    off = bones[f"{side}Hand"].matrix_local.inverted() @ bones[f"{side}{finger}2"].tail_local
    axis = palm_axis_name(side)
    wrist = tip - hand_frame(hand_dir, axis, palm_dir) @ off
    an.two_bone(names[0], names[1], wrist, pole)
    an.orient(names[2], hand_dir, axis, palm_dir)
    for n, a in zip(names, q0):
        b = an.pb[n].rotation_quaternion.copy()
        if a.dot(b) < 0:
            b.negate()
        an.pb[n].rotation_quaternion = a.slerp(b, weight)
    bpy.context.view_layer.update()


def tank_check(phi, f):
    """He tips the bowl down to look at the tank in his chest, lifts his right hand and taps
    the glass twice with one long finger; the koi darts away at each tap. He follows it round
    the glass with his fingertip, head tilting after it, then lowers his hand and straightens."""
    br = 0.5 - 0.5 * cwave(phi, 2)
    down = ease((f - 8) / 22) * (1 - ease((f - 130) / 26))
    reach = ease((f - 20) / 20) * (1 - ease((f - 112) / 24))
    taps = bump(f, 47, 50, 54) + bump(f, 56, 59, 63)
    trace = ease((f - 70) / 10) * (1 - ease((f - 102) / 10))
    # one lap of the tank: swimming slowly, with a dart away after each tap
    laps = 0.6 * f / TANK_T + 0.2 * ease((f - 50) / 6) + 0.2 * ease((f - 59) / 6)
    koi = 360 * laps + 25 * wave(phi, 1, 0.1)
    pose, feet, x, z = standing(phi, br, 1.0, turn=5 * down, hunch=11 * down)
    pose["Koi"] = [("z", koi), ("x", 7 * wave(phi, 3, 0.2) + 12 * (bump(f, 50, 52, 60) + bump(f, 59, 61, 70)))]
    open_ = 1 - reach
    pose.update(hand("Right", {"Index": 12 * open_, "Middle": 12 * open_ + 62 * reach,
                               "Ring": 12 * open_ + 68 * reach, "Pinky": 12 * open_ + 72 * reach},
                     spread=3 * open_, thumb=14 + 34 * reach))
    # the fingertip follows the koi along the glass while he traces it
    s = math.sin(math.radians(koi))
    follow = -14 + 34 * trace * s
    head = idle_head(phi, br * (1 - down), pitch=33 * down, roll=9 * down + 7 * trace * s, yaw=-6 * down + 8 * trace * s)

    def after(an):
        rd = an.rest_delta("UpperTorso")
        a = math.radians(follow)
        d = Vector((math.sin(a), -math.cos(a), -0.12 + 0.1 * trace * math.cos(math.radians(koi)))).normalized()
        gap = 0.24 * (1 - max(min(taps, 1.0), trace)) + 0.012
        tip = rd @ (TANK_C + d * (TANK_R + gap))
        R = rd.to_3x3()
        hand_dir = (R @ (-d * 0.8 + Vector((0.6, 0.0, 0.35)))).normalized()
        palm_dir = R @ Vector((0.3, 0.0, -1.0))
        point_at(an, "Right", tip, hand_dir, palm_dir, R @ Vector((-0.35, -0.4, -1.0)), reach)

    return {"pose": pose, "x": x, "y": 0.0, "z": z, "feet": feet, "head": head, "splay": 0.15, "smooth": 0,
            "after": after}


# the bowl's turns in Search: (frame, yaw, roll); each one snaps over in two frames
SNAPS = ((24, -14, 0), (34, -30, 4), (46, -54, 11), (68, -22, 3), (73, 16, -4), (82, 44, -12))


def snap(t):
    """A doll-like tick: over in two frames, overshooting a little, then settling."""
    if t <= 0:
        return 0.0
    if t < 2:
        return 1.15 * ease(t / 2)
    if t < 7:
        return 1.0 + 0.15 * (1 - ease((t - 2) / 5))
    return 1.0


def search(phi, f):
    """He goes still and holds his breath, sinking a little into a hunch, arms drawn forward,
    fingers curling into claws. The bowl turns in sharp doll-like ticks, a little further each
    time, one way and then the other, his chest following it slowly and late; his fingers twitch
    at each tick. The koi bolts behind the weed and hides. Then he lets the breath go, turns
    back to the front and settles."""
    hold = ease((f - 12) / 12) * (1 - ease((f - 100) / 18))
    br = (0.5 - 0.5 * cwave(phi, 2)) * (1 - hold) + 0.8 * hold
    w = 1 - ease((f - 10) / 16) * (1 - ease((f - 102) / 18))
    back = ease((f - 98) / 24)
    yaw = roll = body = py = pr = 0.0
    twitch = 0.0
    for fr, y, r in SNAPS:
        yaw += (y - py) * snap(f - fr)
        roll += (r - pr) * snap(f - fr)
        body += (y - py) * ease((f - fr - 4) / 14)
        twitch += bump(f, fr + 1, fr + 3, fr + 10)
        py, pr = y, r
    yaw, roll, body = yaw * (1 - back), roll * (1 - back), body * (1 - ease((f - 104) / 24))
    pose, feet, x, z = standing(phi, br, w, turn=0.38 * body, hips=0.12 * body, hunch=8 * hold,
                                crouch=0.22 * hold, ready=hold)
    pose["Mask"] = [("ly", -3 * bump(f, 46, 48, 62))]
    # the koi bolts round behind the weed at the first tick and stays there till he relaxes
    pose["Koi"] = [("z", 25 * wave(phi, 1, 0.1) + 180 * ease((f - 25) / 5) + 180 * ease((f - 106) / 22)),
                   ("x", 7 * wave(phi, 3, 0.2))]
    for side, _ in SIDES:
        c = 12 + 3 * br + 34 * hold + 16 * twitch
        pose.update(hand(side, {"Index": c - 4 * hold, "Middle": c, "Ring": c + 3 * hold, "Pinky": c + 6 * hold},
                         spread=3 + 9 * hold, thumb=14 + 14 * hold))
    head = idle_head(phi, br * (1 - hold), pitch=7 * hold, roll=roll, yaw=yaw)
    return {"pose": pose, "x": x, "y": 0.0, "z": z, "feet": feet, "head": head, "splay": 0.15, "smooth": 0}


# ---------------------------------------------------------------- Walk
WALK_T = 26  # 1.08 s, two steps
WALK = dict(duty=0.58, stride=4.35, centre=0.25, heel_strike=True, land=-16, toe_off=36, roll=0.6, paw=0.22,
            lift=0.42, lift_peak=0.85, dangle=10, width=0.0)


def walk(phi, f):
    """Long, deliberate strides, heel to toe; the hips sway over the planted foot and turn with
    the stride, the chest turns against them; the long arms swing loosely, the forearm and hand
    trailing the upper arm. The bowl is carried level and steady. Each footfall rattles the
    ribs and sloshes the koi."""
    fwd = cwave(phi)  # +1 when the left foot lands (left leg forward)
    hits = (0.0, 0.5)
    rattle = impact(phi, hits, decay=7, freq=3, lag=0.02)
    pose = {
        "LowerTorso": [("x", 3), ("y", -3.5 * wave(phi, 1, -0.05)), ("z", -7 * fwd)],
        "UpperTorso": [("x", 4 + 1.2 * cwave(phi, 2, -0.12)), ("y", 2 * wave(phi, 1, -0.1)),
                       ("z", 12 * cwave(phi, 1, -0.04))],
        "RibsL": [("z", 1.5 + 1.8 * rattle)],
        "RibsR": [("z", -(1.5 + 1.8 * impact(phi, hits, decay=7, freq=3, lag=0.04)))],
        "Mask": [("ly", 1.2 * rattle)],
        "Koi": [("z", 28 * wave(phi, 1, -0.2)), ("x", 8 * cwave(phi, 2, -0.25))],
    }
    lean = 7
    for side, sx in SIDES:
        peak = 0.5 if side == "Left" else 0.0  # each arm forward as the opposite foot lands
        pose.update(A.arm_swing(side, phi, peak, fwd=17, back=15, elbow=12, elbow_amp=7, adduct=-2.5,
                                adduct_amp=1.0, twist=3, twist_amp=3, lag=(0.07, 0.14), hand=6, hand_amp=7, lean=lean))
        d = cwave(phi, 1, -(peak + 0.16))
        pose.update(hand(side, 16 + 5 * d, spread=2, thumb=12))
    feet = {}
    for side, _ in SIDES:
        ph = (phi + (0.0 if side == "Left" else 0.5)) % 1.0
        feet[side] = gait_foot(side, ph, WALK)
    T = WALK_T
    SPEEDS["Walk"] = WALK["stride"] / (WALK["duty"] * T / FPS)
    # lowest just after each heel strike, highest as the body passes over the planted foot
    z = -0.08 + 0.12 * cwave(phi, 2, -0.54)
    head = (2 + 1.0 * cwave(phi, 2, -0.2), 1.5 * wave(phi, 1, -0.15), 1.5 * wave(phi, 1, 0.1))
    return {"pose": pose, "x": 0.11 * wave(phi, 1, -0.1), "y": 0.0, "z": z, "feet": feet, "head": head,
            "splay": 0.08, "smooth": 3}


# ---------------------------------------------------------------- Run
RUN_T = 14  # 0.58 s, two steps
RUN = dict(duty=0.27, stride=4.8, centre=0.5, heel_strike=False, land=5, toe_off=52, flat=1, roll=0.45, paw=0.3,
           lift=2.5, lift_peak=0.6, dangle=70, width=-0.05)


def grab(u):
    """How open a chasing hand is, from 1 (fingers splayed wide) to 0 (snatched shut), at u: the
    part of the cycle since the arm was furthest forward. It opens as the arm comes forward and
    snaps shut just after full reach, as if it caught at something."""
    if u < 0.03:
        return 1.0
    if u < 0.11:
        return 1 - ease((u - 0.03) / 0.08)
    if u < 0.70:
        return 0.0
    return ease((u - 0.70) / 0.24)


def run(phi, f):
    """A chase, flat out. He runs hunched right over, the bowl tipped toward you and cocked to
    one side, staring you down while the body pounds along under it. The long arms reach out in
    front in turn, the forearm whipping out straight at full reach, the fingers splayed wide and
    snatching shut as if grabbing at you, then folding back. Long strides with the body in the
    air between them, the heel kicked up high behind, the knee driven through; each foot comes
    down flat and heavy, and the chest jolts forward with it."""
    fwd = cwave(phi)  # +1 when the left foot lands
    hits = (0.0, 0.5)
    jolt = impact(phi, hits, decay=8, freq=2.5, lag=0.03)
    slam = impact(phi, hits, decay=9, freq=1.3, lag=0.02)  # the chest thrown forward by each landing
    lean_lo, lean_up = 21, 25
    pose = {
        "LowerTorso": [("x", lean_lo + 2 * cwave(phi, 2, -0.08)), ("y", -3 * wave(phi, 1, -0.05)), ("z", -13 * fwd)],
        "UpperTorso": [("x", lean_up + 2 * cwave(phi, 2, -0.15) + 5 * slam), ("y", 3 * wave(phi, 1, -0.1)),
                       ("z", 17 * cwave(phi, 1, -0.05))],
        "RibsL": [("z", 2 + 4 * jolt)],
        "RibsR": [("z", -(2 + 4 * impact(phi, hits, decay=8, freq=2.5, lag=0.06)))],
        "Mask": [("ly", 2.5 * jolt)],
        "Koi": [("z", 40 * wave(phi, 1, -0.25)), ("x", -14 + 10 * cwave(phi, 2, -0.3))],
    }
    lean = lean_lo + lean_up
    for side, sx in SIDES:
        peak = 0.5 if side == "Left" else 0.0  # each arm reaches out as the opposite foot lands
        # the elbow straightens as the arm comes forward (elbow_amp < 0) and folds as it goes back
        pose.update(A.arm_swing(side, phi, peak, fwd=58 if side == "Left" else 66, back=32, elbow=52, elbow_amp=-24,
                                adduct=-6, adduct_amp=-3, twist=6, twist_amp=6, lag=(0.08, 0.15), hand=-10,
                                hand_amp=8, lean=lean))
        g = grab((phi - peak - 0.04) % 1.0)
        pose.update(hand(side, {"Index": 60 - 56 * g, "Middle": 64 - 60 * g, "Ring": 68 - 63 * g, "Pinky": 72 - 66 * g},
                         spread=4 + 18 * g, thumb=42 - 36 * g))
    feet = {}
    for side, _ in SIDES:
        ph = (phi + (0.0 if side == "Left" else 0.5)) % 1.0
        feet[side] = gait_foot(side, ph, RUN)
    SPEEDS["Run"] = RUN["stride"] / (RUN["duty"] * RUN_T / FPS)
    # lowest at mid-stance (the leg loading), highest in the air between steps
    mid_flight = (RUN["duty"] + 0.5) / 2
    z = -0.56 + 0.36 * cwave(phi, 2, -2 * mid_flight)
    # the bowl tipped toward the target and cocked over, held there; each landing jars it
    head = (13 + 1.5 * cwave(phi, 2, -0.1) + 1.5 * jolt, 9 + 1.2 * wave(phi, 1, -0.2), 1.0 * wave(phi, 1, 0.05))
    return {"pose": pose, "x": 0.06 * wave(phi, 1, -0.08), "y": 0.0, "z": z, "feet": feet, "head": head,
            "splay": 0.06, "smooth": 2}


ACTIONS = (("Idle", IDLE_T, idle), ("IdleTank", TANK_T, tank_check), ("IdleSearch", SEARCH_T, search),
           ("Walk", WALK_T, walk), ("Run", RUN_T, run))


def main(blend, out):
    global BODY
    bpy.context.preferences.filepaths.save_version = 0  # no .blend1 backups
    bpy.ops.wm.open_mainfile(filepath=os.path.abspath(blend))
    rig = bpy.data.objects[RIG]
    BODY = Body(rig)
    rig.animation_data_create()
    rig.animation_data.action = None
    for pb in rig.pose.bones:
        pb.rotation_mode = "QUATERNION"
    made = {}
    for name, T, fn in ACTIONS:
        made[name], z = build(rig, name, T, fn)
        print(f"{name}: {T} frames ({T / FPS:.2f} s)"
              + (f", ground speed {SPEEDS[name]:.1f} studs/s" if name in SPEEDS else "")
              + f", pelvis {min(z):+.2f}..{max(z):+.2f}")
    rig.animation_data.action = made["Idle"]
    sc = bpy.context.scene
    sc.render.fps = FPS
    sc.frame_start, sc.frame_end = 0, IDLE_T
    bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath(out))


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
