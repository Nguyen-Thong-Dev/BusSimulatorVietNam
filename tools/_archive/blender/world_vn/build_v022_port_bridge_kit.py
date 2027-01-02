#!/usr/bin/env python3
"""v0.2.2 Km 03 Living River Port & Under-Bridge 3D Asset Kit Builder.

Authority: ADR-0008 Rev 5.2 (+6 Bespoke Street-View 3D GLBs -> 147 Total World VN GLBs).
Builds ALL 6 brand-new GLBs into assets/world_vn/{buildings,props}/ referencing ONLY existing
precompiled Square PoT PBR textures in assets/world_vn/textures/ via external relative URIs
(+0.00 MB extra VRAM!).

STRICT STAGE 3+ NEUTRALITY & LOW-DRAW-CALL CONTRACT:
  - ZERO political flags, party/state/military/religious emblems or slogans.
  - ZERO real-world copyrighted brands, shipping lines, company names, or logos.
  - EVERY GLB uses at most 1 or 2 materials (1 material on #1, #3, #4, #6; 2 materials on #2, #5).
  - ALL assets ground-seated flush at Y = 0.0, front facing +Z in Godot coords, doubleSided = false.

Run cleanly via headless Blender 5.3 CLI:
  "C:/Program Files/Blender Foundation/Blender 5.3/blender.exe" --background --python tools/blender/world_vn/build_v022_port_bridge_kit.py -- --qa-renders

NEVER calls bpy.ops.wm.read_factory_settings(); always uses glb_common.clear_scene_safely().
"""

import json
import math
import os
import struct
import sys

import bmesh
import bpy
from mathutils import Vector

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
# EXACT UV MAP CONTRACT (Existing assets/world_vn/textures/ -> +0.00 MB VRAM)
# ===========================================================================
# 1. mat_km03_port_logistics (vn_km03_port_logistics_albedo.jpg)
UV_P3_CONT_NAVY = (0.008, 0.886, 0.492, 0.992)      # Deep navy corrugated 40ft container
UV_P3_CONT_RUST = (0.008, 0.763, 0.492, 0.870)      # Weathered rust-red corrugated 40ft container
UV_P3_CONT_GREEN = (0.008, 0.640, 0.492, 0.746)     # Industrial teal-green corrugated 40ft container
UV_P3_CONT_OCHRE = (0.008, 0.513, 0.492, 0.622)     # Ochre-amber corrugated 40ft container
UV_P3_WH_WHITE = (0.508, 0.762, 0.656, 0.986)       # Off-white corrugated steel / container / booth
UV_P3_WH_GREY = (0.674, 0.762, 0.746, 0.986)        # Light-grey corrugated steel / container / coils
UV_P3_BARGE_STEEL = (0.508, 0.568, 0.740, 0.744)    # Dark riveted marine steel / beams / mast
UV_P3_PORT_GRATE = (0.508, 0.510, 0.740, 0.564)     # Industrial steel diamond grate (weighbridge deck)
UV_P3_HR_CONC = (0.614, 0.260, 0.634, 0.360)        # Precast concrete plaster / terminal pad / booth wall
UV_P3_HR_GLASS = (0.530, 0.405, 0.596, 0.460)       # Dark tinted observation / cab glass
UV_P3_ALU_AMBER = (0.758, 0.382, 0.990, 0.492)      # Safety yellow-amber forklift & truck headlights
UV_P3_ALU_TEAL = (0.758, 0.258, 0.990, 0.368)       # Vibrant blue-teal tarp & container/cab paint
UV_P3_ALU_WHITE = (0.758, 0.132, 0.990, 0.242)      # Clean white tractor cab & canopy trim
UV_P3_ALU_TEAL_DK = (0.758, 0.010, 0.990, 0.118)    # Deep ocean-teal accent
UV_P3_WOOD_SLAT = (0.090, 0.096, 0.162, 0.166)      # Slatted timber freight crates & coil cradles
UV_P3_DARK_RUBBER = (0.680, 0.066, 0.691, 0.078)    # Deep vulcanized dark rubber (tires / forklift forks)

# 2. mat_km04_bridge_river (vn_km04_bridge_river_albedo.jpg)
UV_BR_CONC_CLEAN = (0.012, 0.615, 0.488, 0.988)     # Weathered concrete
UV_BR_TEAL_CORR = (0.012, 0.275, 0.488, 0.488)      # Bright turquoise-teal corrugated 40ft container
UV_BR_BARGE_HULL = (0.512, 0.262, 0.988, 0.488)     # Dark marine riveted steel / truck bogies
UV_BR_ORANGE_STEEL = (0.512, 0.012, 0.988, 0.238)   # Flanged safety-orange steel girder (trailer chassis)
UV_BR_ORANGE_CLEAN = (0.615, 0.025, 0.980, 0.220)   # Smooth bright-orange container chassis rail

# 3. mat_km03_signs_props (vn_km03_signs_props_albedo.jpg — 100% Brand-Free & Political-Free!)
UV_S3_YB_CURB = (0.691, 0.004, 0.996, 0.168)        # Crisp yellow-black diagonal safety chevron
UV_S3_RW_CHEVRON = (0.379, 0.004, 0.684, 0.168)     # Crisp red-white diagonal barrier chevron
UV_S3_PURE_RED = (0.4090, 0.1560, 0.4165, 0.1635)   # QCVN bright crimson red (circular sign border)
UV_S3_DEEP_RED = (0.5140, 0.7170, 0.5330, 0.7360)   # Mipmap-safe deep crimson accent
UV_S3_PURE_WHT = (0.1900, 0.1080, 0.2085, 0.1265)   # Mipmap-safe pure sign white
UV_S3_PURE_YEL = (0.0685, 0.4610, 0.0820, 0.4745)   # Mipmap-safe safety yellow
UV_S3_PURE_BLK = (0.7180, 0.1570, 0.7290, 0.1680)   # Mipmap-safe matte charcoal-black (cast iron / rubber / digits)
UV_S3_STEEL_LT = (0.0180, 0.8310, 0.0445, 0.8570)   # Mipmap-safe galvanized light steel grey
UV_S3_CONC_MID = (0.0180, 0.7080, 0.0465, 0.7360)   # Mipmap-safe precast quay concrete grey
UV_S3_CONC_WARM = (0.4500, 0.5160, 0.4800, 0.5405)  # Mipmap-safe warm weathered concrete


# ===========================================================================
# SHARED PBR MATERIAL FACTORIES (Strict <= 1 or 2 materials per GLB)
# ===========================================================================
ORM_MAP = {
    "mat_km03_port_logistics": "vn_km03_port_logistics_orm.png",
    "mat_km04_bridge_river": "vn_km04_bridge_river_orm.png",
}


def make_mat_port():
    return gc.make_pbr_mat(
        "mat_km03_port_logistics",
        albedo_file="vn_km03_port_logistics_albedo.jpg",
        normal_file="vn_km03_port_logistics_normal.png",
        orm_file="vn_km03_port_logistics_orm.png",
        emission_strength=0.0,
        normal_strength=0.90,
        double_sided=False,
    )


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


def make_mat_signs_km03(roughness: float = 0.56, metallic: float = 0.14):
    return gc.make_pbr_mat(
        "mat_km03_signs_props",
        albedo_file="vn_km03_signs_props_albedo.jpg",
        emissive_file=None,
        emission_strength=0.0,
        metallic=metallic,
        roughness=roughness,
        double_sided=False,
    )


# ===========================================================================
# COMPACT 3D GEOMETRY HELPERS (Godot Space, Outward CCW, DoubleSided = False)
# ===========================================================================
def add_tri_g(bm, p0, p1, p2, uv_box, mat_idx=0):
    u0, v0, u1, v1 = uv_box
    um = 0.5 * (u0 + u1)
    verts = [bm.verts.new(gc.g2b(*p)) for p in (p0, p1, p2)]
    f = bm.faces.new(verts)
    f.material_index = mat_idx
    uv_layer = bm.loops.layers.uv.verify()
    for lp, uv in zip(f.loops, ((u0, v0), (u1, v0), (um, v1))):
        lp[uv_layer].uv = uv
    return f


def add_lite_strut(bm, p0_g, p1_g, thickness, mat_idx, uv_box):
    """3-sided lightweight structural steel strut (6 tris) without hidden end caps."""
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


