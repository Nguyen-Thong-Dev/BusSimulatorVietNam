"""Cockpit v2: normal bake, texture encode, final glTF-ready materials, export + node/pivot audit."""
import json
import os
import subprocess

import bpy

import cv2_bake as K
import cv2_build as B
import cv2_scene as S

TEX = S.TEX_DIR
ALB_PNG = os.path.join(TEX, "cockpit_v2_albedo_2k.png")
ALB_JPG = os.path.join(TEX, "cockpit_v2_albedo_2k.jpg")
NRM_PNG = os.path.join(TEX, "cockpit_v2_normal_2k.png")
ORM_PNG = os.path.join(TEX, "cockpit_v2_orm_2k.png")
GLB_OUT = os.path.join(S.STAGE, "cockpit_v2_preview.glb")
BLEND_OUT = os.path.join(S.STAGE, "cockpit_v2.blend")
BLEND_WORK = os.path.join(S.STAGE, "cockpit_v2_work.blend")


def bake_normal(samples=16, bevel_radius=0.0015):
    mat = bpy.data.materials[K.MAT_MAIN]
    nt, out = K._reset(mat)
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(bsdf.outputs[0], out.inputs["Surface"])
    uvn = nt.nodes.new("ShaderNodeUVMap")
    uvn.uv_map = "UVMap"
    hx = nt.nodes.new("ShaderNodeTexImage")
    hx.image = bpy.data.images["cv2_height"]
    hx.interpolation = "Linear"
    nt.links.new(uvn.outputs["UV"], hx.inputs["Vector"])
    bev = nt.nodes.new("ShaderNodeBevel")
    bev.samples = 16
    bev.inputs["Radius"].default_value = bevel_radius
    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 1.0
    bump.inputs["Distance"].default_value = 0.001
    nt.links.new(hx.outputs["Color"], bump.inputs["Height"])
    nt.links.new(bev.outputs["Normal"], bump.inputs["Normal"])
    nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    img = bpy.data.images.get("cv2_normal")
    if img is None:
        img = bpy.data.images.new("cv2_normal", K.RES, K.RES, alpha=False, float_buffer=False)
    img.colorspace_settings.name = "Non-Color"
    K._image_node(nt, img)
    sc = bpy.context.scene
    S._set_engine_cycles(sc, samples)
    sc.render.bake.normal_space = "TANGENT"
    sc.render.bake.normal_r = "POS_X"
    sc.render.bake.normal_g = "POS_Y"
    sc.render.bake.normal_b = "POS_Z"
    objs = K._select_targets()
    mats = K._dummy_on(objs)
    try:
        bpy.ops.object.bake(type="NORMAL", margin=8, use_clear=True)
    finally:
        K._dummy_off(mats)
    return img.name


def _save(name, path, fmt="PNG"):
    im = bpy.data.images[name]
    im.filepath_raw = path
    im.file_format = fmt
    im.save()
    return os.path.getsize(path)


def save_textures():
    os.makedirs(TEX, exist_ok=True)
    sizes = {
        "albedo_png": _save("cv2_albedo", ALB_PNG),
        "normal_png": _save("cv2_normal", NRM_PNG),
        "orm_png": _save("cv2_orm", ORM_PNG),
    }
    # ICC-free baseline JPEG q88 4:4:4 via system Python Pillow (Blender has no PIL)
    code = (
        "import sys; from PIL import Image; im=Image.open(sys.argv[1]).convert('RGB');"
        "im.save(sys.argv[2],'JPEG',quality=88,subsampling=0,optimize=True,progressive=False)"
    )
    subprocess.run(["python", "-c", code, ALB_PNG, ALB_JPG], capture_output=True, text=True, timeout=120, check=True)
    sizes["albedo_jpg"] = os.path.getsize(ALB_JPG)
    return sizes


def _gltf_output_group():
    g = bpy.data.node_groups.get("glTF Material Output")
    if g is None:
        g = bpy.data.node_groups.new("glTF Material Output", "ShaderNodeTree")
        g.interface.new_socket(name="Occlusion", in_out="INPUT", socket_type="NodeSocketFloat")
        g.interface.new_socket(name="Thickness", in_out="INPUT", socket_type="NodeSocketFloat")
    return g


