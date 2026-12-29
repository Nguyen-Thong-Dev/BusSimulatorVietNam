#!/usr/bin/env python3
"""Stage 17 (v0.2.19 — seg_03_ql20_langa Km 03: Da Ba Chong & TT. Dinh Quan)
Blender 5.3 Asset Kit Builder (+7 GLBs, binds +2 Stage-B 512x512 regional granite PBRs).

Authority: ADR-0008 Rev 6.1-6.5 & ADR-0006 (100% original IP, 0 real brands, 0 political/religious symbols).
Runs headless in Blender 5.3 CLI:
  "C:\\Program Files\\Blender Foundation\\Blender 5.3\\blender.exe" --background --python ^
      tools/blender/world_vn/build_seg03_km03_dabachong_kit.py

Deliverables (7 Stage-17 GLBs, external ../textures/ URIs, Rev 6.2/6.4/6.5 calibrated):
  1. assets/world_vn/heroes/hero_dabachong_three_boulders.glb          (1,800 - 3,400 tris, ~25m x 19m x 37.5m)
  2. assets/world_vn/modular/kit_vn_granite_boulder_cluster.glb        (900 - 1,800 tris, ~24m x 18m x 16.5m)
  3. assets/world_vn/heroes/hero_dabachong_park_gate.glb               (700 - 1,500 tris, ~18m x 3.2m x 4.2m)
  4. assets/world_vn/heroes/hero_dinhquan_repair_garage.glb            (1,600 - 3,200 tris, 20m x 13.5m x 7.5m, clear>=10.6x5.95m)
  5. assets/world_vn/heroes/hero_dinhquan_market_hall.glb              (1,800 - 3,400 tris, 26m x 16m x 8.4m)
  6. assets/world_vn/modular/kit_vn_dinhquan_town_shophouse_row.glb    (1,600 - 3,200 tris, 21.5m x 11.5m x 8.8m)
  7. assets/world_vn/props/prop_vn_granite_roadside_boulder.glb        (450 - 900 tris, ~6.4m x 5.0m x 5.4m, +X chevron / -X mossy)

Plus 1920x1080 Cycles QA studio contact sheet at:
  _staging/world_vn_qa/seg03_km03_dabachong_kit_qa.png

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
PROPS_DIR = os.path.join(tku.WORLD_VN_DIR, "props")
QA_SHEET_PATH = os.path.join(tku.QA_DIR, "seg03_km03_dabachong_kit_qa.png")

os.makedirs(HEROES_DIR, exist_ok=True)
os.makedirs(MODULAR_DIR, exist_ok=True)
os.makedirs(PROPS_DIR, exist_ok=True)
os.makedirs(tku.QA_DIR, exist_ok=True)


# ===========================================================================
# VERIFIED UV REGIONS (Blender UV Space: v=0 bottom, v=1 top)
# ===========================================================================
# 1. Stage-B Granite PBR (full-frame seamless tileable 512x512):
#    vn_dabachong_granite_albedo.jpg + vn_dabachong_granite_normal.png (mean_slope=0.0302 <= 0.08)

# 2. Core TOE3 PBRs (70-80% Kit Reuse — +0 extra VRAM!)
# vn_km04_bridge_river_albedo.jpg (1024x1024) + normal + orm
UV_BR_MOSS_CONC      = (0.015, 0.515, 0.485, 0.985)  # TL: weathered concrete w/ lower moss
UV_BR_CLEAN_CONC     = (0.015, 0.650, 0.485, 0.985)  # TL upper: clean weathered concrete
UV_BR_PLAZA_STONE    = (0.515, 0.515, 0.985, 0.985)  # TR: radial stone plaza paving
UV_BR_TEAL_CORR      = (0.015, 0.265, 0.485, 0.485)  # ML: weathered teal corrugated cladding
UV_BR_DARK_STEEL     = (0.515, 0.265, 0.985, 0.485)  # MR: dark structural riveted steel
UV_BR_OCHRE_CONC     = (0.015, 0.025, 0.485, 0.230)  # BL: warm ochre-cream concrete/plaster
UV_BR_RUST_STEEL     = (0.515, 0.025, 0.985, 0.230)  # BR: safety rust-orange painted steel

# vn_materials_roof_albedo.jpg (1024x1024) + normal + orm
UV_ROOF_PLASTER      = (0.015, 0.515, 0.485, 0.985)  # TL: weathered pale plaster
UV_ROOF_CLAY_TILE    = (0.515, 0.515, 0.985, 0.985)  # TR: authentic VN terracotta clay roof tiles
UV_ROOF_GREEN_CORR   = (0.014, 0.014, 0.236, 0.486)  # BL-left: deep green corrugated metal roof
UV_ROOF_ZINC_CORR    = (0.264, 0.014, 0.486, 0.486)  # BL-right: weathered zinc corrugated roof
UV_ROOF_OLIVE_CONC   = (0.515, 0.265, 0.985, 0.485)  # BR-top: olive-tan weathered concrete
UV_ROOF_DARK_STEEL   = (0.520, 0.020, 0.980, 0.230)  # BR-bot: dark painted structural steel

# vn_rev63_street_chaos_albedo.jpg (1024x1024) + normal (512x512)
UV_SC_RUST_TIN       = (0.012, 0.762, 0.238, 0.988)
UV_SC_BLUE_TIN       = (0.262, 0.762, 0.488, 0.988)
UV_SC_RED_TIN        = (0.512, 0.762, 0.738, 0.988)
UV_SC_AWNING_STR     = (0.762, 0.762, 0.988, 0.988)
UV_SC_SHUTTER        = (0.012, 0.512, 0.238, 0.738)
UV_SC_IRON_GATE      = (0.262, 0.512, 0.488, 0.738)
UV_SC_AC_FAN         = (0.506, 0.516, 0.630, 0.734)
UV_SC_LOUVER         = (0.642, 0.522, 0.736, 0.728)
UV_SC_INOX_TANK      = (0.762, 0.512, 0.988, 0.738)
UV_SC_STUCCO_OCHRE   = (0.012, 0.262, 0.238, 0.488)
UV_SC_STUCCO_SAGE    = (0.262, 0.262, 0.488, 0.488)
UV_SC_STUCCO_TERRA   = (0.512, 0.262, 0.738, 0.488)
UV_SC_TILE_DADO      = (0.762, 0.262, 0.988, 0.488)
UV_SC_SIGN_TEAL      = (0.012, 0.132, 0.238, 0.238)
UV_SC_SIGN_RED       = (0.012, 0.012, 0.238, 0.118)
UV_SC_CLAY_POT       = (0.262, 0.012, 0.365, 0.238)
UV_SC_CONC_GREY      = (0.385, 0.012, 0.488, 0.238)
UV_SC_BLUE_PANEL     = (0.512, 0.012, 0.615, 0.238)
UV_SC_RED_PANEL      = (0.635, 0.012, 0.738, 0.238)
UV_SC_CONE_ORANGE    = (0.762, 0.132, 0.988, 0.238)
UV_SC_BUMPER_YB      = (0.762, 0.012, 0.988, 0.118)

# vn_ql20_rubber_bark_albedo.jpg (512x512) + normal (512x512) — reuse produce crates & timber!
UV_QL20_TIMBER_PLANK = (0.52, 0.27, 0.98, 0.485)
UV_QL20_CRATES_LEFT  = (0.01, 0.015, 0.50, 0.238)
UV_QL20_CRATES_RIGHT = (0.50, 0.015, 0.99, 0.238)

TEX_URI_MAP_S17 = {
    "vn_dabachong_granite_albedo.jpg":    "../textures/vn_dabachong_granite_albedo.jpg",
    "vn_dabachong_granite_normal.png":    "../textures/vn_dabachong_granite_normal.png",
    "vn_km04_bridge_river_albedo.jpg":    "../textures/vn_km04_bridge_river_albedo.jpg",
    "vn_km04_bridge_river_normal.png":    "../textures/vn_km04_bridge_river_normal.png",
    "vn_km04_bridge_river_orm.png":       "../textures/vn_km04_bridge_river_orm.png",
    "vn_materials_roof_albedo.jpg":       "../textures/vn_materials_roof_albedo.jpg",
    "vn_materials_roof_normal.png":       "../textures/vn_materials_roof_normal.png",
    "vn_materials_roof_orm.png":          "../textures/vn_materials_roof_orm.png",
    "vn_rev63_street_chaos_albedo.jpg":   "../textures/vn_rev63_street_chaos_albedo.jpg",
    "vn_rev63_street_chaos_normal.png":   "../textures/vn_rev63_street_chaos_normal.png",
    "vn_ql20_rubber_bark_albedo.jpg":     "../textures/vn_ql20_rubber_bark_albedo.jpg",
    "vn_ql20_rubber_bark_normal.png":     "../textures/vn_ql20_rubber_bark_normal.png",
}


# ===========================================================================
# SHARED BMESH, MATERIAL, SCULPTED GRANITE & GLB CALIBRATION HELPERS
# ===========================================================================

def make_untextured_mat(name: str, rgb_lin, roughness: float = 0.78, metallic: float = 0.0, allow_glossy: bool = False):
    """Create an ADR-0008 Rev 6.2 compliant untextured PBR material (max linear <= 0.68)."""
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


def add_sloped_roof_x(bm, x_left, x_right, y_left, y_right, z0, z1, thick, uv_top, uv_bot, uv_edge, mat_idx: int = 0, n_bays_z: int = 1):
    """Watertight sloped corrugated roof panel pitching along X (subdivided along Z for crisp UVs)."""
    t = float(thick)
    nb = max(1, int(n_bays_z))
    bz = (z1 - z0) / float(nb)
    for bi in range(nb):
        bz0 = z0 + bi * bz
        bz1 = bz0 + bz
        # Top face (+Y normal): (x_left, bz1) -> (x_right, bz1) -> (x_right, bz0) -> (x_left, bz0)
        add_quad_g(bm, (x_left, y_left, bz1), (x_right, y_right, bz1), (x_right, y_right, bz0), (x_left, y_left, bz0), uv_top, mat_idx)
        # Underside face (-Y normal)
        add_quad_g(bm, (x_left, y_left - t, bz0), (x_right, y_right - t, bz0), (x_right, y_right - t, bz1), (x_left, y_left - t, bz1), uv_bot, mat_idx)
        # Left edge (-X normal) & Right edge (+X normal)
        add_quad_g(bm, (x_left, y_left - t, bz0), (x_left, y_left - t, bz1), (x_left, y_left, bz1), (x_left, y_left, bz0), uv_edge, mat_idx)
        add_quad_g(bm, (x_right, y_right - t, bz1), (x_right, y_right - t, bz0), (x_right, y_right, bz0), (x_right, y_right, bz1), uv_edge, mat_idx)
    # Front (+Z) & Back (-Z) gable eaves fascia edges
    add_quad_g(bm, (x_left, y_left - t, z1), (x_right, y_right - t, z1), (x_right, y_right, z1), (x_left, y_left, z1), uv_edge, mat_idx)
    add_quad_g(bm, (x_right, y_right - t, z0), (x_left, y_left - t, z0), (x_left, y_left, z0), (x_right, y_right, z0), uv_edge, mat_idx)


def add_hipped_cap_g(bm, cx: float, cz: float, y_eave: float, y_peak: float, w: float, d: float, uv_tile, mat_idx: int = 0):
    """Add a crisp Vietnamese 4-slope miniature clay-tile pyramid pillar cap."""
    hw, hd = w * 0.5, d * 0.5
    p_fl = (cx - hw, y_eave, cz + hd)
    p_fr = (cx + hw, y_eave, cz + hd)
    p_br = (cx + hw, y_eave, cz - hd)
    p_bl = (cx - hw, y_eave, cz - hd)
    p_top = (cx, y_peak, cz)
    add_tri_g(bm, p_fl, p_fr, p_top, uv_tile, mat_idx)
    add_tri_g(bm, p_fr, p_br, p_top, uv_tile, mat_idx)
    add_tri_g(bm, p_br, p_bl, p_top, uv_tile, mat_idx)
    add_tri_g(bm, p_bl, p_fl, p_top, uv_tile, mat_idx)
    add_quad_g(bm, p_bl, p_br, p_fr, p_fl, uv_tile, mat_idx)


def build_recessed_window_cutout_s17(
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
    sill_overhang_m: float = 0.10,
    add_lintel_hood: bool = True,
):
    """Build a 100% outward-wound 3D recessed window cutout (14-16 cm depth) for Forward Mobile backface culling.

    Fixes left/right jamb winding so ALL 4 opening jambs face strictly INTO the window recess, glass pane faces
    strictly OUTWARD (+n_ax), and all frame/mullion/sill/lintel boxes have 100% outward CCW normals.
    """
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
        # All 5 exposed faces verified outward: Front(+n), Right(+u), Left(-u), Top(+v), Bottom(-v)
        add_quad_g(bm, _pt(u0, v0, n1), _pt(u1, v0, n1), _pt(u1, v1, n1), _pt(u0, v1, n1), uv_box, midx)
        add_quad_g(bm, _pt(u1, v0, n1), _pt(u1, v0, n0), _pt(u1, v1, n0), _pt(u1, v1, n1), uv_box, midx)
        add_quad_g(bm, _pt(u0, v0, n0), _pt(u0, v0, n1), _pt(u0, v1, n1), _pt(u0, v1, n0), uv_box, midx)
        add_quad_g(bm, _pt(u0, v1, n1), _pt(u1, v1, n1), _pt(u1, v1, n0), _pt(u0, v1, n0), uv_box, midx)
        add_quad_g(bm, _pt(u0, v0, n0), _pt(u1, v0, n0), _pt(u1, v0, n1), _pt(u0, v0, n1), uv_box, midx)

    # 1. Four Recessed Jambs strictly facing INTO the opening (visible from outside under backface culling!):
    # Left jamb at u=-hw: normal = (-n) x (+v) = +u (INTO opening!)
    add_quad_g(bm, _pt(-hw, -hh, 0.0), _pt(-hw, -hh, -d), _pt(-hw, hh, -d), _pt(-hw, hh, 0.0), uv_jamb, mat_wall_idx)
    # Right jamb at u=+hw: normal = (+n) x (+v) = -u (INTO opening!)
    add_quad_g(bm, _pt(hw, -hh, -d), _pt(hw, -hh, 0.0), _pt(hw, hh, 0.0), _pt(hw, hh, -d), uv_jamb, mat_wall_idx)
    # Bottom recess sill at v=-hh: normal = (+u) x (-n) = +v (UP into opening!)
    add_quad_g(bm, _pt(-hw, -hh, 0.0), _pt(hw, -hh, 0.0), _pt(hw, -hh, -d), _pt(-hw, -hh, -d), uv_jamb, mat_wall_idx)
    # Top recess soffit at v=+hh: normal = (+u) x (+n) = -v (DOWN into opening!)
    add_quad_g(bm, _pt(-hw, hh, -d), _pt(hw, hh, -d), _pt(hw, hh, 0.0), _pt(-hw, hh, 0.0), uv_jamb, mat_wall_idx)

    # 2. Recessed Sky-Reflective Glass Pane at n=-d: normal = (+u) x (+v) = +n (OUTWARD!)
    add_quad_g(bm, _pt(-hw, -hh, -d), _pt(hw, -hh, -d), _pt(hw, hh, -d), _pt(-hw, hh, -d), (0.0, 0.0, 1.0, 1.0), mat_glass_idx)

    # 3. Raised Aluminum/Steel Perimeter Frame & Vertical Mullions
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

    # 4. Projecting Stone/Concrete Sill & Optional Rain-Drip Lintel Hood
    sh = 0.075
    so = float(sill_overhang_m)
    _lbox(-hw - 0.09, hw + 0.09, -hh - sh, -hh, -0.02, so, uv_sill, mat_wall_idx)
    if add_lintel_hood:
        _lbox(-hw - 0.09, hw + 0.09, hh, hh + sh, -0.02, so, uv_sill, mat_wall_idx)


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
    """Emit a subdivided outward wall face with TRUE 3D punched rectangular cutouts + recessed glass windows.

    Eliminates solid-wall occlusion over recessed windows so every window exposes crisp 15-16 cm physical
    jambs, dark sky-reflective glass (roughness <= 0.12), and raised aluminum mullions.
    origin_bl_g: bottom-left corner of the wall when viewing the wall from OUTSIDE.
    openings: list of dicts {u_c, v_c, w, h, depth, mullions, sill_overhang, lintel}.
    """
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

    # Subdivide any wide wall span > max_tile_w so UVs stay crisp (anti-stretch >= 7m rule!)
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
            in_hole = any((r[0] < um < r[1] and r[2] < vm < r[3]) for r in rects)
            if in_hole:
                continue
            p0 = orig + u_ax * ua + v_ax * va
            p1 = orig + u_ax * ub + v_ax * va
            p2 = orig + u_ax * ub + v_ax * vb
            p3 = orig + u_ax * ua + v_ax * vb
            # Map sub-cell cleanly inside uv_wall without exceeding the atlas tile bounds!
            fa = (ua % tile_w) / tile_w
            fb = min(1.0, fa + (ub - ua) / tile_w)
            su0 = tu0 + (tu1 - tu0) * fa
            su1 = tu0 + (tu1 - tu0) * fb
            sv0 = tv0 + (tv1 - tv0) * (va * inv_h)
            sv1 = tv0 + (tv1 - tv0) * (vb * inv_h)
            add_quad_g(bm, (p0.x, p0.y, p0.z), (p1.x, p1.y, p1.z), (p2.x, p2.y, p2.z), (p3.x, p3.y, p3.z), (su0, sv0, su1, sv1), mat_wall_idx)

    for op in openings:
        c_pt = orig + u_ax * float(op["u_c"]) + v_ax * float(op["v_c"])
        build_recessed_window_cutout_s17(
            bm,
            center_g=(c_pt.x, c_pt.y, c_pt.z),
            width_m=float(op["w"]),
            height_m=float(op["h"]),
            depth_m=float(op.get("depth", 0.16)),
            facing=facing,
            mat_wall_idx=mat_jamb_idx,
            mat_frame_idx=mat_frame_idx,
            mat_glass_idx=mat_glass_idx,
            uv_jamb=uv_jamb,
            uv_frame=uv_frame,
            uv_sill=uv_sill,
            mullions=int(op.get("mullions", 1)),
            sill_overhang_m=float(op.get("sill_overhang", 0.10)),
            add_lintel_hood=bool(op.get("lintel", True)),
        )


# ===========================================================================
# ORGANIC GRANODIORITE BOULDER SCULPTING ENGINE (QUAD-SPHERE + CLEAVAGE + VERTICAL RAIN UVs)
# ===========================================================================

def _cube_to_sphere(cx: float, cy: float, cz: float):
    """Equal-area spherified cube mapping -> zero polar pinching & uniform organic quads!"""
    x2, y2, z2 = cx * cx, cy * cy, cz * cz
    sx = cx * math.sqrt(max(0.0, 1.0 - y2 * 0.5 - z2 * 0.5 + (y2 * z2) / 3.0))
    sy = cy * math.sqrt(max(0.0, 1.0 - z2 * 0.5 - x2 * 0.5 + (z2 * x2) / 3.0))
    sz = cz * math.sqrt(max(0.0, 1.0 - x2 * 0.5 - y2 * 0.5 + (x2 * y2) / 3.0))
    ln = math.sqrt(sx * sx + sy * sy + sz * sz)
    if ln < 1e-8:
        return (0.0, 1.0, 0.0)
    return (sx / ln, sy / ln, sz / ln)


def _granite_lobe_field(nx: float, ny: float, nz: float, seed: float = 0.0) -> float:
    """Deterministic multi-octave 3D plutonic granodiorite lobe & boulder asymmetry field in [-1..+1]."""
    s = float(seed) * 1.91
    v1 = (
        0.50 * math.sin(1.70 * nx + 0.85 * ny - 1.05 * nz + s)
        + 0.34 * math.cos(-1.10 * nx + 1.55 * ny + 1.25 * nz + s * 1.37)
        + 0.28 * math.sin(0.95 * nx - 1.35 * ny + 1.65 * nz - s * 0.83)
    )
    v2 = (
        0.36 * math.sin(3.25 * nx + 1.90 * ny + 2.35 * nz + s * 2.13)
        + 0.26 * math.cos(2.55 * nx - 2.95 * ny + 1.60 * nz - s * 1.61)
    )
    v3 = 0.16 * math.sin(5.40 * nx - 4.20 * ny + 4.80 * nz + s * 3.17)
    return 0.54 * v1 + 0.32 * v2 + 0.14 * v3


def _granite_cleavage_delta(nx: float, ny: float, nz: float, planes) -> float:
    """Exfoliation flattening planes & diagonal granite fracture clefts."""
    delta = 0.0
    if not planes:
        return 0.0
    for (px, py, pz, off, strength, mode) in planes:
        pln = math.sqrt(px * px + py * py + pz * pz)
        if pln < 1e-6:
            continue
        d = (nx * px + ny * py + nz * pz) / pln
        if mode == "flatten":
            if d > off:
                delta -= strength * ((d - off) ** 1.15)
        elif mode == "crease":
            dist = abs(d - off)
            if dist < 0.18:
                t = 1.0 - dist / 0.18
                delta -= strength * (t * t * (3.0 - 2.0 * t))
        elif mode == "bulge":
            if d > off:
                delta += strength * ((d - off) ** 1.20)
    return delta


def make_boulder_evaluator(
    center_g,
    radii_g,
    seed: float = 0.0,
    noise_amp: float = 0.11,
    cleavage_planes=None,
    profile_fn=None,
    tilt_x_deg: float = 0.0,
    tilt_z_deg: float = 0.0,
    yaw_deg: float = 0.0,
    y_floor_clamp: float = None,
):
    """Return deterministic callable eval_pt(nx, ny, nz) -> (gx, gy, gz) in Godot metric space."""
    cx, cy, cz = [float(v) for v in center_g]
    rx, ry, rz = [float(v) for v in radii_g]
    ax = math.radians(float(tilt_x_deg))
    az = math.radians(float(tilt_z_deg))
    ay = math.radians(float(yaw_deg))
    cax, sax = math.cos(ax), math.sin(ax)
    caz, saz = math.cos(az), math.sin(az)
    cay, say = math.cos(ay), math.sin(ay)

    def _eval(nx: float, ny: float, nz: float):
        # Optional custom vertical silhouette profile (sx, sy, sz, ox, oz)
        sx, sy, sz, ox, oz = 1.0, 1.0, 1.0, 0.0, 0.0
        if profile_fn is not None:
            sx, sy, sz, ox, oz = profile_fn(ny)
        disp = 1.0 + noise_amp * _granite_lobe_field(nx, ny, nz, seed=seed)
        disp += _granite_cleavage_delta(nx, ny, nz, cleavage_planes)
        disp = max(0.58, min(1.38, disp))

        lx = nx * rx * sx * disp + ox
        ly = ny * ry * sy * disp
        lz = nz * rz * sz * disp + oz

        # Apply subtle rock tilt (Z roll, then X pitch, then Y yaw)
        x1 = lx * caz - ly * saz
        y1 = lx * saz + ly * caz
        z1 = lz
        y2 = y1 * cax - z1 * sax
        z2 = y1 * sax + z1 * cax
        x2 = x1
        x3 = x2 * cay + z2 * say
        z3 = -x2 * say + z2 * cay
        y3 = y2

        gx = cx + x3
        gy = cy + y3
        gz = cz + z3
        if y_floor_clamp is not None and gy < y_floor_clamp:
            gy = float(y_floor_clamp)
        return (gx, gy, gz)

    return _eval


def add_sculpted_granite_boulder(
    bm,
    eval_pt,
    subdiv: int = 6,
    mat_idx: int = 0,
    uv_tile_m: float = 5.5,
    uv_offset=(0.0, 0.0),
):
    """Add a seamless watertight Quad-Sphere sculpted granite boulder (12 * subdiv^2 tris).

    Vertical V aligns cleanly with world Godot Y so monsoon rain streaks in vn_dabachong_granite_albedo.jpg
    flow authentically downward on all 4 vertical sides with zero UV stretching or polar pinching!
    """
    n = max(2, int(subdiv))
    inv_tile = 1.0 / max(0.5, float(uv_tile_m))
    uo, vo = float(uv_offset[0]), float(uv_offset[1])
    uv_layer = bm.loops.layers.uv.verify()

    # 6 cube faces defined so grid (i in 0..n, j in 0..n) produces CCW outward triangles in Godot space!
    # Check: right-handed Godot (X Right, Y Up, Z Front):
    # (u_axis x v_axis) == outward normal!
    face_specs = [
        ("PX", lambda a, b: ( 1.0, b, -a)),  # +X: u=-Z, v=+Y -> (-Z)x(+Y) = (+X)
        ("NX", lambda a, b: (-1.0, b,  a)),  # -X: u=+Z, v=+Y -> (+Z)x(+Y) = (-X)
        ("PZ", lambda a, b: ( a,   b,  1.0)),# +Z: u=+X, v=+Y -> (+X)x(+Y) = (+Z)
        ("NZ", lambda a, b: (-a,   b, -1.0)),# -Z: u=-X, v=+Y -> (-X)x(+Y) = (-Z)
        ("PY", lambda a, b: ( a,  1.0, -b)), # +Y: u=+X, v=-Z -> (+X)x(-Z) = (+Y)
        ("NY", lambda a, b: ( a, -1.0,  b)), # -Y: u=+X, v=+Z -> (+X)x(+Z) = (-Y)
    ]

    # Share vertices across cube face boundaries via quantized cube-space key for watertight manifold smooth normals!
    vert_cache = {}

    def _get_vert(ckey, gx, gy, gz):
        v = vert_cache.get(ckey)
        if v is None:
            v = bm.verts.new(tku.g2b(gx, gy, gz))
            vert_cache[ckey] = v
        return v

    for fname, c_fn in face_specs:
        grid_v = []
        grid_g = []
        for j in range(n + 1):
            b = -1.0 + 2.0 * (j / float(n))
            row_v = []
            row_g = []
            for i in range(n + 1):
                a = -1.0 + 2.0 * (i / float(n))
                cx_u, cy_u, cz_u = c_fn(a, b)
                ckey = (round(cx_u * 1000), round(cy_u * 1000), round(cz_u * 1000))
                nx, ny, nz = _cube_to_sphere(cx_u, cy_u, cz_u)
                gx, gy, gz = eval_pt(nx, ny, nz)
                row_v.append(_get_vert(ckey, gx, gy, gz))
                row_g.append((gx, gy, gz))
            grid_v.append(row_v)
            grid_g.append(row_g)

        for j in range(n):
            for i in range(n):
                v00 = grid_v[j][i]
                v10 = grid_v[j][i + 1]
                v11 = grid_v[j + 1][i + 1]
                v01 = grid_v[j + 1][i]
                p00 = grid_g[j][i]
                p10 = grid_g[j][i + 1]
                p11 = grid_g[j + 1][i + 1]
                p01 = grid_g[j + 1][i]
                try:
                    f = bm.faces.new((v00, v10, v11, v01))
                except ValueError:
                    continue
                f.material_index = mat_idx
                for lp, (gx, gy, gz) in zip(f.loops, (p00, p10, p11, p01)):
                    if fname in ("PX", "NX"):
                        u = gz * inv_tile + uo
                        v = gy * inv_tile + vo
                    elif fname in ("PZ", "NZ"):
                        u = gx * inv_tile + uo
                        v = gy * inv_tile + vo
                    else:
                        u = gx * inv_tile + uo
                        v = gz * inv_tile + vo
                    lp[uv_layer].uv = (u, v)


def apply_smooth_rock_normals(obj, smooth_angle_deg: float = 68.0, only_materials=None) -> None:
    """Compute smooth area-weighted split normals on sculpted rock meshes (Blender 5.3 native)."""
    mesh = obj.data
    n_polys = len(mesh.polygons)
    if n_polys == 0:
        return
    mat_filter = set(only_materials) if only_materials is not None else None
    mat_names = [m.name if m is not None else "" for m in mesh.materials]

    for p in mesh.polygons:
        mn = mat_names[p.material_index] if p.material_index < len(mat_names) else ""
        if mat_filter is None or mn in mat_filter:
            p.use_smooth = True
    mesh.update()

    v_polys = [[] for _ in range(len(mesh.vertices))]
    p_norms, p_weights, p_mats = [], [], []
    for p in mesh.polygons:
        pn = p.normal.copy()
        pn = pn.normalized() if pn.length > 1e-6 else Vector((0.0, 0.0, 1.0))
        p_norms.append(pn)
        p_weights.append(max(1e-6, float(p.area)))
        p_mats.append(p.material_index)
        for vi in p.vertices:
            v_polys[vi].append(p.index)

    cos_lim = math.cos(math.radians(float(smooth_angle_deg)))
    loop_normals = [(0.0, 0.0, 1.0)] * len(mesh.loops)
    for p in mesh.polygons:
        pn = p_norms[p.index]
        pm = p_mats[p.index]
        mn = mat_names[pm] if pm < len(mat_names) else ""
        is_target = (mat_filter is None) or (mn in mat_filter)
        for li in p.loop_indices:
            if not is_target:
                loop_normals[li] = (pn.x, pn.y, pn.z)
                continue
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
# 1. hero_dabachong_three_boulders.glb (1,800 - 3,400 tris, ~25m x 19m x 37.5m, ground_y (-2.2, 0.05))
#    Authentic 3-tier stacked Dong Nai granodiorite silhouette matching Mapillary s04_fwd.png!
# ===========================================================================
def build_01_hero_dabachong_three_boulders() -> dict:
    tku.clear_blender_scene()

    m_granite = tku.make_external_pbr_mat(
        "mat_dabachong_granite",
        albedo_path="vn_dabachong_granite_albedo.jpg",
        normal_path="vn_dabachong_granite_normal.png",
        roughness=0.88,
        metallic=0.0,
        normal_strength=0.56,
    )
    mats = [m_granite]

    bm = bmesh.new()

    # 1. Broad Domed Lower Pedestal Boulder (~21.0m W x 16.0m D x 14.5m H, skirt descending to Y=-1.80m!)
    def _pedestal_profile(ny: float):
        # Broad stable skirt below Y=2m, gentle domed crown rising to Y=14.6m
        if ny < -0.15:
            flare = 1.0 + 0.16 * min(1.0, (-0.15 - ny) / 0.85)
        else:
            flare = 1.0 - 0.18 * (max(0.0, ny) ** 1.6)
        return (flare, 1.0, flare * 0.98, 0.0, 0.0)

    ev_ped = make_boulder_evaluator(
        center_g=(0.0, 5.40, 0.0),
        radii_g=(10.20, 8.95, 7.80),
        seed=1.15,
        noise_amp=0.095,
        cleavage_planes=[
            ( 0.65,  0.55,  0.40, 0.58, 0.16, "flatten"),
            (-0.55,  0.60, -0.35, 0.55, 0.14, "flatten"),
            ( 0.20,  0.90,  0.30, 0.42, 0.09, "crease"),
        ],
        profile_fn=_pedestal_profile,
        tilt_z_deg=-4.0,
        y_floor_clamp=-1.80,
    )
    add_sculpted_granite_boulder(bm, ev_ped, subdiv=8, mat_idx=0, uv_tile_m=6.2, uv_offset=(0.0, 0.0))

    # 2. Iconic Monumental Broad Egg / Pear-Shaped Tilted Central Granodiorite Monolith (Y = 13.0 .. 31.2 m!)
    # Matches s04_fwd.png: broad muscular granite body (~12.8m W x 11.4m D), sturdy pinched waist seat, tilted toward QL.20!
    def _egg_profile(ny: float):
        # ny in [-1..+1]: sturdy contact seat at bottom (-1 -> 0.72), massive rounded shoulders at +0.15 (1.06), broad crown (+1 -> 0.84)
        if ny < 0.0:
            t = 1.0 + ny
            s = 0.70 + 0.34 * (t ** 0.58)
            ox = -0.35 * (1.0 - t)
        else:
            s = 1.04 + 0.05 * math.sin(ny * math.pi) - 0.18 * (ny ** 2.0)
            ox = +0.55 * ny
        return (s, 1.0, s * 0.94, ox, -0.18 * ny)

    ev_mid = make_boulder_evaluator(
        center_g=(0.45, 20.85, -0.15),
        radii_g=(6.90, 9.35, 6.05),
        seed=4.72,
        noise_amp=0.092,
        cleavage_planes=[
            ( 0.72,  0.42,  0.54, 0.58, 0.16, "flatten"),  # Iconic front-right sunlit granite slab face in s04_fwd.png
            (-0.68,  0.22,  0.56, 0.52, 0.14, "flatten"),
            ( 0.35, -0.58,  0.65, 0.12, 0.12, "crease"),   # Diagonal exfoliation cleft across mid boulder!
            ( 0.12,  0.88, -0.32, 0.48, 0.10, "crease"),
        ],
        profile_fn=_egg_profile,
        tilt_z_deg=-6.5,
        tilt_x_deg=2.5,
    )
    add_sculpted_granite_boulder(bm, ev_mid, subdiv=8, mat_idx=0, uv_tile_m=6.0, uv_offset=(0.31, 0.14))

    # 3. Perched Broad Rounded Granite Top Cap Boulder (Y = 27.6 .. 36.4 m, ~9.8m W x 8.6m D!)
    # Matches s04_fwd.png: wide sturdy loaf-shaped cap rock nestled snugly onto the central monolith w/ crisp shadow cleft!
    def _cap_profile(ny: float):
        if ny < -0.20:
            s = 0.94 + 0.08 * ((ny + 1.0) / 0.80)
        else:
            s = 1.02 - 0.18 * (max(0.0, ny) ** 1.75)
        return (s, 1.0, s * 0.92, -0.12 * ny, 0.0)

    ev_top = make_boulder_evaluator(
        center_g=(0.45, 31.85, 0.05),
        radii_g=(5.10, 4.45, 4.45),
        seed=8.33,
        noise_amp=0.088,
        cleavage_planes=[
            ( 0.55,  0.62,  0.42, 0.54, 0.17, "flatten"),
            (-0.42,  0.72, -0.35, 0.55, 0.14, "flatten"),
            ( 0.08, -0.90,  0.25, 0.42, 0.16, "flatten"),  # Broad snug seated base hugging mid monolith!
        ],
        profile_fn=_cap_profile,
        tilt_z_deg=5.0,
        tilt_x_deg=-2.5,
    )
    add_sculpted_granite_boulder(bm, ev_top, subdiv=6, mat_idx=0, uv_tile_m=5.6, uv_offset=(0.64, 0.42))

    # 4. Three Flanking Lower Granite Base Rocks Hugging the Pedestal Foot (Y = -1.80 m skirt!)
    # Left park-side massive shoulder boulder (clearly visible left of main monolith in s04_fwd.png!)
    ev_flank_l = make_boulder_evaluator(
        center_g=(-8.65, 4.70, 1.30),
        radii_g=(5.10, 6.75, 4.70),
        seed=12.4,
        noise_amp=0.105,
        cleavage_planes=[
            (-0.65, 0.55, 0.35, 0.52, 0.16, "flatten"),
            ( 0.25, 0.70, 0.55, 0.38, 0.09, "crease"),
        ],
        tilt_z_deg=10.0,
        y_floor_clamp=-1.80,
    )
    add_sculpted_granite_boulder(bm, ev_flank_l, subdiv=5, mat_idx=0, uv_tile_m=5.8, uv_offset=(0.17, 0.0))

    # Rear-right base rock anchoring the highway-facing NE skirt
    ev_flank_r = make_boulder_evaluator(
        center_g=(8.10, 3.10, -3.55),
        radii_g=(4.45, 5.25, 4.25),
        seed=16.8,
        noise_amp=0.11,
        cleavage_planes=[
            (0.70, 0.50, -0.35, 0.50, 0.16, "flatten"),
            (0.20, 0.75,  0.40, 0.30, 0.10, "crease"),
        ],
        tilt_z_deg=-12.0,
        y_floor_clamp=-1.80,
    )
    add_sculpted_granite_boulder(bm, ev_flank_r, subdiv=5, mat_idx=0, uv_tile_m=5.6, uv_offset=(0.52, 0.22))

    # Front-left low granite outcrop grounding the approach view
    ev_flank_f = make_boulder_evaluator(
        center_g=(-5.10, 1.50, 6.40),
        radii_g=(3.55, 3.55, 3.00),
        seed=21.2,
        noise_amp=0.11,
        cleavage_planes=[
            (0.35, 0.70, 0.55, 0.50, 0.15, "flatten"),
        ],
        tilt_x_deg=8.0,
        y_floor_clamp=-1.80,
    )
    add_sculpted_granite_boulder(bm, ev_flank_f, subdiv=4, mat_idx=0, uv_tile_m=5.0, uv_offset=(0.79, 0.05))

    bm.normal_update()
    obj = bm_to_object("Hero_DaBaChong_ThreeBoulders", bm, mats, smooth=True)
    apply_smooth_rock_normals(obj, smooth_angle_deg=68.0)

    # Strong BVH crevice AO (darkens the pinched contact necks between the 3 stacked rocks!) + red-soil foot grime!
    ao = tku.bake_vertex_ao_and_dirt(
        obj,
        dirt_height_m=3.20,
        dirt_min=0.52,
        ao_samples=20,
        ao_dist_m=5.00,
        ao_strength=0.55,
        ground_dirt_tint=(0.88, 0.83, 0.72),
    )

    out_path = os.path.join(HEROES_DIR, "hero_dabachong_three_boulders.glb")
    res = tku.export_toe3_glb([obj], out_path, tex_uri_map=TEX_URI_MAP_S17)
    patch_glb_materials(
        out_path,
        {
            "mat_dabachong_granite": {
                "baseColorFactor": [0.64, 0.60, 0.54, 1.0],
                "roughnessFactor": 0.89,
                "metallicFactor": 0.0,
                "normalScale": 0.56,
            },
        },
    )
    res["bytes"] = os.path.getsize(out_path)
    res["ao"] = ao
    print(f"  [THREE_BOULDERS] ao={ao}")
    return res


# ===========================================================================
# 2. kit_vn_granite_boulder_cluster.glb (900 - 1,800 tris, ~24m x 18m x 16.5m, ground_y (-2.2, 0.05))
#    Hon Dia / Nui Da Voi dramatic multi-boulder granite ridge formation (reusable on seg_04-05!)
# ===========================================================================
def build_02_kit_vn_granite_boulder_cluster() -> dict:
    tku.clear_blender_scene()

    m_granite = tku.make_external_pbr_mat(
        "mat_granite_cluster",
        albedo_path="vn_dabachong_granite_albedo.jpg",
        normal_path="vn_dabachong_granite_normal.png",
        roughness=0.89,
        metallic=0.0,
        normal_strength=0.56,
    )
    mats = [m_granite]
    bm = bmesh.new()

    # 1. Broad Interlocking Lower Granite Ridge Plinth (Y = -2.0 .. +9.2 m)
    ev_base = make_boulder_evaluator(
        center_g=(-0.60, 3.20, 0.20),
        radii_g=(9.20, 5.90, 6.80),
        seed=31.4,
        noise_amp=0.11,
        cleavage_planes=[
            ( 0.50, 0.70,  0.40, 0.52, 0.16, "flatten"),
            (-0.45, 0.65, -0.40, 0.50, 0.15, "flatten"),
            ( 0.15, 0.85,  0.25, 0.30, 0.09, "crease"),
        ],
        tilt_z_deg=4.0,
        y_floor_clamp=-2.00,
    )
    add_sculpted_granite_boulder(bm, ev_base, subdiv=6, mat_idx=0, uv_tile_m=6.0, uv_offset=(0.0, 0.0))

    # 2. Iconic "Hon Dia" Overhanging Flat-Disk Granite Cap Boulder (X=-3.6, Y=8.2..14.4 m)
    def _disk_profile(ny: float):
        # Flattened oblate granite slab disk wider near equator, slightly convex dome top & flat seated bottom
        w_s = 1.0 + 0.14 * (1.0 - ny * ny)
        return (w_s, 1.0, w_s * 0.94, 0.0, 0.0)

    ev_disk = make_boulder_evaluator(
        center_g=(-3.65, 11.15, 0.55),
        radii_g=(5.65, 3.15, 4.70),
        seed=35.9,
        noise_amp=0.09,
        cleavage_planes=[
            (0.10,  0.96, 0.15, 0.58, 0.22, "flatten"),  # Flat weathered table-top disk face!
            (0.05, -0.96, 0.10, 0.55, 0.18, "flatten"),
            (0.75,  0.20, 0.55, 0.50, 0.12, "crease"),
        ],
        profile_fn=_disk_profile,
        tilt_z_deg=9.5,
        tilt_x_deg=-4.5,
    )
    add_sculpted_granite_boulder(bm, ev_disk, subdiv=6, mat_idx=0, uv_tile_m=5.5, uv_offset=(0.42, 0.18))

    # 3. Tall Rugged East Peak Monolith ("Nui Da Voi" crest, Y = -1.6 .. +16.4 m)
    ev_peak = make_boulder_evaluator(
        center_g=(5.10, 7.20, -2.10),
        radii_g=(4.75, 9.10, 4.30),
        seed=42.1,
        noise_amp=0.105,
        cleavage_planes=[
            ( 0.68, 0.55,  0.35, 0.52, 0.17, "flatten"),
            (-0.55, 0.60, -0.45, 0.48, 0.15, "flatten"),
            ( 0.25, 0.55, -0.75, 0.15, 0.11, "crease"),
        ],
        tilt_z_deg=-8.5,
        y_floor_clamp=-2.00,
    )
    add_sculpted_granite_boulder(bm, ev_peak, subdiv=5, mat_idx=0, uv_tile_m=5.8, uv_offset=(0.15, 0.35))

    # 4. Two Interlocking Flanking Hillside Outcrop Boulders (skirt to Y = -2.0 m)
    ev_f1 = make_boulder_evaluator(
        center_g=(8.40, 2.35, 4.35),
        radii_g=(3.60, 4.45, 3.65),
        seed=48.7,
        noise_amp=0.11,
        cleavage_planes=[(0.55, 0.65, 0.45, 0.52, 0.16, "flatten")],
        tilt_z_deg=-12.0,
        y_floor_clamp=-2.00,
    )
    add_sculpted_granite_boulder(bm, ev_f1, subdiv=4, mat_idx=0, uv_tile_m=5.0, uv_offset=(0.68, 0.12))

    ev_f2 = make_boulder_evaluator(
        center_g=(-8.55, 2.80, -4.15),
        radii_g=(3.75, 4.85, 3.60),
        seed=53.3,
        noise_amp=0.11,
        cleavage_planes=[(-0.60, 0.60, -0.40, 0.50, 0.16, "flatten")],
        tilt_z_deg=10.0,
        y_floor_clamp=-2.00,
    )
    add_sculpted_granite_boulder(bm, ev_f2, subdiv=4, mat_idx=0, uv_tile_m=5.0, uv_offset=(0.24, 0.61))

    bm.normal_update()
    obj = bm_to_object("Kit_VN_GraniteBoulderCluster", bm, mats, smooth=True)
    apply_smooth_rock_normals(obj, smooth_angle_deg=68.0)

    ao = tku.bake_vertex_ao_and_dirt(
        obj,
        dirt_height_m=2.60,
        dirt_min=0.55,
        ao_samples=20,
        ao_dist_m=4.20,
        ao_strength=0.50,
        ground_dirt_tint=(0.90, 0.86, 0.76),
    )

    out_path = os.path.join(MODULAR_DIR, "kit_vn_granite_boulder_cluster.glb")
    res = tku.export_toe3_glb([obj], out_path, tex_uri_map=TEX_URI_MAP_S17)
    patch_glb_materials(
        out_path,
        {
            "mat_granite_cluster": {
                "baseColorFactor": [0.64, 0.60, 0.54, 1.0],
                "roughnessFactor": 0.89,
                "metallicFactor": 0.0,
                "normalScale": 0.56,
            },
        },
    )
    res["bytes"] = os.path.getsize(out_path)
    res["ao"] = ao
    print(f"  [BOULDER_CLUSTER] ao={ao}")
    return res


# ===========================================================================
# 3. hero_dabachong_park_gate.glb (700 - 1,500 tris, ~18m x 3.2m x 4.2m, ground_y (-0.4, 0.05))
#    Neutral scenic granite welcome monument + white-pillared low park fence + viewing balustrade (+Z faces QL.20!)
# ===========================================================================
def build_03_hero_dabachong_park_gate() -> dict:
    tku.clear_blender_scene()

    m_granite = tku.make_external_pbr_mat(
        "mat_dbc_park_granite",
        albedo_path="vn_dabachong_granite_albedo.jpg",
        normal_path="vn_dabachong_granite_normal.png",
        roughness=0.88,
        metallic=0.0,
        normal_strength=0.54,
    )
    m_conc = tku.make_external_pbr_mat(
        "mat_dbc_park_concrete",
        albedo_path="vn_km04_bridge_river_albedo.jpg",
        normal_path="vn_km04_bridge_river_normal.png",
        orm_path="vn_km04_bridge_river_orm.png",
        roughness=0.86,
        metallic=0.0,
        normal_strength=0.36,
    )
    m_tile = tku.make_external_pbr_mat(
        "mat_dbc_park_tile",
        albedo_path="vn_materials_roof_albedo.jpg",
        normal_path="vn_materials_roof_normal.png",
        orm_path="vn_materials_roof_orm.png",
        roughness=0.84,
        metallic=0.0,
        normal_strength=0.38,
    )
    m_plaque = make_untextured_mat("mat_dbc_park_plaque", (0.085, 0.095, 0.105), roughness=0.50, metallic=0.08)
    m_bronze = make_untextured_mat("mat_dbc_park_bronze", (0.48, 0.36, 0.12), roughness=0.50, metallic=0.45)

    mats = [m_granite, m_conc, m_tile, m_plaque, m_bronze]
    M_GRAN, M_CONC, M_TILE, M_PLAQ, M_BRNZ = 0, 1, 2, 3, 4

    bm = bmesh.new()

    # Exact footprint: W = 18.0 m (X in [-9.0..+9.0]), D = 3.2 m (Z in [-1.6..+1.6]), H = 4.2 m (Y = -0.35..+4.18)
    # 1. Central Stepped Stone Viewing Podium (X in [-3.1..+3.1], Z in [-1.55..+1.55], Y = -0.35..+0.42 m)
    add_tiled_box_x(bm, (0.0, 0.035, -0.05), (6.20, 0.77, 3.00), n_bays_x=2, uv_front=UV_BR_MOSS_CONC, mat_idx=M_CONC, uv_top=UV_BR_PLAZA_STONE, skip_bottom=False)
    # Front broad stone entry step facing QL.20 (+Z)
    add_box_g(bm, (0.0, 0.10, +1.50), (5.20, 0.22, 0.20), UV_BR_CLEAN_CONC, M_CONC, uv_top=UV_BR_PLAZA_STONE)

    # 2. Central Natural-Sculpted Broad Granite Welcome Monolith Stele (Y = 0.36 .. 3.92 m, +Z facing road)
    ev_stele = make_boulder_evaluator(
        center_g=(0.0, 2.02, -0.05),
        radii_g=(1.92, 1.88, 0.72),
        seed=61.5,
        noise_amp=0.105,
        cleavage_planes=[
            ( 0.0, 0.0,  1.0, 0.54, 0.36, "flatten"),  # Clean dressed +Z face for scenic stone plaque!
            ( 0.0, 0.0, -1.0, 0.58, 0.24, "flatten"),
            ( 0.55, 0.72, 0.0, 0.50, 0.22, "flatten"),  # Rugged asymmetric natural mountain-peak shoulder!
            (-0.62, 0.55, 0.0, 0.54, 0.16, "flatten"),
        ],
        y_floor_clamp=0.35,
    )
    add_sculpted_granite_boulder(bm, ev_stele, subdiv=4, mat_idx=M_GRAN, uv_tile_m=3.6, uv_offset=(0.12, 0.05))

    # Neutral dark polished granite plaque tablet on +Z face with abstract bronze scenic-park frame bars (0 brands, 0 political flags!)
    add_box_g(bm, (0.0, 2.05, +0.62), (2.28, 1.12, 0.08), (0.0, 0.0, 1.0, 1.0), M_PLAQ)
    # Subtle bronze border strips & geometric scenic horizon emblem lines (zero text, zero copyrighted logos)
    zf_p = +0.668
    add_box_g(bm, (0.0, 2.53, zf_p), (2.10, 0.045, 0.018), (0.0, 0.0, 1.0, 1.0), M_BRNZ, skip_back=True)
    add_box_g(bm, (0.0, 1.57, zf_p), (2.10, 0.045, 0.018), (0.0, 0.0, 1.0, 1.0), M_BRNZ, skip_back=True)
    add_box_g(bm, (-1.03, 2.05, zf_p), (0.045, 0.96, 0.018), (0.0, 0.0, 1.0, 1.0), M_BRNZ, skip_back=True)
    add_box_g(bm, (+1.03, 2.05, zf_p), (0.045, 0.96, 0.018), (0.0, 0.0, 1.0, 1.0), M_BRNZ, skip_back=True)
    add_box_g(bm, (0.0, 2.20, zf_p), (1.56, 0.13, 0.018), (0.0, 0.0, 1.0, 1.0), M_BRNZ, skip_back=True)
    add_box_g(bm, (0.0, 1.94, zf_p), (1.10, 0.07, 0.018), (0.0, 0.0, 1.0, 1.0), M_BRNZ, skip_back=True)

    # 3. Twin Beveled Pale-Concrete Gate Pillars Flanking the Stele (X = +-2.55 m, crowned w/ clay-tile caps at Y = 4.18 m!)
    for side in (-1.0, +1.0):
        px = side * 2.55
        add_box_g(bm, (px, 0.72, 0.0), (0.68, 0.64, 0.68), UV_BR_MOSS_CONC, M_CONC, skip_bottom=True)
        add_box_g(bm, (px, 2.28, 0.0), (0.52, 2.52, 0.52), UV_ROOF_PLASTER, M_TILE, skip_bottom=True)
        add_box_g(bm, (px, 3.58, 0.0), (0.72, 0.12, 0.72), UV_BR_CLEAN_CONC, M_CONC)
        add_hipped_cap_g(bm, px, 0.0, 3.64, 4.18, 0.94, 0.94, UV_ROOF_CLAY_TILE, M_TILE)
        # Sculpted flanking roadside accent boulders beside podium steps (X = +-3.35 m, Z = +0.95 m)
        add_box_g(bm, (side * 3.32, 0.44, +0.95), (0.72, 0.62, 0.62), UV_BR_CLEAN_CONC, M_CONC, skip_bottom=True)
        add_box_g(bm, (side * 3.32, 0.78, +0.95), (0.80, 0.08, 0.70), UV_ROOF_PLASTER, M_TILE)

    # 4. Flanking White-Pillared Low Park Fence & Stone Viewing Balustrade (X in [-9.0..-2.8] & [+2.8..+9.0])
    # Matches Mapillary s04b_fwd.png & s05_fwd.png pale concrete pillared park perimeter fence!
    for side in (-1.0, +1.0):
        # Continuous concrete wall plinth descending cleanly to Y = -0.35 m + low wall to Y = 0.88 m
        wc_x = side * 5.90
        add_tiled_box_x(bm, (wc_x, 0.265, +0.35), (6.20, 1.23, 0.34), n_bays_x=3, uv_front=UV_ROOF_PLASTER, mat_idx=M_TILE, uv_back=UV_ROOF_PLASTER, uv_top=UV_BR_CLEAN_CONC, skip_bottom=False)
        # Beveled concrete coping cap on low fence wall (Y = 0.88..0.98 m)
        add_tiled_box_x(bm, (wc_x, 0.93, +0.35), (6.22, 0.10, 0.42), n_bays_x=3, uv_front=UV_BR_CLEAN_CONC, mat_idx=M_CONC, uv_top=UV_BR_CLEAN_CONC, skip_bottom=False)

        # 3 rhythmic pale concrete fence pillars per wing (X = +-4.75, +-6.85, +-8.82 m) w/ terracotta tile caps!
        pillar_xs = [side * 4.75, side * 6.85, side * 8.82]
        for px_f in pillar_xs:
            add_box_g(bm, (px_f, 0.90, +0.35), (0.38, 2.50, 0.38), UV_ROOF_PLASTER, M_TILE, skip_bottom=False)
            add_box_g(bm, (px_f, 2.18, +0.35), (0.48, 0.08, 0.48), UV_BR_CLEAN_CONC, M_CONC)
            add_hipped_cap_g(bm, px_f, +0.35, 2.22, 2.52, 0.60, 0.60, UV_ROOF_CLAY_TILE, M_TILE)

        # Open dark-iron park fence rails & vertical pickets between pillars (Y = 0.98..1.92 m)
        bay_spans = [(side * 2.85, side * 4.55), (side * 4.95, side * 6.65), (side * 7.05, side * 8.62)]
        for (xa, xb) in bay_spans:
            bx_c = 0.5 * (xa + xb)
            bx_w = abs(xb - xa)
            add_box_g(bm, (bx_c, 1.88, +0.35), (bx_w, 0.055, 0.055), UV_BR_DARK_STEEL, M_CONC)
            add_box_g(bm, (bx_c, 1.12, +0.35), (bx_w, 0.045, 0.045), UV_BR_DARK_STEEL, M_CONC)
            for k_p in range(1, 5):
                px_p = min(xa, xb) + bx_w * (k_p / 5.0)
                add_box_g(bm, (px_p, 1.50, +0.35), (0.032, 0.80, 0.032), UV_BR_DARK_STEEL, M_CONC)

        # Rear scenic stone viewing terrace walkway & built-in granite viewing bench behind fence (Z = -0.85 m)
        add_tiled_box_x(bm, (wc_x, -0.095, -0.78), (6.00, 0.51, 1.56), n_bays_x=2, uv_front=UV_BR_MOSS_CONC, mat_idx=M_CONC, uv_top=UV_BR_PLAZA_STONE, skip_bottom=False)
        # Carved stone park viewing bench (X = +-5.85 m, Z = -0.95 m)
        bx_b = side * 5.85
        add_box_g(bm, (bx_b, 0.54, -0.95), (2.20, 0.10, 0.52), UV_BR_CLEAN_CONC, M_CONC)
        for lx_b in (-0.82, +0.82):
            add_box_g(bm, (bx_b + lx_b, 0.32, -0.95), (0.18, 0.36, 0.44), UV_BR_MOSS_CONC, M_CONC, skip_bottom=True)

    bm.normal_update()
    obj = bm_to_object("Hero_DaBaChong_ParkGate", bm, mats, smooth=False)

    bev = tku.apply_bevel_weighted_normals(
        obj, width_m=0.018, angle_limit_deg=35.0,
        only_materials={"mat_dbc_park_concrete", "mat_dbc_park_tile"},
        min_edge_len_m=0.38, max_edge_count=46,
    )
    apply_smooth_rock_normals(obj, smooth_angle_deg=68.0, only_materials={"mat_dbc_park_granite"})
    ao = tku.bake_vertex_ao_and_dirt(obj, dirt_height_m=0.90, dirt_min=0.58, ao_samples=16, ao_dist_m=2.00, ao_strength=0.40)

    out_path = os.path.join(HEROES_DIR, "hero_dabachong_park_gate.glb")
    res = tku.export_toe3_glb([obj], out_path, tex_uri_map=TEX_URI_MAP_S17)
    patch_glb_materials(
        out_path,
        {
            "mat_dbc_park_granite": {"baseColorFactor": [0.66, 0.62, 0.56, 1.0], "roughnessFactor": 0.88, "normalScale": 0.54},
            "mat_dbc_park_concrete": {"baseColorFactor": [0.82, 0.81, 0.78, 1.0], "normalScale": 0.36},
            "mat_dbc_park_tile": {"baseColorFactor": [0.82, 0.81, 0.78, 1.0], "normalScale": 0.38},
            "mat_dbc_park_plaque": {"baseColorFactor": [0.085, 0.095, 0.105, 1.0], "roughnessFactor": 0.50, "metallicFactor": 0.08},
            "mat_dbc_park_bronze": {"baseColorFactor": [0.48, 0.36, 0.12, 1.0], "roughnessFactor": 0.50, "metallicFactor": 0.45},
        },
    )
    res["bytes"] = os.path.getsize(out_path)
    res["bevel"] = bev
    res["ao"] = ao
    print(f"  [PARK_GATE] bev={bev} | ao={ao}")
    return res


# ===========================================================================
# 4. hero_dinhquan_repair_garage.glb (1,600 - 3,200 tris, 20m x 13.5m x 7.5m, ground_y (-0.4, 0.05))
#    CRITICAL CLEARANCE: Open drive-through bay along Z: X in [-5.30..+5.30] (10.6m W), Y >= 5.95 m!
# ===========================================================================
def build_04_hero_dinhquan_repair_garage() -> dict:
    tku.clear_blender_scene()

    m_sc = tku.make_external_pbr_mat(
        "mat_dq_garage_stucco_tin",
        albedo_path="vn_rev63_street_chaos_albedo.jpg",
        normal_path="vn_rev63_street_chaos_normal.png",
        roughness=0.84,
        metallic=0.04,
        normal_strength=0.36,
    )
    m_conc = tku.make_external_pbr_mat(
        "mat_dq_garage_conc_steel",
        albedo_path="vn_km04_bridge_river_albedo.jpg",
        normal_path="vn_km04_bridge_river_normal.png",
        orm_path="vn_km04_bridge_river_orm.png",
        roughness=0.86,
        metallic=0.0,
        normal_strength=0.36,
    )
    m_roof = tku.make_external_pbr_mat(
        "mat_dq_garage_roof_metal",
        albedo_path="vn_materials_roof_albedo.jpg",
        normal_path="vn_materials_roof_normal.png",
        orm_path="vn_materials_roof_orm.png",
        roughness=0.82,
        metallic=0.0,
        normal_strength=0.38,
    )
    m_glass = tku.make_reflective_glass_mat(
        "mat_dq_garage_reflective_glass",
        tint=(0.08, 0.16, 0.21, 1.0),
        roughness=0.09,
        metallic=0.18,
    )
    m_rubber = make_untextured_mat("mat_dq_garage_tire_rubber", (0.045, 0.046, 0.048), roughness=0.86, metallic=0.0)

    mats = [m_sc, m_conc, m_roof, m_glass, m_rubber]
    M_SC, M_CONC, M_ROOF, M_GLASS, M_RUB = 0, 1, 2, 3, 4

    bm = bmesh.new()

    # Exact footprint: W = 20.0 m (X: -10.0..+10.0), D = 13.5 m (Z: -6.75..+6.75), H = 7.50 m
    # Foundation skirt descends to Y = -0.35 m; Bay drive-through concrete floor top is strictly Y = 0.000 m!
    # 1. Flush Concrete Drive-Through Apron & Foundation Plinth Skirt (Y = -0.35..+0.00 m!)
    add_tiled_box_x(bm, (0.0, -0.175, 0.0), (19.90, 0.35, 13.40), n_bays_x=4, uv_front=UV_BR_MOSS_CONC, mat_idx=M_CONC, uv_top=UV_BR_CLEAN_CONC, skip_bottom=False)
    # Recessed dark service inspection pit grating + yellow/black safety guide strips flush at Y = 0.015 m (<= 0.05m!)
    add_quad_g(bm, (-0.75, 0.014, +4.40), (+0.75, 0.014, +4.40), (+0.75, 0.014, -4.40), (-0.75, 0.014, -4.40), UV_BR_DARK_STEEL, M_CONC)
    for sx_l in (-2.05, +2.05):
        add_quad_g(bm, (sx_l - 0.12, 0.015, +5.80), (sx_l + 0.12, 0.015, +5.80), (sx_l + 0.12, 0.015, -5.80), (sx_l - 0.12, 0.015, -5.80), UV_SC_BUMPER_YB, M_SC)

    # 2. LEFT WING (X in [-9.95..-5.42], Z in [-6.35..+6.35], Y = 0.00..5.88 m): Diagnostic Office & Parts Store
    # Strictly outside X <= -5.42 m so X in [-5.30..+5.30] stays 100% clear!
    # Every glazed facade uses add_wall_with_openings_g() for TRUE 15-16cm unobstructed 3D recessed sky-reflective glass!
    lw_x0, lw_x1 = -9.95, -5.42
    lw_z0, lw_z1 = -6.35, +6.35
    lw_cx, lw_w, lw_h, lw_d = 0.5 * (lw_x0 + lw_x1), lw_x1 - lw_x0, 5.88, lw_z1 - lw_z0
    # Top roof slab of office wing
    add_quad_g(bm, (lw_x0, lw_h, lw_z1), (lw_x1, lw_h, lw_z1), (lw_x1, lw_h, lw_z0), (lw_x0, lw_h, lw_z0), UV_BR_CLEAN_CONC, M_CONC)
    # Front +Z wall (2 stacked recessed office windows!)
    add_wall_with_openings_g(
        bm, (lw_x0, 0.0, lw_z1), lw_w, lw_h, "+Z", UV_SC_STUCCO_OCHRE, M_SC,
        openings=[
            {"u_c": lw_w * 0.5, "v_c": 2.35, "w": 2.50, "h": 1.40, "depth": 0.16, "mullions": 2},
            {"u_c": lw_w * 0.5, "v_c": 4.45, "w": 2.40, "h": 1.10, "depth": 0.15, "mullions": 2},
        ],
        mat_jamb_idx=M_CONC, mat_frame_idx=M_ROOF, mat_glass_idx=M_GLASS,
        uv_jamb=UV_BR_CLEAN_CONC, uv_frame=UV_ROOF_DARK_STEEL, uv_sill=UV_BR_CLEAN_CONC,
    )
    # Rear -Z wall (1 recessed office window)
    add_wall_with_openings_g(
        bm, (lw_x1, 0.0, lw_z0), lw_w, lw_h, "-Z", UV_SC_STUCCO_OCHRE, M_SC,
        openings=[{"u_c": lw_w * 0.5, "v_c": 2.35, "w": 2.20, "h": 1.30, "depth": 0.16, "mullions": 1}],
        mat_jamb_idx=M_CONC, mat_frame_idx=M_ROOF, mat_glass_idx=M_GLASS,
        uv_jamb=UV_BR_CLEAN_CONC, uv_frame=UV_ROOF_DARK_STEEL, uv_sill=UV_BR_CLEAN_CONC,
    )
    # Bay-facing +X wall (diagnostic control observation window at Z=+2.60 -> u = lw_z1 - 2.60 = 3.75m; sill<=0.06m -> X<=-5.36m!)
    add_wall_with_openings_g(
        bm, (lw_x1, 0.0, lw_z1), lw_d, lw_h, "+X", UV_SC_STUCCO_OCHRE, M_SC,
        openings=[{"u_c": lw_z1 - 2.60, "v_c": 2.35, "w": 2.80, "h": 1.35, "depth": 0.15, "mullions": 2, "sill_overhang": 0.06, "lintel": False}],
        mat_jamb_idx=M_CONC, mat_frame_idx=M_ROOF, mat_glass_idx=M_GLASS,
        uv_jamb=UV_BR_CLEAN_CONC, uv_frame=UV_ROOF_DARK_STEEL, uv_sill=UV_BR_CLEAN_CONC,
    )
    # Outer -X office wall (2 recessed windows overlooking yard!)
    add_wall_with_openings_g(
        bm, (lw_x0, 0.0, lw_z0), lw_d, lw_h, "-X", UV_SC_STUCCO_OCHRE, M_SC,
        openings=[
            {"u_c": 3.40, "v_c": 2.35, "w": 2.20, "h": 1.30, "depth": 0.15, "mullions": 1},
            {"u_c": 9.30, "v_c": 2.35, "w": 2.20, "h": 1.30, "depth": 0.15, "mullions": 1},
        ],
        mat_jamb_idx=M_CONC, mat_frame_idx=M_ROOF, mat_glass_idx=M_GLASS,
        uv_jamb=UV_BR_CLEAN_CONC, uv_frame=UV_ROOF_DARK_STEEL, uv_sill=UV_BR_CLEAN_CONC,
    )
    # Ceramic tile dado along lower office perimeter (Y = 0.0..1.15 m, strictly below windows & at X <= -5.39 m!)
    add_tiled_box_z(bm, (lw_cx, 0.575, 0.0), (lw_w + 0.05, 1.15, lw_d + 0.05), n_bays_z=3, uv_side=UV_SC_TILE_DADO, mat_idx=M_SC, uv_end=UV_SC_TILE_DADO, skip_bottom=True)
    # Concrete cornice band at top of office wing
    add_box_g(bm, (lw_cx, 5.82, 0.0), (lw_w + 0.12, 0.20, lw_d + 0.14), UV_BR_CLEAN_CONC, M_CONC)
    # Parts-room roll-up shutter door facing into bay (X = -5.42, Z = -2.80 m)
    add_box_g(bm, (-5.44, 1.50, -2.80), (0.08, 2.95, 2.60), UV_SC_SHUTTER, M_SC, uv_side=UV_SC_SHUTTER, skip_bottom=True)
    # AC condenser unit on outer -X office wall (skip hidden +X back face flush at X=-9.95)
    add_box_g(bm, (-10.12, 4.10, +2.20), (0.34, 0.72, 0.92), UV_SC_AC_FAN, M_SC, uv_side=UV_SC_AC_FAN, skip_right=True)

    # 3. RIGHT WING (X in [+5.42..+9.95], Z in [-6.35..+6.35]): Open Mechanical Workshop Wing + Equipment Alcove
    # Outer enclosing East wall (X = +9.78 m) with lower masonry + upper blue-grey corrugated cladding + punched clerestory windows!
    add_tiled_box_z(bm, (+9.78, 1.25, 0.0), (0.32, 2.50, 12.70), n_bays_z=3, uv_side=UV_SC_STUCCO_OCHRE, mat_idx=M_SC, uv_end=UV_SC_STUCCO_OCHRE, skip_bottom=True)
    # Inner face, top, and ends of upper cladding wall (skipping outer +X which is emitted via add_wall_with_openings_g!)
    add_box_g(bm, (+9.78, 4.18, 0.0), (0.26, 3.36, 12.70), UV_SC_BLUE_TIN, M_SC, skip_right=True, skip_bottom=True)
    add_wall_with_openings_g(
        bm, (+9.91, 2.50, +6.35), 12.70, 3.36, "+X", UV_SC_BLUE_TIN, M_SC,
        openings=[
            {"u_c": 3.15, "v_c": 1.85, "w": 2.60, "h": 1.05, "depth": 0.14, "mullions": 2},
            {"u_c": 9.55, "v_c": 1.85, "w": 2.60, "h": 1.05, "depth": 0.14, "mullions": 2},
        ],
        mat_jamb_idx=M_CONC, mat_frame_idx=M_ROOF, mat_glass_idx=M_GLASS,
        uv_jamb=UV_BR_CLEAN_CONC, uv_frame=UV_ROOF_DARK_STEEL, uv_sill=UV_BR_CLEAN_CONC,
    )
    # Rear partial tool-bay partition wall on Right wing (Z = -6.28, X in [+5.55..+9.80])
    add_box_g(bm, (+7.68, 2.94, -6.24), (4.25, 5.88, 0.24), UV_SC_STUCCO_OCHRE, M_SC, skip_bottom=True)

    # Heavy Beveled Structural Steel Columns + Safety Yellow/Black Bumper Plinths along Bay Edges (|X| >= 5.56 m!)
    truss_zs = (-6.15, -2.05, +2.05, +6.15)
    for tz in truss_zs:
        # Right bay inner columns (X = +5.62 m -> inner face X = +5.44 m > +5.30 m!) & outer columns (X = +9.62 m)
        add_box_g(bm, (+5.62, 0.52, tz), (0.36, 1.04, 0.36), UV_SC_BUMPER_YB, M_SC, skip_bottom=True)
        add_box_g(bm, (+5.62, 3.54, tz), (0.26, 5.00, 0.26), UV_BR_DARK_STEEL, M_CONC, skip_bottom=True)
        add_box_g(bm, (+9.62, 3.00, tz), (0.26, 6.00, 0.26), UV_BR_DARK_STEEL, M_CONC, skip_bottom=True)
        # Left bay front/rear portal steel columns embedded cleanly flush at X = -5.56 m (inner face X = -5.42 m < -5.30 m!)
        if abs(tz) > 5.0:
            add_box_g(bm, (-5.56, 0.52, tz), (0.28, 1.04, 0.36), UV_SC_BUMPER_YB, M_SC, skip_bottom=True)
            add_box_g(bm, (-5.56, 3.54, tz), (0.24, 5.00, 0.26), UV_BR_DARK_STEEL, M_CONC, skip_bottom=True)

    # Longitudinal eave steel tie-beams at Y = 5.98..6.16 m (strictly >= 5.98 m clear!)
    for ex_b in (-9.75, -5.56, +5.62, +9.62):
        add_tiled_box_z(bm, (ex_b, 6.07, 0.0), (0.24, 0.20, 12.80), n_bays_z=3, uv_side=UV_BR_DARK_STEEL, mat_idx=M_CONC, skip_bottom=False)

    # 4. Authentic Coach Workshop Interior Props (strictly X >= +5.50 m or X <= -5.50 m — 0 bay obstruction!)
    # (a) 4 Heavy-Duty Orange Hydraulic Coach Lift Columns (at X = +-5.58 m, Z = -1.2, +1.8 m -> inner face +-5.40m!)
    for sx_h in (-1.0, +1.0):
        for hz in (-1.20, +1.80):
            hx_c = sx_h * 5.62
            add_box_g(bm, (hx_c, 1.65, hz), (0.34, 3.30, 0.32), UV_BR_RUST_STEEL, M_CONC, skip_bottom=True)
            add_box_g(bm, (hx_c, 0.14, hz), (0.48, 0.28, 0.48), UV_BR_DARK_STEEL, M_CONC, skip_bottom=True)
    # (b) Coach Tire Rack (X = +8.55 m, Z = -3.80 m) w/ 6 chunky matte rubber coach tires!
    add_box_g(bm, (+8.55, 0.95, -5.25), (0.10, 1.90, 0.10), UV_BR_DARK_STEEL, M_CONC, skip_bottom=True)
    add_box_g(bm, (+8.55, 0.95, -2.35), (0.10, 1.90, 0.10), UV_BR_DARK_STEEL, M_CONC, skip_bottom=True)
    for ry_t in (0.45, 1.45):
        add_box_g(bm, (+8.55, ry_t, -3.80), (0.68, 0.08, 2.95), UV_BR_DARK_STEEL, M_CONC)
    for tz_w in (-4.80, -4.15, -3.50, -2.85):
        add_cyl_g(bm, (+8.55, 0.95, tz_w), 0.46, 0.46, 0.28, axis_g="Z", segs=10, mat_idx=M_RUB, uv_box=(0.0, 0.0, 1.0, 1.0))
    for tz_w in (-4.45, -3.20):
        add_cyl_g(bm, (+8.55, 1.92, tz_w), 0.44, 0.44, 0.28, axis_g="Z", segs=10, mat_idx=M_RUB, uv_box=(0.0, 0.0, 1.0, 1.0))
    # (c) Industrial Air Compressor + Steel Workbench + Red Tool Cabinet (X = +8.55 m, Z = +0.8..+4.6 m)
    add_box_g(bm, (+8.55, 0.46, +1.55), (0.95, 0.92, 2.40), UV_BR_DARK_STEEL, M_CONC, skip_bottom=True)
    add_box_g(bm, (+8.55, 0.94, +1.55), (1.02, 0.07, 2.48), UV_BR_CLEAN_CONC, M_CONC)
    add_box_g(bm, (+8.55, 0.52, +3.45), (0.68, 1.04, 0.92), UV_SC_RED_PANEL, M_SC, skip_bottom=True)
    # Horizontal orange air-compressor pressure tank on skids
    add_cyl_g(bm, (+8.45, 0.48, +4.95), 0.28, 0.28, 1.25, axis_g="Z", segs=10, mat_idx=M_CONC, uv_box=UV_BR_RUST_STEEL)
    add_box_g(bm, (+8.45, 0.86, +4.95), (0.34, 0.28, 0.46), UV_BR_DARK_STEEL, M_CONC)
    # Twin blue industrial oil drums near front right corner
    for dz_d in (+5.85, +5.20):
        add_cyl_g(bm, (+7.15, 0.44, dz_d), 0.28, 0.28, 0.88, axis_g="Y", segs=8, mat_idx=M_SC, uv_box=UV_SC_BLUE_PANEL, cap_bot=False)

    # 5. Open-Web Steel Gable Roof Trusses & Twin-Slope Corrugated Workshop Roof (Y = 6.02 .. 7.50 m!)
    # Lowest roof truss bottom chord strictly at Y = 6.02 m (>= 5.95 m clear!)
    y_bot_c = 6.06
    y_eave_r = 6.08
    y_ridge = 7.46
    for tz in truss_zs:
        # Bottom horizontal steel chord spanning full bay width (-9.75..+9.75, center Y = 6.06, radius 0.055 -> min Y = 6.005 m >= 5.95m!)
        add_strut_g(bm, (-9.75, y_bot_c, tz), (+9.75, y_bot_c, tz), 0.055, 4, UV_BR_DARK_STEEL, M_CONC)
        # Pitched top chords
        add_strut_g(bm, (-9.85, y_eave_r, tz), (0.0, y_ridge - 0.08, tz), 0.055, 4, UV_BR_DARK_STEEL, M_CONC)
        add_strut_g(bm, (+9.85, y_eave_r, tz), (0.0, y_ridge - 0.08, tz), 0.055, 4, UV_BR_DARK_STEEL, M_CONC)
        # Web verticals & Warren diagonals
        for wx in (-6.50, -3.25, 0.0, +3.25, +6.50):
            yt = y_eave_r + (y_ridge - 0.08 - y_eave_r) * (1.0 - abs(wx) / 9.85)
            if yt - y_bot_c > 0.16:
                add_strut_g(bm, (wx, y_bot_c, tz), (wx, yt, tz), 0.035, 4, UV_BR_DARK_STEEL, M_CONC)
        for (xa, xb) in ((-6.50, -3.25), (-3.25, 0.0), (0.0, +3.25), (+3.25, +6.50)):
            ya = y_eave_r + (y_ridge - 0.08 - y_eave_r) * (1.0 - abs(xa) / 9.85)
            yb = y_eave_r + (y_ridge - 0.08 - y_eave_r) * (1.0 - abs(xb) / 9.85)
            if xa < 0:
                add_strut_g(bm, (xa, y_bot_c, tz), (xb, yb, tz), 0.032, 4, UV_BR_DARK_STEEL, M_CONC)
            else:
                add_strut_g(bm, (xa, ya, tz), (xb, y_bot_c, tz), 0.032, 4, UV_BR_DARK_STEEL, M_CONC)

    # Twin-Slope Corrugated Blue-Grey Steel Roof Slabs (X in [-10.0..+10.0], Z in [-6.75..+6.75], subdivided 3 bays along Z!)
    add_sloped_roof_x(bm, -10.00, 0.0, y_eave_r + 0.02, y_ridge, -6.75, +6.75, 0.08, UV_SC_BLUE_TIN, UV_ROOF_ZINC_CORR, UV_BR_DARK_STEEL, M_SC, n_bays_z=3)
    add_sloped_roof_x(bm, 0.0, +10.00, y_ridge, y_eave_r + 0.02, -6.75, +6.75, 0.08, UV_SC_BLUE_TIN, UV_ROOF_ZINC_CORR, UV_BR_DARK_STEEL, M_SC, n_bays_z=3)
    # Ventilated ridge cap flashing (Y = 7.42..7.52 m)
    add_tiled_box_z(bm, (0.0, y_ridge + 0.02, 0.0), (0.48, 0.10, 13.50), n_bays_z=3, uv_side=UV_ROOF_DARK_STEEL, mat_idx=M_ROOF, uv_top=UV_ROOF_DARK_STEEL)

    # Clean Neutral Workshop Fascia Signboard Header + Watertight Gable Infill above Drive-Through Opening (+Z & -Z, Y >= 6.02 m, 0 brands!)
    for z_end, sgn in ((+6.68, +1.0), (-6.68, -1.0)):
        # Crisp corrugated metal gable pediment closing the triangle under the roof slope completely!
        z_g = z_end - sgn * 0.08
        if sgn > 0:
            add_tri_g(bm, (-9.95, y_eave_r, z_g), (+9.95, y_eave_r, z_g), (0.0, y_ridge - 0.04, z_g), UV_SC_BLUE_TIN, M_SC)
            add_tri_g(bm, (+9.95, y_eave_r, z_g - 0.06), (-9.95, y_eave_r, z_g - 0.06), (0.0, y_ridge - 0.04, z_g - 0.06), UV_ROOF_ZINC_CORR, M_ROOF)
        else:
            add_tri_g(bm, (+9.95, y_eave_r, z_g), (-9.95, y_eave_r, z_g), (0.0, y_ridge - 0.04, z_g), UV_SC_BLUE_TIN, M_SC)
            add_tri_g(bm, (-9.95, y_eave_r, z_g + 0.06), (+9.95, y_eave_r, z_g + 0.06), (0.0, y_ridge - 0.04, z_g + 0.06), UV_ROOF_ZINC_CORR, M_ROOF)
        add_tiled_box_x(bm, (0.0, 6.52, z_end), (12.80, 0.94, 0.12), n_bays_x=3, uv_front=UV_SC_SIGN_TEAL, mat_idx=M_SC, uv_back=UV_SC_SIGN_TEAL, skip_bottom=False)

    # 4 High-Bay Overhead Lamp Housings mounted cleanly at Y = 6.00..6.06 m (strictly >= 5.98 m!)
    for lz in (-3.80, +3.80):
        for lx in (-2.40, +2.40):
            add_box_g(bm, (lx, 6.02, lz), (0.42, 0.08, 0.64), UV_BR_DARK_STEEL, M_CONC)

    bm.normal_update()
    obj = bm_to_object("Hero_DinhQuan_RepairGarage", bm, mats, smooth=False)

    bev = tku.apply_bevel_weighted_normals(
        obj, width_m=0.018, angle_limit_deg=35.0,
        only_materials={"mat_dq_garage_stucco_tin", "mat_dq_garage_conc_steel"},
        min_edge_len_m=0.50, max_edge_count=62,
    )
    ao = tku.bake_vertex_ao_and_dirt(obj, dirt_height_m=0.95, dirt_min=0.58, ao_samples=16, ao_dist_m=2.20, ao_strength=0.40)

    # MECHANICAL CLEARANCE SELF-ASSERTION: X in [-5.30..+5.30], 0.05 < Y < 5.95 MUST BE 100% EMPTY!
    for v in obj.data.vertices:
        gx, gy, gz = v.co.x, v.co.z, -v.co.y
        if abs(gx) <= 5.30 and 0.05 < gy < 5.95:
            raise AssertionError(f"Repair garage clearance violation at ({gx:.3f}, {gy:.3f}, {gz:.3f})!")

    out_path = os.path.join(HEROES_DIR, "hero_dinhquan_repair_garage.glb")
    res = tku.export_toe3_glb([obj], out_path, tex_uri_map=TEX_URI_MAP_S17)
    patch_glb_materials(
        out_path,
        {
            "mat_dq_garage_stucco_tin": {"baseColorFactor": [0.83, 0.82, 0.80, 1.0], "roughnessFactor": 0.84, "metallicFactor": 0.04, "normalScale": 0.36},
            "mat_dq_garage_conc_steel": {"baseColorFactor": [0.80, 0.79, 0.77, 1.0], "normalScale": 0.36},
            "mat_dq_garage_roof_metal": {"baseColorFactor": [0.80, 0.80, 0.80, 1.0], "normalScale": 0.38},
            "mat_dq_garage_reflective_glass": {"baseColorFactor": [0.08, 0.16, 0.21, 1.0], "roughnessFactor": 0.09, "metallicFactor": 0.18},
            "mat_dq_garage_tire_rubber": {"baseColorFactor": [0.045, 0.046, 0.048, 1.0], "roughnessFactor": 0.86, "metallicFactor": 0.0},
        },
    )
    res["bytes"] = os.path.getsize(out_path)
    res["bevel"] = bev
    res["ao"] = ao
    print(f"  [REPAIR_GARAGE] bev={bev} | ao={ao} | CLEARANCE_CHECK=PASS (|X|<=5.30, Y>=5.95)")
    return res


# ===========================================================================
# 5. hero_dinhquan_market_hall.glb (1,800 - 3,400 tris, 26m x 16m x 8.4m, ground_y (-0.6, 0.05))
#    Authentic Cho Dinh Quan highland-town covered market hall w/ twin-tier ventilated roof & arcade!
# ===========================================================================
def build_05_hero_dinhquan_market_hall() -> dict:
    tku.clear_blender_scene()

    m_sc = tku.make_external_pbr_mat(
        "mat_dq_market_stucco_roof",
        albedo_path="vn_rev63_street_chaos_albedo.jpg",
        normal_path="vn_rev63_street_chaos_normal.png",
        roughness=0.84,
        metallic=0.04,
        normal_strength=0.36,
    )
    m_conc = tku.make_external_pbr_mat(
        "mat_dq_market_arcade_conc",
        albedo_path="vn_km04_bridge_river_albedo.jpg",
        normal_path="vn_km04_bridge_river_normal.png",
        orm_path="vn_km04_bridge_river_orm.png",
        roughness=0.86,
        metallic=0.0,
        normal_strength=0.36,
    )
    m_roof = tku.make_external_pbr_mat(
        "mat_dq_market_tile_trim",
        albedo_path="vn_materials_roof_albedo.jpg",
        normal_path="vn_materials_roof_normal.png",
        orm_path="vn_materials_roof_orm.png",
        roughness=0.84,
        metallic=0.0,
        normal_strength=0.38,
    )
    m_crates = tku.make_external_pbr_mat(
        "mat_dq_market_produce_crates",
        albedo_path="vn_ql20_rubber_bark_albedo.jpg",
        normal_path="vn_ql20_rubber_bark_normal.png",
        roughness=0.82,
        metallic=0.0,
        normal_strength=0.36,
    )
    m_glass = tku.make_reflective_glass_mat(
        "mat_dq_market_reflective_glass",
        tint=(0.08, 0.16, 0.20, 1.0),
        roughness=0.09,
        metallic=0.18,
    )

    mats = [m_sc, m_conc, m_roof, m_crates, m_glass]
    M_SC, M_CONC, M_ROOF, M_CRAT, M_GLASS = 0, 1, 2, 3, 4

    bm = bmesh.new()

    # Exact footprint: W = 26.0 m (X: -13.0..+13.0), D = 16.0 m (Z: -8.0..+8.0), H = 8.38 m (Y: -0.50..+8.38)
    y_fl = 0.36

    # 1. Raised Concrete Market Plinth Descending to Y = -0.50 m + Broad Central Entrance Steps (+Z)
    add_tiled_box_x(bm, (0.0, -0.07, -0.15), (25.60, 0.86, 15.10), n_bays_x=5, uv_front=UV_BR_MOSS_CONC, mat_idx=M_CONC, uv_back=UV_BR_MOSS_CONC, uv_side=UV_BR_MOSS_CONC, uv_top=UV_BR_PLAZA_STONE, skip_bottom=False)
    # Central wide entrance steps (+Z = +7.40..+8.00 m)
    add_tiled_box_x(bm, (0.0, 0.08, +7.82), (8.20, 0.18, 0.36), n_bays_x=2, uv_front=UV_BR_CLEAN_CONC, mat_idx=M_CONC, uv_top=UV_BR_PLAZA_STONE)
    add_tiled_box_x(bm, (0.0, 0.24, +7.56), (8.20, 0.16, 0.26), n_bays_x=2, uv_front=UV_BR_CLEAN_CONC, mat_idx=M_CONC, uv_top=UV_BR_PLAZA_STONE)

    # 2. Beveled Cream-Ochre Concrete Arcade Columns & Spandrel Beams (Y = 0.36..4.35 m)
    col_xs = (-12.20, -8.15, -4.10, +4.10, +8.15, +12.20)
    col_zs = (-7.10, -2.35, +2.35, +7.10)
    for cx_c in col_xs:
        for cz_c in (-7.10, +7.10):
            # Stone column pedestal + beveled ochre-cream concrete shaft + capital
            add_box_g(bm, (cx_c, y_fl + 0.45, cz_c), (0.58, 0.90, 0.58), UV_SC_TILE_DADO, M_SC, skip_bottom=True)
            add_box_g(bm, (cx_c, y_fl + 2.40, cz_c), (0.44, 3.00, 0.44), UV_BR_OCHRE_CONC, M_CONC, skip_bottom=True)
            add_box_g(bm, (cx_c, 4.26, cz_c), (0.58, 0.20, 0.58), UV_BR_CLEAN_CONC, M_CONC)
    for cz_c in (-2.35, +2.35):
        for cx_c in (-12.20, +12.20):
            add_box_g(bm, (cx_c, y_fl + 0.45, cz_c), (0.58, 0.90, 0.58), UV_SC_TILE_DADO, M_SC, skip_bottom=True)
            add_box_g(bm, (cx_c, y_fl + 2.40, cz_c), (0.44, 3.00, 0.44), UV_BR_OCHRE_CONC, M_CONC, skip_bottom=True)
    # Interior structural columns supporting the raised clerestory monitor roof
    for cx_i in (-8.15, -4.10, +4.10, +8.15):
        for cz_i in (-3.60, +3.60):
            add_box_g(bm, (cx_i, y_fl + 2.65, cz_i), (0.34, 5.30, 0.34), UV_BR_OCHRE_CONC, M_CONC, skip_bottom=True)

    # Perimeter arcade spandrel lintel beams (Y = 3.85..4.40 m, subdivided cleanly!)
    for cz_b in (-7.10, +7.10):
        add_tiled_box_x(bm, (0.0, 4.12, cz_b), (24.90, 0.56, 0.42), n_bays_x=6, uv_front=UV_BR_OCHRE_CONC, mat_idx=M_CONC, uv_back=UV_BR_OCHRE_CONC, skip_bottom=False)
    for cx_b in (-12.20, +12.20):
        add_tiled_box_z(bm, (cx_b, 4.12, 0.0), (0.42, 0.56, 14.60), n_bays_z=4, uv_side=UV_BR_OCHRE_CONC, mat_idx=M_CONC, skip_bottom=False)

    # Low waist-high ceramic-tiled perimeter market parapet walls between side/outer bays
    for sx_w in (-10.175, -6.125, +6.125, +10.175):
        add_box_g(bm, (sx_w, y_fl + 0.48, -7.10), (3.60, 0.96, 0.24), UV_SC_TILE_DADO, M_SC, skip_bottom=True)
        add_box_g(bm, (sx_w, y_fl + 1.00, -7.10), (3.64, 0.08, 0.30), UV_BR_CLEAN_CONC, M_CONC)
        if abs(sx_w) > 8.0:  # Keep front-right & side market stalls open; low parapet on outer wings
            add_box_g(bm, (sx_w, y_fl + 0.48, +7.10), (3.60, 0.96, 0.24), UV_SC_TILE_DADO, M_SC, skip_bottom=True)
    for sz_w in (-4.725, +4.725):
        add_box_g(bm, (+12.20, y_fl + 0.48, sz_w), (0.24, 0.96, 4.30), UV_SC_TILE_DADO, M_SC, skip_bottom=True)
        add_box_g(bm, (-12.20, y_fl + 0.48, -4.725), (0.24, 0.96, 4.30), UV_SC_TILE_DADO, M_SC, skip_bottom=True)

    # 3. Enclosed Corner Market Management Office Room (Front-Left Bay: X in [-12.20..-8.15], Z in [+2.35..+7.10])
    # TRUE 3D punched recessed sky-reflective office windows (+Z front & -X side, roughness 0.09) + Metal Shutter!
    of_x0, of_x1, of_z0, of_z1 = -12.20, -8.15, +2.35, +7.10
    of_cx, of_cz = 0.5 * (of_x0 + of_x1), 0.5 * (of_z0 + of_z1)
    of_w, of_d, of_h = of_x1 - of_x0, of_z1 - of_z0, 3.65
    # Back (-Z), Right (+X), and Ceiling top (skipping +Z and -X which get punched openings!)
    add_box_g(bm, (of_cx, y_fl + of_h * 0.5, of_cz), (of_w, of_h, of_d), UV_SC_STUCCO_OCHRE, M_SC, skip_front=True, skip_left=True, skip_bottom=True)
    add_wall_with_openings_g(
        bm, (of_x0, y_fl, of_z1), of_w, of_h, "+Z", UV_SC_STUCCO_OCHRE, M_SC,
        openings=[{"u_c": of_w * 0.5, "v_c": 2.05, "w": 2.15, "h": 1.25, "depth": 0.16, "mullions": 2}],
        mat_jamb_idx=M_CONC, mat_frame_idx=M_ROOF, mat_glass_idx=M_GLASS,
        uv_jamb=UV_BR_CLEAN_CONC, uv_frame=UV_ROOF_DARK_STEEL, uv_sill=UV_BR_CLEAN_CONC,
    )
    add_wall_with_openings_g(
        bm, (of_x0, y_fl, of_z0), of_d, of_h, "-X", UV_SC_STUCCO_OCHRE, M_SC,
        openings=[{"u_c": of_d * 0.5, "v_c": 2.05, "w": 2.25, "h": 1.25, "depth": 0.16, "mullions": 2}],
        mat_jamb_idx=M_CONC, mat_frame_idx=M_ROOF, mat_glass_idx=M_GLASS,
        uv_jamb=UV_BR_CLEAN_CONC, uv_frame=UV_ROOF_DARK_STEEL, uv_sill=UV_BR_CLEAN_CONC,
    )
    add_box_g(bm, (of_cx, y_fl + 0.48, of_cz), (of_w + 0.06, 0.96, of_d + 0.06), UV_SC_TILE_DADO, M_SC, skip_bottom=True)
    # Roll-up shutter door facing inside arcade (+X)
    add_box_g(bm, (-8.13, y_fl + 1.35, +4.725), (0.08, 2.70, 2.20), UV_SC_SHUTTER, M_SC, uv_side=UV_SC_SHUTTER, skip_bottom=True)

    # 4. Front Entrance Stepped Gable Pediment (X in [-5.20..+5.20], Z = +7.25 m, Y = 4.30..8.18 m, 0 brands!)
    add_tiled_box_x(bm, (0.0, 5.45, +7.25), (10.20, 2.20, 0.36), n_bays_x=3, uv_front=UV_BR_OCHRE_CONC, mat_idx=M_CONC, uv_back=UV_BR_OCHRE_CONC, skip_bottom=False)
    # Upper stepped gable triangle & clay-tile coping crown
    add_tri_g(bm, (-5.10, 6.55, +7.43), (+5.10, 6.55, +7.43), (0.0, 8.12, +7.43), UV_BR_OCHRE_CONC, M_CONC)
    add_tri_g(bm, (+5.10, 6.55, +7.07), (-5.10, 6.55, +7.07), (0.0, 8.12, +7.07), UV_BR_OCHRE_CONC, M_CONC)
    # Clay-tile sloped coping caps over the gable pediment slopes
    add_sloped_roof_x(bm, -5.45, 0.0, 6.46, 8.22, +6.90, +7.66, 0.12, UV_ROOF_CLAY_TILE, UV_BR_CLEAN_CONC, UV_ROOF_CLAY_TILE, M_ROOF, n_bays_z=1)
    add_sloped_roof_x(bm, 0.0, +5.45, 8.22, 6.46, +6.90, +7.66, 0.12, UV_ROOF_CLAY_TILE, UV_BR_CLEAN_CONC, UV_ROOF_CLAY_TILE, M_ROOF, n_bays_z=1)
    # Neutral blank dark-teal horizontal market signboard frieze + decorative louver vent (ZERO real brands/political flags!)
    add_tiled_box_x(bm, (0.0, 5.10, +7.47), (8.20, 1.05, 0.10), n_bays_x=2, uv_front=UV_SC_SIGN_TEAL, mat_idx=M_SC, uv_back=UV_BR_CLEAN_CONC, skip_bottom=False)
    add_box_g(bm, (0.0, 6.72, +7.46), (2.20, 0.90, 0.08), UV_SC_LOUVER, M_SC, skip_back=True)

    # 5. Twin-Tier Ventilated Corrugated Metal Roof with Clerestory Louver Gap (Y = 4.25 .. 8.38 m!)
    # Lower broad sweeping terracotta-red corrugated roof apron (X in [-13.0..+13.0], Z in [-8.0..-3.5] & [+3.5..+8.0])
    add_sloped_roof_z(bm, -13.00, +13.00, 4.24, +8.00, 6.08, +3.45, 0.09, UV_SC_RED_TIN, UV_ROOF_ZINC_CORR, UV_BR_DARK_STEEL, M_SC, n_bays_x=6)
    add_sloped_roof_z(bm, -13.00, +13.00, 6.08, -3.45, 4.24, -8.00, 0.09, UV_SC_RED_TIN, UV_ROOF_ZINC_CORR, UV_BR_DARK_STEEL, M_SC, n_bays_x=6)
    # Side hipped gable infill skirts at X = +-12.60 m closing lower roof ends cleanly
    for side_x, flip_s in ((-12.20, False), (+12.20, True)):
        if not flip_s:
            add_quad_g(bm, (side_x, 4.30, -7.20), (side_x, 4.30, +7.20), (side_x, 5.95, +3.60), (side_x, 5.95, -3.60), UV_SC_BLUE_TIN, M_SC)
        else:
            add_quad_g(bm, (side_x, 4.30, +7.20), (side_x, 4.30, -7.20), (side_x, 5.95, -3.60), (side_x, 5.95, +3.60), UV_SC_BLUE_TIN, M_SC)

    # Raised Clerestory Louver Monitor Box (X in [-11.5..+11.5], Z in [-3.65..+3.65], Y = 5.95..7.10 m)
    for cz_cl in (-3.65, +3.65):
        add_tiled_box_x(bm, (0.0, 6.46, cz_cl), (22.80, 0.96, 0.16), n_bays_x=6, uv_front=UV_SC_LOUVER, mat_idx=M_SC, uv_back=UV_SC_LOUVER, skip_bottom=False)
    for cx_cl in (-11.40, +11.40):
        add_box_g(bm, (cx_cl, 6.46, 0.0), (0.18, 0.96, 7.30), UV_SC_LOUVER, M_SC)
        # Upper monitor gable triangles (strictly outward: -X on left, +X on right!)
        if cx_cl < 0.0:
            add_tri_g(bm, (cx_cl, 6.94, -3.65), (cx_cl, 6.94, +3.65), (cx_cl, 8.30, 0.0), UV_SC_RED_TIN, M_SC)
        else:
            add_tri_g(bm, (cx_cl, 6.94, +3.65), (cx_cl, 6.94, -3.65), (cx_cl, 8.30, 0.0), UV_SC_RED_TIN, M_SC)
    # Upper Clerestory Ventilated Corrugated Roof (Y = 6.86 .. 8.38 m, overhanging the louver gap!)
    add_sloped_roof_z(bm, -12.00, +12.00, 6.86, +4.35, 8.36, 0.0, 0.09, UV_SC_RED_TIN, UV_ROOF_ZINC_CORR, UV_BR_DARK_STEEL, M_SC, n_bays_x=6)
    add_sloped_roof_z(bm, -12.00, +12.00, 8.36, 0.0, 6.86, -4.35, 0.09, UV_SC_RED_TIN, UV_ROOF_ZINC_CORR, UV_BR_DARK_STEEL, M_SC, n_bays_x=6)
    add_tiled_box_x(bm, (0.0, 8.38, 0.0), (24.10, 0.12, 0.32), n_bays_x=4, uv_front=UV_ROOF_DARK_STEEL, mat_idx=M_ROOF, uv_top=UV_ROOF_DARK_STEEL)

    # 6. Shaded Interior & Perimeter Produce Counters, Colorful Crate Arrays & Striped Stall Valances!
    # Interior twin rows of tiled market produce counters (visible straight through the open front & side arcades!)
    stall_rows = [
        (-5.20, -4.40, 7.20), (+5.20, -4.40, 7.20),
        (-5.20, +0.10, 7.20), (+5.20, +0.10, 7.20),
        (+6.40, +4.55, 6.40),
    ]
    for idx_s, (sx_c, sz_c, sw_c) in enumerate(stall_rows):
        add_tiled_box_x(bm, (sx_c, y_fl + 0.42, sz_c), (sw_c, 0.84, 1.35), n_bays_x=2, uv_front=UV_SC_TILE_DADO, mat_idx=M_SC, uv_back=UV_SC_TILE_DADO, uv_top=UV_BR_CLEAN_CONC, skip_bottom=True)
        # Colorful stacked highland produce crates atop each market counter (reusing vn_ql20_rubber_bark produce strip!)
        c_uv = UV_QL20_CRATES_LEFT if idx_s % 2 == 0 else UV_QL20_CRATES_RIGHT
        add_tiled_box_x(bm, (sx_c, y_fl + 1.04, sz_c), (sw_c - 0.50, 0.42, 0.96), n_bays_x=2, uv_front=c_uv, mat_idx=M_CRAT, uv_back=c_uv, uv_top=c_uv, skip_bottom=True)

    # Charming striped Vietnamese market stall perimeter shade awnings along front-right & side eaves
    add_sloped_roof_z(bm, +4.40, +12.00, 2.75, +8.15, 3.55, +7.10, 0.05, UV_SC_AWNING_STR, UV_SC_AWNING_STR, UV_BR_DARK_STEEL, M_SC, n_bays_x=2)
    add_sloped_roof_x(bm, +12.20, +13.30, 3.55, 2.75, -6.80, +6.80, 0.05, UV_SC_AWNING_STR, UV_SC_AWNING_STR, UV_BR_DARK_STEEL, M_SC, n_bays_z=3)

    bm.normal_update()
    obj = bm_to_object("Hero_DinhQuan_MarketHall", bm, mats, smooth=False)

    bev = tku.apply_bevel_weighted_normals(
        obj, width_m=0.020, angle_limit_deg=35.0,
        only_materials={"mat_dq_market_arcade_conc", "mat_dq_market_stucco_roof"},
        min_edge_len_m=0.55, max_edge_count=68,
    )
    ao = tku.bake_vertex_ao_and_dirt(obj, dirt_height_m=0.95, dirt_min=0.58, ao_samples=16, ao_dist_m=2.40, ao_strength=0.42)

    out_path = os.path.join(HEROES_DIR, "hero_dinhquan_market_hall.glb")
    res = tku.export_toe3_glb([obj], out_path, tex_uri_map=TEX_URI_MAP_S17)
    patch_glb_materials(
        out_path,
        {
            "mat_dq_market_stucco_roof": {"baseColorFactor": [0.83, 0.82, 0.80, 1.0], "roughnessFactor": 0.84, "metallicFactor": 0.04, "normalScale": 0.36},
            "mat_dq_market_arcade_conc": {"baseColorFactor": [0.82, 0.81, 0.77, 1.0], "normalScale": 0.36},
            "mat_dq_market_tile_trim": {"baseColorFactor": [0.82, 0.80, 0.78, 1.0], "normalScale": 0.38},
            "mat_dq_market_produce_crates": {"baseColorFactor": [0.84, 0.83, 0.82, 1.0], "roughnessFactor": 0.82, "normalScale": 0.36},
            "mat_dq_market_reflective_glass": {"baseColorFactor": [0.08, 0.16, 0.20, 1.0], "roughnessFactor": 0.09, "metallicFactor": 0.18},
        },
    )
    res["bytes"] = os.path.getsize(out_path)
    res["bevel"] = bev
    res["ao"] = ao
    print(f"  [MARKET_HALL] bev={bev} | ao={ao}")
    return res


# ===========================================================================
# 6. kit_vn_dinhquan_town_shophouse_row.glb (1,600 - 3,200 tris, 21.5m x 11.5m x 8.8m, ground_y (-1.4, 0.05))
#    Contiguous 3-unit 1-2F Dinh Quan highland-town shophouse row matching s07_fwd.png & fb_town_06_fwd.png!
# ===========================================================================
def build_06_kit_vn_dinhquan_town_shophouse_row() -> dict:
    tku.clear_blender_scene()

    m_sc = tku.make_external_pbr_mat(
        "mat_dq_town_stucco_tin",
        albedo_path="vn_rev63_street_chaos_albedo.jpg",
        normal_path="vn_rev63_street_chaos_normal.png",
        roughness=0.84,
        metallic=0.04,
        normal_strength=0.36,
    )
    m_roof = tku.make_external_pbr_mat(
        "mat_dq_town_tile_roof",
        albedo_path="vn_materials_roof_albedo.jpg",
        normal_path="vn_materials_roof_normal.png",
        orm_path="vn_materials_roof_orm.png",
        roughness=0.84,
        metallic=0.0,
        normal_strength=0.38,
    )
    m_conc = tku.make_external_pbr_mat(
        "mat_dq_town_plinth_conc",
        albedo_path="vn_km04_bridge_river_albedo.jpg",
        normal_path="vn_km04_bridge_river_normal.png",
        orm_path="vn_km04_bridge_river_orm.png",
        roughness=0.88,
        metallic=0.0,
        normal_strength=0.35,
    )
    m_glass = tku.make_reflective_glass_mat(
        "mat_dq_town_reflective_glass",
        tint=(0.08, 0.16, 0.21, 1.0),
        roughness=0.09,
        metallic=0.18,
    )

    mats = [m_sc, m_roof, m_conc, m_glass]
    M_SC, M_ROOF, M_CONC, M_GLASS = 0, 1, 2, 3

    bm = bmesh.new()

    # Exact footprint: W = 21.50 m (X in [-10.75..+10.75]), D = 11.50 m (Z in [-5.75..+5.75]), H = 8.78 m
    # Front street facade at Z = +3.65 m, deep tin rain awnings extending to Z = +5.72 m!
    # Concrete foundation plinth skirt descends cleanly to Y = -1.20 m so units NEVER float on sloped mountain-town terrain!
    add_tiled_box_x(bm, (0.0, -0.58, -0.55), (21.48, 1.24, 9.75), n_bays_x=6, uv_front=UV_BR_MOSS_CONC, mat_idx=M_CONC, uv_back=UV_BR_MOSS_CONC, uv_side=UV_BR_MOSS_CONC, uv_top=UV_BR_PLAZA_STONE, skip_bottom=False)
    # Front concrete shopfront entry step apron along +Z (Z = +3.65..+4.45 m, Y = -1.20..+0.04 m)
    add_tiled_box_x(bm, (0.0, -0.58, +4.05), (21.48, 1.24, 0.80), n_bays_x=6, uv_front=UV_BR_CLEAN_CONC, mat_idx=M_CONC, uv_top=UV_BR_PLAZA_STONE, skip_bottom=False)

    # -----------------------------------------------------------------------
    # UNIT 1 (LEFT): X in [-10.75..-3.55] (W = 7.20 m), 2F Pitched Terracotta Clay-Tile Roof Townhouse (H = 8.78 m)
    # -----------------------------------------------------------------------
    u1_cx, u1_w, u1_zb, u1_zf = -7.15, 7.20, -5.45, +3.65
    u1_d = u1_zf - u1_zb  # 9.10 m
    u1_cz = 0.5 * (u1_zb + u1_zf)
    # Ground floor (Y = 0.0..3.65 m, subdivided 2x along X & 3x along Z -> zero UV stretch!)
    add_tiled_box_x(bm, (u1_cx, 1.825, u1_cz), (u1_w, 3.65, u1_d), n_bays_x=2, uv_front=UV_SC_STUCCO_OCHRE, mat_idx=M_SC, uv_back=UV_SC_STUCCO_OCHRE, uv_side=UV_SC_STUCCO_OCHRE, skip_bottom=True)
    # Ground-floor shopfront: roll-up shutter + Vietnamese folding iron gate + ceramic tile pilaster dado (skip hidden -Z backs!)
    add_box_g(bm, (-8.75, 1.50, u1_zf + 0.03), (2.75, 2.95, 0.08), UV_SC_SHUTTER, M_SC, skip_back=True, skip_bottom=True)
    add_box_g(bm, (-5.55, 1.50, u1_zf + 0.03), (2.75, 2.95, 0.08), UV_SC_IRON_GATE, M_SC, skip_back=True, skip_bottom=True)
    for px_u1 in (-10.48, -7.15, -3.82):
        add_box_g(bm, (px_u1, 1.55, u1_zf + 0.06), (0.48, 3.10, 0.14), UV_SC_TILE_DADO, M_SC, skip_back=True, skip_bottom=True)
    # Deep front corrugated blue-grey tin rain awning (Z = +3.62..+5.72 m, Y = 3.55 -> 2.75 m) + slender pipe struts
    add_sloped_roof_z(bm, -10.72, -3.58, 2.75, +5.72, 3.55, +3.62, 0.06, UV_SC_BLUE_TIN, UV_ROOF_ZINC_CORR, UV_BR_DARK_STEEL, M_SC, n_bays_x=2)
    for px_s in (-10.35, -7.15, -3.95):
        add_strut_g(bm, (px_s, 2.65, +3.66), (px_s, 2.84, +5.45), 0.032, 4, UV_BR_DARK_STEEL, M_CONC)

    # 2nd floor recessed balcony alcove (main 2F wall set back 1.05 m to Z = +2.60 m, TRUE punched 3D windows!)
    u1_x0, u1_x1 = -10.75, -3.55
    u1_2f_d = 2.60 - u1_zb
    u1_2f_cz = 0.5 * (u1_zb + 2.60)
    # Right party wall (+X) + ceiling slab (skip front +Z, back -Z, outer-left -X which get punched openings!)
    add_box_g(bm, (u1_cx, 5.25, u1_2f_cz), (u1_w, 3.20, u1_2f_d), UV_SC_STUCCO_OCHRE, M_SC, skip_front=True, skip_back=True, skip_left=True, skip_bottom=True)
    add_wall_with_openings_g(
        bm, (u1_x0, 3.65, +2.60), u1_w, 3.20, "+Z", UV_SC_STUCCO_OCHRE, M_SC,
        openings=[
            {"u_c": 2.10, "v_c": 1.55, "w": 1.85, "h": 1.75, "depth": 0.16, "mullions": 1},
            {"u_c": 5.10, "v_c": 1.55, "w": 1.85, "h": 1.75, "depth": 0.16, "mullions": 1},
        ],
        mat_jamb_idx=M_CONC, mat_frame_idx=M_ROOF, mat_glass_idx=M_GLASS,
        uv_jamb=UV_BR_CLEAN_CONC, uv_frame=UV_ROOF_DARK_STEEL, uv_sill=UV_BR_CLEAN_CONC,
    )
    add_wall_with_openings_g(
        bm, (u1_x1, 3.65, u1_zb), u1_w, 3.20, "-Z", UV_SC_STUCCO_OCHRE, M_SC,
        openings=[{"u_c": u1_w * 0.5, "v_c": 1.60, "w": 2.10, "h": 1.25, "depth": 0.15, "mullions": 1}],
        mat_jamb_idx=M_CONC, mat_frame_idx=M_ROOF, mat_glass_idx=M_GLASS,
        uv_jamb=UV_BR_CLEAN_CONC, uv_frame=UV_ROOF_DARK_STEEL, uv_sill=UV_BR_CLEAN_CONC,
    )
    add_wall_with_openings_g(
        bm, (u1_x0, 3.65, u1_zb), u1_2f_d, 3.20, "-X", UV_SC_STUCCO_OCHRE, M_SC,
        openings=[{"u_c": 4.05, "v_c": 1.60, "w": 1.80, "h": 1.25, "depth": 0.15, "mullions": 1}],
        mat_jamb_idx=M_CONC, mat_frame_idx=M_ROOF, mat_glass_idx=M_GLASS,
        uv_jamb=UV_BR_CLEAN_CONC, uv_frame=UV_ROOF_DARK_STEEL, uv_sill=UV_BR_CLEAN_CONC,
    )
    # Projecting 2F balcony slab + flanking masonry wing walls + WATERTIGHT balcony ceiling soffit & attic closure!
    # Roof underside at Z=3.80 is 6.795m (top 6.905m); at Z=2.60 is 7.290m (top 7.400m).
    add_tiled_box_x(bm, (u1_cx, 3.74, +3.20), (u1_w, 0.18, 1.32), n_bays_x=2, uv_front=UV_BR_CLEAN_CONC, mat_idx=M_CONC, uv_top=UV_BR_PLAZA_STONE, skip_bottom=False)
    for wx_b in (-10.58, -3.72):
        add_box_g(bm, (wx_b, 5.26, +3.18), (0.30, 3.16, 1.24), UV_SC_STUCCO_OCHRE, M_SC, skip_bottom=True)
    # QA-V0219-P1-01: Solid full-depth balcony ceiling soffit slab (Z=+2.45..+3.80, Y=6.64..6.88m < roof top 6.905m!)
    add_tiled_box_x(bm, (u1_cx, 6.76, +3.125), (u1_w, 0.24, 1.35), n_bays_x=2, uv_front=UV_SC_STUCCO_OCHRE, mat_idx=M_SC, uv_back=UV_SC_STUCCO_OCHRE, uv_side=UV_SC_STUCCO_OCHRE, uv_top=UV_BR_CLEAN_CONC, skip_bottom=False)
    # Solid upper attic closure wall directly above 2F recessed wall (Z=+2.45..+2.62, Y=6.82..7.36m <= roof top 7.400m!)
    add_tiled_box_x(bm, (u1_cx, 7.09, +2.535), (u1_w, 0.54, 0.17), n_bays_x=2, uv_front=UV_SC_STUCCO_OCHRE, mat_idx=M_SC, uv_back=UV_SC_STUCCO_OCHRE, skip_bottom=False)
    add_tiled_box_x(bm, (u1_cx, 4.18, +3.74), (6.56, 0.68, 0.14), n_bays_x=2, uv_front=UV_SC_STUCCO_OCHRE, mat_idx=M_SC, uv_top=UV_BR_CLEAN_CONC)
    add_box_g(bm, (u1_cx, 4.76, +3.74), (6.56, 0.05, 0.05), UV_BR_DARK_STEEL, M_CONC)
    for k_r in range(7):
        rx_b = -10.10 + k_r * 0.98
        add_box_g(bm, (rx_b, 4.62, +3.74), (0.03, 0.30, 0.03), UV_BR_DARK_STEEL, M_CONC)
    # Pitched Terracotta Clay-Tile Gable Roof (Y = 6.72..8.78 m, overhanging front balcony!)
    add_sloped_roof_z(bm, -10.85, -3.50, 6.72, +4.25, 8.78, -0.75, 0.11, UV_ROOF_CLAY_TILE, UV_BR_CLEAN_CONC, UV_ROOF_CLAY_TILE, M_ROOF, n_bays_x=2)
    add_sloped_roof_z(bm, -10.85, -3.50, 8.78, -0.75, 6.72, -5.75, 0.11, UV_ROOF_CLAY_TILE, UV_BR_CLEAN_CONC, UV_ROOF_CLAY_TILE, M_ROOF, n_bays_x=2)
    add_tri_g(bm, (-10.75, 6.78, -5.45), (-10.75, 6.78, +3.80), (-10.75, 8.74, -0.75), UV_SC_STUCCO_OCHRE, M_SC)
    add_tri_g(bm, (-3.55, 6.78, +3.80), (-3.55, 6.78, -5.45), (-3.55, 8.74, -0.75), UV_SC_STUCCO_OCHRE, M_SC)
    add_box_g(bm, (u1_cx, 8.78, -0.75), (7.40, 0.14, 0.22), UV_ROOF_DARK_STEEL, M_ROOF)

    # -----------------------------------------------------------------------
    # UNIT 2 (CENTER): X in [-3.55..+3.65] (W = 7.20 m), 1.5F Mezzanine Town Shop w/ Stepped Parapet (H = 6.65 m)
    # -----------------------------------------------------------------------
    u2_x0, u2_x1 = -3.55, +3.65
    u2_cx, u2_w, u2_zb, u2_zf = +0.05, 7.20, -5.45, +3.65
    u2_cz = 0.5 * (u2_zb + u2_zf)
    # Side party walls + roof ceiling (skip front +Z and back -Z which use punched window cutouts!)
    add_box_g(bm, (u2_cx, 2.85, u2_cz), (u2_w, 5.70, u2_zf - u2_zb), UV_SC_STUCCO_SAGE, M_SC, skip_front=True, skip_back=True, skip_bottom=True)
    add_wall_with_openings_g(
        bm, (u2_x0, 0.0, u2_zf), u2_w, 5.70, "+Z", UV_SC_STUCCO_SAGE, M_SC,
        openings=[
            {"u_c": 2.00, "v_c": 4.92, "w": 1.65, "h": 1.10, "depth": 0.15, "mullions": 1},
            {"u_c": 5.20, "v_c": 4.92, "w": 1.65, "h": 1.10, "depth": 0.15, "mullions": 1},
        ],
        mat_jamb_idx=M_CONC, mat_frame_idx=M_ROOF, mat_glass_idx=M_GLASS,
        uv_jamb=UV_BR_CLEAN_CONC, uv_frame=UV_ROOF_DARK_STEEL, uv_sill=UV_BR_CLEAN_CONC,
    )
    add_wall_with_openings_g(
        bm, (u2_x1, 0.0, u2_zb), u2_w, 5.70, "-Z", UV_SC_STUCCO_SAGE, M_SC,
        openings=[{"u_c": u2_w * 0.5, "v_c": 4.85, "w": 2.00, "h": 1.10, "depth": 0.15, "mullions": 1}],
        mat_jamb_idx=M_CONC, mat_frame_idx=M_ROOF, mat_glass_idx=M_GLASS,
        uv_jamb=UV_BR_CLEAN_CONC, uv_frame=UV_ROOF_DARK_STEEL, uv_sill=UV_BR_CLEAN_CONC,
    )
    # Ground floor storefront shutters + striped shop awning + blank neutral signboard header (0 brands!)
    add_box_g(bm, (-1.65, 1.48, u2_zf + 0.03), (2.70, 2.92, 0.08), UV_SC_SHUTTER, M_SC, skip_back=True, skip_bottom=True)
    add_box_g(bm, (+1.75, 1.48, u2_zf + 0.03), (2.70, 2.92, 0.08), UV_SC_SHUTTER, M_SC, skip_back=True, skip_bottom=True)
    add_tiled_box_x(bm, (u2_cx, 3.68, u2_zf + 0.08), (6.80, 0.88, 0.10), n_bays_x=2, uv_front=UV_SC_SIGN_RED, mat_idx=M_SC, uv_back=UV_BR_CLEAN_CONC, skip_bottom=False)
    add_sloped_roof_z(bm, -3.52, +3.62, 2.58, +5.62, 3.30, +3.64, 0.05, UV_SC_AWNING_STR, UV_SC_AWNING_STR, UV_BR_DARK_STEEL, M_SC, n_bays_x=2)
    # Stepped concrete town front parapet + sloped weathered rusty corrugated roof behind parapet
    add_tiled_box_x(bm, (u2_cx, 6.02, u2_zf - 0.14), (7.16, 0.72, 0.28), n_bays_x=2, uv_front=UV_SC_STUCCO_SAGE, mat_idx=M_SC, uv_top=UV_BR_CLEAN_CONC)
    add_box_g(bm, (u2_cx, 6.42, u2_zf - 0.14), (7.24, 0.10, 0.36), UV_BR_CLEAN_CONC, M_CONC)
    add_sloped_roof_z(bm, -3.52, +3.62, 6.32, +3.48, 5.74, -5.60, 0.06, UV_SC_RUST_TIN, UV_ROOF_ZINC_CORR, UV_BR_DARK_STEEL, M_SC, n_bays_x=2)
    # Rooftop stainless steel water tank ("bon nuoc inox") sitting flush on rear low roof
    add_cyl_g(bm, (+1.40, 6.48, -3.60), 0.56, 0.56, 1.48, axis_g="X", segs=10, mat_idx=M_SC, uv_box=UV_SC_INOX_TANK)
    for tx_s in (+0.90, +1.90):
        add_box_g(bm, (tx_s, 6.02, -3.60), (0.08, 0.45, 0.85), UV_BR_DARK_STEEL, M_CONC, skip_bottom=True)

    # -----------------------------------------------------------------------
    # UNIT 3 (RIGHT): X in [+3.65..+10.75] (W = 7.10 m), 2F Corrugated-Eaves Highland Shophouse (H = 8.48 m)
    # -----------------------------------------------------------------------
    u3_x0, u3_x1 = +3.65, +10.75
    u3_cx, u3_w, u3_zb, u3_zf = +7.20, 7.10, -5.45, +3.65
    u3_cz = 0.5 * (u3_zb + u3_zf)
    # Ground floor (Y = 0.0..3.60 m)
    add_tiled_box_x(bm, (u3_cx, 1.80, u3_cz), (u3_w, 3.60, u3_zf - u3_zb), n_bays_x=2, uv_front=UV_SC_STUCCO_TERRA, mat_idx=M_SC, uv_back=UV_SC_STUCCO_TERRA, uv_side=UV_SC_STUCCO_TERRA, skip_bottom=True)
    add_box_g(bm, (+5.55, 1.48, u3_zf + 0.03), (2.70, 2.92, 0.08), UV_SC_IRON_GATE, M_SC, skip_back=True, skip_bottom=True)
    add_box_g(bm, (+8.80, 1.48, u3_zf + 0.03), (2.70, 2.92, 0.08), UV_SC_SHUTTER, M_SC, skip_back=True, skip_bottom=True)
    add_tiled_box_x(bm, (u3_cx, 3.72, u3_zf + 0.08), (6.75, 0.82, 0.10), n_bays_x=2, uv_front=UV_SC_SIGN_TEAL, mat_idx=M_SC, uv_back=UV_BR_CLEAN_CONC, skip_bottom=False)
    # Deep front corrugated zinc rain awning (Z = +3.62..+5.72 m) + pipe struts
    add_sloped_roof_z(bm, +3.68, +10.72, 2.68, +5.72, 3.45, +3.62, 0.06, UV_ROOF_ZINC_CORR, UV_ROOF_ZINC_CORR, UV_BR_DARK_STEEL, M_ROOF, n_bays_x=2)
    for px_s in (+4.05, +7.20, +10.35):
        add_strut_g(bm, (px_s, 2.58, +3.66), (px_s, 2.76, +5.45), 0.032, 4, UV_BR_DARK_STEEL, M_CONC)

    # 2nd floor recessed loggia balcony (wall set back to Z = +2.70 m, Y = 3.60..7.05 m, TRUE punched 3D windows!)
    u3_2f_d = 2.70 - u3_zb
    u3_2f_cz = 0.5 * (u3_zb + 2.70)
    add_box_g(bm, (u3_cx, 5.325, u3_2f_cz), (u3_w, 3.45, u3_2f_d), UV_SC_STUCCO_TERRA, M_SC, skip_front=True, skip_back=True, skip_right=True, skip_bottom=True)
    add_wall_with_openings_g(
        bm, (u3_x0, 3.60, +2.70), u3_w, 3.45, "+Z", UV_SC_STUCCO_TERRA, M_SC,
        openings=[
            {"u_c": 2.00, "v_c": 1.78, "w": 1.75, "h": 1.55, "depth": 0.16, "mullions": 1},
            {"u_c": 5.10, "v_c": 1.78, "w": 1.75, "h": 1.55, "depth": 0.16, "mullions": 1},
        ],
        mat_jamb_idx=M_CONC, mat_frame_idx=M_ROOF, mat_glass_idx=M_GLASS,
        uv_jamb=UV_BR_CLEAN_CONC, uv_frame=UV_ROOF_DARK_STEEL, uv_sill=UV_BR_CLEAN_CONC,
    )
    add_wall_with_openings_g(
        bm, (u3_x1, 3.60, u3_zb), u3_w, 3.45, "-Z", UV_SC_STUCCO_TERRA, M_SC,
        openings=[{"u_c": u3_w * 0.5, "v_c": 1.78, "w": 2.10, "h": 1.25, "depth": 0.15, "mullions": 1}],
        mat_jamb_idx=M_CONC, mat_frame_idx=M_ROOF, mat_glass_idx=M_GLASS,
        uv_jamb=UV_BR_CLEAN_CONC, uv_frame=UV_ROOF_DARK_STEEL, uv_sill=UV_BR_CLEAN_CONC,
    )
    add_wall_with_openings_g(
        bm, (u3_x1, 3.60, +2.70), u3_2f_d, 3.45, "+X", UV_SC_STUCCO_TERRA, M_SC,
        openings=[{"u_c": 4.10, "v_c": 1.78, "w": 1.80, "h": 1.25, "depth": 0.15, "mullions": 1}],
        mat_jamb_idx=M_CONC, mat_frame_idx=M_ROOF, mat_glass_idx=M_GLASS,
        uv_jamb=UV_BR_CLEAN_CONC, uv_frame=UV_ROOF_DARK_STEEL, uv_sill=UV_BR_CLEAN_CONC,
    )
    add_tiled_box_x(bm, (u3_cx, 3.70, +3.24), (u3_w, 0.18, 1.24), n_bays_x=2, uv_front=UV_BR_CLEAN_CONC, mat_idx=M_CONC, uv_top=UV_BR_PLAZA_STONE, skip_bottom=False)
    add_tiled_box_x(bm, (u3_cx, 4.24, +3.76), (6.70, 0.90, 0.14), n_bays_x=2, uv_front=UV_SC_STUCCO_TERRA, mat_idx=M_SC, uv_top=UV_BR_CLEAN_CONC)
    # Flanking 2F balcony masonry wing walls + WATERTIGHT balcony ceiling soffit & enclosed upper attic fascia!
    # Roof underside at Z=3.82 is 7.054m (top 7.134m); at Z=2.70 is 7.380m (top 7.460m).
    for wx_u3 in (+3.80, +10.60):
        add_box_g(bm, (wx_u3, 5.34, +3.22), (0.30, 3.44, 1.20), UV_SC_STUCCO_TERRA, M_SC, skip_bottom=True)
    # QA-V0219-P1-01: Solid full-depth balcony ceiling soffit slab (Z=+2.45..+3.82, Y=6.80..7.09m: strictly < roof top 7.134m & > underside 7.054m!)
    add_tiled_box_x(bm, (u3_cx, 6.945, +3.135), (u3_w, 0.29, 1.37), n_bays_x=2, uv_front=UV_SC_STUCCO_TERRA, mat_idx=M_SC, uv_back=UV_SC_STUCCO_TERRA, uv_side=UV_SC_STUCCO_TERRA, uv_top=UV_BR_CLEAN_CONC, skip_bottom=False)
    # Solid upper attic closure wall directly above 2F recessed wall (Z=+2.45..+2.72, Y=7.02..7.43m <= roof top 7.460m!)
    add_tiled_box_x(bm, (u3_cx, 7.225, +2.585), (u3_w, 0.41, 0.27), n_bays_x=2, uv_front=UV_SC_STUCCO_TERRA, mat_idx=M_SC, uv_back=UV_SC_STUCCO_TERRA, skip_bottom=False)
    # Pitched Corrugated Blue-Grey Steel Roof w/ Overhanging Front Eaves (Y = 6.95..8.48 m)
    add_sloped_roof_z(bm, +3.60, +10.85, 6.95, +4.45, 8.48, -0.80, 0.08, UV_SC_BLUE_TIN, UV_ROOF_ZINC_CORR, UV_BR_DARK_STEEL, M_SC, n_bays_x=2)
    add_sloped_roof_z(bm, +3.60, +10.85, 8.48, -0.80, 6.95, -5.75, 0.08, UV_SC_BLUE_TIN, UV_ROOF_ZINC_CORR, UV_BR_DARK_STEEL, M_SC, n_bays_x=2)
    add_tri_g(bm, (+3.65, 7.02, -5.45), (+3.65, 7.02, +3.82), (+3.65, 8.46, -0.80), UV_SC_STUCCO_TERRA, M_SC)
    add_tri_g(bm, (+10.75, 7.02, +3.82), (+10.75, 7.02, -5.45), (+10.75, 8.46, -0.80), UV_SC_STUCCO_TERRA, M_SC)
    # AC condenser unit mounted on right-side balcony wing (skip hidden -X back face flush at X=+10.75)
    add_box_g(bm, (+10.90, 4.45, +1.80), (0.30, 0.65, 0.85), UV_SC_AC_FAN, M_SC, uv_side=UV_SC_AC_FAN, skip_left=True)

    bm.normal_update()
    obj = bm_to_object("Kit_VN_DinhQuan_TownShophouseRow", bm, mats, smooth=False)

    bev = tku.apply_bevel_weighted_normals(
        obj, width_m=0.018, angle_limit_deg=35.0,
        only_materials={"mat_dq_town_stucco_tin", "mat_dq_town_plinth_conc"},
        min_edge_len_m=0.55, max_edge_count=60,
    )
    ao = tku.bake_vertex_ao_and_dirt(obj, dirt_height_m=0.95, dirt_min=0.58, ao_samples=16, ao_dist_m=2.20, ao_strength=0.40)

    out_path = os.path.join(MODULAR_DIR, "kit_vn_dinhquan_town_shophouse_row.glb")
    res = tku.export_toe3_glb([obj], out_path, tex_uri_map=TEX_URI_MAP_S17)
    patch_glb_materials(
        out_path,
        {
            "mat_dq_town_stucco_tin": {"baseColorFactor": [0.83, 0.82, 0.80, 1.0], "roughnessFactor": 0.84, "metallicFactor": 0.04, "normalScale": 0.36},
            "mat_dq_town_tile_roof": {"baseColorFactor": [0.82, 0.80, 0.78, 1.0], "normalScale": 0.38},
            "mat_dq_town_plinth_conc": {"baseColorFactor": [0.80, 0.79, 0.77, 1.0], "normalScale": 0.35},
            "mat_dq_town_reflective_glass": {"baseColorFactor": [0.08, 0.16, 0.21, 1.0], "roughnessFactor": 0.09, "metallicFactor": 0.18},
        },
    )
    res["bytes"] = os.path.getsize(out_path)
    res["bevel"] = bev
    res["ao"] = ao
    print(f"  [TOWN_SHOPHOUSE_ROW] bev={bev} | ao={ao}")
    return res


# ===========================================================================
# 7. prop_vn_granite_roadside_boulder.glb (450 - 900 tris, ~6.4m x 5.0m x 5.4m, ground_y (-1.4, 0.05))
#    Matches Mapillary s04b_fwd.png:
#      +X face (Y = 0.35..2.25 m): conformal curved matte QCVN black-and-white diagonal chevron safety stripes!
#      -X face: 100% pure mossy weathered granodiorite boulder!
# ===========================================================================
def build_07_prop_vn_granite_roadside_boulder() -> dict:
    tku.clear_blender_scene()

    m_granite = tku.make_external_pbr_mat(
        "mat_roadside_granite",
        albedo_path="vn_dabachong_granite_albedo.jpg",
        normal_path="vn_dabachong_granite_normal.png",
        roughness=0.88,
        metallic=0.0,
        normal_strength=0.56,
    )
    # Matte painted QCVN diagonal warning stripes: weathered off-white (sRGB ~ 0.78 <= 0.82) & charcoal black (roughness >= 0.80!)
    m_chev_white = make_untextured_mat("mat_qcvn_chevron_white", (0.57, 0.56, 0.52), roughness=0.82, metallic=0.0)
    m_chev_black = make_untextured_mat("mat_qcvn_chevron_black", (0.032, 0.034, 0.036), roughness=0.84, metallic=0.0)

    mats = [m_granite, m_chev_white, m_chev_black]
    M_GRAN, M_CHW, M_CHB = 0, 1, 2

    bm = bmesh.new()

    # 1. Main Sculpted Roadside Granite Monolith (Broad, grounded, chunky ~6.4m W x 5.0m D x 5.2m H matching s04b_fwd.png!)
    def _roadside_profile(ny: float):
        # Broad grounded base (-1.20..+1.8m), steep smooth curving +X cliff cheek, sturdy domed granite top!
        if ny < -0.05:
            s = 1.0 + 0.16 * min(1.0, (-0.05 - ny) / 0.95)
        else:
            s = 1.0 - 0.16 * (max(0.0, ny) ** 1.65)
        return (s, 1.0, s * 0.98, 0.0, 0.0)

    ev_main = make_boulder_evaluator(
        center_g=(0.0, 1.72, 0.0),
        radii_g=(3.18, 3.05, 2.55),
        seed=74.2,
        noise_amp=0.075,
        cleavage_planes=[
            ( 0.95,  0.18,  0.06, 0.56, 0.14, "flatten"),  # Broad curving +X roadside cliff face (s04b_fwd.png!)
            (-0.62,  0.66, -0.25, 0.52, 0.15, "flatten"),  # Natural mossy weathered -X back slope
            (-0.30,  0.55,  0.70, 0.25, 0.09, "crease"),   # Diagonal natural granite crack on -X side
        ],
        profile_fn=_roadside_profile,
        tilt_z_deg=2.0,
        y_floor_clamp=-1.20,
    )
    add_sculpted_granite_boulder(bm, ev_main, subdiv=6, mat_idx=M_GRAN, uv_tile_m=3.4, uv_offset=(0.08, 0.0))

    # Secondary fused granite foot lobe on the -X / -Z natural mossy side (never touches +X chevron face!)
    ev_lobe = make_boulder_evaluator(
        center_g=(-2.05, 0.52, -1.00),
        radii_g=(1.55, 1.75, 1.48),
        seed=81.6,
        noise_amp=0.095,
        cleavage_planes=[(-0.60, 0.65, -0.35, 0.52, 0.15, "flatten")],
        y_floor_clamp=-1.20,
    )
    add_sculpted_granite_boulder(bm, ev_lobe, subdiv=3, mat_idx=M_GRAN, uv_tile_m=3.0, uv_offset=(0.45, 0.12))

    # 2. Smooth Analytical Conformal QCVN Black-and-White Diagonal Safety Warning Chevron Band on +X Face (Y = 0.35..2.25 m!)
    # Uses exact analytical boulder surface + smooth analytical outward normal * 0.052m (cleanly clears subdivided rock facets!)
    # with subtle 0.015m inward bevel taper at the outer left/right border so stripes hug the rock curve seamlessly!
    th_max = math.radians(38.0)
    y_lo, y_hi = 0.35, 2.25

    def _surface_smooth_at_theta_y(theta_rad: float, y_target: float) -> Vector:
        ct, st = math.cos(theta_rad), math.sin(theta_rad)
        lo, hi = -1.25, 1.15
        for _ in range(12):
            mid = 0.5 * (lo + hi)
            cp, sp = math.cos(mid), math.sin(mid)
            _gx, gy, _gz = ev_main(cp * ct, sp, cp * st)
            if gy < y_target:
                lo = mid
            else:
                hi = mid
        phi = 0.5 * (lo + hi)
        cp, sp = math.cos(phi), math.sin(phi)
        p = Vector(ev_main(cp * ct, sp, cp * st))
        eps = 0.015
        pt = Vector(ev_main(cp * math.cos(theta_rad + eps), sp, cp * math.sin(theta_rad + eps)))
        pp = Vector(ev_main(math.cos(phi + eps) * ct, math.sin(phi + eps), math.cos(phi + eps) * st))
        nrm = (pp - p).cross(pt - p)
        nrm = nrm.normalized() if nrm.length > 1e-6 else Vector((1.0, 0.0, 0.0))
        if nrm.x < 0.0:
            nrm = -nrm
        # Slight edge-hugging clearance (0.058m center -> 0.044m at outer +-38 deg border): 0 rock poke & 0 peeling!
        edge_t = min(1.0, abs(theta_rad) / max(1e-5, th_max))
        off_m = 0.058 - 0.014 * (edge_t * edge_t)
        p_out = p + nrm * off_m
        return tku.g2b(p_out.x, p_out.y, p_out.z)

    r_arc = 2.65
    diag_slope = 0.88   # ~41 deg diagonal warning stripes matching s04b_fwd.png!
    stripe_w = 0.36     # crisp 36 cm alternating black/white bands!

    k_min = -th_max * r_arc - diag_slope * y_hi
    k_max = +th_max * r_arc - diag_slope * y_lo
    n_stripes = int(math.ceil((k_max - k_min) / stripe_w))
    uv_layer = bm.loops.layers.uv.verify()

    n_v_sub = 3
    y_cuts = [y_lo + (y_hi - y_lo) * (j / float(n_v_sub)) for j in range(n_v_sub + 1)]
    n_t_sub = 6
    th_cuts = [-th_max + 2.0 * th_max * (i / float(n_t_sub)) for i in range(n_t_sub + 1)]

    def _clip_poly_halfplane(poly, a_c: float, b_c: float, c_lim: float, keep_le: bool = True):
        """Clip 2D (theta, y) convex polygon against a_c*theta + b_c*y <= c_lim (or >=)."""
        if not poly:
            return []
        out = []
        m = len(poly)
        for i in range(m):
            p1 = poly[i]
            p2 = poly[(i + 1) % m]
            v1 = a_c * p1[0] + b_c * p1[1] - c_lim
            v2 = a_c * p2[0] + b_c * p2[1] - c_lim
            in1 = (v1 <= 1e-7) if keep_le else (v1 >= -1e-7)
            in2 = (v2 <= 1e-7) if keep_le else (v2 >= -1e-7)
            if in1:
                out.append(p1)
            if in1 != in2:
                denom = v1 - v2
                t = v1 / denom if abs(denom) > 1e-9 else 0.5
                out.append((p1[0] + (p2[0] - p1[0]) * t, p1[1] + (p2[1] - p1[1]) * t))
        return out

    for si in range(n_stripes):
        k0 = k_min + si * stripe_w
        k1 = k0 + stripe_w
        mat_s = M_CHW if (si % 2 == 0) else M_CHB
        for j in range(n_v_sub):
            ya, yb = y_cuts[j], y_cuts[j + 1]
            for i in range(n_t_sub):
                ta, tb = th_cuts[i], th_cuts[i + 1]
                cell = [(ta, ya), (ta, yb), (tb, yb), (tb, ya)]
                cell = _clip_poly_halfplane(cell, r_arc, -diag_slope, k0, keep_le=False)
                cell = _clip_poly_halfplane(cell, r_arc, -diag_slope, k1, keep_le=True)
                if len(cell) < 3:
                    continue
                pts_b = [_surface_smooth_at_theta_y(th_v, y_v) for (th_v, y_v) in cell]
                clean_pts = [pts_b[0]]
                for pt in pts_b[1:]:
                    if (pt - clean_pts[-1]).length > 0.015:
                        clean_pts.append(pt)
                if len(clean_pts) >= 3 and (clean_pts[-1] - clean_pts[0]).length <= 0.015:
                    clean_pts.pop()
                if len(clean_pts) < 3:
                    continue
                bvs = [bm.verts.new(p) for p in clean_pts]
                for ti in range(1, len(bvs) - 1):
                    try:
                        f = bm.faces.new((bvs[0], bvs[ti], bvs[ti + 1]))
                        f.material_index = mat_s
                        for lp in f.loops:
                            lp[uv_layer].uv = (0.5, 0.5)
                    except ValueError:
                        pass

    bm.normal_update()
    obj = bm_to_object("Prop_VN_GraniteRoadsideBoulder", bm, mats, smooth=True)
    apply_smooth_rock_normals(obj, smooth_angle_deg=68.0)

    # Bake realistic road-dust foot grime + boulder crevice AO across both granite and painted chevron band!
    ao = tku.bake_vertex_ao_and_dirt(
        obj,
        dirt_height_m=1.10,
        dirt_min=0.56,
        ao_samples=16,
        ao_dist_m=2.40,
        ao_strength=0.44,
        ground_dirt_tint=(0.90, 0.85, 0.76),
    )

    out_path = os.path.join(PROPS_DIR, "prop_vn_granite_roadside_boulder.glb")
    res = tku.export_toe3_glb([obj], out_path, tex_uri_map=TEX_URI_MAP_S17)
    patch_glb_materials(
        out_path,
        {
            "mat_roadside_granite": {
                "baseColorFactor": [0.65, 0.61, 0.55, 1.0],
                "roughnessFactor": 0.89,
                "metallicFactor": 0.0,
                "normalScale": 0.56,
            },
            "mat_qcvn_chevron_white": {
                "baseColorFactor": [0.56, 0.55, 0.50, 1.0],
                "roughnessFactor": 0.82,
                "metallicFactor": 0.0,
            },
            "mat_qcvn_chevron_black": {
                "baseColorFactor": [0.032, 0.034, 0.036, 1.0],
                "roughnessFactor": 0.84,
                "metallicFactor": 0.0,
            },
        },
    )
    res["bytes"] = os.path.getsize(out_path)
    res["ao"] = ao
    print(f"  [ROADSIDE_BOULDER] ao={ao}")
    return res


# ===========================================================================
# CYCLES 1920x1080 QA STUDIO CONTACT SHEET (ALL 7 NEW STAGE-17 GLBs + DUAL CHEVRON/MOSSY VIEW!)
# ===========================================================================
def render_qa_contact_sheet(out_png: str) -> None:
    """Re-import all 7 Stage-17 GLBs and render crisp 4x2 1920x1080 Cycles studio sheet."""
    entries = [
        {"path": os.path.join(HEROES_DIR,  "hero_dabachong_three_boulders.glb"),        "az": -48.0, "el": 11.0, "dist": 1.38, "floor_z": -0.02, "ground": (0.28, 0.16, 0.10), "rough": 0.90},
        {"path": os.path.join(MODULAR_DIR, "kit_vn_granite_boulder_cluster.glb"),       "az": -52.0, "el": 16.0, "dist": 1.42, "floor_z": -0.02, "ground": (0.26, 0.17, 0.10), "rough": 0.90},
        {"path": os.path.join(HEROES_DIR,  "hero_dabachong_park_gate.glb"),             "az": -65.0, "el": 14.0, "dist": 1.35, "floor_z": -0.02, "ground": (0.22, 0.21, 0.19), "rough": 0.88},
        {"path": os.path.join(PROPS_DIR,   "prop_vn_granite_roadside_boulder.glb"),     "az": -12.0, "el": 14.0, "dist": 1.42, "floor_z": -0.02, "ground": (0.16, 0.16, 0.17), "rough": 0.86},
        {"path": os.path.join(HEROES_DIR,  "hero_dinhquan_repair_garage.glb"),          "az": -68.0, "el": 13.0, "dist": 1.44, "floor_z": -0.02, "ground": (0.20, 0.20, 0.19), "rough": 0.86},
        {"path": os.path.join(HEROES_DIR,  "hero_dinhquan_market_hall.glb"),            "az": -58.0, "el": 15.0, "dist": 1.44, "floor_z": -0.02, "ground": (0.21, 0.20, 0.18), "rough": 0.88},
        {"path": os.path.join(MODULAR_DIR, "kit_vn_dinhquan_town_shophouse_row.glb"),   "az": -62.0, "el": 14.0, "dist": 1.36, "floor_z": -0.02, "ground": (0.18, 0.18, 0.18), "rough": 0.86},
        {"path": os.path.join(PROPS_DIR,   "prop_vn_granite_roadside_boulder.glb"),     "az": 165.0, "el": 14.0, "dist": 1.42, "floor_z": -0.02, "ground": (0.24, 0.16, 0.10), "rough": 0.90},
    ]

    tile_w, tile_h = 480, 540
    cols, rows = 4, 2
    canvas = np.zeros((rows * tile_h, cols * tile_w, 4), dtype=np.float32)

    tmp_dir = tempfile.mkdtemp(prefix="bsvn_s17_qa_")
    try:
        for idx, ent in enumerate(entries):
            tku.clear_blender_scene()
            scene = bpy.context.scene
            scene.render.engine = "CYCLES"
            scene.cycles.device = "CPU"
            scene.cycles.samples = 24
            scene.cycles.use_denoising = True
            scene.cycles.transparent_max_bounces = 8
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

            if scene.world is None:
                scene.world = bpy.data.worlds.new("QA_World")
            if scene.world.node_tree is None:
                scene.world.use_nodes = True
            wnt = scene.world.node_tree
            wnt.nodes.clear()
            w_out = wnt.nodes.new("ShaderNodeOutputWorld")
            w_bg = wnt.nodes.new("ShaderNodeBackground")
            w_bg.inputs["Strength"].default_value = 0.85
            w_sky = wnt.nodes.new("ShaderNodeTexSky")
            try:
                w_sky.sky_type = "SINGLE_SCATTERING"
            except Exception:
                w_sky.sky_type = "PREETHAM"
            if hasattr(w_sky, "sun_disc"):
                w_sky.sun_disc = False
            if hasattr(w_sky, "sun_elevation"):
                w_sky.sun_elevation = math.radians(38.0)
            if hasattr(w_sky, "sun_rotation"):
                w_sky.sun_rotation = math.radians(32.0)
            wnt.links.new(w_sky.outputs["Color"], w_bg.inputs["Color"])
            wnt.links.new(w_bg.outputs["Background"], w_out.inputs["Surface"])

            bpy.ops.import_scene.gltf(filepath=ent["path"])
            imp_meshes = [o for o in bpy.data.objects if o.type == "MESH"]

            # Enforce TRUE Godot Forward Mobile Backface Culling in Cycles preview!
            # Any accidentally inverted face turns transparent immediately so QA catches it before Vulkan!
            for mat in bpy.data.materials:
                if mat.node_tree is None:
                    continue
                nt_m = mat.node_tree
                out_n = next((n for n in nt_m.nodes if n.type == "OUTPUT_MATERIAL"), None)
                if out_n is None or not out_n.inputs["Surface"].is_linked:
                    continue
                src_sock = out_n.inputs["Surface"].links[0].from_socket
                for lk in list(out_n.inputs["Surface"].links):
                    nt_m.links.remove(lk)
                geom_n = nt_m.nodes.new("ShaderNodeNewGeometry")
                trans_n = nt_m.nodes.new("ShaderNodeBsdfTransparent")
                mix_n = nt_m.nodes.new("ShaderNodeMixShader")
                nt_m.links.new(geom_n.outputs["Backfacing"], mix_n.inputs["Fac"])
                nt_m.links.new(src_sock, mix_n.inputs[1])
                nt_m.links.new(trans_n.outputs["BSDF"], mix_n.inputs[2])
                nt_m.links.new(mix_n.outputs["Shader"], out_n.inputs["Surface"])

            xs, ys, zs = [], [], []
            for o in imp_meshes:
                for v in o.data.vertices:
                    wc = o.matrix_world @ v.co
                    xs.append(wc.x)
                    ys.append(wc.y)
                    zs.append(wc.z)
            cx = 0.5 * (min(xs) + max(xs))
            cy = 0.5 * (min(ys) + max(ys))
            z_lo = max(min(zs), ent["floor_z"])
            cz = 0.5 * (z_lo + max(zs))
            span = max(max(xs) - min(xs), max(ys) - min(ys), max(zs) - z_lo)

            bpy.ops.mesh.primitive_plane_add(size=max(100.0, span * 6.0), location=(cx, cy, ent["floor_z"]))
            floor = bpy.context.active_object
            fmat = bpy.data.materials.new("QA_Floor")
            if fmat.node_tree is None:
                fmat.use_nodes = True
            fbsdf = fmat.node_tree.nodes.get("Principled BSDF")
            gcol = ent["ground"]
            fbsdf.inputs["Base Color"].default_value = (gcol[0], gcol[1], gcol[2], 1.0)
            fbsdf.inputs["Roughness"].default_value = ent["rough"]
            floor.data.materials.append(fmat)

            sun_d = bpy.data.lights.new("QA_Sun", type="SUN")
            sun_d.energy = 3.2
            sun_d.angle = math.radians(1.8)
            sun_d.color = (1.0, 0.96, 0.90)
            sun_o = bpy.data.objects.new("QA_Sun", sun_d)
            bpy.context.collection.objects.link(sun_o)
            # Rotate key sun toward camera side on back-face preview tile 7 so mossy granite is sunlit cleanly!
            sun_yaw = 140.0 if idx == 7 else -35.0
            sun_o.rotation_euler = Euler((math.radians(46.0), math.radians(12.0), math.radians(sun_yaw)), "XYZ")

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
        out_img = bpy.data.images.new("QA_S17_ContactSheet", width=cols * tile_w, height=rows * tile_h, alpha=True)
        out_img.pixels.foreach_set(canvas.ravel())
        out_img.filepath_raw = out_png
        out_img.file_format = "PNG"
        out_img.save()
        bpy.data.images.remove(out_img)
        print(f"[QA SHEET] Saved 1920x1080 Cycles contact sheet -> {out_png}")
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)


# ===========================================================================
# MATHEMATICAL GLTF BACKFACE-CULLING & OUTWARD WINDING AUDIT (ALL 7 GLBs!)
# ===========================================================================
def _read_glb_tris_with_mats(glb_path: str):
    """Read binary GLB triangles as list of (v0, v1, v2, mat_name) in Godot metric space."""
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


def audit_stage17_outward_normals(results: list) -> None:
    """Mathematically verify Godot Forward Mobile backface-culling outward winding on ALL 7 exported GLBs."""
    print("\n=== BACKFACE-CULLING & OUTWARD WINDING AUDIT (Godot Hardware Winding Check) ===")
    for r in results:
        glb_path = r["path"]
        fname = os.path.basename(glb_path)
        tris = _read_glb_tris_with_mats(glb_path)
        bad = []

        # 1. Closed boulder shells: verify strictly positive signed volume (100% outward!)
        if fname in ("hero_dabachong_three_boulders.glb", "kit_vn_granite_boulder_cluster.glb", "prop_vn_granite_roadside_boulder.glb"):
            vol6 = 0.0
            chev_cnt = 0
            for (v0, v1, v2, mname) in tris:
                n = (v1 - v0).cross(v2 - v0)
                if "chevron" in mname:
                    chev_cnt += 1
                    cen_c = (v0 + v1 + v2) / 3.0
                    rad_out = (cen_c - Vector((0.0, 1.72, 0.0))).normalized()
                    if n.length > 1e-6 and n.normalized().dot(rad_out) < 0.50:
                        bad.append(f"inverted chevron tri normal={tuple(round(c,3) for c in n.normalized())} rad={tuple(round(c,3) for c in rad_out)}")
                else:
                    vol6 += v0.dot(v1.cross(v2))
            if vol6 <= 0.0:
                bad.append(f"boulder signed volume <= 0 ({vol6/6.0:.2f} m^3)")
            assert not bad, f"[WINDING FAIL] {fname}: {bad[:8]}"
            print(f"  [WINDING PASS] {fname:42s} | rock_vol={vol6/6.0:8.1f} m^3 | chevron_tris={chev_cnt} | inverted=0")
            continue

        # 2. Architectural GLBs: verify exterior walls, glass panes, gable ends, and roof slabs face strictly OUTWARD!
        glass_checked = 0
        wall_checked = 0
        roof_up_cnt = 0
        roof_dn_cnt = 0
        for (v0, v1, v2, mname) in tris:
            n_raw = (v1 - v0).cross(v2 - v0)
            if n_raw.length < 1e-6:
                continue
            n = n_raw.normalized()
            cen = (v0 + v1 + v2) / 3.0

            # Verify ALL reflective glass panes face strictly OUTWARD away from their wing/building center!
            if "glass" in mname:
                glass_checked += 1
                if fname == "kit_vn_dinhquan_town_shophouse_row.glb":
                    if abs(cen.z - 2.44) < 0.25 or abs(cen.z - 2.54) < 0.25 or abs(cen.z - 3.50) < 0.25:
                        if n.z < 0.85:
                            bad.append(f"shophouse +Z glass inverted at {tuple(round(c,2) for c in cen)} n={tuple(round(c,2) for c in n)}")
                    elif abs(cen.z - (-5.30)) < 0.25:
                        if n.z > -0.85:
                            bad.append(f"shophouse -Z glass inverted at {tuple(round(c,2) for c in cen)} n={tuple(round(c,2) for c in n)}")
                    elif cen.x < -10.3:
                        if n.x > -0.85:
                            bad.append(f"shophouse -X glass inverted at {tuple(round(c,2) for c in cen)} n={tuple(round(c,2) for c in n)}")
                    elif cen.x > 10.3:
                        if n.x < 0.85:
                            bad.append(f"shophouse +X glass inverted at {tuple(round(c,2) for c in cen)} n={tuple(round(c,2) for c in n)}")
                elif fname == "hero_dinhquan_repair_garage.glb":
                    if abs(cen.z - 6.19) < 0.25 and n.z < 0.85:
                        bad.append(f"garage +Z glass inverted n={tuple(round(c,2) for c in n)}")
                    elif abs(cen.z - (-6.19)) < 0.25 and n.z > -0.85:
                        bad.append(f"garage -Z glass inverted n={tuple(round(c,2) for c in n)}")
                    elif abs(cen.x - (-5.57)) < 0.25 and n.x < 0.85:
                        bad.append(f"garage bay +X glass inverted n={tuple(round(c,2) for c in n)}")
                    elif abs(cen.x - (-9.80)) < 0.25 and n.x > -0.85:
                        bad.append(f"garage outer -X glass inverted n={tuple(round(c,2) for c in n)}")
                    elif abs(cen.x - 9.77) < 0.25 and n.x < 0.85:
                        bad.append(f"garage east +X glass inverted n={tuple(round(c,2) for c in n)}")
                elif fname == "hero_dinhquan_market_hall.glb":
                    if abs(cen.z - 6.94) < 0.25 and n.z < 0.85:
                        bad.append(f"market +Z office glass inverted n={tuple(round(c,2) for c in n)}")
                    elif abs(cen.x - (-12.04)) < 0.25 and n.x > -0.85:
                        bad.append(f"market -X office glass inverted n={tuple(round(c,2) for c in n)}")

            # Verify exterior walls & gables on exact outer planes of shophouse row / market / garage / park gate!
            if fname == "kit_vn_dinhquan_town_shophouse_row.glb":
                # Outer left (-10.75) & right (+10.75) main walls (above plinth Y>0.1)
                if cen.y > 0.2 and abs(n.x) > 0.85:
                    if abs(cen.x - (-10.75)) < 0.03:
                        wall_checked += 1
                        if n.x > 0.0:
                            bad.append(f"shophouse outer -X wall inverted at {tuple(round(c,2) for c in cen)}")
                    elif abs(cen.x - (+10.75)) < 0.03:
                        wall_checked += 1
                        if n.x < 0.0:
                            bad.append(f"shophouse outer +X wall inverted at {tuple(round(c,2) for c in cen)}")
                # Front street facades (+3.65, +2.60, +2.70) & rear wall (-5.45)
                if cen.y > 0.2 and abs(n.z) > 0.85:
                    if abs(cen.z - (-5.45)) < 0.03:
                        wall_checked += 1
                        if n.z > 0.0:
                            bad.append(f"shophouse rear -Z wall inverted at {tuple(round(c,2) for c in cen)}")
                    elif abs(cen.z - 3.65) < 0.005 and (-10.75 < cen.x < 10.75) and not (cen.y > 5.75):
                        wall_checked += 1
                        if n.z < 0.0:
                            bad.append(f"shophouse front +Z wall inverted at {tuple(round(c,2) for c in cen)}")
                    elif abs(cen.z - 2.60) < 0.005 and (-10.75 < cen.x < -3.55) and cen.y > 3.70:
                        wall_checked += 1
                        if n.z < 0.0:
                            bad.append(f"shophouse U1 2F +Z wall inverted at {tuple(round(c,2) for c in cen)}")
                    elif abs(cen.z - 2.70) < 0.005 and (3.65 < cen.x < 10.75) and cen.y > 3.65:
                        wall_checked += 1
                        if n.z < 0.0:
                            bad.append(f"shophouse U3 2F +Z wall inverted at {tuple(round(c,2) for c in cen)}")
                # Sloped roof top vs underside normal balance (0.65 < |n.y| < 0.99 isolates roof slopes from flat beams!)
                if cen.y > 6.50 and 0.65 < abs(n.y) < 0.99:
                    if n.y > 0.0:
                        roof_up_cnt += 1
                    else:
                        roof_dn_cnt += 1
            elif fname == "hero_dinhquan_market_hall.glb":
                if cen.y > 4.25 and 0.65 < abs(n.y) < 0.99:
                    if n.y > 0.0:
                        roof_up_cnt += 1
                    else:
                        roof_dn_cnt += 1
                if cen.y > 7.00 and abs(n.x) > 0.85:
                    if abs(cen.x - (-11.40)) < 0.03:
                        wall_checked += 1
                        if n.x > 0.0:
                            bad.append(f"market left clerestory gable inverted at {tuple(round(c,2) for c in cen)}")
                    elif abs(cen.x - (+11.40)) < 0.03:
                        wall_checked += 1
                        if n.x < 0.0:
                            bad.append(f"market right clerestory gable inverted at {tuple(round(c,2) for c in cen)}")
            elif fname == "hero_dabachong_park_gate.glb":
                if cen.y > 0.2 and abs(n.z) > 0.85:
                    if abs(cen.z - 0.66) < 0.02 and abs(cen.x) < 1.20:
                        wall_checked += 1
                        if n.z < 0.0:
                            bad.append(f"park gate +Z plaque inverted at {tuple(round(c,2) for c in cen)}")
                    elif abs(cen.z - 0.52) < 0.02 and abs(cen.x) > 2.9:
                        wall_checked += 1
                        if n.z < 0.0:
                            bad.append(f"park gate +Z fence wall inverted at {tuple(round(c,2) for c in cen)}")
            elif fname == "hero_dinhquan_repair_garage.glb":
                if cen.y > 0.2 and cen.y < 5.75 and abs(n.x) > 0.85:
                    if abs(cen.x - (-5.42)) < 0.02 and not (cen.y < 3.0 and -4.2 < cen.z < -1.4):
                        wall_checked += 1
                        if n.x < 0.0:
                            bad.append(f"garage bay-facing +X office wall inverted at {tuple(round(c,2) for c in cen)}")
                    elif abs(cen.x - (-9.95)) < 0.02:
                        wall_checked += 1
                        if n.x > 0.0:
                            bad.append(f"garage outer -X office wall inverted at {tuple(round(c,2) for c in cen)}")
                    elif abs(cen.x - 9.91) < 0.02 and cen.y > 2.55:
                        wall_checked += 1
                        if n.x < 0.0:
                            bad.append(f"garage outer +X clerestory wall inverted at {tuple(round(c,2) for c in cen)}")
                    elif abs(cen.x - 9.65) < 0.02 and cen.y > 2.55:
                        wall_checked += 1
                        if n.x > 0.0:
                            bad.append(f"garage inner -X east wall inverted at {tuple(round(c,2) for c in cen)}")
                if cen.y > 6.05 and 0.65 < abs(n.y) < 0.99:
                    if n.y > 0.0:
                        roof_up_cnt += 1
                    else:
                        roof_dn_cnt += 1

        if roof_up_cnt > 0 and roof_dn_cnt > 0 and abs(roof_up_cnt - roof_dn_cnt) > max(12, int(0.45 * max(roof_up_cnt, roof_dn_cnt))):
            bad.append(f"roof top/bottom normal imbalance up={roof_up_cnt} dn={roof_dn_cnt}")
        assert not bad, f"[WINDING FAIL] {fname}: {len(bad)} error(s): {bad[:8]}"
        print(
            f"  [WINDING PASS] {fname:42s} | wall_tris={wall_checked:3d} | glass_tris={glass_checked:2d} | "
            f"roof_up/dn={roof_up_cnt}/{roof_dn_cnt} | inverted=0"
        )


def render_shophouse_balcony_upward_qa(out_png: str) -> None:
    """Render a low street-level upward-angle backface-culled Cycles shot of kit_vn_dinhquan_town_shophouse_row.glb
    replicating Pillar 2's ex07_dinhquan_shophouse_balcony_defect_day.png angle to prove ZERO sky slivers!"""
    tku.clear_blender_scene()
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = 32
    scene.cycles.use_denoising = True
    scene.cycles.transparent_max_bounces = 8
    scene.render.resolution_x = 1280
    scene.render.resolution_y = 720
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGBA"
    scene.view_settings.view_transform = "AgX"

    if scene.world is None:
        scene.world = bpy.data.worlds.new("QA_SkyWorld")
    if scene.world.node_tree is None:
        scene.world.use_nodes = True
    wnt = scene.world.node_tree
    wnt.nodes.clear()
    w_out = wnt.nodes.new("ShaderNodeOutputWorld")
    w_bg = wnt.nodes.new("ShaderNodeBackground")
    # Bright cyan-blue sky backdrop so ANY 1-pixel attic/soffit sky leak glows unmistakably!
    w_bg.inputs["Color"].default_value = (0.20, 0.58, 0.95, 1.0)
    w_bg.inputs["Strength"].default_value = 1.60
    wnt.links.new(w_bg.outputs["Background"], w_out.inputs["Surface"])

    glb_fp = os.path.join(MODULAR_DIR, "kit_vn_dinhquan_town_shophouse_row.glb")
    bpy.ops.import_scene.gltf(filepath=glb_fp)

    # TRUE Godot Forward Mobile Backface Culling!
    for mat in bpy.data.materials:
        if mat.node_tree is None:
            continue
        nt_m = mat.node_tree
        out_n = next((n for n in nt_m.nodes if n.type == "OUTPUT_MATERIAL"), None)
        if out_n is None or not out_n.inputs["Surface"].is_linked:
            continue
        src_sock = out_n.inputs["Surface"].links[0].from_socket
        for lk in list(out_n.inputs["Surface"].links):
            nt_m.links.remove(lk)
        geom_n = nt_m.nodes.new("ShaderNodeNewGeometry")
        trans_n = nt_m.nodes.new("ShaderNodeBsdfTransparent")
        mix_n = nt_m.nodes.new("ShaderNodeMixShader")
        nt_m.links.new(geom_n.outputs["Backfacing"], mix_n.inputs["Fac"])
        nt_m.links.new(src_sock, mix_n.inputs[1])
        nt_m.links.new(trans_n.outputs["BSDF"], mix_n.inputs[2])
        nt_m.links.new(mix_n.outputs["Shader"], out_n.inputs["Surface"])

    bpy.ops.mesh.primitive_plane_add(size=120.0, location=(0.0, 0.0, 0.0))
    floor = bpy.context.active_object
    fmat = bpy.data.materials.new("QA_Street")
    if fmat.node_tree is None:
        fmat.use_nodes = True
    fbsdf = fmat.node_tree.nodes.get("Principled BSDF")
    fbsdf.inputs["Base Color"].default_value = (0.16, 0.16, 0.16, 1.0)
    fbsdf.inputs["Roughness"].default_value = 0.88
    floor.data.materials.append(fmat)

    sun_d = bpy.data.lights.new("QA_Sun", type="SUN")
    sun_d.energy = 3.6
    sun_d.angle = math.radians(1.5)
    sun_d.color = (1.0, 0.96, 0.90)
    sun_o = bpy.data.objects.new("QA_Sun", sun_d)
    bpy.context.collection.objects.link(sun_o)
    sun_o.rotation_euler = Euler((math.radians(48.0), math.radians(12.0), math.radians(-30.0)), "XYZ")

    # Street-level upward sightline (Godot (X=+4.0, Y=2.0, Z=+17.5) -> looking UP at (0.0, 5.4, 3.0)!)
    # In Blender coords: g2b(gx, gy, gz) = (gx, -gz, gy)
    cam_d = bpy.data.cameras.new("QA_UpCam")
    cam_d.lens = 36.0
    cam_o = bpy.data.objects.new("QA_UpCam", cam_d)
    bpy.context.collection.objects.link(cam_o)
    scene.camera = cam_o
    cam_pos = tku.g2b(+3.5, 1.9, +17.2)
    target = tku.g2b(+0.2, 5.5, +3.0)
    cam_o.location = cam_pos
    cam_o.rotation_euler = (target - cam_pos).to_track_quat("-Z", "Y").to_euler()

    os.makedirs(os.path.dirname(out_png), exist_ok=True)
    scene.render.filepath = out_png
    bpy.ops.render.render(write_still=True)
    print(f"[QA BALCONY UPWARD CHECK] Saved 1280x720 backface-culled upward shot -> {out_png}")


