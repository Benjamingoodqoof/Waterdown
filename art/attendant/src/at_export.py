#!/usr/bin/env python3
"""Exports the Attendant for Roblox, into export/:
- Attendant.fbx: the rigged model in its rest pose, with its four palette textures embedded
- Attendant_<Action>.fbx: one per animation (Idle, Walk, Run), to import with the Animation Editor
  (rig and meshes, no textures: the model file has them)
- Attendant.glb: the model with every animation
- Attendant_Roblox.blend: the .blend with every action and its textures packed, for a Roblox plugin

He is built in studs with his origin at the hips (where Roblox puts the HumanoidRootPart), so
nothing is rescaled: 1 Blender unit is 1 stud.

Run it after build.py and at_animate.py:
    python3 at_export.py [BLEND] [OUT_DIR]      (defaults: ../Attendant.blend, ../export)
"""
import os
import sys

import bpy

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.normpath(os.path.join(HERE, "..", "..", "shared")))
import anim_core as A  # noqa: E402

RIG = "Attendant_Rig"
NAMES = ("Idle", "Walk", "Run")


def main(blend, out):
    out = os.path.abspath(out)
    os.makedirs(out, exist_ok=True)
    bpy.context.preferences.filepaths.save_version = 0      # no .blend1 backups
    bpy.ops.wm.open_mainfile(filepath=os.path.abspath(blend))
    rig = bpy.data.objects[RIG]
    for pb in rig.pose.bones:
        pb.rotation_mode = "QUATERNION"
    acts = A.export_actions(rig, out, "Attendant", NAMES)
    print(f"exported to {out}: {', '.join(acts)} at {bpy.context.scene.render.fps} fps")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "..", "Attendant.blend"),
         sys.argv[2] if len(sys.argv) > 2 else os.path.join(HERE, "..", "export"))
