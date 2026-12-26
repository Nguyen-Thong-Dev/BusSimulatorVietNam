#!/usr/bin/env python3
"""Shared Blender 5.3 Geometry, PBR Material & External-URI GLB Export Utilities
for the Bus Simulator Viet Nam World Asset Kit (v0.2.0).

NEVER calls bpy.ops.wm.read_factory_settings().
All geometry uses Godot coordinate helpers (X=Right, Y=Up flush at 0, -Z=Forward)
mapped cleanly into Blender via g2b(gx, gy, gz) = (gx, -gz, gy) and exported with export_yup=True.
"""

import json
import math
import os
import shutil
import struct
import tempfile

import bmesh
import bpy
from mathutils import Matrix, Vector

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
WORLD_VN_DIR = os.path.join(REPO_ROOT, "assets", "world_vn")
TEX_DIR = os.path.join(WORLD_VN_DIR, "textures")
BUILDINGS_DIR = os.path.join(WORLD_VN_DIR, "buildings")
LANDMARKS_DIR = os.path.join(WORLD_VN_DIR, "landmarks")
FOLIAGE_DIR = os.path.join(WORLD_VN_DIR, "foliage")
PROPS_DIR = os.path.join(WORLD_VN_DIR, "props")
QA_DIR = os.path.join(REPO_ROOT, "_staging", "world_vn_qa")

for _d in (TEX_DIR, BUILDINGS_DIR, LANDMARKS_DIR, FOLIAGE_DIR, PROPS_DIR, QA_DIR):
    os.makedirs(_d, exist_ok=True)


def g2b(gx: float, gy: float, gz: float) -> Vector:
    """Godot (X Right, Y Up, Z Back / -Z Forward) -> Blender (X Right, Y Forward, Z Up)."""
    return Vector((gx, -gz, gy))


def clear_scene_safely() -> None:
    """Safely clear all scene objects & orphan data-blocks without read_factory_settings()."""
    if bpy.context.mode != "OBJECT":
        try:
            bpy.ops.object.mode_set(mode="OBJECT")
        except Exception:
            pass
    for obj in list(bpy.data.objects):
        bpy.data.objects.remove(obj, do_unlink=True)
    for col in (
        bpy.data.meshes,
        bpy.data.materials,
        bpy.data.images,
        bpy.data.lights,
        bpy.data.cameras,
        bpy.data.curves,
        bpy.data.node_groups,
    ):
        for item in list(col):
            try:
                if item.users == 0:
                    col.remove(item)
            except Exception:
                pass


def uv_rect(px0: float, py0: float, px1: float, py1: float, size: float = 2048.0, inset: float = 3.0):
    """Convert top-down Pillow pixel rect to glTF/Blender (u0, v_bot, u1, v_top) with safe inset."""
    u0 = (px0 + inset) / size
    u1 = (px1 - inset) / size
    v_top = 1.0 - (py0 + inset) / size
    v_bot = 1.0 - (py1 - inset) / size
    return (u0, v_bot, u1, v_top)


def load_tex_image(filename: str, colorspace: str = "sRGB"):
    """Load an external texture from assets/world_vn/textures/ without packing."""
    path = os.path.join(TEX_DIR, filename)
    assert os.path.isfile(path), f"Missing texture: {path}"
    img = bpy.data.images.load(path, check_existing=True)
    img.name = filename
    try:
        img.colorspace_settings.name = colorspace
    except Exception:
        pass
    return img