def add_sloped_slab_z(bm, x0, x1, y_front, z_front, y_back, z_back, thick, mat_idx, uv_top, uv_trim):
    """Watertight 3D sloped canopy/ramp slab spanning X=[x0..x1] from z_back to z_front (12 tris)."""
    t_fl, t_fr = (x0, y_front, z_front), (x1, y_front, z_front)
    t_br, t_bl = (x1, y_back, z_back), (x0, y_back, z_back)
    b_fl, b_fr = (x0, y_front - thick, z_front), (x1, y_front - thick, z_front)
    b_br, b_bl = (x1, y_back - thick, z_back), (x0, y_back - thick, z_back)
    gc.bm_add_quad_g(bm, t_fl, t_fr, t_br, t_bl, uv_top, mat_idx)
    gc.bm_add_quad_g(bm, b_bl, b_br, b_fr, b_fl, uv_trim, mat_idx)
    gc.bm_add_quad_g(bm, b_fl, b_fr, t_fr, t_fl, uv_trim, mat_idx)
    gc.bm_add_quad_g(bm, b_br, b_bl, t_bl, t_br, uv_trim, mat_idx)
    gc.bm_add_quad_g(bm, b_fr, b_br, t_br, t_fr, uv_trim, mat_idx)
    gc.bm_add_quad_g(bm, b_bl, b_fl, t_fl, t_bl, uv_trim, mat_idx)


def add_wedge_ramp_x(bm, x_low, x_high, z0, z1, y_base, y_top, mat_idx, uv_top, uv_side):
    """Watertight concrete approach ramp rising along X from (x_low, y_base) to (x_high, y_top) (8 tris)."""
    # Ensure consistent outward winding regardless of whether x_low < x_high or x_low > x_high
    if x_low < x_high:
        # Sloping UP toward +X
        p_lf, p_lb = (x_low, y_base, z1), (x_low, y_base, z0)
        p_hf, p_hb = (x_high, y_top, z1), (x_high, y_top, z0)
        p_bf, p_bb = (x_high, y_base, z1), (x_high, y_base, z0)
        gc.bm_add_quad_g(bm, p_lf, p_hf, p_hb, p_lb, uv_top, mat_idx)
        add_tri_g(bm, p_lf, p_bf, p_hf, uv_side, mat_idx)
        add_tri_g(bm, p_bb, p_lb, p_hb, uv_side, mat_idx)
    else:
        # Sloping DOWN toward +X (x_low > x_high)
        p_lf, p_lb = (x_low, y_base, z1), (x_low, y_base, z0)
        p_hf, p_hb = (x_high, y_top, z1), (x_high, y_top, z0)
        p_bf, p_bb = (x_high, y_base, z1), (x_high, y_base, z0)
        gc.bm_add_quad_g(bm, p_hf, p_lf, p_lb, p_hb, uv_top, mat_idx)
        add_tri_g(bm, p_bf, p_lf, p_hf, uv_side, mat_idx)
        add_tri_g(bm, p_lb, p_bb, p_hb, uv_side, mat_idx)


def add_outer_capped_wheel_x(bm, cx, cy, cz, radius, width, side_sign, mat_idx, uv_tread, uv_hub=None, segs=6):
    """Low-poly 3D wheel along X axis capped ONLY on outward-facing side (16 tris for 6-seg!).
    side_sign = +1 for right side (+X), -1 for left side (-X).
    """
    uv_hub = uv_hub or uv_tread
    hw = width * 0.5
    x_l, x_r = cx - hw, cx + hw
    ring_l, ring_r = [], []
    for s in range(segs):
        a = 2.0 * math.pi * s / segs
        py = cy + radius * math.cos(a)
        pz = cz + radius * math.sin(a)
        ring_l.append(bm.verts.new(gc.g2b(x_l, py, pz)))
        ring_r.append(bm.verts.new(gc.g2b(x_r, py, pz)))
    u0, v0, u1, v1 = uv_tread
    uv_layer = bm.loops.layers.uv.verify()
    for s in range(segs):
        sn = (s + 1) % segs
        f = bm.faces.new((ring_l[s], ring_l[sn], ring_r[sn], ring_r[s]))
        f.material_index = mat_idx
        for lp, uv in zip(f.loops, ((u0, v0), (u1, v0), (u1, v1), (u0, v1))):
            lp[uv_layer].uv = uv
    hu0, hv0, hu1, hv1 = uv_hub
    hum, hvm = 0.5 * (hu0 + hu1), 0.5 * (hv0 + hv1)
    cap_ring = ring_r if side_sign > 0 else list(reversed(ring_l))
    fc = bm.faces.new(cap_ring)
    fc.material_index = mat_idx
    for lp in fc.loops:
        lp[uv_layer].uv = (hum, hvm)


def add_disc_z(bm, cx, cy, z_pos, radius, segs, facing_pos_z, mat_idx, uv_box):
    """Flat regular N-gon circular disc facing +Z (facing_pos_z=True) or -Z (False)."""
    verts = []
    for s in range(segs):
        ang = 2.0 * math.pi * s / segs
        if not facing_pos_z:
            ang = -ang
        px = cx + radius * math.cos(ang)
        py = cy + radius * math.sin(ang)
        verts.append(bm.verts.new(gc.g2b(px, py, z_pos)))
    f = bm.faces.new(verts)
    f.material_index = mat_idx
    u0, v0, u1, v1 = uv_box
    um, vm = 0.5 * (u0 + u1), 0.5 * (v0 + v1)
    uv_layer = bm.loops.layers.uv.verify()
    for lp in f.loops:
        lp[uv_layer].uv = (um, vm)
    return f


def add_glyph_rect_z(bm, cx, cy, z_pos, x0, y0, x1, y1, facing_pos_z, mat_idx, uv_box):
    """Draw a sharp flat geometric stroke quad on +Z or -Z sign face (mirrored cleanly on -Z)."""
    if facing_pos_z:
        p0 = (cx + x0, cy + y0, z_pos)
        p1 = (cx + x1, cy + y0, z_pos)
        p2 = (cx + x1, cy + y1, z_pos)
        p3 = (cx + x0, cy + y1, z_pos)
    else:
        # Viewing from -Z toward +Z: viewer-left is +X, viewer-right is -X
        p0 = (cx - x0, cy + y0, z_pos)
        p1 = (cx - x1, cy + y0, z_pos)
        p2 = (cx - x1, cy + y1, z_pos)
        p3 = (cx - x0, cy + y1, z_pos)
    return gc.bm_add_quad_g(bm, p0, p1, p2, p3, uv_box, mat_idx)


