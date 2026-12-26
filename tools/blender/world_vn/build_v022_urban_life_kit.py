#!/usr/bin/env python3
"""v0.2.2 Km 01 Realism Upgrade - Urban Life & Alley Shophouse 3D Asset Kit Builder.

Authority: ADR-0008 Rev 5.2 (+8 Bespoke Street-View 3D GLBs -> 141 Total World VN GLBs).
Builds ALL 8 brand-new GLBs into assets/world_vn/{buildings,props}/ referencing ONLY existing
precompiled Square PoT PBR textures in assets/world_vn/textures/ via external relative URIs
(+0.00 MB extra VRAM!).

STRICT STAGE 3+ NEUTRALITY:
  - ZERO political flags, party/state/military/religious emblems or slogans.
  - ZERO real-world copyrighted brands, vehicle badges, or real business names.
  - ALL assets ground-seated at Y = 0.0, front facing +Z in Godot coordinates, doubleSided = false.

Run via Blender 5.3 MCP (execute_blender_code) or headless Blender 5.3 CLI:
  "C:/Program Files/Blender Foundation/Blender 5.3/blender.exe" --background --python tools/blender/world_vn/build_v022_urban_life_kit.py -- --qa-renders

NEVER calls bpy.ops.wm.read_factory_settings(); always uses glb_common.clear_scene_safely().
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

BUILDINGS_DIR = gc.BUILDINGS_DIR
PROPS_DIR = gc.PROPS_DIR
QA_DIR = gc.QA_DIR

os.makedirs(BUILDINGS_DIR, exist_ok=True)
os.makedirs(PROPS_DIR, exist_ok=True)
os.makedirs(QA_DIR, exist_ok=True)


# ===========================================================================
# EXACT UV MAP CONTRACT (Reusing Existing assets/world_vn/textures/ -> +0 VRAM)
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

UV_RES_TRAD_MINT = (0.510, 0.010, 0.990, 0.490)
UV_RES_TRAD_WIN = (0.625, 0.140, 0.875, 0.355)
UV_RES_MINT_WALL = (0.540, 0.385, 0.720, 0.475)
UV_RES_OCHRE_WALL = (0.785, 0.385, 0.960, 0.475)

# 2. mat_facades_com (vn_facades_com_albedo.jpg)
UV_COM_GLASS_1F = (0.032, 0.520, 0.228, 0.642)       # Pure glass 1F storefront bay (ZERO red pillar!)
UV_COM_GLASS_BAY = (0.032, 0.520, 0.228, 0.768)      # Pure glass commercial bay (ZERO red pillar!)
UV_COM_CAFE_GATE = (0.042, 0.028, 0.458, 0.318)
UV_COM_AWNING_STRIPE = (0.028, 0.326, 0.472, 0.388)
UV_COM_PEACH_WALL = (0.060, 0.415, 0.440, 0.478)
UV_COM_OFFICE_STRIP = (0.512, 0.512, 0.988, 0.988)

# 3. mat_km02_suburban (vn_km02_suburban_albedo.jpg)
UV_SUB_CONC_FULL = (0.008, 0.508, 0.492, 0.990)
UV_SUB_CONC_TOP = (0.008, 0.742, 0.492, 0.958)
UV_SUB_CONC_BOT = (0.008, 0.508, 0.492, 0.722)
UV_SUB_CONC_WALL = (0.205, 0.775, 0.298, 0.915)
UV_SUB_THAI_BLUE = (0.514, 0.922, 0.986, 0.982)
UV_SUB_MOD_UPPER = (0.510, 0.736, 0.990, 0.914)
UV_SUB_SHUTTER = (0.538, 0.508, 0.724, 0.670)
UV_SUB_BREEZE = (0.778, 0.580, 0.976, 0.668)
UV_SUB_CREAM = (0.772, 0.508, 0.980, 0.568)
UV_SUB_TIN_AWNING = (0.008, 0.348, 0.492, 0.395)
UV_SUB_OCHRE_WALL = (0.578, 0.145, 0.922, 0.252)

# 4. mat_km03_tanvan_urban (vn_km03_tanvan_urban_albedo.jpg)
UV_TV_TH_FULL = (0.008, 0.508, 0.492, 0.990)
UV_TV_TH_UPPER = (0.008, 0.705, 0.492, 0.990)
UV_TV_TH_LOWER = (0.008, 0.508, 0.492, 0.698)
UV_TV_TH_CREAM = (0.212, 0.918, 0.260, 0.982)
UV_TV_SH_UPPER = (0.508, 0.656, 0.990, 0.946)
UV_TV_SH_LOWER = (0.508, 0.508, 0.990, 0.646)
UV_TV_SH_SAGE = (0.510, 0.666, 0.590, 0.896)
UV_TV_BLUE_TIN = (0.008, 0.364, 0.492, 0.490)
UV_TV_TARP_AWN = (0.012, 0.272, 0.486, 0.328)

# 5. mat_materials_roof (vn_materials_roof_albedo.jpg)
UV_MAT_PLASTER = (0.010, 0.510, 0.490, 0.990)
UV_MAT_CLAY_TILE = (0.510, 0.510, 0.990, 0.990)
UV_MAT_GREEN_CORR = (0.010, 0.010, 0.240, 0.490)
UV_MAT_ZINC_CORR = (0.260, 0.010, 0.490, 0.490)
UV_MAT_CONCRETE = (0.510, 0.260, 0.990, 0.490)
UV_MAT_BLUE_CORR = (0.510, 0.010, 0.990, 0.240)

# 6. mat_km05_vungtau_bienhoa (vn_km05_vungtau_bienhoa_albedo.jpg)
UV_VT_GLASS_1F = (0.010, 0.510, 0.490, 0.672)
UV_VT_ACP_WHITE = (0.510, 0.510, 0.990, 0.990)
UV_VT_CORR_SILVER = (0.508, 0.342, 0.992, 0.492)

# 7. mat_km02_industrial (vn_km02_industrial_albedo.jpg)
UV_IND_LOUVER = (0.315, 0.790, 0.488, 0.854)
UV_IND_STEEL_BLUE = (0.258, 0.165, 0.490, 0.486)
UV_IND_WHITE_ALU = (0.512, 0.908, 0.988, 0.990)
UV_IND_TIRE = (0.510, 0.208, 0.742, 0.292)
UV_IND_GLASS_TOP = (0.510, 0.716, 0.742, 0.846)
UV_IND_TINT_CLEAN = (0.525, 0.735, 0.618, 0.835)     # Clean dark automotive tinted glass (ZERO window mullions!)

# 8. mat_km05_signs_props (100% Text-Free & Brand-Free Solid Color Swatches ONLY!)
UV_S5_SW_ORANGE = (0.258, 0.140, 0.335, 0.210)
UV_S5_SW_WHITE = (0.358, 0.140, 0.432, 0.210)
UV_S5_SW_TEAL = (0.520, 0.970, 0.600, 0.985)
UV_S5_SW_NAVY = (0.020, 0.835, 0.100, 0.848)
UV_S5_SW_ROYAL = (0.520, 0.695, 0.600, 0.708)
UV_S5_SW_RED = (0.520, 0.226, 0.620, 0.252)
UV_S5_SW_YELLOW = (0.520, 0.761, 0.620, 0.768)

# 9. mat_foliage_bark (vn_foliage_bark_albedo.jpg — left half dark organic topsoil)
UV_BARK_SOIL = (0.010, 0.010, 0.490, 0.990)


# ===========================================================================
# SHARED PBR MATERIAL FACTORIES
# ===========================================================================
ORM_MAP = {
    "mat_facades_res": "vn_facades_res_orm.png",
    "mat_facades_com": "vn_facades_com_orm.png",
    "mat_km02_suburban": "vn_km02_suburban_orm.png",
    "mat_km03_tanvan_urban": "vn_km03_tanvan_urban_orm.png",
    "mat_materials_roof": "vn_materials_roof_orm.png",
    "mat_km05_vungtau_bienhoa": "vn_km05_vungtau_bienhoa_orm.png",
    "mat_km02_industrial": "vn_km02_industrial_orm.png",
}


def make_mat_facades_res(emission_strength: float = 0.14):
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


def make_mat_facades_com(emission_strength: float = 0.14):
    return gc.make_pbr_mat(
        "mat_facades_com",
        albedo_file="vn_facades_com_albedo.jpg",
        normal_file="vn_facades_com_normal.png",
        orm_file="vn_facades_com_orm.png",
        emissive_file="vn_facades_com_emissive.png" if emission_strength > 0.0 else None,
        emission_strength=emission_strength,
        normal_strength=0.88,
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
        normal_strength=0.88,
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


def make_mat_vungtau(emission_strength: float = 0.0):
    return gc.make_pbr_mat(
        "mat_km05_vungtau_bienhoa",
        albedo_file="vn_km05_vungtau_bienhoa_albedo.jpg",
        normal_file="vn_km05_vungtau_bienhoa_normal.png",
        orm_file="vn_km05_vungtau_bienhoa_orm.png",
        emissive_file="vn_km05_vungtau_bienhoa_emissive.png" if emission_strength > 0.0 else None,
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
        normal_strength=0.86,
        double_sided=False,
    )


def make_mat_swatches(roughness: float = 0.36, metallic: float = 0.14):
    return gc.make_pbr_mat(
        "mat_km05_signs_props",
        albedo_file="vn_km05_signs_props_albedo.jpg",
        emissive_file=None,
        emission_strength=0.0,
        metallic=metallic,
        roughness=roughness,
        double_sided=False,
    )


def make_mat_soil_bark():
    return gc.make_pbr_mat(
        "mat_foliage_bark",
        albedo_file="vn_foliage_bark_albedo.jpg",
        normal_file="vn_foliage_bark_normal.png",
        metallic=0.0,
        roughness=0.92,
        normal_strength=0.95,
        double_sided=False,
    )


# ===========================================================================
# COMPACT 3D GEOMETRY HELPERS (Godot Space, Outward CCW, Zero Flat Slabs)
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
    """3-sided lightweight strut (6 tris) without hidden end caps."""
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


def add_loft_prism_g(bm, bot_xz, y0, top_xz, y1, uv_side, uv_cap, mat_idx=0, cap_top=True, cap_bottom=False):
    """Loft matching CCW XZ rings from y0 to y1 into a watertight tapered solid."""
    n = len(bot_xz)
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


def add_sloped_awning_z(bm, x0, x1, y_front, z_front, y_back, z_back, thick, mat_top, uv_top, mat_trim, uv_trim):
    """Watertight 3D projecting corrugated/striped awning slab sloping down toward +Z (12 tris)."""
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


def add_lowpoly_gable(bm, cx, cz, w, d, y_eave, ridge_h, mat_roof, uv_roof, mat_wall, uv_wall):
    """Crisp watertight pitched gable roof (front/back slopes + side gable triangles = 8 tris!)."""
    hx, hz = w * 0.5, d * 0.5
    u0, v0, u1, v1 = uv_wall
    um = 0.5 * (u0 + u1)
    fl, fr = (cx - hx, y_eave, cz + hz), (cx + hx, y_eave, cz + hz)
    br, bl = (cx + hx, y_eave, cz - hz), (cx - hx, y_eave, cz - hz)
    rl, rr = (cx - hx, y_eave + ridge_h, cz), (cx + hx, y_eave + ridge_h, cz)
    gc.bm_add_quad_g(bm, fl, fr, rr, rl, uv_roof, mat_roof)
    gc.bm_add_quad_g(bm, br, bl, rl, rr, uv_roof, mat_roof)
    add_tri_g(bm, fr, br, rr, (u0, v0), (u1, v0), (um, v1), mat_wall)
    add_tri_g(bm, bl, fl, rl, (u0, v0), (u1, v0), (um, v1), mat_wall)


def add_compact_inox_tank(bm, cx, y_base, cz, mat_metal, uv_metal, radius=0.44, length=1.42):
    """Iconic Vietnamese rooftop cylindrical horizontal Inox water tank on 2 steel cradle legs (~36 tris)."""
    # Horizontal 6-segment stainless cylinder (20 tris)
    cy = y_base + 0.24 + radius
    gc.bm_add_cyl_uv_g(bm, (cx, cy, cz), radius, radius, length, axis_g="X", segs=6, mat_idx=mat_metal, uv_box=uv_metal)
    # Two slim metal support cradle frames (2 x 8 = 16 tris)
    for lx in (cx - length * 0.30, cx + length * 0.30):
        gc.bm_add_box_uv_g(bm, (lx, y_base + 0.14, cz), (0.08, 0.28, radius * 1.45), mat_metal, uv_metal, skip_bottom=True, skip_top=True)


def add_compact_ac_unit(bm, cx, cy, z_wall, mat_box, uv_box, mat_grille, uv_grille):
    """3D exterior AC condenser unit mounted on +Z facade (14 tris)."""
    gc.bm_add_box_uv_g(
        bm, (cx, cy, z_wall + 0.16), (0.76, 0.54, 0.32), mat_box,
        uv_front=uv_box, uv_back=uv_box, uv_left=uv_box, uv_right=uv_box, uv_top=uv_box, uv_bottom=uv_box,
    )
    # Dark fan grille face on front (+Z)
    gc.bm_add_quad_g(
        bm,
        (cx - 0.30, cy - 0.20, z_wall + 0.33),
        (cx + 0.12, cy - 0.20, z_wall + 0.33),
        (cx + 0.12, cy + 0.20, z_wall + 0.33),
        (cx - 0.30, cy + 0.20, z_wall + 0.33),
        uv_grille, mat_grille,
    )


def add_recessed_shophouse_unit(
    bm,
    x0: float,
    x1: float,
    z_back: float,
    z_front: float,
    floor_ys: list,
    mat_wall: int,
    uv_wall,
    uv_back_wall,
    mat_shop: int,
    uv_shop,
    mat_upper: int,
    uv_upper,
    mat_roof: int,
    uv_roof,
    mat_rail: int,
    uv_rail,
    awning_z_tip: float,
    mat_awning: int,
    uv_awning,
    roof_type: str = "gable",
    roof_peak_y: float = 10.0,
    include_ac: bool = True,
    include_tank: bool = True,
):
    """Build one sculpted Vietnamese shophouse bay inside a continuous shoulder-to-shoulder row.

    Features real recessed ground shopfront, recessed upper balcony alcoves with floor slabs &
    iron railings, projecting sloped corrugated/striped awning, AC condenser box, pitched/terrace roof,
    rooftop cylindrical Inox water tank, and solid textured rear/side facades (ZERO flat slabs!).
    """
    w = x1 - x0
    cx = 0.5 * (x0 + x1)
    y_eave = floor_ys[-1]
    recess_g = 0.55   # Real ground-floor shopfront recess depth!
    recess_u = 0.72   # Real upper-floor balcony alcove depth!
    pil_w = 0.42      # Flanking full-height structural pilasters framing recessed bays

    # 1. Rear solid structural core (Z = z_back .. z_front - recess_u) covering full height to y_eave
    z_core_front = z_front - recess_u
    d_core = z_core_front - z_back
    cz_core = 0.5 * (z_back + z_core_front)
    gc.bm_add_box_uv_g(
        bm, (cx, y_eave * 0.5, cz_core), (w, y_eave, d_core), mat_wall,
        uv_front=uv_wall, uv_back=uv_back_wall,
        uv_left=uv_wall, uv_right=uv_wall,
        uv_top=uv_wall,
        skip_bottom=True,
        skip_top=(roof_type == "gable"),
    )

    # Full-height flanking masonry pilasters framing both ground shopfront & upper recessed balconies!
    for px in (x0 + pil_w * 0.5, x1 - pil_w * 0.5):
        gc.bm_add_box_uv_g(
            bm, (px, y_eave * 0.5, 0.5 * (z_core_front + z_front)),
            (pil_w, y_eave, recess_u), mat_wall, uv_wall, skip_bottom=True, skip_top=True,
        )

    # 2. Ground-Floor Recessed Shopfront (Y = 0.0 .. floor_ys[1])
    y_g1 = floor_ys[1]
    z_shop_face = z_front - recess_g
    # Recessed roller-shutter / glass shopfront plane (proud of core, recessed from street line)
    gc.bm_add_quad_g(
        bm,
        (x0 + pil_w, 0.0, z_shop_face),
        (x1 - pil_w, 0.0, z_shop_face),
        (x1 - pil_w, y_g1 - 0.30, z_shop_face),
        (x0 + pil_w, y_g1 - 0.30, z_shop_face),
        uv_shop, mat_shop,
    )
    # Shopfront fascia lintel above shutter
    gc.bm_add_box_uv_g(
        bm, (cx, y_g1 - 0.18, 0.5 * (z_shop_face + z_front)),
        (w - 2.0 * pil_w, 0.36, recess_g), mat_wall, uv_wall, skip_top=True,
    )

    # 3. Protruding Sloped Awning over Ground Shopfront (+Z to awning_z_tip)
    add_sloped_awning_z(
        bm, x0 + 0.14, x1 - 0.14,
        y_g1 - 0.85, awning_z_tip,
        y_g1 - 0.25, z_front - 0.04,
        0.09, mat_awning, uv_awning, mat_roof, UV_MAT_ZINC_CORR,
    )
    # Twin diagonal steel awning brace struts
    for sx in (x0 + 0.65, x1 - 0.65):
        add_lite_strut(bm, (sx, y_g1 - 1.28, z_front - 0.04), (sx, y_g1 - 0.88, awning_z_tip - 0.12), 0.055, mat_roof, UV_MAT_ZINC_CORR)

    # 4. Upper Floors: Recessed Balconies w/ Cantilevered Concrete Slabs & Slim Iron Railings
    n_upper = len(floor_ys) - 2
    for fi in range(n_upper):
        y0 = floor_ys[fi + 1]
        y1 = floor_ys[fi + 2]
        z_balc_edge = z_front + 0.34
        # Projecting balcony floor slab
        gc.bm_add_box_uv_g(
            bm, (cx, y0 + 0.11, 0.5 * (z_core_front + z_balc_edge)),
            (w - 0.08, 0.22, z_balc_edge - z_core_front), mat_wall, uv_wall,
        )
        # Recessed upper balcony doors & window facade seated cleanly at z_core_front + 0.03
        gc.bm_add_quad_g(
            bm,
            (x0 + pil_w, y0 + 0.22, z_core_front + 0.03),
            (x1 - pil_w, y0 + 0.22, z_core_front + 0.03),
            (x1 - pil_w, y1 - 0.22, z_core_front + 0.03),
            (x0 + pil_w, y1 - 0.22, z_core_front + 0.03),
            uv_upper, mat_upper,
        )
        # Balcony top handrail + slim lower curb + 2 vertical posts (crisp 3D railing!)
        rail_y = y0 + 1.08
        gc.bm_add_box_uv_g(bm, (cx, rail_y, z_balc_edge - 0.05), (w - 0.24, 0.08, 0.08), mat_rail, uv_rail)
        gc.bm_add_box_uv_g(bm, (cx, y0 + 0.42, z_balc_edge - 0.05), (w - 0.24, 0.38, 0.10), mat_wall, uv_wall, skip_bottom=True)
        for rx in (x0 + 0.36, x1 - 0.36):
            gc.bm_add_box_uv_g(bm, (rx, y0 + 0.84, z_balc_edge - 0.05), (0.06, 0.48, 0.06), mat_rail, uv_rail, skip_bottom=True, skip_top=True)

    # Top front cornice eyebrow capping the uppermost floor
    gc.bm_add_box_uv_g(
        bm, (cx, y_eave - 0.12, 0.5 * (z_core_front + z_front + 0.36)),
        (w, 0.24, z_front + 0.36 - z_core_front), mat_wall, uv_wall,
    )

    # 5. AC Condenser Box mounted on upper facade cheek/balcony wall
    if include_ac and n_upper >= 1:
        ac_y = floor_ys[1] + 0.68
        add_compact_ac_unit(bm, x1 - 0.88, ac_y, z_front - 0.04, mat_roof, UV_MAT_PLASTER, mat_rail, uv_rail)

    # 6. Roof Silhouette (Pitched Gable or Parapeted Rooftop Terrace) + Inox Water Tank
    # Keep roof strictly within z_back (-5.75m) .. z_front + 0.35 (+4.80m) so D_Z == 11.50m exact!
    if roof_type == "gable":
        ridge_h = max(0.95, roof_peak_y - y_eave)
        z_r_min = z_back
        z_r_max = z_front + 0.35
        add_lowpoly_gable(
            bm, cx, 0.5 * (z_r_min + z_r_max), w - 0.04, z_r_max - z_r_min,
            y_eave, ridge_h, mat_roof, uv_roof, mat_wall, uv_wall,
        )
        if include_tank:
            add_compact_inox_tank(bm, cx + 0.65, y_eave + 0.02, z_back + 1.55, mat_roof, UV_MAT_ZINC_CORR, radius=0.38, length=1.32)
    else:
        # Flat rooftop terrace with perimeter parapet, stair bulkhead & Inox water tank hitting exact roof_peak_y!
        par_h = 0.82
        gc.bm_add_box_uv_g(bm, (cx, y_eave + par_h * 0.5, z_front - 0.12), (w - 0.06, par_h, 0.22), mat_wall, uv_wall, skip_bottom=True)
        gc.bm_add_box_uv_g(bm, (cx, y_eave + par_h * 0.5, z_back + 0.12), (w - 0.06, par_h, 0.22), mat_wall, uv_wall, skip_bottom=True)
        tank_r = 0.40
        tank_total_h = 0.24 + 2.0 * tank_r  # 1.04m
        bh_h = max(0.75, roof_peak_y - y_eave - tank_total_h)
        gc.bm_add_box_uv_g(bm, (cx - 0.55, y_eave + bh_h * 0.5, z_back + 2.40), (w * 0.56, bh_h, 3.30), mat_wall, uv_wall, skip_bottom=True)
        if include_tank:
            add_compact_inox_tank(bm, cx - 0.25, y_eave + bh_h, z_back + 2.20, mat_roof, UV_MAT_ZINC_CORR, radius=tank_r, length=1.38)


# ===========================================================================
# 1. kit_vn_alley_shophouse_row_a.glb (26.0m W x 11.5m D, <= 1,100 tris)
# ===========================================================================
def build_01_kit_vn_alley_shophouse_row_a():
    """4 continuous shoulder-to-shoulder attached Vietnamese shophouses (6.5m each):
    2F 7.8m, 3F 11.2m, 4F 14.0m, 3F 10.6m — recessed roller-shutter ground shops, protruding
    corrugated metal awnings, recessed upper balconies w/ railings, AC condenser boxes,
    varied tiled/corrugated pitched roofs, rooftop Inox water tanks & textured back walls.
    """
    gc.clear_scene_safely()
    m_res = make_mat_facades_res(0.14)    # 0
    m_com = make_mat_facades_com(0.14)    # 1
    m_tv = make_mat_tanvan(0.14)          # 2
    m_roof = make_mat_materials_roof()    # 3
    bm = bmesh.new()

    # Exact footprint: X in [-13.00 .. +13.00] (26.0m), Z in [-5.75 .. +5.75] (11.5m)!
    # Rear masonry wall at Z = -5.75; front building line at Z = +4.45; awnings reach Z = +5.75!
    z_back = -5.75
    z_front = 4.45
    awning_tip = 5.75

    # Unit 1: X=[-13.0..-6.5], 2F H=7.80m (eave 6.50m + terracotta clay-tile gable peak 7.80m)
    add_recessed_shophouse_unit(
        bm, -13.0, -6.5, z_back, z_front, [0.0, 3.45, 6.50],
        mat_wall=0, uv_wall=UV_RES_CREAM_STUCCO, uv_back_wall=UV_RES_TRAD_MINT,
        mat_shop=0, uv_shop=UV_RES_SHUTTER_ONLY,
        mat_upper=0, uv_upper=UV_RES_CREAM_BALC,
        mat_roof=3, uv_roof=UV_MAT_CLAY_TILE,
        mat_rail=0, uv_rail=UV_RES_DARK_TILE,
        awning_z_tip=awning_tip, mat_awning=3, uv_awning=UV_MAT_BLUE_CORR,
        roof_type="gable", roof_peak_y=7.80, include_ac=True, include_tank=True,
    )

    # Unit 2: X=[-6.5..0.0], 3F H=11.20m (eave 9.80m + green corrugated pitched gable peak 11.20m)
    add_recessed_shophouse_unit(
        bm, -6.5, 0.0, z_back, z_front, [0.0, 3.55, 6.65, 9.80],
        mat_wall=2, uv_wall=UV_TV_TH_CREAM, uv_back_wall=UV_TV_TH_UPPER,
        mat_shop=2, uv_shop=UV_TV_TH_LOWER,
        mat_upper=2, uv_upper=UV_TV_TH_UPPER,
        mat_roof=3, uv_roof=UV_MAT_GREEN_CORR,
        mat_rail=0, uv_rail=UV_RES_DARK_TILE,
        awning_z_tip=awning_tip - 0.05, mat_awning=3, uv_awning=UV_MAT_GREEN_CORR,
        roof_type="gable", roof_peak_y=11.20, include_ac=True, include_tank=True,
    )

    # Unit 3: X=[0.0..+6.5], 4F H=14.00m (eave 12.10m + rooftop bulkhead + Inox tank topping 14.00m)
    add_recessed_shophouse_unit(
        bm, 0.0, 6.5, z_back, z_front, [0.0, 3.40, 6.30, 9.20, 12.10],
        mat_wall=0, uv_wall=UV_RES_MOD_WALL, uv_back_wall=UV_RES_MOD_GREY,
        mat_shop=2, uv_shop=UV_TV_SH_LOWER,
        mat_upper=0, uv_upper=UV_RES_MOD_GREY,
        mat_roof=3, uv_roof=UV_MAT_ZINC_CORR,
        mat_rail=0, uv_rail=UV_RES_DARK_TILE,
        awning_z_tip=awning_tip - 0.02, mat_awning=3, uv_awning=UV_MAT_ZINC_CORR,
        roof_type="terrace", roof_peak_y=14.00, include_ac=True, include_tank=True,
    )

    # Unit 4: X=[+6.5..+13.0], 3F H=10.60m (eave 9.35m + cobalt-blue corrugated pitched gable peak 10.60m)
    add_recessed_shophouse_unit(
        bm, 6.5, 13.0, z_back, z_front, [0.0, 3.35, 6.35, 9.35],
        mat_wall=1, uv_wall=UV_COM_PEACH_WALL, uv_back_wall=UV_COM_OFFICE_STRIP,
        mat_shop=1, uv_shop=UV_COM_CAFE_GATE,
        mat_upper=0, uv_upper=UV_RES_TRAD_MINT,
        mat_roof=3, uv_roof=UV_MAT_BLUE_CORR,
        mat_rail=0, uv_rail=UV_RES_DARK_TILE,
        awning_z_tip=awning_tip, mat_awning=1, uv_awning=UV_COM_AWNING_STRIPE,
        roof_type="gable", roof_peak_y=10.60, include_ac=True, include_tank=True,
    )

    return gc.export_world_glb(
        "Kit_VN_AlleyShophouseRow_A", bm, [m_res, m_com, m_tv, m_roof],
        os.path.join(BUILDINGS_DIR, "kit_vn_alley_shophouse_row_a.glb"),
        orm_mat_map=ORM_MAP,
    )


# ===========================================================================
# 2. kit_vn_alley_shophouse_row_b.glb (26.0m W x 11.5m D, <= 1,100 tris)
# ===========================================================================
def build_02_kit_vn_alley_shophouse_row_b():
    """Distinct alternate 4-unit shoulder-to-shoulder Vietnamese townhouse/shophouse terrace
    (widths 6.0 / 7.0 / 6.5 / 6.5m; heights 3F 10.8m, 2F 7.4m, 3F 11.8m, 4F 13.6m):
    warm ochre/mint/cream/slate stucco & glass shopfronts, striped/corrugated awnings,
    recessed balconies, rooftop terraces & Inox tanks, textured back walls.
    """
    gc.clear_scene_safely()
    m_res = make_mat_facades_res(0.14)    # 0 (mint, ochre, cream, grey/slate, balconies)
    m_com = make_mat_facades_com(0.14)    # 1 (glass shopfronts, striped awning, office windows)
    m_sub = make_mat_suburban(0.14)       # 2 (ochre, cream, blue Thai tile, tin awning, breeze blocks)
    m_roof = make_mat_materials_roof()    # 3 (terracotta tiles, zinc/blue/green metal, plaster)
    bm = bmesh.new()

    z_back = -5.75
    z_front = 4.45
    awning_tip = 5.75

    # Unit 1: X=[-13.0..-7.0] (W=6.0m), 3F H=10.80m — Warm ochre stucco + glass shopfront + striped awning + blue Thai gable
    add_recessed_shophouse_unit(
        bm, -13.0, -7.0, z_back, z_front, [0.0, 3.45, 6.50, 9.50],
        mat_wall=2, uv_wall=UV_SUB_OCHRE_WALL, uv_back_wall=UV_SUB_CONC_TOP,
        mat_shop=1, uv_shop=UV_COM_GLASS_1F,
        mat_upper=0, uv_upper=UV_RES_CREAM_BALC,
        mat_roof=2, uv_roof=UV_SUB_THAI_BLUE,
        mat_rail=0, uv_rail=UV_RES_DARK_TILE,
        awning_z_tip=awning_tip, mat_awning=1, uv_awning=UV_COM_AWNING_STRIPE,
        roof_type="gable", roof_peak_y=10.80, include_ac=True, include_tank=True,
    )

    # Unit 2: X=[-7.0..0.0] (W=7.0m), 2F H=7.40m — Mint-green traditional Saigon townhouse + terracotta clay roof
    add_recessed_shophouse_unit(
        bm, -7.0, 0.0, z_back, z_front, [0.0, 3.30, 6.20],
        mat_wall=0, uv_wall=UV_RES_MINT_WALL, uv_back_wall=UV_RES_TRAD_MINT,
        mat_shop=1, uv_shop=UV_COM_CAFE_GATE,
        mat_upper=0, uv_upper=UV_RES_TRAD_MINT,
        mat_roof=3, uv_roof=UV_MAT_CLAY_TILE,
        mat_rail=0, uv_rail=UV_RES_DARK_TILE,
        awning_z_tip=awning_tip - 0.04, mat_awning=2, uv_awning=UV_SUB_TIN_AWNING,
        roof_type="gable", roof_peak_y=7.40, include_ac=True, include_tank=True,
    )

    # Unit 3: X=[0.0..+6.5] (W=6.5m), 3F H=11.80m — Cream stucco modern terrace house + rooftop terrace & Inox tank
    add_recessed_shophouse_unit(
        bm, 0.0, 6.5, z_back, z_front, [0.0, 3.45, 6.60, 9.85],
        mat_wall=2, uv_wall=UV_SUB_CREAM, uv_back_wall=UV_SUB_MOD_UPPER,
        mat_shop=0, uv_shop=UV_RES_SHUTTER_ONLY,
        mat_upper=2, uv_upper=UV_SUB_MOD_UPPER,
        mat_roof=3, uv_roof=UV_MAT_ZINC_CORR,
        mat_rail=0, uv_rail=UV_RES_DARK_TILE,
        awning_z_tip=awning_tip - 0.02, mat_awning=3, uv_awning=UV_MAT_GREEN_CORR,
        roof_type="terrace", roof_peak_y=11.80, include_ac=True, include_tank=True,
    )

    # Unit 4: X=[+6.5..+13.0] (W=6.5m), 4F H=13.60m — Slate/cool-grey 4F glass commercial townhouse + rooftop terrace
    add_recessed_shophouse_unit(
        bm, 6.5, 13.0, z_back, z_front, [0.0, 3.50, 6.35, 9.20, 12.00],
        mat_wall=0, uv_wall=UV_RES_MOD_WALL, uv_back_wall=UV_COM_OFFICE_STRIP,
        mat_shop=1, uv_shop=UV_COM_GLASS_BAY,
        mat_upper=0, uv_upper=UV_RES_MOD_GREY,
        mat_roof=3, uv_roof=UV_MAT_BLUE_CORR,
        mat_rail=0, uv_rail=UV_RES_DARK_TILE,
        awning_z_tip=awning_tip, mat_awning=3, uv_awning=UV_MAT_BLUE_CORR,
        roof_type="terrace", roof_peak_y=13.60, include_ac=True, include_tank=True,
    )

    return gc.export_world_glb(
        "Kit_VN_AlleyShophouseRow_B", bm, [m_res, m_com, m_sub, m_roof],
        os.path.join(BUILDINGS_DIR, "kit_vn_alley_shophouse_row_b.glb"),
        orm_mat_map=ORM_MAP,
    )


# ===========================================================================
# 3. kit_vn_belt2_neighborhood_block.glb (32.0m W x 18.0m D, <= 420 tris)
# ===========================================================================
def build_03_kit_vn_belt2_neighborhood_block():
    """Ultra-efficient Belt-2 sculpted Vietnamese residential neighborhood cluster:
    8 tightly packed multi-height roofed urban houses separated by a narrow shadowed central
    hem alley gap (2.4m wide), mixed terracotta red, corrugated blue, and zinc grey
    pitched/flat roofs + rooftop Inox tanks + textured facades on all 4 sides.
    """
    gc.clear_scene_safely()
    m_res = make_mat_facades_res(0.12)    # 0
    m_sub = make_mat_suburban(0.12)       # 1
    m_roof = make_mat_materials_roof()    # 2
    bm = bmesh.new()

    # Exact footprint: X in [-16.00 .. +16.00] (32.0m), Z in [-9.00 .. +9.00] (18.0m), Y = 0.0!
    # Shadowed central hem alleyway pavement strip (X in [-1.20 .. +1.20], Z in [-9.00 .. +9.00])
    gc.bm_add_box_uv_g(bm, (0.0, 0.03, 0.0), (2.40, 0.06, 18.00), 2, UV_MAT_CONCRETE, skip_bottom=True)

    # Helper to add one compact sculpted house with properly scaled multi-story facades + roof!
    def add_cluster_house(x0, x1, z0, z1, floor_ys, mat_w, uv_gf, uv_uf, uv_lr, roof_kind, mat_r, uv_r, has_tank=False, front_awning=False):
        w, d = x1 - x0, z1 - z0
        cx, cz = 0.5 * (x0 + x1), 0.5 * (z0 + z1)
        h_eave = floor_ys[-1]
        # Side & rear/top shell (skip front +Z so we can lay properly scaled per-story quads without stretched giant doors!)
        # Build left (-X), right (+X), back (-Z), and optional top (+Y)
        gc.bm_add_quad_g(bm, (x1, 0.0, z0), (x0, 0.0, z0), (x0, h_eave, z0), (x1, h_eave, z0), uv_uf, mat_w)
        gc.bm_add_quad_g(bm, (x1, 0.0, z1), (x1, 0.0, z0), (x1, h_eave, z0), (x1, h_eave, z1), uv_lr, mat_w)
        gc.bm_add_quad_g(bm, (x0, 0.0, z0), (x0, 0.0, z1), (x0, h_eave, z1), (x0, h_eave, z0), uv_lr, mat_w)
        if roof_kind != "gable":
            gc.bm_add_quad_g(bm, (x0, h_eave, z1), (x1, h_eave, z1), (x1, h_eave, z0), (x0, h_eave, z0), uv_lr, mat_w)
        # Properly proportioned per-floor front (+Z) quads so every story has authentic window/door scale!
        for fi in range(len(floor_ys) - 1):
            y0, y1 = floor_ys[fi], floor_ys[fi + 1]
            uv_f = uv_gf if fi == 0 else uv_uf
            gc.bm_add_quad_g(bm, (x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1), uv_f, mat_w)

        if roof_kind == "gable":
            ridge_h = 1.85
            add_lowpoly_gable(bm, cx, cz, w + 0.16, d + 0.24, h_eave, ridge_h, mat_r, uv_r, mat_w, uv_lr)
        else:
            bh_h = 1.40
            gc.bm_add_box_uv_g(
                bm, (cx - w * 0.15, h_eave + bh_h * 0.5, cz - d * 0.10),
                (w * 0.48, bh_h, d * 0.44), mat_w, uv_lr, skip_bottom=True,
            )
        if has_tank:
            ty = h_eave + (1.40 if roof_kind != "gable" else 0.02)
            tz = cz - d * 0.26 if roof_kind == "gable" else cz + d * 0.20
            add_compact_inox_tank(bm, cx + w * 0.14, ty, tz, 2, UV_MAT_ZINC_CORR, radius=0.42, length=1.40)
        if front_awning:
            # Projecting front shopfront awning (+0.52m proud of z1, strictly within Z <= +9.00m!)
            gc.bm_add_box_uv_g(bm, (cx, floor_ys[1] - 0.28, z1 + 0.26), (w - 0.30, 0.14, 0.56), 2, UV_MAT_ZINC_CORR)

    # --- WEST HALF (4 packed houses: X in [-16.0 .. -1.2]) ---
    # 1. Front-West Outer: 3F cream house + terracotta clay-tile pitched roof + Inox tank
    add_cluster_house(-15.92, -8.60, 0.40, 8.44, [0.0, 3.2, 6.2, 9.2], 0, UV_RES_SHUTTER, UV_RES_CREAM_BALC, UV_RES_CREAM_STUCCO, "gable", 2, UV_MAT_CLAY_TILE, True, True)
    # 2. Front-West Inner (borders hem): 2F mint/ochre house + corrugated blue pitched roof
    add_cluster_house(-8.60, -1.28, 0.80, 8.20, [0.0, 3.4, 6.8], 0, UV_RES_TRAD_MINT, UV_RES_TRAD_MINT, UV_RES_OCHRE_WALL, "gable", 2, UV_MAT_BLUE_CORR, False, True)
    # 3. Rear-West Outer: 4F modern cool-grey tube house + flat rooftop terrace + Inox tank
    add_cluster_house(-15.96, -8.30, -8.96, 0.40, [0.0, 3.2, 6.1, 9.0, 11.8], 0, UV_RES_SHUTTER, UV_RES_MOD_GREY, UV_RES_MOD_WALL, "flat", 2, UV_MAT_PLASTER, True, False)
    # 4. Rear-West Inner (borders hem): 2.5F weathered Saigon house + corrugated zinc pitched roof
    add_cluster_house(-8.30, -1.28, -8.88, 0.80, [0.0, 3.8, 7.6], 1, UV_SUB_CONC_BOT, UV_SUB_CONC_TOP, UV_SUB_CONC_WALL, "gable", 2, UV_MAT_ZINC_CORR, False, False)

    # --- EAST HALF (4 packed houses: X in [+1.2 .. +16.0]) ---
    # 5. Front-East Inner (borders hem): 3F modern cream townhouse + blue Thai pitched roof + Inox tank
    add_cluster_house(1.28, 8.70, 0.60, 8.44, [0.0, 3.4, 6.7, 10.0], 1, UV_SUB_SHUTTER, UV_SUB_MOD_UPPER, UV_SUB_CREAM, "gable", 1, UV_SUB_THAI_BLUE, True, True)
    # 6. Front-East Outer: 2F weathered ochre/shutter house + terracotta clay-tile pitched roof
    add_cluster_house(8.70, 15.92, 0.40, 8.26, [0.0, 3.5, 7.0], 1, UV_SUB_CONC_BOT, UV_SUB_CONC_TOP, UV_SUB_OCHRE_WALL, "gable", 2, UV_MAT_CLAY_TILE, False, True)
    # 7. Rear-East Inner (borders hem): 3F concrete house + zinc corrugated pitched roof
    add_cluster_house(1.28, 8.50, -8.88, 0.60, [0.0, 3.2, 5.8, 8.4], 1, UV_SUB_CONC_BOT, UV_SUB_CONC_TOP, UV_SUB_CONC_WALL, "gable", 2, UV_MAT_ZINC_CORR, False, False)
    # 8. Rear-East Outer: 4F cream/grey apartment block + flat terrace + Inox tank
    add_cluster_house(8.50, 15.96, -8.96, 0.40, [0.0, 3.2, 6.2, 9.3, 12.4], 0, UV_RES_SHUTTER, UV_RES_CREAM_BALC, UV_RES_MOD_WALL, "flat", 2, UV_MAT_PLASTER, True, False)

    return gc.export_world_glb(
        "Kit_VN_Belt2_NeighborhoodBlock", bm, [m_res, m_sub, m_roof],
        os.path.join(BUILDINGS_DIR, "kit_vn_belt2_neighborhood_block.glb"),
        orm_mat_map=ORM_MAP,
    )


# ===========================================================================
# 4. prop_vn_motorbike_row.glb (3.8m W x 2.0m D, <= 380 tris)
# ===========================================================================
def build_04_prop_vn_motorbike_row():
    """Row of 4 angled parked Vietnamese scooters/motorbikes on kickstands
    (wheels, front apron, seat, handlebars, mirrors, subtle red/navy/silver/white color
    variation, ZERO brand logos!).
    """
    gc.clear_scene_safely()
    m_sw = make_mat_swatches(roughness=0.26, metallic=0.20)  # 0 (red, navy, white paint + headlight/tail)
    m_ind = make_mat_industrial()                             # 1 (dark rubber tires & leather seat)
    m_vt = make_mat_vungtau(0.0)                              # 2 (metallic silver scooter & chrome mirrors/kickstand)
    bm = bmesh.new()

    def add_xform_box(xform, center, size, mat_idx, uv_f, uv_b=None, uv_s=None, uv_t=None, skip_bottom=True):
        """Add an oriented box transformed into Godot space by Matrix xform."""
        cx, cy, cz = center
        hx, hy, hz = size[0] * 0.5, size[1] * 0.5, size[2] * 0.5
        uv_b = uv_b or uv_f
        uv_s = uv_s or uv_f
        uv_t = uv_t or uv_s

        def tp(x, y, z):
            v = xform @ Vector((x, y, z))
            return (v.x, v.y, v.z)

        x0, x1 = cx - hx, cx + hx
        y0, y1 = cy - hy, cy + hy
        z0, z1 = cz - hz, cz + hz
        gc.bm_add_quad_g(bm, tp(x0, y0, z1), tp(x1, y0, z1), tp(x1, y1, z1), tp(x0, y1, z1), uv_f, mat_idx)
        gc.bm_add_quad_g(bm, tp(x1, y0, z0), tp(x0, y0, z0), tp(x0, y1, z0), tp(x1, y1, z0), uv_b, mat_idx)
        gc.bm_add_quad_g(bm, tp(x1, y0, z1), tp(x1, y0, z0), tp(x1, y1, z0), tp(x1, y1, z1), uv_s, mat_idx)
        gc.bm_add_quad_g(bm, tp(x0, y0, z0), tp(x0, y0, z1), tp(x0, y1, z1), tp(x0, y1, z0), uv_s, mat_idx)
        gc.bm_add_quad_g(bm, tp(x0, y1, z1), tp(x1, y1, z1), tp(x1, y1, z0), tp(x0, y1, z0), uv_t, mat_idx)
        if not skip_bottom:
            gc.bm_add_quad_g(bm, tp(x0, y0, z0), tp(x1, y0, z0), tp(x1, y0, z1), tp(x0, y0, z1), uv_t, mat_idx)

    def add_xform_wheel(xform, center, radius, width, mat_idx, uv_box, segs=6):
        """Oriented 6-sided scooter wheel (20 tris, flush at tire bottom)."""
        cx, cy, cz = center
        hw = width * 0.5
        r_l, r_r = [], []
        for s in range(segs):
            a = 2.0 * math.pi * s / segs
            py = cy + radius * math.cos(a)
            pz = cz + radius * math.sin(a)
            vl = xform @ Vector((cx - hw, py, pz))
            vr = xform @ Vector((cx + hw, py, pz))
            r_l.append(bm.verts.new(gc.g2b(vl.x, vl.y, vl.z)))
            r_r.append(bm.verts.new(gc.g2b(vr.x, vr.y, vr.z)))
        u0, v0, u1, v1 = uv_box
        um, vm = 0.5 * (u0 + u1), 0.5 * (v0 + v1)
        uv_layer = bm.loops.layers.uv.verify()
        for s in range(segs):
            sn = (s + 1) % segs
            f = bm.faces.new((r_l[s], r_l[sn], r_r[sn], r_r[s]))
            f.material_index = mat_idx
            for lp, uv in zip(f.loops, ((u0, v0), (u1, v0), (u1, v1), (u0, v1))):
                lp[uv_layer].uv = uv
        for ring, rev in ((r_l, True), (r_r, False)):
            f = bm.faces.new(list(reversed(ring)) if rev else ring)
            f.material_index = mat_idx
            for lp in f.loops:
                lp[uv_layer].uv = (um, vm)

    # 4 Vietnamese scooters parked side-by-side at natural slightly angled sidewalk headings!
    # Total span fits cleanly inside W = 3.80m (X in [-1.90..+1.90]) x D = 2.00m (Z in [-1.00..+1.00])!
    bikes = [
        (-1.46,  0.04,  15.0, 0, UV_S5_SW_RED),      # Crimson Red scooter
        (-0.48, -0.04,  19.0, 0, UV_S5_SW_NAVY),     # Deep Navy scooter
        ( 0.48,  0.03,  12.0, 1, UV_IND_STEEL_BLUE), # Metallic Slate-Silver scooter
        ( 1.46, -0.02,  17.0, 0, UV_S5_SW_WHITE),    # Pearl White scooter
    ]

    for bx, bz, yaw_deg, m_body, uv_body in bikes:
        # Subtle 5-deg kickstand lean on local Z + natural sidewalk parking yaw on Y
        # Pivot slightly above tire contact so both tires stay flush near Y = 0.00m!
        xf = (
            Matrix.Translation(Vector((bx, 0.0, bz)))
            @ Matrix.Rotation(math.radians(yaw_deg), 4, "Y")
            @ Matrix.Rotation(math.radians(5.0), 4, "Z")
        )
        # 1. Front & Rear Tires (r = 0.24m -> wheel centers at Y = 0.24m, Z = +0.58 & -0.58m -> 40 tris)
        add_xform_wheel(xf, (0.0, 0.24,  0.58), 0.24, 0.09, 1, UV_IND_TIRE, segs=6)
        add_xform_wheel(xf, (0.0, 0.24, -0.58), 0.24, 0.10, 1, UV_IND_TIRE, segs=6)

        # 2. Step-Through Floorboard + Rear Sculpted Scooter Body Fairing (10 tris)
        add_xform_box(
            xf, (0.0, 0.46, -0.22), (0.40, 0.34, 1.18), m_body,
            uv_f=uv_body, uv_b=UV_S5_SW_RED if m_body == 0 else uv_body, uv_s=uv_body, uv_t=uv_body,
            skip_bottom=True,
        )

        # 3. Front Curved Leg-Shield Apron + Front Fender Nose (10 tris)
        xf_apron = xf @ Matrix.Translation(Vector((0.0, 0.56, 0.46))) @ Matrix.Rotation(math.radians(-16.0), 4, "X")
        add_xform_box(
            xf_apron, (0.0, 0.0, 0.0), (0.38, 0.58, 0.22), m_body,
            uv_f=uv_body, uv_b=uv_body, uv_s=uv_body, uv_t=uv_body, skip_bottom=True,
        )

        # 4. Stepped Dark Leather Scooter Seat (10 tris)
        add_xform_box(
            xf, (0.0, 0.72, -0.34), (0.32, 0.16, 0.78), 1,
            uv_f=UV_IND_TIRE, uv_b=UV_IND_TIRE, uv_s=UV_IND_TIRE, uv_t=UV_IND_TIRE, skip_bottom=True,
        )

        # 5. Handlebar Headlight Cowl & Wide Grips (10 tris; bright white front headlight face!)
        add_xform_box(
            xf, (0.0, 0.94, 0.38), (0.64, 0.13, 0.15), m_body,
            uv_f=UV_S5_SW_WHITE if m_body == 0 else UV_IND_WHITE_ALU,
            uv_b=uv_body, uv_s=uv_body, uv_t=uv_body, skip_bottom=True,
        )

        # 6. Dual Rearview Side Mirrors on Handlebar (2 compact triangular-prism mirror heads = 2 x 4 = 8 tris? Use 2 tiny boxes = 16 tris? Let's keep total <= 380!)
        # 40 (wheels) + 40 (4 boxes) = 80 tris so far! Add 2 angled mirror stalks/heads (2 x 4-tri pyramid? No, 2 lite struts = 2 x 6 = 12 tris -> 92 tris! Wait 4 * 92 = 368 tris <= 380!)
        # Better: 1 slim kickstand strut (6 tris) + 2 tiny mirror heads (each 2 back-to-back triangles? No, doubleSided=false! Use 3-sided mini mirror pods = 2 x 4 = 8 tris -> wait: 80 + 6 + 8 = 94 tris -> 4 * 94 = 376 tris <= 380!)
        p_ks0 = xf @ Vector((-0.14, 0.30, -0.10))
        p_ks1 = xf @ Vector((-0.26, 0.01, -0.18))
        add_lite_strut(bm, (p_ks0.x, p_ks0.y, p_ks0.z), (p_ks1.x, p_ks1.y, p_ks1.z), 0.028, 2, UV_VT_ACP_WHITE)

        # Dual compact 3D mirror pods (each a 4-face tetrahedron/mirror pod = 4 tris x 2 = 8 tris!)
        for mx in (-0.28, 0.28):
            m_base = xf @ Vector((mx * 0.85, 1.00, 0.38))
            m_out = xf @ Vector((mx * 1.18, 1.14, 0.36))
            m_in = xf @ Vector((mx * 0.72, 1.14, 0.36))
            m_fwd = xf @ Vector((mx * 0.96, 1.12, 0.43))
            u0, v0, u1, v1 = UV_VT_ACP_WHITE
            um = 0.5 * (u0 + u1)
            pts_m = [
                (m_base.x, m_base.y, m_base.z),
                (m_out.x, m_out.y, m_out.z),
                (m_in.x, m_in.y, m_in.z),
                (m_fwd.x, m_fwd.y, m_fwd.z),
            ]
            # 4 outward faces forming a clean 3D mirror head + stalk silhouette
            add_tri_g(bm, pts_m[0], pts_m[1], pts_m[3], (u0, v0), (u1, v0), (um, v1), 2)
            add_tri_g(bm, pts_m[0], pts_m[3], pts_m[2], (u0, v0), (u1, v0), (um, v1), 2)
            add_tri_g(bm, pts_m[1], pts_m[2], pts_m[3], (u0, v0), (u1, v0), (um, v1), 2)
            add_tri_g(bm, pts_m[0], pts_m[2], pts_m[1], (u0, v0), (u1, v0), (um, v1), 2)

    # Shift vertices cleanly so lowest tire point rests flush at exact Y = 0.000
    min_z_b = min(v.co.z for v in bm.verts)
    if abs(min_z_b) > 1e-4:
        for v in bm.verts:
            v.co.z -= min_z_b

    return gc.export_world_glb(
        "Prop_VN_MotorbikeRow", bm, [m_sw, m_ind, m_vt],
        os.path.join(PROPS_DIR, "prop_vn_motorbike_row.glb"),
        recalc_normals=True,
        orm_mat_map=ORM_MAP,
    )


# ===========================================================================
# 5. prop_vn_sidewalk_cafe_set.glb (3.0m W x 2.6m D, <= 280 tris)
# ===========================================================================
def build_05_prop_vn_sidewalk_cafe_set():
    """Everyday Vietnamese sidewalk coffee/tea spot (ca phe via he):
    large colorful striped/teal octagonal market umbrella on pole, 2 low plastic/stainless
    tables, 6 small plastic stools, insulated ice box — 100% brand-free!
    """
    gc.clear_scene_safely()
    m_sw = make_mat_swatches(roughness=0.40, metallic=0.05)  # 0 (teal/white/yellow umbrella, red/blue stools, orange cooler)
    m_vt = make_mat_vungtau(0.0)                              # 1 (stainless tables & steel pole)
    m_roof = make_mat_materials_roof()                        # 2 (weighted concrete umbrella stand)
    bm = bmesh.new()

    # Exact envelope inside W <= 3.00m (X in [-1.50..+1.50]) x D <= 2.60m (Z in [-1.30..+1.30])!
    # 1. Large Colorful Octagonal Market Umbrella (centered at X = 0.0, Z = -0.04, R = 1.24m, H = 2.52m)
    px, pz = 0.0, -0.04
    # Weighted concrete base (6-seg cylinder, Y = 0.0..0.16m -> 16 tris)
    gc.bm_add_cyl_uv_g(bm, (px, 0.08, pz), 0.24, 0.21, 0.16, axis_g="Y", segs=6, mat_idx=2, uv_box=UV_MAT_CONCRETE)
    # Center steel pole (5-seg cylinder, cap_ends=False -> 10 tris)
    gc.bm_add_cyl_uv_g(bm, (px, 1.32, pz), 0.030, 0.028, 2.34, axis_g="Y", segs=5, mat_idx=1, uv_box=UV_VT_ACP_WHITE, cap_ends=False)

    # 8-panel octagonal umbrella canopy (alternating vibrant teal, crisp white, warm yellow, teal!)
    n_w = 8
    r_umb = 1.24
    y_eave, y_tip = 2.02, 2.52
    wedge_uvs = [UV_S5_SW_TEAL, UV_S5_SW_WHITE, UV_S5_SW_TEAL, UV_S5_SW_YELLOW]
    for i in range(n_w):
        a0 = i * (2.0 * math.pi / n_w)
        a1 = (i + 1) * (2.0 * math.pi / n_w)
        p0 = (px + r_umb * math.cos(a0), y_eave, pz + r_umb * math.sin(a0))
        p1 = (px + r_umb * math.cos(a1), y_eave, pz + r_umb * math.sin(a1))
        pt = (px, y_tip, pz)
        u0, v0, u1, v1 = wedge_uvs[i % len(wedge_uvs)]
        um = 0.5 * (u0 + u1)
        # Outer upper wedge (+Y normal) & underside liner (-Y normal)
        add_tri_g(bm, p1, p0, pt, (u0, v0), (u1, v0), (um, v1), 0)
        add_tri_g(bm, p0, p1, (px, y_tip - 0.04, pz), (u0, v0), (u1, v0), (um, v1), 0)
        # Crisp hanging valance flap skirt along outer eave (16 outer + 16 inner = 32 tris -> solid from all sides!)
        p0b = (p0[0], y_eave - 0.14, p0[2])
        p1b = (p1[0], y_eave - 0.14, p1[2])
        gc.bm_add_quad_g(bm, p1b, p0b, p0, p1, (u0, v0, u1, v1), 0)
        gc.bm_add_quad_g(bm, p0b, p1b, p1, p0, (u0, v0, u1, v1), 0)

    # 2. Two Low Vietnamese Stainless/Plastic Sidewalk Tables (each 28 tris -> 56 tris total)
    tables = [
        (-0.74,  0.44, 0.72, 0.48, 0.50),
        ( 0.76,  0.22, 0.72, 0.48, 0.50),
    ]
    for tx, tz, tw, td, th in tables:
        # Stainless tabletop
        gc.bm_add_box_uv_g(bm, (tx, th - 0.025, tz), (tw, 0.05, td), 1, UV_VT_ACP_WHITE)
        # Twin slim folding frame legs (skip_bottom=True -> 10 tris x 2 = 20 tris? Use 2 compact H-frames = 16 tris!)
        for lx in (tx - tw * 0.42, tx + tw * 0.42):
            gc.bm_add_box_uv_g(bm, (lx, (th - 0.05) * 0.5, tz), (0.04, th - 0.05, td * 0.84), 1, UV_VT_CORR_SILVER, skip_bottom=True, skip_top=True)

    # 3. Six Small Molded Vietnamese Plastic Stools (3 red, 3 royal-blue — tapered lofted prism, 10 tris each = 60 tris!)
    stools = [
        (-1.26,  0.42, UV_S5_SW_RED),
        (-0.78,  0.96, UV_S5_SW_ROYAL),
        (-0.24,  0.48, UV_S5_SW_RED),
        ( 0.30,  0.24, UV_S5_SW_ROYAL),
        ( 0.78,  0.76, UV_S5_SW_RED),
        ( 1.28,  0.18, UV_S5_SW_ROYAL),
    ]
    for sx, sz, suv in stools:
        bot_s = [(sx - 0.16, sz + 0.16), (sx + 0.16, sz + 0.16), (sx + 0.16, sz - 0.16), (sx - 0.16, sz - 0.16)]
        top_s = [(sx - 0.13, sz + 0.13), (sx + 0.13, sz + 0.13), (sx + 0.13, sz - 0.13), (sx - 0.13, sz - 0.13)]
        add_loft_prism_g(bm, bot_s, 0.0, top_s, 0.34, suv, suv, 0, cap_top=True)

    # 4. Insulated Vietnamese Ice Box (thung da) beside pole (X = -0.58, Z = -0.84; 22 tris)
    gc.bm_add_box_uv_g(bm, (-0.58, 0.24, -0.84), (0.64, 0.48, 0.44), 0, UV_S5_SW_ORANGE, skip_bottom=True)
    gc.bm_add_box_uv_g(bm, (-0.58, 0.52, -0.84), (0.68, 0.08, 0.48), 0, UV_S5_SW_WHITE)

    # 5. Stainless Iced-Tea Tray + Pitchers on the two tables (2 x 10 = 20 tris)
    gc.bm_add_box_uv_g(bm, (-0.74, 0.56,  0.44), (0.20, 0.14, 0.20), 0, UV_S5_SW_TEAL, skip_bottom=True)
    gc.bm_add_box_uv_g(bm, ( 0.76, 0.56,  0.22), (0.20, 0.14, 0.20), 0, UV_S5_SW_TEAL, skip_bottom=True)

    return gc.export_world_glb(
        "Prop_VN_SidewalkCafeSet", bm, [m_sw, m_vt, m_roof],
        os.path.join(PROPS_DIR, "prop_vn_sidewalk_cafe_set.glb"),
        orm_mat_map=ORM_MAP,
    )


# ===========================================================================
# 6. prop_vn_tree_planter_curb.glb (1.8m W x 1.8m D x 0.26m H, <= 60 tris)
# ===========================================================================
def build_06_prop_vn_tree_planter_curb():
    """Raised precast concrete square street-tree curb surround (1.8m x 1.8m x 0.26m)
    with chamfered concrete coping lip and mounded dark organic topsoil interior bed.
    """
    gc.clear_scene_safely()
    m_roof = make_mat_materials_roof()  # 0 (precast concrete curb surround)
    m_soil = make_mat_soil_bark()       # 1 (dark organic topsoil bed)
    bm = bmesh.new()

    # Exact square envelope: outer [-0.90 .. +0.90] (1.80m x 1.80m), H = 0.26m!
    # Inner soil opening: [-0.73 .. +0.73] (1.46m x 1.46m)
    ro = 0.90
    rb = 0.86  # Top outer chamfer edge
    ri = 0.73
    y0, y_ch, y_top, y_soil = 0.0, 0.21, 0.26, 0.14

    outer = [(-ro, ro), (ro, ro), (ro, -ro), (-ro, -ro)]
    bevel = [(-rb, rb), (rb, rb), (rb, -rb), (-rb, -rb)]
    inner = [(-ri, ri), (ri, ri), (ri, -ri), (-ri, -ri)]

    # Mitered continuous square concrete curb ring (4 sides x 4 quads = 16 quads = 32 tris!)
    for i in range(4):
        j = (i + 1) % 4
        ox0, oz0 = outer[i]
        ox1, oz1 = outer[j]
        bx0, bz0 = bevel[i]
        bx1, bz1 = bevel[j]
        ix0, iz0 = inner[i]
        ix1, iz1 = inner[j]
        # Outer vertical concrete face
        gc.bm_add_quad_g(bm, (ox0, y0, oz0), (ox1, y0, oz1), (ox1, y_ch, oz1), (ox0, y_ch, oz0), UV_MAT_CONCRETE, 0)
        # Outer chamfered top bevel
        gc.bm_add_quad_g(bm, (ox0, y_ch, oz0), (ox1, y_ch, oz1), (bx1, y_top, bz1), (bx0, y_top, bz0), UV_MAT_CONCRETE, 0)
        # Flat concrete top coping
        gc.bm_add_quad_g(bm, (bx0, y_top, bz0), (bx1, y_top, bz1), (ix1, y_top, iz1), (ix0, y_top, iz0), UV_MAT_CONCRETE, 0)
        # Inner concrete wall down to soil bed (inward normal facing the soil)
        gc.bm_add_quad_g(bm, (ix1, y_soil, iz1), (ix0, y_soil, iz0), (ix0, y_top, iz0), (ix1, y_top, iz1), UV_MAT_CONCRETE, 0)

    # Gently mounded dark organic topsoil interior bed (4 triangles rising to center Y=0.19m -> 4 tris!)
    u0, v0, u1, v1 = UV_BARK_SOIL
    um, vm = 0.5 * (u0 + u1), 0.5 * (v0 + v1)
    c_soil = (0.0, 0.19, 0.0)
    soil_corners = [(-ri - 0.01, y_soil, ri + 0.01), (ri + 0.01, y_soil, ri + 0.01),
                    (ri + 0.01, y_soil, -ri - 0.01), (-ri - 0.01, y_soil, -ri - 0.01)]
    soil_uvs = [(u0, v0), (u1, v0), (u1, v1), (u0, v1)]
    for i in range(4):
        j = (i + 1) % 4
        add_tri_g(bm, soil_corners[i], soil_corners[j], c_soil, soil_uvs[i], soil_uvs[j], (um, vm), 1)

    return gc.export_world_glb(
        "Prop_VN_TreePlanterCurb", bm, [m_roof, m_soil],
        os.path.join(PROPS_DIR, "prop_vn_tree_planter_curb.glb"),
        orm_mat_map=ORM_MAP,
    )


# ===========================================================================
# 7. prop_vn_utility_cabinet.glb (2.0m W x 1.0m D x 1.65m H, <= 120 tris)
# ===========================================================================
def build_07_prop_vn_utility_cabinet():
    """Vietnamese roadside grey-steel electrical distribution cabinet on precast concrete plinth
    + 4 yellow/red protective corner bollards (2.0m W x 1.0m D x 1.65m H, <= 120 tris).
    """
    gc.clear_scene_safely()
    m_ind = make_mat_industrial()                             # 0 (grey painted steel housing & vent louvers)
    m_roof = make_mat_materials_roof()                        # 1 (concrete plinth & galvanized sloped roof)
    m_sw = make_mat_swatches(roughness=0.38, metallic=0.12)  # 2 (yellow & red protective corner bollards)
    bm = bmesh.new()

    # 1. Precast Concrete Plinth Base (1.62m W x 0.22m H x 0.82m D, Y = 0.00..0.22m -> 10 tris)
    gc.bm_add_box_uv_g(bm, (0.0, 0.11, 0.0), (1.62, 0.22, 0.82), 1, UV_MAT_CONCRETE, skip_bottom=True)

    # 2. Grey-Steel Electrical Distribution Cabinet Body (1.46m W x 1.33m H x 0.68m D, Y = 0.22..1.55m -> 10 tris)
    gc.bm_add_box_uv_g(
        bm, (0.0, 0.885, 0.0), (1.46, 1.33, 0.68), 0,
        uv_front=UV_IND_STEEL_BLUE, uv_back=UV_IND_STEEL_BLUE,
        uv_left=UV_IND_STEEL_BLUE, uv_right=UV_IND_STEEL_BLUE,
        uv_top=UV_IND_STEEL_BLUE, skip_bottom=True,
    )
    # Recessed/proud louvered cabinet cooling vents & twin-door latch bar on front (+Z) (12 tris)
    gc.bm_add_quad_g(bm, (-0.58, 0.42, 0.35), (-0.08, 0.42, 0.35), (-0.08, 0.68, 0.35), (-0.58, 0.68, 0.35), UV_IND_LOUVER, 0)
    gc.bm_add_quad_g(bm, ( 0.08, 0.42, 0.35), ( 0.58, 0.42, 0.35), ( 0.58, 0.68, 0.35), ( 0.08, 0.68, 0.35), UV_IND_LOUVER, 0)
    gc.bm_add_box_uv_g(bm, (0.0, 0.88, 0.355), (0.04, 1.24, 0.03), 1, UV_MAT_ZINC_CORR)

    # 3. Overhanging Sloped Weatherproof Rain Hood Cap (Y = 1.55..1.65m -> 12 tris)
    add_sloped_awning_z(
        bm, -0.77, 0.77,
        1.60, 0.40,
        1.65, -0.38,
        0.05, 1, UV_MAT_ZINC_CORR, 1, UV_MAT_ZINC_CORR,
    )

    # 4. Four Protective Yellow-and-Red Steel Corner Bollards (outer span EXACT 2.00m x 1.00m!)
    # Centers at X = +-0.94, Z = +-0.44 with half-width 0.06m -> X in [-1.00..+1.00], Z in [-0.50..+0.50]!
    for bx in (-0.94, 0.94):
        for bz in (-0.44, 0.44):
            # Lower safety yellow shaft (Y = 0.00..0.54m, skip_bottom & skip_top -> 8 tris)
            gc.bm_add_box_uv_g(bm, (bx, 0.27, bz), (0.12, 0.54, 0.12), 2, UV_S5_SW_YELLOW, skip_bottom=True, skip_top=True)
            # Upper reflective red band + cap (Y = 0.54..0.84m, skip_bottom -> 10 tris)
            gc.bm_add_box_uv_g(bm, (bx, 0.69, bz), (0.12, 0.30, 0.12), 2, UV_S5_SW_RED, skip_bottom=True)

    return gc.export_world_glb(
        "Prop_VN_UtilityCabinet", bm, [m_ind, m_roof, m_sw],
        os.path.join(PROPS_DIR, "prop_vn_utility_cabinet.glb"),
        orm_mat_map=ORM_MAP,
    )


# ===========================================================================
# 8. prop_vn_parking_car_sedan.glb (2.1m W x 4.6m D, <= 320 tris)
# ===========================================================================
def build_08_prop_vn_parking_car_sedan():
    """Clean low-poly parked everyday Vietnamese silver/white 4-door sedan with dark tinted
    windows, 4 real 3D wheels with alloy rims, headlights/taillights & side mirrors —
    ZERO brand badges! Exact footprint W <= 2.10m, D = 4.60m, ground-seated at Y = 0.0.
    """
    gc.clear_scene_safely()
    m_vt = make_mat_vungtau(0.0)                              # 0 (silver-white body & dark blue-teal tinted windows)
    m_ind = make_mat_industrial()                             # 1 (dark rubber tires, front grille, B-pillars & sills)
    m_sw = make_mat_swatches(roughness=0.22, metallic=0.15)  # 2 (white headlights, crimson taillights)
    bm = bmesh.new()

    # Exact envelope: W = 2.08m (mirrors at +-1.04m, body W=1.86m), L = 4.60m (Z = -2.30..+2.30), H = 1.48m!
    # 1. Sculpted 3-Part Automotive Lower Body (Hood + Mid Doors + Rear Trunk; Y = 0.26..0.88m)
    # Front tapered engine hood & nose (Z = +0.90 .. +2.30m)
    hood_bot = [(-0.88, 2.30), (0.88, 2.30), (0.93, 0.90), (-0.93, 0.90)]
    hood_top = [(-0.82, 2.24), (0.82, 2.24), (0.91, 0.90), (-0.91, 0.90)]
    # Build gently sloped hood nose manually so hood drops subtly toward front bumper (+Z)!
    # Front bumper lower fascia + upper sloped hood (nose at +2.28m so headlights sit flush at +2.30m -> exact 4.60m!)
    gc.bm_add_box_uv_g(
        bm, (0.0, 0.51, 1.59), (1.84, 0.48, 1.38), 0,
        uv_front=UV_VT_ACP_WHITE, uv_back=UV_VT_ACP_WHITE,
        uv_left=UV_VT_ACP_WHITE, uv_right=UV_VT_ACP_WHITE,
        uv_top=UV_VT_ACP_WHITE, skip_top=True,
    )
    # Sloped hood top + front lip (+Z drops from Y=0.88 at windshield base to Y=0.75 at nose!)
    gc.bm_add_quad_g(bm, (-0.92, 0.75, 2.28), (0.92, 0.75, 2.28), (0.92, 0.88, 0.90), (-0.92, 0.88, 0.90), UV_VT_ACP_WHITE, 0)
    add_tri_g(bm, (0.92, 0.75, 2.28), (0.92, 0.75, 0.90), (0.92, 0.88, 0.90), (0.55, 0.55), (0.95, 0.55), (0.95, 0.95), 0)
    add_tri_g(bm, (-0.92, 0.75, 0.90), (-0.92, 0.75, 2.28), (-0.92, 0.88, 0.90), (0.55, 0.55), (0.95, 0.55), (0.95, 0.95), 0)

    # Main 4-door cabin lower body (Z = -1.26 .. +0.90m, Y = 0.25..0.88m, W = 1.86m)
    gc.bm_add_box_uv_g(bm, (0.0, 0.565, -0.18), (1.86, 0.63, 2.16), 0, UV_VT_ACP_WHITE, skip_top=True)

    # Rear trunk deck & bumper (Z = -2.28 .. -1.26m so taillights sit flush at -2.30m -> exact 4.60m!)
    gc.bm_add_box_uv_g(bm, (0.0, 0.585, -1.77), (1.84, 0.59, 1.02), 0, UV_VT_ACP_WHITE)

    # 2. Sculpted Raked Sedan Greenhouse Cabin (Z = -1.30 .. +0.94m, Y = 0.88 .. 1.48m -> 10 tris!)
    # Clean dark automotive tinted windows (ZERO building mullions!) on all 4 sides; silver-white roof on top!
    cab_bot = [(-0.88, 0.94), (0.88, 0.94), (0.88, -1.30), (-0.88, -1.30)]
    cab_top = [(-0.68, 0.34), (0.68, 0.34), (0.68, -0.84), (-0.68, -0.84)]
    for i in range(4):
        j = (i + 1) % 4
        bx0, bz0 = cab_bot[i]
        bx1, bz1 = cab_bot[j]
        tx0, tz0 = cab_top[i]
        tx1, tz1 = cab_top[j]
        gc.bm_add_quad_g(bm, (bx0, 0.88, bz0), (bx1, 0.88, bz1), (tx1, 1.48, tz1), (tx0, 1.48, tz0), UV_IND_TINT_CLEAN, 1)
    # Silver-white roof panel (+Y)
    gc.bm_add_quad_g(
        bm, (cab_top[0][0], 1.48, cab_top[0][1]), (cab_top[1][0], 1.48, cab_top[1][1]),
        (cab_top[2][0], 1.48, cab_top[2][1]), (cab_top[3][0], 1.48, cab_top[3][1]),
        UV_VT_ACP_WHITE, 0,
    )

    # Center B-pillar dark window dividers (signals unmistakable 4-door sedan!)
    for sx in (-1.0, 1.0):
        gc.bm_add_quad_g(
            bm,
            (sx * 0.89, 0.88, -0.10 if sx > 0 else -0.24),
            (sx * 0.89, 0.88, -0.24 if sx > 0 else -0.10),
            (sx * 0.69, 1.47, -0.24 if sx > 0 else -0.10),
            (sx * 0.69, 1.47, -0.10 if sx > 0 else -0.24),
            UV_IND_TIRE, 1,
        )

    # 3. Side Rearview Mirrors (reach X = +-1.04m -> total W = 2.08m <= 2.10m!)
    for sx in (-1.0, 1.0):
        gc.bm_add_box_uv_g(bm, (sx * 0.96, 0.96, 0.66), (0.16, 0.12, 0.14), 0, UV_VT_ACP_WHITE)

    # 4. Front Grille, Headlights & Rear Taillights (100% Brand-Free! Exact Z in [-2.30..+2.30] -> 4.60m!)
    # Matte-black front grille (+Z = +2.30m)
    gc.bm_add_box_uv_g(bm, (0.0, 0.56, 2.28), (0.94, 0.22, 0.04), 1, UV_IND_TIRE)
    # Crisp dual front headlights
    for hx in (-0.68, 0.68):
        gc.bm_add_box_uv_g(bm, (hx, 0.62, 2.28), (0.38, 0.14, 0.04), 2, UV_S5_SW_WHITE)
    # Bold dual crimson rear taillights (-Z = -2.30m) + dark lower bumper valence
    for hx in (-0.68, 0.68):
        gc.bm_add_box_uv_g(bm, (hx, 0.72, -2.28), (0.40, 0.16, 0.04), 2, UV_S5_SW_RED)
    gc.bm_add_box_uv_g(bm, (0.0, 0.34, -2.28), (1.68, 0.14, 0.04), 1, UV_IND_TIRE)

    # 5. Four 3D Wheels resting flush at Y = 0.00m (r = 0.32m, centered Y = 0.32m; 8-seg tires + 6-seg alloy rim caps)
    for wx in (-0.84, 0.84):
        for wz in (1.38, -1.36):
            gc.bm_add_cyl_uv_g(bm, (wx, 0.32, wz), 0.32, 0.32, 0.22, axis_g="X", segs=8, mat_idx=1, uv_box=UV_IND_TIRE)
            # Clean 6-sided silver alloy rim face just proud of outer tire sidewall (4 tris per wheel!)
            rx = wx + (0.118 if wx > 0 else -0.118)
            rim_v = []
            for s in range(6):
                a = 2.0 * math.pi * s / 6
                # Outward normal +X on right side, -X on left side
                ang = a if wx > 0 else -a
                rim_v.append(bm.verts.new(gc.g2b(rx, 0.32 + 0.19 * math.sin(ang), wz + 0.19 * math.cos(ang))))
            f = bm.faces.new(rim_v)
            f.material_index = 0
            u0, v0, u1, v1 = UV_VT_ACP_WHITE
            um, vm = 0.5 * (u0 + u1), 0.5 * (v0 + v1)
            uv_layer = bm.loops.layers.uv.verify()
            for lp in f.loops:
                lp[uv_layer].uv = (um, vm)

    return gc.export_world_glb(
        "Prop_VN_ParkingCarSedan", bm, [m_vt, m_ind, m_sw],
        os.path.join(PROPS_DIR, "prop_vn_parking_car_sedan.glb"),
        orm_mat_map=ORM_MAP,
    )


# ===========================================================================
# RUNNER & CYCLES QA CONTACT SHEET (_staging/world_vn_qa/v022_urban_life_qa.png)
# ===========================================================================
def build_all_8_glbs():
    builders = [
        build_01_kit_vn_alley_shophouse_row_a,
        build_02_kit_vn_alley_shophouse_row_b,
        build_03_kit_vn_belt2_neighborhood_block,
        build_04_prop_vn_motorbike_row,
        build_05_prop_vn_sidewalk_cafe_set,
        build_06_prop_vn_tree_planter_curb,
        build_07_prop_vn_utility_cabinet,
        build_08_prop_vn_parking_car_sedan,
    ]
    print("=== BUILDING ALL 8 BRAND-FREE & POLITICAL-FREE v0.2.2 URBAN LIFE GLBs ===")
    results = [fn() for fn in builders]
    gc.clear_scene_safely()
    tot_tris = sum(r["tris"] for r in results)
    tot_kb = sum(r["bytes"] for r in results) / 1024.0
    print(f"=== COMPLETE: {len(results)}/8 v0.2.2 GLBs | Total Tris={tot_tris:,d} | GLB Disk={tot_kb:.1f} KB ===")
    print("\n--- EXACT BINARY GLB FOOTPRINTS (width_X, height_Y, depth_Z) ---")
    for r in results:
        ax, ay, az = r["aabb"]["x"], r["aabb"]["y"], r["aabb"]["z"]
        print(
            f"  {os.path.basename(r['path']):38s} | W_X={ax[1]-ax[0]:5.2f}m | H_Y={ay[1]-ay[0]:5.2f}m | "
            f"D_Z={az[1]-az[0]:5.2f}m | minY={ay[0]:+.3f} | tris={r['tris']:4d} | {r['bytes']/1024:5.1f} KB"
        )
    return results


def render_qa_contact_sheet():
    """Re-import all 8 new v0.2.2 GLBs & render crisp Cycles QA contact sheet to _staging/world_vn_qa/v022_urban_life_qa.png."""
    os.makedirs(QA_DIR, exist_ok=True)
    gc.clear_scene_safely()

    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = 24
    scene.cycles.use_denoising = True
    scene.render.resolution_x = 1600
    scene.render.resolution_y = 900
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    scene.view_settings.view_transform = "AgX"
    scene.view_settings.exposure = 0.0

    scene.world = bpy.data.worlds.new("QA_v022_World")
    scene.world.use_nodes = True
    nt = scene.world.node_tree
    nt.nodes.clear()
    bg = nt.nodes.new("ShaderNodeBackground")
    bg.inputs["Color"].default_value = (0.50, 0.70, 0.94, 1.0)
    bg.inputs["Strength"].default_value = 0.88
    out = nt.nodes.new("ShaderNodeOutputWorld")
    nt.links.new(bg.outputs["Background"], out.inputs["Surface"])

    l_data = bpy.data.lights.new("Sun", type="SUN")
    l_data.energy = 3.4
    l_obj = bpy.data.objects.new("Sun", l_data)
    bpy.context.collection.objects.link(l_obj)
    l_obj.rotation_euler = (math.radians(46), math.radians(16), math.radians(-32))

    bpy.ops.mesh.primitive_plane_add(size=320.0, location=(0.0, 0.0, -0.02))
    gnd = bpy.context.active_object
    gm = bpy.data.materials.new("QA_Ground")
    gm.use_nodes = True
    gm.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.30, 0.31, 0.30, 1.0)
    gm.node_tree.nodes["Principled BSDF"].inputs["Roughness"].default_value = 0.90
    gnd.data.materials.append(gm)

    def import_glb(rel_path: str, loc_b=(0.0, 0.0, 0.0), rot_z_deg: float = 0.0, scale: float = 1.0):
        full = os.path.join(gc.WORLD_VN_DIR, *rel_path.split("/"))
        before = set(bpy.data.objects)
        bpy.ops.import_scene.gltf(filepath=full)
        added = [o for o in bpy.data.objects if o not in before]
        for r in [o for o in added if o.parent is None]:
            r.rotation_mode = "XYZ"
            r.location = Vector(loc_b)
            r.rotation_euler.z += math.radians(rot_z_deg)
            r.scale = Vector((scale, scale, scale))

    # Row 1 (Back Y=+14): All 3 architectural blocks clearly separated with front (+Z -> Blender -Y) facing camera!
    import_glb("buildings/kit_vn_alley_shophouse_row_a.glb", (-30.5, 14.0, 0.0), rot_z_deg=14.0)
    import_glb("buildings/kit_vn_alley_shophouse_row_b.glb", (0.0, 14.0, 0.0), rot_z_deg=0.0)
    import_glb("buildings/kit_vn_belt2_neighborhood_block.glb", (33.5, 14.0, 0.0), rot_z_deg=-18.0)

    # Row 2 (Foreground Y=-34): All 5 street-life props at real 1:1 scale right in foreground for crisp close-up inspection!
    import_glb("props/prop_vn_motorbike_row.glb", (-13.0, -34.0, 0.0), rot_z_deg=22.0)
    import_glb("props/prop_vn_sidewalk_cafe_set.glb", (-6.2, -34.0, 0.0), rot_z_deg=14.0)
    import_glb("props/prop_vn_tree_planter_curb.glb", (-0.6, -34.0, 0.0), rot_z_deg=24.0)
    import_glb("props/prop_vn_utility_cabinet.glb", (4.8, -34.0, 0.0), rot_z_deg=-18.0)
    import_glb("props/prop_vn_parking_car_sedan.glb", (11.8, -34.0, 0.0), rot_z_deg=-38.0)

    cd = bpy.data.cameras.new("QA_Cam")
    cd.lens = 24.0
    cd.clip_end = 600.0
    cam = bpy.data.objects.new("QA_Cam", cd)
    bpy.context.collection.objects.link(cam)
    cam.location = Vector((0.5, -60.0, 13.8))
    cam.rotation_euler = (Vector((0.5, 0.0, 5.2)) - cam.location).to_track_quat("-Z", "Y").to_euler()
    scene.camera = cam

    out_p = os.path.join(QA_DIR, "v022_urban_life_qa.png")
    scene.render.filepath = out_p
    bpy.ops.render.render(write_still=True)
    print(f"[QA RENDER] Saved {out_p}")
    gc.clear_scene_safely()


def main():
    args = sys.argv[1:]
    if "--" in args:
        args = args[args.index("--") + 1:]
    if "--qa-only" in args:
        render_qa_contact_sheet()
        return
    build_all_8_glbs()
    if "--qa-renders" in args:
        render_qa_contact_sheet()


if __name__ == "__main__":
    main()
