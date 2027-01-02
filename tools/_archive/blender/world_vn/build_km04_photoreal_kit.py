#!/usr/bin/env python3
"""v0.2.1 Stage 4 (Km 3.20 - Km 4.20: West Approach -> Full 453m Cau Song Dong Nai -> East Bank TP. Bien Hoa)
Photorealistic, 100% Brand-Free & Political-Free 3D World Asset Kit Builder.

Authority: ADR-0008 Rev 5.2 (+27 Bespoke Street-View 3D GLBs -> 107 Total World VN GLBs).
Builds ALL 27 brand-new GLBs into assets/world_vn/{heroes,buildings,foliage,props}/ referencing
ONLY the precompiled Square PoT PBR textures in assets/world_vn/textures/ via external relative URIs.

STRICT STAGE 3+ NEUTRALITY:
  - ZERO political flags, party/state/military/religious emblems or slogans.
  - ZERO real-world copyrighted brands or real business names.

Run cleanly via headless Blender 5.3 CLI:
  "C:/Program Files/Blender Foundation/Blender 5.3/blender.exe" --background --python tools/blender/world_vn/build_km04_photoreal_kit.py
With Cycles QA contact sheets strictly into _staging/world_vn_qa/:
  "C:/Program Files/Blender Foundation/Blender 5.3/blender.exe" --background --python tools/blender/world_vn/build_km04_photoreal_kit.py -- --qa-renders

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

HEROES_DIR = os.path.join(gc.WORLD_VN_DIR, "heroes")
BUILDINGS_DIR = gc.BUILDINGS_DIR
FOLIAGE_DIR = gc.FOLIAGE_DIR
PROPS_DIR = gc.PROPS_DIR
QA_DIR = gc.QA_DIR

os.makedirs(HEROES_DIR, exist_ok=True)


# ===========================================================================
# EXACT UV MAP CONTRACT (Blender UV: v=1.0 TOP, v=0.0 BOTTOM)
# ===========================================================================

# --- A. NEW STAGE 4 PBR ATLASES (100% Brand-Free & Political-Free) ---
# 1. mat_km04_bridge_river (vn_km04_bridge_river_albedo.jpg)
UV_BR_CONC_FULL = (0.012, 0.512, 0.488, 0.988)     # Weathered bridge concrete w/ river waterline moss
UV_BR_CONC_CLEAN = (0.012, 0.615, 0.488, 0.988)    # Clean weathered bridge concrete (parapets/caps/rails)
UV_BR_SIDEWALK_2X1 = (0.508, 0.508, 0.992, 0.750)  # 2x1 circular fan-arch grey sidewalk tiles (1:1 aspect per 3m x 1.55m bay!)
UV_BR_SIDEWALK_2X2 = (0.508, 0.508, 0.992, 0.992)  # Full 2x2 circular fan-arch sidewalk sheet
UV_BR_TEAL_CORR = (0.012, 0.275, 0.488, 0.488)     # Turquoise vertical corrugated steel warehouse cladding
UV_BR_OCHRE_WALL = (0.012, 0.012, 0.488, 0.232)    # Ochre-yellow East-Bank compound stucco
UV_BR_OCHRE_COPED = (0.012, 0.012, 0.488, 0.266)   # Ochre stucco + concrete top coping bar
UV_BR_BARGE_HULL = (0.512, 0.262, 0.988, 0.488)    # Dark riveted weathered marine steel barge hull
UV_BR_ORANGE_STEEL = (0.512, 0.012, 0.988, 0.238)  # Safety-orange flanged steel crane girder plate
UV_BR_ORANGE_CLEAN = (0.615, 0.025, 0.980, 0.220)  # Smooth safety-orange painted crane steel

# 2. mat_km04_signs_props (vn_km04_signs_props_albedo.jpg)
UV_S4_DAU_NHOT = (0.004, 0.863, 0.496, 0.996)      # Row 0A: DAU NHOT DAI PHAT
UV_S4_VA_VO = (0.504, 0.863, 0.996, 0.996)         # Row 0B: VA VO O TO BEN SONG
UV_S4_COM_TRUA = (0.004, 0.723, 0.496, 0.855)      # Row 1A: QUAN COM TRUA TAI XE
UV_S4_CA_PHE = (0.504, 0.723, 0.996, 0.855)        # Row 1B: CA PHE SAN VUON
UV_S4_CANG_TAY = (0.004, 0.582, 0.496, 0.715)      # Row 2A: CANG CONTAINER BO TAY
UV_S4_CANG_DONG = (0.504, 0.582, 0.996, 0.715)     # Row 2B: CANG HANG HOA BO DONG
UV_S4_GANTRY_GREEN = (0.004, 0.410, 0.559, 0.574)  # Row 3A: QL.1A CAU DONG NAI 453m
UV_S4_GANTRY_BLUE = (0.566, 0.410, 0.996, 0.574)   # Row 3B: TP. BIEN HOA / NGA TU VUNG TAU 1.0 KM
UV_S4_BB_BIENHOA = (0.004, 0.191, 0.496, 0.402)    # Row 4A: CHAO MUNG DEN TP. BIEN HOA
UV_S4_BB_SAFETY = (0.504, 0.191, 0.996, 0.402)     # Row 4B: LAI XE AN TOAN
UV_S4_BRIDGE_CURB = (0.002, 0.015, 0.498, 0.184)   # Row 5A: Alternating Red-White Bridge Curb
UV_S4_BUOY_STRIPES = (0.504, 0.004, 0.746, 0.184)  # Row 5B: Red-White River Buoy Vertical Stripes
UV_S4_EXP_JOINT = (0.754, 0.004, 0.996, 0.184)     # Row 5C: Steel Finger-Plate Expansion Joint

# Solid non-text color swatches inside vn_km04_signs_props_albedo.jpg
UV_S4_SW_GREEN = (0.014, 0.870, 0.044, 0.900)
UV_S4_SW_YELLOW = (0.514, 0.870, 0.544, 0.900)
UV_S4_SW_RED = (0.014, 0.730, 0.044, 0.760)
UV_S4_SW_TEAL = (0.514, 0.730, 0.544, 0.760)
UV_S4_SW_NAVY = (0.014, 0.680, 0.044, 0.708)
UV_S4_SW_ORANGE = (0.014, 0.586, 0.060, 0.606)
UV_S4_SW_WHITE = (0.520, 0.600, 0.548, 0.625)
UV_S4_SW_CURB_W = (0.070, 0.060, 0.115, 0.160)
UV_S4_SW_CURB_R = (0.010, 0.060, 0.055, 0.160)
UV_S4_SW_DARK_STEEL = (0.760, 0.080, 0.780, 0.110)

# --- B. REUSED PROVEN STAGE 1..3 SHARED ATLASES (0 EXTRA VRAM!) ---
# vn_km03_port_logistics_*
UV_P3_CONT_NAVY = (0.008, 0.886, 0.492, 0.992)
UV_P3_CONT_RUST = (0.008, 0.763, 0.492, 0.870)
UV_P3_WH_WHITE = (0.508, 0.762, 0.656, 0.986)
UV_P3_WH_GREY = (0.674, 0.762, 0.746, 0.986)
UV_P3_WH_SHUTTER = (0.760, 0.756, 0.954, 0.928)
UV_P3_VILLA_TILE = (0.008, 0.258, 0.492, 0.492)
UV_P3_VILLA_STUCCO = (0.232, 0.078, 0.278, 0.236)
UV_P3_HIGHRISE = (0.506, 0.008, 0.744, 0.494)
UV_P3_HR_CONC = (0.614, 0.260, 0.634, 0.360)
UV_P3_ALU_AMBER = (0.758, 0.382, 0.990, 0.492)
UV_P3_ALU_TEAL = (0.758, 0.258, 0.990, 0.368)
UV_P3_ALU_WHITE = (0.758, 0.132, 0.990, 0.242)

# vn_km03_tanvan_urban_*
UV_TV_TH_CREAM = (0.212, 0.918, 0.260, 0.982)
UV_TV_SH_SAGE = (0.510, 0.666, 0.590, 0.896)
UV_TV_SH_SHUTTER = (0.558, 0.510, 0.944, 0.622)
UV_TV_BLUE_TIN = (0.008, 0.364, 0.492, 0.490)
UV_TV_TARP_AWN = (0.012, 0.272, 0.486, 0.328)
UV_TV_TIRES_RIMS = (0.012, 0.172, 0.486, 0.262)
UV_TV_EATERY_BOT = (0.008, 0.010, 0.492, 0.152)
UV_TV_AGGREGATE = (0.506, 0.092, 0.990, 0.160)

# vn_km02_industrial_*
UV_IND_TIRE = (0.510, 0.208, 0.742, 0.292)
UV_IND_MESH = (0.758, 0.208, 0.990, 0.292)
UV_IND_EMERALD = (0.512, 0.860, 0.988, 0.896)
UV_IND_BLUE = (0.512, 0.666, 0.988, 0.704)
UV_IND_GLASS_TOP = (0.510, 0.716, 0.742, 0.846)
UV_IND_GLASS_BOT = (0.510, 0.522, 0.742, 0.652)

# vn_facades_com_* & vn_facades_res_*
UV_FCOM_OFFICE_STRIP = (0.512, 0.512, 0.988, 0.988)
UV_FCOM_OFFICE_2F = (0.512, 0.512, 0.988, 0.750)
UV_FCOM_SHOP_BAY = (0.012, 0.012, 0.488, 0.488)
UV_FRES_GREEN_WIN = (0.512, 0.012, 0.988, 0.488)
UV_FRES_BALC_CREAM = (0.512, 0.512, 0.988, 0.988)

# vn_materials_roof_*
UV_MAT_PLASTER = (0.010, 0.510, 0.490, 0.990)
UV_MAT_CLAY_TILE = (0.510, 0.510, 0.990, 0.990)
UV_MAT_GREEN_CORR = (0.010, 0.010, 0.240, 0.490)
UV_MAT_ZINC_CORR = (0.260, 0.010, 0.490, 0.490)
UV_MAT_CONCRETE = (0.510, 0.260, 0.990, 0.490)
UV_MAT_BLUE_CORR = (0.510, 0.010, 0.990, 0.240)

# vn_foliage_*
UV_FOL_LEAF_A = (0.010, 0.510, 0.490, 0.990)
UV_FOL_LEAF_B = (0.510, 0.010, 0.990, 0.490)
UV_BARK_SHADE = (0.010, 0.010, 0.490, 0.990)


# ===========================================================================
# SHARED PBR MATERIAL FACTORIES
# ===========================================================================
ORM_MAP = {
    "mat_km04_bridge_river": "vn_km04_bridge_river_orm.png",
    "mat_km03_port_logistics": "vn_km03_port_logistics_orm.png",
    "mat_km03_tanvan_urban": "vn_km03_tanvan_urban_orm.png",
    "mat_km02_industrial": "vn_km02_industrial_orm.png",
    "mat_facades_com": "vn_facades_com_orm.png",
    "mat_facades_res": "vn_facades_res_orm.png",
    "mat_materials_roof": "vn_materials_roof_orm.png",
}


def make_mat_bridge_river():
    return gc.make_pbr_mat(
        "mat_km04_bridge_river",
        albedo_file="vn_km04_bridge_river_albedo.jpg",
        normal_file="vn_km04_bridge_river_normal.png",
        orm_file="vn_km04_bridge_river_orm.png",
        emission_strength=0.0,
        normal_strength=0.92,
        double_sided=False,
    )


def make_mat_signs_km04(emissive: bool = True, roughness: float = 0.38, metallic: float = 0.16, emission_strength: float = 0.28):
    return gc.make_pbr_mat(
        "mat_km04_signs_props",
        albedo_file="vn_km04_signs_props_albedo.jpg",
        emissive_file="vn_km04_signs_props_emissive.png" if (emissive and emission_strength > 0.0) else None,
        emission_strength=emission_strength if emissive else 0.0,
        metallic=metallic,
        roughness=roughness,
        double_sided=False,
    )


def make_mat_port(emission_strength: float = 0.16):
    return gc.make_pbr_mat(
        "mat_km03_port_logistics",
        albedo_file="vn_km03_port_logistics_albedo.jpg",
        normal_file="vn_km03_port_logistics_normal.png",
        orm_file="vn_km03_port_logistics_orm.png",
        emissive_file="vn_km03_port_logistics_emissive.png" if emission_strength > 0.0 else None,
        emission_strength=emission_strength,
        normal_strength=0.90,
        double_sided=False,
    )


def make_mat_tanvan(emission_strength: float = 0.0):
    return gc.make_pbr_mat(
        "mat_km03_tanvan_urban",
        albedo_file="vn_km03_tanvan_urban_albedo.jpg",
        normal_file="vn_km03_tanvan_urban_normal.png",
        orm_file="vn_km03_tanvan_urban_orm.png",
        emissive_file="vn_km03_tanvan_urban_emissive.png" if emission_strength > 0.0 else None,
        emission_strength=emission_strength,
        normal_strength=0.88,
        double_sided=False,
    )


def make_mat_industrial():
    return gc.make_pbr_mat(
        "mat_km02_industrial",
        albedo_file="vn_km02_industrial_albedo.jpg",
        normal_file="vn_km02_industrial_normal.png",
        orm_file="vn_km02_industrial_orm.png",
        emission_strength=0.0,
        normal_strength=0.88,
        double_sided=False,
    )


def make_mat_facades_com(emission_strength: float = 0.12):
    return gc.make_pbr_mat(
        "mat_facades_com",
        albedo_file="vn_facades_com_albedo.jpg",
        normal_file="vn_facades_com_normal.png",
        orm_file="vn_facades_com_orm.png",
        emissive_file="vn_facades_com_emissive.png" if emission_strength > 0.0 else None,
        emission_strength=emission_strength,
        normal_strength=0.86,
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
        normal_strength=0.86,
        double_sided=False,
    )


def make_mat_materials_roof():
    return gc.make_pbr_mat(
        "mat_materials_roof",
        albedo_file="vn_materials_roof_albedo.jpg",
        normal_file="vn_materials_roof_normal.png",
        orm_file="vn_materials_roof_orm.png",
        emission_strength=0.0,
        normal_strength=0.90,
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
# COMPACT 3D ARCHITECTURAL, BRIDGE, CRANE, MARINE & ORGANIC HELPERS
# ===========================================================================
def add_tri_g(bm, p0, p1, p2, uv0, uv1, uv2, mat_idx=0):
    verts = [bm.verts.new(gc.g2b(*p)) for p in (p0, p1, p2)]
    f = bm.faces.new(verts)
    f.material_index = mat_idx
    uv_layer = bm.loops.layers.uv.verify()
    for lp, uv in zip(f.loops, (uv0, uv1, uv2)):
        lp[uv_layer].uv = uv
    return f


def add_lite_strut(bm, p0_g, p1_g, thickness, mat_idx, uv_box):
    """Ultra-light 3-sided triangular truss strut without hidden end caps (6 tris!)."""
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


def add_loft_quad_prism(bm, bot_xz, y0, top_xz, y1, uv_side, uv_cap, mat_idx=0, cap_top=True, cap_bottom=False):
    """Connect two matching CCW XZ rings at y0 and y1 into a clean tapered solid (pier, wingwall, haunch)."""
    n = len(bot_xz)
    assert len(top_xz) == n
    for i in range(n):
        j = (i + 1) % n
        bx0, bz0 = bot_xz[i]
        bx1, bz1 = bot_xz[j]
        tx0, tz0 = top_xz[i]
        tx1, tz1 = top_xz[j]
        gc.bm_add_quad_g(bm, (bx0, y0, bz0), (bx1, y0, bz1), (tx1, y1, tz1), (tx0, y1, tz0), uv_side, mat_idx)
    uv_layer = bm.loops.layers.uv.verify()
    u0, v0, u1, v1 = uv_cap
    if cap_top:
        tv = [bm.verts.new(gc.g2b(x, y1, z)) for (x, z) in top_xz]
        ft = bm.faces.new(tv)
        ft.material_index = mat_idx
        for lp in ft.loops:
            lp[uv_layer].uv = (0.5 * (u0 + u1), 0.5 * (v0 + v1))
    if cap_bottom:
        bv = [bm.verts.new(gc.g2b(x, y0, z)) for (x, z) in reversed(bot_xz)]
        fb = bm.faces.new(bv)
        fb.material_index = mat_idx
        for lp in fb.loops:
            lp[uv_layer].uv = (0.5 * (u0 + u1), 0.5 * (v0 + v1))


def add_solid_sloped_slab_z(
    bm, x0, x1, y_front, z_front, y_back, z_back, thick, mat_top, uv_top, mat_trim, uv_trim
):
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


def add_pitched_gable_roof(
    bm, cx, cz, width, depth, y_eave, ridge_h, ov_x, ov_z,
    mat_roof, uv_roof, mat_wall, uv_wall, thick=0.14
):
    hx, hz = width * 0.5, depth * 0.5
    u0, v0, u1, v1 = uv_wall
    um = 0.5 * (u0 + u1)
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
    xr, xl = cx + hx, cx - hx
    add_tri_g(bm, (xr, y_eave - 0.04, cz + hz), (xr, y_eave - 0.04, cz - hz),
              (xr, y_eave + ridge_h - 0.04, cz), (u0, v0), (u1, v0), (um, v1), mat_wall)
    add_tri_g(bm, (xl, y_eave - 0.04, cz - hz), (xl, y_eave - 0.04, cz + hz),
              (xl, y_eave + ridge_h - 0.04, cz), (u0, v0), (u1, v0), (um, v1), mat_wall)


def add_hip_roof(bm, cx, cz, width, depth, y_eave, ridge_h, ov, mat_roof, uv_roof, mat_trim, uv_trim):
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


def add_sign_panel(bm, cx, cy, cz, width, height, depth, mat_sign, uv_sign, uv_edge, axis="Z", double_faced=False):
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


# ===========================================================================
# A. 10 STAGE-4 HEROES (assets/world_vn/heroes/)
# ===========================================================================

def build_01_hero_dong_nai_bridge_pier():
    """1. hero_dong_nai_bridge_pier.glb (<=420 tris; W=25.0m X, H=13.5m Y=0..13.5m, D=4.2m Z).
    Heavy twin-column chamfered tapered concrete bridge pier + wide hammerhead cap beam + pile-cap footing.
    """
    gc.clear_scene_safely()
    m_br = make_mat_bridge_river()  # 0 (weathered bridge concrete TL)
    m_ind = make_mat_industrial()   # 1 (neoprene bearing pads)
    bm = bmesh.new()

    # 1. Heavy Beveled River Pile-Cap Footing Plinth (W=21.6m, H=1.70m, D=4.20m, Y=0.0..1.70m)
    foot_bot = [(-10.8, 1.55), (-9.9, 2.10), (9.9, 2.10), (10.8, 1.55),
                (10.8, -1.55), (9.9, -2.10), (-9.9, -2.10), (-10.8, -1.55)]
    foot_top = [(-10.4, 1.45), (-9.6, 1.98), (9.6, 1.98), (10.4, 1.45),
                (10.4, -1.45), (9.6, -1.98), (-9.6, -1.98), (-10.4, -1.45)]
    add_loft_quad_prism(bm, foot_bot, 0.0, foot_top, 1.70, UV_BR_CONC_FULL, UV_BR_CONC_CLEAN, 0, cap_top=True)

    # 2. Twin Chamfered Tapered River Columns w/ Hydrodynamic Cutwaters along Z (X = +-5.80m, Y=1.70..10.60m)
    for sx in (-5.80, 5.80):
        bot_c = [
            (sx - 1.55, 1.25), (sx - 0.85, 1.85), (sx + 0.85, 1.85), (sx + 1.55, 1.25),
            (sx + 1.55, -1.25), (sx + 0.85, -1.85), (sx - 0.85, -1.85), (sx - 1.55, -1.25),
        ]
        top_c = [
            (sx - 1.28, 1.05), (sx - 0.68, 1.52), (sx + 0.68, 1.52), (sx + 1.28, 1.05),
            (sx + 1.28, -1.05), (sx + 0.68, -1.52), (sx - 0.68, -1.52), (sx - 1.28, -1.05),
        ]
        add_loft_quad_prism(bm, bot_c, 1.70, top_c, 10.60, UV_BR_CONC_FULL, UV_BR_CONC_CLEAN, 0, cap_top=False)

    # Mid-height transverse reinforced concrete tie-strut connecting twin piers (Y=5.20..6.40m)
    gc.bm_add_box_uv_g(bm, (0.0, 5.80, 0.0), (9.20, 1.20, 1.65), 0, UV_BR_CONC_CLEAN)

    # 3. Sculpted Wide Hammerhead Cap Beam (Y=10.60..13.15m; haunched flare from +-7.2m to +-12.50m = W=25.0m!)
    haunch_bot = [(-7.40, 1.48), (7.40, 1.48), (7.40, -1.48), (-7.40, -1.48)]
    haunch_top = [(-12.50, 1.58), (12.50, 1.58), (12.50, -1.58), (-12.50, -1.58)]
    add_loft_quad_prism(bm, haunch_bot, 10.60, haunch_top, 12.15, UV_BR_CONC_CLEAN, UV_BR_CONC_CLEAN, 0, cap_top=False, cap_bottom=True)
    # Full-width top cap beam flange (W=25.00m, H=1.00m, D=3.16m, Y=12.15..13.15m)
    gc.bm_add_box_uv_g(bm, (0.0, 12.65, 0.0), (25.00, 1.00, 3.16), 0, UV_BR_CONC_CLEAN, skip_bottom=True)

    # 4. 8 Elastomeric Girder Bearing Pedestals along top cap deck (Y=13.15..13.50m -> exact H=13.50m!)
    for bx in (-10.4, -7.4, -4.4, -1.4, 1.4, 4.4, 7.4, 10.4):
        gc.bm_add_box_uv_g(bm, (bx, 13.325, 0.0), (0.85, 0.35, 1.30), 1, UV_IND_TIRE, skip_bottom=True)

    return gc.export_world_glb(
        "Hero_DongNai_BridgePier", bm, [m_br, m_ind],
        os.path.join(HEROES_DIR, "hero_dong_nai_bridge_pier.glb"),
        orm_mat_map=ORM_MAP,
    )


def build_02_hero_bridge_dongnai_parapet_span():
    """2. hero_bridge_dongnai_parapet_span.glb (<=380 tris; 30.0m Z [-15..+15], +X [0.0..+2.15], Y [0.0..1.18m]).
    Authentic Cau Song Dong Nai edge module: red-white curb, fan-arch tiled sidewalk, concrete plinth,
    square precast posts every 3.0m & 2 octagonal horizontal concrete bridge rails!
    """
    gc.clear_scene_safely()
    m_br = make_mat_bridge_river()       # 0 (precast concrete + circular fan-arch sidewalk tiles)
    m_sign = make_mat_signs_km04(False)  # 1 (Row 5A red-white alternating painted bridge curb)
    bm = bmesh.new()

    # 1. Alternating Red-White Painted Bridge Curb (X=0.0..0.30m, Y=0.0..0.22m, Z=-15.0..+15.0m)
    # 6 clean 5.0m segments so each painted red/white stripe is ~0.625m (exact Street View cadence!)
    for bi in range(6):
        zc = -12.50 + bi * 5.0
        gc.bm_add_box_uv_g(
            bm, (0.15, 0.11, zc), (0.30, 0.22, 5.00), 1,
            uv_front=UV_S4_SW_CURB_W, uv_back=UV_S4_SW_CURB_W,
            uv_left=UV_S4_BRIDGE_CURB, uv_right=UV_S4_BRIDGE_CURB,
            uv_top=UV_S4_BRIDGE_CURB, skip_bottom=True,
        )

    # 2. Circular Fan-Arch Grey-Tile Pedestrian Sidewalk (X=0.30..1.85m, Y=0.20m, 10 bays of 3.0m -> 1:1 undistorted!)
    for bi in range(10):
        z0 = -15.0 + bi * 3.0
        z1 = z0 + 3.0
        # Top walkable tiled surface (+Y upward normal: CCW from above is (x0,z1),(x1,z1),(x1,z0),(x0,z0))
        # Map U along Z (2 medallions across 3.0m) and V along X (1 medallion across 1.55m)
        verts = [bm.verts.new(gc.g2b(*p)) for p in (
            (0.30, 0.20, z1), (1.85, 0.20, z1), (1.85, 0.20, z0), (0.30, 0.20, z0)
        )]
        f = bm.faces.new(verts)
        f.material_index = 0
        uv_layer = bm.loops.layers.uv.verify()
        u0, v0, u1, v1 = UV_BR_SIDEWALK_2X1
        for lp, uv in zip(f.loops, ((u0, v0), (u0, v1), (u1, v1), (u1, v0))):
            lp[uv_layer].uv = uv

    # Solid underside / outer deck fascia apron sealing sidewalk & parapet down cleanly to Y=0.0m (X=0.30..2.15m)
    gc.bm_add_box_uv_g(bm, (1.225, 0.10, 0.0), (1.85, 0.20, 30.00), 0, UV_BR_CONC_CLEAN, skip_top=True)

    # 3. Continuous Precast Concrete Parapet Plinth Curb (X=1.85..2.14m, Y=0.20..0.44m, Z=-15..+15m)
    gc.bm_add_box_uv_g(bm, (1.995, 0.32, 0.0), (0.29, 0.24, 30.00), 0, UV_BR_CONC_CLEAN, skip_bottom=True)

    # 4. 10 Square Precast Concrete Parapet Posts every 3.0m (centered at -13.5..+13.5m -> seamless 30m tiling!)
    for bi in range(10):
        pz = -13.50 + bi * 3.0
        gc.bm_add_box_uv_g(bm, (1.99, 0.81, pz), (0.26, 0.74, 0.26), 0, UV_BR_CONC_CLEAN, skip_bottom=True)

    # 5. Two Continuous Horizontal Octagonal Concrete Bridge Rails (Y=0.72m & Y=1.12m, top=1.18m exact!)
    for ry, rad in ((0.72, 0.068), (1.115, 0.065)):
        gc.bm_add_cyl_uv_g(
            bm, (1.99, ry, 0.0), rad, rad, 30.00, axis_g="Z", segs=6,
            mat_idx=0, uv_box=UV_BR_CONC_CLEAN, cap_ends=False,
        )

    return gc.export_world_glb(
        "Hero_Bridge_DongNai_ParapetSpan", bm, [m_br, m_sign],
        os.path.join(HEROES_DIR, "hero_bridge_dongnai_parapet_span.glb"),
        orm_mat_map=ORM_MAP,
    )


def build_03_hero_bridge_abutment_wing():
    """3. hero_bridge_abutment_wing.glb (<=320 tris; W=14.0m, H=9.0m, D=8.0m).
    Concrete bridge abutment wall + splayed embankment wingwalls + top coping.
    """
    gc.clear_scene_safely()
    m_br = make_mat_bridge_river()  # 0
    bm = bmesh.new()

    # 1. Reinforced Concrete Footing Base Slab (W=14.0m, H=0.80m, D=8.0m, Y=0.0..0.80m)
    gc.bm_add_box_uv_g(bm, (0.0, 0.40, 0.0), (14.00, 0.80, 8.00), 0, UV_BR_CONC_FULL, skip_bottom=True)

    # 2. Main Concrete Abutment Breast Wall + Bridge Girder Seat Ledge (Z=+0.6..+3.7m, Y=0.80..8.65m)
    gc.bm_add_box_uv_g(bm, (0.0, 4.725, 2.15), (13.40, 7.85, 3.10), 0, UV_BR_CONC_FULL, skip_bottom=True)
    # Recessed upper backwall & bearing seat shelf at Y=7.10..8.65m
    gc.bm_add_box_uv_g(bm, (0.0, 7.875, 1.15), (13.60, 1.55, 1.10), 0, UV_BR_CONC_CLEAN, skip_bottom=True)
    # Top overhanging concrete coping cornice (W=14.0m, Y=8.65..9.00m -> exact H=9.00m!)
    gc.bm_add_box_uv_g(bm, (0.0, 8.825, 1.85), (14.00, 0.35, 3.70), 0, UV_BR_CONC_CLEAN)

    # 3. Twin Splayed Concrete Wingwalls stepping down gracefully into earth embankment (Z=-4.0..+0.7m)
    for sx in (-1.0, 1.0):
        # Upper section near breast wall (Z=-1.6..+0.7m, H=7.8m)
        gc.bm_add_box_uv_g(bm, (sx * 6.35, 4.45, -0.45), (0.95, 7.30, 2.30), 0, UV_BR_CONC_FULL, skip_bottom=True)
        # Sloped outer wingwall face tapering from Y=8.1m (Z=-1.6) down to Y=4.8m (Z=-4.0)
        x_in = sx * 5.95
        x_out = sx * 6.85
        x0, x1 = min(x_in, x_out), max(x_in, x_out)
        # Rear sloping trapezoid wing prism
        fl, fr = (x0, 0.80, -1.60), (x1, 0.80, -1.60)
        bl, br = (x0, 0.80, -4.00), (x1, 0.80, -4.00)
        tfl, tfr = (x0, 8.10, -1.60), (x1, 8.10, -1.60)
        tbl, tbr = (x0, 4.90, -4.00), (x1, 4.90, -4.00)
        gc.bm_add_quad_g(bm, bl, fl, tfl, tbl, UV_BR_CONC_FULL, 0)
        gc.bm_add_quad_g(bm, fr, br, tbr, tfr, UV_BR_CONC_FULL, 0)
        gc.bm_add_quad_g(bm, br, bl, tbl, tbr, UV_BR_CONC_FULL, 0)
        gc.bm_add_quad_g(bm, tfl, tfr, tbr, tbl, UV_BR_CONC_CLEAN, 0)
        # Concrete coping cap slab on upper wing
        gc.bm_add_box_uv_g(bm, (sx * 6.35, 8.24, -0.45), (1.15, 0.28, 2.40), 0, UV_BR_CONC_CLEAN)

    # Interior concrete counterfort backfill block so abutment looks solid from oblique angles
    gc.bm_add_box_uv_g(bm, (0.0, 3.80, -1.55), (11.75, 6.00, 4.40), 0, UV_BR_CONC_CLEAN, skip_bottom=True)

    return gc.export_world_glb(
        "Hero_Bridge_AbutmentWing", bm, [m_br],
        os.path.join(HEROES_DIR, "hero_bridge_abutment_wing.glb"),
        orm_mat_map=ORM_MAP,
    )


def build_04_hero_bridge_entry_gantry():
    """4. hero_bridge_entry_gantry.glb (<=480 tris; full-span 26m portal gantry, legs strictly |X|>12.6m, clear Y>=6.8m).
    Carries front-facing +Z boards mapped to vn_km04_signs_props Row 3A 'QL.1A CAU DONG NAI 453m' &
    Row 3B 'TP. BIEN HOA / NGA TU VUNG TAU 1.0 KM'!
    """
    gc.clear_scene_safely()
    m_sign = make_mat_signs_km04(True)  # 0 (Row 3A & Row 3B QCVN bridge gantry boards)
    m_roof = make_mat_materials_roof()  # 1 (galvanized highway steel truss & concrete footings)
    m_led = make_mat_lamp_emissive()    # 2 (overhead sign floodlights)
    bm = bmesh.new()

    # 1. Twin Outer Steel Truss Portal Legs strictly outside |X| > 12.60m!
    # Footings centered at X = +-12.98m, W = 0.68m -> inner face strictly at |X| = 12.64m > 12.60m!
    for side in (-1.0, 1.0):
        lx = side * 12.98
        gc.bm_add_box_uv_g(bm, (lx, 0.35, 0.0), (0.68, 0.70, 1.70), 1, UV_MAT_CONCRETE, skip_bottom=True)
        for lz in (-0.56, 0.56):
            gc.bm_add_box_uv_g(bm, (lx, 4.88, lz), (0.26, 8.36, 0.26), 1, UV_MAT_ZINC_CORR, skip_bottom=True)
        for bi in range(4):
            y0 = 0.85 + bi * 2.00
            y1 = y0 + 2.00
            add_lite_strut(bm, (lx, y0, -0.56), (lx, y1, 0.56), 0.11, 1, UV_MAT_ZINC_CORR)
        gc.bm_add_box_uv_g(bm, (lx, 9.14, 0.0), (0.60, 0.16, 1.52), 1, UV_MAT_ZINC_CORR)

    # 2. Overhead Galvanized Box-Truss Spanning Full Highway (bottom strictly Y >= 6.88m >= 6.80m!)
    span_w = 26.20
    for cy in (7.02, 8.76):
        for cz in (-0.54, 0.54):
            gc.bm_add_box_uv_g(bm, (0.0, cy, cz), (span_w, 0.18, 0.18), 1, UV_MAT_ZINC_CORR)
    # 6 clean wide truss lacing bays across full span (18 lite struts = 108 tris!)
    for bi in range(6):
        x0 = -12.30 + bi * 4.10
        x1 = x0 + 4.10
        add_lite_strut(bm, (x0, 7.02, 0.54), (x1, 8.76, 0.54), 0.11, 1, UV_MAT_ZINC_CORR)
        add_lite_strut(bm, (x0, 8.76, -0.54), (x1, 7.02, -0.54), 0.11, 1, UV_MAT_ZINC_CORR)
        add_lite_strut(bm, (x0, 7.02, -0.54), (x0, 8.76, -0.54), 0.10, 1, UV_MAT_ZINC_CORR)
    # Maintenance catwalk deck strictly at Y = 6.90..6.98m (>= 6.80m!)
    gc.bm_add_box_uv_g(bm, (0.0, 6.94, 0.0), (25.10, 0.08, 1.06), 1, UV_MAT_ZINC_CORR)

    # 3. Crisp Front-Facing (+Z) QCVN Bridge Directional Boards (bottom strictly Y = 6.86m >= 6.80m!)
    # Row 3A Green "QL.1A CAU DONG NAI 453m": W=12.4m, H=2.32m, Y=6.86..9.18m
    add_sign_panel(bm, -3.70, 8.02, 0.72, 12.40, 2.32, 0.14, 0, UV_S4_GANTRY_GREEN, UV_S4_SW_WHITE, "Z", False)
    # Row 3B Blue "TP. BIEN HOA / NGA TU VUNG TAU 1.0 KM": W=8.6m, H=2.32m, Y=6.86..9.18m
    add_sign_panel(bm, 7.20, 8.02, 0.72, 8.60, 2.32, 0.14, 0, UV_S4_GANTRY_BLUE, UV_S4_SW_WHITE, "Z", False)

    # 4 Overhead Floodlight Bracket Arms & Emissive Lamps
    for lx in (-7.5, -1.5, 4.5, 9.5):
        gc.bm_add_box_uv_g(bm, (lx, 9.30, 0.44), (0.08, 0.08, 1.06), 1, UV_MAT_ZINC_CORR)
        gc.bm_add_box_uv_g(bm, (lx, 9.28, 0.96), (0.40, 0.14, 0.22), 2, (0.0, 0.0, 1.0, 1.0))

    return gc.export_world_glb(
        "Hero_Bridge_EntryGantry", bm, [m_sign, m_roof, m_led],
        os.path.join(HEROES_DIR, "hero_bridge_entry_gantry.glb"),
        orm_mat_map=ORM_MAP,
    )


def build_05_hero_westbank_twin_towers():
    """5. hero_westbank_twin_towers.glb (<=680 tris; W=42m, H=62m, D=18m).
    Iconic West-Bank twin 22-story modern white-grey residential towers w/ recessed balconies,
    warm night emissive windows via vn_km03_port_logistics_* & twin roof crowns — ZERO brand signs!
    """
    gc.clear_scene_safely()
    m_port = make_mat_port(0.20)        # 0 (modern grey-white highrise + warm night emissive windows)
    m_ind = make_mat_industrial()       # 1 (podium commercial glass)
    m_roof = make_mat_materials_roof()  # 2 (concrete podium trim)
    bm = bmesh.new()

    # 1. Shared 3-Story Modern Commercial Podium Base (W=42.0m, H=9.0m, D=18.0m, Y=0.0..9.0m)
    gc.bm_add_box_uv_g(bm, (0.0, 4.50, 0.0), (42.0, 9.00, 18.0), 0, UV_P3_HR_CONC, skip_bottom=True)
    # Recessed ground-level dark commercial glazing along +Z and -Z podium fronts
    gc.bm_add_box_uv_g(bm, (0.0, 4.20, 9.06), (38.8, 6.80, 0.14), 1, UV_IND_GLASS_TOP)
    gc.bm_add_box_uv_g(bm, (0.0, 4.20, -9.06), (38.8, 6.80, 0.14), 1, UV_IND_GLASS_TOP)
    gc.bm_add_box_uv_g(bm, (0.0, 9.20, 0.0), (42.4, 0.42, 18.4), 2, UV_MAT_CONCRETE)

    # 2. Twin 22-Story Residential Tower Shafts (X=-11.6m & X=+11.6m, Y=9.4..58.2m -> 4 stacked 4-floor UV tiers!)
    for tx in (-11.60, 11.60):
        # Central vertical recessed elevator spine along front/back for sculpted shadow depth
        gc.bm_add_box_uv_g(bm, (tx, 33.80, 0.0), (4.20, 48.80, 16.0), 0, UV_P3_HR_CONC, skip_bottom=True)
        for tier in range(4):
            y0 = 9.40 + tier * 12.20
            yc = y0 + 6.10
            # Left & right residential balcony wings flanking central shaft (real recessed balcony strips!)
            for wx_off in (-4.80, 4.80):
                gc.bm_add_box_uv_g(
                    bm, (tx + wx_off, yc, 0.0), (6.40, 12.20, 15.20), 0,
                    uv_front=UV_P3_HIGHRISE, uv_back=UV_P3_HIGHRISE,
                    uv_left=UV_P3_HIGHRISE if wx_off < 0 else UV_P3_HR_CONC,
                    uv_right=UV_P3_HIGHRISE if wx_off > 0 else UV_P3_HR_CONC,
                    uv_top=UV_P3_HR_CONC, skip_bottom=True, skip_top=(tier < 3),
                )
            # Projecting horizontal white-grey architectural cornice bands every 4 floors
            gc.bm_add_box_uv_g(bm, (tx, y0 + 12.10, 0.0), (16.40, 0.34, 15.90), 0, UV_P3_ALU_WHITE)

        # 3. Sculpted Mechanical Rooftop Penthouse & Modern Architectural Sky-Crown Frame (Y=58.2..62.0m!)
        gc.bm_add_box_uv_g(bm, (tx, 59.90, 0.0), (9.80, 3.40, 9.60), 0, UV_P3_HR_CONC, skip_bottom=True)
        gc.bm_add_box_uv_g(bm, (tx, 61.78, 0.0), (16.20, 0.44, 14.60), 0, UV_P3_ALU_WHITE)
        for cx in (-7.65, 7.65):
            for cz in (-6.85, 6.85):
                gc.bm_add_box_uv_g(bm, (tx + cx, 59.90, cz), (0.68, 3.40, 0.68), 0, UV_P3_ALU_WHITE, skip_bottom=True)

    return gc.export_world_glb(
        "Hero_Westbank_TwinTowers", bm, [m_port, m_ind, m_roof],
        os.path.join(HEROES_DIR, "hero_westbank_twin_towers.glb"),
        orm_mat_map=ORM_MAP,
    )


def build_06_hero_rtg_gantry_crane_orange():
    """6. hero_rtg_gantry_crane_orange.glb (<=650 tris; W=18.5m, H=22.0m, D=11.0m).
    Bright safety-orange Rubber-Tyred Gantry container crane straddling 4-high stacks (Stop 31 SE).
    """
    gc.clear_scene_safely()
    m_br = make_mat_bridge_river()      # 0 (BR lower safety-orange steel + dark barge steel)
    m_ind = make_mat_industrial()       # 1 (giant rubber tyres & operator cab glass)
    m_port = make_mat_port(0.0)         # 2 (white cab accent)
    bm = bmesh.new()

    # 1. Twin Lower Rubber-Tyred Bogie Sill Beams at X = +-8.45m (Z in [-5.5..+5.5m] -> D=11.0m!)
    for sx in (-8.45, 8.45):
        # Sill main box beam (Y=1.25..2.35m, Z=-5.4..+5.4m)
        gc.bm_add_box_uv_g(bm, (sx, 1.80, 0.0), (1.50, 1.10, 10.80), 0, UV_BR_ORANGE_STEEL)
        # 4 heavy gantry rubber tyres per side flush at Y=0.000 (segs=6 flat bottom at cy - r*cos(30deg))
        tyre_cy = 0.72 * math.cos(math.pi / 6.0)
        for wz in (-4.45, -2.55, 2.55, 4.45):
            gc.bm_add_cyl_uv_g(bm, (sx, tyre_cy, wz), 0.72, 0.72, 0.64, axis_g="X", segs=6, mat_idx=1, uv_box=UV_IND_TIRE)
        # Wheel guard skirts
        for gz in (-3.50, 3.50):
            gc.bm_add_box_uv_g(bm, (sx, 1.05, gz), (1.58, 0.56, 3.30), 0, UV_BR_ORANGE_CLEAN)
    # Diesel-electric generator housing mounted on left sill beam
    gc.bm_add_box_uv_g(bm, (-8.45, 3.15, 0.0), (1.55, 1.65, 3.80), 2, UV_P3_ALU_WHITE, skip_bottom=True)

    # 2. Four Inclined A-Frame Safety-Orange Steel Portal Legs rising to Overhead Bridge at Y=19.6m!
    for sx in (-1.0, 1.0):
        bx = sx * 8.45
        tx = sx * 8.15
        for sz in (-1.0, 1.0):
            gc.bm_add_beam_g(bm, (bx, 2.25, sz * 4.55), (tx, 19.60, sz * 1.45), 0.78, 0, UV_BR_ORANGE_CLEAN)
        # Mid-height horizontal tie beam between front & back legs on each flank (Y=11.0m)
        add_lite_strut(bm, (sx * 8.30, 11.0, -3.0), (sx * 8.30, 11.0, 3.0), 0.42, 0, UV_BR_ORANGE_CLEAN)

    # 3. Twin Parallel Overhead Safety-Orange Box-Girder Bridge Beams (W=18.50m, Y=19.5..21.1m)
    for bz in (-1.55, 1.55):
        gc.bm_add_box_uv_g(bm, (0.0, 20.30, bz), (18.50, 1.58, 0.76), 0, UV_BR_ORANGE_STEEL)
    # End cross-tie box girders linking bridge beams (X=+-8.35m)
    for ex in (-8.35, 8.35):
        gc.bm_add_box_uv_g(bm, (ex, 20.30, 0.0), (0.85, 1.50, 3.85), 0, UV_BR_ORANGE_CLEAN)

    # 4. Overhead Traveling Hoist Trolley, Machinery Hood (Y=22.0m!), Operator Cab & Suspended Spreader!
    gc.bm_add_box_uv_g(bm, (1.20, 21.55, 0.0), (4.60, 0.90, 3.60), 0, UV_BR_ORANGE_CLEAN, skip_bottom=True)
    # Elevated glass-walled operator cab slung beneath trolley on +Z side (Y=16.9..19.0m)
    gc.bm_add_box_uv_g(bm, (1.20, 17.95, 2.35), (2.20, 2.05, 1.95), 1, UV_IND_GLASS_TOP)
    gc.bm_add_box_uv_g(bm, (1.20, 19.05, 2.35), (2.30, 0.18, 2.05), 2, UV_P3_ALU_WHITE)
    # 4 wire hoist cables descending to telescopic dark-steel container spreader frame at Y=13.5m!
    for cx in (-0.30, 2.70):
        for cz in (-1.05, 1.05):
            add_lite_strut(bm, (cx, 20.2, cz), (cx, 13.7, cz), 0.09, 0, UV_BR_BARGE_HULL)
    gc.bm_add_box_uv_g(bm, (1.20, 13.55, 0.0), (3.40, 0.55, 6.40), 0, UV_BR_BARGE_HULL)

    return gc.export_world_glb(
        "Hero_RTG_GantryCrane_Orange", bm, [m_br, m_ind, m_port],
        os.path.join(HEROES_DIR, "hero_rtg_gantry_crane_orange.glb"),
        orm_mat_map=ORM_MAP,
    )


def build_07_hero_port_jib_crane_yellow():
    """7. hero_port_jib_crane_yellow.glb (<=580 tris; W=11.0m, H=34.0m, D=18.0m).
    Yellow-orange slewing river-port lattice jib crane (Dong Nai East & West port wharves).
    """
    gc.clear_scene_safely()
    m_port = make_mat_port(0.0)         # 0 (golden yellow-amber machinery & boom steel)
    m_br = make_mat_bridge_river()      # 1 (safety-orange portal legs & steel)
    m_ind = make_mat_industrial()       # 2 (cab glass & bogies/counterweight)
    m_roof = make_mat_materials_roof()  # 3 (cables)
    bm = bmesh.new()

    # 1. 4-Legged Portal Rail Pedestal (W=11.0m -> X in [-5.5..+5.5m], Z in [-4.5..+4.5m], Y=0..8.6m)
    for bx in (-4.85, 4.85):
        for bz in (-3.90, 3.90):
            gc.bm_add_box_uv_g(bm, (bx, 0.48, bz), (1.28, 0.96, 1.65), 2, UV_IND_TIRE, skip_bottom=True)
    for sx in (-1.0, 1.0):
        for sz in (-1.0, 1.0):
            add_lite_strut(bm, (sx * 4.85, 0.90, sz * 3.90), (sx * 1.95, 8.60, sz * 1.95), 0.68, 1, UV_BR_ORANGE_CLEAN)
    add_lite_strut(bm, (-3.4, 5.2, 2.9), (3.4, 5.2, 2.9), 0.36, 1, UV_BR_ORANGE_CLEAN)
    add_lite_strut(bm, (-3.4, 5.2, -2.9), (3.4, 5.2, -2.9), 0.36, 1, UV_BR_ORANGE_CLEAN)
    gc.bm_add_box_uv_g(bm, (0.0, 8.95, 0.0), (4.60, 0.72, 4.60), 0, UV_P3_ALU_AMBER)

    # 2. Rotating Golden-Yellow Machinery House, Glass Operator Cab, Counterweight & A-Frame Mast!
    gc.bm_add_box_uv_g(bm, (0.0, 12.20, -0.55), (3.20, 5.80, 5.10), 0, UV_P3_ALU_AMBER, skip_bottom=True)
    gc.bm_add_box_uv_g(bm, (0.0, 13.45, 2.65), (2.15, 2.25, 2.05), 2, UV_IND_GLASS_TOP)
    add_lite_strut(bm, (0.0, 15.1, -2.4), (0.0, 14.0, -6.5), 0.62, 0, UV_P3_ALU_AMBER)
    gc.bm_add_box_uv_g(bm, (0.0, 13.10, -6.25), (3.00, 2.30, 1.85), 2, UV_IND_TIRE)

    # Apex A-Frame Mast (Y=15.1..21.5m)
    for sx in (-1.25, 1.25):
        add_lite_strut(bm, (sx, 15.1, 0.4), (0.0, 21.5, -0.6), 0.32, 0, UV_P3_ALU_AMBER)
        add_lite_strut(bm, (sx, 15.1, -2.7), (0.0, 21.5, -0.6), 0.28, 0, UV_P3_ALU_AMBER)

    # 3. Soaring Angled Yellow-Orange 3-Chord Lattice Luffing Boom (Y=14.4..34.0m, Z=+1.3..+10.8m -> D=18.0m!)
    p0 = Vector((0.0, 14.4, 1.3))
    p1 = Vector((0.0, 34.0, 10.7))
    c_offs = [Vector((-1.02, 0.0, 0.0)), Vector((1.02, 0.0, 0.0)), Vector((0.0, 1.22, -0.58))]
    for co in c_offs:
        a = p0 + co
        b = p1 + co * 0.42
        add_lite_strut(bm, (a.x, a.y, a.z), (b.x, b.y, b.z), 0.32, 0, UV_P3_ALU_AMBER)
    # 6 crisp diagonal lattice bays along boom (18 lite struts = 108 tris!)
    for bi in range(6):
        t0, t1 = bi / 6.0, (bi + 1) / 6.0
        for ci in range(3):
            cn = (ci + 1) % 3
            pa = p0.lerp(p1, t0) + c_offs[ci] * (1.0 - 0.58 * t0)
            pb = p0.lerp(p1, t1) + c_offs[cn] * (1.0 - 0.58 * t1)
            add_lite_strut(bm, (pa.x, pa.y, pa.z), (pb.x, pb.y, pb.z), 0.16, 1, UV_BR_ORANGE_CLEAN)

    # Luffing stay cables + hanging vertical hoist line & yellow clamshell grab block!
    add_lite_strut(bm, (0.0, 21.4, -0.6), (0.0, 33.8, 10.5), 0.12, 3, UV_MAT_ZINC_CORR)
    add_lite_strut(bm, (0.0, 33.9, 10.7), (0.0, 19.2, 10.7), 0.11, 3, UV_MAT_ZINC_CORR)
    gc.bm_add_box_uv_g(bm, (0.0, 18.8, 10.7), (1.35, 1.10, 0.95), 1, UV_BR_ORANGE_STEEL)

    return gc.export_world_glb(
        "Hero_PortJibCrane_Yellow", bm, [m_port, m_br, m_ind, m_roof],
        os.path.join(HEROES_DIR, "hero_port_jib_crane_yellow.glb"),
        orm_mat_map=ORM_MAP,
    )


def build_08_hero_river_crane_barge():
    """8. hero_river_crane_barge.glb (<=540 tris; W=11.5m, H=15.5m, D=36.0m, Y=0.0 at waterline).
    Moored riveted steel river pontoon barge carrying slewing safety-orange lattice crane + sand hopper!
    """
    gc.clear_scene_safely()
    m_br = make_mat_bridge_river()      # 0 (riveted barge hull & safety-orange crane)
    m_tv = make_mat_tanvan(0.0)         # 1 (warm alluvial sand heap in hopper)
    m_port = make_mat_port(0.0)         # 2 (white aft crew shack & teal trim)
    m_ind = make_mat_industrial()       # 3 (cab glass & rubber fenders)
    bm = bmesh.new()

    # 1. Riveted Steel River Pontoon Hull along Z (W=11.5m X, D=36.0m Z [-18..+18m], Y=0.0..2.15m waterline!)
    gc.bm_add_box_uv_g(bm, (0.0, 1.075, 0.0), (11.50, 2.15, 29.60), 0, UV_BR_BARGE_HULL, skip_bottom=True)
    # Raked pontoon bow (+Z) & stern (-Z) prisms reaching Z = +-18.0m
    bow_pts = [(-5.75, 14.8), (5.75, 14.8), (4.50, 18.0), (-4.50, 18.0)]
    gc.bm_add_prism_g(bm, bow_pts, 0.0, 2.25, uv_side=UV_BR_BARGE_HULL, uv_cap=UV_BR_BARGE_HULL, mat_idx=0)
    stern_pts = [(-4.50, -18.0), (4.50, -18.0), (5.75, -14.8), (-5.75, -14.8)]
    gc.bm_add_prism_g(bm, stern_pts, 0.0, 2.20, uv_side=UV_BR_BARGE_HULL, uv_cap=UV_BR_BARGE_HULL, mat_idx=0)
    # Side rubber tire bumpers (6 tires along flanks)
    for sx in (-5.78, 5.78):
        for fz in (-8.5, 0.0, 8.5):
            gc.bm_add_box_uv_g(bm, (sx, 1.40, fz), (0.28, 0.85, 0.85), 3, UV_IND_TIRE)

    # 2. Compact Aft Crew Quarters Cabin (Z=-15.4..-11.6m, Y=2.15..5.10m)
    gc.bm_add_box_uv_g(bm, (0.0, 3.55, -13.50), (6.40, 2.80, 3.80), 2, UV_P3_ALU_WHITE, skip_bottom=True)
    gc.bm_add_box_uv_g(bm, (0.0, 5.05, -13.50), (6.80, 0.22, 4.20), 2, UV_P3_ALU_TEAL)
    gc.bm_add_box_uv_g(bm, (0.0, 3.85, -11.56), (4.20, 1.05, 0.08), 3, UV_IND_GLASS_TOP)

    # 3. Forward Steel Sand Hopper Bin + Sculpted Alluvial River Sand Mound (Z=+4.5..+14.0m)
    gc.bm_add_box_uv_g(bm, (0.0, 3.25, 9.25), (8.20, 2.20, 9.40), 0, UV_BR_BARGE_HULL, skip_bottom=True)
    # Sloped sand heap rising smoothly above hopper rim (Y=4.2..5.9m)
    sand_bot = [(-3.8, 13.6), (3.8, 13.6), (3.8, 4.9), (-3.8, 4.9)]
    sand_top = [(-1.4, 11.4), (1.4, 11.4), (1.4, 7.1), (-1.4, 7.1)]
    add_loft_quad_prism(bm, sand_bot, 4.20, sand_top, 5.85, UV_TV_AGGREGATE, UV_TV_AGGREGATE, 1, cap_top=True)

    # 4. Slewing Safety-Orange Deck Lattice Crane at Z = -4.2m (boom soaring to Y = 15.50m!)
    gc.bm_add_cyl_uv_g(bm, (0.0, 3.45, -4.20), 1.65, 1.45, 2.60, axis_g="Y", segs=8, mat_idx=0, uv_box=UV_BR_BARGE_HULL)
    gc.bm_add_box_uv_g(bm, (0.0, 5.95, -4.85), (3.40, 2.50, 4.80), 0, UV_BR_ORANGE_STEEL, skip_bottom=True)
    gc.bm_add_box_uv_g(bm, (1.45, 6.25, -2.55), (1.25, 1.85, 1.65), 3, UV_IND_GLASS_TOP)
    # A-frame gantry mast above orange crane house
    for sx in (-1.20, 1.20):
        add_lite_strut(bm, (sx, 7.2, -5.8), (0.0, 10.6, -5.4), 0.24, 0, UV_BR_ORANGE_CLEAN)
    # 3-chord orange lattice boom rising forward from (0, 5.5, -2.4) to (0, 15.5, +8.4)!
    p0 = Vector((0.0, 5.5, -2.4))
    p1 = Vector((0.0, 15.5, 8.4))
    c_offs = [Vector((-0.78, 0.0, 0.0)), Vector((0.78, 0.0, 0.0)), Vector((0.0, 0.92, -0.45))]
    for co in c_offs:
        a = p0 + co
        b = p1 + co * 0.45
        add_lite_strut(bm, (a.x, a.y, a.z), (b.x, b.y, b.z), 0.24, 0, UV_BR_ORANGE_CLEAN)
    for bi in range(5):
        t0, t1 = bi / 5.0, (bi + 1) / 5.0
        for ci in range(3):
            cn = (ci + 1) % 3
            pa = p0.lerp(p1, t0) + c_offs[ci] * (1.0 - 0.55 * t0)
            pb = p0.lerp(p1, t1) + c_offs[cn] * (1.0 - 0.55 * t1)
            add_lite_strut(bm, (pa.x, pa.y, pa.z), (pb.x, pb.y, pb.z), 0.13, 0, UV_BR_ORANGE_CLEAN)
    # Hoist stay & grab clamshell hovering over sand hopper
    add_lite_strut(bm, (0.0, 10.5, -5.4), (0.0, 15.4, 8.3), 0.10, 0, UV_BR_BARGE_HULL)
    add_lite_strut(bm, (0.0, 15.4, 8.4), (0.0, 8.8, 8.4), 0.10, 0, UV_BR_BARGE_HULL)
    gc.bm_add_box_uv_g(bm, (0.0, 8.4, 8.4), (1.55, 1.25, 1.35), 0, UV_BR_BARGE_HULL)

    return gc.export_world_glb(
        "Hero_River_CraneBarge", bm, [m_br, m_tv, m_port, m_ind],
        os.path.join(HEROES_DIR, "hero_river_crane_barge.glb"),
        orm_mat_map=ORM_MAP,
    )


def build_09_hero_river_tug_barge():
    """9. hero_river_tug_barge.glb (<=560 tris; W=10.5m, H=7.8m, D=38.0m, Y=0.0 at waterline).
    Self-propelled Vietnamese river sand/cargo barge w/ rear wheelhouse cabin, open alluvial sand/gravel
    cargo hold & bow tire fenders!
    """
    gc.clear_scene_safely()
    m_br = make_mat_bridge_river()      # 0 (riveted hull steel & orange coaming)
    m_tv = make_mat_tanvan(0.0)         # 1 (alluvial river sand & gravel cargo)
    m_port = make_mat_port(0.0)         # 2 (white wheelhouse & teal roof/trim)
    m_ind = make_mat_industrial()       # 3 (bridge glass & chunky bow tire fenders)
    bm = bmesh.new()

    # 1. Self-Propelled River Barge Hull along Z (W=10.5m X, D=38.0m Z [-19..+19m], Y=0.0..2.30m waterline!)
    gc.bm_add_box_uv_g(bm, (0.0, 1.15, -1.20), (10.50, 2.30, 30.80), 0, UV_BR_BARGE_HULL, skip_bottom=True)
    # Tapered raked ship bow at +Z (Z=+14.2..+19.0m) & stern transom at -Z (Z=-19.0..-16.6m)
    bow_pts = [(-5.25, 14.2), (5.25, 14.2), (2.75, 19.0), (-2.75, 19.0)]
    gc.bm_add_prism_g(bm, bow_pts, 0.0, 2.65, uv_side=UV_BR_BARGE_HULL, uv_cap=UV_BR_BARGE_HULL, mat_idx=0)
    stern_pts = [(-3.90, -19.0), (3.90, -19.0), (5.25, -16.6), (-5.25, -16.6)]
    gc.bm_add_prism_g(bm, stern_pts, 0.0, 2.40, uv_side=UV_BR_BARGE_HULL, uv_cap=UV_BR_BARGE_HULL, mat_idx=0)

    # 2. Open Cargo Hold Coaming Walls (Z=-9.8..+13.2m, Y=2.30..3.35m) + Heaped Alluvial Sand/Gravel Cargo!
    for sx in (-4.45, 4.45):
        gc.bm_add_box_uv_g(bm, (sx, 2.825, 1.70), (0.46, 1.05, 23.00), 0, UV_BR_ORANGE_STEEL, skip_bottom=True)
    for cz in (-9.65, 13.05):
        gc.bm_add_box_uv_g(bm, (0.0, 2.825, cz), (9.35, 1.05, 0.46), 0, UV_BR_ORANGE_STEEL, skip_bottom=True)

    # Twin sculpted alluvial sand & gravel cargo mounds filling the open hold (Y=2.3..4.95m!)
    for mz, mlen, mh in ((-3.8, 10.6, 4.85), (7.2, 10.8, 5.05)):
        s_bot = [(-4.15, mz + mlen * 0.5), (4.15, mz + mlen * 0.5), (4.15, mz - mlen * 0.5), (-4.15, mz - mlen * 0.5)]
        s_top = [(-1.45, mz + mlen * 0.25), (1.45, mz + mlen * 0.25), (1.45, mz - mlen * 0.25), (-1.45, mz - mlen * 0.25)]
        add_loft_quad_prism(bm, s_bot, 2.85, s_top, mh, UV_TV_AGGREGATE, UV_TV_AGGREGATE, 1, cap_top=True)

    # 3. Rear 2-Tier Vietnamese Wheelhouse & Crew Cabin (Z=-17.2..-10.6m, Y=2.30..7.80m!)
    gc.bm_add_box_uv_g(bm, (0.0, 3.65, -13.90), (7.40, 2.70, 6.20), 2, UV_P3_ALU_WHITE, skip_bottom=True)
    gc.bm_add_box_uv_g(bm, (0.0, 5.85, -13.50), (5.40, 1.85, 4.10), 2, UV_P3_ALU_WHITE, skip_bottom=True)
    # Panoramic forward & side bridge glass windows + teal visor roof + mast/exhaust up to Y=7.80m
    gc.bm_add_box_uv_g(bm, (0.0, 6.05, -11.40), (4.60, 0.95, 0.08), 3, UV_IND_GLASS_TOP)
    gc.bm_add_box_uv_g(bm, (0.0, 6.05, -13.50), (5.48, 0.95, 3.20), 3, UV_IND_GLASS_TOP)
    gc.bm_add_box_uv_g(bm, (0.0, 6.88, -13.35), (6.00, 0.24, 4.70), 2, UV_P3_ALU_TEAL)
    for ex in (-1.45, 1.45):
        gc.bm_add_box_uv_g(bm, (ex, 7.38, -14.80), (0.52, 0.84, 0.52), 0, UV_BR_ORANGE_CLEAN, skip_bottom=True)
    add_lite_strut(bm, (0.0, 6.95, -12.6), (0.0, 7.80, -12.6), 0.14, 2, UV_P3_ALU_WHITE)

    # 4. Chunky Black Rubber Bow & Forward-Quarter Tire Fenders (6 tires, segs=6) + Bow Bollards!
    for tx, tz, ax in (
        (-1.40, 19.05, "Z"), (0.0, 19.05, "Z"), (1.40, 19.05, "Z"),
        (-5.28, 12.2, "X"), (5.28, 12.2, "X"), (-5.28, -4.5, "X"), (5.28, -4.5, "X"),
    ):
        gc.bm_add_cyl_uv_g(bm, (tx, 1.85, tz), 0.52, 0.52, 0.34, axis_g=ax, segs=6, mat_idx=3, uv_box=UV_IND_TIRE)

    return gc.export_world_glb(
        "Hero_River_TugBarge", bm, [m_br, m_tv, m_port, m_ind],
        os.path.join(HEROES_DIR, "hero_river_tug_barge.glb"),
        orm_mat_map=ORM_MAP,
    )


def build_10_hero_eastbank_port_colonnade():
    """10. hero_eastbank_port_colonnade.glb (<=540 tris; W=24.0m, H=9.8m, D=14.0m).
    East-Bank 2-story white/beige colonnaded port building w/ colonnade pillars, recessed windows
    & roof parapet board 'CANG HANG HOA BO DONG'!
    """
    gc.clear_scene_safely()
    m_fcom = make_mat_facades_com(0.14)  # 0 (recessed horizontal office windows)
    m_tv = make_mat_tanvan(0.0)          # 1 (warm beige/cream colonnade stucco)
    m_sign = make_mat_signs_km04(True)   # 2 (Row 2B CANG HANG HOA BO DONG)
    m_roof = make_mat_materials_roof()   # 3 (concrete plinth & parapet trim)
    bm = bmesh.new()

    # 1. Raised Entrance Stone Plinth (W=24.0m, H=0.46m, D=14.0m, Y=0.0..0.46m)
    gc.bm_add_box_uv_g(bm, (0.0, 0.23, 0.0), (24.00, 0.46, 14.00), 3, UV_MAT_CONCRETE, skip_bottom=True)

    # 2. 2-Story Recessed Port Administration Core (W=23.2m, H=7.44m, D=11.0m, Z=-6.7..+4.3m, Y=0.46..7.90m)
    gc.bm_add_box_uv_g(
        bm, (0.0, 4.18, -1.20), (23.20, 7.44, 11.00), 0,
        uv_front=UV_FCOM_OFFICE_2F, uv_back=UV_FCOM_OFFICE_2F,
        uv_left=UV_FCOM_OFFICE_2F, uv_right=UV_FCOM_OFFICE_2F,
        uv_top=UV_FCOM_OFFICE_2F, skip_bottom=True,
    )

    # 3. Grand 2-Story Front Colonnade Gallery (Z=+4.3..+6.85m, full 23.6m width!)
    # Floor 2 veranda slab & overhanging roof cornice slab
    gc.bm_add_box_uv_g(bm, (0.0, 4.15, 5.55), (23.60, 0.34, 2.60), 1, UV_TV_TH_CREAM)
    gc.bm_add_box_uv_g(bm, (0.0, 7.95, 0.10), (24.00, 0.42, 13.80), 1, UV_TV_TH_CREAM)
    # 7 classical square beige colonnade pillars along front gallery (X=-11.2..+11.2m, Y=0.46..7.80m!)
    for pi in range(7):
        px = -11.10 + pi * 3.70
        gc.bm_add_box_uv_g(bm, (px, 4.12, 6.50), (0.54, 7.32, 0.54), 1, UV_TV_TH_CREAM, skip_bottom=True)
        # Base plinth collar on each pillar
        gc.bm_add_box_uv_g(bm, (px, 0.72, 6.50), (0.68, 0.52, 0.68), 3, UV_MAT_CONCRETE, skip_bottom=True)
    # Floor 2 gallery concrete parapet railing spanning between pillars (Y=4.32..5.22m)
    gc.bm_add_box_uv_g(bm, (0.0, 4.76, 6.58), (22.60, 0.88, 0.18), 1, UV_TV_TH_CREAM)

    # 4. Roof Parapet Wall + Bold 'CANG HANG HOA BO DONG' Roof Parapet Signboard (Y=8.15..9.80m!)
    gc.bm_add_box_uv_g(bm, (0.0, 8.48, 0.10), (23.60, 0.64, 13.40), 1, UV_TV_TH_CREAM, skip_bottom=True)
    add_sign_panel(bm, 0.0, 8.95, 6.88, 14.80, 1.70, 0.18, 2, UV_S4_CANG_DONG, UV_S4_SW_NAVY, "Z", False)

    return gc.export_world_glb(
        "Hero_Eastbank_PortColonnade", bm, [m_fcom, m_tv, m_sign, m_roof],
        os.path.join(HEROES_DIR, "hero_eastbank_port_colonnade.glb"),
        orm_mat_map=ORM_MAP,
    )


# ===========================================================================
# B. 10 STAGE-4 BUILDINGS / YARDS / RIVERBANK (assets/world_vn/buildings/)
# ===========================================================================

def build_11_kit_vn_lube_parts_shop():
    """11. kit_vn_lube_parts_shop.glb (<=480 tris; W=14m, H=6.5m, D=11.5m).
    1.5F roadside lube & truck parts shop 'DAU NHOT DAI PHAT' + stacked green/white oil drum columns,
    corrugated awning & recessed dark service bay (Stop 27 SE).
    """
    gc.clear_scene_safely()
    m_fcom = make_mat_facades_com(0.10)  # 0 (recessed dark shop bay)
    m_tv = make_mat_tanvan(0.0)          # 1 (cream stucco walls)
    m_sign = make_mat_signs_km04(True)   # 2 (Row 0A DAU NHOT DAI PHAT + green/white oil drums!)
    m_roof = make_mat_materials_roof()   # 3 (concrete apron & corrugated zinc roof/awning)
    bm = bmesh.new()

    # 1. Concrete Sidewalk Apron (14.0m W x 11.5m D)
    gc.bm_add_box_uv_g(bm, (0.0, 0.07, 0.0), (14.00, 0.14, 11.50), 3, UV_MAT_CONCRETE, skip_bottom=True)

    # 2. 1.5-Story Shop Body (W=13.4m, D=7.2m, Z=-5.6..+1.6m, H=5.2..6.5m sloped zinc roof)
    gc.bm_add_box_uv_g(
        bm, (0.0, 2.75, -2.00), (13.40, 5.22, 7.20), 1,
        uv_front=UV_TV_TH_CREAM, uv_back=UV_TV_TH_CREAM,
        uv_left=UV_TV_TH_CREAM, uv_right=UV_TV_TH_CREAM,
        uv_top=UV_TV_TH_CREAM, skip_bottom=True,
    )
    # Recessed dark service garage bay inset on +Z facade (X=-4.8..+4.8m, Y=0.14..3.80m)
    gc.bm_add_box_uv_g(bm, (0.0, 1.98, 1.58), (9.60, 3.68, 0.12), 0, UV_FCOM_SHOP_BAY)
    add_solid_sloped_slab_z(bm, -6.95, 6.95, 5.25, 2.00, 6.50, -5.75, 0.14, 3, UV_MAT_ZINC_CORR, 1, UV_TV_TH_CREAM)

    # 3. Corrugated Tin Front Awning Canopy (Z=+1.6..+5.3m) on 4 Steel Posts
    add_solid_sloped_slab_z(bm, -6.85, 6.85, 3.05, 5.35, 4.10, 1.55, 0.10, 3, UV_MAT_GREEN_CORR, 3, UV_MAT_ZINC_CORR)
    for px in (-6.50, -2.15, 2.15, 6.50):
        gc.bm_add_box_uv_g(bm, (px, 1.60, 5.15), (0.14, 2.92, 0.14), 3, UV_MAT_ZINC_CORR, skip_bottom=True)

    # 4. Crisp Green-Yellow 'DAU NHOT DAI PHAT' Fascia Signboard above Awning!
    add_sign_panel(bm, 0.0, 4.18, 5.42, 12.60, 1.55, 0.14, 2, UV_S4_DAU_NHOT, UV_S4_SW_GREEN, "Z", False)

    # 5. Signature Stacked Green & White 200L Oil Drum Columns framing driveway (Stop 27 icon!)
    # 2 tall stacks of 4 drums (8 drums x 20 tris = 160 tris!) + 2 single floor drums
    for dx in (-4.40, 4.40):
        for di in range(4):
            uv_d = UV_S4_SW_GREEN if (di % 2 == 0) else UV_S4_SW_WHITE
            gc.bm_add_cyl_uv_g(bm, (dx, 0.56 + di * 0.86, 4.10), 0.34, 0.34, 0.84, axis_g="Y", segs=6, mat_idx=2, uv_box=uv_d)
    for dx in (-5.30, 5.30):
        gc.bm_add_cyl_uv_g(bm, (dx, 0.56, 3.60), 0.34, 0.34, 0.84, axis_g="Y", segs=6, mat_idx=2, uv_box=UV_S4_SW_GREEN)

    return gc.export_world_glb(
        "Kit_VN_LubeParts_Shop", bm, [m_fcom, m_tv, m_sign, m_roof],
        os.path.join(BUILDINGS_DIR, "kit_vn_lube_parts_shop.glb"),
        orm_mat_map=ORM_MAP,
    )


def build_12_kit_vn_tire_eatery_row_west():
    """12. kit_vn_tire_eatery_row_west.glb (<=520 tris; W=18m, H=5.8m, D=11.5m).
    Attached roadside shop row 'VA VO O TO BEN SONG' + 'QUAN COM TRUA TAI XE', sloped tin canopies,
    patio umbrellas & tire rack!
    """
    gc.clear_scene_safely()
    m_tv = make_mat_tanvan(0.0)         # 0 (tire shop & eatery backdrops + tarp)
    m_ind = make_mat_industrial()       # 1 (tires & green parasol)
    m_sign = make_mat_signs_km04(True)  # 2 (Row 0B VA VO & Row 1A COM TRUA + red parasol)
    m_roof = make_mat_materials_roof()  # 3 (concrete apron & zinc tin roofs)
    bm = bmesh.new()

    # 1. Shared Concrete Apron (18.0m W x 11.5m D)
    gc.bm_add_box_uv_g(bm, (0.0, 0.07, 0.0), (18.00, 0.14, 11.50), 3, UV_MAT_CONCRETE, skip_bottom=True)

    # 2. Attached Dual-Bay Shop Building (Left Bay X=-8.8..0.0 Tire Shop; Right Bay X=0.0..+8.8 Eatery)
    gc.bm_add_box_uv_g(
        bm, (-4.40, 2.25, -2.10), (8.80, 4.22, 6.80), 0,
        uv_front=UV_TV_TIRES_RIMS, uv_back=UV_TV_TH_CREAM,
        uv_left=UV_TV_TH_CREAM, uv_right=UV_TV_TH_CREAM,
        uv_top=UV_TV_TH_CREAM, skip_bottom=True,
    )
    gc.bm_add_box_uv_g(
        bm, (4.40, 2.15, -2.10), (8.80, 4.02, 6.80), 0,
        uv_front=UV_TV_EATERY_BOT, uv_back=UV_TV_TH_CREAM,
        uv_left=UV_TV_TH_CREAM, uv_right=UV_TV_TH_CREAM,
        uv_top=UV_TV_TH_CREAM, skip_bottom=True,
    )
    # Pitched corrugated zinc roof spanning attached row (Y=4.25..5.80m!)
    add_pitched_gable_roof(
        bm, 0.0, -2.10, 17.80, 7.00, 4.28, 1.50, 0.25, 0.30,
        3, UV_MAT_ZINC_CORR, 0, UV_TV_TH_CREAM, thick=0.12
    )

    # 3. Sloped Tin Canopies & Dual Signboards ('VA VO O TO BEN SONG' + 'QUAN COM TRUA TAI XE')
    add_solid_sloped_slab_z(bm, -8.85, 0.0, 2.85, 5.20, 3.92, 1.30, 0.09, 3, UV_MAT_BLUE_CORR, 3, UV_MAT_ZINC_CORR)
    add_solid_sloped_slab_z(bm, 0.0, 8.85, 2.75, 5.25, 3.80, 1.30, 0.09, 0, UV_TV_TARP_AWN, 3, UV_MAT_ZINC_CORR)
    for px in (-8.60, -4.30, 0.0, 4.30, 8.60):
        gc.bm_add_box_uv_g(bm, (px, 1.48, 5.05), (0.12, 2.70, 0.12), 3, UV_MAT_ZINC_CORR, skip_bottom=True)

    add_sign_panel(bm, -4.40, 3.88, 5.32, 8.40, 1.28, 0.14, 2, UV_S4_VA_VO, UV_S4_SW_RED, "Z", False)
    add_sign_panel(bm, 4.40, 3.82, 5.36, 8.40, 1.28, 0.14, 2, UV_S4_COM_TRUA, UV_S4_SW_RED, "Z", False)

    # 4. Left Tire Display Rack (2 stacks of 3 tires) + Right Eatery Patio Umbrellas & Dining Tables!
    for tx in (-7.20, -5.60):
        for ti in range(3):
            gc.bm_add_cyl_uv_g(bm, (tx, 0.30 + ti * 0.32, 3.20), 0.50, 0.50, 0.28, axis_g="Y", segs=6, mat_idx=1, uv_box=UV_IND_TIRE)
    # Eatery food display cabinet + 2 tables
    gc.bm_add_box_uv_g(bm, (1.60, 0.85, 2.90), (1.70, 1.42, 0.72), 1, UV_IND_GLASS_TOP, skip_bottom=True)
    for ex, col_m, col_uv in ((4.20, 1, UV_IND_EMERALD), (7.10, 2, UV_S4_SW_RED)):
        gc.bm_add_box_uv_g(bm, (ex, 0.45, 4.10), (1.05, 0.64, 0.68), 3, UV_MAT_ZINC_CORR, skip_bottom=True)
        gc.bm_add_cyl_uv_g(bm, (ex, 1.35, 4.10), 0.04, 0.04, 2.40, axis_g="Y", segs=5, mat_idx=3, uv_box=UV_MAT_ZINC_CORR)
        gc.bm_add_cyl_uv_g(bm, (ex, 2.55, 4.10), 1.25, 0.06, 0.42, axis_g="Y", segs=6, mat_idx=col_m, uv_box=col_uv)

    return gc.export_world_glb(
        "Kit_VN_TireEatery_RowWest", bm, [m_tv, m_ind, m_sign, m_roof],
        os.path.join(BUILDINGS_DIR, "kit_vn_tire_eatery_row_west.glb"),
        orm_mat_map=ORM_MAP,
    )


def build_13_kit_vn_service_canopy_yellow():
    """13. kit_vn_service_canopy_yellow.glb (<=420 tris; W=18m, H=6.8m, D=12.5m).
    Yellow-fascia roadside truck service bay & office!
    """
    gc.clear_scene_safely()
    m_sign = make_mat_signs_km04(False)  # 0 (vibrant yellow Alu fascia & navy trim)
    m_port = make_mat_port(0.0)          # 1 (white office panels & grey wall)
    m_ind = make_mat_industrial()        # 2 (office glass & service tires)
    m_roof = make_mat_materials_roof()   # 3 (concrete apron & zinc roof)
    bm = bmesh.new()

    # 1. Service Concrete Apron (18.0m W x 12.5m D)
    gc.bm_add_box_uv_g(bm, (0.0, 0.08, 0.0), (18.00, 0.16, 12.50), 3, UV_MAT_CONCRETE, skip_bottom=True)

    # 2. Rear & Side Enclosed Workshop Walls + Left Dispatch Office (X=-8.8..-2.6m)
    gc.bm_add_box_uv_g(bm, (0.0, 2.65, -6.05), (17.80, 5.00, 0.30), 1, UV_P3_WH_GREY, skip_bottom=True)
    gc.bm_add_box_uv_g(bm, (8.75, 2.65, -1.60), (0.30, 5.00, 9.00), 1, UV_P3_WH_GREY, skip_bottom=True)
    gc.bm_add_box_uv_g(bm, (-5.70, 2.40, -1.75), (6.20, 4.50, 8.60), 1, UV_P3_ALU_WHITE, skip_bottom=True)
    gc.bm_add_box_uv_g(bm, (-5.70, 2.15, 2.58), (4.60, 2.30, 0.08), 2, UV_IND_GLASS_TOP)

    # Open right heavy truck service bay columns (X=-2.4, +3.1, +8.6m)
    for cx in (-8.65, -2.40, 3.10, 8.65):
        gc.bm_add_box_uv_g(bm, (cx, 2.65, 5.75), (0.32, 5.00, 0.32), 0, UV_S4_SW_NAVY, skip_bottom=True)
        gc.bm_add_box_uv_g(bm, (cx, 2.65, 2.60), (0.28, 5.00, 0.28), 3, UV_MAT_ZINC_CORR, skip_bottom=True)

    # 3. Sloped Service Bay Roof + Bold Full-Width Yellow Alu Canopy Fascia (Y=4.85..6.80m!)
    add_solid_sloped_slab_z(bm, -8.95, 8.95, 5.20, 6.10, 6.72, -6.20, 0.16, 3, UV_MAT_ZINC_CORR, 1, UV_P3_WH_GREY)
    # Iconic 18m-wide bright yellow wrap-around front & side Alu canopy fascia!
    gc.bm_add_box_uv_g(bm, (0.0, 5.75, 6.12), (18.00, 1.38, 0.26), 0, UV_S4_SW_YELLOW)
    gc.bm_add_box_uv_g(bm, (0.0, 5.00, 6.16), (18.00, 0.24, 0.30), 0, UV_S4_SW_NAVY)
    for sx in (-8.92, 8.92):
        gc.bm_add_box_uv_g(bm, (sx, 5.75, 2.80), (0.20, 1.38, 6.70), 0, UV_S4_SW_YELLOW)

    # Service bay props: 2 tire stacks + red tool cabinet
    for tx in (0.4, 6.8):
        for ti in range(3):
            gc.bm_add_cyl_uv_g(bm, (tx, 0.32 + ti * 0.30, -3.60), 0.52, 0.52, 0.28, axis_g="Y", segs=6, mat_idx=2, uv_box=UV_IND_TIRE)
    gc.bm_add_box_uv_g(bm, (3.60, 0.72, -5.20), (3.00, 1.12, 0.90), 0, UV_S4_SW_RED, skip_bottom=True)

    return gc.export_world_glb(
        "Kit_VN_ServiceCanopy_Yellow", bm, [m_sign, m_port, m_ind, m_roof],
        os.path.join(BUILDINGS_DIR, "kit_vn_service_canopy_yellow.glb"),
        orm_mat_map=ORM_MAP,
    )


def build_14_kit_vn_cafe_2f_green():
    """14. kit_vn_cafe_2f_green.glb (<=480 tris; W=12m, H=8.4m, D=11.5m).
    2F green roadside garden cafe 'CA PHE SAN VUON', balcony railing, patio parasols & hip roof!
    """
    gc.clear_scene_safely()
    m_fres = make_mat_facades_res(0.12)  # 0 (green-cream shuttered residential cafe windows)
    m_tv = make_mat_tanvan(0.0)          # 1 (sage green walls)
    m_sign = make_mat_signs_km04(True)   # 2 (Row 1B CA PHE SAN VUON + teal parasols)
    m_roof = make_mat_materials_roof()   # 3 (clay terracotta hip roof & concrete patio)
    m_ind = make_mat_industrial()        # 4 (dark wrought-iron balcony railing & cafe glass)
    bm = bmesh.new()

    # 1. Garden Patio Terrace Slab (12.0m W x 11.5m D)
    gc.bm_add_box_uv_g(bm, (0.0, 0.08, 0.0), (12.00, 0.16, 11.50), 3, UV_MAT_CONCRETE, skip_bottom=True)

    # 2. 2-Story Sage/Forest-Green Cafe Building (W=11.2m, D=7.2m, Z=-5.6..+1.6m, Y=0.16..6.45m)
    gc.bm_add_box_uv_g(
        bm, (0.0, 3.30, -2.00), (11.20, 6.28, 7.20), 0,
        uv_front=UV_FRES_GREEN_WIN, uv_back=UV_FRES_GREEN_WIN,
        uv_left=UV_FRES_GREEN_WIN, uv_right=UV_FRES_GREEN_WIN,
        uv_top=UV_FRES_GREEN_WIN, skip_bottom=True,
    )
    # Ground-floor wide glass cafe storefront + deep green fascia trim
    gc.bm_add_box_uv_g(bm, (0.0, 1.55, 1.64), (8.40, 2.75, 0.08), 4, UV_IND_GLASS_BOT)

    # 3. Projecting 3D Floor 2 Balcony Slab + Dark Iron Railing (Z=+1.6..+2.9m, Y=3.35..4.30m)
    gc.bm_add_box_uv_g(bm, (0.0, 3.30, 2.25), (11.30, 0.18, 1.35), 1, UV_TV_SH_SAGE)
    gc.bm_add_box_uv_g(bm, (0.0, 4.25, 2.86), (11.30, 0.06, 0.06), 4, UV_IND_TIRE)
    for pi in range(6):
        px = -5.50 + pi * 2.20
        gc.bm_add_box_uv_g(bm, (px, 3.82, 2.86), (0.06, 0.88, 0.06), 4, UV_IND_TIRE)

    # 4. 4-Slope Terracotta Clay-Tile Hip Roof crowning Floor 2 (Y=6.45..8.40m!)
    add_hip_roof(bm, 0.0, -2.00, 11.20, 7.20, 6.48, 1.92, 0.45, 3, UV_MAT_CLAY_TILE, 1, UV_TV_SH_SAGE)

    # 5. Front Garden Pergola Canopy + 'CA PHE SAN VUON' Signboard + 2 Garden Patio Parasols!
    add_solid_sloped_slab_z(bm, -5.75, 5.75, 2.75, 5.20, 3.30, 1.60, 0.09, 3, UV_MAT_GREEN_CORR, 1, UV_TV_SH_SAGE)
    for px in (-5.50, 5.50):
        gc.bm_add_box_uv_g(bm, (px, 1.45, 5.05), (0.14, 2.60, 0.14), 4, UV_IND_TIRE, skip_bottom=True)
    add_sign_panel(bm, 0.0, 3.55, 5.28, 9.60, 1.30, 0.14, 2, UV_S4_CA_PHE, UV_S4_SW_TEAL, "Z", False)

    # 2 Conical Garden Patio Parasols & Cafe Tables on front garden terrace
    for ux in (-3.10, 3.10):
        gc.bm_add_box_uv_g(bm, (ux, 0.48, 3.85), (0.95, 0.64, 0.95), 3, UV_MAT_ZINC_CORR, skip_bottom=True)
        gc.bm_add_cyl_uv_g(bm, (ux, 1.38, 3.85), 0.04, 0.04, 2.38, axis_g="Y", segs=5, mat_idx=3, uv_box=UV_MAT_ZINC_CORR)
        gc.bm_add_cyl_uv_g(bm, (ux, 2.55, 3.85), 1.35, 0.06, 0.44, axis_g="Y", segs=6, mat_idx=2, uv_box=UV_S4_SW_TEAL)

    return gc.export_world_glb(
        "Kit_VN_Cafe_2F_Green", bm, [m_fres, m_tv, m_sign, m_roof, m_ind],
        os.path.join(BUILDINGS_DIR, "kit_vn_cafe_2f_green.glb"),
        orm_mat_map=ORM_MAP,
    )


def build_15_kit_vn_westbank_yard_office():
    """15. kit_vn_westbank_yard_office.glb (<=380 tris; W=14m, H=7.6m, D=10.5m).
    2F container-yard dispatch office + exterior steel stair + 'CANG CONTAINER BO TAY' board!
    """
    gc.clear_scene_safely()
    m_fcom = make_mat_facades_com(0.12)  # 0 (recessed horizontal office windows)
    m_port = make_mat_port(0.0)          # 1 (white/navy container-office accents)
    m_sign = make_mat_signs_km04(True)   # 2 (Row 2A CANG CONTAINER BO TAY)
    m_roof = make_mat_materials_roof()   # 3 (concrete pad & galvanized exterior steel stair)
    bm = bmesh.new()

    # 1. Yard Concrete Pad (14.0m W x 10.5m D)
    gc.bm_add_box_uv_g(bm, (0.0, 0.08, 0.0), (14.00, 0.16, 10.50), 3, UV_MAT_CONCRETE, skip_bottom=True)

    # 2. 2-Story Container-Yard Dispatch Office Block (W=11.0m, H=6.24m, D=8.8m, X=-1.35m, Y=0.16..6.40m)
    gc.bm_add_box_uv_g(
        bm, (-1.35, 3.28, -0.35), (11.00, 6.24, 8.80), 0,
        uv_front=UV_FCOM_OFFICE_2F, uv_back=UV_FCOM_OFFICE_2F,
        uv_left=UV_FCOM_OFFICE_2F, uv_right=UV_FCOM_OFFICE_2F,
        uv_top=UV_FCOM_OFFICE_2F, skip_bottom=True,
    )
    # Navy steel corner columns & overhanging ground entry rain hood
    gc.bm_add_box_uv_g(bm, (-1.35, 3.20, 4.45), (11.20, 0.28, 0.90), 1, UV_P3_CONT_NAVY)
    # Sloped corrugated metal roof rising to Y=7.60m!
    add_solid_sloped_slab_z(bm, -7.00, 4.35, 6.45, 4.40, 7.60, -4.95, 0.14, 3, UV_MAT_BLUE_CORR, 1, UV_P3_ALU_WHITE)

    # 3. Bold 'CANG CONTAINER BO TAY' Parapet Signboard on +Z Front!
    add_sign_panel(bm, -1.35, 6.72, 4.45, 10.20, 1.48, 0.14, 2, UV_S4_CANG_TAY, UV_S4_SW_NAVY, "Z", False)

    # 4. Exterior Galvanized Steel Staircase & Floor 2 Landing along +X Side (X=+4.2..+6.8m)!
    # Floor 2 upper landing deck at Y=3.25m, Z=-2.4..+0.4m
    gc.bm_add_box_uv_g(bm, (5.45, 3.25, -1.00), (2.40, 0.16, 2.80), 3, UV_MAT_ZINC_CORR)
    for lx in (4.35, 6.55):
        for lz in (-2.30, 0.30):
            add_lite_strut(bm, (lx, 0.16, lz), (lx, 4.25, lz), 0.12, 3, UV_MAT_ZINC_CORR)
    # Inclined flight stringers & handrails descending to ground at Z=+4.4m
    for sx in (4.65, 6.25):
        add_lite_strut(bm, (sx, 0.16, 4.35), (sx, 3.25, 0.30), 0.22, 3, UV_MAT_ZINC_CORR)
        add_lite_strut(bm, (sx, 1.15, 4.35), (sx, 4.25, 0.30), 0.08, 3, UV_MAT_ZINC_CORR)
    # Stepped stair tread box wedge + roof AC condenser & parapet rail
    add_solid_sloped_slab_z(bm, 4.65, 6.25, 0.30, 4.30, 3.25, 0.30, 0.24, 3, UV_MAT_ZINC_CORR, 3, UV_MAT_CONCRETE)
    gc.bm_add_box_uv_g(bm, (-4.20, 7.20, -2.80), (1.10, 0.76, 0.90), 1, UV_P3_ALU_WHITE, skip_bottom=True)
    for rx in (-6.65, 3.95):
        gc.bm_add_box_uv_g(bm, (rx, 3.28, 4.08), (0.34, 6.24, 0.28), 1, UV_P3_CONT_NAVY, skip_bottom=True)

    return gc.export_world_glb(
        "Kit_VN_Westbank_YardOffice", bm, [m_fcom, m_port, m_sign, m_roof],
        os.path.join(BUILDINGS_DIR, "kit_vn_westbank_yard_office.glb"),
        orm_mat_map=ORM_MAP,
    )


def build_16_kit_vn_port_office_2f_grey():
    """16. kit_vn_port_office_2f_grey.glb (<=420 tris; W=24m, H=8.2m, D=11.5m).
    Long 2F grey-white West-Bank port office block w/ horizontal recessed window strips & rooftop AC condensers (Stop 31 SE).
    """
    gc.clear_scene_safely()
    m_fcom = make_mat_facades_com(0.14)  # 0 (horizontal grey-white recessed office window strips!)
    m_port = make_mat_port(0.0)          # 1 (crisp white trim & AC housings)
    m_roof = make_mat_materials_roof()   # 2 (concrete plinth & trim)
    bm = bmesh.new()

    # 1. Ground Concrete Plinth (24.0m W x 11.5m D)
    gc.bm_add_box_uv_g(bm, (0.0, 0.14, 0.0), (24.00, 0.28, 11.50), 2, UV_MAT_CONCRETE, skip_bottom=True)

    # 2. Long 2-Story Grey-White Port Office Block (2 clean 11.8m bays side-by-side -> crisp window aspect!)
    for bx in (-5.90, 5.90):
        gc.bm_add_box_uv_g(
            bm, (bx, 3.84, -0.30), (11.80, 7.12, 10.40), 0,
            uv_front=UV_FCOM_OFFICE_2F, uv_back=UV_FCOM_OFFICE_2F,
            uv_left=UV_FCOM_OFFICE_2F, uv_right=UV_FCOM_OFFICE_2F,
            uv_top=UV_FCOM_OFFICE_2F, skip_bottom=True,
        )
    # Continuous projecting horizontal concrete sunshade eyebrows along Floor 1, Floor 2 & Roof Parapet!
    for sy in (3.75, 7.38):
        gc.bm_add_box_uv_g(bm, (0.0, sy, 5.15), (23.90, 0.26, 0.65), 1, UV_P3_ALU_WHITE)
    # Central entrance portico canopy on +Z
    gc.bm_add_box_uv_g(bm, (0.0, 3.65, 5.30), (5.80, 0.34, 1.35), 1, UV_P3_ALU_WHITE)
    for px in (-2.60, 2.60):
        gc.bm_add_box_uv_g(bm, (px, 1.95, 5.55), (0.34, 3.36, 0.34), 1, UV_P3_ALU_WHITE, skip_bottom=True)

    # 3. Rooftop Parapet Wall + 4 Rooftop HVAC/AC Condenser Units & Vertical Structural Pilasters (Y = 8.20m!)
    gc.bm_add_box_uv_g(bm, (0.0, 7.62, -0.30), (23.70, 0.44, 10.50), 1, UV_P3_HR_CONC, skip_bottom=True)
    for px in (-11.78, -5.90, 0.0, 5.90, 11.78):
        gc.bm_add_box_uv_g(bm, (px, 3.86, 4.98), (0.44, 7.16, 0.28), 1, UV_P3_ALU_WHITE, skip_bottom=True)
    for ax in (-8.4, -3.2, 3.2, 8.4):
        gc.bm_add_box_uv_g(bm, (ax, 7.80, -0.80), (1.35, 0.80, 1.05), 1, UV_P3_ALU_WHITE, skip_bottom=True)

    return gc.export_world_glb(
        "Kit_VN_PortOffice_2F_Grey", bm, [m_fcom, m_port, m_roof],
        os.path.join(BUILDINGS_DIR, "kit_vn_port_office_2f_grey.glb"),
        orm_mat_map=ORM_MAP,
    )


def build_17_kit_vn_eastbank_warehouse_teal():
    """17. kit_vn_eastbank_warehouse_teal.glb (<=380 tris; W=28m, H=10.2m, D=16.5m).
    Turquoise corrugated-steel East-Bank port warehouse w/ skylight ridge & dock shutters (Stop 35 SE).
    """
    gc.clear_scene_safely()
    m_br = make_mat_bridge_river()      # 0 (BL upper turquoise corrugated steel!)
    m_port = make_mat_port(0.0)         # 1 (rolling dock shutters & white skylight frame)
    m_roof = make_mat_materials_roof()  # 2 (concrete apron & galvanized gable roof)
    bm = bmesh.new()

    # 1. Raised Concrete Loading Platform (28.0m W x 16.5m D, H=0.70m)
    gc.bm_add_box_uv_g(bm, (0.0, 0.35, 0.0), (28.00, 0.70, 16.50), 2, UV_MAT_CONCRETE, skip_bottom=True)

    # 2. Main Turquoise Corrugated-Steel Warehouse Hall (W=27.6m, H=6.75m, D=15.0m, Y=0.70..7.45m)
    gc.bm_add_box_uv_g(
        bm, (0.0, 4.075, -0.40), (27.60, 6.75, 15.00), 0,
        uv_front=UV_BR_TEAL_CORR, uv_back=UV_BR_TEAL_CORR,
        uv_left=UV_BR_TEAL_CORR, uv_right=UV_BR_TEAL_CORR,
        uv_top=UV_BR_TEAL_CORR, skip_bottom=True,
    )
    # 3 Recessed Metal Rolling Truck Dock Shutters + Rain Hoods + Vertical Steel Pilasters along +Z Front!
    for dx in (-8.40, 0.0, 8.40):
        gc.bm_add_box_uv_g(bm, (dx, 2.75, 7.14), (4.60, 4.10, 0.14), 1, UV_P3_WH_SHUTTER, skip_bottom=True)
        gc.bm_add_box_uv_g(bm, (dx, 5.05, 7.65), (5.20, 0.20, 1.20), 2, UV_MAT_ZINC_CORR)
    for px in (-13.68, -4.55, 4.55, 13.68):
        gc.bm_add_box_uv_g(bm, (px, 4.08, 7.18), (0.42, 6.76, 0.30), 2, UV_MAT_ZINC_CORR, skip_bottom=True)

    # 3. Pitched Galvanized Corrugated Gable Roof + Raised Translucent Skylight Ridge Monitor (Y=7.45..10.20m!)
    add_pitched_gable_roof(
        bm, 0.0, -0.40, 27.60, 15.10, 7.45, 2.05, 0.35, 0.45,
        2, UV_MAT_ZINC_CORR, 0, UV_BR_TEAL_CORR, thick=0.14
    )
    gc.bm_add_box_uv_g(bm, (0.0, 9.78, -0.40), (20.40, 0.84, 2.40), 1, UV_P3_ALU_WHITE, skip_bottom=True)

    return gc.export_world_glb(
        "Kit_VN_Eastbank_WarehouseTeal", bm, [m_br, m_port, m_roof],
        os.path.join(BUILDINGS_DIR, "kit_vn_eastbank_warehouse_teal.glb"),
        orm_mat_map=ORM_MAP,
    )


def build_18_kit_vn_eastbank_ochre_compound():
    """18. kit_vn_eastbank_ochre_compound.glb (<=400 tris; W=24m, H=7.5m, D=16.0m).
    Ochre-yellow concrete-coped perimeter compound wall + gatehouse + inner shed (Stop 35 SE).
    """
    gc.clear_scene_safely()
    m_br = make_mat_bridge_river()      # 0 (BL lower ochre-yellow coped stucco!)
    m_ind = make_mat_industrial()       # 1 (iron gate & guardhouse window)
    m_roof = make_mat_materials_roof()  # 2 (concrete yard, clay gatehouse roof, zinc inner shed roof)
    bm = bmesh.new()

    # 1. Compound Yard Slab (24.0m W x 16.0m D)
    gc.bm_add_box_uv_g(bm, (0.0, 0.06, 0.0), (24.00, 0.12, 16.00), 2, UV_MAT_CONCRETE, skip_bottom=True)

    # 2. Ochre-Yellow Concrete-Coped Perimeter Wall wrapping compound (H=2.65m, open front driveway!)
    # Front-Left & Front-Right wall segments flanking 6.0m gate opening
    gc.bm_add_box_uv_g(bm, (-7.50, 1.44, 7.82), (9.00, 2.64, 0.32), 0, UV_BR_OCHRE_COPED, skip_bottom=True)
    gc.bm_add_box_uv_g(bm, (7.50, 1.44, 7.82), (9.00, 2.64, 0.32), 0, UV_BR_OCHRE_COPED, skip_bottom=True)
    # Left, Right & Rear compound walls
    for sx in (-11.84, 11.84):
        gc.bm_add_box_uv_g(bm, (sx, 1.44, 0.0), (0.32, 2.64, 15.90), 0, UV_BR_OCHRE_COPED, skip_bottom=True)
    gc.bm_add_box_uv_g(bm, (0.0, 1.44, -7.84), (23.90, 2.64, 0.32), 0, UV_BR_OCHRE_COPED, skip_bottom=True)
    # Square ochre gate pillars & dark iron sliding compound gate
    for gx in (-3.00, 3.00):
        gc.bm_add_box_uv_g(bm, (gx, 1.62, 7.82), (0.58, 3.00, 0.58), 0, UV_BR_OCHRE_WALL, skip_bottom=True)
        gc.bm_add_box_uv_g(bm, (gx, 3.20, 7.82), (0.68, 0.16, 0.68), 2, UV_MAT_CONCRETE)
    gc.bm_add_box_uv_g(bm, (-1.10, 1.24, 7.56), (3.60, 2.24, 0.10), 1, UV_IND_MESH, skip_bottom=True)

    # 3. Ochre Security Gatehouse Booth beside driveway (X=-5.4m, Z=+5.6m)
    gc.bm_add_box_uv_g(bm, (-5.40, 1.56, 5.65), (3.40, 2.88, 3.20), 0, UV_BR_OCHRE_WALL, skip_bottom=True)
    gc.bm_add_box_uv_g(bm, (-5.40, 1.85, 7.28), (1.80, 1.10, 0.08), 1, UV_IND_GLASS_TOP)
    add_hip_roof(bm, -5.40, 5.65, 3.40, 3.20, 3.00, 1.05, 0.30, 2, UV_MAT_CLAY_TILE, 0, UV_BR_OCHRE_WALL)

    # 4. Inner Ochre-Walled Industrial Shed set back inside compound (Y up to 7.50m!)
    gc.bm_add_box_uv_g(bm, (1.60, 2.86, -3.20), (17.20, 5.48, 8.20), 0, UV_BR_OCHRE_WALL, skip_bottom=True)
    add_pitched_gable_roof(
        bm, 1.60, -3.20, 17.40, 8.30, 5.60, 1.88, 0.30, 0.35,
        2, UV_MAT_ZINC_CORR, 0, UV_BR_OCHRE_WALL, thick=0.14
    )

    return gc.export_world_glb(
        "Kit_VN_Eastbank_OchreCompound", bm, [m_br, m_ind, m_roof],
        os.path.join(BUILDINGS_DIR, "kit_vn_eastbank_ochre_compound.glb"),
        orm_mat_map=ORM_MAP,
    )


def build_19_kit_vn_eastbank_port_shed():
    """19. kit_vn_eastbank_port_shed.glb (<=380 tris; W=26m, H=9.4m, D=15.0m).
    Open-truss East-Bank freight shed w/ loading apron & 'CANG HANG HOA BO DONG' fascia!
    """
    gc.clear_scene_safely()
    m_port = make_mat_port(0.0)         # 0 (grey rear corrugated wall & cargo crates)
    m_sign = make_mat_signs_km04(True)  # 1 (Row 2B CANG HANG HOA BO DONG)
    m_roof = make_mat_materials_roof()  # 2 (concrete apron, steel columns & zinc gable roof)
    bm = bmesh.new()

    # 1. Concrete Freight Loading Apron (26.0m W x 15.0m D, H=0.56m)
    gc.bm_add_box_uv_g(bm, (0.0, 0.28, 0.0), (26.00, 0.56, 15.00), 2, UV_MAT_CONCRETE, skip_bottom=True)

    # 2. Open-Sided Structural Steel Columns (5 front + 5 rear) + Enclosed Rear Wall
    gc.bm_add_box_uv_g(bm, (0.0, 3.60, -7.05), (25.60, 6.08, 0.28), 0, UV_P3_WH_GREY, skip_bottom=True)
    for cx in (-12.50, -6.25, 0.0, 6.25, 12.50):
        gc.bm_add_box_uv_g(bm, (cx, 3.60, 6.60), (0.36, 6.08, 0.36), 2, UV_MAT_ZINC_CORR, skip_bottom=True)
        gc.bm_add_box_uv_g(bm, (cx, 3.60, -6.70), (0.36, 6.08, 0.36), 2, UV_MAT_ZINC_CORR, skip_bottom=True)
        # Exposed steel horizontal roof tie-truss chord spanning depth!
        add_lite_strut(bm, (cx, 6.50, -6.70), (cx, 6.50, 6.60), 0.26, 2, UV_MAT_ZINC_CORR)

    # 3. Wide Pitched Corrugated Steel Freight Roof (Y=6.65..9.40m!) + 'CANG HANG HOA BO DONG' Fascia!
    add_pitched_gable_roof(
        bm, 0.0, 0.0, 25.80, 14.20, 6.65, 2.72, 0.40, 0.45,
        2, UV_MAT_ZINC_CORR, 0, UV_P3_WH_WHITE, thick=0.14
    )
    add_sign_panel(bm, 0.0, 6.45, 7.22, 14.80, 1.65, 0.16, 1, UV_S4_CANG_DONG, UV_S4_SW_NAVY, "Z", False)

    # 4. Stacked Port Cargo Crates & Unbranded 20ft Cargo Box sheltered inside open freight shed!
    gc.bm_add_box_uv_g(bm, (-7.40, 1.86, -1.80), (6.05, 2.60, 2.44), 0, UV_P3_CONT_NAVY, skip_bottom=True)
    gc.bm_add_box_uv_g(bm, (5.20, 1.65, -2.40), (4.20, 2.18, 3.20), 0, UV_P3_CONT_RUST, skip_bottom=True)

    return gc.export_world_glb(
        "Kit_VN_Eastbank_PortShed", bm, [m_port, m_sign, m_roof],
        os.path.join(BUILDINGS_DIR, "kit_vn_eastbank_port_shed.glb"),
        orm_mat_map=ORM_MAP,
    )


def build_20_kit_vn_river_seawall_wharf():
    """20. kit_vn_river_seawall_wharf.glb (<=220 tris; D=40.0m along Z, W=8.5m along X, Y=-1.0..+2.1m!).
    40m-long concrete riverbank quay/seawall pier apron w/ rubber marine fenders & mooring bollards!
    Seats cleanly into river mud at Y=-1.0m and rises to wharf deck Y=+1.90m (3.7m at water_y=1.8m)
    with mooring bollards topping out at Y=+2.10m!
    """
    gc.clear_scene_safely()
    m_br = make_mat_bridge_river()  # 0 (weathered river concrete w/ waterline moss)
    m_ind = make_mat_industrial()   # 1 (black rubber marine dock fenders & iron bollards)
    bm = bmesh.new()

    # 1. Main Concrete Seawall Quay Apron (W=8.50m X [-4.25..+4.25], D=40.0m Z [-20..+20], Y=-1.00..+1.90m!)
    gc.bm_add_box_uv_g(
        bm, (0.0, 0.45, 0.0), (8.50, 2.90, 40.00), 0,
        uv_front=UV_BR_CONC_FULL, uv_back=UV_BR_CONC_FULL,
        uv_left=UV_BR_CONC_FULL, uv_right=UV_BR_CONC_FULL,
        uv_top=UV_BR_CONC_CLEAN, skip_bottom=True,
    )
    # Concrete quay edge safety curb along river face (+X = +4.08m, Y=+1.90..+2.04m)
    gc.bm_add_box_uv_g(bm, (4.06, 1.97, 0.0), (0.34, 0.14, 40.00), 0, UV_BR_CONC_CLEAN, skip_bottom=True)

    # 2. 5 Heavy Black Rubber Marine Dock Fenders along River Face (+X = +4.25m, Y=-0.10..+1.65m)
    for fi in range(5):
        fz = -16.0 + fi * 8.0
        gc.bm_add_box_uv_g(bm, (4.26, 0.78, fz), (0.30, 1.75, 0.90), 1, UV_IND_TIRE)

    # 3. 5 Cast-Iron Marine Mooring Bollards along Quay Edge (Y=+1.90..+2.10m -> exact top Y=+2.10m!)
    for bi in range(5):
        bz = -16.0 + bi * 8.0
        gc.bm_add_cyl_uv_g(bm, (3.55, 2.00, bz), 0.18, 0.22, 0.20, axis_g="Y", segs=6, mat_idx=1, uv_box=UV_IND_TIRE)

    return gc.export_world_glb(
        "Kit_VN_River_SeawallWharf", bm, [m_br, m_ind],
        os.path.join(BUILDINGS_DIR, "kit_vn_river_seawall_wharf.glb"),
        orm_mat_map=ORM_MAP,
    )


# ===========================================================================
# C. 1 STAGE-4 FOLIAGE GROVE (assets/world_vn/foliage/)
# ===========================================================================

def build_21_kit_vn_riverbank_treeline_grove():
    """21. kit_vn_riverbank_treeline_grove.glb (<=320 tris, alphaMode=MASK, doubleSided=true).
    Fused 4-tree tropical riverbank banyan/willow grove (W=26m, H=12.5m, D=16m).
    """
    gc.clear_scene_safely()
    m_bark = make_mat_foliage_bark()  # 0
    m_fol = make_mat_foliage_mask()   # 1
    bm = bmesh.new()

    # 1. Four Sturdy Tropical Riverbank Trunks across W=26m x D=16m (vertical base segments -> exact Y=0.000!)
    trunks = [
        # Center-left tall riverbank banyan (H=12.5m)
        ([(-3.2, 0.0, -1.2), (-3.2, 3.4, -1.2), (-3.3, 7.2, -0.8)], [0.52, 0.36, 0.20]),
        # Center-right riverbank banyan (H=11.6m)
        ([(3.8, 0.0, 1.4), (3.8, 3.2, 1.4), (3.9, 6.6, 1.0)], [0.48, 0.34, 0.18]),
        # Outer-left weeping willow/shade tree (H=9.8m)
        ([(-9.4, 0.0, 1.8), (-9.4, 2.8, 1.8), (-9.9, 5.4, 2.2)], [0.40, 0.28, 0.16]),
        # Outer-right riverbank shade tree (H=9.4m)
        ([(9.6, 0.0, -2.0), (9.6, 2.6, -2.0), (10.1, 5.2, -2.4)], [0.38, 0.26, 0.16]),
    ]
    for pts, rads in trunks:
        gc.bm_add_tube_uv_g(bm, pts, rads, segs=5, mat_idx=0, uv_box=UV_BARK_SHADE, cap=False)

    # 2. 26 Lush Overlapping Volumetric Domed Tropical Canopy Bouquets (26 x 8 = 208 tris -> total 288 <= 320!)
    clusters = [
        # Lush low riverbank undergrowth / overhanging willow-banyan skirt (Y=2.6..4.2m)
        ((-9.8, 3.0, 3.4), 3.6, 2.9, 15, 14, UV_FOL_LEAF_A),
        ((-5.0, 2.9, 4.8), 3.8, 3.0, 62, 12, UV_FOL_LEAF_B),
        ((0.4, 3.0, 5.0), 3.9, 3.0, 108, 14, UV_FOL_LEAF_A),
        ((5.8, 2.9, 4.4), 3.7, 2.9, 154, 12, UV_FOL_LEAF_B),
        ((9.8, 3.1, 0.6), 3.5, 2.9, 202, 14, UV_FOL_LEAF_A),
        ((9.2, 3.0, -4.0), 3.6, 3.0, 248, 12, UV_FOL_LEAF_B),
        ((3.2, 2.9, -4.8), 3.8, 3.0, 294, 14, UV_FOL_LEAF_A),
        ((-3.4, 3.0, -4.6), 3.8, 3.0, 338, 12, UV_FOL_LEAF_B),
        ((-9.4, 3.0, -2.8), 3.6, 2.9, 28, 14, UV_FOL_LEAF_A),
        # Dense mid-level spreading canopy fusing all 4 riverbank trees into a lush tropical treeline (Y=5.6..7.6m)
        ((-8.8, 5.8, 1.6), 4.0, 3.3, 44, 10, UV_FOL_LEAF_B),
        ((-4.8, 6.2, 2.2), 4.3, 3.4, 88, 12, UV_FOL_LEAF_A),
        ((-0.4, 6.4, 2.4), 4.4, 3.5, 134, 10, UV_FOL_LEAF_B),
        ((4.4, 6.3, 2.0), 4.2, 3.4, 178, 12, UV_FOL_LEAF_A),
        ((8.8, 5.7, -1.4), 3.9, 3.2, 224, 10, UV_FOL_LEAF_B),
        ((4.8, 6.2, -2.4), 4.2, 3.4, 268, 12, UV_FOL_LEAF_A),
        ((0.0, 6.5, -2.6), 4.4, 3.5, 312, 10, UV_FOL_LEAF_B),
        ((-4.8, 6.3, -2.2), 4.2, 3.4, 355, 12, UV_FOL_LEAF_A),
        # Upper billowing tropical crowns rising smoothly to H=12.6m!
        ((-7.2, 8.2, 0.8), 3.5, 2.9, 25, 8, UV_FOL_LEAF_A),
        ((-3.2, 9.2, -0.4), 4.1, 3.3, 72, 8, UV_FOL_LEAF_B),
        ((1.2, 8.8, 0.6), 4.0, 3.2, 128, 10, UV_FOL_LEAF_A),
        ((4.2, 9.0, 1.0), 3.9, 3.1, 184, 8, UV_FOL_LEAF_B),
        ((7.8, 7.8, -1.6), 3.4, 2.8, 236, 10, UV_FOL_LEAF_A),
        ((-3.0, 10.9, -0.8), 3.2, 2.3, 52, 6, UV_FOL_LEAF_A),
        ((3.6, 10.3, 1.2), 3.1, 2.2, 165, 6, UV_FOL_LEAF_B),
        ((-0.2, 10.1, -0.6), 3.3, 2.3, 280, 6, UV_FOL_LEAF_A),
        ((-3.2, 7.8, 2.0), 3.5, 2.8, 210, 10, UV_FOL_LEAF_B),
    ]
    for c_pos, rw, rh, yaw, tilt, uv_c in clusters:
        add_domed_leaf_cluster(bm, c_pos, rw, rh, yaw, tilt, 1, uv_c)

    return gc.export_world_glb(
        "Kit_VN_Riverbank_TreelineGrove", bm, [m_bark, m_fol],
        os.path.join(FOLIAGE_DIR, "kit_vn_riverbank_treeline_grove.glb"),
        foliage_mask_mats={"mat_foliage_mask": 0.45},
    )


# ===========================================================================
# D. 6 STAGE-4 BRIDGE / RIVER / HIGHWAY PROPS (assets/world_vn/props/)
# ===========================================================================

def build_22_prop_vn_highmast_floodlight():
    """22. prop_vn_highmast_floodlight.glb (<=260 tris; H=22.0m, mat_lamp_emissive).
    22.0m-tall tapered galvanized highway high-mast pole with hexagonal 6-floodlight halo crown (Stop 27 & 36).
    """
    gc.clear_scene_safely()
    m_roof = make_mat_materials_roof()  # 0 (concrete footing & galvanized steel mast/ring)
    m_led = make_mat_lamp_emissive()    # 1 (6 glowing floodlight faces)
    bm = bmesh.new()

    # 1. Concrete Footing Plinth & Tall Tapered 8-Sided Galvanized Pole (Y=0.0..21.5m)
    gc.bm_add_box_uv_g(bm, (0.0, 0.28, 0.0), (0.86, 0.56, 0.86), 0, UV_MAT_CONCRETE, skip_bottom=True)
    gc.bm_add_cyl_uv_g(bm, (0.0, 11.00, 0.0), 0.28, 0.11, 21.00, axis_g="Y", segs=8, mat_idx=0, uv_box=UV_MAT_ZINC_CORR)

    # 2. Hexagonal 6-Floodlight Halo Ring Crown at Y=21.0m (R=1.18m)
    r_ring = 1.18
    y_ring = 21.00
    pts_hex = [(r_ring * math.cos(i * math.pi / 3.0), y_ring, r_ring * math.sin(i * math.pi / 3.0)) for i in range(6)]
    for i in range(6):
        add_lite_strut(bm, pts_hex[i], pts_hex[(i + 1) % 6], 0.09, 0, UV_MAT_ZINC_CORR)
        if i % 2 == 0:
            add_lite_strut(bm, (0.0, y_ring, 0.0), pts_hex[i], 0.08, 0, UV_MAT_ZINC_CORR)
        # Floodlight housing + glowing emissive bottom lens on each of the 6 vertices!
        fx, fy, fz = pts_hex[i]
        gc.bm_add_box_uv_g(bm, (fx * 1.12, fy + 0.06, fz * 1.12), (0.48, 0.18, 0.36), 0, UV_MAT_ZINC_CORR)
        gc.bm_add_box_uv_g(bm, (fx * 1.12, fy - 0.05, fz * 1.12), (0.38, 0.05, 0.28), 1, (0.0, 0.0, 1.0, 1.0))

    # Slim lightning finial atop mast reaching Y=22.00m exact!
    add_lite_strut(bm, (0.0, 21.45, 0.0), (0.0, 22.00, 0.0), 0.07, 0, UV_MAT_ZINC_CORR)

    return gc.export_world_glb(
        "Prop_VN_Highmast_Floodlight", bm, [m_roof, m_led],
        os.path.join(PROPS_DIR, "prop_vn_highmast_floodlight.glb"),
        orm_mat_map=ORM_MAP,
    )


def build_23_prop_vn_bridge_lamp_single():
    """23. prop_vn_bridge_lamp_single.glb (<=160 tris; H=10.5m, arm along -X, mat_lamp_emissive).
    10.5m curved single-arm galvanized bridge streetlamp (Cau Song Dong Nai deck lighting).
    """
    gc.clear_scene_safely()
    m_roof = make_mat_materials_roof()  # 0 (galvanized steel mast)
    m_led = make_mat_lamp_emissive()    # 1 (cobra-head LED lens)
    bm = bmesh.new()

    # Galvanized steel flange mounting base flush at Y=0.00m
    gc.bm_add_box_uv_g(bm, (0.0, 0.07, 0.0), (0.38, 0.14, 0.38), 0, UV_MAT_ZINC_CORR, skip_bottom=True)

    # Smoothly curved tapered galvanized bridge lamp mast (H=10.50m, arm extending cleanly along -X!)
    pole_pts = [
        (0.00, 0.14, 0.0),
        (0.00, 5.20, 0.0),
        (0.00, 8.60, 0.0),
        (-0.28, 9.65, 0.0),
        (-1.10, 10.30, 0.0),
        (-2.25, 10.48, 0.0),
    ]
    pole_r = [0.115, 0.088, 0.068, 0.056, 0.046, 0.036]
    gc.bm_add_tube_uv_g(bm, pole_pts, pole_r, segs=6, mat_idx=0, uv_box=UV_MAT_ZINC_CORR)

    # Sleek LED cobra-head luminaire housing + glowing bottom lens
    gc.bm_add_box_uv_g(bm, (-2.50, 10.44, 0.0), (0.68, 0.12, 0.26), 0, UV_MAT_ZINC_CORR)
    gc.bm_add_box_uv_g(bm, (-2.50, 10.36, 0.0), (0.54, 0.04, 0.18), 1, (0.0, 0.0, 1.0, 1.0))

    return gc.export_world_glb(
        "Prop_VN_BridgeLamp_Single", bm, [m_roof, m_led],
        os.path.join(PROPS_DIR, "prop_vn_bridge_lamp_single.glb"),
        orm_mat_map=ORM_MAP,
    )


def build_24_prop_vn_bridge_camera_arm():
    """24. prop_vn_bridge_camera_arm.glb (<=200 tris; H=8.2m, arm along -X).
    8.2m cantilevered traffic-camera & loudspeaker pole!
    """
    gc.clear_scene_safely()
    m_roof = make_mat_materials_roof()  # 0 (galvanized pole & arm)
    m_port = make_mat_port(0.0)         # 1 (white camera housings & loudspeaker horns)
    m_ind = make_mat_industrial()       # 2 (dark camera lenses & cabinet trim)
    bm = bmesh.new()

    # 1. Concrete Collar + Galvanized Vertical Mast (Y=0.0..8.20m) + Equipment Control Box
    gc.bm_add_box_uv_g(bm, (0.0, 0.22, 0.0), (0.48, 0.44, 0.48), 0, UV_MAT_CONCRETE, skip_bottom=True)
    gc.bm_add_cyl_uv_g(bm, (0.0, 4.30, 0.0), 0.12, 0.08, 7.80, axis_g="Y", segs=6, mat_idx=0, uv_box=UV_MAT_ZINC_CORR)
    gc.bm_add_box_uv_g(bm, (0.26, 2.35, 0.0), (0.34, 0.68, 0.46), 1, UV_P3_ALU_WHITE)

    # 2. Cantilevered Horizontal Camera Arm extending along -X (X=0.0..-4.65m at Y=7.35m) + Diagonal Brace!
    add_lite_strut(bm, (0.0, 7.35, 0.0), (-4.65, 7.35, 0.0), 0.14, 0, UV_MAT_ZINC_CORR)
    add_lite_strut(bm, (0.0, 6.10, 0.0), (-2.10, 7.35, 0.0), 0.09, 0, UV_MAT_ZINC_CORR)

    # 3. 2 Highway Traffic-Enforcement Cameras mounted along -X Arm + 2 Roadside Horn Loudspeakers at Y=8.05m!
    for cx in (-2.55, -4.25):
        gc.bm_add_box_uv_g(bm, (cx, 7.62, 0.0), (0.28, 0.24, 0.56), 1, UV_P3_ALU_WHITE)
        gc.bm_add_box_uv_g(bm, (cx, 7.62, 0.30), (0.20, 0.16, 0.08), 2, UV_IND_TIRE)
    # Twin flared white roadside loudspeakers (`loa phat thanh`) near pole apex
    for sz in (-0.34, 0.34):
        gc.bm_add_cyl_uv_g(bm, (-0.10, 7.98, sz), 0.08, 0.22, 0.42, axis_g="Z", segs=6, mat_idx=1, uv_box=UV_P3_ALU_WHITE)

    return gc.export_world_glb(
        "Prop_VN_BridgeCamera_Arm", bm, [m_roof, m_port, m_ind],
        os.path.join(PROPS_DIR, "prop_vn_bridge_camera_arm.glb"),
        orm_mat_map=ORM_MAP,
    )


def build_25_prop_vn_twin_billboard_eastbank():
    """25. prop_vn_twin_billboard_eastbank.glb (<=340 tris; W=23.0m, H=17.5m, D=2.2m).
    Iconic side-by-side twin steel-column highway billboards displaying 'CHAO MUNG DEN TP. BIEN HOA'
    left & 'LAI XE AN TOAN' right from vn_km04_signs_props Row 4, front-facing +Z!
    """
    gc.clear_scene_safely()
    m_sign = make_mat_signs_km04(True)  # 0 (Row 4A & 4B neutral Bien Hoa / Road Safety billboards!)
    m_roof = make_mat_materials_roof()  # 1 (concrete footings & galvanized floodlight brackets)
    m_led = make_mat_lamp_emissive()    # 2 (overhead billboard floodlights)
    bm = bmesh.new()

    # 1. Twin Concrete Footings & Heavy Steel Monopole Columns at X = -5.85m & X = +5.85m (Y=0..11.2m)
    for cx in (-5.85, 5.85):
        gc.bm_add_box_uv_g(bm, (cx, 0.38, 0.0), (1.75, 0.76, 1.75), 1, UV_MAT_CONCRETE, skip_bottom=True)
        gc.bm_add_cyl_uv_g(bm, (cx, 5.95, 0.0), 0.48, 0.42, 10.40, axis_g="Y", segs=8, mat_idx=0, uv_box=UV_S4_SW_NAVY)
        gc.bm_add_box_uv_g(bm, (cx, 11.10, 0.0), (10.60, 0.24, 1.25), 1, UV_MAT_ZINC_CORR)

    # 2. Side-by-Side Twin Highway Billboard Panels (total W = 23.0m, Y = 11.22..17.02m!)
    # Left (-X): "CHAO MUNG DEN TP. BIEN HOA" (Row 4A); Right (+X): "LAI XE AN TOAN" (Row 4B)
    add_sign_panel(bm, -5.85, 14.12, 0.0, 11.30, 5.80, 0.52, 0, UV_S4_BB_BIENHOA, UV_S4_SW_NAVY, "Z", True)
    add_sign_panel(bm, 5.85, 14.12, 0.0, 11.30, 5.80, 0.52, 0, UV_S4_BB_SAFETY, UV_S4_SW_NAVY, "Z", True)

    # 3. Overhead Floodlight Bracket Arms & Emissive Floodlights (Z = +-1.10m -> D = 2.20m, Y = 17.50m!)
    for lz in (-1.00, 1.00):
        for lx in (-8.6, -3.1, 3.1, 8.6):
            gc.bm_add_box_uv_g(bm, (lx, 17.34, lz * 0.50), (0.08, 0.08, 1.00), 1, UV_MAT_ZINC_CORR)
            gc.bm_add_box_uv_g(bm, (lx, 17.42, lz), (0.44, 0.16, 0.20), 2, (0.0, 0.0, 1.0, 1.0))

    return gc.export_world_glb(
        "Prop_VN_TwinBillboard_Eastbank", bm, [m_sign, m_roof, m_led],
        os.path.join(PROPS_DIR, "prop_vn_twin_billboard_eastbank.glb"),
        orm_mat_map=ORM_MAP,
    )


def build_26_prop_vn_river_buoy_marker():
    """26. prop_vn_river_buoy_marker.glb (<=140 tris; H=4.8m, Y=0 at waterline).
    4.8m red-white vertical-striped river channel navigation buoy + top beacon cage!
    """
    gc.clear_scene_safely()
    m_sign = make_mat_signs_km04(False)  # 0 (Row 5B red-white buoy vertical stripes!)
    m_led = make_mat_lamp_emissive()     # 1 (top solar navigation beacon lantern)
    bm = bmesh.new()

    # 1. Wide Cylindrical Steel Float Hull seated flush at waterline Y=0.0..1.15m (segs=8 -> 28 tris)
    gc.bm_add_cyl_uv_g(bm, (0.0, 0.575, 0.0), 1.02, 1.02, 1.15, axis_g="Y", segs=8, mat_idx=0, uv_box=UV_S4_BUOY_STRIPES)
    # Conical shoulder collar Y=1.15..1.65m (28 tris)
    gc.bm_add_cyl_uv_g(bm, (0.0, 1.40, 0.0), 1.02, 0.46, 0.50, axis_g="Y", segs=8, mat_idx=0, uv_box=UV_S4_BUOY_STRIPES)

    # 2. 4-Legged Open Lattice Navigation Beacon Cage (Y=1.60..4.35m -> 4 x 6 = 24 tris!)
    for sx in (-1.0, 1.0):
        for sz in (-1.0, 1.0):
            add_lite_strut(bm, (sx * 0.42, 1.60, sz * 0.42), (sx * 0.18, 4.35, sz * 0.18), 0.08, 0, UV_S4_SW_CURB_R)
    # Mid & top daymark frame bands + solar navigation beacon lantern reaching Y=4.80m!
    gc.bm_add_box_uv_g(bm, (0.0, 3.10, 0.0), (0.64, 0.24, 0.64), 0, UV_S4_SW_CURB_W)
    gc.bm_add_box_uv_g(bm, (0.0, 4.38, 0.0), (0.48, 0.14, 0.48), 0, UV_S4_SW_CURB_R)
    gc.bm_add_box_uv_g(bm, (0.0, 4.62, 0.0), (0.28, 0.36, 0.28), 1, (0.0, 0.0, 1.0, 1.0))

    return gc.export_world_glb(
        "Prop_VN_RiverBuoy_Marker", bm, [m_sign, m_led],
        os.path.join(PROPS_DIR, "prop_vn_river_buoy_marker.glb"),
    )


def build_27_prop_vn_parked_chassis_flatbed():
    """27. prop_vn_parked_chassis_flatbed.glb (<=360 tris; W=2.6m, H=3.6m, D=14.2m).
    14.2m parked 40ft skeletal container flatbed trailer chassis + unbranded tractor cab!
    """
    gc.clear_scene_safely()
    m_port = make_mat_port(0.0)          # 0 (unbranded white tractor cab)
    m_br = make_mat_bridge_river()       # 1 (dark skeletal steel trailer chassis & orange cab trim)
    m_ind = make_mat_industrial()        # 2 (windshield glass & 10 rubber wheels)
    m_sign = make_mat_signs_km04(False)  # 3 (headlights, tail lights & amber side marker)
    bm = bmesh.new()

    # Exact envelope: W=2.60m, H=3.60m, D=14.20m (Z in [-7.10..+7.10], front +Z, flush at Y=0.00m!)
    # 1. Unbranded White & Orange Forward-Control Tractor Cab (Z=+4.45..+7.05m, Y=0.70..3.15m)
    gc.bm_add_box_uv_g(bm, (0.0, 1.92, 5.75), (2.46, 2.44, 2.55), 0, UV_P3_ALU_WHITE, skip_bottom=True)
    gc.bm_add_box_uv_g(bm, (0.0, 0.86, 6.96), (2.50, 0.42, 0.24), 1, UV_BR_ORANGE_CLEAN, skip_bottom=True)
    # Aerodynamic roof wind fairing reaching Y=3.60m!
    add_solid_sloped_slab_z(bm, -1.14, 1.14, 3.16, 6.80, 3.60, 4.70, 0.12, 0, UV_P3_ALU_WHITE, 1, UV_BR_ORANGE_CLEAN)
    # Dark windshield, grille & side mirrors (total W=2.60m!)
    gc.bm_add_quad_g(bm, (-1.10, 2.04, 7.06), (1.10, 2.04, 7.06), (1.10, 2.96, 7.06), (-1.10, 2.96, 7.06), UV_IND_GLASS_TOP, 2)
    gc.bm_add_quad_g(bm, (-0.93, 1.21, 7.06), (0.93, 1.21, 7.06), (0.93, 1.87, 7.06), (-0.93, 1.87, 7.06), UV_IND_MESH, 2)
    for sx in (-1.26, 1.26):
        gc.bm_add_box_uv_g(bm, (sx, 2.45, 6.76), (0.08, 0.44, 0.18), 2, UV_IND_TIRE, skip_bottom=True)

    # 2. 40ft Skeletal Container Flatbed Semi-Trailer Chassis (Z=-7.10..+4.75m, Y=1.05..1.42m!)
    # Twin longitudinal main I-beams (X=+-0.66m) leaving iconic hollow skeletal frame!
    for ix in (-0.66, 0.66):
        gc.bm_add_box_uv_g(bm, (ix, 1.24, -1.18), (0.24, 0.36, 11.82), 1, UV_BR_BARGE_HULL, skip_bottom=True)
    # 3 transverse container twist-lock bolsters (front, mid, rear) + rear safety underrun bar
    for bz in (-6.92, -1.20, 4.30):
        gc.bm_add_box_uv_g(bm, (0.0, 1.28, bz), (2.46, 0.26, 0.36), 1, UV_BR_BARGE_HULL, skip_bottom=True)
    gc.bm_add_box_uv_g(bm, (0.0, 0.80, -7.02), (2.40, 0.24, 0.14), 3, UV_S4_SW_YELLOW, skip_bottom=True)
    # Retracted trailer landing gear legs
    gc.bm_add_box_uv_g(bm, (0.0, 0.68, 1.65), (1.60, 0.72, 0.18), 1, UV_BR_BARGE_HULL, skip_bottom=True)

    # 3. 10 Chunky 6-Sided Rubber Wheels (5 axles, flat bottom seated flush at Y=0.000!)
    wheel_cy = 0.50 * math.cos(math.pi / 6.0)
    for wx in (-1.08, 1.08):
        for wz in (5.80, 3.40, 2.05, -4.45, -5.85):
            gc.bm_add_cyl_uv_g(bm, (wx, wheel_cy, wz), 0.50, 0.50, 0.34, axis_g="X", segs=6, mat_idx=2, uv_box=UV_IND_TIRE)

    return gc.export_world_glb(
        "Prop_VN_ParkedChassis_Flatbed", bm, [m_port, m_br, m_ind, m_sign],
        os.path.join(PROPS_DIR, "prop_vn_parked_chassis_flatbed.glb"),
        orm_mat_map=ORM_MAP,
    )


# ===========================================================================
# RUNNER & CYCLES VISUAL QA CONTACT SHEETS (_staging/world_vn_qa/)
# ===========================================================================
def build_all_27_glbs():
    builders = [
        # 10 Heroes (assets/world_vn/heroes/)
        build_01_hero_dong_nai_bridge_pier,
        build_02_hero_bridge_dongnai_parapet_span,
        build_03_hero_bridge_abutment_wing,
        build_04_hero_bridge_entry_gantry,
        build_05_hero_westbank_twin_towers,
        build_06_hero_rtg_gantry_crane_orange,
        build_07_hero_port_jib_crane_yellow,
        build_08_hero_river_crane_barge,
        build_09_hero_river_tug_barge,
        build_10_hero_eastbank_port_colonnade,
        # 10 Buildings / Yards / Riverbank (assets/world_vn/buildings/)
        build_11_kit_vn_lube_parts_shop,
        build_12_kit_vn_tire_eatery_row_west,
        build_13_kit_vn_service_canopy_yellow,
        build_14_kit_vn_cafe_2f_green,
        build_15_kit_vn_westbank_yard_office,
        build_16_kit_vn_port_office_2f_grey,
        build_17_kit_vn_eastbank_warehouse_teal,
        build_18_kit_vn_eastbank_ochre_compound,
        build_19_kit_vn_eastbank_port_shed,
        build_20_kit_vn_river_seawall_wharf,
        # 1 Foliage (assets/world_vn/foliage/)
        build_21_kit_vn_riverbank_treeline_grove,
        # 6 Props (assets/world_vn/props/)
        build_22_prop_vn_highmast_floodlight,
        build_23_prop_vn_bridge_lamp_single,
        build_24_prop_vn_bridge_camera_arm,
        build_25_prop_vn_twin_billboard_eastbank,
        build_26_prop_vn_river_buoy_marker,
        build_27_prop_vn_parked_chassis_flatbed,
    ]
    print("=== BUILDING ALL 27 BRAND-FREE & POLITICAL-FREE STAGE-4 GLBs (ADR-0008 Rev 5.2) ===")
    results = [fn() for fn in builders]
    gc.clear_scene_safely()
    tot_tris = sum(r["tris"] for r in results)
    tot_mb = sum(r["bytes"] for r in results) / (1024.0 * 1024.0)
    print(f"=== COMPLETE: {len(results)}/27 Stage-4 GLBs | Total Tris={tot_tris:,d} | GLB Disk={tot_mb:.2f} MB ===")
    return results


def render_qa_contact_sheets():
    """Re-import all 27 new Stage 4 GLBs & render 2 high-res Cycles QA sheets strictly to _staging/world_vn_qa/."""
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

        scene.world = bpy.data.worlds.new("QA_Km04_World")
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

        bpy.ops.mesh.primitive_plane_add(size=640.0, location=(0.0, 0.0, -0.02))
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
        cd.clip_end = 1000.0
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

    # Sheet 1: ALL 10 Stage 4 Heroes cleanly framed with zero overlap!
    setup_scene(sun_energy=3.3)
    # Row 1 (Back Y=+76): West-Bank Twin Towers, Yellow Jib Crane, Orange RTG Crane
    import_glb("heroes/hero_westbank_twin_towers.glb", (-48.0, 78.0, 0.0))
    import_glb("heroes/hero_rtg_gantry_crane_orange.glb", (6.0, 76.0, 0.0), rot_z_deg=-20.0)
    import_glb("heroes/hero_port_jib_crane_yellow.glb", (46.0, 76.0, 0.0), rot_z_deg=-68.0)
    # Row 2 (Mid Y=+24): Crane Barge, Tug Sand Barge & East-Bank Port Colonnade
    import_glb("heroes/hero_river_crane_barge.glb", (-48.0, 22.0, 0.0), rot_z_deg=-72.0)
    import_glb("heroes/hero_river_tug_barge.glb", (2.0, 22.0, 0.0), rot_z_deg=-72.0)
    import_glb("heroes/hero_eastbank_port_colonnade.glb", (48.0, 22.0, 0.0))
    # Row 3 (Front Y=-28): Dong Nai Bridge Pier, Abutment Wing, Entry Gantry & Parapet Span!
    import_glb("heroes/hero_dong_nai_bridge_pier.glb", (-52.0, -28.0, 0.0))
    import_glb("heroes/hero_bridge_abutment_wing.glb", (-22.0, -28.0, 0.0), rot_z_deg=-28.0)
    import_glb("heroes/hero_bridge_entry_gantry.glb", (12.0, -28.0, 0.0))
    import_glb("heroes/hero_bridge_dongnai_parapet_span.glb", (46.0, -28.0, 0.0), rot_z_deg=72.0)
    render_cam((4.0, -168.0, 52.0), (2.0, 24.0, 12.0), "km04_heroes_qa.png", lens=26.0)

    # Sheet 2: ALL 10 Buildings + 1 Foliage Grove + 6 Bridge/River/Highway Props cleanly separated!
    setup_scene(sun_energy=3.4)
    # Row 1 (Back Y=+62): East-Bank Warehouse Teal, Ochre Compound, Port Shed & Riverbank Treeline Grove
    import_glb("buildings/kit_vn_eastbank_warehouse_teal.glb", (-56.0, 62.0, 0.0))
    import_glb("buildings/kit_vn_eastbank_ochre_compound.glb", (-18.0, 62.0, 0.0))
    import_glb("buildings/kit_vn_eastbank_port_shed.glb", (20.0, 62.0, 0.0))
    import_glb("foliage/kit_vn_riverbank_treeline_grove.glb", (58.0, 62.0, 0.0))
    # Row 2 (Mid Y=+18): Port Office 2F Grey, Westbank Yard Office, Service Canopy Yellow, Seawall Wharf
    import_glb("buildings/kit_vn_port_office_2f_grey.glb", (-54.0, 18.0, 0.0))
    import_glb("buildings/kit_vn_westbank_yard_office.glb", (-20.0, 18.0, 0.0))
    import_glb("buildings/kit_vn_service_canopy_yellow.glb", (10.0, 18.0, 0.0))
    import_glb("buildings/kit_vn_river_seawall_wharf.glb", (54.0, 26.0, 1.0), rot_z_deg=86.0)
    # Row 3 (Mid-Front Y=-22): Lube Parts Shop, Tire/Eatery Row, Cafe 2F Green & Twin Billboard Eastbank
    import_glb("buildings/kit_vn_lube_parts_shop.glb", (-54.0, -22.0, 0.0))
    import_glb("buildings/kit_vn_tire_eatery_row_west.glb", (-28.0, -22.0, 0.0))
    import_glb("buildings/kit_vn_cafe_2f_green.glb", (-2.0, -22.0, 0.0))
    import_glb("props/prop_vn_twin_billboard_eastbank.glb", (30.0, -22.0, 0.0))
    # Row 4 (Front Y=-58): Highmast, Bridge Lamp, Camera Arm, River Buoy & Parked Skeletal Chassis!
    import_glb("props/prop_vn_highmast_floodlight.glb", (-44.0, -58.0, 0.0))
    import_glb("props/prop_vn_bridge_lamp_single.glb", (-24.0, -58.0, 0.0))
    import_glb("props/prop_vn_bridge_camera_arm.glb", (-6.0, -58.0, 0.0))
    import_glb("props/prop_vn_river_buoy_marker.glb", (12.0, -58.0, 0.0))
    import_glb("props/prop_vn_parked_chassis_flatbed.glb", (36.0, -58.0, 0.0), rot_z_deg=-72.0)
    render_cam((4.0, -172.0, 56.0), (4.0, 10.0, 7.0), "km04_buildings_props_qa.png", lens=26.0)
    gc.clear_scene_safely()


def main():
    args = sys.argv[1:]
    if "--" in args:
        args = args[args.index("--") + 1:]
    if "--qa-only" in args:
        render_qa_contact_sheets()
        return
    build_all_27_glbs()
    if "--qa-renders" in args:
        render_qa_contact_sheets()


if __name__ == "__main__":
    main()
