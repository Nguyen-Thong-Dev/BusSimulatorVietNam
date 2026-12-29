#!/usr/bin/env python3
"""Stage 17 (v0.2.19 - v0.2.20 BSVN-040 — seg_03_ql20_langa Km 03: Da Ba Chong & TT. Dinh Quan)
Blender 5.3 Asset Kit Builder (8 GLBs, binds upgraded 1024x1024 macro granite albedo + 512x512 bilateral normal).

Authority: ADR-0008 Rev 6.1-6.5 & ADR-0006 (100% original IP, 0 real brands, 0 political/religious symbols).
Runs headless in Blender 5.3 CLI:
  "C:\\Program Files\\Blender Foundation\\Blender 5.3\\blender.exe" --background --python ^
      tools/blender/world_vn/build_seg03_km03_dabachong_kit.py -- --granite-only

Deliverables (8 Stage-17 GLBs, external ../textures/ URIs, Rev 6.2/6.4/6.5 calibrated):
  1. assets/world_vn/heroes/hero_dabachong_three_boulders.glb          (2,400 - 3,800 tris, ~34m x 22m x 29.5m)
  2. assets/world_vn/modular/kit_vn_granite_boulder_cluster.glb        (1,200 - 2,200 tris, ~26m x 18m x 15.5m)
  3. assets/world_vn/heroes/hero_dabachong_park_gate.glb               (700 - 1,500 tris, ~18m x 3.2m x 4.2m)
  4. assets/world_vn/heroes/hero_dinhquan_repair_garage.glb            (1,600 - 3,200 tris, 20m x 13.5m x 7.5m, clear>=10.6x5.95m)
  5. assets/world_vn/heroes/hero_dinhquan_market_hall.glb              (1,800 - 3,400 tris, 26m x 16m x 8.4m)
  6. assets/world_vn/modular/kit_vn_dinhquan_town_shophouse_row.glb    (1,600 - 3,200 tris, 21.5m x 11.5m x 8.8m)
  7. assets/world_vn/props/prop_vn_granite_roadside_boulder.glb        (800 - 1,600 tris, ~11.2m Z x 6.4m X x 6.2m H, pure granite)
  8. assets/world_vn/heroes/hero_dabachong_chevron_cliff.glb           (1,200 - 2,200 tris, ~13.5m Z x 7.6m X x 9.2m H, -X QCVN chevron)

Plus 1920x1080 Cycles backface-culled QA studio contact sheets at:
  _staging/world_vn_qa/v0220_dabachong_sculpt_qa.png (--granite-only)
  _staging/world_vn_qa/seg03_km03_dabachong_kit_qa.png (full build)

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
from mathutils.bvhtree import BVHTree

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
if SCRIPT_DIR not in sys.path:
    sys.path.insert(0, SCRIPT_DIR)

import toe3_kit_utils as tku

HEROES_DIR = os.path.join(tku.WORLD_VN_DIR, "heroes")
MODULAR_DIR = tku.MODULAR_DIR
PROPS_DIR = os.path.join(tku.WORLD_VN_DIR, "props")
QA_SHEET_PATH = os.path.join(tku.QA_DIR, "seg03_km03_dabachong_kit_qa.png")
V0220_GRANITE_QA_PATH = os.path.join(tku.QA_DIR, "v0220_dabachong_sculpt_qa.png")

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
    """Deterministic multi-octave angular granodiorite exfoliation & ridged facet field in [-1..+1]."""
    s = float(seed) * 1.91
    # Macro asymmetric plutonic block displacement
    v1 = (
        0.46 * math.sin(1.65 * nx + 0.90 * ny - 1.15 * nz + s)
        + 0.34 * math.cos(-1.15 * nx + 1.50 * ny + 1.30 * nz + s * 1.37)
        + 0.28 * math.sin(1.05 * nx - 1.30 * ny + 1.60 * nz - s * 0.83)
    )
    # Ridged angular fracture facets (breaks balloon roundness into real granodiorite shoulders)
    r1 = 1.0 - 2.0 * abs(math.sin(2.45 * nx - 1.55 * ny + 2.15 * nz + s * 1.73))
    r2 = 1.0 - 2.0 * abs(math.cos(3.10 * nx + 2.35 * ny - 1.85 * nz - s * 1.49))
    v2 = 0.56 * r1 + 0.44 * r2
    # Crisp micro rock crags
    v3 = 0.24 * (1.0 - 2.0 * abs(math.sin(5.10 * nx - 3.90 * ny + 4.45 * nz + s * 2.91)))
    return 0.48 * v1 + 0.36 * v2 + 0.16 * v3


def _granite_cleavage_delta(nx: float, ny: float, nz: float, planes) -> float:
    """Strong planar exfoliation slab cuts, diagonal fracture trenches & rock-shelf steps.

    - flatten: C1-bevelled planar slab truncation (strength 0.22..0.38 yields bold authentic granite facets
      with broad natural weathered bevel shoulders, never balloons and never razor-sharp CG boxes!).
    - crease:  Sharp physical granite fracture trench (strength 0.14..0.26 indents real rock clefts!).
    - step:    Geological exfoliation shelf step (slabs peeling back across a diagonal fissure).
    - bulge:   Muscular rock shoulder buttress.
    """
    delta = 0.0
    if not planes:
        return 0.0
    for (px, py, pz, off, strength, mode) in planes:
        pln = math.sqrt(px * px + py * py + pz * pz)
        if pln < 1e-6:
            continue
        d = (nx * px + ny * py + nz * pz) / pln
        if mode == "flatten":
            # Broad C1 quadratic bevel across [off - b .. off + b], transitioning into true planar cut!
            b = 0.14
            u = d - off
            if u > -b:
                if u >= b:
                    ex = u
                else:
                    t = (u + b) / (2.0 * b)
                    ex = b * t * t
                r_flat = ex / max(0.28, off + ex)
                factor = min(0.95, float(strength) * 2.35)
                delta -= factor * r_flat
        elif mode == "crease":
            w = 0.13
            dist = abs(d - off)
            if dist < w:
                t = 1.0 - dist / w
                delta -= float(strength) * (t ** 1.65)
        elif mode == "step":
            # Diagonal exfoliation flake step: inward ledge above off + crisp cleft right along the lip
            hw = 0.085
            if d > off - hw:
                t_s = min(1.0, max(0.0, (d - (off - hw)) / (2.0 * hw)))
                sm = t_s * t_s * (3.0 - 2.0 * t_s)
                delta -= float(strength) * 0.62 * sm
            dist = abs(d - off)
            if dist < 0.10:
                tc = 1.0 - dist / 0.10
                delta -= float(strength) * 0.48 * (tc ** 1.70)
        elif mode == "bulge":
            if d > off:
                delta += float(strength) * ((d - off) ** 1.15)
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
        disp = max(0.46, min(1.38, disp))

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
    uv_tile_m: float = 6.8,
    uv_offset=(0.0, 0.0),
):
    """Add a seamless watertight Quad-Sphere sculpted granite boulder (12 * subdiv^2 tris).

    Uses TRUE per-face normal-dominant triplanar UV projection so monsoon rain streaks in
    vn_dabachong_granite_albedo.jpg flow straight downward on all faces with ZERO 45-deg cube-corner
    coconut-fiber pinching (both in Cycles preview and in Godot)!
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

    for _fname, c_fn in face_specs:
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
                # Compute true Godot-space geometric face normal for pinch-free normal-dominant triplanar UVs!
                e1x, e1y, e1z = p11[0] - p00[0], p11[1] - p00[1], p11[2] - p00[2]
                e2x, e2y, e2z = p01[0] - p10[0], p01[1] - p10[1], p01[2] - p10[2]
                fnx = abs(e1y * e2z - e1z * e2y)
                fny = abs(e1z * e2x - e1x * e2z)
                fnz = abs(e1x * e2y - e1y * e2x)
                if fnx >= fny and fnx >= fnz:
                    proj_axis = 0  # X-dominant wall -> (gz, gy)
                elif fnz >= fny:
                    proj_axis = 2  # Z-dominant wall -> (gx, gy)
                else:
                    proj_axis = 1  # Y-dominant top/bottom slab -> (gx, gz)
                for lp, (gx, gy, gz) in zip(f.loops, (p00, p10, p11, p01)):
                    if proj_axis == 0:
                        u = gz * inv_tile + uo
                        v = gy * inv_tile + vo
                    elif proj_axis == 2:
                        u = gx * inv_tile + uo
                        v = gy * inv_tile + vo
                    else:
                        u = gx * inv_tile + uo
                        v = gz * inv_tile + vo
                    lp[uv_layer].uv = (u, v)


def apply_smooth_rock_normals(obj, smooth_angle_deg: float = 54.0, only_materials=None, area_pow: float = 1.5) -> None:
    """Compute crisp area-weighted split normals on sculpted rock meshes (Blender 5.3 native).

    Using smooth_angle_deg ~ 50-56 deg with area^1.5 weighting preserves crisp sunlit breaks across
    cleaved exfoliation ridges while keeping organic granite domes silky smooth.
    """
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
        p_weights.append(max(1e-6, float(p.area)) ** float(area_pow))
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


