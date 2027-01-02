#!/usr/bin/env python3
"""v0.2.6 TOE3 Sample Modular Architecture & Spherical-Normal Foliage Kit Builder.

Authority: ADR-0008 Rev 6.0 (v0.2.6 Build 32 — TOE3 Modular Kit + Spherical-Normal Foliage).
Builds ALL 5 brand-new TOE3 GLBs into:
  - assets/world_vn/modular/kit_toe3_facade_wall_4m.glb    (<= 320 tris, Y=0.0, CULL_BACK)
  - assets/world_vn/modular/kit_toe3_roof_tin_gable.glb    (<= 220 tris, Y=0.0, CULL_BACK)
  - assets/world_vn/modular/kit_toe3_awning_corrugated.glb (<= 160 tris, Y=0.0, CULL_BACK)
  - assets/world_vn/modular/kit_toe3_balcony_rail.glb      (<= 280 tris, Y=0.0, CULL_BACK)
  - assets/world_vn/foliage/tree_vn_toe3_spherical_canopy.glb (<= 420 tris, Y=0.0, MASK+Spherical Normals)

ZERO new albedo/foliage atlases: strictly reuses existing assets/world_vn/textures/ sheets via
external relative ../textures/ URIs (+0 B extra albedo VRAM!).
ZERO political symbols, ZERO real brands (ADR-0006 + ADR-0008).
NEVER calls bpy.ops.wm.read_factory_settings(); uses toe3_kit_utils.clear_blender_scene().
"""

import math
import os
import sys

import bmesh
import bpy
from mathutils import Vector

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
if SCRIPT_DIR not in sys.path:
    sys.path.insert(0, SCRIPT_DIR)

import toe3_kit_utils as tku

MODULAR_DIR = tku.MODULAR_DIR
FOLIAGE_DIR = tku.FOLIAGE_DIR
QA_DIR = tku.QA_DIR

os.makedirs(MODULAR_DIR, exist_ok=True)
os.makedirs(FOLIAGE_DIR, exist_ok=True)
os.makedirs(QA_DIR, exist_ok=True)


# ===========================================================================
# EXACT UV RECTS (Verified against existing assets/world_vn/textures/ sheets)
# Blender UV space: v=0.0 bottom, v=1.0 top
# ===========================================================================
# 1. vn_facades_res_albedo.jpg (1024x1024)
UV_RES_WALL_LIGHT = (0.016, 0.436, 0.484, 0.486)      # Clean neutral light plaster (ideal for tint_rgb!)
UV_RES_WALL_SIDE = (0.014, 0.080, 0.046, 0.390)       # Vertical neutral plaster strip
UV_RES_CORNICE = (0.016, 0.404, 0.484, 0.424)         # Travertine stone cornice band
UV_RES_PLINTH = (0.530, 0.006, 0.960, 0.040)          # Base ceramic tile plinth
UV_RES_GLASS_WIN = (0.092, 0.174, 0.408, 0.294)       # Dark architectural multi-pane window glass
UV_RES_LOUVER = (0.072, 0.312, 0.428, 0.396)          # Horizontal aluminum louver slats / AC grille
UV_RES_DARK_FRAME = (0.014, 0.560, 0.048, 0.840)      # Charcoal dark steel / aluminum frame & railing
UV_RES_STUCCO_WARM = (0.516, 0.690, 0.618, 0.845)     # Warm neutral Vietnamese stucco plaster
UV_RES_BALC_SLAB = (0.056, 0.076, 0.208, 0.160)       # Clean poured concrete balcony slab / planter
UV_RES_SOIL_DARK = (0.120, 0.185, 0.195, 0.250)       # Dark shadowed planter soil interior

# 2. vn_materials_roof_albedo.jpg (1024x1024)
UV_ROOF_PLASTER = (0.015, 0.515, 0.485, 0.985)        # Weathered concrete / gable plaster
UV_ROOF_CLAY_TILE = (0.515, 0.515, 0.985, 0.985)      # Terracotta Vietnamese clay roof tiles
UV_ROOF_GREEN_CORR = (0.014, 0.014, 0.236, 0.486)     # Emerald corrugated Vietnamese tin
UV_ROOF_ZINC_CORR = (0.264, 0.014, 0.486, 0.486)      # Galvanized zinc corrugated tin (tint-friendly)
UV_ROOF_CONCRETE = (0.515, 0.265, 0.985, 0.485)       # Concrete deck / soffit
UV_ROOF_DARK_STEEL = (0.520, 0.020, 0.980, 0.230)     # Dark navy-slate painted steel / flashing / truss

# 3. vn_foliage_atlas_rgba.png (1024x1024 RGBA) — Tight non-transparent leaf bounds
UV_FOL_LEAF_A_TIGHT = (0.030, 0.550, 0.474, 0.942)    # Upper-left lush tropical leaf cluster
UV_FOL_LEAF_B_TIGHT = (0.559, 0.030, 0.950, 0.475)    # Lower-right lush tropical leaf cluster

# 4. vn_foliage_bark_albedo.jpg (512x512)
UV_BARK_SHADE = (0.015, 0.015, 0.485, 0.985)          # Textured tropical shade tree bark

TEX_URI_MAP = {
    "vn_facades_res_albedo.jpg": "../textures/vn_facades_res_albedo.jpg",
    "vn_facades_res_normal.png": "../textures/vn_facades_res_normal.png",
    "vn_facades_res_orm.png": "../textures/vn_facades_res_orm.png",
    "vn_materials_roof_albedo.jpg": "../textures/vn_materials_roof_albedo.jpg",
    "vn_materials_roof_normal.png": "../textures/vn_materials_roof_normal.png",
    "vn_materials_roof_orm.png": "../textures/vn_materials_roof_orm.png",
    "vn_foliage_atlas_rgba.png": "../textures/vn_foliage_atlas_rgba.png",
    "vn_foliage_bark_albedo.jpg": "../textures/vn_foliage_bark_albedo.jpg",
    "vn_foliage_bark_normal.png": "../textures/vn_foliage_bark_normal.png",
}


# ===========================================================================
# COMPACT BMESH HELPERS (Godot Metric Space -> Blender via tku.g2b)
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


