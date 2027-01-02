"""Cockpit v2 material assignment + data/AO bakes (Cycles) for the unique 2K atlas.

Pipeline:
  assign_materials()     cpv2 faces -> mat_cpv2_cockpit, binnacle glass -> mat_cpv2_glass, drop unused slots
  bake_data()            EMIT bakes (float): world position, world normal, misc (class, bevel-edge, rim params),
                         original albedo (floor/seat fabric atlas via orig_uv) + Cycles AO bake
  (cv2_compose.py)       NumPy composition -> albedo / ORM / height
  bake_normal()          tangent-space NORMAL bake from Bevel + Bump(height)
"""
import os

import bpy

import cv2_build as B
import cv2_scene as S

RES = 2048
MAT_MAIN = "mat_cpv2_cockpit"
MAT_GLASS = "mat_cpv2_glass"
DUMMY = "CV2_DUMMY_BAKE"
DATA_IMAGES = ("cv2_pos", "cv2_nrm", "cv2_misc", "cv2_rim", "cv2_orig", "cv2_ao")


def _img(name, float_buf=True, res=RES, color=(0, 0, 0, 1)):
    im = bpy.data.images.get(name)
    if im is not None and (im.size[0] != res or im.is_float != float_buf):
        bpy.data.images.remove(im)
        im = None
    if im is None:
        im = bpy.data.images.new(name, res, res, alpha=True, float_buffer=float_buf)
        im.generated_color = color
    im.colorspace_settings.name = "Non-Color"
    return im


def _get_mat(name):
    m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    m.use_nodes = True
    return m


def assign_materials():
    m_main = _get_mat(MAT_MAIN)
    m_glass = _get_mat(MAT_GLASS)
    m_main.use_backface_culling = True
    out = {}
    for o in B._objs():
        me = o.data
        names = [m.name if m else "" for m in me.materials]
        if MAT_MAIN not in names:
            me.materials.append(m_main)
        names = [m.name if m else "" for m in me.materials]
        i_main = names.index(MAT_MAIN)
        cls = [0.0] * len(me.polygons)
        me.attributes["cpv2_class"].data.foreach_get("value", cls)
        i_glass = None
        if any(c == -2 for c in cls):
            if MAT_GLASS not in names:
                me.materials.append(m_glass)
            names = [m.name if m else "" for m in me.materials]
            i_glass = names.index(MAT_GLASS)
        idx = [0] * len(me.polygons)
        me.polygons.foreach_get("material_index", idx)
        for i, c in enumerate(cls):
            if c >= 0:
                idx[i] = i_main
            elif c == -2:
                idx[i] = i_glass
        me.polygons.foreach_set("material_index", idx)
        me.update()
        with bpy.context.temp_override(object=o, active_object=o, selected_objects=[o], selected_editable_objects=[o]):
            bpy.ops.object.material_slot_remove_unused()
        out[o.name] = [m.name for m in o.data.materials]
    return out


# ---------------------------------------------------------------------------
# Node helpers
# ---------------------------------------------------------------------------
def _reset(mat):
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    out.location = (900, 0)
    return nt, out


def _image_node(nt, img, active=True, loc=(700, 300)):
    n = nt.nodes.new("ShaderNodeTexImage")
    n.image = img
    n.location = loc
    n.interpolation = "Closest"
    if active:
        nt.nodes.active = n
        n.select = True
    return n


def _emit(nt, out, socket):
    em = nt.nodes.new("ShaderNodeEmission")
    em.inputs["Strength"].default_value = 1.0
    nt.links.new(socket, em.inputs["Color"])
    nt.links.new(em.outputs["Emission"], out.inputs["Surface"])
    return em


def _vec_math(nt, op, a=None, b=None):
    n = nt.nodes.new("ShaderNodeVectorMath")
    n.operation = op
    if a is not None:
        if isinstance(a, tuple):
            n.inputs[0].default_value = a
        else:
            nt.links.new(a, n.inputs[0])
    if b is not None:
        if isinstance(b, tuple):
            n.inputs[1].default_value = b
        else:
            nt.links.new(b, n.inputs[1])
    return n


def _math(nt, op, a=None, b=None):
    n = nt.nodes.new("ShaderNodeMath")
    n.operation = op
    for i, v in enumerate((a, b)):
        if v is None:
            continue
        if isinstance(v, (int, float)):
            n.inputs[i].default_value = v
        else:
            nt.links.new(v, n.inputs[i])
    return n


def _combine(nt, r, g, b):
    n = nt.nodes.new("ShaderNodeCombineXYZ")
    for i, v in enumerate((r, g, b)):
        if isinstance(v, (int, float)):
            n.inputs[i].default_value = v
        else:
            nt.links.new(v, n.inputs[i])
    return n


