#!/usr/bin/env python3
"""Stage 16 (v0.2.17 — seg_03_ql20_langa Km 02: Cau La Nga & Lang Be Ho Tri An)
Blender 5.3 Asset Kit Builder (+6 GLBs, binds +2 Stage-B 512x512 regional PBRs).

Authority: ADR-0008 Rev 6.1-6.4 & ADR-0006 (100% original IP, 0 real brands, 0 political/religious symbols).
Runs headless in Blender 5.3 CLI:
  "C:\\Program Files\\Blender Foundation\\Blender 5.3\\blender.exe" --background --python ^
      tools/blender/world_vn/build_seg03_km02_langa_kit.py

Deliverables (6 Stage-16 GLBs, external ../textures/ URIs on architectural kits, dedicated marine PBR on boat):
  1. assets/world_vn/heroes/hero_langa_floating_raft_house.glb       (1,400 - 2,400 tris, 14m x 10m, Y=0 waterline)
  2. assets/world_vn/modular/kit_vn_langa_raft_cluster_3u.glb        (1,200 - 2,200 tris, ~26m x 18m, Y=0 waterline)
  3. assets/world_vn/heroes/hero_langa_fishing_boat.glb              (1,300 - 2,400 tris, [REV64_VEHICLE_QUALITY], -Z fwd)
  4. assets/world_vn/modular/kit_vn_langa_old_bridge_span.glb        (1,000 - 1,800 tris, 34.5m x 7.8m, Y=0 deck, piers -14m)
  5. assets/world_vn/heroes/hero_langa_bridge_portal.glb             (900 - 1,600 tris, clear_W>=15.0m, clear_H>=6.40m)
  6. assets/world_vn/heroes/hero_langa_viewpoint_rest_pavilion.glb   (1,600 - 2,600 tris, 16m x 11m x 5.4m, Y=0 ground)

Plus 1920x1080 Cycles QA studio contact sheet at:
  _staging/world_vn_qa/seg03_km02_langa_kit_qa.png

NEVER calls bpy.ops.wm.read_factory_settings(); always uses toe3_kit_utils.clear_blender_scene().
"""

import json
import math
import os
import shutil
import struct
import sys
import tempfile

import bmesh
import bpy
import numpy as np
from mathutils import Euler, Matrix, Vector

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
if SCRIPT_DIR not in sys.path:
    sys.path.insert(0, SCRIPT_DIR)

import toe3_kit_utils as tku

HEROES_DIR = os.path.join(tku.WORLD_VN_DIR, "heroes")
MODULAR_DIR = tku.MODULAR_DIR
FOLIAGE_DIR = tku.FOLIAGE_DIR
QA_SHEET_PATH = os.path.join(tku.QA_DIR, "seg03_km02_langa_kit_qa.png")

os.makedirs(HEROES_DIR, exist_ok=True)
os.makedirs(MODULAR_DIR, exist_ok=True)
os.makedirs(tku.QA_DIR, exist_ok=True)


# ===========================================================================
# VERIFIED UV REGIONS (Blender UV Space: v=0 bottom, v=1 top)
# ===========================================================================
# 1. Stage B Regional PBR: vn_langa_raft_pbr_albedo.jpg (512x512) + vn_langa_raft_pbr_normal.png (512x512)
UV_RAFT_WOOD_DECK    = (0.02, 0.52, 0.48, 0.98)   # Top-Left: weathered brown timber raft deck planks
UV_RAFT_WOOD_BEAM    = (0.04, 0.58, 0.46, 0.72)   # Timber beam strip from TL planks
UV_RAFT_BLUE_DRUM    = (0.52, 0.52, 0.98, 0.98)   # Top-Right: muted industrial HDPE blue ribbed drum barrels
UV_RAFT_RUSTY_TIN    = (0.02, 0.02, 0.48, 0.48)   # Bottom-Left: weathered rusty corrugated tin roof/siding
UV_RAFT_GALV_TIN     = (0.52, 0.02, 0.98, 0.48)   # Bottom-Right: galvanized silver-grey corrugated iron

# 2. Core PBRs (70-80% TOE3 Reuse — +0 extra VRAM!)
# vn_km04_bridge_river_albedo.jpg (1024x1024) + normal + orm
UV_BR_MOSS_CONC      = (0.015, 0.515, 0.485, 0.985)  # TL: weathered concrete w/ subtle lower riverbank moss
UV_BR_CLEAN_CONC     = (0.015, 0.650, 0.485, 0.985)  # TL upper: clean weathered bridge concrete
UV_BR_PLAZA_STONE    = (0.515, 0.515, 0.985, 0.985)  # TR: radial concrete plaza paving tiles
UV_BR_DARK_STEEL     = (0.515, 0.265, 0.985, 0.485)  # Mid-Right: weathered dark riveted bridge steel
UV_BR_OLIVE_CONC     = (0.015, 0.025, 0.485, 0.230)  # BL: warm weathered ochre/tan concrete

# vn_materials_roof_albedo.jpg (1024x1024) + normal + orm
UV_ROOF_PLASTER      = (0.015, 0.515, 0.485, 0.985)
UV_ROOF_CLAY_TILE    = (0.515, 0.515, 0.985, 0.985)  # TR: authentic VN terracotta clay roof tiles
UV_ROOF_OLIVE_CONC   = (0.515, 0.265, 0.985, 0.485)  # BR-top: olive-tan weathered concrete (Cau La Nga cu!)
UV_ROOF_DARK_STEEL   = (0.520, 0.020, 0.980, 0.230)  # BR-bot: dark painted structural steel
UV_ROOF_ZINC_CORR    = (0.264, 0.014, 0.486, 0.486)

# vn_rev63_street_chaos_albedo.jpg (1024x1024) + normal (512x512)
UV_SC_STUCCO_OCHRE   = (0.012, 0.262, 0.238, 0.488)
UV_SC_STUCCO_SAGE    = (0.262, 0.262, 0.488, 0.488)
UV_SC_TILE_DADO      = (0.762, 0.262, 0.988, 0.488)
UV_SC_SIGN_TEAL      = (0.012, 0.132, 0.238, 0.238)
UV_SC_CLAY_POT       = (0.262, 0.012, 0.365, 0.238)
UV_SC_CONE_ORANGE    = (0.762, 0.132, 0.988, 0.238)
UV_SC_SHUTTER        = (0.012, 0.512, 0.238, 0.738)

# vn_bonnuoc_qcvn_signs_albedo.jpg (bottom-right riveted galvanized steel ONLY — 0 text!)
UV_QCVN_GALV_STEEL   = (0.520, 0.020, 0.980, 0.480)

TEX_URI_MAP_S16 = {
    "vn_langa_raft_pbr_albedo.jpg":       "../textures/vn_langa_raft_pbr_albedo.jpg",
    "vn_langa_raft_pbr_normal.png":       "../textures/vn_langa_raft_pbr_normal.png",
    "vn_km04_bridge_river_albedo.jpg":    "../textures/vn_km04_bridge_river_albedo.jpg",
    "vn_km04_bridge_river_normal.png":    "../textures/vn_km04_bridge_river_normal.png",
    "vn_km04_bridge_river_orm.png":       "../textures/vn_km04_bridge_river_orm.png",
    "vn_materials_roof_albedo.jpg":       "../textures/vn_materials_roof_albedo.jpg",
    "vn_materials_roof_normal.png":       "../textures/vn_materials_roof_normal.png",
    "vn_materials_roof_orm.png":          "../textures/vn_materials_roof_orm.png",
    "vn_rev63_street_chaos_albedo.jpg":   "../textures/vn_rev63_street_chaos_albedo.jpg",
    "vn_rev63_street_chaos_normal.png":   "../textures/vn_rev63_street_chaos_normal.png",
    "vn_bonnuoc_qcvn_signs_albedo.jpg":   "../textures/vn_bonnuoc_qcvn_signs_albedo.jpg",
}


# ===========================================================================
# SHARED BMESH, MATERIAL & POST-EXPORT CALIBRATION HELPERS (ADR-0008 REV 6.4)
# ===========================================================================

def make_untextured_mat(name: str, rgb_lin, roughness: float = 0.72, metallic: float = 0.0, allow_glossy: bool = False):
    """Create a Rev 6.2/6.4 compliant untextured PBR material (max linear <= 0.68)."""
    existing = bpy.data.materials.get(name)
    if existing is not None:
        return existing
    mat = bpy.data.materials.new(name=name)
    if mat.node_tree is None:
        mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    r, g, b = [min(0.68, max(0.0, float(c))) for c in rgb_lin[:3]]
    bsdf.inputs["Base Color"].default_value = (r, g, b, 1.0)
    rf = float(roughness) if allow_glossy else max(0.45, float(roughness))
    bsdf.inputs["Roughness"].default_value = rf
    bsdf.inputs["Metallic"].default_value = float(metallic)
    mat.use_backface_culling = True
    return mat


def add_quad_g(bm, p_bl, p_br, p_tr, p_tl, uv_box, mat_idx: int = 0):
    verts = [bm.verts.new(tku.g2b(*p)) for p in (p_bl, p_br, p_tr, p_tl)]
    f = bm.faces.new(verts)
    f.material_index = mat_idx
    uv_layer = bm.loops.layers.uv.verify()
    u0, v0, u1, v1 = uv_box
    for lp, uv in zip(f.loops, ((u0, v0), (u1, v0), (u1, v1), (u0, v1))):
        lp[uv_layer].uv = uv
    return f


def add_tri_g(bm, p0, p1, p2, uv_box, mat_idx: int = 0):
    verts = [bm.verts.new(tku.g2b(*p)) for p in (p0, p1, p2)]
    f = bm.faces.new(verts)
    f.material_index = mat_idx
    uv_layer = bm.loops.layers.uv.verify()
    u0, v0, u1, v1 = uv_box
    um = 0.5 * (u0 + u1)
    for lp, uv in zip(f.loops, ((u0, v0), (u1, v0), (um, v1))):
        lp[uv_layer].uv = uv
    return f


def add_box_g(
    bm,
    center_g,
    size_g,
    uv_front,
    mat_idx: int = 0,
    uv_back=None,
    uv_side=None,
    uv_top=None,
    uv_bottom=None,
    skip_front: bool = False,
    skip_back: bool = False,
    skip_left: bool = False,
    skip_right: bool = False,
    skip_top: bool = False,
    skip_bottom: bool = False,
):
    cx, cy, cz = center_g
    hx, hy, hz = size_g[0] * 0.5, size_g[1] * 0.5, size_g[2] * 0.5
    x0, x1 = cx - hx, cx + hx
    y0, y1 = cy - hy, cy + hy
    z0, z1 = cz - hz, cz + hz
    uv_back = uv_back or uv_front
    uv_side = uv_side or uv_front
    uv_top = uv_top or uv_side
    uv_bottom = uv_bottom or uv_top
    if not skip_front:
        add_quad_g(bm, (x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1), uv_front, mat_idx)
    if not skip_back:
        add_quad_g(bm, (x1, y0, z0), (x0, y0, z0), (x0, y1, z0), (x1, y1, z0), uv_back, mat_idx)
    if not skip_right:
        add_quad_g(bm, (x1, y0, z1), (x1, y0, z0), (x1, y1, z0), (x1, y1, z1), uv_side, mat_idx)
    if not skip_left:
        add_quad_g(bm, (x0, y0, z0), (x0, y0, z1), (x0, y1, z1), (x0, y1, z0), uv_side, mat_idx)
    if not skip_top:
        add_quad_g(bm, (x0, y1, z1), (x1, y1, z1), (x1, y1, z0), (x0, y1, z0), uv_top, mat_idx)
    if not skip_bottom:
        add_quad_g(bm, (x0, y0, z0), (x1, y0, z0), (x1, y0, z1), (x0, y0, z1), uv_bottom, mat_idx)


def add_tiled_box_x(bm, center_g, size_g, n_bays_x: int, uv_front, mat_idx: int = 0, uv_back=None, uv_side=None, uv_top=None, skip_bottom: bool = True):
    cx, cy, cz = center_g
    w, h, d = size_g
    nb = max(1, int(n_bays_x))
    bw = w / float(nb)
    x0 = cx - w * 0.5
    for bi in range(nb):
        add_box_g(
            bm, (x0 + (bi + 0.5) * bw, cy, cz), (bw, h, d),
            uv_front, mat_idx=mat_idx,
            uv_back=uv_back or uv_front, uv_side=uv_side or uv_front, uv_top=uv_top or uv_front,
            skip_left=(bi > 0), skip_right=(bi < nb - 1), skip_bottom=skip_bottom,
        )


def add_tiled_box_z(bm, center_g, size_g, n_bays_z: int, uv_side, mat_idx: int = 0, uv_top=None, uv_end=None, skip_bottom: bool = False):
    cx, cy, cz = center_g
    w, h, d = size_g
    nb = max(1, int(n_bays_z))
    bd = d / float(nb)
    z0 = cz - d * 0.5
    for bi in range(nb):
        add_box_g(
            bm, (cx, cy, z0 + (bi + 0.5) * bd), (w, h, bd),
            uv_front=uv_end or uv_side, mat_idx=mat_idx,
            uv_back=uv_end or uv_side, uv_side=uv_side, uv_top=uv_top or uv_side,
            skip_back=(bi > 0), skip_front=(bi < nb - 1), skip_bottom=skip_bottom,
        )


def add_cyl_g(
    bm, center_g, r_bot: float, r_top: float, height: float,
    axis_g: str = "Y", segs: int = 8, mat_idx: int = 0, uv_box=UV_RAFT_BLUE_DRUM,
    cap_bot: bool = True, cap_top: bool = True,
):
    cx, cy, cz = center_g
    hh = height * 0.5
    ring0, ring1 = [], []
    for k in range(segs):
        a = 2.0 * math.pi * k / float(segs)
        ca, sa = math.cos(a), math.sin(a)
        if axis_g == "Y":
            p0 = (cx + r_bot * ca, cy - hh, cz - r_bot * sa)
            p1 = (cx + r_top * ca, cy + hh, cz - r_top * sa)
        elif axis_g == "X":
            p0 = (cx - hh, cy + r_bot * ca, cz + r_bot * sa)
            p1 = (cx + hh, cy + r_top * ca, cz + r_top * sa)
        else:
            p0 = (cx + r_bot * ca, cy + r_bot * sa, cz - hh)
            p1 = (cx + r_top * ca, cy + r_top * sa, cz + hh)
        ring0.append(bm.verts.new(tku.g2b(*p0)))
        ring1.append(bm.verts.new(tku.g2b(*p1)))
    u0, v0, u1, v1 = uv_box
    uv_layer = bm.loops.layers.uv.verify()
    for k in range(segs):
        kn = (k + 1) % segs
        tu0 = u0 + (u1 - u0) * (k / float(segs))
        tu1 = u0 + (u1 - u0) * ((k + 1) / float(segs))
        f = bm.faces.new((ring0[k], ring0[kn], ring1[kn], ring1[k]))
        f.material_index = mat_idx
        for lp, uv in zip(f.loops, ((tu0, v0), (tu1, v0), (tu1, v1), (tu0, v1))):
            lp[uv_layer].uv = uv
    um, vm = 0.5 * (u0 + u1), 0.5 * (v0 + v1)
    if cap_bot and r_bot > 1e-4:
        f = bm.faces.new(list(reversed(ring0)))
        f.material_index = mat_idx
        for lp in f.loops:
            lp[uv_layer].uv = (um, vm)
    if cap_top and r_top > 1e-4:
        f = bm.faces.new(ring1)
        f.material_index = mat_idx
        for lp in f.loops:
            lp[uv_layer].uv = (um, vm)


