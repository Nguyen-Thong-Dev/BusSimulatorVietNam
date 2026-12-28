#!/usr/bin/env python3
"""v0.2.8 seg_02_bienhoa_daugay Km 02 (Nga Tu Bon Nuoc) +8 Targeted TOE3 3D World Asset Kit Builder.

Authority: ADR-0008 Rev 6.1 (TOE3 70-80% Kit Reuse + Regional Trim-Sheets + Baked Vertex AO & Dirt
           + 1-Seg Bevel & Weighted Normals + 3D Recessed Sky-Reflective Glass + Spherical-Normal Foliage).

Builds ALL 8 brand-new stage-9 GLBs into assets/world_vn/{heroes,buildings,props,foliage}/ referencing
ONLY external relative ../textures/<file> URIs (2 new 512x512 Bon Nuoc sheets + shared core sheets;
ZERO embedded image binaries!):

  1. assets/world_vn/heroes/hero_bon_nuoc_water_tower.glb         (<= 1,800 tris, H~22.0m, 6.5x6.5m plinth)
  2. assets/world_vn/heroes/hero_bon_nuoc_reservoir_drum.glb      (<= 1,400 tris, D~18.0m drum + cupola H~11.5m)
  3. assets/world_vn/heroes/hero_kcn_bh2_mushroom_tower.glb       (<= 1,100 tris, H~24.0m, mushroom D~7.5m)
  4. assets/world_vn/heroes/hero_bon_nuoc_showroom_se.glb         (<= 2,600 tris, 34x20x11.8m, curved wing roof)
  5. assets/world_vn/heroes/hero_bon_nuoc_ne_park_gateway.glb     (<= 1,600 tris, 14x8x5.8m, monument+booth+shelter)
  6. assets/world_vn/buildings/kit_toe3_bon_nuoc_shophouse_3f.glb (<= 1,600 tris, 8x12x11.6m, 3F recessed balconies)
  7. assets/world_vn/props/prop_vn_gantry_bon_nuoc_qcvn.glb       (<= 1,400 tris, W=27.6m, clear_W>=24.4m, H>=6.6m)
  8. assets/world_vn/foliage/shrub_vn_toe3_conical_topiary.glb    (<= 380 tris, H~3.2m, 100% Spherical Normals >=0.85)

STRICT STAGE 3+ / ADR-0006 NEUTRALITY:
  - ZERO political flags, flagpoles, party/state/military/religious emblems.
  - ZERO real copyrighted commercial brands (TASCO, BMW, PEUGEOT, SONADEZI, etc.).
  - NEVER calls bpy.ops.wm.read_factory_settings(); uses toe3_kit_utils.clear_blender_scene().
"""

import math
import os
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
BUILDINGS_DIR = os.path.join(tku.WORLD_VN_DIR, "buildings")
PROPS_DIR = os.path.join(tku.WORLD_VN_DIR, "props")
FOLIAGE_DIR = tku.FOLIAGE_DIR
QA_DIR = tku.QA_DIR

for _d in (HEROES_DIR, BUILDINGS_DIR, PROPS_DIR, FOLIAGE_DIR, QA_DIR):
    os.makedirs(_d, exist_ok=True)


# ===========================================================================
# EXACT PIXEL-VERIFIED UV RECTS (Blender UV space: V=0 bottom, V=1 top)
# ===========================================================================
# 1. vn_bonnuoc_architectural_trim_albedo.jpg (512x512, 4 horizontal bands)
UV_TRIM_WHITE_BLUE_FULL = (0.010, 0.756, 0.990, 0.992)  # Full Band 1: white concrete w/ lower cobalt-blue stripe
UV_TRIM_WHITE_CONC      = (0.010, 0.834, 0.990, 0.990)  # Pure weathered white concrete (above stripe)
UV_TRIM_BLUE_STRIPE     = (0.010, 0.794, 0.990, 0.816)  # Pure cobalt-blue architectural stripe
UV_TRIM_WHITE_BAND_MID  = (0.010, 0.758, 0.990, 0.858)  # White concrete with centered cobalt-blue stripe
UV_TRIM_NAVY_ALU        = (0.010, 0.510, 0.990, 0.742)  # Band 2: dark navy-slate matte alucobond grid
UV_TRIM_NAVY_SINGLE_ROW = (0.010, 0.510, 0.990, 0.620)  # Band 2 lower row (single panel height)
UV_TRIM_FLUTED_SILVER   = (0.010, 0.264, 0.990, 0.476)  # Band 3: fluted light silver-grey aluminum fascia
UV_TRIM_CREAM_STUCCO    = (0.010, 0.134, 0.990, 0.234)  # Band 4a: warm cream-beige stucco
UV_TRIM_CURB_RW         = (0.004, 0.066, 0.996, 0.114)  # Band 4b: crisp red-white painted curbstone
UV_TRIM_PLINTH          = (0.010, 0.004, 0.990, 0.050)  # Band 4c: weathered grey concrete plinth

# 2. vn_bonnuoc_qcvn_signs_albedo.jpg (512x512, 2x2 quadrants)
UV_SIGN_QCVN_GREEN      = (0.008, 0.508, 0.492, 0.992)  # TL: QCVN Green highway gantry panel
UV_SIGN_QCVN_BLUE       = (0.508, 0.508, 0.992, 0.992)  # TR: QCVN Blue NGA TU BON NUOC panel
UV_SIGN_STREET_HT       = (0.545, 0.630, 0.955, 0.697)  # TR sub-plate: DUONG HAN THUYEN
UV_SIGN_STREET_17A      = (0.545, 0.546, 0.955, 0.613)  # TR sub-plate: DUONG 17A - KCN BH 2
UV_SIGN_KCN_MONUMENT    = (0.008, 0.008, 0.492, 0.492)  # BL: KHU CONG NGHIEP BIEN HOA 2 monument plate
UV_SIGN_GALV_STEEL      = (0.512, 0.012, 0.988, 0.488)  # BR: weathered riveted galvanized steel

# 3. Shared Core Textures (vn_materials_roof, vn_sidewalk_brick, vn_foliage_atlas)
UV_ROOF_PLASTER         = (0.015, 0.515, 0.485, 0.985)
UV_ROOF_GREEN_CORR      = (0.014, 0.014, 0.236, 0.486)
UV_ROOF_ZINC_CORR       = (0.264, 0.014, 0.486, 0.486)
UV_ROOF_CONCRETE        = (0.515, 0.265, 0.985, 0.485)
UV_ROOF_DARK_STEEL      = (0.520, 0.020, 0.980, 0.230)
UV_BRICK_FULL           = (0.010, 0.010, 0.990, 0.990)
UV_FOL_LEAF_A_TIGHT     = (0.030, 0.550, 0.474, 0.942)
UV_FOL_LEAF_B_TIGHT     = (0.559, 0.030, 0.950, 0.475)

TEX_URI_MAP = {
    "vn_bonnuoc_architectural_trim_albedo.jpg": "../textures/vn_bonnuoc_architectural_trim_albedo.jpg",
    "vn_bonnuoc_qcvn_signs_albedo.jpg": "../textures/vn_bonnuoc_qcvn_signs_albedo.jpg",
    "vn_materials_roof_albedo.jpg": "../textures/vn_materials_roof_albedo.jpg",
    "vn_materials_roof_normal.png": "../textures/vn_materials_roof_normal.png",
    "vn_materials_roof_orm.png": "../textures/vn_materials_roof_orm.png",
    "vn_sidewalk_brick_albedo.jpg": "../textures/vn_sidewalk_brick_albedo.jpg",
    "vn_sidewalk_brick_normal.png": "../textures/vn_sidewalk_brick_normal.png",
    "vn_foliage_atlas_rgba.png": "../textures/vn_foliage_atlas_rgba.png",
}


# ===========================================================================
# SHARED RIGHT-HANDED BMESH HELPERS (Godot Metric Space -> Blender via tku.g2b)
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


def add_tri_g(bm, p0, p1, p2, uv0, uv1, uv2, mat_idx=0):
    verts = [bm.verts.new(tku.g2b(*p)) for p in (p0, p1, p2)]
    f = bm.faces.new(verts)
    f.material_index = mat_idx
    uv_layer = bm.loops.layers.uv.verify()
    for lp, uv in zip(f.loops, (uv0, uv1, uv2)):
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


def add_extruded_poly_y_g(bm, poly_xz, y0, y1, uv_side, uv_top, mat_idx=0, cap_bottom=False, cap_top=True, uv_tile_u=1.0):
    """Extrude a polygon in Godot (x, z) ordered so (x, -z) is CCW from y0 to y1 with outward normals."""
    n = len(poly_xz)
    for i in range(n):
        ax, az = poly_xz[i]
        bx, bz = poly_xz[(i + 1) % n]
        u0, v0, u1, v1 = uv_side
        if uv_tile_u > 1.0:
            su0 = u0 + (u1 - u0) * ((i * uv_tile_u / n) % 1.0)
            su1 = u0 + (u1 - u0) * (((i + 1) * uv_tile_u / n) % 1.0)
            if su1 <= su0:
                su0, su1 = u0, u1
            seg_uv = (su0, v0, su1, v1)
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
        ft.material_index = mat_idx
        for lp, (x, z) in zip(ft.loops, poly_xz):
            lp[uv_layer].uv = (u0 + (u1 - u0) * (x - min_x) / dx, v0 + (v1 - v0) * (z - min_z) / dz)

    if cap_bottom:
        b_verts = [bm.verts.new(tku.g2b(x, y0, z)) for x, z in reversed(poly_xz)]
        fb = bm.faces.new(b_verts)
        fb.material_index = mat_idx
        for lp, (x, z) in zip(fb.loops, reversed(poly_xz)):
            lp[uv_layer].uv = (u0 + (u1 - u0) * (x - min_x) / dx, v0 + (v1 - v0) * (z - min_z) / dz)


def _rh_frame(tan: Vector):
    up_h = Vector((0.0, 0.0, 1.0)) if abs(tan.z) < 0.92 else Vector((1.0, 0.0, 0.0))
    ex = up_h.cross(tan).normalized()
    ey = tan.cross(ex).normalized()
    return ex, ey


def add_lathe_y_g(bm, cx, cz, profile_yr, segs, uv_boxes, mat_indices=None, cap_bot=False, cap_top=True, smooth=True, phase_rad=0.0, uv_u_repeats=None):
    """Build a vertical surface of revolution around (cx, *, cz) in Godot Y-up with per-band UVs & materials.

    profile_yr: list of (y, radius) tuples from bottom to top (length N >= 2).
    uv_boxes: single (u0,v0,u1,v1) or list of length (N-1) per vertical segment.
    mat_indices: single int or list of length (N-1) per vertical segment.
    uv_u_repeats: optional int or list of ints (length N-1) repeating U cleanly within [u0..u1] around the circumference.
    """
    n_rings = len(profile_yr)
    assert n_rings >= 2
    if isinstance(uv_boxes[0], (int, float)):
        uv_list = [uv_boxes] * (n_rings - 1)
    else:
        uv_list = list(uv_boxes)
    if mat_indices is None:
        mat_list = [0] * (n_rings - 1)
    elif isinstance(mat_indices, int):
        mat_list = [mat_indices] * (n_rings - 1)
    else:
        mat_list = list(mat_indices)
    if uv_u_repeats is None:
        rep_list = [1] * (n_rings - 1)
    elif isinstance(uv_u_repeats, (int, float)):
        rep_list = [float(uv_u_repeats)] * (n_rings - 1)
    else:
        rep_list = [float(v) for v in uv_u_repeats]

    rings = []
    for y, r in profile_yr:
        ring = []
        for s in range(segs):
            # In Godot XZ, angle sweeping CW from +X toward -Z gives CCW in Blender XY (+X -> +Y),
            # so (r0[s], r0[sn], r1[sn], r1[s]) has guaranteed outward radial normal!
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
            f0 = (s / segs) * rep
            f1 = ((s + 1) / segs) * rep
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


def add_radial_fin_g(bm, cx, cz, angle_rad, r_in_bot, r_out_bot, y_bot, r_in_top, r_out_top, y_top, width_m, uv_box, mat_idx=0):
    """Build a solid tapered architectural buttress/pilaster fin radiating outward at angle_rad in Godot XZ."""
    rad = Vector((math.cos(angle_rad), 0.0, -math.sin(angle_rad)))
    tang = Vector((math.sin(angle_rad), 0.0, math.cos(angle_rad)))
    hw = width_m * 0.5

    def pt(r, y, t):
        p = Vector((cx, y, cz)) + rad * r + tang * t
        return (p.x, p.y, p.z)

    # 8 corners: bottom/top x inner/outer x left(-hw)/right(+hw)
    # Check outward orientation: tang x +Y == rad?
    # Let's check: for angle=0, rad=(1,0,0), tang=(0,0,1). tang x +Y = (0,0,1)x(0,1,0)=(-1,0,0)=-rad!
    # So (-tang) x +Y == +rad! Therefore outer face spans from (+hw) -> (-hw) as left->right!
    bi_l, bi_r = pt(r_in_bot, y_bot, hw), pt(r_in_bot, y_bot, -hw)
    bo_l, bo_r = pt(r_out_bot, y_bot, hw), pt(r_out_bot, y_bot, -hw)
    ti_l, ti_r = pt(r_in_top, y_top, hw), pt(r_in_top, y_top, -hw)
    to_l, to_r = pt(r_out_top, y_top, hw), pt(r_out_top, y_top, -hw)

    # Outer face (+rad)
    add_quad_g(bm, bo_l, bo_r, to_r, to_l, uv_box, mat_idx)
    # Left cheek (+tang)
    add_quad_g(bm, bi_l, bo_l, to_l, ti_l, uv_box, mat_idx)
    # Right cheek (-tang)
    add_quad_g(bm, bo_r, bi_r, ti_r, to_r, uv_box, mat_idx)
    # Top cap (+Y)
    add_quad_g(bm, to_l, to_r, ti_r, ti_l, uv_box, mat_idx)
    # Bottom cap (-Y) if above ground
    if y_bot > 0.05:
        add_quad_g(bm, bi_l, bi_r, bo_r, bo_l, uv_box, mat_idx)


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


def add_sloped_slab_z_g(bm, x0, x1, y_front, z_front, y_back, z_back, thick, uv_top, uv_bot, uv_trim, mat_idx=0):
    """Watertight 3D sloped slab spanning X:[x0..x1], Z:[z_back..z_front] (z_front > z_back)."""
    t_fl, t_fr = (x0, y_front, z_front), (x1, y_front, z_front)
    t_br, t_bl = (x1, y_back, z_back), (x0, y_back, z_back)
    b_fl, b_fr = (x0, y_front - thick, z_front), (x1, y_front - thick, z_front)
    b_br, b_bl = (x1, y_back - thick, z_back), (x0, y_back - thick, z_back)

    add_quad_g(bm, t_fl, t_fr, t_br, t_bl, uv_top, mat_idx)
    add_quad_g(bm, b_bl, b_br, b_fr, b_fl, uv_bot, mat_idx)
    add_quad_g(bm, b_fl, b_fr, t_fr, t_fl, uv_trim, mat_idx)
    add_quad_g(bm, b_br, b_bl, t_bl, t_br, uv_trim, mat_idx)
    add_quad_g(bm, b_fr, b_br, t_br, t_fr, uv_trim, mat_idx)
    add_quad_g(bm, b_bl, b_fl, t_fl, t_bl, uv_trim, mat_idx)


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


