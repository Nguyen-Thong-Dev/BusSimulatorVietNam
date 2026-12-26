#!/usr/bin/env python3
"""v0.2.1 Stage 2 (Km 1.05 - Km 2.10 + Km 0-1 Belt 2-3 Backfill) Photorealistic 3D World Asset Kit Builder.

Authority: ADR-0008 Rev 5 (+28 Bespoke Street-View 3D GLBs -> 52 Total World VN GLBs).
Builds ALL 28 brand-new GLBs into assets/world_vn/{landmarks,buildings,foliage,props}/ referencing
ONLY the precompiled Square PoT PBR textures in assets/world_vn/textures/ via external relative URIs.

Run cleanly via headless Blender 5.3 CLI:
  "C:/Program Files/Blender Foundation/Blender 5.3/blender.exe" --background --python tools/blender/world_vn/build_km02_photoreal_kit.py
With Cycles QA contact sheets strictly into _staging/world_vn_qa/:
  "C:/Program Files/Blender Foundation/Blender 5.3/blender.exe" --background --python tools/blender/world_vn/build_km02_photoreal_kit.py -- --qa-renders

NEVER calls bpy.ops.wm.read_factory_settings(); uses glb_common.clear_scene_safely().
"""

import math
import os
import sys

import bmesh
import bpy
from mathutils import Matrix, Vector

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
if SCRIPT_DIR not in sys.path:
    sys.path.insert(0, SCRIPT_DIR)

import glb_common as gc

LANDMARKS_DIR = gc.LANDMARKS_DIR
BUILDINGS_DIR = gc.BUILDINGS_DIR
FOLIAGE_DIR = gc.FOLIAGE_DIR
PROPS_DIR = gc.PROPS_DIR
QA_DIR = gc.QA_DIR


# ===========================================================================
# EXACT UV MAP CONTRACT (Blender UV: v=1.0 TOP, v=0.0 BOTTOM)
# ===========================================================================

# --- A. NEW STAGE 2 PBR ATLASES ---
# 1. mat_km02_industrial (vn_km02_industrial_albedo.jpg)
UV_IND_WALL_FULL = (0.008, 0.508, 0.492, 0.992)
UV_IND_SILVER = (0.085, 0.562, 0.488, 0.778)
UV_IND_SILVER_HI = (0.085, 0.865, 0.488, 0.985)
UV_IND_LOUVER = (0.315, 0.790, 0.488, 0.854)
UV_IND_CONC_BASE = (0.085, 0.506, 0.488, 0.546)

UV_IND_TR_FULL = (0.508, 0.508, 0.992, 0.992)
UV_IND_WHITE_ALU = (0.512, 0.908, 0.988, 0.990)
UV_IND_WHITE_SQ = (0.765, 0.720, 0.988, 0.845)
UV_IND_EMERALD = (0.512, 0.860, 0.988, 0.896)
UV_IND_BLUE = (0.512, 0.666, 0.988, 0.704)
UV_IND_GLASS_TOP = (0.510, 0.716, 0.742, 0.846)
UV_IND_GLASS_BOT = (0.510, 0.522, 0.742, 0.652)

UV_IND_CRIMSON = (0.008, 0.008, 0.240, 0.490)
UV_IND_WAREHOUSE = (0.258, 0.008, 0.490, 0.490)
UV_IND_STEEL_BLUE = (0.258, 0.165, 0.490, 0.486)

UV_IND_ORANGE = (0.510, 0.408, 0.990, 0.490)
UV_IND_TEAL = (0.510, 0.308, 0.990, 0.392)
UV_IND_TIRE = (0.510, 0.208, 0.742, 0.292)
UV_IND_MESH = (0.758, 0.208, 0.990, 0.292)
UV_IND_FENCE_BLUE = (0.510, 0.106, 0.990, 0.194)
UV_IND_FENCE_GREEN = (0.510, 0.008, 0.990, 0.094)

# 2. mat_km02_suburban (vn_km02_suburban_albedo.jpg)
UV_SUB_CONC_FULL = (0.008, 0.508, 0.492, 0.992)
UV_SUB_CONC_TOP = (0.008, 0.742, 0.492, 0.958)
UV_SUB_CONC_BOT = (0.008, 0.508, 0.492, 0.722)
UV_SUB_CONC_WALL = (0.205, 0.775, 0.298, 0.915)
UV_SUB_SHUTTER_WIN = (0.084, 0.788, 0.172, 0.878)

UV_SUB_THAI_BLUE = (0.514, 0.922, 0.986, 0.982)
UV_SUB_MOD_UPPER = (0.510, 0.736, 0.990, 0.914)
UV_SUB_SHUTTER = (0.538, 0.508, 0.724, 0.670)
UV_SUB_BREEZE = (0.778, 0.580, 0.976, 0.668)
UV_SUB_CREAM = (0.772, 0.508, 0.980, 0.568)

UV_SUB_SHOP_FULL = (0.008, 0.008, 0.492, 0.492)
UV_SUB_GARAGE_OPEN = (0.072, 0.018, 0.428, 0.288)
UV_SUB_TIN_AWNING = (0.008, 0.348, 0.492, 0.395)
UV_SUB_SHOP_WALL = (0.016, 0.405, 0.484, 0.486)

UV_SUB_GRANITE = (0.590, 0.382, 0.910, 0.492)
UV_SUB_STONE_COL = (0.504, 0.145, 0.566, 0.478)
UV_SUB_BLUE_EAVE = (0.572, 0.320, 0.928, 0.376)
UV_SUB_TERRA_EAVE = (0.572, 0.260, 0.928, 0.314)
UV_SUB_OCHRE_WALL = (0.578, 0.145, 0.922, 0.252)
UV_SUB_GUARDRAIL = (0.508, 0.068, 0.992, 0.128)
UV_SUB_BARRIER_RED = (0.508, 0.024, 0.992, 0.056)

# 3. mat_km02_signs_props (vn_km02_signs_props_albedo.jpg)
UV_S2_HIEP_PHU_FULL = (0.004, 0.879, 0.496, 0.996)
UV_S2_HIEP_PHU_TOP = (0.004, 0.938, 0.496, 0.996)
UV_S2_HIEP_PHU_BOT = (0.004, 0.879, 0.496, 0.930)
UV_S2_BINH_AN_GAS = (0.504, 0.879, 0.996, 0.996)
UV_S2_DEN_HUNG = (0.004, 0.754, 0.496, 0.871)
UV_S2_GARA_BINH_AN = (0.504, 0.754, 0.996, 0.871)
UV_S2_TONG_KHO = (0.004, 0.629, 0.496, 0.746)
UV_S2_DONG_NAM = (0.504, 0.629, 0.996, 0.746)
UV_S2_HYDRAULIC = (0.004, 0.504, 0.496, 0.621)
UV_S2_VINH_HUNG = (0.504, 0.504, 0.996, 0.621)
UV_S2_NGK_SAIGON = (0.004, 0.379, 0.496, 0.496)
UV_S2_NGK_EMBLEM = (0.205, 0.425, 0.295, 0.494)   # Pure silver + full golden-red SG sun emblem
UV_S2_NGK_TITLE = (0.105, 0.379, 0.398, 0.424)    # Pure silver + full unclipped "NHA MAY NGK SAI GON"
UV_S2_COM_BINH_DAN = (0.504, 0.379, 0.996, 0.496)
UV_S2_BILLBOARD_TIRE = (0.004, 0.191, 0.496, 0.371)
UV_S2_CHO_THUE = (0.504, 0.191, 0.746, 0.371)
UV_S2_BUS_STOP = (0.754, 0.285, 0.996, 0.371)
UV_S2_VA_VO = (0.754, 0.191, 0.996, 0.277)
UV_S2_QCVN_3LANE = (0.004, 0.004, 0.496, 0.184)
UV_S2_VN_FLAG = (0.504, 0.004, 0.746, 0.184)
UV_S2_CHEVRON = (0.754, 0.004, 0.996, 0.184)

# Clean solid color swatches inside vn_km02_signs_props_albedo.jpg
UV_S2_SW_WHITE = (0.015, 0.720, 0.055, 0.742)     # Non-emissive crisp white (Tong Kho top-left)
UV_S2_SW_EMERALD = (0.010, 0.880, 0.040, 0.900)
UV_S2_SW_BLUE = (0.510, 0.970, 0.540, 0.992)
UV_S2_SW_NAVY = (0.515, 0.840, 0.545, 0.860)
UV_S2_SW_YELLOW = (0.015, 0.595, 0.045, 0.612)    # Non-emissive vivid yellow
UV_S2_SW_RED = (0.515, 0.145, 0.555, 0.175)       # Non-emissive vivid VN red
UV_S2_SW_AMBER = (0.015, 0.632, 0.080, 0.648)     # Non-emissive amber
UV_S2_SW_SILVER = (0.150, 0.460, 0.200, 0.490)    # Non-emissive light silver
UV_S2_SW_DARK = (0.415, 0.270, 0.438, 0.295)      # Dark charcoal tire center

# --- B. REUSED STAGE 1 SHARED ATLASES (0 EXTRA VRAM!) ---
UV_MAT_PLASTER = (0.010, 0.510, 0.490, 0.990)
UV_MAT_CLAY_TILE = (0.510, 0.510, 0.990, 0.990)
UV_MAT_GREEN_CORR = (0.010, 0.010, 0.240, 0.490)
UV_MAT_ZINC_CORR = (0.260, 0.010, 0.490, 0.490)
UV_MAT_CONCRETE = (0.510, 0.260, 0.990, 0.490)
UV_MAT_BLUE_CORR = (0.510, 0.010, 0.990, 0.240)

UV_RES_CREAM_BALC = (0.510, 0.510, 0.990, 0.990)
UV_RES_MOD_GREY = (0.010, 0.010, 0.490, 0.490)

UV_FOL_LEAF_A = (0.010, 0.510, 0.490, 0.990)
UV_FOL_PALM = (0.510, 0.510, 0.990, 0.990)
UV_FOL_BOUG = (0.010, 0.010, 0.490, 0.490)
UV_FOL_LEAF_B = (0.510, 0.010, 0.990, 0.490)
UV_BARK_SHADE = (0.010, 0.010, 0.490, 0.990)
UV_BARK_PALM = (0.510, 0.010, 0.990, 0.990)


# ===========================================================================
# SHARED PBR MATERIAL FACTORIES
# ===========================================================================
ORM_MAP = {
    "mat_km02_industrial": "vn_km02_industrial_orm.png",
    "mat_km02_suburban": "vn_km02_suburban_orm.png",
    "mat_materials_roof": "vn_materials_roof_orm.png",
    "mat_facades_res": "vn_facades_res_orm.png",
    "mat_transit_arch": "vn_transit_arch_orm.png",
}


def make_mat_industrial(emission_strength: float = 0.14):
    return gc.make_pbr_mat(
        "mat_km02_industrial",
        albedo_file="vn_km02_industrial_albedo.jpg",
        normal_file="vn_km02_industrial_normal.png",
        orm_file="vn_km02_industrial_orm.png",
        emissive_file="vn_km02_industrial_emissive.png" if emission_strength > 0.0 else None,
        emission_strength=emission_strength,
        normal_strength=0.90,
        double_sided=False,
    )


def make_mat_suburban(emission_strength: float = 0.14):
    return gc.make_pbr_mat(
        "mat_km02_suburban",
        albedo_file="vn_km02_suburban_albedo.jpg",
        normal_file="vn_km02_suburban_normal.png",
        orm_file="vn_km02_suburban_orm.png",
        emissive_file="vn_km02_suburban_emissive.png" if emission_strength > 0.0 else None,
        emission_strength=emission_strength,
        normal_strength=0.90,
        double_sided=False,
    )


def make_mat_signs_km02(emissive: bool = True, roughness: float = 0.40, metallic: float = 0.16, emission_strength: float = 0.28):
    return gc.make_pbr_mat(
        "mat_km02_signs_props",
        albedo_file="vn_km02_signs_props_albedo.jpg",
        emissive_file="vn_km02_signs_props_emissive.png" if (emissive and emission_strength > 0.0) else None,
        emission_strength=emission_strength if emissive else 0.0,
        metallic=metallic,
        roughness=roughness,
        double_sided=False,
    )


def make_mat_materials_roof():
    return gc.make_pbr_mat(
        "mat_materials_roof",
        albedo_file="vn_materials_roof_albedo.jpg",
        normal_file="vn_materials_roof_normal.png",
        orm_file="vn_materials_roof_orm.png",
        emission_strength=0.0,
        normal_strength=0.92,
        double_sided=False,
    )


def make_mat_facades_res(emission_strength: float = 0.12):
    return gc.make_pbr_mat(
        "mat_facades_res",
        albedo_file="vn_facades_res_albedo.jpg",
        normal_file="vn_facades_res_normal.png",
        orm_file="vn_facades_res_orm.png",
        emissive_file="vn_facades_res_emissive.png" if emission_strength > 0.0 else None,
        emission_strength=emission_strength,
        normal_strength=0.88,
        double_sided=False,
    )


def make_mat_foliage_mask():
    return gc.make_pbr_mat(
        "mat_foliage_mask",
        albedo_file="vn_foliage_atlas_rgba.png",
        metallic=0.0,
        roughness=0.68,
        use_alpha=True,
        double_sided=True,
    )


def make_mat_foliage_bark():
    return gc.make_pbr_mat(
        "mat_foliage_bark",
        albedo_file="vn_foliage_bark_albedo.jpg",
        normal_file="vn_foliage_bark_normal.png",
        metallic=0.0,
        roughness=0.88,
        normal_strength=0.95,
        double_sided=False,
    )


def make_mat_lamp_emissive():
    return gc.make_pbr_mat(
        "mat_lamp_emissive",
        albedo_file=None,
        base_color=(1.0, 0.96, 0.88, 1.0),
        metallic=0.0,
        roughness=0.22,
        emission_color=(1.0, 0.93, 0.76, 1.0),
        emission_strength=2.5,
        double_sided=False,
    )


# ===========================================================================
# REUSABLE 3D ARCHITECTURAL, MACHINERY & ORGANIC HELPERS (Godot Metric Space)
# ===========================================================================
def add_tri_g(bm, p0, p1, p2, uv0, uv1, uv2, mat_idx=0):
    verts = [bm.verts.new(gc.g2b(*p)) for p in (p0, p1, p2)]
    f = bm.faces.new(verts)
    f.material_index = mat_idx
    uv_layer = bm.loops.layers.uv.verify()
    for lp, uv in zip(f.loops, (uv0, uv1, uv2)):
        lp[uv_layer].uv = uv
    return f


def add_box_rot_y(
    bm,
    center_g,
    size_g,
    yaw_deg: float,
    mat_idx: int = 0,
    uv_front=(0.0, 0.0, 1.0, 1.0),
    uv_back=None,
    uv_left=None,
    uv_right=None,
    uv_top=None,
    uv_bottom=None,
    skip_bottom: bool = False,
):
    """Add a Y-rotated 3D box in Godot space (yaw_deg around Godot +Y) with exact per-face UVs."""
    cx, cy, cz = center_g
    hx, hy, hz = size_g[0] * 0.5, size_g[1] * 0.5, size_g[2] * 0.5
    ang = math.radians(yaw_deg)
    ca, sa = math.cos(ang), math.sin(ang)

    def xform(lx, ly, lz):
        return (cx + lx * ca + lz * sa, cy + ly, cz - lx * sa + lz * ca)

    uv_back = uv_back or uv_front
    uv_left = uv_left or uv_front
    uv_right = uv_right or uv_left
    uv_top = uv_top or uv_front
    uv_bottom = uv_bottom or uv_top

    p000 = xform(-hx, -hy, -hz)
    p100 = xform(hx, -hy, -hz)
    p110 = xform(hx, hy, -hz)
    p010 = xform(-hx, hy, -hz)
    p001 = xform(-hx, -hy, hz)
    p101 = xform(hx, -hy, hz)
    p111 = xform(hx, hy, hz)
    p011 = xform(-hx, hy, hz)

    gc.bm_add_quad_g(bm, p001, p101, p111, p011, uv_front, mat_idx)
    gc.bm_add_quad_g(bm, p100, p000, p010, p110, uv_back, mat_idx)
    gc.bm_add_quad_g(bm, p101, p100, p110, p111, uv_right, mat_idx)
    gc.bm_add_quad_g(bm, p000, p001, p011, p010, uv_left, mat_idx)
    gc.bm_add_quad_g(bm, p011, p111, p110, p010, uv_top, mat_idx)
    if not skip_bottom:
        gc.bm_add_quad_g(bm, p000, p100, p101, p001, uv_bottom, mat_idx)


def add_solid_sloped_slab_z(
    bm, x0, x1, y_front, z_front, y_back, z_back, thick, mat_top, uv_top, mat_trim, uv_trim
):
    """3D watertight sloped slab spanning X:[x0..x1], Z:[z_back..z_front] (z_front > z_back)."""
    t_fl, t_fr = (x0, y_front, z_front), (x1, y_front, z_front)
    t_br, t_bl = (x1, y_back, z_back), (x0, y_back, z_back)
    b_fl, b_fr = (x0, y_front - thick, z_front), (x1, y_front - thick, z_front)
    b_br, b_bl = (x1, y_back - thick, z_back), (x0, y_back - thick, z_back)
    gc.bm_add_quad_g(bm, t_fl, t_fr, t_br, t_bl, uv_top, mat_top)
    gc.bm_add_quad_g(bm, b_bl, b_br, b_fr, b_fl, uv_trim, mat_trim)
    gc.bm_add_quad_g(bm, b_fl, b_fr, t_fr, t_fl, uv_trim, mat_trim)
    gc.bm_add_quad_g(bm, b_br, b_bl, t_bl, t_br, uv_trim, mat_trim)
    gc.bm_add_quad_g(bm, b_fr, b_br, t_br, t_fr, uv_trim, mat_trim)
    gc.bm_add_quad_g(bm, b_bl, b_fl, t_fl, t_bl, uv_trim, mat_trim)


def add_solid_sloped_slab_x(
    bm, z0, z1, x_low, y_low, x_high, y_high, thick, mat_top, uv_top, mat_trim, uv_trim
):
    """3D watertight sloped slab spanning Z:[z0..z1] sloping along X."""
    if x_low < x_high:
        t_bl, t_br = (x_low, y_low, z0), (x_low, y_low, z1)
        t_tr, t_tl = (x_high, y_high, z1), (x_high, y_high, z0)
    else:
        t_bl, t_br = (x_low, y_low, z1), (x_low, y_low, z0)
        t_tr, t_tl = (x_high, y_high, z0), (x_high, y_high, z1)
    b_bl = (t_bl[0], t_bl[1] - thick, t_bl[2])
    b_br = (t_br[0], t_br[1] - thick, t_br[2])
    b_tr = (t_tr[0], t_tr[1] - thick, t_tr[2])
    b_tl = (t_tl[0], t_tl[1] - thick, t_tl[2])
    gc.bm_add_quad_g(bm, t_bl, t_br, t_tr, t_tl, uv_top, mat_top)
    gc.bm_add_quad_g(bm, b_tl, b_tr, b_br, b_bl, uv_trim, mat_trim)
    gc.bm_add_quad_g(bm, b_bl, b_br, t_br, t_bl, uv_trim, mat_trim)
    gc.bm_add_quad_g(bm, b_tr, b_tl, t_tl, t_tr, uv_trim, mat_trim)
    gc.bm_add_quad_g(bm, b_br, b_tr, t_tr, t_br, uv_trim, mat_trim)
    gc.bm_add_quad_g(bm, b_tl, b_bl, t_bl, t_tl, uv_trim, mat_trim)


def add_pitched_gable_roof(
    bm, cx, cz, width, depth, y_eave, ridge_h, ov_x, ov_z,
    mat_roof, uv_roof, mat_wall, uv_wall, ridge_along="X", thick=0.16, include_gables=True
):
    """Solid 3D overhanging gable roof with optional gable wall triangles and ridge beam."""
    hx, hz = width * 0.5, depth * 0.5
    u0, v0, u1, v1 = uv_wall
    um = 0.5 * (u0 + u1)
    if ridge_along == "X":
        x0, x1 = cx - hx - ov_x, cx + hx + ov_x
        add_solid_sloped_slab_z(
            bm, x0, x1, y_eave, cz + hz + ov_z, y_eave + ridge_h, cz, thick, mat_roof, uv_roof, mat_wall, uv_wall
        )
        tb_fl, tb_fr = (x1, y_eave, cz - hz - ov_z), (x0, y_eave, cz - hz - ov_z)
        tb_br, tb_bl = (x0, y_eave + ridge_h, cz), (x1, y_eave + ridge_h, cz)
        bb_fl = (tb_fl[0], tb_fl[1] - thick, tb_fl[2])
        bb_fr = (tb_fr[0], tb_fr[1] - thick, tb_fr[2])
        bb_br = (tb_br[0], tb_br[1] - thick, tb_br[2])
        bb_bl = (tb_bl[0], tb_bl[1] - thick, tb_bl[2])
        gc.bm_add_quad_g(bm, tb_fl, tb_fr, tb_br, tb_bl, uv_roof, mat_roof)
        gc.bm_add_quad_g(bm, bb_bl, bb_br, bb_fr, bb_fl, uv_wall, mat_wall)
        gc.bm_add_quad_g(bm, bb_fl, bb_fr, tb_fr, tb_fl, uv_wall, mat_wall)
        gc.bm_add_quad_g(bm, bb_fr, bb_br, tb_br, tb_fr, uv_wall, mat_wall)
        gc.bm_add_quad_g(bm, bb_bl, bb_fl, tb_fl, tb_bl, uv_wall, mat_wall)
        if include_gables:
            xr, xl = cx + hx, cx - hx
            add_tri_g(bm, (xr, y_eave - 0.05, cz + hz), (xr, y_eave - 0.05, cz - hz),
                      (xr, y_eave + ridge_h - 0.05, cz), (u0, v0), (u1, v0), (um, v1), mat_wall)
            add_tri_g(bm, (xl, y_eave - 0.05, cz - hz), (xl, y_eave - 0.05, cz + hz),
                      (xl, y_eave + ridge_h - 0.05, cz), (u0, v0), (u1, v0), (um, v1), mat_wall)
        gc.bm_add_box_uv_g(bm, (cx, y_eave + ridge_h + 0.08, cz), (width + 2.0 * ov_x + 0.06, 0.16, 0.24), mat_roof, uv_roof)
    else:
        z0, z1 = cz - hz - ov_z, cz + hz + ov_z
        add_solid_sloped_slab_x(
            bm, z0, z1, cx - hx - ov_x, y_eave, cx, y_eave + ridge_h, thick, mat_roof, uv_roof, mat_wall, uv_wall
        )
        add_solid_sloped_slab_x(
            bm, z0, z1, cx + hx + ov_x, y_eave, cx, y_eave + ridge_h, thick, mat_roof, uv_roof, mat_wall, uv_wall
        )
        if include_gables:
            zf, zb = cz + hz, cz - hz
            add_tri_g(bm, (cx - hx, y_eave - 0.05, zf), (cx + hx, y_eave - 0.05, zf),
                      (cx, y_eave + ridge_h - 0.05, zf), (u0, v0), (u1, v0), (um, v1), mat_wall)
            add_tri_g(bm, (cx + hx, y_eave - 0.05, zb), (cx - hx, y_eave - 0.05, zb),
                      (cx, y_eave + ridge_h - 0.05, zb), (u0, v0), (u1, v0), (um, v1), mat_wall)
        gc.bm_add_box_uv_g(bm, (cx, y_eave + ridge_h + 0.08, cz), (0.24, 0.16, depth + 2.0 * ov_z + 0.06), mat_roof, uv_roof)