def add_qcvn_45m_face(bm, cx, cy, z_base, facing_pos_z, mat_idx, radius=0.300):
    """Build crisp double-sided QCVN 41:2019 P.117 circular red-border '4.5m' sign face (42 tris/side)."""
    dz = 1.0 if facing_pos_z else -1.0
    sc = radius / 0.250
    # 1. Outer QCVN crimson red circular disc (10-gon = 8 tris; R = 0.30m -> Y in [5.00..5.60m]!)
    add_disc_z(bm, cx, cy, z_base + dz * 0.008, radius, 10, facing_pos_z, mat_idx, UV_S3_PURE_RED)
    # 2. Inner crisp white circular disc (10-gon = 8 tris; bold crimson border!)
    add_disc_z(bm, cx, cy, z_base + dz * 0.016, radius * 0.776, 10, facing_pos_z, mat_idx, UV_S3_PURE_WHT)

    # 3. Top & Bottom QCVN P.117 Black Height-Limit Pointer Triangles (2 tris)
    zt = z_base + dz * 0.024
    if facing_pos_z:
        add_tri_g(bm, (cx - 0.044 * sc, cy + 0.168 * sc, zt), (cx, cy + 0.114 * sc, zt), (cx + 0.044 * sc, cy + 0.168 * sc, zt), UV_S3_PURE_BLK, mat_idx)
        add_tri_g(bm, (cx - 0.044 * sc, cy - 0.168 * sc, zt), (cx + 0.044 * sc, cy - 0.168 * sc, zt), (cx, cy - 0.114 * sc, zt), UV_S3_PURE_BLK, mat_idx)
    else:
        add_tri_g(bm, (cx + 0.044 * sc, cy + 0.168 * sc, zt), (cx, cy + 0.114 * sc, zt), (cx - 0.044 * sc, cy + 0.168 * sc, zt), UV_S3_PURE_BLK, mat_idx)
        add_tri_g(bm, (cx + 0.044 * sc, cy - 0.168 * sc, zt), (cx - 0.044 * sc, cy - 0.168 * sc, zt), (cx, cy - 0.114 * sc, zt), UV_S3_PURE_BLK, mat_idx)

    # 4. Crisp Geometric '4.5m' Numerals & Unit (12 quads + 1 dot triangle = 25 tris!)
    # '4' (3 strokes: left-upper vertical, crossbar, full right vertical)
    add_glyph_rect_z(bm, cx, cy, zt, -0.146 * sc, -0.008 * sc, -0.124 * sc,  0.074 * sc, facing_pos_z, mat_idx, UV_S3_PURE_BLK)
    add_glyph_rect_z(bm, cx, cy, zt, -0.146 * sc, -0.024 * sc, -0.068 * sc, -0.004 * sc, facing_pos_z, mat_idx, UV_S3_PURE_BLK)
    add_glyph_rect_z(bm, cx, cy, zt, -0.094 * sc, -0.074 * sc, -0.072 * sc,  0.074 * sc, facing_pos_z, mat_idx, UV_S3_PURE_BLK)
    # '.' (compact bold decimal dot — 1 crisp triangle = 1 tri)
    if facing_pos_z:
        add_tri_g(bm, (cx - 0.058 * sc, cy - 0.074 * sc, zt), (cx - 0.036 * sc, cy - 0.074 * sc, zt), (cx - 0.047 * sc, cy - 0.050 * sc, zt), UV_S3_PURE_BLK, mat_idx)
    else:
        add_tri_g(bm, (cx + 0.058 * sc, cy - 0.074 * sc, zt), (cx + 0.036 * sc, cy - 0.074 * sc, zt), (cx + 0.047 * sc, cy - 0.050 * sc, zt), UV_S3_PURE_BLK, mat_idx)
    # '5' (5 strokes: top, upper-left, mid, lower-right, bottom)
    add_glyph_rect_z(bm, cx, cy, zt, -0.024 * sc,  0.052 * sc,  0.048 * sc,  0.074 * sc, facing_pos_z, mat_idx, UV_S3_PURE_BLK)
    add_glyph_rect_z(bm, cx, cy, zt, -0.024 * sc, -0.006 * sc, -0.003 * sc,  0.052 * sc, facing_pos_z, mat_idx, UV_S3_PURE_BLK)
    add_glyph_rect_z(bm, cx, cy, zt, -0.024 * sc, -0.010 * sc,  0.048 * sc,  0.010 * sc, facing_pos_z, mat_idx, UV_S3_PURE_BLK)
    add_glyph_rect_z(bm, cx, cy, zt,  0.027 * sc, -0.074 * sc,  0.048 * sc, -0.006 * sc, facing_pos_z, mat_idx, UV_S3_PURE_BLK)
    add_glyph_rect_z(bm, cx, cy, zt, -0.024 * sc, -0.074 * sc,  0.048 * sc, -0.052 * sc, facing_pos_z, mat_idx, UV_S3_PURE_BLK)
    # 'm' (4 strokes: top bar + left, center, right legs)
    add_glyph_rect_z(bm, cx, cy, zt,  0.064 * sc,  0.012 * sc,  0.150 * sc,  0.032 * sc, facing_pos_z, mat_idx, UV_S3_PURE_BLK)
    add_glyph_rect_z(bm, cx, cy, zt,  0.064 * sc, -0.074 * sc,  0.082 * sc,  0.014 * sc, facing_pos_z, mat_idx, UV_S3_PURE_BLK)
    add_glyph_rect_z(bm, cx, cy, zt,  0.098 * sc, -0.074 * sc,  0.116 * sc,  0.014 * sc, facing_pos_z, mat_idx, UV_S3_PURE_BLK)
    add_glyph_rect_z(bm, cx, cy, zt,  0.132 * sc, -0.074 * sc,  0.150 * sc,  0.014 * sc, facing_pos_z, mat_idx, UV_S3_PURE_BLK)


# ===========================================================================
# 1. kit_vn_port_container_canyon_5h.glb (28.0m W x 13.0m H x 14.0m D, <=420t, 1 mat)
# ===========================================================================
def build_01_kit_vn_port_container_canyon_5h():
    """Dense 2-row x 2-bay shipping container terminal canyon: varied 3-, 4-, and 5-high
    stacked 40ft corrugated unbranded shipping containers (rust-red, deep navy, teal,
    ochre, light-grey) with realistic staggered tops & narrow central shadow aisle!
    STRICT: 1 material (mat_km03_port_logistics), <= 420 tris, 0 brand logos!
    """
    gc.clear_scene_safely()
    m_port = make_mat_port()  # ONLY 1 material!
    bm = bmesh.new()

    # 1. Concrete Terminal Yard Slab (exact 28.0m W_x x 0.12m H x 14.0m D_z, Y=0.0..0.12m -> 10 tris)
    gc.bm_add_box_uv_g(bm, (0.0, 0.06, 0.0), (28.00, 0.12, 14.00), 0, UV_P3_HR_CONC, skip_bottom=True)

    # 2. 2-Row (North/South across 3.0m central shadow aisle Z=[-1.5..+1.5]) x 2-Bay (West/East)
    # Each row holds 2 parallel 40ft lanes (outer Z=+-5.62m, inner canyon wall Z=+-2.82m)
    # 5-High container stack height: 0.12 + 5 * 2.576 = 13.000m EXACT!
    cont_l = 12.20
    cont_w = 2.44
    cont_h = 2.576

    # Rich unbranded corrugated container color palette (all inside mat_km03_port_logistics!)
    c_rust = UV_P3_CONT_RUST
    c_navy = UV_P3_CONT_NAVY
    c_teal = UV_P3_CONT_GREEN
    c_ocea = UV_P3_ALU_TEAL
    c_ochr = UV_P3_CONT_OCHRE
    c_grey = UV_P3_WH_GREY
    c_whte = UV_P3_WH_WHITE

    # 8 Container Stacks (2 bays x 4 lanes) with authentic varied 3H, 4H, 5H staggered canyon skyline!
    # Format: (bay_cx, lane_cz, [list of tier UV colors bottom -> top])
    stacks = [
        # Front-Outer Row (+Z = +5.62m): West 3H, East 4H (terraced step up into canyon!)
        (-7.35,  5.62, [c_navy, c_rust, c_grey]),
        ( 7.35,  5.62, [c_rust, c_ochr, c_teal, c_navy]),
        # Front-Inner Canyon Wall (+Z = +2.82m): West 5H (13.0m!), East 4H
        (-7.20,  2.82, [c_ochr, c_teal, c_rust, c_grey, c_navy]),
        ( 7.20,  2.82, [c_navy, c_whte, c_rust, c_ochr]),
        # Rear-Inner Canyon Wall (-Z = -2.82m): West 4H, East 5H (13.0m!)
        (-7.25, -2.82, [c_teal, c_navy, c_ochr, c_rust]),
        ( 7.25, -2.82, [c_grey, c_rust, c_navy, c_teal, c_ochr]),
        # Rear-Outer Row (-Z = -5.62m): West 5H (13.0m!), East 3H
        (-7.35, -5.62, [c_rust, c_grey, c_navy, c_ocea, c_teal]),
        ( 7.35, -5.62, [c_ochr, c_navy, c_rust]),
    ]

    for s_idx, (bx, bz, tiers) in enumerate(stacks):
        n_t = len(tiers)
        for ti, uv_c in enumerate(tiers):
            y_bot = 0.12 + ti * cont_h
            cy = y_bot + cont_h * 0.5
            # Subtle realistic +/- 0.12m stacking stagger along X (stays strictly inside +-14.0m!)
            dx = ((s_idx * 3 + ti * 5) % 5 - 2) * 0.06
            is_top = (ti == n_t - 1)
            # For narrow light-grey corrugated sheet patches, split long sides into 2 seamless segments
            # so corrugation rib density matches the 40ft container bands!
            if uv_c in (c_grey, c_whte):
                x_mid = bx + dx
                hx = cont_l * 0.5
                hz = cont_w * 0.5
                y0, y1 = y_bot, y_bot + cont_h
                z0, z1 = bz - hz, bz + hz
                uv_use = c_whte
                for seg_x0, seg_x1 in ((x_mid - hx, x_mid), (x_mid, x_mid + hx)):
                    gc.bm_add_quad_g(bm, (seg_x0, y0, z1), (seg_x1, y0, z1), (seg_x1, y1, z1), (seg_x0, y1, z1), uv_use, 0)
                    gc.bm_add_quad_g(bm, (seg_x1, y0, z0), (seg_x0, y0, z0), (seg_x0, y1, z0), (seg_x1, y1, z0), uv_use, 0)
                gc.bm_add_quad_g(bm, (x_mid + hx, y0, z1), (x_mid + hx, y0, z0), (x_mid + hx, y1, z0), (x_mid + hx, y1, z1), uv_use, 0)
                gc.bm_add_quad_g(bm, (x_mid - hx, y0, z0), (x_mid - hx, y0, z1), (x_mid - hx, y1, z1), (x_mid - hx, y1, z0), UV_P3_BARGE_STEEL, 0)
                if is_top:
                    gc.bm_add_quad_g(bm, (x_mid - hx, y1, z1), (x_mid + hx, y1, z1), (x_mid + hx, y1, z0), (x_mid - hx, y1, z0), uv_use, 0)
            else:
                # Corrugated container sides + slightly darker ribbed steel end doors!
                gc.bm_add_box_uv_g(
                    bm, (bx + dx, cy, bz), (cont_l, cont_h, cont_w), 0,
                    uv_front=uv_c, uv_back=uv_c,
                    uv_left=UV_P3_BARGE_STEEL if (ti % 3 == 0) else uv_c,
                    uv_right=uv_c,
                    uv_top=uv_c,
                    skip_bottom=True,
                    skip_top=(not is_top),
                )

    # 3. Industrial Yard Dunnage Curbs & Two Steel Terminal Aisle Bollard Bumpers framing central shadow aisle!
    for ax in (-13.65, 13.65):
        for az in (-1.38, 1.38):
            gc.bm_add_box_uv_g(bm, (ax, 0.56, az), (0.28, 0.88, 0.28), 0, UV_P3_ALU_AMBER, skip_bottom=True)

    return gc.export_world_glb(
        "Kit_VN_Port_ContainerCanyon_5H", bm, [m_port],
        os.path.join(BUILDINGS_DIR, "kit_vn_port_container_canyon_5h.glb"),
        orm_mat_map=ORM_MAP,
    )