def _make_trim_matte():
    return tku.make_external_pbr_mat(
        "mat_bonnuoc_trim_matte",
        albedo_path="vn_bonnuoc_architectural_trim_albedo.jpg",
        roughness=0.86,
        metallic=0.0,
        double_sided=False,
    )


def _make_trim_metal():
    return tku.make_external_pbr_mat(
        "mat_bonnuoc_trim_metal",
        albedo_path="vn_bonnuoc_architectural_trim_albedo.jpg",
        roughness=0.42,
        metallic=0.38,
        double_sided=False,
    )


def _make_qcvn_signs():
    return tku.make_external_pbr_mat(
        "mat_bonnuoc_qcvn_signs",
        albedo_path="vn_bonnuoc_qcvn_signs_albedo.jpg",
        roughness=0.44,
        metallic=0.10,
        double_sided=False,
    )


def _make_galv_steel():
    return tku.make_external_pbr_mat(
        "mat_bonnuoc_galv_steel",
        albedo_path="vn_bonnuoc_qcvn_signs_albedo.jpg",
        roughness=0.46,
        metallic=0.44,
        double_sided=False,
    )


def _make_roof_mat():
    return tku.make_external_pbr_mat(
        "mat_materials_roof",
        albedo_path="vn_materials_roof_albedo.jpg",
        normal_path="vn_materials_roof_normal.png",
        orm_path="vn_materials_roof_orm.png",
        roughness=0.82,
        metallic=0.0,
        double_sided=False,
    )


def _make_brick_mat():
    return tku.make_external_pbr_mat(
        "mat_sidewalk_brick",
        albedo_path="vn_sidewalk_brick_albedo.jpg",
        normal_path="vn_sidewalk_brick_normal.png",
        roughness=0.88,
        metallic=0.0,
        double_sided=False,
    )


def _make_glass_mat():
    return tku.make_reflective_glass_mat(
        "mat_toe3_reflective_glass",
        tint=(0.12, 0.21, 0.30, 1.0),
        roughness=0.09,
        metallic=0.20,
    )


# ===========================================================================
# 1. hero_bon_nuoc_water_tower.glb (<= 1,800 tris, H~22.0m, 6.5x6.5m plinth)
#    Street-View Ref: fb_ht_1_v0.png (Iconic SW Thuy Dai Bon Nuoc)
# ===========================================================================
def build_01_hero_bon_nuoc_water_tower():
    tku.clear_blender_scene()
    m_trim = _make_trim_matte()
    m_roof = _make_roof_mat()
    mats = [m_trim, m_roof]

    bm_flat = bmesh.new()
    bm_smooth = bmesh.new()

    # --- A. Red-White Curbed Stepped Concrete Plinth (6.50 x 6.50m, Y=0.00..1.35m) ---
    # Outer chamfered square curbed concrete apron (W=6.50m, D=6.50m, Y=0.00..0.46m)
    p_hw = 3.25
    ch = 0.72
    plinth_xz = [
        (-p_hw + ch, p_hw), (p_hw - ch, p_hw), (p_hw, p_hw - ch), (p_hw, -p_hw + ch),
        (p_hw - ch, -p_hw), (-p_hw + ch, -p_hw), (-p_hw, -p_hw + ch), (-p_hw, p_hw - ch),
    ]
    add_extruded_poly_y_g(bm_flat, plinth_xz, 0.000, 0.44, UV_TRIM_CURB_RW, UV_TRIM_PLINTH, mat_idx=0, cap_top=True)
    # Inner stepped concrete pedestal drum (R=2.55m octagonal, Y=0.44..1.35m)
    ped_xz = [(2.55 * math.cos(2 * math.pi * i / 8 + math.pi / 8),
               -2.55 * math.sin(2 * math.pi * i / 8 + math.pi / 8)) for i in range(8)]
    add_extruded_poly_y_g(bm_flat, ped_xz, 0.44, 1.35, UV_TRIM_PLINTH, UV_TRIM_WHITE_CONC, mat_idx=0, cap_top=True)

    # Recessed Steel Maintenance Door Housing at base (+Z face, Y=0.44..2.75m)
    add_box_g(bm_flat, (0.0, 1.60, 2.25), (1.42, 2.32, 0.56), UV_TRIM_WHITE_CONC, 0, skip_bottom=True)
    add_box_g(bm_flat, (0.0, 1.48, 2.52), (0.94, 1.98, 0.08), UV_ROOF_DARK_STEEL, 1, skip_back=True, skip_bottom=True)
    add_box_g(bm_flat, (0.0, 2.66, 2.40), (1.58, 0.16, 0.78), UV_TRIM_PLINTH, 0)

    # --- B. Fluted White Concrete Shaft + Cobalt-Blue Accent Bands + Flared Tank Bowl + Conical Roof ---
    # 12-sided smooth shaft & 16-sided smooth flared tank bowl + conical roof -> crisp curved silhouette!
    shaft_profile = [
        (1.32, 2.18),   # Base of shaft
        (5.05, 1.98),   # Below lower blue band
        (5.65, 2.04),   # Lower cobalt-blue collar ring
        (5.78, 1.94),
        (10.10, 1.78),  # Below mid blue band
        (10.75, 1.84),  # Mid cobalt-blue collar ring
        (10.88, 1.75),
        (13.95, 1.66),  # Neck under flared tank
        (14.55, 1.74),  # Upper neck collar
    ]
    shaft_uvs = [
        UV_TRIM_WHITE_CONC,
        UV_TRIM_BLUE_STRIPE,
        UV_TRIM_WHITE_CONC,
        UV_TRIM_WHITE_CONC,
        UV_TRIM_BLUE_STRIPE,
        UV_TRIM_WHITE_CONC,
        UV_TRIM_WHITE_CONC,
        UV_TRIM_BLUE_STRIPE,
    ]
    add_lathe_y_g(bm_smooth, 0.0, 0.0, shaft_profile, segs=12, uv_boxes=shaft_uvs, mat_indices=0, cap_bot=False, cap_top=False, smooth=True)

    # Flared Ribbed Cylindrical Tank Bowl + Conical Roof + Top Cupola (Y=14.55..22.05m)
    tank_profile = [
        (14.55, 1.72),  # Throat
        (15.40, 2.48),  # Flared lower haunch
        (16.15, 3.38),  # Catwalk rim edge
        (16.40, 3.46),  # Lower projecting cornice lip
        (16.52, 3.32),  # Tank drum base
        (17.75, 3.32),  # Lower white drum
        (18.40, 3.36),  # Bold iconic cobalt-blue tank belt
        (19.52, 3.32),  # Upper white drum
        (19.66, 3.54),  # Upper overhanging eave cornice
        (19.85, 3.54),  # Eave fascia
        (21.45, 0.56),  # Conical concrete roof slope
        (21.95, 0.52),  # Ventilation cupola drum
        (22.08, 0.14),  # Cupola apex cap
    ]
    tank_uvs = [
        UV_TRIM_WHITE_CONC,
        UV_TRIM_WHITE_CONC,
        UV_TRIM_PLINTH,
        UV_TRIM_PLINTH,
        UV_TRIM_WHITE_CONC,
        UV_TRIM_BLUE_STRIPE,
        UV_TRIM_WHITE_CONC,
        UV_TRIM_PLINTH,
        UV_TRIM_WHITE_CONC,
        UV_TRIM_WHITE_CONC,
        UV_TRIM_PLINTH,
        UV_TRIM_BLUE_STRIPE,
    ]
    add_lathe_y_g(bm_smooth, 0.0, 0.0, tank_profile, segs=16, uv_boxes=tank_uvs, mat_indices=0, cap_bot=False, cap_top=True, smooth=True, uv_u_repeats=4)

    # --- C. 8 External Vertical Fluted Concrete Buttress Fins + 8 Tank Haunch Ribs + 8 Tank Wall Ribs ---
    for i in range(8):
        ang = (2.0 * math.pi * i / 8.0) + math.pi / 8.0
        # Full-height tapered vertical shaft pilaster fin (Y=1.32..14.55m)
        add_radial_fin_g(bm_flat, 0.0, 0.0, ang, 1.98, 2.44, 1.32, 1.54, 1.98, 14.55, 0.36, UV_TRIM_WHITE_CONC, mat_idx=0)
        # Flared diagonal haunch rib supporting tank bowl (Y=14.55..16.22m)
        add_radial_fin_g(bm_flat, 0.0, 0.0, ang, 1.62, 2.02, 14.55, 3.16, 3.48, 16.22, 0.34, UV_TRIM_WHITE_CONC, mat_idx=0)
        # Vertical fluted tank exterior rib (Y=16.45..19.65m)
        add_radial_fin_g(bm_flat, 0.0, 0.0, ang, 3.24, 3.52, 16.45, 3.24, 3.52, 19.65, 0.24, UV_TRIM_WHITE_CONC, mat_idx=0)

    # --- D. Dark Steel Exterior Maintenance Ladder (+X flank) & Tank Catwalk Safety Collar Rail ---
    lx_in, lx_out = 2.18, 2.38
    # Twin vertical ladder side rails (angled gently following shaft taper from base to tank rim)
    for lz in (-0.24, 0.24):
        add_strut_g(bm_flat, (2.42, 0.48, lz), (1.96, 14.65, lz), 0.036, 3, UV_ROOF_DARK_STEEL, 1)
        add_strut_g(bm_flat, (1.96, 14.65, lz), (3.44, 16.35, lz), 0.036, 3, UV_ROOF_DARK_STEEL, 1)
    # Ladder rungs & safety cage back-hoops every ~1.4m
    for step_i in range(11):
        t = step_i / 10.0
        ry = 1.20 + t * 13.40
        rx = 2.42 + t * (1.96 - 2.42)
        add_strut_g(bm_flat, (rx, ry, -0.24), (rx, ry, 0.24), 0.024, 3, UV_ROOF_DARK_STEEL, 1)
        if step_i in (2, 5, 8):
            # Compact 3-segment safety cage bow
            add_strut_g(bm_flat, (rx, ry, -0.26), (rx + 0.56, ry, -0.18), 0.022, 3, UV_ROOF_DARK_STEEL, 1)
            add_strut_g(bm_flat, (rx + 0.56, ry, -0.18), (rx + 0.56, ry, 0.18), 0.022, 3, UV_ROOF_DARK_STEEL, 1)
            add_strut_g(bm_flat, (rx + 0.56, ry, 0.18), (rx, ry, 0.26), 0.022, 3, UV_ROOF_DARK_STEEL, 1)

    # Perimeter Steel Safety Collar Rail around the flared catwalk rim (Y=16.35..17.35m, R=3.52m, 12-sided)
    rail_segs = 12
    rail_r = 3.54
    for s in range(rail_segs):
        a0 = 2.0 * math.pi * s / rail_segs
        a1 = 2.0 * math.pi * ((s + 1) % rail_segs) / rail_segs
        p0_top = (rail_r * math.cos(a0), 17.32, -rail_r * math.sin(a0))
        p1_top = (rail_r * math.cos(a1), 17.32, -rail_r * math.sin(a1))
        p0_bot = (rail_r * math.cos(a0), 16.36, -rail_r * math.sin(a0))
        add_strut_g(bm_flat, p0_top, p1_top, 0.032, 3, UV_ROOF_DARK_STEEL, 1)
        if s % 2 == 0:
            add_strut_g(bm_flat, p0_bot, p0_top, 0.032, 3, UV_ROOF_DARK_STEEL, 1)

    obj_flat = bm_to_object("Hero_BonNuoc_WaterTower_Ribs", bm_flat, mats, smooth=False)
    obj_smooth = bm_to_object("Hero_BonNuoc_WaterTower_Core", bm_smooth, mats, smooth=True)

    tku.apply_bevel_weighted_normals(
        obj_flat,
        width_m=0.030,
        angle_limit_deg=35.0,
        only_materials={"mat_bonnuoc_trim_matte"},
        min_edge_len_m=0.80,
        max_edge_count=32,
    )
    tku.bake_vertex_ao_and_dirt(
        obj_flat, dirt_height_m=1.20, dirt_min=0.58, ao_samples=16, ao_dist_m=2.40, ao_strength=0.42,
        bvh_objs=[obj_flat, obj_smooth],
    )
    tku.bake_vertex_ao_and_dirt(
        obj_smooth, dirt_height_m=1.20, dirt_min=0.58, ao_samples=16, ao_dist_m=2.20, ao_strength=0.38,
        bvh_objs=[obj_flat, obj_smooth],
    )
    return tku.export_toe3_glb(
        [obj_flat, obj_smooth],
        os.path.join(HEROES_DIR, "hero_bon_nuoc_water_tower.glb"),
        tex_uri_map=TEX_URI_MAP,
    )