def add_hip_roof(bm, cx, cz, width, depth, y_eave, ridge_h, ov, mat_roof, uv_roof, mat_trim, uv_trim):
    """Authentic 4-slope hipped roof with overhanging eaves & ridge cap."""
    hx = width * 0.5 + ov
    hz = depth * 0.5 + ov
    ridge_half_x = max(0.35, hx - hz * 0.65)
    y_top = y_eave + ridge_h
    u0, v0, u1, v1 = uv_roof
    um = 0.5 * (u0 + u1)
    gc.bm_add_box_uv_g(bm, (cx, y_eave - 0.10, cz), (hx * 2.0, 0.20, hz * 2.0), mat_trim, uv_trim, skip_top=True)
    fl, fr = (cx - hx, y_eave, cz + hz), (cx + hx, y_eave, cz + hz)
    br, bl = (cx + hx, y_eave, cz - hz), (cx - hx, y_eave, cz - hz)
    rl, rr = (cx - ridge_half_x, y_top, cz), (cx + ridge_half_x, y_top, cz)
    gc.bm_add_quad_g(bm, fl, fr, rr, rl, uv_roof, mat_roof)
    gc.bm_add_quad_g(bm, br, bl, rl, rr, uv_roof, mat_roof)
    add_tri_g(bm, fr, br, rr, (u0, v0), (u1, v0), (um, v1), mat_roof)
    add_tri_g(bm, bl, fl, rl, (u0, v0), (u1, v0), (um, v1), mat_roof)
    gc.bm_add_box_uv_g(bm, (cx, y_top + 0.06, cz), (ridge_half_x * 2.0 + 0.20, 0.14, 0.20), mat_roof, uv_roof)


def add_sign_panel(bm, cx, cy, cz, width, height, depth, mat_sign, uv_sign, uv_edge, axis="Z", double_faced=True):
    """Crisp 3D framed signboard reading forward left-to-right."""
    if axis == "Z":
        gc.bm_add_box_uv_g(
            bm, (cx, cy, cz), (width, height, depth), mat_sign,
            uv_front=uv_sign,
            uv_back=uv_sign if double_faced else uv_edge,
            uv_left=uv_edge, uv_right=uv_edge, uv_top=uv_edge, uv_bottom=uv_edge,
        )
    else:
        gc.bm_add_box_uv_g(
            bm, (cx, cy, cz), (depth, height, width), mat_sign,
            uv_front=uv_edge, uv_back=uv_edge,
            uv_right=uv_sign,
            uv_left=uv_sign if double_faced else uv_edge,
            uv_top=uv_edge, uv_bottom=uv_edge,
        )


def add_vn_flag(bm, pole_x, y_base, pole_z, pole_h, mat_pole, uv_pole, mat_sign, uv_flag):
    """Add an iconic vertical steel flagpole + crisp double-faced 3D waving Vietnamese National Flag."""
    gc.bm_add_cyl_uv_g(bm, (pole_x, y_base + pole_h * 0.5, pole_z), 0.045, 0.032, pole_h, axis_g="Y", segs=6, mat_idx=mat_pole, uv_box=uv_pole)
    fy = y_base + pole_h - 0.58
    # Flag flutters along +X with 2-segment gentle wave (zero double-sided flag required: thin solid 0.03m slab!)
    gc.bm_add_box_uv_g(
        bm, (pole_x + 0.78, fy, pole_z), (1.48, 0.96, 0.035), mat_sign,
        uv_front=uv_flag, uv_back=uv_flag,
        uv_left=UV_S2_SW_RED, uv_right=UV_S2_SW_RED, uv_top=UV_S2_SW_RED, uv_bottom=UV_S2_SW_RED,
    )


def add_recessed_bay(bm, cx, y0, y1, z_face, bay_w, recess_d, mat_jamb, uv_jamb, mat_panel, uv_panel, eyebrow=True):
    """Crisp proud 3D architectural recessed window/door/shutter bay on a +Z wall (100% visible, zero box occlusion!)."""
    x0, x1 = cx - bay_w * 0.5, cx + bay_w * 0.5
    z_panel = z_face + 0.04
    z_frame = z_face + max(0.18, recess_d)
    fw = 0.14
    # Photographic window / dark glass / steel rolling shutter panel seated cleanly proud of wall (+0.04m)
    gc.bm_add_quad_g(bm, (x0, y0, z_panel), (x1, y0, z_panel), (x1, y1, z_panel), (x0, y1, z_panel), uv_panel, mat_panel)
    # 3D projecting deep shadow surround frame (left & right jamb pilasters + top lintel + bottom sill!)
    d_fr = z_frame - z_face
    zc_fr = z_face + d_fr * 0.5
    jy0 = max(0.0, y0 - 0.04)
    jy1 = y1 + 0.04
    jh = jy1 - jy0
    gc.bm_add_box_uv_g(bm, (x0 - fw * 0.5, jy0 + jh * 0.5, zc_fr), (fw, jh, d_fr), mat_jamb, uv_jamb)
    gc.bm_add_box_uv_g(bm, (x1 + fw * 0.5, jy0 + jh * 0.5, zc_fr), (fw, jh, d_fr), mat_jamb, uv_jamb)
    if eyebrow:
        gc.bm_add_box_uv_g(bm, (cx, y1 + 0.07, z_face + d_fr * 0.65), (bay_w + 2.0 * fw + 0.22, 0.14, d_fr * 1.30), mat_jamb, uv_jamb)
        gc.bm_add_box_uv_g(bm, (cx, y0 - 0.05, z_face + d_fr * 0.55), (bay_w + 2.0 * fw + 0.10, 0.10, d_fr * 1.10), mat_jamb, uv_jamb)
    else:
        gc.bm_add_box_uv_g(bm, (cx, y1 + 0.06, zc_fr), (bay_w + 2.0 * fw, 0.12, d_fr), mat_jamb, uv_jamb)


def add_balcony_3d(bm, cx, y_floor, z_wall, width, depth, rail_h, mat_slab, uv_slab, mat_rail, uv_rail, n_pickets=6):
    """Protruding 3D concrete balcony slab with wrought-iron railing posts."""
    slab_t = 0.16
    zc = z_wall + depth * 0.5
    zf = z_wall + depth
    x0, x1 = cx - width * 0.5, cx + width * 0.5
    gc.bm_add_box_uv_g(bm, (cx, y_floor - slab_t * 0.5, zc), (width, slab_t, depth), mat_slab, uv_slab)
    r_z = zf - 0.06
    gc.bm_add_box_uv_g(bm, (cx, y_floor + rail_h, r_z), (width, 0.055, 0.055), mat_rail, uv_rail)
    gc.bm_add_box_uv_g(bm, (cx, y_floor + 0.12, r_z), (width, 0.045, 0.045), mat_rail, uv_rail)
    for sx in (x0 + 0.04, x1 - 0.04):
        gc.bm_add_box_uv_g(bm, (sx, y_floor + rail_h, zc), (0.05, 0.055, depth), mat_rail, uv_rail)
    for i in range(n_pickets):
        px = x0 + 0.05 + (width - 0.10) * (i / max(1, n_pickets - 1))
        wp = 0.055 if i in (0, n_pickets - 1) else 0.032
        gc.bm_add_box_uv_g(bm, (px, y_floor + rail_h * 0.5, r_z), (wp, rail_h, wp), mat_rail, uv_rail)


def add_inox_water_tank(bm, cx, y_base, cz, mat_idx, uv_tank, uv_frame):
    """Iconic Vietnamese rooftop horizontal Inox water tank on 4-legged steel cradle."""
    for lx in (-0.40, 0.40):
        for lz in (-0.26, 0.26):
            gc.bm_add_box_uv_g(bm, (cx + lx, y_base + 0.26, cz + lz), (0.05, 0.52, 0.05), mat_idx, uv_frame, skip_bottom=True)
    gc.bm_add_cyl_uv_g(bm, (cx, y_base + 0.86, cz), 0.38, 0.38, 1.36, axis_g="X", segs=8, mat_idx=mat_idx, uv_box=uv_tank)


def add_fuel_dispenser(bm, cx, y_base, cz, mat_ind, mat_sign, accent_uv, axis_x_face=False):
    """Detailed 3D Vietnamese petrol dispenser pump with recessed screen, overhead hose arch & bollards."""
    w, d = (0.58, 1.05) if axis_x_face else (1.05, 0.58)
    # Main lower pedestal & upper canopy head
    gc.bm_add_box_uv_g(bm, (cx, y_base + 0.52, cz), (w, 1.04, d), mat_ind, UV_IND_WHITE_ALU, skip_bottom=True)
    gc.bm_add_box_uv_g(bm, (cx, y_base + 1.36, cz), (w * 0.94, 0.64, d * 0.92), mat_ind, UV_IND_GLASS_BOT)
    gc.bm_add_box_uv_g(bm, (cx, y_base + 1.84, cz), (w * 1.04, 0.34, d * 1.04), mat_ind, accent_uv)
    # Side hose pipes framing dispenser
    off = (0.0, 0.54) if axis_x_face else (0.54, 0.0)
    for s in (-1.0, 1.0):
        gc.bm_add_box_uv_g(bm, (cx + s * off[0], y_base + 1.15, cz + s * off[1]), (0.07, 1.15, 0.07), mat_sign, UV_S2_SW_DARK)


def add_excavator_3d(bm, cx, y_base, cz, yaw_deg, scale_s, mat_ind, uv_body, mat_roof, boom_pitch=1.0):
    """Detailed low-poly (~230 tris) 3D articulated crawler excavator rotated cleanly by yaw_deg."""
    ang = math.radians(yaw_deg)
    ca, sa = math.cos(ang), math.sin(ang)

    def xpt(lx, ly, lz):
        sx, sy, sz = lx * scale_s, ly * scale_s, lz * scale_s
        return (cx + sx * ca + sz * sa, y_base + sy, cz - sx * sa + sz * ca)

    # Twin heavy black rubber/steel caterpillar tracks flush on pad
    for tx in (-1.02, 1.02):
        add_box_rot_y(bm, xpt(tx, 0.42, 0.0), (0.56 * scale_s, 0.84 * scale_s, 3.65 * scale_s), yaw_deg, mat_ind, UV_IND_TIRE, skip_bottom=True)
    # Undercarriage chassis + slewing house
    add_box_rot_y(bm, xpt(0.0, 0.72, 0.0), (1.65 * scale_s, 0.42 * scale_s, 2.10 * scale_s), yaw_deg, mat_ind, UV_IND_TIRE)
    add_box_rot_y(bm, xpt(0.0, 1.62, -0.45), (2.35 * scale_s, 1.24 * scale_s, 2.85 * scale_s), yaw_deg, mat_ind, uv_body)
    # Rear counterweight band
    add_box_rot_y(bm, xpt(0.0, 1.62, -1.98), (2.28 * scale_s, 1.05 * scale_s, 0.42 * scale_s), yaw_deg, mat_ind, UV_IND_TIRE)
    # Operator cab with dark glass windows + roof visor
    add_box_rot_y(bm, xpt(-0.62, 2.16, 0.58), (0.98 * scale_s, 1.56 * scale_s, 1.42 * scale_s), yaw_deg, mat_ind, UV_IND_GLASS_TOP)
    add_box_rot_y(bm, xpt(-0.62, 2.98, 0.58), (1.06 * scale_s, 0.14 * scale_s, 1.50 * scale_s), yaw_deg, mat_ind, uv_body)
    # Articulated hydraulic boom, stick arm, lift cylinder & digging bucket!
    p_base = xpt(0.36, 1.65, 0.65)
    p_elbow = xpt(0.36, 1.65 + 3.45 * boom_pitch, 2.55)
    p_wrist = xpt(0.36, 1.65 + 1.15 * boom_pitch, 4.15)
    p_cyl0 = xpt(0.36, 1.38, 1.05)
    p_cyl1 = xpt(0.36, 1.65 + 2.15 * boom_pitch, 1.80)
    gc.bm_add_beam_g(bm, p_base, p_elbow, 0.42 * scale_s, mat_ind, uv_body)
    gc.bm_add_beam_g(bm, p_elbow, p_wrist, 0.30 * scale_s, mat_ind, uv_body)
    gc.bm_add_beam_g(bm, p_cyl0, p_cyl1, 0.13 * scale_s, mat_roof, UV_MAT_ZINC_CORR)
    add_box_rot_y(bm, xpt(0.36, 1.65 + 0.65 * boom_pitch, 4.28), (0.96 * scale_s, 0.78 * scale_s, 0.86 * scale_s), yaw_deg, mat_ind, UV_IND_TIRE)


def add_mini_truck_3d(bm, cx, y_base, cz, yaw_deg, mat_ind, mat_sign, cab_uv, box_uv, is_flatbed=False):
    """Compact (~175 tris) 3D commercial Vietnamese truck for showroom display pads."""
    ang = math.radians(yaw_deg)
    ca, sa = math.cos(ang), math.sin(ang)

    def xpt(lx, ly, lz):
        return (cx + lx * ca + lz * sa, y_base + ly, cz - lx * sa + lz * ca)

    # Forward cab (+Z = front)
    add_box_rot_y(bm, xpt(0.0, 1.58, 2.35), (2.10, 1.92, 1.85), yaw_deg, mat_sign, cab_uv)
    add_box_rot_y(bm, xpt(0.0, 1.98, 3.29), (1.90, 0.86, 0.08), yaw_deg, mat_ind, UV_IND_GLASS_TOP)
    add_box_rot_y(bm, xpt(0.0, 0.92, 3.28), (2.06, 0.42, 0.14), yaw_deg, mat_ind, UV_IND_TIRE)
    # Steel chassis rail
    add_box_rot_y(bm, xpt(0.0, 0.78, -0.35), (1.76, 0.34, 6.20), yaw_deg, mat_ind, UV_IND_TIRE)
    # Cargo box or stake-side flatbed
    if is_flatbed:
        add_box_rot_y(bm, xpt(0.0, 1.32, -1.05), (2.18, 0.72, 4.75), yaw_deg, mat_ind, box_uv)
    else:
        add_box_rot_y(bm, xpt(0.0, 2.15, -1.05), (2.22, 2.30, 4.75), yaw_deg, mat_ind, box_uv)
    # 4 circular wheels (octagonal cylinders flush at y_base)
    for wx in (-0.95, 0.95):
        for wz in (2.25, -2.15):
            # Wheel box/octagonal aligned roughly with yaw
            add_box_rot_y(bm, xpt(wx, 0.44, wz), (0.32, 0.88, 0.88), yaw_deg, mat_ind, UV_IND_TIRE)


def add_domed_leaf_cluster(bm, center_g, radius_w, radius_h, yaw_deg, tilt_deg, mat_idx, uv_box):
    """Volumetric cupped/domed 3D leaf bouquet (4 bent quads = 8 tris) - ZERO flat planes!"""
    cx, cy, cz = center_g
    rot_m = Matrix.Rotation(math.radians(yaw_deg), 3, "Y") @ Matrix.Rotation(math.radians(tilt_deg), 3, "X")
    u0, v0, u1, v1 = uv_box
    um = 0.5 * (u0 + u1)
    for arch_ang in (0.0, 90.0):
        ar = rot_m @ Matrix.Rotation(math.radians(arch_ang), 3, "Y")
        pts_local = [
            Vector((-radius_w, -radius_h * 0.55, -radius_w * 0.18)),
            Vector((0.0, -radius_h * 0.30, radius_w * 0.14)),
            Vector((radius_w, -radius_h * 0.55, -radius_w * 0.18)),
            Vector((-radius_w * 0.90, radius_h * 0.45, -radius_w * 0.12)),
            Vector((0.0, radius_h * 0.72, radius_w * 0.18)),
            Vector((radius_w * 0.90, radius_h * 0.45, -radius_w * 0.12)),
        ]
        pts_w = [(cx + (ar @ p).x, cy + (ar @ p).y, cz + (ar @ p).z) for p in pts_local]
        gc.bm_add_quad_g(bm, pts_w[0], pts_w[1], pts_w[4], pts_w[3], (u0, v0, um, v1), mat_idx)
        gc.bm_add_quad_g(bm, pts_w[1], pts_w[2], pts_w[5], pts_w[4], (um, v0, u1, v1), mat_idx)


def add_coconut_frond(bm, origin_g, yaw_deg, pitch_up_deg, length_m, width_m, droop_m, mat_idx, uv_box):
    """Gracefully arched 3D V-folded coconut palm frond (3 longitudinal segs = 12 tris)."""
    ox, oy, oz = origin_g
    yaw = math.radians(yaw_deg)
    pitch = math.radians(pitch_up_deg)
    fwd = Vector((math.sin(yaw), 0.0, math.cos(yaw)))
    side = Vector((math.cos(yaw), 0.0, -math.sin(yaw)))
    u0, v0, u1, v1 = uv_box
    um = 0.5 * (u0 + u1)

    n_seg = 3
    rows = []
    for i in range(n_seg + 1):
        t = i / n_seg
        dist = length_m * t
        y_off = math.sin(pitch) * dist - droop_m * (t * t)
        w_cur = width_m * (0.32 + 0.88 * math.sin(math.pi * min(0.95, t * 0.88 + 0.10)))
        v_dip = 0.16 * w_cur
        center = Vector((ox, oy, oz)) + fwd * (dist * math.cos(pitch * 0.62)) + Vector((0.0, y_off, 0.0))
        pl = center - side * (w_cur * 0.5) - Vector((0.0, v_dip, 0.0))
        pm = center
        pr = center + side * (w_cur * 0.5) - Vector((0.0, v_dip, 0.0))
        rows.append(((pl.x, pl.y, pl.z), (pm.x, pm.y, pm.z), (pr.x, pr.y, pr.z)))

    for i in range(n_seg):
        tv0 = v0 + (v1 - v0) * (i / n_seg)
        tv1 = v0 + (v1 - v0) * ((i + 1) / n_seg)
        l0, m0, r0 = rows[i]
        l1, m1, r1 = rows[i + 1]
        gc.bm_add_quad_g(bm, l0, m0, m1, l1, (u0, tv0, um, tv1), mat_idx)
        gc.bm_add_quad_g(bm, m0, r0, r1, m1, (um, tv0, u1, tv1), mat_idx)


# ===========================================================================
# A. 8 NEW STAGE 2 HERO LANDMARKS (assets/world_vn/landmarks/)
# ===========================================================================

def build_01_hero_den_hung_gate():
    """1. hero_den_hung_gate.glb (~22m W x 10.5m H x 5.0m D; WIDE drive-through >= 11m W x 6.5m H)."""
    gc.clear_scene_safely()
    m_sub = make_mat_suburban()       # 0 (granite piers, royal-blue/terracotta curved eaves, ochre wall)
    m_sign = make_mat_signs_km02(True) # 1 ("KHU TUONG NIEM CAC VUA HUNG")
    m_roof = make_mat_materials_roof() # 2 (concrete curbs & trim)
    bm = bmesh.new()

    # Central opening strictly X in [-5.80..+5.80] (11.6m W >= 11.0m) x Y in [0..6.75m] (6.75m H >= 6.5m)!
    for side in (-1.0, 1.0):
        px = side * 6.90
        # Stepped ceremonial granite pier base & main shaft (X inner face = +-5.80m!)
        gc.bm_add_box_uv_g(bm, (px, 0.35, 0.0), (2.20, 0.70, 3.20), 0, UV_SUB_GRANITE, skip_bottom=True)
        gc.bm_add_box_uv_g(bm, (px, 4.45, 0.0), (1.92, 7.50, 2.50), 0, UV_SUB_GRANITE, skip_bottom=True)
        # Carved corner stone pilasters
        for dx in (-0.82, 0.82):
            for dz in (-1.15, 1.15):
                gc.bm_add_box_uv_g(bm, (px + dx, 4.45, dz), (0.34, 7.60, 0.34), 0, UV_SUB_STONE_COL, skip_bottom=True)
        # Pier top corbel capital & royal-blue tiered temple cap roof (Y = 8.20..9.60m)
        gc.bm_add_box_uv_g(bm, (px, 8.35, 0.0), (2.45, 0.34, 3.05), 0, UV_SUB_GRANITE)
        add_hip_roof(bm, px, 0.0, 2.35, 2.85, 8.65, 0.95, 0.35, 0, UV_SUB_BLUE_EAVE, 0, UV_SUB_GRANITE)

        # Flanking ceremonial wing walls (|X| = 7.85..10.90m, H = 3.90m) + royal-blue eaves + front planter plinth!
        wx = side * 9.35
        gc.bm_add_box_uv_g(bm, (wx, 0.28, 0.0), (3.10, 0.56, 1.35), 2, UV_MAT_CONCRETE, skip_bottom=True)
        gc.bm_add_box_uv_g(bm, (wx, 2.10, 0.0), (2.95, 3.10, 0.92), 0, UV_SUB_OCHRE_WALL, skip_bottom=True)
        add_pitched_gable_roof(bm, wx, 0.0, 3.15, 1.35, 3.72, 0.65, 0.28, 0.35, 0, UV_SUB_BLUE_EAVE, 0, UV_SUB_GRANITE, "X")
        # Outer end stone bollard pillar at X = +-10.85m
        gc.bm_add_box_uv_g(bm, (side * 10.72, 2.25, 0.0), (0.68, 4.50, 1.20), 0, UV_SUB_STONE_COL, skip_bottom=True)
        # Front landscaped stone planter plinth (Z = +1.45..+2.45m -> total D = 4.90m)
        gc.bm_add_box_uv_g(bm, (wx, 0.36, 1.85), (2.90, 0.72, 1.25), 0, UV_SUB_GRANITE, skip_bottom=True)
        gc.bm_add_box_uv_g(bm, (wx, 0.36, -1.85), (2.90, 0.72, 1.25), 0, UV_SUB_GRANITE, skip_bottom=True)

    # Sculpted arched ceremonial cross-lintel beam spanning X = -8.2..+8.2m (bottom strictly Y = 6.75m >= 6.50m!)
    gc.bm_add_box_uv_g(bm, (0.0, 7.95, 0.0), (14.40, 2.40, 2.15), 0, UV_SUB_GRANITE)
    # Sculpted gentle corbelled arch shoulders on inner pier corners (strictly |X| >= 5.80m!)
    for side in (-1.0, 1.0):
        gc.bm_add_box_uv_g(bm, (side * 5.98, 6.45, 0.0), (0.34, 0.60, 2.05), 0, UV_SUB_STONE_COL)
    # Decorative gold-bordered blue ceremonial signboard facing BOTH +Z and -Z!
    add_sign_panel(bm, 0.0, 7.95, 1.14, 9.60, 1.85, 0.18, 1, UV_S2_DEN_HUNG, UV_S2_SW_BLUE, "Z", False)
    add_sign_panel(bm, 0.0, 7.95, -1.14, 9.60, 1.85, 0.18, 1, UV_S2_DEN_HUNG, UV_S2_SW_BLUE, "Z", True)

    # Sweeping ceremonial royal-blue glazed curved hipped roof crowning the central arch (Y = 9.15..10.55m!)
    add_hip_roof(bm, 0.0, 0.0, 15.60, 2.80, 9.20, 1.32, 0.65, 0, UV_SUB_BLUE_EAVE, 0, UV_SUB_TERRA_EAVE)
    # Traditional Vietnamese lotus/sun ridge finial ornament at center apex
    gc.bm_add_box_uv_g(bm, (0.0, 10.62, 0.0), (1.40, 0.24, 0.28), 0, UV_SUB_TERRA_EAVE)

    return gc.export_world_glb(
        "Hero_DenHung_Gate", bm, [m_sub, m_sign, m_roof],
        os.path.join(LANDMARKS_DIR, "hero_den_hung_gate.glb"),
        orm_mat_map=ORM_MAP,
    )