def bake_granite_geological_vcol(
    obj,
    dirt_height_m: float = 3.20,
    dirt_min: float = 0.50,
    ao_samples: int = 24,
    ao_dist_m: float = 6.00,
    ao_strength: float = 0.62,
    crease_strength: float = 0.42,
    road_facing_dir_g=(0.0, 0.25, 1.0),
    chevron_materials=None,
    layer_name: str = "Color",
) -> dict:
    """Bake rich geological Vertex Color (COLOR_0) for Vietnamese granodiorite monoliths & cliffs.

    Combines 4 natural shading cues (multiplied cleanly by vn_granite_triplanar.gdshader in Godot):
      1. Deep BVH crevice AO (ao_strength=0.62, ao_dist=6.0m) -> darkens inter-boulder clefts & overhangs.
      2. Geometric dihedral concavity -> darkens physical fracture trenches & cleaved exfoliation steps.
      3. Warm weathered light-grey lift on exposed upward/road-facing flat granite slabs.
      4. Earthy brown-olive soil/moss foot grime across Y < dirt_height_m (3.2m).
    Preserves crisp readability on painted QCVN chevron bands (gentle road splash only).
    """
    mesh = obj.data
    bm_bvh = bmesh.new()
    bm_bvh.from_mesh(mesh)
    bm_bvh.transform(obj.matrix_world)
    bmesh.ops.triangulate(bm_bvh, faces=bm_bvh.faces)
    bvh = BVHTree.FromBMesh(bm_bvh)
    bm_bvh.free()

    mat_names = [m.name if m is not None else "" for m in mesh.materials]
    chev_set = set(chevron_materials) if chevron_materials else set()
    hemi_dirs = tku._fibonacci_hemisphere_dirs(ao_samples)
    n_samp = float(len(hemi_dirs))
    inv_dist = 1.0 / max(1e-4, float(ao_dist_m))
    mw = obj.matrix_world
    mw_rot = mw.to_3x3()

    rf_b = tku.g2b_dir(*road_facing_dir_g)
    rf_b = rf_b.normalized() if rf_b.length > 1e-5 else Vector((0.0, -1.0, 0.25)).normalized()

    # Precompute per-vertex smooth normal & geometric concavity (positive when neighbors rise above tangent plane)
    n_verts = len(mesh.vertices)
    v_nrm = [Vector((0.0, 0.0, 0.0)) for _ in range(n_verts)]
    v_nbs = [set() for _ in range(n_verts)]
    for p in mesh.polygons:
        mn = mat_names[p.material_index] if p.material_index < len(mat_names) else ""
        if mn in chev_set:
            continue
        pn = p.normal * max(1e-5, float(p.area))
        pvs = list(p.vertices)
        k_len = len(pvs)
        for i_v, vi in enumerate(pvs):
            v_nrm[vi] += pn
            v_nbs[vi].add(pvs[(i_v + 1) % k_len])
            v_nbs[vi].add(pvs[(i_v - 1) % k_len])
    v_conc = [0.0] * n_verts
    for vi in range(n_verts):
        if v_nrm[vi].length < 1e-6 or not v_nbs[vi]:
            continue
        vn = v_nrm[vi].normalized()
        co_i = mesh.vertices[vi].co
        acc_c = 0.0
        for nb in v_nbs[vi]:
            dv = mesh.vertices[nb].co - co_i
            if dv.length > 1e-4:
                d_dot = dv.normalized().dot(vn)
                if d_dot > 0.0:
                    acc_c += d_dot
        v_conc[vi] = min(1.0, (acc_c / float(len(v_nbs[vi]))) * 3.8)

    col_attr = mesh.color_attributes.get(layer_name)
    if col_attr is not None and (col_attr.domain != "CORNER" or col_attr.data_type != "BYTE_COLOR"):
        mesh.color_attributes.remove(col_attr)
        col_attr = None
    if col_attr is None:
        col_attr = mesh.color_attributes.new(name=layer_name, type="BYTE_COLOR", domain="CORNER")

    n_loops = len(mesh.loops)
    c_flat = [1.0] * (n_loops * 4)
    min_luma = 1.0
    max_luma = 0.0

    for poly in mesh.polygons:
        mname = mat_names[poly.material_index] if poly.material_index < len(mat_names) else ""
        is_chev = mname in chev_set
        pn_w = (mw_rot @ poly.normal)
        pn_w = pn_w.normalized() if pn_w.length > 1e-6 else Vector((0.0, 0.0, 1.0))
        up_h = Vector((0.0, 0.0, 1.0)) if abs(pn_w.z) < 0.92 else Vector((1.0, 0.0, 0.0))
        t1 = up_h.cross(pn_w).normalized()
        t2 = pn_w.cross(t1).normalized()
        p_cen_w = mw @ poly.center

        for li in poly.loop_indices:
            vi = mesh.loops[li].vertex_index
            v_w = mw @ mesh.vertices[vi].co
            if is_chev:
                # Subtle road-splash dust on lowest 0.90 m of chevron band, preserving high contrast
                h_c = max(0.0, float(v_w.z))
                tc = min(1.0, h_c / 0.90)
                sc = tc * tc * (3.0 - 2.0 * tc)
                cl = 0.78 + 0.22 * sc
                rc = cl * (0.95 + 0.05 * sc)
                gc = cl * (0.93 + 0.07 * sc)
                bc = cl * (0.87 + 0.13 * sc)
            else:
                in_dir = p_cen_w - v_w
                in_off = in_dir.normalized() * min(0.025, in_dir.length * 0.25) if in_dir.length > 1e-4 else Vector((0.0, 0.0, 0.0))
                ray_orig = v_w + pn_w * 0.020 + in_off
                occ_acc = 0.0
                for dx, dy, dz in hemi_dirs:
                    rdir = t1 * dx + t2 * dy + pn_w * dz
                    hit_loc, _hn, _hi, hit_dist = bvh.ray_cast(ray_orig, rdir, float(ao_dist_m))
                    if hit_loc is not None and hit_dist is not None:
                        w_occ = max(0.0, 1.0 - hit_dist * inv_dist) ** 1.10
                        occ_acc += w_occ
                occ = occ_acc / n_samp
                ao_f = max(0.36, 1.0 - float(ao_strength) * occ)

                # Physical fracture trench & exfoliation crease darkening
                conc_f = max(0.58, 1.0 - float(crease_strength) * v_conc[vi])

                # Subtle warm pale-grey weathering on exposed sunlit/upward/road-facing flat cleavage slabs
                up_exp = max(0.0, pn_w.z)
                rf_exp = max(0.0, pn_w.dot(rf_b))
                slab_exp = max(up_exp * 0.85, rf_exp * 0.92) * (1.0 - occ * 0.65)
                base_tone = 0.84 + 0.18 * slab_exp  # darker flanks (~0.84), bright weathered cleavage cheeks (~1.00)

                # Earthy brown-olive soil & moss foot grime across Y < dirt_height_m (Blender Z = Godot Y!)
                if dirt_height_m > 1e-4:
                    h = max(0.0, float(v_w.z))
                    t = min(1.0, h / float(dirt_height_m))
                    s = t * t * (3.0 - 2.0 * t)
                    dirt_l = float(dirt_min) + (1.0 - float(dirt_min)) * s
                    tr = 0.84 + 0.16 * s
                    tg = 0.80 + 0.20 * s
                    tb = 0.64 + 0.36 * s
                else:
                    dirt_l = 1.0
                    tr, tg, tb = 1.0, 1.0, 1.0

                # Subtle cool-charcoal tint inside deep shaded crevices vs warm grey on sunlit cheeks
                cr_t = max(0.0, min(1.0, occ * 0.75 + v_conc[vi] * 0.45))
                wr = 1.02 - 0.06 * cr_t
                wg = 1.00 - 0.04 * cr_t
                wb = 0.96 - 0.02 * cr_t

                tot_l = base_tone * dirt_l * ao_f * conc_f
                rc = max(0.28, min(1.0, tot_l * tr * wr))
                gc = max(0.28, min(1.0, tot_l * tg * wg))
                bc = max(0.26, min(1.0, tot_l * tb * wb))

            base = li * 4
            c_flat[base] = rc
            c_flat[base + 1] = gc
            c_flat[base + 2] = bc
            c_flat[base + 3] = 1.0

            luma = 0.2126 * rc + 0.7152 * gc + 0.0722 * bc
            if luma < min_luma:
                min_luma = luma
            if luma > max_luma:
                max_luma = luma

    col_attr.data.foreach_set("color", c_flat)
    idx = list(mesh.color_attributes).index(col_attr)
    mesh.color_attributes.active_color_index = idx
    try:
        mesh.color_attributes.render_color_index = idx
    except Exception:
        pass
    mesh.update()

    if max_luma < min_luma:
        min_luma, max_luma = 1.0, 1.0
    return {
        "min_luma": round(min_luma, 4),
        "max_luma": round(max_luma, 4),
        "span": round(max_luma - min_luma, 4),
    }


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