def make_pbr_mat(
    name: str,
    albedo_file: str = None,
    normal_file: str = None,
    orm_file: str = None,
    emissive_file: str = None,
    base_color=(0.8, 0.8, 0.8, 1.0),
    metallic: float = 0.0,
    roughness: float = 0.72,
    emission_color=None,
    emission_strength: float = 0.0,
    normal_strength: float = 0.85,
    use_alpha: bool = False,
    double_sided: bool = False,
):
    """Create a glTF 2.0-ready Principled BSDF material referencing assets/world_vn/textures/*."""
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    bsdf.inputs["Base Color"].default_value = base_color
    bsdf.inputs["Metallic"].default_value = metallic
    bsdf.inputs["Roughness"].default_value = roughness

    if albedo_file:
        t_alb = nt.nodes.new("ShaderNodeTexImage")
        t_alb.image = load_tex_image(albedo_file, "sRGB")
        nt.links.new(t_alb.outputs["Color"], bsdf.inputs["Base Color"])
        if use_alpha:
            nt.links.new(t_alb.outputs["Alpha"], bsdf.inputs["Alpha"])

    if orm_file:
        t_orm = nt.nodes.new("ShaderNodeTexImage")
        t_orm.image = load_tex_image(orm_file, "Non-Color")
        sep = nt.nodes.new("ShaderNodeSeparateColor")
        nt.links.new(t_orm.outputs["Color"], sep.inputs["Color"])
        nt.links.new(sep.outputs["Green"], bsdf.inputs["Roughness"])
        nt.links.new(sep.outputs["Blue"], bsdf.inputs["Metallic"])

    if normal_file:
        t_nrm = nt.nodes.new("ShaderNodeTexImage")
        t_nrm.image = load_tex_image(normal_file, "Non-Color")
        nmap = nt.nodes.new("ShaderNodeNormalMap")
        nmap.inputs["Strength"].default_value = normal_strength
        nt.links.new(t_nrm.outputs["Color"], nmap.inputs["Color"])
        nt.links.new(nmap.outputs["Normal"], bsdf.inputs["Normal"])

    if emissive_file and emission_strength > 0.0:
        t_em = nt.nodes.new("ShaderNodeTexImage")
        t_em.image = load_tex_image(emissive_file, "sRGB")
        nt.links.new(t_em.outputs["Color"], bsdf.inputs["Emission Color"])
        bsdf.inputs["Emission Strength"].default_value = emission_strength
    elif emission_color is not None and emission_strength > 0.0:
        bsdf.inputs["Emission Color"].default_value = emission_color
        bsdf.inputs["Emission Strength"].default_value = emission_strength

    mat.use_backface_culling = not double_sided
    return mat


# ---------------------------------------------------------------------------
# BMesh Geometry & UV Builders (All Coordinates in Godot Metric Space)
# ---------------------------------------------------------------------------
def bm_add_quad_g(bm, p_bl, p_br, p_tr, p_tl, uv_box=(0.0, 0.0, 1.0, 1.0), mat_idx=0):
    """Create a quad from 4 Godot-space corners (BL, BR, TR, TL viewing front CCW)."""
    verts = [bm.verts.new(g2b(*p)) for p in (p_bl, p_br, p_tr, p_tl)]
    f = bm.faces.new(verts)
    f.material_index = mat_idx
    uv_layer = bm.loops.layers.uv.verify()
    u0, v0, u1, v1 = uv_box
    for lp, uv in zip(f.loops, ((u0, v0), (u1, v0), (u1, v1), (u0, v1))):
        lp[uv_layer].uv = uv
    return f