# ===========================================================================
# 2. kit_vn_port_weighbridge_booth.glb (16.0m W x 4.2m H x 6.2m D, <=320t, <=2 mats)
# ===========================================================================
def build_02_kit_vn_port_weighbridge_booth():
    """Heavy galvanized steel truck weighbridge deck (14m x 3.6m, 0.25m low ramp platform)
    + concrete dispatch/checker booth (4.5m x 3.2m w/ sloped canopy & observation window)
    + yellow-black wheel guard kerbs & raised boom arm! Neutral VN port architecture, 0 brand text.
    STRICT: 2 materials (mat_km03_port_logistics + mat_km03_signs_props), <= 320 tris!
    """
    gc.clear_scene_safely()
    m_port = make_mat_port()                   # 0 (galvanized deck, concrete booth, dark window, canopy)
    m_sign = make_mat_signs_km03(0.42, 0.14)   # 1 (yellow-black wheel kerbs, red-white raised boom, yellow housing)
    bm = bmesh.new()

    # Exact footprint: X in [-8.00 .. +8.00] (16.0m), Y in [0.00 .. +4.20] (4.2m), Z in [-3.10 .. +3.10] (6.2m)!
    # 1. Heavy Galvanized Steel Truck Weighbridge Deck (14.0m L x 3.6m W, Z in [-0.50 .. +3.10], Y=0.0..0.25m)
    gc.bm_add_box_uv_g(
        bm, (0.0, 0.125, 1.30), (14.00, 0.25, 3.60), 0,
        uv_front=UV_P3_BARGE_STEEL, uv_back=UV_P3_BARGE_STEEL,
        uv_left=UV_P3_BARGE_STEEL, uv_right=UV_P3_BARGE_STEEL,
        uv_top=UV_P3_PORT_GRATE, skip_bottom=True,
    )
    # Twin galvanized steel heavy truck wheel-plate runner strips atop weigh deck (4 tris!)
    for tz in (0.45, 2.15):
        gc.bm_add_quad_g(bm, (-6.92, 0.256, tz + 0.48), (6.92, 0.256, tz + 0.48), (6.92, 0.256, tz - 0.48), (-6.92, 0.256, tz - 0.48), UV_P3_WH_GREY, 0)
    # Concrete Approach & Departure Ramps (X=-8.0..-7.0 and X=+7.0..+8.0, Y=0.0..0.25m)
    add_wedge_ramp_x(bm, -8.00, -7.00, -0.50, 3.10, 0.0, 0.25, 0, UV_P3_HR_CONC, UV_P3_HR_CONC)
    add_wedge_ramp_x(bm,  8.00,  7.00, -0.50, 3.10, 0.0, 0.25, 0, UV_P3_HR_CONC, UV_P3_HR_CONC)

    # 2. Yellow-Black Wheel Guard Guide Kerbs along front (+Z=+2.98) & rear (+Z=-0.38) of 14m deck!
    # Split into 2 segments each (7m each) for crisp unstretched diagonal chevrons!
    for kz in (-0.38, 2.98):
        for kx in (-3.50, 3.50):
            gc.bm_add_box_uv_g(bm, (kx, 0.37, kz), (6.92, 0.24, 0.24), 1, UV_S3_YB_CURB, skip_bottom=True)

    # 3. Concrete Port Dispatch / Checker Booth (4.50m W_x x 2.55m D_z body + 3.20m overhanging canopy!)
    # Seated on raised concrete plinth at X=[-2.25..+2.25], Z=[-3.10..-0.55], Y=0.0..3.05m
    gc.bm_add_box_uv_g(bm, (0.0, 0.14, -1.825), (4.66, 0.28, 2.55), 0, UV_P3_BARGE_STEEL, skip_bottom=True)
    gc.bm_add_box_uv_g(
        bm, (0.0, 1.665, -1.825), (4.50, 2.77, 2.48), 0,
        uv_front=UV_P3_WH_WHITE, uv_back=UV_P3_HR_CONC,
        uv_left=UV_P3_HR_CONC, uv_right=UV_P3_HR_CONC,
        uv_top=UV_P3_HR_CONC, skip_bottom=True, skip_top=True,
    )
    # Recessed Front Panoramic Observation Window (+Z=-0.56) + Side Checker Windows (-X & +X) + Door!
    gc.bm_add_box_uv_g(bm, (0.0, 1.72, -0.56), (3.65, 1.24, 0.08), 0, UV_P3_HR_GLASS)
    # Crisp aluminum window sill & center mullion
    gc.bm_add_box_uv_g(bm, (0.0, 1.07, -0.52), (3.76, 0.08, 0.16), 0, UV_P3_BARGE_STEEL)
    gc.bm_add_box_uv_g(bm, (0.0, 1.72, -0.52), (0.08, 1.24, 0.06), 0, UV_P3_BARGE_STEEL)
    # Side observation window (+X) & steel dispatch door (-X)
    gc.bm_add_box_uv_g(bm, (2.26, 1.72, -1.75), (0.06, 1.12, 1.45), 0, UV_P3_HR_GLASS)
    gc.bm_add_box_uv_g(bm, (-2.26, 1.32, -1.85), (0.06, 2.08, 0.92), 0, UV_P3_ALU_TEAL, skip_bottom=True)

    # 4. Cantilevered Sloped Corrugated Steel Booth Canopy (5.30m W x 3.20m D, Z=[-3.10..+0.10]!)
    add_sloped_slab_z(
        bm, -2.65, 2.65,
        3.58, 0.10,
        3.12, -3.10,
        0.14, 0, UV_P3_ALU_TEAL, UV_P3_BARGE_STEEL,
    )
    # Twin diagonal canopy support struts + compact exterior AC unit on rear roof
    for sx in (-2.05, 2.05):
        add_lite_strut(bm, (sx, 2.75, -0.58), (sx, 3.44, -0.02), 0.08, 0, UV_P3_BARGE_STEEL)
    gc.bm_add_box_uv_g(bm, (-1.20, 3.55, -2.25), (0.86, 0.56, 0.42), 0, UV_P3_WH_GREY, skip_bottom=True)

    # 5. Neutral Wall-Mounted Digital Weight Readout Box on Booth Fascia (0 brand text!)
    gc.bm_add_box_uv_g(bm, (1.28, 2.68, -0.52), (1.18, 0.44, 0.12), 1, UV_S3_PURE_BLK)
    gc.bm_add_quad_g(bm, (0.80, 2.58, -0.455), (1.76, 2.58, -0.455), (1.76, 2.78, -0.455), (0.80, 2.78, -0.455), UV_S3_PURE_RED, 1)

    # 6. Motorized Port Barrier Pedestal & Raised Red-White Boom Arm (X=+5.40, Z=-0.72, top Y=4.20m EXACT!)
    gc.bm_add_box_uv_g(bm, (5.40, 0.56, -0.72), (0.44, 1.12, 0.44), 1, UV_S3_PURE_YEL, skip_bottom=True)
    gc.bm_add_box_uv_g(bm, (5.40, 1.16, -0.72), (0.48, 0.08, 0.48), 1, UV_S3_PURE_BLK, skip_bottom=True)
    # Raised 3.35m red-white boom arm angling dynamically upward at ~72 deg reaching exact Y = 4.20m!
    p_b0 = Vector((5.40, 0.96, -0.72))
    p_b1 = Vector((5.40, 4.14,  0.34))
    gc.bm_add_beam_g(bm, (p_b0.x, p_b0.y, p_b0.z), (p_b1.x, p_b1.y, p_b1.z), 0.14, 1, UV_S3_RW_CHEVRON)

    # 7. Two Protective Yellow-Black Corner Bollards protecting booth approach corners
    for bx in (-2.75, 2.75):
        gc.bm_add_box_uv_g(bm, (bx, 0.46, -0.74), (0.20, 0.92, 0.20), 1, UV_S3_YB_CURB, skip_bottom=True)

    return gc.export_world_glb(
        "Kit_VN_Port_WeighbridgeBooth", bm, [m_port, m_sign],
        os.path.join(BUILDINGS_DIR, "kit_vn_port_weighbridge_booth.glb"),
        orm_mat_map=ORM_MAP,
    )


