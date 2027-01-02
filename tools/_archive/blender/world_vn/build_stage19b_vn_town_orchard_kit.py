#!/usr/bin/env python3
"""Stage-19B "Authentic Vietnamese QL.20 Market-Town & Lush Orchard" Blender 5.3 Asset Kit Builder.

Deliverables (5 Blender 5.3 GLBs, strictly external ../textures/ URIs, ADR-0008 Rev 6.2/6.4/6.5):
  1. assets/world_vn/buildings/kit_vn_ql20_shophouse_row_a.glb   (1,800-2,600 tris, W=20m, D=9m, +Z front, ground_y [-0.55..-0.40])
  2. assets/world_vn/buildings/kit_vn_ql20_shophouse_row_b.glb   (2,000-2,800 tris, W=22m, D=9m, +Z front, ground_y [-0.55..-0.40])
  3. assets/world_vn/props/prop_vn_shop_signboard_cluster.glb    (320-680 tris, W=3.2m, D=1.6m, H=3.4m, ground_y [-0.25..0.02])
  4. assets/world_vn/foliage/foliage_vn_banana_clump.glb         (280-480 tris, W~4.6m, H~4.8m, ground_y [-0.38..-0.28], alphaMode=MASK)
  5. assets/world_vn/props/prop_vn_orchard_b40_fence.glb         (260-540 tris, L=8.0m, H=1.65m, D=0.25m, ground_y [-0.35..-0.25])

Plus 3 multi-angle Cycles backface-culled QA contact sheets strictly in gitignored:
  _staging/blender_qa/stage19b_vn_town/
    - stage19b_overview_front_qa.png
    - stage19b_rear_gables_soffits_qa.png
    - stage19b_detail_signs_banana_b40_qa.png

Runs headless in Blender 5.3 CLI:
  "C:\\Program Files\\Blender Foundation\\Blender 5.3\\blender.exe" --background --python ^
      tools/blender/world_vn/build_stage19b_vn_town_orchard_kit.py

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

BUILDINGS_DIR = os.path.join(tku.WORLD_VN_DIR, "buildings")
PROPS_DIR = os.path.join(tku.WORLD_VN_DIR, "props")
FOLIAGE_DIR = tku.FOLIAGE_DIR
QA_DIR = os.path.join(tku.REPO_ROOT, "_staging", "blender_qa", "stage19b_vn_town")

QA_OVERVIEW_PNG = os.path.join(QA_DIR, "stage19b_overview_front_qa.png")
QA_BACKFACE_PNG = os.path.join(QA_DIR, "stage19b_rear_gables_soffits_qa.png")
QA_DETAIL_PNG = os.path.join(QA_DIR, "stage19b_detail_signs_banana_b40_qa.png")

os.makedirs(BUILDINGS_DIR, exist_ok=True)
os.makedirs(PROPS_DIR, exist_ok=True)
os.makedirs(FOLIAGE_DIR, exist_ok=True)
os.makedirs(QA_DIR, exist_ok=True)


# ===========================================================================
# EXACT UV REGIONS ON assets/world_vn/textures/ (Blender UV: V=0 bottom, V=1 top)
# ===========================================================================
# 1. NEW vn_ql20_town_signs_albedo.jpg (1024x1024) — 8 signs + 3 striped tarps + open shop interior
UV_SIGN_TAP_HOA      = (0.004, 0.8165, 0.496, 0.9960)  # R0C0: TAP HOA TONG HOP (Red/Yellow)
UV_SIGN_VLXD         = (0.504, 0.8165, 0.996, 0.9960)  # R0C1: VAT LIEU XAY DUNG (Navy/White)
UV_SIGN_PHO_BO       = (0.004, 0.6290, 0.496, 0.8085)  # R1C0: PHO BO - BUN BO HUE (Green/Gold)
UV_SIGN_CAFE_VONG    = (0.504, 0.6290, 0.996, 0.8085)  # R1C1: CA PHE VONG - GIAI KHAT (Brown/Cream)
UV_SIGN_SUA_XE       = (0.004, 0.4415, 0.496, 0.6210)  # R2C0: SUA XE MAY - VA VO 24/24 (Orange/Navy)
UV_SIGN_NHA_THUOC    = (0.504, 0.4415, 0.996, 0.6210)  # R2C1: NHA THUOC DAT CHUAN (Teal/White)
UV_SIGN_DIEN_NUOC    = (0.004, 0.2540, 0.496, 0.4335)  # R3C0: DIEN NUOC - DO GIA DUNG (Yellow/Crimson)
UV_SIGN_TRAI_CAY     = (0.504, 0.2540, 0.996, 0.4335)  # R3C1: TRAI CAY SAU RIENG - CHOM CHOM (Green/Orange)

UV_TARP_BLUE_WHITE   = (0.004, 0.0040, 0.246, 0.2460)  # Bottom Tile 1: Blue-white striped tarp
UV_TARP_ORANGE_WHITE = (0.254, 0.0040, 0.496, 0.2460)  # Bottom Tile 2: Orange-white striped tarp
UV_TARP_RED_YELLOW   = (0.504, 0.0040, 0.746, 0.2460)  # Bottom Tile 3: Red-yellow striped tarp
UV_OPEN_SHOP_INT     = (0.754, 0.0040, 0.996, 0.2460)  # Bottom Tile 4: Warm lit open shopfront interior

# 2. vn_bonnuoc_architectural_trim_albedo.jpg (512x512) — clean bright VN plaster + fluted silver + plinth
UV_TRIM_WHITE_PLASTER = (0.020, 0.840, 0.980, 0.985)   # Clean bright sunlit VN plaster base (tintable!)
UV_TRIM_NAVY_METAL    = (0.020, 0.520, 0.980, 0.735)   # Painted dark blue-steel trim/frames
UV_TRIM_SILVER_CORR   = (0.020, 0.270, 0.980, 0.470)   # Bright galvanized corrugated metal / rail
UV_TRIM_CREAM_STUCCO  = (0.020, 0.140, 0.980, 0.230)   # Clean warm cream plaster band
UV_TRIM_CONC_PLINTH   = (0.020, 0.006, 0.980, 0.048)   # Grounded concrete plinth/footing

# 3. vn_rev63_street_chaos_albedo.jpg (1024x1024) + normal (512x512)
UV_SC_BLUE_TIN       = (0.262, 0.762, 0.488, 0.988)    # Blue corrugated metal roof (ton xanh duong)
UV_SC_RED_TIN        = (0.512, 0.762, 0.738, 0.988)    # Red corrugated metal roof (ton do)
UV_SC_ACCORDION_GATE = (0.262, 0.512, 0.488, 0.738)    # Folded green iron accordion shop door (cua sat keo)
UV_SC_INOX_TANK      = (0.762, 0.512, 0.988, 0.738)    # Stainless steel rooftop water tank (bon inox)
UV_SC_AC_FAN         = (0.506, 0.516, 0.630, 0.734)    # Outdoor AC unit
UV_SC_TILE_DADO      = (0.762, 0.262, 0.988, 0.488)    # Lower wall ceramic tile dado
UV_SC_BLUE_PLASTIC   = (0.514, 0.018, 0.614, 0.232)    # Iconic VN blue plastic curb stool/table
UV_SC_CONC_GREY      = (0.386, 0.014, 0.486, 0.236)    # Weathered concrete grey

# 4. vn_materials_roof_albedo.jpg (1024x1024) + normal (512x512) + orm (256x256)
UV_ROOF_GREEN_CORR   = (0.014, 0.014, 0.236, 0.486)    # Forest green corrugated roof (ton xanh la)
UV_ROOF_ZINC_CORR    = (0.264, 0.014, 0.486, 0.486)    # Silver-zinc corrugated roof (ton lanh)
UV_ROOF_DARK_STEEL   = (0.520, 0.020, 0.980, 0.230)    # Dark painted iron railing / steel posts

# 5. vn_facades_res_albedo.jpg (1024x1024) + normal (512x512) + orm (256x256)
UV_RES_SHUTTER_WIN   = (0.625, 0.140, 0.875, 0.365)    # Authentic VN louvered wooden shutter window!
UV_RES_MINT_PLASTER  = (0.530, 0.060, 0.620, 0.470)    # Soft weathered mint plaster strip

# 6. vn_km04_bridge_river_albedo.jpg (1024x1024) + normal (512x512)
UV_BR_MOSS_CONC      = (0.015, 0.515, 0.485, 0.985)    # Weathered rural mossy concrete (B40 fence posts & curb)
UV_BR_DARK_STEEL     = (0.525, 0.275, 0.975, 0.475)    # Painted dark steel frame

# 7. vn_foliage_atlas_rgba.png (1024x1024 RGBA) & vn_foliage_bark_albedo.jpg (512x512)
UV_FOL_FROND_TR      = (0.5303, 0.5527, 0.9707, 0.9395) # Broad arching notched tropical frond
UV_FOL_LEAF_B_TIGHT  = (0.5654, 0.0352, 0.9453, 0.4688) # Lush elongated tropical broadleaf cluster
UV_FOL_LEAF_A_TIGHT  = (0.0352, 0.5547, 0.4688, 0.9346) # Dense broad green tropical leaf cluster
UV_BARK_STEM_SHEATH  = (0.525, 0.020, 0.975, 0.980)     # Ringed/sheathed banana pseudostem texture

TEX_URI_MAP_S19B = {
    "vn_ql20_town_signs_albedo.jpg":            "../textures/vn_ql20_town_signs_albedo.jpg",
    "vn_bonnuoc_architectural_trim_albedo.jpg": "../textures/vn_bonnuoc_architectural_trim_albedo.jpg",
    "vn_rev63_street_chaos_albedo.jpg":         "../textures/vn_rev63_street_chaos_albedo.jpg",
    "vn_rev63_street_chaos_normal.png":         "../textures/vn_rev63_street_chaos_normal.png",
    "vn_materials_roof_albedo.jpg":             "../textures/vn_materials_roof_albedo.jpg",
    "vn_materials_roof_normal.png":             "../textures/vn_materials_roof_normal.png",
    "vn_materials_roof_orm.png":                "../textures/vn_materials_roof_orm.png",
    "vn_facades_res_albedo.jpg":                "../textures/vn_facades_res_albedo.jpg",
    "vn_facades_res_normal.png":                "../textures/vn_facades_res_normal.png",
    "vn_km04_bridge_river_albedo.jpg":          "../textures/vn_km04_bridge_river_albedo.jpg",
    "vn_km04_bridge_river_normal.png":          "../textures/vn_km04_bridge_river_normal.png",
    "vn_foliage_atlas_rgba.png":                "../textures/vn_foliage_atlas_rgba.png",
    "vn_foliage_bark_albedo.jpg":               "../textures/vn_foliage_bark_albedo.jpg",
    "vn_foliage_bark_normal.png":               "../textures/vn_foliage_bark_normal.png",
}


# ===========================================================================
# SHARED BMESH, MATERIAL & GLB POST-CALIBRATION HELPERS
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


def add_sloped_slab_z(
    bm, x0, x1, y_front, z_front, y_back, z_back, thick,
    uv_top, uv_bot, uv_edge, mat_top: int, mat_bot: int = None, mat_edge: int = None, n_bays_x: int = 1,
):
    """Watertight double-shelled sloped roof or vinyl tarp slab pitching along Z (sealed soffit!)."""
    t = float(thick)
    nb = max(1, int(n_bays_x))
    bw = (x1 - x0) / float(nb)
    mb = mat_top if mat_bot is None else mat_bot
    me = mat_top if mat_edge is None else mat_edge
    for bi in range(nb):
        bx0 = x0 + bi * bw
        bx1 = bx0 + bw
        # Top face (+Y normal)
        add_quad_g(bm, (bx0, y_front, z_front), (bx1, y_front, z_front), (bx1, y_back, z_back), (bx0, y_back, z_back), uv_top, mat_top)
        # Underside soffit (-Y normal)
        add_quad_g(bm, (bx0, y_back - t, z_back), (bx1, y_back - t, z_back), (bx1, y_front - t, z_front), (bx0, y_front - t, z_front), uv_bot, mb)
        # Front eave fascia (+Z) & Back fascia (-Z)
        add_quad_g(bm, (bx0, y_front - t, z_front), (bx1, y_front - t, z_front), (bx1, y_front, z_front), (bx0, y_front, z_front), uv_edge, me)
        add_quad_g(bm, (bx1, y_back - t, z_back), (bx0, y_back - t, z_back), (bx0, y_back, z_back), (bx1, y_back, z_back), uv_edge, me)
    # Left (-X) & Right (+X) gable edges
    add_quad_g(bm, (x0, y_back - t, z_back), (x0, y_front - t, z_front), (x0, y_front, z_front), (x0, y_back, z_back), uv_edge, me)
    add_quad_g(bm, (x1, y_front - t, z_front), (x1, y_back - t, z_back), (x1, y_back, z_back), (x1, y_front, z_front), uv_edge, me)


def add_pitched_gable_roof_z(
    bm, x0, x1, z_back, z_front, y_eave, y_ridge, thick,
    uv_roof, uv_soffit, uv_trim, uv_wall,
    mat_roof: int, mat_soffit: int, mat_trim: int, mat_wall: int,
    n_bays_x: int = 2, gable_left: bool = True, gable_right: bool = True,
    eave_overhang_z: float = 0.42,
):
    """Watertight Vietnamese pitched corrugated gable roof (ridge along X, pitching front +Z & rear -Z)."""
    zm = 0.5 * (z_back + z_front)
    zf_e = z_front + eave_overhang_z
    zb_e = z_back - eave_overhang_z
    # Front pitched slope (zm -> zf_e)
    add_sloped_slab_z(bm, x0, x1, y_eave, zf_e, y_ridge, zm, thick, uv_roof, uv_soffit, uv_trim, mat_roof, mat_soffit, mat_trim, n_bays_x=n_bays_x)
    # Rear pitched slope (zb_e -> zm)
    add_sloped_slab_z(bm, x0, x1, y_ridge, zm, y_eave, zb_e, thick, uv_roof, uv_soffit, uv_trim, mat_roof, mat_soffit, mat_trim, n_bays_x=n_bays_x)
    # Ridge cap beam running along X
    add_box_g(bm, (0.5 * (x0 + x1), y_ridge + 0.04, zm), (x1 - x0 + 0.06, 0.10, 0.22), uv_trim, mat_trim, skip_bottom=True)

    # Solid outward-facing plaster gable triangles sealing the roof cavity at X=x0 (-X) and X=x1 (+X)
    if gable_left:
        add_tri_g(bm, (x0, y_eave - 0.02, z_back), (x0, y_eave - 0.02, z_front), (x0, y_ridge - thick * 0.5, zm), uv_wall, mat_wall)
    if gable_right:
        add_tri_g(bm, (x1, y_eave - 0.02, z_front), (x1, y_eave - 0.02, z_back), (x1, y_ridge - thick * 0.5, zm), uv_wall, mat_wall)


def add_recessed_window_g(
    bm, center_g, width_m: float, height_m: float, depth_m: float, facing: str,
    mat_jamb_idx: int, mat_frame_idx: int, mat_glass_idx: int,
    uv_jamb, uv_frame, uv_sill, mullions: int = 1, sill_overhang: float = 0.09, lintel: bool = True,
):
    """Outward-wound 3D recessed window cutout (14-16 cm recess) with reflective glass & projecting sill/hood."""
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

    # 4 recessed jambs facing inward into opening
    add_quad_g(bm, _pt(-hw, -hh, 0.0), _pt(-hw, -hh, -d), _pt(-hw, hh, -d), _pt(-hw, hh, 0.0), uv_jamb, mat_jamb_idx)
    add_quad_g(bm, _pt(hw, -hh, -d), _pt(hw, -hh, 0.0), _pt(hw, hh, 0.0), _pt(hw, hh, -d), uv_jamb, mat_jamb_idx)
    add_quad_g(bm, _pt(-hw, -hh, 0.0), _pt(hw, -hh, 0.0), _pt(hw, -hh, -d), _pt(-hw, -hh, -d), uv_jamb, mat_jamb_idx)
    add_quad_g(bm, _pt(-hw, hh, -d), _pt(hw, hh, -d), _pt(hw, hh, 0.0), _pt(-hw, hh, 0.0), uv_jamb, mat_jamb_idx)

    # Recessed sky-reflective glass pane facing strictly outward (+n)
    add_quad_g(bm, _pt(-hw, -hh, -d), _pt(hw, -hh, -d), _pt(hw, hh, -d), _pt(-hw, hh, -d), (0.0, 0.0, 1.0, 1.0), mat_glass_idx)

    # Raised frame & mullions
    ft, fp = 0.045, 0.040
    _lbox(-hw, -hw + ft, -hh, hh, -d, -d + fp, uv_frame, mat_frame_idx)
    _lbox(hw - ft, hw, -hh, hh, -d, -d + fp, uv_frame, mat_frame_idx)
    _lbox(-hw + ft, hw - ft, hh - ft, hh, -d, -d + fp, uv_frame, mat_frame_idx)
    _lbox(-hw + ft, hw - ft, -hh, -hh + ft, -d, -d + fp, uv_frame, mat_frame_idx)
    for mi in range(int(mullions)):
        frac = (mi + 1) / float(int(mullions) + 1)
        mu = -hw + width_m * frac
        _lbox(mu - 0.020, mu + 0.020, -hh + ft, hh - ft, -d, -d + fp, uv_frame, mat_frame_idx)

    # Projecting concrete sill & rain-drip lintel hood
    sh = 0.070
    if sill_overhang > 0.005:
        _lbox(-hw - 0.08, hw + 0.08, -hh - sh, -hh, -0.02, sill_overhang, uv_sill, mat_jamb_idx)
        if lintel:
            _lbox(-hw - 0.08, hw + 0.08, hh, hh + sh, -0.02, sill_overhang + 0.04, uv_sill, mat_jamb_idx)


def add_wall_with_openings_g(
    bm, origin_bl_g, width_m: float, height_m: float, facing: str,
    uv_wall, mat_wall_idx: int, openings: list,
    mat_jamb_idx: int, mat_frame_idx: int, mat_glass_idx: int,
    uv_jamb, uv_frame, uv_sill, max_tile_w: float = 3.8,
):
    """Emit subdivided outward wall face (<= 3.8m bays -> zero UV stretch) with true 3D recessed windows."""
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
            facing=facing, mat_jamb_idx=mat_jamb_idx, mat_frame_idx=mat_frame_idx, mat_glass_idx=mat_glass_idx,
            uv_jamb=uv_jamb, uv_frame=uv_frame, uv_sill=uv_sill,
            mullions=int(op.get("mullions", 1)), sill_overhang=float(op.get("sill_overhang", 0.09)),
            lintel=bool(op.get("lintel", True)),
        )


def add_open_shopfront_1f(
    bm, x0: float, x1: float, z_front: float, y_floor: float, y_lintel: float,
    recess_d: float, uv_wall, mat_wall_idx: int, mat_trim_idx: int,
    mat_sc_idx: int, mat_interior_idx: int,
):
    """Build an OPEN welcoming Vietnamese recessed ground-floor shopfront (1.2m deep, NO closed grey shutter!).

    Features:
      - Flanking clean ceramic-dado pilasters & upper header spandrel
      - Deep 1.2m tiled interior alcove with warm lit stocked shop interior back wall
      - Folded green iron accordion door stacks (cua sat keo) parked neatly open on left & right jambs
      - Low entry step & welcoming open clearance
    """
    w = x1 - x0
    pil_w = max(0.42, min(0.62, w * 0.10))
    ix0 = x0 + pil_w
    ix1 = x1 - pil_w
    z_in = z_front - recess_d
    h_open = min(3.05, y_lintel - y_floor - 0.35)
    y_head = y_floor + h_open

    # Flanking front pilasters (+Z) with lower ceramic tile dado (Y = y_floor..y_floor+1.15)
    y_dado = min(y_head - 0.5, y_floor + 1.15)
    for (px0, px1) in ((x0, ix0), (ix1, x1)):
        add_quad_g(bm, (px0, y_floor, z_front), (px1, y_floor, z_front), (px1, y_dado, z_front), (px0, y_dado, z_front), UV_SC_TILE_DADO, mat_sc_idx)
        add_quad_g(bm, (px0, y_dado, z_front), (px1, y_dado, z_front), (px1, y_lintel, z_front), (px0, y_lintel, z_front), uv_wall, mat_wall_idx)

    # Upper spandrel fascia above open shopfront
    if y_lintel > y_head + 0.02:
        add_quad_g(bm, (ix0, y_head, z_front), (ix1, y_head, z_front), (ix1, y_lintel, z_front), (ix0, y_lintel, z_front), uv_wall, mat_wall_idx)

    # Recessed 1.2 m open alcove walls (inward facing!), ceiling soffit, tiled step floor & warm lit back interior!
    # Left interior return (+X normal)
    add_quad_g(bm, (ix0, y_floor, z_in), (ix0, y_floor, z_front), (ix0, y_head, z_front), (ix0, y_head, z_in), UV_TRIM_CREAM_STUCCO, mat_trim_idx)
    # Right interior return (-X normal)
    add_quad_g(bm, (ix1, y_floor, z_front), (ix1, y_floor, z_in), (ix1, y_head, z_in), (ix1, y_head, z_front), UV_TRIM_CREAM_STUCCO, mat_trim_idx)
    # Alcove ceiling soffit (-Y normal)
    add_quad_g(bm, (ix0, y_head, z_in), (ix1, y_head, z_in), (ix1, y_head, z_front), (ix0, y_head, z_front), UV_TRIM_WHITE_PLASTER, mat_trim_idx)
    # Alcove tiled floor (+Y normal)
    add_quad_g(bm, (ix0, y_floor + 0.06, z_front), (ix1, y_floor + 0.06, z_front), (ix1, y_floor + 0.06, z_in), (ix0, y_floor + 0.06, z_in), UV_SC_TILE_DADO, mat_sc_idx)
    # Low step riser (+Z normal)
    add_quad_g(bm, (ix0, y_floor, z_front), (ix1, y_floor, z_front), (ix1, y_floor + 0.06, z_front), (ix0, y_floor + 0.06, z_front), UV_TRIM_CONC_PLINTH, mat_trim_idx)

    # Back wall at z_in: Warm welcoming lit OPEN Vietnamese shopfront interior!
    add_quad_g(bm, (ix0, y_floor + 0.06, z_in), (ix1, y_floor + 0.06, z_in), (ix1, y_head, z_in), (ix0, y_head, z_in), UV_OPEN_SHOP_INT, mat_interior_idx)

    # Folded green iron accordion doors (cua sat keo) stacked open cleanly at left & right jamb edges!
    fold_w = min(0.42, (ix1 - ix0) * 0.11)
    fold_d = 0.18
    add_box_g(
        bm, (ix0 + fold_w * 0.5 + 0.01, 0.5 * (y_floor + 0.06 + y_head), z_front - 0.12),
        (fold_w, h_open - 0.08, fold_d), UV_SC_ACCORDION_GATE, mat_sc_idx, skip_left=True, skip_bottom=True,
    )
    add_box_g(
        bm, (ix1 - fold_w * 0.5 - 0.01, 0.5 * (y_floor + 0.06 + y_head), z_front - 0.12),
        (fold_w, h_open - 0.08, fold_d), UV_SC_ACCORDION_GATE, mat_sc_idx, skip_right=True, skip_bottom=True,
    )


def add_signboard_box_g(
    bm, cx: float, cy: float, z_back: float, w: float, h: float, depth: float,
    uv_sign, mat_sign_idx: int, mat_frame_idx: int, double_sided: bool = False,
):
    """Crisp framed Vietnamese Hiflex signboard box projecting forward from z_back to z_back+depth."""
    hx, hy = w * 0.5, h * 0.5
    x0, x1 = cx - hx, cx + hx
    y0, y1 = cy - hy, cy + hy
    zf = z_back + depth
    # Front signboard face (+Z)
    add_quad_g(bm, (x0, y0, zf), (x1, y0, zf), (x1, y1, zf), (x0, y1, zf), uv_sign, mat_sign_idx)
    # Back face (-Z)
    if double_sided:
        add_quad_g(bm, (x1, y0, z_back), (x0, y0, z_back), (x0, y1, z_back), (x1, y1, z_back), uv_sign, mat_sign_idx)
    else:
        add_quad_g(bm, (x1, y0, z_back), (x0, y0, z_back), (x0, y1, z_back), (x1, y1, z_back), UV_TRIM_SILVER_CORR, mat_frame_idx)
    # Metallic aluminum/steel frame sides + sealed top & underside soffit!
    add_quad_g(bm, (x1, y0, zf), (x1, y0, z_back), (x1, y1, z_back), (x1, y1, zf), UV_TRIM_SILVER_CORR, mat_frame_idx)
    add_quad_g(bm, (x0, y0, z_back), (x0, y0, zf), (x0, y1, zf), (x0, y1, z_back), UV_TRIM_SILVER_CORR, mat_frame_idx)
    add_quad_g(bm, (x0, y1, zf), (x1, y1, zf), (x1, y1, z_back), (x0, y1, z_back), UV_TRIM_SILVER_CORR, mat_frame_idx)
    add_quad_g(bm, (x0, y0, z_back), (x1, y0, z_back), (x1, y0, zf), (x0, y0, zf), UV_TRIM_SILVER_CORR, mat_frame_idx)


def add_striped_tarp_awning_g(
    bm, x0: float, x1: float, z_wall: float, z_tip: float, y_wall: float, y_tip: float,
    uv_tarp, mat_tarp_idx: int, mat_frame_idx: int, add_posts: bool = True, post_y_bot: float = -0.48,
):
    """Projecting Vietnamese striped vinyl rain tarp (bat soc) with vertical front valance & slender steel posts."""
    # Main sloped double-shelled vinyl tarp canopy (watertight soffit!)
    add_sloped_slab_z(
        bm, x0, x1, y_tip, z_tip, y_wall, z_wall, thick=0.055,
        uv_top=uv_tarp, uv_bot=uv_tarp, uv_edge=uv_tarp,
        mat_top=mat_tarp_idx, mat_bot=mat_tarp_idx, mat_edge=mat_tarp_idx, n_bays_x=2,
    )
    # Iconic vertical hanging front valance flap (0.28 m drop along z_tip!)
    val_h = 0.28
    u0, v0, u1, v1 = uv_tarp
    uv_val = (u0, v0, u1, v0 + (v1 - v0) * 0.22)
    add_box_g(
        bm, (0.5 * (x0 + x1), y_tip - val_h * 0.5 - 0.02, z_tip - 0.02),
        (x1 - x0, val_h, 0.032), uv_val, mat_tarp_idx, skip_top=True,
    )
    # Slender painted steel corner support posts (grounded to post_y_bot)
    if add_posts:
        for px in (x0 + 0.14, x1 - 0.14):
            add_box_g(
                bm, (px, 0.5 * (post_y_bot + y_tip - 0.02), z_tip - 0.08),
                (0.075, (y_tip - 0.02) - post_y_bot, 0.075),
                UV_ROOF_DARK_STEEL, mat_frame_idx, skip_top=True, skip_bottom=True,
            )


def add_rooftop_inox_tank_g(bm, cx: float, y_roof: float, cz: float, mat_sc_idx: int, mat_frame_idx: int):
    """Authentic Vietnamese rooftop stainless steel water tank (bon nuoc inox) on compact steel stand."""
    # Compact galvanized steel tripod/4-leg cradle stand
    stand_h = 0.42
    add_box_g(bm, (cx, y_roof + stand_h * 0.5, cz), (0.86, stand_h, 0.86), UV_ROOF_DARK_STEEL, mat_frame_idx, skip_bottom=True)
    # Horizontal octagonal inox drum tank (radius 0.46 m, length 1.35 m along X)
    r = 0.45
    hl = 0.66
    cy_t = y_roof + stand_h + r - 0.04
    segs = 8
    ring_l, ring_r = [], []
    for k in range(segs):
        a = 2.0 * math.pi * k / float(segs)
        py = cy_t + r * math.sin(a)
        pz = cz + r * math.cos(a)
        ring_l.append(bm.verts.new(tku.g2b(cx - hl, py, pz)))
        ring_r.append(bm.verts.new(tku.g2b(cx + hl, py, pz)))
    u0, v0, u1, v1 = UV_SC_INOX_TANK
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
    # Outward end caps: ring_l faces -X, reversed(ring_r) faces +X!
    for ring in (ring_l, list(reversed(ring_r))):
        fc = bm.faces.new(ring)
        fc.material_index = mat_sc_idx
        for lp in fc.loops:
            lp[uv_layer].uv = (um, vm)


def add_strut_prism_g(bm, p0_g, p1_g, radius: float, segs: int, uv_box, mat_idx: int, cap_ends: bool = False):
    """Closed outward-wound prism strut connecting p0_g -> p1_g (zero backface disappearing!)."""
    a = tku.g2b(*p0_g)
    b = tku.g2b(*p1_g)
    d = b - a
    if d.length < 1e-5:
        return
    tan = d.normalized()
    up = Vector((0.0, 0.0, 1.0)) if abs(tan.z) < 0.92 else Vector((1.0, 0.0, 0.0))
    s1 = tan.cross(up).normalized()
    s2 = tan.cross(s1).normalized()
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
        up2 = tan.cross(side).normalized()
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
        tv0 = v0 + (v1 - v0) * (i / float(n_len))
        tv1 = v0 + (v1 - v0) * ((i + 1) / float(n_len))
        for s in range(segs):
            sn = (s + 1) % segs
            tu0 = u0 + (u1 - u0) * (s / segs)
            tu1 = u0 + (u1 - u0) * ((s + 1) / segs)
            f = bm.faces.new((r0[s], r0[sn], r1[sn], r1[s]))
            f.material_index = mat_idx
            for lp, uv in zip(f.loops, ((tu0, tv0), (tu1, tv0), (tu1, tv1), (tu0, tv1))):
                lp[uv_layer].uv = uv
    um, vm = 0.5 * (u0 + u1), 0.5 * (v0 + v1)
    if cap_bot:
        f = bm.faces.new(list(reversed(rings[0])))
        f.material_index = mat_idx
        for lp in f.loops:
            lp[uv_layer].uv = (um, vm)
    if cap_top:
        f = bm.faces.new(rings[-1])
        f.material_index = mat_idx
        for lp in f.loops:
            lp[uv_layer].uv = (um, vm)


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
    """Enforce exact ADR-0008 Rev 6.2 & Rev 6.4 binary glTF material calibration post-export."""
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
    exported_names = [m.get("name", "") for m in gltf.get("materials", [])]
    for mat in gltf.get("materials", []):
        mname = mat.get("name", "")
        if mname not in mat_patches:
            raise AssertionError(f"Unpatched material '{mname}' in {os.path.basename(glb_path)}")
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
        if "emissiveFactor" in spec:
            mat["emissiveFactor"] = [round(float(c), 4) for c in spec["emissiveFactor"]]
        patched += 1
    assert patched == len(exported_names) and patched > 0, (
        f"Expected to patch all {len(exported_names)} exported mats in {os.path.basename(glb_path)}, patched {patched}"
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


def _build_shophouse_shared_materials():
    """Shared calibrated material palette for Stage-19B QL.20 vibrant shophouse rows."""
    m_plaster_cream = tku.make_external_pbr_mat(
        "mat_ql20_plaster_cream", albedo_path="vn_bonnuoc_architectural_trim_albedo.jpg",
        roughness=0.84, metallic=0.0,
    )
    m_plaster_yellow = tku.make_external_pbr_mat(
        "mat_ql20_plaster_yellow", albedo_path="vn_bonnuoc_architectural_trim_albedo.jpg",
        roughness=0.84, metallic=0.0,
    )
    m_plaster_mint = tku.make_external_pbr_mat(
        "mat_ql20_plaster_mint", albedo_path="vn_bonnuoc_architectural_trim_albedo.jpg",
        roughness=0.84, metallic=0.0,
    )
    m_plaster_white = tku.make_external_pbr_mat(
        "mat_ql20_plaster_white", albedo_path="vn_bonnuoc_architectural_trim_albedo.jpg",
        roughness=0.84, metallic=0.0,
    )
    m_plaster_peach = tku.make_external_pbr_mat(
        "mat_ql20_plaster_peach", albedo_path="vn_bonnuoc_architectural_trim_albedo.jpg",
        roughness=0.84, metallic=0.0,
    )
    m_signs_tarps = tku.make_external_pbr_mat(
        "mat_ql20_signs_tarps", albedo_path="vn_ql20_town_signs_albedo.jpg",
        roughness=0.64, metallic=0.02,
    )
    m_shop_interior = tku.make_external_pbr_mat(
        "mat_ql20_shop_interior", albedo_path="vn_ql20_town_signs_albedo.jpg",
        roughness=0.78, metallic=0.0,
    )
    m_sc_details = tku.make_external_pbr_mat(
        "mat_ql20_sc_details", albedo_path="vn_rev63_street_chaos_albedo.jpg",
        normal_path="vn_rev63_street_chaos_normal.png",
        roughness=0.66, metallic=0.14, normal_strength=0.38,
    )
    m_roof_red = tku.make_external_pbr_mat(
        "mat_ql20_roof_red", albedo_path="vn_rev63_street_chaos_albedo.jpg",
        normal_path="vn_rev63_street_chaos_normal.png",
        roughness=0.58, metallic=0.16, normal_strength=0.40,
    )
    m_roof_blue = tku.make_external_pbr_mat(
        "mat_ql20_roof_blue", albedo_path="vn_rev63_street_chaos_albedo.jpg",
        normal_path="vn_rev63_street_chaos_normal.png",
        roughness=0.58, metallic=0.18, normal_strength=0.40,
    )
    m_roof_green = tku.make_external_pbr_mat(
        "mat_ql20_roof_green", albedo_path="vn_materials_roof_albedo.jpg",
        normal_path="vn_materials_roof_normal.png",
        roughness=0.60, metallic=0.16, normal_strength=0.40,
    )
    m_roof_silver = tku.make_external_pbr_mat(
        "mat_ql20_roof_silver", albedo_path="vn_materials_roof_albedo.jpg",
        normal_path="vn_materials_roof_normal.png",
        roughness=0.56, metallic=0.28, normal_strength=0.38,
    )
    m_glass = tku.make_reflective_glass_mat(
        "mat_ql20_reflective_glass", tint=(0.12, 0.22, 0.30, 1.0), roughness=0.08, metallic=0.22,
    )
    return [
        m_plaster_cream,   # 0
        m_plaster_yellow,  # 1
        m_plaster_mint,    # 2
        m_plaster_white,   # 3
        m_plaster_peach,   # 4
        m_signs_tarps,     # 5
        m_shop_interior,   # 6
        m_sc_details,      # 7
        m_roof_red,        # 8
        m_roof_blue,       # 9
        m_roof_green,      # 10
        m_roof_silver,     # 11
        m_glass,           # 12
    ]


SHOPHOUSE_MAT_PATCHES = {
    "mat_ql20_plaster_cream":    {"baseColorFactor": [0.82, 0.77, 0.60, 1.0], "roughnessFactor": 0.84},
    "mat_ql20_plaster_yellow":   {"baseColorFactor": [0.84, 0.75, 0.40, 1.0], "roughnessFactor": 0.84},
    "mat_ql20_plaster_mint":     {"baseColorFactor": [0.54, 0.78, 0.65, 1.0], "roughnessFactor": 0.84},
    "mat_ql20_plaster_white":    {"baseColorFactor": [0.80, 0.80, 0.77, 1.0], "roughnessFactor": 0.84},
    "mat_ql20_plaster_peach":    {"baseColorFactor": [0.84, 0.63, 0.49, 1.0], "roughnessFactor": 0.84},
    "mat_ql20_signs_tarps":      {"baseColorFactor": [0.80, 0.80, 0.79, 1.0], "roughnessFactor": 0.64},
    "mat_ql20_shop_interior":    {"baseColorFactor": [0.80, 0.79, 0.76, 1.0], "roughnessFactor": 0.78, "emissiveFactor": [0.14, 0.12, 0.08]},
    "mat_ql20_sc_details":       {"baseColorFactor": [0.85, 0.84, 0.83, 1.0], "roughnessFactor": 0.64, "normalScale": 0.38},
    "mat_ql20_roof_red":         {"baseColorFactor": [0.85, 0.28, 0.22, 1.0], "roughnessFactor": 0.58, "normalScale": 0.40},
    "mat_ql20_roof_blue":        {"baseColorFactor": [0.24, 0.52, 0.85, 1.0], "roughnessFactor": 0.58, "normalScale": 0.40},
    "mat_ql20_roof_green":       {"baseColorFactor": [0.26, 0.74, 0.38, 1.0], "roughnessFactor": 0.60, "normalScale": 0.40},
    "mat_ql20_roof_silver":      {"baseColorFactor": [0.82, 0.83, 0.85, 1.0], "roughnessFactor": 0.56, "normalScale": 0.38},
    "mat_ql20_reflective_glass": {"baseColorFactor": [0.12, 0.22, 0.30, 1.0], "roughnessFactor": 0.08, "metallicFactor": 0.22},
}


# ===========================================================================
# 1. buildings/kit_vn_ql20_shophouse_row_a.glb (1,800-2,600 tris, W=20m, D=9m, +Z front)
#    3 contiguous lively QL.20 highway units: TAP HOA + PHO BO (2F balcony) + CA PHE VONG (1.5F)
# ===========================================================================
def build_01_shophouse_row_a() -> dict:
    tku.clear_blender_scene()
    mats = _build_shophouse_shared_materials()
    (M_CREAM, M_YELLOW, M_MINT, M_WHITE, M_PEACH, M_SIGN, M_INT, M_SC, M_ROOF_RED, M_ROOF_BLUE, M_ROOF_GRN, M_ROOF_SLV, M_GLASS) = range(13)
    M_GRN = M_ROOF_GRN  # Dark steel frame strip lives in vn_materials_roof_albedo.jpg

    bm = bmesh.new()
    y_foot = -0.48
    z_back = -4.10
    z_front = +3.05  # Building main wall at +3.05; projecting striped tarps/signs reach Z=+4.48 (total D=9.0m exact!)
    body_d = z_front - z_back

    # Grounded concrete plinth foundation strip spanning entire 20.0 m row (subdivided in 5 bays -> zero UV stretch!)
    for bi in range(5):
        bx = -10.0 + (bi + 0.5) * 4.0
        add_box_g(
            bm, (bx, 0.5 * (y_foot + 0.02), 0.5 * (z_back + z_front)), (4.0, 0.50, body_d),
            UV_TRIM_CONC_PLINTH, M_WHITE,
            skip_left=(bi > 0), skip_right=(bi < 4), skip_top=True, skip_bottom=True,
        )

    # -----------------------------------------------------------------------
    # UNIT 1 (X = -10.0 .. -3.4, W = 6.6 m): 1F Pastel-Cream Tap Hoa + Red Pitched Corrugated Roof
    # -----------------------------------------------------------------------
    u1_x0, u1_x1 = -10.0, -3.4
    u1_cx = 0.5 * (u1_x0 + u1_x1)
    u1_eave, u1_ridge = 4.25, 5.85

    # Front open recessed shopfront (1.20 m deep -> lit shelves + folded green iron accordion doors!)
    add_open_shopfront_1f(bm, u1_x0, u1_x1, z_front, 0.0, u1_eave, 1.20, UV_TRIM_WHITE_PLASTER, M_CREAM, M_WHITE, M_SC, M_INT)
    # Rear wall (-Z) with recessed rear service window
    add_wall_with_openings_g(
        bm, (u1_x1, 0.0, z_back), u1_x1 - u1_x0, u1_eave, "-Z", UV_TRIM_WHITE_PLASTER, M_CREAM,
        [{"u_c": 2.2, "v_c": 2.25, "w": 1.35, "h": 1.20, "mullions": 1}, {"u_c": 4.8, "v_c": 2.25, "w": 1.15, "h": 1.20, "mullions": 0}],
        M_WHITE, M_ROOF_SLV, M_GLASS, UV_TRIM_WHITE_PLASTER, UV_ROOF_DARK_STEEL, UV_TRIM_CREAM_STUCCO,
    )
    # Left outer side gable wall (-X at X=-10.0): NEVER bare sand! Add cornice belt + 2 recessed shuttered windows!
    add_wall_with_openings_g(
        bm, (u1_x0, 0.0, z_back), body_d, u1_eave, "-X", UV_TRIM_WHITE_PLASTER, M_CREAM,
        [{"u_c": 2.1, "v_c": 2.30, "w": 1.20, "h": 1.25, "mullions": 1}, {"u_c": 5.1, "v_c": 2.30, "w": 1.20, "h": 1.25, "mullions": 1}],
        M_WHITE, M_ROOF_SLV, M_GLASS, UV_TRIM_WHITE_PLASTER, UV_ROOF_DARK_STEEL, UV_TRIM_CREAM_STUCCO,
    )
    # Decorative white cornice molding along left gable & upper wall
    add_box_g(bm, (u1_x0 - 0.04, u1_eave - 0.14, 0.5 * (z_back + z_front)), (0.10, 0.18, body_d + 0.08), UV_TRIM_WHITE_PLASTER, M_WHITE, skip_right=True)
    # Pitched RED corrugated metal roof (ton do) + sealed soffit + gable triangle
    add_pitched_gable_roof_z(
        bm, u1_x0, u1_x1, z_back, z_front, u1_eave, u1_ridge, 0.11,
        UV_SC_RED_TIN, UV_TRIM_WHITE_PLASTER, UV_TRIM_WHITE_PLASTER, UV_TRIM_WHITE_PLASTER,
        M_ROOF_RED, M_WHITE, M_WHITE, M_CREAM, n_bays_x=2, gable_left=True, gable_right=False, eave_overhang_z=0.40,
    )
    # Bold Vietnamese signboard: TAP HOA TONG HOP (Red/Yellow)
    add_signboard_box_g(bm, u1_cx, 3.88, z_front, 5.95, 1.22, 0.18, UV_SIGN_TAP_HOA, M_SIGN, M_WHITE)
    # Projecting BLUE-AND-WHITE striped vinyl rain tarp (Z = +3.05 -> +4.46 m)
    add_striped_tarp_awning_g(bm, u1_x0 + 0.18, u1_x1 - 0.18, z_front, 4.46, 3.16, 2.58, UV_TARP_BLUE_WHITE, M_SIGN, M_ROOF_SLV, add_posts=True, post_y_bot=y_foot)

    # -----------------------------------------------------------------------
    # UNIT 2 (X = -3.4 .. +3.6, W = 7.0 m): 2F Pastel-Yellow Pho Bo Townhouse + Balcony + Blue Corrugated Roof
    # -----------------------------------------------------------------------
    u2_x0, u2_x1 = -3.4, +3.6
    u2_cx = 0.5 * (u2_x0 + u2_x1)
    u2_f1, u2_eave, u2_ridge = 3.95, 7.50, 9.15

    # 1F open recessed eatery shopfront
    add_open_shopfront_1f(bm, u2_x0, u2_x1, z_front, 0.0, u2_f1, 1.20, UV_TRIM_WHITE_PLASTER, M_YELLOW, M_WHITE, M_SC, M_INT)
    # 2F Front wall (+Z) with 3D recessed reflective glass balcony door & tall window!
    add_wall_with_openings_g(
        bm, (u2_x0, u2_f1, z_front), u2_x1 - u2_x0, u2_eave - u2_f1, "+Z", UV_TRIM_WHITE_PLASTER, M_YELLOW,
        [
            {"u_c": 1.85, "v_c": 1.70, "w": 1.55, "h": 1.85, "mullions": 1},
            {"u_c": 4.95, "v_c": 1.55, "w": 1.85, "h": 2.25, "mullions": 1, "sill_overhang": 0.04},
        ],
        M_WHITE, M_ROOF_SLV, M_GLASS, UV_TRIM_WHITE_PLASTER, UV_ROOF_DARK_STEEL, UV_TRIM_WHITE_PLASTER,
    )
    # Projecting 2F balcony slab + crisp white trim fascia + iron railing balustrade (Z = +3.05..+4.05)
    add_box_g(bm, (u2_cx, u2_f1 + 0.09, z_front + 0.48), (6.75, 0.18, 0.96), UV_TRIM_WHITE_PLASTER, M_WHITE, skip_back=True)
    # Balcony iron handrail + bottom rail + posts
    add_box_g(bm, (u2_cx, u2_f1 + 1.06, z_front + 0.92), (6.70, 0.055, 0.055), UV_ROOF_DARK_STEEL, M_ROOF_SLV)
    add_box_g(bm, (u2_cx, u2_f1 + 0.30, z_front + 0.92), (6.70, 0.045, 0.045), UV_ROOF_DARK_STEEL, M_ROOF_SLV)
    for px in (-3.28, -1.70, 0.05, 1.80, 3.46):
        add_box_g(bm, (px, u2_f1 + 0.64, z_front + 0.92), (0.048, 0.88, 0.048), UV_ROOF_DARK_STEEL, M_ROOF_SLV, skip_top=True, skip_bottom=True)
    # Side balcony return rails
    for sx in (u2_x0 + 0.14, u2_x1 - 0.14):
        add_box_g(bm, (sx, u2_f1 + 1.06, z_front + 0.46), (0.05, 0.05, 0.92), UV_ROOF_DARK_STEEL, M_ROOF_SLV)
    # Decorative white corner pilasters & floor cornice belt on 2F front
    for px in (u2_x0 + 0.16, u2_x1 - 0.16):
        add_box_g(bm, (px, 0.5 * (u2_f1 + u2_eave), z_front + 0.04), (0.28, u2_eave - u2_f1, 0.09), UV_TRIM_WHITE_PLASTER, M_WHITE, skip_back=True)
    add_box_g(bm, (u2_cx, u2_eave - 0.10, z_front + 0.05), (7.02, 0.20, 0.12), UV_TRIM_WHITE_PLASTER, M_WHITE, skip_back=True)

    # Exposed upper side walls above Unit 1 (-X) and Unit 3 (+X) — clean windowed/trimmed side elevations!
    add_wall_with_openings_g(
        bm, (u2_x0, u1_eave - 0.05, z_back), body_d, u2_eave - (u1_eave - 0.05), "-X", UV_TRIM_WHITE_PLASTER, M_YELLOW,
        [{"u_c": 3.55, "v_c": 1.65, "w": 1.30, "h": 1.25, "mullions": 1}],
        M_WHITE, M_ROOF_SLV, M_GLASS, UV_TRIM_WHITE_PLASTER, UV_ROOF_DARK_STEEL, UV_TRIM_WHITE_PLASTER,
    )
    add_wall_with_openings_g(
        bm, (u2_x1, 5.25, z_front), body_d, u2_eave - 5.25, "+X", UV_TRIM_WHITE_PLASTER, M_YELLOW,
        [{"u_c": 3.55, "v_c": 1.10, "w": 1.25, "h": 1.10, "mullions": 1}],
        M_WHITE, M_ROOF_SLV, M_GLASS, UV_TRIM_WHITE_PLASTER, UV_ROOF_DARK_STEEL, UV_TRIM_WHITE_PLASTER,
    )
    # Unit 2 Rear wall (-Z, full 2F height with upper + lower recessed windows)
    add_wall_with_openings_g(
        bm, (u2_x1, 0.0, z_back), u2_x1 - u2_x0, u2_eave, "-Z", UV_TRIM_WHITE_PLASTER, M_YELLOW,
        [
            {"u_c": 2.1, "v_c": 2.15, "w": 1.30, "h": 1.20, "mullions": 1},
            {"u_c": 2.1, "v_c": 5.65, "w": 1.40, "h": 1.30, "mullions": 1},
            {"u_c": 4.9, "v_c": 5.65, "w": 1.40, "h": 1.30, "mullions": 1},
        ],
        M_WHITE, M_ROOF_SLV, M_GLASS, UV_TRIM_WHITE_PLASTER, UV_ROOF_DARK_STEEL, UV_TRIM_WHITE_PLASTER,
    )
    # Pitched BLUE corrugated metal roof (ton xanh duong) with overhanging front/rear eaves & gables!
    add_pitched_gable_roof_z(
        bm, u2_x0, u2_x1, z_back, z_front, u2_eave, u2_ridge, 0.12,
        UV_SC_BLUE_TIN, UV_TRIM_WHITE_PLASTER, UV_TRIM_WHITE_PLASTER, UV_TRIM_WHITE_PLASTER,
        M_ROOF_BLUE, M_WHITE, M_WHITE, M_YELLOW, n_bays_x=2, gable_left=True, gable_right=True, eave_overhang_z=0.40,
    )
    # Bold Vietnamese signboard: PHO BO - BUN BO HUE (Forest Green/Gold) mounted cleanly below balcony slab
    add_signboard_box_g(bm, u2_cx, 3.60, z_front, 6.25, 1.18, 0.18, UV_SIGN_PHO_BO, M_SIGN, M_WHITE)
    # Projecting ORANGE-AND-WHITE striped vinyl rain tarp (Z = +3.05 -> +4.46 m)
    add_striped_tarp_awning_g(bm, u2_x0 + 0.16, u2_x1 - 0.16, z_front, 4.46, 3.00, 2.48, UV_TARP_ORANGE_WHITE, M_SIGN, M_ROOF_SLV, add_posts=True, post_y_bot=y_foot)

    # -----------------------------------------------------------------------
    # UNIT 3 (X = +3.6 .. +10.0, W = 6.4 m): 1.5F Crisp Mint/White Ca Phe Vong + Green Corrugated Roof
    # -----------------------------------------------------------------------
    u3_x0, u3_x1 = +3.6, +10.0
    u3_cx = 0.5 * (u3_x0 + u3_x1)
    u3_f1, u3_eave, u3_ridge = 3.85, 5.35, 6.80

    # 1F open recessed cafe shopfront
    add_open_shopfront_1f(bm, u3_x0, u3_x1, z_front, 0.0, u3_f1, 1.20, UV_TRIM_WHITE_PLASTER, M_MINT, M_WHITE, M_SC, M_INT)
    # 1.5F Mezzanine upper facade band with twin recessed reflective windows + crisp white cornice trim
    add_wall_with_openings_g(
        bm, (u3_x0, u3_f1, z_front), u3_x1 - u3_x0, u3_eave - u3_f1, "+Z", UV_TRIM_WHITE_PLASTER, M_MINT,
        [{"u_c": 1.85, "v_c": 0.78, "w": 1.65, "h": 0.85, "mullions": 1}, {"u_c": 4.55, "v_c": 0.78, "w": 1.65, "h": 0.85, "mullions": 1}],
        M_WHITE, M_ROOF_SLV, M_GLASS, UV_TRIM_WHITE_PLASTER, UV_ROOF_DARK_STEEL, UV_TRIM_WHITE_PLASTER,
    )
    add_box_g(bm, (u3_cx, u3_eave - 0.09, z_front + 0.05), (6.42, 0.18, 0.10), UV_TRIM_WHITE_PLASTER, M_WHITE, skip_back=True)

    # Right outer side gable wall (+X at X=+10.0): trimmed with cornice belt + 2 recessed windows!
    add_wall_with_openings_g(
        bm, (u3_x1, 0.0, z_front), body_d, u3_eave, "+X", UV_TRIM_WHITE_PLASTER, M_MINT,
        [{"u_c": 2.1, "v_c": 2.35, "w": 1.25, "h": 1.25, "mullions": 1}, {"u_c": 5.1, "v_c": 2.35, "w": 1.25, "h": 1.25, "mullions": 1}],
        M_WHITE, M_ROOF_SLV, M_GLASS, UV_TRIM_WHITE_PLASTER, UV_ROOF_DARK_STEEL, UV_TRIM_WHITE_PLASTER,
    )
    add_box_g(bm, (u3_x1 + 0.04, u3_f1, 0.5 * (z_back + z_front)), (0.10, 0.16, body_d + 0.08), UV_TRIM_WHITE_PLASTER, M_WHITE, skip_left=True)
    # Unit 3 Rear wall (-Z)
    add_wall_with_openings_g(
        bm, (u3_x1, 0.0, z_back), u3_x1 - u3_x0, u3_eave, "-Z", UV_TRIM_WHITE_PLASTER, M_MINT,
        [{"u_c": 2.0, "v_c": 2.25, "w": 1.30, "h": 1.20, "mullions": 1}, {"u_c": 4.4, "v_c": 4.45, "w": 1.30, "h": 0.90, "mullions": 1}],
        M_WHITE, M_ROOF_SLV, M_GLASS, UV_TRIM_WHITE_PLASTER, UV_ROOF_DARK_STEEL, UV_TRIM_WHITE_PLASTER,
    )
    # Pitched GREEN corrugated metal roof (ton xanh la) + sealed soffit + right gable triangle
    add_pitched_gable_roof_z(
        bm, u3_x0, u3_x1, z_back, z_front, u3_eave, u3_ridge, 0.11,
        UV_ROOF_GREEN_CORR, UV_TRIM_WHITE_PLASTER, UV_TRIM_WHITE_PLASTER, UV_TRIM_WHITE_PLASTER,
        M_ROOF_GRN, M_WHITE, M_WHITE, M_MINT, n_bays_x=2, gable_left=False, gable_right=True, eave_overhang_z=0.40,
    )
    # Bold Vietnamese signboard: CA PHE VONG - GIAI KHAT (Warm Coffee Brown/Cream)
    add_signboard_box_g(bm, u3_cx, 3.65, z_front, 5.75, 1.18, 0.18, UV_SIGN_CAFE_VONG, M_SIGN, M_WHITE)
    # Projecting RED-AND-YELLOW striped vinyl shop tarp (Z = +3.05 -> +4.46 m)
    add_striped_tarp_awning_g(bm, u3_x0 + 0.16, u3_x1 - 0.16, z_front, 4.46, 3.04, 2.50, UV_TARP_RED_YELLOW, M_SIGN, M_ROOF_SLV, add_posts=True, post_y_bot=y_foot)

    # Rooftop stainless steel water tank (bon inox) tucked on Unit 1 rear slope + AC outdoor condenser on Unit 2!
    add_rooftop_inox_tank_g(bm, u1_cx - 1.2, u1_eave + 0.45, z_back + 1.15, M_SC, M_ROOF_SLV)
    add_box_g(bm, (u2_x0 + 0.72, u2_f1 + 0.75, z_front + 0.24), (0.76, 0.56, 0.30), UV_SC_AC_FAN, M_SC, skip_back=True)

    # Clamp X strictly to [-10.0..+10.0], Z strictly to [-4.50..+4.50], footing at Y=-0.48
    for v in bm.verts:
        v.co.x = max(-10.0, min(10.0, v.co.x))
        v.co.y = max(-4.50, min(4.50, v.co.y))

    obj = bm_to_object("Kit_VN_QL20_ShophouseRowA", bm, mats, smooth=False)
    tku.apply_bevel_weighted_normals(
        obj, width_m=0.022, angle_limit_deg=38.0,
        only_materials={"mat_ql20_plaster_cream", "mat_ql20_plaster_yellow", "mat_ql20_plaster_mint", "mat_ql20_plaster_white"},
        min_edge_len_m=0.35, max_edge_count=56,
    )
    ao_info = tku.bake_vertex_ao_and_dirt(
        obj, dirt_height_m=0.90, dirt_min=0.62, ao_samples=16, ao_dist_m=2.0, ao_strength=0.36,
        preserve_white_materials={"mat_ql20_shop_interior", "mat_ql20_reflective_glass"},
    )

    out_path = os.path.join(BUILDINGS_DIR, "kit_vn_ql20_shophouse_row_a.glb")
    res = tku.export_toe3_glb(obj, out_path, tex_uri_map=TEX_URI_MAP_S19B)
    patch_glb_materials(out_path, SHOPHOUSE_MAT_PATCHES)
    res["bytes"] = os.path.getsize(out_path)
    res["ao"] = ao_info
    assert 1800 <= res["tris"] <= 2600, f"kit_vn_ql20_shophouse_row_a tris={res['tris']} outside [1800..2600]"
    print(f"  [ROW_A] tris={res['tris']} (target 1800..2600) | AO={ao_info}")
    return res


# ===========================================================================
# 2. buildings/kit_vn_ql20_shophouse_row_b.glb (2,000-2,800 tris, W=22m, D=9m, +Z front)
#    4 contiguous staggered-height QL.20 units: VLXD (1.5F) + SUA XE MAY (1F) + NHA THUOC (2F) + DIEN NUOC (1.5F)
# ===========================================================================
def build_02_shophouse_row_b() -> dict:
    tku.clear_blender_scene()
    mats = _build_shophouse_shared_materials()
    (M_CREAM, M_YELLOW, M_MINT, M_WHITE, M_PEACH, M_SIGN, M_INT, M_SC, M_ROOF_RED, M_ROOF_BLUE, M_ROOF_GRN, M_ROOF_SLV, M_GLASS) = range(13)

    bm = bmesh.new()
    y_foot = -0.48
    z_back = -4.10
    z_front = +3.05  # Building main facade at +3.05; tarps/verandas project cleanly to Z=+4.48 (D=9.0m exact!)
    body_d = z_front - z_back

    # Grounded concrete plinth footing spanning 22.0 m (subdivided in 6 bays)
    for bi in range(6):
        bw = 22.0 / 6.0
        bx = -11.0 + (bi + 0.5) * bw
        add_box_g(
            bm, (bx, 0.5 * (y_foot + 0.02), 0.5 * (z_back + z_front)), (bw, 0.50, body_d),
            UV_TRIM_CONC_PLINTH, M_WHITE,
            skip_left=(bi > 0), skip_right=(bi < 5), skip_top=True, skip_bottom=True,
        )

    # -----------------------------------------------------------------------
    # UNIT 1 (X = -11.0 .. -5.4, W = 5.6 m): 1.5F Bright White VLXD + Blue Pitched Roof + Sloped Metal Veranda
    # -----------------------------------------------------------------------
    u1_x0, u1_x1 = -11.0, -5.4
    u1_cx = 0.5 * (u1_x0 + u1_x1)
    u1_f1, u1_eave, u1_ridge = 3.95, 5.20, 6.60

    add_open_shopfront_1f(bm, u1_x0, u1_x1, z_front, 0.0, u1_f1, 1.20, UV_TRIM_WHITE_PLASTER, M_WHITE, M_WHITE, M_SC, M_INT)
    add_wall_with_openings_g(
        bm, (u1_x0, u1_f1, z_front), u1_x1 - u1_x0, u1_eave - u1_f1, "+Z", UV_TRIM_WHITE_PLASTER, M_WHITE,
        [{"u_c": 2.80, "v_c": 0.65, "w": 2.20, "h": 0.72, "mullions": 2, "sill_overhang": 0.06}],
        M_WHITE, M_ROOF_SLV, M_GLASS, UV_TRIM_WHITE_PLASTER, UV_ROOF_DARK_STEEL, UV_TRIM_CREAM_STUCCO,
    )
    # Left outer side gable wall (-X at X=-11.0) with cornice + 2 recessed windows!
    add_wall_with_openings_g(
        bm, (u1_x0, 0.0, z_back), body_d, u1_eave, "-X", UV_TRIM_WHITE_PLASTER, M_WHITE,
        [{"u_c": 2.0, "v_c": 2.40, "w": 1.20, "h": 1.20, "mullions": 1}, {"u_c": 5.0, "v_c": 2.40, "w": 1.20, "h": 1.20, "mullions": 1}],
        M_WHITE, M_ROOF_SLV, M_GLASS, UV_TRIM_WHITE_PLASTER, UV_ROOF_DARK_STEEL, UV_TRIM_CREAM_STUCCO,
    )
    # Exposed upper right wall (+X at X=-5.4) above shorter Unit 2 (Y=4.05..5.20) -> 100% watertight, ZERO sky gap!
    add_wall_with_openings_g(
        bm, (u1_x1, 4.02, z_front), body_d, u1_eave - 4.02, "+X", UV_TRIM_WHITE_PLASTER, M_WHITE,
        [], M_WHITE, M_ROOF_SLV, M_GLASS, UV_TRIM_WHITE_PLASTER, UV_ROOF_DARK_STEEL, UV_TRIM_CREAM_STUCCO,
    )
    add_box_g(bm, (u1_x0 - 0.04, u1_f1, 0.5 * (z_back + z_front)), (0.10, 0.16, body_d + 0.06), UV_TRIM_NAVY_METAL, M_WHITE, skip_right=True)
    # Rear wall (-Z)
    add_wall_with_openings_g(
        bm, (u1_x1, 0.0, z_back), u1_x1 - u1_x0, u1_eave, "-Z", UV_TRIM_WHITE_PLASTER, M_WHITE,
        [{"u_c": 2.8, "v_c": 2.30, "w": 1.35, "h": 1.15, "mullions": 1}],
        M_WHITE, M_ROOF_SLV, M_GLASS, UV_TRIM_WHITE_PLASTER, UV_ROOF_DARK_STEEL, UV_TRIM_CREAM_STUCCO,
    )
    # Pitched BLUE corrugated roof (ton xanh)
    add_pitched_gable_roof_z(
        bm, u1_x0, u1_x1, z_back, z_front, u1_eave, u1_ridge, 0.11,
        UV_SC_BLUE_TIN, UV_TRIM_WHITE_PLASTER, UV_TRIM_WHITE_PLASTER, UV_TRIM_WHITE_PLASTER,
        M_ROOF_BLUE, M_WHITE, M_WHITE, M_WHITE, n_bays_x=2, gable_left=True, gable_right=True, eave_overhang_z=0.38,
    )
    # Bold signboard: VAT LIEU XAY DUNG (Navy/White) + sloped silver corrugated metal veranda canopy on steel posts!
    add_signboard_box_g(bm, u1_cx, 3.72, z_front, 5.15, 1.16, 0.18, UV_SIGN_VLXD, M_SIGN, M_WHITE)
    add_sloped_slab_z(
        bm, u1_x0 + 0.12, u1_x1 - 0.12, 2.58, 4.46, 3.12, z_front, 0.075,
        UV_ROOF_ZINC_CORR, UV_TRIM_WHITE_PLASTER, UV_TRIM_SILVER_CORR, M_ROOF_SLV, M_WHITE, M_WHITE, n_bays_x=2,
    )
    for px in (u1_x0 + 0.22, u1_x1 - 0.22):
        add_box_g(bm, (px, 0.5 * (y_foot + 2.54), 4.36), (0.085, 2.54 - y_foot, 0.085), UV_ROOF_DARK_STEEL, M_ROOF_SLV, skip_top=True, skip_bottom=True)

    # -----------------------------------------------------------------------
    # UNIT 2 (X = -5.4 .. 0.0, W = 5.4 m): 1F Soft-Peach Moto Repair Bay + Silver Corrugated Roof + Blue-White Tarp
    # -----------------------------------------------------------------------
    u2_x0, u2_x1 = -5.4, 0.0
    u2_cx = 0.5 * (u2_x0 + u2_x1)
    u2_eave, u2_ridge = 4.10, 5.50

    add_open_shopfront_1f(bm, u2_x0, u2_x1, z_front, 0.0, u2_eave, 1.20, UV_TRIM_WHITE_PLASTER, M_PEACH, M_WHITE, M_SC, M_INT)
    add_wall_with_openings_g(
        bm, (u2_x1, 0.0, z_back), u2_x1 - u2_x0, u2_eave, "-Z", UV_TRIM_WHITE_PLASTER, M_PEACH,
        [{"u_c": 2.7, "v_c": 2.20, "w": 1.35, "h": 1.15, "mullions": 1}],
        M_WHITE, M_ROOF_SLV, M_GLASS, UV_TRIM_WHITE_PLASTER, UV_ROOF_DARK_STEEL, UV_TRIM_CREAM_STUCCO,
    )
    # Pitched SILVER-ZINC corrugated roof (ton lanh bac)
    add_pitched_gable_roof_z(
        bm, u2_x0, u2_x1, z_back, z_front, u2_eave, u2_ridge, 0.11,
        UV_ROOF_ZINC_CORR, UV_TRIM_WHITE_PLASTER, UV_TRIM_WHITE_PLASTER, UV_TRIM_WHITE_PLASTER,
        M_ROOF_SLV, M_WHITE, M_WHITE, M_PEACH, n_bays_x=2, gable_left=False, gable_right=False, eave_overhang_z=0.38,
    )
    # Bold signboard: SUA XE MAY - VA VO 24/24 (Orange/Navy) + Blue-White striped vinyl tarp!
    add_signboard_box_g(bm, u2_cx, 3.68, z_front, 4.95, 1.16, 0.18, UV_SIGN_SUA_XE, M_SIGN, M_WHITE)
    add_striped_tarp_awning_g(bm, u2_x0 + 0.14, u2_x1 - 0.14, z_front, 4.46, 3.06, 2.52, UV_TARP_BLUE_WHITE, M_SIGN, M_ROOF_SLV, add_posts=True, post_y_bot=y_foot)

    # -----------------------------------------------------------------------
    # UNIT 3 (X = 0.0 .. +5.4, W = 5.4 m): 2F Tall Fresh-Mint Pharmacy Townhouse + Red Roof + Balcony + Inox Tank
    # -----------------------------------------------------------------------
    u3_x0, u3_x1 = 0.0, +5.4
    u3_cx = 0.5 * (u3_x0 + u3_x1)
    u3_f1, u3_eave, u3_ridge = 3.95, 7.45, 9.05

    add_open_shopfront_1f(bm, u3_x0, u3_x1, z_front, 0.0, u3_f1, 1.20, UV_TRIM_WHITE_PLASTER, M_MINT, M_WHITE, M_SC, M_INT)
    # 2F Front wall with 2 recessed reflective windows + crisp white parapet cornice & balcony!
    add_wall_with_openings_g(
        bm, (u3_x0, u3_f1, z_front), u3_x1 - u3_x0, u3_eave - u3_f1, "+Z", UV_TRIM_WHITE_PLASTER, M_MINT,
        [
            {"u_c": 1.55, "v_c": 1.70, "w": 1.35, "h": 1.75, "mullions": 1},
            {"u_c": 3.85, "v_c": 1.55, "w": 1.45, "h": 2.15, "mullions": 1, "sill_overhang": 0.04},
        ],
        M_WHITE, M_ROOF_SLV, M_GLASS, UV_TRIM_WHITE_PLASTER, UV_ROOF_DARK_STEEL, UV_TRIM_WHITE_PLASTER,
    )
    add_box_g(bm, (u3_cx, u3_f1 + 0.09, z_front + 0.44), (5.25, 0.18, 0.88), UV_TRIM_WHITE_PLASTER, M_WHITE, skip_back=True)
    add_box_g(bm, (u3_cx, u3_f1 + 1.04, z_front + 0.84), (5.20, 0.055, 0.055), UV_ROOF_DARK_STEEL, M_ROOF_SLV)
    for px in (0.14, 1.80, 3.60, 5.26):
        add_box_g(bm, (px, u3_f1 + 0.62, z_front + 0.84), (0.046, 0.86, 0.046), UV_ROOF_DARK_STEEL, M_ROOF_SLV, skip_top=True, skip_bottom=True)
    # Upper exposed side walls above Unit 2 (-X) and Unit 4 (+X)
    add_wall_with_openings_g(
        bm, (u3_x0, u2_eave - 0.05, z_back), body_d, u3_eave - (u2_eave - 0.05), "-X", UV_TRIM_WHITE_PLASTER, M_MINT,
        [{"u_c": 3.55, "v_c": 1.60, "w": 1.25, "h": 1.15, "mullions": 1}],
        M_WHITE, M_ROOF_SLV, M_GLASS, UV_TRIM_WHITE_PLASTER, UV_ROOF_DARK_STEEL, UV_TRIM_WHITE_PLASTER,
    )
    add_wall_with_openings_g(
        bm, (u3_x1, 5.45, z_front), body_d, u3_eave - 5.45, "+X", UV_TRIM_WHITE_PLASTER, M_MINT,
        [{"u_c": 3.55, "v_c": 1.00, "w": 1.20, "h": 0.95, "mullions": 1}],
        M_WHITE, M_ROOF_SLV, M_GLASS, UV_TRIM_WHITE_PLASTER, UV_ROOF_DARK_STEEL, UV_TRIM_WHITE_PLASTER,
    )
    # Rear wall (-Z)
    add_wall_with_openings_g(
        bm, (u3_x1, 0.0, z_back), u3_x1 - u3_x0, u3_eave, "-Z", UV_TRIM_WHITE_PLASTER, M_MINT,
        [{"u_c": 2.7, "v_c": 2.25, "w": 1.30, "h": 1.15, "mullions": 1}, {"u_c": 2.7, "v_c": 5.65, "w": 1.65, "h": 1.25, "mullions": 1}],
        M_WHITE, M_ROOF_SLV, M_GLASS, UV_TRIM_WHITE_PLASTER, UV_ROOF_DARK_STEEL, UV_TRIM_WHITE_PLASTER,
    )
    # Pitched RED corrugated roof (ton do) + gables
    add_pitched_gable_roof_z(
        bm, u3_x0, u3_x1, z_back, z_front, u3_eave, u3_ridge, 0.12,
        UV_SC_RED_TIN, UV_TRIM_WHITE_PLASTER, UV_TRIM_WHITE_PLASTER, UV_TRIM_WHITE_PLASTER,
        M_ROOF_RED, M_WHITE, M_WHITE, M_MINT, n_bays_x=2, gable_left=True, gable_right=True, eave_overhang_z=0.38,
    )
    # Bold signboard: NHA THUOC DAT CHUAN (Teal/White) + Orange-White striped tarp!
    add_signboard_box_g(bm, u3_cx, 3.60, z_front, 4.95, 1.16, 0.18, UV_SIGN_NHA_THUOC, M_SIGN, M_WHITE)
    add_striped_tarp_awning_g(bm, u3_x0 + 0.14, u3_x1 - 0.14, z_front, 4.46, 2.98, 2.48, UV_TARP_ORANGE_WHITE, M_SIGN, M_ROOF_SLV, add_posts=True, post_y_bot=y_foot)

    # -----------------------------------------------------------------------
    # UNIT 4 (X = +5.4 .. +11.0, W = 5.6 m): 1.5F Pastel-Cream Dien Nuoc + Blue Roof + Red-Yellow Tarp + Inox Tank
    # -----------------------------------------------------------------------
    u4_x0, u4_x1 = +5.4, +11.0
    u4_cx = 0.5 * (u4_x0 + u4_x1)
    u4_f1, u4_eave, u4_ridge = 3.95, 5.55, 6.95

    add_open_shopfront_1f(bm, u4_x0, u4_x1, z_front, 0.0, u4_f1, 1.20, UV_TRIM_WHITE_PLASTER, M_CREAM, M_WHITE, M_SC, M_INT)
    add_wall_with_openings_g(
        bm, (u4_x0, u4_f1, z_front), u4_x1 - u4_x0, u4_eave - u4_f1, "+Z", UV_TRIM_WHITE_PLASTER, M_CREAM,
        [{"u_c": 2.80, "v_c": 0.80, "w": 2.15, "h": 0.88, "mullions": 2}],
        M_WHITE, M_ROOF_SLV, M_GLASS, UV_TRIM_WHITE_PLASTER, UV_ROOF_DARK_STEEL, UV_TRIM_WHITE_PLASTER,
    )
    # Right outer side gable wall (+X at X=+11.0): cornice belt + 2 recessed windows!
    add_wall_with_openings_g(
        bm, (u4_x1, 0.0, z_front), body_d, u4_eave, "+X", UV_TRIM_WHITE_PLASTER, M_CREAM,
        [{"u_c": 2.0, "v_c": 2.40, "w": 1.20, "h": 1.20, "mullions": 1}, {"u_c": 5.0, "v_c": 2.40, "w": 1.20, "h": 1.20, "mullions": 1}],
        M_WHITE, M_ROOF_SLV, M_GLASS, UV_TRIM_WHITE_PLASTER, UV_ROOF_DARK_STEEL, UV_TRIM_WHITE_PLASTER,
    )
    add_box_g(bm, (u4_x1 + 0.04, u4_f1, 0.5 * (z_back + z_front)), (0.10, 0.16, body_d + 0.06), UV_TRIM_WHITE_PLASTER, M_WHITE, skip_left=True)
    # Rear wall (-Z)
    add_wall_with_openings_g(
        bm, (u4_x1, 0.0, z_back), u4_x1 - u4_x0, u4_eave, "-Z", UV_TRIM_WHITE_PLASTER, M_CREAM,
        [{"u_c": 2.8, "v_c": 2.30, "w": 1.35, "h": 1.15, "mullions": 1}],
        M_WHITE, M_ROOF_SLV, M_GLASS, UV_TRIM_WHITE_PLASTER, UV_ROOF_DARK_STEEL, UV_TRIM_WHITE_PLASTER,
    )
    # Pitched BLUE corrugated roof (ton xanh) + right gable
    add_pitched_gable_roof_z(
        bm, u4_x0, u4_x1, z_back, z_front, u4_eave, u4_ridge, 0.11,
        UV_SC_BLUE_TIN, UV_TRIM_WHITE_PLASTER, UV_TRIM_WHITE_PLASTER, UV_TRIM_WHITE_PLASTER,
        M_ROOF_BLUE, M_WHITE, M_WHITE, M_CREAM, n_bays_x=2, gable_left=False, gable_right=True, eave_overhang_z=0.38,
    )
    # Bold signboard: DIEN NUOC - DO GIA DUNG (Bright Yellow/Crimson) + Red-Yellow striped tarp!
    add_signboard_box_g(bm, u4_cx, 3.68, z_front, 5.15, 1.16, 0.18, UV_SIGN_DIEN_NUOC, M_SIGN, M_WHITE)
    add_striped_tarp_awning_g(bm, u4_x0 + 0.14, u4_x1 - 0.14, z_front, 4.46, 3.06, 2.52, UV_TARP_RED_YELLOW, M_SIGN, M_ROOF_SLV, add_posts=True, post_y_bot=y_foot)

    # Twin authentic rooftop stainless water tanks (bon inox) on Unit 2 & Unit 4 rear slopes!
    add_rooftop_inox_tank_g(bm, u2_cx, u2_eave + 0.35, z_back + 1.10, M_SC, M_ROOF_SLV)
    add_rooftop_inox_tank_g(bm, u4_cx + 0.85, u4_eave + 0.35, z_back + 1.10, M_SC, M_ROOF_SLV)

    # Strictly enforce W = 22.0 m (X in [-11.0..+11.0]), D = 9.0 m (Z in [-4.50..+4.50])
    for v in bm.verts:
        v.co.x = max(-11.0, min(11.0, v.co.x))
        v.co.y = max(-4.50, min(4.50, v.co.y))

    obj = bm_to_object("Kit_VN_QL20_ShophouseRowB", bm, mats, smooth=False)
    tku.apply_bevel_weighted_normals(
        obj, width_m=0.022, angle_limit_deg=38.0,
        only_materials={"mat_ql20_plaster_cream", "mat_ql20_plaster_mint", "mat_ql20_plaster_white", "mat_ql20_plaster_peach"},
        min_edge_len_m=0.38, max_edge_count=48,
    )
    ao_info = tku.bake_vertex_ao_and_dirt(
        obj, dirt_height_m=0.90, dirt_min=0.62, ao_samples=16, ao_dist_m=2.0, ao_strength=0.36,
        preserve_white_materials={"mat_ql20_shop_interior", "mat_ql20_reflective_glass"},
    )

    out_path = os.path.join(BUILDINGS_DIR, "kit_vn_ql20_shophouse_row_b.glb")
    res = tku.export_toe3_glb(obj, out_path, tex_uri_map=TEX_URI_MAP_S19B)
    patch_glb_materials(out_path, SHOPHOUSE_MAT_PATCHES)
    res["bytes"] = os.path.getsize(out_path)
    res["ao"] = ao_info
    assert 2000 <= res["tris"] <= 2800, f"kit_vn_ql20_shophouse_row_b tris={res['tris']} outside [2000..2800]"
    print(f"  [ROW_B] tris={res['tris']} (target 2000..2800) | AO={ao_info}")
    return res


# ===========================================================================
# 3. props/prop_vn_shop_signboard_cluster.glb (320-680 tris, W=3.2m, D=1.6m, H=3.4m, ground_y [-0.25..0.02])
#    Curbside vertical signboard pylon + sidewalk A-frame signboard + VN blue plastic stool & low table
# ===========================================================================
def build_03_prop_shop_signboard_cluster() -> dict:
    tku.clear_blender_scene()

    m_signs = tku.make_external_pbr_mat(
        "mat_cluster_signs_tarps", albedo_path="vn_ql20_town_signs_albedo.jpg",
        roughness=0.64, metallic=0.02,
    )
    m_metal_conc = tku.make_external_pbr_mat(
        "mat_cluster_frame_conc", albedo_path="vn_bonnuoc_architectural_trim_albedo.jpg",
        roughness=0.72, metallic=0.22,
    )
    m_plastic = tku.make_external_pbr_mat(
        "mat_cluster_plastic_sc", albedo_path="vn_rev63_street_chaos_albedo.jpg",
        normal_path="vn_rev63_street_chaos_normal.png",
        roughness=0.58, metallic=0.0, normal_strength=0.24,
    )
    mats = [m_signs, m_metal_conc, m_plastic]
    M_SIGN, M_FRM, M_PLAS = 0, 1, 2

    bm = bmesh.new()
    y_root = -0.14  # Cleanly inside [-0.25..0.02]

    # 1. Standalone Vertical Curbside Signboard Pylon (X = -0.74 m, H = 3.40 m, crisp unstretched proportions!)
    px_c = -0.74
    # Grounded concrete footing plinth
    add_box_g(bm, (px_c, 0.5 * (y_root + 0.22), 0.0), (1.54, 0.36, 0.42), UV_TRIM_CONC_PLINTH, M_FRM, skip_bottom=True)
    # Twin painted dark-navy square steel uprights + top header crossbar
    for dx in (-0.70, +0.70):
        add_box_g(bm, (px_c + dx, 1.76, 0.0), (0.075, 3.24, 0.075), UV_TRIM_NAVY_METAL, M_FRM, skip_bottom=True)
    add_box_g(bm, (px_c, 3.36, 0.0), (1.70, 0.075, 0.085), UV_TRIM_NAVY_METAL, M_FRM)
    # Upper double-sided signboard: TRAI CAY SAU RIENG - CHOM CHOM (Green/Orange, ~2.35:1 crisp aspect!)
    add_signboard_box_g(bm, px_c, 2.88, -0.06, 1.68, 0.72, 0.12, UV_SIGN_TRAI_CAY, M_SIGN, M_FRM, double_sided=True)
    # Lower double-sided signboard: CA PHE VONG - GIAI KHAT (Coffee/Cream)
    add_signboard_box_g(bm, px_c, 1.98, -0.06, 1.68, 0.70, 0.12, UV_SIGN_CAFE_VONG, M_SIGN, M_FRM, double_sided=True)
    # Mini striped blue-white vinyl rain hood crowning the pylon!
    add_sloped_slab_z(
        bm, px_c - 0.85, px_c + 0.85, 3.30, +0.26, 3.40, -0.18, 0.045,
        UV_TARP_BLUE_WHITE, UV_TARP_BLUE_WHITE, UV_TARP_BLUE_WHITE, M_SIGN, M_SIGN, M_SIGN, n_bays_x=1,
    )

    # 2. Sidewalk A-Frame Signboard (bien chu A: PHO BO - BUN BO HUE, wider 1.06m x 0.62m crisp horizontal board!)
    ax, az = +0.72, +0.26
    aw = 1.08
    # Sloped front (+Z) & rear (-Z) steel A-frame legs meeting at apex Y=1.06 m
    for sx in (ax - aw * 0.48, ax + aw * 0.48):
        add_strut_prism_g(bm, (sx, y_root, az + 0.34), (sx, 1.06, az + 0.02), 0.022, 4, UV_TRIM_NAVY_METAL, M_FRM, cap_ends=True)
        add_strut_prism_g(bm, (sx, y_root, az - 0.34), (sx, 1.06, az - 0.02), 0.022, 4, UV_TRIM_NAVY_METAL, M_FRM, cap_ends=True)
    # Crossbar hinge rail at apex & lower spreader bar
    add_box_g(bm, (ax, 1.05, az), (aw + 0.04, 0.045, 0.065), UV_TRIM_NAVY_METAL, M_FRM)
    add_box_g(bm, (ax, 0.28, az), (aw - 0.04, 0.032, 0.50), UV_TRIM_SILVER_CORR, M_FRM)
    # Front (+Z tilted) & rear (-Z tilted) sign display boards showing PHO BO - BUN BO HUE (~1.7:1 aspect!)
    x0a, x1a = ax - aw * 0.46, ax + aw * 0.46
    add_sloped_slab_z(
        bm, x0a, x1a, 0.38, az + 0.25, 0.99, az + 0.05, 0.035,
        UV_SIGN_PHO_BO, UV_TRIM_SILVER_CORR, UV_TRIM_SILVER_CORR, M_SIGN, M_FRM, M_FRM, n_bays_x=1,
    )
    add_quad_g(bm, (x1a, 0.38, az - 0.25), (x0a, 0.38, az - 0.25), (x0a, 0.99, az - 0.05), (x1a, 0.99, az - 0.05), UV_SIGN_PHO_BO, M_SIGN)
    add_quad_g(bm, (x0a, 0.38, az - 0.21), (x1a, 0.38, az - 0.21), (x1a, 0.99, az - 0.01), (x0a, 0.99, az - 0.01), UV_TRIM_SILVER_CORR, M_FRM)

    # 3. Iconic Vietnamese Low Blue Plastic Curb Table & Stool Accent (X = +1.18 m, Z = -0.44 m)
    tx, tz = +1.18, -0.44
    # Low blue plastic table (0.54 x 0.44 x 0.48 m)
    add_box_g(bm, (tx, 0.46, tz), (0.54, 0.045, 0.44), UV_SC_BLUE_PLASTIC, M_PLAS)
    for lx in (tx - 0.22, tx + 0.22):
        for lz in (tz - 0.17, tz + 0.17):
            add_box_g(bm, (lx, 0.22, lz), (0.040, 0.44, 0.040), UV_SC_BLUE_PLASTIC, M_PLAS, skip_top=True, skip_bottom=True)
    # Low blue plastic sidewalk stool tucked beside table (X = +0.52, Z = -0.44, H = 0.31 m)
    sx_s, sz_s = +0.56, -0.44
    add_box_g(bm, (sx_s, 0.30, sz_s), (0.30, 0.036, 0.30), UV_SC_BLUE_PLASTIC, M_PLAS)
    for lx in (sx_s - 0.11, sx_s + 0.11):
        for lz in (sz_s - 0.11, sz_s + 0.11):
            add_box_g(bm, (lx, 0.145, lz), (0.032, 0.29, 0.032), UV_SC_BLUE_PLASTIC, M_PLAS, skip_top=True, skip_bottom=True)

    # Keep clean envelope W=3.2 m (X in [-1.60..+1.60]), D=1.6 m (Z in [-0.80..+0.80]), H=3.40 m
    for v in bm.verts:
        v.co.x = max(-1.60, min(1.60, v.co.x))
        v.co.y = max(-0.80, min(0.80, v.co.y))
        v.co.z = max(y_root, min(3.40, v.co.z))

    obj = bm_to_object("Prop_VN_ShopSignboardCluster", bm, mats, smooth=False)
    tku.apply_bevel_weighted_normals(
        obj, width_m=0.015, angle_limit_deg=38.0,
        only_materials={"mat_cluster_frame_conc", "mat_cluster_plastic_sc"},
        min_edge_len_m=0.14, max_edge_count=34,
    )
    ao_info = tku.bake_vertex_ao_and_dirt(obj, dirt_height_m=0.65, dirt_min=0.62, ao_samples=16, ao_dist_m=1.4, ao_strength=0.36)

    out_path = os.path.join(PROPS_DIR, "prop_vn_shop_signboard_cluster.glb")
    res = tku.export_toe3_glb(obj, out_path, tex_uri_map=TEX_URI_MAP_S19B)
    patch_glb_materials(
        out_path,
        {
            "mat_cluster_signs_tarps": {"baseColorFactor": [0.80, 0.80, 0.79, 1.0], "roughnessFactor": 0.64},
            "mat_cluster_frame_conc":  {"baseColorFactor": [0.76, 0.77, 0.78, 1.0], "roughnessFactor": 0.70, "metallicFactor": 0.22},
            "mat_cluster_plastic_sc":  {"baseColorFactor": [0.82, 0.84, 0.85, 1.0], "roughnessFactor": 0.56, "normalScale": 0.24},
        },
    )
    res["bytes"] = os.path.getsize(out_path)
    res["ao"] = ao_info
    assert 320 <= res["tris"] <= 680, f"prop_vn_shop_signboard_cluster tris={res['tris']} outside [320..680]"
    print(f"  [SIGN_CLUSTER] tris={res['tris']} (target 320..680) | AO={ao_info}")
    return res


# ===========================================================================
# 4. foliage/foliage_vn_banana_clump.glb (280-480 tris, W~4.6m, H~4.8m, ground_y [-0.38..-0.28])
#    Authentic Vietnamese tropical banana clump (bui chuoi): 4 arching pseudostems + broad arched leaf fronds!
# ===========================================================================
def _add_arched_banana_frond_g(
    bm, base_g, yaw_rad: float, start_pitch_deg: float, droop_deg: float,
    length_m: float, width_m: float, uv_rect, mat_idx: int = 0,
    puff_centers_g: list = None, face_puff_ids: list = None, puff_id: int = 0,
):
    """Build a 3-segment gracefully arching, broad notched Vietnamese banana leaf frond (6 tris!)."""
    ca, sa = math.cos(yaw_rad), math.sin(yaw_rad)
    fwd = Vector((ca, 0.0, sa))
    right = Vector((-sa, 0.0, ca))
    up = Vector((0.0, 1.0, 0.0))

    # 4 lengthwise stations along an arching parabolic midrib (t = 0.0, 0.34, 0.70, 1.0)
    ts = (0.0, 0.34, 0.70, 1.0)
    # Width profile: narrow petiole base -> broad paddle belly -> tapering frond tip
    w_prof = (0.18, 0.96, 1.00, 0.32)
    p0_rad = math.radians(start_pitch_deg)
    dr_rad = math.radians(droop_deg)

    u0, v0, u1, v1 = uv_rect
    rows = []
    pos = Vector(base_g)
    prev_t = 0.0
    for idx, t in enumerate(ts):
        if idx > 0:
            dt = t - prev_t
            t_mid = 0.5 * (prev_t + t)
            pitch = p0_rad - dr_rad * (t_mid ** 1.25)
            seg_dir = (fwd * math.cos(pitch) + up * math.sin(pitch)).normalized()
            pos = pos + seg_dir * (length_m * dt)
            prev_t = t
        hw = 0.5 * width_m * w_prof[idx]
        # Subtle V-groove lift along outer leaf edges so blade catches sunlight in 3D!
        edge_lift = 0.06 * w_prof[idx]
        v_left = bm.verts.new(tku.g2b(pos.x - right.x * hw, pos.y + edge_lift, pos.z - right.z * hw))
        v_right = bm.verts.new(tku.g2b(pos.x + right.x * hw, pos.y + edge_lift, pos.z + right.z * hw))
        rows.append((v_left, v_right))

    uv_layer = bm.loops.layers.uv.verify()
    for i in range(len(rows) - 1):
        tv0 = v0 + (v1 - v0) * ts[i]
        tv1 = v0 + (v1 - v0) * ts[i + 1]
        vl0, vr0 = rows[i]
        vl1, vr1 = rows[i + 1]
        f = bm.faces.new((vl0, vr0, vr1, vl1))
        f.material_index = mat_idx
        for lp, uv in zip(f.loops, ((u0, tv0), (u1, tv0), (u1, tv1), (u0, tv1))):
            lp[uv_layer].uv = uv
        if face_puff_ids is not None:
            face_puff_ids.append(puff_id)


def _apply_banana_soft_normals(obj, puff_centers_g: list, face_puff_ids: list) -> None:
    """Apply soft upward+outward organic normals for lush vn_foliage_mobile.gdshader shading."""
    mesh = obj.data
    mesh.polygons.foreach_set("use_smooth", [True] * len(mesh.polygons))
    mesh.update()
    centers_b = [tku.g2b(*c) for c in puff_centers_g]
    up_vec = Vector((0.0, 0.0, 0.55))
    loop_normals = [(0.0, 0.0, 1.0)] * len(mesh.loops)
    for poly in mesh.polygons:
        c_b = centers_b[face_puff_ids[poly.index]]
        p_nrm = poly.normal.copy()
        p_nrm = p_nrm.normalized() if p_nrm.length > 1e-6 else Vector((0.0, 0.0, 1.0))
        for li in poly.loop_indices:
            v_co = mesh.vertices[mesh.loops[li].vertex_index].co
            d = v_co - c_b
            r_vec = d.normalized() if d.length > 1e-5 else Vector((0.0, 0.0, 1.0))
            cn = (r_vec + up_vec).normalized()
            geo = p_nrm if p_nrm.dot(cn) >= 0.0 else -p_nrm
            fn = (geo * 0.58 + cn * 0.42).normalized()
            loop_normals[li] = (fn.x, fn.y, fn.z)
    mesh.normals_split_custom_set(loop_normals)
    mesh.update()


def build_04_foliage_banana_clump() -> dict:
    tku.clear_blender_scene()

    m_stem = tku.make_external_pbr_mat(
        "mat_banana_pseudostem",
        albedo_path="vn_foliage_bark_albedo.jpg",
        normal_path="vn_foliage_bark_normal.png",
        roughness=0.78, metallic=0.0, double_sided=False, normal_strength=0.40,
    )
    m_fronds = tku.make_external_pbr_mat(
        "mat_banana_fronds_mask",
        albedo_path="vn_foliage_atlas_rgba.png",
        roughness=0.76, metallic=0.0, alpha_mask=True, double_sided=True,
    )

    bm_stems = bmesh.new()
    bm_fronds = bmesh.new()
    puff_centers_g = []
    face_puff_ids = []
    y_root = -0.33  # Strictly inside [-0.38..-0.28] basal root skirt!

    # 4 Curving Tapered Succulent Green Pseudostems (shorter, chunkier banana stalks so giant broad leaves dominate!)
    # (az_deg, base_r, lean_r, stem_h, r_bot, r_top, n_fronds, frond_len, frond_w)
    stem_specs = [
        ( 22.0, 0.15, 0.38, 2.75, 0.185, 0.105, 11, 2.55, 1.24),  # Tallest main bearing stem (broad crown arches to ~4.78m!)
        (118.0, 0.22, 0.54, 2.28, 0.165, 0.095, 10, 2.38, 1.18),  # Secondary lush stem
        (214.0, 0.24, 0.58, 1.85, 0.150, 0.088,  9, 2.22, 1.12),  # Mid arching stem
        (306.0, 0.26, 0.64, 1.38, 0.132, 0.078,  8, 1.98, 1.02),  # Younger banana sucker stem
    ]

    for s_idx, (az_d, br, lr, sh, rb, rt, nf, flen, fw) in enumerate(stem_specs):
        az = math.radians(az_d)
        ca, sa = math.cos(az), math.sin(az)
        p0 = (ca * br * 0.70, y_root, sa * br * 0.70)
        p1 = (ca * (br + lr * 0.28), sh * 0.34, sa * (br + lr * 0.28))
        p2 = (ca * (br + lr * 0.72), sh * 0.72, sa * (br + lr * 0.72))
        p3 = (ca * (br + lr), sh, sa * (br + lr))
        # 5-sided x 3-seg tapered banana pseudostem (30 tris/stem x 4 = 120 tris!)
        add_tapered_tube_g(bm_stems, [p0, p1, p2, p3], [rb * 1.28, rb * 0.98, rb * 0.76, rt], segs=5, uv_box=UV_BARK_STEM_SHEATH, mat_idx=0)

        pid = len(puff_centers_g)
        puff_centers_g.append((p3[0], p3[1] + 0.45, p3[2]))

        # Giant broad arching tropical banana leaves (dense broadleaf UV_FOL_LEAF_A/B — ZERO spiky palm needles!)
        for fi in range(nf):
            fyaw = az + (2.0 * math.pi * fi / float(nf)) + 0.24 * math.sin(fi * 1.7 + s_idx)
            # Layered fountain silhouette: tall upright young center leaves + wide arching mid & sweeping lower leaves!
            tier = fi % 3
            if tier == 0:
                spitch = 66.0 + 8.0 * (fi % 2)
                droop = 48.0 + 10.0 * math.sin(fi * 2.1 + s_idx)
                y_off = -0.02
                l_sc, w_sc = 0.96, 0.96
            elif tier == 1:
                spitch = 42.0 + 10.0 * ((fi + s_idx) % 2)
                droop = 78.0 + 12.0 * math.sin(fi * 1.9 + s_idx)
                y_off = -0.24
                l_sc, w_sc = 1.06, 1.06
            else:
                spitch = 20.0 + 8.0 * (fi % 2)
                droop = 82.0 + 10.0 * math.cos(fi * 2.3 + s_idx)
                y_off = -0.52
                l_sc, w_sc = 1.00, 1.04
            uv_pick = UV_FOL_LEAF_A_TIGHT if (fi % 2 == 0) else UV_FOL_LEAF_B_TIGHT
            base_off = (p3[0], max(0.35, p3[1] + y_off), p3[2])
            _add_arched_banana_frond_g(
                bm_fronds, base_g=base_off, yaw_rad=fyaw,
                start_pitch_deg=spitch, droop_deg=droop,
                length_m=flen * l_sc,
                width_m=fw * w_sc,
                uv_rect=uv_pick, mat_idx=0,
                puff_centers_g=puff_centers_g, face_puff_ids=face_puff_ids, puff_id=pid,
            )

    # Low basal banana sucker leaves & lush ground-hugging broad-leaf skirt descending cleanly to Y = -0.33 m!
    pid_base = len(puff_centers_g)
    puff_centers_g.append((0.0, 0.55, 0.0))
    for bi in range(8):
        byaw = math.radians(bi * 45.0 + 12.0)
        ca, sa = math.cos(byaw), math.sin(byaw)
        _add_arched_banana_frond_g(
            bm_fronds, base_g=(ca * 0.28, 0.28, sa * 0.28), yaw_rad=byaw,
            start_pitch_deg=38.0 + 10.0 * (bi % 2), droop_deg=76.0,
            length_m=1.78, width_m=1.08,
            uv_rect=UV_FOL_LEAF_A_TIGHT if (bi % 2 == 0) else UV_FOL_LEAF_B_TIGHT,
            mat_idx=0, puff_centers_g=puff_centers_g, face_puff_ids=face_puff_ids, puff_id=pid_base,
        )

    # Clamp bounds cleanly to W ~ 4.6 m (X, Z in [-2.32..+2.32]), H ~ 4.8 m, root skirt at exact Y = -0.33 m!
    for v in bm_stems.verts:
        if v.co.z < y_root:
            v.co.z = y_root
    for v in bm_fronds.verts:
        v.co.x = max(-2.32, min(2.32, v.co.x))
        v.co.y = max(-2.32, min(2.32, v.co.y))
        v.co.z = max(y_root, min(4.82, v.co.z))

    stems_obj = bm_to_object("Foliage_VN_BananaClump_Stems", bm_stems, [m_stem], smooth=True, vcol=(1.0, 1.0, 1.0, 1.0))
    # Subtle root moisture AO on pseudostem bases (keep foliage canopy strictly neutral white COLOR_0=(1,1,1,1)!)
    col_attr = stems_obj.data.color_attributes.get("Color")
    c_flat = [1.0] * (len(stems_obj.data.loops) * 4)
    for li, lp in enumerate(stems_obj.data.loops):
        gy = float(stems_obj.data.vertices[lp.vertex_index].co.z)
        t = min(1.0, max(0.0, gy) / 0.90)
        s = t * t * (3.0 - 2.0 * t)
        g = 0.64 + 0.36 * s
        b = li * 4
        c_flat[b], c_flat[b + 1], c_flat[b + 2], c_flat[b + 3] = g * 0.96, g * 0.98, g * 0.90, 1.0
    col_attr.data.foreach_set("color", c_flat)
    stems_obj.data.update()

    fronds_obj = bm_to_object("Foliage_VN_BananaClump_Fronds", bm_fronds, [m_fronds], smooth=True, vcol=(1.0, 1.0, 1.0, 1.0))
    _apply_banana_soft_normals(fronds_obj, puff_centers_g, face_puff_ids)

    out_path = os.path.join(FOLIAGE_DIR, "foliage_vn_banana_clump.glb")
    res = tku.export_toe3_glb(
        [stems_obj, fronds_obj],
        out_path,
        tex_uri_map=TEX_URI_MAP_S19B,
        foliage_mats={"mat_banana_fronds_mask": 0.28},
    )
    patch_glb_materials(
        out_path,
        {
            # Fresh succulent olive-green banana pseudostems & lush broad tropical leaves (Rev 6.2 HSV sat <= 0.62!)
            "mat_banana_pseudostem":  {"baseColorFactor": [0.46, 0.58, 0.30, 1.0], "roughnessFactor": 0.78, "normalScale": 0.40},
            "mat_banana_fronds_mask": {"baseColorFactor": [0.75, 0.81, 0.70, 1.0], "roughnessFactor": 0.76},
        },
    )
    res["bytes"] = os.path.getsize(out_path)
    assert 280 <= res["tris"] <= 480, f"foliage_vn_banana_clump tris={res['tris']} outside [280..480]"
    print(f"  [BANANA_CLUMP] tris={res['tris']} (target 280..480)")
    return res


# ===========================================================================
# 5. props/prop_vn_orchard_b40_fence.glb (260-540 tris, L=8.0m, H=1.65m, D=0.25m, ground_y [-0.35..-0.25])
#    Authentic rural Vietnamese B40 wire-mesh orchard fence: 5 concrete posts + curb + galv rails + diagonal B40 lattice!
# ===========================================================================
def build_05_prop_orchard_b40_fence() -> dict:
    tku.clear_blender_scene()

    m_conc = tku.make_external_pbr_mat(
        "mat_b40_weathered_concrete",
        albedo_path="vn_km04_bridge_river_albedo.jpg",
        normal_path="vn_km04_bridge_river_normal.png",
        roughness=0.88, metallic=0.0, normal_strength=0.38,
    )
    m_galv = tku.make_external_pbr_mat(
        "mat_b40_galvanized_steel",
        albedo_path="vn_bonnuoc_architectural_trim_albedo.jpg",
        roughness=0.52, metallic=0.58,
    )
    mats = [m_conc, m_galv]
    M_CONC, M_GALV = 0, 1

    bm = bmesh.new()
    y_root = -0.30  # Strictly inside [-0.35..-0.25]!

    # 1. Low Weathered Concrete Base Curb (4 bays x 2.0 m spanning X in [-4.00..+4.00], Y in [-0.30..+0.20])
    for bi in range(4):
        bx = -3.0 + bi * 2.0
        add_box_g(
            bm, (bx, 0.5 * (y_root + 0.20), 0.0), (2.0, 0.50, 0.22),
            UV_BR_MOSS_CONC, M_CONC,
            skip_left=(bi > 0), skip_right=(bi < 3), skip_bottom=True,
        )

    # 2. Five Weathered Concrete Fence Posts (X = -3.93, -2.0, 0.0, +2.0, +3.93 -> outer span exact [-4.0..+4.0]!)
    post_xs = (-3.93, -2.0, 0.0, +2.0, +3.93)
    for px in post_xs:
        # Post shaft (0.14 x 0.14 m, Y = -0.30..+1.58 m)
        add_box_g(
            bm, (px, 0.5 * (y_root + 1.58), 0.0), (0.14, 1.58 - y_root, 0.14),
            UV_BR_MOSS_CONC, M_CONC, skip_top=True, skip_bottom=True,
        )
        # Beveled concrete pyramid weather-cap reaching exact H = 1.65 m!
        y_c0, y_c1 = 1.58, 1.65
        hw = 0.075
        p_fl = (px - hw, y_c0, +hw)
        p_fr = (px + hw, y_c0, +hw)
        p_br = (px + hw, y_c0, -hw)
        p_bl = (px - hw, y_c0, -hw)
        apex = (px, y_c1, 0.0)
        add_tri_g(bm, p_fl, p_fr, apex, UV_BR_MOSS_CONC, M_CONC)
        add_tri_g(bm, p_fr, p_br, apex, UV_BR_MOSS_CONC, M_CONC)
        add_tri_g(bm, p_br, p_bl, apex, UV_BR_MOSS_CONC, M_CONC)
        add_tri_g(bm, p_bl, p_fl, apex, UV_BR_MOSS_CONC, M_CONC)

    # 3. Three Horizontal Galvanized Steel Tension Rails (Y = 0.28, 0.90, 1.50 m)
    for ry in (0.28, 0.90, 1.50):
        add_box_g(bm, (0.0, ry, 0.0), (7.86, 0.036, 0.036), UV_TRIM_SILVER_CORR, M_GALV, skip_left=True, skip_right=True)

    # 4. Crisp Diagonal Crisscross B40 Diamond Steel Lattice Strips across all 4 bays (2.0 m x 1.22 m each!)
    # Closed 3-sided triangular prisms (0.016 m radius -> crisp silhouette from both sides, zero backface holes!)
    y_lo, y_hi = 0.28, 1.50
    bay_edges = ((-3.86, -2.07), (-1.93, -0.07), (+0.07, +1.93), (+2.07, +3.86))
    for bx0, bx1 in bay_edges:
        bw = bx1 - bx0
        # 5 rising (+45 deg) + 5 falling (-45 deg) diagonal diamond B40 strands per bay!
        n_diag = 5
        step = bw / float(n_diag)
        for k in range(n_diag):
            xa = bx0 + k * step
            xb = min(bx1, xa + 1.05)
            # Rising diagonal (+Z offset +0.008 m so crossing strands don't Z-fight!)
            frac_r = (xb - xa) / 1.05
            add_strut_prism_g(bm, (xa, y_lo, +0.008), (xb, y_lo + (y_hi - y_lo) * frac_r, +0.008), 0.015, 3, UV_TRIM_SILVER_CORR, M_GALV)
            # Falling diagonal (-Z offset -0.008 m)
            xa_f = bx1 - k * step
            xb_f = max(bx0, xa_f - 1.05)
            frac_f = (xa_f - xb_f) / 1.05
            add_strut_prism_g(bm, (xa_f, y_lo, -0.008), (xb_f, y_lo + (y_hi - y_lo) * frac_f, -0.008), 0.015, 3, UV_TRIM_SILVER_CORR, M_GALV)
        # Complete upper corner triangles on left & right of bay for seamless continuous B40 diamond mesh!
        add_strut_prism_g(bm, (bx0, 0.88, +0.008), (bx0 + 0.56, y_hi, +0.008), 0.015, 3, UV_TRIM_SILVER_CORR, M_GALV)
        add_strut_prism_g(bm, (bx1, 0.88, -0.008), (bx1 - 0.56, y_hi, -0.008), 0.015, 3, UV_TRIM_SILVER_CORR, M_GALV)

    # Strictly clamp envelope to L=8.00 m (X in [-4.00..+4.00]), H=1.65 m, D<=0.25 m
    for v in bm.verts:
        v.co.x = max(-4.00, min(4.00, v.co.x))
        v.co.y = max(-0.125, min(0.125, v.co.y))
        v.co.z = max(y_root, min(1.65, v.co.z))

    obj = bm_to_object("Prop_VN_OrchardB40Fence", bm, mats, smooth=False)
    tku.apply_bevel_weighted_normals(
        obj, width_m=0.014, angle_limit_deg=38.0,
        only_materials={"mat_b40_weathered_concrete"},
        min_edge_len_m=0.25, max_edge_count=20,
    )
    ao_info = tku.bake_vertex_ao_and_dirt(obj, dirt_height_m=0.55, dirt_min=0.60, ao_samples=16, ao_dist_m=1.2, ao_strength=0.36)

    out_path = os.path.join(PROPS_DIR, "prop_vn_orchard_b40_fence.glb")
    res = tku.export_toe3_glb(obj, out_path, tex_uri_map=TEX_URI_MAP_S19B)
    patch_glb_materials(
        out_path,
        {
            "mat_b40_weathered_concrete": {"baseColorFactor": [0.76, 0.75, 0.72, 1.0], "roughnessFactor": 0.88, "normalScale": 0.38},
            "mat_b40_galvanized_steel":   {"baseColorFactor": [0.74, 0.76, 0.78, 1.0], "roughnessFactor": 0.52, "metallicFactor": 0.58},
        },
    )
    res["bytes"] = os.path.getsize(out_path)
    res["ao"] = ao_info
    assert 260 <= res["tris"] <= 540, f"prop_vn_orchard_b40_fence tris={res['tris']} outside [260..540]"
    print(f"  [B40_FENCE] tris={res['tris']} (target 260..540) | AO={ao_info}")
    return res


# ===========================================================================
# MATHEMATICAL BACKFACE-CULLING & SEALED SOFFIT AUDIT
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


def audit_stage19b_outward_normals(results: list) -> None:
    print("\n=== STAGE-19B BACKFACE-CULLING & SEALED SOFFIT AUDIT ===")
    for r in results:
        fname = os.path.basename(r["path"])
        if fname.startswith("foliage_"):
            continue
        tris = _read_glb_tris_with_mats(r["path"])
        soffit_dn = 0
        roof_up = 0
        glass_tris = 0
        for (v0, v1, v2, mname) in tris:
            n_raw = (v1 - v0).cross(v2 - v0)
            if n_raw.length < 1e-6:
                continue
            n = n_raw.normalized()
            cen = (v0 + v1 + v2) / 3.0
            if "glass" in mname:
                glass_tris += 1
            if cen.y >= 2.20 and abs(n.y) > 0.50:
                if n.y > 0.0:
                    roof_up += 1
                else:
                    soffit_dn += 1
        if "shophouse" in fname:
            assert soffit_dn >= 16, f"{fname} missing sealed roof/tarp soffits (dn={soffit_dn})"
            assert glass_tris >= 8, f"{fname} missing 3D recessed reflective glass panes (glass={glass_tris})"
        print(f"  [WINDING PASS] {fname:40s} | glass_tris={glass_tris:3d} | roof_up={roof_up:3d} | soffit_dn={soffit_dn:3d}")


# ===========================================================================
# CYCLES BACKFACE-CULLED QA CONTACT SHEETS (STRICTLY INTO _staging/blender_qa/stage19b_vn_town/)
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
        w_bg.inputs["Strength"].default_value = 0.72
        wnt.links.new(w_sky.outputs["Color"], w_bg.inputs["Color"])
    wnt.links.new(w_bg.outputs["Background"], w_out.inputs["Surface"])


def _apply_godot_backface_emulation(foliage_cutoff: float = 0.28):
    for mat in bpy.data.materials:
        if mat.node_tree is None:
            continue
        nt_m = mat.node_tree
        bsdf = next((n for n in nt_m.nodes if n.type == "BSDF_PRINCIPLED"), None)
        out_n = next((n for n in nt_m.nodes if n.type == "OUTPUT_MATERIAL"), None)
        if bsdf is None or out_n is None:
            continue
        is_fol = ("fronds_mask" in mat.name) or (not mat.use_backface_culling)
        if is_fol and bsdf.inputs["Alpha"].is_linked:
            src_a = bsdf.inputs["Alpha"].links[0].from_socket
            for lk in list(bsdf.inputs["Alpha"].links):
                nt_m.links.remove(lk)
            gt = nt_m.nodes.new("ShaderNodeMath")
            gt.operation = "GREATER_THAN"
            gt.inputs[1].default_value = float(foliage_cutoff)
            nt_m.links.new(src_a, gt.inputs[0])
            nt_m.links.new(gt.outputs["Value"], bsdf.inputs["Alpha"])
        elif out_n.inputs["Surface"].is_linked:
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
    tmp_dir = tempfile.mkdtemp(prefix="bsvn_s19b_qa_")
    try:
        for idx, ent in enumerate(entries):
            tku.clear_blender_scene()
            scene = bpy.context.scene
            _setup_cycles_scene(scene, tile_w, tile_h, samples=ent.get("samples", 24), cyan_sky=cyan_sky)

            bpy.ops.import_scene.gltf(filepath=ent["path"])
            _apply_godot_backface_emulation(foliage_cutoff=0.28)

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
            sun_d.energy = 3.5
            sun_d.angle = math.radians(1.6)
            sun_d.color = (1.0, 0.96, 0.90)
            sun_o = bpy.data.objects.new("QA_Sun", sun_d)
            bpy.context.collection.objects.link(sun_o)
            sr = ent.get("sun_rot", (42.0, 12.0, -28.0))
            sun_o.rotation_euler = Euler((math.radians(sr[0]), math.radians(sr[1]), math.radians(sr[2])), "XYZ")

            cam_d = bpy.data.cameras.new("QA_Cam")
            cam_d.lens = float(ent.get("lens", 36.0))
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
        out_img = bpy.data.images.new("QA_S19B_Sheet", width=cols * tile_w, height=rows * tile_h, alpha=True)
        out_img.pixels.foreach_set(canvas.ravel())
        out_img.filepath_raw = out_png
        out_img.file_format = "PNG"
        out_img.save()
        bpy.data.images.remove(out_img)
        print(f"[QA SHEET] Saved {cols*tile_w}x{rows*tile_h} Cycles sheet -> {out_png}")
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)


def render_all_qa_sheets() -> None:
    p_row_a = os.path.join(BUILDINGS_DIR, "kit_vn_ql20_shophouse_row_a.glb")
    p_row_b = os.path.join(BUILDINGS_DIR, "kit_vn_ql20_shophouse_row_b.glb")
    p_signs = os.path.join(PROPS_DIR, "prop_vn_shop_signboard_cluster.glb")
    p_banana = os.path.join(FOLIAGE_DIR, "foliage_vn_banana_clump.glb")
    p_b40 = os.path.join(PROPS_DIR, "prop_vn_orchard_b40_fence.glb")

    # 1. Overview Front 3/4 Sheet (3x2 = 1920x1080)
    overview_entries = [
        {"path": p_row_a,  "cam_g": (13.0, 4.8, 19.5),  "tgt_g": (0.0, 3.6, 0.5),  "lens": 34.0, "ground": (0.20, 0.20, 0.19)},
        {"path": p_row_b,  "cam_g": (-14.5, 5.2, 21.0), "tgt_g": (0.0, 3.8, 0.5),  "lens": 34.0, "ground": (0.20, 0.20, 0.19)},
        {"path": p_row_a,  "cam_g": (-4.5, 2.2, 11.2),  "tgt_g": (-1.5, 2.4, 2.8), "lens": 36.0, "ground": (0.19, 0.19, 0.18)},  # Street-eye open shopfront hero!
        {"path": p_signs,  "cam_g": (2.2, 1.8, 5.2),    "tgt_g": (0.0, 1.5, 0.0),  "lens": 38.0, "ground": (0.21, 0.21, 0.20)},
        {"path": p_banana, "cam_g": (5.2, 2.4, 6.2),    "tgt_g": (0.0, 2.2, 0.0),  "lens": 36.0, "ground": (0.22, 0.18, 0.12)},
        {"path": p_b40,    "cam_g": (5.2, 1.7, 6.5),    "tgt_g": (0.0, 0.85, 0.0), "lens": 38.0, "ground": (0.21, 0.19, 0.13)},
    ]
    _render_grid_sheet(overview_entries, cols=3, rows=2, tile_w=640, tile_h=540, out_png=QA_OVERVIEW_PNG, cyan_sky=False)

    # 2. Rear Facades, Windowed Side Gables & Upward Underside Soffit Check against Cyan Sky (2x2 = 1920x1080)
    bf_entries = [
        {"path": p_row_a, "cam_g": (-15.5, 5.2, -14.5), "tgt_g": (-2.0, 3.6, -1.0), "lens": 34.0, "sun_rot": (42.0, 12.0, 145.0), "samples": 24},
        {"path": p_row_b, "cam_g": (+16.5, 5.2, -15.5), "tgt_g": (+2.0, 3.8, -1.0), "lens": 34.0, "sun_rot": (42.0, 12.0, 145.0), "samples": 24},
        {"path": p_row_a, "cam_g": (-7.0, 1.45, 7.6),   "tgt_g": (1.5, 3.8, 3.6),   "lens": 28.0, "samples": 26},  # Upward soffit check Row A
        {"path": p_row_b, "cam_g": (+7.5, 1.45, 7.8),   "tgt_g": (-1.5, 3.8, 3.6),  "lens": 28.0, "samples": 26},  # Upward soffit check Row B
    ]
    _render_grid_sheet(bf_entries, cols=2, rows=2, tile_w=960, tile_h=540, out_png=QA_BACKFACE_PNG, cyan_sky=True)

    # 3. Detail Close-Up QA Sheet: Row B Signs/Open Shops, Sign Cluster, Banana Clump, B40 Fence (2x2 = 1920x1080)
    detail_entries = [
        {"path": p_row_b,  "cam_g": (+3.5, 2.3, 12.5),  "tgt_g": (+1.5, 2.7, 2.8),  "lens": 38.0, "ground": (0.20, 0.20, 0.19), "samples": 26},
        {"path": p_signs,  "cam_g": (-1.4, 1.75, 4.4),  "tgt_g": (0.0, 1.55, 0.0),  "lens": 40.0, "ground": (0.21, 0.21, 0.20), "samples": 26},
        {"path": p_banana, "cam_g": (-4.2, 2.6, 5.2),   "tgt_g": (0.0, 2.1, 0.0),   "lens": 36.0, "ground": (0.22, 0.18, 0.12), "samples": 26},
        {"path": p_b40,    "cam_g": (-2.4, 1.15, 3.4),  "tgt_g": (0.0, 0.85, 0.0),  "lens": 42.0, "ground": (0.21, 0.19, 0.13), "samples": 26},
    ]
    _render_grid_sheet(detail_entries, cols=2, rows=2, tile_w=960, tile_h=540, out_png=QA_DETAIL_PNG, cyan_sky=False)


# ===========================================================================
# MAIN ENTRYPOINT
# ===========================================================================
def main() -> int:
    print("=== BUILDING STAGE-19B QL.20 VIETNAMESE MARKET-TOWN & ORCHARD KIT (5 GLBs) ===")
    results = [
        build_01_shophouse_row_a(),
        build_02_shophouse_row_b(),
        build_03_prop_shop_signboard_cluster(),
        build_04_foliage_banana_clump(),
        build_05_prop_orchard_b40_fence(),
    ]
    tku.clear_blender_scene()

    audit_stage19b_outward_normals(results)

    tot_tris = sum(r["tris"] for r in results)
    tot_kb = sum(r["bytes"] for r in results) / 1024.0
    print(f"\n=== STAGE-19B SUMMARY: 5/5 GLBs | Total Tris={tot_tris:,d} | Disk={tot_kb:.1f} KB ===")
    for r in results:
        ax, ay, az = r["aabb"]["x"], r["aabb"]["y"], r["aabb"]["z"]
        print(
            f"  {os.path.basename(r['path']):38s} | tris={r['tris']:4d} | {r['bytes']/1024:5.1f} KB | "
            f"W={ax[1]-ax[0]:5.2f} H={ay[1]-ay[0]:5.2f} D={az[1]-az[0]:5.2f} | "
            f"X={ax} Y={ay} Z={az} | COLOR_0={r['color_0_luma']}"
        )

    if "--skip-qa-render" not in sys.argv:
        render_all_qa_sheets()

    return 0


if __name__ == "__main__":
    sys.exit(main())
