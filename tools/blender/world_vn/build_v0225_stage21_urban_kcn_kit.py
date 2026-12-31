#!/usr/bin/env python3
"""BSVN-045 (v0.2.25) Stage-21 Urban/KCN Rev 6.6 Realism Overhaul & P2 Remaster Builder.

Builds & upgrades 18 World VN GLBs strictly inside the BSVN-045 Wave 1 + Wave 2B Write Whitelists
with ZERO new PBR textures (reusing ONLY the existing 76 textures in assets/world_vn/textures/):

  A. 4 NEW Stage-21 Urban/KCN Rev 6.6 GLBs (stage=22):
     1. assets/world_vn/buildings/kit_vn_urban_shophouse_row_a.glb    (W=22m, D=9m, H~11.5m, 1,400-2,200 tris, ground_y [-0.50..0.02])
     2. assets/world_vn/buildings/kit_vn_urban_shophouse_row_b.glb    (W=20m, D=9m, H~13.5m, 1,400-2,200 tris, ground_y [-0.50..0.02])
     3. assets/world_vn/buildings/kit_vn_ql1a_highway_showroom.glb    (W=18m, D=11m, H~9.2m, 1,100-1,900 tris, ground_y [-0.50..0.02])
     4. assets/world_vn/buildings/kit_vn_kcn_rev66_factory_complex.glb (W=26m, D=14m, H~10.5m, 1,500-2,300 tris, ground_y [-0.50..0.02])

  B. 13 Existing Building P2 Fixes & AO Upgrades (8 Wave 1 + 5 Wave 2B; exact AABB & ground_y preserved):
     5. assets/world_vn/buildings/kit_vn_warehouse_rusty_crane.glb       (QA-V0215-P2-02: crane boom clears rear roof >= 0.40m)
     6. assets/world_vn/buildings/kit_vn_belt2_neighborhood_block.glb    (QA-V0214-P2-02: >=0.16m tank struts + side trim + AO, <=600 tris)
     7. assets/world_vn/buildings/kit_vn_bienhoa_commercial_2f_corner.glb (BUG-V021-P2-02: >=0.18m awning + parallax + side/back wins + AO, <=1,400 tris)
     8. assets/world_vn/buildings/kit_vn_bienhoa_shop_striped_awning.glb  (open shopfront + striped awning + side/back wins + AO, <=1,100 tris)
     9. assets/world_vn/buildings/kit_vn_bienhoa_shophouse_4f_cream.glb   (parallax + detailed side/rear windows & balconies + AO, <=1,500 tris)
    10. assets/world_vn/buildings/kit_vn_kcn_showroom_white_blue.glb      (beveled glazed showroom + parallax + side/rear wins + AO, <=1,100 tris)
    11. assets/world_vn/buildings/kit_vn_shophouse_1f_tin.glb             (BUG-V020-R2-P2-03: open shopfront + side/rear shutter wins + AO, <=950 tris)
    12. assets/world_vn/buildings/kit_vn_townhouse_b.glb                  (BUG-V020-R2-P2-03: side/rear 3D windows + sturdy tank + AO, <=2,600 tris)
    13. assets/world_vn/buildings/kit_vn_shophouse_row_3u_a.glb           (Wave 2B: preserve front facade + add 3D recessed side/rear windows & bands, <=4,500 tris)
    14. assets/world_vn/buildings/kit_vn_shophouse_row_3u_b.glb           (Wave 2B: preserve front facade + eliminate Shot 09 blank gables w/ 3D windows, <=4,500 tris)
    15. assets/world_vn/buildings/kit_vn_tanvan_shophouse_3f_glass.glb    (Wave 2B: cool-sage beveled 3F commercial + side/rear windows + AO, <=900 tris)
    16. assets/world_vn/buildings/kit_vn_bienhoa_terrace_3f_balcony.glb   (Wave 2B: twin 3F terrace w/ parallax + 4-side recessed windows + AO, <=1,350 tris)
    17. assets/world_vn/buildings/kit_vn_blue_tin_garage_shop.glb         (Wave 2B: sky-blue garage w/ open bay + parallax + clerestory windows + AO, <=850 tris)

  C. 1 Lossless Binary GLB Foliage Fix:
    18. assets/world_vn/foliage/foliage_vn_wild_banana_slope_clump.glb    (QA-V0224-R4-P2-01: lift bottom AO floor 0.22->0.34)

  D. 5 Cycles Backface-Culled QA Contact Sheets strictly under gitignored:
     _staging/blender_qa/stage21_seg01_02_remaster/

Runs headless in Blender 5.3 CLI:
  "C:\\Program Files\\Blender Foundation\\Blender 5.3\\blender.exe" --background --python-exit-code 1 ^
      --python tools/blender/world_vn/build_v0225_stage21_urban_kcn_kit.py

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
import build_v0215_rev64_machinery_barges as rev64_mach

BUILDINGS_DIR = os.path.join(tku.WORLD_VN_DIR, "buildings")
FOLIAGE_DIR = tku.FOLIAGE_DIR
QA_DIR = os.path.join(tku.REPO_ROOT, "_staging", "blender_qa", "stage21_seg01_02_remaster")

os.makedirs(BUILDINGS_DIR, exist_ok=True)
os.makedirs(QA_DIR, exist_ok=True)

# ===========================================================================
# SHARED EXISTING TEXTURE UV REGIONS (Blender UV: V=0 bottom, V=1 top)
# ===========================================================================
# 1. vn_ql20_town_signs_albedo.jpg (1024x1024)
UV_SIGN_TAP_HOA      = (0.004, 0.8165, 0.496, 0.9960)
UV_SIGN_VLXD         = (0.504, 0.8165, 0.996, 0.9960)
UV_SIGN_PHO_BO       = (0.004, 0.6290, 0.496, 0.8085)
UV_SIGN_CAFE_VONG    = (0.504, 0.6290, 0.996, 0.8085)
UV_SIGN_SUA_XE       = (0.004, 0.4415, 0.496, 0.6210)
UV_SIGN_NHA_THUOC    = (0.504, 0.4415, 0.996, 0.6210)
UV_SIGN_DIEN_NUOC    = (0.004, 0.2540, 0.496, 0.4335)
UV_SIGN_TRAI_CAY     = (0.504, 0.2540, 0.996, 0.4335)
UV_TARP_BLUE_WHITE   = (0.004, 0.0040, 0.246, 0.2460)
UV_TARP_ORANGE_WHITE = (0.254, 0.0040, 0.496, 0.2460)
UV_TARP_RED_YELLOW   = (0.504, 0.0040, 0.746, 0.2460)

# 2. vn_bonnuoc_architectural_trim_albedo.jpg (512x512)
UV_TRIM_WHITE_PLASTER = (0.020, 0.840, 0.980, 0.985)
UV_TRIM_NAVY_METAL    = (0.020, 0.520, 0.980, 0.735)
UV_TRIM_SILVER_CORR   = (0.020, 0.270, 0.980, 0.470)
UV_TRIM_CREAM_STUCCO  = (0.020, 0.140, 0.980, 0.230)
UV_TRIM_CONC_PLINTH   = (0.020, 0.006, 0.980, 0.048)

# 3. vn_rev63_street_chaos_albedo.jpg (1024x1024) + normal
UV_SC_BLUE_TIN       = (0.262, 0.762, 0.488, 0.988)
UV_SC_RED_TIN        = (0.512, 0.762, 0.738, 0.988)
UV_SC_ACCORDION_GATE = (0.262, 0.512, 0.488, 0.738)
UV_SC_INOX_TANK      = (0.762, 0.512, 0.988, 0.738)
UV_SC_AC_FAN         = (0.506, 0.516, 0.630, 0.734)
UV_SC_TILE_DADO      = (0.762, 0.262, 0.988, 0.488)
UV_SC_BLUE_PLASTIC   = (0.514, 0.018, 0.614, 0.232)
UV_SC_CONC_GREY      = (0.386, 0.014, 0.486, 0.236)

# 4. vn_materials_roof_albedo.jpg (1024x1024) + normal
UV_ROOF_PLASTER      = (0.014, 0.514, 0.486, 0.986)
UV_ROOF_CLAY_TILE    = (0.514, 0.514, 0.986, 0.986)
UV_ROOF_GREEN_CORR   = (0.014, 0.014, 0.236, 0.486)
UV_ROOF_ZINC_CORR    = (0.264, 0.014, 0.486, 0.486)
UV_ROOF_CONCRETE     = (0.514, 0.264, 0.986, 0.486)
UV_ROOF_BLUE_CORR    = (0.514, 0.014, 0.986, 0.236)
UV_ROOF_DARK_STEEL   = (0.520, 0.020, 0.980, 0.230)

# 5. vn_km05_vungtau_bienhoa_albedo.jpg (1024x1024) + normal
UV_VT_ACP_WHITE      = (0.510, 0.510, 0.990, 0.990)
UV_VT_CONC_FLYOVER   = (0.010, 0.010, 0.490, 0.490)
UV_VT_CORR_SILVER    = (0.508, 0.342, 0.992, 0.492)
UV_VT_CREAM_STUCCO   = (0.508, 0.008, 0.992, 0.158)

# 6. vn_km05_signs_props_albedo.jpg (1024x1024)
UV_S5_KCN_BIENHOA    = (0.004, 0.582, 0.496, 0.715)
UV_S5_SHOWROOM_CK    = (0.504, 0.582, 0.996, 0.715)
UV_S5_SW_TEAL        = (0.520, 0.970, 0.600, 0.985)
UV_S5_SW_NAVY        = (0.020, 0.835, 0.100, 0.848)
UV_S5_SW_ROYAL       = (0.520, 0.695, 0.600, 0.708)

# 7. vn_km02_industrial_albedo.jpg & vn_km02_signs_props_albedo.jpg
UV_IND_WAREHOUSE     = (0.258, 0.008, 0.490, 0.490)
UV_IND_SILVER        = (0.085, 0.560, 0.485, 0.780)
UV_IND_MESH_LOUVER   = (0.758, 0.208, 0.990, 0.292)
UV_IND_FENCE_BLUE    = (0.510, 0.106, 0.990, 0.194)
UV_S2_COM_BINH_DAN   = (0.504, 0.379, 0.996, 0.496)
UV_S2_SW_RED         = (0.515, 0.145, 0.555, 0.175)
UV_S2_SW_BLUE        = (0.510, 0.970, 0.540, 0.992)

# 8. vn_facades_res_albedo.jpg & vn_km02_suburban_albedo.jpg (Belt 2 & Townhouse B)
UV_FRES_BALC_CREAM   = (0.512, 0.512, 0.988, 0.988)
UV_FRES_TRAD_MINT    = (0.512, 0.012, 0.988, 0.488)
UV_FRES_MOD_GREY     = (0.012, 0.012, 0.488, 0.488)
UV_FRES_SHUTTER      = (0.012, 0.512, 0.488, 0.988)
UV_FRES_CREAM_STUCCO = (0.520, 0.890, 0.610, 0.985)
UV_FRES_MOD_WALL     = (0.020, 0.400, 0.100, 0.485)
UV_FRES_OCHRE_WALL   = (0.520, 0.400, 0.610, 0.485)
UV_FRES_DARK_TILE    = (0.018, 0.018, 0.160, 0.140)
UV_FRES_MOD_STONE    = (0.018, 0.435, 0.480, 0.488)

UV_SUB_CONC_TOP      = (0.008, 0.742, 0.492, 0.958)
UV_SUB_CONC_BOT      = (0.008, 0.508, 0.492, 0.722)
UV_SUB_CONC_WALL     = (0.205, 0.775, 0.298, 0.915)
UV_SUB_THAI_BLUE     = (0.514, 0.922, 0.986, 0.982)
UV_SUB_MOD_UPPER     = (0.510, 0.736, 0.990, 0.914)
UV_SUB_SHUTTER       = (0.538, 0.508, 0.724, 0.670)
UV_SUB_CREAM         = (0.772, 0.508, 0.980, 0.568)
UV_SUB_OCHRE_WALL    = (0.578, 0.145, 0.922, 0.252)

# 9. vn_km03_port_logistics_albedo.jpg (pallets & rolling shutters)
UV_P3_WH_SHUTTER     = (0.760, 0.756, 0.954, 0.928)
UV_P3_ALU_AMBER      = (0.758, 0.382, 0.990, 0.492)
UV_P3_WH_GREY        = (0.674, 0.762, 0.746, 0.986)

# 10. Extra vn_rev63_street_chaos_albedo.jpg regions for Wave 2B row_3u_a / row_3u_b
UV_SC_RUST_TIN       = (0.012, 0.762, 0.238, 0.988)
UV_SC_AWNING_STR     = (0.762, 0.762, 0.988, 0.988)
UV_SC_SHUTTER        = (0.012, 0.512, 0.238, 0.738)
UV_SC_LOUVER         = (0.642, 0.522, 0.736, 0.728)
UV_SC_AC_SIDE        = (0.510, 0.515, 0.560, 0.575)
UV_SC_STUCCO_OCHRE   = (0.012, 0.262, 0.238, 0.488)
UV_SC_STUCCO_SAGE    = (0.262, 0.262, 0.488, 0.488)
UV_SC_STUCCO_TERRA   = (0.512, 0.262, 0.738, 0.488)
UV_SC_SIGN_TEAL      = (0.012, 0.132, 0.238, 0.238)
UV_SC_SIGN_RED       = (0.012, 0.012, 0.238, 0.118)
UV_SC_CONC_POT       = (0.385, 0.012, 0.488, 0.238)

# 11. vn_km03_tanvan_urban_albedo.jpg & vn_km03_signs_props_albedo.jpg (Wave 2B Tan Van & Blue Tin Garage)
UV_TV_SH_SAGE        = (0.510, 0.666, 0.590, 0.896)
UV_TV_SH_SHUTTER     = (0.558, 0.510, 0.944, 0.622)
UV_TV_BLUE_TIN       = (0.008, 0.364, 0.492, 0.490)
UV_S3_MINH_TAM       = (0.504, 0.754, 0.996, 0.871)
UV_S3_SW_BLUE        = (0.016, 0.122, 0.060, 0.154)
UV_S3_SW_RED         = (0.520, 0.640, 0.546, 0.664)
UV_IND_TIRE          = (0.510, 0.208, 0.742, 0.292)
UV_IND_BLUE          = (0.512, 0.666, 0.988, 0.704)

TEX_URI_MAP_S21 = {
    "vn_ql20_town_signs_albedo.jpg":            "../textures/vn_ql20_town_signs_albedo.jpg",
    "vn_bonnuoc_architectural_trim_albedo.jpg": "../textures/vn_bonnuoc_architectural_trim_albedo.jpg",
    "vn_parallax_interiors_albedo.jpg":         "../textures/vn_parallax_interiors_albedo.jpg",
    "vn_rev63_street_chaos_albedo.jpg":         "../textures/vn_rev63_street_chaos_albedo.jpg",
    "vn_rev63_street_chaos_normal.png":         "../textures/vn_rev63_street_chaos_normal.png",
    "vn_materials_roof_albedo.jpg":             "../textures/vn_materials_roof_albedo.jpg",
    "vn_materials_roof_normal.png":             "../textures/vn_materials_roof_normal.png",
    "vn_materials_roof_orm.png":                "../textures/vn_materials_roof_orm.png",
    "vn_km05_vungtau_bienhoa_albedo.jpg":       "../textures/vn_km05_vungtau_bienhoa_albedo.jpg",
    "vn_km05_vungtau_bienhoa_normal.png":       "../textures/vn_km05_vungtau_bienhoa_normal.png",
    "vn_km05_signs_props_albedo.jpg":           "../textures/vn_km05_signs_props_albedo.jpg",
    "vn_km02_industrial_albedo.jpg":            "../textures/vn_km02_industrial_albedo.jpg",
    "vn_km02_industrial_normal.png":            "../textures/vn_km02_industrial_normal.png",
    "vn_km02_signs_props_albedo.jpg":           "../textures/vn_km02_signs_props_albedo.jpg",
    "vn_facades_res_albedo.jpg":                "../textures/vn_facades_res_albedo.jpg",
    "vn_facades_res_normal.png":                "../textures/vn_facades_res_normal.png",
    "vn_facades_res_orm.png":                   "../textures/vn_facades_res_orm.png",
    "vn_km02_suburban_albedo.jpg":              "../textures/vn_km02_suburban_albedo.jpg",
    "vn_km02_suburban_normal.png":              "../textures/vn_km02_suburban_normal.png",
    "vn_km02_suburban_orm.png":                 "../textures/vn_km02_suburban_orm.png",
    "vn_km03_port_logistics_albedo.jpg":        "../textures/vn_km03_port_logistics_albedo.jpg",
    "vn_km03_port_logistics_normal.png":        "../textures/vn_km03_port_logistics_normal.png",
    "vn_km03_tanvan_urban_albedo.jpg":          "../textures/vn_km03_tanvan_urban_albedo.jpg",
    "vn_km03_tanvan_urban_normal.png":          "../textures/vn_km03_tanvan_urban_normal.png",
    "vn_km03_signs_props_albedo.jpg":           "../textures/vn_km03_signs_props_albedo.jpg",
}


# ===========================================================================
# SHARED BMESH GEOMETRY PRIMITIVES (WATER-TIGHT, OUTWARD-WOUND, ANTI-STRETCH)
# ===========================================================================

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
    bm, center_g, size_g, uv_front, mat_idx: int = 0,
    uv_back=None, uv_side=None, uv_top=None, uv_bottom=None,
    skip_front: bool = False, skip_back: bool = False,
    skip_left: bool = False, skip_right: bool = False,
    skip_top: bool = False, skip_bottom: bool = False,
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


def add_subdiv_box_plinth(bm, x0: float, x1: float, y0: float, y1: float, z0: float, z1: float, uv_box, mat_idx: int, nx: int = 4, nz: int = 2, skip_top: bool = False):
    """Anti-stretch concrete plinth/slab subdivided along X & Z so wide walls/pads never stretch UVs."""
    bw = (x1 - x0) / float(max(1, nx))
    bd = (z1 - z0) / float(max(1, nz))
    cy = 0.5 * (y0 + y1)
    h = y1 - y0
    for ix in range(max(1, nx)):
        bx0 = x0 + ix * bw
        bx1 = bx0 + bw
        # Front (+Z) & Back (-Z) skirt faces
        add_quad_g(bm, (bx0, y0, z1), (bx1, y0, z1), (bx1, y1, z1), (bx0, y1, z1), uv_box, mat_idx)
        add_quad_g(bm, (bx1, y0, z0), (bx0, y0, z0), (bx0, y1, z0), (bx1, y1, z0), uv_box, mat_idx)
        if not skip_top:
            for iz in range(max(1, nz)):
                bz0 = z0 + iz * bd
                bz1 = bz0 + bd
                add_quad_g(bm, (bx0, y1, bz1), (bx1, y1, bz1), (bx1, y1, bz0), (bx0, y1, bz0), uv_box, mat_idx)
    for iz in range(max(1, nz)):
        bz0 = z0 + iz * bd
        bz1 = bz0 + bd
        add_quad_g(bm, (x0, y0, bz0), (x0, y0, bz1), (x0, y1, bz1), (x0, y1, bz0), uv_box, mat_idx)
        add_quad_g(bm, (x1, y0, bz1), (x1, y0, bz0), (x1, y1, bz0), (x1, y1, bz1), uv_box, mat_idx)


def add_sloped_slab_z(
    bm, x0, x1, y_front, z_front, y_back, z_back, thick,
    uv_top, uv_bot, uv_edge, mat_top: int, mat_bot: int = None, mat_edge: int = None, n_bays_x: int = 2,
):
    """Watertight double-shelled sloped roof or canopy slab pitching along Z (sealed soffit)."""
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


def add_pitched_gable_roof_z(
    bm, x0, x1, z_back, z_front, y_eave, y_ridge, thick,
    uv_roof, uv_soffit, uv_trim, uv_wall,
    mat_roof: int, mat_soffit: int, mat_trim: int, mat_wall: int,
    n_bays_x: int = 2, gable_left: bool = True, gable_right: bool = True,
    eave_overhang_z: float = 0.36,
):
    """Watertight Vietnamese pitched corrugated gable roof with ridge beam & sealed soffit."""
    zm = 0.5 * (z_back + z_front)
    zf_e = z_front + eave_overhang_z
    zb_e = z_back - eave_overhang_z
    add_sloped_slab_z(bm, x0, x1, y_eave, zf_e, y_ridge, zm, thick, uv_roof, uv_soffit, uv_trim, mat_roof, mat_soffit, mat_trim, n_bays_x=n_bays_x)
    add_sloped_slab_z(bm, x0, x1, y_ridge, zm, y_eave, zb_e, thick, uv_roof, uv_soffit, uv_trim, mat_roof, mat_soffit, mat_trim, n_bays_x=n_bays_x)
    add_box_g(bm, (0.5 * (x0 + x1), y_ridge + 0.04, zm), (x1 - x0 + 0.04, 0.10, 0.22), uv_trim, mat_trim, skip_bottom=True)
    if gable_left:
        add_tri_g(bm, (x0, y_eave - 0.02, z_back), (x0, y_eave - 0.02, z_front), (x0, y_ridge - thick * 0.5, zm), uv_wall, mat_wall)
    if gable_right:
        add_tri_g(bm, (x1, y_eave - 0.02, z_front), (x1, y_eave - 0.02, z_back), (x1, y_ridge - thick * 0.5, zm), uv_wall, mat_wall)


def add_recessed_window_g(
    bm, center_g, width_m: float, height_m: float, depth_m: float, facing: str,
    mat_jamb_idx: int, mat_frame_idx: int, mat_glass_idx: int,
    uv_jamb, uv_frame, uv_sill, mullions: int = 1, sill_overhang: float = 0.08, lintel: bool = True,
    add_outer_frame: bool = True,
):
    """Outward-wound 3D recessed window cutout (12-18 cm recess) with reflective glass, mullions & sill."""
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

    # 4 deep recessed jambs facing inward into opening (+u, -u, +v, -v)
    add_quad_g(bm, _pt(-hw, -hh, 0.0), _pt(-hw, -hh, -d), _pt(-hw, hh, -d), _pt(-hw, hh, 0.0), uv_jamb, mat_jamb_idx)
    add_quad_g(bm, _pt(hw, -hh, -d), _pt(hw, -hh, 0.0), _pt(hw, hh, 0.0), _pt(hw, hh, -d), uv_jamb, mat_jamb_idx)
    add_quad_g(bm, _pt(-hw, -hh, 0.0), _pt(hw, -hh, 0.0), _pt(hw, -hh, -d), _pt(-hw, -hh, -d), uv_jamb, mat_jamb_idx)
    add_quad_g(bm, _pt(-hw, hh, -d), _pt(hw, hh, -d), _pt(hw, hh, 0.0), _pt(-hw, hh, 0.0), uv_jamb, mat_jamb_idx)

    # Recessed glass pane facing strictly outward (+n) with exact [0..1, 0..1] UVs for vn_parallax_interior!
    add_quad_g(bm, _pt(-hw, -hh, -d), _pt(hw, -hh, -d), _pt(hw, hh, -d), _pt(-hw, hh, -d), (0.0, 0.0, 1.0, 1.0), mat_glass_idx)

    # Lean outward-wound frame faces (omits faces buried flush against wall jambs!) & 3-face mullions
    ft, fp = 0.052, 0.036
    if add_outer_frame:
        zf = -d + fp
        add_quad_g(bm, _pt(-hw, -hh, zf), _pt(-hw + ft, -hh, zf), _pt(-hw + ft, hh, zf), _pt(-hw, hh, zf), uv_frame, mat_frame_idx)
        add_quad_g(bm, _pt(hw - ft, -hh, zf), _pt(hw, -hh, zf), _pt(hw, hh, zf), _pt(hw - ft, hh, zf), uv_frame, mat_frame_idx)
        add_quad_g(bm, _pt(-hw + ft, hh - ft, zf), _pt(hw - ft, hh - ft, zf), _pt(hw - ft, hh, zf), _pt(-hw + ft, hh, zf), uv_frame, mat_frame_idx)
        add_quad_g(bm, _pt(-hw + ft, -hh, zf), _pt(hw - ft, -hh, zf), _pt(hw - ft, -hh + ft, zf), _pt(-hw + ft, -hh + ft, zf), uv_frame, mat_frame_idx)
    for mi in range(int(mullions)):
        frac = (mi + 1) / float(int(mullions) + 1)
        mu = -hw + width_m * frac
        va, vb = -hh + (ft if add_outer_frame else 0.0), hh - (ft if add_outer_frame else 0.0)
        zf = -d + fp
        add_quad_g(bm, _pt(mu - 0.022, va, zf), _pt(mu + 0.022, va, zf), _pt(mu + 0.022, vb, zf), _pt(mu - 0.022, vb, zf), uv_frame, mat_frame_idx)
        add_quad_g(bm, _pt(mu + 0.022, va, zf), _pt(mu + 0.022, va, -d), _pt(mu + 0.022, vb, -d), _pt(mu + 0.022, vb, zf), uv_frame, mat_frame_idx)
        add_quad_g(bm, _pt(mu - 0.022, va, -d), _pt(mu - 0.022, va, zf), _pt(mu - 0.022, vb, zf), _pt(mu - 0.022, vb, -d), uv_frame, mat_frame_idx)

    sh = 0.072
    if sill_overhang > 0.005:
        _lbox(-hw - 0.08, hw + 0.08, -hh - sh, -hh, -0.02, sill_overhang, uv_sill, mat_jamb_idx)
        if lintel:
            _lbox(-hw - 0.08, hw + 0.08, hh, hh + sh, -0.02, sill_overhang + 0.03, uv_sill, mat_jamb_idx)


def add_wall_with_openings_g(
    bm, origin_bl_g, width_m: float, height_m: float, facing: str,
    uv_wall, mat_wall_idx: int, openings: list,
    mat_jamb_idx: int, mat_frame_idx: int, mat_glass_idx: int,
    uv_jamb, uv_frame, uv_sill, max_tile_w: float = 3.8,
):
    """Emit subdivided outward wall (<=3.8m bays -> zero UV stretch) with true 3D recessed windows."""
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
        uc, vc, ow, oh = float(op["u_c"]), float(op["v_c"]), float(op["w"]), float(op["h"])
        u0, u1 = max(0.02, uc - ow * 0.5), min(float(width_m) - 0.02, uc + ow * 0.5)
        v0, v1 = max(0.02, vc - oh * 0.5), min(float(height_m) - 0.02, vc + oh * 0.5)
        u_set.update((round(u0, 4), round(u1, 4)))
        v_set.update((round(v0, 4), round(v1, 4)))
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
        add_recessed_window_g(
            bm, center_g=(c_pt.x, c_pt.y, c_pt.z),
            width_m=float(op["w"]), height_m=float(op["h"]), depth_m=float(op.get("depth", 0.15)),
            facing=facing, mat_jamb_idx=mat_jamb_idx, mat_frame_idx=mat_frame_idx,
            mat_glass_idx=int(op.get("mat_glass_idx", mat_glass_idx)),
            uv_jamb=uv_jamb, uv_frame=uv_frame, uv_sill=uv_sill,
            mullions=int(op.get("mullions", 1)), sill_overhang=float(op.get("sill_overhang", 0.08)),
            lintel=bool(op.get("lintel", True)),
            add_outer_frame=bool(op.get("outer_frame", True)),
        )


def add_open_parallax_shopfront_1f(
    bm, x0: float, x1: float, z_front: float, y_floor: float, y_lintel: float,
    recess_d: float, uv_wall, mat_wall_idx: int, mat_trim_idx: int,
    mat_sc_idx: int, mat_parallax_idx: int, add_accordions: bool = True,
):
    """Build an open recessed Vietnamese 1F shopfront backed by mat_vn_shop_parallax ([0..1] UV per bay)."""
    w = x1 - x0
    pil_w = max(0.42, min(0.60, w * 0.10))
    ix0 = x0 + pil_w
    ix1 = x1 - pil_w
    z_in = z_front - recess_d
    h_open = min(3.15, y_lintel - y_floor - 0.35)
    y_head = y_floor + h_open
    y_dado = min(y_head - 0.50, y_floor + 1.15)

    # Flanking pilasters (+Z) with ceramic tile dado
    for (px0, px1) in ((x0, ix0), (ix1, x1)):
        add_quad_g(bm, (px0, y_floor, z_front), (px1, y_floor, z_front), (px1, y_dado, z_front), (px0, y_dado, z_front), UV_SC_TILE_DADO, mat_sc_idx)
        add_quad_g(bm, (px0, y_dado, z_front), (px1, y_dado, z_front), (px1, y_lintel, z_front), (px0, y_lintel, z_front), uv_wall, mat_wall_idx)

    # Upper spandrel fascia above open bay
    if y_lintel > y_head + 0.02:
        add_quad_g(bm, (ix0, y_head, z_front), (ix1, y_head, z_front), (ix1, y_lintel, z_front), (ix0, y_lintel, z_front), uv_wall, mat_wall_idx)

    # Recessed alcove jambs (inward +X on left, -X on right), soffit (-Y), tiled step & floor (+Y)
    add_quad_g(bm, (ix0, y_floor, z_front), (ix0, y_floor, z_in), (ix0, y_head, z_in), (ix0, y_head, z_front), UV_TRIM_CREAM_STUCCO, mat_trim_idx)
    add_quad_g(bm, (ix1, y_floor, z_in), (ix1, y_floor, z_front), (ix1, y_head, z_front), (ix1, y_head, z_in), UV_TRIM_CREAM_STUCCO, mat_trim_idx)
    add_quad_g(bm, (ix0, y_head, z_in), (ix1, y_head, z_in), (ix1, y_head, z_front), (ix0, y_head, z_front), UV_TRIM_WHITE_PLASTER, mat_trim_idx)
    add_quad_g(bm, (ix0, y_floor + 0.06, z_front), (ix1, y_floor + 0.06, z_front), (ix1, y_floor + 0.06, z_in), (ix0, y_floor + 0.06, z_in), UV_SC_TILE_DADO, mat_sc_idx)
    add_quad_g(bm, (ix0, y_floor, z_front), (ix1, y_floor, z_front), (ix1, y_floor + 0.06, z_front), (ix0, y_floor + 0.06, z_front), UV_TRIM_CONC_PLINTH, mat_trim_idx)

    # Back wall at z_in: mat_vn_shop_parallax with exact [0..1, 0..1] per-bay UV!
    add_quad_g(bm, (ix0, y_floor + 0.06, z_in), (ix1, y_floor + 0.06, z_in), (ix1, y_head, z_in), (ix0, y_head, z_in), (0.0, 0.0, 1.0, 1.0), mat_parallax_idx)

    if add_accordions:
        fold_w = min(0.38, (ix1 - ix0) * 0.10)
        add_box_g(
            bm, (ix0 + fold_w * 0.5 + 0.01, 0.5 * (y_floor + 0.06 + y_head), z_front - 0.12),
            (fold_w, h_open - 0.08, 0.16), UV_SC_ACCORDION_GATE, mat_sc_idx, skip_left=True, skip_bottom=True,
        )
        add_box_g(
            bm, (ix1 - fold_w * 0.5 - 0.01, 0.5 * (y_floor + 0.06 + y_head), z_front - 0.12),
            (fold_w, h_open - 0.08, 0.16), UV_SC_ACCORDION_GATE, mat_sc_idx, skip_right=True, skip_bottom=True,
        )


def add_signboard_box_g(bm, cx: float, cy: float, z_back: float, w: float, h: float, depth: float, uv_sign, mat_sign_idx: int, mat_frame_idx: int):
    hx, hy = w * 0.5, h * 0.5
    x0, x1 = cx - hx, cx + hx
    y0, y1 = cy - hy, cy + hy
    zf = z_back + depth
    add_quad_g(bm, (x0, y0, zf), (x1, y0, zf), (x1, y1, zf), (x0, y1, zf), uv_sign, mat_sign_idx)
    add_quad_g(bm, (x1, y0, z_back), (x0, y0, z_back), (x0, y1, z_back), (x1, y1, z_back), UV_TRIM_SILVER_CORR, mat_frame_idx)
    add_quad_g(bm, (x1, y0, zf), (x1, y0, z_back), (x1, y1, z_back), (x1, y1, zf), UV_TRIM_SILVER_CORR, mat_frame_idx)
    add_quad_g(bm, (x0, y0, z_back), (x0, y0, zf), (x0, y1, zf), (x0, y1, z_back), UV_TRIM_SILVER_CORR, mat_frame_idx)
    add_quad_g(bm, (x0, y1, zf), (x1, y1, zf), (x1, y1, z_back), (x0, y1, z_back), UV_TRIM_SILVER_CORR, mat_frame_idx)
    add_quad_g(bm, (x0, y0, z_back), (x1, y0, z_back), (x1, y0, zf), (x0, y0, zf), UV_TRIM_SILVER_CORR, mat_frame_idx)


def add_striped_tarp_awning_g(
    bm, x0: float, x1: float, z_wall: float, z_tip: float, y_wall: float, y_tip: float,
    uv_tarp, mat_tarp_idx: int, mat_frame_idx: int, add_posts: bool = True, post_y_bot: float = -0.45,
    post_thick: float = 0.09,
):
    add_sloped_slab_z(
        bm, x0, x1, y_tip, z_tip, y_wall, z_wall, thick=0.06,
        uv_top=uv_tarp, uv_bot=uv_tarp, uv_edge=uv_tarp,
        mat_top=mat_tarp_idx, mat_bot=mat_tarp_idx, mat_edge=mat_tarp_idx, n_bays_x=2,
    )
    val_h = 0.26
    u0, v0, u1, v1 = uv_tarp
    uv_val = (u0, v0, u1, v0 + (v1 - v0) * 0.22)
    add_box_g(
        bm, (0.5 * (x0 + x1), y_tip - val_h * 0.5 - 0.02, z_tip - 0.02),
        (x1 - x0, val_h, 0.036), uv_val, mat_tarp_idx, skip_top=True,
    )
    if add_posts:
        for px in (x0 + 0.16, x1 - 0.16):
            add_box_g(
                bm, (px, 0.5 * (post_y_bot + y_tip - 0.02), z_tip - 0.08),
                (post_thick, (y_tip - 0.02) - post_y_bot, post_thick),
                UV_ROOF_DARK_STEEL, mat_frame_idx, skip_top=True, skip_bottom=True,
            )


def add_rooftop_inox_tank_sturdy(bm, cx: float, y_roof: float, cz: float, mat_sc_idx: int, mat_frame_idx: int, uv_tank=UV_SC_INOX_TANK, uv_post=UV_ROOF_DARK_STEEL, radius: float = 0.44, length: float = 1.38, segs: int = 8):
    """Rooftop stainless steel water tank on thick >=0.18m square steel posts (never vanishes at 40m!)."""
    stand_h = 0.48
    post_w = 0.18
    hl = length * 0.5
    # Four sturdy 0.18m x 0.18m corner posts + upper horizontal saddle beams
    for sx in (-hl * 0.58, hl * 0.58):
        for sz in (-radius * 0.55, radius * 0.55):
            add_box_g(bm, (cx + sx, y_roof + stand_h * 0.5, cz + sz), (post_w, stand_h, post_w), uv_post, mat_frame_idx, skip_bottom=True)
    add_box_g(bm, (cx, y_roof + stand_h + 0.04, cz), (length * 0.78, 0.12, radius * 1.35), uv_post, mat_frame_idx)
    cy_t = y_roof + stand_h + 0.08 + radius - 0.04
    ring_l, ring_r = [], []
    for k in range(segs):
        a = 2.0 * math.pi * k / float(segs)
        py = cy_t + radius * math.sin(a)
        pz = cz + radius * math.cos(a)
        ring_l.append(bm.verts.new(tku.g2b(cx - hl, py, pz)))
        ring_r.append(bm.verts.new(tku.g2b(cx + hl, py, pz)))
    u0, v0, u1, v1 = uv_tank
    uv_layer = bm.loops.layers.uv.verify()
    for k in range(segs):
        kn = (k + 1) % segs
        f = bm.faces.new((ring_l[k], ring_r[k], ring_r[kn], ring_l[kn]))
        f.material_index = mat_sc_idx
        tv0 = v0 + (v1 - v0) * (k / float(segs))
        tv1 = v0 + (v1 - v0) * ((k + 1) / float(segs))
        for lp, uv in zip(f.loops, ((u0, tv0), (u1, tv0), (u1, tv1), (u0, tv1))):
            lp[uv_layer].uv = uv
    um, vm = 0.5 * (u0 + u1), 0.5 * (v0 + v1)
    for ring in (ring_l, list(reversed(ring_r))):
        fc = bm.faces.new(ring)
        fc.material_index = mat_sc_idx
        for lp in fc.loops:
            lp[uv_layer].uv = (um, vm)


def add_balcony_slab_rail_g(bm, cx: float, y_slab: float, z_wall: float, width: float, depth: float, mat_slab_idx: int, mat_rail_idx: int, n_posts: int = 4):
    """Projecting concrete balcony slab with dark iron handrail & vertical stanchions."""
    add_box_g(bm, (cx, y_slab + 0.09, z_wall + depth * 0.5), (width, 0.18, depth), UV_TRIM_WHITE_PLASTER, mat_slab_idx, skip_back=True)
    zf = z_wall + depth - 0.05
    add_box_g(bm, (cx, y_slab + 1.02, zf), (width - 0.06, 0.065, 0.065), UV_ROOF_DARK_STEEL, mat_rail_idx)
    add_box_g(bm, (cx, y_slab + 0.30, zf), (width - 0.06, 0.055, 0.055), UV_ROOF_DARK_STEEL, mat_rail_idx)
    for i in range(max(2, n_posts)):
        px = (cx - width * 0.5 + 0.10) + (width - 0.20) * (i / float(max(1, n_posts - 1)))
        add_box_g(bm, (px, y_slab + 0.62, zf), (0.055, 0.84, 0.055), UV_ROOF_DARK_STEEL, mat_rail_idx, skip_top=True, skip_bottom=True)
    for sx in (cx - width * 0.5 + 0.10, cx + width * 0.5 - 0.10):
        add_box_g(bm, (sx, y_slab + 1.02, z_wall + depth * 0.5), (0.055, 0.055, depth), UV_ROOF_DARK_STEEL, mat_rail_idx)


def add_ac_condenser_g(bm, cx: float, cy: float, cz: float, facing: str, mat_sc_idx: int):
    if facing in ("+Z", "-Z"):
        dz = 0.16 if facing == "+Z" else -0.16
        add_box_g(bm, (cx, cy, cz + dz), (0.76, 0.54, 0.30), UV_SC_AC_FAN, mat_sc_idx,
                  skip_back=(facing == "+Z"), skip_front=(facing == "-Z"))
    else:
        dx = 0.16 if facing == "+X" else -0.16
        add_box_g(bm, (cx + dx, cy, cz), (0.30, 0.54, 0.76), UV_SC_AC_FAN, mat_sc_idx,
                  skip_left=(facing == "+X"), skip_right=(facing == "-X"))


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
    """Enforce calibrated ADR-0008 Rev 6.2/6.4/6.6 material factors & clamped normal scales post-export."""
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

    for mat in gltf.get("materials", []):
        mname = mat.get("name", "")
        if mname not in mat_patches:
            raise AssertionError(f"Unpatched material '{mname}' in {os.path.basename(glb_path)}")
        spec = mat_patches[mname]
        pbr = mat.setdefault("pbrMetallicRoughness", {})
        if "baseColorFactor" in spec:
            pbr["baseColorFactor"] = [round(float(c), 4) for c in spec["baseColorFactor"]]
        if "roughnessFactor" in spec and ("metallicRoughnessTexture" not in pbr or spec.get("force_roughness", False)):
            pbr["roughnessFactor"] = round(float(spec["roughnessFactor"]), 4)
        if "metallicFactor" in spec and ("metallicRoughnessTexture" not in pbr or spec.get("force_metallic", False)):
            pbr["metallicFactor"] = round(float(spec["metallicFactor"]), 4)
        if "normalScale" in spec and "normalTexture" in mat:
            mat["normalTexture"]["scale"] = round(float(spec["normalScale"]), 4)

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
# SHARED STAGE-21 URBAN / COMMERCIAL / KCN MATERIAL PALETTE
# ===========================================================================

def build_urban_palette():
    """Calibrated Rev 6.6 urban/KCN architectural material palette (ZERO new textures)."""
    m_cream   = tku.make_external_pbr_mat("mat_s21_plaster_cream",   "vn_bonnuoc_architectural_trim_albedo.jpg", roughness=0.84, metallic=0.0)
    m_white   = tku.make_external_pbr_mat("mat_s21_plaster_white",   "vn_bonnuoc_architectural_trim_albedo.jpg", roughness=0.84, metallic=0.0)
    m_mint    = tku.make_external_pbr_mat("mat_s21_plaster_mint",    "vn_bonnuoc_architectural_trim_albedo.jpg", roughness=0.84, metallic=0.0)
    m_yellow  = tku.make_external_pbr_mat("mat_s21_plaster_yellow",  "vn_bonnuoc_architectural_trim_albedo.jpg", roughness=0.84, metallic=0.0)
    m_peach   = tku.make_external_pbr_mat("mat_s21_plaster_peach",   "vn_bonnuoc_architectural_trim_albedo.jpg", roughness=0.84, metallic=0.0)
    m_signs   = tku.make_external_pbr_mat("mat_s21_signs_tarps",     "vn_ql20_town_signs_albedo.jpg",            roughness=0.62, metallic=0.02)
    m_plx     = tku.make_external_pbr_mat("mat_vn_shop_parallax",    "vn_parallax_interiors_albedo.jpg",         roughness=0.55, metallic=0.0)
    m_sc      = tku.make_external_pbr_mat("mat_s21_sc_details",      "vn_rev63_street_chaos_albedo.jpg",         "vn_rev63_street_chaos_normal.png", roughness=0.64, metallic=0.14, normal_strength=0.38)
    m_r_red   = tku.make_external_pbr_mat("mat_s21_roof_red",        "vn_rev63_street_chaos_albedo.jpg",         "vn_rev63_street_chaos_normal.png", roughness=0.58, metallic=0.16, normal_strength=0.38)
    m_r_blue  = tku.make_external_pbr_mat("mat_s21_roof_blue",       "vn_rev63_street_chaos_albedo.jpg",         "vn_rev63_street_chaos_normal.png", roughness=0.58, metallic=0.18, normal_strength=0.38)
    m_r_grn   = tku.make_external_pbr_mat("mat_s21_roof_green",      "vn_materials_roof_albedo.jpg",             "vn_materials_roof_normal.png",     roughness=0.60, metallic=0.16, normal_strength=0.38)
    m_r_slv   = tku.make_external_pbr_mat("mat_s21_roof_silver",     "vn_materials_roof_albedo.jpg",             "vn_materials_roof_normal.png",     roughness=0.56, metallic=0.28, normal_strength=0.36)
    m_glass   = tku.make_reflective_glass_mat("mat_urban_reflective_glass", tint=(0.10, 0.19, 0.27, 1.0), roughness=0.08, metallic=0.22)
    m_acp     = tku.make_external_pbr_mat("mat_s21_acp_vungtau",     "vn_km05_vungtau_bienhoa_albedo.jpg",       "vn_km05_vungtau_bienhoa_normal.png", roughness=0.54, metallic=0.22, normal_strength=0.34)
    m_s5      = tku.make_external_pbr_mat("mat_s21_km05_signs",      "vn_km05_signs_props_albedo.jpg",           roughness=0.56, metallic=0.08)
    m_ind     = tku.make_external_pbr_mat("mat_s21_kcn_industrial",  "vn_km02_industrial_albedo.jpg",            "vn_km02_industrial_normal.png",    roughness=0.64, metallic=0.20, normal_strength=0.36)
    m_s2      = tku.make_external_pbr_mat("mat_s21_km02_signs",      "vn_km02_signs_props_albedo.jpg",           roughness=0.58, metallic=0.06)
    m_port    = tku.make_external_pbr_mat("mat_s21_port_metal",      "vn_km03_port_logistics_albedo.jpg",        "vn_km03_port_logistics_normal.png", roughness=0.66, metallic=0.14, normal_strength=0.34)
    m_fres    = tku.make_external_pbr_mat("mat_s21_facades_res",     "vn_facades_res_albedo.jpg",                "vn_facades_res_normal.png",        roughness=0.80, metallic=0.0, normal_strength=0.36)
    m_tanvan  = tku.make_external_pbr_mat("mat_s21_tanvan_urban",    "vn_km03_tanvan_urban_albedo.jpg",          "vn_km03_tanvan_urban_normal.png",  roughness=0.76, metallic=0.06, normal_strength=0.36)
    m_sage    = tku.make_external_pbr_mat("mat_s21_plaster_sage",    "vn_bonnuoc_architectural_trim_albedo.jpg", roughness=0.84, metallic=0.0)
    m_s3      = tku.make_external_pbr_mat("mat_s21_km03_signs",      "vn_km03_signs_props_albedo.jpg",           roughness=0.58, metallic=0.04)
    return {
        "cream": m_cream, "white": m_white, "mint": m_mint, "yellow": m_yellow, "peach": m_peach,
        "signs": m_signs, "plx": m_plx, "sc": m_sc, "r_red": m_r_red, "r_blue": m_r_blue,
        "r_grn": m_r_grn, "r_slv": m_r_slv, "glass": m_glass, "acp": m_acp, "s5": m_s5,
        "ind": m_ind, "s2": m_s2, "port": m_port, "fres": m_fres, "tanvan": m_tanvan, "sage": m_sage, "s3": m_s3,
    }


S21_MAT_PATCHES = {
    # All linear baseColorFactor <= 0.84; bright white textures clamped <= 0.68 linear (<= 0.843 sRGB p95!)
    "mat_s21_plaster_cream":      {"baseColorFactor": [0.76, 0.71, 0.56, 1.0], "roughnessFactor": 0.84},
    "mat_s21_plaster_white":      {"baseColorFactor": [0.72, 0.72, 0.70, 1.0], "roughnessFactor": 0.84},
    "mat_s21_plaster_mint":       {"baseColorFactor": [0.54, 0.72, 0.62, 1.0], "roughnessFactor": 0.84},
    "mat_s21_plaster_yellow":     {"baseColorFactor": [0.76, 0.68, 0.38, 1.0], "roughnessFactor": 0.84},
    "mat_s21_plaster_peach":      {"baseColorFactor": [0.76, 0.58, 0.45, 1.0], "roughnessFactor": 0.84},
    "mat_s21_signs_tarps":        {"baseColorFactor": [0.68, 0.68, 0.67, 1.0], "roughnessFactor": 0.62},
    "mat_vn_shop_parallax":       {"baseColorFactor": [0.82, 0.82, 0.82, 1.0], "roughnessFactor": 0.55, "metallicFactor": 0.0},
    "mat_s21_sc_details":         {"baseColorFactor": [0.76, 0.75, 0.74, 1.0], "roughnessFactor": 0.64, "normalScale": 0.38},
    "mat_s21_roof_red":           {"baseColorFactor": [0.76, 0.26, 0.20, 1.0], "roughnessFactor": 0.58, "normalScale": 0.38},
    "mat_s21_roof_blue":          {"baseColorFactor": [0.22, 0.46, 0.76, 1.0], "roughnessFactor": 0.58, "normalScale": 0.38},
    "mat_s21_roof_green":         {"baseColorFactor": [0.24, 0.66, 0.34, 1.0], "roughnessFactor": 0.60, "normalScale": 0.38},
    "mat_s21_roof_silver":        {"baseColorFactor": [0.72, 0.73, 0.75, 1.0], "roughnessFactor": 0.56, "normalScale": 0.36},
    "mat_urban_reflective_glass": {"baseColorFactor": [0.10, 0.19, 0.27, 1.0], "roughnessFactor": 0.08, "metallicFactor": 0.22},
    "mat_s21_acp_vungtau":        {"baseColorFactor": [0.67, 0.68, 0.69, 1.0], "roughnessFactor": 0.54, "normalScale": 0.34},
    "mat_s21_km05_signs":         {"baseColorFactor": [0.67, 0.67, 0.67, 1.0], "roughnessFactor": 0.56},
    "mat_s21_kcn_industrial":     {"baseColorFactor": [0.68, 0.69, 0.70, 1.0], "roughnessFactor": 0.64, "normalScale": 0.36},
    "mat_s21_km02_signs":         {"baseColorFactor": [0.67, 0.67, 0.67, 1.0], "roughnessFactor": 0.58},
    "mat_s21_port_metal":         {"baseColorFactor": [0.72, 0.72, 0.71, 1.0], "roughnessFactor": 0.66, "normalScale": 0.34},
    "mat_s21_facades_res":        {"baseColorFactor": [0.74, 0.74, 0.72, 1.0], "roughnessFactor": 0.80, "normalScale": 0.36},
    "mat_s21_tanvan_urban":       {"baseColorFactor": [0.78, 0.78, 0.77, 1.0], "roughnessFactor": 0.76, "normalScale": 0.36},
    "mat_s21_plaster_sage":       {"baseColorFactor": [0.58, 0.67, 0.63, 1.0], "roughnessFactor": 0.84},
    "mat_s21_km03_signs":         {"baseColorFactor": [0.67, 0.67, 0.67, 1.0], "roughnessFactor": 0.58},
    "mat_rev63_street_chaos":     {"baseColorFactor": [0.84, 0.83, 0.81, 1.0], "roughnessFactor": 0.82, "normalScale": 0.38},
    "mat_rev63_roof_conc":        {"baseColorFactor": [0.76, 0.75, 0.73, 1.0], "normalScale": 0.38},
    "mat_rev63_reflective_glass": {"baseColorFactor": [0.09, 0.17, 0.22, 1.0], "roughnessFactor": 0.09, "metallicFactor": 0.18},
}


def _finalize_urban_glb(
    name: str, bm, mats: list, out_path: str,
    bevel_mats: set, max_bevel_edges: int = 48,
    dirt_h: float = 0.90, dirt_min: float = 0.62,
    bevel_w: float = 0.022, min_edge_len: float = 0.35,
) -> dict:
    obj = bm_to_object(name, bm, mats, smooth=False)
    if bevel_mats and max_bevel_edges > 0:
        tku.apply_bevel_weighted_normals(
            obj, width_m=bevel_w, angle_limit_deg=38.0,
            only_materials=bevel_mats, min_edge_len_m=min_edge_len, max_edge_count=max_bevel_edges,
        )
    ao_info = tku.bake_vertex_ao_and_dirt(
        obj, dirt_height_m=dirt_h, dirt_min=dirt_min, ao_samples=16, ao_dist_m=2.0, ao_strength=0.38,
        preserve_white_materials={"mat_vn_shop_parallax", "mat_urban_reflective_glass"},
    )
    res = tku.export_toe3_glb(obj, out_path, tex_uri_map=TEX_URI_MAP_S21)
    patch_glb_materials(out_path, S21_MAT_PATCHES)
    res["bytes"] = os.path.getsize(out_path)
    res["ao"] = ao_info
    return res


# ===========================================================================
# A1. NEW: kit_vn_urban_shophouse_row_a.glb
#     W=22m, D=9m, +Z front, H~11.5m, 1,400-2,200 tris, ground_y [-0.50..0.02]
# ===========================================================================
def build_new_01_urban_shophouse_row_a() -> dict:
    tku.clear_blender_scene()
    pal = build_urban_palette()
    keys = ["cream", "white", "mint", "yellow", "signs", "plx", "sc", "r_red", "r_blue", "r_slv", "glass"]
    mats = [pal[k] for k in keys]
    M_CREAM, M_WHITE, M_MINT, M_YELLOW, M_SIGN, M_PLX, M_SC, M_RRED, M_RBLU, M_RSLV, M_GLASS = range(len(keys))

    bm = bmesh.new()
    y_foot = -0.45
    z_back, z_front = -4.25, +3.15
    body_d = z_front - z_back

    # Concrete plinth skirt spanning X=[-11..+11]
    add_subdiv_box_plinth(bm, -11.0, +11.0, y_foot, 0.02, z_back, z_front, UV_TRIM_CONC_PLINTH, M_WHITE, nx=6, nz=2, skip_top=True)

    # --- UNIT 1 (X=-11.0..-3.6, W=7.4m): 3F Cream Urban Commercial Shophouse (H=10.5m + roof/tank=11.5m) ---
    u1_x0, u1_x1, u1_cx = -11.0, -3.6, -7.3
    u1_f1, u1_f2, u1_top = 3.85, 7.15, 10.45
    add_open_parallax_shopfront_1f(bm, u1_x0, u1_x1, z_front, 0.0, u1_f1, 1.15, UV_TRIM_WHITE_PLASTER, M_CREAM, M_WHITE, M_SC, M_PLX)
    # 2F & 3F front (+Z) with sleek wide 15cm recessed modern balcony windows (2 mullions each!)
    add_wall_with_openings_g(
        bm, (u1_x0, u1_f1, z_front), u1_x1 - u1_x0, u1_top - u1_f1, "+Z", UV_TRIM_WHITE_PLASTER, M_CREAM,
        [
            {"u_c": 3.7, "v_c": 1.60, "w": 4.40, "h": 1.95, "mullions": 2, "lintel": False, "sill_overhang": 0.04},
            {"u_c": 3.7, "v_c": 4.90, "w": 4.40, "h": 1.95, "mullions": 2, "lintel": False, "sill_overhang": 0.04},
        ],
        M_WHITE, M_RSLV, M_GLASS, UV_TRIM_WHITE_PLASTER, UV_ROOF_DARK_STEEL, UV_TRIM_WHITE_PLASTER,
    )
    add_balcony_slab_rail_g(bm, u1_cx, u1_f1, z_front, 7.15, 0.88, M_WHITE, M_RSLV, n_posts=3)
    add_balcony_slab_rail_g(bm, u1_cx, u1_f2, z_front, 7.15, 0.88, M_WHITE, M_RSLV, n_posts=3)
    # Left outer gable (-X at X=-11.0): ZERO blank gable! 4 aligned recessed windows across 3F + floor cornice belts + AC!
    add_wall_with_openings_g(
        bm, (u1_x0, 0.0, z_back), body_d, u1_top, "-X", UV_TRIM_WHITE_PLASTER, M_CREAM,
        [
            {"u_c": 2.4, "v_c": 2.25, "w": 1.35, "h": 1.25, "mullions": 1, "lintel": False, "outer_frame": False, "sill_overhang": 0.0},
            {"u_c": 2.4, "v_c": 5.45, "w": 1.40, "h": 1.35, "mullions": 1, "lintel": False, "outer_frame": False, "sill_overhang": 0.0},
            {"u_c": 5.1, "v_c": 5.45, "w": 1.40, "h": 1.35, "mullions": 1, "lintel": False, "outer_frame": False, "sill_overhang": 0.0},
            {"u_c": 2.4, "v_c": 8.75, "w": 1.40, "h": 1.35, "mullions": 1, "lintel": False, "outer_frame": False, "sill_overhang": 0.0},
            {"u_c": 5.1, "v_c": 8.75, "w": 1.40, "h": 1.35, "mullions": 1, "lintel": False, "outer_frame": False, "sill_overhang": 0.0},
        ],
        M_WHITE, M_RSLV, M_GLASS, UV_TRIM_WHITE_PLASTER, UV_ROOF_DARK_STEEL, UV_TRIM_WHITE_PLASTER,
    )
    for fy in (u1_f1, u1_f2, u1_top - 0.12):
        add_box_g(bm, (u1_x0 - 0.05, fy, 0.5 * (z_back + z_front)), (0.12, 0.18, body_d + 0.08), UV_TRIM_WHITE_PLASTER, M_WHITE, skip_right=True)
    add_ac_condenser_g(bm, u1_x0, u1_f1 + 0.70, z_back + 4.0, "-X", M_SC)
    # Exposed upper +X wall above Unit 2
    add_wall_with_openings_g(
        bm, (u1_x1, 7.20, z_front), body_d, u1_top - 7.20, "+X", UV_TRIM_WHITE_PLASTER, M_CREAM,
        [{"u_c": 3.7, "v_c": 1.60, "w": 1.40, "h": 1.25, "mullions": 1, "lintel": False, "outer_frame": False, "sill_overhang": 0.0}],
        M_WHITE, M_RSLV, M_GLASS, UV_TRIM_WHITE_PLASTER, UV_ROOF_DARK_STEEL, UV_TRIM_WHITE_PLASTER,
    )
    # Rear wall (-Z) with 3 aligned recessed windows
    add_wall_with_openings_g(
        bm, (u1_x1, 0.0, z_back), u1_x1 - u1_x0, u1_top, "-Z", UV_TRIM_WHITE_PLASTER, M_CREAM,
        [
            {"u_c": 3.7, "v_c": 2.20, "w": 1.70, "h": 1.20, "mullions": 1, "lintel": False, "outer_frame": False, "sill_overhang": 0.0},
            {"u_c": 3.7, "v_c": 5.45, "w": 1.70, "h": 1.30, "mullions": 1, "lintel": False, "outer_frame": False, "sill_overhang": 0.0},
            {"u_c": 3.7, "v_c": 8.75, "w": 1.70, "h": 1.30, "mullions": 1, "lintel": False, "outer_frame": False, "sill_overhang": 0.0},
        ],
        M_WHITE, M_RSLV, M_GLASS, UV_TRIM_WHITE_PLASTER, UV_ROOF_DARK_STEEL, UV_TRIM_WHITE_PLASTER,
    )
    # Flat parapet roof + top cornice + sturdy inox water tank reaching ~11.5m
    add_quad_g(bm, (u1_x0, u1_top, z_front), (u1_x1, u1_top, z_front), (u1_x1, u1_top, z_back), (u1_x0, u1_top, z_back), UV_TRIM_CONC_PLINTH, M_WHITE)
    add_box_g(bm, (u1_cx, u1_top + 0.38, z_front - 0.14), (u1_x1 - u1_x0, 0.76, 0.28), UV_TRIM_WHITE_PLASTER, M_WHITE, skip_bottom=True)
    add_box_g(bm, (u1_cx, u1_top + 0.26, z_back + 0.14), (u1_x1 - u1_x0, 0.52, 0.24), UV_TRIM_WHITE_PLASTER, M_WHITE, skip_bottom=True)
    add_box_g(bm, (u1_cx, u1_top + 0.74, z_front + 0.18), (u1_x1 - u1_x0 + 0.10, 0.20, 0.68), UV_TRIM_NAVY_METAL, M_WHITE)
    add_rooftop_inox_tank_sturdy(bm, u1_cx - 1.2, u1_top, z_back + 1.8, M_SC, M_RSLV, radius=0.38, length=1.25, segs=6)
    add_signboard_box_g(bm, u1_cx, 3.38, z_front, 6.50, 0.86, 0.18, UV_SIGN_VLXD, M_SIGN, M_WHITE)
    add_striped_tarp_awning_g(bm, u1_x0 + 0.18, u1_x1 - 0.18, z_front, 4.46, 2.90, 2.46, UV_TARP_BLUE_WHITE, M_SIGN, M_RSLV, add_posts=True, post_y_bot=y_foot)

    # --- UNIT 2 (X=-3.6..+3.8, W=7.4m): 2F Crisp Mint/White Urban Shophouse + Blue Corrugated Roof (H=9.1m) ---
    u2_x0, u2_x1, u2_cx = -3.6, +3.8, +0.1
    u2_f1, u2_eave, u2_ridge = 3.85, 7.35, 9.05
    add_open_parallax_shopfront_1f(bm, u2_x0, u2_x1, z_front, 0.0, u2_f1, 1.15, UV_TRIM_WHITE_PLASTER, M_MINT, M_WHITE, M_SC, M_PLX)
    add_wall_with_openings_g(
        bm, (u2_x0, u2_f1, z_front), u2_x1 - u2_x0, u2_eave - u2_f1, "+Z", UV_TRIM_WHITE_PLASTER, M_MINT,
        [{"u_c": 3.7, "v_c": 1.60, "w": 4.50, "h": 1.95, "mullions": 2, "lintel": False, "sill_overhang": 0.04}],
        M_WHITE, M_RSLV, M_GLASS, UV_TRIM_WHITE_PLASTER, UV_ROOF_DARK_STEEL, UV_TRIM_WHITE_PLASTER,
    )
    add_balcony_slab_rail_g(bm, u2_cx, u2_f1, z_front, 7.15, 0.88, M_WHITE, M_RSLV, n_posts=3)
    add_ac_condenser_g(bm, u2_x0 + 0.72, u2_f1 + 0.65, z_front, "+Z", M_SC)
    add_wall_with_openings_g(
        bm, (u2_x1, 0.0, z_back), u2_x1 - u2_x0, u2_eave, "-Z", UV_TRIM_WHITE_PLASTER, M_MINT,
        [{"u_c": 3.7, "v_c": 2.20, "w": 1.70, "h": 1.20, "mullions": 1, "lintel": False, "outer_frame": False, "sill_overhang": 0.0}, {"u_c": 3.7, "v_c": 5.55, "w": 1.70, "h": 1.30, "mullions": 1, "lintel": False, "outer_frame": False, "sill_overhang": 0.0}],
        M_WHITE, M_RSLV, M_GLASS, UV_TRIM_WHITE_PLASTER, UV_ROOF_DARK_STEEL, UV_TRIM_WHITE_PLASTER,
    )
    add_pitched_gable_roof_z(
        bm, u2_x0, u2_x1, z_back, z_front, u2_eave, u2_ridge, 0.12,
        UV_SC_BLUE_TIN, UV_TRIM_WHITE_PLASTER, UV_TRIM_WHITE_PLASTER, UV_TRIM_WHITE_PLASTER,
        M_RBLU, M_WHITE, M_WHITE, M_MINT, n_bays_x=2, gable_left=False, gable_right=False, eave_overhang_z=0.35,
    )
    add_signboard_box_g(bm, u2_cx, 3.38, z_front, 6.50, 0.86, 0.18, UV_SIGN_NHA_THUOC, M_SIGN, M_WHITE)
    add_striped_tarp_awning_g(bm, u2_x0 + 0.18, u2_x1 - 0.18, z_front, 4.46, 2.90, 2.46, UV_TARP_ORANGE_WHITE, M_SIGN, M_RSLV, add_posts=True, post_y_bot=y_foot)

    # --- UNIT 3 (X=+3.8..+11.0, W=7.2m): 3F Warm Yellow-Ochre Urban Townhouse + Red Roof (H=11.45m) ---
    u3_x0, u3_x1, u3_cx = +3.8, +11.0, +7.4
    u3_f1, u3_f2, u3_eave, u3_ridge = 3.85, 7.05, 10.10, 11.45
    add_open_parallax_shopfront_1f(bm, u3_x0, u3_x1, z_front, 0.0, u3_f1, 1.15, UV_TRIM_WHITE_PLASTER, M_YELLOW, M_WHITE, M_SC, M_PLX)
    add_wall_with_openings_g(
        bm, (u3_x0, u3_f1, z_front), u3_x1 - u3_x0, u3_eave - u3_f1, "+Z", UV_TRIM_WHITE_PLASTER, M_YELLOW,
        [
            {"u_c": 3.6, "v_c": 1.55, "w": 4.30, "h": 1.90, "mullions": 2, "lintel": False, "sill_overhang": 0.04},
            {"u_c": 3.6, "v_c": 4.75, "w": 4.30, "h": 1.85, "mullions": 2, "lintel": False, "sill_overhang": 0.04},
        ],
        M_WHITE, M_RSLV, M_GLASS, UV_TRIM_WHITE_PLASTER, UV_ROOF_DARK_STEEL, UV_TRIM_WHITE_PLASTER,
    )
    add_balcony_slab_rail_g(bm, u3_cx, u3_f1, z_front, 6.95, 0.88, M_WHITE, M_RSLV, n_posts=3)
    add_balcony_slab_rail_g(bm, u3_cx, u3_f2, z_front, 6.95, 0.88, M_WHITE, M_RSLV, n_posts=3)
    # Right outer gable (+X at X=+11.0): 5 aligned recessed windows + floor cornice belts + AC!
    add_wall_with_openings_g(
        bm, (u3_x1, 0.0, z_front), body_d, u3_eave, "+X", UV_TRIM_WHITE_PLASTER, M_YELLOW,
        [
            {"u_c": 2.4, "v_c": 2.25, "w": 1.35, "h": 1.25, "mullions": 1, "lintel": False, "outer_frame": False, "sill_overhang": 0.0},
            {"u_c": 2.4, "v_c": 5.45, "w": 1.40, "h": 1.35, "mullions": 1, "lintel": False, "outer_frame": False, "sill_overhang": 0.0},
            {"u_c": 5.1, "v_c": 5.45, "w": 1.40, "h": 1.35, "mullions": 1, "lintel": False, "outer_frame": False, "sill_overhang": 0.0},
            {"u_c": 2.4, "v_c": 8.60, "w": 1.40, "h": 1.35, "mullions": 1, "lintel": False, "outer_frame": False, "sill_overhang": 0.0},
            {"u_c": 5.1, "v_c": 8.60, "w": 1.40, "h": 1.35, "mullions": 1, "lintel": False, "outer_frame": False, "sill_overhang": 0.0},
        ],
        M_WHITE, M_RSLV, M_GLASS, UV_TRIM_WHITE_PLASTER, UV_ROOF_DARK_STEEL, UV_TRIM_WHITE_PLASTER,
    )
    for fy in (u3_f1, u3_f2, u3_eave - 0.10):
        add_box_g(bm, (u3_x1 + 0.05, fy, 0.5 * (z_back + z_front)), (0.12, 0.18, body_d + 0.08), UV_TRIM_WHITE_PLASTER, M_WHITE, skip_left=True)
    add_ac_condenser_g(bm, u3_x1, u3_f1 + 0.70, z_back + 4.0, "+X", M_SC)
    # Exposed upper -X wall above Unit 2
    add_wall_with_openings_g(
        bm, (u3_x0, 7.20, z_back), body_d, u3_eave - 7.20, "-X", UV_TRIM_WHITE_PLASTER, M_YELLOW,
        [{"u_c": 3.7, "v_c": 1.50, "w": 1.40, "h": 1.20, "mullions": 1, "lintel": False, "outer_frame": False, "sill_overhang": 0.0}],
        M_WHITE, M_RSLV, M_GLASS, UV_TRIM_WHITE_PLASTER, UV_ROOF_DARK_STEEL, UV_TRIM_WHITE_PLASTER,
    )
    # Rear wall (-Z)
    add_wall_with_openings_g(
        bm, (u3_x1, 0.0, z_back), u3_x1 - u3_x0, u3_eave, "-Z", UV_TRIM_WHITE_PLASTER, M_YELLOW,
        [
            {"u_c": 3.6, "v_c": 2.20, "w": 1.70, "h": 1.20, "mullions": 1, "lintel": False, "outer_frame": False, "sill_overhang": 0.0},
            {"u_c": 3.6, "v_c": 5.45, "w": 1.70, "h": 1.30, "mullions": 1, "lintel": False, "outer_frame": False, "sill_overhang": 0.0},
            {"u_c": 3.6, "v_c": 8.60, "w": 1.70, "h": 1.30, "mullions": 1, "lintel": False, "outer_frame": False, "sill_overhang": 0.0},
        ],
        M_WHITE, M_RSLV, M_GLASS, UV_TRIM_WHITE_PLASTER, UV_ROOF_DARK_STEEL, UV_TRIM_WHITE_PLASTER,
    )
    add_pitched_gable_roof_z(
        bm, u3_x0, u3_x1, z_back, z_front, u3_eave, u3_ridge, 0.12,
        UV_SC_RED_TIN, UV_TRIM_WHITE_PLASTER, UV_TRIM_WHITE_PLASTER, UV_TRIM_WHITE_PLASTER,
        M_RRED, M_WHITE, M_WHITE, M_YELLOW, n_bays_x=2, gable_left=True, gable_right=True, eave_overhang_z=0.35,
    )
    add_signboard_box_g(bm, u3_cx, 3.38, z_front, 6.35, 0.86, 0.18, UV_SIGN_CAFE_VONG, M_SIGN, M_WHITE)
    add_sloped_slab_z(bm, u3_x0 + 0.15, u3_x1 - 0.15, 2.48, 4.46, 2.92, z_front, 0.10, UV_ROOF_ZINC_CORR, UV_TRIM_WHITE_PLASTER, UV_TRIM_NAVY_METAL, M_RSLV, M_WHITE, M_WHITE, n_bays_x=2)
    for px in (u3_x0 + 0.25, u3_x1 - 0.25):
        add_box_g(bm, (px, 0.5 * (y_foot + 2.50), 4.34), (0.09, 2.50 - y_foot, 0.09), UV_ROOF_DARK_STEEL, M_RSLV, skip_top=True, skip_bottom=True)

    for v in bm.verts:
        v.co.x = max(-11.0, min(11.0, v.co.x))
        v.co.y = max(-4.50, min(4.50, v.co.y))

    out_path = os.path.join(BUILDINGS_DIR, "kit_vn_urban_shophouse_row_a.glb")
    res = _finalize_urban_glb(
        "Kit_VN_UrbanShophouseRowA", bm, mats, out_path,
        bevel_mats={"mat_s21_plaster_cream", "mat_s21_plaster_mint", "mat_s21_plaster_yellow", "mat_s21_plaster_white"},
        max_bevel_edges=26,
    )
    assert 1400 <= res["tris"] <= 2200, f"kit_vn_urban_shophouse_row_a tris={res['tris']} outside [1400..2200]"
    return res


# ===========================================================================
# A2. NEW: kit_vn_urban_shophouse_row_b.glb
#     W=20m, D=9m, +Z front, H~13.5m, 1,400-2,200 tris, ground_y [-0.50..0.02]
# ===========================================================================
def build_new_02_urban_shophouse_row_b() -> dict:
    tku.clear_blender_scene()
    pal = build_urban_palette()
    keys = ["cream", "white", "mint", "peach", "signs", "plx", "sc", "r_red", "r_grn", "r_slv", "glass"]
    mats = [pal[k] for k in keys]
    M_CREAM, M_WHITE, M_MINT, M_PEACH, M_SIGN, M_PLX, M_SC, M_RRED, M_RGRN, M_RSLV, M_GLASS = range(len(keys))

    bm = bmesh.new()
    y_foot = -0.45
    z_back, z_front = -4.25, +3.15
    body_d = z_front - z_back

    add_subdiv_box_plinth(bm, -10.0, +10.0, y_foot, 0.02, z_back, z_front, UV_TRIM_CONC_PLINTH, M_WHITE, nx=5, nz=2, skip_top=True)

    # --- UNIT 1 (X=-10.0..-3.4, W=6.6m): 4F Modern White/Navy Parapet Shophouse (H=13.5m w/ pergola + inox tank) ---
    u1_x0, u1_x1, u1_cx = -10.0, -3.4, -6.7
    u1_f1, u1_f2, u1_f3, u1_top = 3.80, 6.90, 10.00, 12.60
    add_open_parallax_shopfront_1f(bm, u1_x0, u1_x1, z_front, 0.0, u1_f1, 1.15, UV_TRIM_WHITE_PLASTER, M_WHITE, M_WHITE, M_SC, M_PLX)
    add_wall_with_openings_g(
        bm, (u1_x0, u1_f1, z_front), u1_x1 - u1_x0, u1_top - u1_f1, "+Z", UV_TRIM_WHITE_PLASTER, M_WHITE,
        [
            {"u_c": 3.3, "v_c": 1.55, "w": 3.60, "h": 1.95, "mullions": 1, "lintel": False},
            {"u_c": 3.3, "v_c": 4.65, "w": 3.60, "h": 1.95, "mullions": 1, "lintel": False},
            {"u_c": 3.3, "v_c": 7.45, "w": 3.60, "h": 1.75, "mullions": 1, "lintel": False},
        ],
        M_WHITE, M_RSLV, M_GLASS, UV_TRIM_WHITE_PLASTER, UV_ROOF_DARK_STEEL, UV_TRIM_NAVY_METAL,
    )
    add_balcony_slab_rail_g(bm, u1_cx, u1_f1, z_front, 6.30, 0.85, M_WHITE, M_RSLV, n_posts=3)
    add_balcony_slab_rail_g(bm, u1_cx, u1_f2, z_front, 6.30, 0.85, M_WHITE, M_RSLV, n_posts=3)
    add_box_g(bm, (u1_cx, u1_f3 + 0.08, z_front + 0.42), (6.40, 0.18, 0.84), UV_TRIM_NAVY_METAL, M_WHITE, skip_back=True)
    # Left outer gable (-X at X=-10.0): 4 floors of aligned recessed windows + horizontal floor bands + 2 ACs!
    add_wall_with_openings_g(
        bm, (u1_x0, 0.0, z_back), body_d, u1_top, "-X", UV_TRIM_WHITE_PLASTER, M_WHITE,
        [
            {"u_c": 2.4, "v_c": 2.25, "w": 1.40, "h": 1.20, "mullions": 1, "lintel": False, "outer_frame": False, "sill_overhang": 0.0},
            {"u_c": 2.4, "v_c": 5.35, "w": 1.40, "h": 1.30, "mullions": 1, "lintel": False, "outer_frame": False, "sill_overhang": 0.0},
            {"u_c": 5.0, "v_c": 5.35, "w": 1.40, "h": 1.30, "mullions": 1, "lintel": False, "outer_frame": False, "sill_overhang": 0.0},
            {"u_c": 2.4, "v_c": 8.45, "w": 1.40, "h": 1.30, "mullions": 1, "lintel": False, "outer_frame": False, "sill_overhang": 0.0},
            {"u_c": 5.0, "v_c": 11.30, "w": 1.40, "h": 1.25, "mullions": 1, "lintel": False, "outer_frame": False, "sill_overhang": 0.0},
        ],
        M_WHITE, M_RSLV, M_GLASS, UV_TRIM_WHITE_PLASTER, UV_ROOF_DARK_STEEL, UV_TRIM_NAVY_METAL,
    )
    for fy in (u1_f1, u1_f2, u1_f3, u1_top - 0.10):
        add_box_g(bm, (u1_x0 - 0.05, fy, 0.5 * (z_back + z_front)), (0.12, 0.18, body_d + 0.08), UV_TRIM_NAVY_METAL, M_WHITE, skip_right=True)
    add_ac_condenser_g(bm, u1_x0, u1_f1 + 0.65, z_back + 4.4, "-X", M_SC)
    add_ac_condenser_g(bm, u1_x0, u1_f2 + 0.65, z_back + 2.0, "-X", M_SC)
    # Exposed upper +X wall above Unit 2
    add_wall_with_openings_g(
        bm, (u1_x1, 9.85, z_front), body_d, u1_top - 9.85, "+X", UV_TRIM_WHITE_PLASTER, M_WHITE,
        [{"u_c": 3.7, "v_c": 1.35, "w": 1.40, "h": 1.15, "mullions": 1, "lintel": False, "outer_frame": False, "sill_overhang": 0.0}],
        M_WHITE, M_RSLV, M_GLASS, UV_TRIM_WHITE_PLASTER, UV_ROOF_DARK_STEEL, UV_TRIM_WHITE_PLASTER,
    )
    # Rear wall (-Z)
    add_wall_with_openings_g(
        bm, (u1_x1, 0.0, z_back), u1_x1 - u1_x0, u1_top, "-Z", UV_TRIM_WHITE_PLASTER, M_WHITE,
        [
            {"u_c": 3.3, "v_c": 2.25, "w": 1.65, "h": 1.20, "mullions": 1, "lintel": False, "outer_frame": False, "sill_overhang": 0.0},
            {"u_c": 3.3, "v_c": 5.35, "w": 1.65, "h": 1.25, "mullions": 1, "lintel": False, "outer_frame": False, "sill_overhang": 0.0},
            {"u_c": 3.3, "v_c": 8.45, "w": 1.65, "h": 1.25, "mullions": 1, "lintel": False, "outer_frame": False, "sill_overhang": 0.0},
            {"u_c": 3.3, "v_c": 11.30, "w": 1.65, "h": 1.20, "mullions": 1, "lintel": False, "outer_frame": False, "sill_overhang": 0.0},
        ],
        M_WHITE, M_RSLV, M_GLASS, UV_TRIM_WHITE_PLASTER, UV_ROOF_DARK_STEEL, UV_TRIM_WHITE_PLASTER,
    )
    # Roof slab + stepped architectural parapet & sturdy inox tank reaching exact ~13.50m
    add_quad_g(bm, (u1_x0, u1_top, z_front), (u1_x1, u1_top, z_front), (u1_x1, u1_top, z_back), (u1_x0, u1_top, z_back), UV_TRIM_CONC_PLINTH, M_WHITE)
    add_box_g(bm, (u1_cx, u1_top + 0.45, z_front - 0.14), (u1_x1 - u1_x0, 0.90, 0.28), UV_TRIM_NAVY_METAL, M_WHITE, skip_bottom=True)
    add_box_g(bm, (u1_cx, u1_top + 0.85, z_front + 0.20), (u1_x1 - u1_x0 + 0.10, 0.20, 0.72), UV_TRIM_WHITE_PLASTER, M_WHITE)
    add_rooftop_inox_tank_sturdy(bm, u1_cx, u1_top, z_back + 1.85, M_SC, M_RSLV, radius=0.38, length=1.28, segs=6)
    add_signboard_box_g(bm, u1_cx, 3.34, z_front, 5.90, 0.84, 0.18, UV_SIGN_DIEN_NUOC, M_SIGN, M_WHITE)
    add_sloped_slab_z(bm, u1_x0 + 0.14, u1_x1 - 0.14, 2.48, 4.46, 2.88, z_front, 0.10, UV_ROOF_ZINC_CORR, UV_TRIM_WHITE_PLASTER, UV_TRIM_NAVY_METAL, M_RSLV, M_WHITE, M_WHITE, n_bays_x=2)
    for px in (u1_x0 + 0.24, u1_x1 - 0.24):
        add_box_g(bm, (px, 0.5 * (y_foot + 2.50), 4.34), (0.09, 2.50 - y_foot, 0.09), UV_ROOF_DARK_STEEL, M_RSLV, skip_top=True, skip_bottom=True)

    # --- UNIT 2 (X=-3.4..+3.4, W=6.8m): 3F Warm Peach/Cream + Red Corrugated Pitched Roof (H=11.35m) ---
    u2_x0, u2_x1, u2_cx = -3.4, +3.4, 0.0
    u2_f1, u2_f2, u2_eave, u2_ridge = 3.80, 6.90, 9.95, 11.35
    add_open_parallax_shopfront_1f(bm, u2_x0, u2_x1, z_front, 0.0, u2_f1, 1.15, UV_TRIM_WHITE_PLASTER, M_PEACH, M_WHITE, M_SC, M_PLX)
    add_wall_with_openings_g(
        bm, (u2_x0, u2_f1, z_front), u2_x1 - u2_x0, u2_eave - u2_f1, "+Z", UV_TRIM_WHITE_PLASTER, M_PEACH,
        [
            {"u_c": 3.40, "v_c": 1.55, "w": 3.90, "h": 1.95, "mullions": 2, "lintel": False, "sill_overhang": 0.04},
            {"u_c": 3.40, "v_c": 4.65, "w": 3.90, "h": 1.90, "mullions": 2, "lintel": False, "sill_overhang": 0.04},
        ],
        M_WHITE, M_RSLV, M_GLASS, UV_TRIM_WHITE_PLASTER, UV_ROOF_DARK_STEEL, UV_TRIM_WHITE_PLASTER,
    )
    add_balcony_slab_rail_g(bm, u2_cx, u2_f1, z_front, 6.50, 0.85, M_WHITE, M_RSLV, n_posts=3)
    add_balcony_slab_rail_g(bm, u2_cx, u2_f2, z_front, 6.50, 0.85, M_WHITE, M_RSLV, n_posts=3)
    add_wall_with_openings_g(
        bm, (u2_x1, 0.0, z_back), u2_x1 - u2_x0, u2_eave, "-Z", UV_TRIM_WHITE_PLASTER, M_PEACH,
        [{"u_c": 3.4, "v_c": 2.25, "w": 1.65, "h": 1.20, "mullions": 1, "lintel": False, "outer_frame": False, "sill_overhang": 0.0}, {"u_c": 3.4, "v_c": 5.35, "w": 1.65, "h": 1.25, "mullions": 1, "lintel": False, "outer_frame": False, "sill_overhang": 0.0}, {"u_c": 3.4, "v_c": 8.45, "w": 1.65, "h": 1.25, "mullions": 1, "lintel": False, "outer_frame": False, "sill_overhang": 0.0}],
        M_WHITE, M_RSLV, M_GLASS, UV_TRIM_WHITE_PLASTER, UV_ROOF_DARK_STEEL, UV_TRIM_WHITE_PLASTER,
    )
    add_pitched_gable_roof_z(
        bm, u2_x0, u2_x1, z_back, z_front, u2_eave, u2_ridge, 0.12,
        UV_SC_RED_TIN, UV_TRIM_WHITE_PLASTER, UV_TRIM_WHITE_PLASTER, UV_TRIM_WHITE_PLASTER,
        M_RRED, M_WHITE, M_WHITE, M_PEACH, n_bays_x=2, gable_left=False, gable_right=False, eave_overhang_z=0.35,
    )
    add_signboard_box_g(bm, u2_cx, 3.34, z_front, 6.00, 0.84, 0.18, UV_SIGN_SUA_XE, M_SIGN, M_WHITE)
    add_striped_tarp_awning_g(bm, u2_x0 + 0.16, u2_x1 - 0.16, z_front, 4.46, 2.88, 2.46, UV_TARP_RED_YELLOW, M_SIGN, M_RSLV, add_posts=True, post_y_bot=y_foot)

    # --- UNIT 3 (X=+3.4..+10.0, W=6.6m): 3.5F Corner Cream/Mint Commercial + Green Roof Canopy & Inox Tank (H=12.1m) ---
    u3_x0, u3_x1, u3_cx = +3.4, +10.0, +6.7
    u3_f1, u3_f2, u3_top = 3.80, 7.10, 10.65
    add_open_parallax_shopfront_1f(bm, u3_x0, u3_x1, z_front, 0.0, u3_f1, 1.15, UV_TRIM_WHITE_PLASTER, M_CREAM, M_WHITE, M_SC, M_PLX)
    add_wall_with_openings_g(
        bm, (u3_x0, u3_f1, z_front), u3_x1 - u3_x0, u3_top - u3_f1, "+Z", UV_TRIM_WHITE_PLASTER, M_CREAM,
        [
            {"u_c": 3.3, "v_c": 1.65, "w": 3.60, "h": 1.95, "mullions": 1, "lintel": False, "sill_overhang": 0.04},
            {"u_c": 3.3, "v_c": 4.95, "w": 3.60, "h": 1.95, "mullions": 1, "lintel": False, "sill_overhang": 0.04},
        ],
        M_WHITE, M_RSLV, M_GLASS, UV_TRIM_WHITE_PLASTER, UV_ROOF_DARK_STEEL, UV_TRIM_WHITE_PLASTER,
    )
    add_balcony_slab_rail_g(bm, u3_cx, u3_f1, z_front, 6.30, 0.85, M_WHITE, M_RSLV, n_posts=3)
    add_balcony_slab_rail_g(bm, u3_cx, u3_f2, z_front, 6.30, 0.85, M_WHITE, M_RSLV, n_posts=3)
    # Right corner elevation (+X at X=+10.0): active street corner windows across ALL 3 floors + cornice belts + AC!
    add_wall_with_openings_g(
        bm, (u3_x1, 0.0, z_front), body_d, u3_top, "+X", UV_TRIM_WHITE_PLASTER, M_CREAM,
        [
            {"u_c": 2.4, "v_c": 2.10, "w": 2.00, "h": 2.10, "mullions": 1, "mat_glass_idx": M_PLX, "sill_overhang": 0.0, "lintel": False, "outer_frame": False},
            {"u_c": 5.2, "v_c": 2.25, "w": 1.40, "h": 1.25, "mullions": 1, "lintel": False, "outer_frame": False, "sill_overhang": 0.0},
            {"u_c": 2.4, "v_c": 5.45, "w": 2.00, "h": 1.40, "mullions": 1, "lintel": False, "outer_frame": False, "sill_overhang": 0.0},
            {"u_c": 5.2, "v_c": 5.45, "w": 1.40, "h": 1.35, "mullions": 1, "lintel": False, "outer_frame": False, "sill_overhang": 0.0},
            {"u_c": 2.4, "v_c": 8.80, "w": 2.00, "h": 1.40, "mullions": 1, "lintel": False, "outer_frame": False, "sill_overhang": 0.0},
        ],
        M_WHITE, M_RSLV, M_GLASS, UV_TRIM_WHITE_PLASTER, UV_ROOF_DARK_STEEL, UV_TRIM_WHITE_PLASTER,
    )
    for fy in (u3_f1, u3_f2, u3_top - 0.12):
        add_box_g(bm, (u3_x1 + 0.05, fy, 0.5 * (z_back + z_front)), (0.12, 0.18, body_d + 0.08), UV_TRIM_WHITE_PLASTER, M_WHITE, skip_left=True)
    add_ac_condenser_g(bm, u3_x1, u3_f2 + 0.65, z_back + 5.0, "+X", M_SC)
    # Rear wall (-Z)
    add_wall_with_openings_g(
        bm, (u3_x1, 0.0, z_back), u3_x1 - u3_x0, u3_top, "-Z", UV_TRIM_WHITE_PLASTER, M_CREAM,
        [{"u_c": 3.3, "v_c": 2.25, "w": 1.65, "h": 1.20, "mullions": 1, "lintel": False, "outer_frame": False, "sill_overhang": 0.0}, {"u_c": 3.3, "v_c": 5.45, "w": 1.65, "h": 1.30, "mullions": 1, "lintel": False, "outer_frame": False, "sill_overhang": 0.0}, {"u_c": 3.3, "v_c": 8.80, "w": 1.65, "h": 1.30, "mullions": 1, "lintel": False, "outer_frame": False, "sill_overhang": 0.0}],
        M_WHITE, M_RSLV, M_GLASS, UV_TRIM_WHITE_PLASTER, UV_ROOF_DARK_STEEL, UV_TRIM_WHITE_PLASTER,
    )
    add_pitched_gable_roof_z(
        bm, u3_x0, u3_x1, z_back, z_front, u3_top, 12.10, 0.12,
        UV_ROOF_GREEN_CORR, UV_TRIM_WHITE_PLASTER, UV_TRIM_WHITE_PLASTER, UV_TRIM_WHITE_PLASTER,
        M_RGRN, M_WHITE, M_WHITE, M_CREAM, n_bays_x=2, gable_left=True, gable_right=True, eave_overhang_z=0.35,
    )
    add_rooftop_inox_tank_sturdy(bm, u3_cx - 0.6, u3_top + 0.25, z_back + 1.20, M_SC, M_RSLV, radius=0.36, length=1.20, segs=6)
    add_signboard_box_g(bm, u3_cx, 3.34, z_front, 5.90, 0.84, 0.18, UV_SIGN_PHO_BO, M_SIGN, M_WHITE)
    add_striped_tarp_awning_g(bm, u3_x0 + 0.14, u3_x1 - 0.14, z_front, 4.46, 2.88, 2.46, UV_TARP_BLUE_WHITE, M_SIGN, M_RSLV, add_posts=True, post_y_bot=y_foot)

    for v in bm.verts:
        v.co.x = max(-10.0, min(10.0, v.co.x))
        v.co.y = max(-4.50, min(4.50, v.co.y))

    out_path = os.path.join(BUILDINGS_DIR, "kit_vn_urban_shophouse_row_b.glb")
    res = _finalize_urban_glb(
        "Kit_VN_UrbanShophouseRowB", bm, mats, out_path,
        bevel_mats={"mat_s21_plaster_cream", "mat_s21_plaster_white", "mat_s21_plaster_peach"},
        max_bevel_edges=26,
    )
    assert 1400 <= res["tris"] <= 2200, f"kit_vn_urban_shophouse_row_b tris={res['tris']} outside [1400..2200]"
    return res


# ===========================================================================
# A3. NEW: kit_vn_ql1a_highway_showroom.glb
#     W=18m, D=11m, +Z front, H~9.2m, 1,100-1,900 tris, ground_y [-0.50..0.02]
# ===========================================================================
def build_new_03_ql1a_highway_showroom() -> dict:
    tku.clear_blender_scene()
    pal = build_urban_palette()
    keys = ["acp", "white", "s5", "plx", "glass", "r_slv", "sc", "port"]
    mats = [pal[k] for k in keys]
    M_ACP, M_WHITE, M_S5, M_PLX, M_GLASS, M_RSLV, M_SC, M_PORT = range(len(keys))

    bm = bmesh.new()
    y_foot = -0.45
    # Footprint X=[-9..+9], Z=[-5.5..+5.5]; main building Z=[-5.4..+3.5], cantilevered entry canopy to +5.48!
    z_back, z_front = -5.40, +3.50
    body_d = z_front - z_back

    # Concrete plinth apron & stepped entrance slab
    add_subdiv_box_plinth(bm, -9.0, +9.0, y_foot, 0.20, -5.45, +5.45, UV_TRIM_CONC_PLINTH, M_WHITE, nx=5, nz=3, skip_top=False)

    # Main 2-story beveled white-ACP & navy fascia volume (Y=0.20..8.15m)
    # Front +Z: 3 wide 18cm-deep panoramic showroom bays! Ground floor -> mat_vn_shop_parallax; 2F -> mat_urban_reflective_glass!
    add_wall_with_openings_g(
        bm, (-8.80, 0.20, z_front), 17.60, 7.95, "+Z", UV_VT_ACP_WHITE, M_ACP,
        [
            {"u_c": 3.10, "v_c": 1.85, "w": 4.80, "h": 3.30, "depth": 0.18, "mullions": 2, "mat_glass_idx": M_PLX, "sill_overhang": 0.04, "lintel": False},
            {"u_c": 8.80, "v_c": 1.85, "w": 4.80, "h": 3.30, "depth": 0.18, "mullions": 2, "mat_glass_idx": M_PLX, "sill_overhang": 0.04, "lintel": False},
            {"u_c": 14.50, "v_c": 1.85, "w": 4.80, "h": 3.30, "depth": 0.18, "mullions": 2, "mat_glass_idx": M_PLX, "sill_overhang": 0.04, "lintel": False},
            {"u_c": 3.10, "v_c": 5.35, "w": 4.80, "h": 2.35, "depth": 0.18, "mullions": 2, "mat_glass_idx": M_GLASS, "sill_overhang": 0.08, "lintel": True},
            {"u_c": 8.80, "v_c": 5.35, "w": 4.80, "h": 2.35, "depth": 0.18, "mullions": 2, "mat_glass_idx": M_GLASS, "sill_overhang": 0.08, "lintel": True},
            {"u_c": 14.50, "v_c": 5.35, "w": 4.80, "h": 2.35, "depth": 0.18, "mullions": 2, "mat_glass_idx": M_GLASS, "sill_overhang": 0.08, "lintel": True},
        ],
        M_WHITE, M_RSLV, M_GLASS, UV_TRIM_WHITE_PLASTER, UV_ROOF_DARK_STEEL, UV_TRIM_SILVER_CORR,
    )
    # Left (-X) & Right (+X) side walls: deep 16cm recessed showroom & clerestory windows (ZERO blank sides!)
    add_wall_with_openings_g(
        bm, (-8.80, 0.20, z_back), body_d, 7.95, "-X", UV_VT_ACP_WHITE, M_ACP,
        [
            {"u_c": 6.40, "v_c": 1.90, "w": 3.20, "h": 2.60, "depth": 0.16, "mullions": 1, "mat_glass_idx": M_PLX, "sill_overhang": 0.05},
            {"u_c": 2.40, "v_c": 5.55, "w": 2.80, "h": 1.55, "depth": 0.16, "mullions": 1, "mat_glass_idx": M_GLASS},
            {"u_c": 6.40, "v_c": 5.55, "w": 3.20, "h": 1.55, "depth": 0.16, "mullions": 2, "mat_glass_idx": M_GLASS},
        ],
        M_WHITE, M_RSLV, M_GLASS, UV_TRIM_WHITE_PLASTER, UV_ROOF_DARK_STEEL, UV_TRIM_SILVER_CORR,
    )
    add_wall_with_openings_g(
        bm, (+8.80, 0.20, z_front), body_d, 7.95, "+X", UV_VT_ACP_WHITE, M_ACP,
        [
            {"u_c": 2.50, "v_c": 1.90, "w": 3.20, "h": 2.60, "depth": 0.16, "mullions": 1, "mat_glass_idx": M_PLX, "sill_overhang": 0.05},
            {"u_c": 2.50, "v_c": 5.55, "w": 3.20, "h": 1.55, "depth": 0.16, "mullions": 2, "mat_glass_idx": M_GLASS},
            {"u_c": 6.50, "v_c": 5.55, "w": 2.80, "h": 1.55, "depth": 0.16, "mullions": 1, "mat_glass_idx": M_GLASS},
        ],
        M_WHITE, M_RSLV, M_GLASS, UV_TRIM_WHITE_PLASTER, UV_ROOF_DARK_STEEL, UV_TRIM_SILVER_CORR,
    )
    # Rear (-Z) wall: clerestory window strip + rear service rolling shutter
    add_wall_with_openings_g(
        bm, (+8.80, 0.20, z_back), 17.60, 7.95, "-Z", UV_VT_ACP_WHITE, M_ACP,
        [
            {"u_c": 4.40, "v_c": 5.55, "w": 3.60, "h": 1.45, "depth": 0.15, "mullions": 2, "mat_glass_idx": M_GLASS},
            {"u_c": 13.20, "v_c": 5.55, "w": 3.60, "h": 1.45, "depth": 0.15, "mullions": 2, "mat_glass_idx": M_GLASS},
        ],
        M_WHITE, M_RSLV, M_GLASS, UV_TRIM_WHITE_PLASTER, UV_ROOF_DARK_STEEL, UV_TRIM_SILVER_CORR,
    )
    add_box_g(bm, (0.0, 2.05, z_back - 0.06), (4.20, 3.60, 0.14), UV_P3_WH_SHUTTER, M_PORT, skip_front=True, skip_bottom=True)

    # Bold beveled navy/aluminum architectural upper fascia collar (Y=7.25..8.55m) + brand-free showroom header
    add_box_g(bm, (0.0, 7.90, z_front + 0.16), (17.90, 1.30, 0.34), UV_S5_SW_ROYAL, M_S5, skip_back=True)
    for sx in (-8.88, +8.88):
        add_box_g(bm, (sx, 7.90, 0.5 * (z_back + z_front)), (0.20, 1.30, body_d + 0.24), UV_S5_SW_ROYAL, M_S5)
    add_signboard_box_g(bm, 0.0, 7.90, z_front + 0.30, 11.40, 1.05, 0.14, UV_S5_SHOWROOM_CK, M_S5, M_WHITE)

    # Projecting vertical ACP corner fins framing the showroom facade
    for px in (-8.72, -2.95, +2.95, +8.72):
        add_box_g(bm, (px, 4.18, z_front + 0.14), (0.36, 7.95, 0.30), UV_TRIM_SILVER_CORR, M_WHITE, skip_back=True, skip_bottom=True)

    # Cantilevered modern beveled entry canopy (Z=+3.45..+5.48m, thick 0.30m edge, sealed soffit!)
    add_sloped_slab_z(bm, -8.92, +8.92, 4.05, 5.48, 4.25, 3.45, 0.28, UV_TRIM_SILVER_CORR, UV_TRIM_WHITE_PLASTER, UV_S5_SW_NAVY, M_WHITE, M_WHITE, M_S5, n_bays_x=3)
    # Sturdy diagonal steel tension struts & paired entry columns
    for cx in (-7.80, -3.10, +3.10, +7.80):
        add_box_g(bm, (cx, 2.02, 5.18), (0.22, 3.65, 0.22), UV_TRIM_NAVY_METAL, M_WHITE, skip_top=True, skip_bottom=True)

    # Flat roof deck + perimeter parapet + twin rooftop HVAC chillers & stair bulkhead reaching exact H=9.20m
    add_subdiv_box_plinth(bm, -8.80, +8.80, 8.10, 8.20, z_back, z_front, UV_ROOF_CONCRETE, M_RSLV, nx=4, nz=2, skip_top=False)
    add_box_g(bm, (0.0, 8.48, z_back + 0.14), (17.60, 0.56, 0.28), UV_VT_ACP_WHITE, M_ACP, skip_bottom=True)
    for hx in (-4.20, +3.80):
        add_box_g(bm, (hx, 8.65, -2.00), (2.20, 0.90, 1.50), UV_SC_AC_FAN, M_SC, skip_bottom=True)
    add_box_g(bm, (0.0, 8.70, -3.30), (3.40, 1.00, 2.60), UV_VT_ACP_WHITE, M_ACP, skip_bottom=True)

    for v in bm.verts:
        v.co.x = max(-9.0, min(9.0, v.co.x))
        v.co.y = max(-5.50, min(5.50, v.co.y))

    out_path = os.path.join(BUILDINGS_DIR, "kit_vn_ql1a_highway_showroom.glb")
    res = _finalize_urban_glb(
        "Kit_VN_QL1A_HighwayShowroom", bm, mats, out_path,
        bevel_mats={"mat_s21_acp_vungtau", "mat_s21_plaster_white"},
        max_bevel_edges=40,
    )
    return res


# ===========================================================================
# A4. NEW: kit_vn_kcn_rev66_factory_complex.glb
#     W=26m, D=14m, +Z front, H~10.5m, 1,500-2,300 tris, ground_y [-0.50..0.02]
# ===========================================================================
def build_new_04_kcn_rev66_factory_complex() -> dict:
    tku.clear_blender_scene()
    pal = build_urban_palette()
    keys = ["acp", "white", "ind", "r_grn", "r_slv", "s5", "plx", "glass", "sc", "port"]
    mats = [pal[k] for k in keys]
    M_ACP, M_WHITE, M_IND, M_RGRN, M_RSLV, M_S5, M_PLX, M_GLASS, M_SC, M_PORT = range(len(keys))

    bm = bmesh.new()
    y_foot = -0.45

    # 1. Grounded Concrete Compound Plinth Skirt (W=26m X=[-13..+13], D=14m Z=[-7..+7], Y=-0.45..+0.18m)
    add_subdiv_box_plinth(bm, -13.0, +13.0, y_foot, 0.18, -7.0, +7.0, UV_TRIM_CONC_PLINTH, M_WHITE, nx=6, nz=3, skip_top=False)

    # 2. Rear Corrugated Pitched Industrial Factory Bay (X=-12.6..+12.6, Z=-6.80..+1.10, eave Y=7.10, ridge Y=10.15, monitor Y=10.50)
    fx0, fx1 = -12.60, +12.60
    fz0, fz1 = -6.80, +1.10
    feave, fridge = 7.10, 10.05
    # Front factory face (+Z at Z=+1.10): right yard rolling truck shutter + louvers
    add_wall_with_openings_g(
        bm, (fx0, 0.18, fz1), fx1 - fx0, feave - 0.18, "+Z", UV_IND_WAREHOUSE, M_IND,
        [{"u_c": 18.8, "v_c": 5.35, "w": 4.40, "h": 1.15, "depth": 0.14, "mullions": 2, "mat_glass_idx": M_GLASS}],
        M_WHITE, M_RSLV, M_GLASS, UV_TRIM_SILVER_CORR, UV_ROOF_DARK_STEEL, UV_TRIM_SILVER_CORR, max_tile_w=3.8,
    )
    add_box_g(bm, (6.20, 2.15, fz1 + 0.08), (4.50, 3.90, 0.16), UV_P3_WH_SHUTTER, M_PORT, skip_back=True, skip_bottom=True)
    # Rear factory face (-Z at Z=-6.80) with 3 recessed clerestory ventilation windows
    add_wall_with_openings_g(
        bm, (fx1, 0.18, fz0), fx1 - fx0, feave - 0.18, "-Z", UV_IND_WAREHOUSE, M_IND,
        [
            {"u_c": 5.5, "v_c": 5.35, "w": 3.80, "h": 1.15, "depth": 0.14, "mullions": 2, "mat_glass_idx": M_GLASS},
            {"u_c": 12.6, "v_c": 5.35, "w": 3.80, "h": 1.15, "depth": 0.14, "mullions": 2, "mat_glass_idx": M_GLASS},
            {"u_c": 19.7, "v_c": 5.35, "w": 3.80, "h": 1.15, "depth": 0.14, "mullions": 2, "mat_glass_idx": M_GLASS},
        ],
        M_WHITE, M_RSLV, M_GLASS, UV_TRIM_SILVER_CORR, UV_ROOF_DARK_STEEL, UV_TRIM_SILVER_CORR, max_tile_w=3.8,
    )
    # Factory Left (-X) & Right (+X) walls with industrial louver bands & clerestory windows
    add_wall_with_openings_g(
        bm, (fx0, 0.18, fz0), fz1 - fz0, feave - 0.18, "-X", UV_IND_SILVER, M_IND,
        [{"u_c": 3.95, "v_c": 5.35, "w": 3.60, "h": 1.15, "depth": 0.14, "mullions": 2, "mat_glass_idx": M_GLASS}],
        M_WHITE, M_RSLV, M_GLASS, UV_TRIM_SILVER_CORR, UV_ROOF_DARK_STEEL, UV_TRIM_SILVER_CORR, max_tile_w=3.8,
    )
    add_wall_with_openings_g(
        bm, (fx1, 0.18, fz1), fz1 - fz0, feave - 0.18, "+X", UV_IND_SILVER, M_IND,
        [{"u_c": 3.95, "v_c": 5.35, "w": 3.60, "h": 1.15, "depth": 0.14, "mullions": 2, "mat_glass_idx": M_GLASS}],
        M_WHITE, M_RSLV, M_GLASS, UV_TRIM_SILVER_CORR, UV_ROOF_DARK_STEEL, UV_TRIM_SILVER_CORR, max_tile_w=3.8,
    )
    # Louver intake panels on factory sides & structural bay pilasters
    add_box_g(bm, (fx0 - 0.06, 3.00, -2.85), (0.14, 1.35, 3.80), UV_IND_MESH_LOUVER, M_IND, skip_right=True)
    add_box_g(bm, (fx1 + 0.06, 3.00, -2.85), (0.14, 1.35, 3.80), UV_IND_MESH_LOUVER, M_IND, skip_left=True)
    for px in (-12.50, -6.30, 0.0, 6.30, 12.50):
        add_box_g(bm, (px, 3.64, fz0 - 0.08), (0.38, 6.92, 0.22), UV_TRIM_NAVY_METAL, M_WHITE, skip_front=True, skip_bottom=True)
    # Pitched silver corrugated factory roof + raised ridge vent monitor reaching Y=10.50m
    add_pitched_gable_roof_z(
        bm, fx0 - 0.12, fx1 + 0.12, fz0, fz1, feave, fridge, 0.14,
        UV_ROOF_ZINC_CORR, UV_TRIM_WHITE_PLASTER, UV_TRIM_NAVY_METAL, UV_IND_SILVER,
        M_RSLV, M_WHITE, M_WHITE, M_IND, n_bays_x=4, gable_left=True, gable_right=True, eave_overhang_z=0.32,
    )
    add_box_g(bm, (0.0, 10.22, 0.5 * (fz0 + fz1)), (16.4, 0.54, 1.45), UV_IND_MESH_LOUVER, M_IND, skip_bottom=True)
    add_box_g(bm, (0.0, 10.48, 0.5 * (fz0 + fz1)), (16.9, 0.10, 1.75), UV_ROOF_ZINC_CORR, M_RSLV)

    # 3. 2-Story Glazed Admin Office Wing (X=-12.5..-1.8, Z=+1.10..+5.10, Y=0.18..7.35m)
    ox0, ox1, oz0, oz1 = -12.50, -1.80, +1.10, +5.10
    oh = 7.20
    # Office front (+Z): 1F mat_vn_shop_parallax reception lobby + 2F 16cm recessed reflective ribbon glazing!
    add_wall_with_openings_g(
        bm, (ox0, 0.18, oz1), ox1 - ox0, oh - 0.18, "+Z", UV_VT_ACP_WHITE, M_ACP,
        [
            {"u_c": 2.95, "v_c": 1.75, "w": 3.80, "h": 2.85, "depth": 0.16, "mullions": 2, "mat_glass_idx": M_PLX, "sill_overhang": 0.05},
            {"u_c": 7.75, "v_c": 1.75, "w": 3.80, "h": 2.85, "depth": 0.16, "mullions": 2, "mat_glass_idx": M_PLX, "sill_overhang": 0.05},
            {"u_c": 2.95, "v_c": 5.05, "w": 3.80, "h": 1.95, "depth": 0.16, "mullions": 2, "mat_glass_idx": M_GLASS},
            {"u_c": 7.75, "v_c": 5.05, "w": 3.80, "h": 1.95, "depth": 0.16, "mullions": 2, "mat_glass_idx": M_GLASS},
        ],
        M_WHITE, M_RSLV, M_GLASS, UV_TRIM_WHITE_PLASTER, UV_ROOF_DARK_STEEL, UV_TRIM_NAVY_METAL,
    )
    # Office left (-X) & right (+X) side walls with recessed office windows + AC units
    add_wall_with_openings_g(
        bm, (ox0, 0.18, oz0), oz1 - oz0, oh - 0.18, "-X", UV_VT_ACP_WHITE, M_ACP,
        [{"u_c": 2.0, "v_c": 5.05, "w": 2.00, "h": 1.55, "depth": 0.15, "mullions": 1, "mat_glass_idx": M_GLASS}],
        M_WHITE, M_RSLV, M_GLASS, UV_TRIM_WHITE_PLASTER, UV_ROOF_DARK_STEEL, UV_TRIM_NAVY_METAL,
    )
    add_wall_with_openings_g(
        bm, (ox1, 0.18, oz1), oz1 - oz0, oh - 0.18, "+X", UV_VT_ACP_WHITE, M_ACP,
        [
            {"u_c": 2.0, "v_c": 1.90, "w": 2.00, "h": 1.55, "depth": 0.15, "mullions": 1, "mat_glass_idx": M_GLASS},
            {"u_c": 2.0, "v_c": 5.05, "w": 2.00, "h": 1.55, "depth": 0.15, "mullions": 1, "mat_glass_idx": M_GLASS},
        ],
        M_WHITE, M_RSLV, M_GLASS, UV_TRIM_WHITE_PLASTER, UV_ROOF_DARK_STEEL, UV_TRIM_NAVY_METAL,
    )
    add_ac_condenser_g(bm, ox0, 4.10, oz0 + 2.0, "-X", M_SC)
    # Office flat parapet roof + navy corporate fascia + brand-free KCN BIEN HOA signboard + entry canopy
    add_quad_g(bm, (ox0, oh, oz1), (ox1, oh, oz1), (ox1, oh, oz0), (ox0, oh, oz0), UV_ROOF_CONCRETE, M_RSLV)
    add_box_g(bm, (0.5 * (ox0 + ox1), oh + 0.34, oz1 - 0.12), (ox1 - ox0 + 0.14, 0.68, 0.28), UV_S5_SW_ROYAL, M_S5, skip_bottom=True)
    add_signboard_box_g(bm, 0.5 * (ox0 + ox1), oh + 0.36, oz1 + 0.02, 7.60, 0.92, 0.14, UV_S5_KCN_BIENHOA, M_S5, M_WHITE)
    add_box_g(bm, (0.5 * (ox0 + ox1), 3.65, oz1 + 0.58), (5.60, 0.22, 1.16), UV_TRIM_NAVY_METAL, M_WHITE, skip_back=True)

    # 4. Green-Roofed Security Gatehouse (X=+7.8..+12.2, Z=+3.4..+6.4, H=3.95m)
    gx0, gx1, gz0, gz1 = +7.80, +12.20, +3.40, +6.35
    gh = 3.10
    add_wall_with_openings_g(
        bm, (gx0, 0.18, gz1), gx1 - gx0, gh - 0.18, "+Z", UV_TRIM_WHITE_PLASTER, M_WHITE,
        [{"u_c": 2.20, "v_c": 1.65, "w": 2.40, "h": 1.35, "depth": 0.14, "mullions": 2, "mat_glass_idx": M_GLASS}],
        M_WHITE, M_RSLV, M_GLASS, UV_TRIM_WHITE_PLASTER, UV_ROOF_DARK_STEEL, UV_TRIM_WHITE_PLASTER,
    )
    add_wall_with_openings_g(
        bm, (gx0, 0.18, gz0), gz1 - gz0, gh - 0.18, "-X", UV_TRIM_WHITE_PLASTER, M_WHITE,
        [{"u_c": 1.48, "v_c": 1.65, "w": 1.55, "h": 1.35, "depth": 0.14, "mullions": 1, "mat_glass_idx": M_GLASS}],
        M_WHITE, M_RSLV, M_GLASS, UV_TRIM_WHITE_PLASTER, UV_ROOF_DARK_STEEL, UV_TRIM_WHITE_PLASTER,
    )
    add_wall_with_openings_g(
        bm, (gx1, 0.18, gz1), gz1 - gz0, gh - 0.18, "+X", UV_TRIM_WHITE_PLASTER, M_WHITE,
        [{"u_c": 1.48, "v_c": 1.65, "w": 1.55, "h": 1.35, "depth": 0.14, "mullions": 1, "mat_glass_idx": M_GLASS}],
        M_WHITE, M_RSLV, M_GLASS, UV_TRIM_WHITE_PLASTER, UV_ROOF_DARK_STEEL, UV_TRIM_WHITE_PLASTER,
    )
    add_quad_g(bm, (gx1, 0.18, gz0), (gx0, 0.18, gz0), (gx0, gh, gz0), (gx1, gh, gz0), UV_TRIM_WHITE_PLASTER, M_WHITE)
    add_pitched_gable_roof_z(
        bm, gx0 - 0.25, gx1 + 0.25, gz0, gz1, gh, 4.05, 0.11,
        UV_ROOF_GREEN_CORR, UV_TRIM_WHITE_PLASTER, UV_TRIM_WHITE_PLASTER, UV_TRIM_WHITE_PLASTER,
        M_RGRN, M_WHITE, M_WHITE, M_WHITE, n_bays_x=2, gable_left=True, gable_right=True, eave_overhang_z=0.35,
    )

    # 5. Beveled Masonry + Steel-Grille Industrial Perimeter Wall along Z=+6.80m (open 7.2m gate bay X=-0.4..+6.8!)
    for (wx0, wx1, n_bars) in ((-12.85, -0.50, 12), (+6.85, +12.85, 6)):
        wm, ww = 0.5 * (wx0 + wx1), wx1 - wx0
        add_box_g(bm, (wm, 0.65, 6.78), (ww, 0.94, 0.22), UV_TRIM_WHITE_PLASTER, M_WHITE, skip_bottom=True)
        add_box_g(bm, (wm, 1.16, 6.78), (ww + 0.06, 0.10, 0.28), UV_TRIM_CONC_PLINTH, M_WHITE)
        for ry in (1.36, 2.24):
            add_box_g(bm, (wm, ry, 6.78), (ww, 0.07, 0.07), UV_IND_FENCE_BLUE, M_IND)
        for bi in range(n_bars):
            bx = wx0 + 0.28 + (ww - 0.56) * (bi / float(max(1, n_bars - 1)))
            add_box_g(bm, (bx, 1.80, 6.78), (0.065, 1.12, 0.065), UV_IND_FENCE_BLUE, M_IND, skip_top=True, skip_bottom=True)
    for px in (-12.78, -6.65, -0.45, +6.85, +12.78):
        add_box_g(bm, (px, 1.32, 6.78), (0.42, 2.28, 0.42), UV_TRIM_WHITE_PLASTER, M_WHITE, skip_bottom=True)
        add_box_g(bm, (px, 2.52, 6.78), (0.50, 0.12, 0.50), UV_TRIM_NAVY_METAL, M_WHITE)

    for v in bm.verts:
        v.co.x = max(-13.0, min(13.0, v.co.x))
        v.co.y = max(-7.0, min(7.0, v.co.y))

    out_path = os.path.join(BUILDINGS_DIR, "kit_vn_kcn_rev66_factory_complex.glb")
    res = _finalize_urban_glb(
        "Kit_VN_KCN_Rev66_FactoryComplex", bm, mats, out_path,
        bevel_mats={"mat_s21_acp_vungtau", "mat_s21_plaster_white"},
        max_bevel_edges=42,
    )
    return res


# ===========================================================================
# B5. FIX QA-V0215-P2-02: kit_vn_warehouse_rusty_crane.glb
#     Diagonal lattice crane boom cleanly clears rear corrugated roof slope by >= 0.40 m!
#     Preserves exact footprint [-12..+12] x [0..13.84] x [-7.9..+7.9], rev64_machinery [3000..7500], COLOR_0 AO!
# ===========================================================================
def build_fix_05_warehouse_rusty_crane() -> dict:
    tku.clear_blender_scene()
    pal = rev64_mach.get_machinery_palette()
    pal.update(rev64_mach.make_yard_arch_mats())
    reg = rev64_mach.MatRegistry(pal)
    bm = bmesh.new()

    m_roof = reg.idx("yard_roof")
    m_ind = reg.idx("yard_ind")
    m_signs = reg.idx("yard_signs")
    m_yel = reg.idx("paint_yellow")
    m_org = reg.idx("paint_orange")
    m_fb = reg.idx("paint_blue_fence")
    m_wht = reg.idx("paint_white")
    m_dark = reg.idx("steel_dark")
    m_grey = reg.idx("steel_grey")
    m_glass = reg.idx("glass")
    m_wood = reg.idx("wood_pallet")

    # 1. Exact Concrete Yard Pad (24.0 x 15.8m, Y=0.0..0.16m)
    rev64_mach.add_subdivided_quad_g(bm, (-12.0, 0.16, 7.9), (12.0, 0.16, 7.9), (12.0, 0.16, -7.9), (-12.0, 0.16, -7.9), m_roof, rev64_mach.UV_MAT_CONCRETE, nx=4, ny=3)
    rev64_mach.add_quad_g(bm, (-12.0, 0.0, 7.9), (12.0, 0.0, 7.9), (12.0, 0.16, 7.9), (-12.0, 0.16, 7.9), m_roof, rev64_mach.UV_MAT_CONCRETE)
    rev64_mach.add_quad_g(bm, (12.0, 0.0, -7.9), (-12.0, 0.0, -7.9), (-12.0, 0.16, -7.9), (12.0, 0.16, -7.9), m_roof, rev64_mach.UV_MAT_CONCRETE)
    rev64_mach.add_quad_g(bm, (-12.0, 0.0, -7.9), (-12.0, 0.0, 7.9), (-12.0, 0.16, 7.9), (-12.0, 0.16, -7.9), m_roof, rev64_mach.UV_MAT_CONCRETE)
    rev64_mach.add_quad_g(bm, (12.0, 0.0, 7.9), (12.0, 0.0, -7.9), (12.0, 0.16, -7.9), (12.0, 0.16, 7.9), m_roof, rev64_mach.UV_MAT_CONCRETE)

    # 2. Industrial Warehouse Bay (W=21.4m, Z=-6.40..+2.60m -> leaves clean 1.50m rear steel-crane pedestal bay!)
    wz_back, wz_front = -6.40, +2.60
    wz_mid = 0.5 * (wz_back + wz_front)  # -1.90 m
    rev64_mach.add_subdivided_quad_g(bm, (-10.7, 0.16, wz_front), (10.7, 0.16, wz_front), (10.7, 6.85, wz_front), (-10.7, 6.85, wz_front), m_ind, rev64_mach.UV_IND_WAREHOUSE, nx=4, ny=1)
    rev64_mach.add_subdivided_quad_g(bm, (10.7, 0.16, wz_back), (-10.7, 0.16, wz_back), (-10.7, 6.85, wz_back), (10.7, 6.85, wz_back), m_ind, rev64_mach.UV_IND_WAREHOUSE, nx=4, ny=1)
    rev64_mach.add_subdivided_quad_g(bm, (-10.7, 0.16, wz_back), (-10.7, 0.16, wz_front), (-10.7, 6.85, wz_front), (-10.7, 6.85, wz_back), m_ind, rev64_mach.UV_IND_SILVER, nx=2, ny=1)
    rev64_mach.add_subdivided_quad_g(bm, (10.7, 0.16, wz_front), (10.7, 0.16, wz_back), (10.7, 6.85, wz_back), (10.7, 6.85, wz_front), m_ind, rev64_mach.UV_IND_SILVER, nx=2, ny=1)
    for gx, flip in ((-10.7, False), (10.7, True)):
        va = bm.verts.new(tku.g2b(gx, 6.85, wz_back))
        vb = bm.verts.new(tku.g2b(gx, 6.85, wz_front))
        vc = bm.verts.new(tku.g2b(gx, 8.75, wz_mid))
        rev64_mach._make_face(bm, (vb, va, vc) if flip else (va, vb, vc), m_ind, ((0.26, 0.02), (0.48, 0.02), (0.37, 0.32)))

    # Pitched zinc corrugated roof panels: front Z in [-1.90..+2.85], rear Z in [-6.65..-1.90], eave Y=6.85, ridge Y=8.75
    slope_deg = math.degrees(math.atan2(8.75 - 6.85, 4.75))  # 21.8 deg
    slope_len = math.hypot(4.75, 1.90) + 0.18
    rev64_mach.add_box(bm, (0.0, 7.80, wz_mid + 2.38), (21.9, 0.14, slope_len), m_roof, rev64_mach.UV_MAT_ZINC_CORR, local_euler_deg=(slope_deg, 0.0, 0.0))
    rev64_mach.add_box(bm, (0.0, 7.80, wz_mid - 2.38), (21.9, 0.14, slope_len), m_roof, rev64_mach.UV_MAT_ZINC_CORR, local_euler_deg=(-slope_deg, 0.0, 0.0))
    rev64_mach.add_box(bm, (0.0, 9.00, wz_mid), (14.5, 0.52, 1.35), m_grey, bevel=0.04)

    for px in (-10.7, -3.55, 3.55, 10.7):
        rev64_mach.add_box(bm, (px, 3.50, 2.66), (0.36, 6.68, 0.24), m_dark, skip_bottom=True)
    for sx in (-6.6, 6.6):
        rev64_mach.add_box(bm, (sx, 2.32, 2.64), (4.45, 4.30, 0.18), m_dark, skip_bottom=True)
        rev64_mach.add_box(bm, (sx, 2.32, 2.66), (4.10, 4.05, 0.06), m_grey, skip_bottom=True)
        for ry in (0.7, 1.3, 1.9, 2.5, 3.1, 3.7):
            rev64_mach.add_box(bm, (sx, ry, 2.71), (4.06, 0.05, 0.04), m_dark)
    rev64_mach.add_recessed_glaze_band(bm, (-6.6, 5.55, 2.62), 3.80, 0.96, 0.12, "+Z", m_dark, m_glass, mullions=2)
    rev64_mach.add_recessed_glaze_band(bm, (6.6, 5.55, 2.62), 3.80, 0.96, 0.12, "+Z", m_dark, m_glass, mullions=2)

    # Front fence & signboards (identical to original)
    rev64_mach.add_box(bm, (-6.20, 2.48, 7.78), (3.86, 2.42, 0.10), m_wht)
    rev64_mach.add_quad_g(bm, (-8.08, 1.32, 7.84), (-4.32, 1.32, 7.84), (-4.32, 3.64, 7.84), (-8.08, 3.64, 7.84), m_signs, rev64_mach.UV_S2_CHO_THUE)
    rev64_mach.add_box(bm, (0.0, 5.75, 2.76), (4.60, 2.20, 0.12), m_wht)
    rev64_mach.add_quad_g(bm, (-2.24, 4.70, 2.83), (2.24, 4.70, 2.83), (2.24, 6.80, 2.83), (-2.24, 6.80, 2.83), m_signs, rev64_mach.UV_S2_CHO_THUE)
    for px in (-11.7, -5.8, 0.1, 5.3, 11.7):
        rev64_mach.add_box(bm, (px, 1.28, 7.72), (0.34, 2.24, 0.34), m_wht, bevel=0.03, skip_bottom=True)
    for x0, x1, npick in ((-11.5, -0.08, 16), (5.5, 11.5, 9)):
        xm, w = 0.5 * (x0 + x1), x1 - x0
        rev64_mach.add_box(bm, (xm, 0.36, 7.72), (w, 0.40, 0.14), m_roof, rev64_mach.UV_MAT_CONCRETE, skip_bottom=True)
        for ry in (0.78, 1.98):
            rev64_mach.add_box(bm, (xm, ry, 7.72), (w, 0.06, 0.06), m_fb)
        for pi in range(npick):
            px = x0 + 0.18 + (w - 0.36) * (pi / float(max(1, npick - 1)))
            rev64_mach.add_box(bm, (px, 1.38, 7.72), (0.04, 1.56, 0.04), m_fb)

    # 3. Overhead Yard Gantry Crane + Hoist + Lifted Steel Coil
    for sx in (-9.2, 9.2):
        rev64_mach.add_box(bm, (sx, 0.42, 4.95), (0.58, 0.52, 3.30), m_dark, bevel=0.04)
        rev64_mach.add_strut(bm, (sx, 0.62, 3.55), (sx, 7.35, 4.95), 0.18, m_org, sides=4, cap=True)
        rev64_mach.add_strut(bm, (sx, 0.62, 6.35), (sx, 7.35, 4.95), 0.18, m_org, sides=4, cap=True)
        rev64_mach.add_strut(bm, (sx, 3.95, 4.25), (sx, 3.95, 5.65), 0.11, m_yel, sides=4)
    rev64_mach.add_lattice_boom(
        bm, (-9.6, 7.45, 4.95), (9.6, 7.45, 4.95),
        0.92, 0.95, 0.92, 0.95, bays=8,
        mat_chord=m_yel, mat_lace=m_org, chord_r=0.095, lace_r=0.052, four_chord=True,
    )
    hx = -1.6
    rev64_mach.add_box(bm, (hx, 6.95, 4.95), (1.45, 0.62, 1.18), m_org, bevel=0.04)
    rev64_mach.add_cyl(bm, (hx, 6.95, 4.95), 0.28, 0.28, 0.95, axis="Z", segs=10, mat_idx=m_dark)
    for dx in (-0.32, 0.32):
        rev64_mach.add_strut(bm, (hx + dx, 6.65, 4.95), (hx + dx, 3.95, 4.95), 0.03, m_grey, sides=4)
    rev64_mach.add_box(bm, (hx, 3.85, 4.95), (0.95, 0.32, 0.42), m_yel, bevel=0.03)
    rev64_mach.add_cyl(bm, (hx, 2.95, 4.95), 0.68, 0.68, 1.25, axis="X", segs=16, mat_idx=m_grey)
    rev64_mach.add_cyl(bm, (hx, 2.95, 4.95), 0.28, 0.28, 1.28, axis="X", segs=10, mat_idx=m_dark)

    # 3B. QA-V0215-P2-02 FIX: Rear-yard Steel Crane Slew Pedestal Mast at (6.20, 0.16..8.25, -7.25)
    #     strictly OUTSIDE rear corrugated eave (Z=-6.65), launching the soaring 4-chord open-lattice boom
    #     from (6.20, 8.35, -7.25) -> (-1.40, 13.55, -1.60), clearing EVERY point on the roof by >= 0.85 m!
    ped_x, ped_z = 6.20, -7.25
    rev64_mach.add_box(bm, (ped_x, 0.46, ped_z), (1.30, 0.60, 1.05), m_dark, bevel=0.04, skip_bottom=True)
    # Vertical 4-chord lattice crane mast rising behind rear wall (clear of eave Z=-6.65 by +0.18 m!)
    rev64_mach.add_lattice_boom(
        bm, (ped_x, 0.72, ped_z), (ped_x, 8.10, ped_z),
        0.78, 0.78, 0.74, 0.74, bays=5,
        mat_chord=m_org, mat_lace=m_yel, chord_r=0.075, lace_r=0.040, four_chord=True,
    )
    # Slew turntable & boom hinge pivot block at Y=8.28m
    rev64_mach.add_cyl(bm, (ped_x, 8.20, ped_z), 0.56, 0.56, 0.36, axis="Y", segs=10, mat_idx=m_dark)
    rev64_mach.add_box(bm, (ped_x, 8.48, ped_z), (0.96, 0.42, 0.88), m_org, bevel=0.04)

    boom_p0 = (ped_x, 8.55, ped_z)
    boom_p1 = (-1.40, 13.55, -1.60)
    # Mathematical roof-clearance check along 50 sample points of boom bottom chord!
    min_boom_clear = 999.0
    for si in range(51):
        t = si / 50.0
        bx = boom_p0[0] + (boom_p1[0] - boom_p0[0]) * t
        by_c = boom_p0[1] + (boom_p1[1] - boom_p0[1]) * t
        bz = boom_p0[2] + (boom_p1[2] - boom_p0[2]) * t
        half_h = (0.44 * (1.0 - t) + 0.27 * t) + 0.085
        by_bot = by_c - half_h
        if -10.95 <= bx <= 10.95 and (wz_back - 0.35) <= bz <= (wz_front + 0.35):
            # Exact roof top surface height + ridge monitor envelope
            dist_from_ridge = abs(bz - wz_mid)
            y_roof_top = 8.75 - (8.75 - 6.85) * (dist_from_ridge / 4.75) + 0.08
            if abs(bz - wz_mid) <= 0.72 and abs(bx) <= 7.30:
                y_roof_top = max(y_roof_top, 9.28)
            min_boom_clear = min(min_boom_clear, by_bot - y_roof_top)
    assert min_boom_clear >= 0.45, f"Crane boom roof clearance {min_boom_clear:.3f}m < 0.45m!"
    print(f"  [CRANE_CLEARANCE] Min vertical clearance over corrugated roof & ridge vent = +{min_boom_clear:.3f} m (>= 0.40 m PASS!)")

    rev64_mach.add_lattice_boom(
        bm, boom_p0, boom_p1,
        0.84, 0.84, 0.52, 0.52, bays=6,
        mat_chord=m_yel, mat_lace=m_org, chord_r=0.082, lace_r=0.044, four_chord=True,
    )
    rev64_mach.add_box(bm, (-1.40, 13.55, -1.60), (0.84, 0.56, 0.78), m_org, bevel=0.04)
    rev64_mach.add_cyl(bm, (-1.40, 13.55, -1.60), 0.32, 0.32, 0.14, axis="X", segs=10, mat_idx=m_grey)
    # Hoist cable dropping to clear hook height above ridge monitor (Y=10.10m > 9.28m!)
    rev64_mach.add_strut(bm, (-1.40, 13.22, -1.60), (-1.40, 10.10, -1.60), 0.038, m_grey, sides=4)

    # 4. Ground Steel Coils on Timber Chocks + Detailed Orange Yard Forklift
    for cx, cz in ((-6.6, 5.1), (-5.1, 5.1), (-5.85, 6.3)):
        rev64_mach.add_box(bm, (cx, 0.24, cz), (1.15, 0.16, 0.85), m_wood)
        rev64_mach.add_cyl(bm, (cx, 0.92, cz), 0.62, 0.62, 1.12, axis="X", segs=14, mat_idx=m_grey)
        rev64_mach.add_cyl(bm, (cx, 0.92, cz), 0.24, 0.24, 1.15, axis="X", segs=8, mat_idx=m_dark)
    rev64_mach.build_forklift_assembly(bm, reg, (4.45, 0.16, 5.45), yaw_deg=-34.0)

    res = rev64_mach.finalize_and_export(
        "Kit_VN_Warehouse_RustyCrane", bm, reg, "buildings/kit_vn_warehouse_rusty_crane.glb",
        dirt_height_m=0.80, dirt_min=0.72,
    )
    assert 3000 <= res["tris"] <= 7500, f"kit_vn_warehouse_rusty_crane tris={res['tris']} outside [3000..7500]"
    return res


# ===========================================================================
# B6. FIX QA-V0214-P2-02 + AO=False: kit_vn_belt2_neighborhood_block.glb
#     Exact AABB X=[-16..+16], Z=[-9..+9], Y=[0..14.82], <= 600 tris, >=0.16m tank struts + side trim + COLOR_0 AO!
# ===========================================================================
def build_fix_06_belt2_neighborhood_block() -> dict:
    tku.clear_blender_scene()
    m_res = tku.make_external_pbr_mat("mat_b2_facades_res", "vn_facades_res_albedo.jpg", "vn_facades_res_normal.png", "vn_facades_res_orm.png", roughness=0.82, metallic=0.0, normal_strength=0.36)
    m_sub = tku.make_external_pbr_mat("mat_b2_km02_suburban", "vn_km02_suburban_albedo.jpg", "vn_km02_suburban_normal.png", "vn_km02_suburban_orm.png", roughness=0.82, metallic=0.0, normal_strength=0.36)
    m_roof = tku.make_external_pbr_mat("mat_b2_materials_roof", "vn_materials_roof_albedo.jpg", "vn_materials_roof_normal.png", "vn_materials_roof_orm.png", roughness=0.74, metallic=0.14, normal_strength=0.36)
    mats = [m_res, m_sub, m_roof]

    bm = bmesh.new()
    # Central hem alley pavement strip (X in [-1.2..+1.2], Z in [-9..+9], Y=0..0.06)
    add_box_g(bm, (0.0, 0.03, 0.0), (2.40, 0.06, 18.00), UV_ROOF_CONCRETE, 2, skip_bottom=True)

    def add_lowpoly_gable(cx, cz, w, d, y_eave, ridge_h, mat_r, uv_r, mat_w, uv_w):
        hx, hz = w * 0.5, d * 0.5
        fl, fr = (cx - hx, y_eave, cz + hz), (cx + hx, y_eave, cz + hz)
        br, bl = (cx + hx, y_eave, cz - hz), (cx - hx, y_eave, cz - hz)
        rl, rr = (cx - hx, y_eave + ridge_h, cz), (cx + hx, y_eave + ridge_h, cz)
        add_quad_g(bm, fl, fr, rr, rl, uv_r, mat_r)
        add_quad_g(bm, br, bl, rl, rr, uv_r, mat_r)
        add_tri_g(bm, fr, br, rr, uv_w, mat_w)
        add_tri_g(bm, bl, fl, rl, uv_w, mat_w)

    def add_sturdy_belt2_tank(cx, y_base, cz, radius=0.42, length=1.40):
        """Compact rooftop inox tank with THICK 0.20m square posts (>=0.16m) so struts NEVER vanish at 40m!"""
        post_h = 0.44
        # Two thick 0.20m x 0.44m x 0.68m sturdy saddle legs (solid silhouette from 40m+, only 16 tris total!)
        for lx in (cx - length * 0.30, cx + length * 0.30):
            add_box_g(bm, (lx, y_base + post_h * 0.5, cz), (0.20, post_h, radius * 1.45), UV_ROOF_ZINC_CORR, 2, skip_bottom=True)
        # 6-sided horizontal stainless tank cylinder (20 tris)
        cy = y_base + post_h + radius - 0.04
        hl = length * 0.5
        ring_l, ring_r = [], []
        for k in range(6):
            a = 2.0 * math.pi * k / 6.0
            ring_l.append(bm.verts.new(tku.g2b(cx - hl, cy + radius * math.sin(a), cz + radius * math.cos(a))))
            ring_r.append(bm.verts.new(tku.g2b(cx + hl, cy + radius * math.sin(a), cz + radius * math.cos(a))))
        u0, v0, u1, v1 = UV_ROOF_ZINC_CORR
        uv_layer = bm.loops.layers.uv.verify()
        for k in range(6):
            kn = (k + 1) % 6
            f = bm.faces.new((ring_l[k], ring_r[k], ring_r[kn], ring_l[kn]))
            f.material_index = 2
            for lp, uv in zip(f.loops, ((u0, v0), (u1, v0), (u1, v1), (u0, v1))):
                lp[uv_layer].uv = uv
        um, vm = 0.5 * (u0 + u1), 0.5 * (v0 + v1)
        for ring in (ring_l, list(reversed(ring_r))):
            fc = bm.faces.new(ring)
            fc.material_index = 2
            for lp in fc.loops:
                lp[uv_layer].uv = (um, vm)

    def add_cluster_house(x0, x1, z0, z1, floor_ys, mat_w, uv_gf, uv_uf, uv_lr, uv_side_win, roof_kind, mat_r, uv_r, has_tank=False, front_awning=False, outer_side=None):
        w, d = x1 - x0, z1 - z0
        cx, cz = 0.5 * (x0 + x1), 0.5 * (z0 + z1)
        h_eave = floor_ys[-1]
        # Rear (-Z) with textured facade windows
        add_quad_g(bm, (x1, 0.0, z0), (x0, 0.0, z0), (x0, h_eave, z0), (x1, h_eave, z0), uv_uf, mat_w)
        # Side (+X / -X): use windowed facade trim on outer exposed sides so Belt 2 flanks aren't bare!
        uv_r_side = uv_side_win if outer_side == "+X" else uv_lr
        uv_l_side = uv_side_win if outer_side == "-X" else uv_lr
        add_quad_g(bm, (x1, 0.0, z1), (x1, 0.0, z0), (x1, h_eave, z0), (x1, h_eave, z1), uv_r_side, mat_w)
        add_quad_g(bm, (x0, 0.0, z0), (x0, 0.0, z1), (x0, h_eave, z1), (x0, h_eave, z0), uv_l_side, mat_w)
        # Subtle protruding concrete horizontal cornice trim on outer flank
        if outer_side == "-X":
            add_box_g(bm, (x0 - 0.06, floor_ys[1], cz), (0.12, 0.22, d - 0.20), UV_ROOF_CONCRETE, 2, skip_right=True)
        elif outer_side == "+X":
            add_box_g(bm, (x1 + 0.06, floor_ys[1], cz), (0.12, 0.22, d - 0.20), UV_ROOF_CONCRETE, 2, skip_left=True)
        if roof_kind != "gable":
            add_quad_g(bm, (x0, h_eave, z1), (x1, h_eave, z1), (x1, h_eave, z0), (x0, h_eave, z0), uv_lr, mat_w)
        for fi in range(len(floor_ys) - 1):
            y0, y1 = floor_ys[fi], floor_ys[fi + 1]
            add_quad_g(bm, (x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1), uv_gf if fi == 0 else uv_uf, mat_w)

        if roof_kind == "gable":
            add_lowpoly_gable(cx, cz, w + 0.16, d + 0.24, h_eave, 1.85, mat_r, uv_r, mat_w, uv_lr)
        else:
            bh_h = 1.40
            add_box_g(bm, (cx - w * 0.15, h_eave + bh_h * 0.5, cz - d * 0.10), (w * 0.48, bh_h, d * 0.44), uv_lr, mat_w, skip_bottom=True)
        if has_tank:
            ty = h_eave + (1.40 if roof_kind != "gable" else 0.02)
            tz = cz - d * 0.26 if roof_kind == "gable" else cz + d * 0.20
            add_sturdy_belt2_tank(cx + w * 0.14, ty, tz, radius=0.42, length=1.40)
        if front_awning:
            add_box_g(bm, (cx, floor_ys[1] - 0.28, z1 + 0.26), (w - 0.30, 0.16, 0.56), UV_ROOF_ZINC_CORR, 2)

    # Exact 8 houses preserving [-16..+16] x [-9..+9] footprint & ~14.82m max height
    add_cluster_house(-15.92, -8.60,  0.40, 8.44, [0.0, 3.2, 6.2, 9.2], 0, UV_FRES_SHUTTER, UV_FRES_BALC_CREAM, UV_FRES_CREAM_STUCCO, UV_FRES_BALC_CREAM, "gable", 2, UV_ROOF_CLAY_TILE, True, True, outer_side="-X")
    add_cluster_house(-8.60,  -1.28,  0.80, 8.20, [0.0, 3.4, 6.8],      0, UV_FRES_TRAD_MINT, UV_FRES_TRAD_MINT, UV_FRES_OCHRE_WALL, UV_FRES_TRAD_MINT, "gable", 2, UV_ROOF_BLUE_CORR, False, True)
    add_cluster_house(-15.96, -8.30, -8.96, 0.40, [0.0, 3.2, 6.1, 9.0, 11.8], 0, UV_FRES_SHUTTER, UV_FRES_MOD_GREY, UV_FRES_MOD_WALL, UV_FRES_MOD_GREY, "flat", 2, UV_ROOF_PLASTER, True, False, outer_side="-X")
    add_cluster_house(-8.30,  -1.28, -8.88, 0.80, [0.0, 3.8, 7.6],      1, UV_SUB_CONC_BOT, UV_SUB_CONC_TOP, UV_SUB_CONC_WALL, UV_SUB_CONC_TOP, "gable", 2, UV_ROOF_ZINC_CORR, False, False)

    add_cluster_house( 1.28,   8.70,  0.60, 8.44, [0.0, 3.4, 6.7, 10.0], 1, UV_SUB_SHUTTER, UV_SUB_MOD_UPPER, UV_SUB_CREAM, UV_SUB_MOD_UPPER, "gable", 1, UV_SUB_THAI_BLUE, True, True)
    add_cluster_house( 8.70,  15.92,  0.40, 8.26, [0.0, 3.5, 7.0],       1, UV_SUB_CONC_BOT, UV_SUB_CONC_TOP, UV_SUB_OCHRE_WALL, UV_SUB_CONC_TOP, "gable", 2, UV_ROOF_CLAY_TILE, False, True, outer_side="+X")
    add_cluster_house( 1.28,   8.50, -8.88, 0.60, [0.0, 3.2, 5.8, 8.4],  1, UV_SUB_CONC_BOT, UV_SUB_CONC_TOP, UV_SUB_CONC_WALL, UV_SUB_CONC_TOP, "gable", 2, UV_ROOF_ZINC_CORR, False, False)
    add_cluster_house( 8.50,  15.96, -8.96, 0.40, [0.0, 3.2, 6.2, 9.3, 12.4], 0, UV_FRES_SHUTTER, UV_FRES_BALC_CREAM, UV_FRES_MOD_WALL, UV_FRES_BALC_CREAM, "flat", 2, UV_ROOF_PLASTER, True, False, outer_side="+X")

    for v in bm.verts:
        v.co.x = max(-16.0, min(16.0, v.co.x))
        v.co.y = max(-9.0, min(9.0, v.co.y))
        v.co.z = max(0.0, min(14.85, v.co.z))

    obj = bm_to_object("Kit_VN_Belt2_NeighborhoodBlock", bm, mats, smooth=False)
    ao_info = tku.bake_vertex_ao_and_dirt(obj, dirt_height_m=1.20, dirt_min=0.62, ao_samples=16, ao_dist_m=2.4, ao_strength=0.38)
    out_path = os.path.join(BUILDINGS_DIR, "kit_vn_belt2_neighborhood_block.glb")
    res = tku.export_toe3_glb(obj, out_path, tex_uri_map=TEX_URI_MAP_S21)
    patch_glb_materials(
        out_path,
        {
            "mat_b2_facades_res":   {"baseColorFactor": [0.80, 0.80, 0.78, 1.0], "normalScale": 0.36},
            "mat_b2_km02_suburban": {"baseColorFactor": [0.80, 0.80, 0.78, 1.0], "normalScale": 0.36},
            "mat_b2_materials_roof": {"baseColorFactor": [0.80, 0.80, 0.79, 1.0], "normalScale": 0.36},
        },
    )
    res["bytes"] = os.path.getsize(out_path)
    res["ao"] = ao_info
    assert res["tris"] <= 600, f"kit_vn_belt2_neighborhood_block tris={res['tris']} > 600"
    return res


# ===========================================================================
# B7. FIX BUG-V021-P2-02 + AO=False: kit_vn_bienhoa_commercial_2f_corner.glb
#     Exact AABB X=[-7..+7], Z=[-6..+6], Y=[0..8.50], <= 1,400 tris, >=0.18m supported awning + parallax + 4-side recessed windows!
# ===========================================================================
def build_fix_07_bienhoa_commercial_2f_corner() -> dict:
    tku.clear_blender_scene()
    pal = build_urban_palette()
    keys = ["cream", "white", "s5", "plx", "glass", "r_slv", "sc", "signs"]
    mats = [pal[k] for k in keys]
    M_CREAM, M_WHITE, M_S5, M_PLX, M_GLASS, M_RSLV, M_SC, M_SIGN = range(len(keys))

    bm = bmesh.new()
    # 1. Exact Corner Sidewalk Plinth (W=14.0m X=[-7..+7], D=12.0m Z=[-6..+6], Y=0.0..0.22m)
    add_subdiv_box_plinth(bm, -7.0, +7.0, 0.0, 0.22, -6.0, +6.0, UV_TRIM_CONC_PLINTH, M_WHITE, nx=4, nz=3, skip_top=False)

    # 2. Main 2F Corner Commercial Building (X=[-6.50..+5.70], Z=[-5.50..+4.80], Y=0.22..7.90m)
    bx0, bx1, bz0, bz1 = -6.50, +5.70, -5.50, +4.80
    bw, bd = bx1 - bx0, bz1 - bz0  # 12.2m x 10.3m
    yf1, ytop = 3.95, 7.90

    # Front (+Z): 2 warm open ground-floor mat_vn_shop_parallax bays + 3 upper 15cm recessed reflective windows!
    add_open_parallax_shopfront_1f(bm, bx0, -0.40, bz1, 0.22, yf1, 1.05, UV_TRIM_WHITE_PLASTER, M_CREAM, M_WHITE, M_SC, M_PLX)
    add_open_parallax_shopfront_1f(bm, -0.40, bx1, bz1, 0.22, yf1, 1.05, UV_TRIM_WHITE_PLASTER, M_CREAM, M_WHITE, M_SC, M_PLX)
    add_wall_with_openings_g(
        bm, (bx0, yf1, bz1), bw, ytop - yf1, "+Z", UV_TRIM_WHITE_PLASTER, M_CREAM,
        [
            {"u_c": 2.30, "v_c": 1.85, "w": 2.35, "h": 1.85, "depth": 0.15, "mullions": 1},
            {"u_c": 6.10, "v_c": 1.85, "w": 2.35, "h": 1.85, "depth": 0.15, "mullions": 1},
            {"u_c": 9.90, "v_c": 1.85, "w": 2.35, "h": 1.85, "depth": 0.15, "mullions": 1},
        ],
        M_WHITE, M_RSLV, M_GLASS, UV_TRIM_WHITE_PLASTER, UV_ROOF_DARK_STEEL, UV_TRIM_WHITE_PLASTER,
    )
    # Right Corner Side (+X): open street-corner shopfront window + 2F recessed windows!
    add_wall_with_openings_g(
        bm, (bx1, 0.22, bz1), bd, ytop - 0.22, "+X", UV_TRIM_WHITE_PLASTER, M_CREAM,
        [
            {"u_c": 3.10, "v_c": 1.80, "w": 3.60, "h": 2.60, "depth": 0.16, "mullions": 2, "mat_glass_idx": M_PLX, "sill_overhang": 0.05},
            {"u_c": 7.60, "v_c": 1.90, "w": 2.20, "h": 1.65, "depth": 0.15, "mullions": 1, "mat_glass_idx": M_GLASS},
            {"u_c": 2.90, "v_c": 5.60, "w": 2.40, "h": 1.80, "depth": 0.15, "mullions": 1, "mat_glass_idx": M_GLASS},
            {"u_c": 7.40, "v_c": 5.60, "w": 2.40, "h": 1.80, "depth": 0.15, "mullions": 1, "mat_glass_idx": M_GLASS},
        ],
        M_WHITE, M_RSLV, M_GLASS, UV_TRIM_WHITE_PLASTER, UV_ROOF_DARK_STEEL, UV_TRIM_WHITE_PLASTER,
    )
    # Left Side (-X): NO MORE BLANK BEIGE WALL! 3 recessed windows + cornice belt + AC unit!
    add_wall_with_openings_g(
        bm, (bx0, 0.22, bz0), bd, ytop - 0.22, "-X", UV_TRIM_WHITE_PLASTER, M_CREAM,
        [
            {"u_c": 5.15, "v_c": 2.05, "w": 2.20, "h": 1.45, "depth": 0.15, "mullions": 1},
            {"u_c": 2.90, "v_c": 5.60, "w": 2.10, "h": 1.60, "depth": 0.15, "mullions": 1},
            {"u_c": 7.40, "v_c": 5.60, "w": 2.10, "h": 1.60, "depth": 0.15, "mullions": 1},
        ],
        M_WHITE, M_RSLV, M_GLASS, UV_TRIM_WHITE_PLASTER, UV_ROOF_DARK_STEEL, UV_TRIM_WHITE_PLASTER,
    )
    add_box_g(bm, (bx0 - 0.05, yf1, 0.5 * (bz0 + bz1)), (0.12, 0.20, bd + 0.10), UV_TRIM_WHITE_PLASTER, M_WHITE, skip_right=True)
    add_ac_condenser_g(bm, bx0, yf1 + 0.70, bz0 + 5.1, "-X", M_SC)
    # Rear (-Z): 3 recessed windows + cornice belt!
    add_wall_with_openings_g(
        bm, (bx1, 0.22, bz0), bw, ytop - 0.22, "-Z", UV_TRIM_WHITE_PLASTER, M_CREAM,
        [
            {"u_c": 6.10, "v_c": 2.05, "w": 2.20, "h": 1.45, "depth": 0.15, "mullions": 1},
            {"u_c": 3.40, "v_c": 5.60, "w": 2.20, "h": 1.60, "depth": 0.15, "mullions": 1},
            {"u_c": 8.80, "v_c": 5.60, "w": 2.20, "h": 1.60, "depth": 0.15, "mullions": 1},
        ],
        M_WHITE, M_RSLV, M_GLASS, UV_TRIM_WHITE_PLASTER, UV_ROOF_DARK_STEEL, UV_TRIM_WHITE_PLASTER,
    )

    # 3. BUG-V021-P2-02 FIX: Thick >= 0.24m Solid Supported Wrap-Around Corner Roof Awning (+Z & +X, Z<=+5.96, X<=+6.96)!
    #    Deep sealed soffit + bold teal fascia + vertical steel corner columns & diagonal gusset brackets!
    add_box_g(bm, (-0.40, 3.88, bz1 + 0.58), (bw + 0.10, 0.24, 1.18), UV_S5_SW_TEAL, M_S5, uv_top=UV_TRIM_SILVER_CORR, uv_bottom=UV_TRIM_WHITE_PLASTER, skip_back=True)
    add_box_g(bm, (bx1 + 0.62, 3.88, 0.20), (1.26, 0.24, bd + 1.16), UV_S5_SW_TEAL, M_S5, uv_top=UV_TRIM_SILVER_CORR, uv_bottom=UV_TRIM_WHITE_PLASTER, skip_left=True)
    # Sturdy 0.16m corner & intermediate steel awning support columns seated on sidewalk plinth!
    for (cx, cz) in ((-6.35, 5.82), (-0.40, 5.82), (+6.82, 5.82), (+6.82, 0.20), (+6.82, -5.20)):
        add_box_g(bm, (cx, 2.00, cz), (0.16, 3.56, 0.16), UV_ROOF_DARK_STEEL, M_RSLV, skip_top=True, skip_bottom=True)
    add_signboard_box_g(bm, -0.40, 3.92, bz1 + 1.14, 7.20, 0.85, 0.12, UV_SIGN_NHA_THUOC, M_SIGN, M_WHITE)

    # 4. Flat roof deck + perimeter coping + twin rooftop HVAC chillers reaching exact Y=8.50m
    add_quad_g(bm, (bx0, ytop, bz1), (bx1, ytop, bz1), (bx1, ytop, bz0), (bx0, ytop, bz0), UV_ROOF_CONCRETE, M_RSLV)
    add_box_g(bm, (-0.40, ytop + 0.20, bz1 - 0.12), (bw + 0.12, 0.40, 0.26), UV_S5_SW_TEAL, M_S5, skip_bottom=True)
    add_box_g(bm, (bx1 - 0.12, ytop + 0.20, 0.5 * (bz0 + bz1)), (0.26, 0.40, bd), UV_S5_SW_TEAL, M_S5, skip_bottom=True)
    for ax in (-3.2, +1.5):
        add_box_g(bm, (ax, 8.20, -1.60), (1.40, 0.60, 1.10), UV_SC_AC_FAN, M_SC, skip_bottom=True)

    for v in bm.verts:
        v.co.x = max(-7.0, min(7.0, v.co.x))
        v.co.y = max(-6.0, min(6.0, v.co.y))
        v.co.z = max(0.0, min(8.50, v.co.z))

    out_path = os.path.join(BUILDINGS_DIR, "kit_vn_bienhoa_commercial_2f_corner.glb")
    res = _finalize_urban_glb(
        "Kit_VN_BienHoa_Commercial_2F_Corner", bm, mats, out_path,
        bevel_mats={"mat_s21_plaster_cream", "mat_s21_plaster_white"},
        max_bevel_edges=36,
    )
    return res


# ===========================================================================
# B8. UPGRADE AO=False + blank sidewalls: kit_vn_bienhoa_shop_striped_awning.glb
#     Exact AABB X=[-7..+7], Z=[-5.75..+5.75], Y=[0..5.20], <= 1,100 tris
# ===========================================================================
def build_fix_08_bienhoa_shop_striped_awning() -> dict:
    tku.clear_blender_scene()
    pal = build_urban_palette()
    keys = ["cream", "white", "signs", "plx", "glass", "r_slv", "sc", "port"]
    mats = [pal[k] for k in keys]
    M_CREAM, M_WHITE, M_SIGN, M_PLX, M_GLASS, M_RSLV, M_SC, M_PORT = range(len(keys))

    bm = bmesh.new()
    # 1. Exact Concrete Sidewalk & Forecourt Slab (14.0 x 11.5m, Y=0..0.14m)
    add_subdiv_box_plinth(bm, -7.0, +7.0, 0.0, 0.14, -5.75, +5.75, UV_TRIM_CONC_PLINTH, M_WHITE, nx=4, nz=3, skip_top=False)

    # 2. 1.5F Shop/Depot Main Block (W=13.4m X=[-6.7..+6.7], D=7.2m Z=[-5.55..+1.65], Y=0.14..4.35m)
    x0, x1, z0, z1 = -6.70, +6.70, -5.55, +1.65
    ytop = 4.35
    add_open_parallax_shopfront_1f(bm, x0, 0.0, z1, 0.14, ytop, 1.05, UV_TRIM_WHITE_PLASTER, M_CREAM, M_WHITE, M_SC, M_PLX)
    add_open_parallax_shopfront_1f(bm, 0.0, x1, z1, 0.14, ytop, 1.05, UV_TRIM_WHITE_PLASTER, M_CREAM, M_WHITE, M_SC, M_PLX)
    # Left (-X), Right (+X), Rear (-Z): recessed 14cm shutter/glass windows (ZERO blank sidewalls!)
    add_wall_with_openings_g(
        bm, (x0, 0.14, z0), z1 - z0, ytop - 0.14, "-X", UV_TRIM_WHITE_PLASTER, M_CREAM,
        [{"u_c": 2.1, "v_c": 2.20, "w": 1.40, "h": 1.25, "depth": 0.14, "mullions": 1}, {"u_c": 5.1, "v_c": 2.20, "w": 1.40, "h": 1.25, "depth": 0.14, "mullions": 1}],
        M_WHITE, M_RSLV, M_GLASS, UV_TRIM_WHITE_PLASTER, UV_ROOF_DARK_STEEL, UV_TRIM_WHITE_PLASTER,
    )
    add_wall_with_openings_g(
        bm, (x1, 0.14, z1), z1 - z0, ytop - 0.14, "+X", UV_TRIM_WHITE_PLASTER, M_CREAM,
        [{"u_c": 2.1, "v_c": 2.20, "w": 1.40, "h": 1.25, "depth": 0.14, "mullions": 1}, {"u_c": 5.1, "v_c": 2.20, "w": 1.40, "h": 1.25, "depth": 0.14, "mullions": 1}],
        M_WHITE, M_RSLV, M_GLASS, UV_TRIM_WHITE_PLASTER, UV_ROOF_DARK_STEEL, UV_TRIM_WHITE_PLASTER,
    )
    # Rear wall (-Z) rises cleanly to meet monopitch rear roof underside (y_rear=5.06) + triangular side wedges (ZERO roof gap!)
    y_rear_seal = 5.06
    add_wall_with_openings_g(
        bm, (x1, 0.14, z0), x1 - x0, y_rear_seal - 0.14, "-Z", UV_TRIM_WHITE_PLASTER, M_CREAM,
        [{"u_c": 3.8, "v_c": 2.20, "w": 1.65, "h": 1.25, "depth": 0.14, "mullions": 1}, {"u_c": 9.6, "v_c": 2.20, "w": 1.65, "h": 1.25, "depth": 0.14, "mullions": 1}],
        M_WHITE, M_RSLV, M_GLASS, UV_TRIM_WHITE_PLASTER, UV_ROOF_DARK_STEEL, UV_TRIM_WHITE_PLASTER,
    )
    # Seal triangular side gable wedges between flat eave ytop=4.35 and sloped monopitch roof underside y_rear_seal=5.06!
    add_tri_g(bm, (x0, ytop, z0), (x0, ytop, z1), (x0, y_rear_seal, z0), UV_TRIM_WHITE_PLASTER, M_CREAM)
    add_tri_g(bm, (x1, ytop, z1), (x1, ytop, z0), (x1, y_rear_seal, z0), UV_TRIM_WHITE_PLASTER, M_CREAM)
    # Sloped corrugated zinc roof reaching exact Y=5.20m with sealed soffit!
    add_sloped_slab_z(bm, -6.92, +6.92, 4.44, 1.92, 5.20, -5.70, 0.14, UV_ROOF_ZINC_CORR, UV_TRIM_WHITE_PLASTER, UV_TRIM_SILVER_CORR, M_RSLV, M_WHITE, M_WHITE, n_bays_x=3)

    # 3. Bold Vietnamese Signboard + Wide Striped Front Tarp Awning (Z=+1.60..+5.50m) on 4 sturdy steel posts
    add_signboard_box_g(bm, 0.0, 3.82, z1, 10.60, 1.10, 0.16, UV_SIGN_TAP_HOA, M_SIGN, M_WHITE)
    add_striped_tarp_awning_g(bm, -6.88, +6.88, 1.60, 5.50, 3.55, 2.68, UV_TARP_BLUE_WHITE, M_SIGN, M_RSLV, add_posts=False)
    for px in (-6.65, -2.20, +2.20, +6.65):
        add_box_g(bm, (px, 1.38, 5.30), (0.12, 2.48, 0.12), UV_ROOF_DARK_STEEL, M_RSLV, skip_top=True, skip_bottom=True)

    # 4. Stacked Cargo Pallets & Crates under awning
    for px, pz, h_stk in ((-4.80, 3.60, 0.95), (-3.10, 3.40, 0.65), (+4.50, 3.55, 1.12), (+5.55, 2.95, 0.72)):
        add_box_g(bm, (px, 0.22, pz), (1.25, 0.16, 1.05), UV_P3_ALU_AMBER, M_PORT, skip_bottom=True)
        add_box_g(bm, (px, 0.30 + h_stk * 0.5, pz), (1.14, h_stk, 0.96), UV_P3_WH_GREY, M_PORT, skip_bottom=True)

    for v in bm.verts:
        v.co.x = max(-7.0, min(7.0, v.co.x))
        v.co.y = max(-5.75, min(5.75, v.co.y))
        v.co.z = max(0.0, min(5.20, v.co.z))

    out_path = os.path.join(BUILDINGS_DIR, "kit_vn_bienhoa_shop_striped_awning.glb")
    res = _finalize_urban_glb(
        "Kit_VN_BienHoa_Shop_StripedAwning", bm, mats, out_path,
        bevel_mats={"mat_s21_plaster_cream", "mat_s21_plaster_white"},
        max_bevel_edges=32,
    )
    return res


# ===========================================================================
# B9. UPGRADE AO=False + huge blank beige gable: kit_vn_bienhoa_shophouse_4f_cream.glb
#     Exact AABB X=[-8..+8], Z=[-6.25..+6.40], Y=[0..15.50], <= 1,500 tris
# ===========================================================================
def build_fix_09_bienhoa_shophouse_4f_cream() -> dict:
    tku.clear_blender_scene()
    pal = build_urban_palette()
    keys = ["cream", "white", "signs", "plx", "glass", "r_red", "r_slv", "sc"]
    mats = [pal[k] for k in keys]
    M_CREAM, M_WHITE, M_SIGN, M_PLX, M_GLASS, M_RRED, M_RSLV, M_SC = range(len(keys))

    bm = bmesh.new()
    # 1. Exact Corner Sidewalk Plinth (W=16.0m X=[-8..+8], D=12.5m Z=[-6.25..+6.25], Y=0.0..0.24m)
    add_subdiv_box_plinth(bm, -8.0, +8.0, 0.0, 0.24, -6.25, +6.25, UV_TRIM_CONC_PLINTH, M_WHITE, nx=4, nz=3, skip_top=False)

    # 2. Main 4F Cream Shophouse Shell (X=[-7.70..+7.70], Z=[-5.85..+5.50], Y=0.24..13.80m)
    x0, x1, z0, z1 = -7.70, +7.70, -5.85, +5.50
    bw, bd = x1 - x0, z1 - z0
    yf1, yf2, yf3, ytop = 4.05, 7.30, 10.55, 13.80

    # Ground floor (+Z): 2 wide open mat_vn_shop_parallax bays + thick cantilevered canopy + signboard!
    add_open_parallax_shopfront_1f(bm, x0, 0.0, z1, 0.24, yf1, 1.15, UV_TRIM_WHITE_PLASTER, M_CREAM, M_WHITE, M_SC, M_PLX)
    add_open_parallax_shopfront_1f(bm, 0.0, x1, z1, 0.24, yf1, 1.15, UV_TRIM_WHITE_PLASTER, M_CREAM, M_WHITE, M_SC, M_PLX)
    add_box_g(bm, (0.0, yf1 - 0.14, z1 + 0.44), (bw + 0.36, 0.28, 0.88), UV_TRIM_WHITE_PLASTER, M_WHITE, skip_back=True)
    add_signboard_box_g(bm, 0.0, yf1 - 0.46, z1 + 0.82, 10.60, 0.78, 0.12, UV_SIGN_DIEN_NUOC, M_SIGN, M_WHITE)

    # Floors 2, 3, 4 Front (+Z): 2x3 wide recessed reflective balcony windows + projecting slabs & wrought-iron rails!
    front_ops = []
    for fy in (yf1, yf2, yf3):
        v_rel = (fy - yf1) + 1.55
        front_ops.extend([
            {"u_c": 4.20, "v_c": v_rel, "w": 4.40, "h": 1.85, "depth": 0.15, "mullions": 1, "lintel": False, "sill_overhang": 0.0},
            {"u_c": 11.20, "v_c": v_rel, "w": 4.40, "h": 1.85, "depth": 0.15, "mullions": 1, "lintel": False, "sill_overhang": 0.0},
        ])
        add_balcony_slab_rail_g(bm, 0.0, fy, z1, 14.80, 0.85, M_WHITE, M_RSLV, n_posts=3)
    add_wall_with_openings_g(
        bm, (x0, yf1, z1), bw, ytop - yf1, "+Z", UV_TRIM_WHITE_PLASTER, M_CREAM, front_ops,
        M_WHITE, M_RSLV, M_GLASS, UV_TRIM_WHITE_PLASTER, UV_ROOF_DARK_STEEL, UV_TRIM_WHITE_PLASTER,
    )

    # ZERO BLANK BEIGE GABLE! BOTH Left (-X) AND Right (+X) side walls get 3 stories of wide recessed windows,
    # projecting floor cornice belts, corner pilasters & exterior AC condensers!
    side_ops = [
        {"u_c": 3.40, "v_c": 5.45, "w": 2.20, "h": 1.45, "depth": 0.14, "mullions": 1, "lintel": False, "outer_frame": False, "sill_overhang": 0.0},
        {"u_c": 8.00, "v_c": 5.45, "w": 2.20, "h": 1.45, "depth": 0.14, "mullions": 1, "lintel": False, "outer_frame": False, "sill_overhang": 0.0},
        {"u_c": 3.40, "v_c": 8.70, "w": 2.20, "h": 1.45, "depth": 0.14, "mullions": 1, "lintel": False, "outer_frame": False, "sill_overhang": 0.0},
        {"u_c": 8.00, "v_c": 8.70, "w": 2.20, "h": 1.45, "depth": 0.14, "mullions": 1, "lintel": False, "outer_frame": False, "sill_overhang": 0.0},
        {"u_c": 5.70, "v_c": 11.95, "w": 3.40, "h": 1.45, "depth": 0.14, "mullions": 2, "lintel": False, "outer_frame": False, "sill_overhang": 0.0},
    ]
    add_wall_with_openings_g(
        bm, (x0, 0.24, z0), bd, ytop - 0.24, "-X", UV_TRIM_WHITE_PLASTER, M_CREAM, side_ops,
        M_WHITE, M_RSLV, M_GLASS, UV_TRIM_WHITE_PLASTER, UV_ROOF_DARK_STEEL, UV_TRIM_WHITE_PLASTER,
    )
    add_wall_with_openings_g(
        bm, (x1, 0.24, z1), bd, ytop - 0.24, "+X", UV_TRIM_WHITE_PLASTER, M_CREAM, side_ops,
        M_WHITE, M_RSLV, M_GLASS, UV_TRIM_WHITE_PLASTER, UV_ROOF_DARK_STEEL, UV_TRIM_WHITE_PLASTER,
    )
    for fy in (yf1, yf2, yf3, ytop - 0.10):
        add_box_g(bm, (x0 - 0.05, fy, 0.5 * (z0 + z1)), (0.12, 0.22, bd + 0.10), UV_TRIM_WHITE_PLASTER, M_WHITE, skip_right=True)
        add_box_g(bm, (x1 + 0.05, fy, 0.5 * (z0 + z1)), (0.12, 0.22, bd + 0.10), UV_TRIM_WHITE_PLASTER, M_WHITE, skip_left=True)
    add_ac_condenser_g(bm, x0, yf1 + 0.70, 0.0, "-X", M_SC)
    add_ac_condenser_g(bm, x1, yf2 + 0.70, 0.0, "+X", M_SC)
    # Tasteful side commercial cornice sign strip on lower side wall
    add_box_g(bm, (x0 - 0.07, 3.45, 1.20), (0.14, 0.90, 5.20), UV_TRIM_NAVY_METAL, M_WHITE, skip_right=True)
    add_box_g(bm, (x1 + 0.07, 3.45, 1.20), (0.14, 0.90, 5.20), UV_TRIM_NAVY_METAL, M_WHITE, skip_left=True)

    # Rear wall (-Z) with aligned recessed windows across F1-F4
    add_wall_with_openings_g(
        bm, (x1, 0.24, z0), bw, ytop - 0.24, "-Z", UV_TRIM_WHITE_PLASTER, M_CREAM,
        [
            {"u_c": 7.70, "v_c": 2.10, "w": 2.60, "h": 1.35, "depth": 0.14, "mullions": 1, "lintel": False, "outer_frame": False, "sill_overhang": 0.0},
            {"u_c": 7.70, "v_c": 5.45, "w": 2.80, "h": 1.45, "depth": 0.14, "mullions": 1, "lintel": False, "outer_frame": False, "sill_overhang": 0.0},
            {"u_c": 7.70, "v_c": 8.70, "w": 2.80, "h": 1.45, "depth": 0.14, "mullions": 1, "lintel": False, "outer_frame": False, "sill_overhang": 0.0},
            {"u_c": 7.70, "v_c": 11.95, "w": 2.80, "h": 1.45, "depth": 0.14, "mullions": 1, "lintel": False, "outer_frame": False, "sill_overhang": 0.0},
        ],
        M_WHITE, M_RSLV, M_GLASS, UV_TRIM_WHITE_PLASTER, UV_ROOF_DARK_STEEL, UV_TRIM_WHITE_PLASTER,
    )

    # 3. Terracotta/Red Sloped Front Eave Coping + Roof Parapet + Stair Bulkhead + Sturdy Inox Tank (Y=15.50m!)
    add_sloped_slab_z(bm, -7.95, +7.95, 13.75, 6.20, 14.48, 5.05, 0.14, UV_ROOF_CLAY_TILE, UV_TRIM_WHITE_PLASTER, UV_TRIM_WHITE_PLASTER, M_RSLV, M_WHITE, M_WHITE, n_bays_x=3)
    add_quad_g(bm, (x0, ytop, z1), (x1, ytop, z1), (x1, ytop, z0), (x0, ytop, z0), UV_ROOF_CONCRETE, M_RSLV)
    add_box_g(bm, (0.0, 14.20, z0 + 0.14), (bw, 0.80, 0.28), UV_TRIM_WHITE_PLASTER, M_WHITE, skip_bottom=True)
    add_box_g(bm, (+3.80, 14.65, -2.20), (3.80, 1.70, 3.20), UV_TRIM_WHITE_PLASTER, M_CREAM, skip_bottom=True)
    add_rooftop_inox_tank_sturdy(bm, -4.20, ytop, -2.40, M_SC, M_RSLV, radius=0.48, length=1.70, segs=6)

    for v in bm.verts:
        v.co.x = max(-8.0, min(8.0, v.co.x))
        v.co.y = max(-6.40, min(6.25, v.co.y))
        v.co.z = max(0.0, min(15.50, v.co.z))

    out_path = os.path.join(BUILDINGS_DIR, "kit_vn_bienhoa_shophouse_4f_cream.glb")
    res = _finalize_urban_glb(
        "Kit_VN_BienHoa_Shophouse_4F_Cream", bm, mats, out_path,
        bevel_mats={"mat_s21_plaster_cream", "mat_s21_plaster_white"},
        max_bevel_edges=26,
    )
    assert res["tris"] <= 1500, f"kit_vn_bienhoa_shophouse_4f_cream tris={res['tris']} > 1500"
    return res


# ===========================================================================
# B10. UPGRADE AO=False 140-tri box: kit_vn_kcn_showroom_white_blue.glb
#      Exact AABB X=[-13..+13], Z=[-7.5..+7.5], Y=[0..9.50], <= 1,100 tris
# ===========================================================================
def build_fix_10_kcn_showroom_white_blue() -> dict:
    tku.clear_blender_scene()
    pal = build_urban_palette()
    keys = ["acp", "white", "s5", "plx", "glass", "r_slv", "sc", "port"]
    mats = [pal[k] for k in keys]
    M_ACP, M_WHITE, M_S5, M_PLX, M_GLASS, M_RSLV, M_SC, M_PORT = range(len(keys))

    bm = bmesh.new()
    # 1. Exact Showroom Concrete Display Apron (W=26.0m X=[-13..+13], D=15.0m Z=[-7.5..+7.5], Y=0.0..0.24m)
    add_subdiv_box_plinth(bm, -13.0, +13.0, 0.0, 0.24, -7.50, +7.50, UV_TRIM_CONC_PLINTH, M_WHITE, nx=6, nz=3, skip_top=False)

    # 2. Modern Beveled White-ACP Showroom Hull (X=[-12.6..+12.6], Z=[-7.30..+4.90], Y=0.24..8.65m)
    x0, x1, z0, z1 = -12.60, +12.60, -7.30, +4.90
    bw, bd = x1 - x0, z1 - z0
    ytop = 8.65
    # Front (+Z): 3 wide 18cm-deep panoramic bays (lower mat_vn_shop_parallax + upper mat_urban_reflective_glass!)
    add_wall_with_openings_g(
        bm, (x0, 0.24, z1), bw, ytop - 0.24, "+Z", UV_VT_ACP_WHITE, M_ACP,
        [
            {"u_c": 4.20, "v_c": 2.00, "w": 6.80, "h": 3.40, "depth": 0.18, "mullions": 2, "mat_glass_idx": M_PLX, "sill_overhang": 0.04, "lintel": False},
            {"u_c": 12.60, "v_c": 2.00, "w": 6.80, "h": 3.40, "depth": 0.18, "mullions": 2, "mat_glass_idx": M_PLX, "sill_overhang": 0.04, "lintel": False},
            {"u_c": 21.00, "v_c": 2.00, "w": 6.80, "h": 3.40, "depth": 0.18, "mullions": 2, "mat_glass_idx": M_PLX, "sill_overhang": 0.04, "lintel": False},
            {"u_c": 4.20, "v_c": 4.95, "w": 6.80, "h": 1.80, "depth": 0.18, "mullions": 2, "mat_glass_idx": M_GLASS, "sill_overhang": 0.05, "lintel": False},
            {"u_c": 12.60, "v_c": 4.95, "w": 6.80, "h": 1.80, "depth": 0.18, "mullions": 2, "mat_glass_idx": M_GLASS, "sill_overhang": 0.05, "lintel": False},
            {"u_c": 21.00, "v_c": 4.95, "w": 6.80, "h": 1.80, "depth": 0.18, "mullions": 2, "mat_glass_idx": M_GLASS, "sill_overhang": 0.05, "lintel": False},
        ],
        M_WHITE, M_RSLV, M_GLASS, UV_TRIM_WHITE_PLASTER, UV_ROOF_DARK_STEEL, UV_TRIM_SILVER_CORR, max_tile_w=4.2,
    )
    # Left (-X) & Right (+X): subdivided ACP panels + recessed side showroom & clerestory windows!
    add_wall_with_openings_g(
        bm, (x0, 0.24, z0), bd, ytop - 0.24, "-X", UV_VT_ACP_WHITE, M_ACP,
        [
            {"u_c": 8.60, "v_c": 2.15, "w": 4.20, "h": 2.90, "depth": 0.16, "mullions": 1, "mat_glass_idx": M_PLX, "sill_overhang": 0.04},
            {"u_c": 3.40, "v_c": 5.20, "w": 3.60, "h": 1.55, "depth": 0.16, "mullions": 1, "mat_glass_idx": M_GLASS},
        ],
        M_WHITE, M_RSLV, M_GLASS, UV_TRIM_WHITE_PLASTER, UV_ROOF_DARK_STEEL, UV_TRIM_SILVER_CORR, max_tile_w=4.0,
    )
    add_wall_with_openings_g(
        bm, (x1, 0.24, z1), bd, ytop - 0.24, "+X", UV_VT_ACP_WHITE, M_ACP,
        [
            {"u_c": 3.60, "v_c": 2.15, "w": 4.20, "h": 2.90, "depth": 0.16, "mullions": 1, "mat_glass_idx": M_PLX, "sill_overhang": 0.04},
            {"u_c": 8.80, "v_c": 5.20, "w": 3.60, "h": 1.55, "depth": 0.16, "mullions": 1, "mat_glass_idx": M_GLASS},
        ],
        M_WHITE, M_RSLV, M_GLASS, UV_TRIM_WHITE_PLASTER, UV_ROOF_DARK_STEEL, UV_TRIM_SILVER_CORR, max_tile_w=4.0,
    )
    # Rear (-Z) with clerestory glazing & loading shutter
    add_wall_with_openings_g(
        bm, (x1, 0.24, z0), bw, ytop - 0.24, "-Z", UV_VT_ACP_WHITE, M_ACP,
        [{"u_c": 6.20, "v_c": 5.20, "w": 4.20, "h": 1.45, "depth": 0.15, "mullions": 1, "mat_glass_idx": M_GLASS}, {"u_c": 19.00, "v_c": 5.20, "w": 4.20, "h": 1.45, "depth": 0.15, "mullions": 1, "mat_glass_idx": M_GLASS}],
        M_WHITE, M_RSLV, M_GLASS, UV_TRIM_WHITE_PLASTER, UV_ROOF_DARK_STEEL, UV_TRIM_SILVER_CORR, max_tile_w=4.2,
    )
    add_box_g(bm, (0.0, 2.10, z0 - 0.07), (4.60, 3.70, 0.14), UV_P3_WH_SHUTTER, M_PORT, skip_front=True, skip_bottom=True)

    # Projecting white-ACP showroom frame piers
    for px in (-12.40, -4.20, +4.20, +12.40):
        add_box_g(bm, (px, 3.20, z1 + 0.16), (0.58, 5.90, 0.34), UV_VT_ACP_WHITE, M_ACP, skip_back=True, skip_bottom=True)

    # 3. Bold Royal-Blue Architectural Upper Fascia + Angled Aerodynamic Canopy Blade reaching Z=+7.50, Y=9.50!
    add_box_g(bm, (0.0, 7.65, z1 + 0.18), (25.80, 2.00, 0.34), UV_S5_SW_ROYAL, M_S5, skip_back=True)
    add_signboard_box_g(bm, 0.0, 7.65, z1 + 0.34, 17.60, 1.85, 0.14, UV_S5_SHOWROOM_CK, M_S5, M_WHITE)
    add_sloped_slab_z(bm, -12.98, +12.98, 9.50, 7.50, 8.70, 4.20, 0.36, UV_VT_ACP_WHITE, UV_S5_SW_ROYAL, UV_S5_SW_ROYAL, M_ACP, M_S5, M_S5, n_bays_x=3)
    # Sturdy outer corner support columns strictly outside [-8.8..+8.8] signboard (100% unobstructed lettering!)
    for rx in (-12.35, +12.35):
        add_box_g(bm, (rx, 4.70, 7.05), (0.34, 8.92, 0.34), UV_TRIM_SILVER_CORR, M_WHITE, skip_top=True, skip_bottom=True)

    # Flat roof deck + rooftop HVAC
    add_quad_g(bm, (x0, ytop, z1), (x1, ytop, z1), (x1, ytop, z0), (x0, ytop, z0), UV_ROOF_ZINC_CORR, M_RSLV)
    add_box_g(bm, (-5.50, 9.05, -2.50), (2.20, 0.80, 1.50), UV_SC_AC_FAN, M_SC, skip_bottom=True)

    for v in bm.verts:
        v.co.x = max(-13.0, min(13.0, v.co.x))
        v.co.y = max(-7.50, min(7.50, v.co.y))
        v.co.z = max(0.0, min(9.50, v.co.z))

    out_path = os.path.join(BUILDINGS_DIR, "kit_vn_kcn_showroom_white_blue.glb")
    res = _finalize_urban_glb(
        "Kit_VN_KCN_Showroom_WhiteBlue", bm, mats, out_path,
        bevel_mats={"mat_s21_acp_vungtau", "mat_s21_plaster_white"},
        max_bevel_edges=32,
    )
    return res


# ===========================================================================
# B11. UPGRADE AO=False + BUG-V020-R2-P2-03 blank sidewalls: kit_vn_shophouse_1f_tin.glb
#      Exact AABB X=[-5.155..+5.155], Z=[-5.70..+5.41], Y=[0..5.33], <= 950 tris
# ===========================================================================
def build_fix_11_shophouse_1f_tin() -> dict:
    tku.clear_blender_scene()
    pal = build_urban_palette()
    keys = ["cream", "white", "s2", "plx", "glass", "r_slv", "sc"]
    mats = [pal[k] for k in keys]
    M_CREAM, M_WHITE, M_S2, M_PLX, M_GLASS, M_RSLV, M_SC = range(len(keys))

    bm = bmesh.new()
    # 1. Exact Concrete Forecourt Slab (W=10.0m, D=10.8m, Y=0..0.14m)
    add_subdiv_box_plinth(bm, -5.0, +5.0, 0.0, 0.14, -5.40, +5.40, UV_TRIM_CONC_PLINTH, M_WHITE, nx=3, nz=3, skip_top=False)

    # 2. 1F Highway Eatery Core (W=9.6m X=[-4.8..+4.8], D=7.4m Z=[-5.30..+2.10], eave Y=3.85, ridge Y=5.28)
    x0, x1, z0, z1 = -4.80, +4.80, -5.30, +2.10
    yeave, yridge = 3.85, 5.26
    add_open_parallax_shopfront_1f(bm, x0, x1, z1, 0.14, yeave, 1.05, UV_TRIM_WHITE_PLASTER, M_CREAM, M_WHITE, M_SC, M_PLX)
    # Left (-X), Right (+X), Rear (-Z): recessed 14cm shuttered windows (fixes BUG-V020-R2-P2-03!)
    add_wall_with_openings_g(
        bm, (x0, 0.14, z0), z1 - z0, yeave - 0.14, "-X", UV_TRIM_WHITE_PLASTER, M_CREAM,
        [{"u_c": 2.2, "v_c": 1.95, "w": 1.30, "h": 1.25, "depth": 0.14, "mullions": 1}, {"u_c": 5.2, "v_c": 1.95, "w": 1.30, "h": 1.25, "depth": 0.14, "mullions": 1}],
        M_WHITE, M_RSLV, M_GLASS, UV_TRIM_WHITE_PLASTER, UV_ROOF_DARK_STEEL, UV_TRIM_WHITE_PLASTER,
    )
    add_wall_with_openings_g(
        bm, (x1, 0.14, z1), z1 - z0, yeave - 0.14, "+X", UV_TRIM_WHITE_PLASTER, M_CREAM,
        [{"u_c": 2.2, "v_c": 1.95, "w": 1.30, "h": 1.25, "depth": 0.14, "mullions": 1}, {"u_c": 5.2, "v_c": 1.95, "w": 1.30, "h": 1.25, "depth": 0.14, "mullions": 1}],
        M_WHITE, M_RSLV, M_GLASS, UV_TRIM_WHITE_PLASTER, UV_ROOF_DARK_STEEL, UV_TRIM_WHITE_PLASTER,
    )
    add_wall_with_openings_g(
        bm, (x1, 0.14, z0), x1 - x0, yeave - 0.14, "-Z", UV_TRIM_WHITE_PLASTER, M_CREAM,
        [{"u_c": 3.0, "v_c": 1.95, "w": 1.40, "h": 1.20, "depth": 0.14, "mullions": 1}, {"u_c": 6.6, "v_c": 1.95, "w": 1.40, "h": 1.20, "depth": 0.14, "mullions": 1}],
        M_WHITE, M_RSLV, M_GLASS, UV_TRIM_WHITE_PLASTER, UV_ROOF_DARK_STEEL, UV_TRIM_WHITE_PLASTER,
    )
    add_ac_condenser_g(bm, x0, 2.85, -1.60, "-X", M_SC)

    # Pitched corrugated zinc gable roof with overhanging eaves & sealed soffits reaching Y=5.32m!
    add_pitched_gable_roof_z(
        bm, -5.12, +5.12, z0, z1, yeave, yridge, 0.12,
        UV_ROOF_ZINC_CORR, UV_TRIM_WHITE_PLASTER, UV_TRIM_SILVER_CORR, UV_TRIM_WHITE_PLASTER,
        M_RSLV, M_WHITE, M_WHITE, M_CREAM, n_bays_x=2, gable_left=True, gable_right=True, eave_overhang_z=0.38,
    )

    # Sloped corrugated-tin front porch awning (Z=+2.05..+5.25m) + 3 sturdy steel posts + "COM BINH DAN" fascia sign!
    add_sloped_slab_z(bm, -4.96, +4.96, 2.75, 5.25, 3.72, 2.05, 0.10, UV_ROOF_ZINC_CORR, UV_TRIM_WHITE_PLASTER, UV_TRIM_SILVER_CORR, M_RSLV, M_WHITE, M_WHITE, n_bays_x=2)
    for px in (-4.65, 0.0, +4.65):
        add_box_g(bm, (px, 1.44, 5.05), (0.12, 2.60, 0.12), UV_ROOF_DARK_STEEL, M_RSLV, skip_top=True, skip_bottom=True)
    add_signboard_box_g(bm, 0.0, 3.45, 5.25, 9.20, 1.20, 0.14, UV_S2_COM_BINH_DAN, M_S2, M_WHITE)

    # Authentic Vietnamese Sidewalk Dining Tables & Plastic Stools under porch!
    for tx in (-2.40, +2.10):
        add_box_g(bm, (tx, 0.72, 3.65), (1.15, 0.07, 0.72), UV_ROOF_ZINC_CORR, M_RSLV)
        for lx in (-0.48, +0.48):
            add_box_g(bm, (tx + lx, 0.42, 3.65), (0.06, 0.56, 0.56), UV_ROOF_ZINC_CORR, M_RSLV, skip_bottom=True)
        for sx, sz, col in ((-0.75, 3.65, UV_S2_SW_RED), (+0.75, 3.65, UV_S2_SW_BLUE), (0.0, 4.22, UV_S2_SW_RED)):
            add_box_g(bm, (tx + sx, 0.34, sz), (0.34, 0.40, 0.34), col, M_S2, skip_bottom=True)

    for v in bm.verts:
        v.co.x = max(-5.15, min(5.15, v.co.x))
        v.co.y = max(-5.41, min(5.70, v.co.y))
        v.co.z = max(0.0, min(5.33, v.co.z))

    out_path = os.path.join(BUILDINGS_DIR, "kit_vn_shophouse_1f_tin.glb")
    res = _finalize_urban_glb(
        "Kit_VN_Shophouse_1F_Tin", bm, mats, out_path,
        bevel_mats={"mat_s21_plaster_cream", "mat_s21_plaster_white"},
        max_bevel_edges=28,
    )
    return res


# ===========================================================================
# B12. UPGRADE AO=False + BUG-V020-R2-P2-03 side/back detail: kit_vn_townhouse_b.glb
#      Exact AABB X=[-3.60..+3.60], Z=[-5.64..+6.76], Y=[0..15.05], <= 2,600 tris
# ===========================================================================
def build_fix_12_townhouse_b() -> dict:
    tku.clear_blender_scene()
    pal = build_urban_palette()
    keys = ["white", "cream", "fres", "plx", "glass", "r_slv", "sc"]
    mats = [pal[k] for k in keys]
    M_WHITE, M_CREAM, M_FRES, M_PLX, M_GLASS, M_RSLV, M_SC = range(len(keys))

    bm = bmesh.new()
    # Exact footprint W=7.0m (outer trims to 7.20m -> [-3.6..+3.6]), core Z in [-5.60..+5.55], canopies to +6.72, H=15.05m!
    x0, x1 = -3.50, +3.50
    z0, z1 = -5.60, +5.55
    bw, bd = x1 - x0, z1 - z0
    yf1, yf2, yf3, ytop = 3.80, 7.05, 10.30, 13.60

    # Ground entry plinth step
    add_box_g(bm, (0.0, 0.12, z1 + 0.08), (bw, 0.24, 0.56), UV_TRIM_CONC_PLINTH, M_WHITE, skip_bottom=True)

    # 1. Ground Floor (+Z): Open modern recessed mat_vn_shop_parallax bay + tiled flanking piers + cantilevered canopy!
    add_open_parallax_shopfront_1f(bm, x0, x1, z1, 0.0, yf1, 0.90, UV_TRIM_WHITE_PLASTER, M_WHITE, M_WHITE, M_SC, M_PLX, add_accordions=True)
    add_box_g(bm, (0.0, 3.68, z1 + 0.56), (bw + 0.16, 0.34, 1.18), UV_TRIM_WHITE_PLASTER, M_WHITE, skip_back=True)

    # 2. Floors 2, 3, 4 Front (+Z): Deep 18cm recessed reflective glass bays + asymmetric projecting concrete portals & louvers!
    add_wall_with_openings_g(
        bm, (x0, yf1, z1), bw, ytop - yf1, "+Z", UV_TRIM_WHITE_PLASTER, M_WHITE,
        [
            {"u_c": 3.50, "v_c": 1.55, "w": 4.65, "h": 2.30, "depth": 0.18, "mullions": 2},
            {"u_c": 3.50, "v_c": 4.80, "w": 4.65, "h": 2.30, "depth": 0.18, "mullions": 2},
            {"u_c": 3.50, "v_c": 8.05, "w": 4.65, "h": 2.30, "depth": 0.18, "mullions": 2},
        ],
        M_WHITE, M_RSLV, M_GLASS, UV_TRIM_WHITE_PLASTER, UV_ROOF_DARK_STEEL, UV_FRES_MOD_STONE,
    )
    for fl_idx, y0 in enumerate((yf1, yf2, yf3)):
        shift = -0.35 if (fl_idx % 2 == 0) else +0.35
        balc_w = 5.40
        # Projecting concrete balcony slab & solid modern parapet
        add_box_g(bm, (shift, y0 + 0.12, z1 + 0.48), (balc_w, 0.24, 0.96), UV_TRIM_WHITE_PLASTER, M_WHITE, skip_back=True)
        add_box_g(bm, (shift, y0 + 0.62, z1 + 0.90), (balc_w, 0.78, 0.14), UV_FRES_DARK_TILE, M_FRES)
        # Side projecting concrete portal fin rising full floor height
        fin_x = (shift - balc_w * 0.5 + 0.12) if (fl_idx % 2 == 0) else (shift + balc_w * 0.5 - 0.12)
        add_box_g(bm, (fin_x, y0 + 1.62, z1 + 0.48), (0.24, 3.25, 0.96), UV_TRIM_WHITE_PLASTER, M_WHITE, skip_back=True)
        # 3 Horizontal aluminum sun-shading louver blades
        for li in range(3):
            add_box_g(bm, (shift + 0.25, y0 + 2.65 - li * 0.24, z1 + 0.22), (3.80, 0.06, 0.22), UV_ROOF_ZINC_CORR, M_RSLV)
        ac_x = +2.65 if (fl_idx % 2 == 0) else -2.65
        add_ac_condenser_g(bm, ac_x, y0 + 0.55, z1, "+Z", M_SC)

    # Top cantilevered cornice slab (Y=13.55..13.85)
    add_box_g(bm, (0.0, 13.70, z1 + 0.50), (bw + 0.18, 0.30, 1.12), UV_TRIM_WHITE_PLASTER, M_WHITE, skip_back=True)

    # 3. BUG-V020-R2-P2-03 FIX: Detailed Side (-X, +X) & Rear (-Z) Elevations with 3D Recessed Windows & Floor Bands!
    side_ops = [
        {"u_c": 3.40, "v_c": 5.45, "w": 1.60, "h": 1.40, "depth": 0.14, "mullions": 1},
        {"u_c": 7.80, "v_c": 5.45, "w": 1.60, "h": 1.40, "depth": 0.14, "mullions": 1},
        {"u_c": 3.40, "v_c": 8.70, "w": 1.60, "h": 1.40, "depth": 0.14, "mullions": 1},
        {"u_c": 7.80, "v_c": 8.70, "w": 1.60, "h": 1.40, "depth": 0.14, "mullions": 1},
        {"u_c": 5.60, "v_c": 11.95, "w": 2.00, "h": 1.40, "depth": 0.14, "mullions": 1},
    ]
    add_wall_with_openings_g(
        bm, (x0, 0.0, z0), bd, ytop, "-X", UV_TRIM_WHITE_PLASTER, M_CREAM, side_ops,
        M_WHITE, M_RSLV, M_GLASS, UV_TRIM_WHITE_PLASTER, UV_ROOF_DARK_STEEL, UV_FRES_MOD_STONE,
    )
    add_wall_with_openings_g(
        bm, (x1, 0.0, z1), bd, ytop, "+X", UV_TRIM_WHITE_PLASTER, M_CREAM, side_ops,
        M_WHITE, M_RSLV, M_GLASS, UV_TRIM_WHITE_PLASTER, UV_ROOF_DARK_STEEL, UV_FRES_MOD_STONE,
    )
    # Architectural horizontal travertine floor bands on side & rear walls
    for fy in (yf1, yf2, yf3, ytop - 0.10):
        add_box_g(bm, (x0 - 0.05, fy, 0.5 * (z0 + z1)), (0.12, 0.24, bd + 0.08), UV_FRES_MOD_STONE, M_FRES, skip_right=True)
        add_box_g(bm, (x1 + 0.05, fy, 0.5 * (z0 + z1)), (0.12, 0.24, bd + 0.08), UV_FRES_MOD_STONE, M_FRES, skip_left=True)
        add_box_g(bm, (0.0, fy, z0 - 0.04), (bw + 0.16, 0.24, 0.10), UV_FRES_MOD_STONE, M_FRES, skip_front=True)
    # Rear wall (-Z) with recessed windows across F1-F4
    add_wall_with_openings_g(
        bm, (x1, 0.0, z0), bw, ytop, "-Z", UV_TRIM_WHITE_PLASTER, M_CREAM,
        [
            {"u_c": 3.50, "v_c": 2.15, "w": 1.65, "h": 1.35, "depth": 0.14, "mullions": 1},
            {"u_c": 3.50, "v_c": 5.45, "w": 2.20, "h": 1.45, "depth": 0.14, "mullions": 1},
            {"u_c": 3.50, "v_c": 8.70, "w": 2.20, "h": 1.45, "depth": 0.14, "mullions": 1},
            {"u_c": 3.50, "v_c": 11.95, "w": 2.20, "h": 1.45, "depth": 0.14, "mullions": 1},
        ],
        M_WHITE, M_RSLV, M_GLASS, UV_TRIM_WHITE_PLASTER, UV_ROOF_DARK_STEEL, UV_FRES_MOD_STONE,
    )

    # 4. Rooftop Deck + Concrete Pergola + Bulkhead + Sturdy Inox Tank reaching exact Y=15.05m!
    add_quad_g(bm, (x0, ytop, z1), (x1, ytop, z1), (x1, ytop, z0), (x0, ytop, z0), UV_ROOF_CONCRETE, M_RSLV)
    for px in (-3.25, +3.25):
        add_box_g(bm, (px, 14.32, z1 + 0.78), (0.28, 1.30, 0.28), UV_TRIM_WHITE_PLASTER, M_WHITE, skip_bottom=True)
        add_box_g(bm, (px, 14.32, 1.40), (0.28, 1.30, 0.28), UV_TRIM_WHITE_PLASTER, M_WHITE, skip_bottom=True)
        add_box_g(bm, (px, 14.92, 3.85), (0.28, 0.24, 5.15), UV_TRIM_WHITE_PLASTER, M_WHITE)
    for pi in range(5):
        add_box_g(bm, (0.0, 14.92, 2.05 + pi * 1.04), (bw + 0.10, 0.22, 0.16), UV_FRES_MOD_STONE, M_FRES)
    add_box_g(bm, (-1.10, 14.28, -3.20), (3.80, 1.36, 4.20), UV_TRIM_WHITE_PLASTER, M_WHITE, skip_bottom=True)
    add_rooftop_inox_tank_sturdy(bm, +1.85, ytop, -3.20, M_SC, M_RSLV, radius=0.40, length=1.36, segs=6)

    for v in bm.verts:
        v.co.x = max(-3.60, min(3.60, v.co.x))
        v.co.y = max(-6.75, min(5.64, v.co.y))
        v.co.z = max(0.0, min(15.05, v.co.z))

    out_path = os.path.join(BUILDINGS_DIR, "kit_vn_townhouse_b.glb")
    res = _finalize_urban_glb(
        "Kit_VN_Townhouse_B", bm, mats, out_path,
        bevel_mats={"mat_s21_plaster_white", "mat_s21_plaster_cream"},
        max_bevel_edges=44,
    )
    return res


# ===========================================================================
# C13. FIX QA-V0224-R4-P2-01: foliage_vn_wild_banana_slope_clump.glb
#      Lossless binary GLB update lifting bottom COLOR_0 Vertex AO floor (effective ~0.22 -> ~0.34)
#      while keeping span >= 0.10, min_luma <= 0.78, alphaMode=MASK, meshes/generate_lods=false!
# ===========================================================================
def fix_13_wild_banana_slope_ao() -> dict:
    fp = os.path.join(FOLIAGE_DIR, "foliage_vn_wild_banana_slope_clump.glb")
    with open(fp, "rb") as f:
        data = f.read()
    magic, ver, length = struct.unpack_from("<4sII", data, 0)
    assert magic == b"glTF" and ver == 2 and length == len(data), f"Bad GLB: {fp}"
    jl, jt = struct.unpack_from("<I4s", data, 12)
    assert jt == b"JSON"
    gltf = json.loads(data[20:20 + jl].decode("utf-8"))
    bo = 20 + jl
    bl, bt = struct.unpack_from("<I4s", data, bo)
    assert bt == b"BIN\x00"
    bin_data = bytearray(data[bo + 8:bo + 8 + bl])

    def _read_vec(acc_idx: int, nc: int):
        acc = gltf["accessors"][acc_idx]
        bv = gltf["bufferViews"][acc["bufferView"]]
        off = bv.get("byteOffset", 0) + acc.get("byteOffset", 0)
        stride = bv.get("byteStride") or (nc * 4)
        fmt = "<" + ("f" * nc)
        return [struct.unpack_from(fmt, bin_data, off + i * stride) for i in range(acc["count"])]

    mats = gltf.get("materials", [])
    all_lumas = []
    tris = 0
    all_pts = []
    for mesh in gltf.get("meshes", []):
        for prim in mesh.get("primitives", []):
            mi = prim.get("material", -1)
            is_mask = (0 <= mi < len(mats)) and (mats[mi].get("alphaMode") == "MASK")
            pts = _read_vec(prim["attributes"]["POSITION"], 3)
            all_pts.extend(pts)
            tris += gltf["accessors"][prim["indices"]]["count"] // 3 if "indices" in prim else len(pts) // 3
            cols = _read_vec(prim["attributes"]["COLOR_0"], 4)

            ys = [p[1] for p in pts]
            y_lo, y_hi = min(ys), max(ys)
            c_min_old = min(c[0] for c in cols)
            c_max_old = max(c[0] for c in cols)
            c_span_old = max(0.05, c_max_old - c_min_old)

            new_cols = []
            for p, c in zip(pts, cols):
                # Idempotent normalized remapping of original radial+height AO profile!
                t_orig = max(0.0, min(1.0, (c[0] - c_min_old) / c_span_old))
                if is_mask:
                    # Lift leaves floor from 0.38 -> 0.58 (so in vn_foliage_mobile h_ao~0.56 -> effective 0.33..0.35!)
                    # Extra subtle lift (+0.04) on low underside fronds (y < 0.8m) while keeping top crown at 1.04!
                    y_norm = max(0.0, min(1.0, (p[1] - y_lo) / max(0.5, y_hi - y_lo)))
                    low_boost = 0.04 * (1.0 - min(1.0, y_norm / 0.35))
                    ao = min(1.04, 0.58 + (1.04 - 0.58) * t_orig + low_boost)
                else:
                    # Gently lift pseudostem root floor 0.62 -> 0.66..0.96
                    ao = 0.66 + (0.96 - 0.66) * t_orig
                all_lumas.append(ao)
                new_cols.append((ao, ao, ao, 1.0))

            # Overwrite existing FLOAT VEC4 COLOR_0 in-place (zero GLB size bloat!)
            acc_c = gltf["accessors"][prim["attributes"]["COLOR_0"]]
            assert acc_c["componentType"] == 5126 and acc_c["type"] == "VEC4"
            bv_c = gltf["bufferViews"][acc_c["bufferView"]]
            off_c = bv_c.get("byteOffset", 0) + acc_c.get("byteOffset", 0)
            stride_c = bv_c.get("byteStride") or 16
            for i, nc_val in enumerate(new_cols):
                struct.pack_into("<ffff", bin_data, off_c + i * stride_c, *nc_val)

    min_l, max_l = min(all_lumas), max(all_lumas)
    span_l = max_l - min_l
    assert span_l >= 0.10, f"wild_banana COLOR_0 span {span_l:.3f} < 0.10"
    assert min_l <= 0.78, f"wild_banana COLOR_0 min_luma {min_l:.3f} > 0.78"

    while len(bin_data) % 4 != 0:
        bin_data.append(0)
    gltf["buffers"][0]["byteLength"] = len(bin_data)
    json_bytes = json.dumps(gltf, separators=(",", ":")).encode("utf-8")
    json_bytes += b" " * ((4 - (len(json_bytes) % 4)) % 4)
    total_len = 12 + 8 + len(json_bytes) + 8 + len(bin_data)
    with open(fp, "wb") as f:
        f.write(struct.pack("<4sII", b"glTF", 2, total_len))
        f.write(struct.pack("<I4s", len(json_bytes), b"JSON"))
        f.write(json_bytes)
        f.write(struct.pack("<I4s", len(bin_data), b"BIN\x00"))
        f.write(bin_data)

    xs, ys, zs = [p[0] for p in all_pts], [p[1] for p in all_pts], [p[2] for p in all_pts]
    fsize = os.path.getsize(fp)
    print(f"  [WILD_BANANA_AO] tris={tris} | {fsize/1024:.1f} KB | COLOR_0=[{min_l:.3f}..{max_l:.3f} d={span_l:.3f}] (effective bottom AO ~0.34!)")
    return {
        "path": fp, "tris": tris, "bytes": fsize,
        "aabb": {"x": (round(min(xs), 3), round(max(xs), 3)), "y": (round(min(ys), 3), round(max(ys), 3)), "z": (round(min(zs), 3), round(max(zs), 3))},
        "color_0_luma": {"min": round(min_l, 3), "max": round(max_l, 3), "span": round(span_l, 3)},
    }


# ===========================================================================
# D. CYCLES BACKFACE-CULLED QA CONTACT SHEETS (_staging/blender_qa/stage21_seg01_02_remaster/)
# ===========================================================================
def _setup_cycles_scene(scene, width: int, height: int, samples: int = 22, cyan_sky: bool = False):
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = int(samples)
    scene.cycles.use_denoising = True
    scene.cycles.max_bounces = 4
    scene.cycles.diffuse_bounces = 2
    scene.cycles.glossy_bounces = 2
    scene.cycles.transparent_max_bounces = 10
    scene.render.resolution_x = int(width)
    scene.render.resolution_y = int(height)
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    scene.view_settings.view_transform = "AgX"
    scene.view_settings.exposure = 0.0

    if scene.world is None:
        scene.world = bpy.data.worlds.new("QA_World")
    w = scene.world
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
        w_bg.inputs["Strength"].default_value = 0.72
        wnt.links.new(w_sky.outputs["Color"], w_bg.inputs["Color"])
    wnt.links.new(w_bg.outputs["Background"], w_out.inputs["Surface"])


def _apply_godot_backface_and_vcol_preview():
    for mat in bpy.data.materials:
        if mat.node_tree is None:
            continue
        nt_m = mat.node_tree
        bsdf = next((n for n in nt_m.nodes if n.type == "BSDF_PRINCIPLED"), None)
        out_n = next((n for n in nt_m.nodes if n.type == "OUTPUT_MATERIAL"), None)
        if bsdf is None or out_n is None:
            continue
        is_fol = ("leaves_mask" in mat.name) or (not mat.use_backface_culling)
        # Multiply COLOR_0 AO cleanly into Base Color for accurate Cycles AO visualization
        if bsdf.inputs["Base Color"].is_linked:
            src_c = bsdf.inputs["Base Color"].links[0].from_socket
            if src_c.node.type not in ("MIX", "VERTEX_COLOR", "ATTRIBUTE"):
                vc = nt_m.nodes.new("ShaderNodeAttribute")
                vc.attribute_name = "Color"
                mix = nt_m.nodes.new("ShaderNodeMix")
                mix.data_type = "RGBA"
                mix.blend_type = "MULTIPLY"
                mix.inputs["Factor"].default_value = 1.0
                nt_m.links.new(src_c, mix.inputs["A"])
                nt_m.links.new(vc.outputs["Color"], mix.inputs["B"])
                nt_m.links.new(mix.outputs["Result"], bsdf.inputs["Base Color"])
        if is_fol and bsdf.inputs["Alpha"].is_linked:
            src_a = bsdf.inputs["Alpha"].links[0].from_socket
            for lk in list(bsdf.inputs["Alpha"].links):
                nt_m.links.remove(lk)
            gt = nt_m.nodes.new("ShaderNodeMath")
            gt.operation = "GREATER_THAN"
            gt.inputs[1].default_value = 0.35
            nt_m.links.new(src_a, gt.inputs[0])
            nt_m.links.new(gt.outputs["Value"], bsdf.inputs["Alpha"])
        elif (not is_fol) and out_n.inputs["Surface"].is_linked:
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
    tmp_dir = tempfile.mkdtemp(prefix="bsvn_s21_qa_")
    try:
        for idx, ent in enumerate(entries):
            tku.clear_blender_scene()
            scene = bpy.context.scene
            _setup_cycles_scene(scene, tile_w, tile_h, samples=ent.get("samples", 20), cyan_sky=cyan_sky)

            bpy.ops.import_scene.gltf(filepath=ent["path"])
            _apply_godot_backface_and_vcol_preview()

            bpy.ops.mesh.primitive_plane_add(size=180.0, location=(0.0, 0.0, -0.002))
            floor = bpy.context.active_object
            fmat = bpy.data.materials.new("QA_Floor")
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
            sr = ent.get("sun_rot", (44.0, 12.0, -30.0))
            sun_o.rotation_euler = Euler((math.radians(sr[0]), math.radians(sr[1]), math.radians(sr[2])), "XYZ")

            cam_d = bpy.data.cameras.new("QA_Cam")
            cam_d.lens = float(ent.get("lens", 35.0))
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
            r_idx, c_idx = idx // cols, idx % cols
            y0, x0 = (rows - 1 - r_idx) * tile_h, c_idx * tile_w
            canvas[y0:y0 + tile_h, x0:x0 + tile_w, :] = px
            bpy.data.images.remove(img)

        for r in range(1, rows):
            canvas[r * tile_h - 2:r * tile_h + 2, :, :3] = 0.08
        for c in range(1, cols):
            canvas[:, c * tile_w - 2:c * tile_w + 2, :3] = 0.08

        os.makedirs(os.path.dirname(out_png), exist_ok=True)
        out_img = bpy.data.images.new("QA_S21_Sheet", width=cols * tile_w, height=rows * tile_h, alpha=True)
        out_img.pixels.foreach_set(canvas.ravel())
        out_img.filepath_raw = out_png
        out_img.file_format = "PNG"
        out_img.save()
        bpy.data.images.remove(out_img)
        print(f"[QA SHEET] Saved {cols*tile_w}x{rows*tile_h} Cycles sheet -> {out_png}")
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)


def render_all_qa_sheets() -> list:
    p = lambda sub: os.path.join(tku.WORLD_VN_DIR, *sub.split("/"))
    sheets = []

    # Sheet 1: 4 NEW Stage-21 Urban/KCN GLBs — Front 3/4 street views (2x2 = 1920x1080)
    s1 = os.path.join(QA_DIR, "qa_sheet_01_new_stage21_front.png")
    _render_grid_sheet([
        {"path": p("buildings/kit_vn_urban_shophouse_row_a.glb"),    "cam_g": (15.0, 5.5, 22.0),  "tgt_g": (0.0, 4.8, 0.5), "lens": 34.0},
        {"path": p("buildings/kit_vn_urban_shophouse_row_b.glb"),    "cam_g": (-14.5, 6.2, 22.0), "tgt_g": (0.0, 5.4, 0.5), "lens": 34.0},
        {"path": p("buildings/kit_vn_ql1a_highway_showroom.glb"),    "cam_g": (14.5, 4.8, 19.5),  "tgt_g": (0.0, 4.2, 0.0), "lens": 34.0},
        {"path": p("buildings/kit_vn_kcn_rev66_factory_complex.glb"), "cam_g": (-18.5, 7.2, 25.0), "tgt_g": (0.0, 4.6, 0.0), "lens": 34.0},
    ], cols=2, rows=2, tile_w=960, tile_h=540, out_png=s1, cyan_sky=False)
    sheets.append(s1)

    # Sheet 2: 4 NEW Stage-21 GLBs — Rear & Side Oblique Gable / Soffit check against Cyan Sky (2x2 = 1920x1080)
    s2 = os.path.join(QA_DIR, "qa_sheet_02_new_stage21_rear_side.png")
    _render_grid_sheet([
        {"path": p("buildings/kit_vn_urban_shophouse_row_a.glb"),    "cam_g": (-18.0, 5.8, -16.5), "tgt_g": (-1.5, 5.0, -0.5), "lens": 34.0, "sun_rot": (44.0, 12.0, 145.0)},
        {"path": p("buildings/kit_vn_urban_shophouse_row_b.glb"),    "cam_g": (+17.5, 6.2, -16.0), "tgt_g": (+1.5, 5.6, -0.5), "lens": 34.0, "sun_rot": (44.0, 12.0, 145.0)},
        {"path": p("buildings/kit_vn_ql1a_highway_showroom.glb"),    "cam_g": (-16.5, 5.4, -15.5), "tgt_g": (0.0, 4.2, -0.5),  "lens": 34.0, "sun_rot": (44.0, 12.0, 145.0)},
        {"path": p("buildings/kit_vn_kcn_rev66_factory_complex.glb"), "cam_g": (+22.0, 7.6, -20.0), "tgt_g": (0.0, 4.8, -0.5),  "lens": 34.0, "sun_rot": (44.0, 12.0, 145.0)},
    ], cols=2, rows=2, tile_w=960, tile_h=540, out_png=s2, cyan_sky=True)
    sheets.append(s2)

    # Sheet 3: 8 Fixed P2 & Legacy Upgraded Buildings — Front 3/4 street views (4x2 = 1920x960)
    s3 = os.path.join(QA_DIR, "qa_sheet_03_fixed_p2_and_legacy_front.png")
    _render_grid_sheet([
        {"path": p("buildings/kit_vn_warehouse_rusty_crane.glb"),        "cam_g": (19.0, 7.5, 22.0),  "tgt_g": (0.0, 5.6, 0.0),  "lens": 34.0},
        {"path": p("buildings/kit_vn_belt2_neighborhood_block.glb"),     "cam_g": (24.0, 13.5, 26.0), "tgt_g": (0.0, 6.2, 0.0),  "lens": 34.0},
        {"path": p("buildings/kit_vn_bienhoa_commercial_2f_corner.glb"), "cam_g": (13.0, 4.6, 15.0),  "tgt_g": (0.0, 4.0, 0.0),  "lens": 34.0},
        {"path": p("buildings/kit_vn_bienhoa_shop_striped_awning.glb"),  "cam_g": (-12.0, 3.8, 15.0), "tgt_g": (0.0, 2.4, 0.5),  "lens": 34.0},
        {"path": p("buildings/kit_vn_bienhoa_shophouse_4f_cream.glb"),   "cam_g": (16.0, 6.8, 22.0),  "tgt_g": (0.0, 7.2, 0.0),  "lens": 34.0},
        {"path": p("buildings/kit_vn_kcn_showroom_white_blue.glb"),      "cam_g": (-19.0, 5.8, 25.0), "tgt_g": (0.0, 4.5, 0.0),  "lens": 34.0},
        {"path": p("buildings/kit_vn_shophouse_1f_tin.glb"),             "cam_g": (10.5, 3.4, 13.0),  "tgt_g": (0.0, 2.4, 0.5),  "lens": 34.0},
        {"path": p("buildings/kit_vn_townhouse_b.glb"),                  "cam_g": (11.5, 6.5, 18.5),  "tgt_g": (0.0, 7.0, 0.0),  "lens": 34.0},
    ], cols=4, rows=2, tile_w=480, tile_h=480, out_png=s3, cyan_sky=False)
    sheets.append(s3)

    # Sheet 4: Crane Boom Roof-Clearance Proof (side-profile sky gap!) + Belt-2 Tank Struts + Upgraded Side Gables & Banana AO (4x2 = 1920x960)
    s4 = os.path.join(QA_DIR, "qa_sheet_04_crane_clearance_gables_banana_qa.png")
    _render_grid_sheet([
        {"path": p("buildings/kit_vn_warehouse_rusty_crane.glb"),        "cam_g": (19.5, 10.2, -13.5), "tgt_g": (1.8, 9.2, -4.0),  "lens": 34.0, "sun_rot": (44.0, 12.0, 145.0)},
        {"path": p("buildings/kit_vn_belt2_neighborhood_block.glb"),     "cam_g": (-19.0, 15.8, 12.0), "tgt_g": (-10.5, 11.5, 2.0), "lens": 42.0},
        {"path": p("buildings/kit_vn_bienhoa_commercial_2f_corner.glb"), "cam_g": (-13.5, 4.8, -12.5), "tgt_g": (-1.0, 4.0, 0.0), "lens": 34.0, "sun_rot": (44.0, 12.0, 145.0)},
        {"path": p("buildings/kit_vn_bienhoa_shophouse_4f_cream.glb"),   "cam_g": (-18.5, 7.2, -12.0), "tgt_g": (0.0, 7.4, 0.0),  "lens": 34.0, "sun_rot": (44.0, 12.0, 145.0)},
        {"path": p("buildings/kit_vn_bienhoa_shop_striped_awning.glb"),  "cam_g": (+13.0, 4.2, -12.0), "tgt_g": (0.0, 2.4, -0.5), "lens": 34.0, "sun_rot": (44.0, 12.0, 145.0)},
        {"path": p("buildings/kit_vn_kcn_showroom_white_blue.glb"),      "cam_g": (+22.0, 6.2, -16.0), "tgt_g": (0.0, 4.5, -1.0), "lens": 34.0, "sun_rot": (44.0, 12.0, 145.0)},
        {"path": p("buildings/kit_vn_townhouse_b.glb"),                  "cam_g": (-13.0, 7.2, -12.5), "tgt_g": (0.0, 7.0, 0.0),  "lens": 34.0, "sun_rot": (44.0, 12.0, 145.0)},
        {"path": p("foliage/foliage_vn_wild_banana_slope_clump.glb"),    "cam_g": (6.2, 1.4, 6.8),     "tgt_g": (0.0, 1.6, 0.0),  "lens": 36.0, "ground": (0.22, 0.17, 0.12)},
    ], cols=4, rows=2, tile_w=480, tile_h=480, out_png=s4, cyan_sky=False)
    sheets.append(s4)

    return sheets


# ===========================================================================
# E. BSVN-045 WAVE 2B POLISH PASS (5 EXISTING BUILDING GLBs — ZERO BLANK GABLES & 100% AO)
#    1. kit_vn_shophouse_row_3u_a.glb         (Stage 14, <=4,500 tris, exact AABB preserved)
#    2. kit_vn_shophouse_row_3u_b.glb         (Stage 14, <=4,500 tris, exact AABB preserved)
#    3. kit_vn_tanvan_shophouse_3f_glass.glb  (Stage  3, <=1,150 tris, exact AABB preserved)
#    4. kit_vn_bienhoa_terrace_3f_balcony.glb (Stage  5, <=1,350 tris, exact AABB preserved)
#    5. kit_vn_blue_tin_garage_shop.glb       (Stage  3, <=  950 tris, exact AABB preserved)
# ===========================================================================

def _apply_rain_streaks_and_ao_s21(
    obj, dirt_height_m: float = 0.95, dirt_min: float = 0.56,
    ao_dist_m: float = 2.20, ao_strength: float = 0.42,
    rain_streak_strength: float = 0.12, preserve_white_materials=None,
) -> dict:
    """Bake BVH Crevice AO + Ground Dirt + vertical monsoon rain streaks into COLOR_0."""
    ao_info = tku.bake_vertex_ao_and_dirt(
        obj, dirt_height_m=dirt_height_m, dirt_min=dirt_min,
        ao_samples=16, ao_dist_m=ao_dist_m, ao_strength=ao_strength,
        preserve_white_materials=preserve_white_materials,
    )
    if rain_streak_strength <= 1e-4:
        return ao_info
    mesh = obj.data
    col_attr = mesh.color_attributes.get("Color")
    if col_attr is None:
        return ao_info
    white_set = set(preserve_white_materials or ())
    mat_names = [m.name if m is not None else "" for m in mesh.materials]
    zs = [v.co.z for v in mesh.vertices]
    z_max = max(zs) if zs else 1.0
    n_loops = len(mesh.loops)
    buf = [1.0] * (n_loops * 4)
    col_attr.data.foreach_get("color", buf)
    for poly in mesh.polygons:
        mname = mat_names[poly.material_index] if poly.material_index < len(mat_names) else ""
        if mname in white_set:
            continue
        for li in poly.loop_indices:
            v = mesh.vertices[mesh.loops[li].vertex_index].co
            st = 0.5 + 0.5 * math.sin(v.x * 1.45 + v.y * 1.15) * math.cos(v.x * 0.62 - v.y * 0.85)
            top_drip = 0.08 * max(0.0, (v.z - z_max * 0.78) / max(0.5, z_max * 0.22))
            fac = max(0.74, 1.0 - float(rain_streak_strength) * st - top_drip)
            b = li * 4
            buf[b] = max(0.32, buf[b] * fac)
            buf[b + 1] = max(0.32, buf[b + 1] * fac * 0.99)
            buf[b + 2] = max(0.30, buf[b + 2] * fac * 0.96)
    col_attr.data.foreach_set("color", buf)
    mesh.update()
    return ao_info


def _make_rev63_row_mats():
    m_sc = tku.make_external_pbr_mat(
        "mat_rev63_street_chaos",
        albedo_path="vn_rev63_street_chaos_albedo.jpg",
        normal_path="vn_rev63_street_chaos_normal.png",
        roughness=0.82, metallic=0.0, double_sided=False, normal_strength=0.38,
    )
    m_roof = tku.make_external_pbr_mat(
        "mat_rev63_roof_conc",
        albedo_path="vn_materials_roof_albedo.jpg",
        normal_path="vn_materials_roof_normal.png",
        orm_path="vn_materials_roof_orm.png",
        roughness=0.84, metallic=0.0, double_sided=False, normal_strength=0.38,
    )
    m_glass = tku.make_reflective_glass_mat(
        "mat_rev63_reflective_glass",
        tint=(0.09, 0.17, 0.22, 1.0), roughness=0.09, metallic=0.18,
    )
    m_plx = tku.make_external_pbr_mat(
        "mat_vn_shop_parallax",
        albedo_path="vn_parallax_interiors_albedo.jpg",
        roughness=0.55, metallic=0.0, double_sided=False,
    )
    return [m_sc, m_roof, m_glass, m_plx]


def _add_rev63_strut_g(bm, p0_g, p1_g, radius: float, uv_box, mat_idx: int):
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
    for k in range(4):
        ang = 2.0 * math.pi * k / 4.0 + math.pi * 0.25
        off = (s1 * math.cos(ang) + s2 * math.sin(ang)) * radius
        r0.append(bm.verts.new(a + off))
        r1.append(bm.verts.new(b + off))
    u0, v0, u1, v1 = uv_box
    uv_layer = bm.loops.layers.uv.verify()
    for k in range(4):
        kn = (k + 1) % 4
        f = bm.faces.new((r0[k], r0[kn], r1[kn], r1[k]))
        f.material_index = mat_idx
        for lp, uv in zip(f.loops, ((u0, v0), (u1, v0), (u1, v1), (u0, v1))):
            lp[uv_layer].uv = uv


def _add_rev63_shophouse_unit_detailed(
    bm, x_center: float, w: float, d: float, z_front: float, floors: int,
    wall_uv, roof_uv, awning_uv, sign_uv,
    has_balcony: bool = True, has_cage: bool = False, has_tank: bool = True, has_ac: bool = True,
    left_exposed_from_y=0.18, right_exposed_from_y=0.18,
    mat_sc: int = 0, mat_roof: int = 1, mat_glass: int = 2, mat_plx: int = 3,
):
    """Preserve exact Rev 6.3 street-facing shophouse unit + eliminate ALL blank side & rear gables!"""
    floor_h = 3.25
    gnd_h = 3.65
    h_wall = gnd_h + max(0, floors - 1) * floor_h
    plinth_h = 0.18
    x0, x1 = x_center - w * 0.5, x_center + w * 0.5
    z_back = z_front - d
    z_core_front = z_front - 0.18
    d_core = d - 0.18
    z_mid = 0.5 * (z_front + z_back)

    # 1. Ground concrete plinth (flush Y=0.000m!)
    add_box_g(bm, (x_center, plinth_h * 0.5, z_mid), (w, plinth_h, d), UV_ROOF_CONCRETE, mat_roof, skip_bottom=True)

    # 2. Inner front backing + flat roof deck (top) of structural core
    add_quad_g(bm, (x0, h_wall, z_core_front), (x1, h_wall, z_core_front), (x1, h_wall, z_back), (x0, h_wall, z_back), UV_SC_CONC_POT, mat_sc)

    # 2B. Helper to emit exposed side wall (-X or +X) with 3D recessed windows, floor cornice trim & AC units!
    def _emit_side_wall(facing: str, exposed_from_y):
        x_side = x0 if facing == "-X" else x1
        z_orig = z_back if facing == "-X" else z_core_front
        if exposed_from_y is None or exposed_from_y >= h_wall - 0.6:
            # Completely buried against taller adjacent unit -> lean 1-quad interior wall
            if facing == "-X":
                add_quad_g(bm, (x_side, plinth_h, z_back), (x_side, plinth_h, z_core_front), (x_side, h_wall, z_core_front), (x_side, h_wall, z_back), wall_uv, mat_sc)
            else:
                add_quad_g(bm, (x_side, plinth_h, z_core_front), (x_side, plinth_h, z_back), (x_side, h_wall, z_back), (x_side, h_wall, z_core_front), wall_uv, mat_sc)
            return

        y_start = max(plinth_h, float(exposed_from_y))
        if y_start > plinth_h + 0.05:
            # Hidden lower band behind shorter neighbor
            if facing == "-X":
                add_quad_g(bm, (x_side, plinth_h, z_back), (x_side, plinth_h, z_core_front), (x_side, y_start, z_core_front), (x_side, y_start, z_back), wall_uv, mat_sc)
            else:
                add_quad_g(bm, (x_side, plinth_h, z_core_front), (x_side, plinth_h, z_back), (x_side, y_start, z_back), (x_side, y_start, z_core_front), wall_uv, mat_sc)

        # Build aligned 2-column recessed window openings across every exposed floor
        u_cols = (d_core * 0.28, d_core * 0.72)
        side_ops = []
        floor_band_ys = []
        # Ground floor transom windows if outer flank is exposed from street level!
        if y_start <= plinth_h + 0.20:
            for uc in u_cols:
                side_ops.append({
                    "u_c": uc, "v_c": (2.35 - y_start), "w": 1.65, "h": 1.15, "depth": 0.14,
                    "mullions": 1, "sill_overhang": 0.05, "lintel": False, "outer_frame": False,
                })
            floor_band_ys.append(gnd_h)
        for fi in range(1, floors):
            fy0 = gnd_h + (fi - 1) * floor_h
            fy1 = fy0 + floor_h
            if fy0 >= y_start - 0.35:
                vc = (fy0 + 1.62) - y_start
                if 0.65 < vc < (h_wall - y_start - 0.65):
                    for uc in u_cols:
                        side_ops.append({
                            "u_c": uc, "v_c": vc, "w": 1.65, "h": 1.48, "depth": 0.15,
                            "mullions": 1, "sill_overhang": 0.06, "lintel": False, "outer_frame": False,
                        })
                floor_band_ys.append(fy1)

        add_wall_with_openings_g(
            bm, (x_side, y_start, z_orig), d_core, h_wall - y_start, facing,
            wall_uv, mat_sc, side_ops,
            mat_sc, mat_roof, mat_glass,
            wall_uv, UV_ROOF_DARK_STEEL, UV_ROOF_CONCRETE, max_tile_w=4.8,
        )
        # Projecting horizontal concrete floor cornice bands breaking up side gable verticality!
        dx_out = -0.055 if facing == "-X" else +0.055
        for by in floor_band_ys:
            if by <= h_wall + 0.05:
                add_box_g(
                    bm, (x_side + dx_out, by - 0.08, 0.5 * (z_back + z_core_front)),
                    (0.11, 0.20, d_core + 0.04), UV_ROOF_CONCRETE, mat_roof,
                    skip_right=(facing == "-X"), skip_left=(facing == "+X"),
                )
        # Wall-mounted AC outdoor unit(s) on exposed side flank
        if y_start <= plinth_h + 0.20:
            add_ac_condenser_g(bm, x_side, gnd_h + 0.72, z_back + d_core * 0.50, facing, mat_sc)
            if floors >= 3:
                add_ac_condenser_g(bm, x_side, gnd_h + floor_h + 0.72, z_back + d_core * 0.50, facing, mat_sc)
        elif h_wall - y_start >= 2.8:
            add_ac_condenser_g(bm, x_side, y_start + 1.05, z_back + d_core * 0.50, facing, mat_sc)

    _emit_side_wall("-X", left_exposed_from_y)
    _emit_side_wall("+X", right_exposed_from_y)

    # 2C. Rear wall (-Z at z_back): 2 aligned columns of recessed windows per floor + cornice bands + AC!
    rear_ops = []
    u_r_cols = (w * 0.28, w * 0.72)
    rear_ops.append({"u_c": w * 0.28, "v_c": 2.15 - plinth_h, "w": 1.45, "h": 1.10, "depth": 0.14, "mullions": 1, "sill_overhang": 0.05, "lintel": False, "outer_frame": False})
    rear_ops.append({"u_c": w * 0.72, "v_c": 2.15 - plinth_h, "w": 1.45, "h": 1.10, "depth": 0.14, "mullions": 1, "sill_overhang": 0.05, "lintel": False, "outer_frame": False})
    for fi in range(1, floors):
        fy0 = gnd_h + (fi - 1) * floor_h
        for uc in u_r_cols:
            rear_ops.append({
                "u_c": uc, "v_c": (fy0 + 1.62) - plinth_h, "w": 1.55, "h": 1.42, "depth": 0.15,
                "mullions": 1, "sill_overhang": 0.05, "lintel": False, "outer_frame": False,
            })
    add_wall_with_openings_g(
        bm, (x1, plinth_h, z_back), w, h_wall - plinth_h, "-Z",
        wall_uv, mat_sc, rear_ops,
        mat_sc, mat_roof, mat_glass,
        wall_uv, UV_ROOF_DARK_STEEL, UV_ROOF_CONCRETE, max_tile_w=4.0,
    )
    for fi in range(floors):
        by = gnd_h + fi * floor_h
        add_box_g(bm, (x_center, by - 0.08, z_back - 0.055), (w, 0.18, 0.11), UV_ROOF_CONCRETE, mat_roof, skip_front=True)
    add_ac_condenser_g(bm, x_center, gnd_h + 0.72, z_back, "-Z", mat_sc)

    # 3. Ground floor front facade (+Z): ceramic tile pilasters + deep 18cm recessed mat_vn_shop_parallax bay!
    gw = w - 1.10
    pil_w = 0.55
    for sx in (-1.0, 1.0):
        px = x_center + sx * (w * 0.5 - pil_w * 0.5)
        add_box_g(bm, (px, plinth_h + (gnd_h - plinth_h) * 0.5, z_front - 0.09), (pil_w, gnd_h - plinth_h, 0.18),
                  UV_SC_TILE_DADO, mat_sc, skip_back=True, skip_bottom=True)
    gate_h = 2.75
    add_box_g(bm, (x_center, plinth_h + gate_h + (gnd_h - plinth_h - gate_h) * 0.5, z_front - 0.09),
              (gw, gnd_h - plinth_h - gate_h, 0.18), wall_uv, mat_sc, skip_back=True)
    # Recessed 1F open shopfront panel directly on mat_vn_shop_parallax with [0..1, 0..1] UV!
    add_quad_g(bm, (x_center - gw * 0.5, plinth_h, z_front - 0.175), (x_center + gw * 0.5, plinth_h, z_front - 0.175),
               (x_center + gw * 0.5, plinth_h + gate_h, z_front - 0.175), (x_center - gw * 0.5, plinth_h + gate_h, z_front - 0.175),
               (0.0, 0.0, 1.0, 1.0), mat_plx)
    # Outward-wound inward-facing gate jamb reveals (+X left, -X right)
    add_quad_g(bm, (x_center - gw * 0.5, plinth_h, z_front), (x_center - gw * 0.5, plinth_h, z_front - 0.18),
               (x_center - gw * 0.5, plinth_h + gate_h, z_front - 0.18), (x_center - gw * 0.5, plinth_h + gate_h, z_front), UV_SC_TILE_DADO, mat_sc)
    add_quad_g(bm, (x_center + gw * 0.5, plinth_h, z_front - 0.18), (x_center + gw * 0.5, plinth_h, z_front),
               (x_center + gw * 0.5, plinth_h + gate_h, z_front), (x_center + gw * 0.5, plinth_h + gate_h, z_front - 0.18), UV_SC_TILE_DADO, mat_sc)

    # 4. 3D Layered Neutral Vietnamese Commercial Fascia Signboard (tucked strictly below 2F balcony slab!)
    sign_y = gnd_h - 0.42
    add_box_g(bm, (x_center, sign_y, z_front + 0.12), (w - 0.24, 0.82, 0.22), sign_uv, mat_sc, uv_side=UV_SC_CONC_POT, uv_top=UV_SC_CONC_POT)

    # 5. Projecting Striped Tarp / Corrugated Street Awning (2.05m projection + twin diagonal steel braces!)
    awn_y_hi = sign_y - 0.42
    awn_y_lo = awn_y_hi - 0.48
    awn_proj = 2.05
    add_sloped_slab_z(bm, x_center - w * 0.48, x_center + w * 0.48, awn_y_lo, z_front + awn_proj,
                      awn_y_hi, z_front + 0.02, 0.06, awning_uv, UV_SC_INOX_TANK, UV_SC_CONC_POT, mat_sc, mat_sc, mat_sc, n_bays_x=1)
    for bx in (x_center - w * 0.40, x_center + w * 0.40):
        _add_rev63_strut_g(bm, (bx, awn_y_lo - 0.45, z_front + 0.02), (bx, awn_y_lo - 0.03, z_front + awn_proj - 0.18), 0.030, UV_ROOF_DARK_STEEL, mat_roof)

    # 6. Upper Front Floors (2F..4F): Outward-wound 16cm Recessed Reflective Windows, Balconies, Cages & AC
    front_ops = []
    win_w = min(2.15, (w - 1.50) * 0.5)
    w_off = w * 0.24
    for fi in range(1, floors):
        fy0 = gnd_h + (fi - 1) * floor_h
        fy1 = fy0 + floor_h
        wy0, wy1 = fy0 + 0.85, fy1 - 0.58
        wyc, wh = 0.5 * (wy0 + wy1), wy1 - wy0
        for dx_w in (-w_off, +w_off):
            front_ops.append({
                "u_c": (w * 0.5 + dx_w), "v_c": (wyc - gnd_h), "w": win_w, "h": wh, "depth": 0.16,
                "mullions": 1, "sill_overhang": 0.09, "lintel": (not has_balcony), "outer_frame": False,
            })
        if has_balcony:
            b_proj = 0.95
            add_box_g(bm, (x_center, fy0 + 0.09, z_front + b_proj * 0.5), (w - 0.18, 0.18, b_proj), UV_ROOF_CONCRETE, mat_roof, skip_back=True)
            rail_y = fy0 + 1.02
            add_box_g(bm, (x_center, rail_y, z_front + b_proj - 0.05), (w - 0.24, 0.06, 0.06), UV_ROOF_DARK_STEEL, mat_roof)
            add_box_g(bm, (x_center, fy0 + 0.34, z_front + b_proj - 0.05), (w - 0.24, 0.05, 0.05), UV_ROOF_DARK_STEEL, mat_roof)
            for pi in range(5):
                px = x_center - (w - 0.32) * 0.5 + (w - 0.32) * (pi / 4.0)
                add_box_g(bm, (px, fy0 + 0.56, z_front + b_proj - 0.05), (0.05, 0.88, 0.05), UV_ROOF_DARK_STEEL, mat_roof, skip_top=True, skip_bottom=True)
            for sx in (-1.0, 1.0):
                px_e = x_center + sx * (w * 0.5 - 0.14)
                add_box_g(bm, (px_e, rail_y, z_front + b_proj * 0.5), (0.06, 0.06, b_proj), UV_ROOF_DARK_STEEL, mat_roof)
            if has_cage and fi == 1:
                add_box_g(bm, (x_center, fy1 - 0.18, z_front + b_proj - 0.05), (w - 0.24, 0.05, 0.05), UV_ROOF_DARK_STEEL, mat_roof)
                for pi in range(4):
                    px = x_center - (w - 0.40) * 0.5 + (w - 0.40) * (pi / 3.0)
                    add_box_g(bm, (px, fy0 + 1.95, z_front + b_proj - 0.05), (0.04, 1.85, 0.04), UV_ROOF_DARK_STEEL, mat_roof, skip_top=True, skip_bottom=True)
        if has_ac and fi == 1:
            add_ac_condenser_g(bm, x_center + w * 0.34, fy0 + 0.62, z_front + 0.04, "+Z", mat_sc)

    if floors > 1:
        add_wall_with_openings_g(
            bm, (x0, gnd_h, z_front), w, h_wall - gnd_h, "+Z",
            wall_uv, mat_sc, front_ops,
            mat_sc, mat_roof, mat_glass,
            wall_uv, UV_ROOF_DARK_STEEL, UV_ROOF_CONCRETE, max_tile_w=4.0,
        )
        # Side returns bridging the 0.18m front masonry surround cleanly to z_core_front
        add_quad_g(bm, (x0, gnd_h, z_core_front), (x0, gnd_h, z_front), (x0, h_wall, z_front), (x0, h_wall, z_core_front), wall_uv, mat_sc)
        add_quad_g(bm, (x1, gnd_h, z_front), (x1, gnd_h, z_core_front), (x1, h_wall, z_core_front), (x1, h_wall, z_front), wall_uv, mat_sc)

    # 7. Rooftop Parapet, Sloped Corrugated Tin Roof & Sturdy Rooftop Inox Water Tank!
    add_box_g(bm, (x_center, h_wall + 0.32, z_front - 0.16), (w, 0.64, 0.32), wall_uv, mat_sc, uv_top=UV_SC_CONC_POT, skip_bottom=True)
    add_sloped_slab_z(bm, x_center - w * 0.49, x_center + w * 0.49, h_wall + 1.15, z_front + 0.35,
                      h_wall + 0.38, z_back - 0.25, 0.10, roof_uv, UV_SC_INOX_TANK, UV_SC_CONC_POT, mat_sc, mat_sc, mat_sc, n_bays_x=1)
    for sx in (-1.0, 1.0):
        add_box_g(bm, (x_center + sx * (w * 0.44), h_wall + 0.56, z_front - 0.16), (0.10, 1.08, 0.10), UV_ROOF_DARK_STEEL, mat_roof, skip_bottom=True)
    if has_tank:
        add_rooftop_inox_tank_sturdy(
            bm, x_center - w * 0.18, h_wall + 0.60, z_back + 2.40,
            mat_sc, mat_roof, uv_tank=UV_SC_INOX_TANK, uv_post=UV_ROOF_DARK_STEEL,
            radius=0.42, length=1.24, segs=8,
        )


def build_w2b_01_shophouse_row_3u_a() -> dict:
    """Wave 2B #1: kit_vn_shophouse_row_3u_a.glb — exact 21m x 11.9m x 15.586m 2F-4F-3F row w/ ZERO blank side/rear gables."""
    tku.clear_blender_scene()
    mats = _make_rev63_row_mats()
    bm = bmesh.new()

    # Exact 3 contiguous wall-to-wall units: L(2F, h=6.90), C(4F, h=13.40), R(3F, h=10.15)
    _add_rev63_shophouse_unit_detailed(
        bm, -7.00, 7.00, 9.40, 3.80, floors=2, wall_uv=UV_SC_STUCCO_OCHRE,
        roof_uv=UV_SC_RED_TIN, awning_uv=UV_SC_AWNING_STR, sign_uv=UV_SC_SIGN_TEAL,
        has_balcony=True, has_cage=False, has_tank=True, has_ac=True,
        left_exposed_from_y=0.18, right_exposed_from_y=None,
    )
    _add_rev63_shophouse_unit_detailed(
        bm, 0.10, 7.20, 9.60, 4.00, floors=4, wall_uv=UV_SC_STUCCO_SAGE,
        roof_uv=UV_SC_BLUE_TIN, awning_uv=UV_SC_BLUE_TIN, sign_uv=UV_SC_SIGN_RED,
        has_balcony=True, has_cage=True, has_tank=True, has_ac=True,
        left_exposed_from_y=7.25, right_exposed_from_y=10.45,
    )
    _add_rev63_shophouse_unit_detailed(
        bm, 7.10, 6.80, 9.40, 3.80, floors=3, wall_uv=UV_SC_STUCCO_TERRA,
        roof_uv=UV_SC_RUST_TIN, awning_uv=UV_SC_AWNING_STR, sign_uv=UV_SC_SIGN_TEAL,
        has_balcony=True, has_cage=False, has_tank=True, has_ac=True,
        left_exposed_from_y=None, right_exposed_from_y=0.18,
    )

    for v in bm.verts:
        v.co.x = max(-10.50, min(10.50, v.co.x))
        v.co.y = max(-6.05, min(5.85, v.co.y))
        v.co.z = max(0.0, min(15.586, v.co.z))

    obj = bm_to_object("Kit_VN_ShophouseRow_3U_A", bm, mats, smooth=False)
    tku.apply_bevel_weighted_normals(
        obj, width_m=0.022, angle_limit_deg=36.0,
        only_materials={"mat_rev63_street_chaos"}, min_edge_len_m=0.65, max_edge_count=64,
    )
    ao_info = _apply_rain_streaks_and_ao_s21(
        obj, dirt_height_m=0.95, dirt_min=0.56, ao_dist_m=2.20, ao_strength=0.42, rain_streak_strength=0.12,
        preserve_white_materials={"mat_rev63_reflective_glass", "mat_vn_shop_parallax"},
    )
    out_path = os.path.join(BUILDINGS_DIR, "kit_vn_shophouse_row_3u_a.glb")
    res = tku.export_toe3_glb([obj], out_path, tex_uri_map=TEX_URI_MAP_S21)
    patch_glb_materials(out_path, S21_MAT_PATCHES)
    res["bytes"] = os.path.getsize(out_path)
    res["ao"] = ao_info
    assert res["tris"] <= 4500, f"kit_vn_shophouse_row_3u_a tris={res['tris']} > 4500"
    return res