def add_strut_g(bm, p0_g, p1_g, radius: float, segs: int, uv_box, mat_idx: int = 0, cap_ends: bool = False):
    a = tku.g2b(*p0_g)
    b = tku.g2b(*p1_g)
    d = b - a
    if d.length < 1e-5:
        return
    tan = d.normalized()
    up = Vector((0.0, 0.0, 1.0)) if abs(tan.z) < 0.92 else Vector((1.0, 0.0, 0.0))
    s1 = tan.cross(up).normalized()
    s2 = s1.cross(tan).normalized()
    r0, r1 = [], []
    for k in range(segs):
        ang = 2.0 * math.pi * k / float(segs)
        off = (s1 * math.cos(ang) + s2 * math.sin(ang)) * radius
        r0.append(bm.verts.new(a + off))
        r1.append(bm.verts.new(b + off))
    u0, v0, u1, v1 = uv_box
    uv_layer = bm.loops.layers.uv.verify()
    for k in range(segs):
        kn = (k + 1) % segs
        f = bm.faces.new((r0[k], r0[kn], r1[kn], r1[k]))
        f.material_index = mat_idx
        for lp, uv in zip(f.loops, ((u0, v0), (u1, v0), (u1, v1), (u0, v1))):
            lp[uv_layer].uv = uv
    if cap_ends:
        um, vm = 0.5 * (u0 + u1), 0.5 * (v0 + v1)
        for ring in (list(reversed(r0)), r1):
            fc = bm.faces.new(ring)
            fc.material_index = mat_idx
            for lp in fc.loops:
                lp[uv_layer].uv = (um, vm)


def add_sloped_roof_z(bm, x0, x1, y_front, z_front, y_back, z_back, thick, uv_top, uv_bot, uv_edge, mat_idx: int = 0, n_bays_x: int = 1):
    t = float(thick)
    nb = max(1, int(n_bays_x))
    bw = (x1 - x0) / float(nb)
    for bi in range(nb):
        bx0 = x0 + bi * bw
        bx1 = bx0 + bw
        add_quad_g(bm, (bx0, y_front, z_front), (bx1, y_front, z_front), (bx1, y_back, z_back), (bx0, y_back, z_back), uv_top, mat_idx)
        add_quad_g(bm, (bx0, y_back - t, z_back), (bx1, y_back - t, z_back), (bx1, y_front - t, z_front), (bx0, y_front - t, z_front), uv_bot, mat_idx)
        add_quad_g(bm, (bx0, y_front - t, z_front), (bx1, y_front - t, z_front), (bx1, y_front, z_front), (bx0, y_front, z_front), uv_edge, mat_idx)
        add_quad_g(bm, (bx1, y_back - t, z_back), (bx0, y_back - t, z_back), (bx0, y_back, z_back), (bx1, y_back, z_back), uv_edge, mat_idx)
    add_quad_g(bm, (x0, y_back - t, z_back), (x0, y_front - t, z_front), (x0, y_front, z_front), (x0, y_back, z_back), uv_edge, mat_idx)
    add_quad_g(bm, (x1, y_front - t, z_front), (x1, y_back - t, z_back), (x1, y_back, z_back), (x1, y_front, z_front), uv_edge, mat_idx)


def bm_to_object(name: str, bm, mats: list, smooth: bool = False, vcol=(1.0, 1.0, 1.0, 1.0)):
    ngons = [f for f in bm.faces if len(f.verts) > 4]
    if ngons:
        bmesh.ops.triangulate(bm, faces=ngons)
    bm.loops.layers.uv.verify()
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    mesh.polygons.foreach_set("use_smooth", [smooth] * len(mesh.polygons))
    mesh.update()
    for m in mats:
        mesh.materials.append(m)
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    tku.set_vertex_color(obj, rgba=vcol, layer_name="Color")
    return obj


def patch_glb_materials(glb_path: str, mat_patches: dict) -> None:
    """Enforce exact ADR-0008 Rev 6.2 & Rev 6.4 binary glTF material parameters post-export."""
    with open(glb_path, "rb") as f:
        data = f.read()
    magic, version, _length = struct.unpack_from("<4sII", data, 0)
    assert magic == b"glTF" and version == 2, f"Invalid GLB header in {glb_path}"
    json_len, json_type = struct.unpack_from("<I4s", data, 12)
    assert json_type == b"JSON"
    gltf = json.loads(data[20:20 + json_len].decode("utf-8"))
    bin_off = 20 + json_len
    bin_len, bin_type = struct.unpack_from("<I4s", data, bin_off)
    assert bin_type == b"BIN\x00"
    bin_data = data[bin_off + 8:bin_off + 8 + bin_len]

    patched = 0
    for mat in gltf.get("materials", []):
        mname = mat.get("name", "")
        if mname not in mat_patches:
            continue
        spec = mat_patches[mname]
        pbr = mat.setdefault("pbrMetallicRoughness", {})
        if "baseColorFactor" in spec:
            pbr["baseColorFactor"] = [round(float(c), 4) for c in spec["baseColorFactor"]]
        if "roughnessFactor" in spec and "metallicRoughnessTexture" not in pbr:
            pbr["roughnessFactor"] = round(float(spec["roughnessFactor"]), 4)
        if "metallicFactor" in spec and "metallicRoughnessTexture" not in pbr:
            pbr["metallicFactor"] = round(float(spec["metallicFactor"]), 4)
        if "normalScale" in spec and "normalTexture" in mat:
            mat["normalTexture"]["scale"] = round(float(spec["normalScale"]), 4)
        patched += 1
    assert patched == len(mat_patches), (
        f"Expected to patch {len(mat_patches)} mats in {os.path.basename(glb_path)}, patched {patched}"
    )

    json_bytes = json.dumps(gltf, separators=(",", ":")).encode("utf-8")
    json_bytes += b" " * ((4 - (len(json_bytes) % 4)) % 4)
    bin_padded = bin_data + (b"\x00" * ((4 - (len(bin_data) % 4)) % 4))
    total_len = 12 + 8 + len(json_bytes) + 8 + len(bin_padded)
    with open(glb_path, "wb") as f:
        f.write(struct.pack("<4sII", b"glTF", 2, total_len))
        f.write(struct.pack("<I4s", len(json_bytes), b"JSON"))
        f.write(json_bytes)
        f.write(struct.pack("<I4s", len(bin_padded), b"BIN\x00"))
        f.write(bin_padded)


# ===========================================================================
# 1. hero_langa_floating_raft_house.glb (14m x 10m, Y=0 waterline, 1,400-2,400 tris)
# ===========================================================================
def build_01_hero_langa_floating_raft_house() -> dict:
    tku.clear_blender_scene()

    m_raft = tku.make_external_pbr_mat(
        "mat_langa_raft_pbr",
        albedo_path="vn_langa_raft_pbr_albedo.jpg",
        normal_path="vn_langa_raft_pbr_normal.png",
        roughness=0.78,
        metallic=0.05,
        normal_strength=0.40,
    )
    m_net = make_untextured_mat("mat_langa_fish_net_dark", (0.045, 0.060, 0.058), roughness=0.90, metallic=0.0)
    m_buoy = make_untextured_mat("mat_langa_buoy_orange", (0.58, 0.14, 0.05), roughness=0.58, metallic=0.0)
    m_glass = tku.make_reflective_glass_mat(
        "mat_langa_raft_reflective_glass",
        tint=(0.08, 0.15, 0.19, 1.0),
        roughness=0.09,
        metallic=0.18,
    )
    mats = [m_raft, m_net, m_buoy, m_glass]
    M_RAFT, M_NET, M_BUOY, M_GLASS = 0, 1, 2, 3

    bm = bmesh.new()

    # Exact footprint: W = 14.0m (X: -7.0..+7.0), D = 10.0m (Z: -5.0..+5.0), Waterline Y = 0.000m
    # 1. Perimeter & Mid-Stringer Floating Blue HDPE Drum Pontoons (Y = -0.31 .. +0.35 m!)
    # Seated visibly protruding along the outer raft rim so signature blue barrels read cleanly from bridge & water!
    r_drum = 0.33
    l_drum = 0.92
    # Front (+Z = +4.64) & Rear (-Z = -4.64) rows: 6 barrels each (outer face reaches +-5.10 m)
    for dz in (-4.64, +4.64):
        for dx in (-5.70, -3.42, -1.14, +1.14, +3.42, +5.70):
            add_cyl_g(bm, (dx, +0.02, dz), r_drum, r_drum, l_drum, axis_g="Z", segs=8, mat_idx=M_RAFT, uv_box=UV_RAFT_BLUE_DRUM)
    # Left (-X = -6.64) & Right (+X = +6.64) rows: 4 barrels each (outer face reaches +-7.10 m)
    for dx in (-6.64, +6.64):
        for dz in (-2.55, -0.85, +0.85, +2.55):
            add_cyl_g(bm, (dx, +0.02, dz), r_drum, r_drum, l_drum, axis_g="X", segs=8, mat_idx=M_RAFT, uv_box=UV_RAFT_BLUE_DRUM)
    # Center support pontoon barrels under mid catwalk (X = 0.0)
    for dz in (-1.20, +2.10):
        add_cyl_g(bm, (0.0, +0.01, dz), r_drum, r_drum, l_drum, axis_g="X", segs=8, mat_idx=M_RAFT, uv_box=UV_RAFT_BLUE_DRUM)

    # 2. Heavy Perimeter Timber Pontoon Float Frame + Weathered Plank Walkways (Y = +0.26..+0.42 m)
    # Outer perimeter timber girders slightly inset so blue HDPE drums visibly ring the waterline!
    for dz in (-4.66, +4.66):
        add_tiled_box_x(bm, (0.0, 0.28, dz), (13.56, 0.18, 0.22), n_bays_x=3, uv_front=UV_RAFT_WOOD_BEAM, mat_idx=M_RAFT, skip_bottom=False)
    for dx in (-6.66, +6.66):
        add_tiled_box_z(bm, (dx, 0.28, 0.0), (0.22, 0.18, 9.32), n_bays_z=2, uv_side=UV_RAFT_WOOD_BEAM, mat_idx=M_RAFT, skip_bottom=False)

    # Rear solid timber deck supporting dwelling cabin (X in [-6.6..+6.6], Z in [-4.6..+0.45])
    add_tiled_box_x(bm, (0.0, 0.36, -2.08), (13.20, 0.14, 5.05), n_bays_x=3, uv_front=UV_RAFT_WOOD_BEAM, mat_idx=M_RAFT, uv_top=UV_RAFT_WOOD_DECK, skip_bottom=False)
    # Front walkway along +Z edge (Z in [+3.70..+4.62]), Left/Right walkways (|X| in [5.50..6.60]), Center catwalk (X in [-0.65..+0.65])
    add_tiled_box_x(bm, (0.0, 0.36, +4.16), (13.20, 0.14, 0.92), n_bays_x=3, uv_front=UV_RAFT_WOOD_BEAM, mat_idx=M_RAFT, uv_top=UV_RAFT_WOOD_DECK, skip_bottom=False)
    for dx in (-6.05, +6.05):
        add_box_g(bm, (dx, 0.36, +2.08), (1.10, 0.14, 3.26), UV_RAFT_WOOD_BEAM, M_RAFT, uv_top=UV_RAFT_WOOD_DECK)
    add_box_g(bm, (0.0, 0.36, +2.08), (1.30, 0.14, 3.26), UV_RAFT_WOOD_BEAM, M_RAFT, uv_top=UV_RAFT_WOOD_DECK)

    # 3. TWO Open Dark-Mesh Aquaculture Fish-Cage Pens (X in [-5.55..-0.65] & [+0.65..+5.55], Z in [+0.45..+3.75])
    for side in (-1.0, +1.0):
        pcx = side * 3.10
        pcz = 2.10
        pw, pd = 4.86, 3.26
        # Raised timber net-tie coaming frame rails around each fish pen (Y = 0.40..0.62 m)
        for sz in (pcz - pd * 0.5, pcz + pd * 0.5):
            add_box_g(bm, (pcx, 0.52, sz), (pw, 0.16, 0.10), UV_RAFT_WOOD_BEAM, M_RAFT)
        for sx in (pcx - pw * 0.5, pcx + pw * 0.5):
            add_box_g(bm, (sx, 0.52, pcz), (0.10, 0.16, pd), UV_RAFT_WOOD_BEAM, M_RAFT)
        # 4 corner timber net tie posts (Y = 0.34..1.18m)
        for sx in (pcx - pw * 0.48, pcx + pw * 0.48):
            for sz in (pcz - pd * 0.48, pcz + pd * 0.48):
                add_box_g(bm, (sx, 0.76, sz), (0.11, 0.84, 0.11), UV_RAFT_WOOD_BEAM, M_RAFT, skip_bottom=True)
        # Recessed dark aquaculture mesh net liner walls descending to Y = -0.32m + subtle water-level net plane at Y = +0.02m
        add_box_g(bm, (pcx, 0.08, pcz - pd * 0.48), (pw - 0.12, 0.82, 0.04), (0.0, 0.0, 1.0, 1.0), M_NET)
        add_box_g(bm, (pcx, 0.08, pcz + pd * 0.48), (pw - 0.12, 0.82, 0.04), (0.0, 0.0, 1.0, 1.0), M_NET)
        add_box_g(bm, (pcx - pw * 0.48, 0.08, pcz), (0.04, 0.82, pd - 0.12), (0.0, 0.0, 1.0, 1.0), M_NET)
        add_box_g(bm, (pcx + pw * 0.48, 0.08, pcz), (0.04, 0.82, pd - 0.12), (0.0, 0.0, 1.0, 1.0), M_NET)
        add_quad_g(bm, (pcx - pw * 0.46, 0.02, pcz + pd * 0.46), (pcx + pw * 0.46, 0.02, pcz + pd * 0.46),
                   (pcx + pw * 0.46, 0.02, pcz - pd * 0.46), (pcx - pw * 0.46, 0.02, pcz - pd * 0.46), (0.0, 0.0, 1.0, 1.0), M_NET)
        # Floating orange fish-feed ring inside pen at waterline
        add_cyl_g(bm, (pcx + side * 0.4, 0.05, pcz), 0.34, 0.34, 0.08, axis_g="Y", segs=8, mat_idx=M_BUOY, uv_box=(0.0, 0.0, 1.0, 1.0))

    # 4. Weathered Corrugated-Tin Dwelling Cabin (X in [-5.6..+4.8], Z in [-4.3..-0.4], Y = 0.40..3.95 m)
    cab_cx, cab_cz = -0.40, -2.35
    cab_w, cab_d, cab_h = 10.40, 3.90, 2.65
    y_deck = 0.40
    # Subdivided corrugated galvanized & rusty siding walls (finished cleanly on all 4 sides!)
    add_tiled_box_x(
        bm, (cab_cx, y_deck + cab_h * 0.5, cab_cz), (cab_w, cab_h, cab_d), n_bays_x=3,
        uv_front=UV_RAFT_GALV_TIN, mat_idx=M_RAFT,
        uv_back=UV_RAFT_RUSTY_TIN, uv_side=UV_RAFT_GALV_TIN, uv_top=UV_RAFT_WOOD_DECK, skip_bottom=True,
    )
    # Timber corner & mid wall framing studs
    for sx in (-5.60, -2.10, +1.30, +4.80):
        add_box_g(bm, (sx, y_deck + cab_h * 0.5, -0.38), (0.12, cab_h, 0.12), UV_RAFT_WOOD_BEAM, M_RAFT, skip_bottom=True)
        add_box_g(bm, (sx, y_deck + cab_h * 0.5, -4.32), (0.12, cab_h, 0.12), UV_RAFT_WOOD_BEAM, M_RAFT, skip_bottom=True)

    # True 3D Recessed Cabin Windows (front +Z & rear -Z) w/ reflective dark glass (roughness 0.09)
    tku.build_recessed_window_cutout(
        bm, center_g=(-3.65, y_deck + 1.50, -0.40), width_m=1.45, height_m=1.05, depth_m=0.14,
        facing="+Z", mat_wall_idx=M_RAFT, mat_frame_idx=M_RAFT, mat_glass_idx=M_GLASS,
        uv_jamb=UV_RAFT_WOOD_BEAM, uv_frame=UV_RAFT_WOOD_BEAM, uv_sill=UV_RAFT_WOOD_BEAM, mullions=1,
    )
    tku.build_recessed_window_cutout(
        bm, center_g=(+2.95, y_deck + 1.50, -0.40), width_m=1.45, height_m=1.05, depth_m=0.14,
        facing="+Z", mat_wall_idx=M_RAFT, mat_frame_idx=M_RAFT, mat_glass_idx=M_GLASS,
        uv_jamb=UV_RAFT_WOOD_BEAM, uv_frame=UV_RAFT_WOOD_BEAM, uv_sill=UV_RAFT_WOOD_BEAM, mullions=1,
    )
    tku.build_recessed_window_cutout(
        bm, center_g=(-0.40, y_deck + 1.50, -4.30), width_m=1.60, height_m=1.00, depth_m=0.14,
        facing="-Z", mat_wall_idx=M_RAFT, mat_frame_idx=M_RAFT, mat_glass_idx=M_GLASS,
        uv_jamb=UV_RAFT_WOOD_BEAM, uv_frame=UV_RAFT_WOOD_BEAM, uv_sill=UV_RAFT_WOOD_BEAM, mullions=1,
    )
    # Recessed weathered wooden front entrance door (+Z face)
    add_box_g(bm, (-0.35, y_deck + 1.08, -0.42), (1.08, 2.16, 0.14), UV_RAFT_WOOD_DECK, M_RAFT, skip_bottom=True)
    # Gable triangles (Left -X & Right +X)
    y_eave = y_deck + cab_h
    y_ridge = y_eave + 0.92
    add_tri_g(bm, (-5.60, y_eave, -4.30), (-5.60, y_eave, -0.40), (-5.60, y_ridge, cab_cz), UV_RAFT_WOOD_DECK, M_RAFT)
    add_tri_g(bm, (+4.80, y_eave, -0.40), (+4.80, y_eave, -4.30), (+4.80, y_ridge, cab_cz), UV_RAFT_WOOD_DECK, M_RAFT)

    # 5. Pitched Weathered Rusty Corrugated Tin Roof + Front Porch Overhang & Timber Porch Posts
    add_sloped_roof_z(bm, -6.20, 5.45, y_eave - 0.32, +0.95, y_ridge + 0.04, cab_cz, 0.07, UV_RAFT_RUSTY_TIN, UV_RAFT_GALV_TIN, UV_RAFT_WOOD_BEAM, M_RAFT, n_bays_x=3)
    add_sloped_roof_z(bm, -6.20, 5.45, y_ridge + 0.04, cab_cz, y_eave - 0.18, -4.85, 0.07, UV_RAFT_RUSTY_TIN, UV_RAFT_GALV_TIN, UV_RAFT_WOOD_BEAM, M_RAFT, n_bays_x=3)
    # 4 timber porch posts supporting overhanging roof edge
    for px in (-5.50, -1.80, +1.50, +4.75):
        add_box_g(bm, (px, y_deck + 1.24, +0.58), (0.11, 2.48, 0.11), UV_RAFT_WOOD_BEAM, M_RAFT, skip_bottom=True)

    # 6. Authentic Lake Tri An Aquaculture Props: Upright Blue Feed Drums, Corner Buoys & Mooring Posts
    for (bx, bz) in ((+5.85, -3.40), (+5.95, -2.55), (+5.75, -1.75)):
        add_cyl_g(bm, (bx, y_deck + 0.44, bz), 0.28, 0.28, 0.88, axis_g="Y", segs=8, mat_idx=M_RAFT, uv_box=UV_RAFT_BLUE_DRUM, cap_bot=False)
    for (cx_m, cz_m) in ((-6.65, 4.65), (+6.65, 4.65), (-6.65, -4.65), (+6.65, -4.65)):
        add_cyl_g(bm, (cx_m, 0.68, cz_m), 0.10, 0.09, 0.96, axis_g="Y", segs=6, mat_idx=M_RAFT, uv_box=UV_RAFT_WOOD_BEAM, cap_bot=False)
    # Hanging orange marker buoys at front raft corners
    for sx in (-6.85, +6.85):
        add_cyl_g(bm, (sx, 0.28, +4.35), 0.16, 0.16, 0.34, axis_g="Y", segs=8, mat_idx=M_BUOY, uv_box=(0.0, 0.0, 1.0, 1.0))

    obj = bm_to_object("Hero_LaNga_FloatingRaftHouse", bm, mats, smooth=False)

    bev = tku.apply_bevel_weighted_normals(obj, width_m=0.018, angle_limit_deg=35.0, min_edge_len_m=0.45, max_edge_count=55)
    ao = tku.bake_vertex_ao_and_dirt(obj, dirt_height_m=0.85, dirt_min=0.58, ao_samples=16, ao_dist_m=1.80, ao_strength=0.40)

    out_path = os.path.join(HEROES_DIR, "hero_langa_floating_raft_house.glb")
    res = tku.export_toe3_glb([obj], out_path, tex_uri_map=TEX_URI_MAP_S16)
    patch_glb_materials(
        out_path,
        {
            "mat_langa_raft_pbr": {"baseColorFactor": [0.84, 0.83, 0.82, 1.0], "roughnessFactor": 0.78, "metallicFactor": 0.05, "normalScale": 0.40},
            "mat_langa_fish_net_dark": {"baseColorFactor": [0.045, 0.060, 0.058, 1.0], "roughnessFactor": 0.90},
            "mat_langa_buoy_orange": {"baseColorFactor": [0.58, 0.14, 0.05, 1.0], "roughnessFactor": 0.58},
            "mat_langa_raft_reflective_glass": {"baseColorFactor": [0.08, 0.15, 0.19, 1.0], "roughnessFactor": 0.09, "metallicFactor": 0.18},
        },
    )
    res["bytes"] = os.path.getsize(out_path)
    res["bevel"] = bev
    res["ao"] = ao
    print(f"  [RAFT_HOUSE] bev={bev} | ao={ao}")
    return res