def bm_add_box_uv_g(
    bm,
    center_g,
    size_g,
    mat_idx=0,
    uv_front=(0.0, 0.0, 1.0, 1.0),
    uv_back=None,
    uv_left=None,
    uv_right=None,
    uv_top=None,
    uv_bottom=None,
    skip_bottom=False,
    skip_top=False,
):
    """Add an axis-aligned box in Godot space with exact per-face UV rects.
    Front = +Z, Back = -Z, Right = +X, Left = -X, Top = +Y, Bottom = -Y.
    """
    cx, cy, cz = center_g
    hx, hy, hz = size_g[0] * 0.5, size_g[1] * 0.5, size_g[2] * 0.5
    x0, x1 = cx - hx, cx + hx
    y0, y1 = cy - hy, cy + hy
    z0, z1 = cz - hz, cz + hz

    uv_back = uv_back or uv_front
    uv_left = uv_left or uv_front
    uv_right = uv_right or uv_left
    uv_top = uv_top or uv_front
    uv_bottom = uv_bottom or uv_top

    faces = []
    # Front (+Z): viewer at +Z sees left=x0, right=x1
    faces.append(bm_add_quad_g(bm, (x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1), uv_front, mat_idx))
    # Back (-Z): viewer at -Z sees left=x1, right=x0
    faces.append(bm_add_quad_g(bm, (x1, y0, z0), (x0, y0, z0), (x0, y1, z0), (x1, y1, z0), uv_back, mat_idx))
    # Right (+X): viewer at +X sees left=z1, right=z0
    faces.append(bm_add_quad_g(bm, (x1, y0, z1), (x1, y0, z0), (x1, y1, z0), (x1, y1, z1), uv_right, mat_idx))
    # Left (-X): viewer at -X sees left=z0, right=z1
    faces.append(bm_add_quad_g(bm, (x0, y0, z0), (x0, y0, z1), (x0, y1, z1), (x0, y1, z0), uv_left, mat_idx))
    if not skip_top:
        faces.append(bm_add_quad_g(bm, (x0, y1, z1), (x1, y1, z1), (x1, y1, z0), (x0, y1, z0), uv_top, mat_idx))
    if not skip_bottom:
        faces.append(bm_add_quad_g(bm, (x0, y0, z0), (x1, y0, z0), (x1, y0, z1), (x0, y0, z1), uv_bottom, mat_idx))
    return faces


def bm_add_prism_g(bm, pts_xz, y0, y1, uv_side=(0.0, 0.0, 1.0, 1.0), uv_cap=None, mat_idx=0, cap_bottom=False):
    """Extrude a CCW polygon in Godot (x, z) from y0 to y1 (outward normals)."""
    uv_cap = uv_cap or uv_side
    n = len(pts_xz)
    faces = []
    for i in range(n):
        j = (i + 1) % n
        x0, z0 = pts_xz[i]
        x1, z1 = pts_xz[j]
        faces.append(bm_add_quad_g(bm, (x0, y0, z0), (x1, y0, z1), (x1, y1, z1), (x0, y1, z0), uv_side, mat_idx))
    # Top cap (+Y)
    uv_layer = bm.loops.layers.uv.verify()
    u0, v0, u1, v1 = uv_cap
    top_v = [bm.verts.new(g2b(x, y1, z)) for (x, z) in pts_xz]
    ft = bm.faces.new(top_v)
    ft.material_index = mat_idx
    for lp in ft.loops:
        lp[uv_layer].uv = (0.5 * (u0 + u1), 0.5 * (v0 + v1))
    faces.append(ft)
    if cap_bottom:
        bot_v = [bm.verts.new(g2b(x, y0, z)) for (x, z) in reversed(pts_xz)]
        fb = bm.faces.new(bot_v)
        fb.material_index = mat_idx
        for lp in fb.loops:
            lp[uv_layer].uv = (0.5 * (u0 + u1), 0.5 * (v0 + v1))
        faces.append(fb)
    return faces


def bm_add_cyl_uv_g(
    bm,
    center_g,
    r1: float,
    r2: float,
    depth: float,
    axis_g: str = "Y",
    segs: int = 12,
    mat_idx: int = 0,
    uv_box=(0.0, 0.0, 1.0, 1.0),
    cap_ends: bool = True,
):
    """Create a cylinder/frustum in Godot space with UV mapped cleanly inside uv_box."""
    if axis_g == "Y":
        rot = Matrix.Identity(4)
    elif axis_g == "X":
        rot = Matrix.Rotation(math.radians(90.0), 4, "Y")
    else:
        rot = Matrix.Rotation(math.radians(90.0), 4, "X")
    mat_t = Matrix.Translation(g2b(*center_g)) @ rot
    ret = bmesh.ops.create_cone(
        bm,
        cap_ends=cap_ends,
        cap_tris=False,
        segments=segs,
        radius1=r1,
        radius2=r2,
        depth=depth,
        matrix=mat_t,
    )
    verts = ret["verts"]
    faces = list({f for v in verts for f in v.link_faces})
    uv_layer = bm.loops.layers.uv.verify()
    u0, v0, u1, v1 = uv_box
    um = 0.5 * (u0 + u1)
    vm = 0.5 * (v0 + v1)
    # Project cylinder UVs locally
    inv_t = mat_t.inverted()
    for f in faces:
        f.material_index = mat_idx
        for lp in f.loops:
            local = inv_t @ lp.vert.co
            ang = (math.atan2(local.y, local.x) / (2.0 * math.pi)) % 1.0
            hfrac = max(0.0, min(1.0, (local.z + depth * 0.5) / max(depth, 1e-5)))
            lp[uv_layer].uv = (u0 + (u1 - u0) * ang, v0 + (v1 - v0) * hfrac)
    return faces


