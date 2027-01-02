#!/usr/bin/env python3
"""Stage 19 (v0.2.22 -- seg_04_tanphu_madagui Km 02: Ranh Gioi Lam Dong, Tram Xang Madagui,
Cong Rung Sinh Thai Madagui, Tram Dung Chan Madagui, Tall Bamboo & Highland Rainforest Canopy)
Blender 5.3 Asset Kit Builder (6 GLBs, +0 new PBR textures -- strictly reuses existing 70 World VN PBRs).

Authority: ADR-0008 Rev 6.1-6.5 & ADR-0006 (100% original IP, 0 real brands, 0 political/religious symbols).
Runs headless in Blender 5.3 CLI:
  "C:\\Program Files\\Blender Foundation\\Blender 5.3\\blender.exe" --background --python ^
      tools/blender/world_vn/build_seg04_km02_madagui_kit.py

Deliverables (6 Stage-19 GLBs, external ../textures/ URIs, Rev 6.2/6.4/6.5 calibrated):
  1. assets/world_vn/heroes/hero_madagui_lamdong_border_gantry.glb (1,500-2,100 tris, clear_W>=15.20m, Y>=6.45m)
  2. assets/world_vn/heroes/hero_madagui_fuel_station.glb          (2,200-3,000 tris, 24x15m, clear Z=[+3.0..+7.2], Y>=6.05m)
  3. assets/world_vn/heroes/hero_madagui_eco_forest_gate.glb       (1,800-2,600 tris, 18x6x7.8m, arch |X|<=4.8m, Y>=5.30m)
  4. assets/world_vn/heroes/hero_madagui_rest_stop.glb             (2,400-3,200 tris, 28x15.5m, open bay |X|<=12.2, Z=[0..7.5], Y>=6.15m)
  5. assets/world_vn/foliage/tree_vn_bamboo_clump_tall.glb         (450-650 tris, H~13.5m, W~7.5m, y_min=-0.30m)
  6. assets/world_vn/foliage/forest_vn_rainforest_canopy_3t.glb    (720-920 tris, 14x12m, 10/14/17.5m tiers, y_min=-0.35m)

Plus 1920x1080 Cycles backface-culled QA sheets strictly in gitignored _staging/blender_qa/seg04_km02/:
  _staging/blender_qa/seg04_km02/seg04_km02_madagui_kit_qa.png
  _staging/blender_qa/seg04_km02/seg04_km02_backface_upward_qa.png
  _staging/blender_qa/seg04_km02/seg04_km02_foliage_detail_qa.png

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
from mathutils import Euler, Vector

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
if SCRIPT_DIR not in sys.path:
    sys.path.insert(0, SCRIPT_DIR)

import toe3_kit_utils as tku

HEROES_DIR = os.path.join(tku.WORLD_VN_DIR, "heroes")
FOLIAGE_DIR = tku.FOLIAGE_DIR
QA_S19_DIR = os.path.join(tku.REPO_ROOT, "_staging", "blender_qa", "seg04_km02")

QA_KIT_SHEET = os.path.join(QA_S19_DIR, "seg04_km02_madagui_kit_qa.png")
QA_BACKFACE_SHEET = os.path.join(QA_S19_DIR, "seg04_km02_backface_upward_qa.png")
QA_FOLIAGE_SHEET = os.path.join(QA_S19_DIR, "seg04_km02_foliage_detail_qa.png")

os.makedirs(HEROES_DIR, exist_ok=True)
os.makedirs(FOLIAGE_DIR, exist_ok=True)
os.makedirs(QA_S19_DIR, exist_ok=True)


# ===========================================================================
# VERIFIED UV REGIONS ON EXISTING assets/world_vn/textures/ (+0 NEW PBRs!)
# Blender UV Space: v=0.0 bottom, v=1.0 top
# ===========================================================================
# 1. vn_foliage_atlas_rgba.png (1024x1024 RGBA)
UV_FOL_LEAF_A_TIGHT     = (0.0352, 0.5547, 0.4688, 0.9346)  # Upper-left dense tropical broadleaf spray
UV_FOL_FROND_TR         = (0.5303, 0.5527, 0.9707, 0.9395)  # Upper-right airy feathery bamboo/fern fronds
UV_FOL_LEAF_B_TIGHT     = (0.5654, 0.0352, 0.9453, 0.4688)  # Lower-right elongated highland leaf spray

# 2. vn_foliage_bark_albedo.jpg (512x512) + normal (256x256)
UV_BARK_RAINFOREST      = (0.025, 0.020, 0.475, 0.980)      # Left half: deep mossy rainforest hardwood bark
UV_BAMBOO_CULM_NODES    = (0.525, 0.020, 0.975, 0.980)      # Right half: natural ringed bamboo culm internodes

# 3. vn_langa_raft_pbr_albedo.jpg (512x512) + normal (512x512)
UV_TIMBER_DARK_PLANK    = (0.020, 0.520, 0.480, 0.980)      # Top-left: rich weathered dark highland timber
UV_TIMBER_DARK_BEAM     = (0.040, 0.560, 0.460, 0.720)      # Horizontal timber beam crop
UV_TIMBER_CARVED_PANEL  = (0.040, 0.740, 0.460, 0.960)      # Rich planked timber sign face

# 4. vn_dabachong_granite_albedo.jpg (1024x1024) + normal (256x256)
UV_GRANITE_FULL         = (0.020, 0.020, 0.980, 0.980)
UV_GRANITE_HALF         = (0.040, 0.040, 0.520, 0.960)

# 5. vn_rev63_riverbank_stone_albedo.jpg (512x512) + normal (512x512)
UV_DRYSTONE_FULL        = (0.020, 0.020, 0.980, 0.980)

# 6. vn_materials_roof_albedo.jpg (1024x1024) + normal + orm
UV_ROOF_PLASTER         = (0.015, 0.515, 0.485, 0.985)
UV_ROOF_CLAY_TILE       = (0.515, 0.515, 0.985, 0.985)
UV_ROOF_GREEN_CORR      = (0.014, 0.014, 0.236, 0.486)
UV_ROOF_ZINC_CORR       = (0.264, 0.014, 0.486, 0.486)
UV_ROOF_OLIVE_CONC      = (0.515, 0.265, 0.985, 0.485)
UV_ROOF_DARK_STEEL      = (0.520, 0.020, 0.980, 0.230)

# 7. vn_rev63_street_chaos_albedo.jpg (1024x1024) + normal (512x512)
UV_SC_RUST_TIN          = (0.012, 0.762, 0.238, 0.988)
UV_SC_BLUE_TIN          = (0.262, 0.762, 0.488, 0.988)
UV_SC_RED_TIN           = (0.512, 0.762, 0.738, 0.988)
UV_SC_SHUTTER           = (0.012, 0.512, 0.238, 0.738)
UV_SC_AC_FAN            = (0.506, 0.516, 0.630, 0.734)
UV_SC_LOUVER            = (0.642, 0.522, 0.736, 0.728)
UV_SC_INOX_TANK         = (0.762, 0.512, 0.988, 0.738)
UV_SC_STUCCO_OCHRE      = (0.012, 0.262, 0.238, 0.488)
UV_SC_STUCCO_SAGE       = (0.262, 0.262, 0.488, 0.488)
UV_SC_STUCCO_TERRA      = (0.512, 0.262, 0.738, 0.488)
UV_SC_TILE_DADO         = (0.762, 0.262, 0.988, 0.488)
UV_SC_SIGN_TEAL         = (0.012, 0.132, 0.238, 0.238)
UV_SC_SIGN_RED          = (0.012, 0.012, 0.238, 0.118)
UV_SC_CONC_GREY         = (0.385, 0.012, 0.488, 0.238)
UV_SC_ORANGE_BAND       = (0.768, 0.134, 0.984, 0.236)
UV_SC_BUMPER_YB         = (0.762, 0.012, 0.988, 0.118)
UV_SC_CLAY_POT          = (0.262, 0.018, 0.365, 0.234)

# 8. vn_km04_bridge_river_albedo.jpg (1024x1024) + normal + orm
UV_BR_MOSS_CONC         = (0.015, 0.515, 0.485, 0.985)
UV_BR_CLEAN_CONC        = (0.015, 0.650, 0.485, 0.985)
UV_BR_PLAZA_STONE       = (0.515, 0.515, 0.985, 0.985)
UV_BR_TEAL_CORR         = (0.015, 0.265, 0.485, 0.485)
UV_BR_DARK_STEEL        = (0.525, 0.275, 0.975, 0.475)
UV_BR_OCHRE_CONC        = (0.015, 0.025, 0.485, 0.230)
UV_BR_ORANGE_ENAMEL     = (0.535, 0.035, 0.965, 0.215)

# 9. vn_bonnuoc_architectural_trim_albedo.jpg (512x512)
UV_TRIM_WHITE_CONC      = (0.010, 0.834, 0.990, 0.990)
UV_TRIM_NAVY_ALU        = (0.010, 0.510, 0.990, 0.742)
UV_TRIM_FLUTED_SILV     = (0.010, 0.264, 0.990, 0.476)
UV_TRIM_CREAM           = (0.010, 0.134, 0.990, 0.234)
UV_TRIM_REDWHITE_CURB   = (0.010, 0.055, 0.990, 0.125)
UV_TRIM_PLINTH          = (0.010, 0.004, 0.990, 0.048)

# 10. vn_bonnuoc_qcvn_signs_albedo.jpg (STRICTLY bottom-right riveted galvanized steel ONLY -- 0 text!)
UV_QCVN_GALV_STEEL      = (0.520, 0.020, 0.980, 0.480)

TEX_URI_MAP_S19 = {
    "vn_foliage_atlas_rgba.png":                "../textures/vn_foliage_atlas_rgba.png",
    "vn_foliage_bark_albedo.jpg":               "../textures/vn_foliage_bark_albedo.jpg",
    "vn_foliage_bark_normal.png":               "../textures/vn_foliage_bark_normal.png",
    "vn_langa_raft_pbr_albedo.jpg":             "../textures/vn_langa_raft_pbr_albedo.jpg",
    "vn_langa_raft_pbr_normal.png":             "../textures/vn_langa_raft_pbr_normal.png",
    "vn_dabachong_granite_albedo.jpg":          "../textures/vn_dabachong_granite_albedo.jpg",
    "vn_dabachong_granite_normal.png":          "../textures/vn_dabachong_granite_normal.png",
    "vn_rev63_riverbank_stone_albedo.jpg":      "../textures/vn_rev63_riverbank_stone_albedo.jpg",
    "vn_rev63_riverbank_stone_normal.png":      "../textures/vn_rev63_riverbank_stone_normal.png",
    "vn_materials_roof_albedo.jpg":             "../textures/vn_materials_roof_albedo.jpg",
    "vn_materials_roof_normal.png":             "../textures/vn_materials_roof_normal.png",
    "vn_materials_roof_orm.png":                "../textures/vn_materials_roof_orm.png",
    "vn_rev63_street_chaos_albedo.jpg":         "../textures/vn_rev63_street_chaos_albedo.jpg",
    "vn_rev63_street_chaos_normal.png":         "../textures/vn_rev63_street_chaos_normal.png",
    "vn_km04_bridge_river_albedo.jpg":          "../textures/vn_km04_bridge_river_albedo.jpg",
    "vn_km04_bridge_river_normal.png":          "../textures/vn_km04_bridge_river_normal.png",
    "vn_km04_bridge_river_orm.png":             "../textures/vn_km04_bridge_river_orm.png",
    "vn_bonnuoc_architectural_trim_albedo.jpg": "../textures/vn_bonnuoc_architectural_trim_albedo.jpg",
    "vn_bonnuoc_qcvn_signs_albedo.jpg":         "../textures/vn_bonnuoc_qcvn_signs_albedo.jpg",
}


# ===========================================================================
# SHARED BMESH, MATERIAL & GLB CALIBRATION HELPERS (ADR-0008 REV 6.2/6.4/6.5)
# ===========================================================================

def make_untextured_mat(name: str, rgb_lin, roughness: float = 0.72, metallic: float = 0.0):
    """Create a Rev 6.2-compliant untextured PBR material (max linear <= 0.68, roughness >= 0.45)."""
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
    bsdf.inputs["Roughness"].default_value = max(0.45, float(roughness))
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


def add_tapered_frustum_g(
    bm, cx: float, cz: float, y0: float, y1: float,
    w_bot: float, d_bot: float, w_top: float, d_top: float,
    uv_side, mat_idx: int = 0, uv_top=None, skip_bottom: bool = True, skip_top: bool = False,
):
    """Tapered 4-sided stone pylon frustum with crisp outward normals and clean vertical UVs."""
    hwb, hdb = w_bot * 0.5, d_bot * 0.5
    hwt, hdt = w_top * 0.5, d_top * 0.5
    b_fl = (cx - hwb, y0, cz + hdb)
    b_fr = (cx + hwb, y0, cz + hdb)
    b_br = (cx + hwb, y0, cz - hdb)
    b_bl = (cx - hwb, y0, cz - hdb)
    t_fl = (cx - hwt, y1, cz + hdt)
    t_fr = (cx + hwt, y1, cz + hdt)
    t_br = (cx + hwt, y1, cz - hdt)
    t_bl = (cx - hwt, y1, cz - hdt)
    add_quad_g(bm, b_fl, b_fr, t_fr, t_fl, uv_side, mat_idx)
    add_quad_g(bm, b_br, b_bl, t_bl, t_br, uv_side, mat_idx)
    add_quad_g(bm, b_fr, b_br, t_br, t_fr, uv_side, mat_idx)
    add_quad_g(bm, b_bl, b_fl, t_fl, t_bl, uv_side, mat_idx)
    if not skip_top:
        add_quad_g(bm, t_fl, t_fr, t_br, t_bl, uv_top or uv_side, mat_idx)
    if not skip_bottom:
        add_quad_g(bm, b_bl, b_br, b_fr, b_fl, uv_top or uv_side, mat_idx)


def add_tiled_box_x(
    bm, center_g, size_g, n_bays_x: int, uv_front, mat_idx: int = 0,
    uv_back=None, uv_side=None, uv_top=None, uv_bottom=None, skip_bottom: bool = True,
):
    cx, cy, cz = center_g
    w, h, d = size_g
    nb = max(1, int(n_bays_x))
    bw = w / float(nb)
    x0 = cx - w * 0.5
    for bi in range(nb):
        add_box_g(
            bm, (x0 + (bi + 0.5) * bw, cy, cz), (bw, h, d),
            uv_front, mat_idx=mat_idx,
            uv_back=uv_back or uv_front, uv_side=uv_side or uv_front,
            uv_top=uv_top or uv_front, uv_bottom=uv_bottom or uv_top or uv_front,
            skip_left=(bi > 0), skip_right=(bi < nb - 1), skip_bottom=skip_bottom,
        )


def add_tiled_box_z(
    bm, center_g, size_g, n_bays_z: int, uv_side, mat_idx: int = 0,
    uv_top=None, uv_end=None, skip_bottom: bool = False,
):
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
    axis_g: str = "Y", segs: int = 8, mat_idx: int = 0, uv_box=UV_BR_DARK_STEEL,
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
    s2 = tan.cross(s1).normalized()  # Right-handed (s1, s2, tan) -> 100% outward radial normals!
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


def add_tapered_tube_g(
    bm, pts_g, radii, segs: int, uv_box, mat_idx: int = 0,
    cap_bot: bool = False, cap_top: bool = False, v_repeats: float = 1.0,
):
    pts_b = [tku.g2b(*p) for p in pts_g]
    rings = []
    for i, p in enumerate(pts_b):
        r = radii[i]
        if i == 0:
            tan = (pts_b[1] - pts_b[0]).normalized()
        elif i == len(pts_b) - 1:
            tan = (pts_b[-1] - pts_b[-2]).normalized()
        else:
            tan = ((pts_b[i + 1] - pts_b[i]).normalized() + (pts_b[i] - pts_b[i - 1]).normalized()).normalized()
        up = Vector((0.0, 0.0, 1.0)) if abs(tan.z) < 0.92 else Vector((1.0, 0.0, 0.0))
        side = tan.cross(up).normalized()
        up2 = tan.cross(side).normalized()  # Right-handed (side, up2, tan) -> 100% outward normals!
        ring = [
            bm.verts.new(
                p + (side * math.cos(2.0 * math.pi * s / segs) + up2 * math.sin(2.0 * math.pi * s / segs)) * r
            )
            for s in range(segs)
        ]
        rings.append(ring)

    u0, v0, u1, v1 = uv_box
    uv_layer = bm.loops.layers.uv.verify()
    n_len = max(1, len(rings) - 1)
    for i in range(n_len):
        r0, r1 = rings[i], rings[i + 1]
        t0 = (i / float(n_len)) * float(v_repeats)
        t1 = ((i + 1) / float(n_len)) * float(v_repeats)
        tv0 = v0 + (v1 - v0) * (t0 % 1.0)
        tv1 = v0 + (v1 - v0) * (1.0 if (t1 % 1.0) < 1e-4 and t1 > 0 else (t1 % 1.0))
        if tv1 <= tv0:
            tv0, tv1 = v0, v1
        for s in range(segs):
            sn = (s + 1) % segs
            tu0 = u0 + (u1 - u0) * (s / segs)
            tu1 = u0 + (u1 - u0) * ((s + 1) / segs)
            f = bm.faces.new((r0[s], r0[sn], r1[sn], r1[s]))
            f.material_index = mat_idx
            for lp, uv in zip(f.loops, ((tu0, tv0), (tu1, tv0), (tu1, tv1), (tu0, tv1))):
                lp[uv_layer].uv = uv
    um, vm = 0.5 * (u0 + u1), 0.5 * (v0 + v1)
    if cap_bot and len(rings) >= 2:
        f = bm.faces.new(list(reversed(rings[0])))
        f.material_index = mat_idx
        for lp in f.loops:
            lp[uv_layer].uv = (um, vm)
    if cap_top and len(rings) >= 2:
        f = bm.faces.new(rings[-1])
        f.material_index = mat_idx
        for lp in f.loops:
            lp[uv_layer].uv = (um, vm)


def add_sloped_roof_z(
    bm, x0, x1, y_front, z_front, y_back, z_back, thick,
    uv_top, uv_bot, uv_edge, mat_top: int = 0, mat_bot: int = None, mat_edge: int = None, n_bays_x: int = 1,
):
    """Watertight double-shelled sloped roof slab pitching along Z (zero sky slivers under backface culling!)."""
    t = float(thick)
    nb = max(1, int(n_bays_x))
    bw = (x1 - x0) / float(nb)
    mb = mat_top if mat_bot is None else mat_bot
    me = mat_top if mat_edge is None else mat_edge
    for bi in range(nb):
        bx0 = x0 + bi * bw
        bx1 = bx0 + bw
        add_quad_g(bm, (bx0, y_front, z_front), (bx1, y_front, z_front), (bx1, y_back, z_back), (bx0, y_back, z_back), uv_top, mat_top)
        add_quad_g(bm, (bx0, y_back - t, z_back), (bx1, y_back - t, z_back), (bx1, y_front - t, z_front), (bx0, y_front - t, z_front), uv_bot, mb)
        add_quad_g(bm, (bx0, y_front - t, z_front), (bx1, y_front - t, z_front), (bx1, y_front, z_front), (bx0, y_front, z_front), uv_edge, me)
        add_quad_g(bm, (bx1, y_back - t, z_back), (bx0, y_back - t, z_back), (bx0, y_back, z_back), (bx1, y_back, z_back), uv_edge, me)
    add_quad_g(bm, (x0, y_back - t, z_back), (x0, y_front - t, z_front), (x0, y_front, z_front), (x0, y_back, z_back), uv_edge, me)
    add_quad_g(bm, (x1, y_front - t, z_front), (x1, y_back - t, z_back), (x1, y_back, z_back), (x1, y_front, z_front), uv_edge, me)


def add_sloped_roof_x(
    bm, x_left, x_right, y_left, y_right, z0, z1, thick,
    uv_top, uv_bot, uv_edge, mat_top: int = 0, mat_bot: int = None, mat_edge: int = None, n_bays_z: int = 1,
):
    """Watertight double-shelled sloped roof slab pitching along X (subdivided along Z for crisp UVs)."""
    t = float(thick)
    nb = max(1, int(n_bays_z))
    bz = (z1 - z0) / float(nb)
    mb = mat_top if mat_bot is None else mat_bot
    me = mat_top if mat_edge is None else mat_edge
    for bi in range(nb):
        bz0 = z0 + bi * bz
        bz1 = bz0 + bz
        add_quad_g(bm, (x_left, y_left, bz1), (x_right, y_right, bz1), (x_right, y_right, bz0), (x_left, y_left, bz0), uv_top, mat_top)
        add_quad_g(bm, (x_left, y_left - t, bz0), (x_right, y_right - t, bz0), (x_right, y_right - t, bz1), (x_left, y_left - t, bz1), uv_bot, mb)
        add_quad_g(bm, (x_left, y_left - t, bz0), (x_left, y_left - t, bz1), (x_left, y_left, bz1), (x_left, y_left, bz0), uv_edge, me)
        add_quad_g(bm, (x_right, y_right - t, bz1), (x_right, y_right - t, bz0), (x_right, y_right, bz0), (x_right, y_right, bz1), uv_edge, me)
    add_quad_g(bm, (x_left, y_left - t, z1), (x_right, y_right - t, z1), (x_right, y_right, z1), (x_left, y_left, z1), uv_edge, me)
    add_quad_g(bm, (x_right, y_right - t, z0), (x_left, y_left - t, z0), (x_left, y_left, z0), (x_right, y_right, z0), uv_edge, me)


def add_hipped_pavilion_roof_g(
    bm, cx: float, cz: float, y_eave: float, y_ridge: float,
    w_eave: float, d_eave: float, ridge_len_x: float, thick: float,
    uv_tile, uv_soffit, uv_trim, mat_tile: int, mat_soffit: int, mat_trim: int, n_bays_x: int = 2,
):
    """Watertight double-shelled hipped highland terracotta pavilion roof with sealed soffit & upturned eave overhang."""
    hw, hd = w_eave * 0.5, d_eave * 0.5
    hr = max(0.05, min(hw - 0.25, ridge_len_x * 0.5))
    t = float(thick)
    x0, x1 = cx - hw, cx + hw
    z0, z1 = cz - hd, cz + hd
    rx0, rx1 = cx - hr, cx + hr
    # Front (+Z) & Rear (-Z) main trapezoid slopes (subdivided across X into n_bays_x)
    nb = max(1, int(n_bays_x))
    for bi in range(nb):
        fa, fb = bi / float(nb), (bi + 1) / float(nb)
        bxa = x0 + (x1 - x0) * fa
        bxb = x0 + (x1 - x0) * fb
        rxa = rx0 + (rx1 - rx0) * fa
        rxb = rx0 + (rx1 - rx0) * fb
        # Front slope (+Z) top & underside
        add_quad_g(bm, (bxa, y_eave, z1), (bxb, y_eave, z1), (rxb, y_ridge, cz), (rxa, y_ridge, cz), uv_tile, mat_tile)
        add_quad_g(bm, (rxa, y_ridge - t, cz), (rxb, y_ridge - t, cz), (bxb, y_eave - t, z1), (bxa, y_eave - t, z1), uv_soffit, mat_soffit)
        add_quad_g(bm, (bxa, y_eave - t, z1), (bxb, y_eave - t, z1), (bxb, y_eave, z1), (bxa, y_eave, z1), uv_trim, mat_trim)
        # Rear slope (-Z) top & underside
        add_quad_g(bm, (bxb, y_eave, z0), (bxa, y_eave, z0), (rxa, y_ridge, cz), (rxb, y_ridge, cz), uv_tile, mat_tile)
        add_quad_g(bm, (rxb, y_ridge - t, cz), (rxa, y_ridge - t, cz), (bxa, y_eave - t, z0), (bxb, y_eave - t, z0), uv_soffit, mat_soffit)
        add_quad_g(bm, (bxb, y_eave - t, z0), (bxa, y_eave - t, z0), (bxa, y_eave, z0), (bxb, y_eave, z0), uv_trim, mat_trim)
    # Left (-X) & Right (+X) triangular hip slopes (top, underside, eave fascia!)
    add_tri_g(bm, (x0, y_eave, z0), (x0, y_eave, z1), (rx0, y_ridge, cz), uv_tile, mat_tile)
    add_tri_g(bm, (x0, y_eave - t, z1), (x0, y_eave - t, z0), (rx0, y_ridge - t, cz), uv_soffit, mat_soffit)
    add_quad_g(bm, (x0, y_eave - t, z0), (x0, y_eave - t, z1), (x0, y_eave, z1), (x0, y_eave, z0), uv_trim, mat_trim)

    add_tri_g(bm, (x1, y_eave, z1), (x1, y_eave, z0), (rx1, y_ridge, cz), uv_tile, mat_tile)
    add_tri_g(bm, (x1, y_eave - t, z0), (x1, y_eave - t, z1), (rx1, y_ridge - t, cz), uv_soffit, mat_soffit)
    add_quad_g(bm, (x1, y_eave - t, z1), (x1, y_eave - t, z0), (x1, y_eave, z0), (x1, y_eave, z1), uv_trim, mat_trim)

    # Ridge cap beam + decorative upturned highland ridge finials
    add_box_g(bm, (cx, y_ridge + 0.04, cz), (2.0 * hr + 0.24, 0.14, 0.22), uv_trim, mat_trim)
    for end_x in (rx0 - 0.10, rx1 + 0.10):
        add_box_g(bm, (end_x, y_ridge + 0.12, cz), (0.18, 0.16, 0.18), uv_trim, mat_trim)


def add_sculpted_boulder_g(bm, cx: float, cy_base: float, cz: float, rx: float, ry: float, rz: float, seed: float, mat_idx: int):
    """Compact faceted highland granite boulder seated flush at Y = cy_base (0.000 m)."""
    segs, rings = 7, 4
    uv_layer = bm.loops.layers.uv.verify()
    ring_vs = []
    for ri in range(rings + 1):
        v_frac = ri / float(rings)
        phi = -0.35 * math.pi + 0.85 * math.pi * v_frac
        cp = math.cos(phi)
        sp = math.sin(phi)
        row = []
        for si in range(segs):
            a = 2.0 * math.pi * si / float(segs)
            ca, sa = math.cos(a), math.sin(a)
            n1 = 1.0 + 0.16 * math.sin(2.0 * a + seed) + 0.10 * math.cos(3.0 * a - seed * 1.4 + ri)
            px = cx + rx * cp * ca * n1
            pz = cz - rz * cp * sa * n1
            py = cy_base if ri == 0 else (cy_base + ry * (0.28 + 0.72 * ((sp + 0.88) / 1.88)) * (0.92 + 0.08 * math.cos(a + seed)))
            row.append(bm.verts.new(tku.g2b(px, py, pz)))
        ring_vs.append(row)
    top_v = bm.verts.new(tku.g2b(cx + 0.08 * rx * math.sin(seed), cy_base + ry, cz + 0.06 * rz * math.cos(seed)))
    for ri in range(rings):
        ra, rb = ring_vs[ri], ring_vs[ri + 1]
        for si in range(segs):
            sn = (si + 1) % segs
            f = bm.faces.new((ra[si], ra[sn], rb[sn], rb[si]))
            f.material_index = mat_idx
            u0 = (si / float(segs)) * 0.85 + 0.05
            u1 = ((si + 1) / float(segs)) * 0.85 + 0.05
            v0 = (ri / float(rings)) * 0.80 + 0.05
            v1 = ((ri + 1) / float(rings)) * 0.80 + 0.05
            for lp, uv in zip(f.loops, ((u0, v0), (u1, v0), (u1, v1), (u0, v1))):
                lp[uv_layer].uv = uv
    r_top = ring_vs[-1]
    for si in range(segs):
        sn = (si + 1) % segs
        f = bm.faces.new((r_top[si], r_top[sn], top_v))
        f.material_index = mat_idx
        for lp, uv in zip(f.loops, ((0.2, 0.8), (0.6, 0.8), (0.4, 0.95))):
            lp[uv_layer].uv = uv


def build_recessed_window_cutout_s19(
    bm,
    center_g,
    width_m: float,
    height_m: float,
    depth_m: float,
    facing: str,
    mat_wall_idx: int,
    mat_frame_idx: int,
    mat_glass_idx: int,
    uv_jamb,
    uv_frame,
    uv_sill,
    mullions: int = 1,
    frame_proud_m: float = 0.045,
    sill_overhang_m: float = 0.08,
    add_lintel_hood: bool = True,
):
    """100% outward-wound 3D recessed window cutout (14-16 cm depth) verified for Forward Mobile backface culling."""
    basis_map = {
        "+Z": (Vector((1.0, 0.0, 0.0)), Vector((0.0, 0.0, 1.0))),
        "-Z": (Vector((-1.0, 0.0, 0.0)), Vector((0.0, 0.0, -1.0))),
        "+X": (Vector((0.0, 0.0, -1.0)), Vector((1.0, 0.0, 0.0))),
        "-X": (Vector((0.0, 0.0, 1.0)), Vector((-1.0, 0.0, 0.0))),
    }
    u_ax, n_ax = basis_map[facing]
    v_ax = Vector((0.0, 1.0, 0.0))
    orig = Vector((float(center_g[0]), float(center_g[1]), float(center_g[2])))
    hw, hh, d = float(width_m) * 0.5, float(height_m) * 0.5, float(depth_m)

    def _pt(u_val, v_val, n_val):
        p = orig + u_ax * u_val + v_ax * v_val + n_ax * n_val
        return (p.x, p.y, p.z)

    def _lbox(u0, u1, v0, v1, n0, n1, uv_box, midx):
        add_quad_g(bm, _pt(u0, v0, n1), _pt(u1, v0, n1), _pt(u1, v1, n1), _pt(u0, v1, n1), uv_box, midx)
        add_quad_g(bm, _pt(u1, v0, n1), _pt(u1, v0, n0), _pt(u1, v1, n0), _pt(u1, v1, n1), uv_box, midx)
        add_quad_g(bm, _pt(u0, v0, n0), _pt(u0, v0, n1), _pt(u0, v1, n1), _pt(u0, v1, n0), uv_box, midx)
        add_quad_g(bm, _pt(u0, v1, n1), _pt(u1, v1, n1), _pt(u1, v1, n0), _pt(u0, v1, n0), uv_box, midx)
        add_quad_g(bm, _pt(u0, v0, n0), _pt(u1, v0, n0), _pt(u1, v0, n1), _pt(u0, v0, n1), uv_box, midx)

    # 1. Four Recessed Opening Jambs strictly facing INTO the opening
    add_quad_g(bm, _pt(-hw, -hh, 0.0), _pt(-hw, -hh, -d), _pt(-hw, hh, -d), _pt(-hw, hh, 0.0), uv_jamb, mat_wall_idx)
    add_quad_g(bm, _pt(hw, -hh, -d), _pt(hw, -hh, 0.0), _pt(hw, hh, 0.0), _pt(hw, hh, -d), uv_jamb, mat_wall_idx)
    add_quad_g(bm, _pt(-hw, -hh, 0.0), _pt(hw, -hh, 0.0), _pt(hw, -hh, -d), _pt(-hw, -hh, -d), uv_jamb, mat_wall_idx)
    add_quad_g(bm, _pt(-hw, hh, -d), _pt(hw, hh, -d), _pt(hw, hh, 0.0), _pt(-hw, hh, 0.0), uv_jamb, mat_wall_idx)

    # 2. Recessed Sky-Reflective Glass Pane at n=-d facing strictly OUTWARD (+n)
    add_quad_g(bm, _pt(-hw, -hh, -d), _pt(hw, -hh, -d), _pt(hw, hh, -d), _pt(-hw, hh, -d), (0.0, 0.0, 1.0, 1.0), mat_glass_idx)

    # 3. Raised Perimeter Frame & Mullions
    ft = 0.048
    fp = float(frame_proud_m)
    _lbox(-hw, -hw + ft, -hh, hh, -d, -d + fp, uv_frame, mat_frame_idx)
    _lbox(hw - ft, hw, -hh, hh, -d, -d + fp, uv_frame, mat_frame_idx)
    _lbox(-hw + ft, hw - ft, hh - ft, hh, -d, -d + fp, uv_frame, mat_frame_idx)
    _lbox(-hw + ft, hw - ft, -hh, -hh + ft, -d, -d + fp, uv_frame, mat_frame_idx)
    for mi in range(int(mullions)):
        frac = (mi + 1) / float(int(mullions) + 1)
        mu = -hw + width_m * frac
        _lbox(mu - 0.022, mu + 0.022, -hh + ft, hh - ft, -d, -d + fp, uv_frame, mat_frame_idx)

    # 4. Projecting Concrete Sill & Optional Lintel Hood
    sh = 0.072
    so = float(sill_overhang_m)
    if so > 0.005:
        _lbox(-hw - 0.08, hw + 0.08, -hh - sh, -hh, -0.02, so, uv_sill, mat_wall_idx)
        if add_lintel_hood:
            _lbox(-hw - 0.08, hw + 0.08, hh, hh + sh, -0.02, so, uv_sill, mat_wall_idx)


def add_wall_with_openings_g(
    bm,
    origin_bl_g,
    width_m: float,
    height_m: float,
    facing: str,
    uv_wall,
    mat_wall_idx: int,
    openings: list,
    mat_jamb_idx: int,
    mat_frame_idx: int,
    mat_glass_idx: int,
    uv_jamb,
    uv_frame,
    uv_sill,
    max_tile_w: float = 4.2,
):
    """Emit a subdivided outward wall face (<= 4.2m bays -> zero UV stretching) with TRUE 3D recessed windows."""
    basis_map = {
        "+Z": (Vector((1.0, 0.0, 0.0)), Vector((0.0, 0.0, 1.0))),
        "-Z": (Vector((-1.0, 0.0, 0.0)), Vector((0.0, 0.0, -1.0))),
        "+X": (Vector((0.0, 0.0, -1.0)), Vector((1.0, 0.0, 0.0))),
        "-X": (Vector((0.0, 0.0, 1.0)), Vector((-1.0, 0.0, 0.0))),
    }
    u_ax, _n_ax = basis_map[facing]
    v_ax = Vector((0.0, 1.0, 0.0))
    orig = Vector((float(origin_bl_g[0]), float(origin_bl_g[1]), float(origin_bl_g[2])))

    u_set = {0.0, float(width_m)}
    v_set = {0.0, float(height_m)}
    rects = []
    for op in openings:
        uc = float(op["u_c"])
        vc = float(op["v_c"])
        ow = float(op["w"])
        oh = float(op["h"])
        u0 = max(0.02, uc - ow * 0.5)
        u1 = min(float(width_m) - 0.02, uc + ow * 0.5)
        v0 = max(0.02, vc - oh * 0.5)
        v1 = min(float(height_m) - 0.02, vc + oh * 0.5)
        u_set.add(round(u0, 4))
        u_set.add(round(u1, 4))
        v_set.add(round(v0, 4))
        v_set.add(round(v1, 4))
        rects.append((u0, u1, v0, v1))

    u_sorted = sorted(u_set)
    u_cuts = [u_sorted[0]]
    for u_next in u_sorted[1:]:
        span = u_next - u_cuts[-1]
        if span > max_tile_w:
            n_sub = int(math.ceil(span / max_tile_w))
            for k in range(1, n_sub):
                u_cuts.append(u_cuts[-1] + span / float(n_sub))
        u_cuts.append(u_next)
    v_cuts = sorted(v_set)

    tu0, tv0, tu1, tv1 = uv_wall
    tile_w = min(max_tile_w, float(width_m)) if width_m > 0.1 else 1.0
    inv_h = 1.0 / max(0.1, float(height_m))

    for j in range(len(v_cuts) - 1):
        va, vb = v_cuts[j], v_cuts[j + 1]
        if vb - va < 1e-4:
            continue
        vm = 0.5 * (va + vb)
        for i in range(len(u_cuts) - 1):
            ua, ub = u_cuts[i], u_cuts[i + 1]
            if ub - ua < 1e-4:
                continue
            um = 0.5 * (ua + ub)
            if any((r[0] < um < r[1] and r[2] < vm < r[3]) for r in rects):
                continue
            p0 = orig + u_ax * ua + v_ax * va
            p1 = orig + u_ax * ub + v_ax * va
            p2 = orig + u_ax * ub + v_ax * vb
            p3 = orig + u_ax * ua + v_ax * vb
            fa = (ua % tile_w) / tile_w
            fb = min(1.0, fa + (ub - ua) / tile_w)
            su0 = tu0 + (tu1 - tu0) * fa
            su1 = tu0 + (tu1 - tu0) * fb
            sv0 = tv0 + (tv1 - tv0) * (va * inv_h)
            sv1 = tv0 + (tv1 - tv0) * (vb * inv_h)
            add_quad_g(bm, (p0.x, p0.y, p0.z), (p1.x, p1.y, p1.z), (p2.x, p2.y, p2.z), (p3.x, p3.y, p3.z), (su0, sv0, su1, sv1), mat_wall_idx)

    for op in openings:
        c_pt = orig + u_ax * float(op["u_c"]) + v_ax * float(op["v_c"])
        build_recessed_window_cutout_s19(
            bm,
            center_g=(c_pt.x, c_pt.y, c_pt.z),
            width_m=float(op["w"]),
            height_m=float(op["h"]),
            depth_m=float(op.get("depth", 0.15)),
            facing=facing,
            mat_wall_idx=mat_jamb_idx,
            mat_frame_idx=mat_frame_idx,
            mat_glass_idx=mat_glass_idx,
            uv_jamb=uv_jamb,
            uv_frame=uv_frame,
            uv_sill=uv_sill,
            mullions=int(op.get("mullions", 1)),
            sill_overhang_m=float(op.get("sill_overhang", 0.08)),
            add_lintel_hood=bool(op.get("lintel", True)),
        )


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
        if "roughnessFactor" in spec:
            if "metallicRoughnessTexture" not in pbr or spec.get("force_roughness_factor", False):
                pbr["roughnessFactor"] = round(float(spec["roughnessFactor"]), 4)
        if "metallicFactor" in spec:
            if "metallicRoughnessTexture" not in pbr or spec.get("force_metallic_factor", False):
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
# SHARED FOLIAGE LEAF-CARD & ORGANIC CLUSTER NORMAL HELPERS (REV 6.5)
# ===========================================================================

def _bm_add_optimized_leaf_card_g(
    bm, center_g, size_w: float, size_h: float, normal_dir_g, up_dir_g,
    uv_rect, mat_idx: int = 0, card_mode: str = "quad",
):
    """Add a 4-vert (2 tri) or 5-vert (3 tri) tight alpha-scissor leaf card in Godot metric space."""
    c_vec = tku.g2b(*center_g)
    n_vec = tku.g2b_dir(*normal_dir_g)
    n_vec = n_vec.normalized() if n_vec.length > 1e-6 else Vector((0.0, 0.0, 1.0))

    u_hint = tku.g2b_dir(*up_dir_g)
    if u_hint.length < 1e-6 or abs(n_vec.dot(u_hint.normalized())) > 0.985:
        u_hint = Vector((0.0, 0.0, 1.0)) if abs(n_vec.z) < 0.90 else Vector((1.0, 0.0, 0.0))
    else:
        u_hint.normalize()

    right = u_hint.cross(n_vec).normalized()
    up = n_vec.cross(right).normalized()
    hw = float(size_w) * 0.5
    hh = float(size_h) * 0.5

    if card_mode == "pent":
        pts_2d = ((-0.92, -1.00), (0.92, -1.00), (1.00, 0.48), (0.00, 1.00), (-1.00, 0.48))
        tris = ((0, 1, 2), (0, 2, 4), (2, 3, 4))
    else:
        pts_2d = ((-1.00, -1.00), (1.00, -1.00), (1.00, 1.00), (-1.00, 1.00))
        tris = ((0, 1, 2), (0, 2, 3))

    u0, v0, u1, v1 = uv_rect
    bm_verts, uvs = [], []
    for lx, ly in pts_2d:
        bm_verts.append(bm.verts.new(c_vec + right * (lx * hw) + up * (ly * hh)))
        uvs.append((u0 + (u1 - u0) * (0.5 * (lx + 1.0)), v0 + (v1 - v0) * (0.5 * (ly + 1.0))))

    uv_layer = bm.loops.layers.uv.verify()
    faces = []
    for i0, i1, i2 in tris:
        f = bm.faces.new((bm_verts[i0], bm_verts[i1], bm_verts[i2]))
        f.material_index = mat_idx
        for lp, idx in zip(f.loops, (i0, i1, i2)):
            lp[uv_layer].uv = uvs[idx]
        faces.append(f)
    return faces


def _add_foliage_puff_g(
    bm, puff_centers_g: list, face_puff_ids: list,
    center_g, n_cards: int, size_w: float, size_h: float,
    spread_r: float = 0.45, spread_y: float = 0.28,
    pitch_range_deg=(20.0, 44.0), seed: float = 1.0,
    uv_pair=(UV_FOL_LEAF_A_TIGHT, UV_FOL_LEAF_B_TIGHT),
    clamp_min_y: float = None, clamp_max_y: float = None,
    card_mode: str = "quad", mat_idx: int = 0,
):
    """Build a natural volumetric 3D foliage cluster from oblique intersecting leaf cards."""
    puff_idx = len(puff_centers_g)
    cx, cy, cz = float(center_g[0]), float(center_g[1]), float(center_g[2])
    puff_centers_g.append((cx, cy, cz))
    p_lo, p_hi = float(pitch_range_deg[0]), float(pitch_range_deg[1])

    for k in range(int(n_cards)):
        az = (2.0 * math.pi * k / float(max(1, n_cards))) + seed * 1.19 + 0.24 * math.sin(k * 2.1 + seed)
        t_el = 0.5 + 0.5 * math.sin(k * 1.7 + seed * 2.3)
        el = math.radians(p_lo + (p_hi - p_lo) * t_el)
        ca, sa = math.cos(az), math.sin(az)
        ce, se = math.cos(el), math.sin(el)
        n_dir = Vector((ca * ce, se, sa * ce)).normalized()

        base_up = Vector((0.0, 1.0, 0.0)) if abs(n_dir.y) < 0.90 else Vector((0.0, 0.0, 1.0))
        r0 = base_up.cross(n_dir).normalized()
        u0 = n_dir.cross(r0).normalized()
        rr = math.radians(28.0 * math.sin(k * 2.5 + seed * 1.4))
        up_dir = (u0 * math.cos(rr) + r0 * math.sin(rr)).normalized()

        rad_f = spread_r * (0.40 + 0.60 * abs(math.cos(k * 1.5 + seed)))
        y_off = spread_y * math.sin(k * 2.3 + seed * 0.7)
        px, py, pz = cx + ca * rad_f, cy + y_off, cz + sa * rad_f

        sc_j = 0.90 + 0.20 * (0.5 + 0.5 * math.cos(k * 2.9 + seed))
        faces = _bm_add_optimized_leaf_card_g(
            bm, center_g=(px, py, pz),
            size_w=size_w * sc_j, size_h=size_h * sc_j,
            normal_dir_g=(n_dir.x, n_dir.y, n_dir.z),
            up_dir_g=(up_dir.x, up_dir.y, up_dir.z),
            uv_rect=uv_pair[k % len(uv_pair)],
            mat_idx=mat_idx, card_mode=card_mode,
        )
        if clamp_min_y is not None or clamp_max_y is not None:
            touched = set()
            for f in faces:
                for v in f.verts:
                    if v not in touched:
                        touched.add(v)
                        if clamp_min_y is not None and v.co.z < clamp_min_y:
                            v.co.z = float(clamp_min_y)
                        if clamp_max_y is not None and v.co.z > clamp_max_y:
                            v.co.z = float(clamp_max_y)
        for _f in faces:
            face_puff_ids.append(puff_idx)


def _apply_organic_cluster_normals(obj, puff_centers_g: list, face_puff_ids: list, blend: float = 0.40, upward_bias: float = 0.36) -> dict:
    """Apply soft outward+upward per-puff organic normals for natural vn_foliage_mobile.gdshader shading."""
    mesh = obj.data
    assert len(mesh.polygons) == len(face_puff_ids)
    mesh.polygons.foreach_set("use_smooth", [True] * len(mesh.polygons))
    mesh.update()

    centers_b = [tku.g2b(*c) for c in puff_centers_g]
    up_vec = Vector((0.0, 0.0, float(upward_bias)))
    b_w = max(0.0, min(0.45, float(blend)))
    loop_normals = [(0.0, 0.0, 1.0)] * len(mesh.loops)

    for poly in mesh.polygons:
        c_b = centers_b[face_puff_ids[poly.index]]
        p_nrm = poly.normal.copy()
        p_nrm = p_nrm.normalized() if p_nrm.length > 1e-6 else Vector((0.0, 0.0, 1.0))
        for li in poly.loop_indices:
            v_co = mesh.vertices[mesh.loops[li].vertex_index].co
            d = v_co - c_b
            r_vec = d.normalized() if d.length > 1e-5 else Vector((0.0, 0.0, 1.0))
            cn = r_vec + up_vec
            cn = cn.normalized() if cn.length > 1e-5 else Vector((0.0, 0.0, 1.0))
            geo = p_nrm if p_nrm.dot(cn) >= 0.0 else -p_nrm
            fn = geo * (1.0 - b_w) + cn * b_w
            fn = fn.normalized() if fn.length > 1e-5 else cn
            loop_normals[li] = (fn.x, fn.y, fn.z)

    mesh.normals_split_custom_set(loop_normals)
    mesh.update()
    return {"puffs": len(puff_centers_g), "blend": round(b_w, 3)}


def _paint_stem_root_ao(obj, fork_y: float = 3.5, base_min: float = 0.66) -> None:
    """Paint earthy root-contact AO into trunk/culm COLOR_0 while keeping foliage canopy pure white."""
    mesh = obj.data
    col_attr = mesh.color_attributes.get("Color")
    if col_attr is None:
        col_attr = mesh.color_attributes.new(name="Color", type="BYTE_COLOR", domain="CORNER")
    c_flat = [1.0] * (len(mesh.loops) * 4)
    for li, lp in enumerate(mesh.loops):
        gy = float(mesh.vertices[lp.vertex_index].co.z)
        if gy < 1.05:
            t = max(0.0, gy) / 1.05
            s = t * t * (3.0 - 2.0 * t)
            gf = base_min + (1.0 - base_min) * s
            rc, gc, bc = gf * (0.95 + 0.05 * s), gf * (0.93 + 0.07 * s), gf * (0.85 + 0.15 * s)
        elif gy > fork_y:
            t_hi = min(1.0, (gy - fork_y) / 4.2)
            sh = 1.0 - 0.12 * t_hi
            rc = gc = bc = sh
        else:
            rc = gc = bc = 1.0
        base = li * 4
        c_flat[base], c_flat[base + 1], c_flat[base + 2], c_flat[base + 3] = rc, gc, bc, 1.0
    col_attr.data.foreach_set("color", c_flat)
    idx = list(mesh.color_attributes).index(col_attr)
    mesh.color_attributes.active_color_index = idx
    try:
        mesh.color_attributes.render_color_index = idx
    except Exception:
        pass
    mesh.update()


# ===========================================================================
# 1. hero_madagui_lamdong_border_gantry.glb (1,500-2,100 tris, clear_W>=15.2m, Y>=6.45m)
#    Neutral QCVN 41:2019 Lam Dong highland provincial border gantry across QL.20!
# ===========================================================================
def build_01_hero_madagui_lamdong_border_gantry() -> dict:
    tku.clear_blender_scene()

    # Named with "park_granite" so SectorAssetSanitizer binds vn_granite_triplanar.gdshader at fine 0.24 scale!
    m_granite = tku.make_external_pbr_mat(
        "mat_madagui_gantry_park_granite",
        albedo_path="vn_dabachong_granite_albedo.jpg",
        normal_path="vn_dabachong_granite_normal.png",
        roughness=0.86,
        metallic=0.0,
        normal_strength=0.56,
    )
    m_conc = tku.make_external_pbr_mat(
        "mat_madagui_gantry_concrete",
        albedo_path="vn_materials_roof_albedo.jpg",
        normal_path="vn_materials_roof_normal.png",
        orm_path="vn_materials_roof_orm.png",
        roughness=0.86,
        metallic=0.0,
        normal_strength=0.35,
    )
    m_steel = tku.make_external_pbr_mat(
        "mat_madagui_gantry_galv_steel",
        albedo_path="vn_bonnuoc_qcvn_signs_albedo.jpg",
        roughness=0.54,
        metallic=0.32,
    )
    # Crisp QCVN 41:2019 highway border board & highland trim (0 political emblems, 0 flags, Rev 6.2 <= 0.68 lin!)
    m_qcvn_green = make_untextured_mat("mat_madagui_qcvn_green", (0.016, 0.142, 0.062), roughness=0.48, metallic=0.04)
    m_qcvn_white = make_untextured_mat("mat_madagui_qcvn_white", (0.62, 0.63, 0.60), roughness=0.52, metallic=0.04)
    m_amber_trim = make_untextured_mat("mat_madagui_qcvn_amber", (0.64, 0.44, 0.042), roughness=0.50, metallic=0.06)

    mats = [m_granite, m_conc, m_steel, m_qcvn_green, m_qcvn_white, m_amber_trim]
    M_GRAN, M_CONC, M_STEEL, M_GREEN, M_WHITE, M_AMBER = 0, 1, 2, 3, 4, 5

    bm = bmesh.new()

    # Exact Frozen Contract:
    # - Ground center (0, 0, 0), road runs along +/-Z, spans across X
    # - Twin stone-clad concrete base piers at X = +-8.35 m
    #   (base plinth width 1.38m -> X in [7.66..9.04], inner clear horizontal span = 15.32 m >= 15.20 m!)
    # - Overhead space-frame truss bottom chord & QCVN 41:2019 green sign board strictly at Y >= 6.45 m
    # - Total height ~8.80 m, depth Z in [-1.10..+1.10]
    pier_cx = 8.35
    y_pier_top = 1.68
    y_truss_bot = 6.56  # chord radius 0.052 -> min Y = 6.508 m >= 6.45 m!
    y_truss_top = 8.02
    z_truss_half = 0.42

    # 1. Twin Stone-Clad Concrete Base Piers (X = +-8.35 m, Y = 0.00..1.68 m) + Steel Truss Columns
    for side in (-1.0, +1.0):
        px = side * pier_cx
        # Stepped dressed concrete-granite footing plinth (Y = 0.00..0.38 m, W = 1.38 -> |X_in| = 7.66 m!)
        add_box_g(bm, (px, 0.19, 0.0), (1.38, 0.38, 1.84), UV_ROOF_OLIVE_CONC, M_CONC, skip_bottom=True)
        # Tapered highland granite-clad pier body (Y = 0.38..1.48 m, W = 1.24->1.10 m, D = 1.66->1.46 m)
        add_tapered_frustum_g(bm, px, 0.0, 0.38, 1.48, 1.24, 1.66, 1.10, 1.46, UV_GRANITE_FULL, M_GRAN, skip_bottom=True, skip_top=True)
        # Beveled concrete pier capstone (Y = 1.48..1.64 m) + galvanized steel base flange plate (Y = 1.64..1.72 m)
        add_box_g(bm, (px, 1.56, 0.0), (1.28, 0.16, 1.62), UV_ROOF_OLIVE_CONC, M_CONC)
        add_box_g(bm, (px, 1.68, 0.0), (0.98, 0.08, 1.14), UV_QCVN_GALV_STEEL, M_STEEL)

        # Subtle QCVN reflective amber/white vertical highland border marker strips on inner road-facing pier shoulder
        x_in_strip = px - side * 0.625  # |x| = 7.725 m > 7.60 m!
        for k_mk, y_mk in enumerate((0.68, 0.96, 1.24)):
            m_mk = M_AMBER if k_mk % 2 == 0 else M_WHITE
            add_box_g(bm, (x_in_strip, y_mk, +0.45), (0.04, 0.22, 0.16), (0.0, 0.0, 1.0, 1.0), m_mk)
            add_box_g(bm, (x_in_strip, y_mk, -0.45), (0.04, 0.22, 0.16), (0.0, 0.0, 1.0, 1.0), m_mk)

        # 4-chord galvanized steel lattice tower columns (X = px +- 0.38 -> |X_in| = 7.97 m, r=0.055 -> 7.915 m!)
        cx_in = px - side * 0.38
        cx_out = px + side * 0.38
        for cx_c in (cx_in, cx_out):
            for cz_c in (-z_truss_half, +z_truss_half):
                add_strut_g(bm, (cx_c, y_pier_top + 0.02, cz_c), (cx_c, y_truss_top + 0.34, cz_c), 0.055, 5, UV_QCVN_GALV_STEEL, M_STEEL)

        # 5 horizontal tie rings & alternating Warren diagonal braces up each tower
        bay_ys = [y_pier_top + 0.18 + k * ((y_truss_top - y_pier_top - 0.18) / 5.0) for k in range(6)]
        for ki, yb in enumerate(bay_ys):
            add_strut_g(bm, (cx_in, yb, -z_truss_half), (cx_out, yb, -z_truss_half), 0.028, 4, UV_QCVN_GALV_STEEL, M_STEEL)
            add_strut_g(bm, (cx_in, yb, +z_truss_half), (cx_out, yb, +z_truss_half), 0.028, 4, UV_QCVN_GALV_STEEL, M_STEEL)
            add_strut_g(bm, (cx_in, yb, -z_truss_half), (cx_in, yb, +z_truss_half), 0.028, 4, UV_QCVN_GALV_STEEL, M_STEEL)
            add_strut_g(bm, (cx_out, yb, -z_truss_half), (cx_out, yb, +z_truss_half), 0.028, 4, UV_QCVN_GALV_STEEL, M_STEEL)
            if ki < len(bay_ys) - 1:
                yn = bay_ys[ki + 1]
                if ki % 2 == 0:
                    add_strut_g(bm, (cx_in, yb, +z_truss_half), (cx_out, yn, +z_truss_half), 0.025, 4, UV_QCVN_GALV_STEEL, M_STEEL)
                    add_strut_g(bm, (cx_out, yb, -z_truss_half), (cx_in, yn, -z_truss_half), 0.025, 4, UV_QCVN_GALV_STEEL, M_STEEL)
                    add_strut_g(bm, (cx_out, yb, -z_truss_half), (cx_out, yn, +z_truss_half), 0.025, 4, UV_QCVN_GALV_STEEL, M_STEEL)
                else:
                    add_strut_g(bm, (cx_out, yb, +z_truss_half), (cx_in, yn, +z_truss_half), 0.025, 4, UV_QCVN_GALV_STEEL, M_STEEL)
                    add_strut_g(bm, (cx_in, yb, -z_truss_half), (cx_out, yn, -z_truss_half), 0.025, 4, UV_QCVN_GALV_STEEL, M_STEEL)
                    add_strut_g(bm, (cx_out, yb, +z_truss_half), (cx_out, yn, -z_truss_half), 0.025, 4, UV_QCVN_GALV_STEEL, M_STEEL)

    # 2. Horizontal 4-Chord Overhead Space-Frame Truss (X in [-8.78..+8.78], Y = 6.56..8.02 m!)
    for yc in (y_truss_bot, y_truss_top):
        for zc in (-z_truss_half, +z_truss_half):
            add_strut_g(bm, (-8.78, yc, zc), (+8.78, yc, zc), 0.052, 5, UV_QCVN_GALV_STEEL, M_STEEL)
    n_span_bays = 8
    span_xs = [-7.97 + k * (15.94 / float(n_span_bays)) for k in range(n_span_bays + 1)]
    for ki, sx in enumerate(span_xs):
        add_strut_g(bm, (sx, y_truss_bot, -z_truss_half), (sx, y_truss_top, -z_truss_half), 0.028, 4, UV_QCVN_GALV_STEEL, M_STEEL)
        add_strut_g(bm, (sx, y_truss_bot, +z_truss_half), (sx, y_truss_top, +z_truss_half), 0.028, 4, UV_QCVN_GALV_STEEL, M_STEEL)
        add_strut_g(bm, (sx, y_truss_bot, -z_truss_half), (sx, y_truss_bot, +z_truss_half), 0.025, 4, UV_QCVN_GALV_STEEL, M_STEEL)
        add_strut_g(bm, (sx, y_truss_top, -z_truss_half), (sx, y_truss_top, +z_truss_half), 0.025, 4, UV_QCVN_GALV_STEEL, M_STEEL)
        if ki < len(span_xs) - 1:
            sn = span_xs[ki + 1]
            if ki % 2 == 0:
                add_strut_g(bm, (sx, y_truss_bot, +z_truss_half), (sn, y_truss_top, +z_truss_half), 0.025, 4, UV_QCVN_GALV_STEEL, M_STEEL)
                add_strut_g(bm, (sx, y_truss_top, -z_truss_half), (sn, y_truss_bot, -z_truss_half), 0.025, 4, UV_QCVN_GALV_STEEL, M_STEEL)
            else:
                add_strut_g(bm, (sx, y_truss_top, +z_truss_half), (sn, y_truss_bot, +z_truss_half), 0.025, 4, UV_QCVN_GALV_STEEL, M_STEEL)
                add_strut_g(bm, (sx, y_truss_bot, -z_truss_half), (sn, y_truss_top, -z_truss_half), 0.025, 4, UV_QCVN_GALV_STEEL, M_STEEL)

    # Graceful arched highland decorative steel crest chord atop the overhead space-frame (Y = 8.05..8.78 m!)
    crest_xs = [-6.80, -4.50, -2.20, 0.0, +2.20, +4.50, +6.80]
    crest_ys = [8.06, 8.38, 8.64, 8.76, 8.64, 8.38, 8.06]
    for ci in range(len(crest_xs) - 1):
        add_strut_g(bm, (crest_xs[ci], crest_ys[ci], 0.0), (crest_xs[ci + 1], crest_ys[ci + 1], 0.0), 0.044, 5, UV_QCVN_GALV_STEEL, M_STEEL)
        if ci > 0:
            add_strut_g(bm, (crest_xs[ci], y_truss_top, -z_truss_half), (crest_xs[ci], crest_ys[ci], 0.0), 0.024, 4, UV_QCVN_GALV_STEEL, M_STEEL)
            add_strut_g(bm, (crest_xs[ci], y_truss_top, +z_truss_half), (crest_xs[ci], crest_ys[ci], 0.0), 0.024, 4, UV_QCVN_GALV_STEEL, M_STEEL)

    # 3. Crisp Dual-Faced QCVN 41:2019 Green Highway Border Signboard (Y = 6.48..8.32 m, strictly >= 6.48 m >= 6.45 m!)
    #    100% Secular & Brand-Free: QCVN green board + white/amber border trim + neutral geometric highland motif & QL.20 shield!
    bw, bh, bcy = 11.60, 1.82, 7.40  # Y in [6.49..8.31 m]!
    for side_z in (+1.0, -1.0):
        zb_back = side_z * (z_truss_half + 0.09)
        zb_face = side_z * (z_truss_half + 0.145)
        zf = side_z * (z_truss_half + 0.178)
        # Galvanized aluminum riveted backplate (subdivided in 3 bays)
        add_tiled_box_x(bm, (0.0, bcy, zb_back), (bw, bh, 0.06), n_bays_x=3, uv_front=UV_QCVN_GALV_STEEL, mat_idx=M_STEEL, skip_bottom=False)
        # QCVN 41:2019 highway green reflective sign body
        add_box_g(
            bm, (0.0, bcy, zb_face), (bw - 0.08, bh - 0.08, 0.05), (0.0, 0.0, 1.0, 1.0), M_GREEN,
            skip_back=(side_z > 0), skip_front=(side_z < 0),
        )
        # Outer white border trim + inner warm amber-gold decorative highland border frame
        bt = 0.065
        for inset, thick_b, mat_b in ((0.11, bt, M_WHITE), (0.21, 0.036, M_AMBER)):
            add_box_g(bm, (0.0, bcy + bh * 0.5 - inset, zf), (bw - 2.0 * inset, thick_b, 0.018), (0.0, 0.0, 1.0, 1.0), mat_b, skip_back=(side_z > 0), skip_front=(side_z < 0))
            add_box_g(bm, (0.0, bcy - bh * 0.5 + inset, zf), (bw - 2.0 * inset, thick_b, 0.018), (0.0, 0.0, 1.0, 1.0), mat_b, skip_back=(side_z > 0), skip_front=(side_z < 0))
            add_box_g(bm, (-bw * 0.5 + inset, bcy, zf), (thick_b, bh - 2.0 * inset, 0.018), (0.0, 0.0, 1.0, 1.0), mat_b, skip_back=(side_z > 0), skip_front=(side_z < 0))
            add_box_g(bm, (+bw * 0.5 - inset, bcy, zf), (thick_b, bh - 2.0 * inset, 0.018), (0.0, 0.0, 1.0, 1.0), mat_b, skip_back=(side_z > 0), skip_front=(side_z < 0))

        # Left neutral QL.20 amber-yellow national highway shield + Right neutral geometric mountain peak emblem
        s_sgn = 1.0 if side_z > 0 else -1.0
        add_box_g(bm, (-4.25 * s_sgn, bcy + 0.16, zf), (1.35, 0.52, 0.022), (0.0, 0.0, 1.0, 1.0), M_AMBER, skip_back=(side_z > 0), skip_front=(side_z < 0))
        add_box_g(bm, (-4.25 * s_sgn, bcy - 0.34, zf), (1.10, 0.16, 0.018), (0.0, 0.0, 1.0, 1.0), M_WHITE, skip_back=(side_z > 0), skip_front=(side_z < 0))
        # Crisp geometric provincial title register bars ("DIA PHAN TINH LAM DONG" proportion silhouette -- 0 bitmap artifacts!)
        add_box_g(bm, (0.05 * s_sgn, bcy + 0.30, zf), (6.10, 0.22, 0.018), (0.0, 0.0, 1.0, 1.0), M_WHITE, skip_back=(side_z > 0), skip_front=(side_z < 0))
        add_box_g(bm, (0.05 * s_sgn, bcy - 0.08, zf), (4.60, 0.16, 0.018), (0.0, 0.0, 1.0, 1.0), M_AMBER, skip_back=(side_z > 0), skip_front=(side_z < 0))
        add_box_g(bm, (0.05 * s_sgn, bcy - 0.42, zf), (5.20, 0.13, 0.018), (0.0, 0.0, 1.0, 1.0), M_WHITE, skip_back=(side_z > 0), skip_front=(side_z < 0))
        # Neutral stylized highland mountain peaks emblem on far right (secular nature silhouette!)
        zm_tri = zf + side_z * 0.012
        if side_z > 0:
            add_tri_g(bm, (3.65, bcy - 0.42, zm_tri), (4.55, bcy - 0.42, zm_tri), (4.10, bcy + 0.42, zm_tri), (0.0, 0.0, 1.0, 1.0), M_WHITE)
            add_tri_g(bm, (4.25, bcy - 0.42, zm_tri + 0.004), (5.05, bcy - 0.42, zm_tri + 0.004), (4.65, bcy + 0.24, zm_tri + 0.004), (0.0, 0.0, 1.0, 1.0), M_AMBER)
        else:
            add_tri_g(bm, (-4.55, bcy - 0.42, zm_tri), (-3.65, bcy - 0.42, zm_tri), (-4.10, bcy + 0.42, zm_tri), (0.0, 0.0, 1.0, 1.0), M_WHITE)
            add_tri_g(bm, (-5.05, bcy - 0.42, zm_tri - 0.004), (-4.25, bcy - 0.42, zm_tri - 0.004), (-4.65, bcy + 0.24, zm_tri - 0.004), (0.0, 0.0, 1.0, 1.0), M_AMBER)

    # 4. Compact Overhead Sign Floodlamp Arms (strictly Z in [-1.05..+1.05], Y <= 8.75 m!)
    for lx in (-4.20, 0.0, +4.20):
        add_strut_g(bm, (lx, y_truss_top, z_truss_half), (lx, 8.58, z_truss_half + 0.22), 0.022, 4, UV_QCVN_GALV_STEEL, M_STEEL)
        add_strut_g(bm, (lx, 8.58, z_truss_half + 0.22), (lx, 8.52, z_truss_half + 0.56), 0.022, 4, UV_QCVN_GALV_STEEL, M_STEEL)
        add_box_g(bm, (lx, 8.45, z_truss_half + 0.58), (0.34, 0.11, 0.16), UV_QCVN_GALV_STEEL, M_STEEL)

    bm.normal_update()
    obj = bm_to_object("Hero_Madagui_LamDong_BorderGantry", bm, mats, smooth=False)

    bev = tku.apply_bevel_weighted_normals(
        obj, width_m=0.020, angle_limit_deg=35.0,
        only_materials={"mat_madagui_gantry_park_granite", "mat_madagui_gantry_concrete"},
        min_edge_len_m=0.32, max_edge_count=44,
    )
    ao = tku.bake_vertex_ao_and_dirt(obj, dirt_height_m=0.95, dirt_min=0.58, ao_samples=16, ao_dist_m=1.90, ao_strength=0.40)

    # MECHANICAL CLEARANCE SELF-ASSERTION:
    # Inner clear horizontal span >= 15.20 m (|X| < 7.60 m), overhead clearance Y >= 6.45 m, depth Z in [-1.10..+1.10]!
    for v in obj.data.vertices:
        gx, gy, gz = v.co.x, v.co.z, -v.co.y
        if abs(gx) < 7.60 and gy < 6.45:
            raise AssertionError(f"Lam Dong Border Gantry clearance violation at ({gx:.3f}, {gy:.3f}, {gz:.3f})!")
        if abs(gz) > 1.12 or gy < -0.02 or gy > 8.95:
            raise AssertionError(f"Lam Dong Border Gantry envelope violation at ({gx:.3f}, {gy:.3f}, {gz:.3f})!")

    out_path = os.path.join(HEROES_DIR, "hero_madagui_lamdong_border_gantry.glb")
    res = tku.export_toe3_glb([obj], out_path, tex_uri_map=TEX_URI_MAP_S19)
    patch_glb_materials(
        out_path,
        {
            "mat_madagui_gantry_park_granite": {"baseColorFactor": [0.80, 0.79, 0.77, 1.0], "roughnessFactor": 0.86, "normalScale": 0.56},
            "mat_madagui_gantry_concrete": {"baseColorFactor": [0.80, 0.79, 0.77, 1.0], "normalScale": 0.35},
            "mat_madagui_gantry_galv_steel": {"baseColorFactor": [0.78, 0.80, 0.81, 1.0], "roughnessFactor": 0.54, "metallicFactor": 0.32},
            "mat_madagui_qcvn_green": {"baseColorFactor": [0.016, 0.142, 0.062, 1.0], "roughnessFactor": 0.48, "metallicFactor": 0.04},
            "mat_madagui_qcvn_white": {"baseColorFactor": [0.62, 0.63, 0.60, 1.0], "roughnessFactor": 0.52, "metallicFactor": 0.04},
            "mat_madagui_qcvn_amber": {"baseColorFactor": [0.64, 0.44, 0.042, 1.0], "roughnessFactor": 0.50, "metallicFactor": 0.06},
        },
    )
    res["bytes"] = os.path.getsize(out_path)
    res["bevel"] = bev
    res["ao"] = ao
    assert 1500 <= res["tris"] <= 2100, f"hero_madagui_lamdong_border_gantry tris={res['tris']} outside [1500..2100]"
    print(f"  [LAMDONG_GANTRY] tris={res['tris']} (target 1500..2100) | bev={bev} | ao={ao} | CLEARANCE=PASS (|X|>=7.66m -> 15.32m, Y>=6.48m)")
    return res


# ===========================================================================
# 2. hero_madagui_fuel_station.glb (2,200-3,000 tris, 24x15m, clear Z=[+3.0..+7.2], Y>=6.05m)
#    Authentic Tram Xang Dau Madagui modeled after Street View s06_right (0 real brands!)
# ===========================================================================
def build_02_hero_madagui_fuel_station() -> dict:
    tku.clear_blender_scene()

    m_trim = tku.make_external_pbr_mat(
        "mat_madagui_fuel_canopy_trim",
        albedo_path="vn_bonnuoc_architectural_trim_albedo.jpg",
        roughness=0.62,
        metallic=0.06,
    )
    m_sc = tku.make_external_pbr_mat(
        "mat_madagui_fuel_office_stucco",
        albedo_path="vn_rev63_street_chaos_albedo.jpg",
        normal_path="vn_rev63_street_chaos_normal.png",
        roughness=0.84,
        metallic=0.0,
        normal_strength=0.34,
    )
    m_roof = tku.make_external_pbr_mat(
        "mat_madagui_fuel_conc_steel",
        albedo_path="vn_materials_roof_albedo.jpg",
        normal_path="vn_materials_roof_normal.png",
        orm_path="vn_materials_roof_orm.png",
        roughness=0.84,
        metallic=0.0,
        normal_strength=0.35,
    )
    # Glossy fuel dispenser enamel body (vn_km04_bridge_river_orm.G ~ 0.46 * roughnessFactor 0.65 -> eff 0.30 in [0.25..0.35]!)
    m_enamel = tku.make_external_pbr_mat(
        "mat_madagui_fuel_pump_enamel",
        albedo_path="vn_km04_bridge_river_albedo.jpg",
        orm_path="vn_km04_bridge_river_orm.png",
        roughness=0.30,
        metallic=0.14,
    )
    # Crisp warm orange canopy fascia accent stripe (matches s06_right, 0 real brands, calibrated Rev 6.2!)
    m_orange = make_untextured_mat("mat_madagui_fuel_orange_stripe", (0.64, 0.21, 0.026), roughness=0.48, metallic=0.06)
    m_glass = tku.make_reflective_glass_mat(
        "mat_madagui_fuel_reflective_glass",
        tint=(0.06, 0.12, 0.17, 1.0),
        roughness=0.08,
        metallic=0.20,
    )

    mats = [m_trim, m_sc, m_roof, m_enamel, m_orange, m_glass]
    M_TRIM, M_SC, M_ROOF, M_ENAM, M_ORG, M_GLASS = 0, 1, 2, 3, 4, 5

    bm = bmesh.new()

    # Exact Frozen Contract:
    # - Ground center (0, 0, 0), front driveway faces +Z, rear 1F cashier office at -Z
    # - Footprint: X in [-12.0..+12.0] (24.0 m), Z in [-7.5..+7.5] (15.0 m)
    # - Cantilevered flat canopy: X in [-11.5..+11.5], Z in [-1.5..+7.2], sealed soffit Y = 6.05 m (>= 5.95 m!)
    # - Slim perimeter columns ONLY at X = +-10.8, Z = +1.8 (front Z in [+3.0..+7.2] 100% obstacle-free!)
    # - 2 compact concrete curb pump islands at (-4.2, 0, +1.8) & (+4.2, 0, +1.8) holding 4 detailed 3D fuel pumps
    # - Rear 1F cream-white plaster office: Z in [-7.2..-2.4], X in [-9.0..+9.0], H = 4.3 m

    y_soffit = 6.05
    y_fascia_top = 7.20

    # 1. Cantilevered Flat Grey-White Canopy with Warm Orange Horizontal Accent Stripe (X in [-11.5..+11.5], Z in [-1.5..+7.2])
    # Main beveled grey-white architectural fascia (6 bays along X -> 3.83 m/bay, zero UV stretch!)
    add_tiled_box_x(
        bm, (0.0, 0.5 * (y_soffit + y_fascia_top), 2.85), (22.96, y_fascia_top - y_soffit, 8.66), n_bays_x=6,
        uv_front=UV_TRIM_WHITE_CONC, mat_idx=M_TRIM, uv_back=UV_TRIM_WHITE_CONC,
        uv_side=UV_TRIM_WHITE_CONC, uv_top=UV_TRIM_FLUTED_SILV, skip_bottom=True,
    )
    # Sealed matte white under-canopy soffit strictly at Y = 6.05 m (6 x 2 subdivided panels -> 0 sky slivers!)
    for bi in range(6):
        xa = -11.48 + bi * (22.96 / 6.0)
        xb = xa + (22.96 / 6.0)
        for bj in range(2):
            za = -1.48 + bj * 4.33
            zb = za + 4.33
            # Downward (-Y) normal: (xa, y, za) -> (xb, y, za) -> (xb, y, zb) -> (xa, y, zb)
            add_quad_g(bm, (xa, y_soffit, za), (xb, y_soffit, za), (xb, y_soffit, zb), (xa, y_soffit, zb), UV_TRIM_WHITE_CONC, M_TRIM)
    # Recessed under-canopy LED light strips & slim soffit framing ribs (strictly >= Y = 6.05 m!)
    for lx in (-8.40, -4.20, 0.0, +4.20, +8.40):
        for lz in (+0.65, +4.60):
            add_box_g(bm, (lx, y_soffit + 0.015, lz), (1.75, 0.03, 0.42), UV_TRIM_CREAM, M_TRIM, skip_top=True)
    for rx in (-7.20, -2.10, +2.10, +7.20):
        add_box_g(bm, (rx, y_soffit + 0.025, 2.85), (0.12, 0.05, 8.50), UV_TRIM_FLUTED_SILV, M_TRIM, skip_top=True)

    # Signature crisp warm orange accent stripe wrapping ALL 4 canopy fascia sides (just like s06_right, 0 brands!)
    for cz_s in (+7.19, -1.49):
        add_tiled_box_x(bm, (0.0, y_soffit + 0.22, cz_s), (23.00, 0.24, 0.05), n_bays_x=6, uv_front=UV_TRIM_CREAM, mat_idx=M_ORG, skip_bottom=False)
        add_tiled_box_x(bm, (0.0, y_fascia_top - 0.10, cz_s), (23.00, 0.09, 0.05), n_bays_x=6, uv_front=UV_TRIM_NAVY_ALU, mat_idx=M_TRIM, skip_bottom=False)
    for sx_s in (-11.49, +11.49):
        add_tiled_box_z(bm, (sx_s, y_soffit + 0.22, 2.85), (0.05, 0.24, 8.70), n_bays_z=2, uv_side=UV_TRIM_CREAM, mat_idx=M_ORG, skip_bottom=False)
        add_tiled_box_z(bm, (sx_s, y_fascia_top - 0.10, 2.85), (0.05, 0.09, 8.70), n_bays_z=2, uv_side=UV_TRIM_NAVY_ALU, mat_idx=M_TRIM, skip_bottom=False)
    # Corrugated standing-seam metal roof deck cap on top of canopy (Y = 7.20..7.36 m)
    add_tiled_box_x(bm, (0.0, 7.28, 2.85), (22.40, 0.16, 8.10), n_bays_x=6, uv_front=UV_SC_BLUE_TIN, mat_idx=M_SC, uv_top=UV_SC_BLUE_TIN)

    # 2. Slim Perimeter Canopy Columns STRICTLY ONLY at X = +-10.8, Z = +1.8 (+ elevated roof-parapet tie struts)
    for cx_col in (-10.80, +10.80):
        # Compact ground safety curb pad (Y = 0.00..0.20 m, Z in [+1.32..+2.28], well clear of Z>=+3.0!)
        add_box_g(bm, (cx_col, 0.10, 1.80), (0.76, 0.20, 0.96), UV_TRIM_REDWHITE_CURB, M_TRIM, skip_bottom=True)
        # Yellow/black bumper sleeve at lower coach height (Y = 0.20..1.05 m)
        add_box_g(bm, (cx_col, 0.625, 1.80), (0.50, 0.85, 0.56), UV_SC_BUMPER_YB, M_SC, skip_bottom=True)
        # Slim structural grey-white aluminum clad steel column rising cleanly to Y = 6.05 m soffit!
        add_box_g(bm, (cx_col, 3.55, 1.80), (0.42, 5.00, 0.46), UV_TRIM_WHITE_CONC, M_TRIM, skip_bottom=True)
        # Warm orange accent band collar at eye height & capital plate at soffit
        add_box_g(bm, (cx_col, 2.55, 1.80), (0.46, 0.22, 0.50), UV_TRIM_CREAM, M_ORG)
        add_box_g(bm, (cx_col, y_soffit - 0.10, 1.80), (0.62, 0.20, 0.68), UV_TRIM_NAVY_ALU, M_TRIM)
    # Subtle rear roof-level steel tie brackets linking canopy back rim to office roof (strictly Y >= 4.28 m!)
    for rx_t in (-7.60, +7.60):
        add_strut_g(bm, (rx_t, 4.28, -2.55), (rx_t, 6.08, -1.30), 0.065, 5, UV_ROOF_DARK_STEEL, M_ROOF)

    # 3. TWO Compact Concrete Curb Pump Islands at (-4.2, 0, +1.8) & (+4.2, 0, +1.8) Holding 4 Detailed 3D Pumps!
    for ix in (-4.20, +4.20):
        # Compact beveled concrete curb island (W=3.50m, D=1.04m -> Z in [+1.28..+2.32], Y=0.00..0.20m)
        add_box_g(
            bm, (ix, 0.10, 1.80), (3.50, 0.20, 1.04),
            uv_front=UV_TRIM_REDWHITE_CURB, mat_idx=M_TRIM,
            uv_back=UV_TRIM_REDWHITE_CURB, uv_side=UV_TRIM_REDWHITE_CURB, uv_top=UV_TRIM_PLINTH, skip_bottom=True,
        )
        # End U-guard steel protective bollards at island tips (ix +- 1.56)
        for dx_b in (-1.56, +1.56):
            for dz_b in (-0.28, +0.28):
                add_cyl_g(bm, (ix + dx_b, 0.20 + 0.40, 1.80 + dz_b), 0.055, 0.055, 0.80, axis_g="Y", segs=6, mat_idx=M_TRIM, uv_box=UV_TRIM_REDWHITE_CURB, cap_bot=False)
            add_strut_g(bm, (ix + dx_b, 0.94, 1.52), (ix + dx_b, 0.94, 2.08), 0.042, 5, UV_TRIM_REDWHITE_CURB, M_TRIM)

        # Twin detailed 3D fuel dispenser pumps per island (glossy enamel body 0.30, dark glass <=0.12, nozzles/hoses!)
        for dx_p in (-0.88, +0.88):
            px = ix + dx_p
            pz = 1.80
            # Glossy dark-charcoal metallic base cabinet (Y = 0.20..1.16 m)
            add_box_g(bm, (px, 0.68, pz), (0.86, 0.96, 0.50), UV_BR_DARK_STEEL, M_ENAM, skip_bottom=True)
            # Lower glossy warm-orange enamel kick-panel band (Y = 0.24..0.52 m)
            add_box_g(bm, (px, 0.38, pz), (0.89, 0.28, 0.52), UV_BR_ORANGE_ENAMEL, M_ENAM)
            # Sculpted side frame pillars flanking meter housing (Y = 1.16..1.86 m)
            for sx_f in (-0.37, +0.37):
                add_box_g(bm, (px + sx_f, 1.51, pz), (0.12, 0.70, 0.48), UV_BR_DARK_STEEL, M_ENAM)
            # Recessed meter housing core + DARK SKY-REFLECTIVE GLASS DISPLAY SCREEN (+Z & -Z outward wound!)
            add_box_g(bm, (px, 1.52, pz), (0.62, 0.58, 0.38), UV_ROOF_DARK_STEEL, M_ROOF)
            # +Z outward display glass
            add_quad_g(bm, (px - 0.26, 1.30, pz + 0.196), (px + 0.26, 1.30, pz + 0.196), (px + 0.26, 1.74, pz + 0.196), (px - 0.26, 1.74, pz + 0.196), (0.0, 0.0, 1.0, 1.0), M_GLASS)
            # -Z outward display glass
            add_quad_g(bm, (px + 0.26, 1.30, pz - 0.196), (px - 0.26, 1.30, pz - 0.196), (px - 0.26, 1.74, pz - 0.196), (px + 0.26, 1.74, pz - 0.196), (0.0, 0.0, 1.0, 1.0), M_GLASS)
            # Glossy warm-orange enamel beveled dispenser canopy crown (Y = 1.86..2.06 m)
            add_box_g(bm, (px, 1.96, pz), (0.94, 0.20, 0.54), UV_BR_ORANGE_ENAMEL, M_ENAM)
            # Detailed nozzle holster & draped flexible rubber hose silhouette on both left & right sides!
            for sx_h in (-1.0, +1.0):
                hx0 = px + sx_h * 0.44
                add_box_g(bm, (hx0, 1.38, pz), (0.08, 0.24, 0.15), UV_ROOF_DARK_STEEL, M_ROOF)  # Nozzle boot
                add_strut_g(bm, (hx0 + sx_h * 0.02, 1.86, pz), (hx0 + sx_h * 0.13, 1.46, pz), 0.022, 4, UV_ROOF_DARK_STEEL, M_ROOF)
                add_strut_g(bm, (hx0 + sx_h * 0.13, 1.46, pz), (hx0 + sx_h * 0.08, 0.94, pz), 0.022, 4, UV_ROOF_DARK_STEEL, M_ROOF)
                add_strut_g(bm, (hx0 + sx_h * 0.08, 0.94, pz), (hx0 + sx_h * 0.01, 1.28, pz), 0.020, 4, UV_ROOF_DARK_STEEL, M_ROOF)

        # Compact central island fire extinguisher stand & safety pylon between pumps (X = ix, Z = +1.80)
        add_box_g(bm, (ix, 0.20 + 0.52, 1.80), (0.34, 1.04, 0.24), UV_SC_SIGN_RED, M_SC, skip_bottom=True)
        add_box_g(bm, (ix, 0.20 + 1.18, 1.80), (0.38, 0.30, 0.10), UV_TRIM_CREAM, M_ORG)

    # 4. Rear 1F Cream-White Plaster Cashier Office (Z in [-7.2..-2.4], X in [-9.0..+9.0], H = 4.30 m!)
    ox0, ox1 = -9.00, +9.00
    oz0, oz1 = -7.20, -2.40
    ow, od = ox1 - ox0, oz1 - oz0  # 18.0 m x 4.8 m
    y_fl = 0.22
    wh = 3.68  # wall top at Y = 3.90 m, corrugated roof rises to 4.30 m!
    # Concrete base plinth (Y = 0.00..0.22 m)
    add_tiled_box_x(bm, (0.0, 0.11, -4.80), (18.24, 0.22, 5.04), n_bays_x=5, uv_front=UV_ROOF_OLIVE_CONC, mat_idx=M_ROOF, uv_top=UV_ROOF_OLIVE_CONC, skip_bottom=True)
    # Sealed ceiling slab at Y = 3.90 m (0 sky leaks!)
    add_quad_g(bm, (ox0, 3.90, oz1), (ox1, 3.90, oz1), (ox1, 3.90, oz0), (ox0, 3.90, oz0), UV_ROOF_OLIVE_CONC, M_ROOF)

    # Front (+Z = -2.40 m) matte cream-white plaster wall (subdivided <= 3.8 m bays) + TRUE 3D Recessed Reflective Windows!
    add_wall_with_openings_g(
        bm, (ox0, y_fl, oz1), ow, wh, "+Z", UV_ROOF_PLASTER, M_ROOF,
        openings=[
            {"u_c": 3.00,  "v_c": 1.72, "w": 2.40, "h": 1.45, "depth": 0.15, "mullions": 2},
            {"u_c": 7.20,  "v_c": 1.24, "w": 1.95, "h": 2.30, "depth": 0.16, "mullions": 1, "sill_overhang": 0.04},
            {"u_c": 11.40, "v_c": 1.72, "w": 2.40, "h": 1.45, "depth": 0.15, "mullions": 2},
            {"u_c": 15.60, "v_c": 1.72, "w": 1.90, "h": 1.30, "depth": 0.15, "mullions": 1},
        ],
        mat_jamb_idx=M_ROOF, mat_frame_idx=M_ROOF, mat_glass_idx=M_GLASS,
        uv_jamb=UV_ROOF_OLIVE_CONC, uv_frame=UV_ROOF_DARK_STEEL, uv_sill=UV_ROOF_OLIVE_CONC,
        max_tile_w=3.8,
    )
    # Rear (-Z = -7.20 m) & Side (X = +-9.00 m) walls with 3D recessed windows (finished all 4 sides!)
    add_wall_with_openings_g(
        bm, (ox1, y_fl, oz0), ow, wh, "-Z", UV_ROOF_PLASTER, M_ROOF,
        openings=[
            {"u_c": 5.20,  "v_c": 1.78, "w": 2.20, "h": 1.25, "depth": 0.14, "mullions": 1},
            {"u_c": 12.80, "v_c": 1.78, "w": 2.20, "h": 1.25, "depth": 0.14, "mullions": 1},
        ],
        mat_jamb_idx=M_ROOF, mat_frame_idx=M_ROOF, mat_glass_idx=M_GLASS,
        uv_jamb=UV_ROOF_OLIVE_CONC, uv_frame=UV_ROOF_DARK_STEEL, uv_sill=UV_ROOF_OLIVE_CONC,
        max_tile_w=4.2,
    )
    add_wall_with_openings_g(
        bm, (ox0, y_fl, oz0), od, wh, "-X", UV_ROOF_PLASTER, M_ROOF,
        openings=[{"u_c": od * 0.5, "v_c": 1.78, "w": 1.65, "h": 1.25, "depth": 0.14, "mullions": 1}],
        mat_jamb_idx=M_ROOF, mat_frame_idx=M_ROOF, mat_glass_idx=M_GLASS,
        uv_jamb=UV_ROOF_OLIVE_CONC, uv_frame=UV_ROOF_DARK_STEEL, uv_sill=UV_ROOF_OLIVE_CONC,
        max_tile_w=3.2,
    )
    add_wall_with_openings_g(
        bm, (ox1, y_fl, oz1), od, wh, "+X", UV_ROOF_PLASTER, M_ROOF,
        openings=[{"u_c": od * 0.5, "v_c": 1.78, "w": 1.65, "h": 1.25, "depth": 0.14, "mullions": 1}],
        mat_jamb_idx=M_ROOF, mat_frame_idx=M_ROOF, mat_glass_idx=M_GLASS,
        uv_jamb=UV_ROOF_OLIVE_CONC, uv_frame=UV_ROOF_DARK_STEEL, uv_sill=UV_ROOF_OLIVE_CONC,
        max_tile_w=3.2,
    )

    # Ceramic tile wainscot dado around office base + warm orange-trimmed parapet brow
    add_tiled_box_x(bm, (0.0, y_fl + 0.36, oz0 - 0.03), (18.08, 0.72, 0.06), n_bays_x=5, uv_front=UV_SC_TILE_DADO, mat_idx=M_SC, skip_bottom=True)
    # Sloped corrugated metal front rain awning over cashier office entry (Z = -2.40 -> -1.48, Y = 3.04 -> 2.74 m)
    add_sloped_roof_z(
        bm, -8.80, +8.80, 2.74, -1.48, 3.04, -2.40, 0.07,
        UV_SC_BLUE_TIN, UV_TRIM_FLUTED_SILV, UV_ROOF_DARK_STEEL,
        mat_top=M_SC, mat_bot=M_TRIM, mat_edge=M_ROOF, n_bays_x=5,
    )
    # Corrugated single-pitch metal roof over rear cashier office (Y = 3.90 -> 4.30 m, watertight double-shelled!)
    add_sloped_roof_z(
        bm, -9.28, +9.28, 4.30, -2.18, 3.92, -7.42, 0.08,
        UV_SC_BLUE_TIN, UV_ROOF_ZINC_CORR, UV_ROOF_DARK_STEEL,
        mat_top=M_SC, mat_bot=M_ROOF, mat_edge=M_ROOF, n_bays_x=5,
    )
    # Sealed side parapet triangles closing the sloped office roof (outward + inward faces!)
    for sx_g, is_r in ((-9.00, False), (+9.00, True)):
        if not is_r:
            add_tri_g(bm, (sx_g, 3.88, -7.20), (sx_g, 3.88, -2.40), (sx_g, 4.24, -2.40), UV_ROOF_PLASTER, M_ROOF)
        else:
            add_tri_g(bm, (sx_g, 3.88, -2.40), (sx_g, 3.88, -7.20), (sx_g, 4.24, -2.40), UV_ROOF_PLASTER, M_ROOF)
    # Subtle rear office parapet fascia trim band (+Z = -2.18, Y = 3.90..4.30 m)
    add_tiled_box_x(bm, (0.0, 4.10, -2.26), (18.40, 0.36, 0.14), n_bays_x=5, uv_front=UV_TRIM_WHITE_CONC, mat_idx=M_TRIM, skip_bottom=False)
    add_tiled_box_x(bm, (0.0, 3.98, -2.18), (18.44, 0.10, 0.04), n_bays_x=5, uv_front=UV_TRIM_CREAM, mat_idx=M_ORG, skip_bottom=False)

    # Authentic VN rooftop stainless inox water tank + twin AC outdoor units on rear office roof (Y >= 4.15 m)
    add_cyl_g(bm, (+6.20, 4.65, -5.20), 0.44, 0.44, 1.55, axis_g="X", segs=10, mat_idx=M_SC, uv_box=UV_SC_INOX_TANK)
    for leg_x in (+5.65, +6.75):
        add_box_g(bm, (leg_x, 4.24, -5.20), (0.08, 0.42, 0.64), UV_ROOF_DARK_STEEL, M_ROOF)
    for ac_x in (-6.50, -5.35):
        add_box_g(bm, (ac_x, 4.44, -4.60), (0.82, 0.54, 0.32), UV_SC_AC_FAN, M_SC, uv_back=UV_SC_AC_FAN, uv_side=UV_SC_LOUVER)
    # Fire-safety sand box + motor-oil rack neatly tucked beside front office wall (Z = -2.20 m)
    add_box_g(bm, (-8.10, 0.58, -2.20), (0.64, 0.72, 0.32), UV_SC_SIGN_RED, M_SC, skip_bottom=True)
    add_box_g(bm, (-0.30, 0.84, -2.18), (0.88, 1.24, 0.36), UV_TRIM_FLUTED_SILV, M_TRIM, skip_bottom=True)

    bm.normal_update()
    obj = bm_to_object("Hero_Madagui_FuelStation", bm, mats, smooth=False)

    bev = tku.apply_bevel_weighted_normals(
        obj, width_m=0.018, angle_limit_deg=35.0,
        only_materials={"mat_madagui_fuel_canopy_trim", "mat_madagui_fuel_pump_enamel"},
        min_edge_len_m=0.42, max_edge_count=48,
    )
    ao = tku.bake_vertex_ao_and_dirt(obj, dirt_height_m=0.90, dirt_min=0.58, ao_samples=16, ao_dist_m=2.10, ao_strength=0.40)

    # MECHANICAL CLEARANCE SELF-ASSERTION:
    # Front drive-through lane Z in [+3.00..+7.20], X in [-11.5..+11.5], 0.05 < Y < 5.95 MUST BE 100% EMPTY!
    for v in obj.data.vertices:
        gx, gy, gz = v.co.x, v.co.z, -v.co.y
        if (2.95 <= gz <= 7.25) and (0.05 < gy < 5.95):
            raise AssertionError(f"Madagui Fuel Station drive-through clearance violation at ({gx:.3f}, {gy:.3f}, {gz:.3f})!")
        if abs(gx) > 12.05 or gz < -7.55 or gz > 7.55:
            raise AssertionError(f"Madagui Fuel Station footprint violation at ({gx:.3f}, {gy:.3f}, {gz:.3f})!")

    out_path = os.path.join(HEROES_DIR, "hero_madagui_fuel_station.glb")
    res = tku.export_toe3_glb([obj], out_path, tex_uri_map=TEX_URI_MAP_S19)
    patch_glb_materials(
        out_path,
        {
            "mat_madagui_fuel_canopy_trim": {"baseColorFactor": [0.76, 0.76, 0.74, 1.0], "roughnessFactor": 0.62, "metallicFactor": 0.06},
            "mat_madagui_fuel_office_stucco": {"baseColorFactor": [0.81, 0.80, 0.78, 1.0], "roughnessFactor": 0.84, "normalScale": 0.34},
            "mat_madagui_fuel_conc_steel": {"baseColorFactor": [0.81, 0.80, 0.78, 1.0], "normalScale": 0.35},
            # Glossy enamel fuel pumps: vn_km04_bridge_river_orm.G (~0.46) * 0.65 = ~0.30 (in [0.25..0.35]!)
            "mat_madagui_fuel_pump_enamel": {"baseColorFactor": [0.82, 0.81, 0.80, 1.0], "roughnessFactor": 0.65, "force_roughness_factor": True},
            "mat_madagui_fuel_orange_stripe": {"baseColorFactor": [0.64, 0.21, 0.026, 1.0], "roughnessFactor": 0.48, "metallicFactor": 0.06},
            "mat_madagui_fuel_reflective_glass": {"baseColorFactor": [0.06, 0.12, 0.17, 1.0], "roughnessFactor": 0.08, "metallicFactor": 0.20},
        },
    )
    res["bytes"] = os.path.getsize(out_path)
    res["bevel"] = bev
    res["ao"] = ao
    assert 2200 <= res["tris"] <= 3000, f"hero_madagui_fuel_station tris={res['tris']} outside [2200..3000]"
    print(f"  [FUEL_STATION] tris={res['tris']} (target 2200..3000) | bev={bev} | ao={ao} | CLEARANCE=PASS (Z=[+3.0..+7.2], Y>=6.05m)")
    return res


# ===========================================================================
# 3. hero_madagui_eco_forest_gate.glb (1,800-2,600 tris, 18x6x7.8m, arch |X|<=4.8m, Y>=5.30m)
#    Iconic Cong Rung Sinh Thai Madagui: tapered granite pylons, boulders, timber arch & tiered terracotta roofs!
# ===========================================================================
def build_03_hero_madagui_eco_forest_gate() -> dict:
    tku.clear_blender_scene()

    # Named with "park_granite" so SectorAssetSanitizer binds vn_granite_triplanar.gdshader at crisp 0.24 scale!
    m_granite = tku.make_external_pbr_mat(
        "mat_madagui_gate_park_granite",
        albedo_path="vn_dabachong_granite_albedo.jpg",
        normal_path="vn_dabachong_granite_normal.png",
        roughness=0.88,
        metallic=0.0,
        normal_strength=0.58,
    )
    m_drystone = tku.make_external_pbr_mat(
        "mat_madagui_gate_riverbank_stone",
        albedo_path="vn_rev63_riverbank_stone_albedo.jpg",
        normal_path="vn_rev63_riverbank_stone_normal.png",
        roughness=0.88,
        metallic=0.0,
        normal_strength=0.54,
    )
    m_timber = tku.make_external_pbr_mat(
        "mat_madagui_gate_dark_timber",
        albedo_path="vn_langa_raft_pbr_albedo.jpg",
        normal_path="vn_langa_raft_pbr_normal.png",
        roughness=0.78,
        metallic=0.0,
        normal_strength=0.38,
    )
    m_roof = tku.make_external_pbr_mat(
        "mat_madagui_gate_terra_roof",
        albedo_path="vn_materials_roof_albedo.jpg",
        normal_path="vn_materials_roof_normal.png",
        orm_path="vn_materials_roof_orm.png",
        roughness=0.84,
        metallic=0.0,
        normal_strength=0.40,
    )
    m_gold_trim = make_untextured_mat("mat_madagui_gate_carved_gold", (0.58, 0.42, 0.12), roughness=0.54, metallic=0.12)

    mats = [m_granite, m_drystone, m_timber, m_roof, m_gold_trim]
    M_GRAN, M_DRY, M_TIMB, M_ROOF, M_GOLD = 0, 1, 2, 3, 4

    bm = bmesh.new()

    # Exact Frozen Contract:
    # - Ground center (0, 0, 0), faces +Z, X in [-9.0..+9.0] (18.0 m), Z in [-3.0..+3.0] (6.0 m), H ~ 7.8 m
    # - Twin tapered highland granite-stone gateway pylons at X = +-6.2 m
    #   (central clear archway X in [-4.8..+4.8], overhead beam bottom Y >= 5.30 m!)
    # - Flanking dry-stone garden walls & rugged boulders, dark-timber crossbeams, tiered terracotta pavilion roofs, carved timber sign panel

    pylon_x = 6.20

    # 1. Twin Tapered Highland Granite Gateway Pylons (X = +-6.20 m, inner edge strictly >= 4.90 m > 4.80 m!)
    for side in (-1.0, +1.0):
        px = side * pylon_x
        # Stepped broad granite plinth base (W=2.56m -> X_in = 4.92m > 4.80m!, D=2.60m, Y=0.00..0.92m)
        add_box_g(bm, (px, 0.46, 0.0), (2.56, 0.92, 2.60), UV_GRANITE_FULL, M_GRAN, skip_bottom=True)
        # Beveled stone plinth coping collar (Y = 0.92..1.08 m)
        add_box_g(bm, (px, 1.00, 0.0), (2.62, 0.16, 2.66), UV_ROOF_OLIVE_CONC, M_ROOF)
        # Main tapered highland granite pylon shaft (Y = 1.08..5.40 m, W=2.22->1.68 m, D=2.18->1.64 m)
        add_tapered_frustum_g(bm, px, 0.0, 1.08, 5.40, 2.22, 2.18, 1.68, 1.64, UV_GRANITE_FULL, M_GRAN, skip_bottom=True, skip_top=True)
        # Stepped timber-and-stone pylon capital collar (Y = 5.40..5.86 m)
        add_box_g(bm, (px, 5.54, 0.0), (1.96, 0.28, 1.92), UV_TIMBER_DARK_BEAM, M_TIMB)
        add_box_g(bm, (px, 5.77, 0.0), (2.28, 0.18, 2.24), UV_TIMBER_DARK_PLANK, M_TIMB)
        # Decorative carved timber vertical pilasters & highland lantern brackets on +Z and -Z pylon faces
        for z_f in (+1.0, -1.0):
            add_box_g(bm, (px, 3.22, z_f * 1.00), (0.62, 2.85, 0.14), UV_TIMBER_DARK_PLANK, M_TIMB)
            add_box_g(bm, (px, 3.22, z_f * 1.09), (0.44, 2.45, 0.06), UV_TIMBER_CARVED_PANEL, M_GOLD)
            # Small stone/timber highland lantern housing at eye-level shoulder (Y = 2.25..2.85)
            add_box_g(bm, (px, 2.55, z_f * 1.24), (0.38, 0.52, 0.36), UV_TIMBER_DARK_BEAM, M_TIMB)

        # Tiered Pitched Terracotta Pavilion Roof Capping Each Pylon (Y = 5.84..7.05 m, sealed wooden soffit!)
        add_hipped_pavilion_roof_g(
            bm, cx=px, cz=0.0, y_eave=5.84, y_ridge=7.02,
            w_eave=3.55, d_eave=3.45, ridge_len_x=1.05, thick=0.10,
            uv_tile=UV_ROOF_CLAY_TILE, uv_soffit=UV_TIMBER_DARK_PLANK, uv_trim=UV_TIMBER_DARK_BEAM,
            mat_tile=M_ROOF, mat_soffit=M_TIMB, mat_trim=M_TIMB, n_bays_x=2,
        )
        # Supporting angled timber eave brackets under pylon roof corners (strictly Y >= 5.36 m!)
        for bx_o in (-1.0, +1.0):
            for bz_o in (-1.0, +1.0):
                add_strut_g(
                    bm,
                    (px + bx_o * 0.78, 5.38, bz_o * 0.76),
                    (px + bx_o * 1.48, 5.80, bz_o * 1.42),
                    0.052, 4, UV_TIMBER_DARK_BEAM, M_TIMB,
                )

        # 2. Low Flanking Dry-Stone Garden Walls (X = +-7.35..+-8.85 m) & Rugged Highland Granite Boulders!
        wx_c = side * 8.10
        add_box_g(bm, (wx_c, 0.56, 0.0), (1.54, 1.12, 0.68), UV_DRYSTONE_FULL, M_DRY, skip_bottom=True)
        add_box_g(bm, (wx_c, 1.18, 0.0), (1.64, 0.14, 0.80), UV_GRANITE_HALF, M_GRAN)
        # Outer garden end-pier at X = +-8.62 m (strictly within X in [-9.0..+9.0]!)
        add_box_g(bm, (side * 8.62, 0.86, 0.0), (0.60, 1.72, 0.82), UV_GRANITE_FULL, M_GRAN, skip_bottom=True)
        add_box_g(bm, (side * 8.62, 1.78, 0.0), (0.68, 0.14, 0.90), UV_TIMBER_DARK_BEAM, M_TIMB)
        # Miniature pitched terracotta stone-lantern cap atop each outer garden pier!
        add_hipped_pavilion_roof_g(
            bm, cx=side * 8.62, cz=0.0, y_eave=1.86, y_ridge=2.24,
            w_eave=0.74, d_eave=0.96, ridge_len_x=0.22, thick=0.05,
            uv_tile=UV_ROOF_CLAY_TILE, uv_soffit=UV_TIMBER_DARK_PLANK, uv_trim=UV_TIMBER_DARK_BEAM,
            mat_tile=M_ROOF, mat_soffit=M_TIMB, mat_trim=M_TIMB, n_bays_x=1,
        )

        # Rugged highland granite boulder cluster landscaping flanking the gate apron (strictly |X| >= 5.20, Z in [-2.8..+2.8]!)
        add_sculpted_boulder_g(bm, side * 7.75, 0.0, +1.48, 0.96, 1.16, 0.92, seed=1.4 + side * 2.1, mat_idx=M_GRAN)
        add_sculpted_boulder_g(bm, side * 6.92, 0.0, +2.02, 0.72, 0.76, 0.68, seed=3.7 + side * 1.3, mat_idx=M_GRAN)
        add_sculpted_boulder_g(bm, side * 8.05, 0.0, -1.35, 0.82, 0.92, 0.80, seed=5.2 - side * 1.7, mat_idx=M_GRAN)
        add_sculpted_boulder_g(bm, side * 7.05, 0.0, -1.92, 0.62, 0.64, 0.58, seed=7.8 + side * 0.9, mat_idx=M_GRAN)

        # Carved highland lantern rooflets & support corbels on +Z and -Z pylon faces
        for z_f in (+1.0, -1.0):
            add_box_g(bm, (px, 2.86, z_f * 1.24), (0.48, 0.10, 0.46), UV_TIMBER_DARK_BEAM, M_TIMB)
            add_box_g(bm, (px, 2.24, z_f * 1.24), (0.44, 0.09, 0.42), UV_TIMBER_DARK_BEAM, M_TIMB)
            add_strut_g(bm, (px, 1.92, z_f * 1.02), (px, 2.24, z_f * 1.34), 0.042, 4, UV_TIMBER_DARK_BEAM, M_TIMB)

    # 3. Heavy Dark-Timber Arch Crossbeams Spanning Between Pylons (strictly bottom Y >= 5.36 m >= 5.30 m!)
    # Lower twin longitudinal timber girders (Y = 5.36..5.74 m, Z = +-0.58 m)
    for z_g in (-0.58, +0.58):
        add_tiled_box_x(bm, (0.0, 5.55, z_g), (11.40, 0.38, 0.34), n_bays_x=3, uv_front=UV_TIMBER_DARK_BEAM, mat_idx=M_TIMB, skip_bottom=False)
    # Upper crown crossbeams & cross-tie joists (Y = 6.18..6.48 m)
    for z_g in (-0.66, +0.66):
        add_tiled_box_x(bm, (0.0, 6.32, z_g), (11.60, 0.28, 0.28), n_bays_x=3, uv_front=UV_TIMBER_DARK_BEAM, mat_idx=M_TIMB, skip_bottom=False)
    for x_j in (-4.40, -2.20, 0.0, +2.20, +4.40):
        add_box_g(bm, (x_j, 5.56, 0.0), (0.24, 0.30, 1.56), UV_TIMBER_DARK_BEAM, M_TIMB, skip_bottom=False)
        add_box_g(bm, (x_j, 6.30, 0.0), (0.22, 0.24, 1.88), UV_TIMBER_DARK_BEAM, M_TIMB, skip_bottom=False)
        # Vertical timber king-posts framing the carved sign register between lower & upper beams
        add_box_g(bm, (x_j, 5.94, +0.58), (0.20, 0.56, 0.20), UV_TIMBER_DARK_BEAM, M_TIMB)
        add_box_g(bm, (x_j, 5.94, -0.58), (0.20, 0.56, 0.20), UV_TIMBER_DARK_BEAM, M_TIMB)

    # Diagonal heavy timber arch haunch braces at pylon shoulders (strictly outside |X| >= 4.84 m OR Y >= 5.36 m!)
    for side in (-1.0, +1.0):
        for z_g in (-0.58, +0.58):
            add_strut_g(bm, (side * 5.32, 4.72, z_g), (side * 4.84, 5.38, z_g), 0.095, 5, UV_TIMBER_DARK_BEAM, M_TIMB)

    # 4. Carved Highland Timber Sign Panel Across Top Arch (+Z & -Z faces, Y = 5.42..6.36 m, 100% secular & brand-free!)
    add_tiled_box_x(bm, (0.0, 5.89, 0.0), (8.90, 0.88, 0.96), n_bays_x=3, uv_front=UV_TIMBER_CARVED_PANEL, mat_idx=M_TIMB, uv_back=UV_TIMBER_CARVED_PANEL, skip_bottom=False)
    for side_z in (+1.0, -1.0):
        zp = side_z * 0.52
        # Carved outer molding border + warm golden-ochre decorative highland relief bars (0 real brands!)
        add_box_g(bm, (0.0, 6.26, zp), (8.45, 0.08, 0.06), (0.0, 0.0, 1.0, 1.0), M_GOLD)
        add_box_g(bm, (0.0, 5.52, zp), (8.45, 0.08, 0.06), (0.0, 0.0, 1.0, 1.0), M_GOLD)
        add_box_g(bm, (-4.18, 5.89, zp), (0.08, 0.74, 0.06), (0.0, 0.0, 1.0, 1.0), M_GOLD)
        add_box_g(bm, (+4.18, 5.89, zp), (0.08, 0.74, 0.06), (0.0, 0.0, 1.0, 1.0), M_GOLD)
        # Carved central wooden relief lettering bars ("RUNG SINH THAI MADAGUI" neutral silhouette!)
        add_box_g(bm, (0.0, 6.02, zp + side_z * 0.02), (6.40, 0.16, 0.04), (0.0, 0.0, 1.0, 1.0), M_GOLD)
        add_box_g(bm, (0.0, 5.74, zp + side_z * 0.02), (4.80, 0.13, 0.04), (0.0, 0.0, 1.0, 1.0), M_GOLD)

    # 5. Grand Central Sweeping Terracotta-Tile Highland Pavilion Roof (Y = 6.38..7.78 m, sealed timber soffit!)
    add_hipped_pavilion_roof_g(
        bm, cx=0.0, cz=0.0, y_eave=6.38, y_ridge=7.76,
        w_eave=11.40, d_eave=4.30, ridge_len_x=6.80, thick=0.11,
        uv_tile=UV_ROOF_CLAY_TILE, uv_soffit=UV_TIMBER_DARK_PLANK, uv_trim=UV_TIMBER_DARK_BEAM,
        mat_tile=M_ROOF, mat_soffit=M_TIMB, mat_trim=M_TIMB, n_bays_x=3,
    )

    bm.normal_update()
    obj = bm_to_object("Hero_Madagui_EcoForestGate", bm, mats, smooth=False)

    bev = tku.apply_bevel_weighted_normals(
        obj, width_m=0.022, angle_limit_deg=35.0,
        only_materials={"mat_madagui_gate_dark_timber", "mat_madagui_gate_riverbank_stone"},
        min_edge_len_m=0.42, max_edge_count=46,
    )
    ao = tku.bake_vertex_ao_and_dirt(obj, dirt_height_m=1.05, dirt_min=0.56, ao_samples=16, ao_dist_m=2.20, ao_strength=0.42)

    # MECHANICAL CLEARANCE SELF-ASSERTION:
    # Central clear archway X in [-4.80..+4.80], Y < 5.30 MUST BE 100% EMPTY!
    for v in obj.data.vertices:
        gx, gy, gz = v.co.x, v.co.z, -v.co.y
        if abs(gx) <= 4.80 and gy < 5.30:
            raise AssertionError(f"Eco Forest Gate archway clearance violation at ({gx:.3f}, {gy:.3f}, {gz:.3f})!")
        if abs(gx) > 9.05 or abs(gz) > 3.05 or gy < -0.02 or gy > 7.98:
            raise AssertionError(f"Eco Forest Gate envelope violation at ({gx:.3f}, {gy:.3f}, {gz:.3f})!")

    out_path = os.path.join(HEROES_DIR, "hero_madagui_eco_forest_gate.glb")
    res = tku.export_toe3_glb([obj], out_path, tex_uri_map=TEX_URI_MAP_S19)
    patch_glb_materials(
        out_path,
        {
            "mat_madagui_gate_park_granite": {"baseColorFactor": [0.80, 0.79, 0.77, 1.0], "roughnessFactor": 0.88, "normalScale": 0.58},
            "mat_madagui_gate_riverbank_stone": {"baseColorFactor": [0.78, 0.78, 0.75, 1.0], "roughnessFactor": 0.88, "normalScale": 0.54},
            "mat_madagui_gate_dark_timber": {"baseColorFactor": [0.80, 0.78, 0.75, 1.0], "roughnessFactor": 0.78, "normalScale": 0.38},
            "mat_madagui_gate_terra_roof": {"baseColorFactor": [0.82, 0.80, 0.77, 1.0], "normalScale": 0.40},
            "mat_madagui_gate_carved_gold": {"baseColorFactor": [0.58, 0.42, 0.12, 1.0], "roughnessFactor": 0.54, "metallicFactor": 0.12},
        },
    )
    res["bytes"] = os.path.getsize(out_path)
    res["bevel"] = bev
    res["ao"] = ao
    assert 1800 <= res["tris"] <= 2600, f"hero_madagui_eco_forest_gate tris={res['tris']} outside [1800..2600]"
    print(f"  [ECO_FOREST_GATE] tris={res['tris']} (target 1800..2600) | bev={bev} | ao={ao} | CLEARANCE=PASS (|X|<=4.80m, Y>=5.36m)")
    return res


# ===========================================================================
# 4. hero_madagui_rest_stop.glb (2,400-3,200 tris, 28x15.5m, open bay |X|<=12.2, Z=[0..7.5], Y>=6.15m)
#    Iconic Tram Dung Chan Madagui (+6h): cantilevered coach canopy + tiered terracotta highland rest pavilion!
# ===========================================================================
def build_04_hero_madagui_rest_stop() -> dict:
    tku.clear_blender_scene()

    m_plaster = tku.make_external_pbr_mat(
        "mat_madagui_rest_cream_plaster",
        albedo_path="vn_rev63_street_chaos_albedo.jpg",
        normal_path="vn_rev63_street_chaos_normal.png",
        roughness=0.84,
        metallic=0.0,
        normal_strength=0.34,
    )
    m_roof = tku.make_external_pbr_mat(
        "mat_madagui_rest_terra_tile",
        albedo_path="vn_materials_roof_albedo.jpg",
        normal_path="vn_materials_roof_normal.png",
        orm_path="vn_materials_roof_orm.png",
        roughness=0.84,
        metallic=0.0,
        normal_strength=0.38,
    )
    m_timber = tku.make_external_pbr_mat(
        "mat_madagui_rest_dark_timber",
        albedo_path="vn_langa_raft_pbr_albedo.jpg",
        normal_path="vn_langa_raft_pbr_normal.png",
        roughness=0.76,
        metallic=0.0,
        normal_strength=0.36,
    )
    m_stone = tku.make_external_pbr_mat(
        "mat_madagui_rest_stone_plinth",
        albedo_path="vn_rev63_riverbank_stone_albedo.jpg",
        normal_path="vn_rev63_riverbank_stone_normal.png",
        roughness=0.88,
        metallic=0.0,
        normal_strength=0.52,
    )
    m_trim = tku.make_external_pbr_mat(
        "mat_madagui_rest_soffit_trim",
        albedo_path="vn_bonnuoc_architectural_trim_albedo.jpg",
        roughness=0.66,
        metallic=0.06,
    )
    m_glass = tku.make_reflective_glass_mat(
        "mat_madagui_rest_cafe_glass",
        tint=(0.07, 0.14, 0.19, 1.0),
        roughness=0.08,
        metallic=0.20,
    )

    mats = [m_plaster, m_roof, m_timber, m_stone, m_trim, m_glass]
    M_PLAST, M_ROOF, M_TIMB, M_STONE, M_TRIM, M_GLASS = 0, 1, 2, 3, 4, 5

    bm = bmesh.new()

    # Exact Frozen Contract:
    # - Ground center (0, 0, 0), front open drive-through coach bay faces +Z, rear highland rest pavilion at -Z
    # - Footprint: X in [-14.0..+14.0] (28.0 m), Z in [-8.0..+7.5] (15.5 m)
    # - Wide sweeping cantilevered coach-bay canopy: Z in [-0.2..+7.2], X in [-13.4..+13.4], sealed soffit Y >= 6.15 m
    #   Supported ONLY by rear hall wall (Z=-0.8) & 2 slender outer timber/steel corner columns at X = +-12.8, Z = +6.6!
    #   Entire front bay X in [-12.2..+12.2], Z in [0.0..+7.5] 100% open drive-through for 12m sleeper bus!
    # - Rear highland rest hall: Z in [-7.8..-0.8], X in [-12.5..+12.5], tiered pitched terracotta roof,
    #   warm cream matte plaster (>=0.80), stone wainscot plinth, timber brackets, wide 3D recessed cafe windows (<=0.12), sealed eaves!

    y_fl = 0.28
    hx0, hx1 = -12.50, +12.50  # 25.0 m wide
    hz0, hz1 = -7.80, -0.80    # 7.0 m deep
    hw, hd = hx1 - hx0, hz1 - hz0
    y_wain_top = 1.24
    y_wall_top = 6.26

    # 1. Rear Highland Rest Hall Base Plinth (Z in [-7.95..-0.40], strictly Z < 0.00!) + Wide Entrance Steps (Z in [-0.40..-0.06])
    add_tiled_box_x(bm, (0.0, 0.14, -4.18), (25.40, 0.28, 7.56), n_bays_x=6, uv_front=UV_DRYSTONE_FULL, mat_idx=M_STONE, uv_top=UV_ROOF_OLIVE_CONC, skip_bottom=True)
    # Entrance steps strictly behind Z = -0.05 (zero intrusion into Z in [0.0..+7.5]!)
    add_tiled_box_x(bm, (0.0, 0.08, -0.16), (7.20, 0.16, 0.22), n_bays_x=2, uv_front=UV_ROOF_OLIVE_CONC, mat_idx=M_ROOF, skip_bottom=True)
    add_tiled_box_x(bm, (0.0, 0.20, -0.34), (7.20, 0.16, 0.22), n_bays_x=2, uv_front=UV_ROOF_OLIVE_CONC, mat_idx=M_ROOF, skip_bottom=True)

    # Stone Wainscot Plinth Collar around Rear Hall Base (Y = 0.28..1.24 m, strictly Z <= -0.76!)
    # Front split around central glazed doorway (X in [-2.6..+2.6])
    add_tiled_box_x(bm, (-7.55, 0.76, hz1 + 0.02), (9.90, 0.96, 0.08), n_bays_x=3, uv_front=UV_DRYSTONE_FULL, mat_idx=M_STONE, skip_bottom=True)
    add_tiled_box_x(bm, (+7.55, 0.76, hz1 + 0.02), (9.90, 0.96, 0.08), n_bays_x=3, uv_front=UV_DRYSTONE_FULL, mat_idx=M_STONE, skip_bottom=True)
    add_tiled_box_x(bm, (0.0, 0.76, hz0 - 0.02), (25.08, 0.96, 0.08), n_bays_x=6, uv_front=UV_DRYSTONE_FULL, mat_idx=M_STONE, skip_bottom=True)
    for sx_w in (hx0 - 0.02, hx1 + 0.02):
        add_tiled_box_z(bm, (sx_w, 0.76, -4.30), (0.08, 0.96, 7.08), n_bays_z=2, uv_side=UV_DRYSTONE_FULL, mat_idx=M_STONE, skip_bottom=True)

    # Sealed ceiling top slab of rear hall (Y = 6.26 m -> zero sky slivers!)
    add_quad_g(bm, (hx0, y_wall_top, hz1), (hx1, y_wall_top, hz1), (hx1, y_wall_top, hz0), (hx0, y_wall_top, hz0), UV_ROOF_OLIVE_CONC, M_ROOF)

    # 2. Warm Cream Matte Plaster Hall Walls (subdivided <= 4.0 m bays!) + Wide 3D Recessed Cafe Windows!
    wh = y_wall_top - y_fl  # 5.98 m (Y = 0.28..6.26 m)
    # Front (+Z = -0.80 m) facade: Central triple-bay glazed entrance + 4 wide panoramic recessed cafe windows!
    # All sills project <= 0.08 m -> max Z = -0.72 m (well behind Z = 0.00!)
    add_wall_with_openings_g(
        bm, (hx0, y_fl, hz1), hw, wh, "+Z", UV_SC_STUCCO_OCHRE, M_PLAST,
        openings=[
            {"u_c": 3.20,  "v_c": 2.38, "w": 3.60, "h": 2.10, "depth": 0.16, "mullions": 2},
            {"u_c": 7.60,  "v_c": 2.38, "w": 3.40, "h": 2.10, "depth": 0.16, "mullions": 2},
            {"u_c": 12.50, "v_c": 1.65, "w": 4.80, "h": 2.75, "depth": 0.18, "mullions": 3, "sill_overhang": 0.05},
            {"u_c": 17.40, "v_c": 2.38, "w": 3.40, "h": 2.10, "depth": 0.16, "mullions": 2},
            {"u_c": 21.80, "v_c": 2.38, "w": 3.60, "h": 2.10, "depth": 0.16, "mullions": 2},
        ],
        mat_jamb_idx=M_ROOF, mat_frame_idx=M_TIMB, mat_glass_idx=M_GLASS,
        uv_jamb=UV_ROOF_OLIVE_CONC, uv_frame=UV_TIMBER_DARK_BEAM, uv_sill=UV_ROOF_OLIVE_CONC,
        max_tile_w=4.0,
    )
    # Rear (-Z = -7.80 m) wall with 4 recessed highland view windows
    add_wall_with_openings_g(
        bm, (hx1, y_fl, hz0), hw, wh, "-Z", UV_SC_STUCCO_OCHRE, M_PLAST,
        openings=[
            {"u_c": 4.50,  "v_c": 2.45, "w": 3.20, "h": 1.80, "depth": 0.15, "mullions": 2},
            {"u_c": 10.00, "v_c": 2.45, "w": 3.00, "h": 1.80, "depth": 0.15, "mullions": 1},
            {"u_c": 15.00, "v_c": 2.45, "w": 3.00, "h": 1.80, "depth": 0.15, "mullions": 1},
            {"u_c": 20.50, "v_c": 2.45, "w": 3.20, "h": 1.80, "depth": 0.15, "mullions": 2},
        ],
        mat_jamb_idx=M_ROOF, mat_frame_idx=M_TIMB, mat_glass_idx=M_GLASS,
        uv_jamb=UV_ROOF_OLIVE_CONC, uv_frame=UV_TIMBER_DARK_BEAM, uv_sill=UV_ROOF_OLIVE_CONC,
        max_tile_w=4.2,
    )
    # Left (-X = -12.50) & Right (+X = +12.50) side walls with wide recessed cafe windows
    add_wall_with_openings_g(
        bm, (hx0, y_fl, hz0), hd, wh, "-X", UV_SC_STUCCO_OCHRE, M_PLAST,
        openings=[{"u_c": hd * 0.5, "v_c": 2.45, "w": 3.40, "h": 1.85, "depth": 0.15, "mullions": 2}],
        mat_jamb_idx=M_ROOF, mat_frame_idx=M_TIMB, mat_glass_idx=M_GLASS,
        uv_jamb=UV_ROOF_OLIVE_CONC, uv_frame=UV_TIMBER_DARK_BEAM, uv_sill=UV_ROOF_OLIVE_CONC,
        max_tile_w=3.5,
    )
    add_wall_with_openings_g(
        bm, (hx1, y_fl, hz1), hd, wh, "+X", UV_SC_STUCCO_OCHRE, M_PLAST,
        openings=[{"u_c": hd * 0.5, "v_c": 2.45, "w": 3.40, "h": 1.85, "depth": 0.15, "mullions": 2}],
        mat_jamb_idx=M_ROOF, mat_frame_idx=M_TIMB, mat_glass_idx=M_GLASS,
        uv_jamb=UV_ROOF_OLIVE_CONC, uv_frame=UV_TIMBER_DARK_BEAM, uv_sill=UV_ROOF_OLIVE_CONC,
        max_tile_w=3.5,
    )

    # Engaged dark-timber structural pilasters & horizontal highland tie-beam belt across rear hall front (Z <= -0.66!)
    for xp in (-12.50, -6.95, -2.75, +2.75, +6.95, +12.50):
        add_box_g(bm, (xp, 3.30, hz1 + 0.04), (0.34, 5.92, 0.20), UV_TIMBER_DARK_BEAM, M_TIMB, skip_bottom=True)
    add_tiled_box_x(bm, (0.0, 4.18, hz1 + 0.06), (25.24, 0.24, 0.18), n_bays_x=6, uv_front=UV_TIMBER_DARK_BEAM, mat_idx=M_TIMB, skip_bottom=False)
    # Sealed timber eave cornice band around rear & sides of rest hall (Y = 6.12..6.30 m, strictly Z >= -7.96!)
    add_tiled_box_x(bm, (0.0, 6.21, -4.30), (25.60, 0.18, 7.32), n_bays_x=6, uv_front=UV_TIMBER_DARK_BEAM, mat_idx=M_TIMB, skip_bottom=False)

    # 3. Tiered Pitched Terracotta-Tile Highland Roof Over Rear Rest Hall (Y = 6.24..9.45 m, 100% watertight!)
    # Lower main hipped terracotta pavilion roof (X in [-13.6..+13.6], Z in [-7.98..-0.52])
    add_hipped_pavilion_roof_g(
        bm, cx=0.0, cz=-4.25, y_eave=6.26, y_ridge=8.25,
        w_eave=27.20, d_eave=7.44, ridge_len_x=19.20, thick=0.12,
        uv_tile=UV_ROOF_CLAY_TILE, uv_soffit=UV_TIMBER_DARK_PLANK, uv_trim=UV_TIMBER_DARK_BEAM,
        mat_tile=M_ROOF, mat_soffit=M_TIMB, mat_trim=M_TIMB, n_bays_x=6,
    )
    # Upper central ventilated highland pavilion monitor tier (X in [-6.4..+6.4], Z in [-5.65..-2.85], Y = 7.72..9.42 m!)
    # With true 3D recessed reflective clerestory windows on +Z and -Z faces!
    add_wall_with_openings_g(
        bm, (-6.40, 7.72, -2.85), 12.80, 0.72, "+Z", UV_SC_LOUVER, M_PLAST,
        openings=[
            {"u_c": 3.20, "v_c": 0.36, "w": 3.60, "h": 0.44, "depth": 0.12, "mullions": 2, "sill_overhang": 0.03, "lintel": False},
            {"u_c": 9.60, "v_c": 0.36, "w": 3.60, "h": 0.44, "depth": 0.12, "mullions": 2, "sill_overhang": 0.03, "lintel": False},
        ],
        mat_jamb_idx=M_TIMB, mat_frame_idx=M_TIMB, mat_glass_idx=M_GLASS,
        uv_jamb=UV_TIMBER_DARK_BEAM, uv_frame=UV_TIMBER_DARK_BEAM, uv_sill=UV_TIMBER_DARK_BEAM,
        max_tile_w=4.4,
    )
    add_wall_with_openings_g(
        bm, (+6.40, 7.72, -5.65), 12.80, 0.72, "-Z", UV_SC_LOUVER, M_PLAST,
        openings=[
            {"u_c": 3.20, "v_c": 0.36, "w": 3.60, "h": 0.44, "depth": 0.12, "mullions": 2, "sill_overhang": 0.03, "lintel": False},
            {"u_c": 9.60, "v_c": 0.36, "w": 3.60, "h": 0.44, "depth": 0.12, "mullions": 2, "sill_overhang": 0.03, "lintel": False},
        ],
        mat_jamb_idx=M_TIMB, mat_frame_idx=M_TIMB, mat_glass_idx=M_GLASS,
        uv_jamb=UV_TIMBER_DARK_BEAM, uv_frame=UV_TIMBER_DARK_BEAM, uv_sill=UV_TIMBER_DARK_BEAM,
        max_tile_w=4.4,
    )
    # Monitor side & top seal panels
    add_quad_g(bm, (-6.40, 7.72, -5.65), (-6.40, 7.72, -2.85), (-6.40, 8.44, -2.85), (-6.40, 8.44, -5.65), UV_TIMBER_DARK_PLANK, M_TIMB)
    add_quad_g(bm, (+6.40, 7.72, -2.85), (+6.40, 7.72, -5.65), (+6.40, 8.44, -5.65), (+6.40, 8.44, -2.85), UV_TIMBER_DARK_PLANK, M_TIMB)
    add_hipped_pavilion_roof_g(
        bm, cx=0.0, cz=-4.25, y_eave=8.36, y_ridge=9.42,
        w_eave=14.40, d_eave=4.10, ridge_len_x=9.60, thick=0.10,
        uv_tile=UV_ROOF_CLAY_TILE, uv_soffit=UV_TIMBER_DARK_PLANK, uv_trim=UV_TIMBER_DARK_BEAM,
        mat_tile=M_ROOF, mat_soffit=M_TIMB, mat_trim=M_TIMB, n_bays_x=3,
    )
    # Diagonal carved timber eave brackets under rear & side hall eaves (strictly Z >= -7.96!)
    for xb_r in (-11.20, -6.95, -2.75, +2.75, +6.95, +11.20):
        add_strut_g(bm, (xb_r, 5.56, hz0 + 0.04), (xb_r, 6.18, hz0 - 0.15), 0.052, 4, UV_TIMBER_DARK_BEAM, M_TIMB)
    for zb_s in (-6.60, -4.30, -2.00):
        add_strut_g(bm, (hx0, 5.42, zb_s), (hx0 - 0.52, 6.18, zb_s), 0.052, 4, UV_TIMBER_DARK_BEAM, M_TIMB)
        add_strut_g(bm, (hx1, 5.42, zb_s), (hx1 + 0.52, 6.18, zb_s), 0.052, 4, UV_TIMBER_DARK_BEAM, M_TIMB)

    # 4. Wide Sweeping Cantilevered Coach-Bay Canopy (X in [-13.4..+13.4], Z in [-0.2..+7.2], sealed soffit Y >= 6.20 m!)
    #    Supported ONLY by rear hall wall (Z=-0.8) & 2 slender outer timber/steel corner columns at X = +-12.8, Z = +6.6!
    y_can_soffit = 6.22  # strictly >= 6.15 m!
    for sx_c in (-12.80, +12.80):
        # Stone plinth pedestal base (W=0.64m -> X_in = 12.48 m > 12.20 m!)
        add_box_g(bm, (sx_c, 0.44, 6.60), (0.64, 0.88, 0.64), UV_DRYSTONE_FULL, M_STONE, skip_bottom=True)
        add_box_g(bm, (sx_c, 0.92, 6.60), (0.70, 0.08, 0.70), UV_ROOF_OLIVE_CONC, M_ROOF)
        # Slender composite dark-timber & steel corner column (Y = 0.96..6.24 m, W=0.40m -> X_in = 12.60 m > 12.20 m!)
        add_box_g(bm, (sx_c, 3.60, 6.60), (0.40, 5.28, 0.40), UV_TIMBER_DARK_BEAM, M_TIMB, skip_bottom=True)
        # Column capital corbel head (strictly |X| >= 12.35 m and Y >= 6.16 m!)
        add_box_g(bm, (sx_c, 6.28, 6.60), (0.62, 0.24, 0.62), UV_TIMBER_DARK_BEAM, M_TIMB)

    # Sweeping gently pitched cantilevered coach-bay canopy roof (Z = -0.25 -> +7.25 m, underside strictly >= 6.20 m!)
    # Slightly arched/pitched highland profile: rear at Z=-0.25 rises from Y_bot=6.88 -> mid Z=+3.50 Y_bot=6.62 -> front eave Z=+7.25 Y_bot=6.20 m!
    add_sloped_roof_z(
        bm, -13.40, +13.40, 6.38, +7.22, 7.12, -0.22, 0.18,
        UV_ROOF_CLAY_TILE, UV_TRIM_CREAM, UV_TIMBER_DARK_BEAM,
        mat_top=M_ROOF, mat_bot=M_TRIM, mat_edge=M_TIMB, n_bays_x=6,
    )
    # Sealed rear transition apron closing gap between rear hall wall (Z=-0.80) and canopy rear (Z=-0.22) at Y >= 6.22 m!
    add_tiled_box_x(bm, (0.0, 6.68, -0.52), (25.20, 0.88, 0.64), n_bays_x=6, uv_front=UV_TIMBER_DARK_PLANK, mat_idx=M_TIMB, uv_top=UV_ROOF_CLAY_TILE, skip_bottom=False)
    # Bold front dark-timber & cream fascia beam across entire 26.8m open coach bay (Y = 6.20..6.96 m, strictly >= 6.20 m!)
    add_tiled_box_x(bm, (0.0, 6.58, +7.22), (26.84, 0.74, 0.16), n_bays_x=6, uv_front=UV_TIMBER_DARK_BEAM, mat_idx=M_TIMB, uv_back=UV_TIMBER_DARK_PLANK, skip_bottom=False)
    # Clean warm-cream highland frieze accent stripe on front fascia (neutral, 0 real brands!)
    add_tiled_box_x(bm, (0.0, 6.58, +7.32), (16.40, 0.42, 0.05), n_bays_x=4, uv_front=UV_TRIM_CREAM, mat_idx=M_TRIM, skip_bottom=False)

    # Exposed longitudinal steel/timber truss girders & transverse cantilever rafters strictly tucked ABOVE Y >= 6.20 m!
    add_tiled_box_x(bm, (0.0, 6.30, +6.60), (26.20, 0.20, 0.24), n_bays_x=6, uv_front=UV_ROOF_DARK_STEEL, mat_idx=M_ROOF, skip_bottom=False)
    for rx_c in (-12.80, -8.50, -4.25, 0.0, +4.25, +8.50, +12.80):
        add_strut_g(bm, (rx_c, 6.96, -0.68), (rx_c, 6.30, +6.68), 0.075, 4, UV_TIMBER_DARK_BEAM, M_TIMB)
    # Recessed warm soffit bay lighting panels strictly flush at Y >= 6.42 m!
    for lx_r in (-9.20, -3.10, +3.10, +9.20):
        add_box_g(bm, (lx_r, 6.56, +3.50), (1.80, 0.06, 0.48), UV_TRIM_CREAM, M_TRIM, skip_top=True)

    # Subtle authentic highland terrace clay planter pots & wooden traveler benches strictly behind Z = -0.25!
    for px_p in (-4.20, +4.20, -10.80, +10.80):
        add_cyl_g(bm, (px_p, 0.28 + 0.26, -0.52), 0.22, 0.30, 0.52, axis_g="Y", segs=8, mat_idx=M_PLAST, uv_box=UV_SC_CLAY_POT, cap_bot=False)
    for bx_s in (-7.40, +7.40):
        # Cozy dark-timber rest bench tucked along stone wainscot porch (Z in [-0.74..-0.34] < 0.0!)
        add_box_g(bm, (bx_s, 0.28 + 0.44, -0.54), (2.20, 0.07, 0.40), UV_TIMBER_DARK_PLANK, M_TIMB)
        add_box_g(bm, (bx_s, 0.28 + 0.78, -0.71), (2.20, 0.32, 0.06), UV_TIMBER_DARK_PLANK, M_TIMB)
        for blx in (-0.88, +0.88):
            add_box_g(bm, (bx_s + blx, 0.28 + 0.22, -0.54), (0.09, 0.44, 0.36), UV_TIMBER_DARK_BEAM, M_TIMB, skip_bottom=True)

    bm.normal_update()
    obj = bm_to_object("Hero_Madagui_RestStop", bm, mats, smooth=False)

    bev = tku.apply_bevel_weighted_normals(
        obj, width_m=0.018, angle_limit_deg=35.0,
        only_materials={"mat_madagui_rest_dark_timber", "mat_madagui_rest_stone_plinth"},
        min_edge_len_m=0.45, max_edge_count=48,
    )
    ao = tku.bake_vertex_ao_and_dirt(obj, dirt_height_m=0.95, dirt_min=0.58, ao_samples=16, ao_dist_m=2.20, ao_strength=0.40)

    # MECHANICAL CLEARANCE SELF-ASSERTION:
    # Entire front bay X in [-12.20..+12.20], Z in [0.00..+7.50], 0.05 < Y < 6.15 MUST BE 100% OPEN!
    for v in obj.data.vertices:
        gx, gy, gz = v.co.x, v.co.z, -v.co.y
        if (-12.20 <= gx <= 12.20) and (0.00 <= gz <= 7.50) and (0.05 < gy < 6.15):
            raise AssertionError(f"Madagui Rest Stop drive-through bay violation at ({gx:.3f}, {gy:.3f}, {gz:.3f})!")
        if abs(gx) > 14.05 or gz < -8.05 or gz > 7.55:
            raise AssertionError(f"Madagui Rest Stop footprint violation at ({gx:.3f}, {gy:.3f}, {gz:.3f})!")

    out_path = os.path.join(HEROES_DIR, "hero_madagui_rest_stop.glb")
    res = tku.export_toe3_glb([obj], out_path, tex_uri_map=TEX_URI_MAP_S19)
    patch_glb_materials(
        out_path,
        {
            "mat_madagui_rest_cream_plaster": {"baseColorFactor": [0.83, 0.82, 0.79, 1.0], "roughnessFactor": 0.84, "normalScale": 0.34},
            "mat_madagui_rest_terra_tile": {"baseColorFactor": [0.82, 0.80, 0.78, 1.0], "normalScale": 0.38},
            "mat_madagui_rest_dark_timber": {"baseColorFactor": [0.80, 0.78, 0.75, 1.0], "roughnessFactor": 0.76, "normalScale": 0.36},
            "mat_madagui_rest_stone_plinth": {"baseColorFactor": [0.78, 0.78, 0.75, 1.0], "roughnessFactor": 0.88, "normalScale": 0.52},
            "mat_madagui_rest_soffit_trim": {"baseColorFactor": [0.78, 0.78, 0.76, 1.0], "roughnessFactor": 0.66, "metallicFactor": 0.06},
            "mat_madagui_rest_cafe_glass": {"baseColorFactor": [0.07, 0.14, 0.19, 1.0], "roughnessFactor": 0.08, "metallicFactor": 0.20},
        },
    )
    res["bytes"] = os.path.getsize(out_path)
    res["bevel"] = bev
    res["ao"] = ao
    assert 2400 <= res["tris"] <= 3200, f"hero_madagui_rest_stop tris={res['tris']} outside [2400..3200]"
    print(f"  [REST_STOP] tris={res['tris']} (target 2400..3200) | bev={bev} | ao={ao} | CLEARANCE=PASS (|X|<=12.2, Z=[0..7.5], Y>=6.20m)")
    return res


# ===========================================================================
# 5. tree_vn_bamboo_clump_tall.glb (450-650 tris, H~13.5m, W~7.5m, y_min=-0.30m)
#    12 gracefully curving green-gold bamboo culms + airy feathered leaf-card plumes!
# ===========================================================================
def build_05_tree_vn_bamboo_clump_tall() -> dict:
    tku.clear_blender_scene()

    m_culm = tku.make_external_pbr_mat(
        "mat_madagui_bamboo_culm",
        albedo_path="vn_foliage_bark_albedo.jpg",
        normal_path="vn_foliage_bark_normal.png",
        roughness=0.72,
        metallic=0.0,
        double_sided=False,
        normal_strength=0.46,
    )
    m_canopy = tku.make_external_pbr_mat(
        "mat_madagui_bamboo_canopy_mask",
        albedo_path="vn_foliage_atlas_rgba.png",
        roughness=0.78,
        metallic=0.0,
        alpha_mask=True,
        double_sided=True,
    )

    bm_culms = bmesh.new()
    bm_fol = bmesh.new()
    puff_centers_g = []
    face_puff_ids = []

    # 12 gracefully curving green-gold bamboo culms rising from a tight root clump (Y = -0.30 m basal skirt!)
    # 3 tall upright inner core culms (12.2..13.45 m) + 9 gracefully arching outer culms (8.8..12.4 m, spread ~3.5 m)
    # 12 culms x 3 segs x 4 sides = 288 tris!
    culm_defs = [
        # (az_deg, base_r, mid_r, tip_r, tip_h, base_rad)
        (  15.0, 0.22, 0.55, 1.35, 13.45, 0.088),
        ( 138.0, 0.25, 0.62, 1.55, 12.95, 0.085),
        ( 262.0, 0.24, 0.58, 1.48, 12.50, 0.084),
        (  45.0, 0.48, 1.32, 2.85, 11.80, 0.080),
        (  88.0, 0.56, 1.48, 3.15, 10.90, 0.078),
        ( 122.0, 0.52, 1.38, 2.95, 11.35, 0.079),
        ( 168.0, 0.58, 1.54, 3.22, 10.40, 0.076),
        ( 205.0, 0.50, 1.40, 2.98, 11.20, 0.078),
        ( 242.0, 0.55, 1.50, 3.10, 10.15, 0.076),
        ( 285.0, 0.48, 1.34, 2.88, 11.60, 0.079),
        ( 322.0, 0.54, 1.46, 3.05, 10.65, 0.077),
        ( 352.0, 0.46, 1.25, 2.65,  9.45, 0.074),
    ]

    uv_bamboo_feather = (UV_FOL_FROND_TR, UV_FOL_FROND_TR, UV_FOL_LEAF_B_TIGHT)
    for idx, (az_d, br, mr, tr, th, rad0) in enumerate(culm_defs):
        az = math.radians(az_d)
        ca, sa = math.cos(az), math.sin(az)
        # 4 control points along smooth weeping parabolic bamboo arch (zero mid-stem kink!)
        t1_r = br + 0.22 * (tr - br)
        t2_r = br + 0.62 * (tr - br)
        p0 = (ca * br, -0.30, sa * br)
        p1 = (ca * t1_r, th * 0.38, sa * t1_r)
        p2 = (ca * t2_r, th * 0.76, sa * t2_r)
        p3 = (ca * tr, th, sa * tr)
        add_tapered_tube_g(
            bm_culms,
            [p0, p1, p2, p3],
            [rad0, rad0 * 0.80, rad0 * 0.52, 0.022],
            segs=4,
            uv_box=UV_BAMBOO_CULM_NODES,
            mat_idx=0,
            cap_bot=False,
            cap_top=False,
            v_repeats=3.0,
        )

        # Airy feathered bamboo leaf plumes along upper-mid arch (p2) and arching crown tip (p3)!
        _add_foliage_puff_g(
            bm_fol, puff_centers_g, face_puff_ids,
            center_g=(p3[0] + ca * 0.18, p3[1] - 0.18, p3[2] + sa * 0.18),
            n_cards=6 if idx < 3 else 5,
            size_w=2.35 if idx < 3 else 2.20,
            size_h=1.95 if idx < 3 else 1.85,
            spread_r=0.42, spread_y=0.38,
            pitch_range_deg=(14.0, 38.0),
            seed=11.0 + idx * 3.7,
            uv_pair=uv_bamboo_feather,
            clamp_max_y=13.55,
            card_mode="quad",
        )
        _add_foliage_puff_g(
            bm_fol, puff_centers_g, face_puff_ids,
            center_g=(p2[0] + ca * 0.12, p2[1] + 0.25, p2[2] + sa * 0.12),
            n_cards=4,
            size_w=2.15, size_h=1.78,
            spread_r=0.38, spread_y=0.36,
            pitch_range_deg=(16.0, 36.0),
            seed=47.0 + idx * 4.1,
            uv_pair=uv_bamboo_feather,
            card_mode="quad",
        )

    # Graceful basal bamboo shoot / fern skirt around the tight root clump (Y = -0.30..+1.35 m for slopes!)
    for bi in range(4):
        az_b = math.radians(bi * 90.0 + 24.0)
        _add_foliage_puff_g(
            bm_fol, puff_centers_g, face_puff_ids,
            center_g=(math.cos(az_b) * 0.65, 0.35, math.sin(az_b) * 0.65),
            n_cards=4, size_w=1.85, size_h=1.25,
            spread_r=0.34, spread_y=0.14,
            pitch_range_deg=(18.0, 36.0),
            seed=121.0 + bi * 7.3,
            uv_pair=(UV_FOL_FROND_TR, UV_FOL_LEAF_B_TIGHT),
            clamp_min_y=-0.30, clamp_max_y=1.40,
            card_mode="quad",
        )

    # Strictly clamp culm base roots to exact Y = -0.300 m (zero drift below -0.30!)
    for v in bm_culms.verts:
        if v.co.z < -0.30:
            v.co.z = -0.30

    # Gently clamp crown width to ~7.5 m (X, Z in [-3.80..+3.80]) and height to 13.5 m!
    for v in bm_fol.verts:
        v.co.x = max(-3.80, min(3.80, v.co.x))
        v.co.y = max(-3.80, min(3.80, v.co.y))
        v.co.z = max(-0.30, min(13.55, v.co.z))

    culms_obj = bm_to_object("Tree_VN_BambooClumpTall_Culms", bm_culms, [m_culm], smooth=True, vcol=(1.0, 1.0, 1.0, 1.0))
    _paint_stem_root_ao(culms_obj, fork_y=5.5, base_min=0.64)

    # Strictly neutral white COLOR_0=(1,1,1,1) for MultiMesh tint_rgb + organic cluster normals!
    fol_obj = bm_to_object("Tree_VN_BambooClumpTall_Canopy", bm_fol, [m_canopy], smooth=True, vcol=(1.0, 1.0, 1.0, 1.0))
    nrm_info = _apply_organic_cluster_normals(fol_obj, puff_centers_g, face_puff_ids, blend=0.38, upward_bias=0.38)

    out_path = os.path.join(FOLIAGE_DIR, "tree_vn_bamboo_clump_tall.glb")
    res = tku.export_toe3_glb(
        [culms_obj, fol_obj],
        out_path,
        tex_uri_map=TEX_URI_MAP_S19,
        foliage_mats={"mat_madagui_bamboo_canopy_mask": 0.28},
    )
    patch_glb_materials(
        out_path,
        {
            # Natural weathered olive green-gold bamboo culms & desaturated highland bamboo leaves (Rev 6.2 HSV sat <= 0.62!)
            "mat_madagui_bamboo_culm": {"baseColorFactor": [0.74, 0.80, 0.56, 1.0], "roughnessFactor": 0.72, "normalScale": 0.46},
            "mat_madagui_bamboo_canopy_mask": {"baseColorFactor": [0.76, 0.79, 0.72, 1.0], "roughnessFactor": 0.78},
        },
    )
    res["bytes"] = os.path.getsize(out_path)
    res["normals"] = nrm_info
    assert 450 <= res["tris"] <= 650, f"tree_vn_bamboo_clump_tall tris={res['tris']} outside [450..650]"
    print(f"  [BAMBOO_TALL] tris={res['tris']} (target 450..650) | normals={nrm_info}")
    return res


# ===========================================================================
# 6. forest_vn_rainforest_canopy_3t.glb (720-920 tris, ~14x12m, 10/14/17.5m tiers, y_min=-0.35m)
#    Dense 3-tree Madagui highland rainforest emergent cluster + built-in fern/understory skirt!
# ===========================================================================
def _add_rainforest_tree_trunk(
    bm_trunks, bx: float, bz: float, y_bot: float, total_h: float,
    fork_y: float, r_base: float, lean_x: float, lean_z: float,
    n_limbs: int, limb_reach: float, yaw0_deg: float, seed: float, mat_idx: int = 0,
) -> dict:
    bole_top = total_h * 0.76
    h_span = max(2.0, bole_top - y_bot)

    def _sp(yv: float):
        t = max(0.0, min(1.0, (yv - y_bot) / h_span))
        return (
            bx + lean_x * (t ** 1.2) + 0.18 * math.sin(t * math.pi + seed),
            float(yv),
            bz + lean_z * (t ** 1.2) + 0.14 * math.cos(t * math.pi * 1.1 + seed),
        )

    # 5 stations (4 segments) x 6 sides = 48 tris per buttressed rainforest trunk!
    ys = [y_bot, 0.25, fork_y * 0.55, fork_y, bole_top]
    rs = [r_base * 1.42, r_base * 1.05, r_base * 0.78, r_base * 0.62, r_base * 0.28]
    pts = [_sp(y) for y in ys]
    add_tapered_tube_g(bm_trunks, pts, rs, segs=6, uv_box=UV_BARK_RAINFOREST, mat_idx=mat_idx, v_repeats=2.5)

    # Spreading rainforest umbrella scaffold boughs (3 sides x 2 segs = 12 tris each!)
    limbs = []
    y0_rad = math.radians(yaw0_deg)
    for li in range(n_limbs):
        az = y0_rad + (2.0 * math.pi * li / float(n_limbs)) + 0.22 * math.sin(li * 2.3 + seed)
        ca, sa = math.cos(az), math.sin(az)
        ly0 = fork_y + (bole_top - fork_y) * (0.15 + 0.65 * (li / float(max(1, n_limbs - 1))))
        p0 = _sp(ly0)
        reach = limb_reach * (0.86 + 0.22 * (0.5 + 0.5 * math.cos(li * 1.9 + seed)))
        ly2 = min(total_h - 1.55, ly0 + 1.85 + 0.45 * (li % 2))
        ly1 = ly0 + 0.58 * (ly2 - ly0)
        p1 = (p0[0] + ca * reach * 0.54, ly1, p0[2] + sa * reach * 0.54)
        p2 = (p0[0] + ca * reach, ly2, p0[2] + sa * reach)
        add_tapered_tube_g(
            bm_trunks, [p0, p1, p2], [r_base * 0.36, r_base * 0.22, 0.045],
            segs=3, uv_box=UV_BARK_RAINFOREST, mat_idx=mat_idx,
        )
        limbs.append({"mid": p1, "tip": p2, "az": az})
    return {"bole_top": _sp(bole_top), "limbs": limbs, "total_h": total_h}


def build_06_forest_vn_rainforest_canopy_3t() -> dict:
    tku.clear_blender_scene()

    m_bark = tku.make_external_pbr_mat(
        "mat_madagui_rainforest_bark",
        albedo_path="vn_foliage_bark_albedo.jpg",
        normal_path="vn_foliage_bark_normal.png",
        roughness=0.86,
        metallic=0.0,
        double_sided=False,
        normal_strength=0.54,
    )
    m_canopy = tku.make_external_pbr_mat(
        "mat_madagui_rainforest_canopy_mask",
        albedo_path="vn_foliage_atlas_rgba.png",
        roughness=0.80,
        metallic=0.0,
        alpha_mask=True,
        double_sided=True,
    )

    bm_trunks = bmesh.new()
    bm_crowns = bmesh.new()
    puff_centers_g = []
    face_puff_ids = []

    # 3 Multi-Tier Highland Rainforest Trees: 10.6 m (lower-mid), 14.2 m (sub-canopy), 17.5 m (emergent giant!)
    # Cohesive staggered cluster filling ~14 m x 12 m footprint with interlocking tiers!
    tree_specs = [
        # (bx, bz, total_h, fork_y, r_base, lean_x, lean_z, n_limbs, limb_reach, yaw0, seed)
        (-3.05, +1.25, 10.60, 4.30, 0.31, -0.32, +0.22, 3, 2.65,  15.0, 11.0),  # 10.6m mid-tier tree
        (+3.45, -1.15, 14.20, 6.50, 0.37, +0.30, -0.20, 4, 2.85, -24.0, 33.0),  # 14.2m canopy tree
        (-0.15, -0.45, 17.50, 9.10, 0.44, +0.16, +0.14, 4, 3.25,  42.0, 57.0),  # 17.5m emergent giant!
    ]
    uv_broad = (UV_FOL_LEAF_A_TIGHT, UV_FOL_LEAF_B_TIGHT)
    uv_lance = (UV_FOL_LEAF_B_TIGHT, UV_FOL_LEAF_A_TIGHT)

    for tidx, (bx, bz, th, fy, rb, lx, lz, n_l, l_reach, y0d, sd) in enumerate(tree_specs):
        ti = _add_rainforest_tree_trunk(
            bm_trunks, bx=bx, bz=bz, y_bot=-0.35, total_h=th, fork_y=fy,
            r_base=rb, lean_x=lx, lean_z=lz, n_limbs=n_l, limb_reach=l_reach,
            yaw0_deg=y0d, seed=sd, mat_idx=0,
        )
        sw_base = 3.20 + tidx * 0.45
        sh_base = 2.60 + tidx * 0.30

        # Spreading umbrella sub-crowns anchored to each limb tip + mid-bough bridging clusters!
        for li, lb in enumerate(ti["limbs"]):
            tip = lb["tip"]
            mid = lb["mid"]
            az = lb["az"]
            _add_foliage_puff_g(
                bm_crowns, puff_centers_g, face_puff_ids,
                center_g=(tip[0] + math.cos(az) * 0.42, tip[1] + 0.55, tip[2] + math.sin(az) * 0.42),
                n_cards=8 if tidx == 2 else 7,
                size_w=sw_base, size_h=sh_base,
                spread_r=0.68, spread_y=0.38,
                pitch_range_deg=(20.0, 42.0),
                seed=sd + li * 4.7,
                uv_pair=uv_broad if li % 2 == 0 else uv_lance,
                clamp_max_y=th,
                card_mode="quad",
            )
            _add_foliage_puff_g(
                bm_crowns, puff_centers_g, face_puff_ids,
                center_g=(mid[0] + math.cos(az) * 0.22, mid[1] + 0.85, mid[2] + math.sin(az) * 0.22),
                n_cards=4,
                size_w=sw_base * 0.88, size_h=sh_base * 0.88,
                spread_r=0.48, spread_y=0.32,
                pitch_range_deg=(22.0, 44.0),
                seed=sd + 67.0 + li * 3.3,
                uv_pair=uv_lance if li % 2 == 0 else uv_broad,
                clamp_max_y=th,
                card_mode="quad",
            )

        # Sunlit spreading umbrella crown cap for each tier (10m / 14m / 17.5m!)
        bt = ti["bole_top"]
        y_cap = th - 1.35
        for ci, (ox, oz, sd_off, cmode) in enumerate((
            (+1.15, +0.95, 19.0, "quad"),
            (-1.10, -0.90, 29.0, "quad"),
            (+0.15, -0.10, 41.0, "pent"),
        )):
            _add_foliage_puff_g(
                bm_crowns, puff_centers_g, face_puff_ids,
                center_g=(bt[0] + ox, y_cap + (0.25 if ci == 2 else -0.35), bt[2] + oz),
                n_cards=8 if (tidx == 2 and ci == 2) else 7,
                size_w=sw_base + 0.35, size_h=sh_base + 0.15,
                spread_r=0.64, spread_y=0.36,
                pitch_range_deg=(24.0, 46.0),
                seed=sd + sd_off,
                uv_pair=uv_broad if ci % 2 == 0 else uv_lance,
                clamp_max_y=th,
                card_mode=cmode,
            )

    # Mid-canopy lush interconnecting vine/foliage bridges uniting the 3 rainforest tiers
    for (mx, my, mz, sd) in ((-1.85, 8.20, +0.55, 105.0), (+1.85, 10.60, -0.85, 119.0), (0.05, 13.80, -0.55, 137.0)):
        _add_foliage_puff_g(
            bm_crowns, puff_centers_g, face_puff_ids,
            center_g=(mx, my, mz), n_cards=7, size_w=3.60, size_h=2.85,
            spread_r=0.68, spread_y=0.38, pitch_range_deg=(22.0, 42.0),
            seed=sd, uv_pair=uv_lance, card_mode="quad",
        )

    # Built-in Basal Tropical Fern & Understory Skirt descending cleanly to Y = -0.35 m for hillside slopes!
    skirt_clumps = [
        (-4.55, 0.58, +1.45, 9, 2.85, 1.85, 0.72, 201.0),
        (-1.45, 0.65, +2.35, 8, 3.00, 1.90, 0.75, 217.0),
        (+1.75, 0.62, +1.55, 8, 2.95, 1.85, 0.74, 233.0),
        (+4.45, 0.58, -1.25, 9, 2.85, 1.85, 0.72, 249.0),
        (-0.35, 0.72, -1.85, 9, 3.10, 1.95, 0.78, 265.0),
        (-3.35, 0.55, -2.05, 8, 2.80, 1.80, 0.70, 281.0),
    ]
    for (sx, sy, sz, nc, sw, sh, sr, ssd) in skirt_clumps:
        _add_foliage_puff_g(
            bm_crowns, puff_centers_g, face_puff_ids,
            center_g=(sx, sy, sz), n_cards=nc, size_w=sw, size_h=sh,
            spread_r=sr, spread_y=0.22, pitch_range_deg=(16.0, 38.0),
            seed=ssd, uv_pair=(UV_FOL_FROND_TR, UV_FOL_LEAF_A_TIGHT),
            clamp_min_y=-0.35, clamp_max_y=2.15, card_mode="quad",
        )

    # Strictly clamp trunk root bases to exact Y = -0.350 m!
    for v in bm_trunks.verts:
        if v.co.z < -0.35:
            v.co.z = -0.35

    # Enforce clean ~14 m x 12 m x 17.5 m footprint envelope (with basal skirt reaching -0.35 m!)
    for v in bm_crowns.verts:
        v.co.x = max(-7.10, min(7.10, v.co.x))
        v.co.y = max(-6.10, min(6.10, v.co.y))
        v.co.z = max(-0.35, min(17.55, v.co.z))

    trunks_obj = bm_to_object("Forest_VN_RainforestCanopy3T_Trunks", bm_trunks, [m_bark], smooth=True, vcol=(1.0, 1.0, 1.0, 1.0))
    _paint_stem_root_ao(trunks_obj, fork_y=5.2, base_min=0.62)

    # Strictly neutral white COLOR_0=(1,1,1,1) for MultiMesh tint_rgb!
    crowns_obj = bm_to_object("Forest_VN_RainforestCanopy3T_Canopy", bm_crowns, [m_canopy], smooth=True, vcol=(1.0, 1.0, 1.0, 1.0))
    nrm_info = _apply_organic_cluster_normals(crowns_obj, puff_centers_g, face_puff_ids, blend=0.40, upward_bias=0.38)

    out_path = os.path.join(FOLIAGE_DIR, "forest_vn_rainforest_canopy_3t.glb")
    res = tku.export_toe3_glb(
        [trunks_obj, crowns_obj],
        out_path,
        tex_uri_map=TEX_URI_MAP_S19,
        foliage_mats={"mat_madagui_rainforest_canopy_mask": 0.28},
    )
    patch_glb_materials(
        out_path,
        {
            "mat_madagui_rainforest_bark": {"baseColorFactor": [0.76, 0.75, 0.72, 1.0], "roughnessFactor": 0.86, "normalScale": 0.54},
            "mat_madagui_rainforest_canopy_mask": {"baseColorFactor": [0.74, 0.78, 0.71, 1.0], "roughnessFactor": 0.80},
        },
    )
    res["bytes"] = os.path.getsize(out_path)
    res["normals"] = nrm_info
    assert 720 <= res["tris"] <= 920, f"forest_vn_rainforest_canopy_3t tris={res['tris']} outside [720..920]"
    print(f"  [RAINFOREST_3T] tris={res['tris']} (target 720..920) | normals={nrm_info}")
    return res


# ===========================================================================
# MATHEMATICAL GLTF BACKFACE-CULLING & OUTWARD WINDING AUDIT
# ===========================================================================
def _read_glb_tris_with_mats(glb_path: str):
    with open(glb_path, "rb") as f:
        data = f.read()
    json_len, _ = struct.unpack_from("<I4s", data, 12)
    gltf = json.loads(data[20:20 + json_len].decode("utf-8"))
    bin_off = 20 + json_len
    bin_len, _ = struct.unpack_from("<I4s", data, bin_off)
    bin_data = data[bin_off + 8:bin_off + 8 + bin_len]

    mats = [m.get("name", "") for m in gltf.get("materials", [])]
    tris = []
    for mesh in gltf.get("meshes", []):
        for prim in mesh.get("primitives", []):
            mname = mats[prim["material"]] if "material" in prim and prim["material"] < len(mats) else ""
            p_acc = gltf["accessors"][prim["attributes"]["POSITION"]]
            p_bv = gltf["bufferViews"][p_acc["bufferView"]]
            p_off = p_bv.get("byteOffset", 0) + p_acc.get("byteOffset", 0)
            p_str = p_bv.get("byteStride", 12)
            pts = [Vector(struct.unpack_from("<fff", bin_data, p_off + i * p_str)) for i in range(p_acc["count"])]

            if "indices" in prim:
                i_acc = gltf["accessors"][prim["indices"]]
                i_bv = gltf["bufferViews"][i_acc["bufferView"]]
                i_off = i_bv.get("byteOffset", 0) + i_acc.get("byteOffset", 0)
                ct = i_acc["componentType"]
                fmt, sz = ("H", 2) if ct == 5123 else (("I", 4) if ct == 5125 else ("B", 1))
                idxs = [struct.unpack_from("<" + fmt, bin_data, i_off + k * sz)[0] for k in range(i_acc["count"])]
            else:
                idxs = list(range(len(pts)))
            for k in range(0, len(idxs), 3):
                tris.append((pts[idxs[k]], pts[idxs[k + 1]], pts[idxs[k + 2]], mname))
    return tris


def audit_stage19_outward_normals(results: list) -> None:
    """Mathematically verify Godot Forward Mobile backface-culling outward winding & sealed soffits."""
    print("\n=== STAGE-19 BACKFACE-CULLING & OUTWARD WINDING AUDIT ===")
    for r in results:
        fname = os.path.basename(r["path"])
        if fname.startswith(("tree_", "forest_")):
            continue
        tris = _read_glb_tris_with_mats(r["path"])
        bad = []
        glass_checked = 0
        soffit_dn = 0
        roof_up = 0
        for (v0, v1, v2, mname) in tris:
            n_raw = (v1 - v0).cross(v2 - v0)
            if n_raw.length < 1e-6:
                continue
            n = n_raw.normalized()
            cen = (v0 + v1 + v2) / 3.0

            if "glass" in mname:
                glass_checked += 1
                if fname == "hero_madagui_fuel_station.glb":
                    if cen.z > 1.5 and cen.z < 2.2:
                        if cen.z > 1.85 and n.z < 0.85:
                            bad.append(f"fuel pump +Z glass inverted at {tuple(round(c,2) for c in cen)}")
                        elif cen.z < 1.75 and n.z > -0.85:
                            bad.append(f"fuel pump -Z glass inverted at {tuple(round(c,2) for c in cen)}")
                    elif abs(cen.z - (-2.55)) < 0.14 and n.z < 0.85:
                        bad.append(f"fuel office +Z glass inverted at {tuple(round(c,2) for c in cen)}")
                    elif abs(cen.z - (-7.06)) < 0.14 and n.z > -0.85:
                        bad.append(f"fuel office -Z glass inverted at {tuple(round(c,2) for c in cen)}")
                elif fname == "hero_madagui_rest_stop.glb":
                    if abs(cen.z - (-0.96)) < 0.16 and n.z < 0.85:
                        bad.append(f"rest hall +Z glass inverted at {tuple(round(c,2) for c in cen)}")
                    elif abs(cen.z - (-7.65)) < 0.16 and n.z > -0.85:
                        bad.append(f"rest hall -Z glass inverted at {tuple(round(c,2) for c in cen)}")

            if cen.y >= 5.20 and abs(n.y) > 0.60:
                if n.y > 0.0:
                    roof_up += 1
                else:
                    soffit_dn += 1

        if fname in ("hero_madagui_fuel_station.glb", "hero_madagui_eco_forest_gate.glb", "hero_madagui_rest_stop.glb"):
            if soffit_dn < 4:
                bad.append(f"missing sealed underside canopy/roof soffit faces (up={roof_up}, dn={soffit_dn})")
        assert not bad, f"[WINDING FAIL] {fname}: {bad[:8]}"
        print(f"  [WINDING PASS] {fname:42s} | glass_tris={glass_checked:3d} | roof_up={roof_up:3d} | soffit_dn={soffit_dn:3d}")


# ===========================================================================
# CYCLES BACKFACE-CULLED QA RENDERER (STRICTLY INTO _staging/blender_qa/seg04_km02/)
# ===========================================================================
def _setup_cycles_scene(scene, width: int, height: int, samples: int = 24, cyan_sky: bool = False):
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = int(samples)
    scene.cycles.use_denoising = True
    scene.cycles.max_bounces = 4
    scene.cycles.diffuse_bounces = 2
    scene.cycles.glossy_bounces = 2
    scene.cycles.transparent_max_bounces = 12
    scene.render.resolution_x = int(width)
    scene.render.resolution_y = int(height)
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    scene.view_settings.view_transform = "AgX"
    scene.view_settings.exposure = 0.0

    if scene.world is None:
        scene.world = bpy.data.worlds.new("QA_World")
    w = scene.world
    if w.node_tree is None:
        w.use_nodes = True
    wnt = w.node_tree
    wnt.nodes.clear()
    w_out = wnt.nodes.new("ShaderNodeOutputWorld")
    w_bg = wnt.nodes.new("ShaderNodeBackground")
    if cyan_sky:
        w_bg.inputs["Color"].default_value = (0.04, 0.88, 0.96, 1.0)
        w_bg.inputs["Strength"].default_value = 1.15
    else:
        w_sky = wnt.nodes.new("ShaderNodeTexSky")
        for stype in ("MULTIPLE_SCATTERING", "SINGLE_SCATTERING", "HOSEK_WILKIE", "NISHITA"):
            try:
                w_sky.sky_type = stype
                break
            except Exception:
                continue
        if hasattr(w_sky, "sun_disc"):
            w_sky.sun_disc = False
        if hasattr(w_sky, "sun_elevation"):
            w_sky.sun_elevation = math.radians(44.0)
        if hasattr(w_sky, "sun_rotation"):
            w_sky.sun_rotation = math.radians(32.0)
        w_bg.inputs["Strength"].default_value = 0.65
        wnt.links.new(w_sky.outputs["Color"], w_bg.inputs["Color"])
    wnt.links.new(w_bg.outputs["Background"], w_out.inputs["Surface"])


def _apply_godot_shader_emulation_in_cycles(enable_backface_cull: bool = True, foliage_cutoff: float = 0.28):
    """Emulate Godot Forward Mobile single-sided backface culling on opaque meshes + MASK alphaCutoff on foliage."""
    for mat in bpy.data.materials:
        if mat.node_tree is None:
            continue
        nt_m = mat.node_tree
        bsdf = next((n for n in nt_m.nodes if n.type == "BSDF_PRINCIPLED"), None)
        out_n = next((n for n in nt_m.nodes if n.type == "OUTPUT_MATERIAL"), None)
        if bsdf is None or out_n is None:
            continue
        is_fol = ("canopy_mask" in mat.name) or (not mat.use_backface_culling)
        if is_fol and bsdf.inputs["Alpha"].is_linked:
            src_a = bsdf.inputs["Alpha"].links[0].from_socket
            for lk in list(bsdf.inputs["Alpha"].links):
                nt_m.links.remove(lk)
            gt = nt_m.nodes.new("ShaderNodeMath")
            gt.operation = "GREATER_THAN"
            gt.inputs[1].default_value = float(foliage_cutoff)
            nt_m.links.new(src_a, gt.inputs[0])
            nt_m.links.new(gt.outputs["Value"], bsdf.inputs["Alpha"])
        elif enable_backface_cull and out_n.inputs["Surface"].is_linked:
            src_s = out_n.inputs["Surface"].links[0].from_socket
            for lk in list(out_n.inputs["Surface"].links):
                nt_m.links.remove(lk)
            geom_n = nt_m.nodes.new("ShaderNodeNewGeometry")
            trans_n = nt_m.nodes.new("ShaderNodeBsdfTransparent")
            mix_n = nt_m.nodes.new("ShaderNodeMixShader")
            nt_m.links.new(geom_n.outputs["Backfacing"], mix_n.inputs["Fac"])
            nt_m.links.new(src_s, mix_n.inputs[1])
            nt_m.links.new(trans_n.outputs["BSDF"], mix_n.inputs[2])
            nt_m.links.new(mix_n.outputs["Shader"], out_n.inputs["Surface"])


def _render_grid_sheet(entries: list, cols: int, rows: int, tile_w: int, tile_h: int, out_png: str, cyan_sky: bool = False):
    canvas = np.zeros((rows * tile_h, cols * tile_w, 4), dtype=np.float32)
    tmp_dir = tempfile.mkdtemp(prefix="bsvn_s19_qa_")
    try:
        for idx, ent in enumerate(entries):
            tku.clear_blender_scene()
            scene = bpy.context.scene
            _setup_cycles_scene(scene, tile_w, tile_h, samples=ent.get("samples", 24), cyan_sky=cyan_sky)

            bpy.ops.import_scene.gltf(filepath=ent["path"])
            _apply_godot_shader_emulation_in_cycles(enable_backface_cull=True, foliage_cutoff=0.28)

            bpy.ops.mesh.primitive_plane_add(size=180.0, location=(0.0, 0.0, -0.002))
            floor = bpy.context.active_object
            fmat = bpy.data.materials.new("QA_Floor")
            if fmat.node_tree is None:
                fmat.use_nodes = True
            fbsdf = fmat.node_tree.nodes.get("Principled BSDF")
            gc = ent.get("ground", (0.20, 0.20, 0.19))
            fbsdf.inputs["Base Color"].default_value = (gc[0], gc[1], gc[2], 1.0)
            fbsdf.inputs["Roughness"].default_value = 0.88
            floor.data.materials.append(fmat)

            sun_d = bpy.data.lights.new("QA_Sun", type="SUN")
            sun_d.energy = 3.4
            sun_d.angle = math.radians(1.6)
            sun_d.color = (1.0, 0.96, 0.90)
            sun_o = bpy.data.objects.new("QA_Sun", sun_d)
            bpy.context.collection.objects.link(sun_o)
            sr = ent.get("sun_rot", (44.0, 12.0, -35.0))
            sun_o.rotation_euler = Euler((math.radians(sr[0]), math.radians(sr[1]), math.radians(sr[2])), "XYZ")

            cam_d = bpy.data.cameras.new("QA_Cam")
            cam_d.lens = float(ent.get("lens", 38.0))
            cam_o = bpy.data.objects.new("QA_Cam", cam_d)
            bpy.context.collection.objects.link(cam_o)
            scene.camera = cam_o

            cam_pos = tku.g2b(*ent["cam_g"])
            target = tku.g2b(*ent["tgt_g"])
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
        out_img = bpy.data.images.new("QA_S19_Sheet", width=cols * tile_w, height=rows * tile_h, alpha=True)
        out_img.pixels.foreach_set(canvas.ravel())
        out_img.filepath_raw = out_png
        out_img.file_format = "PNG"
        out_img.save()
        bpy.data.images.remove(out_img)
        print(f"[QA SHEET] Saved {cols*tile_w}x{rows*tile_h} Cycles sheet -> {out_png}")
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)


def render_all_qa_sheets() -> None:
    # 1. All 6 Stage-19 GLBs hero 3/4 overview (3x2 = 1920x1080)
    kit_entries = [
        {"path": os.path.join(HEROES_DIR,  "hero_madagui_lamdong_border_gantry.glb"), "cam_g": (11.5, 4.2, 18.5),  "tgt_g": (0.0, 4.8, 0.0),  "lens": 36.0, "ground": (0.14, 0.14, 0.15)},
        {"path": os.path.join(HEROES_DIR,  "hero_madagui_fuel_station.glb"),          "cam_g": (18.5, 5.5, 21.5),  "tgt_g": (0.0, 3.2, 0.5),  "lens": 36.0, "ground": (0.20, 0.19, 0.18)},
        {"path": os.path.join(HEROES_DIR,  "hero_madagui_eco_forest_gate.glb"),       "cam_g": (11.5, 3.6, 15.5),  "tgt_g": (0.0, 3.8, 0.0),  "lens": 36.0, "ground": (0.19, 0.21, 0.14)},
        {"path": os.path.join(HEROES_DIR,  "hero_madagui_rest_stop.glb"),             "cam_g": (22.5, 6.8, 25.0),  "tgt_g": (0.0, 4.2, 0.0),  "lens": 35.0, "ground": (0.19, 0.19, 0.18)},
        {"path": os.path.join(FOLIAGE_DIR, "tree_vn_bamboo_clump_tall.glb"),          "cam_g": (12.0, 5.5, 14.5),  "tgt_g": (0.0, 6.5, 0.0),  "lens": 36.0, "ground": (0.22, 0.17, 0.11)},
        {"path": os.path.join(FOLIAGE_DIR, "forest_vn_rainforest_canopy_3t.glb"),     "cam_g": (17.5, 7.2, 22.5),  "tgt_g": (0.0, 8.2, 0.0),  "lens": 34.0, "ground": (0.20, 0.17, 0.11)},
    ]
    _render_grid_sheet(kit_entries, cols=3, rows=2, tile_w=640, tile_h=540, out_png=QA_KIT_SHEET, cyan_sky=False)

    # 2. Backface-Culled Upward Soffit & Drive-Through Clearance Check against bright cyan sky (2x2 = 1920x1080)
    bf_entries = [
        # TL: Fuel Station low street-level upward view looking INTO the canopy soffit, LED strips & 4 fuel pumps!
        {"path": os.path.join(HEROES_DIR, "hero_madagui_fuel_station.glb"),          "cam_g": (-7.5, 1.85, 12.0), "tgt_g": (1.5, 4.2, 1.2),  "lens": 30.0, "ground": (0.17, 0.17, 0.17), "samples": 28},
        # TR: Rest Stop low street-level upward view looking INTO the wide open coach bay soffit & cafe windows!
        {"path": os.path.join(HEROES_DIR, "hero_madagui_rest_stop.glb"),             "cam_g": (-10.5, 1.9, 13.5), "tgt_g": (2.0, 4.8, 1.0),  "lens": 28.0, "ground": (0.17, 0.17, 0.17), "samples": 28},
        # BL: Eco Forest Gate low upward view verifying sealed timber/terracotta soffits & granite arch clearance!
        {"path": os.path.join(HEROES_DIR, "hero_madagui_eco_forest_gate.glb"),       "cam_g": (4.2, 1.75, 10.5),  "tgt_g": (-0.5, 4.8, 0.0), "lens": 32.0, "ground": (0.18, 0.20, 0.14), "samples": 26},
        # BR: Lam Dong Border Gantry driver-eye (Y=2.6m) straight approach verifying QCVN board & 15.32m span!
        {"path": os.path.join(HEROES_DIR, "hero_madagui_lamdong_border_gantry.glb"), "cam_g": (0.0, 2.6, 17.5),   "tgt_g": (0.0, 6.4, 0.0),  "lens": 35.0, "ground": (0.14, 0.14, 0.15), "samples": 24},
    ]
    _render_grid_sheet(bf_entries, cols=2, rows=2, tile_w=960, tile_h=540, out_png=QA_BACKFACE_SHEET, cyan_sky=True)

    # 3. Detail & Back-Side QA Sheet: Fuel Pumps Close-Up, Rest Stop Rear, Bamboo Culms/Fronds, Rainforest Understory (2x2 = 1920x1080)
    detail_entries = [
        {"path": os.path.join(HEROES_DIR,  "hero_madagui_fuel_station.glb"),          "cam_g": (0.5, 1.75, 6.8),    "tgt_g": (-4.2, 1.25, 1.8), "lens": 42.0, "ground": (0.18, 0.18, 0.18), "samples": 28},
        {"path": os.path.join(HEROES_DIR,  "hero_madagui_rest_stop.glb"),             "cam_g": (-20.0, 6.2, -19.5), "tgt_g": (0.0, 4.0, -3.5),  "lens": 36.0, "ground": (0.19, 0.19, 0.18), "sun_rot": (44.0, 12.0, 145.0), "samples": 24},
        {"path": os.path.join(FOLIAGE_DIR, "tree_vn_bamboo_clump_tall.glb"),          "cam_g": (-7.5, 3.2, 9.5),    "tgt_g": (0.0, 5.2, 0.0),   "lens": 36.0, "ground": (0.22, 0.17, 0.11), "samples": 24},
        {"path": os.path.join(FOLIAGE_DIR, "forest_vn_rainforest_canopy_3t.glb"),     "cam_g": (-14.5, 3.8, 17.5),  "tgt_g": (0.0, 6.5, 0.0),   "lens": 34.0, "ground": (0.20, 0.17, 0.11), "samples": 24},
    ]
    _render_grid_sheet(detail_entries, cols=2, rows=2, tile_w=960, tile_h=540, out_png=QA_FOLIAGE_SHEET, cyan_sky=False)


# ===========================================================================
# MAIN ENTRYPOINT
# ===========================================================================
def main() -> int:
    print("=== BUILDING STAGE 19 (v0.2.22 -- seg_04_tanphu_madagui Km 02: Madagui) (6 GLBs, +0 PBRs) ===")
    results = [
        build_01_hero_madagui_lamdong_border_gantry(),
        build_02_hero_madagui_fuel_station(),
        build_03_hero_madagui_eco_forest_gate(),
        build_04_hero_madagui_rest_stop(),
        build_05_tree_vn_bamboo_clump_tall(),
        build_06_forest_vn_rainforest_canopy_3t(),
    ]
    tku.clear_blender_scene()

    audit_stage19_outward_normals(results)

    tot_tris = sum(r["tris"] for r in results)
    tot_kb = sum(r["bytes"] for r in results) / 1024.0
    print(f"\n=== STAGE 19 SUMMARY: 6/6 GLBs | Total Tris={tot_tris:,d} | Disk={tot_kb:.1f} KB ({tot_kb/1024:.2f} MB) ===")
    for r in results:
        ax, ay, az = r["aabb"]["x"], r["aabb"]["y"], r["aabb"]["z"]
        print(
            f"  {os.path.basename(r['path']):42s} | tris={r['tris']:4d} | {r['bytes']/1024:5.1f} KB | "
            f"W={ax[1]-ax[0]:5.2f} H={ay[1]-ay[0]:5.2f} D={az[1]-az[0]:5.2f} | "
            f"X={ax} Y={ay} Z={az} | COLOR_0={r['color_0_luma']}"
        )

    if "--skip-qa-render" not in sys.argv:
        render_all_qa_sheets()

    return 0


if __name__ == "__main__":
    sys.exit(main())