# ===========================================================================
# 2. kit_vn_langa_raft_cluster_3u.glb (~26m x 18m, Y=0 waterline, 1,200-2,200 tris)
# ===========================================================================
def build_02_kit_vn_langa_raft_cluster_3u() -> dict:
    tku.clear_blender_scene()

    m_raft = tku.make_external_pbr_mat(
        "mat_langa_cluster_raft_pbr",
        albedo_path="vn_langa_raft_pbr_albedo.jpg",
        normal_path="vn_langa_raft_pbr_normal.png",
        roughness=0.80,
        metallic=0.04,
        normal_strength=0.38,
    )
    m_net = make_untextured_mat("mat_langa_cluster_net_dark", (0.045, 0.060, 0.058), roughness=0.90, metallic=0.0)
    m_buoy = make_untextured_mat("mat_langa_cluster_buoy_orange", (0.58, 0.14, 0.05), roughness=0.58, metallic=0.0)
    m_glass = tku.make_reflective_glass_mat(
        "mat_langa_cluster_reflective_glass",
        tint=(0.08, 0.15, 0.19, 1.0),
        roughness=0.09,
        metallic=0.18,
    )
    mats = [m_raft, m_net, m_buoy, m_glass]
    M_RAFT, M_NET, M_BUOY, M_GLASS = 0, 1, 2, 3

    bm = bmesh.new()

    def _add_mini_raft_unit(cx: float, cz: float, w: float, d: float, roof_uv, wall_uv, is_gable: bool):
        hw, hd = w * 0.5, d * 0.5
        # Perimeter blue drum pontoons visibly protruding along outer raft rim (Y = -0.31 .. +0.35 m!)
        for sz in (cz - hd + 0.10, cz + hd - 0.10):
            for frac in (-0.70, -0.23, +0.23, +0.70):
                add_cyl_g(bm, (cx + hw * frac, +0.02, sz), 0.33, 0.33, 0.88, axis_g="Z", segs=6, mat_idx=M_RAFT, uv_box=UV_RAFT_BLUE_DRUM)
        for sx in (cx - hw + 0.10, cx + hw - 0.10):
            for frac in (-0.32, +0.32):
                add_cyl_g(bm, (sx, +0.02, cz + hd * frac), 0.33, 0.33, 0.88, axis_g="X", segs=6, mat_idx=M_RAFT, uv_box=UV_RAFT_BLUE_DRUM)

        # Timber raft frame & walkway decks around open front fish-cage pen
        pen_z0 = cz + 0.10
        pen_z1 = cz + hd - 0.90
        add_box_g(bm, (cx, 0.32, 0.5 * (cz - hd + pen_z0)), (w, 0.16, pen_z0 - (cz - hd)), UV_RAFT_WOOD_BEAM, M_RAFT, uv_top=UV_RAFT_WOOD_DECK)
        add_box_g(bm, (cx, 0.32, cz + hd - 0.45), (w, 0.16, 0.90), UV_RAFT_WOOD_BEAM, M_RAFT, uv_top=UV_RAFT_WOOD_DECK)
        for sx in (cx - hw + 0.55, cx + hw - 0.55):
            add_box_g(bm, (sx, 0.32, 0.5 * (pen_z0 + pen_z1)), (1.10, 0.16, pen_z1 - pen_z0), UV_RAFT_WOOD_BEAM, M_RAFT, uv_top=UV_RAFT_WOOD_DECK)
        # Open fish-cage dark net well
        pen_w = w - 2.20
        pen_d = pen_z1 - pen_z0
        pcz = 0.5 * (pen_z0 + pen_z1)
        add_quad_g(bm, (cx - pen_w * 0.48, 0.02, pen_z1 - 0.04), (cx + pen_w * 0.48, 0.02, pen_z1 - 0.04),
                   (cx + pen_w * 0.48, 0.02, pen_z0 + 0.04), (cx - pen_w * 0.48, 0.02, pen_z0 + 0.04), (0.0, 0.0, 1.0, 1.0), M_NET)
        # Raised coaming timber rails around fish cage
        add_box_g(bm, (cx, 0.50, pen_z1 - 0.05), (pen_w, 0.14, 0.08), UV_RAFT_WOOD_BEAM, M_RAFT)
        add_box_g(bm, (cx, 0.50, pen_z0 + 0.05), (pen_w, 0.14, 0.08), UV_RAFT_WOOD_BEAM, M_RAFT)

        # Compact corrugated dwelling cabin on rear half
        cw = w * 0.76
        cd = (pen_z0 - (cz - hd)) * 0.80
        ch = 2.45
        ccz = cz - hd + 0.45 + cd * 0.5
        y_d = 0.40
        add_tiled_box_x(bm, (cx, y_d + ch * 0.5, ccz), (cw, ch, cd), n_bays_x=2, uv_front=wall_uv, mat_idx=M_RAFT, uv_back=wall_uv, uv_side=wall_uv, skip_bottom=True)
        # Recessed dark reflective window (+Z front)
        add_box_g(bm, (cx - cw * 0.22, y_d + 1.38, ccz + cd * 0.5 + 0.01), (1.20, 0.88, 0.08), UV_RAFT_WOOD_BEAM, M_RAFT)
        add_quad_g(bm, (cx - cw * 0.22 - 0.52, y_d + 1.00, ccz + cd * 0.5 + 0.052), (cx - cw * 0.22 + 0.52, y_d + 1.00, ccz + cd * 0.5 + 0.052),
                   (cx - cw * 0.22 + 0.52, y_d + 1.76, ccz + cd * 0.5 + 0.052), (cx - cw * 0.22 - 0.52, y_d + 1.76, ccz + cd * 0.5 + 0.052), (0.0, 0.0, 1.0, 1.0), M_GLASS)
        # Wooden door (+Z front)
        add_box_g(bm, (cx + cw * 0.20, y_d + 0.98, ccz + cd * 0.5 + 0.02), (0.94, 1.96, 0.06), UV_RAFT_WOOD_DECK, M_RAFT, skip_bottom=True)
        # Varied gable or shed corrugated tin roof
        y_ev = y_d + ch
        if is_gable:
            y_rd = y_ev + 0.85
            add_sloped_roof_z(bm, cx - cw * 0.58, cx + cw * 0.58, y_ev - 0.16, ccz + cd * 0.64, y_rd, ccz, 0.07, roof_uv, UV_RAFT_GALV_TIN, UV_RAFT_WOOD_BEAM, M_RAFT, n_bays_x=2)
            add_sloped_roof_z(bm, cx - cw * 0.58, cx + cw * 0.58, y_rd, ccz, y_ev - 0.16, ccz - cd * 0.64, 0.07, roof_uv, UV_RAFT_GALV_TIN, UV_RAFT_WOOD_BEAM, M_RAFT, n_bays_x=2)
            add_tri_g(bm, (cx - cw * 0.5, y_ev, ccz - cd * 0.5), (cx - cw * 0.5, y_ev, ccz + cd * 0.5), (cx - cw * 0.5, y_rd, ccz), UV_RAFT_WOOD_DECK, M_RAFT)
            add_tri_g(bm, (cx + cw * 0.5, y_ev, ccz + cd * 0.5), (cx + cw * 0.5, y_ev, ccz - cd * 0.5), (cx + cw * 0.5, y_rd, ccz), UV_RAFT_WOOD_DECK, M_RAFT)
        else:
            add_sloped_roof_z(bm, cx - cw * 0.58, cx + cw * 0.58, y_ev + 0.58, ccz + cd * 0.65, y_ev - 0.10, ccz - cd * 0.64, 0.07, roof_uv, UV_RAFT_GALV_TIN, UV_RAFT_WOOD_BEAM, M_RAFT, n_bays_x=2)
        # Orange marker buoy on front corner
        add_cyl_g(bm, (cx + hw - 0.25, 0.30, cz + hd - 0.25), 0.16, 0.16, 0.32, axis_g="Y", segs=6, mat_idx=M_BUOY, uv_box=(0.0, 0.0, 1.0, 1.0))

    # 3 staggered floating village rafts spanning ~26.0m X x ~18.0m Z
    _add_mini_raft_unit(cx=-7.80, cz=+4.60, w=10.20, d=7.80, roof_uv=UV_RAFT_RUSTY_TIN, wall_uv=UV_RAFT_GALV_TIN, is_gable=True)
    _add_mini_raft_unit(cx=+0.40, cz=-4.40, w=11.40, d=8.40, roof_uv=UV_RAFT_GALV_TIN,  wall_uv=UV_RAFT_RUSTY_TIN, is_gable=False)
    _add_mini_raft_unit(cx=+8.20, cz=+4.80, w=9.60,  d=7.60, roof_uv=UV_RAFT_RUSTY_TIN, wall_uv=UV_RAFT_GALV_TIN, is_gable=True)

    # Linking floating timber plank catwalks + support drums bridging all 3 rafts into one cohesive village!
    # Catwalk 1: Left raft <-> Center-rear raft
    add_box_g(bm, (-3.60, 0.34, +0.25), (1.35, 0.14, 4.60), UV_RAFT_WOOD_BEAM, M_RAFT, uv_top=UV_RAFT_WOOD_DECK)
    add_cyl_g(bm, (-3.60, -0.04, +0.25), 0.28, 0.28, 0.90, axis_g="X", segs=6, mat_idx=M_RAFT, uv_box=UV_RAFT_BLUE_DRUM)
    # Catwalk 2: Right raft <-> Center-rear raft
    add_box_g(bm, (+4.40, 0.34, +0.35), (1.35, 0.14, 4.60), UV_RAFT_WOOD_BEAM, M_RAFT, uv_top=UV_RAFT_WOOD_DECK)
    add_cyl_g(bm, (+4.40, -0.04, +0.35), 0.28, 0.28, 0.90, axis_g="X", segs=6, mat_idx=M_RAFT, uv_box=UV_RAFT_BLUE_DRUM)
    # Catwalk 3: Horizontal front bridge linking Left raft <-> Right raft
    add_box_g(bm, (+0.35, 0.34, +4.70), (6.40, 0.14, 1.25), UV_RAFT_WOOD_BEAM, M_RAFT, uv_top=UV_RAFT_WOOD_DECK)
    for cx_b in (-1.20, +1.90):
        add_cyl_g(bm, (cx_b, -0.04, +4.70), 0.28, 0.28, 0.90, axis_g="Z", segs=6, mat_idx=M_RAFT, uv_box=UV_RAFT_BLUE_DRUM)

    obj = bm_to_object("Kit_VN_LaNga_RaftCluster3U", bm, mats, smooth=False)

    bev = tku.apply_bevel_weighted_normals(obj, width_m=0.020, angle_limit_deg=35.0, min_edge_len_m=0.55, max_edge_count=48)
    ao = tku.bake_vertex_ao_and_dirt(obj, dirt_height_m=0.85, dirt_min=0.58, ao_samples=16, ao_dist_m=2.00, ao_strength=0.40)

    out_path = os.path.join(MODULAR_DIR, "kit_vn_langa_raft_cluster_3u.glb")
    res = tku.export_toe3_glb([obj], out_path, tex_uri_map=TEX_URI_MAP_S16)
    patch_glb_materials(
        out_path,
        {
            "mat_langa_cluster_raft_pbr": {"baseColorFactor": [0.84, 0.83, 0.82, 1.0], "roughnessFactor": 0.80, "metallicFactor": 0.04, "normalScale": 0.38},
            "mat_langa_cluster_net_dark": {"baseColorFactor": [0.045, 0.060, 0.058, 1.0], "roughnessFactor": 0.90},
            "mat_langa_cluster_buoy_orange": {"baseColorFactor": [0.58, 0.14, 0.05, 1.0], "roughnessFactor": 0.58},
            "mat_langa_cluster_reflective_glass": {"baseColorFactor": [0.08, 0.15, 0.19, 1.0], "roughnessFactor": 0.09, "metallicFactor": 0.18},
        },
    )
    res["bytes"] = os.path.getsize(out_path)
    res["bevel"] = bev
    res["ao"] = ao
    print(f"  [RAFT_CLUSTER_3U] bev={bev} | ao={ao}")
    return res


