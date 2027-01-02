#!/usr/bin/env python3
"""v0.2.1 Stage 5 (Km 4.20 - Km 5.20: East Bank Bien Hoa -> Cau Vuot & Vong Xoay
Nga Tu Vung Tau -> QL.1A / KCN Bien Hoa + LIVE FuelPad + LIVE RestBay)
Photorealistic, 100% Brand-Free & Political-Free 3D World Asset Kit Builder.

Authority: ADR-0008 Rev 5.2 (+26 Bespoke Street-View 3D GLBs -> 133 Total World VN GLBs).
Builds ALL 26 brand-new GLBs into assets/world_vn/{heroes,buildings,foliage,props}/ referencing
ONLY precompiled Square PoT PBR textures in assets/world_vn/textures/ via external relative URIs.

STRICT STAGE 3+ NEUTRALITY:
  - ZERO political flags, party/state/military/religious emblems or slogans.
  - ZERO real-world copyrighted brands or real business names.

Run cleanly via headless Blender 5.3 CLI:
  "C:/Program Files/Blender Foundation/Blender 5.3/blender.exe" --background --python tools/blender/world_vn/build_km05_photoreal_kit.py
With Cycles QA contact sheets strictly into _staging/world_vn_qa/:
  "C:/Program Files/Blender Foundation/Blender 5.3/blender.exe" --background --python tools/blender/world_vn/build_km05_photoreal_kit.py -- --qa-renders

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

# --- A. NEW STAGE 5 PBR ATLASES (100% Brand-Free & Political-Free) ---
# 1. mat_km05_vungtau_bienhoa (vn_km05_vungtau_bienhoa_albedo.jpg)
UV_VT_GLASS_CURTAIN = (0.010, 0.510, 0.490, 0.990)  # TL: 3-story blue-teal curtain-wall glass (+ night emissive!)
UV_VT_GLASS_2F = (0.010, 0.510, 0.490, 0.832)       # TL: lower 2 stories blue-teal glass
UV_VT_GLASS_1F = (0.010, 0.510, 0.490, 0.672)       # TL: single story blue-teal glass
UV_VT_ACP_WHITE = (0.510, 0.510, 0.990, 0.990)      # TR: crisp white/silver ribbed ACP aluminum composite cladding
UV_VT_CONC_FLYOVER = (0.010, 0.010, 0.490, 0.490)   # BL: prestressed flyover concrete w/ tie-rod holes
UV_VT_CORR_SILVER = (0.508, 0.342, 0.992, 0.492)    # BR top: vertical corrugated silver industrial steel
UV_VT_SOLAR_ARRAY = (0.506, 0.176, 0.994, 0.326)    # BR mid: 4 dark-blue photovoltaic solar panel arrays
UV_VT_SOLAR_SINGLE = (0.506, 0.176, 0.628, 0.326)   # BR mid: single crisp photovoltaic solar panel
UV_VT_CREAM_STUCCO = (0.508, 0.008, 0.992, 0.158)   # BR bot: weathered warm cream architectural stucco

# 2. mat_km05_signs_props (vn_km05_signs_props_albedo.jpg)
UV_S5_FUEL_DONG = (0.004, 0.863, 0.496, 0.996)      # Row 0L: TRAM XANG DAU DONG NAI DONG (Orange-White)
UV_S5_REST_BIENHOA = (0.504, 0.863, 0.996, 0.996)   # Row 0R: TRAM DUNG NGHI XE KHACH BIEN HOA (Teal-Gold)
UV_S5_TTTM_DONGNAI = (0.004, 0.723, 0.496, 0.855)   # Row 1L: TRUNG TAM THUONG MAI DONG NAI (Deep Blue)
UV_S5_SIEUTHI_DONGNAI = (0.504, 0.723, 0.996, 0.855)# Row 1R: SIEU THI & KHU VUI CHOI DONG NAI (Silver-Green-Yellow)
UV_S5_KCN_BIENHOA = (0.004, 0.582, 0.496, 0.715)    # Row 2L: KHU CONG NGHIEP BIEN HOA (White-Blue)
UV_S5_SHOWROOM_CK = (0.504, 0.582, 0.996, 0.715)    # Row 2R: SHOWROOM CO KHI BIEN HOA (Royal Blue)
UV_S5_GANTRY_FLYOVER = (0.004, 0.410, 0.559, 0.574) # Row 3L: QL.1A CAU VUOT NGA TU VUNG TAU (Green)
UV_S5_GANTRY_DIR = (0.566, 0.410, 0.996, 0.574)     # Row 3R: DAU GIAY - DA LAT / TP. BIEN HOA / QL.51 (Blue)
UV_S5_SIGN_QL1A_DALAT = (0.004, 0.223, 0.496, 0.402)# Row 4L: QL.1A HUONG DAU GIAY - DA LAT / KCN BIEN HOA (Blue)
UV_S5_FUEL_BAC_VT = (0.504, 0.223, 0.996, 0.402)    # Row 4R: TRAM XANG BAC VUNG TAU (Green-Red)
UV_S5_PEDESTRIAN = (0.004, 0.004, 0.246, 0.215)     # Row 5L: QCVN Blue Square Pedestrian Crossing Sign (I.423a)
UV_S5_BARRIER_OW = (0.252, 0.004, 0.623, 0.215)     # Row 5M: Orange-White Water-Filled Interchange Barriers
UV_S5_JERSEY_RW = (0.629, 0.004, 0.996, 0.215)      # Row 5R: Red-White Diagonal Concrete Jersey Stripes

# 100% Text-Free Solid Color Swatches inside vn_km05_signs_props_albedo.jpg
UV_S5_SW_ORANGE = (0.258, 0.140, 0.335, 0.210)      # Bright safety/petrol orange (Row 5M orange block)
UV_S5_SW_WHITE = (0.358, 0.140, 0.432, 0.210)       # Crisp clean white (Row 5M white block)
UV_S5_SW_TEAL = (0.520, 0.970, 0.600, 0.985)        # Deep rest-stop teal (Row 0R top margin)
UV_S5_SW_NAVY = (0.020, 0.835, 0.100, 0.848)        # Deep navy blue (Row 1L top margin)
UV_S5_SW_ROYAL = (0.520, 0.695, 0.600, 0.708)       # Royal showroom blue (Row 2R top margin)
UV_S5_SW_GREEN = (0.520, 0.376, 0.600, 0.392)       # Petrol forest green (Row 4R top margin)
UV_S5_SW_RED = (0.520, 0.226, 0.620, 0.252)         # Bold crimson red (Row 4R bottom band)
UV_S5_SW_YELLOW = (0.520, 0.761, 0.620, 0.768)      # Golden yellow accent (Row 1R yellow stripe)
UV_S5_SW_MALL_GREEN = (0.520, 0.724, 0.562, 0.734)  # Vibrant mall green (Row 1R green margin)
UV_S5_SW_PED_BLUE = (0.015, 0.194, 0.070, 0.206)    # QCVN highway sign blue (Row 5L corner)

# --- B. REUSED PROVEN STAGE 1..4 SHARED ATLASES (0 EXTRA VRAM!) ---
# vn_km04_bridge_river_*
UV_BR_BARGE_HULL = (0.512, 0.262, 0.988, 0.488)     # Dark structural girder / toll canopy steel
UV_BR_TEAL_CORR = (0.012, 0.275, 0.488, 0.488)      # Turquoise corrugated metal / fountain accent
UV_BR_ORANGE_CLEAN = (0.615, 0.025, 0.980, 0.220)   # Smooth painted orange accent

# vn_km03_port_logistics_*
UV_P3_WH_WHITE = (0.508, 0.762, 0.656, 0.986)
UV_P3_WH_GREY = (0.674, 0.762, 0.746, 0.986)
UV_P3_WH_SHUTTER = (0.760, 0.756, 0.954, 0.928)
UV_P3_VILLA_TILE = (0.008, 0.258, 0.492, 0.492)
UV_P3_ALU_AMBER = (0.758, 0.382, 0.990, 0.492)
UV_P3_ALU_TEAL = (0.758, 0.258, 0.990, 0.368)       # Shimmering turquoise fountain water surface!
UV_P3_ALU_WHITE = (0.758, 0.132, 0.990, 0.242)
UV_P3_CONT_NAVY = (0.008, 0.886, 0.492, 0.992)

# vn_km03_tanvan_urban_*
UV_TV_TH_CREAM = (0.212, 0.918, 0.260, 0.982)
UV_TV_SH_SAGE = (0.510, 0.666, 0.590, 0.896)
UV_TV_SH_SHUTTER = (0.558, 0.510, 0.944, 0.622)
UV_TV_TARP_AWN = (0.012, 0.272, 0.486, 0.328)
UV_TV_BLUE_TIN = (0.008, 0.364, 0.492, 0.490)
UV_TV_EATERY_BOT = (0.008, 0.010, 0.492, 0.152)

# vn_km02_industrial_*
UV_IND_TIRE = (0.510, 0.208, 0.742, 0.292)
UV_IND_MESH = (0.758, 0.208, 0.990, 0.292)
UV_IND_EMERALD = (0.512, 0.860, 0.988, 0.896)       # Lush clipped lawn / park shrubs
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
    "mat_km05_vungtau_bienhoa": "vn_km05_vungtau_bienhoa_orm.png",
    "mat_km04_bridge_river": "vn_km04_bridge_river_orm.png",
    "mat_km03_port_logistics": "vn_km03_port_logistics_orm.png",
    "mat_km03_tanvan_urban": "vn_km03_tanvan_urban_orm.png",
    "mat_km02_industrial": "vn_km02_industrial_orm.png",
    "mat_facades_com": "vn_facades_com_orm.png",
    "mat_facades_res": "vn_facades_res_orm.png",
    "mat_materials_roof": "vn_materials_roof_orm.png",
}


def make_mat_vungtau(emission_strength: float = 0.0):
    return gc.make_pbr_mat(
        "mat_km05_vungtau_bienhoa",
        albedo_file="vn_km05_vungtau_bienhoa_albedo.jpg",
        normal_file="vn_km05_vungtau_bienhoa_normal.png",
        orm_file="vn_km05_vungtau_bienhoa_orm.png",
        emissive_file="vn_km05_vungtau_bienhoa_emissive.png" if emission_strength > 0.0 else None,
        emission_strength=emission_strength,
        normal_strength=0.90,
        double_sided=False,
    )


def make_mat_signs_km05(emissive: bool = True, roughness: float = 0.36, metallic: float = 0.14, emission_strength: float = 0.30):
    return gc.make_pbr_mat(
        "mat_km05_signs_props",
        albedo_file="vn_km05_signs_props_albedo.jpg",
        emissive_file="vn_km05_signs_props_emissive.png" if (emissive and emission_strength > 0.0) else None,
        emission_strength=emission_strength if emissive else 0.0,
        metallic=metallic,
        roughness=roughness,
        double_sided=False,
    )


def make_mat_bridge_river():
    return gc.make_pbr_mat(
        "mat_km04_bridge_river",
        albedo_file="vn_km04_bridge_river_albedo.jpg",
        normal_file="vn_km04_bridge_river_normal.png",
        orm_file="vn_km04_bridge_river_orm.png",
        emission_strength=0.0,
        normal_strength=0.88,
        double_sided=False,
    )


def make_mat_port(emission_strength: float = 0.0):
    return gc.make_pbr_mat(
        "mat_km03_port_logistics",
        albedo_file="vn_km03_port_logistics_albedo.jpg",
        normal_file="vn_km03_port_logistics_normal.png",
        orm_file="vn_km03_port_logistics_orm.png",
        emissive_file="vn_km03_port_logistics_emissive.png" if emission_strength > 0.0 else None,
        emission_strength=emission_strength,
        normal_strength=0.88,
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
        normal_strength=0.86,
        double_sided=False,
    )


def make_mat_industrial():
    return gc.make_pbr_mat(
        "mat_km02_industrial",
        albedo_file="vn_km02_industrial_albedo.jpg",
        normal_file="vn_km02_industrial_normal.png",
        orm_file="vn_km02_industrial_orm.png",
        emission_strength=0.0,
        normal_strength=0.86,
        double_sided=False,
    )


def make_mat_facades_com(emission_strength: float = 0.14):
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


def make_mat_facades_res(emission_strength: float = 0.14):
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
# COMPACT 3D ARCHITECTURAL, FLYOVER, CANOPY & ORGANIC HELPERS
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
    """Connect two matching CCW XZ rings at y0 and y1 into a clean tapered solid."""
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


def add_sign_panel(bm, cx, cy, cz, width, height, depth, mat_sign, uv_sign, uv_edge, axis="Z", double_faced=False, flip_face=False):
    """Crisp 3D extruded signboard.
    axis='Z': uv_sign on +Z (or -Z if flip_face=True; both if double_faced=True).
    axis='X': uv_sign on +X (or -X if flip_face=True; both if double_faced=True).
    """
    if axis == "Z":
        uf = uv_sign if (not flip_face or double_faced) else uv_edge
        ub = uv_sign if (flip_face or double_faced) else uv_edge
        gc.bm_add_box_uv_g(
            bm, (cx, cy, cz), (width, height, depth), mat_sign,
            uv_front=uf, uv_back=ub,
            uv_left=uv_edge, uv_right=uv_edge, uv_top=uv_edge, uv_bottom=uv_edge,
        )
    else:
        ur = uv_sign if (not flip_face or double_faced) else uv_edge
        ul = uv_sign if (flip_face or double_faced) else uv_edge
        gc.bm_add_box_uv_g(
            bm, (cx, cy, cz), (depth, height, width), mat_sign,
            uv_front=uv_edge, uv_back=uv_edge,
            uv_right=ur, uv_left=ul,
            uv_top=uv_edge, uv_bottom=uv_edge,
        )


def add_fuel_dispenser_km05(bm, cx, y_base, cz, mat_sign, uv_brand, mat_ind, uv_body):
    """Compact 3D Vietnamese diesel fuel pump dispenser (~56 tris, crisp canopy island silhouette)."""
    # Lower base housing & white body
    gc.bm_add_box_uv_g(bm, (cx, y_base + 0.44, cz), (0.94, 0.88, 0.56), mat_sign, uv_body, skip_bottom=True)
    # Dark recessed LCD meter readout housing
    gc.bm_add_box_uv_g(bm, (cx, y_base + 1.24, cz), (0.84, 0.72, 0.48), mat_ind, UV_IND_GLASS_TOP)
    # Branded top dispenser crown cap
    gc.bm_add_box_uv_g(bm, (cx, y_base + 1.80, cz), (1.02, 0.40, 0.60), mat_sign, uv_brand)
    # Side rubber fuel hose pipes
    for sx in (-0.49, 0.49):
        gc.bm_add_box_uv_g(bm, (cx + sx, y_base + 1.12, cz), (0.07, 1.12, 0.07), mat_ind, UV_IND_TIRE)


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


def add_umbrella_frond_tier(bm, center_g, radius_w, radius_h, yaw_deg, tilt_deg, mat_idx, uv_box):
    """Wide flat-topped Terminalia/rain-tree horizontal umbrella platter (4 gently domed quads = 8 tris)."""
    cx, cy, cz = center_g
    rot_m = Matrix.Rotation(math.radians(yaw_deg), 3, "Y") @ Matrix.Rotation(math.radians(tilt_deg), 3, "X")
    u0, v0, u1, v1 = uv_box
    um = 0.5 * (u0 + u1)
    for arch_ang in (0.0, 90.0):
        ar = rot_m @ Matrix.Rotation(math.radians(arch_ang), 3, "Y")
        pts_local = [
            Vector((-radius_w, -radius_h * 0.35, -radius_w * 0.45)),
            Vector((0.0, -radius_h * 0.15, 0.0)),
            Vector((radius_w, -radius_h * 0.35, -radius_w * 0.45)),
            Vector((-radius_w * 0.92, radius_h * 0.42, radius_w * 0.45)),
            Vector((0.0, radius_h * 0.65, radius_w * 0.15)),
            Vector((radius_w * 0.92, radius_h * 0.42, radius_w * 0.45)),
        ]
        pts_w = [(cx + (ar @ p).x, cy + (ar @ p).y, cz + (ar @ p).z) for p in pts_local]
        gc.bm_add_quad_g(bm, pts_w[0], pts_w[1], pts_w[4], pts_w[3], (u0, v0, um, v1), mat_idx)
        gc.bm_add_quad_g(bm, pts_w[1], pts_w[2], pts_w[5], pts_w[4], (um, v0, u1, v1), mat_idx)


def add_recessed_bay(bm, cx, y0, y1, z_face, width, depth, mat_frame, uv_frame, mat_glass, uv_glass):
    """Crisp 3D recessed storefront/window bay on +Z face with top lintel & side jambs."""
    h = y1 - y0
    ym = 0.5 * (y0 + y1)
    # Recessed back glazing quad
    gc.bm_add_quad_g(
        bm, (cx - width * 0.5, y0, z_face - depth), (cx + width * 0.5, y0, z_face - depth),
        (cx + width * 0.5, y1, z_face - depth), (cx - width * 0.5, y1, z_face - depth),
        uv_glass, mat_glass,
    )
    # Side reveal jambs & top soffit reveal
    gc.bm_add_quad_g(
        bm, (cx - width * 0.5, y0, z_face), (cx - width * 0.5, y0, z_face - depth),
        (cx - width * 0.5, y1, z_face - depth), (cx - width * 0.5, y1, z_face),
        uv_frame, mat_frame,
    )
    gc.bm_add_quad_g(
        bm, (cx + width * 0.5, y0, z_face - depth), (cx + width * 0.5, y0, z_face),
        (cx + width * 0.5, y1, z_face), (cx + width * 0.5, y1, z_face - depth),
        uv_frame, mat_frame,
    )
    gc.bm_add_quad_g(
        bm, (cx - width * 0.5, y1, z_face - depth), (cx + width * 0.5, y1, z_face - depth),
        (cx + width * 0.5, y1, z_face), (cx - width * 0.5, y1, z_face),
        uv_frame, mat_frame,
    )
    # Slim outer top architectural brow
    gc.bm_add_box_uv_g(bm, (cx, y1 + 0.08, z_face + 0.06), (width + 0.36, 0.16, 0.16), mat_frame, uv_frame)


# ===========================================================================
# A. 10 STAGE-5 HEROES (assets/world_vn/heroes/)
# ===========================================================================

def build_01_hero_vungtau_flyover_pier():
    """1. hero_vungtau_flyover_pier.glb (<=420 tris; W=14.5m X, H=7.6m Y=0..7.6m, D=3.2m Z).
    Twin heavy square concrete pier columns (X=+-5.4m, clear 8.2m center gap!) + flared concrete cap beam
    (14.5m x 3.2m, vn_km05_vungtau_bienhoa BL concrete).
    """
    gc.clear_scene_safely()
    m_vt = make_mat_vungtau(0.0)   # 0 (BL prestressed flyover concrete)
    m_ind = make_mat_industrial()  # 1 (neoprene girder bearing pedestals)
    bm = bmesh.new()

    # 1. Twin Heavy Square Concrete Pier Columns at X = +-5.40m (base collar W=2.60m -> inner face |X|=4.10m -> exact 8.20m clear gap!)
    for sx in (-5.40, 5.40):
        # Chamfered reinforced concrete plinth footing collar (Y = 0.0..0.72m, W=2.60m, D=2.50m)
        gc.bm_add_box_uv_g(bm, (sx, 0.36, 0.0), (2.60, 0.72, 2.50), 0, UV_VT_CONC_FLYOVER, skip_bottom=True)
        # Main heavy chamfered square column shaft (Y = 0.72..5.40m, W=2.36m, D=2.26m)
        bot_c = [
            (sx - 1.18, 0.90), (sx - 0.95, 1.13), (sx + 0.95, 1.13), (sx + 1.18, 0.90),
            (sx + 1.18, -0.90), (sx + 0.95, -1.13), (sx - 0.95, -1.13), (sx - 1.18, -0.90),
        ]
        top_c = [
            (sx - 1.14, 0.88), (sx - 0.92, 1.10), (sx + 0.92, 1.10), (sx + 1.14, 0.88),
            (sx + 1.14, -0.88), (sx + 0.92, -1.10), (sx - 0.92, -1.10), (sx - 1.14, -0.88),
        ]
        add_loft_quad_prism(bm, bot_c, 0.72, top_c, 5.40, UV_VT_CONC_FLYOVER, UV_VT_CONC_FLYOVER, 0, cap_top=False)

    # 2. Flared Haunched Concrete Portal Cap Beam (Y = 5.40..7.32m; flares cleanly to W = 14.50m x D = 3.20m!)
    haunch_bot = [(-6.54, 1.25), (6.54, 1.25), (6.54, -1.25), (-6.54, -1.25)]
    haunch_top = [(-7.25, 1.60), (7.25, 1.60), (7.25, -1.60), (-7.25, -1.60)]
    add_loft_quad_prism(bm, haunch_bot, 5.40, haunch_top, 6.42, UV_VT_CONC_FLYOVER, UV_VT_CONC_FLYOVER, 0, cap_top=False, cap_bottom=True)
    # Full-width top rectangular cap flange (W = 14.50m, H = 0.90m, D = 3.20m, Y = 6.42..7.32m)
    gc.bm_add_box_uv_g(bm, (0.0, 6.87, 0.0), (14.50, 0.90, 3.20), 0, UV_VT_CONC_FLYOVER, skip_bottom=True)

    # 3. 6 Elastomeric Girder Bearing Pedestals along top cap deck (Y = 7.32..7.60m -> exact H = 7.60m!)
    for bx in (-6.00, -3.60, -1.20, 1.20, 3.60, 6.00):
        gc.bm_add_box_uv_g(bm, (bx, 7.46, 0.0), (0.80, 0.28, 1.25), 1, UV_IND_TIRE, skip_bottom=True)

    return gc.export_world_glb(
        "Hero_VungTau_FlyoverPier", bm, [m_vt, m_ind],
        os.path.join(HEROES_DIR, "hero_vungtau_flyover_pier.glb"),
        orm_mat_map=ORM_MAP,
    )


def build_02_hero_vungtau_flyover_xbrace():
    """2. hero_vungtau_flyover_xbrace.glb (<=480 tris; W=22.2m X, H=1.45m Y=0..1.45m, D=30.0m Z).
    Authentic Stop 43 concrete box-girder cantilevered wing fascia + steel cross-frame X-bracing
    under-girder bay seated underneath the Cau Vuot Nga Tu Vung Tau flyover deck!
    """
    gc.clear_scene_safely()
    m_vt = make_mat_vungtau(0.0)     # 0 (BL prestressed flyover concrete deck & angled outer wing fascias)
    m_br = make_mat_bridge_river()   # 1 (dark weathered steel girders & diagonal X-bracing)
    bm = bmesh.new()

    # 1. Upper Prestressed Concrete Deck Soffit Slab (W=22.20m, D=30.00m, Y=1.22..1.45m -> exact top Y=1.45m!)
    gc.bm_add_box_uv_g(bm, (0.0, 1.335, 0.0), (22.20, 0.23, 30.00), 0, UV_VT_CONC_FLYOVER)

    # 2. Sloped Concrete Box-Girder Outer Cantilever Wing Fascias along both flanks (X = +-8.6..+-11.1m, Stop 43!)
    for sx in (-1.0, 1.0):
        x_in = sx * 8.60
        x_out = sx * 11.10
        x0, x1 = min(x_in, x_out), max(x_in, x_out)
        # Tapered haunch box fascia descending cleanly from deck edge down to girder soffit Y=0.36m
        gc.bm_add_box_uv_g(bm, (sx * 9.85, 0.94, 0.0), (2.50, 0.56, 30.00), 0, UV_VT_CONC_FLYOVER, skip_top=True)
        gc.bm_add_box_uv_g(bm, (sx * 8.95, 0.50, 0.0), (0.90, 0.34, 30.00), 0, UV_VT_CONC_FLYOVER, skip_top=True)

    # 3. Four Heavy Longitudinal Steel I-Girders running full 30.0m length (Y = 0.00..1.22m, seated at Y=0.0!)
    girder_xs = (-6.60, -2.20, 2.20, 6.60)
    for gx in girder_xs:
        # Steel web + wider bottom flange so drivers below see sharp girder ribs!
        gc.bm_add_box_uv_g(bm, (gx, 0.66, 0.0), (0.28, 1.12, 30.00), 1, UV_BR_BARGE_HULL, skip_top=True)
        gc.bm_add_box_uv_g(bm, (gx, 0.06, 0.0), (0.62, 0.12, 30.00), 1, UV_BR_BARGE_HULL)

    # 4. Five Transverse Steel Cross-Frame X-Bracing Diaphragm Bays every 6.0m along Z (-12, -6, 0, +6, +12m)!
    # Each bay has 3 inter-girder cells x 2 diagonal X struts + 1 continuous bottom horizontal strut!
    for bz in (-12.0, -6.0, 0.0, 6.0, 12.0):
        add_lite_strut(bm, (-6.60, 0.14, bz), (6.60, 0.14, bz), 0.16, 1, UV_BR_BARGE_HULL)
        for ci in range(3):
            xa, xb = girder_xs[ci], girder_xs[ci + 1]
            add_lite_strut(bm, (xa, 0.14, bz), (xb, 1.16, bz), 0.13, 1, UV_BR_BARGE_HULL)
            add_lite_strut(bm, (xa, 1.16, bz), (xb, 0.14, bz), 0.13, 1, UV_BR_BARGE_HULL)

    return gc.export_world_glb(
        "Hero_VungTau_FlyoverXBrace", bm, [m_vt, m_br],
        os.path.join(HEROES_DIR, "hero_vungtau_flyover_xbrace.glb"),
        orm_mat_map=ORM_MAP,
    )


def build_03_hero_vungtau_qcvn_gantry():
    """3. hero_vungtau_qcvn_gantry.glb (<=560 tris; W=26.6m span X=+-13.3m, clear_H>=6.4m).
    Overhead QCVN steel truss portal gantry with dual front-facing (+Z) glowing boards mapped to
    vn_km05_signs_props Row 3 ('QL.1A CAU VUOT NGA TU VUNG TAU' Left + 'DAU GIAY - DA LAT / TP. BIEN HOA / QL.51' Right).
    """
    gc.clear_scene_safely()
    m_sign = make_mat_signs_km05(True, emission_strength=0.34)  # 0 (Row 3L & 3R QCVN glowing boards)
    m_roof = make_mat_materials_roof()                          # 1 (galvanized truss & concrete footings)
    m_led = make_mat_lamp_emissive()                            # 2 (overhead sign floodlights)
    bm = bmesh.new()

    # 1. Twin Outer Steel Truss Portal Legs spanning X = -13.30..+13.30m (inner clear face |X| = 12.62m!)
    for side in (-1.0, 1.0):
        lx = side * 12.96
        gc.bm_add_box_uv_g(bm, (lx, 0.35, 0.0), (0.68, 0.70, 1.72), 1, UV_MAT_CONCRETE, skip_bottom=True)
        for lz in (-0.56, 0.56):
            gc.bm_add_box_uv_g(bm, (lx, 4.78, lz), (0.26, 8.16, 0.26), 1, UV_MAT_ZINC_CORR, skip_bottom=True)
        for bi in range(4):
            y0 = 0.85 + bi * 1.95
            add_lite_strut(bm, (lx, y0, -0.56), (lx, y0 + 1.95, 0.56), 0.11, 1, UV_MAT_ZINC_CORR)
            add_lite_strut(bm, (lx, y0, 0.56), (lx, y0 + 1.95, -0.56), 0.10, 1, UV_MAT_ZINC_CORR)
        gc.bm_add_box_uv_g(bm, (lx, 8.94, 0.0), (0.62, 0.16, 1.54), 1, UV_MAT_ZINC_CORR)

    # 2. Overhead Galvanized Box-Truss Spanning Full Highway (bottom strictly Y >= 6.50m >= 6.40m!)
    span_w = 26.20
    for cy in (6.74, 8.58):
        for cz in (-0.54, 0.54):
            gc.bm_add_box_uv_g(bm, (0.0, cy, cz), (span_w, 0.18, 0.18), 1, UV_MAT_ZINC_CORR)
    for bi in range(6):
        x0 = -12.30 + bi * 4.10
        x1 = x0 + 4.10
        add_lite_strut(bm, (x0, 6.74, 0.54), (x1, 8.58, 0.54), 0.11, 1, UV_MAT_ZINC_CORR)
        add_lite_strut(bm, (x0, 8.58, -0.54), (x1, 6.74, -0.54), 0.11, 1, UV_MAT_ZINC_CORR)
        add_lite_strut(bm, (x0, 6.74, -0.54), (x0, 8.58, -0.54), 0.10, 1, UV_MAT_ZINC_CORR)
    # Maintenance catwalk deck strictly at Y = 6.58..6.66m (>= 6.40m!)
    gc.bm_add_box_uv_g(bm, (0.0, 6.62, 0.0), (25.10, 0.08, 1.06), 1, UV_MAT_ZINC_CORR)

    # 3. Dual Front-Facing (+Z) QCVN Nga Tu Vung Tau Signboards (bottom strictly Y = 6.54m >= 6.40m!)
    # Row 3L Green: "QL.1A CAU VUOT NGA TU VUNG TAU" (W=12.4m, H=2.34m, Y=6.54..8.88m)
    add_sign_panel(bm, -3.70, 7.71, 0.72, 12.40, 2.34, 0.14, 0, UV_S5_GANTRY_FLYOVER, UV_S5_SW_WHITE, "Z", False)
    # Row 3R Blue: "DAU GIAY - DA LAT / TP. BIEN HOA / QL.51" (W=8.9m, H=2.34m, Y=6.54..8.88m)
    add_sign_panel(bm, 7.35, 7.71, 0.72, 8.90, 2.34, 0.14, 0, UV_S5_GANTRY_DIR, UV_S5_SW_WHITE, "Z", False)

    # 4 Overhead Floodlight Arms & Emissive Lamps
    for lx in (-7.6, -1.6, 4.4, 9.6):
        gc.bm_add_box_uv_g(bm, (lx, 9.04, 0.44), (0.08, 0.08, 1.06), 1, UV_MAT_ZINC_CORR)
        gc.bm_add_box_uv_g(bm, (lx, 9.02, 0.96), (0.40, 0.14, 0.22), 2, (0.0, 0.0, 1.0, 1.0))

    return gc.export_world_glb(
        "Hero_VungTau_QCVN_Gantry", bm, [m_sign, m_roof, m_led],
        os.path.join(HEROES_DIR, "hero_vungtau_qcvn_gantry.glb"),
        orm_mat_map=ORM_MAP,
    )


def build_04_hero_bienhoa_wave_glass_tower():
    """4. hero_bienhoa_wave_glass_tower.glb (<=980 tris; W=32m, H=28.0m, D=22m).
    Signature Stop 45 6-story curved blue-teal curtain-wall commercial tower with sweeping
    double-arch WAVE roofline, silver mullions, white ACP flanking wings & roof-mounted
    'TRUNG TAM THUONG MAI DONG NAI' sign (+Z front)!
    """
    gc.clear_scene_safely()
    m_vt = make_mat_vungtau(0.24)   # 0 (TL blue-teal curtain glass + night emissive + TR white ACP!)
    m_sign = make_mat_signs_km05(True, emission_strength=0.32)  # 1 (Row 1L TRUNG TAM THUONG MAI DONG NAI)
    m_roof = make_mat_materials_roof()  # 2 (ground stone plinth)
    m_led = make_mat_lamp_emissive()    # 3 (lobby entrance canopy soffit LEDs)
    bm = bmesh.new()

    # 1. Ground Stone Podium Plinth (W=32.0m, D=22.0m, Y=0.0..0.40m)
    gc.bm_add_box_uv_g(bm, (0.0, 0.20, 0.0), (32.00, 0.40, 22.00), 2, UV_MAT_CONCRETE, skip_bottom=True)

    # 2. Structural Rear & Core 6-Story Commercial Mass (W=24.8m, D=16.0m, Z=-10.8..+5.2m, Y=0.4..23.6m)
    # 2 stacked 3-story UV tiers so glass mullions align crisp across all 6 stories!
    for tier, (y0, y1) in enumerate(((0.40, 12.00), (12.00, 23.60))):
        gc.bm_add_box_uv_g(
            bm, (0.0, 0.5 * (y0 + y1), -2.80), (24.80, y1 - y0, 16.00), 0,
            uv_front=UV_VT_GLASS_CURTAIN, uv_back=UV_VT_GLASS_CURTAIN,
            uv_left=UV_VT_GLASS_CURTAIN, uv_right=UV_VT_GLASS_CURTAIN,
            uv_top=UV_VT_ACP_WHITE, skip_bottom=True, skip_top=(tier == 0),
        )

    # 3. Signature Curved Front Blue-Teal Glass Curtain-Wall Bow (+Z convex arc, 7 smooth faceted bays!)
    # Arc X in [-11.8..+11.8m], bowing gracefully outward from Z=+5.2m at wings to Z=+8.8m at center!
    n_seg = 7
    arc_xs = [-11.80 + i * (23.60 / n_seg) for i in range(n_seg + 1)]
    arc_zs = [5.20 + 3.60 * math.cos((x / 11.80) * (math.pi * 0.5)) for x in arc_xs]
    u0, v0, u1, v1 = UV_VT_GLASS_CURTAIN
    for tier, (y0, y1) in enumerate(((4.20, 13.90), (13.90, 23.60))):
        for i in range(n_seg):
            ua = u0 + (u1 - u0) * (i / n_seg)
            ub = u0 + (u1 - u0) * ((i + 1) / n_seg)
            gc.bm_add_quad_g(
                bm,
                (arc_xs[i], y0, arc_zs[i]), (arc_xs[i + 1], y0, arc_zs[i + 1]),
                (arc_xs[i + 1], y1, arc_zs[i + 1]), (arc_xs[i], y1, arc_zs[i]),
                (ua, v0, ub, v1), 0,
            )
    # Recessed dark glazed lobby beneath curved bow (Y=0.40..4.20m) + vertical silver aluminum mullion fins!
    for i in range(n_seg):
        ua = u0 + (u1 - u0) * (i / n_seg)
        ub = u0 + (u1 - u0) * ((i + 1) / n_seg)
        gc.bm_add_quad_g(
            bm,
            (arc_xs[i], 0.40, arc_zs[i] - 1.10), (arc_xs[i + 1], 0.40, arc_zs[i + 1] - 1.10),
            (arc_xs[i + 1], 4.20, arc_zs[i + 1] - 1.10), (arc_xs[i], 4.20, arc_zs[i] - 1.10),
            (ua, UV_VT_GLASS_1F[1], ub, UV_VT_GLASS_1F[3]), 0,
        )
    # Projecting silver aluminum vertical mullion fins along curved glass facade
    for i in range(1, n_seg):
        gc.bm_add_box_uv_g(bm, (arc_xs[i], 13.90, arc_zs[i] + 0.16), (0.28, 19.40, 0.34), 0, UV_VT_ACP_WHITE)
    # Horizontal architectural floor spandrel bands wrapping bow
    for sy in (4.20, 13.90, 23.50):
        for i in range(n_seg):
            mx = 0.5 * (arc_xs[i] + arc_xs[i + 1])
            mz = 0.5 * (arc_zs[i] + arc_zs[i + 1]) + 0.12
            seg_len = math.hypot(arc_xs[i + 1] - arc_xs[i], arc_zs[i + 1] - arc_zs[i]) + 0.16
            gc.bm_add_box_uv_g(bm, (mx, sy, mz), (seg_len, 0.34, 0.36), 0, UV_VT_ACP_WHITE)

    # 4. Flanking Crisp White/Silver Ribbed ACP Side Architectural Wings (X = -16..-11.6 & +11.6..+16m)
    for sx in (-13.80, 13.80):
        gc.bm_add_box_uv_g(bm, (sx, 11.40, -1.60), (4.40, 22.00, 14.80), 0, UV_VT_ACP_WHITE, skip_bottom=True)
        # Recessed vertical corner curtain-glass accent strip in each white ACP wing
        gc.bm_add_box_uv_g(bm, (sx, 11.80, 5.86), (1.70, 18.80, 0.14), 0, UV_VT_GLASS_CURTAIN)

    # 5. ICONIC SWEEPING DOUBLE-ARCH WAVE ROOFLINE (Stop 45 Landmark! Y = 22.8..28.0m across full 32m width!)
    # Smooth 10-segment wave profile: rises to tall left peak (28.0m), graceful trough (24.9m), right peak (27.1m)!
    wave_pts = [
        (-16.0, 22.80, 6.20),
        (-13.2, 25.40, 6.80),
        (-9.6,  27.45, 7.80),
        (-5.6,  28.00, 8.65),
        (-1.6,  26.85, 9.05),
        ( 2.2,  25.20, 9.00),
        ( 6.0,  25.85, 8.55),
        ( 9.6,  27.10, 7.75),
        (13.0,  26.15, 6.85),
        (16.0,  23.40, 6.20),
    ]
    z_back_wave = -10.80
    thick_w = 0.85
    for i in range(len(wave_pts) - 1):
        x0, y0, zf0 = wave_pts[i]
        x1, y1, zf1 = wave_pts[i + 1]
        # Top wave skin (+Y)
        gc.bm_add_quad_g(bm, (x0, y0, zf0), (x1, y1, zf1), (x1, y1, z_back_wave), (x0, y0, z_back_wave), UV_VT_ACP_WHITE, 0)
        # Underside soffit (-Y)
        gc.bm_add_quad_g(bm, (x0, y0 - thick_w, z_back_wave), (x1, y1 - thick_w, z_back_wave),
                         (x1, y1 - thick_w, zf1), (x0, y0 - thick_w, zf0), UV_VT_ACP_WHITE, 0)
        # Bold sculpted front wave fascia band (+Z)
        gc.bm_add_quad_g(bm, (x0, y0 - thick_w, zf0), (x1, y1 - thick_w, zf1),
                         (x1, y1, zf1), (x0, y0, zf0), UV_VT_ACP_WHITE, 0)
        # Rear wave fascia (-Z)
        gc.bm_add_quad_g(bm, (x1, y1 - thick_w, z_back_wave), (x0, y0 - thick_w, z_back_wave),
                         (x0, y0, z_back_wave), (x1, y1, z_back_wave), UV_VT_ACP_WHITE, 0)
        # Curtain-wall upper spandrel infill sealing gap cleanly between Y=23.4m and curved wave soffit!
        if min(y0, y1) - thick_w > 23.45:
            gc.bm_add_quad_g(
                bm, (x0, 23.40, zf0 - 0.55), (x1, 23.40, zf1 - 0.55),
                (x1, y1 - thick_w + 0.05, zf1 - 0.55), (x0, y0 - thick_w + 0.05, zf0 - 0.55),
                UV_VT_GLASS_1F, 0,
            )
    # Close left & right wave end-caps cleanly
    for wx, wy, wzf, is_right in ((wave_pts[0][0], wave_pts[0][1], wave_pts[0][2], False),
                                  (wave_pts[-1][0], wave_pts[-1][1], wave_pts[-1][2], True)):
        if is_right:
            gc.bm_add_quad_g(bm, (wx, wy - thick_w, wzf), (wx, wy - thick_w, z_back_wave),
                             (wx, wy, z_back_wave), (wx, wy, wzf), UV_VT_ACP_WHITE, 0)
        else:
            gc.bm_add_quad_g(bm, (wx, wy - thick_w, z_back_wave), (wx, wy - thick_w, wzf),
                             (wx, wy, wzf), (wx, wy, z_back_wave), UV_VT_ACP_WHITE, 0)

    # 6. Projecting Ground Lobby Entrance Canopy (+Z = +7.5..+11.0m) + Warm Soffit LEDs
    gc.bm_add_box_uv_g(bm, (0.0, 4.45, 9.25), (14.40, 0.50, 3.50), 0, UV_VT_ACP_WHITE)
    for lx in (-4.8, 0.0, 4.8):
        gc.bm_add_box_uv_g(bm, (lx, 4.18, 9.60), (2.40, 0.06, 0.50), 3, (0.0, 0.0, 1.0, 1.0))

    # 7. Crisp Roof/Crown-Mounted Front-Facing (+Z) "TRUNG TAM THUONG MAI DONG NAI" Signboard!
    # Mounted cleanly forward at Z=9.52m on steel brackets so zero vertical/horizontal mullions clip the sign!
    for sx in (-6.2, 0.0, 6.2):
        gc.bm_add_box_uv_g(bm, (sx, 23.60, 8.95), (0.22, 0.22, 1.05), 0, UV_VT_ACP_WHITE)
    add_sign_panel(bm, 0.0, 23.85, 9.54, 16.80, 2.55, 0.24, 1, UV_S5_TTTM_DONGNAI, UV_S5_SW_NAVY, "Z", False)

    return gc.export_world_glb(
        "Hero_BienHoa_WaveGlassTower", bm, [m_vt, m_sign, m_roof, m_led],
        os.path.join(HEROES_DIR, "hero_bienhoa_wave_glass_tower.glb"),
        orm_mat_map=ORM_MAP,
    )


def build_05_hero_bienhoa_plaza_wing():
    """5. hero_bienhoa_plaza_wing.glb (<=720 tris; W=44m, H=11.5m, D=22m).
    Long 2-story commercial shopping center wing clad in white/silver ACP (TR) w/ recessed ground
    retail glass arcades, curved red/orange entrance overhang & long front-facing (+Z)
    'SIEU THI & KHU VUI CHOI DONG NAI' green-yellow fascia!
    """
    gc.clear_scene_safely()
    m_vt = make_mat_vungtau(0.20)   # 0 (TR white/silver ACP cladding + TL ground retail glazing w/ night glow!)
    m_sign = make_mat_signs_km05(True, emission_strength=0.30)  # 1 (Row 1R SIEU THI & KHU VUI CHOI DONG NAI + orange/red canopy)
    m_roof = make_mat_materials_roof()  # 2 (sidewalk plinth & roof deck)
    m_led = make_mat_lamp_emissive()    # 3 (arcade soffit LEDs)
    bm = bmesh.new()

    # 1. Ground Concrete Plaza Plinth (W=44.0m, D=22.0m, Y=0.0..0.32m)
    gc.bm_add_box_uv_g(bm, (0.0, 0.16, 0.0), (44.00, 0.32, 22.00), 2, UV_MAT_CONCRETE, skip_bottom=True)

    # 2. Main 2-Story White/Silver Ribbed ACP Mall Volume (Upper floor overhangs recessed ground glass arcade!)
    # Ground recessed dark-blue glass retail arcade core (Z=-10.9..+6.55m, Y=0.32..4.55m)
    gc.bm_add_box_uv_g(
        bm, (0.0, 2.44, -2.18), (43.20, 4.24, 17.45), 0,
        uv_front=UV_VT_GLASS_1F, uv_back=UV_VT_ACP_WHITE,
        uv_left=UV_VT_ACP_WHITE, uv_right=UV_VT_ACP_WHITE,
        uv_top=UV_VT_ACP_WHITE, skip_bottom=True, skip_top=True,
    )
    # Recessed retail arcade structural mullions separating 5 wide glowing storefront bays along +Z (Z=+6.55..+7.30m)
    for mx in (-21.4, -12.6, -4.2, 4.2, 12.6, 21.4):
        gc.bm_add_box_uv_g(bm, (mx, 2.44, 6.92), (0.96, 4.24, 0.80), 0, UV_VT_ACP_WHITE, skip_bottom=True)
    # Upper 2nd-story white/silver ACP mall volume projecting cleanly over arcade (Z=-10.9..+7.3m, Y=4.55..10.45m)
    gc.bm_add_box_uv_g(
        bm, (0.0, 7.50, -1.80), (43.60, 5.90, 18.20), 0,
        uv_front=UV_VT_ACP_WHITE, uv_back=UV_VT_ACP_WHITE,
        uv_left=UV_VT_ACP_WHITE, uv_right=UV_VT_ACP_WHITE,
        uv_top=UV_VT_ACP_WHITE, skip_bottom=False,
    )

    # Full-Width Shaded Pedestrian Colonnade Apron & Bold Vertical ACP Piers (Z=+7.3..+9.4m)
    gc.bm_add_box_uv_g(bm, (0.0, 4.65, 8.35), (43.80, 0.42, 2.30), 0, UV_VT_ACP_WHITE)
    for px in (-21.4, -12.6, -4.2, 4.2, 12.6, 21.4):
        gc.bm_add_box_uv_g(bm, (px, 2.40, 9.25), (0.52, 4.16, 0.52), 0, UV_VT_ACP_WHITE, skip_bottom=True)
    # Warm under-arcade soffit lights
    for lx in (-16.8, -8.4, 0.0, 8.4, 16.8):
        gc.bm_add_box_uv_g(bm, (lx, 4.42, 8.40), (2.20, 0.06, 0.45), 3, (0.0, 0.0, 1.0, 1.0))

    # 3. Signature Curved Red/Orange Entrance Canopy Overhang projecting forward to Z=+11.0m!
    canopy_pts = [
        (-7.40, 4.95, 9.20),
        (-4.60, 5.75, 10.55),
        ( 0.00, 6.20, 11.00),
        ( 4.60, 5.75, 10.55),
        ( 7.40, 4.95, 9.20),
    ]
    thick_c = 0.56
    z_in = 7.30
    for i in range(len(canopy_pts) - 1):
        x0, y0, z0 = canopy_pts[i]
        x1, y1, z1 = canopy_pts[i + 1]
        gc.bm_add_quad_g(bm, (x0, y0, z0), (x1, y1, z1), (x1, y1, z_in), (x0, y0, z_in), UV_S5_SW_ORANGE, 1)
        gc.bm_add_quad_g(bm, (x0, y0 - thick_c, z_in), (x1, y1 - thick_c, z_in),
                         (x1, y1 - thick_c, z1), (x0, y0 - thick_c, z0), UV_S5_SW_WHITE, 1)
        gc.bm_add_quad_g(bm, (x0, y0 - thick_c, z0), (x1, y1 - thick_c, z1),
                         (x1, y1, z1), (x0, y0, z0), UV_S5_SW_RED, 1)

    # 4. Long Prominent Front-Facing (+Z) "SIEU THI & KHU VUI CHOI DONG NAI" Green-Yellow Fascia!
    add_sign_panel(bm, 0.0, 8.10, 7.48, 30.80, 3.10, 0.24, 1, UV_S5_SIEUTHI_DONGNAI, UV_S5_SW_MALL_GREEN, "Z", False)
    # Continuous green-and-yellow architectural accent stripe flanking fascia across full 44m facade!
    gc.bm_add_box_uv_g(bm, (0.0, 6.42, 7.36), (43.80, 0.34, 0.16), 1, UV_S5_SW_MALL_GREEN)
    gc.bm_add_box_uv_g(bm, (0.0, 6.66, 7.36), (43.80, 0.16, 0.16), 1, UV_S5_SW_YELLOW)

    # 5. Roof Parapet Cornice + 4 Rooftop Commercial HVAC Chiller Units (Y = 10.45..11.50m!)
    gc.bm_add_box_uv_g(bm, (0.0, 10.68, -1.80), (44.00, 0.46, 18.60), 0, UV_VT_ACP_WHITE)
    for hx in (-15.0, -5.0, 5.0, 15.0):
        gc.bm_add_box_uv_g(bm, (hx, 11.00, -2.50), (3.40, 1.00, 2.20), 0, UV_VT_CORR_SILVER, skip_bottom=True)

    return gc.export_world_glb(
        "Hero_BienHoa_PlazaWing", bm, [m_vt, m_sign, m_roof, m_led],
        os.path.join(HEROES_DIR, "hero_bienhoa_plaza_wing.glb"),
        orm_mat_map=ORM_MAP,
    )


def build_06_hero_tram_xang_bienhoa_dong():
    """6. hero_tram_xang_bienhoa_dong.glb (<=920 tris; LIVE FuelPadTrigger, W=24.6m, H=7.4m, D=17.4m).
    Drive-through fuel lane strictly clear across Z in [-7.5..-1.5m] below Y = 5.60m!
    Modern cantilevered orange-and-white petrol canopy, 2 outer pump islands w/ 4 diesel dispensers,
    back cashier/office block at Z in [+4.5..+8.5m], & glowing 'TRAM XANG DAU DONG NAI DONG' fascia on ALL 4 edges!
    """
    gc.clear_scene_safely()
    m_sign = make_mat_signs_km05(True, emission_strength=0.34)  # 0 (Row 0L TRAM XANG DAU DONG NAI DONG + orange/white/stripes)
    m_vt = make_mat_vungtau(0.18)                               # 1 (white ACP canopy/office + glazed cashier windows)
    m_ind = make_mat_industrial()                               # 2 (dispenser screens & rubber hoses)
    m_roof = make_mat_materials_roof()                          # 3 (concrete island pads)
    m_led = make_mat_lamp_emissive()                            # 4 (overhead soffit LEDs)
    bm = bmesh.new()

    # 1. Twin Parallel Fuel Pump Islands strictly OUTSIDE clear bus lane Z in [-7.50..-1.50m]!
    # Island A (front outer): Z = -8.10m, D = 0.88m -> Z in [-8.54..-7.66m] (strictly < -7.50m!)
    # Island B (inner):       Z = -0.82m, D = 0.88m -> Z in [-1.26..-0.38m] (strictly > -1.50m!)
    for iz in (-8.10, -0.82):
        gc.bm_add_box_uv_g(bm, (0.0, 0.11, iz), (19.60, 0.22, 0.88), 3, UV_MAT_CONCRETE, skip_bottom=True)
        for ex in (-9.98, 9.98):
            gc.bm_add_box_uv_g(bm, (ex, 0.12, iz), (0.36, 0.24, 0.92), 0, UV_S5_JERSEY_RW, skip_bottom=True)
            gc.bm_add_cyl_uv_g(bm, (ex, 0.56, iz), 0.08, 0.08, 0.72, axis_g="Y", segs=6, mat_idx=0, uv_box=UV_S5_SW_ORANGE)
        # 3 modern white-and-orange ACP structural canopy columns per island (Y = 0.22..5.70m)
        for cx in (-8.60, 0.0, 8.60):
            gc.bm_add_box_uv_g(bm, (cx, 2.96, iz), (0.50, 5.48, 0.50), 1, UV_VT_ACP_WHITE, skip_bottom=True)
            gc.bm_add_box_uv_g(bm, (cx, 0.72, iz), (0.56, 1.00, 0.56), 0, UV_S5_SW_ORANGE, skip_bottom=True)
            gc.bm_add_box_uv_g(bm, (cx, 5.26, iz), (0.56, 0.44, 0.56), 0, UV_S5_SW_ORANGE)
        # 2 detailed 3D diesel fuel dispensers per island (4 dispensers total!)
        for dx in (-4.30, 4.30):
            add_fuel_dispenser_km05(bm, dx, 0.22, iz, 0, UV_S5_SW_ORANGE, 2, UV_S5_SW_WHITE)

    # 2. Modern Cantilevered Orange-and-White Petrol Canopy (soffit strictly Y = 5.65m >= 5.60m!)
    # Covers Z in [-8.70..+1.70m] (D = 10.40m centered at Z = -3.50m, W = 24.60m!)
    gc.bm_add_box_uv_g(
        bm, (0.0, 6.20, -3.50), (24.60, 1.10, 10.40), 0,
        uv_front=UV_S5_SW_WHITE, uv_back=UV_S5_SW_WHITE,
        uv_left=UV_S5_SW_WHITE, uv_right=UV_S5_SW_WHITE,
        uv_top=UV_S5_SW_WHITE, uv_bottom=UV_S5_SW_WHITE,
    )
    # Recessed warm canopy soffit LED panels at Y = 5.63m (>= 5.60m clear_h!)
    for lx in (-7.2, 0.0, 7.2):
        for lz in (-5.6, -3.2):
            gc.bm_add_box_uv_g(bm, (lx, 5.63, lz), (2.40, 0.04, 0.62), 4, (0.0, 0.0, 1.0, 1.0))
    # Upper bold orange architectural crown reaching Y = 7.40m!
    gc.bm_add_box_uv_g(bm, (0.0, 7.05, -3.50), (24.70, 0.70, 10.50), 0, UV_S5_SW_ORANGE)

    # Bright Glowing "TRAM XANG DAU DONG NAI DONG" Fascia Signboards on ALL 4 Canopy Edges!
    # -Z (front highway edge), +Z (rear edge), -X (approach edge), +X (exit edge)
    add_sign_panel(bm, 0.0, 6.55, -8.78, 22.80, 1.56, 0.14, 0, UV_S5_FUEL_DONG, UV_S5_SW_ORANGE, "Z", False, flip_face=True)
    add_sign_panel(bm, 0.0, 6.55, 1.78, 22.80, 1.56, 0.14, 0, UV_S5_FUEL_DONG, UV_S5_SW_ORANGE, "Z", False, flip_face=False)
    add_sign_panel(bm, -12.38, 6.55, -3.50, 9.60, 1.56, 0.14, 0, UV_S5_FUEL_DONG, UV_S5_SW_ORANGE, "X", False, flip_face=True)
    add_sign_panel(bm, 12.38, 6.55, -3.50, 9.60, 1.56, 0.14, 0, UV_S5_FUEL_DONG, UV_S5_SW_ORANGE, "X", False, flip_face=False)

    # 3. Back Station Cashier & Convenience Office Block strictly at Z in [+4.50..+8.50m]!
    # Concrete office sidewalk curb (Z=+4.20..+8.70m -> Total D = 17.40m exact!)
    gc.bm_add_box_uv_g(bm, (0.0, 0.09, 6.45), (17.20, 0.18, 4.50), 3, UV_MAT_CONCRETE, skip_bottom=True)
    gc.bm_add_box_uv_g(bm, (0.0, 2.15, 6.50), (16.40, 3.94, 4.00), 1, UV_VT_ACP_WHITE, skip_bottom=True)
    # Recessed glazed storefront windows facing fuel lane (-Z side at Z=+4.50m!)
    for gx in (-5.0, 0.0, 5.0):
        gc.bm_add_quad_g(
            bm, (gx + 2.10, 0.35, 4.46), (gx - 2.10, 0.35, 4.46),
            (gx - 2.10, 3.15, 4.46), (gx + 2.10, 3.15, 4.46),
            UV_VT_GLASS_1F, 1,
        )
    # Bright orange office cornice overhang + rooftop AC condenser
    gc.bm_add_box_uv_g(bm, (0.0, 4.28, 6.20), (17.00, 0.42, 4.70), 0, UV_S5_SW_ORANGE)
    gc.bm_add_box_uv_g(bm, (-5.50, 4.82, 6.80), (1.35, 0.68, 0.90), 1, UV_VT_CORR_SILVER, skip_bottom=True)

    return gc.export_world_glb(
        "Hero_TramXang_BienHoaDong", bm, [m_sign, m_vt, m_ind, m_roof, m_led],
        os.path.join(HEROES_DIR, "hero_tram_xang_bienhoa_dong.glb"),
        orm_mat_map=ORM_MAP,
    )


def build_07_hero_tram_dung_bienhoa():
    """7. hero_tram_dung_bienhoa.glb (<=950 tris; LIVE RestBayTrigger +6h, W=28.0m, H=7.2m, D=16.0m).
    Deep front shaded drive-through canopy strictly clear across Z in [-7.5..-1.0m] below Y = 5.50m!
    Traditional Vietnamese pitched terracotta-tile pavilion roof over back passenger lounge/kiosk
    (Z in [+1.5..+8.0m]), seating benches & glowing 'TRAM DUNG NGHI XE KHACH BIEN HOA' teal-gold fascia!
    """
    gc.clear_scene_safely()
    m_sign = make_mat_signs_km05(True, emission_strength=0.34)  # 0 (Row 0R TRAM DUNG NGHI XE KHACH BIEN HOA + teal/yellow)
    m_vt = make_mat_vungtau(0.20)                               # 1 (cream stucco lounge, white ACP, glazed doors w/ night glow)
    m_roof = make_mat_materials_roof()                          # 2 (terracotta clay tile hip roof + concrete veranda + zinc steel)
    m_port = make_mat_port(0.0)                                 # 3 (warm timber/amber seating benches & counter)
    m_led = make_mat_lamp_emissive()                            # 4 (overhead coach-bay soffit LEDs)
    bm = bmesh.new()

    # 1. Outer Steel Canopy Support Columns strictly OUTSIDE clear coach bay Z in [-7.50..-1.00m]!
    # Front row at Z = -7.76m (D=0.38m -> inner face Z=-7.57m < -7.50m!); Rear row integrated at Z = +1.35m (> -1.00m!)
    for cx in (-12.60, -4.20, 4.20, 12.60):
        # Front slim structural steel-and-teal columns w/ concrete base collars
        gc.bm_add_box_uv_g(bm, (cx, 0.36, -7.76), (0.52, 0.72, 0.44), 2, UV_MAT_CONCRETE, skip_bottom=True)
        gc.bm_add_box_uv_g(bm, (cx, 3.16, -7.76), (0.36, 4.90, 0.36), 0, UV_S5_SW_TEAL, skip_bottom=True)
        # Rear canopy columns standing along passenger lounge veranda edge (Z = +1.35m)
        gc.bm_add_box_uv_g(bm, (cx, 2.90, 1.35), (0.42, 5.44, 0.42), 1, UV_VT_CREAM_STUCCO, skip_bottom=True)

    # 2. Deep Front Shaded Drive-Through Coach Canopy (W=28.0m, Z=-8.00..+1.70m, soffit Y=5.58m >= 5.50m!)
    gc.bm_add_box_uv_g(
        bm, (0.0, 6.18, -3.15), (28.00, 1.20, 9.70), 0,
        uv_front=UV_S5_SW_TEAL, uv_back=UV_S5_SW_TEAL,
        uv_left=UV_S5_SW_TEAL, uv_right=UV_S5_SW_TEAL,
        uv_top=UV_S5_SW_WHITE, uv_bottom=UV_S5_SW_WHITE,
    )
    # Warm recessed LED strips lighting parked 12m sleeper bus cleanly (Y = 5.55m >= 5.50m!)
    for lx in (-9.6, -3.2, 3.2, 9.6):
        gc.bm_add_box_uv_g(bm, (lx, 5.55, -4.20), (3.00, 0.05, 0.62), 4, (0.0, 0.0, 1.0, 1.0))
    # Gold architectural fascia moulding along top & bottom of canopy trim
    gc.bm_add_box_uv_g(bm, (0.0, 6.84, -3.15), (28.10, 0.14, 9.80), 0, UV_S5_SW_YELLOW)

    # Illuminated Teal-Gold "TRAM DUNG NGHI XE KHACH BIEN HOA" Fascia on front (-Z), rear (+Z) & approach sides!
    add_sign_panel(bm, 0.0, 6.20, -8.06, 25.40, 1.32, 0.12, 0, UV_S5_REST_BIENHOA, UV_S5_SW_TEAL, "Z", False, flip_face=True)
    add_sign_panel(bm, -14.06, 6.20, -3.15, 8.80, 1.32, 0.12, 0, UV_S5_REST_BIENHOA, UV_S5_SW_TEAL, "X", False, flip_face=True)
    add_sign_panel(bm, 14.06, 6.20, -3.15, 8.80, 1.32, 0.12, 0, UV_S5_REST_BIENHOA, UV_S5_SW_TEAL, "X", False, flip_face=False)

    # 3. Back Passenger Lounge, Refreshment Kiosk & Terracotta Pavilion (Z in [+1.50..+8.00m], veranda at Z=+0.20..+1.50m!)
    # Raised stone passenger veranda strictly starting at Z = +0.20m (keeps Z = -7.5..-1.0m 100% flush!)
    gc.bm_add_box_uv_g(bm, (0.0, 0.10, 4.10), (26.80, 0.20, 7.80), 2, UV_MAT_CONCRETE, skip_bottom=True)
    # Main passenger lounge & restroom/kiosk building (W=24.8m, D=6.1m, Z=+1.65..+7.75m, Y=0.20..4.55m)
    gc.bm_add_box_uv_g(bm, (0.0, 2.38, 4.70), (24.80, 4.36, 6.10), 1, UV_VT_CREAM_STUCCO, skip_bottom=True)
    # Glazed refreshment café & lounge windows facing parked coach (-Z side at Z=+1.65m)
    for gx in (-8.2, 0.0, 8.2):
        gc.bm_add_quad_g(
            bm, (gx + 3.10, 0.38, 1.61), (gx - 3.10, 0.38, 1.61),
            (gx - 3.10, 3.25, 1.61), (gx + 3.10, 3.25, 1.61),
            UV_VT_GLASS_1F, 1,
        )
    # Traditional Vietnamese Pitched Terracotta-Tile Pavilion Hip Roof crowning the lounge (Y=4.55..7.20m!)
    add_hip_roof(bm, 0.0, 4.70, 25.00, 6.20, 4.58, 2.62, 0.55, 2, UV_MAT_CLAY_TILE, 1, UV_VT_CREAM_STUCCO)

    # 4. Authentic Passenger Waiting Benches & Refreshment Counter along Shaded Veranda (Z = +0.85..+1.35m)
    for bx in (-9.2, -3.6, 3.6, 9.2):
        gc.bm_add_box_uv_g(bm, (bx, 0.62, 0.92), (2.20, 0.10, 0.52), 3, UV_P3_ALU_AMBER)
        gc.bm_add_box_uv_g(bm, (bx, 0.96, 1.15), (2.20, 0.42, 0.08), 3, UV_P3_ALU_AMBER)
        for lx in (-0.85, 0.85):
            gc.bm_add_box_uv_g(bm, (bx + lx, 0.40, 0.92), (0.14, 0.40, 0.46), 2, UV_MAT_CONCRETE, skip_bottom=True)
    # Central refreshment kiosk serving counter & rear rest-stop signboard
    gc.bm_add_box_uv_g(bm, (0.0, 0.66, 1.30), (3.40, 0.92, 0.58), 3, UV_P3_ALU_AMBER, skip_bottom=True)
    add_sign_panel(bm, 0.0, 3.92, 1.54, 11.40, 0.94, 0.10, 0, UV_S5_REST_BIENHOA, UV_S5_SW_TEAL, "Z", False, flip_face=True)

    return gc.export_world_glb(
        "Hero_TramDung_BienHoa", bm, [m_sign, m_vt, m_roof, m_port, m_led],
        os.path.join(HEROES_DIR, "hero_tram_dung_bienhoa.glb"),
        orm_mat_map=ORM_MAP,
    )


def build_08_hero_vungtau_roundabout_park():
    """8. hero_vungtau_roundabout_park.glb (<=760 tris; W=28.0m, H=4.8m, D=28.0m).
    Circular manicured roundabout island park: red-and-white stepped concrete curb perimeter,
    lush dark-green lawn mound, terraced pale-granite 3-tier circular water fountain w/ sparkling
    turquoise pool & ornamental perimeter planters (100% neutral civic architecture — ZERO flags/politics!).
    """
    gc.clear_scene_safely()
    m_sign = make_mat_signs_km05(False)  # 0 (red-white striped curb perimeter)
    m_ind = make_mat_industrial()        # 1 (lush dark-green lawn & trimmed ornamental shrubs)
    m_vt = make_mat_vungtau(0.0)         # 2 (pale granite circular fountain tiers & paving)
    m_port = make_mat_port(0.0)          # 3 (sparkling turquoise water pool & spray)
    m_roof = make_mat_materials_roof()   # 4 (granite planter rims)
    bm = bmesh.new()

    segs = 14
    # 1. Red-and-White Stepped Circular Concrete Curb Perimeter (R=14.0m -> W=28.0m x D=28.0m, Y=0.0..0.38m)
    gc.bm_add_cyl_uv_g(bm, (0.0, 0.19, 0.0), 14.00, 13.86, 0.38, axis_g="Y", segs=segs, mat_idx=0, uv_box=UV_S5_JERSEY_RW)

    # 2. Lush Dark-Green Manicured Circular Lawn Mound (R=13.55 -> 6.8m, rising smoothly Y=0.36..0.92m!)
    gc.bm_add_cyl_uv_g(bm, (0.0, 0.64, 0.0), 13.55, 6.80, 0.56, axis_g="Y", segs=segs, mat_idx=1, uv_box=UV_IND_EMERALD)
    # Pale-granite circular civic plaza terrace ringing the fountain (R=7.20m, Y=0.88..1.04m)
    gc.bm_add_cyl_uv_g(bm, (0.0, 0.96, 0.0), 7.20, 7.05, 0.16, axis_g="Y", segs=segs, mat_idx=2, uv_box=UV_VT_ACP_WHITE)

    # 3. Terraced Pale-Granite 3-Tier Circular Water Fountain (R=5.55m -> Y=1.04..4.80m!)
    # Outer circular granite fountain basin wall + shimmering turquoise water disk!
    gc.bm_add_cyl_uv_g(bm, (0.0, 1.34, 0.0), 5.55, 5.45, 0.60, axis_g="Y", segs=12, mat_idx=2, uv_box=UV_VT_ACP_WHITE)
    gc.bm_add_cyl_uv_g(bm, (0.0, 1.56, 0.0), 5.10, 5.10, 0.18, axis_g="Y", segs=12, mat_idx=3, uv_box=UV_P3_ALU_TEAL)
    # Tier 1 sculpted octagonal granite pedestal & wide water basin (Y=1.55..2.45m)
    gc.bm_add_cyl_uv_g(bm, (0.0, 1.88, 0.0), 1.45, 1.10, 0.68, axis_g="Y", segs=8, mat_idx=2, uv_box=UV_VT_ACP_WHITE, cap_ends=False)
    gc.bm_add_cyl_uv_g(bm, (0.0, 2.34, 0.0), 1.25, 2.85, 0.34, axis_g="Y", segs=10, mat_idx=2, uv_box=UV_VT_ACP_WHITE)
    gc.bm_add_cyl_uv_g(bm, (0.0, 2.50, 0.0), 2.55, 2.55, 0.08, axis_g="Y", segs=10, mat_idx=3, uv_box=UV_P3_ALU_TEAL)
    # Tier 2 middle pedestal & water bowl (Y=2.50..3.42m)
    gc.bm_add_cyl_uv_g(bm, (0.0, 2.84, 0.0), 0.92, 0.68, 0.68, axis_g="Y", segs=6, mat_idx=2, uv_box=UV_VT_ACP_WHITE, cap_ends=False)
    gc.bm_add_cyl_uv_g(bm, (0.0, 3.28, 0.0), 0.85, 1.85, 0.28, axis_g="Y", segs=8, mat_idx=2, uv_box=UV_VT_ACP_WHITE)
    gc.bm_add_cyl_uv_g(bm, (0.0, 3.41, 0.0), 1.62, 1.62, 0.06, axis_g="Y", segs=8, mat_idx=3, uv_box=UV_P3_ALU_TEAL)
    # Tier 3 upper finial pedestal, crown bowl & sparkling vertical turquoise water plume (Y=3.42..4.80m!)
    gc.bm_add_cyl_uv_g(bm, (0.0, 3.74, 0.0), 0.54, 0.36, 0.62, axis_g="Y", segs=6, mat_idx=2, uv_box=UV_VT_ACP_WHITE, cap_ends=False)
    gc.bm_add_cyl_uv_g(bm, (0.0, 4.10, 0.0), 0.45, 0.98, 0.22, axis_g="Y", segs=8, mat_idx=2, uv_box=UV_VT_ACP_WHITE)
    gc.bm_add_cyl_uv_g(bm, (0.0, 4.48, 0.0), 0.42, 0.08, 0.64, axis_g="Y", segs=6, mat_idx=3, uv_box=UV_P3_ALU_TEAL)

    # 4. 6 Ornamental Circular Granite Planters w/ Sculpted Shrub Mounds around Lawn Perimeter (R=10.2m!)
    for pi in range(6):
        ang = pi * (math.pi / 3.0) + (math.pi / 6.0)
        px, pz = 10.20 * math.cos(ang), 10.20 * math.sin(ang)
        gc.bm_add_cyl_uv_g(bm, (px, 0.80, pz), 1.38, 1.46, 0.44, axis_g="Y", segs=6, mat_idx=4, uv_box=UV_MAT_CONCRETE)
        gc.bm_add_cyl_uv_g(bm, (px, 1.30, pz), 1.24, 0.62, 0.58, axis_g="Y", segs=6, mat_idx=1, uv_box=UV_IND_EMERALD)

    return gc.export_world_glb(
        "Hero_VungTau_RoundaboutPark", bm, [m_sign, m_ind, m_vt, m_port, m_roof],
        os.path.join(HEROES_DIR, "hero_vungtau_roundabout_park.glb"),
        orm_mat_map=ORM_MAP,
    )


def build_09_hero_vungtau_office_tower_nw():
    """9. hero_vungtau_office_tower_nw.glb (<=680 tris; W=22m, H=22.0m, D=16m).
    Stop 43 NW 5-story cream & vertical-fin green-blue glass commercial office tower with
    projecting concrete pilasters, recessed curtain-wall bays & mechanical penthouse!
    """
    gc.clear_scene_safely()
    m_vt = make_mat_vungtau(0.22)       # 0 (TL blue-green curtain glass + night glow + BR cream stucco + TR ACP)
    m_roof = make_mat_materials_roof()  # 1 (ground concrete plinth)
    bm = bmesh.new()

    # 1. Ground Stone Podium Plinth (W=22.0m, D=16.0m, Y=0.0..0.36m)
    gc.bm_add_box_uv_g(bm, (0.0, 0.18, 0.0), (22.00, 0.36, 16.00), 1, UV_MAT_CONCRETE, skip_bottom=True)

    # 2. 5-Story Recessed Blue-Green Curtain-Wall Office Core (W=21.2m, D=15.0m, Y=0.36..19.20m)
    # 2 stacked tiers (Ground+F2, F3..F5) for sharp undistorted mullion rhythm!
    gc.bm_add_box_uv_g(
        bm, (0.0, 4.10, 0.0), (20.80, 7.48, 14.60), 0,
        uv_front=UV_VT_GLASS_2F, uv_back=UV_VT_GLASS_2F,
        uv_left=UV_VT_GLASS_2F, uv_right=UV_VT_GLASS_2F,
        uv_top=UV_VT_CREAM_STUCCO, skip_bottom=True, skip_top=True,
    )
    gc.bm_add_box_uv_g(
        bm, (0.0, 13.52, 0.0), (20.80, 11.36, 14.60), 0,
        uv_front=UV_VT_GLASS_CURTAIN, uv_back=UV_VT_GLASS_CURTAIN,
        uv_left=UV_VT_GLASS_CURTAIN, uv_right=UV_VT_GLASS_CURTAIN,
        uv_top=UV_VT_CREAM_STUCCO, skip_bottom=True,
    )

    # 3. Bold Projecting Vertical Cream Concrete Pilaster Fins framing curtain-wall bays!
    for px in (-10.60, -7.06, -3.53, 0.0, 3.53, 7.06, 10.60):
        for sz in (-7.42, 7.42):
            gc.bm_add_box_uv_g(bm, (px, 9.78, sz), (0.68, 18.84, 0.62), 0, UV_VT_CREAM_STUCCO, skip_bottom=True)
    for pz in (-3.65, 0.0, 3.65):
        for sx in (-10.52, 10.52):
            gc.bm_add_box_uv_g(bm, (sx, 9.78, pz), (0.62, 18.84, 0.68), 0, UV_VT_CREAM_STUCCO, skip_bottom=True)

    # Rhythmic Horizontal Cream Spandrel Cornice Ledges between all 5 floors + Entrance Portico Canopy!
    for sy in (4.10, 7.85, 11.65, 15.45, 19.36):
        h_band = 0.56 if sy > 19.0 else 0.34
        w_ext = 22.00 if sy > 19.0 else 21.65
        d_ext = 16.00 if sy > 19.0 else 15.65
        gc.bm_add_box_uv_g(bm, (0.0, sy, 0.0), (w_ext, h_band, d_ext), 0, UV_VT_CREAM_STUCCO)
    # Modern front entrance portico canopy (+Z = +7.5..+9.4m -> wait keep D<=16.0m! Recessed lobby + overhang within Z<=8.0m!)
    gc.bm_add_box_uv_g(bm, (0.0, 4.10, 7.45), (7.60, 0.38, 1.10), 0, UV_VT_ACP_WHITE)

    # 4. Rooftop Parapet, Mechanical Penthouse Box & HVAC Units reaching exact Y = 22.00m!
    gc.bm_add_box_uv_g(bm, (0.0, 20.80, -0.40), (11.20, 2.40, 8.20), 0, UV_VT_CREAM_STUCCO, skip_bottom=True)
    gc.bm_add_box_uv_g(bm, (0.0, 21.88, -0.40), (11.70, 0.24, 8.70), 0, UV_VT_ACP_WHITE)
    for ax in (-7.4, 7.4):
        gc.bm_add_box_uv_g(bm, (ax, 20.15, -1.20), (1.80, 1.00, 1.40), 0, UV_VT_CORR_SILVER, skip_bottom=True)

    return gc.export_world_glb(
        "Hero_VungTau_OfficeTower_NW", bm, [m_vt, m_roof],
        os.path.join(HEROES_DIR, "hero_vungtau_office_tower_nw.glb"),
        orm_mat_map=ORM_MAP,
    )


def build_10_hero_kcn_bienhoa_gateway():
    """10. hero_kcn_bienhoa_gateway.glb (<=520 tris; W=24.0m, H=8.5m, D=6.0m).
    Stop 46 iconic angled white-concrete KCN Bien Hoa Gateway: twin swept diagonal wing pylons
    (clear_W >= 14.0m, clear_H >= 5.6m!), upper fascia beam mapped to 'KHU CONG NGHIEP BIEN HOA'
    (Row 2L) & compact glass guard booth on +X outer leg!
    """
    gc.clear_scene_safely()
    m_vt = make_mat_vungtau(0.14)   # 0 (white ACP / flyover concrete swept pylons + guardhouse glazing)
    m_sign = make_mat_signs_km05(True, emission_strength=0.32)  # 1 (Row 2L KHU CONG NGHIEP BIEN HOA + royal blue accents)
    m_roof = make_mat_materials_roof()  # 2 (concrete plinths)
    bm = bmesh.new()

    # 1. Twin Swept Diagonal White-Concrete Wing Pylons strictly OUTSIDE |X| >= 7.20m (clear_W = 14.40m >= 14.0m!)
    for side in (-1.0, 1.0):
        # Heavy concrete pedestal base (inner face at |X| = 7.25m > 7.00m!)
        gc.bm_add_box_uv_g(bm, (side * 8.45, 0.35, 0.0), (2.40, 0.70, 2.80), 2, UV_MAT_CONCRETE, skip_bottom=True)
        # Swept diagonal white-concrete wing pylon leaning outward gracefully (Y = 0.70..8.15m)
        x_b0, x_b1 = sorted((side * 7.35, side * 9.35))
        x_t0, x_t1 = sorted((side * 9.25, side * 11.65))
        bot_r = [(x_b0, 1.15), (x_b1, 1.15), (x_b1, -1.15), (x_b0, -1.15)]
        top_r = [(x_t0, 0.92), (x_t1, 0.92), (x_t1, -0.92), (x_t0, -0.92)]
        add_loft_quad_prism(bm, bot_r, 0.70, top_r, 8.15, UV_VT_ACP_WHITE, UV_VT_ACP_WHITE, 0, cap_top=True)
        # Bold royal-blue diagonal architectural accent fin strip on outer wing edge
        add_lite_strut(bm, (side * 9.48, 0.80, 0.0), (side * 11.78, 8.10, 0.0), 0.36, 1, UV_S5_SW_ROYAL)

    # 2. Elevated Architectural Gateway Span Beam (bottom soffit strictly Y = 5.80m >= 5.60m!)
    gc.bm_add_box_uv_g(bm, (0.0, 6.95, 0.0), (22.20, 2.30, 1.65), 0, UV_VT_ACP_WHITE)
    # Sculpted cantilevered winged top canopy blade spanning full W = 24.00m (Y = 8.10..8.50m!)
    gc.bm_add_box_uv_g(bm, (0.0, 8.30, 0.0), (24.00, 0.40, 2.40), 0, UV_VT_ACP_WHITE)
    gc.bm_add_box_uv_g(bm, (0.0, 5.84, 0.0), (21.60, 0.16, 1.72), 1, UV_S5_SW_ROYAL)
    # Underside architectural center soffit panel & ribs strictly at Y = 5.74m (>= 5.60m!) across central span
    gc.bm_add_box_uv_g(bm, (0.0, 5.76, 0.0), (10.40, 0.04, 1.20), 0, UV_VT_ACP_WHITE)

    # Illuminated Front (+Z) & Back (-Z) "KHU CONG NGHIEP BIEN HOA" Signboards (Y = 5.95..8.00m >= 5.60m!)
    add_sign_panel(bm, 0.0, 6.98, 0.0, 14.80, 2.02, 1.78, 1, UV_S5_KCN_BIENHOA, UV_S5_SW_ROYAL, "Z", double_faced=True)

    # 3. Compact Glass-Walled Security Guardhouse Booth tucked cleanly on +X Outer Leg (X=+9.10..+11.90m, D=5.6m!)
    gc.bm_add_box_uv_g(bm, (10.50, 0.14, 0.0), (2.95, 0.28, 5.80), 2, UV_MAT_CONCRETE, skip_bottom=True)
    gc.bm_add_box_uv_g(bm, (10.50, 1.68, 0.0), (2.60, 2.80, 4.40), 0, UV_VT_GLASS_1F, skip_bottom=True)
    gc.bm_add_box_uv_g(bm, (10.50, 0.68, 0.0), (2.66, 0.80, 4.46), 0, UV_VT_ACP_WHITE, skip_bottom=True)
    gc.bm_add_box_uv_g(bm, (10.50, 3.22, 0.0), (3.10, 0.28, 5.40), 1, UV_S5_SW_ROYAL)

    return gc.export_world_glb(
        "Hero_KCN_BienHoa_Gateway", bm, [m_vt, m_sign, m_roof],
        os.path.join(HEROES_DIR, "hero_kcn_bienhoa_gateway.glb"),
        orm_mat_map=ORM_MAP,
    )


# ===========================================================================
# B. 10 STAGE-5 BUILDINGS / INDUSTRIAL / BELT-3 (assets/world_vn/buildings/)
# ===========================================================================

def build_11_kit_vn_dongnai_toll_canopy():
    """11. kit_vn_dongnai_toll_canopy.glb (<=580 tris; W=26.0m, H=7.5m, D=12.0m, clear_H>=5.5m).
    Stop 38 East-Bank neutral dark-grey cantilevered steel checkpoint/toll roof with 3 streamlined
    concrete bullnose booth islands (red-white striped noses from Row 5R) — overhead-open!
    """
    gc.clear_scene_safely()
    m_br = make_mat_bridge_river()      # 0 (dark-grey structural steel toll roof)
    m_vt = make_mat_vungtau(0.14)       # 1 (silver fascia, concrete curbs, glazed booth cabins)
    m_sign = make_mat_signs_km05(False) # 2 (Row 5R red-white diagonal-striped bullnose crash noses!)
    m_led = make_mat_lamp_emissive()    # 3 (warm toll lane soffit LEDs)
    bm = bmesh.new()

    # 1. Three Streamlined Concrete Bullnose Booth Islands at X = -11.4, 0.0, +11.4m
    # Leaves TWO wide clear 9.3m multi-lane openings at X in [-10.35..-1.05] & [+1.05..+10.35], clear_H=5.60m!
    for ix in (-11.40, 0.0, 11.40):
        # Main concrete island curb plinth (W=2.06m, D=8.40m, Y=0.0..0.32m)
        gc.bm_add_box_uv_g(bm, (ix, 0.16, 0.0), (2.06, 0.32, 8.40), 1, UV_VT_CONC_FLYOVER, skip_bottom=True)
        # Streamlined tapered concrete bullnose crash attenuators at BOTH +Z and -Z ends (Z=+-4.2..+-5.95m -> D=11.9m!)
        pts_nose_pos = [
            (ix - 0.42, 5.95), (ix + 0.42, 5.95),
            (ix + 0.98, 4.20), (ix - 0.98, 4.20),
        ]
        pts_nose_neg = [
            (ix - 0.98, -4.20), (ix + 0.98, -4.20),
            (ix + 0.42, -5.95), (ix - 0.42, -5.95),
        ]
        gc.bm_add_prism_g(bm, pts_nose_pos, 0.0, 1.05, uv_side=UV_S5_JERSEY_RW, uv_cap=UV_S5_SW_WHITE, mat_idx=2)
        gc.bm_add_prism_g(bm, pts_nose_neg, 0.0, 1.05, uv_side=UV_S5_JERSEY_RW, uv_cap=UV_S5_SW_WHITE, mat_idx=2)
        # Compact glazed operator checkpoint booth seated on island (Y=0.32..3.05m)
        gc.bm_add_box_uv_g(bm, (ix, 1.00, 0.0), (1.46, 1.36, 3.60), 1, UV_VT_ACP_WHITE, skip_bottom=True)
        gc.bm_add_box_uv_g(bm, (ix, 2.28, 0.0), (1.42, 1.24, 3.45), 1, UV_VT_GLASS_1F)
        gc.bm_add_box_uv_g(bm, (ix, 3.00, 0.0), (1.68, 0.22, 4.00), 0, UV_BR_BARGE_HULL)
        # Twin dark-grey tubular steel roof columns rising from booth ends to canopy soffit (Y=0.32..5.65m)
        for cz in (-2.70, 2.70):
            gc.bm_add_box_uv_g(bm, (ix, 2.98, cz), (0.38, 5.34, 0.38), 0, UV_BR_BARGE_HULL, skip_bottom=True)

    # 2. Neutral Dark-Grey Cantilevered Steel Checkpoint/Toll Roof (W=26.0m, D=12.0m, soffit strictly Y=5.62m >= 5.50m!)
    gc.bm_add_box_uv_g(bm, (0.0, 6.26, 0.0), (26.00, 1.28, 12.00), 0, UV_BR_BARGE_HULL)
    # Sleek tapered corrugated silver architectural upper deck crown (Y=6.90..7.50m!)
    gc.bm_add_box_uv_g(bm, (0.0, 7.20, 0.0), (24.40, 0.60, 10.20), 1, UV_VT_CORR_SILVER, skip_bottom=True)
    # Recessed warm lane soffit LED strips strictly at Y=5.60m (>= 5.50m!)
    for lx in (-5.70, 5.70):
        for lz in (-2.40, 2.40):
            gc.bm_add_box_uv_g(bm, (lx, 5.60, lz), (3.40, 0.04, 0.56), 3, (0.0, 0.0, 1.0, 1.0))

    return gc.export_world_glb(
        "Kit_VN_DongNai_TollCanopy", bm, [m_br, m_vt, m_sign, m_led],
        os.path.join(BUILDINGS_DIR, "kit_vn_dongnai_toll_canopy.glb"),
        orm_mat_map=ORM_MAP,
    )


def build_12_kit_vn_bienhoa_shophouse_4f_cream():
    """12. kit_vn_bienhoa_shophouse_4f_cream.glb (<=560 tris; W=16.0m, H=15.5m, D=12.5m).
    Stop 41 4-story cream urban commercial corner building with recessed glass ground showroom,
    3 upper shuttered balcony floors, terracotta coping & stainless rooftop water tank!
    """
    gc.clear_scene_safely()
    m_vt = make_mat_vungtau(0.18)       # 0 (cream stucco + ground showroom glass + silver roof tank)
    m_fres = make_mat_facades_res(0.14) # 1 (3 upper shuttered balcony floors)
    m_roof = make_mat_materials_roof()  # 2 (terracotta coping eaves & concrete sidewalk)
    m_ind = make_mat_industrial()       # 3 (wrought-iron balcony railings)
    bm = bmesh.new()

    # 1. Corner Sidewalk Plinth (W=16.0m, D=12.5m, Y=0.0..0.24m)
    gc.bm_add_box_uv_g(bm, (0.0, 0.12, 0.0), (16.00, 0.24, 12.50), 2, UV_MAT_CONCRETE, skip_bottom=True)

    # 2. Ground-Floor Commercial Showroom Base (recessed glazed showroom behind projecting cream columns!)
    gc.bm_add_box_uv_g(
        bm, (0.0, 2.17, -0.50), (15.10, 3.86, 10.90), 0,
        uv_front=UV_VT_GLASS_1F, uv_back=UV_VT_CREAM_STUCCO,
        uv_left=UV_VT_CREAM_STUCCO, uv_right=UV_VT_CREAM_STUCCO,
        uv_top=UV_VT_CREAM_STUCCO, skip_bottom=True, skip_top=True,
    )
    # Projecting cream storefront framing piers creating genuine 0.65m 3D shadow recess around showroom glazing!
    for px in (-7.42, 0.0, 7.42):
        gc.bm_add_box_uv_g(bm, (px, 2.17, 5.26), (0.86, 3.86, 0.68), 0, UV_VT_CREAM_STUCCO, skip_bottom=True)
    # Projecting cream entrance awning canopy
    gc.bm_add_box_uv_g(bm, (0.0, 3.92, 5.95), (15.80, 0.30, 0.90), 0, UV_VT_ACP_WHITE)

    # 3. Three Upper Shuttered Balcony Floors (Y=4.10..13.80m -> 3 floors x 3.23m)
    gc.bm_add_box_uv_g(
        bm, (0.0, 8.95, -0.20), (15.40, 9.70, 11.40), 1,
        uv_front=UV_FRES_BALC_CREAM, uv_back=UV_FRES_BALC_CREAM,
        uv_left=UV_FRES_BALC_CREAM, uv_right=UV_FRES_BALC_CREAM,
        uv_top=UV_FRES_BALC_CREAM, skip_bottom=True,
    )
    # Corner & central cream architectural pilasters
    for px in (-7.65, 0.0, 7.65):
        gc.bm_add_box_uv_g(bm, (px, 8.95, 5.56), (0.58, 9.70, 0.34), 0, UV_VT_CREAM_STUCCO, skip_bottom=True)
    # Projecting 3D balcony slabs & wrought-iron rails on Floors 2, 3 & 4!
    for by in (4.10, 7.35, 10.60):
        gc.bm_add_box_uv_g(bm, (0.0, by, 5.92), (14.80, 0.18, 0.94), 0, UV_VT_CREAM_STUCCO)
        gc.bm_add_box_uv_g(bm, (0.0, by + 0.88, 6.32), (14.80, 0.06, 0.06), 3, UV_IND_TIRE)
        for rx in (-7.2, -3.6, 0.0, 3.6, 7.2):
            gc.bm_add_box_uv_g(bm, (rx, by + 0.48, 6.32), (0.06, 0.84, 0.06), 3, UV_IND_TIRE)

    # 4. Terracotta Clay-Tile Perimeter Eave Coping, Roof Parapet & Rooftop Stainless Water Tank (Y=13.8..15.5m!)
    add_solid_sloped_slab_z(bm, -8.00, 8.00, 13.78, 6.24, 14.52, 5.10, 0.12, 2, UV_MAT_CLAY_TILE, 0, UV_VT_CREAM_STUCCO)
    gc.bm_add_box_uv_g(bm, (0.0, 14.28, -0.20), (15.40, 0.96, 11.40), 0, UV_VT_CREAM_STUCCO, skip_bottom=True)
    # Rooftop stainless Inox cylindrical water tank on steel stand (authentic Vietnamese skyline icon! Y=15.5m!)
    gc.bm_add_box_uv_g(bm, (-4.20, 14.70, -2.40), (1.35, 0.42, 1.35), 2, UV_MAT_ZINC_CORR, skip_bottom=True)
    gc.bm_add_cyl_uv_g(bm, (-4.20, 15.02, -2.40), 0.48, 0.48, 1.75, axis_g="X", segs=8, mat_idx=0, uv_box=UV_VT_ACP_WHITE)
    # Rooftop mechanical stairhead bulkhead
    gc.bm_add_box_uv_g(bm, (3.80, 14.95, -2.20), (3.80, 1.10, 3.20), 0, UV_VT_CREAM_STUCCO, skip_bottom=True)

    return gc.export_world_glb(
        "Kit_VN_BienHoa_Shophouse_4F_Cream", bm, [m_vt, m_fres, m_roof, m_ind],
        os.path.join(BUILDINGS_DIR, "kit_vn_bienhoa_shophouse_4f_cream.glb"),
        orm_mat_map=ORM_MAP,
    )


def build_13_kit_vn_vungtau_fuel_canopy_nw():
    """13. kit_vn_vungtau_fuel_canopy_nw.glb (<=640 tris; W=20.0m, H=6.8m, D=14.0m).
    Stop 42 NW green-and-red scenic petrol canopy mapped to 'TRAM XANG BAC VUNG TAU' (Row 4R)
    + pump islands + cashier office!
    """
    gc.clear_scene_safely()
    m_sign = make_mat_signs_km05(True, emission_strength=0.28)  # 0 (Row 4R TRAM XANG BAC VUNG TAU + green/red)
    m_vt = make_mat_vungtau(0.16)                               # 1 (cream office + glass)
    m_ind = make_mat_industrial()                               # 2 (dispenser meters & hoses)
    m_roof = make_mat_materials_roof()                          # 3 (concrete apron & island pads)
    m_led = make_mat_lamp_emissive()                            # 4 (soffit LEDs)
    bm = bmesh.new()

    # 1. Forecourt Concrete Apron (W=20.0m, D=14.0m, Y=0.0..0.14m)
    gc.bm_add_box_uv_g(bm, (0.0, 0.07, 0.0), (20.00, 0.14, 14.00), 3, UV_MAT_CONCRETE, skip_bottom=True)

    # 2. Two Pump Islands + Forest-Green Steel Canopy Columns + 4 Dispensers (Z = -0.2m & +4.2m)
    for iz in (-0.20, 4.20):
        gc.bm_add_box_uv_g(bm, (0.0, 0.24, iz), (14.40, 0.20, 0.88), 3, UV_MAT_CONCRETE, skip_bottom=True)
        for cx in (-5.60, 5.60):
            gc.bm_add_box_uv_g(bm, (cx, 2.75, iz), (0.46, 4.82, 0.46), 0, UV_S5_SW_GREEN, skip_bottom=True)
            gc.bm_add_box_uv_g(bm, (cx, 0.72, iz), (0.52, 0.80, 0.52), 0, UV_S5_SW_RED, skip_bottom=True)
        for dx in (-2.40, 2.40):
            add_fuel_dispenser_km05(bm, dx, 0.34, iz, 0, UV_S5_SW_GREEN, 2, UV_S5_SW_WHITE)

    # 3. Bold Green-and-Red Scenic Petrol Canopy (W=20.0m, Z=-2.4..+6.8m, Y=5.12..6.80m!)
    gc.bm_add_box_uv_g(
        bm, (0.0, 5.96, 2.20), (20.00, 1.68, 9.20), 0,
        uv_front=UV_S5_SW_GREEN, uv_back=UV_S5_SW_GREEN,
        uv_left=UV_S5_SW_GREEN, uv_right=UV_S5_SW_GREEN,
        uv_top=UV_S5_SW_WHITE, uv_bottom=UV_S5_SW_WHITE,
    )
    gc.bm_add_box_uv_g(bm, (0.0, 5.26, 2.20), (20.08, 0.28, 9.28), 0, UV_S5_SW_RED)
    for lx in (-5.5, 0.0, 5.5):
        gc.bm_add_box_uv_g(bm, (lx, 5.10, 2.00), (2.20, 0.04, 0.56), 4, (0.0, 0.0, 1.0, 1.0))

    # Crisp Emissive "TRAM XANG BAC VUNG TAU" Fascia on Front (+Z) & Side Approaches!
    add_sign_panel(bm, 0.0, 5.98, 6.86, 17.60, 1.48, 0.12, 0, UV_S5_FUEL_BAC_VT, UV_S5_SW_GREEN, "Z", False)
    add_sign_panel(bm, -10.06, 5.98, 2.20, 8.20, 1.48, 0.12, 0, UV_S5_FUEL_BAC_VT, UV_S5_SW_GREEN, "X", False, flip_face=True)
    add_sign_panel(bm, 10.06, 5.98, 2.20, 8.20, 1.48, 0.12, 0, UV_S5_FUEL_BAC_VT, UV_S5_SW_GREEN, "X", False, flip_face=False)

    # 4. Rear Cashier & Station Office Block (Z = -6.8..-3.8m, W=14.0m, H=4.1m)
    gc.bm_add_box_uv_g(bm, (0.0, 2.10, -5.30), (14.00, 3.92, 3.00), 1, UV_VT_CREAM_STUCCO, skip_bottom=True)
    gc.bm_add_quad_g(bm, (-5.2, 0.32, -3.76), (5.2, 0.32, -3.76), (5.2, 3.00, -3.76), (-5.2, 3.00, -3.76), UV_VT_GLASS_1F, 1)
    gc.bm_add_box_uv_g(bm, (0.0, 4.18, -5.20), (14.50, 0.32, 3.40), 0, UV_S5_SW_GREEN)

    return gc.export_world_glb(
        "Kit_VN_VungTau_FuelCanopy_NW", bm, [m_sign, m_vt, m_ind, m_roof, m_led],
        os.path.join(BUILDINGS_DIR, "kit_vn_vungtau_fuel_canopy_nw.glb"),
        orm_mat_map=ORM_MAP,
    )


def build_14_kit_vn_kcn_showroom_white_blue():
    """14. kit_vn_kcn_showroom_white_blue.glb (<=560 tris; W=26.0m, H=9.5m, D=15.0m).
    Stop 45 NW modern white-ACP & royal-blue-fascia commercial vehicle showroom mapped to
    'SHOWROOM CO KHI BIEN HOA' (Row 2R) w/ wide display windows & angled overhang!
    """
    gc.clear_scene_safely()
    m_vt = make_mat_vungtau(0.20)                               # 0 (white ACP + wide panoramic showroom glass w/ night glow)
    m_sign = make_mat_signs_km05(True, emission_strength=0.30)  # 1 (Row 2R SHOWROOM CO KHI BIEN HOA + royal blue fascia)
    m_roof = make_mat_materials_roof()                          # 2 (concrete lot plinth & rear zinc roof)
    bm = bmesh.new()

    # 1. Showroom Display Concrete Apron (W=26.0m, D=15.0m, Y=0.0..0.24m)
    gc.bm_add_box_uv_g(bm, (0.0, 0.12, 0.0), (26.00, 0.24, 15.00), 2, UV_MAT_CONCRETE, skip_bottom=True)

    # 2. Modern White-ACP Showroom Main Volume (recessed panoramic double-height glass behind white ACP frame!)
    # Recessed lower panoramic display glazing volume (Z=-7.3..+4.55m, Y=0.24..6.10m)
    gc.bm_add_box_uv_g(
        bm, (0.0, 3.17, -1.38), (25.10, 5.86, 11.85), 0,
        uv_front=UV_VT_GLASS_2F, uv_back=UV_VT_ACP_WHITE,
        uv_left=UV_VT_ACP_WHITE, uv_right=UV_VT_ACP_WHITE,
        uv_top=UV_VT_CORR_SILVER, skip_bottom=True, skip_top=True,
    )
    # Upper white-ACP showroom spandrel head & roof mass overhanging panoramic glass (Z=-7.3..+5.1m, Y=6.10..8.65m)
    gc.bm_add_box_uv_g(
        bm, (0.0, 7.38, -1.10), (25.40, 2.56, 12.40), 0,
        uv_front=UV_VT_ACP_WHITE, uv_back=UV_VT_ACP_WHITE,
        uv_left=UV_VT_ACP_WHITE, uv_right=UV_VT_ACP_WHITE,
        uv_top=UV_VT_CORR_SILVER, skip_bottom=False,
    )
    # Sleek projecting vertical white-ACP showroom frame piers creating real 0.65m display recess!
    for px in (-12.45, -4.15, 4.15, 12.45):
        gc.bm_add_box_uv_g(bm, (px, 3.17, 4.88), (0.68, 5.86, 0.72), 0, UV_VT_ACP_WHITE, skip_bottom=True)

    # 3. Bold Royal-Blue Architectural Upper Fascia + Angled Aerodynamic Entrance Overhang Canopy!
    gc.bm_add_box_uv_g(bm, (0.0, 7.95, 5.26), (25.90, 2.20, 0.34), 1, UV_S5_SW_ROYAL)
    # Angled cantilevered white-and-blue roof blade projecting forward to Z=+7.50m, rising to Y=9.50m!
    add_solid_sloped_slab_z(bm, -13.00, 13.00, 9.50, 7.50, 8.70, 4.20, 0.36, 0, UV_VT_ACP_WHITE, 1, UV_S5_SW_ROYAL)
    # Diagonal steel tension rods supporting angled showroom canopy
    for rx in (-11.6, 0.0, 11.6):
        add_lite_strut(bm, (rx, 5.80, 5.20), (rx, 9.10, 7.15), 0.16, 0, UV_VT_ACP_WHITE)

    # Crisp Illuminated Front-Facing (+Z) "SHOWROOM CO KHI BIEN HOA" Signboard!
    add_sign_panel(bm, 0.0, 7.95, 5.48, 17.80, 2.02, 0.16, 1, UV_S5_SHOWROOM_CK, UV_S5_SW_ROYAL, "Z", False)

    return gc.export_world_glb(
        "Kit_VN_KCN_Showroom_WhiteBlue", bm, [m_vt, m_sign, m_roof],
        os.path.join(BUILDINGS_DIR, "kit_vn_kcn_showroom_white_blue.glb"),
        orm_mat_map=ORM_MAP,
    )


def build_15_kit_vn_kcn_factory_white_tall():
    """15. kit_vn_kcn_factory_white_tall.glb (<=540 tris; W=32.0m, H=16.0m, D=20.0m).
    Stop 46 NW tall multi-story white industrial factory w/ concrete grid piers, louvered ventilation
    bands, external steel stairs & roof exhaust monitors (STRICTLY ZERO BRAND TEXT!).
    """
    gc.clear_scene_safely()
    m_vt = make_mat_vungtau(0.0)        # 0 (white ACP/factory panels + concrete piers + silver roof)
    m_ind = make_mat_industrial()       # 1 (louvered ventilation bands)
    m_roof = make_mat_materials_roof()  # 2 (concrete plinth & external steel stairs)
    m_port = make_mat_port(0.0)         # 3 (ground loading shutters)
    bm = bmesh.new()

    # 1. Industrial Concrete Pad (W=32.0m, D=20.0m, Y=0.0..0.34m)
    gc.bm_add_box_uv_g(bm, (0.0, 0.17, 0.0), (32.00, 0.34, 20.00), 2, UV_MAT_CONCRETE, skip_bottom=True)

    # 2. Tall Multi-Story White Industrial Factory Hull (W=29.2m, D=18.8m, X=-1.2m, Y=0.34..13.20m)
    gc.bm_add_box_uv_g(bm, (-1.20, 6.77, 0.0), (29.20, 12.86, 18.80), 0, UV_VT_ACP_WHITE, skip_bottom=True)

    # Concrete structural grid pilasters along +Z & -Z facades
    for px in (-15.70, -10.00, -4.20, 1.60, 7.40, 13.30):
        for sz in (-9.46, 9.46):
            gc.bm_add_box_uv_g(bm, (px, 6.77, sz), (0.64, 12.86, 0.36), 0, UV_VT_CONC_FLYOVER, skip_bottom=True)
    # Three continuous horizontal louvered industrial ventilation window bands along front & rear!
    for ly in (5.20, 8.60, 11.75):
        gc.bm_add_box_uv_g(bm, (-1.20, ly, 9.44), (28.40, 1.45, 0.12), 1, UV_IND_MESH)
        gc.bm_add_box_uv_g(bm, (-1.20, ly, -9.44), (28.40, 1.45, 0.12), 1, UV_IND_MESH)
    # Ground-floor metal rolling dock shutters along +Z
    for dx in (-7.10, 4.50):
        gc.bm_add_box_uv_g(bm, (dx, 2.20, 9.44), (4.60, 3.70, 0.14), 3, UV_P3_WH_SHUTTER, skip_bottom=True)

    # 3. External Galvanized Steel Access Staircase & Mid-Landings along +X Flank (X=+13.4..+15.9m!)
    for ly in (4.50, 9.00):
        gc.bm_add_box_uv_g(bm, (14.65, ly, 0.0), (2.40, 0.18, 3.20), 2, UV_MAT_ZINC_CORR)
    for lx in (13.60, 15.70):
        for lz in (-1.50, 1.50):
            add_lite_strut(bm, (lx, 0.34, lz), (lx, 10.20, lz), 0.14, 2, UV_MAT_ZINC_CORR)
    add_lite_strut(bm, (14.65, 0.34, 5.40), (14.65, 4.50, 1.50), 0.30, 2, UV_MAT_ZINC_CORR)
    add_lite_strut(bm, (14.65, 4.50, -1.50), (14.65, 9.00, -5.40), 0.30, 2, UV_MAT_ZINC_CORR)

    # 4. Low-Slope Corrugated Roof + 3 Raised Industrial Roof Exhaust Monitors (Y=13.2..16.0m!)
    add_pitched_gable_roof(
        bm, -1.20, 0.0, 29.40, 19.00, 13.20, 1.80, 0.30, 0.35,
        0, UV_VT_CORR_SILVER, 0, UV_VT_ACP_WHITE, thick=0.14
    )
    for mx in (-9.60, -1.20, 7.20):
        gc.bm_add_box_uv_g(bm, (mx, 15.25, 0.0), (5.80, 1.35, 3.20), 1, UV_IND_MESH, skip_bottom=True)
        gc.bm_add_box_uv_g(bm, (mx, 15.94, 0.0), (6.30, 0.14, 3.60), 0, UV_VT_ACP_WHITE)

    return gc.export_world_glb(
        "Kit_VN_KCN_Factory_WhiteTall", bm, [m_vt, m_ind, m_roof, m_port],
        os.path.join(BUILDINGS_DIR, "kit_vn_kcn_factory_white_tall.glb"),
        orm_mat_map=ORM_MAP,
    )


def build_16_kit_vn_kcn_solar_factory_silos():
    """16. kit_vn_kcn_solar_factory_silos.glb (<=640 tris; W=36.0m, H=11.0m, D=22.0m).
    Stop 46 SE/Belt-2 long corrugated silver industrial factory hall w/ dark-blue photovoltaic
    SOLAR PANEL arrays mapped cleanly on pitched roof (BR mid strip!) + 3 tall white cylindrical storage silos!
    """
    gc.clear_scene_safely()
    m_vt = make_mat_vungtau(0.0)        # 0 (BR silver corrugated cladding + BR dark-blue solar arrays + TR white silos!)
    m_port = make_mat_port(0.0)         # 1 (dock rolling shutters)
    m_roof = make_mat_materials_roof()  # 2 (concrete pad & steel catwalk)
    bm = bmesh.new()

    # 1. Concrete Industrial Yard Pad (W=36.0m, D=22.0m, Y=0.0..0.28m)
    gc.bm_add_box_uv_g(bm, (0.0, 0.14, 0.0), (36.00, 0.28, 22.00), 2, UV_MAT_CONCRETE, skip_bottom=True)

    # 2. Long Corrugated Silver Industrial Factory Hall (W=27.2m, D=20.6m, X=-4.2m, Y=0.28..7.35m)
    gc.bm_add_box_uv_g(bm, (-4.20, 3.82, 0.0), (27.20, 7.08, 20.60), 0, UV_VT_CORR_SILVER, skip_bottom=True)
    # 3 recessed truck dock rolling shutters + rain hoods along +Z
    for dx in (-12.20, -4.20, 3.80):
        gc.bm_add_box_uv_g(bm, (dx, 2.28, 10.35), (4.60, 4.00, 0.14), 1, UV_P3_WH_SHUTTER, skip_bottom=True)
        gc.bm_add_box_uv_g(bm, (dx, 4.46, 10.85), (5.20, 0.18, 1.15), 2, UV_MAT_ZINC_CORR)

    # 3. Pitched Silver Roof Covered Cleanly with Dark-Blue Photovoltaic SOLAR PANEL Arrays (Y=7.35..10.25m)!
    add_pitched_gable_roof(
        bm, -4.20, 0.0, 27.40, 20.80, 7.35, 2.75, 0.35, 0.40,
        0, UV_VT_CORR_SILVER, 0, UV_VT_CORR_SILVER, thick=0.14
    )
    # Raised crisp photovoltaic solar panel array racks sitting cleanly 0.14m above BOTH roof slopes!
    # Front slope (+Z): Z=+1.10..+9.40m; Rear slope (-Z): Z=-9.40..-1.10m (2 panels wide along X!)
    for sx in (-10.60, 2.20):
        # Front slope (+Z) solar panel rack (exact slope height matching roof + 0.14m offset!)
        y_lo = 7.35 + 2.75 * (1.0 - 9.40 / 10.80) + 0.16
        y_hi = 7.35 + 2.75 * (1.0 - 1.10 / 10.80) + 0.16
        gc.bm_add_quad_g(
            bm, (sx - 5.90, y_lo, 9.40), (sx + 5.90, y_lo, 9.40),
            (sx + 5.90, y_hi, 1.10), (sx - 5.90, y_hi, 1.10),
            UV_VT_SOLAR_ARRAY, 0,
        )
        # Back slope (-Z) solar panel rack
        gc.bm_add_quad_g(
            bm, (sx + 5.90, y_lo, -9.40), (sx - 5.90, y_lo, -9.40),
            (sx - 5.90, y_hi, -1.10), (sx + 5.90, y_hi, -1.10),
            UV_VT_SOLAR_ARRAY, 0,
        )

    # 4. Three Tall White Cylindrical Storage Silos Standing Beside Hall on +X (X=+14.2m, Z=-6.4, 0.0, +6.4m, H=11.0m!)
    for sz in (-6.40, 0.0, 6.40):
        # Steel tripod plinth legs (Y=0.28..1.65m)
        gc.bm_add_box_uv_g(bm, (14.20, 0.96, sz), (2.80, 1.36, 2.80), 2, UV_MAT_ZINC_CORR, skip_bottom=True)
        # White cylindrical silo drum (R=2.25m, Y=1.65..9.90m, segs=10)
        gc.bm_add_cyl_uv_g(bm, (14.20, 5.78, sz), 2.25, 2.25, 8.25, axis_g="Y", segs=10, mat_idx=0, uv_box=UV_VT_ACP_WHITE)
        # Conical white silo roof cap rising cleanly to Y=11.00m!
        gc.bm_add_cyl_uv_g(bm, (14.20, 10.45, sz), 2.32, 0.35, 1.10, axis_g="Y", segs=10, mat_idx=0, uv_box=UV_VT_CORR_SILVER)
    # Overhead steel conveyor/inspection catwalk linking all 3 silos to the factory hall!
    gc.bm_add_box_uv_g(bm, (14.20, 10.12, 0.0), (1.10, 0.24, 14.20), 2, UV_MAT_ZINC_CORR)
    add_lite_strut(bm, (9.40, 8.50, 0.0), (14.20, 10.12, 0.0), 0.36, 2, UV_MAT_ZINC_CORR)

    return gc.export_world_glb(
        "Kit_VN_KCN_SolarFactory_Silos", bm, [m_vt, m_port, m_roof],
        os.path.join(BUILDINGS_DIR, "kit_vn_kcn_solar_factory_silos.glb"),
        orm_mat_map=ORM_MAP,
    )


def build_17_kit_vn_bienhoa_shop_striped_awning():
    """17. kit_vn_bienhoa_shop_striped_awning.glb (<=480 tris; W=14.0m, H=5.2m, D=11.5m).
    Stop 39 SE 1-2F weathered grey plastered shop/depot w/ striped corrugated metal/tarp front awning,
    open shutter bay & stacked pallets!
    """
    gc.clear_scene_safely()
    m_roof = make_mat_materials_roof()  # 0 (weathered plaster, concrete apron & zinc roof)
    m_tv = make_mat_tanvan(0.0)         # 1 (striped tarp/metal awning & rolling shutter)
    m_fcom = make_mat_facades_com(0.10) # 2 (open dark shop bay)
    m_port = make_mat_port(0.0)         # 3 (stacked wooden cargo pallets & boxes)
    bm = bmesh.new()

    # 1. Concrete Sidewalk & Forecourt Slab (W=14.0m, D=11.5m, Y=0.0..0.14m)
    gc.bm_add_box_uv_g(bm, (0.0, 0.07, 0.0), (14.00, 0.14, 11.50), 0, UV_MAT_CONCRETE, skip_bottom=True)

    # 2. Weathered Grey Plastered 1.5F Shop/Depot Main Block (W=13.4m, D=7.2m, Z=-5.6..+1.6m, Y=0.14..4.40m)
    gc.bm_add_box_uv_g(bm, (0.0, 2.27, -2.00), (13.40, 4.26, 7.20), 0, UV_MAT_PLASTER, skip_bottom=True)
    # Open recessed dark workshop bay left + half-closed corrugated shutter right
    gc.bm_add_box_uv_g(bm, (-3.10, 1.72, 1.62), (5.80, 3.16, 0.10), 2, UV_FCOM_SHOP_BAY)
    gc.bm_add_box_uv_g(bm, (3.40, 1.72, 1.62), (5.20, 3.16, 0.10), 1, UV_TV_SH_SHUTTER)
    # Sloped corrugated zinc roof reaching Y=5.20m!
    add_solid_sloped_slab_z(bm, -6.95, 6.95, 4.35, 1.95, 5.20, -5.75, 0.14, 0, UV_MAT_ZINC_CORR, 0, UV_MAT_PLASTER)

    # 3. Wide Striped Front Corrugated/Tarp Awning (Z=+1.55..+5.45m) supported by 4 steel posts
    add_solid_sloped_slab_z(bm, -6.90, 6.90, 2.65, 5.45, 3.72, 1.55, 0.09, 1, UV_TV_TARP_AWN, 0, UV_MAT_ZINC_CORR)
    for px in (-6.65, -2.20, 2.20, 6.65):
        gc.bm_add_box_uv_g(bm, (px, 1.40, 5.25), (0.12, 2.52, 0.12), 0, UV_MAT_ZINC_CORR, skip_bottom=True)

    # 4. Stacked Cargo Pallets & Crates under front awning (authentic Bien Hoa roadside depot life!)
    for px, pz, h_stk in ((-4.80, 3.60, 0.95), (-3.10, 3.40, 0.65), (4.50, 3.55, 1.15), (5.55, 2.95, 0.72)):
        gc.bm_add_box_uv_g(bm, (px, 0.22, pz), (1.25, 0.16, 1.05), 3, UV_P3_ALU_AMBER, skip_bottom=True)
        gc.bm_add_box_uv_g(bm, (px, 0.30 + h_stk * 0.5, pz), (1.14, h_stk, 0.96), 3, UV_P3_WH_GREY, skip_bottom=True)

    return gc.export_world_glb(
        "Kit_VN_BienHoa_Shop_StripedAwning", bm, [m_roof, m_tv, m_fcom, m_port],
        os.path.join(BUILDINGS_DIR, "kit_vn_bienhoa_shop_striped_awning.glb"),
        orm_mat_map=ORM_MAP,
    )


def build_18_kit_vn_bienhoa_terrace_3f_balcony():
    """18. kit_vn_bienhoa_terrace_3f_balcony.glb (<=580 tris; W=12.0m, H=11.5m, D=11.5m).
    Stop 37-40 NW 3-story Bien Hoa urban townhouse terrace pair w/ varied cream/mint stucco,
    wrought-iron balconies, sloped tiled canopies & rooftop stainless water tank!
    """
    gc.clear_scene_safely()
    m_vt = make_mat_vungtau(0.0)        # 0 (cream stucco + stainless water tank + AC units)
    m_tv = make_mat_tanvan(0.0)         # 1 (mint/sage stucco + ground rolling shutter)
    m_fres = make_mat_facades_res(0.14) # 2 (balcony cream & green shuttered townhouse facades)
    m_roof = make_mat_materials_roof()  # 3 (terracotta sloped canopies & concrete sidewalk)
    m_ind = make_mat_industrial()       # 4 (wrought-iron balcony railings)
    bm = bmesh.new()

    # 1. Shared Sidewalk Slab (W=12.0m, D=11.5m, Y=0.0..0.18m)
    gc.bm_add_box_uv_g(bm, (0.0, 0.09, 0.0), (12.00, 0.18, 11.50), 3, UV_MAT_CONCRETE, skip_bottom=True)

    # 2. Left Townhouse Unit (X=-5.95..0.0, Cream Stucco, H=10.3m parapet + 11.5m Inox roof tank!)
    gc.bm_add_box_uv_g(
        bm, (-2.975, 5.20, -0.55), (5.95, 10.04, 10.00), 2,
        uv_front=UV_FRES_BALC_CREAM, uv_back=UV_FRES_BALC_CREAM,
        uv_left=UV_FRES_BALC_CREAM, uv_right=UV_FRES_BALC_CREAM,
        uv_top=UV_FRES_BALC_CREAM, skip_bottom=True,
    )
    # Left ground shutter + sloped terracotta entry canopy + 2 wrought-iron balconies (F2 & F3)
    gc.bm_add_box_uv_g(bm, (-2.975, 1.56, 4.50), (4.40, 2.75, 0.10), 1, UV_TV_SH_SHUTTER)
    add_solid_sloped_slab_z(bm, -5.98, 0.0, 2.85, 5.65, 3.50, 4.42, 0.09, 3, UV_MAT_CLAY_TILE, 0, UV_VT_CREAM_STUCCO)
    for by in (3.55, 6.85):
        gc.bm_add_box_uv_g(bm, (-2.975, by, 4.88), (5.60, 0.16, 0.90), 0, UV_VT_CREAM_STUCCO)
        gc.bm_add_box_uv_g(bm, (-2.975, by + 0.84, 5.26), (5.60, 0.06, 0.06), 4, UV_IND_TIRE)
        for rx in (-5.6, -2.98, -0.35):
            gc.bm_add_box_uv_g(bm, (rx, by + 0.45, 5.26), (0.06, 0.80, 0.06), 4, UV_IND_TIRE)
    # Terracotta top eave + stainless rooftop water tank (reaches Y=11.50m!)
    add_solid_sloped_slab_z(bm, -6.00, 0.0, 10.18, 5.35, 10.85, 4.35, 0.10, 3, UV_MAT_CLAY_TILE, 0, UV_VT_CREAM_STUCCO)
    gc.bm_add_box_uv_g(bm, (-2.95, 10.50, -2.20), (1.10, 0.56, 1.10), 3, UV_MAT_ZINC_CORR, skip_bottom=True)
    gc.bm_add_cyl_uv_g(bm, (-2.95, 11.12, -2.20), 0.38, 0.38, 1.48, axis_g="X", segs=8, mat_idx=0, uv_box=UV_VT_ACP_WHITE)

    # 3. Right Townhouse Unit (X=0.0..+5.95, Mint/Sage Stucco, stepped parapet H=9.65m + AC condensers!)
    gc.bm_add_box_uv_g(
        bm, (2.975, 4.88, -0.65), (5.95, 9.40, 9.80), 2,
        uv_front=UV_FRES_GREEN_WIN, uv_back=UV_FRES_GREEN_WIN,
        uv_left=UV_FRES_GREEN_WIN, uv_right=UV_FRES_GREEN_WIN,
        uv_top=UV_FRES_GREEN_WIN, skip_bottom=True,
    )
    gc.bm_add_box_uv_g(bm, (2.975, 1.56, 4.30), (4.40, 2.75, 0.10), 1, UV_TV_SH_SHUTTER)
    add_solid_sloped_slab_z(bm, 0.0, 5.98, 2.82, 5.45, 3.45, 4.22, 0.09, 3, UV_MAT_GREEN_CORR, 1, UV_TV_SH_SAGE)
    for by in (3.48, 6.62):
        gc.bm_add_box_uv_g(bm, (2.975, by, 4.68), (5.50, 0.16, 0.88), 1, UV_TV_SH_SAGE)
        gc.bm_add_box_uv_g(bm, (2.975, by + 0.82, 5.06), (5.50, 0.06, 0.06), 4, UV_IND_TIRE)
        # Exterior wall-mounted AC condenser box on each balcony!
        gc.bm_add_box_uv_g(bm, (5.25, by + 0.50, 4.46), (0.72, 0.54, 0.34), 0, UV_VT_ACP_WHITE)
    gc.bm_add_box_uv_g(bm, (2.975, 9.82, -0.65), (5.95, 0.50, 9.85), 1, UV_TV_SH_SAGE, skip_bottom=True)

    return gc.export_world_glb(
        "Kit_VN_BienHoa_Terrace_3F_Balcony", bm, [m_vt, m_tv, m_fres, m_roof, m_ind],
        os.path.join(BUILDINGS_DIR, "kit_vn_bienhoa_terrace_3f_balcony.glb"),
        orm_mat_map=ORM_MAP,
    )


def build_19_kit_vn_bienhoa_commercial_2f_corner():
    """19. kit_vn_bienhoa_commercial_2f_corner.glb (<=520 tris; W=14.0m, H=8.5m, D=12.0m).
    Stop 39-44 2-story cream corner retail block w/ curved cantilevered corner awning & glass corner frontage!
    """
    gc.clear_scene_safely()
    m_vt = make_mat_vungtau(0.18)        # 0 (cream stucco, corner glass storefront & silver AC units)
    m_fcom = make_mat_facades_com(0.14)  # 1 (Floor 2 commercial window band)
    m_roof = make_mat_materials_roof()   # 2 (concrete sidewalk plinth)
    m_sign = make_mat_signs_km05(False)  # 3 (accent trim band on curved corner awning)
    bm = bmesh.new()

    # 1. Corner Sidewalk Plinth (W=14.0m, D=12.0m, Y=0.0..0.22m)
    gc.bm_add_box_uv_g(bm, (0.0, 0.11, 0.0), (14.00, 0.22, 12.00), 2, UV_MAT_CONCRETE, skip_bottom=True)

    # 2. Ground-Floor Chamfered Corner Glass Retail Block (W=12.4m, D=10.4m, Y=0.22..3.95m)
    # Chamfered +X/+Z corner creates authentic Vietnamese street-corner retail silhouette!
    gnd_poly = [
        (-6.40, 4.80), (3.40, 4.80), (5.60, 2.60), (5.60, -5.40), (-6.40, -5.40),
    ]
    gc.bm_add_prism_g(bm, gnd_poly, 0.22, 3.95, uv_side=UV_VT_GLASS_1F, uv_cap=UV_VT_CREAM_STUCCO, mat_idx=0)
    # Corner structural cream piers framing glass storefront
    for px, pz in ((-6.30, 4.75), (-1.40, 4.75), (3.35, 4.75), (5.55, 2.55), (5.55, -1.60)):
        gc.bm_add_box_uv_g(bm, (px, 2.08, pz), (0.48, 3.74, 0.48), 0, UV_VT_CREAM_STUCCO, skip_bottom=True)

    # 3. Floor 2 Cream Commercial Block overhanging slightly (Y=3.95..7.95m)
    f2_poly = [
        (-6.60, 5.05), (3.65, 5.05), (5.85, 2.85), (5.85, -5.60), (-6.60, -5.60),
    ]
    gc.bm_add_prism_g(bm, f2_poly, 3.95, 7.65, uv_side=UV_FCOM_OFFICE_2F, uv_cap=UV_VT_CREAM_STUCCO, mat_idx=1)
    gc.bm_add_prism_g(bm, f2_poly, 7.65, 8.15, uv_side=UV_VT_CREAM_STUCCO, uv_cap=UV_VT_CREAM_STUCCO, mat_idx=0)

    # 4. Signature Curved Cantilevered Corner Metal Awning sweeping around +Z / +X corner (Y=3.68..4.12m)!
    # 5 smooth curved arc points wrapping around the corner from X=-6.7m to Z=-5.4m
    awn_in = [(-6.50, 4.85), (3.35, 4.85), (4.55, 3.75), (5.65, 2.55), (5.65, -5.40)]
    awn_out = [(-6.65, 5.95), (3.85, 5.95), (5.80, 4.95), (6.95, 3.05), (6.95, -5.45)]
    for i in range(len(awn_in) - 1):
        xi0, zi0 = awn_in[i]
        xi1, zi1 = awn_in[i + 1]
        xo0, zo0 = awn_out[i]
        xo1, zo1 = awn_out[i + 1]
        # Sloped top metallic roof surface
        gc.bm_add_quad_g(bm, (xo0, 3.76, zo0), (xo1, 3.76, zo1), (xi1, 4.12, zi1), (xi0, 4.12, zi0), UV_VT_ACP_WHITE, 0)
        # Underside soffit
        gc.bm_add_quad_g(bm, (xi0, 3.96, zi0), (xi1, 3.96, zi1), (xo1, 3.58, zo1), (xo0, 3.58, zo0), UV_VT_ACP_WHITE, 0)
        # Bold teal-blue outer fascia edge
        gc.bm_add_quad_g(bm, (xo0, 3.58, zo0), (xo1, 3.58, zo1), (xo1, 3.76, zo1), (xo0, 3.76, zo0), UV_S5_SW_TEAL, 3)

    # Rooftop HVAC chillers reaching exact Y=8.50m
    for ax in (-3.2, 1.4):
        gc.bm_add_box_uv_g(bm, (ax, 8.20, -1.80), (1.35, 0.60, 1.05), 0, UV_VT_CORR_SILVER, skip_bottom=True)

    return gc.export_world_glb(
        "Kit_VN_BienHoa_Commercial_2F_Corner", bm, [m_vt, m_fcom, m_roof, m_sign],
        os.path.join(BUILDINGS_DIR, "kit_vn_bienhoa_commercial_2f_corner.glb"),
        orm_mat_map=ORM_MAP,
    )


def build_20_kit_vn_belt3_kcn_industrial_cluster():
    """20. kit_vn_belt3_kcn_industrial_cluster.glb (STRICTLY <= 200 tris!; W=42.0m, H=13.5m, D=24.0m).
    Ultra-low-poly Belt-3 KCN Bien Hoa skyline cluster: main gable factory hall + 3-bay sawtooth
    industrial warehouse + multi-story admin block + 2 white cylindrical storage tanks!
    """
    gc.clear_scene_safely()
    m_vt = make_mat_vungtau(0.0)        # 0 (white ACP, corrugated silver, solar panels, concrete)
    m_roof = make_mat_materials_roof()  # 1 (blue corrugated industrial roof)
    bm = bmesh.new()

    def add_lp_gable(cx, cz, w, d, ye, rh, mat_r, uv_r, mat_w, uv_w):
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

    # 1. Rear-Left Tall Gable KCN Factory Hall (W=22.0m, D=12.6m, H=10.5->13.5m; 14 tris!)
    gc.bm_add_box_uv_g(bm, (-10.0, 5.25, -5.60), (22.0, 10.50, 12.6), 0, UV_VT_ACP_WHITE, skip_bottom=True, skip_top=True)
    add_lp_gable(-10.0, -5.60, 22.4, 13.0, 10.50, 3.00, 0, UV_VT_SOLAR_ARRAY, 0, UV_VT_ACP_WHITE)

    # 2. Front-Left 3-Bay Sawtooth Industrial Warehouse (W=21.0m, D=10.2m, H=7.0..9.6m; 32 tris!)
    gc.bm_add_box_uv_g(bm, (-10.2, 3.50, 6.80), (21.0, 7.00, 10.2), 0, UV_VT_CORR_SILVER, skip_bottom=True, skip_top=True)
    for bi in range(3):
        x0 = -20.7 + bi * 7.0
        x1 = x0 + 7.0
        # Sloped corrugated metal tooth + vertical north-light glass clerestory
        gc.bm_add_quad_g(bm, (x0, 7.00, 11.9), (x1, 9.60, 11.9), (x1, 9.60, 1.7), (x0, 7.00, 1.7), UV_MAT_BLUE_CORR, 1)
        gc.bm_add_quad_g(bm, (x1, 7.00, 11.9), (x1, 7.00, 1.7), (x1, 9.60, 1.7), (x1, 9.60, 11.9), UV_VT_GLASS_1F, 0)
        add_tri_g(bm, (x0, 7.00, 11.9), (x1, 7.00, 11.9), (x1, 9.60, 11.9), (0.51, 0.51), (0.99, 0.51), (0.99, 0.99), 0)
        add_tri_g(bm, (x1, 7.00, 1.7), (x0, 7.00, 1.7), (x1, 9.60, 1.7), (0.51, 0.51), (0.99, 0.51), (0.99, 0.99), 0)

    # 3. Rear-Right 3-Story White KCN Production Block (W=15.0m, D=11.0m, H=11.8m; 10 tris!)
    gc.bm_add_box_uv_g(bm, (10.5, 5.90, -5.80), (15.0, 11.80, 11.0), 0, UV_VT_ACP_WHITE, skip_bottom=True)

    # 4. Front-Right Industrial Wing + 2 Cylindrical White Storage Tanks (total ~116 tris << 200!)
    gc.bm_add_box_uv_g(bm, (7.6, 3.80, 6.20), (10.8, 7.60, 9.6), 0, UV_VT_CONC_FLYOVER, skip_bottom=True)
    for tz in (2.80, 9.00):
        gc.bm_add_cyl_uv_g(bm, (18.20, 5.60, tz), 2.75, 2.75, 11.20, axis_g="Y", segs=6, mat_idx=0, uv_box=UV_VT_ACP_WHITE)

    return gc.export_world_glb(
        "Kit_VN_Belt3_KCN_IndustrialCluster", bm, [m_vt, m_roof],
        os.path.join(BUILDINGS_DIR, "kit_vn_belt3_kcn_industrial_cluster.glb"),
        orm_mat_map=ORM_MAP,
    )


# ===========================================================================
# C. 1 STAGE-5 FOLIAGE GLB (assets/world_vn/foliage/)
# ===========================================================================

def build_21_tree_vn_terminalia_canopy():
    """21. tree_vn_terminalia_canopy.glb (<=340 tris, alphaMode=MASK, doubleSided=true; ~12.5x12.5x10.5m).
    Wide broad-crown Vietnamese Terminalia / rain tree with distinctive layered horizontal
    umbrella-like frond canopy tiers (iconic Stop 45 NW KCN Bien Hoa lawn!).
    """
    gc.clear_scene_safely()
    m_bark = make_mat_foliage_bark()  # 0
    m_fol = make_mat_foliage_mask()   # 1
    bm = bmesh.new()

    # 1. Sturdy Upright Trunk (Y=0.0..4.5m, flush base at Y=0.000!) + 4 Wide Spreading Horizontal Boughs
    gc.bm_add_tube_uv_g(
        bm, [(0.0, 0.0, 0.0), (0.05, 1.55, 0.04), (0.08, 3.15, 0.06), (0.04, 4.80, 0.02)],
        [0.44, 0.34, 0.28, 0.20], segs=5, mat_idx=0, uv_box=UV_BARK_SHADE, cap=True,
    )
    boughs = [
        [(0.06, 3.40, 0.05), (2.20, 4.45, 1.85), (4.60, 5.20, 3.25)],
        [(0.06, 3.55, 0.05), (-2.30, 4.55, 1.65), (-4.70, 5.30, 2.85)],
        [(0.06, 3.65, 0.05), (-2.05, 4.65, -2.10), (-4.25, 5.45, -3.55)],
        [(0.06, 3.50, 0.05), (2.15, 4.50, -1.95), (4.45, 5.25, -3.35)],
    ]
    for pts in boughs:
        gc.bm_add_tube_uv_g(bm, pts, [0.16, 0.11, 0.06], segs=4, mat_idx=0, uv_box=UV_BARK_SHADE, cap=True)

    # 2. Three Iconic Layered Horizontal Umbrella Frond Canopy Tiers (24 wide platters = 192 tris -> total ~300 <= 340!)
    clusters = [
        # Tier 1: Wide low horizontal umbrella fringe (Y=4.8..5.5m, radius ~6.2m -> W=12.5m!)
        ((4.10, 5.10, 2.70), 2.30, 1.25, 12, 5, UV_FOL_LEAF_A),
        ((1.45, 5.05, 4.30), 2.35, 1.25, 56, 6, UV_FOL_LEAF_B),
        ((-2.05, 5.10, 4.05), 2.30, 1.25, 102, 5, UV_FOL_LEAF_A),
        ((-4.35, 5.15, 1.80), 2.35, 1.25, 148, 6, UV_FOL_LEAF_B),
        ((-4.15, 5.20, -2.10), 2.30, 1.25, 196, 5, UV_FOL_LEAF_A),
        ((-1.40, 5.15, -4.25), 2.35, 1.25, 242, 6, UV_FOL_LEAF_B),
        ((2.20, 5.10, -3.95), 2.30, 1.25, 290, 5, UV_FOL_LEAF_A),
        ((4.40, 5.05, -1.55), 2.35, 1.25, 336, 6, UV_FOL_LEAF_B),
        # Tier 2: Broad dense mid-canopy umbrella layer (Y=6.8..7.5m, W~10.2m)
        ((3.10, 7.05, 1.95), 2.35, 1.40, 24, 3, UV_FOL_LEAF_B),
        ((-0.15, 7.15, 3.25), 2.40, 1.40, 76, 4, UV_FOL_LEAF_A),
        ((-3.25, 7.05, 1.50), 2.35, 1.40, 132, 3, UV_FOL_LEAF_B),
        ((-2.85, 7.15, -2.10), 2.35, 1.40, 188, 4, UV_FOL_LEAF_A),
        ((0.35, 7.10, -3.15), 2.40, 1.40, 244, 3, UV_FOL_LEAF_B),
        ((3.20, 7.05, -1.35), 2.35, 1.40, 304, 4, UV_FOL_LEAF_A),
        ((0.0, 6.75, 0.0), 2.75, 1.55, 45, 0, UV_FOL_LEAF_A),
        ((0.0, 7.55, 0.0), 2.55, 1.45, 135, 0, UV_FOL_LEAF_B),
        # Tier 3: Flat-domed upper Terminalia crown reaching H~10.5m!
        ((1.85, 8.65, 1.20), 2.05, 1.35, 18, -3, UV_FOL_LEAF_A),
        ((-1.80, 8.70, 1.15), 2.05, 1.35, 108, -3, UV_FOL_LEAF_B),
        ((-1.65, 8.75, -1.45), 2.05, 1.35, 198, -3, UV_FOL_LEAF_A),
        ((1.75, 8.65, -1.35), 2.05, 1.35, 288, -3, UV_FOL_LEAF_B),
        ((0.55, 9.55, 0.55), 1.95, 1.30, 52, 0, UV_FOL_LEAF_B),
        ((-0.55, 9.60, -0.45), 1.90, 1.30, 142, 0, UV_FOL_LEAF_A),
        ((0.0, 9.85, 0.0), 1.85, 1.20, 95, 0, UV_FOL_LEAF_A),
        # Extra lush broad mid-skirt umbrella fillers for full Terminalia rain-tree shade!
        ((2.40, 5.75, 2.20), 2.35, 1.35, 38, 4, UV_FOL_LEAF_B),
        ((-2.45, 5.80, 2.10), 2.35, 1.35, 124, 4, UV_FOL_LEAF_A),
        ((-2.35, 5.85, -2.25), 2.35, 1.35, 218, 4, UV_FOL_LEAF_B),
        ((2.35, 5.75, -2.15), 2.35, 1.35, 312, 4, UV_FOL_LEAF_A),
    ]
    for ctr, rw, rh, yaw, tilt, uv in clusters:
        add_umbrella_frond_tier(bm, ctr, rw, rh, yaw, tilt, 1, uv)

    return gc.export_world_glb(
        "Tree_VN_TerminaliaCanopy", bm, [m_bark, m_fol],
        os.path.join(FOLIAGE_DIR, "tree_vn_terminalia_canopy.glb"),
        smooth=True,
        foliage_mask_mats={"mat_foliage_mask": 0.45},
    )


# ===========================================================================
# D. 5 STAGE-5 STREET & INTERCHANGE PROPS (assets/world_vn/props/)
# ===========================================================================

def build_22_prop_vn_orange_white_barrier_row():
    """22. prop_vn_orange_white_barrier_row.glb (<=220 tris; W=6.0m, H=1.0m, D=0.6m).
    4 linked interlocking orange-and-white water-filled plastic interchange barriers (Stop 43 underpass,
    vn_km05_signs_props Row 5M)!
    """
    gc.clear_scene_safely()
    m_sign = make_mat_signs_km05(False, roughness=0.42, metallic=0.04)  # 0 (Row 5M orange-white barriers)
    bm = bmesh.new()

    # 4 linked tapered Jersey-profile barriers spanning X = -3.00..+3.00m (1.50m each, W=6.0m, D=0.60m, H=1.00m!)
    # Alternate UV slice cleanly across Row 5M orange/white cells with reflective chevron center stripe!
    u0, v0, u1, v1 = UV_S5_BARRIER_OW
    for bi in range(4):
        xa = -3.00 + bi * 1.50
        xb = xa + 1.46
        xc = 0.5 * (xa + xb)
        ua = u0 + (u1 - u0) * (bi * 0.25)
        ub = u0 + (u1 - u0) * ((bi + 1) * 0.25)
        uv_seg = (ua, v0, ub, v1)
        # Tapered trapezoidal water-filled barrier shell (base D=0.60m, top D=0.24m, H=0.96m)
        bot_r = [(xa, 0.30), (xb, 0.30), (xb, -0.30), (xa, -0.30)]
        top_r = [(xa + 0.04, 0.12), (xb - 0.04, 0.12), (xb - 0.04, -0.12), (xa + 0.04, -0.12)]
        add_loft_quad_prism(bm, bot_r, 0.0, top_r, 0.96, uv_seg, uv_seg, 0, cap_top=True)
        # Water filler plug cap atop barrier reaching exact Y=1.00m!
        gc.bm_add_box_uv_g(bm, (xc, 0.98, 0.0), (0.14, 0.04, 0.14), 0, UV_S5_SW_WHITE, skip_bottom=True)
        # Interlocking pin lug between adjacent barriers
        if bi < 3:
            gc.bm_add_box_uv_g(bm, (xb + 0.02, 0.52, 0.0), (0.08, 0.42, 0.16), 0, UV_S5_SW_ORANGE)

    return gc.export_world_glb(
        "Prop_VN_OrangeWhite_BarrierRow", bm, [m_sign],
        os.path.join(PROPS_DIR, "prop_vn_orange_white_barrier_row.glb"),
    )


def build_23_prop_vn_sidewalk_drink_stall():
    """23. prop_vn_sidewalk_drink_stall.glb (<=380 tris; W=3.6m, H=2.6m, D=2.4m).
    Authentic Vietnamese roadside iced-tea stall (Stop 39 & 41 SE): colorful fabric sun-parasol,
    insulated cooler box, stainless drink cart/table & 4 low plastic stools!
    """
    gc.clear_scene_safely()
    m_sign = make_mat_signs_km05(False)  # 0 (colorful parasol panels, red/blue stools, orange cooler)
    m_vt = make_mat_vungtau(0.0)         # 1 (stainless drink cart & glass beverage display case)
    m_roof = make_mat_materials_roof()   # 2 (concrete parasol base & steel pole)
    bm = bmesh.new()

    # 1. Large Colorful 8-Panel Conical Fabric Sun-Parasol (R=1.42m, H=2.60m, centered at X=-0.30, Z=-0.10!)
    px, pz = -0.30, -0.10
    gc.bm_add_cyl_uv_g(bm, (px, 0.10, pz), 0.24, 0.22, 0.20, axis_g="Y", segs=6, mat_idx=2, uv_box=UV_MAT_CONCRETE)
    gc.bm_add_cyl_uv_g(bm, (px, 1.34, pz), 0.032, 0.032, 2.36, axis_g="Y", segs=5, mat_idx=2, uv_box=UV_MAT_ZINC_CORR)
    # 8 alternating vibrant fabric wedges (teal / yellow / orange / white) forming iconic sidewalk umbrella!
    n_w = 8
    r_par = 1.44
    y_eave, y_tip = 2.12, 2.60
    wedge_uvs = [UV_S5_SW_TEAL, UV_S5_SW_YELLOW, UV_S5_SW_ORANGE, UV_S5_SW_WHITE]
    for i in range(n_w):
        a0 = i * (2.0 * math.pi / n_w)
        a1 = (i + 1) * (2.0 * math.pi / n_w)
        p0 = (px + r_par * math.cos(a0), y_eave, pz + r_par * math.sin(a0))
        p1 = (px + r_par * math.cos(a1), y_eave, pz + r_par * math.sin(a1))
        pt = (px, y_tip, pz)
        u0, v0, u1, v1 = wedge_uvs[i % len(wedge_uvs)]
        um = 0.5 * (u0 + u1)
        # Upper outer wedge (+Y normal) & underside liner (-Y normal) so visible from driver eye height!
        add_tri_g(bm, p1, p0, pt, (u0, v0), (u1, v0), (um, v1), 0)
        add_tri_g(bm, p0, p1, (px, y_tip - 0.04, pz), (u0, v0), (u1, v0), (um, v1), 0)

    # 2. Stainless Beverage Display Cart & Glass Showcase + Red-White Insulated Ice Cooler Box (thung da)!
    # Cart on right-rear (X=+0.95, Z=-0.35)
    gc.bm_add_box_uv_g(bm, (1.02, 0.50, -0.35), (1.28, 0.72, 0.68), 1, UV_VT_ACP_WHITE, skip_bottom=True)
    gc.bm_add_box_uv_g(bm, (1.02, 1.18, -0.35), (1.16, 0.64, 0.58), 1, UV_VT_GLASS_1F)
    for wx in (0.48, 1.56):
        gc.bm_add_box_uv_g(bm, (wx, 0.08, -0.35), (0.08, 0.16, 0.64), 2, UV_MAT_ZINC_CORR, skip_bottom=True)
    # Bright orange-and-white insulated ice cooler box beside cart (X=-1.35, Z=-0.55)
    gc.bm_add_box_uv_g(bm, (-1.35, 0.30, -0.55), (0.76, 0.60, 0.52), 0, UV_S5_SW_ORANGE, skip_bottom=True)
    gc.bm_add_box_uv_g(bm, (-1.35, 0.63, -0.55), (0.80, 0.08, 0.56), 0, UV_S5_SW_WHITE)

    # 3. Low Folding Metal Tea Table + 4 Iconic Vietnamese Molded Plastic Stools (red & blue!)
    gc.bm_add_box_uv_g(bm, (-0.25, 0.52, 0.58), (0.88, 0.06, 0.56), 1, UV_VT_ACP_WHITE)
    for tx in (-0.64, 0.14):
        gc.bm_add_box_uv_g(bm, (tx, 0.25, 0.58), (0.05, 0.50, 0.48), 2, UV_MAT_ZINC_CORR, skip_bottom=True)
    stools = [
        (-0.98, 0.56, UV_S5_SW_RED),
        ( 0.48, 0.60, UV_S5_SW_ROYAL),
        (-0.56, 1.06, UV_S5_SW_ROYAL),
        ( 0.12, 1.04, UV_S5_SW_RED),
    ]
    for sx, sz, suv in stools:
        gc.bm_add_box_uv_g(bm, (sx, 0.19, sz), (0.32, 0.38, 0.32), 0, suv, skip_bottom=True)

    return gc.export_world_glb(
        "Prop_VN_SidewalkDrinkStall", bm, [m_sign, m_vt, m_roof],
        os.path.join(PROPS_DIR, "prop_vn_sidewalk_drink_stall.glb"),
        orm_mat_map=ORM_MAP,
    )


def build_24_prop_vn_sign_pedestrian_vn():
    """24. prop_vn_sign_pedestrian_vn.glb (<=160 tris; W=0.9m, H=3.2m, D=0.3m).
    QCVN I.423a blue square pedestrian-crossing sign (+Z face, Row 5L!) on red-and-white striped tubular pole!
    """
    gc.clear_scene_safely()
    m_sign = make_mat_signs_km05(False)  # 0 (Row 5L QCVN pedestrian sign + Row 5R red-white striped pole!)
    m_roof = make_mat_materials_roof()   # 1 (concrete base collar & galvanized back plate)
    bm = bmesh.new()

    # 1. Concrete Footing Collar (Y = 0.0..0.24m) & Red-and-White Striped Tubular Steel Pole (Y = 0.24..3.05m)
    gc.bm_add_box_uv_g(bm, (0.0, 0.12, 0.0), (0.30, 0.24, 0.30), 1, UV_MAT_CONCRETE, skip_bottom=True)
    gc.bm_add_cyl_uv_g(bm, (0.0, 1.66, 0.0), 0.048, 0.048, 2.86, axis_g="Y", segs=8, mat_idx=0, uv_box=UV_S5_JERSEY_RW)

    # 2. Crisp QCVN I.423a Square Blue Pedestrian Crossing Sign Board facing +Z (0.88m x 0.88m, Y=2.32..3.20m!)
    add_sign_panel(bm, 0.0, 2.76, 0.07, 0.88, 0.88, 0.05, 0, UV_S5_PEDESTRIAN, UV_S5_SW_PED_BLUE, "Z", False)

    return gc.export_world_glb(
        "Prop_VN_Sign_PedestrianVN", bm, [m_sign, m_roof],
        os.path.join(PROPS_DIR, "prop_vn_sign_pedestrian_vn.glb"),
        orm_mat_map=ORM_MAP,
    )


def build_25_prop_vn_solar_median_lamp():
    """25. prop_vn_solar_median_lamp.glb (<=260 tris; H=10.5m, mat_lamp_emissive).
    Stop 37-39 10.5m tall galvanized highway median pole with twin symmetrical curved luminaire arms (+-X),
    tilted dark-blue rooftop SOLAR PHOTOVOLTAIC PANEL (BR solar strip!) & warm emissive LED lamp heads!
    """
    gc.clear_scene_safely()
    m_roof = make_mat_materials_roof()  # 0 (concrete base collar & galvanized steel mast/arms)
    m_vt = make_mat_vungtau(0.0)        # 1 (BR dark-blue solar photovoltaic panel + silver aluminum frame!)
    m_led = make_mat_lamp_emissive()    # 2 (dual glowing cobra-head LED lenses)
    bm = bmesh.new()

    # 1. Concrete Flange Plinth & Tapered 6-Sided Galvanized Median Pole (Y=0.0..9.85m)
    gc.bm_add_box_uv_g(bm, (0.0, 0.16, 0.0), (0.48, 0.32, 0.48), 0, UV_MAT_CONCRETE, skip_bottom=True)
    gc.bm_add_cyl_uv_g(bm, (0.0, 5.08, 0.0), 0.13, 0.075, 9.54, axis_g="Y", segs=6, mat_idx=0, uv_box=UV_MAT_ZINC_CORR)
    # Solar controller / battery housing box mounted near top of mast (Y=8.65m)
    gc.bm_add_box_uv_g(bm, (0.0, 8.65, 0.24), (0.34, 0.46, 0.24), 1, UV_VT_ACP_WHITE)

    # 2. Twin Symmetrical Curved Galvanized Luminaire Arms extending along -X and +X (reach X=+-2.25m, Y=9.55m!)
    for sx in (-1.0, 1.0):
        arm_pts = [
            (0.0, 7.90, 0.0),
            (sx * 0.36, 8.78, 0.0),
            (sx * 1.15, 9.35, 0.0),
            (sx * 2.15, 9.52, 0.0),
        ]
        gc.bm_add_tube_uv_g(bm, arm_pts, [0.056, 0.048, 0.040, 0.034], segs=5, mat_idx=0, uv_box=UV_MAT_ZINC_CORR)
        # Sleek LED cobra-head luminaire housing + warm glowing bottom lens
        gc.bm_add_box_uv_g(bm, (sx * 2.40, 9.48, 0.0), (0.66, 0.12, 0.26), 0, UV_MAT_ZINC_CORR)
        gc.bm_add_box_uv_g(bm, (sx * 2.40, 9.40, 0.0), (0.52, 0.04, 0.18), 2, (0.0, 0.0, 1.0, 1.0))

    # 3. Tilted Dark-Blue Rooftop Solar Photovoltaic Panel atop Pole Apex (Y=9.90..10.50m!)
    gc.bm_add_box_uv_g(bm, (0.0, 9.95, 0.0), (0.14, 0.26, 0.14), 0, UV_MAT_ZINC_CORR)
    add_solid_sloped_slab_z(bm, -0.78, 0.78, 10.02, 0.56, 10.50, -0.56, 0.08, 1, UV_VT_SOLAR_SINGLE, 1, UV_VT_ACP_WHITE)

    return gc.export_world_glb(
        "Prop_VN_SolarMedianLamp", bm, [m_roof, m_vt, m_led],
        os.path.join(PROPS_DIR, "prop_vn_solar_median_lamp.glb"),
        orm_mat_map=ORM_MAP,
    )


def build_26_prop_vn_gantry_ql1_ql51_sign():
    """26. prop_vn_gantry_ql1_ql51_sign.glb (<=340 tris; W=9.2m, H=7.4m, D=0.8m).
    Cantilever blue QCVN highway sign: right-side vertical steel post at X=0.0, cantilever arm
    extending -X inward over road lanes (X=-0.5..-8.8m, clear_H >= 5.45m!), front-facing +Z blue
    board mapped to 'QL.1A HUONG DAU GIAY - DA LAT / KCN BIEN HOA' (Row 4L)!
    """
    gc.clear_scene_safely()
    m_sign = make_mat_signs_km05(True, emission_strength=0.32)  # 0 (Row 4L QCVN QL.1A DAU GIAY - DA LAT blue board!)
    m_roof = make_mat_materials_roof()                          # 1 (concrete footing & galvanized steel post/arm)
    m_led = make_mat_lamp_emissive()                            # 2 (2 overhead sign floodlights)
    bm = bmesh.new()

    # 1. Right-Side Heavy Concrete Footing & Vertical Galvanized Steel Column strictly at X = 0.0m (Y=0.0..7.38m)
    gc.bm_add_box_uv_g(bm, (0.0, 0.28, 0.0), (0.78, 0.56, 0.78), 1, UV_MAT_CONCRETE, skip_bottom=True)
    gc.bm_add_cyl_uv_g(bm, (0.0, 3.96, 0.0), 0.22, 0.18, 6.84, axis_g="Y", segs=8, mat_idx=1, uv_box=UV_MAT_ZINC_CORR)

    # 2. Horizontal Open Twin-Chord Cantilever Truss Arm extending -X inward (X=0.0..-8.80m, bottom Y >= 5.56m!)
    for ay in (5.66, 7.12):
        gc.bm_add_box_uv_g(bm, (-4.40, ay, 0.0), (8.80, 0.16, 0.16), 1, UV_MAT_ZINC_CORR)
    for bi in range(4):
        x0 = -0.50 - bi * 2.05
        x1 = x0 - 2.05
        add_lite_strut(bm, (x0, 5.66, 0.0), (x1, 7.12, 0.0), 0.10, 1, UV_MAT_ZINC_CORR)
        add_lite_strut(bm, (x1, 5.66, 0.0), (x1, 7.12, 0.0), 0.09, 1, UV_MAT_ZINC_CORR)

    # 3. Crisp Front-Facing (+Z) Blue QCVN Board extending over road lanes (X=-1.35..-8.65m, W=7.30m, Y=5.46..7.36m!)
    add_sign_panel(bm, -5.00, 6.41, 0.18, 7.30, 1.90, 0.12, 0, UV_S5_SIGN_QL1A_DALAT, UV_S5_SW_PED_BLUE, "Z", False)

    # 4. Two Overhead Sign Floodlights reaching exact Y=7.40m & Z=+0.52m (total D <= 0.85m!)
    for lx in (-7.0, -3.0):
        gc.bm_add_box_uv_g(bm, (lx, 7.36, 0.26), (0.07, 0.07, 0.56), 1, UV_MAT_ZINC_CORR)
        gc.bm_add_box_uv_g(bm, (lx, 7.34, 0.52), (0.34, 0.12, 0.16), 2, (0.0, 0.0, 1.0, 1.0))

    return gc.export_world_glb(
        "Prop_VN_Gantry_QL1_QL51_Sign", bm, [m_sign, m_roof, m_led],
        os.path.join(PROPS_DIR, "prop_vn_gantry_ql1_ql51_sign.glb"),
        orm_mat_map=ORM_MAP,
    )


# ===========================================================================
# RUNNER & CYCLES VISUAL QA CONTACT SHEETS (_staging/world_vn_qa/)
# ===========================================================================
def build_all_26_glbs():
    builders = [
        # 10 Heroes (assets/world_vn/heroes/)
        build_01_hero_vungtau_flyover_pier,
        build_02_hero_vungtau_flyover_xbrace,
        build_03_hero_vungtau_qcvn_gantry,
        build_04_hero_bienhoa_wave_glass_tower,
        build_05_hero_bienhoa_plaza_wing,
        build_06_hero_tram_xang_bienhoa_dong,
        build_07_hero_tram_dung_bienhoa,
        build_08_hero_vungtau_roundabout_park,
        build_09_hero_vungtau_office_tower_nw,
        build_10_hero_kcn_bienhoa_gateway,
        # 10 Buildings / Commercial / Industrial / Belt-3 (assets/world_vn/buildings/)
        build_11_kit_vn_dongnai_toll_canopy,
        build_12_kit_vn_bienhoa_shophouse_4f_cream,
        build_13_kit_vn_vungtau_fuel_canopy_nw,
        build_14_kit_vn_kcn_showroom_white_blue,
        build_15_kit_vn_kcn_factory_white_tall,
        build_16_kit_vn_kcn_solar_factory_silos,
        build_17_kit_vn_bienhoa_shop_striped_awning,
        build_18_kit_vn_bienhoa_terrace_3f_balcony,
        build_19_kit_vn_bienhoa_commercial_2f_corner,
        build_20_kit_vn_belt3_kcn_industrial_cluster,
        # 1 Foliage (assets/world_vn/foliage/)
        build_21_tree_vn_terminalia_canopy,
        # 5 Props (assets/world_vn/props/)
        build_22_prop_vn_orange_white_barrier_row,
        build_23_prop_vn_sidewalk_drink_stall,
        build_24_prop_vn_sign_pedestrian_vn,
        build_25_prop_vn_solar_median_lamp,
        build_26_prop_vn_gantry_ql1_ql51_sign,
    ]
    print("=== BUILDING ALL 26 BRAND-FREE & POLITICAL-FREE STAGE-5 GLBs (ADR-0008 Rev 5.2) ===")
    results = [fn() for fn in builders]
    gc.clear_scene_safely()
    tot_tris = sum(r["tris"] for r in results)
    tot_mb = sum(r["bytes"] for r in results) / (1024.0 * 1024.0)
    print(f"=== COMPLETE: {len(results)}/26 Stage-5 GLBs | Total Tris={tot_tris:,d} | GLB Disk={tot_mb:.2f} MB ===")
    return results


def render_qa_contact_sheets():
    """Re-import all 26 new Stage 5 GLBs & render 2 high-res Cycles QA sheets strictly to _staging/world_vn_qa/."""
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

        scene.world = bpy.data.worlds.new("QA_Km05_World")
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

    # Sheet 1: ALL 10 Stage 5 Heroes cleanly framed with zero overlap!
    setup_scene(sun_energy=3.3)
    # Row 1 (Back Y=+78): Wave Glass Tower, Plaza Wing & NW 5F Office Tower
    import_glb("heroes/hero_bienhoa_wave_glass_tower.glb", (-48.0, 78.0, 0.0))
    import_glb("heroes/hero_bienhoa_plaza_wing.glb", (4.0, 78.0, 0.0))
    import_glb("heroes/hero_vungtau_office_tower_nw.glb", (48.0, 78.0, 0.0))
    # Row 2 (Mid Y=+24): LIVE Fuel Station, Roundabout Civic Fountain Park & LIVE Coach Rest Stop!
    # Rotate Fuel & Rest Stop 180 deg so their highway-facing (-Z) canopies & signs face the QA camera (-Y)!
    import_glb("heroes/hero_tram_xang_bienhoa_dong.glb", (-46.0, 24.0, 0.0), rot_z_deg=180.0)
    import_glb("heroes/hero_vungtau_roundabout_park.glb", (0.0, 24.0, 0.0))
    import_glb("heroes/hero_tram_dung_bienhoa.glb", (46.0, 24.0, 0.0), rot_z_deg=180.0)
    # Row 3 (Front Y=-30): Flyover Pier, Flyover X-Brace (elevated cleanly on pedestal or angled), QCVN Gantry & KCN Gateway!
    import_glb("heroes/hero_vungtau_flyover_pier.glb", (-52.0, -30.0, 0.0))
    import_glb("heroes/hero_vungtau_flyover_xbrace.glb", (-20.0, -26.0, 4.2), rot_z_deg=-25.0)
    import_glb("heroes/hero_vungtau_qcvn_gantry.glb", (14.0, -30.0, 0.0))
    import_glb("heroes/hero_kcn_bienhoa_gateway.glb", (48.0, -30.0, 0.0))
    render_cam((2.0, -168.0, 50.0), (2.0, 24.0, 10.0), "km05_heroes_qa.png", lens=26.0)

    # Sheet 2: ALL 10 Buildings + 1 Terminalia Tree + 5 Street/Interchange Props cleanly separated (ZERO overlap!)
    setup_scene(sun_energy=3.4)
    # Row 1 (Back Y=+76): Tall White Factory, Solar Factory w/ Silos & Belt-3 KCN Industrial Cluster
    import_glb("buildings/kit_vn_kcn_factory_white_tall.glb", (-54.0, 76.0, 0.0))
    import_glb("buildings/kit_vn_kcn_solar_factory_silos.glb", (-2.0, 76.0, 0.0))
    import_glb("buildings/kit_vn_belt3_kcn_industrial_cluster.glb", (54.0, 76.0, 0.0))
    # Row 2 (Mid-Back Y=+28): Dong Nai Toll Canopy, KCN Showroom White-Blue, NW Fuel Canopy & Terminalia Canopy Tree
    import_glb("buildings/kit_vn_dongnai_toll_canopy.glb", (-56.0, 28.0, 0.0))
    import_glb("buildings/kit_vn_kcn_showroom_white_blue.glb", (-14.0, 28.0, 0.0))
    import_glb("buildings/kit_vn_vungtau_fuel_canopy_nw.glb", (24.0, 28.0, 0.0))
    import_glb("foliage/tree_vn_terminalia_canopy.glb", (54.0, 28.0, 0.0))
    # Row 3 (Mid-Front Y=-22): 4F Cream Shophouse, 3F Terrace Balcony, 2F Corner Commercial & Striped Awning Shop
    import_glb("buildings/kit_vn_bienhoa_shophouse_4f_cream.glb", (-48.0, -22.0, 0.0))
    import_glb("buildings/kit_vn_bienhoa_terrace_3f_balcony.glb", (-18.0, -22.0, 0.0))
    import_glb("buildings/kit_vn_bienhoa_commercial_2f_corner.glb", (12.0, -22.0, 0.0))
    import_glb("buildings/kit_vn_bienhoa_shop_striped_awning.glb", (42.0, -22.0, 0.0))
    # Row 4 (Front Y=-58): All 5 Props cleanly spaced!
    import_glb("props/prop_vn_orange_white_barrier_row.glb", (-36.0, -58.0, 0.0))
    import_glb("props/prop_vn_sidewalk_drink_stall.glb", (-18.0, -58.0, 0.0))
    import_glb("props/prop_vn_sign_pedestrian_vn.glb", (-4.0, -58.0, 0.0))
    import_glb("props/prop_vn_solar_median_lamp.glb", (12.0, -58.0, 0.0))
    import_glb("props/prop_vn_gantry_ql1_ql51_sign.glb", (36.0, -58.0, 0.0))
    render_cam((2.0, -174.0, 58.0), (2.0, 12.0, 7.0), "km05_buildings_props_qa.png", lens=26.0)
    gc.clear_scene_safely()


def main():
    args = sys.argv[1:]
    if "--" in args:
        args = args[args.index("--") + 1:]
    if "--qa-only" in args:
        render_qa_contact_sheets()
        return
    build_all_26_glbs()
    if "--qa-renders" in args:
        render_qa_contact_sheets()


if __name__ == "__main__":
    main()