def build_02_hero_tram_xang_hiep_phu():
    """2. hero_tram_xang_hiep_phu.glb (~24m W x 7.5m H x 16m D; LIVE DRIVE-THROUGH FUEL PAD!).
    Center fuel lane along X-axis with Z in [-4.5..+4.5] 100% OPEN >= 5.2m vertical clearance!
    Twin fuel pump islands at Z=-5.0 & Z=+5.0 (4 dispensers), white parapet + emerald fascia, VN flag, rear office.
    """
    gc.clear_scene_safely()
    m_ind = make_mat_industrial()       # 0
    m_sign = make_mat_signs_km02(True)  # 1
    m_roof = make_mat_materials_roof()  # 2
    m_led = make_mat_lamp_emissive()    # 3
    bm = bmesh.new()

    # 1. Twin parallel fuel pump islands strictly OUTSIDE Z in [-4.50..+4.50]!
    # Centered at Z = +-5.05m with D = 0.96m -> inner edge at +-4.57m (9.14m wide clear lane!)
    for iz in (-5.05, 5.05):
        # Concrete pump island curb flush at Y = 0.0..0.22m (length 19.6m along X)
        gc.bm_add_box_uv_g(bm, (0.0, 0.11, iz), (19.60, 0.22, 0.96), 2, UV_MAT_CONCRETE, skip_bottom=True)
        # Yellow-black chevron end bumpers on each island
        for ex in (-9.85, 9.85):
            gc.bm_add_box_uv_g(bm, (ex, 0.12, iz), (0.34, 0.24, 0.98), 1, UV_S2_CHEVRON, skip_bottom=True)
            gc.bm_add_cyl_uv_g(bm, (ex, 0.56, iz), 0.08, 0.08, 0.72, axis_g="Y", segs=6, mat_idx=1, uv_box=UV_S2_SW_YELLOW)
        # 3 heavy steel canopy columns standing squarely on the island (Y = 0.22..5.48m)
        for cx in (-8.40, 0.0, 8.40):
            gc.bm_add_box_uv_g(bm, (cx, 2.85, iz), (0.52, 5.26, 0.52), 0, UV_IND_WHITE_ALU, skip_bottom=True)
            gc.bm_add_box_uv_g(bm, (cx, 0.65, iz), (0.58, 0.86, 0.58), 0, UV_IND_EMERALD, skip_bottom=True)
        # 2 detailed 3D fuel dispensers per island (4 total!) facing the central X drive lane
        for dx in (-4.20, 4.20):
            add_fuel_dispenser(bm, dx, 0.22, iz, 0, 1, UV_IND_EMERALD, axis_x_face=False)

    # 2. High White Parapet + Emerald-Green Fascia Drive-Through Canopy (soffit strictly Y = 5.45m >= 5.20m!)
    # Lower canopy ceiling deck (W = 24.0m, D = 12.2m -> Z in [-6.1..+6.1], Y = 5.45..6.35m)
    gc.bm_add_box_uv_g(
        bm, (0.0, 5.90, 0.0), (24.0, 0.90, 12.20), 0,
        uv_front=UV_IND_EMERALD, uv_back=UV_IND_EMERALD,
        uv_left=UV_IND_EMERALD, uv_right=UV_IND_EMERALD,
        uv_top=UV_IND_WHITE_ALU, uv_bottom=UV_IND_WHITE_ALU,
    )
    # Recessed warm-white overhead LED canopy lights at Y = 5.42m (6 panels over the drive lanes)
    for lx in (-7.2, 0.0, 7.2):
        for lz in (-2.2, 2.2):
            gc.bm_add_box_uv_g(bm, (lx, 5.43, lz), (2.40, 0.05, 0.65), 3, (0.0, 0.0, 1.0, 1.0))

    # Signature tall pure-white stepped parapet fascia rising above emerald band (Y = 6.35..7.50m)
    gc.bm_add_box_uv_g(bm, (0.0, 6.92, 0.0), (24.2, 1.16, 12.40), 0, UV_IND_WHITE_ALU)
    # Crisp front (+Z = +6.24m) combined Hiep Phu 2 signage (White Top + Emerald Bottom!)
    add_sign_panel(bm, 0.0, 6.48, 6.26, 19.60, 2.02, 0.14, 1, UV_S2_HIEP_PHU_FULL, UV_S2_SW_WHITE, "Z", False)
    # Side canopy signage on +X and -X approaches so arriving drivers along X-axis read it immediately!
    add_sign_panel(bm, -12.16, 6.48, 0.0, 10.80, 1.95, 0.14, 1, UV_S2_HIEP_PHU_FULL, UV_S2_SW_WHITE, "X", True)
    add_sign_panel(bm, 12.16, 6.48, 0.0, 10.80, 1.95, 0.14, 1, UV_S2_HIEP_PHU_FULL, UV_S2_SW_WHITE, "X", False)

    # Rooftop Vietnamese National Flag flying proudly atop white parapet (matches real photo!)
    add_vn_flag(bm, 5.80, 7.50, 5.60, 2.25, 2, UV_MAT_ZINC_CORR, 1, UV_S2_VN_FLAG)

    # 3. Rear Station Convenience Office strictly at Z in [-10.8..-8.2m] (leaving clear service aisle behind rear island!)
    gc.bm_add_box_uv_g(bm, (0.0, 0.09, -9.50), (14.40, 0.18, 3.00), 2, UV_MAT_CONCRETE, skip_bottom=True)
    gc.bm_add_box_uv_g(
        bm, (0.0, 2.18, -9.55), (13.60, 4.00, 2.70), 0,
        uv_front=UV_IND_TR_FULL, uv_back=UV_IND_WHITE_ALU,
        uv_left=UV_IND_WHITE_SQ, uv_right=UV_IND_WHITE_SQ,
        uv_top=UV_IND_WHITE_ALU, skip_bottom=True,
    )
    gc.bm_add_box_uv_g(bm, (0.0, 4.30, -9.35), (14.20, 0.34, 3.30), 0, UV_IND_EMERALD)

    return gc.export_world_glb(
        "Hero_TramXang_HiepPhu", bm, [m_ind, m_sign, m_roof, m_led],
        os.path.join(LANDMARKS_DIR, "hero_tram_xang_hiep_phu.glb"),
        orm_mat_map=ORM_MAP,
    )


def build_03_hero_tram_xang_binh_an():
    """3. hero_tram_xang_binh_an.glb (~22m W x 8.5m H x 16m D; Royal-Blue/White Canopy + 2F Orange-Roof Office)."""
    gc.clear_scene_safely()
    m_ind = make_mat_industrial()       # 0
    m_sub = make_mat_suburban()         # 1
    m_sign = make_mat_signs_km02(True)  # 2
    m_roof = make_mat_materials_roof()  # 3
    m_led = make_mat_lamp_emissive()    # 4
    bm = bmesh.new()

    # 1. Twin Fuel Pump Islands at Z = -1.6m and Z = +4.4m (4 dispensers + columns)
    for iz in (-1.40, 4.20):
        gc.bm_add_box_uv_g(bm, (-1.0, 0.11, iz), (15.40, 0.22, 0.92), 3, UV_MAT_CONCRETE, skip_bottom=True)
        for cx in (-6.60, 4.60):
            gc.bm_add_box_uv_g(bm, (cx, 2.75, iz), (0.48, 5.06, 0.48), 0, UV_IND_WHITE_ALU, skip_bottom=True)
            gc.bm_add_box_uv_g(bm, (cx, 0.65, iz), (0.54, 0.86, 0.54), 0, UV_IND_BLUE, skip_bottom=True)
        for dx in (-3.20, 1.20):
            add_fuel_dispenser(bm, dx, 0.22, iz, 0, 2, UV_IND_BLUE, axis_x_face=False)

    # 2. Royal-Blue & White Canopy Deck (W = 19.6m, D = 10.6m, Y = 5.28..6.75m)
    gc.bm_add_box_uv_g(
        bm, (-1.0, 6.00, 1.40), (19.60, 1.44, 10.60), 0,
        uv_front=UV_IND_BLUE, uv_back=UV_IND_BLUE,
        uv_left=UV_IND_BLUE, uv_right=UV_IND_BLUE,
        uv_top=UV_IND_WHITE_ALU, uv_bottom=UV_IND_WHITE_ALU,
    )
    # Orange accent trim strip along lower rim
    gc.bm_add_box_uv_g(bm, (-1.0, 5.34, 6.72), (19.70, 0.16, 0.12), 2, UV_S2_SW_AMBER)
    # Canopy soffit LEDs
    for lx in (-5.5, -1.0, 3.5):
        gc.bm_add_box_uv_g(bm, (lx, 5.26, 1.40), (2.20, 0.05, 0.60), 4, (0.0, 0.0, 1.0, 1.0))
    # Prominent "TRAM XANG DAU BINH AN" signboards on Front (+Z) & Sides!
    add_sign_panel(bm, -1.0, 6.08, 6.78, 15.80, 1.38, 0.14, 2, UV_S2_BINH_AN_GAS, UV_S2_SW_BLUE, "Z", False)
    add_sign_panel(bm, -10.88, 6.08, 1.40, 8.80, 1.32, 0.14, 2, UV_S2_BINH_AN_GAS, UV_S2_SW_BLUE, "X", True)
    add_sign_panel(bm, 8.88, 6.08, 1.40, 8.80, 1.32, 0.14, 2, UV_S2_BINH_AN_GAS, UV_S2_SW_BLUE, "X", False)

    # 3. Standalone Illuminated Price Totem Pylon on front-right corner (X = +10.2m, Z = +5.8m, H = 6.4m)
    gc.bm_add_box_uv_g(bm, (10.15, 0.18, 5.80), (1.45, 0.36, 0.85), 3, UV_MAT_CONCRETE, skip_bottom=True)
    gc.bm_add_box_uv_g(bm, (10.15, 3.30, 5.80), (1.28, 5.95, 0.42), 0, UV_IND_BLUE, skip_bottom=True)
    add_sign_panel(bm, 10.15, 5.25, 6.05, 1.18, 1.45, 0.08, 2, UV_S2_BINH_AN_GAS, UV_S2_SW_WHITE, "Z", False)
    gc.bm_add_box_uv_g(bm, (10.15, 3.05, 6.03), (1.05, 2.20, 0.06), 0, UV_IND_GLASS_TOP)

    # 4. 2-Story Station Office Backed Behind Canopy (Z in [-8.2..-4.2m], orange clay-tile hipped roof to Y = 8.55m!)
    gc.bm_add_box_uv_g(
        bm, (-1.0, 3.25, -6.20), (13.80, 6.50, 4.20), 1,
        uv_front=UV_SUB_MOD_UPPER, uv_back=UV_SUB_CREAM,
        uv_left=UV_SUB_CREAM, uv_right=UV_SUB_CREAM,
        uv_top=UV_SUB_CREAM, skip_bottom=True,
    )
    add_hip_roof(bm, -1.0, -6.20, 14.00, 4.40, 6.55, 1.98, 0.48, 3, UV_MAT_CLAY_TILE, 1, UV_SUB_CREAM)

    return gc.export_world_glb(
        "Hero_TramXang_BinhAn", bm, [m_ind, m_sub, m_sign, m_roof, m_led],
        os.path.join(LANDMARKS_DIR, "hero_tram_xang_binh_an.glb"),
        orm_mat_map=ORM_MAP,
    )


def build_04_hero_gara_binh_an():
    """4. hero_gara_binh_an.glb (~20m W x 7.6m H x 22m D; LIVE DRIVE-THROUGH REPAIR BAY!).
    Center service lane X in [-3.8..+3.8] 100% OPEN >= 5.5m vertical clearance & runs full Z length!
    Side bays w/ gabled steel-truss roof, recessed dark floor inspection pit strip, stacked 3D tires,
    tool cabinets, bright navy/yellow 'GARA O TO BINH AN' signboard on front gable!
    """
    gc.clear_scene_safely()
    m_ind = make_mat_industrial()       # 0
    m_sub = make_mat_suburban()         # 1
    m_sign = make_mat_signs_km02(True)  # 2
    m_roof = make_mat_materials_roof()  # 3
    m_led = make_mat_lamp_emissive()    # 4
    bm = bmesh.new()

    # 1. Flush concrete apron pads strictly on left & right side bays (|X| >= 4.0m) + flush floor pit decal at Y=0.015m!
    for side in (-1.0, 1.0):
        gc.bm_add_box_uv_g(bm, (side * 6.95, 0.08, 0.0), (5.80, 0.16, 21.80), 3, UV_MAT_CONCRETE, skip_bottom=True)
    # Recessed dark inspection pit floor strip flush at Y = 0.018m (zero collision/clearance obstruction!)
    gc.bm_add_quad_g(bm, (-0.75, 0.018, 6.80), (0.75, 0.018, 6.80), (0.75, 0.018, -6.80), (-0.75, 0.018, -6.80), UV_IND_TIRE, 0)
    # Yellow safety boundary stripes flanking inspection pit (flush at Y = 0.018m)
    for sx in (-0.88, 0.88):
        gc.bm_add_quad_g(bm, (sx - 0.08, 0.018, 6.80), (sx + 0.08, 0.018, 6.80), (sx + 0.08, 0.018, -6.80), (sx - 0.08, 0.018, -6.80), UV_S2_SW_YELLOW, 2)

    # 2. Steel Portal Frame Columns strictly OUTSIDE |X| >= 4.05m (Center lane X in [-3.8..+3.8] 100% OPEN!)
    z_bays = (-10.40, -5.20, 0.0, 5.20, 10.40)
    for zb in z_bays:
        for cx in (-9.65, -4.25, 4.25, 9.65):
            gc.bm_add_box_uv_g(bm, (cx, 2.88, zb), (0.34, 5.76, 0.34), 3, UV_MAT_ZINC_CORR, skip_bottom=True)
            # Yellow protective bumper guard on inner service-lane columns
            if abs(cx) < 5.0:
                gc.bm_add_box_uv_g(bm, (cx, 0.52, zb), (0.42, 1.04, 0.42), 2, UV_S2_CHEVRON, skip_bottom=True)
        # Open steel roof truss spanning full width strictly at Y >= 5.72m (>= 5.50m clearance!)
        gc.bm_add_box_uv_g(bm, (0.0, 5.82, zb), (19.60, 0.20, 0.18), 3, UV_MAT_ZINC_CORR)
        # Upper diagonal truss rafters up to ridge Y = 7.45m
        gc.bm_add_beam_g(bm, (-9.70, 5.88, zb), (0.0, 7.42, zb), 0.18, 3, UV_MAT_ZINC_CORR)
        gc.bm_add_beam_g(bm, (9.70, 5.88, zb), (0.0, 7.42, zb), 0.18, 3, UV_MAT_ZINC_CORR)
        gc.bm_add_beam_g(bm, (0.0, 5.88, zb), (0.0, 7.40, zb), 0.14, 3, UV_MAT_ZINC_CORR)
        gc.bm_add_beam_g(bm, (-4.25, 5.88, zb), (-4.25, 6.72, zb), 0.12, 3, UV_MAT_ZINC_CORR)
        gc.bm_add_beam_g(bm, (4.25, 5.88, zb), (4.25, 6.72, zb), 0.12, 3, UV_MAT_ZINC_CORR)

    # 3. Corrugated Blue/Zinc Gabled Steel Roof (ridge along Z, eave Y = 5.82m -> ridge Y = 7.62m!)
    add_pitched_gable_roof(
        bm, 0.0, 0.0, 19.80, 21.80, 5.82, 1.75, 0.35, 0.25,
        3, UV_MAT_BLUE_CORR, 0, UV_IND_SILVER, ridge_along="Z", thick=0.14, include_gables=True
    )

    # Overhead warm LED service bay lights suspended cleanly at Y = 5.66m (>= 5.50m!)
    for lz in (-7.2, 0.0, 7.2):
        gc.bm_add_box_uv_g(bm, (0.0, 5.68, lz), (3.40, 0.06, 0.38), 4, (0.0, 0.0, 1.0, 1.0))

    # 4. Outer Perimeter Side Walls (at X = +-9.75m) & Side Bay Props (Tires, Tool Cabinets, Parts Room!)
    for side in (-1.0, 1.0):
        # Outer industrial wall along side
        gc.bm_add_box_uv_g(bm, (side * 9.75, 2.90, 0.0), (0.28, 5.80, 21.20), 0, UV_IND_WAREHOUSE, skip_bottom=True)

    # Left Side Bay (X in [-9.2..-4.8m]): Stacked 3D Heavy Truck Tires + Mechanic Tool Cabinets + Air Compressor!
    for tz in (-7.8, -6.2, -3.0, 2.6, 4.4, 7.4):
        n_stack = 3 if tz > 0 else 4
        for ti in range(n_stack):
            gc.bm_add_cyl_uv_g(bm, (-7.80, 0.34 + ti * 0.34, tz), 0.56, 0.56, 0.32, axis_g="Y", segs=10, mat_idx=0, uv_box=UV_IND_TIRE)
    # Upright standing truck tires leaning in rack
    for ti in range(4):
        gc.bm_add_cyl_uv_g(bm, (-5.45, 0.72, -1.6 + ti * 0.42), 0.56, 0.56, 0.30, axis_g="Z", segs=10, mat_idx=0, uv_box=UV_IND_TIRE)
    # Bright Red & Royal-Blue 3D Mechanic Tool Cabinets & Workbench
    gc.bm_add_box_uv_g(bm, (-8.60, 0.78, -0.40), (1.05, 1.24, 2.20), 2, UV_S2_SW_RED, skip_bottom=True)
    gc.bm_add_box_uv_g(bm, (-8.60, 0.68, 1.40), (0.95, 1.04, 1.20), 0, UV_IND_BLUE, skip_bottom=True)
    # Horizontal blue air-compressor tank for truck tire inflation
    gc.bm_add_cyl_uv_g(bm, (-6.40, 0.75, 6.20), 0.34, 0.34, 1.55, axis_g="X", segs=8, mat_idx=0, uv_box=UV_IND_BLUE)

    # Right Side Bay (X in [+4.8..+9.2m]): Enclosed Parts & Dispatcher Office Room + Spare Tire Rack!
    gc.bm_add_box_uv_g(
        bm, (7.35, 1.95, -2.50), (4.30, 3.60, 9.60), 1,
        uv_front=UV_SUB_GARAGE_OPEN, uv_back=UV_SUB_SHOP_WALL,
        uv_left=UV_SUB_GARAGE_OPEN, uv_right=UV_SUB_SHOP_WALL,
        uv_top=UV_SUB_SHOP_WALL, skip_bottom=True,
    )
    for tz in (4.8, 6.4, 8.0):
        for ti in range(3):
            gc.bm_add_cyl_uv_g(bm, (7.60, 0.34 + ti * 0.34, tz), 0.54, 0.54, 0.32, axis_g="Y", segs=10, mat_idx=0, uv_box=UV_IND_TIRE)

    # 5. Bold Navy & Yellow "GARA O TO BINH AN" Signboard on Front (+Z) & Rear (-Z) Gables (Y = 5.78..7.38m >= 5.5m!)
    add_sign_panel(bm, 0.0, 6.58, 11.12, 11.40, 1.60, 0.18, 2, UV_S2_GARA_BINH_AN, UV_S2_SW_NAVY, "Z", False)
    add_sign_panel(bm, 0.0, 6.58, -11.12, 11.40, 1.60, 0.18, 2, UV_S2_GARA_BINH_AN, UV_S2_SW_NAVY, "Z", True)

    return gc.export_world_glb(
        "Hero_Gara_BinhAn", bm, [m_ind, m_sub, m_sign, m_roof, m_led],
        os.path.join(LANDMARKS_DIR, "hero_gara_binh_an.glb"),
        orm_mat_map=ORM_MAP,
    )