def add_chamfered_pillar_g(bm, x0, x1, y0, y1, z_back, z_front, chamfer, uv_side, mat_idx=0):
    """Add a 6-sided vertical pilaster protruding from z_back to z_front with 45-deg front chamfers."""
    c = min(chamfer, (x1 - x0) * 0.35, (z_front - z_back) * 0.85)
    # CCW perimeter in Godot (x, z) when viewed from +Y? Careful: Godot (+X right, +Z towards viewer)
    # Outward normal for segment p0->p1 extruded y0->y1 is (p1 - p0) x (+Y).
    # For front face +Z: p0=(x0+c, z_front) -> p1=(x1-c, z_front): dx=+1, dz=0 => (1,0,0)x(0,1,0)=(0,0,+1) = +Z!
    pts = [
        (x0, z_back),
        (x0, z_front - c),
        (x0 + c, z_front),
        (x1 - c, z_front),
        (x1, z_front - c),
        (x1, z_back),
    ]
    # Add 5 visible side quads (back flush against wall is omitted to save tris)
    for i in range(len(pts) - 1):
        ax, az = pts[i]
        bx, bz = pts[i + 1]
        add_quad_g(bm, (ax, y0, az), (bx, y0, bz), (bx, y1, bz), (ax, y1, az), uv_side, mat_idx)


def add_strut_g(bm, p0_g, p1_g, thickness, uv_box, mat_idx=0, cap_ends=False):
    """Add a 4-sided rectangular steel strut between two Godot points."""
    a = tku.g2b(*p0_g)
    b = tku.g2b(*p1_g)
    vec = b - a
    if vec.length < 1e-5:
        return
    tan = vec.normalized()
    up_h = Vector((0.0, 0.0, 1.0)) if abs(tan.z) < 0.92 else Vector((1.0, 0.0, 0.0))
    side = tan.cross(up_h).normalized() * (thickness * 0.5)
    up2 = side.normalized().cross(tan).normalized() * (thickness * 0.5)
    r0 = [bm.verts.new(a - side - up2), bm.verts.new(a + side - up2), bm.verts.new(a + side + up2), bm.verts.new(a - side + up2)]
    r1 = [bm.verts.new(b - side - up2), bm.verts.new(b + side - up2), bm.verts.new(b + side + up2), bm.verts.new(b - side + up2)]
    u0, v0, u1, v1 = uv_box
    uv_layer = bm.loops.layers.uv.verify()
    for s in range(4):
        sn = (s + 1) % 4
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


def add_sloped_slab_x_g(bm, z0, z1, x_low, y_low, x_high, y_high, thick, uv_top, uv_trim, mat_idx=0):
    """Watertight 3D sloped slab spanning Z:[z0..z1] rising from (x_low, y_low) to (x_high, y_high)."""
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

    add_quad_g(bm, t_bl, t_br, t_tr, t_tl, uv_top, mat_idx)
    add_quad_g(bm, b_tl, b_tr, b_br, b_bl, uv_trim, mat_idx)
    add_quad_g(bm, b_bl, b_br, t_br, t_bl, uv_trim, mat_idx)
    add_quad_g(bm, b_tr, b_tl, t_tl, t_tr, uv_trim, mat_idx)
    add_quad_g(bm, b_br, b_tr, t_tr, t_br, uv_trim, mat_idx)
    add_quad_g(bm, b_tl, b_bl, t_bl, t_tl, uv_trim, mat_idx)


def add_sloped_slab_z_g(bm, x0, x1, y_front, z_front, y_back, z_back, thick, uv_top, uv_bot, uv_trim, mat_idx=0):
    """Watertight 3D sloped awning slab spanning X:[x0..x1], Z:[z_back..z_front] (z_front > z_back)."""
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


def add_tapered_tube_g(bm, pts_g, radii, segs, uv_box, mat_idx=0, cap_bot=False, cap_top=False):
    """Sweep a smooth organic tapered tube along Godot points with clean UV mapping."""
    pts_b = [tku.g2b(*p) for p in pts_g]
    rings = []
    for i, p in enumerate(pts_b):
        r = radii[i]
        if i == 0:
            tan = (pts_b[1] - pts_b[0]).normalized()
        elif i == len(pts_b) - 1:
            tan = (pts_b[-1] - pts_b[-2]).normalized()
        else:
            tan = ((pts_b[i + 1] - pts_b[i]).normalized() + (pts_b[i] - pts_b[i - 1]).normalized()).normalized()
        up = Vector((0.0, 0.0, 1.0)) if abs(tan.z) < 0.92 else Vector((1.0, 0.0, 0.0))
        side = tan.cross(up).normalized()
        up2 = side.cross(tan).normalized()
        ring = [
            bm.verts.new(
                p + (side * math.cos(2.0 * math.pi * s / segs) + up2 * math.sin(2.0 * math.pi * s / segs)) * r
            )
            for s in range(segs)
        ]
        rings.append(ring)

    u0, v0, u1, v1 = uv_box
    uv_layer = bm.loops.layers.uv.verify()
    n_len = max(1, len(rings) - 1)
    for i in range(n_len):
        r0, r1 = rings[i], rings[i + 1]
        tv0 = v0 + (v1 - v0) * (i / n_len)
        tv1 = v0 + (v1 - v0) * ((i + 1) / n_len)
        for s in range(segs):
            sn = (s + 1) % segs
            tu0 = u0 + (u1 - u0) * (s / segs)
            tu1 = u0 + (u1 - u0) * ((s + 1) / segs)
            f = bm.faces.new((r0[s], r0[sn], r1[sn], r1[s]))
            f.material_index = mat_idx
            for lp, uv in zip(f.loops, ((tu0, tv0), (tu1, tv0), (tu1, tv1), (tu0, tv1))):
                lp[uv_layer].uv = uv

    um, vm = 0.5 * (u0 + u1), 0.5 * (v0 + v1)
    if cap_bot and len(rings) >= 2:
        f = bm.faces.new(list(reversed(rings[0])))
        f.material_index = mat_idx
        for lp in f.loops:
            lp[uv_layer].uv = (um, vm)
    if cap_top and len(rings) >= 2:
        f = bm.faces.new(rings[-1])
        f.material_index = mat_idx
        for lp in f.loops:
            lp[uv_layer].uv = (um, vm)


def bm_to_object(name: str, bm, mats: list, smooth: bool = False, vcol=(1.0, 1.0, 1.0, 1.0)):
    """Finalize BMesh -> linked Blender object with triangulated faces and clean COLOR_0."""
    # Triangulate any n-gons (or all faces cleanly) for predictable polycounts
    ngons = [f for f in bm.faces if len(f.verts) > 4]
    if ngons:
        bmesh.ops.triangulate(bm, faces=ngons)
    bm.loops.layers.uv.verify()

    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    mesh.polygons.foreach_set("use_smooth", [smooth] * len(mesh.polygons))
    mesh.update()
    for m in mats:
        mesh.materials.append(m)

    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    tku.set_vertex_color(obj, rgba=vcol, layer_name="Color")
    return obj


