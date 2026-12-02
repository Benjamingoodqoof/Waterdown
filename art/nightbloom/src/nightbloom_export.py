#!/usr/bin/env python3
"""Exports Nightbloom for Roblox: Nightbloom.fbx, the rigged model in its rest pose with the
textures embedded, for the 3D Importer.

The model is already in studs with its origin at the pelvis (where Roblox puts the
HumanoidRootPart), so nothing is rescaled: 1 Blender unit is 1 stud.

Usage: python3 nightbloom_export.py BLEND OUT_DIR
"""
import os
import sys

import bpy

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.normpath(os.path.join(HERE, "..", "..", "shared")))
from anim_core import FBX_KW  # noqa: E402

RIG = "Nightbloom_Rig"


def main(blend, out):
    os.makedirs(out, exist_ok=True)
    bpy.ops.wm.open_mainfile(filepath=os.path.abspath(blend))
    rig = bpy.data.objects[RIG]
    meshes = [o for o in bpy.data.objects if o.type == "MESH"]
    # Roblox matches animation tracks to parts and bones by name: a mesh named like a bone takes
    # that bone's track, and whatever is skinned to the bone stays frozen
    clash = {b.name for b in rig.data.bones} & {o.name for o in meshes}
    if clash:
        raise ValueError(f"meshes named like bones (rename them): {sorted(clash)}")
    path = os.path.join(out, "Nightbloom.fbx")
    bpy.ops.export_scene.fbx(filepath=path, bake_anim=False, **FBX_KW)
    tris = sum(len(p.vertices) - 2 for o in meshes for p in o.data.polygons)
    print(f"exported {path}: {len(meshes)} meshes, {len(rig.data.bones)} bones, {tris} triangles")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