def build_05_hero_nha_may_ngk_saigon():
    """5. hero_nha_may_ngk_saigon.glb (~62m W x 13.5m H x 26m D; Iconic Silver/Blue/Red Diagonal Stripe Beverage Plant)."""
    gc.clear_scene_safely()
    m_ind = make_mat_industrial()        # 0
    m_sign = make_mat_signs_km02(False)  # 1 (clean matte/metallic plant signage & red stripe)
    m_roof = make_mat_materials_roof()   # 2
    bm = bmesh.new()

    # 1. Main Plant Concrete Plinth & Long Silver Corrugated Steel Hull (W = 62.0m, H = 12.2m, D = 22.0m, Z in [-13..+9])
    gc.bm_add_box_uv_g(bm, (0.0, 0.90, -2.00), (62.0, 1.80, 22.2), 2, UV_MAT_CONCRETE, skip_bottom=True)
    # Center silver corrugated main section (X in [-21.5..+22.5], W = 44.0m)
    gc.bm_add_box_uv_g(
        bm, (0.50, 7.00, -2.00), (44.0, 10.40, 21.8), 0,
        uv_front=UV_IND_SILVER, uv_back=UV_IND_SILVER,
        uv_left=UV_IND_SILVER, uv_right=UV_IND_SILVER,
        uv_top=UV_IND_SILVER_HI, skip_bottom=True,
    )
    # Iconic Royal-Blue Architectural Corner Cladding Blocks (Left X: -31..-21.4, Right X: +22.4..+31.0!)
    gc.bm_add_box_uv_g(bm, (-26.20, 7.05, -2.00), (9.60, 10.50, 22.1), 0, UV_IND_BLUE, skip_bottom=True)
    gc.bm_add_box_uv_g(bm, (26.70, 7.05, -2.00), (8.60, 10.50, 22.1), 0, UV_IND_BLUE, skip_bottom=True)
    # Upper silver roof parapet cornice & horizontal royal-blue / red architectural accent bands across front (+Z = +9.02m)
    gc.bm_add_box_uv_g(bm, (0.0, 12.35, -2.00), (62.4, 0.45, 22.4), 0, UV_IND_WHITE_ALU)
    gc.bm_add_box_uv_g(bm, (0.50, 5.15, 9.02), (44.2, 0.95, 0.22), 0, UV_IND_BLUE)
    gc.bm_add_box_uv_g(bm, (0.50, 4.45, 9.04), (44.2, 0.36, 0.24), 1, UV_S2_SW_RED)

    # Signature Bold Diagonal Crimson Stripe slashing upward across the silver front facade (matches photo!)
    gc.bm_add_beam_g(bm, (-20.80, 1.85, 9.10), (-15.20, 12.10, 9.10), 1.05, 1, UV_S2_SW_RED)

    # Centered Sunlit Golden-Red Circular Emblem + Full Unclipped "NHA MAY NGK SAI GON" Signboard!
    add_sign_panel(bm, 1.80, 9.75, 9.08, 4.40, 3.20, 0.14, 1, UV_S2_NGK_EMBLEM, UV_S2_SW_SILVER, "Z", False)
    add_sign_panel(bm, 1.80, 7.25, 9.08, 13.80, 1.85, 0.14, 1, UV_S2_NGK_TITLE, UV_S2_SW_SILVER, "Z", False)

    # Rooftop Mechanical Clerestory Vents & 4 Stainless Silo Exhaust Stacks (H up to 13.55m!)
    gc.bm_add_box_uv_g(bm, (-8.0, 13.02, -3.0), (20.0, 0.95, 5.2), 0, UV_IND_LOUVER, skip_bottom=True)
    gc.bm_add_box_uv_g(bm, (14.0, 13.02, -3.0), (14.0, 0.95, 4.6), 0, UV_IND_LOUVER, skip_bottom=True)
    for sx in (-22.0, -18.5, 19.0, 22.5):
        gc.bm_add_cyl_uv_g(bm, (sx, 13.05, -5.5), 0.72, 0.65, 1.05, axis_g="Y", segs=8, mat_idx=2, uv_box=UV_MAT_ZINC_CORR)

    # Loading Bay Canopy & Dock Shutters along right-front wing
    gc.bm_add_box_uv_g(bm, (21.0, 4.55, 10.60), (14.0, 0.36, 3.20), 0, UV_IND_BLUE)
    for lx in (16.2, 21.0, 25.8):
        gc.bm_add_box_uv_g(bm, (lx, 2.25, 9.05), (3.60, 3.60, 0.16), 2, UV_MAT_ZINC_CORR, skip_bottom=True)

    # Iconic White Precast Concrete Compound Perimeter Wall along Front Edge (Z = +12.6m -> total D = 26.0m!)
    gc.bm_add_box_uv_g(bm, (-10.0, 1.20, 12.65), (41.0, 2.40, 0.32), 0, UV_IND_WHITE_ALU, skip_bottom=True)
    for wx in range(-30, 12, 6):
        gc.bm_add_box_uv_g(bm, (float(wx), 1.32, 12.65), (0.42, 2.64, 0.44), 0, UV_IND_BLUE, skip_bottom=True)

    return gc.export_world_glb(
        "Hero_NhaMay_NGK_SaiGon", bm, [m_ind, m_sign, m_roof],
        os.path.join(LANDMARKS_DIR, "hero_nha_may_ngk_saigon.glb"),
        orm_mat_map=ORM_MAP,
    )


def build_06_hero_dai_ly_xe_tai_dongnam():
    """6. hero_dai_ly_xe_tai_dongnam.glb (~32m W x 10.5m H x 18m D; Modern White Sloped-Parapet Truck Dealership)."""
    gc.clear_scene_safely()
    m_ind = make_mat_industrial()       # 0
    m_sub = make_mat_suburban()         # 1
    m_sign = make_mat_signs_km02(True)  # 2
    m_roof = make_mat_materials_roof()  # 3
    bm = bmesh.new()

    # 1. Showroom concrete plinth apron (W = 32.0m, D = 17.8m, H = 0.22m)
    gc.bm_add_box_uv_g(bm, (0.0, 0.11, 0.0), (32.0, 0.22, 17.8), 3, UV_MAT_CONCRETE, skip_bottom=True)

    # 2. Main Showroom Hall Core (W = 30.8m, D = 14.2m, Z in [-8.4..+5.8m], Base H = 8.2m)
    gc.bm_add_box_uv_g(
        bm, (0.0, 4.30, -1.30), (30.8, 8.16, 14.2), 0,
        uv_front=UV_IND_WHITE_SQ, uv_back=UV_IND_SILVER,
        uv_left=UV_IND_WHITE_SQ, uv_right=UV_IND_WHITE_SQ,
        uv_top=UV_IND_WHITE_ALU, skip_bottom=True,
    )
    # Signature Sloped Architectural White Parapet Crown (rises smoothly from Y = 8.55m on +X to Y = 10.50m on -X!)
    add_solid_sloped_slab_x(
        bm, -8.50, 6.10, 15.60, 8.55, -15.60, 10.50, 0.40,
        0, UV_IND_WHITE_ALU, 0, UV_IND_WHITE_ALU,
    )
    # Front sloped white parapet triangle mask (seals gap cleanly between Y=8.38 and sloped top!)
    u0, v0, u1, v1 = UV_IND_WHITE_ALU
    add_tri_g(bm, (-15.55, 8.35, 5.95), (15.55, 8.35, 5.95), (-15.55, 10.40, 5.95), (u0, v0), (u1, v0), (u0, v1), 0)
    add_tri_g(bm, (15.55, 8.35, -8.45), (-15.55, 8.35, -8.45), (-15.55, 10.40, -8.45), (u0, v0), (u1, v0), (u1, v1), 0)
    # Left end sealing quad under high parapet edge
    gc.bm_add_quad_g(bm, (-15.55, 8.35, -8.45), (-15.55, 8.35, 5.95), (-15.55, 10.40, 5.95), (-15.55, 10.40, -8.45), UV_IND_WHITE_ALU, 0)

    # 3. Double-Height Dark Reflective Glass Showroom Bay Windows on Left/Center (X in [-14.2..+4.2m])
    for gx in (-11.0, -5.0, 1.0):
        add_recessed_bay(bm, gx, 0.35, 6.20, 5.82, 5.20, 0.45, 0, UV_IND_WHITE_ALU, 0, UV_IND_GLASS_TOP, eyebrow=False)
    # Vertical white Alu structural pilasters framing showroom bays
    for px in (-14.1, -8.0, -2.0, 4.1):
        gc.bm_add_box_uv_g(bm, (px, 4.30, 5.96), (0.62, 8.16, 0.46), 0, UV_IND_WHITE_ALU, skip_bottom=True)

    # Right Wing Truck Service Bay Shutters (X in [+5.5..+14.4m])
    for sx in (7.8, 12.6):
        add_recessed_bay(bm, sx, 0.22, 4.60, 5.82, 3.80, 0.35, 0, UV_IND_WHITE_ALU, 1, UV_SUB_SHUTTER, eyebrow=False)

    # 4. Cantilevered Entrance & Service Delivery Canopy (+Z = +5.8..+8.7m, Y = 4.95..5.45m)
    gc.bm_add_box_uv_g(bm, (0.0, 5.22, 7.25), (29.8, 0.46, 2.90), 0, UV_IND_BLUE)
    gc.bm_add_box_uv_g(bm, (-14.0, 2.60, 8.35), (0.42, 4.78, 0.42), 0, UV_IND_WHITE_ALU, skip_bottom=True)
    gc.bm_add_box_uv_g(bm, (14.0, 2.60, 8.35), (0.42, 4.78, 0.42), 0, UV_IND_WHITE_ALU, skip_bottom=True)

    # 5. Bold "DAI LY XE TAI DONG NAM" Dealership Signboard mounted strictly proud of roof slab (Z = +6.22m)!
    add_sign_panel(bm, -2.60, 7.35, 6.24, 16.00, 2.15, 0.18, 2, UV_S2_DONG_NAM, UV_S2_SW_WHITE, "Z", False)

    return gc.export_world_glb(
        "Hero_DaiLyXeTai_DongNam", bm, [m_ind, m_sub, m_sign, m_roof],
        os.path.join(LANDMARKS_DIR, "hero_dai_ly_xe_tai_dongnam.glb"),
        orm_mat_map=ORM_MAP,
    )


def build_07_hero_tong_kho_dai_an():
    """7. hero_tong_kho_dai_an.glb (~22m W x 7.2m H x 5.5m D; DRIVE-THROUGH PORTAL GATE!).
    Central opening X in [-6.0..+6.0] 100% OPEN >= 5.4m H! Wide white/amber beam 'TONG KHO DAI AN',
    VN flag on top, guardroom pillar left/right, yellow-black chevron curb base.
    """
    gc.clear_scene_safely()
    m_ind = make_mat_industrial()       # 0
    m_sign = make_mat_signs_km02(False) # 1
    m_roof = make_mat_materials_roof()  # 2
    bm = bmesh.new()

    # 1. Twin Structural Gate Piers + Guardroom Strictly OUTSIDE |X| >= 6.40m (Clear opening 12.8m >= 12.0m!)
    for side in (-1.0, 1.0):
        px = side * 7.15
        # Yellow-black chevron concrete curb base flush at Y = 0.0..0.48m!
        gc.bm_add_box_uv_g(bm, (px, 0.24, 0.0), (1.46, 0.48, 2.40), 1, UV_S2_CHEVRON, skip_bottom=True)
        # Main vertical white Alu reinforced gate pier (Y = 0.48..5.65m)
        gc.bm_add_box_uv_g(bm, (px, 3.06, 0.0), (1.28, 5.18, 1.70), 0, UV_IND_WHITE_ALU, skip_bottom=True)
        # Amber horizontal trim collars
        gc.bm_add_box_uv_g(bm, (px, 5.42, 0.0), (1.38, 0.36, 1.82), 1, UV_S2_SW_AMBER)

    # Left Security Guardhouse Booth (X in [-10.9..-7.8m], Z in [-2.6..+2.6m], H = 3.7m)
    gc.bm_add_box_uv_g(bm, (-9.35, 0.16, 0.0), (3.20, 0.32, 5.30), 1, UV_S2_CHEVRON, skip_bottom=True)
    gc.bm_add_box_uv_g(
        bm, (-9.35, 1.90, 0.0), (2.95, 3.16, 4.60), 0,
        uv_front=UV_IND_TR_FULL, uv_back=UV_IND_WHITE_SQ,
        uv_left=UV_IND_WHITE_SQ, uv_right=UV_IND_GLASS_TOP,
        uv_top=UV_IND_WHITE_ALU, skip_bottom=True,
    )
    add_solid_sloped_slab_z(bm, -11.0, -7.75, 3.55, 2.70, 3.85, -2.70, 0.16, 2, UV_MAT_BLUE_CORR, 0, UV_IND_WHITE_ALU)

    # Right Wing Compound Hoarding Pillar & Barrier Gate Box (X in [+7.8..+10.9m])
    gc.bm_add_box_uv_g(bm, (9.35, 0.16, 0.0), (3.20, 0.32, 3.80), 1, UV_S2_CHEVRON, skip_bottom=True)
    gc.bm_add_box_uv_g(bm, (9.35, 1.65, 0.0), (2.95, 2.66, 0.46), 0, UV_IND_WHITE_ALU, skip_bottom=True)
    gc.bm_add_box_uv_g(bm, (9.35, 3.05, 0.0), (3.05, 0.24, 0.56), 1, UV_S2_SW_AMBER)

    # 2. Wide White & Amber Overhead Portal Beam (strictly Y = 5.60..7.20m -> clear H = 5.60m >= 5.40m!)
    gc.bm_add_box_uv_g(bm, (0.0, 6.40, 0.0), (22.0, 1.60, 1.80), 0, UV_IND_WHITE_ALU)
    gc.bm_add_box_uv_g(bm, (0.0, 5.72, 0.0), (22.1, 0.26, 1.86), 1, UV_S2_SW_AMBER)
    # Crisp "TONG KHO DAI AN" fascia reading forward on BOTH +Z and -Z!
    add_sign_panel(bm, 0.0, 6.46, 0.94, 14.80, 1.48, 0.14, 1, UV_S2_TONG_KHO, UV_S2_SW_WHITE, "Z", False)
    add_sign_panel(bm, 0.0, 6.46, -0.94, 14.80, 1.48, 0.14, 1, UV_S2_TONG_KHO, UV_S2_SW_WHITE, "Z", True)

    # 3. Vietnamese National Flag flying proudly atop portal beam!
    add_vn_flag(bm, 0.0, 7.20, 0.0, 2.15, 2, UV_MAT_ZINC_CORR, 1, UV_S2_VN_FLAG)

    return gc.export_world_glb(
        "Hero_TongKho_DaiAn", bm, [m_ind, m_sign, m_roof],
        os.path.join(LANDMARKS_DIR, "hero_tong_kho_dai_an.glb"),
        orm_mat_map=ORM_MAP,
    )


def build_08_hero_kcn_factory_blue_white():
    """8. hero_kcn_factory_blue_white.glb (~46m W x 12.5m H x 28m D; KCN Binh An Factory w/ Clerestory & Docks)."""
    gc.clear_scene_safely()
    m_ind = make_mat_industrial()       # 0
    m_sub = make_mat_suburban()         # 1
    m_roof = make_mat_materials_roof()  # 2
    bm = bmesh.new()

    # 1. Industrial Concrete Plinth & Main Plant Body (W = 45.6m, D = 24.4m, Z in [-13.6..+10.8m], Eave Y = 8.9m)
    gc.bm_add_box_uv_g(bm, (0.0, 1.05, -1.40), (45.8, 2.10, 24.6), 2, UV_MAT_CONCRETE, skip_bottom=True)
    gc.bm_add_box_uv_g(
        bm, (0.0, 5.50, -1.40), (45.4, 6.80, 24.2), 0,
        uv_front=UV_IND_WALL_FULL, uv_back=UV_IND_WALL_FULL,
        uv_left=UV_IND_SILVER, uv_right=UV_IND_SILVER,
        uv_top=UV_IND_WHITE_ALU, skip_bottom=True,
    )
    # Royal-Blue vertical corner pilasters & horizontal architectural eave band
    for px in (-22.6, -7.5, 7.5, 22.6):
        gc.bm_add_box_uv_g(bm, (px, 5.50, 10.78), (0.85, 6.80, 0.36), 0, UV_IND_BLUE, skip_bottom=True)
        gc.bm_add_box_uv_g(bm, (px, 5.50, -13.58), (0.85, 6.80, 0.36), 0, UV_IND_BLUE, skip_bottom=True)
    gc.bm_add_box_uv_g(bm, (0.0, 8.70, -1.40), (46.0, 0.56, 24.8), 0, UV_IND_BLUE)

    # 2. Pitched Royal-Blue Standing-Seam Metal Gable Roof + Full-Length Clerestory Monitor Ridge (top Y = 12.55m!)
    add_pitched_gable_roof(
        bm, 0.0, -1.40, 45.6, 24.4, 8.92, 2.35, 0.50, 0.55,
        2, UV_MAT_BLUE_CORR, 0, UV_IND_WHITE_ALU, ridge_along="X", thick=0.18
    )
    # Elevated Clerestory Monitor Vent Ridge (W = 36.0m, D = 3.8m, Y = 11.10..12.50m)
    gc.bm_add_box_uv_g(bm, (0.0, 11.65, -1.40), (36.0, 1.15, 3.60), 0, UV_IND_LOUVER, skip_bottom=True)
    add_pitched_gable_roof(
        bm, 0.0, -1.40, 36.4, 4.10, 12.18, 0.42, 0.30, 0.30,
        0, UV_IND_WHITE_ALU, 0, UV_IND_BLUE, ridge_along="X", thick=0.12
    )

    # 3. 2-Story White/Blue Administrative Office Annex at Front-Left (X in [-22.6..-9.2m], Z in [+10.8..+14.0m])
    gc.bm_add_box_uv_g(
        bm, (-15.9, 3.75, 12.20), (13.4, 7.50, 3.40), 0,
        uv_front=UV_IND_TR_FULL, uv_back=UV_IND_WHITE_SQ,
        uv_left=UV_IND_WHITE_SQ, uv_right=UV_IND_WHITE_SQ,
        uv_top=UV_IND_WHITE_ALU, skip_bottom=True,
    )
    gc.bm_add_box_uv_g(bm, (-15.9, 7.55, 12.30), (13.8, 0.42, 3.70), 0, UV_IND_BLUE)

    # 4. Raised Truck Loading Docks (3 rolling bay shutters) + Loading Canopy (X in [-5.0..+20.0m], Z = +10.8..+13.8m)
    gc.bm_add_box_uv_g(bm, (7.50, 0.58, 12.10), (26.0, 1.16, 2.80), 2, UV_MAT_CONCRETE, skip_bottom=True)
    for dx in (-1.2, 7.5, 16.2):
        add_recessed_bay(bm, dx, 1.16, 4.85, 10.72, 4.00, 0.35, 0, UV_IND_BLUE, 1, UV_SUB_SHUTTER, eyebrow=False)
    add_solid_sloped_slab_z(bm, -5.8, 20.8, 5.25, 13.85, 5.75, 10.70, 0.16, 2, UV_MAT_BLUE_CORR, 0, UV_IND_WHITE_ALU)

    # Exterior galvanized HVAC ducts along right wall (+X = +23.0m)
    for dz in (-7.5, -1.5, 4.5):
        gc.bm_add_box_uv_g(bm, (23.05, 4.60, dz), (0.65, 6.20, 0.85), 2, UV_MAT_ZINC_CORR, skip_bottom=True)

    return gc.export_world_glb(
        "Hero_KCN_Factory_BlueWhite", bm, [m_ind, m_sub, m_roof],
        os.path.join(LANDMARKS_DIR, "hero_kcn_factory_blue_white.glb"),
        orm_mat_map=ORM_MAP,
    )


# ===========================================================================
# B. 12 NEW NON-REPETITIVE BUILDINGS / YARDS / BELT-3 (assets/world_vn/buildings/)
# ===========================================================================

def build_09_kit_vn_truck_showroom_lot():
    """9. kit_vn_truck_showroom_lot.glb (~26m W x 6.5m H x 16m D; 4 Colorful 3D Trucks + Fence + Banner + Shed)."""
    gc.clear_scene_safely()
    m_ind = make_mat_industrial()        # 0
    m_sign = make_mat_signs_km02(False)  # 1
    m_roof = make_mat_materials_roof()   # 2
    bm = bmesh.new()

    # 1. Open concrete dealership pad (W = 26.0m, D = 15.8m)
    gc.bm_add_box_uv_g(bm, (0.0, 0.08, 0.0), (26.0, 0.16, 15.8), 2, UV_MAT_CONCRETE, skip_bottom=True)

    # 2. Rear Steel Showroom Shed (Z in [-7.6..-2.6m], W = 23.6m, H = 6.45m)
    for cx in (-11.4, -3.8, 3.8, 11.4):
        gc.bm_add_box_uv_g(bm, (cx, 2.65, -2.75), (0.30, 5.00, 0.30), 2, UV_MAT_ZINC_CORR, skip_bottom=True)
    gc.bm_add_box_uv_g(bm, (0.0, 2.65, -7.45), (23.4, 5.00, 0.28), 0, UV_IND_WAREHOUSE, skip_bottom=True)
    gc.bm_add_box_uv_g(bm, (-7.60, 2.30, -5.10), (7.60, 4.30, 4.40), 0, UV_IND_TR_FULL, skip_bottom=True)
    add_solid_sloped_slab_z(bm, -12.0, 12.0, 5.15, -2.20, 6.45, -7.85, 0.16, 2, UV_MAT_BLUE_CORR, 0, UV_IND_WHITE_ALU)
    # Red dealership overhead banner across front of shed!
    add_sign_panel(bm, 3.60, 5.55, -2.18, 13.80, 1.35, 0.14, 1, UV_S2_DONG_NAM, UV_S2_SW_RED, "Z", False)

    # 3. Low Pale-Green Front Fence flanking wide central showroom entrance (Z = +7.75m)
    for fx in (-8.80, 8.80):
        gc.bm_add_box_uv_g(bm, (fx, 0.72, 7.75), (7.60, 1.18, 0.14), 0, UV_IND_FENCE_GREEN, skip_bottom=True)
    # Red banner poles flanking driveway entrance
    for bx in (-4.60, 4.60):
        gc.bm_add_cyl_uv_g(bm, (bx, 2.45, 7.50), 0.06, 0.05, 4.60, axis_g="Y", segs=6, mat_idx=2, uv_box=UV_MAT_ZINC_CORR)
        gc.bm_add_box_uv_g(bm, (bx + (0.45 if bx > 0 else -0.45), 3.65, 7.50), (0.85, 2.10, 0.06), 1, UV_S2_SW_RED)

    # 4. 4 Distinct 3D Parked Commercial Trucks (Green, Red, White, Blue cabs + varied boxes!)
    add_mini_truck_3d(bm, -8.80, 0.16, 2.40, 14.0, 0, 1, UV_S2_SW_EMERALD, UV_IND_SILVER, is_flatbed=False)
    add_mini_truck_3d(bm, -3.10, 0.16, 2.60, 10.0, 0, 1, UV_S2_SW_RED, UV_IND_STEEL_BLUE, is_flatbed=True)
    add_mini_truck_3d(bm, 2.90, 0.16, 2.50, -8.0, 0, 1, UV_S2_SW_WHITE, UV_IND_WHITE_ALU, is_flatbed=False)
    add_mini_truck_3d(bm, 8.70, 0.16, 2.30, -14.0, 0, 1, UV_S2_SW_BLUE, UV_IND_WAREHOUSE, is_flatbed=True)

    return gc.export_world_glb(
        "Kit_VN_TruckShowroomLot", bm, [m_ind, m_sign, m_roof],
        os.path.join(BUILDINGS_DIR, "kit_vn_truck_showroom_lot.glb"),
        orm_mat_map=ORM_MAP,
    )


