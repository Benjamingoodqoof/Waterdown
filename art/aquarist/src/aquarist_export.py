#!/usr/bin/env python3
"""Exports the Aquarist's animations for Roblox:
- Aquarist_<Action>.fbx: one per animation (Idle, IdleTank, IdleSearch, Walk, Run), with the rig and meshes
  (textures aren't in the .blend, so none are embedded: the model you already imported has them)
- Aquarist_Roblox.blend: the .blend with every action, for exporting with a Roblox plugin

The model is already in studs with its origin at the pelvis (where Roblox puts the
HumanoidRootPart), so nothing is rescaled: 1 Blender unit is 1 stud.

Usage: python3 aquarist_export.py BLEND OUT_DIR
"""
import os
import sys

import bpy

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.normpath(os.path.join(HERE, "..", "..", "shared")))
from anim_core import FBX_KW  # noqa: E402

RIG = "Aquarist_Rig"
NAMES = ("Idle", "IdleTank", "IdleSearch", "Walk", "Run")


def main(blend, out):
    os.makedirs(out, exist_ok=True)
    bpy.context.preferences.filepaths.save_version = 0  # no .blend1 backups
    bpy.ops.wm.open_mainfile(filepath=os.path.abspath(blend))
    rig = bpy.data.objects[RIG]
    sc = bpy.context.scene
    kw = dict(FBX_KW, embed_textures=False, path_mode="STRIP")
    for name in NAMES:
        act = bpy.data.actions[name]
        rig.animation_data.action = act
        sc.frame_start, sc.frame_end = int(act.frame_start), int(act.frame_end)
        bpy.ops.export_scene.fbx(filepath=os.path.join(out, f"Aquarist_{name}.fbx"), bake_anim=True,
                                 bake_anim_use_all_actions=False, bake_anim_use_nla_strips=False,
                                 bake_anim_force_startend_keying=True, bake_anim_simplify_factor=0.0, **kw)
    rig.animation_data.action = bpy.data.actions["Idle"]
    sc.frame_start, sc.frame_end = 0, int(bpy.data.actions["Idle"].frame_end)
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(os.path.abspath(out), "Aquarist_Roblox.blend"))
    print(f"exported to {out}: {', '.join(NAMES)} at {sc.render.fps} fps")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
