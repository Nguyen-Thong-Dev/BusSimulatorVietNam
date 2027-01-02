#!/usr/bin/env python3
"""Stage 20 (v0.2.24 BSVN-044 -- seg_04_tanphu_madagui Km 03: Deo Chuoi Mountain Pass)
Blender 5.3 Asset Kit Builder (9 Reusable Mountain-Pass GLBs).

Authority: ADR-0008 Rev 6.1-6.6 & ADR-0006 (100% original IP, 0 real brands, 0 political/religious symbols).
Runs headless in Blender 5.3 CLI:
  "C:\\Program Files\\Blender Foundation\\Blender 5.3\\blender.exe" --background --python ^
      tools/blender/world_vn/build_seg04_km03_deochuoi_kit.py

Deliverables (9 Stage-20 Mountain-Pass GLBs, external ../textures/ URIs, Rev 6.2/6.4/6.5/6.6 calibrated):
  1.  assets/world_vn/buildings/kit_vn_pass_rock_cut_cliff.glb          (700-1,250 tris, 18.0x7.5x11.5m, y_min=-1.20m)
  2.  assets/world_vn/buildings/kit_vn_pass_gabion_retaining_wall.glb   (550-950 tris,   16.0x3.2x5.2m,  y_min=-1.00m)
  3.  assets/world_vn/props/prop_vn_pass_convex_mirror.glb              (420-680 tris,   H~3.4m,         y_min=-0.35m)
  4a. assets/world_vn/props/prop_vn_pass_chevron_sign.glb               (180-340 tris,   1.50x2.35m,     y_min=-0.35m, RIGHT >>>)
  4b. assets/world_vn/props/prop_vn_pass_chevron_sign_left.glb          (180-340 tris,   1.50x2.35m,     y_min=-0.35m, LEFT  <<<)
  5.  assets/world_vn/props/prop_vn_pass_slope_sign_set.glb             (320-520 tris,   1.92x4.55m,     y_min=-0.85m, discs Y>=1.90m)
  6.  assets/world_vn/foliage/foliage_vn_wild_banana_slope_clump.glb    (420-620 tris,   6.8x5.2x4.8m,   y_min=-0.60m)
  7.  assets/world_vn/heroes/hero_deochuoi_summit_viewpoint.glb         (2,200-3,100 tris, 26.0x13.5x6.4m, y_min=-0.40m, Z>3.8m OPEN)
  8.  assets/world_vn/heroes/hero_deochuoi_escape_ramp_portal.glb       (900-1,500 tris, 13.2x3.0x8.2m,  y_min=-0.75m, clear>=10.2x6.05m)

Plus 1920x1080 Cycles backface-culled QA sheets strictly in gitignored _staging/blender_qa/seg04_km03/:
  _staging/blender_qa/seg04_km03/stage20_pass_kit_qa.png
  _staging/blender_qa/seg04_km03/stage20_pass_backface_detail_qa.png
  _staging/blender_qa/seg04_km03/stage20_pass_round2_fixes_qa.png

NEVER calls bpy.ops.wm.read_factory_settings(); always uses toe3_kit_utils.clear_blender_scene().
"""

import json
import math
import os
import shutil
import struct
import sys
import tempfile

import bmesh
import bpy
import numpy as np
from mathutils import Euler, Vector
from mathutils.bvhtree import BVHTree

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
if SCRIPT_DIR not in sys.path:
    sys.path.insert(0, SCRIPT_DIR)

import toe3_kit_utils as tku

BUILDINGS_DIR = os.path.join(tku.WORLD_VN_DIR, "buildings")
PROPS_DIR = os.path.join(tku.WORLD_VN_DIR, "props")
FOLIAGE_DIR = tku.FOLIAGE_DIR
HEROES_DIR = os.path.join(tku.WORLD_VN_DIR, "heroes")
QA_S20_DIR = os.path.join(tku.REPO_ROOT, "_staging", "blender_qa", "seg04_km03")

QA_KIT_SHEET = os.path.join(QA_S20_DIR, "stage20_pass_kit_qa.png")
QA_DETAIL_SHEET = os.path.join(QA_S20_DIR, "stage20_pass_backface_detail_qa.png")
QA_ROUND2_SHEET = os.path.join(QA_S20_DIR, "stage20_pass_round2_fixes_qa.png")

for _d in (BUILDINGS_DIR, PROPS_DIR, FOLIAGE_DIR, HEROES_DIR, QA_S20_DIR):
    os.makedirs(_d, exist_ok=True)


# ===========================================================================
# VERIFIED UV REGIONS ON STAGE-20 & SHARED WORLD VN TEXTURES
# Blender UV Space: v=0.0 bottom, v=1.0 top
# ===========================================================================
# 1. vn_pass_gabion_wall_albedo.jpg (512x512) + normal (256x256, mean_slope=0.0272)
UV_GABION_BASKETS      = (0.000, 0.015, 1.000, 0.485)  # Bottom half: wire-mesh basalt/granite stone gabions
UV_GABION_CONC_WALL    = (0.000, 0.508, 1.000, 0.985)  # Top half: weathered formwork concrete w/ moss & weep row
UV_GABION_CONC_CLEAN   = (0.040, 0.620, 0.960, 0.970)  # Clean upper concrete formwork (pilasters/coping/footings)

# 2. vn_pass_qcvn_signs_albedo.jpg (1024x1024, Blender V=0 bottom -> V=1 top)
UV_SIGN_PASS_ENTRY     = (0.006, 0.756, 0.494, 0.994)  # Row 0 L: QCVN Green "DEO CHUOI - QL.20 / DI SO THAP - CAM VUOT"
UV_SIGN_SUMMIT_PLAQUE  = (0.506, 0.756, 0.994, 0.994)  # Row 0 R: Summit Stone Plaque "DINH DEO CHUOI / DO CAO 350M"
UV_SIGN_ESCAPE_RAMP    = (0.006, 0.506, 0.494, 0.744)  # Row 1 L: QCVN Blue "DUONG LANH NAN / BAI KIEM TRA PHANH KHAN CAP"
UV_SIGN_VIEWPOINT      = (0.506, 0.506, 0.994, 0.744)  # Row 1 R: Highland Timber "TRAM NGAM CANH DEO CHUOI / CA PHE CAO NGUYEN"
UV_SIGN_CHEVRON_R      = (0.005, 0.255, 0.245, 0.495)  # Row 2 C0: RIGHT Chevron
UV_SIGN_CHEVRON_L      = (0.255, 0.255, 0.495, 0.495)  # Row 2 C1: LEFT Chevron
# Exact red-triangle vertex UV coordinates (zero yellow square background corners!)
UV_TRI_SLOPE_10        = ((0.5146, 0.2744), (0.7354, 0.2744), (0.6250, 0.4854))
UV_TRI_SCURVE          = ((0.7646, 0.2744), (0.9854, 0.2744), (0.8750, 0.4854))
# Exact circle centers & radii in UV space (zero grey square corners!)
UV_CIRC_SPEED_40       = (0.1250, 0.1250, 0.1125)
UV_CIRC_NO_OVERTAKE    = (0.3750, 0.1250, 0.1125)
UV_SIGN_RW_STRIPES     = (0.510, 0.008, 0.740, 0.242)  # Red-white hazard stripes (4 alternating pairs)
UV_SIGN_RED_BAND       = (0.530, 0.224, 0.720, 0.244)  # Pure QCVN weathered red cap band
UV_SIGN_WHITE_BAND     = (0.530, 0.193, 0.720, 0.213)  # Pure QCVN weathered off-white band
UV_SIGN_GALV_STEEL     = (0.760, 0.012, 0.866, 0.238)  # Riveted galvanized steel sign back
UV_SIGN_DARK_TIMBER    = (0.884, 0.012, 0.990, 0.238)  # Highland dark vertical timber

# 3. Shared World VN PBR Atlases (full alpha-padded bounds on 2048x2048 vn_foliage_atlas_rgba.png -> ZERO clipped leaves!)
UV_FOL_LEAF_A_TIGHT    = (0.0180, 0.5080, 0.4900, 0.9880)  # vn_foliage_atlas_rgba.png TL broadleaf (full transparent margin)
UV_FOL_FROND_TR        = (0.5080, 0.5080, 0.9920, 0.9700)  # vn_foliage_atlas_rgba.png TR feathery fern/palm fan (full margin)
UV_FOL_LEAF_B_TIGHT    = (0.5720, 0.0080, 0.9420, 0.4920)  # vn_foliage_atlas_rgba.png BR elongated broadleaf (full margin)
UV_BARK_STEM_SHEATH    = (0.525, 0.020, 0.975, 0.980)      # vn_foliage_bark_albedo.jpg R ringed green sheath

UV_ROOF_PLASTER        = (0.015, 0.515, 0.485, 0.985)      # vn_materials_roof_albedo.jpg TL weathered plaster
UV_ROOF_CLAY_TILE      = (0.515, 0.515, 0.985, 0.985)      # vn_materials_roof_albedo.jpg TR terracotta clay tiles
UV_ROOF_OLIVE_CONC     = (0.515, 0.265, 0.985, 0.485)      # vn_materials_roof_albedo.jpg BR-top concrete
UV_ROOF_DARK_STEEL     = (0.520, 0.020, 0.980, 0.230)      # vn_materials_roof_albedo.jpg BR-bot dark steel

UV_TIMBER_DARK_PLANK   = (0.020, 0.520, 0.480, 0.980)      # vn_langa_raft_pbr_albedo.jpg TL weathered dark timber
UV_TIMBER_DARK_BEAM    = (0.040, 0.560, 0.460, 0.720)      # vn_langa_raft_pbr_albedo.jpg horizontal timber beam

UV_SC_STUCCO_OCHRE     = (0.012, 0.262, 0.238, 0.488)      # vn_rev63_street_chaos_albedo.jpg warm highland stucco
UV_SC_TILE_DADO        = (0.762, 0.262, 0.988, 0.488)      # ceramic tile / stone wainscot
UV_SC_CLAY_POT         = (0.262, 0.018, 0.365, 0.234)      # terracotta planter pot
UV_SC_CONC_GREY        = (0.385, 0.012, 0.488, 0.238)      # weathered concrete grey

TEX_URI_MAP_S20 = {
    "vn_pass_gabion_wall_albedo.jpg":   "../textures/vn_pass_gabion_wall_albedo.jpg",
    "vn_pass_gabion_wall_normal.png":   "../textures/vn_pass_gabion_wall_normal.png",
    "vn_pass_qcvn_signs_albedo.jpg":    "../textures/vn_pass_qcvn_signs_albedo.jpg",
    "vn_dabachong_granite_albedo.jpg":  "../textures/vn_dabachong_granite_albedo.jpg",
    "vn_dabachong_granite_normal.png":  "../textures/vn_dabachong_granite_normal.png",
    "vn_foliage_atlas_rgba.png":        "../textures/vn_foliage_atlas_rgba.png",
    "vn_foliage_bark_albedo.jpg":       "../textures/vn_foliage_bark_albedo.jpg",
    "vn_foliage_bark_normal.png":       "../textures/vn_foliage_bark_normal.png",
    "vn_materials_roof_albedo.jpg":     "../textures/vn_materials_roof_albedo.jpg",
    "vn_materials_roof_normal.png":     "../textures/vn_materials_roof_normal.png",
    "vn_materials_roof_orm.png":        "../textures/vn_materials_roof_orm.png",
    "vn_langa_raft_pbr_albedo.jpg":     "../textures/vn_langa_raft_pbr_albedo.jpg",
    "vn_langa_raft_pbr_normal.png":     "../textures/vn_langa_raft_pbr_normal.png",
    "vn_rev63_street_chaos_albedo.jpg": "../textures/vn_rev63_street_chaos_albedo.jpg",
    "vn_rev63_street_chaos_normal.png": "../textures/vn_rev63_street_chaos_normal.png",
}


# ===========================================================================
# SHARED BMESH, MATERIAL & BINARY GLB POST-CALIBRATION HELPERS
# ===========================================================================

def make_untextured_mat(name: str, rgb_lin, roughness: float = 0.65, metallic: float = 0.0, allow_glossy: bool = False):
    """Create an ADR-0008 Rev 6.2 compliant untextured PBR material (max linear <= 0.68)."""
    existing = bpy.data.materials.get(name)
    if existing is not None:
        return existing
    mat = bpy.data.materials.new(name=name)
    if mat.node_tree is None:
        mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    r, g, b = [min(0.68, max(0.0, float(c))) for c in rgb_lin[:3]]
    bsdf.inputs["Base Color"].default_value = (r, g, b, 1.0)
    rf = float(roughness) if allow_glossy else max(0.45, float(roughness))
    bsdf.inputs["Roughness"].default_value = rf
    bsdf.inputs["Metallic"].default_value = float(metallic)
    mat.use_backface_culling = True
    return mat


def add_quad_g(bm, p_bl, p_br, p_tr, p_tl, uv_box, mat_idx: int = 0):
    verts = [bm.verts.new(tku.g2b(*p)) for p in (p_bl, p_br, p_tr, p_tl)]
    f = bm.faces.new(verts)
    f.material_index = mat_idx
    uv_layer = bm.loops.layers.uv.verify()
    u0, v0, u1, v1 = uv_box
    for lp, uv in zip(f.loops, ((u0, v0), (u1, v0), (u1, v1), (u0, v1))):
        lp[uv_layer].uv = uv
    return f


def add_tri_g(bm, p0, p1, p2, uv_box, mat_idx: int = 0):
    verts = [bm.verts.new(tku.g2b(*p)) for p in (p0, p1, p2)]
    f = bm.faces.new(verts)
    f.material_index = mat_idx
    uv_layer = bm.loops.layers.uv.verify()
    if len(uv_box) == 3 and isinstance(uv_box[0], (tuple, list)):
        uvs = uv_box
    else:
        u0, v0, u1, v1 = uv_box
        uvs = ((u0, v0), (u1, v0), (0.5 * (u0 + u1), v1))
    for lp, uv in zip(f.loops, uvs):
        lp[uv_layer].uv = uv
    return f


