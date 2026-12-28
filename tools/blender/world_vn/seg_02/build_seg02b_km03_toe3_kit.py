#!/usr/bin/env python3
"""v0.2.11 seg_02b_tamhiep_daugiay Km 03 (Ham Chui & Vong Xoay Tam Hiep) +5 Rev 6.1/6.2 Hero GLBs.

Authority: ADR-0008 Rev 6.1 & Rev 6.2 (TOE3 100% PBR Reuse -> +0 new textures / 0 MB extra VRAM,
           Physical Albedo sRGB <= 0.85, Baked Vertex AO & Ground Dirt COLOR_0, 1-Seg Bevel &
           Face-Area Weighted Split Normals, 3D Recessed Sky-Reflective Glass roughness=0.09,
           100% Political & Commercial IP Neutrality).

Builds ALL 5 stage-11 Hero GLBs into assets/world_vn/heroes/ referencing ONLY existing external
relative ../textures/<file> URIs (ZERO embedded image binaries, +0 new textures!):

  1. assets/world_vn/heroes/hero_tamhiep_roundabout_island.glb  (<= 3,200 tris, R=17.5m park island)
  2. assets/world_vn/heroes/hero_tamhiep_portal_gantry.glb      (<= 2,600 tris, W=20.0m, clear_H>=5.40m)
  3. assets/world_vn/heroes/hero_tamhiep_welcome_arch.glb       (<= 2,600 tris, W=22.0m, clear_H>=6.40m)
  4. assets/world_vn/heroes/hero_ben_xe_dong_nai_terminal.glb   (<= 4,500 tris, 34x14x15.6m, 4F recessed glass)
  5. assets/world_vn/heroes/hero_tram_xang_suoi_linh.glb        (<= 3,400 tris, 22x14m, clear_H>=5.10m drive-through)

STRICT STAGE 3+ / ADR-0006 NEUTRALITY:
  - ZERO political flags, stars, slogans, party/state/military/religious emblems.
  - ZERO real copyrighted commercial brands (Phuc Lam Petro, Petrolimex, Viglacera, Gree, etc.).
  - NEVER calls bpy.ops.wm.read_factory_settings(); always uses toe3_kit_utils.clear_blender_scene().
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
WORLD_VN_SCRIPTS_DIR = os.path.abspath(os.path.join(SCRIPT_DIR, ".."))
if WORLD_VN_SCRIPTS_DIR not in sys.path:
    sys.path.insert(0, WORLD_VN_SCRIPTS_DIR)

import toe3_kit_utils as tku

HEROES_DIR = os.path.join(tku.WORLD_VN_DIR, "heroes")
QA_DIR = tku.QA_DIR

os.makedirs(HEROES_DIR, exist_ok=True)
os.makedirs(QA_DIR, exist_ok=True)


# ===========================================================================
# PIXEL-VERIFIED UV RECTS ON EXISTING 59 PBR SHEETS (+0 NEW TEXTURES!)
# Blender UV space: V=0 bottom, V=1 top
# ===========================================================================
# 1. vn_bonnuoc_architectural_trim_albedo.jpg (512x512, 4 horizontal bands)
UV_TRIM_WHITE_CONC      = (0.010, 0.834, 0.990, 0.990)  # Weathered off-white concrete
UV_TRIM_BLUE_STRIPE     = (0.010, 0.794, 0.990, 0.816)  # Architectural cobalt-teal accent stripe
UV_TRIM_NAVY_ALU        = (0.010, 0.510, 0.990, 0.742)  # Dark navy-slate matte alucobond grid
UV_TRIM_NAVY_SINGLE_ROW = (0.010, 0.510, 0.990, 0.620)  # Dark navy-slate solid band (dispenser screen/trim)
UV_TRIM_FLUTED_SILVER   = (0.010, 0.264, 0.990, 0.476)  # Fluted light silver-grey aluminum fascia
UV_TRIM_CREAM_STUCCO    = (0.010, 0.134, 0.990, 0.234)  # Warm cream-beige architectural stucco
UV_TRIM_CURB_RW         = (0.004, 0.066, 0.996, 0.114)  # Crisp red-and-off-white painted curbstone
UV_TRIM_PLINTH          = (0.010, 0.004, 0.990, 0.050)  # Weathered grey concrete plinth

# 2. vn_bonnuoc_qcvn_signs_albedo.jpg (512x512)
# Exact top crop of TL highway-green panel: "QL.1A | TAM HIEP | TRANG BOM - DA LAT" + UP ARROW
# v0=0.687 includes the crisp horizontal white divider line at y=158 as a clean 4-sided white inner border!
UV_SIGN_TAMHIEP_GREEN   = (0.014, 0.687, 0.486, 0.988)
UV_SIGN_GALV_STEEL      = (0.512, 0.012, 0.988, 0.488)  # Weathered riveted galvanized steel

# 3. vn_km03_signs_props_albedo.jpg (1024x1024)
UV_KM03_CHEVRON_YB      = (0.696, 0.006, 0.994, 0.166)  # Crisp yellow-black clearance chevron stripes
UV_KM03_PURE_RED        = (0.411, 0.156, 0.417, 0.163)  # Solid QCVN crimson red swatch
UV_KM03_PURE_WHT        = (0.384, 0.156, 0.390, 0.163)  # Solid QCVN off-white swatch
UV_KM03_PURE_BLK        = (0.716, 0.156, 0.722, 0.163)  # Solid QCVN charcoal-black swatch

# 4. vn_km04_bridge_river_albedo.jpg + normal + orm (1024/512/256)
UV_KM04_CONCRETE_WALL   = (0.015, 0.515, 0.485, 0.985)  # Cast-in-place weathered architectural concrete
UV_KM04_RADIAL_STONE    = (0.515, 0.515, 0.985, 0.985)  # Radial fan-pattern granite/travertine paving stone
UV_KM04_DARK_STEEL      = (0.515, 0.265, 0.985, 0.485)  # Dark riveted structural steel
UV_KM04_OCHRE_STUCCO    = (0.015, 0.015, 0.485, 0.230)  # Warm weathered ochre-amber decorative stucco

# 5. vn_materials_roof_albedo.jpg + normal + orm (1024/512/256)
UV_ROOF_PLASTER         = (0.015, 0.515, 0.485, 0.985)  # Matte micro-textured mineral surface (tinted olive for turf/hedge)
UV_ROOF_CONCRETE        = (0.515, 0.265, 0.985, 0.485)  # Weathered precast concrete slab
UV_ROOF_DARK_STEEL      = (0.520, 0.020, 0.980, 0.230)  # Dark architectural steel / louver / hose
UV_ROOF_ZINC_CORR       = (0.264, 0.014, 0.486, 0.486)  # Weathered corrugated zinc

# 6. vn_facades_com_albedo.jpg + normal + orm (1024/512/256)
UV_COM_CRIMSON_CLAD     = (0.195, 0.925, 0.485, 0.990)  # Deep weathered crimson-red architectural aluminum cladding

TEX_URI_MAP = {
    "vn_bonnuoc_architectural_trim_albedo.jpg": "../textures/vn_bonnuoc_architectural_trim_albedo.jpg",
    "vn_bonnuoc_qcvn_signs_albedo.jpg":         "../textures/vn_bonnuoc_qcvn_signs_albedo.jpg",
    "vn_km03_signs_props_albedo.jpg":           "../textures/vn_km03_signs_props_albedo.jpg",
    "vn_km04_bridge_river_albedo.jpg":          "../textures/vn_km04_bridge_river_albedo.jpg",
    "vn_km04_bridge_river_normal.png":          "../textures/vn_km04_bridge_river_normal.png",
    "vn_km04_bridge_river_orm.png":             "../textures/vn_km04_bridge_river_orm.png",
    "vn_materials_roof_albedo.jpg":             "../textures/vn_materials_roof_albedo.jpg",
    "vn_materials_roof_normal.png":             "../textures/vn_materials_roof_normal.png",
    "vn_materials_roof_orm.png":                "../textures/vn_materials_roof_orm.png",
    "vn_facades_com_albedo.jpg":                "../textures/vn_facades_com_albedo.jpg",
    "vn_facades_com_normal.png":                "../textures/vn_facades_com_normal.png",
    "vn_facades_com_orm.png":                   "../textures/vn_facades_com_orm.png",
}


# ===========================================================================
# SHARED RIGHT-HANDED BMESH & REV 6.2 CALIBRATION HELPERS
# ===========================================================================
def add_quad_g(bm, p_bl, p_br, p_tr, p_tl, uv_box, mat_idx=0):
    verts = [bm.verts.new(tku.g2b(*p)) for p in (p_bl, p_br, p_tr, p_tl)]
    f = bm.faces.new(verts)
    f.material_index = mat_idx
    uv_layer = bm.loops.layers.uv.verify()
    u0, v0, u1, v1 = uv_box
    for lp, uv in zip(f.loops, ((u0, v0), (u1, v0), (u1, v1), (u0, v1))):
        lp[uv_layer].uv = uv
    return f


def add_tri_g(bm, p0, p1, p2, uv_box, mat_idx=0):
    verts = [bm.verts.new(tku.g2b(*p)) for p in (p0, p1, p2)]
    f = bm.faces.new(verts)
    f.material_index = mat_idx
    uv_layer = bm.loops.layers.uv.verify()
    u0, v0, u1, v1 = uv_box
    um, vm = 0.5 * (u0 + u1), 0.5 * (v0 + v1)
    for lp in f.loops:
        lp[uv_layer].uv = (um, vm)
    return f


def add_box_g(
    bm,
    center_g,
    size_g,
    uv_front,
    mat_idx=0,
    uv_back=None,
    uv_side=None,
    uv_top=None,
    uv_bottom=None,
    skip_front=False,
    skip_back=False,
    skip_left=False,
    skip_right=False,
    skip_top=False,
    skip_bottom=False,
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


def add_extruded_poly_y_g(
    bm,
    poly_xz,
    y0,
    y1,
    uv_side,
    uv_top,
    mat_idx=0,
    mat_top_idx=None,
    cap_bottom=False,
    cap_top=True,
    uv_tile_u=1.0,
):
    """Extrude a CCW polygon in Blender XY (= Godot (x, -z) CCW) from y0 to y1 with outward normals."""
    n = len(poly_xz)
    if mat_top_idx is None:
        mat_top_idx = mat_idx
    for i in range(n):
        ax, az = poly_xz[i]
        bx, bz = poly_xz[(i + 1) % n]
        u0, v0, u1, v1 = uv_side
        if uv_tile_u > 1.0:
            f0 = (i / float(n)) * uv_tile_u
            f1 = ((i + 1) / float(n)) * uv_tile_u
            t0 = f0 - math.floor(f0)
            t1 = f1 - math.floor(f0)
            if t1 > 1.0 + 1e-5:
                t0, t1 = 0.0, 1.0
            else:
                t1 = min(1.0, t1)
            seg_uv = (u0 + (u1 - u0) * t0, v0, u0 + (u1 - u0) * t1, v1)
        else:
            seg_uv = uv_side
        add_quad_g(bm, (ax, y0, az), (bx, y0, bz), (bx, y1, bz), (ax, y1, az), seg_uv, mat_idx)

    uv_layer = bm.loops.layers.uv.verify()
    xs = [p[0] for p in poly_xz]
    zs = [p[1] for p in poly_xz]
    min_x, max_x = min(xs), max(xs)
    min_z, max_z = min(zs), max(zs)
    dx = max(1e-5, max_x - min_x)
    dz = max(1e-5, max_z - min_z)
    u0, v0, u1, v1 = uv_top

    if cap_top:
        t_verts = [bm.verts.new(tku.g2b(x, y1, z)) for x, z in poly_xz]
        ft = bm.faces.new(t_verts)
        ft.material_index = mat_top_idx
        for lp, (x, z) in zip(ft.loops, poly_xz):
            lp[uv_layer].uv = (u0 + (u1 - u0) * (x - min_x) / dx, v0 + (v1 - v0) * (z - min_z) / dz)

    if cap_bottom:
        b_verts = [bm.verts.new(tku.g2b(x, y0, z)) for x, z in reversed(poly_xz)]
        fb = bm.faces.new(b_verts)
        fb.material_index = mat_top_idx
        for lp, (x, z) in zip(fb.loops, reversed(poly_xz)):
            lp[uv_layer].uv = (u0 + (u1 - u0) * (x - min_x) / dx, v0 + (v1 - v0) * (z - min_z) / dz)


def add_lathe_y_g(
    bm,
    cx,
    cz,
    profile_yr,
    segs,
    uv_boxes,
    mat_indices=None,
    cap_bot=False,
    cap_top=True,
    smooth=True,
    phase_rad=0.0,
    uv_u_repeats=None,
):
    """Build a vertical surface of revolution around (cx, *, cz) in Godot Y-up with per-band UVs."""
    n_rings = len(profile_yr)
    assert n_rings >= 2
    uv_list = [uv_boxes] * (n_rings - 1) if isinstance(uv_boxes[0], (int, float)) else list(uv_boxes)
    if mat_indices is None:
        mat_list = [0] * (n_rings - 1)
    elif isinstance(mat_indices, int):
        mat_list = [mat_indices] * (n_rings - 1)
    else:
        mat_list = list(mat_indices)
    if uv_u_repeats is None:
        rep_list = [1.0] * (n_rings - 1)
    elif isinstance(uv_u_repeats, (int, float)):
        rep_list = [float(uv_u_repeats)] * (n_rings - 1)
    else:
        rep_list = [float(v) for v in uv_u_repeats]

    rings = []
    for y, r in profile_yr:
        ring = []
        for s in range(segs):
            ang = phase_rad + (2.0 * math.pi * s / segs)
            gx = cx + r * math.cos(ang)
            gz = cz - r * math.sin(ang)
            ring.append(bm.verts.new(tku.g2b(gx, y, gz)))
        rings.append(ring)

    uv_layer = bm.loops.layers.uv.verify()
    for i in range(n_rings - 1):
        r0, r1 = rings[i], rings[i + 1]
        u0, v0, u1, v1 = uv_list[i]
        mi = mat_list[i]
        rep = max(1.0, rep_list[i])
        for s in range(segs):
            sn = (s + 1) % segs
            f0 = (s / float(segs)) * rep
            f1 = ((s + 1) / float(segs)) * rep
            t0 = f0 - math.floor(f0)
            t1 = f1 - math.floor(f0)
            if t1 > 1.0 + 1e-5:
                t0, t1 = 0.0, 1.0
            else:
                t1 = min(1.0, t1)
            tu0 = u0 + (u1 - u0) * t0
            tu1 = u0 + (u1 - u0) * t1
            f = bm.faces.new((r0[s], r0[sn], r1[sn], r1[s]))
            f.material_index = mi
            f.smooth = smooth
            for lp, uv in zip(f.loops, ((tu0, v0), (tu1, v0), (tu1, v1), (tu0, v1))):
                lp[uv_layer].uv = uv

    if cap_bot:
        u0, v0, u1, v1 = uv_list[0]
        um, vm = 0.5 * (u0 + u1), 0.5 * (v0 + v1)
        fb = bm.faces.new(list(reversed(rings[0])))
        fb.material_index = mat_list[0]
        fb.smooth = False
        for lp in fb.loops:
            lp[uv_layer].uv = (um, vm)
    if cap_top:
        u0, v0, u1, v1 = uv_list[-1]
        um, vm = 0.5 * (u0 + u1), 0.5 * (v0 + v1)
        ft = bm.faces.new(rings[-1])
        ft.material_index = mat_list[-1]
        ft.smooth = False
        for lp in ft.loops:
            lp[uv_layer].uv = (um, vm)


def _rh_frame(tan: Vector):
    up_h = Vector((0.0, 0.0, 1.0)) if abs(tan.z) < 0.92 else Vector((1.0, 0.0, 0.0))
    ex = up_h.cross(tan).normalized()
    ey = tan.cross(ex).normalized()
    return ex, ey


def add_strut_g(bm, p0_g, p1_g, radius, segs, uv_box, mat_idx=0, cap_ends=False):
    """Add a guaranteed-outward-normal 3- or 4-sided steel strut between two Godot points."""
    a = tku.g2b(*p0_g)
    b = tku.g2b(*p1_g)
    vec = b - a
    if vec.length < 1e-5:
        return
    tan = vec.normalized()
    ex, ey = _rh_frame(tan)
    r0, r1 = [], []
    for s in range(segs):
        ang = (2.0 * math.pi * s / segs) + (math.pi * 0.25 if segs == 4 else 0.0)
        off = (ex * math.cos(ang) + ey * math.sin(ang)) * radius
        r0.append(bm.verts.new(a + off))
        r1.append(bm.verts.new(b + off))

    u0, v0, u1, v1 = uv_box
    uv_layer = bm.loops.layers.uv.verify()
    for s in range(segs):
        sn = (s + 1) % segs
        f = bm.faces.new((r0[s], r0[sn], r1[sn], r1[s]))
        f.material_index = mat_idx
        for lp, uv in zip(f.loops, ((u0, v0), (u1, v0), (u1, v1), (u0, v1))):
            lp[uv_layer].uv = uv
    if cap_ends:
        um, vm = 0.5 * (u0 + u1), 0.5 * (v0 + v1)
        for ring, rev in ((r0, True), (r1, False)):
            f = bm.faces.new(list(reversed(ring)) if rev else ring)
            f.material_index = mat_idx
            for lp in f.loops:
                lp[uv_layer].uv = (um, vm)


def add_disc_z(bm, cx, cy, z_pos, radius, segs, facing_pos_z, mat_idx, uv_box):
    """Flat regular N-gon circular disc facing +Z (facing_pos_z=True) or -Z (False)."""
    verts = []
    for s in range(segs):
        ang = 2.0 * math.pi * s / segs
        if not facing_pos_z:
            ang = -ang
        px = cx + radius * math.cos(ang)
        py = cy + radius * math.sin(ang)
        verts.append(bm.verts.new(tku.g2b(px, py, z_pos)))
    f = bm.faces.new(verts)
    f.material_index = mat_idx
    u0, v0, u1, v1 = uv_box
    um, vm = 0.5 * (u0 + u1), 0.5 * (v0 + v1)
    uv_layer = bm.loops.layers.uv.verify()
    for lp in f.loops:
        lp[uv_layer].uv = (um, vm)
    return f


def add_glyph_rect_z(bm, cx, cy, z_pos, x0, y0, x1, y1, facing_pos_z, mat_idx, uv_box):
    """Sharp flat geometric stroke quad on +Z or -Z sign face (un-mirrored from viewer side)."""
    if facing_pos_z:
        p0 = (cx + x0, cy + y0, z_pos)
        p1 = (cx + x1, cy + y0, z_pos)
        p2 = (cx + x1, cy + y1, z_pos)
        p3 = (cx + x0, cy + y1, z_pos)
    else:
        p0 = (cx - x0, cy + y0, z_pos)
        p1 = (cx - x1, cy + y0, z_pos)
        p2 = (cx - x1, cy + y1, z_pos)
        p3 = (cx - x0, cy + y1, z_pos)
    return add_quad_g(bm, p0, p1, p2, p3, uv_box, mat_idx)


def add_glyph_quad_z(bm, cx, cy, z_pos, pts_2d, facing_pos_z, mat_idx, uv_box):
    """Sharp slanted 4-point stroke quad on +Z or -Z sign face."""
    if facing_pos_z:
        pts = [(cx + x, cy + y, z_pos) for x, y in pts_2d]
    else:
        pts = [(cx - x, cy + y, z_pos) for x, y in pts_2d]
    return add_quad_g(bm, pts[0], pts[1], pts[2], pts[3], uv_box, mat_idx)


def add_qcvn_475m_face(bm, cx, cy, z_base, facing_pos_z, mat_idx, radius=0.92):
    """Build crisp QCVN 41:2019 P.117 circular red-border '4.75m' height-limit sign face."""
    dz = 1.0 if facing_pos_z else -1.0
    sc = radius / 0.92
    # 1. Outer QCVN crimson red circular disc (16-gon)
    add_disc_z(bm, cx, cy, z_base + dz * 0.010, radius, 16, facing_pos_z, mat_idx, UV_KM03_PURE_RED)
    # 2. Inner calibrated off-white circular disc (16-gon, bold crimson border!)
    add_disc_z(bm, cx, cy, z_base + dz * 0.020, radius * 0.77, 16, facing_pos_z, mat_idx, UV_KM03_PURE_WHT)

    # 3. Top & Bottom QCVN P.117 Black Height-Limit Pointer Triangles
    zt = z_base + dz * 0.030
    if facing_pos_z:
        add_tri_g(bm, (cx - 0.14 * sc, cy + 0.56 * sc, zt), (cx, cy + 0.36 * sc, zt),
                  (cx + 0.14 * sc, cy + 0.56 * sc, zt), UV_KM03_PURE_BLK, mat_idx)
        add_tri_g(bm, (cx - 0.14 * sc, cy - 0.56 * sc, zt), (cx + 0.14 * sc, cy - 0.56 * sc, zt),
                  (cx, cy - 0.36 * sc, zt), UV_KM03_PURE_BLK, mat_idx)
    else:
        add_tri_g(bm, (cx + 0.14 * sc, cy + 0.56 * sc, zt), (cx, cy + 0.36 * sc, zt),
                  (cx - 0.14 * sc, cy + 0.56 * sc, zt), UV_KM03_PURE_BLK, mat_idx)
        add_tri_g(bm, (cx + 0.14 * sc, cy - 0.56 * sc, zt), (cx - 0.14 * sc, cy - 0.56 * sc, zt),
                  (cx, cy - 0.36 * sc, zt), UV_KM03_PURE_BLK, mat_idx)

    # 4. Crisp Geometric '4.75m' Numerals & Unit (strictly inside r <= 0.62 < 0.71 inner white disc!)
    # '4' (x in [-0.58..-0.35])
    add_glyph_rect_z(bm, cx, cy, zt, -0.58 * sc, -0.02 * sc, -0.52 * sc,  0.21 * sc, facing_pos_z, mat_idx, UV_KM03_PURE_BLK)
    add_glyph_rect_z(bm, cx, cy, zt, -0.58 * sc, -0.07 * sc, -0.35 * sc, -0.01 * sc, facing_pos_z, mat_idx, UV_KM03_PURE_BLK)
    add_glyph_rect_z(bm, cx, cy, zt, -0.43 * sc, -0.21 * sc, -0.37 * sc,  0.21 * sc, facing_pos_z, mat_idx, UV_KM03_PURE_BLK)
    # '.' (decimal dot, x in [-0.32..-0.26])
    add_glyph_rect_z(bm, cx, cy, zt, -0.32 * sc, -0.21 * sc, -0.26 * sc, -0.14 * sc, facing_pos_z, mat_idx, UV_KM03_PURE_BLK)
    # '7' (x in [-0.22..-0.01])
    add_glyph_rect_z(bm, cx, cy, zt, -0.22 * sc,  0.15 * sc, -0.01 * sc,  0.21 * sc, facing_pos_z, mat_idx, UV_KM03_PURE_BLK)
    add_glyph_quad_z(
        bm, cx, cy, zt,
        [(-0.18 * sc, -0.21 * sc), (-0.11 * sc, -0.21 * sc), (-0.01 * sc, 0.15 * sc), (-0.08 * sc, 0.15 * sc)],
        facing_pos_z, mat_idx, UV_KM03_PURE_BLK,
    )
    # '5' (x in [+0.04..+0.25])
    add_glyph_rect_z(bm, cx, cy, zt,  0.04 * sc,  0.15 * sc,  0.25 * sc,  0.21 * sc, facing_pos_z, mat_idx, UV_KM03_PURE_BLK)
    add_glyph_rect_z(bm, cx, cy, zt,  0.04 * sc, -0.01 * sc,  0.10 * sc,  0.16 * sc, facing_pos_z, mat_idx, UV_KM03_PURE_BLK)
    add_glyph_rect_z(bm, cx, cy, zt,  0.04 * sc, -0.03 * sc,  0.25 * sc,  0.03 * sc, facing_pos_z, mat_idx, UV_KM03_PURE_BLK)
    add_glyph_rect_z(bm, cx, cy, zt,  0.19 * sc, -0.21 * sc,  0.25 * sc,  0.01 * sc, facing_pos_z, mat_idx, UV_KM03_PURE_BLK)
    add_glyph_rect_z(bm, cx, cy, zt,  0.04 * sc, -0.21 * sc,  0.25 * sc, -0.15 * sc, facing_pos_z, mat_idx, UV_KM03_PURE_BLK)
    # 'm' (x in [+0.30..+0.58])
    add_glyph_rect_z(bm, cx, cy, zt,  0.30 * sc,  0.02 * sc,  0.58 * sc,  0.07 * sc, facing_pos_z, mat_idx, UV_KM03_PURE_BLK)
    add_glyph_rect_z(bm, cx, cy, zt,  0.30 * sc, -0.21 * sc,  0.35 * sc,  0.04 * sc, facing_pos_z, mat_idx, UV_KM03_PURE_BLK)
    add_glyph_rect_z(bm, cx, cy, zt,  0.415 * sc, -0.21 * sc, 0.465 * sc, 0.04 * sc, facing_pos_z, mat_idx, UV_KM03_PURE_BLK)
    add_glyph_rect_z(bm, cx, cy, zt,  0.53 * sc, -0.21 * sc,  0.58 * sc,  0.04 * sc, facing_pos_z, mat_idx, UV_KM03_PURE_BLK)


def bm_to_object(name: str, bm, mats: list, smooth: bool = None, vcol=(1.0, 1.0, 1.0, 1.0)):
    ngons = [f for f in bm.faces if len(f.verts) > 4]
    if ngons:
        bmesh.ops.triangulate(bm, faces=ngons)
    bm.loops.layers.uv.verify()

    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    if smooth is not None:
        mesh.polygons.foreach_set("use_smooth", [smooth] * len(mesh.polygons))
    mesh.update()
    for m in mats:
        mesh.materials.append(m)

    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    tku.set_vertex_color(obj, rgba=vcol, layer_name="Color")
    return obj


def patch_glb_base_color_factors(glb_path: str, factor_map: dict) -> None:
    """Write calibrated ADR-0008 Rev 6.2 linear baseColorFactor values into an exported binary GLB."""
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
        if mname in factor_map:
            pbr = mat.setdefault("pbrMetallicRoughness", {})
            pbr["baseColorFactor"] = [round(float(c), 4) for c in factor_map[mname]]
            patched += 1
    assert patched == len(factor_map), (
        f"Expected to patch {len(factor_map)} materials in {glb_path}, patched {patched}"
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


def _lawn_dome_y(r: float) -> float:
    """Smooth convex lawn elevation profile for Vong Xoay Tam Hiep island (R=17.5m)."""
    t = max(0.0, min(1.0, (17.10 - r) / (17.10 - 4.30)))
    return 0.21 + 0.67 * (1.0 - (1.0 - t) ** 1.65)


# ===========================================================================
# 1. hero_tamhiep_roundabout_island.glb (<= 3,200 tris, R=17.5m, D=35.0m)
#    Street-View Ref: fb_th_ring_e_v0.png, fb_th_ring_w_v0.png (Vong Xoay Tam Hiep)
# ===========================================================================
def build_01_hero_tamhiep_roundabout_island() -> dict:
    tku.clear_blender_scene()

    m_curb = tku.make_external_pbr_mat(
        "mat_tamhiep_curb_plinth",
        albedo_path="vn_bonnuoc_architectural_trim_albedo.jpg",
        roughness=0.86,
        metallic=0.0,
        double_sided=False,
    )
    m_lawn = tku.make_external_pbr_mat(
        "mat_tamhiep_lawn_olive",
        albedo_path="vn_materials_roof_albedo.jpg",
        normal_path="vn_materials_roof_normal.png",
        roughness=0.95,
        metallic=0.0,
        double_sided=False,
        normal_strength=0.72,
    )
    m_hedge = tku.make_external_pbr_mat(
        "mat_tamhiep_hedge_olive",
        albedo_path="vn_materials_roof_albedo.jpg",
        normal_path="vn_materials_roof_normal.png",
        roughness=0.94,
        metallic=0.0,
        double_sided=False,
        normal_strength=0.95,
    )
    m_stone = tku.make_external_pbr_mat(
        "mat_tamhiep_radial_stone",
        albedo_path="vn_km04_bridge_river_albedo.jpg",
        normal_path="vn_km04_bridge_river_normal.png",
        orm_path="vn_km04_bridge_river_orm.png",
        roughness=0.84,
        metallic=0.0,
        double_sided=False,
        normal_strength=0.85,
    )
    mats = [m_curb, m_lawn, m_hedge, m_stone]

    bm_smooth = bmesh.new()
    bm_flat = bmesh.new()

    # --- A. Outer Beveled Red-and-Off-White Ring Curb (R=17.50m, Y=0.00..0.24m, 32 segs) ---
    # + Smoothly Domed Olive-Green Grass Lawn rising from Y=0.21m at R=17.10m to Y=0.88m at R=4.30m!
    island_profile = [
        (0.00, 17.50),             # Flush street-level outer base (Y=0.000m!)
        (0.20, 17.50),             # Outer painted curb vertical face
        (0.24, 17.42),             # Beveled outer curb top lip
        (0.24, 17.10),             # Flat top curb deck
        (_lawn_dome_y(17.10), 17.08),
        (_lawn_dome_y(14.20), 14.20),
        (_lawn_dome_y(11.00), 11.00),
        (_lawn_dome_y(7.60),  7.60),
        (_lawn_dome_y(4.30),  4.30),
    ]
    island_uvs = [
        UV_TRIM_CURB_RW,    # 0->1: red-white vertical painted curbstone
        UV_TRIM_CURB_RW,    # 1->2: red-white beveled chamfer
        UV_TRIM_PLINTH,     # 2->3: weathered grey concrete curb top
        UV_TRIM_PLINTH,     # 3->4: inner curb step down to lawn
        UV_ROOF_PLASTER,    # 4->5: outer olive lawn slope
        UV_ROOF_PLASTER,    # 5->6: mid-outer olive lawn slope
        UV_ROOF_PLASTER,    # 6->7: mid-inner olive lawn slope
        UV_ROOF_PLASTER,    # 7->8: inner olive lawn crown
    ]
    island_mats = [0, 0, 0, 0, 1, 1, 1, 1]
    island_reps = [16, 16, 16, 16, 6, 5, 4, 3]
    add_lathe_y_g(
        bm_smooth, 0.0, 0.0, island_profile, segs=32,
        uv_boxes=island_uvs, mat_indices=island_mats,
        cap_bot=False, cap_top=True, smooth=True, uv_u_repeats=island_reps,
    )

    # --- B. Geometric Square-Trimmed Low Boxwood Hedge Ring (16 sculpted curved blocks, fb_th_ring_e_v0.png!) ---
    # Four quadrants (between the 4 cardinal stone walkways), 4 clipped rectangular boxwood cushions per quadrant!
    r_hin, r_hout = 14.95, 16.28
    y_h_base_out = _lawn_dome_y(r_hout) - 0.05
    y_h_base_in = _lawn_dome_y(r_hin) - 0.05
    h_hedge = 0.54
    for q_idx in range(4):
        q_start = q_idx * (math.pi * 0.5) + math.radians(10.5)
        q_end = (q_idx + 1) * (math.pi * 0.5) - math.radians(10.5)
        span_q = q_end - q_start
        n_blocks = 4
        gap_ang = math.radians(2.2)
        blk_ang = (span_q - gap_ang * (n_blocks - 1)) / float(n_blocks)
        for bi in range(n_blocks):
            a0 = q_start + bi * (blk_ang + gap_ang)
            a1 = a0 + blk_ang
            # Build clean tapered beveled trapezoidal boxwood cushion seated into lawn dome
            # Bottom corners (seated slightly into lawn) + slightly inset clipped top corners
            c0, s0 = math.cos(a0), math.sin(a0)
            c1, s1 = math.cos(a1), math.sin(a1)
            # In Godot XZ, angle a -> (r*cos(a), -r*sin(a)) so a0 -> a1 goes CCW in Blender XY!
            b_o0 = (r_hout * c0, y_h_base_out, -r_hout * s0)
            b_o1 = (r_hout * c1, y_h_base_out, -r_hout * s1)
            b_i1 = (r_hin * c1,  y_h_base_in,  -r_hin * s1)
            b_i0 = (r_hin * c0,  y_h_base_in,  -r_hin * s0)

            a0t = a0 + math.radians(0.45)
            a1t = a1 - math.radians(0.45)
            c0t, s0t = math.cos(a0t), math.sin(a0t)
            c1t, s1t = math.cos(a1t), math.sin(a1t)
            r_to, r_ti = r_hout - 0.09, r_hin + 0.09
            t_o0 = (r_to * c0t, y_h_base_out + h_hedge, -r_to * s0t)
            t_o1 = (r_to * c1t, y_h_base_out + h_hedge, -r_to * s1t)
            t_i1 = (r_ti * c1t, y_h_base_in + h_hedge,  -r_ti * s1t)
            t_i0 = (r_ti * c0t, y_h_base_in + h_hedge,  -r_ti * s0t)

            # Outer face, inner face, two end cheeks, top clipped hedge crown (mat 2 = hedge olive)
            add_quad_g(bm_flat, b_o0, b_o1, t_o1, t_o0, UV_ROOF_PLASTER, 2)
            add_quad_g(bm_flat, b_i1, b_i0, t_i0, t_i1, UV_ROOF_PLASTER, 2)
            add_quad_g(bm_flat, b_o1, b_i1, t_i1, t_o1, UV_ROOF_PLASTER, 2)
            add_quad_g(bm_flat, b_i0, b_o0, t_o0, t_i0, UV_ROOF_PLASTER, 2)
            add_quad_g(bm_flat, t_o0, t_o1, t_i1, t_i0, UV_ROOF_PLASTER, 2)

    # --- C. 4 Cardinal Radial Travertine/Granite Stone Walkways (0, 90, 180, 270 deg) ---
    walk_rs = [17.08, 14.20, 11.00, 7.60, 4.45]
    walk_hw = 1.08
    curb_w = 0.16
    for w_idx in range(4):
        ang = w_idx * (math.pi * 0.5)
        rad = Vector((math.cos(ang), 0.0, -math.sin(ang)))
        # Right-hand tangent so (tang x +Y) points radially inward -> check: for ang=0, rad=(1,0,0), tang=(0,0,1)
        tang = Vector((math.sin(ang), 0.0, math.cos(ang)))
        for ri in range(len(walk_rs) - 1):
            r0, r1 = walk_rs[ri], walk_rs[ri + 1]
            y0 = _lawn_dome_y(r0) + 0.06
            y1 = _lawn_dome_y(r1) + 0.06
            p00 = rad * r0 + tang * walk_hw
            p01 = rad * r0 - tang * walk_hw
            p11 = rad * r1 - tang * walk_hw
            p10 = rad * r1 + tang * walk_hw
            # Top fan-pattern granite paving deck (mat 3 = radial stone)
            add_quad_g(
                bm_flat,
                (p00.x, y0, p00.z), (p01.x, y0, p01.z),
                (p11.x, y1, p11.z), (p10.x, y1, p10.z),
                UV_KM04_RADIAL_STONE, 3,
            )
            # Side granite curb edging strips along both flanks of walkway
            for sgn in (-1.0, 1.0):
                e_in = sgn * walk_hw
                e_out = sgn * (walk_hw + curb_w)
                q0a = rad * r0 + tang * e_in
                q0b = rad * r0 + tang * e_out
                q1b = rad * r1 + tang * e_out
                q1a = rad * r1 + tang * e_in
                yb0, yb1 = y0 - 0.12, y1 - 0.12
                if sgn > 0:
                    add_quad_g(bm_flat, (q0b.x, y0 + 0.03, q0b.z), (q0a.x, y0 + 0.03, q0a.z),
                               (q1a.x, y1 + 0.03, q1a.z), (q1b.x, y1 + 0.03, q1b.z), UV_TRIM_PLINTH, 0)
                    add_quad_g(bm_flat, (q0b.x, yb0, q0b.z), (q1b.x, yb1, q1b.z),
                               (q1b.x, y1 + 0.03, q1b.z), (q0b.x, y0 + 0.03, q0b.z), UV_TRIM_PLINTH, 0)
                else:
                    add_quad_g(bm_flat, (q0a.x, y0 + 0.03, q0a.z), (q0b.x, y0 + 0.03, q0b.z),
                               (q1b.x, y1 + 0.03, q1b.z), (q1a.x, y1 + 0.03, q1a.z), UV_TRIM_PLINTH, 0)
                    add_quad_g(bm_flat, (q1b.x, yb1, q1b.z), (q0b.x, yb0, q0b.z),
                               (q0b.x, y0 + 0.03, q0b.z), (q1b.x, y1 + 0.03, q1b.z), UV_TRIM_PLINTH, 0)

    # --- D. 4 Diagonal Tiered Stone Planter Flowerbeds (R=10.5m) + 4 Inner Sculpted Hedge Planters (R=6.9m) ---
    # Clean beveled masonry planters ready for Stage D shrub_vn_toe3_conical_topiary & bougainvillea MultiMesh!
    for di in range(4):
        ang = di * (math.pi * 0.5) + math.pi * 0.25
        # Outer diagonal octagonal stone planter (R_pos=10.6m, R_planter=2.45m)
        px = 10.60 * math.cos(ang)
        pz = -10.60 * math.sin(ang)
        py_base = _lawn_dome_y(10.60) - 0.14
        oct_outer = [
            (px + 2.45 * math.cos(2 * math.pi * s / 8 + math.pi / 8),
             pz - 2.45 * math.sin(2 * math.pi * s / 8 + math.pi / 8)) for s in range(8)
        ]
        oct_coping = [
            (px + 2.55 * math.cos(2 * math.pi * s / 8 + math.pi / 8),
             pz - 2.55 * math.sin(2 * math.pi * s / 8 + math.pi / 8)) for s in range(8)
        ]
        oct_mound = [
            (px + 1.98 * math.cos(2 * math.pi * s / 8 + math.pi / 8),
             pz - 1.98 * math.sin(2 * math.pi * s / 8 + math.pi / 8)) for s in range(8)
        ]
        add_extruded_poly_y_g(bm_flat, oct_outer, py_base, py_base + 0.44, UV_KM04_CONCRETE_WALL, UV_TRIM_PLINTH, mat_idx=3, cap_top=False)
        add_extruded_poly_y_g(bm_flat, oct_coping, py_base + 0.44, py_base + 0.54, UV_TRIM_WHITE_CONC, UV_TRIM_PLINTH, mat_idx=0, cap_top=True)
        # Clipped decorative boxwood tier mound inside stone planter
        add_extruded_poly_y_g(bm_flat, oct_mound, py_base + 0.54, py_base + 0.88, UV_ROOF_PLASTER, UV_ROOF_PLASTER, mat_idx=2, cap_top=True)

        # Inner diagonal compact octagonal sculpted boxwood accent planter (R_pos=6.85m, R_planter=1.35m)
        ix = 6.85 * math.cos(ang)
        iz = -6.85 * math.sin(ang)
        iy_base = _lawn_dome_y(6.85) - 0.10
        oct_in_curb = [
            (ix + 1.38 * math.cos(2 * math.pi * s / 8 + math.pi / 8),
             iz - 1.38 * math.sin(2 * math.pi * s / 8 + math.pi / 8)) for s in range(8)
        ]
        oct_in_hedge = [
            (ix + 1.12 * math.cos(2 * math.pi * s / 8 + math.pi / 8),
             iz - 1.12 * math.sin(2 * math.pi * s / 8 + math.pi / 8)) for s in range(8)
        ]
        add_extruded_poly_y_g(bm_flat, oct_in_curb, iy_base, iy_base + 0.34, UV_TRIM_WHITE_CONC, UV_TRIM_PLINTH, mat_idx=0, cap_top=True)
        add_extruded_poly_y_g(bm_flat, oct_in_hedge, iy_base + 0.34, iy_base + 0.72, UV_ROOF_PLASTER, UV_ROOF_PLASTER, mat_idx=2, cap_top=True)

    # --- E. Central Octagonal Travertine Plaza & Tiered Stone Light Plinth (for central high-mast floodlight!) ---
    oct_plaza = [(4.65 * math.cos(2 * math.pi * s / 8 + math.pi / 8),
                  -4.65 * math.sin(2 * math.pi * s / 8 + math.pi / 8)) for s in range(8)]
    oct_ring_wall = [(3.05 * math.cos(2 * math.pi * s / 8 + math.pi / 8),
                      -3.05 * math.sin(2 * math.pi * s / 8 + math.pi / 8)) for s in range(8)]
    oct_ring_hedge = [(2.68 * math.cos(2 * math.pi * s / 8 + math.pi / 8),
                       -2.68 * math.sin(2 * math.pi * s / 8 + math.pi / 8)) for s in range(8)]
    oct_ped_bot = [(1.45 * math.cos(2 * math.pi * s / 8 + math.pi / 8),
                    -1.45 * math.sin(2 * math.pi * s / 8 + math.pi / 8)) for s in range(8)]
    oct_ped_top = [(1.18 * math.cos(2 * math.pi * s / 8 + math.pi / 8),
                    -1.18 * math.sin(2 * math.pi * s / 8 + math.pi / 8)) for s in range(8)]

    add_extruded_poly_y_g(bm_flat, oct_plaza, 0.78, 1.04, UV_TRIM_WHITE_CONC, UV_KM04_RADIAL_STONE, mat_idx=0, mat_top_idx=3, cap_top=True)
    add_extruded_poly_y_g(bm_flat, oct_ring_wall, 1.04, 1.38, UV_KM04_CONCRETE_WALL, UV_TRIM_PLINTH, mat_idx=3, mat_top_idx=0, cap_top=True)
    add_extruded_poly_y_g(bm_flat, oct_ring_hedge, 1.38, 1.62, UV_ROOF_PLASTER, UV_ROOF_PLASTER, mat_idx=2, cap_top=True)
    add_extruded_poly_y_g(bm_flat, oct_ped_bot, 1.04, 1.72, UV_TRIM_WHITE_CONC, UV_TRIM_PLINTH, mat_idx=0, cap_top=True)
    add_extruded_poly_y_g(bm_flat, oct_ped_top, 1.72, 1.98, UV_TRIM_PLINTH, UV_KM04_DARK_STEEL, mat_idx=0, mat_top_idx=3, cap_top=True)

    obj_smooth = bm_to_object("Hero_TamHiep_Roundabout_Dome", bm_smooth, mats, smooth=True)
    obj_flat = bm_to_object("Hero_TamHiep_Roundabout_Masonry", bm_flat, mats, smooth=False)

    tku.apply_bevel_weighted_normals(
        obj_flat,
        width_m=0.032,
        angle_limit_deg=35.0,
        only_materials={"mat_tamhiep_curb_plinth", "mat_tamhiep_radial_stone", "mat_tamhiep_hedge_olive"},
        min_edge_len_m=0.55,
        max_edge_count=64,
    )
    tku.bake_vertex_ao_and_dirt(
        obj_flat, dirt_height_m=0.80, dirt_min=0.62, ao_samples=16, ao_dist_m=1.80, ao_strength=0.40,
        bvh_objs=[obj_flat, obj_smooth],
    )
    tku.bake_vertex_ao_and_dirt(
        obj_smooth, dirt_height_m=0.75, dirt_min=0.62, ao_samples=16, ao_dist_m=1.80, ao_strength=0.38,
        bvh_objs=[obj_flat, obj_smooth],
    )

    out_path = os.path.join(HEROES_DIR, "hero_tamhiep_roundabout_island.glb")
    res = tku.export_toe3_glb([obj_smooth, obj_flat], out_path, tex_uri_map=TEX_URI_MAP)
    patch_glb_base_color_factors(
        out_path,
        {
            "mat_tamhiep_curb_plinth":  [0.77, 0.76, 0.73, 1.0],
            "mat_tamhiep_lawn_olive":   [0.31, 0.41, 0.21, 1.0],
            "mat_tamhiep_hedge_olive":  [0.21, 0.31, 0.14, 1.0],
            "mat_tamhiep_radial_stone": [0.78, 0.77, 0.73, 1.0],
        },
    )
    res["bytes"] = os.path.getsize(out_path)
    return res


# ===========================================================================
# 2. hero_tamhiep_portal_gantry.glb (<= 2,600 tris, W=20.0m, clear_H>=5.40m)
#    Ham Chui Tam Hiep QCVN 41:2019 Portal Clearance Gantry (DRIVE-THROUGH OPEN)
# ===========================================================================
def build_02_hero_tamhiep_portal_gantry() -> dict:
    tku.clear_blender_scene()

    m_green = tku.make_external_pbr_mat(
        "mat_tamhiep_qcvn_green",
        albedo_path="vn_bonnuoc_qcvn_signs_albedo.jpg",
        roughness=0.50,
        metallic=0.08,
        double_sided=False,
    )
    m_galv = tku.make_external_pbr_mat(
        "mat_tamhiep_galv_truss",
        albedo_path="vn_bonnuoc_qcvn_signs_albedo.jpg",
        roughness=0.48,
        metallic=0.42,
        double_sided=False,
    )
    m_chev = tku.make_external_pbr_mat(
        "mat_tamhiep_chevron_p117",
        albedo_path="vn_km03_signs_props_albedo.jpg",
        roughness=0.50,
        metallic=0.05,
        double_sided=False,
    )
    m_conc = tku.make_external_pbr_mat(
        "mat_tamhiep_concrete_base",
        albedo_path="vn_bonnuoc_architectural_trim_albedo.jpg",
        roughness=0.86,
        metallic=0.0,
        double_sided=False,
    )
    mats = [m_green, m_galv, m_chev, m_conc]
    bm = bmesh.new()

    # STRICT DRIVE-THROUGH CLEARANCE ENVELOPE:
    #   Total Width: 20.00m (X in [-10.00..+10.00m])
    #   Twin Columns strictly outside |X| >= 9.18m (centered X = +-9.60m -> Clear W = 18.36m!)
    #   Overhead Clear Height: EVERY vertex with |X| <= 9.10m has Y >= 5.44m (>= 5.40m required!)

    # --- A. Twin Stepped Concrete Footings w/ Red-White Hazard Base Collar (Y=0.00..0.78m) ---
    for side in (-1.0, 1.0):
        lx_c = side * 9.60
        # Flush Y=0.000m concrete hazard pedestal (|X| in [9.20..10.00], W=0.80m)
        add_box_g(bm, (lx_c, 0.23, 0.0), (0.80, 0.46, 1.56), UV_TRIM_CURB_RW, 3, uv_top=UV_TRIM_PLINTH, skip_bottom=True)
        add_box_g(bm, (lx_c, 0.62, 0.0), (0.72, 0.32, 1.40), UV_TRIM_PLINTH, 3, skip_bottom=True)

        # --- B. Twin 4-Chord Galvanized Lattice Steel Truss Columns (|X| in [9.28..9.92], Y=0.78..6.72m) ---
        lx0 = side * 9.28
        lx1 = side * 9.92
        lz0, lz1 = -0.46, 0.46
        for x_ch in (lx0, lx1):
            for z_ch in (lz0, lz1):
                add_strut_g(bm, (x_ch, 0.76, z_ch), (x_ch, 6.68, z_ch), 0.060, 4, UV_SIGN_GALV_STEEL, 1, cap_ends=True)

        leg_ys = [0.80, 2.25, 3.70, 5.15, 6.60]
        for yi, y in enumerate(leg_ys):
            add_strut_g(bm, (lx0, y, lz0), (lx1, y, lz0), 0.038, 3, UV_SIGN_GALV_STEEL, 1)
            add_strut_g(bm, (lx0, y, lz1), (lx1, y, lz1), 0.038, 3, UV_SIGN_GALV_STEEL, 1)
            add_strut_g(bm, (lx0, y, lz0), (lx0, y, lz1), 0.038, 3, UV_SIGN_GALV_STEEL, 1)
            add_strut_g(bm, (lx1, y, lz0), (lx1, y, lz1), 0.038, 3, UV_SIGN_GALV_STEEL, 1)
            if yi < len(leg_ys) - 1:
                yn = leg_ys[yi + 1]
                if yi % 2 == 0:
                    add_strut_g(bm, (lx0, y, lz1), (lx1, yn, lz1), 0.034, 3, UV_SIGN_GALV_STEEL, 1)
                    add_strut_g(bm, (lx1, y, lz0), (lx0, yn, lz0), 0.034, 3, UV_SIGN_GALV_STEEL, 1)
                    add_strut_g(bm, (lx0, y, lz0), (lx0, yn, lz1), 0.034, 3, UV_SIGN_GALV_STEEL, 1)
                    add_strut_g(bm, (lx1, y, lz1), (lx1, yn, lz0), 0.034, 3, UV_SIGN_GALV_STEEL, 1)
                else:
                    add_strut_g(bm, (lx1, y, lz1), (lx0, yn, lz1), 0.034, 3, UV_SIGN_GALV_STEEL, 1)
                    add_strut_g(bm, (lx0, y, lz0), (lx1, yn, lz0), 0.034, 3, UV_SIGN_GALV_STEEL, 1)
                    add_strut_g(bm, (lx0, y, lz1), (lx0, yn, lz0), 0.034, 3, UV_SIGN_GALV_STEEL, 1)
                    add_strut_g(bm, (lx1, y, lz0), (lx1, yn, lz1), 0.034, 3, UV_SIGN_GALV_STEEL, 1)
        # Welded steel column cap plate
        add_box_g(bm, (lx_c, 6.72, 0.0), (0.78, 0.12, 1.12), UV_SIGN_GALV_STEEL, 1)

    # --- C. Full-Span Overhead 3D Galvanized Box-Truss Beam (X:-9.92..+9.92, Y=5.62..6.58m, Z=-0.46..+0.46) ---
    ty0, ty1 = 5.62, 6.58
    tz0, tz1 = -0.46, 0.46
    for yc in (ty0, ty1):
        for zc in (tz0, tz1):
            add_strut_g(bm, (-9.92, yc, zc), (9.92, yc, zc), 0.060, 4, UV_SIGN_GALV_STEEL, 1)

    n_bays = 8
    truss_xs = [-9.28 + i * (18.56 / float(n_bays)) for i in range(n_bays + 1)]
    for bi, tx in enumerate(truss_xs):
        if 0 < bi < len(truss_xs) - 1:
            add_strut_g(bm, (tx, ty0, tz1), (tx, ty1, tz1), 0.036, 3, UV_SIGN_GALV_STEEL, 1)
            add_strut_g(bm, (tx, ty0, tz0), (tx, ty1, tz0), 0.036, 3, UV_SIGN_GALV_STEEL, 1)
            add_strut_g(bm, (tx, ty0, tz0), (tx, ty0, tz1), 0.034, 3, UV_SIGN_GALV_STEEL, 1)
            add_strut_g(bm, (tx, ty1, tz0), (tx, ty1, tz1), 0.034, 3, UV_SIGN_GALV_STEEL, 1)
        if bi < len(truss_xs) - 1:
            txn = truss_xs[bi + 1]
            if bi % 2 == 0:
                add_strut_g(bm, (tx, ty0, tz1), (txn, ty1, tz1), 0.032, 3, UV_SIGN_GALV_STEEL, 1)
                add_strut_g(bm, (tx, ty1, tz0), (txn, ty0, tz0), 0.032, 3, UV_SIGN_GALV_STEEL, 1)
            else:
                add_strut_g(bm, (tx, ty1, tz1), (txn, ty0, tz1), 0.032, 3, UV_SIGN_GALV_STEEL, 1)
                add_strut_g(bm, (tx, ty0, tz0), (txn, ty1, tz0), 0.032, 3, UV_SIGN_GALV_STEEL, 1)

    # --- D. Continuous Lower-Flange Yellow-Black Clearance Chevron Warning Bar (Y=5.44..5.72m >= 5.40m!) ---
    # 6 crisp tiled bays spanning X in [-9.12..+9.12] on front (+Z=+0.54m) & back (-Z=-0.52m)
    chev_y0, chev_y1 = 5.44, 5.72
    chev_z0, chev_z1 = 0.44, 0.56
    add_box_g(bm, (0.0, 0.5 * (chev_y0 + chev_y1), 0.5 * (chev_z0 + chev_z1)),
              (18.24, chev_y1 - chev_y0, chev_z1 - chev_z0), UV_SIGN_GALV_STEEL, 1, skip_front=True, skip_back=True)
    n_chev = 6
    cw = 18.24 / float(n_chev)
    for ci in range(n_chev):
        cx0 = -9.12 + ci * cw
        cx1 = cx0 + cw
        # Front (+Z) crisp yellow-black diagonal clearance chevrons
        add_quad_g(bm, (cx0, chev_y0, chev_z1), (cx1, chev_y0, chev_z1),
                   (cx1, chev_y1, chev_z1), (cx0, chev_y1, chev_z1), UV_KM03_CHEVRON_YB, 2)
        # Back (-Z) matching yellow-black warning chevrons for departing/reverse sightline
        add_quad_g(bm, (cx1, chev_y0, chev_z0), (cx0, chev_y0, chev_z0),
                   (cx0, chev_y1, chev_z0), (cx1, chev_y1, chev_z0), UV_KM03_CHEVRON_YB, 2)

    # --- E. Twin Highway-Green QCVN Direction Sign Boards ("QL.1A | TAM HIEP | TRANG BOM - DA LAT") ---
    # Strictly bottom Y = 5.82m (>= 5.40m!), top Y = 8.32m (W=4.80m x H=2.50m, aspect=1.92 matching 1.61 crop!)
    sign_y0, sign_y1 = 5.82, 8.32
    sign_yc, sign_h = 0.5 * (sign_y0 + sign_y1), sign_y1 - sign_y0
    sign_w = 4.80
    sz_back, sz_front = 0.52, 0.68

    for sx_c in (-4.85, 4.85):
        # Galvanized steel perimeter sign frame housing
        add_box_g(bm, (sx_c, sign_yc, 0.5 * (sz_back + sz_front)),
                  (sign_w + 0.14, sign_h + 0.14, sz_front - sz_back),
                  UV_SIGN_GALV_STEEL, 1, skip_front=True, skip_back=True)
        # Crisp QCVN Highway-Green Sign Face (+Z, un-mirrored!)
        add_quad_g(bm, (sx_c - sign_w * 0.5, sign_y0, sz_front),
                   (sx_c + sign_w * 0.5, sign_y0, sz_front),
                   (sx_c + sign_w * 0.5, sign_y1, sz_front),
                   (sx_c - sign_w * 0.5, sign_y1, sz_front), UV_SIGN_TAMHIEP_GREEN, 0)
        # Riveted Galvanized Backplate (-Z)
        add_quad_g(bm, (sx_c + sign_w * 0.5 + 0.07, sign_y0 - 0.07, sz_back),
                   (sx_c - sign_w * 0.5 - 0.07, sign_y0 - 0.07, sz_back),
                   (sx_c - sign_w * 0.5 - 0.07, sign_y1 + 0.07, sz_back),
                   (sx_c + sign_w * 0.5 + 0.07, sign_y1 + 0.07, sz_back), UV_SIGN_GALV_STEEL, 0)
        # Twin vertical steel sign-support masts clamping upper half cleanly to box-truss girder
        for mx in (sx_c - 1.55, sx_c + 1.55):
            add_box_g(bm, (mx, 7.12, 0.44), (0.12, 2.75, 0.14), UV_SIGN_GALV_STEEL, 1)

    # --- F. Center Double-Sided Circular QCVN P.117 "4.75m" Height-Limit Plate (X=0.0, Y=7.05m, R=0.92m) ---
    # Bottom Y = 6.13m (>= 5.40m clear headroom!), top Y = 7.97m
    # Galvanized steel cylindrical mounting backing drum & bracket arms
    add_box_g(bm, (0.0, 6.72, 0.48), (0.20, 1.95, 0.16), UV_SIGN_GALV_STEEL, 1)
    add_box_g(bm, (0.0, 7.05, 0.62), (1.35, 1.35, 0.10), UV_SIGN_GALV_STEEL, 1, skip_front=True, skip_back=True)
    add_qcvn_475m_face(bm, 0.0, 7.05, 0.68, True, mat_idx=2, radius=0.92)
    add_qcvn_475m_face(bm, 0.0, 7.05, 0.54, False, mat_idx=2, radius=0.92)

    # --- G. 4 Overhead Sign Floodlight Bracket Hoods & Central Tunnel Approach Sensor Mast (Y=8.32..9.15m) ---
    for fx in (-6.40, -3.30, 3.30, 6.40):
        add_strut_g(bm, (fx, 8.38, 0.48), (fx, 8.58, 1.38), 0.035, 4, UV_SIGN_GALV_STEEL, 1)
        add_box_g(bm, (fx, 8.54, 1.42), (0.42, 0.12, 0.24), UV_TRIM_NAVY_SINGLE_ROW, 3)
    add_strut_g(bm, (0.0, 6.58, 0.0), (0.0, 9.05, 0.0), 0.055, 6, UV_SIGN_GALV_STEEL, 1, cap_ends=True)
    add_box_g(bm, (0.0, 8.98, 0.24), (0.34, 0.24, 0.48), UV_TRIM_WHITE_CONC, 3)

    obj = bm_to_object("Hero_TamHiep_PortalGantry", bm, mats, smooth=False)
    tku.apply_bevel_weighted_normals(
        obj,
        width_m=0.024,
        angle_limit_deg=35.0,
        only_materials={"mat_tamhiep_concrete_base"},
        min_edge_len_m=0.35,
        max_edge_count=24,
    )
    tku.bake_vertex_ao_and_dirt(
        obj,
        dirt_height_m=1.05,
        dirt_min=0.58,
        ao_samples=16,
        ao_dist_m=1.80,
        ao_strength=0.40,
        preserve_white_materials={"mat_tamhiep_qcvn_green", "mat_tamhiep_chevron_p117"},
    )

    out_path = os.path.join(HEROES_DIR, "hero_tamhiep_portal_gantry.glb")
    res = tku.export_toe3_glb([obj], out_path, tex_uri_map=TEX_URI_MAP)
    patch_glb_base_color_factors(
        out_path,
        {
            "mat_tamhiep_qcvn_green":    [0.76, 0.76, 0.74, 1.0],
            "mat_tamhiep_galv_truss":    [0.76, 0.77, 0.78, 1.0],
            "mat_tamhiep_chevron_p117":  [0.68, 0.67, 0.65, 1.0],
            "mat_tamhiep_concrete_base": [0.76, 0.75, 0.72, 1.0],
        },
    )
    res["bytes"] = os.path.getsize(out_path)
    return res


# ===========================================================================
# 3. hero_tamhiep_welcome_arch.glb (<= 2,600 tris, W=22.0m, clear_H>=6.40m)
#    Street-View Ref: fb_th_ring_e_v0.png, fb_pvt_1_v0.png (Duong Pham Van Thuan Gateway Arch)
#    STRICTLY ZERO POLITICAL SYMBOLS, ZERO SLOGANS, ZERO STARS, ZERO FLAGS!
# ===========================================================================
def build_03_hero_tamhiep_welcome_arch() -> dict:
    tku.clear_blender_scene()

    m_white = tku.make_external_pbr_mat(
        "mat_arch_white_concrete",
        albedo_path="vn_bonnuoc_architectural_trim_albedo.jpg",
        roughness=0.84,
        metallic=0.0,
        double_sided=False,
    )
    m_ochre = tku.make_external_pbr_mat(
        "mat_arch_ochre_frieze",
        albedo_path="vn_km04_bridge_river_albedo.jpg",
        normal_path="vn_km04_bridge_river_normal.png",
        orm_path="vn_km04_bridge_river_orm.png",
        roughness=0.84,
        metallic=0.0,
        double_sided=False,
        normal_strength=0.85,
    )
    m_trim = tku.make_external_pbr_mat(
        "mat_arch_fluted_trim",
        albedo_path="vn_bonnuoc_architectural_trim_albedo.jpg",
        roughness=0.52,
        metallic=0.30,
        double_sided=False,
    )
    mats = [m_white, m_ochre, m_trim]
    bm = bmesh.new()

    # STRICT DRIVE-THROUGH CLEARANCE ENVELOPE:
    #   Span Width: 22.00m (X in [-11.00..+11.00m])
    #   Twin Sculpted Curved Concrete Piers strictly outside |X| >= 9.42m (centered X = +-10.22m -> Clear W = 18.84m!)
    #   Arched Top Ribbon underside strictly Y >= 6.65m (>= 6.40m required!) across ALL |X| <= 9.35m!

    # --- A. Twin Sculpted Curved Concrete Piers at X = +-10.22m (|X| in [9.42..11.00m], Y=0.00..10.60m) ---
    for side in (-1.0, 1.0):
        # 1. Stepped beveled granite/concrete plinth base (flush Y=0.000m!)
        px_c = side * 10.21
        add_box_g(bm, (px_c, 0.24, 0.0), (1.58, 0.48, 2.54), UV_KM04_CONCRETE_WALL, 1, uv_top=UV_KM04_RADIAL_STONE, skip_bottom=True)
        add_box_g(bm, (px_c, 0.64, 0.0), (1.44, 0.32, 2.30), UV_TRIM_PLINTH, 0, skip_bottom=True)

        # 2. Sculpted Sweeping Curved Pier Shaft (5 stacked tapered/curved architectural segments from Y=0.80..10.60m!)
        # Inner edge stays strictly at |X| >= 9.48m below Y=6.65m; upper finial flares gracefully into pointed lotus-blade spire!
        # Format: (y, x_inner_abs, x_outer_abs, half_z)
        pier_levels = [
            (0.80,  9.52, 10.90, 1.06),
            (3.20,  9.56, 10.82, 0.96),
            (5.80,  9.52, 10.76, 0.88),
            (7.40,  9.44, 10.86, 0.84),
            (9.10,  9.64, 10.94, 0.74),
            (10.60, 10.18, 10.68, 0.44),
        ]
        for li in range(len(pier_levels) - 1):
            y0, xi0, xo0, hz0 = pier_levels[li]
            y1, xi1, xo1, hz1 = pier_levels[li + 1]
            # Sort X so x_lo < x_hi cleanly for both left (-1) and right (+1) piers
            a0, b0 = sorted((side * xi0, side * xo0))
            a1, b1 = sorted((side * xi1, side * xo1))
            # Front (+Z), Back (-Z), Right (+X), Left (-X)
            add_quad_g(bm, (a0, y0, hz0), (b0, y0, hz0), (b1, y1, hz1), (a1, y1, hz1), UV_TRIM_WHITE_CONC, 0)
            add_quad_g(bm, (b0, y0, -hz0), (a0, y0, -hz0), (a1, y1, -hz1), (b1, y1, -hz1), UV_TRIM_WHITE_CONC, 0)
            add_quad_g(bm, (b0, y0, hz0), (b0, y0, -hz0), (b1, y1, -hz1), (b1, y1, hz1), UV_TRIM_WHITE_CONC, 0)
            add_quad_g(bm, (a0, y0, -hz0), (a0, y0, hz0), (a1, y1, hz1), (a1, y1, -hz1), UV_TRIM_WHITE_CONC, 0)
            if li == len(pier_levels) - 2:
                add_quad_g(bm, (a1, y1, hz1), (b1, y1, hz1), (b1, y1, -hz1), (a1, y1, -hz1), UV_TRIM_PLINTH, 0)

        # 3. Recessed Warm Ochre-Amber Vertical Accent Inlay Panels & Twin Proud Off-White Accent Ribs (+Z and -Z)
        for z_sgn in (-1.0, 1.0):
            # Warm ochre vertical decorative architectural channel inset between twin vertical ribs
            z_inlay = z_sgn * 0.99
            add_box_g(bm, (side * 10.18, 4.95, z_inlay), (0.64, 7.60, 0.14), UV_KM04_OCHRE_STUCCO, 1)
            # Twin proud sculpted off-white flanking pilaster ribs
            for rx_off in (-0.44, 0.44):
                add_box_g(bm, (side * 10.18 + rx_off, 4.95, z_sgn * 1.04), (0.20, 7.90, 0.18), UV_TRIM_WHITE_CONC, 0)
        # Outer flank warm ochre decorative accent panel & horizontal silver molding bands
        add_box_g(bm, (side * 10.88, 4.95, 0.0), (0.14, 7.50, 0.86), UV_KM04_OCHRE_STUCCO, 1)
        for cy_ring in (2.30, 5.10, 7.60, 9.15):
            add_box_g(bm, (side * 10.20, cy_ring, 0.0), (1.46, 0.18, 1.98), UV_TRIM_FLUTED_SILVER, 2)

    # --- B. Iconic Graceful Curved Off-White Arched Top Ribbon + Warm Ochre Decorative Frieze ---
    # 12 smooth arch segments spanning X in [-9.60..+9.60m]
    # Underside soffit rises smoothly from Y=6.68m at |X|=9.40m up to Y=7.78m at X=0.0 (STRICTLY >= 6.65m > 6.40m!)
    n_seg = 12
    arch_xs = [-9.60 + i * (19.20 / float(n_seg)) for i in range(n_seg + 1)]

    def arch_y_bot(xv: float) -> float:
        t = abs(xv) / 9.60
        return 7.78 - 1.12 * (t ** 1.85)

    def arch_y_top(xv: float) -> float:
        t = abs(xv) / 9.60
        return 9.68 - 1.08 * (t ** 1.75)

    # 1. Central Recessed Warm Ochre-Amber Decorative Frieze Core (Z in [-0.56..+0.56], strictly 0 political symbols/text!)
    # 2. Projecting Beveled Off-White Lower & Upper Arched Cornice Ribbons (Z in [-0.82..+0.82])
    hz_core = 0.56
    hz_corn = 0.82
    h_lo_corn = 0.36
    h_hi_corn = 0.42

    for i in range(n_seg):
        x0, x1 = arch_xs[i], arch_xs[i + 1]
        yb0, yb1 = arch_y_bot(x0), arch_y_bot(x1)
        yt0, yt1 = arch_y_top(x0), arch_y_top(x1)
        y_ml0, y_ml1 = yb0 + h_lo_corn, yb1 + h_lo_corn
        y_mh0, y_mh1 = yt0 - h_hi_corn, yt1 - h_hi_corn

        # Lower projecting off-white curved ribbon molding
        add_quad_g(bm, (x0, yb0, hz_corn), (x1, yb1, hz_corn), (x1, y_ml1, hz_corn), (x0, y_ml0, hz_corn), UV_TRIM_WHITE_CONC, 0)
        add_quad_g(bm, (x1, yb1, -hz_corn), (x0, yb0, -hz_corn), (x0, y_ml0, -hz_corn), (x1, y_ml1, -hz_corn), UV_TRIM_WHITE_CONC, 0)
        add_quad_g(bm, (x0, yb0, -hz_corn), (x1, yb1, -hz_corn), (x1, yb1, hz_corn), (x0, yb0, hz_corn), UV_TRIM_PLINTH, 0)
        add_quad_g(bm, (x0, y_ml0, hz_corn), (x1, y_ml1, hz_corn), (x1, y_ml1, hz_core), (x0, y_ml0, hz_core), UV_TRIM_WHITE_CONC, 0)
        add_quad_g(bm, (x1, y_ml1, -hz_corn), (x0, y_ml0, -hz_corn), (x0, y_ml0, -hz_core), (x1, y_ml1, -hz_core), UV_TRIM_WHITE_CONC, 0)

        # Recessed Warm Ochre-Amber Decorative Frieze Band (+Z and -Z faces!)
        add_quad_g(bm, (x0, y_ml0, hz_core), (x1, y_ml1, hz_core), (x1, y_mh1, hz_core), (x0, y_mh0, hz_core), UV_KM04_OCHRE_STUCCO, 1)
        add_quad_g(bm, (x1, y_ml1, -hz_core), (x0, y_ml0, -hz_core), (x0, y_mh0, -hz_core), (x1, y_mh1, -hz_core), UV_KM04_OCHRE_STUCCO, 1)

        # Upper projecting off-white arched top cornice ribbon
        add_quad_g(bm, (x0, y_mh0, hz_corn), (x1, y_mh1, hz_corn), (x1, yt1, hz_corn), (x0, yt0, hz_corn), UV_TRIM_WHITE_CONC, 0)
        add_quad_g(bm, (x1, y_mh1, -hz_corn), (x0, y_mh0, -hz_corn), (x0, yt0, -hz_corn), (x1, yt1, -hz_corn), UV_TRIM_WHITE_CONC, 0)
        add_quad_g(bm, (x0, yt0, hz_corn), (x1, yt1, hz_corn), (x1, yt1, -hz_corn), (x0, yt0, -hz_corn), UV_TRIM_PLINTH, 0)
        add_quad_g(bm, (x0, y_mh0, hz_core), (x1, y_mh1, hz_core), (x1, y_mh1, hz_corn), (x0, y_mh0, hz_corn), UV_TRIM_PLINTH, 0)
        add_quad_g(bm, (x1, y_mh1, -hz_core), (x0, y_mh0, -hz_core), (x0, y_mh0, -hz_corn), (x1, y_mh1, -hz_corn), UV_TRIM_PLINTH, 0)

    # Rhythmic Fluted-Silver Vertical Architectural Divider Ribs along the Ochre Frieze (100% geometric, 0 text/logos!)
    for xi in (-7.20, -4.80, -2.40, 2.40, 4.80, 7.20):
        yb = arch_y_bot(xi) + h_lo_corn
        yt = arch_y_top(xi) - h_hi_corn
        ym = 0.5 * (yb + yt)
        add_box_g(bm, (xi, ym, 0.0), (0.18, (yt - yb) + 0.04, 1.36), UV_TRIM_FLUTED_SILVER, 2)

    # --- C. Sculpted Decorative Geometric Center Crest & Twin Side Crest Finials (Strictly Neutral!) ---
    # Stepped architectural keystone pedestal crowning X=0 (Y=9.55..10.55m) — concentric geometric stone relief ONLY!
    add_box_g(bm, (0.0, 9.95, 0.0), (3.40, 0.54, 1.44), UV_TRIM_WHITE_CONC, 0)
    add_box_g(bm, (0.0, 10.35, 0.0), (2.20, 0.34, 1.18), UV_KM04_OCHRE_STUCCO, 1)
    add_box_g(bm, (0.0, 10.58, 0.0), (1.30, 0.18, 0.94), UV_TRIM_FLUTED_SILVER, 2)
    # Recessed geometric ornamental medallions on +Z and -Z arch keystone
    for z_sgn in (-1.0, 1.0):
        add_disc_z(bm, 0.0, 8.75, z_sgn * 0.62, 0.56, 12, z_sgn > 0, 0, UV_TRIM_WHITE_CONC)
        add_disc_z(bm, 0.0, 8.75, z_sgn * 0.68, 0.38, 12, z_sgn > 0, 1, UV_KM04_OCHRE_STUCCO)
        add_disc_z(bm, 0.0, 8.75, z_sgn * 0.72, 0.18, 12, z_sgn > 0, 2, UV_TRIM_FLUTED_SILVER)

    # Graceful Curved Secondary Decorative Lower-Haunch Swept Ribs tucked cleanly at |X| in [7.2..9.6m] (Y >= 6.65m!)
    for side in (-1.0, 1.0):
        add_strut_g(bm, (side * 9.52, 6.68, 0.55), (side * 7.60, 7.12, 0.55), 0.11, 4, UV_TRIM_FLUTED_SILVER, 2)
        add_strut_g(bm, (side * 9.52, 6.68, -0.55), (side * 7.60, 7.12, -0.55), 0.11, 4, UV_TRIM_FLUTED_SILVER, 2)

    obj = bm_to_object("Hero_TamHiep_WelcomeArch", bm, mats, smooth=False)
    tku.apply_bevel_weighted_normals(
        obj,
        width_m=0.030,
        angle_limit_deg=35.0,
        only_materials={"mat_arch_white_concrete", "mat_arch_ochre_frieze"},
        min_edge_len_m=0.45,
        max_edge_count=56,
    )
    tku.bake_vertex_ao_and_dirt(
        obj,
        dirt_height_m=0.95,
        dirt_min=0.58,
        ao_samples=16,
        ao_dist_m=2.20,
        ao_strength=0.42,
    )

    out_path = os.path.join(HEROES_DIR, "hero_tamhiep_welcome_arch.glb")
    res = tku.export_toe3_glb([obj], out_path, tex_uri_map=TEX_URI_MAP)
    patch_glb_base_color_factors(
        out_path,
        {
            "mat_arch_white_concrete": [0.77, 0.76, 0.72, 1.0],
            "mat_arch_ochre_frieze":   [0.80, 0.75, 0.66, 1.0],
            "mat_arch_fluted_trim":    [0.75, 0.76, 0.78, 1.0],
        },
    )
    res["bytes"] = os.path.getsize(out_path)
    return res


# ===========================================================================
# 4. hero_ben_xe_dong_nai_terminal.glb (<= 4,500 tris, W=34m D=14m H=15.6m)
#    Street-View Ref: fb_vhp_1_v0.png (Ben Xe Dong Nai 4-Story Terminal Hall)
# ===========================================================================
def build_04_hero_ben_xe_dong_nai_terminal() -> dict:
    tku.clear_blender_scene()

    m_plaster = tku.make_external_pbr_mat(
        "mat_bxdn_plaster_matte",
        albedo_path="vn_bonnuoc_architectural_trim_albedo.jpg",
        roughness=0.86,
        metallic=0.0,
        double_sided=False,
    )
    m_alu = tku.make_external_pbr_mat(
        "mat_bxdn_alu_mullion",
        albedo_path="vn_bonnuoc_architectural_trim_albedo.jpg",
        roughness=0.48,
        metallic=0.34,
        double_sided=False,
    )
    m_roof = tku.make_external_pbr_mat(
        "mat_bxdn_roof_concrete",
        albedo_path="vn_materials_roof_albedo.jpg",
        normal_path="vn_materials_roof_normal.png",
        orm_path="vn_materials_roof_orm.png",
        roughness=0.84,
        metallic=0.0,
        double_sided=False,
    )
    m_glass = tku.make_reflective_glass_mat(
        "mat_bxdn_reflective_glass",
        tint=(0.08, 0.21, 0.25, 1.0),
        roughness=0.09,
        metallic=0.18,
    )
    mats = [m_plaster, m_alu, m_roof, m_glass]
    bm = bmesh.new()

    # Exact Envelope: W = 34.00m (X:-17.0..+17.0), D = 14.00m (Z:-7.0..+7.0), H = 15.65m
    # Main 4-story rectangular terminal hall: X in [-16.65..+16.65] (W=33.30m), Z in [-6.80..+3.60] (D=10.40m)
    # Front cantilevered passenger boarding canopy & colonnade: Z in [+3.60..+6.95] (H_soffit=4.20m!)
    z_back, z_front = -6.80, 3.60
    x_l, x_r = -16.65, 16.65

    # --- A. Stepped Weathered Concrete Terminal Base Plinth (34.0 x 0.42 x 14.0m, flush Y=0.000m!) ---
    add_box_g(bm, (0.0, 0.21, 0.0), (34.00, 0.42, 14.00), UV_TRIM_PLINTH, 0, uv_top=UV_TRIM_PLINTH, skip_bottom=True)

    # --- B. Recessed Inner Structural Core Behind ALL 16cm Recessed Windows (pulled inward 0.22m -> ZERO Z-fighting!) ---
    add_box_g(bm, (0.0, 7.45, -1.60), (32.86, 14.06, 9.96), UV_TRIM_CREAM_STUCCO, 0, skip_bottom=True)

    # --- C. Front Facade (+Z = +3.60m): 4 Stories x 7 Architectural Bays w/ 16cm 3D Recessed Teal-Glass Windows ---
    # 7 Bay Centers: X = -13.2, -8.8, -4.4, 0.0, +4.4, +8.8, +13.2 (spacing 4.40m, bay opening W=3.20m!)
    bay_xs = (-13.20, -8.80, -4.40, 0.00, 4.40, 8.80, 13.20)
    pier_xs = (-15.825, -11.00, -6.60, -2.20, 2.20, 6.60, 11.00, 15.825)
    pier_ws = (1.65, 1.20, 1.20, 1.20, 1.20, 1.20, 1.20, 1.65)

    # Full-height projecting architectural vertical concrete pilaster fins catching raking sunlight (fb_vhp_1_v0.png!)
    for px in pier_xs:
        add_box_g(bm, (px, 7.45, z_front + 0.10), (0.58, 14.06, 0.20), UV_TRIM_WHITE_CONC, 0, skip_back=True, skip_bottom=True)

    # Horizontal floor spandrel bands across front facade (1F dado, 2F/3F/4F spandrels & top frieze)
    # 16cm window-band piers sit strictly between [wy0..wy1] -> ZERO coplanar Z-fighting with spandrels!
    floor_specs = [
        # (y_floor_bot, y_win_bot, y_win_top, y_floor_top, is_ground)
        (0.42,  0.54,  3.42,  4.02, True),   # 1F Passenger concourse & ticket windows
        (4.02,  4.82,  6.92,  7.52, False),  # 2F Office / terminal grid
        (7.52,  8.32, 10.42, 11.02, False),  # 3F Office / terminal grid
        (11.02, 11.82, 13.92, 14.48, False), # 4F Office / terminal grid
    ]
    for f_idx, (fy0, wy0, wy1, fy1, is_gnd) in enumerate(floor_specs):
        # Lower spandrel below window openings & upper header above window openings
        if wy0 > fy0 + 0.02:
            add_box_g(bm, (0.0, 0.5 * (fy0 + wy0), z_front - 0.08), (33.30, wy0 - fy0, 0.16), UV_TRIM_CREAM_STUCCO, 0, skip_back=True)
        add_box_g(bm, (0.0, 0.5 * (wy1 + fy1), z_front - 0.08), (33.30, fy1 - wy1, 0.16), UV_TRIM_WHITE_CONC, 0, skip_back=True)
        # 16cm outer front piers strictly spanning [wy0..wy1] between spandrels (0 coplanar faces!)
        wyc = 0.5 * (wy0 + wy1)
        wh = wy1 - wy0
        for px, pw in zip(pier_xs, pier_ws):
            add_box_g(bm, (px, wyc, z_front - 0.08), (pw, wh, 0.16), UV_TRIM_WHITE_CONC, 0, skip_back=True, skip_top=True, skip_bottom=True)
        # Subtle projecting horizontal cornice string-course between stories (starts at z_front+0.01 -> 0 coplanar!)
        if f_idx >= 1:
            add_box_g(bm, (0.0, fy0 + 0.16, z_front + 0.135), (33.60, 0.28, 0.25), UV_TRIM_WHITE_CONC, 0, skip_back=True)
        for bx in bay_xs:
            # Ground floor outer bays have raised concrete ticket counter sill; center 3 bays full-height doors!
            if is_gnd and abs(bx) > 6.0:
                add_box_g(bm, (bx, 0.86, z_front - 0.08), (3.20, 0.66, 0.16), UV_TRIM_CREAM_STUCCO, 0, skip_back=True)
                tku.build_recessed_window_cutout(
                    bm, center_g=(bx, 2.30, z_front), width_m=3.20, height_m=2.24, depth_m=0.16, facing="+Z",
                    mat_wall_idx=0, mat_frame_idx=1, mat_glass_idx=3,
                    uv_jamb=UV_TRIM_WHITE_CONC, uv_frame=UV_TRIM_FLUTED_SILVER, uv_sill=UV_TRIM_WHITE_CONC,
                    mullions=2, frame_proud_m=0.048, sill_overhang_m=0.06, add_lintel_hood=False, add_outer_frame_bars=False,
                )
            else:
                tku.build_recessed_window_cutout(
                    bm, center_g=(bx, wyc, z_front), width_m=3.20, height_m=wh, depth_m=0.16, facing="+Z",
                    mat_wall_idx=0, mat_frame_idx=1, mat_glass_idx=3,
                    uv_jamb=UV_TRIM_WHITE_CONC, uv_frame=UV_TRIM_FLUTED_SILVER, uv_sill=UV_TRIM_WHITE_CONC,
                    mullions=2, frame_proud_m=0.048, sill_overhang_m=0.06, add_lintel_hood=False, add_outer_frame_bars=False,
                )

    # Subtle Architectural Center Atrium Framing Fins flanking central 3 bays (X = +-6.60m, fb_vhp_1_v0.png!)
    for ax in (-6.60, 6.60):
        add_box_g(bm, (ax, 7.65, z_front + 0.22), (0.86, 14.40, 0.34), UV_TRIM_WHITE_CONC, 0, skip_back=True, skip_bottom=True)
    # Subtle neutral teal-blue architectural spandrel accent ribbon above 1F canopy (0 brands!)
    add_box_g(bm, (0.0, 4.38, z_front + 0.06), (12.40, 0.32, 0.12), UV_TRIM_BLUE_STRIPE, 0, skip_back=True)

    # --- D. Left (-X = -16.65m) & Right (+X = +16.65m) Side Flanks w/ 16cm Recessed Windows (2F..4F) ---
    side_zs = (-4.00, 0.80)
    for sx, facing_s in ((x_l, "-X"), (x_r, "+X")):
        inward_x = sx + (0.08 if sx < 0 else -0.08)
        skip_kw = {"skip_right": True} if sx < 0 else {"skip_left": True}
        # Solid ground floor flank wall (Y=0.42..4.02m)
        add_box_g(bm, (inward_x, 2.22, -1.60), (0.16, 3.60, 10.40), UV_TRIM_CREAM_STUCCO, 0, skip_bottom=True, **skip_kw)
        # Projecting side corner & center pilasters (projecting strictly outside +-16.65m)
        for pz_p in (-6.50, -1.60, 3.30):
            add_box_g(bm, (sx + (-0.09 if sx < 0 else 0.09), 7.45, pz_p), (0.18, 14.06, 0.56), UV_TRIM_WHITE_CONC, 0, skip_bottom=True)

        for fy0, wy0, wy1, fy1, _ in floor_specs[1:]:
            add_box_g(bm, (inward_x, 0.5 * (fy0 + wy0), -1.60), (0.16, wy0 - fy0, 10.40), UV_TRIM_CREAM_STUCCO, 0, **skip_kw)
            add_box_g(bm, (inward_x, 0.5 * (wy1 + fy1), -1.60), (0.16, fy1 - wy1, 10.40), UV_TRIM_WHITE_CONC, 0, **skip_kw)
            wyc = 0.5 * (wy0 + wy1)
            wh = wy1 - wy0
            # Side 16cm window-band piers strictly spanning [wy0..wy1] (ZERO coplanar Z-fighting!)
            for pz0, pz1 in ((-6.80, -5.40), (-2.60, -0.60), (2.20, 3.60)):
                add_box_g(bm, (inward_x, wyc, 0.5 * (pz0 + pz1)), (0.16, wh, pz1 - pz0), UV_TRIM_WHITE_CONC, 0, skip_top=True, skip_bottom=True, **skip_kw)
            for bz in side_zs:
                tku.build_recessed_window_cutout(
                    bm, center_g=(sx, wyc, bz), width_m=2.80, height_m=wh, depth_m=0.16, facing=facing_s,
                    mat_wall_idx=0, mat_frame_idx=1, mat_glass_idx=3,
                    uv_jamb=UV_TRIM_WHITE_CONC, uv_frame=UV_TRIM_FLUTED_SILVER, uv_sill=UV_TRIM_WHITE_CONC,
                    mullions=1, frame_proud_m=0.045, sill_overhang_m=0.06, add_lintel_hood=False, add_outer_frame_bars=False,
                )

    # Rear facade (-Z = -6.80m) clean concrete floor bands & pilasters (keeps total tris lean!)
    for fy0, _, _, _, _ in floor_specs[1:]:
        add_box_g(bm, (0.0, fy0 + 0.16, z_back - 0.08), (33.50, 0.30, 0.20), UV_TRIM_WHITE_CONC, 0, skip_front=True)
    for rx in (-11.0, -4.4, 4.4, 11.0):
        add_box_g(bm, (rx, 7.45, z_back - 0.08), (0.56, 14.06, 0.20), UV_TRIM_WHITE_CONC, 0, skip_front=True, skip_bottom=True)

    # --- E. Cantilevered Front Passenger Boarding Canopy (H_soffit=4.20m, Z=+3.60..+6.95m) + 4 Beveled Columns ---
    # Deep projecting passenger boarding roof slab (W=23.60m, D=3.40m, Y=4.20..4.94m)
    add_box_g(bm, (0.0, 4.57, 5.25), (23.60, 0.74, 3.40), UV_TRIM_WHITE_CONC, 0, uv_top=UV_TRIM_PLINTH, uv_bottom=UV_TRIM_FLUTED_SILVER)
    # Crisp fluted-silver soffit fascia lip & architectural cobalt-teal upper stripe along canopy edge
    add_box_g(bm, (0.0, 4.86, 5.28), (23.80, 0.18, 3.48), UV_TRIM_FLUTED_SILVER, 1, uv_top=UV_TRIM_PLINTH)
    add_box_g(bm, (0.0, 4.56, 6.97), (23.60, 0.16, 0.06), UV_TRIM_BLUE_STRIPE, 0, skip_back=True)

    # 4 Sturdy Beveled Concrete Colonnade Support Columns (wide 7.2m open central boarding bay!)
    for cx in (-10.40, -3.60, 3.60, 10.40):
        # Chamfered lower granite base plinth collar (Y=0.42..1.05m)
        add_box_g(bm, (cx, 0.735, 6.32), (0.68, 0.63, 0.68), UV_TRIM_PLINTH, 0, skip_bottom=True)
        # Beveled concrete column shaft (Y=1.05..4.22m)
        add_box_g(bm, (cx, 2.635, 6.32), (0.52, 3.17, 0.52), UV_TRIM_WHITE_CONC, 0, skip_bottom=True, skip_top=True)
        # Flared column capital collar tying into canopy soffit
        add_box_g(bm, (cx, 4.10, 6.32), (0.66, 0.22, 0.66), UV_TRIM_FLUTED_SILVER, 1)

    # --- F. Beveled Overhanging Rooftop Parapet Cornice + Central Pediment Crown (Y=14.48..15.65m) ---
    # Overhanging perimeter roof cornice slab (top deck uses clean mat 2 concrete roof!)
    add_box_g(bm, (0.0, 14.66, -1.60), (34.00, 0.36, 11.10), UV_TRIM_WHITE_CONC, 0, skip_top=True)
    add_quad_g(bm, (-17.00, 14.84, 3.95), (17.00, 14.84, 3.95), (17.00, 14.84, -7.15), (-17.00, 14.84, -7.15), UV_ROOF_CONCRETE, 2)
    # Perimeter rooftop parapet walls (Y=14.84..15.32m)
    add_box_g(bm, (0.0, 15.08, 3.66), (33.80, 0.48, 0.36), UV_TRIM_WHITE_CONC, 0, uv_top=UV_TRIM_PLINTH, skip_bottom=True)
    add_box_g(bm, (0.0, 15.04, -6.86), (33.80, 0.40, 0.36), UV_TRIM_WHITE_CONC, 0, uv_top=UV_TRIM_PLINTH, skip_bottom=True)
    add_box_g(bm, (-16.72, 15.04, -1.60), (0.36, 0.40, 10.20), UV_TRIM_WHITE_CONC, 0, uv_top=UV_TRIM_PLINTH, skip_bottom=True)
    add_box_g(bm, (16.72, 15.04, -1.60), (0.36, 0.40, 10.20), UV_TRIM_WHITE_CONC, 0, uv_top=UV_TRIM_PLINTH, skip_bottom=True)
    # Raised central civic parapet pediment crowning central atrium (W=14.4m, Y=15.32..15.65m — 0 brand logos!)
    add_box_g(bm, (0.0, 15.48, 3.66), (14.40, 0.34, 0.42), UV_TRIM_WHITE_CONC, 0, uv_top=UV_TRIM_PLINTH, skip_bottom=True)
    add_box_g(bm, (0.0, 15.22, 3.88), (13.80, 0.16, 0.08), UV_TRIM_BLUE_STRIPE, 0, skip_back=True)
    # Compact rear rooftop stairwell bulkhead & twin HVAC units
    add_box_g(bm, (-10.80, 15.18, -4.60), (4.20, 0.90, 2.80), UV_ROOF_CONCRETE, 2, skip_bottom=True)
    for hx in (7.80, 11.40):
        add_box_g(bm, (hx, 15.14, -4.40), (2.20, 0.72, 1.60), UV_ROOF_DARK_STEEL, 2, skip_bottom=True)

    obj = bm_to_object("Hero_BenXe_DongNai_Terminal", bm, mats, smooth=False)
    tku.apply_bevel_weighted_normals(
        obj,
        width_m=0.028,
        angle_limit_deg=35.0,
        only_materials={"mat_bxdn_plaster_matte"},
        min_edge_len_m=0.70,
        max_edge_count=56,
    )
    tku.bake_vertex_ao_and_dirt(
        obj,
        dirt_height_m=0.85,
        dirt_min=0.58,
        ao_samples=16,
        ao_dist_m=2.40,
        ao_strength=0.42,
        preserve_white_materials={"mat_bxdn_reflective_glass"},
    )

    out_path = os.path.join(HEROES_DIR, "hero_ben_xe_dong_nai_terminal.glb")
    res = tku.export_toe3_glb([obj], out_path, tex_uri_map=TEX_URI_MAP)
    patch_glb_base_color_factors(
        out_path,
        {
            "mat_bxdn_plaster_matte": [0.78, 0.77, 0.74, 1.0],
            "mat_bxdn_alu_mullion":   [0.74, 0.76, 0.78, 1.0],
            "mat_bxdn_roof_concrete": [0.74, 0.74, 0.72, 1.0],
        },
    )
    res["bytes"] = os.path.getsize(out_path)
    return res


# ===========================================================================
# 5. hero_tram_xang_suoi_linh.glb (<= 3,400 tris, W=22m D=14m, clear_H>=5.10m)
#    Street-View Ref: s09_v0.png (Tram Xang Dau Suoi Linh — LIVE FuelPadTrigger, 0 brands!)
# ===========================================================================
def add_neutral_fuel_dispenser(bm, cx, y_base, cz, mat_white=0, mat_crimson=1, mat_metal=2, mat_dark=3):
    """Build a crisp 3D neutral Vietnamese fuel dispenser unit (ZERO brand logos!)."""
    # Lower weathered off-white pump pedestal cabinet (Y=y_base..y_base+0.92m)
    add_box_g(bm, (cx, y_base + 0.46, cz), (0.96, 0.92, 0.56), UV_TRIM_WHITE_CONC, mat_white, skip_bottom=True)
    # Crimson-red mid waist trim band
    add_box_g(bm, (cx, y_base + 0.96, cz), (1.00, 0.12, 0.58), UV_COM_CRIMSON_CLAD, mat_crimson)
    # Recessed dark-navy dual-sided digital meter display housing (Y=y_base+1.02..y_base+1.66m)
    add_box_g(bm, (cx, y_base + 1.34, cz), (0.86, 0.64, 0.44), UV_TRIM_NAVY_SINGLE_ROW, mat_metal)
    # Side fluted-silver steel upright frame legs wrapping meter head
    for sx in (-0.47, 0.47):
        add_box_g(bm, (cx + sx, y_base + 1.42, cz), (0.09, 0.80, 0.52), UV_TRIM_FLUTED_SILVER, mat_metal)
    # Crimson-red neutral top dispenser crown canopy cap (Y=y_base+1.66..y_base+2.02m)
    add_box_g(bm, (cx, y_base + 1.84, cz), (1.06, 0.36, 0.62), UV_COM_CRIMSON_CLAD, mat_crimson)
    # Dual curved black fuel hoses looping neatly on both flanks
    for sx in (-0.54, 0.54):
        add_strut_g(bm, (cx + sx, y_base + 1.66, cz + 0.08), (cx + sx * 1.12, y_base + 1.05, cz + 0.12), 0.028, 4, UV_ROOF_DARK_STEEL, mat_dark)
        add_strut_g(bm, (cx + sx * 1.12, y_base + 1.05, cz + 0.12), (cx + sx * 0.96, y_base + 1.38, cz + 0.16), 0.028, 4, UV_ROOF_DARK_STEEL, mat_dark)


def build_05_hero_tram_xang_suoi_linh() -> dict:
    tku.clear_blender_scene()

    m_white = tku.make_external_pbr_mat(
        "mat_suoilinh_canopy_white",
        albedo_path="vn_bonnuoc_architectural_trim_albedo.jpg",
        roughness=0.78,
        metallic=0.0,
        double_sided=False,
    )
    m_crimson = tku.make_external_pbr_mat(
        "mat_suoilinh_crimson_red",
        albedo_path="vn_facades_com_albedo.jpg",
        normal_path="vn_facades_com_normal.png",
        orm_path="vn_facades_com_orm.png",
        roughness=0.78,
        metallic=0.0,
        double_sided=False,
        normal_strength=0.65,
    )
    m_metal = tku.make_external_pbr_mat(
        "mat_suoilinh_metal_trim",
        albedo_path="vn_bonnuoc_architectural_trim_albedo.jpg",
        roughness=0.50,
        metallic=0.35,
        double_sided=False,
    )
    m_conc = tku.make_external_pbr_mat(
        "mat_suoilinh_concrete_roof",
        albedo_path="vn_materials_roof_albedo.jpg",
        normal_path="vn_materials_roof_normal.png",
        orm_path="vn_materials_roof_orm.png",
        roughness=0.86,
        metallic=0.0,
        double_sided=False,
    )
    m_glass = tku.make_reflective_glass_mat(
        "mat_suoilinh_reflective_glass",
        tint=(0.11, 0.19, 0.26, 1.0),
        roughness=0.09,
        metallic=0.18,
    )
    mats = [m_white, m_crimson, m_metal, m_conc, m_glass]
    bm = bmesh.new()

    # STRICT DRIVE-THROUGH CLEARANCE ENVELOPE:
    #   Footprint: W = 22.00m (X:-11.00..+11.00), D = 14.00m (Z:-7.00..+7.00)
    #   Front Coach Fueling Lane: Z in [+1.00..+6.90m] (5.90m wide!), ALL X in [-11..+11] -> ZERO geometry below Y=5.30m!
    #   Inner Fueling Lane:       Z in [-3.75..-0.50m] (3.25m wide!), ALL X in [-11..+11] -> ZERO geometry below Y=5.30m!
    #   Overhead Cantilevered Fuel Canopy Soffit strictly at Y = 5.30m (>= 5.10m required!)

    # --- A. Cantilevered Weathered Off-White & Crimson-Red Fuel Canopy (Y=5.30..6.45m, W=19.6m, D=8.8m) ---
    # Centered at Z = +1.10m -> spans Z in [-3.30..+5.50m] (cantilevering gracefully over the wide front coach lane!)
    can_w, can_d, can_zc = 19.60, 8.80, 1.10
    # Lower weathered off-white beveled canopy box (Y=5.30..5.90m, roughness=0.78)
    add_box_g(
        bm, (0.0, 5.60, can_zc), (can_w, 0.60, can_d), UV_TRIM_WHITE_CONC, 0,
        uv_top=UV_TRIM_PLINTH, uv_bottom=UV_TRIM_FLUTED_SILVER,
    )
    # Crisp fluted-silver horizontal trim reveal divider band around entire perimeter (Y=5.88..5.96m)
    add_box_g(bm, (0.0, 5.92, can_zc), (can_w + 0.14, 0.08, can_d + 0.14), UV_TRIM_FLUTED_SILVER, 2, skip_top=True)
    # Upper beveled crimson-red cantilevered canopy fascia crown (Y=5.96..6.48m, ZERO brands!)
    # Top roof deck is dedicated mat 3 weathered concrete/zinc (NO facade texture bleed!)
    add_box_g(
        bm, (0.0, 6.22, can_zc), (can_w + 0.24, 0.52, can_d + 0.24), UV_COM_CRIMSON_CLAD, 1,
        skip_top=True,
    )
    # Tiled weathered concrete/zinc canopy top roof deck (mat 3 = mat_suoilinh_concrete_roof)
    cw_h = (can_w + 0.24) * 0.5
    cd_h = (can_d + 0.24) * 0.5
    for rx0, rx1 in ((-cw_h, 0.0), (0.0, cw_h)):
        add_quad_g(
            bm,
            (rx0, 6.48, can_zc + cd_h), (rx1, 6.48, can_zc + cd_h),
            (rx1, 6.48, can_zc - cd_h), (rx0, 6.48, can_zc - cd_h),
            UV_ROOF_CONCRETE, 3,
        )
    # Recessed ceiling bay ribs & matte soffit luminaire coffers flush at Y=5.30m (strictly >= 5.10m!)
    for lx in (-6.20, 0.0, 6.20):
        for lz in (-1.40, 2.80):
            add_box_g(bm, (lx, 5.32, lz), (2.20, 0.04, 0.56), UV_TRIM_WHITE_CONC, 0, skip_top=True)

    # --- B. Two Concrete Pump Islands along Z = +0.20m + Twin Steel Canopy Support Columns at X = +-5.20m ---
    # Left island X in [-6.35..-0.95], Right island X in [+0.95..+6.35], Z in [-0.36..+0.76] (D=1.12m)
    for is_cx in (-3.65, 3.65):
        # Beveled concrete pump island slab (flush Y=0.000m!)
        add_box_g(bm, (is_cx, 0.12, 0.20), (5.40, 0.24, 1.12), UV_ROOF_CONCRETE, 3, skip_bottom=True)
        # Red-white hazard end-curb caps & twin tubular steel crash bollards protecting island ends
        for ex in (is_cx - 2.66, is_cx + 2.66):
            add_box_g(bm, (ex, 0.13, 0.20), (0.28, 0.26, 1.16), UV_TRIM_CURB_RW, 0, uv_top=UV_TRIM_PLINTH, skip_bottom=True)
            for bz in (-0.28, 0.68):
                add_strut_g(bm, (ex, 0.24, bz), (ex, 0.96, bz), 0.052, 6, UV_COM_CRIMSON_CLAD, 1, cap_ends=True)

    # Twin heavy beveled steel/cladded canopy columns at EXACT X = +-5.20m, Z = +0.20m (Y=0.24..5.32m)
    for col_x in (-5.20, 5.20):
        # Crimson-red lower protective bumper collar (Y=0.24..1.26m)
        add_box_g(bm, (col_x, 0.75, 0.20), (0.64, 1.02, 0.64), UV_COM_CRIMSON_CLAD, 1, skip_bottom=True)
        # Main weathered off-white steel-cladded column shaft (Y=1.26..5.08m)
        add_box_g(bm, (col_x, 3.17, 0.20), (0.52, 3.82, 0.52), UV_TRIM_WHITE_CONC, 0, skip_bottom=True, skip_top=True)
        # Fluted-silver flared cantilever capital bracket tucked strictly inside Z<=+0.92m & Y>=5.08m!
        add_box_g(bm, (col_x, 5.20, 0.20), (0.72, 0.24, 1.44), UV_TRIM_FLUTED_SILVER, 2)
        # Diagonal cantilever steel knee-braces supporting overhangs (strictly Z in [-0.46..+0.88m] -> lane Z>=1.00m 100% open!)
        add_strut_g(bm, (col_x, 4.52, 0.42), (col_x, 5.28, 0.88), 0.062, 4, UV_TRIM_FLUTED_SILVER, 2)
        add_strut_g(bm, (col_x, 4.52, -0.02), (col_x, 5.28, -0.46), 0.062, 4, UV_TRIM_FLUTED_SILVER, 2)

    # 4 Neutral Fuel Dispenser Units mounted on the twin islands (2 per island, ZERO brand logos!)
    for dx in (-3.65, -1.95, 1.95, 3.65):
        add_neutral_fuel_dispenser(bm, dx, 0.24, 0.20, mat_white=0, mat_crimson=1, mat_metal=2, mat_dark=3)

    # --- C. Rear Single-Story Office / Mini-Mart Block at Z = -5.50m (Z in [-7.00..-4.00], X in [-7.80..+7.80]) ---
    # Concrete office sidewalk curb apron (Z in [-7.00..-3.80] -> strictly < -3.75m!)
    add_box_g(bm, (0.0, 0.11, -5.40), (16.40, 0.22, 3.20), UV_ROOF_CONCRETE, 3, skip_bottom=True)
    # Recessed inner office structural core pulled inward 0.20m (ZERO Z-fighting behind 15cm recessed glass!)
    add_box_g(bm, (0.0, 1.94, -5.58), (15.20, 3.44, 2.64), UV_TRIM_CREAM_STUCCO, 0, skip_bottom=True)

    # Front (+Z = -4.00m) 15cm Weathered Off-White Masonry Surround framing 3 Wide Recessed Storefront Bays!
    oz_front = -4.00
    add_box_g(bm, (0.0, 0.42, oz_front - 0.075), (15.60, 0.40, 0.15), UV_TRIM_PLINTH, 0, skip_back=True, skip_bottom=True)
    add_box_g(bm, (0.0, 3.38, oz_front - 0.075), (15.60, 0.56, 0.15), UV_TRIM_WHITE_CONC, 0, skip_back=True)
    for px0, px1 in ((-7.80, -6.40), (-2.80, -1.80), (1.80, 2.80), (6.40, 7.80)):
        add_box_g(bm, (0.5 * (px0 + px1), 1.86, oz_front - 0.075), (px1 - px0, 2.48, 0.15), UV_TRIM_WHITE_CONC, 0, skip_back=True)

    # 3 True 15cm Deep 3D Recessed Storefront Bays w/ Sky-Reflective Glass (roughness=0.09!) facing fueling lanes!
    for gx in (-4.60, 0.00, 4.60):
        tku.build_recessed_window_cutout(
            bm, center_g=(gx, 1.86, oz_front), width_m=3.60, height_m=2.48, depth_m=0.15, facing="+Z",
            mat_wall_idx=0, mat_frame_idx=2, mat_glass_idx=4,
            uv_jamb=UV_TRIM_WHITE_CONC, uv_frame=UV_TRIM_FLUTED_SILVER, uv_sill=UV_TRIM_PLINTH,
            mullions=2, frame_proud_m=0.048, sill_overhang_m=0.09, add_lintel_hood=False, add_outer_frame_bars=True,
        )

    # Side Flanks (-X = -7.80m and +X = +7.80m) w/ 15cm Recessed Observation Windows!
    for sx, f_dir in ((-7.80, "-X"), (7.80, "+X")):
        ix = sx + (0.075 if sx < 0 else -0.075)
        sk = {"skip_right": True} if sx < 0 else {"skip_left": True}
        add_box_g(bm, (ix, 0.72, -5.50), (0.15, 1.00, 3.00), UV_TRIM_CREAM_STUCCO, 0, skip_bottom=True, **sk)
        add_box_g(bm, (ix, 3.22, -5.50), (0.15, 0.88, 3.00), UV_TRIM_WHITE_CONC, 0, **sk)
        for pz0, pz1 in ((-7.00, -6.30), (-4.70, -4.00)):
            add_box_g(bm, (ix, 2.00, 0.5 * (pz0 + pz1)), (0.15, 1.56, pz1 - pz0), UV_TRIM_WHITE_CONC, 0, **sk)
        tku.build_recessed_window_cutout(
            bm, center_g=(sx, 2.00, -5.50), width_m=1.60, height_m=1.56, depth_m=0.15, facing=f_dir,
            mat_wall_idx=0, mat_frame_idx=2, mat_glass_idx=4,
            uv_jamb=UV_TRIM_WHITE_CONC, uv_frame=UV_TRIM_FLUTED_SILVER, uv_sill=UV_TRIM_PLINTH,
            mullions=1, frame_proud_m=0.045, sill_overhang_m=0.09, add_lintel_hood=True, add_outer_frame_bars=False,
        )

    # Beveled Office Overhanging Roof Slab + Crimson-Red Fascia Cornice + Rooftop AC Condenser (Y=3.66..4.22m)
    add_box_g(bm, (0.0, 3.84, -5.35), (16.40, 0.36, 3.60), UV_TRIM_WHITE_CONC, 0, skip_top=True)
    add_box_g(bm, (0.0, 4.06, -5.35), (16.54, 0.24, 3.74), UV_COM_CRIMSON_CLAD, 1, skip_top=True)
    add_quad_g(bm, (-8.27, 4.18, -3.48), (8.27, 4.18, -3.48), (8.27, 4.18, -7.22), (-8.27, 4.18, -7.22), UV_ROOF_CONCRETE, 3)
    add_box_g(bm, (-5.20, 4.52, -5.80), (1.35, 0.68, 0.92), UV_ROOF_DARK_STEEL, 3, skip_bottom=True)

    # --- D. Corner Red-White Neutral Fuel Station Totem Pylon (X=+9.85m, Z=-5.20m, H=6.85m, ZERO brands!) ---
    # Positioned cleanly beside the rear-right office corner so front coach lane Z in [+1.0..+7.0] is 100% open!
    tx, tz = 9.85, -5.20
    # Beveled concrete footing plinth (flush Y=0.000m!)
    add_box_g(bm, (tx, 0.24, tz), (1.76, 0.48, 0.96), UV_TRIM_PLINTH, 0, skip_bottom=True)
    # Tall weathered off-white vertical totem monolith body (Y=0.48..5.55m)
    add_box_g(bm, (tx, 3.015, tz), (1.42, 5.07, 0.54), UV_TRIM_WHITE_CONC, 0, skip_bottom=True)
    # Bold crimson-red architectural top crown cap & left vertical accent fin (Y=5.55..6.85m)
    add_box_g(bm, (tx, 6.20, tz), (1.50, 1.30, 0.60), UV_COM_CRIMSON_CLAD, 1)
    add_box_g(bm, (tx - 0.78, 3.66, tz), (0.18, 6.38, 0.62), UV_COM_CRIMSON_CLAD, 1, skip_bottom=True)
    # 3 Neutral Dark-Navy Recessed Fuel-Grade Price Display Slots on +Z and -Z faces (ZERO brands/text!)
    for py_slot in (4.55, 3.55, 2.55):
        add_box_g(bm, (tx + 0.04, py_slot, tz), (1.12, 0.62, 0.60), UV_TRIM_NAVY_SINGLE_ROW, 2)
        add_box_g(bm, (tx + 0.04, py_slot + 0.34, tz), (1.16, 0.06, 0.62), UV_TRIM_FLUTED_SILVER, 2)

    obj = bm_to_object("Hero_TramXang_SuoiLinh", bm, mats, smooth=False)
    tku.apply_bevel_weighted_normals(
        obj,
        width_m=0.026,
        angle_limit_deg=35.0,
        only_materials={"mat_suoilinh_canopy_white", "mat_suoilinh_crimson_red"},
        min_edge_len_m=0.55,
        max_edge_count=56,
    )
    tku.bake_vertex_ao_and_dirt(
        obj,
        dirt_height_m=0.82,
        dirt_min=0.58,
        ao_samples=16,
        ao_dist_m=2.20,
        ao_strength=0.42,
        preserve_white_materials={"mat_suoilinh_reflective_glass"},
    )

    out_path = os.path.join(HEROES_DIR, "hero_tram_xang_suoi_linh.glb")
    res = tku.export_toe3_glb([obj], out_path, tex_uri_map=TEX_URI_MAP)
    patch_glb_base_color_factors(
        out_path,
        {
            "mat_suoilinh_canopy_white":  [0.78, 0.77, 0.74, 1.0],
            "mat_suoilinh_crimson_red":   [0.80, 0.74, 0.74, 1.0],
            "mat_suoilinh_metal_trim":    [0.74, 0.76, 0.78, 1.0],
            "mat_suoilinh_concrete_roof": [0.74, 0.74, 0.72, 1.0],
        },
    )
    res["bytes"] = os.path.getsize(out_path)
    return res


# ===========================================================================
# BUILD ALL 5 GLBs + DAYLIGHT CYCLES QA CONTACT SHEET
# Output strictly under _staging/world_vn_qa/km03_tamhiep_heroes_qa.png!
# ===========================================================================
def build_all_5_seg02b_km03_glbs() -> list:
    builders = [
        build_01_hero_tamhiep_roundabout_island,
        build_02_hero_tamhiep_portal_gantry,
        build_03_hero_tamhiep_welcome_arch,
        build_04_hero_ben_xe_dong_nai_terminal,
        build_05_hero_tram_xang_suoi_linh,
    ]
    print("=== BUILDING ALL 5 v0.2.11 seg_02b_km03 (TAM HIEP) REV 6.1/6.2 HERO GLBs (+0 PBRs) ===")
    results = [fn() for fn in builders]
    tku.clear_blender_scene()

    tot_tris = sum(r["tris"] for r in results)
    tot_kb = sum(r["bytes"] for r in results) / 1024.0
    print(f"=== COMPLETE: {len(results)}/5 HERO GLBs | Total Tris={tot_tris:,d} | GLB Disk={tot_kb:.1f} KB ===")
    for r in results:
        ax, ay, az = r["aabb"]["x"], r["aabb"]["y"], r["aabb"]["z"]
        c0 = r["color_0_luma"]
        print(
            f"  {os.path.basename(r['path']):40s} | W={ax[1]-ax[0]:5.2f}m H={ay[1]-ay[0]:5.2f}m "
            f"D={az[1]-az[0]:5.2f}m | minY={ay[0]:+.3f} | tris={r['tris']:4d} | {r['bytes']/1024:5.1f} KB | "
            f"AO=[{c0['min']:.2f}..{c0['max']:.2f} d={c0['span']:.2f}]"
        )
    return results


def render_qa_contact_sheet() -> str:
    """Import ALL 5 exported GLBs into a crisp daylight Cycles diorama & render 1600x900 QA PNG."""
    os.makedirs(QA_DIR, exist_ok=True)
    tku.clear_blender_scene()

    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = 32
    scene.cycles.use_denoising = True
    scene.cycles.max_bounces = 6
    scene.cycles.transparent_max_bounces = 8
    scene.render.resolution_x = 1600
    scene.render.resolution_y = 900
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    scene.view_settings.view_transform = "AgX"
    scene.view_settings.exposure = 0.05

    world = bpy.data.worlds.new("QA_Seg02b_Km03_Daylight")
    scene.world = world
    world.use_nodes = True
    nt = world.node_tree
    nt.nodes.clear()
    bg = nt.nodes.new("ShaderNodeBackground")
    bg.inputs["Color"].default_value = (0.45, 0.70, 0.96, 1.0)
    bg.inputs["Strength"].default_value = 0.82
    out = nt.nodes.new("ShaderNodeOutputWorld")
    nt.links.new(bg.outputs["Background"], out.inputs["Surface"])

    # Raking warm Vietnamese afternoon sun revealing bevel highlights, recessed windows & baked AO
    sun_d = bpy.data.lights.new("QA_Sun", type="SUN")
    sun_d.energy = 3.9
    sun_d.angle = math.radians(1.5)
    sun_d.color = (1.0, 0.96, 0.90)
    sun_o = bpy.data.objects.new("QA_Sun", sun_d)
    bpy.context.collection.objects.link(sun_o)
    sun_o.rotation_euler = (math.radians(44.0), math.radians(16.0), math.radians(-30.0))

    # Matte warm-grey asphalt courtyard ground plane
    bpy.ops.mesh.primitive_plane_add(size=450.0, location=(0.0, 0.0, -0.005))
    gnd = bpy.context.active_object
    gm = bpy.data.materials.new("QA_AsphaltGround")
    gm.use_nodes = True
    bsdf_g = gm.node_tree.nodes["Principled BSDF"]
    bsdf_g.inputs["Base Color"].default_value = (0.26, 0.27, 0.26, 1.0)
    bsdf_g.inputs["Roughness"].default_value = 0.92
    gnd.data.materials.append(gm)

    def import_glb(rel_path, loc_g=(0.0, 0.0, 0.0), rot_y_deg=0.0):
        full = os.path.join(tku.WORLD_VN_DIR, *rel_path.split("/"))
        before = set(bpy.data.objects)
        bpy.ops.import_scene.gltf(filepath=full)
        added = [o for o in bpy.data.objects if o not in before]
        loc_b = tku.g2b(*loc_g)
        for r in [o for o in added if o.parent is None]:
            r.rotation_mode = "XYZ"
            r.location = loc_b
            r.rotation_euler.z += math.radians(rot_y_deg)
        return added

    # Clean unoccluded Tam Hiep Heroes showcase diorama:
    # 1. Foreground Left: Hầm Chui Tam Hiệp Portal Gantry (clear view of green QCVN signs, 4.75m plate & yellow-black chevrons!)
    import_glb("heroes/hero_tamhiep_portal_gantry.glb", (-17.5, 0.0, 26.5), rot_y_deg=12.0)

    # 2. Foreground Right: Trạm Xăng Dầu Suối Linh (angled 3/4 view showing cantilevered red-white canopy, 4 dispensers & recessed glass office!)
    import_glb("heroes/hero_tram_xang_suoi_linh.glb", (18.5, 0.0, 22.0), rot_y_deg=-24.0)

    # 3. Midground Center-Left: Vòng Xoay Tam Hiệp Roundabout Island (full R=17.5m red-white curb, olive dome, hedges, walkways & center plinth!)
    import_glb("heroes/hero_tamhiep_roundabout_island.glb", (-14.0, 0.0, -4.5), rot_y_deg=15.0)

    # 4. Midground Right: Đường Phạm Văn Thuận Curved White & Warm-Ochre Welcome Arch!
    import_glb("heroes/hero_tamhiep_welcome_arch.glb", (19.5, 0.0, -3.5), rot_y_deg=-14.0)

    # 5. Background Center: Bến Xe Đồng Nai 4-Story Terminal Hall (clear panoramic view of 4x7 recessed teal-glass bays & boarding canopy!)
    import_glb("heroes/hero_ben_xe_dong_nai_terminal.glb", (2.0, 0.0, -32.0), rot_y_deg=0.0)

    cd = bpy.data.cameras.new("QA_Cam")
    cd.lens = 28.0
    cd.clip_end = 600.0
    cam = bpy.data.objects.new("QA_Cam", cd)
    bpy.context.collection.objects.link(cam)
    cam.location = tku.g2b(1.5, 22.0, 74.0)
    target = tku.g2b(0.5, 6.2, 2.0)
    cam.rotation_euler = (target - cam.location).to_track_quat("-Z", "Y").to_euler()
    scene.camera = cam

    out_p = os.path.join(QA_DIR, "km03_tamhiep_heroes_qa.png")
    scene.render.filepath = out_p
    bpy.ops.render.render(write_still=True)
    print(f"[QA RENDER] Saved {out_p}")
    tku.clear_blender_scene()
    return out_p


def main():
    args = sys.argv[1:]
    if "--" in args:
        args = args[args.index("--") + 1:]
    if "--qa-only" in args:
        render_qa_contact_sheet()
        return
    build_all_5_seg02b_km03_glbs()
    if "--qa-renders" in args:
        render_qa_contact_sheet()


if __name__ == "__main__":
    main()