def build_10_kit_vn_hydraulic_shop_yellow():
    """10. kit_vn_hydraulic_shop_yellow.glb (~16m W x 5.6m H x 12m D; Yellow Hydraulic Shop + Blue Mesh Fence)."""
    gc.clear_scene_safely()
    m_ind = make_mat_industrial()       # 0
    m_sub = make_mat_suburban()         # 1
    m_sign = make_mat_signs_km02(False) # 2
    m_roof = make_mat_materials_roof()  # 3
    bm = bmesh.new()

    # 1. Ground concrete pad (W = 16.0m, D = 11.8m)
    gc.bm_add_box_uv_g(bm, (0.0, 0.08, 0.0), (16.0, 0.16, 11.8), 3, UV_MAT_CONCRETE, skip_bottom=True)

    # 2. 1-Story Corrugated-Tin Roadside Workshop Body (W = 11.8m, D = 7.4m, X in [-7.6..+4.2], Z in [-5.6..+1.8])
    gc.bm_add_box_uv_g(
        bm, (-1.70, 2.25, -1.90), (11.8, 4.20, 7.40), 1,
        uv_front=UV_SUB_SHOP_FULL, uv_back=UV_SUB_SHOP_WALL,
        uv_left=UV_SUB_SHOP_WALL, uv_right=UV_SUB_SHOP_WALL,
        uv_top=UV_SUB_SHOP_WALL, skip_bottom=True,
    )
    # Sloped corrugated zinc workshop roof rising up to Y = 5.55m!
    add_solid_sloped_slab_z(bm, -7.90, 4.50, 4.30, 2.25, 5.55, -5.85, 0.14, 3, UV_MAT_ZINC_CORR, 1, UV_SUB_SHOP_WALL)

    # 3. Open Front Corrugated-Tin Porch Awning (Z in [+1.8..+5.2m]) on steel pipe posts
    add_solid_sloped_slab_z(bm, -7.85, 4.45, 3.18, 5.25, 4.18, 1.75, 0.12, 1, UV_SUB_TIN_AWNING, 3, UV_MAT_ZINC_CORR)
    for px in (-7.50, -1.70, 4.10):
        gc.bm_add_cyl_uv_g(bm, (px, 1.65, 5.05), 0.075, 0.070, 3.05, axis_g="Y", segs=6, mat_idx=3, uv_box=UV_MAT_ZINC_CORR)

    # Iconic Vivid Yellow "CUA HANG BAM ONG THUY LUC" Fascia Signboard (matches Stop 10 photo!)
    add_sign_panel(bm, -1.70, 4.02, 5.34, 12.20, 1.52, 0.14, 2, UV_S2_HYDRAULIC, UV_S2_SW_YELLOW, "Z", False)

    # Side Blue Wire Mesh Courtyard Fence (X in [+4.2..+7.8m], Z in [-5.6..+5.6m], H = 1.95m!)
    gc.bm_add_box_uv_g(bm, (6.00, 1.05, 5.65), (3.60, 1.85, 0.14), 0, UV_IND_FENCE_BLUE, skip_bottom=True)
    gc.bm_add_box_uv_g(bm, (7.80, 1.05, 0.05), (0.14, 1.85, 11.2), 0, UV_IND_FENCE_BLUE, skip_bottom=True)
    # 3D hydraulic drums & stacked rubber tires under front porch
    for tz in (3.1, 4.2):
        gc.bm_add_cyl_uv_g(bm, (2.60, 0.62, tz), 0.32, 0.32, 0.92, axis_g="Y", segs=8, mat_idx=0, uv_box=UV_IND_BLUE)
    for ti in range(3):
        gc.bm_add_cyl_uv_g(bm, (-6.20, 0.34 + ti * 0.32, 3.40), 0.48, 0.48, 0.30, axis_g="Y", segs=8, mat_idx=0, uv_box=UV_IND_TIRE)

    return gc.export_world_glb(
        "Kit_VN_HydraulicShop_Yellow", bm, [m_ind, m_sub, m_sign, m_roof],
        os.path.join(BUILDINGS_DIR, "kit_vn_hydraulic_shop_yellow.glb"),
        orm_mat_map=ORM_MAP,
    )


def build_11_kit_vn_crimson_metal_hall():
    """11. kit_vn_crimson_metal_hall.glb (~18m W x 11.5m H x 14m D; 2.5-Story Crimson Corrugated Commercial Hall)."""
    gc.clear_scene_safely()
    m_ind = make_mat_industrial()       # 0
    m_sub = make_mat_suburban()         # 1
    m_roof = make_mat_materials_roof()  # 2
    bm = bmesh.new()

    # Concrete plinth (W = 18.0m, D = 13.8m)
    gc.bm_add_box_uv_g(bm, (0.0, 0.14, 0.0), (18.0, 0.28, 13.8), 2, UV_MAT_CONCRETE, skip_bottom=True)

    # Main 2.5-Story Crimson Corrugated Steel Hull (W = 15.6m, D = 12.8m, H = 10.6m)
    gc.bm_add_box_uv_g(
        bm, (-1.0, 5.58, 0.0), (15.6, 10.60, 12.8), 0,
        uv_front=UV_IND_CRIMSON, uv_back=UV_IND_CRIMSON,
        uv_left=UV_IND_CRIMSON, uv_right=UV_IND_CRIMSON,
        uv_top=UV_IND_SILVER, skip_bottom=True,
    )
    # Bold rooftop crimson/silver parapet trim (Y = 10.88..11.52m) + shallow concealed zinc roof
    gc.bm_add_box_uv_g(bm, (-1.0, 11.20, 6.28), (15.9, 0.68, 0.34), 0, UV_IND_CRIMSON)
    gc.bm_add_box_uv_g(bm, (-1.0, 11.20, -6.28), (15.9, 0.68, 0.34), 0, UV_IND_CRIMSON)
    gc.bm_add_box_uv_g(bm, (-8.80, 11.20, 0.0), (0.34, 0.68, 12.8), 0, UV_IND_CRIMSON)
    gc.bm_add_box_uv_g(bm, (6.80, 11.20, 0.0), (0.34, 0.68, 12.8), 0, UV_IND_CRIMSON)
    gc.bm_add_box_uv_g(bm, (-1.0, 10.88, 6.46), (16.1, 0.24, 0.18), 0, UV_IND_SILVER)
    gc.bm_add_box_uv_g(bm, (-1.0, 5.55, 6.46), (16.0, 0.26, 0.18), 0, UV_IND_SILVER)

    # Upper Recessed Dark-Glass Office Windows (Floor 2) & Ground-Floor Rolling Truck Shutters
    for wx in (-5.2, -1.0, 3.2):
        add_recessed_bay(bm, wx, 6.40, 8.85, 6.42, 3.10, 0.34, 0, UV_IND_SILVER, 0, UV_IND_GLASS_TOP, eyebrow=True)
    for sx in (-4.4, 2.4):
        add_recessed_bay(bm, sx, 0.28, 4.45, 6.42, 4.60, 0.36, 0, UV_IND_SILVER, 1, UV_SUB_SHUTTER, eyebrow=False)

    # Projecting Side Loading Canopy on +X wing (X in [+6.8..+9.0m], Y = 4.6..5.0m)
    add_solid_sloped_slab_x(bm, -5.8, 5.8, 9.00, 4.55, 6.75, 5.05, 0.14, 2, UV_MAT_ZINC_CORR, 0, UV_IND_CRIMSON)
    for pz in (-5.2, 0.0, 5.2):
        gc.bm_add_box_uv_g(bm, (8.80, 2.35, pz), (0.22, 4.28, 0.22), 2, UV_MAT_ZINC_CORR, skip_bottom=True)

    return gc.export_world_glb(
        "Kit_VN_CrimsonMetalHall", bm, [m_ind, m_sub, m_roof],
        os.path.join(BUILDINGS_DIR, "kit_vn_crimson_metal_hall.glb"),
        orm_mat_map=ORM_MAP,
    )


def build_12_kit_vn_excavator_yard_orange():
    """12. kit_vn_excavator_yard_orange.glb (~22m W x 6.8m H x 15m D; 3 Golden-Orange Excavators + Pale-Green Picket Fence)."""
    gc.clear_scene_safely()
    m_ind = make_mat_industrial()       # 0
    m_sub = make_mat_suburban()         # 1
    m_sign = make_mat_signs_km02(False) # 2
    m_roof = make_mat_materials_roof()  # 3
    bm = bmesh.new()

    # Yard ground pad (W = 22.0m, D = 14.8m)
    gc.bm_add_box_uv_g(bm, (0.0, 0.06, 0.0), (22.0, 0.12, 14.8), 3, UV_MAT_CONCRETE, skip_bottom=True)

    # Iconic Pale-Green Steel Picket Front Fence (Stop 9 photo!) with open driveway gate on right
    gc.bm_add_box_uv_g(bm, (-4.10, 1.12, 7.25), (13.4, 2.05, 0.14), 0, UV_IND_FENCE_GREEN, skip_bottom=True)
    gc.bm_add_box_uv_g(bm, (8.90, 1.12, 7.25), (4.0, 2.05, 0.14), 0, UV_IND_FENCE_GREEN, skip_bottom=True)
    for gx in (-10.85, 2.65, 6.85, 10.85):
        gc.bm_add_box_uv_g(bm, (gx, 1.24, 7.25), (0.34, 2.28, 0.34), 3, UV_MAT_CONCRETE, skip_bottom=True)

    # Tiny weathered office shack at rear-left (X = -8.0m, Z = -4.6m)
    gc.bm_add_box_uv_g(bm, (-8.0, 1.65, -4.60), (5.20, 3.10, 4.20), 1, UV_SUB_SHOP_WALL, skip_bottom=True)
    add_solid_sloped_slab_z(bm, -10.8, -5.2, 3.15, -1.60, 3.72, -6.90, 0.12, 3, UV_MAT_ZINC_CORR, 1, UV_SUB_SHOP_WALL)
    add_sign_panel(bm, -8.0, 3.75, -1.65, 4.80, 0.95, 0.12, 2, UV_S2_VINH_HUNG, UV_S2_SW_WHITE, "Z", False)

    # 3 Detailed 3D Golden-Orange Crawler Excavators posed dynamically with raised booms (H up to 6.75m!)
    add_excavator_3d(bm, -5.40, 0.12, 1.80, 18.0, 1.02, 0, UV_IND_ORANGE, 3, boom_pitch=1.35)
    add_excavator_3d(bm, 0.90, 0.12, -0.40, -10.0, 1.12, 0, UV_IND_ORANGE, 3, boom_pitch=1.32)
    add_excavator_3d(bm, 6.80, 0.12, -1.20, -24.0, 0.94, 0, UV_IND_ORANGE, 3, boom_pitch=1.22)

    return gc.export_world_glb(
        "Kit_VN_ExcavatorYard_Orange", bm, [m_ind, m_sub, m_sign, m_roof],
        os.path.join(BUILDINGS_DIR, "kit_vn_excavator_yard_orange.glb"),
        orm_mat_map=ORM_MAP,
    )


def build_13_kit_vn_excavator_yard_teal():
    """13. kit_vn_excavator_yard_teal.glb (~24m W x 6.8m H x 16m D; Teal/Orange Excavators + Road Roller + Umbrella + Sign)."""
    gc.clear_scene_safely()
    m_ind = make_mat_industrial()       # 0
    m_sub = make_mat_suburban()         # 1
    m_sign = make_mat_signs_km02(False) # 2
    m_roof = make_mat_materials_roof()  # 3
    bm = bmesh.new()

    # Yard ground pad (W = 24.0m, D = 15.8m)
    gc.bm_add_box_uv_g(bm, (0.0, 0.06, 0.0), (24.0, 0.12, 15.8), 3, UV_MAT_CONCRETE, skip_bottom=True)

    # Dark corrugated security guard booth on front-left (X = -9.6m, Z = +4.2m)
    gc.bm_add_box_uv_g(bm, (-9.60, 1.50, 4.20), (3.40, 2.76, 3.60), 0, UV_IND_WAREHOUSE, skip_bottom=True)
    add_solid_sloped_slab_z(bm, -11.6, -7.6, 2.88, 6.40, 3.32, 2.20, 0.12, 3, UV_MAT_ZINC_CORR, 0, UV_IND_WAREHOUSE)

    # Iconic Green Vietnamese Patio Umbrella beside guard booth (X = -6.2m, Z = +5.6m)
    gc.bm_add_cyl_uv_g(bm, (-6.20, 1.25, 5.60), 0.04, 0.04, 2.28, axis_g="Y", segs=6, mat_idx=3, uv_box=UV_MAT_ZINC_CORR)
    gc.bm_add_cyl_uv_g(bm, (-6.20, 2.48, 5.60), 1.38, 0.06, 0.48, axis_g="Y", segs=8, mat_idx=0, uv_box=UV_IND_EMERALD)

    # Proud Steel-Framed "CONG TY TNHH CO GIOI VINH HUNG" Signboard (X = -4.5m, Z = +7.1m, H = 6.0m)
    for bx in (-8.4, -0.6):
        gc.bm_add_cyl_uv_g(bm, (bx, 3.05, 7.10), 0.10, 0.09, 5.90, axis_g="Y", segs=6, mat_idx=3, uv_box=UV_MAT_ZINC_CORR)
    add_sign_panel(bm, -4.50, 4.95, 7.22, 9.20, 2.25, 0.16, 2, UV_S2_VINH_HUNG, UV_S2_SW_WHITE, "Z", False)

    # 3 Detailed 3D Teal-Cyan & Orange Crawler/Mini Excavators!
    add_excavator_3d(bm, -4.20, 0.12, -2.20, 16.0, 1.08, 0, UV_IND_TEAL, 3, boom_pitch=1.32)
    add_excavator_3d(bm, 2.60, 0.12, -2.60, -12.0, 0.96, 0, UV_IND_ORANGE, 3, boom_pitch=1.24)
    add_excavator_3d(bm, 8.60, 0.12, -0.80, -28.0, 0.88, 0, UV_IND_TEAL, 3, boom_pitch=1.18)

    # Detailed 3D Yellow Vibratory Road Roller parked prominently in front-right (X = +3.8m, Z = +4.2m)!
    rx, rz = 3.80, 4.20
    # Heavy front steel compactor drum (axis X, r=0.68m, W=2.0m)
    gc.bm_add_cyl_uv_g(bm, (rx, 0.80, rz + 1.45), 0.68, 0.68, 2.05, axis_g="X", segs=10, mat_idx=3, uv_box=UV_MAT_ZINC_CORR)
    # Yellow articulated chassis & engine hood
    gc.bm_add_box_uv_g(bm, (rx, 1.15, rz + 0.35), (1.75, 0.72, 2.40), 2, UV_S2_SW_YELLOW)
    gc.bm_add_box_uv_g(bm, (rx, 1.55, rz - 1.10), (1.82, 1.12, 1.65), 2, UV_S2_SW_YELLOW)
    # Operator canopy roof on 4 slender ROPS posts
    gc.bm_add_box_uv_g(bm, (rx, 2.95, rz - 0.10), (1.45, 0.12, 1.55), 2, UV_S2_SW_YELLOW)
    for px in (-0.65, 0.65):
        for pz in (-0.75, 0.55):
            gc.bm_add_box_uv_g(bm, (rx + px, 2.22, rz + pz), (0.08, 1.38, 0.08), 0, UV_IND_TIRE)
    # Rear heavy rubber drive tires
    for wx in (-0.98, 0.98):
        gc.bm_add_cyl_uv_g(bm, (rx + wx, 0.76, rz - 1.25), 0.64, 0.64, 0.42, axis_g="X", segs=10, mat_idx=0, uv_box=UV_IND_TIRE)

    return gc.export_world_glb(
        "Kit_VN_ExcavatorYard_Teal", bm, [m_ind, m_sub, m_sign, m_roof],
        os.path.join(BUILDINGS_DIR, "kit_vn_excavator_yard_teal.glb"),
        orm_mat_map=ORM_MAP,
    )


def build_14_kit_vn_warehouse_rusty_crane():
    """14. kit_vn_warehouse_rusty_crane.glb (~24m W x 13.5m H x 16m D; Weathered Warehouse + Blue Grille Fence + Crane Boom)."""
    gc.clear_scene_safely()
    m_ind = make_mat_industrial()       # 0
    m_sub = make_mat_suburban()         # 1
    m_sign = make_mat_signs_km02(False) # 2
    m_roof = make_mat_materials_roof()  # 3
    bm = bmesh.new()

    # Yard ground pad (W = 24.0m, D = 15.8m)
    gc.bm_add_box_uv_g(bm, (0.0, 0.08, 0.0), (24.0, 0.16, 15.8), 3, UV_MAT_CONCRETE, skip_bottom=True)

    # Weathered Corrugated-Iron Logistics Warehouse (W = 21.4m, D = 10.6m, Z in [-7.6..+3.0m], eave Y = 6.9m, ridge Y = 9.0m)
    gc.bm_add_box_uv_g(
        bm, (0.0, 3.60, -2.30), (21.4, 6.90, 10.6), 0,
        uv_front=UV_IND_WAREHOUSE, uv_back=UV_IND_WAREHOUSE,
        uv_left=UV_IND_STEEL_BLUE, uv_right=UV_IND_STEEL_BLUE,
        uv_top=UV_IND_STEEL_BLUE, skip_bottom=True,
    )
    add_pitched_gable_roof(
        bm, 0.0, -2.30, 21.6, 10.8, 7.05, 2.05, 0.42, 0.42,
        3, UV_MAT_ZINC_CORR, 0, UV_IND_WAREHOUSE, ridge_along="X", thick=0.14
    )
    # 2 Wide rolling steel truck bay shutters
    for sx in (-5.4, 5.4):
        add_recessed_bay(bm, sx, 0.16, 4.55, 3.02, 4.40, 0.32, 0, UV_IND_STEEL_BLUE, 1, UV_SUB_SHUTTER, eyebrow=False)

    # Iconic Royal-Blue Steel Grille Front Perimeter Fence (Z = +7.70m, H = 2.15m) + Rental Signboards!
    gc.bm_add_box_uv_g(bm, (-5.80, 1.18, 7.70), (11.6, 2.05, 0.14), 0, UV_IND_FENCE_BLUE, skip_bottom=True)
    gc.bm_add_box_uv_g(bm, (8.60, 1.18, 7.70), (6.4, 2.05, 0.14), 0, UV_IND_FENCE_BLUE, skip_bottom=True)
    for px in (-11.7, -5.8, 0.1, 5.3, 11.7):
        gc.bm_add_box_uv_g(bm, (px, 1.28, 7.70), (0.34, 2.28, 0.34), 0, UV_IND_WHITE_ALU, skip_bottom=True)
    # "CHO THUE KHO BAI NHA XUONG" signboards on front fence & upper warehouse facade!
    add_sign_panel(bm, -6.20, 2.45, 7.82, 3.80, 2.40, 0.12, 2, UV_S2_CHO_THUE, UV_S2_SW_WHITE, "Z", False)
    add_sign_panel(bm, 0.0, 5.95, 3.16, 5.20, 3.10, 0.14, 2, UV_S2_CHO_THUE, UV_S2_SW_WHITE, "Z", False)

    # Dramatic Angled Steel Lattice Crane Boom rising behind warehouse up to Y = 13.50m!
    # 4 corner chords rising from base (X=+5.2, Y=2.4, Z=-7.2) to boom tip (X=-1.4, Y=13.45, Z=-1.6)
    p0 = Vector((5.2, 2.4, -7.2))
    p1 = Vector((-1.4, 13.45, -1.6))
    offs = [Vector((-0.42, 0.0, -0.42)), Vector((0.42, 0.0, -0.42)), Vector((0.42, 0.0, 0.42)), Vector((-0.42, 0.0, 0.42))]
    for o in offs:
        a = p0 + o
        b = p1 + o * 0.55
        gc.bm_add_beam_g(bm, (a.x, a.y, a.z), (b.x, b.y, b.z), 0.11, 2, UV_S2_SW_YELLOW)
    # Crisp horizontal & diagonal lattice lacing rungs along boom (5 bays)
    for bi in range(5):
        t0, t1 = bi / 5.0, (bi + 1) / 5.0
        for ci in range(4):
            cn = (ci + 1) % 4
            pa = p0.lerp(p1, t0) + offs[ci] * (1.0 - 0.45 * t0)
            pb = p0.lerp(p1, t1) + offs[cn] * (1.0 - 0.45 * t1)
            gc.bm_add_beam_g(bm, (pa.x, pa.y, pa.z), (pb.x, pb.y, pb.z), 0.07, 2, UV_S2_SW_YELLOW)
    # Crane boom head pulley block & hanging steel hook cable
    gc.bm_add_box_uv_g(bm, (-1.4, 13.40, -1.6), (0.85, 0.65, 0.85), 0, UV_IND_ORANGE)
    gc.bm_add_beam_g(bm, (-1.4, 13.10, -1.6), (-1.4, 9.60, -1.6), 0.05, 3, UV_MAT_ZINC_CORR)

    return gc.export_world_glb(
        "Kit_VN_Warehouse_RustyCrane", bm, [m_ind, m_sub, m_sign, m_roof],
        os.path.join(BUILDINGS_DIR, "kit_vn_warehouse_rusty_crane.glb"),
        orm_mat_map=ORM_MAP,
    )


def build_15_kit_vn_corner_house_concrete():
    """15. kit_vn_corner_house_concrete.glb (~11m W x 8.2m H x 11m D; Weathered 2F Saigon Concrete Corner House + Lean-To)."""
    gc.clear_scene_safely()
    m_sub = make_mat_suburban()         # 0
    m_roof = make_mat_materials_roof()  # 1
    bm = bmesh.new()

    # Main 2-story weathered Saigon concrete house block (W = 8.4m, D = 8.4m, X in [-5.3..+3.1], Z in [-5.3..+3.1], H = 6.95m)
    cx, cz = -1.10, -1.10
    gc.bm_add_box_uv_g(
        bm, (cx, 3.48, cz), (8.40, 6.96, 8.40), 0,
        uv_front=UV_SUB_CONC_FULL, uv_back=UV_SUB_CONC_WALL,
        uv_left=UV_SUB_CONC_WALL, uv_right=UV_SUB_CONC_FULL,
        uv_top=UV_SUB_CONC_WALL, skip_bottom=True,
    )
    # Projecting weathered concrete floor-slab drip ledges & rooftop parapet wall
    gc.bm_add_box_uv_g(bm, (cx, 3.55, cz), (8.72, 0.22, 8.72), 1, UV_MAT_CONCRETE)
    gc.bm_add_box_uv_g(bm, (cx, 6.96, cz), (8.76, 0.28, 8.76), 1, UV_MAT_CONCRETE)
    # Parapet rim around flat roof (Y = 7.10..7.72m)
    gc.bm_add_box_uv_g(bm, (cx, 7.42, cz + 4.10), (8.45, 0.64, 0.24), 0, UV_SUB_CONC_WALL)
    gc.bm_add_box_uv_g(bm, (cx, 7.42, cz - 4.10), (8.45, 0.64, 0.24), 0, UV_SUB_CONC_WALL)
    gc.bm_add_box_uv_g(bm, (cx - 4.10, 7.42, cz), (0.24, 0.64, 8.00), 0, UV_SUB_CONC_WALL)
    gc.bm_add_box_uv_g(bm, (cx + 4.10, 7.42, cz), (0.24, 0.64, 8.00), 0, UV_SUB_CONC_WALL)

    # 3D Recessed wooden-shuttered upper windows w/ concrete rain eyebrows on Front (+Z)
    for wx in (-3.15, 0.95):
        add_recessed_bay(bm, wx, 4.35, 5.95, 3.12, 1.55, 0.24, 1, UV_MAT_CONCRETE, 0, UV_SUB_SHUTTER_WIN, eyebrow=True)
    # Recessed ground shop entrance bay
    add_recessed_bay(bm, -1.10, 0.05, 2.75, 3.12, 3.40, 0.30, 1, UV_MAT_CONCRETE, 0, UV_SUB_SHUTTER, eyebrow=False)

    # Weathered Corrugated Lean-To Shop Awning wrapping Front (+Z = 3.1..5.4m) & Corner Side (+X = 3.1..5.3m)!
    add_solid_sloped_slab_z(bm, -5.45, 5.35, 2.78, 5.38, 3.55, 3.05, 0.10, 0, UV_SUB_TIN_AWNING, 1, UV_MAT_ZINC_CORR)
    add_solid_sloped_slab_x(bm, -5.30, 3.10, 5.35, 2.78, 3.05, 3.55, 0.10, 0, UV_SUB_TIN_AWNING, 1, UV_MAT_ZINC_CORR)
    for px, pz in ((-5.20, 5.15), (-0.40, 5.15), (5.15, 5.15), (5.15, 0.40), (5.15, -4.90)):
        gc.bm_add_cyl_uv_g(bm, (px, 1.40, pz), 0.06, 0.055, 2.80, axis_g="Y", segs=6, mat_idx=1, uv_box=UV_MAT_ZINC_CORR)

    # Rooftop Stainless Inox Water Tank on steel stand (Y = 7.0..8.24m!)
    add_inox_water_tank(bm, -2.20, 7.02, -2.50, 1, UV_MAT_ZINC_CORR, UV_MAT_CONCRETE)

    return gc.export_world_glb(
        "Kit_VN_CornerHouse_Concrete", bm, [m_sub, m_roof],
        os.path.join(BUILDINGS_DIR, "kit_vn_corner_house_concrete.glb"),
        orm_mat_map=ORM_MAP,
    )


