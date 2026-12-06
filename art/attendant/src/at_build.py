"""Builds The Attendant from scratch in an empty scene.

    python3 build.py OUT.blend        (see build.py; needs `pip install bpy`)

Roblox parts (each a skinned MeshPart under 10k triangles): HeadShell, Glass, Torso, Trim, CoatTails, Arms, Hands, Legs,
Shoes.
"""
import os

import bpy

SRC = globals().get("SRC") or os.path.dirname(os.path.abspath(__file__))
for _m in ("at_common", "at_shapes", "at_sdf", "at_geo", "at_rig", "at_look", "at_body", "at_head", "at_hands",
           "at_skin", "at_review", "at_sheet"):
    exec(open(os.path.join(SRC, _m + ".py"), encoding="utf8").read())

# the head's opaque part is HeadShell, not Head: Roblox matches animation tracks to parts and bones by name, and a mesh
# named like the Head bone would take that bone's track (and whatever is skinned to the bone would freeze)
PART_ORDER = ["HeadShell", "Glass", "Torso", "Trim", "CoatTails", "Arms", "Hands", "Legs", "Shoes"]


def clear_scene():
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o, do_unlink=True)
    for coll in (bpy.data.meshes, bpy.data.armatures, bpy.data.materials, bpy.data.images, bpy.data.cameras, bpy.data.lights):
        for d in list(coll):
            if d.users == 0:
                coll.remove(d)
    for c in list(bpy.data.collections):
        bpy.data.collections.remove(c)


LEAN_DEG = 3.0     # the upper torso tips forward over the waist, as in the concept's hunched profile


def apply_lean(rig_ob, objs, deg=LEAN_DEG):
    """Bake a subtle forward lean into the bind pose: the upper torso tips forward about the waist while the neck,
    head and arms keep their world orientation (the arms still hang plumb, the head stays level). The skinned
    meshes are deformed by the rig, then that pose becomes the new rest pose, so the bind pose stays clean."""
    import math
    from mathutils import Matrix
    vl = bpy.context.view_layer
    for o in list(vl.objects):
        o.select_set(False)
    vl.objects.active = rig_ob
    rig_ob.select_set(True)
    bpy.ops.object.mode_set(mode="POSE")
    P = rig_ob.pose.bones

    def orient(name, d):
        vl.update()
        pb = P[name]
        head = pb.matrix.translation.copy()
        rest = pb.bone.matrix_local.to_3x3().to_4x4()
        pb.matrix = Matrix.Translation(head) @ Matrix.Rotation(math.radians(d), 4, "X") @ rest
        vl.update()
    orient("UpperTorso", deg)
    orient("Neck", 0.0)
    orient("Head", 0.0)
    orient("LeftUpperArm", 0.0)
    orient("RightUpperArm", 0.0)
    bpy.ops.object.mode_set(mode="OBJECT")
    for ob in objs:
        for o in list(vl.objects):
            o.select_set(False)
        vl.objects.active = ob
        ob.select_set(True)
        bpy.ops.object.modifier_apply(modifier="Armature")
    for o in list(vl.objects):
        o.select_set(False)
    vl.objects.active = rig_ob
    rig_ob.select_set(True)
    bpy.ops.object.mode_set(mode="POSE")
    bpy.ops.pose.armature_apply(selected=False)
    bpy.ops.object.mode_set(mode="OBJECT")
    for ob in objs:
        bind(ob, rig_ob)


def build_all():
    import time
    t0 = time.time()
    clear_scene()
    sc = bpy.context.scene
    sc.render.fps = 24
    sc.frame_start, sc.frame_end = 0, 48
    rig_ob = build_rig(RIG_NAME)
    get_col().objects.link(rig_ob)
    bpy.context.scene.collection.objects.unlink(rig_ob)
    make_palette()
    MATS.update(make_materials())

    pieces = []
    pieces += build_torso()
    pieces += build_arms()
    base = [o for o, _, _ in pieces if o.name == "p_jacket" or o.name.startswith("p_arm_")]
    pieces += build_epaulettes(base)
    pieces += build_skirt()
    pieces += build_legs()
    pieces += build_shoes()
    pieces += build_head()
    pieces += build_hands()

    print("PIECES", {ob.name: tri_count(ob) for ob, _, _ in pieces})
    T = bone_table()
    # the trim, windows and epaulettes lying on the jacket copy its weights, so they move exactly with it
    SURFACE["jacket"] = next(o for o, _, _ in pieces if o.name == "p_jacket")
    for ob, part, spec in pieces:
        assign(ob, spec, T)
    parts = {}
    for ob, part, spec in pieces:
        parts.setdefault(part, []).append(ob)
    stats = {}
    for part in PART_ORDER:
        objs = parts.get(part, [])
        if not objs:
            continue
        ob = join(objs, part) if len(objs) > 1 else objs[0]
        ob.name = ob.data.name = part
        # the meshing can leave the odd duplicate triangle, which the FBX exporter warns is invalid
        nf = len(ob.data.polygons)
        if ob.data.validate(clean_customdata=False):
            print(f"VALIDATE {part}: removed {nf - len(ob.data.polygons)} duplicate faces")
        limit_normalise(ob)
        bind(ob, rig_ob)
        stats[part] = tri_count(ob)
    apply_lean(rig_ob, [bpy.data.objects[p] for p in PART_ORDER if bpy.data.objects.get(p)])
    clash = {b.name for b in rig_ob.data.bones} & set(stats)
    if clash:
        raise ValueError(f"meshes named like bones (rename them): {sorted(clash)}")
    stats["total"] = sum(stats.values())
    bad = {p: unweighted(bpy.data.objects[p]) for p in PART_ORDER if bpy.data.objects.get(p)}
    print("SKIN unweighted verts per part:", bad)
    stats["seconds"] = round(time.time() - t0, 1)
    print("BUILD", stats)
    return stats