# ===========================================================================
# 3. prop_vn_port_quay_bollard_fender.glb (18.0m W x 1.35m H x 1.6m D, <=180t, 1 mat)
# ===========================================================================
def build_03_prop_vn_port_quay_bollard_fender():
    """Modular river-port concrete quay edge beam (18m long) with yellow-black safety edge curb,
    3 heavy cast-iron T-head mooring bollards on top, and 4 thick dark-rubber marine dock fenders
    hanging down the water-facing vertical apron (+Z)!
    STRICT: 1 material (mat_km03_signs_props), <= 180 tris!
    """
    gc.clear_scene_safely()
    m_sign = make_mat_signs_km03(roughness=0.72, metallic=0.12)  # ONLY 1 material!
    bm = bmesh.new()

    # Exact envelope: X in [-9.00 .. +9.00] (18.0m), Y in [0.00 .. +1.35] (1.35m), Z in [-0.80 .. +0.80] (1.60m)!
    # Water-facing vertical quay apron faces +Z!
    # 1. Main Reinforced Concrete Quay Capping Beam (18.0m W x 0.72m H x 1.28m D, Z=[-0.80..+0.48], Y=0.0..0.72m -> 10 tris)
    gc.bm_add_box_uv_g(
        bm, (0.0, 0.36, -0.16), (18.00, 0.72, 1.28), 0,
        uv_front=UV_S3_CONC_WARM, uv_back=UV_S3_CONC_MID,
        uv_left=UV_S3_CONC_MID, uv_right=UV_S3_CONC_MID,
        uv_top=UV_S3_CONC_MID, skip_bottom=True,
    )

    # 2. Yellow-Black Diagonal Safety Edge Curb along top water edge (3 x 6m panels = 18.0m, Y=0.72..0.90m -> 30 tris)
    for cx in (-6.00, 0.00, 6.00):
        gc.bm_add_box_uv_g(
            bm, (cx, 0.81, 0.34), (6.00, 0.18, 0.28), 0,
            uv_front=UV_S3_YB_CURB, uv_back=UV_S3_YB_CURB,
            uv_left=UV_S3_PURE_YEL, uv_right=UV_S3_PURE_YEL,
            uv_top=UV_S3_YB_CURB, skip_bottom=True,
        )

    # 3. Three Heavy Cast-Iron T-Head Mooring Bollards atop quay beam at X = -6.0, 0.0, +6.0, Z = -0.26 (3 x 30 = 90 tris)
    for bx in (-6.00, 0.00, 6.00):
        # Cast-iron bolted base flange (Y = 0.72..0.80m -> 10 tris)
        gc.bm_add_box_uv_g(bm, (bx, 0.76, -0.26), (0.56, 0.08, 0.56), 0, UV_S3_PURE_BLK, skip_bottom=True)
        # Heavy tapered cast-iron bollard trunk (Y = 0.80..1.18m, skip_bottom & skip_top -> 8 tris)
        gc.bm_add_box_uv_g(bm, (bx, 0.99, -0.26), (0.28, 0.38, 0.28), 0, UV_S3_PURE_BLK, skip_bottom=True, skip_top=True)
        # Wide cast-iron T-head mooring horn crossbar reaching exact Y = 1.35m (12 tris)
        gc.bm_add_box_uv_g(bm, (bx, 1.265, -0.26), (0.72, 0.17, 0.32), 0, UV_S3_PURE_BLK)

    # 4. Four Thick Dark-Rubber Marine Dock Fenders hanging on water-facing vertical apron (+Z)
    # Placed symmetrically at X = -6.75, -2.25, +2.25, +6.75; protrude Z=+0.48..+0.80m (exact D_z = 1.60m!)
    for fx in (-6.75, -2.25, 2.25, 6.75):
        # Thick trapezoidal/box dark rubber marine D-fender block (0.96m W x 0.56m H x 0.32m thick -> 4 x 10 = 40 tris!)
        gc.bm_add_box_uv_g(bm, (fx, 0.36, 0.64), (0.96, 0.56, 0.32), 0, UV_S3_PURE_BLK, skip_bottom=False)

    return gc.export_world_glb(
        "Prop_VN_Port_QuayBollardFender", bm, [m_sign],
        os.path.join(PROPS_DIR, "prop_vn_port_quay_bollard_fender.glb"),
        orm_mat_map=ORM_MAP,
    )


