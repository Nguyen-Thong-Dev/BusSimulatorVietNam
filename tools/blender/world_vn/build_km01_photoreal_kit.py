#!/usr/bin/env python3
"""v0.2.1 Rev 4 Photorealistic High-Detail 3D World Asset Kit Builder for Stage 1 (Km 0.00 - Km 1.05).

Authority: ADR-0008 Rev 4 (Zero Retro Boxes, Real 3D Architectural Depth, Photorealistic PBR Atlases).
Builds all 24 GLBs into assets/world_vn/{landmarks,buildings,foliage,props}/ referencing ONLY the
22 precompiled Square PoT PBR textures in assets/world_vn/textures/ via external relative URIs.

Run cleanly via headless Blender 5.3 CLI:
  "C:/Program Files/Blender Foundation/Blender 5.3/blender.exe" --background --python tools/blender/world_vn/build_km01_photoreal_kit.py
Optional Cycles QA contact sheet render into _staging/world_vn_qa/:
  "C:/Program Files/Blender Foundation/Blender 5.3/blender.exe" --background --python tools/blender/world_vn/build_km01_photoreal_kit.py -- --qa-renders

Uses glb_common.clear_scene_safely() to clear objects cleanly between exports.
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
# 1. mat_facades_res (vn_facades_res_albedo.jpg)
UV_RES_SHUTTER = (0.010, 0.510, 0.490, 0.990)
UV_RES_SHUTTER_ONLY = (0.068, 0.528, 0.432, 0.872)
UV_RES_BLUE_HDR = (0.025, 0.905, 0.475, 0.980)
UV_RES_DARK_TILE = (0.012, 0.540, 0.052, 0.860)

UV_RES_CREAM_BALC = (0.510, 0.510, 0.990, 0.990)
UV_RES_CREAM_DOOR = (0.635, 0.548, 0.865, 0.855)
UV_RES_CREAM_STUCCO = (0.518, 0.690, 0.568, 0.875)

UV_RES_MOD_GREY = (0.010, 0.010, 0.490, 0.490)
UV_RES_MOD_WIN = (0.062, 0.145, 0.438, 0.405)
UV_RES_MOD_WALL = (0.018, 0.435, 0.482, 0.484)
UV_RES_MOD_STONE = (0.020, 0.408, 0.480, 0.422)

UV_RES_TRAD_MINT = (0.510, 0.010, 0.990, 0.490)
UV_RES_TRAD_WIN = (0.625, 0.140, 0.875, 0.355)
UV_RES_MINT_WALL = (0.540, 0.385, 0.720, 0.475)
UV_RES_OCHRE_WALL = (0.785, 0.385, 0.960, 0.475)

# 2. mat_facades_com (vn_facades_com_albedo.jpg)
UV_COM_SHOWROOM = (0.010, 0.510, 0.490, 0.990)
UV_COM_RED_ALU = (0.205, 0.935, 0.480, 0.985)
UV_COM_WHITE_ALU = (0.020, 0.935, 0.155, 0.985)
UV_COM_GLASS_BAY = (0.026, 0.518, 0.474, 0.892)

UV_COM_HOSPITAL = (0.510, 0.510, 0.990, 0.990)
UV_COM_HOSP_2F = (0.510, 0.510, 0.990, 0.750)
UV_COM_HOSP_WALL = (0.520, 0.968, 0.980, 0.990)

UV_COM_CAFE = (0.010, 0.010, 0.490, 0.490)
UV_COM_CAFE_GATE = (0.042, 0.028, 0.458, 0.318)
UV_COM_AWNING_STRIPE = (0.028, 0.326, 0.472, 0.388)
UV_COM_PEACH_WALL = (0.060, 0.415, 0.440, 0.478)

UV_COM_WORKSHOP = (0.510, 0.010, 0.990, 0.490)
UV_COM_WORKSHOP_WALL = (0.516, 0.020, 0.735, 0.470)
UV_COM_WORKSHOP_DOOR = (0.752, 0.026, 0.968, 0.268)
UV_COM_CONC_BLOCK = (0.522, 0.028, 0.730, 0.135)

# 3. mat_transit_arch (vn_transit_arch_albedo.jpg)
UV_TR_WHITE_ALU = (0.010, 0.510, 0.490, 0.990)
UV_TR_CURTAIN_GLASS = (0.510, 0.510, 0.990, 0.990)
UV_TR_METRO_BLUE = (0.010, 0.010, 0.240, 0.490)
UV_TR_METRO_LOUVER = (0.260, 0.010, 0.490, 0.490)
UV_TR_MSE_WALL = (0.510, 0.010, 0.990, 0.490)

# 4. mat_materials_roof (vn_materials_roof_albedo.jpg)
UV_MAT_PLASTER = (0.010, 0.510, 0.490, 0.990)
UV_MAT_CLAY_TILE = (0.510, 0.510, 0.990, 0.990)
UV_MAT_GREEN_CORR = (0.010, 0.010, 0.240, 0.490)
UV_MAT_ZINC_CORR = (0.260, 0.010, 0.490, 0.490)
UV_MAT_CONCRETE = (0.510, 0.260, 0.990, 0.490)
UV_MAT_BLUE_CORR = (0.510, 0.010, 0.990, 0.240)

# 5. mat_signs_props (vn_signs_props_albedo.jpg)
UV_SIGN_BXMD = (0.010, 0.816, 0.990, 0.994)
UV_SIGN_METRO = (0.008, 0.630, 0.492, 0.806)
UV_SIGN_XLHN = (0.508, 0.630, 0.992, 0.806)
UV_SIGN_80 = (0.010, 0.382, 0.242, 0.618)
UV_SIGN_60 = (0.258, 0.382, 0.492, 0.618)
UV_SIGN_BXMD_GATE = (0.506, 0.506, 0.994, 0.619)
UV_SIGN_ROADWORK = (0.506, 0.381, 0.994, 0.494)
UV_SIGN_SHOWROOM = (0.006, 0.256, 0.494, 0.369)
UV_SIGN_BAI68 = (0.506, 0.256, 0.994, 0.369)
UV_SIGN_STEEL = (0.006, 0.131, 0.494, 0.244)
UV_SIGN_CAFE = (0.506, 0.131, 0.994, 0.244)
UV_SIGN_HOSPITAL = (0.006, 0.006, 0.494, 0.119)
UV_SIGN_GATES18 = (0.506, 0.006, 0.994, 0.119)

# Clean solid color swatches inside vn_signs_props_albedo.jpg
UV_SIGN_SW_WHITE = (0.015, 0.940, 0.060, 0.985)
UV_SIGN_SW_NAVY = (0.012, 0.095, 0.045, 0.114)
UV_SIGN_SW_BLUE = (0.012, 0.770, 0.045, 0.798)
UV_SIGN_SW_ORANGE = (0.512, 0.095, 0.545, 0.114)
UV_SIGN_SW_YELLOW = (0.675, 0.768, 0.695, 0.785)
UV_SIGN_SW_RED = (0.012, 0.345, 0.045, 0.364)
UV_SIGN_SW_GREEN = (0.512, 0.220, 0.545, 0.238)

# 6. mat_foliage_mask (vn_foliage_atlas_rgba.png)
UV_FOL_LEAF_A = (0.010, 0.510, 0.490, 0.990)
UV_FOL_PALM = (0.510, 0.510, 0.990, 0.990)
UV_FOL_BOUG = (0.010, 0.010, 0.490, 0.490)
UV_FOL_LEAF_B = (0.510, 0.010, 0.990, 0.490)

# 7. mat_foliage_bark (vn_foliage_bark_albedo.jpg)
UV_BARK_SHADE = (0.010, 0.010, 0.490, 0.990)
UV_BARK_PALM = (0.510, 0.010, 0.990, 0.990)


# ===========================================================================
# SHARED PBR MATERIAL FACTORIES
# ===========================================================================
ORM_MAP = {
    "mat_facades_res": "vn_facades_res_orm.png",
    "mat_facades_com": "vn_facades_com_orm.png",
    "mat_transit_arch": "vn_transit_arch_orm.png",
    "mat_materials_roof": "vn_materials_roof_orm.png",
}


def make_mat_facades_res(emission_strength: float = 0.14):
    return gc.make_pbr_mat(
        "mat_facades_res",
        albedo_file="vn_facades_res_albedo.jpg",
        normal_file="vn_facades_res_normal.png",
        orm_file="vn_facades_res_orm.png",
        emissive_file="vn_facades_res_emissive.png" if emission_strength > 0.0 else None,
        emission_strength=emission_strength,
        normal_strength=0.90,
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
        normal_strength=0.90,
        double_sided=False,
    )


def make_mat_transit_arch(emission_strength: float = 0.12):
    return gc.make_pbr_mat(
        "mat_transit_arch",
        albedo_file="vn_transit_arch_albedo.jpg",
        normal_file="vn_transit_arch_normal.png",
        orm_file="vn_transit_arch_orm.png",
        emissive_file="vn_transit_arch_emissive.png" if emission_strength > 0.0 else None,
        emission_strength=emission_strength,
        normal_strength=0.85,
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


def make_mat_signs_props(emissive: bool = True, roughness: float = 0.42, metallic: float = 0.18, emission_strength: float = 0.28):
    return gc.make_pbr_mat(
        "mat_signs_props",
        albedo_file="vn_signs_props_albedo.jpg",
        emissive_file="vn_signs_props_emissive.png" if (emissive and emission_strength > 0.0) else None,
        emission_strength=emission_strength if emissive else 0.0,
        metallic=metallic,
        roughness=roughness,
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
        base_color=(1.0, 0.96, 0.86, 1.0),
        metallic=0.0,
        roughness=0.22,
        emission_color=(1.0, 0.92, 0.72, 1.0),
        emission_strength=2.6,
        double_sided=False,
    )


def make_mat_traffic_countdown_live():
    return gc.make_pbr_mat(
        "mat_traffic_countdown_live",
        albedo_file=None,
        base_color=(0.06, 0.08, 0.09, 1.0),
        metallic=0.05,
        roughness=0.25,
        emission_color=(0.18, 0.92, 0.42, 1.0),
        emission_strength=1.8,
        double_sided=False,
    )


# ===========================================================================
# 3D ARCHITECTURAL & ORGANIC GEOMETRY HELPERS (Godot Space, Outward CCW)
# ===========================================================================
def add_tri_g(bm, p0, p1, p2, uv0, uv1, uv2, mat_idx=0):
    verts = [bm.verts.new(gc.g2b(*p)) for p in (p0, p1, p2)]
    f = bm.faces.new(verts)
    f.material_index = mat_idx
    uv_layer = bm.loops.layers.uv.verify()
    for lp, uv in zip(f.loops, (uv0, uv1, uv2)):
        lp[uv_layer].uv = uv
    return f


def add_solid_sloped_slab_z(
    bm,
    x0: float,
    x1: float,
    y_front: float,
    z_front: float,
    y_back: float,
    z_back: float,
    thick: float,
    mat_top: int,
    uv_top,
    mat_trim: int,
    uv_trim,
):
    """Add a 3D watertight sloped slab spanning X:[x0..x1], Z:[z_back..z_front] (z_front > z_back)."""
    # Top 4 corners (Godot space)
    t_fl = (x0, y_front, z_front)
    t_fr = (x1, y_front, z_front)
    t_br = (x1, y_back, z_back)
    t_bl = (x0, y_back, z_back)
    # Bottom 4 corners offset down by thick
    b_fl = (x0, y_front - thick, z_front)
    b_fr = (x1, y_front - thick, z_front)
    b_br = (x1, y_back - thick, z_back)
    b_bl = (x0, y_back - thick, z_back)
    # Top face (+Y/+Z outward)
    gc.bm_add_quad_g(bm, t_fl, t_fr, t_br, t_bl, uv_top, mat_top)
    # Bottom soffit (-Y outward)
    gc.bm_add_quad_g(bm, b_bl, b_br, b_fr, b_fl, uv_trim, mat_trim)
    # Front eave fascia (+Z outward)
    gc.bm_add_quad_g(bm, b_fl, b_fr, t_fr, t_fl, uv_trim, mat_trim)
    # Back fascia (-Z outward)
    gc.bm_add_quad_g(bm, b_br, b_bl, t_bl, t_br, uv_trim, mat_trim)
    # Right side (+X outward)
    gc.bm_add_quad_g(bm, b_fr, b_br, t_br, t_fr, uv_trim, mat_trim)
    # Left side (-X outward)
    gc.bm_add_quad_g(bm, b_bl, b_fl, t_fl, t_bl, uv_trim, mat_trim)


def add_solid_sloped_slab_x(
    bm,
    z0: float,
    z1: float,
    x_low: float,
    y_low: float,
    x_high: float,
    y_high: float,
    thick: float,
    mat_top: int,
    uv_top,
    mat_trim: int,
    uv_trim,
):
    """Add a 3D watertight sloped slab spanning Z:[z0..z1] sloping along X (x_low != x_high)."""
    # Ensure top quad faces +Y outward regardless of whether x_low < x_high or x_low > x_high
    if x_low < x_high:
        # Slopes UP toward +X (left slope facing -X/+Y)
        t_bl = (x_low, y_low, z0)
        t_br = (x_low, y_low, z1)
        t_tr = (x_high, y_high, z1)
        t_tl = (x_high, y_high, z0)
    else:
        # Slopes UP toward -X (right slope facing +X/+Y)
        t_bl = (x_low, y_low, z1)
        t_br = (x_low, y_low, z0)
        t_tr = (x_high, y_high, z0)
        t_tl = (x_high, y_high, z1)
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
    bm,
    cx: float,
    cz: float,
    width: float,
    depth: float,
    y_eave: float,
    ridge_h: float,
    ov_x: float,
    ov_z: float,
    mat_roof: int,
    uv_roof,
    mat_wall: int,
    uv_wall,
    ridge_along: str = "X",
    thick: float = 0.16,
):
    """Build a solid 3D overhanging gable roof with gable wall triangles and ridge beam."""
    hx = width * 0.5
    hz = depth * 0.5
    u0, v0, u1, v1 = uv_wall
    um = 0.5 * (u0 + u1)
    if ridge_along == "X":
        # Front slope (+Z) and Back slope (-Z), ridge runs along X
        x0, x1 = cx - hx - ov_x, cx + hx + ov_x
        add_solid_sloped_slab_z(
            bm, x0, x1, y_eave, cz + hz + ov_z, y_eave + ridge_h, cz, thick, mat_roof, uv_roof, mat_wall, uv_wall
        )
        # Back slope (-Z): slopes down toward -Z
        # Build explicitly so UV v0 is at back eave and v1 at ridge, outward normal -Z/+Y
        tb_fl = (x1, y_eave, cz - hz - ov_z)
        tb_fr = (x0, y_eave, cz - hz - ov_z)
        tb_br = (x0, y_eave + ridge_h, cz)
        tb_bl = (x1, y_eave + ridge_h, cz)
        bb_fl = (tb_fl[0], tb_fl[1] - thick, tb_fl[2])
        bb_fr = (tb_fr[0], tb_fr[1] - thick, tb_fr[2])
        bb_br = (tb_br[0], tb_br[1] - thick, tb_br[2])
        bb_bl = (tb_bl[0], tb_bl[1] - thick, tb_bl[2])
        gc.bm_add_quad_g(bm, tb_fl, tb_fr, tb_br, tb_bl, uv_roof, mat_roof)
        gc.bm_add_quad_g(bm, bb_bl, bb_br, bb_fr, bb_fl, uv_wall, mat_wall)
        gc.bm_add_quad_g(bm, bb_fl, bb_fr, tb_fr, tb_fl, uv_wall, mat_wall)
        gc.bm_add_quad_g(bm, bb_fr, bb_br, tb_br, tb_fr, uv_wall, mat_wall)
        gc.bm_add_quad_g(bm, bb_bl, bb_fl, tb_fl, tb_bl, uv_wall, mat_wall)
        # Side gable wall triangles (seated flush at wall perimeter +-hx)
        xr, xl = cx + hx, cx - hx
        add_tri_g(
            bm, (xr, y_eave - 0.05, cz + hz), (xr, y_eave - 0.05, cz - hz), (xr, y_eave + ridge_h - 0.05, cz),
            (u0, v0), (u1, v0), (um, v1), mat_wall,
        )
        add_tri_g(
            bm, (xl, y_eave - 0.05, cz - hz), (xl, y_eave - 0.05, cz + hz), (xl, y_eave + ridge_h - 0.05, cz),
            (u0, v0), (u1, v0), (um, v1), mat_wall,
        )
        # Raised ridge cap beam
        gc.bm_add_box_uv_g(
            bm, (cx, y_eave + ridge_h + 0.08, cz), (width + 2.0 * ov_x + 0.06, 0.18, 0.24), mat_roof, uv_roof
        )
    else:
        # Left (-X) and Right (+X) slopes, ridge runs along Z
        z0, z1 = cz - hz - ov_z, cz + hz + ov_z
        add_solid_sloped_slab_x(
            bm, z0, z1, cx - hx - ov_x, y_eave, cx, y_eave + ridge_h, thick, mat_roof, uv_roof, mat_wall, uv_wall
        )
        add_solid_sloped_slab_x(
            bm, z0, z1, cx + hx + ov_x, y_eave, cx, y_eave + ridge_h, thick, mat_roof, uv_roof, mat_wall, uv_wall
        )
        # Front (+Z) and Back (-Z) gable triangles
        zf, zb = cz + hz, cz - hz
        add_tri_g(
            bm, (cx - hx, y_eave - 0.05, zf), (cx + hx, y_eave - 0.05, zf), (cx, y_eave + ridge_h - 0.05, zf),
            (u0, v0), (u1, v0), (um, v1), mat_wall,
        )
        add_tri_g(
            bm, (cx + hx, y_eave - 0.05, zb), (cx - hx, y_eave - 0.05, zb), (cx, y_eave + ridge_h - 0.05, zb),
            (u0, v0), (u1, v0), (um, v1), mat_wall,
        )
        # Raised ridge cap beam
        gc.bm_add_box_uv_g(
            bm, (cx, y_eave + ridge_h + 0.08, cz), (0.24, 0.18, depth + 2.0 * ov_z + 0.06), mat_roof, uv_roof
        )


def add_hip_roof(
    bm,
    cx: float,
    cz: float,
    width: float,
    depth: float,
    y_eave: float,
    ridge_h: float,
    ov: float,
    mat_roof: int,
    uv_roof,
    mat_trim: int,
    uv_trim,
):
    """Build an authentic 4-slope hipped Vietnamese clay-tile roof with overhanging soffit & ridge."""
    hx = width * 0.5 + ov
    hz = depth * 0.5 + ov
    ridge_half_x = max(0.35, hx - hz * 0.65)
    y_top = y_eave + ridge_h
    u0, v0, u1, v1 = uv_roof
    um = 0.5 * (u0 + u1)
    # Eave fascia box (gives clean solid overhang soffit & eaves edge!)
    gc.bm_add_box_uv_g(bm, (cx, y_eave - 0.10, cz), (hx * 2.0, 0.20, hz * 2.0), mat_trim, uv_trim, skip_top=True)
    # 4 corner eave points
    fl = (cx - hx, y_eave, cz + hz)
    fr = (cx + hx, y_eave, cz + hz)
    br = (cx + hx, y_eave, cz - hz)
    bl = (cx - hx, y_eave, cz - hz)
    rl = (cx - ridge_half_x, y_top, cz)
    rr = (cx + ridge_half_x, y_top, cz)
    # Front slope (+Z/+Y)
    gc.bm_add_quad_g(bm, fl, fr, rr, rl, uv_roof, mat_roof)
    # Back slope (-Z/+Y)
    gc.bm_add_quad_g(bm, br, bl, rl, rr, uv_roof, mat_roof)
    # Right hip triangle (+X/+Y)
    add_tri_g(bm, fr, br, rr, (u0, v0), (u1, v0), (um, v1), mat_roof)
    # Left hip triangle (-X/+Y)
    add_tri_g(bm, bl, fl, rl, (u0, v0), (u1, v0), (um, v1), mat_roof)
    # Raised ridge cap
    gc.bm_add_box_uv_g(bm, (cx, y_top + 0.06, cz), (ridge_half_x * 2.0 + 0.20, 0.14, 0.20), mat_roof, uv_roof)


def add_recessed_bay_front(
    bm,
    cx: float,
    y0: float,
    y1: float,
    z_face: float,
    bay_w: float,
    recess_d: float,
    mat_jamb: int,
    uv_jamb,
    mat_panel: int,
    uv_panel,
    add_eyebrow: bool = True,
):
    """Add a 3D recessed window/door alcove on a +Z wall with side jambs, sill, header & panel."""
    x0, x1 = cx - bay_w * 0.5, cx + bay_w * 0.5
    z_in = z_face - recess_d
    # Recessed photographic window/door/shutter quad facing +Z
    gc.bm_add_quad_g(bm, (x0, y0, z_in), (x1, y0, z_in), (x1, y1, z_in), (x0, y1, z_in), uv_panel, mat_panel)
    # Left reveal (+X facing inside alcove)
    gc.bm_add_quad_g(bm, (x0, y0, z_face), (x0, y0, z_in), (x0, y1, z_in), (x0, y1, z_face), uv_jamb, mat_jamb)
    # Right reveal (-X facing inside alcove)
    gc.bm_add_quad_g(bm, (x1, y0, z_in), (x1, y0, z_face), (x1, y1, z_face), (x1, y1, z_in), uv_jamb, mat_jamb)
    # Top soffit reveal (-Y facing down)
    gc.bm_add_quad_g(bm, (x0, y1, z_in), (x1, y1, z_in), (x1, y1, z_face), (x0, y1, z_face), uv_jamb, mat_jamb)
    # Bottom sill reveal (+Y facing up)
    gc.bm_add_quad_g(bm, (x0, y0, z_face), (x1, y0, z_face), (x1, y0, z_in), (x0, y0, z_in), uv_jamb, mat_jamb)
    if add_eyebrow:
        # Projecting concrete rain hood eyebrow & windowsill lip
        gc.bm_add_box_uv_g(
            bm, (cx, y1 + 0.06, z_face + 0.16), (bay_w + 0.34, 0.12, 0.36), mat_jamb, uv_jamb
        )
        gc.bm_add_box_uv_g(
            bm, (cx, y0 - 0.04, z_face + 0.06), (bay_w + 0.18, 0.08, 0.16), mat_jamb, uv_jamb
        )


def add_balcony_3d(
    bm,
    cx: float,
    y_floor: float,
    z_wall: float,
    width: float,
    depth: float,
    rail_h: float,
    mat_slab: int,
    uv_slab,
    mat_rail: int,
    uv_rail,
    n_pickets: int = 7,
    solid_parapet: bool = False,
):
    """Add a protruding 3D concrete balcony slab (0.9-1.2m) with real 3D posts & railings."""
    slab_t = 0.18
    zc = z_wall + depth * 0.5
    zf = z_wall + depth
    x0, x1 = cx - width * 0.5, cx + width * 0.5
    # Protruding concrete floor slab + bottom fascia lip
    gc.bm_add_box_uv_g(bm, (cx, y_floor - slab_t * 0.5, zc), (width, slab_t, depth), mat_slab, uv_slab)
    gc.bm_add_box_uv_g(bm, (cx, y_floor - slab_t - 0.04, zf - 0.05), (width + 0.06, 0.08, 0.10), mat_slab, uv_slab)

    if solid_parapet:
        # Modern half-solid concrete planter wall + top rail
        ph = rail_h * 0.72
        gc.bm_add_box_uv_g(bm, (cx, y_floor + ph * 0.5, zf - 0.07), (width, ph, 0.14), mat_slab, uv_slab)
        gc.bm_add_box_uv_g(bm, (x0 + 0.07, y_floor + ph * 0.5, zc), (0.14, ph, depth), mat_slab, uv_slab)
        gc.bm_add_box_uv_g(bm, (x1 - 0.07, y_floor + ph * 0.5, zc), (0.14, ph, depth), mat_slab, uv_slab)
        # Top steel handrail above parapet
        gc.bm_add_box_uv_g(bm, (cx, y_floor + rail_h, zf - 0.07), (width + 0.02, 0.05, 0.06), mat_rail, uv_rail)
        for px in (x0 + 0.07, cx, x1 - 0.07):
            gc.bm_add_box_uv_g(bm, (px, y_floor + (ph + rail_h) * 0.5, zf - 0.07), (0.045, rail_h - ph, 0.045), mat_rail, uv_rail)
    else:
        # Authentic Vietnamese wrought-iron / dark steel balcony railing!
        r_z = zf - 0.06
        # Top & bottom horizontal bars
        gc.bm_add_box_uv_g(bm, (cx, y_floor + rail_h, r_z), (width, 0.055, 0.055), mat_rail, uv_rail)
        gc.bm_add_box_uv_g(bm, (cx, y_floor + 0.12, r_z), (width, 0.045, 0.045), mat_rail, uv_rail)
        # Side return handrails
        for sx in (x0 + 0.04, x1 - 0.04):
            gc.bm_add_box_uv_g(bm, (sx, y_floor + rail_h, zc), (0.05, 0.055, depth), mat_rail, uv_rail)
            gc.bm_add_box_uv_g(bm, (sx, y_floor + 0.12, zc), (0.045, 0.045, depth), mat_rail, uv_rail)
        # Vertical balusters along front
        for i in range(n_pickets):
            frac = i / max(1, n_pickets - 1)
            px = x0 + 0.05 + (width - 0.10) * frac
            w_p = 0.055 if i in (0, n_pickets - 1) else 0.032
            gc.bm_add_box_uv_g(bm, (px, y_floor + rail_h * 0.5, r_z), (w_p, rail_h, w_p), mat_rail, uv_rail)
        # Side mid-balusters
        for sx in (x0 + 0.04, x1 - 0.04):
            gc.bm_add_box_uv_g(bm, (sx, y_floor + rail_h * 0.5, zc), (0.035, rail_h, 0.035), mat_rail, uv_rail)


def add_inox_water_tank(bm, cx: float, y_base: float, cz: float, mat_idx: int, uv_tank, uv_frame):
    """Add iconic Vietnamese rooftop horizontal stainless Inox water tank on 4-legged steel frame."""
    # Steel cradle legs (Y = y_base .. y_base + 0.58)
    for lx in (-0.42, 0.42):
        for lz in (-0.28, 0.28):
            gc.bm_add_box_uv_g(bm, (cx + lx, y_base + 0.28, cz + lz), (0.05, 0.56, 0.05), mat_idx, uv_frame, skip_bottom=True)
    # Crossbars
    gc.bm_add_box_uv_g(bm, (cx, y_base + 0.54, cz - 0.28), (0.90, 0.05, 0.05), mat_idx, uv_frame)
    gc.bm_add_box_uv_g(bm, (cx, y_base + 0.54, cz + 0.28), (0.90, 0.05, 0.05), mat_idx, uv_frame)
    # Horizontal stainless cylinder (axis X, r=0.40m, L=1.42m)
    gc.bm_add_cyl_uv_g(bm, (cx, y_base + 0.90, cz), 0.40, 0.40, 1.42, axis_g="X", segs=10, mat_idx=mat_idx, uv_box=uv_tank)
    # Top inspection hatch cap
    gc.bm_add_cyl_uv_g(bm, (cx, y_base + 1.33, cz), 0.14, 0.14, 0.08, axis_g="Y", segs=8, mat_idx=mat_idx, uv_box=uv_tank)


def add_ac_outdoor_unit(bm, cx: float, y_bot: float, cz: float, mat_body: int, uv_body, mat_grille: int, uv_grille, face_axis: str = "+Z"):
    """Add a realistic 3D wall-mounted AC outdoor compressor unit with L-brackets."""
    if face_axis in ("+Z", "-Z"):
        w, h, d = 0.78, 0.54, 0.30
        gc.bm_add_box_uv_g(
            bm, (cx, y_bot + h * 0.5, cz), (w, h, d), mat_body,
            uv_front=uv_grille if face_axis == "+Z" else uv_body,
            uv_back=uv_grille if face_axis == "-Z" else uv_body,
            uv_left=uv_body, uv_right=uv_body, uv_top=uv_body, uv_bottom=uv_body,
        )
        # Bracket shelf under unit
        gc.bm_add_box_uv_g(bm, (cx, y_bot - 0.03, cz), (w + 0.06, 0.05, d + 0.04), mat_body, uv_body)
    else:
        w, h, d = 0.30, 0.54, 0.78
        gc.bm_add_box_uv_g(
            bm, (cx, y_bot + h * 0.5, cz), (w, h, d), mat_body,
            uv_front=uv_body, uv_back=uv_body,
            uv_left=uv_grille if face_axis == "-X" else uv_body,
            uv_right=uv_grille if face_axis == "+X" else uv_body,
            uv_top=uv_body, uv_bottom=uv_body,
        )
        gc.bm_add_box_uv_g(bm, (cx, y_bot - 0.03, cz), (w + 0.04, 0.05, d + 0.06), mat_body, uv_body)


def add_sign_panel_double(
    bm,
    cx: float,
    cy: float,
    cz: float,
    width: float,
    height: float,
    depth: float,
    mat_sign: int,
    uv_sign,
    uv_edge,
    axis: str = "Z",
    double_faced: bool = True,
):
    """Add a crisp 3D framed signboard where both sides read forward left-to-right."""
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


def add_domed_leaf_cluster(bm, center_g, radius_w: float, radius_h: float, yaw_deg: float, tilt_deg: float, mat_idx: int, uv_box):
    """Build a 3D cupped/domed volumetric leaf bouquet (4 bent quads = 8 tris) - ZERO flat cards!"""
    cx, cy, cz = center_g
    yaw = math.radians(yaw_deg)
    tilt = math.radians(tilt_deg)
    rot_m = Matrix.Rotation(yaw, 3, "Y") @ Matrix.Rotation(tilt, 3, "X")
    u0, v0, u1, v1 = uv_box
    um, vm = 0.5 * (u0 + u1), 0.5 * (v0 + v1)

    # Create two intersecting arched 2-quad canopies (X-arch and Z-arch) for 360-degree volumetric depth
    for arch_ang in (0.0, 90.0):
        ar = rot_m @ Matrix.Rotation(math.radians(arch_ang), 3, "Y")
        # 6 points: left-low, mid-high, right-low along top & bottom edges with slight cup droop
        pts_local = [
            Vector((-radius_w, -radius_h * 0.55, -radius_w * 0.18)),  # 0 BL
            Vector((0.0, -radius_h * 0.30, radius_w * 0.14)),         # 1 BM (cupped out)
            Vector((radius_w, -radius_h * 0.55, -radius_w * 0.18)),   # 2 BR
            Vector((-radius_w * 0.90, radius_h * 0.45, -radius_w * 0.12)),  # 3 TL
            Vector((0.0, radius_h * 0.72, radius_w * 0.18)),          # 4 TM (domed peak)
            Vector((radius_w * 0.90, radius_h * 0.45, -radius_w * 0.12)),   # 5 TR
        ]
        pts_w = [(cx + (ar @ p).x, cy + (ar @ p).y, cz + (ar @ p).z) for p in pts_local]
        gc.bm_add_quad_g(bm, pts_w[0], pts_w[1], pts_w[4], pts_w[3], (u0, v0, um, v1), mat_idx)
        gc.bm_add_quad_g(bm, pts_w[1], pts_w[2], pts_w[5], pts_w[4], (um, v0, u1, v1), mat_idx)


def add_palm_frond_ribbon(bm, origin_g, yaw_deg: float, pitch_up_deg: float, length_m: float, width_m: float, droop_m: float, mat_idx: int, uv_box):
    """Build a gracefully arching 3D palm frond with 4 longitudinal segments & V-folded cross-section."""
    ox, oy, oz = origin_g
    yaw = math.radians(yaw_deg)
    pitch = math.radians(pitch_up_deg)
    fwd = Vector((math.sin(yaw), 0.0, math.cos(yaw)))
    side = Vector((math.cos(yaw), 0.0, -math.sin(yaw)))
    u0, v0, u1, v1 = uv_box
    um = 0.5 * (u0 + u1)

    n_seg = 4
    rows = []
    for i in range(n_seg + 1):
        t = i / n_seg
        dist = length_m * t
        # Parabolic arch: rises at base, droops naturally toward tip
        y_off = math.sin(pitch) * dist - droop_m * (t * t)
        w_cur = width_m * (0.35 + 0.85 * math.sin(math.pi * min(0.95, t * 0.88 + 0.10)))
        v_dip = 0.12 * w_cur
        center = Vector((ox, oy, oz)) + fwd * (dist * math.cos(pitch * 0.65)) + Vector((0.0, y_off, 0.0))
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
# A. 7 HERO LANDMARKS (assets/world_vn/landmarks/)
# ===========================================================================

def build_01_hero_bxmd_moi_terminal():
    """1. hero_bxmd_moi_terminal.glb (W~76m, H~15m, D~24m, <= 8000 tris, canopy_clear >= 5.80m)."""
    gc.clear_scene_safely()
    m_tr = make_mat_transit_arch()     # 0
    m_roof = make_mat_materials_roof()  # 1
    m_sign = make_mat_signs_props(True) # 2
    m_led = make_mat_lamp_emissive()    # 3
    bm = bmesh.new()

    # Ground boarding sidewalk apron plinth strictly Z in [-12.0..+3.10] (driveway Z>3.20 100% open!)
    gc.bm_add_box_uv_g(bm, (0.0, 0.12, -4.45), (75.2, 0.24, 15.1), 1, UV_MAT_CONCRETE, skip_bottom=True)

    # Main 2-story terminal hall recessed curtain glass core (X: -36.5..+36.5, Z: -11.5..+2.0, Y: 0.24..11.4)
    gc.bm_add_box_uv_g(
        bm, (0.0, 5.82, -4.75), (73.0, 11.16, 13.5), 0,
        uv_front=UV_TR_CURTAIN_GLASS, uv_back=UV_TR_CURTAIN_GLASS,
        uv_left=UV_TR_CURTAIN_GLASS, uv_right=UV_TR_CURTAIN_GLASS,
        uv_top=UV_TR_WHITE_ALU, skip_bottom=True,
    )
    # Recessed lower & upper architectural framing along front (+Z = 2.0..2.65)
    # Horizontal white Alu spandrel belt beam between Floor 1 & Floor 2 (Y = 5.95..6.75)
    gc.bm_add_box_uv_g(bm, (0.0, 6.35, 2.38), (74.6, 0.80, 0.85), 0, UV_TR_WHITE_ALU)
    gc.bm_add_box_uv_g(bm, (0.0, 6.35, -11.65), (74.6, 0.80, 0.55), 0, UV_TR_WHITE_ALU)

    # Tall square pure-white Alu structural pilasters along front (Z = +2.45 <= 3.0m!) & rear
    for ix in range(-6, 7):
        px = ix * 6.0
        # Front square column (Z = 2.15..2.85 -> strictly <= 3.0m, zero apron obstruction!)
        gc.bm_add_box_uv_g(bm, (px, 5.82, 2.50), (0.68, 11.16, 0.72), 0, UV_TR_WHITE_ALU, skip_bottom=True)
        # Rear structural column
        gc.bm_add_box_uv_g(bm, (px, 5.82, -11.65), (0.62, 11.16, 0.56), 0, UV_TR_WHITE_ALU, skip_bottom=True)

    # Projecting side architectural white-Alu vertical sun-shading fins (-X & +X ends)
    for sx in (-36.8, 36.8):
        for iz in (-10.5, -7.0, -3.5, 0.0, 2.0):
            gc.bm_add_box_uv_g(bm, (sx, 5.82, iz), (0.75, 11.16, 0.52), 0, UV_TR_WHITE_ALU, skip_bottom=True)

    # 3 Ground-floor recessed main entrance portals with blue Alu canopy headers (Z = 2.05..2.95)
    for ex in (-21.0, 0.0, 21.0):
        gc.bm_add_box_uv_g(bm, (ex, 4.35, 2.55), (8.2, 0.42, 0.90), 0, UV_TR_METRO_BLUE)
        gc.bm_add_box_uv_g(bm, (ex - 3.9, 2.18, 2.55), (0.36, 3.92, 0.65), 0, UV_TR_WHITE_ALU, skip_bottom=True)
        gc.bm_add_box_uv_g(bm, (ex + 3.9, 2.18, 2.55), (0.36, 3.92, 0.65), 0, UV_TR_WHITE_ALU, skip_bottom=True)

    # Monumental cantilevered Pure-White Composite Alu Upper Roof Fascia (W=76.0m, Y=11.4..14.8m, Z=-12.2..+4.2)
    gc.bm_add_box_uv_g(bm, (0.0, 13.10, -4.00), (76.0, 3.40, 16.4), 0, UV_TR_WHITE_ALU)
    # Chamfered top coping trim & cobalt-blue architectural accent stripe
    gc.bm_add_box_uv_g(bm, (0.0, 14.90, -4.00), (76.4, 0.24, 16.8), 0, UV_TR_WHITE_ALU)
    gc.bm_add_box_uv_g(bm, (0.0, 11.45, 4.25), (76.0, 0.22, 0.16), 0, UV_TR_METRO_BLUE)

    # Iconic bold royal-blue "BEN XE MIEN DONG MOI" fascia sign on front (+Z = +4.28m, Y = 11.75..14.65m)
    add_sign_panel_double(bm, 0.0, 13.20, 4.28, 44.0, 2.85, 0.18, 2, UV_SIGN_BXMD, UV_SIGN_SW_WHITE, "Z", False)
    # Rear terminal sign so approaching from back also reads cleanly
    add_sign_panel_double(bm, 0.0, 13.20, -12.28, 32.0, 2.40, 0.18, 2, UV_SIGN_BXMD, UV_SIGN_SW_WHITE, "Z", True)

    # Sweeping cantilevered dark-steel/glass drop-off canopy projecting over boarding apron!
    # Strictly Z in [+2.4..+11.9], bottom soffit Y = 6.02m >= 5.80m EVERYWHERE!
    # Outer perimeter dark steel fascia frame (Y = 6.05..6.85m)
    gc.bm_add_box_uv_g(bm, (0.0, 6.45, 11.65), (68.0, 0.78, 0.50), 0, UV_TR_METRO_BLUE)
    gc.bm_add_box_uv_g(bm, (-33.8, 6.45, 7.15), (0.45, 0.76, 9.50), 0, UV_TR_METRO_BLUE)
    gc.bm_add_box_uv_g(bm, (33.8, 6.45, 7.15), (0.45, 0.76, 9.50), 0, UV_TR_METRO_BLUE)
    # Slightly sloped translucent-look dark glass/white Alu canopy roof deck (Y_front=6.78 -> Y_back=7.18)
    add_solid_sloped_slab_z(bm, -33.6, 33.6, 6.82, 11.55, 7.20, 2.45, 0.18, 0, UV_TR_CURTAIN_GLASS, 0, UV_TR_WHITE_ALU)

    # Exposed 3D steel cantilever truss ribs & diagonal suspension tie-rods (strictly Y >= 6.00m!)
    for ix in range(-5, 6):
        rx = ix * 6.0
        # Horizontal lower rib beam (Y = 6.02..6.32)
        gc.bm_add_box_uv_g(bm, (rx, 6.18, 7.10), (0.28, 0.30, 9.20), 1, UV_MAT_ZINC_CORR)
        # Diagonal tension tie-rod from upper fascia (Z=4.1, Y=11.45) to outer canopy tip (Z=10.8, Y=6.88)
        gc.bm_add_beam_g(bm, (rx, 11.45, 4.10), (rx, 6.88, 10.80), 0.14, 1, UV_MAT_ZINC_CORR)

    # Overhead warm-white LED soffit strip lights under canopy (Y = 6.00m, zero apron intrusion!)
    for sx in (-24.0, -12.0, 0.0, 12.0, 24.0):
        gc.bm_add_box_uv_g(bm, (sx, 6.02, 7.50), (6.5, 0.06, 0.36), 3, (0.0, 0.0, 1.0, 1.0))

    # Hanging orange departure gate boards ("CUA 1-8: DA LAT - NHA TRANG", bottom Y = 6.02m >= 5.80m!)
    for gx in (-18.0, 0.0, 18.0):
        add_sign_panel_double(bm, gx, 6.46, 11.96, 6.6, 0.84, 0.14, 2, UV_SIGN_GATES18, UV_SIGN_SW_ORANGE, "Z", False)

    # Rooftop mechanical penthouses & HVAC chillers (total H ~ 15.6m)
    gc.bm_add_box_uv_g(bm, (-18.0, 15.32, -5.5), (14.0, 0.90, 6.2), 1, UV_MAT_ZINC_CORR, skip_bottom=True)
    gc.bm_add_box_uv_g(bm, (18.0, 15.32, -5.5), (14.0, 0.90, 6.2), 1, UV_MAT_ZINC_CORR, skip_bottom=True)
    for hx in (-4.0, 0.0, 4.0):
        gc.bm_add_box_uv_g(bm, (hx, 15.22, -6.0), (2.4, 0.72, 2.2), 0, UV_TR_METRO_LOUVER, skip_bottom=True)

    return gc.export_world_glb(
        "Hero_BXMD_Moi_Terminal", bm, [m_tr, m_roof, m_sign, m_led],
        os.path.join(LANDMARKS_DIR, "hero_bxmd_moi_terminal.glb"),
        orm_mat_map=ORM_MAP,
    )


def build_02_hero_bxmd_gate():
    """2. hero_bxmd_gate.glb (W~22m, H~8.8m, <= 2200 tris, clear_W >= 14.0m, clear_H >= 6.40m)."""
    gc.clear_scene_safely()
    m_tr = make_mat_transit_arch()
    m_roof = make_mat_materials_roof()
    m_sign = make_mat_signs_props(True)
    m_led = make_mat_lamp_emissive()
    bm = bmesh.new()

    # Twin modern security & ticket guardhouses strictly outside |X| >= 7.50m (clear_W = 15.0m >= 14.0m!)
    for side in (-1.0, 1.0):
        gx = side * 9.35
        # Concrete curb island base (inner edge at |X| = 7.45m)
        gc.bm_add_box_uv_g(bm, (gx, 0.12, 0.0), (3.80, 0.24, 5.20), 1, UV_MAT_CONCRETE, skip_bottom=True)
        # Guardhouse lower white-Alu wall + recessed glass booth windows
        gc.bm_add_box_uv_g(bm, (gx, 0.85, 0.0), (2.80, 1.24, 4.20), 0, UV_TR_WHITE_ALU, skip_bottom=True)
        gc.bm_add_box_uv_g(bm, (gx, 2.35, 0.0), (2.68, 1.76, 4.04), 0, UV_TR_CURTAIN_GLASS)
        # Guardhouse cantilevered blue/white mini-canopy roof (inner edge |X| = 7.55m)
        gc.bm_add_box_uv_g(bm, (gx, 3.45, 0.0), (3.60, 0.44, 4.90), 0, UV_TR_WHITE_ALU)
        gc.bm_add_box_uv_g(bm, (gx, 3.68, 0.0), (3.66, 0.14, 4.96), 0, UV_TR_METRO_BLUE)

        # Twin main vertical portal steel-and-Alu towers at X = +-8.05m (inner face at |X| = 7.55m!)
        tx = side * 8.05
        gc.bm_add_box_uv_g(bm, (tx, 4.35, 0.0), (0.98, 8.70, 1.35), 0, UV_TR_WHITE_ALU, skip_bottom=True)
        gc.bm_add_box_uv_g(bm, (tx + side * 0.52, 4.35, 0.0), (0.20, 8.70, 0.80), 0, UV_TR_METRO_BLUE, skip_bottom=True)

        # Raised automatic boom-barrier motor housing tucked cleanly beside guardhouse (|X| >= 7.52m)
        bx = side * 7.68
        gc.bm_add_box_uv_g(bm, (bx, 0.65, 1.95), (0.32, 1.05, 0.36), 2, UV_SIGN_SW_ORANGE, skip_bottom=True)
        # Raised open boom arm pointing nearly vertically up along tower (stays strictly |X| >= 7.55m!)
        gc.bm_add_box_uv_g(bm, (bx + side * 0.06, 2.85, 1.95), (0.09, 3.60, 0.09), 2, UV_SIGN_ROADWORK)

    # Sweeping overhead double-chord arch portal canopy spanning X: -11.0..+11.0 (bottom strictly Y = 6.55m >= 6.40m!)
    gc.bm_add_box_uv_g(bm, (0.0, 7.62, 0.0), (22.0, 2.14, 2.10), 0, UV_TR_WHITE_ALU)
    # Chamfered top cobalt-blue roof crown rising to Y = 8.85m
    gc.bm_add_box_uv_g(bm, (0.0, 8.76, 0.0), (22.4, 0.22, 2.35), 0, UV_TR_METRO_BLUE)
    # Exposed structural diagonal knee braces tucked inside |X| = 7.05..7.65m above Y = 6.45m
    for side in (-1.0, 1.0):
        gc.bm_add_beam_g(bm, (side * 7.55, 6.48, 0.0), (side * 5.80, 6.80, 0.0), 0.22, 0, UV_TR_METRO_BLUE)

    # Double-sided backlit "CONG BEN XE MIEN DONG MOI" gate banner (+Z and -Z reading forward!)
    add_sign_panel_double(bm, 0.0, 7.62, 1.12, 15.2, 1.66, 0.14, 2, UV_SIGN_BXMD_GATE, UV_SIGN_SW_BLUE, "Z", False)
    add_sign_panel_double(bm, 0.0, 7.62, -1.12, 15.2, 1.66, 0.14, 2, UV_SIGN_BXMD_GATE, UV_SIGN_SW_BLUE, "Z", True)

    # Warm-white LED downlights under portal soffit (Y = 6.52m >= 6.40m!)
    for lx in (-4.8, 0.0, 4.8):
        gc.bm_add_box_uv_g(bm, (lx, 6.53, 0.0), (2.2, 0.06, 0.40), 3, (0.0, 0.0, 1.0, 1.0))

    return gc.export_world_glb(
        "Hero_BXMD_Gate", bm, [m_tr, m_roof, m_sign, m_led],
        os.path.join(LANDMARKS_DIR, "hero_bxmd_gate.glb"),
        orm_mat_map=ORM_MAP,
    )


def build_03_hero_metro_suoi_tien():
    """3. hero_metro_suoi_tien.glb (W~22m, H~16.5m, D~88m, <= 7000 tris — HCMC Metro Line 1 Station)."""
    gc.clear_scene_safely()
    m_tr = make_mat_transit_arch()
    m_roof = make_mat_materials_roof()
    m_sign = make_mat_signs_props(True)
    m_led = make_mat_lamp_emissive()
    bm = bmesh.new()

    # 1. Ground-level green corrugated construction/campus perimeter plinth (matches step_67!)
    # Runs Y = 0..2.75m around pier base footprint (X: -9.8..+9.8, Z: -41.5..+41.5)
    gc.bm_add_box_uv_g(
        bm, (0.0, 1.38, 0.0), (19.6, 2.76, 83.0), 1,
        uv_front=UV_MAT_GREEN_CORR, uv_back=UV_MAT_GREEN_CORR,
        uv_left=UV_MAT_GREEN_CORR, uv_right=UV_MAT_GREEN_CORR,
        uv_top=UV_MAT_CONCRETE, skip_bottom=True,
    )
    # 5 Monumental chamfered concrete hammerhead piers along Z = -34, -17, 0, +17, +34m
    for pz in (-34.0, -17.0, 0.0, 17.0, 34.0):
        gc.bm_add_box_uv_g(bm, (0.0, 4.95, pz), (3.4, 4.80, 2.2), 1, UV_MAT_CONCRETE, skip_bottom=True)
        # Flared concrete crosshead hammerhead beam supporting concourse deck
        gc.bm_add_box_uv_g(bm, (0.0, 7.05, pz), (16.4, 1.25, 2.4), 1, UV_MAT_CONCRETE)

    # 2. Elevated Concourse & Platform Concrete Slab Deck (Y = 7.45..8.85m, W = 19.8m, D = 85.0m)
    gc.bm_add_box_uv_g(bm, (0.0, 8.15, 0.0), (19.8, 1.40, 85.0), 1, UV_MAT_CONCRETE)
    # Lower horizontal cobalt-blue Alu architectural fascia skirt (Y = 8.45..9.35m)
    gc.bm_add_box_uv_g(bm, (0.0, 8.90, 0.0), (20.4, 0.90, 85.4), 0, UV_TR_METRO_BLUE)

    # 3. Recessed Silver Perforated-Metal Ventilation Louver Walls (Y = 9.35..13.55m, W = 19.4m, D = 84.0m)
    gc.bm_add_box_uv_g(
        bm, (0.0, 11.45, 0.0), (19.4, 4.20, 84.0), 0,
        uv_front=UV_TR_CURTAIN_GLASS, uv_back=UV_TR_CURTAIN_GLASS,
        uv_left=UV_TR_METRO_LOUVER, uv_right=UV_TR_METRO_LOUVER,
        uv_top=UV_TR_WHITE_ALU, skip_bottom=True,
    )
    # Clerestory glazed ribbon band along upper platform level (Y = 12.85..13.65m)
    gc.bm_add_box_uv_g(bm, (0.0, 13.25, 0.0), (19.65, 0.78, 83.6), 0, UV_TR_CURTAIN_GLASS)

    # Protruding Cobalt-Blue Alu Structural Ribs & Vertical Downpipes along BOTH flanks (+X & -X, step_67!)
    rib_zs = [-41.6 + i * 6.933 for i in range(13)]
    for rz in rib_zs:
        for sx in (-10.05, 10.05):
            # Bold vertical cobalt-blue Alu structural column rib (projecting 0.65m proud of louver screen!)
            gc.bm_add_box_uv_g(bm, (sx, 11.45, rz), (0.85, 5.15, 1.15), 0, UV_TR_METRO_BLUE)
            # Signature vertical navy-blue rainwater downpipe beside alternate ribs
            if abs(rz) < 38.0:
                gc.bm_add_cyl_uv_g(bm, (sx + (0.48 if sx > 0 else -0.48), 8.20, rz + 0.72), 0.11, 0.11, 11.0, axis_g="Y", segs=6, mat_idx=0, uv_box=UV_TR_METRO_BLUE)
    # Upper horizontal cobalt-blue Alu eave beam (Y = 13.65..14.15m)
    gc.bm_add_box_uv_g(bm, (0.0, 13.90, 0.0), (20.6, 0.55, 85.8), 0, UV_TR_METRO_BLUE)

    # 4. Sweeping Curved White-Alu Space-Frame Arch Roof Canopy (W = 22.4m, D = 88.0m, Y = 14.0..16.5m)
    # Built as a genuine 6-segment arched curved vault spanning X: -11.2..+11.2!
    arch_xs = [-11.2, -7.8, -3.8, 0.0, 3.8, 7.8, 11.2]
    arch_ys = [14.05, 15.25, 16.10, 16.45, 16.10, 15.25, 14.05]
    for i in range(len(arch_xs) - 1):
        add_solid_sloped_slab_x(
            bm, -44.0, 44.0,
            arch_xs[i], arch_ys[i], arch_xs[i + 1], arch_ys[i + 1],
            0.28, 0, UV_TR_WHITE_ALU, 0, UV_TR_METRO_LOUVER,
        )
    # Exposed curved steel space-frame transverse ribs beneath arch canopy every 11m
    for rz in (-38.5, -27.5, -16.5, -5.5, 5.5, 16.5, 27.5, 38.5):
        for i in range(len(arch_xs) - 1):
            gc.bm_add_beam_g(
                bm, (arch_xs[i], arch_ys[i] - 0.35, rz), (arch_xs[i + 1], arch_ys[i + 1] - 0.35, rz),
                0.24, 1, UV_MAT_ZINC_CORR,
            )

    # 5. Covered Side Pedestrian Access Walkway Canopy on -X (roadside face) & +Z approach
    # Side stair/escalator glass box at X = -10.8m, Z = -6..+10m
    gc.bm_add_box_uv_g(bm, (-10.6, 4.20, 2.0), (2.2, 8.40, 14.0), 0, UV_TR_CURTAIN_GLASS, skip_bottom=True)
    # Cantilevered white Alu pedestrian entry canopy roof (Y = 4.0..4.35m)
    gc.bm_add_box_uv_g(bm, (-11.1, 4.18, 2.0), (3.4, 0.32, 18.0), 0, UV_TR_WHITE_ALU)
    for cz in (-6.0, 2.0, 10.0):
        gc.bm_add_cyl_uv_g(bm, (-12.2, 2.04, cz), 0.12, 0.12, 4.08, axis_g="Y", segs=8, mat_idx=0, uv_box=UV_TR_METRO_BLUE)

    # 6. Prominent illuminated "M1 GA BEN XE SUOI TIEN" station signboards on BOTH flanks & front +Z!
    add_sign_panel_double(bm, -10.58, 12.10, 0.0, 16.5, 2.80, 0.24, 2, UV_SIGN_METRO, UV_SIGN_SW_BLUE, "X", True)
    add_sign_panel_double(bm, 10.58, 12.10, 0.0, 16.5, 2.80, 0.24, 2, UV_SIGN_METRO, UV_SIGN_SW_BLUE, "X", True)
    add_sign_panel_double(bm, 0.0, 12.40, 42.90, 13.5, 2.40, 0.24, 2, UV_SIGN_METRO, UV_SIGN_SW_BLUE, "Z", False)

    # Subtle glowing platform LED strips inside clerestory
    for lz in (-24.0, 0.0, 24.0):
        gc.bm_add_box_uv_g(bm, (-9.78, 13.10, lz), (0.08, 0.22, 12.0), 3, (0.0, 0.0, 1.0, 1.0))
        gc.bm_add_box_uv_g(bm, (9.78, 13.10, lz), (0.08, 0.22, 12.0), 3, (0.0, 0.0, 1.0, 1.0))

    return gc.export_world_glb(
        "Hero_Metro_SuoiTien", bm, [m_tr, m_roof, m_sign, m_led],
        os.path.join(LANDMARKS_DIR, "hero_metro_suoi_tien.glb"),
        orm_mat_map=ORM_MAP,
    )


def build_04_hero_metro_viaduct_span():
    """4. hero_metro_viaduct_span.glb (L=32.0m along Z, W=10.6m, clear_H>=6.80m, pier base Y=-1.5m, <= 3200 tris)."""
    gc.clear_scene_safely()
    m_roof = make_mat_materials_roof()  # 0
    m_tr = make_mat_transit_arch()      # 1
    bm = bmesh.new()

    # 1. Single central chamfered hammerhead T-pier at Z = 0.0 extending to Y = -1.50m for DEM slope tolerance!
    # Octagonal/chamfered vertical pier shaft (W = 2.4m, D = 1.8m, Y = -1.50..+6.85m)
    pier_pts = [
        (-1.20, 0.65), (-0.95, 0.90), (0.95, 0.90), (1.20, 0.65),
        (1.20, -0.65), (0.95, -0.90), (-0.95, -0.90), (-1.20, -0.65),
    ]
    gc.bm_add_prism_g(bm, pier_pts, -1.50, 6.85, uv_side=UV_MAT_CONCRETE, uv_cap=UV_MAT_CONCRETE, mat_idx=0, cap_bottom=True)

    # Signature weathered green corrugated metal safety fence wrap around pier base (step_33!)
    gc.bm_add_box_uv_g(
        bm, (0.0, 0.40, 0.0), (3.40, 3.80, 2.70), 0,
        uv_front=UV_MAT_GREEN_CORR, uv_back=UV_MAT_GREEN_CORR,
        uv_left=UV_MAT_GREEN_CORR, uv_right=UV_MAT_GREEN_CORR,
        uv_top=UV_MAT_CONCRETE, skip_bottom=True,
    )

    # Flared hammerhead concrete T-pier cap (bottom strictly Y = 6.85m >= 6.80m! Top Y = 7.48m)
    gc.bm_add_box_uv_g(bm, (0.0, 7.18, 0.0), (8.40, 0.64, 2.25), 0, UV_MAT_CONCRETE)
    # Tapered underside haunches connecting shaft to hammerhead tips (strictly Y >= 6.85m outside |X|>=1.3m!)
    for side in (-1.0, 1.0):
        gc.bm_add_beam_g(bm, (side * 1.15, 6.86, 0.0), (side * 4.10, 7.12, 0.0), 0.45, 0, UV_MAT_CONCRETE)

    # Elastomeric bearing pads under twin girders
    for gx in (-2.65, 2.65):
        for gz in (-0.65, 0.65):
            gc.bm_add_box_uv_g(bm, (gx, 7.54, gz), (0.85, 0.14, 0.65), 1, UV_TR_METRO_LOUVER)

    # 2. Twin Prestressed Precast Concrete Trapezoidal Box Girders (Z = -16.0..+16.0, L = 32.0m!)
    # Bottom soffit at Y = 7.60m (clear_H >= 7.60m across open span, >= 6.85m at pier cap!)
    for gx in (-2.65, 2.65):
        # Lower trapezoidal spine box (W = 2.6m, H = 1.40m, Y = 7.60..9.00m)
        gc.bm_add_box_uv_g(bm, (gx, 8.30, 0.0), (2.70, 1.40, 32.0), 0, UV_MAT_CONCRETE)
        # Flared concrete haunch webs on left/right of each girder
        gc.bm_add_box_uv_g(bm, (gx, 8.75, 0.0), (3.85, 0.50, 32.0), 0, UV_MAT_CONCRETE)

    # Continuous cantilevered precast viaduct deck slab (W = 10.60m, Y = 8.95..9.30m, Z = -16.0..+16.0)
    gc.bm_add_box_uv_g(bm, (0.0, 9.125, 0.0), (10.60, 0.35, 32.0), 0, UV_MAT_CONCRETE)
    # Side acoustic concrete parapet curbs (Y = 9.30..10.15m)
    for sx in (-5.08, 5.08):
        gc.bm_add_box_uv_g(bm, (sx, 9.72, 0.0), (0.44, 0.85, 32.0), 0, UV_MAT_CONCRETE)

    # 3. Top Galvanized Steel Safety Railings along both outer parapets (Y = 10.15..10.85m)
    for sx in (-5.12, 5.12):
        gc.bm_add_box_uv_g(bm, (sx, 10.82, 0.0), (0.08, 0.08, 32.0), 0, UV_MAT_ZINC_CORR)
        gc.bm_add_box_uv_g(bm, (sx, 10.48, 0.0), (0.06, 0.06, 32.0), 0, UV_MAT_ZINC_CORR)
        for pz in (-14.0, -10.0, -6.0, -2.0, 2.0, 6.0, 10.0, 14.0):
            gc.bm_add_box_uv_g(bm, (sx, 10.48, pz), (0.08, 0.72, 0.08), 0, UV_MAT_ZINC_CORR)

    # 4. Twin Dark Steel Rail Tracks (4 rails across twin track beds)
    for tx in (-3.35, -1.95, 1.95, 3.35):
        gc.bm_add_box_uv_g(bm, (tx, 9.38, 0.0), (0.14, 0.16, 32.0), 0, UV_MAT_ZINC_CORR)

    # 5. Overhead Electrified Metro Catenary Masts at Z = -8.0m and +8.0m (step_33!)
    for mz in (-8.0, 8.0):
        # Central H-column mast rising cleanly from median curb up to Y = 14.4m
        gc.bm_add_box_uv_g(bm, (0.0, 11.85, mz), (0.26, 5.10, 0.26), 0, UV_MAT_ZINC_CORR)
        # Twin cantilevered cross-arms reaching out over left & right tracks
        gc.bm_add_box_uv_g(bm, (0.0, 13.75, mz), (6.80, 0.16, 0.16), 0, UV_MAT_ZINC_CORR)
        for side in (-1.0, 1.0):
            gc.bm_add_beam_g(bm, (0.0, 14.35, mz), (side * 3.10, 13.75, mz), 0.09, 0, UV_MAT_ZINC_CORR)
            gc.bm_add_cyl_uv_g(bm, (side * 2.65, 13.45, mz), 0.09, 0.09, 0.42, axis_g="Y", segs=6, mat_idx=1, uv_box=UV_TR_WHITE_ALU)

    return gc.export_world_glb(
        "Hero_Metro_ViaductSpan", bm, [m_roof, m_tr],
        os.path.join(LANDMARKS_DIR, "hero_metro_viaduct_span.glb"),
        orm_mat_map=ORM_MAP,
    )


def build_05_hero_bv_ung_buou_cs2():
    """5. hero_bv_ung_buou_cs2.glb (W~48m, H~24m, D~18m, <= 3600 tris — Modern 6-Story Hospital)."""
    gc.clear_scene_safely()
    m_com = make_mat_facades_com()      # 0
    m_tr = make_mat_transit_arch()      # 1
    m_roof = make_mat_materials_roof()  # 2
    m_sign = make_mat_signs_props(True) # 3
    bm = bmesh.new()

    # 1. Symmetrical 6-Story Clinical Wings (W=48m total: X:-24..+24, D=14.0m: Z:-7.0..+7.0, H=21.6m)
    # Recessed window-grid facade core (set 0.42m behind concrete sun-shading fins & eyebrows!)
    gc.bm_add_box_uv_g(
        bm, (0.0, 10.80, -0.40), (47.2, 21.60, 13.2), 0,
        uv_front=UV_COM_HOSPITAL, uv_back=UV_COM_HOSPITAL,
        uv_left=UV_COM_HOSPITAL, uv_right=UV_COM_HOSPITAL,
        uv_top=UV_COM_HOSP_WALL, skip_bottom=True,
    )
    # Projecting central 7-story medical atrium tower (W=15.6m, H=23.6m, Z:-7.6..+7.2)
    gc.bm_add_box_uv_g(
        bm, (0.0, 11.80, -0.20), (15.6, 23.60, 14.8), 1,
        uv_front=UV_TR_CURTAIN_GLASS, uv_back=UV_TR_WHITE_ALU,
        uv_left=UV_TR_WHITE_ALU, uv_right=UV_TR_WHITE_ALU,
        uv_top=UV_TR_WHITE_ALU, skip_bottom=True,
    )
    # Architectural white-Alu framing pilasters on central atrium
    for ax in (-7.6, -2.6, 2.6, 7.6):
        gc.bm_add_box_uv_g(bm, (ax, 11.80, 7.25), (0.68, 23.60, 0.55), 1, UV_TR_WHITE_ALU, skip_bottom=True)

    # 2. Real 3D Horizontal Concrete Sun-Shading Eyebrow Ledges on EVERY floor across both wings!
    for fl in range(1, 7):
        fy = fl * 3.55
        # Left wing & Right wing continuous projecting 0.72m concrete eyebrow slabs
        for wx in (-15.8, 15.8):
            gc.bm_add_box_uv_g(bm, (wx, fy, 6.55), (16.4, 0.34, 0.92), 2, UV_MAT_PLASTER)
            gc.bm_add_box_uv_g(bm, (wx, fy, -7.25), (16.4, 0.34, 0.72), 2, UV_MAT_PLASTER)
    # Vertical concrete sun-breaker fins spaced cleanly along wings
    for fx in (-23.6, -19.6, -15.6, -11.6, 11.6, 15.6, 19.6, 23.6):
        gc.bm_add_box_uv_g(bm, (fx, 11.0, 6.62), (0.46, 22.0, 0.85), 2, UV_MAT_PLASTER, skip_bottom=True)
    # Rooftop parapet walls on wings (Y = 21.6..22.5m)
    gc.bm_add_box_uv_g(bm, (0.0, 22.05, 6.20), (48.0, 0.90, 0.45), 1, UV_TR_WHITE_ALU)
    gc.bm_add_box_uv_g(bm, (0.0, 22.05, -7.00), (48.0, 0.90, 0.45), 1, UV_TR_WHITE_ALU)

    # 3. Welcoming 3D Cantilevered Ambulance / Patient Entrance Portico (W=15.0m, D=4.8m, Z=+7.2..+11.2, H=5.2m)
    gc.bm_add_box_uv_g(bm, (0.0, 5.10, 9.10), (15.2, 0.86, 4.40), 1, UV_TR_WHITE_ALU)
    gc.bm_add_box_uv_g(bm, (0.0, 5.56, 9.10), (15.4, 0.16, 4.55), 1, UV_TR_METRO_BLUE)
    # 4 Sleek paired white concrete entrance columns
    for cx in (-6.8, -4.2, 4.2, 6.8):
        gc.bm_add_box_uv_g(bm, (cx, 2.34, 10.65), (0.52, 4.68, 0.52), 1, UV_TR_WHITE_ALU, skip_bottom=True)
    # Ground entrance concrete steps plinth
    gc.bm_add_box_uv_g(bm, (0.0, 0.18, 8.20), (16.4, 0.36, 2.60), 2, UV_MAT_CONCRETE, skip_bottom=True)

    # 4. Prominent Navy Institutional Signs ("BENH VIEN DA KHOA CO SO 2") on Portico & Roof Crown!
    add_sign_panel_double(bm, 0.0, 5.12, 11.38, 12.2, 1.05, 0.14, 3, UV_SIGN_HOSPITAL, UV_SIGN_SW_NAVY, "Z", False)
    add_sign_panel_double(bm, 0.0, 22.40, 7.62, 14.4, 2.15, 0.18, 3, UV_SIGN_HOSPITAL, UV_SIGN_SW_NAVY, "Z", False)

    # 5. Rooftop Mechanical Penthouse & HVAC Units (total H ~ 24.4m)
    gc.bm_add_box_uv_g(bm, (0.0, 24.00, -1.50), (11.5, 0.90, 8.0), 2, UV_MAT_PLASTER, skip_bottom=True)
    for hx in (-16.0, 16.0):
        gc.bm_add_box_uv_g(bm, (hx, 22.35, -1.50), (5.5, 1.50, 4.5), 1, UV_TR_METRO_LOUVER, skip_bottom=True)

    return gc.export_world_glb(
        "Hero_BV_UngBuou_CS2", bm, [m_com, m_tr, m_roof, m_sign],
        os.path.join(LANDMARKS_DIR, "hero_bv_ung_buou_cs2.glb"),
        orm_mat_map=ORM_MAP,
    )


def build_06_hero_red_showroom_corner():
    """6. hero_red_showroom_corner.glb (W~18m, H~13.5m, D~14m, <= 2600 tris — 3-Story Crimson Showroom)."""
    gc.clear_scene_safely()
    m_com = make_mat_facades_com()
    m_roof = make_mat_materials_roof()
    m_sign = make_mat_signs_props(True)
    bm = bmesh.new()

    # 1. Recessed 3-Story Glazed Showroom Core (W=17.2m, H=10.6m, D=13.2m, set 0.45m inside crimson portal!)
    gc.bm_add_box_uv_g(
        bm, (0.0, 5.30, 0.0), (17.2, 10.60, 13.2), 0,
        uv_front=UV_COM_GLASS_BAY, uv_back=UV_COM_HOSP_WALL,
        uv_left=UV_COM_GLASS_BAY, uv_right=UV_COM_HOSP_WALL,
        uv_top=UV_COM_WHITE_ALU, skip_bottom=True,
    )
    # Solid plastered rear/right service back wall
    gc.bm_add_box_uv_g(bm, (8.62, 5.30, 0.0), (0.18, 10.60, 13.3), 1, UV_MAT_PLASTER, skip_bottom=True)
    gc.bm_add_box_uv_g(bm, (0.0, 5.30, -6.62), (17.3, 10.60, 0.18), 1, UV_MAT_PLASTER, skip_bottom=True)

    # 2. Bold Protruding 3D Crimson-Red Alu Corner Portal Frames & Mullions (+Z front AND -X corner!)
    # Outer vertical crimson corner piers projecting 0.48m proud of glass!
    for px in (-8.75, -2.90, 2.90, 8.75):
        gc.bm_add_box_uv_g(bm, (px, 5.45, 6.82), (0.68, 10.90, 0.72), 0, UV_COM_RED_ALU, skip_bottom=True)
    for pz in (-6.65, -2.20, 2.20, 6.82):
        gc.bm_add_box_uv_g(bm, (-8.75, 5.45, pz), (0.72, 10.90, 0.68), 0, UV_COM_RED_ALU, skip_bottom=True)

    # Horizontal brushed-silver Alu spandrel bands at Floor 2 & Floor 3 + bold crimson attic crown
    for fy in (3.60, 7.10):
        gc.bm_add_box_uv_g(bm, (0.0, fy, 6.72), (17.8, 0.56, 0.50), 0, UV_COM_WHITE_ALU)
        gc.bm_add_box_uv_g(bm, (-8.68, fy, 0.0), (0.50, 0.56, 13.8), 0, UV_COM_WHITE_ALU)

    # Bold crimson-red upper parapet fascia wrapping front & corner (Y = 10.0..11.15m)
    gc.bm_add_box_uv_g(bm, (0.0, 10.58, 6.85), (18.2, 1.15, 0.75), 0, UV_COM_RED_ALU)
    gc.bm_add_box_uv_g(bm, (-8.80, 10.58, 0.0), (0.75, 1.15, 14.2), 0, UV_COM_RED_ALU)
    # White Alu accent corner panel matching vn_facades_com TL!
    gc.bm_add_box_uv_g(bm, (-5.80, 10.58, 7.26), (5.8, 1.05, 0.12), 0, UV_COM_WHITE_ALU)

    # 3. Projecting Ground-Floor Showroom Entry Canopy (+Z, Z = 6.8..8.3m, Y = 3.55m)
    gc.bm_add_box_uv_g(bm, (0.0, 3.55, 7.55), (6.4, 0.28, 1.55), 0, UV_COM_RED_ALU)
    for cx in (-2.9, 2.9):
        gc.bm_add_beam_g(bm, (cx, 4.95, 6.90), (cx, 3.65, 8.20), 0.08, 1, UV_MAT_ZINC_CORR)

    # 4. Tall 3D Steel-Truss Rooftop Billboard ("SHOWROOM O TO THU DUC", Y = 11.1..13.6m!)
    # Steel support masts & rear angled diagonal braces
    for bx in (-6.4, -2.2, 2.2, 6.4):
        gc.bm_add_box_uv_g(bm, (bx, 12.25, 6.35), (0.20, 2.40, 0.20), 1, UV_MAT_ZINC_CORR)
        gc.bm_add_beam_g(bm, (bx, 13.35, 6.35), (bx, 10.65, 4.10), 0.14, 1, UV_MAT_ZINC_CORR)
    add_sign_panel_double(bm, 0.0, 12.35, 6.55, 14.8, 2.40, 0.22, 2, UV_SIGN_SHOWROOM, UV_SIGN_SW_RED, "Z", False)
    # Corner side mini-sign on -X fascia
    add_sign_panel_double(bm, -9.24, 12.25, 0.0, 10.4, 2.10, 0.20, 2, UV_SIGN_SHOWROOM, UV_SIGN_SW_RED, "X", True)

    # Rooftop AC condensers
    for ax in (-4.5, 0.0, 4.5):
        gc.bm_add_box_uv_g(bm, (ax, 11.12, -2.5), (1.8, 1.05, 1.4), 1, UV_MAT_ZINC_CORR, skip_bottom=True)

    return gc.export_world_glb(
        "Hero_RedShowroom_Corner", bm, [m_com, m_roof, m_sign],
        os.path.join(LANDMARKS_DIR, "hero_red_showroom_corner.glb"),
        orm_mat_map=ORM_MAP,
    )


def build_07_hero_gantry_qcvn_km01():
    """7. hero_gantry_qcvn_km01.glb (W=24.5m, clear_H>=6.40m, <= 2200 tris — XLHN 80/60 Portal Gantry)."""
    gc.clear_scene_safely()
    m_roof = make_mat_materials_roof()  # 0
    m_sign = make_mat_signs_props(True) # 1
    bm = bmesh.new()

    # 1. Twin Galvanized Steel Box-Truss Portal Towers at X = -11.90m & +11.90m (outer W = 24.50m!)
    for side in (-1.0, 1.0):
        tx = side * 11.90
        # Concrete crash pedestal plinth (Y = 0..0.95m, outer reach = 11.90 + 0.35 = 12.25m -> W=24.5m)
        gc.bm_add_box_uv_g(bm, (tx, 0.475, 0.0), (0.70, 0.95, 1.40), 0, UV_MAT_CONCRETE, skip_bottom=True)
        # Front & back vertical galvanized tower legs (Y = 0.95..8.55m)
        for tz in (-0.42, 0.42):
            gc.bm_add_cyl_uv_g(bm, (tx, 4.75, tz), 0.16, 0.15, 7.60, axis_g="Y", segs=8, mat_idx=0, uv_box=UV_MAT_ZINC_CORR)
        # Horizontal & diagonal steel cross-bracing between twin legs
        for bi in range(5):
            y0 = 1.25 + bi * 1.42
            y1 = y0 + 1.42
            gc.bm_add_beam_g(bm, (tx, y0, -0.42), (tx, y0, 0.42), 0.08, 0, UV_MAT_ZINC_CORR)
            gc.bm_add_beam_g(bm, (tx, y0, -0.42), (tx, y1, 0.42), 0.07, 0, UV_MAT_ZINC_CORR)

    # 2. Open 3D Warren-Truss Overhead Steel Bridge Spanning X: -11.9..+11.9 (Lower chord strictly Y = 6.95m!)
    y_lo, y_hi = 6.95, 8.35
    for tz in (-0.42, 0.42):
        # Lower & upper longitudinal truss chords
        gc.bm_add_cyl_uv_g(bm, (0.0, y_lo, tz), 0.13, 0.13, 24.0, axis_g="X", segs=8, mat_idx=0, uv_box=UV_MAT_ZINC_CORR)
        gc.bm_add_cyl_uv_g(bm, (0.0, y_hi, tz), 0.13, 0.13, 24.0, axis_g="X", segs=8, mat_idx=0, uv_box=UV_MAT_ZINC_CORR)
    # Warren-truss diagonal web struts & cross-ties across 12 bays
    n_bays = 12
    for bi in range(n_bays):
        xa = -11.8 + bi * (23.6 / n_bays)
        xb = -11.8 + (bi + 1) * (23.6 / n_bays)
        # Vertical cross-tie at bay start
        gc.bm_add_beam_g(bm, (xa, y_lo, -0.42), (xa, y_lo, 0.42), 0.07, 0, UV_MAT_ZINC_CORR)
        gc.bm_add_beam_g(bm, (xa, y_hi, -0.42), (xa, y_hi, 0.42), 0.07, 0, UV_MAT_ZINC_CORR)
        for tz in (-0.42, 0.42):
            if bi % 2 == 0:
                gc.bm_add_beam_g(bm, (xa, y_lo, tz), (xb, y_hi, tz), 0.07, 0, UV_MAT_ZINC_CORR)
            else:
                gc.bm_add_beam_g(bm, (xa, y_hi, tz), (xb, y_lo, tz), 0.07, 0, UV_MAT_ZINC_CORR)

    # 3. Double-Sided Green Highway Directional Board ("QL1A XA LO HA NOI - DONG NAI")
    # Mounted cleanly over left/center express lanes (X = -4.2m, Y = 6.72..8.92m -> bottom 6.72m >= 6.40m!)
    add_sign_panel_double(bm, -4.20, 7.82, 0.56, 10.0, 2.20, 0.12, 1, UV_SIGN_XLHN, UV_SIGN_SW_WHITE, "Z", False)
    add_sign_panel_double(bm, -4.20, 7.82, -0.56, 10.0, 2.20, 0.12, 1, UV_SIGN_XLHN, UV_SIGN_SW_WHITE, "Z", True)

    # 4. Three Iconic Circular QCVN Lane Speed Limit Plates ("80", "60", "60", matches step_94!)
    # Bottom strictly Y = 6.58m >= 6.40m!
    plates = [
        (2.85, UV_SIGN_80),   # Inner fast express lane: 80 km/h
        (6.05, UV_SIGN_60),   # Middle express lane: 60 km/h
        (9.25, UV_SIGN_60),   # Outer mixed/coach lane: 60 km/h
    ]
    for px, puv in plates:
        # Vertical mounting hanger struts
        gc.bm_add_box_uv_g(bm, (px, 7.75, 0.50), (0.10, 1.90, 0.08), 0, UV_MAT_ZINC_CORR)
        gc.bm_add_box_uv_g(bm, (px, 7.75, -0.50), (0.10, 1.90, 0.08), 0, UV_MAT_ZINC_CORR)
        add_sign_panel_double(bm, px, 7.48, 0.58, 1.80, 1.80, 0.10, 1, puv, UV_SIGN_SW_WHITE, "Z", False)
        add_sign_panel_double(bm, px, 7.48, -0.58, 1.80, 1.80, 0.10, 1, puv, UV_SIGN_SW_WHITE, "Z", True)

    return gc.export_world_glb(
        "Hero_Gantry_QCVN_Km01", bm, [m_roof, m_sign],
        os.path.join(LANDMARKS_DIR, "hero_gantry_qcvn_km01.glb"),
        orm_mat_map=ORM_MAP,
    )


# ===========================================================================
# B. 7 ARCHITECTURAL 3D BUILDINGS (assets/world_vn/buildings/)
# ===========================================================================

def build_08_kit_vn_townhouse_a():
    """8. kit_vn_townhouse_a.glb (W~6.2m, H~12.2m, D~11m, <= 2400 tris — 3-Story Cream-Yellow Shophouse)."""
    gc.clear_scene_safely()
    m_res = make_mat_facades_res()      # 0
    m_roof = make_mat_materials_roof()  # 1
    bm = bmesh.new()

    W, D = 6.20, 10.60
    zf = D * 0.5  # +5.30m front facade line

    # Side & rear weathered plaster shell (front of core stops at zf - 0.46 so ALL 0.34..0.38m recessed bays are 100% unobstructed!)
    core_d = D - 0.46
    gc.bm_add_box_uv_g(
        bm, (0.0, 5.25, -0.23), (W, 10.50, core_d), 1,
        uv_front=UV_MAT_PLASTER, uv_back=UV_MAT_PLASTER,
        uv_left=UV_MAT_PLASTER, uv_right=UV_MAT_PLASTER,
        uv_top=UV_MAT_PLASTER, skip_bottom=True,
    )

    # --- GROUND FLOOR (Y = 0..3.70m): Recessed rolling shutter + dark ceramic piers + blue header + 3D awning ---
    # Ceramic side pilasters flanking shopfront
    for sx in (-2.75, 2.75):
        gc.bm_add_box_uv_g(bm, (sx, 1.85, zf - 0.24), (0.72, 3.70, 0.50), 0, UV_RES_DARK_TILE, skip_bottom=True)
    # Stepped shop threshold plinth
    gc.bm_add_box_uv_g(bm, (0.0, 0.12, zf + 0.08), (W, 0.24, 0.56), 1, UV_MAT_CONCRETE, skip_bottom=True)
    # Deeply recessed rolling shutter + glass door shopfront (0.38m deep, cleanly proud of core!)
    add_recessed_bay_front(bm, 0.0, 0.24, 3.08, zf, 4.78, 0.38, 0, UV_RES_DARK_TILE, 0, UV_RES_SHUTTER_ONLY, add_eyebrow=False)
    # Projecting navy Alu signboard header above rolling shutter (Y = 3.10..3.85m)
    gc.bm_add_box_uv_g(bm, (0.0, 3.48, zf + 0.14), (W + 0.06, 0.76, 0.32), 0, UV_RES_BLUE_HDR)
    # Real 3D Sloped Corrugated-Zinc Sun Awning projecting 1.05m over sidewalk!
    add_solid_sloped_slab_z(bm, -W * 0.5, W * 0.5, 2.74, zf + 1.08, 3.12, zf + 0.04, 0.08, 1, UV_MAT_ZINC_CORR, 1, UV_MAT_ZINC_CORR)
    for ax in (-2.6, 0.0, 2.6):
        gc.bm_add_beam_g(bm, (ax, 2.42, zf + 0.04), (ax, 2.74, zf + 0.96), 0.045, 1, UV_MAT_ZINC_CORR)

    # --- FLOORS 2 & 3 (Y = 3.70..7.10m and 7.10..10.50m): Cream-Yellow Stucco + 3D Balconies & Railings ---
    for f_idx, y0 in enumerate((3.70, 7.10)):
        y1 = y0 + 3.40
        # Cream stucco wall piers flanking recessed balcony door
        for sx in (-2.42, 2.42):
            gc.bm_add_box_uv_g(bm, (sx, 0.5 * (y0 + y1), zf - 0.24), (1.36, 3.40, 0.48), 0, UV_RES_CREAM_STUCCO)
        gc.bm_add_box_uv_g(bm, (0.0, y1 - 0.35, zf - 0.24), (3.48, 0.70, 0.48), 0, UV_RES_CREAM_STUCCO)
        # Recessed dark-glass double balcony doors (0.34m depth)
        add_recessed_bay_front(bm, 0.0, y0 + 0.05, y1 - 0.68, zf, 3.46, 0.34, 0, UV_RES_CREAM_STUCCO, 0, UV_RES_CREAM_DOOR, add_eyebrow=True)
        # Protruding 3D Concrete Balcony Slab (1.05m overhang!) + Real 3D Wrought-Iron Railing!
        add_balcony_3d(bm, 0.0, y0 + 0.12, zf, W - 0.24, 1.05, 0.98, 0, UV_RES_CREAM_STUCCO, 0, UV_RES_DARK_TILE, n_pickets=8)
        # 3D AC Outdoor Compressor Box mounted on balcony flank
        add_ac_outdoor_unit(bm, 2.38 if f_idx == 0 else -2.38, y0 + 0.20, zf + 0.28, 1, UV_MAT_PLASTER, 1, UV_MAT_ZINC_CORR, "+Z")

    # Side wall subtle pilaster belt courses so oblique street views look crisp
    for fy in (3.72, 7.12, 10.42):
        gc.bm_add_box_uv_g(bm, (0.0, fy, -0.18), (W + 0.14, 0.22, D - 0.25), 0, UV_RES_CREAM_STUCCO)

    # --- OVERHANGING 3D RED TERRACOTTA CLAY-TILE ROOF (Y = 10.50..12.25m) + ROOFTOP INOX TANK ---
    # Front pitched clay-tile roof over front 6.8m of house; rear 3.8m is flat service terrace for Inox tank!
    add_pitched_gable_roof(
        bm, 0.0, 1.65, W, 6.60, 10.50, 1.72, 0.38, 0.68,
        1, UV_MAT_CLAY_TILE, 0, UV_RES_CREAM_STUCCO, ridge_along="X", thick=0.16,
    )
    # Rear rooftop parapet + horizontal stainless Inox water tank on steel frame!
    gc.bm_add_box_uv_g(bm, (0.0, 10.95, -5.22), (W, 0.90, 0.22), 1, UV_MAT_PLASTER)
    add_inox_water_tank(bm, 0.90, 10.50, -3.40, 1, UV_MAT_ZINC_CORR, UV_MAT_CONCRETE)

    return gc.export_world_glb(
        "Kit_VN_Townhouse_A", bm, [m_res, m_roof],
        os.path.join(BUILDINGS_DIR, "kit_vn_townhouse_a.glb"),
        orm_mat_map=ORM_MAP,
    )


def build_09_kit_vn_townhouse_b():
    """9. kit_vn_townhouse_b.glb (W~7.0m, H~15.0m, D~11.5m, <= 2600 tris — 4-Story Modern Saigon Townhouse)."""
    gc.clear_scene_safely()
    m_res = make_mat_facades_res()
    m_roof = make_mat_materials_roof()
    bm = bmesh.new()

    W, D = 7.00, 11.20
    zf = D * 0.5  # +5.60m

    # Main 4-story cool-grey architectural shell (front of core stops at zf - 0.52 so 0.44m recessed bays are 100% clear!)
    gc.bm_add_box_uv_g(
        bm, (0.0, 6.80, -0.26), (W, 13.60, D - 0.52), 1,
        uv_front=UV_MAT_PLASTER, uv_back=UV_MAT_PLASTER,
        uv_left=UV_MAT_PLASTER, uv_right=UV_MAT_PLASTER,
        uv_top=UV_MAT_CONCRETE, skip_bottom=True,
    )
    # Architectural horizontal travertine floor bands on side walls for crisp oblique silhouette
    for fy in (3.80, 7.05, 10.30, 13.50):
        gc.bm_add_box_uv_g(bm, (0.0, fy, -0.26), (W + 0.16, 0.24, D - 0.44), 0, UV_RES_MOD_STONE)

    # --- GROUND FLOOR (Y = 0..3.80m): Deeply recessed storefront + crisp concrete entry slab ---
    for sx in (-3.05, 3.05):
        gc.bm_add_box_uv_g(bm, (sx, 1.90, zf - 0.26), (0.90, 3.80, 0.54), 0, UV_RES_DARK_TILE, skip_bottom=True)
    gc.bm_add_box_uv_g(bm, (0.0, 0.12, zf + 0.08), (W, 0.24, 0.52), 1, UV_MAT_CONCRETE, skip_bottom=True)
    add_recessed_bay_front(bm, 0.0, 0.24, 3.35, zf, 5.20, 0.44, 0, UV_RES_DARK_TILE, 0, UV_RES_SHUTTER_ONLY, add_eyebrow=False)
    # Modern cantilevered thick concrete ground canopy (1.15m projection!)
    gc.bm_add_box_uv_g(bm, (0.0, 3.68, zf + 0.56), (W + 0.16, 0.34, 1.20), 0, UV_RES_MOD_WALL)

    # --- FLOORS 2, 3 & 4 (Y = 3.80..13.60m): Asymmetric projecting 3D concrete portals + louvers ---
    for fl_idx, y0 in enumerate((3.80, 7.05, 10.30)):
        y1 = y0 + 3.25
        # Cool-grey concrete facade surround + travertine stone belt course
        for sx in (-2.95, 2.95):
            gc.bm_add_box_uv_g(bm, (sx, 0.5 * (y0 + y1), zf - 0.26), (1.10, 3.25, 0.54), 0, UV_RES_MOD_WALL)
        gc.bm_add_box_uv_g(bm, (0.0, y1 - 0.26, zf - 0.26), (4.80, 0.52, 0.54), 0, UV_RES_MOD_STONE)
        # Deeply recessed modern black-glass + horizontal louver window bay (0.40m recess!)
        add_recessed_bay_front(bm, 0.0, y0 + 0.22, y1 - 0.50, zf, 4.78, 0.40, 0, UV_RES_MOD_WALL, 0, UV_RES_MOD_WIN, add_eyebrow=False)

        # Asymmetric projecting 3D architectural portal frame (alternates left/right overhang!)
        shift = -0.35 if (fl_idx % 2 == 0) else 0.35
        balc_w = 5.40
        add_balcony_3d(
            bm, shift, y0 + 0.12, zf, balc_w, 0.98, 0.95,
            0, UV_RES_MOD_WALL, 0, UV_RES_DARK_TILE, solid_parapet=True,
        )
        # Side projecting concrete portal fin rising full floor height
        fin_x = shift - balc_w * 0.5 + 0.12 if fl_idx % 2 == 0 else shift + balc_w * 0.5 - 0.12
        gc.bm_add_box_uv_g(bm, (fin_x, 0.5 * (y0 + y1), zf + 0.48), (0.24, 3.25, 0.98), 0, UV_RES_MOD_WALL)
        # 3D Horizontal Aluminum Sun-Shading Louver Blades across upper third of opening!
        for li in range(3):
            ly = y1 - 0.58 - li * 0.22
            gc.bm_add_box_uv_g(bm, (shift + 0.4, ly, zf + 0.18), (3.80, 0.06, 0.22), 1, UV_MAT_ZINC_CORR)
        # 3D AC Outdoor Unit tucked on opposite flank
        ac_x = 2.60 if fl_idx % 2 == 0 else -2.60
        add_ac_outdoor_unit(bm, ac_x, y0 + 0.25, zf + 0.26, 1, UV_MAT_PLASTER, 1, UV_MAT_ZINC_CORR, "+Z")

    # Top cantilevered cornice slab (Y = 13.55..13.85m)
    gc.bm_add_box_uv_g(bm, (0.0, 13.70, zf + 0.48), (W + 0.20, 0.30, 1.10), 0, UV_RES_MOD_WALL)

    # --- ROOFTOP MODERN 3D CONCRETE PERGOLA + BULKHEAD + INOX TANK (Y = 13.6..15.05m) ---
    # Front pergola portal posts & 5 parallel sun-shading beams!
    for px in (-3.25, 3.25):
        gc.bm_add_box_uv_g(bm, (px, 14.35, zf + 0.80), (0.28, 1.30, 0.28), 0, UV_RES_MOD_WALL)
        gc.bm_add_box_uv_g(bm, (px, 14.35, 1.40), (0.28, 1.30, 0.28), 0, UV_RES_MOD_WALL)
        gc.bm_add_box_uv_g(bm, (px, 14.92, 3.90), (0.28, 0.26, 5.25), 0, UV_RES_MOD_WALL)
    for pi in range(5):
        pz = 2.10 + pi * 1.05
        gc.bm_add_box_uv_g(bm, (0.0, 14.92, pz), (W + 0.10, 0.22, 0.16), 0, UV_RES_MOD_STONE)
    # Rear staircase penthouse bulkhead + horizontal stainless Inox water tank
    gc.bm_add_box_uv_g(bm, (-1.10, 14.25, -3.20), (3.80, 1.35, 4.20), 1, UV_MAT_PLASTER, skip_bottom=True)
    add_inox_water_tank(bm, 1.95, 13.60, -3.20, 1, UV_MAT_ZINC_CORR, UV_MAT_CONCRETE)

    return gc.export_world_glb(
        "Kit_VN_Townhouse_B", bm, [m_res, m_roof],
        os.path.join(BUILDINGS_DIR, "kit_vn_townhouse_b.glb"),
        orm_mat_map=ORM_MAP,
    )


def build_10_kit_vn_townhouse_c():
    """10. kit_vn_townhouse_c.glb (W~7.5m, H~8.5m, D~10.5m, <= 2200 tris — 2-Story Traditional Tiled-Roof House)."""
    gc.clear_scene_safely()
    m_res = make_mat_facades_res()
    m_roof = make_mat_materials_roof()
    bm = bmesh.new()

    W, D = 7.40, 10.00
    zf = D * 0.5  # +5.00m

    # Main 2-story traditional mint/ochre house core (core stops cleanly at Z = 3.40 so 0.32m recesses at Z = 3.80 are 100% open!)
    gc.bm_add_box_uv_g(
        bm, (0.0, 3.25, -0.80), (W, 6.50, D - 1.60), 0,
        uv_front=UV_RES_OCHRE_WALL, uv_back=UV_RES_OCHRE_WALL,
        uv_left=UV_RES_MINT_WALL, uv_right=UV_RES_OCHRE_WALL,
        uv_top=UV_RES_OCHRE_WALL, skip_bottom=True,
    )
    # Front wall surround frames at Z = 3.40..3.80 leaving crisp open alcoves for all 6 windows/doors!
    for wx in (-3.38, -1.16, 1.16, 3.38):
        gc.bm_add_box_uv_g(bm, (wx, 3.25, 3.60), (0.64, 6.50, 0.40), 0, UV_RES_MINT_WALL if wx < 0 else UV_RES_OCHRE_WALL, skip_bottom=True)
    # Horizontal spandrels at Z = 3.40..3.80 (under windows, between floors, above upper windows)
    gc.bm_add_box_uv_g(bm, (-2.25, 0.72, 3.60), (1.72, 0.88, 0.40), 0, UV_RES_MINT_WALL)
    gc.bm_add_box_uv_g(bm, (2.25, 0.72, 3.60), (1.72, 0.88, 0.40), 0, UV_RES_OCHRE_WALL)
    gc.bm_add_box_uv_g(bm, (0.0, 3.55, 3.60), (W, 1.40, 0.40), 0, UV_RES_OCHRE_WALL)
    gc.bm_add_box_uv_g(bm, (0.0, 6.26, 3.60), (W, 0.48, 0.40), 0, UV_RES_OCHRE_WALL)
    # Ceramic tiled porch plinth extending out to front veranda edge (Z = +3.80..+5.15m)
    gc.bm_add_box_uv_g(bm, (0.0, 0.16, 4.48), (W + 0.16, 0.32, 1.40), 1, UV_MAT_CONCRETE, skip_bottom=True)

    # --- GROUND FLOOR FRONT VERANDA (Y = 0.32..3.50m, 1.20m deep!) ---
    # 4 Square traditional pastel veranda columns
    for vx in (-3.45, -1.25, 1.25, 3.45):
        gc.bm_add_box_uv_g(bm, (vx, 1.92, 4.92), (0.34, 3.20, 0.34), 0, UV_RES_MINT_WALL, skip_bottom=True)
    # Low veranda waist walls flanking central entrance steps
    gc.bm_add_box_uv_g(bm, (-2.35, 0.72, 4.92), (1.92, 0.80, 0.22), 0, UV_RES_OCHRE_WALL)
    gc.bm_add_box_uv_g(bm, (2.35, 0.72, 4.92), (1.92, 0.80, 0.22), 0, UV_RES_OCHRE_WALL)
    # Recessed wooden-shuttered ground windows & central door at Z = 3.80m
    add_recessed_bay_front(bm, -2.25, 1.15, 2.75, 3.80, 1.65, 0.28, 0, UV_RES_MINT_WALL, 0, UV_RES_TRAD_WIN, True)
    add_recessed_bay_front(bm, 0.0, 0.32, 2.85, 3.80, 1.80, 0.32, 0, UV_RES_OCHRE_WALL, 0, UV_RES_CREAM_DOOR, True)
    add_recessed_bay_front(bm, 2.25, 1.15, 2.75, 3.80, 1.65, 0.28, 0, UV_RES_OCHRE_WALL, 0, UV_RES_TRAD_WIN, True)

    # --- SECOND FLOOR (Y = 3.50..6.50m): Protruding 3D Balcony Slab over Veranda + Wooden Shutters ---
    # Extended concrete floor slab covering veranda + 0.35m overhang (Z = 3.80..5.35m!)
    add_balcony_3d(bm, 0.0, 3.55, 3.80, W + 0.16, 1.48, 0.96, 0, UV_RES_OCHRE_WALL, 0, UV_RES_DARK_TILE, n_pickets=10)
    # Upper floor recessed balcony door & louvered windows
    add_recessed_bay_front(bm, -2.20, 4.45, 5.95, 3.80, 1.60, 0.28, 0, UV_RES_MINT_WALL, 0, UV_RES_TRAD_WIN, True)
    add_recessed_bay_front(bm, 0.0, 3.60, 6.02, 3.80, 1.75, 0.30, 0, UV_RES_OCHRE_WALL, 0, UV_RES_CREAM_DOOR, True)
    add_recessed_bay_front(bm, 2.20, 4.45, 5.95, 3.80, 1.60, 0.28, 0, UV_RES_OCHRE_WALL, 0, UV_RES_TRAD_WIN, True)
    # 3D AC Outdoor Unit on side wall
    add_ac_outdoor_unit(bm, -W * 0.5 - 0.16, 4.10, 1.50, 1, UV_MAT_PLASTER, 1, UV_MAT_ZINC_CORR, "-X")

    # --- ICONIC OVERHANGING 3D HIPPED RED TERRACOTTA CLAY-TILE ROOF (Y = 6.50..8.55m) ---
    add_hip_roof(bm, 0.0, -0.30, W, D - 0.60, 6.52, 1.98, 0.78, 1, UV_MAT_CLAY_TILE, 0, UV_RES_OCHRE_WALL)
    # Small rear concrete service ledge with horizontal stainless Inox water tank
    gc.bm_add_box_uv_g(bm, (1.80, 5.75, -5.05), (2.20, 0.22, 1.25), 1, UV_MAT_CONCRETE)
    add_inox_water_tank(bm, 1.80, 5.86, -5.05, 1, UV_MAT_ZINC_CORR, UV_MAT_CONCRETE)

    return gc.export_world_glb(
        "Kit_VN_Townhouse_C", bm, [m_res, m_roof],
        os.path.join(BUILDINGS_DIR, "kit_vn_townhouse_c.glb"),
        orm_mat_map=ORM_MAP,
    )


def build_11_kit_vn_corner_cafe():
    """11. kit_vn_corner_cafe.glb (W~9.5m, H~9.2m, D~10.5m, <= 2400 tris — 2-Story Saigon Corner Cafe)."""
    gc.clear_scene_safely()
    m_com = make_mat_facades_com()      # 0
    m_res = make_mat_facades_res()      # 1
    m_roof = make_mat_materials_roof()  # 2
    m_sign = make_mat_signs_props(True) # 3
    bm = bmesh.new()

    W, D = 9.20, 10.00
    zf = D * 0.5  # +5.00m
    xl = -W * 0.5  # -4.60m

    # Main 2-story peach-stucco corner building body (front stops at zf - 0.42 so all 0.34m recessed bays are 100% open!)
    gc.bm_add_box_uv_g(
        bm, (0.0, 3.65, -0.21), (W - 0.16, 7.30, D - 0.42), 0,
        uv_front=UV_COM_PEACH_WALL, uv_back=UV_COM_PEACH_WALL,
        uv_left=UV_COM_PEACH_WALL, uv_right=UV_COM_PEACH_WALL,
        uv_top=UV_COM_PEACH_WALL, skip_bottom=True,
    )

    # --- GROUND FLOOR (Y = 0..3.60m): Dual-frontage (+Z & -X) folding teal gate + 3D striped awnings! ---
    # Corner stucco pilasters spanning Z = zf - 0.42 .. zf
    for px in (-4.42, 0.0, 4.42):
        gc.bm_add_box_uv_g(bm, (px, 3.65, zf - 0.21), (0.50, 7.30, 0.44), 0, UV_COM_PEACH_WALL, skip_bottom=True)
    # Front horizontal spandrels around recessed ground & upper bays
    gc.bm_add_box_uv_g(bm, (0.0, 3.92, zf - 0.21), (W, 1.48, 0.44), 0, UV_COM_PEACH_WALL)
    gc.bm_add_box_uv_g(bm, (0.0, 7.06, zf - 0.21), (W, 0.48, 0.44), 0, UV_COM_PEACH_WALL)
    gc.bm_add_box_uv_g(bm, (-3.95, 5.76, zf - 0.21), (1.30, 2.24, 0.44), 0, UV_COM_PEACH_WALL)
    gc.bm_add_box_uv_g(bm, (3.95, 5.76, zf - 0.21), (1.30, 2.24, 0.44), 0, UV_COM_PEACH_WALL)
    gc.bm_add_box_uv_g(bm, (0.0, 5.76, zf - 0.21), (2.20, 2.24, 0.44), 0, UV_COM_PEACH_WALL)
    # Front (+Z) dual recessed folding-gate cafe bays (0.34m deep, cleanly proud of core!)
    add_recessed_bay_front(bm, -2.20, 0.12, 3.20, zf, 3.92, 0.34, 0, UV_COM_PEACH_WALL, 0, UV_COM_CAFE_GATE, False)
    add_recessed_bay_front(bm, 2.20, 0.12, 3.20, zf, 3.92, 0.34, 0, UV_COM_PEACH_WALL, 0, UV_COM_CAFE_GATE, False)
    # Side (-X) corner folding-gate shopfront panel seated cleanly proud of -X wall!
    gc.bm_add_box_uv_g(bm, (xl + 0.04, 1.65, 0.50), (0.14, 3.10, 6.20), 0, uv_left=UV_COM_CAFE_GATE, uv_front=UV_COM_PEACH_WALL)

    # Real 3D Sloped Projecting Striped Green/Cream Canvas Awnings wrapping +Z AND -X!
    add_solid_sloped_slab_z(
        bm, -W * 0.5 - 0.40, W * 0.5 + 0.10, 2.68, zf + 1.28, 3.36, zf - 0.02, 0.09,
        0, UV_COM_AWNING_STRIPE, 2, UV_MAT_ZINC_CORR,
    )
    add_solid_sloped_slab_x(
        bm, -3.50, zf + 0.40, xl - 1.18, 2.70, xl + 0.04, 3.36, 0.09,
        0, UV_COM_AWNING_STRIPE, 2, UV_MAT_ZINC_CORR,
    )
    # Awning support steel struts
    for ax in (-4.0, 0.0, 4.0):
        gc.bm_add_beam_g(bm, (ax, 2.35, zf), (ax, 2.68, zf + 1.18), 0.045, 2, UV_MAT_ZINC_CORR)

    # Illuminated Corner Signboard ("NHA THUOC - CA PHE SAI GON", Y = 3.55..4.60m) on front & corner side!
    add_sign_panel_double(bm, 0.0, 4.08, zf + 0.16, 8.80, 1.05, 0.18, 3, UV_SIGN_CAFE, UV_SIGN_SW_GREEN, "Z", False)
    add_sign_panel_double(bm, xl - 0.16, 4.08, 0.60, 7.60, 1.05, 0.18, 3, UV_SIGN_CAFE, UV_SIGN_SW_GREEN, "X", True)

    # --- SECOND FLOOR (Y = 4.60..7.30m): Protruding 3D Balcony Slab + Iron Railings + Recessed Doors ---
    add_balcony_3d(bm, 0.0, 4.65, zf, W - 0.40, 0.96, 0.94, 1, UV_RES_CREAM_STUCCO, 1, UV_RES_DARK_TILE, n_pickets=10)
    add_recessed_bay_front(bm, -2.20, 4.70, 6.82, zf, 2.20, 0.30, 0, UV_COM_PEACH_WALL, 1, UV_RES_CREAM_DOOR, True)
    add_recessed_bay_front(bm, 2.20, 4.70, 6.82, zf, 2.20, 0.30, 0, UV_COM_PEACH_WALL, 1, UV_RES_TRAD_WIN, True)
    # 2 AC Outdoor Units
    add_ac_outdoor_unit(bm, 0.0, 4.82, zf + 0.24, 2, UV_MAT_PLASTER, 2, UV_MAT_ZINC_CORR, "+Z")
    add_ac_outdoor_unit(bm, xl - 0.14, 5.10, -2.20, 2, UV_MAT_PLASTER, 2, UV_MAT_ZINC_CORR, "-X")

    # --- SLOPED 3D DARK COBALT-BLUE CORRUGATED METAL ROOF (Y = 7.30..9.25m) + INOX TANK ---
    add_pitched_gable_roof(
        bm, 0.0, 0.0, W, D, 7.32, 1.75, 0.45, 0.55,
        2, UV_MAT_BLUE_CORR, 0, UV_COM_PEACH_WALL, ridge_along="X", thick=0.14,
    )
    # Rooftop stainless Inox water tank on side flat concrete saddle
    gc.bm_add_box_uv_g(bm, (3.20, 7.45, -3.50), (2.20, 0.22, 1.80), 2, UV_MAT_CONCRETE)
    add_inox_water_tank(bm, 3.20, 7.56, -3.50, 2, UV_MAT_ZINC_CORR, UV_MAT_CONCRETE)

    return gc.export_world_glb(
        "Kit_VN_Corner_Cafe", bm, [m_com, m_res, m_roof, m_sign],
        os.path.join(BUILDINGS_DIR, "kit_vn_corner_cafe.glb"),
        orm_mat_map=ORM_MAP,
    )


def build_12_kit_vn_shop_steel_depot():
    """12. kit_vn_shop_steel_depot.glb (W~14.0m, H~7.8m, D~12.5m, <= 2000 tris — Steel Materials Depot)."""
    gc.clear_scene_safely()
    m_com = make_mat_facades_com()
    m_roof = make_mat_materials_roof()
    m_sign = make_mat_signs_props(True)
    bm = bmesh.new()

    # 1. Main Industrial Corrugated Galvanized & Concrete-Block Depot Hall (W=13.8m, H=5.5m, Z:-6.0..+3.6)
    gc.bm_add_box_uv_g(
        bm, (0.0, 2.75, -1.20), (13.8, 5.50, 9.60), 0,
        uv_front=UV_COM_WORKSHOP, uv_back=UV_COM_WORKSHOP_WALL,
        uv_left=UV_COM_WORKSHOP_WALL, uv_right=UV_COM_WORKSHOP_WALL,
        uv_top=UV_COM_WORKSHOP_WALL, skip_bottom=True,
    )
    # Concrete loading apron floor slab extending out to Z = +6.2m
    gc.bm_add_box_uv_g(bm, (0.0, 0.08, 4.85), (14.0, 0.16, 2.70), 1, UV_MAT_CONCRETE, skip_bottom=True)

    # 2. Overhanging 3D Blue-Metal Steel-Truss Front Loading Canopy (Z = +3.5..+6.25m, Y = 4.65..5.45m!)
    add_solid_sloped_slab_z(bm, -7.10, 7.10, 4.72, 6.28, 5.45, 3.45, 0.14, 1, UV_MAT_BLUE_CORR, 1, UV_MAT_ZINC_CORR)
    # 4 Steel H-Columns supporting front canopy eaves + diagonal knee braces
    for cx in (-6.60, -2.20, 2.20, 6.60):
        gc.bm_add_box_uv_g(bm, (cx, 2.38, 5.95), (0.24, 4.62, 0.24), 1, UV_MAT_ZINC_CORR, skip_bottom=True)
        gc.bm_add_beam_g(bm, (cx, 3.85, 5.95), (cx, 5.05, 4.10), 0.11, 1, UV_MAT_ZINC_CORR)
    # Front horizontal truss girder
    gc.bm_add_box_uv_g(bm, (0.0, 4.62, 5.95), (13.6, 0.22, 0.18), 1, UV_MAT_ZINC_CORR)

    # 3. Gabled 3D Overhanging Corrugated Roof (Y = 5.45..7.80m) + Roof Ridge Vent Monitor
    add_pitched_gable_roof(
        bm, 0.0, -1.20, 13.8, 9.60, 5.45, 2.15, 0.45, 0.40,
        1, UV_MAT_BLUE_CORR, 1, UV_MAT_ZINC_CORR, ridge_along="Z", thick=0.14,
    )
    # Raised roof ventilation monitor along ridge
    gc.bm_add_box_uv_g(bm, (0.0, 7.72, -1.20), (1.35, 0.34, 8.20), 1, UV_MAT_ZINC_CORR)

    # 4. Bold Illuminated Fascia Signboard ("SAT THEP XAY DUNG DONG NAI", Y = 5.25..6.95m!)
    for sx in (-5.2, -1.8, 1.8, 5.2):
        gc.bm_add_box_uv_g(bm, (sx, 6.00, 5.92), (0.14, 1.90, 0.14), 1, UV_MAT_ZINC_CORR)
    add_sign_panel_double(bm, 0.0, 6.10, 6.12, 12.6, 1.72, 0.16, 2, UV_SIGN_STEEL, UV_SIGN_SW_BLUE, "Z", False)

    # 5. Authentic 3D Stacked Steel Pipes, Rebar Bundles & Zinc Sheet Pallets under front canopy!
    # Left rack: stacked steel pipes / rebar cylinders
    for row in range(3):
        for col in range(3):
            gc.bm_add_cyl_uv_g(
                bm, (-4.40, 0.32 + row * 0.24, 4.35 + col * 0.26), 0.11, 0.11, 3.60,
                axis_g="X", segs=6, mat_idx=1, uv_box=UV_MAT_ZINC_CORR,
            )
    # Center-right stack: corrugated roofing sheet bundle on timber skids
    gc.bm_add_box_uv_g(bm, (4.35, 0.54, 4.75), (3.40, 0.78, 1.45), 1, UV_MAT_BLUE_CORR)
    gc.bm_add_box_uv_g(bm, (4.35, 1.14, 4.75), (3.20, 0.44, 1.30), 1, UV_MAT_ZINC_CORR)
    # Concrete block pallet near center column
    gc.bm_add_box_uv_g(bm, (0.35, 0.56, 4.65), (1.45, 0.96, 1.20), 0, UV_COM_CONC_BLOCK)

    return gc.export_world_glb(
        "Kit_VN_Shop_SteelDepot", bm, [m_com, m_roof, m_sign],
        os.path.join(BUILDINGS_DIR, "kit_vn_shop_steel_depot.glb"),
        orm_mat_map=ORM_MAP,
    )


def build_13_kit_vn_machinery_yard():
    """13. kit_vn_machinery_yard.glb (W~22.0m, H~9.5m, D~16.0m, <= 2800 tris — Bai Co Gioi 68 Binh An)."""
    gc.clear_scene_safely()
    m_com = make_mat_facades_com()      # 0
    m_tr = make_mat_transit_arch()      # 1
    m_roof = make_mat_materials_roof()  # 2
    m_sign = make_mat_signs_props(True) # 3
    bm = bmesh.new()

    # 1. Hard-packed concrete yard slab under shed & gate apron (W=22.0m, D=15.6m)
    gc.bm_add_box_uv_g(bm, (0.0, 0.06, -0.20), (22.0, 0.12, 15.6), 2, UV_MAT_CONCRETE, skip_bottom=True)

    # 2. Left Open Corrugated-Zinc Steel-Truss Workshop Shed (X: -10.8..+0.8, Z: -7.6..+3.2, H=6.6m)
    # Rear & left corrugated metal walls + block plinth
    gc.bm_add_box_uv_g(bm, (-5.00, 2.65, -7.45), (11.6, 5.18, 0.28), 0, UV_COM_WORKSHOP_WALL, skip_bottom=True)
    gc.bm_add_box_uv_g(bm, (-10.65, 2.65, -2.20), (0.28, 5.18, 10.6), 0, UV_COM_WORKSHOP_WALL, skip_bottom=True)
    # Open steel H-columns along right & front of workshop shed
    for cx in (-10.5, -5.0, 0.5):
        for cz in (-7.2, -2.0, 3.0):
            if cx == -10.5 or cz == -7.2 or cx == 0.5 or cz == 3.0:
                gc.bm_add_box_uv_g(bm, (cx, 2.65, cz), (0.24, 5.18, 0.24), 2, UV_MAT_ZINC_CORR, skip_bottom=True)
    # Real 3D triangular steel roof trusses under corrugated zinc gable roof!
    for tz in (-7.2, -2.0, 3.0):
        gc.bm_add_beam_g(bm, (-10.5, 5.10, tz), (0.5, 5.10, tz), 0.14, 2, UV_MAT_ZINC_CORR)
        gc.bm_add_beam_g(bm, (-10.5, 5.10, tz), (-5.0, 6.75, tz), 0.14, 2, UV_MAT_ZINC_CORR)
        gc.bm_add_beam_g(bm, (0.5, 5.10, tz), (-5.0, 6.75, tz), 0.14, 2, UV_MAT_ZINC_CORR)
        gc.bm_add_beam_g(bm, (-5.0, 5.10, tz), (-5.0, 6.75, tz), 0.12, 2, UV_MAT_ZINC_CORR)
    add_pitched_gable_roof(
        bm, -5.00, -2.20, 11.4, 10.6, 5.20, 1.75, 0.45, 0.50,
        2, UV_MAT_ZINC_CORR, 2, UV_MAT_ZINC_CORR, ridge_along="Z", thick=0.12,
    )

    # 3. Front Galvanized Pipe Sliding Gate Portal & Perimeter Fence (matches step_112!)
    # High overhead galvanized sliding-gate portal frame on right yard entry (X = +1.0..+10.4, Z = +7.0m, H = 5.4m)
    for gx in (1.0, 10.4):
        gc.bm_add_cyl_uv_g(bm, (gx, 2.75, 7.00), 0.11, 0.10, 5.38, axis_g="Y", segs=8, mat_idx=2, uv_box=UV_MAT_ZINC_CORR)
    gc.bm_add_cyl_uv_g(bm, (5.70, 5.38, 7.00), 0.09, 0.09, 9.60, axis_g="X", segs=8, mat_idx=2, uv_box=UV_MAT_ZINC_CORR)
    # Open perforated/chain-link galvanized sliding gate panels tucked cleanly on each side
    for gx in (2.35, 9.05):
        gc.bm_add_box_uv_g(bm, (gx, 1.40, 7.00), (2.50, 2.55, 0.12), 1, UV_TR_METRO_LOUVER)
        gc.bm_add_box_uv_g(bm, (gx, 2.68, 7.00), (2.56, 0.09, 0.16), 2, UV_MAT_ZINC_CORR)
    # Rear & right low corrugated yard compound wall
    gc.bm_add_box_uv_g(bm, (5.70, 1.25, -7.45), (10.6, 2.40, 0.22), 2, UV_MAT_ZINC_CORR, skip_bottom=True)
    gc.bm_add_box_uv_g(bm, (10.85, 1.25, -0.20), (0.22, 2.40, 14.6), 2, UV_MAT_ZINC_CORR, skip_bottom=True)

    # 4. Iconic Tall Roadside Billboard ("BAI CO GIOI 68 - BINH AN", X = -10.2..-0.2, Z = +6.8m, top Y = 9.45m!)
    for bx in (-9.6, -5.2, -0.8):
        gc.bm_add_cyl_uv_g(bm, (bx, 4.70, 6.65), 0.12, 0.11, 9.25, axis_g="Y", segs=8, mat_idx=2, uv_box=UV_MAT_ZINC_CORR)
        gc.bm_add_beam_g(bm, (bx, 8.40, 6.65), (bx, 5.15, 3.40), 0.09, 2, UV_MAT_ZINC_CORR)
    add_sign_panel_double(bm, -5.20, 7.45, 6.86, 10.2, 2.80, 0.20, 3, UV_SIGN_BAI68, UV_SIGN_SW_WHITE, "Z", False)

    # 5. Realistic Stylized 3D Parked Yellow/Orange Hydraulic Excavator inside yard (X=+5.4, Z=-1.4, facing +Z!)
    ex, ez = 5.40, -1.40
    # Twin heavy dark steel caterpillar tracks resting flush at Y = 0.12..0.96m
    for tx in (-1.05, 1.05):
        gc.bm_add_box_uv_g(bm, (ex + tx, 0.54, ez), (0.58, 0.84, 3.85), 3, UV_SIGN_SW_NAVY, skip_bottom=True)
    # Undercarriage chassis + rotating slewing ring
    gc.bm_add_box_uv_g(bm, (ex, 0.82, ez), (1.70, 0.45, 2.20), 3, UV_SIGN_SW_NAVY)
    gc.bm_add_cyl_uv_g(bm, (ex, 1.15, ez), 0.72, 0.72, 0.32, axis_g="Y", segs=10, mat_idx=3, uv_box=UV_SIGN_SW_NAVY)
    # Orange/yellow excavator main engine house & counterweight
    gc.bm_add_box_uv_g(bm, (ex, 1.92, ez - 0.55), (2.45, 1.32, 3.05), 3, UV_SIGN_SW_ORANGE)
    gc.bm_add_box_uv_g(bm, (ex, 1.92, ez - 2.18), (2.38, 1.15, 0.48), 3, UV_SIGN_SW_YELLOW)
    # Glazed dark operator cab on front-left of house
    gc.bm_add_box_uv_g(bm, (ex - 0.62, 2.38, ez + 0.65), (1.05, 1.72, 1.48), 1, UV_TR_CURTAIN_GLASS)
    gc.bm_add_box_uv_g(bm, (ex - 0.62, 3.28, ez + 0.65), (1.12, 0.14, 1.56), 3, UV_SIGN_SW_ORANGE)
    # Articulated Hydraulic Boom + Stick Arm + Digging Bucket raised proudly toward highway!
    gc.bm_add_beam_g(bm, (ex + 0.38, 1.85, ez + 0.75), (ex + 0.38, 4.65, ez + 2.65), 0.44, 3, UV_SIGN_SW_YELLOW)
    gc.bm_add_beam_g(bm, (ex + 0.38, 4.65, ez + 2.65), (ex + 0.38, 2.65, ez + 4.35), 0.34, 3, UV_SIGN_SW_YELLOW)
    # Hydraulic lift cylinder
    gc.bm_add_beam_g(bm, (ex + 0.38, 1.55, ez + 1.15), (ex + 0.38, 3.55, ez + 1.95), 0.14, 2, UV_MAT_ZINC_CORR)
    # Steel digging bucket
    gc.bm_add_box_uv_g(bm, (ex + 0.38, 2.15, ez + 4.45), (0.98, 0.78, 0.85), 3, UV_SIGN_SW_NAVY)

    return gc.export_world_glb(
        "Kit_VN_Machinery_Yard", bm, [m_com, m_tr, m_roof, m_sign],
        os.path.join(BUILDINGS_DIR, "kit_vn_machinery_yard.glb"),
        orm_mat_map=ORM_MAP,
    )


def build_14_kit_vn_highrise_tower():
    """14. kit_vn_highrise_tower.glb (W~24.0m, H~44.0m, D~16.0m, <= 2400 tris — 14-Story Di An Apartment Tower)."""
    gc.clear_scene_safely()
    m_com = make_mat_facades_com()      # 0
    m_tr = make_mat_transit_arch()      # 1
    m_roof = make_mat_materials_roof()  # 2
    bm = bmesh.new()

    # 1. 2-Story Commercial Podium Base (W=24.0m, H=7.20m, D=16.0m)
    gc.bm_add_box_uv_g(
        bm, (0.0, 3.60, 0.0), (24.0, 7.20, 16.0), 1,
        uv_front=UV_TR_CURTAIN_GLASS, uv_back=UV_TR_CURTAIN_GLASS,
        uv_left=UV_TR_CURTAIN_GLASS, uv_right=UV_TR_CURTAIN_GLASS,
        uv_top=UV_TR_WHITE_ALU, skip_bottom=True,
    )
    # Podium concrete framing piers & cantilevered lobby canopy
    for px in (-11.7, -5.8, 0.0, 5.8, 11.7):
        gc.bm_add_box_uv_g(bm, (px, 3.60, 8.08), (0.68, 7.20, 0.55), 1, UV_TR_WHITE_ALU, skip_bottom=True)
    gc.bm_add_box_uv_g(bm, (0.0, 7.22, 0.0), (24.4, 0.52, 16.4), 1, UV_TR_WHITE_ALU)
    gc.bm_add_box_uv_g(bm, (0.0, 4.15, 9.05), (9.4, 0.36, 2.20), 1, UV_TR_METRO_BLUE)

    # 2. Stepped 12-Story Residential Tower Shaft (Y = 7.20..40.60m)
    # Lower residential shaft (Floors 3..11: Y = 7.20..33.60m, W = 22.4m, D = 14.0m)
    # Split cleanly into Left Wing & Right Wing around a recessed reflective vertical glass core!
    for side in (-1.0, 1.0):
        wx = side * 6.50
        # 3 stacked 3-floor blocks so window UV proportion stays 100% realistic (zero vertical stretching!)
        for bi, y0 in enumerate((7.20, 16.00, 24.80)):
            gc.bm_add_box_uv_g(
                bm, (wx, y0 + 4.40, 0.0), (9.20, 8.80, 13.8), 0,
                uv_front=UV_COM_HOSPITAL, uv_back=UV_COM_HOSPITAL,
                uv_left=UV_COM_HOSPITAL, uv_right=UV_COM_HOSPITAL,
                uv_top=UV_COM_HOSP_WALL, skip_bottom=True,
            )
    # Upper stepped setbacks (Floors 12..14: Y = 33.60..40.60m, stepped narrower on right wing!)
    gc.bm_add_box_uv_g(
        bm, (-5.60, 37.10, 0.0), (11.0, 7.00, 13.4), 0,
        uv_front=UV_COM_HOSP_2F, uv_back=UV_COM_HOSP_2F,
        uv_left=UV_COM_HOSP_2F, uv_right=UV_COM_HOSP_2F,
        uv_top=UV_COM_HOSP_WALL, skip_bottom=True,
    )
    gc.bm_add_box_uv_g(
        bm, (5.60, 36.10, 0.0), (8.40, 5.00, 12.6), 0,
        uv_front=UV_COM_HOSP_2F, uv_back=UV_COM_HOSP_2F,
        uv_left=UV_COM_HOSP_2F, uv_right=UV_COM_HOSP_2F,
        uv_top=UV_COM_HOSP_WALL, skip_bottom=True,
    )

    # Central full-height recessed reflective dark-glass core & cobalt-blue vertical architectural fins!
    gc.bm_add_box_uv_g(bm, (0.0, 24.20, 0.0), (3.90, 34.00, 13.0), 1, UV_TR_CURTAIN_GLASS, skip_bottom=True)
    for fx in (-11.2, -2.05, 2.05, 11.2):
        fh = 33.8 if fx < 10.0 else 26.8
        gc.bm_add_box_uv_g(bm, (fx, 7.20 + fh * 0.5, 7.15), (0.52, fh, 0.82), 1, UV_TR_METRO_BLUE)
        gc.bm_add_box_uv_g(bm, (fx, 7.20 + fh * 0.5, -7.15), (0.52, fh, 0.82), 1, UV_TR_METRO_BLUE)

    # 3. Real 3D Protruding Balcony Stacks on Front & Back (every 2 floors for crisp architectural rhythm!)
    for fy in (10.2, 16.0, 21.8, 27.6, 33.4):
        for bx in (-6.50, 6.50):
            for fz in (7.38, -7.38):
                # Protruding balcony concrete slab + blue/glass guard parapet
                gc.bm_add_box_uv_g(bm, (bx, fy, fz), (7.60, 0.28, 1.05), 1, UV_TR_WHITE_ALU)
                gc.bm_add_box_uv_g(bm, (bx, fy + 0.52, fz + (0.46 if fz > 0 else -0.46)), (7.50, 0.84, 0.12), 1, UV_TR_CURTAIN_GLASS)

    # 4. Sculpted Modern Rooftop Architectural Crown & Sky-Frame (Y = 40.60..44.00m)
    gc.bm_add_box_uv_g(bm, (-5.60, 42.30, 0.0), (11.6, 0.65, 14.0), 1, UV_TR_WHITE_ALU)
    gc.bm_add_box_uv_g(bm, (-5.60, 43.65, 0.0), (11.8, 0.72, 14.2), 1, UV_TR_METRO_BLUE)
    for px in (-11.1, -0.1):
        for pz in (-6.6, 6.6):
            gc.bm_add_box_uv_g(bm, (px, 42.10, pz), (0.65, 3.10, 0.65), 1, UV_TR_WHITE_ALU)
    # Rooftop elevator machine penthouse
    gc.bm_add_box_uv_g(bm, (-4.50, 41.80, -1.20), (5.20, 2.40, 5.60), 2, UV_MAT_PLASTER, skip_bottom=True)

    return gc.export_world_glb(
        "Kit_VN_Highrise_Tower", bm, [m_com, m_tr, m_roof],
        os.path.join(BUILDINGS_DIR, "kit_vn_highrise_tower.glb"),
        orm_mat_map=ORM_MAP,
    )


# ===========================================================================
# C. 4 ORGANIC MULTI-TIER 3D FOLIAGE (assets/world_vn/foliage/)
# ===========================================================================

def build_15_tree_vn_oil_shade():
    """15. tree_vn_oil_shade.glb (H~9.5m, <= 850 tris — Branching Trunk + 20 Domed 3D Leaf Clusters)."""
    gc.clear_scene_safely()
    m_bark = make_mat_foliage_bark()  # 0
    m_fol = make_mat_foliage_mask()   # 1
    bm = bmesh.new()

    # 1. Gently curving tapered tropical Platanus shade trunk seated strictly at Y = 0.00m
    trunk_pts = [(0.0, 0.0, 0.0), (0.04, 1.20, 0.02), (-0.05, 2.60, -0.04), (0.02, 4.10, 0.03), (0.0, 5.40, 0.0)]
    trunk_r = [0.34, 0.25, 0.22, 0.19, 0.14]
    gc.bm_add_tube_uv_g(bm, trunk_pts, trunk_r, segs=7, mat_idx=0, uv_box=UV_BARK_SHADE, cap=True)

    # 4 Spreading primary limbs branching naturally outward & upward
    limbs = [
        [(0.02, 3.85, 0.02), (0.85, 5.05, 0.72), (1.85, 6.25, 1.45)],
        [(0.02, 4.10, 0.02), (-0.95, 5.25, 0.65), (-1.95, 6.45, 1.20)],
        [(0.00, 4.35, 0.00), (-0.75, 5.55, -0.95), (-1.65, 6.80, -1.75)],
        [(0.00, 4.50, 0.00), (0.90, 5.65, -0.82), (1.80, 6.75, -1.55)],
    ]
    for pts in limbs:
        gc.bm_add_tube_uv_g(bm, pts, [0.14, 0.10, 0.06], segs=5, mat_idx=0, uv_box=UV_BARK_SHADE, cap=True)

    # 2. Exactly 20 organically domed 3D leaf clusters layered across lower skirt, wide mid-crown & sunlit apex!
    clusters = [
        # Lower skirt tier (8 clusters around R = 2.1..2.6m, Y = 5.0..6.0m)
        ((2.25, 5.45, 0.90), 1.45, 1.25, 15, 14, UV_FOL_LEAF_A),
        ((0.85, 5.25, 2.30), 1.50, 1.20, 62, 16, UV_FOL_LEAF_B),
        ((-1.40, 5.50, 2.05), 1.45, 1.25, 118, 12, UV_FOL_LEAF_A),
        ((-2.45, 5.35, 0.35), 1.50, 1.20, 168, 15, UV_FOL_LEAF_B),
        ((-1.85, 5.60, -1.75), 1.45, 1.25, 215, 14, UV_FOL_LEAF_A),
        ((-0.20, 5.40, -2.45), 1.50, 1.20, 265, 16, UV_FOL_LEAF_B),
        ((1.75, 5.55, -1.80), 1.45, 1.25, 312, 12, UV_FOL_LEAF_A),
        ((2.40, 5.30, -0.65), 1.40, 1.20, 350, 15, UV_FOL_LEAF_B),
        # Wide lush mid-crown tier (7 clusters around R = 1.4..2.0m, Y = 6.6..7.5m)
        ((1.65, 6.95, 1.15), 1.55, 1.35, 32, 8, UV_FOL_LEAF_B),
        ((-0.35, 7.10, 1.85), 1.55, 1.35, 95, 10, UV_FOL_LEAF_A),
        ((-1.80, 6.85, 0.75), 1.50, 1.35, 148, 8, UV_FOL_LEAF_B),
        ((-1.45, 7.15, -1.25), 1.55, 1.35, 205, 10, UV_FOL_LEAF_A),
        ((0.35, 6.95, -1.85), 1.50, 1.35, 258, 9, UV_FOL_LEAF_B),
        ((1.85, 7.10, -0.75), 1.55, 1.35, 320, 8, UV_FOL_LEAF_A),
        ((0.00, 6.45, 0.00), 1.65, 1.40, 45, 4, UV_FOL_LEAF_B),  # Dense inner canopy core
        # Upper rounded sunlit dome (5 clusters reaching H ~ 9.5m!)
        ((0.95, 8.10, 0.65), 1.40, 1.25, 20, -6, UV_FOL_LEAF_A),
        ((-0.95, 8.15, 0.55), 1.40, 1.25, 115, -8, UV_FOL_LEAF_B),
        ((-0.70, 8.20, -0.90), 1.35, 1.25, 225, -6, UV_FOL_LEAF_A),
        ((0.85, 8.05, -0.80), 1.35, 1.25, 305, -8, UV_FOL_LEAF_B),
        ((0.00, 8.65, 0.00), 1.45, 1.18, 70, 0, UV_FOL_LEAF_A),   # Sunlit apex crown (top ~ 9.50m)
    ]
    for ctr, rw, rh, yaw, tilt, uv in clusters:
        add_domed_leaf_cluster(bm, ctr, rw, rh, yaw, tilt, 1, uv)

    return gc.export_world_glb(
        "Tree_VN_OilShade", bm, [m_bark, m_fol],
        os.path.join(FOLIAGE_DIR, "tree_vn_oil_shade.glb"),
        smooth=True,
        foliage_mask_mats={"mat_foliage_mask": 0.45},
    )


def build_16_tree_vn_royal_palm():
    """16. tree_vn_royal_palm.glb (H~8.5m, <= 680 tris — Curved Ringed Trunk + 12 Arching 3D Fronds)."""
    gc.clear_scene_safely()
    m_bark = make_mat_foliage_bark()
    m_fol = make_mat_foliage_mask()
    bm = bmesh.new()

    # 1. Iconic Royal Palm curved ringed trunk w/ subtle belly swell & green crownshaft (Y = 0..6.80m)
    trunk_pts = [
        (0.00, 0.00, 0.00),
        (0.08, 1.20, 0.05),
        (0.18, 2.55, 0.10),
        (0.22, 4.00, 0.08),
        (0.16, 5.40, 0.02),
        (0.08, 6.80, -0.02),
    ]
    trunk_r = [0.30, 0.27, 0.29, 0.24, 0.19, 0.15]
    gc.bm_add_tube_uv_g(bm, trunk_pts, trunk_r, segs=8, mat_idx=0, uv_box=UV_BARK_PALM, cap=True)

    # 2. Exactly 12 gracefully arching 3D palm frond ribbons in 3 natural tiers (H ~ 8.6m!)
    crown = (0.08, 6.65, -0.02)
    fronds = [
        # Lower drooping tier (4 fronds)
        (15, 22, 3.35, 1.50, 1.85),
        (105, 20, 3.25, 1.45, 1.78),
        (195, 24, 3.40, 1.50, 1.90),
        (285, 21, 3.30, 1.48, 1.82),
        # Wide spreading middle tier (5 fronds)
        (48, 42, 3.55, 1.58, 1.58),
        (120, 40, 3.48, 1.54, 1.52),
        (192, 44, 3.58, 1.58, 1.60),
        (264, 41, 3.50, 1.55, 1.55),
        (336, 43, 3.52, 1.55, 1.56),
        # Upright young crown fronds (3 fronds reaching Y ~ 8.6m!)
        (30, 68, 2.65, 1.30, 0.58),
        (150, 66, 2.60, 1.28, 0.55),
        (270, 70, 2.68, 1.30, 0.60),
    ]
    for yaw, pitch, flen, fw, droop in fronds:
        add_palm_frond_ribbon(bm, crown, yaw, pitch, flen, fw, droop, 1, UV_FOL_PALM)

    return gc.export_world_glb(
        "Tree_VN_RoyalPalm", bm, [m_bark, m_fol],
        os.path.join(FOLIAGE_DIR, "tree_vn_royal_palm.glb"),
        smooth=True,
        foliage_mask_mats={"mat_foliage_mask": 0.45},
    )


def build_17_shrub_vn_bougainvillea():
    """17. shrub_vn_bougainvillea.glb (H~1.6m, <= 420 tris — Multi-Plane Blooming Hoa Giay Bush)."""
    gc.clear_scene_safely()
    m_bark = make_mat_foliage_bark()
    m_fol = make_mat_foliage_mask()
    bm = bmesh.new()

    # Woody root stem seated cleanly at Y = 0.00m
    gc.bm_add_tube_uv_g(bm, [(0.0, 0.0, 0.0), (0.04, 0.45, -0.02)], [0.09, 0.05], segs=6, mat_idx=0, uv_box=UV_BARK_SHADE)

    # 9 domed organic foliage & coral-pink Bougainvillea bouquets (9 x 8 = 72 tris + stem -> ultra-lush!)
    bouquets = [
        ((0.00, 0.92, 0.00), 0.88, 0.92, 10, 0, UV_FOL_BOUG),
        ((0.62, 0.68, 0.36), 0.72, 0.78, 42, 16, UV_FOL_BOUG),
        ((-0.58, 0.72, 0.44), 0.74, 0.80, 118, 14, UV_FOL_BOUG),
        ((-0.65, 0.65, -0.38), 0.70, 0.76, 202, 18, UV_FOL_BOUG),
        ((0.55, 0.70, -0.45), 0.72, 0.78, 295, 15, UV_FOL_BOUG),
        ((0.08, 0.62, 0.68), 0.66, 0.72, 78, 20, UV_FOL_LEAF_A),
        ((-0.10, 0.62, -0.66), 0.66, 0.72, 255, 20, UV_FOL_LEAF_B),
        ((0.28, 1.12, -0.18), 0.62, 0.65, 160, -8, UV_FOL_BOUG),
        ((-0.26, 1.10, 0.22), 0.60, 0.64, 330, -10, UV_FOL_BOUG),
    ]
    for ctr, rw, rh, yaw, tilt, uv in bouquets:
        add_domed_leaf_cluster(bm, ctr, rw, rh, yaw, tilt, 1, uv)

    return gc.export_world_glb(
        "Shrub_VN_Bougainvillea", bm, [m_bark, m_fol],
        os.path.join(FOLIAGE_DIR, "shrub_vn_bougainvillea.glb"),
        smooth=True,
        foliage_mask_mats={"mat_foliage_mask": 0.45},
    )


def build_18_shrub_vn_conical_bxmd():
    """18. shrub_vn_conical_bxmd.glb (H~1.9m, <= 340 tris — Trimmed Conical BXMD Median Shrub)."""
    gc.clear_scene_safely()
    m_bark = make_mat_foliage_bark()
    m_fol = make_mat_foliage_mask()
    bm = bmesh.new()

    # Short woody base stem seated cleanly at Y = 0.00m
    gc.bm_add_tube_uv_g(bm, [(0.0, 0.0, 0.0), (0.0, 0.42, 0.0)], [0.08, 0.05], segs=6, mat_idx=0, uv_box=UV_BARK_SHADE)

    # Sculpted 3-tier conical ornamental foliage silhouette (tapering from R=0.72m at base to apex at Y=1.90m!)
    tiers = [
        # Base skirt tier (4 clusters)
        ((0.36, 0.56, 0.00), 0.58, 0.66, 0, 14, UV_FOL_LEAF_A),
        ((-0.36, 0.56, 0.00), 0.58, 0.66, 180, 14, UV_FOL_LEAF_B),
        ((0.00, 0.56, 0.36), 0.58, 0.66, 90, 14, UV_FOL_LEAF_A),
        ((0.00, 0.56, -0.36), 0.58, 0.66, 270, 14, UV_FOL_LEAF_B),
        # Middle tapering tier (3 clusters)
        ((0.20, 1.08, 0.12), 0.46, 0.58, 35, 10, UV_FOL_LEAF_B),
        ((-0.22, 1.08, 0.10), 0.46, 0.58, 155, 10, UV_FOL_LEAF_A),
        ((0.00, 1.08, -0.24), 0.46, 0.58, 275, 10, UV_FOL_LEAF_B),
        # Crisp conical apex crown (top Y ~ 1.90m)
        ((0.00, 1.54, 0.00), 0.34, 0.50, 45, 0, UV_FOL_LEAF_A),
    ]
    for ctr, rw, rh, yaw, tilt, uv in tiers:
        add_domed_leaf_cluster(bm, ctr, rw, rh, yaw, tilt, 1, uv)

    return gc.export_world_glb(
        "Shrub_VN_Conical_BXMD", bm, [m_bark, m_fol],
        os.path.join(FOLIAGE_DIR, "shrub_vn_conical_bxmd.glb"),
        smooth=True,
        foliage_mask_mats={"mat_foliage_mask": 0.45},
    )


# ===========================================================================
# D. 6 STREET PROPS (assets/world_vn/props/)
# ===========================================================================

def build_19_prop_vn_traffic_light():
    """19. prop_vn_traffic_light.glb (H~6.9m, reach_X=-5.2m, arm_clear>=5.5m, <= 480 tris).
    EXACTLY 2 materials: ['mat_signs_props', 'mat_traffic_countdown_live'].
    Dual-faced (+Z & -Z) live shader display quads with Red TOP (glTF V~0.02) & Green BOTTOM (glTF V~0.98).
    """
    gc.clear_scene_safely()
    # Material 0 = mat_signs_props (emissive=False so galvanized pole/housing never glows!)
    m_signs = make_mat_signs_props(emissive=False, roughness=0.40, metallic=0.32)
    # Material 1 = mat_traffic_countdown_live (exact hook name for vn_traffic_countdown.gdshader!)
    m_live = make_mat_traffic_countdown_live()
    bm = bmesh.new()

    # Exact glTF UV -> Blender UV conversion: glTF V = 1.0 - Blender v!
    # Left 3-lens box: glTF U[0.02..0.40], V_top=0.02 (Red) -> V_bot=0.98 (Green)
    UV_LIVE_LENS = (0.02, 0.02, 0.40, 0.98)
    # Right 2-digit countdown: glTF U[0.46..0.98], V_top=0.08 -> V_bot=0.92
    UV_LIVE_COUNT = (0.46, 0.08, 0.98, 0.92)

    def add_signal_head(x_center: float, y_center: float, scale_s: float = 1.0):
        lens_w, lens_h = 0.40 * scale_s, 1.08 * scale_s
        cnt_w, cnt_h = 0.56 * scale_s, 0.78 * scale_s
        pad, gap, depth, visor_d = 0.04 * scale_s, 0.04 * scale_s, 0.24 * scale_s, 0.20 * scale_s
        bl_w, bl_h = lens_w + 2.0 * pad, lens_h + 2.0 * pad
        bc_w, bc_h = cnt_w + 2.0 * pad, cnt_h + 2.0 * pad
        tot_w = bl_w + gap + bc_w
        x_lens = x_center - tot_w * 0.5 + bl_w * 0.5
        x_cnt = x_center + tot_w * 0.5 - bc_w * 0.5

        # Dark navy-slate steel signal housings (Material 0)
        gc.bm_add_box_uv_g(bm, (x_lens, y_center, 0.0), (bl_w, bl_h, depth), 0, UV_SIGN_SW_NAVY)
        gc.bm_add_box_uv_g(bm, (x_cnt, y_center, 0.0), (bc_w, bc_h, depth), 0, UV_SIGN_SW_NAVY)
        gc.bm_add_box_uv_g(bm, (0.5 * (x_lens + x_cnt), y_center, 0.0), (gap + 0.08, 0.14 * scale_s, depth * 0.7), 0, UV_SIGN_SW_WHITE)

        z_face = depth * 0.5 + 0.008
        for z_dir in (1.0, -1.0):
            zf = z_dir * z_face
            zv = z_dir * (depth * 0.5 + visor_d * 0.5)
            # Protective sun visor hoods over 3 lenses and countdown screen
            for vy_off in (lens_h * 0.34, 0.0, -lens_h * 0.34):
                gc.bm_add_box_uv_g(bm, (x_lens, y_center + vy_off + lens_h * 0.15, zv), (lens_w + 0.02, 0.03 * scale_s, visor_d), 0, UV_SIGN_SW_NAVY)
            gc.bm_add_box_uv_g(bm, (x_cnt, y_center + cnt_h * 0.5 + 0.02, zv), (cnt_w + 0.04, 0.035 * scale_s, visor_d), 0, UV_SIGN_SW_NAVY)

            # Material 1 ("mat_traffic_countdown_live") flat display quads reading FORWARD on BOTH +Z & -Z!
            lx0, lx1 = x_lens - lens_w * 0.5, x_lens + lens_w * 0.5
            ly0, ly1 = y_center - lens_h * 0.5, y_center + lens_h * 0.5
            cx0, cx1 = x_cnt - cnt_w * 0.5, x_cnt + cnt_w * 0.5
            cy0, cy1 = y_center - cnt_h * 0.5, y_center + cnt_h * 0.5
            if z_dir > 0.0:
                gc.bm_add_quad_g(bm, (lx0, ly0, zf), (lx1, ly0, zf), (lx1, ly1, zf), (lx0, ly1, zf), UV_LIVE_LENS, 1)
                gc.bm_add_quad_g(bm, (cx0, cy0, zf), (cx1, cy0, zf), (cx1, cy1, zf), (cx0, cy1, zf), UV_LIVE_COUNT, 1)
            else:
                gc.bm_add_quad_g(bm, (lx1, ly0, zf), (lx0, ly0, zf), (lx0, ly1, zf), (lx1, ly1, zf), UV_LIVE_LENS, 1)
                gc.bm_add_quad_g(bm, (cx1, cy0, zf), (cx0, cy0, zf), (cx0, cy1, zf), (cx1, cy1, zf), UV_LIVE_COUNT, 1)

    # Steel mounting base flange flush at Y = 0.0..0.14m
    gc.bm_add_box_uv_g(bm, (0.0, 0.07, 0.0), (0.50, 0.14, 0.50), 0, UV_SIGN_SW_WHITE, skip_bottom=True)
    # Main vertical tapered galvanized octagonal pole (Y = 0.14..6.90m)
    gc.bm_add_cyl_uv_g(bm, (0.0, 3.52, 0.0), 0.145, 0.100, 6.76, axis_g="Y", segs=8, mat_idx=0, uv_box=UV_SIGN_SW_WHITE)
    # Horizontal cantilevered arm reaching strictly to X = -5.20m at Y = 6.18m (underside >= 6.10m!)
    gc.bm_add_cyl_uv_g(bm, (-2.60, 6.18, 0.0), 0.075, 0.056, 5.20, axis_g="X", segs=8, mat_idx=0, uv_box=UV_SIGN_SW_WHITE)
    # Diagonal top steel tie-rod strut
    gc.bm_add_beam_g(bm, (-0.08, 6.84, 0.0), (-2.05, 6.20, 0.0), 0.055, 0, UV_SIGN_SW_WHITE)

    # Overhead Dual-Faced Signal Head at X = -3.50m, Y_center = 6.14m (bottom strictly Y = 5.56m >= 5.50m!)
    add_signal_head(x_center=-3.50, y_center=6.14, scale_s=1.0)
    # Side Driver-Eye Signal Head on compact bracket at X = -0.68m, Y = 3.52m
    gc.bm_add_box_uv_g(bm, (-0.50, 3.52, 0.0), (1.00, 0.08, 0.08), 0, UV_SIGN_SW_WHITE)
    add_signal_head(x_center=-0.68, y_center=3.52, scale_s=0.72)

    return gc.export_world_glb(
        "Prop_VN_TrafficLight", bm, [m_signs, m_live],
        os.path.join(PROPS_DIR, "prop_vn_traffic_light.glb"),
    )


def build_20_prop_vn_lamp_y_arm():
    """20. prop_vn_lamp_y_arm.glb (H~9.8m, <= 380 tris, mat_lamp_emissive — Saigon Double Y-Arm Lamp)."""
    gc.clear_scene_safely()
    m_tr = make_mat_transit_arch()  # 0 (navy-blue fluted Saigon boulevard pole + white/silver heads)
    m_led = make_mat_lamp_emissive()  # 1
    bm = bmesh.new()

    # Fluted pedestal base seated flush at Y = 0.00m
    gc.bm_add_cyl_uv_g(bm, (0.0, 0.30, 0.0), 0.24, 0.17, 0.60, axis_g="Y", segs=8, mat_idx=0, uv_box=UV_TR_METRO_BLUE)
    # Main tapered boulevard steel shaft (Y = 0.60..8.15m)
    gc.bm_add_cyl_uv_g(bm, (0.0, 4.38, 0.0), 0.125, 0.075, 7.56, axis_g="Y", segs=8, mat_idx=0, uv_box=UV_TR_METRO_BLUE)
    # Center collar finial
    gc.bm_add_cyl_uv_g(bm, (0.0, 8.22, 0.0), 0.11, 0.06, 0.28, axis_g="Y", segs=8, mat_idx=0, uv_box=UV_TR_WHITE_ALU)

    # Graceful symmetrical curved Y-arms reaching X = +-2.30m up to Y = 9.80m!
    for side in (-1.0, 1.0):
        arm_pts = [
            (side * 0.04, 8.00, 0.0),
            (side * 0.48, 8.72, 0.0),
            (side * 1.25, 9.38, 0.0),
            (side * 1.95, 9.72, 0.0),
            (side * 2.28, 9.76, 0.0),
        ]
        gc.bm_add_tube_uv_g(bm, arm_pts, [0.055, 0.048, 0.042, 0.036, 0.032], segs=6, mat_idx=0, uv_box=UV_TR_METRO_BLUE)
        # Sleek aerodynamic cobra-head luminaire housing + glowing mat_lamp_emissive underside!
        hx = side * 2.48
        gc.bm_add_box_uv_g(bm, (hx, 9.76, 0.0), (0.68, 0.14, 0.30), 0, UV_TR_WHITE_ALU)
        gc.bm_add_box_uv_g(bm, (hx, 9.67, 0.0), (0.56, 0.04, 0.22), 1, (0.0, 0.0, 1.0, 1.0))

    return gc.export_world_glb(
        "Prop_VN_Lamp_Y_Arm", bm, [m_tr, m_led],
        os.path.join(PROPS_DIR, "prop_vn_lamp_y_arm.glb"),
        orm_mat_map=ORM_MAP,
    )


def build_21_prop_vn_lamp_single_curved():
    """21. prop_vn_lamp_single_curved.glb (H~9.0m, <= 320 tris, mat_lamp_emissive — Galvanized Highway Lamp)."""
    gc.clear_scene_safely()
    m_roof = make_mat_materials_roof()  # 0 (galvanized zinc pole)
    m_led = make_mat_lamp_emissive()    # 1
    bm = bmesh.new()

    # Galvanized steel mounting base plate flush at Y = 0.00m
    gc.bm_add_box_uv_g(bm, (0.0, 0.07, 0.0), (0.42, 0.14, 0.42), 0, UV_MAT_ZINC_CORR, skip_bottom=True)
    # Continuous gracefully curving galvanized highway lamp mast (H = 9.00m, overhang X = -2.35m)
    pole_pts = [
        (0.00, 0.14, 0.0),
        (0.00, 4.20, 0.0),
        (0.00, 7.10, 0.0),
        (-0.22, 8.05, 0.0),
        (-0.85, 8.70, 0.0),
        (-1.68, 8.95, 0.0),
        (-2.22, 8.98, 0.0),
    ]
    pole_r = [0.115, 0.090, 0.070, 0.060, 0.050, 0.042, 0.036]
    gc.bm_add_tube_uv_g(bm, pole_pts, pole_r, segs=7, mat_idx=0, uv_box=UV_MAT_ZINC_CORR)

    # Cobra-head luminaire + glowing mat_lamp_emissive bottom lens
    gc.bm_add_box_uv_g(bm, (-2.44, 8.96, 0.0), (0.68, 0.13, 0.28), 0, UV_MAT_ZINC_CORR)
    gc.bm_add_box_uv_g(bm, (-2.44, 8.88, 0.0), (0.54, 0.04, 0.20), 1, (0.0, 0.0, 1.0, 1.0))

    return gc.export_world_glb(
        "Prop_VN_Lamp_SingleCurved", bm, [m_roof, m_led],
        os.path.join(PROPS_DIR, "prop_vn_lamp_single_curved.glb"),
        orm_mat_map=ORM_MAP,
    )


def build_22_prop_vn_utility_pole():
    """22. prop_vn_utility_pole.glb (H~10.0m, <= 480 tris — Concrete Pole, Double Cross-Arms, Insulators, Box & Fiber Coil)."""
    gc.clear_scene_safely()
    m_roof = make_mat_materials_roof()  # 0
    m_tr = make_mat_transit_arch()      # 1
    m_sign = make_mat_signs_props(False)  # 2 (non-emissive black/navy accents)
    bm = bmesh.new()

    # Tapered precast spun concrete utility pole seated strictly at Y = 0.0..10.0m
    gc.bm_add_cyl_uv_g(bm, (0.0, 5.00, 0.0), 0.19, 0.11, 10.00, axis_g="Y", segs=8, mat_idx=0, uv_box=UV_MAT_CONCRETE)

    # Double galvanized steel cross-arms (Y = 9.35m and Y = 8.40m) with V-braces & 6 ceramic insulators!
    for cy in (9.35, 8.40):
        gc.bm_add_box_uv_g(bm, (0.0, cy, 0.0), (2.15, 0.10, 0.10), 0, UV_MAT_ZINC_CORR)
        gc.bm_add_beam_g(bm, (-0.75, cy - 0.03, 0.0), (0.0, cy - 0.56, 0.0), 0.045, 0, UV_MAT_ZINC_CORR)
        gc.bm_add_beam_g(bm, (0.75, cy - 0.03, 0.0), (0.0, cy - 0.56, 0.0), 0.045, 0, UV_MAT_ZINC_CORR)
        for ix in (-0.90, 0.0, 0.90):
            gc.bm_add_cyl_uv_g(bm, (ix, cy + 0.13, 0.0), 0.055, 0.036, 0.17, axis_g="Y", segs=6, mat_idx=1, uv_box=UV_TR_WHITE_ALU)

    # Iconic Vietnamese Circular Rolled Black Telecom Fiber Coil ("cuon cap") at Y = 5.95m!
    coil_pts = []
    for si in range(9):
        ang = 2.0 * math.pi * (si / 8.0)
        coil_pts.append((math.cos(ang) * 0.28, 5.95 + math.sin(ang) * 0.28, 0.24))
    gc.bm_add_tube_uv_g(bm, coil_pts, 0.048, segs=6, mat_idx=2, uv_box=UV_SIGN_SW_NAVY, cap=False)
    # Telecom mounting bracket & galvanized junction cabinet at Y = 4.85m
    gc.bm_add_box_uv_g(bm, (0.0, 5.95, 0.14), (0.14, 0.14, 0.22), 0, UV_MAT_ZINC_CORR)
    gc.bm_add_box_uv_g(bm, (0.0, 4.85, 0.22), (0.36, 0.52, 0.24), 1, UV_TR_WHITE_ALU)

    return gc.export_world_glb(
        "Prop_VN_UtilityPole", bm, [m_roof, m_tr, m_sign],
        os.path.join(PROPS_DIR, "prop_vn_utility_pole.glb"),
        orm_mat_map=ORM_MAP,
    )


def build_23_prop_vn_parked_coach():
    """23. prop_vn_parked_coach.glb (W=2.55m, H=3.60m, D=12.0m, <= 520 tris — Vietnamese Sleeper Coach)."""
    gc.clear_scene_safely()
    # Zero emissive on parked coach glass so tinted dark-blue panoramic glass looks glossy & photorealistic!
    m_tr = make_mat_transit_arch(emission_strength=0.0)   # 0
    m_sign = make_mat_signs_props(False, roughness=0.26, metallic=0.22)  # 1 (glossy coach paint accents!)
    m_roof = make_mat_materials_roof()    # 2
    bm = bmesh.new()

    # Exact envelope: W = 2.55m, H = 3.60m, D = 12.00m (Z: -6.00..+6.00, front facing +Z!)
    # Lower painted luggage skirt (Y = 0.42..1.52m, sleek bright orange/blue Vietnamese sleeper coach livery!)
    gc.bm_add_box_uv_g(bm, (0.0, 0.97, 0.0), (2.54, 1.10, 11.75), 1, UV_SIGN_SW_ORANGE)
    # Upper crisp white Alu coach shell & dark panoramic passenger windows (Y = 1.52..3.26m)
    gc.bm_add_box_uv_g(
        bm, (0.0, 2.39, -0.10), (2.52, 1.74, 11.55), 0,
        uv_front=UV_TR_CURTAIN_GLASS, uv_back=UV_TR_WHITE_ALU,
        uv_left=UV_TR_CURTAIN_GLASS, uv_right=UV_TR_CURTAIN_GLASS,
        uv_top=UV_TR_WHITE_ALU,
    )
    # White roof crown fascia band above side windows (Y = 2.98..3.28m)
    gc.bm_add_box_uv_g(bm, (0.0, 3.13, -0.05), (2.55, 0.30, 11.80), 0, UV_TR_WHITE_ALU)

    # Sculpted aerodynamic front nose bumper & sloped panoramic windshield (+Z = +5.7..+6.0m)
    gc.bm_add_box_uv_g(bm, (0.0, 0.88, 5.84), (2.50, 0.92, 0.32), 0, UV_TR_WHITE_ALU)
    # Front LED headlight strip & grille
    gc.bm_add_box_uv_g(bm, (0.0, 0.82, 5.99), (2.10, 0.24, 0.06), 1, UV_SIGN_SW_NAVY)
    for hx in (-0.95, 0.95):
        gc.bm_add_box_uv_g(bm, (hx, 0.82, 6.00), (0.34, 0.16, 0.04), 1, UV_SIGN_SW_YELLOW)
    # Rear bumper & tail lights (-Z = -6.00m)
    gc.bm_add_box_uv_g(bm, (0.0, 0.92, -5.88), (2.50, 0.95, 0.24), 1, UV_SIGN_SW_ORANGE)
    for hx in (-0.96, 0.96):
        gc.bm_add_box_uv_g(bm, (hx, 1.15, -6.00), (0.24, 0.56, 0.04), 1, UV_SIGN_SW_RED)

    # Streamlined Rooftop HVAC Pod (Y = 3.26..3.60m, centered atop roof!)
    gc.bm_add_box_uv_g(bm, (0.0, 3.43, -0.35), (1.76, 0.34, 4.40), 0, UV_TR_WHITE_ALU, skip_bottom=True)

    # Side rearview mirrors
    for sx in (-1.34, 1.34):
        gc.bm_add_box_uv_g(bm, (sx, 2.38, 5.75), (0.14, 0.42, 0.18), 1, UV_SIGN_SW_NAVY)

    # 4 Realistic 3D Wheels resting flush at Y = 0.00m (r = 0.52m, centered at Y = 0.52m!)
    for wx in (-1.08, 1.08):
        for wz in (3.55, -3.45):
            gc.bm_add_cyl_uv_g(bm, (wx, 0.52, wz), 0.52, 0.52, 0.34, axis_g="X", segs=12, mat_idx=1, uv_box=UV_SIGN_SW_NAVY)
            gc.bm_add_cyl_uv_g(bm, (wx + (0.05 if wx > 0 else -0.05), 0.52, wz), 0.28, 0.28, 0.28, axis_g="X", segs=8, mat_idx=2, uv_box=UV_MAT_ZINC_CORR)

    return gc.export_world_glb(
        "Prop_VN_ParkedCoach", bm, [m_tr, m_sign, m_roof],
        os.path.join(PROPS_DIR, "prop_vn_parked_coach.glb"),
        orm_mat_map=ORM_MAP,
    )


def build_24_prop_vn_roadwork_barrier():
    """24. prop_vn_roadwork_barrier.glb (W=4.0m, H=1.9m, <= 300 tris — Red/White Chevron + CONG TRUONG PHIA TRUOC)."""
    gc.clear_scene_safely()
    m_sign = make_mat_signs_props(True)
    m_roof = make_mat_materials_roof()
    bm = bmesh.new()

    # Twin heavy galvanized steel A-frame trestle legs & weighted concrete foot blocks (Y = 0.00m!)
    for lx in (-1.70, 1.70):
        # Weighted concrete stabilizer block flush at Y = 0.0..0.24m
        gc.bm_add_box_uv_g(bm, (lx, 0.12, 0.0), (0.34, 0.24, 0.78), 1, UV_MAT_CONCRETE, skip_bottom=True)
        # Angled steel A-frame legs rising to Y = 1.75m
        gc.bm_add_beam_g(bm, (lx, 0.20, 0.34), (lx, 1.74, 0.06), 0.075, 1, UV_MAT_ZINC_CORR)
        gc.bm_add_beam_g(bm, (lx, 0.20, -0.34), (lx, 1.74, -0.06), 0.075, 1, UV_MAT_ZINC_CORR)
        # Horizontal lower crossbar tie
        gc.bm_add_box_uv_g(bm, (lx, 0.58, 0.0), (0.07, 0.07, 0.56), 1, UV_MAT_ZINC_CORR)

    # Double-sided Red/White Chevron + "CONG TRUONG PHIA TRUOC" board (W = 4.00m, H = 1.06m, Y = 0.68..1.74m)
    add_sign_panel_double(bm, 0.0, 1.21, 0.0, 4.00, 1.06, 0.12, 0, UV_SIGN_ROADWORK, UV_SIGN_SW_RED, "Z", True)

    # Twin top amber/orange roadwork warning beacon lamps (Y = 1.74..1.90m!)
    for bx in (-1.55, 1.55):
        gc.bm_add_cyl_uv_g(bm, (bx, 1.82, 0.0), 0.085, 0.072, 0.16, axis_g="Y", segs=8, mat_idx=0, uv_box=UV_SIGN_SW_ORANGE)

    return gc.export_world_glb(
        "Prop_VN_RoadworkBarrier", bm, [m_sign, m_roof],
        os.path.join(PROPS_DIR, "prop_vn_roadwork_barrier.glb"),
        orm_mat_map=ORM_MAP,
    )


# ===========================================================================
# RUNNER & CYCLES VISUAL QA CONTACT SHEETS (_staging/world_vn_qa/)
# ===========================================================================
def build_all_24_glbs():
    builders = [
        # 7 Landmarks
        build_01_hero_bxmd_moi_terminal,
        build_02_hero_bxmd_gate,
        build_03_hero_metro_suoi_tien,
        build_04_hero_metro_viaduct_span,
        build_05_hero_bv_ung_buou_cs2,
        build_06_hero_red_showroom_corner,
        build_07_hero_gantry_qcvn_km01,
        # 7 Buildings
        build_08_kit_vn_townhouse_a,
        build_09_kit_vn_townhouse_b,
        build_10_kit_vn_townhouse_c,
        build_11_kit_vn_corner_cafe,
        build_12_kit_vn_shop_steel_depot,
        build_13_kit_vn_machinery_yard,
        build_14_kit_vn_highrise_tower,
        # 4 Foliage
        build_15_tree_vn_oil_shade,
        build_16_tree_vn_royal_palm,
        build_17_shrub_vn_bougainvillea,
        build_18_shrub_vn_conical_bxmd,
        # 6 Street Props
        build_19_prop_vn_traffic_light,
        build_20_prop_vn_lamp_y_arm,
        build_21_prop_vn_lamp_single_curved,
        build_22_prop_vn_utility_pole,
        build_23_prop_vn_parked_coach,
        build_24_prop_vn_roadwork_barrier,
    ]
    print("=== BUILDING ALL 24 PHOTOREALISTIC STAGE-1 GLBs (ADR-0008 Rev 4) ===")
    results = [fn() for fn in builders]
    gc.clear_scene_safely()
    tot_tris = sum(r["tris"] for r in results)
    tot_mb = sum(r["bytes"] for r in results) / (1024.0 * 1024.0)
    print(f"=== COMPLETE: {len(results)}/24 GLBs | Total Tris={tot_tris:,d} | GLB Disk={tot_mb:.2f} MB ===")
    return results


def render_qa_contact_sheets():
    """Re-import all 24 GLBs & render 2 high-res Cycles QA sheets strictly to _staging/world_vn_qa/."""
    os.makedirs(QA_DIR, exist_ok=True)

    def setup_scene(sun_energy=3.2, res_x=1600, res_y=900):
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

        scene.world = bpy.data.worlds.new("QA_Km01_World")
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

        bpy.ops.mesh.primitive_plane_add(size=420.0, location=(0.0, 0.0, -0.02))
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

    def render_cam(cam_loc, target, fname: str, lens: float = 34.0):
        cd = bpy.data.cameras.new("QA_Cam")
        cd.lens = lens
        cd.clip_end = 800.0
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

    # Sheet 1: ALL 7 Hero Landmarks cleanly framed with zero edge cropping!
    setup_scene(sun_energy=3.3)
    import_glb("landmarks/hero_bxmd_moi_terminal.glb", (-42.0, 42.0, 0.0))
    import_glb("landmarks/hero_bv_ung_buou_cs2.glb", (24.0, 46.0, 0.0))
    import_glb("landmarks/hero_metro_suoi_tien.glb", (66.0, 56.0, 0.0), rot_z_deg=-68.0)
    import_glb("landmarks/hero_bxmd_gate.glb", (-46.0, -8.0, 0.0))
    import_glb("landmarks/hero_red_showroom_corner.glb", (-17.0, -6.0, 0.0), rot_z_deg=26.0)
    import_glb("landmarks/hero_metro_viaduct_span.glb", (12.0, -8.0, 0.0), rot_z_deg=65.0)
    import_glb("landmarks/hero_gantry_qcvn_km01.glb", (44.0, -8.0, 0.0))
    render_cam((6.0, -124.0, 28.0), (6.0, 12.0, 9.5), "km01_heroes_qa.png", lens=28.0)

    # Sheet 2: ALL 7 Architectural Buildings + 4 Organic Foliage + 6 Street Props cleanly framed!
    setup_scene(sun_energy=3.4)
    # Back row: Highrise Tower + 6 low-rise buildings
    import_glb("buildings/kit_vn_highrise_tower.glb", (34.0, 38.0, 0.0))
    import_glb("buildings/kit_vn_townhouse_a.glb", (-40.0, 10.0, 0.0))
    import_glb("buildings/kit_vn_townhouse_b.glb", (-31.5, 10.0, 0.0))
    import_glb("buildings/kit_vn_townhouse_c.glb", (-22.0, 10.0, 0.0))
    import_glb("buildings/kit_vn_corner_cafe.glb", (-11.0, 10.0, 0.0), rot_z_deg=24.0)
    import_glb("buildings/kit_vn_shop_steel_depot.glb", (4.0, 10.0, 0.0))
    import_glb("buildings/kit_vn_machinery_yard.glb", (25.0, 10.0, 0.0))
    # Front row: 4 Organic Foliage + 6 Street Props spaced cleanly (no lamp blocking Steel Depot sign!)
    import_glb("foliage/tree_vn_oil_shade.glb", (-35.0, -16.0, 0.0))
    import_glb("foliage/tree_vn_royal_palm.glb", (-26.0, -16.0, 0.0))
    import_glb("foliage/shrub_vn_bougainvillea.glb", (-19.0, -18.5, 0.0))
    import_glb("foliage/shrub_vn_conical_bxmd.glb", (-15.5, -18.5, 0.0))
    import_glb("props/prop_vn_traffic_light.glb", (-6.0, -17.0, 0.0))
    import_glb("props/prop_vn_lamp_y_arm.glb", (-1.0, -17.0, 0.0))
    import_glb("props/prop_vn_lamp_single_curved.glb", (11.5, -17.0, 0.0))
    import_glb("props/prop_vn_utility_pole.glb", (15.5, -17.0, 0.0))
    import_glb("props/prop_vn_parked_coach.glb", (24.0, -16.0, 0.0), rot_z_deg=-64.0)
    import_glb("props/prop_vn_roadwork_barrier.glb", (34.5, -18.0, 0.0))
    render_cam((0.0, -84.0, 21.0), (0.0, 6.0, 9.5), "km01_buildings_trees_qa.png", lens=28.0)
    gc.clear_scene_safely()


def main():
    args = sys.argv[1:]
    if "--" in args:
        args = args[args.index("--") + 1:]
    if "--qa-only" in args:
        render_qa_contact_sheets()
        return
    build_all_24_glbs()
    if "--qa-renders" in args:
        render_qa_contact_sheets()


if __name__ == "__main__":
    main()