# ===========================================================================
# 1. kit_toe3_facade_wall_4m.glb (4.0m W x 3.6m H x 0.35m D, <= 320 tris)
# ===========================================================================
def build_01_kit_toe3_facade_wall_4m():
    tku.clear_blender_scene()
    m_res = tku.make_external_pbr_mat(
        "mat_facades_res",
        albedo_path="vn_facades_res_albedo.jpg",
        normal_path="vn_facades_res_normal.png",
        orm_path="vn_facades_res_orm.png",
        roughness=0.84,
        metallic=0.0,
        double_sided=False,
    )
    m_glass = tku.make_reflective_glass_mat(
        "mat_toe3_reflective_glass",
        tint=(0.14, 0.22, 0.30, 1.0),
        roughness=0.09,
        metallic=0.18,
    )
    bm = bmesh.new()

    # Exact envelope: X in [-2.00..+2.00], Y in [0.00..3.60], Z in [-0.175..+0.175]
    # True 15.0 cm recessed 3D window opening: X in [-1.12..+1.12], Y in [1.04..2.72], Z: +0.055 -> -0.095
    z_bk, z_wall, z_win = -0.175, 0.055, -0.095

    # 1. Main wall body around the recessed window opening (watertight, crisp 15cm reveals)
    # Left wall pier (X: -2.00..-1.12, Y: 0.22..3.36)
    add_box_g(bm, (-1.56, 1.79, -0.060), (0.88, 3.14, 0.230), UV_RES_WALL_LIGHT, 0,
              uv_back=UV_RES_WALL_LIGHT, uv_side=UV_RES_WALL_SIDE, skip_top=True, skip_bottom=True)
    # Right wall pier (X: +1.12..+2.00, Y: 0.22..3.36)
    add_box_g(bm, (1.56, 1.79, -0.060), (0.88, 3.14, 0.230), UV_RES_WALL_LIGHT, 0,
              uv_back=UV_RES_WALL_LIGHT, uv_side=UV_RES_WALL_SIDE, skip_top=True, skip_bottom=True)
    # Lower spandrel wall under window (X: -1.12..+1.12, Y: 0.22..1.04)
    add_box_g(bm, (0.0, 0.63, -0.060), (2.24, 0.82, 0.230), UV_RES_WALL_LIGHT, 0,
              uv_back=UV_RES_WALL_LIGHT, uv_side=UV_RES_WALL_SIDE, skip_left=True, skip_right=True, skip_bottom=True)
    # Upper lintel wall above window (X: -1.12..+1.12, Y: 2.72..3.36)
    add_box_g(bm, (0.0, 3.04, -0.060), (2.24, 0.64, 0.230), UV_RES_WALL_LIGHT, 0,
              uv_back=UV_RES_WALL_LIGHT, uv_side=UV_RES_WALL_SIDE, skip_left=True, skip_right=True, skip_top=True)
    # Recessed back backing wall behind window (X: -1.12..+1.12, Y: 1.04..2.72, Z: -0.175)
    add_quad_g(bm, (1.12, 1.04, z_bk), (-1.12, 1.04, z_bk), (-1.12, 2.72, z_bk), (1.12, 2.72, z_bk), UV_RES_WALL_LIGHT, 0)

    # 2. Chamfered architectural plaster pilasters on left & right bay edges (protruding to Z=+0.145)
    add_chamfered_pillar_g(bm, -2.00, -1.62, 0.22, 3.36, z_wall, 0.145, 0.065, UV_RES_WALL_LIGHT, 0)
    add_chamfered_pillar_g(bm, 1.62, 2.00, 0.22, 3.36, z_wall, 0.145, 0.065, UV_RES_WALL_LIGHT, 0)

    # 3. Ground-seated base plinth (Y: 0.000..0.220, flush at Y=0.0!)
    add_box_g(bm, (0.0, 0.11, -0.015), (4.00, 0.22, 0.320), UV_RES_PLINTH, 0,
              uv_back=UV_RES_WALL_LIGHT, uv_side=UV_RES_PLINTH, uv_top=UV_RES_CORNICE, uv_bottom=UV_RES_WALL_LIGHT)

    # 4. Two-tier stepped floor cornice molding at top (Y: 3.36..3.60, projecting to Z=+0.175)
    add_box_g(bm, (0.0, 3.42, -0.015), (4.00, 0.12, 0.320), UV_RES_CORNICE, 0,
              uv_back=UV_RES_WALL_LIGHT, uv_side=UV_RES_CORNICE, skip_top=True)
    add_box_g(bm, (0.0, 3.54, 0.000), (4.00, 0.12, 0.350), UV_RES_CORNICE, 0,
              uv_back=UV_RES_WALL_LIGHT, uv_side=UV_RES_CORNICE, uv_top=UV_RES_WALL_LIGHT)

    # 5. True 15cm Recessed 3D Window Assembly: dedicated reflective glass (mat 1) + ventilation louver + proud frame
    add_quad_g(bm, (-1.08, 1.08, z_win), (1.08, 1.08, z_win), (1.08, 2.24, z_win), (-1.08, 2.24, z_win), (0.0, 0.0, 1.0, 1.0), 1)
    add_quad_g(bm, (-1.08, 2.30, z_win + 0.025), (1.08, 2.30, z_win + 0.025), (1.08, 2.68, z_win + 0.025), (-1.08, 2.68, z_win + 0.025), UV_RES_LOUVER, 0)

    # Perimeter dark aluminum window frame + horizontal transom + 2 vertical mullions (proud 5.5cm of glass)
    add_box_g(bm, (0.0, 2.27, z_win + 0.032), (2.22, 0.06, 0.065), UV_RES_DARK_FRAME, 0, skip_back=True, skip_left=True, skip_right=True)
    for mx in (-1.09, -0.36, 0.36, 1.09):
        add_box_g(bm, (mx, 1.66, z_win + 0.028), (0.055, 1.18, 0.056), UV_RES_DARK_FRAME, 0, skip_back=True, skip_top=True, skip_bottom=True)
    # Top & bottom frame rails
    add_box_g(bm, (0.0, 2.70, z_win + 0.032), (2.22, 0.04, 0.065), UV_RES_DARK_FRAME, 0, skip_back=True, skip_top=True, skip_left=True, skip_right=True)
    add_box_g(bm, (0.0, 1.06, z_win + 0.032), (2.22, 0.04, 0.065), UV_RES_DARK_FRAME, 0, skip_back=True, skip_bottom=True, skip_left=True, skip_right=True)

    # 6. Projecting 3D window sill (Y: 0.96..1.05, Z: +0.04..+0.175) & rain drip hood (Y: 2.72..2.81, Z: +0.04..+0.175)
    add_box_g(bm, (0.0, 1.005, 0.1075), (2.44, 0.09, 0.135), UV_RES_CORNICE, 0, skip_back=True)
    add_box_g(bm, (0.0, 2.765, 0.1075), (2.44, 0.09, 0.135), UV_RES_CORNICE, 0, skip_back=True)

    obj = bm_to_object("Kit_TOE3_FacadeWall_4m", bm, [m_res, m_glass], smooth=False, vcol=(1.0, 1.0, 1.0, 1.0))
    tku.apply_bevel_weighted_normals(
        obj,
        width_m=0.022,
        angle_limit_deg=35.0,
        only_materials={"mat_facades_res"},
        min_edge_len_m=0.55,
        max_edge_count=20,
    )
    tku.bake_vertex_ao_and_dirt(
        obj,
        dirt_height_m=0.82,
        dirt_min=0.62,
        ao_samples=16,
        ao_dist_m=1.70,
        ao_strength=0.40,
        preserve_white_materials={"mat_toe3_reflective_glass"},
    )
    return tku.export_toe3_glb(
        [obj],
        os.path.join(MODULAR_DIR, "kit_toe3_facade_wall_4m.glb"),
        tex_uri_map=TEX_URI_MAP,
    )