def add_box_g(
    bm,
    center_g,
    size_g,
    uv_front,
    mat_idx: int = 0,
    uv_back=None,
    uv_side=None,
    uv_top=None,
    uv_bottom=None,
    mat_back: int = None,
    mat_side: int = None,
    mat_top: int = None,
    mat_bottom: int = None,
    skip_front: bool = False,
    skip_back: bool = False,
    skip_left: bool = False,
    skip_right: bool = False,
    skip_top: bool = False,
    skip_bottom: bool = False,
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
    mb = mat_idx if mat_back is None else mat_back
    ms = mat_idx if mat_side is None else mat_side
    mt = mat_idx if mat_top is None else mat_top
    mbo = mat_idx if mat_bottom is None else mat_bottom
    if not skip_front:
        add_quad_g(bm, (x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1), uv_front, mat_idx)
    if not skip_back:
        add_quad_g(bm, (x1, y0, z0), (x0, y0, z0), (x0, y1, z0), (x1, y1, z0), uv_back, mb)
    if not skip_right:
        add_quad_g(bm, (x1, y0, z1), (x1, y0, z0), (x1, y1, z0), (x1, y1, z1), uv_side, ms)
    if not skip_left:
        add_quad_g(bm, (x0, y0, z0), (x0, y0, z1), (x0, y1, z1), (x0, y1, z0), uv_side, ms)
    if not skip_top:
        add_quad_g(bm, (x0, y1, z1), (x1, y1, z1), (x1, y1, z0), (x0, y1, z0), uv_top, mt)
    if not skip_bottom:
        add_quad_g(bm, (x0, y0, z0), (x1, y0, z0), (x1, y0, z1), (x0, y0, z1), uv_bottom, mbo)


def add_tiled_box_x(
    bm, center_g, size_g, n_bays_x: int, uv_front, mat_idx: int = 0,
    uv_back=None, uv_side=None, uv_top=None, uv_bottom=None, skip_top: bool = False, skip_bottom: bool = True,
):
    cx, cy, cz = center_g
    w, h, d = size_g
    nb = max(1, int(n_bays_x))
    bw = w / float(nb)
    x0 = cx - w * 0.5
    for bi in range(nb):
        add_box_g(
            bm, (x0 + (bi + 0.5) * bw, cy, cz), (bw, h, d),
            uv_front, mat_idx=mat_idx,
            uv_back=uv_back or uv_front, uv_side=uv_side or uv_front,
            uv_top=uv_top or uv_front, uv_bottom=uv_bottom or uv_top or uv_front,
            skip_left=(bi > 0), skip_right=(bi < nb - 1), skip_top=skip_top, skip_bottom=skip_bottom,
        )


def add_cyl_g(
    bm, center_g, r_bot: float, r_top: float, height: float,
    axis_g: str = "Y", segs: int = 8, mat_idx: int = 0, uv_box=UV_SIGN_GALV_STEEL,
    cap_bot: bool = True, cap_top: bool = True, v_segs: int = 1,
):
    cx, cy, cz = center_g
    hh = height * 0.5
    ns = max(1, int(v_segs))
    rings = []
    for vi in range(ns + 1):
        t = vi / float(ns)
        r = r_bot + (r_top - r_bot) * t
        h_off = -hh + height * t
        ring = []
        for k in range(segs):
            a = 2.0 * math.pi * k / float(segs)
            ca, sa = math.cos(a), math.sin(a)
            if axis_g == "Y":
                p = (cx + r * ca, cy + h_off, cz - r * sa)
            elif axis_g == "X":
                p = (cx + h_off, cy + r * ca, cz + r * sa)
            else:
                p = (cx + r * ca, cy + r * sa, cz + h_off)
            ring.append(bm.verts.new(tku.g2b(*p)))
        rings.append(ring)

    u0, v0, u1, v1 = uv_box
    uv_layer = bm.loops.layers.uv.verify()
    for vi in range(ns):
        r0, r1 = rings[vi], rings[vi + 1]
        for k in range(segs):
            kn = (k + 1) % segs
            tu0 = u0 + (u1 - u0) * (k / float(segs))
            tu1 = u0 + (u1 - u0) * ((k + 1) / float(segs))
            f = bm.faces.new((r0[k], r0[kn], r1[kn], r1[k]))
            f.material_index = mat_idx
            for lp, uv in zip(f.loops, ((tu0, v0), (tu1, v0), (tu1, v1), (tu0, v1))):
                lp[uv_layer].uv = uv
    um, vm = 0.5 * (u0 + u1), 0.5 * (v0 + v1)
    if cap_bot and r_bot > 1e-4:
        f = bm.faces.new(list(reversed(rings[0])))
        f.material_index = mat_idx
        for lp in f.loops:
            lp[uv_layer].uv = (um, vm)
    if cap_top and r_top > 1e-4:
        f = bm.faces.new(rings[-1])
        f.material_index = mat_idx
        for lp in f.loops:
            lp[uv_layer].uv = (um, vm)


def add_strut_g(bm, p0_g, p1_g, radius: float, segs: int, uv_box, mat_idx: int = 0, cap_ends: bool = False):
    a = tku.g2b(*p0_g)
    b = tku.g2b(*p1_g)
    d = b - a
    if d.length < 1e-5:
        return
    tan = d.normalized()
    up = Vector((0.0, 0.0, 1.0)) if abs(tan.z) < 0.92 else Vector((1.0, 0.0, 0.0))
    s1 = tan.cross(up).normalized()
    s2 = tan.cross(s1).normalized()  # Right-handed (s1, s2, tan) -> outward normals!
    r0, r1 = [], []
    for k in range(segs):
        ang = 2.0 * math.pi * k / float(segs)
        off = (s1 * math.cos(ang) + s2 * math.sin(ang)) * radius
        r0.append(bm.verts.new(a + off))
        r1.append(bm.verts.new(b + off))
    u0, v0, u1, v1 = uv_box
    uv_layer = bm.loops.layers.uv.verify()
    for k in range(segs):
        kn = (k + 1) % segs
        f = bm.faces.new((r0[k], r0[kn], r1[kn], r1[k]))
        f.material_index = mat_idx
        for lp, uv in zip(f.loops, ((u0, v0), (u1, v0), (u1, v1), (u0, v1))):
            lp[uv_layer].uv = uv
    if cap_ends:
        um, vm = 0.5 * (u0 + u1), 0.5 * (v0 + v1)
        for ring in (list(reversed(r0)), r1):
            fc = bm.faces.new(ring)
            fc.material_index = mat_idx
            for lp in fc.loops:
                lp[uv_layer].uv = (um, vm)


def add_tapered_tube_g(
    bm, pts_g, radii, segs: int, uv_box, mat_idx: int = 0,
    cap_bot: bool = False, cap_top: bool = False,
):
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
        up2 = tan.cross(side).normalized()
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
        tv0 = v0 + (v1 - v0) * (i / float(n_len))
        tv1 = v0 + (v1 - v0) * ((i + 1) / float(n_len))
        for s in range(segs):
            sn = (s + 1) % segs
            tu0 = u0 + (u1 - u0) * (s / segs)
            tu1 = u0 + (u1 - u0) * ((s + 1) / segs)
            f = bm.faces.new((r0[s], r0[sn], r1[sn], r1[s]))
            f.material_index = mat_idx
            for lp, uv in zip(f.loops, ((tu0, tv0), (tu1, tv0), (tu1, tv1), (tu0, tv1))):
                lp[uv_layer].uv = uv
    um, vm = 0.5 * (u0 + u1), 0.5 * (v0 + v1)
    if cap_bot:
        f = bm.faces.new(list(reversed(rings[0])))
        f.material_index = mat_idx
        for lp in f.loops:
            lp[uv_layer].uv = (um, vm)
    if cap_top:
        f = bm.faces.new(rings[-1])
        f.material_index = mat_idx
        for lp in f.loops:
            lp[uv_layer].uv = (um, vm)


def add_hipped_pavilion_roof_g(
    bm, cx: float, cz: float, y_eave: float, y_ridge: float,
    w_eave: float, d_eave: float, ridge_len_x: float, thick: float,
    uv_tile, uv_soffit, uv_trim, mat_tile: int, mat_soffit: int, mat_trim: int, n_bays_x: int = 3,
):
    """Watertight double-shelled hipped terracotta roof with 100% sealed soffit & upturned highland ridge."""
    hw, hd = w_eave * 0.5, d_eave * 0.5
    hr = max(0.05, min(hw - 0.30, ridge_len_x * 0.5))
    t = float(thick)
    x0, x1 = cx - hw, cx + hw
    z0, z1 = cz - hd, cz + hd
    rx0, rx1 = cx - hr, cx + hr
    nb = max(1, int(n_bays_x))
    for bi in range(nb):
        fa, fb = bi / float(nb), (bi + 1) / float(nb)
        bxa = x0 + (x1 - x0) * fa
        bxb = x0 + (x1 - x0) * fb
        rxa = rx0 + (rx1 - rx0) * fa
        rxb = rx0 + (rx1 - rx0) * fb
        # Front slope (+Z) top, sealed underside soffit, eave fascia
        add_quad_g(bm, (bxa, y_eave, z1), (bxb, y_eave, z1), (rxb, y_ridge, cz), (rxa, y_ridge, cz), uv_tile, mat_tile)
        add_quad_g(bm, (rxa, y_ridge - t, cz), (rxb, y_ridge - t, cz), (bxb, y_eave - t, z1), (bxa, y_eave - t, z1), uv_soffit, mat_soffit)
        add_quad_g(bm, (bxa, y_eave - t, z1), (bxb, y_eave - t, z1), (bxb, y_eave, z1), (bxa, y_eave, z1), uv_trim, mat_trim)
        # Rear slope (-Z) top, sealed underside soffit, eave fascia
        add_quad_g(bm, (bxb, y_eave, z0), (bxa, y_eave, z0), (rxa, y_ridge, cz), (rxb, y_ridge, cz), uv_tile, mat_tile)
        add_quad_g(bm, (rxb, y_ridge - t, cz), (rxa, y_ridge - t, cz), (bxa, y_eave - t, z0), (bxb, y_eave - t, z0), uv_soffit, mat_soffit)
        add_quad_g(bm, (bxb, y_eave - t, z0), (bxa, y_eave - t, z0), (bxa, y_eave, z0), (bxb, y_eave, z0), uv_trim, mat_trim)
    # Left (-X) & Right (+X) triangular hip slopes + sealed underside soffits + side fascias
    add_tri_g(bm, (x0, y_eave, z0), (x0, y_eave, z1), (rx0, y_ridge, cz), uv_tile, mat_tile)
    add_tri_g(bm, (x0, y_eave - t, z1), (x0, y_eave - t, z0), (rx0, y_ridge - t, cz), uv_soffit, mat_soffit)
    add_quad_g(bm, (x0, y_eave - t, z0), (x0, y_eave - t, z1), (x0, y_eave, z1), (x0, y_eave, z0), uv_trim, mat_trim)

    add_tri_g(bm, (x1, y_eave, z1), (x1, y_eave, z0), (rx1, y_ridge, cz), uv_tile, mat_tile)
    add_tri_g(bm, (x1, y_eave - t, z0), (x1, y_eave - t, z1), (rx1, y_ridge - t, cz), uv_soffit, mat_soffit)
    add_quad_g(bm, (x1, y_eave - t, z1), (x1, y_eave - t, z0), (x1, y_eave, z0), (x1, y_eave, z1), uv_trim, mat_trim)

    # Ridge cap beam + decorative highland finials
    add_box_g(bm, (cx, y_ridge + 0.04, cz), (2.0 * hr + 0.26, 0.14, 0.22), uv_trim, mat_trim)
    for ex in (rx0 - 0.10, rx1 + 0.10):
        add_box_g(bm, (ex, y_ridge + 0.11, cz), (0.16, 0.14, 0.18), uv_trim, mat_trim)


def build_recessed_window_cutout_s20(
    bm, center_g, width_m: float, height_m: float, depth_m: float, facing: str,
    mat_wall_idx: int, mat_frame_idx: int, mat_glass_idx: int,
    uv_jamb, uv_frame, uv_sill, mullions: int = 1, sill_overhang_m: float = 0.08, add_lintel_hood: bool = True,
):
    """100% outward-wound 3D recessed window cutout verified for Forward Mobile backface culling."""
    basis_map = {
        "+Z": (Vector((1.0, 0.0, 0.0)), Vector((0.0, 0.0, 1.0))),
        "-Z": (Vector((-1.0, 0.0, 0.0)), Vector((0.0, 0.0, -1.0))),
        "+X": (Vector((0.0, 0.0, -1.0)), Vector((1.0, 0.0, 0.0))),
        "-X": (Vector((0.0, 0.0, 1.0)), Vector((-1.0, 0.0, 0.0))),
    }
    u_ax, n_ax = basis_map[facing]
    v_ax = Vector((0.0, 1.0, 0.0))
    orig = Vector((float(center_g[0]), float(center_g[1]), float(center_g[2])))
    hw, hh, d = float(width_m) * 0.5, float(height_m) * 0.5, float(depth_m)

    def _pt(u_val, v_val, n_val):
        p = orig + u_ax * u_val + v_ax * v_val + n_ax * n_val
        return (p.x, p.y, p.z)

    def _lbox(u0, u1, v0, v1, n0, n1, uv_box, midx):
        add_quad_g(bm, _pt(u0, v0, n1), _pt(u1, v0, n1), _pt(u1, v1, n1), _pt(u0, v1, n1), uv_box, midx)
        add_quad_g(bm, _pt(u1, v0, n1), _pt(u1, v0, n0), _pt(u1, v1, n0), _pt(u1, v1, n1), uv_box, midx)
        add_quad_g(bm, _pt(u0, v0, n0), _pt(u0, v0, n1), _pt(u0, v1, n1), _pt(u0, v1, n0), uv_box, midx)
        add_quad_g(bm, _pt(u0, v1, n1), _pt(u1, v1, n1), _pt(u1, v1, n0), _pt(u0, v1, n0), uv_box, midx)
        add_quad_g(bm, _pt(u0, v0, n0), _pt(u1, v0, n0), _pt(u1, v0, n1), _pt(u0, v0, n1), uv_box, midx)

    # 4 recessed jambs strictly facing INTO the opening
    add_quad_g(bm, _pt(-hw, -hh, 0.0), _pt(-hw, -hh, -d), _pt(-hw, hh, -d), _pt(-hw, hh, 0.0), uv_jamb, mat_wall_idx)
    add_quad_g(bm, _pt(hw, -hh, -d), _pt(hw, -hh, 0.0), _pt(hw, hh, 0.0), _pt(hw, hh, -d), uv_jamb, mat_wall_idx)
    add_quad_g(bm, _pt(-hw, -hh, 0.0), _pt(hw, -hh, 0.0), _pt(hw, -hh, -d), _pt(-hw, -hh, -d), uv_jamb, mat_wall_idx)
    add_quad_g(bm, _pt(-hw, hh, -d), _pt(hw, hh, -d), _pt(hw, hh, 0.0), _pt(-hw, hh, 0.0), uv_jamb, mat_wall_idx)

    # Recessed sky-reflective glass pane facing strictly OUTWARD (+n)
    add_quad_g(bm, _pt(-hw, -hh, -d), _pt(hw, -hh, -d), _pt(hw, hh, -d), _pt(-hw, hh, -d), (0.0, 0.0, 1.0, 1.0), mat_glass_idx)

    # Perimeter timber/steel frame & mullions
    ft = 0.048
    fp = 0.045
    _lbox(-hw, -hw + ft, -hh, hh, -d, -d + fp, uv_frame, mat_frame_idx)
    _lbox(hw - ft, hw, -hh, hh, -d, -d + fp, uv_frame, mat_frame_idx)
    _lbox(-hw + ft, hw - ft, hh - ft, hh, -d, -d + fp, uv_frame, mat_frame_idx)
    _lbox(-hw + ft, hw - ft, -hh, -hh + ft, -d, -d + fp, uv_frame, mat_frame_idx)
    for mi in range(int(mullions)):
        frac = (mi + 1) / float(int(mullions) + 1)
        mu = -hw + width_m * frac
        _lbox(mu - 0.022, mu + 0.022, -hh + ft, hh - ft, -d, -d + fp, uv_frame, mat_frame_idx)

    sh = 0.072
    so = float(sill_overhang_m)
    if so > 0.005:
        _lbox(-hw - 0.08, hw + 0.08, -hh - sh, -hh, -0.02, so, uv_sill, mat_frame_idx)
        if add_lintel_hood:
            _lbox(-hw - 0.08, hw + 0.08, hh, hh + sh, -0.02, so, uv_sill, mat_frame_idx)


def add_wall_with_openings_g(
    bm, origin_bl_g, width_m: float, height_m: float, facing: str,
    uv_wall, mat_wall_idx: int, openings: list,
    mat_jamb_idx: int, mat_frame_idx: int, mat_glass_idx: int,
    uv_jamb, uv_frame, uv_sill, max_tile_w: float = 3.8,
):
    basis_map = {
        "+Z": (Vector((1.0, 0.0, 0.0)), Vector((0.0, 0.0, 1.0))),
        "-Z": (Vector((-1.0, 0.0, 0.0)), Vector((0.0, 0.0, -1.0))),
        "+X": (Vector((0.0, 0.0, -1.0)), Vector((1.0, 0.0, 0.0))),
        "-X": (Vector((0.0, 0.0, 1.0)), Vector((-1.0, 0.0, 0.0))),
    }
    u_ax, _n_ax = basis_map[facing]
    v_ax = Vector((0.0, 1.0, 0.0))
    orig = Vector((float(origin_bl_g[0]), float(origin_bl_g[1]), float(origin_bl_g[2])))

    u_set = {0.0, float(width_m)}
    v_set = {0.0, float(height_m)}
    rects = []
    for op in openings:
        uc, vc, ow, oh = float(op["u_c"]), float(op["v_c"]), float(op["w"]), float(op["h"])
        u0 = max(0.02, uc - ow * 0.5)
        u1 = min(float(width_m) - 0.02, uc + ow * 0.5)
        v0 = max(0.02, vc - oh * 0.5)
        v1 = min(float(height_m) - 0.02, vc + oh * 0.5)
        u_set.add(round(u0, 4))
        u_set.add(round(u1, 4))
        v_set.add(round(v0, 4))
        v_set.add(round(v1, 4))
        rects.append((u0, u1, v0, v1))

    u_sorted = sorted(u_set)
    u_cuts = [u_sorted[0]]
    for u_next in u_sorted[1:]:
        span = u_next - u_cuts[-1]
        if span > max_tile_w:
            n_sub = int(math.ceil(span / max_tile_w))
            for k in range(1, n_sub):
                u_cuts.append(u_cuts[-1] + span / float(n_sub))
        u_cuts.append(u_next)
    v_cuts = sorted(v_set)

    tu0, tv0, tu1, tv1 = uv_wall
    tile_w = min(max_tile_w, float(width_m)) if width_m > 0.1 else 1.0
    inv_h = 1.0 / max(0.1, float(height_m))

    for j in range(len(v_cuts) - 1):
        va, vb = v_cuts[j], v_cuts[j + 1]
        if vb - va < 1e-4:
            continue
        vm = 0.5 * (va + vb)
        for i in range(len(u_cuts) - 1):
            ua, ub = u_cuts[i], u_cuts[i + 1]
            if ub - ua < 1e-4:
                continue
            um = 0.5 * (ua + ub)
            if any((r[0] < um < r[1] and r[2] < vm < r[3]) for r in rects):
                continue
            p0 = orig + u_ax * ua + v_ax * va
            p1 = orig + u_ax * ub + v_ax * va
            p2 = orig + u_ax * ub + v_ax * vb
            p3 = orig + u_ax * ua + v_ax * vb
            fa = (ua % tile_w) / tile_w
            fb = min(1.0, fa + (ub - ua) / tile_w)
            su0 = tu0 + (tu1 - tu0) * fa
            su1 = tu0 + (tu1 - tu0) * fb
            sv0 = tv0 + (tv1 - tv0) * (va * inv_h)
            sv1 = tv0 + (tv1 - tv0) * (vb * inv_h)
            add_quad_g(bm, (p0.x, p0.y, p0.z), (p1.x, p1.y, p1.z), (p2.x, p2.y, p2.z), (p3.x, p3.y, p3.z), (su0, sv0, su1, sv1), mat_wall_idx)

    for op in openings:
        c_pt = orig + u_ax * float(op["u_c"]) + v_ax * float(op["v_c"])
        build_recessed_window_cutout_s20(
            bm, center_g=(c_pt.x, c_pt.y, c_pt.z),
            width_m=float(op["w"]), height_m=float(op["h"]), depth_m=float(op.get("depth", 0.15)),
            facing=facing, mat_wall_idx=mat_jamb_idx, mat_frame_idx=mat_frame_idx, mat_glass_idx=mat_glass_idx,
            uv_jamb=uv_jamb, uv_frame=uv_frame, uv_sill=uv_sill,
            mullions=int(op.get("mullions", 1)), sill_overhang_m=float(op.get("sill_overhang", 0.08)),
            add_lintel_hood=bool(op.get("lintel", True)),
        )


def bm_to_object(name: str, bm, mats: list, smooth: bool = False, vcol=(1.0, 1.0, 1.0, 1.0)):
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


def patch_glb_materials(glb_path: str, mat_patches: dict) -> None:
    """Enforce exact ADR-0008 Rev 6.2 & Rev 6.4 binary glTF material parameters post-export."""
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
    exported_names = [m.get("name", "") for m in gltf.get("materials", [])]
    for mat in gltf.get("materials", []):
        mname = mat.get("name", "")
        if mname not in mat_patches:
            raise AssertionError(f"Unpatched material '{mname}' in {os.path.basename(glb_path)}")
        spec = mat_patches[mname]
        pbr = mat.setdefault("pbrMetallicRoughness", {})
        if "baseColorFactor" in spec:
            pbr["baseColorFactor"] = [round(float(c), 4) for c in spec["baseColorFactor"]]
        if "roughnessFactor" in spec:
            if "metallicRoughnessTexture" not in pbr or spec.get("force_roughness_factor", False):
                pbr["roughnessFactor"] = round(float(spec["roughnessFactor"]), 4)
        if "metallicFactor" in spec:
            if "metallicRoughnessTexture" not in pbr or spec.get("force_metallic_factor", False):
                pbr["metallicFactor"] = round(float(spec["metallicFactor"]), 4)
        if "normalScale" in spec and "normalTexture" in mat:
            mat["normalTexture"]["scale"] = round(float(spec["normalScale"]), 4)
        if "emissiveFactor" in spec:
            mat["emissiveFactor"] = [round(float(c), 4) for c in spec["emissiveFactor"]]
        patched += 1
    assert patched == len(exported_names) and patched > 0, (
        f"Expected to patch all {len(exported_names)} mats in {os.path.basename(glb_path)}, patched {patched}"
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
# GRANITE SCULPTING & GEOLOGICAL VERTEX COLOR HELPERS (FROM STAGE 17 PROVEN ENGINE)
# ===========================================================================

def _cube_to_sphere(cx: float, cy: float, cz: float):
    x2, y2, z2 = cx * cx, cy * cy, cz * cz
    sx = cx * math.sqrt(max(0.0, 1.0 - y2 * 0.5 - z2 * 0.5 + (y2 * z2) / 3.0))
    sy = cy * math.sqrt(max(0.0, 1.0 - z2 * 0.5 - x2 * 0.5 + (z2 * x2) / 3.0))
    sz = cz * math.sqrt(max(0.0, 1.0 - x2 * 0.5 - y2 * 0.5 + (x2 * y2) / 3.0))
    ln = math.sqrt(sx * sx + sy * sy + sz * sz)
    if ln < 1e-8:
        return (0.0, 1.0, 0.0)
    return (sx / ln, sy / ln, sz / ln)


def _granite_lobe_field(nx: float, ny: float, nz: float, seed: float = 0.0) -> float:
    s = float(seed) * 1.91
    v1 = (
        0.44 * math.sin(1.70 * nx + 0.92 * ny - 1.18 * nz + s)
        + 0.34 * math.cos(-1.12 * nx + 1.52 * ny + 1.32 * nz + s * 1.37)
        + 0.28 * math.sin(1.08 * nx - 1.28 * ny + 1.62 * nz - s * 0.83)
    )
    r1 = 1.0 - 2.0 * abs(math.sin(2.55 * nx - 1.60 * ny + 2.20 * nz + s * 1.73))
    r2 = 1.0 - 2.0 * abs(math.cos(3.25 * nx + 2.40 * ny - 1.90 * nz - s * 1.49))
    v2 = 0.56 * r1 + 0.44 * r2
    v3 = 0.24 * (1.0 - 2.0 * abs(math.sin(5.20 * nx - 4.00 * ny + 4.50 * nz + s * 2.91)))
    return 0.46 * v1 + 0.38 * v2 + 0.16 * v3


def _granite_cleavage_delta(nx: float, ny: float, nz: float, planes) -> float:
    delta = 0.0
    if not planes:
        return 0.0
    for (px, py, pz, off, strength, mode) in planes:
        pln = math.sqrt(px * px + py * py + pz * pz)
        if pln < 1e-6:
            continue
        d = (nx * px + ny * py + nz * pz) / pln
        if mode == "flatten":
            b = 0.14
            u = d - off
            if u > -b:
                ex = u if u >= b else (b * ((u + b) / (2.0 * b)) ** 2)
                r_flat = ex / max(0.28, off + ex)
                delta -= min(0.95, float(strength) * 2.35) * r_flat
        elif mode == "crease":
            w = 0.13
            dist = abs(d - off)
            if dist < w:
                delta -= float(strength) * ((1.0 - dist / w) ** 1.65)
        elif mode == "step":
            hw = 0.085
            if d > off - hw:
                t_s = min(1.0, max(0.0, (d - (off - hw)) / (2.0 * hw)))
                delta -= float(strength) * 0.62 * (t_s * t_s * (3.0 - 2.0 * t_s))
            dist = abs(d - off)
            if dist < 0.10:
                delta -= float(strength) * 0.48 * ((1.0 - dist / 0.10) ** 1.70)
        elif mode == "bulge":
            if d > off:
                delta += float(strength) * ((d - off) ** 1.15)
    return delta


def add_sculpted_granite_mass(
    bm, center_g, radii_g, subdiv: int = 4, mat_idx: int = 0,
    seed: float = 0.0, noise_amp: float = 0.12, cleavage_planes=None,
    profile_fn=None, uv_tile_m: float = 6.2, uv_offset=(0.0, 0.0),
    clamp_x=None, clamp_y=None, clamp_z=None,
):
    """Watertight Quad-Sphere sculpted granite massif with normal-dominant triplanar UVs (12*subdiv^2 tris)."""
    cx, cy, cz = [float(v) for v in center_g]
    rx, ry, rz = [float(v) for v in radii_g]
    n = max(2, int(subdiv))
    inv_tile = 1.0 / max(0.5, float(uv_tile_m))
    uo, vo = float(uv_offset[0]), float(uv_offset[1])
    uv_layer = bm.loops.layers.uv.verify()

    face_specs = [
        ("PX", lambda a, b: ( 1.0, b, -a)),
        ("NX", lambda a, b: (-1.0, b,  a)),
        ("PZ", lambda a, b: ( a,   b,  1.0)),
        ("NZ", lambda a, b: (-a,   b, -1.0)),
        ("PY", lambda a, b: ( a,  1.0, -b)),
        ("NY", lambda a, b: ( a, -1.0,  b)),
    ]

    vert_cache = {}
    for _fname, c_fn in face_specs:
        grid_v, grid_g = [], []
        for j in range(n + 1):
            b = -1.0 + 2.0 * (j / float(n))
            row_v, row_g = [], []
            for i in range(n + 1):
                a = -1.0 + 2.0 * (i / float(n))
                cx_u, cy_u, cz_u = c_fn(a, b)
                ckey = (round(cx_u * 1000), round(cy_u * 1000), round(cz_u * 1000))
                nx, ny, nz = _cube_to_sphere(cx_u, cy_u, cz_u)
                sx, sy, sz, ox, oz = profile_fn(ny) if profile_fn is not None else (1.0, 1.0, 1.0, 0.0, 0.0)
                disp = 1.0 + noise_amp * _granite_lobe_field(nx, ny, nz, seed=seed)
                disp += _granite_cleavage_delta(nx, ny, nz, cleavage_planes)
                disp = max(0.45, min(1.36, disp))
                gx = cx + nx * rx * sx * disp + ox
                gy = cy + ny * ry * sy * disp
                gz = cz + nz * rz * sz * disp + oz
                if clamp_x is not None:
                    gx = max(clamp_x[0], min(clamp_x[1], gx))
                if clamp_y is not None:
                    gy = max(clamp_y[0], min(clamp_y[1], gy))
                if clamp_z is not None:
                    gz = max(clamp_z[0], min(clamp_z[1], gz))
                v = vert_cache.get(ckey)
                if v is None:
                    v = bm.verts.new(tku.g2b(gx, gy, gz))
                    vert_cache[ckey] = v
                row_v.append(v)
                row_g.append((gx, gy, gz))
            grid_v.append(row_v)
            grid_g.append(row_g)

        for j in range(n):
            for i in range(n):
                v00, v10, v11, v01 = grid_v[j][i], grid_v[j][i + 1], grid_v[j + 1][i + 1], grid_v[j + 1][i]
                p00, p10, p11, p01 = grid_g[j][i], grid_g[j][i + 1], grid_g[j + 1][i + 1], grid_g[j + 1][i]
                try:
                    f = bm.faces.new((v00, v10, v11, v01))
                except ValueError:
                    continue
                f.material_index = mat_idx
                e1x, e1y, e1z = p11[0] - p00[0], p11[1] - p00[1], p11[2] - p00[2]
                e2x, e2y, e2z = p01[0] - p10[0], p01[1] - p10[1], p01[2] - p10[2]
                fnx = abs(e1y * e2z - e1z * e2y)
                fny = abs(e1z * e2x - e1x * e2z)
                fnz = abs(e1x * e2y - e1y * e2x)
                proj_axis = 0 if (fnx >= fny and fnx >= fnz) else (2 if fnz >= fny else 1)
                for lp, (gx, gy, gz) in zip(f.loops, (p00, p10, p11, p01)):
                    if proj_axis == 0:
                        uv = (gz * inv_tile + uo, gy * inv_tile + vo)
                    elif proj_axis == 2:
                        uv = (gx * inv_tile + uo, gy * inv_tile + vo)
                    else:
                        uv = (gx * inv_tile + uo, gz * inv_tile + vo)
                    lp[uv_layer].uv = uv


def apply_smooth_rock_normals(obj, smooth_angle_deg: float = 52.0, only_materials=None, area_pow: float = 1.5) -> None:
    """Area-weighted split normals on sculpted rock meshes (Blender 5.3 native)."""
    mesh = obj.data
    if len(mesh.polygons) == 0:
        return
    mat_filter = set(only_materials) if only_materials is not None else None
    mat_names = [m.name if m is not None else "" for m in mesh.materials]
    for p in mesh.polygons:
        mn = mat_names[p.material_index] if p.material_index < len(mat_names) else ""
        if mat_filter is None or mn in mat_filter:
            p.use_smooth = True
    mesh.update()

    v_polys = [[] for _ in range(len(mesh.vertices))]
    p_norms, p_weights, p_mats = [], [], []
    for p in mesh.polygons:
        pn = p.normal.copy()
        pn = pn.normalized() if pn.length > 1e-6 else Vector((0.0, 0.0, 1.0))
        p_norms.append(pn)
        p_weights.append(max(1e-6, float(p.area)) ** float(area_pow))
        p_mats.append(p.material_index)
        for vi in p.vertices:
            v_polys[vi].append(p.index)

    cos_lim = math.cos(math.radians(float(smooth_angle_deg)))
    loop_normals = [(0.0, 0.0, 1.0)] * len(mesh.loops)
    for p in mesh.polygons:
        pn = p_norms[p.index]
        pm = p_mats[p.index]
        mn = mat_names[pm] if pm < len(mat_names) else ""
        is_target = (mat_filter is None) or (mn in mat_filter)
        for li in p.loop_indices:
            if not is_target:
                loop_normals[li] = (pn.x, pn.y, pn.z)
                continue
            vi = mesh.loops[li].vertex_index
            acc = Vector((0.0, 0.0, 0.0))
            for nb in v_polys[vi]:
                if p_mats[nb] != pm:
                    continue
                nb_n = p_norms[nb]
                if pn.dot(nb_n) >= cos_lim:
                    acc += nb_n * p_weights[nb]
            acc = acc.normalized() if acc.length > 1e-6 else pn
            loop_normals[li] = (acc.x, acc.y, acc.z)
    mesh.normals_split_custom_set(loop_normals)
    mesh.update()


def bake_granite_cliff_vcol(obj, dirt_height_m: float = 2.40, dirt_min: float = 0.50, ao_dist_m: float = 5.0) -> dict:
    """Bake geological crevice AO + stepped bench darkness + laterite foot dirt into COLOR_0."""
    mesh = obj.data
    bm_bvh = bmesh.new()
    bm_bvh.from_mesh(mesh)
    bm_bvh.transform(obj.matrix_world)
    bmesh.ops.triangulate(bm_bvh, faces=bm_bvh.faces)
    bvh = BVHTree.FromBMesh(bm_bvh)
    bm_bvh.free()

    hemi_dirs = tku._fibonacci_hemisphere_dirs(20)
    n_samp = float(len(hemi_dirs))
    inv_dist = 1.0 / max(1e-4, float(ao_dist_m))
    mw = obj.matrix_world
    mw_rot = mw.to_3x3()

    col_attr = mesh.color_attributes.get("Color")
    if col_attr is not None and (col_attr.domain != "CORNER" or col_attr.data_type != "BYTE_COLOR"):
        mesh.color_attributes.remove(col_attr)
        col_attr = None
    if col_attr is None:
        col_attr = mesh.color_attributes.new(name="Color", type="BYTE_COLOR", domain="CORNER")

    c_flat = [1.0] * (len(mesh.loops) * 4)
    min_l, max_l = 1.0, 0.0
    for poly in mesh.polygons:
        pn_w = (mw_rot @ poly.normal)
        pn_w = pn_w.normalized() if pn_w.length > 1e-6 else Vector((0.0, 0.0, 1.0))
        up_h = Vector((0.0, 0.0, 1.0)) if abs(pn_w.z) < 0.92 else Vector((1.0, 0.0, 0.0))
        t1 = up_h.cross(pn_w).normalized()
        t2 = pn_w.cross(t1).normalized()
        p_cen = mw @ poly.center

        # Subtle moss/weathered tint lift on upward-facing road-cut benches vs dark vertical overhangs
        up_f = max(-1.0, min(1.0, pn_w.z))
        moss_t = max(0.0, (up_f - 0.35) / 0.65)
        for li in poly.loop_indices:
            vi = mesh.loops[li].vertex_index
            v_w = mw @ mesh.vertices[vi].co
            in_dir = p_cen - v_w
            in_off = in_dir.normalized() * min(0.025, in_dir.length * 0.25) if in_dir.length > 1e-4 else Vector()
            ray_orig = v_w + pn_w * 0.022 + in_off

            occ_acc = 0.0
            for dx, dy, dz in hemi_dirs:
                rdir = t1 * dx + t2 * dy + pn_w * dz
                hit_loc, _hn, _hi, hit_dist = bvh.ray_cast(ray_orig, rdir, float(ao_dist_m))
                if hit_loc is not None and hit_dist is not None:
                    occ_acc += max(0.0, 1.0 - hit_dist * inv_dist) ** 1.1
            occ = occ_acc / n_samp
            ao_f = max(0.42, 1.0 - 0.56 * occ)

            # Laterite soil & rain-splash darkening near road toe (Y = -1.2..+2.4 m)
            h_above = max(0.0, float(v_w.z) + 0.20)
            t_d = min(1.0, h_above / float(dirt_height_m))
            s_d = t_d * t_d * (3.0 - 2.0 * t_d)
            dirt_l = float(dirt_min) + (1.0 - float(dirt_min)) * s_d

            # Subtle highland basalt/granite red-earth foot tint + olive moss on upper flat ledges
            tr = (0.96 + 0.04 * s_d) * (1.0 - 0.09 * moss_t)
            tg = (0.91 + 0.09 * s_d) * (1.0 + 0.03 * moss_t)
            tb = (0.82 + 0.18 * s_d) * (1.0 - 0.14 * moss_t)

            rc = max(0.30, min(0.98, dirt_l * tr * ao_f))
            gc = max(0.30, min(0.98, dirt_l * tg * ao_f))
            bc = max(0.28, min(0.96, dirt_l * tb * ao_f))

            base = li * 4
            c_flat[base], c_flat[base + 1], c_flat[base + 2], c_flat[base + 3] = rc, gc, bc, 1.0
            lv = 0.2126 * rc + 0.7152 * gc + 0.0722 * bc
            min_l = min(min_l, lv)
            max_l = max(max_l, lv)

    col_attr.data.foreach_set("color", c_flat)
    idx = list(mesh.color_attributes).index(col_attr)
    mesh.color_attributes.active_color_index = idx
    try:
        mesh.color_attributes.render_color_index = idx
    except Exception:
        pass
    mesh.update()
    return {"min_luma": round(min_l, 4), "max_luma": round(max_l, 4), "span": round(max_l - min_l, 4)}


# ===========================================================================
# 1. buildings/kit_vn_pass_rock_cut_cliff.glb
#    (700-1,250 tris, 18.0 m W x 7.5 m D x 11.5 m H, y_min = -1.20 m)
# ===========================================================================
def build_01_pass_rock_cut_cliff() -> dict:
    tku.clear_blender_scene()

    # Material named `mat_granite_pass_cliff` so SectorAssetSanitizer auto-binds vn_granite_triplanar.gdshader!
    m_granite = tku.make_external_pbr_mat(
        "mat_granite_pass_cliff",
        albedo_path="vn_dabachong_granite_albedo.jpg",
        normal_path="vn_dabachong_granite_normal.png",
        roughness=0.88,
        metallic=0.0,
        normal_strength=0.52,
    )

    bm = bmesh.new()

    # Battered mountain-cut vertical profile: wide firmly embedded toe at Y=-1.2..+1.5m,
    # stepping backward along -Z as height climbs toward Y=+10.3m (prevents overhanging bus lane!)
    def _cliff_profile(ny: float):
        # ny in [-1..+1]: bottom (-1) pushes forward slightly (+0.85m Z), top (+1) steps back (-0.95m Z)
        t = 0.5 * (ny + 1.0)  # 0 bottom -> 1 top
        # Geological blasted bench steps at t ~ 0.34 and t ~ 0.68
        step_z = -0.38 * (1.0 / (1.0 + math.exp(-12.0 * (t - 0.34)))) - 0.42 * (1.0 / (1.0 + math.exp(-12.0 * (t - 0.68))))
        sx = 1.06 - 0.14 * t
        sz = 1.05 - 0.22 * t
        oz = 0.55 - 0.85 * t + step_z
        return (sx, 1.0, sz, 0.0, oz)

    # 3 interlocking watertight sculpted planar-exfoliation granite/basalt cliff massifs
    # + 1 jutting road-cut fractured rock buttress ledge (total = 300 + 300 + 192 + 192 = 984 tris!)
    cleave_center = [
        ( 0.08,  0.22,  0.96, 0.34, 0.34, "flatten"),  # Bold blasted road-cut granite cliff face (+Z)
        ( 0.00,  0.76,  0.65, 0.28, 0.26, "step"),     # Upper geological exfoliation bench
        (-0.32, -0.18,  0.92, 0.36, 0.22, "crease"),   # Diagonal rock fissure cleft
        ( 0.42,  0.24,  0.86, 0.40, 0.24, "flatten"),  # Faceted right rock shoulder
        ( 0.00,  0.98,  0.18, 0.52, 0.26, "flatten"),  # Sloped highland mountain shoulder crest
    ]
    add_sculpted_granite_mass(
        bm, center_g=(0.20, 4.65, -0.35), radii_g=(5.40, 6.20, 4.10),
        subdiv=5, mat_idx=0, seed=11.4, noise_amp=0.13, cleavage_planes=cleave_center,
        profile_fn=_cliff_profile, uv_tile_m=5.8, uv_offset=(0.12, 0.05),
        clamp_x=(-9.00, +9.00), clamp_y=(-1.20, +10.30), clamp_z=(-3.75, +3.75),
    )

    cleave_left = [
        (-0.14,  0.24,  0.96, 0.32, 0.32, "flatten"),
        ( 0.22,  0.74,  0.64, 0.26, 0.24, "step"),
        ( 0.35, -0.25,  0.90, 0.32, 0.22, "crease"),
        (-0.78,  0.30,  0.55, 0.42, 0.24, "flatten"),
    ]
    add_sculpted_granite_mass(
        bm, center_g=(-5.45, 3.60, -0.20), radii_g=(4.55, 5.20, 3.90),
        subdiv=5, mat_idx=0, seed=27.8, noise_amp=0.13, cleavage_planes=cleave_left,
        profile_fn=_cliff_profile, uv_tile_m=5.8, uv_offset=(0.45, 0.20),
        clamp_x=(-9.00, +9.00), clamp_y=(-1.20, +9.25), clamp_z=(-3.75, +3.75),
    )

    cleave_right = [
        ( 0.16,  0.26,  0.95, 0.30, 0.32, "flatten"),
        (-0.18,  0.72,  0.66, 0.24, 0.24, "step"),
        ( 0.76,  0.32,  0.56, 0.40, 0.24, "flatten"),
    ]
    add_sculpted_granite_mass(
        bm, center_g=(+5.65, 3.25, -0.30), radii_g=(4.45, 4.95, 3.85),
        subdiv=4, mat_idx=0, seed=43.2, noise_amp=0.12, cleavage_planes=cleave_right,
        profile_fn=_cliff_profile, uv_tile_m=5.8, uv_offset=(0.74, 0.10),
        clamp_x=(-9.00, +9.00), clamp_y=(-1.20, +8.80), clamp_z=(-3.75, +3.75),
    )

    # Low stepped granite talus rock ledge jutting cleanly at the road-cut toe (Y=-1.20..+3.10 m)
    cleave_toe = [
        ( 0.04,  0.35,  0.94, 0.28, 0.30, "flatten"),
        ( 0.00,  0.94,  0.34, 0.35, 0.28, "flatten"),
        (-0.35,  0.15,  0.92, 0.34, 0.20, "crease"),
    ]
    add_sculpted_granite_mass(
        bm, center_g=(-1.85, 0.75, +1.55), radii_g=(4.20, 2.35, 2.35),
        subdiv=4, mat_idx=0, seed=61.5, noise_amp=0.11, cleavage_planes=cleave_toe,
        uv_tile_m=5.2, uv_offset=(0.28, 0.35),
        clamp_x=(-9.00, +9.00), clamp_y=(-1.20, +3.40), clamp_z=(-3.75, +3.75),
    )

    # Normalize exact bounding envelope to 18.0 m W x 7.5 m D x 11.5 m H (y_min = -1.20 m)
    xs = [v.co.x for v in bm.verts]
    ys_b = [v.co.y for v in bm.verts]  # Blender Y = -Godot Z
    zs_b = [v.co.z for v in bm.verts]  # Blender Z = Godot Y
    x_lo, x_hi = min(xs), max(xs)
    y_lo, y_hi = min(ys_b), max(ys_b)
    z_lo, z_hi = min(zs_b), max(zs_b)
    sx_n = 18.0 / max(1.0, x_hi - x_lo)
    sy_n = 7.5 / max(1.0, y_hi - y_lo)
    sz_n = 11.5 / max(1.0, z_hi - z_lo)
    xc = 0.5 * (x_lo + x_hi)
    yc = 0.5 * (y_lo + y_hi)
    for v in bm.verts:
        v.co.x = (v.co.x - xc) * sx_n
        v.co.y = (v.co.y - yc) * sy_n
        v.co.z = -1.20 + (v.co.z - z_lo) * sz_n

    bm.normal_update()
    obj = bm_to_object("Kit_VN_Pass_RockCutCliff", bm, [m_granite], smooth=True)
    apply_smooth_rock_normals(obj, smooth_angle_deg=52.0)
    ao = bake_granite_cliff_vcol(obj, dirt_height_m=2.40, dirt_min=0.50, ao_dist_m=5.20)

    out_path = os.path.join(BUILDINGS_DIR, "kit_vn_pass_rock_cut_cliff.glb")
    res = tku.export_toe3_glb([obj], out_path, tex_uri_map=TEX_URI_MAP_S20)
    patch_glb_materials(
        out_path,
        {
            "mat_granite_pass_cliff": {
                "baseColorFactor": [0.80, 0.79, 0.76, 1.0],
                "roughnessFactor": 0.88,
                "metallicFactor": 0.0,
                "normalScale": 0.52,
            },
        },
    )
    res["bytes"] = os.path.getsize(out_path)
    res["ao"] = ao
    assert 700 <= res["tris"] <= 1250, f"kit_vn_pass_rock_cut_cliff tris={res['tris']} outside [700..1250]"
    assert res["color_0_luma"]["span"] >= 0.12 and res["color_0_luma"]["min"] <= 0.72, f"Rock cliff AO weak: {res['color_0_luma']}"
    print(f"  [ROCK_CLIFF] tris={res['tris']} (700..1250) | AO={ao}")
    return res


# ===========================================================================
# 2. buildings/kit_vn_pass_gabion_retaining_wall.glb
#    (550-950 tris, 16.0 m W x 3.2 m D x 5.2 m H, y_min = -1.00 m)
# ===========================================================================
def build_02_pass_gabion_retaining_wall() -> dict:
    tku.clear_blender_scene()

    m_gabion = tku.make_external_pbr_mat(
        "mat_pass_gabion_stone",
        albedo_path="vn_pass_gabion_wall_albedo.jpg",
        normal_path="vn_pass_gabion_wall_normal.png",
        roughness=0.88,
        metallic=0.05,
        normal_strength=0.55,
    )
    m_conc = tku.make_external_pbr_mat(
        "mat_pass_retaining_concrete",
        albedo_path="vn_pass_gabion_wall_albedo.jpg",
        normal_path="vn_pass_gabion_wall_normal.png",
        roughness=0.86,
        metallic=0.0,
        normal_strength=0.42,
    )
    m_pvc = make_untextured_mat("mat_pass_weep_pvc_pipe", (0.10, 0.11, 0.12), roughness=0.62, metallic=0.05)

    mats = [m_gabion, m_conc, m_pvc]
    M_GAB, M_CONC, M_PVC = 0, 1, 2

    bm = bmesh.new()
    # Exact 16.0 m W (X = -8.0..+8.0), 3.2 m D (Z = -1.60..+1.60), 5.2 m H (Y = -1.00..+4.20)
    x_min, x_max = -8.00, +8.00
    z_back = -1.60
    n_bays = 4
    bay_w = 16.0 / float(n_bays)

    def _add_battered_tier_bay(x0, x1, y0, y1, z_fb, z_ft, uv_face, uv_top, uv_side, mat_i, do_left, do_right):
        # Front battered face (+Z)
        add_quad_g(bm, (x0, y0, z_fb), (x1, y0, z_fb), (x1, y1, z_ft), (x0, y1, z_ft), uv_face, mat_i)
        # Rear embedded face (-Z)
        add_quad_g(bm, (x1, y0, z_back), (x0, y0, z_back), (x0, y1, z_back), (x1, y1, z_back), uv_face, mat_i)
        # Top bench face (+Y)
        add_quad_g(bm, (x0, y1, z_ft), (x1, y1, z_ft), (x1, y1, z_back), (x0, y1, z_back), uv_top, mat_i)
        # Bottom face (-Y) closed watertight
        add_quad_g(bm, (x0, y0, z_back), (x1, y0, z_back), (x1, y0, z_fb), (x0, y0, z_fb), uv_top, mat_i)
        if do_left:
            add_quad_g(bm, (x0, y0, z_back), (x0, y0, z_fb), (x0, y1, z_ft), (x0, y1, z_back), uv_side, mat_i)
        if do_right:
            add_quad_g(bm, (x1, y0, z_fb), (x1, y0, z_back), (x1, y1, z_back), (x1, y1, z_ft), uv_side, mat_i)

    # 1. Bottom Tier: 2-course stacked battered wire-mesh stone gabion baskets (Y = -1.00..+1.40 m, total 2.40 m!)
    for bi in range(n_bays):
        bx0 = x_min + bi * bay_w
        bx1 = bx0 + bay_w
        # Lower gabion course (Y = -1.00..+0.22 m, Z_front +1.60 -> +1.46 m)
        _add_battered_tier_bay(
            bx0, bx1, -1.00, 0.22, 1.60, 1.46,
            (0.0, 0.015, 1.0, 0.250), UV_GABION_BASKETS, (0.02, 0.02, 0.48, 0.25),
            M_GAB, do_left=(bi == 0), do_right=(bi == n_bays - 1),
        )
        # Upper gabion course stepped back 8 cm (Y = +0.22..+1.40 m, Z_front +1.38 -> +1.22 m)
        _add_battered_tier_bay(
            bx0, bx1, 0.22, 1.40, 1.38, 1.22,
            (0.0, 0.245, 1.0, 0.485), UV_GABION_BASKETS, (0.02, 0.25, 0.48, 0.48),
            M_GAB, do_left=(bi == 0), do_right=(bi == n_bays - 1),
        )

    # 2. Intermediate Concrete Transition Curb Bench (Y = +1.40..+1.58 m)
    add_tiled_box_x(
        bm, (0.0, 1.49, -0.18), (16.0, 0.18, 2.84), n_bays_x=4,
        uv_front=UV_GABION_CONC_CLEAN, mat_idx=M_CONC, uv_top=UV_GABION_CONC_CLEAN, skip_bottom=False,
    )

    # 3. Upper Tier: Recessed Reinforced Concrete Formwork Retaining Wall (Y = +1.58..+4.00 m, 4 bays!)
    for bi in range(n_bays):
        bx0 = x_min + bi * bay_w
        bx1 = bx0 + bay_w
        _add_battered_tier_bay(
            bx0, bx1, 1.58, 4.00, 0.88, 0.62,
            UV_GABION_CONC_WALL, UV_GABION_CONC_CLEAN, (0.04, 0.52, 0.48, 0.98),
            M_CONC, do_left=(bi == 0), do_right=(bi == n_bays - 1),
        )

    # 4. 5 Tapered Concrete Counterfort Buttress Pilasters across the 4 bays (Y = 1.56..4.00 m)
    for px in (-7.76, -4.00, 0.00, +4.00, +7.76):
        pw = 0.48
        px0, px1 = px - pw * 0.5, px + pw * 0.5
        # Tapered pilaster projecting from concrete wall onto the gabion bench (Z = 0.58 -> +1.18 m at foot, +0.86 m at top)
        add_quad_g(bm, (px0, 1.56, 1.18), (px1, 1.56, 1.18), (px1, 4.00, 0.86), (px0, 4.00, 0.86), UV_GABION_CONC_CLEAN, M_CONC)
        add_quad_g(bm, (px0, 1.56, 0.60), (px0, 1.56, 1.18), (px0, 4.00, 0.86), (px0, 4.00, 0.60), UV_GABION_CONC_CLEAN, M_CONC)
        add_quad_g(bm, (px1, 1.56, 1.18), (px1, 1.56, 0.60), (px1, 4.00, 0.60), (px1, 4.00, 0.86), UV_GABION_CONC_CLEAN, M_CONC)
        add_quad_g(bm, (px0, 4.00, 0.86), (px1, 4.00, 0.86), (px1, 4.00, 0.60), (px0, 4.00, 0.60), UV_GABION_CONC_CLEAN, M_CONC)

    # 5. Projecting Top Concrete Coping Cap (Y = +4.00..+4.20 m, beveled with weighted normals!)
    add_tiled_box_x(
        bm, (0.0, 4.10, -0.32), (16.0, 0.20, 2.56), n_bays_x=4,
        uv_front=UV_GABION_CONC_CLEAN, mat_idx=M_CONC, uv_top=UV_GABION_CONC_CLEAN, skip_bottom=False,
    )

    # 6. 3D Galvanized Gabion Cage Divider Ribs & Concrete Toe Footings on Counterforts (physical depth!)
    for px in (-7.96, -4.00, 0.00, +4.00, +7.96):
        # Vertical galvanized gabion cage seam rib on lower & upper gabion tiers
        add_box_g(bm, (px, -0.39, 1.53), (0.06, 1.22, 0.06), UV_GABION_CONC_CLEAN, M_CONC)
        add_box_g(bm, (px, 0.81, 1.30), (0.06, 1.18, 0.06), UV_GABION_CONC_CLEAN, M_CONC)
    # Horizontal stepped gabion basket edge lip rails across all 4 bays (catches oblique sunlight!)
    add_tiled_box_x(bm, (0.0, 0.22, 1.44), (16.0, 0.07, 0.14), n_bays_x=4, uv_front=UV_GABION_CONC_CLEAN, mat_idx=M_CONC, skip_bottom=False)
    # Stepped concrete tie-beam & recessed vertical formwork ribs along upper concrete tier
    add_tiled_box_x(bm, (0.0, 2.78, 0.77), (16.0, 0.12, 0.10), n_bays_x=4, uv_front=UV_GABION_CONC_CLEAN, mat_idx=M_CONC, skip_bottom=False)

    # 7. 12 Protruding PVC Weep Drain Pipes with Raised Concrete Collar Rings (8 lower row + 4 upper row!)
    for bi in range(n_bays):
        bcx = x_min + (bi + 0.5) * bay_w
        for dx, py, z_wall in ((-1.05, 1.90, 0.84), (+1.05, 1.90, 0.84), (0.0, 3.05, 0.71)):
            add_cyl_g(
                bm, (bcx + dx, py, z_wall + 0.02), 0.078, 0.074, 0.08,
                axis_g="Z", segs=6, mat_idx=M_CONC, uv_box=UV_GABION_CONC_CLEAN, cap_bot=False, cap_top=True,
            )
            add_strut_g(
                bm,
                (bcx + dx, py + 0.03, z_wall - 0.08),
                (bcx + dx, py - 0.02, z_wall + 0.22),
                radius=0.044, segs=6, uv_box=(0.0, 0.0, 1.0, 1.0), mat_idx=M_PVC, cap_ends=True,
            )

    bm.normal_update()
    obj = bm_to_object("Kit_VN_Pass_GabionRetainingWall", bm, mats, smooth=False)
    bev = tku.apply_bevel_weighted_normals(
        obj, width_m=0.024, angle_limit_deg=36.0,
        only_materials={"mat_pass_retaining_concrete"},
        min_edge_len_m=0.28, max_edge_count=64,
    )
    ao = tku.bake_vertex_ao_and_dirt(obj, dirt_height_m=1.15, dirt_min=0.56, ao_samples=16, ao_dist_m=2.20, ao_strength=0.44)

    out_path = os.path.join(BUILDINGS_DIR, "kit_vn_pass_gabion_retaining_wall.glb")
    res = tku.export_toe3_glb([obj], out_path, tex_uri_map=TEX_URI_MAP_S20)
    patch_glb_materials(
        out_path,
        {
            "mat_pass_gabion_stone": {
                "baseColorFactor": [0.80, 0.79, 0.76, 1.0],
                "roughnessFactor": 0.88,
                "metallicFactor": 0.05,
                "normalScale": 0.55,
            },
            "mat_pass_retaining_concrete": {
                "baseColorFactor": [0.82, 0.81, 0.78, 1.0],
                "roughnessFactor": 0.86,
                "metallicFactor": 0.0,
                "normalScale": 0.42,
            },
            "mat_pass_weep_pvc_pipe": {
                "baseColorFactor": [0.10, 0.11, 0.12, 1.0],
                "roughnessFactor": 0.62,
                "metallicFactor": 0.05,
            },
        },
    )
    res["bytes"] = os.path.getsize(out_path)
    res["bevel"] = bev
    res["ao"] = ao
    assert 550 <= res["tris"] <= 950, f"kit_vn_pass_gabion_retaining_wall tris={res['tris']} outside [550..950]"
    assert res["color_0_luma"]["span"] >= 0.10 and res["color_0_luma"]["min"] <= 0.75, f"Gabion AO weak: {res['color_0_luma']}"
    print(f"  [GABION_WALL] tris={res['tris']} (550..950) | bev={bev} | AO={ao}")
    return res


# ===========================================================================
# 3. props/prop_vn_pass_convex_mirror.glb
#    (420-680 tris, H ~ 3.4 m, y_min = -0.35 m, facing +Z)
# ===========================================================================
def build_03_pass_convex_mirror() -> dict:
    tku.clear_blender_scene()

    m_post = tku.make_external_pbr_mat(
        "mat_pass_mirror_post",
        albedo_path="vn_pass_qcvn_signs_albedo.jpg",
        roughness=0.50,
        metallic=0.22,
    )
    # Bright safety-orange weather visor hood (Rev 6.2 compliant: max linear <= 0.68, roughness >= 0.45!)
    m_hood = make_untextured_mat(
        "mat_pass_mirror_orange_hood",
        (0.65, 0.195, 0.012),
        roughness=0.46,
        metallic=0.06,
    )
    # Dedicated sky-reflective convex mirror face (name contains "glass" -> passes Rev 6.1 glass check!)
    m_mirror = make_untextured_mat(
        "mat_pass_convex_mirror_glass",
        (0.64, 0.67, 0.68),
        roughness=0.04,
        metallic=0.94,
        allow_glossy=True,
    )

    mats = [m_post, m_hood, m_mirror]
    M_POST, M_HOOD, M_GLASS = 0, 1, 2

    bm = bmesh.new()

    # 1. Grounded concrete footing collar (Y = -0.35..+0.14 m) + red-white striped steel pole (Y = -0.35..+2.96 m)
    add_cyl_g(bm, (0.0, -0.105, 0.0), 0.16, 0.12, 0.49, axis_g="Y", segs=8, mat_idx=M_POST, uv_box=UV_SIGN_GALV_STEEL, cap_bot=False, cap_top=True)
    # 2 vertical segments of UV_SIGN_RW_STRIPES give 8 crisp alternating red-white bands up the post!
    add_cyl_g(bm, (0.0, 1.305, 0.0), 0.052, 0.048, 3.31, axis_g="Y", segs=10, mat_idx=M_POST, uv_box=UV_SIGN_RW_STRIPES, cap_bot=False, cap_top=True, v_segs=2)
    # Galvanized pole top cap & twin horizontal clamp brackets holding mirror forward at Z = +0.16 m
    add_cyl_g(bm, (0.0, 2.97, 0.0), 0.058, 0.054, 0.05, axis_g="Y", segs=10, mat_idx=M_POST, uv_box=UV_SIGN_GALV_STEEL)
    add_box_g(bm, (0.0, 2.58, 0.02), (0.14, 0.22, 0.14), UV_SIGN_GALV_STEEL, M_POST)
    add_strut_g(bm, (0.0, 2.66, 0.05), (0.0, 2.60, 0.16), 0.026, 6, UV_SIGN_GALV_STEEL, M_POST, cap_ends=True)
    add_strut_g(bm, (0.0, 2.50, 0.05), (0.0, 2.56, 0.16), 0.026, 6, UV_SIGN_GALV_STEEL, M_POST, cap_ends=True)

    # 2. Convex Mirror Center at (0.0, 2.60, +0.20 m): D_mirror = 0.86 m (r=0.43), D_hood = 0.94 m (r=0.47)
    #    Peak of orange hood reaches Y = 2.60 + 0.47 + 0.02 = 3.09 m -> total H = 3.44 m (y_min=-0.35..+3.09m)!
    mc_y = 2.60
    mc_z = 0.20
    n_seg = 16
    r_mir = 0.43
    r_rim_in = 0.425
    r_rim_out = 0.472
    dome_bulge = 0.125

    uv_layer = bm.loops.layers.uv.verify()

    # Smooth 4-ring spherical-cap convex mirror face facing strictly +Z (112 tris!)
    r_fracs = (0.28, 0.56, 0.80, 1.00)
    mir_center_v = bm.verts.new(tku.g2b(0.0, mc_y, mc_z + dome_bulge))
    mir_rings = []
    for rf in r_fracs:
        rad = r_mir * rf
        # Spherical cap bulge: z = bulge * (1 - rf^2)
        z_off = dome_bulge * (1.0 - rf * rf)
        ring = []
        for k in range(n_seg):
            a = 2.0 * math.pi * k / float(n_seg)
            vx = rad * math.cos(a)
            vy = mc_y + rad * math.sin(a)
            vz = mc_z + z_off
            ring.append(bm.verts.new(tku.g2b(vx, vy, vz)))
        mir_rings.append(ring)

    # Center fan -> CCW when viewed from +Z: (center, ring0[k], ring0[k+1])
    for k in range(n_seg):
        kn = (k + 1) % n_seg
        f = bm.faces.new((mir_center_v, mir_rings[0][k], mir_rings[0][kn]))
        f.material_index = M_GLASS
        for lp in f.loops:
            lp[uv_layer].uv = (0.5, 0.5)
    for ri in range(len(mir_rings) - 1):
        ra, rb = mir_rings[ri], mir_rings[ri + 1]
        for k in range(n_seg):
            kn = (k + 1) % n_seg
            f = bm.faces.new((ra[k], rb[k], rb[kn], ra[kn]))
            f.material_index = M_GLASS
            for lp in f.loops:
                lp[uv_layer].uv = (0.5, 0.5)

    # 3. Watertight Bright Orange Rear Housing Dish + Perimeter Rim Bezel (all outward normals!)
    # Rear dish center at mc_z - 0.12 m, rim back at mc_z - 0.055 m, rim front at mc_z + 0.025 m
    back_center_v = bm.verts.new(tku.g2b(0.0, mc_y, mc_z - 0.12))
    ring_back_mid = []
    ring_back_out = []
    ring_front_out = []
    ring_front_in = []
    for k in range(n_seg):
        a = 2.0 * math.pi * k / float(n_seg)
        ca, sa = math.cos(a), math.sin(a)
        ring_back_mid.append(bm.verts.new(tku.g2b(0.28 * ca, mc_y + 0.28 * sa, mc_z - 0.105)))
        ring_back_out.append(bm.verts.new(tku.g2b(r_rim_out * ca, mc_y + r_rim_out * sa, mc_z - 0.055)))
        ring_front_out.append(bm.verts.new(tku.g2b(r_rim_out * ca, mc_y + r_rim_out * sa, mc_z + 0.025)))
        ring_front_in.append(bm.verts.new(tku.g2b(r_rim_in * ca, mc_y + r_rim_in * sa, mc_z + 0.022)))

    for k in range(n_seg):
        kn = (k + 1) % n_seg
        # Rear center fan facing -Z
        f1 = bm.faces.new((back_center_v, ring_back_mid[kn], ring_back_mid[k]))
        # Rear bowl outer slope facing -Z
        f2 = bm.faces.new((ring_back_mid[k], ring_back_mid[kn], ring_back_out[kn], ring_back_out[k]))
        # Outer cylindrical rim facing radially outward
        f3 = bm.faces.new((ring_back_out[k], ring_back_out[kn], ring_front_out[kn], ring_front_out[k]))
        # Front bezel lip facing +Z
        f4 = bm.faces.new((ring_front_out[k], ring_front_out[kn], ring_front_in[kn], ring_front_in[k]))
        # Inner bevel return back to mirror edge (seals seam completely!)
        f5 = bm.faces.new((ring_front_in[k], ring_front_in[kn], mir_rings[-1][kn], mir_rings[-1][k]))
        for fc in (f1, f2, f3, f4, f5):
            fc.material_index = M_HOOD
            for lp in fc.loops:
                lp[uv_layer].uv = (0.5, 0.5)

    # 4. Authentic Arched Upper Safety-Orange Weather Visor Hood (spanning upper 180 deg, +0.23m overhang!)
    #    Built as a 100% WATERTIGHT thick shell (outer + inner + front edge + back edge + left/right end caps)
    #    so looking upward under backface culling shows solid orange underside!
    n_arc = 10
    r_v_in = r_rim_out - 0.012
    r_v_out = r_rim_out + 0.022
    z_v_back = mc_z - 0.020
    v_bi, v_bo, v_fi, v_fo = [], [], [], []
    for i in range(n_arc + 1):
        # Angle from 0 deg (+X right) over top 90 deg (+Y) to 180 deg (-X left)
        frac = i / float(n_arc)
        ang = math.pi * frac
        ca, sa = math.cos(ang), math.sin(ang)
        # Taper visor depth smoothly from 0.06m at side ears to 0.24m at top crown!
        ext = 0.06 + 0.18 * (math.sin(ang) ** 0.75)
        z_f = mc_z + 0.025 + ext
        v_bi.append(bm.verts.new(tku.g2b(r_v_in * ca, mc_y + r_v_in * sa, z_v_back)))
        v_bo.append(bm.verts.new(tku.g2b(r_v_out * ca, mc_y + r_v_out * sa, z_v_back)))
        v_fi.append(bm.verts.new(tku.g2b(r_v_in * ca, mc_y + r_v_in * sa, z_f)))
        v_fo.append(bm.verts.new(tku.g2b(r_v_out * ca, mc_y + r_v_out * sa, z_f)))

    for i in range(n_arc):
        # Outer upper shell (radial outward)
        fa = bm.faces.new((v_bo[i], v_bo[i + 1], v_fo[i + 1], v_fo[i]))
        # Inner underside shell (radial inward — visible looking UP into the visor!)
        fb = bm.faces.new((v_fi[i], v_fi[i + 1], v_bi[i + 1], v_bi[i]))
        # Front visor lip (+Z)
        fc = bm.faces.new((v_fo[i], v_fo[i + 1], v_fi[i + 1], v_fi[i]))
        # Back visor seal (-Z)
        fd = bm.faces.new((v_bi[i], v_bi[i + 1], v_bo[i + 1], v_bo[i]))
        for ff in (fa, fb, fc, fd):
            ff.material_index = M_HOOD
            for lp in ff.loops:
                lp[uv_layer].uv = (0.5, 0.5)
    # Seal both side visor end caps (i=0 and i=n_arc)
    for fc in (
        bm.faces.new((v_bi[0], v_bo[0], v_fo[0], v_fi[0])),
        bm.faces.new((v_bo[-1], v_bi[-1], v_fi[-1], v_fo[-1])),
    ):
        fc.material_index = M_HOOD
        for lp in fc.loops:
            lp[uv_layer].uv = (0.5, 0.5)

    bm.normal_update()
    obj = bm_to_object("Prop_VN_Pass_ConvexMirror", bm, mats, smooth=True)

    # Apply crisp analytical smooth normals on the convex mirror dome + split smooth normals on hood/post
    mesh = obj.data
    mat_names = [m.name for m in mesh.materials]
    p_norms = [p.normal.normalized() if p.normal.length > 1e-6 else Vector((0, 0, 1)) for p in mesh.polygons]
    v_polys = [[] for _ in range(len(mesh.vertices))]
    for p in mesh.polygons:
        for vi in p.vertices:
            v_polys[vi].append(p.index)
    cos_lim = math.cos(math.radians(48.0))
    # Analytical center of spherical dome in Blender space: mirror apex is at Z_g = mc_z + dome_bulge, rim at mc_z -> R_sph
    r_sph = (r_mir * r_mir + dome_bulge * dome_bulge) / (2.0 * dome_bulge)
    dome_cen_b = tku.g2b(0.0, mc_y, mc_z + dome_bulge - r_sph)
    loop_normals = [(0.0, 0.0, 1.0)] * len(mesh.loops)
    for p in mesh.polygons:
        mn = mat_names[p.material_index]
        pn = p_norms[p.index]
        for li in p.loop_indices:
            vi = mesh.loops[li].vertex_index
            if mn == "mat_pass_convex_mirror_glass":
                d_v = (mesh.vertices[vi].co - dome_cen_b).normalized()
                loop_normals[li] = (d_v.x, d_v.y, d_v.z)
            else:
                acc = Vector((0.0, 0.0, 0.0))
                for nb in v_polys[vi]:
                    if mesh.polygons[nb].material_index == p.material_index and pn.dot(p_norms[nb]) >= cos_lim:
                        acc += p_norms[nb]
                acc = acc.normalized() if acc.length > 1e-6 else pn
                loop_normals[li] = (acc.x, acc.y, acc.z)
    mesh.normals_split_custom_set(loop_normals)
    mesh.update()

    ao = tku.bake_vertex_ao_and_dirt(
        obj, dirt_height_m=0.85, dirt_min=0.58, ao_samples=16, ao_dist_m=1.20, ao_strength=0.38,
        preserve_white_materials={"mat_pass_convex_mirror_glass"},
    )

    out_path = os.path.join(PROPS_DIR, "prop_vn_pass_convex_mirror.glb")
    res = tku.export_toe3_glb([obj], out_path, tex_uri_map=TEX_URI_MAP_S20)
    patch_glb_materials(
        out_path,
        {
            "mat_pass_mirror_post": {
                "baseColorFactor": [0.74, 0.74, 0.73, 1.0],
                "roughnessFactor": 0.50,
                "metallicFactor": 0.22,
            },
            "mat_pass_mirror_orange_hood": {
                "baseColorFactor": [0.65, 0.195, 0.012, 1.0],
                "roughnessFactor": 0.46,
                "metallicFactor": 0.06,
            },
            "mat_pass_convex_mirror_glass": {
                "baseColorFactor": [0.64, 0.67, 0.68, 1.0],
                "roughnessFactor": 0.04,
                "metallicFactor": 0.94,
            },
        },
    )
    res["bytes"] = os.path.getsize(out_path)
    res["ao"] = ao
    assert 420 <= res["tris"] <= 680, f"prop_vn_pass_convex_mirror tris={res['tris']} outside [420..680]"
    assert res["color_0_luma"]["span"] >= 0.08 and res["color_0_luma"]["min"] <= 0.80, f"Mirror AO weak: {res['color_0_luma']}"
    print(f"  [CONVEX_MIRR] tris={res['tris']} (420..680) | AO={ao}")
    return res


# ===========================================================================
# 4a & 4b. props/prop_vn_pass_chevron_sign.glb (RIGHT >>>) & prop_vn_pass_chevron_sign_left.glb (LEFT <<<)
#          (180-340 tris, 1.50 m W x 2.35 m H, y_min = -0.35 m, facing +Z, +0.00 MB VRAM)
# ===========================================================================
def _build_pass_chevron_sign_variant(filename: str, obj_name: str, uv_front, tag: str) -> dict:
    tku.clear_blender_scene()

    m_sign = tku.make_external_pbr_mat(
        "mat_pass_chevron_sign_face",
        albedo_path="vn_pass_qcvn_signs_albedo.jpg",
        roughness=0.46,
        metallic=0.06,
    )
    m_steel = tku.make_external_pbr_mat(
        "mat_pass_chevron_galv_steel",
        albedo_path="vn_pass_qcvn_signs_albedo.jpg",
        roughness=0.52,
        metallic=0.34,
    )
    mats = [m_sign, m_steel]
    M_SIGN, M_STL = 0, 1

    bm = bmesh.new()

    # Twin red-white striped steel posts (X = +-0.48 m, Y = -0.35..+1.96 m) + concrete collars
    for px in (-0.48, +0.48):
        add_cyl_g(bm, (px, -0.13, 0.0), 0.13, 0.10, 0.44, axis_g="Y", segs=6, mat_idx=M_STL, uv_box=UV_SIGN_GALV_STEEL, cap_bot=False, cap_top=True)
        add_cyl_g(bm, (px, 0.805, 0.0), 0.042, 0.040, 2.31, axis_g="Y", segs=8, mat_idx=M_SIGN, uv_box=UV_SIGN_RW_STRIPES, cap_bot=False, cap_top=True)
        # Galvanized top rain cap
        add_cyl_g(bm, (px, 1.97, 0.0), 0.046, 0.044, 0.04, axis_g="Y", segs=8, mat_idx=M_STL, uv_box=UV_SIGN_GALV_STEEL)

    # Rear horizontal mounting rails tying posts cleanly to sign board
    for ry in (1.22, 1.72):
        add_box_g(bm, (0.0, ry, 0.045), (1.16, 0.045, 0.045), UV_SIGN_GALV_STEEL, M_STL)

    # Bold Beveled Steel-Framed QCVN Chevron Board (1.50 m W x 0.94 m H total, Y = 1.06..2.00 m -> H_total = 2.35 m!)
    # Main sign plate (1.42 x 0.88 x 0.048 m): directional chevron on +Z, galvanized steel back on -Z!
    add_box_g(
        bm, (0.0, 1.53, 0.095), (1.42, 0.88, 0.048),
        uv_front=uv_front, mat_idx=M_SIGN,
        uv_back=UV_SIGN_GALV_STEEL, mat_back=M_STL,
        uv_side=UV_SIGN_GALV_STEEL, mat_side=M_STL,
        uv_top=UV_SIGN_GALV_STEEL, mat_top=M_STL,
        uv_bottom=UV_SIGN_GALV_STEEL, mat_bottom=M_STL,
    )
    # Crisp 3D perimeter galvanized steel angle frame (outer W = 1.50 m, H = 0.96 m -> Y_max = 2.00 m exact!)
    fw = 0.040
    add_box_g(bm, (0.0, 1.98, 0.100), (1.50, fw, 0.068), UV_SIGN_GALV_STEEL, M_STL)
    add_box_g(bm, (0.0, 1.08, 0.100), (1.50, fw, 0.068), UV_SIGN_GALV_STEEL, M_STL)
    add_box_g(bm, (-0.73, 1.53, 0.100), (fw, 0.86, 0.068), UV_SIGN_GALV_STEEL, M_STL)
    add_box_g(bm, (+0.73, 1.53, 0.100), (fw, 0.86, 0.068), UV_SIGN_GALV_STEEL, M_STL)

    bm.normal_update()
    obj = bm_to_object(obj_name, bm, mats, smooth=False)
    bev = tku.apply_bevel_weighted_normals(
        obj, width_m=0.012, angle_limit_deg=38.0,
        only_materials={"mat_pass_chevron_galv_steel"},
        min_edge_len_m=0.20, max_edge_count=20,
    )
    ao = tku.bake_vertex_ao_and_dirt(obj, dirt_height_m=0.80, dirt_min=0.58, ao_samples=16, ao_dist_m=1.20, ao_strength=0.38)

    out_path = os.path.join(PROPS_DIR, filename)
    res = tku.export_toe3_glb([obj], out_path, tex_uri_map=TEX_URI_MAP_S20)
    patch_glb_materials(
        out_path,
        {
            "mat_pass_chevron_sign_face": {
                "baseColorFactor": [0.74, 0.74, 0.73, 1.0],
                "roughnessFactor": 0.46,
                "metallicFactor": 0.06,
                "emissiveFactor": [0.0, 0.0, 0.0],
            },
            "mat_pass_chevron_galv_steel": {
                "baseColorFactor": [0.78, 0.80, 0.82, 1.0],
                "roughnessFactor": 0.52,
                "metallicFactor": 0.34,
            },
        },
    )
    res["bytes"] = os.path.getsize(out_path)
    res["bevel"] = bev
    res["ao"] = ao
    assert 180 <= res["tris"] <= 340, f"{filename} tris={res['tris']} outside [180..340]"
    assert res["color_0_luma"]["span"] >= 0.08 and res["color_0_luma"]["min"] <= 0.80, f"{filename} AO weak: {res['color_0_luma']}"
    print(f"  [{tag:11s}] tris={res['tris']} (180..340) | bev={bev} | AO={ao}")
    return res


def build_04_pass_chevron_sign() -> dict:
    return _build_pass_chevron_sign_variant(
        "prop_vn_pass_chevron_sign.glb", "Prop_VN_Pass_ChevronSign", UV_SIGN_CHEVRON_R, "CHEVRON_R",
    )


def build_04b_pass_chevron_sign_left() -> dict:
    return _build_pass_chevron_sign_variant(
        "prop_vn_pass_chevron_sign_left.glb", "Prop_VN_Pass_ChevronSignLeft", UV_SIGN_CHEVRON_L, "CHEVRON_L",
    )


# ===========================================================================
# 5. props/prop_vn_pass_slope_sign_set.glb
#    (320-520 tris, 2.60 m W x 3.20 m H, y_min = -0.35 m, facing +Z)
# ===========================================================================
def _add_triangle_sign_plate_g(bm, cx: float, y_bot: float, z_front: float, base_w: float, height_m: float, thick: float, uv_tri, mat_face: int, mat_back: int):
    """Watertight 3D equilateral QCVN warning triangle plate (front +Z sign face, -Z galv back, 3 closed rim edges)."""
    hw = base_w * 0.5
    zf = z_front
    zb = z_front - thick
    p0f, p1f, p2f = (cx - hw, y_bot, zf), (cx + hw, y_bot, zf), (cx, y_bot + height_m, zf)
    p0b, p1b, p2b = (cx - hw, y_bot, zb), (cx + hw, y_bot, zb), (cx, y_bot + height_m, zb)
    # Front (+Z) exact triangle UV
    add_tri_g(bm, p0f, p1f, p2f, uv_tri, mat_face)
    # Back (-Z) galvanized steel
    add_tri_g(bm, p1b, p0b, p2b, UV_SIGN_GALV_STEEL, mat_back)
    # 3 closed outward perimeter rim edges
    add_quad_g(bm, p0b, p1b, p1f, p0f, UV_SIGN_GALV_STEEL, mat_back)
    add_quad_g(bm, p1b, p2b, p2f, p1f, UV_SIGN_GALV_STEEL, mat_back)
    add_quad_g(bm, p2b, p0b, p0f, p2f, UV_SIGN_GALV_STEEL, mat_back)


def _add_circle_sign_plate_g(bm, cx: float, cy: float, z_front: float, radius: float, thick: float, uv_circ, mat_face: int, mat_back: int, segs: int = 12):
    """Watertight 12-sided 3D circular QCVN sign disc (exact circular UV crop, galv back & rim)."""
    zf = z_front
    zb = z_front - thick
    uc, vc, ur = uv_circ
    uv_layer = bm.loops.layers.uv.verify()

    vf_cen = bm.verts.new(tku.g2b(cx, cy, zf))
    vb_cen = bm.verts.new(tku.g2b(cx, cy, zb))
    rf, rb, ring_uv = [], [], []
    for k in range(segs):
        a = 2.0 * math.pi * k / float(segs)
        ca, sa = math.cos(a), math.sin(a)
        rf.append(bm.verts.new(tku.g2b(cx + radius * ca, cy + radius * sa, zf)))
        rb.append(bm.verts.new(tku.g2b(cx + radius * ca, cy + radius * sa, zb)))
        ring_uv.append((uc + ur * ca, vc + ur * sa))

    gu0, gv0, gu1, gv1 = UV_SIGN_GALV_STEEL
    gum, gvm = 0.5 * (gu0 + gu1), 0.5 * (gv0 + gv1)
    for k in range(segs):
        kn = (k + 1) % segs
        # Front (+Z) disc fan
        ff = bm.faces.new((vf_cen, rf[k], rf[kn]))
        ff.material_index = mat_face
        for lp, uv in zip(ff.loops, ((uc, vc), ring_uv[k], ring_uv[kn])):
            lp[uv_layer].uv = uv
        # Back (-Z) galvanized disc fan
        fb = bm.faces.new((vb_cen, rb[kn], rb[k]))
        fb.material_index = mat_back
        for lp in fb.loops:
            lp[uv_layer].uv = (gum, gvm)
        # Outer cylindrical rim
        fr = bm.faces.new((rb[k], rb[kn], rf[kn], rf[k]))
        fr.material_index = mat_back
        for lp, uv in zip(fr.loops, ((gu0, gv0), (gu1, gv0), (gu1, gv1), (gu0, gv1))):
            lp[uv_layer].uv = uv


def _add_coc_tieu_bollard_g(bm, cx: float, cz: float, y_bot: float, y_top: float, mat_sign: int, mat_conc: int):
    """Authentic Vietnamese chamfered square concrete coc tieu bollard with deep -0.85 m grey concrete plinth."""
    w = 0.18
    y_red0 = y_top - 0.25
    y_cap0 = y_top - 0.06
    # Deep solid weathered grey concrete underground plinth (y_bot=-0.85..0.00 m -> NEVER floats on mountain slopes!)
    add_box_g(bm, (cx, 0.5 * (y_bot + 0.0), cz), (w + 0.04, -y_bot, w + 0.04), UV_GABION_CONC_CLEAN, mat_conc, skip_bottom=True)
    # Above-ground white concrete shaft (0.00..y_red0)
    add_box_g(bm, (cx, 0.5 * (0.0 + y_red0), cz), (w, y_red0, w), UV_SIGN_WHITE_BAND, mat_sign, skip_top=True, skip_bottom=True)
    # Red reflective upper band (y_red0..y_cap0)
    add_box_g(bm, (cx, 0.5 * (y_red0 + y_cap0), cz), (w + 0.004, y_cap0 - y_red0, w + 0.004), UV_SIGN_RED_BAND, mat_sign, skip_top=True, skip_bottom=True)
    # Pyramidal chamfered red top cap (y_cap0..y_top=0.95 m)
    hw = (w + 0.004) * 0.5
    p_fl, p_fr = (cx - hw, y_cap0, cz + hw), (cx + hw, y_cap0, cz + hw)
    p_br, p_bl = (cx + hw, y_cap0, cz - hw), (cx - hw, y_cap0, cz - hw)
    p_pk = (cx, y_top, cz)
    for pa, pb in ((p_fl, p_fr), (p_fr, p_br), (p_br, p_bl), (p_bl, p_fl)):
        add_tri_g(bm, pa, pb, p_pk, UV_SIGN_RED_BAND, mat_sign)


def build_05_pass_slope_sign_set() -> dict:
    """Round-2 Grounded Slope Sign Set (QA-V0224-P1-03b):
    - Mounted strictly at road surface y = 0.00 m (0.00 m lift)!
    - Raised central post & 3 QCVN sign plates (+0.74 m vs Round 1 -> lowest disc bottom at Y=1.94 m >= 1.55 m,
      cleanly clearing the 1.03 m Taluy Duong concrete toe wall, top Y=3.69 m ~ 3.75 m!).
    - Central concrete footing + BOTH flanking coc tieu bollards (tightened to X = +-0.85 m) extend down
      with solid weathered grey concrete underground plinths to y_min = -0.85 m (ZERO floating!).
    """
    tku.clear_blender_scene()

    m_sign = tku.make_external_pbr_mat(
        "mat_pass_slope_signs",
        albedo_path="vn_pass_qcvn_signs_albedo.jpg",
        roughness=0.46,
        metallic=0.06,
    )
    m_steel = tku.make_external_pbr_mat(
        "mat_pass_slope_galv_steel",
        albedo_path="vn_pass_qcvn_signs_albedo.jpg",
        roughness=0.52,
        metallic=0.34,
    )
    m_conc = tku.make_external_pbr_mat(
        "mat_pass_slope_concrete",
        albedo_path="vn_pass_gabion_wall_albedo.jpg",
        normal_path="vn_pass_gabion_wall_normal.png",
        roughness=0.86,
        metallic=0.0,
        normal_strength=0.38,
    )
    mats = [m_sign, m_steel, m_conc]
    M_SIGN, M_STL, M_CONC = 0, 1, 2

    bm = bmesh.new()
    y_root = -0.85
    y_disc_c = 2.30  # radius 0.36 -> lowest disc bottom at Y = 1.94 m >= 1.55 m (clears 1.03 m toe wall easily!)
    y_tri_bot = 2.86  # height 0.84 -> top apex at Y = 3.70 m (~3.75 m total top!)

    # 1. Central Galvanized Steel Signpost with Deep Weathered Concrete Footing (Y = -0.85..+3.70 m)
    add_cyl_g(bm, (0.0, 0.5 * (y_root + 0.14), 0.0), 0.18, 0.13, 0.99, axis_g="Y", segs=8, mat_idx=M_CONC, uv_box=UV_GABION_CONC_CLEAN, cap_bot=False, cap_top=True)
    # Lower red-white hazard sleeve on post (Y = 0.14..1.58 m)
    add_cyl_g(bm, (0.0, 0.86, 0.0), 0.052, 0.050, 1.44, axis_g="Y", segs=8, mat_idx=M_SIGN, uv_box=UV_SIGN_RW_STRIPES, cap_bot=False, cap_top=False, v_segs=2)
    # Upper galvanized shaft (Y = 1.58..3.58 m) + top cap + mounting collars
    add_cyl_g(bm, (0.0, 2.58, 0.0), 0.048, 0.046, 2.00, axis_g="Y", segs=8, mat_idx=M_STL, uv_box=UV_SIGN_GALV_STEEL, cap_bot=False, cap_top=True)
    add_cyl_g(bm, (0.0, 3.60, 0.0), 0.056, 0.052, 0.04, axis_g="Y", segs=8, mat_idx=M_STL, uv_box=UV_SIGN_GALV_STEEL)
    # Horizontal galvanized crossbar at Y = 2.30 m + diagonal knee wind braces + rear U-clamp brackets
    add_box_g(bm, (0.0, y_disc_c, 0.045), (1.06, 0.055, 0.055), UV_SIGN_GALV_STEEL, M_STL)
    add_box_g(bm, (0.0, y_tri_bot + 0.24, 0.045), (0.42, 0.055, 0.055), UV_SIGN_GALV_STEEL, M_STL)
    add_box_g(bm, (0.0, y_tri_bot + 0.54, 0.045), (0.24, 0.045, 0.045), UV_SIGN_GALV_STEEL, M_STL)
    add_strut_g(bm, (0.0, y_disc_c - 0.38, 0.03), (-0.42, y_disc_c - 0.01, 0.045), 0.018, 6, UV_SIGN_GALV_STEEL, M_STL, cap_ends=True)
    add_strut_g(bm, (0.0, y_disc_c - 0.38, 0.03), (+0.42, y_disc_c - 0.01, 0.045), 0.018, 6, UV_SIGN_GALV_STEEL, M_STL, cap_ends=True)
    for cy_c in (y_disc_c, y_tri_bot + 0.24):
        add_cyl_g(bm, (0.0, cy_c, 0.0), 0.064, 0.064, 0.08, axis_g="Y", segs=8, mat_idx=M_STL, uv_box=UV_SIGN_GALV_STEEL)

    # 2. Top Center: Crisp QCVN "10%" Steep Slope Triangle (0.90 m base x 0.84 m H, Y = 2.86..3.70 m)
    _add_triangle_sign_plate_g(bm, 0.0, y_tri_bot, 0.095, base_w=0.90, height_m=0.84, thick=0.036, uv_tri=UV_TRI_SLOPE_10, mat_face=M_SIGN, mat_back=M_STL)
    # 3. Middle Left: QCVN "40" Speed Limit Circle (0.72 m dia, bottom edge Y = 1.94 m >= 1.55 m!)
    _add_circle_sign_plate_g(bm, -0.39, y_disc_c, 0.095, radius=0.36, thick=0.036, uv_circ=UV_CIRC_SPEED_40, mat_face=M_SIGN, mat_back=M_STL, segs=14)
    # 4. Middle Right: QCVN "No Overtaking" Circle (0.72 m dia, bottom edge Y = 1.94 m >= 1.55 m!)
    _add_circle_sign_plate_g(bm, +0.39, y_disc_c, 0.095, radius=0.36, thick=0.036, uv_circ=UV_CIRC_NO_OVERTAKE, mat_face=M_SIGN, mat_back=M_STL, segs=14)

    # 5. Flanking Concrete Vietnamese `Coc Tieu` Roadside Bollards tightened to X = +-0.85 m, Y = -0.85..+0.95 m!
    _add_coc_tieu_bollard_g(bm, -0.85, +0.06, y_root, 0.95, M_SIGN, M_CONC)
    _add_coc_tieu_bollard_g(bm, +0.85, +0.06, y_root, 0.95, M_SIGN, M_CONC)

    bm.normal_update()
    obj = bm_to_object("Prop_VN_Pass_SlopeSignSet", bm, mats, smooth=False)
    tku.apply_bevel_weighted_normals(
        obj, width_m=0.010, angle_limit_deg=38.0,
        only_materials={"mat_pass_slope_galv_steel"},
        min_edge_len_m=0.18, max_edge_count=16,
    )
    ao = tku.bake_vertex_ao_and_dirt(obj, dirt_height_m=0.85, dirt_min=0.58, ao_samples=16, ao_dist_m=1.20, ao_strength=0.38)

    out_path = os.path.join(PROPS_DIR, "prop_vn_pass_slope_sign_set.glb")
    res = tku.export_toe3_glb([obj], out_path, tex_uri_map=TEX_URI_MAP_S20)
    patch_glb_materials(
        out_path,
        {
            "mat_pass_slope_signs": {
                "baseColorFactor": [0.74, 0.74, 0.73, 1.0],
                "roughnessFactor": 0.46,
                "metallicFactor": 0.06,
            },
            "mat_pass_slope_galv_steel": {
                "baseColorFactor": [0.78, 0.80, 0.82, 1.0],
                "roughnessFactor": 0.52,
                "metallicFactor": 0.34,
            },
            "mat_pass_slope_concrete": {
                "baseColorFactor": [0.80, 0.79, 0.76, 1.0],
                "roughnessFactor": 0.86,
                "metallicFactor": 0.0,
                "normalScale": 0.38,
            },
        },
    )
    res["bytes"] = os.path.getsize(out_path)
    res["ao"] = ao
    assert 320 <= res["tris"] <= 520, f"prop_vn_pass_slope_sign_set tris={res['tris']} outside [320..520]"
    assert res["color_0_luma"]["span"] >= 0.08 and res["color_0_luma"]["min"] <= 0.80, f"Slope sign AO weak: {res['color_0_luma']}"
    print(f"  [SLOPE_SET]   tris={res['tris']} (320..520) | y_min={res['aabb']['y'][0]:.2f}m | discs_bot={y_disc_c-0.36:.2f}m | AO={ao}")
    return res


# ===========================================================================
# 6. foliage/foliage_vn_wild_banana_slope_clump.glb
#    (420-620 tris, 6.8 m W x 5.2 m D x 4.8 m H, y_min = -0.60 m, core Vertex AO 0.38..1.04)
# ===========================================================================
def _add_curved_banana_blade_2seg(
    bm, base_g, yaw_rad: float, start_pitch_deg: float, droop_deg: float,
    length_m: float, width_m: float, uv_rect, mat_idx: int,
    face_puff_ids: list, puff_id: int,
):
    """2-segment (4 tris) curved arching broad banana / hillside fern frond blade."""
    ca, sa = math.cos(yaw_rad), math.sin(yaw_rad)
    fwd = Vector((ca, 0.0, sa))
    right = Vector((-sa, 0.0, ca))
    up = Vector((0.0, 1.0, 0.0))

    ts = (0.0, 0.50, 1.0)
    w_prof = (0.72, 1.00, 0.90)
    p0 = math.radians(start_pitch_deg)
    dr = math.radians(droop_deg)

    u0, v0, u1, v1 = uv_rect
    rows = []
    pos = Vector(base_g)
    prev_t = 0.0
    for idx, t in enumerate(ts):
        if idx > 0:
            dt = t - prev_t
            t_mid = 0.5 * (prev_t + t)
            pitch = p0 - dr * (t_mid ** 1.15)
            seg_dir = (fwd * math.cos(pitch) + up * math.sin(pitch)).normalized()
            pos = pos + seg_dir * (length_m * dt)
            prev_t = t
        hw = 0.5 * width_m * w_prof[idx]
        lift = 0.07 * w_prof[idx]
        vl = bm.verts.new(tku.g2b(pos.x - right.x * hw, pos.y + lift, pos.z - right.z * hw))
        vr = bm.verts.new(tku.g2b(pos.x + right.x * hw, pos.y + lift, pos.z + right.z * hw))
        rows.append((vl, vr))

    uv_layer = bm.loops.layers.uv.verify()
    for i in range(len(rows) - 1):
        tv0 = v0 + (v1 - v0) * ts[i]
        tv1 = v0 + (v1 - v0) * ts[i + 1]
        vl0, vr0 = rows[i]
        vl1, vr1 = rows[i + 1]
        f = bm.faces.new((vl0, vr0, vr1, vl1))
        f.material_index = mat_idx
        for lp, uv in zip(f.loops, ((u0, tv0), (u1, tv0), (u1, tv1), (u0, tv1))):
            lp[uv_layer].uv = uv
        face_puff_ids.append(puff_id)


def _add_tight_leaf_card_5v(bm, center_g, size_w: float, size_h: float, normal_dir_g, up_dir_g, uv_rect, mat_idx: int, face_puff_ids: list, puff_id: int):
    """4-vert (2 tri) alpha-padded leaf card preserving 100% of organic silhouette tips (zero straight clipped edges!)."""
    c_vec = tku.g2b(*center_g)
    n_vec = tku.g2b_dir(*normal_dir_g)
    n_vec = n_vec.normalized() if n_vec.length > 1e-6 else Vector((0.0, 0.0, 1.0))
    u_hint = tku.g2b_dir(*up_dir_g)
    if u_hint.length < 1e-6 or abs(n_vec.dot(u_hint.normalized())) > 0.985:
        u_hint = Vector((0.0, 0.0, 1.0)) if abs(n_vec.z) < 0.90 else Vector((1.0, 0.0, 0.0))
    else:
        u_hint.normalize()
    right = u_hint.cross(n_vec).normalized()
    up = n_vec.cross(right).normalized()
    hw, hh = size_w * 0.5, size_h * 0.5
    pts_2d = ((-1.00, -1.00), (1.00, -1.00), (1.00, 1.00), (-1.00, 1.00))
    tris = ((0, 1, 2), (0, 2, 3))
    u0, v0, u1, v1 = uv_rect
    vs = [bm.verts.new(c_vec + right * (lx * hw) + up * (ly * hh)) for lx, ly in pts_2d]
    uvs = [(u0 + (u1 - u0) * 0.5 * (lx + 1.0), v0 + (v1 - v0) * 0.5 * (ly + 1.0)) for lx, ly in pts_2d]
    uv_layer = bm.loops.layers.uv.verify()
    for i0, i1, i2 in tris:
        f = bm.faces.new((vs[i0], vs[i1], vs[i2]))
        f.material_index = mat_idx
        for lp, idx in zip(f.loops, (i0, i1, i2)):
            lp[uv_layer].uv = uvs[idx]
        face_puff_ids.append(puff_id)


def _bake_foliage_core_ao_float_glb(glb_path: str, ao_min: float = 0.38, ao_max: float = 1.04) -> dict:
    """Write lossless FLOAT VEC4 COLOR_0 deep core canopy AO (0.38 inner core -> 1.04 sunlit outer tips)."""
    with open(glb_path, "rb") as f:
        data = f.read()
    jl, _ = struct.unpack_from("<I4s", data, 12)
    gltf = json.loads(data[20:20 + jl].decode("utf-8"))
    bo = 20 + jl
    bl, _ = struct.unpack_from("<I4s", data, bo)
    bin_data = bytearray(data[bo + 8:bo + 8 + bl])

    def _read_vec3(acc_idx: int):
        acc = gltf["accessors"][acc_idx]
        bv = gltf["bufferViews"][acc["bufferView"]]
        off = bv.get("byteOffset", 0) + acc.get("byteOffset", 0)
        stride = bv.get("byteStride") or 12
        return [struct.unpack_from("<fff", bin_data, off + i * stride) for i in range(acc["count"])]

    mats = gltf.get("materials", [])
    canopy_pts = []
    for mesh in gltf.get("meshes", []):
        for prim in mesh.get("primitives", []):
            mi = prim.get("material", -1)
            if 0 <= mi < len(mats) and mats[mi].get("alphaMode") == "MASK":
                canopy_pts.extend(_read_vec3(prim["attributes"]["POSITION"]))

    cx = sum(p[0] for p in canopy_pts) / len(canopy_pts)
    cy = sum(p[1] for p in canopy_pts) / len(canopy_pts)
    cz = sum(p[2] for p in canopy_pts) / len(canopy_pts)
    rx = max(0.8, max(abs(p[0] - cx) for p in canopy_pts))
    ry = max(0.8, max(abs(p[1] - cy) for p in canopy_pts))
    rz = max(0.8, max(abs(p[2] - cz) for p in canopy_pts))
    ylo = min(p[1] for p in canopy_pts)
    yhi = max(p[1] for p in canopy_pts)

    raws = []
    for p in canopy_pts:
        rn = min(1.0, math.sqrt(((p[0] - cx) / rx) ** 2 + ((p[1] - cy) / ry) ** 2 + ((p[2] - cz) / rz) ** 2))
        hn = max(0.0, min(1.0, (p[1] - ylo) / max(0.4, yhi - ylo)))
        raws.append(0.45 * rn + 0.55 * hn)
    r_lo, r_hi = min(raws), max(raws)

    c_min, c_max = 9.0, -9.0
    for mesh in gltf.get("meshes", []):
        for prim in mesh.get("primitives", []):
            mi = prim.get("material", -1)
            is_mask = (0 <= mi < len(mats)) and (mats[mi].get("alphaMode") == "MASK")
            pts = _read_vec3(prim["attributes"]["POSITION"])
            cols = []
            if is_mask:
                for p in pts:
                    rn = min(1.0, math.sqrt(((p[0] - cx) / rx) ** 2 + ((p[1] - cy) / ry) ** 2 + ((p[2] - cz) / rz) ** 2))
                    hn = max(0.0, min(1.0, (p[1] - ylo) / max(0.4, yhi - ylo)))
                    raw_s = 0.45 * rn + 0.55 * hn
                    t = max(0.0, min(1.0, (raw_s - r_lo) / max(0.05, r_hi - r_lo)))
                    ao = ao_min + (ao_max - ao_min) * (t ** 1.10)
                    c_min = min(c_min, ao)
                    c_max = max(c_max, ao)
                    cols.append((ao, ao, ao, 1.0))
            else:
                ys = [p[1] for p in pts]
                ty0, ty1 = min(ys), max(ys)
                for p in pts:
                    ht = max(0.0, min(1.0, (p[1] - ty0) / max(0.4, ty1 - ty0)))
                    ao = 0.62 + 0.34 * (ht ** 0.85)
                    cols.append((ao, ao, ao, 1.0))

            while len(bin_data) % 4 != 0:
                bin_data.append(0)
            off = len(bin_data)
            raw_c = b"".join(struct.pack("<ffff", *c) for c in cols)
            bin_data.extend(raw_c)
            bv_idx = len(gltf["bufferViews"])
            gltf["bufferViews"].append({"buffer": 0, "byteOffset": off, "byteLength": len(raw_c), "target": 34962})
            acc_idx = len(gltf["accessors"])
            gltf["accessors"].append({"bufferView": bv_idx, "componentType": 5126, "count": len(cols), "type": "VEC4"})
            prim["attributes"]["COLOR_0"] = acc_idx

    while len(bin_data) % 4 != 0:
        bin_data.append(0)
    gltf["buffers"][0]["byteLength"] = len(bin_data)
    json_bytes = json.dumps(gltf, separators=(",", ":")).encode("utf-8")
    json_bytes += b" " * ((4 - (len(json_bytes) % 4)) % 4)
    total_len = 12 + 8 + len(json_bytes) + 8 + len(bin_data)
    with open(glb_path, "wb") as f:
        f.write(struct.pack("<4sII", b"glTF", 2, total_len))
        f.write(struct.pack("<I4s", len(json_bytes), b"JSON"))
        f.write(json_bytes)
        f.write(struct.pack("<I4s", len(bin_data), b"BIN\x00"))
        f.write(bin_data)
    return {"min": round(c_min, 3), "max": round(c_max, 3), "span": round(c_max - c_min, 3)}


def build_06_wild_banana_slope_clump() -> dict:
    tku.clear_blender_scene()

    m_stem = tku.make_external_pbr_mat(
        "mat_wild_banana_pseudostem",
        albedo_path="vn_foliage_bark_albedo.jpg",
        normal_path="vn_foliage_bark_normal.png",
        roughness=0.78,
        metallic=0.0,
        double_sided=False,
        normal_strength=0.42,
    )
    m_leaves = tku.make_external_pbr_mat(
        "mat_wild_banana_leaves_mask",
        albedo_path="vn_foliage_atlas_rgba.png",
        roughness=0.76,
        metallic=0.0,
        alpha_mask=True,
        double_sided=True,
    )

    bm_stems = bmesh.new()
    bm_leaves = bmesh.new()
    puff_centers_g = []
    face_puff_ids = []
    y_root = -0.60  # Deep hillside slope embed!

    # 5 curved arching succulent pseudostems spread naturally across the 6.8 m x 5.2 m mountain slope clump
    # 5 stems x 5 sides x 3 segs = 150 tris!
    # (bx, bz, lean_x, lean_z, stem_h, r_bot, r_top, n_fronds, frond_len, frond_w)
    stem_specs = [
        ( 0.00, -0.35, +0.25, +0.42, 2.70, 0.195, 0.110, 10, 2.55, 1.32),  # Tall central-back bearing stem
        (-1.45, +0.15, -0.58, +0.35, 2.35, 0.175, 0.100,  9, 2.40, 1.24),  # Left hillside arching stem
        (+1.50, -0.15, +0.62, +0.28, 2.25, 0.170, 0.098,  9, 2.35, 1.22),  # Right hillside arching stem
        (-0.78, +0.78, -0.38, +0.52, 1.78, 0.150, 0.088,  8, 2.10, 1.12),  # Front-left slope sucker stem
        (+0.85, +0.68, +0.42, +0.48, 1.62, 0.145, 0.085,  8, 2.02, 1.08),  # Front-right slope sucker stem
    ]

    for s_idx, (bx, bz, lx, lz, sh, rb, rt, nf, flen, fw) in enumerate(stem_specs):
        p0 = (bx * 0.85, y_root, bz * 0.85)
        p1 = (bx + lx * 0.25, sh * 0.30, bz + lz * 0.25)
        p2 = (bx + lx * 0.70, sh * 0.70, bz + lz * 0.70)
        p3 = (bx + lx, sh, bz + lz)
        add_tapered_tube_g(
            bm_stems, [p0, p1, p2, p3], [rb * 1.28, rb * 0.98, rb * 0.76, rt],
            segs=5, uv_box=UV_BARK_STEM_SHEATH, mat_idx=0,
        )

        pid = len(puff_centers_g)
        puff_centers_g.append((p3[0], p3[1] + 0.38, p3[2]))

        # Multi-tier arching broad banana leaf fans (44 blades x 4 tris = 176 tris!)
        for fi in range(nf):
            fyaw = (2.0 * math.pi * fi / float(nf)) + s_idx * 0.65 + 0.22 * math.sin(fi * 1.7 + s_idx)
            tier = fi % 3
            if tier == 0:
                spitch, droop, y_off, l_sc = 64.0 + 6.0 * (fi % 2), 54.0, -0.02, 0.96
            elif tier == 1:
                spitch, droop, y_off, l_sc = 40.0 + 8.0 * (fi % 2), 78.0, -0.22, 1.08
            else:
                spitch, droop, y_off, l_sc = 18.0 + 8.0 * (fi % 2), 82.0, -0.45, 1.00
            uv_pick = UV_FOL_LEAF_A_TIGHT if (fi % 2 == 0) else UV_FOL_LEAF_B_TIGHT
            _add_curved_banana_blade_2seg(
                bm_leaves, (p3[0], max(0.35, p3[1] + y_off), p3[2]),
                yaw_rad=fyaw, start_pitch_deg=spitch, droop_deg=droop,
                length_m=flen * l_sc, width_m=fw, uv_rect=uv_pick,
                mat_idx=0, face_puff_ids=face_puff_ids, puff_id=pid,
            )

    # Lower hillside tropical fern fronds fanning out over the full 6.8 m x 5.2 m slope apron (20 fronds x 4 tris = 80 tris!)
    # Descends cleanly down to Y = -0.35 m so steep Deo Chuoi mountain slopes never expose bare stem gaps!
    pid_fern = len(puff_centers_g)
    puff_centers_g.append((0.0, 0.35, 0.15))
    for k in range(20):
        az = (2.0 * math.pi * k / 20.0) + 0.14 * math.sin(k * 2.3)
        ca, sa = math.cos(az), math.sin(az)
        rx_b = 1.25 if (k % 2 == 0) else 0.68
        rz_b = 0.90 if (k % 2 == 0) else 0.52
        yb = -0.18 if (k % 2 == 0) else 0.32
        _add_curved_banana_blade_2seg(
            bm_leaves, (ca * rx_b, yb, sa * rz_b),
            yaw_rad=az, start_pitch_deg=30.0 + 10.0 * (k % 2), droop_deg=76.0,
            length_m=2.15 if (k % 2 == 0) else 1.80, width_m=1.42,
            uv_rect=UV_FOL_FROND_TR if (k % 3 != 0) else UV_FOL_LEAF_B_TIGHT,
            mat_idx=0, face_puff_ids=face_puff_ids, puff_id=pid_fern,
        )

    # 24 full alpha-padded broadleaf volumetric cards (48 tris!) filling core & mid-crown lushly with ZERO straight edges
    for k in range(24):
        az = (2.0 * math.pi * k / 24.0) + 0.31
        ca, sa = math.cos(az), math.sin(az)
        px = ca * (1.28 if k % 2 == 0 else 0.55)
        pz = sa * (0.96 if k % 2 == 0 else 0.45)
        py = 1.05 + 1.65 * (0.5 + 0.5 * math.sin(k * 1.9))
        n_dir = (ca * 0.72, 0.55, sa * 0.72)
        _add_tight_leaf_card_5v(
            bm_leaves, (px, py, pz), size_w=1.95, size_h=1.65,
            normal_dir_g=n_dir, up_dir_g=(0.0, 1.0, 0.0),
            uv_rect=UV_FOL_LEAF_A_TIGHT if (k % 2 == 0) else UV_FOL_LEAF_B_TIGHT,
            mat_idx=0, face_puff_ids=face_puff_ids, puff_id=k % len(puff_centers_g),
        )

    # Enforce exact envelope: 6.8 m W (X in [-3.40..+3.40]), 5.2 m D (Z in [-2.60..+2.60]), 4.8 m H (Y in [-0.60..+4.20])
    for v in bm_stems.verts:
        if v.co.z < y_root:
            v.co.z = y_root
    for v in bm_leaves.verts:
        v.co.x = max(-3.40, min(3.40, v.co.x))
        v.co.y = max(-2.60, min(2.60, v.co.y))
        v.co.z = max(y_root, min(4.20, v.co.z))

    stems_obj = bm_to_object("Foliage_VN_WildBananaSlope_Stems", bm_stems, [m_stem], smooth=True)
    leaves_obj = bm_to_object("Foliage_VN_WildBananaSlope_Leaves", bm_leaves, [m_leaves], smooth=True)

    # Soft upward+outward radial cluster normals (strictly N.z >= +0.18 in Blender Z-up -> zero inverted dark flips!)
    mesh_l = leaves_obj.data
    centers_b = [tku.g2b(*c) for c in puff_centers_g]
    up_v = Vector((0.0, 0.0, 0.72))
    loop_nrms = [(0.0, 0.0, 1.0)] * len(mesh_l.loops)
    for poly in mesh_l.polygons:
        cb = centers_b[face_puff_ids[poly.index]]
        pn = poly.normal.normalized() if poly.normal.length > 1e-6 else Vector((0.0, 0.0, 1.0))
        if pn.z < 0.0:
            pn = -pn
        for li in poly.loop_indices:
            vco = mesh_l.vertices[mesh_l.loops[li].vertex_index].co
            d = vco - cb
            rv = d.normalized() if d.length > 1e-5 else Vector((0.0, 0.0, 1.0))
            cn = (rv + up_v).normalized()
            fn = (pn * 0.35 + cn * 0.65).normalized()
            if fn.z < 0.18:
                fn = Vector((fn.x, fn.y, 0.18)).normalized()
            loop_nrms[li] = (fn.x, fn.y, fn.z)
    mesh_l.normals_split_custom_set(loop_nrms)
    mesh_l.update()

    out_path = os.path.join(FOLIAGE_DIR, "foliage_vn_wild_banana_slope_clump.glb")
    res = tku.export_toe3_glb(
        [stems_obj, leaves_obj],
        out_path,
        tex_uri_map=TEX_URI_MAP_S20,
        foliage_mats={"mat_wild_banana_leaves_mask": 0.35},
    )
    patch_glb_materials(
        out_path,
        {
            "mat_wild_banana_pseudostem": {
                "baseColorFactor": [0.46, 0.56, 0.30, 1.0],
                "roughnessFactor": 0.80,
                "normalScale": 0.42,
            },
            "mat_wild_banana_leaves_mask": {
                "baseColorFactor": [0.64, 0.72, 0.58, 1.0],
                "roughnessFactor": 0.84,
            },
        },
    )
    # Bake lossless FLOAT VEC4 COLOR_0 deep core AO (0.38 inner core -> 1.04 sunlit outer tips!)
    ao_fol = _bake_foliage_core_ao_float_glb(out_path, ao_min=0.38, ao_max=1.04)
    res["bytes"] = os.path.getsize(out_path)
    res["color_0_luma"] = ao_fol
    assert 420 <= res["tris"] <= 620, f"foliage_vn_wild_banana_slope_clump tris={res['tris']} outside [420..620]"
    print(f"  [WILD_BANANA] tris={res['tris']} (420..620) | core_AO={ao_fol}")
    return res


# ===========================================================================
# 7. heroes/hero_deochuoi_summit_viewpoint.glb
#    (2,200-3,100 tris, 26.0 m W x 13.5 m D x 6.4 m H, y_min = -0.40 m, Z > +3.8 m 100% OPEN!)
# ===========================================================================
def build_07_deochuoi_summit_viewpoint() -> dict:
    tku.clear_blender_scene()

    # Named with "park_granite" so SectorAssetSanitizer binds vn_granite_triplanar.gdshader at fine 0.24 scale!
    m_granite = tku.make_external_pbr_mat(
        "mat_summit_park_granite",
        albedo_path="vn_dabachong_granite_albedo.jpg",
        normal_path="vn_dabachong_granite_normal.png",
        roughness=0.88,
        metallic=0.0,
        normal_strength=0.52,
    )
    m_roof = tku.make_external_pbr_mat(
        "mat_summit_clay_roof",
        albedo_path="vn_materials_roof_albedo.jpg",
        normal_path="vn_materials_roof_normal.png",
        orm_path="vn_materials_roof_orm.png",
        roughness=0.84,
        metallic=0.0,
        normal_strength=0.38,
    )
    m_timber = tku.make_external_pbr_mat(
        "mat_summit_dark_timber",
        albedo_path="vn_langa_raft_pbr_albedo.jpg",
        normal_path="vn_langa_raft_pbr_normal.png",
        roughness=0.76,
        metallic=0.0,
        normal_strength=0.36,
    )
    m_stucco = tku.make_external_pbr_mat(
        "mat_summit_stucco_plaster",
        albedo_path="vn_rev63_street_chaos_albedo.jpg",
        normal_path="vn_rev63_street_chaos_normal.png",
        roughness=0.86,
        metallic=0.0,
        normal_strength=0.32,
    )
    m_signs = tku.make_external_pbr_mat(
        "mat_summit_pass_signs",
        albedo_path="vn_pass_qcvn_signs_albedo.jpg",
        roughness=0.48,
        metallic=0.05,
    )
    m_glass = tku.make_reflective_glass_mat(
        "mat_summit_cafe_glass",
        tint=(0.08, 0.16, 0.22, 1.0),
        roughness=0.08,
        metallic=0.22,
    )

    mats = [m_granite, m_roof, m_timber, m_stucco, m_signs, m_glass]
    M_GRAN, M_ROOF, M_TIMB, M_STUC, M_SIGN, M_GLS = 0, 1, 2, 3, 4, 5

    bm = bmesh.new()

    # Exact Footprint & Clearance Contract:
    # - Local +Z faces highway / coach pullout bay; Z > +3.80 m MUST BE 100% OPEN!
    # - Local -Z is mountain valley overlook edge (viewing railing along Z = -6.20 m, terrace edge Z = -6.45 m)
    # - Width: X in [-12.95..+12.95] (~25.9 m), Depth: Z in [-6.45..+3.72] (<= 13.5 m, 0 blockers at Z > +3.8 m!)
    # - Height: Y in [-0.40..+6.00 m] (exact 6.40 m H!)
    y_root = -0.40
    y_deck = 0.22

    # 1. Grounded Stone-Paved Highland Terrace Deck (X = -12.95..+12.95, Z = -6.45..+3.45, Y = -0.40..+0.22 m)
    add_tiled_box_x(
        bm, (0.0, 0.5 * (y_root + y_deck), -1.50), (25.90, y_deck - y_root, 9.90),
        n_bays_x=6, uv_front=UV_ROOF_OLIVE_CONC, mat_idx=M_ROOF,
        uv_back=UV_ROOF_OLIVE_CONC, uv_side=UV_ROOF_OLIVE_CONC, uv_top=UV_ROOF_OLIVE_CONC, skip_bottom=True,
    )
    # Welcoming front concrete access step along Z = +3.45..+3.72 m (strictly < +3.80 m!)
    add_tiled_box_x(
        bm, (0.0, 0.055, +3.58), (24.40, 0.11, 0.26),
        n_bays_x=6, uv_front=UV_ROOF_OLIVE_CONC, mat_idx=M_ROOF, uv_top=UV_ROOF_OLIVE_CONC, skip_bottom=True,
    )

    # 2. LEFT/CENTER (X = -10.6..+4.6 m, Z = -5.4..+3.35 m): Highland Dark-Timber & Clay-Tile Coffee Rest Pavilion
    #    2a. Enclosed Highland Cafe / Sugarcane Counter House (X = -10.10..+3.70, Z = -5.05..-1.25, Y = 0.22..4.15 m)
    hx0, hx1 = -10.10, +3.70
    hz0, hz1 = -5.05, -1.25
    hw, hd = hx1 - hx0, hz1 - hz0
    y_wain = 1.32
    y_wall_top = 4.18

    # Dark timber / stone wainscot base around cafe house (Y = 0.22..1.32 m)
    add_tiled_box_x(
        bm, (0.5 * (hx0 + hx1), 0.5 * (y_deck + y_wain), 0.5 * (hz0 + hz1)), (hw, y_wain - y_deck, hd),
        n_bays_x=4, uv_front=UV_TIMBER_DARK_PLANK, mat_idx=M_TIMB, skip_bottom=True, skip_top=True,
    )
    # Upper warm highland stucco walls (Y = 1.32..4.18 m) with TRUE 3D RECESSED REFLECTIVE CAFE WINDOWS!
    # Front (+Z at Z=-1.25): 3 wide panoramic café serving & viewing windows!
    add_wall_with_openings_g(
        bm, (hx0, y_wain, hz1), hw, y_wall_top - y_wain, "+Z", UV_SC_STUCCO_OCHRE, M_STUC,
        [
            {"u_c": 2.40, "v_c": 1.25, "w": 2.40, "h": 1.55, "mullions": 2},
            {"u_c": 6.90, "v_c": 1.25, "w": 3.00, "h": 1.55, "mullions": 2},
            {"u_c": 11.40, "v_c": 1.25, "w": 2.40, "h": 1.55, "mullions": 2},
        ],
        M_STUC, M_TIMB, M_GLS, UV_SC_STUCCO_OCHRE, UV_TIMBER_DARK_BEAM, UV_TIMBER_DARK_BEAM, max_tile_w=3.6,
    )
    # Rear valley overlook wall (-Z at Z=-5.05): 3 scenic valley-view reflective windows!
    add_wall_with_openings_g(
        bm, (hx1, y_wain, hz0), hw, y_wall_top - y_wain, "-Z", UV_SC_STUCCO_OCHRE, M_STUC,
        [
            {"u_c": 2.50, "v_c": 1.25, "w": 2.20, "h": 1.45, "mullions": 2},
            {"u_c": 6.90, "v_c": 1.25, "w": 2.80, "h": 1.45, "mullions": 2},
            {"u_c": 11.30, "v_c": 1.25, "w": 2.20, "h": 1.45, "mullions": 2},
        ],
        M_STUC, M_TIMB, M_GLS, UV_SC_STUCCO_OCHRE, UV_TIMBER_DARK_BEAM, UV_TIMBER_DARK_BEAM, max_tile_w=3.6,
    )
    # Left (-X) & Right (+X) cafe side walls with recessed highland windows
    add_wall_with_openings_g(
        bm, (hx0, y_wain, hz0), hd, y_wall_top - y_wain, "-X", UV_SC_STUCCO_OCHRE, M_STUC,
        [{"u_c": 1.90, "v_c": 1.25, "w": 1.80, "h": 1.40, "mullions": 1}],
        M_STUC, M_TIMB, M_GLS, UV_SC_STUCCO_OCHRE, UV_TIMBER_DARK_BEAM, UV_TIMBER_DARK_BEAM, max_tile_w=3.8,
    )
    add_wall_with_openings_g(
        bm, (hx1, y_wain, hz1), hd, y_wall_top - y_wain, "+X", UV_SC_STUCCO_OCHRE, M_STUC,
        [{"u_c": 1.90, "v_c": 1.25, "w": 1.80, "h": 1.40, "mullions": 1}],
        M_STUC, M_TIMB, M_GLS, UV_SC_STUCCO_OCHRE, UV_TIMBER_DARK_BEAM, UV_TIMBER_DARK_BEAM, max_tile_w=3.8,
    )
    # Exposed dark-timber corner pilasters & coffee serving bar counter ledge along front wall
    for px in (hx0 + 0.14, hx0 + 4.60, hx0 + 9.20, hx1 - 0.14):
        add_box_g(bm, (px, 0.5 * (y_deck + y_wall_top), hz1 + 0.04), (0.24, y_wall_top - y_deck, 0.14), UV_TIMBER_DARK_BEAM, M_TIMB, skip_back=True)
        add_box_g(bm, (px, 0.5 * (y_deck + y_wall_top), hz0 - 0.04), (0.24, y_wall_top - y_deck, 0.14), UV_TIMBER_DARK_BEAM, M_TIMB, skip_front=True)
    # Warm highland timber coffee serving ledge along center bay (Z = -1.25..-0.85, Y = 1.18 m)
    add_box_g(bm, (-3.20, 1.18, hz1 + 0.22), (4.40, 0.09, 0.44), UV_TIMBER_DARK_PLANK, M_TIMB)

    #    2b. Open Timber Rest Porch Columns, Crossbeams & Carved Knee Braces (Z = +2.75 m, strictly < +3.80 m!)
    col_xs = (-10.10, -6.65, -3.20, +0.25, +3.70)
    for cx_p in col_xs:
        # Dressed granite pedestal foot (Y = 0.22..0.82 m)
        add_box_g(bm, (cx_p, 0.52, +2.75), (0.44, 0.60, 0.44), (0.02, 0.02, 0.48, 0.48), M_GRAN, skip_bottom=True)
        # Heavy highland dark-timber square column (Y = 0.82..4.18 m)
        add_box_g(bm, (cx_p, 2.50, +2.75), (0.26, 3.36, 0.26), UV_TIMBER_DARK_BEAM, M_TIMB, skip_bottom=True)
        # Carved 45-deg highland timber knee braces supporting front beam & tie rafters!
        add_strut_g(bm, (cx_p, 3.48, +2.75), (cx_p, 4.10, +2.10), 0.068, 4, UV_TIMBER_DARK_BEAM, M_TIMB)
        if cx_p > -9.5:
            add_strut_g(bm, (cx_p, 3.52, +2.75), (cx_p - 0.58, 4.10, +2.75), 0.062, 4, UV_TIMBER_DARK_BEAM, M_TIMB)
        if cx_p < +3.2:
            add_strut_g(bm, (cx_p, 3.52, +2.75), (cx_p + 0.58, 4.10, +2.75), 0.062, 4, UV_TIMBER_DARK_BEAM, M_TIMB)
        # Transverse tie beam linking front column cleanly back to main cafe wall (Y = 4.10 m)
        add_box_g(bm, (cx_p, 4.12, +0.75), (0.20, 0.22, 4.15), UV_TIMBER_DARK_BEAM, M_TIMB)

    # Front longitudinal porch header beam (X = -10.4..+4.0, Z = +2.75, Y = 4.14 m)
    add_tiled_box_x(bm, (-3.20, 4.14, +2.75), (14.40, 0.28, 0.28), n_bays_x=4, uv_front=UV_TIMBER_DARK_BEAM, mat_idx=M_TIMB, skip_bottom=False)

    #    2c. Sweeping Watertight Hipped Terracotta Clay-Tile Pavilion Roof (100% SEALED SOFFITS!)
    #        Covers X = -10.90..+4.50 (W=15.40m), Z = -5.60..+3.50 (D=9.10m, strictly < +3.80m!),
    #        Eave at Y = 4.30 m (underside soffit Y = 4.14 m), Ridge at Y = 5.88 m (finials at Y = 6.00 m -> H = 6.40 m!)
    add_hipped_pavilion_roof_g(
        bm, cx=-3.20, cz=-1.05, y_eave=4.30, y_ridge=5.84,
        w_eave=15.40, d_eave=9.10, ridge_len_x=7.20, thick=0.16,
        uv_tile=UV_ROOF_CLAY_TILE, uv_soffit=UV_ROOF_PLASTER, uv_trim=UV_TIMBER_DARK_BEAM,
        mat_tile=M_ROOF, mat_soffit=M_ROOF, mat_trim=M_TIMB, n_bays_x=4,
    )
    # Sealed horizontal porch soffit ceiling panel closing porch bay cleanly under roof (zero sky slivers!)
    add_tiled_box_x(
        bm, (-3.20, 4.24, +0.90), (14.20, 0.08, 4.40), n_bays_x=4,
        uv_front=UV_TIMBER_DARK_BEAM, mat_idx=M_TIMB, uv_bottom=UV_ROOF_PLASTER, skip_top=True, skip_bottom=False,
    )
    # Warm recessed under-eave night light fixtures tucked cleanly beneath porch ceiling (Y = 4.17 m)
    for lx in (-8.35, -4.90, -1.50, +1.95):
        add_box_g(bm, (lx, 4.17, +1.20), (0.75, 0.06, 0.28), UV_ROOF_PLASTER, M_ROOF, skip_top=True)

    #    2d. Bold Highland Timber Fascia Signboard: "TRAM NGAM CANH DEO CHUOI / CA PHE CAO NGUYEN - NUOC MIA"
    #        Mounted proudly along front eave fascia (X = -3.20, Y = 3.76 m, Z = +3.28 m, strictly < +3.80 m!)
    #        so oblique sunlight illuminates the timber signboard cleanly from the coach pullout bay!
    add_box_g(
        bm, (-3.20, 3.76, +3.28), (5.00, 1.12, 0.14),
        uv_front=UV_SIGN_VIEWPOINT, mat_idx=M_SIGN,
        uv_back=UV_SIGN_DARK_TIMBER, mat_back=M_SIGN,
        uv_side=UV_TIMBER_DARK_BEAM, mat_side=M_TIMB,
        uv_top=UV_TIMBER_DARK_BEAM, mat_top=M_TIMB,
        uv_bottom=UV_TIMBER_DARK_BEAM, mat_bottom=M_TIMB,
    )
    # Full 4-sided carved dark-timber frame bezel around the viewpoint signboard + top mounting brackets
    add_box_g(bm, (-3.20, 4.355, +3.30), (5.16, 0.075, 0.18), UV_TIMBER_DARK_BEAM, M_TIMB)
    add_box_g(bm, (-3.20, 3.165, +3.30), (5.16, 0.075, 0.18), UV_TIMBER_DARK_BEAM, M_TIMB)
    add_box_g(bm, (-5.74, 3.760, +3.30), (0.08, 1.12, 0.18), UV_TIMBER_DARK_BEAM, M_TIMB)
    add_box_g(bm, (-0.66, 3.760, +3.30), (0.08, 1.12, 0.18), UV_TIMBER_DARK_BEAM, M_TIMB)
    for sx_b in (-5.10, -3.20, -1.30):
        add_box_g(bm, (sx_b, 4.14, +3.02), (0.12, 0.14, 0.44), UV_TIMBER_DARK_BEAM, M_TIMB)

    #    2e. Rustic Highland Wooden Coffee Tables & Stools on the Open Porch Deck (Z = +0.55..+1.85 m)
    for tx in (-8.20, -3.20, +1.80):
        tz = +1.10
        # Table top (1.20 x 0.72 m, Y = 0.22 + 0.72 = 0.94 m)
        add_box_g(bm, (tx, y_deck + 0.72, tz), (1.22, 0.065, 0.74), UV_TIMBER_DARK_PLANK, M_TIMB)
        for lx in (tx - 0.50, tx + 0.50):
            for lz in (tz - 0.28, tz + 0.28):
                add_box_g(bm, (lx, y_deck + 0.35, lz), (0.065, 0.70, 0.065), UV_TIMBER_DARK_BEAM, M_TIMB, skip_top=True, skip_bottom=True)
        # Twin wooden benches flanking each coffee table
        for bz_off in (-0.64, +0.64):
            add_box_g(bm, (tx, y_deck + 0.44, tz + bz_off), (1.10, 0.055, 0.30), UV_TIMBER_DARK_PLANK, M_TIMB)
            for blx in (tx - 0.42, tx + 0.42):
                add_box_g(bm, (blx, y_deck + 0.21, tz + bz_off), (0.06, 0.42, 0.26), UV_TIMBER_DARK_BEAM, M_TIMB, skip_top=True, skip_bottom=True)

    # Clay planter pots flanking porch entrance
    for px_p in (-10.65, +4.25):
        add_cyl_g(bm, (px_p, y_deck + 0.26, +2.75), 0.22, 0.30, 0.52, axis_g="Y", segs=8, mat_idx=M_STUC, uv_box=UV_SC_CLAY_POT, cap_bot=False)

    # 3. RIGHT (X = +5.6..+12.2 m, Z = -4.2..+2.6 m): Iconic Granite & Concrete Highland Summit Landmark Stele
    #    Raised 2-tier dressed stone monument dais (X = +5.8..+11.8, Z = -3.0..+1.8, Y = 0.22..0.54 m)
    add_tiled_box_x(bm, (+8.80, 0.38, -0.60), (6.00, 0.32, 4.80), n_bays_x=2, uv_front=UV_ROOF_OLIVE_CONC, mat_idx=M_ROOF, skip_bottom=True)
    add_box_g(bm, (+8.80, 0.62, -0.80), (4.50, 0.16, 2.20), (0.02, 0.02, 0.96, 0.96), M_GRAN, skip_bottom=True)

    # Sculpted Monolithic Granite & Concrete Summit Stele (X = +8.80, Z = -0.80, 3.60 m W x 2.82 m H above dais -> Y=0.70..3.52 m!)
    sx_c, sz_c = +8.80, -0.80
    # Central monolithic granite stele core (3.10 m W x 2.46 m H x 0.72 m D)
    add_box_g(bm, (sx_c, 1.93, sz_c), (3.10, 2.46, 0.72), (0.02, 0.02, 0.96, 0.96), M_GRAN, skip_bottom=True)
    # Flanking sculpted granite wing buttresses (total stele width = 3.66 m!)
    for dxs in (-1.68, +1.68):
        add_box_g(bm, (sx_c + dxs, 1.68, sz_c), (0.34, 1.96, 0.88), (0.02, 0.02, 0.60, 0.96), M_GRAN, skip_bottom=True)
        add_box_g(bm, (sx_c + dxs, 2.74, sz_c), (0.38, 0.16, 0.92), UV_ROOF_OLIVE_CONC, M_ROOF)
    # Cantilevered beveled concrete highland crest cap crowning stele (Y = 3.16..3.52 m)
    add_box_g(bm, (sx_c, 3.24, sz_c), (3.56, 0.18, 0.96), UV_ROOF_OLIVE_CONC, M_ROOF)
    add_box_g(bm, (sx_c, 3.42, sz_c), (2.70, 0.18, 0.78), (0.02, 0.02, 0.96, 0.96), M_GRAN)

    # Crisp Summit Landmark Plaque: "DINH DEO CHUOI / DO CAO 350M / QUOC LO 20 - CUA NGO CAO NGUYEN"
    # Mounted proud on front (+Z) & rear (-Z) faces of the stele (2.68 m W x 1.34 m H = exact 2:1 aspect!)
    add_box_g(
        bm, (sx_c, 2.02, sz_c + 0.39), (2.68, 1.34, 0.08),
        uv_front=UV_SIGN_SUMMIT_PLAQUE, mat_idx=M_SIGN,
        uv_side=UV_ROOF_OLIVE_CONC, mat_side=M_ROOF,
        uv_top=UV_ROOF_OLIVE_CONC, mat_top=M_ROOF,
        uv_bottom=UV_ROOF_OLIVE_CONC, mat_bottom=M_ROOF,
        skip_back=True,
    )
    add_box_g(
        bm, (sx_c, 2.02, sz_c - 0.39), (2.68, 1.34, 0.08),
        uv_front=UV_ROOF_OLIVE_CONC, mat_idx=M_ROOF,
        uv_back=UV_SIGN_SUMMIT_PLAQUE, mat_back=M_SIGN,
        uv_side=UV_ROOF_OLIVE_CONC, mat_side=M_ROOF,
        uv_top=UV_ROOF_OLIVE_CONC, mat_top=M_ROOF,
        uv_bottom=UV_ROOF_OLIVE_CONC, mat_bottom=M_ROOF,
        skip_front=True,
    )

    # 3 Landscaped Sculpted Highland Granite Boulders flanking the summit stele (subdiv=3 -> 108 tris each = 324 tris!)
    boulder_specs = [
        ((+6.15, 0.85, -2.35), (1.10, 0.92, 0.95), 7.2),
        ((+11.55, 1.05, -1.90), (1.25, 1.15, 1.05), 19.6),
        ((+11.60, 0.65, +1.55), (0.95, 0.68, 0.85), 31.4),
    ]
    for bcen, brad, bsd in boulder_specs:
        add_sculpted_granite_mass(
            bm, center_g=bcen, radii_g=brad, subdiv=3, mat_idx=M_GRAN,
            seed=bsd, noise_amp=0.14,
            cleavage_planes=[(0.0, 0.92, 0.38, 0.42, 0.24, "flatten"), (0.35, 0.20, 0.90, 0.38, 0.20, "flatten")],
            uv_tile_m=3.2, clamp_y=(y_deck - 0.05, 3.00), clamp_x=(-12.90, +12.90), clamp_z=(-6.20, +3.40),
        )

    # 4. Panoramic Highland Timber Valley Viewing Railing (X = -12.6..+12.6 m along -Z = -6.20 m + side returns!)
    z_rail = -6.20
    # Top heavy dark-timber handrail (Y = 1.24 m), mid rail (Y = 0.78 m), lower sill rail (Y = 0.40 m)
    add_tiled_box_x(bm, (0.0, y_deck + 1.02, z_rail), (25.20, 0.10, 0.14), n_bays_x=6, uv_front=UV_TIMBER_DARK_BEAM, mat_idx=M_TIMB, skip_bottom=False)
    add_tiled_box_x(bm, (0.0, y_deck + 0.56, z_rail), (25.20, 0.08, 0.08), n_bays_x=6, uv_front=UV_TIMBER_DARK_BEAM, mat_idx=M_TIMB, skip_bottom=False)
    # 11 sturdy dark-timber balustrade posts along -Z = -6.20 m
    for pi in range(11):
        px_r = -12.50 + pi * 2.50
        add_box_g(bm, (px_r, y_deck + 0.54, z_rail), (0.14, 1.08, 0.14), UV_TIMBER_DARK_BEAM, M_TIMB, skip_bottom=True)
    # Side valley return rails along X = -12.50 & X = +12.50 (Z = -6.20..-1.20 m)
    for sx_r in (-12.50, +12.50):
        add_box_g(bm, (sx_r, y_deck + 1.02, -3.70), (0.14, 0.10, 5.00), UV_TIMBER_DARK_BEAM, M_TIMB)
        add_box_g(bm, (sx_r, y_deck + 0.56, -3.70), (0.08, 0.08, 5.00), UV_TIMBER_DARK_BEAM, M_TIMB)
        for pz_r in (-3.70, -1.20):
            add_box_g(bm, (sx_r, y_deck + 0.54, pz_r), (0.14, 1.08, 0.14), UV_TIMBER_DARK_BEAM, M_TIMB, skip_bottom=True)

    bm.normal_update()
    obj = bm_to_object("Hero_DeoChuoi_SummitViewpoint", bm, mats, smooth=False)

    bev = tku.apply_bevel_weighted_normals(
        obj, width_m=0.018, angle_limit_deg=36.0,
        only_materials={"mat_summit_dark_timber", "mat_summit_clay_roof"},
        min_edge_len_m=0.45, max_edge_count=46,
    )
    ao = tku.bake_vertex_ao_and_dirt(
        obj, dirt_height_m=0.95, dirt_min=0.58, ao_samples=16, ao_dist_m=2.20, ao_strength=0.42,
        preserve_white_materials={"mat_summit_cafe_glass"},
    )

    # MECHANICAL CLEARANCE SELF-ASSERTION:
    # Local +Z > +3.80 m MUST BE 100% OPEN FLAT APRON CLEARANCE (0 vertices obstructing coach bay!)
    for v in obj.data.vertices:
        gx, gy, gz = v.co.x, v.co.z, -v.co.y
        if gz > 3.80:
            raise AssertionError(f"Summit Viewpoint coach-bay clearance violation at ({gx:.3f}, {gy:.3f}, {gz:.3f}) > Z=+3.80m!")
        if abs(gx) > 13.05 or gz < -6.80:
            raise AssertionError(f"Summit Viewpoint footprint violation at ({gx:.3f}, {gy:.3f}, {gz:.3f})!")

    out_path = os.path.join(HEROES_DIR, "hero_deochuoi_summit_viewpoint.glb")
    res = tku.export_toe3_glb([obj], out_path, tex_uri_map=TEX_URI_MAP_S20)
    patch_glb_materials(
        out_path,
        {
            "mat_summit_park_granite": {
                "baseColorFactor": [0.78, 0.78, 0.75, 1.0],
                "roughnessFactor": 0.88,
                "normalScale": 0.52,
            },
            "mat_summit_clay_roof": {
                "baseColorFactor": [0.82, 0.80, 0.78, 1.0],
                "normalScale": 0.38,
            },
            "mat_summit_dark_timber": {
                "baseColorFactor": [0.80, 0.78, 0.75, 1.0],
                "roughnessFactor": 0.76,
                "normalScale": 0.36,
            },
            "mat_summit_stucco_plaster": {
                "baseColorFactor": [0.83, 0.81, 0.76, 1.0],
                "roughnessFactor": 0.86,
                "normalScale": 0.32,
            },
            "mat_summit_pass_signs": {
                "baseColorFactor": [0.74, 0.74, 0.73, 1.0],
                "roughnessFactor": 0.48,
                "metallicFactor": 0.05,
            },
            "mat_summit_cafe_glass": {
                "baseColorFactor": [0.08, 0.16, 0.22, 1.0],
                "roughnessFactor": 0.08,
                "metallicFactor": 0.22,
            },
        },
    )
    res["bytes"] = os.path.getsize(out_path)
    res["bevel"] = bev
    res["ao"] = ao
    assert 2200 <= res["tris"] <= 3100, f"hero_deochuoi_summit_viewpoint tris={res['tris']} outside [2200..3100]"
    assert res["color_0_luma"]["span"] >= 0.12 and res["color_0_luma"]["min"] <= 0.72, f"Summit AO weak: {res['color_0_luma']}"
    print(f"  [SUMMIT_VP]   tris={res['tris']} (2200..3100) | bev={bev} | AO={ao} | BAY_CLEAR=PASS (Z<=+3.72m < +3.80m)")
    return res


# ===========================================================================
# 8. heroes/hero_deochuoi_escape_ramp_portal.glb
#    (900-1,500 tris, 13.2 m W x 3.0 m D x 7.4 m H, y_min = -0.50 m, clear_W >= 10.2 m, clear_H >= 6.05 m)
# ===========================================================================
def build_08_deochuoi_escape_ramp_portal() -> dict:
    tku.clear_blender_scene()

    m_signs = tku.make_external_pbr_mat(
        "mat_escape_portal_signs",
        albedo_path="vn_pass_qcvn_signs_albedo.jpg",
        roughness=0.46,
        metallic=0.06,
    )
    m_steel = tku.make_external_pbr_mat(
        "mat_escape_portal_galv_steel",
        albedo_path="vn_pass_qcvn_signs_albedo.jpg",
        roughness=0.50,
        metallic=0.38,
    )
    m_conc = tku.make_external_pbr_mat(
        "mat_escape_portal_concrete",
        albedo_path="vn_pass_gabion_wall_albedo.jpg",
        normal_path="vn_pass_gabion_wall_normal.png",
        roughness=0.86,
        metallic=0.0,
        normal_strength=0.38,
    )
    mats = [m_signs, m_steel, m_conc]
    M_SIGN, M_STL, M_CONC = 0, 1, 2

    bm = bmesh.new()

    # STRICT DRIVE-THROUGH CLEARANCE & DEEP SLOPE SKIRT CONTRACT (Round-2 QA-V0224-P1-03a):
    # - Twin concrete-footed galvanized steel truss piers centered at X = +-5.95 m
    #   Base footing W = 1.08 m -> inner edge at |X| = 5.41 m >= 5.35 m -> clear interior width = 10.82 m >= 10.20 m!
    # - BOTH gantry pier concrete footings AND BOTH outer crash-barrel concrete pedestals extend solidly
    #   down to y_root = -0.75 m so ZERO barrels or pier bases can ever float on sloped pass edges!
    # - Overhead truss bottom chord & QCVN signboard bottom strictly at Y >= 6.10 m >= 6.05 m!
    pier_cx = 5.95
    y_root = -0.75
    y_pier_top = 1.24
    y_truss_bot = 6.18  # chord radius 0.048 -> min Y = 6.132 m >= 6.05 m!
    y_truss_top = 7.28
    z_truss_h = 0.34

    # 1. Twin Deep-Skirted Concrete Pier Footings, Red-White Striped Pier Guards & 4-Chord Galvanized Lattice Towers
    for side in (-1.0, +1.0):
        px = side * pier_cx
        # Deep concrete pier base (Y = -0.75..+1.08 m, W = 1.08 -> |X_in| = 5.41 m >= 5.35 m!)
        add_box_g(bm, (px, 0.5 * (y_root + 1.08), 0.0), (1.08, 1.08 - y_root, 1.66), UV_GABION_CONC_CLEAN, M_CONC, skip_bottom=True)
        # Beveled concrete capstone (Y = 1.08..1.24 m) + steel anchor base flange (Y = 1.24..1.32 m)
        add_box_g(bm, (px, 1.16, 0.0), (1.16, 0.16, 1.74), UV_GABION_CONC_CLEAN, M_CONC)
        add_box_g(bm, (px, 1.28, 0.0), (0.82, 0.08, 0.98), UV_SIGN_GALV_STEEL, M_STL)

        # High-visibility Red-White Striped Pier Safety Crash Guards on front (+Z) & inner shoulder (strictly |X| >= 5.38 m!)
        add_box_g(bm, (px, 0.58, +0.86), (1.06, 0.94, 0.07), UV_SIGN_RW_STRIPES, M_SIGN, skip_back=True)
        add_box_g(bm, (px, 0.58, -0.86), (1.06, 0.94, 0.07), UV_SIGN_RW_STRIPES, M_SIGN, skip_front=True)
        x_in_guard = px - side * 0.555  # |X| = 5.395 m >= 5.35 m!
        add_box_g(bm, (x_in_guard, 0.58, 0.0), (0.04, 0.92, 1.56), UV_SIGN_RW_STRIPES, M_SIGN)

        # 4 vertical steel tower chords (px +- 0.28 -> inner chord |X| = 5.67, r=0.048 -> |X| >= 5.62 m!)
        cx_a, cx_b = px - 0.28, px + 0.28
        for cx_c in (cx_a, cx_b):
            for cz_c in (-z_truss_h, +z_truss_h):
                add_strut_g(bm, (cx_c, y_pier_top, cz_c), (cx_c, y_truss_top + 0.08, cz_c), 0.048, 4, UV_SIGN_GALV_STEEL, M_STL, cap_ends=True)

        # Tower lattice horizontal battens & diagonal bracing (4 bays from Y = 1.32 -> 6.18 m!)
        tower_ys = [1.32, 2.54, 3.76, 4.98, y_truss_bot, y_truss_top]
        for yi in range(len(tower_ys)):
            yt = tower_ys[yi]
            # Front/rear & side horizontal battens
            add_strut_g(bm, (cx_a, yt, +z_truss_h), (cx_b, yt, +z_truss_h), 0.026, 4, UV_SIGN_GALV_STEEL, M_STL)
            add_strut_g(bm, (cx_a, yt, -z_truss_h), (cx_b, yt, -z_truss_h), 0.026, 4, UV_SIGN_GALV_STEEL, M_STL)
            add_strut_g(bm, (cx_a, yt, -z_truss_h), (cx_a, yt, +z_truss_h), 0.026, 4, UV_SIGN_GALV_STEEL, M_STL)
            add_strut_g(bm, (cx_b, yt, -z_truss_h), (cx_b, yt, +z_truss_h), 0.026, 4, UV_SIGN_GALV_STEEL, M_STL)
            if yi < len(tower_ys) - 1:
                yn = tower_ys[yi + 1]
                # Alternating diagonals on front (+Z) & rear (-Z) faces
                if yi % 2 == 0:
                    add_strut_g(bm, (cx_a, yt, +z_truss_h), (cx_b, yn, +z_truss_h), 0.022, 4, UV_SIGN_GALV_STEEL, M_STL)
                    add_strut_g(bm, (cx_b, yt, -z_truss_h), (cx_a, yn, -z_truss_h), 0.022, 4, UV_SIGN_GALV_STEEL, M_STL)
                else:
                    add_strut_g(bm, (cx_b, yt, +z_truss_h), (cx_a, yn, +z_truss_h), 0.022, 4, UV_SIGN_GALV_STEEL, M_STL)
                    add_strut_g(bm, (cx_a, yt, -z_truss_h), (cx_b, yn, -z_truss_h), 0.022, 4, UV_SIGN_GALV_STEEL, M_STL)

        # Solid Dark Weathered Concrete Base Pedestal (Y = -0.75..+0.08 m, bonded seamlessly to pier front!)
        # + Crash-Cushion Barrel Cluster seated solidly on pedestal (|X_in| = 5.78 m >= 5.35 m -> ZERO clearance intrusion!)
        bx_c = side * 6.20
        add_box_g(
            bm, (bx_c, 0.5 * (y_root + 0.06), +1.20), (0.84, 0.06 - y_root, 0.80),
            UV_GABION_CONC_CLEAN, M_CONC, skip_bottom=True,
        )
        add_cyl_g(
            bm, (bx_c, 0.50, +1.20), 0.27, 0.26, 0.88,
            axis_g="Y", segs=8, mat_idx=M_SIGN, uv_box=UV_SIGN_RW_STRIPES, cap_bot=False, cap_top=True,
        )

    # 2. Overhead Galvanized Space-Frame Box Truss Span (X = -6.26..+6.26 m, Y = 6.18..7.28 m)
    for yt in (y_truss_bot, y_truss_top):
        for zc in (-z_truss_h, +z_truss_h):
            add_strut_g(bm, (-6.26, yt, zc), (+6.26, yt, zc), 0.046, 4, UV_SIGN_GALV_STEEL, M_STL, cap_ends=True)

    n_span = 6
    span_xs = [-5.67 + (11.34 * i / float(n_span)) for i in range(n_span + 1)]
    for i in range(len(span_xs)):
        xs = span_xs[i]
        # Vertical posts & top/bottom crossbars
        add_strut_g(bm, (xs, y_truss_bot, +z_truss_h), (xs, y_truss_top, +z_truss_h), 0.026, 4, UV_SIGN_GALV_STEEL, M_STL)
        add_strut_g(bm, (xs, y_truss_bot, -z_truss_h), (xs, y_truss_top, -z_truss_h), 0.026, 4, UV_SIGN_GALV_STEEL, M_STL)
        add_strut_g(bm, (xs, y_truss_bot, -z_truss_h), (xs, y_truss_bot, +z_truss_h), 0.024, 4, UV_SIGN_GALV_STEEL, M_STL)
        add_strut_g(bm, (xs, y_truss_top, -z_truss_h), (xs, y_truss_top, +z_truss_h), 0.024, 4, UV_SIGN_GALV_STEEL, M_STL)
        if i < len(span_xs) - 1:
            xn = span_xs[i + 1]
            # Warren diagonal web bracing on front, rear & top planes
            if i % 2 == 0:
                add_strut_g(bm, (xs, y_truss_bot, +z_truss_h), (xn, y_truss_top, +z_truss_h), 0.022, 4, UV_SIGN_GALV_STEEL, M_STL)
                add_strut_g(bm, (xs, y_truss_bot, -z_truss_h), (xn, y_truss_top, -z_truss_h), 0.022, 4, UV_SIGN_GALV_STEEL, M_STL)
                add_strut_g(bm, (xs, y_truss_top, -z_truss_h), (xn, y_truss_top, +z_truss_h), 0.020, 4, UV_SIGN_GALV_STEEL, M_STL)
            else:
                add_strut_g(bm, (xs, y_truss_top, +z_truss_h), (xn, y_truss_bot, +z_truss_h), 0.022, 4, UV_SIGN_GALV_STEEL, M_STL)
                add_strut_g(bm, (xs, y_truss_top, -z_truss_h), (xn, y_truss_bot, -z_truss_h), 0.022, 4, UV_SIGN_GALV_STEEL, M_STL)
                add_strut_g(bm, (xs, y_truss_top, +z_truss_h), (xn, y_truss_top, -z_truss_h), 0.020, 4, UV_SIGN_GALV_STEEL, M_STL)

    # 3. Bold Beveled Overhead QCVN Blue & Red-White Checkered Escape Ramp Sign + Flanking Pass Entry Banner!
    #    Strictly mounted at Y_bot = 6.10 m >= 6.05 m!
    #    Center Hero Board (X = -1.90..+1.90, W=3.80m x H=1.34m, Y = 6.10..7.44 m, Z = +0.40..+0.50 m):
    #    "DUONG LANH NAN / BAI KIEM TRA PHANH KHAN CAP" facing +Z, galvanized steel back on -Z!
    add_box_g(
        bm, (0.0, 6.77, +0.45), (3.80, 1.32, 0.09),
        uv_front=UV_SIGN_ESCAPE_RAMP, mat_idx=M_SIGN,
        uv_back=UV_SIGN_GALV_STEEL, mat_back=M_STL,
        uv_side=UV_SIGN_GALV_STEEL, mat_side=M_STL,
        uv_top=UV_SIGN_GALV_STEEL, mat_top=M_STL,
        uv_bottom=UV_SIGN_GALV_STEEL, mat_bottom=M_STL,
    )
    # Beveled galvanized steel sign perimeter frame (Y_min = 6.08 m >= 6.05 m!)
    add_box_g(bm, (0.0, 7.455, +0.46), (3.92, 0.055, 0.12), UV_SIGN_GALV_STEEL, M_STL)
    add_box_g(bm, (0.0, 6.095, +0.46), (3.92, 0.055, 0.12), UV_SIGN_GALV_STEEL, M_STL)
    add_box_g(bm, (-1.93, 6.775, +0.46), (0.06, 1.31, 0.12), UV_SIGN_GALV_STEEL, M_STL)
    add_box_g(bm, (+1.93, 6.775, +0.46), (0.06, 1.31, 0.12), UV_SIGN_GALV_STEEL, M_STL)

    # Flanking Left Overhead Panel (X = -3.65 m, W = 2.68 m x H = 1.24 m, exact 2.16:1 aspect, Y = 6.14..7.38 m):
    # QCVN Green "DEO CHUOI - QL.20 / DA HUOAI - LAM DONG | DOC 10% / DI SO THAP - CAM VUOT TREN DEO"
    add_box_g(
        bm, (-3.65, 6.76, +0.44), (2.68, 1.24, 0.08),
        uv_front=UV_SIGN_PASS_ENTRY, mat_idx=M_SIGN,
        uv_back=UV_SIGN_GALV_STEEL, mat_back=M_STL,
        uv_side=UV_SIGN_GALV_STEEL, mat_side=M_STL,
        uv_top=UV_SIGN_GALV_STEEL, mat_top=M_STL,
        uv_bottom=UV_SIGN_GALV_STEEL, mat_bottom=M_STL,
    )

    # Flanking Right Overhead Panel (X = +3.65 m, Y = 6.14..7.38 m):
    # Twin bold QCVN "10%" Steep Slope Triangle + "Winding S-Curve" Triangle on galvanized backing rail!
    add_box_g(bm, (+3.65, 6.74, +0.40), (2.55, 0.10, 0.06), UV_SIGN_GALV_STEEL, M_STL)
    _add_triangle_sign_plate_g(bm, +3.02, 6.22, +0.48, base_w=1.18, height_m=1.06, thick=0.045, uv_tri=UV_TRI_SLOPE_10, mat_face=M_SIGN, mat_back=M_STL)
    _add_triangle_sign_plate_g(bm, +4.28, 6.22, +0.48, base_w=1.18, height_m=1.06, thick=0.045, uv_tri=UV_TRI_SCURVE, mat_face=M_SIGN, mat_back=M_STL)

    bm.normal_update()
    obj = bm_to_object("Hero_DeoChuoi_EscapeRampPortal", bm, mats, smooth=False)
    bev = tku.apply_bevel_weighted_normals(
        obj, width_m=0.018, angle_limit_deg=36.0,
        only_materials={"mat_escape_portal_concrete"},
        min_edge_len_m=0.30, max_edge_count=32,
    )
    ao = tku.bake_vertex_ao_and_dirt(obj, dirt_height_m=1.10, dirt_min=0.58, ao_samples=16, ao_dist_m=2.00, ao_strength=0.40)

    # MECHANICAL DRIVE-THROUGH CLEARANCE SELF-ASSERTION:
    # Interior clear width >= 10.20 m (|X| < 5.35 m) AND clear vertical underside >= 6.05 m!
    min_over_y = 99.0
    min_pier_x = 99.0
    for v in obj.data.vertices:
        gx, gy, gz = v.co.x, v.co.z, -v.co.y
        if abs(gx) < 5.35 and gy < 6.05:
            raise AssertionError(f"Escape Ramp Portal clearance violation at ({gx:.3f}, {gy:.3f}, {gz:.3f})!")
        if abs(gx) < 5.10:
            min_over_y = min(min_over_y, gy)
        if 0.0 <= gy < 6.00:
            min_pier_x = min(min_pier_x, abs(gx))
    assert min_pier_x >= 5.35, f"Pier inner X={min_pier_x:.3f} < 5.35m"
    assert min_over_y >= 6.05, f"Overhead underside Y={min_over_y:.3f} < 6.05m"

    out_path = os.path.join(HEROES_DIR, "hero_deochuoi_escape_ramp_portal.glb")
    res = tku.export_toe3_glb([obj], out_path, tex_uri_map=TEX_URI_MAP_S20)
    patch_glb_materials(
        out_path,
        {
            "mat_escape_portal_signs": {
                "baseColorFactor": [0.74, 0.74, 0.73, 1.0],
                "roughnessFactor": 0.46,
                "metallicFactor": 0.06,
            },
            "mat_escape_portal_galv_steel": {
                "baseColorFactor": [0.78, 0.80, 0.82, 1.0],
                "roughnessFactor": 0.50,
                "metallicFactor": 0.38,
            },
            "mat_escape_portal_concrete": {
                "baseColorFactor": [0.82, 0.81, 0.78, 1.0],
                "roughnessFactor": 0.86,
                "normalScale": 0.38,
            },
        },
    )
    res["bytes"] = os.path.getsize(out_path)
    res["bevel"] = bev
    res["ao"] = ao
    res["clearance"] = {"clear_w_m": round(2.0 * min_pier_x, 3), "clear_h_m": round(min_over_y, 3)}
    assert 900 <= res["tris"] <= 1500, f"hero_deochuoi_escape_ramp_portal tris={res['tris']} outside [900..1500]"
    assert res["color_0_luma"]["span"] >= 0.10 and res["color_0_luma"]["min"] <= 0.75, f"Escape portal AO weak: {res['color_0_luma']}"
    print(
        f"  [ESCAPE_PRTL] tris={res['tris']} (900..1500) | bev={bev} | AO={ao} | "
        f"CLEAR=PASS (W={2.0*min_pier_x:.2f}m>=10.20m, H={min_over_y:.2f}m>=6.05m)"
    )
    return res


# ===========================================================================
# MATHEMATICAL GLTF BACKFACE-CULLING, NORMAL SCALE, URI & OUTWARD WINDING AUDIT
# ===========================================================================
def audit_stage20_glbs(results: list) -> None:
    """Verify binary GLBs for external URIs, normalTexture.scale, outward glass/soffit normals & Rev 6.2 rules."""
    print("\n=== STAGE-20 BINARY GLB, NORMAL_SCALE & OUTWARD WINDING AUDIT ===")
    for r in results:
        fp = r["path"]
        fname = os.path.basename(fp)
        with open(fp, "rb") as f:
            data = f.read()
        jl, _ = struct.unpack_from("<I4s", data, 12)
        gltf = json.loads(data[20:20 + jl].decode("utf-8"))
        bo = 20 + jl
        bl, _ = struct.unpack_from("<I4s", data, bo)
        bin_data = data[bo + 8:bo + 8 + bl]

        # 1. External ../textures/ URIs only
        for im in gltf.get("images", []):
            assert "bufferView" not in im, f"Embedded bufferView in {fname}"
            uri = im.get("uri", "")
            assert uri.startswith("../textures/"), f"Bad URI '{uri}' in {fname}"
            resolved = os.path.normpath(os.path.join(os.path.dirname(fp), uri))
            assert os.path.isfile(resolved), f"Missing texture {resolved} referenced by {fname}"

        # 2. Material Rev 6.2 / Rev 6.4 checks
        is_fol = fname.startswith("foliage_")
        mats = gltf.get("materials", [])
        for m in mats:
            mn = m.get("name", "")
            ml = mn.lower()
            pbr = m.get("pbrMetallicRoughness", {})
            bcf = pbr.get("baseColorFactor", [1, 1, 1, 1])
            has_tex = "baseColorTexture" in pbr
            is_glass = any(tok in ml for tok in ("glass", "window", "glaze"))
            if has_tex:
                assert max(bcf[:3]) <= 0.86, f"{fname} '{mn}' baseColorFactor {bcf[:3]} > 0.86"
            else:
                assert max(bcf[:3]) <= 0.70, f"{fname} '{mn}' untextured baseColorFactor {bcf[:3]} > 0.70"
            if is_glass:
                assert float(pbr.get("roughnessFactor", 1.0)) <= 0.12, f"{fname} '{mn}' glass roughness > 0.12"
            elif "metallicRoughnessTexture" not in pbr:
                assert float(pbr.get("roughnessFactor", 1.0)) >= 0.45, f"{fname} '{mn}' matte roughness < 0.45"
            if "normalTexture" in m:
                ns = float(m["normalTexture"].get("scale", 1.0))
                cap = 0.60 if any(k in ml for k in ("granite", "gabion", "stone", "bark")) else 0.45
                assert ns <= cap + 1e-5, f"{fname} '{mn}' normalScale={ns} > {cap}"
            if not is_fol:
                assert not m.get("doubleSided", False), f"Opaque {fname} '{mn}' has doubleSided=true"

        # 3. Winding check on glass & sealed soffits
        if not is_fol:
            soffit_dn, roof_up, glass_ok = 0, 0, 0
            for mesh in gltf.get("meshes", []):
                for prim in mesh.get("primitives", []):
                    mn = mats[prim["material"]].get("name", "") if "material" in prim else ""
                    p_acc = gltf["accessors"][prim["attributes"]["POSITION"]]
                    p_bv = gltf["bufferViews"][p_acc["bufferView"]]
                    p_off = p_bv.get("byteOffset", 0) + p_acc.get("byteOffset", 0)
                    p_str = p_bv.get("byteStride", 12)
                    pts = [Vector(struct.unpack_from("<fff", bin_data, p_off + i * p_str)) for i in range(p_acc["count"])]
                    if "indices" in prim:
                        i_acc = gltf["accessors"][prim["indices"]]
                        i_bv = gltf["bufferViews"][i_acc["bufferView"]]
                        i_off = i_bv.get("byteOffset", 0) + i_acc.get("byteOffset", 0)
                        ct = i_acc["componentType"]
                        fmt, sz = ("H", 2) if ct == 5123 else (("I", 4) if ct == 5125 else ("B", 1))
                        idxs = [struct.unpack_from("<" + fmt, bin_data, i_off + k * sz)[0] for k in range(i_acc["count"])]
                    else:
                        idxs = list(range(len(pts)))
                    for k in range(0, len(idxs), 3):
                        v0, v1, v2 = pts[idxs[k]], pts[idxs[k + 1]], pts[idxs[k + 2]]
                        nr = (v1 - v0).cross(v2 - v0)
                        if nr.length < 1e-6:
                            continue
                        n = nr.normalized()
                        cen = (v0 + v1 + v2) / 3.0
                        if "glass" in mn:
                            if fname == "prop_vn_pass_convex_mirror.glb":
                                assert n.z > 0.35, f"Convex mirror glass normal inverted: {n}"
                            glass_ok += 1
                        if fname == "hero_deochuoi_summit_viewpoint.glb" and cen.y >= 4.00 and abs(n.y) > 0.45:
                            if n.y > 0.0:
                                roof_up += 1
                            else:
                                soffit_dn += 1
            if fname == "hero_deochuoi_summit_viewpoint.glb":
                assert soffit_dn >= 8, f"Summit Viewpoint missing sealed underside soffits (up={roof_up}, dn={soffit_dn})"
            print(f"  [AUDIT PASS] {fname:42s} | mats={len(mats)} | glass_tris={glass_ok:3d} | roof_up={roof_up:2d} soffit_dn={soffit_dn:2d}")
        else:
            print(f"  [AUDIT PASS] {fname:42s} | mats={len(mats)} | FOLIAGE MASK+doubleSided=true")


# ===========================================================================
# CYCLES BACKFACE-CULLED QA RENDERER (STRICTLY INTO _staging/blender_qa/seg04_km03/)
# ===========================================================================
def _setup_cycles_scene(scene, width: int, height: int, samples: int = 24, cyan_sky: bool = False):
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = int(samples)
    scene.cycles.use_denoising = True
    scene.cycles.max_bounces = 4
    scene.cycles.diffuse_bounces = 2
    scene.cycles.glossy_bounces = 2
    scene.cycles.transparent_max_bounces = 12
    scene.render.resolution_x = int(width)
    scene.render.resolution_y = int(height)
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    scene.view_settings.view_transform = "AgX"
    scene.view_settings.exposure = 0.0

    if scene.world is None:
        scene.world = bpy.data.worlds.new("QA_World")
    w = scene.world
    if w.node_tree is None:
        w.use_nodes = True
    wnt = w.node_tree
    wnt.nodes.clear()
    w_out = wnt.nodes.new("ShaderNodeOutputWorld")
    w_bg = wnt.nodes.new("ShaderNodeBackground")
    if cyan_sky:
        w_bg.inputs["Color"].default_value = (0.04, 0.88, 0.96, 1.0)
        w_bg.inputs["Strength"].default_value = 1.15
    else:
        w_sky = wnt.nodes.new("ShaderNodeTexSky")
        for stype in ("MULTIPLE_SCATTERING", "SINGLE_SCATTERING", "HOSEK_WILKIE", "NISHITA"):
            try:
                w_sky.sky_type = stype
                break
            except Exception:
                continue
        if hasattr(w_sky, "sun_disc"):
            w_sky.sun_disc = False
        if hasattr(w_sky, "sun_elevation"):
            w_sky.sun_elevation = math.radians(42.0)
        if hasattr(w_sky, "sun_rotation"):
            w_sky.sun_rotation = math.radians(28.0)
        w_bg.inputs["Strength"].default_value = 0.65
        wnt.links.new(w_sky.outputs["Color"], w_bg.inputs["Color"])
    wnt.links.new(w_bg.outputs["Background"], w_out.inputs["Surface"])


def _apply_godot_shader_emulation_in_cycles(enable_backface_cull: bool = True, foliage_cutoff: float = 0.35):
    """Emulate Godot Forward Mobile single-sided backface culling on opaque meshes + MASK alphaCutoff on foliage."""
    for mat in bpy.data.materials:
        if mat.node_tree is None:
            continue
        nt_m = mat.node_tree
        bsdf = next((n for n in nt_m.nodes if n.type == "BSDF_PRINCIPLED"), None)
        out_n = next((n for n in nt_m.nodes if n.type == "OUTPUT_MATERIAL"), None)
        if bsdf is None or out_n is None:
            continue
        is_fol = ("leaves_mask" in mat.name) or (not mat.use_backface_culling)
        if is_fol and bsdf.inputs["Alpha"].is_linked:
            src_a = bsdf.inputs["Alpha"].links[0].from_socket
            for lk in list(bsdf.inputs["Alpha"].links):
                nt_m.links.remove(lk)
            gt = nt_m.nodes.new("ShaderNodeMath")
            gt.operation = "GREATER_THAN"
            gt.inputs[1].default_value = float(foliage_cutoff)
            nt_m.links.new(src_a, gt.inputs[0])
            nt_m.links.new(gt.outputs["Value"], bsdf.inputs["Alpha"])
            if "Specular IOR Level" in bsdf.inputs:
                bsdf.inputs["Specular IOR Level"].default_value = 0.14
        elif enable_backface_cull and out_n.inputs["Surface"].is_linked:
            src_s = out_n.inputs["Surface"].links[0].from_socket
            for lk in list(out_n.inputs["Surface"].links):
                nt_m.links.remove(lk)
            geom_n = nt_m.nodes.new("ShaderNodeNewGeometry")
            trans_n = nt_m.nodes.new("ShaderNodeBsdfTransparent")
            mix_n = nt_m.nodes.new("ShaderNodeMixShader")
            nt_m.links.new(geom_n.outputs["Backfacing"], mix_n.inputs["Fac"])
            nt_m.links.new(src_s, mix_n.inputs[1])
            nt_m.links.new(trans_n.outputs["BSDF"], mix_n.inputs[2])
            nt_m.links.new(mix_n.outputs["Shader"], out_n.inputs["Surface"])


def _render_grid_sheet(entries: list, cols: int, rows: int, tile_w: int, tile_h: int, out_png: str):
    canvas = np.zeros((rows * tile_h, cols * tile_w, 4), dtype=np.float32)
    tmp_dir = tempfile.mkdtemp(prefix="bsvn_s20_qa_")
    try:
        for idx, ent in enumerate(entries):
            tku.clear_blender_scene()
            scene = bpy.context.scene
            _setup_cycles_scene(scene, tile_w, tile_h, samples=ent.get("samples", 24), cyan_sky=ent.get("cyan_sky", False))

            # Support single GLB or multi-GLB staged composition per tile
            items = ent.get("items") or [{"path": ent["path"], "loc_g": (0.0, 0.0, 0.0), "yaw_deg": 0.0}]
            for it in items:
                before = set(bpy.data.objects)
                bpy.ops.import_scene.gltf(filepath=it["path"])
                new_objs = [o for o in bpy.data.objects if o not in before]
                loc_b = tku.g2b(*it.get("loc_g", (0.0, 0.0, 0.0)))
                yaw_r = math.radians(float(it.get("yaw_deg", 0.0)))
                for o in new_objs:
                    if o.parent is None:
                        o.location += loc_b
                        o.rotation_euler.z += yaw_r

            _apply_godot_shader_emulation_in_cycles(enable_backface_cull=True, foliage_cutoff=0.35)

            bpy.ops.mesh.primitive_plane_add(size=180.0, location=(0.0, 0.0, float(ent.get("floor_y", -0.002))))
            floor = bpy.context.active_object
            fmat = bpy.data.materials.new("QA_Floor")
            if fmat.node_tree is None:
                fmat.use_nodes = True
            fbsdf = fmat.node_tree.nodes.get("Principled BSDF")
            gc = ent.get("ground", (0.18, 0.17, 0.15))
            fbsdf.inputs["Base Color"].default_value = (gc[0], gc[1], gc[2], 1.0)
            fbsdf.inputs["Roughness"].default_value = 0.88
            floor.data.materials.append(fmat)

            sun_d = bpy.data.lights.new("QA_Sun", type="SUN")
            sun_d.energy = 3.6
            sun_d.angle = math.radians(1.6)
            sun_d.color = (1.0, 0.96, 0.90)
            sun_o = bpy.data.objects.new("QA_Sun", sun_d)
            bpy.context.collection.objects.link(sun_o)
            sr = ent.get("sun_rot", (42.0, 14.0, -32.0))
            sun_o.rotation_euler = Euler((math.radians(sr[0]), math.radians(sr[1]), math.radians(sr[2])), "XYZ")

            cam_d = bpy.data.cameras.new("QA_Cam")
            cam_d.lens = float(ent.get("lens", 38.0))
            cam_o = bpy.data.objects.new("QA_Cam", cam_d)
            bpy.context.collection.objects.link(cam_o)
            scene.camera = cam_o

            cam_pos = tku.g2b(*ent["cam_g"])
            target = tku.g2b(*ent["tgt_g"])
            cam_o.location = cam_pos
            cam_o.rotation_euler = (target - cam_pos).to_track_quat("-Z", "Y").to_euler()

            tile_fp = os.path.join(tmp_dir, f"tile_{idx}.png")
            scene.render.filepath = tile_fp
            bpy.ops.render.render(write_still=True)

            img = bpy.data.images.load(tile_fp)
            px = np.array(img.pixels[:], dtype=np.float32).reshape((tile_h, tile_w, 4))
            r_idx = idx // cols
            c_idx = idx % cols
            y0 = (rows - 1 - r_idx) * tile_h
            x0 = c_idx * tile_w
            canvas[y0:y0 + tile_h, x0:x0 + tile_w, :] = px
            bpy.data.images.remove(img)

        for r in range(1, rows):
            canvas[r * tile_h - 2:r * tile_h + 2, :, :3] = 0.08
        for c in range(1, cols):
            canvas[:, c * tile_w - 2:c * tile_w + 2, :3] = 0.08

        os.makedirs(os.path.dirname(out_png), exist_ok=True)
        out_img = bpy.data.images.new("QA_S20_Sheet", width=cols * tile_w, height=rows * tile_h, alpha=True)
        out_img.pixels.foreach_set(canvas.ravel())
        out_img.filepath_raw = out_png
        out_img.file_format = "PNG"
        out_img.save()
        bpy.data.images.remove(out_img)
        print(f"[QA SHEET] Saved {cols*tile_w}x{rows*tile_h} Cycles sheet -> {out_png}")
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)


def render_all_qa_sheets(only_round2: bool = False) -> None:
    p_cliff   = os.path.join(BUILDINGS_DIR, "kit_vn_pass_rock_cut_cliff.glb")
    p_gabion  = os.path.join(BUILDINGS_DIR, "kit_vn_pass_gabion_retaining_wall.glb")
    p_mirror  = os.path.join(PROPS_DIR,     "prop_vn_pass_convex_mirror.glb")
    p_chev    = os.path.join(PROPS_DIR,     "prop_vn_pass_chevron_sign.glb")
    p_chev_l  = os.path.join(PROPS_DIR,     "prop_vn_pass_chevron_sign_left.glb")
    p_slope   = os.path.join(PROPS_DIR,     "prop_vn_pass_slope_sign_set.glb")
    p_banana  = os.path.join(FOLIAGE_DIR,   "foliage_vn_wild_banana_slope_clump.glb")
    p_summit  = os.path.join(HEROES_DIR,    "hero_deochuoi_summit_viewpoint.glb")
    p_portal  = os.path.join(HEROES_DIR,    "hero_deochuoi_escape_ramp_portal.glb")

    # Sheet 3 (2x2 = 1920x1080): Dedicated Round-2 Surgical Fix Verification Sheet!
    # Shows LEFT vs RIGHT chevrons front-on, full -0.85m grounded slope sign plinths + raised Y>=1.94m discs,
    # and full -0.75m deep-skirted escape ramp portal pier + crash-barrel concrete pedestals!
    r2_entries = [
        # TL: RIGHT (>>>) vs LEFT (<<<) Chevron signs side-by-side from +Z driver approach!
        {
            "items": [
                {"path": p_chev,   "loc_g": (-1.05, 0.0, 0.0), "yaw_deg": 0.0},
                {"path": p_chev_l, "loc_g": (+1.05, 0.0, 0.0), "yaw_deg": 0.0},
            ],
            "cam_g": (0.0, 1.48, 4.35), "tgt_g": (0.0, 1.38, 0.0),
            "lens": 38.0, "ground": (0.17, 0.17, 0.16), "samples": 28, "cyan_sky": True,
        },
        # TR: Slope Sign Set with floor lowered to Y=-0.855m exposing full deep concrete plinths & raised Y>=1.94m discs!
        {
            "path": p_slope, "cam_g": (1.85, 1.35, 5.40), "tgt_g": (0.0, 1.42, 0.0),
            "lens": 34.0, "ground": (0.16, 0.15, 0.13), "samples": 28, "cyan_sky": False, "floor_y": -0.855,
        },
        # BL: Escape Ramp Portal Pier & Crash-Barrel Base close-up with floor at Y=-0.755m verifying -0.75m concrete pedestals!
        {
            "path": p_portal, "cam_g": (3.20, 0.45, 4.20), "tgt_g": (6.05, 0.25, 0.55),
            "lens": 36.0, "ground": (0.15, 0.15, 0.14), "samples": 28, "cyan_sky": False, "floor_y": -0.755,
        },
        # BR: Road-level (Y=0.00m) driver-eye composition of Escape Portal + Raised Slope Set + LEFT Chevron!
        {
            "items": [
                {"path": p_portal, "loc_g": (0.0, 0.0, 0.0),    "yaw_deg": 0.0},
                {"path": p_slope,  "loc_g": (-3.6, 0.0, +4.2),  "yaw_deg": 8.0},
                {"path": p_chev_l, "loc_g": (+3.6, 0.0, +4.2),  "yaw_deg": -8.0},
            ],
            "cam_g": (0.0, 2.25, 14.2), "tgt_g": (0.0, 3.60, 1.0),
            "lens": 32.0, "ground": (0.14, 0.14, 0.15), "samples": 28, "cyan_sky": True,
        },
    ]
    _render_grid_sheet(r2_entries, cols=2, rows=2, tile_w=960, tile_h=540, out_png=QA_ROUND2_SHEET)

    if only_round2:
        return

    # Sheet 1 (4x2 = 1920x1080): All 8 primary Stage-20 Mountain-Pass GLBs in crisp oblique sunlight!
    kit_entries = [
        {"path": p_cliff,  "cam_g": (13.5, 6.2, 20.5),  "tgt_g": (0.0, 4.4, 0.0),  "lens": 36.0, "ground": (0.19, 0.16, 0.12)},
        {"path": p_gabion, "cam_g": (11.5, 3.6, 14.5),  "tgt_g": (0.0, 2.0, 0.0),  "lens": 36.0, "ground": (0.16, 0.16, 0.15)},
        {"path": p_mirror, "cam_g": (1.6, 2.35, 3.8),   "tgt_g": (0.0, 1.85, 0.1), "lens": 38.0, "ground": (0.17, 0.17, 0.16)},
        {"path": p_chev_l, "cam_g": (1.5, 1.65, 3.5),   "tgt_g": (0.0, 1.25, 0.0), "lens": 38.0, "ground": (0.17, 0.17, 0.16)},
        {"path": p_slope,  "cam_g": (2.2, 2.20, 5.6),   "tgt_g": (0.0, 1.85, 0.0), "lens": 36.0, "ground": (0.17, 0.17, 0.16)},
        {"path": p_banana, "cam_g": (5.2, 2.80, 6.8),   "tgt_g": (0.0, 1.75, 0.0), "lens": 36.0, "ground": (0.20, 0.15, 0.10)},
        {"path": p_summit, "cam_g": (16.5, 5.5, 22.0),  "tgt_g": (0.5, 2.5, -1.0), "lens": 35.0, "ground": (0.16, 0.16, 0.15)},
        {"path": p_portal, "cam_g": (9.5, 4.0, 16.5),   "tgt_g": (0.0, 4.2, 0.0),  "lens": 36.0, "ground": (0.14, 0.14, 0.15)},
    ]
    _render_grid_sheet(kit_entries, cols=4, rows=2, tile_w=480, tile_h=540, out_png=QA_KIT_SHEET)

    # Sheet 2 (2x2 = 1920x1080): Upward backface-culled underside soffits (cyan sky!) + close-up sign legibility!
    detail_entries = [
        # TL: Summit Viewpoint low street-level upward look under porch soffit + cafe windows + timber sign + stele (CYAN SKY!)
        {
            "path": p_summit, "cam_g": (-7.8, 1.70, 9.2), "tgt_g": (1.8, 3.20, -1.0),
            "lens": 28.0, "ground": (0.16, 0.16, 0.15), "samples": 28, "cyan_sky": True,
        },
        # TR: Escape Ramp Portal driver-eye approach verifying crisp Vietnamese QCVN signs & wide clearance (CYAN SKY!)
        {
            "path": p_portal, "cam_g": (0.0, 2.55, 13.5), "tgt_g": (0.0, 5.85, 0.2),
            "lens": 34.0, "ground": (0.14, 0.14, 0.15), "samples": 28, "cyan_sky": True,
        },
        # BL: Close-up sign & mirror legibility trio (upward oblique checking orange visor underside + crisp QCVN text!)
        {
            "items": [
                {"path": p_mirror, "loc_g": (-2.05, 0.0, 0.0), "yaw_deg": 8.0},
                {"path": p_chev_l, "loc_g": (0.00, 0.0, 0.0),  "yaw_deg": 0.0},
                {"path": p_slope,  "loc_g": (+2.45, 0.0, 0.0), "yaw_deg": -8.0},
            ],
            "cam_g": (0.20, 1.75, 6.8), "tgt_g": (0.20, 2.15, 0.0),
            "lens": 36.0, "ground": (0.17, 0.17, 0.16), "samples": 28, "cyan_sky": True,
        },
        # BR: Summit Stele & Gabion/Cliff/Banana roadside mountain vignette close-up!
        {
            "items": [
                {"path": p_summit, "loc_g": (-8.80, 0.0, -0.5), "yaw_deg": 0.0},
                {"path": p_banana, "loc_g": (+4.50, 0.0, -1.8), "yaw_deg": 20.0},
            ],
            "cam_g": (1.20, 2.05, 6.4), "tgt_g": (0.45, 2.10, -1.2),
            "lens": 38.0, "ground": (0.17, 0.16, 0.15), "samples": 28, "cyan_sky": False,
        },
    ]
    _render_grid_sheet(detail_entries, cols=2, rows=2, tile_w=960, tile_h=540, out_png=QA_DETAIL_SHEET)


# ===========================================================================
# MAIN ENTRYPOINT
# ===========================================================================
def main() -> int:
    only_r2 = "--only-round2" in sys.argv
    if only_r2:
        print("=== BUILDING STAGE 20 ROUND-2 SURGICAL FIXES (3 GLBs: chevron_left, slope_sign_set, escape_ramp_portal) ===")
        results = [
            build_04b_pass_chevron_sign_left(),
            build_05_pass_slope_sign_set(),
            build_08_deochuoi_escape_ramp_portal(),
        ]
    else:
        print("=== BUILDING STAGE 20 (v0.2.24 BSVN-044 -- seg_04 Km 03 Deo Chuoi Mountain Pass Kit: 9 GLBs) ===")
        results = [
            build_01_pass_rock_cut_cliff(),
            build_02_pass_gabion_retaining_wall(),
            build_03_pass_convex_mirror(),
            build_04_pass_chevron_sign(),
            build_04b_pass_chevron_sign_left(),
            build_05_pass_slope_sign_set(),
            build_06_wild_banana_slope_clump(),
            build_07_deochuoi_summit_viewpoint(),
            build_08_deochuoi_escape_ramp_portal(),
        ]
    tku.clear_blender_scene()

    audit_stage20_glbs(results)

    tot_tris = sum(r["tris"] for r in results)
    tot_kb = sum(r["bytes"] for r in results) / 1024.0
    print(f"\n=== STAGE 20 SUMMARY: {len(results)} GLBs | Total Tris={tot_tris:,d} | Disk={tot_kb:.1f} KB ({tot_kb/1024:.2f} MB) ===")
    for r in results:
        ax, ay, az = r["aabb"]["x"], r["aabb"]["y"], r["aabb"]["z"]
        print(
            f"  {os.path.basename(r['path']):42s} | tris={r['tris']:4d} | {r['bytes']/1024:5.1f} KB | "
            f"W={ax[1]-ax[0]:5.2f} H={ay[1]-ay[0]:5.2f} D={az[1]-az[0]:5.2f} | "
            f"X={ax} Y={ay} Z={az} | COLOR_0={r['color_0_luma']}"
        )

    if "--skip-qa-render" not in sys.argv:
        render_all_qa_sheets(only_round2=only_r2)

    return 0


if __name__ == "__main__":
    sys.exit(main())