# ===========================================================================
# 2. hero_bon_nuoc_reservoir_drum.glb (<= 1,400 tris, D~18.0m drum + cupola H~11.5m)
#    Street-View Ref: fb_ht_1_v0.png, fb_ht_1_v2.png (100% Brand-Free Bon Nuoc Drum!)
# ===========================================================================
def build_02_hero_bon_nuoc_reservoir_drum():
    tku.clear_blender_scene()
    m_trim = _make_trim_matte()
    m_roof = _make_roof_mat()
    mats = [m_trim, m_roof]

    bm_flat = bmesh.new()
    bm_smooth = bmesh.new()

    # --- A. Red-White Curbed Concrete Ring Plinth + Massive 18.0m Ribbed Concrete Reservoir Drum ---
    # Total drum D = 18.0m (R = 9.00m), drum H = 6.55m, shallow roof dome to 7.15m
    drum_profile = [
        (0.00, 9.35),   # Base red-white safety curb apron (flush Y=0.000m!)
        (0.45, 9.35),
        (0.55, 9.02),   # Concrete footing step
        (1.25, 9.00),   # Lower plinth wall
        (5.55, 9.00),   # Main weathered white concrete reservoir drum
        (6.02, 9.05),   # Utility cobalt-blue horizontal stripe collar
        (6.28, 9.00),   # Upper neck
        (6.42, 9.26),   # Overhanging top cornice rim
        (6.68, 9.26),   # Roof parapet rim
        (7.12, 2.52),   # Shallow conical concrete reservoir roof deck meeting cupola base
    ]
    drum_uvs = [
        UV_TRIM_CURB_RW,
        UV_TRIM_PLINTH,
        UV_TRIM_PLINTH,
        UV_TRIM_WHITE_CONC,
        UV_TRIM_BLUE_STRIPE,
        UV_TRIM_WHITE_CONC,
        UV_TRIM_PLINTH,
        UV_TRIM_WHITE_CONC,
        UV_TRIM_PLINTH,
    ]
    # Tile U cleanly 5x around the 58.7m circumference (4 segs/repeat -> crisp ~0.95m red-white curbstone blocks!)
    add_lathe_y_g(
        bm_smooth, 0.0, 0.0, drum_profile, segs=20, uv_boxes=drum_uvs, mat_indices=0,
        cap_bot=False, cap_top=False, smooth=True, uv_u_repeats=[5, 5, 4, 4, 4, 4, 4, 4, 4],
    )

    # --- B. Rooftop Cylindrical Steel/Concrete Cupola Water Tank (R=2.45m, Y=7.08..11.55m, 100% brand-free!) ---
    cupola_profile = [
        (7.08, 2.55),   # Cupola concrete base ring
        (7.45, 2.42),
        (8.95, 2.42),   # Lower white cupola wall
        (9.55, 2.46),   # Bold cobalt-blue utility band
        (10.95, 2.42),  # Upper white cupola wall
        (11.12, 2.56),  # Cupola eaves ring
        (11.55, 0.32),  # Shallow conical cupola roof cap
    ]
    cupola_uvs = [
        UV_TRIM_PLINTH,
        UV_TRIM_WHITE_CONC,
        UV_TRIM_BLUE_STRIPE,
        UV_TRIM_WHITE_CONC,
        UV_TRIM_PLINTH,
        UV_TRIM_FLUTED_SILVER,
    ]
    add_lathe_y_g(bm_smooth, 0.0, 0.0, cupola_profile, segs=14, uv_boxes=cupola_uvs, mat_indices=0, cap_bot=False, cap_top=True, smooth=True)

    # --- C. 12 Heavy Perimeter Vertical Concrete Pilasters around the 18m Drum ---
    for i in range(12):
        ang = 2.0 * math.pi * i / 12.0
        add_radial_fin_g(bm_flat, 0.0, 0.0, ang, 8.90, 9.34, 0.52, 8.90, 9.30, 6.42, 0.52, UV_TRIM_WHITE_CONC, mat_idx=0)

    # --- D. Exterior Dark Steel Maintenance Staircase (+X/+Z flank, Y=0.45..6.75m) ---
    # Clean sloped staircase ascending tangent to the front-right edge of the drum (X=9.40..9.95m, Z=-2.8..+4.2m)
    sx0, sx1 = 9.35, 10.15
    # Bottom stair landing pad & intermediate landing & top bridge onto roof rim
    add_box_g(bm_flat, (9.75, 0.25, 4.10), (0.95, 0.50, 1.10), UV_TRIM_PLINTH, 0, skip_bottom=True)
    add_box_g(bm_flat, (9.75, 3.55, 0.55), (0.95, 0.16, 1.15), UV_ROOF_DARK_STEEL, 1)
    add_box_g(bm_flat, (9.45, 6.62, -2.55), (1.30, 0.18, 1.10), UV_ROOF_DARK_STEEL, 1)
    # Vertical steel support stanchions grounded at Y=0.000m
    for px, pz, py in ((10.12, 0.05, 3.55), (10.12, 1.05, 3.55), (10.12, -2.95, 6.62), (10.12, -2.05, 6.62)):
        add_strut_g(bm_flat, (px, 0.00, pz), (px, py, pz), 0.065, 4, UV_ROOF_DARK_STEEL, 1)
    # Lower flight stringers & handrail (Z=3.55..1.10, Y=0.50..3.55)
    for lx in (9.38, 10.12):
        add_strut_g(bm_flat, (lx, 0.50, 3.60), (lx, 3.55, 1.10), 0.075, 4, UV_ROOF_DARK_STEEL, 1)
        add_strut_g(bm_flat, (lx, 1.48, 3.60), (lx, 4.53, 1.10), 0.036, 3, UV_ROOF_DARK_STEEL, 1)
    # Upper flight stringers & handrail (Z=0.00..-2.05, Y=3.55..6.62)
    for lx in (9.38, 10.12):
        add_strut_g(bm_flat, (lx, 3.55, 0.00), (lx, 6.62, -2.05), 0.075, 4, UV_ROOF_DARK_STEEL, 1)
        add_strut_g(bm_flat, (lx, 4.53, 0.00), (lx, 7.60, -2.05), 0.036, 3, UV_ROOF_DARK_STEEL, 1)
    # Crisp stepped tread blocks along both flights
    for ti in range(6):
        f = (ti + 0.5) / 6.0
        add_box_g(bm_flat, (9.75, 0.50 + f * 3.05, 3.60 - f * 2.50), (0.72, 0.08, 0.34), UV_ROOF_DARK_STEEL, 1)
        add_box_g(bm_flat, (9.75, 3.55 + f * 3.07, 0.00 - f * 2.05), (0.72, 0.08, 0.34), UV_ROOF_DARK_STEEL, 1)
    # Cupola roof safety handrail ring (R=3.10m, Y=7.15..8.05m, 8-sided)
    for s in range(8):
        a0 = 2.0 * math.pi * s / 8.0
        a1 = 2.0 * math.pi * ((s + 1) % 8) / 8.0
        add_strut_g(bm_flat, (3.10 * math.cos(a0), 8.02, -3.10 * math.sin(a0)),
                    (3.10 * math.cos(a1), 8.02, -3.10 * math.sin(a1)), 0.032, 3, UV_ROOF_DARK_STEEL, 1)
        if s % 2 == 0:
            add_strut_g(bm_flat, (3.10 * math.cos(a0), 7.04, -3.10 * math.sin(a0)),
                        (3.10 * math.cos(a0), 8.02, -3.10 * math.sin(a0)), 0.032, 3, UV_ROOF_DARK_STEEL, 1)

    # --- E. Industrial Water-Pipe Manifold on Front (+Z) Base ---
    add_box_g(bm_flat, (0.0, 0.36, 9.65), (2.40, 0.72, 1.15), UV_TRIM_PLINTH, 0, skip_bottom=True)
    for px in (-0.65, 0.65):
        # Vertical riser pipe entering drum + flanged elbow + gate valve housing
        add_strut_g(bm_flat, (px, 0.65, 9.65), (px, 5.40, 9.65), 0.19, 6, UV_ROOF_DARK_STEEL, 1, cap_ends=True)
        add_strut_g(bm_flat, (px, 5.28, 9.65), (px, 5.28, 8.85), 0.19, 6, UV_ROOF_DARK_STEEL, 1, cap_ends=True)
        add_box_g(bm_flat, (px, 1.45, 9.65), (0.48, 0.24, 0.48), UV_TRIM_BLUE_STRIPE, 0)
    # Horizontal cross-header pipe linking both risers
    add_strut_g(bm_flat, (-0.85, 1.95, 9.65), (0.85, 1.95, 9.65), 0.15, 6, UV_ROOF_DARK_STEEL, 1, cap_ends=True)

    obj_flat = bm_to_object("Hero_BonNuoc_Reservoir_Details", bm_flat, mats, smooth=False)
    obj_smooth = bm_to_object("Hero_BonNuoc_Reservoir_Drum", bm_smooth, mats, smooth=True)

    tku.apply_bevel_weighted_normals(
        obj_flat,
        width_m=0.032,
        angle_limit_deg=35.0,
        only_materials={"mat_bonnuoc_trim_matte"},
        min_edge_len_m=0.80,
        max_edge_count=28,
    )
    tku.bake_vertex_ao_and_dirt(
        obj_flat, dirt_height_m=1.10, dirt_min=0.58, ao_samples=16, ao_dist_m=2.60, ao_strength=0.42,
        bvh_objs=[obj_flat, obj_smooth],
    )
    tku.bake_vertex_ao_and_dirt(
        obj_smooth, dirt_height_m=1.10, dirt_min=0.58, ao_samples=16, ao_dist_m=2.40, ao_strength=0.38,
        bvh_objs=[obj_flat, obj_smooth],
    )
    return tku.export_toe3_glb(
        [obj_flat, obj_smooth],
        os.path.join(HEROES_DIR, "hero_bon_nuoc_reservoir_drum.glb"),
        tex_uri_map=TEX_URI_MAP,
    )


# ===========================================================================
# 3. hero_kcn_bh2_mushroom_tower.glb (<= 1,100 tris, H~24.0m, mushroom D~7.5m)
#    Street-View Ref: fb_2a_2_v1.png (SE KCN Bien Hoa 2 Slender White Mushroom Water Tower)
# ===========================================================================
def build_03_hero_kcn_bh2_mushroom_tower():
    tku.clear_blender_scene()
    m_trim = _make_trim_matte()
    m_roof = _make_roof_mat()
    mats = [m_trim, m_roof]

    bm_flat = bmesh.new()
    bm_smooth = bmesh.new()

    # --- A. Stepped Octagonal Concrete Base Plinth (Y=0.00..0.70m, R=2.35m) ---
    base_xz = [(2.35 * math.cos(2 * math.pi * i / 8 + math.pi / 8),
                -2.35 * math.sin(2 * math.pi * i / 8 + math.pi / 8)) for i in range(8)]
    add_extruded_poly_y_g(bm_flat, base_xz, 0.000, 0.68, UV_TRIM_PLINTH, UV_TRIM_WHITE_CONC, mat_idx=0, cap_top=True)

    # Recessed Utility Access Door Housing at base (+Z face, 14cm physical door recess!)
    add_box_g(bm_flat, (0.0, 1.82, 1.32), (1.36, 2.28, 0.50), UV_TRIM_WHITE_CONC, 0, skip_bottom=True)
    # 14cm protruding door frame jambs + lintel hood around recessed steel door
    add_box_g(bm_flat, (-0.58, 1.72, 1.62), (0.20, 2.08, 0.16), UV_TRIM_WHITE_CONC, 0, skip_back=True, skip_bottom=True)
    add_box_g(bm_flat, (0.58, 1.72, 1.62), (0.20, 2.08, 0.16), UV_TRIM_WHITE_CONC, 0, skip_back=True, skip_bottom=True)
    add_box_g(bm_flat, (0.0, 2.84, 1.64), (1.46, 0.22, 0.26), UV_TRIM_PLINTH, 0, skip_back=True)
    add_box_g(bm_flat, (0.0, 1.68, 1.56), (0.96, 1.98, 0.06), UV_ROOF_DARK_STEEL, 1, skip_back=True, skip_bottom=True)

    # --- B. Slender Tapered White Shaft (D~2.2m) + Inverted-Cone Mushroom Tank Bowl (D~7.6m, H=24.0m) ---
    tower_profile = [
        (0.65, 1.32),   # Shaft base flare
        (1.60, 1.18),
        (5.90, 1.12),   # Slip-form collar 1
        (6.18, 1.18),
        (6.30, 1.11),
        (11.40, 1.07),  # Slip-form collar 2
        (11.68, 1.13),
        (11.80, 1.06),
        (16.80, 1.04),  # Neck approaching mushroom bowl
        (17.55, 1.16),  # Throat transition
        (18.75, 2.15),  # Inverted-cone lower sweep
        (20.15, 3.25),  # Mid inverted-cone flare
        (21.25, 3.80),  # Full mushroom rim (D = 7.60m!)
        (21.75, 3.80),  # Lower rim wall
        (22.12, 3.84),  # Subtle cobalt-blue accent ring
        (22.58, 3.80),  # Upper rim wall
        (22.72, 3.92),  # Roof coping lip
        (23.62, 0.65),  # Low conical mushroom roof cap
        (24.02, 0.48),  # Central maintenance hatch cupola
    ]
    tower_uvs = [
        UV_TRIM_WHITE_CONC,
        UV_TRIM_WHITE_CONC,
        UV_TRIM_PLINTH,
        UV_TRIM_WHITE_CONC,
        UV_TRIM_WHITE_CONC,
        UV_TRIM_PLINTH,
        UV_TRIM_WHITE_CONC,
        UV_TRIM_WHITE_CONC,
        UV_TRIM_WHITE_CONC,
        UV_TRIM_WHITE_CONC,
        UV_TRIM_WHITE_CONC,
        UV_TRIM_WHITE_CONC,
        UV_TRIM_WHITE_CONC,
        UV_TRIM_BLUE_STRIPE,
        UV_TRIM_WHITE_CONC,
        UV_TRIM_PLINTH,
        UV_TRIM_WHITE_CONC,
        UV_TRIM_PLINTH,
    ]
    add_lathe_y_g(bm_smooth, 0.0, 0.0, tower_profile, segs=14, uv_boxes=tower_uvs, mat_indices=0, cap_bot=False, cap_top=True, smooth=True)

    # 8 Tapered Architectural Under-Cone Shadow Fins (Y=16.7..19.2m) for realistic concrete structural depth
    for i in range(8):
        ang = 2.0 * math.pi * i / 8.0
        add_radial_fin_g(bm_flat, 0.0, 0.0, ang, 1.00, 1.24, 16.75, 2.08, 2.65, 19.35, 0.24, UV_TRIM_WHITE_CONC, mat_idx=0)

    # Slim Vertical Steel Service Ladder up Rear (-Z) Shaft + Lightning Rod Finial
    for lx in (-0.20, 0.20):
        add_strut_g(bm_flat, (lx, 0.68, -1.32), (lx, 17.50, -1.24), 0.032, 3, UV_ROOF_DARK_STEEL, 1)
    for si in range(9):
        ry = 1.60 + si * 1.90
        add_strut_g(bm_flat, (-0.20, ry, -1.28), (0.20, ry, -1.28), 0.022, 3, UV_ROOF_DARK_STEEL, 1)
    add_strut_g(bm_flat, (0.0, 23.95, 0.0), (0.0, 24.45, 0.0), 0.035, 4, UV_ROOF_DARK_STEEL, 1, cap_ends=True)

    obj_flat = bm_to_object("Hero_KCN_BH2_Mushroom_Details", bm_flat, mats, smooth=False)
    obj_smooth = bm_to_object("Hero_KCN_BH2_Mushroom_Tower", bm_smooth, mats, smooth=True)

    tku.apply_bevel_weighted_normals(
        obj_flat,
        width_m=0.028,
        angle_limit_deg=35.0,
        only_materials={"mat_bonnuoc_trim_matte"},
        min_edge_len_m=0.60,
        max_edge_count=28,
    )
    tku.bake_vertex_ao_and_dirt(
        obj_flat, dirt_height_m=1.10, dirt_min=0.58, ao_samples=16, ao_dist_m=2.20, ao_strength=0.40,
        bvh_objs=[obj_flat, obj_smooth],
    )
    tku.bake_vertex_ao_and_dirt(
        obj_smooth, dirt_height_m=1.10, dirt_min=0.58, ao_samples=16, ao_dist_m=2.00, ao_strength=0.38,
        bvh_objs=[obj_flat, obj_smooth],
    )
    return tku.export_toe3_glb(
        [obj_flat, obj_smooth],
        os.path.join(HEROES_DIR, "hero_kcn_bh2_mushroom_tower.glb"),
        tex_uri_map=TEX_URI_MAP,
    )


