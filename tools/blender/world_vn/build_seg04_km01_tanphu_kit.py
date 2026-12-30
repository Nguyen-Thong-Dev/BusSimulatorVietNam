#!/usr/bin/env python3
"""Stage 18 (v0.2.21 — seg_04_tanphu_madagui Km 01: Vuon Trai Cay Tan Phu, Ben Xe, Cho Tan Phu & Nga Ba Cat Tien)
Blender 5.3 Asset Kit Builder (6 GLBs, +0 new PBR textures — strictly reuses existing 70 World VN PBRs).

Authority: ADR-0008 Rev 6.1-6.5 & ADR-0006 (100% original IP, 0 real brands, 0 political/religious symbols).
Runs headless in Blender 5.3 CLI:
  "C:\\Program Files\\Blender Foundation\\Blender 5.3\\blender.exe" --background --python ^
      tools/blender/world_vn/build_seg04_km01_tanphu_kit.py

Deliverables (6 Stage-18 GLBs, external ../textures/ URIs, Rev 6.2/6.4/6.5 calibrated):
  1. assets/world_vn/foliage/tree_vn_orchard_durian_rambutan.glb (<= 480 tris, ~8.5x8.5x9.5m, y_min=-0.35m)
  2. assets/world_vn/foliage/forest_vn_orchard_grove_3t.glb      (<= 820 tris, ~17.0x10.0x10.5m, y_min=-0.40m)
  3. assets/world_vn/props/prop_vn_durian_fruit_stall.glb        (<= 950 tris, 6.4x4.2x3.2m, y_min=-0.30m)
  4. assets/world_vn/heroes/hero_tanphu_bus_station.glb          (<= 2,800 tris, 24.0x14.0x7.6m, clear Z in [+0.25..+6.15], Y>=6.0m)
  5. assets/world_vn/heroes/hero_tanphu_market_hall.glb          (<= 2,600 tris, 26.0x16.0x8.5m, y_min=-0.50m)
  6. assets/world_vn/heroes/hero_tanphu_cattien_gantry.glb       (<= 1,800 tris, 17.6x2.2x8.6m, clear |X|<7.6m, Y>=6.4m)

Plus 1920x1080 Cycles backface-culled QA sheets strictly in gitignored _staging/world_vn_qa/:
  _staging/world_vn_qa/seg04_km01_tanphu_kit_qa.png
  _staging/world_vn_qa/seg04_km01_backface_upward_qa.png
  _staging/world_vn_qa/seg04_km01_orchard_closeup_qa.png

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

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
if SCRIPT_DIR not in sys.path:
    sys.path.insert(0, SCRIPT_DIR)

import toe3_kit_utils as tku

HEROES_DIR = os.path.join(tku.WORLD_VN_DIR, "heroes")
FOLIAGE_DIR = tku.FOLIAGE_DIR
PROPS_DIR = os.path.join(tku.WORLD_VN_DIR, "props")

QA_KIT_SHEET = os.path.join(tku.QA_DIR, "seg04_km01_tanphu_kit_qa.png")
QA_BACKFACE_SHEET = os.path.join(tku.QA_DIR, "seg04_km01_backface_upward_qa.png")
QA_ORCHARD_SHEET = os.path.join(tku.QA_DIR, "seg04_km01_orchard_closeup_qa.png")

os.makedirs(HEROES_DIR, exist_ok=True)
os.makedirs(FOLIAGE_DIR, exist_ok=True)
os.makedirs(PROPS_DIR, exist_ok=True)
os.makedirs(tku.QA_DIR, exist_ok=True)


# ===========================================================================
# VERIFIED UV REGIONS (Blender UV Space: v=0 bottom, v=1 top) — +0 NEW PBRs!
# ===========================================================================
# 1. vn_foliage_atlas_rgba.png (1024x1024 RGBA)
UV_FOL_LEAF_A_TIGHT     = (0.0352, 0.5547, 0.4688, 0.9346)  # Upper-left dense tropical broadleaf spray
UV_FOL_LEAF_B_TIGHT     = (0.5654, 0.0352, 0.9453, 0.4688)  # Lower-right elongated durian/tropical leaf spray

# 2. vn_ql20_rubber_bark_albedo.jpg (512x512) + vn_ql20_rubber_bark_normal.png (512x512)
#    Top upper strip v in [0.80..0.98] gives natural lichen-mottled orchard bark without rubber tapping cuts!
UV_QL20_ORCHARD_BARK    = (0.03, 0.80, 0.97, 0.98)
UV_QL20_BAMBOO_WEAVE    = (0.02, 0.27, 0.48, 0.485)
UV_QL20_TIMBER_PLANKS   = (0.52, 0.27, 0.98, 0.485)
UV_QL20_TIMBER_POST     = (0.54, 0.30, 0.96, 0.365)
UV_QL20_CRATES_LEFT     = (0.01, 0.015, 0.50, 0.238)
UV_QL20_CRATES_RIGHT    = (0.50, 0.015, 0.99, 0.238)
UV_QL20_CRATE_RAMBUTAN  = (0.008, 0.02, 0.122, 0.165)
UV_QL20_CRATE_DURIAN    = (0.130, 0.02, 0.246, 0.165)
UV_QL20_CRATE_WDURIAN   = (0.254, 0.02, 0.370, 0.165)
UV_QL20_CRATE_BANANA    = (0.378, 0.02, 0.494, 0.165)
UV_QL20_CORD_DARK       = (0.015, 0.018, 0.060, 0.055)

# 3. vn_rev63_street_chaos_albedo.jpg (1024x1024) + normal (512x512)
UV_SC_RUST_TIN          = (0.012, 0.762, 0.238, 0.988)
UV_SC_BLUE_TIN          = (0.262, 0.762, 0.488, 0.988)
UV_SC_RED_TIN           = (0.512, 0.762, 0.738, 0.988)
UV_SC_AWNING_STR        = (0.762, 0.762, 0.988, 0.988)
UV_SC_SHUTTER           = (0.012, 0.512, 0.238, 0.738)
UV_SC_IRON_GATE         = (0.262, 0.512, 0.488, 0.738)
UV_SC_AC_FAN            = (0.506, 0.516, 0.630, 0.734)
UV_SC_LOUVER            = (0.642, 0.522, 0.736, 0.728)
UV_SC_INOX_TANK         = (0.762, 0.512, 0.988, 0.738)
UV_SC_STUCCO_OCHRE      = (0.012, 0.262, 0.238, 0.488)
UV_SC_STUCCO_SAGE       = (0.262, 0.262, 0.488, 0.488)
UV_SC_STUCCO_TERRA      = (0.512, 0.262, 0.738, 0.488)
UV_SC_TILE_DADO         = (0.762, 0.262, 0.988, 0.488)
UV_SC_SIGN_TEAL         = (0.012, 0.132, 0.238, 0.238)
UV_SC_SIGN_RED          = (0.012, 0.012, 0.238, 0.118)
UV_SC_CONC_GREY         = (0.385, 0.012, 0.488, 0.238)
UV_SC_BUMPER_YB         = (0.762, 0.012, 0.988, 0.118)

# 4. vn_materials_roof_albedo.jpg (1024x1024) + normal + orm
UV_ROOF_PLASTER         = (0.015, 0.515, 0.485, 0.985)
UV_ROOF_CLAY_TILE       = (0.515, 0.515, 0.985, 0.985)
UV_ROOF_GREEN_CORR      = (0.014, 0.014, 0.236, 0.486)
UV_ROOF_ZINC_CORR       = (0.264, 0.014, 0.486, 0.486)
UV_ROOF_OLIVE_CONC      = (0.515, 0.265, 0.985, 0.485)
UV_ROOF_DARK_STEEL      = (0.520, 0.020, 0.980, 0.230)

# 5. vn_km04_bridge_river_albedo.jpg (1024x1024) + normal + orm
UV_BR_MOSS_CONC         = (0.015, 0.515, 0.485, 0.985)
UV_BR_CLEAN_CONC        = (0.015, 0.650, 0.485, 0.985)
UV_BR_PLAZA_STONE       = (0.515, 0.515, 0.985, 0.985)
UV_BR_TEAL_CORR         = (0.015, 0.265, 0.485, 0.485)
UV_BR_DARK_STEEL        = (0.515, 0.265, 0.985, 0.485)
UV_BR_OCHRE_CONC        = (0.015, 0.025, 0.485, 0.230)

# 6. vn_bonnuoc_architectural_trim_albedo.jpg (512x512)
UV_TRIM_WHITE_CONC      = (0.010, 0.834, 0.990, 0.990)
UV_TRIM_NAVY_ALU        = (0.010, 0.510, 0.990, 0.742)
UV_TRIM_FLUTED_SILV     = (0.010, 0.264, 0.990, 0.476)
UV_TRIM_CREAM           = (0.010, 0.134, 0.990, 0.234)
UV_TRIM_REDWHITE_CURB   = (0.010, 0.055, 0.990, 0.125)
UV_TRIM_PLINTH          = (0.010, 0.004, 0.990, 0.048)

# 7. vn_bonnuoc_qcvn_signs_albedo.jpg (STRICTLY bottom-right riveted galvanized steel ONLY — 0 text!)
UV_QCVN_GALV_STEEL      = (0.520, 0.020, 0.980, 0.480)

TEX_URI_MAP_S18 = {
    "vn_foliage_atlas_rgba.png":                "../textures/vn_foliage_atlas_rgba.png",
    "vn_ql20_rubber_bark_albedo.jpg":           "../textures/vn_ql20_rubber_bark_albedo.jpg",
    "vn_ql20_rubber_bark_normal.png":           "../textures/vn_ql20_rubber_bark_normal.png",
    "vn_rev63_street_chaos_albedo.jpg":         "../textures/vn_rev63_street_chaos_albedo.jpg",
    "vn_rev63_street_chaos_normal.png":         "../textures/vn_rev63_street_chaos_normal.png",
    "vn_materials_roof_albedo.jpg":             "../textures/vn_materials_roof_albedo.jpg",
    "vn_materials_roof_normal.png":             "../textures/vn_materials_roof_normal.png",
    "vn_materials_roof_orm.png":                "../textures/vn_materials_roof_orm.png",
    "vn_km04_bridge_river_albedo.jpg":          "../textures/vn_km04_bridge_river_albedo.jpg",
    "vn_km04_bridge_river_normal.png":          "../textures/vn_km04_bridge_river_normal.png",
    "vn_km04_bridge_river_orm.png":             "../textures/vn_km04_bridge_river_orm.png",
    "vn_bonnuoc_architectural_trim_albedo.jpg": "../textures/vn_bonnuoc_architectural_trim_albedo.jpg",
    "vn_bonnuoc_qcvn_signs_albedo.jpg":         "../textures/vn_bonnuoc_qcvn_signs_albedo.jpg",
}


# ===========================================================================
# SHARED BMESH, MATERIAL & GLB CALIBRATION HELPERS (ADR-0008 REV 6.2/6.4/6.5)
# ===========================================================================

def make_untextured_mat(name: str, rgb_lin, roughness: float = 0.72, metallic: float = 0.0):
    """Create a Rev 6.2-compliant untextured PBR material (max linear <= 0.68, roughness >= 0.45)."""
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
    bsdf.inputs["Roughness"].default_value = max(0.45, float(roughness))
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
    mat_idx: int = 0,
    uv_back=None,
    uv_side=None,
    uv_top=None,
    uv_bottom=None,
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


def add_tiled_box_x(bm, center_g, size_g, n_bays_x: int, uv_front, mat_idx: int = 0, uv_back=None, uv_side=None, uv_top=None, uv_bottom=None, skip_bottom: bool = True):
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
            skip_left=(bi > 0), skip_right=(bi < nb - 1), skip_bottom=skip_bottom,
        )


def add_tiled_box_z(bm, center_g, size_g, n_bays_z: int, uv_side, mat_idx: int = 0, uv_top=None, uv_end=None, skip_bottom: bool = False):
    cx, cy, cz = center_g
    w, h, d = size_g
    nb = max(1, int(n_bays_z))
    bd = d / float(nb)
    z0 = cz - d * 0.5
    for bi in range(nb):
        add_box_g(
            bm, (cx, cy, z0 + (bi + 0.5) * bd), (w, h, bd),
            uv_front=uv_end or uv_side, mat_idx=mat_idx,
            uv_back=uv_end or uv_side, uv_side=uv_side, uv_top=uv_top or uv_side,
            skip_back=(bi > 0), skip_front=(bi < nb - 1), skip_bottom=skip_bottom,
        )


def add_cyl_g(
    bm, center_g, r_bot: float, r_top: float, height: float,
    axis_g: str = "Y", segs: int = 8, mat_idx: int = 0, uv_box=UV_BR_DARK_STEEL,
    cap_bot: bool = True, cap_top: bool = True,
):
    cx, cy, cz = center_g
    hh = height * 0.5
    ring0, ring1 = [], []
    for k in range(segs):
        a = 2.0 * math.pi * k / float(segs)
        ca, sa = math.cos(a), math.sin(a)
        if axis_g == "Y":
            p0 = (cx + r_bot * ca, cy - hh, cz - r_bot * sa)
            p1 = (cx + r_top * ca, cy + hh, cz - r_top * sa)
        elif axis_g == "X":
            p0 = (cx - hh, cy + r_bot * ca, cz + r_bot * sa)
            p1 = (cx + hh, cy + r_top * ca, cz + r_top * sa)
        else:
            p0 = (cx + r_bot * ca, cy + r_bot * sa, cz - hh)
            p1 = (cx + r_top * ca, cy + r_top * sa, cz + hh)
        ring0.append(bm.verts.new(tku.g2b(*p0)))
        ring1.append(bm.verts.new(tku.g2b(*p1)))
    u0, v0, u1, v1 = uv_box
    uv_layer = bm.loops.layers.uv.verify()
    for k in range(segs):
        kn = (k + 1) % segs
        tu0 = u0 + (u1 - u0) * (k / float(segs))
        tu1 = u0 + (u1 - u0) * ((k + 1) / float(segs))
        f = bm.faces.new((ring0[k], ring0[kn], ring1[kn], ring1[k]))
        f.material_index = mat_idx
        for lp, uv in zip(f.loops, ((tu0, v0), (tu1, v0), (tu1, v1), (tu0, v1))):
            lp[uv_layer].uv = uv
    um, vm = 0.5 * (u0 + u1), 0.5 * (v0 + v1)
    if cap_bot and r_bot > 1e-4:
        f = bm.faces.new(list(reversed(ring0)))
        f.material_index = mat_idx
        for lp in f.loops:
            lp[uv_layer].uv = (um, vm)
    if cap_top and r_top > 1e-4:
        f = bm.faces.new(ring1)
        f.material_index = mat_idx
        for lp in f.loops:
            lp[uv_layer].uv = (um, vm)


def add_ovoid_fruit_g(bm, center_g, rx: float, ry: float, rz: float, segs: int = 6, rings: int = 3, mat_idx: int = 0, uv_box=(0.0, 0.0, 1.0, 1.0)):
    """Compact faceted 3D tropical fruit ovoid (durian or rambutan cluster) with clean outward winding."""
    cx, cy, cz = center_g
    u0, v0, u1, v1 = uv_box
    um, vm = 0.5 * (u0 + u1), 0.5 * (v0 + v1)
    uv_layer = bm.loops.layers.uv.verify()

    v_bot = bm.verts.new(tku.g2b(cx, cy - ry, cz))
    v_top = bm.verts.new(tku.g2b(cx, cy + ry, cz))
    ring_vs = []
    for ri in range(1, rings):
        phi = -0.5 * math.pi + math.pi * (ri / float(rings))
        cp, sp = math.cos(phi), math.sin(phi)
        r_list = []
        for s in range(segs):
            a = 2.0 * math.pi * s / float(segs)
            px = cx + rx * cp * math.cos(a)
            py = cy + ry * sp
            pz = cz - rz * cp * math.sin(a)
            r_list.append(bm.verts.new(tku.g2b(px, py, pz)))
        ring_vs.append(r_list)

    # Bottom fan (outward downward)
    r_first = ring_vs[0]
    for s in range(segs):
        sn = (s + 1) % segs
        f = bm.faces.new((v_bot, r_first[sn], r_first[s]))
        f.material_index = mat_idx
        for lp in f.loops:
            lp[uv_layer].uv = (um, vm)
    # Middle bands (outward radial)
    for ri in range(len(ring_vs) - 1):
        ra, rb = ring_vs[ri], ring_vs[ri + 1]
        for s in range(segs):
            sn = (s + 1) % segs
            f = bm.faces.new((ra[s], ra[sn], rb[sn], rb[s]))
            f.material_index = mat_idx
            for lp in f.loops:
                lp[uv_layer].uv = (um, vm)
    # Top fan (outward upward)
    r_last = ring_vs[-1]
    for s in range(segs):
        sn = (s + 1) % segs
        f = bm.faces.new((r_last[s], r_last[sn], v_top))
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
    s2 = tan.cross(s1).normalized()  # Right-handed (s1, s2, tan) -> 100% outward radial normals!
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


def add_tapered_tube_g(bm, pts_g, radii, segs: int, uv_box, mat_idx: int = 0, cap_bot: bool = False, cap_top: bool = False):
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
        up2 = tan.cross(side).normalized()  # Right-handed (side, up2, tan) -> 100% outward bark normals!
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


def add_sloped_roof_z(bm, x0, x1, y_front, z_front, y_back, z_back, thick, uv_top, uv_bot, uv_edge, mat_top: int = 0, mat_bot: int = None, mat_edge: int = None, n_bays_x: int = 1):
    """Watertight double-shelled sloped roof slab pitching along Z (zero sky slivers under backface culling!)."""
    t = float(thick)
    nb = max(1, int(n_bays_x))
    bw = (x1 - x0) / float(nb)
    mb = mat_top if mat_bot is None else mat_bot
    me = mat_top if mat_edge is None else mat_edge
    for bi in range(nb):
        bx0 = x0 + bi * bw
        bx1 = bx0 + bw
        # Top (+Y normal)
        add_quad_g(bm, (bx0, y_front, z_front), (bx1, y_front, z_front), (bx1, y_back, z_back), (bx0, y_back, z_back), uv_top, mat_top)
        # Underside soffit (-Y normal)
        add_quad_g(bm, (bx0, y_back - t, z_back), (bx1, y_back - t, z_back), (bx1, y_front - t, z_front), (bx0, y_front - t, z_front), uv_bot, mb)
        # Front edge (+Z) & Back edge (-Z)
        add_quad_g(bm, (bx0, y_front - t, z_front), (bx1, y_front - t, z_front), (bx1, y_front, z_front), (bx0, y_front, z_front), uv_edge, me)
        add_quad_g(bm, (bx1, y_back - t, z_back), (bx0, y_back - t, z_back), (bx0, y_back, z_back), (bx1, y_back, z_back), uv_edge, me)
    # Left (-X) & Right (+X) end caps
    add_quad_g(bm, (x0, y_back - t, z_back), (x0, y_front - t, z_front), (x0, y_front, z_front), (x0, y_back, z_back), uv_edge, me)
    add_quad_g(bm, (x1, y_front - t, z_front), (x1, y_back - t, z_back), (x1, y_back, z_back), (x1, y_front, z_front), uv_edge, me)


def add_sloped_roof_x(bm, x_left, x_right, y_left, y_right, z0, z1, thick, uv_top, uv_bot, uv_edge, mat_top: int = 0, mat_bot: int = None, mat_edge: int = None, n_bays_z: int = 1):
    """Watertight double-shelled sloped roof slab pitching along X (subdivided along Z for crisp UVs)."""
    t = float(thick)
    nb = max(1, int(n_bays_z))
    bz = (z1 - z0) / float(nb)
    mb = mat_top if mat_bot is None else mat_bot
    me = mat_top if mat_edge is None else mat_edge
    for bi in range(nb):
        bz0 = z0 + bi * bz
        bz1 = bz0 + bz
        # Top (+Y normal)
        add_quad_g(bm, (x_left, y_left, bz1), (x_right, y_right, bz1), (x_right, y_right, bz0), (x_left, y_left, bz0), uv_top, mat_top)
        # Underside (-Y normal)
        add_quad_g(bm, (x_left, y_left - t, bz0), (x_right, y_right - t, bz0), (x_right, y_right - t, bz1), (x_left, y_left - t, bz1), uv_bot, mb)
        # Left (-X) & Right (+X) edge caps
        add_quad_g(bm, (x_left, y_left - t, bz0), (x_left, y_left - t, bz1), (x_left, y_left, bz1), (x_left, y_left, bz0), uv_edge, me)
        add_quad_g(bm, (x_right, y_right - t, bz1), (x_right, y_right - t, bz0), (x_right, y_right, bz0), (x_right, y_right, bz1), uv_edge, me)
    # Front (+Z) & Back (-Z) gable edge caps
    add_quad_g(bm, (x_left, y_left - t, z1), (x_right, y_right - t, z1), (x_right, y_right, z1), (x_left, y_left, z1), uv_edge, me)
    add_quad_g(bm, (x_right, y_right - t, z0), (x_left, y_left - t, z0), (x_left, y_left, z0), (x_right, y_right, z0), uv_edge, me)


def build_recessed_window_cutout_s18(
    bm,
    center_g,
    width_m: float,
    height_m: float,
    depth_m: float,
    facing: str,
    mat_wall_idx: int,
    mat_frame_idx: int,
    mat_glass_idx: int,
    uv_jamb,
    uv_frame,
    uv_sill,
    mullions: int = 1,
    frame_proud_m: float = 0.045,
    sill_overhang_m: float = 0.08,
    add_lintel_hood: bool = True,
):
    """100% outward-wound 3D recessed window cutout (14-16 cm depth) verified for Forward Mobile backface culling."""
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

    # 1. Four Recessed Opening Jambs strictly facing INTO the opening
    add_quad_g(bm, _pt(-hw, -hh, 0.0), _pt(-hw, -hh, -d), _pt(-hw, hh, -d), _pt(-hw, hh, 0.0), uv_jamb, mat_wall_idx)
    add_quad_g(bm, _pt(hw, -hh, -d), _pt(hw, -hh, 0.0), _pt(hw, hh, 0.0), _pt(hw, hh, -d), uv_jamb, mat_wall_idx)
    add_quad_g(bm, _pt(-hw, -hh, 0.0), _pt(hw, -hh, 0.0), _pt(hw, -hh, -d), _pt(-hw, -hh, -d), uv_jamb, mat_wall_idx)
    add_quad_g(bm, _pt(-hw, hh, -d), _pt(hw, hh, -d), _pt(hw, hh, 0.0), _pt(-hw, hh, 0.0), uv_jamb, mat_wall_idx)

    # 2. Recessed Sky-Reflective Glass Pane at n=-d facing strictly OUTWARD (+n)
    add_quad_g(bm, _pt(-hw, -hh, -d), _pt(hw, -hh, -d), _pt(hw, hh, -d), _pt(-hw, hh, -d), (0.0, 0.0, 1.0, 1.0), mat_glass_idx)

    # 3. Raised Perimeter Frame & Mullions
    ft = 0.048
    fp = float(frame_proud_m)
    _lbox(-hw, -hw + ft, -hh, hh, -d, -d + fp, uv_frame, mat_frame_idx)
    _lbox(hw - ft, hw, -hh, hh, -d, -d + fp, uv_frame, mat_frame_idx)
    _lbox(-hw + ft, hw - ft, hh - ft, hh, -d, -d + fp, uv_frame, mat_frame_idx)
    _lbox(-hw + ft, hw - ft, -hh, -hh + ft, -d, -d + fp, uv_frame, mat_frame_idx)
    for mi in range(int(mullions)):
        frac = (mi + 1) / float(int(mullions) + 1)
        mu = -hw + width_m * frac
        _lbox(mu - 0.022, mu + 0.022, -hh + ft, hh - ft, -d, -d + fp, uv_frame, mat_frame_idx)

    # 4. Projecting Concrete Sill & Optional Lintel Hood
    sh = 0.072
    so = float(sill_overhang_m)
    if so > 0.005:
        _lbox(-hw - 0.08, hw + 0.08, -hh - sh, -hh, -0.02, so, uv_sill, mat_wall_idx)
        if add_lintel_hood:
            _lbox(-hw - 0.08, hw + 0.08, hh, hh + sh, -0.02, so, uv_sill, mat_wall_idx)


def add_wall_with_openings_g(
    bm,
    origin_bl_g,
    width_m: float,
    height_m: float,
    facing: str,
    uv_wall,
    mat_wall_idx: int,
    openings: list,
    mat_jamb_idx: int,
    mat_frame_idx: int,
    mat_glass_idx: int,
    uv_jamb,
    uv_frame,
    uv_sill,
    max_tile_w: float = 4.2,
):
    """Emit a subdivided outward wall face with TRUE 3D punched cutouts + recessed sky-reflective windows."""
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
        uc = float(op["u_c"])
        vc = float(op["v_c"])
        ow = float(op["w"])
        oh = float(op["h"])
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
        build_recessed_window_cutout_s18(
            bm,
            center_g=(c_pt.x, c_pt.y, c_pt.z),
            width_m=float(op["w"]),
            height_m=float(op["h"]),
            depth_m=float(op.get("depth", 0.15)),
            facing=facing,
            mat_wall_idx=mat_jamb_idx,
            mat_frame_idx=mat_frame_idx,
            mat_glass_idx=mat_glass_idx,
            uv_jamb=uv_jamb,
            uv_frame=uv_frame,
            uv_sill=uv_sill,
            mullions=int(op.get("mullions", 1)),
            sill_overhang_m=float(op.get("sill_overhang", 0.08)),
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
    for mat in gltf.get("materials", []):
        mname = mat.get("name", "")
        if mname not in mat_patches:
            continue
        spec = mat_patches[mname]
        pbr = mat.setdefault("pbrMetallicRoughness", {})
        if "baseColorFactor" in spec:
            pbr["baseColorFactor"] = [round(float(c), 4) for c in spec["baseColorFactor"]]
        if "roughnessFactor" in spec and "metallicRoughnessTexture" not in pbr:
            pbr["roughnessFactor"] = round(float(spec["roughnessFactor"]), 4)
        if "metallicFactor" in spec and "metallicRoughnessTexture" not in pbr:
            pbr["metallicFactor"] = round(float(spec["metallicFactor"]), 4)
        if "normalScale" in spec and "normalTexture" in mat:
            mat["normalTexture"]["scale"] = round(float(spec["normalScale"]), 4)
        patched += 1
    assert patched == len(mat_patches), (
        f"Expected to patch {len(mat_patches)} mats in {os.path.basename(glb_path)}, patched {patched}"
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
# SHARED ORCHARD TREE & GROVE FOLIAGE HELPERS (ADR-0008 REV 6.5)
# ===========================================================================

def _bm_add_optimized_leaf_card_g(
    bm,
    center_g,
    size_w: float,
    size_h: float,
    normal_dir_g,
    up_dir_g,
    uv_rect,
    mat_idx: int = 0,
    card_mode: str = "quad",
):
    """Add a 4-vert (2 tri) or 5-vert (3 tri) tight alpha-scissor leaf card in Godot metric space."""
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
    hw = float(size_w) * 0.5
    hh = float(size_h) * 0.5

    if card_mode == "pent":
        pts_2d = (
            (-0.92, -1.00),
            ( 0.92, -1.00),
            ( 1.00,  0.48),
            ( 0.00,  1.00),
            (-1.00,  0.48),
        )
        tris = ((0, 1, 2), (0, 2, 4), (2, 3, 4))
    else:
        pts_2d = (
            (-1.00, -1.00),
            ( 1.00, -1.00),
            ( 1.00,  1.00),
            (-1.00,  1.00),
        )
        tris = ((0, 1, 2), (0, 2, 3))

    u0, v0, u1, v1 = uv_rect
    bm_verts = []
    uvs = []
    for lx, ly in pts_2d:
        bm_verts.append(bm.verts.new(c_vec + right * (lx * hw) + up * (ly * hh)))
        u = u0 + (u1 - u0) * (0.5 * (lx + 1.0))
        v = v0 + (v1 - v0) * (0.5 * (ly + 1.0))
        uvs.append((u, v))

    uv_layer = bm.loops.layers.uv.verify()
    faces = []
    for i0, i1, i2 in tris:
        f = bm.faces.new((bm_verts[i0], bm_verts[i1], bm_verts[i2]))
        f.material_index = mat_idx
        for lp, idx in zip(f.loops, (i0, i1, i2)):
            lp[uv_layer].uv = uvs[idx]
        faces.append(f)
    return faces


def _add_orchard_puff_g(
    bm,
    puff_centers_g: list,
    face_puff_ids: list,
    center_g,
    n_cards: int,
    size_w: float,
    size_h: float,
    spread_r: float = 0.45,
    spread_y: float = 0.28,
    pitch_range_deg=(22.0, 44.0),
    seed: float = 1.0,
    uv_pair=(UV_FOL_LEAF_A_TIGHT, UV_FOL_LEAF_B_TIGHT),
    clamp_min_y: float = None,
    clamp_max_y: float = None,
    card_mode: str = "quad",
    mat_idx: int = 0,
):
    """Build a lush 3D volumetric orchard foliage puff from intersecting oblique leaf cards."""
    puff_idx = len(puff_centers_g)
    cx, cy, cz = float(center_g[0]), float(center_g[1]), float(center_g[2])
    puff_centers_g.append((cx, cy, cz))
    p_lo, p_hi = float(pitch_range_deg[0]), float(pitch_range_deg[1])

    for k in range(int(n_cards)):
        az = (2.0 * math.pi * k / float(max(1, n_cards))) + seed * 1.19 + 0.24 * math.sin(k * 2.1 + seed)
        t_el = 0.5 + 0.5 * math.sin(k * 1.7 + seed * 2.3)
        el = math.radians(p_lo + (p_hi - p_lo) * t_el)
        ca, sa = math.cos(az), math.sin(az)
        ce, se = math.cos(el), math.sin(el)
        n_dir = Vector((ca * ce, se, sa * ce)).normalized()

        base_up = Vector((0.0, 1.0, 0.0)) if abs(n_dir.y) < 0.90 else Vector((0.0, 0.0, 1.0))
        r0 = base_up.cross(n_dir).normalized()
        u0 = n_dir.cross(r0).normalized()
        rr = math.radians(26.0 * math.sin(k * 2.5 + seed * 1.4))
        up_dir = (u0 * math.cos(rr) + r0 * math.sin(rr)).normalized()

        rad_f = spread_r * (0.42 + 0.58 * abs(math.cos(k * 1.5 + seed)))
        y_off = spread_y * math.sin(k * 2.3 + seed * 0.7)
        px = cx + ca * rad_f
        py = cy + y_off
        pz = cz + sa * rad_f

        sc_j = 0.90 + 0.20 * (0.5 + 0.5 * math.cos(k * 2.9 + seed))
        faces = _bm_add_optimized_leaf_card_g(
            bm,
            center_g=(px, py, pz),
            size_w=size_w * sc_j,
            size_h=size_h * sc_j,
            normal_dir_g=(n_dir.x, n_dir.y, n_dir.z),
            up_dir_g=(up_dir.x, up_dir.y, up_dir.z),
            uv_rect=uv_pair[k % len(uv_pair)],
            mat_idx=mat_idx,
            card_mode=card_mode,
        )
        if clamp_min_y is not None or clamp_max_y is not None:
            touched = set()
            for f in faces:
                for v in f.verts:
                    if v not in touched:
                        touched.add(v)
                        if clamp_min_y is not None and v.co.z < clamp_min_y:
                            v.co.z = float(clamp_min_y)
                        if clamp_max_y is not None and v.co.z > clamp_max_y:
                            v.co.z = float(clamp_max_y)
        for _f in faces:
            face_puff_ids.append(puff_idx)


def _apply_organic_cluster_normals(obj, puff_centers_g: list, face_puff_ids: list, blend: float = 0.40, upward_bias: float = 0.36) -> dict:
    """Apply soft outward+upward per-puff organic normals for natural tropical foliage shading."""
    mesh = obj.data
    assert len(mesh.polygons) == len(face_puff_ids)
    mesh.polygons.foreach_set("use_smooth", [True] * len(mesh.polygons))
    mesh.update()

    centers_b = [tku.g2b(*c) for c in puff_centers_g]
    up_vec = Vector((0.0, 0.0, float(upward_bias)))
    b_w = max(0.0, min(0.45, float(blend)))
    loop_normals = [(0.0, 0.0, 1.0)] * len(mesh.loops)

    for poly in mesh.polygons:
        c_b = centers_b[face_puff_ids[poly.index]]
        p_nrm = poly.normal.copy()
        p_nrm = p_nrm.normalized() if p_nrm.length > 1e-6 else Vector((0.0, 0.0, 1.0))
        for li in poly.loop_indices:
            v_co = mesh.vertices[mesh.loops[li].vertex_index].co
            d = v_co - c_b
            r_vec = d.normalized() if d.length > 1e-5 else Vector((0.0, 0.0, 1.0))
            cn = r_vec + up_vec
            cn = cn.normalized() if cn.length > 1e-5 else Vector((0.0, 0.0, 1.0))
            geo = p_nrm if p_nrm.dot(cn) >= 0.0 else -p_nrm
            fn = geo * (1.0 - b_w) + cn * b_w
            fn = fn.normalized() if fn.length > 1e-5 else cn
            loop_normals[li] = (fn.x, fn.y, fn.z)

    mesh.normals_split_custom_set(loop_normals)
    mesh.update()
    return {"puffs": len(puff_centers_g), "blend": round(b_w, 3)}


def _add_orchard_trunk_g(
    bm_trunk,
    base_x: float,
    base_z: float,
    y_bot: float,
    bole_top_y: float,
    fork_y: float,
    lean_x: float,
    lean_z: float,
    trunk_segs: int = 8,
    branch_segs: int = 4,
    n_limbs: int = 5,
    limb_reach: float = 2.65,
    limb_top_max_y: float = 5.45,
    lobe_phase: float = 0.4,
    yaw_offset_deg: float = 0.0,
    mat_idx: int = 0,
) -> dict:
    """Build a stout curved root-flared durian/rambutan fruit tree trunk & spreading low-fork scaffold boughs.

    Uses mirrored clean upper bark strip v in [0.80..0.98] of vn_ql20_rubber_bark_albedo.jpg
    for authentic lichen-mottled orchard tree bark with zero rubber latex slashes!
    """
    h_span = max(1.0, bole_top_y - y_bot)

    def _spine(y_val: float):
        t = max(0.0, min(1.0, (y_val - y_bot) / h_span))
        sx = base_x + lean_x * (t ** 1.15) + 0.16 * math.sin(t * math.pi + lobe_phase)
        sz = base_z + lean_z * (t ** 1.15) + 0.11 * math.cos(t * math.pi * 1.1 + lobe_phase)
        return (sx, float(y_val), sz)

    ys = [y_bot, 0.0, 0.45, 1.35, fork_y, 0.5 * (fork_y + bole_top_y), bole_top_y]
    rs = [0.46, 0.37, 0.27, 0.23, 0.20, 0.145, 0.085]
    vs = [0.80, 0.86, 0.94, 0.81, 0.97, 0.82, 0.97]
    lobes = [0.055, 0.042, 0.015, 0.005, 0.0, 0.0, 0.0]

    pts_b = [tku.g2b(*_spine(y)) for y in ys]
    rings = []
    for i, p in enumerate(pts_b):
        if i == 0:
            tan = (pts_b[1] - pts_b[0]).normalized()
        elif i == len(pts_b) - 1:
            tan = (pts_b[-1] - pts_b[-2]).normalized()
        else:
            tan = ((pts_b[i + 1] - pts_b[i]).normalized() + (pts_b[i] - pts_b[i - 1]).normalized()).normalized()
        ref = Vector((1.0, 0.0, 0.0)) if abs(tan.x) < 0.90 else Vector((0.0, 1.0, 0.0))
        side2 = tan.cross(ref).normalized()
        side1 = side2.cross(tan).normalized()
        ring = []
        for s in range(trunk_segs):
            ang = 2.0 * math.pi * s / float(trunk_segs)
            r_eff = rs[i] + lobes[i] * math.cos(4.0 * ang + lobe_phase)
            co = p + (side1 * math.cos(ang) + side2 * math.sin(ang)) * r_eff
            if i == 0:
                co.z = float(y_bot)
            ring.append(bm_trunk.verts.new(co))
        rings.append(ring)

    uv_layer = bm_trunk.loops.layers.uv.verify()
    u0, u1 = 0.03, 0.97
    for i in range(len(rings) - 1):
        r0, r1 = rings[i], rings[i + 1]
        tv0, tv1 = vs[i], vs[i + 1]
        for s in range(trunk_segs):
            sn = (s + 1) % trunk_segs
            tu0 = u0 + (u1 - u0) * (s / float(trunk_segs))
            tu1 = u0 + (u1 - u0) * ((s + 1) / float(trunk_segs))
            f = bm_trunk.faces.new((r0[s], r0[sn], r1[sn], r1[s]))
            f.material_index = mat_idx
            for lp, uv in zip(f.loops, ((tu0, tv0), (tu1, tv0), (tu1, tv1), (tu0, tv1))):
                lp[uv_layer].uv = uv

    # Broad low-forking durian/rambutan scaffold branches (fork ~2.1-3.1m, reaching out to ~4.5-5.4m)
    limbs = []
    yaw0 = math.radians(yaw_offset_deg)
    for idx in range(n_limbs):
        az = yaw0 + (2.0 * math.pi * idx / float(n_limbs)) + 0.18 * math.sin(idx * 2.1 + lobe_phase)
        ca, sa = math.cos(az), math.sin(az)
        y0 = fork_y + 0.28 * ((idx % 3) - 1)
        p0 = _spine(y0)
        reach = limb_reach * (0.90 + 0.18 * (0.5 + 0.5 * math.cos(idx * 1.9 + lobe_phase)))
        y2 = min(limb_top_max_y, y0 + 1.85 + 0.35 * (idx % 2))
        y1 = y0 + 0.62 * (y2 - y0)
        tang_j = 0.22 * (1.0 if idx % 2 == 0 else -1.0)
        p1 = (p0[0] + ca * reach * 0.52 - sa * tang_j, y1, p0[2] + sa * reach * 0.52 + ca * tang_j)
        p2 = (p0[0] + ca * reach, y2, p0[2] + sa * reach)
        add_tapered_tube_g(
            bm_trunk,
            [p0, p1, p2],
            [0.125, 0.082, 0.036],
            segs=branch_segs,
            uv_box=UV_QL20_ORCHARD_BARK,
            mat_idx=mat_idx,
            cap_bot=False,
            cap_top=False,
        )
        limbs.append({"mid": p1, "tip": p2, "az": az})

    return {
        "fork_pos": _spine(fork_y),
        "bole_top": _spine(bole_top_y),
        "limbs": limbs,
    }


def _paint_orchard_trunk_ao(obj, fork_y: float = 2.6) -> None:
    """Paint subtle earthy root-contact grime into trunk COLOR_0 while keeping canopy pure white."""
    mesh = obj.data
    col_attr = mesh.color_attributes.get("Color")
    if col_attr is None:
        col_attr = mesh.color_attributes.new(name="Color", type="BYTE_COLOR", domain="CORNER")
    c_flat = [1.0] * (len(mesh.loops) * 4)
    for li, lp in enumerate(mesh.loops):
        gy = float(mesh.vertices[lp.vertex_index].co.z)
        if gy < 0.85:
            t = max(0.0, gy) / 0.85
            s = t * t * (3.0 - 2.0 * t)
            g_f = 0.68 + 0.32 * s
            rc, gc, bc = g_f * (0.96 + 0.04 * s), g_f * (0.92 + 0.08 * s), g_f * (0.86 + 0.14 * s)
        elif gy > fork_y:
            t_hi = min(1.0, (gy - fork_y) / 2.8)
            sh = 1.0 - 0.12 * t_hi
            rc = gc = bc = sh
        else:
            rc = gc = bc = 1.0
        base = li * 4
        c_flat[base] = rc
        c_flat[base + 1] = gc
        c_flat[base + 2] = bc
        c_flat[base + 3] = 1.0
    col_attr.data.foreach_set("color", c_flat)
    idx = list(mesh.color_attributes).index(col_attr)
    mesh.color_attributes.active_color_index = idx
    try:
        mesh.color_attributes.render_color_index = idx
    except Exception:
        pass
    mesh.update()


# ===========================================================================
# 1. tree_vn_orchard_durian_rambutan.glb (<= 480 tris, ~8.5m W x 8.5m D x 9.5m H)
# ===========================================================================
def build_01_tree_vn_orchard_durian_rambutan() -> dict:
    tku.clear_blender_scene()

    m_bark = tku.make_external_pbr_mat(
        "mat_orchard_tree_bark",
        albedo_path="vn_ql20_rubber_bark_albedo.jpg",
        normal_path="vn_ql20_rubber_bark_normal.png",
        roughness=0.86,
        metallic=0.0,
        double_sided=False,
        normal_strength=0.50,
    )
    m_canopy = tku.make_external_pbr_mat(
        "mat_orchard_canopy_mask",
        albedo_path="vn_foliage_atlas_rgba.png",
        roughness=0.80,
        metallic=0.0,
        alpha_mask=True,
        double_sided=True,
    )

    bm_trunk = bmesh.new()
    trunk_info = _add_orchard_trunk_g(
        bm_trunk,
        base_x=0.0,
        base_z=0.0,
        y_bot=-0.35,
        bole_top_y=5.40,
        fork_y=2.45,
        lean_x=0.18,
        lean_z=-0.12,
        trunk_segs=8,
        branch_segs=4,
        n_limbs=5,
        limb_reach=2.65,
        limb_top_max_y=5.45,
        lobe_phase=0.45,
        yaw_offset_deg=12.0,
        mat_idx=0,
    )
    trunk_obj = bm_to_object("Tree_VN_Orchard_Trunk", bm_trunk, [m_bark], smooth=True, vcol=(1.0, 1.0, 1.0, 1.0))
    _paint_orchard_trunk_ao(trunk_obj, fork_y=2.45)

    # Broad multi-tier spreading durian/rambutan tropical dome (~8.5m W x 8.5m D x 9.5m H)
    # Strictly neutral white COLOR_0 = (1,1,1,1) for MultiMesh tint_rgb + 4-5-vert leaf cards!
    bm_crown = bmesh.new()
    puff_centers_g = []
    face_puff_ids = []
    uv_broad = (UV_FOL_LEAF_A_TIGHT, UV_FOL_LEAF_B_TIGHT)
    uv_lance = (UV_FOL_LEAF_B_TIGHT, UV_FOL_LEAF_A_TIGHT)

    # Tier 1 (Lower broad skirt anchored around the 5 spreading bough tips, Y = 4.2..6.2 m, outer reach ~4.2m)
    for idx, lb in enumerate(trunk_info["limbs"]):
        tip = lb["tip"]
        mid = lb["mid"]
        az = lb["az"]
        ca, sa = math.cos(az), math.sin(az)
        _add_orchard_puff_g(
            bm_crown, puff_centers_g, face_puff_ids,
            center_g=(tip[0] + ca * 0.35, tip[1] + 0.38, tip[2] + sa * 0.35),
            n_cards=7, size_w=2.75, size_h=2.45, spread_r=0.52, spread_y=0.34,
            pitch_range_deg=(20.0, 42.0), seed=11.0 + idx * 3.7,
            uv_pair=uv_broad if idx % 2 == 0 else uv_lance, card_mode="quad",
        )
        # Inner mid-bough bridging foliage so lower canopy is dense & continuous
        _add_orchard_puff_g(
            bm_crown, puff_centers_g, face_puff_ids,
            center_g=(mid[0] + ca * 0.15, mid[1] + 0.95, mid[2] + sa * 0.15),
            n_cards=4, size_w=2.60, size_h=2.25, spread_r=0.40, spread_y=0.28,
            pitch_range_deg=(24.0, 44.0), seed=31.0 + idx * 4.3,
            uv_pair=uv_lance, card_mode="quad",
        )

    # Tier 2 (Mid spreading orchard dome puffs bridging between primary limbs, Y = 6.2..7.8 m)
    mid_ring = [
        ( 2.15, 6.75,  1.25, 6, 2.80, 2.40, 0.48, 51.0),
        (-2.20, 6.90,  1.15, 6, 2.80, 2.40, 0.48, 63.0),
        (-1.25, 6.65, -2.10, 6, 2.75, 2.35, 0.46, 75.0),
        ( 1.40, 6.85, -1.95, 6, 2.75, 2.35, 0.46, 87.0),
        ( 0.05, 6.45,  2.25, 6, 2.70, 2.30, 0.46, 99.0),
    ]
    for (mx, my, mz, nc, sw, sh, sr, sd) in mid_ring:
        _add_orchard_puff_g(
            bm_crown, puff_centers_g, face_puff_ids,
            center_g=(mx, my, mz), n_cards=nc, size_w=sw, size_h=sh,
            spread_r=sr, spread_y=0.30, pitch_range_deg=(24.0, 44.0),
            seed=sd, uv_pair=uv_broad, card_mode="quad",
        )

    # Tier 3 (Sunlit asymmetric upper orchard crown peaking naturally at Y ~ 9.5 m!)
    top_puffs = [
        ( 0.85, 8.05,  0.52, 6, 2.70, 2.35, 0.46, 111.0, "pent"),
        (-0.88, 8.20, -0.45, 6, 2.75, 2.35, 0.46, 123.0, "pent"),
        ( 0.08, 7.85, -0.95, 5, 2.65, 2.25, 0.42, 137.0, "quad"),
        ( 0.12, 6.65,  0.08, 5, 2.95, 2.40, 0.48, 149.0, "quad"),  # Core fill eliminating sky donut
    ]
    for (ux, uy, uz, nc, sw, sh, sr, sd, cmode) in top_puffs:
        _add_orchard_puff_g(
            bm_crown, puff_centers_g, face_puff_ids,
            center_g=(ux, uy, uz), n_cards=nc, size_w=sw, size_h=sh,
            spread_r=sr, spread_y=0.28, pitch_range_deg=(28.0, 46.0),
            seed=sd, uv_pair=uv_lance, clamp_max_y=9.55, card_mode=cmode,
        )

    # Gently enforce clean ~8.5m W x 8.5m D x 9.5m H envelope
    for v in bm_crown.verts:
        v.co.x = max(-4.30, min(4.30, v.co.x))
        v.co.y = max(-4.30, min(4.30, v.co.y))
        v.co.z = max(2.65, min(9.55, v.co.z))

    # Neutral white COLOR_0 = (1,1,1,1) strictly preserved for MultiMesh tint_rgb!
    crown_obj = bm_to_object("Tree_VN_Orchard_Canopy", bm_crown, [m_canopy], smooth=True, vcol=(1.0, 1.0, 1.0, 1.0))
    nrm_info = _apply_organic_cluster_normals(crown_obj, puff_centers_g, face_puff_ids, blend=0.40, upward_bias=0.36)

    out_path = os.path.join(FOLIAGE_DIR, "tree_vn_orchard_durian_rambutan.glb")
    res = tku.export_toe3_glb(
        [trunk_obj, crown_obj],
        out_path,
        tex_uri_map=TEX_URI_MAP_S18,
        foliage_mats={"mat_orchard_canopy_mask": 0.28},
    )
    patch_glb_materials(
        out_path,
        {
            "mat_orchard_tree_bark": {"baseColorFactor": [0.78, 0.77, 0.74, 1.0], "roughnessFactor": 0.86, "normalScale": 0.50},
            "mat_orchard_canopy_mask": {"baseColorFactor": [0.74, 0.79, 0.64, 1.0], "roughnessFactor": 0.80},
        },
    )
    res["bytes"] = os.path.getsize(out_path)
    res["normals"] = nrm_info
    assert res["tris"] <= 480, f"tree_vn_orchard_durian_rambutan tris={res['tris']} > 480"
    print(f"  [ORCHARD_TREE] normals={nrm_info}")
    return res


# ===========================================================================
# 2. forest_vn_orchard_grove_3t.glb (<= 820 tris, ~17.0m W x 10.0m D x 10.5m H)
# ===========================================================================
def build_02_forest_vn_orchard_grove_3t() -> dict:
    tku.clear_blender_scene()

    m_bark = tku.make_external_pbr_mat(
        "mat_orchard_tree_bark",
        albedo_path="vn_ql20_rubber_bark_albedo.jpg",
        normal_path="vn_ql20_rubber_bark_normal.png",
        roughness=0.86,
        metallic=0.0,
        double_sided=False,
        normal_strength=0.50,
    )
    m_canopy = tku.make_external_pbr_mat(
        "mat_orchard_canopy_mask",
        albedo_path="vn_foliage_atlas_rgba.png",
        roughness=0.80,
        metallic=0.0,
        alpha_mask=True,
        double_sided=True,
    )

    bm_trunks = bmesh.new()
    bm_crowns = bmesh.new()
    puff_centers_g = []
    face_puff_ids = []

    # Staggered 3-tree durian/rambutan orchard grove with varied heights (8.5 m, 10.2 m, 9.0 m)
    tree_specs = [
        # (bx, bz, crown_h, bole_top, fork_y, lx, lz, limb_reach, lph, yoff, seed)
        (-5.25, -1.25,  8.50, 4.70, 2.25, -0.22,  0.14, 2.35, 0.30,  18.0, 21.0),
        ( 0.15,  1.20, 10.25, 5.55, 2.65,  0.16, -0.18, 2.65, 1.35, -12.0, 43.0),
        ( 5.20, -1.05,  9.00, 4.95, 2.40,  0.24,  0.12, 2.45, 2.25,  32.0, 67.0),
    ]
    uv_broad = (UV_FOL_LEAF_A_TIGHT, UV_FOL_LEAF_B_TIGHT)
    uv_lance = (UV_FOL_LEAF_B_TIGHT, UV_FOL_LEAF_A_TIGHT)

    for (bx, bz, ch, btop, fy, lx, lz, lreach, lph, yoff, sd) in tree_specs:
        t_info = _add_orchard_trunk_g(
            bm_trunks,
            base_x=bx, base_z=bz, y_bot=-0.40, bole_top_y=btop, fork_y=fy,
            lean_x=lx, lean_z=lz, trunk_segs=6, branch_segs=3, n_limbs=4,
            limb_reach=lreach, limb_top_max_y=btop + 0.20, lobe_phase=lph,
            yaw_offset_deg=yoff, mat_idx=0,
        )
        # Spreading limb-tip & mid-bough puffs
        for li, lb in enumerate(t_info["limbs"]):
            tip = lb["tip"]
            az = lb["az"]
            _add_orchard_puff_g(
                bm_crowns, puff_centers_g, face_puff_ids,
                center_g=(tip[0] + math.cos(az) * 0.38, tip[1] + 0.45, tip[2] + math.sin(az) * 0.38),
                n_cards=6, size_w=3.00, size_h=2.55, spread_r=0.56, spread_y=0.34,
                pitch_range_deg=(20.0, 42.0), seed=sd + li * 4.1,
                uv_pair=uv_broad if li % 2 == 0 else uv_lance, card_mode="quad",
            )
        # Mid-ring + sunlit upper crown dome tailored to exact varied height (8.5 / 10.2 / 9.0 m)
        ct = t_info["bole_top"]
        y_mid = ch * 0.70
        y_top = ch - 1.15
        _add_orchard_puff_g(
            bm_crowns, puff_centers_g, face_puff_ids,
            center_g=(ct[0] + 0.95, y_mid, ct[2] + 0.85),
            n_cards=5, size_w=3.15, size_h=2.60, spread_r=0.52, spread_y=0.32,
            pitch_range_deg=(24.0, 44.0), seed=sd + 19.0, uv_pair=uv_broad, clamp_max_y=ch, card_mode="quad",
        )
        _add_orchard_puff_g(
            bm_crowns, puff_centers_g, face_puff_ids,
            center_g=(ct[0] - 0.95, y_mid + 0.15, ct[2] - 0.80),
            n_cards=5, size_w=3.15, size_h=2.60, spread_r=0.52, spread_y=0.32,
            pitch_range_deg=(24.0, 44.0), seed=sd + 29.0, uv_pair=uv_lance, clamp_max_y=ch, card_mode="quad",
        )
        _add_orchard_puff_g(
            bm_crowns, puff_centers_g, face_puff_ids,
            center_g=(ct[0] + 0.12, y_top, ct[2] - 0.10),
            n_cards=6, size_w=3.10, size_h=2.50, spread_r=0.50, spread_y=0.30,
            pitch_range_deg=(28.0, 46.0), seed=sd + 37.0, uv_pair=uv_broad, clamp_max_y=ch, card_mode="quad",
        )

    # Interlocking mid-grove canopy bridge puffs uniting the 3 trees into a rich orchard mass
    for (mx, my, mz, sd) in ((-2.55, 6.45, 0.05, 101.0), (2.65, 6.75, 0.10, 113.0)):
        _add_orchard_puff_g(
            bm_crowns, puff_centers_g, face_puff_ids,
            center_g=(mx, my, mz), n_cards=6, size_w=3.20, size_h=2.60,
            spread_r=0.58, spread_y=0.30, pitch_range_deg=(22.0, 42.0),
            seed=sd, uv_pair=uv_lance, card_mode="quad",
        )

    # Built-in low understory tropical fern & orchard grass ground skirt (Y = 0.0..1.3 m!)
    skirt_clumps = [
        (-5.65, 0.56, -1.10, 6, 2.45, 1.38, 0.62, 201.0),
        (-2.75, 0.50,  0.15, 5, 2.65, 1.30, 0.68, 215.0),
        ( 0.20, 0.60,  1.15, 6, 2.55, 1.42, 0.64, 229.0),
        ( 2.85, 0.52,  0.05, 5, 2.65, 1.30, 0.68, 243.0),
        ( 5.55, 0.56, -0.95, 6, 2.45, 1.38, 0.62, 257.0),
    ]
    for (sx, sy, sz, nc, sw, sh, sr, ssd) in skirt_clumps:
        _add_orchard_puff_g(
            bm_crowns, puff_centers_g, face_puff_ids,
            center_g=(sx, sy, sz), n_cards=nc, size_w=sw, size_h=sh,
            spread_r=sr, spread_y=0.14, pitch_range_deg=(20.0, 40.0),
            seed=ssd, uv_pair=uv_broad, clamp_min_y=0.0, clamp_max_y=1.32, card_mode="quad",
        )

    # Enforce clean ~17.0 m W x 10.0 m D x 10.5 m H footprint envelope
    for v in bm_crowns.verts:
        v.co.x = max(-8.55, min(8.55, v.co.x))
        v.co.y = max(-5.05, min(5.05, v.co.y))
        v.co.z = max(0.0, min(10.45, v.co.z))

    trunks_obj = bm_to_object("Forest_VN_OrchardGrove3T_Trunks", bm_trunks, [m_bark], smooth=True, vcol=(1.0, 1.0, 1.0, 1.0))
    _paint_orchard_trunk_ao(trunks_obj, fork_y=2.45)

    # Neutral white COLOR_0 = (1,1,1,1) for MultiMesh tint_rgb!
    crowns_obj = bm_to_object("Forest_VN_OrchardGrove3T_Canopy", bm_crowns, [m_canopy], smooth=True, vcol=(1.0, 1.0, 1.0, 1.0))
    nrm_info = _apply_organic_cluster_normals(crowns_obj, puff_centers_g, face_puff_ids, blend=0.40, upward_bias=0.36)

    out_path = os.path.join(FOLIAGE_DIR, "forest_vn_orchard_grove_3t.glb")
    res = tku.export_toe3_glb(
        [trunks_obj, crowns_obj],
        out_path,
        tex_uri_map=TEX_URI_MAP_S18,
        foliage_mats={"mat_orchard_canopy_mask": 0.28},
    )
    patch_glb_materials(
        out_path,
        {
            "mat_orchard_tree_bark": {"baseColorFactor": [0.78, 0.77, 0.74, 1.0], "roughnessFactor": 0.86, "normalScale": 0.50},
            "mat_orchard_canopy_mask": {"baseColorFactor": [0.74, 0.79, 0.64, 1.0], "roughnessFactor": 0.80},
        },
    )
    res["bytes"] = os.path.getsize(out_path)
    res["normals"] = nrm_info
    assert res["tris"] <= 820, f"forest_vn_orchard_grove_3t tris={res['tris']} > 820"
    print(f"  [ORCHARD_GROVE_3T] normals={nrm_info}")
    return res


# ===========================================================================
# 3. prop_vn_durian_fruit_stall.glb (<= 950 tris, 6.4m x 4.2m x 3.2m, -0.3m post footings)
# ===========================================================================
def build_03_prop_vn_durian_fruit_stall() -> dict:
    tku.clear_blender_scene()

    m_timber = tku.make_external_pbr_mat(
        "mat_tp_stall_timber_bamboo",
        albedo_path="vn_ql20_rubber_bark_albedo.jpg",
        normal_path="vn_ql20_rubber_bark_normal.png",
        roughness=0.84,
        metallic=0.0,
        normal_strength=0.36,
    )
    m_canopy = tku.make_external_pbr_mat(
        "mat_tp_stall_canopy_tin",
        albedo_path="vn_rev63_street_chaos_albedo.jpg",
        normal_path="vn_rev63_street_chaos_normal.png",
        roughness=0.82,
        metallic=0.04,
        normal_strength=0.36,
    )
    m_green_tin = tku.make_external_pbr_mat(
        "mat_tp_stall_green_roof",
        albedo_path="vn_materials_roof_albedo.jpg",
        normal_path="vn_materials_roof_normal.png",
        orm_path="vn_materials_roof_orm.png",
        roughness=0.82,
        metallic=0.06,
        normal_strength=0.38,
    )
    # Calibrated Rev 6.2 fruit materials (olive-green durians + deep-red rambutan bunches!)
    m_durian = make_untextured_mat("mat_tp_stall_durian_olive", (0.145, 0.215, 0.052), roughness=0.78, metallic=0.0)
    m_rambutan = make_untextured_mat("mat_tp_stall_rambutan_red", (0.360, 0.044, 0.036), roughness=0.72, metallic=0.0)

    mats = [m_timber, m_canopy, m_green_tin, m_durian, m_rambutan]
    M_TIMB, M_SC, M_GROOF, M_DUR, M_RAM = 0, 1, 2, 3, 4

    bm = bmesh.new()

    # Exact frozen envelope: X in [-3.2, +3.2] (6.4m), Z in [-2.1, +2.1] (4.2m), Y in [-0.30, +3.20]
    # 1. Six Beveled Timber/Steel Support Posts w/ -0.30 m footings + Purlins & Knee Braces
    post_xs = (-2.85, 0.0, +2.85)
    for px in post_xs:
        # Rear tall posts (Z = -1.65, Y = -0.30..2.98 m, strictly beneath roof underside!)
        add_box_g(bm, (px, 1.34, -1.65), (0.14, 3.28, 0.14), UV_QL20_TIMBER_POST, M_TIMB, skip_bottom=True)
        # Front lower posts (Z = +1.30, Y = -0.30..2.38 m, strictly beneath roof underside!)
        add_box_g(bm, (px, 1.04, +1.30), (0.14, 2.68, 0.14), UV_QL20_TIMBER_POST, M_TIMB, skip_bottom=True)
        # Sloped roof rafter beam tucked cleanly UNDER the corrugated roof slab (zero roof poke-through!)
        add_strut_g(bm, (px, 2.98, -1.92), (px, 2.32, +1.48), 0.042, 4, UV_QL20_TIMBER_POST, M_TIMB)
    # Front & rear horizontal purlin tie beams + side knee braces
    add_tiled_box_x(bm, (0.0, 2.34, +1.30), (5.86, 0.11, 0.11), n_bays_x=2, uv_front=UV_QL20_TIMBER_POST, mat_idx=M_TIMB, skip_bottom=False)
    add_tiled_box_x(bm, (0.0, 2.96, -1.65), (5.86, 0.11, 0.11), n_bays_x=2, uv_front=UV_QL20_TIMBER_POST, mat_idx=M_TIMB, skip_bottom=False)
    for sx_b in (-2.85, +2.85):
        add_strut_g(bm, (sx_b, 1.96, +1.30), (sx_b - (0.55 if sx_b > 0 else -0.55), 2.34, +1.30), 0.034, 4, UV_QL20_TIMBER_POST, M_TIMB)

    # 2. Sloped Corrugated Blue-Slate Tin Roof (Z=-2.10..+1.52, Y=3.18->2.44) + Striped Tarp Awning (Z=+1.52..+2.10)
    add_sloped_roof_z(
        bm, -3.20, +3.20, 2.44, +1.52, 3.18, -2.10, 0.06,
        UV_SC_BLUE_TIN, UV_QL20_TIMBER_PLANKS, UV_ROOF_DARK_STEEL,
        mat_top=M_SC, mat_bot=M_TIMB, mat_edge=M_GROOF, n_bays_x=2,
    )
    add_sloped_roof_z(
        bm, -3.20, +3.20, 2.16, +2.10, 2.44, +1.50, 0.04,
        UV_SC_AWNING_STR, UV_SC_STUCCO_OCHRE, UV_SC_BLUE_TIN,
        mat_top=M_SC, mat_bot=M_SC, mat_edge=M_SC, n_bays_x=2,
    )
    # Woven bamboo windbreak screen on left (-X) & rear (-Z) partial bay
    add_box_g(bm, (-2.86, 1.25, -0.18), (0.07, 2.38, 2.86), UV_QL20_BAMBOO_WEAVE, M_TIMB, skip_bottom=True)
    add_box_g(bm, (-0.75, 1.18, -1.66), (4.10, 2.24, 0.07), UV_QL20_BAMBOO_WEAVE, M_TIMB, skip_bottom=True)

    # 3. Slatted Wooden Display Tables (X in [-2.60..+1.65], Z in [-0.25..+1.25])
    # Main front slatted wooden display counter (Y=0.76..0.82) on 4 timber legs descending to Y=-0.12
    for lx in (-2.48, -0.45, +1.52):
        for lz in (-0.12, +1.08):
            add_box_g(bm, (lx, 0.34, lz), (0.08, 0.92, 0.08), UV_QL20_TIMBER_POST, M_TIMB, skip_bottom=True)
    # Slatted tabletop planks (3 crisp separated wooden slats!)
    for sz_slat in (0.04, 0.48, 0.92):
        add_box_g(bm, (-0.48, 0.80, sz_slat), (4.18, 0.05, 0.38), UV_QL20_TIMBER_PLANKS, M_TIMB)
    # Raised rear tier shelf (Y = 1.06 m)
    add_box_g(bm, (-0.52, 1.06, -0.58), (3.85, 0.05, 0.56), UV_QL20_TIMBER_PLANKS, M_TIMB)
    for lx in (-2.30, +1.25):
        add_box_g(bm, (lx, 0.48, -0.58), (0.08, 1.18, 0.08), UV_QL20_TIMBER_POST, M_TIMB, skip_bottom=True)

    # 4. 3D Woven Fruit Baskets Piled with Stylized Olive-Green Durians & Deep-Red Rambutan Bunches!
    # 4 round tapered woven bamboo baskets sitting cleanly on the slatted counter (Y=0.825..1.14)
    basket_specs = [
        # (cx, cz, kind)
        (-1.95, 0.62, "durian"),
        (-0.98, 0.64, "rambutan"),
        ( 0.02, 0.62, "durian"),
        ( 0.98, 0.64, "rambutan"),
    ]
    for (bx, bz, kind) in basket_specs:
        add_cyl_g(bm, (bx, 0.97, bz), 0.25, 0.34, 0.28, axis_g="Y", segs=6, mat_idx=M_TIMB, uv_box=UV_QL20_BAMBOO_WEAVE, cap_bot=False, cap_top=True)
        if kind == "durian":
            # 2 plump smooth rounded olive-green 3D durians (segs=6, rings=3) proudly mounded above basket rim!
            add_ovoid_fruit_g(bm, (bx - 0.11, 1.17, bz + 0.04), 0.135, 0.160, 0.125, segs=6, rings=3, mat_idx=M_DUR)
            add_ovoid_fruit_g(bm, (bx + 0.10, 1.19, bz - 0.04), 0.140, 0.165, 0.130, segs=6, rings=3, mat_idx=M_DUR)
        else:
            # Plump smooth deep-red rambutan heap overflowing the basket!
            add_ovoid_fruit_g(bm, (bx, 1.15, bz), 0.29, 0.18, 0.28, segs=6, rings=3, mat_idx=M_RAM)

    # 3 Produce Crates on the upper rear shelf + 2 ground woven durian baskets in front of counter
    for cx_cr, uv_cr in ((-1.75, UV_QL20_CRATE_DURIAN), (-0.52, UV_QL20_CRATE_RAMBUTAN), (0.72, UV_QL20_CRATE_BANANA)):
        add_box_g(bm, (cx_cr, 1.24, -0.58), (0.98, 0.30, 0.48), uv_cr, M_TIMB, uv_top=uv_cr, uv_side=UV_QL20_TIMBER_POST)
    for gx_b, g_kind in ((-1.45, "durian"), (0.45, "rambutan")):
        add_cyl_g(bm, (gx_b, 0.19, 1.38), 0.24, 0.31, 0.38, axis_g="Y", segs=6, mat_idx=M_TIMB, uv_box=UV_QL20_BAMBOO_WEAVE, cap_bot=False, cap_top=True)
        if g_kind == "durian":
            add_ovoid_fruit_g(bm, (gx_b - 0.06, 0.45, 1.37), 0.145, 0.175, 0.135, segs=6, rings=3, mat_idx=M_DUR)
            add_ovoid_fruit_g(bm, (gx_b + 0.10, 0.43, 1.41), 0.125, 0.150, 0.120, segs=6, rings=3, mat_idx=M_DUR)
        else:
            add_ovoid_fruit_g(bm, (gx_b, 0.43, 1.38), 0.27, 0.17, 0.26, segs=6, rings=3, mat_idx=M_RAM)

    # 5. Hanging Durian & Rambutan Clusters Dangling Under the Front Eave Purlin (Z = +1.34, Y = 1.88..2.34)
    hanging_specs = [
        (-2.05, "durian"),
        (-1.05, "rambutan"),
        ( 0.05, "durian"),
        ( 1.05, "rambutan"),
    ]
    for (hx, hkind) in hanging_specs:
        add_strut_g(bm, (hx, 2.34, +1.34), (hx, 2.02, +1.34), 0.012, 4, UV_QL20_CORD_DARK, M_TIMB)
        if hkind == "durian":
            add_ovoid_fruit_g(bm, (hx, 1.88, +1.34), 0.125, 0.165, 0.120, segs=6, rings=3, mat_idx=M_DUR)
        else:
            add_ovoid_fruit_g(bm, (hx, 1.92, +1.34), 0.155, 0.135, 0.150, segs=6, rings=3, mat_idx=M_RAM)

    # 6. Rustic Wooden Vendor Stool & Small Side Weighing Stand on Right Bay (X = +2.15..+2.55)
    # Wooden stool (seat + 4 legs + lower rung)
    sx, sz = +2.25, +0.42
    add_box_g(bm, (sx, 0.46, sz), (0.38, 0.045, 0.34), UV_QL20_TIMBER_PLANKS, M_TIMB)
    for dx in (-0.14, +0.14):
        for dz in (-0.12, +0.12):
            add_box_g(bm, (sx + dx, 0.22, sz + dz), (0.045, 0.44, 0.045), UV_QL20_TIMBER_POST, M_TIMB, skip_bottom=True)
    # Compact roadside hanging-scale post / vendor side box
    add_box_g(bm, (+2.28, 0.32, -0.78), (0.72, 0.64, 0.54), UV_QL20_CRATE_WDURIAN, M_TIMB, uv_top=UV_QL20_TIMBER_PLANKS, skip_bottom=True)

    bm.normal_update()
    obj = bm_to_object("Prop_VN_DurianFruitStall", bm, mats, smooth=False)

    bev = tku.apply_bevel_weighted_normals(
        obj, width_m=0.014, angle_limit_deg=35.0,
        only_materials={"mat_tp_stall_timber_bamboo"},
        min_edge_len_m=0.45, max_edge_count=18,
    )
    ao = tku.bake_vertex_ao_and_dirt(obj, dirt_height_m=0.80, dirt_min=0.58, ao_samples=16, ao_dist_m=1.80, ao_strength=0.40)

    out_path = os.path.join(PROPS_DIR, "prop_vn_durian_fruit_stall.glb")
    res = tku.export_toe3_glb([obj], out_path, tex_uri_map=TEX_URI_MAP_S18)
    patch_glb_materials(
        out_path,
        {
            "mat_tp_stall_timber_bamboo": {"baseColorFactor": [0.82, 0.81, 0.78, 1.0], "roughnessFactor": 0.84, "normalScale": 0.36},
            "mat_tp_stall_canopy_tin": {"baseColorFactor": [0.80, 0.79, 0.77, 1.0], "roughnessFactor": 0.82, "metallicFactor": 0.04, "normalScale": 0.36},
            "mat_tp_stall_green_roof": {"baseColorFactor": [0.80, 0.80, 0.78, 1.0], "normalScale": 0.38},
            "mat_tp_stall_durian_olive": {"baseColorFactor": [0.145, 0.215, 0.052, 1.0], "roughnessFactor": 0.78, "metallicFactor": 0.0},
            "mat_tp_stall_rambutan_red": {"baseColorFactor": [0.360, 0.044, 0.036, 1.0], "roughnessFactor": 0.72, "metallicFactor": 0.0},
        },
    )
    res["bytes"] = os.path.getsize(out_path)
    res["bevel"] = bev
    res["ao"] = ao
    assert res["tris"] <= 950, f"prop_vn_durian_fruit_stall tris={res['tris']} > 950"
    print(f"  [DURIAN_STALL] bev={bev} | ao={ao}")
    return res


# ===========================================================================
# 4. hero_tanphu_bus_station.glb (<= 2,800 tris, 24.0m x 14.0m x 7.6m, -0.5m foundation)
#    Ben Xe Tan Phu regional coach terminal w/ curved drive-through coach canopy (Y>=6.0m, Z=+0.2..+6.4)!
# ===========================================================================
def build_04_hero_tanphu_bus_station() -> dict:
    tku.clear_blender_scene()

    m_sc = tku.make_external_pbr_mat(
        "mat_tp_bus_stucco_tin",
        albedo_path="vn_rev63_street_chaos_albedo.jpg",
        normal_path="vn_rev63_street_chaos_normal.png",
        roughness=0.84,
        metallic=0.04,
        normal_strength=0.36,
    )
    m_conc = tku.make_external_pbr_mat(
        "mat_tp_bus_conc_steel",
        albedo_path="vn_km04_bridge_river_albedo.jpg",
        normal_path="vn_km04_bridge_river_normal.png",
        orm_path="vn_km04_bridge_river_orm.png",
        roughness=0.86,
        metallic=0.0,
        normal_strength=0.36,
    )
    m_roof = tku.make_external_pbr_mat(
        "mat_tp_bus_clay_roof",
        albedo_path="vn_materials_roof_albedo.jpg",
        normal_path="vn_materials_roof_normal.png",
        orm_path="vn_materials_roof_orm.png",
        roughness=0.84,
        metallic=0.0,
        normal_strength=0.38,
    )
    m_trim = tku.make_external_pbr_mat(
        "mat_tp_bus_canopy_trim",
        albedo_path="vn_bonnuoc_architectural_trim_albedo.jpg",
        roughness=0.66,
        metallic=0.08,
    )
    m_glass = tku.make_reflective_glass_mat(
        "mat_tp_bus_reflective_glass",
        tint=(0.08, 0.16, 0.21, 1.0),
        roughness=0.09,
        metallic=0.18,
    )

    mats = [m_sc, m_conc, m_roof, m_trim, m_glass]
    M_SC, M_CONC, M_ROOF, M_TRIM, M_GLASS = 0, 1, 2, 3, 4

    bm = bmesh.new()

    # Exact Frozen Footprint & Clearances:
    # - Overall: X in [-12.0, +12.0] (24.0 m), Z in [-7.0, +7.0] (14.0 m), Y in [-0.50, +7.58]
    # - Rear 1-2F Ticket Office & Waiting Wing: X in [-11.5, +11.5], Z in [-6.8, +0.12] (front face + sills strictly <= +0.20 m!)
    # - Front Drive-Through Coach Bay: Z in [+0.20, +6.20] (6.00 m >= 5.80 m clear width!) along local X,
    #   supported ONLY by rear wall (Z <= +0.20) & 4 outer columns at X in {-11.4, -3.8, +3.8, +11.4}, Z = +6.40!
    #   Canopy underside soffit strictly at Y >= 6.08 m (>= 6.00 m clear drive-through height!)

    # 1. Rear Ticket Office Wing Concrete Foundation Plinth (-0.50..+0.26 m, strictly Z in [-6.80..+0.18])
    y_fl = 0.26
    add_tiled_box_x(
        bm, (0.0, -0.12, -3.31), (23.00, 0.76, 6.98), n_bays_x=6,
        uv_front=UV_BR_MOSS_CONC, mat_idx=M_CONC, uv_back=UV_BR_MOSS_CONC,
        uv_side=UV_BR_MOSS_CONC, uv_top=UV_BR_PLAZA_STONE, skip_bottom=False,
    )

    # 2. Rear 1-2F Cream/Ochre Plaster Ticket Office & Waiting Wing (X in [-11.40..+11.40], Z in [-6.68..+0.08], Y = 0.26..6.16)
    wx0, wx1 = -11.40, +11.40
    wz0, wz1 = -6.68, +0.08
    ww, wd, wh = wx1 - wx0, wz1 - wz0, 5.90  # Y = 0.26..6.16 m
    wcx, wcz = 0.0, 0.5 * (wz0 + wz1)

    # Sealed ceiling top slab of 2F wing (prevents any sky leak above 2F windows!)
    add_quad_g(bm, (wx0, 6.16, wz1), (wx1, 6.16, wz1), (wx1, 6.16, wz0), (wx0, 6.16, wz0), UV_BR_CLEAN_CONC, M_CONC)

    # Front (+Z = +0.08 m) main wing wall with TRUE 3D punched recessed windows (sill overhang 0.08m -> max Z = +0.16 <= +0.20!)
    # 1F: Left ticket office window, center glazed waiting-hall portal, right parcel/dispatch window
    # 2F: 4 crisp recessed operations office windows
    add_wall_with_openings_g(
        bm, (wx0, y_fl, wz1), ww, wh, "+Z", UV_SC_STUCCO_OCHRE, M_SC,
        openings=[
            {"u_c": 3.40,  "v_c": 1.75, "w": 3.00, "h": 1.55, "depth": 0.16, "mullions": 2, "sill_overhang": 0.08},
            {"u_c": 11.40, "v_c": 1.48, "w": 4.40, "h": 2.45, "depth": 0.18, "mullions": 3, "sill_overhang": 0.06, "lintel": True},
            {"u_c": 19.40, "v_c": 1.75, "w": 3.00, "h": 1.55, "depth": 0.16, "mullions": 2, "sill_overhang": 0.08},
            {"u_c": 3.40,  "v_c": 4.48, "w": 2.80, "h": 1.35, "depth": 0.16, "mullions": 2, "sill_overhang": 0.08},
            {"u_c": 8.60,  "v_c": 4.48, "w": 2.60, "h": 1.35, "depth": 0.16, "mullions": 2, "sill_overhang": 0.08},
            {"u_c": 14.20, "v_c": 4.48, "w": 2.60, "h": 1.35, "depth": 0.16, "mullions": 2, "sill_overhang": 0.08},
            {"u_c": 19.40, "v_c": 4.48, "w": 2.80, "h": 1.35, "depth": 0.16, "mullions": 2, "sill_overhang": 0.08},
        ],
        mat_jamb_idx=M_CONC, mat_frame_idx=M_ROOF, mat_glass_idx=M_GLASS,
        uv_jamb=UV_BR_CLEAN_CONC, uv_frame=UV_ROOF_DARK_STEEL, uv_sill=UV_BR_CLEAN_CONC,
        max_tile_w=4.0,
    )
    # Rear (-Z = -6.68 m) wall with 1F + 2F recessed windows
    add_wall_with_openings_g(
        bm, (wx1, y_fl, wz0), ww, wh, "-Z", UV_SC_STUCCO_OCHRE, M_SC,
        openings=[
            {"u_c": 6.40,  "v_c": 1.85, "w": 2.80, "h": 1.35, "depth": 0.15, "mullions": 1},
            {"u_c": 16.40, "v_c": 1.85, "w": 2.80, "h": 1.35, "depth": 0.15, "mullions": 1},
            {"u_c": 11.40, "v_c": 4.48, "w": 3.60, "h": 1.30, "depth": 0.15, "mullions": 1},
        ],
        mat_jamb_idx=M_CONC, mat_frame_idx=M_ROOF, mat_glass_idx=M_GLASS,
        uv_jamb=UV_BR_CLEAN_CONC, uv_frame=UV_ROOF_DARK_STEEL, uv_sill=UV_BR_CLEAN_CONC,
        max_tile_w=4.4,
    )
    # Side (-X = -11.40 & +X = +11.40) walls with recessed windows
    add_wall_with_openings_g(
        bm, (wx0, y_fl, wz0), wd, wh, "-X", UV_SC_STUCCO_OCHRE, M_SC,
        openings=[
            {"u_c": wd * 0.5, "v_c": 1.85, "w": 2.20, "h": 1.30, "depth": 0.15, "mullions": 1},
            {"u_c": wd * 0.5, "v_c": 4.48, "w": 2.20, "h": 1.30, "depth": 0.15, "mullions": 1},
        ],
        mat_jamb_idx=M_CONC, mat_frame_idx=M_ROOF, mat_glass_idx=M_GLASS,
        uv_jamb=UV_BR_CLEAN_CONC, uv_frame=UV_ROOF_DARK_STEEL, uv_sill=UV_BR_CLEAN_CONC,
        max_tile_w=3.6,
    )
    add_wall_with_openings_g(
        bm, (wx1, y_fl, wz1), wd, wh, "+X", UV_SC_STUCCO_OCHRE, M_SC,
        openings=[
            {"u_c": wd * 0.5, "v_c": 1.85, "w": 2.20, "h": 1.30, "depth": 0.15, "mullions": 1},
            {"u_c": wd * 0.5, "v_c": 4.48, "w": 2.20, "h": 1.30, "depth": 0.15, "mullions": 1},
        ],
        mat_jamb_idx=M_CONC, mat_frame_idx=M_ROOF, mat_glass_idx=M_GLASS,
        uv_jamb=UV_BR_CLEAN_CONC, uv_frame=UV_ROOF_DARK_STEEL, uv_sill=UV_BR_CLEAN_CONC,
        max_tile_w=3.6,
    )

    # Architectural horizontal 2F stringcourse molding, ceramic tile dado & structural wall pilasters (Z <= +0.18 m!)
    add_tiled_box_x(bm, (0.0, y_fl + 0.42, wz0 - 0.03), (22.88, 0.84, 0.06), n_bays_x=6, uv_front=UV_SC_TILE_DADO, mat_idx=M_SC, skip_bottom=True)
    for px_p in (-11.40, -3.80, +3.80, +11.40):
        # Engaged pilasters along front wall strictly Z in [-0.08..+0.18] aligning with front canopy columns!
        add_box_g(bm, (px_p, 3.22, +0.06), (0.44, 5.94, 0.24), UV_BR_CLEAN_CONC, M_CONC, skip_bottom=True)
    # Sealed mid-floor cornice band (Y = 3.22..3.42, Z in [-6.78..+0.18] — strictly <= +0.18 m!)
    add_tiled_box_x(bm, (0.0, 3.32, +0.11), (22.96, 0.20, 0.14), n_bays_x=6, uv_front=UV_BR_CLEAN_CONC, mat_idx=M_CONC, skip_bottom=False)
    add_tiled_box_x(bm, (0.0, 3.32, wz0 - 0.06), (22.96, 0.20, 0.12), n_bays_x=6, uv_front=UV_BR_CLEAN_CONC, mat_idx=M_CONC, skip_bottom=False)
    # Sealed upper eave cornice soffit around rear/sides of 2F wing (Y = 6.06..6.24 m, zero sky slivers!)
    add_tiled_box_x(bm, (0.0, 6.15, wcz), (23.30, 0.18, 7.12), n_bays_x=6, uv_front=UV_BR_CLEAN_CONC, mat_idx=M_CONC, uv_back=UV_BR_CLEAN_CONC, uv_side=UV_BR_CLEAN_CONC, uv_top=UV_BR_CLEAN_CONC, skip_bottom=False)

    # 3. Terracotta Clay-Tile Pitched Accent Roof Capping Rear 2F Wing (Y = 6.20..7.22 m, watertight gable ends!)
    y_w_eave = 6.22
    y_w_ridge = 7.20
    add_sloped_roof_z(
        bm, -11.75, +11.75, y_w_eave, +0.20, y_w_ridge, -3.30, 0.10,
        UV_ROOF_CLAY_TILE, UV_BR_CLEAN_CONC, UV_ROOF_CLAY_TILE,
        mat_top=M_ROOF, mat_bot=M_CONC, mat_edge=M_ROOF, n_bays_x=6,
    )
    add_sloped_roof_z(
        bm, -11.75, +11.75, y_w_ridge, -3.30, y_w_eave, -6.95, 0.10,
        UV_ROOF_CLAY_TILE, UV_BR_CLEAN_CONC, UV_ROOF_CLAY_TILE,
        mat_top=M_ROOF, mat_bot=M_CONC, mat_edge=M_ROOF, n_bays_x=6,
    )
    # Sealed solid gable triangles at X = -11.40 and X = +11.40 (outward + inward faces so 0 sky leaks!)
    add_tri_g(bm, (-11.40, y_w_eave - 0.04, -6.68), (-11.40, y_w_eave - 0.04, +0.08), (-11.40, y_w_ridge - 0.04, -3.30), UV_SC_STUCCO_OCHRE, M_SC)
    add_tri_g(bm, (-11.34, y_w_eave - 0.04, +0.08), (-11.34, y_w_eave - 0.04, -6.68), (-11.34, y_w_ridge - 0.04, -3.30), UV_BR_CLEAN_CONC, M_CONC)
    add_tri_g(bm, (+11.40, y_w_eave - 0.04, +0.08), (+11.40, y_w_eave - 0.04, -6.68), (+11.40, y_w_ridge - 0.04, -3.30), UV_SC_STUCCO_OCHRE, M_SC)
    add_tri_g(bm, (+11.34, y_w_eave - 0.04, -6.68), (+11.34, y_w_eave - 0.04, +0.08), (+11.34, y_w_ridge - 0.04, -3.30), UV_BR_CLEAN_CONC, M_CONC)
    # Ridge cap beam
    add_tiled_box_x(bm, (0.0, y_w_ridge + 0.02, -3.30), (23.54, 0.12, 0.26), n_bays_x=6, uv_front=UV_ROOF_DARK_STEEL, mat_idx=M_ROOF, uv_top=UV_ROOF_DARK_STEEL)

    # 4. Four Outer Beveled Concrete/Steel Canopy Columns STRICTLY at X in {-11.4, -3.8, +3.8, +11.4}, Z = +6.40!
    #    Column width = 0.40 m -> inner Z face = +6.20 m (leaves Z in [+0.20..+6.20] = 6.00 m >= 5.80 m clear!)
    col_xs = (-11.40, -3.80, +3.80, +11.40)
    col_z = 6.40
    for cx_c in col_xs:
        # Individual subsurface concrete footing (-0.50..+0.00 m)
        add_box_g(bm, (cx_c, -0.25, col_z), (0.56, 0.50, 0.56), UV_BR_MOSS_CONC, M_CONC, skip_bottom=False)
        # Yellow/black safety bumper plinth at coach wheel height (Y = 0.00..0.96 m, Z in [+6.21..+6.59])
        add_box_g(bm, (cx_c, 0.48, col_z), (0.44, 0.96, 0.38), UV_SC_BUMPER_YB, M_SC, skip_bottom=True)
        # Beveled warm cream concrete structural column shaft (Y = 0.96..6.18 m)
        add_box_g(bm, (cx_c, 3.57, col_z), (0.38, 5.22, 0.36), UV_TRIM_CREAM, M_TRIM, skip_bottom=True)
        # Column head capital plate cleanly seating the front longitudinal canopy beam at Y >= 6.08 m!
        add_box_g(bm, (cx_c, 6.18, col_z), (0.52, 0.20, 0.48), UV_TRIM_NAVY_ALU, M_TRIM)

    # 5. Sweeping Curved Corrugated Steel Drive-Through Coach Bay Canopy (X in [-12.0..+12.0], Z in [-0.10..+7.00])
    #    STRICT CLEARANCE: Sealed soffit underside & all canopy beams strictly at Y >= 6.08 m (>= 6.00 m)!
    #    Arch profile along Z: 5 smooth faceted barrel-vault chord segments rising gracefully from Y=6.24 at Z=0.0
    #    to peak Y=7.56 at Z=+3.50 and gently down to Y=6.24 at Z=+6.95 (underside soffit = top - 0.16 m >= 6.08 m!)
    z_pts = [-0.08, 1.32, 2.75, 4.25, 5.65, 6.96]
    y_top_pts = [6.30, 7.12, 7.56, 7.54, 7.04, 6.28]
    canopy_thick = 0.16  # Min underside Y = 6.28 - 0.16 = 6.12 m (>= 6.00 m!)
    n_x_bays = 4
    bx_step = 24.0 / float(n_x_bays)

    for seg_i in range(len(z_pts) - 1):
        za, zb = z_pts[seg_i], z_pts[seg_i + 1]
        ya, yb = y_top_pts[seg_i], y_top_pts[seg_i + 1]
        for bi in range(n_x_bays):
            xa = -12.0 + bi * bx_step
            xb = xa + bx_step
            # Top corrugated teal/blue roof surface (+Y outward)
            add_quad_g(bm, (xa, yb, zb), (xb, yb, zb), (xb, ya, za), (xa, ya, za), UV_BR_TEAL_CORR, M_CONC)
            # Sealed underside fluted-silver aluminum soffit (-Y facing coach bay below — ZERO sky slivers!)
            add_quad_g(bm, (xa, ya - canopy_thick, za), (xb, ya - canopy_thick, za), (xb, yb - canopy_thick, zb), (xa, yb - canopy_thick, zb), UV_TRIM_FLUTED_SILV, M_TRIM)
        # Closed left (-X = -12.0) and right (+X = +12.0) curved arch side rims!
        add_quad_g(bm, (-12.0, ya - canopy_thick, za), (-12.0, yb - canopy_thick, zb), (-12.0, yb, zb), (-12.0, ya, za), UV_TRIM_NAVY_ALU, M_TRIM)
        add_quad_g(bm, (+12.0, yb - canopy_thick, zb), (+12.0, ya - canopy_thick, za), (+12.0, ya, za), (+12.0, yb, zb), UV_TRIM_NAVY_ALU, M_TRIM)

    # Seal curved arch tympanum end-bulkheads at X = -12.0 and X = +12.0 above Y = 6.12 m (BOTH outer AND inner faces!)
    # Keeps curved roof volume 100% closed with ZERO sky slivers visible from inside the coach bay under backface culling!
    for end_x, is_right in ((-11.98, False), (+11.98, True)):
        in_x = end_x + (0.04 if not is_right else -0.04)
        for seg_i in range(len(z_pts) - 1):
            za, zb = z_pts[seg_i], z_pts[seg_i + 1]
            ya, yb = y_top_pts[seg_i] - canopy_thick, y_top_pts[seg_i + 1] - canopy_thick
            if ya > 6.14 or yb > 6.14:
                y0_a = 6.12
                if not is_right:
                    # Outer (-X) & Inner (+X facing into coach bay)
                    add_quad_g(bm, (end_x, y0_a, za), (end_x, y0_a, zb), (end_x, yb, zb), (end_x, ya, za), UV_TRIM_FLUTED_SILV, M_TRIM)
                    add_quad_g(bm, (in_x, y0_a, zb), (in_x, y0_a, za), (in_x, ya, za), (in_x, yb, zb), UV_TRIM_FLUTED_SILV, M_TRIM)
                else:
                    # Outer (+X) & Inner (-X facing into coach bay)
                    add_quad_g(bm, (end_x, y0_a, zb), (end_x, y0_a, za), (end_x, ya, za), (end_x, yb, zb), UV_TRIM_FLUTED_SILV, M_TRIM)
                    add_quad_g(bm, (in_x, y0_a, za), (in_x, y0_a, zb), (in_x, yb, zb), (in_x, ya, za), UV_TRIM_FLUTED_SILV, M_TRIM)

    # Front (+Z = +6.96 m) neutral architectural frieze fascia panel (Y = 6.10..6.96 m, 0 real brands, 0 political!)
    add_tiled_box_x(
        bm, (0.0, 6.53, +6.94), (24.00, 0.86, 0.12), n_bays_x=6,
        uv_front=UV_TRIM_NAVY_ALU, mat_idx=M_TRIM, uv_back=UV_TRIM_FLUTED_SILV,
        uv_side=UV_TRIM_NAVY_ALU, uv_top=UV_TRIM_NAVY_ALU, uv_bottom=UV_TRIM_FLUTED_SILV, skip_bottom=False,
    )
    # Clean horizontal cream-gold accent trim band across front fascia (neutral architectural stripe!)
    add_tiled_box_x(bm, (0.0, 6.24, +6.98), (23.80, 0.14, 0.04), n_bays_x=6, uv_front=UV_TRIM_CREAM, mat_idx=M_TRIM, skip_bottom=False)
    # Longitudinal front & rear steel tie beams at soffit level (Y = 6.08..6.26 m, strictly >= 6.08 m!)
    add_tiled_box_x(bm, (0.0, 6.17, col_z), (23.60, 0.18, 0.24), n_bays_x=6, uv_front=UV_ROOF_DARK_STEEL, mat_idx=M_ROOF, skip_bottom=False)
    # 4 transverse curved tie-beams under vault at column axes (Y = 6.08..6.22 m, strictly >= 6.08 m!)
    for cx_c in col_xs:
        add_tiled_box_z(bm, (cx_c, 6.15, 3.22), (0.20, 0.14, 6.24), n_bays_z=2, uv_side=UV_ROOF_DARK_STEEL, mat_idx=M_ROOF, skip_bottom=False)
    # 6 warm recessed canopy bay light frames flush on soffit (Y >= 6.80 m!)
    for lx in (-7.60, 0.0, +7.60):
        for lz in (+2.10, +4.80):
            add_box_g(bm, (lx, 7.12, lz), (1.35, 0.06, 0.48), UV_TRIM_CREAM, M_TRIM)

    bm.normal_update()
    obj = bm_to_object("Hero_TanPhu_BusStation", bm, mats, smooth=False)

    bev = tku.apply_bevel_weighted_normals(
        obj, width_m=0.018, angle_limit_deg=35.0,
        only_materials={"mat_tp_bus_conc_steel", "mat_tp_bus_canopy_trim"},
        min_edge_len_m=0.55, max_edge_count=36,
    )
    ao = tku.bake_vertex_ao_and_dirt(obj, dirt_height_m=0.95, dirt_min=0.58, ao_samples=16, ao_dist_m=2.20, ao_strength=0.40)

    # MECHANICAL CLEARANCE SELF-ASSERTION:
    # Drive-through coach bay Z in [+0.25..+6.15] (5.90m >= 5.80m clear!), 0.05 < Y < 6.00 MUST BE 100% EMPTY!
    for v in obj.data.vertices:
        gx, gy, gz = v.co.x, v.co.z, -v.co.y
        if (0.25 <= gz <= 6.15) and (0.05 < gy < 6.00):
            raise AssertionError(f"Bus station coach bay clearance violation at ({gx:.3f}, {gy:.3f}, {gz:.3f})!")

    out_path = os.path.join(HEROES_DIR, "hero_tanphu_bus_station.glb")
    res = tku.export_toe3_glb([obj], out_path, tex_uri_map=TEX_URI_MAP_S18)
    patch_glb_materials(
        out_path,
        {
            "mat_tp_bus_stucco_tin": {"baseColorFactor": [0.83, 0.82, 0.80, 1.0], "roughnessFactor": 0.84, "metallicFactor": 0.04, "normalScale": 0.36},
            "mat_tp_bus_conc_steel": {"baseColorFactor": [0.81, 0.80, 0.78, 1.0], "normalScale": 0.36},
            "mat_tp_bus_clay_roof": {"baseColorFactor": [0.82, 0.80, 0.78, 1.0], "normalScale": 0.38},
            "mat_tp_bus_canopy_trim": {"baseColorFactor": [0.80, 0.80, 0.79, 1.0], "roughnessFactor": 0.66, "metallicFactor": 0.08},
            "mat_tp_bus_reflective_glass": {"baseColorFactor": [0.08, 0.16, 0.21, 1.0], "roughnessFactor": 0.09, "metallicFactor": 0.18},
        },
    )
    res["bytes"] = os.path.getsize(out_path)
    res["bevel"] = bev
    res["ao"] = ao
    assert res["tris"] <= 2800, f"hero_tanphu_bus_station tris={res['tris']} > 2800"
    print(f"  [BUS_STATION] bev={bev} | ao={ao} | CLEARANCE_CHECK=PASS (Z=[+0.25..+6.15], Y>=6.00)")
    return res


# ===========================================================================
# 5. hero_tanphu_market_hall.glb (<= 2,600 tris, 26.0m x 16.0m x 8.5m, -0.5m foundation)
#    Nha Long Cho Tan Phu: terracotta-and-slate-blue twin-gable highland market hall w/ recessed clerestory glass!
# ===========================================================================
def build_05_hero_tanphu_market_hall() -> dict:
    tku.clear_blender_scene()

    m_sc = tku.make_external_pbr_mat(
        "mat_tp_mkt_stucco_slate",
        albedo_path="vn_rev63_street_chaos_albedo.jpg",
        normal_path="vn_rev63_street_chaos_normal.png",
        roughness=0.84,
        metallic=0.04,
        normal_strength=0.36,
    )
    m_conc = tku.make_external_pbr_mat(
        "mat_tp_mkt_arcade_conc",
        albedo_path="vn_km04_bridge_river_albedo.jpg",
        normal_path="vn_km04_bridge_river_normal.png",
        orm_path="vn_km04_bridge_river_orm.png",
        roughness=0.86,
        metallic=0.0,
        normal_strength=0.36,
    )
    m_roof = tku.make_external_pbr_mat(
        "mat_tp_mkt_terra_tile",
        albedo_path="vn_materials_roof_albedo.jpg",
        normal_path="vn_materials_roof_normal.png",
        orm_path="vn_materials_roof_orm.png",
        roughness=0.84,
        metallic=0.0,
        normal_strength=0.38,
    )
    m_crates = tku.make_external_pbr_mat(
        "mat_tp_mkt_produce_crates",
        albedo_path="vn_ql20_rubber_bark_albedo.jpg",
        normal_path="vn_ql20_rubber_bark_normal.png",
        roughness=0.82,
        metallic=0.0,
        normal_strength=0.36,
    )
    m_glass = tku.make_reflective_glass_mat(
        "mat_tp_mkt_clerestory_glass",
        tint=(0.08, 0.16, 0.21, 1.0),
        roughness=0.09,
        metallic=0.18,
    )

    mats = [m_sc, m_conc, m_roof, m_crates, m_glass]
    M_SC, M_CONC, M_ROOF, M_CRAT, M_GLASS = 0, 1, 2, 3, 4

    bm = bmesh.new()

    # Exact Frozen Footprint: X in [-13.0, +13.0] (26.0m), Z in [-8.0, +8.0] (16.0m), Y in [-0.50, +8.48]
    y_fl = 0.34

    # 1. Raised Market Plinth Descending to Y = -0.50 m + Broad Central Entrance Steps (+Z)
    add_tiled_box_x(
        bm, (0.0, -0.08, -0.25), (25.60, 0.84, 15.10), n_bays_x=6,
        uv_front=UV_BR_MOSS_CONC, mat_idx=M_CONC, uv_back=UV_BR_MOSS_CONC,
        uv_side=UV_BR_MOSS_CONC, uv_top=UV_BR_PLAZA_STONE, skip_bottom=False,
    )
    # Entrance steps at central arched portal (Z = +7.30..+7.96 m)
    add_tiled_box_x(bm, (0.0, 0.08, +7.78), (7.60, 0.18, 0.36), n_bays_x=2, uv_front=UV_BR_CLEAN_CONC, mat_idx=M_CONC, uv_top=UV_BR_PLAZA_STONE)
    add_tiled_box_x(bm, (0.0, 0.24, +7.48), (7.60, 0.16, 0.28), n_bays_x=2, uv_front=UV_BR_CLEAN_CONC, mat_idx=M_CONC, uv_top=UV_BR_PLAZA_STONE)

    # 2. Beveled Concrete Market Columns & Perimeter Arcade Beams (Y = 0.34..4.35 m)
    #    Twin-gable bay rhythm: Left hall X in [-12.4..0.0], Right hall X in [0.0..+12.4]
    for cx_c in (-12.40, -6.20, -3.10, +3.10, +6.20, +12.40):
        for cz_c in (-7.20, +6.80):
            add_box_g(bm, (cx_c, y_fl + 0.44, cz_c), (0.56, 0.88, 0.56), UV_SC_TILE_DADO, M_SC, skip_bottom=True)
            add_box_g(bm, (cx_c, y_fl + 2.38, cz_c), (0.42, 3.04, 0.42), UV_BR_OCHRE_CONC, M_CONC, skip_bottom=True)
            add_box_g(bm, (cx_c, 4.28, cz_c), (0.56, 0.18, 0.56), UV_BR_CLEAN_CONC, M_CONC)
    # Side-wall mid columns + central valley-gutter support columns (X = 0.0, Z = -7.2, -2.4, +2.4)
    for cz_m in (-2.40, +2.40):
        for cx_s in (-12.40, 0.0, +12.40):
            add_box_g(bm, (cx_s, y_fl + 0.44, cz_m), (0.50, 0.88, 0.50), UV_SC_TILE_DADO, M_SC, skip_bottom=True)
            add_box_g(bm, (cx_s, y_fl + 2.38, cz_m), (0.38, 3.04, 0.38), UV_BR_OCHRE_CONC, M_CONC, skip_bottom=True)
    # Rear center valley column (X = 0.0, Z = -7.20)
    add_box_g(bm, (0.0, y_fl + 2.00, -7.20), (0.44, 4.00, 0.44), UV_BR_OCHRE_CONC, M_CONC, skip_bottom=True)

    # Perimeter arcade lintel spandrel beams & central valley girder box (Y = 3.92..4.42 m, sealed underside!)
    for cz_b in (-7.20, +6.80):
        add_tiled_box_x(bm, (0.0, 4.18, cz_b), (25.24, 0.50, 0.44), n_bays_x=6, uv_front=UV_BR_OCHRE_CONC, mat_idx=M_CONC, uv_back=UV_BR_OCHRE_CONC, skip_bottom=False)
    for cx_b in (-12.40, +12.40):
        add_tiled_box_z(bm, (cx_b, 4.18, -0.20), (0.46, 0.50, 14.44), n_bays_z=4, uv_side=UV_BR_OCHRE_CONC, mat_idx=M_CONC, skip_bottom=False)
    # Central valley girder terminates cleanly behind the arched entrance portal (Z <= +6.62) so it never protrudes into the arch!
    add_tiled_box_z(bm, (0.0, 4.18, -0.35), (0.46, 0.50, 13.86), n_bays_z=4, uv_side=UV_BR_OCHRE_CONC, mat_idx=M_CONC, skip_bottom=False)

    # Low waist-high ceramic-tiled market perimeter knee walls on rear & outer side bays
    for sx_w in (-9.30, -4.65, +4.65, +9.30):
        add_box_g(bm, (sx_w, y_fl + 0.48, -7.20), (2.70 if abs(sx_w) < 6 else 5.60, 0.96, 0.24), UV_SC_TILE_DADO, M_SC, skip_bottom=True)
    for sz_w in (-4.80, +4.60):
        for cx_s in (-12.40, +12.40):
            add_box_g(bm, (cx_s, y_fl + 0.48, sz_w), (0.24, 0.96, 4.20), UV_SC_TILE_DADO, M_SC, skip_bottom=True)

    # 3. Arched Concrete Entrance Portal Facing +Z (X in [-3.40..+3.40], Z = +6.75..+7.45 m, Y = 0.34..6.95 m)
    #    Flanking portal piers + 5-segment semicircular concrete arch header + pitched terracotta portal gable!
    for sx_p in (-3.10, +3.10):
        add_box_g(bm, (sx_p, 2.75, +7.08), (0.64, 4.82, 0.52), UV_BR_OCHRE_CONC, M_CONC, skip_bottom=True)
    # Arched opening spandrel above Y = 3.55 m using 4 crisp beveled arch haunch blocks
    add_tiled_box_x(bm, (0.0, 5.15, +7.08), (6.84, 1.56, 0.48), n_bays_x=2, uv_front=UV_BR_OCHRE_CONC, mat_idx=M_CONC, uv_back=UV_BR_OCHRE_CONC, skip_bottom=False)
    for sgn in (-1.0, +1.0):
        # Stepped arch haunch brackets giving a crisp authentic VN market arch silhouette!
        add_box_g(bm, (sgn * 2.48, 4.02, +7.08), (0.72, 0.78, 0.44), UV_BR_CLEAN_CONC, M_CONC, skip_bottom=False)
        add_box_g(bm, (sgn * 1.85, 4.26, +7.08), (0.62, 0.36, 0.44), UV_BR_CLEAN_CONC, M_CONC, skip_bottom=False)
    # Neutral unified blank teal market frieze panel mounted cleanly on portal spandrel (0 real brands!)
    add_tiled_box_x(bm, (0.0, 5.12, +7.35), (5.60, 0.92, 0.08), n_bays_x=1, uv_front=UV_SC_SIGN_TEAL, mat_idx=M_SC, uv_back=UV_BR_CLEAN_CONC, skip_bottom=False)
    # Portal triangular terracotta gable cap (double-sided sealed front & back faces!)
    add_tri_g(bm, (-3.42, 5.93, +7.32), (+3.42, 5.93, +7.32), (0.0, 7.12, +7.32), UV_BR_OCHRE_CONC, M_CONC)
    add_tri_g(bm, (+3.42, 5.93, +6.84), (-3.42, 5.93, +6.84), (0.0, 7.12, +6.84), UV_BR_OCHRE_CONC, M_CONC)
    add_sloped_roof_x(bm, -3.78, 0.0, 5.84, 7.22, +6.68, +7.56, 0.12, UV_ROOF_CLAY_TILE, UV_BR_CLEAN_CONC, UV_ROOF_CLAY_TILE, M_ROOF, M_CONC, M_ROOF, n_bays_z=1)
    add_sloped_roof_x(bm, 0.0, +3.78, 7.22, 5.84, +6.68, +7.56, 0.12, UV_ROOF_CLAY_TILE, UV_BR_CLEAN_CONC, UV_ROOF_CLAY_TILE, M_ROOF, M_CONC, M_ROOF, n_bays_z=1)

    # 4. Shaded 4.2 m Outer Front Eave Overhang Flanking the Portal (Z = +6.80 -> +8.00 m, Y = 4.20 -> 3.38 m!)
    for (xa, xb) in ((-12.85, -3.45), (+3.45, +12.85)):
        add_sloped_roof_z(
            bm, xa, xb, 3.38, +8.00, 4.20, +6.76, 0.08,
            UV_ROOF_CLAY_TILE, UV_BR_CLEAN_CONC, UV_ROOF_DARK_STEEL,
            mat_top=M_ROOF, mat_bot=M_CONC, mat_edge=M_ROOF, n_bays_x=3,
        )
        # Diagonal eave support brackets
        for px_e in (xa + 0.85, 0.5 * (xa + xb), xb - 0.85):
            add_strut_g(bm, (px_e, 3.15, +6.84), (px_e, 3.44, +7.82), 0.036, 4, UV_ROOF_DARK_STEEL, M_ROOF)

    # 5. Twin-Gable Slate-Blue & Terracotta Highland Market Hall Roofs + Raised Ventilated Clerestory Ridges!
    #    Left Hall centered at X = -6.30 m (X in [-13.00 .. 0.00]), Right Hall at X = +6.30 m (X in [0.00 .. +13.00])
    #    Main pitched slate-blue corrugated slopes (Z in [-7.95..+7.15], Y = 4.38 -> 6.72 m, watertight double-shelled!)
    #    Watertight central valley soffit & gable end seals -> ZERO sky holes from ANY angle!
    hall_specs = [
        # (x_out, x_ridge, x_mid_gutter)
        (-13.00, -6.30,  0.00),
        (  0.00, +6.30, +13.00),
    ]
    y_eave_h = 4.38
    y_cl_bot = 6.56
    y_cl_top = 7.40
    y_ridge_h = 8.42
    z_roof_b, z_roof_f = -7.95, +7.15
    z_gable_b, z_gable_f = -7.20, +6.80

    for (x_l, x_r_cen, x_r) in hall_specs:
        # Left slope (x_l -> x_r_cen - 1.35) & Right slope (x_r_cen + 1.35 -> x_r) leaving raised clerestory monitor gap!
        # Extend slopes slightly inward past clerestory curb (to x_r_cen +- 1.25) so ZERO seam slivers exist!
        add_sloped_roof_x(
            bm, x_l, x_r_cen - 1.25, y_eave_h, y_cl_bot, z_roof_b, z_roof_f, 0.10,
            UV_SC_BLUE_TIN, UV_ROOF_ZINC_CORR, UV_ROOF_DARK_STEEL,
            mat_top=M_SC, mat_bot=M_ROOF, mat_edge=M_ROOF, n_bays_z=3,
        )
        add_sloped_roof_x(
            bm, x_r_cen + 1.25, x_r, y_cl_bot, y_eave_h, z_roof_b, z_roof_f, 0.10,
            UV_SC_BLUE_TIN, UV_ROOF_ZINC_CORR, UV_ROOF_DARK_STEEL,
            mat_top=M_SC, mat_bot=M_ROOF, mat_edge=M_ROOF, n_bays_z=3,
        )

        # Sealed Front (+Z = +6.80) & Rear (-Z = -7.20) Twin Gable Pediment Walls (BOTH outer AND inner faces!)
        # Trapezoidal lower gable (Y = 4.32..y_cl_bot) + upper gable triangle (y_cl_top..y_ridge_h)
        g_xl = max(-12.42, x_l)
        g_xr = min(+12.42, x_r)
        for gz_p, outward_pz in ((z_gable_f, True), (z_gable_b, False)):
            z_in = gz_p - 0.14 if outward_pz else gz_p + 0.14
            if outward_pz:
                add_quad_g(bm, (g_xl, 4.32, gz_p), (g_xr, 4.32, gz_p), (x_r_cen + 1.35, y_cl_bot, gz_p), (x_r_cen - 1.35, y_cl_bot, gz_p), UV_SC_STUCCO_OCHRE, M_SC)
                add_quad_g(bm, (g_xr, 4.32, z_in), (g_xl, 4.32, z_in), (x_r_cen - 1.35, y_cl_bot, z_in), (x_r_cen + 1.35, y_cl_bot, z_in), UV_BR_CLEAN_CONC, M_CONC)
                # Clerestory louver end bulkhead
                add_quad_g(bm, (x_r_cen - 1.35, y_cl_bot - 0.08, gz_p), (x_r_cen + 1.35, y_cl_bot - 0.08, gz_p), (x_r_cen + 1.35, y_cl_top + 0.04, gz_p), (x_r_cen - 1.35, y_cl_top + 0.04, gz_p), UV_SC_LOUVER, M_SC)
                add_quad_g(bm, (x_r_cen + 1.35, y_cl_bot - 0.08, z_in), (x_r_cen - 1.35, y_cl_bot - 0.08, z_in), (x_r_cen - 1.35, y_cl_top + 0.04, z_in), (x_r_cen + 1.35, y_cl_top + 0.04, z_in), UV_BR_CLEAN_CONC, M_CONC)
                # Upper clerestory gable peak
                add_tri_g(bm, (x_r_cen - 1.45, y_cl_top, gz_p), (x_r_cen + 1.45, y_cl_top, gz_p), (x_r_cen, y_ridge_h - 0.05, gz_p), UV_SC_RED_TIN, M_SC)
                add_tri_g(bm, (x_r_cen + 1.45, y_cl_top, z_in), (x_r_cen - 1.45, y_cl_top, z_in), (x_r_cen, y_ridge_h - 0.05, z_in), UV_ROOF_ZINC_CORR, M_ROOF)
            else:
                add_quad_g(bm, (g_xr, 4.32, gz_p), (g_xl, 4.32, gz_p), (x_r_cen - 1.35, y_cl_bot, gz_p), (x_r_cen + 1.35, y_cl_bot, gz_p), UV_SC_STUCCO_OCHRE, M_SC)
                add_quad_g(bm, (g_xl, 4.32, z_in), (g_xr, 4.32, z_in), (x_r_cen + 1.35, y_cl_bot, z_in), (x_r_cen - 1.35, y_cl_bot, z_in), UV_BR_CLEAN_CONC, M_CONC)
                add_quad_g(bm, (x_r_cen + 1.35, y_cl_bot - 0.08, gz_p), (x_r_cen - 1.35, y_cl_bot - 0.08, gz_p), (x_r_cen - 1.35, y_cl_top + 0.04, gz_p), (x_r_cen + 1.35, y_cl_top + 0.04, gz_p), UV_SC_LOUVER, M_SC)
                add_quad_g(bm, (x_r_cen - 1.35, y_cl_bot - 0.08, z_in), (x_r_cen + 1.35, y_cl_bot - 0.08, z_in), (x_r_cen + 1.35, y_cl_top + 0.04, z_in), (x_r_cen - 1.35, y_cl_top + 0.04, z_in), UV_BR_CLEAN_CONC, M_CONC)
                add_tri_g(bm, (x_r_cen + 1.45, y_cl_top, gz_p), (x_r_cen - 1.45, y_cl_top, gz_p), (x_r_cen, y_ridge_h - 0.05, gz_p), UV_SC_RED_TIN, M_SC)
                add_tri_g(bm, (x_r_cen - 1.45, y_cl_top, z_in), (x_r_cen + 1.45, y_cl_top, z_in), (x_r_cen, y_ridge_h - 0.05, z_in), UV_ROOF_ZINC_CORR, M_ROOF)

        # Raised Ventilated Clerestory Side Walls (X = x_r_cen +- 1.35, Z in [-7.18..+6.78], Y = 6.48..7.42)
        # With TRUE 3D recessed reflective clerestory glass windows (roughness 0.09 <= 0.12) + inner sealed wall backing!
        cl_d = z_gable_f - z_gable_b
        cl_h = y_cl_top - (y_cl_bot - 0.08)
        # Left side (-X facing) of clerestory monitor
        add_wall_with_openings_g(
            bm, (x_r_cen - 1.35, y_cl_bot - 0.08, z_gable_b), cl_d, cl_h, "-X", UV_SC_LOUVER, M_SC,
            openings=[
                {"u_c": 3.50,  "v_c": cl_h * 0.52, "w": 4.20, "h": 0.62, "depth": 0.13, "mullions": 2, "sill_overhang": 0.04, "lintel": False},
                {"u_c": 10.50, "v_c": cl_h * 0.52, "w": 4.20, "h": 0.62, "depth": 0.13, "mullions": 2, "sill_overhang": 0.04, "lintel": False},
            ],
            mat_jamb_idx=M_CONC, mat_frame_idx=M_ROOF, mat_glass_idx=M_GLASS,
            uv_jamb=UV_BR_CLEAN_CONC, uv_frame=UV_ROOF_DARK_STEEL, uv_sill=UV_BR_CLEAN_CONC,
            max_tile_w=4.5,
        )
        # Inner sealed soffit backing inside clerestory monitor (prevents sky slivers when looking UP inside market!)
        add_quad_g(bm, (x_r_cen - 1.18, y_cl_bot - 0.08, z_gable_f), (x_r_cen - 1.18, y_cl_bot - 0.08, z_gable_b), (x_r_cen - 1.18, y_cl_top + 0.04, z_gable_b), (x_r_cen - 1.18, y_cl_top + 0.04, z_gable_f), UV_BR_CLEAN_CONC, M_CONC)
        # Right side (+X facing) of clerestory monitor
        add_wall_with_openings_g(
            bm, (x_r_cen + 1.35, y_cl_bot - 0.08, z_gable_f), cl_d, cl_h, "+X", UV_SC_LOUVER, M_SC,
            openings=[
                {"u_c": 3.50,  "v_c": cl_h * 0.52, "w": 4.20, "h": 0.62, "depth": 0.13, "mullions": 2, "sill_overhang": 0.04, "lintel": False},
                {"u_c": 10.50, "v_c": cl_h * 0.52, "w": 4.20, "h": 0.62, "depth": 0.13, "mullions": 2, "sill_overhang": 0.04, "lintel": False},
            ],
            mat_jamb_idx=M_CONC, mat_frame_idx=M_ROOF, mat_glass_idx=M_GLASS,
            uv_jamb=UV_BR_CLEAN_CONC, uv_frame=UV_ROOF_DARK_STEEL, uv_sill=UV_BR_CLEAN_CONC,
            max_tile_w=4.5,
        )
        add_quad_g(bm, (x_r_cen + 1.18, y_cl_bot - 0.08, z_gable_b), (x_r_cen + 1.18, y_cl_bot - 0.08, z_gable_f), (x_r_cen + 1.18, y_cl_top + 0.04, z_gable_f), (x_r_cen + 1.18, y_cl_top + 0.04, z_gable_b), UV_BR_CLEAN_CONC, M_CONC)

        # Upper Terracotta-Red Pitched Clerestory Ridge Roof (overhanging the glass clerestory!)
        add_sloped_roof_x(
            bm, x_r_cen - 1.85, x_r_cen, y_cl_top - 0.06, y_ridge_h, z_roof_b + 0.25, z_roof_f - 0.15, 0.09,
            UV_ROOF_CLAY_TILE, UV_ROOF_ZINC_CORR, UV_ROOF_DARK_STEEL,
            mat_top=M_ROOF, mat_bot=M_ROOF, mat_edge=M_ROOF, n_bays_z=3,
        )
        add_sloped_roof_x(
            bm, x_r_cen, x_r_cen + 1.85, y_ridge_h, y_cl_top - 0.06, z_roof_b + 0.25, z_roof_f - 0.15, 0.09,
            UV_ROOF_CLAY_TILE, UV_ROOF_ZINC_CORR, UV_ROOF_DARK_STEEL,
            mat_top=M_ROOF, mat_bot=M_ROOF, mat_edge=M_ROOF, n_bays_z=3,
        )
        # Ridge flashing cap
        add_tiled_box_z(bm, (x_r_cen, y_ridge_h + 0.02, -0.35), (0.36, 0.10, 14.70), n_bays_z=3, uv_side=UV_ROOF_DARK_STEEL, mat_idx=M_ROOF, uv_top=UV_ROOF_DARK_STEEL)

    # Watertight Central Valley Gutter Box (X = 0.0, Y = 4.24..4.52 m, sealing between the twin gables!)
    add_tiled_box_z(bm, (0.0, 4.38, -0.40), (0.64, 0.26, 15.10), n_bays_z=3, uv_side=UV_ROOF_DARK_STEEL, mat_idx=M_ROOF, uv_top=UV_ROOF_ZINC_CORR, skip_bottom=False)

    # 6. Interior & Exterior Vendor Stall Counters + Highland Produce Crate Arrays!
    # Interior twin aisles
    interior_stalls = [
        (-7.40, -3.60, 6.20, UV_QL20_CRATES_LEFT),
        (+7.40, -3.60, 6.20, UV_QL20_CRATES_RIGHT),
        (-7.40, +1.80, 6.20, UV_QL20_CRATES_RIGHT),
        (+7.40, +1.80, 6.20, UV_QL20_CRATES_LEFT),
    ]
    for (sx_c, sz_c, sw_c, cuv) in interior_stalls:
        add_tiled_box_x(bm, (sx_c, y_fl + 0.42, sz_c), (sw_c, 0.84, 1.32), n_bays_x=2, uv_front=UV_SC_TILE_DADO, mat_idx=M_SC, uv_back=UV_SC_TILE_DADO, uv_top=UV_BR_CLEAN_CONC, skip_bottom=True)
        add_tiled_box_x(bm, (sx_c, y_fl + 1.04, sz_c), (sw_c - 0.55, 0.40, 0.92), n_bays_x=2, uv_front=cuv, mat_idx=M_CRAT, uv_back=cuv, uv_top=cuv, skip_bottom=True)
    # Shaded exterior front-flank vendor tables tucked cleanly under the 4.2 m front eave (Z = +7.35 m)
    for (sx_e, cuv) in ((-8.10, UV_QL20_CRATES_LEFT), (+8.10, UV_QL20_CRATES_RIGHT)):
        add_tiled_box_x(bm, (sx_e, y_fl + 0.38, +7.25), (4.60, 0.76, 0.86), n_bays_x=2, uv_front=UV_SC_TILE_DADO, mat_idx=M_SC, uv_top=UV_BR_CLEAN_CONC, skip_bottom=True)
        add_tiled_box_x(bm, (sx_e, y_fl + 0.94, +7.25), (4.20, 0.36, 0.68), n_bays_x=2, uv_front=cuv, mat_idx=M_CRAT, uv_top=cuv, skip_bottom=True)

    bm.normal_update()
    obj = bm_to_object("Hero_TanPhu_MarketHall", bm, mats, smooth=False)

    bev = tku.apply_bevel_weighted_normals(
        obj, width_m=0.018, angle_limit_deg=35.0,
        only_materials={"mat_tp_mkt_arcade_conc"},
        min_edge_len_m=0.60, max_edge_count=44,
    )
    ao = tku.bake_vertex_ao_and_dirt(obj, dirt_height_m=0.95, dirt_min=0.58, ao_samples=16, ao_dist_m=2.40, ao_strength=0.42)

    out_path = os.path.join(HEROES_DIR, "hero_tanphu_market_hall.glb")
    res = tku.export_toe3_glb([obj], out_path, tex_uri_map=TEX_URI_MAP_S18)
    patch_glb_materials(
        out_path,
        {
            "mat_tp_mkt_stucco_slate": {"baseColorFactor": [0.83, 0.82, 0.80, 1.0], "roughnessFactor": 0.84, "metallicFactor": 0.04, "normalScale": 0.36},
            "mat_tp_mkt_arcade_conc": {"baseColorFactor": [0.82, 0.81, 0.77, 1.0], "normalScale": 0.36},
            "mat_tp_mkt_terra_tile": {"baseColorFactor": [0.82, 0.80, 0.78, 1.0], "normalScale": 0.38},
            "mat_tp_mkt_produce_crates": {"baseColorFactor": [0.84, 0.83, 0.82, 1.0], "roughnessFactor": 0.82, "normalScale": 0.36},
            "mat_tp_mkt_clerestory_glass": {"baseColorFactor": [0.08, 0.16, 0.21, 1.0], "roughnessFactor": 0.09, "metallicFactor": 0.18},
        },
    )
    res["bytes"] = os.path.getsize(out_path)
    res["bevel"] = bev
    res["ao"] = ao
    assert res["tris"] <= 2600, f"hero_tanphu_market_hall tris={res['tris']} > 2600"
    print(f"  [MARKET_HALL] bev={bev} | ao={ao}")
    return res


# ===========================================================================
# 6. hero_tanphu_cattien_gantry.glb (<= 1,800 tris, 17.6m x 2.2m x 8.6m, -0.6m footings)
#    Towering QCVN 41:2019 highway overhead directional gantry (clear |X|<7.6m, Y>=6.4m)!
# ===========================================================================
def build_06_hero_tanphu_cattien_gantry() -> dict:
    tku.clear_blender_scene()

    m_steel = tku.make_external_pbr_mat(
        "mat_tp_gantry_galv_steel",
        albedo_path="vn_bonnuoc_qcvn_signs_albedo.jpg",
        roughness=0.56,
        metallic=0.30,
    )
    m_conc = tku.make_external_pbr_mat(
        "mat_tp_gantry_concrete",
        albedo_path="vn_materials_roof_albedo.jpg",
        normal_path="vn_materials_roof_normal.png",
        orm_path="vn_materials_roof_orm.png",
        roughness=0.88,
        metallic=0.0,
        normal_strength=0.35,
    )
    # QCVN 41:2019 green highway signboard (sRGB <= 0.65, matte-satin roughness 0.46 >= 0.45!)
    m_qcvn_green = make_untextured_mat("mat_tp_qcvn_green", (0.018, 0.140, 0.062), roughness=0.46, metallic=0.05)
    m_qcvn_white = make_untextured_mat("mat_tp_qcvn_cream_white", (0.62, 0.63, 0.60), roughness=0.52, metallic=0.04)
    m_qcvn_yellow = make_untextured_mat("mat_tp_qcvn_route_yellow", (0.64, 0.48, 0.036), roughness=0.50, metallic=0.05)
    m_qcvn_blue = make_untextured_mat("mat_tp_qcvn_prov_blue", (0.028, 0.120, 0.280), roughness=0.50, metallic=0.05)

    mats = [m_steel, m_conc, m_qcvn_green, m_qcvn_white, m_qcvn_yellow, m_qcvn_blue]
    M_STEEL, M_CONC, M_GREEN, M_WHITE, M_YELLOW, M_BLUE = 0, 1, 2, 3, 4, 5

    bm = bmesh.new()

    # Exact Frozen Clearances & Envelope:
    # - Overall: X in [-8.80, +8.80] (17.6 m), Z in [-1.10, +1.10] (2.2 m), Y in [-0.60, +8.60]
    # - Support truss legs & footings STRICTLY at |X| >= 7.60 m (X in [-8.80..-7.64] and [+7.64..+8.80])
    # - Overhead truss & QCVN green signboards STRICTLY at Y >= 6.40 m (Y in [6.44..8.58])
    plinth_cx = 8.22  # width 1.14 m -> X in [7.65 .. 8.79], strictly >= 7.65 m > 7.60 m!
    y_plinth_top = 0.85
    y_truss_bot = 6.50  # strut radius 0.052 -> min Y = 6.448 m >= 6.40 m!
    y_truss_top = 7.90
    z_truss_half = 0.40

    # 1. Twin Subsurface Concrete Footings (-0.60..+0.85 m) & 4-Chord Galvanized Vertical Lattice Towers
    for side in (-1.0, +1.0):
        px = side * plinth_cx
        add_box_g(bm, (px, 0.125, 0.0), (1.14, 1.45, 1.24), UV_ROOF_OLIVE_CONC, M_CONC, skip_bottom=False)
        add_box_g(bm, (px, y_plinth_top + 0.04, 0.0), (0.94, 0.08, 1.04), UV_QCVN_GALV_STEEL, M_STEEL)

        cx_in = px - side * 0.42   # |cx_in| = 7.80 m, radius 0.055 -> inner face at 7.745 m > 7.60 m!
        cx_out = px + side * 0.42  # |cx_out| = 8.64 m, radius 0.055 -> outer face at 8.695 m < 8.80 m!
        for cx_c in (cx_in, cx_out):
            for cz_c in (-z_truss_half, +z_truss_half):
                add_strut_g(bm, (cx_c, y_plinth_top + 0.06, cz_c), (cx_c, y_truss_top + 0.25, cz_c), 0.055, 5, UV_QCVN_GALV_STEEL, M_STEEL)

        # Horizontal tie rings & alternating Warren lattice diagonals (5 vertical bays)
        bay_ys = [y_plinth_top + 0.15 + k * ((y_truss_top - y_plinth_top - 0.15) / 5.0) for k in range(6)]
        for ki, yb in enumerate(bay_ys):
            add_strut_g(bm, (cx_in, yb, -z_truss_half), (cx_out, yb, -z_truss_half), 0.028, 4, UV_QCVN_GALV_STEEL, M_STEEL)
            add_strut_g(bm, (cx_in, yb, +z_truss_half), (cx_out, yb, +z_truss_half), 0.028, 4, UV_QCVN_GALV_STEEL, M_STEEL)
            add_strut_g(bm, (cx_in, yb, -z_truss_half), (cx_in, yb, +z_truss_half), 0.028, 4, UV_QCVN_GALV_STEEL, M_STEEL)
            add_strut_g(bm, (cx_out, yb, -z_truss_half), (cx_out, yb, +z_truss_half), 0.028, 4, UV_QCVN_GALV_STEEL, M_STEEL)
            if ki < len(bay_ys) - 1:
                yn = bay_ys[ki + 1]
                if ki % 2 == 0:
                    add_strut_g(bm, (cx_in, yb, +z_truss_half), (cx_out, yn, +z_truss_half), 0.025, 4, UV_QCVN_GALV_STEEL, M_STEEL)
                    add_strut_g(bm, (cx_out, yb, -z_truss_half), (cx_in, yn, -z_truss_half), 0.025, 4, UV_QCVN_GALV_STEEL, M_STEEL)
                    add_strut_g(bm, (cx_out, yb, -z_truss_half), (cx_out, yn, +z_truss_half), 0.025, 4, UV_QCVN_GALV_STEEL, M_STEEL)
                else:
                    add_strut_g(bm, (cx_out, yb, +z_truss_half), (cx_in, yn, +z_truss_half), 0.025, 4, UV_QCVN_GALV_STEEL, M_STEEL)
                    add_strut_g(bm, (cx_in, yb, -z_truss_half), (cx_out, yn, -z_truss_half), 0.025, 4, UV_QCVN_GALV_STEEL, M_STEEL)
                    add_strut_g(bm, (cx_out, yb, +z_truss_half), (cx_out, yn, -z_truss_half), 0.025, 4, UV_QCVN_GALV_STEEL, M_STEEL)

    # 2. Horizontal 4-Chord Galvanized Overhead Lattice Truss (X in [-8.70..+8.70], Y = 6.50..7.90 m!)
    for yc in (y_truss_bot, y_truss_top):
        for zc in (-z_truss_half, +z_truss_half):
            add_strut_g(bm, (-8.70, yc, zc), (+8.70, yc, zc), 0.052, 5, UV_QCVN_GALV_STEEL, M_STEEL)
    n_span_bays = 10
    span_xs = [-7.80 + k * (15.60 / float(n_span_bays)) for k in range(n_span_bays + 1)]
    for ki, sx in enumerate(span_xs):
        add_strut_g(bm, (sx, y_truss_bot, -z_truss_half), (sx, y_truss_top, -z_truss_half), 0.028, 4, UV_QCVN_GALV_STEEL, M_STEEL)
        add_strut_g(bm, (sx, y_truss_bot, +z_truss_half), (sx, y_truss_top, +z_truss_half), 0.028, 4, UV_QCVN_GALV_STEEL, M_STEEL)
        add_strut_g(bm, (sx, y_truss_bot, -z_truss_half), (sx, y_truss_bot, +z_truss_half), 0.025, 4, UV_QCVN_GALV_STEEL, M_STEEL)
        add_strut_g(bm, (sx, y_truss_top, -z_truss_half), (sx, y_truss_top, +z_truss_half), 0.025, 4, UV_QCVN_GALV_STEEL, M_STEEL)
        if ki < len(span_xs) - 1:
            sn = span_xs[ki + 1]
            if ki % 2 == 0:
                add_strut_g(bm, (sx, y_truss_bot, +z_truss_half), (sn, y_truss_top, +z_truss_half), 0.025, 4, UV_QCVN_GALV_STEEL, M_STEEL)
                add_strut_g(bm, (sx, y_truss_top, -z_truss_half), (sn, y_truss_bot, -z_truss_half), 0.025, 4, UV_QCVN_GALV_STEEL, M_STEEL)
            else:
                add_strut_g(bm, (sx, y_truss_top, +z_truss_half), (sn, y_truss_bot, +z_truss_half), 0.025, 4, UV_QCVN_GALV_STEEL, M_STEEL)
                add_strut_g(bm, (sx, y_truss_bot, -z_truss_half), (sn, y_truss_top, -z_truss_half), 0.025, 4, UV_QCVN_GALV_STEEL, M_STEEL)

    # 3. TWO Crisp QCVN 41:2019 Green Highway Directional Signboards (Y = 6.44..8.46 m, strictly >= 6.44 m!)
    #    Left Board (-3.45 m): Left-turn arrow chevron (DT.774B / VQG Cat Tien) — 100% neutral geometric QCVN graphics!
    #    Right Board (+3.45 m): Straight-ahead arrow chevron (QL.20 / Madagui - Da Lat) — 100% neutral!
    z_board = z_truss_half + 0.14
    board_specs = [
        (-3.45, 5.40, True),
        (+3.45, 5.40, False),
    ]
    for (bcx, bw, is_left_turn) in board_specs:
        bh = 2.00
        bcy = 7.45  # bottom = 6.45 m (>= 6.40 m clear!), top = 8.45 m (<= 8.60 m!)
        # Galvanized riveted aluminum backplate
        add_box_g(bm, (bcx, bcy, z_board - 0.04), (bw, bh, 0.06), UV_QCVN_GALV_STEEL, M_STEEL)
        # QCVN green highway reflective panel (matte-satin roughness 0.46)
        add_box_g(bm, (bcx, bcy, z_board + 0.015), (bw - 0.06, bh - 0.06, 0.05), (0.0, 0.0, 1.0, 1.0), M_GREEN, skip_back=True)

        # Raised 3D white border frame + horizontal QCVN divider rule
        zf = z_board + 0.046
        bt = 0.072
        add_box_g(bm, (bcx, bcy + bh * 0.5 - 0.11, zf), (bw - 0.22, bt, 0.018), (0.0, 0.0, 1.0, 1.0), M_WHITE, skip_back=True)
        add_box_g(bm, (bcx, bcy - bh * 0.5 + 0.11, zf), (bw - 0.22, bt, 0.018), (0.0, 0.0, 1.0, 1.0), M_WHITE, skip_back=True)
        add_box_g(bm, (bcx - bw * 0.5 + 0.11, bcy, zf), (bt, bh - 0.22, 0.018), (0.0, 0.0, 1.0, 1.0), M_WHITE, skip_back=True)
        add_box_g(bm, (bcx + bw * 0.5 - 0.11, bcy, zf), (bt, bh - 0.22, 0.018), (0.0, 0.0, 1.0, 1.0), M_WHITE, skip_back=True)
        add_box_g(bm, (bcx, bcy - 0.16, zf), (bw - 0.52, 0.050, 0.018), (0.0, 0.0, 1.0, 1.0), M_WHITE, skip_back=True)

        if is_left_turn:
            # DT.774B Provincial Blue Route Badge + Geometric Destination Line Bars
            add_box_g(bm, (bcx - 1.50, bcy + 0.48, zf), (1.16, 0.40, 0.022), (0.0, 0.0, 1.0, 1.0), M_BLUE, skip_back=True)
            add_box_g(bm, (bcx + 0.62, bcy + 0.54, zf), (2.35, 0.19, 0.018), (0.0, 0.0, 1.0, 1.0), M_WHITE, skip_back=True)
            add_box_g(bm, (bcx + 0.42, bcy + 0.18, zf), (1.95, 0.15, 0.018), (0.0, 0.0, 1.0, 1.0), M_WHITE, skip_back=True)
            # Bold 3D Raised QCVN Left-Turn Arrow Chevron (<-) in lower register!
            # Vertical stem + horizontal left arm + bold left-pointing triangular chevron arrowhead
            add_box_g(bm, (bcx + 0.35, bcy - 0.65, zf), (0.17, 0.36, 0.018), (0.0, 0.0, 1.0, 1.0), M_WHITE, skip_back=True)
            add_box_g(bm, (bcx - 0.08, bcy - 0.52, zf), (0.94, 0.17, 0.018), (0.0, 0.0, 1.0, 1.0), M_WHITE, skip_back=True)
            add_tri_g(
                bm,
                (bcx - 0.52, bcy - 0.78, zf + 0.012),
                (bcx - 0.52, bcy - 0.26, zf + 0.012),
                (bcx - 0.96, bcy - 0.52, zf + 0.012),
                (0.0, 0.0, 1.0, 1.0), M_WHITE,
            )
        else:
            # QL.20 National Yellow Route Shield + Geometric Destination Line Bars
            add_box_g(bm, (bcx - 1.50, bcy + 0.48, zf), (1.18, 0.40, 0.022), (0.0, 0.0, 1.0, 1.0), M_YELLOW, skip_back=True)
            add_box_g(bm, (bcx + 0.64, bcy + 0.54, zf), (2.40, 0.19, 0.018), (0.0, 0.0, 1.0, 1.0), M_WHITE, skip_back=True)
            add_box_g(bm, (bcx + 0.44, bcy + 0.18, zf), (2.00, 0.15, 0.018), (0.0, 0.0, 1.0, 1.0), M_WHITE, skip_back=True)
            # Bold 3D Raised QCVN Straight-Ahead Arrow Chevron (^) in lower register!
            add_box_g(bm, (bcx, bcy - 0.64, zf), (0.18, 0.40, 0.018), (0.0, 0.0, 1.0, 1.0), M_WHITE, skip_back=True)
            add_tri_g(
                bm,
                (bcx - 0.32, bcy - 0.46, zf + 0.012),
                (bcx + 0.32, bcy - 0.46, zf + 0.012),
                (bcx, bcy - 0.21, zf + 0.012),
                (0.0, 0.0, 1.0, 1.0), M_WHITE,
            )

    # 4. Four Compact Overhead Sign Floodlamp Hoods strictly within Y <= 8.58 m and Z <= +1.08 m!
    for lx in (-4.80, -2.10, +2.10, +4.80):
        add_strut_g(bm, (lx, y_truss_top, z_truss_half), (lx, 8.54, z_truss_half + 0.16), 0.024, 4, UV_QCVN_GALV_STEEL, M_STEEL)
        add_strut_g(bm, (lx, 8.54, z_truss_half + 0.16), (lx, 8.50, z_truss_half + 0.56), 0.024, 4, UV_QCVN_GALV_STEEL, M_STEEL)
        add_box_g(bm, (lx, 8.44, z_truss_half + 0.60), (0.36, 0.12, 0.18), UV_QCVN_GALV_STEEL, M_STEEL)

    bm.normal_update()
    obj = bm_to_object("Hero_TanPhu_CatTien_Gantry", bm, mats, smooth=False)

    bev = tku.apply_bevel_weighted_normals(
        obj, width_m=0.016, angle_limit_deg=35.0,
        only_materials={"mat_tp_gantry_concrete"},
        min_edge_len_m=0.45, max_edge_count=24,
    )
    ao = tku.bake_vertex_ao_and_dirt(obj, dirt_height_m=0.95, dirt_min=0.56, ao_samples=16, ao_dist_m=1.80, ao_strength=0.38)

    # MECHANICAL CLEARANCE SELF-ASSERTION:
    # Support legs strictly |X| >= 7.60 m; overhead truss & signboards strictly Y >= 6.40 m!
    for v in obj.data.vertices:
        gx, gy, gz = v.co.x, v.co.z, -v.co.y
        if abs(gx) < 7.60 and gy < 6.40:
            raise AssertionError(f"Cat Tien gantry clearance violation at ({gx:.3f}, {gy:.3f}, {gz:.3f})!")
        if abs(gx) > 8.85 or abs(gz) > 1.15 or gy > 8.65 or gy < -0.65:
            raise AssertionError(f"Cat Tien gantry envelope violation at ({gx:.3f}, {gy:.3f}, {gz:.3f})!")

    out_path = os.path.join(HEROES_DIR, "hero_tanphu_cattien_gantry.glb")
    res = tku.export_toe3_glb([obj], out_path, tex_uri_map=TEX_URI_MAP_S18)
    patch_glb_materials(
        out_path,
        {
            "mat_tp_gantry_galv_steel": {"baseColorFactor": [0.78, 0.80, 0.81, 1.0], "roughnessFactor": 0.56, "metallicFactor": 0.30},
            "mat_tp_gantry_concrete": {"baseColorFactor": [0.80, 0.79, 0.77, 1.0], "normalScale": 0.35},
            "mat_tp_qcvn_green": {"baseColorFactor": [0.018, 0.140, 0.062, 1.0], "roughnessFactor": 0.46, "metallicFactor": 0.05},
            "mat_tp_qcvn_cream_white": {"baseColorFactor": [0.62, 0.63, 0.60, 1.0], "roughnessFactor": 0.52, "metallicFactor": 0.04},
            "mat_tp_qcvn_route_yellow": {"baseColorFactor": [0.64, 0.48, 0.036, 1.0], "roughnessFactor": 0.50, "metallicFactor": 0.05},
            "mat_tp_qcvn_prov_blue": {"baseColorFactor": [0.028, 0.120, 0.280, 1.0], "roughnessFactor": 0.50, "metallicFactor": 0.05},
        },
    )
    res["bytes"] = os.path.getsize(out_path)
    res["bevel"] = bev
    res["ao"] = ao
    assert res["tris"] <= 1800, f"hero_tanphu_cattien_gantry tris={res['tris']} > 1800"
    print(f"  [CATTIEN_GANTRY] bev={bev} | ao={ao} | CLEARANCE_CHECK=PASS (|X|>=7.60, Y>=6.40)")
    return res


# ===========================================================================
# MATHEMATICAL GLTF BACKFACE-CULLING & OUTWARD WINDING AUDIT
# ===========================================================================
def _read_glb_tris_with_mats(glb_path: str):
    with open(glb_path, "rb") as f:
        data = f.read()
    json_len, _ = struct.unpack_from("<I4s", data, 12)
    gltf = json.loads(data[20:20 + json_len].decode("utf-8"))
    bin_off = 20 + json_len
    bin_len, _ = struct.unpack_from("<I4s", data, bin_off)
    bin_data = data[bin_off + 8:bin_off + 8 + bin_len]

    mats = [m.get("name", "") for m in gltf.get("materials", [])]
    tris = []
    for mesh in gltf.get("meshes", []):
        for prim in mesh.get("primitives", []):
            mname = mats[prim["material"]] if "material" in prim and prim["material"] < len(mats) else ""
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
                tris.append((pts[idxs[k]], pts[idxs[k + 1]], pts[idxs[k + 2]], mname))
    return tris


def audit_stage18_outward_normals(results: list) -> None:
    """Mathematically verify Godot Forward Mobile backface-culling outward winding on architectural Stage-18 GLBs."""
    print("\n=== STAGE-18 BACKFACE-CULLING & OUTWARD WINDING AUDIT ===")
    for r in results:
        fname = os.path.basename(r["path"])
        if fname.startswith(("tree_", "forest_")):
            continue
        tris = _read_glb_tris_with_mats(r["path"])
        bad = []
        glass_checked = 0
        roof_up = 0
        roof_dn = 0
        for (v0, v1, v2, mname) in tris:
            n_raw = (v1 - v0).cross(v2 - v0)
            if n_raw.length < 1e-6:
                continue
            n = n_raw.normalized()
            cen = (v0 + v1 + v2) / 3.0

            if "glass" in mname:
                glass_checked += 1
                if fname == "hero_tanphu_bus_station.glb":
                    if abs(cen.z - (-0.08)) < 0.12 and n.z < 0.85:
                        bad.append(f"bus +Z glass inverted at {tuple(round(c,2) for c in cen)}")
                    elif abs(cen.z - (-6.53)) < 0.12 and n.z > -0.85:
                        bad.append(f"bus -Z glass inverted at {tuple(round(c,2) for c in cen)}")
                    elif cen.x < -11.0 and n.x > -0.85:
                        bad.append(f"bus -X glass inverted at {tuple(round(c,2) for c in cen)}")
                    elif cen.x > 11.0 and n.x < 0.85:
                        bad.append(f"bus +X glass inverted at {tuple(round(c,2) for c in cen)}")
                elif fname == "hero_tanphu_market_hall.glb":
                    if abs(cen.x - (-7.52)) < 0.20 or abs(cen.x - 5.08) < 0.20:
                        if n.x > -0.85:
                            bad.append(f"market -X clerestory glass inverted at {tuple(round(c,2) for c in cen)}")
                    elif abs(cen.x - (-5.08)) < 0.20 or abs(cen.x - 7.52) < 0.20:
                        if n.x < 0.85:
                            bad.append(f"market +X clerestory glass inverted at {tuple(round(c,2) for c in cen)}")

            # Check sloped roof top vs underside normal balance
            if fname in ("hero_tanphu_bus_station.glb", "hero_tanphu_market_hall.glb") and cen.y > 4.25 and 0.60 < abs(n.y) < 0.995:
                if n.y > 0.0:
                    roof_up += 1
                else:
                    roof_dn += 1

        if roof_up > 0 and roof_dn == 0:
            bad.append(f"missing underside roof soffit faces (up={roof_up}, dn={roof_dn})")
        assert not bad, f"[WINDING FAIL] {fname}: {bad[:8]}"
        print(f"  [WINDING PASS] {fname:36s} | glass_tris={glass_checked:2d} | roof_up/dn={roof_up}/{roof_dn} | inverted=0")


# ===========================================================================
# CYCLES BACKFACE-CULLED MULTI-ANGLE QA CONTACT SHEETS (_staging/world_vn_qa/)
# ===========================================================================
def _setup_cycles_scene(scene, w: int, h: int, samples: int = 24, cyan_sky: bool = False):
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = samples
    scene.cycles.use_denoising = True
    scene.cycles.transparent_max_bounces = 12
    scene.render.resolution_x = w
    scene.render.resolution_y = h
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGBA"
    scene.view_settings.view_transform = "AgX"
    try:
        scene.view_settings.look = "AgX - Medium High Contrast"
    except Exception:
        pass
    scene.view_settings.exposure = -0.25 if not cyan_sky else 0.0

    if scene.world is None:
        scene.world = bpy.data.worlds.new("QA_S18_World")
    if scene.world.node_tree is None:
        scene.world.use_nodes = True
    wnt = scene.world.node_tree
    wnt.nodes.clear()
    w_out = wnt.nodes.new("ShaderNodeOutputWorld")
    w_bg = wnt.nodes.new("ShaderNodeBackground")
    if cyan_sky:
        # Vivid cyan sky so ANY single-sided backface sliver glows unmistakably!
        w_bg.inputs["Color"].default_value = (0.16, 0.62, 0.98, 1.0)
        w_bg.inputs["Strength"].default_value = 1.45
    else:
        w_sky = wnt.nodes.new("ShaderNodeTexSky")
        try:
            w_sky.sky_type = "SINGLE_SCATTERING"
        except Exception:
            w_sky.sky_type = "PREETHAM"
        if hasattr(w_sky, "sun_disc"):
            w_sky.sun_disc = False
        if hasattr(w_sky, "sun_elevation"):
            w_sky.sun_elevation = math.radians(38.0)
        if hasattr(w_sky, "sun_rotation"):
            w_sky.sun_rotation = math.radians(-35.0)
        w_bg.inputs["Strength"].default_value = 0.65
        wnt.links.new(w_sky.outputs["Color"], w_bg.inputs["Color"])
    wnt.links.new(w_bg.outputs["Background"], w_out.inputs["Surface"])


def _apply_godot_shader_emulation_in_cycles(enable_backface_cull: bool = True, foliage_cutoff: float = 0.28):
    """Emulate Godot Forward Mobile single-sided backface culling on opaque meshes + MASK alphaCutoff on foliage."""
    for mat in bpy.data.materials:
        if mat.node_tree is None:
            continue
        nt_m = mat.node_tree
        bsdf = next((n for n in nt_m.nodes if n.type == "BSDF_PRINCIPLED"), None)
        out_n = next((n for n in nt_m.nodes if n.type == "OUTPUT_MATERIAL"), None)
        if bsdf is None or out_n is None:
            continue
        is_fol = ("canopy_mask" in mat.name) or (not mat.use_backface_culling)
        if is_fol and bsdf.inputs["Alpha"].is_linked:
            src_a = bsdf.inputs["Alpha"].links[0].from_socket
            for lk in list(bsdf.inputs["Alpha"].links):
                nt_m.links.remove(lk)
            gt = nt_m.nodes.new("ShaderNodeMath")
            gt.operation = "GREATER_THAN"
            gt.inputs[1].default_value = float(foliage_cutoff)
            nt_m.links.new(src_a, gt.inputs[0])
            nt_m.links.new(gt.outputs["Value"], bsdf.inputs["Alpha"])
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


def _render_grid_sheet(entries: list, cols: int, rows: int, tile_w: int, tile_h: int, out_png: str, cyan_sky: bool = False):
    canvas = np.zeros((rows * tile_h, cols * tile_w, 4), dtype=np.float32)
    tmp_dir = tempfile.mkdtemp(prefix="bsvn_s18_qa_")
    try:
        for idx, ent in enumerate(entries):
            tku.clear_blender_scene()
            scene = bpy.context.scene
            _setup_cycles_scene(scene, tile_w, tile_h, samples=ent.get("samples", 24), cyan_sky=cyan_sky)

            bpy.ops.import_scene.gltf(filepath=ent["path"])
            _apply_godot_shader_emulation_in_cycles(enable_backface_cull=True, foliage_cutoff=0.28)

            bpy.ops.mesh.primitive_plane_add(size=180.0, location=(0.0, 0.0, -0.002))
            floor = bpy.context.active_object
            fmat = bpy.data.materials.new("QA_Floor")
            if fmat.node_tree is None:
                fmat.use_nodes = True
            fbsdf = fmat.node_tree.nodes.get("Principled BSDF")
            gc = ent.get("ground", (0.20, 0.20, 0.19))
            fbsdf.inputs["Base Color"].default_value = (gc[0], gc[1], gc[2], 1.0)
            fbsdf.inputs["Roughness"].default_value = 0.88
            floor.data.materials.append(fmat)

            sun_d = bpy.data.lights.new("QA_Sun", type="SUN")
            sun_d.energy = 3.4
            sun_d.angle = math.radians(1.6)
            sun_d.color = (1.0, 0.96, 0.90)
            sun_o = bpy.data.objects.new("QA_Sun", sun_d)
            bpy.context.collection.objects.link(sun_o)
            sr = ent.get("sun_rot", (44.0, 12.0, -35.0))
            sun_o.rotation_euler = Euler((math.radians(sr[0]), math.radians(sr[1]), math.radians(sr[2])), "XYZ")

            cam_d = bpy.data.cameras.new("QA_Cam")
            cam_d.lens = float(ent.get("lens", 40.0))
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
        out_img = bpy.data.images.new("QA_S18_Sheet", width=cols * tile_w, height=rows * tile_h, alpha=True)
        out_img.pixels.foreach_set(canvas.ravel())
        out_img.filepath_raw = out_png
        out_img.file_format = "PNG"
        out_img.save()
        bpy.data.images.remove(out_img)
        print(f"[QA SHEET] Saved {cols*tile_w}x{rows*tile_h} Cycles sheet -> {out_png}")
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)


def render_all_qa_sheets() -> None:
    # 1. All 6 Stage-18 GLBs hero 3/4 overview (3x2 = 1920x1080)
    kit_entries = [
        {"path": os.path.join(FOLIAGE_DIR, "tree_vn_orchard_durian_rambutan.glb"), "cam_g": (11.5, 4.2, 12.0),  "tgt_g": (0.0, 4.8, 0.0), "lens": 38.0, "ground": (0.28, 0.14, 0.08)},
        {"path": os.path.join(FOLIAGE_DIR, "forest_vn_orchard_grove_3t.glb"),      "cam_g": (14.5, 5.2, 19.0),  "tgt_g": (0.0, 4.8, 0.0), "lens": 36.0, "ground": (0.28, 0.14, 0.08)},
        {"path": os.path.join(PROPS_DIR,   "prop_vn_durian_fruit_stall.glb"),      "cam_g": (4.8, 2.2, 6.4),    "tgt_g": (0.0, 1.4, 0.0), "lens": 42.0, "ground": (0.26, 0.16, 0.10)},
        {"path": os.path.join(HEROES_DIR,  "hero_tanphu_bus_station.glb"),         "cam_g": (19.5, 6.2, 22.0),  "tgt_g": (0.0, 3.6, 0.5), "lens": 36.0, "ground": (0.18, 0.19, 0.19)},
        {"path": os.path.join(HEROES_DIR,  "hero_tanphu_market_hall.glb"),         "cam_g": (21.0, 6.8, 23.0),  "tgt_g": (0.0, 4.0, 0.5), "lens": 36.0, "ground": (0.20, 0.20, 0.19)},
        {"path": os.path.join(HEROES_DIR,  "hero_tanphu_cattien_gantry.glb"),      "cam_g": (10.5, 3.8, 17.5),  "tgt_g": (0.0, 4.8, 0.0), "lens": 36.0, "ground": (0.14, 0.14, 0.15)},
    ]
    _render_grid_sheet(kit_entries, cols=3, rows=2, tile_w=640, tile_h=540, out_png=QA_KIT_SHEET, cyan_sky=False)

    # 2. Backface-Culled Upward & Clearance Check against bright cyan sky (2x2 = 1920x1080)
    #    Verifies ZERO single-sided backface sky slivers on Bus Station canopy/soffits & Market Hall twin-gables!
    bf_entries = [
        # TL: Bus Station street-level upward view looking INTO the curved coach bay soffit & 2F cornice!
        {"path": os.path.join(HEROES_DIR, "hero_tanphu_bus_station.glb"),    "cam_g": (-9.5, 1.9, 10.5),  "tgt_g": (2.5, 5.2, 2.2),  "lens": 30.0, "ground": (0.16, 0.16, 0.17), "samples": 28},
        # TR: Bus Station rear/side 3/4 view verifying recessed windows, terracotta roof & sealed gables!
        {"path": os.path.join(HEROES_DIR, "hero_tanphu_bus_station.glb"),    "cam_g": (-18.5, 5.2, -16.5),"tgt_g": (0.0, 3.5, -2.5), "lens": 36.0, "ground": (0.18, 0.18, 0.18), "sun_rot": (44.0, 12.0, 145.0), "samples": 24},
        # BL: Market Hall low street-level upward view looking UP into twin-gable soffits & clerestory ridge!
        {"path": os.path.join(HEROES_DIR, "hero_tanphu_market_hall.glb"),    "cam_g": (4.2, 1.8, 15.2),   "tgt_g": (-1.5, 5.8, 1.5), "lens": 30.0, "ground": (0.18, 0.18, 0.18), "samples": 28},
        # BR: Cat Tien Gantry driver-eye (Y=2.6m) straight approach verifying QCVN arrows & 15.2m clear span!
        {"path": os.path.join(HEROES_DIR, "hero_tanphu_cattien_gantry.glb"), "cam_g": (0.0, 2.6, 17.0),   "tgt_g": (0.0, 6.4, 0.0),  "lens": 35.0, "ground": (0.14, 0.14, 0.15), "samples": 24},
    ]
    _render_grid_sheet(bf_entries, cols=2, rows=2, tile_w=960, tile_h=540, out_png=QA_BACKFACE_SHEET, cyan_sky=True)

    # 3. Orchard Foliage & Roadside Durian Fruit Stall Close-Up QA (2x2 = 1920x1080)
    orch_entries = [
        {"path": os.path.join(FOLIAGE_DIR, "tree_vn_orchard_durian_rambutan.glb"), "cam_g": (-9.5, 3.2, 10.5), "tgt_g": (0.0, 4.7, 0.0), "lens": 38.0, "ground": (0.28, 0.14, 0.08), "samples": 24},
        {"path": os.path.join(FOLIAGE_DIR, "tree_vn_orchard_durian_rambutan.glb"), "cam_g": (3.8, 1.8, 4.8),   "tgt_g": (0.0, 2.2, 0.0), "lens": 42.0, "ground": (0.28, 0.14, 0.08), "samples": 24},
        {"path": os.path.join(FOLIAGE_DIR, "forest_vn_orchard_grove_3t.glb"),      "cam_g": (-13.0, 3.2, 16.0),"tgt_g": (0.0, 4.2, 0.0), "lens": 35.0, "ground": (0.28, 0.14, 0.08), "samples": 24},
        {"path": os.path.join(PROPS_DIR,   "prop_vn_durian_fruit_stall.glb"),      "cam_g": (2.8, 1.65, 4.4),  "tgt_g": (-0.2, 1.25, 0.3),"lens": 42.0, "ground": (0.26, 0.16, 0.10), "samples": 28},
    ]
    _render_grid_sheet(orch_entries, cols=2, rows=2, tile_w=960, tile_h=540, out_png=QA_ORCHARD_SHEET, cyan_sky=False)


# ===========================================================================
# MAIN ENTRYPOINT
# ===========================================================================
def main() -> int:
    print("=== BUILDING STAGE 18 (v0.2.21 — seg_04_tanphu_madagui Km 01: Tan Phu) (6 GLBs, +0 PBRs) ===")
    results = [
        build_01_tree_vn_orchard_durian_rambutan(),
        build_02_forest_vn_orchard_grove_3t(),
        build_03_prop_vn_durian_fruit_stall(),
        build_04_hero_tanphu_bus_station(),
        build_05_hero_tanphu_market_hall(),
        build_06_hero_tanphu_cattien_gantry(),
    ]
    tku.clear_blender_scene()

    audit_stage18_outward_normals(results)

    tot_tris = sum(r["tris"] for r in results)
    tot_kb = sum(r["bytes"] for r in results) / 1024.0
    print(f"\n=== STAGE 18 SUMMARY: 6/6 GLBs | Total Tris={tot_tris:,d} | Disk={tot_kb:.1f} KB ({tot_kb/1024:.2f} MB) ===")
    for r in results:
        ax, ay, az = r["aabb"]["x"], r["aabb"]["y"], r["aabb"]["z"]
        print(
            f"  {os.path.basename(r['path']):42s} | tris={r['tris']:4d} | {r['bytes']/1024:5.1f} KB | "
            f"W={ax[1]-ax[0]:5.2f} H={ay[1]-ay[0]:5.2f} D={az[1]-az[0]:5.2f} | "
            f"X={ax} Y={ay} Z={az} | COLOR_0={r['color_0_luma']}"
        )

    if "--skip-qa-render" not in sys.argv:
        render_all_qa_sheets()

    return 0


if __name__ == "__main__":
    sys.exit(main())