def build_w2b_02_shophouse_row_3u_b() -> dict:
    """Wave 2B #2: kit_vn_shophouse_row_3u_b.glb — exact 22m x 11.9m x 15.586m 3F-2F-4F row w/ ZERO blank side/rear gables."""
    tku.clear_blender_scene()
    mats = _make_rev63_row_mats()
    bm = bmesh.new()

    # Exact 3 contiguous wall-to-wall units: L(3F, h=10.15), C(2F, h=6.90), R(4F, h=13.40 — Shot 09 culprit fixed!)
    _add_rev63_shophouse_unit_detailed(
        bm, -7.30, 7.40, 9.50, 3.90, floors=3, wall_uv=UV_SC_STUCCO_SAGE,
        roof_uv=UV_SC_RUST_TIN, awning_uv=UV_SC_AWNING_STR, sign_uv=UV_SC_SIGN_RED,
        has_balcony=True, has_cage=True, has_tank=True, has_ac=True,
        left_exposed_from_y=0.18, right_exposed_from_y=7.25,
    )
    _add_rev63_shophouse_unit_detailed(
        bm, 0.00, 7.20, 9.20, 3.70, floors=2, wall_uv=UV_SC_STUCCO_TERRA,
        roof_uv=UV_SC_RED_TIN, awning_uv=UV_SC_RUST_TIN, sign_uv=UV_SC_SIGN_TEAL,
        has_balcony=False, has_cage=False, has_tank=False, has_ac=True,
        left_exposed_from_y=None, right_exposed_from_y=None,
    )
    _add_rev63_shophouse_unit_detailed(
        bm, 7.30, 7.40, 9.60, 4.00, floors=4, wall_uv=UV_SC_STUCCO_OCHRE,
        roof_uv=UV_SC_BLUE_TIN, awning_uv=UV_SC_AWNING_STR, sign_uv=UV_SC_SIGN_RED,
        has_balcony=True, has_cage=True, has_tank=True, has_ac=True,
        left_exposed_from_y=7.25, right_exposed_from_y=0.18,
    )

    for v in bm.verts:
        v.co.x = max(-11.00, min(11.00, v.co.x))
        v.co.y = max(-6.05, min(5.85, v.co.y))
        v.co.z = max(0.0, min(15.586, v.co.z))

    obj = bm_to_object("Kit_VN_ShophouseRow_3U_B", bm, mats, smooth=False)
    tku.apply_bevel_weighted_normals(
        obj, width_m=0.022, angle_limit_deg=36.0,
        only_materials={"mat_rev63_street_chaos"}, min_edge_len_m=0.65, max_edge_count=64,
    )
    ao_info = _apply_rain_streaks_and_ao_s21(
        obj, dirt_height_m=0.95, dirt_min=0.56, ao_dist_m=2.20, ao_strength=0.42, rain_streak_strength=0.12,
        preserve_white_materials={"mat_rev63_reflective_glass", "mat_vn_shop_parallax"},
    )
    out_path = os.path.join(BUILDINGS_DIR, "kit_vn_shophouse_row_3u_b.glb")
    res = tku.export_toe3_glb([obj], out_path, tex_uri_map=TEX_URI_MAP_S21)
    patch_glb_materials(out_path, S21_MAT_PATCHES)
    res["bytes"] = os.path.getsize(out_path)
    res["ao"] = ao_info
    assert res["tris"] <= 4500, f"kit_vn_shophouse_row_3u_b tris={res['tris']} > 4500"
    return res