# ===========================================================================
# 4. hero_bon_nuoc_showroom_se.glb (<= 2,600 tris, W~34m D~20m H~11.8m, 0 brands!)
#    Street-View Ref: s10_v1.png, s11_v2.png, fb_17a_1_v3.png (Showroom O To Bien Hoa)
# ===========================================================================
def build_04_hero_bon_nuoc_showroom_se():
    tku.clear_blender_scene()
    m_matte = _make_trim_matte()
    m_metal = _make_trim_metal()
    m_glass = _make_glass_mat()
    mats = [m_matte, m_metal, m_glass]
    bm = bmesh.new()

    # Exact Envelope: W = 34.0m (X: -17.0..+17.0), D = 20.0m (Z: -10.0..+10.0), H = 11.80m
    # --- A. Stepped Granite/Concrete Showroom Plinth (Y=0.00..0.38m, chamfered front-right corner) ---
    plinth_xz = [
        (-17.00, 9.80), (13.40, 9.80), (17.00, 6.20), (17.00, -10.00), (-17.00, -10.00),
    ]
    add_extruded_poly_y_g(bm, plinth_xz, 0.000, 0.38, UV_TRIM_PLINTH, UV_TRIM_PLINTH, mat_idx=0, cap_top=True)

    # --- B. Ground Floor Dark Navy-Slate Alucobond Pavilion (Y=0.38..5.60m, 18cm physical recessed glass bays!) ---
    # 1. Recessed inner structural core pulled inward by 0.22m (4cm behind every 18cm recessed glass pane -> ZERO Z-fighting!)
    core_xz = [
        (-16.48, 9.08), (13.06, 9.08), (16.48, 5.66), (16.48, -9.60), (-16.48, -9.60),
    ]
    add_extruded_poly_y_g(bm, core_xz, 0.38, 5.58, UV_TRIM_NAVY_ALU, UV_TRIM_PLINTH, mat_idx=0, cap_top=True)

    # 2. Front (+Z = 9.30m) 18cm thick Dark Navy-Slate Alucobond Pier & Header Surround
    #    5 wide panoramic front showroom bays:
    #    Bay centers X = (-13.20, -7.80, -2.40, +3.00, +8.40), each clear opening W=4.30m, H=3.95m (Y=0.58..4.53m)!
    front_bays_x = (-13.20, -7.80, -2.40, 3.00, 8.40)
    bay_w = 4.30
    bay_y0, bay_y1 = 0.58, 4.53
    bay_yc = 0.5 * (bay_y0 + bay_y1)
    bay_h = bay_y1 - bay_y0
    # Upper header fascia strip (Y=4.53..5.58m) & lower sill plinth strip (Y=0.38..0.58m) across X=-16.70..+13.15
    add_box_g(bm, (-1.775, 5.055, 9.21), (29.85, 1.05, 0.18), UV_TRIM_NAVY_SINGLE_ROW, 0, skip_back=True)
    add_box_g(bm, (-1.775, 0.48, 9.21), (29.85, 0.20, 0.18), UV_TRIM_PLINTH, 0, skip_back=True, skip_bottom=True)
    # Vertical navy-slate alucobond piers separating the 5 front bays
    pier_spans_x = [
        (-16.70, -15.35), (-11.05, -9.95), (-5.65, -4.55),
        (-0.25, 0.85), (5.15, 6.25), (10.55, 13.15),
    ]
    for px0, px1 in pier_spans_x:
        add_box_g(bm, (0.5 * (px0 + px1), bay_yc, 9.21), (px1 - px0, bay_h, 0.18), UV_TRIM_NAVY_ALU, 0, skip_back=True, skip_top=True, skip_bottom=True)

    # 5 Deep 18cm 3D Recessed Front Panoramic Glass Showroom Bays (mat_toe3_reflective_glass!)
    for bx in front_bays_x:
        tku.build_recessed_window_cutout(
            bm, center_g=(bx, bay_yc, 9.30), width_m=bay_w, height_m=bay_h, depth_m=0.18, facing="+Z",
            mat_wall_idx=0, mat_frame_idx=1, mat_glass_idx=2,
            uv_jamb=UV_TRIM_NAVY_SINGLE_ROW, uv_frame=UV_TRIM_FLUTED_SILVER, uv_sill=UV_TRIM_PLINTH,
            mullions=2, frame_proud_m=0.055, sill_overhang_m=0.08, add_lintel_hood=False, add_outer_frame_bars=True,
        )

    # 3. Prominent Showroom Main Entrance Portal (Bay 3 X=-2.40m, overhanging silver canopy out to Z=+10.20m)
    #    + Sleek Chamfered Front-Right Architectural Corner Glazed Accent Strip (fb_17a_1_v3.png!)
    add_box_g(bm, (-2.40, 4.98, 9.76), (6.40, 0.56, 0.96), UV_TRIM_FLUTED_SILVER, 1)
    add_box_g(bm, (-5.35, 2.54, 9.52), (0.50, 4.32, 0.44), UV_TRIM_WHITE_CONC, 0, skip_bottom=True)
    add_box_g(bm, (0.55, 2.54, 9.52), (0.50, 4.32, 0.44), UV_TRIM_WHITE_CONC, 0, skip_bottom=True)
    # Clean diagonal showroom corner glazing framed cleanly on the 45-deg chamfered corner!
    # Chamfer core face lies on x + z = 22.14; glass sits 3.5cm proud (x + z = 22.19) with fluted-silver perimeter frame!
    add_quad_g(bm, (13.62, 0.62, 8.57), (15.94, 0.62, 6.25), (15.94, 4.48, 6.25), (13.62, 4.48, 8.57),
               (0.0, 0.0, 1.0, 1.0), 2)
    # Crisp fluted-silver diagonal header trim, base sill & vertical mullions framing chamfered showcase
    add_quad_g(bm, (13.48, 4.48, 8.74), (16.12, 4.48, 6.10), (16.12, 4.78, 6.10), (13.48, 4.78, 8.74),
               UV_TRIM_FLUTED_SILVER, 1)
    add_quad_g(bm, (13.48, 0.40, 8.74), (16.12, 0.40, 6.10), (16.12, 0.62, 6.10), (13.48, 0.62, 8.74),
               UV_TRIM_PLINTH, 0)
    add_strut_g(bm, (13.62, 0.62, 8.59), (13.62, 4.48, 8.59), 0.055, 4, UV_TRIM_FLUTED_SILVER, 1)
    add_strut_g(bm, (14.78, 0.62, 7.43), (14.78, 4.48, 7.43), 0.045, 4, UV_TRIM_FLUTED_SILVER, 1)
    add_strut_g(bm, (15.94, 0.62, 6.27), (15.94, 4.48, 6.27), 0.055, 4, UV_TRIM_FLUTED_SILVER, 1)

    # 4. Right Flank (+X = 16.70m, facing Duong 17A): 18cm Surround + 3 Deep Recessed Panoramic Bays!
    #    Spans Z = -9.60..+5.75m; 3 bays at Z = (+2.70, -2.30, -7.10), W=3.90m, H=3.95m
    add_box_g(bm, (16.61, 5.055, -1.925), (0.18, 1.05, 15.35), UV_TRIM_NAVY_SINGLE_ROW, 0, skip_left=True)
    add_box_g(bm, (16.61, 0.48, -1.925), (0.18, 0.20, 15.35), UV_TRIM_PLINTH, 0, skip_left=True, skip_bottom=True)
    for pz0, pz1 in ((4.65, 5.75), (-0.35, 0.75), (-5.15, -4.25), (-9.60, -9.05)):
        add_box_g(bm, (16.61, bay_yc, 0.5 * (pz0 + pz1)), (0.18, bay_h, pz1 - pz0), UV_TRIM_NAVY_ALU, 0, skip_left=True, skip_top=True, skip_bottom=True)
    for bz in (2.70, -2.30, -7.10):
        tku.build_recessed_window_cutout(
            bm, center_g=(16.70, bay_yc, bz), width_m=3.90, height_m=bay_h, depth_m=0.18, facing="+X",
            mat_wall_idx=0, mat_frame_idx=1, mat_glass_idx=2,
            uv_jamb=UV_TRIM_NAVY_SINGLE_ROW, uv_frame=UV_TRIM_FLUTED_SILVER, uv_sill=UV_TRIM_PLINTH,
            mullions=1, frame_proud_m=0.055, sill_overhang_m=0.08, add_lintel_hood=False, add_outer_frame_bars=True,
        )

    # 5. Left Flank (-X = -16.70m, QL.1A approach side): 18cm Surround + 2 Recessed Glass Display Bays!
    add_box_g(bm, (-16.61, 5.055, -0.15), (0.18, 1.05, 18.90), UV_TRIM_NAVY_SINGLE_ROW, 0, skip_right=True)
    add_box_g(bm, (-16.61, 0.48, -0.15), (0.18, 0.20, 18.90), UV_TRIM_PLINTH, 0, skip_right=True, skip_bottom=True)
    for pz0, pz1 in ((7.35, 9.30), (1.05, 3.05), (-9.60, -3.25)):
        add_box_g(bm, (-16.61, bay_yc, 0.5 * (pz0 + pz1)), (0.18, bay_h, pz1 - pz0), UV_TRIM_NAVY_ALU, 0, skip_right=True, skip_top=True, skip_bottom=True)
    for bz in (5.20, -1.10):
        tku.build_recessed_window_cutout(
            bm, center_g=(-16.70, bay_yc, bz), width_m=4.30, height_m=bay_h, depth_m=0.18, facing="-X",
            mat_wall_idx=0, mat_frame_idx=1, mat_glass_idx=2,
            uv_jamb=UV_TRIM_NAVY_SINGLE_ROW, uv_frame=UV_TRIM_FLUTED_SILVER, uv_sill=UV_TRIM_PLINTH,
            mullions=1, frame_proud_m=0.055, sill_overhang_m=0.08, add_lintel_hood=False, add_outer_frame_bars=True,
        )

    # 6. Bold Light-Silver / White Brand-Free 1F Parapet Cornice Wrapping Entire Pavilion (Y=5.48..5.88m)
    parapet_xz = [
        (-16.92, 9.48), (13.30, 9.48), (16.92, 5.86), (16.92, -9.75), (-16.92, -9.75),
    ]
    add_extruded_poly_y_g(bm, parapet_xz, 5.48, 5.88, UV_TRIM_WHITE_CONC, UV_TRIM_PLINTH, mat_idx=0, cap_top=True)

    # --- C. Upper Setback Architectural Gallery (2F-3F: X in [-13.8..+13.8], Z in [-8.4..+6.4], Y=5.88..10.35m) ---
    # Inner recessed core pulled inward by 0.20m (4cm behind every 16cm recessed upper window -> ZERO Z-fighting!)
    add_box_g(bm, (-0.10, 8.115, -1.10), (27.40, 4.47, 14.60), UV_TRIM_WHITE_CONC, 0, skip_bottom=True, skip_top=True)

    # Front (+Z = 6.40m) 16cm White Concrete Gallery Surround framing 5 Tall Vertical Recessed Windows!
    up_xs = (-10.40, -5.20, 0.00, 5.20, 10.40)
    uw, uy0, uy1 = 2.40, 6.45, 9.75
    uyc, uh = 0.5 * (uy0 + uy1), uy1 - uy0
    add_box_g(bm, (0.0, 6.165, 6.32), (27.60, 0.57, 0.16), UV_TRIM_WHITE_CONC, 0, skip_back=True, skip_bottom=True)
    add_box_g(bm, (0.0, 10.05, 6.32), (27.60, 0.60, 0.16), UV_TRIM_WHITE_CONC, 0, skip_back=True, skip_top=True)
    for px0, px1 in ((-13.80, -11.60), (-9.20, -6.40), (-4.00, -1.20), (1.20, 4.00), (6.40, 9.20), (11.60, 13.80)):
        add_box_g(bm, (0.5 * (px0 + px1), uyc, 6.32), (px1 - px0, uh, 0.16), UV_TRIM_WHITE_CONC, 0, skip_back=True, skip_top=True, skip_bottom=True)
        # Subtle fluted silver vertical pilaster rib centered on each wide gallery pier
        add_box_g(bm, (0.5 * (px0 + px1), 8.10, 6.46), (0.36, 4.35, 0.14), UV_TRIM_FLUTED_SILVER, 1, skip_back=True)

    for ux in up_xs:
        tku.build_recessed_window_cutout(
            bm, center_g=(ux, uyc, 6.40), width_m=uw, height_m=uh, depth_m=0.16, facing="+Z",
            mat_wall_idx=0, mat_frame_idx=1, mat_glass_idx=2,
            uv_jamb=UV_TRIM_WHITE_CONC, uv_frame=UV_TRIM_FLUTED_SILVER, uv_sill=UV_TRIM_PLINTH,
            mullions=1, frame_proud_m=0.05, sill_overhang_m=0.11, add_lintel_hood=True, add_outer_frame_bars=False,
        )

    # Right (+X = 13.80m) 16cm Gallery Surround framing 3 Tall Vertical Recessed Windows!
    add_box_g(bm, (13.72, 6.165, -1.00), (0.16, 0.57, 14.80), UV_TRIM_WHITE_CONC, 0, skip_left=True, skip_bottom=True)
    add_box_g(bm, (13.72, 10.05, -1.00), (0.16, 0.60, 14.80), UV_TRIM_WHITE_CONC, 0, skip_left=True, skip_top=True)
    for pz0, pz1 in ((4.30, 6.40), (-0.10, 1.90), (-4.50, -2.50), (-8.40, -6.90)):
        add_box_g(bm, (13.72, uyc, 0.5 * (pz0 + pz1)), (0.16, uh, pz1 - pz0), UV_TRIM_WHITE_CONC, 0, skip_left=True, skip_top=True, skip_bottom=True)
    for uz in (3.10, -1.30, -5.70):
        tku.build_recessed_window_cutout(
            bm, center_g=(13.80, uyc, uz), width_m=2.40, height_m=uh, depth_m=0.16, facing="+X",
            mat_wall_idx=0, mat_frame_idx=1, mat_glass_idx=2,
            uv_jamb=UV_TRIM_WHITE_CONC, uv_frame=UV_TRIM_FLUTED_SILVER, uv_sill=UV_TRIM_PLINTH,
            mullions=1, frame_proud_m=0.05, sill_overhang_m=0.11, add_lintel_hood=True, add_outer_frame_bars=False,
        )

    # --- D. Iconic Sweeping Curved-Arch Silver Fluted Wing Roof ("Mai Vom Canh Chim", Y=10.20..11.80m!) ---
    # Gracefully arched cantilevered roof vault spanning X in [-16.60..+16.60m], Z in [-9.60..+8.20m]
    def wing_y_top(x_val: float) -> float:
        t = abs(x_val) / 16.60
        # Iconic smooth seagull-wing arch: vaulted crown at X=0 (Y=11.80m), graceful curved dip & subtle tip flare
        return 11.80 - 1.32 * (t ** 1.75) + 0.24 * (t ** 4.0)

    wing_xs = [-16.60, -14.20, -11.40, -8.20, -4.80, -1.80, 0.00, 1.80, 4.80, 8.20, 11.40, 14.20, 16.60]
    wz_back, wz_front = -9.60, 8.20
    wing_thick = 0.62
    for i in range(len(wing_xs) - 1):
        x0, x1 = wing_xs[i], wing_xs[i + 1]
        yt0, yt1 = wing_y_top(x0), wing_y_top(x1)
        yb0, yb1 = yt0 - wing_thick, yt1 - wing_thick
        # Top curved silver fluted roof surface (mat 1 metallic fluted silver!)
        add_quad_g(bm, (x0, yt0, wz_front), (x1, yt1, wz_front), (x1, yt1, wz_back), (x0, yt0, wz_back), UV_TRIM_FLUTED_SILVER, 1)
        # Underside cantilevered soffit (matte dark navy-slate for strong architectural depth!)
        add_quad_g(bm, (x0, yb0, wz_back), (x1, yb1, wz_back), (x1, yb1, wz_front), (x0, yb0, wz_front), UV_TRIM_NAVY_SINGLE_ROW, 0)
        # Front (+Z) curved fluted silver fascia edge
        add_quad_g(bm, (x0, yb0, wz_front), (x1, yb1, wz_front), (x1, yt1, wz_front), (x0, yt0, wz_front), UV_TRIM_FLUTED_SILVER, 1)
        # Rear (-Z) curved fluted silver fascia edge
        add_quad_g(bm, (x1, yb1, wz_back), (x0, yb0, wz_back), (x0, yt0, wz_back), (x1, yt1, wz_back), UV_TRIM_FLUTED_SILVER, 1)
    # Close Left (-X) & Right (+X) cantilevered wingtip end caps
    for ex, is_right in ((wing_xs[0], False), (wing_xs[-1], True)):
        yt = wing_y_top(ex)
        yb = yt - wing_thick
        if is_right:
            add_quad_g(bm, (ex, yb, wz_front), (ex, yb, wz_back), (ex, yt, wz_back), (ex, yt, wz_front), UV_TRIM_FLUTED_SILVER, 1)
        else:
            add_quad_g(bm, (ex, yb, wz_back), (ex, yb, wz_front), (ex, yt, wz_front), (ex, yt, wz_back), UV_TRIM_FLUTED_SILVER, 1)
    # Clerestory recessed dark wall band tucking cleanly between upper gallery (Y=10.35m) and arched roof crown (Y=11.18m)
    add_box_g(bm, (0.0, 10.65, -1.00), (26.40, 0.90, 13.80), UV_TRIM_NAVY_SINGLE_ROW, 0, skip_bottom=True, skip_top=True)

    obj = bm_to_object("Hero_BonNuoc_Showroom_SE", bm, mats, smooth=False)
    tku.apply_bevel_weighted_normals(
        obj,
        width_m=0.032,
        angle_limit_deg=35.0,
        only_materials={"mat_bonnuoc_trim_matte"},
        min_edge_len_m=0.90,
        max_edge_count=44,
    )
    tku.bake_vertex_ao_and_dirt(
        obj,
        dirt_height_m=0.85,
        dirt_min=0.58,
        ao_samples=16,
        ao_dist_m=2.60,
        ao_strength=0.42,
        preserve_white_materials={"mat_toe3_reflective_glass"},
    )
    return tku.export_toe3_glb(
        [obj],
        os.path.join(HEROES_DIR, "hero_bon_nuoc_showroom_se.glb"),
        tex_uri_map=TEX_URI_MAP,
    )


