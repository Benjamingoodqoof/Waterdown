"""Palette atlas and materials.

Every opaque part uses one small palette atlas (colour, roughness, metalness). Each face maps all its corners to the
centre of one colour cell, so colours change exactly on mesh edges and stay crisp. The glass (bulb, leaves, neck,
torso core) is its own part with a lime glass material (in Roblox: Material Glass + Transparency).
"""
import bpy
import numpy as np

GRID = 4                      # 4 x 4 cells
TEX = 256
# name: (index, sRGB colour, roughness, metalness)
CELLS = {
    "white": (0, "#DCD7CC", 0.16, 0.0),      # warm porcelain: a soft glaze under a sharp clear coat
    "lime": (1, "#A6D21C", 0.16, 0.0),       # lacquered trim
    "gold": (2, "#E3B65A", 0.11, 1.0),       # polished gold
    "black": (3, "#020202", 0.75, 0.0),      # the slit: deep, matte, almost no reflections
    "chrome": (4, "#E6E8EA", 0.06, 1.0),
    "heel": (5, "#2B2B2D", 0.45, 0.0),
    "lining": (6, "#7FA21F", 0.22, 0.0),
    "hand": (7, "#DDD8CE", 0.16, 0.0),       # same porcelain as the uniform
    "sole": (8, "#BDBAB2", 0.32, 0.0),
    "glass": (9, "#7DA51E", 0.04, 0.0),
    "darkmetal": (10, "#26292C", 0.30, 1.0),  # the neck shaft
}
# cells that get a clear lacquer coat (porcelain, trim, hands); metals and the matte slit do not
COATED = ("white", "lime", "hand", "lining", "sole", "heel")


def cell_uv(name):
    i = CELLS[name][0]
    return ((i % GRID + 0.5) / GRID, (i // GRID + 0.5) / GRID)


def uv4(name, n=4):
    return [cell_uv(name)] * n


def uvrect(name):
    """For loft(..., uv=...): a zero-size rectangle at the cell centre."""
    u, v = cell_uv(name)
    return (u, v, 0.0, 0.0)


def _srgb(h):
    h = h.lstrip("#")
    return np.array([int(h[i:i + 2], 16) / 255.0 for i in (0, 2, 4)])


def _save(arr, path, name):
    img = bpy.data.images.get(name)
    if img is not None:
        bpy.data.images.remove(img)
    img = bpy.data.images.new(name, TEX, TEX, alpha=False)
    flat = np.concatenate([arr, np.ones(arr.shape[:2] + (1,))], axis=2).astype(np.float32)
    img.pixels.foreach_set(flat.ravel())
    img.filepath_raw = path
    img.file_format = "PNG"
    img.save()
    bpy.data.images.remove(img)


def make_palette():
    c = TEX // GRID
    col = np.zeros((TEX, TEX, 3))
    rough = np.ones((TEX, TEX, 3))
    metal = np.zeros((TEX, TEX, 3))
    coat = np.zeros((TEX, TEX, 3))
    for name, (i, hx, r, m) in CELLS.items():
        x0, y0 = (i % GRID) * c, (i // GRID) * c
        col[y0:y0 + c, x0:x0 + c] = _srgb(hx)
        rough[y0:y0 + c, x0:x0 + c] = r
        metal[y0:y0 + c, x0:x0 + c] = m
        coat[y0:y0 + c, x0:x0 + c] = 1.0 if name in COATED else 0.0
    tex = ROOT + "/textures/"
    _save(col, tex + "attendant_palette_color.png", "_pal_c")
    _save(rough, tex + "attendant_palette_roughness.png", "_pal_r")
    _save(metal, tex + "attendant_palette_metalness.png", "_pal_m")
    _save(coat, tex + "attendant_palette_coat.png", "_pal_k")      # Blender only: where the lacquer coat goes


def _img(path, noncolor=False):
    name = path.split("/")[-1]
    img = bpy.data.images.get(name)
    if img is None:
        img = bpy.data.images.load(path)
    else:
        img.filepath = path
        img.reload()
    if noncolor:
        img.colorspace_settings.name = "Non-Color"
    return img


def _set(node, name, value):
    if name in node.inputs:
        node.inputs[name].default_value = value


def make_materials():
    """MAT_ATT_Uniform: the palette atlas (colour, roughness, metalness) plus a clear lacquer coat on the porcelain,
    trim and hands, so the white reads as glazed porcelain with soft strong reflections. MAT_ATT_Glass: refractive
    lime acrylic (in Roblox: Material Glass + Transparency)."""
    tex = ROOT + "/textures/"
    m = bpy.data.materials.get("MAT_ATT_Uniform") or bpy.data.materials.new("MAT_ATT_Uniform")
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    out.location = (500, 0)
    b = nt.nodes.new("ShaderNodeBsdfPrincipled")
    b.location = (150, 0)
    maps = (("attendant_palette_color.png", "Base Color", False), ("attendant_palette_roughness.png", "Roughness", True),
            ("attendant_palette_metalness.png", "Metallic", True), ("attendant_palette_coat.png", "Coat Weight", True))
    for i, (fn, inp, nc) in enumerate(maps):
        t = nt.nodes.new("ShaderNodeTexImage")
        t.location = (-400, 300 - 260 * i)
        t.image = _img(tex + fn, noncolor=nc)
        t.interpolation = "Closest"
        if nc:
            sep = nt.nodes.new("ShaderNodeSeparateColor")
            sep.location = (-120, 300 - 260 * i)
            nt.links.new(t.outputs["Color"], sep.inputs["Color"])
            nt.links.new(sep.outputs[0], b.inputs[inp])
        else:
            nt.links.new(t.outputs["Color"], b.inputs[inp])
    _set(b, "Coat Roughness", 0.03)
    _set(b, "Coat IOR", 1.5)
    _set(b, "Specular IOR Level", 0.5)
    nt.links.new(b.outputs["BSDF"], out.inputs["Surface"])

    g = bpy.data.materials.get("MAT_ATT_Glass") or bpy.data.materials.new("MAT_ATT_Glass")
    g.use_nodes = True
    gb = g.node_tree.nodes.get("Principled BSDF")
    gb.inputs["Base Color"].default_value = hexcol(CELLS["glass"][1])
    gb.inputs["Roughness"].default_value = 0.025
    _set(gb, "IOR", 1.49)                       # acrylic
    _set(gb, "Transmission Weight", 0.0)
    _set(gb, "Coat Weight", 1.0)
    _set(gb, "Coat Roughness", 0.02)
    _set(gb, "Emission Color", hexcol("#7DB017"))
    _set(gb, "Emission Strength", 0.07)        # just enough to read as lit acrylic in the dark, not neon
    # thick acrylic: clear where you look straight through it, denser and greener toward grazing edges
    gnt = g.node_tree
    lw = gnt.nodes.new("ShaderNodeLayerWeight")
    lw.inputs["Blend"].default_value = 0.35
    mr = gnt.nodes.new("ShaderNodeMapRange")
    mr.inputs["To Min"].default_value = 0.64      # the concept's acrylic is dense olive-lime, not clear
    mr.inputs["To Max"].default_value = 0.97
    gnt.links.new(lw.outputs["Facing"], mr.inputs["Value"])
    gnt.links.new(mr.outputs["Result"], gb.inputs["Alpha"])
    for attr, val in (("surface_render_method", "BLENDED"), ("use_transparency_overlap", True)):
        if hasattr(g, attr):
            try:
                setattr(g, attr, val)
            except Exception:
                pass
    g.use_backface_culling = False
    return {"uniform": m, "glass": g}