# ===========================================================================
# 2. kit_toe3_roof_tin_gable.glb (4.4m W x 1.8m H x 6.0m D, <= 220 tris)
# ===========================================================================
def build_02_kit_toe3_roof_tin_gable():
    tku.clear_blender_scene()
    m_roof = tku.make_external_pbr_mat(
        "mat_materials_roof",
        albedo_path="vn_materials_roof_albedo.jpg",
        normal_path="vn_materials_roof_normal.png",
        orm_path="vn_materials_roof_orm.png",
        roughness=0.78,
        metallic=0.0,
        double_sided=False,
    )
    bm = bmesh.new()

    # Exact envelope: X in [-2.20..+2.20] (4.4m W), Y in [0.00..1.80] (1.8m H), Z in [-3.00..+3.00] (6.0m D)
    # 1. Ground-seated plastered gable body (X: -2.00..+2.00, Y: 0.000..1.64, Z: -2.72..+2.72)
    z_g0, z_g1 = -2.72, 2.72
    # Front triangular gable wall (+Z outward)
    add_tri_g(bm, (-2.00, 0.00, z_g1), (2.00, 0.00, z_g1), (0.00, 1.64, z_g1),
              (UV_ROOF_PLASTER[0], UV_ROOF_PLASTER[1]), (UV_ROOF_PLASTER[2], UV_ROOF_PLASTER[1]),
              (0.5 * (UV_ROOF_PLASTER[0] + UV_ROOF_PLASTER[2]), UV_ROOF_PLASTER[3]), 0)
    # Rear triangular gable wall (-Z outward)
    add_tri_g(bm, (2.00, 0.00, z_g0), (-2.00, 0.00, z_g0), (0.00, 1.64, z_g0),
              (UV_ROOF_PLASTER[0], UV_ROOF_PLASTER[1]), (UV_ROOF_PLASTER[2], UV_ROOF_PLASTER[1]),
              (0.5 * (UV_ROOF_PLASTER[0] + UV_ROOF_PLASTER[2]), UV_ROOF_PLASTER[3]), 0)
    # Solid bottom ceiling plate flush at Y=0.000 (outward -Y)
    add_quad_g(bm, (-2.00, 0.00, z_g0), (2.00, 0.00, z_g0), (2.00, 0.00, z_g1), (-2.00, 0.00, z_g1), UV_ROOF_CONCRETE, 0)

    # 2. Left & Right pitched corrugated tin roof slabs with overhang eaves (X: -2.20..0.00, 0.00..+2.20, Z: -3.00..+3.00)
    add_sloped_slab_x_g(bm, -3.00, 3.00, -2.20, 0.14, 0.00, 1.72, 0.09, UV_ROOF_ZINC_CORR, UV_ROOF_DARK_STEEL, 0)
    add_sloped_slab_x_g(bm, -3.00, 3.00, 2.20, 0.14, 0.00, 1.72, 0.09, UV_ROOF_ZINC_CORR, UV_ROOF_DARK_STEEL, 0)

    # 3. Sculpted inverted-V metal ridge cap peaking cleanly at Y = 1.80m
    add_sloped_slab_x_g(bm, -3.00, 3.00, -0.18, 1.66, 0.00, 1.80, 0.05, UV_ROOF_DARK_STEEL, UV_ROOF_DARK_STEEL, 0)
    add_sloped_slab_x_g(bm, -3.00, 3.00, 0.18, 1.66, 0.00, 1.80, 0.05, UV_ROOF_DARK_STEEL, UV_ROOF_DARK_STEEL, 0)

    # 4. Left & Right galvanized eave rain gutters / fascia strips (X = +-2.16..+-2.20, Y = 0.02..0.15)
    for sx in (-2.17, 2.17):
        add_box_g(bm, (sx, 0.085, 0.0), (0.06, 0.13, 6.00), UV_ROOF_DARK_STEEL, 0, uv_side=UV_ROOF_DARK_STEEL)

    # 5. Four exposed steel gable bargeboard purlin tails under the front & rear overhangs
    for gz in (-2.86, 2.86):
        for gx, gy in ((-1.15, 0.80), (1.15, 0.80)):
            add_box_g(bm, (gx, gy, gz), (0.08, 0.10, 0.28), UV_ROOF_DARK_STEEL, 0)

    obj = bm_to_object("Kit_TOE3_RoofTinGable", bm, [m_roof], smooth=False, vcol=(1.0, 1.0, 1.0, 1.0))
    tku.apply_bevel_weighted_normals(
        obj,
        width_m=0.020,
        angle_limit_deg=35.0,
        min_edge_len_m=0.45,
        max_edge_count=16,
    )
    tku.bake_vertex_ao_and_dirt(
        obj,
        dirt_height_m=0.55,
        dirt_min=0.66,
        ao_samples=16,
        ao_dist_m=1.80,
        ao_strength=0.42,
    )
    return tku.export_toe3_glb(
        [obj],
        os.path.join(MODULAR_DIR, "kit_toe3_roof_tin_gable.glb"),
        tex_uri_map=TEX_URI_MAP,
    )