def bm_add_tube_uv_g(bm, pts_g, radii, segs=10, mat_idx=0, uv_box=(0.0, 0.0, 1.0, 1.0), cap=True):
    """Sweep a circular tube along Godot-space polyline with exact uv_box mapping."""
    pts_b = [g2b(*p) for p in pts_g]
    rings = []
    for i, p in enumerate(pts_b):
        r = radii[i] if isinstance(radii, (list, tuple)) else radii
        if i == 0:
            tan = (pts_b[1] - pts_b[0]).normalized()
        elif i == len(pts_b) - 1:
            tan = (pts_b[-1] - pts_b[-2]).normalized()
        else:
            tan = ((pts_b[i + 1] - pts_b[i]).normalized() + (pts_b[i] - pts_b[i - 1]).normalized()).normalized()
        up = Vector((0.0, 0.0, 1.0)) if abs(tan.z) < 0.92 else Vector((1.0, 0.0, 0.0))
        side = tan.cross(up).normalized()
        up2 = side.cross(tan).normalized()
        ring = [
            bm.verts.new(
                p + (side * math.cos(2.0 * math.pi * s / segs) + up2 * math.sin(2.0 * math.pi * s / segs)) * r
            )
            for s in range(segs)
        ]
        rings.append(ring)

    u0, v0, u1, v1 = uv_box
    uv_layer = bm.loops.layers.uv.verify()
    faces = []
    n_seg_len = max(1, len(rings) - 1)
    for i in range(len(rings) - 1):
        r0, r1 = rings[i], rings[i + 1]
        tv0 = v0 + (v1 - v0) * (i / n_seg_len)
        tv1 = v0 + (v1 - v0) * ((i + 1) / n_seg_len)
        for s in range(segs):
            sn = (s + 1) % segs
            tu0 = u0 + (u1 - u0) * (s / segs)
            tu1 = u0 + (u1 - u0) * ((s + 1) / segs)
            f = bm.faces.new((r0[s], r0[sn], r1[sn], r1[s]))
            f.material_index = mat_idx
            for lp, uv in zip(f.loops, ((tu0, tv0), (tu1, tv0), (tu1, tv1), (tu0, tv1))):
                lp[uv_layer].uv = uv
            faces.append(f)
    if cap and len(rings) >= 2:
        um, vm = 0.5 * (u0 + u1), 0.5 * (v0 + v1)
        for ring, rev in ((rings[0], True), (rings[-1], False)):
            f = bm.faces.new(list(reversed(ring)) if rev else ring)
            f.material_index = mat_idx
            for lp in f.loops:
                lp[uv_layer].uv = (um, vm)
            faces.append(f)
    return faces


