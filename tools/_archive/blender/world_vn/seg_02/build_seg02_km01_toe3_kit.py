#!/usr/bin/env python3
"""v0.2.7 seg_02_bienhoa_daugay Km 01 Targeted +6 TOE3 3D World Asset Kit Builder.

Authority: ADR-0008 Rev 6.0 (TOE3 70-80% Kit Reuse + Targeted Regional Hero/Modular/Foliage Kit).
Builds ALL 6 brand-new GLBs into assets/world_vn/{heroes,buildings,foliage,props}/ referencing
ONLY existing Square PoT PBR textures in assets/world_vn/textures/ via external relative
../textures/<file> URIs (+0 new PBR texture maps, 0 embedded images!):

  1. assets/world_vn/heroes/hero_kcn_bienhoa2_arch_gate.glb        (<= 1,800 tris, 2x >=8.9m bays, clear_H >= 6.4m)
  2. assets/world_vn/buildings/kit_toe3_kcn_factory_wall_gate.glb  (<= 650 tris, 18.0m W, COLOR_0 tintable)
  3. assets/world_vn/buildings/kit_toe3_kcn_silo_mega_plant.glb    (<= 1,400 tris, 36x22m + 4 silos + pipe bridge)
  4. assets/world_vn/foliage/tree_vn_toe3_frangipani_verge.glb     (320-450 tris, MASK + Spherical Normals >=90%@0.70)
  5. assets/world_vn/foliage/tree_vn_toe3_ashoka_columnar.glb      (280-400 tris, MASK + Spherical Normals >=90%@0.70)
  6. assets/world_vn/props/prop_vn_hv_lattice_pylon.glb            (<= 520 tris, H~28.0m galvanized lattice tower)

STRICT STAGE 3+ NEUTRALITY (ADR-0006 + ADR-0008 Rev 6.0):
  - ZERO political flags, flagpoles, party/state/military/religious emblems.
  - ZERO real-world copyrighted brands (C.P., CADIVI, VINGAL, etc.).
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
FOLIAGE_DIR = tku.FOLIAGE_DIR
PROPS_DIR = os.path.join(tku.WORLD_VN_DIR, "props")
QA_DIR = tku.QA_DIR

for _d in (HEROES_DIR, BUILDINGS_DIR, FOLIAGE_DIR, PROPS_DIR, QA_DIR):
    os.makedirs(_d, exist_ok=True)


# ===========================================================================
# EXACT UV RECTS (Verified against existing assets/world_vn/textures/ sheets)
# Blender UV space: v=0.0 bottom, v=1.0 top
# ===========================================================================
# 1. vn_km05_vungtau_bienhoa_albedo.jpg (1024x1024)
UV_VT_GLASS_CURTAIN = (0.010, 0.510, 0.490, 0.990)
UV_VT_GLASS_2F = (0.010, 0.510, 0.490, 0.832)
UV_VT_GLASS_1F = (0.010, 0.510, 0.490, 0.672)
UV_VT_ACP_WHITE = (0.510, 0.510, 0.990, 0.990)
UV_VT_CONC_FLYOVER = (0.010, 0.010, 0.490, 0.490)
UV_VT_CORR_SILVER = (0.508, 0.342, 0.992, 0.492)
UV_VT_SOLAR_ARRAY = (0.506, 0.176, 0.994, 0.326)
UV_VT_CREAM_STUCCO = (0.508, 0.008, 0.992, 0.158)

# 2. vn_transit_arch_albedo.jpg (1024x1024)
UV_TR_WHITE_ALU = (0.010, 0.510, 0.490, 0.990)
UV_TR_CURTAIN_GLASS = (0.510, 0.510, 0.990, 0.990)
UV_TR_METRO_BLUE = (0.010, 0.010, 0.240, 0.490)
UV_TR_METRO_LOUVER = (0.260, 0.010, 0.490, 0.490)
UV_TR_STONE_CLAD = (0.510, 0.010, 0.990, 0.490)

# 3. vn_km03_signs_props_albedo.jpg (1024x1024, Stage 3+ 100% Brand-Free & Flag-Free)
UV_S3_YB_CURB = (0.691, 0.004, 0.996, 0.168)  # Crisp black-and-yellow diagonal hazard stripes

# 4. vn_materials_roof_albedo.jpg (1024x1024)
UV_ROOF_PLASTER = (0.015, 0.515, 0.485, 0.985)
UV_ROOF_CLAY_TILE = (0.520, 0.520, 0.980, 0.980)
UV_ROOF_INSULATOR = (0.560, 0.560, 0.760, 0.760)
UV_ROOF_GREEN_CORR = (0.014, 0.014, 0.236, 0.486)
UV_ROOF_ZINC_CORR = (0.264, 0.014, 0.486, 0.486)
UV_ROOF_CONCRETE = (0.515, 0.265, 0.985, 0.485)
UV_ROOF_DARK_STEEL = (0.520, 0.020, 0.980, 0.230)

# 5. vn_foliage_atlas_rgba.png (1024x1024 RGBA) & vn_foliage_bark_albedo.jpg (512x512)
UV_FOL_LEAF_A_TIGHT = (0.030, 0.550, 0.474, 0.942)
UV_FOL_LEAF_B_TIGHT = (0.559, 0.030, 0.950, 0.475)
UV_BARK_SHADE = (0.015, 0.015, 0.485, 0.985)

TEX_URI_MAP = {
    "vn_km05_vungtau_bienhoa_albedo.jpg": "../textures/vn_km05_vungtau_bienhoa_albedo.jpg",
    "vn_km05_vungtau_bienhoa_normal.png": "../textures/vn_km05_vungtau_bienhoa_normal.png",
    "vn_km05_vungtau_bienhoa_orm.png": "../textures/vn_km05_vungtau_bienhoa_orm.png",
    "vn_transit_arch_albedo.jpg": "../textures/vn_transit_arch_albedo.jpg",
    "vn_transit_arch_normal.png": "../textures/vn_transit_arch_normal.png",
    "vn_transit_arch_orm.png": "../textures/vn_transit_arch_orm.png",
    "vn_km03_signs_props_albedo.jpg": "../textures/vn_km03_signs_props_albedo.jpg",
    "vn_materials_roof_albedo.jpg": "../textures/vn_materials_roof_albedo.jpg",
    "vn_materials_roof_normal.png": "../textures/vn_materials_roof_normal.png",
    "vn_materials_roof_orm.png": "../textures/vn_materials_roof_orm.png",
    "vn_foliage_atlas_rgba.png": "../textures/vn_foliage_atlas_rgba.png",
    "vn_foliage_bark_albedo.jpg": "../textures/vn_foliage_bark_albedo.jpg",
    "vn_foliage_bark_normal.png": "../textures/vn_foliage_bark_normal.png",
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


def add_extruded_poly_z_g(bm, poly_xy, z0, z1, uv_face, uv_edge, mat_idx=0):
    """Extrude a CCW 2D polygon in Godot (x, y) from z0 (back) to z1 (front, z1 > z0) with outward normals."""
    # Front (+Z) face uses CCW order; Back (-Z) face uses reversed order
    xs = [p[0] for p in poly_xy]
    ys = [p[1] for p in poly_xy]
    min_x, max_x = min(xs), max(xs)
    min_y, max_y = min(ys), max(ys)
    dx = max(1e-5, max_x - min_x)
    dy = max(1e-5, max_y - min_y)
    u0, v0, u1, v1 = uv_face
    uv_layer = bm.loops.layers.uv.verify()

    f_verts = [bm.verts.new(tku.g2b(x, y, z1)) for x, y in poly_xy]
    f_front = bm.faces.new(f_verts)
    f_front.material_index = mat_idx
    for lp, (x, y) in zip(f_front.loops, poly_xy):
        lp[uv_layer].uv = (u0 + (u1 - u0) * (x - min_x) / dx, v0 + (v1 - v0) * (y - min_y) / dy)

    b_verts = [bm.verts.new(tku.g2b(x, y, z0)) for x, y in reversed(poly_xy)]
    f_back = bm.faces.new(b_verts)
    f_back.material_index = mat_idx
    for lp, (x, y) in zip(f_back.loops, reversed(poly_xy)):
        lp[uv_layer].uv = (u0 + (u1 - u0) * (max_x - x) / dx, v0 + (v1 - v0) * (y - min_y) / dy)

    # Perimeter side quads (for CCW poly in XY, moving p_i -> p_next has outward normal (dy, -dx, 0))
    n = len(poly_xy)
    for i in range(n):
        ax, ay = poly_xy[i]
        bx, by = poly_xy[(i + 1) % n]
        # (ax, ay, z0) -> (bx, by, z0) -> (bx, by, z1) -> (ax, ay, z1): e1=(bx-ax, by-ay, 0), e2=(0,0,+dz) -> e1 x e2 = (+(by-ay), -(bx-ax), 0) = outward!
        add_quad_g(bm, (ax, ay, z0), (bx, by, z0), (bx, by, z1), (ax, ay, z1), uv_edge, mat_idx)


def add_extruded_poly_y_g(bm, poly_xz, y0, y1, uv_side, uv_top, mat_idx=0, cap_bottom=False, cap_top=True):
    """Extrude a CW-from-above (CCW in X,-Z) 2D polygon in Godot (x, z) from y0 to y1 with outward normals.
    Convention: poly_xz ordered CCW when looking from +Y down onto XZ means (x, -z) is CCW,
    e.g., (x0, z1) -> (x1, z1) -> (x1, z0) -> (x0, z0) where z1 > z0.
    """
    n = len(poly_xz)
    for i in range(n):
        ax, az = poly_xz[i]
        bx, bz = poly_xz[(i + 1) % n]
        add_quad_g(bm, (ax, y0, az), (bx, y0, bz), (bx, y1, bz), (ax, y1, az), uv_side, mat_idx)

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
    """Build a guaranteed right-handed orthonormal frame (ex, ey, tan) where ex x ey == +tan."""
    up_h = Vector((0.0, 0.0, 1.0)) if abs(tan.z) < 0.92 else Vector((1.0, 0.0, 0.0))
    ex = up_h.cross(tan).normalized()
    ey = tan.cross(ex).normalized()
    return ex, ey


def add_tube_g(bm, pts_g, radii, segs, uv_box, mat_idx=0, cap_bot=False, cap_top=False, smooth=False, uv_v_repeat=1.0):
    """Sweep a guaranteed-outward-normal tapered/curved tube along Godot points."""
    pts_b = [tku.g2b(*p) for p in pts_g]
    rings = []
    ex_prev = None
    for i, p in enumerate(pts_b):
        r = radii[i]
        if i == 0:
            tan = (pts_b[1] - pts_b[0]).normalized()
        elif i == len(pts_b) - 1:
            tan = (pts_b[-1] - pts_b[-2]).normalized()
        else:
            t0 = (pts_b[i] - pts_b[i - 1]).normalized()
            t1 = (pts_b[i + 1] - pts_b[i]).normalized()
            tan = (t0 + t1)
            tan = tan.normalized() if tan.length > 1e-5 else t1

        if ex_prev is None:
            ex, ey = _rh_frame(tan)
        else:
            # Parallel-transport frame to prevent twisting along curved arches!
            ex = ex_prev - tan * ex_prev.dot(tan)
            if ex.length < 1e-4:
                ex, ey = _rh_frame(tan)
            else:
                ex.normalize()
                ey = tan.cross(ex).normalized()
        ex_prev = ex

        ring = []
        for s in range(segs):
            ang = 2.0 * math.pi * s / segs
            offset = (ex * math.cos(ang) + ey * math.sin(ang)) * r
            ring.append(bm.verts.new(p + offset))
        rings.append(ring)

    u0, v0, u1, v1 = uv_box
    uv_layer = bm.loops.layers.uv.verify()
    n_len = max(1, len(rings) - 1)
    for i in range(n_len):
        r0, r1 = rings[i], rings[i + 1]
        frac0 = (i / n_len) * uv_v_repeat
        frac1 = ((i + 1) / n_len) * uv_v_repeat
        tv0 = v0 + (v1 - v0) * (frac0 - math.floor(frac0) if uv_v_repeat > 1.0 and i < n_len else min(1.0, frac0))
        tv1 = v0 + (v1 - v0) * (1.0 if (uv_v_repeat > 1.0 and (frac1 % 1.0) < 1e-4) else (frac1 % 1.0 if uv_v_repeat > 1.0 else frac1))
        if tv1 <= tv0:
            tv0, tv1 = v0, v1
        for s in range(segs):
            sn = (s + 1) % segs
            tu0 = u0 + (u1 - u0) * (s / segs)
            tu1 = u0 + (u1 - u0) * ((s + 1) / segs)
            # Guaranteed outward normal because (ex, ey, tan) is right-handed!
            f = bm.faces.new((r0[s], r0[sn], r1[sn], r1[s]))
            f.material_index = mat_idx
            f.smooth = smooth
            for lp, uv in zip(f.loops, ((tu0, tv0), (tu1, tv0), (tu1, tv1), (tu0, tv1))):
                lp[uv_layer].uv = uv

    um, vm = 0.5 * (u0 + u1), 0.5 * (v0 + v1)
    if cap_bot and len(rings) >= 2:
        f = bm.faces.new(list(reversed(rings[0])))
        f.material_index = mat_idx
        f.smooth = False
        for lp in f.loops:
            lp[uv_layer].uv = (um, vm)
    if cap_top and len(rings) >= 2:
        f = bm.faces.new(rings[-1])
        f.material_index = mat_idx
        f.smooth = False
        for lp in f.loops:
            lp[uv_layer].uv = (um, vm)


def add_strut_g(bm, p0_g, p1_g, radius, segs, uv_box, mat_idx=0, cap_ends=False):
    """Add a guaranteed-outward-normal 3- or 4-sided steel truss strut between two Godot points."""
    a = tku.g2b(*p0_g)
    b = tku.g2b(*p1_g)
    vec = b - a
    if vec.length < 1e-5:
        return
    tan = vec.normalized()
    ex, ey = _rh_frame(tan)
    r0 = []
    r1 = []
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
    """Finalize BMesh -> linked Blender object with triangulated n-gons and neutral COLOR_0."""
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


# ===========================================================================
# 1. hero_kcn_bienhoa2_arch_gate.glb (<= 1,800 tris, 2x >=8.9m bays, clear_H >= 6.4m)
#    Street-View Ref: fb1_1_v3.png + fb1_1_v2.png
# ===========================================================================
def build_01_hero_kcn_bienhoa2_arch_gate():
    tku.clear_blender_scene()
    m_vt = tku.make_external_pbr_mat(
        "mat_km05_vungtau_bienhoa",
        albedo_path="vn_km05_vungtau_bienhoa_albedo.jpg",
        normal_path="vn_km05_vungtau_bienhoa_normal.png",
        orm_path="vn_km05_vungtau_bienhoa_orm.png",
        roughness=0.52,
        metallic=0.18,
        double_sided=False,
    )
    m_tr = tku.make_external_pbr_mat(
        "mat_transit_arch",
        albedo_path="vn_transit_arch_albedo.jpg",
        normal_path="vn_transit_arch_normal.png",
        orm_path="vn_transit_arch_orm.png",
        roughness=0.72,
        metallic=0.08,
        double_sided=False,
    )
    m_hazard = tku.make_external_pbr_mat(
        "mat_km03_signs_props",
        albedo_path="vn_km03_signs_props_albedo.jpg",
        roughness=0.80,
        metallic=0.0,
        double_sided=False,
    )
    m_glass = tku.make_reflective_glass_mat(
        "mat_toe3_reflective_glass",
        tint=(0.14, 0.22, 0.30, 1.0),
        roughness=0.09,
        metallic=0.18,
    )
    mats = [m_vt, m_tr, m_hazard, m_glass]

    # Separate flat architectural mesh vs smooth cylindrical silver tube/pier mesh for crisp shading!
    bm_flat = bmesh.new()
    bm_smooth = bmesh.new()

    # --- A. CENTRAL FLUTED SILVER PIER + BLACK-YELLOW BULLNOSE BASE (X in [-0.88..+0.88m], width=1.76m <= 1.80m) ---
    # 1. Chamfered octagonal black-and-yellow striped concrete bullnose base (Y=0.000..0.72m, Z=-2.55..+2.55m)
    bx_w = 0.86
    bz_l = 2.55
    cham = 0.42
    bullnose_xz = [
        (-bx_w + cham, bz_l),
        (bx_w - cham, bz_l),
        (bx_w, bz_l - cham),
        (bx_w, -bz_l + cham),
        (bx_w - cham, -bz_l),
        (-bx_w + cham, -bz_l),
        (-bx_w, -bz_l + cham),
        (-bx_w, bz_l - cham),
    ]
    add_extruded_poly_y_g(bm_flat, bullnose_xz, 0.000, 0.72, UV_S3_YB_CURB, UV_VT_CONC_FLYOVER, mat_idx=2, cap_bottom=False, cap_top=True)
    # Concrete top plinth cap over bullnose (Y=0.72..0.82m)
    bullnose_cap_xz = [(x * 0.94, z * 0.96) for x, z in bullnose_xz]
    add_extruded_poly_y_g(bm_flat, bullnose_cap_xz, 0.72, 0.82, UV_VT_CONC_FLYOVER, UV_VT_CONC_FLYOVER, mat_idx=0, cap_bottom=False, cap_top=True)

    # 2. Central Fluted Silver-Metallic Cylindrical Front Column (X=0, Z=+1.22, R=0.72m, Y=0.80..8.65m)
    #    & Matching Silver Cylindrical Rear Column (X=0, Z=-1.22, R=0.68m, Y=0.80..8.55m)
    #    Joined by recessed silver-panel structural core web (X=-0.62..+0.62, Z=-1.22..+1.22, Y=0.80..7.95m)
    pier_y_levels = [0.80, 2.30, 3.80, 5.30, 6.80, 8.68]
    add_tube_g(
        bm_smooth,
        [(0.0, y, 1.18) for y in pier_y_levels],
        [0.72, 0.72, 0.72, 0.72, 0.71, 0.68],
        segs=12,
        uv_box=UV_VT_ACP_WHITE,
        mat_idx=0,
        cap_bot=False,
        cap_top=True,
        smooth=True,
        uv_v_repeat=3.0,
    )
    add_tube_g(
        bm_smooth,
        [(0.0, y, -1.18) for y in pier_y_levels],
        [0.68, 0.68, 0.68, 0.68, 0.67, 0.64],
        segs=10,
        uv_box=UV_VT_ACP_WHITE,
        mat_idx=0,
        cap_bot=False,
        cap_top=True,
        smooth=True,
        uv_v_repeat=3.0,
    )
    # Recessed silver-metallic core web + 4 protruding horizontal architectural shadow-band collars (fb1_1_v3.png!)
    add_box_g(bm_flat, (0.0, 4.40, 0.0), (1.16, 7.20, 2.36), UV_TR_WHITE_ALU, 1, skip_bottom=True)
    for cy in (2.25, 3.75, 5.25, 6.75):
        add_box_g(bm_flat, (0.0, cy, 0.0), (1.36, 0.16, 2.52), UV_VT_CORR_SILVER, 0)

    # --- B. CURVED SILVER-GREY COMPOSITE TUBULAR OVERHEAD ARCH BEAM (X=-11.6..+11.4m, bottom >= 6.80m!) ---
    # Parabolic arch curve: peak Y_center = 8.85m at X=0.0, dipping smoothly to Y_center = 7.75m at |X|=11.5m
    # Tube radius = 0.88m -> absolute underside at |X|=10.0m is 8.02 - 0.88 = 7.14m (>> 6.40m min clearance!)
    def arch_center_y(x_val: float) -> float:
        t = x_val / 11.5
        return 8.85 - 1.10 * (t * t)

    arch_xs = [-11.50, -9.80, -7.80, -5.60, -3.20, -1.00, 0.00, 1.00, 3.20, 5.60, 7.80, 9.80, 11.40]
    arch_pts = [(x, arch_center_y(x), 0.0) for x in arch_xs]
    arch_radii = [0.88] * len(arch_xs)
    add_tube_g(
        bm_smooth,
        arch_pts,
        arch_radii,
        segs=12,
        uv_box=UV_VT_ACP_WHITE,
        mat_idx=0,
        cap_bot=True,
        cap_top=True,
        smooth=True,
        uv_v_repeat=4.0,
    )

    # Four subtle recessed silver metallic joint collars along the arch span (adds real architectural cadence)
    for rx in (-6.50, -2.10, 2.10, 6.50):
        ry0 = arch_center_y(rx - 0.14)
        ry1 = arch_center_y(rx + 0.14)
        add_tube_g(
            bm_smooth,
            [(rx - 0.14, ry0, 0.0), (rx + 0.14, ry1, 0.0)],
            [0.92, 0.92],
            segs=12,
            uv_box=UV_VT_CORR_SILVER,
            mat_idx=0,
            cap_bot=True,
            cap_top=True,
            smooth=True,
        )

    # Signature Raised Cream-Beige Curved Fascia Crown riding atop the silver tubular beam (fb1_1_v3.png!)
    crown_hw = 0.28
    crown_h0 = 0.80
    crown_h1 = 1.38
    for i in range(len(arch_xs) - 1):
        x0, x1 = arch_xs[i], arch_xs[i + 1]
        yc0, yc1 = arch_center_y(x0), arch_center_y(x1)
        # Front (+Z) face
        add_quad_g(bm_flat, (x0, yc0 + crown_h0, crown_hw), (x1, yc1 + crown_h0, crown_hw),
                   (x1, yc1 + crown_h1, crown_hw), (x0, yc0 + crown_h1, crown_hw), UV_VT_CREAM_STUCCO, 0)
        # Back (-Z) face
        add_quad_g(bm_flat, (x1, yc1 + crown_h0, -crown_hw), (x0, yc0 + crown_h0, -crown_hw),
                   (x0, yc0 + crown_h1, -crown_hw), (x1, yc1 + crown_h1, -crown_hw), UV_VT_CREAM_STUCCO, 0)
        # Top cap
        add_quad_g(bm_flat, (x0, yc0 + crown_h1, crown_hw), (x1, yc1 + crown_h1, crown_hw),
                   (x1, yc1 + crown_h1, -crown_hw), (x0, yc0 + crown_h1, -crown_hw), UV_VT_CREAM_STUCCO, 0)
    # Close left & right crown end caps
    for ex_end, sign in ((arch_xs[0], -1), (arch_xs[-1], 1)):
        yc = arch_center_y(ex_end)
        if sign < 0:
            add_quad_g(bm_flat, (ex_end, yc + crown_h0, -crown_hw), (ex_end, yc + crown_h0, crown_hw),
                       (ex_end, yc + crown_h1, crown_hw), (ex_end, yc + crown_h1, -crown_hw), UV_VT_CREAM_STUCCO, 0)
        else:
            add_quad_g(bm_flat, (ex_end, yc + crown_h0, crown_hw), (ex_end, yc + crown_h0, -crown_hw),
                       (ex_end, yc + crown_h1, -crown_hw), (ex_end, yc + crown_h1, crown_hw), UV_VT_CREAM_STUCCO, 0)

    # --- C. RIGHT ICONIC ANGULAR BEIGE STONE TRIANGULAR PYLON TOWER (X=+10.80..+13.60m, H=12.6m, fb1_1_v3.png!) ---
    # 1. Base Guardhouse Body recessed core (X=+10.99..+12.70m, Y=0.00..4.35m, Z=-2.45..+0.81m) + 14cm outer front & inner stone surround
    #    creating true 14cm physical 3D window/door cutouts (ZERO Z-fighting, deep recessed AO + sky-reflective glass!)
    add_box_g(bm_flat, (11.845, 2.175, -0.82), (1.71, 4.35, 3.26), UV_VT_CONC_FLYOVER, 0,
              uv_back=UV_VT_CONC_FLYOVER, uv_side=UV_VT_CONC_FLYOVER, uv_top=UV_VT_CREAM_STUCCO, skip_bottom=True)
    # Front (+Z) 14cm thick outer stone surround framing door (X=11.05..11.72, Y=0.28..2.38) & window (X=11.92..12.56, Y=1.15..2.38)
    add_box_g(bm_flat, (11.85, 3.365, 0.88), (1.70, 1.97, 0.14), UV_VT_CONC_FLYOVER, 0, skip_back=True)  # Upper front lintel wall
    add_box_g(bm_flat, (12.24, 0.715, 0.88), (0.92, 0.87, 0.14), UV_VT_CONC_FLYOVER, 0, skip_back=True, skip_bottom=True)  # Under window spandrel
    add_box_g(bm_flat, (10.95, 1.33, 0.88), (0.20, 2.10, 0.14), UV_VT_CONC_FLYOVER, 0, skip_back=True, skip_bottom=True)  # Left jamb pier
    add_box_g(bm_flat, (11.82, 1.33, 0.88), (0.20, 2.10, 0.14), UV_VT_CONC_FLYOVER, 0, skip_back=True, skip_bottom=True)  # Center pier
    add_box_g(bm_flat, (12.63, 1.33, 0.88), (0.14, 2.10, 0.14), UV_VT_CONC_FLYOVER, 0, skip_back=True, skip_bottom=True)  # Right pier
    # Inner (-X) 14cm thick outer stone surround framing boulevard observation window (Z=-1.25..+0.45, Y=1.15..2.38)
    add_box_g(bm_flat, (10.92, 3.365, -0.75), (0.14, 1.97, 3.40), UV_VT_CONC_FLYOVER, 0, skip_right=True)
    add_box_g(bm_flat, (10.92, 0.575, -0.75), (0.14, 1.15, 3.40), UV_VT_CONC_FLYOVER, 0, skip_right=True, skip_bottom=True)
    add_box_g(bm_flat, (10.92, 1.765, -1.85), (0.14, 1.23, 1.20), UV_VT_CONC_FLYOVER, 0, skip_right=True)
    add_box_g(bm_flat, (10.92, 1.765, 0.70), (0.14, 1.23, 0.50), UV_VT_CONC_FLYOVER, 0, skip_right=True)

    # Stepped concrete entrance plinth + steps along front/inner side (strictly X >= +10.55m!)
    add_box_g(bm_flat, (12.15, 0.14, 0.00), (2.90, 0.28, 5.10), UV_VT_CONC_FLYOVER, 0, skip_bottom=True)

    # True 14cm Recessed 3D Guardhouse Glazed Door & Observation Windows with mat_toe3_reflective_glass (mat 3)!
    tku.build_recessed_window_cutout(
        bm_flat, center_g=(11.385, 1.33, 0.95), width_m=0.67, height_m=2.10, depth_m=0.14, facing="+Z",
        mat_wall_idx=0, mat_frame_idx=1, mat_glass_idx=3,
        uv_jamb=UV_VT_CREAM_STUCCO, uv_frame=UV_TR_METRO_LOUVER, uv_sill=UV_VT_CREAM_STUCCO,
        mullions=0, frame_proud_m=0.04, sill_overhang_m=0.06, add_lintel_hood=True, add_outer_frame_bars=False,
    )
    tku.build_recessed_window_cutout(
        bm_flat, center_g=(12.24, 1.765, 0.95), width_m=0.64, height_m=1.23, depth_m=0.14, facing="+Z",
        mat_wall_idx=0, mat_frame_idx=1, mat_glass_idx=3,
        uv_jamb=UV_VT_CREAM_STUCCO, uv_frame=UV_TR_METRO_LOUVER, uv_sill=UV_VT_CREAM_STUCCO,
        mullions=1, frame_proud_m=0.04, sill_overhang_m=0.09, add_lintel_hood=True, add_outer_frame_bars=False,
    )
    tku.build_recessed_window_cutout(
        bm_flat, center_g=(10.85, 1.765, -0.40), width_m=1.70, height_m=1.23, depth_m=0.14, facing="-X",
        mat_wall_idx=0, mat_frame_idx=1, mat_glass_idx=3,
        uv_jamb=UV_VT_CREAM_STUCCO, uv_frame=UV_TR_METRO_LOUVER, uv_sill=UV_VT_CREAM_STUCCO,
        mullions=1, frame_proud_m=0.04, sill_overhang_m=0.09, add_lintel_hood=True, add_outer_frame_bars=False,
    )

    # 2. Outer Recessed Pedestrian Walkway Portal Columns (X=+12.70..+13.60m, Y=0.00..4.35m, open alcove!)
    add_box_g(bm_flat, (13.30, 2.175, 2.15), (0.60, 4.35, 0.65), UV_VT_CONC_FLYOVER, 0, skip_bottom=True, skip_top=True)
    add_box_g(bm_flat, (13.30, 2.175, -2.15), (0.60, 4.35, 0.65), UV_VT_CONC_FLYOVER, 0, skip_bottom=True, skip_top=True)
    add_box_g(bm_flat, (11.15, 2.175, 2.15), (0.60, 4.35, 0.65), UV_VT_CONC_FLYOVER, 0, skip_bottom=True, skip_top=True)
    # Portal header soffit beam connecting columns at Y=4.05..4.35m
    add_box_g(bm_flat, (12.225, 4.20, 1.70), (2.75, 0.30, 1.55), UV_VT_CONC_FLYOVER, 0)

    # 3. Iconic Angular Slanted Beige Stone Triangular Upper Tower Blade (Y=4.35..12.60m, Z=-2.48..+2.48m)
    #    Vertical outer spine at X=+13.60 up to Y=12.60m, diagonal sloped inner blade down to (X=+10.85, Y=7.15m)!
    tri_tower_xy = [
        (10.85, 4.35),
        (13.60, 4.35),
        (13.60, 12.60),
        (13.20, 12.60),
        (10.85, 7.15),
    ]
    add_extruded_poly_z_g(bm_flat, tri_tower_xy, -2.48, 2.48, UV_VT_CONC_FLYOVER, UV_VT_CREAM_STUCCO, mat_idx=0)

    # Sleek vertical stainless architectural finial mast rising from apex (X=+13.42, Y=12.60..13.55m)
    add_strut_g(bm_flat, (13.42, 12.55, 0.0), (13.42, 13.55, 0.0), 0.045, 4, UV_VT_CORR_SILVER, 0, cap_ends=True)

    # 4. Iconic Twin Diagonal Silver Steel Tension Struts bracing the Right Pylon (strictly X >= +10.22m -> ZERO lane intrusion!)
    #    Start cleanly inside concrete anchor blocks at Y=0.26m so minY stays exact 0.000m!
    add_strut_g(bm_flat, (10.42, 0.26, -2.65), (11.12, 7.10, -0.55), 0.18, 4, UV_VT_CORR_SILVER, 0, cap_ends=True)
    add_strut_g(bm_flat, (10.42, 0.26, 2.65), (11.12, 7.10, 0.55), 0.18, 4, UV_VT_CORR_SILVER, 0, cap_ends=True)
    # Footing anchor collars at base of tension struts (flush at Y=0.000m)
    for sz in (-2.65, 2.65):
        add_box_g(bm_flat, (10.42, 0.22, sz), (0.50, 0.44, 0.50), UV_VT_CONC_FLYOVER, 0, skip_bottom=True)

    # --- D. LEFT SLEEK CURVED CONCRETE/STONE ANCHOR PIER (X=-12.80..-10.60m, H=10.4m, fb1_1_v2.png!) ---
    # Open pedestrian sidewalk walkthrough portal at base (Y=0.00..3.85m, 4 sturdy stone columns)
    for lx in (-12.52, -10.88):
        for lz in (-2.05, 2.05):
            add_box_g(bm_flat, (lx, 1.925, lz), (0.56, 3.85, 0.56), UV_VT_CONC_FLYOVER, 0, skip_bottom=True, skip_top=True)
    # Low granite curb bases on left columns
    add_box_g(bm_flat, (-11.70, 0.06, 0.0), (2.20, 0.12, 4.65), UV_VT_CONC_FLYOVER, 0, skip_bottom=True)
    # Upper sleek tapered stone/concrete anchor tower housing the left arch termination (Y=3.85..10.45m)
    left_tower_xy = [
        (-12.80, 3.85),
        (-10.60, 3.85),
        (-10.60, 8.95),
        (-12.40, 10.45),
        (-12.80, 10.45),
    ]
    add_extruded_poly_z_g(bm_flat, left_tower_xy, -2.35, 2.35, UV_VT_CONC_FLYOVER, UV_VT_CREAM_STUCCO, mat_idx=0)
    # Silver decorative tension struts strictly outside X <= -10.22m, anchored inside concrete blocks!
    add_strut_g(bm_flat, (-10.42, 0.26, -2.55), (-11.02, 7.10, -0.55), 0.16, 4, UV_VT_CORR_SILVER, 0, cap_ends=True)
    add_strut_g(bm_flat, (-10.42, 0.26, 2.55), (-11.02, 7.10, 0.55), 0.16, 4, UV_VT_CORR_SILVER, 0, cap_ends=True)
    for sz in (-2.55, 2.55):
        add_box_g(bm_flat, (-10.42, 0.22, sz), (0.48, 0.44, 0.48), UV_VT_CONC_FLYOVER, 0, skip_bottom=True)

    obj_flat = bm_to_object("Hero_KCN_BH2_ArchGate_Body", bm_flat, mats, smooth=False, vcol=(1.0, 1.0, 1.0, 1.0))
    obj_smooth = bm_to_object("Hero_KCN_BH2_ArchGate_Tube", bm_smooth, mats, smooth=True, vcol=(1.0, 1.0, 1.0, 1.0))

    # Rev 6.1 Architectural Realism: 1-seg bevel + Face-Area Weighted Normals on pylons, bullnose & arch collars
    tku.apply_bevel_weighted_normals(
        obj_flat,
        width_m=0.032,
        angle_limit_deg=35.0,
        only_materials={"mat_km05_vungtau_bienhoa", "mat_transit_arch", "mat_km03_signs_props"},
        min_edge_len_m=0.55,
        max_edge_count=56,
    )
    # Cross-object BVH Crevice AO + Heavy Ground Dirt Gradient on all 3 pier bases & arch joints!
    tku.bake_vertex_ao_and_dirt(
        obj_flat,
        dirt_height_m=0.85,
        dirt_min=0.60,
        ao_samples=16,
        ao_dist_m=2.40,
        ao_strength=0.40,
        bvh_objs=[obj_flat, obj_smooth],
        preserve_white_materials={"mat_toe3_reflective_glass"},
    )
    tku.bake_vertex_ao_and_dirt(
        obj_smooth,
        dirt_height_m=0.85,
        dirt_min=0.60,
        ao_samples=16,
        ao_dist_m=2.20,
        ao_strength=0.36,
        bvh_objs=[obj_flat, obj_smooth],
    )
    return tku.export_toe3_glb(
        [obj_flat, obj_smooth],
        os.path.join(HEROES_DIR, "hero_kcn_bienhoa2_arch_gate.glb"),
        tex_uri_map=TEX_URI_MAP,
    )


# ===========================================================================
# 2. kit_toe3_kcn_factory_wall_gate.glb (18.0m W, <= 650 tris, COLOR_0 tintable)
#    Street-View Ref: fb2_2_v3.png (100% Brand-Free & Flag-Free!)
# ===========================================================================
def build_02_kit_toe3_kcn_factory_wall_gate():
    tku.clear_blender_scene()
    m_roof = tku.make_external_pbr_mat(
        "mat_materials_roof",
        albedo_path="vn_materials_roof_albedo.jpg",
        normal_path="vn_materials_roof_normal.png",
        orm_path="vn_materials_roof_orm.png",
        roughness=0.82,
        metallic=0.0,
        double_sided=False,
    )
    m_tr = tku.make_external_pbr_mat(
        "mat_transit_arch",
        albedo_path="vn_transit_arch_albedo.jpg",
        normal_path="vn_transit_arch_normal.png",
        orm_path="vn_transit_arch_orm.png",
        roughness=0.72,
        metallic=0.05,
        double_sided=False,
    )
    m_glass = tku.make_reflective_glass_mat(
        "mat_toe3_reflective_glass",
        tint=(0.14, 0.22, 0.30, 1.0),
        roughness=0.09,
        metallic=0.18,
    )
    mats = [m_roof, m_tr, m_glass]
    bm = bmesh.new()

    # Exact Modular Width: X in [-9.00..+9.00m] (18.0m W), ground seated at Y=0.000m
    # --- A. LEFT SECTION: Neutral Green-Roofed Factory Guardhouse (X=-8.85..-4.75m, Z=-2.10..+0.65m) ---
    # Industrial blue lower wainscot skirt (Y=0.00..0.55m)
    add_box_g(bm, (-6.80, 0.275, -0.725), (3.85, 0.55, 2.60), UV_TR_METRO_BLUE, 1, skip_bottom=True, skip_top=True)
    # Recessed inner plaster core (inset 15cm from front +Z=0.55 and gate-facing +X=-4.90 -> true 15cm window cutouts!)
    add_box_g(bm, (-6.875, 1.80, -0.80), (3.65, 2.50, 2.40), UV_ROOF_PLASTER, 0, skip_bottom=True)
    # Front (+Z) 15cm stone/plaster wall surround framing front observation window (X=-8.30..-5.30, Y=1.15..2.28)
    add_box_g(bm, (-6.80, 0.85, 0.475), (3.80, 0.60, 0.15), UV_ROOF_PLASTER, 0, skip_back=True, skip_bottom=True, skip_top=True)
    add_box_g(bm, (-6.80, 2.665, 0.475), (3.80, 0.77, 0.15), UV_ROOF_PLASTER, 0, skip_back=True, skip_top=True, skip_bottom=True)
    add_box_g(bm, (-8.50, 1.715, 0.475), (0.40, 1.13, 0.15), UV_ROOF_PLASTER, 0, skip_back=True, skip_top=True, skip_bottom=True)
    add_box_g(bm, (-5.10, 1.715, 0.475), (0.40, 1.13, 0.15), UV_ROOF_PLASTER, 0, skip_back=True, skip_top=True, skip_bottom=True)
    # Gate-facing (+X) 15cm wall surround framing side observation window (Z=-1.65..+0.20, Y=1.15..2.28)
    add_box_g(bm, (-4.975, 0.85, -0.725), (0.15, 0.60, 2.55), UV_ROOF_PLASTER, 0, skip_left=True, skip_bottom=True, skip_top=True)
    add_box_g(bm, (-4.975, 2.665, -0.725), (0.15, 0.77, 2.55), UV_ROOF_PLASTER, 0, skip_left=True, skip_top=True, skip_bottom=True)
    add_box_g(bm, (-4.975, 1.715, -1.825), (0.15, 1.13, 0.35), UV_ROOF_PLASTER, 0, skip_left=True, skip_top=True, skip_bottom=True)
    add_box_g(bm, (-4.975, 1.715, 0.375), (0.15, 1.13, 0.35), UV_ROOF_PLASTER, 0, skip_left=True, skip_top=True, skip_bottom=True)

    # True 15cm Recessed 3D Guardhouse Observation Windows with sills, mullions & mat_toe3_reflective_glass (mat 2)!
    tku.build_recessed_window_cutout(
        bm, center_g=(-6.80, 1.715, 0.55), width_m=3.00, height_m=1.13, depth_m=0.15, facing="+Z",
        mat_wall_idx=0, mat_frame_idx=0, mat_glass_idx=2,
        uv_jamb=UV_ROOF_PLASTER, uv_frame=UV_ROOF_DARK_STEEL, uv_sill=UV_ROOF_CONCRETE,
        mullions=2, frame_proud_m=0.045, sill_overhang_m=0.11, add_lintel_hood=False, add_outer_frame_bars=False,
    )
    tku.build_recessed_window_cutout(
        bm, center_g=(-4.90, 1.715, -0.725), width_m=1.85, height_m=1.13, depth_m=0.15, facing="+X",
        mat_wall_idx=0, mat_frame_idx=0, mat_glass_idx=2,
        uv_jamb=UV_ROOF_PLASTER, uv_frame=UV_ROOF_DARK_STEEL, uv_sill=UV_ROOF_CONCRETE,
        mullions=1, frame_proud_m=0.045, sill_overhang_m=0.10, add_lintel_hood=False, add_outer_frame_bars=False,
    )
    # Blue roof fascia band
    add_box_g(bm, (-6.80, 2.95, -0.725), (3.94, 0.22, 2.70), UV_TR_METRO_BLUE, 1)
    # Overhanging emerald-green corrugated pitched guardhouse roof (Y=3.05..3.88m, fb2_2_v3.png!)
    add_sloped_slab_z_g(bm, -9.00, -4.55, 3.22, 0.95, 3.85, -0.725, 0.08, UV_ROOF_GREEN_CORR, UV_ROOF_ZINC_CORR, UV_ROOF_DARK_STEEL, 0)
    add_sloped_slab_z_g(bm, -9.00, -4.55, 3.85, -0.725, 3.22, -2.35, 0.08, UV_ROOF_GREEN_CORR, UV_ROOF_ZINC_CORR, UV_ROOF_DARK_STEEL, 0)
    # Gable triangle fills under roof (left & right ends)
    add_tri_g(bm, (-8.72, 3.06, -2.02), (-8.72, 3.06, 0.58), (-8.72, 3.80, -0.725),
              (UV_ROOF_PLASTER[0], UV_ROOF_PLASTER[1]), (UV_ROOF_PLASTER[2], UV_ROOF_PLASTER[1]),
              (0.5 * (UV_ROOF_PLASTER[0] + UV_ROOF_PLASTER[2]), UV_ROOF_PLASTER[3]), 0)
    add_tri_g(bm, (-4.88, 3.06, 0.58), (-4.88, 3.06, -2.02), (-4.88, 3.80, -0.725),
              (UV_ROOF_PLASTER[0], UV_ROOF_PLASTER[1]), (UV_ROOF_PLASTER[2], UV_ROOF_PLASTER[1]),
              (0.5 * (UV_ROOF_PLASTER[0] + UV_ROOF_PLASTER[2]), UV_ROOF_PLASTER[3]), 0)

    # --- B. CENTER-LEFT SECTION: Recessed Sliding Steel Factory Gate (X=-4.55..+1.35m, 5.9m driveway) ---
    # Flanking white-plaster gate pillars w/ blue base skirt & stepped concrete caps
    for px in (-4.42, 1.38):
        add_box_g(bm, (px, 0.28, -0.15), (0.56, 0.56, 0.56), UV_TR_METRO_BLUE, 1, skip_bottom=True, skip_top=True)
        add_box_g(bm, (px, 1.62, -0.15), (0.52, 2.12, 0.52), UV_ROOF_PLASTER, 0, skip_bottom=True, skip_top=True)
        add_box_g(bm, (px, 2.74, -0.15), (0.64, 0.14, 0.64), UV_ROOF_CONCRETE, 0)
    # Flush concrete gate roller track threshold (Y=0.000..0.05m)
    add_box_g(bm, (-1.52, 0.025, -0.52), (5.50, 0.05, 0.28), UV_ROOF_CONCRETE, 0, skip_bottom=True)
    # Recessed sliding steel gate leaf (X=-4.12..+0.95m, Z=-0.52m, Y=0.08..2.28m)
    add_box_g(bm, (-1.58, 0.44, -0.52), (5.05, 0.72, 0.08), UV_ROOF_DARK_STEEL, 0)  # Solid lower steel kickplate
    add_box_g(bm, (-1.58, 2.24, -0.52), (5.05, 0.08, 0.08), UV_ROOF_DARK_STEEL, 0)  # Top rail
    add_box_g(bm, (-1.58, 1.54, -0.52), (5.05, 0.06, 0.07), UV_ROOF_DARK_STEEL, 0)  # Mid rail
    for gx in (-4.06, -3.24, -2.42, -1.58, -0.74, 0.08, 0.90):
        add_box_g(bm, (gx, 1.50, -0.52), (0.065, 1.44, 0.065), UV_ROOF_DARK_STEEL, 0, skip_top=True, skip_bottom=True)

    # --- C. CENTER-RIGHT SECTION: Neutral Feature Wall Plaque + Low Planter Trim (X=+1.64..+5.70m, fb2_2_v3.png!) ---
    # White plaster monument wall w/ crisp blue lower wainscot band & clean neutral architectural plaque (ZERO brands/flags!)
    add_box_g(bm, (3.67, 0.26, 0.00), (4.06, 0.52, 0.36), UV_TR_METRO_BLUE, 1, skip_bottom=True, skip_top=True)
    add_box_g(bm, (3.67, 1.56, 0.00), (4.06, 2.08, 0.34), UV_ROOF_PLASTER, 0, skip_bottom=True)
    add_box_g(bm, (3.67, 2.66, 0.00), (4.14, 0.12, 0.42), UV_ROOF_CONCRETE, 0)
    # Clean neutral white architectural sign plaque with crisp slim horizontal blue trim bar (ZERO text/brands!)
    add_box_g(bm, (3.67, 1.72, 0.20), (3.42, 0.92, 0.06), UV_TR_WHITE_ALU, 1, skip_back=True)
    add_box_g(bm, (3.67, 2.10, 0.235), (3.42, 0.14, 0.03), UV_TR_METRO_BLUE, 1, skip_back=True)
    # Low decorative planter box curb directly in front of feature wall (Z=+0.18..+1.18m, Y=0.000..0.46m)
    add_box_g(bm, (3.67, 0.20, 0.68), (3.85, 0.40, 1.00), UV_ROOF_CONCRETE, 0, skip_bottom=True)
    add_box_g(bm, (3.67, 0.43, 0.68), (3.94, 0.06, 1.06), UV_ROOF_PLASTER, 0)
    # Low clipped dark-green ornamental shrub top block inside planter (uses emerald roof sheet cleanly)
    add_box_g(bm, (3.67, 0.62, 0.68), (3.55, 0.34, 0.78), UV_ROOF_GREEN_CORR, 0, skip_bottom=True)

    # --- D. RIGHT SECTION: White-and-Blue Perimeter Wall Bays + Steel Security Fence (X=+5.70..+9.00m) ---
    # Continuous lower white plaster wall + blue wainscot band (Y=0.00..1.18m)
    add_box_g(bm, (7.35, 0.24, 0.00), (3.30, 0.48, 0.30), UV_TR_METRO_BLUE, 1, skip_bottom=True, skip_top=True)
    add_box_g(bm, (7.35, 0.83, 0.00), (3.30, 0.70, 0.28), UV_ROOF_PLASTER, 0, skip_bottom=True)
    add_box_g(bm, (7.35, 1.21, 0.00), (3.30, 0.06, 0.34), UV_ROOF_CONCRETE, 0, skip_bottom=True)
    # Square white plaster perimeter pillars with blue bases & caps at X=+5.72, +7.35, +8.77 (exact X_max = +9.00!)
    for px in (5.72, 7.35, 8.77):
        add_box_g(bm, (px, 0.26, 0.00), (0.40, 0.52, 0.40), UV_TR_METRO_BLUE, 1, skip_bottom=True, skip_top=True)
        add_box_g(bm, (px, 1.48, 0.00), (0.38, 1.92, 0.38), UV_ROOF_PLASTER, 0, skip_bottom=True, skip_top=True)
        add_box_g(bm, (px, 2.49, 0.00), (0.46, 0.10, 0.46), UV_ROOF_CONCRETE, 0)
    # Upper steel fence top/bottom rails & vertical security pickets between pillars (Y=1.24..2.32m)
    add_box_g(bm, (7.28, 2.28, 0.00), (3.08, 0.06, 0.06), UV_ROOF_DARK_STEEL, 0)
    add_box_g(bm, (7.28, 1.38, 0.00), (3.08, 0.05, 0.05), UV_ROOF_DARK_STEEL, 0)
    for fx in (6.12, 6.53, 6.94, 7.76, 8.17, 8.48):
        add_box_g(bm, (fx, 1.83, 0.00), (0.04, 0.86, 0.04), UV_ROOF_DARK_STEEL, 0, skip_top=True, skip_bottom=True)

    obj = bm_to_object("Kit_TOE3_KCN_FactoryWallGate", bm, mats, smooth=False, vcol=(1.0, 1.0, 1.0, 1.0))
    tku.apply_bevel_weighted_normals(
        obj,
        width_m=0.022,
        angle_limit_deg=35.0,
        only_materials={"mat_materials_roof", "mat_transit_arch"},
        min_edge_len_m=0.80,
        max_edge_count=12,
    )
    tku.bake_vertex_ao_and_dirt(
        obj,
        dirt_height_m=0.80,
        dirt_min=0.60,
        ao_samples=16,
        ao_dist_m=1.80,
        ao_strength=0.40,
        preserve_white_materials={"mat_toe3_reflective_glass"},
    )
    return tku.export_toe3_glb(
        [obj],
        os.path.join(BUILDINGS_DIR, "kit_toe3_kcn_factory_wall_gate.glb"),
        tex_uri_map=TEX_URI_MAP,
    )


# ===========================================================================
# 3. kit_toe3_kcn_silo_mega_plant.glb (36x22m, H=14.5m hall + 4 silos H=16m, <= 1,400 tris)
#    Reference: metric_seg_02_km01.png + s04..s07 SE mega-factory landmark
# ===========================================================================
def build_03_kit_toe3_kcn_silo_mega_plant():
    tku.clear_blender_scene()
    m_vt = tku.make_external_pbr_mat(
        "mat_km05_vungtau_bienhoa",
        albedo_path="vn_km05_vungtau_bienhoa_albedo.jpg",
        normal_path="vn_km05_vungtau_bienhoa_normal.png",
        orm_path="vn_km05_vungtau_bienhoa_orm.png",
        roughness=0.62,
        metallic=0.14,
        double_sided=False,
    )
    m_roof = tku.make_external_pbr_mat(
        "mat_materials_roof",
        albedo_path="vn_materials_roof_albedo.jpg",
        normal_path="vn_materials_roof_normal.png",
        orm_path="vn_materials_roof_orm.png",
        roughness=0.72,
        metallic=0.20,
        double_sided=False,
    )
    m_glass = tku.make_reflective_glass_mat(
        "mat_toe3_reflective_glass",
        tint=(0.14, 0.22, 0.30, 1.0),
        roughness=0.09,
        metallic=0.18,
    )
    mats = [m_vt, m_roof, m_glass]

    bm_flat = bmesh.new()
    bm_smooth = bmesh.new()

    # Exact Envelope: X in [-18.00..+18.00m] (36.0m W), Z in [-11.00..+11.00m] (22.0m D), Y in [0.00..16.00m]
    # --- A. MAIN PITCHED SILVER/WHITE CORRUGATED MEGA-FACTORY HALL (X=-18.00..+5.80m [23.8m W], Z=-10.80..+10.80m [21.6m D]) ---
    hx0, hx1 = -18.00, 5.80
    hcx = 0.5 * (hx0 + hx1)
    hw = hx1 - hx0
    hz0, hz1 = -10.80, 10.80
    hd = hz1 - hz0

    # 1. Reinforced Concrete Foundation Plinth (Y=0.000..1.55m)
    add_box_g(bm_flat, (hcx, 0.775, 0.0), (hw, 1.55, hd), UV_VT_CONC_FLYOVER, 0, skip_bottom=True, skip_top=True)
    # 2. Vertical Corrugated Silver-White Industrial Hall Walls (inset front +Z face by 0.16m inside office bay for true 16cm clerestory recess!)
    add_box_g(bm_flat, (hcx, 6.175, -0.08), (hw, 9.25, hd - 0.16), UV_VT_CORR_SILVER, 0, skip_bottom=True, skip_top=True)
    # Front (+Z) 16cm thick outer corrugated facade surround framing 9.8m x 1.85m clerestory office cutout (X=-16.80..-7.00, Y=7.60..9.45)
    add_box_g(bm_flat, (hcx, 4.575, hz1 - 0.08), (hw, 6.05, 0.16), UV_VT_CORR_SILVER, 0, skip_back=True, skip_bottom=True)
    add_box_g(bm_flat, (hcx, 10.125, hz1 - 0.08), (hw, 1.35, 0.16), UV_VT_CORR_SILVER, 0, skip_back=True, skip_top=True)
    add_box_g(bm_flat, (-17.40, 8.525, hz1 - 0.08), (1.20, 1.85, 0.16), UV_VT_CORR_SILVER, 0, skip_back=True)
    add_box_g(bm_flat, (-0.60, 8.525, hz1 - 0.08), (12.80, 1.85, 0.16), UV_VT_CORR_SILVER, 0, skip_back=True)
    # 3. Structural Vertical Rib Pilasters along Front (+Z) & Back (-Z) walls for crisp scale & shadow relief
    for px in (-17.60, -11.90, -6.10, -0.30, 5.40):
        add_box_g(bm_flat, (px, 6.175, hz1 + 0.16), (0.48, 9.25, 0.32), UV_VT_ACP_WHITE, 0, skip_back=True, skip_bottom=True, skip_top=True)
        add_box_g(bm_flat, (px, 6.175, hz0 - 0.16), (0.48, 9.25, 0.32), UV_VT_ACP_WHITE, 0, skip_front=True, skip_bottom=True, skip_top=True)

    # 4. True 16cm Recessed 3D Industrial Clerestory Office Window + Sills + Mullions + Reflective Glass (mat 2)
    tku.build_recessed_window_cutout(
        bm_flat, center_g=(-11.90, 8.525, hz1), width_m=9.80, height_m=1.85, depth_m=0.16, facing="+Z",
        mat_wall_idx=0, mat_frame_idx=1, mat_glass_idx=2,
        uv_jamb=UV_VT_ACP_WHITE, uv_frame=UV_ROOF_DARK_STEEL, uv_sill=UV_VT_CONC_FLYOVER,
        mullions=3, frame_proud_m=0.05, sill_overhang_m=0.14, add_lintel_hood=True, add_outer_frame_bars=False,
    )
    add_box_g(bm_flat, (-11.90, 5.15, hz1 + 0.65), (10.40, 0.24, 1.30), UV_ROOF_DARK_STEEL, 1, skip_back=True)
    # Two dark-steel industrial roll-up loading doors
    for dx in (-14.40, -9.40):
        add_box_g(bm_flat, (dx, 2.35, hz1 + 0.08), (3.40, 4.70, 0.16), UV_ROOF_DARK_STEEL, 1, skip_back=True, skip_bottom=True)

    # 5. Pitched Corrugated Silver Roof Slopes (Eave Y=10.80m -> Ridge Y=13.85m, overhang +-0.20m)
    add_sloped_slab_z_g(bm_flat, hx0 - 0.20, hx1 + 0.20, 10.80, 11.00, 13.85, 0.00, 0.22,
                        UV_VT_CORR_SILVER, UV_ROOF_DARK_STEEL, UV_VT_ACP_WHITE, 0)
    add_sloped_slab_z_g(bm_flat, hx0 - 0.20, hx1 + 0.20, 13.85, 0.00, 10.80, -11.00, 0.22,
                        UV_VT_CORR_SILVER, UV_ROOF_DARK_STEEL, UV_VT_ACP_WHITE, 0)
    # Gable End Triangular Walls (West X=hx0 and East X=hx1, Y=10.80..13.85m)
    add_tri_g(bm_flat, (hx0, 10.80, hz0), (hx0, 10.80, hz1), (hx0, 13.85, 0.0),
              (UV_VT_ACP_WHITE[0], UV_VT_ACP_WHITE[1]), (UV_VT_ACP_WHITE[2], UV_VT_ACP_WHITE[1]),
              (0.5 * (UV_VT_ACP_WHITE[0] + UV_VT_ACP_WHITE[2]), UV_VT_ACP_WHITE[3]), 0)
    add_tri_g(bm_flat, (hx1, 10.80, hz1), (hx1, 10.80, hz0), (hx1, 13.85, 0.0),
              (UV_VT_ACP_WHITE[0], UV_VT_ACP_WHITE[1]), (UV_VT_ACP_WHITE[2], UV_VT_ACP_WHITE[1]),
              (0.5 * (UV_VT_ACP_WHITE[0] + UV_VT_ACP_WHITE[2]), UV_VT_ACP_WHITE[3]), 0)

    # 6. Full-Length Industrial Roof Ridge Ventilator Monitor (Y=13.70..14.50m = exact 14.5m Hall Height!)
    add_box_g(bm_flat, (hcx, 14.10, 0.0), (hw - 1.60, 0.80, 1.80), UV_ROOF_DARK_STEEL, 1,
              uv_top=UV_VT_ACP_WHITE, skip_bottom=True)

    # 7. Angled Rooftop Dark-Blue Photovoltaic Solar Panel Arrays (3 pairs on front & rear roof slopes!)
    #    Mounted cleanly proud (+0.32m) above corrugated roof slope so solar blue glints clearly!
    for sx0, sx1 in ((-17.20, -10.00), (-9.40, -2.20), (-1.60, 5.10)):
        # Front (+Z) slope array (Z: 1.80..9.80, roof Y goes 13.35 -> 11.13)
        add_sloped_slab_z_g(bm_flat, sx0, sx1, 11.42, 9.80, 13.64, 1.80, 0.14,
                            UV_VT_SOLAR_ARRAY, UV_ROOF_DARK_STEEL, UV_ROOF_DARK_STEEL, 0)
        # Rear (-Z) slope array (Z: -9.80..-1.80)
        add_sloped_slab_z_g(bm_flat, sx0, sx1, 13.64, -1.80, 11.42, -9.80, 0.14,
                            UV_VT_SOLAR_ARRAY, UV_ROOF_DARK_STEEL, UV_ROOF_DARK_STEEL, 0)

    # --- B. CLUSTER OF 4 GLEAMING WHITE CYLINDRICAL STORAGE SILOS (R=2.6m, H=16.0m, 12-sided smooth!) ---
    # Heavy concrete silo foundation plinth pad (X=+7.80..+18.00m, Z=-8.40..+8.40m, Y=0.000..0.90m)
    add_box_g(bm_flat, (12.90, 0.45, 0.0), (10.20, 0.90, 16.80), UV_VT_CONC_FLYOVER, 0, skip_bottom=True)

    # 4 silos arranged in clean 2x2 cluster: centers at X=(10.50, 15.40? Wait: R=2.60 -> 2*2.60=5.20m min spacing!)
    # Place at X = +10.20 and +15.40 (center-to-center = 5.20m -> R=2.55 -> 0.10m clear air gap; max X = 15.40+2.55=17.95m <= 18.0m!)
    # Actually give even crisper gap: X = +9.95 and +15.35 (gap 0.30m, R=2.55 -> X_max = 17.90m!), Z = -4.20 and +4.20!
    silo_r = 2.58
    silo_centers = [
        (9.95, -4.10),
        (15.38, -4.10),
        (9.95, 4.10),
        (15.38, 4.10),
    ]
    for sx, sz in silo_centers:
        # Smooth 12-sided cylindrical barrel (Y=0.88..14.30m) + tapered conical crown (Y=14.30..16.00m)
        add_tube_g(
            bm_smooth,
            [(sx, 0.88, sz), (sx, 7.60, sz), (sx, 14.30, sz), (sx, 15.65, sz), (sx, 16.00, sz)],
            [silo_r, silo_r, silo_r, 0.72, 0.22],
            segs=12,
            uv_box=UV_VT_ACP_WHITE,
            mat_idx=0,
            cap_bot=False,
            cap_top=True,
            smooth=True,
            uv_v_repeat=2.0,
        )
        # Mid-height dark steel stiffening ring band for crisp industrial scale
        add_tube_g(
            bm_smooth,
            [(sx, 14.12, sz), (sx, 14.34, sz)],
            [silo_r + 0.08, silo_r + 0.08],
            segs=12,
            uv_box=UV_ROOF_DARK_STEEL,
            mat_idx=1,
            cap_bot=False,
            cap_top=False,
            smooth=True,
        )

    # Top galvanized steel service catwalk deck bridging all 4 silo crowns (Y=14.55m)
    add_box_g(bm_flat, (12.66, 14.55, 0.0), (6.40, 0.22, 9.60), UV_ROOF_DARK_STEEL, 1)
    # Catwalk perimeter safety handrails (4 slim bars)
    add_box_g(bm_flat, (12.66, 15.45, 4.72), (6.40, 0.08, 0.08), UV_ROOF_DARK_STEEL, 1)
    add_box_g(bm_flat, (12.66, 15.45, -4.72), (6.40, 0.08, 0.08), UV_ROOF_DARK_STEEL, 1)
    add_box_g(bm_flat, (15.80, 15.45, 0.0), (0.08, 0.08, 9.48), UV_ROOF_DARK_STEEL, 1)

    # --- C. ELEVATED STEEL PIPE-BRIDGE TRUSS CONNECTING SILOS TO MAIN FACTORY HALL ---
    # Spans X = +5.60..+10.20m at Y = 9.40..11.40m, Z = -1.25..+1.25m
    pb_x0, pb_x1 = 5.60, 10.20
    pb_y0, pb_y1 = 9.40, 11.40
    pb_z0, pb_z1 = -1.20, 1.20
    # 4 longitudinal truss chords
    for py in (pb_y0, pb_y1):
        for pz in (pb_z0, pb_z1):
            add_strut_g(bm_flat, (pb_x0, py, pz), (pb_x1, py, pz), 0.11, 4, UV_ROOF_DARK_STEEL, 1)
    # Vertical posts & diagonal truss web braces along both front & back truss planes
    pb_xs = (6.00, 7.80, 9.60)
    for pz in (pb_z0, pb_z1):
        for px in pb_xs:
            add_strut_g(bm_flat, (px, pb_y0, pz), (px, pb_y1, pz), 0.085, 3, UV_ROOF_DARK_STEEL, 1)
        add_strut_g(bm_flat, (6.00, pb_y0, pz), (7.80, pb_y1, pz), 0.075, 3, UV_ROOF_DARK_STEEL, 1)
        add_strut_g(bm_flat, (7.80, pb_y1, pz), (9.60, pb_y0, pz), 0.075, 3, UV_ROOF_DARK_STEEL, 1)
    # Support trestle H-frame legs grounded cleanly at Y=0.000m (X=+7.80m)
    for pz in (pb_z0, pb_z1):
        add_strut_g(bm_flat, (7.80, 0.00, pz), (7.80, pb_y0, pz), 0.14, 4, UV_ROOF_DARK_STEEL, 1)
    add_strut_g(bm_flat, (7.80, 4.60, pb_z0), (7.80, 4.60, pb_z1), 0.10, 3, UV_ROOF_DARK_STEEL, 1)
    add_strut_g(bm_flat, (7.80, pb_y0, pb_z0), (7.80, pb_y0, pb_z1), 0.11, 3, UV_ROOF_DARK_STEEL, 1)
    # Two gleaming cylindrical pneumatic industrial conveyor pipes running inside the truss bridge
    for pz in (-0.48, 0.48):
        add_tube_g(
            bm_smooth,
            [(5.40, 10.35, pz), (10.60, 10.35, pz)],
            [0.32, 0.32],
            segs=8,
            uv_box=UV_VT_ACP_WHITE,
            mat_idx=0,
            cap_bot=True,
            cap_top=True,
            smooth=True,
        )

    obj_flat = bm_to_object("Kit_TOE3_KCN_SiloPlant_Hall", bm_flat, mats, smooth=False, vcol=(1.0, 1.0, 1.0, 1.0))
    obj_smooth = bm_to_object("Kit_TOE3_KCN_SiloPlant_Silos", bm_smooth, mats, smooth=True, vcol=(1.0, 1.0, 1.0, 1.0))

    # Rev 6.1 Architectural Realism: 1-seg bevel + Weighted Normals on hall bays, loading canopy & silo plinth
    tku.apply_bevel_weighted_normals(
        obj_flat,
        width_m=0.040,
        angle_limit_deg=35.0,
        only_materials={"mat_km05_vungtau_bienhoa", "mat_materials_roof"},
        min_edge_len_m=1.10,
        max_edge_count=40,
    )
    # Cross-object BVH Crevice AO + Ground Dirt Gradient across hall, canopy, silos & concrete pad!
    tku.bake_vertex_ao_and_dirt(
        obj_flat,
        dirt_height_m=0.90,
        dirt_min=0.60,
        ao_samples=16,
        ao_dist_m=2.60,
        ao_strength=0.42,
        bvh_objs=[obj_flat, obj_smooth],
        preserve_white_materials={"mat_toe3_reflective_glass"},
    )
    tku.bake_vertex_ao_and_dirt(
        obj_smooth,
        dirt_height_m=0.90,
        dirt_min=0.60,
        ao_samples=16,
        ao_dist_m=2.40,
        ao_strength=0.38,
        bvh_objs=[obj_flat, obj_smooth],
    )
    return tku.export_toe3_glb(
        [obj_flat, obj_smooth],
        os.path.join(BUILDINGS_DIR, "kit_toe3_kcn_silo_mega_plant.glb"),
        tex_uri_map=TEX_URI_MAP,
    )


# ===========================================================================
# SHARED FOLIAGE CANOPY CARD HELPER
# ===========================================================================
def _add_canopy_card(bm_crown, crown_center_g: Vector, cx, cy, cz, sw, sh, yaw_jitter_deg, pitch_jitter_deg, roll_deg, uv_rect):
    pos = Vector((cx, cy, cz))
    rad = pos - crown_center_g
    if rad.length < 1e-4:
        rad = Vector((0.0, 1.0, 0.0))
    else:
        rad.normalize()

    horiz = Vector((rad.x, 0.0, rad.z))
    if horiz.length < 1e-4:
        horiz = Vector((1.0, 0.0, 0.0))
    else:
        horiz.normalize()
    tang = Vector((-horiz.z, 0.0, horiz.x))

    y_rad = math.radians(yaw_jitter_deg)
    p_rad = math.radians(pitch_jitter_deg)
    n_dir = (rad * math.cos(y_rad) + tang * math.sin(y_rad))
    n_dir = (n_dir + Vector((0.0, math.sin(p_rad), 0.0))).normalized()

    base_up = Vector((0.0, 1.0, 0.0)) if abs(n_dir.y) < 0.90 else Vector((0.0, 0.0, 1.0))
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


def _compute_strict_spherical_check(obj, min_dot=0.70):
    """Inspect Blender custom split normals in Godot-equivalent radial alignment."""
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


# ===========================================================================
# 4. tree_vn_toe3_frangipani_verge.glb (H~4.9m, R~3.2m, 320-450 tris, Spherical Normals)
#    Street-View Ref: s06_v1.png, s08_v0.png, s10_v0.png
# ===========================================================================
def build_04_tree_vn_toe3_frangipani_verge():
    tku.clear_blender_scene()
    m_bark = tku.make_external_pbr_mat(
        "mat_foliage_bark",
        albedo_path="vn_foliage_bark_albedo.jpg",
        normal_path="vn_foliage_bark_normal.png",
        roughness=0.90,
        metallic=0.0,
        alpha_mask=False,
        double_sided=False,
        normal_strength=0.95,
    )
    m_fol = tku.make_external_pbr_mat(
        "mat_foliage_mask",
        albedo_path="vn_foliage_atlas_rgba.png",
        roughness=0.68,
        metallic=0.0,
        alpha_mask=True,
        double_sided=True,
    )

    # --- A. Low-Branching Forked Multi-Branch Frangipani Trunk (~110 tris, smooth shaded) ---
    bm_trunk = bmesh.new()
    # Short stout gnarled basal trunk (vertical base ring -> exact minY=0.000m!)
    add_tube_g(
        bm_trunk,
        [(0.00, 0.00, 0.00), (0.00, 0.56, 0.00), (0.02, 1.18, 0.01)],
        [0.24, 0.19, 0.16],
        segs=6,
        uv_box=UV_BARK_SHADE,
        mat_idx=0,
        cap_bot=False,
        cap_top=True,
        smooth=True,
    )
    # 4 wide-spreading primary limbs radiating low like authentic highway-verge frangipani (s06_v1.png!)
    primary_limbs = [
        [(0.02, 1.05, 0.02), (0.85, 1.88, 0.58), (1.72, 2.72, 1.12)],
        [(0.00, 1.08, 0.00), (-0.88, 1.92, 0.52), (-1.78, 2.78, 0.98)],
        [(0.01, 1.10, -0.01), (0.55, 1.96, -0.84), (1.12, 2.86, -1.68)],
        [(-0.01, 1.06, -0.01), (-0.64, 1.86, -0.80), (-1.28, 2.74, -1.58)],
    ]
    for pts in primary_limbs:
        add_tube_g(bm_trunk, pts, [0.115, 0.082, 0.048], segs=4, uv_box=UV_BARK_SHADE, mat_idx=0, cap_bot=False, cap_top=True, smooth=True)

    # 2 secondary upward inner forks supporting upper dome center
    for pts in (
        [(0.52, 1.68, 0.35), (0.38, 2.78, 0.28)],
        [(-0.52, 1.72, -0.45), (-0.36, 2.84, -0.35)],
    ):
        add_tube_g(bm_trunk, pts, [0.072, 0.042], segs=4, uv_box=UV_BARK_SHADE, mat_idx=0, cap_bot=False, cap_top=True, smooth=True)

    trunk_obj = bm_to_object("Tree_VN_Frangipani_Trunk", bm_trunk, [m_bark], smooth=True, vcol=(1.0, 1.0, 1.0, 1.0))
    # Subtle root/trunk ground-dirt gradient in COLOR_0 (0.68 -> 1.00 along base; crown stays pure white!)
    tku.bake_vertex_ao_and_dirt(
        trunk_obj,
        dirt_height_m=1.10,
        dirt_min=0.68,
        ao_samples=12,
        ao_dist_m=1.10,
        ao_strength=0.24,
    )

    # --- B. Wide-Spreading Lush Rounded Crown (46 tight-cropped octagonal cards = 276 tris -> total ~390 tris!) ---
    bm_crown = bmesh.new()
    crown_center_g = Vector((0.0, 3.25, 0.0))

    # Tier 1: Wide low-hanging spreading umbrella skirt (16 cards, R_xz ~ 2.45..2.85m -> outer tips reach ~3.2m!)
    for i in range(16):
        ang = (2.0 * math.pi * i / 16.0) + 0.10 * math.sin(i * 1.9)
        lobe = 0.24 * math.cos(4.0 * ang - 0.50)
        r_xz = 2.55 + lobe + 0.14 * math.sin(i * 2.3)
        cy = 2.66 + 0.18 * math.cos(i * 2.1)
        sw = 1.86 + 0.16 * ((i % 3) - 1) * 0.5
        sh = 1.56 + 0.14 * (((i + 1) % 3) - 1) * 0.5
        uv = UV_FOL_LEAF_A_TIGHT if (i % 2 == 0) else UV_FOL_LEAF_B_TIGHT
        _add_canopy_card(
            bm_crown, crown_center_g,
            r_xz * math.cos(ang), cy, r_xz * math.sin(ang),
            sw, sh, 20.0 if (i % 2 == 0) else -20.0, -6.0 + (i % 3) * 4.0, (i * 53) % 360, uv,
        )

    # Tier 2: Full rounded mid-umbrella crown (14 cards, R_xz ~ 1.75..2.18m, Y ~ 3.45..3.90m)
    for i in range(14):
        ang = (2.0 * math.pi * i / 14.0) + 0.24
        lobe = 0.20 * math.cos(4.0 * ang - 0.30)
        r_xz = 1.92 + lobe + 0.14 * math.cos(i * 1.7)
        cy = 3.64 + 0.20 * math.sin(i * 1.9 + 0.4)
        sw = 1.84 + 0.14 * math.sin(i * 1.5)
        sh = 1.62 + 0.14 * math.cos(i * 1.3)
        uv = UV_FOL_LEAF_B_TIGHT if (i % 2 == 0) else UV_FOL_LEAF_A_TIGHT
        _add_canopy_card(
            bm_crown, crown_center_g,
            r_xz * math.cos(ang), cy, r_xz * math.sin(ang),
            sw, sh, -22.0 if (i % 2 == 0) else 22.0, 8.0 + (i % 3) * 4.0, (i * 67 + 15) % 360, uv,
        )

    # Tier 3: Upper sunlit rounded dome (10 cards, R_xz ~ 1.05..1.38m, Y ~ 4.18..4.50m)
    for i in range(10):
        ang = (2.0 * math.pi * i / 10.0) + 0.40
        r_xz = 1.18 + 0.14 * math.sin(i * 2.1)
        cy = 4.28 + 0.14 * math.cos(i * 1.7)
        uv = UV_FOL_LEAF_A_TIGHT if (i % 2 == 0) else UV_FOL_LEAF_B_TIGHT
        _add_canopy_card(
            bm_crown, crown_center_g,
            r_xz * math.cos(ang), cy, r_xz * math.sin(ang),
            1.68, 1.48, 18.0 if (i % 2 == 0) else -18.0, 14.0, (i * 79 + 22) % 360, uv,
        )

    # Tier 4: Sunlit crown apex puffs (6 volumetric crossed dome-top cards reaching H ~ 4.95-5.10m)
    apex_cards = [
        (0.56, 4.46, 0.34, 1.52, 1.34, 18.0, 12.0, 24.0, UV_FOL_LEAF_A_TIGHT),
        (-0.58, 4.50, 0.30, 1.54, 1.36, -18.0, 12.0, 118.0, UV_FOL_LEAF_B_TIGHT),
        (-0.18, 4.48, -0.60, 1.50, 1.32, 15.0, 12.0, 212.0, UV_FOL_LEAF_A_TIGHT),
        (0.46, 4.42, -0.46, 1.48, 1.30, -16.0, 10.0, 304.0, UV_FOL_LEAF_B_TIGHT),
        (0.22, 4.62, 0.18, 1.42, 1.24, 38.0, 8.0, 42.0, UV_FOL_LEAF_A_TIGHT),
        (-0.24, 4.58, -0.20, 1.40, 1.22, -40.0, 8.0, 145.0, UV_FOL_LEAF_B_TIGHT),
    ]
    for spec in apex_cards:
        _add_canopy_card(bm_crown, crown_center_g, *spec)

    crown_obj = bm_to_object("Tree_VN_Frangipani_Crown", bm_crown, [m_fol], smooth=True, vcol=(1.0, 1.0, 1.0, 1.0))

    # Bake TOE3 Spherical Normals (blend=0.94, upward_bias=0.16 -> >=95% crown verts dot >= 0.70!)
    sph_stats = tku.apply_spherical_normals(crown_obj, center=None, blend=0.94, upward_bias=0.16)
    ratio_70, mean_dot = _compute_strict_spherical_check(crown_obj, min_dot=0.70)
    print(f"[FRANGIPANI SPHERICAL] utils={sph_stats} | dot>=0.70={ratio_70*100:.1f}% mean_dot={mean_dot:.3f}")

    res = tku.export_toe3_glb(
        [trunk_obj, crown_obj],
        os.path.join(FOLIAGE_DIR, "tree_vn_toe3_frangipani_verge.glb"),
        tex_uri_map=TEX_URI_MAP,
        foliage_mats={"mat_foliage_mask": 0.45},
    )
    res["spherical_stats"] = {"ratio_70": round(ratio_70, 4), "mean_dot": round(mean_dot, 4)}
    return res


# ===========================================================================
# 5. tree_vn_toe3_ashoka_columnar.glb (H~6.9m, base R~1.35m, 280-400 tris, Spherical Normals)
#    Street-View Ref: fb2_2_v3.png, fb1_3 (conical manicured Polyalthia / Ashoka ornamental tree)
# ===========================================================================
def build_05_tree_vn_toe3_ashoka_columnar():
    tku.clear_blender_scene()
    m_bark = tku.make_external_pbr_mat(
        "mat_foliage_bark",
        albedo_path="vn_foliage_bark_albedo.jpg",
        normal_path="vn_foliage_bark_normal.png",
        roughness=0.90,
        metallic=0.0,
        alpha_mask=False,
        double_sided=False,
        normal_strength=0.95,
    )
    m_fol = tku.make_external_pbr_mat(
        "mat_foliage_mask",
        albedo_path="vn_foliage_atlas_rgba.png",
        roughness=0.66,
        metallic=0.0,
        alpha_mask=True,
        double_sided=True,
    )

    # --- A. Straight Slender Central Trunk (~48 tris, smooth shaded, visible Y=0.00..0.95m base!) ---
    bm_trunk = bmesh.new()
    add_tube_g(
        bm_trunk,
        [(0.0, 0.00, 0.0), (0.0, 1.15, 0.0), (0.0, 2.85, 0.0), (0.0, 4.65, 0.0), (0.0, 6.00, 0.0)],
        [0.145, 0.120, 0.095, 0.065, 0.025],
        segs=6,
        uv_box=UV_BARK_SHADE,
        mat_idx=0,
        cap_bot=False,
        cap_top=True,
        smooth=True,
    )
    trunk_obj = bm_to_object("Tree_VN_Ashoka_Trunk", bm_trunk, [m_bark], smooth=True, vcol=(1.0, 1.0, 1.0, 1.0))
    # Subtle root/trunk ground-dirt gradient in COLOR_0 (0.68 -> 1.00 along base; crown stays pure white!)
    tku.bake_vertex_ao_and_dirt(
        trunk_obj,
        dirt_height_m=1.10,
        dirt_min=0.68,
        ao_samples=12,
        ao_dist_m=1.10,
        ao_strength=0.22,
    )

    # --- B. Tall Slender Conical Manicured Ashoka Crown (48 tight octagonal cards = 288 tris -> total ~340 tris!) ---
    # CRITICAL: Cards orient horizontally outward along the cone slope (NEVER flat horizontal pancakes!)
    # so the manicured evergreen Ashoka spire reads lush and solid from every street-level angle (fb2_2_v3.png!),
    # while apply_spherical_normals() still bakes smooth radial/spherical custom split normals (>=98% dot>=0.70)!
    bm_crown = bmesh.new()

    def add_conical_card(cx, cy, cz, sw, sh, out_ang_rad, tilt_up_deg, yaw_jitter_deg, roll_deg, uv_rect):
        # Outward cone-surface normal: horizontal radial direction tilted gently upward along cone slope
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

    # 6 neatly tapering overlapping evergreen conical rings from Y=1.45m (base R~1.35m) up to Y=6.00m
    cone_tiers = [
        # (n_cards, y_center, ring_r_xz, card_w, card_h, ang_offset, tilt_up_deg)
        (9, 1.52, 0.88, 1.34, 1.48, 0.00, 6.0),
        (9, 2.46, 0.78, 1.26, 1.42, 0.35, 10.0),
        (8, 3.38, 0.66, 1.18, 1.34, 0.18, 14.0),
        (7, 4.26, 0.52, 1.06, 1.24, 0.44, 16.0),
        (6, 5.10, 0.38, 0.92, 1.14, 0.22, 18.0),
        (5, 5.86, 0.24, 0.76, 1.04, 0.52, 20.0),
    ]
    idx_global = 0
    for n_cards, cy, r_xz, sw, sh, a_off, tilt_deg in cone_tiers:
        for i in range(n_cards):
            ang = (2.0 * math.pi * i / float(n_cards)) + a_off + 0.05 * math.sin(idx_global * 1.7)
            r_j = r_xz + 0.04 * math.cos(idx_global * 2.1)
            y_j = cy + 0.07 * math.sin(idx_global * 2.3)
            uv = UV_FOL_LEAF_A_TIGHT if (idx_global % 2 == 0) else UV_FOL_LEAF_B_TIGHT
            yaw_j = 18.0 if (i % 2 == 0) else -18.0
            add_conical_card(
                r_j * math.cos(ang), y_j, r_j * math.sin(ang),
                sw, sh, ang, tilt_deg, yaw_j, (idx_global * 37) % 360, uv,
            )
            idx_global += 1

    # 4 upright slender crossed evergreen spearhead apex cards reaching cleanly to H ~ 6.95-7.05m!
    apex_specs = [
        (0.08, 6.45, 0.06, 0.64, 1.16, 0.40, 12.0, 0.0, 12.0, UV_FOL_LEAF_A_TIGHT),
        (-0.08, 6.48, 0.06, 0.62, 1.14, 2.00, 12.0, 0.0, 96.0, UV_FOL_LEAF_B_TIGHT),
        (-0.07, 6.46, -0.08, 0.62, 1.14, 3.60, 12.0, 0.0, 188.0, UV_FOL_LEAF_A_TIGHT),
        (0.07, 6.52, -0.07, 0.58, 1.12, 5.20, 14.0, 0.0, 274.0, UV_FOL_LEAF_B_TIGHT),
    ]
    for spec in apex_specs:
        add_conical_card(*spec)

    crown_obj = bm_to_object("Tree_VN_Ashoka_Crown", bm_crown, [m_fol], smooth=True, vcol=(1.0, 1.0, 1.0, 1.0))

    # Bake TOE3 Spherical Normals (blend=0.95, upward_bias=0.14 -> >=95% crown verts dot >= 0.70!)
    sph_stats = tku.apply_spherical_normals(crown_obj, center=None, blend=0.95, upward_bias=0.14)
    ratio_70, mean_dot = _compute_strict_spherical_check(crown_obj, min_dot=0.70)
    print(f"[ASHOKA SPHERICAL] utils={sph_stats} | dot>=0.70={ratio_70*100:.1f}% mean_dot={mean_dot:.3f}")

    res = tku.export_toe3_glb(
        [trunk_obj, crown_obj],
        os.path.join(FOLIAGE_DIR, "tree_vn_toe3_ashoka_columnar.glb"),
        tex_uri_map=TEX_URI_MAP,
        foliage_mats={"mat_foliage_mask": 0.45},
    )
    res["spherical_stats"] = {"ratio_70": round(ratio_70, 4), "mean_dot": round(mean_dot, 4)}
    return res


# ===========================================================================
# 6. prop_vn_hv_lattice_pylon.glb (H~28.0m, 4.6x4.6m -> 1.2x1.2m, <= 520 tris, 1 mat)
#    Street-View Ref: s10_v3.png (galvanized steel HV transmission pylon on NW KCN BH1 flank)
# ===========================================================================
def build_06_prop_vn_hv_lattice_pylon():
    tku.clear_blender_scene()
    m_roof = tku.make_external_pbr_mat(
        "mat_materials_roof",
        albedo_path="vn_materials_roof_albedo.jpg",
        normal_path="vn_materials_roof_normal.png",
        orm_path="vn_materials_roof_orm.png",
        roughness=0.52,
        metallic=0.35,
        double_sided=False,
    )
    bm = bmesh.new()

    # Exact Envelope: Base 4.6m x 4.6m (half-width 2.30m) -> Top cage 1.2m x 1.2m (hw 0.60m) -> Peak H=28.00m
    # Structural tiers: (y, half_width)
    tiers = [
        (0.55, 2.30),   # Tier 0: atop concrete footing pedestals
        (8.60, 1.42),   # Tier 1: lower waist
        (17.40, 0.84),  # Tier 2: mid trunk (just below lower cross-arms)
        (24.80, 0.60),  # Tier 3: upper cage (above upper cross-arms, 1.2m x 1.2m)
    ]
    peak_g = (0.0, 28.00, 0.0)
    corners = [(-1, -1), (1, -1), (1, 1), (-1, 1)]

    # 1. Four Compact Concrete Footing Pedestals grounded flush at Y=0.000m (40 tris)
    for sx, sz in corners:
        add_box_g(bm, (sx * 2.30, 0.30, sz * 2.30), (0.58, 0.60, 0.58), UV_ROOF_CONCRETE, 0, skip_bottom=True)

    # 2. Four Continuous Tapered Galvanized Steel Corner Legs (4 x 18 = 72 tris) + 4 Peak Spire Struts (24 tris)
    for sx, sz in corners:
        leg_pts = [(sx * hw, y, sz * hw) for (y, hw) in tiers]
        add_tube_g(
            bm,
            leg_pts,
            [0.145, 0.120, 0.100, 0.085],
            segs=3,
            uv_box=UV_ROOF_ZINC_CORR,
            mat_idx=0,
            cap_bot=False,
            cap_top=False,
            smooth=False,
        )
        # Apex ground-wire spire strut converging to (0, 28.00, 0)
        y_top, hw_top = tiers[-1]
        add_strut_g(bm, (sx * hw_top, y_top, sz * hw_top), peak_g, 0.072, 3, UV_ROOF_ZINC_CORR, 0)

    # 3. Horizontal Perimeter Ring Girts at Tiers 1, 2, 3 (3 x 4 x 6 = 72 tris)
    for y, hw in tiers[1:]:
        ring_pts = [(sx * hw, y, sz * hw) for (sx, sz) in corners]
        for ci in range(4):
            p0 = ring_pts[ci]
            p1 = ring_pts[(ci + 1) % 4]
            add_strut_g(bm, p0, p1, 0.075, 3, UV_ROOF_ZINC_CORR, 0)

    # 4. Crisp 4-Sided X-Bracing Across All 3 Trunk Bays (3 bays x 4 faces x 2 diags x 6 tris = 144 tris)
    for bi in range(len(tiers) - 1):
        y0, hw0 = tiers[bi]
        y1, hw1 = tiers[bi + 1]
        r0 = [(sx * hw0, y0, sz * hw0) for (sx, sz) in corners]
        r1 = [(sx * hw1, y1, sz * hw1) for (sx, sz) in corners]
        for ci in range(4):
            cn = (ci + 1) % 4
            add_strut_g(bm, r0[ci], r1[cn], 0.056, 3, UV_ROOF_ZINC_CORR, 0)
            add_strut_g(bm, r0[cn], r1[ci], 0.056, 3, UV_ROOF_ZINC_CORR, 0)

    # 5. Two Pairs of Angled Galvanized Insulator Cross-Arms + Glazed Ceramic Insulator Discs!
    #    Lower pair at Y=18.8m spanning X=+-4.60m; Upper pair at Y=23.6m spanning X=+-3.85m
    arm_specs = [
        # (y_root_bot, y_root_top, y_tip, x_tip, hw_root)
        (17.90, 19.65, 18.85, 4.60, 0.80),
        (22.70, 24.40, 23.65, 3.85, 0.65),
    ]
    for y_rb, y_rt, y_tip, x_tip, hw_r in arm_specs:
        for side in (-1.0, 1.0):
            tip = (side * x_tip, y_tip, 0.0)
            # Twin angled upper tension chords (front & back of tower face -> crisp 3D pyramid arm!)
            add_strut_g(bm, (side * hw_r, y_rt, -hw_r), tip, 0.068, 3, UV_ROOF_ZINC_CORR, 0)
            add_strut_g(bm, (side * hw_r, y_rt, hw_r), tip, 0.068, 3, UV_ROOF_ZINC_CORR, 0)
            # Lower horizontal/angled compression strut
            add_strut_g(bm, (side * hw_r, y_rb, 0.0), tip, 0.075, 3, UV_ROOF_ZINC_CORR, 0)

            # Hanging Ceramic Insulator String beneath cross-arm tip (compact 4-sided porcelain bell discs, 18 tris each!)
            ins_x = side * (x_tip - 0.14)
            add_tube_g(
                bm,
                [
                    (ins_x, y_tip, 0.0),
                    (ins_x, y_tip - 0.72, 0.0),
                    (ins_x, y_tip - 1.55, 0.0),
                ],
                [0.11, 0.24, 0.10],
                segs=4,
                uv_box=UV_ROOF_INSULATOR,
                mat_idx=0,
                cap_bot=True,
                cap_top=False,
                smooth=False,
            )

    obj = bm_to_object("Prop_VN_HV_LatticePylon", bm, [m_roof], smooth=False, vcol=(1.0, 1.0, 1.0, 1.0))
    # Concrete footing & lower truss ground-dirt gradient + joint AO in COLOR_0
    tku.bake_vertex_ao_and_dirt(
        obj,
        dirt_height_m=1.20,
        dirt_min=0.62,
        ao_samples=16,
        ao_dist_m=1.60,
        ao_strength=0.34,
    )
    return tku.export_toe3_glb(
        [obj],
        os.path.join(PROPS_DIR, "prop_vn_hv_lattice_pylon.glb"),
        tex_uri_map=TEX_URI_MAP,
    )


# ===========================================================================
# BUILD ALL 6 GLBs + DAYLIGHT CYCLES QA CONTACT SHEET
# ===========================================================================
def build_all_6_seg02_km01_glbs():
    builders = [
        build_01_hero_kcn_bienhoa2_arch_gate,
        build_02_kit_toe3_kcn_factory_wall_gate,
        build_03_kit_toe3_kcn_silo_mega_plant,
        build_04_tree_vn_toe3_frangipani_verge,
        build_05_tree_vn_toe3_ashoka_columnar,
        build_06_prop_vn_hv_lattice_pylon,
    ]
    print("=== BUILDING ALL 6 v0.2.7 seg_02_km01 TARGETED TOE3 GLBs (+0 NEW TEXTURES) ===")
    results = [fn() for fn in builders]
    tku.clear_blender_scene()

    tot_tris = sum(r["tris"] for r in results)
    tot_kb = sum(r["bytes"] for r in results) / 1024.0
    print(f"=== COMPLETE: {len(results)}/6 GLBs | Total Tris={tot_tris:,d} | GLB Disk={tot_kb:.1f} KB ===")
    for r in results:
        ax, ay, az = r["aabb"]["x"], r["aabb"]["y"], r["aabb"]["z"]
        extra = ""
        if "spherical_stats" in r:
            ss = r["spherical_stats"]
            extra = f" | dot>=0.70={ss['ratio_70']*100:.1f}% mean={ss['mean_dot']:.3f}"
        print(
            f"  {os.path.basename(r['path']):38s} | W={ax[1]-ax[0]:5.2f}m H={ay[1]-ay[0]:5.2f}m "
            f"D={az[1]-az[0]:5.2f}m | minY={ay[0]:+.3f} | tris={r['tris']:4d} | {r['bytes']/1024:5.1f} KB | "
            f"COLOR_0={r['has_color_0']}{extra}"
        )
    return results


def _apply_tint_to_imported(objs, tint_rgb):
    """Preview MultiMesh-style albedo tint_rgb in Cycles QA render."""
    tr, tg, tb = tint_rgb
    done_mats = {}
    for o in objs:
        if o.type != "MESH" or not o.data:
            continue
        for idx, mat in enumerate(o.data.materials):
            if mat is None:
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
    """Render a crisp daytime Cycles showcase of all 6 seg_02_km01 TOE3 GLBs to _staging/world_vn_qa/."""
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
    scene.view_settings.exposure = 0.08

    world = bpy.data.worlds.new("QA_Seg02_Daylight")
    scene.world = world
    world.use_nodes = True
    nt = world.node_tree
    nt.nodes.clear()
    bg = nt.nodes.new("ShaderNodeBackground")
    bg.inputs["Color"].default_value = (0.48, 0.70, 0.96, 1.0)
    bg.inputs["Strength"].default_value = 0.78
    out = nt.nodes.new("ShaderNodeOutputWorld")
    nt.links.new(bg.outputs["Background"], out.inputs["Surface"])

    # Raking warm Vietnamese afternoon sun to highlight spherical-normal foliage, silo curvature & arch bevels
    sun_d = bpy.data.lights.new("QA_Sun", type="SUN")
    sun_d.energy = 3.9
    sun_d.angle = math.radians(1.5)
    sun_d.color = (1.0, 0.96, 0.90)
    sun_o = bpy.data.objects.new("QA_Sun", sun_d)
    bpy.context.collection.objects.link(sun_o)
    sun_o.rotation_euler = (math.radians(46.0), math.radians(16.0), math.radians(-38.0))

    # Matte industrial asphalt/concrete showcase courtyard
    bpy.ops.mesh.primitive_plane_add(size=300.0, location=(0.0, 0.0, -0.005))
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

    # Lay out all 6 assets in a clean, unoccluded, readable diorama:
    # 1. Foreground Left: Iconic KCN Bien Hoa 2 Arch Gate (angled slightly so tubular arch + stone pylon + bullnose shine!)
    import_glb("heroes/hero_kcn_bienhoa2_arch_gate.glb", (-15.5, 0.0, 8.0), rot_y_deg=18.0)

    # 2. Foreground Center-Right: Modular 18m Factory Perimeter Wall + Green-Roofed Guardhouse + Gate
    import_glb("buildings/kit_toe3_kcn_factory_wall_gate.glb", (11.5, 0.0, 12.0), rot_y_deg=-12.0)

    # 3. Midground Center-Right: Mega Solar-Roof Factory Hall + 4 Gleaming White Cylindrical Silos + Pipe Bridge
    import_glb("buildings/kit_toe3_kcn_silo_mega_plant.glb", (10.5, 0.0, -14.0), rot_y_deg=-14.0)

    # 4. Midground Far-Left: Tall 28m High-Voltage Galvanized Lattice Transmission Pylon rising against sky!
    import_glb("props/prop_vn_hv_lattice_pylon.glb", (-26.5, 0.0, -14.0), rot_y_deg=24.0)

    # 5. Foreground Center & Right: Low-Branching Frangipani Verge Trees (2 tinted instances showing MultiMesh tint_rgb!)
    import_glb("foliage/tree_vn_toe3_frangipani_verge.glb", (-2.0, 0.0, 18.5), rot_y_deg=20.0, tint_rgb=(0.95, 1.03, 0.92))
    import_glb("foliage/tree_vn_toe3_frangipani_verge.glb", (5.5, 0.0, 20.5), rot_y_deg=155.0, scale=0.92, tint_rgb=(1.06, 1.00, 0.84))

    # 6. Foreground Right-Flank (beside factory wall, just like fb2_2_v3.png!): Conical Ashoka Trees (3 tinted instances!)
    import_glb("foliage/tree_vn_toe3_ashoka_columnar.glb", (21.5, 0.0, 14.5), rot_y_deg=10.0, tint_rgb=(0.90, 1.00, 0.90))
    import_glb("foliage/tree_vn_toe3_ashoka_columnar.glb", (25.2, 0.0, 11.5), rot_y_deg=128.0, scale=1.06, tint_rgb=(1.02, 1.04, 0.88))
    import_glb("foliage/tree_vn_toe3_ashoka_columnar.glb", (16.5, 0.0, 18.8), rot_y_deg=235.0, scale=0.90, tint_rgb=(0.82, 0.96, 0.88))

    cd = bpy.data.cameras.new("QA_Cam")
    cd.lens = 28.0
    cd.clip_end = 500.0
    cam = bpy.data.objects.new("QA_Cam", cd)
    bpy.context.collection.objects.link(cam)
    cam.location = tku.g2b(2.0, 14.5, 58.0)
    target = tku.g2b(-1.5, 7.2, 0.5)
    cam.rotation_euler = (target - cam.location).to_track_quat("-Z", "Y").to_euler()
    scene.camera = cam

    out_p = os.path.join(QA_DIR, "seg02_km01_toe3_kit_qa.png")
    scene.render.filepath = out_p
    bpy.ops.render.render(write_still=True)
    print(f"[QA RENDER] Saved {out_p}")
    tku.clear_blender_scene()
    return out_p


def render_v027_rev61_kit_qa():
    """Render studio Cycles QA sheet (_staging/world_vn_qa/v027_rev61_kit_qa.png) showcasing ALL Rev 6.1 assets:
    4 upgraded modular kit_toe3_* shophouse pieces + 6 upgraded seg_02 Km 01 GLBs + 3 new roadside grass/weed tufts!
    """
    os.makedirs(QA_DIR, exist_ok=True)
    tku.clear_blender_scene()

    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = 36
    scene.cycles.use_denoising = True
    scene.cycles.max_bounces = 6
    scene.cycles.transparent_max_bounces = 12
    scene.render.resolution_x = 1600
    scene.render.resolution_y = 900
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    scene.view_settings.view_transform = "AgX"
    scene.view_settings.exposure = 0.08

    world = bpy.data.worlds.new("QA_Rev61_Daylight")
    scene.world = world
    world.use_nodes = True
    nt = world.node_tree
    nt.nodes.clear()
    bg = nt.nodes.new("ShaderNodeBackground")
    bg.inputs["Color"].default_value = (0.45, 0.70, 0.98, 1.0)
    bg.inputs["Strength"].default_value = 0.85
    out = nt.nodes.new("ShaderNodeOutputWorld")
    nt.links.new(bg.outputs["Background"], out.inputs["Surface"])

    # Raking afternoon sunlight to catch beveled edges, sky-reflective recessed glass & Vertex AO dirt!
    sun_d = bpy.data.lights.new("QA_Sun", type="SUN")
    sun_d.energy = 4.0
    sun_d.angle = math.radians(1.2)
    sun_d.color = (1.0, 0.96, 0.90)
    sun_o = bpy.data.objects.new("QA_Sun", sun_d)
    bpy.context.collection.objects.link(sun_o)
    sun_o.rotation_euler = (math.radians(44.0), math.radians(14.0), math.radians(-36.0))

    # Matte courtyard ground plane
    bpy.ops.mesh.primitive_plane_add(size=300.0, location=(0.0, 0.0, -0.005))
    gnd = bpy.context.active_object
    gm = bpy.data.materials.new("QA_Ground")
    gm.use_nodes = True
    bsdf_g = gm.node_tree.nodes["Principled BSDF"]
    bsdf_g.inputs["Base Color"].default_value = (0.31, 0.33, 0.29, 1.0)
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

    # --- 1. Foreground Left: Upgraded 2-Floor Modular Shophouse (all 4 kit_toe3_* GLBs with recessed glass, bevel & AO!) ---
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=tku.g2b(-21.0, 3.60, 12.15))
    core = bpy.context.active_object
    core.scale = (3.92, 5.40, 7.18)
    cm = bpy.data.materials.new("QA_Core")
    cm.use_nodes = True
    cm.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.72, 0.69, 0.63, 1.0)
    cm.node_tree.nodes["Principled BSDF"].inputs["Roughness"].default_value = 0.88
    core.data.materials.append(cm)
    import_glb("modular/kit_toe3_facade_wall_4m.glb", (-21.0, 0.0, 15.0), tint_rgb=(1.02, 0.98, 0.92))
    import_glb("modular/kit_toe3_facade_wall_4m.glb", (-21.0, 3.60, 15.0), tint_rgb=(1.02, 0.98, 0.92))
    import_glb("modular/kit_toe3_awning_corrugated.glb", (-21.0, 0.0, 15.175))
    import_glb("modular/kit_toe3_balcony_rail.glb", (-21.0, 3.60, 15.175))
    import_glb("modular/kit_toe3_roof_tin_gable.glb", (-21.0, 7.20, 12.20), tint_rgb=(0.90, 0.96, 1.04))

    # --- 2. Center-Left Midground: Upgraded KCN Bien Hoa 2 Arch Gate (beveled pylons, recessed guardhouse glass, AO dirt!) ---
    import_glb("heroes/hero_kcn_bienhoa2_arch_gate.glb", (-6.0, 0.0, 4.5), rot_y_deg=14.0)

    # --- 3. Foreground Center-Right: Upgraded 18m KCN Factory Wall & Green-Roofed Guardhouse (15cm recessed glass + AO!) ---
    import_glb("buildings/kit_toe3_kcn_factory_wall_gate.glb", (14.5, 0.0, 13.5), rot_y_deg=-15.0)

    # --- 4. Background Center-Right: Upgraded Mega Solar-Roof Silo Plant (16cm recessed clerestory glass + bevel + cross AO!) ---
    import_glb("buildings/kit_toe3_kcn_silo_mega_plant.glb", (14.0, 0.0, -15.5), rot_y_deg=-14.0)

    # --- 5. Background Far-Left: Upgraded 28m HV Lattice Pylon (base ground dirt AO!) ---
    import_glb("props/prop_vn_hv_lattice_pylon.glb", (-25.0, 0.0, -14.0), rot_y_deg=20.0)

    # --- 6. Upgraded Verge Frangipani & Conical Ashoka Trees (trunk ground dirt + 100% Spherical Normals!) ---
    import_glb("foliage/tree_vn_toe3_frangipani_verge.glb", (-10.5, 0.0, 18.5), rot_y_deg=25.0, tint_rgb=(0.95, 1.02, 0.92))
    import_glb("foliage/tree_vn_toe3_ashoka_columnar.glb", (24.0, 0.0, 12.5), rot_y_deg=15.0, tint_rgb=(0.92, 1.00, 0.90))
    import_glb("foliage/tree_vn_toe3_ashoka_columnar.glb", (27.2, 0.0, 9.5), rot_y_deg=140.0, scale=1.06, tint_rgb=(1.02, 1.04, 0.88))

    # --- 7. HERO FOREGROUND ROW: Close-up Cluster of ALL 3 Brand-New Roadside Verge Grass & Weed Tufts! ---
    # Scaled 1.6x ONLY in foreground left-to-right display strip (plus 1.0x cluster beside wall) so blade detail & zero magenta halo are crystal clear!
    for i, (rel, gx, gz, sc, tint) in enumerate([
        ("foliage/grass_vn_toe3_verge_tuft_a.glb", -7.2, 27.5, 1.45, (0.98, 1.02, 0.94)),
        ("foliage/grass_vn_toe3_verge_tuft_a.glb", -5.2, 28.0, 1.25, (1.06, 1.00, 0.86)),
        ("foliage/grass_vn_toe3_verge_tuft_b.glb", -2.5, 28.2, 1.45, (0.94, 1.02, 0.92)),
        ("foliage/grass_vn_toe3_verge_tuft_b.glb", -0.6, 28.5, 1.30, (1.04, 1.02, 0.88)),
        ("foliage/shrub_vn_toe3_verge_weed_c.glb",  2.2, 27.8, 1.45, (0.96, 1.02, 0.94)),
        ("foliage/shrub_vn_toe3_verge_weed_c.glb",  4.5, 28.2, 1.25, (1.05, 1.00, 0.85)),
        # Natural 1.0x verge cluster flanking the factory wall & frangipani tree!
        ("foliage/grass_vn_toe3_verge_tuft_a.glb",  8.5, 22.0, 1.00, (0.96, 1.02, 0.90)),
        ("foliage/grass_vn_toe3_verge_tuft_b.glb", 10.2, 21.8, 1.00, (1.02, 1.00, 0.88)),
        ("foliage/shrub_vn_toe3_verge_weed_c.glb", 12.0, 21.5, 1.00, (0.92, 1.00, 0.90)),
    ]):
        import_glb(rel, (gx, 0.0, gz), rot_y_deg=(i * 53) % 360, scale=sc, tint_rgb=tint)

    cd = bpy.data.cameras.new("QA_Cam")
    cd.lens = 28.0
    cd.clip_end = 500.0
    cam = bpy.data.objects.new("QA_Cam", cd)
    bpy.context.collection.objects.link(cam)
    cam.location = tku.g2b(1.5, 10.5, 52.0)
    target = tku.g2b(0.5, 5.2, 4.0)
    cam.rotation_euler = (target - cam.location).to_track_quat("-Z", "Y").to_euler()
    scene.camera = cam

    out_p = os.path.join(QA_DIR, "v027_rev61_kit_qa.png")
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
    build_all_6_seg02_km01_glbs()
    if "--qa-renders" in args:
        render_qa_contact_sheet()


if __name__ == "__main__":
    main()