# ===========================================================================
# 3. kit_toe3_awning_corrugated.glb (4.0m W x 1.4m D, Y=0.0..3.1m, <= 160 tris)
# ===========================================================================
def build_03_kit_toe3_awning_corrugated():
    tku.clear_blender_scene()
    m_roof = tku.make_external_pbr_mat(
        "mat_materials_roof",
        albedo_path="vn_materials_roof_albedo.jpg",
        normal_path="vn_materials_roof_normal.png",
        orm_path="vn_materials_roof_orm.png",
        roughness=0.76,
        metallic=0.0,
        double_sided=False,
    )
    bm = bmesh.new()

    # Exact envelope: X in [-2.00..+2.00] (4.0m W), Y in [0.00..3.10], Z in [0.00..+1.40] (1.4m D)
    # 1. Sloped Vietnamese emerald-green corrugated awning canopy (back Y=3.10 -> front eave Y=2.60)
    add_sloped_slab_z_g(bm, -2.00, 2.00, 2.60, 1.40, 3.10, 0.00, 0.055,
                        UV_ROOF_GREEN_CORR, UV_ROOF_ZINC_CORR, UV_ROOF_DARK_STEEL, 0)

    # 2. Front corrugated drip valance skirt (Y: 2.47..2.58, Z: +1.36..+1.40) & rear wall flashing
    add_box_g(bm, (0.0, 2.525, 1.38), (4.00, 0.11, 0.04), UV_ROOF_GREEN_CORR, 0, uv_side=UV_ROOF_DARK_STEEL)
    add_box_g(bm, (0.0, 3.07, 0.025), (4.00, 0.06, 0.05), UV_ROOF_DARK_STEEL, 0, skip_back=True)

    # 3. Ground-seated slim steel side mounting posts (X = +-1.96, Z = 0.03, Y = 0.000..3.04)
    # Leaves the entire 3.84m storefront open while providing clean Y=0.000 ground anchor!
    for sx in (-1.96, 1.96):
        add_box_g(bm, (sx, 1.52, 0.03), (0.06, 3.04, 0.06), UV_ROOF_DARK_STEEL, 0, skip_top=True, skip_bottom=True)
        fp_x = -1.95 if sx < 0.0 else 1.95
        add_box_g(bm, (fp_x, 0.015, 0.05), (0.10, 0.03, 0.10), UV_ROOF_DARK_STEEL, 0)

    # 4. Three cantilevered steel truss brackets (diagonal brace + horizontal tie + front eave purlin)
    for bx in (-1.94, 0.00, 1.94):
        # Diagonal brace from wall bracket (Y=2.04, Z=0.05) up to front eave (Y=2.55, Z=1.30)
        add_strut_g(bm, (bx, 2.04, 0.05), (bx, 2.54, 1.30), 0.045, UV_ROOF_DARK_STEEL, 0, cap_ends=False)
        # Horizontal steel tie bar from wall (Y=2.54, Z=0.05) to front eave (Y=2.54, Z=1.30)
        add_strut_g(bm, (bx, 2.54, 0.05), (bx, 2.54, 1.30), 0.040, UV_ROOF_DARK_STEEL, 0, cap_ends=False)

    # Front horizontal steel support purlin running full width under eave
    add_box_g(bm, (0.0, 2.54, 1.29), (3.94, 0.05, 0.05), UV_ROOF_DARK_STEEL, 0, skip_left=True, skip_right=True)

    obj = bm_to_object("Kit_TOE3_AwningCorrugated", bm, [m_roof], smooth=False, vcol=(1.0, 1.0, 1.0, 1.0))
    tku.apply_bevel_weighted_normals(
        obj,
        width_m=0.016,
        angle_limit_deg=35.0,
        min_edge_len_m=0.80,
        max_edge_count=6,
    )
    tku.bake_vertex_ao_and_dirt(
        obj,
        dirt_height_m=0.85,
        dirt_min=0.62,
        ao_samples=16,
        ao_dist_m=1.80,
        ao_strength=0.40,
    )
    return tku.export_toe3_glb(
        [obj],
        os.path.join(MODULAR_DIR, "kit_toe3_awning_corrugated.glb"),
        tex_uri_map=TEX_URI_MAP,
    )


# ===========================================================================
# 4. kit_toe3_balcony_rail.glb (4.0m W x 1.15m H x 1.2m D, <= 280 tris)
# ===========================================================================
def build_04_kit_toe3_balcony_rail():
    tku.clear_blender_scene()
    m_res = tku.make_external_pbr_mat(
        "mat_facades_res",
        albedo_path="vn_facades_res_albedo.jpg",
        normal_path="vn_facades_res_normal.png",
        orm_path="vn_facades_res_orm.png",
        roughness=0.84,
        metallic=0.0,
        double_sided=False,
    )
    bm = bmesh.new()

    # Exact envelope: X in [-2.00..+2.00] (4.0m W), Y in [0.00..1.15] (1.15m H), Z in [0.00..+1.20] (1.2m D)
    # 1. Cantilevered concrete balcony floor slab (Y: 0.000..0.16, Z: 0.00..+1.20) + subtle front edge molding
    add_box_g(bm, (0.0, 0.08, 0.60), (4.00, 0.16, 1.20), UV_RES_BALC_SLAB, 0,
              uv_top=UV_RES_WALL_LIGHT, uv_bottom=UV_RES_WALL_LIGHT, uv_side=UV_RES_BALC_SLAB)
    # Low drainage curb along outer balcony perimeter (Y: 0.16..0.22, Z: 1.12..1.20)
    add_box_g(bm, (0.0, 0.19, 1.16), (4.00, 0.06, 0.08), UV_RES_CORNICE, 0, skip_bottom=True)

    # 2. Dark steel vertical-bar safety railing (top handrail at Y=1.15, bottom rail at Y=0.25)
    # Top handrail: front + left/right returns
    add_box_g(bm, (0.0, 1.13, 1.155), (3.98, 0.04, 0.05), UV_RES_DARK_FRAME, 0)
    for sx in (-1.965, 1.965):
        add_box_g(bm, (sx, 1.13, 0.58), (0.05, 0.04, 1.10), UV_RES_DARK_FRAME, 0, skip_front=True)
    # Bottom rail bar: front + left/right returns
    add_box_g(bm, (0.0, 0.255, 1.155), (3.92, 0.03, 0.035), UV_RES_DARK_FRAME, 0, skip_left=True, skip_right=True)
    for sx in (-1.965, 1.965):
        add_box_g(bm, (sx, 0.255, 0.58), (0.035, 0.03, 1.10), UV_RES_DARK_FRAME, 0, skip_front=True, skip_back=True)

    # 4 front main posts + 2 rear wall-anchor posts (Y: 0.16..1.11)
    for px, pz in ((-1.965, 1.155), (-0.66, 1.155), (0.66, 1.155), (1.965, 1.155), (-1.965, 0.04), (1.965, 0.04)):
        add_box_g(bm, (px, 0.635, pz), (0.045, 0.95, 0.045), UV_RES_DARK_FRAME, 0, skip_top=True, skip_bottom=True)

    # 8 slim vertical steel balusters (6 evenly spaced across front + 1 mid-span on each side return)
    for bx in (-1.53, -1.10, -0.22, 0.22, 1.10, 1.53):
        add_box_g(bm, (bx, 0.69, 1.155), (0.024, 0.84, 0.024), UV_RES_DARK_FRAME, 0, skip_top=True, skip_bottom=True)
    for sx in (-1.965, 1.965):
        add_box_g(bm, (sx, 0.69, 0.59), (0.024, 0.84, 0.024), UV_RES_DARK_FRAME, 0, skip_top=True, skip_bottom=True)

    # 3. Built-in Vietnamese stucco planter box on left balcony corner (X: -1.86..-0.78, Y: 0.16..0.52, Z: 0.68..1.08)
    add_box_g(bm, (-1.32, 0.34, 0.88), (1.08, 0.36, 0.40), UV_RES_STUCCO_WARM, 0,
              uv_top=UV_RES_SOIL_DARK, uv_side=UV_RES_STUCCO_WARM, skip_bottom=True)
    # Planter top coping rim
    add_box_g(bm, (-1.32, 0.535, 0.88), (1.14, 0.03, 0.44), UV_RES_CORNICE, 0, uv_top=UV_RES_SOIL_DARK)

    # 4. Compact outdoor AC condenser unit mounted on right balcony corner (X: +1.10..+1.84, Y: 0.24..0.78, Z: 0.08..0.42)
    add_box_g(bm, (1.47, 0.51, 0.25), (0.74, 0.54, 0.34), UV_RES_LOUVER, 0,
              uv_back=UV_RES_WALL_LIGHT, uv_side=UV_RES_WALL_LIGHT, uv_top=UV_RES_WALL_LIGHT, uv_bottom=UV_RES_WALL_LIGHT)
    # Two compact steel L-mount feet supporting AC unit off slab
    for ax in (1.22, 1.72):
        add_box_g(bm, (ax, 0.20, 0.25), (0.05, 0.08, 0.30), UV_RES_DARK_FRAME, 0, skip_top=True, skip_bottom=True)

    obj = bm_to_object("Kit_TOE3_BalconyRail", bm, [m_res], smooth=False, vcol=(1.0, 1.0, 1.0, 1.0))
    tku.apply_bevel_weighted_normals(
        obj,
        width_m=0.018,
        angle_limit_deg=35.0,
        min_edge_len_m=0.90,
        max_edge_count=6,
    )
    tku.bake_vertex_ao_and_dirt(
        obj,
        dirt_height_m=0.38,
        dirt_min=0.65,
        ao_samples=16,
        ao_dist_m=1.40,
        ao_strength=0.42,
    )
    return tku.export_toe3_glb(
        [obj],
        os.path.join(MODULAR_DIR, "kit_toe3_balcony_rail.glb"),
        tex_uri_map=TEX_URI_MAP,
    )