def setup_data_material(mode):
    mat = bpy.data.materials[MAT_MAIN]
    nt, out = _reset(mat)
    geo = nt.nodes.new("ShaderNodeNewGeometry")
    if mode == "POS":
        v = _vec_math(nt, "ADD", geo.outputs["Position"], (2.0, 0.0, 0.0))
        _emit(nt, out, v.outputs[0])
        target = "cv2_pos"
    elif mode == "NRM":
        v = _vec_math(nt, "MULTIPLY_ADD", geo.outputs["True Normal"], (0.5, 0.5, 0.5))
        v.inputs[2].default_value = (0.5, 0.5, 0.5)
        _emit(nt, out, v.outputs[0])
        target = "cv2_nrm"
    elif mode == "MISC":
        attr = nt.nodes.new("ShaderNodeAttribute")
        attr.attribute_type = "GEOMETRY"
        attr.attribute_name = "cpv2_class"
        bev = nt.nodes.new("ShaderNodeBevel")
        bev.samples = 16
        bev.inputs["Radius"].default_value = 0.006
        d = _vec_math(nt, "DOT_PRODUCT", bev.outputs["Normal"], geo.outputs["True Normal"])
        c = _combine(nt, _math(nt, "ADD", attr.outputs["Fac"], 1.0).outputs[0], d.outputs["Value"], 0.0)
        _emit(nt, out, c.outputs[0])
        target = "cv2_misc"
    elif mode == "RIM":
        uvn = nt.nodes.new("ShaderNodeUVMap")
        uvn.uv_map = "rimparam"
        sep = nt.nodes.new("ShaderNodeSeparateXYZ")
        nt.links.new(uvn.outputs["UV"], sep.inputs[0])
        c = _combine(nt, _math(nt, "ADD", sep.outputs[0], 4.0).outputs[0],
                     _math(nt, "ADD", sep.outputs[1], 0.5).outputs[0], 0.0)
        _emit(nt, out, c.outputs[0])
        target = "cv2_rim"
    elif mode == "ORIG":
        uvn = nt.nodes.new("ShaderNodeUVMap")
        uvn.uv_map = "orig_uv"
        tx = nt.nodes.new("ShaderNodeTexImage")
        tx.image = bpy.data.images["bluesky_cabin_fabrics_1024"]
        tx.interpolation = "Linear"
        nt.links.new(uvn.outputs["UV"], tx.inputs["Vector"])
        _emit(nt, out, tx.outputs["Color"])
        target = "cv2_orig"
    elif mode == "AO":
        bsdf = nt.nodes.new("ShaderNodeBsdfDiffuse")
        nt.links.new(bsdf.outputs[0], out.inputs["Surface"])
        target = "cv2_ao"
    else:
        raise ValueError(mode)
    _image_node(nt, bpy.data.images[target])
    return target


def _dummy_on(objs):
    dummy = bpy.data.images.get(DUMMY) or bpy.data.images.new(DUMMY, 64, 64)
    touched = []
    for o in objs:
        for m in o.data.materials:
            if m is None or m.name == MAT_MAIN or m in touched:
                continue
            nt = m.node_tree
            n = nt.nodes.new("ShaderNodeTexImage")
            n.name = "CV2_DUMMY_NODE"
            n.image = dummy
            nt.nodes.active = n
            touched.append(m)
    return touched


def _dummy_off(mats):
    for m in mats:
        n = m.node_tree.nodes.get("CV2_DUMMY_NODE")
        if n is not None:
            m.node_tree.nodes.remove(n)


def _select_targets():
    objs = B._objs()
    if bpy.context.object and bpy.context.object.mode != "OBJECT":
        bpy.ops.object.mode_set(mode="OBJECT")
    bpy.ops.object.select_all(action="DESELECT")
    for o in objs:
        o.select_set(True)
        o.data.uv_layers.active = o.data.uv_layers["UVMap"]
        o.data.uv_layers["UVMap"].active_render = True
    bpy.context.view_layer.objects.active = objs[0]
    return objs


def bake_pass(mode, samples=None):
    sc = bpy.context.scene
    S._set_engine_cycles(sc, samples or 1)
    sc.render.bake.margin = 8
    try:
        sc.render.bake.margin_type = "EXTEND"
    except Exception:  # noqa: BLE001
        pass
    sc.render.bake.use_clear = True
    target = setup_data_material(mode)
    objs = _select_targets()
    mats = _dummy_on(objs)
    try:
        if mode == "AO":
            sc.world.light_settings.distance = 0.16
            sc.cycles.samples = samples or 128
            bpy.ops.object.bake(type="AO", margin=8, use_clear=True)
        else:
            sc.cycles.samples = 1
            bpy.ops.object.bake(type="EMIT", margin=8, use_clear=True)
    finally:
        _dummy_off(mats)
    return target


def ensure_data_images():
    for n in DATA_IMAGES:
        _img(n, float_buf=True)
    return list(DATA_IMAGES)