# ===========================================================================
# 3. hero_langa_fishing_boat.glb (STRICT [REV64_VEHICLE_QUALITY] Hybrid 3D Vessel!)
#    1,300 - 2,400 tris, ~7.6m L (-Z forward) x ~2.1m W, Y=0 waterline, keel -0.42m
#    ZERO building/wall atlases! Dedicated glossy marine paint/wood/glass/chrome PBR!
# ===========================================================================
def _apply_smooth_marine_normals(obj, smooth_angle_deg: float = 48.0) -> None:
    """Compute smooth area-weighted split normals per material (Blender 5.3 native)."""
    mesh = obj.data
    n_polys = len(mesh.polygons)
    if n_polys == 0:
        return
    mesh.polygons.foreach_set("use_smooth", [True] * n_polys)
    mesh.update()

    v_polys = [[] for _ in range(len(mesh.vertices))]
    p_norms, p_weights, p_mats = [], [], []
    for p in mesh.polygons:
        pn = p.normal.copy()
        pn = pn.normalized() if pn.length > 1e-6 else Vector((0.0, 0.0, 1.0))
        p_norms.append(pn)
        p_weights.append(max(1e-6, float(p.area)) ** 1.35)
        p_mats.append(p.material_index)
        for vi in p.vertices:
            v_polys[vi].append(p.index)

    cos_lim = math.cos(math.radians(float(smooth_angle_deg)))
    loop_normals = [(0.0, 0.0, 1.0)] * len(mesh.loops)
    for p in mesh.polygons:
        pn = p_norms[p.index]
        pm = p_mats[p.index]
        for li in p.loop_indices:
            vi = mesh.loops[li].vertex_index
            acc = Vector((0.0, 0.0, 0.0))
            for nb in v_polys[vi]:
                if p_mats[nb] != pm:
                    continue
                nb_n = p_norms[nb]
                if pn.dot(nb_n) >= cos_lim:
                    acc += nb_n * p_weights[nb]
            acc = acc.normalized() if acc.length > 1e-6 else pn
            loop_normals[li] = (acc.x, acc.y, acc.z)

    mesh.normals_split_custom_set(loop_normals)
    mesh.update()


def build_03_hero_langa_fishing_boat() -> dict:
    tku.clear_blender_scene()

    # Dedicated Marine PBR Material Library (0 wall/building atlases, 0 external textures, +0 B VRAM!)
    m_paint_blue = make_untextured_mat("mat_boat_paint_blue", (0.06, 0.24, 0.44), roughness=0.30, metallic=0.14, allow_glossy=True)
    m_paint_white = make_untextured_mat("mat_boat_paint_white", (0.66, 0.65, 0.61), roughness=0.32, metallic=0.10, allow_glossy=True)
    m_wood = make_untextured_mat("mat_boat_wood_deck", (0.24, 0.145, 0.075), roughness=0.78, metallic=0.0)
    m_glass = tku.make_reflective_glass_mat("mat_boat_glass", tint=(0.05, 0.09, 0.12, 1.0), roughness=0.08, metallic=0.18)
    m_chrome = make_untextured_mat("mat_boat_chrome_engine", (0.56, 0.58, 0.60), roughness=0.26, metallic=0.84, allow_glossy=True)
    m_canopy = make_untextured_mat("mat_boat_canopy_tarp", (0.07, 0.18, 0.20), roughness=0.84, metallic=0.0)
    m_net = make_untextured_mat("mat_boat_net_dark", (0.055, 0.060, 0.065), roughness=0.88, metallic=0.0)
    m_buoy = make_untextured_mat("mat_boat_buoy_orange", (0.60, 0.13, 0.045), roughness=0.52, metallic=0.0)

    mats = [m_paint_blue, m_paint_white, m_wood, m_glass, m_chrome, m_canopy, m_net, m_buoy]
    M_BLUE, M_WHITE, M_WOOD, M_GLASS, M_CHROME, M_CANOPY, M_NET, M_BUOY = 0, 1, 2, 3, 4, 5, 6, 7

    bm = bmesh.new()
    uv_unit = (0.0, 0.0, 1.0, 1.0)

    def _add_loft(grid_g, mat_idx: int, flip: bool = False):
        ni = len(grid_g)
        nj = len(grid_g[0])
        vs = [[bm.verts.new(tku.g2b(*grid_g[i][j])) for j in range(nj)] for i in range(ni)]
        uv_layer = bm.loops.layers.uv.verify()
        for i in range(ni - 1):
            for j in range(nj - 1):
                q = (vs[i][j], vs[i + 1][j], vs[i + 1][j + 1], vs[i][j + 1])
                if flip:
                    q = (q[0], q[3], q[2], q[1])
                try:
                    f = bm.faces.new(q)
                    f.material_index = mat_idx
                    for lp, uv in zip(f.loops, ((0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0))):
                        lp[uv_layer].uv = uv
                except ValueError:
                    pass

    def _add_tube_path(pts_g, radius: float, segs: int, mat_idx: int):
        pts_b = [tku.g2b(*p) for p in pts_g]
        rings = []
        prev_t1 = None
        for idx, p in enumerate(pts_b):
            if idx == 0:
                tang = (pts_b[1] - pts_b[0]).normalized()
            elif idx == len(pts_b) - 1:
                tang = (pts_b[-1] - pts_b[-2]).normalized()
            else:
                tang = ((pts_b[idx] - pts_b[idx - 1]).normalized() + (pts_b[idx + 1] - pts_b[idx]).normalized()).normalized()
            if prev_t1 is None:
                ref = Vector((0.0, 0.0, 1.0)) if abs(tang.z) < 0.9 else Vector((1.0, 0.0, 0.0))
                t1 = ref.cross(tang).normalized()
            else:
                t1 = prev_t1 - tang * prev_t1.dot(tang)
                t1 = t1.normalized() if t1.length > 1e-5 else Vector((1.0, 0.0, 0.0)).cross(tang).normalized()
            t2 = tang.cross(t1).normalized()
            prev_t1 = t1
            rings.append([bm.verts.new(p + (t1 * math.cos(2.0 * math.pi * s / segs) + t2 * math.sin(2.0 * math.pi * s / segs)) * radius) for s in range(segs)])
        uv_layer = bm.loops.layers.uv.verify()
        for i in range(len(rings) - 1):
            rA, rB = rings[i], rings[i + 1]
            for s in range(segs):
                sn = (s + 1) % segs
                f = bm.faces.new((rA[s], rA[sn], rB[sn], rB[s]))
                f.material_index = mat_idx
                for lp in f.loops:
                    lp[uv_layer].uv = (0.5, 0.5)

    # 1. Sculpted Double-Ended Curved Vietnamese Sampan Hull (11 longitudinal stations, -Z forward!)
    # Z from -3.80 (upturned bow prow) to +3.65 (tapered stern transom); Waterline Y = 0.000, Keel Y = -0.42m!
    # Each station: (z, half_beam_gunwale, y_keel, y_bilge, y_sheer_mid, y_gunwale)
    hull_stations = [
        (-3.80, 0.05,  0.12,  0.34,  0.60,  0.86),  # Sharp upturned sampan bow stem!
        (-3.25, 0.36, -0.24,  0.04,  0.40,  0.70),
        (-2.45, 0.72, -0.37, -0.14,  0.26,  0.57),
        (-1.55, 0.94, -0.41, -0.22,  0.19,  0.49),
        (-0.55, 1.03, -0.42, -0.24,  0.16,  0.46),  # Max beam W = 2.06 m (plus gunwale rub-rail -> 2.12 m)
        (+0.50, 1.02, -0.42, -0.24,  0.16,  0.46),
        (+1.45, 0.92, -0.40, -0.22,  0.18,  0.48),
        (+2.35, 0.76, -0.35, -0.16,  0.23,  0.53),
        (+3.10, 0.58, -0.26, -0.06,  0.30,  0.58),
        (+3.65, 0.44, -0.14,  0.04,  0.36,  0.62),  # Tapered stern transom
    ]

    # Build lower blue painted hull (keel -> chine -> sheer_mid) & upper white sheer strake (sheer_mid -> gunwale)!
    outer_blue_L, outer_blue_R = [], []
    outer_white_L, outer_white_R = [], []
    inner_wood_L, inner_wood_R = [], []
    gunwale_top_L, gunwale_top_R = [], []

    for (z, hb, yk, yb, ym, yg) in hull_stations:
        hb_bilge = hb * 0.74
        hb_mid = hb * 0.95
        wall_t = 0.065 if hb > 0.25 else 0.025
        # Outer Right (+X) and Left (-X) lower blue hull curves (4 points from keel to sheer stripe)
        outer_blue_R.append([
            (0.0, yk, z),
            (hb * 0.42, yk + (yb - yk) * 0.42, z),
            (hb_bilge, yb, z),
            (hb_mid, ym, z),
        ])
        outer_blue_L.append([
            (0.0, yk, z),
            (-hb * 0.42, yk + (yb - yk) * 0.42, z),
            (-hb_bilge, yb, z),
            (-hb_mid, ym, z),
        ])
        # Upper cream-white sheer strake band (mid -> gunwale)
        outer_white_R.append([(hb_mid, ym, z), (hb, yg, z)])
        outer_white_L.append([(-hb_mid, ym, z), (-hb, yg, z)])
        # Hollow wood interior hull walls (sunken cockpit!)
        ihb = max(0.02, hb - wall_t)
        ihb_b = max(0.02, hb_bilge - wall_t)
        inner_wood_R.append([(ihb, yg, z), (ihb_b, max(yb + 0.08, -0.10), z), (0.0, max(yk + 0.14, -0.12), z)])
        inner_wood_L.append([(-ihb, yg, z), (-ihb_b, max(yb + 0.08, -0.10), z), (0.0, max(yk + 0.14, -0.12), z)])
        # Gunwale cap rim
        gunwale_top_R.append([(hb, yg, z), (ihb, yg, z)])
        gunwale_top_L.append([(-hb, yg, z), (-ihb, yg, z)])

    _add_loft(outer_blue_R, M_BLUE, flip=False)
    _add_loft(outer_blue_L, M_BLUE, flip=True)
    _add_loft(outer_white_R, M_WHITE, flip=False)
    _add_loft(outer_white_L, M_WHITE, flip=True)
    _add_loft(inner_wood_R, M_WOOD, flip=False)
    _add_loft(inner_wood_L, M_WOOD, flip=True)
    _add_loft(gunwale_top_R, M_WOOD, flip=False)
    _add_loft(gunwale_top_L, M_WOOD, flip=True)

    # Close stern transom cleanly (+Z = +3.65)
    zt, hbt, ykt, ybt, ymt, ygt = hull_stations[-1]
    add_quad_g(bm, (-hbt * 0.74, ybt, zt), (hbt * 0.74, ybt, zt), (hbt * 0.95, ymt, zt), (-hbt * 0.95, ymt, zt), uv_unit, M_BLUE)
    add_tri_g(bm, (-hbt * 0.74, ybt, zt), (0.0, ykt, zt), (hbt * 0.74, ybt, zt), uv_unit, M_BLUE)
    add_quad_g(bm, (-hbt * 0.95, ymt, zt), (hbt * 0.95, ymt, zt), (hbt, ygt, zt), (-hbt, ygt, zt), uv_unit, M_WHITE)

    # 2. Hardwood External Rub-Rails Along Both Gunwales + Painted Maritime Bow Accent
    for side in (-1.0, +1.0):
        rail_pts = [(side * (hb + 0.025), yg - 0.01, z) for (z, hb, _yk, _yb, _ym, yg) in hull_stations]
        _add_tube_path(rail_pts, 0.032, 6, M_WOOD)
        # Traditional painted maritime red-orange sheer accent ribbon near bow
        add_box_g(bm, (side * 0.44, 0.56, -2.95), (0.04, 0.10, 0.48), uv_unit, M_BUOY)

    # 3. Sculpted Interior Slatted Wooden Deck Floorboards, 7 Hull Ribs, Forepeak Deck & 3 Seating Thwarts
    for zi in range(-22, 31, 4):
        zf = zi * 0.10
        # Interpolate half beam for slatted deck planks
        frac_mid = max(0.0, 1.0 - (abs(zf) / 3.65) ** 1.8)
        pw_d = max(0.35, 1.48 * frac_mid)
        add_box_g(bm, (0.0, -0.05, zf), (pw_d, 0.045, 0.28), uv_unit, M_WOOD)
    # 7 curved transverse hardwood hull ribs visible inside cockpit
    for rz in (-2.00, -1.20, -0.40, +0.40, +1.20, +2.00, +2.75):
        frac_r = max(0.35, 1.0 - (abs(rz) / 3.70) ** 1.8)
        rw = 0.88 * frac_r
        _add_tube_path([(-rw, 0.36, rz), (-rw * 0.82, 0.02, rz), (0.0, -0.07, rz), (rw * 0.82, 0.02, rz), (rw, 0.36, rz)], 0.026, 4, M_WOOD)
    # Raised forepeak wooden bow storage deck (Z in [-3.40..-2.10]) + hatch cover
    add_quad_g(bm, (-0.70, 0.50, -2.10), (0.70, 0.50, -2.10), (0.28, 0.65, -3.35), (-0.28, 0.65, -3.35), uv_unit, M_WOOD)
    add_box_g(bm, (0.0, 0.56, -2.62), (0.58, 0.08, 0.54), uv_unit, M_WHITE)
    # 3 wooden cross-boat seating thwarts & rear helm bench
    for (tz, tw, ty) in ((-1.35, 1.66, 0.34), (+0.55, 1.82, 0.32), (+2.55, 1.24, 0.38)):
        add_box_g(bm, (0.0, ty, tz), (tw, 0.055, 0.32), uv_unit, M_WOOD)

    # 4. Curved Mid-Boat Marine Sun Canopy over 3 Bent Stainless Steel Tubular Hoops + Forward Reflective Glass Visor!
    hoop_zs = (-0.55, +0.65, +1.85)
    for hz in hoop_zs:
        _add_tube_path([
            (-0.92, 0.44, hz), (-0.95, 1.18, hz), (-0.74, 1.56, hz),
            (0.0, 1.72, hz), (+0.74, 1.56, hz), (+0.95, 1.18, hz), (+0.92, 0.44, hz),
        ], 0.020, 6, M_CHROME)
    # Side canopy longitudinal tie rods
    for side in (-1.0, +1.0):
        add_strut_g(bm, (side * 0.94, 1.20, -0.55), (side * 0.94, 1.20, +1.85), 0.016, 5, uv_unit, M_CHROME)
    # Smooth arched double-sided-thickness canvas canopy roof (Z in [-0.72..+2.00], 7 arched profile points)
    can_zs = (-0.72, -0.10, +0.65, +1.38, +2.00)
    can_prof = [(-0.96, 1.18), (-0.82, 1.48), (-0.45, 1.67), (0.0, 1.74), (+0.45, 1.67), (+0.82, 1.48), (+0.96, 1.18)]
    can_top = [[(px, py + 0.02, cz) for (px, py) in can_prof] for cz in can_zs]
    can_bot = [[(px * 0.985, py - 0.01, cz) for (px, py) in can_prof] for cz in can_zs]
    _add_loft(can_top, M_CANOPY, flip=False)
    _add_loft(can_bot, M_CANOPY, flip=True)

    # Sloped dark sky-reflective curved helm windshield visor under front canopy hoop (roughness 0.08!)
    ws_prof_bot = [(-0.78, 0.66, -0.92), (-0.42, 0.68, -1.04), (0.0, 0.69, -1.08), (+0.42, 0.68, -1.04), (+0.78, 0.66, -0.92)]
    ws_prof_top = [(-0.72, 1.26, -0.62), (-0.38, 1.32, -0.70), (0.0, 1.34, -0.73), (+0.38, 1.32, -0.70), (+0.72, 1.26, -0.62)]
    _add_loft([ws_prof_bot, ws_prof_top], M_GLASS, flip=False)
    # Windshield perimeter chrome frame
    _add_tube_path(ws_prof_bot, 0.018, 5, M_CHROME)
    _add_tube_path(ws_prof_top, 0.018, 5, M_CHROME)
    for side_i in (0, -1):
        add_strut_g(bm, ws_prof_bot[side_i], ws_prof_top[side_i], 0.018, 5, uv_unit, M_CHROME)

    # 5. Authentic Vietnamese Long-Tail Outboard Motor ("May Duoi Tom") at Stern (Z = +3.25 -> +4.45 m!)
    # Swivel stern mount bracket + cast engine block + fuel tank + exhaust muffler + steering tiller
    add_cyl_g(bm, (0.0, 0.66, +3.45), 0.06, 0.06, 0.24, axis_g="Y", segs=6, mat_idx=M_CHROME, uv_box=uv_unit)
    add_box_g(bm, (0.0, 0.86, +3.22), (0.36, 0.32, 0.42), uv_unit, M_CHROME)
    add_box_g(bm, (-0.12, 1.06, +3.18), (0.24, 0.14, 0.28), uv_unit, M_BUOY)  # Red-orange fuel tank cap
    add_cyl_g(bm, (+0.20, 0.90, +3.26), 0.065, 0.065, 0.26, axis_g="Z", segs=6, mat_idx=M_NET, uv_box=uv_unit)  # Exhaust
    # Forward curved steering tiller bar
    _add_tube_path([(-0.08, 0.86, +3.02), (-0.18, 0.84, +2.45), (-0.22, 0.80, +2.10)], 0.018, 5, M_CHROME)
    # Long inclined stainless steel propeller drive shaft dipping cleanly into Lake Tri An water behind transom!
    add_strut_g(bm, (0.0, 0.78, +3.40), (0.0, -0.18, +4.48), 0.024, 6, uv_unit, M_CHROME, cap_ends=True)
    # 3-blade marine propeller at shaft tip
    for bi in range(3):
        ang = bi * (2.0 * math.pi / 3.0)
        px_b = math.cos(ang) * 0.16
        py_b = -0.18 + math.sin(ang) * 0.16
        add_strut_g(bm, (0.0, -0.18, +4.48), (px_b, py_b, +4.50), 0.030, 4, uv_unit, M_CHROME, cap_ends=True)

    # 6. Authentic Lake Tri An Fishing Gear: Coiled Dark Net Pile, 4 Orange Marker Buoys & 2 Bamboo Net Poles!
    # Sculpted coiled dark fishing net mound on forward cockpit deck (Z = -1.78 m)
    net_rings = [
        (0.32, 0.02), (0.44, 0.14), (0.38, 0.28), (0.20, 0.38), (0.04, 0.42),
    ]
    n_seg = 10
    net_grid = []
    for rad_n, y_n in net_rings:
        ring_p = []
        for s in range(n_seg + 1):
            a = 2.0 * math.pi * (s % n_seg) / float(n_seg)
            wob = 1.0 + 0.12 * math.sin(a * 3.0)
            ring_p.append((-0.18 + math.cos(a) * rad_n * wob, y_n, -1.78 + math.sin(a) * rad_n * 0.85 * wob))
        net_grid.append(ring_p)
    _add_loft(net_grid, M_NET, flip=False)
    # 4 bright muted maritime orange spherical-cylinder buoys clustered beside the net & hanging along gunwale
    for (bx, by, bz) in ((+0.34, 0.16, -1.65), (+0.48, 0.14, -1.95), (-0.98, 0.32, +0.10), (+0.98, 0.32, +0.10)):
        add_cyl_g(bm, (bx, by, bz), 0.11, 0.11, 0.22, axis_g="Y", segs=8, mat_idx=M_BUOY, uv_box=uv_unit)
    # 2 long bamboo fishing/punting poles resting cleanly along the starboard gunwale
    add_strut_g(bm, (+0.84, 0.54, -2.50), (+0.78, 0.58, +2.60), 0.022, 5, uv_unit, M_WOOD, cap_ends=True)
    add_strut_g(bm, (+0.76, 0.54, -2.35), (+0.70, 0.58, +2.45), 0.020, 5, uv_unit, M_WOOD, cap_ends=True)

    # Weld seams & orient normals cleanly
    bmesh.ops.remove_doubles(bm, verts=list(bm.verts), dist=0.0015)
    bmesh.ops.dissolve_degenerate(bm, dist=1e-4, edges=list(bm.edges))
    ngons = [f for f in bm.faces if len(f.verts) > 4]
    if ngons:
        bmesh.ops.triangulate(bm, faces=ngons)
    bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
    bm.normal_update()

    mesh = bpy.data.meshes.new("Hero_LaNga_FishingBoat")
    bm.to_mesh(mesh)
    bm.free()
    mesh.validate(verbose=False)
    for m in mats:
        mesh.materials.append(m)
    obj = bpy.data.objects.new("Hero_LaNga_FishingBoat", mesh)
    bpy.context.collection.objects.link(obj)

    _apply_smooth_marine_normals(obj, smooth_angle_deg=48.0)

    # Bake subtle keel/underside AO while keeping upper painted hull pure white (1,1,1) for optional tint_rgb!
    col_attr = mesh.color_attributes.new(name="Color", type="BYTE_COLOR", domain="CORNER")
    mat_names = [m.name for m in mesh.materials]
    c_flat = [1.0] * (len(mesh.loops) * 4)
    for poly in mesh.polygons:
        mname = mat_names[poly.material_index]
        is_paint = mname.startswith("mat_boat_paint")
        for li in poly.loop_indices:
            vz = mesh.vertices[mesh.loops[li].vertex_index].co.z  # Godot Y
            if is_paint and vz >= -0.05:
                ao = 1.0  # Keep upper marine paint pure (1,1,1) so MultiMesh tint_rgb works cleanly!
            else:
                t = max(0.0, min(1.0, (vz + 0.42) / 0.85))
                ao = 0.72 + 0.28 * (t * t * (3.0 - 2.0 * t))
            b = li * 4
            c_flat[b] = c_flat[b + 1] = c_flat[b + 2] = ao
            c_flat[b + 3] = 1.0
    col_attr.data.foreach_set("color", c_flat)
    mesh.color_attributes.active_color_index = 0
    mesh.update()

    # Export binary GLB (0 external images, 0 wall atlases!)
    out_path = os.path.join(HEROES_DIR, "hero_langa_fishing_boat.glb")
    res = tku.export_toe3_glb([obj], out_path, tex_uri_map={})
    patch_glb_materials(
        out_path,
        {
            "mat_boat_paint_blue": {"baseColorFactor": [0.06, 0.24, 0.44, 1.0], "roughnessFactor": 0.30, "metallicFactor": 0.14},
            "mat_boat_paint_white": {"baseColorFactor": [0.66, 0.65, 0.61, 1.0], "roughnessFactor": 0.32, "metallicFactor": 0.10},
            "mat_boat_wood_deck": {"baseColorFactor": [0.24, 0.145, 0.075, 1.0], "roughnessFactor": 0.78, "metallicFactor": 0.0},
            "mat_boat_glass": {"baseColorFactor": [0.05, 0.09, 0.12, 1.0], "roughnessFactor": 0.08, "metallicFactor": 0.18},
            "mat_boat_chrome_engine": {"baseColorFactor": [0.56, 0.58, 0.60, 1.0], "roughnessFactor": 0.26, "metallicFactor": 0.84},
            "mat_boat_canopy_tarp": {"baseColorFactor": [0.07, 0.18, 0.20, 1.0], "roughnessFactor": 0.84, "metallicFactor": 0.0},
            "mat_boat_net_dark": {"baseColorFactor": [0.055, 0.060, 0.065, 1.0], "roughnessFactor": 0.88, "metallicFactor": 0.0},
            "mat_boat_buoy_orange": {"baseColorFactor": [0.60, 0.13, 0.045, 1.0], "roughnessFactor": 0.52, "metallicFactor": 0.0},
        },
    )
    res["bytes"] = os.path.getsize(out_path)
    print(f"  [FISHING_BOAT] Hybrid 3D Vessel exported: tris={res['tris']} | AABB={res['aabb']}")
    return res