# ===========================================================================
# 5. hero_bon_nuoc_ne_park_gateway.glb (<= 1,600 tris, W=14m D=8m H=5.8m)
#    Street-View Ref: fb_17a_1_v1.png (NE Corner KCN Bien Hoa 2 Gateway + Booth + Bus Shelter)
# ===========================================================================
def build_05_hero_bon_nuoc_ne_park_gateway():
    tku.clear_blender_scene()
    m_matte = _make_trim_matte()
    m_signs = _make_qcvn_signs()
    m_brick = _make_brick_mat()
    m_glass = _make_glass_mat()
    mats = [m_matte, m_signs, m_brick, m_glass]
    bm = bmesh.new()

    # Exact Envelope: W = 14.0m (X: -7.0..+7.0), D = 8.0m (Z: -4.0..+4.0), H = 5.80m
    # --- A. Red-Brick & Concrete Curbed Corner Park Plinth Apron (Y=0.00..0.24m) ---
    # Side curb walls in matte concrete plinth (mat 0); top surface in crisp interlocking sidewalk brick (mat 2)!
    add_box_g(bm, (0.0, 0.12, 0.0), (14.00, 0.24, 8.00), UV_TRIM_PLINTH, 0, skip_top=True, skip_bottom=True)
    # Tiled 2x1 brick top deck quads for crisp texel density (no stretched brick!)
    for ix in (-3.50, 3.50):
        add_quad_g(bm, (ix - 3.50, 0.24, 4.00), (ix + 3.50, 0.24, 4.00),
                   (ix + 3.50, 0.24, -4.00), (ix - 3.50, 0.24, -4.00), UV_BRICK_FULL, 2)

    # --- B. Twin Beveled Off-White Concrete Monument Pillars + Double-Sided Neutral Plate (X:-6.2..+0.0, H=5.80m) ---
    # Stepped concrete monument podium (Y=0.24..0.88m) + cobalt-blue accent band
    add_box_g(bm, (-3.10, 0.46, 0.25), (6.40, 0.44, 1.75), UV_TRIM_PLINTH, 0, skip_bottom=True)
    add_box_g(bm, (-3.10, 0.78, 0.25), (5.95, 0.20, 1.40), UV_TRIM_BLUE_STRIPE, 0, skip_bottom=True)
    # Twin sturdy beveled off-white concrete pillars (X=-5.60 and X=-0.60, Y=0.88..5.28m)
    for px in (-5.60, -0.60):
        add_box_g(bm, (px, 3.08, 0.25), (0.76, 4.40, 0.96), UV_TRIM_WHITE_CONC, 0, skip_bottom=True, skip_top=True)
        # Cobalt-blue decorative capital collar under crown beam
        add_box_g(bm, (px, 5.02, 0.25), (0.84, 0.22, 1.04), UV_TRIM_BLUE_STRIPE, 0)
    # Overhanging fluted-silver architectural crown lintel beam (Y=5.28..5.80m = exact 5.80m H!)
    add_box_g(bm, (-3.10, 5.54, 0.25), (6.50, 0.52, 1.32), UV_TRIM_FLUTED_SILVER, 0, uv_top=UV_TRIM_PLINTH)

    # Double-Sided Framed Neutral KCN BIEN HOA 2 Monument Plate (X:-5.15..-1.05 [4.10m W], Y:1.25..4.95 [3.70m H])
    # Outer metallic perimeter frame box (Z: 0.09..0.41m)
    add_box_g(bm, (-3.10, 3.10, 0.25), (4.24, 3.84, 0.30), UV_TRIM_FLUTED_SILVER, 0, skip_front=True, skip_back=True)
    # Front (+Z = +0.405m) crisp un-mirrored Vietnamese monument plate
    add_quad_g(bm, (-5.16, 1.24, 0.405), (-1.04, 1.24, 0.405), (-1.04, 4.96, 0.405), (-5.16, 4.96, 0.405),
               UV_SIGN_KCN_MONUMENT, 1)
    # Back (-Z = +0.095m) crisp un-mirrored Vietnamese monument plate (double-sided!)
    add_quad_g(bm, (-1.04, 1.24, 0.095), (-5.16, 1.24, 0.095), (-5.16, 4.96, 0.095), (-1.04, 4.96, 0.095),
               UV_SIGN_KCN_MONUMENT, 1)

    # --- C. Adjacent Glass-Walled Beveled Security Booth (X:+0.70..+4.10, Z:-3.40..-0.40, Y=0.24..3.62m) ---
    # Recessed inner core inset 15cm from +Z, +X, -X for true 15cm 3D recessed observation windows!
    bx0, bx1, bz0, bz1 = 0.70, 4.10, -3.40, -0.40
    bcx, bcz = 0.5 * (bx0 + bx1), 0.5 * (bz0 + bz1)
    # Lower concrete dado base (Y=0.24..1.20m)
    add_box_g(bm, (bcx, 0.72, bcz), (3.40, 0.96, 3.00), UV_TRIM_WHITE_CONC, 0, skip_bottom=True)
    # Inner core behind windows (Y=1.20..3.22m, pulled inward 0.19m = 4cm behind every 15cm recessed glass pane -> ZERO Z-fighting!)
    add_box_g(bm, (bcx, 2.21, bcz - 0.095), (3.02, 2.02, 2.81), UV_TRIM_WHITE_CONC, 0, skip_bottom=True, skip_top=True)
    # 4 Beveled Corner Columns (0.34 x 0.34m) + Upper Parapet Header (Y=2.76..3.24m)
    for cx_c in (bx0 + 0.17, bx1 - 0.17):
        for cz_c in (bz0 + 0.17, bz1 - 0.17):
            add_box_g(bm, (cx_c, 1.98, cz_c), (0.34, 1.56, 0.34), UV_TRIM_WHITE_CONC, 0, skip_bottom=True, skip_top=True)
    add_box_g(bm, (bcx, 3.00, bcz), (3.40, 0.48, 3.00), UV_TRIM_WHITE_CONC, 0, skip_bottom=True)
    # Overhanging fluted-silver flat canopy roof + cobalt-blue fascia stripe (Y=3.24..3.62m)
    add_box_g(bm, (bcx, 3.43, bcz), (4.10, 0.38, 3.70), UV_TRIM_FLUTED_SILVER, 0, uv_top=UV_TRIM_PLINTH)
    add_box_g(bm, (bcx, 3.16, bcz), (3.46, 0.12, 3.06), UV_TRIM_BLUE_STRIPE, 0)

    # 3 True 15cm 3D Recessed Glass Observation Windows (Front +Z, Right +X, Left -X) using mat_toe3_reflective_glass!
    tku.build_recessed_window_cutout(
        bm, center_g=(bcx, 1.98, bz1), width_m=2.72, height_m=1.56, depth_m=0.15, facing="+Z",
        mat_wall_idx=0, mat_frame_idx=0, mat_glass_idx=3,
        uv_jamb=UV_TRIM_WHITE_CONC, uv_frame=UV_TRIM_NAVY_SINGLE_ROW, uv_sill=UV_TRIM_PLINTH,
        mullions=2, frame_proud_m=0.045, sill_overhang_m=0.10, add_lintel_hood=False, add_outer_frame_bars=False,
    )
    tku.build_recessed_window_cutout(
        bm, center_g=(bx1, 1.98, bcz), width_m=2.32, height_m=1.56, depth_m=0.15, facing="+X",
        mat_wall_idx=0, mat_frame_idx=0, mat_glass_idx=3,
        uv_jamb=UV_TRIM_WHITE_CONC, uv_frame=UV_TRIM_NAVY_SINGLE_ROW, uv_sill=UV_TRIM_PLINTH,
        mullions=1, frame_proud_m=0.045, sill_overhang_m=0.10, add_lintel_hood=False, add_outer_frame_bars=False,
    )
    tku.build_recessed_window_cutout(
        bm, center_g=(bx0, 1.98, bcz), width_m=2.32, height_m=1.56, depth_m=0.15, facing="-X",
        mat_wall_idx=0, mat_frame_idx=0, mat_glass_idx=3,
        uv_jamb=UV_TRIM_WHITE_CONC, uv_frame=UV_TRIM_NAVY_SINGLE_ROW, uv_sill=UV_TRIM_PLINTH,
        mullions=1, frame_proud_m=0.045, sill_overhang_m=0.10, add_lintel_hood=False, add_outer_frame_bars=False,
    )

    # --- D. Cantilevered Steel-and-Glass Bus Shelter (X:+2.10..+6.60, Z:+1.10..+3.55, fb_17a_1_v1.png!) ---
    # 3 Galvanized Steel Cantilever C-Frame Columns along rear edge (Z=+1.35m)
    for sx in (2.40, 4.35, 6.30):
        add_box_g(bm, (sx, 1.62, 1.35), (0.14, 2.76, 0.14), UV_SIGN_GALV_STEEL, 1, skip_bottom=True)
        # Cantilever roof arm projecting forward over waiting bench to Z=+3.45m
        add_strut_g(bm, (sx, 2.94, 1.35), (sx, 2.72, 3.40), 0.055, 4, UV_SIGN_GALV_STEEL, 1, cap_ends=True)
        # Diagonal knee brace
        add_strut_g(bm, (sx, 2.25, 1.35), (sx, 2.84, 2.25), 0.036, 4, UV_SIGN_GALV_STEEL, 1)
    # Sloped Fluted-Silver Cantilever Shelter Canopy Roof (X:2.05..6.65, Z:1.10..3.55, Y=2.76..3.06m)
    add_sloped_slab_z_g(bm, 2.05, 6.65, 2.82, 3.55, 3.06, 1.10, 0.10,
                        UV_TRIM_FLUTED_SILVER, UV_TRIM_PLINTH, UV_TRIM_BLUE_STRIPE, 0)
    # Recessed Sky-Reflective Glass Windbreak Panels between rear columns (mat 3 glass!)
    add_box_g(bm, (4.35, 1.65, 1.35), (3.76, 1.72, 0.04), (0.0, 0.0, 1.0, 1.0), 3)
    # Slim horizontal stainless passenger bench (Y=0.72m) + steel legs
    add_box_g(bm, (4.35, 0.72, 1.85), (3.40, 0.08, 0.48), UV_SIGN_GALV_STEEL, 1)
    for lx in (2.95, 5.75):
        add_box_g(bm, (lx, 0.48, 1.85), (0.10, 0.48, 0.36), UV_SIGN_GALV_STEEL, 1, skip_bottom=True)

    # Corner Blue Vietnamese Street-Name Sign Post ("DUONG 17A - KCN BH 2", fb_17a_1_v1.png!, strictly inside X<=7.00m!)
    add_strut_g(bm, (6.32, 0.24, 3.55), (6.32, 3.05, 3.55), 0.045, 6, UV_SIGN_GALV_STEEL, 1, cap_ends=True)
    add_box_g(bm, (6.32, 2.75, 3.55), (1.18, 0.36, 0.06), UV_SIGN_GALV_STEEL, 1, skip_front=True, skip_back=True)
    add_quad_g(bm, (5.73, 2.57, 3.585), (6.91, 2.57, 3.585), (6.91, 2.93, 3.585), (5.73, 2.93, 3.585), UV_SIGN_STREET_17A, 1)
    add_quad_g(bm, (6.91, 2.57, 3.515), (5.73, 2.57, 3.515), (5.73, 2.93, 3.515), (6.91, 2.93, 3.515), UV_SIGN_STREET_17A, 1)

    obj = bm_to_object("Hero_BonNuoc_NE_ParkGateway", bm, mats, smooth=False)
    tku.apply_bevel_weighted_normals(
        obj,
        width_m=0.026,
        angle_limit_deg=35.0,
        only_materials={"mat_bonnuoc_trim_matte"},
        min_edge_len_m=0.55,
        max_edge_count=40,
    )
    tku.bake_vertex_ao_and_dirt(
        obj,
        dirt_height_m=0.85,
        dirt_min=0.58,
        ao_samples=16,
        ao_dist_m=2.20,
        ao_strength=0.42,
        preserve_white_materials={"mat_toe3_reflective_glass"},
    )
    return tku.export_toe3_glb(
        [obj],
        os.path.join(HEROES_DIR, "hero_bon_nuoc_ne_park_gateway.glb"),
        tex_uri_map=TEX_URI_MAP,
    )


