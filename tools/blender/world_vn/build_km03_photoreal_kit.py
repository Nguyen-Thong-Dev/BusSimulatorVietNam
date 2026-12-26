#!/usr/bin/env python3
"""v0.2.1 Stage 3 (Km 2.10 - Km 3.20: Nga Ba Tan Van -> ICD Tan Van -> Cau Dong Nai Approach)
Photorealistic, 100% Brand-Free & Political-Free 3D World Asset Kit Builder.

Authority: ADR-0008 Rev 5.1 (+28 Bespoke Street-View 3D GLBs -> 80 Total World VN GLBs).
Builds ALL 28 brand-new GLBs into assets/world_vn/{landmarks,buildings,foliage,props}/ referencing
ONLY the precompiled Square PoT PBR textures in assets/world_vn/textures/ via external relative URIs.

STRICT STAGE 3+ NEUTRALITY:
  - ZERO political flags, party/state/military/religious emblems or slogans.
  - ZERO real-world copyrighted brands or real business names.

Run cleanly via headless Blender 5.3 CLI:
  "C:/Program Files/Blender Foundation/Blender 5.3/blender.exe" --background --python tools/blender/world_vn/build_km03_photoreal_kit.py
With Cycles QA contact sheets strictly into _staging/world_vn_qa/:
  "C:/Program Files/Blender Foundation/Blender 5.3/blender.exe" --background --python tools/blender/world_vn/build_km03_photoreal_kit.py -- --qa-renders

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

# --- A. NEW STAGE 3 PBR ATLASES (100% Brand-Free & Political-Free) ---
# 1. mat_km03_port_logistics (vn_km03_port_logistics_albedo.jpg)
UV_P3_CONT_NAVY = (0.008, 0.886, 0.492, 0.992)
UV_P3_CONT_RUST = (0.008, 0.763, 0.492, 0.870)
UV_P3_CONT_GREEN = (0.008, 0.640, 0.492, 0.746)
UV_P3_CONT_OCHRE = (0.008, 0.513, 0.492, 0.622)

UV_P3_WH_WHITE = (0.508, 0.762, 0.656, 0.986)
UV_P3_WH_GREY = (0.674, 0.762, 0.746, 0.986)
UV_P3_WH_SHUTTER = (0.760, 0.756, 0.954, 0.928)
UV_P3_WH_DOCK = (0.508, 0.756, 0.990, 0.986)
UV_P3_BARGE_STEEL = (0.508, 0.568, 0.740, 0.744)
UV_P3_PORT_TRUSS = (0.754, 0.684, 0.990, 0.744)
UV_P3_PORT_GRATE = (0.508, 0.510, 0.740, 0.564)

UV_P3_VILLA_TILE = (0.008, 0.258, 0.492, 0.492)
UV_P3_VILLA_WALL = (0.008, 0.008, 0.492, 0.246)
UV_P3_VILLA_STUCCO = (0.232, 0.078, 0.278, 0.236)
UV_P3_VILLA_BALUST = (0.012, 0.008, 0.488, 0.064)

UV_P3_HIGHRISE = (0.506, 0.008, 0.744, 0.494)
UV_P3_HR_CONC = (0.614, 0.260, 0.634, 0.360)
UV_P3_HR_GLASS = (0.530, 0.405, 0.596, 0.460)
UV_P3_ALU_AMBER = (0.758, 0.382, 0.990, 0.492)
UV_P3_ALU_TEAL = (0.758, 0.258, 0.990, 0.368)
UV_P3_ALU_WHITE = (0.758, 0.132, 0.990, 0.242)
UV_P3_ALU_TEAL_DK = (0.758, 0.010, 0.990, 0.118)

# 2. mat_km03_tanvan_urban (vn_km03_tanvan_urban_albedo.jpg)
UV_TV_TH_FULL = (0.008, 0.508, 0.492, 0.992)
UV_TV_TH_UPPER = (0.008, 0.705, 0.492, 0.990)
UV_TV_TH_LOWER = (0.008, 0.508, 0.492, 0.698)
UV_TV_TH_CREAM = (0.212, 0.918, 0.260, 0.982)
UV_TV_TH_SHUTTER = (0.044, 0.512, 0.210, 0.648)
UV_TV_TH_DOOR = (0.288, 0.512, 0.456, 0.648)

UV_TV_SH_FULL = (0.508, 0.508, 0.990, 0.990)
UV_TV_SH_UPPER = (0.508, 0.656, 0.990, 0.946)
UV_TV_SH_LOWER = (0.508, 0.508, 0.990, 0.646)
UV_TV_SH_SAGE = (0.510, 0.666, 0.590, 0.896)
UV_TV_SH_SHUTTER = (0.558, 0.510, 0.944, 0.622)

UV_TV_BLUE_TIN = (0.008, 0.364, 0.492, 0.490)
UV_TV_TARP_AWN = (0.012, 0.272, 0.486, 0.328)
UV_TV_TIRES_RIMS = (0.012, 0.172, 0.486, 0.262)
UV_TV_EATERY_BOT = (0.008, 0.010, 0.492, 0.152)

UV_TV_ACCORDION = (0.506, 0.342, 0.990, 0.494)
UV_TV_IRON_FENCE = (0.506, 0.176, 0.990, 0.324)
UV_TV_AGGREGATE = (0.506, 0.092, 0.990, 0.160)
UV_TV_RW_BARRIER = (0.506, 0.010, 0.990, 0.080)

# 3. mat_km03_signs_props (vn_km03_signs_props_albedo.jpg)
UV_S3_NAM_DONG = (0.004, 0.879, 0.496, 0.996)      # Row 0A: TRAM XANG DAU NAM DONG
UV_S3_TAN_PHUC = (0.504, 0.879, 0.996, 0.996)      # Row 0B: BAI CONTAINER TAN PHUC
UV_S3_BEN_SONG = (0.004, 0.754, 0.496, 0.871)      # Row 1A: CANG HANG HOA BEN SONG
UV_S3_MINH_TAM = (0.504, 0.754, 0.996, 0.871)      # Row 1B: GARA CO KHI MINH TAM
UV_S3_HOA_BINH = (0.004, 0.629, 0.496, 0.746)      # Row 2A: MAM VO XE TAI HOA BINH
UV_S3_DONG_QUE = (0.504, 0.629, 0.996, 0.746)      # Row 2B: COM BINH DAN DONG QUE
UV_S3_THANH_DAT = (0.004, 0.504, 0.496, 0.621)     # Row 3A: CO GIOI THANH DAT
UV_S3_AN_THINH = (0.504, 0.504, 0.996, 0.621)      # Row 3B: VAT LIEU XAY DUNG AN THINH
UV_S3_GANTRY_GREEN = (0.004, 0.348, 0.621, 0.496)  # Row 4A: QL.1A TP. BIEN HOA - DA LAT
UV_S3_GANTRY_BLUE = (0.629, 0.348, 0.996, 0.496)   # Row 4B: DT.743 / CANG BEN SONG
UV_S3_SAFETY_BB = (0.004, 0.176, 0.621, 0.340)     # Row 5A: AN TOAN GIAO THONG
UV_S3_CAU_DN = (0.629, 0.176, 0.996, 0.340)        # Row 5B: CAU DONG NAI 500m
UV_S3_URBAN_R420 = (0.004, 0.004, 0.371, 0.168)    # Row 6A: QCVN R.420 Urban Zone Silhouette
UV_S3_RW_CHEVRON = (0.379, 0.004, 0.684, 0.168)    # Row 6B: Red-White Diagonal Chevron
UV_S3_YB_CURB = (0.691, 0.004, 0.996, 0.168)       # Row 6C: Yellow-Black Port Curb

# Clean solid color swatches inside vn_km03_signs_props_albedo.jpg (non-emissive corners)
UV_S3_SW_BLUE = (0.016, 0.122, 0.060, 0.154)
UV_S3_SW_WHITE = (0.198, 0.064, 0.220, 0.120)
UV_S3_SW_SILVER = (0.016, 0.718, 0.044, 0.738)
UV_S3_SW_AMBER = (0.940, 0.882, 0.985, 0.900)
UV_S3_SW_NAVY = (0.512, 0.955, 0.542, 0.985)
UV_S3_SW_GREEN = (0.016, 0.360, 0.044, 0.388)
UV_S3_SW_RED = (0.520, 0.640, 0.546, 0.664)
UV_S3_SW_YELLOW = (0.042, 0.440, 0.060, 0.456)
UV_S3_SW_TEAL = (0.012, 0.884, 0.036, 0.904)

# --- B. REUSED STAGE 1 & STAGE 2 SHARED ATLASES (0 EXTRA VRAM!) ---
UV_IND_ORANGE = (0.510, 0.408, 0.990, 0.490)
UV_IND_TEAL = (0.510, 0.308, 0.990, 0.392)
UV_IND_TIRE = (0.510, 0.208, 0.742, 0.292)
UV_IND_MESH = (0.758, 0.208, 0.990, 0.292)
UV_IND_WHITE_ALU = (0.512, 0.908, 0.988, 0.990)
UV_IND_EMERALD = (0.512, 0.860, 0.988, 0.896)
UV_IND_BLUE = (0.512, 0.666, 0.988, 0.704)
UV_IND_GLASS_TOP = (0.510, 0.716, 0.742, 0.846)
UV_IND_GLASS_BOT = (0.510, 0.522, 0.742, 0.652)

UV_MAT_PLASTER = (0.010, 0.510, 0.490, 0.990)
UV_MAT_CLAY_TILE = (0.510, 0.510, 0.990, 0.990)
UV_MAT_GREEN_CORR = (0.010, 0.010, 0.240, 0.490)
UV_MAT_ZINC_CORR = (0.260, 0.010, 0.490, 0.490)
UV_MAT_CONCRETE = (0.510, 0.260, 0.990, 0.490)
UV_MAT_BLUE_CORR = (0.510, 0.010, 0.990, 0.240)

UV_FOL_LEAF_A = (0.010, 0.510, 0.490, 0.990)
UV_FOL_LEAF_B = (0.510, 0.010, 0.990, 0.490)
UV_BARK_SHADE = (0.010, 0.010, 0.490, 0.990)


# ===========================================================================
# SHARED PBR MATERIAL FACTORIES
# ===========================================================================
ORM_MAP = {
    "mat_km03_port_logistics": "vn_km03_port_logistics_orm.png",
    "mat_km03_tanvan_urban": "vn_km03_tanvan_urban_orm.png",
    "mat_km02_industrial": "vn_km02_industrial_orm.png",
    "mat_materials_roof": "vn_materials_roof_orm.png",
}


def make_mat_port(emission_strength: float = 0.14):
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


def make_mat_tanvan(emission_strength: float = 0.14):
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


def make_mat_signs_km03(emissive: bool = True, roughness: float = 0.38, metallic: float = 0.18, emission_strength: float = 0.28):
    return gc.make_pbr_mat(
        "mat_km03_signs_props",
        albedo_file="vn_km03_signs_props_albedo.jpg",
        emissive_file="vn_km03_signs_props_emissive.png" if (emissive and emission_strength > 0.0) else None,
        emission_strength=emission_strength if emissive else 0.0,
        metallic=metallic,
        roughness=roughness,
        double_sided=False,
    )


def make_mat_industrial(emission_strength: float = 0.0):
    return gc.make_pbr_mat(
        "mat_km02_industrial",
        albedo_file="vn_km02_industrial_albedo.jpg",
        normal_file="vn_km02_industrial_normal.png",
        orm_file="vn_km02_industrial_orm.png",
        emissive_file="vn_km02_industrial_emissive.png" if emission_strength > 0.0 else None,
        emission_strength=emission_strength,
        normal_strength=0.88,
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
        emission_strength=2.4,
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


def add_recessed_bay(bm, cx, y0, y1, z_face, bay_w, recess_d, mat_jamb, uv_jamb, mat_panel, uv_panel, eyebrow=True):
    x0, x1 = cx - bay_w * 0.5, cx + bay_w * 0.5
    z_panel = z_face + 0.04
    z_frame = z_face + max(0.18, recess_d)
    fw = 0.14
    gc.bm_add_quad_g(bm, (x0, y0, z_panel), (x1, y0, z_panel), (x1, y1, z_panel), (x0, y1, z_panel), uv_panel, mat_panel)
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
    for lx in (-0.38, 0.38):
        for lz in (-0.24, 0.24):
            gc.bm_add_box_uv_g(bm, (cx + lx, y_base + 0.24, cz + lz), (0.05, 0.48, 0.05), mat_idx, uv_frame, skip_bottom=True)
    gc.bm_add_cyl_uv_g(bm, (cx, y_base + 0.80, cz), 0.36, 0.36, 1.30, axis_g="X", segs=8, mat_idx=mat_idx, uv_box=uv_tank)


def add_fuel_dispenser_km03(bm, cx, y_base, cz, mat_port, mat_ind):
    """Detailed 3D amber-gold & ocean-teal petrol dispenser pump (100% original Nam Dong styling)."""
    gc.bm_add_box_uv_g(bm, (cx, y_base + 0.52, cz), (1.06, 1.04, 0.58), mat_port, UV_P3_ALU_WHITE, skip_bottom=True)
    gc.bm_add_box_uv_g(bm, (cx, y_base + 1.36, cz), (0.98, 0.64, 0.52), mat_ind, UV_IND_GLASS_BOT)
    gc.bm_add_box_uv_g(bm, (cx, y_base + 1.84, cz), (1.10, 0.34, 0.62), mat_port, UV_P3_ALU_AMBER)
    for sx in (-0.54, 0.54):
        gc.bm_add_box_uv_g(bm, (cx + sx, y_base + 1.15, cz), (0.07, 1.15, 0.07), mat_ind, UV_IND_TIRE)


def add_excavator_compact(bm, cx, y_base, cz, yaw_deg, scale_s, mat_ind, uv_body, mat_roof, boom_pitch=1.18):
    """Crisp low-poly (~156 tris) 3D articulated crawler excavator rotated cleanly by yaw_deg."""
    ang = math.radians(yaw_deg)
    ca, sa = math.cos(ang), math.sin(ang)

    def xpt(lx, ly, lz):
        sx, sy, sz = lx * scale_s, ly * scale_s, lz * scale_s
        return (cx + sx * ca + sz * sa, y_base + sy, cz - sx * sa + sz * ca)

    for tx in (-1.00, 1.00):
        add_box_rot_y(bm, xpt(tx, 0.40, 0.0), (0.54 * scale_s, 0.80 * scale_s, 3.55 * scale_s), yaw_deg, mat_ind, UV_IND_TIRE, skip_bottom=True)
    add_box_rot_y(bm, xpt(0.0, 1.56, -0.42), (2.30 * scale_s, 1.24 * scale_s, 2.85 * scale_s), yaw_deg, mat_ind, uv_body)
    add_box_rot_y(bm, xpt(-0.60, 2.14, 0.56), (0.96 * scale_s, 1.52 * scale_s, 1.38 * scale_s), yaw_deg, mat_ind, UV_IND_GLASS_TOP)
    p_base = xpt(0.36, 1.62, 0.62)
    p_elbow = xpt(0.36, 1.62 + 3.45 * boom_pitch, 2.48)
    p_wrist = xpt(0.36, 1.62 + 1.15 * boom_pitch, 4.05)
    gc.bm_add_beam_g(bm, p_base, p_elbow, 0.40 * scale_s, mat_ind, uv_body)
    gc.bm_add_beam_g(bm, p_elbow, p_wrist, 0.28 * scale_s, mat_ind, uv_body)
    add_box_rot_y(bm, xpt(0.36, 1.62 + 0.62 * boom_pitch, 4.18), (0.92 * scale_s, 0.74 * scale_s, 0.84 * scale_s), yaw_deg, mat_ind, UV_IND_TIRE)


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


def add_container_40ft(bm, cx, y_bot, cz, yaw_deg, mat_port, uv_cont, length=12.15, width=2.44, height=2.58, skip_bottom=False):
    """Unbranded corrugated 40ft (or 20ft) shipping container cleanly seated at y_bot."""
    add_box_rot_y(
        bm, (cx, y_bot + height * 0.5, cz), (length, height, width), yaw_deg,
        mat_idx=mat_port,
        uv_front=uv_cont, uv_back=uv_cont,
        uv_left=uv_cont, uv_right=uv_cont,
        uv_top=uv_cont, uv_bottom=uv_cont,
        skip_bottom=skip_bottom,
    )


# ===========================================================================
# A. 8 NEW STAGE 3 HERO LANDMARKS (assets/world_vn/landmarks/)
# ===========================================================================

def build_01_hero_tan_van_overpass_gantry():
    """1. hero_tan_van_overpass_gantry.glb (~26m W x 9.0m H x 2.0m D; DRIVE-THROUGH PORTAL GANTRY!).
    Outer legs strictly |X| >= 12.2m, underside clearance Y >= 6.4m!
    Row 4A green 'TP. BIEN HOA - DA LAT' + Row 4B blue 'DT.743 / CANG BEN SONG' facing +Z!
    """
    gc.clear_scene_safely()
    m_sign = make_mat_signs_km03(True)  # 0
    m_roof = make_mat_materials_roof()  # 1 (galvanized highway steel & concrete footings)
    m_led = make_mat_lamp_emissive()    # 2 (overhead sign floodlights)
    bm = bmesh.new()

    # 1. Twin Outer Steel Truss Portal Legs strictly at X = +-12.62m (inner face |X| = 12.24m >= 12.20m!)
    for side in (-1.0, 1.0):
        lx = side * 12.62
        # Concrete pier footing (width 0.72m -> inner face |X| = 12.26m >= 12.20m!)
        gc.bm_add_box_uv_g(bm, (lx, 0.35, 0.0), (0.72, 0.70, 1.72), 1, UV_MAT_CONCRETE, skip_bottom=True)
        # Twin vertical steel leg tubes at Z = +-0.58m (Y = 0.70..8.65m)
        for lz in (-0.58, 0.58):
            gc.bm_add_box_uv_g(bm, (lx, 4.68, lz), (0.28, 7.96, 0.28), 1, UV_MAT_ZINC_CORR, skip_bottom=True)
        # Diagonal side web braces along each portal leg (4 bays)
        for bi in range(4):
            y0 = 0.90 + bi * 1.85
            y1 = y0 + 1.85
            add_lite_strut(bm, (lx, y0, -0.58), (lx, y1, 0.58), 0.11, 1, UV_MAT_ZINC_CORR)
            add_lite_strut(bm, (lx, y0, 0.58), (lx, y1, -0.58), 0.11, 1, UV_MAT_ZINC_CORR)
        # Top cap plate
        gc.bm_add_box_uv_g(bm, (lx, 8.70, 0.0), (0.64, 0.18, 1.56), 1, UV_MAT_ZINC_CORR)

    # 2. Wide Overhead Open Box-Truss Spanning Highway (bottom chord Y = 6.62m >= 6.40m across full span!)
    span_w = 25.60
    for cy in (6.72, 8.38):
        for cz in (-0.56, 0.56):
            gc.bm_add_box_uv_g(bm, (0.0, cy, cz), (span_w, 0.18, 0.18), 1, UV_MAT_ZINC_CORR)
    # Truss diagonal lacing bays across overhead beam (8 bays, lightweight struts!)
    for bi in range(8):
        x0 = -12.0 + bi * 3.0
        x1 = x0 + 3.0
        add_lite_strut(bm, (x0, 6.72, 0.56), (x1, 8.38, 0.56), 0.11, 1, UV_MAT_ZINC_CORR)
        add_lite_strut(bm, (x0, 8.38, -0.56), (x1, 6.72, -0.56), 0.11, 1, UV_MAT_ZINC_CORR)
        add_lite_strut(bm, (x0, 6.72, -0.56), (x0, 8.38, -0.56), 0.10, 1, UV_MAT_ZINC_CORR)
        add_lite_strut(bm, (x0, 6.72, 0.56), (x0, 6.72, -0.56), 0.10, 1, UV_MAT_ZINC_CORR)

    # Maintenance catwalk deck strictly at Y = 6.56m (>= 6.40m!)
    gc.bm_add_box_uv_g(bm, (0.0, 6.58, 0.0), (24.40, 0.08, 1.10), 1, UV_MAT_ZINC_CORR)

    # 3. Crisp QCVN Directional Highway Signs Mounted on +Z Face (bottom strictly Y = 6.52m >= 6.40m!)
    # Row 4A Green Straight Highway Board ("QL.1A TP. BIEN HOA - DA LAT"): W = 12.2m, H = 2.26m, Y = 6.54..8.80m
    add_sign_panel(bm, -3.40, 7.67, 0.74, 12.20, 2.26, 0.14, 0, UV_S3_GANTRY_GREEN, UV_S3_SW_SILVER, "Z", False)
    # Row 4B Blue Interchange Exit Board ("DT.743 / CANG BEN SONG"): W = 7.4m, H = 2.26m, Y = 6.54..8.80m
    add_sign_panel(bm, 7.20, 7.67, 0.74, 7.40, 2.26, 0.14, 0, UV_S3_GANTRY_BLUE, UV_S3_SW_SILVER, "Z", False)

    # Overhead Sign Floodlight Bracket Arms & Lamps reaching Z = +1.00m (D = 2.00m) and Y = 9.00m!
    for lx in (-7.2, -3.4, 0.4, 5.4, 9.0):
        gc.bm_add_box_uv_g(bm, (lx, 8.92, 0.45), (0.08, 0.08, 1.10), 1, UV_MAT_ZINC_CORR)
        gc.bm_add_box_uv_g(bm, (lx, 8.92, 0.98), (0.38, 0.16, 0.22), 2, (0.0, 0.0, 1.0, 1.0))

    return gc.export_world_glb(
        "Hero_TanVan_OverpassGantry", bm, [m_sign, m_roof, m_led],
        os.path.join(LANDMARKS_DIR, "hero_tan_van_overpass_gantry.glb"),
        orm_mat_map=ORM_MAP,
    )


def build_02_hero_tram_xang_nam_dong():
    """2. hero_tram_xang_nam_dong.glb (~24.5m W x 9.0m H x 17.2m D; LIVE DRIVE-THROUGH FUEL PAD!).
    Open local X-axis fuel lane Z in [-4.5..+4.5], H_clear >= 5.4m!
    Twin pump islands at Z = +-5.05m w/ 4 dispensers, glossy amber-gold & ocean-teal Alu canopy,
    Row 0A 'TRAM XANG DAU NAM DONG', rear office kiosk at Z in [-11..-8.2m] — ZERO flags!
    """
    gc.clear_scene_safely()
    m_port = make_mat_port(0.0)         # 0 (amber-gold & ocean-teal glossy Alu cladding)
    m_ind = make_mat_industrial(0.0)    # 1 (glass & tire/hose details)
    m_sign = make_mat_signs_km03(True)  # 2 (Row 0A TRAM XANG DAU NAM DONG + yellow-black curbs)
    m_roof = make_mat_materials_roof()  # 3 (concrete island pads)
    m_led = make_mat_lamp_emissive()    # 4 (overhead soffit LEDs)
    bm = bmesh.new()

    # 1. Twin Parallel Fuel Pump Islands strictly OUTSIDE Z in [-4.50..+4.50]!
    # Centered at Z = +-5.05m, D = 0.92m -> inner curb at |Z| = 4.59m (9.18m wide clear drive lane!)
    for iz in (-5.05, 5.05):
        gc.bm_add_box_uv_g(bm, (0.0, 0.11, iz), (20.20, 0.22, 0.92), 3, UV_MAT_CONCRETE, skip_bottom=True)
        for ex in (-10.18, 10.18):
            gc.bm_add_box_uv_g(bm, (ex, 0.12, iz), (0.34, 0.24, 0.96), 2, UV_S3_YB_CURB, skip_bottom=True)
            gc.bm_add_cyl_uv_g(bm, (ex, 0.56, iz), 0.08, 0.08, 0.72, axis_g="Y", segs=6, mat_idx=0, uv_box=UV_P3_ALU_AMBER)
        # 3 ocean-teal & white Alu columns per island (Y = 0.22..5.58m)
        for cx in (-8.60, 0.0, 8.60):
            gc.bm_add_box_uv_g(bm, (cx, 2.90, iz), (0.52, 5.36, 0.52), 0, UV_P3_ALU_WHITE, skip_bottom=True)
            gc.bm_add_box_uv_g(bm, (cx, 0.72, iz), (0.58, 1.00, 0.58), 0, UV_P3_ALU_TEAL, skip_bottom=True)
            gc.bm_add_box_uv_g(bm, (cx, 5.10, iz), (0.58, 0.42, 0.58), 0, UV_P3_ALU_AMBER)
        # 2 detailed 3D dispensers per island (4 total!)
        for dx in (-4.30, 4.30):
            add_fuel_dispenser_km03(bm, dx, 0.22, iz, 0, 1)

    # 2. Glossy Amber-Gold & Ocean-Teal Multi-Tier Canopy (soffit strictly Y = 5.55m >= 5.40m!)
    # Lower ocean-teal deck (W = 24.4m, D = 12.2m -> Z in [-6.10..+6.10], Y = 5.55..6.50m)
    gc.bm_add_box_uv_g(
        bm, (0.0, 6.02, 0.0), (24.40, 0.95, 12.20), 0,
        uv_front=UV_P3_ALU_TEAL, uv_back=UV_P3_ALU_TEAL,
        uv_left=UV_P3_ALU_TEAL, uv_right=UV_P3_ALU_TEAL,
        uv_top=UV_P3_ALU_WHITE, uv_bottom=UV_P3_ALU_WHITE,
    )
    # Recessed warm overhead LED panels at Y = 5.52m (>= 5.40m!)
    for lx in (-7.4, 0.0, 7.4):
        for lz in (-2.2, 2.2):
            gc.bm_add_box_uv_g(bm, (lx, 5.53, lz), (2.40, 0.05, 0.64), 4, (0.0, 0.0, 1.0, 1.0))

    # Crisp white separator moulding & upper amber-gold fascia parapet (Y = 6.50..7.78m)
    gc.bm_add_box_uv_g(bm, (0.0, 6.56, 0.0), (24.54, 0.14, 12.34), 0, UV_P3_ALU_WHITE)
    gc.bm_add_box_uv_g(bm, (0.0, 7.20, 0.0), (24.50, 1.16, 12.30), 0, UV_P3_ALU_AMBER)

    # Sculpted Architectural Stepped Roof Crown reaching Y = 9.00m (ZERO flags!)
    gc.bm_add_box_uv_g(bm, (0.0, 8.22, 0.0), (15.40, 0.88, 7.40), 0, UV_P3_ALU_TEAL_DK, skip_bottom=True)
    gc.bm_add_box_uv_g(bm, (0.0, 8.82, 0.0), (9.60, 0.36, 4.20), 0, UV_P3_ALU_AMBER, skip_bottom=True)

    # Crisp Row 0A "TRAM XANG DAU NAM DONG" Fascia Signboards on Front (+Z) & X-Axis Approaches!
    add_sign_panel(bm, 0.0, 6.72, 6.20, 19.80, 2.08, 0.14, 2, UV_S3_NAM_DONG, UV_S3_SW_TEAL, "Z", False)
    add_sign_panel(bm, -12.30, 6.72, 0.0, 10.60, 1.98, 0.14, 2, UV_S3_NAM_DONG, UV_S3_SW_TEAL, "X", True)
    add_sign_panel(bm, 12.30, 6.72, 0.0, 10.60, 1.98, 0.14, 2, UV_S3_NAM_DONG, UV_S3_SW_TEAL, "X", False)

    # 3. Rear Station Convenience Office Kiosk strictly at Z in [-11.0..-8.2m] (Total D = 17.2m!)
    gc.bm_add_box_uv_g(bm, (0.0, 0.09, -9.60), (15.00, 0.18, 2.80), 3, UV_MAT_CONCRETE, skip_bottom=True)
    gc.bm_add_box_uv_g(
        bm, (0.0, 2.15, -9.60), (14.20, 3.94, 2.65), 0,
        uv_front=UV_P3_ALU_WHITE, uv_back=UV_P3_ALU_WHITE,
        uv_left=UV_P3_ALU_WHITE, uv_right=UV_P3_ALU_WHITE,
        uv_top=UV_P3_ALU_WHITE, skip_bottom=True,
    )
    for gx in (-4.4, 0.0, 4.4):
        add_recessed_bay(bm, gx, 0.35, 3.05, -8.27, 3.30, 0.26, 0, UV_P3_ALU_TEAL, 1, UV_IND_GLASS_TOP, eyebrow=False)
    gc.bm_add_box_uv_g(bm, (0.0, 4.30, -9.40), (14.80, 0.42, 3.20), 0, UV_P3_ALU_AMBER)

    return gc.export_world_glb(
        "Hero_TramXang_NamDong", bm, [m_port, m_ind, m_sign, m_roof, m_led],
        os.path.join(LANDMARKS_DIR, "hero_tram_xang_nam_dong.glb"),
        orm_mat_map=ORM_MAP,
    )


def build_03_hero_port_gate_tan_phuc():
    """3. hero_port_gate_tan_phuc.glb (~22.5m W x 8.2m H x 6.0m D; DRIVE-THROUGH CONTAINER DEPOT PORTAL!).
    Central opening |X| <= 6.5m, H_clear >= 5.8m! Deep steel-blue & amber portal beam w/ Row 0B
    'BAI CONTAINER TAN PHUC', twin weighbridge guardhouses on outer flanks!
    """
    gc.clear_scene_safely()
    m_port = make_mat_port(0.0)         # 0
    m_ind = make_mat_industrial(0.0)    # 1
    m_sign = make_mat_signs_km03(True)  # 2 (Row 0B BAI CONTAINER TAN PHUC + yellow-black curbs)
    m_roof = make_mat_materials_roof()  # 3
    bm = bmesh.new()

    # 1. Twin Structural Steel-Blue Gate Piers + Weighbridge Guardhouses strictly OUTSIDE |X| >= 6.60m!
    for side in (-1.0, 1.0):
        px = side * 7.18
        # Yellow-black chevron concrete curb base (W = 1.12m -> inner face |X| = 6.62m > 6.50m!)
        gc.bm_add_box_uv_g(bm, (px, 0.24, 0.0), (1.12, 0.48, 2.80), 2, UV_S3_YB_CURB, skip_bottom=True)
        # Main vertical deep steel-blue pier (Y = 0.48..6.02m)
        gc.bm_add_box_uv_g(bm, (px, 3.25, 0.0), (0.98, 5.54, 1.95), 0, UV_P3_CONT_NAVY, skip_bottom=True)
        # Amber steel accent collar
        gc.bm_add_box_uv_g(bm, (px, 5.75, 0.0), (1.08, 0.34, 2.08), 0, UV_P3_ALU_AMBER)

        # Flanking Weighbridge Guardhouse Booth on BOTH outer flanks (|X| in [7.70..11.25m], D = 5.90m!)
        gx = side * 9.48
        gc.bm_add_box_uv_g(bm, (gx, 0.16, 0.0), (3.55, 0.32, 5.95), 2, UV_S3_YB_CURB, skip_bottom=True)
        gc.bm_add_box_uv_g(
            bm, (gx, 1.95, 0.0), (3.30, 3.26, 5.10), 0,
            uv_front=UV_P3_WH_WHITE, uv_back=UV_P3_WH_WHITE,
            uv_left=UV_P3_WH_WHITE, uv_right=UV_P3_WH_WHITE,
            uv_top=UV_P3_WH_GREY, skip_bottom=True,
        )
        # Panoramic observation windows facing BOTH road (+Z) & inner weighbridge lane
        gc.bm_add_box_uv_g(bm, (gx, 2.25, 2.58), (2.55, 1.35, 0.08), 1, UV_IND_GLASS_TOP)
        gc.bm_add_box_uv_g(bm, (gx - side * 1.66, 2.25, 0.0), (0.08, 1.35, 3.60), 1, UV_IND_GLASS_TOP)
        # Sloped deep-blue corrugated metal roof overhang over each guardhouse
        add_solid_sloped_slab_z(bm, gx - 1.78, gx + 1.78, 3.65, 2.95, 4.05, -2.95, 0.14, 3, UV_MAT_BLUE_CORR, 0, UV_P3_ALU_AMBER)

    # 2. Wide Deep Steel-Blue & Amber Overhead Portal Beam (underside strictly Y = 5.98m >= 5.80m!)
    gc.bm_add_box_uv_g(bm, (0.0, 6.92, 0.0), (22.50, 1.88, 2.10), 0, UV_P3_CONT_NAVY)
    gc.bm_add_box_uv_g(bm, (0.0, 6.12, 0.0), (22.62, 0.28, 2.18), 0, UV_P3_ALU_AMBER)
    # 3 structural steel stiffener ribs across central clear span (strictly Y = 5.96..6.12m >= 5.80m!)
    for rx in (-4.40, 0.0, 4.40):
        gc.bm_add_box_uv_g(bm, (rx, 6.04, 0.0), (0.24, 0.16, 2.22), 0, UV_P3_BARGE_STEEL)
    # Sculpted steel crown truss parapet atop portal beam reaching Y = 8.20m (ZERO flags!)
    gc.bm_add_box_uv_g(bm, (0.0, 8.02, 0.0), (16.40, 0.36, 1.65), 0, UV_P3_PORT_TRUSS, skip_bottom=True)

    # Crisp Row 0B "BAI CONTAINER TAN PHUC" Signboard on BOTH +Z & -Z faces!
    add_sign_panel(bm, 0.0, 6.96, 1.12, 15.20, 1.72, 0.14, 2, UV_S3_TAN_PHUC, UV_S3_SW_NAVY, "Z", False)
    add_sign_panel(bm, 0.0, 6.96, -1.12, 15.20, 1.72, 0.14, 2, UV_S3_TAN_PHUC, UV_S3_SW_NAVY, "Z", True)

    return gc.export_world_glb(
        "Hero_PortGate_TanPhuc", bm, [m_port, m_ind, m_sign, m_roof],
        os.path.join(LANDMARKS_DIR, "hero_port_gate_tan_phuc.glb"),
        orm_mat_map=ORM_MAP,
    )


def build_04_hero_tan_van_terracotta_villa():
    """4. hero_tan_van_terracotta_villa.glb (~24m W x 15.5m H x 16m D; Iconic Multi-Gable Terracotta Villa!).
    3-story Vietnamese terracotta-tile waterfront villa w/ steep layered orange tile roofs,
    carved arched windows, balconies & balustrades matching step_344_shot_1_stop23_1_v0.png!
    """
    gc.clear_scene_safely()
    m_port = make_mat_port(0.14)        # 0 (terracotta tiles, warm yellow stucco, arched windows, balustrade)
    m_ind = make_mat_industrial(0.0)    # 1 (dark glass)
    m_roof = make_mat_materials_roof()  # 2 (concrete podium & trim)
    bm = bmesh.new()

    # 1. Ground Stone Podium (W = 24.0m, D = 15.8m, H = 0.50m)
    gc.bm_add_box_uv_g(bm, (0.0, 0.25, 0.0), (24.0, 0.50, 15.8), 2, UV_MAT_CONCRETE, skip_bottom=True)

    # 2. Floor 1 + Floor 2 Grand Villa Main Body (split cleanly per story so arched windows stay true-aspect!)
    for fy0, fh in ((0.50, 3.68), (4.18, 3.92)):
        gc.bm_add_box_uv_g(
            bm, (0.0, fy0 + fh * 0.5, -0.40), (22.8, fh, 13.6), 0,
            uv_front=UV_P3_VILLA_WALL, uv_back=UV_P3_VILLA_WALL,
            uv_left=UV_P3_VILLA_WALL, uv_right=UV_P3_VILLA_WALL,
            uv_top=UV_P3_VILLA_STUCCO, skip_bottom=True,
        )
    # Prominent classical stucco vertical pilasters framing the 3 symmetrical front wings
    for px in (-11.3, -4.6, 4.6, 11.3):
        gc.bm_add_box_uv_g(bm, (px, 4.30, 6.48), (0.68, 7.60, 0.42), 0, UV_P3_VILLA_STUCCO, skip_bottom=True)
    # Floor 2 horizontal balcony slab + classical carved balustrade wrapping front (+Z = 6.4..7.7m)
    gc.bm_add_box_uv_g(bm, (0.0, 4.18, 7.05), (23.2, 0.26, 1.45), 0, UV_P3_VILLA_STUCCO)
    gc.bm_add_box_uv_g(bm, (0.0, 4.78, 7.68), (23.0, 0.96, 0.22), 0, UV_P3_VILLA_BALUST)
    # Ground colonnade columns supporting upper veranda
    for cx in (-10.8, -7.2, -3.6, 3.6, 7.2, 10.8):
        gc.bm_add_box_uv_g(bm, (cx, 2.28, 7.45), (0.42, 3.58, 0.42), 0, UV_P3_VILLA_STUCCO, skip_bottom=True)

    # Steep terracotta rain-eave skirt roof wrapping above Floor 1 veranda (matches step_344 layered eaves!)
    add_solid_sloped_slab_z(bm, -11.9, 11.9, 3.95, 7.90, 4.85, 6.35, 0.14, 0, UV_P3_VILLA_TILE, 0, UV_P3_VILLA_STUCCO)

    # 3. Floor 3 Stepped Central Pavilion (W = 14.6m, D = 11.2m, Y = 8.10..11.55m)
    gc.bm_add_box_uv_g(
        bm, (0.0, 9.82, -0.40), (14.6, 3.45, 11.2), 0,
        uv_front=UV_P3_VILLA_WALL, uv_back=UV_P3_VILLA_WALL,
        uv_left=UV_P3_VILLA_WALL, uv_right=UV_P3_VILLA_WALL,
        uv_top=UV_P3_VILLA_STUCCO, skip_bottom=True,
    )
    # Recessed grand central upper arched terrace opening
    add_recessed_bay(bm, 0.0, 8.20, 10.95, 5.22, 4.80, 0.36, 0, UV_P3_VILLA_STUCCO, 1, UV_IND_GLASS_TOP, eyebrow=True)
    # 3rd-floor front carved balcony balustrade
    gc.bm_add_box_uv_g(bm, (0.0, 8.15, 5.95), (15.0, 0.24, 1.50), 0, UV_P3_VILLA_STUCCO)
    gc.bm_add_box_uv_g(bm, (0.0, 8.72, 6.58), (14.8, 0.92, 0.22), 0, UV_P3_VILLA_BALUST)

    # 4. SIGNATURE MULTI-GABLE STEEP TERRACOTTA ROOFS (Main Crown + Left/Right Wing Gables + Grand Front Gable!)
    # Main longitudinal terracotta pitched roof crowning Floor 3 (eave Y=11.50m -> ridge Y=15.38m!)
    add_pitched_gable_roof(
        bm, 0.0, -0.40, 15.20, 11.60, 11.50, 3.85, 0.65, 0.70,
        0, UV_P3_VILLA_TILE, 0, UV_P3_VILLA_STUCCO, ridge_along="X", thick=0.18
    )
    # Grand soaring forward-facing Center Gable projecting over central entrance (Y = 11.40..15.50m!)
    add_pitched_gable_roof(
        bm, 0.0, 3.60, 8.60, 6.60, 11.35, 4.05, 0.45, 0.55,
        0, UV_P3_VILLA_TILE, 0, UV_P3_VILLA_STUCCO, ridge_along="Z", thick=0.16
    )
    # Twin Left & Right Wing Forward-Facing Terracotta Gables crowning Floor 2 flanks (Y = 8.05..11.45m!)
    for wx in (-8.40, 8.40):
        add_pitched_gable_roof(
            bm, wx, -0.40, 6.40, 13.80, 8.05, 3.30, 0.42, 0.55,
            0, UV_P3_VILLA_TILE, 0, UV_P3_VILLA_STUCCO, ridge_along="Z", thick=0.16
        )

    return gc.export_world_glb(
        "Hero_TanVan_TerracottaVilla", bm, [m_port, m_ind, m_roof],
        os.path.join(LANDMARKS_DIR, "hero_tan_van_terracotta_villa.glb"),
        orm_mat_map=ORM_MAP,
    )


def build_05_hero_port_admin_hiproof():
    """5. hero_port_admin_hiproof.glb (~22m W x 11.2m H x 14.5m D; 2F White Port Admin Building w/ Hip Roof!).
    Paired right beside the terracotta villa in step_344_shot_1_stop23_1_v0.png!
    """
    gc.clear_scene_safely()
    m_port = make_mat_port(0.12)        # 0 (terracotta hip roof, crisp white Alu/plaster, glass)
    m_tv = make_mat_tanvan(0.10)        # 1 (cream plaster & upper windows)
    m_ind = make_mat_industrial(0.0)    # 2 (reflective dark glass)
    m_roof = make_mat_materials_roof()  # 3 (concrete steps/plinth)
    bm = bmesh.new()

    # 1. Raised entrance stone plinth (W = 22.0m, D = 14.5m, H = 0.42m)
    gc.bm_add_box_uv_g(bm, (0.0, 0.21, 0.0), (22.0, 0.42, 14.5), 3, UV_MAT_CONCRETE, skip_bottom=True)

    # 2. 2-Story Crisp White/Cream Office Block (W = 21.4m, D = 11.4m, Z in [-6.8..+4.6m], Y = 0.42..7.82m)
    gc.bm_add_box_uv_g(
        bm, (0.0, 4.12, -1.10), (21.4, 7.40, 11.4), 0,
        uv_front=UV_P3_ALU_WHITE, uv_back=UV_P3_ALU_WHITE,
        uv_left=UV_P3_ALU_WHITE, uv_right=UV_P3_ALU_WHITE,
        uv_top=UV_P3_ALU_WHITE, skip_bottom=True,
    )
    # Horizontal floor moulding cornice & recessed colonnade arcade windows on Floor 1 & Floor 2!
    gc.bm_add_box_uv_g(bm, (0.0, 4.10, -1.10), (21.8, 0.26, 11.8), 1, UV_TV_TH_CREAM)
    for wx in (-8.2, -4.4, 4.4, 8.2):
        add_recessed_bay(bm, wx, 0.95, 3.35, 4.62, 2.55, 0.30, 0, UV_P3_ALU_WHITE, 2, UV_IND_GLASS_BOT, eyebrow=True)
        add_recessed_bay(bm, wx, 4.75, 7.05, 4.62, 2.55, 0.30, 0, UV_P3_ALU_WHITE, 2, UV_IND_GLASS_TOP, eyebrow=True)
    # Central main lobby glass doors & Floor 2 director balcony!
    add_recessed_bay(bm, 0.0, 0.42, 3.45, 4.62, 3.80, 0.36, 0, UV_P3_ALU_WHITE, 2, UV_IND_GLASS_BOT, eyebrow=False)
    add_recessed_bay(bm, 0.0, 4.55, 7.10, 4.62, 3.60, 0.34, 0, UV_P3_ALU_WHITE, 2, UV_IND_GLASS_TOP, eyebrow=True)

    # Projecting Front Entrance Portico Canopy & Upper Terrace (Z in [+4.6..+7.2m], W = 7.4m!)
    gc.bm_add_box_uv_g(bm, (0.0, 4.18, 5.90), (7.40, 0.36, 2.65), 0, UV_P3_ALU_WHITE)
    gc.bm_add_box_uv_g(bm, (0.0, 4.82, 7.12), (7.20, 0.92, 0.18), 0, UV_P3_VILLA_BALUST)
    for px in (-3.25, 3.25):
        gc.bm_add_box_uv_g(bm, (px, 2.22, 6.85), (0.46, 3.60, 0.46), 0, UV_P3_ALU_WHITE, skip_bottom=True)

    # 3. Steep Terracotta-Tile 4-Slope Hipped Roof + Forward Accent Gable (Y = 7.82..11.20m!)
    add_hip_roof(bm, 0.0, -1.10, 21.40, 11.40, 7.86, 3.28, 0.65, 0, UV_P3_VILLA_TILE, 0, UV_P3_ALU_WHITE)
    add_pitched_gable_roof(
        bm, 0.0, 3.20, 7.20, 4.60, 7.86, 2.65, 0.35, 0.45,
        0, UV_P3_VILLA_TILE, 0, UV_P3_ALU_WHITE, ridge_along="Z", thick=0.14
    )

    return gc.export_world_glb(
        "Hero_PortAdmin_HipRoof", bm, [m_port, m_tv, m_ind, m_roof],
        os.path.join(LANDMARKS_DIR, "hero_port_admin_hiproof.glb"),
        orm_mat_map=ORM_MAP,
    )


def build_06_hero_port_jib_crane_pair():
    """6. hero_port_jib_crane_pair.glb (~14m W x 34m H x 18m D; White Lattice Luffing Port Jib Crane, STRICTLY <= 420 tris!).
    Matches the soaring white riverfront portal-base lattice luffing jib cranes in step_344!
    """
    gc.clear_scene_safely()
    m_port = make_mat_port(0.0)         # 0 (white painted steel & port lattice)
    m_ind = make_mat_industrial(0.0)    # 1 (operator cab glass & dark counterweight/bogies)
    m_roof = make_mat_materials_roof()  # 2 (galvanized cables & rails)
    bm = bmesh.new()

    # 1. Wide 4-Legged Portal Rail Gantry Base (X in [-6.8..+6.8m] -> W ~ 13.8m, Z in [-5.6..+5.6m], Y = 0..8.8m)
    # 4 heavy rail bogie trucks seated flush at Y = 0.0..1.0m
    for bx in (-6.20, 6.20):
        for bz in (-4.80, 4.80):
            gc.bm_add_box_uv_g(bm, (bx, 0.50, bz), (1.35, 1.00, 1.90), 1, UV_IND_TIRE, skip_bottom=True)
    # 4 inclined white steel portal legs rising to slewing ring deck at Y = 8.8m (4 x 6 = 24 tris!)
    for sx in (-1.0, 1.0):
        for sz in (-1.0, 1.0):
            add_lite_strut(bm, (sx * 6.20, 0.90, sz * 4.80), (sx * 2.15, 8.80, sz * 2.15), 0.72, 0, UV_P3_ALU_WHITE)
    # Horizontal portal tie beams at Y = 5.4m & slewing deck slab at Y = 8.9m
    add_lite_strut(bm, (-4.1, 5.4, 3.4), (4.1, 5.4, 3.4), 0.42, 0, UV_P3_ALU_WHITE)
    add_lite_strut(bm, (-4.1, 5.4, -3.4), (4.1, 5.4, -3.4), 0.42, 0, UV_P3_ALU_WHITE)
    gc.bm_add_box_uv_g(bm, (0.0, 9.10, 0.0), (5.00, 0.75, 5.00), 0, UV_P3_ALU_WHITE)

    # 2. Rotating Pedestal Tower, Machinery House, Operator Cab & Rear Counter-Boom (Y = 9.45..17.6m)
    gc.bm_add_box_uv_g(bm, (0.0, 12.60, -0.60), (3.40, 6.20, 5.20), 0, UV_P3_ALU_WHITE, skip_bottom=True)
    # Elevated glass operator cab protruding forward on +Z!
    gc.bm_add_box_uv_g(bm, (0.0, 13.80, 2.75), (2.25, 2.35, 2.20), 1, UV_IND_GLASS_TOP)
    # Rear counter-boom & heavy dark ballast counterweight block (Z = -6.8m -> total D = 18.0m!)
    add_lite_strut(bm, (0.0, 15.6, -2.5), (0.0, 14.5, -6.5), 0.65, 0, UV_P3_ALU_WHITE)
    gc.bm_add_box_uv_g(bm, (0.0, 13.60, -6.30), (3.10, 2.40, 1.90), 1, UV_IND_TIRE)

    # Apex A-Frame Mast rising above machinery house (Y = 15.6..21.4m)
    for sx in (-1.35, 1.35):
        add_lite_strut(bm, (sx, 15.6, 0.4), (0.0, 21.4, -0.6), 0.34, 0, UV_P3_ALU_WHITE)
        add_lite_strut(bm, (sx, 15.6, -2.8), (0.0, 21.4, -0.6), 0.30, 0, UV_P3_ALU_WHITE)

    # 3. Soaring Angled White 3-Chord Lattice Luffing Jib Boom rising to Y = 34.0m, Z = +10.8m!
    # Base pivot at (0, 14.6, 1.4) -> Boom tip at (0, 34.0, 10.6) (total D: -7.25..+10.75 = 18.0m, H = 34.0m!)
    p0 = Vector((0.0, 14.6, 1.4))
    p1 = Vector((0.0, 34.0, 10.6))
    c_offs = [Vector((-1.05, 0.0, 0.0)), Vector((1.05, 0.0, 0.0)), Vector((0.0, 1.25, -0.60))]
    for co in c_offs:
        a = p0 + co
        b = p1 + co * 0.42
        add_lite_strut(bm, (a.x, a.y, a.z), (b.x, b.y, b.z), 0.32, 0, UV_P3_ALU_WHITE)
    # 5 crisp diagonal lattice lacing bays along soaring white boom (15 struts = 90 tris!)
    for bi in range(5):
        t0, t1 = bi / 5.0, (bi + 1) / 5.0
        for ci in range(3):
            cn = (ci + 1) % 3
            pa = p0.lerp(p1, t0) + c_offs[ci] * (1.0 - 0.58 * t0)
            pb = p0.lerp(p1, t1) + c_offs[cn] * (1.0 - 0.58 * t1)
            add_lite_strut(bm, (pa.x, pa.y, pa.z), (pb.x, pb.y, pb.z), 0.16, 0, UV_P3_ALU_WHITE)

    # Luffing tension cables from A-frame apex to boom tip + hanging vertical hoist cable & hook!
    add_lite_strut(bm, (0.0, 21.3, -0.6), (0.0, 33.8, 10.4), 0.12, 2, UV_MAT_ZINC_CORR)
    add_lite_strut(bm, (0.0, 33.9, 10.6), (0.0, 19.5, 10.6), 0.11, 2, UV_MAT_ZINC_CORR)
    gc.bm_add_box_uv_g(bm, (0.0, 19.2, 10.6), (1.10, 0.90, 0.70), 0, UV_P3_ALU_AMBER)

    return gc.export_world_glb(
        "Hero_PortJibCrane_Pair", bm, [m_port, m_ind, m_roof],
        os.path.join(LANDMARKS_DIR, "hero_port_jib_crane_pair.glb"),
        orm_mat_map=ORM_MAP,
    )


def build_07_hero_port_warehouse_dock():
    """7. hero_port_warehouse_dock.glb (~42m W x 12.0m H x 24m D; Riverfront Logistics Freight Warehouse!).
    Silver-grey corrugated roof, 6 rolling truck dock bays, dock canopy & Row 1A 'CANG HANG HOA BEN SONG'!
    """
    gc.clear_scene_safely()
    m_port = make_mat_port(0.0)         # 0 (white/grey corrugated hull & rolling shutters)
    m_sign = make_mat_signs_km03(True)  # 1 (Row 1A CANG HANG HOA BEN SONG + yellow-black bumpers)
    m_roof = make_mat_materials_roof()  # 2 (concrete dock apron & silver zinc roof)
    bm = bmesh.new()

    # 1. Raised Reinforced Concrete Loading Platform (W = 42.0m, D = 23.8m, Y = 0.0..1.15m)
    gc.bm_add_box_uv_g(bm, (0.0, 0.58, 0.0), (42.0, 1.16, 23.8), 2, UV_MAT_CONCRETE, skip_bottom=True)

    # 2. Main Logistics Freight Warehouse Body (W = 41.4m, D = 20.6m, Z in [-11.8..+8.8m], Y = 1.15..8.55m)
    gc.bm_add_box_uv_g(
        bm, (0.0, 4.85, -1.50), (41.4, 7.40, 20.6), 0,
        uv_front=UV_P3_WH_WHITE, uv_back=UV_P3_WH_GREY,
        uv_left=UV_P3_WH_GREY, uv_right=UV_P3_WH_GREY,
        uv_top=UV_P3_WH_GREY, skip_bottom=True,
    )
    # Deep steel-blue architectural corner pilasters & fascia band
    for px in (-20.6, -6.9, 6.9, 20.6):
        gc.bm_add_box_uv_g(bm, (px, 4.85, 8.85), (0.72, 7.40, 0.34), 0, UV_P3_CONT_NAVY, skip_bottom=True)
    gc.bm_add_box_uv_g(bm, (0.0, 8.42, -1.50), (41.8, 0.54, 21.0), 0, UV_P3_CONT_NAVY)

    # 3. Pitched Silver-Grey Corrugated Gable Roof + Ridge Ventilation Monitor (Y = 8.65..12.00m!)
    add_pitched_gable_roof(
        bm, 0.0, -1.50, 41.6, 20.8, 8.65, 2.55, 0.42, 0.48,
        2, UV_MAT_ZINC_CORR, 0, UV_P3_WH_WHITE, ridge_along="X", thick=0.16
    )
    gc.bm_add_box_uv_g(bm, (0.0, 11.55, -1.50), (30.0, 0.90, 2.80), 0, UV_P3_PORT_GRATE, skip_bottom=True)

    # 4. 6 Recessed Rolling Truck Dock Bays + Yellow-Black Dock Bumpers along +Z Front Facade!
    dock_xs = (-16.5, -9.9, -3.3, 3.3, 9.9, 16.5)
    for dx in dock_xs:
        add_recessed_bay(bm, dx, 1.16, 4.75, 8.82, 4.00, 0.36, 0, UV_P3_CONT_NAVY, 0, UV_P3_WH_SHUTTER, eyebrow=False)
        gc.bm_add_box_uv_g(bm, (dx, 0.96, 11.88), (4.40, 0.36, 0.16), 1, UV_S3_YB_CURB)

    # 5. Full-Width Cantilevered Steel Truck Loading Dock Canopy (Z in [+8.8..+11.9m], Y = 5.10..5.65m!)
    add_solid_sloped_slab_z(bm, -20.8, 20.8, 5.15, 11.95, 5.65, 8.75, 0.16, 2, UV_MAT_ZINC_CORR, 0, UV_P3_CONT_NAVY)
    for sx in (-19.8, -13.2, -6.6, 0.0, 6.6, 13.2, 19.8):
        add_lite_strut(bm, (sx, 7.60, 8.85), (sx, 5.32, 11.55), 0.12, 0, UV_P3_CONT_NAVY)

    # 6. Bold Row 1A "CANG HANG HOA BEN SONG" Facade Signboard centered proudly above dock canopy!
    add_sign_panel(bm, 0.0, 7.15, 9.04, 15.60, 2.45, 0.18, 1, UV_S3_BEN_SONG, UV_S3_SW_NAVY, "Z", False)

    return gc.export_world_glb(
        "Hero_PortWarehouse_Dock", bm, [m_port, m_sign, m_roof],
        os.path.join(LANDMARKS_DIR, "hero_port_warehouse_dock.glb"),
        orm_mat_map=ORM_MAP,
    )


def build_08_hero_river_barge_cargo():
    """8. hero_river_barge_cargo.glb (~38m L along X x 8.5m H x 11.5m W; Dong Nai Cargo Barge, STRICTLY <= 420 tris!).
    Steel cargo barge hull stacked with unbranded multicolored 40ft containers & rear wheelhouse cabin!
    """
    gc.clear_scene_safely()
    m_port = make_mat_port(0.0)         # 0 (marine barge hull steel, containers, white cabin)
    m_ind = make_mat_industrial(0.0)    # 1 (wheelhouse glass & rubber fenders)
    bm = bmesh.new()

    # 1. Tapered Marine Steel Cargo Barge Hull along X (L = 38.0m -> X in [-19.0..+19.0], W = 11.5m -> Z in [-5.75..+5.75])
    # Main mid-body hull (X in [-17.5..+14.0m], Y = 0.0..2.45m)
    gc.bm_add_box_uv_g(
        bm, (-1.75, 1.22, 0.0), (31.50, 2.44, 11.40), 0,
        uv_front=UV_P3_BARGE_STEEL, uv_back=UV_P3_BARGE_STEEL,
        uv_left=UV_P3_BARGE_STEEL, uv_right=UV_P3_BARGE_STEEL,
        uv_top=UV_P3_BARGE_STEEL, skip_bottom=True,
    )
    # Tapered raked steel bow prism at +X (X in [+14.0..+19.0m], Y = 0.0..2.75m -> 12 tris!)
    bow_pts = [(14.0, 5.70), (19.0, 3.20), (19.0, -3.20), (14.0, -5.70)]
    gc.bm_add_prism_g(bm, bow_pts, 0.0, 2.72, uv_side=UV_P3_BARGE_STEEL, uv_cap=UV_P3_BARGE_STEEL, mat_idx=0)
    # Tapered stern transom at -X (X in [-19.0..-17.5m], Y = 0.0..2.55m)
    stern_pts = [(-17.5, -5.70), (-19.0, -4.40), (-19.0, 4.40), (-17.5, 5.70)]
    gc.bm_add_prism_g(bm, stern_pts, 0.0, 2.55, uv_side=UV_P3_BARGE_STEEL, uv_cap=UV_P3_BARGE_STEEL, mat_idx=0)
    # Cargo coaming side bulwarks along hold edges (Z = +-5.45m, Y = 2.44..3.25m)
    for sz in (-5.45, 5.45):
        gc.bm_add_box_uv_g(bm, (1.2, 2.85, sz), (25.4, 0.82, 0.45), 0, UV_P3_CONT_RUST, skip_bottom=True)

    # 2. Rear 2-Tier White/Teal Wheelhouse & Crew Cabin (X in [-17.6..-12.6m], Y = 2.45..8.50m)
    gc.bm_add_box_uv_g(bm, (-15.10, 3.85, 0.0), (4.80, 2.80, 7.60), 0, UV_P3_ALU_WHITE, skip_bottom=True)
    gc.bm_add_box_uv_g(bm, (-14.80, 6.30, 0.0), (3.40, 2.15, 5.80), 0, UV_P3_ALU_WHITE, skip_bottom=True)
    # Panoramic bridge windows + ocean-teal sun visor roof + twin exhaust stacks up to Y = 8.50m!
    gc.bm_add_box_uv_g(bm, (-13.06, 6.55, 0.0), (0.10, 1.05, 5.10), 1, UV_IND_GLASS_TOP)
    gc.bm_add_box_uv_g(bm, (-14.70, 7.48, 0.0), (4.00, 0.24, 6.30), 0, UV_P3_ALU_TEAL)
    for ez in (-1.6, 1.6):
        gc.bm_add_box_uv_g(bm, (-16.20, 7.80, ez), (0.65, 1.40, 0.65), 0, UV_P3_ALU_AMBER, skip_bottom=True)

    # 3. Unbranded Multicolored 40ft Shipping Containers Stacked 2-High in Hold (2 bays x 3 wide x 2 high = 12 containers = 120 tris!)
    colors = [UV_P3_CONT_NAVY, UV_P3_CONT_RUST, UV_P3_CONT_GREEN, UV_P3_CONT_OCHRE]
    idx = 0
    for bx in (-5.20, 7.35):
        for bz in (-2.75, 0.0, 2.75):
            # Bottom tier (Y = 2.44..5.00m)
            add_container_40ft(bm, bx, 2.44, bz, 0.0, 0, colors[idx % 4], length=12.10, width=2.44, height=2.56, skip_bottom=True)
            idx += 1
            # Upper tier (Y = 5.00..7.56m) — omit 2 rear outer boxes for authentic staggered cargo load!
            if not (bx < 0 and abs(bz) > 2.0):
                add_container_40ft(bm, bx, 5.00, bz, 0.0, 0, colors[(idx + 1) % 4], length=12.10, width=2.44, height=2.56, skip_bottom=True)
                idx += 1

    return gc.export_world_glb(
        "Hero_RiverBarge_Cargo", bm, [m_port, m_ind],
        os.path.join(LANDMARKS_DIR, "hero_river_barge_cargo.glb"),
        orm_mat_map=ORM_MAP,
    )


# ===========================================================================
# B. 12 NEW BUILDINGS / CONTAINER STACKS / YARDS / BELT-3 (assets/world_vn/buildings/)
# ===========================================================================

def build_09_kit_vn_container_stack_4h_a():
    """9. kit_vn_container_stack_4h_a.glb (~15m W x 10.6m H x 9.0m D; 4-High Multicolored Containers, STRICTLY <= 280 tris!)."""
    gc.clear_scene_safely()
    m_port = make_mat_port(0.0)         # 0
    m_roof = make_mat_materials_roof()  # 1
    bm = bmesh.new()

    # Concrete dunnage yard pad flush at Y = 0.0..0.14m (15.0m W x 9.0m D)
    gc.bm_add_box_uv_g(bm, (0.0, 0.07, 0.0), (15.0, 0.14, 9.0), 1, UV_MAT_CONCRETE, skip_bottom=True)

    # 3 Parallel Rows of 40ft Shipping Containers (each 12.2m L x 2.44m W x 2.60m H) staggered along X for organic silhouette!
    rows = [
        # (cx, cz, [tier 0..3 UV colors])
        (-1.20, -2.95, [UV_P3_CONT_NAVY, UV_P3_CONT_RUST, UV_P3_CONT_GREEN, UV_P3_CONT_OCHRE]),
        (0.95,  0.00,  [UV_P3_CONT_OCHRE, UV_P3_CONT_NAVY, UV_P3_CONT_RUST, UV_P3_CONT_GREEN]),
        (-0.85, 2.95,  [UV_P3_CONT_GREEN, UV_P3_CONT_OCHRE, UV_P3_CONT_NAVY, UV_P3_CONT_RUST]),
    ]
    for rx, rz, cols in rows:
        for ti, uv_c in enumerate(cols):
            add_container_40ft(
                bm, rx + (0.18 if ti % 2 else -0.10), 0.14 + ti * 2.60, rz, 0.0,
                0, uv_c, length=12.20, width=2.44, height=2.60, skip_bottom=True
            )

    return gc.export_world_glb(
        "Kit_VN_ContainerStack_4H_A", bm, [m_port, m_roof],
        os.path.join(BUILDINGS_DIR, "kit_vn_container_stack_4h_a.glb"),
        orm_mat_map=ORM_MAP,
    )


def build_10_kit_vn_container_stack_4h_b():
    """10. kit_vn_container_stack_4h_b.glb (~15m W x 10.6m H x 9.0m D; Staggered 3H+4H Containers + Access Stair, <= 280 tris!)."""
    gc.clear_scene_safely()
    m_port = make_mat_port(0.0)         # 0
    m_roof = make_mat_materials_roof()  # 1
    bm = bmesh.new()

    # Yard slab (15.0m W x 9.0m D)
    gc.bm_add_box_uv_g(bm, (0.0, 0.07, 0.0), (15.0, 0.14, 9.0), 1, UV_MAT_CONCRETE, skip_bottom=True)

    # Rear Row: 4-high (Y up to 10.54m); Middle Row: 3-high (7.94m); Front Row: 3-high + 20ft offset!
    rows = [
        (-1.10, -2.95, [UV_P3_CONT_RUST, UV_P3_CONT_GREEN, UV_P3_CONT_NAVY, UV_P3_CONT_OCHRE]),
        (-1.20,  0.00, [UV_P3_CONT_NAVY, UV_P3_CONT_OCHRE, UV_P3_CONT_RUST]),
        (-1.05,  2.95, [UV_P3_CONT_OCHRE, UV_P3_CONT_NAVY, UV_P3_CONT_GREEN]),
    ]
    for rx, rz, cols in rows:
        for ti, uv_c in enumerate(cols):
            add_container_40ft(
                bm, rx, 0.14 + ti * 2.60, rz, 0.0,
                0, uv_c, length=12.10, width=2.44, height=2.60, skip_bottom=True
            )

    # Galvanized Steel Port Reefer Inspection Access Stair & 2-Tier Catwalk on +X end (X = +5.2..+7.3m)!
    for sx in (5.35, 7.15):
        for sz in (-3.6, 0.0, 3.6):
            add_lite_strut(bm, (sx, 0.14, sz), (sx, 7.95, sz), 0.14, 1, UV_MAT_ZINC_CORR)
    # 2 catwalk grating platforms at Y = 2.74m & Y = 5.34m + inclined stair stringers!
    gc.bm_add_box_uv_g(bm, (6.25, 2.74, 0.0), (1.85, 0.12, 7.40), 0, UV_P3_PORT_GRATE)
    gc.bm_add_box_uv_g(bm, (6.25, 5.34, 0.0), (1.85, 0.12, 7.40), 0, UV_P3_PORT_GRATE)
    add_lite_strut(bm, (6.25, 0.14, 3.6), (6.25, 2.74, 0.2), 0.22, 1, UV_MAT_ZINC_CORR)
    add_lite_strut(bm, (6.25, 2.74, -0.2), (6.25, 5.34, -3.4), 0.22, 1, UV_MAT_ZINC_CORR)
    add_lite_strut(bm, (7.15, 3.74, -3.6), (7.15, 3.74, 3.6), 0.09, 1, UV_MAT_ZINC_CORR)
    add_lite_strut(bm, (7.15, 6.34, -3.6), (7.15, 6.34, 3.6), 0.09, 1, UV_MAT_ZINC_CORR)

    return gc.export_world_glb(
        "Kit_VN_ContainerStack_4H_B", bm, [m_port, m_roof],
        os.path.join(BUILDINGS_DIR, "kit_vn_container_stack_4h_b.glb"),
        orm_mat_map=ORM_MAP,
    )


def build_11_kit_vn_container_stack_3h_lshape():
    """11. kit_vn_container_stack_3h_lshape.glb (~18m W x 8.2m H x 14m D; L-Shaped Depot Stack + 20ft Yard Office)."""
    gc.clear_scene_safely()
    m_port = make_mat_port(0.0)         # 0
    m_ind = make_mat_industrial(0.0)    # 1 (office windows & AC unit)
    m_roof = make_mat_materials_roof()  # 2
    bm = bmesh.new()

    # Yard concrete pad (18.0m W x 14.0m D)
    gc.bm_add_box_uv_g(bm, (0.0, 0.07, 0.0), (18.0, 0.14, 14.0), 2, UV_MAT_CONCRETE, skip_bottom=True)

    # Rear Leg of L-Shape (along X, Z = -4.8m, 3-high -> Y = 7.94m!)
    for ti, uv_c in enumerate((UV_P3_CONT_NAVY, UV_P3_CONT_RUST, UV_P3_CONT_OCHRE)):
        add_container_40ft(bm, -1.80, 0.14 + ti * 2.60, -4.85, 0.0, 0, uv_c, length=12.20, width=2.44, height=2.60, skip_bottom=True)
    # Side Leg of L-Shape (rotated 90 deg along Z, X = -7.2m, 2-high + 1 top box -> Y = 7.94m!)
    for ti, uv_c in enumerate((UV_P3_CONT_GREEN, UV_P3_CONT_NAVY)):
        add_container_40ft(bm, -7.20, 0.14 + ti * 2.60, 1.45, 90.0, 0, uv_c, length=10.20, width=2.44, height=2.60, skip_bottom=True)
    add_container_40ft(bm, -7.20, 5.34, 2.20, 90.0, 0, UV_P3_CONT_RUST, length=6.05, width=2.44, height=2.60, skip_bottom=True)

    # Converted 20ft Yard Dispatch Office Container in Front-Right Courtyard (X = +4.4m, Z = +3.2m)!
    ox, oz = 4.40, 3.20
    # Concrete footing blocks
    for bx in (-2.4, 2.4):
        gc.bm_add_box_uv_g(bm, (ox + bx, 0.24, oz), (0.60, 0.22, 2.50), 2, UV_MAT_CONCRETE, skip_bottom=True)
    # White painted 20ft container office shell (6.05m W x 2.60m H x 2.44m D)
    gc.bm_add_box_uv_g(bm, (ox, 1.65, oz), (6.05, 2.60, 2.44), 0, UV_P3_ALU_WHITE, skip_bottom=True)
    # Recessed glass entry door + dispatch window facing +Z!
    add_recessed_bay(bm, ox - 1.55, 0.42, 2.42, oz + 1.22, 1.05, 0.20, 0, UV_P3_ALU_TEAL, 1, UV_IND_GLASS_BOT, eyebrow=False)
    add_recessed_bay(bm, ox + 1.05, 1.25, 2.35, oz + 1.22, 2.15, 0.20, 0, UV_P3_ALU_TEAL, 1, UV_IND_GLASS_TOP, eyebrow=True)
    # Sloped corrugated sunshade canopy over office container & outdoor AC condenser unit
    add_solid_sloped_slab_z(bm, ox - 3.35, ox + 3.35, 3.15, oz + 2.45, 3.65, oz - 1.55, 0.12, 2, UV_MAT_BLUE_CORR, 0, UV_P3_ALU_WHITE)
    for px in (ox - 3.10, ox + 3.10):
        gc.bm_add_cyl_uv_g(bm, (px, 1.62, oz + 2.25), 0.06, 0.06, 2.95, axis_g="Y", segs=6, mat_idx=2, uv_box=UV_MAT_ZINC_CORR)
    gc.bm_add_box_uv_g(bm, (ox + 3.20, 2.05, oz), (0.32, 0.56, 0.80), 0, UV_P3_ALU_WHITE)

    return gc.export_world_glb(
        "Kit_VN_ContainerStack_3H_LShape", bm, [m_port, m_ind, m_roof],
        os.path.join(BUILDINGS_DIR, "kit_vn_container_stack_3h_lshape.glb"),
        orm_mat_map=ORM_MAP,
    )


def build_12_kit_vn_machinery_yard_accordion():
    """12. kit_vn_machinery_yard_accordion.glb (~24m W x 6.8m H x 15.5m D; White Accordion Fence + 3 Excavators + Sign!).
    Matches step_305_shot_2_stop17_2_v90.png!
    """
    gc.clear_scene_safely()
    m_tv = make_mat_tanvan(0.0)         # 0 (white folding accordion fence)
    m_ind = make_mat_industrial(0.0)    # 1 (orange & teal excavators)
    m_sign = make_mat_signs_km03(False) # 2 (Row 3A CO GIOI THANH DAT)
    m_roof = make_mat_materials_roof()  # 3 (concrete pad & corrugated shack)
    bm = bmesh.new()

    # Yard ground pad (24.0m W x 15.5m D)
    gc.bm_add_box_uv_g(bm, (0.0, 0.06, 0.0), (24.0, 0.12, 15.5), 3, UV_MAT_CONCRETE, skip_bottom=True)

    # Iconic Crisp White Folding Accordion Steel Picket Front Fence (Z = +7.55m, H = 1.95m!)
    # Left long section (15.0m) + Right section (4.2m) flanking open equipment driveway
    gc.bm_add_box_uv_g(bm, (-4.20, 1.08, 7.55), (15.0, 1.92, 0.16), 0, UV_TV_ACCORDION, skip_bottom=True)
    gc.bm_add_box_uv_g(bm, (9.60, 1.08, 7.55), (4.40, 1.92, 0.16), 0, UV_TV_ACCORDION, skip_bottom=True)
    # Stainless steel top/bottom sliding track rails & gate posts
    for gx in (-11.75, 3.35, 7.35, 11.82):
        gc.bm_add_box_uv_g(bm, (gx, 1.15, 7.55), (0.28, 2.08, 0.28), 3, UV_MAT_ZINC_CORR, skip_bottom=True)

    # Compact Corrugated Machinery Dispatch Shack at Rear-Left (X = -8.4m, Z = -4.6m)
    gc.bm_add_box_uv_g(bm, (-8.40, 1.65, -4.60), (5.80, 3.06, 4.40), 0, UV_TV_BLUE_TIN, skip_bottom=True)
    add_solid_sloped_slab_z(bm, -11.6, -5.2, 3.18, -1.65, 3.78, -7.15, 0.12, 3, UV_MAT_ZINC_CORR, 0, UV_TV_BLUE_TIN)

    # Prominent Row 3A "CO GIOI THANH DAT" Signboard mounted on Twin Steel Posts!
    for px in (-10.8, -4.2):
        gc.bm_add_cyl_uv_g(bm, (px, 2.95, 6.95), 0.09, 0.08, 5.70, axis_g="Y", segs=6, mat_idx=3, uv_box=UV_MAT_ZINC_CORR)
    add_sign_panel(bm, -7.50, 4.85, 7.08, 7.60, 1.85, 0.14, 2, UV_S3_THANH_DAT, UV_S3_SW_WHITE, "Z", False)

    # 3 Detailed 3D Orange & Teal Crawler Excavators behind white accordion fence (booms up to Y = 6.75m!)
    add_excavator_compact(bm, -6.20, 0.12, 2.00, 18.0, 1.00, 1, UV_IND_ORANGE, 3, boom_pitch=1.32)
    add_excavator_compact(bm, 0.60, 0.12, -0.35, -8.0, 1.08, 1, UV_IND_TEAL, 3, boom_pitch=1.28)
    add_excavator_compact(bm, 7.40, 0.12, -1.40, -24.0, 0.96, 1, UV_IND_ORANGE, 3, boom_pitch=1.20)

    return gc.export_world_glb(
        "Kit_VN_MachineryYard_Accordion", bm, [m_tv, m_ind, m_sign, m_roof],
        os.path.join(BUILDINGS_DIR, "kit_vn_machinery_yard_accordion.glb"),
        orm_mat_map=ORM_MAP,
    )


def build_13_kit_vn_aggregate_yard_fence():
    """13. kit_vn_aggregate_yard_fence.glb (~22m W x 6.5m H x 15m D; Stop 20 Sand/Brick Materials Yard!).
    Concrete-pillar dark iron-bar front fence, warm reddish-ochre aggregate heaps, corrugated shed & Row 3B sign!
    """
    gc.clear_scene_safely()
    m_tv = make_mat_tanvan(0.0)         # 0 (iron fence & warm reddish-ochre aggregate heaps)
    m_port = make_mat_port(0.0)         # 1 (terracotta brick stacks)
    m_sign = make_mat_signs_km03(False) # 2 (Row 3B VAT LIEU XAY DUNG AN THINH)
    m_roof = make_mat_materials_roof()  # 3 (concrete bunkers, piers & corrugated shed)
    bm = bmesh.new()

    # Yard ground pad (22.0m W x 15.0m D)
    gc.bm_add_box_uv_g(bm, (0.0, 0.06, 0.0), (22.0, 0.12, 15.0), 3, UV_MAT_CONCRETE, skip_bottom=True)

    # 1. Iconic Stop 20 Concrete-Pillar Dark Iron-Bar Front Perimeter Fence (Z = +7.32m, H = 2.25m!)
    gc.bm_add_box_uv_g(bm, (-5.20, 1.18, 7.32), (11.2, 2.12, 0.16), 0, UV_TV_IRON_FENCE, skip_bottom=True)
    gc.bm_add_box_uv_g(bm, (8.10, 1.18, 7.32), (5.40, 2.12, 0.16), 0, UV_TV_IRON_FENCE, skip_bottom=True)
    for px in (-10.8, -5.2, 0.45, 5.35, 10.8):
        gc.bm_add_box_uv_g(bm, (px, 1.24, 7.32), (0.42, 2.24, 0.42), 3, UV_MAT_CONCRETE, skip_bottom=True)
        gc.bm_add_box_uv_g(bm, (px, 2.42, 7.32), (0.50, 0.14, 0.50), 3, UV_MAT_CONCRETE)

    # 2. Rear Corrugated Materials Storage Shed (X in [-10.4..+3.8m], Z in [-7.2..-1.6m], H = 6.45m!)
    gc.bm_add_box_uv_g(bm, (-3.30, 2.65, -7.05), (14.2, 5.05, 0.30), 3, UV_MAT_CONCRETE, skip_bottom=True)
    for cx in (-10.2, -3.3, 3.6):
        gc.bm_add_box_uv_g(bm, (cx, 2.65, -1.75), (0.30, 5.05, 0.30), 3, UV_MAT_ZINC_CORR, skip_bottom=True)
    add_solid_sloped_slab_z(bm, -10.6, 4.0, 5.15, -1.30, 6.45, -7.40, 0.14, 3, UV_MAT_ZINC_CORR, 3, UV_MAT_CONCRETE)
    # Row 3B "VAT LIEU XAY DUNG AN THINH" Signboard mounted proudly across front of shed!
    add_sign_panel(bm, -3.30, 5.45, -1.25, 12.60, 1.85, 0.16, 2, UV_S3_AN_THINH, UV_S3_SW_WHITE, "Z", False)

    # 3. Sculpted Organic Multi-Faceted Warm Reddish-Ochre Sand & Crushed-Stone Aggregate Heaps!
    def add_aggregate_mound(cx, cz, rx, rz, h):
        # 8-sided sculpted cone-frustum mound with natural uneven ridge top
        gc.bm_add_cyl_uv_g(bm, (cx, 0.12 + h * 0.5, cz), max(rx, rz), min(rx, rz) * 0.24, h, axis_g="Y", segs=8, mat_idx=0, uv_box=UV_TV_AGGREGATE)

    # Concrete retaining bunker walls framing 2 large aggregate mounds on right-front & center-left
    gc.bm_add_box_uv_g(bm, (7.40, 0.85, -6.80), (6.40, 1.50, 0.32), 3, UV_MAT_CONCRETE, skip_bottom=True)
    gc.bm_add_box_uv_g(bm, (10.50, 0.85, -2.60), (0.32, 1.50, 8.40), 3, UV_MAT_CONCRETE, skip_bottom=True)
    add_aggregate_mound(7.35, -3.20, 3.10, 2.95, 3.15)
    add_aggregate_mound(-6.20, 2.80, 2.85, 2.55, 2.45)

    # Neat Stacked Terracotta Brick Pallets & Concrete Pipe Rings in yard
    for bx in (-1.2, 0.6):
        gc.bm_add_box_uv_g(bm, (bx, 0.86, 2.95), (1.35, 1.48, 1.35), 1, UV_P3_VILLA_TILE, skip_bottom=True)
    for pz in (1.2, 3.4):
        gc.bm_add_cyl_uv_g(bm, (8.40, 0.62, pz), 0.62, 0.62, 1.00, axis_g="Y", segs=8, mat_idx=3, uv_box=UV_MAT_CONCRETE)

    return gc.export_world_glb(
        "Kit_VN_AggregateYard_Fence", bm, [m_tv, m_port, m_sign, m_roof],
        os.path.join(BUILDINGS_DIR, "kit_vn_aggregate_yard_fence.glb"),
        orm_mat_map=ORM_MAP,
    )


def build_14_kit_vn_tire_rim_shop_tanvan():
    """14. kit_vn_tire_rim_shop_tanvan.glb (~14m W x 5.4m H x 11.5m D; Stop 25 Truck Tire/Rim Shop!).
    Corrugated tin roof, canvas tarp awning, tall stacks of 3D black truck tires & steel wheel rims,
    green umbrella & Row 2A 'MAM VO XE TAI HOA BINH' sign matching step_359!
    """
    gc.clear_scene_safely()
    m_tv = make_mat_tanvan(0.0)         # 0 (canvas tarp awning, tire-rack bay backdrop, tin)
    m_ind = make_mat_industrial(0.0)    # 1 (3D black rubber tires & green umbrella canopy)
    m_sign = make_mat_signs_km03(False) # 2 (Row 2A MAM VO XE TAI HOA BINH)
    m_roof = make_mat_materials_roof()  # 3 (concrete apron, corrugated tin & steel rims)
    bm = bmesh.new()

    # 1. Sidewalk Concrete Apron (14.0m W x 11.5m D)
    gc.bm_add_box_uv_g(bm, (0.0, 0.07, 0.0), (14.0, 0.14, 11.5), 3, UV_MAT_CONCRETE, skip_bottom=True)

    # 2. Roadside Workshop Body (W = 13.4m, D = 6.8m, Z in [-5.5..+1.3m], eave Y = 4.0m, ridge Y = 5.40m)
    gc.bm_add_box_uv_g(
        bm, (0.0, 2.08, -2.10), (13.4, 3.88, 6.80), 0,
        uv_front=UV_TV_TIRES_RIMS, uv_back=UV_TV_TH_CREAM,
        uv_left=UV_TV_TH_CREAM, uv_right=UV_TV_TH_CREAM,
        uv_top=UV_TV_TH_CREAM, skip_bottom=True,
    )
    add_solid_sloped_slab_z(bm, -6.90, 6.90, 4.05, 1.65, 5.40, -5.75, 0.14, 3, UV_MAT_ZINC_CORR, 0, UV_TV_TH_CREAM)

    # 3. Weathered Canvas Tarp Front Awning extending over Tire Display Apron (Z in [+1.3..+4.9m])!
    add_solid_sloped_slab_z(bm, -6.85, 6.85, 2.75, 4.95, 3.88, 1.25, 0.09, 0, UV_TV_TARP_AWN, 3, UV_MAT_ZINC_CORR)
    for px in (-6.50, -2.15, 2.15, 6.50):
        gc.bm_add_cyl_uv_g(bm, (px, 1.44, 4.75), 0.06, 0.055, 2.62, axis_g="Y", segs=6, mat_idx=3, uv_box=UV_MAT_ZINC_CORR)

    # Crisp Row 2A "MAM VO XE TAI HOA BINH" Fascia Signboard mounted cleanly above tarp awning!
    add_sign_panel(bm, 0.0, 3.92, 5.05, 11.80, 1.38, 0.14, 2, UV_S3_HOA_BINH, UV_S3_SW_BLUE, "Z", False)

    # 4. Tall Stacks of 3D Black Truck Tires + Steel Wheel Rim Display Rack + Green Patio Umbrella!
    tire_stacks = [(-5.40, 2.85, 5), (-4.05, 2.95, 4), (-2.75, 3.10, 5), (-1.45, 2.65, 3), (4.60, 2.95, 4)]
    for tx, tz, cnt in tire_stacks:
        for ti in range(cnt):
            gc.bm_add_cyl_uv_g(bm, (tx, 0.30 + ti * 0.31, tz), 0.52, 0.52, 0.29, axis_g="Y", segs=8, mat_idx=1, uv_box=UV_IND_TIRE)
    # 3D Bright Steel Truck Wheel Rim Display Rack on right bay (X = +1.4..+3.6m, Z = +2.6m)
    gc.bm_add_box_uv_g(bm, (2.50, 1.05, 2.45), (2.40, 1.85, 0.55), 3, UV_MAT_ZINC_CORR, skip_bottom=True)
    for rx in (1.75, 2.50, 3.25):
        for ry in (0.65, 1.48):
            gc.bm_add_cyl_uv_g(bm, (rx, ry, 2.82), 0.34, 0.34, 0.24, axis_g="Z", segs=8, mat_idx=3, uv_box=UV_MAT_ZINC_CORR)
    # Iconic Green Vietnamese Patio Umbrella on front apron (X = +0.15m, Z = +4.45m, matches step_359!)
    gc.bm_add_cyl_uv_g(bm, (0.15, 1.24, 4.45), 0.04, 0.04, 2.24, axis_g="Y", segs=6, mat_idx=3, uv_box=UV_MAT_ZINC_CORR)
    gc.bm_add_cyl_uv_g(bm, (0.15, 2.44, 4.45), 1.32, 0.06, 0.44, axis_g="Y", segs=8, mat_idx=1, uv_box=UV_IND_EMERALD)

    return gc.export_world_glb(
        "Kit_VN_TireRimShop_TanVan", bm, [m_tv, m_ind, m_sign, m_roof],
        os.path.join(BUILDINGS_DIR, "kit_vn_tire_rim_shop_tanvan.glb"),
        orm_mat_map=ORM_MAP,
    )


def build_15_kit_vn_eatery_com_binh_dan():
    """15. kit_vn_eatery_com_binh_dan.glb (~12m W x 5.2m H x 11m D; Stop 25 Roadside Eatery!).
    Shaded porch awning, food display cabinet, red/blue plastic tables/stools, blue water drum & Row 2B sign!
    """
    gc.clear_scene_safely()
    m_tv = make_mat_tanvan(0.0)         # 0 (eatery tiled backdrop & tarp awning)
    m_ind = make_mat_industrial(0.0)    # 1 (glass cabinet & blue drum)
    m_sign = make_mat_signs_km03(True)  # 2 (Row 2B COM BINH DAN DONG QUE + red/blue stools)
    m_roof = make_mat_materials_roof()  # 3 (concrete sidewalk & zinc roof)
    bm = bmesh.new()

    # 1. Sidewalk Concrete Slab (12.0m W x 11.0m D)
    gc.bm_add_box_uv_g(bm, (0.0, 0.07, 0.0), (12.0, 0.14, 11.0), 3, UV_MAT_CONCRETE, skip_bottom=True)

    # 2. Eatery Shop Core (W = 11.4m, D = 6.8m, Z in [-5.3..+1.5m], eave Y = 3.85m, gable Y = 5.20m)
    gc.bm_add_box_uv_g(
        bm, (0.0, 2.00, -1.90), (11.4, 3.72, 6.80), 0,
        uv_front=UV_TV_EATERY_BOT, uv_back=UV_TV_TH_CREAM,
        uv_left=UV_TV_TH_CREAM, uv_right=UV_TV_TH_CREAM,
        uv_top=UV_TV_TH_CREAM, skip_bottom=True,
    )
    add_pitched_gable_roof(
        bm, 0.0, -1.90, 11.6, 7.0, 3.85, 1.32, 0.25, 0.30,
        3, UV_MAT_ZINC_CORR, 0, UV_TV_TH_CREAM, ridge_along="X", thick=0.12
    )

    # 3. Shaded Porch Awning (Z in [+1.5..+5.15m]) + Vibrant Red/Yellow Row 2B "COM BINH DAN DONG QUE" Sign!
    add_solid_sloped_slab_z(bm, -5.85, 5.85, 2.72, 5.18, 3.75, 1.45, 0.10, 0, UV_TV_TARP_AWN, 3, UV_MAT_ZINC_CORR)
    for px in (-5.50, 0.0, 5.50):
        gc.bm_add_cyl_uv_g(bm, (px, 1.42, 4.98), 0.06, 0.055, 2.58, axis_g="Y", segs=6, mat_idx=3, uv_box=UV_MAT_ZINC_CORR)
    add_sign_panel(bm, 0.0, 3.55, 5.28, 10.60, 1.32, 0.14, 2, UV_S3_DONG_QUE, UV_S3_SW_RED, "Z", False)

    # 4. 3D Glass Food Display Cabinet (`tu com`), 3 Sidewalk Tables + Red/Blue Plastic Stools & Blue Water Drum!
    # Glass food display cabinet on left front porch (X = -3.6m, Z = +2.8m)
    gc.bm_add_box_uv_g(bm, (-3.65, 0.56, 2.85), (1.75, 0.84, 0.72), 3, UV_MAT_ZINC_CORR, skip_bottom=True)
    gc.bm_add_box_uv_g(bm, (-3.65, 1.38, 2.85), (1.70, 0.80, 0.68), 1, UV_IND_GLASS_TOP)
    # Iconic Blue Plastic Water Drum (`thung nuoc xanh`) beside right post (X = +4.85m, Z = +3.2m)
    gc.bm_add_cyl_uv_g(bm, (4.85, 0.62, 3.20), 0.34, 0.34, 0.96, axis_g="Y", segs=8, mat_idx=1, uv_box=UV_IND_BLUE)
    # 3 Stainless Dining Tables + Red & Blue Plastic Stools
    for tx, tz in ((-0.85, 3.55), (1.65, 3.55), (3.65, 3.95)):
        gc.bm_add_box_uv_g(bm, (tx, 0.72, tz), (1.10, 0.06, 0.70), 3, UV_MAT_ZINC_CORR)
        gc.bm_add_box_uv_g(bm, (tx, 0.42, tz), (0.85, 0.56, 0.52), 3, UV_MAT_ZINC_CORR, skip_bottom=True)
        for sx, sz, col in ((-0.70, 0.0, UV_S3_SW_RED), (0.70, 0.0, UV_S3_SW_BLUE), (0.0, 0.58, UV_S3_SW_RED)):
            gc.bm_add_box_uv_g(bm, (tx + sx, 0.34, tz + sz), (0.34, 0.42, 0.34), 2, col, skip_bottom=True)

    return gc.export_world_glb(
        "Kit_VN_Eatery_ComBinhDan", bm, [m_tv, m_ind, m_sign, m_roof],
        os.path.join(BUILDINGS_DIR, "kit_vn_eatery_com_binh_dan.glb"),
        orm_mat_map=ORM_MAP,
    )


def build_16_kit_vn_blue_tin_garage_shop():
    """16. kit_vn_blue_tin_garage_shop.glb (~16m W x 6.2m H x 12.5m D; Stop 24 Sky-Blue Corrugated Garage!).
    Cantilevered front shade canopy, open work bay & Row 1B 'GARA CO KHI MINH TAM' sign!
    """
    gc.clear_scene_safely()
    m_tv = make_mat_tanvan(0.0)         # 0 (sky-blue corrugated tin cladding)
    m_ind = make_mat_industrial(0.0)    # 1 (tires, barrels & interior shadow)
    m_sign = make_mat_signs_km03(True)  # 2 (Row 1B GARA CO KHI MINH TAM)
    m_roof = make_mat_materials_roof()  # 3 (concrete apron & zinc trim)
    bm = bmesh.new()

    # Concrete garage floor pad (16.0m W x 12.5m D)
    gc.bm_add_box_uv_g(bm, (0.0, 0.08, 0.0), (16.0, 0.16, 12.5), 3, UV_MAT_CONCRETE, skip_bottom=True)

    # Main Sky-Blue Corrugated Workshop Shell (W = 15.6m, D = 8.4m, Z in [-6.1..+2.3m], eave Y = 4.65m, peak Y = 6.20m)
    # Rear wall & side walls forming open right work bay + enclosed left parts room!
    gc.bm_add_box_uv_g(bm, (0.0, 2.40, -5.95), (15.6, 4.50, 0.28), 0, UV_TV_BLUE_TIN, skip_bottom=True)
    for sx in (-7.66, 7.66):
        gc.bm_add_box_uv_g(bm, (sx, 2.40, -1.90), (0.28, 4.50, 8.20), 0, UV_TV_BLUE_TIN, skip_bottom=True)
    # Enclosed left parts/office bay (X in [-7.5..-2.2m])
    gc.bm_add_box_uv_g(bm, (-4.85, 2.20, -1.90), (5.30, 4.10, 7.90), 0, UV_TV_BLUE_TIN, skip_bottom=True)
    add_recessed_bay(bm, -4.85, 0.16, 3.05, 2.08, 3.20, 0.28, 0, UV_TV_BLUE_TIN, 0, UV_TV_SH_SHUTTER, eyebrow=False)
    # Open work-bay support columns on right half
    for cx in (-2.05, 2.80, 7.55):
        gc.bm_add_box_uv_g(bm, (cx, 2.40, 2.15), (0.26, 4.48, 0.26), 3, UV_MAT_ZINC_CORR, skip_bottom=True)

    # Pitched Sky-Blue Corrugated Tin Roof (Y = 4.65..6.20m!)
    add_pitched_gable_roof(
        bm, 0.0, -1.90, 15.8, 8.50, 4.65, 1.52, 0.28, 0.30,
        0, UV_TV_BLUE_TIN, 0, UV_TV_BLUE_TIN, ridge_along="X", thick=0.14
    )

    # Wide Cantilevered Front Shade Canopy extending over Concrete Apron (Z in [+2.2..+6.15m])!
    add_solid_sloped_slab_z(bm, -7.90, 7.90, 3.65, 6.18, 4.55, 2.15, 0.12, 0, UV_TV_BLUE_TIN, 3, UV_MAT_ZINC_CORR)
    for px in (-7.55, -2.05, 7.55):
        gc.bm_add_cyl_uv_g(bm, (px, 1.92, 5.88), 0.08, 0.075, 3.55, axis_g="Y", segs=6, mat_idx=3, uv_box=UV_MAT_ZINC_CORR)

    # Bold Row 1B "GARA CO KHI MINH TAM" Signboard mounted along cantilevered canopy fascia!
    add_sign_panel(bm, 0.0, 4.25, 6.26, 13.60, 1.62, 0.14, 2, UV_S3_MINH_TAM, UV_S3_SW_BLUE, "Z", False)

    # Workshop Props: Oil Drums, Workbench & Stacked Truck Tires inside work bay
    for dz in (-1.2, 0.2):
        gc.bm_add_cyl_uv_g(bm, (6.40, 0.62, dz), 0.32, 0.32, 0.92, axis_g="Y", segs=8, mat_idx=1, uv_box=UV_IND_BLUE)
    for ti in range(3):
        gc.bm_add_cyl_uv_g(bm, (6.25, 0.32 + ti * 0.30, 3.65), 0.50, 0.50, 0.28, axis_g="Y", segs=8, mat_idx=1, uv_box=UV_IND_TIRE)
    gc.bm_add_box_uv_g(bm, (2.20, 0.68, -4.85), (3.20, 1.05, 1.05), 2, UV_S3_SW_RED, skip_bottom=True)

    return gc.export_world_glb(
        "Kit_VN_BlueTinGarage_Shop", bm, [m_tv, m_ind, m_sign, m_roof],
        os.path.join(BUILDINGS_DIR, "kit_vn_blue_tin_garage_shop.glb"),
        orm_mat_map=ORM_MAP,
    )


def build_17_kit_vn_tanvan_townhouse_2f_balcony():
    """17. kit_vn_tanvan_townhouse_2f_balcony.glb (~9.5m W x 9.2m H x 12m D; 2F Cream Tan Van Townhouse!).
    Terracotta window awnings, louvered shutters, black wrought-iron balcony & shop shutter!
    """
    gc.clear_scene_safely()
    m_tv = make_mat_tanvan(0.14)        # 0 (warm cream facade, louvered shutters & shop shutter)
    m_port = make_mat_port(0.0)         # 1 (terracotta tile window awnings)
    m_ind = make_mat_industrial(0.0)    # 2 (black wrought-iron railing)
    m_roof = make_mat_materials_roof()  # 3 (concrete & Inox tank)
    bm = bmesh.new()

    # Main 2-Story Warm Cream Townhouse Core (W = 9.4m, D = 10.8m, Z in [-5.8..+5.0m], Y = 0..7.85m)
    gc.bm_add_box_uv_g(
        bm, (0.0, 3.92, -0.40), (9.40, 7.84, 10.8), 0,
        uv_front=UV_TV_TH_FULL, uv_back=UV_TV_TH_CREAM,
        uv_left=UV_TV_TH_CREAM, uv_right=UV_TV_TH_CREAM,
        uv_top=UV_TV_TH_CREAM, skip_bottom=True,
    )
    # Recessed Floor 1 shop rolling shutter + aluminum glass shop door
    add_recessed_bay(bm, -2.25, 0.02, 2.95, 5.02, 3.80, 0.34, 0, UV_TV_TH_CREAM, 0, UV_TV_TH_SHUTTER, eyebrow=False)
    add_recessed_bay(bm, 2.25, 0.02, 2.95, 5.02, 3.60, 0.30, 0, UV_TV_TH_CREAM, 0, UV_TV_TH_DOOR, eyebrow=False)

    # Protruding 3D Floor 2 Balcony Slab + Black Wrought-Iron Railing (Z = +5.0..+6.0m)
    add_balcony_3d(bm, 0.0, 3.82, 5.00, 9.20, 1.00, 0.96, 0, UV_TV_TH_CREAM, 2, UV_IND_TIRE, n_pickets=9)

    # Twin 3D Projecting Sloped Terracotta-Tile Window Awnings above Floor 2 Louvered Shutters!
    for ax in (-2.35, 2.35):
        add_solid_sloped_slab_z(bm, ax - 1.95, ax + 1.95, 6.45, 5.95, 7.05, 4.98, 0.12, 1, UV_P3_VILLA_TILE, 0, UV_TV_TH_CREAM)

    # Rooftop Molded Parapet Cornice + Front Sloped Terracotta Trim + Rooftop Inox Water Tank (Y up to 9.20m!)
    gc.bm_add_box_uv_g(bm, (0.0, 8.20, 4.88), (9.50, 0.72, 0.28), 0, UV_TV_TH_CREAM)
    gc.bm_add_box_uv_g(bm, (0.0, 7.92, 5.10), (9.65, 0.22, 0.38), 0, UV_TV_TH_CREAM)
    add_inox_water_tank(bm, -1.80, 7.85, -2.40, 3, UV_MAT_ZINC_CORR, UV_MAT_CONCRETE)

    return gc.export_world_glb(
        "Kit_VN_TanVan_Townhouse_2F", bm, [m_tv, m_port, m_ind, m_roof],
        os.path.join(BUILDINGS_DIR, "kit_vn_tanvan_townhouse_2f_balcony.glb"),
        orm_mat_map=ORM_MAP,
    )


def build_18_kit_vn_tanvan_shophouse_3f_glass():
    """18. kit_vn_tanvan_shophouse_3f_glass.glb (~8.5m W x 12.4m H x 12m D; 3F Sage-Green Commercial Shophouse!).
    Deep recessed balconies, tinted upper aluminum windows & rolling steel ground door!
    """
    gc.clear_scene_safely()
    m_tv = make_mat_tanvan(0.14)        # 0 (sage-green/grey commercial facade & rolling steel shutter)
    m_ind = make_mat_industrial(0.0)    # 1 (tinted dark aluminum windows & dark railings)
    m_roof = make_mat_materials_roof()  # 2 (concrete & rooftop Inox tank)
    bm = bmesh.new()

    # Main 3-Story Sage-Green/Grey Shophouse Block (W = 8.4m, D = 10.6m, Z in [-5.8..+4.8m], Y = 0..11.2m)
    gc.bm_add_box_uv_g(
        bm, (0.0, 5.60, -0.50), (8.40, 11.20, 10.6), 0,
        uv_front=UV_TV_SH_FULL, uv_back=UV_TV_SH_SAGE,
        uv_left=UV_TV_SH_SAGE, uv_right=UV_TV_SH_SAGE,
        uv_top=UV_TV_SH_SAGE, skip_bottom=True,
    )
    # Sage-green architectural vertical left feature fin (X = -3.75m, projecting forward to Z = +5.90m!)
    gc.bm_add_box_uv_g(bm, (-3.78, 7.55, 5.35), (1.05, 7.35, 1.15), 0, UV_TV_SH_SAGE)

    # Floor 1: Wide Recessed Rolling Steel Ground Door
    add_recessed_bay(bm, 0.0, 0.02, 3.45, 4.82, 6.40, 0.42, 0, UV_TV_SH_SAGE, 0, UV_TV_SH_SHUTTER, eyebrow=False)
    gc.bm_add_box_uv_g(bm, (0.0, 3.78, 5.20), (8.55, 0.28, 0.90), 0, UV_TV_SH_SAGE)

    # Floor 2 & Floor 3: Deep Recessed Balconies w/ Tinted Upper Aluminum Windows & Steel Railings!
    for fy in (3.92, 7.58):
        add_recessed_bay(bm, 0.55, fy + 0.10, fy + 2.95, 4.82, 6.30, 0.40, 0, UV_TV_SH_SAGE, 1, UV_IND_GLASS_TOP, eyebrow=False)
        add_balcony_3d(bm, 0.55, fy, 4.80, 7.15, 1.15, 0.92, 0, UV_TV_SH_SAGE, 1, UV_IND_TIRE, n_pickets=7)

    # Modern Cantilevered Concrete Roof Overhang + Parapet Crown + Rooftop Tank (Y up to 12.40m!)
    gc.bm_add_box_uv_g(bm, (0.0, 11.25, 5.35), (8.60, 0.34, 1.45), 0, UV_TV_SH_SAGE)
    gc.bm_add_box_uv_g(bm, (0.0, 11.65, 4.70), (8.45, 0.52, 0.24), 0, UV_TV_SH_SAGE)
    add_inox_water_tank(bm, -1.60, 11.20, -2.40, 2, UV_MAT_ZINC_CORR, UV_MAT_CONCRETE)

    return gc.export_world_glb(
        "Kit_VN_TanVan_Shophouse_3F", bm, [m_tv, m_ind, m_roof],
        os.path.join(BUILDINGS_DIR, "kit_vn_tanvan_shophouse_3f_glass.glb"),
        orm_mat_map=ORM_MAP,
    )


def build_19_kit_vn_highrise_bienhoa_grey():
    """19. kit_vn_highrise_bienhoa_grey.glb (~28m W x 48m H x 20m D; Twin-Wing Bien Hoa High-Rise, STRICTLY <= 520 tris!)."""
    gc.clear_scene_safely()
    m_port = make_mat_port(0.18)        # 0 (light-grey modern apartment tower & warm night windows)
    m_ind = make_mat_industrial(0.0)    # 1 (podium commercial glass)
    m_roof = make_mat_materials_roof()  # 2 (concrete podium base)
    bm = bmesh.new()

    # 1. 2-Story Commercial Podium Base (W = 28.0m, D = 19.6m, Y = 0.0..7.2m)
    gc.bm_add_box_uv_g(bm, (0.0, 3.60, 0.0), (28.0, 7.20, 19.6), 0, UV_P3_HR_CONC, skip_bottom=True)
    gc.bm_add_box_uv_g(bm, (0.0, 3.55, 9.86), (25.6, 5.80, 0.16), 1, UV_IND_GLASS_TOP)
    gc.bm_add_box_uv_g(bm, (0.0, 7.35, 0.0), (28.4, 0.36, 20.0), 2, UV_MAT_CONCRETE)

    # 2. Twin Slightly Offset Modern Light-Grey Apartment Wings (Y = 7.2..44.4m -> 12 upper residential floors!)
    # Left Wing (X in [-13.6..-2.0m], Z in [-8.2..+8.6m]) & Right Wing (X in [+2.0..+13.6m], Z in [-8.6..+8.2m])
    # Stacked in 3 clean vertical 4-floor UV segments so the 4-story texture repeats crisply without stretching!
    for tier in range(3):
        y0 = 7.20 + tier * 12.40
        yc = y0 + 6.20
        # Left Wing
        gc.bm_add_box_uv_g(
            bm, (-7.80, yc, 0.40), (11.60, 12.40, 16.80), 0,
            uv_front=UV_P3_HIGHRISE, uv_back=UV_P3_HIGHRISE,
            uv_left=UV_P3_HIGHRISE, uv_right=UV_P3_HR_CONC,
            skip_bottom=True, skip_top=(tier < 2), uv_top=UV_P3_HR_CONC,
        )
        # Right Wing
        gc.bm_add_box_uv_g(
            bm, (7.80, yc, -0.40), (11.60, 12.40, 16.80), 0,
            uv_front=UV_P3_HIGHRISE, uv_back=UV_P3_HIGHRISE,
            uv_left=UV_P3_HR_CONC, uv_right=UV_P3_HIGHRISE,
            skip_bottom=True, skip_top=(tier < 2), uv_top=UV_P3_HR_CONC,
        )
        # Projecting horizontal architectural shadow-fin balcony bands separating 4-floor blocks!
        gc.bm_add_box_uv_g(bm, (-7.80, y0 + 12.30, 0.40), (12.10, 0.32, 17.30), 0, UV_P3_HR_CONC)
        gc.bm_add_box_uv_g(bm, (7.80, y0 + 12.30, -0.40), (12.10, 0.32, 17.30), 0, UV_P3_HR_CONC)

    # 3. Recessed Central Elevator & Stairwell Core linking both wings (X in [-2.2..+2.2m], Y = 7.2..45.8m)
    gc.bm_add_box_uv_g(bm, (0.0, 26.50, 0.0), (4.60, 38.60, 12.40), 0, UV_P3_HR_CONC, skip_bottom=True)
    gc.bm_add_box_uv_g(bm, (0.0, 26.20, 6.26), (2.20, 35.60, 0.14), 1, UV_IND_GLASS_TOP)

    # 4. Modern Sculpted Rooftop Crown Frame & Mechanical Penthouse reaching Y = 48.0m!
    gc.bm_add_box_uv_g(bm, (0.0, 46.20, 0.0), (12.40, 3.40, 10.60), 0, UV_P3_HR_CONC, skip_bottom=True)
    gc.bm_add_box_uv_g(bm, (0.0, 47.82, 0.0), (26.40, 0.36, 15.80), 0, UV_P3_HR_CONC)
    for cx in (-12.8, 12.8):
        for cz in (-7.5, 7.5):
            gc.bm_add_box_uv_g(bm, (cx, 46.10, cz), (0.65, 3.40, 0.65), 0, UV_P3_HR_CONC, skip_bottom=True)

    return gc.export_world_glb(
        "Kit_VN_Highrise_BienHoaGrey", bm, [m_port, m_ind, m_roof],
        os.path.join(BUILDINGS_DIR, "kit_vn_highrise_bienhoa_grey.glb"),
        orm_mat_map=ORM_MAP,
    )


def build_20_kit_vn_belt3_port_horizon():
    """20. kit_vn_belt3_port_horizon.glb (~42m W x 14m H x 24m D; Ultra-Low-Poly Belt 3 Port Cluster, STRICTLY <= 160 tris!)."""
    gc.clear_scene_safely()
    m_port = make_mat_port(0.0)         # 0
    m_roof = make_mat_materials_roof()  # 1
    bm = bmesh.new()

    def add_lp_gable(cx, cz, w, d, ye, rh, mat_r, uv_r, mat_w, uv_w):
        """Watertight ultra-low-poly gable roof cap (exactly 6 tris!)."""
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

    # 1. Rear-Left Broad Port Freight Shed (W = 20.0m, D = 12.0m, H = 9.2 -> 12.2m; 14 tris!)
    gc.bm_add_box_uv_g(bm, (-10.8, 4.60, -5.80), (20.0, 9.20, 12.0), 0, UV_P3_WH_GREY, skip_bottom=True, skip_top=True)
    add_lp_gable(-10.8, -5.80, 20.4, 12.4, 9.20, 3.00, 1, UV_MAT_ZINC_CORR, 0, UV_P3_WH_WHITE)

    # 2. Rear-Right Tall Port Logistics Hall (W = 19.6m, D = 11.4m, H = 10.6 -> 13.9m; 14 tris!)
    gc.bm_add_box_uv_g(bm, (11.0, 5.30, -5.60), (19.6, 10.60, 11.4), 0, UV_P3_WH_WHITE, skip_bottom=True, skip_top=True)
    add_lp_gable(11.0, -5.60, 20.0, 11.8, 10.60, 3.35, 1, UV_MAT_BLUE_CORR, 0, UV_P3_WH_WHITE)

    # 3. Front-Left White Terracotta-Roofed Port Office Block (W = 12.4m, D = 9.2m, H = 7.4 -> 9.8m; 14 tris!)
    gc.bm_add_box_uv_g(bm, (-14.2, 3.70, 7.20), (12.4, 7.40, 9.2), 0, UV_P3_ALU_WHITE, skip_bottom=True, skip_top=True)
    add_lp_gable(-14.2, 7.20, 12.8, 9.6, 7.40, 2.40, 0, UV_P3_VILLA_TILE, 0, UV_P3_ALU_WHITE)

    # 4. Five Merged Multicolored Front/Center Container Stack Blocks (5 x 10 = 50 tris! Total ~92 tris << 160!)
    stacks = [
        ((-1.2, 4.00, 6.20), (11.6, 8.0, 4.8), UV_P3_CONT_NAVY),
        ((-0.4, 5.20, 10.20), (11.2, 5.2, 3.2), UV_P3_CONT_RUST),
        ((12.8, 5.20, 5.20), (13.4, 10.4, 4.8), UV_P3_CONT_OCHRE),
        ((13.6, 3.90, 9.80), (12.6, 7.8, 3.8), UV_P3_CONT_GREEN),
        ((-1.6, 9.20, 6.20), (10.4, 2.4, 4.4), UV_P3_CONT_RUST),
    ]
    for ctr, sz, uv_c in stacks:
        gc.bm_add_box_uv_g(bm, ctr, sz, 0, uv_c, skip_bottom=True)

    return gc.export_world_glb(
        "Kit_VN_Belt3_PortHorizon", bm, [m_port, m_roof],
        os.path.join(BUILDINGS_DIR, "kit_vn_belt3_port_horizon.glb"),
        orm_mat_map=ORM_MAP,
    )


# ===========================================================================
# C. 2 NEW ORGANIC 3D FOLIAGE GLBs (assets/world_vn/foliage/, 0 EXTRA TEXTURES!)
# ===========================================================================

def build_21_tree_vn_tamarind_overhang():
    """21. tree_vn_tamarind_overhang.glb (~11.5m H x 12.5m W; Mature Overhanging Roadside Shade Tree, <= 320 tris!)."""
    gc.clear_scene_safely()
    m_bark = make_mat_foliage_bark()  # 0
    m_fol = make_mat_foliage_mask()   # 1
    bm = bmesh.new()

    # 1. Sculptural Slightly Leaning Mature Tamarind Trunk (Y = 0..4.8m, segs=5 -> 36 tris) + 3 Wide Overhanging Limbs (54 tris!)
    gc.bm_add_tube_uv_g(
        bm, [(0.0, 0.0, 0.0), (0.14, 1.55, 0.12), (0.32, 3.20, 0.30), (0.45, 4.85, 0.48)],
        [0.54, 0.38, 0.30, 0.22], segs=5, mat_idx=0, uv_box=UV_BARK_SHADE, cap=True
    )
    limbs = [
        # Long dramatic roadside overhanging bough reaching +Z/+X!
        [(0.32, 3.55, 0.30), (2.25, 5.15, 2.20), (4.45, 6.35, 3.65)],
        # Wide opposing left-forward balancing bough
        [(0.28, 3.70, 0.25), (-2.10, 5.20, 1.85), (-4.25, 6.45, 2.95)],
        # Rear counterweight bough
        [(0.25, 3.85, 0.20), (-0.85, 5.45, -2.10), (-1.95, 6.65, -3.95)],
    ]
    for pts in limbs:
        gc.bm_add_tube_uv_g(bm, pts, [0.19, 0.13, 0.08], segs=4, mat_idx=0, uv_box=UV_BARK_SHADE, cap=True)

    # 2. 24 Wide Overhanging Volumetric Cupped Leaf Bouquets (24 x 8 = 192 + 90 = ~282 tris <= 320!)
    clusters = [
        # Wide overhanging outer canopy skirt (total W ~ 12.5m, Y = 5.4..6.6m, lush shade!)
        ((4.40, 5.85, 3.20), 2.35, 1.75, 15, 12, UV_FOL_LEAF_A),
        ((1.85, 5.75, 4.55), 2.40, 1.70, 58, 14, UV_FOL_LEAF_B),
        ((-2.25, 5.85, 4.20), 2.35, 1.75, 108, 12, UV_FOL_LEAF_A),
        ((-4.65, 5.95, 1.65), 2.35, 1.75, 156, 14, UV_FOL_LEAF_B),
        ((-4.20, 6.05, -2.15), 2.30, 1.75, 206, 12, UV_FOL_LEAF_A),
        ((-1.25, 6.10, -4.45), 2.35, 1.70, 254, 14, UV_FOL_LEAF_B),
        ((2.55, 6.00, -3.65), 2.30, 1.75, 304, 12, UV_FOL_LEAF_A),
        ((4.85, 5.90, -0.85), 2.35, 1.70, 348, 14, UV_FOL_LEAF_B),
        # Dense mid-crown umbrella canopy (Y = 7.4..8.4m)
        ((3.10, 7.65, 2.25), 2.45, 1.95, 28, 6, UV_FOL_LEAF_B),
        ((-0.25, 7.80, 3.15), 2.45, 1.95, 84, 8, UV_FOL_LEAF_A),
        ((-3.25, 7.65, 1.45), 2.40, 1.95, 142, 6, UV_FOL_LEAF_B),
        ((-2.75, 7.85, -2.15), 2.45, 1.95, 198, 8, UV_FOL_LEAF_A),
        ((0.45, 7.75, -3.05), 2.40, 1.95, 255, 6, UV_FOL_LEAF_B),
        ((3.15, 7.80, -1.25), 2.45, 1.95, 316, 8, UV_FOL_LEAF_A),
        ((0.45, 7.25, 0.45), 2.65, 2.05, 45, 0, UV_FOL_LEAF_B),
        ((0.15, 8.20, 0.25), 2.50, 1.95, 135, 0, UV_FOL_LEAF_A),
        # Sunlit feathery upper dome reaching H ~ 11.5m! (8 clusters)
        ((1.85, 9.25, 1.35), 2.15, 1.75, 20, -6, UV_FOL_LEAF_A),
        ((-1.75, 9.35, 1.15), 2.15, 1.75, 110, -6, UV_FOL_LEAF_B),
        ((-1.55, 9.40, -1.50), 2.15, 1.75, 205, -6, UV_FOL_LEAF_A),
        ((1.65, 9.30, -1.35), 2.15, 1.75, 295, -6, UV_FOL_LEAF_B),
        ((0.65, 10.15, 0.65), 2.05, 1.65, 50, -2, UV_FOL_LEAF_A),
        ((-0.55, 10.20, -0.45), 2.00, 1.65, 140, -2, UV_FOL_LEAF_B),
        ((0.20, 10.55, 0.15), 1.90, 1.50, 95, 0, UV_FOL_LEAF_A),
        ((-0.15, 10.45, 0.45), 1.85, 1.45, 185, 0, UV_FOL_LEAF_B),
    ]
    for ctr, rw, rh, yaw, tilt, uv in clusters:
        add_domed_leaf_cluster(bm, ctr, rw, rh, yaw, tilt, 1, uv)

    return gc.export_world_glb(
        "Tree_VN_TamarindOverhang", bm, [m_bark, m_fol],
        os.path.join(FOLIAGE_DIR, "tree_vn_tamarind_overhang.glb"),
        smooth=True,
        foliage_mask_mats={"mat_foliage_mask": 0.45},
    )


def build_22_shrub_vn_highway_hedge():
    """22. shrub_vn_highway_hedge.glb (~8.0m W x 1.4m H x 1.6m D; Trimmed Highway Bush Hedge Strip, STRICTLY <= 140 tris!)."""
    gc.clear_scene_safely()
    m_fol = make_mat_foliage_mask()  # 0
    bm = bmesh.new()

    # 15 Organic Overlapping Volumetric Cupped Foliage Bouquets along X in [-3.4..+3.4m] (15 x 8 = 120 tris <= 140!)
    # Gently undulating top around Y = 1.32..1.44m, seated flush near Y = 0.00m (center Y ~ 0.62..0.68m, rh ~ 1.10m!)
    bouquets = [
        (-3.28, 0.64,  0.10, 0.78, 1.10,  15,  4, UV_FOL_LEAF_A),
        (-2.82, 0.62, -0.14, 0.80, 1.08,  62, -4, UV_FOL_LEAF_B),
        (-2.34, 0.66,  0.12, 0.82, 1.12, 108,  3, UV_FOL_LEAF_A),
        (-1.86, 0.63, -0.10, 0.80, 1.08, 152, -3, UV_FOL_LEAF_B),
        (-1.38, 0.65,  0.14, 0.82, 1.12, 198,  4, UV_FOL_LEAF_A),
        (-0.90, 0.62, -0.12, 0.80, 1.08, 244, -4, UV_FOL_LEAF_B),
        (-0.42, 0.66,  0.10, 0.84, 1.14, 290,  3, UV_FOL_LEAF_A),
        ( 0.05, 0.64, -0.12, 0.82, 1.10, 334, -3, UV_FOL_LEAF_B),
        ( 0.52, 0.65,  0.12, 0.82, 1.12,  26,  4, UV_FOL_LEAF_A),
        ( 1.00, 0.62, -0.10, 0.80, 1.08,  72, -4, UV_FOL_LEAF_B),
        ( 1.48, 0.66,  0.14, 0.82, 1.14, 118,  3, UV_FOL_LEAF_A),
        ( 1.96, 0.63, -0.12, 0.80, 1.08, 164, -3, UV_FOL_LEAF_B),
        ( 2.44, 0.65,  0.10, 0.82, 1.12, 210,  4, UV_FOL_LEAF_A),
        ( 2.90, 0.62, -0.12, 0.80, 1.08, 256, -4, UV_FOL_LEAF_B),
        ( 3.28, 0.64,  0.08, 0.78, 1.10, 304,  3, UV_FOL_LEAF_A),
    ]
    for cx, cy, cz, rw, rh, yaw, tilt, uv in bouquets:
        add_domed_leaf_cluster(bm, (cx, cy, cz), rw, rh, yaw, tilt, 0, uv)

    return gc.export_world_glb(
        "Shrub_VN_HighwayHedge", bm, [m_fol],
        os.path.join(FOLIAGE_DIR, "shrub_vn_highway_hedge.glb"),
        smooth=True,
        foliage_mask_mats={"mat_foliage_mask": 0.45},
    )


# ===========================================================================
# D. 6 NEW STREET-VIEW HIGHWAY & PORT PROPS (assets/world_vn/props/)
# ===========================================================================

def build_23_prop_vn_billboard_frame_bare():
    """23. prop_vn_billboard_frame_bare.glb (~11m W x 18m H x 2.2m D; Bare Steel Lattice Monopole Frame, <= 360 tris!)."""
    gc.clear_scene_safely()
    m_roof = make_mat_materials_roof()  # 0 (concrete footing & galvanized steel monopole/lattice)
    bm = bmesh.new()

    # 1. Heavy Concrete Footing & Galvanized Cylindrical Monopole Column (Y = 0.0..12.4m; ~54 tris!)
    gc.bm_add_box_uv_g(bm, (0.0, 0.35, 0.0), (2.20, 0.70, 2.20), 0, UV_MAT_CONCRETE, skip_bottom=True)
    gc.bm_add_cyl_uv_g(bm, (0.0, 6.45, 0.0), 0.56, 0.44, 11.70, axis_g="Y", segs=8, mat_idx=0, uv_box=UV_MAT_ZINC_CORR)
    # Flared gusset saddle beam atop monopole supporting the open frame
    gc.bm_add_box_uv_g(bm, (0.0, 12.25, 0.0), (5.80, 0.48, 1.40), 0, UV_MAT_ZINC_CORR)
    add_lite_strut(bm, (-0.45, 10.6, 0.0), (-2.80, 12.25, 0.0), 0.24, 0, UV_MAT_ZINC_CORR)
    add_lite_strut(bm, (0.45, 10.6, 0.0), (2.80, 12.25, 0.0), 0.24, 0, UV_MAT_ZINC_CORR)

    # 2. Open Bare Steel Lattice Billboard Box Frame (W = 11.0m, H = 5.5m, D = 1.4m, Y = 12.5..18.0m -> ~198 tris!)
    # 4 horizontal longitudinal chords (front/back x top/bottom)
    for fy in (12.50, 18.00):
        for fz in (-0.70, 0.70):
            add_lite_strut(bm, (-5.50, fy, fz), (5.50, fy, fz), 0.16, 0, UV_MAT_ZINC_CORR)
    # 2 intermediate horizontal stringer rails on front & back faces
    for fz in (-0.70, 0.70):
        add_lite_strut(bm, (-5.50, 15.25, fz), (5.50, 15.25, fz), 0.10, 0, UV_MAT_ZINC_CORR)
    # 6 vertical structural frame ribs + diagonal cross-bracing bays (open sky visible right through!)
    xs = (-5.50, -3.30, -1.10, 1.10, 3.30, 5.50)
    for x in xs:
        add_lite_strut(bm, (x, 12.50, 0.70), (x, 18.00, 0.70), 0.13, 0, UV_MAT_ZINC_CORR)
        add_lite_strut(bm, (x, 12.50, -0.70), (x, 18.00, -0.70), 0.13, 0, UV_MAT_ZINC_CORR)
        add_lite_strut(bm, (x, 12.50, -0.70), (x, 12.50, 0.70), 0.11, 0, UV_MAT_ZINC_CORR)
        add_lite_strut(bm, (x, 18.00, -0.70), (x, 18.00, 0.70), 0.11, 0, UV_MAT_ZINC_CORR)
    for bi in range(len(xs) - 1):
        add_lite_strut(bm, (xs[bi], 12.50, 0.70), (xs[bi + 1], 18.00, -0.70), 0.09, 0, UV_MAT_ZINC_CORR)

    # Bottom maintenance catwalk rail (Z = +-1.08m -> D = 2.2m!)
    for cz in (-1.05, 1.05):
        add_lite_strut(bm, (-5.40, 13.45, cz), (5.40, 13.45, cz), 0.07, 0, UV_MAT_ZINC_CORR)

    return gc.export_world_glb(
        "Prop_VN_BillboardFrame_Bare", bm, [m_roof],
        os.path.join(PROPS_DIR, "prop_vn_billboard_frame_bare.glb"),
        orm_mat_map=ORM_MAP,
    )


def build_24_prop_vn_billboard_safety_mono():
    """24. prop_vn_billboard_safety_mono.glb (~11m W x 15m H x 1.8m D; Monopole Road Safety Billboard!).
    Double-sided Row 5A 'AN TOAN GIAO THONG - HANH PHUC MOI NHA'!
    """
    gc.clear_scene_safely()
    m_sign = make_mat_signs_km03(True)  # 0 (Row 5A AN TOAN GIAO THONG)
    m_roof = make_mat_materials_roof()  # 1 (concrete footing & steel monopole)
    m_led = make_mat_lamp_emissive()    # 2 (overhead billboard floodlights)
    bm = bmesh.new()

    # 1. Concrete Plinth & Heavy Galvanized Steel Monopole (Y = 0.0..10.2m)
    gc.bm_add_box_uv_g(bm, (0.0, 0.35, 0.0), (1.80, 0.70, 1.80), 1, UV_MAT_CONCRETE, skip_bottom=True)
    gc.bm_add_cyl_uv_g(bm, (0.0, 5.45, 0.0), 0.50, 0.42, 9.50, axis_g="Y", segs=8, mat_idx=1, uv_box=UV_MAT_ZINC_CORR)
    gc.bm_add_box_uv_g(bm, (0.0, 10.05, 0.0), (10.60, 0.24, 1.35), 1, UV_MAT_ZINC_CORR)

    # 2. Double-Sided Road Safety Highway Board (W = 11.0m, H = 4.55m, Y = 10.20..14.75m!)
    add_sign_panel(bm, 0.0, 12.48, 0.0, 11.00, 4.55, 0.46, 0, UV_S3_SAFETY_BB, UV_S3_SW_NAVY, "Z", True)

    # 3. Overhead Floodlight Arms & Lamps (Z = +-0.90m -> D = 1.80m, H = 15.0m!)
    for lz in (-0.88, 0.88):
        gc.bm_add_box_uv_g(bm, (0.0, 14.92, lz), (9.20, 0.08, 0.08), 1, UV_MAT_ZINC_CORR)
        for lx in (-3.4, 0.0, 3.4):
            gc.bm_add_box_uv_g(bm, (lx, 14.92, lz * 0.5), (0.08, 0.08, 0.88), 1, UV_MAT_ZINC_CORR)
            gc.bm_add_box_uv_g(bm, (lx, 14.90, lz), (0.40, 0.16, 0.20), 2, (0.0, 0.0, 1.0, 1.0))

    return gc.export_world_glb(
        "Prop_VN_BillboardSafety_Mono", bm, [m_sign, m_roof, m_led],
        os.path.join(PROPS_DIR, "prop_vn_billboard_safety_mono.glb"),
        orm_mat_map=ORM_MAP,
    )


def build_25_prop_vn_telecom_tower_lattice():
    """25. prop_vn_telecom_tower_lattice.glb (~4.5m W x 32m H x 4.5m D; Galvanized Lattice Telecom Tower, <= 280 tris!)."""
    gc.clear_scene_safely()
    m_roof = make_mat_materials_roof()  # 0 (galvanized lattice & concrete piers)
    m_port = make_mat_port(0.0)         # 1 (white cellular sector antennas & microwave drums)
    bm = bmesh.new()

    # 1. 4 Corner Concrete Pier Pads at +-2.10m (total W = 4.5m x D = 4.5m)
    for sx in (-2.00, 2.00):
        for sz in (-2.00, 2.00):
            gc.bm_add_box_uv_g(bm, (sx, 0.30, sz), (0.50, 0.60, 0.50), 0, UV_MAT_CONCRETE, skip_bottom=True)

    # 2. 4 Tapered Galvanized Steel Corner Legs rising from Y = 0.5m (R=2.0m) to Y = 29.5m (R=0.52m) -> 24 tris!
    def half_w(y):
        t = max(0.0, min(1.0, (y - 0.5) / 29.0))
        return 2.00 * (1.0 - t) + 0.52 * t

    for sx in (-1.0, 1.0):
        for sz in (-1.0, 1.0):
            add_lite_strut(bm, (sx * 2.00, 0.5, sz * 2.00), (sx * 0.52, 29.5, sz * 0.52), 0.19, 0, UV_MAT_ZINC_CORR)

    # 5 Tiers of Alternating Zig-Zag Diagonal Lacing Braces across all 4 faces (20 struts = 120 tris!)
    tier_ys = (0.8, 6.4, 12.2, 18.0, 23.8, 29.4)
    for bi in range(5):
        y0, y1 = tier_ys[bi], tier_ys[bi + 1]
        w0, w1 = half_w(y0), half_w(y1)
        s = 1.0 if (bi % 2 == 0) else -1.0
        add_lite_strut(bm, (-s * w0, y0, w0), (s * w1, y1, w1), 0.11, 0, UV_MAT_ZINC_CORR)
        add_lite_strut(bm, (s * w0, y0, -w0), (-s * w1, y1, -w1), 0.11, 0, UV_MAT_ZINC_CORR)
        add_lite_strut(bm, (w0, y0, s * w0), (w1, y1, -s * w1), 0.11, 0, UV_MAT_ZINC_CORR)
        add_lite_strut(bm, (-w0, y0, -s * w0), (-w1, y1, s * w1), 0.11, 0, UV_MAT_ZINC_CORR)

    # 3. Upper Antenna Ring Platform (Y = 27.6m) + 3 Vertical Cellular Sector Panels + 2 Microwave Dishes + Spire (Y = 32.0m!)
    gc.bm_add_box_uv_g(bm, (0.0, 27.60, 0.0), (2.20, 0.24, 2.20), 0, UV_MAT_ZINC_CORR)
    # 3 crisp white cellular sector antennas around top ring
    for ang_deg in (0.0, 120.0, 240.0):
        ar = math.radians(ang_deg)
        ax, az = math.sin(ar) * 1.18, math.cos(ar) * 1.18
        add_box_rot_y(bm, (ax, 28.80, az), (0.34, 2.15, 0.18), ang_deg, 1, UV_P3_ALU_WHITE, skip_bottom=True)
    # 2 microwave dish drums at Y = 24.8m (6-sided to stay strictly <= 280 tris!)
    gc.bm_add_cyl_uv_g(bm, (1.05, 24.80, 0.0), 0.56, 0.56, 0.34, axis_g="X", segs=6, mat_idx=1, uv_box=UV_P3_ALU_WHITE)
    gc.bm_add_cyl_uv_g(bm, (0.0, 24.80, 1.05), 0.46, 0.46, 0.30, axis_g="Z", segs=6, mat_idx=1, uv_box=UV_P3_ALU_WHITE)
    # Slim lightning rod mast spire reaching Y = 32.0m!
    add_lite_strut(bm, (0.0, 29.4, 0.0), (0.0, 32.0, 0.0), 0.10, 0, UV_MAT_ZINC_CORR)

    return gc.export_world_glb(
        "Prop_VN_TelecomTower_Lattice", bm, [m_roof, m_port],
        os.path.join(PROPS_DIR, "prop_vn_telecom_tower_lattice.glb"),
        orm_mat_map=ORM_MAP,
    )


def build_26_prop_vn_sign_urban_zone():
    """26. prop_vn_sign_urban_zone.glb (~1.6m W x 3.6m H x 0.3m D; Red-White Striped Pole + QCVN R.420 Sign facing +Z!)."""
    gc.clear_scene_safely()
    m_sign = make_mat_signs_km03(False)  # 0 (Row 6A QCVN R.420 + red/white pole bands)
    m_roof = make_mat_materials_roof()   # 1 (concrete collar)
    bm = bmesh.new()

    # 1. Concrete Footing Collar flush at Y = 0.0..0.24m
    gc.bm_add_box_uv_g(bm, (0.0, 0.12, 0.0), (0.34, 0.24, 0.30), 1, UV_MAT_CONCRETE, skip_bottom=True)

    # 2. Iconic Vietnamese Red-and-White Alternating Striped Round Steel Sign Pole (Y = 0.24..3.58m!)
    n_bands = 9
    bh = (3.58 - 0.24) / n_bands
    for bi in range(n_bands):
        y_mid = 0.24 + (bi + 0.5) * bh
        uv_band = UV_S3_SW_RED if (bi % 2 == 0) else UV_S3_SW_WHITE
        gc.bm_add_cyl_uv_g(bm, (0.0, y_mid, 0.0), 0.055, 0.055, bh, axis_g="Y", segs=8, mat_idx=0, uv_box=uv_band, cap_ends=(bi in (0, n_bands - 1)))

    # 3. Crisp QCVN R.420 Blue Urban-Zone City Silhouette Board (W = 1.60m, H = 0.92m, Y = 2.66..3.58m) facing +Z!
    add_sign_panel(bm, 0.0, 3.12, 0.09, 1.60, 0.92, 0.06, 0, UV_S3_URBAN_R420, UV_S3_SW_SILVER, "Z", False)

    return gc.export_world_glb(
        "Prop_VN_Sign_UrbanZone", bm, [m_sign, m_roof],
        os.path.join(PROPS_DIR, "prop_vn_sign_urban_zone.glb"),
        orm_mat_map=ORM_MAP,
    )


def build_27_prop_vn_reach_stacker_port():
    """27. prop_vn_reach_stacker_port.glb (~4.2m W x 7.5m H x 11.5m L; Port Reach-Stacker w/ Container, <= 420 tris!)."""
    gc.clear_scene_safely()
    m_port = make_mat_port(0.0)         # 0 (amber-yellow body, unbranded 40ft container, dark steel)
    m_ind = make_mat_industrial(0.0)    # 1 (heavy rubber tires & panoramic cab glass)
    m_sign = make_mat_signs_km03(False) # 2 (yellow-black safety counterweight stripe)
    m_roof = make_mat_materials_roof()  # 3 (hydraulic cylinders)
    bm = bmesh.new()

    # Forward = +Z; Envelope strictly ~4.2m W (X in [-2.1..+2.1]) x 7.5m H (Y in [0..7.5]) x 11.5m L (Z in [-5.75..+5.75])!
    # 1. Heavy Port Chassis & Amber-Yellow Engine Cowling (Z in [-5.60..+2.40m], W = 3.20m)
    gc.bm_add_box_uv_g(bm, (0.0, 1.15, -1.55), (3.10, 0.95, 7.60), 1, UV_IND_TIRE)
    gc.bm_add_box_uv_g(bm, (0.0, 2.05, -2.55), (3.00, 1.10, 5.20), 0, UV_P3_ALU_AMBER)
    # Rear heavy steel counterweight with yellow-black port hazard stripe (-Z = -5.45m)
    gc.bm_add_box_uv_g(bm, (0.0, 1.65, -5.25), (3.35, 1.60, 0.95), 2, UV_S3_YB_CURB)

    # 2. Elevated Glass Operator Cab positioned mid-chassis (Y = 2.15..3.85m, Z = +0.15m)
    gc.bm_add_box_uv_g(bm, (0.0, 2.95, 0.25), (1.75, 1.65, 2.10), 1, UV_IND_GLASS_TOP)
    gc.bm_add_box_uv_g(bm, (0.0, 3.84, 0.25), (1.85, 0.16, 2.22), 0, UV_P3_ALU_AMBER)

    # 3. 4 Giant Chunky Port Rubber Tires (front heavy drive duals W=4.2m, rear steer axle, flush at Y=0.00m!)
    for wx in (-1.62, 1.62):
        gc.bm_add_cyl_uv_g(bm, (wx, 0.92, 1.65), 0.92, 0.92, 0.94, axis_g="X", segs=8, mat_idx=1, uv_box=UV_IND_TIRE)
    for wx in (-1.45, 1.45):
        gc.bm_add_cyl_uv_g(bm, (wx, 0.82, -3.75), 0.82, 0.82, 0.64, axis_g="X", segs=8, mat_idx=1, uv_box=UV_IND_TIRE)

    # 4. Angled Heavy Telescoping Boom + Twin Hydraulic Lift Cylinders reaching up to Y = 7.50m!
    gc.bm_add_beam_g(bm, (0.0, 2.50, -4.40), (0.0, 7.15, 2.25), 0.92, 0, UV_P3_ALU_AMBER)
    for cx in (-0.76, 0.76):
        gc.bm_add_beam_g(bm, (cx, 1.65, 0.25), (cx, 5.25, 0.45), 0.22, 3, UV_MAT_ZINC_CORR)

    # 5. Rotated Steel Spreader Beam & Lifted Unbranded Shipping Container (compact travel-carry pose along Z!)
    # Spreader head at Y = 6.95..7.50m, lifted container underneath at Y = 4.35..6.93m (Z in [-4.5..+5.75m], W = 2.44m!)
    gc.bm_add_box_uv_g(bm, (0.0, 7.22, 1.25), (2.56, 0.54, 7.20), 0, UV_P3_BARGE_STEEL)
    gc.bm_add_box_uv_g(
        bm, (0.0, 5.64, 0.65), (2.44, 2.58, 10.20), 0,
        uv_front=UV_P3_CONT_RUST, uv_back=UV_P3_CONT_RUST,
        uv_left=UV_P3_CONT_RUST, uv_right=UV_P3_CONT_RUST,
        uv_top=UV_P3_CONT_RUST, uv_bottom=UV_P3_CONT_RUST,
    )

    return gc.export_world_glb(
        "Prop_VN_ReachStacker_Port", bm, [m_port, m_ind, m_sign, m_roof],
        os.path.join(PROPS_DIR, "prop_vn_reach_stacker_port.glb"),
        orm_mat_map=ORM_MAP,
    )


def build_28_prop_vn_parked_container_tractor():
    """28. prop_vn_parked_container_tractor.glb (~2.6m W x 4.0m H x 15.0m L; Unbranded Container Tractor-Trailer, <= 460 tris!)."""
    gc.clear_scene_safely()
    m_port = make_mat_port(0.0)         # 0 (white/blue tractor cab, unbranded 40ft container, dark steel chassis)
    m_ind = make_mat_industrial(0.0)    # 1 (windshield glass & 10 chunky rubber wheels)
    m_sign = make_mat_signs_km03(False) # 2 (yellow-black rear safety bumper & lights)
    bm = bmesh.new()

    # Exact envelope: W = 2.60m, H = 4.00m, L = 15.00m (Z in [-7.50..+7.50], facing +Z, flush at Y = 0.00m!)
    # 1. Unbranded White & Ocean-Teal Forward-Control Tractor Cab (Z in [+4.85..+7.45m], Y = 0.72..3.42m)
    gc.bm_add_box_uv_g(bm, (0.0, 2.02, 6.15), (2.48, 2.60, 2.55), 0, UV_P3_ALU_WHITE)
    # Ocean-teal lower bumper & aerodynamic cab roof wind deflector up to Y = 3.92m
    gc.bm_add_box_uv_g(bm, (0.0, 0.88, 7.36), (2.52, 0.44, 0.24), 0, UV_P3_ALU_TEAL)
    add_solid_sloped_slab_z(bm, -1.16, 1.16, 3.36, 7.20, 3.94, 5.05, 0.14, 0, UV_P3_ALU_WHITE, 0, UV_P3_ALU_TEAL)
    # Panoramic dark windshield, side windows, dark grille & headlights
    gc.bm_add_box_uv_g(bm, (0.0, 2.65, 7.45), (2.22, 0.96, 0.06), 1, UV_IND_GLASS_TOP)
    gc.bm_add_box_uv_g(bm, (0.0, 2.58, 6.45), (2.52, 0.84, 1.25), 1, UV_IND_GLASS_TOP)
    gc.bm_add_box_uv_g(bm, (0.0, 1.62, 7.45), (1.88, 0.72, 0.06), 1, UV_IND_MESH)
    for hx in (-0.98, 0.98):
        gc.bm_add_box_uv_g(bm, (hx, 0.90, 7.50), (0.34, 0.18, 0.04), 2, UV_S3_SW_YELLOW)
    # Side mirrors (total W = 2.60m!)
    for sx in (-1.26, 1.26):
        gc.bm_add_box_uv_g(bm, (sx, 2.55, 7.18), (0.08, 0.48, 0.18), 1, UV_IND_TIRE)

    # 2. Heavy Charcoal Skeletal Semi-Trailer Chassis + Landing Gear + Rear Safety Bumper (Z in [-7.48..+5.20m])
    gc.bm_add_box_uv_g(bm, (0.0, 1.18, -1.15), (2.26, 0.40, 12.60), 0, UV_P3_BARGE_STEEL)
    # Landing gear legs retracted slightly at Z = +1.8m
    for lx in (-0.88, 0.88):
        gc.bm_add_box_uv_g(bm, (lx, 0.65, 1.80), (0.16, 0.72, 0.16), 0, UV_P3_BARGE_STEEL)
    # Yellow-black chevron rear under-run bumper & red tail lights at -Z = -7.50m
    gc.bm_add_box_uv_g(bm, (0.0, 0.76, -7.44), (2.38, 0.24, 0.12), 2, UV_S3_YB_CURB)
    for tx in (-0.96, 0.96):
        gc.bm_add_box_uv_g(bm, (tx, 1.12, -7.48), (0.34, 0.16, 0.04), 2, UV_S3_SW_RED)

    # 3. Unbranded 40ft Corrugated Navy Shipping Container riding squarely on semi-trailer (Y = 1.38..3.98m -> H = 4.0m!)
    gc.bm_add_box_uv_g(
        bm, (0.0, 2.68, -1.32), (2.46, 2.60, 12.20), 0,
        uv_front=UV_P3_CONT_NAVY, uv_back=UV_P3_CONT_NAVY,
        uv_left=UV_P3_CONT_NAVY, uv_right=UV_P3_CONT_NAVY,
        uv_top=UV_P3_CONT_NAVY, uv_bottom=UV_P3_CONT_NAVY,
    )

    # 4. 10 Chunky 7-Sided Rubber Wheels (Front Steer + Twin Tractor Drive + Tandem Trailer Axles, flush at Y = 0.00m, <= 460 tris!)
    for wx in (-1.08, 1.08):
        for wz in (6.15, 3.65, 2.25, -4.65, -6.05):
            gc.bm_add_cyl_uv_g(bm, (wx, 0.52, wz), 0.52, 0.52, 0.36, axis_g="X", segs=7, mat_idx=1, uv_box=UV_IND_TIRE)

    return gc.export_world_glb(
        "Prop_VN_ParkedContainerTractor", bm, [m_port, m_ind, m_sign],
        os.path.join(PROPS_DIR, "prop_vn_parked_container_tractor.glb"),
        orm_mat_map=ORM_MAP,
    )


# ===========================================================================
# RUNNER & CYCLES VISUAL QA CONTACT SHEETS (_staging/world_vn_qa/)
# ===========================================================================
def build_all_28_glbs():
    builders = [
        # 8 Landmarks
        build_01_hero_tan_van_overpass_gantry,
        build_02_hero_tram_xang_nam_dong,
        build_03_hero_port_gate_tan_phuc,
        build_04_hero_tan_van_terracotta_villa,
        build_05_hero_port_admin_hiproof,
        build_06_hero_port_jib_crane_pair,
        build_07_hero_port_warehouse_dock,
        build_08_hero_river_barge_cargo,
        # 12 Buildings / Container Stacks / Yards / Belt-3
        build_09_kit_vn_container_stack_4h_a,
        build_10_kit_vn_container_stack_4h_b,
        build_11_kit_vn_container_stack_3h_lshape,
        build_12_kit_vn_machinery_yard_accordion,
        build_13_kit_vn_aggregate_yard_fence,
        build_14_kit_vn_tire_rim_shop_tanvan,
        build_15_kit_vn_eatery_com_binh_dan,
        build_16_kit_vn_blue_tin_garage_shop,
        build_17_kit_vn_tanvan_townhouse_2f_balcony,
        build_18_kit_vn_tanvan_shophouse_3f_glass,
        build_19_kit_vn_highrise_bienhoa_grey,
        build_20_kit_vn_belt3_port_horizon,
        # 2 Foliage
        build_21_tree_vn_tamarind_overhang,
        build_22_shrub_vn_highway_hedge,
        # 6 Street-View Highway & Port Props
        build_23_prop_vn_billboard_frame_bare,
        build_24_prop_vn_billboard_safety_mono,
        build_25_prop_vn_telecom_tower_lattice,
        build_26_prop_vn_sign_urban_zone,
        build_27_prop_vn_reach_stacker_port,
        build_28_prop_vn_parked_container_tractor,
    ]
    print("=== BUILDING ALL 28 BRAND-FREE & POLITICAL-FREE STAGE-3 GLBs (ADR-0008 Rev 5.1) ===")
    results = [fn() for fn in builders]
    gc.clear_scene_safely()
    tot_tris = sum(r["tris"] for r in results)
    tot_mb = sum(r["bytes"] for r in results) / (1024.0 * 1024.0)
    print(f"=== COMPLETE: {len(results)}/28 Stage-3 GLBs | Total Tris={tot_tris:,d} | GLB Disk={tot_mb:.2f} MB ===")
    return results


def render_qa_contact_sheets():
    """Re-import all 28 new Stage 3 GLBs & render 2 high-res Cycles QA sheets strictly to _staging/world_vn_qa/."""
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

        scene.world = bpy.data.worlds.new("QA_Km03_World")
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

        bpy.ops.mesh.primitive_plane_add(size=540.0, location=(0.0, 0.0, -0.02))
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

    # Sheet 1: ALL 8 New Stage 3 Hero Landmarks cleanly framed with zero overlap!
    setup_scene(sun_energy=3.3)
    # Back row: Riverfront Warehouse, Barge & Soaring White Port Jib Crane in crisp 3/4 profile!
    import_glb("landmarks/hero_port_warehouse_dock.glb", (-42.0, 56.0, 0.0))
    import_glb("landmarks/hero_river_barge_cargo.glb", (12.0, 56.0, 0.0))
    import_glb("landmarks/hero_port_jib_crane_pair.glb", (52.0, 56.0, 0.0), rot_z_deg=-68.0)
    # Middle row: Terracotta Villa, Hip-Roof Port Admin & Live Nam Dong Petrol Station
    import_glb("landmarks/hero_tan_van_terracotta_villa.glb", (-46.0, 14.0, 0.0))
    import_glb("landmarks/hero_port_admin_hiproof.glb", (-10.0, 14.0, 0.0))
    import_glb("landmarks/hero_tram_xang_nam_dong.glb", (34.0, 14.0, 0.0))
    # Front row: Tan Van Overpass Portal Gantry & Port Gate Tan Phuc!
    import_glb("landmarks/hero_tan_van_overpass_gantry.glb", (-26.0, -26.0, 0.0))
    import_glb("landmarks/hero_port_gate_tan_phuc.glb", (22.0, -26.0, 0.0))
    render_cam((4.0, -148.0, 44.0), (4.0, 18.0, 7.0), "km03_heroes_qa.png", lens=28.0)

    # Sheet 2: ALL 12 Buildings/Stacks/Yards/Belt-3 + 2 Foliage + 6 Highway/Port Props cleanly separated!
    setup_scene(sun_energy=3.4)
    # Row 1 (Back Y=+64): High-Rise Tower, Belt-3 Port Horizon & Telecom Tower
    import_glb("buildings/kit_vn_highrise_bienhoa_grey.glb", (-48.0, 64.0, 0.0))
    import_glb("buildings/kit_vn_belt3_port_horizon.glb", (6.0, 62.0, 0.0))
    import_glb("props/prop_vn_telecom_tower_lattice.glb", (52.0, 64.0, 0.0))
    # Row 2 (Mid-Back Y=+26): All 3 Container Stacks + Accordion Machinery Yard + Aggregate Yard
    import_glb("buildings/kit_vn_container_stack_4h_a.glb", (-60.0, 26.0, 0.0))
    import_glb("buildings/kit_vn_container_stack_4h_b.glb", (-38.0, 26.0, 0.0))
    import_glb("buildings/kit_vn_container_stack_3h_lshape.glb", (-14.0, 26.0, 0.0))
    import_glb("buildings/kit_vn_machinery_yard_accordion.glb", (18.0, 26.0, 0.0))
    import_glb("buildings/kit_vn_aggregate_yard_fence.glb", (52.0, 26.0, 0.0))
    # Row 3 (Mid-Front Y=-10): Roadside Shops + Townhouses + Both Organic Foliage GLBs!
    import_glb("buildings/kit_vn_tire_rim_shop_tanvan.glb", (-58.0, -10.0, 0.0))
    import_glb("buildings/kit_vn_eatery_com_binh_dan.glb", (-40.0, -10.0, 0.0))
    import_glb("buildings/kit_vn_blue_tin_garage_shop.glb", (-20.0, -10.0, 0.0))
    import_glb("buildings/kit_vn_tanvan_townhouse_2f_balcony.glb", (-2.0, -10.0, 0.0))
    import_glb("buildings/kit_vn_tanvan_shophouse_3f_glass.glb", (12.0, -10.0, 0.0))
    import_glb("foliage/tree_vn_tamarind_overhang.glb", (30.0, -10.0, 0.0))
    import_glb("foliage/shrub_vn_highway_hedge.glb", (46.0, -10.0, 0.0))
    # Row 4 (Front Y=-52): Remaining 5 Highway & Port Props cleanly forward with ZERO overlap!
    import_glb("props/prop_vn_billboard_frame_bare.glb", (-52.0, -54.0, 0.0))
    import_glb("props/prop_vn_billboard_safety_mono.glb", (-28.0, -54.0, 0.0))
    import_glb("props/prop_vn_sign_urban_zone.glb", (-8.0, -54.0, 0.0))
    import_glb("props/prop_vn_reach_stacker_port.glb", (12.0, -54.0, 0.0), rot_z_deg=-55.0)
    import_glb("props/prop_vn_parked_container_tractor.glb", (36.0, -54.0, 0.0), rot_z_deg=-72.0)
    render_cam((2.0, -172.0, 58.0), (2.0, 12.0, 7.0), "km03_buildings_props_qa.png", lens=26.0)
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