# ===========================================================================
# 4. kit_vn_langa_old_bridge_span.glb (34.5m L x 7.8m W, Y=0 deck, piers -14.0m)
#    Modeled after Mapillary s06_opp.png: olive-tan concrete pillared railings + dual rails!
# ===========================================================================
def build_04_kit_vn_langa_old_bridge_span() -> dict:
    tku.clear_blender_scene()

    m_conc = tku.make_external_pbr_mat(
        "mat_langa_old_bridge_conc",
        albedo_path="vn_km04_bridge_river_albedo.jpg",
        normal_path="vn_km04_bridge_river_normal.png",
        orm_path="vn_km04_bridge_river_orm.png",
        roughness=0.88,
        metallic=0.0,
        normal_strength=0.36,
    )
    m_rail = tku.make_external_pbr_mat(
        "mat_langa_old_bridge_olive_rail",
        albedo_path="vn_materials_roof_albedo.jpg",
        normal_path="vn_materials_roof_normal.png",
        orm_path="vn_materials_roof_orm.png",
        roughness=0.86,
        metallic=0.0,
        normal_strength=0.34,
    )
    mats = [m_conc, m_rail]
    M_CONC, M_RAIL = 0, 1

    bm = bmesh.new()

    # Exact dimensions: L = 34.50 m along Z [-17.25..+17.25], W = 7.80 m along X [-3.90..+3.90]
    # Deck top flush at Y = 0.000 m! River piers descend cleanly to exact Y = -14.000 m!
    span_l = 34.50
    span_w = 7.80

    # 1. Weathered Concrete Bridge Deck Slab (Y = -0.34 .. 0.000 m), 6 longitudinal bays (0 UV stretch!)
    add_tiled_box_z(bm, (0.0, -0.17, 0.0), (span_w, 0.34, span_l), n_bays_z=6, uv_side=UV_BR_CLEAN_CONC, mat_idx=M_CONC, uv_top=UV_BR_CLEAN_CONC, uv_end=UV_BR_CLEAN_CONC, skip_bottom=False)
    # Raised outer concrete curb walks on both sides (|X| in [3.26..3.90], Y = 0.00..0.24 m)
    for side in (-1.0, +1.0):
        add_tiled_box_z(bm, (side * 3.58, 0.12, 0.0), (0.64, 0.24, span_l), n_bays_z=6, uv_side=UV_ROOF_OLIVE_CONC, mat_idx=M_RAIL, uv_top=UV_ROOF_OLIVE_CONC, skip_bottom=True)

    # 2. Twin Deep Precast Longitudinal Concrete Box/I-Girders (X = +-2.05 m, Y = -1.35..-0.34 m) + 5 Transverse Diaphragms
    for side in (-1.0, +1.0):
        add_tiled_box_z(bm, (side * 2.05, -0.845, 0.0), (0.85, 1.01, span_l), n_bays_z=6, uv_side=UV_BR_CLEAN_CONC, mat_idx=M_CONC, skip_bottom=False)
    for dz in (-13.80, -6.90, 0.0, +6.90, +13.80):
        add_box_g(bm, (0.0, -0.80, dz), (4.80, 0.88, 0.42), UV_BR_CLEAN_CONC, M_CONC)
    # QA-V0217-P2-03: Solid weathered concrete end-abutment headwall & bearing-seat diaphragms flush at Z = +-17.25 m
    # Seals the hollow twin-girder gap cleanly at terminal bank ends while middle joins read as authentic expansion diaphragms!
    for end_sign in (-1.0, +1.0):
        z_end_c = end_sign * (span_l * 0.5 - 0.31)
        add_box_g(bm, (0.0, -0.96, z_end_c), (7.48, 1.24, 0.62), UV_BR_CLEAN_CONC, M_CONC, skip_bottom=False)
        add_box_g(bm, (0.0, -1.72, z_end_c), (6.20, 0.34, 0.56), UV_BR_MOSS_CONC, M_CONC, skip_bottom=False)

    # 3. Authentic Mapillary s06_opp.png Olive-Tan Concrete Pillared Railings + Dual Horizontal Rail Pipes + Balusters!
    # 10 rhythmic bays across 34.50 m -> 11 main chamfered concrete posts per side (spaced every 3.45 m)
    n_bays = 10
    post_zs = [-17.25 + k * (span_l / float(n_bays)) for k in range(n_bays + 1)]
    for side in (-1.0, +1.0):
        rx = side * 3.68
        # Continuous beveled top olive-tan concrete handrail (Y = 0.96..1.06 m) + lower pipe rail (Y = 0.34..0.42 m)
        add_tiled_box_z(bm, (rx, 1.01, 0.0), (0.18, 0.11, span_l), n_bays_z=6, uv_side=UV_ROOF_OLIVE_CONC, mat_idx=M_RAIL, uv_top=UV_ROOF_OLIVE_CONC, skip_bottom=False)
        add_tiled_box_z(bm, (rx, 0.38, 0.0), (0.12, 0.08, span_l), n_bays_z=6, uv_side=UV_ROOF_OLIVE_CONC, mat_idx=M_RAIL, uv_top=UV_ROOF_OLIVE_CONC, skip_bottom=False)
        # Mid horizontal steel guard pipe on inner side facing traffic (visible in s06_opp.png!)
        add_tiled_box_z(bm, (rx - side * 0.10, 0.68, 0.0), (0.07, 0.07, span_l), n_bays_z=6, uv_side=UV_ROOF_OLIVE_CONC, mat_idx=M_RAIL, skip_bottom=False)
        # 11 main chunky olive-tan railing pillars + 2 vertical intermediate balusters per bay!
        for ki, pz in enumerate(post_zs):
            # Inset end posts slightly inside +-17.25 so tiled spans butt seamlessly with zero overlap
            pz_adj = max(-17.13, min(+17.13, pz))
            add_box_g(bm, (rx, 0.65, pz_adj), (0.24, 0.84, 0.24), UV_ROOF_OLIVE_CONC, M_RAIL, skip_bottom=True)
            if ki < n_bays:
                z_next = post_zs[ki + 1]
                for frac in (0.33, 0.67):
                    bz = pz + (z_next - pz) * frac
                    add_box_g(bm, (rx, 0.68, bz), (0.085, 0.56, 0.085), UV_ROOF_OLIVE_CONC, M_RAIL, skip_bottom=True)

    # 4. Twin Tapered Cylindrical/Chamfered Concrete River Piers Descending Deeply to Y = -14.000 m!
    # Pier hammerhead cap beam under girders (Y = -2.35..-1.35 m, W = 6.80 m, D = 1.65 m)
    add_box_g(bm, (0.0, -1.85, 0.0), (6.80, 1.00, 1.65), UV_BR_CLEAN_CONC, M_CONC)
    # Two tapered river pier columns (X = +-2.10 m, Y = -14.000 .. -2.35 m) split into 3 vertical sections for clean UV + tide AO!
    pier_segs = [
        (-14.00, -10.00, 0.78, 0.70, UV_BR_MOSS_CONC),  # Deep submerged lakebed section
        (-10.00,  -6.00, 0.70, 0.63, UV_BR_MOSS_CONC),  # Lake Tri An waterline splash & algae zone!
        ( -6.00,  -2.35, 0.63, 0.56, UV_BR_CLEAN_CONC), # Upper dry weathered pier column
    ]
    for side in (-1.0, +1.0):
        px = side * 2.10
        for (y0, y1, r0, r1, p_uv) in pier_segs:
            add_cyl_g(bm, (px, 0.5 * (y0 + y1), 0.0), r0, r1, y1 - y0, axis_g="Y", segs=10, mat_idx=M_CONC, uv_box=p_uv, cap_bot=(y0 <= -13.99), cap_top=False)
    # Horizontal concrete pier tie-strut beam linking twin columns above Lake Tri An waterline (Y = -7.60 m)
    add_box_g(bm, (0.0, -7.60, 0.0), (4.40, 0.68, 0.74), UV_BR_MOSS_CONC, M_CONC)

    obj = bm_to_object("Kit_VN_LaNga_OldBridgeSpan", bm, mats, smooth=False)

    bev = tku.apply_bevel_weighted_normals(obj, width_m=0.022, angle_limit_deg=35.0, min_edge_len_m=0.45, max_edge_count=65)
    # Bake BVH crevice AO + realistic waterline algae/tide darkening around Lake Tri An Y = -10.0m & curb grime at Y = 0!
    ao = tku.bake_vertex_ao_and_dirt(obj, dirt_height_m=0.95, dirt_min=0.62, ao_samples=16, ao_dist_m=2.20, ao_strength=0.38)
    # Enhance subtle realistic pier tide-ring & submerged moss darkening in COLOR_0 (Blender Z = Godot Y)
    mesh = obj.data
    col_attr = mesh.color_attributes.get("Color")
    if col_attr is not None:
        buf = [1.0] * (len(mesh.loops) * 4)
        col_attr.data.foreach_get("color", buf)
        for li in range(len(mesh.loops)):
            vy = mesh.vertices[mesh.loops[li].vertex_index].co.z  # Godot Y
            b = li * 4
            if vy < -0.5:
                # Dry upper pier -> mossy dark tide band at Y = -9.5..-11.0m -> dark submerged base
                tide_d = abs(vy - (-10.0))
                moss = max(0.0, 1.0 - tide_d / 2.2)
                sub = max(0.0, min(1.0, (-vy - 10.0) / 4.0))
                fac_r = max(0.46, 0.92 - 0.30 * moss - 0.20 * sub)
                fac_g = max(0.50, 0.94 - 0.20 * moss - 0.16 * sub)
                fac_b = max(0.44, 0.90 - 0.32 * moss - 0.22 * sub)
                buf[b] = min(1.0, buf[b] * fac_r / 0.62)
                buf[b + 1] = min(1.0, buf[b + 1] * fac_g / 0.62)
                buf[b + 2] = min(1.0, buf[b + 2] * fac_b / 0.62)
        col_attr.data.foreach_set("color", buf)
        mesh.update()

    out_path = os.path.join(MODULAR_DIR, "kit_vn_langa_old_bridge_span.glb")
    res = tku.export_toe3_glb([obj], out_path, tex_uri_map=TEX_URI_MAP_S16)
    patch_glb_materials(
        out_path,
        {
            "mat_langa_old_bridge_conc": {"baseColorFactor": [0.78, 0.77, 0.74, 1.0], "normalScale": 0.36},
            "mat_langa_old_bridge_olive_rail": {"baseColorFactor": [0.76, 0.75, 0.68, 1.0], "normalScale": 0.34},
        },
    )
    res["bytes"] = os.path.getsize(out_path)
    res["bevel"] = bev
    res["ao"] = ao
    print(f"  [OLD_BRIDGE_SPAN] bev={bev} | ao={ao}")
    return res