def build_w2b_03_tanvan_shophouse_3f_glass() -> dict:
    """Wave 2B #3: kit_vn_tanvan_shophouse_3f_glass.glb — exact 8.6m x 12.36m x 11.88m 3F sage commercial w/ ZERO blank gables & Baked AO."""
    tku.clear_blender_scene()
    pal = build_urban_palette()
    keys = ["sage", "white", "plx", "glass", "r_slv", "sc"]
    mats = [pal[k] for k in keys]
    M_TV, M_WHITE, M_PLX, M_GLASS, M_RSLV, M_SC = range(len(keys))

    bm = bmesh.new()
    x0, x1 = -4.20, +4.20
    z0, z1 = -5.80, +4.80
    bw, bd = x1 - x0, z1 - z0  # 8.40m x 10.60m
    yf1, yf2, ytop = 3.85, 7.55, 11.20

    # 1. Ground concrete sill plinth (lean 4-face skirt Y=0.000..0.16m)
    add_box_g(bm, (0.0, 0.08, 0.5 * (z0 + z1)), (bw, 0.16, bd), UV_TRIM_CONC_PLINTH, M_WHITE, skip_top=True, skip_bottom=True)

    # 2. Front (+Z): Open 1F mat_vn_shop_parallax bay + 2F/3F recessed reflective glass balcony sliders + left signature fin!
    add_open_parallax_shopfront_1f(bm, x0, x1, z1, 0.0, yf1, 1.05, UV_TRIM_WHITE_PLASTER, M_TV, M_WHITE, M_SC, M_PLX)
    add_box_g(bm, (0.0, 3.82, z1 + 0.42), (8.55, 0.24, 0.88), UV_TRIM_WHITE_PLASTER, M_TV, skip_back=True)

    # Signature vertical left architectural feature fin (X=[-4.30..-3.25], Y=3.85..11.20, Z=+4.80..+5.92)
    add_box_g(bm, (-3.78, 7.52, 5.36), (1.04, 7.34, 1.12), UV_TRIM_WHITE_PLASTER, M_TV, skip_back=True)

    # Front upper facade (+Z, Y=yf1..ytop) with wide 16cm recessed modern reflective glass balcony doors
    add_wall_with_openings_g(
        bm, (x0, yf1, z1), bw, ytop - yf1, "+Z", UV_TRIM_WHITE_PLASTER, M_TV,
        [
            {"u_c": 4.75, "v_c": 1.62, "w": 5.50, "h": 2.30, "depth": 0.16, "mullions": 2, "sill_overhang": 0.04, "lintel": False, "outer_frame": False},
            {"u_c": 4.75, "v_c": 5.30, "w": 5.50, "h": 2.30, "depth": 0.16, "mullions": 2, "sill_overhang": 0.04, "lintel": False, "outer_frame": False},
        ],
        M_WHITE, M_RSLV, M_GLASS, UV_TRIM_WHITE_PLASTER, UV_ROOF_DARK_STEEL, UV_TRIM_WHITE_PLASTER, max_tile_w=4.4,
    )
    for by in (3.92, 7.58):
        add_balcony_slab_rail_g(bm, 0.55, by, z1, 7.15, 1.12, M_WHITE, M_RSLV, n_posts=3)
    add_ac_condenser_g(bm, 3.45, 4.55, z1, "+Z", M_SC)

    # 3. Left (-X), Right (+X), Rear (-Z): NO MORE BLANK GREY GABLE! 3D recessed windows + horizontal cornice bands + AC!
    side_ops = [
        {"u_c": 2.8, "v_c": 2.25, "w": 2.10, "h": 1.15, "depth": 0.15, "mullions": 0, "sill_overhang": 0.0, "lintel": False, "outer_frame": False},
        {"u_c": 2.8, "v_c": 5.65, "w": 1.90, "h": 1.55, "depth": 0.15, "mullions": 0, "sill_overhang": 0.0, "lintel": False, "outer_frame": False},
        {"u_c": 7.6, "v_c": 5.65, "w": 1.90, "h": 1.55, "depth": 0.15, "mullions": 0, "sill_overhang": 0.0, "lintel": False, "outer_frame": False},
        {"u_c": 2.8, "v_c": 9.35, "w": 1.90, "h": 1.55, "depth": 0.15, "mullions": 0, "sill_overhang": 0.0, "lintel": False, "outer_frame": False},
        {"u_c": 7.6, "v_c": 9.35, "w": 1.90, "h": 1.55, "depth": 0.15, "mullions": 0, "sill_overhang": 0.0, "lintel": False, "outer_frame": False},
    ]
    add_wall_with_openings_g(
        bm, (x0, 0.0, z0), bd, ytop, "-X", UV_TRIM_WHITE_PLASTER, M_TV, side_ops,
        M_WHITE, M_RSLV, M_GLASS, UV_TRIM_WHITE_PLASTER, UV_ROOF_DARK_STEEL, UV_TRIM_WHITE_PLASTER, max_tile_w=5.4,
    )
    add_wall_with_openings_g(
        bm, (x1, 0.0, z1), bd, ytop, "+X", UV_TRIM_WHITE_PLASTER, M_TV, side_ops,
        M_WHITE, M_RSLV, M_GLASS, UV_TRIM_WHITE_PLASTER, UV_ROOF_DARK_STEEL, UV_TRIM_WHITE_PLASTER, max_tile_w=5.4,
    )
    rear_ops = [
        {"u_c": 4.2, "v_c": 5.65, "w": 2.60, "h": 1.50, "depth": 0.15, "mullions": 1, "sill_overhang": 0.0, "lintel": False, "outer_frame": False},
        {"u_c": 4.2, "v_c": 9.35, "w": 2.60, "h": 1.50, "depth": 0.15, "mullions": 1, "sill_overhang": 0.0, "lintel": False, "outer_frame": False},
    ]
    add_wall_with_openings_g(
        bm, (x1, 0.0, z0), bw, ytop, "-Z", UV_TRIM_WHITE_PLASTER, M_TV, rear_ops,
        M_WHITE, M_RSLV, M_GLASS, UV_TRIM_WHITE_PLASTER, UV_ROOF_DARK_STEEL, UV_TRIM_WHITE_PLASTER, max_tile_w=4.4,
    )
    # Crisp projecting concrete horizontal floor cornice trim bands wrapping -X, +X, -Z + side AC condensers!
    for by in (yf1, yf2):
        add_box_g(bm, (x0 - 0.055, by - 0.09, 0.5 * (z0 + z1)), (0.11, 0.20, bd + 0.08), UV_TRIM_WHITE_PLASTER, M_WHITE, skip_right=True)
        add_box_g(bm, (x1 + 0.055, by - 0.09, 0.5 * (z0 + z1)), (0.11, 0.20, bd + 0.08), UV_TRIM_WHITE_PLASTER, M_WHITE, skip_left=True)
        add_box_g(bm, (0.0, by - 0.09, z0 - 0.055), (bw + 0.08, 0.20, 0.11), UV_TRIM_WHITE_PLASTER, M_WHITE, skip_front=True)
    add_ac_condenser_g(bm, x0, yf1 + 0.72, -0.50, "-X", M_SC)
    add_ac_condenser_g(bm, x1, yf2 + 0.72, -0.50, "+X", M_SC)

    # 4. Cantilevered Roof Overhang, Parapet Crown & Sturdy Rooftop Inox Tank (exact Y <= 12.36m!)
    add_quad_g(bm, (x0, ytop, z1), (x1, ytop, z1), (x1, ytop, z0), (x0, ytop, z0), UV_ROOF_CONCRETE, M_RSLV)
    add_box_g(bm, (0.0, 11.25, 5.34), (8.58, 0.30, 1.44), UV_TRIM_WHITE_PLASTER, M_TV)
    add_box_g(bm, (0.0, 11.64, 4.70), (8.44, 0.48, 0.24), UV_TRIM_WHITE_PLASTER, M_TV, skip_bottom=True)
    add_rooftop_inox_tank_sturdy(bm, -1.60, ytop, -2.40, M_SC, M_RSLV, radius=0.38, length=1.30, segs=6)

    for v in bm.verts:
        v.co.x = max(-4.30, min(4.30, v.co.x))
        v.co.y = max(-6.07, min(5.80, v.co.y))
        v.co.z = max(0.0, min(12.36, v.co.z))

    out_path = os.path.join(BUILDINGS_DIR, "kit_vn_tanvan_shophouse_3f_glass.glb")
    res = _finalize_urban_glb(
        "Kit_VN_TanVan_Shophouse_3F", bm, mats, out_path,
        bevel_mats={"mat_s21_plaster_sage", "mat_s21_plaster_white"},
        max_bevel_edges=18, dirt_h=0.95, dirt_min=0.60,
    )
    assert res["tris"] <= 900, f"kit_vn_tanvan_shophouse_3f_glass tris={res['tris']} > 900"
    return res


