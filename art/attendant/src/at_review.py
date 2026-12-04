"""Review renders. The default studio copies the concept sheet: dark charcoal backdrop, a glossy dark floor with
reflections, a big soft key from the front and bright rims, and the same four angles (front, 3/4, side, back).

    ps = render_views("_r", ["front", "34", "side", "back"], res=(400, 1200))
"""
import bpy
import os
from mathutils import Vector

FLOOR_Z = -4.3
_D = 23.0
# name: (camera location, look-at target, lens mm)
ORTHO = ("ortho", 9.8)      # orthographic review: 9.8 studs across the long side of the frame, centred on z = 0
VIEWS = {
    "front": ((0.0, -30.0, 0.0), (0.0, 0.0, 0.0), ORTHO),
    "34": ((-30.0 * 0.7071, -30.0 * 0.7071, 0.0), (0.0, 0.0, 0.0), ORTHO),     # 45°: the concept's 3/4 angle
    "side": ((30.0, 0.0, 0.0), (0.0, 0.0, 0.0), ORTHO),
    "back": ((0.0, 30.0, 0.0), (0.0, 0.0, 0.0), ORTHO),
    "front_p": ((0.0, -_D, 0.15), (0.0, 0.0, 0.05), 85),
    "head": ((-1.6, -5.2, 3.75), (0.0, -0.25, 3.55), 85),
    "head_side": ((5.4, -0.6, 3.7), (0.0, -0.15, 3.5), 85),
    "head_back": ((1.2, 5.4, 3.9), (0.0, -0.15, 3.55), 85),
    "torso": ((0.0, -9.0, 1.6), (0.0, 0.0, 1.45), 85),
    "torso_back": ((0.0, 9.0, 1.6), (0.0, 0.0, 1.45), 85),
    "hand": ((-0.4, -5.6, -1.3), (1.15, -0.1, -1.6), 85),
    "shoes": ((3.2, -3.6, -3.4), (0.25, -0.2, -4.05), 85),
    # close quality checks
    "q_shoulder": ((2.3, -3.1, 3.3), (0.72, 0.05, 2.55), 85),
    "q_collar": ((2.2, -1.4, 4.3), (0.0, -0.22, 3.0), 85),
    "q_headback": ((-2.0, 3.6, 4.4), (0.0, -0.3, 3.65), 85),
    "q_collar2": ((1.9, -0.35, 4.25), (0.12, -0.12, 2.98), 70),
    "q_mask": ((-0.5, -3.4, 3.6), (0.0, -0.6, 3.5), 85),
    "q_hips": ((0.0, -4.6, 0.5), (0.0, 0.0, 0.2), 85),
    "q_wrist": ((3.9, -2.6, -0.3), (1.2, -0.35, -1.05), 60),
    "q_shoes": ((2.6, -2.9, -3.2), (0.2, -0.3, -4.05), 70),
}


def _col():
    col = bpy.data.collections.get("COL_Review")
    if col is None:
        col = bpy.data.collections.new("COL_Review")
        bpy.context.scene.collection.children.link(col)
    return col


def _obj(name, data, col):
    ob = bpy.data.objects.get(name)
    if ob is None:
        ob = bpy.data.objects.new(name, data)
        col.objects.link(ob)
    return ob