# ===========================================================================
# 5. hero_langa_bridge_portal.glb (inner_clear_W >= 15.0m, clear_H >= 6.40m, 900-1,600 tris)
# ===========================================================================
def build_05_hero_langa_bridge_portal() -> dict:
    tku.clear_blender_scene()

    m_steel = tku.make_external_pbr_mat(
        "mat_langa_portal_steel",
        albedo_path="vn_bonnuoc_qcvn_signs_albedo.jpg",
        roughness=0.56,
        metallic=0.28,
    )
    m_conc = tku.make_external_pbr_mat(
        "mat_langa_portal_concrete",
        albedo_path="vn_materials_roof_albedo.jpg",
        normal_path="vn_materials_roof_normal.png",
        orm_path="vn_materials_roof_orm.png",
        roughness=0.88,
        metallic=0.0,
        normal_strength=0.34,
    )
    # Neutral QCVN 41:2019 bridge-entrance blue/yellow/cream-white enamel signboards (0 real brands, 0 political flags!)
    m_qcvn_blue = make_untextured_mat("mat_langa_portal_qcvn_blue", (0.030, 0.145, 0.360), roughness=0.54, metallic=0.06)
    m_qcvn_yellow = make_untextured_mat("mat_langa_portal_qcvn_yellow", (0.66, 0.49, 0.04), roughness=0.54, metallic=0.05)
    m_qcvn_white = make_untextured_mat("mat_langa_portal_qcvn_white", (0.64, 0.65, 0.63), roughness=0.56, metallic=0.04)
    m_dark_frame = make_untextured_mat("mat_langa_portal_dark_steel", (0.12, 0.15, 0.19), roughness=0.58, metallic=0.32)

    mats = [m_steel, m_conc, m_qcvn_blue, m_qcvn_yellow, m_qcvn_white, m_dark_frame]
    M_STEEL, M_CONC, M_BLUE, M_YELLOW, M_WHITE, M_DARK = 0, 1, 2, 3, 4, 5

    bm = bmesh.new()

    # STRICT MANDATORY CLEARANCE:
    # - Plinth centers at X = +-8.20 m, width 1.00 m -> inner faces at |X| = 7.70 m => inner_clear_W = 15.40 m >= 15.00 m!
    # - Bottom overhead chord & sign plate bottom strictly at Y >= 6.50 m (>= 6.40 m clear!)
    plinth_x = 8.20
    y_plinth_top = 1.10
    y_bot_chord = 6.55
    y_arch_side = 7.45
    y_arch_peak = 8.35
    z_half = 0.38

    # 1. Twin Chamfered Concrete Abutment Plinths + Deep Footing Skirts (Y = -1.80..1.10 m, QA-V0217-P2-03)
    for side in (-1.0, +1.0):
        px = side * plinth_x
        add_box_g(bm, (px, y_plinth_top * 0.5, 0.0), (1.00, y_plinth_top, 1.32), UV_ROOF_OLIVE_CONC, M_CONC, skip_bottom=True)
        # Stepped below-grade concrete footing skirt descending to Y = -1.80 m (inner face |X| = 7.62 m > 7.50 m clear!)
        add_box_g(bm, (px, -0.90, 0.0), (1.16, 1.80, 1.48), UV_ROOF_OLIVE_CONC, M_CONC, skip_bottom=False)
        add_box_g(bm, (px, y_plinth_top + 0.04, 0.0), (0.82, 0.08, 1.10), UV_QCVN_GALV_STEEL, M_DARK)

        # Twin vertical steel box-column chords (at X = px +- 0.25, Z = +-0.38) strictly outside |X| >= 7.85m!
        cx_in = px - side * 0.25
        cx_out = px + side * 0.25
        for cx_c in (cx_in, cx_out):
            for cz_c in (-z_half, +z_half):
                add_strut_g(bm, (cx_c, y_plinth_top + 0.06, cz_c), (cx_c, y_arch_side + 0.10, cz_c), 0.062, 4, UV_QCVN_GALV_STEEL, M_DARK)

        # Horizontal & diagonal tower lattice cross-bracing (4 vertical bays)
        bay_ys = [y_plinth_top + 0.18 + k * ((y_arch_side - y_plinth_top - 0.18) / 4.0) for k in range(5)]
        for ki, yb in enumerate(bay_ys):
            add_strut_g(bm, (cx_in, yb, +z_half), (cx_out, yb, +z_half), 0.030, 4, UV_QCVN_GALV_STEEL, M_STEEL)
            add_strut_g(bm, (cx_in, yb, -z_half), (cx_out, yb, -z_half), 0.030, 4, UV_QCVN_GALV_STEEL, M_STEEL)
            add_strut_g(bm, (cx_in, yb, -z_half), (cx_in, yb, +z_half), 0.028, 4, UV_QCVN_GALV_STEEL, M_STEEL)
            add_strut_g(bm, (cx_out, yb, -z_half), (cx_out, yb, +z_half), 0.028, 4, UV_QCVN_GALV_STEEL, M_STEEL)
            if ki < len(bay_ys) - 1:
                yn = bay_ys[ki + 1]
                a_x, b_x = (cx_in, cx_out) if ki % 2 == 0 else (cx_out, cx_in)
                add_strut_g(bm, (a_x, yb, +z_half), (b_x, yn, +z_half), 0.025, 4, UV_QCVN_GALV_STEEL, M_STEEL)
                add_strut_g(bm, (b_x, yb, -z_half), (a_x, yn, -z_half), 0.025, 4, UV_QCVN_GALV_STEEL, M_STEEL)

    # 2. Graceful Shallow-Arched Overhead Bridge Portal Truss (Y_bot = 6.55m >= 6.40m!, Arched Top = 7.45 -> 8.35m!)
    n_span = 8
    span_xs = [-8.45 + k * (16.90 / float(n_span)) for k in range(n_span + 1)]

    def _arch_top_y(xv):
        u = max(-1.0, min(1.0, xv / 8.45))
        return y_arch_side + (y_arch_peak - y_arch_side) * (1.0 - u * u)

    # Straight lower chords (Y = 6.55 m exact!)
    for zc in (-z_half, +z_half):
        add_strut_g(bm, (-8.45, y_bot_chord, zc), (+8.45, y_bot_chord, zc), 0.062, 4, UV_QCVN_GALV_STEEL, M_DARK)

    # Arched upper chords + vertical posts + Warren diagonals across the span
    for ki in range(len(span_xs)):
        sx = span_xs[ki]
        yt = _arch_top_y(sx)
        add_strut_g(bm, (sx, y_bot_chord, +z_half), (sx, yt, +z_half), 0.032, 4, UV_QCVN_GALV_STEEL, M_STEEL)
        add_strut_g(bm, (sx, y_bot_chord, -z_half), (sx, yt, -z_half), 0.032, 4, UV_QCVN_GALV_STEEL, M_STEEL)
        add_strut_g(bm, (sx, y_bot_chord, -z_half), (sx, y_bot_chord, +z_half), 0.026, 4, UV_QCVN_GALV_STEEL, M_STEEL)
        add_strut_g(bm, (sx, yt, -z_half), (sx, yt, +z_half), 0.026, 4, UV_QCVN_GALV_STEEL, M_STEEL)
        if ki < len(span_xs) - 1:
            sn = span_xs[ki + 1]
            ytn = _arch_top_y(sn)
            for zc in (-z_half, +z_half):
                add_strut_g(bm, (sx, yt, zc), (sn, ytn, zc), 0.062, 4, UV_QCVN_GALV_STEEL, M_DARK)
            if ki % 2 == 0:
                add_strut_g(bm, (sx, y_bot_chord, +z_half), (sn, ytn, +z_half), 0.026, 4, UV_QCVN_GALV_STEEL, M_STEEL)
                add_strut_g(bm, (sx, yt, -z_half), (sn, y_bot_chord, -z_half), 0.026, 4, UV_QCVN_GALV_STEEL, M_STEEL)
            else:
                add_strut_g(bm, (sx, yt, +z_half), (sn, y_bot_chord, +z_half), 0.026, 4, UV_QCVN_GALV_STEEL, M_STEEL)
                add_strut_g(bm, (sx, y_bot_chord, -z_half), (sn, ytn, -z_half), 0.026, 4, UV_QCVN_GALV_STEEL, M_STEEL)

    # 3. Neutral QCVN 41:2019 Blue Bridge-Entrance Arch Nameplate + Flanking Yellow Load/Clearance Plaques
    # All mounted strictly at Y >= 6.52 m (>= 6.40 m clear!) on both front (+Z) and neat galvanized backing (-Z)
    z_sign = z_half + 0.12
    # Central neutral QCVN blue bridge-name plaque (W=5.60m, H=1.18m, Y=6.55..7.73m)
    bcy = 7.14
    add_box_g(bm, (0.0, bcy, z_sign - 0.04), (5.66, 1.24, 0.05), UV_QCVN_GALV_STEEL, M_STEEL)
    add_box_g(bm, (0.0, bcy, z_sign + 0.015), (5.56, 1.14, 0.04), (0.0, 0.0, 1.0, 1.0), M_BLUE, skip_back=True)
    # Crisp QCVN white perimeter frame & stylized geometric bridge-title bars (0 real brands, 0 political slogans!)
    zf_b = z_sign + 0.042
    add_box_g(bm, (0.0, bcy + 0.48, zf_b), (5.34, 0.06, 0.016), (0.0, 0.0, 1.0, 1.0), M_WHITE, skip_back=True)
    add_box_g(bm, (0.0, bcy - 0.48, zf_b), (5.34, 0.06, 0.016), (0.0, 0.0, 1.0, 1.0), M_WHITE, skip_back=True)
    add_box_g(bm, (-2.64, bcy, zf_b), (0.06, 0.96, 0.016), (0.0, 0.0, 1.0, 1.0), M_WHITE, skip_back=True)
    add_box_g(bm, (+2.64, bcy, zf_b), (0.06, 0.96, 0.016), (0.0, 0.0, 1.0, 1.0), M_WHITE, skip_back=True)
    add_box_g(bm, (0.0, bcy + 0.14, zf_b), (3.60, 0.20, 0.016), (0.0, 0.0, 1.0, 1.0), M_WHITE, skip_back=True)
    add_box_g(bm, (0.0, bcy - 0.18, zf_b), (2.40, 0.12, 0.016), (0.0, 0.0, 1.0, 1.0), M_YELLOW, skip_back=True)

    # Flanking Left & Right Neutral QCVN Yellow Bridge Load / Clearance Sign Plates (X = +-4.55m, Y = 6.54..7.64m)
    for sx_p in (-4.55, +4.55):
        add_box_g(bm, (sx_p, 7.09, z_sign - 0.04), (1.42, 1.12, 0.05), UV_QCVN_GALV_STEEL, M_STEEL)
        add_box_g(bm, (sx_p, 7.09, z_sign + 0.015), (1.34, 1.04, 0.04), (0.0, 0.0, 1.0, 1.0), M_YELLOW, skip_back=True)
        # Crisp dark QCVN inner border & clearance chevron bars
        add_box_g(bm, (sx_p, 7.53, zf_b), (1.16, 0.055, 0.016), (0.0, 0.0, 1.0, 1.0), M_DARK, skip_back=True)
        add_box_g(bm, (sx_p, 6.65, zf_b), (1.16, 0.055, 0.016), (0.0, 0.0, 1.0, 1.0), M_DARK, skip_back=True)
        add_box_g(bm, (sx_p, 7.22, zf_b), (0.74, 0.14, 0.016), (0.0, 0.0, 1.0, 1.0), M_DARK, skip_back=True)
        add_box_g(bm, (sx_p, 6.92, zf_b), (0.52, 0.12, 0.016), (0.0, 0.0, 1.0, 1.0), M_DARK, skip_back=True)

    # 4 overhead gooseneck lamp hoods illuminating the bridge portal at night
    for lx in (-4.55, -1.60, +1.60, +4.55):
        yt_l = _arch_top_y(lx)
        add_strut_g(bm, (lx, yt_l, +z_half), (lx, yt_l + 0.48, z_half + 0.65), 0.024, 4, UV_QCVN_GALV_STEEL, M_STEEL)
        add_box_g(bm, (lx, yt_l + 0.44, z_half + 0.72), (0.36, 0.14, 0.24), UV_QCVN_GALV_STEEL, M_DARK)

    obj = bm_to_object("Hero_LaNga_BridgePortal", bm, mats, smooth=False)

    bev = tku.apply_bevel_weighted_normals(obj, width_m=0.020, angle_limit_deg=35.0, min_edge_len_m=0.45, max_edge_count=28)
    ao = tku.bake_vertex_ao_and_dirt(obj, dirt_height_m=0.95, dirt_min=0.56, ao_samples=16, ao_dist_m=1.80, ao_strength=0.38)

    out_path = os.path.join(HEROES_DIR, "hero_langa_bridge_portal.glb")
    res = tku.export_toe3_glb([obj], out_path, tex_uri_map=TEX_URI_MAP_S16)
    patch_glb_materials(
        out_path,
        {
            "mat_langa_portal_steel": {"baseColorFactor": [0.78, 0.80, 0.82, 1.0], "roughnessFactor": 0.56, "metallicFactor": 0.28},
            "mat_langa_portal_concrete": {"baseColorFactor": [0.80, 0.79, 0.76, 1.0], "normalScale": 0.34},
            "mat_langa_portal_qcvn_blue": {"baseColorFactor": [0.030, 0.145, 0.360, 1.0], "roughnessFactor": 0.54, "metallicFactor": 0.06},
            "mat_langa_portal_qcvn_yellow": {"baseColorFactor": [0.66, 0.49, 0.04, 1.0], "roughnessFactor": 0.54, "metallicFactor": 0.05},
            "mat_langa_portal_qcvn_white": {"baseColorFactor": [0.64, 0.65, 0.63, 1.0], "roughnessFactor": 0.56, "metallicFactor": 0.04},
            "mat_langa_portal_dark_steel": {"baseColorFactor": [0.12, 0.15, 0.19, 1.0], "roughnessFactor": 0.58, "metallicFactor": 0.32},
        },
    )
    res["bytes"] = os.path.getsize(out_path)
    res["bevel"] = bev
    res["ao"] = ao
    print(f"  [BRIDGE_PORTAL] bev={bev} | ao={ao}")
    return res