def _load(path, cs, _cache={}):
    """Load once per build; a second material sharing the file reuses the datablock (round 2b fix:
    removing + reloading dropped the pad material's normal map when grain loaded the same PNG)."""
    name = os.path.basename(path)
    im = bpy.data.images.get(name)
    if im is not None and _cache.get(name) is im:
        im.colorspace_settings.name = cs
        return im
    if im is not None:
        bpy.data.images.remove(im)
    im = bpy.data.images.load(path)
    _cache[name] = im
    im.colorspace_settings.name = cs
    return im


def build_final_materials():
    mat = bpy.data.materials[K.MAT_MAIN]
    nt, out = K._reset(mat)
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.location = (500, 0)
    nt.links.new(bsdf.outputs[0], out.inputs["Surface"])
    t_alb = nt.nodes.new("ShaderNodeTexImage")
    t_alb.image = _load(ALB_JPG, "sRGB")
    t_alb.location = (-400, 300)
    t_orm = nt.nodes.new("ShaderNodeTexImage")
    t_orm.image = _load(ORM_PNG, "Non-Color")
    t_orm.location = (-400, 0)
    t_nrm = nt.nodes.new("ShaderNodeTexImage")
    t_nrm.image = _load(NRM_PNG, "Non-Color")
    t_nrm.location = (-400, -300)
    sep = nt.nodes.new("ShaderNodeSeparateColor")
    sep.location = (-100, 0)
    nmap = nt.nodes.new("ShaderNodeNormalMap")
    nmap.location = (-100, -300)
    nt.links.new(t_alb.outputs["Color"], bsdf.inputs["Base Color"])
    nt.links.new(t_orm.outputs["Color"], sep.inputs["Color"])
    nt.links.new(sep.outputs[1], bsdf.inputs["Roughness"])
    nt.links.new(sep.outputs[2], bsdf.inputs["Metallic"])
    nt.links.new(t_nrm.outputs["Color"], nmap.inputs["Color"])
    nt.links.new(nmap.outputs["Normal"], bsdf.inputs["Normal"])
    grp = nt.nodes.new("ShaderNodeGroup")
    grp.node_tree = _gltf_output_group()
    grp.location = (500, -400)
    nt.links.new(sep.outputs[0], grp.inputs["Occlusion"])
    mat.use_backface_culling = True

    g = bpy.data.materials[K.MAT_GLASS]
    nt, out = K._reset(g)
    b2 = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(b2.outputs[0], out.inputs["Surface"])
    b2.inputs["Base Color"].default_value = (0.010, 0.011, 0.012, 1.0)
    b2.inputs["Roughness"].default_value = 0.05
    b2.inputs["Metallic"].default_value = 0.0
    b2.inputs["Alpha"].default_value = 0.10
    if "Coat Weight" in b2.inputs:
        b2.inputs["Coat Weight"].default_value = 0.6
        b2.inputs["Coat Roughness"].default_value = 0.03
    try:
        g.surface_render_method = "BLENDED"
    except Exception:  # noqa: BLE001
        pass
    g.use_backface_culling = True
    return [mat.name, g.name]


def strip_helper_layers():
    out = {}
    for o in B._objs():
        me = o.data
        for nm in ("orig_uv", "rimparam"):
            lay = me.uv_layers.get(nm)
            if lay is not None:
                me.uv_layers.remove(lay)
        me.uv_layers.active = me.uv_layers["UVMap"]
        a = me.attributes.get("cpv2_class")
        if a is not None:
            me.attributes.remove(a)
        for k in ("cpv2_rim_done", "cpv2_normals_done", "_rim_faces"):
            if k in o:
                del o[k]
        out[o.name] = [u.name for u in me.uv_layers]
    return out