def build_16_kit_vn_shophouse_1f_tin():
    """16. kit_vn_shophouse_1f_tin.glb (~10m W x 5.2m H x 11m D; 1F Highway Eatery 'COM BINH DAN - CA PHE VONG')."""
    gc.clear_scene_safely()
    m_sub = make_mat_suburban()         # 0
    m_sign = make_mat_signs_km02(True)  # 1
    m_roof = make_mat_materials_roof()  # 2
    bm = bmesh.new()

    # Sidewalk concrete slab (W = 10.0m, D = 10.8m)
    gc.bm_add_box_uv_g(bm, (0.0, 0.07, 0.0), (10.0, 0.14, 10.8), 2, UV_MAT_CONCRETE, skip_bottom=True)

    # 1-Story Shop Core (W = 9.6m, D = 7.4m, Z in [-5.3..+2.1m], eave Y = 3.85m, gable ridge Y = 5.20m)
    gc.bm_add_box_uv_g(
        bm, (0.0, 2.00, -1.60), (9.60, 3.72, 7.40), 0,
        uv_front=UV_SUB_SHOP_WALL, uv_back=UV_SUB_SHOP_WALL,
        uv_left=UV_SUB_SHOP_WALL, uv_right=UV_SUB_SHOP_WALL,
        uv_top=UV_SUB_SHOP_WALL, skip_bottom=True,
    )
    add_recessed_bay(bm, -1.30, 0.14, 2.85, 2.12, 4.40, 0.34, 0, UV_SUB_SHOP_WALL, 0, UV_SUB_GARAGE_OPEN, eyebrow=False)
    add_recessed_bay(bm, 2.80, 0.14, 2.65, 2.12, 2.60, 0.28, 0, UV_SUB_SHOP_WALL, 0, UV_SUB_SHUTTER, eyebrow=False)

    add_pitched_gable_roof(
        bm, 0.0, -1.60, 9.75, 7.60, 3.85, 1.32, 0.25, 0.30,
        2, UV_MAT_ZINC_CORR, 0, UV_SUB_SHOP_WALL, ridge_along="X", thick=0.12
    )

    # Sloped corrugated-tin front porch awning (Z in [+2.1..+5.25m]) + red/yellow "COM BINH DAN" fascia sign!
    add_solid_sloped_slab_z(bm, -4.95, 4.95, 2.75, 5.25, 3.72, 2.05, 0.10, 0, UV_SUB_TIN_AWNING, 2, UV_MAT_ZINC_CORR)
    for px in (-4.65, 0.0, 4.65):
        gc.bm_add_cyl_uv_g(bm, (px, 1.44, 5.05), 0.065, 0.060, 2.62, axis_g="Y", segs=6, mat_idx=2, uv_box=UV_MAT_ZINC_CORR)
    add_sign_panel(bm, 0.0, 3.45, 5.34, 9.20, 1.24, 0.14, 1, UV_S2_COM_BINH_DAN, UV_S2_SW_RED, "Z", False)

    # Authentic Vietnamese Sidewalk Dining Tables & Bright Red/Blue Plastic Stools under porch!
    for tx in (-2.40, 2.10):
        # Stainless folding table
        gc.bm_add_box_uv_g(bm, (tx, 0.72, 3.65), (1.15, 0.06, 0.72), 2, UV_MAT_ZINC_CORR)
        for lx in (-0.48, 0.48):
            gc.bm_add_box_uv_g(bm, (tx + lx, 0.42, 3.65), (0.04, 0.56, 0.58), 2, UV_MAT_ZINC_CORR)
        # 3 bright plastic sidewalk stools around each table
        for sx, sz, col in ((-0.75, 3.65, UV_S2_SW_RED), (0.75, 3.65, UV_S2_SW_BLUE), (0.0, 4.22, UV_S2_SW_RED)):
            gc.bm_add_box_uv_g(bm, (tx + sx, 0.34, sz), (0.34, 0.42, 0.34), 1, col, skip_bottom=True)

    return gc.export_world_glb(
        "Kit_VN_Shophouse_1F_Tin", bm, [m_sub, m_sign, m_roof],
        os.path.join(BUILDINGS_DIR, "kit_vn_shophouse_1f_tin.glb"),
        orm_mat_map=ORM_MAP,
    )


def build_17_kit_vn_house_2f_thai_roof():
    """17. kit_vn_house_2f_thai_roof.glb (~8.5m W x 9.6m H x 12m D; 2F Suburban House w/ Glazed Royal-Blue Thai Roof)."""
    gc.clear_scene_safely()
    m_sub = make_mat_suburban()         # 0
    m_ind = make_mat_industrial()       # 1
    m_roof = make_mat_materials_roof()  # 2
    bm = bmesh.new()

    # Ground yard slab (W = 8.5m, D = 12.0m)
    gc.bm_add_box_uv_g(bm, (0.0, 0.08, 0.0), (8.50, 0.16, 12.0), 2, UV_MAT_CONCRETE, skip_bottom=True)

    # 2-Story Suburban House Main Block (W = 7.9m, D = 8.6m, Z in [-5.6..+3.0m], eave Y = 6.75m)
    gc.bm_add_box_uv_g(
        bm, (0.0, 3.45, -1.30), (7.90, 6.58, 8.60), 0,
        uv_front=UV_SUB_CREAM, uv_back=UV_SUB_CREAM,
        uv_left=UV_SUB_CREAM, uv_right=UV_SUB_CREAM,
        uv_top=UV_SUB_CREAM, skip_bottom=True,
    )
    # Recessed Floor 1 entry door & window + Floor 2 balcony doors (Z = +3.02m)
    add_recessed_bay(bm, -1.55, 0.16, 2.75, 3.02, 2.80, 0.28, 0, UV_SUB_CREAM, 0, UV_SUB_MOD_UPPER, eyebrow=True)
    add_recessed_bay(bm, 2.05, 0.95, 2.55, 3.02, 1.85, 0.24, 0, UV_SUB_CREAM, 0, UV_SUB_MOD_UPPER, eyebrow=True)
    add_recessed_bay(bm, 0.0, 3.55, 6.05, 3.02, 5.80, 0.30, 0, UV_SUB_CREAM, 0, UV_SUB_MOD_UPPER, eyebrow=False)

    # Protruding 3D 2nd-Floor Balcony Slab + Wrought-Iron Railing (Z = +3.0..+4.15m)
    add_balcony_3d(bm, 0.0, 3.55, 3.00, 6.40, 1.15, 0.95, 0, UV_SUB_CREAM, 1, UV_IND_TIRE, n_pickets=7)
    # Ground-floor entry portico columns supporting balcony
    for px in (-2.95, 2.95):
        gc.bm_add_box_uv_g(bm, (px, 1.82, 3.92), (0.34, 3.30, 0.34), 0, UV_SUB_CREAM, skip_bottom=True)

    # Signature Steep Royal-Blue Glazed Thai Pitched Roof (main gable + nested front entry gable!)
    add_pitched_gable_roof(
        bm, 0.0, -1.30, 8.10, 8.80, 6.72, 2.82, 0.45, 0.55,
        0, UV_SUB_THAI_BLUE, 0, UV_SUB_CREAM, ridge_along="Z", thick=0.16
    )
    # Nested forward gable hood projecting over 2nd-floor balcony (Z = +1.8..+4.45m!)
    add_pitched_gable_roof(
        bm, 0.0, 3.15, 6.10, 2.50, 6.45, 2.15, 0.35, 0.30,
        0, UV_SUB_THAI_BLUE, 0, UV_SUB_CREAM, ridge_along="Z", thick=0.14
    )

    # Front Courtyard Gate Pillars & Wrought-Iron Gate Fence at Z = +5.85m
    for px in (-4.00, -1.55, 1.55, 4.00):
        gc.bm_add_box_uv_g(bm, (px, 1.18, 5.85), (0.42, 2.20, 0.42), 0, UV_SUB_CREAM, skip_bottom=True)
    gc.bm_add_box_uv_g(bm, (-2.78, 1.02, 5.85), (2.05, 1.65, 0.12), 1, UV_IND_FENCE_BLUE, skip_bottom=True)
    gc.bm_add_box_uv_g(bm, (2.78, 1.02, 5.85), (2.05, 1.65, 0.12), 1, UV_IND_FENCE_BLUE, skip_bottom=True)
    # 3D AC outdoor unit mounted on side wall
    gc.bm_add_box_uv_g(bm, (4.10, 4.45, 1.20), (0.30, 0.54, 0.78), 1, UV_IND_WHITE_ALU)

    return gc.export_world_glb(
        "Kit_VN_House_2F_ThaiRoof", bm, [m_sub, m_ind, m_roof],
        os.path.join(BUILDINGS_DIR, "kit_vn_house_2f_thai_roof.glb"),
        orm_mat_map=ORM_MAP,
    )


def build_18_kit_vn_house_3f_shutter():
    """18. kit_vn_house_3f_shutter.glb (~7.6m W x 12.6m H x 12m D; 3F Modern Townhouse w/ Shutter & Breeze-Block)."""
    gc.clear_scene_safely()
    m_sub = make_mat_suburban()         # 0
    m_ind = make_mat_industrial()       # 1
    m_roof = make_mat_materials_roof()  # 2
    bm = bmesh.new()

    # Main 3-Story Modern Townhouse Core (W = 7.4m, D = 10.6m, Z in [-5.8..+4.8m], H = 11.4m)
    gc.bm_add_box_uv_g(
        bm, (0.0, 5.70, -0.50), (7.40, 11.40, 10.6), 0,
        uv_front=UV_SUB_CREAM, uv_back=UV_SUB_CREAM,
        uv_left=UV_SUB_CREAM, uv_right=UV_SUB_CREAM,
        uv_top=UV_SUB_CREAM, skip_bottom=True,
    )

    # Floor 1: Recessed Rolling Grey Steel Garage Shutter + Side Entry Glass Door
    add_recessed_bay(bm, -0.85, 0.02, 3.15, 4.82, 4.20, 0.36, 0, UV_SUB_GRANITE, 0, UV_SUB_SHUTTER, eyebrow=False)
    add_recessed_bay(bm, 2.30, 0.02, 2.85, 4.82, 1.45, 0.30, 0, UV_SUB_GRANITE, 1, UV_IND_GLASS_BOT, eyebrow=False)
    gc.bm_add_box_uv_g(bm, (0.0, 3.62, 5.08), (7.55, 0.28, 0.65), 0, UV_SUB_CREAM)

    # Floor 2: Protruding Balcony + Architectural White Concrete Breeze-Block Privacy Screen (`gach bong gio`)!
    add_recessed_bay(bm, -1.20, 3.76, 6.75, 4.82, 4.10, 0.32, 0, UV_SUB_CREAM, 0, UV_SUB_MOD_UPPER, eyebrow=False)
    add_balcony_3d(bm, -1.20, 3.76, 4.80, 4.40, 1.05, 0.92, 0, UV_SUB_CREAM, 1, UV_IND_TIRE, n_pickets=5)
    # Iconic floor-to-ceiling Breeze-Block feature bay on Right half (X in [+1.2..+3.55m], Z = +5.72m!)
    gc.bm_add_box_uv_g(bm, (2.35, 5.55, 5.72), (2.35, 3.55, 0.24), 0, UV_SUB_BREEZE)
    gc.bm_add_box_uv_g(bm, (2.35, 3.72, 5.30), (2.45, 0.20, 1.05), 0, UV_SUB_CREAM)
    gc.bm_add_box_uv_g(bm, (2.35, 7.40, 5.30), (2.45, 0.20, 1.05), 0, UV_SUB_CREAM)

    # Floor 3: Recessed Modern Upper Balcony + Cantilevered Concrete Roof Pergola Crown (Y = 11.4..12.6m!)
    add_recessed_bay(bm, 0.0, 7.50, 10.45, 4.82, 5.80, 0.35, 0, UV_SUB_CREAM, 0, UV_SUB_MOD_UPPER, eyebrow=False)
    add_balcony_3d(bm, 0.0, 7.50, 4.80, 7.10, 1.05, 0.92, 0, UV_SUB_CREAM, 1, UV_IND_TIRE, n_pickets=7)
    # Modern cantilevered roof slab & open concrete pergola beams
    gc.bm_add_box_uv_g(bm, (0.0, 11.45, 5.45), (7.60, 0.32, 1.55), 0, UV_SUB_CREAM)
    for bx in (-2.6, -1.3, 0.0, 1.3, 2.6):
        gc.bm_add_box_uv_g(bm, (bx, 11.48, 5.50), (0.18, 0.22, 1.35), 1, UV_IND_TIRE)
    # Rooftop parapet & Inox water tank (Y up to 12.60m!)
    gc.bm_add_box_uv_g(bm, (0.0, 11.75, 4.65), (7.45, 0.60, 0.24), 0, UV_SUB_CREAM)
    add_inox_water_tank(bm, -1.40, 11.40, -2.20, 2, UV_MAT_ZINC_CORR, UV_MAT_CONCRETE)
    # 2 Wall-mounted 3D AC outdoor units
    gc.bm_add_box_uv_g(bm, (-3.15, 6.20, 5.10), (0.76, 0.52, 0.28), 1, UV_IND_WHITE_ALU)
    gc.bm_add_box_uv_g(bm, (-3.15, 9.85, 5.10), (0.76, 0.52, 0.28), 1, UV_IND_WHITE_ALU)

    return gc.export_world_glb(
        "Kit_VN_House_3F_Shutter", bm, [m_sub, m_ind, m_roof],
        os.path.join(BUILDINGS_DIR, "kit_vn_house_3f_shutter.glb"),
        orm_mat_map=ORM_MAP,
    )


def build_19_kit_vn_kcn_warehouse_twin():
    """19. kit_vn_kcn_warehouse_twin.glb (~32m W x 10.5m H x 20m D; Twin-Gable Zinc Warehouse w/ Docks & Vents)."""
    gc.clear_scene_safely()
    m_ind = make_mat_industrial()       # 0
    m_sub = make_mat_suburban()         # 1
    m_roof = make_mat_materials_roof()  # 2
    bm = bmesh.new()

    # Main Concrete Base & Twin-Bay Warehouse Shell (W = 31.6m, D = 17.6m, Z in [-9.6..+8.0m], eave Y = 7.45m)
    gc.bm_add_box_uv_g(bm, (0.0, 0.80, -0.80), (31.8, 1.60, 17.8), 2, UV_MAT_CONCRETE, skip_bottom=True)
    gc.bm_add_box_uv_g(
        bm, (0.0, 4.52, -0.80), (31.4, 5.88, 17.4), 0,
        uv_front=UV_IND_SILVER, uv_back=UV_IND_WAREHOUSE,
        uv_left=UV_IND_WAREHOUSE, uv_right=UV_IND_WAREHOUSE,
        uv_top=UV_IND_SILVER, skip_bottom=True,
    )
    # Twin Side-by-Side Pitched Zinc Gable Roofs (Ridge along Z at X = -7.9m & X = +7.9m, Peak Y = 10.45m!)
    for rx in (-7.90, 7.90):
        add_pitched_gable_roof(
            bm, rx, -0.80, 15.80, 17.60, 7.46, 2.85, 0.25, 0.45,
            2, UV_MAT_ZINC_CORR, 0, UV_IND_SILVER, ridge_along="Z", thick=0.14
        )
        # 2 rooftop rotary steel turbine vents per ridge!
        for vz in (-4.8, 3.2):
            gc.bm_add_cyl_uv_g(bm, (rx, 10.48, vz), 0.55, 0.46, 0.56, axis_g="Y", segs=8, mat_idx=2, uv_box=UV_MAT_ZINC_CORR)

    # Raised Front Loading Dock Platform + 3 Rolling Bay Shutters + Cantilevered Steel Dock Awning!
    gc.bm_add_box_uv_g(bm, (-3.60, 0.55, 9.10), (23.8, 1.10, 2.40), 2, UV_MAT_CONCRETE, skip_bottom=True)
    for dx in (-11.2, -3.6, 4.0):
        add_recessed_bay(bm, dx, 1.10, 4.75, 7.92, 4.20, 0.34, 0, UV_IND_STEEL_BLUE, 1, UV_SUB_SHUTTER, eyebrow=False)
    add_solid_sloped_slab_z(bm, -15.6, 8.2, 5.15, 10.25, 5.65, 7.85, 0.14, 2, UV_MAT_ZINC_CORR, 0, UV_IND_BLUE)

    # Compact Front-Right White/Blue Dispatch Office Porch (X in [+9.2..+15.6m], Z in [+8.0..+10.2m])
    gc.bm_add_box_uv_g(bm, (12.40, 2.00, 9.05), (6.40, 4.00, 2.30), 0, UV_IND_TR_FULL, skip_bottom=True)
    gc.bm_add_box_uv_g(bm, (12.40, 4.10, 9.15), (6.65, 0.28, 2.55), 0, UV_IND_BLUE)

    return gc.export_world_glb(
        "Kit_VN_KCN_Warehouse_Twin", bm, [m_ind, m_sub, m_roof],
        os.path.join(BUILDINGS_DIR, "kit_vn_kcn_warehouse_twin.glb"),
        orm_mat_map=ORM_MAP,
    )


def build_20_kit_vn_belt3_cluster_urban():
    """20. kit_vn_belt3_cluster_urban.glb (~36m W x 14.5m H x 22m D; STRICTLY <= 220 tris Belt 3 Urban Block!)."""
    gc.clear_scene_safely()
    m_sub = make_mat_suburban()         # 0
    m_res = make_mat_facades_res()      # 1
    m_roof = make_mat_materials_roof()  # 2
    bm = bmesh.new()

    def add_lowpoly_gable(cx, cz, w, d, ye, rh, mat_r, uv_r, mat_w, uv_w):
        """Ultra-low-poly watertight gable cap (exactly 6 faces = 8 tris!)."""
        hx, hz = w * 0.5, d * 0.5
        u0, v0, u1, v1 = uv_w
        um = 0.5 * (u0 + u1)
        fl, fr = (cx - hx, ye, cz + hz), (cx + hx, ye, cz + hz)
        br, bl = (cx + hx, ye, cz - hz), (cx - hx, ye, cz - hz)
        rl, rr = (cx - hx, ye + rh, cz), (cx + hx, ye + rh, cz)
        gc.bm_add_quad_g(bm, fl, fr, rr, rl, uv_r, mat_r)
        gc.bm_add_quad_g(bm, br, bl, rl, rr, uv_r, mat_r)
        add_tri_g(bm, fr, br, rr, (u0, v0), (u1, v0), (um, v1), mat_w)
        add_tri_g(bm, bl, fl, rl, (u0, v0), (u1, v0), (um, v1), mat_w)

    # 1. Left 3-Story Blue Thai-Roof Townhouse Block (X = -12.8, Z = +3.2, W = 10.2, D = 11.4, H = 10.2 -> 12.6m)
    gc.bm_add_box_uv_g(
        bm, (-12.8, 5.10, 3.20), (10.2, 10.2, 11.4), 0,
        uv_front=UV_SUB_MOD_UPPER, uv_back=UV_SUB_MOD_UPPER,
        uv_left=UV_SUB_CREAM, uv_right=UV_SUB_CREAM,
        skip_bottom=True, skip_top=True,
    )
    add_lowpoly_gable(-12.8, 3.20, 10.8, 12.0, 10.2, 2.40, 0, UV_SUB_THAI_BLUE, 0, UV_SUB_CREAM)

    # 2. Center-Left 4-Story Urban Corner Block w/ Rooftop Bulkhead (X = -1.8, Z = -1.6, W = 11.6, D = 12.6, H = 13.2 -> 14.5m)
    gc.bm_add_box_uv_g(
        bm, (-1.8, 6.60, -1.60), (11.6, 13.2, 12.6), 1,
        uv_front=UV_RES_CREAM_BALC, uv_back=UV_RES_CREAM_BALC,
        uv_left=UV_RES_MOD_GREY, uv_right=UV_RES_MOD_GREY,
        uv_top=UV_RES_MOD_GREY, skip_bottom=True,
    )
    gc.bm_add_box_uv_g(bm, (-3.4, 13.85, -2.40), (4.6, 1.30, 4.4), 0, UV_SUB_CREAM, skip_bottom=True)

    # 3. Center-Right 2.5-Story Terracotta-Roofed Villa (X = +10.4, Z = +4.2, W = 11.2, D = 11.0, H = 7.8 -> 10.2m)
    gc.bm_add_box_uv_g(
        bm, (10.4, 3.90, 4.20), (11.2, 7.8, 11.0), 0,
        uv_front=UV_SUB_CONC_TOP, uv_back=UV_SUB_CONC_TOP,
        uv_left=UV_SUB_CONC_WALL, uv_right=UV_SUB_CONC_WALL,
        skip_bottom=True, skip_top=True,
    )
    add_lowpoly_gable(10.4, 4.20, 11.8, 11.6, 7.8, 2.40, 2, UV_MAT_CLAY_TILE, 0, UV_SUB_CONC_WALL)

    # 4. Rear-Right Industrial Zinc Warehouse Hall (X = +9.4, Z = -6.4, W = 16.8, D = 8.8, H = 6.8 -> 9.0m)
    gc.bm_add_box_uv_g(
        bm, (9.4, 3.40, -6.40), (16.8, 6.8, 8.8), 2,
        uv_front=UV_MAT_PLASTER, uv_back=UV_MAT_PLASTER,
        uv_left=UV_MAT_PLASTER, uv_right=UV_MAT_PLASTER,
        skip_bottom=True, skip_top=True,
    )
    add_lowpoly_gable(9.4, -6.40, 17.2, 9.2, 6.8, 2.20, 2, UV_MAT_ZINC_CORR, 2, UV_MAT_PLASTER)

    # 5. Front-Left Low Terracotta Shop Wing (X = -11.6, Z = -6.6, W = 9.2, D = 7.2, H = 5.4 -> 7.0m)
    gc.bm_add_box_uv_g(
        bm, (-11.6, 2.70, -6.60), (9.2, 5.4, 7.2), 0,
        uv_front=UV_SUB_SHOP_WALL, uv_back=UV_SUB_SHOP_WALL,
        uv_left=UV_SUB_SHOP_WALL, uv_right=UV_SUB_SHOP_WALL,
        skip_bottom=True, skip_top=True,
    )
    add_lowpoly_gable(-11.6, -6.60, 9.6, 7.6, 5.4, 1.60, 2, UV_MAT_CLAY_TILE, 0, UV_SUB_SHOP_WALL)

    return gc.export_world_glb(
        "Kit_VN_Belt3_Cluster_Urban", bm, [m_sub, m_res, m_roof],
        os.path.join(BUILDINGS_DIR, "kit_vn_belt3_cluster_urban.glb"),
        orm_mat_map=ORM_MAP,
    )