# ===========================================================================
# 6. hero_langa_viewpoint_rest_pavilion.glb (16m x 11m x 5.4m, Y=0 ground, 1,600-2,600 tris)
# ===========================================================================
def build_06_hero_langa_viewpoint_rest_pavilion() -> dict:
    tku.clear_blender_scene()

    m_roof = tku.make_external_pbr_mat(
        "mat_langa_pavilion_tile_roof",
        albedo_path="vn_materials_roof_albedo.jpg",
        normal_path="vn_materials_roof_normal.png",
        orm_path="vn_materials_roof_orm.png",
        roughness=0.84,
        metallic=0.0,
        normal_strength=0.36,
    )
    m_plaza = tku.make_external_pbr_mat(
        "mat_langa_pavilion_stone_plaza",
        albedo_path="vn_km04_bridge_river_albedo.jpg",
        normal_path="vn_km04_bridge_river_normal.png",
        orm_path="vn_km04_bridge_river_orm.png",
        roughness=0.88,
        metallic=0.0,
        normal_strength=0.35,
    )
    m_wood = tku.make_external_pbr_mat(
        "mat_langa_pavilion_timber",
        albedo_path="vn_langa_raft_pbr_albedo.jpg",
        normal_path="vn_langa_raft_pbr_normal.png",
        roughness=0.82,
        metallic=0.0,
        normal_strength=0.35,
    )
    m_sc = tku.make_external_pbr_mat(
        "mat_langa_pavilion_cafe_stucco",
        albedo_path="vn_rev63_street_chaos_albedo.jpg",
        normal_path="vn_rev63_street_chaos_normal.png",
        roughness=0.84,
        metallic=0.0,
        normal_strength=0.34,
    )
    m_glass = tku.make_reflective_glass_mat(
        "mat_langa_pavilion_reflective_glass",
        tint=(0.09, 0.17, 0.21, 1.0),
        roughness=0.09,
        metallic=0.18,
    )
    mats = [m_roof, m_plaza, m_wood, m_sc, m_glass]
    M_ROOF, M_PLAZA, M_WOOD, M_SC, M_GLASS = 0, 1, 2, 3, 4

    bm = bmesh.new()

    # Exact footprint: W = 16.0m (X: -8.0..+8.0), D = 11.0m (Z: -5.5..+5.5), H = 5.4m (Y: 0..5.4)
    # Scenic lakeside viewing edge is along rear -Z (-5.5m); coach parking/approach is along front +Z (+5.5m)!
    y_plinth = 0.35

    # 1. Raised Stone/Concrete Lakeside Terrace Plinth (Y = 0.000..0.35 m) + Front Wide Entry Steps
    add_tiled_box_x(bm, (0.0, y_plinth * 0.5, -0.25), (15.80, y_plinth, 10.30), n_bays_x=4, uv_front=UV_BR_MOSS_CONC, mat_idx=M_PLAZA, uv_back=UV_BR_MOSS_CONC, uv_side=UV_BR_MOSS_CONC, uv_top=UV_BR_PLAZA_STONE, skip_bottom=True)
    # Wide 2-tier concrete access stairs along front +Z (+4.90..+5.50 m)
    add_tiled_box_x(bm, (1.50, 0.09, +5.25), (8.40, 0.18, 0.50), n_bays_x=3, uv_front=UV_BR_CLEAN_CONC, mat_idx=M_PLAZA, uv_top=UV_BR_PLAZA_STONE)
    add_tiled_box_x(bm, (1.50, 0.24, +4.98), (8.40, 0.14, 0.26), n_bays_x=3, uv_front=UV_BR_CLEAN_CONC, mat_idx=M_PLAZA, uv_top=UV_BR_PLAZA_STONE)

    # 2. Scenic Lakeside Wooden Viewing Balustrade Along Rear (-Z = -5.22m) & East Side (+X = +7.72m)!
    y_rail_top = y_plinth + 1.02
    # Rear lakeside balustrade spanning full 15.6m viewing deck (subdivided cleanly into 4 bays)
    add_tiled_box_x(bm, (0.0, y_rail_top, -5.22), (15.60, 0.09, 0.18), n_bays_x=4, uv_front=UV_RAFT_WOOD_BEAM, mat_idx=M_WOOD, skip_bottom=False)
    add_tiled_box_x(bm, (0.0, y_plinth + 0.56, -5.22), (15.60, 0.06, 0.08), n_bays_x=4, uv_front=UV_RAFT_WOOD_BEAM, mat_idx=M_WOOD, skip_bottom=False)
    add_tiled_box_x(bm, (0.0, y_plinth + 0.20, -5.22), (15.60, 0.06, 0.08), n_bays_x=4, uv_front=UV_RAFT_WOOD_BEAM, mat_idx=M_WOOD, skip_bottom=False)
    for px_r in (-7.68, -5.12, -2.56, 0.0, +2.56, +5.12, +7.68):
        add_box_g(bm, (px_r, y_plinth + 0.50, -5.22), (0.14, 1.00, 0.14), UV_RAFT_WOOD_BEAM, M_WOOD, skip_bottom=True)
    # Side balustrade returns along +X (Z = -5.22..+3.80) and -X rear bay (Z = -5.22..-1.20)
    add_tiled_box_z(bm, (+7.68, y_rail_top, -0.71), (0.18, 0.09, 9.02), n_bays_z=3, uv_side=UV_RAFT_WOOD_BEAM, mat_idx=M_WOOD, skip_bottom=False)
    add_tiled_box_z(bm, (+7.68, y_plinth + 0.56, -0.71), (0.08, 0.06, 9.02), n_bays_z=3, uv_side=UV_RAFT_WOOD_BEAM, mat_idx=M_WOOD, skip_bottom=False)
    for pz_r in (-2.90, -0.60, +1.70, +3.75):
        add_box_g(bm, (+7.68, y_plinth + 0.50, pz_r), (0.14, 1.00, 0.14), UV_RAFT_WOOD_BEAM, M_WOOD, skip_bottom=True)
    add_box_g(bm, (-7.68, y_rail_top, -3.20), (0.18, 0.09, 4.00), UV_RAFT_WOOD_BEAM, M_WOOD)
    add_box_g(bm, (-7.68, y_plinth + 0.56, -3.20), (0.08, 0.06, 4.00), UV_RAFT_WOOD_BEAM, M_WOOD)

    # 3. Pavilion Structural Columns (Stone Pedestals + Timber/Dark-Steel Shafts + Timber Knee Braces)
    y_eave = 3.45
    col_coords = [
        (-7.10, +3.90), (-2.35, +3.90), (+2.35, +3.90), (+7.10, +3.90),
        (-7.10, -4.25), (-2.35, -4.25), (+2.35, -4.25), (+7.10, -4.25),
        (-7.10, -0.20), (+7.10, -0.20),
    ]
    for (cx_c, cz_c) in col_coords:
        # Stone base pedestal (Y = 0.35..1.10 m)
        add_box_g(bm, (cx_c, y_plinth + 0.375, cz_c), (0.44, 0.75, 0.44), UV_BR_MOSS_CONC, M_PLAZA, skip_bottom=True)
        # Painted dark-steel/timber pavilion column rising to eave ring beam (Y = 1.10..3.45 m)
        add_cyl_g(bm, (cx_c, 2.275, cz_c), 0.14, 0.13, 2.35, axis_g="Y", segs=8, mat_idx=M_WOOD, uv_box=UV_RAFT_WOOD_BEAM, cap_bot=False)
        # Decorative diagonal timber eaves knee braces
        if abs(cx_c) < 6.5:
            add_strut_g(bm, (cx_c, 2.80, cz_c), (cx_c + 0.65, 3.35, cz_c), 0.055, 4, UV_RAFT_WOOD_BEAM, M_WOOD)
            add_strut_g(bm, (cx_c, 2.80, cz_c), (cx_c - 0.65, 3.35, cz_c), 0.055, 4, UV_RAFT_WOOD_BEAM, M_WOOD)

    # Perimeter timber/steel eave ring girders (Y = 3.30..3.52 m)
    for cz_b in (-4.25, +3.90):
        add_tiled_box_x(bm, (0.0, 3.41, cz_b), (14.60, 0.22, 0.24), n_bays_x=4, uv_front=UV_RAFT_WOOD_BEAM, mat_idx=M_WOOD, skip_bottom=False)
    for cx_b in (-7.10, +7.10):
        add_tiled_box_z(bm, (cx_b, 3.41, -0.175), (0.24, 0.22, 8.50), n_bays_z=3, uv_side=UV_RAFT_WOOD_BEAM, mat_idx=M_WOOD, skip_bottom=False)

    # 4. Iconic Vietnamese Tropical 4-Slope Hipped Clay-Tile Overhanging Roof (W = 16.0m, D = 10.6m, Y = 3.35..5.40 m!)
    # Hipped eaves rectangle: X in [-8.00..+8.00], Z in [-5.30..+5.10]; Ridge line: X in [-3.40..+3.40], Z = -0.10, Y = 5.40 m!
    rx0, rx1, rz = -3.40, +3.40, -0.10
    ex0, ex1, ez_f, ez_b = -8.00, +8.00, +5.10, -5.30
    y_ev = 3.36
    y_rd = 5.40
    r_th = 0.12

    # Front (+Z) & Rear (-Z) trapezoidal clay-tile slopes (subdivided into 3 X-bays for crisp tile density!)
    for (z_edge, flip_f) in ((ez_f, False), (ez_b, True)):
        for bi in range(3):
            t0, t1 = bi / 3.0, (bi + 1) / 3.0
            xa_e = ex0 + (ex1 - ex0) * t0
            xb_e = ex0 + (ex1 - ex0) * t1
            xa_r = rx0 + (rx1 - rx0) * t0
            xb_r = rx0 + (rx1 - rx0) * t1
            if not flip_f:
                add_quad_g(bm, (xa_e, y_ev, z_edge), (xb_e, y_ev, z_edge), (xb_r, y_rd, rz), (xa_r, y_rd, rz), UV_ROOF_CLAY_TILE, M_ROOF)
                add_quad_g(bm, (xa_r, y_rd - r_th, rz), (xb_r, y_rd - r_th, rz), (xb_e, y_ev - r_th, z_edge), (xa_e, y_ev - r_th, z_edge), UV_RAFT_WOOD_DECK, M_WOOD)
            else:
                add_quad_g(bm, (xb_e, y_ev, z_edge), (xa_e, y_ev, z_edge), (xa_r, y_rd, rz), (xb_r, y_rd, rz), UV_ROOF_CLAY_TILE, M_ROOF)
                add_quad_g(bm, (xb_r, y_rd - r_th, rz), (xa_r, y_rd - r_th, rz), (xa_e, y_ev - r_th, z_edge), (xb_e, y_ev - r_th, z_edge), UV_RAFT_WOOD_DECK, M_WOOD)
    # Left (-X) & Right (+X) triangular hip roof slopes + underside wood ceiling
    add_tri_g(bm, (ex0, y_ev, ez_b), (ex0, y_ev, ez_f), (rx0, y_rd, rz), UV_ROOF_CLAY_TILE, M_ROOF)
    add_tri_g(bm, (ex0, y_ev - r_th, ez_f), (ex0, y_ev - r_th, ez_b), (rx0, y_rd - r_th, rz), UV_RAFT_WOOD_DECK, M_WOOD)
    add_tri_g(bm, (ex1, y_ev, ez_f), (ex1, y_ev, ez_b), (rx1, y_rd, rz), UV_ROOF_CLAY_TILE, M_ROOF)
    add_tri_g(bm, (ex1, y_ev - r_th, ez_b), (ex1, y_ev - r_th, ez_f), (rx1, y_rd - r_th, rz), UV_RAFT_WOOD_DECK, M_WOOD)

    # Dark clay/steel ridge cap & 4 hip ridge spine beams + perimeter eaves fascia trim
    add_box_g(bm, (0.0, y_rd + 0.04, rz), (rx1 - rx0 + 0.16, 0.14, 0.20), UV_ROOF_DARK_STEEL, M_ROOF)
    for (hx_e, hz_e, hx_r) in ((ex0, ez_f, rx0), (ex0, ez_b, rx0), (ex1, ez_f, rx1), (ex1, ez_b, rx1)):
        add_strut_g(bm, (hx_e, y_ev + 0.02, hz_e), (hx_r, y_rd + 0.02, rz), 0.065, 4, UV_ROOF_DARK_STEEL, M_ROOF)
    add_tiled_box_x(bm, (0.0, y_ev - 0.05, ez_f), (16.00, 0.16, 0.08), n_bays_x=4, uv_front=UV_RAFT_WOOD_BEAM, mat_idx=M_WOOD, skip_bottom=False)
    add_tiled_box_x(bm, (0.0, y_ev - 0.05, ez_b), (16.00, 0.16, 0.08), n_bays_x=4, uv_front=UV_RAFT_WOOD_BEAM, mat_idx=M_WOOD, skip_bottom=False)
    add_tiled_box_z(bm, (ex0, y_ev - 0.05, rz), (0.08, 0.16, ez_f - ez_b), n_bays_z=3, uv_side=UV_RAFT_WOOD_BEAM, mat_idx=M_WOOD, skip_bottom=False)
    add_tiled_box_z(bm, (ex1, y_ev - 0.05, rz), (0.08, 0.16, ez_f - ez_b), n_bays_z=3, uv_side=UV_RAFT_WOOD_BEAM, mat_idx=M_WOOD, skip_bottom=False)

    # Neutral dark-teal roadside viewpoint signboard on front roof eave (0 real brands!)
    add_tiled_box_x(bm, (0.0, 3.24, ez_f + 0.06), (7.60, 0.68, 0.12), n_bays_x=2, uv_front=UV_SC_SIGN_TEAL, mat_idx=M_SC, uv_back=UV_RAFT_WOOD_BEAM, skip_bottom=False)

    # 5. Enclosed Driver Refreshment & Cafe Counter Wing (Left Bay: X in [-6.85..-1.45], Z in [-1.55..+3.55], Y = 0.35..3.32 m)
    cf_cx, cf_cz = -4.15, +1.00
    cf_w, cf_d, cf_h = 5.40, 5.10, 2.95
    add_box_g(bm, (cf_cx, y_plinth + cf_h * 0.5, cf_cz), (cf_w, cf_h, cf_d), UV_SC_STUCCO_OCHRE, M_SC, uv_back=UV_SC_STUCCO_OCHRE, uv_side=UV_SC_STUCCO_OCHRE, uv_top=UV_ROOF_PLASTER, skip_bottom=True)
    # Ceramic tile dado base along cafe exterior
    add_box_g(bm, (cf_cx, y_plinth + 0.42, cf_cz), (cf_w + 0.06, 0.84, cf_d + 0.06), UV_SC_TILE_DADO, M_SC, skip_bottom=True)
    # True 3D Recessed Reflective-Glass Cafe Storefront Windows (+Z approach & +X viewing terrace serving window & -Z lakeside window!)
    tku.build_recessed_window_cutout(
        bm, center_g=(-4.15, y_plinth + 1.65, +3.55), width_m=3.10, height_m=1.45, depth_m=0.16,
        facing="+Z", mat_wall_idx=M_SC, mat_frame_idx=M_ROOF, mat_glass_idx=M_GLASS,
        uv_jamb=UV_SC_STUCCO_SAGE, uv_frame=UV_ROOF_DARK_STEEL, uv_sill=UV_BR_CLEAN_CONC, mullions=2,
    )
    tku.build_recessed_window_cutout(
        bm, center_g=(-1.45, y_plinth + 1.68, +1.00), width_m=2.70, height_m=1.35, depth_m=0.16,
        facing="+X", mat_wall_idx=M_SC, mat_frame_idx=M_ROOF, mat_glass_idx=M_GLASS,
        uv_jamb=UV_SC_STUCCO_SAGE, uv_frame=UV_ROOF_DARK_STEEL, uv_sill=UV_RAFT_WOOD_BEAM, mullions=1,
    )
    tku.build_recessed_window_cutout(
        bm, center_g=(-4.15, y_plinth + 1.65, -1.55), width_m=2.40, height_m=1.35, depth_m=0.16,
        facing="-Z", mat_wall_idx=M_SC, mat_frame_idx=M_ROOF, mat_glass_idx=M_GLASS,
        uv_jamb=UV_SC_STUCCO_SAGE, uv_frame=UV_ROOF_DARK_STEEL, uv_sill=UV_BR_CLEAN_CONC, mullions=1,
    )
    # Serving timber bar counter projecting onto the open viewing terrace (+X face of cafe wing)
    add_box_g(bm, (-1.02, y_plinth + 0.50, +1.00), (0.82, 1.00, 3.20), UV_RAFT_WOOD_DECK, M_WOOD, uv_top=UV_RAFT_WOOD_DECK, skip_bottom=True)

    # 6. THREE Shaded Outdoor Lakeside Wooden Picnic Table & Bench Sets (Scenic East Bay X in [+0.8..+6.4])
    for (tx, tz) in ((+2.10, -2.55), (+5.20, -2.55), (+3.65, +1.25)):
        # Tabletop (W=1.90, D=0.84, Y = y_plinth + 0.74m)
        add_box_g(bm, (tx, y_plinth + 0.74, tz), (1.90, 0.07, 0.84), UV_RAFT_WOOD_DECK, M_WOOD)
        # Twin side benches (Y = y_plinth + 0.44m)
        for sb in (-0.68, +0.68):
            add_box_g(bm, (tx, y_plinth + 0.44, tz + sb), (1.90, 0.06, 0.34), UV_RAFT_WOOD_DECK, M_WOOD)
        # Twin wooden A-frame leg supports & bottom cross-ties
        for lx in (-0.66, +0.66):
            add_box_g(bm, (tx + lx, y_plinth + 0.22, tz), (0.08, 0.08, 1.50), UV_RAFT_WOOD_BEAM, M_WOOD)
            add_strut_g(bm, (tx + lx, y_plinth + 0.02, tz - 0.54), (tx + lx, y_plinth + 0.72, tz - 0.24), 0.045, 4, UV_RAFT_WOOD_BEAM, M_WOOD)
            add_strut_g(bm, (tx + lx, y_plinth + 0.02, tz + 0.54), (tx + lx, y_plinth + 0.72, tz + 0.24), 0.045, 4, UV_RAFT_WOOD_BEAM, M_WOOD)

    # 2 decorative terracotta planters flanking the wide front entrance stairs
    for px_p in (-2.95, +6.05):
        add_cyl_g(bm, (px_p, y_plinth + 0.30, +4.45), 0.26, 0.36, 0.60, axis_g="Y", segs=8, mat_idx=M_SC, uv_box=UV_SC_CLAY_POT, cap_bot=False)

    obj = bm_to_object("Hero_LaNga_ViewpointRestPavilion", bm, mats, smooth=False)

    bev = tku.apply_bevel_weighted_normals(obj, width_m=0.020, angle_limit_deg=35.0, min_edge_len_m=0.40, max_edge_count=72)
    ao = tku.bake_vertex_ao_and_dirt(obj, dirt_height_m=0.85, dirt_min=0.58, ao_samples=16, ao_dist_m=2.10, ao_strength=0.40)

    out_path = os.path.join(HEROES_DIR, "hero_langa_viewpoint_rest_pavilion.glb")
    res = tku.export_toe3_glb([obj], out_path, tex_uri_map=TEX_URI_MAP_S16)
    patch_glb_materials(
        out_path,
        {
            "mat_langa_pavilion_tile_roof": {"baseColorFactor": [0.82, 0.80, 0.78, 1.0], "normalScale": 0.36},
            "mat_langa_pavilion_stone_plaza": {"baseColorFactor": [0.80, 0.79, 0.77, 1.0], "normalScale": 0.35},
            "mat_langa_pavilion_timber": {"baseColorFactor": [0.84, 0.82, 0.80, 1.0], "roughnessFactor": 0.82, "normalScale": 0.35},
            "mat_langa_pavilion_cafe_stucco": {"baseColorFactor": [0.82, 0.81, 0.78, 1.0], "roughnessFactor": 0.84, "normalScale": 0.34},
            "mat_langa_pavilion_reflective_glass": {"baseColorFactor": [0.09, 0.17, 0.21, 1.0], "roughnessFactor": 0.09, "metallicFactor": 0.18},
        },
    )
    res["bytes"] = os.path.getsize(out_path)
    res["bevel"] = bev
    res["ao"] = ao
    print(f"  [VIEWPOINT_PAVILION] bev={bev} | ao={ao}")
    return res