def export_glb():
    qa = bpy.data.collections.get("CV2_QA")
    qa_objs = set(qa.all_objects) if qa else set()
    if bpy.context.object and bpy.context.object.mode != "OBJECT":
        bpy.ops.object.mode_set(mode="OBJECT")
    bpy.ops.object.select_all(action="DESELECT")
    for o in bpy.context.scene.objects:
        if o not in qa_objs:
            o.select_set(True)
    bpy.ops.export_scene.gltf(
        filepath=GLB_OUT, export_format="GLB", use_selection=True, export_extras=True, export_yup=True,
        export_apply=False, export_texcoords=True, export_normals=True, export_tangents=True,
        export_materials="EXPORT", export_image_format="AUTO", export_cameras=False, export_lights=False,
        export_animations=False,
    )
    bpy.ops.object.select_all(action="DESELECT")
    return os.path.getsize(GLB_OUT)


def glb_audit(src=S.GLB_SRC, dst=GLB_OUT):
    """Compare node names/hierarchy/TRS of source vs preview GLB (system python, pure json)."""
    code = r'''
import json,struct,sys
def load(p):
    f=open(p,'rb');f.read(12);l,t=struct.unpack('<II',f.read(8));return json.loads(f.read(l))
a=load(sys.argv[1]);b=load(sys.argv[2])
def table(j):
    par={}
    for i,n in enumerate(j['nodes']):
        for c in n.get('children',[]): par[c]=j['nodes'][i]['name']
    return {n['name']:(par.get(i),[round(v,6) for v in n.get('translation',[0,0,0])],[round(v,6) for v in n.get('rotation',[0,0,0,1])],[round(v,6) for v in n.get('scale',[1,1,1])],n.get('extras')) for i,n in enumerate(j['nodes'])}
ta,tb=table(a),table(b)
missing=sorted(set(ta)-set(tb));extra=sorted(set(tb)-set(ta))
diff=[]
for k in ta:
    if k in tb and ta[k]!=tb[k]:
        da=ta[k];db=tb[k];dt=max(abs(x-y) for x,y in zip(da[1],db[1]));dr=max(abs(x-y) for x,y in zip(da[2],db[2]))
        if da[0]!=db[0] or dt>1e-5 or dr>1e-5 or da[3]!=db[3] or da[4]!=db[4]: diff.append((k,da,db))
def prims(j,name):
    for n in j['nodes']:
        if n['name']==name and 'mesh' in n: return [j['materials'][p['material']]['name'] for p in j['meshes'][n['mesh']]['primitives']]
    return []
print(json.dumps({'nodes_src':len(a['nodes']),'nodes_dst':len(b['nodes']),'missing':missing,'extra':extra,'trs_diffs':diff,
 'mats_src':len(a['materials']),'mats_dst':len(b['materials']),'images_dst':[(i.get('name'),i.get('mimeType')) for i in b.get('images',[])],
 'scene_roots_equal': sorted(a['nodes'][i]['name'] for i in a['scenes'][0]['nodes'])==sorted(b['nodes'][i]['name'] for i in b['scenes'][0]['nodes'])}))
'''
    r = subprocess.run(["python", "-c", code, src, dst], capture_output=True, text=True, timeout=120)
    return r.stdout.strip() or r.stderr[-800:]


def save_blend(path):
    bpy.ops.wm.save_as_mainfile(filepath=path, copy=True, compress=True)
    return os.path.getsize(path)


# ---------------------------------------------------------------------------
# Round 2: tiling grain set + 1K atlas normal + final materials
# ---------------------------------------------------------------------------
NRM_1K = os.path.join(TEX, "cockpit_v2_normal_1k.png")
TILE_NRM = os.path.join(TEX, "cockpit_v2_tile_normal_1k.png")
TILE_PAD_ALB = os.path.join(TEX, "cockpit_v2_pad_albedo_512.jpg")
TILE_PAD_ORM = os.path.join(TEX, "cockpit_v2_pad_orm_512.png")
TILE_GRN_ALB = os.path.join(TEX, "cockpit_v2_grain_albedo_512.jpg")
TILE_GRN_ORM = os.path.join(TEX, "cockpit_v2_grain_orm_512.png")
PAD_LIN = 0.0285     # matte anti-glare black  (~sRGB 47, ADR-0004 Sunset crush-safe)
GRN_LIN = 0.0460     # charcoal pebbled plastic (~sRGB 60 incl. texture mottle)


