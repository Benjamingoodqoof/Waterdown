#!/usr/bin/env python3
"""Builds The Attendant from scratch and saves it.

Usage: python3 build.py [OUT.blend]      (needs `pip install bpy`, Blender as a Python module;
       OUT defaults to ../Attendant.blend)
"""
import os
import sys

SRC = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(SRC)
exec(open(os.path.join(SRC, "at_build.py"), encoding="utf8").read())


def main(out):
    build_all()
    clear_review()
    bpy.context.scene.frame_set(0)
    for _ in range(3):
        bpy.ops.outliner.orphans_purge(do_local_ids=True, do_linked_ids=True, do_recursive=True)
    bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath(out), relative_remap=True)
    print("SAVED", out)


if __name__ == "__main__":
    args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:]
    main(args[0] if args else os.path.join(ROOT, "Attendant.blend"))