# ===========================================================================
# C. 3 NEW ORGANIC 3D FOLIAGE / FOREST GLBs (assets/world_vn/foliage/)
# ===========================================================================

def build_21_tree_vn_coconut_palm():
    """21. tree_vn_coconut_palm.glb (~11.5m H; Curved Coconut Palm + 10 Arched Feathered Fronds, <= 260 tris!)."""
    gc.clear_scene_safely()
    m_bark = make_mat_foliage_bark()  # 0
    m_fol = make_mat_foliage_mask()   # 1
    bm = bmesh.new()

    # 1. Gracefully leaning curved coconut palm trunk (Y = 0.0..9.60m, segs=5 -> ~56 tris!)
    trunk_pts = [
        (0.00, 0.00, 0.00),
        (0.18, 1.85, 0.12),
        (0.48, 3.85, 0.24),
        (0.82, 5.95, 0.30),
        (1.04, 7.90, 0.28),
        (1.12, 9.60, 0.22),
    ]
    trunk_r = [0.27, 0.21, 0.19, 0.17, 0.15, 0.12]
    gc.bm_add_tube_uv_g(bm, trunk_pts, trunk_r, segs=5, mat_idx=0, uv_box=UV_BARK_PALM, cap=True)

    # 2. Exactly 10 lush wide arched 3D coconut fronds + 2 upright heart fronds (12 x 12 = 144 + 56 = 200 tris <= 260!)
    crown = (1.12, 9.48, 0.22)
    fronds = [
        # Lower drooping tropical fronds (4)
        (12, 14, 4.35, 2.15, 2.55),
        (104, 16, 4.25, 2.10, 2.48),
        (194, 13, 4.40, 2.15, 2.60),
        (286, 15, 4.20, 2.10, 2.45),
        # Spreading middle tier (4)
        (56, 36, 4.55, 2.25, 2.05),
        (146, 38, 4.45, 2.20, 2.00),
        (236, 35, 4.55, 2.25, 2.08),
        (326, 39, 4.40, 2.20, 1.98),
        # Tall sunlit crown fronds reaching ~11.6m (4)
        (35, 62, 3.35, 1.85, 0.85),
        (125, 65, 3.30, 1.85, 0.80),
        (215, 63, 3.35, 1.85, 0.85),
        (305, 66, 3.25, 1.80, 0.78),
    ]
    for yaw, pitch, flen, fw, droop in fronds:
        add_coconut_frond(bm, crown, yaw, pitch, flen, fw, droop, 1, UV_FOL_PALM)

    return gc.export_world_glb(
        "Tree_VN_CoconutPalm", bm, [m_bark, m_fol],
        os.path.join(FOLIAGE_DIR, "tree_vn_coconut_palm.glb"),
        smooth=True,
        foliage_mask_mats={"mat_foliage_mask": 0.45},
    )


def build_22_tree_vn_banyan_dense():
    """22. tree_vn_banyan_dense.glb (~10.5m H x 10m W; Wide Spreading Tropical Banyan, <= 340 tris!)."""
    gc.clear_scene_safely()
    m_bark = make_mat_foliage_bark()  # 0
    m_fol = make_mat_foliage_mask()   # 1
    bm = bmesh.new()

    # 1. Sturdy flared tropical banyan trunk (Y = 0..4.5m, segs=6 -> 44 tris) + 4 wide spreading limbs (64 tris)
    gc.bm_add_tube_uv_g(
        bm, [(0.0, 0.0, 0.0), (0.06, 1.45, -0.04), (-0.04, 3.05, 0.04), (0.0, 4.55, 0.0)],
        [0.58, 0.40, 0.34, 0.24], segs=6, mat_idx=0, uv_box=UV_BARK_SHADE, cap=True
    )
    limbs = [
        [(0.0, 3.45, 0.0), (1.75, 4.85, 1.45), (3.40, 5.90, 2.40)],
        [(0.0, 3.65, 0.0), (-1.85, 4.95, 1.35), (-3.50, 6.05, 2.25)],
        [(0.0, 3.85, 0.0), (-1.65, 5.15, -1.65), (-3.15, 6.20, -2.75)],
        [(0.0, 3.70, 0.0), (1.70, 5.00, -1.55), (3.25, 6.10, -2.65)],
    ]
    for pts in limbs:
        gc.bm_add_tube_uv_g(bm, pts, [0.20, 0.14, 0.08], segs=4, mat_idx=0, uv_box=UV_BARK_SHADE, cap=True)

    # 2. 22 Wide-spreading volumetric domed leaf clusters (22 x 8 = 176 tris -> total ~284 tris <= 340!)
    clusters = [
        # Wide spreading outer skirt (8 clusters around R ~ 3.4..4.2m -> total canopy W ~ 10.2m!)
        ((3.65, 5.55, 1.30), 1.95, 1.65, 18, 12, UV_FOL_LEAF_A),
        ((1.45, 5.45, 3.65), 2.00, 1.60, 65, 14, UV_FOL_LEAF_B),
        ((-2.15, 5.60, 3.25), 1.95, 1.65, 118, 12, UV_FOL_LEAF_A),
        ((-3.85, 5.50, 0.65), 2.00, 1.60, 168, 14, UV_FOL_LEAF_B),
        ((-3.10, 5.65, -2.55), 1.95, 1.65, 218, 12, UV_FOL_LEAF_A),
        ((-0.45, 5.45, -3.75), 2.00, 1.60, 266, 14, UV_FOL_LEAF_B),
        ((2.65, 5.60, -2.85), 1.95, 1.65, 315, 12, UV_FOL_LEAF_A),
        ((3.75, 5.45, -1.15), 1.90, 1.60, 352, 14, UV_FOL_LEAF_B),
        # Dense mid-crown dome (8 clusters around R ~ 1.8..2.6m, Y = 7.0..7.8m)
        ((2.35, 7.20, 1.65), 2.15, 1.80, 30, 6, UV_FOL_LEAF_B),
        ((-0.45, 7.35, 2.55), 2.15, 1.80, 92, 8, UV_FOL_LEAF_A),
        ((-2.55, 7.15, 1.15), 2.10, 1.80, 148, 6, UV_FOL_LEAF_B),
        ((-2.15, 7.35, -1.85), 2.15, 1.80, 204, 8, UV_FOL_LEAF_A),
        ((0.45, 7.20, -2.55), 2.10, 1.80, 260, 6, UV_FOL_LEAF_B),
        ((2.55, 7.35, -1.15), 2.15, 1.80, 322, 8, UV_FOL_LEAF_A),
        ((0.00, 6.65, 0.00), 2.35, 1.90, 45, 0, UV_FOL_LEAF_B),
        ((0.00, 7.65, 0.20), 2.20, 1.80, 135, 0, UV_FOL_LEAF_A),
        # Sunlit rounded upper crown reaching H ~ 10.5m! (6 clusters)
        ((1.45, 8.65, 0.95), 1.85, 1.60, 20, -6, UV_FOL_LEAF_A),
        ((-1.45, 8.70, 0.85), 1.85, 1.60, 110, -6, UV_FOL_LEAF_B),
        ((-1.15, 8.75, -1.30), 1.85, 1.60, 215, -6, UV_FOL_LEAF_A),
        ((1.25, 8.65, -1.15), 1.85, 1.60, 305, -6, UV_FOL_LEAF_B),
        ((0.20, 9.45, 0.15), 1.85, 1.55, 65, 0, UV_FOL_LEAF_A),
        ((-0.20, 9.35, -0.25), 1.75, 1.50, 155, 0, UV_FOL_LEAF_B),
    ]
    for ctr, rw, rh, yaw, tilt, uv in clusters:
        add_domed_leaf_cluster(bm, ctr, rw, rh, yaw, tilt, 1, uv)

    return gc.export_world_glb(
        "Tree_VN_BanyanDense", bm, [m_bark, m_fol],
        os.path.join(FOLIAGE_DIR, "tree_vn_banyan_dense.glb"),
        smooth=True,
        foliage_mask_mats={"mat_foliage_mask": 0.45},
    )


def build_23_forest_vn_hill_grove():
    """23. forest_vn_hill_grove.glb (~22m W x 13.5m H x 18m D; Fused 3-Tree Belt 2/3 Grove, STRICTLY <= 320 tris!)."""
    gc.clear_scene_safely()
    m_bark = make_mat_foliage_bark()  # 0
    m_fol = make_mat_foliage_mask()   # 1
    bm = bmesh.new()

    # 1. Three sturdy tropical woodland trunks spanning the 22m x 18m footprint (3 x 26 = ~78 tris!)
    trunks = [
        # Center rainforest giant (H = 13.5m)
        ([(0.0, 0.0, 0.0), (0.15, 3.6, -0.10), (-0.08, 7.6, 0.15)], [0.58, 0.40, 0.24]),
        # Left-front broadleaf tree (H = 10.6m)
        ([(-6.4, 0.0, 4.0), (-6.1, 2.9, 3.8), (-6.3, 6.0, 4.1)], [0.46, 0.34, 0.20]),
        # Right-back tropical tree (H = 11.8m)
        ([(6.6, 0.0, -3.6), (6.4, 3.2, -3.4), (6.7, 6.6, -3.7)], [0.50, 0.36, 0.22]),
    ]
    for pts, rads in trunks:
        gc.bm_add_tube_uv_g(bm, pts, rads, segs=5, mat_idx=0, uv_box=UV_BARK_SHADE, cap=True)

    # 2. 26 Oversized Billowing 3D Domed Woodland Canopy Clusters (26 x 8 = 208 tris -> total ~286 tris <= 320!)
    clusters = [
        # Undergrowth & low outer forest skirt (Y = 3.8..5.8m, lush ground-hugging depth!)
        ((-8.2, 4.6, 5.2), 3.1, 2.5, 22, 12, UV_FOL_LEAF_A),
        ((-3.4, 4.4, 6.4), 3.2, 2.5, 68, 14, UV_FOL_LEAF_B),
        ((3.2, 4.5, 5.8), 3.3, 2.6, 114, 12, UV_FOL_LEAF_A),
        ((8.4, 4.7, 2.2), 3.1, 2.5, 162, 14, UV_FOL_LEAF_B),
        ((8.2, 4.8, -5.2), 3.2, 2.6, 212, 12, UV_FOL_LEAF_A),
        ((1.8, 4.5, -6.8), 3.3, 2.5, 258, 14, UV_FOL_LEAF_B),
        ((-5.8, 4.6, -5.6), 3.2, 2.6, 305, 12, UV_FOL_LEAF_A),
        ((-8.8, 4.5, -0.6), 3.1, 2.5, 345, 14, UV_FOL_LEAF_B),
        # Dense mid-woodland canopy mass connecting all 3 trees seamlessly (Y = 6.8..8.8m!)
        ((-6.8, 7.2, 4.2), 3.5, 2.9, 15, 6, UV_FOL_LEAF_B),
        ((-5.4, 7.8, 1.4), 3.6, 3.0, 58, 4, UV_FOL_LEAF_A),
        ((-1.8, 7.4, 4.8), 3.5, 2.9, 102, 8, UV_FOL_LEAF_B),
        ((2.8, 7.6, 3.6), 3.6, 3.0, 145, 6, UV_FOL_LEAF_A),
        ((6.8, 7.4, 0.2), 3.5, 2.9, 192, 6, UV_FOL_LEAF_B),
        ((6.6, 7.9, -3.6), 3.6, 3.0, 236, 4, UV_FOL_LEAF_A),
        ((2.2, 7.5, -4.8), 3.6, 2.9, 282, 8, UV_FOL_LEAF_B),
        ((-3.6, 7.4, -3.8), 3.5, 2.9, 326, 6, UV_FOL_LEAF_A),
        ((0.0, 7.8, 0.0), 4.0, 3.3, 45, 0, UV_FOL_LEAF_B),
        # Upper multi-peak rainforest crowns (left ~10.6m, right ~11.8m, center giant ~13.5m!)
        ((-6.2, 9.2, 3.8), 3.0, 2.4, 30, -4, UV_FOL_LEAF_A),
        ((6.5, 10.2, -3.5), 3.2, 2.6, 120, -4, UV_FOL_LEAF_B),
        ((4.8, 9.8, -1.8), 3.0, 2.5, 210, -4, UV_FOL_LEAF_A),
        ((-2.2, 10.2, 1.8), 3.3, 2.7, 75, -6, UV_FOL_LEAF_B),
        ((2.2, 10.4, 1.2), 3.3, 2.7, 165, -6, UV_FOL_LEAF_A),
        ((1.8, 10.3, -2.0), 3.2, 2.6, 255, -6, UV_FOL_LEAF_B),
        ((-1.9, 10.2, -1.8), 3.2, 2.6, 340, -6, UV_FOL_LEAF_A),
        ((0.2, 11.7, 0.2), 3.2, 2.7, 40, 0, UV_FOL_LEAF_A),
        ((-0.2, 11.9, -0.2), 3.0, 2.4, 130, 0, UV_FOL_LEAF_B),
    ]
    for ctr, rw, rh, yaw, tilt, uv in clusters:
        add_domed_leaf_cluster(bm, ctr, rw, rh, yaw, tilt, 1, uv)

    return gc.export_world_glb(
        "Forest_VN_HillGrove", bm, [m_bark, m_fol],
        os.path.join(FOLIAGE_DIR, "forest_vn_hill_grove.glb"),
        smooth=True,
        foliage_mask_mats={"mat_foliage_mask": 0.45},
    )


# ===========================================================================
# D. 5 NEW STREET-VIEW HIGHWAY PROPS (assets/world_vn/props/)
# ===========================================================================

def build_24_prop_vn_billboard_truss():
    """24. prop_vn_billboard_truss.glb (~10.5m W x 12.5m H x 2.0m D; Twin-Column Steel Lattice Highway Billboard)."""
    gc.clear_scene_safely()
    m_sign = make_mat_signs_km02(True)  # 0 ("LOP XE TAI CAO CAP VIET NAM")
    m_roof = make_mat_materials_roof()  # 1 (galvanized lattice truss)
    m_led = make_mat_lamp_emissive()    # 2 (overhead billboard floodlights)
    bm = bmesh.new()

    # 1. Twin Heavy Concrete Footings & Steel Lattice Columns at X = +-3.30m (Y = 0.0..8.10m)
    for sx in (-3.30, 3.30):
        gc.bm_add_box_uv_g(bm, (sx, 0.28, 0.0), (1.35, 0.56, 1.35), 1, UV_MAT_CONCRETE, skip_bottom=True)
        # 4 vertical steel chords per twin column
        for dx in (-0.34, 0.34):
            for dz in (-0.34, 0.34):
                gc.bm_add_box_uv_g(bm, (sx + dx, 4.30, dz), (0.12, 7.60, 0.12), 1, UV_MAT_ZINC_CORR, skip_bottom=True)
        # Diagonal lattice X-bracing along column height (3 bays)
        for by0 in (0.65, 3.10, 5.55):
            by1 = by0 + 2.45
            gc.bm_add_beam_g(bm, (sx - 0.34, by0, 0.34), (sx + 0.34, by1, 0.34), 0.06, 1, UV_MAT_ZINC_CORR)
            gc.bm_add_beam_g(bm, (sx + 0.34, by0, -0.34), (sx - 0.34, by1, -0.34), 0.06, 1, UV_MAT_ZINC_CORR)
            gc.bm_add_beam_g(bm, (sx + 0.34, by0, 0.34), (sx + 0.34, by1, -0.34), 0.06, 1, UV_MAT_ZINC_CORR)
            gc.bm_add_beam_g(bm, (sx - 0.34, by0, -0.34), (sx - 0.34, by1, 0.34), 0.06, 1, UV_MAT_ZINC_CORR)

    # Horizontal truss cross-tie connecting twin columns at Y = 4.20m & Y = 7.65m + catwalk grating!
    gc.bm_add_box_uv_g(bm, (0.0, 4.20, 0.0), (6.80, 0.24, 0.24), 1, UV_MAT_ZINC_CORR)
    gc.bm_add_box_uv_g(bm, (0.0, 7.65, 0.0), (10.50, 0.20, 1.45), 1, UV_MAT_ZINC_CORR)

    # 2. Monumental Double-Sided "LOP XE TAI VIET NAM" Highway Board (W = 10.5m, H = 4.45m, Y = 7.80..12.25m!)
    add_sign_panel(bm, 0.0, 10.02, 0.0, 10.50, 4.45, 0.44, 0, UV_S2_BILLBOARD_TIRE, UV_S2_SW_NAVY, "Z", True)

    # 3. Top Floodlight Lighting Rail & 4 Projecting Lamps (Z = +-1.00m -> D = 2.00m, H = 12.50m!)
    for lz in (-0.98, 0.98):
        gc.bm_add_box_uv_g(bm, (0.0, 12.42, lz), (8.80, 0.08, 0.08), 1, UV_MAT_ZINC_CORR)
        for lx in (-3.2, 0.0, 3.2):
            gc.bm_add_box_uv_g(bm, (lx, 12.42, lz * 0.5), (0.08, 0.08, 0.98), 1, UV_MAT_ZINC_CORR)
            gc.bm_add_box_uv_g(bm, (lx, 12.40, lz), (0.42, 0.16, 0.22), 2, (0.0, 0.0, 1.0, 1.0))

    return gc.export_world_glb(
        "Prop_VN_BillboardTruss", bm, [m_sign, m_roof, m_led],
        os.path.join(PROPS_DIR, "prop_vn_billboard_truss.glb"),
        orm_mat_map=ORM_MAP,
    )


def build_25_prop_vn_tower_crane():
    """25. prop_vn_tower_crane.glb (~26m jib x 38m H; Lightweight Yellow/White Lattice Tower Crane, STRICTLY <= 320 tris!)."""
    gc.clear_scene_safely()
    m_sign = make_mat_signs_km02(False) # 0 (yellow & white crane steel)
    m_roof = make_mat_materials_roof()  # 1 (concrete ballast & cables)
    bm = bmesh.new()

    def add_lite_strut(p0_g, p1_g, thickness, mat_idx, uv_box):
        """Ultra-light 3-sided triangular truss strut without hidden caps (6 tris instead of 12!)."""
        a, b = gc.g2b(*p0_g), gc.g2b(*p1_g)
        vec = b - a
        if vec.length < 1e-5:
            return
        tan = vec.normalized()
        up = Vector((0.0, 0.0, 1.0)) if abs(tan.z) < 0.92 else Vector((1.0, 0.0, 0.0))
        side = tan.cross(up).normalized()
        up2 = side.cross(tan).normalized()
        r = thickness * 0.58
        angles = (0.0, 2.094395, 4.18879)
        r0 = [bm.verts.new(a + (side * math.cos(t) + up2 * math.sin(t)) * r) for t in angles]
        r1 = [bm.verts.new(b + (side * math.cos(t) + up2 * math.sin(t)) * r) for t in angles]
        u0, v0, u1, v1 = uv_box
        uv_layer = bm.loops.layers.uv.verify()
        for s in range(3):
            sn = (s + 1) % 3
            f = bm.faces.new((r0[s], r0[sn], r1[sn], r1[s]))
            f.material_index = mat_idx
            for lp, uv in zip(f.loops, ((u0, v0), (u1, v0), (u1, v1), (u0, v1))):
                lp[uv_layer].uv = uv

    # 1. Concrete Ballast Base flush at Y = 0.0..1.0m (10 tris)
    gc.bm_add_box_uv_g(bm, (0.0, 0.50, 0.0), (2.80, 1.00, 2.80), 1, UV_MAT_CONCRETE, skip_bottom=True)

    # 2. Tall Open-Lattice Yellow Steel Tower Mast (Y = 1.0..34.8m; 4 chords = 24 tris + 8 Z-braces = 48 tris!)
    for cx in (-0.75, 0.75):
        for cz in (-0.75, 0.75):
            add_lite_strut((cx, 1.0, cz), (cx, 34.8, cz), 0.22, 0, UV_S2_SW_YELLOW)
    for bi in range(4):
        y0 = 1.2 + bi * 8.2
        y1 = y0 + 8.2
        if bi % 2 == 0:
            add_lite_strut((-0.75, y0, 0.75), (0.75, y1, 0.75), 0.14, 0, UV_S2_SW_YELLOW)
            add_lite_strut((0.75, y0, -0.75), (-0.75, y1, -0.75), 0.14, 0, UV_S2_SW_YELLOW)
        else:
            add_lite_strut((0.75, y0, 0.75), (-0.75, y1, 0.75), 0.14, 0, UV_S2_SW_YELLOW)
            add_lite_strut((-0.75, y0, -0.75), (0.75, y1, -0.75), 0.14, 0, UV_S2_SW_YELLOW)

    # 3. White Operator Cabin beside Slewing Ring + Apex Cathead Spire up to Y = 38.0m! (54 tris)
    gc.bm_add_box_uv_g(bm, (1.45, 32.90, 0.85), (1.35, 2.25, 1.65), 0, UV_S2_SW_WHITE)
    gc.bm_add_box_uv_g(bm, (0.0, 34.45, 0.0), (1.90, 0.70, 1.90), 0, UV_S2_SW_WHITE)
    for sx, sz in ((-0.75, 0.75), (0.75, 0.75), (0.75, -0.75), (-0.75, -0.75)):
        add_lite_strut((sx, 34.8, sz), (0.0, 38.0, 0.0), 0.18, 0, UV_S2_SW_YELLOW)

    # 4. Horizontal 26.0m Lattice Jib (X in [-7.5..+18.5m]) + Cables + Counterweights + Hook! (~118 tris -> TOTAL ~254 <= 320!)
    add_lite_strut((-7.5, 35.85, 0.0), (18.5, 35.85, 0.0), 0.22, 0, UV_S2_SW_YELLOW)
    add_lite_strut((-7.5, 34.65, 0.65), (18.5, 34.65, 0.65), 0.18, 0, UV_S2_SW_YELLOW)
    add_lite_strut((-7.5, 34.65, -0.65), (18.5, 34.65, -0.65), 0.18, 0, UV_S2_SW_YELLOW)
    for jx in (2.5, 7.5, 12.5, 17.5):
        add_lite_strut((jx - 2.0, 34.65, 0.65), (jx, 35.85, 0.0), 0.12, 0, UV_S2_SW_YELLOW)
        add_lite_strut((jx - 2.0, 34.65, -0.65), (jx, 35.85, 0.0), 0.12, 0, UV_S2_SW_YELLOW)
    add_lite_strut((0.0, 37.9, 0.0), (14.2, 35.85, 0.0), 0.10, 1, UV_MAT_ZINC_CORR)
    add_lite_strut((0.0, 37.9, 0.0), (-7.0, 35.85, 0.0), 0.10, 1, UV_MAT_ZINC_CORR)
    gc.bm_add_box_uv_g(bm, (-6.20, 35.20, 0.0), (2.40, 1.55, 1.65), 1, UV_MAT_CONCRETE)
    gc.bm_add_box_uv_g(bm, (12.50, 34.40, 0.0), (0.95, 0.35, 1.20), 0, UV_S2_SW_RED)
    add_lite_strut((12.50, 34.20, 0.0), (12.50, 25.40, 0.0), 0.10, 1, UV_MAT_ZINC_CORR)
    gc.bm_add_box_uv_g(bm, (12.50, 25.10, 0.0), (0.55, 0.72, 0.32), 0, UV_S2_SW_YELLOW)

    return gc.export_world_glb(
        "Prop_VN_TowerCrane", bm, [m_sign, m_roof],
        os.path.join(PROPS_DIR, "prop_vn_tower_crane.glb"),
        orm_mat_map=ORM_MAP,
    )