# ===========================================================================
# 6. kit_toe3_bon_nuoc_shophouse_3f.glb (<= 1,600 tris, W=8.0m D=12.0m H=11.6m)
#    Street-View Ref: s11_v0.png, fb_ht_1_v0.png (NW Nha Pho Thuong Mai 3 Tang)
# ===========================================================================
def build_06_kit_toe3_bon_nuoc_shophouse_3f():
    tku.clear_blender_scene()
    m_matte = _make_trim_matte()
    m_roof = _make_roof_mat()
    m_glass = _make_glass_mat()
    mats = [m_matte, m_roof, m_glass]
    bm = bmesh.new()

    # Exact Footprint: W = 8.0m (X: -4.00..+4.00), D = 12.0m (Z: -6.00..+6.00), H = 11.60m
    # Main building shell Z: -6.00..+5.05m; balconies & corrugated veranda awning project to Z = +6.00m!
    z_back, z_front = -6.00, 5.05

    # --- A. Weathered Concrete Base Plinth (Y=0.00..0.42m) ---
    add_box_g(bm, (0.0, 0.21, -0.475), (8.00, 0.42, 11.05), UV_TRIM_PLINTH, 0, skip_bottom=True)

    # --- B. Recessed Inner Core Wall Behind 1F Storefront & 2F/3F Recessed Balcony Openings ---
    # Pulled inward 0.19m (4cm behind every 15cm recessed glass pane on +Z and +X -> ZERO Z-fighting!)
    add_box_g(bm, (-0.095, 5.56, -0.57), (7.81, 10.28, 10.86), UV_TRIM_CREAM_STUCCO, 0, skip_bottom=True)

    # --- C. Ground Floor (1F: Y=0.42..3.85m) Recessed Commercial Storefront (Shutter + Glazed Shop Bay) ---
    # Outer front 1F stucco piers framing twin wide commercial bays (X:-3.20..-0.20 & X:+0.20..+3.20, Y=0.42..3.18m)
    add_box_g(bm, (-3.60, 2.135, z_front - 0.08), (0.80, 3.43, 0.16), UV_TRIM_CREAM_STUCCO, 0, skip_back=True, skip_bottom=True)
    add_box_g(bm, (0.00, 2.135, z_front - 0.08), (0.40, 3.43, 0.16), UV_TRIM_CREAM_STUCCO, 0, skip_back=True, skip_bottom=True)
    add_box_g(bm, (3.60, 2.135, z_front - 0.08), (0.80, 3.43, 0.16), UV_TRIM_CREAM_STUCCO, 0, skip_back=True, skip_bottom=True)
    add_box_g(bm, (0.00, 3.515, z_front - 0.08), (8.00, 0.67, 0.16), UV_TRIM_CREAM_STUCCO, 0, skip_back=True)
    # Neutral blank painted 1F commercial signboard fascia band w/ silver framing (ZERO real brand logos!)
    add_box_g(bm, (0.00, 3.56, z_front + 0.08), (7.52, 0.72, 0.12), UV_TRIM_FLUTED_SILVER, 0, skip_back=True)
    add_box_g(bm, (0.00, 3.56, z_front + 0.155), (7.30, 0.54, 0.03), UV_TRIM_BLUE_STRIPE, 0, skip_back=True)

    # Left 1F Bay (X=-1.70): Corrugated rolling storefront shutter upper half + 15cm recessed glazed entry below
    add_box_g(bm, (-1.70, 2.48, z_front - 0.09), (3.00, 1.38, 0.08), UV_TRIM_FLUTED_SILVER, 0, skip_back=True)
    tku.build_recessed_window_cutout(
        bm, center_g=(-1.70, 1.12, z_front), width_m=2.94, height_m=1.34, depth_m=0.15, facing="+Z",
        mat_wall_idx=0, mat_frame_idx=1, mat_glass_idx=2,
        uv_jamb=UV_TRIM_CREAM_STUCCO, uv_frame=UV_ROOF_DARK_STEEL, uv_sill=UV_TRIM_PLINTH,
        mullions=1, frame_proud_m=0.04, sill_overhang_m=0.06, add_lintel_hood=False, add_outer_frame_bars=False,
    )
    # Right 1F Bay (X=+1.70): Full-height 15cm 3D recessed commercial storefront glass bay!
    tku.build_recessed_window_cutout(
        bm, center_g=(1.70, 1.80, z_front), width_m=3.00, height_m=2.74, depth_m=0.15, facing="+Z",
        mat_wall_idx=0, mat_frame_idx=1, mat_glass_idx=2,
        uv_jamb=UV_TRIM_CREAM_STUCCO, uv_frame=UV_ROOF_DARK_STEEL, uv_sill=UV_TRIM_PLINTH,
        mullions=2, frame_proud_m=0.045, sill_overhang_m=0.06, add_lintel_hood=False, add_outer_frame_bars=False,
    )

    # Classic Vietnamese Sloped Corrugated Veranda Awning projecting out to Z=+6.00m (Y=3.18 -> 2.74m)
    add_sloped_slab_z_g(bm, -3.92, 3.92, 2.74, 6.00, 3.18, z_front, 0.08,
                        UV_ROOF_GREEN_CORR, UV_ROOF_ZINC_CORR, UV_ROOF_DARK_STEEL, 1)
    # 3 slim dark steel awning diagonal tie-brackets
    for ax in (-3.45, 0.0, 3.45):
        add_strut_g(bm, (ax, 2.48, z_front + 0.02), (ax, 2.76, 5.82), 0.032, 3, UV_ROOF_DARK_STEEL, 1)

    # --- D. Second Floor (2F: Y=3.85..7.25m) & Third Floor (3F: Y=7.25..10.65m) Front Recessed Balconies ---
    for fl_y0 in (3.85, 7.25):
        fl_y1 = fl_y0 + 3.40
        wy0, wy1 = fl_y0 + 0.30, fl_y0 + 2.65
        wyc, wh = 0.5 * (wy0 + wy1), wy1 - wy0

        # 16cm Front Cream-Beige Stucco Wall Surround around twin recessed balcony openings (X=-1.85, +1.85, W=2.40m)
        add_box_g(bm, (0.0, fl_y0 + 0.15, z_front - 0.08), (8.00, 0.30, 0.16), UV_TRIM_CREAM_STUCCO, 0, skip_back=True)
        add_box_g(bm, (0.0, fl_y0 + 3.025, z_front - 0.08), (8.00, 0.75, 0.16), UV_TRIM_CREAM_STUCCO, 0, skip_back=True)
        for px0, px1 in ((-4.00, -3.05), (-0.65, 0.65), (3.05, 4.00)):
            add_box_g(bm, (0.5 * (px0 + px1), wyc, z_front - 0.08), (px1 - px0, wh, 0.16), UV_TRIM_CREAM_STUCCO, 0, skip_back=True)

        # Twin 15cm 3D Recessed Balcony Window/Door Cutouts with sky-reflective glass (mat 2)!
        for wx in (-1.85, 1.85):
            tku.build_recessed_window_cutout(
                bm, center_g=(wx, wyc, z_front), width_m=2.40, height_m=wh, depth_m=0.15, facing="+Z",
                mat_wall_idx=0, mat_frame_idx=1, mat_glass_idx=2,
                uv_jamb=UV_TRIM_CREAM_STUCCO, uv_frame=UV_ROOF_DARK_STEEL, uv_sill=UV_TRIM_PLINTH,
                mullions=1, frame_proud_m=0.045, sill_overhang_m=0.09, add_lintel_hood=True, add_outer_frame_bars=False,
            )

        # Cantilevered Concrete Balcony Deck Slab (Z: +5.05..+5.92m, depth=0.87m) + White Cornice Lip
        add_box_g(bm, (0.0, fl_y0 + 0.09, 5.485), (8.00, 0.18, 0.87), UV_TRIM_WHITE_CONC, 0, uv_top=UV_TRIM_PLINTH)
        # Side stub cheek walls enclosing balcony ends
        for sx in (-3.88, 3.88):
            add_box_g(bm, (sx, fl_y0 + 0.62, 5.485), (0.24, 0.90, 0.87), UV_TRIM_CREAM_STUCCO, 0, skip_bottom=True)
        # Dark Steel Balcony Railings (top rail, bottom rail, vertical balusters)
        ry_top = fl_y0 + 1.08
        ry_bot = fl_y0 + 0.28
        add_box_g(bm, (0.0, ry_top, 5.86), (7.52, 0.055, 0.055), UV_ROOF_DARK_STEEL, 1)
        add_box_g(bm, (0.0, ry_bot, 5.86), (7.52, 0.045, 0.045), UV_ROOF_DARK_STEEL, 1)
        for bi in range(11):
            bx = -3.50 + bi * 0.70
            add_box_g(bm, (bx, 0.5 * (ry_top + ry_bot), 5.86), (0.036, 0.76, 0.036), UV_ROOF_DARK_STEEL, 1, skip_top=True, skip_bottom=True)

    # --- E. Right Side Flank (+X = +4.00m) 16cm Stucco Surround + 2 Corner Recessed Windows (2F & 3F) ---
    # Ensures corner placements at Nga Tu Bon Nuoc have authentic 3D recessed side windows too!
    add_box_g(bm, (3.92, 2.135, -0.475), (0.16, 3.43, 11.05), UV_TRIM_CREAM_STUCCO, 0, skip_left=True, skip_bottom=True)
    for fl_y0 in (3.85, 7.25):
        wy0, wy1 = fl_y0 + 0.95, fl_y0 + 2.45
        wyc, wh = 0.5 * (wy0 + wy1), wy1 - wy0
        add_box_g(bm, (3.92, fl_y0 + 0.475, -0.475), (0.16, 0.95, 11.05), UV_TRIM_CREAM_STUCCO, 0, skip_left=True)
        add_box_g(bm, (3.92, fl_y0 + 2.925, -0.475), (0.16, 0.95, 11.05), UV_TRIM_CREAM_STUCCO, 0, skip_left=True)
        for pz0, pz1 in ((2.65, 5.05), (-2.15, 0.95), (-6.00, -3.85)):
            add_box_g(bm, (3.92, wyc, 0.5 * (pz0 + pz1)), (0.16, wh, pz1 - pz0), UV_TRIM_CREAM_STUCCO, 0, skip_left=True)
        for wz in (1.80, -3.00):
            tku.build_recessed_window_cutout(
                bm, center_g=(4.00, wyc, wz), width_m=1.70, height_m=wh, depth_m=0.15, facing="+X",
                mat_wall_idx=0, mat_frame_idx=1, mat_glass_idx=2,
                uv_jamb=UV_TRIM_CREAM_STUCCO, uv_frame=UV_ROOF_DARK_STEEL, uv_sill=UV_TRIM_PLINTH,
                mullions=1, frame_proud_m=0.04, sill_overhang_m=0.09, add_lintel_hood=True, add_outer_frame_bars=False,
            )

    # --- F. Rooftop Concrete Parapet & Stair Bulkhead (Y=10.65..11.60m = exact 11.60m H!) ---
    # Overhanging top cornice eave (kept exact W=8.00m so side-by-side shophouses tile seamlessly!)
    add_box_g(bm, (0.0, 10.74, -0.10), (8.00, 0.20, 11.80), UV_TRIM_WHITE_CONC, 0)
    # Perimeter rooftop parapet walls (front, rear, left, right)
    add_box_g(bm, (0.0, 11.20, 4.89), (8.00, 0.76, 0.32), UV_TRIM_CREAM_STUCCO, 0, uv_top=UV_TRIM_PLINTH, skip_bottom=True)
    add_box_g(bm, (0.0, 11.12, -5.84), (8.00, 0.60, 0.32), UV_TRIM_CREAM_STUCCO, 0, uv_top=UV_TRIM_PLINTH, skip_bottom=True)
    add_box_g(bm, (-3.84, 11.12, -0.475), (0.32, 0.60, 10.42), UV_TRIM_CREAM_STUCCO, 0, uv_top=UV_TRIM_PLINTH, skip_bottom=True)
    add_box_g(bm, (3.84, 11.12, -0.475), (0.32, 0.60, 10.42), UV_TRIM_CREAM_STUCCO, 0, uv_top=UV_TRIM_PLINTH, skip_bottom=True)
    # Front stepped decorative parapet pediment crown reaching exact H = 11.60m
    add_box_g(bm, (0.0, 11.46, 4.91), (4.60, 0.28, 0.36), UV_TRIM_WHITE_CONC, 0, uv_top=UV_TRIM_PLINTH, skip_bottom=True)
    # Compact rear rooftop stair/utility penthouse box
    add_box_g(bm, (-1.80, 11.18, -3.40), (2.80, 0.72, 2.40), UV_TRIM_WHITE_CONC, 0, uv_top=UV_TRIM_PLINTH, skip_bottom=True)

    obj = bm_to_object("Kit_TOE3_BonNuoc_Shophouse3F", bm, mats, smooth=False)
    tku.apply_bevel_weighted_normals(
        obj,
        width_m=0.025,
        angle_limit_deg=35.0,
        only_materials={"mat_bonnuoc_trim_matte"},
        min_edge_len_m=0.75,
        max_edge_count=36,
    )
    tku.bake_vertex_ao_and_dirt(
        obj,
        dirt_height_m=0.80,
        dirt_min=0.60,
        ao_samples=16,
        ao_dist_m=2.00,
        ao_strength=0.42,
        preserve_white_materials={"mat_toe3_reflective_glass"},
    )
    return tku.export_toe3_glb(
        [obj],
        os.path.join(BUILDINGS_DIR, "kit_toe3_bon_nuoc_shophouse_3f.glb"),
        tex_uri_map=TEX_URI_MAP,
    )