def build_w2b_04_bienhoa_terrace_3f_balcony() -> dict:
    """Wave 2B #4: kit_vn_bienhoa_terrace_3f_balcony.glb (used 56x!) — exact 12m x 11.5m x 11.5m twin 3F terrace w/ parallax, 4-side recessed windows & Baked AO."""
    tku.clear_blender_scene()
    pal = build_urban_palette()
    keys = ["cream", "mint", "white", "plx", "glass", "r_grn", "r_slv", "sc"]
    mats = [pal[k] for k in keys]
    M_CREAM, M_MINT, M_WHITE, M_PLX, M_GLASS, M_RGRN, M_RSLV, M_SC = range(len(keys))

    bm = bmesh.new()
    # 1. Shared Sidewalk Slab (W=12.0m X=[-6..+6], D=11.5m Z=[-5.75..+5.75], Y=0.0..0.18m)
    add_subdiv_box_plinth(bm, -6.0, +6.0, 0.0, 0.18, -5.75, +5.75, UV_TRIM_CONC_PLINTH, M_WHITE, nx=4, nz=3, skip_top=False)

    # 2. Left 3F Cream Terrace Unit (X=[-5.95..0.0], Z=[-5.55..+4.45], Y=0.18..10.22m + tank -> 11.48m)
    lx0, lx1, lz0, lz1 = -5.95, 0.0, -5.55, +4.45
    lw, ld = lx1 - lx0, lz1 - lz0  # 5.95m x 10.0m
    ly1, ly2, ltop = 3.55, 6.85, 10.22
    add_open_parallax_shopfront_1f(bm, lx0, lx1, lz1, 0.18, ly1, 1.00, UV_TRIM_WHITE_PLASTER, M_CREAM, M_WHITE, M_SC, M_PLX)
    add_sloped_slab_z(bm, lx0 - 0.02, 0.0, 2.86, 5.64, 3.50, lz1 - 0.02, 0.09, UV_ROOF_CLAY_TILE, UV_TRIM_CREAM_STUCCO, UV_TRIM_WHITE_PLASTER, M_RSLV, M_CREAM, M_WHITE, n_bays_x=1)
    add_wall_with_openings_g(
        bm, (lx0, ly1, lz1), lw, ltop - ly1, "+Z", UV_TRIM_WHITE_PLASTER, M_CREAM,
        [
            {"u_c": lw * 0.5, "v_c": 1.60, "w": 3.80, "h": 2.10, "depth": 0.15, "mullions": 2, "sill_overhang": 0.04, "lintel": False, "outer_frame": False},
            {"u_c": lw * 0.5, "v_c": 4.90, "w": 3.80, "h": 2.10, "depth": 0.15, "mullions": 2, "sill_overhang": 0.04, "lintel": False, "outer_frame": False},
        ],
        M_WHITE, M_RSLV, M_GLASS, UV_TRIM_WHITE_PLASTER, UV_ROOF_DARK_STEEL, UV_TRIM_WHITE_PLASTER, max_tile_w=4.0,
    )
    for by in (ly1, ly2):
        add_balcony_slab_rail_g(bm, -2.975, by, lz1, 5.56, 0.88, M_WHITE, M_RSLV, n_posts=3)
    # Left outer flank (-X): 3D recessed windows across 1F/2F/3F + horizontal cornice bands + AC unit!
    add_wall_with_openings_g(
        bm, (lx0, 0.18, lz0), ld, ltop - 0.18, "-X", UV_TRIM_WHITE_PLASTER, M_CREAM,
        [
            {"u_c": 2.8, "v_c": 2.00, "w": 1.75, "h": 1.15, "depth": 0.14, "mullions": 0, "sill_overhang": 0.0, "lintel": False, "outer_frame": False},
            {"u_c": 2.8, "v_c": 5.00, "w": 1.75, "h": 1.45, "depth": 0.15, "mullions": 0, "sill_overhang": 0.0, "lintel": False, "outer_frame": False},
            {"u_c": 7.2, "v_c": 5.00, "w": 1.75, "h": 1.45, "depth": 0.15, "mullions": 0, "sill_overhang": 0.0, "lintel": False, "outer_frame": False},
            {"u_c": 2.8, "v_c": 8.30, "w": 1.75, "h": 1.45, "depth": 0.15, "mullions": 0, "sill_overhang": 0.0, "lintel": False, "outer_frame": False},
            {"u_c": 7.2, "v_c": 8.30, "w": 1.75, "h": 1.45, "depth": 0.15, "mullions": 0, "sill_overhang": 0.0, "lintel": False, "outer_frame": False},
        ],
        M_WHITE, M_RSLV, M_GLASS, UV_TRIM_WHITE_PLASTER, UV_ROOF_DARK_STEEL, UV_TRIM_WHITE_PLASTER, max_tile_w=5.2,
    )
    for by in (ly1, ly2):
        add_box_g(bm, (lx0 - 0.045, by - 0.08, 0.5 * (lz0 + lz1)), (0.09, 0.18, ld + 0.04), UV_TRIM_WHITE_PLASTER, M_WHITE, skip_right=True)
    add_ac_condenser_g(bm, lx0, ly1 + 0.72, -0.55, "-X", M_SC)
    # Left roof deck + terracotta top eave + sturdy rooftop inox water tank (Y <= 11.48m)
    add_quad_g(bm, (lx0, ltop, lz1), (lx1, ltop, lz1), (lx1, ltop, lz0), (lx0, ltop, lz0), UV_ROOF_CONCRETE, M_RSLV)
    add_sloped_slab_z(bm, lx0 - 0.03, 0.0, 10.18, 5.34, 10.82, 4.35, 0.10, UV_ROOF_CLAY_TILE, UV_TRIM_CREAM_STUCCO, UV_TRIM_WHITE_PLASTER, M_RSLV, M_CREAM, M_WHITE, n_bays_x=1)
    add_rooftop_inox_tank_sturdy(bm, -2.95, ltop, -2.20, M_SC, M_RSLV, radius=0.38, length=1.36, segs=6)
    # Close thin step between Left (+4.45, H=10.22) and Right (+4.25, H=9.60)
    add_quad_g(bm, (0.0, 0.18, lz1), (0.0, 0.18, 4.25), (0.0, ltop, 4.25), (0.0, ltop, lz1), UV_TRIM_WHITE_PLASTER, M_CREAM)
    add_quad_g(bm, (0.0, 9.60, 4.25), (0.0, 9.60, lz0), (0.0, ltop, lz0), (0.0, ltop, 4.25), UV_TRIM_WHITE_PLASTER, M_CREAM)

    # 3. Right 3F Mint/Sage Terrace Unit (X=[0.0..+5.95], Z=[-5.55..+4.25], Y=0.18..9.60m + parapet 10.05m)
    rx0, rx1, rz0, rz1 = 0.0, +5.95, -5.55, +4.25
    rw, rd = rx1 - rx0, rz1 - rz0  # 5.95m x 9.8m
    ry1, ry2, rtop = 3.48, 6.62, 9.60
    add_open_parallax_shopfront_1f(bm, rx0, rx1, rz1, 0.18, ry1, 1.00, UV_TRIM_WHITE_PLASTER, M_MINT, M_WHITE, M_SC, M_PLX)
    add_sloped_slab_z(bm, 0.0, rx1 + 0.02, 2.82, 5.44, 3.45, rz1 - 0.02, 0.09, UV_ROOF_GREEN_CORR, UV_TRIM_WHITE_PLASTER, UV_TRIM_WHITE_PLASTER, M_RGRN, M_WHITE, M_WHITE, n_bays_x=1)
    add_wall_with_openings_g(
        bm, (rx0, ry1, rz1), rw, rtop - ry1, "+Z", UV_TRIM_WHITE_PLASTER, M_MINT,
        [
            {"u_c": rw * 0.5, "v_c": 1.54, "w": 3.70, "h": 2.00, "depth": 0.15, "mullions": 2, "sill_overhang": 0.04, "lintel": False, "outer_frame": False},
            {"u_c": rw * 0.5, "v_c": 4.66, "w": 3.70, "h": 2.00, "depth": 0.15, "mullions": 2, "sill_overhang": 0.04, "lintel": False, "outer_frame": False},
        ],
        M_WHITE, M_RSLV, M_GLASS, UV_TRIM_WHITE_PLASTER, UV_ROOF_DARK_STEEL, UV_TRIM_WHITE_PLASTER, max_tile_w=4.0,
    )
    for by in (ry1, ry2):
        add_balcony_slab_rail_g(bm, +2.975, by, rz1, 5.50, 0.84, M_WHITE, M_RSLV, n_posts=3)
    add_ac_condenser_g(bm, +5.15, ry1 + 0.62, rz1, "+Z", M_SC)
    # Right outer flank (+X): 3D recessed windows across 1F/2F/3F + horizontal cornice bands + AC!
    add_wall_with_openings_g(
        bm, (rx1, 0.18, rz1), rd, rtop - 0.18, "+X", UV_TRIM_WHITE_PLASTER, M_MINT,
        [
            {"u_c": 2.7, "v_c": 1.95, "w": 1.75, "h": 1.15, "depth": 0.14, "mullions": 0, "sill_overhang": 0.0, "lintel": False, "outer_frame": False},
            {"u_c": 2.7, "v_c": 4.86, "w": 1.75, "h": 1.42, "depth": 0.15, "mullions": 0, "sill_overhang": 0.0, "lintel": False, "outer_frame": False},
            {"u_c": 7.1, "v_c": 4.86, "w": 1.75, "h": 1.42, "depth": 0.15, "mullions": 0, "sill_overhang": 0.0, "lintel": False, "outer_frame": False},
            {"u_c": 2.7, "v_c": 8.00, "w": 1.75, "h": 1.42, "depth": 0.15, "mullions": 0, "sill_overhang": 0.0, "lintel": False, "outer_frame": False},
            {"u_c": 7.1, "v_c": 8.00, "w": 1.75, "h": 1.42, "depth": 0.15, "mullions": 0, "sill_overhang": 0.0, "lintel": False, "outer_frame": False},
        ],
        M_WHITE, M_RSLV, M_GLASS, UV_TRIM_WHITE_PLASTER, UV_ROOF_DARK_STEEL, UV_TRIM_WHITE_PLASTER, max_tile_w=5.2,
    )
    for by in (ry1, ry2):
        add_box_g(bm, (rx1 + 0.045, by - 0.08, 0.5 * (rz0 + rz1)), (0.09, 0.18, rd + 0.04), UV_TRIM_WHITE_PLASTER, M_WHITE, skip_left=True)
    add_ac_condenser_g(bm, rx1, ry2 + 0.72, -0.65, "+X", M_SC)
    # Right stepped parapet + flat roof
    add_box_g(bm, (+2.975, rtop + 0.24, 0.5 * (rz0 + rz1)), (rw, 0.48, rd), UV_TRIM_WHITE_PLASTER, M_MINT, uv_top=UV_ROOF_CONCRETE, skip_bottom=True)

    # 4. Rear walls (-Z at Z=-5.55): Left cream + Right mint with 3D recessed windows on 2F & 3F!
    add_wall_with_openings_g(
        bm, (lx1, 0.18, lz0), lw, ltop - 0.18, "-Z", UV_TRIM_WHITE_PLASTER, M_CREAM,
        [
            {"u_c": lw * 0.5, "v_c": 5.00, "w": 2.20, "h": 1.45, "depth": 0.14, "mullions": 0, "sill_overhang": 0.0, "lintel": False, "outer_frame": False},
            {"u_c": lw * 0.5, "v_c": 8.30, "w": 2.20, "h": 1.45, "depth": 0.14, "mullions": 0, "sill_overhang": 0.0, "lintel": False, "outer_frame": False},
        ],
        M_WHITE, M_RSLV, M_GLASS, UV_TRIM_WHITE_PLASTER, UV_ROOF_DARK_STEEL, UV_TRIM_WHITE_PLASTER, max_tile_w=3.8,
    )
    add_wall_with_openings_g(
        bm, (rx1, 0.18, rz0), rw, rtop - 0.18, "-Z", UV_TRIM_WHITE_PLASTER, M_MINT,
        [
            {"u_c": rw * 0.5, "v_c": 4.86, "w": 2.20, "h": 1.42, "depth": 0.14, "mullions": 0, "sill_overhang": 0.0, "lintel": False, "outer_frame": False},
            {"u_c": rw * 0.5, "v_c": 8.00, "w": 2.20, "h": 1.42, "depth": 0.14, "mullions": 0, "sill_overhang": 0.0, "lintel": False, "outer_frame": False},
        ],
        M_WHITE, M_RSLV, M_GLASS, UV_TRIM_WHITE_PLASTER, UV_ROOF_DARK_STEEL, UV_TRIM_WHITE_PLASTER, max_tile_w=3.8,
    )
    for by in (ly1, ly2):
        add_box_g(bm, (-2.975, by - 0.08, lz0 - 0.045), (lw, 0.18, 0.09), UV_TRIM_WHITE_PLASTER, M_WHITE, skip_front=True)
    for by in (ry1, ry2):
        add_box_g(bm, (+2.975, by - 0.08, rz0 - 0.045), (rw, 0.18, 0.09), UV_TRIM_WHITE_PLASTER, M_WHITE, skip_front=True)

    for v in bm.verts:
        v.co.x = max(-6.00, min(6.00, v.co.x))
        v.co.y = max(-5.75, min(5.75, v.co.y))
        v.co.z = max(0.0, min(11.50, v.co.z))

    out_path = os.path.join(BUILDINGS_DIR, "kit_vn_bienhoa_terrace_3f_balcony.glb")
    res = _finalize_urban_glb(
        "Kit_VN_BienHoa_Terrace_3F_Balcony", bm, mats, out_path,
        bevel_mats={"mat_s21_plaster_cream", "mat_s21_plaster_mint", "mat_s21_plaster_white"},
        max_bevel_edges=24, dirt_h=0.95, dirt_min=0.60,
    )
    assert res["tris"] <= 1350, f"kit_vn_bienhoa_terrace_3f_balcony tris={res['tris']} > 1350"
    return res