# ===========================================================================
# 4. prop_vn_port_cargo_stack.glb (8.2m W x 2.6m H x 5.8m D, <=280t, 1 mat)
# ===========================================================================
def build_04_prop_vn_port_cargo_stack():
    """Bustling river-port freight cluster: wrapped blue-tarped cargo pallets, stacked wooden
    freight crates, 3 large grey steel wire-rod coils on timber cradles, and a compact yellow
    warehouse forklift silhouette beside them!
    STRICT: 1 material (mat_km03_port_logistics), <= 280 tris!
    """
    gc.clear_scene_safely()
    m_port = make_mat_port()  # ONLY 1 material (normal + ORM wired)!
    bm = bmesh.new()

    # Exact envelope: X in [-4.10 .. +4.10] (8.20m), Y in [0.00 .. +2.60] (2.60m), Z in [-2.90 .. +2.90] (5.80m)!
    # 1. Wrapped Blue-Tarped Cargo Pallets (Rear-Left X=[-4.10..-0.90], Z=[-2.90..+0.10] -> 28 tris)
    # Timber pallet base (Y = 0.0..0.18m, top covered by tarp -> skip_top=True!)
    gc.bm_add_box_uv_g(bm, (-2.55, 0.09, -1.45), (3.10, 0.18, 2.90), 0, UV_P3_WOOD_SLAT, skip_bottom=True, skip_top=True)
    # Bulky blue-tarped lower freight bale (Y = 0.18..1.52m)
    gc.bm_add_box_uv_g(bm, (-2.55, 0.85, -1.45), (2.96, 1.34, 2.72), 0, UV_P3_ALU_TEAL, skip_bottom=True)
    # Offset upper blue-tarped cargo pallet (Y = 1.52..2.42m)
    gc.bm_add_box_uv_g(bm, (-2.85, 1.97, -1.65), (1.88, 0.90, 1.72), 0, UV_P3_CONT_NAVY, skip_bottom=True)

    # 2. Stacked Wooden Freight Crates (Front-Left X=[-4.10..-0.85], Z=[+0.55..+2.90] -> 30 tris)
    # Large base export wooden crate (Y = 0.0..1.24m)
    gc.bm_add_box_uv_g(bm, (-2.85, 0.62, 1.85), (2.50, 1.24, 2.10), 0, UV_P3_WOOD_SLAT, skip_bottom=True)
    # Upper staggered golden-timber freight crate (Y = 1.24..2.12m)
    gc.bm_add_box_uv_g(bm, (-2.95, 1.68, 1.78), (1.68, 0.88, 1.50), 0, UV_P3_CONT_OCHRE, skip_bottom=True)
    # Side smaller timber crate (Y = 0.0..0.86m)
    gc.bm_add_box_uv_g(bm, (-1.15, 0.43, 1.95), (0.86, 0.86, 1.38), 0, UV_P3_WOOD_SLAT, skip_bottom=True)

    # 3. Three Large Grey Steel Wire-Rod Coils on Timber Cradles (Rear-Right X=[-0.30..+4.10], Z=[-2.90..-0.40] -> 74 tris)
    # Twin long timber chock cradle rails resting flush at Y = 0.0..0.22m (2 x 10 = 20 tris)
    for cz in (-2.28, -1.06):
        gc.bm_add_box_uv_g(bm, (1.88, 0.11, cz), (4.30, 0.22, 0.24), 0, UV_P3_WOOD_SLAT, skip_bottom=True)
    # 3 heavy grey ribbed steel wire-rod coils (6-seg horizontal cylinders along Z w/ dark steel core ends -> 3 x 20 = 60 tris)
    for cx in (0.45, 1.92, 3.38):
        z0_c, z1_c = -2.26, -1.08
        rad_c = 0.66
        r_b, r_f = [], []
        for s in range(6):
            a = 2.0 * math.pi * s / 6
            px = cx + rad_c * math.cos(a)
            py = 0.78 + rad_c * math.sin(a)
            r_b.append(bm.verts.new(gc.g2b(px, py, z0_c)))
            r_f.append(bm.verts.new(gc.g2b(px, py, z1_c)))
        u0, v0, u1, v1 = UV_P3_WH_GREY
        uv_layer = bm.loops.layers.uv.verify()
        for s in range(6):
            sn = (s + 1) % 6
            f = bm.faces.new((r_b[s], r_f[s], r_f[sn], r_b[sn]))
            f.material_index = 0
            for lp, uv in zip(f.loops, ((u0, v0), (u1, v0), (u1, v1), (u0, v1))):
                lp[uv_layer].uv = uv
        cu0, cv0, cu1, cv1 = UV_P3_BARGE_STEEL
        cum, cvm = 0.5 * (cu0 + cu1), 0.5 * (cv0 + cv1)
        for ring in (r_f, list(reversed(r_b))):
            fc = bm.faces.new(ring)
            fc.material_index = 0
            for lp in fc.loops:
                lp[uv_layer].uv = (cum, cvm)

    # 4. Compact Yellow Warehouse Forklift Silhouette (Front-Right X=[+0.35..+4.10], Z=[+0.35..+2.90], facing -X!)
    # Main yellow forklift chassis & counterweight body (10 + 10 + 10 = 30 tris)
    gc.bm_add_box_uv_g(bm, (2.82, 0.75, 1.70), (2.56, 0.94, 1.30), 0, UV_P3_ALU_AMBER, skip_bottom=True)
    gc.bm_add_box_uv_g(bm, (3.62, 1.24, 1.70), (0.94, 0.44, 1.26), 0, UV_P3_ALU_AMBER, skip_bottom=True)
    gc.bm_add_box_uv_g(bm, (2.72, 1.48, 1.70), (0.56, 0.52, 0.56), 0, UV_P3_DARK_RUBBER, skip_bottom=True)
    # 4 Forklift Rubber Tires flush at Y = 0.000 (5-seg outer-capped -> 4 x 13 = 52 tris, saves 12 tris!)
    for wx, rad in ((1.86, 0.30), (3.68, 0.24)):
        for wz, sgn in ((1.02, -1), (2.38, +1)):
            hw = 0.12
            z0, z1 = wz - hw, wz + hw
            rl, rr = [], []
            for s in range(5):
                a = 2.0 * math.pi * s / 5 + math.pi / 10.0
                px = wx + rad * math.cos(a)
                py = rad + rad * math.sin(a)
                rl.append(bm.verts.new(gc.g2b(px, py, z0)))
                rr.append(bm.verts.new(gc.g2b(px, py, z1)))
            u0, v0, u1, v1 = UV_P3_DARK_RUBBER
            uv_layer = bm.loops.layers.uv.verify()
            for s in range(5):
                sn = (s + 1) % 5
                f = bm.faces.new((rl[s], rr[s], rr[sn], rl[sn]))
                f.material_index = 0
                for lp, uv in zip(f.loops, ((u0, v0), (u1, v0), (u1, v1), (u0, v1))):
                    lp[uv_layer].uv = uv
            cap = rr if sgn > 0 else list(reversed(rl))
            fc = bm.faces.new(cap)
            fc.material_index = 0
            um, vm = 0.5 * (u0 + u1), 0.5 * (v0 + v1)
            for lp in fc.loops:
                lp[uv_layer].uv = (um, vm)
    # Tall Twin Vertical Steel Mast Rails reaching exact H_y = 2.60m! (2 x 8 = 16 tris)
    for mz in (1.30, 2.10):
        gc.bm_add_box_uv_g(bm, (1.44, 1.38, mz), (0.16, 2.44, 0.14), 0, UV_P3_BARGE_STEEL, skip_bottom=True, skip_top=True)
    # Twin Horizontal Steel Forks pointing toward crates (X=+0.38..+1.36 -> 2 x 8 = 16 tris)
    for fz in (1.38, 2.02):
        gc.bm_add_box_uv_g(bm, (0.86, 0.22, fz), (1.02, 0.08, 0.14), 0, UV_P3_BARGE_STEEL, skip_bottom=True, skip_top=False)
    # Overhead ROPS Safety Cage Roof + 2 Rear Pillars (10 + 12 = 22 tris -> total ~272 <= 280!)
    gc.bm_add_box_uv_g(bm, (2.68, 2.26, 1.70), (1.38, 0.10, 1.18), 0, UV_P3_BARGE_STEEL, skip_bottom=True)
    for pz in (1.20, 2.20):
        add_lite_strut(bm, (3.28, 1.40, pz), (3.24, 2.24, pz), 0.08, 0, UV_P3_BARGE_STEEL)

    # Shift cleanly so lowest wheel point rests at Y = 0.000 (keep crates/pallets anchored via exact wheel phase)
    min_z_b = min(v.co.z for v in bm.verts)
    if abs(min_z_b) > 1e-4:
        for v in bm.verts:
            v.co.z -= min_z_b

    return gc.export_world_glb(
        "Prop_VN_Port_CargoStack", bm, [m_port],
        os.path.join(PROPS_DIR, "prop_vn_port_cargo_stack.glb"),
        recalc_normals=True,
        orm_mat_map=ORM_MAP,
    )