# ===========================================================================
# 5. tree_vn_toe3_spherical_canopy.glb (H~7.5m, <= 420 tris, Spherical Normals)
# ===========================================================================
def build_05_tree_vn_toe3_spherical_canopy():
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

    # --- A. Sculpted Tapered Trunk + 3 Main Forked Branches (~105 tris, smooth cylindrical normals) ---
    bm_trunk = bmesh.new()
    trunk_pts = [
        (0.00, 0.00, 0.00),
        (0.00, 0.85, 0.00),
        (0.06, 2.25, -0.02),
        (0.03, 3.50, 0.01),
    ]
    trunk_r = [0.30, 0.21, 0.175, 0.145]
    add_tapered_tube_g(bm_trunk, trunk_pts, trunk_r, segs=6, uv_box=UV_BARK_SHADE, mat_idx=0, cap_bot=False, cap_top=True)

    # 3 spreading forked primary branches radiating at 120 deg intervals into the tropical dome
    branches = [
        [(0.03, 3.15, 0.01), (0.70, 4.18, 0.48), (1.38, 5.20, 0.94)],
        [(0.03, 3.20, 0.01), (-0.74, 4.24, 0.42), (-1.45, 5.28, 0.82)],
        [(0.03, 3.25, 0.01), (0.04, 4.30, -0.80), (0.08, 5.34, -1.52)],
    ]
    for b_pts in branches:
        add_tapered_tube_g(bm_trunk, b_pts, [0.115, 0.080, 0.045], segs=5, uv_box=UV_BARK_SHADE, mat_idx=0, cap_bot=False, cap_top=True)

    trunk_obj = bm_to_object("Tree_VN_TOE3_Trunk", bm_trunk, [m_bark], smooth=True, vcol=(1.0, 1.0, 1.0, 1.0))

    # --- B. Multi-Tiered Lush Crown (48 tight-cropped 8-vert/6-tri octagonal leaf cards = 288 tris) ---
    bm_crown = bmesh.new()
    crown_center_g = Vector((0.0, 5.45, 0.0))

    # Helper to place an octagonal leaf cluster card oriented outward from crown center with organic yaw/tilt variation
    def add_canopy_card(cx, cy, cz, sw, sh, yaw_jitter_deg, pitch_jitter_deg, roll_deg, uv_rect):
        pos = Vector((cx, cy, cz))
        rad = (pos - crown_center_g)
        if rad.length < 1e-4:
            rad = Vector((0.0, 1.0, 0.0))
        else:
            rad.normalize()

        # Perturb normal direction subtly so adjacent cards interlock naturally without appearing flat-billboarded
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

        # Roll card local up around n_dir so leaf sprigs vary organically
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

    # Tier 1: Lower lush spreading skirt (14 cards, Y ~ 4.15..4.95m, R ~ 1.70..2.45m with 3-branch lobe swell)
    for i in range(14):
        ang = (2.0 * math.pi * i / 14.0) + 0.14 * math.sin(i * 2.1)
        lobe = 0.24 * math.cos(3.0 * ang - 0.55)
        rad_xz = 1.92 + lobe + 0.22 * math.sin(i * 1.7 + 0.5)
        cy = 4.48 + 0.26 * math.cos(i * 2.3) + 0.12 * lobe
        sw = 1.82 + 0.22 * ((i % 3) - 1) * 0.5
        sh = 1.62 + 0.18 * (((i + 1) % 3) - 1) * 0.5
        uv = UV_FOL_LEAF_A_TIGHT if (i % 2 == 0) else UV_FOL_LEAF_B_TIGHT
        yaw_j = 22.0 if (i % 2 == 0) else -20.0
        add_canopy_card(
            rad_xz * math.cos(ang), cy, rad_xz * math.sin(ang),
            sw, sh, yaw_j, -8.0 + (i % 3) * 5.0, (i * 47) % 360, uv,
        )

    # Tier 2: Full tropical equatorial mid-crown (16 cards, Y ~ 5.20..6.05m, R ~ 1.80..2.55m with natural 3-lobe contour)
    for i in range(16):
        ang = (2.0 * math.pi * i / 16.0) + 0.20 + 0.11 * math.cos(i * 1.9)
        lobe = 0.28 * math.cos(3.0 * ang - 0.55)
        rad_xz = 2.06 + lobe + 0.24 * math.cos(i * 1.5)
        cy = 5.56 + 0.30 * math.sin(i * 2.1 + 0.4) + 0.16 * lobe
        sw = 1.92 + 0.20 * math.sin(i * 1.3)
        sh = 1.74 + 0.16 * math.cos(i * 1.7)
        uv = UV_FOL_LEAF_B_TIGHT if (i % 2 == 0) else UV_FOL_LEAF_A_TIGHT
        yaw_j = -24.0 if (i % 2 == 0) else 24.0
        add_canopy_card(
            rad_xz * math.cos(ang), cy, rad_xz * math.sin(ang),
            sw, sh, yaw_j, 4.0 + (i % 3) * 4.0, (i * 61 + 19) % 360, uv,
        )

    # Tier 3: Upper organic sunlit dome (12 cards, Y ~ 6.15..6.80m, R ~ 1.10..1.72m — gentle outward tilt, zero edge-on pancake!)
    for i in range(12):
        ang = (2.0 * math.pi * i / 12.0) + 0.35
        lobe = 0.22 * math.cos(3.0 * ang - 0.45)
        rad_xz = 1.34 + lobe + 0.18 * math.sin(i * 2.2)
        cy = 6.46 + 0.22 * math.cos(i * 1.8) + 0.14 * lobe
        sw = 1.72 + 0.18 * math.cos(i * 1.1)
        sh = 1.58 + 0.14 * math.sin(i * 1.4)
        uv = UV_FOL_LEAF_A_TIGHT if (i % 2 == 0) else UV_FOL_LEAF_B_TIGHT
        yaw_j = 18.0 if (i % 2 == 0) else -18.0
        add_canopy_card(
            rad_xz * math.cos(ang), cy, rad_xz * math.sin(ang),
            sw, sh, yaw_j, 12.0, (i * 73 + 11) % 360, uv,
        )

    # Tier 4: Upright crossed sunlit apex puffs (6 volumetric vertical-sloped cards reaching H ~ 7.50m, zero dark horizontal lip!)
    apex_specs = [
        (0.66, 6.82, 0.38, 1.56, 1.44, 16.0, 10.0, 20.0, UV_FOL_LEAF_A_TIGHT),
        (-0.68, 6.86, 0.32, 1.58, 1.46, -18.0, 10.0, 115.0, UV_FOL_LEAF_B_TIGHT),
        (-0.18, 6.84, -0.70, 1.54, 1.42, 15.0, 12.0, 210.0, UV_FOL_LEAF_A_TIGHT),
        (0.48, 6.78, -0.54, 1.52, 1.40, -14.0, 10.0, 305.0, UV_FOL_LEAF_B_TIGHT),
        (0.24, 7.00, 0.24, 1.46, 1.36, 42.0, 4.0, 35.0, UV_FOL_LEAF_A_TIGHT),
        (-0.26, 6.96, -0.22, 1.44, 1.34, -44.0, 6.0, 138.0, UV_FOL_LEAF_B_TIGHT),
    ]
    for spec in apex_specs:
        add_canopy_card(*spec)

    crown_obj = bm_to_object("Tree_VN_TOE3_Crown", bm_crown, [m_fol], smooth=True, vcol=(1.0, 1.0, 1.0, 1.0))

    # Bake TOE3 Spherical/Radial Normals onto crown leaf cards (Blender 5.3 native split custom normals!)
    sph_stats = tku.apply_spherical_normals(
        crown_obj,
        center=None,
        blend=0.88,
        upward_bias=0.22,
    )
    print(f"[TOE3 SPHERICAL NORMALS] {sph_stats}")

    res = tku.export_toe3_glb(
        [trunk_obj, crown_obj],
        os.path.join(FOLIAGE_DIR, "tree_vn_toe3_spherical_canopy.glb"),
        tex_uri_map=TEX_URI_MAP,
        foliage_mats={"mat_foliage_mask": 0.45},
    )
    res["spherical_stats"] = sph_stats
    return res