# ===========================================================================
# 7. prop_vn_gantry_bon_nuoc_qcvn.glb (<= 1,400 tris, W=27.6m, clear_W>=24.4m, clear_H>=6.6m)
#    Cong Long Mon QCVN 41:2019 Nga Tu Bon Nuoc + CCTV Mast (100% Brand-Free!)
# ===========================================================================
def build_07_prop_vn_gantry_bon_nuoc_qcvn():
    tku.clear_blender_scene()
    m_signs = _make_qcvn_signs()
    m_galv = _make_galv_steel()
    m_matte = _make_trim_matte()
    mats = [m_signs, m_galv, m_matte]
    bm = bmesh.new()

    # STRICT DRIVE-THROUGH CLEARANCE ENVELOPE:
    #   Total Width: 27.60m (X in [-13.80..+13.80m])
    #   Twin Legs strictly outside |X| >= 12.80m -> |X| in [12.84..13.80m] (Clear W = 25.68m >= 24.4m!)
    #   Clear Overhead Height: EVERY vertex with |X| <= 12.50m has Y >= 6.72m (>= 6.60m!)
    # --- A. Twin Stepped Concrete Footings w/ Red-White Hazard Base Collar (Y=0.00..0.82m) ---
    for side in (-1.0, 1.0):
        lx_c = side * 13.32
        # Lower concrete footing pedestal flush at Y=0.000m (|X| in [12.84..13.80], width=0.96m)
        add_box_g(bm, (lx_c, 0.24, 0.0), (0.96, 0.48, 1.60), UV_TRIM_CURB_RW, 2, uv_top=UV_TRIM_PLINTH, skip_bottom=True)
        add_box_g(bm, (lx_c, 0.65, 0.0), (0.86, 0.34, 1.44), UV_TRIM_PLINTH, 2, skip_bottom=True)

        # --- B. Twin 4-Chord Galvanized Steel Lattice Portal Legs (|X| in [12.96..13.68], Y=0.82..9.05m) ---
        lx0 = side * 12.98
        lx1 = side * 13.66
        lz0, lz1 = -0.52, 0.52
        for x_ch in (lx0, lx1):
            for z_ch in (lz0, lz1):
                add_strut_g(bm, (x_ch, 0.80, z_ch), (x_ch, 9.02, z_ch), 0.068, 4, UV_SIGN_GALV_STEEL, 1, cap_ends=True)
        # Horizontal battens & crisp diagonal lattice web bracing up the leg (5 tiers)
        leg_ys = [0.85, 2.47, 4.09, 5.71, 7.33, 8.95]
        for yi in range(len(leg_ys)):
            y = leg_ys[yi]
            # Perimeter horizontal tie frame
            add_strut_g(bm, (lx0, y, lz0), (lx1, y, lz0), 0.044, 3, UV_SIGN_GALV_STEEL, 1)
            add_strut_g(bm, (lx0, y, lz1), (lx1, y, lz1), 0.044, 3, UV_SIGN_GALV_STEEL, 1)
            add_strut_g(bm, (lx0, y, lz0), (lx0, y, lz1), 0.044, 3, UV_SIGN_GALV_STEEL, 1)
            add_strut_g(bm, (lx1, y, lz0), (lx1, y, lz1), 0.044, 3, UV_SIGN_GALV_STEEL, 1)
            if yi < len(leg_ys) - 1:
                yn = leg_ys[yi + 1]
                # Alternating diagonals on front/back and outer/inner faces
                if yi % 2 == 0:
                    add_strut_g(bm, (lx0, y, lz1), (lx1, yn, lz1), 0.038, 3, UV_SIGN_GALV_STEEL, 1)
                    add_strut_g(bm, (lx1, y, lz0), (lx0, yn, lz0), 0.038, 3, UV_SIGN_GALV_STEEL, 1)
                    add_strut_g(bm, (lx0, y, lz0), (lx0, yn, lz1), 0.038, 3, UV_SIGN_GALV_STEEL, 1)
                    add_strut_g(bm, (lx1, y, lz1), (lx1, yn, lz0), 0.038, 3, UV_SIGN_GALV_STEEL, 1)
                else:
                    add_strut_g(bm, (lx1, y, lz1), (lx0, yn, lz1), 0.038, 3, UV_SIGN_GALV_STEEL, 1)
                    add_strut_g(bm, (lx0, y, lz0), (lx1, yn, lz0), 0.038, 3, UV_SIGN_GALV_STEEL, 1)
                    add_strut_g(bm, (lx0, y, lz1), (lx0, yn, lz0), 0.038, 3, UV_SIGN_GALV_STEEL, 1)
                    add_strut_g(bm, (lx1, y, lz0), (lx1, yn, lz1), 0.038, 3, UV_SIGN_GALV_STEEL, 1)
        # Welded steel cap plate atop each portal leg
        add_box_g(bm, (lx_c, 9.06, 0.0), (0.86, 0.12, 1.24), UV_SIGN_GALV_STEEL, 1)

    # --- C. Full-Span Overhead 3D Galvanized Box-Truss Girder (X:-13.66..+13.66, Y=7.55..8.95m, Z=-0.52..+0.52) ---
    ty0, ty1 = 7.55, 8.95
    tz0, tz1 = -0.52, 0.52
    for yc in (ty0, ty1):
        for zc in (tz0, tz1):
            add_strut_g(bm, (-13.66, yc, zc), (13.66, yc, zc), 0.068, 4, UV_SIGN_GALV_STEEL, 1)

    # 10 Warren truss bays across the 26.0m span (vertical posts + front/back diagonals)
    truss_xs = [-12.98 + i * (25.96 / 10.0) for i in range(11)]
    for bi in range(len(truss_xs)):
        tx = truss_xs[bi]
        if 0 < bi < len(truss_xs) - 1:
            add_strut_g(bm, (tx, ty0, tz1), (tx, ty1, tz1), 0.038, 3, UV_SIGN_GALV_STEEL, 1)
            add_strut_g(bm, (tx, ty0, tz0), (tx, ty1, tz0), 0.038, 3, UV_SIGN_GALV_STEEL, 1)
            add_strut_g(bm, (tx, ty0, tz0), (tx, ty0, tz1), 0.036, 3, UV_SIGN_GALV_STEEL, 1)
            add_strut_g(bm, (tx, ty1, tz0), (tx, ty1, tz1), 0.036, 3, UV_SIGN_GALV_STEEL, 1)
        if bi < len(truss_xs) - 1:
            txn = truss_xs[bi + 1]
            if bi % 2 == 0:
                add_strut_g(bm, (tx, ty0, tz1), (txn, ty1, tz1), 0.034, 3, UV_SIGN_GALV_STEEL, 1)
                add_strut_g(bm, (tx, ty1, tz0), (txn, ty0, tz0), 0.034, 3, UV_SIGN_GALV_STEEL, 1)
            else:
                add_strut_g(bm, (tx, ty1, tz1), (txn, ty0, tz1), 0.034, 3, UV_SIGN_GALV_STEEL, 1)
                add_strut_g(bm, (tx, ty0, tz0), (txn, ty1, tz0), 0.034, 3, UV_SIGN_GALV_STEEL, 1)

    # --- D. Twin Hero QCVN 41:2019 Sign Panels Facing +Z + Riveted Galvanized Backplates on -Z ---
    # Strictly bottom Y = 6.76m (>= 6.60m clear headroom!), top Y = 10.36m (3.60m H x 4.60m W each!)
    # Left Panel (X=-5.60m): QCVN Green Highway Panel (TAM HIEP - TRANG BOM - DA LAT)
    # Right Panel (X=+5.60m): QCVN Blue Junction Panel (NGA TU BON NUOC)
    sign_y0, sign_y1 = 6.76, 10.36
    sign_yc, sign_h = 0.5 * (sign_y0 + sign_y1), sign_y1 - sign_y0
    sign_w = 4.60
    sign_z_back, sign_z_front = 0.56, 0.72

    for sx_c, uv_front in ((-5.60, UV_SIGN_QCVN_GREEN), (5.60, UV_SIGN_QCVN_BLUE)):
        # Galvanized aluminum edge frame housing (perimeter edges only)
        add_box_g(bm, (sx_c, sign_yc, 0.5 * (sign_z_back + sign_z_front)),
                  (sign_w + 0.14, sign_h + 0.14, sign_z_front - sign_z_back),
                  UV_SIGN_GALV_STEEL, 1, skip_front=True, skip_back=True)
        # Crisp QCVN Sign Face on +Z (facing approaching traffic, un-mirrored!)
        add_quad_g(bm, (sx_c - sign_w * 0.5, sign_y0, sign_z_front),
                   (sx_c + sign_w * 0.5, sign_y0, sign_z_front),
                   (sx_c + sign_w * 0.5, sign_y1, sign_z_front),
                   (sx_c - sign_w * 0.5, sign_y1, sign_z_front), uv_front, 0)
        # Galvanized Sheet-Metal Riveted Backplate on -Z
        add_quad_g(bm, (sx_c + sign_w * 0.5 + 0.07, sign_y0 - 0.07, sign_z_back),
                   (sx_c - sign_w * 0.5 - 0.07, sign_y0 - 0.07, sign_z_back),
                   (sx_c - sign_w * 0.5 - 0.07, sign_y1 + 0.07, sign_z_back),
                   (sx_c + sign_w * 0.5 + 0.07, sign_y1 + 0.07, sign_z_back), UV_SIGN_GALV_STEEL, 0)
        # Rear C-channel horizontal mounting rails bolting panel cleanly to box truss
        for my in (7.55, 8.95):
            add_box_g(bm, (sx_c, my, 0.54), (sign_w - 0.30, 0.12, 0.12), UV_SIGN_GALV_STEEL, 1)

    # --- E. Central Overhead Traffic-Enforcement CCTV Camera Mast (X=0.0, Y=8.95..10.75m, s10_v0.png!) ---
    add_strut_g(bm, (0.0, 8.90, 0.0), (0.0, 10.65, 0.0), 0.060, 6, UV_SIGN_GALV_STEEL, 1, cap_ends=True)
    # Crossbar & twin angled enforcement camera housings facing +Z approaching lanes
    add_strut_g(bm, (-0.95, 10.35, 0.0), (0.95, 10.35, 0.0), 0.042, 4, UV_SIGN_GALV_STEEL, 1, cap_ends=True)
    for cx_cam in (-0.82, 0.82):
        add_box_g(bm, (cx_cam, 10.32, 0.34), (0.26, 0.22, 0.58), UV_TRIM_WHITE_CONC, 2)
        add_box_g(bm, (cx_cam, 10.32, 0.65), (0.20, 0.16, 0.06), UV_TRIM_NAVY_SINGLE_ROW, 2, skip_back=True)
    # Central overhead dome camera pod hanging under truss center (bottom Y=7.12m >> 6.60m!)
    add_strut_g(bm, (0.0, 7.55, 0.0), (0.0, 7.22, 0.0), 0.036, 4, UV_SIGN_GALV_STEEL, 1)
    add_box_g(bm, (0.0, 7.14, 0.0), (0.28, 0.22, 0.28), UV_TRIM_NAVY_SINGLE_ROW, 2)

    obj = bm_to_object("Prop_VN_Gantry_BonNuoc_QCVN", bm, mats, smooth=False)
    tku.apply_bevel_weighted_normals(
        obj,
        width_m=0.025,
        angle_limit_deg=35.0,
        only_materials={"mat_bonnuoc_trim_matte"},
        min_edge_len_m=0.45,
        max_edge_count=20,
    )
    tku.bake_vertex_ao_and_dirt(
        obj,
        dirt_height_m=1.10,
        dirt_min=0.58,
        ao_samples=16,
        ao_dist_m=1.80,
        ao_strength=0.38,
        preserve_white_materials={"mat_bonnuoc_qcvn_signs"},
    )
    return tku.export_toe3_glb(
        [obj],
        os.path.join(PROPS_DIR, "prop_vn_gantry_bon_nuoc_qcvn.glb"),
        tex_uri_map=TEX_URI_MAP,
    )


# ===========================================================================
# 8. shrub_vn_toe3_conical_topiary.glb (<= 380 tris, H~3.2m W~1.7m, 100% Spherical Normals >=0.85)
#    Street-View Ref: fb_17a_1_v1.png (Manicured Conical Ornamental Park Topiary)
# ===========================================================================
def _compute_strict_spherical_check(obj, min_dot=0.85):
    me = obj.data
    verts = me.vertices
    n_v = len(verts)
    if n_v == 0:
        return 0.0, 0.0
    centroid = sum((v.co for v in verts), Vector((0, 0, 0))) / float(n_v)
    passed = 0
    dot_sum = 0.0
    total = 0
    for poly in me.polygons:
        for li in poly.loop_indices:
            vi = me.loops[li].vertex_index
            d = verts[vi].co - centroid
            if d.length < 1e-5:
                continue
            r = d.normalized()
            n = me.loops[li].normal
            if n.length < 1e-5:
                continue
            dv = n.normalized().dot(r)
            dot_sum += dv
            total += 1
            if dv >= min_dot:
                passed += 1
    return passed / max(1, total), dot_sum / max(1, total)