def make_tiling_textures():
    """Shared 1K pebble normal (Poly Haven leather_red_02 nor_gl, tileable) + per-material 512 albedo/ORM."""
    import numpy as np
    os.makedirs(TEX, exist_ok=True)

    def px(name):
        im = bpy.data.images[name]
        a = np.empty(len(im.pixels), dtype=np.float32)
        im.pixels.foreach_get(a)
        return a.reshape(im.size[1], im.size[0], 4)

    def save(name, arr, path, cs, fmt="PNG"):
        h, w = arr.shape[:2]
        im = bpy.data.images.get(name)
        if im is not None:
            bpy.data.images.remove(im)
        im = bpy.data.images.new(name, w, h, alpha=False, float_buffer=False)
        im.colorspace_settings.name = cs
        im.pixels.foreach_set(np.ascontiguousarray(arr, dtype=np.float32).ravel())
        im.filepath_raw = path
        im.file_format = fmt
        im.save()
        return os.path.getsize(path)

    def half(a):
        return 0.25 * (a[0::2, 0::2] + a[1::2, 0::2] + a[0::2, 1::2] + a[1::2, 1::2])

    nrm = px("leather_red_02_nor_gl")
    disp = px("leather_red_02_Displacement")[..., 0]
    rgh = px("leather_red_02_Rough")[..., 0]
    d5 = half(disp)
    r5 = half(rgh)
    dn = (d5 - d5.mean()) / max(float(d5.std()), 1e-6)
    rn = (r5 - r5.mean()) / max(float(r5.std()), 1e-6)
    ones = np.ones_like(d5)
    sizes = {"tile_normal": save("cv2_tile_normal", nrm, TILE_NRM, "Non-Color")}
    # albedo: pre-multiplied neutral grey, pebble tops a touch lighter (sRGB-encoded bytes)
    for lin, path_a, path_o, rbase, ramp in ((PAD_LIN, TILE_PAD_ALB, TILE_PAD_ORM, 0.90, 0.05),
                                             (GRN_LIN, TILE_GRN_ALB, TILE_GRN_ORM, 0.70, 0.08)):
        a = np.clip(lin * (1.0 + 0.10 * dn), 0.0, 1.0)
        s = np.where(a <= 0.0031308, a * 12.92, 1.055 * np.power(a, 1.0 / 2.4) - 0.055)
        tmp_png = path_a.replace(".jpg", "_tmp.png")
        save("cv2_tmp_alb", np.dstack([s, s, s, ones]), tmp_png, "sRGB")
        code = (
            "import sys; from PIL import Image; im=Image.open(sys.argv[1]).convert('RGB');"
            "im.save(sys.argv[2],'JPEG',quality=88,subsampling=0,optimize=True,progressive=False)"
        )
        subprocess.run(["python", "-c", code, tmp_png, path_a], capture_output=True, text=True, timeout=120, check=True)
        os.remove(tmp_png)
        sizes[os.path.basename(path_a)] = os.path.getsize(path_a)
        g = np.clip(rbase + ramp * rn - 0.03 * dn, 0.3, 1.0)
        sizes[os.path.basename(path_o)] = save("cv2_tmp_orm", np.dstack([ones, g, 0.0 * ones, ones]), path_o, "Non-Color")
    return sizes


def downsample_atlas_normal():
    code = (
        "import sys; from PIL import Image; im=Image.open(sys.argv[1]).convert('RGB');"
        "im.resize((1024,1024),Image.LANCZOS).save(sys.argv[2],optimize=True)"
    )
    subprocess.run(["python", "-c", code, NRM_PNG, NRM_1K], capture_output=True, text=True, timeout=120, check=True)
    return os.path.getsize(NRM_1K)