# ===========================================================================
# RUNNER & CYCLES DAYLIGHT QA CONTACT SHEET (_staging/world_vn_qa/v026_toe3_sample_kit_qa.png)
# ===========================================================================
def build_all_4_modular_toe3_glbs():
    """Rebuild strictly the 4 Rev 6.1 upgraded modular architecture GLBs (leaves tree_vn_toe3_spherical_canopy untouched)."""
    builders = [
        build_01_kit_toe3_facade_wall_4m,
        build_02_kit_toe3_roof_tin_gable,
        build_03_kit_toe3_awning_corrugated,
        build_04_kit_toe3_balcony_rail,
    ]
    print("=== BUILDING ALL 4 v0.2.7 REV 6.1 UPGRADED MODULAR TOE3 GLBs ===")
    results = [fn() for fn in builders]
    tku.clear_blender_scene()
    return results


def build_all_5_toe3_glbs():
    builders = [
        build_01_kit_toe3_facade_wall_4m,
        build_02_kit_toe3_roof_tin_gable,
        build_03_kit_toe3_awning_corrugated,
        build_04_kit_toe3_balcony_rail,
        build_05_tree_vn_toe3_spherical_canopy,
    ]
    print("=== BUILDING ALL 5 v0.2.6 TOE3 SAMPLE MODULAR & SPHERICAL-FOLIAGE GLBs ===")
    results = [fn() for fn in builders]
    tku.clear_blender_scene()

    tot_tris = sum(r["tris"] for r in results)
    tot_kb = sum(r["bytes"] for r in results) / 1024.0
    print(f"=== COMPLETE: {len(results)}/5 TOE3 GLBs | Total Tris={tot_tris:,d} | GLB Disk={tot_kb:.1f} KB ===")
    for r in results:
        ax, ay, az = r["aabb"]["x"], r["aabb"]["y"], r["aabb"]["z"]
        print(
            f"  {os.path.basename(r['path']):38s} | W={ax[1]-ax[0]:4.2f}m H={ay[1]-ay[0]:4.2f}m "
            f"D={az[1]-az[0]:4.2f}m | minY={ay[0]:+.3f} | tris={r['tris']:3d} | {r['bytes']/1024:4.1f} KB | "
            f"COLOR_0={r['has_color_0']}"
        )
    return results