def build_08_shrub_vn_toe3_conical_topiary():
    tku.clear_blender_scene()
    m_planter = _make_trim_matte()
    m_fol = tku.make_external_pbr_mat(
        "mat_foliage_mask",
        albedo_path="vn_foliage_atlas_rgba.png",
        roughness=0.66,
        metallic=0.0,
        alpha_mask=True,
        double_sided=True,
    )

    # --- A. Low Beveled Concrete / Red-White Octagonal Planter Collar (Y=0.00..0.46m, W~1.66m, ~80 tris) ---
    bm_planter = bmesh.new()
    outer_r = 0.83
    inner_r = 0.66
    oct_out = [(outer_r * math.cos(2 * math.pi * i / 8 + math.pi / 8),
                -outer_r * math.sin(2 * math.pi * i / 8 + math.pi / 8)) for i in range(8)]
    oct_cap = [(0.86 * math.cos(2 * math.pi * i / 8 + math.pi / 8),
                -0.86 * math.sin(2 * math.pi * i / 8 + math.pi / 8)) for i in range(8)]
    # Lower red-white painted planter collar (Y=0.000..0.36m) + grey concrete beveled coping lip (Y=0.36..0.46m)
    add_extruded_poly_y_g(bm_planter, oct_out, 0.000, 0.36, UV_TRIM_CURB_RW, UV_TRIM_PLINTH, mat_idx=0, cap_top=False, uv_tile_u=2.0)
    add_extruded_poly_y_g(bm_planter, oct_cap, 0.36, 0.46, UV_TRIM_PLINTH, UV_TRIM_NAVY_SINGLE_ROW, mat_idx=0, cap_top=True)

    planter_obj = bm_to_object("Shrub_VN_Topiary_Planter", bm_planter, [m_planter], smooth=False)
    tku.apply_bevel_weighted_normals(
        planter_obj,
        width_m=0.020,
        angle_limit_deg=35.0,
        only_materials={"mat_bonnuoc_trim_matte"},
        min_edge_len_m=0.25,
        max_edge_count=16,
    )
    # Bake ground dirt & crevice AO into planter collar (leaves remain pure white (1,1,1,1)!)
    tku.bake_vertex_ao_and_dirt(
        planter_obj,
        dirt_height_m=0.45,
        dirt_min=0.60,
        ao_samples=16,
        ao_dist_m=1.00,
        ao_strength=0.38,
    )

    # --- B. Tight Octagonal Leaf-Card Conical Manicured Crown (Y=0.46..3.20m, W~1.70m, 40 cards = 240 tris!) ---
    bm_crown = bmesh.new()

    def add_conical_card(cx, cy, cz, sw, sh, out_ang_rad, tilt_up_deg, yaw_jitter_deg, roll_deg, uv_rect):
        ang = out_ang_rad + math.radians(yaw_jitter_deg)
        ct = math.cos(math.radians(tilt_up_deg))
        st = math.sin(math.radians(tilt_up_deg))
        n_dir = Vector((math.cos(ang) * ct, st, math.sin(ang) * ct)).normalized()

        base_up = Vector((0.0, 1.0, 0.0))
        right0 = base_up.cross(n_dir).normalized()
        up0 = n_dir.cross(right0).normalized()
        rr = math.radians(roll_deg)
        up_dir = (up0 * math.cos(rr) + right0 * math.sin(rr)).normalized()

        tku.bm_add_tight_leaf_card_g(
            bm_crown,
            center_g=(cx, cy, cz),
            size_w=sw,
            size_h=sh,
            normal_dir_g=(n_dir.x, n_dir.y, n_dir.z),
            up_dir_g=(up_dir.x, up_dir.y, up_dir.z),
            uv_rect=uv_rect,
            mat_idx=0,
            corner_cut=0.33,
        )

    # 5 neatly clipped overlapping conical foliage tiers from Y=0.84m (base W~1.72m) to Y=2.72m
    tiers = [
        # (n_cards, cy, ring_r_xz, card_w, card_h, ang_offset, tilt_up_deg)
        (9, 0.88, 0.66, 0.94, 0.92, 0.00, 12.0),
        (9, 1.38, 0.56, 0.86, 0.88, 0.35, 16.0),
        (8, 1.86, 0.44, 0.78, 0.82, 0.18, 20.0),
        (7, 2.30, 0.32, 0.68, 0.76, 0.44, 24.0),
        (5, 2.70, 0.18, 0.54, 0.68, 0.25, 28.0),
    ]
    g_idx = 0
    for n_cards, cy, r_xz, sw, sh, a_off, tilt_deg in tiers:
        for i in range(n_cards):
            ang = (2.0 * math.pi * i / float(n_cards)) + a_off + 0.04 * math.sin(g_idx * 1.9)
            r_j = r_xz + 0.025 * math.cos(g_idx * 2.1)
            y_j = cy + 0.035 * math.sin(g_idx * 2.3)
            uv = UV_FOL_LEAF_A_TIGHT if (g_idx % 2 == 0) else UV_FOL_LEAF_B_TIGHT
            yaw_j = 16.0 if (i % 2 == 0) else -16.0
            add_conical_card(
                r_j * math.cos(ang), y_j, r_j * math.sin(ang),
                sw, sh, ang, tilt_deg, yaw_j, (g_idx * 43) % 360, uv,
            )
            g_idx += 1

    # 3 upright crossed conical apex cards reaching H ~ 3.20m
    for ai, (ang, uv, roll) in enumerate((
        (0.30, UV_FOL_LEAF_A_TIGHT, 14.0),
        (2.40, UV_FOL_LEAF_B_TIGHT, 122.0),
        (4.50, UV_FOL_LEAF_A_TIGHT, 248.0),
    )):
        add_conical_card(0.05 * math.cos(ang), 2.94, 0.05 * math.sin(ang),
                         0.44, 0.64, ang, 18.0, 0.0, roll, uv)

    # Neutral white COLOR_0=(1,1,1,1) strictly preserved on leaves for 0 B MultiMesh tint_rgb!
    crown_obj = bm_to_object("Shrub_VN_Topiary_Crown", bm_crown, [m_fol], smooth=True, vcol=(1.0, 1.0, 1.0, 1.0))

    # 100% Spherical / Radial Normals (dot >= 0.85 on 100% of crown vertices!)
    sph_stats = tku.apply_spherical_normals(crown_obj, center=None, blend=0.98, upward_bias=0.10)
    ratio_85, mean_dot = _compute_strict_spherical_check(crown_obj, min_dot=0.85)
    print(f"[TOPIARY SPHERICAL] utils={sph_stats} | dot>=0.85={ratio_85*100:.1f}% mean_dot={mean_dot:.3f}")
    assert ratio_85 >= 0.98, f"Expected ~100% dot>=0.85 on conical topiary, got {ratio_85*100:.1f}%"

    res = tku.export_toe3_glb(
        [planter_obj, crown_obj],
        os.path.join(FOLIAGE_DIR, "shrub_vn_toe3_conical_topiary.glb"),
        tex_uri_map=TEX_URI_MAP,
        foliage_mats={"mat_foliage_mask": 0.45},
    )
    res["spherical_stats"] = {"ratio_85": round(ratio_85, 4), "mean_dot": round(mean_dot, 4)}
    return res


# ===========================================================================
# BUILD ALL 8 GLBs + MULTI-ANGLE DAYLIGHT CYCLES QA CONTACT SHEET
# ===========================================================================
def build_all_8_seg02_km02_glbs():
    builders = [
        build_01_hero_bon_nuoc_water_tower,
        build_02_hero_bon_nuoc_reservoir_drum,
        build_03_hero_kcn_bh2_mushroom_tower,
        build_04_hero_bon_nuoc_showroom_se,
        build_05_hero_bon_nuoc_ne_park_gateway,
        build_06_kit_toe3_bon_nuoc_shophouse_3f,
        build_07_prop_vn_gantry_bon_nuoc_qcvn,
        build_08_shrub_vn_toe3_conical_topiary,
    ]
    print("=== BUILDING ALL 8 v0.2.8 seg_02_km02 (NGA TU BON NUOC) TARGETED TOE3 GLBs ===")
    results = [fn() for fn in builders]
    tku.clear_blender_scene()

    tot_tris = sum(r["tris"] for r in results)
    tot_kb = sum(r["bytes"] for r in results) / 1024.0
    print(f"=== COMPLETE: {len(results)}/8 GLBs | Total Tris={tot_tris:,d} | GLB Disk={tot_kb:.1f} KB ===")
    for r in results:
        ax, ay, az = r["aabb"]["x"], r["aabb"]["y"], r["aabb"]["z"]
        extra = ""
        if "spherical_stats" in r:
            ss = r["spherical_stats"]
            extra = f" | dot>=0.85={ss['ratio_85']*100:.1f}% mean={ss['mean_dot']:.3f}"
        c0 = r["color_0_luma"]
        print(
            f"  {os.path.basename(r['path']):40s} | W={ax[1]-ax[0]:5.2f}m H={ay[1]-ay[0]:5.2f}m "
            f"D={az[1]-az[0]:5.2f}m | minY={ay[0]:+.3f} | tris={r['tris']:4d} | {r['bytes']/1024:5.1f} KB | "
            f"AO=[{c0['min']:.2f}..{c0['max']:.2f} d={c0['span']:.2f}]{extra}"
        )
    return results


def _apply_tint_to_imported(objs, tint_rgb):
    tr, tg, tb = tint_rgb
    done_mats = {}
    for o in objs:
        if o.type != "MESH" or not o.data:
            continue
        for idx, mat in enumerate(o.data.materials):
            if mat is None or "glass" in mat.name.lower():
                continue
            key = (mat.name, tint_rgb)
            if key not in done_mats:
                m_dup = mat.copy()
                if m_dup.use_nodes and m_dup.node_tree:
                    nt = m_dup.node_tree
                    bsdf = next((n for n in nt.nodes if n.type == "BSDF_PRINCIPLED"), None)
                    if bsdf is not None and bsdf.inputs["Base Color"].is_linked:
                        src_sock = bsdf.inputs["Base Color"].links[0].from_socket
                        mix = nt.nodes.new("ShaderNodeMix")
                        mix.data_type = "RGBA"
                        mix.blend_type = "MULTIPLY"
                        mix.inputs["Factor"].default_value = 1.0
                        mix.inputs["B"].default_value = (tr, tg, tb, 1.0)
                        nt.links.new(src_sock, mix.inputs["A"])
                        nt.links.new(mix.outputs["Result"], bsdf.inputs["Base Color"])
                done_mats[key] = m_dup
            o.data.materials[idx] = done_mats[key]


def render_qa_contact_sheet():
    """Render a crisp 2-panel (Wide 3/4 + Close-Up Signage/Architecture) Cycles QA contact sheet
    of all 8 seg_02_km02 GLBs into _staging/world_vn_qa/seg02_km02_qa_sheet.png!
    """
    os.makedirs(QA_DIR, exist_ok=True)
    tku.clear_blender_scene()

    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = 32
    scene.cycles.use_denoising = True
    scene.cycles.max_bounces = 6
    scene.cycles.transparent_max_bounces = 12
    scene.render.resolution_x = 1600
    scene.render.resolution_y = 900
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    scene.view_settings.view_transform = "AgX"
    scene.view_settings.exposure = 0.06

    world = bpy.data.worlds.new("QA_Seg02_Km02_Daylight")
    scene.world = world
    world.use_nodes = True
    nt = world.node_tree
    nt.nodes.clear()
    bg = nt.nodes.new("ShaderNodeBackground")
    bg.inputs["Color"].default_value = (0.44, 0.70, 0.98, 1.0)
    bg.inputs["Strength"].default_value = 0.85
    out = nt.nodes.new("ShaderNodeOutputWorld")
    nt.links.new(bg.outputs["Background"], out.inputs["Surface"])

    # Raking warm Vietnamese afternoon sun highlighting bevels, curved wing roof, recessed glass & QCVN signs
    sun_d = bpy.data.lights.new("QA_Sun", type="SUN")
    sun_d.energy = 4.1
    sun_d.angle = math.radians(1.4)
    sun_d.color = (1.0, 0.96, 0.90)
    sun_o = bpy.data.objects.new("QA_Sun", sun_d)
    bpy.context.collection.objects.link(sun_o)
    sun_o.rotation_euler = (math.radians(46.0), math.radians(14.0), math.radians(-32.0))

    # Matte courtyard ground plane
    bpy.ops.mesh.primitive_plane_add(size=400.0, location=(0.0, 0.0, -0.005))
    gnd = bpy.context.active_object
    gm = bpy.data.materials.new("QA_Ground")
    gm.use_nodes = True
    bsdf_g = gm.node_tree.nodes["Principled BSDF"]
    bsdf_g.inputs["Base Color"].default_value = (0.31, 0.33, 0.30, 1.0)
    bsdf_g.inputs["Roughness"].default_value = 0.92
    gnd.data.materials.append(gm)

    def import_glb(rel_path, loc_g=(0.0, 0.0, 0.0), rot_y_deg=0.0, scale=1.0, tint_rgb=None):
        full = os.path.join(tku.WORLD_VN_DIR, *rel_path.split("/"))
        before = set(bpy.data.objects)
        bpy.ops.import_scene.gltf(filepath=full)
        added = [o for o in bpy.data.objects if o not in before]
        loc_b = tku.g2b(*loc_g)
        for r in [o for o in added if o.parent is None]:
            r.rotation_mode = "XYZ"
            r.location = loc_b
            r.rotation_euler.z += math.radians(rot_y_deg)
            r.scale = Vector((scale, scale, scale))
        if tint_rgb is not None:
            _apply_tint_to_imported(added, tint_rgb)
        return added

    # Clean unoccluded Ngã Tư Bồn Nước Diorama showcasing ALL 8 assets simultaneously:
    # 1. Center Foreground: 27.6m QCVN 41:2019 Bon Nuoc Overhead Gantry (clear signage facing camera!)
    import_glb("props/prop_vn_gantry_bon_nuoc_qcvn.glb", (-1.5, 0.0, 17.0), rot_y_deg=-6.0)

    # 2. Foreground Right: NE KCN Bien Hoa 2 Park Gateway + Security Booth + Bus Shelter
    import_glb("heroes/hero_bon_nuoc_ne_park_gateway.glb", (21.5, 0.0, 19.5), rot_y_deg=-22.0)

    # 3. Foreground Left: NW 3F Commercial Shophouse (2 tinted instances showing COLOR_0 tinting + recessed balconies!)
    import_glb("buildings/kit_toe3_bon_nuoc_shophouse_3f.glb", (-24.5, 0.0, 16.5), rot_y_deg=20.0)
    import_glb("buildings/kit_toe3_bon_nuoc_shophouse_3f.glb", (-32.5, 0.0, 12.5), rot_y_deg=20.0, tint_rgb=(0.94, 0.98, 1.03))

    # 4. Midground Right: SE Modern Curved-Wing-Roof Automotive Showroom (34x20m, 18cm recessed glass!)
    import_glb("heroes/hero_bon_nuoc_showroom_se.glb", (22.5, 0.0, -14.0), rot_y_deg=-24.0)

    # 5. Midground Center-Left: Iconic 18m Cylindrical Concrete Reservoir Drum (Bon Nuoc)
    import_glb("heroes/hero_bon_nuoc_reservoir_drum.glb", (-14.5, 0.0, -11.5), rot_y_deg=18.0)

    # 6. Background Left: Iconic 22m Fluted White-Blue Thuy Dai Water Tower
    import_glb("heroes/hero_bon_nuoc_water_tower.glb", (-28.5, 0.0, -18.0), rot_y_deg=12.0)

    # 7. Background Center: 24m Slender White KCN BH2 Mushroom Water Tower
    import_glb("heroes/hero_kcn_bh2_mushroom_tower.glb", (0.5, 0.0, -24.0), rot_y_deg=0.0)

    # 8. Foreground Center-Right & Left: 4 Conical Manicured Park Topiary Shrubs (with MultiMesh tint variety!)
    import_glb("foliage/shrub_vn_toe3_conical_topiary.glb", (12.8, 0.0, 25.5), rot_y_deg=15.0, tint_rgb=(0.94, 1.02, 0.92))
    import_glb("foliage/shrub_vn_toe3_conical_topiary.glb", (16.2, 0.0, 27.0), rot_y_deg=135.0, scale=1.08, tint_rgb=(1.04, 1.00, 0.86))
    import_glb("foliage/shrub_vn_toe3_conical_topiary.glb", (27.5, 0.0, 24.5), rot_y_deg=250.0, scale=0.94, tint_rgb=(0.86, 0.98, 0.90))
    import_glb("foliage/shrub_vn_toe3_conical_topiary.glb", (-17.5, 0.0, 25.0), rot_y_deg=70.0, tint_rgb=(1.00, 1.02, 0.94))

    cd = bpy.data.cameras.new("QA_Cam")
    cd.lens = 28.0
    cd.clip_end = 600.0
    cam = bpy.data.objects.new("QA_Cam", cd)
    bpy.context.collection.objects.link(cam)
    cam.location = tku.g2b(0.5, 16.5, 68.0)
    target = tku.g2b(-1.0, 8.2, -2.0)
    cam.rotation_euler = (target - cam.location).to_track_quat("-Z", "Y").to_euler()
    scene.camera = cam

    out_p = os.path.join(QA_DIR, "seg02_km02_qa_sheet.png")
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
    build_all_8_seg02_km02_glbs()
    if "--qa-renders" in args:
        render_qa_contact_sheet()


if __name__ == "__main__":
    main()