def setup(floor=True):
    sc = bpy.context.scene
    col = _col()
    cam_data = bpy.data.cameras.get("CAM_Review") or bpy.data.cameras.new("CAM_Review")
    cam = _obj("CAM_Review", cam_data, col)
    sc.camera = cam

    def light(name, kind, loc, energy, color, size=4.0, target=(0, 0, 0.5)):
        ld = bpy.data.lights.get(name) or bpy.data.lights.new(name, kind)
        ld.energy = energy
        ld.color = color
        if kind == "AREA":
            ld.size = size
        ob = _obj(name, ld, col)
        ob.location = loc
        d = Vector(target) - Vector(loc)
        ob.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()
        return ob

    light("LGT_Review_Key", "AREA", (-5.0, -12.0, 9.0), 3000, (1.0, 0.99, 0.97), 9.0)
    light("LGT_Review_Fill", "AREA", (9.0, -10.0, 1.0), 800, (1.0, 1.0, 1.0), 10.0)
    light("LGT_Review_RimL", "AREA", (-9.0, 8.0, 6.0), 2600, (1.0, 1.0, 1.0), 5.0)
    light("LGT_Review_RimR", "AREA", (9.0, 8.0, 6.0), 2600, (1.0, 1.0, 1.0), 5.0)
    light("LGT_Review_Top", "AREA", (0.0, 0.0, 12.0), 1200, (1.0, 1.0, 1.0), 8.0, target=(0, 0, 0))
    if floor:
        me = bpy.data.meshes.get("SM_Review_Floor")
        if me is None:
            me = bpy.data.meshes.new("SM_Review_Floor")
            s = 60.0
            me.from_pydata([(-s, -s, 0), (s, -s, 0), (s, s, 0), (-s, s, 0)], [], [(0, 1, 2, 3)])
        fl = _obj("SM_Review_Floor", me, col)
        fl.location = (0, 0, FLOOR_Z)
        mat = bpy.data.materials.get("MAT_Review_Floor") or bpy.data.materials.new("MAT_Review_Floor")
        mat.use_nodes = True
        bsdf = mat.node_tree.nodes.get("Principled BSDF")
        bsdf.inputs["Base Color"].default_value = (0.018, 0.018, 0.020, 1)
        bsdf.inputs["Roughness"].default_value = 0.16
        if not me.materials:
            me.materials.append(mat)
    world = sc.world or bpy.data.worlds.new("World")
    sc.world = world
    world.use_nodes = True
    # the camera sees a plain dark grey backdrop; reflections see a soft studio gradient (dark floor, bright
    # ceiling), so glossy porcelain shows smooth graded reflections along its forms instead of bare light stripes
    wnt = world.node_tree
    wnt.nodes.clear()
    wout = wnt.nodes.new("ShaderNodeOutputWorld")
    bg_cam = wnt.nodes.new("ShaderNodeBackground")
    bg_cam.inputs[0].default_value = (0.026, 0.026, 0.029, 1)
    bg_env = wnt.nodes.new("ShaderNodeBackground")
    tc = wnt.nodes.new("ShaderNodeTexCoord")
    sep = wnt.nodes.new("ShaderNodeSeparateXYZ")
    wnt.links.new(tc.outputs["Generated"], sep.inputs[0])
    ramp = wnt.nodes.new("ShaderNodeValToRGB")
    els = ramp.color_ramp.elements
    els[0].position, els[0].color = 0.0, (0.010, 0.010, 0.011, 1)
    els[1].position, els[1].color = 1.0, (0.50, 0.50, 0.49, 1)
    e = els.new(0.50); e.color = (0.035, 0.035, 0.036, 1)
    e = els.new(0.72); e.color = (0.16, 0.16, 0.16, 1)
    mrw = wnt.nodes.new("ShaderNodeMapRange")
    mrw.inputs["From Min"].default_value = -1.0
    mrw.inputs["From Max"].default_value = 1.0
    wnt.links.new(sep.outputs["Z"], mrw.inputs["Value"])
    wnt.links.new(mrw.outputs["Result"], ramp.inputs["Fac"])
    wnt.links.new(ramp.outputs["Color"], bg_env.inputs["Color"])
    lp = wnt.nodes.new("ShaderNodeLightPath")
    mix = wnt.nodes.new("ShaderNodeMixShader")
    wnt.links.new(lp.outputs["Is Camera Ray"], mix.inputs["Fac"])
    wnt.links.new(bg_env.outputs["Background"], mix.inputs[1])
    wnt.links.new(bg_cam.outputs["Background"], mix.inputs[2])
    wnt.links.new(mix.outputs["Shader"], wout.inputs["Surface"])
    engines = [e.identifier for e in sc.render.bl_rna.properties["engine"].enum_items]
    sc.render.engine = "BLENDER_EEVEE" if "BLENDER_EEVEE" in engines else "BLENDER_EEVEE_NEXT"
    sc.render.resolution_percentage = 100
    sc.render.film_transparent = False
    sc.view_settings.view_transform = "AgX"
    sc.view_settings.exposure = -0.55
    try:
        sc.view_settings.look = "AgX - Medium High Contrast"
    except Exception:
        pass
    sc.eevee.taa_render_samples = 64
    try:
        sc.eevee.use_raytracing = True
        sc.eevee.ray_tracing_options.resolution_scale = "1"
    except Exception:
        pass
    return cam


def aim(cam, loc, target, lens):
    cam.location = loc
    d = Vector(target) - Vector(loc)
    cam.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()
    if isinstance(lens, tuple):
        cam.data.type = "ORTHO"
        cam.data.ortho_scale = lens[1]
    else:
        cam.data.type = "PERSP"
        cam.data.lens = lens
    cam.data.clip_start = 0.05
    cam.data.clip_end = 300


def render_views(tag, views, res=(400, 1200), frame=None, custom=None):
    sc = bpy.context.scene
    cam = setup()
    sc.render.resolution_x, sc.render.resolution_y = res
    if frame is not None:
        sc.frame_set(frame)
    table = dict(VIEWS)
    if custom:
        table.update(custom)
    out = []
    for v in views:
        loc, tgt, lens = table[v]
        aim(cam, loc, tgt, lens)
        path = os.path.join(ROOT, "renders", f"{tag}_{v}.png")
        sc.render.filepath = path
        bpy.ops.render.render(write_still=True)
        out.append(path)
    return out


def clear_review():
    for o in list(bpy.data.objects):
        if o.name.startswith(("CAM_Review", "LGT_Review", "SM_Review")):
            bpy.data.objects.remove(o, do_unlink=True)
    c = bpy.data.collections.get("COL_Review")
    if c:
        bpy.data.collections.remove(c)