# ===========================================================================
# 5. prop_vn_port_trailer_convoy.glb (2.8m W x 4.1m H x 28.5m D, <=420t, <=2 mats)
# ===========================================================================
def build_05_prop_vn_port_trailer_convoy():
    """Queued convoy of TWO realistic Vietnamese port semi-tractor trucks parked in line
    (~3.5m apart): lead white-cab tractor pulling a bright orange chassis with a 40ft
    teal/red unbranded container, followed by a blue-cab tractor pulling an empty flatbed
    container chassis!
    STRICT: 2 materials (mat_km03_port_logistics + mat_km04_bridge_river), <= 420 tris!
    """
    gc.clear_scene_safely()
    m_port = make_mat_port()          # 0 (white cab, blue cab, dark windshield/tires, rust-red end doors)
    m_br = make_mat_bridge_river()    # 1 (bright orange chassis & turquoise-teal 40ft corrugated container!)
    bm = bmesh.new()

    # Exact envelope: W_x = 2.80m (X=[-1.40..+1.40]), H_y = 4.10m (Y=[0..4.10]), D_z = 28.50m (Z=[-14.25..+14.25])!
    # Forward = +Z!
    def add_tractor_cab(z_front, uv_cab, uv_bumper, has_aero_roof=True):
        """Compact authentic Vietnamese forward-control port tractor cab (~42 tris)."""
        cab_l = 2.38
        z_face = z_front - 0.012  # Leaves exact 12mm for flush windshield/grille inside Z <= +14.250!
        zc = z_face - cab_l * 0.5
        # Main cab shell (Y = 0.96..3.26m, W = 2.48m -> 10 tris)
        gc.bm_add_box_uv_g(bm, (0.0, 2.11, zc), (2.48, 2.30, cab_l), 0, uv_cab, skip_bottom=True)
        # Lower front bumper & steps (Y = 0.44..0.96m, top hidden under cab -> 8 tris)
        gc.bm_add_box_uv_g(bm, (0.0, 0.70, z_face - 0.52), (2.52, 0.52, 1.04), 0, uv_bumper, skip_bottom=True, skip_top=True)
        # Sleek aerodynamic roof wedge fairing (6 tris instead of 12!)
        if has_aero_roof:
            y0, y1 = 3.26, 3.88
            zf_w, zb_w = z_face - 0.14, z_face - 2.32
            gc.bm_add_quad_g(bm, (-1.14, y0, zf_w), (1.14, y0, zf_w), (1.14, y1, zb_w), (-1.14, y1, zb_w), uv_cab, 0)
            gc.bm_add_quad_g(bm, (1.14, y0, zb_w), (-1.14, y0, zb_w), (-1.14, y1, zb_w), (1.14, y1, zb_w), uv_cab, 0)
            add_tri_g(bm, (1.14, y0, zf_w), (1.14, y0, zb_w), (1.14, y1, zb_w), uv_cab, 0)
            add_tri_g(bm, (-1.14, y0, zb_w), (-1.14, y0, zf_w), (-1.14, y1, zb_w), uv_cab, 0)
        # Windshield, dark front radiator grille & side cab windows (8 tris!)
        gc.bm_add_quad_g(bm, (-1.10, 2.12, z_front), (1.10, 2.12, z_front), (1.10, 3.04, z_front), (-1.10, 3.04, z_front), UV_P3_HR_GLASS, 0)
        gc.bm_add_quad_g(bm, (-0.96, 1.12, z_front), (0.96, 1.12, z_front), (0.96, 1.92, z_front), (-0.96, 1.92, z_front), UV_P3_BARGE_STEEL, 0)
        for sx in (-1.0, 1.0):
            if sx > 0:
                gc.bm_add_quad_g(bm, (1.252, 2.12, z_face - 0.25), (1.252, 2.12, z_face - 1.50), (1.252, 2.98, z_face - 1.50), (1.252, 2.98, z_face - 0.25), UV_P3_HR_GLASS, 0)
            else:
                gc.bm_add_quad_g(bm, (-1.252, 2.12, z_face - 1.50), (-1.252, 2.12, z_face - 0.25), (-1.252, 2.98, z_face - 0.25), (-1.252, 2.98, z_face - 1.50), UV_P3_HR_GLASS, 0)
            # Crisp 3-sided side mirror pods reaching EXACT X = +/- 1.40m -> W_x = 2.80m! (6 tris each!)
            add_lite_strut(bm, (sx * 1.34, 2.22, z_face - 0.28), (sx * 1.34, 2.76, z_face - 0.28), 0.11, 0, UV_P3_DARK_RUBBER)

    # --- TRUCK 1 (LEAD): Z in [-0.25 .. +14.25] (14.50m L) ---
    # White Cab + Bright Orange Chassis + 40ft Teal/Red Unbranded Container (top Y = 4.10m EXACT!)
    add_tractor_cab(14.25, UV_P3_ALU_WHITE, UV_P3_ALU_TEAL, has_aero_roof=True)
    # Bright Orange Container Trailer Chassis Spine (top hidden by container -> skip_top=True = 8 tris!)
    gc.bm_add_box_uv_g(bm, (0.0, 1.05, 5.875), (2.40, 0.34, 12.25), 1, UV_BR_ORANGE_CLEAN, skip_bottom=True, skip_top=True)
    # 40ft High-Cube Corrugated Teal Container w/ Rust-Red Rear Doors (Z = -0.20 .. +11.68, Y = 1.22..4.10m EXACT! -> 10 tris)
    gc.bm_add_box_uv_g(
        bm, (0.0, 2.66, 5.74), (2.44, 2.88, 11.88), 1,
        uv_front=UV_BR_TEAL_CORR, uv_back=UV_BR_TEAL_CORR,
        uv_left=UV_BR_TEAL_CORR, uv_right=UV_BR_TEAL_CORR,
        uv_top=UV_BR_TEAL_CORR, skip_bottom=True,
    )
    # Contrasting weathered rust-red rear container doors (-Z face at Z = -0.21 -> 2 tris)
    gc.bm_add_quad_g(bm, (1.18, 1.26, -0.21), (-1.18, 1.26, -0.21), (-1.18, 4.06, -0.21), (1.18, 4.06, -0.21), UV_P3_CONT_RUST, 0)
    # Truck 1 Wheels (8 outer-capped 6-seg chunky wheels w/ realistic dark steel hub -> 8 x 16 = 128 tris!)
    for wz, w_wid in ((13.05, 0.34), (10.25, 0.50), (2.25, 0.50), (0.85, 0.50)):
        for wx, sgn in ((-1.04, -1), (1.04, +1)):
            add_outer_capped_wheel_x(bm, wx, 0.50, wz, 0.50, w_wid, sgn, 0, UV_P3_DARK_RUBBER, UV_P3_BARGE_STEEL, segs=6)

    # --- CONVOY SPACING GAP: Z in [-3.75 .. -0.25] = 3.50 m EXACT! ---

    # --- TRUCK 2 (FOLLOWING): Z in [-14.25 .. -3.75] (10.50m L) ---
    # Deep Blue Cab + Empty Bright-Orange Skeletal Flatbed Container Chassis!
    add_tractor_cab(-3.75, UV_P3_CONT_NAVY, UV_P3_ALU_TEAL, has_aero_roof=False)
    # Empty Bright-Orange Skeletal Flatbed Chassis:
    # Twin longitudinal main I-beams (X = +-0.86, Z = -14.25..-5.85, Y = 0.88..1.22m -> 2 x 10 = 20 tris!)
    for ix in (-0.86, 0.86):
        gc.bm_add_box_uv_g(bm, (ix, 1.05, -10.05), (0.28, 0.34, 8.40), 1, UV_BR_ORANGE_STEEL, skip_bottom=True)
    # 3 Transverse Orange Twist-Lock Container Bolsters (front -6.10, mid -10.05, rear -14.08 -> 3 x 10 = 30 tris!)
    for bz in (-6.10, -10.05, -14.08):
        gc.bm_add_box_uv_g(bm, (0.0, 1.10, bz), (2.44, 0.28, 0.34), 1, UV_BR_ORANGE_CLEAN, skip_bottom=True)
    # Compact steel landing gear frame under front of empty chassis (-8.10 -> 8 tris)
    gc.bm_add_box_uv_g(bm, (0.0, 0.62, -8.10), (1.72, 0.54, 0.18), 0, UV_P3_BARGE_STEEL, skip_bottom=True, skip_top=True)
    # Truck 2 Wheels (8 outer-capped 6-seg chunky wheels w/ realistic dark steel hub -> 8 x 16 = 128 tris!)
    for wz, w_wid in ((-4.95, 0.34), (-7.15, 0.50), (-11.95, 0.50), (-13.30, 0.50)):
        for wx, sgn in ((-1.04, -1), (1.04, +1)):
            add_outer_capped_wheel_x(bm, wx, 0.50, wz, 0.50, w_wid, sgn, 0, UV_P3_DARK_RUBBER, UV_P3_BARGE_STEEL, segs=6)

    # Shift slightly if 6-seg wheel flat bottom is above 0.000 (cos(pi/6)=0.866 -> rotate phase or adjust Y so minY=0.000!)
    min_z_b = min(v.co.z for v in bm.verts)
    if abs(min_z_b) > 1e-4:
        for v in bm.verts:
            v.co.z -= min_z_b

    return gc.export_world_glb(
        "Prop_VN_Port_TrailerConvoy", bm, [m_port, m_br],
        os.path.join(PROPS_DIR, "prop_vn_port_trailer_convoy.glb"),
        orm_mat_map=ORM_MAP,
    )


# ===========================================================================
# 6. prop_vn_underbridge_clearance_sign.glb (11.6m W x 5.5m H x 1.0m D, <=180t, 1 mat)
# ===========================================================================
def build_06_prop_vn_underbridge_clearance_sign():
    """Overhead-open QCVN 41:2019 under-bridge height-clearance portal frame:
    two side steel lattice/pipe legs at X = +/- 5.4m, 5.0m clear vertical headroom underneath
    the yellow-black diagonal chevron cross-beam + central circular red-border '4.5m' height
    limit sign disc (double-sided) ready for both Cau Dong Nai under-bridge U-turn loops!
    STRICT: 1 material (mat_km03_signs_props), <= 180 tris, min_clear >= 5.00m for |X| <= 4.95m!
    """
    gc.clear_scene_safely()
    m_sign = make_mat_signs_km03(roughness=0.44, metallic=0.22)  # ONLY 1 material!
    bm = bmesh.new()

    # Exact envelope: X in [-5.80 .. +5.80] (11.6m), Y in [0.00 .. +5.50] (5.5m), Z in [-0.50 .. +0.50] (1.0m)!
    # 1. Two Side Precast Concrete Base Plinths at X = +/- 5.40m (0.80m W x 0.28m H x 1.00m D -> 2 x 10 = 20 tris)
    for sx in (-5.40, 5.40):
        gc.bm_add_box_uv_g(bm, (sx, 0.14, 0.0), (0.80, 0.28, 1.00), 0, UV_S3_CONC_MID, skip_bottom=True)

    # 2. Four Vertical Galvanized Steel Portal Leg Pipes at X = +/- 5.40m, Z = +/- 0.36m (4 x 8 = 32 tris)
    for sx in (-5.40, 5.40):
        for sz in (-0.36, 0.36):
            gc.bm_add_box_uv_g(bm, (sx, 2.87, sz), (0.18, 5.18, 0.18), 0, UV_S3_STEEL_LT, skip_bottom=True, skip_top=True)
        # Twin Diagonal Steel Lattice X-Braces between front & rear legs (2 x 2 x 6 = 24 tris)
        add_lite_strut(bm, (sx, 0.40, -0.36), (sx, 4.90,  0.36), 0.10, 0, UV_S3_STEEL_LT)
        add_lite_strut(bm, (sx, 0.40,  0.36), (sx, 4.90, -0.36), 0.10, 0, UV_S3_STEEL_LT)

    # 3. Overhead Yellow-Black Diagonal Chevron Cross-Beam (X = -5.80..+5.80m, Y = 5.00..5.46m, Z = -0.24..+0.24m)
    # 2 horizontal chevron panels along X (-5.8..0.0 and 0.0..+5.8 -> 11 crisp QCVN stripes, 16 tris!)
    y_b0, y_b1 = 5.00, 5.46
    z_b0, z_b1 = -0.24, 0.24
    # Front (+Z) & Back (-Z) 2-segment chevron faces (8 tris)
    for x0, x1 in ((-5.80, 0.0), (0.0, 5.80)):
        gc.bm_add_quad_g(bm, (x0, y_b0, z_b1), (x1, y_b0, z_b1), (x1, y_b1, z_b1), (x0, y_b1, z_b1), UV_S3_YB_CURB, 0)
        gc.bm_add_quad_g(bm, (x1, y_b0, z_b0), (x0, y_b0, z_b0), (x0, y_b1, z_b0), (x1, y_b1, z_b0), UV_S3_YB_CURB, 0)
    # Top, Bottom, Left & Right caps of beam (8 tris)
    gc.bm_add_quad_g(bm, (-5.80, y_b1, z_b1), (5.80, y_b1, z_b1), (5.80, y_b1, z_b0), (-5.80, y_b1, z_b0), UV_S3_STEEL_LT, 0)
    gc.bm_add_quad_g(bm, (-5.80, y_b0, z_b0), (5.80, y_b0, z_b0), (5.80, y_b0, z_b1), (-5.80, y_b0, z_b1), UV_S3_PURE_YEL, 0)
    gc.bm_add_quad_g(bm, ( 5.80, y_b0, z_b1), (5.80, y_b0, z_b0), (5.80, y_b1, z_b0), ( 5.80, y_b1, z_b1), UV_S3_STEEL_LT, 0)
    gc.bm_add_quad_g(bm, (-5.80, y_b0, z_b0), (-5.80, y_b0, z_b1), (-5.80, y_b1, z_b1), (-5.80, y_b1, z_b0), UV_S3_STEEL_LT, 0)

    # 4. Central Double-Sided Circular QCVN P.117 Red-Border '4.5m' Sign Disc (R=0.30m -> Y in [5.00..5.60m]!)
    add_qcvn_45m_face(bm, 0.0, 5.30,  0.24, True, 0, radius=0.300)
    add_qcvn_45m_face(bm, 0.0, 5.30, -0.24, False, 0, radius=0.300)

    return gc.export_world_glb(
        "Prop_VN_Underbridge_ClearanceSign", bm, [m_sign],
        os.path.join(PROPS_DIR, "prop_vn_underbridge_clearance_sign.glb"),
        orm_mat_map=ORM_MAP,
    )