def _measure_boulder_aabb(eval_pt, n_probe: int = 10):
    """Sample a boulder evaluator across its spherified cube to measure exact post-cleavage Godot AABB."""
    xs, ys, zs = [], [], []
    face_fns = (
        lambda a, b: ( 1.0, b, -a), lambda a, b: (-1.0, b,  a),
        lambda a, b: ( a,   b,  1.0), lambda a, b: (-a,   b, -1.0),
        lambda a, b: ( a,  1.0, -b), lambda a, b: ( a, -1.0,  b),
    )
    for fn in face_fns:
        for j in range(n_probe + 1):
            b = -1.0 + 2.0 * (j / float(n_probe))
            for i in range(n_probe + 1):
                a = -1.0 + 2.0 * (i / float(n_probe))
                nx, ny, nz = _cube_to_sphere(*fn(a, b))
                gx, gy, gz = eval_pt(nx, ny, nz)
                xs.append(gx)
                ys.append(gy)
                zs.append(gz)
    return ((min(xs), max(xs)), (min(ys), max(ys)), (min(zs), max(zs)))


# ===========================================================================
# 1. hero_dabachong_three_boulders.glb (2,400 - 3,800 tris, ~34m W x 22m D x 29.5m H, ground_y (-3.5, 0.05))
#    Authentic non-snowman weathered granodiorite silhouette matching Mapillary s04_fwd.png 1:1!
#    Orientation (yaw = road_yaw + pi/2): +Z faces QL.20 (East), -X faces South (oncoming NB drivers), +X faces North.
# ===========================================================================
def build_01_hero_dabachong_three_boulders() -> dict:
    tku.clear_blender_scene()

    m_granite = tku.make_external_pbr_mat(
        "mat_dabachong_granite",
        albedo_path="vn_dabachong_granite_albedo.jpg",
        normal_path="vn_dabachong_granite_normal.png",
        roughness=0.89,
        metallic=0.0,
        normal_strength=0.56,
    )
    mats = [m_granite]
    bm = bmesh.new()

    # 1A. LOWER BEDROCK MASSIF ("Hon de"): Massive broad bedrock whaleback (actual Y = -3.20 .. +12.6 m!)
    # Radii calibrated to account for strong planar cleavage so actual top bedrock shelf sits solidly at Y ~ 12.6 m!
    def _bedrock_profile(ny: float):
        if ny < -0.10:
            flare = 1.0 + 0.14 * min(1.0, (-0.10 - ny) / 0.90)
        else:
            flare = 1.0 - 0.10 * (max(0.0, ny) ** 1.45)
        return (flare, 1.0, flare * 0.98, 0.0, 0.0)

    ev_ped = make_boulder_evaluator(
        center_g=(0.0, 5.10, -0.40),
        radii_g=(12.80, 10.60, 10.20),
        seed=1.35,
        noise_amp=0.105,
        cleavage_planes=[
            ( 0.04,  0.98,  0.12, 0.62, 0.30, "flatten"),  # Broad flat bedrock plateau at Y ~ 12.6 m cradling Hon giua!
            ( 0.22,  0.34,  0.91, 0.56, 0.28, "flatten"),  # Sunlit road-facing granite cheek behind truck in s04_fwd.png
            (-0.66,  0.42,  0.62, 0.56, 0.26, "flatten"),  # Oncoming South-East weathered slope
            ( 0.55,  0.45, -0.70, 0.56, 0.26, "flatten"),  # Rear hillside cleavage
            ( 0.38,  0.54,  0.75, 0.26, 0.18, "crease"),   # Deep diagonal exfoliation fracture on bedrock cheek
            (-0.45,  0.62,  0.64, 0.32, 0.16, "step"),     # Stepped granite rock ledge facing approach
        ],
        profile_fn=_bedrock_profile,
        tilt_z_deg=-2.0,
        y_floor_clamp=-3.20,
    )
    add_sculpted_granite_boulder(bm, ev_ped, subdiv=8, mat_idx=0, uv_tile_m=7.4, uv_offset=(0.0, 0.0))

    # 1B. Fused giant South-left shoulder slab (directly matching huge connected rock mass left of Da Ba Chong in s04_fwd.png!)
    ev_sh_l = make_boulder_evaluator(
        center_g=(-10.80, 4.40, +1.50),
        radii_g=(7.80, 9.20, 7.40),
        seed=12.6,
        noise_amp=0.115,
        cleavage_planes=[
            (-0.28,  0.80,  0.52, 0.58, 0.30, "flatten"),  # Broad cleaved upper-left whaleback shoulder (Y ~ 11.4 m!)
            ( 0.18,  0.32,  0.93, 0.56, 0.28, "flatten"),  # Road-facing flat granite wall
            (-0.84,  0.34,  0.42, 0.56, 0.28, "flatten"),  # Angular South-facing outer cheek
            ( 0.26,  0.66,  0.70, 0.22, 0.20, "crease"),   # Deep fracture cleft across shoulder
        ],
        tilt_z_deg=7.0,
        y_floor_clamp=-3.20,
    )
    add_sculpted_granite_boulder(bm, ev_sh_l, subdiv=6, mat_idx=0, uv_tile_m=7.0, uv_offset=(0.23, 0.08))

    # 1C. Fused massive rear-park anchor boulder (merges pedestal organically into hillside behind!)
    ev_rear = make_boulder_evaluator(
        center_g=(-4.50, 5.80, -6.60),
        radii_g=(9.40, 10.20, 6.40),
        seed=19.4,
        noise_amp=0.115,
        cleavage_planes=[
            (-0.22,  0.84, -0.49, 0.58, 0.30, "flatten"),
            ( 0.58,  0.52, -0.63, 0.56, 0.28, "flatten"),
            (-0.68,  0.46,  0.56, 0.54, 0.26, "flatten"),
            ( 0.10,  0.78,  0.62, 0.28, 0.18, "crease"),
        ],
        tilt_x_deg=-5.0,
        y_floor_clamp=-3.20,
    )
    add_sculpted_granite_boulder(bm, ev_rear, subdiv=6, mat_idx=0, uv_tile_m=7.4, uv_offset=(0.48, 0.19))

    # 1D. Fused North-right lower shoulder buttress
    ev_sh_r = make_boulder_evaluator(
        center_g=(+10.50, 3.40, -1.80),
        radii_g=(7.20, 7.80, 6.80),
        seed=24.8,
        noise_amp=0.12,
        cleavage_planes=[
            ( 0.72,  0.46,  0.52, 0.56, 0.28, "flatten"),
            ( 0.35,  0.82, -0.45, 0.58, 0.28, "flatten"),
            ( 0.22,  0.68,  0.70, 0.24, 0.18, "crease"),
        ],
        tilt_z_deg=-8.5,
        y_floor_clamp=-3.20,
    )
    add_sculpted_granite_boulder(bm, ev_sh_r, subdiv=5, mat_idx=0, uv_tile_m=6.8, uv_offset=(0.64, 0.05))

    # 1E. Low angular road-side foot spur anchoring the pull-in approach
    ev_spur = make_boulder_evaluator(
        center_g=(+4.80, 1.80, +6.50),
        radii_g=(5.60, 5.40, 4.60),
        seed=29.1,
        noise_amp=0.12,
        cleavage_planes=[
            ( 0.30,  0.72,  0.62, 0.54, 0.30, "flatten"),
            (-0.55,  0.52,  0.65, 0.56, 0.28, "flatten"),
            ( 0.62,  0.30,  0.72, 0.20, 0.18, "crease"),
        ],
        tilt_x_deg=7.0,
        y_floor_clamp=-3.20,
    )
    add_sculpted_granite_boulder(bm, ev_spur, subdiv=5, mat_idx=0, uv_tile_m=6.4, uv_offset=(0.81, 0.14))

    # 2. MIDDLE MONOLITH ("Hon giua" — Heavy, Wide, Faceted Angular Exfoliation Block!)
    # Actual bounds calibrated to: W ~ 14.4 m, D ~ 12.2 m, Y ~ 10.6 .. 23.2 m (OVERLAPS Hon de by ~2.0 m — ZERO GAP!)
    # Matches s04_fwd.png 1:1: WIDE & HEAVY, leaning boldly forward (+Z) over QL.20!
    def _mid_monolith_profile(ny: float):
        if ny < -0.25:
            t = (ny + 1.0) / 0.75
            s = 0.84 + 0.22 * (t ** 0.65)
            oz = -0.35 * (1.0 - t)
        elif ny <= 0.50:
            s = 1.06 + 0.04 * math.cos((ny - 0.10) * math.pi)
            oz = +0.28 * (ny + 0.25)
        else:
            t = (ny - 0.50) / 0.50
            s = 1.04 - 0.13 * (t ** 1.45)
            oz = +0.20 * (1.0 - 0.5 * t)
        return (s, 1.0, s * 0.96, 0.0, oz)

    ev_mid = make_boulder_evaluator(
        center_g=(+0.35, 16.00, +0.95),
        radii_g=(9.20, 8.90, 8.20),
        seed=5.82,
        noise_amp=0.095,
        cleavage_planes=[
            ( 0.42,  0.24,  0.88, 0.56, 0.30, "flatten"),  # Huge sunlit diagonal-flat granite face (+Z/+X toward QL.20!)
            (-0.84,  0.14,  0.52, 0.58, 0.30, "flatten"),  # Crisp angular South-left vertical-bevelled cheek (s04_fwd.png!)
            ( 0.06,  0.97,  0.14, 0.60, 0.32, "flatten"),  # Broad flat cleaved top shoulder (~Y=22.7m) cradling Top Cap!
            ( 0.00, -0.96,  0.12, 0.60, 0.28, "flatten"),  # Chunky flattened bottom seat (~Y=9.4m) pressing deep into Hon de!
            ( 0.42,  0.56,  0.71, 0.34, 0.22, "step"),     # Signature diagonal exfoliation step across front cheek!
            (-0.34, -0.46,  0.82, 0.16, 0.20, "crease"),   # Deep angled fracture cleft slicing across road face!
            ( 0.74,  0.28, -0.60, 0.58, 0.28, "flatten"),  # Cleaved North-rear granite wall
            (-0.22,  0.34, -0.91, 0.58, 0.26, "flatten"),  # Rear hillside flat slab
        ],
        profile_fn=_mid_monolith_profile,
        tilt_x_deg=+6.5,
        tilt_z_deg=-2.5,
    )
    add_sculpted_granite_boulder(bm, ev_mid, subdiv=8, mat_idx=0, uv_tile_m=6.8, uv_offset=(0.31, 0.14))

    # 3. TOP CAP BOULDER ("Hon thu 3" — Compact Tightly-Seated Asymmetric Crown Helmet!)
    # Calibrated ~72% width of Hon giua (NEVER mushroom-overhanging Hon giua's +Z road edge!),
    # deeply embedded (~2.8 m overlap) onto Hon giua's flat shoulder matching s04_fwd.png 1:1!
    def _cap_slab_profile(ny: float):
        if ny < -0.10:
            s = 0.93 + 0.07 * ((ny + 1.0) / 0.90)
        else:
            s = 1.00 - 0.16 * (max(0.0, ny) ** 1.55)
        return (s, 1.0, s * 0.94, -0.14 * ny, -0.12 * ny)

    ev_top = make_boulder_evaluator(
        center_g=(-0.55, 22.95, +0.05),
        radii_g=(5.85, 5.55, 5.30),
        seed=9.41,
        noise_amp=0.088,
        cleavage_planes=[
            ( 0.00, -0.98,  0.08, 0.58, 0.34, "flatten"),  # Flat pressed underside deeply embedded in Hon giua!
            (-0.22,  0.94,  0.24, 0.60, 0.30, "flatten"),  # Broad weathered gently tilted crown top (~Y=27.5m)
            ( 0.46,  0.26,  0.85, 0.56, 0.30, "flatten"),  # Steep sunlit road-facing front bevel (tucked inside Hon 2!)
            (-0.80,  0.24,  0.55, 0.58, 0.28, "flatten"),  # Angular South-left flank matching s04_fwd.png silhouette
            ( 0.28,  0.34, -0.90, 0.60, 0.26, "flatten"),  # Cleaved West back face
            ( 0.36,  0.60,  0.71, 0.28, 0.16, "crease"),   # Natural weathering fissure on top cap
        ],
        profile_fn=_cap_slab_profile,
        tilt_x_deg=-3.5,
        tilt_z_deg=+5.0,
    )
    add_sculpted_granite_boulder(bm, ev_top, subdiv=6, mat_idx=0, uv_tile_m=6.2, uv_offset=(0.64, 0.42))

    # Mechanical Zero-Gap Overlap Self-Assertion across all 3 monumental tiers!
    ped_bb = _measure_boulder_aabb(ev_ped)
    mid_bb = _measure_boulder_aabb(ev_mid)
    top_bb = _measure_boulder_aabb(ev_top)
    ov_pm = ped_bb[1][1] - mid_bb[1][0]
    ov_mt = mid_bb[1][1] - top_bb[1][0]
    print(
        f"  [THREE_BOULDERS TIERS] Ped Y=({ped_bb[1][0]:.2f}..{ped_bb[1][1]:.2f}) | "
        f"Mid W={mid_bb[0][1]-mid_bb[0][0]:.2f} Y=({mid_bb[1][0]:.2f}..{mid_bb[1][1]:.2f}) (ov={ov_pm:+.2f}m) | "
        f"Top W={top_bb[0][1]-top_bb[0][0]:.2f} Y=({top_bb[1][0]:.2f}..{top_bb[1][1]:.2f}) (ov={ov_mt:+.2f}m)"
    )
    assert ov_pm >= 1.50, f"Pedestal->Middle overlap too small ({ov_pm:.2f}m < 1.50m — floating risk!)"
    assert ov_mt >= 1.50, f"Middle->Top overlap too small ({ov_mt:.2f}m < 1.50m — floating risk!)"

    bm.normal_update()
    obj = bm_to_object("Hero_DaBaChong_ThreeBoulders", bm, mats, smooth=True)
    apply_smooth_rock_normals(obj, smooth_angle_deg=52.0, area_pow=1.5)

    ao = bake_granite_geological_vcol(
        obj,
        dirt_height_m=3.20,
        dirt_min=0.48,
        ao_samples=24,
        ao_dist_m=6.00,
        ao_strength=0.62,
        crease_strength=0.42,
        road_facing_dir_g=(-0.35, 0.28, 0.89),
    )

    out_path = os.path.join(HEROES_DIR, "hero_dabachong_three_boulders.glb")
    res = tku.export_toe3_glb([obj], out_path, tex_uri_map=TEX_URI_MAP_S17)
    patch_glb_materials(
        out_path,
        {
            "mat_dabachong_granite": {
                "baseColorFactor": [0.68, 0.64, 0.58, 1.0],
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
# 2. kit_vn_granite_boulder_cluster.glb (1,200 - 2,200 tris, ~26m W x 18m D x 15.5m H, ground_y (-3.5, 0.05))
#    5 interlocking angular exfoliation granite massifs (deep -3.2m skirt) blending behind Da Ba Chong!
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

    # 1. Broad Angular Exfoliation Lower Ridge Massif (actual Y = -3.2 .. +9.6 m)
    ev_base = make_boulder_evaluator(
        center_g=(-0.80, 3.60, +0.20),
        radii_g=(10.80, 8.20, 8.60),
        seed=31.4,
        noise_amp=0.115,
        cleavage_planes=[
            ( 0.45,  0.76,  0.46, 0.56, 0.30, "flatten"),
            (-0.52,  0.62, -0.58, 0.56, 0.28, "flatten"),
            ( 0.12,  0.34,  0.93, 0.58, 0.28, "flatten"),
            ( 0.25,  0.80,  0.54, 0.24, 0.20, "crease"),
            (-0.40,  0.58,  0.70, 0.36, 0.18, "step"),
        ],
        tilt_z_deg=3.5,
        y_floor_clamp=-3.20,
    )
    add_sculpted_granite_boulder(bm, ev_base, subdiv=7, mat_idx=0, uv_tile_m=7.2, uv_offset=(0.0, 0.0))

    # 2. Iconic "Hon Dia" Angular Cleaved Slab-Table Crown (DEEPLY embedded onto BOTH ev_base AND left shoulder!)
    def _disk_slab_profile(ny: float):
        w_s = 1.0 + 0.14 * (1.0 - ny * ny)
        return (w_s, 1.0, w_s * 0.94, 0.0, 0.0)

    ev_disk = make_boulder_evaluator(
        center_g=(-2.90, 8.65, +0.45),
        radii_g=(7.20, 4.70, 6.20),
        seed=35.9,
        noise_amp=0.10,
        cleavage_planes=[
            ( 0.12,  0.97,  0.18, 0.56, 0.34, "flatten"),  # Dramatic flat weathered exfoliation table-top!
            ( 0.06, -0.97,  0.12, 0.56, 0.32, "flatten"),  # Flat seated underside firmly embedded on both supports!
            ( 0.78,  0.16,  0.60, 0.58, 0.28, "flatten"),  # Angular faceted side cliff
            (-0.74,  0.22, -0.63, 0.58, 0.26, "flatten"),
            ( 0.65,  0.24,  0.72, 0.28, 0.20, "crease"),   # Deep fracture cleft across slab rim!
        ],
        profile_fn=_disk_slab_profile,
        tilt_z_deg=7.5,
        tilt_x_deg=-3.0,
    )
    add_sculpted_granite_boulder(bm, ev_disk, subdiv=6, mat_idx=0, uv_tile_m=6.6, uv_offset=(0.42, 0.18))

    # 3. Towering Cleaved East Peak Monolith ("Nui Da Voi" crest, actual Y = -3.2 .. +15.6 m!)
    ev_peak = make_boulder_evaluator(
        center_g=(+5.60, 7.20, -2.00),
        radii_g=(6.20, 11.40, 6.00),
        seed=42.1,
        noise_amp=0.115,
        cleavage_planes=[
            ( 0.72,  0.48,  0.50, 0.56, 0.30, "flatten"),
            (-0.60,  0.54, -0.58, 0.54, 0.28, "flatten"),
            (-0.22,  0.34,  0.91, 0.58, 0.28, "flatten"),
            ( 0.18,  0.94,  0.28, 0.60, 0.30, "flatten"),  # Cleaved angular summit ridge (~Y = 15.6 m!)
            ( 0.32,  0.55,  0.77, 0.22, 0.20, "crease"),
            (-0.48,  0.60,  0.64, 0.34, 0.18, "step"),
        ],
        tilt_z_deg=-8.0,
        y_floor_clamp=-3.20,
    )
    add_sculpted_granite_boulder(bm, ev_peak, subdiv=6, mat_idx=0, uv_tile_m=6.8, uv_offset=(0.15, 0.35))

    # 4. South-East Angular Hillside Outcrop (skirt to Y = -3.2 m)
    ev_f1 = make_boulder_evaluator(
        center_g=(+9.20, 2.80, +4.40),
        radii_g=(4.60, 5.80, 4.80),
        seed=48.7,
        noise_amp=0.12,
        cleavage_planes=[
            ( 0.58,  0.64,  0.50, 0.56, 0.30, "flatten"),
            (-0.45,  0.45,  0.77, 0.56, 0.28, "flatten"),
            ( 0.35,  0.68,  0.64, 0.24, 0.18, "crease"),
        ],
        tilt_z_deg=-10.0,
        y_floor_clamp=-3.20,
    )
    add_sculpted_granite_boulder(bm, ev_f1, subdiv=5, mat_idx=0, uv_tile_m=6.0, uv_offset=(0.68, 0.12))

    # 5. North-West Angular Supporting Buttress (firmly supports left edge of Hon Dia slab -> ZERO air gap!)
    ev_f2 = make_boulder_evaluator(
        center_g=(-8.60, 3.60, -2.20),
        radii_g=(5.40, 6.90, 5.60),
        seed=53.3,
        noise_amp=0.12,
        cleavage_planes=[
            (-0.64,  0.58, -0.50, 0.56, 0.30, "flatten"),
            ( 0.40,  0.64, -0.65, 0.56, 0.28, "flatten"),
            (-0.30,  0.70,  0.64, 0.24, 0.18, "crease"),
        ],
        tilt_z_deg=9.0,
        y_floor_clamp=-3.20,
    )
    add_sculpted_granite_boulder(bm, ev_f2, subdiv=4, mat_idx=0, uv_tile_m=6.0, uv_offset=(0.24, 0.61))

    base_bb = _measure_boulder_aabb(ev_base)
    disk_bb = _measure_boulder_aabb(ev_disk)
    peak_bb = _measure_boulder_aabb(ev_peak)
    f2_bb = _measure_boulder_aabb(ev_f2)
    ov_bd = base_bb[1][1] - disk_bb[1][0]
    ov_f2d = f2_bb[1][1] - disk_bb[1][0]
    print(
        f"  [CLUSTER TIERS] Base Y=({base_bb[1][0]:.2f}..{base_bb[1][1]:.2f}) | "
        f"LeftSupp Y=({f2_bb[1][0]:.2f}..{f2_bb[1][1]:.2f}) (ov={ov_f2d:+.2f}m) | "
        f"Disk Y=({disk_bb[1][0]:.2f}..{disk_bb[1][1]:.2f}) (ov={ov_bd:+.2f}m) | "
        f"Peak Y=({peak_bb[1][0]:.2f}..{peak_bb[1][1]:.2f})"
    )
    assert ov_bd >= 2.00, f"Cluster Base->Hon Dia disk overlap too small ({ov_bd:.2f}m < 2.00m — floating risk!)"
    assert ov_f2d >= 1.20, f"Cluster LeftSupport->Hon Dia disk overlap too small ({ov_f2d:.2f}m < 1.20m — left gap risk!)"

    bm.normal_update()
    obj = bm_to_object("Kit_VN_GraniteBoulderCluster", bm, mats, smooth=True)
    apply_smooth_rock_normals(obj, smooth_angle_deg=52.0, area_pow=1.5)

    ao = bake_granite_geological_vcol(
        obj,
        dirt_height_m=3.20,
        dirt_min=0.48,
        ao_samples=24,
        ao_dist_m=6.00,
        ao_strength=0.62,
        crease_strength=0.42,
        road_facing_dir_g=(0.20, 0.35, 0.91),
    )

    out_path = os.path.join(MODULAR_DIR, "kit_vn_granite_boulder_cluster.glb")
    res = tku.export_toe3_glb([obj], out_path, tex_uri_map=TEX_URI_MAP_S17)
    patch_glb_materials(
        out_path,
        {
            "mat_granite_cluster": {
                "baseColorFactor": [0.68, 0.64, 0.58, 1.0],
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
# 7. prop_vn_granite_roadside_boulder.glb (800 - 1,600 tris, ~11.2m Z x 6.4m X x 6.2m H, ground_y (-2.4, 0.05))
#    Matches LEFT-SIDE (West) continuous angular mossy boulder embankment in Mapillary s04b_fwd.png!
#    100% pure weathered granite (mat_roadside_granite ONLY — ZERO painted chevrons; reusable on seg_04-05!).
# ===========================================================================
def build_07_prop_vn_granite_roadside_boulder() -> dict:
    tku.clear_blender_scene()

    m_granite = tku.make_external_pbr_mat(
        "mat_roadside_granite",
        albedo_path="vn_dabachong_granite_albedo.jpg",
        normal_path="vn_dabachong_granite_normal.png",
        roughness=0.89,
        metallic=0.0,
        normal_strength=0.56,
    )
    mats = [m_granite]
    bm = bmesh.new()

    # Block 1: Main Fractured Angular Granite Monolith (actual H ~ 6.1 m above Y=0, steep planar road-facing slabs on +X!)
    def _angular_embank_profile(ny: float):
        if ny < -0.10:
            s = 1.0 + 0.14 * min(1.0, (-0.10 - ny) / 0.90)
        else:
            s = 1.0 - 0.12 * (max(0.0, ny) ** 1.45)
        return (s, 1.0, s * 0.98, 0.0, 0.0)

    ev_b1 = make_boulder_evaluator(
        center_g=(-0.10, 2.85, +0.40),
        radii_g=(3.55, 4.95, 3.55),
        seed=74.2,
        noise_amp=0.125,
        cleavage_planes=[
            ( 0.84,  0.38,  0.38, 0.52, 0.34, "flatten"),  # Crisp flat angular road-facing slab (s04b_fwd.png left!)
            ( 0.72,  0.26, -0.64, 0.54, 0.32, "flatten"),  # Angled NE cleaved facet
            (-0.62,  0.66, -0.42, 0.54, 0.32, "flatten"),  # Broad mossy upper-West hillside face
            ( 0.14,  0.94,  0.30, 0.60, 0.30, "flatten"),  # Angular cleaved crest (~Y = 6.1 m!)
            ( 0.55,  0.52,  0.65, 0.18, 0.22, "crease"),   # Deep diagonal fracture crack across road cheek!
            ( 0.76, -0.42,  0.48, 0.28, 0.18, "step"),     # Exfoliation rock-ledge step!
        ],
        profile_fn=_angular_embank_profile,
        tilt_z_deg=-4.0,
        y_floor_clamp=-2.20,
    )
    add_sculpted_granite_boulder(bm, ev_b1, subdiv=6, mat_idx=0, uv_tile_m=4.8, uv_offset=(0.08, 0.0))

    # Block 2: Leaning Cleaved North Boulder (actual H ~ 4.7 m above Y=0, interlocking sharply along -Z!)
    ev_b2 = make_boulder_evaluator(
        center_g=(+0.40, 2.05, -3.20),
        radii_g=(2.90, 3.85, 2.65),
        seed=81.6,
        noise_amp=0.13,
        cleavage_planes=[
            ( 0.80,  0.44, -0.40, 0.52, 0.34, "flatten"),
            ( 0.40,  0.78,  0.48, 0.54, 0.32, "flatten"),
            (-0.75,  0.46, -0.46, 0.54, 0.28, "flatten"),
            ( 0.62,  0.48, -0.62, 0.20, 0.20, "crease"),
        ],
        tilt_z_deg=-14.0,
        tilt_x_deg=-7.0,
        y_floor_clamp=-2.20,
    )
    add_sculpted_granite_boulder(bm, ev_b2, subdiv=5, mat_idx=0, uv_tile_m=4.6, uv_offset=(0.37, 0.15))

    # Block 3: Low Mossy South Roadside Spur (actual H ~ 3.3 m above Y=0, sharp angular approach boulder along +Z!)
    ev_b3 = make_boulder_evaluator(
        center_g=(+0.60, 1.00, +3.70),
        radii_g=(2.55, 3.10, 2.25),
        seed=88.9,
        noise_amp=0.13,
        cleavage_planes=[
            ( 0.72,  0.45,  0.52, 0.52, 0.34, "flatten"),
            ( 0.25,  0.86,  0.44, 0.56, 0.32, "flatten"),
            (-0.68,  0.54,  0.49, 0.56, 0.28, "flatten"),
            ( 0.48,  0.56,  0.67, 0.22, 0.20, "crease"),
        ],
        tilt_z_deg=+10.0,
        y_floor_clamp=-2.20,
    )
    add_sculpted_granite_boulder(bm, ev_b3, subdiv=5, mat_idx=0, uv_tile_m=4.4, uv_offset=(0.69, 0.08))

    # Block 4: Wedged Rear West Hillside Talus Anchor (ties embankment seamlessly into slope!)
    ev_b4 = make_boulder_evaluator(
        center_g=(-1.55, 0.55, +1.80),
        radii_g=(1.85, 2.40, 1.85),
        seed=95.3,
        noise_amp=0.125,
        cleavage_planes=[
            (-0.70,  0.62,  0.35, 0.52, 0.32, "flatten"),
            ( 0.35,  0.80,  0.48, 0.54, 0.28, "flatten"),
        ],
        y_floor_clamp=-2.20,
    )
    add_sculpted_granite_boulder(bm, ev_b4, subdiv=4, mat_idx=0, uv_tile_m=4.2, uv_offset=(0.51, 0.33))

    bm.normal_update()
    obj = bm_to_object("Prop_VN_GraniteRoadsideBoulder", bm, mats, smooth=True)
    apply_smooth_rock_normals(obj, smooth_angle_deg=48.0, area_pow=1.6)

    ao = bake_granite_geological_vcol(
        obj,
        dirt_height_m=2.60,
        dirt_min=0.46,
        ao_samples=24,
        ao_dist_m=5.50,
        ao_strength=0.62,
        crease_strength=0.46,
        road_facing_dir_g=(0.82, 0.34, 0.46),
    )

    out_path = os.path.join(PROPS_DIR, "prop_vn_granite_roadside_boulder.glb")
    res = tku.export_toe3_glb([obj], out_path, tex_uri_map=TEX_URI_MAP_S17)
    patch_glb_materials(
        out_path,
        {
            "mat_roadside_granite": {
                "baseColorFactor": [0.68, 0.64, 0.58, 1.0],
                "roughnessFactor": 0.89,
                "metallicFactor": 0.0,
                "normalScale": 0.56,
            },
        },
    )
    res["bytes"] = os.path.getsize(out_path)
    res["ao"] = ao
    print(f"  [ROADSIDE_BOULDER] ao={ao}")
    return res


# ===========================================================================
# 8. hero_dabachong_chevron_cliff.glb (1,200 - 2,200 tris, ~13.5m Z x 7.6m X x 9.2m H, ground_y (-2.8, 0.05))
#    NEW v0.2.20 Hero — Towering East/Right-Side QCVN Chevron Cliff Monolith matching Mapillary s04b_fwd.png 1:1!
#    Orientation (placed at yaw = road_yaw on East side of QL.20):
#      -X faces WEST directly toward QL.20 asphalt (steep cliff face at X ~ -3.4m)
#      +Z faces SOUTH toward oncoming northbound traffic
#      +X faces EAST into hillside
# ===========================================================================
def build_08_hero_dabachong_chevron_cliff() -> dict:
    tku.clear_blender_scene()

    # Exact material name 'mat_roadside_granite' binding vn_dabachong_granite -> SectorAssetSanitizer upgrades
    # rock to shaders/vn_granite_triplanar.gdshader while leaving QCVN chevron stripes crisp & untouched!
    m_granite = tku.make_external_pbr_mat(
        "mat_roadside_granite",
        albedo_path="vn_dabachong_granite_albedo.jpg",
        normal_path="vn_dabachong_granite_normal.png",
        roughness=0.89,
        metallic=0.0,
        normal_strength=0.56,
    )
    m_chev_white = make_untextured_mat("mat_qcvn_chevron_white", (0.58, 0.57, 0.52), roughness=0.82, metallic=0.0)
    m_chev_black = make_untextured_mat("mat_qcvn_chevron_black", (0.028, 0.030, 0.032), roughness=0.84, metallic=0.0)

    mats = [m_granite, m_chev_white, m_chev_black]
    M_GRAN, M_CHW, M_CHB = 0, 1, 2

    bm = bmesh.new()

    # 1. Towering Main Elongated Cliff Monolith (actual Y = -2.4 .. +9.3 m, steep -X wall at X ~ -3.4 m, ~13.6 m long Z!)
    # Calibrated radii compensate for -X & +Y planar cliff truncation so it LOOMS straight up 9.3 m beside QL.20 like s04b_fwd.png!
    def _chevron_cliff_profile(ny: float):
        if ny < -0.25:
            s = 1.0 + 0.06 * min(1.0, (-0.25 - ny) / 0.75)
            ox = 0.0
        elif ny <= 0.55:
            # Steep towering vertical cliff face leaning subtly toward QL.20 (-X) above chevron band!
            s = 1.03 + 0.04 * math.sin((ny + 0.25) * math.pi)
            ox = -0.26 * max(0.0, ny)
        else:
            t = (ny - 0.55) / 0.45
            s = 1.03 - 0.12 * (t ** 1.50)
            ox = -0.26 * (1.0 - 0.45 * t)
        return (s, 1.0, s * 0.99, ox, 0.0)

    ev_cliff = make_boulder_evaluator(
        center_g=(+0.25, 4.10, 0.0),
        radii_g=(4.60, 7.15, 7.15),
        seed=104.7,
        noise_amp=0.072,
        cleavage_planes=[
            (-0.95,  0.14,  0.10, 0.62, 0.28, "flatten"),  # Towering steep slightly overhanging -X road cliff at X ~ -3.4 m!
            (-0.46,  0.12,  0.88, 0.64, 0.24, "flatten"),  # Oncoming South-West nose bevel facing NB drivers
            (-0.16,  0.94,  0.28, 0.62, 0.30, "flatten"),  # Bold angular cleaved top crest (~Y = 9.3 m!)
            ( 0.72,  0.48,  0.50, 0.58, 0.28, "flatten"),  # East hillside rear slope
            (-0.36,  0.78, -0.51, 0.46, 0.20, "crease"),   # High upper-cliff diagonal fracture groove (strictly above Y=4.5m)
            (-0.52,  0.72,  0.46, 0.52, 0.18, "step"),     # Dramatic upper exfoliation shelf above Y=5.0m!
        ],
        profile_fn=_chevron_cliff_profile,
        tilt_z_deg=+1.5,
        y_floor_clamp=-2.40,
    )
    add_sculpted_granite_boulder(bm, ev_cliff, subdiv=8, mat_idx=M_GRAN, uv_tile_m=6.4, uv_offset=(0.06, 0.0))

    # 2. Stepped Rear-North Buttress Rock (+X/-Z hillside support)
    ev_rear = make_boulder_evaluator(
        center_g=(+2.20, 2.80, -2.50),
        radii_g=(2.50, 5.10, 4.50),
        seed=112.3,
        noise_amp=0.115,
        cleavage_planes=[
            ( 0.68,  0.58, -0.45, 0.54, 0.30, "flatten"),
            (-0.25,  0.86, -0.44, 0.56, 0.30, "flatten"),
            ( 0.30,  0.68, -0.66, 0.26, 0.18, "crease"),
        ],
        tilt_z_deg=-7.5,
        y_floor_clamp=-2.40,
    )
    add_sculpted_granite_boulder(bm, ev_rear, subdiv=6, mat_idx=M_GRAN, uv_tile_m=5.6, uv_offset=(0.41, 0.12))

    # 3. South-East Shoulder Boulder (+X/+Z anchoring oncoming approach hillside!)
    ev_se = make_boulder_evaluator(
        center_g=(+1.95, 2.00, +4.20),
        radii_g=(2.30, 3.90, 3.10),
        seed=119.8,
        noise_amp=0.12,
        cleavage_planes=[
            ( 0.56,  0.62,  0.55, 0.54, 0.30, "flatten"),
            ( 0.18,  0.85,  0.50, 0.56, 0.28, "flatten"),
            ( 0.45,  0.55,  0.70, 0.24, 0.18, "crease"),
        ],
        tilt_x_deg=+7.0,
        y_floor_clamp=-2.40,
    )
    add_sculpted_granite_boulder(bm, ev_se, subdiv=5, mat_idx=M_GRAN, uv_tile_m=5.0, uv_offset=(0.73, 0.24))

    # Build temporary BVH of the ACTUAL triangulated granite rock mesh so every painted chevron vertex
    # snaps cleanly to the EXACT rock triangles + 0.042m outward normal (0 rock poke, 0 floating gap!).
    bm_rock_copy = bm.copy()
    bmesh.ops.triangulate(bm_rock_copy, faces=bm_rock_copy.faces)
    bvh_rock = BVHTree.FromBMesh(bm_rock_copy)
    bm_rock_copy.free()

    # 4. Sweeping Bold Conformal QCVN Black-and-White Diagonal Chevron Band (Y = 0.25 .. 2.45 m, ~9.5 m sweep!)
    # Wraps seamlessly from oncoming South-West corner (+Z/-X, Z ~ +5.6 m) ALL ALONG road-facing -X wall to Z ~ -3.8 m!
    y_lo, y_hi = 0.25, 2.45
    th_start = math.radians(16.0)
    th_end = math.radians(130.0)

    def _cliff_pt_and_nrm_at_theta_y(theta_rad: float, y_target: float):
        ux = -math.sin(theta_rad)
        uz = +math.cos(theta_rad)
        lo, hi = -1.25, 1.15
        for _ in range(14):
            mid = 0.5 * (lo + hi)
            cp, sp = math.cos(mid), math.sin(mid)
            _gx, gy, _gz = ev_cliff(cp * ux, sp, cp * uz)
            if gy < y_target:
                lo = mid
            else:
                hi = mid
        phi = 0.5 * (lo + hi)
        cp, sp = math.cos(phi), math.sin(phi)
        p = Vector(ev_cliff(cp * ux, sp, cp * uz))
        eps = 0.012
        ux2, uz2 = -math.sin(theta_rad + eps), +math.cos(theta_rad + eps)
        pt = Vector(ev_cliff(cp * ux2, sp, cp * uz2))
        pp = Vector(ev_cliff(math.cos(phi + eps) * ux, math.sin(phi + eps), math.cos(phi + eps) * uz))
        # T_y x T_theta points STRICTLY OUTWARD (-X along wall, +Z at nose)!
        nrm = (pp - p).cross(pt - p)
        nrm = nrm.normalized() if nrm.length > 1e-6 else Vector((ux, 0.0, uz)).normalized()
        if nrm.dot(Vector((ux, 0.0, uz))) < 0.0:
            nrm = -nrm
        return p, nrm

    # Exact cumulative 3D physical arc-length LUT along mid-height y = 1.45 m for uniform 0.42 m stripe width!
    n_arc_lut = 64
    th_lut = [th_start + (th_end - th_start) * (k / float(n_arc_lut)) for k in range(n_arc_lut + 1)]
    pts_mid = [_cliff_pt_and_nrm_at_theta_y(t, 0.5 * (y_lo + y_hi))[0] for t in th_lut]
    s_lut = [0.0]
    for k in range(1, len(pts_mid)):
        s_lut.append(s_lut[-1] + (pts_mid[k] - pts_mid[k - 1]).length)
    arc_total_m = s_lut[-1]

    def _s_to_theta(s_val: float) -> float:
        s_c = max(0.0, min(arc_total_m, float(s_val)))
        lo_i, hi_i = 0, len(s_lut) - 1
        while hi_i - lo_i > 1:
            mid_i = (lo_i + hi_i) // 2
            if s_lut[mid_i] <= s_c:
                lo_i = mid_i
            else:
                hi_i = mid_i
        denom = max(1e-7, s_lut[hi_i] - s_lut[lo_i])
        f = (s_c - s_lut[lo_i]) / denom
        return th_lut[lo_i] + (th_lut[hi_i] - th_lut[lo_i]) * f

    def _chevron_vertex_b(s_val: float, y_val: float) -> Vector:
        th_v = _s_to_theta(s_val)
        p_g, nrm_g = _cliff_pt_and_nrm_at_theta_y(th_v, y_val)
        p_b = tku.g2b(p_g.x, p_g.y, p_g.z)
        n_b = tku.g2b_dir(nrm_g.x, nrm_g.y, nrm_g.z).normalized()
        # Raycast inward onto the EXACT triangulated rock mesh so clearance is skin-tight everywhere!
        hit_loc, _hn, _hi, _hd = bvh_rock.ray_cast(p_b + n_b * 1.50, -n_b, 3.20)
        base_b = hit_loc if hit_loc is not None else p_b
        # Uniform 0.058m clearance (gently easing to 0.046m at far left/right ends): ZERO rock poke & ZERO peeling!
        u_edge = abs(2.0 * (s_val / max(1e-5, arc_total_m)) - 1.0)
        off_m = 0.058 - 0.012 * (u_edge ** 3.0)
        return base_b + n_b * off_m

    # Diagonal stripes at ~42 deg (diag_slope = 0.90), 0.42 m perpendicular stripe width, '/' slant matching s04b_fwd.png!
    diag_slope = 0.90
    stripe_w_perp = 0.42
    stripe_step_k = stripe_w_perp * math.hypot(1.0, diag_slope)

    k_min = 0.0 + diag_slope * y_lo
    k_max = arc_total_m + diag_slope * y_hi
    n_stripes = int(math.ceil((k_max - k_min) / stripe_step_k))
    uv_layer = bm.loops.layers.uv.verify()

    n_v_sub = 4
    y_cuts = [y_lo + (y_hi - y_lo) * (j / float(n_v_sub)) for j in range(n_v_sub + 1)]
    n_s_sub = 18
    s_cuts = [arc_total_m * (i / float(n_s_sub)) for i in range(n_s_sub + 1)]

    def _clip_poly_halfplane(poly, a_c: float, b_c: float, c_lim: float, keep_le: bool = True):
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
        k0 = k_min + si * stripe_step_k
        k1 = k0 + stripe_step_k
        mat_s = M_CHW if (si % 2 == 0) else M_CHB
        for j in range(n_v_sub):
            ya, yb = y_cuts[j], y_cuts[j + 1]
            for i in range(n_s_sub):
                sa, sb = s_cuts[i], s_cuts[i + 1]
                # Winding: (sa, ya) -> (sa, yb) -> (sb, yb) -> (sb, ya) -> T_y x T_s = STRICTLY OUTWARD!
                cell = [(sa, ya), (sa, yb), (sb, yb), (sb, ya)]
                cell = _clip_poly_halfplane(cell, 1.0, diag_slope, k0, keep_le=False)
                cell = _clip_poly_halfplane(cell, 1.0, diag_slope, k1, keep_le=True)
                if len(cell) < 3:
                    continue
                pts_b = [_chevron_vertex_b(sv, yv) for (sv, yv) in cell]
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
    obj = bm_to_object("Hero_DaBaChong_ChevronCliff", bm, mats, smooth=True)
    apply_smooth_rock_normals(obj, smooth_angle_deg=54.0, area_pow=1.5)

    ao = bake_granite_geological_vcol(
        obj,
        dirt_height_m=3.20,
        dirt_min=0.48,
        ao_samples=24,
        ao_dist_m=6.00,
        ao_strength=0.62,
        crease_strength=0.42,
        road_facing_dir_g=(-0.90, 0.22, 0.38),
        chevron_materials={"mat_qcvn_chevron_white", "mat_qcvn_chevron_black"},
    )

    out_path = os.path.join(HEROES_DIR, "hero_dabachong_chevron_cliff.glb")
    res = tku.export_toe3_glb([obj], out_path, tex_uri_map=TEX_URI_MAP_S17)
    patch_glb_materials(
        out_path,
        {
            "mat_roadside_granite": {
                "baseColorFactor": [0.68, 0.64, 0.58, 1.0],
                "roughnessFactor": 0.89,
                "metallicFactor": 0.0,
                "normalScale": 0.56,
            },
            "mat_qcvn_chevron_white": {
                "baseColorFactor": [0.58, 0.57, 0.52, 1.0],
                "roughnessFactor": 0.82,
                "metallicFactor": 0.0,
            },
            "mat_qcvn_chevron_black": {
                "baseColorFactor": [0.028, 0.030, 0.032, 1.0],
                "roughnessFactor": 0.84,
                "metallicFactor": 0.0,
            },
        },
    )
    res["bytes"] = os.path.getsize(out_path)
    res["ao"] = ao
    z_sw = pts_mid[0].z
    z_nw = pts_mid[-1].z
    print(f"  [CHEVRON_CLIFF] arc={arc_total_m:.2f}m (Z={z_sw:+.2f}..{z_nw:+.2f}m) | ao={ao}")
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
        if fname in (
            "hero_dabachong_three_boulders.glb",
            "kit_vn_granite_boulder_cluster.glb",
            "prop_vn_granite_roadside_boulder.glb",
            "hero_dabachong_chevron_cliff.glb",
        ):
            vol6 = 0.0
            chev_cnt = 0
            for (v0, v1, v2, mname) in tris:
                n = (v1 - v0).cross(v2 - v0)
                if "chevron" in mname:
                    chev_cnt += 1
                    cen_c = (v0 + v1 + v2) / 3.0
                    rad_out = Vector((cen_c.x - 0.20, 0.0, cen_c.z * 0.35)).normalized()
                    if n.length > 1e-6 and n.normalized().dot(rad_out) < 0.35:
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


def render_v0220_granite_sculpt_qa_sheet(out_png: str) -> None:
    """Render 3x2 1920x1080 Cycles backface-culled QA sheet of ALL 4 v0.2.20 granite GLBs
    from exact Mapillary s04_fwd.png & s04b_fwd.png driving sightlines!
      Row 0: [0] hero_dabachong_three_boulders (EXACT s04_fwd.png driving view)
             [1] hero_dabachong_three_boulders (Road-facing NE 3/4 view)
             [2] kit_vn_granite_boulder_cluster (Angular hillside massif 3/4 view)
      Row 1: [3] hero_dabachong_chevron_cliff (EXACT s04b_fwd.png right-side driving view!)
             [4] hero_dabachong_chevron_cliff (Side-elevated full 9.5m chevron sweep view)
             [5] prop_vn_granite_roadside_boulder (EXACT s04b_fwd.png left-side angular boulder chain!)
    """
    # Exact Godot-space camera & target coordinates (converted via tku.g2b!)
    entries = [
        {
            "path": os.path.join(HEROES_DIR, "hero_dabachong_three_boulders.glb"),
            "cam_g": (-34.0, 3.8, +32.0), "tgt_g": (-1.0, 13.0, +0.5), "lens": 38.0,
            "sun_rot": (44.0, 12.0, -32.0), "ground": (0.24, 0.16, 0.10),
        },
        {
            "path": os.path.join(HEROES_DIR, "hero_dabachong_three_boulders.glb"),
            "cam_g": (+24.0, 9.5, +38.0), "tgt_g": (0.0, 13.0, 0.0), "lens": 40.0,
            "sun_rot": (46.0, 10.0, -48.0), "ground": (0.24, 0.16, 0.10),
        },
        {
            "path": os.path.join(MODULAR_DIR, "kit_vn_granite_boulder_cluster.glb"),
            "cam_g": (-24.0, 12.0, +28.0), "tgt_g": (0.0, 6.2, 0.0), "lens": 42.0,
            "sun_rot": (44.0, 14.0, -35.0), "ground": (0.22, 0.17, 0.10),
        },
        {
            "path": os.path.join(HEROES_DIR, "hero_dabachong_chevron_cliff.glb"),
            "cam_g": (-10.5, 2.2, +14.8), "tgt_g": (-0.6, 3.8, -0.4), "lens": 35.0,
            "sun_rot": (42.0, 12.0, -125.0), "ground": (0.14, 0.14, 0.15),
        },
        {
            "path": os.path.join(HEROES_DIR, "hero_dabachong_chevron_cliff.glb"),
            "cam_g": (-17.5, 5.2, -3.5), "tgt_g": (0.0, 3.5, +0.4), "lens": 38.0,
            "sun_rot": (45.0, 12.0, -110.0), "ground": (0.14, 0.14, 0.15),
        },
        {
            "path": os.path.join(PROPS_DIR, "prop_vn_granite_roadside_boulder.glb"),
            "cam_g": (+12.5, 2.5, +11.5), "tgt_g": (0.0, 2.3, 0.0), "lens": 38.0,
            "sun_rot": (44.0, 12.0, 42.0), "ground": (0.20, 0.16, 0.11),
        },
    ]

    tile_w, tile_h = 640, 540
    cols, rows = 3, 2
    canvas = np.zeros((rows * tile_h, cols * tile_w, 4), dtype=np.float32)

    tmp_dir = tempfile.mkdtemp(prefix="bsvn_v0220_granite_qa_")
    try:
        for idx, ent in enumerate(entries):
            tku.clear_blender_scene()
            scene = bpy.context.scene
            scene.render.engine = "CYCLES"
            scene.cycles.device = "CPU"
            scene.cycles.samples = 28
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
            w_bg.inputs["Strength"].default_value = 0.80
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
                w_sky.sun_rotation = math.radians(30.0)
            wnt.links.new(w_sky.outputs["Color"], w_bg.inputs["Color"])
            wnt.links.new(w_bg.outputs["Background"], w_out.inputs["Surface"])

            bpy.ops.import_scene.gltf(filepath=ent["path"])

            # TRUE Godot Forward Mobile Backface Culling in Cycles!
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

            bpy.ops.mesh.primitive_plane_add(size=240.0, location=(0.0, 0.0, 0.0))
            floor = bpy.context.active_object
            fmat = bpy.data.materials.new("QA_Floor")
            if fmat.node_tree is None:
                fmat.use_nodes = True
            fbsdf = fmat.node_tree.nodes.get("Principled BSDF")
            gcol = ent["ground"]
            fbsdf.inputs["Base Color"].default_value = (gcol[0], gcol[1], gcol[2], 1.0)
            fbsdf.inputs["Roughness"].default_value = 0.90
            floor.data.materials.append(fmat)

            sun_d = bpy.data.lights.new("QA_Sun", type="SUN")
            sun_d.energy = 3.6
            sun_d.angle = math.radians(1.6)
            sun_d.color = (1.0, 0.96, 0.90)
            sun_o = bpy.data.objects.new("QA_Sun", sun_d)
            bpy.context.collection.objects.link(sun_o)
            sr = ent["sun_rot"]
            sun_o.rotation_euler = Euler((math.radians(sr[0]), math.radians(sr[1]), math.radians(sr[2])), "XYZ")

            cam_d = bpy.data.cameras.new("QA_Cam")
            cam_d.lens = float(ent["lens"])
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
        out_img = bpy.data.images.new("QA_v0220_GraniteSculpt", width=cols * tile_w, height=rows * tile_h, alpha=True)
        out_img.pixels.foreach_set(canvas.ravel())
        out_img.filepath_raw = out_png
        out_img.file_format = "PNG"
        out_img.save()
        bpy.data.images.remove(out_img)
        print(f"[QA SHEET v0.2.20] Saved 1920x1080 backface-culled granite sculpt QA sheet -> {out_png}")
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)


# ===========================================================================
# MAIN ENTRYPOINT
# ===========================================================================
def main() -> int:
    only_shophouse = "--only-shophouse" in sys.argv
    granite_only = "--granite-only" in sys.argv
    if only_shophouse:
        print("=== SURGICAL REBUILD: kit_vn_dinhquan_town_shophouse_row.glb (QA-V0219-P1-01) ===")
        res_sh = build_06_kit_vn_dinhquan_town_shophouse_row()
        tku.clear_blender_scene()
        audit_stage17_outward_normals([res_sh])
        balcony_qa_png = os.path.join(tku.QA_DIR, "s17_shophouse_balcony_fix_qa.png")
        render_shophouse_balcony_upward_qa(balcony_qa_png)
        return 0

    if granite_only:
        print("=== BUILDING v0.2.20 (BSVN-040) DA BA CHONG GEOLOGICAL SCULPTING OVERHAUL (4 GRANITE GLBs) ===")
        results = [
            build_01_hero_dabachong_three_boulders(),
            build_02_kit_vn_granite_boulder_cluster(),
            build_07_prop_vn_granite_roadside_boulder(),
            build_08_hero_dabachong_chevron_cliff(),
        ]
        tku.clear_blender_scene()
        audit_stage17_outward_normals(results)

        tot_tris = sum(r["tris"] for r in results)
        tot_kb = sum(r["bytes"] for r in results) / 1024.0
        print(f"\n=== v0.2.20 GRANITE SUMMARY: 4/4 GLBs | Total Tris={tot_tris:,d} | Disk={tot_kb:.1f} KB ({tot_kb/1024:.2f} MB) ===")
        for r in results:
            ax, ay, az = r["aabb"]["x"], r["aabb"]["y"], r["aabb"]["z"]
            print(
                f"  {os.path.basename(r['path']):42s} | tris={r['tris']:4d} | {r['bytes']/1024:5.1f} KB | "
                f"W={ax[1]-ax[0]:5.2f} H={ay[1]-ay[0]:5.2f} D={az[1]-az[0]:5.2f} | "
                f"X={ax} Y={ay} Z={az} | COLOR_0={r['color_0_luma']}"
            )
        if "--skip-qa-render" not in sys.argv:
            render_v0220_granite_sculpt_qa_sheet(V0220_GRANITE_QA_PATH)
        return 0

    print("=== BUILDING STAGE 17 (v0.2.20 — seg_03_ql20_langa Km 03: Da Ba Chong & TT. Dinh Quan) (8 GLBs) ===")
    results = [
        build_01_hero_dabachong_three_boulders(),
        build_02_kit_vn_granite_boulder_cluster(),
        build_03_hero_dabachong_park_gate(),
        build_04_hero_dinhquan_repair_garage(),
        build_05_hero_dinhquan_market_hall(),
        build_06_kit_vn_dinhquan_town_shophouse_row(),
        build_07_prop_vn_granite_roadside_boulder(),
        build_08_hero_dabachong_chevron_cliff(),
    ]
    tku.clear_blender_scene()

    audit_stage17_outward_normals(results)

    tot_tris = sum(r["tris"] for r in results)
    tot_kb = sum(r["bytes"] for r in results) / 1024.0
    print(f"\n=== STAGE 17 SUMMARY: 8/8 GLBs | Total Tris={tot_tris:,d} | Disk={tot_kb:.1f} KB ({tot_kb/1024:.2f} MB) ===")
    for r in results:
        ax, ay, az = r["aabb"]["x"], r["aabb"]["y"], r["aabb"]["z"]
        print(
            f"  {os.path.basename(r['path']):42s} | tris={r['tris']:4d} | {r['bytes']/1024:5.1f} KB | "
            f"W={ax[1]-ax[0]:5.2f} H={ay[1]-ay[0]:5.2f} D={az[1]-az[0]:5.2f} | "
            f"X={ax} Y={ay} Z={az} | COLOR_0={r['color_0_luma']}"
        )

    if "--skip-qa-render" not in sys.argv:
        render_qa_contact_sheet(QA_SHEET_PATH)
        render_v0220_granite_sculpt_qa_sheet(V0220_GRANITE_QA_PATH)

    return 0


if __name__ == "__main__":
    sys.exit(main())