def build_26_prop_vn_gantry_lane_blue():
    """26. prop_vn_gantry_lane_blue.glb (~8.5m arm x 7.2m H; Cantilever Post at X=0 extending -X, QCVN 3-Lane Board facing +Z!)."""
    gc.clear_scene_safely()
    m_sign = make_mat_signs_km02(True)  # 0 (QCVN 3-lane blue board 80/60/50)
    m_roof = make_mat_materials_roof()  # 1 (galvanized steel pole & arm)
    bm = bmesh.new()

    # 1. Bolted Steel Base Flange & Vertical Galvanized Highway Post strictly at X = 0.0, Z = 0.0 (Y = 0.0..7.20m)
    gc.bm_add_box_uv_g(bm, (0.0, 0.14, 0.0), (0.68, 0.28, 0.68), 1, UV_MAT_CONCRETE, skip_bottom=True)
    gc.bm_add_cyl_uv_g(bm, (0.0, 3.74, 0.0), 0.18, 0.14, 6.92, axis_g="Y", segs=8, mat_idx=1, uv_box=UV_MAT_ZINC_CORR)

    # 2. Horizontal Double-Chord Cantilever Steel Truss Arm extending along -X to X = -8.50m (underside Y = 5.95m >= 5.5m!)
    gc.bm_add_cyl_uv_g(bm, (-4.25, 6.90, 0.0), 0.085, 0.068, 8.50, axis_g="X", segs=8, mat_idx=1, uv_box=UV_MAT_ZINC_CORR)
    gc.bm_add_cyl_uv_g(bm, (-4.25, 6.02, 0.0), 0.085, 0.068, 8.50, axis_g="X", segs=8, mat_idx=1, uv_box=UV_MAT_ZINC_CORR)
    # Open truss web diagonals between top & bottom chords (4 bays)
    for bx in (-1.0, -3.0, -5.0, -7.0):
        gc.bm_add_beam_g(bm, (bx, 6.02, 0.0), (bx - 1.2, 6.90, 0.0), 0.055, 1, UV_MAT_ZINC_CORR)
        gc.bm_add_beam_g(bm, (bx, 6.02, 0.0), (bx, 6.90, 0.0), 0.055, 1, UV_MAT_ZINC_CORR)

    # 3. Crisp QCVN 3-Lane Blue Overhead Board ("80 / 60 / 50") facing +Z toward approaching drivers!
    # Mounted centered at X = -5.40m, Y = 6.50m (bottom Y = 5.52m >= 5.50m!), W = 5.60m, H = 1.96m
    add_sign_panel(bm, -5.40, 6.50, 0.16, 5.60, 1.96, 0.10, 0, UV_S2_QCVN_3LANE, UV_S2_SW_SILVER, "Z", False)

    return gc.export_world_glb(
        "Prop_VN_Gantry_LaneBlue", bm, [m_sign, m_roof],
        os.path.join(PROPS_DIR, "prop_vn_gantry_lane_blue.glb"),
        orm_mat_map=ORM_MAP,
    )


def build_27_prop_vn_bus_stop_shelter():
    """27. prop_vn_bus_stop_shelter.glb (~5.5m W x 3.2m H x 2.2m D; TP.HCM 'DIEM DUNG XE BUYT' + 'VA VO 24/24')."""
    gc.clear_scene_safely()
    m_ind = make_mat_industrial()       # 0
    m_sign = make_mat_signs_km02(False) # 1
    m_roof = make_mat_materials_roof()  # 2
    bm = bmesh.new()

    # 1. Concrete Shelter Pad (W = 5.5m, D = 2.2m, H = 0.10m)
    gc.bm_add_box_uv_g(bm, (0.0, 0.05, 0.0), (5.50, 0.10, 2.20), 2, UV_MAT_CONCRETE, skip_bottom=True)

    # 2. TP.HCM Blue & White Bus Stop Shelter Canopy (X in [-1.8..+1.8m], W = 3.6m, D = 1.8m, H = 2.88m)
    for cx in (-1.55, 1.55):
        gc.bm_add_cyl_uv_g(bm, (cx, 1.38, -0.58), 0.075, 0.070, 2.56, axis_g="Y", segs=8, mat_idx=0, uv_box=UV_IND_BLUE)
    # Frosted dark glass / Alu back windbreak panel & map light-box
    gc.bm_add_box_uv_g(bm, (0.0, 1.38, -0.62), (3.00, 1.92, 0.08), 0, UV_IND_GLASS_TOP)
    # Sloped blue-and-white cantilevered roof canopy
    add_solid_sloped_slab_z(bm, -1.90, 1.90, 2.58, 0.92, 2.86, -0.82, 0.12, 0, UV_IND_WHITE_ALU, 0, UV_IND_BLUE)
    # Crisp "DIEM DUNG XE BUYT" header fascia facing +Z!
    add_sign_panel(bm, 0.0, 2.74, 0.98, 2.65, 0.56, 0.08, 1, UV_S2_BUS_STOP, UV_S2_SW_BLUE, "Z", False)
    # 3-seat blue perforated metal waiting bench
    gc.bm_add_box_uv_g(bm, (0.0, 0.54, -0.18), (2.40, 0.08, 0.46), 0, UV_IND_BLUE)
    gc.bm_add_box_uv_g(bm, (0.0, 0.84, -0.38), (2.40, 0.42, 0.07), 0, UV_IND_BLUE)
    for lx in (-0.95, 0.95):
        gc.bm_add_box_uv_g(bm, (lx, 0.30, -0.18), (0.07, 0.42, 0.40), 2, UV_MAT_ZINC_CORR, skip_bottom=True)

    # 3. Standalone TP.HCM Bus Route Sign Pole on Left (X = -2.38m, H = 3.20m!)
    gc.bm_add_cyl_uv_g(bm, (-2.38, 1.65, 0.42), 0.045, 0.045, 3.10, axis_g="Y", segs=6, mat_idx=2, uv_box=UV_MAT_ZINC_CORR)
    add_sign_panel(bm, -2.38, 2.78, 0.42, 0.72, 0.56, 0.07, 1, UV_S2_BUS_STOP, UV_S2_SW_BLUE, "Z", True)

    # 4. Companion Yellow "VA VO 24/24" Roadside Stand + 2 Stacked Tires on Right (X = +2.32m)!
    gc.bm_add_cyl_uv_g(bm, (2.32, 0.98, 0.28), 0.04, 0.04, 1.76, axis_g="Y", segs=6, mat_idx=2, uv_box=UV_MAT_ZINC_CORR)
    add_sign_panel(bm, 2.32, 1.56, 0.28, 0.88, 0.62, 0.07, 1, UV_S2_VA_VO, UV_S2_SW_YELLOW, "Z", True)
    for ti in range(2):
        gc.bm_add_cyl_uv_g(bm, (2.32, 0.25 + ti * 0.28, -0.36), 0.40, 0.40, 0.26, axis_g="Y", segs=8, mat_idx=0, uv_box=UV_IND_TIRE)

    return gc.export_world_glb(
        "Prop_VN_BusStopShelter", bm, [m_ind, m_sign, m_roof],
        os.path.join(PROPS_DIR, "prop_vn_bus_stop_shelter.glb"),
        orm_mat_map=ORM_MAP,
    )


def build_28_prop_vn_parked_flatbed_truck():
    """28. prop_vn_parked_flatbed_truck.glb (~2.5m W x 3.4m H x 11.8m L; Vietnamese Cargo/Tarpaulin Truck, <= 450 tris!)."""
    gc.clear_scene_safely()
    m_ind = make_mat_industrial()       # 0
    m_sign = make_mat_signs_km02(False) # 1
    m_roof = make_mat_materials_roof()  # 2
    bm = bmesh.new()

    # Exact envelope: W = 2.50m, H = 3.42m, L = 11.80m (Z in [-5.90..+5.90], front facing +Z!)
    # 1. Sculpted Forward-Control White/Blue Cab (Z in [+3.45..+5.90m], Y = 0.65..3.15m)
    gc.bm_add_box_uv_g(
        bm, (0.0, 1.78, 4.68), (2.42, 2.24, 2.42), 1,
        uv_front=UV_S2_SW_WHITE, uv_back=UV_S2_SW_WHITE,
        uv_left=UV_S2_SW_WHITE, uv_right=UV_S2_SW_WHITE,
        uv_top=UV_S2_SW_WHITE, uv_bottom=UV_S2_SW_DARK,
    )
    # Dark panoramic windshield & side cab windows
    gc.bm_add_box_uv_g(bm, (0.0, 2.28, 5.90), (2.18, 0.92, 0.06), 0, UV_IND_GLASS_TOP)
    gc.bm_add_box_uv_g(bm, (0.0, 2.22, 4.95), (2.45, 0.78, 1.15), 0, UV_IND_GLASS_TOP)
    # Front dark grille, steel bumper & warm headlights
    gc.bm_add_box_uv_g(bm, (0.0, 1.38, 5.90), (1.88, 0.62, 0.06), 0, UV_IND_MESH)
    gc.bm_add_box_uv_g(bm, (0.0, 0.80, 5.84), (2.46, 0.42, 0.16), 0, UV_IND_BLUE)
    for hx in (-0.96, 0.96):
        gc.bm_add_box_uv_g(bm, (hx, 0.82, 5.93), (0.34, 0.18, 0.04), 1, UV_S2_SW_YELLOW)
    # Aerodynamic rooftop wind fairing above cab (Y = 2.90..3.36m)
    add_solid_sloped_slab_z(bm, -1.10, 1.10, 2.94, 5.65, 3.36, 3.60, 0.12, 1, UV_S2_SW_WHITE, 0, UV_IND_BLUE)

    # 2. Heavy Steel Chassis, Side Fuel Tanks & Stake-Side Flatbed Cargo Deck (Z in [-5.90..+3.35m])
    gc.bm_add_box_uv_g(bm, (0.0, 0.96, -1.25), (1.85, 0.36, 9.20), 0, UV_IND_TIRE)
    # Lower steel flatbed cargo sides (Y = 1.15..1.92m)
    gc.bm_add_box_uv_g(
        bm, (0.0, 1.54, -1.28), (2.48, 0.78, 9.22), 0,
        uv_front=UV_IND_STEEL_BLUE, uv_back=UV_IND_STEEL_BLUE,
        uv_left=UV_IND_SILVER, uv_right=UV_IND_SILVER,
        uv_top=UV_IND_WAREHOUSE,
    )
    # Yellow-black chevron rear safety bumper strip (-Z = -5.90m)
    gc.bm_add_box_uv_g(bm, (0.0, 0.78, -5.88), (2.36, 0.24, 0.12), 1, UV_S2_CHEVRON)
    # Taut Dark-Teal/Slate Peaked Tarpaulin Cargo Cover ("mui bat", Y = 1.92..3.42m!)
    gc.bm_add_box_uv_g(bm, (0.0, 2.58, -1.28), (2.44, 1.32, 9.10), 0, UV_IND_TEAL)
    gc.bm_add_box_uv_g(bm, (0.0, 3.32, -1.28), (1.82, 0.20, 9.04), 0, UV_IND_TEAL, skip_bottom=True)

    # Side mirrors & rear tail lights for authentic highway truck detail
    for sx in (-1.30, 1.30):
        gc.bm_add_box_uv_g(bm, (sx, 2.25, 5.72), (0.12, 0.42, 0.16), 0, UV_IND_TIRE)
    for tx in (-0.98, 0.98):
        gc.bm_add_box_uv_g(bm, (tx, 1.05, -5.92), (0.34, 0.16, 0.04), 1, UV_S2_SW_RED)

    # 3. 6 Realistic 3D Rubber Wheels (Front Steer + Twin Tandem Rear Axles, r=0.52m, flush at Y=0.00m!)
    for wx in (-1.06, 1.06):
        for wz in (4.15, -2.55, -4.15):
            gc.bm_add_cyl_uv_g(bm, (wx, 0.52, wz), 0.52, 0.52, 0.36, axis_g="X", segs=8, mat_idx=0, uv_box=UV_IND_TIRE)

    return gc.export_world_glb(
        "Prop_VN_ParkedFlatbedTruck", bm, [m_ind, m_sign, m_roof],
        os.path.join(PROPS_DIR, "prop_vn_parked_flatbed_truck.glb"),
        orm_mat_map=ORM_MAP,
    )


# ===========================================================================
# RUNNER & CYCLES VISUAL QA CONTACT SHEETS (_staging/world_vn_qa/)
# ===========================================================================
def build_all_28_glbs():
    builders = [
        # 8 Landmarks
        build_01_hero_den_hung_gate,
        build_02_hero_tram_xang_hiep_phu,
        build_03_hero_tram_xang_binh_an,
        build_04_hero_gara_binh_an,
        build_05_hero_nha_may_ngk_saigon,
        build_06_hero_dai_ly_xe_tai_dongnam,
        build_07_hero_tong_kho_dai_an,
        build_08_hero_kcn_factory_blue_white,
        # 12 Buildings / Yards / Belt-3
        build_09_kit_vn_truck_showroom_lot,
        build_10_kit_vn_hydraulic_shop_yellow,
        build_11_kit_vn_crimson_metal_hall,
        build_12_kit_vn_excavator_yard_orange,
        build_13_kit_vn_excavator_yard_teal,
        build_14_kit_vn_warehouse_rusty_crane,
        build_15_kit_vn_corner_house_concrete,
        build_16_kit_vn_shophouse_1f_tin,
        build_17_kit_vn_house_2f_thai_roof,
        build_18_kit_vn_house_3f_shutter,
        build_19_kit_vn_kcn_warehouse_twin,
        build_20_kit_vn_belt3_cluster_urban,
        # 3 Foliage
        build_21_tree_vn_coconut_palm,
        build_22_tree_vn_banyan_dense,
        build_23_forest_vn_hill_grove,
        # 5 Props
        build_24_prop_vn_billboard_truss,
        build_25_prop_vn_tower_crane,
        build_26_prop_vn_gantry_lane_blue,
        build_27_prop_vn_bus_stop_shelter,
        build_28_prop_vn_parked_flatbed_truck,
    ]
    print("=== BUILDING ALL 28 PHOTOREALISTIC STAGE-2 GLBs (ADR-0008 Rev 5) ===")
    results = [fn() for fn in builders]
    gc.clear_scene_safely()
    tot_tris = sum(r["tris"] for r in results)
    tot_mb = sum(r["bytes"] for r in results) / (1024.0 * 1024.0)
    print(f"=== COMPLETE: {len(results)}/28 Stage-2 GLBs | Total Tris={tot_tris:,d} | GLB Disk={tot_mb:.2f} MB ===")
    return results


def render_qa_contact_sheets():
    """Re-import all 28 new Stage 2 GLBs & render 2 high-res Cycles QA sheets strictly to _staging/world_vn_qa/."""
    os.makedirs(QA_DIR, exist_ok=True)

    def setup_scene(sun_energy=3.3, res_x=1600, res_y=900):
        gc.clear_scene_safely()
        scene = bpy.context.scene
        scene.render.engine = "CYCLES"
        scene.cycles.device = "CPU"
        scene.cycles.samples = 24
        scene.cycles.use_denoising = True
        scene.render.resolution_x = res_x
        scene.render.resolution_y = res_y
        scene.render.resolution_percentage = 100
        scene.render.image_settings.file_format = "PNG"
        scene.view_settings.view_transform = "AgX"
        scene.view_settings.exposure = 0.0

        scene.world = bpy.data.worlds.new("QA_Km02_World")
        scene.world.use_nodes = True
        nt = scene.world.node_tree
        nt.nodes.clear()
        bg = nt.nodes.new("ShaderNodeBackground")
        bg.inputs["Color"].default_value = (0.48, 0.68, 0.92, 1.0)
        bg.inputs["Strength"].default_value = 0.85
        out = nt.nodes.new("ShaderNodeOutputWorld")
        nt.links.new(bg.outputs["Background"], out.inputs["Surface"])

        l_data = bpy.data.lights.new("Sun", type="SUN")
        l_data.energy = sun_energy
        l_obj = bpy.data.objects.new("Sun", l_data)
        bpy.context.collection.objects.link(l_obj)
        l_obj.rotation_euler = (math.radians(48), math.radians(14), math.radians(-30))

        bpy.ops.mesh.primitive_plane_add(size=520.0, location=(0.0, 0.0, -0.02))
        gnd = bpy.context.active_object
        gm = bpy.data.materials.new("QA_Ground")
        gm.use_nodes = True
        gm.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.28, 0.30, 0.29, 1.0)
        gm.node_tree.nodes["Principled BSDF"].inputs["Roughness"].default_value = 0.90
        gnd.data.materials.append(gm)

    def import_glb(rel_path: str, loc_b=(0.0, 0.0, 0.0), rot_z_deg: float = 0.0):
        full = os.path.join(gc.WORLD_VN_DIR, *rel_path.split("/"))
        before = set(bpy.data.objects)
        bpy.ops.import_scene.gltf(filepath=full)
        added = [o for o in bpy.data.objects if o not in before]
        for r in [o for o in added if o.parent is None]:
            r.rotation_mode = "XYZ"
            r.location = Vector(loc_b)
            r.rotation_euler.z += math.radians(rot_z_deg)

    def render_cam(cam_loc, target, fname: str, lens: float = 28.0):
        cd = bpy.data.cameras.new("QA_Cam")
        cd.lens = lens
        cd.clip_end = 900.0
        cam = bpy.data.objects.new("QA_Cam", cd)
        bpy.context.collection.objects.link(cam)
        cam.location = Vector(cam_loc)
        cam.rotation_euler = (Vector(target) - cam.location).to_track_quat("-Z", "Y").to_euler()
        bpy.context.scene.camera = cam
        out_p = os.path.join(QA_DIR, fname)
        bpy.context.scene.render.filepath = out_p
        bpy.ops.render.render(write_still=True)
        bpy.data.objects.remove(cam, do_unlink=True)
        print(f"[QA RENDER] Saved {out_p}")

    # Sheet 1: ALL 8 New Stage 2 Hero Landmarks cleanly framed with zero overlap!
    setup_scene(sun_energy=3.3)
    # Back row: Massive factories & dealership
    import_glb("landmarks/hero_nha_may_ngk_saigon.glb", (-52.0, 56.0, 0.0))
    import_glb("landmarks/hero_kcn_factory_blue_white.glb", (14.0, 56.0, 0.0))
    import_glb("landmarks/hero_dai_ly_xe_tai_dongnam.glb", (64.0, 54.0, 0.0))
    # Middle row: Petrol stations & live repair bay
    import_glb("landmarks/hero_tram_xang_hiep_phu.glb", (-48.0, 12.0, 0.0))
    import_glb("landmarks/hero_gara_binh_an.glb", (-6.0, 14.0, 0.0))
    import_glb("landmarks/hero_tram_xang_binh_an.glb", (36.0, 12.0, 0.0))
    # Front row: Ceremonial Den Hung Gate & Tong Kho Dai An Portal Gate cleanly offset!
    import_glb("landmarks/hero_den_hung_gate.glb", (-30.0, -28.0, 0.0))
    import_glb("landmarks/hero_tong_kho_dai_an.glb", (20.0, -28.0, 0.0))
    render_cam((4.0, -142.0, 42.0), (4.0, 16.0, 6.0), "km02_heroes_qa.png", lens=28.0)

    # Sheet 2: ALL 12 Buildings/Yards/Belt-3 + 3 Organic Foliage + 5 Highway Props cleanly separated!
    setup_scene(sun_energy=3.4)
    # Row 1 (Back Y=+58): Large industrial halls, Belt-3 urban cluster, Tower Crane
    import_glb("buildings/kit_vn_kcn_warehouse_twin.glb", (-58.0, 58.0, 0.0))
    import_glb("buildings/kit_vn_belt3_cluster_urban.glb", (-10.0, 58.0, 0.0))
    import_glb("buildings/kit_vn_warehouse_rusty_crane.glb", (34.0, 58.0, 0.0))
    import_glb("props/prop_vn_tower_crane.glb", (64.0, 62.0, 0.0))
    # Row 2 (Mid-Back Y=+22): All 3 Yards + Crimson Hall + Yellow Hydraulic Shop
    import_glb("buildings/kit_vn_truck_showroom_lot.glb", (-60.0, 22.0, 0.0))
    import_glb("buildings/kit_vn_excavator_yard_orange.glb", (-28.0, 22.0, 0.0))
    import_glb("buildings/kit_vn_excavator_yard_teal.glb", (4.0, 22.0, 0.0))
    import_glb("buildings/kit_vn_crimson_metal_hall.glb", (34.0, 22.0, 0.0))
    import_glb("buildings/kit_vn_hydraulic_shop_yellow.glb", (58.0, 22.0, 0.0))
    # Row 3 (Mid-Front Y=-16): All 4 Residential/Shophouse Kits + All 3 Organic Foliage
    import_glb("buildings/kit_vn_corner_house_concrete.glb", (-60.0, -16.0, 0.0))
    import_glb("buildings/kit_vn_shophouse_1f_tin.glb", (-44.0, -16.0, 0.0))
    import_glb("buildings/kit_vn_house_2f_thai_roof.glb", (-28.0, -16.0, 0.0))
    import_glb("buildings/kit_vn_house_3f_shutter.glb", (-14.0, -16.0, 0.0))
    import_glb("foliage/tree_vn_coconut_palm.glb", (0.0, -16.0, 0.0))
    import_glb("foliage/tree_vn_banyan_dense.glb", (14.0, -16.0, 0.0))
    import_glb("foliage/forest_vn_hill_grove.glb", (40.0, -14.0, 0.0))
    # Row 4 (Front Y=-46): Remaining 4 Highway Props with huge clear breathing room!
    import_glb("props/prop_vn_billboard_truss.glb", (-46.0, -48.0, 0.0))
    import_glb("props/prop_vn_gantry_lane_blue.glb", (-16.0, -48.0, 0.0))
    import_glb("props/prop_vn_bus_stop_shelter.glb", (6.0, -48.0, 0.0))
    import_glb("props/prop_vn_parked_flatbed_truck.glb", (28.0, -48.0, 0.0), rot_z_deg=-68.0)
    render_cam((2.0, -158.0, 52.0), (2.0, 10.0, 6.0), "km02_buildings_props_qa.png", lens=26.0)
    gc.clear_scene_safely()


def main():
    args = sys.argv[1:]
    if "--" in args:
        args = args[args.index("--") + 1:]
    if "--qa-only" in args:
        render_qa_contact_sheets()
        return
    build_all_28_glbs()
    if "--qa-renders" in args:
        render_qa_contact_sheets()


if __name__ == "__main__":
    main()