def downsample_atlas_orm():
    orm1k = os.path.join(TEX, "cockpit_v2_orm_1k.png")
    code = (
        "import sys; from PIL import Image; im=Image.open(sys.argv[1]).convert('RGB');"
        "im.resize((1024,1024),Image.LANCZOS).save(sys.argv[2],optimize=True)"
    )
    subprocess.run(["python", "-c", code, ORM_PNG, orm1k], capture_output=True, text=True, timeout=120, check=True)
    return orm1k


def _pbr_tree(mat, alb_path, orm_path, nrm_path, nrm_strength=1.0, occlusion=True):
    nt, out = K._reset(mat)
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(bsdf.outputs[0], out.inputs["Surface"])
    t_alb = nt.nodes.new("ShaderNodeTexImage")
    t_alb.image = _load(alb_path, "sRGB")
    t_orm = nt.nodes.new("ShaderNodeTexImage")
    t_orm.image = _load(orm_path, "Non-Color")
    t_nrm = nt.nodes.new("ShaderNodeTexImage")
    t_nrm.image = _load(nrm_path, "Non-Color")
    sep = nt.nodes.new("ShaderNodeSeparateColor")
    nmap = nt.nodes.new("ShaderNodeNormalMap")
    nmap.inputs["Strength"].default_value = nrm_strength
    nt.links.new(t_alb.outputs["Color"], bsdf.inputs["Base Color"])
    nt.links.new(t_orm.outputs["Color"], sep.inputs["Color"])
    nt.links.new(sep.outputs[1], bsdf.inputs["Roughness"])
    nt.links.new(sep.outputs[2], bsdf.inputs["Metallic"])
    nt.links.new(t_nrm.outputs["Color"], nmap.inputs["Color"])
    nt.links.new(nmap.outputs["Normal"], bsdf.inputs["Normal"])
    if occlusion:
        grp = nt.nodes.new("ShaderNodeGroup")
        grp.node_tree = _gltf_output_group()
        nt.links.new(sep.outputs[0], grp.inputs["Occlusion"])
    mat.use_backface_culling = True
    return mat


def build_final_materials_r2():
    _load.__defaults__[0].clear()
    orm1k = downsample_atlas_orm()
    _pbr_tree(bpy.data.materials[K.MAT_MAIN], ALB_JPG, orm1k, NRM_1K, 1.0, True)
    _pbr_tree(bpy.data.materials["mat_cpv2_pad"], TILE_PAD_ALB, TILE_PAD_ORM, TILE_NRM, 0.55, False)
    _pbr_tree(bpy.data.materials["mat_cpv2_grain"], TILE_GRN_ALB, TILE_GRN_ORM, TILE_NRM, 0.8, False)
    g = bpy.data.materials[K.MAT_GLASS]
    nt, out = K._reset(g)
    b2 = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(b2.outputs[0], out.inputs["Surface"])
    b2.inputs["Base Color"].default_value = (0.010, 0.011, 0.012, 1.0)
    b2.inputs["Roughness"].default_value = 0.05
    b2.inputs["Metallic"].default_value = 0.0
    b2.inputs["Alpha"].default_value = 0.10
    if "Coat Weight" in b2.inputs:
        b2.inputs["Coat Weight"].default_value = 0.6
        b2.inputs["Coat Roughness"].default_value = 0.03
    try:
        g.surface_render_method = "BLENDED"
    except Exception:  # noqa: BLE001
        pass
    g.use_backface_culling = True
    return [m.name for m in (bpy.data.materials[K.MAT_MAIN], bpy.data.materials["mat_cpv2_pad"],
                             bpy.data.materials["mat_cpv2_grain"], g)]


def remove_unused_slots():
    """Drop material slots with no faces (remap indices manually; no operator context needed)."""
    out = {}
    for o in B._objs():
        me = o.data
        idx = [0] * len(me.polygons)
        me.polygons.foreach_get("material_index", idx)
        used = sorted(set(idx))
        mats = [me.materials[i] for i in used]
        remap = {old: new for new, old in enumerate(used)}
        me.materials.clear()
        for m in mats:
            me.materials.append(m)
        me.polygons.foreach_set("material_index", [remap[i] for i in idx])
        me.update()
        out[o.name] = [m.name for m in me.materials]
    return out