# ===========================================================================
# BINARY GLB EXACT INSPECTION & CYCLES QA CONTACT SHEET
# ===========================================================================
def inspect_binary_glb(glb_path: str) -> dict:
    with open(glb_path, "rb") as f:
        data = f.read()
    json_len, _ = struct.unpack_from("<I4s", data, 12)
    gltf = json.loads(data[20:20 + json_len].decode("utf-8"))
    bin_off = 20 + json_len
    bin_len, _ = struct.unpack_from("<I4s", data, bin_off)
    bin_data = data[bin_off + 8:bin_off + 8 + bin_len]

    pts = []
    tris = 0
    for mesh in gltf.get("meshes", []):
        for prim in mesh.get("primitives", []):
            acc = gltf["accessors"][prim["attributes"]["POSITION"]]
            bv = gltf["bufferViews"][acc["bufferView"]]
            off = bv.get("byteOffset", 0) + acc.get("byteOffset", 0)
            stride = bv.get("byteStride", 12)
            p_arr = [struct.unpack_from("<fff", bin_data, off + i * stride) for i in range(acc["count"])]
            pts.extend(p_arr)
            if "indices" in prim:
                tris += gltf["accessors"][prim["indices"]]["count"] // 3
            else:
                tris += len(p_arr) // 3
    xs = [p[0] for p in pts]
    ys = [p[1] for p in pts]
    zs = [p[2] for p in pts]
    mats = [m.get("name", "") for m in gltf.get("materials", [])]
    uris = [im.get("uri", "") for im in gltf.get("images", [])]
    return {
        "name": os.path.basename(glb_path),
        "W": max(xs) - min(xs),
        "H": max(ys) - min(ys),
        "D": max(zs) - min(zs),
        "minY": min(ys),
        "tris": tris,
        "mats": mats,
        "mat_count": len(mats),
        "uris": uris,
        "bytes": len(data),
    }


def build_all_6_glbs():
    builders = [
        build_01_kit_vn_port_container_canyon_5h,
        build_02_kit_vn_port_weighbridge_booth,
        build_03_prop_vn_port_quay_bollard_fender,
        build_04_prop_vn_port_cargo_stack,
        build_05_prop_vn_port_trailer_convoy,
        build_06_prop_vn_underbridge_clearance_sign,
    ]
    print("=== BUILDING ALL 6 BRAND-FREE & POLITICAL-FREE v0.2.2 PORT & BRIDGE GLBs ===")
    results = [fn() for fn in builders]
    gc.clear_scene_safely()

    print("\n--- EXACT BINARY GLB INSPECTION (W_x, H_y, D_z, minY, tris, mat_count) ---")
    tot_tris = 0
    tot_bytes = 0
    for r in results:
        info = inspect_binary_glb(r["path"])
        tot_tris += info["tris"]
        tot_bytes += info["bytes"]
        print(
            f"  {info['name']:40s} | W={info['W']:5.2f}m H={info['H']:5.2f}m D={info['D']:5.2f}m | "
            f"minY={info['minY']:+.4f} | tris={info['tris']:4d} | mats={info['mat_count']} {info['mats']} | "
            f"{info['bytes']/1024:5.1f} KB"
        )
    print(f"=== COMPLETE: 6/6 GLBs | Total Tris={tot_tris:,d} | Disk={tot_bytes/1024:.1f} KB (+0.00 MB VRAM!) ===")
    return results


def render_qa_contact_sheet():
    """Re-import all 6 new GLBs & render crisp Cycles QA contact sheet to _staging/world_vn_qa/v022_port_bridge_qa.png."""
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

    scene.world = bpy.data.worlds.new("QA_v022_Port_World")
    scene.world.use_nodes = True
    nt = scene.world.node_tree
    nt.nodes.clear()
    bg = nt.nodes.new("ShaderNodeBackground")
    bg.inputs["Color"].default_value = (0.52, 0.72, 0.94, 1.0)
    bg.inputs["Strength"].default_value = 0.90
    out = nt.nodes.new("ShaderNodeOutputWorld")
    nt.links.new(bg.outputs["Background"], out.inputs["Surface"])

    l_data = bpy.data.lights.new("Sun", type="SUN")
    l_data.energy = 3.5
    l_obj = bpy.data.objects.new("Sun", l_data)
    bpy.context.collection.objects.link(l_obj)
    l_obj.rotation_euler = (math.radians(44), math.radians(18), math.radians(-34))

    bpy.ops.mesh.primitive_plane_add(size=320.0, location=(0.0, 0.0, -0.02))
    gnd = bpy.context.active_object
    gm = bpy.data.materials.new("QA_Ground")
    gm.use_nodes = True
    gm.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.31, 0.32, 0.31, 1.0)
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

    # Back Row (Y = +18..+22): Towering 5H Container Canyon (angled 28 deg to show central aisle!) + Weighbridge Booth
    import_glb("buildings/kit_vn_port_container_canyon_5h.glb", (-16.5, 20.5, 0.0), rot_z_deg=26.0)
    import_glb("buildings/kit_vn_port_weighbridge_booth.glb", (16.5, 16.0, 0.0), rot_z_deg=-18.0)

    # Mid Row (Y = -8..-6): Under-Bridge 4.5m Clearance Portal (angled 22 deg to show twin lattice legs!) + Trailer Convoy
    import_glb("props/prop_vn_underbridge_clearance_sign.glb", (-15.0, -9.0, 0.0), rot_z_deg=20.0)
    import_glb("props/prop_vn_port_trailer_convoy.glb", (11.5, -6.0, 0.0), rot_z_deg=-74.0)

    # Foreground Row (Y = -25..-27): River Quay Bollard/Fender Beam (left) + Cargo Stack w/ Forklift (right)
    import_glb("props/prop_vn_port_quay_bollard_fender.glb", (-10.5, -24.5, 0.0), rot_z_deg=8.0)
    import_glb("props/prop_vn_port_cargo_stack.glb", (12.0, -25.0, 0.0), rot_z_deg=-14.0)

    cd = bpy.data.cameras.new("QA_Cam")
    cd.lens = 26.0
    cd.clip_end = 600.0
    cam = bpy.data.objects.new("QA_Cam", cd)
    bpy.context.collection.objects.link(cam)
    cam.location = Vector((0.5, -52.0, 14.5))
    cam.rotation_euler = (Vector((0.5, -2.0, 3.6)) - cam.location).to_track_quat("-Z", "Y").to_euler()
    scene.camera = cam

    out_p = os.path.join(QA_DIR, "v022_port_bridge_qa.png")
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
    build_all_6_glbs()
    if "--qa-renders" in args:
        render_qa_contact_sheet()


if __name__ == "__main__":
    main()
