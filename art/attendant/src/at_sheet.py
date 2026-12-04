"""Tile PNG renders side by side into one contact sheet (runs inside Blender, uses numpy). Loaded by at_build.py.

    make_sheet(out_path, height, [paths...])
"""
import bpy
import numpy as np


def _load(path):
    img = bpy.data.images.load(path, check_existing=False)
    w, h = img.size
    px = np.empty(w * h * 4, dtype=np.float32)
    img.pixels.foreach_get(px)
    bpy.data.images.remove(img)
    return px.reshape(h, w, 4)


def _resize(arr, new_h):
    h, w, _ = arr.shape
    new_w = max(1, int(round(w * new_h / h)))
    ys = (np.arange(new_h) * h / new_h).astype(int)
    xs = (np.arange(new_w) * w / new_w).astype(int)
    return arr[ys][:, xs]


def make_sheet(out, height, paths, gap=4):
    tiles = [_resize(_load(p), height) for p in paths]
    W = sum(t.shape[1] for t in tiles) + gap * (len(tiles) - 1)
    sheet = np.zeros((height, W, 4), dtype=np.float32)
    sheet[..., 3] = 1.0
    sheet[..., :3] = 0.08
    x = 0
    for t in tiles:
        sheet[:, x:x + t.shape[1]] = t
        x += t.shape[1] + gap
    img = bpy.data.images.new("_sheet_tmp", W, height, alpha=True)
    img.pixels.foreach_set(sheet.ravel())
    img.filepath_raw = out
    img.file_format = "PNG"
    img.save()
    bpy.data.images.remove(img)
    return out