def _apply_tint_to_imported(objs, tint_rgb):
    """Apply subtle MultiMesh-style albedo tint multiplier in Cycles QA material copy."""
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
    """Assemble 2-floor modular shophouse + 3 tinted TOE3 spherical-normal trees & render 1280x720 Cycles QA."""
    os.makedirs(QA_DIR, exist_ok=True)
    tku.clear_blender_scene()

    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = 32
    scene.cycles.use_denoising = True
    scene.cycles.max_bounces = 6
    scene.cycles.transparent_max_bounces = 12
    scene.render.resolution_x = 1280
    scene.render.resolution_y = 720
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    scene.view_settings.view_transform = "AgX"
    scene.view_settings.exposure = 0.05

    world = bpy.data.worlds.new("QA_TOE3_Daylight")
    scene.world = world
    world.use_nodes = True
    nt = world.node_tree
    nt.nodes.clear()
    bg = nt.nodes.new("ShaderNodeBackground")
    bg.inputs["Color"].default_value = (0.46, 0.68, 0.96, 1.0)
    bg.inputs["Strength"].default_value = 0.72
    out = nt.nodes.new("ShaderNodeOutputWorld")
    nt.links.new(bg.outputs["Background"], out.inputs["Surface"])

    # Crisp raking afternoon sunlight to reveal spherical-normal tree crown volume & facade bevels!
    sun_d = bpy.data.lights.new("QA_Sun", type="SUN")
    sun_d.energy = 3.8
    sun_d.angle = math.radians(1.5)
    sun_d.color = (1.0, 0.96, 0.90)
    sun_o = bpy.data.objects.new("QA_Sun", sun_d)
    bpy.context.collection.objects.link(sun_o)
    sun_o.rotation_euler = (math.radians(48.0), math.radians(18.0), math.radians(-42.0))

    # Clean matte concrete courtyard ground plane
    bpy.ops.mesh.primitive_plane_add(size=200.0, location=(0.0, 0.0, -0.005))
    gnd = bpy.context.active_object
    gm = bpy.data.materials.new("QA_Ground")
    gm.use_nodes = True
    bsdf_g = gm.node_tree.nodes["Principled BSDF"]
    bsdf_g.inputs["Base Color"].default_value = (0.34, 0.35, 0.33, 1.0)
    bsdf_g.inputs["Roughness"].default_value = 0.92
    gnd.data.materials.append(gm)

    # Note: glTF import converts Godot (X, Y_up, +Z_front) -> Blender (X, -Y_front, Z_up)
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

    # --- 1. Assembled 2-Floor Vietnamese Modular Shophouse (Left-Center: X=-4.6..+3.4, Z=0.0) ---
    # Side-by-side 2-bay house (Bay L at X=-5.0, Bay R at X=-1.0), front facing +Z toward camera!
    # Plus simple recessed dark rear/side enclosure box inside so assembled house reads solidly!
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=tku.g2b(-3.0, 3.60, -2.85))
    core = bpy.context.active_object
    core.scale = (7.92, 5.42, 7.18)
    cm = bpy.data.materials.new("QA_CorePlaster")
    cm.use_nodes = True
    cm.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.76, 0.73, 0.66, 1.0)
    cm.node_tree.nodes["Principled BSDF"].inputs["Roughness"].default_value = 0.88
    core.data.materials.append(cm)

    # Floor 1 (Y=0.0) + Floor 2 (Y=3.60) facades with subtle warm-cream vs pale-mint MultiMesh tints!
    import_glb("modular/kit_toe3_facade_wall_4m.glb", (-5.0, 0.0, 0.0), tint_rgb=(1.04, 0.99, 0.91))
    import_glb("modular/kit_toe3_facade_wall_4m.glb", (-1.0, 0.0, 0.0), tint_rgb=(0.94, 1.02, 0.97))
    import_glb("modular/kit_toe3_facade_wall_4m.glb", (-5.0, 3.60, 0.0), tint_rgb=(1.04, 0.99, 0.91))
    import_glb("modular/kit_toe3_facade_wall_4m.glb", (-1.0, 3.60, 0.0), tint_rgb=(0.94, 1.02, 0.97))

    # Floor 1 Storefront Corrugated Awnings (snapped right to facade front Z=+0.175)
    import_glb("modular/kit_toe3_awning_corrugated.glb", (-5.0, 0.0, 0.175))
    import_glb("modular/kit_toe3_awning_corrugated.glb", (-1.0, 0.0, 0.175), tint_rgb=(0.86, 0.92, 1.05))

    # Floor 2 Cantilevered Balconies with AC condenser & planter (Y=3.60, Z=+0.175)
    import_glb("modular/kit_toe3_balcony_rail.glb", (-5.0, 3.60, 0.175))
    import_glb("modular/kit_toe3_balcony_rail.glb", (-1.0, 3.60, 0.175))

    # Pitched Corrugated Tin Gable Roofs (Y=7.20, centered at Z=-2.80 so front overhang shields facade!)
    import_glb("modular/kit_toe3_roof_tin_gable.glb", (-5.0, 7.20, -2.80), tint_rgb=(0.88, 0.96, 1.04))
    import_glb("modular/kit_toe3_roof_tin_gable.glb", (-1.0, 7.20, -2.80), tint_rgb=(1.06, 0.90, 0.84))

    # --- 2. Standalone Kit Showcase (Left foreground cleanly inside frame so every module reads clearly) ---
    import_glb("modular/kit_toe3_balcony_rail.glb", (-10.0, 0.0, 3.6), rot_y_deg=26.0)
    import_glb("modular/kit_toe3_roof_tin_gable.glb", (-10.6, 0.0, -2.4), rot_y_deg=26.0)

    # --- 3. Three TOE3 Spherical-Normal Tropical Shade Trees (Right side cleanly spaced w/ subtle tint_rgb variation!) ---
    import_glb("foliage/tree_vn_toe3_spherical_canopy.glb", (4.5, 0.0, 1.4), rot_y_deg=18.0, scale=1.00, tint_rgb=(0.94, 1.02, 0.92))
    import_glb("foliage/tree_vn_toe3_spherical_canopy.glb", (10.2, 0.0, -1.6), rot_y_deg=132.0, scale=1.08, tint_rgb=(1.08, 1.03, 0.82))
    import_glb("foliage/tree_vn_toe3_spherical_canopy.glb", (9.0, 0.0, 5.0), rot_y_deg=248.0, scale=0.88, tint_rgb=(0.80, 0.94, 0.86))

    # Camera framed at crisp 3/4 street angle showing full assembled shophouse depth + standalone pieces + 3 spherical trees
    cd = bpy.data.cameras.new("QA_Cam")
    cd.lens = 30.0
    cd.clip_end = 400.0
    cam = bpy.data.objects.new("QA_Cam", cd)
    bpy.context.collection.objects.link(cam)
    cam.location = tku.g2b(4.6, 6.2, 25.8)
    target = tku.g2b(0.2, 3.8, 0.2)
    cam.rotation_euler = (target - cam.location).to_track_quat("-Z", "Y").to_euler()
    scene.camera = cam

    out_p = os.path.join(QA_DIR, "v026_toe3_sample_kit_qa.png")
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
    build_all_5_toe3_glbs()
    if "--qa-renders" in args:
        render_qa_contact_sheet()


if __name__ == "__main__":
    main()