def bm_add_beam_g(bm, p0_g, p1_g, thickness: float, mat_idx: int = 0, uv_box=(0.0, 0.0, 1.0, 1.0)):
    """Create a 4-sided rectangular steel strut/beam between two Godot points."""
    a = g2b(*p0_g)
    b = g2b(*p1_g)
    vec = b - a
    length = vec.length
    if length < 1e-5:
        return []
    tan = vec / length
    up = Vector((0.0, 0.0, 1.0)) if abs(tan.z) < 0.92 else Vector((1.0, 0.0, 0.0))
    side = tan.cross(up).normalized() * (thickness * 0.5)
    up2 = side.normalized().cross(tan).normalized() * (thickness * 0.5)
    r0 = [bm.verts.new(a - side - up2), bm.verts.new(a + side - up2), bm.verts.new(a + side + up2), bm.verts.new(a - side + up2)]
    r1 = [bm.verts.new(b - side - up2), bm.verts.new(b + side - up2), bm.verts.new(b + side + up2), bm.verts.new(b - side + up2)]
    u0, v0, u1, v1 = uv_box
    uv_layer = bm.loops.layers.uv.verify()
    faces = []
    for s in range(4):
        sn = (s + 1) % 4
        f = bm.faces.new((r0[s], r0[sn], r1[sn], r1[s]))
        f.material_index = mat_idx
        for lp, uv in zip(f.loops, ((u0, v0), (u1, v0), (u1, v1), (u0, v1))):
            lp[uv_layer].uv = uv
        faces.append(f)
    for ring, rev in ((r0, True), (r1, False)):
        f = bm.faces.new(list(reversed(ring)) if rev else ring)
        f.material_index = mat_idx
        for lp in f.loops:
            lp[uv_layer].uv = (0.5 * (u0 + u1), 0.5 * (v0 + v1))
        faces.append(f)
    return faces


