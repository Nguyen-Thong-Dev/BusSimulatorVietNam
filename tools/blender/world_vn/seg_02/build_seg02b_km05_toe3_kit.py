#!/usr/bin/env python3
"""v0.2.13 (Build 39) seg_02b_tamhiep_daugiay Km 05 (BOT Trang Bom & Nga Tu Dau Giay -> QL.20) +4 Rev 6.1/6.2 Hero GLBs.

Authority: ADR-0008 Rev 6.1 & Rev 6.2 (TOE3 100% PBR Reuse -> +0 new textures / +0.00 MB extra VRAM,
           Physical Albedo sRGB <= 0.85, Baked Vertex AO & Ground Dirt COLOR_0, 1-Seg Bevel &
           Face-Area Weighted Split Normals, 3D Recessed Sky-Reflective Glass roughness=0.09,
           100% Political & Commercial IP Neutrality).

Builds ALL 4 stage-13 Hero GLBs into assets/world_vn/heroes/ referencing ONLY existing external
relative ../textures/<file> URIs (ZERO embedded image binaries, +0 new textures!):

  1. assets/world_vn/heroes/hero_bot_trangbom_plaza.glb        (<= 3,800 tris, 4x4.30m lanes, clear_H>=5.65m)
  2. assets/world_vn/heroes/hero_daugiay_roundabout_island.glb (<= 2,800 tris, R=15.5m, Y_max<=4.20m under bridge)
  3. assets/world_vn/heroes/hero_daugiay_qcvn_gantry.glb       (<= 1,800 tris, clear_W>=24.4m, clear_H>=6.50m)
  4. assets/world_vn/heroes/hero_tram_dung_dau_giay.glb        (<= 3,200 tris, bay_W>=10.2m, clear_H>=5.45m, 4 sides)

STRICT STAGE 3+ / ADR-0006 NEUTRALITY:
  - ZERO political flags, flagpoles, stars, slogans, party/state/military/religious emblems.
  - ZERO real copyrighted commercial brands (no real ETC operator, bank, fuel, hotel, or BOT trademarks).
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
# 1. vn_bonnuoc_architectural_trim_albedo.jpg (512x512)
UV_TRIM_WHITE_CONC      = (0.010, 0.834, 0.990, 0.990)  # Weathered matte off-white concrete
UV_TRIM_BLUE_STRIPE     = (0.010, 0.794, 0.990, 0.816)  # Architectural cobalt-blue accent trim
UV_TRIM_NAVY_ALU        = (0.010, 0.510, 0.990, 0.742)  # Dark slate-bronze matte alucobond grid
UV_TRIM_FLUTED_SILVER   = (0.010, 0.264, 0.990, 0.476)  # Fluted light silver-grey aluminum soffit/fascia
UV_TRIM_CREAM_STUCCO    = (0.010, 0.134, 0.990, 0.234)  # Warm cream-sandstone architectural stucco
UV_TRIM_CURB_RW         = (0.004, 0.066, 0.996, 0.114)  # Crisp red-and-off-white painted curbstone
UV_TRIM_PLINTH          = (0.010, 0.004, 0.990, 0.050)  # Weathered grey concrete plinth

# 2. vn_bonnuoc_qcvn_signs_albedo.jpg (512x512)
UV_SIGN_GALV_STEEL      = (0.512, 0.012, 0.988, 0.488)  # Weathered riveted galvanized steel

# 3. vn_km02_signs_props_albedo.jpg (1024x1024)
# BL Blue QCVN 3-lane speed-class board: "80 O TO | 60 XE KHACH | 50 XE MAY" (strictly u<=0.494!)
UV_SIGN_KM02_LANE_BLUE  = (0.006, 0.008, 0.494, 0.184)

# 4. vn_km05_signs_props_albedo.jpg (1024x1024)
# Row 3R top QCVN Blue directional board: "UP-ARROW DAU GIAY - DA LAT" (clean 4-sided white border!)
UV_SIGN_KM05_DAUGIAY    = (0.572, 0.497, 0.990, 0.569)
# Row 4L top QCVN Blue directional board: "QL.1A | HUONG DAU GIAY - DA LAT"
UV_SIGN_KM05_QL1A_BLUE  = (0.008, 0.310, 0.490, 0.404)
# Row 3L lower QCVN Highway-Green express lane board: "LAN XE O TO - TOC DO TOI DA 60 KM/H - DI THANG"
UV_SIGN_KM05_LANE_GREEN = (0.008, 0.418, 0.556, 0.502)
# BR diagonal red-and-off-white safety hazard stripes
UV_SIGN_KM05_RW_DIAG    = (0.630, 0.006, 0.992, 0.214)
# Clean emerald green swatch for geometric BOT ETC lane open down-arrow indicators
UV_SIGN_KM05_GREEN_LED  = (0.506, 0.715, 0.545, 0.754)

# 5. vn_km03_signs_props_albedo.jpg (1024x1024)
UV_KM03_CHEVRON_YB      = (0.696, 0.006, 0.994, 0.166)  # Crisp yellow-black safety clearance chevron

# 6. vn_km04_bridge_river_albedo.jpg + normal + orm (1024/512/256)
UV_KM04_CONCRETE_WALL   = (0.015, 0.515, 0.485, 0.985)  # Cast-in-place weathered architectural concrete
UV_KM04_RADIAL_STONE    = (0.515, 0.515, 0.985, 0.985)  # Radial granite/stone plaza paving
UV_KM04_DARK_STEEL      = (0.515, 0.265, 0.985, 0.485)  # Dark riveted structural steel
UV_KM04_OCHRE_STONE     = (0.015, 0.015, 0.485, 0.230)  # Warm weathered sandstone/ochre stone

# 7. vn_materials_roof_albedo.jpg + normal + orm (1024/512/256)
UV_ROOF_PLASTER         = (0.015, 0.515, 0.485, 0.985)  # Matte plaster (tinted olive for park turf/hedges)
UV_ROOF_CLAY_TILE       = (0.515, 0.515, 0.985, 0.985)  # Authentic Vietnamese terracotta clay roof tiles
UV_ROOF_ZINC_CORR       = (0.264, 0.014, 0.486, 0.486)  # Weathered zinc corrugated metal canopy sheet
UV_ROOF_CONCRETE        = (0.515, 0.265, 0.985, 0.485)  # Weathered precast concrete roof/floor deck
UV_ROOF_DARK_STEEL      = (0.520, 0.020, 0.980, 0.230)  # Dark painted structural steel / mullions

# 8. vn_transit_arch_albedo.jpg + normal + orm (1024/512/256)
UV_TRANSIT_WHITE_ALU    = (0.015, 0.515, 0.485, 0.985)  # Clean architectural off-white alucobond cladding
UV_TRANSIT_BLUE_ALU     = (0.015, 0.015, 0.235, 0.485)  # Neutral BOT cobalt-blue alucobond fascia panel
UV_TRANSIT_PERF_STEEL   = (0.260, 0.015, 0.485, 0.485)  # Brushed perforated steel panel

# 9. vn_facades_com_albedo.jpg + normal + orm (1024/512/256)
UV_COM_CRIMSON_CLAD     = (0.195, 0.925, 0.485, 0.990)  # Weathered terracotta-crimson aluminum cladding

TEX_URI_MAP = {
    "vn_bonnuoc_architectural_trim_albedo.jpg": "../textures/vn_bonnuoc_architectural_trim_albedo.jpg",
    "vn_bonnuoc_qcvn_signs_albedo.jpg":         "../textures/vn_bonnuoc_qcvn_signs_albedo.jpg",
    "vn_km02_signs_props_albedo.jpg":           "../textures/vn_km02_signs_props_albedo.jpg",
    "vn_km03_signs_props_albedo.jpg":           "../textures/vn_km03_signs_props_albedo.jpg",
    "vn_km05_signs_props_albedo.jpg":           "../textures/vn_km05_signs_props_albedo.jpg",
    "vn_km04_bridge_river_albedo.jpg":          "../textures/vn_km04_bridge_river_albedo.jpg",
    "vn_km04_bridge_river_normal.png":          "../textures/vn_km04_bridge_river_normal.png",
    "vn_km04_bridge_river_orm.png":             "../textures/vn_km04_bridge_river_orm.png",
    "vn_materials_roof_albedo.jpg":             "../textures/vn_materials_roof_albedo.jpg",
    "vn_materials_roof_normal.png":             "../textures/vn_materials_roof_normal.png",
    "vn_materials_roof_orm.png":                "../textures/vn_materials_roof_orm.png",
    "vn_transit_arch_albedo.jpg":               "../textures/vn_transit_arch_albedo.jpg",
    "vn_transit_arch_normal.png":               "../textures/vn_transit_arch_normal.png",
    "vn_transit_arch_orm.png":                  "../textures/vn_transit_arch_orm.png",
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
    um = 0.5 * (u0 + u1)
    for lp, uv in zip(f.loops, ((u0, v0), (u1, v0), (um, v1))):
        lp[uv_layer].uv = uv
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
    """Add a guaranteed-outward-normal 3- to 8-sided steel strut between two Godot points."""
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


def add_arc_ring_y_g(bm, r_in, r_out, y0, y1, ang0_deg, ang1_deg, segs, uv_side, uv_top, mat_side, mat_top):
    """Build a curved annular planter/hedge arc segment in Godot Y-up with clean outward normals."""
    for i in range(segs):
        a0 = math.radians(ang0_deg + (ang1_deg - ang0_deg) * (i / float(segs)))
        a1 = math.radians(ang0_deg + (ang1_deg - ang0_deg) * ((i + 1) / float(segs)))
        c0, s0 = math.cos(a0), math.sin(a0)
        c1, s1 = math.cos(a1), math.sin(a1)
        ox0, oz0 = r_out * c0, -r_out * s0
        ox1, oz1 = r_out * c1, -r_out * s1
        ix0, iz0 = r_in * c0, -r_in * s0
        ix1, iz1 = r_in * c1, -r_in * s1
        # Outer wall
        add_quad_g(bm, (ox0, y0, oz0), (ox1, y0, oz1), (ox1, y1, oz1), (ox0, y1, oz0), uv_side, mat_side)
        # Inner wall
        add_quad_g(bm, (ix1, y0, iz1), (ix0, y0, iz0), (ix0, y1, iz0), (ix1, y1, iz1), uv_side, mat_side)
        # Top cap
        add_quad_g(bm, (ox0, y1, oz0), (ox1, y1, oz1), (ix1, y1, iz1), (ix0, y1, iz0), uv_top, mat_top)
        if i == 0:
            add_quad_g(bm, (ix0, y0, iz0), (ox0, y0, oz0), (ox0, y1, oz0), (ix0, y1, iz0), uv_side, mat_side)
        if i == segs - 1:
            add_quad_g(bm, (ox1, y0, oz1), (ix1, y0, iz1), (ix1, y1, iz1), (ox1, y1, oz1), uv_side, mat_side)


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


# ===========================================================================
# 1. hero_bot_trangbom_plaza.glb (<= 3,800 tris, W=27.6m, D=14.0m canopy + ETC gantry Z=+10.5m)
#    Street-View Ref: s02_v0.png, s03_v0.png, s03_v1.png (Tram Thu Phi BOT Trang Bom)
#    - 5 concrete bullnose islands at X = -11.40, -5.70, 0.00, +5.70, +11.40m (W=1.40m, L=17.50m)
#    - 4 wide open 4.30m drive-through lanes centered at X = -8.55, -2.85, +2.85, +8.55m
#    - 3 aerodynamic terracotta-red/white glass toll kiosks on I1..I3 centered at Z=+0.60m
#      (leaving exit zone Z=-4.20m 100% clear for BotLaneTrigger barriers!)
#    - Vaulted corrugated canopy soffit >= 5.78m (>= 5.65m gate!), ETC gantry Z=+10.50m clear_H >= 5.75m
#    - 100% NEUTRAL: ZERO real ETC/bank/company/brand logos, ZERO flags/stars!
# ===========================================================================
def build_01_hero_bot_trangbom_plaza() -> dict:
    tku.clear_blender_scene()

    m_trim = tku.make_external_pbr_mat(
        "mat_bot_concrete_trim",
        albedo_path="vn_bonnuoc_architectural_trim_albedo.jpg",
        roughness=0.84,
        metallic=0.0,
        double_sided=False,
    )
    m_blue_alu = tku.make_external_pbr_mat(
        "mat_bot_blue_fascia",
        albedo_path="vn_transit_arch_albedo.jpg",
        normal_path="vn_transit_arch_normal.png",
        orm_path="vn_transit_arch_orm.png",
        roughness=0.66,
        metallic=0.14,
        double_sided=False,
        normal_strength=0.65,
    )
    m_roof_steel = tku.make_external_pbr_mat(
        "mat_bot_vault_roof_steel",
        albedo_path="vn_materials_roof_albedo.jpg",
        normal_path="vn_materials_roof_normal.png",
        orm_path="vn_materials_roof_orm.png",
        roughness=0.72,
        metallic=0.18,
        double_sided=False,
    )
    m_galv = tku.make_external_pbr_mat(
        "mat_bot_galv_gantry",
        albedo_path="vn_bonnuoc_qcvn_signs_albedo.jpg",
        roughness=0.56,
        metallic=0.32,
        double_sided=False,
    )
    m_crimson = tku.make_external_pbr_mat(
        "mat_bot_kiosk_crimson",
        albedo_path="vn_facades_com_albedo.jpg",
        normal_path="vn_facades_com_normal.png",
        orm_path="vn_facades_com_orm.png",
        roughness=0.68,
        metallic=0.08,
        double_sided=False,
    )
    m_safety = tku.make_external_pbr_mat(
        "mat_bot_safety_stripes",
        albedo_path="vn_km05_signs_props_albedo.jpg",
        roughness=0.62,
        metallic=0.02,
        double_sided=False,
    )
    m_glass = tku.make_reflective_glass_mat(
        "mat_bot_kiosk_glass",
        tint=(0.09, 0.19, 0.27, 1.0),
        roughness=0.09,
        metallic=0.18,
    )
    mats = [m_trim, m_blue_alu, m_roof_steel, m_galv, m_crimson, m_safety, m_glass]
    bm = bmesh.new()

    island_xs = (-11.40, -5.70, 0.00, 5.70, 11.40)
    kiosk_xs = (-5.70, 0.00, 5.70)
    lane_xs = (-8.55, -2.85, 2.85, 8.55)

    # --- A. 5 Narrow Concrete Bullnose Toll Islands (W=1.40m, L=17.50m along Z in [-8.75..+8.75]) ---
    for ix in island_xs:
        # Chamfered octagonal-ended bullnose footprint (exact W=1.40m, L=17.50m, H=0.34m)
        hw = 0.70
        z_body = 7.95
        z_tip = 8.75
        hw_tip = 0.34
        # CCW in Blender XY = Godot (x, -z) CCW -> traverse +x at +z, then +x at -z, etc.
        poly_island = [
            (ix - hw_tip,  z_tip),
            (ix + hw_tip,  z_tip),
            (ix + hw,      z_body),
            (ix + hw,     -z_body),
            (ix + hw_tip, -z_tip),
            (ix - hw_tip, -z_tip),
            (ix - hw,     -z_body),
            (ix - hw,      z_body),
        ]
        add_extruded_poly_y_g(
            bm, poly_island, 0.00, 0.34,
            uv_side=UV_TRIM_CURB_RW, uv_top=UV_ROOF_CONCRETE,
            mat_idx=0, mat_top_idx=2, cap_bottom=False, cap_top=True, uv_tile_u=6.0,
        )
        # Red-and-white diagonal striped nose crash-bumpers & thin steel safety bollards at both ends
        for sgn in (-1.0, 1.0):
            # Striped concrete bullnose bumper block strictly inside island width (W=1.12m)
            add_box_g(
                bm, (ix, 0.62, sgn * 8.05), (1.08, 0.56, 0.88),
                UV_SIGN_KM05_RW_DIAG, 5, uv_top=UV_SIGN_KM05_RW_DIAG, skip_bottom=True,
            )
            # Paired slim steel crash bollards guarding approach & exit noses (strictly |dx|<=0.48m)
            for bx in (-0.42, 0.42):
                add_strut_g(bm, (ix + bx, 0.34, sgn * 6.95), (ix + bx, 1.18, sgn * 6.95), 0.065, 6, UV_SIGN_KM05_RW_DIAG, 5, cap_ends=True)
            # Horizontal U-shaped tubular guard rail across the nose (s02_v0.png detail!)
            add_strut_g(bm, (ix - 0.42, 1.04, sgn * 6.95), (ix + 0.42, 1.04, sgn * 6.95), 0.052, 4, UV_ROOF_DARK_STEEL, 2)

        # Structural Steel Portal Columns springing strictly from island (W=0.40m << 1.40m!)
        for cz in (-5.60, 0.00, 5.60):
            # Concrete column pedestal at island base (skip center on kiosk islands since kiosk occupies Z=-1.6..+2.8)
            if cz == 0.0 and ix in kiosk_xs:
                # Kiosk internal structural columns rise cleanly through kiosk roof at Z = -1.35 and +2.55
                for kz in (-1.35, 2.55):
                    add_box_g(bm, (ix, 4.46, kz), (0.34, 2.74, 0.34), UV_ROOF_DARK_STEEL, 2, skip_bottom=True)
                continue
            add_box_g(bm, (ix, 0.68, cz), (0.64, 0.68, 0.64), UV_TRIM_PLINTH, 0, skip_bottom=True)
            add_box_g(bm, (ix, 3.42, cz), (0.38, 4.82, 0.38), UV_ROOF_DARK_STEEL, 2, skip_bottom=True)

        # Outer Islands (X = +/-11.40m): Architectural utility cabinet + crash parapet at Z=+0.60m
        if ix not in kiosk_xs:
            add_box_g(bm, (ix, 1.46, 0.60), (1.16, 2.24, 3.60), UV_TRIM_WHITE_CONC, 0, uv_top=UV_TRIM_PLINTH, skip_bottom=True)
            add_box_g(bm, (ix, 2.15, 0.60), (1.20, 0.34, 3.64), UV_TRANSIT_BLUE_ALU, 1)

    # --- B. 3 Aerodynamic Glass Toll Kiosks on I1, I2, I3 (X = -5.70, 0.00, +5.70m, Z in [-1.60..+2.80m]) ---
    # Strictly W = 1.32m (<= 1.40m island!), L = 4.40m centered at Z=+0.60m -> Z=-4.20m 100% CLEAR for BotLaneTrigger!
    for kx in kiosk_xs:
        kz_c = 0.60
        # 1. Lower solid concrete/off-white booth body (Y = 0.34..1.20m)
        add_box_g(bm, (kx, 0.77, kz_c), (1.30, 0.86, 4.38), UV_TRIM_WHITE_CONC, 0, skip_bottom=True, skip_top=True)
        # Subtle blue lower accent band around booth apron
        add_box_g(bm, (kx, 0.56, kz_c), (1.32, 0.16, 4.40), UV_TRANSIT_BLUE_ALU, 1, skip_top=True, skip_bottom=True)

        # 2. Recessed 3D Sky-Reflective Glass Cabin Zone (Y = 1.20..2.62m)
        # Recessed dark inner glass cabin box (W = 1.06m -> 12cm true recess from 1.30m corner mullions!)
        add_box_g(bm, (kx, 1.91, kz_c), (1.06, 1.42, 4.10), (0.0, 0.0, 1.0, 1.0), 6, skip_top=True, skip_bottom=True)
        # 3D Exterior corner & mid vertical mullions (W=1.30m proud of 1.06m glass by 12cm!)
        for mx in (-0.59, 0.59):
            for mz in (-1.54, 0.02, 1.18, 2.74):
                add_box_g(bm, (kx + mx, 1.91, mz), (0.12, 1.42, 0.12), UV_ROOF_DARK_STEEL, 2, skip_top=True, skip_bottom=True)
        # Window sill & header surround ledges framing the 12cm glass recess
        add_box_g(bm, (kx, 1.22, kz_c), (1.32, 0.08, 4.40), UV_TRIM_FLUTED_SILVER, 0)
        add_box_g(bm, (kx, 2.60, kz_c), (1.32, 0.10, 4.40), UV_TRIM_FLUTED_SILVER, 0)

        # 3. Aerodynamic Curved Terracotta-Crimson Kiosk Roof Cap (s03_v1.png silhouette, Y=2.65..3.26m, W=1.36m<=1.40m!)
        # Lower white fascia lip (Y=2.65..2.80m)
        add_box_g(bm, (kx, 2.725, kz_c), (1.34, 0.15, 4.52), UV_TRIM_WHITE_CONC, 0, skip_top=True)
        # Sloped aerodynamic crimson hood (tapers slightly toward top crown Y=3.24m)
        rx0, rx1 = kx - 0.68, kx + 0.68
        tx0, tx1 = kx - 0.54, kx + 0.54
        z0, z1 = kz_c - 2.34, kz_c + 2.34
        tz0, tz1 = kz_c - 2.02, kz_c + 2.02
        y_lo, y_hi = 2.80, 3.24
        add_quad_g(bm, (rx0, y_lo, z1), (rx1, y_lo, z1), (tx1, y_hi, tz1), (tx0, y_hi, tz1), UV_COM_CRIMSON_CLAD, 4)
        add_quad_g(bm, (rx1, y_lo, z0), (rx0, y_lo, z0), (tx0, y_hi, tz0), (tx1, y_hi, tz0), UV_COM_CRIMSON_CLAD, 4)
        add_quad_g(bm, (rx1, y_lo, z1), (rx1, y_lo, z0), (tx1, y_hi, tz0), (tx1, y_hi, tz1), UV_COM_CRIMSON_CLAD, 4)
        add_quad_g(bm, (rx0, y_lo, z0), (rx0, y_lo, z1), (tx0, y_hi, tz1), (tx0, y_hi, tz0), UV_COM_CRIMSON_CLAD, 4)
        add_quad_g(bm, (tx0, y_hi, tz1), (tx1, y_hi, tz1), (tx1, y_hi, tz0), (tx0, y_hi, tz0), UV_ROOF_CONCRETE, 2)
        # Compact rooftop mini-AC unit (authentic s03_v1.png detail!)
        add_box_g(bm, (kx, 3.44, kz_c + 0.55), (0.56, 0.40, 0.72), UV_TRIM_WHITE_CONC, 0, uv_top=UV_TRIM_PLINTH, skip_bottom=True)

    # --- C. Vaulted Corrugated Metal Canopy on Curved Dark-Steel Portal Arches (X:-13.8..+13.8, Z:-7.0..+7.0) ---
    # Underside soffit strictly >= 5.84m (>= 5.65m gate!), barrel-vault crown rises smoothly to Y = 8.40m at X = 0!
    # Eave height at edges Y=5.84..6.64m matches cobalt-blue fascia cleanly (ZERO poking corners, ZERO open slit gap!)
    n_arch = 12
    x_span = 13.80
    z_can0, z_can1 = -7.00, 7.00
    y_fascia_bot = 5.84
    y_fascia_top = 6.64
    arch_pts_bot = []
    arch_pts_top = []
    for i in range(n_arch + 1):
        t = -1.0 + 2.0 * (i / float(n_arch))  # -1..+1
        gx = t * x_span
        rise = 1.76 * (1.0 - t * t)           # parabolic barrel vault: 0 at edges, +1.76m at crown
        y_bot = y_fascia_bot + rise           # 5.84m at edges -> 7.60m at center crown
        y_top = y_fascia_top + rise           # 6.64m at edges -> 8.40m at center crown
        arch_pts_bot.append((gx, y_bot))
        arch_pts_top.append((gx, y_top))

    # 1. Vaulted Roof Shell: corrugated zinc top + fluted silver acoustic soffit + enclosed curved front/rear gable wall
    for i in range(n_arch):
        ax0, ay0_t = arch_pts_top[i]
        ax1, ay1_t = arch_pts_top[i + 1]
        bx0, by0_b = arch_pts_bot[i]
        bx1, by1_b = arch_pts_bot[i + 1]
        # Corrugated metal upper vault skin (mat 2)
        add_quad_g(bm, (ax0, ay0_t, z_can1), (ax1, ay1_t, z_can1), (ax1, ay1_t, z_can0), (ax0, ay0_t, z_can0), UV_ROOF_ZINC_CORR, 2)
        # Acoustic silver perforated soffit ceiling (mat 0 fluted silver, strictly >= 5.84m!)
        add_quad_g(bm, (bx0, by0_b, z_can0), (bx1, by1_b, z_can0), (bx1, by1_b, z_can1), (bx0, by0_b, z_can1), UV_TRIM_FLUTED_SILVER, 0)
        # Front (+Z) & Rear (-Z) enclosed crescent gable infill from y_fascia_top (6.64m) cleanly up to vault roof y_top(x)!
        if ay0_t > y_fascia_top + 0.01 or ay1_t > y_fascia_top + 0.01:
            g0 = max(y_fascia_top, ay0_t)
            g1 = max(y_fascia_top, ay1_t)
            add_quad_g(bm, (ax0, y_fascia_top, z_can1), (ax1, y_fascia_top, z_can1), (ax1, g1, z_can1), (ax0, g0, z_can1), UV_TRANSIT_WHITE_ALU, 1)
            add_quad_g(bm, (ax1, y_fascia_top, z_can0), (ax0, y_fascia_top, z_can0), (ax0, g0, z_can0), (ax1, g1, z_can0), UV_TRANSIT_WHITE_ALU, 1)
        # Interior back-plate of crescent gable above y_fascia_top so underside looking forward is watertight
        if by0_b > y_fascia_top + 0.01 or by1_b > y_fascia_top + 0.01:
            ib0 = max(y_fascia_top, by0_b)
            ib1 = max(y_fascia_top, by1_b)
            add_quad_g(bm, (bx1, y_fascia_top, z_can1 - 0.06), (bx0, y_fascia_top, z_can1 - 0.06), (bx0, ib0, z_can1 - 0.06), (bx1, ib1, z_can1 - 0.06), UV_TRIM_FLUTED_SILVER, 0)
            add_quad_g(bm, (bx0, y_fascia_top, z_can0 + 0.06), (bx1, y_fascia_top, z_can0 + 0.06), (bx1, ib1, z_can0 + 0.06), (bx0, ib0, z_can0 + 0.06), UV_TRIM_FLUTED_SILVER, 0)

    # Side end-caps closing X = -13.80m and X = +13.80m fascia eaves flush with vault top (6.64m!)
    add_quad_g(bm, (-x_span, y_fascia_bot, z_can0), (-x_span, y_fascia_bot, z_can1), (-x_span, y_fascia_top, z_can1), (-x_span, y_fascia_top, z_can0), UV_TRANSIT_BLUE_ALU, 1)
    add_quad_g(bm, (x_span, y_fascia_bot, z_can1), (x_span, y_fascia_bot, z_can0), (x_span, y_fascia_top, z_can0), (x_span, y_fascia_top, z_can1), UV_TRANSIT_BLUE_ALU, 1)

    # 2. Curved Dark-Steel Structural Lattice Portal Arch Ribs underneath soffit (at Z = -5.60, 0.00, +5.60m)
    for rz in (-5.60, 0.00, 5.60):
        # Continuous horizontal tie girder along Y = 5.86m connecting all 5 columns (strictly >= 5.78m!)
        add_box_g(bm, (0.0, 5.86, rz), (25.60, 0.16, 0.24), UV_ROOF_DARK_STEEL, 2)
        for i in range(n_arch):
            p0 = (arch_pts_bot[i][0], arch_pts_bot[i][1] - 0.04, rz)
            p1 = (arch_pts_bot[i + 1][0], arch_pts_bot[i + 1][1] - 0.04, rz)
            add_strut_g(bm, p0, p1, 0.095, 4, UV_ROOF_DARK_STEEL, 2)
            # Vertical truss web posts linking horizontal tie beam (5.86m) to curved arch rib above
            if i in (2, 4, 6, 8, 10):
                px = arch_pts_bot[i][0]
                py = arch_pts_bot[i][1] - 0.04
                if py > 6.10:
                    add_strut_g(bm, (px, 5.88, rz), (px, py, rz), 0.055, 4, UV_ROOF_DARK_STEEL, 2)

    # 3. Iconic Neutral Cobalt-Blue Canopy Fascia Band on Front (+Z=+7.00m) & Rear (-Z=-7.00m)
    # Flush with vault eave height Y = 5.84..6.64m (strictly >= 5.80m clear, ZERO brands/logos!)
    for sgn in (-1.0, 1.0):
        fz = sgn * 7.05
        # Main cobalt-blue fascia panel (Y = 5.84..6.64m)
        add_box_g(bm, (0.0, 6.24, fz), (27.60, 0.80, 0.14), UV_TRANSIT_BLUE_ALU, 1, skip_top=True)
        add_quad_g(bm, (-13.80, 6.64, fz + 0.07), (13.80, 6.64, fz + 0.07),
                   (13.80, 6.64, fz - 0.07), (-13.80, 6.64, fz - 0.07), UV_ROOF_DARK_STEEL, 2)
        # Crisp off-white architectural border rails along top & bottom of blue fascia
        add_box_g(bm, (0.0, 5.87, sgn * 7.11), (27.64, 0.10, 0.08), UV_TRIM_WHITE_CONC, 0)
        add_box_g(bm, (0.0, 6.61, sgn * 7.11), (27.64, 0.09, 0.08), UV_TRIM_WHITE_CONC, 0)

    # --- D. Front Galvanized Steel-Truss ETC Approach Gantry at Z = +10.50m (clear_H >= 5.75m!) ---
    gz = 10.50
    # Twin galvanized portal legs seated cleanly on concrete bases at X = +/-11.40m (aligned w/ outer islands!)
    for sx in (-11.40, 11.40):
        add_box_g(bm, (sx, 0.44, gz), (0.96, 0.88, 1.08), UV_TRIM_PLINTH, 0, skip_bottom=True)
        # Dual chord lattice leg rising to Y = 6.90m (strictly |X| in [11.12..11.68] -> lanes 100% open!)
        for dz in (-0.30, 0.30):
            add_strut_g(bm, (sx, 0.88, gz + dz), (sx, 6.90, gz + dz), 0.11, 6, UV_SIGN_GALV_STEEL, 3, cap_ends=True)
        for yk in (1.60, 3.00, 4.40, 5.80):
            add_strut_g(bm, (sx, yk, gz - 0.30), (sx, yk, gz + 0.30), 0.055, 4, UV_SIGN_GALV_STEEL, 3)
            add_strut_g(bm, (sx, yk, gz - 0.30), (sx, yk + 1.10, gz + 0.30), 0.045, 3, UV_SIGN_GALV_STEEL, 3)

    # Horizontal Galvanized 4-Chord Space-Truss Beam (X in [-12.00..+12.00], Y=5.98..6.86m, Z in [10.18..10.82])
    y_g0, y_g1 = 5.98, 6.86
    z_g0, z_g1 = gz - 0.32, gz + 0.32
    for yc in (y_g0, y_g1):
        for zc in (z_g0, z_g1):
            add_strut_g(bm, (-12.00, yc, zc), (12.00, yc, zc), 0.075, 4, UV_SIGN_GALV_STEEL, 3, cap_ends=True)
    n_gbays = 10
    for i in range(n_gbays + 1):
        gx = -11.40 + 22.80 * (i / float(n_gbays))
        add_strut_g(bm, (gx, y_g0, z_g0), (gx, y_g1, z_g0), 0.045, 3, UV_SIGN_GALV_STEEL, 3)
        add_strut_g(bm, (gx, y_g0, z_g1), (gx, y_g1, z_g1), 0.045, 3, UV_SIGN_GALV_STEEL, 3)
        if i < n_gbays:
            gx_n = -11.40 + 22.80 * ((i + 1) / float(n_gbays))
            add_strut_g(bm, (gx, y_g0, z_g1), (gx_n, y_g1, z_g1), 0.040, 3, UV_SIGN_GALV_STEEL, 3)
            add_strut_g(bm, (gx, y_g1, z_g0), (gx_n, y_g0, z_g0), 0.040, 3, UV_SIGN_GALV_STEEL, 3)

    # Neutral Red/Blue ETC Lane Header Panels + Geometric Green Down-Arrow Indicators over ALL 4 Lanes!
    # Bottom edge strictly at Y = 5.80m (>= 5.65m clear_H gate!)
    for idx, lx in enumerate(lane_xs):
        # Alternating neutral crimson-red (inner ETC lanes) & cobalt-blue (outer lanes) header board
        hdr_mat = 4 if idx in (1, 2) else 1
        hdr_uv = UV_COM_CRIMSON_CLAD if idx in (1, 2) else UV_TRANSIT_BLUE_ALU
        add_box_g(bm, (lx, 6.46, gz + 0.40), (3.20, 0.78, 0.10), hdr_uv, hdr_mat)
        # Clean neutral off-white lower lane status strip (Y = 5.82..6.08m)
        add_box_g(bm, (lx, 5.95, gz + 0.40), (3.20, 0.26, 0.10), UV_TRIM_WHITE_CONC, 0)
        # Dark LED signal housing frame centered at each lane (Y = 5.84..6.50m)
        add_box_g(bm, (lx, 6.18, gz + 0.46), (0.62, 0.62, 0.06), UV_ROOF_DARK_STEEL, 2)
        # Crisp geometric emerald-green down-arrow lane-open indicator (front +Z face, zero text!)
        az_f = gz + 0.498
        # Arrow shaft
        add_quad_g(bm, (lx - 0.07, 6.14, az_f), (lx + 0.07, 6.14, az_f),
                   (lx + 0.07, 6.42, az_f), (lx - 0.07, 6.42, az_f), UV_SIGN_KM05_GREEN_LED, 5)
        # Arrow head pointing DOWN (-Y)
        add_tri_g(bm, (lx - 0.21, 6.15, az_f), (lx, 5.92, az_f), (lx + 0.21, 6.15, az_f), UV_SIGN_KM05_GREEN_LED, 5)
        # Overhead ETC radar/camera pod neatly tucked at Y = 5.84m under truss
        add_box_g(bm, (lx, 5.89, gz - 0.10), (0.42, 0.18, 0.34), UV_TRIM_WHITE_CONC, 0)

    obj = bm_to_object("Hero_BOT_TrangBom_Plaza", bm, mats, smooth=False)
    tku.apply_bevel_weighted_normals(
        obj,
        width_m=0.022,
        angle_limit_deg=35.0,
        only_materials={"mat_bot_concrete_trim"},
        min_edge_len_m=0.65,
        max_edge_count=48,
    )
    tku.bake_vertex_ao_and_dirt(
        obj,
        dirt_height_m=0.85,
        dirt_min=0.58,
        ao_samples=16,
        ao_dist_m=2.20,
        ao_strength=0.40,
        preserve_white_materials={"mat_bot_kiosk_glass", "mat_bot_safety_stripes"},
    )

    out_path = os.path.join(HEROES_DIR, "hero_bot_trangbom_plaza.glb")
    res = tku.export_toe3_glb([obj], out_path, tex_uri_map=TEX_URI_MAP)
    patch_glb_base_color_factors(
        out_path,
        {
            "mat_bot_concrete_trim":    [0.77, 0.76, 0.73, 1.0],
            "mat_bot_blue_fascia":      [0.72, 0.74, 0.78, 1.0],
            "mat_bot_vault_roof_steel": [0.76, 0.76, 0.74, 1.0],
            "mat_bot_galv_gantry":      [0.76, 0.77, 0.78, 1.0],
            "mat_bot_kiosk_crimson":    [0.76, 0.66, 0.64, 1.0],
            "mat_bot_safety_stripes":   [0.68, 0.67, 0.65, 1.0],
        },
    )
    res["bytes"] = os.path.getsize(out_path)
    return res


# ===========================================================================
# 2. hero_daugiay_roundabout_island.glb (<= 2,800 tris, R=15.5m, Y_max <= 4.20m!)
#    Sits DIRECTLY UNDERNEATH Cau Vuot QL.1A (soffit >= 5.15m -> >= 1.20m clear!)
#    Stepped granite curb, olive grass turf, concentric terraced planter beds,
#    and clean low modern geometric stone-and-brushed-steel pavilion (Y_max = 3.95m).
#    STRICTLY ZERO FLAGS, ZERO STARS, ZERO POLITICAL/RELIGIOUS MOTIFS!
# ===========================================================================
def build_02_hero_daugiay_roundabout_island() -> dict:
    tku.clear_blender_scene()

    m_granite = tku.make_external_pbr_mat(
        "mat_dg_island_granite",
        albedo_path="vn_km04_bridge_river_albedo.jpg",
        normal_path="vn_km04_bridge_river_normal.png",
        orm_path="vn_km04_bridge_river_orm.png",
        roughness=0.84,
        metallic=0.0,
        double_sided=False,
        normal_strength=0.85,
    )
    m_curb = tku.make_external_pbr_mat(
        "mat_dg_island_curb",
        albedo_path="vn_bonnuoc_architectural_trim_albedo.jpg",
        roughness=0.86,
        metallic=0.0,
        double_sided=False,
    )
    # Matte mineral turf (NO ORM -> zero plastic grazing specular!) tinted weathered tropical olive
    m_turf = tku.make_external_pbr_mat(
        "mat_dg_island_olive_turf",
        albedo_path="vn_materials_roof_albedo.jpg",
        normal_path="vn_materials_roof_normal.png",
        roughness=0.95,
        metallic=0.0,
        double_sided=False,
        normal_strength=0.60,
    )
    m_hedge = tku.make_external_pbr_mat(
        "mat_dg_island_trimmed_hedge",
        albedo_path="vn_materials_roof_albedo.jpg",
        normal_path="vn_materials_roof_normal.png",
        roughness=0.94,
        metallic=0.0,
        double_sided=False,
        normal_strength=0.70,
    )
    m_brushed_steel = tku.make_external_pbr_mat(
        "mat_dg_island_brushed_steel",
        albedo_path="vn_transit_arch_albedo.jpg",
        normal_path="vn_transit_arch_normal.png",
        orm_path="vn_transit_arch_orm.png",
        roughness=0.52,
        metallic=0.28,
        double_sided=False,
        normal_strength=0.60,
    )
    mats = [m_granite, m_curb, m_turf, m_hedge, m_brushed_steel]
    bm = bmesh.new()

    # --- A. Circular R = 15.50m Stepped Beveled Granite Curb + Promenade + Domed Olive Turf ---
    # Profile from outer bottom (R=15.50, Y=0.0) up stepped curb (H=0.38m) to domed olive lawn -> center plinth
    profile_base = [
        (0.00, 15.50),  # 0: seated flush at Y = 0.00m (exact D = 31.00m!)
        (0.05, 15.48),  # 1: lower granite bevel
        (0.24, 15.45),  # 2: red-white curb visibility band
        (0.38, 15.36),  # 3: stepped beveled granite outer curb top (H=0.38m!)
        (0.38, 14.30),  # 4: outer granite promenade walkway ring
        (0.46, 14.15),  # 5: inner curb step up to lawn
        (0.68, 11.80),  # 6: gentle olive turf slope 1
        (0.84,  8.60),  # 7: gentle olive turf dome crest
        (0.76,  6.15),  # 8: meets central octagonal pavilion plaza
    ]
    uv_bands = [
        UV_TRIM_PLINTH,         # 0->1
        UV_TRIM_CURB_RW,        # 1->2
        UV_KM04_CONCRETE_WALL,  # 2->3
        UV_KM04_RADIAL_STONE,   # 3->4
        UV_KM04_CONCRETE_WALL,  # 4->5
        UV_ROOF_PLASTER,        # 5->6 (olive turf)
        UV_ROOF_PLASTER,        # 6->7 (olive turf)
        UV_ROOF_PLASTER,        # 7->8 (olive turf)
    ]
    mat_bands = [1, 1, 0, 0, 0, 2, 2, 2]
    rep_bands = [8.0, 20.0, 12.0, 14.0, 12.0, 8.0, 6.0, 4.0]
    add_lathe_y_g(
        bm, 0.0, 0.0, profile_base, segs=32,
        uv_boxes=uv_bands, mat_indices=mat_bands,
        cap_bot=False, cap_top=True, smooth=True, uv_u_repeats=rep_bands,
    )

    # --- B. 4 Radial Granite Walkways Crossing Lawn to Central Pavilion Plaza ---
    for ang_deg in (0.0, 90.0, 180.0, 270.0):
        if ang_deg in (0.0, 180.0):
            sx = 1.0 if ang_deg == 0.0 else -1.0
            add_box_g(bm, (sx * 10.15, 0.66, 0.0), (8.20, 0.44, 1.90), UV_KM04_CONCRETE_WALL, 0, uv_top=UV_KM04_RADIAL_STONE, skip_bottom=True)
        else:
            sz = -1.0 if ang_deg == 90.0 else 1.0
            add_box_g(bm, (0.0, 0.66, sz * 10.15), (1.90, 0.44, 8.20), UV_KM04_CONCRETE_WALL, 0, uv_top=UV_KM04_RADIAL_STONE, skip_bottom=True)

    # --- C. Concentric Ornamental Terraced Stone Planter Beds & Sculpted Low Box Hedges ---
    # 4 quadrant arcs between the radial walkways (angles 14..76, 104..166, 194..256, 284..346 deg)
    for q_idx in range(4):
        a0 = q_idx * 90.0 + 14.0
        a1 = q_idx * 90.0 + 76.0
        # Outer terraced sandstone planter wall (R=11.1..12.6m, Y=0.52..1.04m)
        add_arc_ring_y_g(bm, 11.15, 12.55, 0.52, 1.02, a0, a1, 5, UV_KM04_OCHRE_STONE, UV_KM04_RADIAL_STONE, 0, 0)
        # Trimmed dark-olive box hedge inset cleanly atop outer planter (Y=1.02..1.42m)
        add_arc_ring_y_g(bm, 11.40, 12.30, 1.02, 1.42, a0 + 2.5, a1 - 2.5, 5, UV_ROOF_PLASTER, UV_ROOF_PLASTER, 3, 3)

        # Inner terraced planter curb (R=7.4..8.7m, Y=0.66..1.18m)
        add_arc_ring_y_g(bm, 7.45, 8.65, 0.66, 1.18, a0 + 4.0, a1 - 4.0, 4, UV_KM04_CONCRETE_WALL, UV_KM04_OCHRE_STONE, 0, 0)
        # Inner trimmed low hedge band (Y=1.18..1.58m)
        add_arc_ring_y_g(bm, 7.68, 8.42, 1.18, 1.56, a0 + 6.5, a1 - 6.5, 4, UV_ROOF_PLASTER, UV_ROOF_PLASTER, 3, 3)

    # --- D. Low Modern Geometric Stone-and-Brushed-Steel Landmark Pavilion (STRICTLY Y_max = 3.95m <= 4.20m!) ---
    # 1. Two-tier octagonal granite & warm sandstone plinth (R=6.20m -> R=4.60m, Y=0.62..1.34m)
    oct_r1 = [(6.20 * math.cos(math.radians(22.5 + 45.0 * i)), -6.20 * math.sin(math.radians(22.5 + 45.0 * i))) for i in range(8)]
    oct_r2 = [(4.55 * math.cos(math.radians(22.5 + 45.0 * i)), -4.55 * math.sin(math.radians(22.5 + 45.0 * i))) for i in range(8)]
    add_extruded_poly_y_g(bm, oct_r1, 0.56, 0.96, UV_KM04_CONCRETE_WALL, UV_KM04_RADIAL_STONE, 0, 0, cap_bottom=False, cap_top=True, uv_tile_u=4.0)
    add_extruded_poly_y_g(bm, oct_r2, 0.96, 1.34, UV_KM04_OCHRE_STONE, UV_KM04_RADIAL_STONE, 0, 0, cap_bottom=False, cap_top=True, uv_tile_u=4.0)

    # 2. 4 Sleek Angled Architectural Sandstone & Brushed-Steel Portal Fins (diagonal 45/135/225/315 deg, Y=1.34..3.52m)
    for ang_deg in (45.0, 135.0, 225.0, 315.0):
        rad = math.radians(ang_deg)
        c, s = math.cos(rad), math.sin(rad)
        tx, tz = -s, -c  # tangent unit in Godot XZ
        # Inner & outer edges of tapered modern stone fin (radial R=2.55..3.95m at base, R=2.95..4.10m at top)
        def _pt(r, t_off, y):
            return (r * c + t_off * tx, y, -r * s + t_off * tz)
        hw = 0.24
        y0, y1 = 1.34, 3.52
        # Build clean outward-normal 6-face tapered fin prism
        p_in0_l, p_in0_r = _pt(2.60, -hw, y0), _pt(2.60, hw, y0)
        p_out0_l, p_out0_r = _pt(3.85, -hw, y0), _pt(3.85, hw, y0)
        p_in1_l, p_in1_r = _pt(3.05, -hw * 0.85, y1), _pt(3.05, hw * 0.85, y1)
        p_out1_l, p_out1_r = _pt(4.05, -hw * 0.85, y1), _pt(4.05, hw * 0.85, y1)
        # Outer radial face
        add_quad_g(bm, p_out0_l, p_out0_r, p_out1_r, p_out1_l, UV_KM04_OCHRE_STONE, 0)
        # Inner radial face
        add_quad_g(bm, p_in0_r, p_in0_l, p_in1_l, p_in1_r, UV_KM04_CONCRETE_WALL, 0)
        # Left & right flank faces
        add_quad_g(bm, p_in0_l, p_out0_l, p_out1_l, p_in1_l, UV_TRANSIT_WHITE_ALU, 4)
        add_quad_g(bm, p_out0_r, p_in0_r, p_in1_r, p_out1_r, UV_TRANSIT_WHITE_ALU, 4)
        # Top cap
        add_quad_g(bm, p_in1_l, p_out1_l, p_out1_r, p_in1_r, UV_KM04_DARK_STEEL, 0)

    # 3. Low Circular Brushed-Steel & Off-White Architectural Oculus Ring Canopy (Y = 3.52..3.95m <= 4.20m!)
    # Open center sky oculus (R_in=2.15m, R_out=4.35m) — crisp landmark silhouette from every roundabout approach!
    add_arc_ring_y_g(bm, 2.15, 4.35, 3.52, 3.95, 0.0, 360.0, 16, UV_TRANSIT_PERF_STEEL, UV_TRANSIT_WHITE_ALU, 4, 4)
    # Subtle cobalt accent trim band wrapping outer edge of the oculus ring (Y=3.64..3.82m)
    add_arc_ring_y_g(bm, 4.35, 4.42, 3.64, 3.82, 0.0, 360.0, 16, UV_TRANSIT_BLUE_ALU, UV_TRANSIT_BLUE_ALU, 4, 4)

    # 4. Central Stepped Geometric Granite & Brushed-Steel Prism Sculpture (Y = 1.34..3.25m, 0 political symbols!)
    oct_core = [(1.45 * math.cos(math.radians(22.5 + 45.0 * i)), -1.45 * math.sin(math.radians(22.5 + 45.0 * i))) for i in range(8)]
    add_extruded_poly_y_g(bm, oct_core, 1.34, 1.98, UV_KM04_CONCRETE_WALL, UV_KM04_DARK_STEEL, 0, 0, cap_bottom=False, cap_top=True, uv_tile_u=2.0)
    # 3 interlocking asymmetric minimalist brushed-steel architectural monolith bars (pure abstract civic geometry!)
    add_box_g(bm, (0.0, 2.62, 0.0), (0.72, 1.28, 0.72), UV_TRANSIT_PERF_STEEL, 4, uv_top=UV_TRANSIT_WHITE_ALU, skip_bottom=True)
    add_box_g(bm, (-0.54, 2.38, 0.22), (0.44, 0.80, 0.56), UV_KM04_OCHRE_STONE, 0, skip_bottom=True)
    add_box_g(bm, (0.54, 2.46, -0.22), (0.44, 0.96, 0.56), UV_KM04_DARK_STEEL, 0, skip_bottom=True)

    obj = bm_to_object("Hero_DauGiay_Roundabout_Island", bm, mats, smooth=False)
    tku.apply_bevel_weighted_normals(
        obj,
        width_m=0.024,
        angle_limit_deg=35.0,
        only_materials={"mat_dg_island_granite"},
        min_edge_len_m=0.75,
        max_edge_count=48,
    )
    tku.bake_vertex_ao_and_dirt(
        obj,
        dirt_height_m=0.72,
        dirt_min=0.60,
        ao_samples=16,
        ao_dist_m=2.00,
        ao_strength=0.40,
    )

    out_path = os.path.join(HEROES_DIR, "hero_daugiay_roundabout_island.glb")
    res = tku.export_toe3_glb([obj], out_path, tex_uri_map=TEX_URI_MAP)
    patch_glb_base_color_factors(
        out_path,
        {
            "mat_dg_island_granite":       [0.77, 0.75, 0.72, 1.0],
            "mat_dg_island_curb":          [0.76, 0.75, 0.72, 1.0],
            "mat_dg_island_olive_turf":    [0.31, 0.41, 0.21, 1.0],
            "mat_dg_island_trimmed_hedge": [0.22, 0.31, 0.16, 1.0],
            "mat_dg_island_brushed_steel": [0.76, 0.77, 0.78, 1.0],
        },
    )
    res["bytes"] = os.path.getsize(out_path)
    return res


# ===========================================================================
# 3. hero_daugiay_qcvn_gantry.glb (<= 1,800 tris, clear_W >= 24.4m, clear_H >= 6.50m!)
#    Full 6-lane galvanized steel QCVN 41:2019 highway gantry ahead of Nga Tu Dau Giay
#    - Twin galvanized 4-chord lattice legs at exact X = +/-12.60m (clear_W = 24.52m >= 24.40m)
#    - Clear vertical headroom >= 6.55m (>= 6.50m gate!)
#    - 3 crisp neutral QCVN highway directional boards on BOTH +Z & -Z sides (0 real brands!)
# ===========================================================================
def build_03_hero_daugiay_qcvn_gantry() -> dict:
    tku.clear_blender_scene()

    m_km05_signs = tku.make_external_pbr_mat(
        "mat_dg_gantry_qcvn_km05",
        albedo_path="vn_km05_signs_props_albedo.jpg",
        roughness=0.52,
        metallic=0.04,
        double_sided=False,
    )
    m_km02_signs = tku.make_external_pbr_mat(
        "mat_dg_gantry_qcvn_km02",
        albedo_path="vn_km02_signs_props_albedo.jpg",
        roughness=0.52,
        metallic=0.04,
        double_sided=False,
    )
    m_galv = tku.make_external_pbr_mat(
        "mat_dg_gantry_galv_truss",
        albedo_path="vn_bonnuoc_qcvn_signs_albedo.jpg",
        roughness=0.56,
        metallic=0.34,
        double_sided=False,
    )
    m_conc = tku.make_external_pbr_mat(
        "mat_dg_gantry_concrete",
        albedo_path="vn_bonnuoc_architectural_trim_albedo.jpg",
        roughness=0.86,
        metallic=0.0,
        double_sided=False,
    )
    mats = [m_km05_signs, m_km02_signs, m_galv, m_conc]
    bm = bmesh.new()

    # Exact leg center X = +/-12.60m -> pedestals W=0.76m (|X|>=12.22m -> clear_W = 24.44m >= 24.40m!)
    # Truss underside strictly Y = 6.62m & sign board underside strictly Y = 6.58m (>= 6.50m!)
    leg_x = 12.60
    y_bot_chord = 6.66
    y_top_chord = 7.82
    z_half = 0.50

    # --- A. Twin Beveled Concrete Plinths & Galvanized 4-Chord Lattice Portal Legs ---
    for sx in (-leg_x, leg_x):
        # Reinforced concrete pedestal (W=0.76m -> inner face |X|=12.22m, H=0.92m, D=1.18m)
        add_box_g(bm, (sx, 0.46, 0.0), (0.76, 0.92, 1.18), UV_TRIM_PLINTH, 3, uv_top=UV_TRIM_WHITE_CONC, skip_bottom=True)
        # Galvanized steel base plate
        add_box_g(bm, (sx, 0.96, 0.0), (0.68, 0.08, 1.10), UV_SIGN_GALV_STEEL, 2, skip_bottom=True)

        # 4 vertical steel chords (dx = +/-0.24m -> inner edge |X|>=12.26m!, dz = +/-0.42m)
        for dx in (-0.24, 0.24):
            for dz in (-0.42, 0.42):
                add_strut_g(bm, (sx + dx, 0.96, dz), (sx + dx, y_top_chord + 0.14, dz), 0.072, 4, UV_SIGN_GALV_STEEL, 2, cap_ends=True)

        # Horizontal battens & alternating diagonal X-bracing up each lattice leg
        n_tiers = 5
        for ti in range(n_tiers):
            ya = 1.15 + (y_bot_chord - 1.15) * (ti / float(n_tiers))
            yb = 1.15 + (y_bot_chord - 1.15) * ((ti + 1) / float(n_tiers))
            # Horizontal perimeter tie ring
            add_strut_g(bm, (sx - 0.24, yb, -0.42), (sx + 0.24, yb, -0.42), 0.038, 3, UV_SIGN_GALV_STEEL, 2)
            add_strut_g(bm, (sx - 0.24, yb,  0.42), (sx + 0.24, yb,  0.42), 0.038, 3, UV_SIGN_GALV_STEEL, 2)
            add_strut_g(bm, (sx - 0.24, yb, -0.42), (sx - 0.24, yb,  0.42), 0.038, 3, UV_SIGN_GALV_STEEL, 2)
            add_strut_g(bm, (sx + 0.24, yb, -0.42), (sx + 0.24, yb,  0.42), 0.038, 3, UV_SIGN_GALV_STEEL, 2)
            # Diagonal web struts on front/rear (+Z/-Z) and outer side
            add_strut_g(bm, (sx - 0.24, ya,  0.42), (sx + 0.24, yb,  0.42), 0.035, 3, UV_SIGN_GALV_STEEL, 2)
            add_strut_g(bm, (sx + 0.24, ya, -0.42), (sx - 0.24, yb, -0.42), 0.035, 3, UV_SIGN_GALV_STEEL, 2)
            add_strut_g(bm, (sx + (0.24 if sx > 0 else -0.24), ya, -0.42),
                        (sx + (0.24 if sx > 0 else -0.24), yb,  0.42), 0.035, 3, UV_SIGN_GALV_STEEL, 2)

    # --- B. Horizontal 4-Chord Galvanized Steel Space-Truss Box Girder (X in [-13.20..+13.20], Y=6.66..7.82m) ---
    for yc in (y_bot_chord, y_top_chord):
        for zc in (-z_half, z_half):
            add_strut_g(bm, (-13.20, yc, zc), (13.20, yc, zc), 0.088, 4, UV_SIGN_GALV_STEEL, 2, cap_ends=True)

    n_bays = 12
    for i in range(n_bays + 1):
        gx = -leg_x + (2.0 * leg_x) * (i / float(n_bays))
        add_strut_g(bm, (gx, y_bot_chord, -z_half), (gx, y_top_chord, -z_half), 0.044, 3, UV_SIGN_GALV_STEEL, 2)
        add_strut_g(bm, (gx, y_bot_chord,  z_half), (gx, y_top_chord,  z_half), 0.044, 3, UV_SIGN_GALV_STEEL, 2)
        add_strut_g(bm, (gx, y_top_chord, -z_half), (gx, y_top_chord,  z_half), 0.044, 3, UV_SIGN_GALV_STEEL, 2)
        add_strut_g(bm, (gx, y_bot_chord, -z_half), (gx, y_bot_chord,  z_half), 0.044, 3, UV_SIGN_GALV_STEEL, 2)
        if i < n_bays:
            gx_n = -leg_x + (2.0 * leg_x) * ((i + 1) / float(n_bays))
            if i % 2 == 0:
                add_strut_g(bm, (gx, y_bot_chord,  z_half), (gx_n, y_top_chord,  z_half), 0.042, 3, UV_SIGN_GALV_STEEL, 2)
                add_strut_g(bm, (gx, y_top_chord, -z_half), (gx_n, y_bot_chord, -z_half), 0.042, 3, UV_SIGN_GALV_STEEL, 2)
            else:
                add_strut_g(bm, (gx, y_top_chord,  z_half), (gx_n, y_bot_chord,  z_half), 0.042, 3, UV_SIGN_GALV_STEEL, 2)
                add_strut_g(bm, (gx, y_bot_chord, -z_half), (gx_n, y_top_chord, -z_half), 0.042, 3, UV_SIGN_GALV_STEEL, 2)

    # --- C. 3 Crisp Neutral QCVN 41:2019 Highway Sign Panels on BOTH +Z and -Z Sides (Y = 6.58..8.70m!) ---
    # Front (+Z = +0.62m) & Rear (-Z = -0.62m) boards strictly clear >= 6.58m (> 6.50m gate!)
    # (cx, width, height, front_mat, front_uv, back_mat, back_uv)
    sign_specs = [
        (-7.50, 6.40, 2.02, 0, UV_SIGN_KM05_QL1A_BLUE,  0, UV_SIGN_KM05_LANE_GREEN),
        ( 0.00, 6.80, 2.12, 0, UV_SIGN_KM05_DAUGIAY,    0, UV_SIGN_KM05_DAUGIAY),
        ( 7.50, 6.40, 2.02, 1, UV_SIGN_KM02_LANE_BLUE,  0, UV_SIGN_KM05_QL1A_BLUE),
    ]
    for scx, sw, sh, f_mat, f_uv, b_mat, b_uv in sign_specs:
        sy_bot = 6.58
        sy_top = sy_bot + sh
        sy_c = 0.5 * (sy_bot + sy_top)
        # Front (+Z) galvanized backing frame + crisp sign face
        add_box_g(bm, (scx, sy_c, 0.58), (sw + 0.10, sh + 0.10, 0.09), UV_SIGN_GALV_STEEL, 2, skip_front=True)
        add_quad_g(bm, (scx - 0.5 * sw, sy_bot, 0.635), (scx + 0.5 * sw, sy_bot, 0.635),
                   (scx + 0.5 * sw, sy_top, 0.635), (scx - 0.5 * sw, sy_top, 0.635), f_uv, f_mat)
        # Rear (-Z) galvanized backing frame + crisp sign face (both directions readable!)
        add_box_g(bm, (scx, sy_c, -0.58), (sw + 0.10, sh + 0.10, 0.09), UV_SIGN_GALV_STEEL, 2, skip_back=True)
        add_quad_g(bm, (scx + 0.5 * sw, sy_bot, -0.635), (scx - 0.5 * sw, sy_bot, -0.635),
                   (scx - 0.5 * sw, sy_top, -0.635), (scx + 0.5 * sw, sy_top, -0.635), b_uv, b_mat)
        # Vertical mounting rails tying upper sign half firmly to top truss chord
        for rx in (scx - 0.34 * sw, scx + 0.34 * sw):
            add_strut_g(bm, (rx, y_top_chord, 0.50), (rx, sy_top - 0.12, 0.54), 0.048, 4, UV_SIGN_GALV_STEEL, 2)
            add_strut_g(bm, (rx, y_top_chord, -0.50), (rx, sy_top - 0.12, -0.54), 0.048, 4, UV_SIGN_GALV_STEEL, 2)

    # Overhead highway traffic monitoring camera mast & sign-floodlight arms atop truss
    for lx_arm in (-7.50, 0.00, 7.50):
        add_strut_g(bm, (lx_arm, 8.70, 0.45), (lx_arm, 8.95, 1.30), 0.040, 4, UV_SIGN_GALV_STEEL, 2)
        add_box_g(bm, (lx_arm, 8.92, 1.32), (0.56, 0.12, 0.24), UV_TRIM_WHITE_CONC, 3)

    obj = bm_to_object("Hero_DauGiay_QCVN_Gantry", bm, mats, smooth=False)
    tku.apply_bevel_weighted_normals(
        obj,
        width_m=0.024,
        angle_limit_deg=35.0,
        only_materials={"mat_dg_gantry_concrete"},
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
        preserve_white_materials={"mat_dg_gantry_qcvn_km05", "mat_dg_gantry_qcvn_km02"},
    )

    out_path = os.path.join(HEROES_DIR, "hero_daugiay_qcvn_gantry.glb")
    res = tku.export_toe3_glb([obj], out_path, tex_uri_map=TEX_URI_MAP)
    patch_glb_base_color_factors(
        out_path,
        {
            "mat_dg_gantry_qcvn_km05":  [0.64, 0.64, 0.62, 1.0],
            "mat_dg_gantry_qcvn_km02":  [0.64, 0.64, 0.62, 1.0],
            "mat_dg_gantry_galv_truss": [0.76, 0.77, 0.78, 1.0],
            "mat_dg_gantry_concrete":   [0.76, 0.75, 0.72, 1.0],
        },
    )
    res["bytes"] = os.path.getsize(out_path)
    return res


# ===========================================================================
# 4. hero_tram_dung_dau_giay.glb (<= 3,200 tris, W=23.2m, D=23.0m, H=8.40m)
#    Neutral Vietnamese Highway Coach Rest Stop + Wide Drive-Through Coach Bay (LIVE RestBayTrigger!)
#    - West/Roadside Shaded Drive-Through Coach Canopy: X in [-5.40..+5.40], Z in [-9.00..+9.00]
#      clear_W >= 10.20m (X in [-5.10..+5.10] 100% open!), clear_H = 5.52m (>= 5.45m gate!)
#      Outer columns strictly at X = -5.40m, Z in {-7.20, 0.00, +7.20m}
#    - East 2-Story Neutral Highway Rest Stop Building: X in [+5.40..+17.40], Z in [-11.50..+11.50], H=8.40m
#      Warm sandstone/cream stucco, deep 15cm 3D recessed reflective teal glass (roughness=0.09)
#      on ALL 4 FACADES (+Z, -Z, -X, +X — ZERO blank walls!), sloped terracotta clay-tile hipped roof!
#    - STRICTLY ZERO REAL BRANDS, ZERO FLAGS/STARS!
# ===========================================================================
def build_04_hero_tram_dung_dau_giay() -> dict:
    tku.clear_blender_scene()

    m_stucco = tku.make_external_pbr_mat(
        "mat_rest_dg_stucco",
        albedo_path="vn_bonnuoc_architectural_trim_albedo.jpg",
        roughness=0.86,
        metallic=0.0,
        double_sided=False,
    )
    m_stone = tku.make_external_pbr_mat(
        "mat_rest_dg_sandstone",
        albedo_path="vn_km04_bridge_river_albedo.jpg",
        normal_path="vn_km04_bridge_river_normal.png",
        orm_path="vn_km04_bridge_river_orm.png",
        roughness=0.82,
        metallic=0.0,
        double_sided=False,
        normal_strength=0.85,
    )
    m_roof_tile = tku.make_external_pbr_mat(
        "mat_rest_dg_terracotta_roof",
        albedo_path="vn_materials_roof_albedo.jpg",
        normal_path="vn_materials_roof_normal.png",
        orm_path="vn_materials_roof_orm.png",
        roughness=0.80,
        metallic=0.06,
        double_sided=False,
        normal_strength=0.95,
    )
    m_glass = tku.make_reflective_glass_mat(
        "mat_rest_dg_teal_glass",
        tint=(0.08, 0.21, 0.27, 1.0),
        roughness=0.09,
        metallic=0.18,
    )
    mats = [m_stucco, m_stone, m_roof_tile, m_glass]
    bm = bmesh.new()

    # --- A. West Drive-Through Shaded Coach Bay (X in [-5.40..+5.40], Z in [-9.00..+9.00]) ---
    # Flush reinforced concrete coach pad (Y = 0.00..0.04m <= 0.045m so coach drives straight through!)
    add_box_g(bm, (-0.10, 0.02, 0.0), (11.40, 0.04, 18.80), UV_ROOF_CONCRETE, 2, skip_bottom=True)

    # 3 Outer Canopy Columns strictly at X = -5.40m, Z in {-7.20, 0.00, +7.20m}
    # Width = 0.56m -> inner edge at X = -5.12m (leaving X in [-5.10..+5.10] = 10.20m+ 100% open!)
    for cz in (-7.20, 0.00, 7.20):
        # Chamfered sandstone base plinth (W=0.56m, H=0.98m)
        add_box_g(bm, (-5.40, 0.49, cz), (0.56, 0.98, 0.56), UV_KM04_OCHRE_STONE, 1, skip_bottom=True)
        # Matte cream column shaft + dark steel structural sleeve (W=0.44m, Y=0.98..5.52m)
        add_box_g(bm, (-5.40, 3.25, cz), (0.44, 4.54, 0.44), UV_TRIM_WHITE_CONC, 0, skip_bottom=True)
        # Beveled concrete capital at Y = 5.52..5.72m (strictly >= 5.52m!)
        add_box_g(bm, (-5.40, 5.62, cz), (0.64, 0.20, 0.64), UV_KM04_OCHRE_STONE, 1)

    # Overhead Coach Bay Canopy (X in [-5.75..+5.50], Z in [-9.05..+9.05], soffit strictly Y = 5.52m >= 5.45m!)
    # Structural canopy fascia box (Y=5.52..6.22m, skip_top -> terracotta sloped skirt + concrete roof deck above!)
    add_box_g(
        bm, (-0.125, 5.87, 0.0), (11.25, 0.70, 18.10),
        UV_TRIM_CREAM_STUCCO, 0, uv_side=UV_TRIM_CREAM_STUCCO,
        uv_bottom=UV_TRIM_FLUTED_SILVER, skip_top=True,
    )
    # Architectural cobalt-teal accent stripe wrapping outer fascia (-X, +Z, -Z) cleanly
    add_box_g(bm, (-5.77, 5.90, 0.0), (0.06, 0.16, 18.12), UV_TRIM_BLUE_STRIPE, 0, skip_right=True)
    add_box_g(bm, (-0.125, 5.90, 9.07), (11.25, 0.16, 0.06), UV_TRIM_BLUE_STRIPE, 0, skip_back=True)
    add_box_g(bm, (-0.125, 5.90, -9.07), (11.25, 0.16, 0.06), UV_TRIM_BLUE_STRIPE, 0, skip_front=True)
    # Sloped terracotta clay-tile perimeter awning roof crowning the coach canopy (Y=6.22..6.76m!)
    cx0, cx1 = -5.85, 5.50
    cz0, cz1 = -9.15, 9.15
    tx0, tx1 = -4.90, 5.45
    tz0, tz1 = -8.25, 8.25
    add_quad_g(bm, (cx0, 6.22, cz0), (cx0, 6.22, cz1), (tx0, 6.76, tz1), (tx0, 6.76, tz0), UV_ROOF_CLAY_TILE, 2)
    add_quad_g(bm, (cx0, 6.22, cz1), (cx1, 6.22, cz1), (tx1, 6.76, tz1), (tx0, 6.76, tz1), UV_ROOF_CLAY_TILE, 2)
    add_quad_g(bm, (cx1, 6.22, cz0), (cx0, 6.22, cz0), (tx0, 6.76, tz0), (tx1, 6.76, tz0), UV_ROOF_CLAY_TILE, 2)
    add_quad_g(bm, (tx0, 6.76, tz1), (tx1, 6.76, tz1), (tx1, 6.76, tz0), (tx0, 6.76, tz0), UV_ROOF_ZINC_CORR, 2)

    # --- B. Attached 2-Story Neutral Vietnamese Highway Rest Stop Building (X:+5.40..+17.40, Z:-11.50..+11.50, H=8.40m) ---
    bx0, bx1 = 5.40, 17.40
    bz0, bz1 = -11.50, 11.50
    bcx, bcz = 0.5 * (bx0 + bx1), 0.5 * (bz0 + bz1)  # (11.40, 0.0)
    bw, bd = bx1 - bx0, bz1 - bz0                    # (12.00, 23.00)

    # Stepped granite foundation plinth (Y = 0.00..0.38m)
    add_box_g(bm, (bcx, 0.19, bcz), (bw, 0.38, bd), UV_TRIM_PLINTH, 0, skip_bottom=True)

    # Recessed structural interior core box (inset 0.22m on all 4 facades -> zero Z-fighting with 15cm recessed cutouts!)
    add_box_g(bm, (bcx + 0.55, 3.55, bcz), (bw - 1.54, 6.34, bd - 0.44), UV_TRIM_CREAM_STUCCO, 0, skip_bottom=True, skip_top=True)

    # 1. WEST COACH-BAY FACADE (-X = +5.40m -> 1F Covered Walkway + Colonnade + 2-Tier Recessed Glazed Lounge!)
    # Ground-floor shaded passenger boarding walkway (X = +5.40..+6.80m, Y=0.00..3.60m) with colonnade piers along X=+5.62m
    # Note: piers sit at X in [+5.40..+5.84m] (strictly >= +5.40m -> coach bay X in [-5.10..+5.10] 100% open!)
    for pz in (-11.15, -7.20, -3.60, 0.00, 3.60, 7.20, 11.15):
        add_box_g(bm, (5.64, 0.52, pz), (0.48, 0.28, 0.52), UV_KM04_OCHRE_STONE, 1, skip_bottom=True)
        add_box_g(bm, (5.64, 2.13, pz), (0.40, 2.94, 0.40), UV_TRIM_WHITE_CONC, 0, skip_bottom=True)
    # Recessed 1F Café/Lounge Glazed Storefront Wall set back at X = +6.80m (depth 1.40m covered arcade!)
    add_box_g(bm, (6.88, 0.50, bcz), (0.16, 0.24, bd - 0.32), UV_TRIM_PLINTH, 0, skip_right=True)
    add_box_g(bm, (6.88, 3.44, bcz), (0.16, 0.48, bd - 0.32), UV_TRIM_WHITE_CONC, 0, skip_right=True)
    # Solid pier strips between 4 wide 1F recessed teal-glass café/lounge storefront bays
    for pz0, pz1 in ((-11.34, -9.00), (-5.20, -4.10), (-0.40, 0.40), (4.10, 5.20), (9.00, 11.34)):
        add_box_g(bm, (6.88, 1.91, 0.5 * (pz0 + pz1)), (0.16, 2.58, pz1 - pz0), UV_TRIM_CREAM_STUCCO, 0, skip_right=True, skip_top=True, skip_bottom=True)
    for wz, ww in ((-7.10, 3.80), (-2.25, 3.70), (2.25, 3.70), (7.10, 3.80)):
        tku.build_recessed_window_cutout(
            bm, center_g=(6.80, 1.91, wz), width_m=ww, height_m=2.58, depth_m=0.15, facing="-X",
            mat_wall_idx=0, mat_frame_idx=2, mat_glass_idx=3,
            uv_jamb=UV_TRIM_WHITE_CONC, uv_frame=UV_ROOF_DARK_STEEL, uv_sill=UV_TRIM_PLINTH,
            mullions=2, frame_proud_m=0.045, sill_overhang_m=0.05, add_lintel_hood=False, add_outer_frame_bars=False,
        )
    # Covered arcade ceiling slab over walkway (X = +5.40..+6.95m, Y = 3.60..3.86m)
    add_box_g(bm, (6.18, 3.73, bcz), (1.56, 0.26, bd), UV_TRIM_WHITE_CONC, 0, uv_bottom=UV_TRIM_FLUTED_SILVER)

    # 2F WEST FACADE (-X = +5.40m, Y = 3.86..6.76m):
    # Cleanly puts 4 recessed mezzanine teal-glass bays (Y=4.05..5.35m) BELOW the Y=5.52m coach canopy soffit!
    # Zero canopy-through-window intersection!
    add_box_g(bm, (5.48, 3.955, bcz), (0.16, 0.19, bd), UV_KM04_OCHRE_STONE, 1, skip_right=True)
    add_box_g(bm, (5.48, 6.055, bcz), (0.16, 1.41, bd), UV_TRIM_CREAM_STUCCO, 0, skip_right=True)
    for pz0, pz1 in ((-11.50, -9.20), (-5.20, -4.10), (-0.40, 0.40), (4.10, 5.20), (9.20, 11.50)):
        add_box_g(bm, (5.48, 4.70, 0.5 * (pz0 + pz1)), (0.16, 1.30, pz1 - pz0), UV_TRIM_CREAM_STUCCO, 0, skip_right=True, skip_top=True, skip_bottom=True)
    for wz, ww in ((-7.20, 4.00), (-2.25, 3.70), (2.25, 3.70), (7.20, 4.00)):
        tku.build_recessed_window_cutout(
            bm, center_g=(bx0, 4.70, wz), width_m=ww, height_m=1.30, depth_m=0.15, facing="-X",
            mat_wall_idx=0, mat_frame_idx=2, mat_glass_idx=3,
            uv_jamb=UV_TRIM_WHITE_CONC, uv_frame=UV_ROOF_DARK_STEEL, uv_sill=UV_KM04_OCHRE_STONE,
            mullions=2, frame_proud_m=0.045, sill_overhang_m=0.05, add_lintel_hood=False, add_outer_frame_bars=False,
        )

    # 2. EAST REAR FACADE (+X = +17.40m): 100% Finished 2-Story Elevation with 3D Recessed Teal Glass!
    add_box_g(bm, (bx1 - 0.08, 0.80, bcz), (0.16, 0.84, bd), UV_KM04_OCHRE_STONE, 1, skip_left=True)
    add_box_g(bm, (bx1 - 0.08, 3.65, bcz), (0.16, 0.86, bd), UV_TRIM_WHITE_CONC, 0, skip_left=True)
    add_box_g(bm, (bx1 - 0.08, 6.40, bcz), (0.16, 0.72, bd), UV_TRIM_WHITE_CONC, 0, skip_left=True)
    for (wy0, wy1) in ((1.22, 3.22), (4.08, 6.04)):
        wyc, wh = 0.5 * (wy0 + wy1), wy1 - wy0
        for pz0, pz1 in ((-11.50, -9.30), (-5.50, -4.10), (-0.40, 0.40), (4.10, 5.50), (9.30, 11.50)):
            add_box_g(bm, (bx1 - 0.08, wyc, 0.5 * (pz0 + pz1)), (0.16, wh, pz1 - pz0), UV_TRIM_CREAM_STUCCO, 0, skip_left=True, skip_top=True, skip_bottom=True)
        for wz, ww in ((-7.40, 3.80), (-2.25, 3.70), (2.25, 3.70), (7.40, 3.80)):
            tku.build_recessed_window_cutout(
                bm, center_g=(bx1, wyc, wz), width_m=ww, height_m=wh, depth_m=0.15, facing="+X",
                mat_wall_idx=0, mat_frame_idx=2, mat_glass_idx=3,
                uv_jamb=UV_TRIM_WHITE_CONC, uv_frame=UV_ROOF_DARK_STEEL, uv_sill=UV_KM04_OCHRE_STONE,
                mullions=2, frame_proud_m=0.045, sill_overhang_m=0.06, add_lintel_hood=False, add_outer_frame_bars=False,
            )

    # 3. NORTH (+Z = +11.50m) & SOUTH (-Z = -11.50m) END FACADES: 100% Finished w/ 3D Recessed Teal Glass!
    for sgn, z_face, facing_str in ((1.0, bz1, "+Z"), (-1.0, bz0, "-Z")):
        zc_w = z_face - sgn * 0.08
        sk_f = (sgn < 0.0)
        sk_b = (sgn > 0.0)
        # 1F closed wing only spans X in [+6.80..+17.40m] (walkway open at X in [+5.40..+6.80m]!)
        add_box_g(bm, (12.10, 0.80, zc_w), (10.60, 0.84, 0.16), UV_KM04_OCHRE_STONE, 1, skip_front=sk_f, skip_back=sk_b)
        add_box_g(bm, (bcx, 3.65, zc_w), (bw, 0.86, 0.16), UV_TRIM_WHITE_CONC, 0, skip_front=sk_f, skip_back=sk_b)
        add_box_g(bm, (bcx, 6.40, zc_w), (bw, 0.72, 0.16), UV_TRIM_WHITE_CONC, 0, skip_front=sk_f, skip_back=sk_b)
        # 1F recessed window bays (X in [+6.80..+17.40m])
        for px0, px1 in ((6.80, 8.10), (11.50, 12.70), (16.10, 17.40)):
            add_box_g(bm, (0.5 * (px0 + px1), 2.22, zc_w), (px1 - px0, 2.00, 0.16), UV_TRIM_CREAM_STUCCO, 0, skip_front=sk_f, skip_back=sk_b, skip_top=True, skip_bottom=True)
        for wx in (9.80, 14.40):
            tku.build_recessed_window_cutout(
                bm, center_g=(wx, 2.22, z_face), width_m=3.40, height_m=2.00, depth_m=0.15, facing=facing_str,
                mat_wall_idx=0, mat_frame_idx=2, mat_glass_idx=3,
                uv_jamb=UV_TRIM_WHITE_CONC, uv_frame=UV_ROOF_DARK_STEEL, uv_sill=UV_KM04_OCHRE_STONE,
                mullions=2, frame_proud_m=0.045, sill_overhang_m=0.06, add_lintel_hood=False, add_outer_frame_bars=False,
            )
        # 2F recessed window bays across full width X in [+5.40..+17.40m]
        for px0, px1 in ((5.40, 7.20), (10.80, 12.00), (15.60, 17.40)):
            add_box_g(bm, (0.5 * (px0 + px1), 5.06, zc_w), (px1 - px0, 1.96, 0.16), UV_TRIM_CREAM_STUCCO, 0, skip_front=sk_f, skip_back=sk_b, skip_top=True, skip_bottom=True)
        for wx in (9.00, 13.80):
            tku.build_recessed_window_cutout(
                bm, center_g=(wx, 5.06, z_face), width_m=3.60, height_m=1.96, depth_m=0.15, facing=facing_str,
                mat_wall_idx=0, mat_frame_idx=2, mat_glass_idx=3,
                uv_jamb=UV_TRIM_WHITE_CONC, uv_frame=UV_ROOF_DARK_STEEL, uv_sill=UV_KM04_OCHRE_STONE,
                mullions=2, frame_proud_m=0.045, sill_overhang_m=0.06, add_lintel_hood=False, add_outer_frame_bars=False,
            )

    # 4. Architectural Corner Sandstone Pilasters & Eave Cornice Band (proud +0.04m -> crisp bevels, zero Z-fighting!)
    for px in (bx0 + 0.18, bx1 - 0.18):
        for pz in (bz0 + 0.18, bz1 - 0.18):
            add_box_g(bm, (px, 5.28, pz), (0.44, 3.00, 0.44), UV_KM04_OCHRE_STONE, 1)
    # Beveled cornice band directly supporting the overhanging hipped terracotta roof (Y=6.72..6.94m)
    add_box_g(bm, (bcx, 6.83, bcz), (bw + 0.48, 0.22, bd + 0.48), UV_TRIM_WHITE_CONC, 0, skip_top=True)

    # 5. Authentic Sloped Vietnamese Terracotta Clay-Tile Hipped Roof (Y = 6.90..8.40m!)
    ex0, ex1 = bx0 - 0.60, bx1 + 0.60   # +4.80 .. +18.00 (0.60m tropical eave overhang!)
    ez0, ez1 = bz0 - 0.60, bz1 + 0.60   # -12.10 .. +12.10
    rx_mid = bcx                        # ridge centered at X = +11.40m
    rz0, rz1 = -6.20, 6.20              # hipped ridge length = 12.40m along Z
    y_eave, y_ridge = 6.90, 8.38
    # Underside eave soffit ring closing overhang cleanly
    add_quad_g(bm, (ex0, y_eave, ez0), (ex1, y_eave, ez0), (ex1, y_eave, ez1), (ex0, y_eave, ez1), UV_TRIM_WHITE_CONC, 0)
    # 4 sloped terracotta clay-tile hipped faces (outward normals!)
    # West slope (-X)
    add_quad_g(bm, (ex0, y_eave, ez0), (ex0, y_eave, ez1), (rx_mid, y_ridge, rz1), (rx_mid, y_ridge, rz0), UV_ROOF_CLAY_TILE, 2)
    # East slope (+X)
    add_quad_g(bm, (ex1, y_eave, ez1), (ex1, y_eave, ez0), (rx_mid, y_ridge, rz0), (rx_mid, y_ridge, rz1), UV_ROOF_CLAY_TILE, 2)
    # North hipped triangle (+Z)
    add_tri_g(bm, (ex0, y_eave, ez1), (ex1, y_eave, ez1), (rx_mid, y_ridge, rz1), UV_ROOF_CLAY_TILE, 2)
    # South hipped triangle (-Z)
    add_tri_g(bm, (ex1, y_eave, ez0), (ex0, y_eave, ez0), (rx_mid, y_ridge, rz0), UV_ROOF_CLAY_TILE, 2)
    # Terracotta ridge cap beam & 4 hip ridge caps for crisp roofline silhouette (Y_max = 8.42m)
    add_box_g(bm, (rx_mid, y_ridge + 0.02, 0.0), (0.34, 0.14, rz1 - rz0 + 0.24), UV_KM04_OCHRE_STONE, 1)
    for hx_e, hz_e, hz_r in ((ex0, ez1, rz1), (ex1, ez1, rz1), (ex0, ez0, rz0), (ex1, ez0, rz0)):
        add_strut_g(bm, (hx_e, y_eave + 0.04, hz_e), (rx_mid, y_ridge + 0.02, hz_r), 0.085, 4, UV_KM04_OCHRE_STONE, 1)

    obj = bm_to_object("Hero_TramDung_DauGiay", bm, mats, smooth=False)
    tku.apply_bevel_weighted_normals(
        obj,
        width_m=0.024,
        angle_limit_deg=35.0,
        only_materials={"mat_rest_dg_stucco", "mat_rest_dg_sandstone"},
        min_edge_len_m=0.65,
        max_edge_count=56,
    )
    tku.bake_vertex_ao_and_dirt(
        obj,
        dirt_height_m=0.85,
        dirt_min=0.58,
        ao_samples=16,
        ao_dist_m=2.20,
        ao_strength=0.42,
        preserve_white_materials={"mat_rest_dg_teal_glass"},
    )

    out_path = os.path.join(HEROES_DIR, "hero_tram_dung_dau_giay.glb")
    res = tku.export_toe3_glb([obj], out_path, tex_uri_map=TEX_URI_MAP)
    patch_glb_base_color_factors(
        out_path,
        {
            "mat_rest_dg_stucco":          [0.78, 0.76, 0.72, 1.0],
            "mat_rest_dg_sandstone":       [0.78, 0.74, 0.68, 1.0],
            "mat_rest_dg_terracotta_roof": [0.76, 0.70, 0.66, 1.0],
        },
    )
    res["bytes"] = os.path.getsize(out_path)
    return res


# ===========================================================================
# BUILD ALL 4 GLBs + DAYLIGHT CYCLES QA CONTACT SHEET
# Output strictly under _staging/world_vn_qa/km05_bot_daugiay_heroes_qa.png!
# ===========================================================================
def build_all_4_seg02b_km05_glbs() -> list:
    builders = [
        build_01_hero_bot_trangbom_plaza,
        build_02_hero_daugiay_roundabout_island,
        build_03_hero_daugiay_qcvn_gantry,
        build_04_hero_tram_dung_dau_giay,
    ]
    print("=== BUILDING ALL 4 v0.2.13 seg_02b_km05 (BOT TRANG BOM & DAU GIAY) REV 6.1/6.2 HERO GLBs (+0 PBRs) ===")
    results = [fn() for fn in builders]
    tku.clear_blender_scene()

    tot_tris = sum(r["tris"] for r in results)
    tot_kb = sum(r["bytes"] for r in results) / 1024.0
    print(f"=== COMPLETE: {len(results)}/4 HERO GLBs | Total Tris={tot_tris:,d} | GLB Disk={tot_kb:.1f} KB ===")
    for r in results:
        ax, ay, az = r["aabb"]["x"], r["aabb"]["y"], r["aabb"]["z"]
        c0 = r["color_0_luma"]
        print(
            f"  {os.path.basename(r['path']):38s} | W={ax[1]-ax[0]:5.2f}m H={ay[1]-ay[0]:5.2f}m "
            f"D={az[1]-az[0]:5.2f}m | minY={ay[0]:+.3f} maxY={ay[1]:5.2f} | tris={r['tris']:4d} | "
            f"{r['bytes']/1024:5.1f} KB | AO=[{c0['min']:.2f}..{c0['max']:.2f} d={c0['span']:.2f}]"
        )
    return results


def render_qa_contact_sheet() -> str:
    """Import ALL 4 exported GLBs into a crisp daylight Cycles diorama & render 1600x900 QA PNG."""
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

    world = bpy.data.worlds.new("QA_Seg02b_Km05_Daylight")
    scene.world = world
    world.use_nodes = True
    nt = world.node_tree
    nt.nodes.clear()
    bg = nt.nodes.new("ShaderNodeBackground")
    bg.inputs["Color"].default_value = (0.45, 0.70, 0.96, 1.0)
    bg.inputs["Strength"].default_value = 0.82
    out = nt.nodes.new("ShaderNodeOutputWorld")
    nt.links.new(bg.outputs["Background"], out.inputs["Surface"])

    sun_d = bpy.data.lights.new("QA_Sun", type="SUN")
    sun_d.energy = 3.9
    sun_d.angle = math.radians(1.5)
    sun_d.color = (1.0, 0.96, 0.90)
    sun_o = bpy.data.objects.new("QA_Sun", sun_d)
    bpy.context.collection.objects.link(sun_o)
    sun_o.rotation_euler = (math.radians(44.0), math.radians(16.0), math.radians(-32.0))

    bpy.ops.mesh.primitive_plane_add(size=500.0, location=(0.0, 0.0, -0.005))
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

    # Clean 2x2 diorama framing ALL 4 Stage-13 Hero GLBs unoccluded at crisp 3/4 daylight angles:
    # Front-Left: BOT Trang Bom Plaza (showing ETC approach gantry + 4 drive-through lanes + red/white kiosks + vaulted canopy)
    import_glb("heroes/hero_bot_trangbom_plaza.glb", (-18.5, 0.0, 23.5), rot_y_deg=18.0)
    # Front-Right: Tram Dung Dau Giay (showing shaded 10.2m coach bay + 2F recessed teal-glass lounge + terracotta hipped roof)
    import_glb("heroes/hero_tram_dung_dau_giay.glb", (19.5, 0.0, 23.0), rot_y_deg=-34.0)
    # Rear-Left: Dau Giay 6-Lane QCVN Highway Gantry (showing crisp blue/green directional boards!)
    import_glb("heroes/hero_daugiay_qcvn_gantry.glb", (-19.0, 0.0, -18.0), rot_y_deg=12.0)
    # Rear-Right: Dau Giay Roundabout Island (R=15.5m, Y_max=3.95m showing concentric planters + low oculus pavilion!)
    import_glb("heroes/hero_daugiay_roundabout_island.glb", (20.5, 0.0, -24.0), rot_y_deg=-15.0)

    cd = bpy.data.cameras.new("QA_Cam")
    cd.lens = 27.0
    cd.clip_end = 650.0
    cam = bpy.data.objects.new("QA_Cam", cd)
    bpy.context.collection.objects.link(cam)
    cam.location = tku.g2b(0.5, 28.0, 88.0)
    target = tku.g2b(1.0, 4.5, 1.0)
    cam.rotation_euler = (target - cam.location).to_track_quat("-Z", "Y").to_euler()
    scene.camera = cam

    out_p = os.path.join(QA_DIR, "km05_bot_daugiay_heroes_qa.png")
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
    build_all_4_seg02b_km05_glbs()
    if "--qa-renders" in args:
        render_qa_contact_sheet()


if __name__ == "__main__":
    main()