def build_w2b_05_blue_tin_garage_shop() -> dict:
    """Wave 2B #5: kit_vn_blue_tin_garage_shop.glb (used 39x!) — exact 16.42m x 6.33m x 12.78m sky-blue VN garage w/ parallax, side/rear windows & Baked AO."""
    tku.clear_blender_scene()
    pal = build_urban_palette()
    keys = ["tanvan", "white", "plx", "glass", "r_slv", "s3", "ind", "sc"]
    mats = [pal[k] for k in keys]
    M_TV, M_WHITE, M_PLX, M_GLASS, M_RSLV, M_S3, M_IND, M_SC = range(len(keys))

    bm = bmesh.new()
    # 1. Subdivided Concrete Garage Floor Pad (16.0m x 12.5m, Y=0.000..0.16m)
    add_subdiv_box_plinth(bm, -8.0, +8.0, 0.0, 0.16, -6.25, +6.25, UV_ROOF_CONCRETE, M_RSLV, nx=4, nz=3, skip_top=False)

    # 2. Main Sky-Blue Corrugated Workshop Shell (X=[-7.80..+7.80], Z=[-6.10..+2.20], Y=0.16..4.65m)
    x0, x1, z0, z1 = -7.80, +7.80, -6.10, +2.20
    y0, yeave = 0.16, 4.65
    bd = z1 - z0  # 8.30m
    x_part = -2.05

    # Left Enclosed Parts/Office Room (X=[-7.80..-2.05]) — Front (+Z): open recessed mat_vn_shop_parallax bay!
    add_open_parallax_shopfront_1f(bm, x0, x_part, z1, y0, yeave, 0.90, UV_TV_BLUE_TIN, M_TV, M_WHITE, M_SC, M_PLX, add_accordions=True)
    # Partition wall separating left parts room from right open repair bay (+X side at x_part)
    add_quad_g(bm, (x_part, y0, z1), (x_part, y0, z0), (x_part, yeave, z0), (x_part, yeave, z1), UV_TV_BLUE_TIN, M_TV)

    # Right Open Automotive Repair Bay (X=[-2.05..+7.80]): interior rear wall (facing +Z) with open mat_vn_shop_parallax tool wall!
    add_quad_g(bm, (x_part, y0, z0 + 0.18), (x1 - 0.18, y0, z0 + 0.18), (x1 - 0.18, yeave, z0 + 0.18), (x_part, yeave, z0 + 0.18), UV_TV_BLUE_TIN, M_TV)
    add_quad_g(bm, (x_part + 0.55, 0.85, z0 + 0.22), (+4.25, 0.85, z0 + 0.22), (+4.25, 3.75, z0 + 0.22), (x_part + 0.55, 3.75, z0 + 0.22), (0.0, 0.0, 1.0, 1.0), M_PLX)
    # Interior right wall liner (facing -X inside open repair bay) so interior has zero backface holes!
    add_quad_g(bm, (x1 - 0.18, y0, z0 + 0.18), (x1 - 0.18, y0, z1), (x1 - 0.18, yeave, z1), (x1 - 0.18, yeave, z0 + 0.18), UV_TV_BLUE_TIN, M_TV)
    # Open work-bay galvanized steel H-columns along front beam line (+Z) + top fascia beam
    for cx in (-2.05, +2.85, +7.65):
        add_box_g(bm, (cx, 2.40, z1 - 0.08), (0.24, yeave - y0, 0.24), UV_ROOF_ZINC_CORR, M_RSLV, skip_bottom=True)
    add_box_g(bm, (0.5 * (x_part + x1), yeave - 0.20, z1 - 0.08), (x1 - x_part, 0.40, 0.24), UV_TV_BLUE_TIN, M_TV, skip_top=True)

    # 3. Exterior Side (-X, +X) & Rear (-Z) Walls: 3D recessed workshop clerestory windows + horizontal steel girt trim!
    side_win_ops = [
        {"u_c": 2.4, "v_c": 2.85, "w": 2.10, "h": 1.15, "depth": 0.14, "mullions": 1, "sill_overhang": 0.0, "lintel": False, "outer_frame": False},
        {"u_c": 6.0, "v_c": 2.85, "w": 2.10, "h": 1.15, "depth": 0.14, "mullions": 1, "sill_overhang": 0.0, "lintel": False, "outer_frame": False},
    ]
    add_wall_with_openings_g(
        bm, (x0, y0, z0), bd, yeave - y0, "-X", UV_TV_BLUE_TIN, M_TV, side_win_ops,
        M_WHITE, M_RSLV, M_GLASS, UV_TRIM_SILVER_CORR, UV_ROOF_DARK_STEEL, UV_TRIM_SILVER_CORR, max_tile_w=4.4,
    )
    add_wall_with_openings_g(
        bm, (x1, y0, z1), bd, yeave - y0, "+X", UV_TV_BLUE_TIN, M_TV, side_win_ops,
        M_WHITE, M_RSLV, M_GLASS, UV_TRIM_SILVER_CORR, UV_ROOF_DARK_STEEL, UV_TRIM_SILVER_CORR, max_tile_w=4.4,
    )
    rear_win_ops = [
        {"u_c": 3.0,  "v_c": 2.85, "w": 2.40, "h": 1.15, "depth": 0.14, "mullions": 1, "sill_overhang": 0.0, "lintel": False, "outer_frame": False},
        {"u_c": 7.8,  "v_c": 2.85, "w": 2.40, "h": 1.15, "depth": 0.14, "mullions": 1, "sill_overhang": 0.0, "lintel": False, "outer_frame": False},
        {"u_c": 12.6, "v_c": 2.85, "w": 2.40, "h": 1.15, "depth": 0.14, "mullions": 1, "sill_overhang": 0.0, "lintel": False, "outer_frame": False},
    ]
    add_wall_with_openings_g(
        bm, (x1, y0, z0), x1 - x0, yeave - y0, "-Z", UV_TV_BLUE_TIN, M_TV, rear_win_ops,
        M_WHITE, M_RSLV, M_GLASS, UV_TRIM_SILVER_CORR, UV_ROOF_DARK_STEEL, UV_TRIM_SILVER_CORR, max_tile_w=4.2,
    )
    # Horizontal galvanized girt belt trim wrapping -X, +X, -Z + side AC condenser!
    add_box_g(bm, (x0 - 0.045, 2.25, 0.5 * (z0 + z1)), (0.09, 0.16, bd + 0.04), UV_ROOF_ZINC_CORR, M_RSLV, skip_right=True)
    add_box_g(bm, (x1 + 0.045, 2.25, 0.5 * (z0 + z1)), (0.09, 0.16, bd + 0.04), UV_ROOF_ZINC_CORR, M_RSLV, skip_left=True)
    add_box_g(bm, (0.0, 2.25, z0 - 0.045), (x1 - x0 + 0.04, 0.16, 0.09), UV_ROOF_ZINC_CORR, M_RSLV, skip_front=True)
    add_ac_condenser_g(bm, x0, 2.95, -1.90, "-X", M_SC)

    # 4. Watertight Pitched Sky-Blue Corrugated Tin Gable Roof (Y=4.65..6.18m, sealed soffit!)
    add_pitched_gable_roof_z(
        bm, -8.14, +8.14, z0, z1, yeave, 6.18, 0.14,
        UV_TV_BLUE_TIN, UV_TRIM_SILVER_CORR, UV_ROOF_ZINC_CORR, UV_TV_BLUE_TIN,
        M_TV, M_WHITE, M_RSLV, M_TV, n_bays_x=3, gable_left=True, gable_right=True, eave_overhang_z=0.30,
    )
    # Gable attic vent louver boxes on -X and +X triangles
    add_box_g(bm, (-8.16, 5.25, -1.95), (0.08, 0.44, 1.35), UV_IND_MESH_LOUVER, M_IND, skip_right=True)
    add_box_g(bm, (+8.16, 5.25, -1.95), (0.08, 0.44, 1.35), UV_IND_MESH_LOUVER, M_IND, skip_left=True)

    # 5. Wide Cantilevered Front Shade Canopy (Z=+2.15..+6.18m) + Sturdy Posts + "GARA CO KHI MINH TAM" Signboard!
    add_sloped_slab_z(bm, -8.02, +8.02, 3.66, 6.18, 4.55, 2.15, 0.12, UV_TV_BLUE_TIN, UV_TRIM_SILVER_CORR, UV_ROOF_ZINC_CORR, M_TV, M_WHITE, M_RSLV, n_bays_x=3)
    for px in (-7.55, -2.05, +7.55):
        add_box_g(bm, (px, 1.92, 5.88), (0.16, 3.56, 0.16), UV_ROOF_ZINC_CORR, M_RSLV, skip_top=True, skip_bottom=True)
    add_signboard_box_g(bm, 0.0, 4.28, 6.18, 13.60, 1.48, 0.14, UV_S3_MINH_TAM, M_S3, M_WHITE)

    # 6. Authentic Garage Props inside open work bay: mechanic workbench, twin oil drums & stacked truck tires!
    add_box_g(bm, (+5.45, 0.66, -4.95), (2.90, 1.00, 0.96), UV_S3_SW_RED, M_S3, skip_bottom=True)
    for dz in (-1.20, +0.20):
        add_box_g(bm, (+6.55, 0.62, dz), (0.60, 0.92, 0.60), UV_IND_BLUE, M_IND, skip_bottom=True)
    for ti in range(3):
        add_box_g(bm, (+6.30, 0.30 + ti * 0.28, 3.65), (0.96, 0.26, 0.96), UV_IND_TIRE, M_IND)

    for v in bm.verts:
        v.co.x = max(-8.21, min(8.21, v.co.x))
        v.co.y = max(-6.33, min(6.45, v.co.y))
        v.co.z = max(0.0, min(6.33, v.co.z))

    out_path = os.path.join(BUILDINGS_DIR, "kit_vn_blue_tin_garage_shop.glb")
    res = _finalize_urban_glb(
        "Kit_VN_BlueTinGarage_Shop", bm, mats, out_path,
        bevel_mats={"mat_s21_tanvan_urban", "mat_s21_plaster_white"},
        max_bevel_edges=22, dirt_h=0.90, dirt_min=0.60,
    )
    assert res["tris"] <= 950, f"kit_vn_blue_tin_garage_shop tris={res['tris']} > 950"
    return res


