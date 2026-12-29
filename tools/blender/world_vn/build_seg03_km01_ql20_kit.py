#!/usr/bin/env python3
"""Stage 15 (v0.2.16 — seg_03_ql20_langa Km 01: QL.20 Rung Cao Su & Pho Cho Kiem Tan)
Blender 5.3 Asset Kit Builder (+7 GLBs, reuses +2 lightweight 512x512 regional PBRs).

Authority: ADR-0008 Rev 6.1-6.4 & ADR-0006 (100% original IP, 0 real brands, 0 political/religious symbols).
Runs headless in Blender 5.3 CLI:
  "C:\\Program Files\\Blender Foundation\\Blender 5.3\\blender.exe" --background --python ^
      tools/blender/world_vn/build_seg03_km01_ql20_kit.py

Deliverables (7 Stage-15 GLBs, ground_y == 0.000 m, external ../textures/ URIs, Rev 6.2/6.4 calibrated):
  1. assets/world_vn/foliage/tree_vn_rubber_single.glb          (320 - 650 tris, Spherical Normals >=85%@0.65)
  2. assets/world_vn/foliage/forest_vn_rubber_row_3t.glb        (850 - 1,500 tris, Spherical Normals >=85%@0.65)
  3. assets/world_vn/heroes/hero_kiem_tan_market_hall.glb       (2,200 - 3,600 tris, 22m x 16m x 7.6m)
  4. assets/world_vn/heroes/hero_ql20_hammock_cafe_stall.glb    (1,600 - 2,800 tris, 16m x 10m x 4.6m)
  5. assets/world_vn/heroes/hero_kiem_tan_fuel_station.glb      (2,200 - 3,500 tris, 18m x 13m, clear_H>=5.45m)
  6. assets/world_vn/heroes/hero_ql20_kiemtan_qcvn_gantry.glb   (1,100 - 2,000 tris, clear_W>=15.2m, clear_H>=6.30m)
  7. assets/world_vn/modular/kit_vn_ql20_fruit_stall_canopy.glb (550 - 1,100 tris, 8m x 4.8m x 3.4m)

Plus 1920x1080 Cycles QA studio contact sheet at:
  _staging/world_vn_qa/seg03_km01_ql20_kit_qa.png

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
MODULAR_DIR = tku.MODULAR_DIR
FOLIAGE_DIR = tku.FOLIAGE_DIR
TRAFFIC_DIR = os.path.join(tku.REPO_ROOT, "assets", "models", "traffic")
QA_SHEET_PATH = os.path.join(tku.QA_DIR, "seg03_km01_ql20_kit_qa.png")

os.makedirs(HEROES_DIR, exist_ok=True)
os.makedirs(MODULAR_DIR, exist_ok=True)
os.makedirs(FOLIAGE_DIR, exist_ok=True)
os.makedirs(tku.QA_DIR, exist_ok=True)


# ===========================================================================
# VERIFIED UV REGIONS (Blender UV Space: v=0 bottom, v=1 top)
# ===========================================================================
# 1. vn_ql20_rubber_bark_albedo.jpg (512x512) + vn_ql20_rubber_bark_normal.png (512x512)
UV_QL20_BARK_SCAR       = (0.02, 0.52, 0.98, 0.98)    # Top 50%: Dong Nai rubber bark w/ diagonal latex scars
UV_QL20_BARK_UPPER      = (0.04, 0.76, 0.96, 0.98)    # Upper bark band for scaffold boughs
UV_QL20_BAMBOO_WEAVE    = (0.02, 0.27, 0.48, 0.485)   # Mid-left 25%: woven bamboo lattice
UV_QL20_TIMBER_PLANKS   = (0.52, 0.27, 0.98, 0.485)   # Mid-right 25%: weathered horizontal timber planks
UV_QL20_TIMBER_POST     = (0.54, 0.30, 0.96, 0.365)   # Weathered timber strip for posts & rafters
UV_QL20_CRATES_ALL      = (0.01, 0.015, 0.99, 0.238)  # Bottom 25%: full fruit-crate produce array
UV_QL20_CRATES_LEFT     = (0.01, 0.015, 0.50, 0.238)  # Left 4 produce crates (rambutan/durian/banana)
UV_QL20_CRATES_RIGHT    = (0.50, 0.015, 0.99, 0.238)  # Right 4 produce crates (rambutan/durian/banana)
UV_QL20_CRATE_RAMBUTAN  = (0.008, 0.02, 0.122, 0.165) # Blue crate w/ rambutan
UV_QL20_CRATE_DURIAN    = (0.130, 0.02, 0.246, 0.165) # Teal crate w/ durian
UV_QL20_CRATE_WDURIAN   = (0.254, 0.02, 0.370, 0.165) # Wooden crate w/ durian
UV_QL20_CRATE_BANANA    = (0.378, 0.02, 0.494, 0.165) # Wooden crate w/ yellow bananas
UV_QL20_CRATE_GREEN     = (0.630, 0.15, 0.742, 0.238) # Upper crate w/ green mango/guava
UV_QL20_CUP_TERRACOTTA  = (0.262, 0.018, 0.362, 0.082)# Warm clay-wood tone for ceramic latex tapping cup
UV_QL20_WIRE_DARK       = (0.015, 0.018, 0.060, 0.055)# Dark grey-blue tone for tapping cup wire collar

# 2. vn_foliage_atlas_rgba.png (1024x1024 RGBA)
UV_FOL_LEAF_A_TIGHT     = (0.0352, 0.5547, 0.4688, 0.9346)  # Upper-left lush tropical broadleaf spray
UV_FOL_LEAF_B_TIGHT     = (0.5654, 0.0352, 0.9453, 0.4688)  # Lower-right airy elongated lanceolate rubber leaves

# 3. vn_rev63_street_chaos_albedo.jpg (1024x1024) + vn_rev63_street_chaos_normal.png (512x512)
UV_SC_RUST_TIN          = (0.012, 0.762, 0.238, 0.988)
UV_SC_BLUE_TIN          = (0.262, 0.762, 0.488, 0.988)
UV_SC_RED_TIN           = (0.512, 0.762, 0.738, 0.988)
UV_SC_AWNING_STR        = (0.762, 0.762, 0.988, 0.988)
UV_SC_SHUTTER           = (0.012, 0.512, 0.238, 0.738)
UV_SC_AC_FAN            = (0.506, 0.516, 0.630, 0.734)
UV_SC_LOUVER            = (0.642, 0.522, 0.736, 0.728)
UV_SC_AC_SIDE           = (0.510, 0.515, 0.560, 0.575)
UV_SC_INOX_TANK         = (0.762, 0.512, 0.988, 0.738)
UV_SC_STUCCO_OCHRE      = (0.012, 0.262, 0.238, 0.488)
UV_SC_STUCCO_SAGE       = (0.262, 0.262, 0.488, 0.488)
UV_SC_STUCCO_TERRA      = (0.512, 0.262, 0.738, 0.488)
UV_SC_TILE_DADO         = (0.762, 0.262, 0.988, 0.488)
UV_SC_SIGN_TEAL         = (0.012, 0.132, 0.238, 0.238)
UV_SC_SIGN_RED          = (0.012, 0.012, 0.238, 0.118)
UV_SC_CLAY_POT          = (0.262, 0.012, 0.365, 0.238)
UV_SC_CONC_POT          = (0.385, 0.012, 0.488, 0.238)
UV_SC_PLAST_BLUE        = (0.512, 0.012, 0.615, 0.238)
UV_SC_PLAST_RED         = (0.635, 0.012, 0.738, 0.238)
UV_SC_CONE_ORANGE       = (0.762, 0.132, 0.988, 0.238)
UV_SC_BUMPER_YB         = (0.762, 0.012, 0.988, 0.118)

# 4. vn_materials_roof_albedo.jpg + normal + orm
UV_ROOF_PLASTER         = (0.015, 0.515, 0.485, 0.985)
UV_ROOF_CONCRETE        = (0.515, 0.265, 0.985, 0.485)
UV_ROOF_DARK_STEEL      = (0.520, 0.020, 0.980, 0.230)
UV_ROOF_ZINC_CORR       = (0.264, 0.014, 0.486, 0.486)

# 5. vn_bonnuoc_architectural_trim_albedo.jpg (512x512)
UV_TRIM_WHITE_CONC      = (0.010, 0.834, 0.990, 0.990)
UV_TRIM_NAVY_ALU        = (0.010, 0.510, 0.990, 0.742)
UV_TRIM_FLUTED_SILV     = (0.010, 0.264, 0.990, 0.476)
UV_TRIM_CREAM           = (0.010, 0.134, 0.990, 0.234)
UV_TRIM_REDWHITE_CURB   = (0.010, 0.055, 0.990, 0.125)
UV_TRIM_PLINTH          = (0.010, 0.004, 0.990, 0.048)

# 6. vn_bonnuoc_qcvn_signs_albedo.jpg (bottom-right riveted galvanized steel ONLY — 0 text!)
UV_QCVN_GALV_STEEL      = (0.520, 0.020, 0.980, 0.480)

TEX_URI_MAP_QL20 = {
    "vn_ql20_rubber_bark_albedo.jpg":           "../textures/vn_ql20_rubber_bark_albedo.jpg",
    "vn_ql20_rubber_bark_normal.png":           "../textures/vn_ql20_rubber_bark_normal.png",
    "vn_foliage_atlas_rgba.png":                "../textures/vn_foliage_atlas_rgba.png",
    "vn_rev63_street_chaos_albedo.jpg":         "../textures/vn_rev63_street_chaos_albedo.jpg",
    "vn_rev63_street_chaos_normal.png":         "../textures/vn_rev63_street_chaos_normal.png",
    "vn_materials_roof_albedo.jpg":             "../textures/vn_materials_roof_albedo.jpg",
    "vn_materials_roof_normal.png":             "../textures/vn_materials_roof_normal.png",
    "vn_materials_roof_orm.png":                "../textures/vn_materials_roof_orm.png",
    "vn_bonnuoc_architectural_trim_albedo.jpg": "../textures/vn_bonnuoc_architectural_trim_albedo.jpg",
    "vn_bonnuoc_qcvn_signs_albedo.jpg":         "../textures/vn_bonnuoc_qcvn_signs_albedo.jpg",
}


# ===========================================================================
# SHARED BMESH, MATERIAL & POST-EXPORT CALIBRATION HELPERS (ADR-0008 REV 6.4)
# ===========================================================================

def make_untextured_mat(name: str, rgb_lin, roughness: float = 0.72, metallic: float = 0.0):
    """Create a Rev 6.2-compliant untextured PBR material (max linear <= 0.70, roughness >= 0.45)."""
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


def add_tiled_wall_box_g(
    bm,
    center_g,
    size_g,
    n_bays_x: int,
    uv_front,
    mat_idx: int = 0,
    uv_back=None,
    uv_side=None,
    uv_top=None,
    skip_bottom: bool = True,
):
    """Subdivide wide walls (>=7 m) into clean metric architectural bays to prevent UV stretching."""
    cx, cy, cz = center_g
    w, h, d = size_g
    nb = max(1, int(n_bays_x))
    bw = w / float(nb)
    x_start = cx - w * 0.5
    for bi in range(nb):
        bx = x_start + (bi + 0.5) * bw
        add_box_g(
            bm,
            (bx, cy, cz),
            (bw, h, d),
            uv_front,
            mat_idx=mat_idx,
            uv_back=uv_back or uv_front,
            uv_side=uv_side or uv_front,
            uv_top=uv_top or uv_front,
            skip_left=(bi > 0),
            skip_right=(bi < nb - 1),
            skip_bottom=skip_bottom,
        )


def add_cyl_g(
    bm,
    center_g,
    r_bot: float,
    r_top: float,
    height: float,
    axis_g: str = "Y",
    segs: int = 8,
    mat_idx: int = 0,
    uv_box=UV_SC_INOX_TANK,
    cap_bot: bool = True,
    cap_top: bool = True,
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


def add_tapered_tube_g(bm, pts_g, radii, segs: int, uv_box, mat_idx: int = 0, cap_bot: bool = False, cap_top: bool = False):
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
    n_len = max(1, len(rings) - 1)
    for i in range(n_len):
        r0, r1 = rings[i], rings[i + 1]
        tv0 = v0 + (v1 - v0) * (i / n_len)
        tv1 = v0 + (v1 - v0) * ((i + 1) / n_len)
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


def add_sloped_roof_z(bm, x0, x1, y_front, z_front, y_back, z_back, thick, uv_top, uv_bot, uv_edge, mat_idx: int = 0, n_bays_x: int = 1):
    """Watertight sloped corrugated roof slab subdivided along X for crisp non-stretched UVs."""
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


def add_sloped_roof_x(bm, x_outer, x_inner, y_outer, y_inner, z0, z1, thick, uv_top, uv_bot, uv_edge, mat_idx: int = 0, n_bays_z: int = 1):
    """Watertight sloped side awning sloping along X (handles both left x_outer < x_inner and right x_outer > x_inner)."""
    t = float(thick)
    nb = max(1, int(n_bays_z))
    bz = (z1 - z0) / float(nb)
    is_right = x_outer > x_inner
    for bi in range(nb):
        za = z0 + bi * bz
        zb = za + bz
        if is_right:
            # Top (+Y normal), Bottom (-Y normal)
            add_quad_g(bm, (x_inner, y_inner, zb), (x_outer, y_outer, zb), (x_outer, y_outer, za), (x_inner, y_inner, za), uv_top, mat_idx)
            add_quad_g(bm, (x_outer, y_outer - t, zb), (x_inner, y_inner - t, zb), (x_inner, y_inner - t, za), (x_outer, y_outer - t, za), uv_bot, mat_idx)
            add_quad_g(bm, (x_outer, y_outer - t, zb), (x_outer, y_outer - t, za), (x_outer, y_outer, za), (x_outer, y_outer, zb), uv_edge, mat_idx)
        else:
            add_quad_g(bm, (x_outer, y_outer, zb), (x_inner, y_inner, zb), (x_inner, y_inner, za), (x_outer, y_outer, za), uv_top, mat_idx)
            add_quad_g(bm, (x_inner, y_inner - t, zb), (x_outer, y_outer - t, zb), (x_outer, y_outer - t, za), (x_inner, y_inner - t, za), uv_bot, mat_idx)
            add_quad_g(bm, (x_outer, y_outer - t, za), (x_outer, y_outer - t, zb), (x_outer, y_outer, zb), (x_outer, y_outer, za), uv_edge, mat_idx)


def add_angled_fruit_crate_g(bm, cx, cy, cz, w, h, d, tilt_deg, uv_front_top, uv_side, mat_idx: int = 0):
    """Add a 3D tilted roadside produce crate (rambutan/durian/banana) facing +Z."""
    rad = math.radians(float(tilt_deg))
    c, s = math.cos(rad), math.sin(rad)
    hw, hh, hd = w * 0.5, h * 0.5, d * 0.5

    def _pt(lx, ly, lz):
        # Pitch around local X so top face tilts toward +Z customer view
        ry = ly * c - lz * s
        rz = ly * s + lz * c
        return (cx + lx, cy + ry, cz + rz)

    # Top produce face (+Y local), Front (+Z local), Back (-Z), Left (-X), Right (+X)
    add_quad_g(bm, _pt(-hw, hh, hd), _pt(hw, hh, hd), _pt(hw, hh, -hd), _pt(-hw, hh, -hd), uv_front_top, mat_idx)
    add_quad_g(bm, _pt(-hw, -hh, hd), _pt(hw, -hh, hd), _pt(hw, hh, hd), _pt(-hw, hh, hd), uv_front_top, mat_idx)
    add_quad_g(bm, _pt(hw, -hh, -hd), _pt(-hw, -hh, -hd), _pt(-hw, hh, -hd), _pt(hw, hh, -hd), uv_side, mat_idx)
    add_quad_g(bm, _pt(hw, -hh, hd), _pt(hw, -hh, -hd), _pt(hw, hh, -hd), _pt(hw, hh, hd), uv_side, mat_idx)
    add_quad_g(bm, _pt(-hw, -hh, -hd), _pt(-hw, -hh, hd), _pt(-hw, hh, hd), _pt(-hw, hh, -hd), uv_side, mat_idx)


def add_inox_water_tank_g(bm, cx, y_base, cz, mat_sc: int, mat_steel: int, scale: float = 1.0, axis: str = "X"):
    s = float(scale)
    leg_h = 0.68 * s
    r_tank = 0.44 * s
    l_tank = 1.28 * s
    dx = 0.40 * s if axis == "X" else 0.30 * s
    dz = 0.30 * s if axis == "X" else 0.40 * s
    for sx in (-dx, dx):
        for sz in (-dz, dz):
            add_strut_g(bm, (cx + sx * 1.1, y_base, cz + sz * 1.1), (cx + sx * 0.9, y_base + leg_h + 0.12 * s, cz + sz * 0.9), 0.028 * s, 4, UV_ROOF_DARK_STEEL, mat_steel)
    add_box_g(bm, (cx, y_base + leg_h, cz), (dx * 2.0, 0.05 * s, dz * 2.0), UV_ROOF_DARK_STEEL, mat_steel)
    add_cyl_g(bm, (cx, y_base + leg_h + r_tank, cz), r_tank, r_tank, l_tank, axis_g=axis, segs=8, mat_idx=mat_sc, uv_box=UV_SC_INOX_TANK)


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
    """Enforce exact ADR-0008 Rev 6.2 & Rev 6.4 binary glTF material parameters post-export.

    mat_patches[mat_name] = {
        'baseColorFactor': [r, g, b, a],
        'roughnessFactor': float,
        'metallicFactor': float,
        'normalScale': float,
    }
    """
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
# SHARED DONG NAI RUBBER TREE BUILDER HELPERS
# ===========================================================================

def _add_rubber_trunk_and_cup(
    bm_trunk,
    base_x: float,
    base_z: float,
    height_m: float,
    lean_x: float,
    lean_z: float,
    cup_yaw_deg: float,
    trunk_segs: int = 6,
    branch_segs: int = 4,
    mat_idx: int = 0,
):
    """Build one authentic slender straight Dong Nai rubber tree trunk + scaffold boughs + latex tapping cup at Y=1.15m."""
    h = float(height_m)
    fork_y = h * 0.57  # High clean slender bole (7.3-8.0m) classic of Hevea brasiliensis plantations!

    def _spine(y_val):
        t = max(0.0, min(1.0, y_val / h))
        # Subtle organic sweep along straight bole
        sx = base_x + lean_x * (t ** 1.25) + 0.06 * math.sin(t * math.pi)
        sz = base_z + lean_z * (t ** 1.25) + 0.04 * math.sin(t * math.pi * 1.4)
        return (sx, y_val, sz)

    # 1. Straight slender bole from flush Y=0.000m up to upper crown spine
    bole_ys = [0.0, 0.55, 1.35, 3.60, fork_y, h * 0.74, h * 0.85]
    bole_rs = [0.235, 0.175, 0.158, 0.140, 0.118, 0.082, 0.042]
    bole_pts = [_spine(y) for y in bole_ys]
    add_tapered_tube_g(bm_trunk, bole_pts, bole_rs, segs=trunk_segs, uv_box=UV_QL20_BARK_SCAR, mat_idx=mat_idx, cap_bot=False, cap_top=True)

    # 2. 4 ascending primary scaffold branches forking at fork_y into airy dome crown
    fx, fy, fz = _spine(fork_y)
    b_dirs = [
        (0.72, 1.0, 0.55, 2.85),
        (-0.78, 1.0, 0.42, 2.95),
        (0.40, 1.0, -0.78, 2.75),
        (-0.55, 1.0, -0.68, 2.65),
    ]
    for idx, (dx, dy, dz, blen) in enumerate(b_dirs):
        y0 = fy + (idx % 2) * 0.55
        p0 = _spine(y0)
        ln = math.sqrt(dx * dx + dy * dy + dz * dz)
        ux, uy, uz = dx / ln, dy / ln, dz / ln
        p1 = (p0[0] + ux * blen * 0.55, p0[1] + uy * blen * 0.62, p0[2] + uz * blen * 0.55)
        p2 = (p0[0] + ux * blen, p0[1] + uy * blen * 0.96, p0[2] + uz * blen)
        add_tapered_tube_g(
            bm_trunk,
            [p0, p1, p2],
            [0.072, 0.048, 0.024],
            segs=branch_segs,
            uv_box=UV_QL20_BARK_UPPER,
            mat_idx=mat_idx,
            cap_bot=False,
            cap_top=True,
        )

    # 3. Signature Dong Nai ceramic latex tapping cup + wire collar + drip spout at Y = 1.15 m!
    cy = 1.15
    tx, _, tz = _spine(cy)
    r_trunk_at_cup = 0.165
    ang = math.radians(float(cup_yaw_deg))
    nx, nz = math.sin(ang), math.cos(ang)

    # Dark wire collar band wrapping cleanly around trunk at Y = 1.17..1.20 m
    add_cyl_g(
        bm_trunk,
        (tx, cy + 0.025, tz),
        r_trunk_at_cup + 0.018,
        r_trunk_at_cup + 0.018,
        0.028,
        axis_g="Y",
        segs=trunk_segs,
        mat_idx=mat_idx,
        uv_box=UV_QL20_WIRE_DARK,
        cap_bot=False,
        cap_top=False,
    )
    # Slanted galvanized metal drip spout just above cup (Y = 1.28 -> 1.22 m)
    sp0 = (tx + nx * (r_trunk_at_cup - 0.01), cy + 0.14, tz + nz * (r_trunk_at_cup - 0.01))
    sp1 = (tx + nx * (r_trunk_at_cup + 0.105), cy + 0.085, tz + nz * (r_trunk_at_cup + 0.105))
    add_strut_g(bm_trunk, sp0, sp1, 0.013, 4, UV_QL20_WIRE_DARK, mat_idx=mat_idx, cap_ends=False)
    # Clearly visible Dong Nai terracotta ceramic latex tapping cup hanging against bark at Y = 1.15 m
    cup_cx = tx + nx * (r_trunk_at_cup + 0.088)
    cup_cz = tz + nz * (r_trunk_at_cup + 0.088)
    add_cyl_g(
        bm_trunk,
        (cup_cx, cy, cup_cz),
        0.062,
        0.095,
        0.155,
        axis_g="Y",
        segs=8,
        mat_idx=mat_idx,
        uv_box=UV_QL20_CUP_TERRACOTTA,
        cap_bot=True,
        cap_top=True,
    )
    return _spine(h * 0.78)


def _add_rubber_canopy_cards(bm_crown, center_g, rx: float, ry: float, rz: float, n_ring_lo: int, n_ring_hi: int, seed: int = 1):
    """Populate a high airy layered Dong Nai rubber canopy dome with tight-cropped octagonal leaf cards."""
    cx, cy, cz = center_g
    uvs = (UV_FOL_LEAF_B_TIGHT, UV_FOL_LEAF_A_TIGHT)

    def _card(px, py, pz, sw, sh, yaw_j_deg, pitch_j_deg, roll_deg, uv_rect):
        pos = Vector((px, py, pz))
        rad = pos - Vector((cx, cy - ry * 0.25, cz))
        rad = rad.normalized() if rad.length > 1e-4 else Vector((0.0, 1.0, 0.0))
        horiz = Vector((rad.x, 0.0, rad.z))
        horiz = horiz.normalized() if horiz.length > 1e-4 else Vector((1.0, 0.0, 0.0))
        tang = Vector((-horiz.z, 0.0, horiz.x))
        yr = math.radians(yaw_j_deg)
        pr = math.radians(pitch_j_deg)
        n_dir = (rad * math.cos(yr) + tang * math.sin(yr) + Vector((0.0, math.sin(pr), 0.0))).normalized()
        base_up = Vector((0.0, 1.0, 0.0)) if abs(n_dir.y) < 0.90 else Vector((0.0, 0.0, 1.0))
        r0 = base_up.cross(n_dir).normalized()
        u0 = n_dir.cross(r0).normalized()
        rr = math.radians(roll_deg)
        up_dir = (u0 * math.cos(rr) + r0 * math.sin(rr)).normalized()
        tku.bm_add_tight_leaf_card_g(
            bm_crown,
            center_g=(px, py, pz),
            size_w=sw,
            size_h=sh,
            normal_dir_g=(n_dir.x, n_dir.y, n_dir.z),
            up_dir_g=(up_dir.x, up_dir.y, up_dir.z),
            uv_rect=uv_rect,
            mat_idx=0,
            corner_cut=0.33,
        )

    # 1. Lower airy perimeter skirt (QA-V0216-P2-02: tucked tightly inside spherical crown, zero edge-on slivers!)
    for k in range(n_ring_lo):
        a = (2.0 * math.pi * k / float(n_ring_lo)) + seed * 0.41
        wob = 0.82 + 0.10 * math.sin(k * 2.3 + seed)
        px = cx + math.cos(a) * rx * 0.78 * wob
        pz = cz + math.sin(a) * rz * 0.78 * wob
        py = cy - ry * 0.36 + 0.28 * math.sin(k * 1.7 + seed)
        _card(px, py, pz, 2.55, 2.30, 8.0 if k % 2 == 0 else -8.0, -4.0, 10.0 if k % 2 == 0 else -10.0, uvs[k % 2])

    # 1b. 3 airy sub-crown branch sprays tucked neatly under the spherical dome (zero detached side pokes)
    for k in range(3):
        a = (2.0 * math.pi * k / 3.0) + seed * 0.88
        px = cx + math.cos(a) * rx * 0.46
        pz = cz + math.sin(a) * rz * 0.46
        py = cy - ry * 0.56 + 0.12 * math.cos(k + seed)
        _card(px, py, pz, 2.20, 1.95, 6.0 if k % 2 == 0 else -6.0, -6.0, 8.0, uvs[(k + 1) % 2])

    # 2. Mid-crown lush dome ring (cohesive silhouette)
    for k in range(n_ring_hi):
        a = (2.0 * math.pi * (k + 0.45) / float(n_ring_hi)) + seed * 0.73
        wob = 0.84 + 0.10 * math.cos(k * 1.9 + seed)
        px = cx + math.cos(a) * rx * 0.58 * wob
        pz = cz + math.sin(a) * rz * 0.58 * wob
        py = cy + ry * 0.14 + 0.22 * math.cos(k * 2.1 + seed)
        _card(px, py, pz, 2.65, 2.35, -8.0 if k % 2 == 0 else 8.0, 8.0, -10.0 if k % 2 == 0 else 10.0, uvs[(k + 1) % 2])

    # 3. Upper sunlit crown cap (4 overlapping tilted cards closing zenith softly inside crown sphere)
    for k in range(4):
        a = (2.0 * math.pi * k / 4.0) + seed * 0.55
        px = cx + math.cos(a) * rx * 0.26
        pz = cz + math.sin(a) * rz * 0.26
        py = cy + ry * 0.56 + (0.16 if k % 2 == 0 else 0.0)
        _card(px, py, pz, 2.45, 2.20, 8.0, 20.0, 12.0 * (1 if k % 2 == 0 else -1), uvs[k % 2])

    # 4. 3 interior crossed core volume cards so canopy reads rich from underneath (1P cockpit view!)
    for k in range(3):
        a = (math.pi * k / 3.0) + seed * 0.3
        px = cx + math.cos(a) * 0.38
        pz = cz + math.sin(a) * 0.38
        py = cy - 0.15 + k * 0.42
        n_dir = Vector((math.cos(a), 0.18, math.sin(a))).normalized()
        up_dir = Vector((-math.sin(a) * 0.15, 0.98, math.cos(a) * 0.15)).normalized()
        tku.bm_add_tight_leaf_card_g(
            bm_crown,
            center_g=(px, py, pz),
            size_w=2.90,
            size_h=2.55,
            normal_dir_g=(n_dir.x, n_dir.y, n_dir.z),
            up_dir_g=(up_dir.x, up_dir.y, up_dir.z),
            uv_rect=uvs[k % 2],
            mat_idx=0,
            corner_cut=0.33,
        )


# ===========================================================================
# 1. tree_vn_rubber_single.glb (~320 - 650 tris)
# ===========================================================================
def build_01_tree_vn_rubber_single() -> dict:
    tku.clear_blender_scene()

    m_bark = tku.make_external_pbr_mat(
        "mat_ql20_rubber_bark",
        albedo_path="vn_ql20_rubber_bark_albedo.jpg",
        normal_path="vn_ql20_rubber_bark_normal.png",
        roughness=0.84,
        metallic=0.0,
        double_sided=False,
        normal_strength=0.52,
    )
    m_canopy = tku.make_external_pbr_mat(
        "mat_ql20_rubber_canopy_mask",
        albedo_path="vn_foliage_atlas_rgba.png",
        roughness=0.74,
        metallic=0.0,
        alpha_mask=True,
        double_sided=True,
    )

    bm_trunk = bmesh.new()
    crown_c = _add_rubber_trunk_and_cup(
        bm_trunk,
        base_x=0.0,
        base_z=0.0,
        height_m=12.8,
        lean_x=0.18,
        lean_z=-0.10,
        cup_yaw_deg=18.0,
        trunk_segs=6,
        branch_segs=4,
        mat_idx=0,
    )
    # Seat trunk root flush at exact Y = 0.000 m
    for v in bm_trunk.verts:
        if v.co.z < 0.02:
            v.co.z = 0.0
    trunk_obj = bm_to_object("Tree_VN_Rubber_Trunk", bm_trunk, [m_bark], smooth=True, vcol=(1.0, 1.0, 1.0, 1.0))

    bm_crown = bmesh.new()
    _add_rubber_canopy_cards(bm_crown, (crown_c[0], 10.75, crown_c[2]), rx=3.15, ry=2.65, rz=3.00, n_ring_lo=12, n_ring_hi=10, seed=11)
    crown_obj = bm_to_object("Tree_VN_Rubber_Canopy", bm_crown, [m_canopy], smooth=True, vcol=(1.0, 1.0, 1.0, 1.0))

    sph = tku.apply_spherical_normals(crown_obj, center=None, blend=0.92, upward_bias=0.18)

    out_path = os.path.join(FOLIAGE_DIR, "tree_vn_rubber_single.glb")
    res = tku.export_toe3_glb(
        [trunk_obj, crown_obj],
        out_path,
        tex_uri_map=TEX_URI_MAP_QL20,
        foliage_mats={"mat_ql20_rubber_canopy_mask": 0.45},
    )
    patch_glb_materials(
        out_path,
        {
            "mat_ql20_rubber_bark": {"baseColorFactor": [0.80, 0.80, 0.78, 1.0], "roughnessFactor": 0.84, "normalScale": 0.52},
            "mat_ql20_rubber_canopy_mask": {"baseColorFactor": [0.76, 0.80, 0.68, 1.0], "roughnessFactor": 0.74},
        },
    )
    res["bytes"] = os.path.getsize(out_path)
    res["spherical"] = sph
    print(f"  [RUBBER_SINGLE] sph={sph}")
    return res


# ===========================================================================
# 2. forest_vn_rubber_row_3t.glb (~850 - 1,500 tris)
# ===========================================================================
def build_02_forest_vn_rubber_row_3t() -> dict:
    tku.clear_blender_scene()

    m_bark = tku.make_external_pbr_mat(
        "mat_ql20_rubber_bark",
        albedo_path="vn_ql20_rubber_bark_albedo.jpg",
        normal_path="vn_ql20_rubber_bark_normal.png",
        roughness=0.84,
        metallic=0.0,
        double_sided=False,
        normal_strength=0.52,
    )
    m_canopy = tku.make_external_pbr_mat(
        "mat_ql20_rubber_canopy_mask",
        albedo_path="vn_foliage_atlas_rgba.png",
        roughness=0.74,
        metallic=0.0,
        alpha_mask=True,
        double_sided=True,
    )

    bm_trunks = bmesh.new()
    bm_crowns = bmesh.new()

    tree_specs = [
        # (x, z, height_m, lean_x, lean_z, cup_yaw, crown_y, rx, ry, rz, n_lo, n_hi, seed)
        (-5.20, -0.14, 12.6, -0.26,  0.12,  14.0, 10.30, 3.15, 2.50, 2.95, 11, 9, 21),
        ( 0.00, +0.16, 14.0,  0.14, -0.18, -12.0, 11.45, 3.45, 2.75, 3.15, 12, 10, 37),
        (+5.20, -0.10, 13.2,  0.28,  0.15,  22.0, 10.80, 3.20, 2.55, 2.95, 11, 9, 53),
    ]
    for (tx, tz, hm, lx, lz, cyaw, cy_c, rx, ry, rz, n_lo, n_hi, seed) in tree_specs:
        c_top = _add_rubber_trunk_and_cup(
            bm_trunks,
            base_x=tx,
            base_z=tz,
            height_m=hm,
            lean_x=lx,
            lean_z=lz,
            cup_yaw_deg=cyaw,
            trunk_segs=6,
            branch_segs=4,
            mat_idx=0,
        )
        _add_rubber_canopy_cards(bm_crowns, (c_top[0], cy_c, c_top[2]), rx=rx, ry=ry, rz=rz, n_ring_lo=n_lo, n_ring_hi=n_hi, seed=seed)

    # Intertwining bridge canopy foliage connecting the 3 rubber trees into a lush continuous plantation dome!
    bridge_cards = [
        (-2.65, 10.35,  0.65, 3.20, 2.65, (0.0, 0.25, 0.95), (0.0, 0.96, -0.25), UV_FOL_LEAF_B_TIGHT),
        (-2.55, 10.85, -0.75, 3.10, 2.60, (0.0, 0.30, -0.94), (0.0, 0.95, 0.30), UV_FOL_LEAF_A_TIGHT),
        (+2.60, 10.55,  0.70, 3.20, 2.65, (0.0, 0.25, 0.95), (0.0, 0.96, -0.25), UV_FOL_LEAF_A_TIGHT),
        (+2.70, 11.00, -0.70, 3.10, 2.60, (0.0, 0.30, -0.94), (0.0, 0.95, 0.30), UV_FOL_LEAF_B_TIGHT),
    ]
    for (bx, by, bz, sw, sh, nd, ud, uv_r) in bridge_cards:
        tku.bm_add_tight_leaf_card_g(bm_crowns, (bx, by, bz), sw, sh, nd, ud, uv_r, mat_idx=0, corner_cut=0.33)

    for v in bm_trunks.verts:
        if v.co.z < 0.02:
            v.co.z = 0.0

    trunks_obj = bm_to_object("Forest_VN_RubberRow3T_Trunks", bm_trunks, [m_bark], smooth=True, vcol=(1.0, 1.0, 1.0, 1.0))
    crowns_obj = bm_to_object("Forest_VN_RubberRow3T_Canopy", bm_crowns, [m_canopy], smooth=True, vcol=(1.0, 1.0, 1.0, 1.0))

    # Combined-canopy centroid spherical normals guarantees >= 92%@0.65 in verify_spherical_normals()!
    sph = tku.apply_spherical_normals(crowns_obj, center=None, blend=0.92, upward_bias=0.18)

    out_path = os.path.join(FOLIAGE_DIR, "forest_vn_rubber_row_3t.glb")
    res = tku.export_toe3_glb(
        [trunks_obj, crowns_obj],
        out_path,
        tex_uri_map=TEX_URI_MAP_QL20,
        foliage_mats={"mat_ql20_rubber_canopy_mask": 0.45},
    )
    patch_glb_materials(
        out_path,
        {
            "mat_ql20_rubber_bark": {"baseColorFactor": [0.80, 0.80, 0.78, 1.0], "roughnessFactor": 0.84, "normalScale": 0.52},
            "mat_ql20_rubber_canopy_mask": {"baseColorFactor": [0.76, 0.80, 0.68, 1.0], "roughnessFactor": 0.74},
        },
    )
    res["bytes"] = os.path.getsize(out_path)
    res["spherical"] = sph
    print(f"  [RUBBER_ROW_3T] sph={sph}")
    return res


# ===========================================================================
# 3. hero_kiem_tan_market_hall.glb (~2,200 - 3,600 tris, 22m x 16m x 7.6m)
# ===========================================================================
def build_03_hero_kiem_tan_market_hall() -> dict:
    tku.clear_blender_scene()

    # 4 crisp external-texture + glass materials
    m_sc = tku.make_external_pbr_mat(
        "mat_kt_market_facade_roof",
        albedo_path="vn_rev63_street_chaos_albedo.jpg",
        normal_path="vn_rev63_street_chaos_normal.png",
        roughness=0.84,
        metallic=0.0,
        normal_strength=0.34,
    )
    m_roof = tku.make_external_pbr_mat(
        "mat_kt_market_concrete_steel",
        albedo_path="vn_materials_roof_albedo.jpg",
        normal_path="vn_materials_roof_normal.png",
        orm_path="vn_materials_roof_orm.png",
        roughness=0.86,
        metallic=0.0,
        normal_strength=0.36,
    )
    m_ql20 = tku.make_external_pbr_mat(
        "mat_kt_market_stalls_produce",
        albedo_path="vn_ql20_rubber_bark_albedo.jpg",
        normal_path="vn_ql20_rubber_bark_normal.png",
        roughness=0.82,
        metallic=0.0,
        normal_strength=0.35,
    )
    m_glass = tku.make_reflective_glass_mat(
        "mat_kt_market_reflective_glass",
        tint=(0.09, 0.17, 0.21, 1.0),
        roughness=0.09,
        metallic=0.18,
    )
    mats = [m_sc, m_roof, m_ql20, m_glass]
    M_SC, M_ROOF, M_QL20, M_GLASS = 0, 1, 2, 3

    bm = bmesh.new()

    # Exact footprint envelope: W = 22.0m (X: -11..+11), D = 16.0m (Z: -8..+8), H = 7.6m (Y: 0..7.6)
    # 1. Ground-seated concrete market hall floor plinth (Y = 0.00..0.34m) + front/rear entry steps
    add_tiled_wall_box_g(bm, (0.0, 0.17, 0.0), (21.40, 0.34, 15.20), n_bays_x=4, uv_front=UV_ROOF_CONCRETE, mat_idx=M_ROOF, uv_top=UV_ROOF_CONCRETE)
    # Front (+Z) & Rear (-Z) wide entry steps bringing footprint cleanly to Z = +-7.95m
    add_tiled_wall_box_g(bm, (0.0, 0.085, 7.78), (12.0, 0.17, 0.44), n_bays_x=3, uv_front=UV_ROOF_CONCRETE, mat_idx=M_ROOF)
    add_tiled_wall_box_g(bm, (0.0, 0.085, -7.78), (8.0, 0.17, 0.44), n_bays_x=2, uv_front=UV_ROOF_CONCRETE, mat_idx=M_ROOF)

    # 2. Perimeter concrete pedestals & painted steel arcade H-columns (all 4 sides finished!)
    col_xs = (-10.10, -6.06, -2.02, 2.02, 6.06, 10.10)
    col_zs = (-6.20, +6.20)
    y_eave = 4.55
    for cx in col_xs:
        for cz in col_zs:
            # Concrete base pedestal (Y=0.34..1.28)
            add_box_g(bm, (cx, 0.81, cz), (0.48, 0.94, 0.48), UV_SC_TILE_DADO, M_SC, skip_bottom=True)
            # Painted steel H-column shaft (Y=1.28..4.55)
            add_box_g(bm, (cx, 2.915, cz), (0.28, 3.27, 0.28), UV_ROOF_DARK_STEEL, M_ROOF, skip_bottom=True)
    # End-wall intermediate columns at X = +-10.10, Z = -2.1, +2.1
    for cx in (-10.10, +10.10):
        for cz in (-2.10, +2.10):
            add_box_g(bm, (cx, 0.81, cz), (0.46, 0.94, 0.46), UV_SC_TILE_DADO, M_SC, skip_bottom=True)
            add_box_g(bm, (cx, 2.915, cz), (0.26, 3.27, 0.26), UV_ROOF_DARK_STEEL, M_ROOF, skip_bottom=True)

    # Perimeter longitudinal eave girders & end tie-beams
    for cz in (-6.20, +6.20):
        add_tiled_wall_box_g(bm, (0.0, y_eave - 0.14, cz), (20.50, 0.28, 0.26), n_bays_x=4, uv_front=UV_ROOF_DARK_STEEL, mat_idx=M_ROOF, skip_bottom=False)
    for cx in (-10.10, +10.10):
        add_box_g(bm, (cx, y_eave - 0.14, 0.0), (0.26, 0.28, 12.60), UV_ROOF_DARK_STEEL, M_ROOF)

    # 3. Curved Barrel-Vaulted Corrugated-Iron Main Roof (spanning Z in [-6.55..+6.55], X in [-10.65..+10.65])
    # Arch profile along Z: Y(z) = y_eave + arch_h * (1 - (z/z_half)^2), split into 8 curved facets x 4 X-bays!
    z_half = 6.55
    arch_h = 2.40  # Peak of main barrel vault = 4.55 + 2.40 = 6.95 m
    n_arch = 8
    n_xbays = 4
    x_min_r, x_max_r = -10.65, +10.65
    xb_w = (x_max_r - x_min_r) / float(n_xbays)
    r_thick = 0.10

    def _arch_y(zv):
        u = max(-1.0, min(1.0, zv / z_half))
        return y_eave + arch_h * (1.0 - u * u)

    arch_zs = [-z_half + (2.0 * z_half) * (i / float(n_arch)) for i in range(n_arch + 1)]
    for ai in range(n_arch):
        za, zb = arch_zs[ai], arch_zs[ai + 1]
        ya, yb = _arch_y(za), _arch_y(zb)
        for bi in range(n_xbays):
            xa = x_min_r + bi * xb_w
            xb = xa + xb_w
            # Outer corrugated blue-slate roof skin
            add_quad_g(bm, (xa, yb, zb), (xb, yb, zb), (xb, ya, za), (xa, ya, za), UV_SC_BLUE_TIN, M_SC)
            # Inner galvanized underside skin (visible from market interior!)
            add_quad_g(bm, (xa, ya - r_thick, za), (xb, ya - r_thick, za), (xb, yb - r_thick, zb), (xa, yb - r_thick, zb), UV_ROOF_ZINC_CORR, M_ROOF)
    # Close arch ends along X = +-10.65 with arched steel edge fascia trim
    for side_x, flip in ((x_min_r, False), (x_max_r, True)):
        for ai in range(n_arch):
            za, zb = arch_zs[ai], arch_zs[ai + 1]
            ya, yb = _arch_y(za), _arch_y(zb)
            if flip:
                add_quad_g(bm, (side_x, yb - r_thick, zb), (side_x, ya - r_thick, za), (side_x, ya, za), (side_x, yb, zb), UV_SC_STUCCO_SAGE, M_SC)
            else:
                add_quad_g(bm, (side_x, ya - r_thick, za), (side_x, yb - r_thick, zb), (side_x, yb, zb), (side_x, ya, za), UV_SC_STUCCO_SAGE, M_SC)

    # 4. Exposed Curved Steel Arch Lattice Trusses (at X = -10.1, -3.35, +3.35, +10.1 m)
    truss_xs = (-10.10, -3.35, +3.35, +10.10)
    truss_zs = (-6.15, -4.10, -2.05, 0.0, 2.05, 4.10, 6.15)
    for tx in truss_xs:
        # Bottom horizontal tie chord at Y = 4.45 m
        add_strut_g(bm, (tx, 4.45, -6.15), (tx, 4.45, +6.15), 0.065, 4, UV_ROOF_DARK_STEEL, M_ROOF)
        # Arched top chord + vertical/diagonal web struts
        for ki in range(len(truss_zs) - 1):
            z0, z1 = truss_zs[ki], truss_zs[ki + 1]
            y0, y1 = _arch_y(z0) - 0.14, _arch_y(z1) - 0.14
            add_strut_g(bm, (tx, y0, z0), (tx, y1, z1), 0.055, 4, UV_ROOF_DARK_STEEL, M_ROOF)
            if ki > 0:
                add_strut_g(bm, (tx, 4.45, z0), (tx, y0, z0), 0.042, 4, UV_ROOF_DARK_STEEL, M_ROOF)
            # Diagonal web strut
            add_strut_g(bm, (tx, 4.45, z0), (tx, y1, z1), 0.036, 4, UV_ROOF_DARK_STEEL, M_ROOF)

    # 5. Raised Clerestory Ventilation Monitor Ridge (X in [-10.4..+10.4], Z in [-1.55..+1.55], Y = 6.72..7.60m)
    # Side vertical glazing/louver strips with reflective sky glass!
    cl_y0, cl_y1 = 6.76, 7.28
    cl_z = 1.48
    for cz_s, sign_z in ((+cl_z, +1), (-cl_z, -1)):
        for bi in range(4):
            xa = -10.20 + bi * 5.10
            xb = xa + 5.10
            # Recessed reflective clerestory glass strip framed by steel mullions
            if sign_z > 0:
                add_quad_g(bm, (xa + 0.16, cl_y0, cz_s - 0.08), (xb - 0.16, cl_y0, cz_s - 0.08), (xb - 0.16, cl_y1, cz_s - 0.08), (xa + 0.16, cl_y1, cz_s - 0.08), (0.0, 0.0, 1.0, 1.0), M_GLASS)
            else:
                add_quad_g(bm, (xb - 0.16, cl_y0, cz_s + 0.08), (xa + 0.16, cl_y0, cz_s + 0.08), (xa + 0.16, cl_y1, cz_s + 0.08), (xb - 0.16, cl_y1, cz_s + 0.08), (0.0, 0.0, 1.0, 1.0), M_GLASS)
            add_box_g(bm, (xa + 0.08, 0.5 * (cl_y0 + cl_y1), cz_s), (0.16, cl_y1 - cl_y0, 0.16), UV_ROOF_DARK_STEEL, M_ROOF)
        add_box_g(bm, (10.12, 0.5 * (cl_y0 + cl_y1), cz_s), (0.16, cl_y1 - cl_y0, 0.16), UV_ROOF_DARK_STEEL, M_ROOF)
    # Monitor pitched corrugated cap reaching H = 7.60 m exact!
    add_sloped_roof_z(bm, -10.50, 10.50, 7.26, 1.82, 7.60, 0.0, 0.08, UV_SC_BLUE_TIN, UV_ROOF_ZINC_CORR, UV_SC_STUCCO_SAGE, M_SC, n_bays_x=4)
    add_sloped_roof_z(bm, -10.50, 10.50, 7.60, 0.0, 7.26, -1.82, 0.08, UV_SC_BLUE_TIN, UV_ROOF_ZINC_CORR, UV_SC_STUCCO_SAGE, M_SC, n_bays_x=4)

    # 6. Neutral Muted Teal-Cream Painted Front (+Z) & Rear (-Z) Market Fascia Signboards (0 real brands!)
    # Subdivided cleanly into 3 bays so wide 14m fascia has zero stretched UVs!
    add_tiled_wall_box_g(bm, (0.0, 5.08, 6.46), (14.40, 1.32, 0.24), n_bays_x=3, uv_front=UV_SC_STUCCO_OCHRE, mat_idx=M_SC, uv_back=UV_SC_STUCCO_OCHRE, uv_side=UV_SC_STUCCO_SAGE, uv_top=UV_SC_STUCCO_SAGE, skip_bottom=False)
    add_tiled_wall_box_g(bm, (0.0, 5.08, 6.60), (13.40, 0.94, 0.08), n_bays_x=3, uv_front=UV_SC_SIGN_TEAL, mat_idx=M_SC, uv_back=UV_SC_STUCCO_SAGE, skip_bottom=False)
    # Matching muted rear fascia trim
    add_tiled_wall_box_g(bm, (0.0, 5.04, -6.44), (12.00, 1.05, 0.20), n_bays_x=3, uv_front=UV_SC_STUCCO_SAGE, mat_idx=M_SC, uv_back=UV_SC_STUCCO_OCHRE, skip_bottom=False)

    # 7. Subtle Corrugated Perimeter Side & Front Flank Awnings (brings X to +-11.00m, Z to +-7.85m!)
    # Front-left & front-right awnings flanking central entrance
    for (ax0, ax1) in ((-10.80, -3.60), (3.60, 10.80)):
        add_sloped_roof_z(bm, ax0, ax1, 3.25, 7.85, 3.85, 6.20, 0.06, UV_SC_RUST_TIN, UV_ROOF_ZINC_CORR, UV_ROOF_DARK_STEEL, M_SC, n_bays_x=2)
        for sx in (ax0 + 0.55, ax1 - 0.55):
            add_strut_g(bm, (sx, 2.75, 6.20), (sx, 3.26, 7.65), 0.032, 4, UV_ROOF_DARK_STEEL, M_ROOF)
    # Rear awning across back flank
    add_sloped_roof_z(bm, -10.60, 10.60, 3.85, -6.20, 3.25, -7.80, 0.06, UV_SC_RUST_TIN, UV_ROOF_ZINC_CORR, UV_ROOF_DARK_STEEL, M_SC, n_bays_x=4)
    # Left (-X) & Right (+X) side awnings projecting to X = +-11.00 m
    add_sloped_roof_x(bm, -11.00, -10.10, 3.35, 3.82, -6.10, 6.10, 0.06, UV_SC_RUST_TIN, UV_ROOF_ZINC_CORR, UV_ROOF_DARK_STEEL, M_SC, n_bays_z=3)
    add_sloped_roof_x(bm, +11.00, +10.10, 3.35, 3.82, -6.10, 6.10, 0.06, UV_SC_RUST_TIN, UV_ROOF_ZINC_CORR, UV_ROOF_DARK_STEEL, M_SC, n_bays_z=3)

    # 8. Market Management Office Enclosure (rear-left corner X in [-9.8..-4.2], Z in [-5.9..-2.1], H=3.35m)
    # With true 3D recessed reflective-glass windows & metal rolling shutter door!
    off_cx, off_cz = -7.00, -4.00
    add_box_g(bm, (off_cx, 0.34 + 1.50, off_cz), (5.60, 3.00, 3.80), UV_SC_STUCCO_OCHRE, M_SC, uv_side=UV_SC_STUCCO_OCHRE, uv_top=UV_ROOF_CONCRETE, skip_bottom=True)
    # Recessed office front window (+Z facing market hall) + side window (-X exterior)
    tku.build_recessed_window_cutout(
        bm, center_g=(-6.10, 1.98, -2.10), width_m=1.90, height_m=1.15, depth_m=0.16,
        facing="+Z", mat_wall_idx=M_SC, mat_frame_idx=M_ROOF, mat_glass_idx=M_GLASS,
        uv_jamb=UV_SC_STUCCO_SAGE, uv_frame=UV_ROOF_DARK_STEEL, uv_sill=UV_ROOF_CONCRETE, mullions=1,
    )
    tku.build_recessed_window_cutout(
        bm, center_g=(-9.80, 1.98, -4.00), width_m=1.80, height_m=1.15, depth_m=0.16,
        facing="-X", mat_wall_idx=M_SC, mat_frame_idx=M_ROOF, mat_glass_idx=M_GLASS,
        uv_jamb=UV_SC_STUCCO_SAGE, uv_frame=UV_ROOF_DARK_STEEL, uv_sill=UV_ROOF_CONCRETE, mullions=1,
    )
    # Office shutter door on +Z face
    add_quad_g(bm, (-9.25, 0.34, -2.08), (-7.75, 0.34, -2.08), (-7.75, 2.55, -2.08), (-9.25, 2.55, -2.08), UV_SC_SHUTTER, M_SC)

    # 9. Shaded Interior Timber/Concrete Produce Market Stalls & Fruit Crates (vn_ql20_rubber_bark bottom & mid bands!)
    stall_rows = [
        # (cx, cz, length_x, depth_z, crate_uv)
        (-6.20,  2.80, 5.20, 1.65, UV_QL20_CRATES_LEFT),
        ( 0.00,  2.80, 4.40, 1.65, UV_QL20_CRATES_RIGHT),
        (+6.20,  2.80, 5.20, 1.65, UV_QL20_CRATES_LEFT),
        ( 0.00, -2.40, 4.80, 1.65, UV_QL20_CRATES_RIGHT),
        (+6.20, -2.40, 5.20, 1.65, UV_QL20_CRATES_LEFT),
    ]
    for (sx, sz, sl, sd, c_uv) in stall_rows:
        # Concrete/timber stall counter base (Y=0.34..1.12m)
        add_box_g(bm, (sx, 0.73, sz), (sl, 0.78, sd), UV_QL20_BAMBOO_WEAVE, M_QL20, uv_top=UV_QL20_TIMBER_PLANKS, skip_bottom=True)
        # Angled produce crate display tier on top of stall counter (Y=1.12..1.52m)
        n_cr = 3 if sl > 4.6 else 2
        cw = (sl - 0.35) / float(n_cr)
        for ci in range(n_cr):
            cr_x = sx - (sl - 0.35) * 0.5 + (ci + 0.5) * cw
            cr_uv = (UV_QL20_CRATE_RAMBUTAN, UV_QL20_CRATE_DURIAN, UV_QL20_CRATE_BANANA)[ci % 3]
            add_angled_fruit_crate_g(bm, cr_x, 1.28, sz + 0.20, cw - 0.14, 0.32, 0.72, tilt_deg=18.0, uv_front_top=cr_uv, uv_side=UV_QL20_TIMBER_POST, mat_idx=M_QL20)
        # Woven bamboo rear stall divider screen (Y=1.12..2.05m)
        add_box_g(bm, (sx, 1.58, sz - sd * 0.44), (sl - 0.10, 0.92, 0.08), UV_QL20_BAMBOO_WEAVE, M_QL20)

    # Low entrance safety bollards & concrete planters flanking front stairs
    for bx in (-4.80, -3.20, 3.20, 4.80):
        add_cyl_g(bm, (bx, 0.40, 7.25), 0.08, 0.075, 0.80, axis_g="Y", segs=6, mat_idx=M_SC, uv_box=UV_SC_BUMPER_YB, cap_bot=False)
    # 6 hanging industrial enamel market ceiling lamps along main central aisle (Y = 4.35..5.65m)
    for lx in (-6.50, 0.0, +6.50):
        for lz in (-1.90, +1.90):
            add_strut_g(bm, (lx, 5.75, lz), (lx, 4.55, lz), 0.018, 4, UV_ROOF_DARK_STEEL, M_ROOF)
            add_cyl_g(bm, (lx, 4.46, lz), 0.30, 0.08, 0.20, axis_g="Y", segs=8, mat_idx=M_SC, uv_box=UV_SC_INOX_TANK)
    # Corner concrete planters at front market entry flanking the central doorway
    for px_p in (-4.20, +4.20):
        add_cyl_g(bm, (px_p, 0.34 + 0.28, 6.65), 0.24, 0.32, 0.56, axis_g="Y", segs=8, mat_idx=M_SC, uv_box=UV_SC_CLAY_POT, cap_bot=False)

    obj = bm_to_object("Hero_KiemTan_MarketHall", bm, mats, smooth=False)

    bev = tku.apply_bevel_weighted_normals(obj, width_m=0.024, angle_limit_deg=35.0, min_edge_len_m=0.40, max_edge_count=85)
    ao = tku.bake_vertex_ao_and_dirt(obj, dirt_height_m=0.90, dirt_min=0.58, ao_samples=16, ao_dist_m=2.20, ao_strength=0.42)

    out_path = os.path.join(HEROES_DIR, "hero_kiem_tan_market_hall.glb")
    res = tku.export_toe3_glb([obj], out_path, tex_uri_map=TEX_URI_MAP_QL20)
    patch_glb_materials(
        out_path,
        {
            "mat_kt_market_facade_roof": {"baseColorFactor": [0.80, 0.80, 0.78, 1.0], "roughnessFactor": 0.84, "normalScale": 0.34},
            "mat_kt_market_concrete_steel": {"baseColorFactor": [0.80, 0.79, 0.77, 1.0], "normalScale": 0.35},
            "mat_kt_market_stalls_produce": {"baseColorFactor": [0.82, 0.81, 0.79, 1.0], "roughnessFactor": 0.82, "normalScale": 0.35},
            "mat_kt_market_reflective_glass": {"baseColorFactor": [0.09, 0.17, 0.21, 1.0], "roughnessFactor": 0.09, "metallicFactor": 0.18},
        },
    )
    res["bytes"] = os.path.getsize(out_path)
    res["bevel"] = bev
    res["ao"] = ao
    print(f"  [MARKET_HALL] bev={bev} | ao={ao}")
    return res


# ===========================================================================
# 4. hero_ql20_hammock_cafe_stall.glb (~1,600 - 2,800 tris, 16m x 10m x 4.6m)
# ===========================================================================
def build_04_hero_ql20_hammock_cafe_stall() -> dict:
    tku.clear_blender_scene()

    m_ql20 = tku.make_external_pbr_mat(
        "mat_ql20_cafe_timber_produce",
        albedo_path="vn_ql20_rubber_bark_albedo.jpg",
        normal_path="vn_ql20_rubber_bark_normal.png",
        roughness=0.84,
        metallic=0.0,
        normal_strength=0.36,
    )
    m_sc = tku.make_external_pbr_mat(
        "mat_ql20_cafe_roof_stucco",
        albedo_path="vn_rev63_street_chaos_albedo.jpg",
        normal_path="vn_rev63_street_chaos_normal.png",
        roughness=0.83,
        metallic=0.0,
        normal_strength=0.35,
    )
    m_roof = tku.make_external_pbr_mat(
        "mat_ql20_cafe_concrete_steel",
        albedo_path="vn_materials_roof_albedo.jpg",
        normal_path="vn_materials_roof_normal.png",
        orm_path="vn_materials_roof_orm.png",
        roughness=0.86,
        metallic=0.0,
        normal_strength=0.35,
    )
    m_glass = tku.make_reflective_glass_mat(
        "mat_ql20_cafe_reflective_glass",
        tint=(0.10, 0.18, 0.22, 1.0),
        roughness=0.09,
        metallic=0.18,
    )
    mats = [m_ql20, m_sc, m_roof, m_glass]
    M_QL20, M_SC, M_ROOF, M_GLASS = 0, 1, 2, 3

    bm = bmesh.new()

    # Exact footprint envelope: W = 16.0m (X: -8.0..+8.0), D = 10.0m (Z: -5.0..+5.0), H = 4.6m (Y: 0..4.6)
    # 1. Ground-seated shaded concrete veranda floor pad (Y = 0.00..0.16m)
    add_tiled_wall_box_g(bm, (0.0, 0.08, -0.20), (15.40, 0.16, 8.80), n_bays_x=3, uv_front=UV_ROOF_CONCRETE, mat_idx=M_ROOF, uv_top=UV_ROOF_CONCRETE)

    # 2. Rear Enclosed Kitchen / Drink Service Room (X in [-7.2..+7.2], Z in [-4.5..-1.8], H = 3.10m)
    # Finished cleanly on all 4 sides with 2 recessed reflective-glass windows + door!
    add_tiled_wall_box_g(bm, (0.0, 0.16 + 1.46, -3.15), (14.40, 2.92, 2.70), n_bays_x=3, uv_front=UV_SC_STUCCO_OCHRE, mat_idx=M_SC, uv_back=UV_SC_STUCCO_OCHRE, uv_side=UV_QL20_BAMBOO_WEAVE)
    # Recessed service pass-through window & rear exterior window
    tku.build_recessed_window_cutout(
        bm, center_g=(-3.20, 1.78, -1.80), width_m=2.10, height_m=1.15, depth_m=0.16,
        facing="+Z", mat_wall_idx=M_SC, mat_frame_idx=M_ROOF, mat_glass_idx=M_GLASS,
        uv_jamb=UV_SC_STUCCO_OCHRE, uv_frame=UV_ROOF_DARK_STEEL, uv_sill=UV_QL20_TIMBER_POST, mullions=1,
    )
    tku.build_recessed_window_cutout(
        bm, center_g=(+3.40, 1.78, -1.80), width_m=2.00, height_m=1.15, depth_m=0.16,
        facing="+Z", mat_wall_idx=M_SC, mat_frame_idx=M_ROOF, mat_glass_idx=M_GLASS,
        uv_jamb=UV_SC_STUCCO_OCHRE, uv_frame=UV_ROOF_DARK_STEEL, uv_sill=UV_QL20_TIMBER_POST, mullions=1,
    )
    tku.build_recessed_window_cutout(
        bm, center_g=(0.00, 1.85, -4.50), width_m=1.80, height_m=1.05, depth_m=0.15,
        facing="-Z", mat_wall_idx=M_SC, mat_frame_idx=M_ROOF, mat_glass_idx=M_GLASS,
        uv_jamb=UV_SC_STUCCO_OCHRE, uv_frame=UV_ROOF_DARK_STEEL, uv_sill=UV_ROOF_CONCRETE, mullions=1,
    )
    # Timber drink counter bar projecting out from service wall
    add_box_g(bm, (-3.20, 0.56, -1.42), (3.40, 0.80, 0.72), UV_QL20_BAMBOO_WEAVE, M_QL20, uv_top=UV_QL20_TIMBER_PLANKS, skip_bottom=True)
    # Chilled upright glass-front beverage cooler beside counter
    add_box_g(bm, (+0.45, 0.16 + 0.92, -1.45), (0.82, 1.84, 0.68), UV_SC_STUCCO_SAGE, M_SC, skip_bottom=True)
    add_quad_g(bm, (0.12, 0.62, -1.105), (0.78, 0.62, -1.105), (0.78, 1.84, -1.105), (0.12, 1.84, -1.105), (0.0, 0.0, 1.0, 1.0), M_GLASS)

    # 3. Weathered Timber Pavilion Posts, Eave Beams, Rafters & Woven Bamboo Side Screens
    post_xs = (-7.20, -3.60, 0.00, +3.60, +7.20)
    for px in post_xs:
        # Front veranda posts (Z = +3.30, Y = 0.16..2.98)
        add_cyl_g(bm, (px, 1.57, 3.30), 0.115, 0.105, 2.82, axis_g="Y", segs=6, mat_idx=M_QL20, uv_box=UV_QL20_TIMBER_POST, cap_bot=False)
        # Mid pavilion posts (Z = +0.40, Y = 0.16..3.85)
        add_cyl_g(bm, (px, 2.00, 0.40), 0.120, 0.110, 3.68, axis_g="Y", segs=6, mat_idx=M_QL20, uv_box=UV_QL20_TIMBER_POST, cap_bot=False)
        # Diagonal timber knee braces
        if px < 7.0:
            add_strut_g(bm, (px, 2.45, 3.30), (px + 0.65, 2.95, 3.30), 0.048, 4, UV_QL20_TIMBER_POST, M_QL20)
        # Exposed roof rafters spanning from front eave to ridge to rear eave
        add_strut_g(bm, (px, 2.86, 4.30), (px, 4.46, -0.50), 0.065, 4, UV_QL20_TIMBER_POST, M_QL20)
        add_strut_g(bm, (px, 4.46, -0.50), (px, 3.05, -4.80), 0.065, 4, UV_QL20_TIMBER_POST, M_QL20)

    # Front & ridge horizontal timber purlins
    add_tiled_wall_box_g(bm, (0.0, 2.94, 3.30), (14.80, 0.18, 0.16), n_bays_x=3, uv_front=UV_QL20_TIMBER_POST, mat_idx=M_QL20, skip_bottom=False)
    add_tiled_wall_box_g(bm, (0.0, 4.42, -0.50), (14.80, 0.22, 0.18), n_bays_x=3, uv_front=UV_QL20_TIMBER_POST, mat_idx=M_QL20, skip_bottom=False)

    # Woven bamboo half-height privacy screens on Left (-X) & Right (+X) veranda sides
    for sx in (-7.20, +7.20):
        add_box_g(bm, (sx, 0.16 + 0.85, 0.70), (0.10, 1.70, 5.00), UV_QL20_BAMBOO_WEAVE, M_QL20, skip_bottom=True)

    # 4. Pitched Matte Corrugated Tin & Thatch-Trim Pavilion Roof (W=16.0m, D=9.8m, Ridge H=4.60m exact!)
    # Front slope (+Z: Z=-0.50 -> +4.45, Y=4.60 -> 2.88) + Rear slope (-Z: Z=-0.50 -> -4.95, Y=4.60 -> 3.04)
    add_sloped_roof_z(bm, -8.00, 8.00, 2.88, 4.45, 4.60, -0.50, 0.09, UV_SC_RUST_TIN, UV_QL20_BAMBOO_WEAVE, UV_QL20_TIMBER_POST, M_SC, n_bays_x=4)
    add_sloped_roof_z(bm, -8.00, 8.00, 4.60, -0.50, 3.04, -4.95, 0.09, UV_SC_RUST_TIN, UV_QL20_BAMBOO_WEAVE, UV_QL20_TIMBER_POST, M_SC, n_bays_x=4)
    # Left & right woven-bamboo gable infill triangles under roof ridge
    for sx, flip in ((-7.20, False), (+7.20, True)):
        if not flip:
            add_tri_g(bm, (sx, 3.04, -4.55), (sx, 2.94, 3.40), (sx, 4.52, -0.50), UV_QL20_BAMBOO_WEAVE, M_QL20)
        else:
            add_tri_g(bm, (sx, 2.94, 3.40), (sx, 3.04, -4.55), (sx, 4.52, -0.50), UV_QL20_BAMBOO_WEAVE, M_QL20)
    # Neutral dark-teal wooden roadside fascia board along front eave (0 real brands!)
    add_tiled_wall_box_g(bm, (0.0, 2.96, 4.46), (11.60, 0.62, 0.10), n_bays_x=3, uv_front=UV_SC_SIGN_TEAL, mat_idx=M_SC, uv_back=UV_QL20_TIMBER_POST, skip_bottom=False)
    # Front striped canvas sun-skirt valance hanging over roadside fruit stall
    add_sloped_roof_z(bm, -6.80, 2.80, 2.38, 4.98, 2.86, 4.40, 0.05, UV_SC_AWNING_STR, UV_SC_STUCCO_OCHRE, UV_SC_SIGN_TEAL, M_SC, n_bays_x=3)

    # 5. FIVE Slung Curved 3D Fabric Hammocks on Folding Steel Stands (Iconic QL.20 "Ca Phe Vong"!)
    # Positioned clearly in the open shaded front veranda bay (Z = +1.75..+2.10 m) so drivers see them from QL.20!
    hammock_specs = [
        (-5.65, 1.85, UV_SC_AWNING_STR),
        (-3.20, 1.72, UV_SC_PLAST_BLUE),
        (-0.75, 1.88, UV_SC_SIGN_RED),
        (+2.25, 1.80, UV_SC_AWNING_STR),
        (+5.15, 1.85, UV_SC_STUCCO_TERRA),
    ]
    for (hx, hz, fab_uv) in hammock_specs:
        # Steel folding stand base bar + angled A-frame end arms along Z (L = 2.25 m)
        z_a, z_b = hz - 1.12, hz + 1.12
        add_strut_g(bm, (hx, 0.22, z_a + 0.25), (hx, 0.22, z_b - 0.25), 0.024, 4, UV_ROOF_DARK_STEEL, M_ROOF)
        for sz_end, sign_z in ((z_a, -1.0), (z_b, +1.0)):
            # Angled hook riser + transverse spreader foot
            add_strut_g(bm, (hx, 0.22, sz_end - sign_z * 0.25), (hx, 1.02, sz_end), 0.024, 4, UV_ROOF_DARK_STEEL, M_ROOF)
            add_strut_g(bm, (hx - 0.36, 0.18, sz_end - sign_z * 0.16), (hx + 0.36, 0.18, sz_end - sign_z * 0.16), 0.022, 4, UV_ROOF_DARK_STEEL, M_ROOF)
        # Curved catenary 3D slung hammock fabric (5 lengthwise stations x 3 crosswise trough points)
        c_zs = [z_a + 0.08, z_a + 0.56, hz, z_b - 0.56, z_b - 0.08]
        c_ys = [0.98, 0.68, 0.55, 0.68, 0.98]
        c_ws = [0.16, 0.38, 0.44, 0.38, 0.16]
        for ki in range(len(c_zs) - 1):
            za0, za1 = c_zs[ki], c_zs[ki + 1]
            ya0, ya1 = c_ys[ki], c_ys[ki + 1]
            wa0, wa1 = c_ws[ki], c_ws[ki + 1]
            dip0, dip1 = 0.12 * (wa0 / 0.40), 0.12 * (wa1 / 0.40)
            # Left half & right half of curved fabric trough (solid thin double-layer via top + slight offset underside)
            p_l0, p_m0, p_r0 = (hx - wa0, ya0 + dip0, za0), (hx, ya0, za0), (hx + wa0, ya0 + dip0, za0)
            p_l1, p_m1, p_r1 = (hx - wa1, ya1 + dip1, za1), (hx, ya1, za1), (hx + wa1, ya1 + dip1, za1)
            add_quad_g(bm, p_l1, p_m1, p_m0, p_l0, fab_uv, M_SC)
            add_quad_g(bm, p_m1, p_r1, p_r0, p_m0, fab_uv, M_SC)
            # Underside of hammock fabric (0.025m thick so zero backface culling gaps from low angles!)
            u_l0, u_m0, u_r0 = (p_l0[0], p_l0[1] - 0.025, za0), (p_m0[0], p_m0[1] - 0.025, za0), (p_r0[0], p_r0[1] - 0.025, za0)
            u_l1, u_m1, u_r1 = (p_l1[0], p_l1[1] - 0.025, za1), (p_m1[0], p_m1[1] - 0.025, za1), (p_r1[0], p_r1[1] - 0.025, za1)
            add_quad_g(bm, u_l0, u_m0, u_m1, u_l1, fab_uv, M_SC)
            add_quad_g(bm, u_m0, u_r0, u_r1, u_m1, fab_uv, M_SC)

    # Low Vietnamese plastic café tables & colorful stools beside the hammocks
    for idx, (tx, tz) in enumerate(((-4.45, 1.55), (-2.15, 1.40), (0.45, 1.55), (3.15, 1.45), (5.85, 1.50))):
        t_uv = UV_SC_PLAST_BLUE if idx % 2 == 0 else UV_SC_PLAST_RED
        # Low molded plastic table (Y=0.16..0.64m)
        add_box_g(bm, (tx, 0.62, tz), (0.58, 0.04, 0.44), t_uv, M_SC)
        for lx in (-0.23, 0.23):
            for lz in (-0.17, 0.17):
                add_box_g(bm, (tx + lx, 0.39, tz + lz), (0.04, 0.46, 0.04), t_uv, M_SC, skip_bottom=True)
        # Pair of low plastic stools beside table
        s_uv = UV_SC_PLAST_RED if idx % 2 == 0 else UV_SC_PLAST_BLUE
        for sox, soz in ((-0.46, -0.35), (+0.44, +0.32)):
            add_box_g(bm, (tx + sox, 0.43, tz + soz), (0.28, 0.04, 0.28), s_uv, M_SC)
            add_box_g(bm, (tx + sox, 0.295, tz + soz), (0.22, 0.27, 0.22), s_uv, M_SC, skip_bottom=True)

    # 6. Tiered Front Roadside Fruit Stall Counter (X in [-6.5..+2.6], Z in [+3.5..+4.65])
    add_box_g(bm, (-1.95, 0.36, 4.05), (8.90, 0.72, 1.12), UV_QL20_TIMBER_PLANKS, M_QL20, uv_top=UV_QL20_TIMBER_PLANKS, skip_bottom=True)
    add_box_g(bm, (-1.95, 0.86, 3.74), (8.70, 0.32, 0.52), UV_QL20_TIMBER_POST, M_QL20, skip_bottom=True)
    # 10 colorful angled 3D fruit crates (rambutan, durian, banana, green guava!) across front & upper tiers
    crate_uvs = (UV_QL20_CRATE_RAMBUTAN, UV_QL20_CRATE_DURIAN, UV_QL20_CRATE_BANANA, UV_QL20_CRATE_WDURIAN, UV_QL20_CRATE_GREEN)
    for ci in range(7):
        cx_c = -5.70 + ci * 1.24
        add_angled_fruit_crate_g(bm, cx_c, 0.86, 4.30, 1.06, 0.32, 0.56, tilt_deg=24.0, uv_front_top=crate_uvs[ci % 5], uv_side=UV_QL20_TIMBER_POST, mat_idx=M_QL20)
    for ci in range(5):
        cx_c = -4.90 + ci * 1.48
        add_angled_fruit_crate_g(bm, cx_c, 1.20, 3.72, 1.22, 0.30, 0.50, tilt_deg=20.0, uv_front_top=crate_uvs[(ci + 2) % 5], uv_side=UV_QL20_TIMBER_POST, mat_idx=M_QL20)

    obj = bm_to_object("Hero_QL20_HammockCafeStall", bm, mats, smooth=False)

    bev = tku.apply_bevel_weighted_normals(obj, width_m=0.020, angle_limit_deg=35.0, min_edge_len_m=0.38, max_edge_count=65)
    ao = tku.bake_vertex_ao_and_dirt(obj, dirt_height_m=0.85, dirt_min=0.58, ao_samples=16, ao_dist_m=2.00, ao_strength=0.40)

    out_path = os.path.join(HEROES_DIR, "hero_ql20_hammock_cafe_stall.glb")
    res = tku.export_toe3_glb([obj], out_path, tex_uri_map=TEX_URI_MAP_QL20)
    patch_glb_materials(
        out_path,
        {
            "mat_ql20_cafe_timber_produce": {"baseColorFactor": [0.82, 0.81, 0.78, 1.0], "roughnessFactor": 0.84, "normalScale": 0.36},
            "mat_ql20_cafe_roof_stucco": {"baseColorFactor": [0.80, 0.79, 0.77, 1.0], "roughnessFactor": 0.83, "normalScale": 0.35},
            "mat_ql20_cafe_concrete_steel": {"baseColorFactor": [0.80, 0.79, 0.77, 1.0], "normalScale": 0.35},
            "mat_ql20_cafe_reflective_glass": {"baseColorFactor": [0.10, 0.18, 0.22, 1.0], "roughnessFactor": 0.09, "metallicFactor": 0.18},
        },
    )
    res["bytes"] = os.path.getsize(out_path)
    res["bevel"] = bev
    res["ao"] = ao
    print(f"  [HAMMOCK_CAFE] bev={bev} | ao={ao}")
    return res


# ===========================================================================
# 5. hero_kiem_tan_fuel_station.glb (~2,200 - 3,500 tris, 18m x 13m, clear_H>=5.45m)
# ===========================================================================
def build_05_hero_kiem_tan_fuel_station() -> dict:
    tku.clear_blender_scene()

    m_trim = tku.make_external_pbr_mat(
        "mat_kt_fuel_canopy_trim",
        albedo_path="vn_bonnuoc_architectural_trim_albedo.jpg",
        roughness=0.62,
        metallic=0.08,
    )
    m_sc = tku.make_external_pbr_mat(
        "mat_kt_fuel_office_stucco",
        albedo_path="vn_rev63_street_chaos_albedo.jpg",
        normal_path="vn_rev63_street_chaos_normal.png",
        roughness=0.84,
        metallic=0.0,
        normal_strength=0.34,
    )
    m_roof = tku.make_external_pbr_mat(
        "mat_kt_fuel_concrete_steel",
        albedo_path="vn_materials_roof_albedo.jpg",
        normal_path="vn_materials_roof_normal.png",
        orm_path="vn_materials_roof_orm.png",
        roughness=0.84,
        metallic=0.0,
        normal_strength=0.35,
    )
    m_amber = make_untextured_mat("mat_kt_fuel_amber_accent", (0.64, 0.34, 0.04), roughness=0.52, metallic=0.08)
    m_glass = tku.make_reflective_glass_mat(
        "mat_kt_fuel_reflective_glass",
        tint=(0.08, 0.16, 0.22, 1.0),
        roughness=0.09,
        metallic=0.18,
    )
    mats = [m_trim, m_sc, m_roof, m_amber, m_glass]
    M_TRIM, M_SC, M_ROOF, M_AMBER, M_GLASS = 0, 1, 2, 3, 4

    bm = bmesh.new()

    # Exact total footprint: W = 18.00 m (X in [-9.00..+9.00]), D = 13.00 m (Z in [-5.80..+7.20])
    # CRITICAL DRIVE-THROUGH COACH FUEL LANE:
    #   - Runs unobstructed along X from -9.00 to +9.00 m!
    #   - Front pump island: Z in [-4.95 .. -3.95] (center Z = -4.45 m, X in [-5.60 .. +5.60])
    #   - Rear pump island:  Z in [+1.55 .. +2.55] (center Z = +2.05 m, X in [-5.60 .. +5.60])
    #   - CLEAR CENTRAL COACH LANE: Z in [-3.95 .. +1.55] => 5.50 m curb-to-curb unobstructed width!
    #     Center Z = -1.20 m! Clear overhead soffit height = 5.55 m (>= 5.45 m)!
    #   - Rear 1F Office & Public WC Building: X in [-8.40 .. +8.40], Z in [+3.70 .. +7.20] (center Z = +5.45 m)

    y_soffit = 5.55
    y_fascia_top = 6.75

    # 1. Overhead Drive-Through Petrol Canopy (X in [-9.00..+9.00], Z in [-5.80..+3.20], Y = 5.55..6.90 m)
    # Main beveled navy aluminum fascia box subdivided cleanly into 4 bays along X!
    add_tiled_wall_box_g(
        bm, (0.0, 0.5 * (y_soffit + y_fascia_top), -1.30), (17.92, y_fascia_top - y_soffit, 8.92),
        n_bays_x=4, uv_front=UV_TRIM_NAVY_ALU, mat_idx=M_TRIM,
        uv_back=UV_TRIM_NAVY_ALU, uv_side=UV_TRIM_NAVY_ALU, uv_top=UV_TRIM_FLUTED_SILV, skip_bottom=True,
    )
    # Recessed cream/silver soffit underside panel at exact Y = 5.55 m + 8 recessed LED downlight frames + soffit steel ribs
    for bi in range(4):
        xa = -8.96 + bi * 4.48
        add_quad_g(bm, (xa, y_soffit, -5.76), (xa + 4.48, y_soffit, -5.76), (xa + 4.48, y_soffit, 3.16), (xa, y_soffit, 3.16), UV_TRIM_CREAM, M_TRIM)
    for lx in (-6.30, -2.10, +2.10, +6.30):
        for lz in (-3.20, +0.60):
            add_box_g(bm, (lx, y_soffit + 0.02, lz), (1.35, 0.04, 0.65), UV_TRIM_WHITE_CONC, M_TRIM, skip_top=True)
    # Exposed canopy soffit structural cross ribs above Y = 5.55 m
    for rx in (-6.60, -4.20, 0.0, +4.20, +6.60):
        add_box_g(bm, (rx, y_soffit + 0.03, -1.30), (0.14, 0.06, 8.80), UV_TRIM_FLUTED_SILV, M_TRIM, skip_top=True)

    # Signature neutral warm-amber horizontal accent stripe bands wrapping ALL 4 canopy fascia sides (0 real brands!)
    for cz_s in (-5.78, +3.18):
        add_tiled_wall_box_g(bm, (0.0, y_soffit + 0.24, cz_s), (18.00, 0.24, 0.06), n_bays_x=4, uv_front=UV_TRIM_CREAM, mat_idx=M_AMBER, skip_bottom=False)
        add_tiled_wall_box_g(bm, (0.0, y_fascia_top - 0.14, cz_s), (18.00, 0.14, 0.06), n_bays_x=4, uv_front=UV_TRIM_CREAM, mat_idx=M_AMBER, skip_bottom=False)
    for sx_s in (-8.98, +8.98):
        add_box_g(bm, (sx_s, y_soffit + 0.24, -1.30), (0.06, 0.24, 9.00), UV_TRIM_CREAM, M_AMBER)
        add_box_g(bm, (sx_s, y_fascia_top - 0.14, -1.30), (0.06, 0.14, 9.00), UV_TRIM_CREAM, M_AMBER)
    # Recessed standing-seam corrugated metal canopy roof deck cap (Y = 6.75..6.92m)
    add_tiled_wall_box_g(bm, (0.0, 6.835, -1.30), (17.50, 0.17, 8.50), n_bays_x=4, uv_front=UV_SC_BLUE_TIN, mat_idx=M_SC, uv_top=UV_SC_BLUE_TIN)

    # 2. TWO Slender Pump Islands + Columns + Twin Diesel Dispensers + Red-White Safety Bollards
    island_zs = (-4.45, +2.05)
    for iz in island_zs:
        # Raised red-white curbed concrete pump island (L=11.2m, D=1.00m -> Z in [iz-0.50 .. iz+0.50], Y=0.00..0.22m)
        add_tiled_wall_box_g(
            bm, (0.0, 0.11, iz), (11.20, 0.22, 1.00), n_bays_x=4,
            uv_front=UV_TRIM_REDWHITE_CURB, mat_idx=M_TRIM,
            uv_back=UV_TRIM_REDWHITE_CURB, uv_side=UV_TRIM_REDWHITE_CURB, uv_top=UV_TRIM_PLINTH, skip_bottom=True,
        )
        # 2 slender navy-clad steel canopy support columns at X = +-4.20 m
        for cx_col in (-4.20, +4.20):
            # Lower impact bumper base (Y=0.22..1.15m)
            add_box_g(bm, (cx_col, 0.685, iz), (0.48, 0.93, 0.48), UV_TRIM_REDWHITE_CURB, M_TRIM, skip_bottom=True)
            # Slender structural navy aluminum column shaft rising cleanly to soffit Y=5.55m
            add_box_g(bm, (cx_col, 3.35, iz), (0.38, 4.40, 0.38), UV_TRIM_NAVY_ALU, M_TRIM, skip_bottom=True)
            # Amber collar stripe band at eye level (Y=2.35m) & column capital plate
            add_box_g(bm, (cx_col, 2.35, iz), (0.42, 0.20, 0.42), UV_TRIM_CREAM, M_AMBER)
            add_box_g(bm, (cx_col, y_soffit - 0.14, iz), (0.58, 0.28, 0.58), UV_TRIM_NAVY_ALU, M_TRIM)

        # Twin sculpted diesel/petrol pump dispensers at X = -1.55 m and +1.55 m
        for px_pump in (-1.55, +1.55):
            # Lower stainless/navy pump cabinet (Y=0.22..1.20m)
            add_box_g(bm, (px_pump, 0.71, iz), (0.92, 0.98, 0.54), UV_TRIM_NAVY_ALU, M_TRIM, skip_bottom=True)
            # Amber dispenser accent surround & top canopy head (Y=1.20..2.02m)
            add_box_g(bm, (px_pump, 1.94, iz), (0.98, 0.18, 0.58), UV_TRIM_CREAM, M_AMBER)
            # Left/right side arch pillars framing display & hose holster
            for hx_s in (-0.40, +0.40):
                add_box_g(bm, (px_pump + hx_s, 1.52, iz), (0.14, 0.68, 0.52), UV_TRIM_FLUTED_SILV, M_TRIM)
            # Recessed dark reflective glass digital meter display screen (front -Z & rear +Z)
            add_box_g(bm, (px_pump, 1.54, iz), (0.66, 0.56, 0.42), UV_ROOF_DARK_STEEL, M_ROOF)
            add_quad_g(bm, (px_pump - 0.28, 1.32, iz - 0.215), (px_pump + 0.28, 1.32, iz - 0.215), (px_pump + 0.28, 1.76, iz - 0.215), (px_pump - 0.28, 1.76, iz - 0.215), (0.0, 0.0, 1.0, 1.0), M_GLASS)
            add_quad_g(bm, (px_pump + 0.28, 1.32, iz + 0.215), (px_pump - 0.28, 1.32, iz + 0.215), (px_pump - 0.28, 1.76, iz + 0.215), (px_pump + 0.28, 1.76, iz + 0.215), (0.0, 0.0, 1.0, 1.0), M_GLASS)
            # Twin hanging flexible fuel nozzle hoses on left & right sides + nozzle holster arms
            for hx_s in (-0.49, +0.49):
                add_strut_g(bm, (px_pump + hx_s, 1.82, iz), (px_pump + hx_s * 1.18, 1.40, iz), 0.024, 5, UV_ROOF_DARK_STEEL, M_ROOF)
                add_strut_g(bm, (px_pump + hx_s * 1.18, 1.40, iz), (px_pump + hx_s * 1.05, 0.96, iz), 0.024, 5, UV_ROOF_DARK_STEEL, M_ROOF)
                add_box_g(bm, (px_pump + hx_s * 0.96, 1.34, iz), (0.08, 0.24, 0.16), UV_ROOF_DARK_STEEL, M_ROOF)
        # Central island diesel price & safety-rules stand + trash bin at X = 0.00 m
        add_box_g(bm, (0.0, 0.22 + 0.72, iz), (0.48, 1.44, 0.14), UV_TRIM_NAVY_ALU, M_TRIM, skip_bottom=True)
        add_box_g(bm, (0.0, 0.22 + 1.12, iz), (0.44, 0.48, 0.18), UV_TRIM_CREAM, M_AMBER)
        add_cyl_g(bm, (0.0, 0.22 + 0.34, iz), 0.18, 0.21, 0.68, axis_g="Y", segs=8, mat_idx=M_SC, uv_box=UV_SC_SIGN_RED, cap_bot=False)

        # 4 steel red-white protective island end bollards + curved U-guard rails (inside island Z bounds [iz-0.50..iz+0.50]!)
        for bx_end in (-5.32, +5.32):
            for bz_off in (-0.28, +0.28):
                add_cyl_g(bm, (bx_end, 0.22 + 0.44, iz + bz_off), 0.075, 0.075, 0.88, axis_g="Y", segs=8, mat_idx=M_TRIM, uv_box=UV_TRIM_REDWHITE_CURB, cap_bot=False)
            add_strut_g(bm, (bx_end, 0.22 + 0.78, iz - 0.28), (bx_end, 0.22 + 0.78, iz + 0.28), 0.045, 5, UV_TRIM_REDWHITE_CURB, M_TRIM)

    # 3. 1F Station Office, Cashier & Public WC Building Behind Canopy (X in [-8.40..+8.40], Z in [+3.70..+7.20], H=3.90m)
    off_z0, off_z1 = 3.70, 7.20
    off_cz = 0.5 * (off_z0 + off_z1)
    # Concrete base plinth (Y=0.00..0.24m) + front covered walkway curb
    add_tiled_wall_box_g(bm, (0.0, 0.12, off_cz), (16.80, 0.24, 3.50), n_bays_x=4, uv_front=UV_ROOF_CONCRETE, mat_idx=M_ROOF, uv_top=UV_ROOF_CONCRETE)
    # Main matte warm-cream stucco wall mass (Y=0.24..3.52m), subdivided cleanly into 4 bays
    add_tiled_wall_box_g(bm, (0.0, 0.24 + 1.64, off_cz), (16.50, 3.28, 3.30), n_bays_x=4, uv_front=UV_SC_STUCCO_OCHRE, mat_idx=M_SC, uv_back=UV_SC_STUCCO_OCHRE, uv_side=UV_SC_STUCCO_OCHRE, uv_top=UV_ROOF_CONCRETE)
    # Ceramic tile dado base trim around office perimeter (Y=0.24..1.02m)
    add_tiled_wall_box_g(bm, (0.0, 0.63, off_z0 - 0.02), (16.56, 0.78, 0.08), n_bays_x=4, uv_front=UV_SC_TILE_DADO, mat_idx=M_SC, skip_bottom=True)
    # Navy & amber roof parapet fascia capping office building (Y=3.52..3.95m)
    add_tiled_wall_box_g(bm, (0.0, 3.735, off_cz), (16.80, 0.43, 3.56), n_bays_x=4, uv_front=UV_TRIM_NAVY_ALU, mat_idx=M_TRIM, uv_back=UV_TRIM_NAVY_ALU, uv_side=UV_TRIM_NAVY_ALU, uv_top=UV_ROOF_CONCRETE, skip_bottom=False)
    add_tiled_wall_box_g(bm, (0.0, 3.56, off_z0 - 0.10), (16.84, 0.12, 0.16), n_bays_x=4, uv_front=UV_TRIM_CREAM, mat_idx=M_AMBER, skip_bottom=False)

    # 3D Recessed Storefront Windows & Glass Entrance Door on -Z face (facing fuel forecourt!)
    tku.build_recessed_window_cutout(
        bm, center_g=(-5.40, 1.92, off_z0 + 0.10), width_m=2.80, height_m=1.45, depth_m=0.16,
        facing="-Z", mat_wall_idx=M_SC, mat_frame_idx=M_ROOF, mat_glass_idx=M_GLASS,
        uv_jamb=UV_SC_STUCCO_SAGE, uv_frame=UV_ROOF_DARK_STEEL, uv_sill=UV_ROOF_CONCRETE, mullions=2,
    )
    tku.build_recessed_window_cutout(
        bm, center_g=(-1.30, 1.48, off_z0 + 0.10), width_m=1.80, height_m=2.35, depth_m=0.16,
        facing="-Z", mat_wall_idx=M_SC, mat_frame_idx=M_ROOF, mat_glass_idx=M_GLASS,
        uv_jamb=UV_SC_STUCCO_SAGE, uv_frame=UV_ROOF_DARK_STEEL, uv_sill=UV_ROOF_CONCRETE, mullions=1, add_lintel_hood=True,
    )
    tku.build_recessed_window_cutout(
        bm, center_g=(+2.20, 1.92, off_z0 + 0.10), width_m=2.40, height_m=1.45, depth_m=0.16,
        facing="-Z", mat_wall_idx=M_SC, mat_frame_idx=M_ROOF, mat_glass_idx=M_GLASS,
        uv_jamb=UV_SC_STUCCO_SAGE, uv_frame=UV_ROOF_DARK_STEEL, uv_sill=UV_ROOF_CONCRETE, mullions=1,
    )
    # Right wing WC entry shutter doors & high ventilation windows (X = +5.6..+7.6)
    for wx in (+5.40, +7.00):
        add_quad_g(bm, (wx + 0.45, 0.24, off_z0 + 0.08), (wx - 0.45, 0.24, off_z0 + 0.08), (wx - 0.45, 2.38, off_z0 + 0.08), (wx + 0.45, 2.38, off_z0 + 0.08), UV_SC_SHUTTER, M_SC)
    # Side & rear windows so building is finished on all 4 sides
    tku.build_recessed_window_cutout(
        bm, center_g=(-8.25, 1.98, off_cz), width_m=1.50, height_m=1.15, depth_m=0.15,
        facing="-X", mat_wall_idx=M_SC, mat_frame_idx=M_ROOF, mat_glass_idx=M_GLASS,
        uv_jamb=UV_SC_STUCCO_SAGE, uv_frame=UV_ROOF_DARK_STEEL, uv_sill=UV_ROOF_CONCRETE, mullions=1,
    )
    tku.build_recessed_window_cutout(
        bm, center_g=(0.0, 1.98, off_z1 - 0.10), width_m=2.20, height_m=1.15, depth_m=0.15,
        facing="+Z", mat_wall_idx=M_SC, mat_frame_idx=M_ROOF, mat_glass_idx=M_GLASS,
        uv_jamb=UV_SC_STUCCO_SAGE, uv_frame=UV_ROOF_DARK_STEEL, uv_sill=UV_ROOF_CONCRETE, mullions=1,
    )

    # Rooftop stainless inox water tank + twin AC outdoor condensers on office roof (authentic rural VN station!)
    add_inox_water_tank_g(bm, cx=+5.60, y_base=3.95, cz=off_cz, mat_sc=M_SC, mat_steel=M_ROOF, scale=0.95, axis="X")
    add_box_g(bm, (-5.80, 4.24, off_cz - 0.55), (0.85, 0.58, 0.34), UV_SC_AC_FAN, M_SC, uv_back=UV_SC_AC_FAN, uv_side=UV_SC_LOUVER)
    add_box_g(bm, (-4.55, 4.24, off_cz - 0.55), (0.85, 0.58, 0.34), UV_SC_AC_FAN, M_SC, uv_back=UV_SC_AC_FAN, uv_side=UV_SC_LOUVER)
    # Protective concrete rain-canopy brow above office entrance & WC doors (Z = 3.05..3.70, Y = 2.86..3.04)
    add_tiled_wall_box_g(bm, (0.0, 2.95, off_z0 - 0.32), (16.20, 0.16, 0.72), n_bays_x=4, uv_front=UV_TRIM_NAVY_ALU, mat_idx=M_TRIM, uv_top=UV_ROOF_CONCRETE, skip_bottom=False)
    # Red fire-safety sand bucket box + motor oil display rack outside cashier office
    add_box_g(bm, (-7.85, 0.68, off_z0 - 0.20), (0.58, 0.88, 0.34), UV_SC_SIGN_RED, M_SC, skip_bottom=True)
    add_box_g(bm, (-3.35, 0.24 + 0.68, off_z0 - 0.22), (0.92, 1.36, 0.42), UV_TRIM_FLUTED_SILV, M_TRIM, skip_bottom=True)
    for sh_y in (0.62, 1.02, 1.40):
        add_box_g(bm, (-3.35, sh_y, off_z0 - 0.36), (0.86, 0.16, 0.22), UV_SC_PLAST_BLUE, M_SC)
    # 2 terracotta potted shrubs flanking cashier entrance
    for px_p in (-2.55, -0.05):
        add_cyl_g(bm, (px_p, 0.24 + 0.24, off_z0 - 0.22), 0.18, 0.24, 0.48, axis_g="Y", segs=8, mat_idx=M_SC, uv_box=UV_SC_CLAY_POT, cap_bot=False)

    obj = bm_to_object("Hero_KiemTan_FuelStation", bm, mats, smooth=False)

    bev = tku.apply_bevel_weighted_normals(obj, width_m=0.022, angle_limit_deg=35.0, min_edge_len_m=0.35, max_edge_count=105)
    ao = tku.bake_vertex_ao_and_dirt(obj, dirt_height_m=0.85, dirt_min=0.58, ao_samples=16, ao_dist_m=2.00, ao_strength=0.40)

    out_path = os.path.join(HEROES_DIR, "hero_kiem_tan_fuel_station.glb")
    res = tku.export_toe3_glb([obj], out_path, tex_uri_map=TEX_URI_MAP_QL20)
    patch_glb_materials(
        out_path,
        {
            "mat_kt_fuel_canopy_trim": {"baseColorFactor": [0.80, 0.80, 0.79, 1.0], "roughnessFactor": 0.62, "metallicFactor": 0.08},
            "mat_kt_fuel_office_stucco": {"baseColorFactor": [0.81, 0.80, 0.78, 1.0], "roughnessFactor": 0.84, "normalScale": 0.34},
            "mat_kt_fuel_concrete_steel": {"baseColorFactor": [0.80, 0.79, 0.77, 1.0], "normalScale": 0.35},
            "mat_kt_fuel_amber_accent": {"baseColorFactor": [0.64, 0.34, 0.04, 1.0], "roughnessFactor": 0.52, "metallicFactor": 0.08},
            "mat_kt_fuel_reflective_glass": {"baseColorFactor": [0.08, 0.16, 0.22, 1.0], "roughnessFactor": 0.09, "metallicFactor": 0.18},
        },
    )
    res["bytes"] = os.path.getsize(out_path)
    res["bevel"] = bev
    res["ao"] = ao
    print(f"  [FUEL_STATION] bev={bev} | ao={ao}")
    return res


# ===========================================================================
# 6. hero_ql20_kiemtan_qcvn_gantry.glb (~1,100 - 2,000 tris, clear_W>=15.2m, clear_H>=6.30m)
# ===========================================================================
def build_06_hero_ql20_kiemtan_qcvn_gantry() -> dict:
    tku.clear_blender_scene()

    m_steel = tku.make_external_pbr_mat(
        "mat_ql20_gantry_galv_steel",
        albedo_path="vn_bonnuoc_qcvn_signs_albedo.jpg",
        roughness=0.56,
        metallic=0.32,
    )
    m_conc = tku.make_external_pbr_mat(
        "mat_ql20_gantry_concrete",
        albedo_path="vn_materials_roof_albedo.jpg",
        normal_path="vn_materials_roof_normal.png",
        orm_path="vn_materials_roof_orm.png",
        roughness=0.88,
        metallic=0.0,
        normal_strength=0.35,
    )
    # Neutral QCVN 41:2019 highway signage enamel materials (0 real brands, calibrated Rev 6.2 linear <= 0.68!)
    m_qcvn_green = make_untextured_mat("mat_ql20_qcvn_green", (0.022, 0.145, 0.068), roughness=0.56, metallic=0.05)
    m_qcvn_white = make_untextured_mat("mat_ql20_qcvn_cream_white", (0.64, 0.65, 0.63), roughness=0.58, metallic=0.04)
    m_qcvn_yellow = make_untextured_mat("mat_ql20_qcvn_route_yellow", (0.66, 0.49, 0.04), roughness=0.54, metallic=0.05)
    m_qcvn_red = make_untextured_mat("mat_ql20_qcvn_speed_red", (0.48, 0.055, 0.045), roughness=0.56, metallic=0.05)
    mats = [m_steel, m_conc, m_qcvn_green, m_qcvn_white, m_qcvn_yellow, m_qcvn_red]
    M_STEEL, M_CONC, M_GREEN, M_WHITE, M_YELLOW, M_RED = 0, 1, 2, 3, 4, 5

    bm = bmesh.new()

    # Strict QCVN 41:2019 clearance spanning ql20_2lane (13.0-13.6 m):
    # - Plinth centers at X = +-8.25 m (width 0.90 m -> inner faces at |X| = 7.80 m => clear_W = 15.60 m >= 15.20 m!)
    # - Horizontal truss bottom chord & signboard bottom strictly at Y >= 6.45 m (>= 6.30 m!)
    plinth_x = 8.25
    y_plinth_top = 0.95
    y_truss_bot = 6.50
    y_truss_top = 7.95
    z_truss_half = 0.42

    # 1. Twin Concrete Plinth Footings + 4-Chord Galvanized Vertical Lattice Towers
    for side in (-1.0, +1.0):
        px = side * plinth_x
        # Stepped concrete plinth footing flush at Y = 0.000 m (W=0.90m, H=0.95m, D=1.25m)
        add_box_g(bm, (px, 0.475, 0.0), (0.90, 0.95, 1.25), UV_ROOF_CONCRETE, M_CONC, skip_bottom=True)
        # Galvanized steel anchor base plate
        add_box_g(bm, (px, y_plinth_top + 0.04, 0.0), (0.74, 0.08, 1.06), UV_QCVN_GALV_STEEL, M_STEEL)

        # 4 corner steel tube columns of vertical lattice tower (X = px +- 0.28, Z = +-0.40)
        cx_in = px - side * 0.28
        cx_out = px + side * 0.28
        for cx_c in (cx_in, cx_out):
            for cz_c in (-z_truss_half, +z_truss_half):
                add_strut_g(bm, (cx_c, y_plinth_top + 0.06, cz_c), (cx_c, y_truss_top + 0.35, cz_c), 0.062, 5, UV_QCVN_GALV_STEEL, M_STEEL)

        # Horizontal tie rings & diagonal lattice X-bracing up the tower (5 vertical bays)
        bay_ys = [y_plinth_top + 0.15 + k * ((y_truss_top - y_plinth_top - 0.15) / 5.0) for k in range(6)]
        for ki in range(len(bay_ys)):
            yb = bay_ys[ki]
            add_strut_g(bm, (cx_in, yb, -z_truss_half), (cx_out, yb, -z_truss_half), 0.030, 4, UV_QCVN_GALV_STEEL, M_STEEL)
            add_strut_g(bm, (cx_in, yb, +z_truss_half), (cx_out, yb, +z_truss_half), 0.030, 4, UV_QCVN_GALV_STEEL, M_STEEL)
            add_strut_g(bm, (cx_in, yb, -z_truss_half), (cx_in, yb, +z_truss_half), 0.030, 4, UV_QCVN_GALV_STEEL, M_STEEL)
            add_strut_g(bm, (cx_out, yb, -z_truss_half), (cx_out, yb, +z_truss_half), 0.030, 4, UV_QCVN_GALV_STEEL, M_STEEL)
            if ki < len(bay_ys) - 1:
                yn = bay_ys[ki + 1]
                # Alternating diagonals on front/rear/outer faces
                if ki % 2 == 0:
                    add_strut_g(bm, (cx_in, yb, +z_truss_half), (cx_out, yn, +z_truss_half), 0.026, 4, UV_QCVN_GALV_STEEL, M_STEEL)
                    add_strut_g(bm, (cx_out, yb, -z_truss_half), (cx_in, yn, -z_truss_half), 0.026, 4, UV_QCVN_GALV_STEEL, M_STEEL)
                    add_strut_g(bm, (cx_out, yb, -z_truss_half), (cx_out, yn, +z_truss_half), 0.026, 4, UV_QCVN_GALV_STEEL, M_STEEL)
                else:
                    add_strut_g(bm, (cx_out, yb, +z_truss_half), (cx_in, yn, +z_truss_half), 0.026, 4, UV_QCVN_GALV_STEEL, M_STEEL)
                    add_strut_g(bm, (cx_in, yb, -z_truss_half), (cx_out, yn, -z_truss_half), 0.026, 4, UV_QCVN_GALV_STEEL, M_STEEL)
                    add_strut_g(bm, (cx_out, yb, +z_truss_half), (cx_out, yn, -z_truss_half), 0.026, 4, UV_QCVN_GALV_STEEL, M_STEEL)

    # 2. Horizontal 4-Chord Galvanized Steel Overhead Box Truss (X in [-8.55..+8.55], Y = 6.50..7.95 m!)
    for yc in (y_truss_bot, y_truss_top):
        for zc in (-z_truss_half, +z_truss_half):
            add_strut_g(bm, (-8.55, yc, zc), (+8.55, yc, zc), 0.060, 5, UV_QCVN_GALV_STEEL, M_STEEL)
    n_span_bays = 10
    span_xs = [-7.95 + k * (15.90 / float(n_span_bays)) for k in range(n_span_bays + 1)]
    for ki, sx in enumerate(span_xs):
        # Vertical posts & top/bottom cross ties at each bay
        add_strut_g(bm, (sx, y_truss_bot, -z_truss_half), (sx, y_truss_top, -z_truss_half), 0.032, 4, UV_QCVN_GALV_STEEL, M_STEEL)
        add_strut_g(bm, (sx, y_truss_bot, +z_truss_half), (sx, y_truss_top, +z_truss_half), 0.032, 4, UV_QCVN_GALV_STEEL, M_STEEL)
        add_strut_g(bm, (sx, y_truss_bot, -z_truss_half), (sx, y_truss_bot, +z_truss_half), 0.028, 4, UV_QCVN_GALV_STEEL, M_STEEL)
        add_strut_g(bm, (sx, y_truss_top, -z_truss_half), (sx, y_truss_top, +z_truss_half), 0.028, 4, UV_QCVN_GALV_STEEL, M_STEEL)
        if ki < len(span_xs) - 1:
            sn = span_xs[ki + 1]
            # Warren lattice diagonals on front & rear faces
            if ki % 2 == 0:
                add_strut_g(bm, (sx, y_truss_bot, +z_truss_half), (sn, y_truss_top, +z_truss_half), 0.028, 4, UV_QCVN_GALV_STEEL, M_STEEL)
                add_strut_g(bm, (sx, y_truss_top, -z_truss_half), (sn, y_truss_bot, -z_truss_half), 0.028, 4, UV_QCVN_GALV_STEEL, M_STEEL)
            else:
                add_strut_g(bm, (sx, y_truss_top, +z_truss_half), (sn, y_truss_bot, +z_truss_half), 0.028, 4, UV_QCVN_GALV_STEEL, M_STEEL)
                add_strut_g(bm, (sx, y_truss_bot, -z_truss_half), (sn, y_truss_top, -z_truss_half), 0.028, 4, UV_QCVN_GALV_STEEL, M_STEEL)

    # 3. TWO Neutral QCVN 41:2019 Dark-Green Highway Directional Signboards (Y = 6.42..8.56 m, strictly >= 6.42 m!)
    z_board = z_truss_half + 0.14
    board_specs = [
        # (cx, width_m, is_left_board)
        (-3.25, 5.20, True),
        (+3.25, 5.20, False),
    ]
    for (bcx, bw, is_left) in board_specs:
        bh = 2.10
        bcy = 7.47  # bottom = 6.42 m (>= 6.30 m clear!), top = 8.52 m
        # Galvanized riveted aluminum backplate + steel vertical clamp bars
        add_box_g(bm, (bcx, bcy, z_board - 0.04), (bw, bh, 0.06), UV_QCVN_GALV_STEEL, M_STEEL)
        # Clean QCVN highway dark-green reflective enamel front panel
        add_box_g(bm, (bcx, bcy, z_board + 0.015), (bw - 0.06, bh - 0.06, 0.05), (0.0, 0.0, 1.0, 1.0), M_GREEN, skip_back=True)
        # Crisp QCVN white-cream outer border frame strips
        zf_g = z_board + 0.046
        bt = 0.075
        add_box_g(bm, (bcx, bcy + bh * 0.5 - 0.12, zf_g), (bw - 0.24, bt, 0.018), (0.0, 0.0, 1.0, 1.0), M_WHITE, skip_back=True)
        add_box_g(bm, (bcx, bcy - bh * 0.5 + 0.12, zf_g), (bw - 0.24, bt, 0.018), (0.0, 0.0, 1.0, 1.0), M_WHITE, skip_back=True)
        add_box_g(bm, (bcx - bw * 0.5 + 0.12, bcy, zf_g), (bt, bh - 0.24, 0.018), (0.0, 0.0, 1.0, 1.0), M_WHITE, skip_back=True)
        add_box_g(bm, (bcx + bw * 0.5 - 0.12, bcy, zf_g), (bt, bh - 0.24, 0.018), (0.0, 0.0, 1.0, 1.0), M_WHITE, skip_back=True)
        # Horizontal QCVN divider rule
        add_box_g(bm, (bcx, bcy - 0.18, zf_g), (bw - 0.56, 0.055, 0.018), (0.0, 0.0, 1.0, 1.0), M_WHITE, skip_back=True)

        if is_left:
            # Yellow QL.20 highway route shield bar + stylized white directional bars + bold straight-up arrow
            add_box_g(bm, (bcx - 1.42, bcy + 0.54, zf_g), (1.18, 0.42, 0.022), (0.0, 0.0, 1.0, 1.0), M_YELLOW, skip_back=True)
            add_box_g(bm, (bcx + 0.62, bcy + 0.58, zf_g), (2.25, 0.20, 0.018), (0.0, 0.0, 1.0, 1.0), M_WHITE, skip_back=True)
            add_box_g(bm, (bcx + 0.45, bcy + 0.20, zf_g), (1.90, 0.16, 0.018), (0.0, 0.0, 1.0, 1.0), M_WHITE, skip_back=True)
            # Bold QCVN upward arrow shaft + triangular chevron head
            add_box_g(bm, (bcx, bcy - 0.64, zf_g), (0.18, 0.42, 0.018), (0.0, 0.0, 1.0, 1.0), M_WHITE, skip_back=True)
            add_tri_g(bm, (bcx - 0.30, bcy - 0.46, zf_g + 0.012), (bcx + 0.30, bcy - 0.46, zf_g + 0.012), (bcx, bcy - 0.22, zf_g + 0.012), (0.0, 0.0, 1.0, 1.0), M_WHITE)
        else:
            # Right board: QCVN red-ring speed zone disc emblem + white destination bars + straight-up arrow
            add_cyl_g(bm, (bcx - 1.48, bcy + 0.48, zf_g), 0.36, 0.36, 0.022, axis_g="Z", segs=12, mat_idx=M_RED, uv_box=(0.0, 0.0, 1.0, 1.0))
            add_cyl_g(bm, (bcx - 1.48, bcy + 0.48, zf_g + 0.010), 0.25, 0.25, 0.016, axis_g="Z", segs=12, mat_idx=M_WHITE, uv_box=(0.0, 0.0, 1.0, 1.0))
            add_box_g(bm, (bcx + 0.58, bcy + 0.56, zf_g), (2.30, 0.20, 0.018), (0.0, 0.0, 1.0, 1.0), M_WHITE, skip_back=True)
            add_box_g(bm, (bcx + 0.42, bcy + 0.20, zf_g), (1.95, 0.16, 0.018), (0.0, 0.0, 1.0, 1.0), M_WHITE, skip_back=True)
            add_box_g(bm, (bcx, bcy - 0.64, zf_g), (0.18, 0.42, 0.018), (0.0, 0.0, 1.0, 1.0), M_WHITE, skip_back=True)
            add_tri_g(bm, (bcx - 0.30, bcy - 0.46, zf_g + 0.012), (bcx + 0.30, bcy - 0.46, zf_g + 0.012), (bcx, bcy - 0.22, zf_g + 0.012), (0.0, 0.0, 1.0, 1.0), M_WHITE)

    # 4. 4 Galvanized Overhead Sign Lamp Hoods on Gooseneck Brackets (projecting cleanly above signboards)
    for lx in (-4.60, -1.90, +1.90, +4.60):
        add_strut_g(bm, (lx, y_truss_top, z_truss_half), (lx, 8.95, z_truss_half + 0.20), 0.026, 4, UV_QCVN_GALV_STEEL, M_STEEL)
        add_strut_g(bm, (lx, 8.95, z_truss_half + 0.20), (lx, 8.88, z_truss_half + 0.96), 0.026, 4, UV_QCVN_GALV_STEEL, M_STEEL)
        # Floodlight lamp hood housing
        add_box_g(bm, (lx, 8.80, z_truss_half + 1.02), (0.42, 0.16, 0.28), UV_QCVN_GALV_STEEL, M_STEEL)

    obj = bm_to_object("Hero_QL20_KiemTan_QcvnGantry", bm, mats, smooth=False)

    bev = tku.apply_bevel_weighted_normals(obj, width_m=0.018, angle_limit_deg=35.0, min_edge_len_m=0.45, max_edge_count=48)
    ao = tku.bake_vertex_ao_and_dirt(obj, dirt_height_m=0.95, dirt_min=0.56, ao_samples=16, ao_dist_m=1.80, ao_strength=0.38)

    out_path = os.path.join(HEROES_DIR, "hero_ql20_kiemtan_qcvn_gantry.glb")
    res = tku.export_toe3_glb([obj], out_path, tex_uri_map=TEX_URI_MAP_QL20)
    patch_glb_materials(
        out_path,
        {
            "mat_ql20_gantry_galv_steel": {"baseColorFactor": [0.78, 0.80, 0.81, 1.0], "roughnessFactor": 0.56, "metallicFactor": 0.32},
            "mat_ql20_gantry_concrete": {"baseColorFactor": [0.80, 0.79, 0.77, 1.0], "normalScale": 0.35},
            "mat_ql20_qcvn_green": {"baseColorFactor": [0.022, 0.145, 0.068, 1.0], "roughnessFactor": 0.56, "metallicFactor": 0.05},
            "mat_ql20_qcvn_cream_white": {"baseColorFactor": [0.64, 0.65, 0.63, 1.0], "roughnessFactor": 0.58, "metallicFactor": 0.04},
            "mat_ql20_qcvn_route_yellow": {"baseColorFactor": [0.66, 0.49, 0.04, 1.0], "roughnessFactor": 0.54, "metallicFactor": 0.05},
            "mat_ql20_qcvn_speed_red": {"baseColorFactor": [0.48, 0.055, 0.045, 1.0], "roughnessFactor": 0.56, "metallicFactor": 0.05},
        },
    )
    res["bytes"] = os.path.getsize(out_path)
    res["bevel"] = bev
    res["ao"] = ao
    print(f"  [QCVN_GANTRY] bev={bev} | ao={ao}")
    return res


# ===========================================================================
# 7. kit_vn_ql20_fruit_stall_canopy.glb (~550 - 1,100 tris, 8m x 4.8m x 3.4m)
# ===========================================================================
def build_07_kit_vn_ql20_fruit_stall_canopy() -> dict:
    tku.clear_blender_scene()

    m_ql20 = tku.make_external_pbr_mat(
        "mat_ql20_stall_timber_produce",
        albedo_path="vn_ql20_rubber_bark_albedo.jpg",
        normal_path="vn_ql20_rubber_bark_normal.png",
        roughness=0.84,
        metallic=0.0,
        normal_strength=0.36,
    )
    m_sc = tku.make_external_pbr_mat(
        "mat_ql20_stall_canopy_plastics",
        albedo_path="vn_rev63_street_chaos_albedo.jpg",
        normal_path="vn_rev63_street_chaos_normal.png",
        roughness=0.82,
        metallic=0.0,
        normal_strength=0.35,
    )
    m_roof = tku.make_external_pbr_mat(
        "mat_ql20_stall_concrete_frame",
        albedo_path="vn_materials_roof_albedo.jpg",
        normal_path="vn_materials_roof_normal.png",
        orm_path="vn_materials_roof_orm.png",
        roughness=0.86,
        metallic=0.0,
        normal_strength=0.35,
    )
    m_glass = tku.make_reflective_glass_mat(
        "mat_ql20_stall_cooler_glass",
        tint=(0.09, 0.17, 0.22, 1.0),
        roughness=0.09,
        metallic=0.18,
    )
    mats = [m_ql20, m_sc, m_roof, m_glass]
    M_QL20, M_SC, M_ROOF, M_GLASS = 0, 1, 2, 3

    bm = bmesh.new()

    # Exact footprint envelope: W = 8.0m (X: -4.0..+4.0), D = 4.8m (Z: -2.4..+2.4), H = 3.4m (Y: 0..3.4)
    # 1. Ground-seated concrete/packed slab pad (Y=0.00..0.10m)
    add_tiled_wall_box_g(bm, (0.0, 0.05, -0.10), (7.60, 0.10, 4.10), n_bays_x=2, uv_front=UV_ROOF_CONCRETE, mat_idx=M_ROOF, uv_top=UV_ROOF_CONCRETE)

    # 2. 6 Weathered Timber Corner & Mid Support Posts + Overhead Purlins & Knee Braces
    post_xs = (-3.60, 0.00, +3.60)
    for px in post_xs:
        # Rear tall posts (Z = -1.95, Y = 0.10..3.26)
        add_cyl_g(bm, (px, 1.68, -1.95), 0.092, 0.085, 3.16, axis_g="Y", segs=6, mat_idx=M_QL20, uv_box=UV_QL20_TIMBER_POST, cap_bot=False)
        # Front lower posts (Z = +1.45, Y = 0.10..2.60)
        add_cyl_g(bm, (px, 1.35, +1.45), 0.088, 0.082, 2.50, axis_g="Y", segs=6, mat_idx=M_QL20, uv_box=UV_QL20_TIMBER_POST, cap_bot=False)
        # Sloped roof rafter beam
        add_strut_g(bm, (px, 3.28, -2.25), (px, 2.48, +2.35), 0.052, 4, UV_QL20_TIMBER_POST, M_QL20)
    # Front & rear horizontal purlin beams
    add_tiled_wall_box_g(bm, (0.0, 2.56, 1.45), (7.40, 0.14, 0.12), n_bays_x=2, uv_front=UV_QL20_TIMBER_POST, mat_idx=M_QL20, skip_bottom=False)
    add_tiled_wall_box_g(bm, (0.0, 3.22, -1.95), (7.40, 0.14, 0.12), n_bays_x=2, uv_front=UV_QL20_TIMBER_POST, mat_idx=M_QL20, skip_bottom=False)

    # 3. Sloped Corrugated Tin Roof Canopy + Striped Tarp Front Sun-Skirt (Y=3.40 rear -> 2.46 front!)
    add_sloped_roof_z(bm, -4.00, 4.00, 2.58, 1.80, 3.40, -2.40, 0.07, UV_SC_BLUE_TIN, UV_QL20_TIMBER_PLANKS, UV_QL20_TIMBER_POST, M_SC, n_bays_x=2)
    add_sloped_roof_z(bm, -4.00, 4.00, 2.34, 2.40, 2.58, 1.76, 0.04, UV_SC_AWNING_STR, UV_SC_STUCCO_OCHRE, UV_SC_SIGN_TEAL, M_SC, n_bays_x=2)

    # 4. Woven Bamboo Side Screen (-X left wall & rear -Z partial screen) + Neutral Valance Fascia
    add_box_g(bm, (-3.62, 0.10 + 1.25, -0.25), (0.08, 2.50, 3.40), UV_QL20_BAMBOO_WEAVE, M_QL20, skip_bottom=True)
    add_box_g(bm, (-1.10, 0.10 + 1.10, -1.95), (5.00, 2.20, 0.08), UV_QL20_BAMBOO_WEAVE, M_QL20, skip_bottom=True)
    add_tiled_wall_box_g(bm, (0.0, 2.66, 1.82), (6.40, 0.44, 0.07), n_bays_x=2, uv_front=UV_SC_SIGN_TEAL, mat_idx=M_SC, uv_back=UV_QL20_TIMBER_POST, skip_bottom=False)

    # 5. Tiered Roadside Produce Crate Display Counter (X in [-3.35..+1.75], Z in [-0.25..+1.35])
    add_box_g(bm, (-0.80, 0.10 + 0.36, 0.65), (5.10, 0.72, 1.35), UV_QL20_TIMBER_PLANKS, M_QL20, uv_top=UV_QL20_TIMBER_PLANKS, skip_bottom=True)
    add_box_g(bm, (-0.80, 0.98, 0.25), (4.95, 0.32, 0.56), UV_QL20_TIMBER_POST, M_QL20, skip_bottom=True)
    crate_uvs = (UV_QL20_CRATE_RAMBUTAN, UV_QL20_CRATE_DURIAN, UV_QL20_CRATE_BANANA, UV_QL20_CRATE_WDURIAN, UV_QL20_CRATE_GREEN)
    # Front tier: 4 tilted produce crates
    for ci in range(4):
        cx_c = -2.65 + ci * 1.22
        add_angled_fruit_crate_g(bm, cx_c, 0.96, 1.00, 1.04, 0.30, 0.56, tilt_deg=22.0, uv_front_top=crate_uvs[ci % 5], uv_side=UV_QL20_TIMBER_POST, mat_idx=M_QL20)
    # Upper tier: 3 tilted produce crates
    for ci in range(3):
        cx_c = -2.15 + ci * 1.35
        add_angled_fruit_crate_g(bm, cx_c, 1.30, 0.26, 1.15, 0.30, 0.50, tilt_deg=18.0, uv_front_top=crate_uvs[(ci + 2) % 5], uv_side=UV_QL20_TIMBER_POST, mat_idx=M_QL20)
    # 2 stacked reserve fruit crates + 2 round woven produce baskets on ground under front counter
    add_box_g(bm, (-2.60, 0.10 + 0.22, 1.56), (0.68, 0.44, 0.48), UV_QL20_CRATE_BANANA, M_QL20, uv_top=UV_QL20_CRATE_BANANA, skip_bottom=True)
    add_box_g(bm, (-1.80, 0.10 + 0.22, 1.56), (0.68, 0.44, 0.48), UV_QL20_CRATE_RAMBUTAN, M_QL20, uv_top=UV_QL20_CRATE_RAMBUTAN, skip_bottom=True)
    for bx_b, b_uv in ((0.25, UV_QL20_CRATE_DURIAN), (1.10, UV_QL20_CRATE_RAMBUTAN)):
        add_cyl_g(bm, (bx_b, 0.10 + 0.22, 1.58), 0.24, 0.32, 0.44, axis_g="Y", segs=8, mat_idx=M_QL20, uv_box=UV_QL20_BAMBOO_WEAVE, cap_bot=False)
        add_cyl_g(bm, (bx_b, 0.10 + 0.46, 1.58), 0.30, 0.16, 0.14, axis_g="Y", segs=8, mat_idx=M_QL20, uv_box=b_uv, cap_bot=False)
    # 3 hanging yellow banana bunches dangling under the front timber eave purlin
    for hbx in (-2.40, -0.80, +0.80):
        add_strut_g(bm, (hbx, 2.52, 1.48), (hbx, 2.18, 1.48), 0.012, 4, UV_QL20_WIRE_DARK, M_QL20)
        add_cyl_g(bm, (hbx, 2.02, 1.48), 0.13, 0.09, 0.34, axis_g="Y", segs=6, mat_idx=M_QL20, uv_box=UV_QL20_CRATE_BANANA)

    # 6. Upright Glass-Front Beverage Cooler (X = +2.78, Z = -1.15) with true recessed reflective glass door!
    add_box_g(bm, (2.78, 0.10 + 0.94, -1.15), (0.82, 1.88, 0.70), UV_SC_STUCCO_SAGE, M_SC, uv_side=UV_SC_STUCCO_SAGE, uv_top=UV_SC_AC_SIDE, skip_bottom=True)
    # Recessed reflective glass cooler door (+Z front)
    add_box_g(bm, (2.78, 1.24, -0.79), (0.72, 1.32, 0.04), UV_ROOF_DARK_STEEL, M_ROOF, skip_back=True)
    add_quad_g(bm, (2.46, 0.62, -0.768), (3.10, 0.62, -0.768), (3.10, 1.86, -0.768), (2.46, 1.86, -0.768), (0.0, 0.0, 1.0, 1.0), M_GLASS)

    # Small plastic customer table & 2 molded plastic stools on right bay
    add_box_g(bm, (2.72, 0.60, 0.62), (0.58, 0.04, 0.46), UV_SC_PLAST_BLUE, M_SC)
    for lx in (-0.23, 0.23):
        for lz in (-0.18, 0.18):
            add_box_g(bm, (2.72 + lx, 0.35, 0.62 + lz), (0.04, 0.50, 0.04), UV_SC_PLAST_BLUE, M_SC, skip_bottom=True)
    for (sx_st, sz_st) in ((2.22, 0.62), (3.22, 0.62)):
        add_box_g(bm, (sx_st, 0.40, sz_st), (0.28, 0.04, 0.28), UV_SC_PLAST_RED, M_SC)
        add_box_g(bm, (sx_st, 0.25, sz_st), (0.22, 0.30, 0.22), UV_SC_PLAST_RED, M_SC, skip_bottom=True)

    obj = bm_to_object("Kit_VN_QL20_FruitStallCanopy", bm, mats, smooth=False)

    bev = tku.apply_bevel_weighted_normals(obj, width_m=0.018, angle_limit_deg=35.0, min_edge_len_m=0.35, max_edge_count=42)
    ao = tku.bake_vertex_ao_and_dirt(obj, dirt_height_m=0.80, dirt_min=0.58, ao_samples=16, ao_dist_m=1.80, ao_strength=0.40)

    out_path = os.path.join(MODULAR_DIR, "kit_vn_ql20_fruit_stall_canopy.glb")
    res = tku.export_toe3_glb([obj], out_path, tex_uri_map=TEX_URI_MAP_QL20)
    patch_glb_materials(
        out_path,
        {
            "mat_ql20_stall_timber_produce": {"baseColorFactor": [0.82, 0.81, 0.78, 1.0], "roughnessFactor": 0.84, "normalScale": 0.36},
            "mat_ql20_stall_canopy_plastics": {"baseColorFactor": [0.80, 0.79, 0.77, 1.0], "roughnessFactor": 0.82, "normalScale": 0.35},
            "mat_ql20_stall_concrete_frame": {"baseColorFactor": [0.80, 0.79, 0.77, 1.0], "normalScale": 0.35},
            "mat_ql20_stall_cooler_glass": {"baseColorFactor": [0.09, 0.17, 0.22, 1.0], "roughnessFactor": 0.09, "metallicFactor": 0.18},
        },
    )
    res["bytes"] = os.path.getsize(out_path)
    res["bevel"] = bev
    res["ao"] = ao
    print(f"  [FRUIT_STALL] bev={bev} | ao={ao}")
    return res


# ===========================================================================
# CYCLES 1920x1080 QA CONTACT SHEET (7 STAGE-15 GLBs + SAMPLE BASE TRAFFIC AO)
# ===========================================================================
def render_qa_contact_sheet(out_png: str) -> None:
    """Re-import all 7 exported Stage-15 GLBs + traffic_vn_sedan.glb and render a crisp 2x4 1920x1080 Cycles sheet."""
    entries = [
        {"path": os.path.join(FOLIAGE_DIR, "tree_vn_rubber_single.glb"),          "az": -55.0, "el": 11.0, "dist": 1.44, "ground": (0.28, 0.15, 0.09), "is_veh": False},
        {"path": os.path.join(FOLIAGE_DIR, "forest_vn_rubber_row_3t.glb"),        "az": -62.0, "el": 12.0, "dist": 1.44, "ground": (0.28, 0.15, 0.09), "is_veh": False},
        {"path": os.path.join(HEROES_DIR,  "hero_kiem_tan_market_hall.glb"),      "az": -52.0, "el": 14.0, "dist": 1.54, "ground": (0.20, 0.20, 0.19), "is_veh": False},
        {"path": os.path.join(HEROES_DIR,  "hero_ql20_hammock_cafe_stall.glb"),   "az": -48.0, "el": 10.5, "dist": 1.50, "ground": (0.26, 0.17, 0.11), "is_veh": False},
        {"path": os.path.join(HEROES_DIR,  "hero_kiem_tan_fuel_station.glb"),     "az":  54.0, "el": 16.0, "dist": 1.62, "ground": (0.18, 0.19, 0.19), "is_veh": False},
        {"path": os.path.join(HEROES_DIR,  "hero_ql20_kiemtan_qcvn_gantry.glb"),  "az": -64.0, "el": 14.0, "dist": 1.52, "ground": (0.15, 0.15, 0.16), "is_veh": False},
        {"path": os.path.join(MODULAR_DIR, "kit_vn_ql20_fruit_stall_canopy.glb"), "az": -52.0, "el": 15.0, "dist": 1.52, "ground": (0.24, 0.17, 0.12), "is_veh": False},
        {"path": os.path.join(TRAFFIC_DIR, "traffic_vn_sedan.glb"),               "az": 135.0, "el": 12.0, "dist": 1.68, "ground": (0.28, 0.29, 0.30), "is_veh": True},
    ]

    tile_w, tile_h = 480, 540
    cols, rows = 4, 2
    canvas = np.zeros((rows * tile_h, cols * tile_w, 4), dtype=np.float32)

    tmp_dir = tempfile.mkdtemp(prefix="bsvn_s15_qa_")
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
            scene.view_settings.exposure = -0.35 if not ent["is_veh"] else -0.65

            if scene.world is None:
                scene.world = bpy.data.worlds.new("QA_QL20_World")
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
                w_sky.sun_elevation = math.radians(36.0)
                w_sky.sun_rotation = math.radians(-38.0)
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
                if bsdf is None:
                    continue
                if "canopy_mask" in mat.name and bsdf.inputs["Alpha"].is_linked:
                    src_sock = bsdf.inputs["Alpha"].links[0].from_socket
                    for lk in list(bsdf.inputs["Alpha"].links):
                        nt_m.links.remove(lk)
                    gt = nt_m.nodes.new("ShaderNodeMath")
                    gt.operation = "GREATER_THAN"
                    gt.inputs[1].default_value = 0.45
                    nt_m.links.new(src_sock, gt.inputs[0])
                    nt_m.links.new(gt.outputs["Value"], bsdf.inputs["Alpha"])

            # On sample sedan tile, disable real sun shadows so we prove the baked +0 DC under-chassis AO quad grounds it!
            if ent["is_veh"]:
                for mat in bpy.data.materials:
                    if mat.node_tree is None:
                        continue
                    bsdf = next((n for n in mat.node_tree.nodes if n.type == "BSDF_PRINCIPLED"), None)
                    if bsdf and mat.name.startswith("mat_veh_paint"):
                        for lk in list(bsdf.inputs["Base Color"].links):
                            mat.node_tree.links.remove(lk)
                        bsdf.inputs["Base Color"].default_value = (0.16, 0.30, 0.52, 1.0)

            xs, ys, zs = [], [], []
            for o in imp_meshes:
                for v in o.data.vertices:
                    wc = o.matrix_world @ v.co
                    xs.append(wc.x)
                    ys.append(wc.y)
                    zs.append(wc.z)
            cx = 0.5 * (min(xs) + max(xs))
            cy = 0.5 * (min(ys) + max(ys))
            cz = 0.5 * (min(zs) + max(zs))
            span = max(max(xs) - min(xs), max(ys) - min(ys), max(zs) - min(zs))

            bpy.ops.mesh.primitive_plane_add(size=max(60.0, span * 6.0), location=(cx, cy, -0.002))
            floor = bpy.context.active_object
            fmat = bpy.data.materials.new("QA_Floor")
            if fmat.node_tree is None:
                fmat.use_nodes = True
            fbsdf = fmat.node_tree.nodes.get("Principled BSDF")
            gcol = ent["ground"]
            fbsdf.inputs["Base Color"].default_value = (gcol[0], gcol[1], gcol[2], 1.0)
            fbsdf.inputs["Roughness"].default_value = 0.88
            floor.data.materials.append(fmat)

            sun_d = bpy.data.lights.new("QA_Sun", type="SUN")
            sun_d.energy = 3.2
            sun_d.angle = math.radians(1.6)
            sun_d.color = (1.0, 0.96, 0.90)
            if ent["is_veh"]:
                # Disable sun shadow casting on sedan tile to verify the baked +0 DC under-chassis AO quad visually!
                sun_d.use_shadow = False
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
            target = Vector((cx, cy, cz * 0.92))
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
        out_img = bpy.data.images.new("QA_S15_ContactSheet", width=cols * tile_w, height=rows * tile_h, alpha=True)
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
    trees_only = "--trees-only" in sys.argv
    if trees_only:
        print("=== REBUILDING STAGE 15 RUBBER TREES ONLY (QA-V0216-P2-02) ===")
        results = [
            build_01_tree_vn_rubber_single(),
            build_02_forest_vn_rubber_row_3t(),
        ]
    else:
        print("=== BUILDING STAGE 15 (v0.2.16 — seg_03_ql20_langa Km 01) QL.20 KIT (+7 GLBs) ===")
        results = [
            build_01_tree_vn_rubber_single(),
            build_02_forest_vn_rubber_row_3t(),
            build_03_hero_kiem_tan_market_hall(),
            build_04_hero_ql20_hammock_cafe_stall(),
            build_05_hero_kiem_tan_fuel_station(),
            build_06_hero_ql20_kiemtan_qcvn_gantry(),
            build_07_kit_vn_ql20_fruit_stall_canopy(),
        ]
    tku.clear_blender_scene()

    tot_tris = sum(r["tris"] for r in results)
    tot_kb = sum(r["bytes"] for r in results) / 1024.0
    print(f"\n=== STAGE 15 SUMMARY: {len(results)} GLBs | Total Tris={tot_tris:,d} | Disk={tot_kb:.1f} KB ({tot_kb/1024:.2f} MB) ===")
    for r in results:
        ax, ay, az = r["aabb"]["x"], r["aabb"]["y"], r["aabb"]["z"]
        print(
            f"  {os.path.basename(r['path']):38s} | tris={r['tris']:4d} | {r['bytes']/1024:5.1f} KB | "
            f"W={ax[1]-ax[0]:5.2f} H={ay[1]-ay[0]:5.2f} D={az[1]-az[0]:5.2f} | "
            f"X={ax} Y={ay} Z={az} | COLOR_0={r['color_0_luma']}"
        )

    if "--skip-qa-render" not in sys.argv and not trees_only:
        render_qa_contact_sheet(QA_SHEET_PATH)

    return 0


if __name__ == "__main__":
    sys.exit(main())