# ---------------------------------------------------------------------------
# Export & External-URI GLB Packaging (Zero Duplicate Textures!)
# ---------------------------------------------------------------------------
def export_world_glb(
    obj_name: str,
    bm,
    mats: list,
    out_glb_path: str,
    smooth: bool = False,
    recalc_normals: bool = False,
    orm_mat_map: dict = None,
    foliage_mask_mats: dict = None,
    external_textures: bool = True,
) -> dict:
    """Finalize BMesh -> Blender Object -> GLB with optional shared external ../textures/ URIs.

    orm_mat_map: { mat_name: orm_filename } to wire glTF occlusionTexture cleanly.
    foliage_mask_mats: { mat_name: alpha_cutoff } to strictly enforce alphaMode='MASK' & doubleSided=true.
    """
    if recalc_normals:
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    # Triangulate any n-gons (cylinder caps) so glTF MikkTSpace tangents compute cleanly with 0 warnings
    ngons = [f for f in bm.faces if len(f.verts) > 4]
    if ngons:
        bmesh.ops.triangulate(bm, faces=ngons)
    bm.loops.layers.uv.verify()

    mesh = bpy.data.meshes.new(obj_name)
    bm.to_mesh(mesh)
    bm.free()
    mesh.polygons.foreach_set("use_smooth", [smooth] * len(mesh.polygons))
    mesh.update()
    for m in mats:
        mesh.materials.append(m)

    obj = bpy.data.objects.new(obj_name, mesh)
    bpy.context.collection.objects.link(obj)
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj

    obj.data.calc_loop_triangles()
    tris = len(obj.data.loop_triangles)

    # Compute exact Godot-space AABB from vertices (Blender X,Y,Z -> Godot X, Z, -Y)
    xs = [v.co.x for v in mesh.vertices]
    ys = [v.co.z for v in mesh.vertices]
    zs = [-v.co.y for v in mesh.vertices]
    aabb = {
        "x": (round(min(xs), 3), round(max(xs), 3)),
        "y": (round(min(ys), 3), round(max(ys), 3)),
        "z": (round(min(zs), 3), round(max(zs), 3)),
    }

    tmp_dir = tempfile.mkdtemp(prefix="bsvn_wvn_")
    try:
        tmp_gltf = os.path.join(tmp_dir, "out.gltf")
        bpy.ops.export_scene.gltf(
            filepath=tmp_gltf,
            export_format="GLTF_SEPARATE",
            use_selection=True,
            export_yup=True,
            export_apply=True,
            export_texcoords=True,
            export_normals=True,
            export_tangents=True,
            export_materials="EXPORT",
            export_image_format="AUTO",
            export_lights=False,
            export_cameras=False,
        )
        with open(tmp_gltf, "r", encoding="utf-8") as f:
            gltf = json.load(f)
        bin_path = os.path.join(tmp_dir, gltf["buffers"][0]["uri"])
        with open(bin_path, "rb") as f:
            bin_data = f.read()

        # Re-point images strictly to external ../textures/<exact_file> in assets/world_vn/textures/
        if external_textures and "images" in gltf:
            rel_tex_dir = os.path.relpath(TEX_DIR, os.path.dirname(out_glb_path)).replace("\\", "/")
            tex_files_lower = {fn.lower(): fn for fn in os.listdir(TEX_DIR)}
            for img_entry in gltf["images"]:
                raw_uri = os.path.basename(img_entry.get("uri", ""))
                raw_name = img_entry.get("name", "")
                matched = None
                for cand in (raw_uri, raw_name, raw_name + ".jpg", raw_name + ".png"):
                    base = os.path.basename(cand)
                    if base.lower() in tex_files_lower:
                        matched = tex_files_lower[base.lower()]
                        break
                    # Handle Blender suffix like ".001"
                    stem_no_num = base.rsplit(".", 1)[0] if "." in base else base
                    for ext in (".jpg", ".png"):
                        if (stem_no_num + ext).lower() in tex_files_lower:
                            matched = tex_files_lower[(stem_no_num + ext).lower()]
                            break
                    if matched:
                        break
                assert matched is not None, f"Could not map exported image {img_entry} to {TEX_DIR}"
                img_entry["uri"] = f"{rel_tex_dir}/{matched}"
                img_entry["name"] = os.path.splitext(matched)[0]
                img_entry.pop("bufferView", None)
                img_entry.pop("mimeType", None)

        # Wire occlusionTexture on ORM materials
        if orm_mat_map:
            for mat in gltf.get("materials", []):
                mname = mat.get("name", "")
                if mname in orm_mat_map:
                    pbr = mat.get("pbrMetallicRoughness", {})
                    mr_tex = pbr.get("metallicRoughnessTexture")
                    if mr_tex is not None and "occlusionTexture" not in mat:
                        mat["occlusionTexture"] = {"index": mr_tex["index"], "strength": 0.85}

        # Enforce foliage alphaMode="MASK", doubleSided=true (NEVER BLEND!)
        if foliage_mask_mats:
            patched = 0
            for mat in gltf.get("materials", []):
                mname = mat.get("name", "")
                if mname in foliage_mask_mats:
                    mat["alphaMode"] = "MASK"
                    mat["alphaCutoff"] = float(foliage_mask_mats[mname])
                    mat["doubleSided"] = True
                    patched += 1
            assert patched == len(foliage_mask_mats), (
                f"Expected {len(foliage_mask_mats)} foliage mask mats in {out_glb_path}, patched {patched}"
            )

        # Pack into valid 4-byte aligned binary GLB (geometry in BIN chunk, textures via external URI!)
        del gltf["buffers"][0]["uri"]
        gltf["buffers"][0]["byteLength"] = len(bin_data)
        json_bytes = json.dumps(gltf, separators=(",", ":")).encode("utf-8")
        j_pad = (4 - (len(json_bytes) % 4)) % 4
        json_bytes += b" " * j_pad
        b_pad = (4 - (len(bin_data) % 4)) % 4
        bin_padded = bin_data + (b"\x00" * b_pad)

        total_len = 12 + 8 + len(json_bytes) + 8 + len(bin_padded)
        os.makedirs(os.path.dirname(out_glb_path), exist_ok=True)
        with open(out_glb_path, "wb") as f:
            f.write(struct.pack("<4sII", b"glTF", 2, total_len))
            f.write(struct.pack("<I4s", len(json_bytes), b"JSON"))
            f.write(json_bytes)
            f.write(struct.pack("<I4s", len(bin_padded), b"BIN\x00"))
            f.write(bin_padded)
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)

    fsize = os.path.getsize(out_glb_path)
    print(
        f"[GLB] {os.path.basename(out_glb_path):34s} | tris={tris:5d} | {fsize/1024:6.1f} KB | "
        f"X={aabb['x']} Y={aabb['y']} Z={aabb['z']}"
    )
    return {"path": out_glb_path, "tris": tris, "bytes": fsize, "aabb": aabb}