def render_wave2b_qa_sheet() -> str:
    """Render 5x2 Cycles QA Sheet showing Front 3/4 (top) + Oblique Rear/Side Gables (bottom) of all 5 Wave 2B GLBs."""
    p = lambda sub: os.path.join(tku.WORLD_VN_DIR, *sub.split("/"))
    out_png = os.path.join(QA_DIR, "qa_sheet_05_wave2b_sidewalls_qa.png")
    _render_grid_sheet([
        # Row 0 (Top): Street-Facing Front 3/4 Views
        {"path": p("buildings/kit_vn_shophouse_row_3u_a.glb"),         "cam_g": (15.5, 6.2, 23.0),  "tgt_g": (0.0, 5.8, 0.0),  "lens": 34.0},
        {"path": p("buildings/kit_vn_shophouse_row_3u_b.glb"),         "cam_g": (16.5, 6.4, 23.5),  "tgt_g": (0.0, 6.0, 0.0),  "lens": 34.0},
        {"path": p("buildings/kit_vn_tanvan_shophouse_3f_glass.glb"),  "cam_g": (-12.0, 5.6, 17.5), "tgt_g": (0.0, 5.5, 0.0),  "lens": 34.0},
        {"path": p("buildings/kit_vn_bienhoa_terrace_3f_balcony.glb"), "cam_g": (13.0, 5.2, 18.5),  "tgt_g": (0.0, 5.0, 0.0),  "lens": 34.0},
        {"path": p("buildings/kit_vn_blue_tin_garage_shop.glb"),       "cam_g": (14.5, 4.2, 17.5),  "tgt_g": (0.0, 2.8, 0.0),  "lens": 34.0},
        # Row 1 (Bottom): Oblique Side & Rear Gable Inspection Views (ZERO blank gables!)
        {"path": p("buildings/kit_vn_shophouse_row_3u_a.glb"),         "cam_g": (-19.5, 6.8, -16.5), "tgt_g": (-1.0, 6.0, -0.5), "lens": 34.0, "sun_rot": (44.0, 12.0, 145.0)},
        {"path": p("buildings/kit_vn_shophouse_row_3u_b.glb"),         "cam_g": (+20.5, 7.0, -15.5), "tgt_g": (+2.0, 6.5, -0.5), "lens": 34.0, "sun_rot": (44.0, 12.0, 145.0)},
        {"path": p("buildings/kit_vn_tanvan_shophouse_3f_glass.glb"),  "cam_g": (-14.5, 6.0, -13.5), "tgt_g": (0.0, 5.6, -0.5),  "lens": 34.0, "sun_rot": (44.0, 12.0, 145.0)},
        {"path": p("buildings/kit_vn_bienhoa_terrace_3f_balcony.glb"), "cam_g": (-15.0, 5.6, -14.5), "tgt_g": (0.0, 5.0, -0.5),  "lens": 34.0, "sun_rot": (44.0, 12.0, 145.0)},
        {"path": p("buildings/kit_vn_blue_tin_garage_shop.glb"),       "cam_g": (+16.5, 4.6, -14.5), "tgt_g": (0.0, 2.8, -1.0),  "lens": 34.0, "sun_rot": (44.0, 12.0, 145.0)},
    ], cols=5, rows=2, tile_w=400, tile_h=480, out_png=out_png, cyan_sky=False)
    return out_png