# ===========================================================================
# MAIN ENTRYPOINT
# ===========================================================================
def main() -> int:
    only_shophouse = "--only-shophouse" in sys.argv
    if only_shophouse:
        print("=== SURGICAL REBUILD: kit_vn_dinhquan_town_shophouse_row.glb (QA-V0219-P1-01) ===")
        res_sh = build_06_kit_vn_dinhquan_town_shophouse_row()
        tku.clear_blender_scene()
        audit_stage17_outward_normals([res_sh])
        balcony_qa_png = os.path.join(tku.QA_DIR, "s17_shophouse_balcony_fix_qa.png")
        render_shophouse_balcony_upward_qa(balcony_qa_png)
        return 0

    print("=== BUILDING STAGE 17 (v0.2.19 — seg_03_ql20_langa Km 03: Da Ba Chong & TT. Dinh Quan) (+7 GLBs) ===")
    results = [
        build_01_hero_dabachong_three_boulders(),
        build_02_kit_vn_granite_boulder_cluster(),
        build_03_hero_dabachong_park_gate(),
        build_04_hero_dinhquan_repair_garage(),
        build_05_hero_dinhquan_market_hall(),
        build_06_kit_vn_dinhquan_town_shophouse_row(),
        build_07_prop_vn_granite_roadside_boulder(),
    ]
    tku.clear_blender_scene()

    audit_stage17_outward_normals(results)

    tot_tris = sum(r["tris"] for r in results)
    tot_kb = sum(r["bytes"] for r in results) / 1024.0
    print(f"\n=== STAGE 17 SUMMARY: 7/7 GLBs | Total Tris={tot_tris:,d} | Disk={tot_kb:.1f} KB ({tot_kb/1024:.2f} MB) ===")
    for r in results:
        ax, ay, az = r["aabb"]["x"], r["aabb"]["y"], r["aabb"]["z"]
        print(
            f"  {os.path.basename(r['path']):42s} | tris={r['tris']:4d} | {r['bytes']/1024:5.1f} KB | "
            f"W={ax[1]-ax[0]:5.2f} H={ay[1]-ay[0]:5.2f} D={az[1]-az[0]:5.2f} | "
            f"X={ax} Y={ay} Z={az} | COLOR_0={r['color_0_luma']}"
        )

    if "--skip-qa-render" not in sys.argv:
        render_qa_contact_sheet(QA_SHEET_PATH)

    return 0


if __name__ == "__main__":
    sys.exit(main())