# ===========================================================================
# CYCLES 1920x1080 QA CONTACT SHEET (6 STAGE-16 GLBs + BOAT CLOSE-UP + TIGHTENED RUBBER TREE)
# ===========================================================================
def render_qa_contact_sheet(out_png: str) -> None:
    """Re-import all 6 Stage-16 GLBs + tightened tree_vn_rubber_single and render crisp 2x4 1920x1080 Cycles sheet."""
    entries = [
        {"path": os.path.join(HEROES_DIR,  "hero_langa_floating_raft_house.glb"),     "az": -54.0, "el": 18.0, "dist": 1.50, "water_z": 0.0,   "ground": (0.08, 0.17, 0.15), "rough": 0.14},
        {"path": os.path.join(MODULAR_DIR, "kit_vn_langa_raft_cluster_3u.glb"),       "az": -52.0, "el": 22.0, "dist": 1.48, "water_z": 0.0,   "ground": (0.08, 0.17, 0.15), "rough": 0.14},
        {"path": os.path.join(HEROES_DIR,  "hero_langa_fishing_boat.glb"),            "az": 135.0, "el": 16.0, "dist": 1.48, "water_z": 0.0,   "ground": (0.08, 0.18, 0.16), "rough": 0.12},
        {"path": os.path.join(HEROES_DIR,  "hero_langa_fishing_boat.glb"),            "az": -38.0, "el": 14.0, "dist": 1.15, "water_z": 0.0,   "ground": (0.08, 0.18, 0.16), "rough": 0.12},
        {"path": os.path.join(MODULAR_DIR, "kit_vn_langa_old_bridge_span.glb"),       "az": -34.0, "el": 14.0, "dist": 1.38, "water_z": -10.0, "ground": (0.08, 0.17, 0.15), "rough": 0.14},
        {"path": os.path.join(HEROES_DIR,  "hero_langa_bridge_portal.glb"),           "az": -62.0, "el": 14.0, "dist": 1.50, "water_z": -0.01, "ground": (0.16, 0.16, 0.17), "rough": 0.85},
        {"path": os.path.join(HEROES_DIR,  "hero_langa_viewpoint_rest_pavilion.glb"), "az": -50.0, "el": 17.0, "dist": 1.52, "water_z": -0.01, "ground": (0.24, 0.18, 0.12), "rough": 0.88},
        {"path": os.path.join(FOLIAGE_DIR, "tree_vn_rubber_single.glb"),              "az": -55.0, "el": 11.0, "dist": 1.42, "water_z": -0.01, "ground": (0.28, 0.15, 0.09), "rough": 0.88},
    ]

    tile_w, tile_h = 480, 540
    cols, rows = 4, 2
    canvas = np.zeros((rows * tile_h, cols * tile_w, 4), dtype=np.float32)

    tmp_dir = tempfile.mkdtemp(prefix="bsvn_s16_qa_")
    try:
        for idx, ent in enumerate(entries):
            tku.clear_blender_scene()
            scene = bpy.context.scene
            scene.render.engine = "CYCLES"
            scene.cycles.device = "CPU"
            scene.cycles.samples = 24
            scene.cycles.use_denoising = True
            scene.cycles.transparent_max_bounces = 12
            scene.render.resolution_x = tile_w
            scene.render.resolution_y = tile_h
            scene.render.resolution_percentage = 100
            scene.render.image_settings.file_format = "PNG"
            scene.render.image_settings.color_mode = "RGBA"
            scene.view_settings.view_transform = "AgX"
            try:
                scene.view_settings.look = "AgX - Medium High Contrast"
            except Exception:
                pass
            scene.view_settings.exposure = -0.35

            if scene.world is None:
                scene.world = bpy.data.worlds.new("QA_LaNga_World")
            w = scene.world
            if w.node_tree is None:
                w.use_nodes = True
            wnt = w.node_tree
            wnt.nodes.clear()
            w_out = wnt.nodes.new("ShaderNodeOutputWorld")
            w_bg = wnt.nodes.new("ShaderNodeBackground")
            w_sky = wnt.nodes.new("ShaderNodeTexSky")
            try:
                w_sky.sky_type = "NISHITA"
                w_sky.sun_disc = False
                w_sky.sun_elevation = math.radians(34.0)
                w_sky.sun_rotation = math.radians(-40.0)
                w_sky.air_density = 1.2
                w_sky.dust_density = 1.3
            except Exception:
                pass
            w_bg.inputs["Strength"].default_value = 0.30
            wnt.links.new(w_sky.outputs["Color"], w_bg.inputs["Color"])
            wnt.links.new(w_bg.outputs["Background"], w_out.inputs["Surface"])

            bpy.ops.import_scene.gltf(filepath=ent["path"])
            imp_meshes = [o for o in bpy.data.objects if o.type == "MESH"]

            # Match Godot alphaMode=MASK (alphaCutoff=0.45) cleanly in Cycles foliage preview!
            for mat in bpy.data.materials:
                if mat.node_tree is None:
                    continue
                nt_m = mat.node_tree
                bsdf = next((n for n in nt_m.nodes if n.type == "BSDF_PRINCIPLED"), None)
                if bsdf and "canopy_mask" in mat.name and bsdf.inputs["Alpha"].is_linked:
                    src_sock = bsdf.inputs["Alpha"].links[0].from_socket
                    for lk in list(bsdf.inputs["Alpha"].links):
                        nt_m.links.remove(lk)
                    gt = nt_m.nodes.new("ShaderNodeMath")
                    gt.operation = "GREATER_THAN"
                    gt.inputs[1].default_value = 0.45
                    nt_m.links.new(src_sock, gt.inputs[0])
                    nt_m.links.new(gt.outputs["Value"], bsdf.inputs["Alpha"])

            xs, ys, zs = [], [], []
            for o in imp_meshes:
                for v in o.data.vertices:
                    wc = o.matrix_world @ v.co
                    xs.append(wc.x)
                    ys.append(wc.y)
                    zs.append(wc.z)
            cx = 0.5 * (min(xs) + max(xs))
            cy = 0.5 * (min(ys) + max(ys))
            z_lo = max(min(zs), ent["water_z"])
            cz = 0.5 * (z_lo + max(zs))
            span = max(max(xs) - min(xs), max(ys) - min(ys), max(zs) - z_lo)

            bpy.ops.mesh.primitive_plane_add(size=max(80.0, span * 6.0), location=(cx, cy, ent["water_z"]))
            floor = bpy.context.active_object
            fmat = bpy.data.materials.new("QA_FloorWater")
            if fmat.node_tree is None:
                fmat.use_nodes = True
            fbsdf = fmat.node_tree.nodes.get("Principled BSDF")
            gcol = ent["ground"]
            fbsdf.inputs["Base Color"].default_value = (gcol[0], gcol[1], gcol[2], 1.0)
            fbsdf.inputs["Roughness"].default_value = ent["rough"]
            floor.data.materials.append(fmat)

            sun_d = bpy.data.lights.new("QA_Sun", type="SUN")
            sun_d.energy = 3.2
            sun_d.angle = math.radians(1.6)
            sun_d.color = (1.0, 0.96, 0.90)
            sun_o = bpy.data.objects.new("QA_Sun", sun_d)
            bpy.context.collection.objects.link(sun_o)
            sun_o.rotation_euler = Euler((math.radians(44.0), math.radians(14.0), math.radians(-38.0)), "XYZ")

            cam_d = bpy.data.cameras.new("QA_Cam")
            cam_d.lens = 45.0
            cam_o = bpy.data.objects.new("QA_Cam", cam_d)
            bpy.context.collection.objects.link(cam_o)
            scene.camera = cam_o

            az = math.radians(ent["az"])
            el = math.radians(ent["el"])
            dist = span * ent["dist"]
            target = Vector((cx, cy, cz))
            cam_pos = target + Vector((
                dist * math.cos(el) * math.cos(az),
                dist * math.cos(el) * math.sin(az),
                dist * math.sin(el),
            ))
            cam_o.location = cam_pos
            cam_o.rotation_euler = (target - cam_pos).to_track_quat("-Z", "Y").to_euler()

            tile_fp = os.path.join(tmp_dir, f"tile_{idx}.png")
            scene.render.filepath = tile_fp
            bpy.ops.render.render(write_still=True)

            img = bpy.data.images.load(tile_fp)
            px = np.array(img.pixels[:], dtype=np.float32).reshape((tile_h, tile_w, 4))
            r_idx = idx // cols
            c_idx = idx % cols
            y0 = (rows - 1 - r_idx) * tile_h
            x0 = c_idx * tile_w
            canvas[y0:y0 + tile_h, x0:x0 + tile_w, :] = px
            bpy.data.images.remove(img)

        for r in range(1, rows):
            canvas[r * tile_h - 2:r * tile_h + 2, :, :3] = 0.08
        for c in range(1, cols):
            canvas[:, c * tile_w - 2:c * tile_w + 2, :3] = 0.08

        os.makedirs(os.path.dirname(out_png), exist_ok=True)
        out_img = bpy.data.images.new("QA_S16_ContactSheet", width=cols * tile_w, height=rows * tile_h, alpha=True)
        out_img.pixels.foreach_set(canvas.ravel())
        out_img.filepath_raw = out_png
        out_img.file_format = "PNG"
        out_img.save()
        bpy.data.images.remove(out_img)
        print(f"[QA SHEET] Saved 1920x1080 Cycles contact sheet -> {out_png}")
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)


# ===========================================================================
# MAIN ENTRYPOINT
# ===========================================================================
def main() -> int:
    print("=== BUILDING STAGE 16 (v0.2.17 — seg_03_ql20_langa Km 02: Cau La Nga & Lang Be Ho Tri An) (+6 GLBs) ===")
    only_set = None
    for idx, arg in enumerate(sys.argv):
        if arg == "--only" and idx + 1 < len(sys.argv):
            only_set = {tok.strip().lower() for tok in sys.argv[idx + 1].split(",") if tok.strip()}
        elif arg.startswith("--only="):
            only_set = {tok.strip().lower() for tok in arg.split("=", 1)[1].split(",") if tok.strip()}

    builders = [
        ("raft_house", build_01_hero_langa_floating_raft_house),
        ("raft_cluster", build_02_kit_vn_langa_raft_cluster_3u),
        ("boat", build_03_hero_langa_fishing_boat),
        ("old_bridge", build_04_kit_vn_langa_old_bridge_span),
        ("portal", build_05_hero_langa_bridge_portal),
        ("pavilion", build_06_hero_langa_viewpoint_rest_pavilion),
    ]
    results = []
    for key, fn in builders:
        if only_set is None or key in only_set:
            results.append(fn())
    tku.clear_blender_scene()

    tot_tris = sum(r["tris"] for r in results)
    tot_kb = sum(r["bytes"] for r in results) / 1024.0
    print(f"\n=== STAGE 16 SUMMARY: {len(results)}/{len(builders)} GLBs | Total Tris={tot_tris:,d} | Disk={tot_kb:.1f} KB ({tot_kb/1024:.2f} MB) ===")
    for r in results:
        ax, ay, az = r["aabb"]["x"], r["aabb"]["y"], r["aabb"]["z"]
        print(
            f"  {os.path.basename(r['path']):40s} | tris={r['tris']:4d} | {r['bytes']/1024:5.1f} KB | "
            f"W={ax[1]-ax[0]:5.2f} H={ay[1]-ay[0]:5.2f} D={az[1]-az[0]:5.2f} | "
            f"X={ax} Y={ay} Z={az} | COLOR_0={r['color_0_luma']}"
        )

    if "--skip-qa-render" not in sys.argv and only_set is None:
        render_qa_contact_sheet(QA_SHEET_PATH)

    return 0


if __name__ == "__main__":
    sys.exit(main())