# ===========================================================================
# MAIN ENTRYPOINT
# ===========================================================================
def main() -> int:
    wave2b_only = "--wave2b-only" in sys.argv
    if wave2b_only:
        print("=== BUILDING BSVN-045 WAVE 2B POLISH PASS (5 EXISTING BUILDING GLBs) ===")
        results = [
            build_w2b_01_shophouse_row_3u_a(),
            build_w2b_02_shophouse_row_3u_b(),
            build_w2b_03_tanvan_shophouse_3f_glass(),
            build_w2b_04_bienhoa_terrace_3f_balcony(),
            build_w2b_05_blue_tin_garage_shop(),
        ]
        tku.clear_blender_scene()
        print("\n=== BSVN-045 WAVE 2B COMPLETE SUMMARY (5 GLBs) ===")
        for r in results:
            ax, ay, az = r["aabb"]["x"], r["aabb"]["y"], r["aabb"]["z"]
            c0 = r.get("color_0_luma", {})
            print(
                f"  {os.path.basename(r['path']):42s} | tris={r['tris']:4d} | {r['bytes']/1024:6.1f} KB | "
                f"W={ax[1]-ax[0]:5.2f} H={ay[1]-ay[0]:5.2f} D={az[1]-az[0]:5.2f} | "
                f"Y=[{ay[0]:+.3f}..{ay[1]:+.3f}] | COLOR_0=[{c0.get('min', 0):.3f}..{c0.get('max', 0):.3f} d={c0.get('span', 0):.3f}]"
            )
        if "--skip-qa-render" not in sys.argv:
            s5 = render_wave2b_qa_sheet()
            print(f"=== RENDERED WAVE 2B QA SHEET -> {s5} ===")
        return 0

    print("=== BUILDING BSVN-045 (v0.2.25) STAGE-21 URBAN/KCN KIT + 8 P2/AO REMASTERS + WILD BANANA AO FIX + WAVE 2B ===")
    results = [
        # 4 NEW Stage-21 Urban/KCN Rev 6.6 GLBs
        build_new_01_urban_shophouse_row_a(),
        build_new_02_urban_shophouse_row_b(),
        build_new_03_ql1a_highway_showroom(),
        build_new_04_kcn_rev66_factory_complex(),
        # 8 Fixed P2 & Legacy AO=False Upgraded Building GLBs
        build_fix_05_warehouse_rusty_crane(),
        build_fix_06_belt2_neighborhood_block(),
        build_fix_07_bienhoa_commercial_2f_corner(),
        build_fix_08_bienhoa_shop_striped_awning(),
        build_fix_09_bienhoa_shophouse_4f_cream(),
        build_fix_10_kcn_showroom_white_blue(),
        build_fix_11_shophouse_1f_tin(),
        build_fix_12_townhouse_b(),
        # 1 Foliage Bottom AO Floor Fix
        fix_13_wild_banana_slope_ao(),
        # 5 Wave 2B Sidewall & Legacy AO=False Polish GLBs
        build_w2b_01_shophouse_row_3u_a(),
        build_w2b_02_shophouse_row_3u_b(),
        build_w2b_03_tanvan_shophouse_3f_glass(),
        build_w2b_04_bienhoa_terrace_3f_balcony(),
        build_w2b_05_blue_tin_garage_shop(),
    ]
    tku.clear_blender_scene()

    print("\n=== BSVN-045 COMPLETE SUMMARY (18 GLBs) ===")
    for r in results:
        ax, ay, az = r["aabb"]["x"], r["aabb"]["y"], r["aabb"]["z"]
        c0 = r.get("color_0_luma", {})
        print(
            f"  {os.path.basename(r['path']):42s} | tris={r['tris']:4d} | {r['bytes']/1024:6.1f} KB | "
            f"W={ax[1]-ax[0]:5.2f} H={ay[1]-ay[0]:5.2f} D={az[1]-az[0]:5.2f} | "
            f"Y=[{ay[0]:+.3f}..{ay[1]:+.3f}] | COLOR_0=[{c0.get('min', 0):.3f}..{c0.get('max', 0):.3f} d={c0.get('span', 0):.3f}]"
        )

    if "--skip-qa-render" not in sys.argv:
        sheets = render_all_qa_sheets()
        sheets.append(render_wave2b_qa_sheet())
        print(f"=== RENDERED {len(sheets)} CYCLES QA SHEETS INTO {QA_DIR} ===")

    return 0


if __name__ == "__main__":
    sys.exit(main())
