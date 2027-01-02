#!/usr/bin/env python3
"""v0.2.27 (BSVN-046) Ultra-Light Belt 2-3 Depth Strip Kit Builder (4 GLBs, +0 New Textures).

Authority: ADR-0008 Rev 6.6 (Belt 2-3 Depth Strips, Physical Albedo, Bilateral Normals, Foliage AO).
Builds 4 ultra-light Vietnamese Belt 2-3 Depth Strip GLBs into assets/world_vn/:
  1. assets/world_vn/buildings/kit_vn_belt3_urban_horizon_strip.glb
     - ~72m W x 18m D x 11-16m H, 260-380 tris, grounded flush at Y=0.0
     - Staggered silhouette of 9 varied Southern VN 2F-4F shophouses/townhouses with
       alternating flat concrete terraces, terracotta clay pitched roofs, corrugated blue/red
       tin gables, recessed window/balcony shadow bays, rooftop inox water tank accents,
       and weathered lower-wall foot dirt + BVH crevice AO in COLOR_0.
  2. assets/world_vn/buildings/kit_vn_belt3_kcn_horizon_strip.glb
     - ~84m W x 24m D x 10-15m H, 240-360 tris, grounded flush at Y=0.0
     - Continuous VN Industrial Park (KCN) horizon complex: 3 linked wide sawtooth/gabled
       factory halls (dusty blue-grey & zinc corrugated roofs, light concrete/metal cladding),
       concrete perimeter fence base, rooftop vents/monitor, and 2 cylindrical steel water silos.
  3. assets/world_vn/buildings/kit_vn_belt2_town_roofline_strip.glb
     - ~46m W x 15m D x 9-14m H, 280-390 tris, grounded flush at Y=0.0
     - Mid-distance Belt 2 (44-90m) Vietnamese neighborhood cluster: varied 1F-3F tiled &
       corrugated roofs, stepped parapet heights, shaded alley notch gap, balconies/overhang eaves,
       and BVH crevice AO + lower-wall foot dirt in COLOR_0.
  4. assets/world_vn/foliage/forest_vn_belt3_canopy_strip.glb
     - ~76m W x 28m D x 13-19m H, 220-340 tris, grounded at Y=-0.075
     - Wide organic tropical woodland / hillside jungle / orchard canopy strip using
       vn_foliage_atlas_rgba.png (2048x2048 micro-leaf atlas, alphaMode=MASK, alphaCutoff=0.45,
       doubleSided=true) + dark wooded bark trunks (vn_foliage_bark_albedo.jpg), tight-cropped
       multi-tier overlapping octagonal canopy cards with Height + Core Vertex AO in COLOR_0
       (0.42 inner/base -> 0.98 sunlit outer tips) for vn_foliage_mobile.gdshader.

ZERO new PBR textures (+0 B VRAM): strictly reuses assets/world_vn/textures/* via ../textures/*.
NEVER calls bpy.ops.wm.read_factory_settings(); always uses toe3_kit_utils.clear_blender_scene().
"""

import json
import math
import os
import struct
import sys

import bmesh
import bpy
import numpy as np
from mathutils import Vector

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
if SCRIPT_DIR not in sys.path:
    sys.path.insert(0, SCRIPT_DIR)

import toe3_kit_utils as tku

BUILDINGS_DIR = os.path.join(tku.WORLD_VN_DIR, "buildings")
FOLIAGE_DIR = tku.FOLIAGE_DIR
QA_DIR = tku.QA_DIR
QA_SHEET_PATH = os.path.join(QA_DIR, "v0227_belt23_depth_qa.png")

os.makedirs(BUILDINGS_DIR, exist_ok=True)
os.makedirs(FOLIAGE_DIR, exist_ok=True)
os.makedirs(QA_DIR, exist_ok=True)


# ===========================================================================
# VERIFIED UV RECTS ON EXISTING assets/world_vn/textures/ SHEETS (+0 NEW TEX)
# Blender UV space: v=0.0 bottom, v=1.0 top
# ===========================================================================
# 1. vn_facades_res_albedo.jpg (1024x1024) + normal + orm
UV_FRES_SHUTTER      = (0.015, 0.515, 0.485, 0.985)   # Upper-left: roller shutter + dark navy fascia
UV_FRES_BALC_CREAM   = (0.515, 0.515, 0.985, 0.985)   # Upper-right: warm cream balcony door + railing
UV_FRES_MOD_GREY     = (0.015, 0.015, 0.485, 0.485)   # Lower-left: modern grey townhouse + dark window band
UV_FRES_TRAD_MINT    = (0.515, 0.015, 0.985, 0.485)   # Lower-right: classic VN mint/ochre wall + brown shutters
UV_FRES_CREAM_WALL   = (0.520, 0.890, 0.620, 0.985)   # Clean cream plaster swatch (sidewalls/parapets)
UV_FRES_GREY_WALL    = (0.020, 0.400, 0.120, 0.485)   # Clean cool-grey plaster swatch
UV_FRES_OCHRE_WALL   = (0.860, 0.040, 0.980, 0.460)   # Clean warm ochre plaster swatch
UV_FRES_DARK_RECESS  = (0.080, 0.240, 0.240, 0.340)   # Shaded dark window/recess interior tone
UV_FRES_DARK_STONE   = (0.015, 0.520, 0.055, 0.840)   # Dark grey ground-floor shopfront column/dado

# 2. vn_materials_roof_albedo.jpg (1024x1024) + normal + orm
UV_ROOF_PLASTER      = (0.016, 0.516, 0.484, 0.984)   # Weathered light concrete plaster
UV_ROOF_CLAY_TILE    = (0.516, 0.516, 0.984, 0.984)   # Terracotta Vietnamese clay roof tiles
UV_ROOF_GREEN_CORR   = (0.016, 0.016, 0.234, 0.484)   # Weathered green corrugated tin roof
UV_ROOF_ZINC_CORR    = (0.266, 0.016, 0.484, 0.484)   # Weathered zinc-grey corrugated tin roof
UV_ROOF_CONCRETE     = (0.516, 0.266, 0.984, 0.484)   # Precast weathered matte concrete terrace / fence
UV_ROOF_BLUE_CORR    = (0.516, 0.016, 0.984, 0.234)   # Dusty dark navy-blue corrugated tin roof

# 3. vn_rev63_street_chaos_albedo.jpg (1024x1024) + normal
UV_SC_BLUE_TIN       = (0.262, 0.762, 0.488, 0.988)   # Dusty blue-grey corrugated tin gable/roof
UV_SC_RED_TIN        = (0.512, 0.762, 0.738, 0.988)   # Terracotta-red corrugated tin roof/gable
UV_SC_RUST_TIN       = (0.012, 0.762, 0.238, 0.988)   # Weathered rusty corrugated roof
UV_SC_INOX_TANK      = (0.762, 0.512, 0.988, 0.738)   # Brushed stainless steel water tank drum
UV_SC_STUCCO_OCHRE   = (0.012, 0.262, 0.238, 0.488)   # Weathered warm ochre stucco
UV_SC_STUCCO_SAGE    = (0.262, 0.262, 0.488, 0.488)   # Weathered tropical sage plaster
UV_SC_STUCCO_TERRA   = (0.512, 0.262, 0.738, 0.488)   # Dusty terracotta stucco
UV_SC_CONC_GREY      = (0.386, 0.014, 0.486, 0.236)   # Weathered grey concrete

# 4. vn_km02_industrial_albedo.jpg (1024x1024) + normal + orm
UV_IND_CLAD_TOP      = (0.075, 0.545, 0.490, 0.985)   # Corrugated silver-grey factory siding w/ blue band
UV_IND_CLAD_MID      = (0.075, 0.550, 0.490, 0.785)   # Lower corrugated factory siding + blue trim
UV_IND_CLERESTORY    = (0.510, 0.510, 0.990, 0.910)   # Modern factory panel wall w/ dark clerestory band
UV_IND_WALL_BLUE     = (0.260, 0.085, 0.490, 0.490)   # Dusty blue-grey weathered steel/concrete cladding
UV_IND_RED_CORR      = (0.012, 0.012, 0.238, 0.488)   # Industrial oxide-red corrugated siding
UV_IND_CONC_BASE     = (0.260, 0.006, 0.490, 0.078)   # Weathered stained factory concrete plinth base
UV_IND_LOUVER        = (0.758, 0.208, 0.990, 0.292)   # Industrial rooftop vent louver grille

# 5. vn_km02_suburban_albedo.jpg (1024x1024) + normal + orm
UV_SUB_WEATHERED_2F  = (0.012, 0.512, 0.488, 0.988)   # Weathered concrete & brown wood shutters (2-story)
UV_SUB_MOD_THAI      = (0.512, 0.512, 0.988, 0.988)   # Cream townhouse + blue Thai roof trim + shutter
UV_SUB_SHOP_AWNING   = (0.012, 0.012, 0.488, 0.488)   # Ground-floor yellow shophouse w/ corrugated awning
UV_SUB_OCHRE_TRIM    = (0.575, 0.135, 0.925, 0.260)   # Warm Vietnamese ochre wall plaster
UV_SUB_TILE_ACCENT   = (0.568, 0.265, 0.930, 0.375)   # Blue/terracotta tile eave accent band

# 6. vn_foliage_atlas_rgba.png (2048x2048 RGBA) + vn_foliage_bark_albedo.jpg (512x512)
UV_FOL_LEAF_A        = (0.014, 0.514, 0.486, 0.986)   # TL: dense tropical rainforest hardwood micro-leaf bough
UV_FOL_LEAF_B        = (0.514, 0.014, 0.986, 0.486)   # BR: feathery bipinnate highland tropical bough
UV_FOL_PALM          = (0.514, 0.514, 0.986, 0.975)   # TR: tropical palm / frond crown accent
UV_BARK_FULL         = (0.025, 0.020, 0.475, 0.980)   # Left half rainforest dark bark

TEX_URI_MAP = {
    "vn_facades_res_albedo.jpg":         "../textures/vn_facades_res_albedo.jpg",
    "vn_facades_res_normal.png":         "../textures/vn_facades_res_normal.png",
    "vn_facades_res_orm.png":            "../textures/vn_facades_res_orm.png",
    "vn_materials_roof_albedo.jpg":      "../textures/vn_materials_roof_albedo.jpg",
    "vn_materials_roof_normal.png":      "../textures/vn_materials_roof_normal.png",
    "vn_materials_roof_orm.png":         "../textures/vn_materials_roof_orm.png",
    "vn_rev63_street_chaos_albedo.jpg":  "../textures/vn_rev63_street_chaos_albedo.jpg",
    "vn_rev63_street_chaos_normal.png":  "../textures/vn_rev63_street_chaos_normal.png",
    "vn_km02_industrial_albedo.jpg":     "../textures/vn_km02_industrial_albedo.jpg",
    "vn_km02_industrial_normal.png":     "../textures/vn_km02_industrial_normal.png",
    "vn_km02_industrial_orm.png":        "../textures/vn_km02_industrial_orm.png",
    "vn_km02_suburban_albedo.jpg":       "../textures/vn_km02_suburban_albedo.jpg",
    "vn_km02_suburban_normal.png":       "../textures/vn_km02_suburban_normal.png",
    "vn_km02_suburban_orm.png":          "../textures/vn_km02_suburban_orm.png",
    "vn_foliage_atlas_rgba.png":         "../textures/vn_foliage_atlas_rgba.png",
    "vn_foliage_bark_albedo.jpg":        "../textures/vn_foliage_bark_albedo.jpg",
    "vn_foliage_bark_normal.png":        "../textures/vn_foliage_bark_normal.png",
}


# ===========================================================================
# COMPACT BMESH & POST-EXPORT GLB CALIBRATION HELPERS
# ===========================================================================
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
    x0: float, x1: float,
    y0: float, y1: float,
    z0: float, z1: float,
    uv_front,
    mat_idx: int = 0,
    uv_back=None,
    uv_side=None,
    uv_top=None,
    uv_bottom=None,
    mat_top=None,
    mat_side=None,
    skip_front: bool = False,
    skip_back: bool = False,
    skip_left: bool = False,
    skip_right: bool = False,
    skip_top: bool = False,
    skip_bottom: bool = True,
):
    uv_back = uv_back or uv_front
    uv_side = uv_side or uv_front
    uv_top = uv_top or uv_side
    uv_bottom = uv_bottom or uv_top
    m_top = mat_idx if mat_top is None else mat_top
    m_side = mat_idx if mat_side is None else mat_side

    if not skip_front:
        add_quad_g(bm, (x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1), uv_front, mat_idx)
    if not skip_back:
        add_quad_g(bm, (x1, y0, z0), (x0, y0, z0), (x0, y1, z0), (x1, y1, z0), uv_back, mat_idx)
    if not skip_right:
        add_quad_g(bm, (x1, y0, z1), (x1, y0, z0), (x1, y1, z0), (x1, y1, z1), uv_side, m_side)
    if not skip_left:
        add_quad_g(bm, (x0, y0, z0), (x0, y0, z1), (x0, y1, z1), (x0, y1, z0), uv_side, m_side)
    if not skip_top:
        add_quad_g(bm, (x0, y1, z1), (x1, y1, z1), (x1, y1, z0), (x0, y1, z0), uv_top, m_top)
    if not skip_bottom:
        add_quad_g(bm, (x0, y0, z0), (x1, y0, z0), (x1, y0, z1), (x0, y0, z1), uv_bottom, mat_idx)


def add_gable_roof_z(
    bm,
    x0: float, x1: float,
    z0: float, z1: float,
    y_eave: float, y_ridge: float,
    uv_roof, uv_gable,
    mat_roof: int, mat_gable: int,
    overhang_z: float = 0.45,
    overhang_x: float = 0.12,
):
    """Low-poly pitched gable roof with ridge running along X (6 tris: 2 roof slopes + 2 gable ends)."""
    zm = 0.5 * (z0 + z1)
    rx0, rx1 = x0 - overhang_x, x1 + overhang_x
    rz0, rz1 = z0 - overhang_z, z1 + overhang_z
    # Front slope (+Z facing)
    add_quad_g(bm, (rx0, y_eave, rz1), (rx1, y_eave, rz1), (rx1, y_ridge, zm), (rx0, y_ridge, zm), uv_roof, mat_roof)
    # Rear slope (-Z facing)
    add_quad_g(bm, (rx1, y_eave, rz0), (rx0, y_eave, rz0), (rx0, y_ridge, zm), (rx1, y_ridge, zm), uv_roof, mat_roof)
    # Left (-X) & Right (+X) triangular gable walls
    add_tri_g(bm, (x0, y_eave, z0), (x0, y_eave, z1), (x0, y_ridge, zm), uv_gable, mat_gable)
    add_tri_g(bm, (x1, y_eave, z1), (x1, y_eave, z0), (x1, y_ridge, zm), uv_gable, mat_gable)


def add_shed_roof_z(
    bm,
    x0: float, x1: float,
    z0: float, z1: float,
    y_front: float, y_back: float,
    uv_roof, uv_gable,
    mat_roof: int, mat_gable: int,
    overhang_z: float = 0.45,
):
    """Sloped mono-pitch Vietnamese corrugated tin roof cap (6 tris: top slope + back fascia + 2 side triangles)."""
    rz0, rz1 = z0 - overhang_z, z1 + overhang_z
    y_lo = min(y_front, y_back)
    add_quad_g(bm, (x0, y_front, rz1), (x1, y_front, rz1), (x1, y_back, rz0), (x0, y_back, rz0), uv_roof, mat_roof)
    if y_back > y_front + 0.05:
        add_quad_g(bm, (x1, y_front, z0), (x0, y_front, z0), (x0, y_back, z0), (x1, y_back, z0), uv_gable, mat_gable)
        add_tri_g(bm, (x0, y_front, z0), (x0, y_front, z1), (x0, y_back, z0), uv_gable, mat_gable)
        add_tri_g(bm, (x1, y_front, z1), (x1, y_front, z0), (x1, y_back, z0), uv_gable, mat_gable)
    elif y_front > y_back + 0.05:
        add_quad_g(bm, (x0, y_lo, z1), (x1, y_lo, z1), (x1, y_front, z1), (x0, y_front, z1), uv_gable, mat_gable)
        add_tri_g(bm, (x0, y_lo, z0), (x0, y_lo, z1), (x0, y_front, z1), uv_gable, mat_gable)
        add_tri_g(bm, (x1, y_lo, z1), (x1, y_lo, z0), (x1, y_front, z1), uv_gable, mat_gable)


def add_horizontal_tank_g(bm, cx: float, y_base: float, cz: float, length: float, radius: float, uv_tank, mat_idx: int, segs: int = 6):
    """Iconic horizontal rooftop stainless-steel water tank drum (16 tris for 6-sided drum w/ caps)."""
    hx = 0.5 * length
    cy = y_base + radius + 0.25
    ring_l, ring_r = [], []
    for k in range(segs):
        a = 2.0 * math.pi * k / float(segs)
        dy = math.sin(a) * radius
        dz = math.cos(a) * radius
        ring_l.append(bm.verts.new(tku.g2b(cx - hx, cy + dy, cz + dz)))
        ring_r.append(bm.verts.new(tku.g2b(cx + hx, cy + dy, cz + dz)))
    u0, v0, u1, v1 = uv_tank
    uv_layer = bm.loops.layers.uv.verify()
    for k in range(segs):
        kn = (k + 1) % segs
        tv0 = v0 + (v1 - v0) * (k / float(segs))
        tv1 = v0 + (v1 - v0) * ((k + 1) / float(segs))
        f = bm.faces.new((ring_l[k], ring_r[k], ring_r[kn], ring_l[kn]))
        f.material_index = mat_idx
        for lp, uv in zip(f.loops, ((u0, tv0), (u1, tv0), (u1, tv1), (u0, tv1))):
            lp[uv_layer].uv = uv
    # End caps (fan triangulated into segs-2 tris each -> 4 tris each = 8 tris; total 12+8 = 20, or quad cap)
    um, vm = 0.5 * (u0 + u1), 0.5 * (v0 + v1)
    for idx_tri in range(1, segs - 1):
        fl = bm.faces.new((ring_l[0], ring_l[idx_tri + 1], ring_l[idx_tri]))
        fl.material_index = mat_idx
        for lp in fl.loops:
            lp[uv_layer].uv = (um, vm)
        fr = bm.faces.new((ring_r[0], ring_r[idx_tri], ring_r[idx_tri + 1]))
        fr.material_index = mat_idx
        for lp in fr.loops:
            lp[uv_layer].uv = (um, vm)


def add_vertical_silo_g(bm, cx: float, cz: float, y0: float, y_eave: float, y_cone: float, radius: float, uv_body, uv_cap, mat_body: int, mat_cap: int, segs: int = 10):
    """Smooth cylindrical steel water/industrial silo with conical cap (30 tris for 10-sided)."""
    r_bot, r_top = [], []
    for k in range(segs):
        a = 2.0 * math.pi * k / float(segs)
        px = cx + math.cos(a) * radius
        pz = cz - math.sin(a) * radius
        r_bot.append(bm.verts.new(tku.g2b(px, y0, pz)))
        r_top.append(bm.verts.new(tku.g2b(px, y_eave, pz)))
    apex = bm.verts.new(tku.g2b(cx, y_cone, cz))

    uv_layer = bm.loops.layers.uv.verify()
    u0, v0, u1, v1 = uv_body
    cu0, cv0, cu1, cv1 = uv_cap
    cum = 0.5 * (cu0 + cu1)
    for k in range(segs):
        kn = (k + 1) % segs
        tu0 = u0 + (u1 - u0) * (k / float(segs))
        tu1 = u0 + (u1 - u0) * ((k + 1) / float(segs))
        fb = bm.faces.new((r_bot[k], r_bot[kn], r_top[kn], r_top[k]))
        fb.material_index = mat_body
        fb.smooth = True
        for lp, uv in zip(fb.loops, ((tu0, v0), (tu1, v0), (tu1, v1), (tu0, v1))):
            lp[uv_layer].uv = uv
        fc = bm.faces.new((r_top[k], r_top[kn], apex))
        fc.material_index = mat_cap
        fc.smooth = True
        for lp, uv in zip(fc.loops, ((cu0, cv0), (cu1, cv0), (cum, cv1))):
            lp[uv_layer].uv = uv


def bm_to_object(name: str, bm, mats: list, smooth: bool = False):
    ngons = [f for f in bm.faces if len(f.verts) > 4]
    if ngons:
        bmesh.ops.triangulate(bm, faces=ngons)
    bm.loops.layers.uv.verify()
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    if smooth:
        mesh.polygons.foreach_set("use_smooth", [True] * len(mesh.polygons))
    mesh.update()
    for m in mats:
        mesh.materials.append(m)
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    tku.set_vertex_color(obj, rgba=(1.0, 1.0, 1.0, 1.0), layer_name="Color")
    return obj


def load_glb(fp: str):
    with open(fp, "rb") as f:
        data = f.read()
    magic, ver, length = struct.unpack_from("<4sII", data, 0)
    assert magic == b"glTF" and ver == 2 and length == len(data), f"Invalid GLB: {fp}"
    jl, jt = struct.unpack_from("<I4s", data, 12)
    assert jt == b"JSON"
    gltf = json.loads(data[20:20 + jl].decode("utf-8"))
    bo = 20 + jl
    bl, bt = struct.unpack_from("<I4s", data, bo)
    assert bt == b"BIN\x00"
    return gltf, bytearray(data[bo + 8:bo + 8 + bl])


def save_glb(fp: str, gltf: dict, bin_data: bytearray) -> None:
    while len(bin_data) % 4 != 0:
        bin_data.append(0)
    gltf["buffers"][0]["byteLength"] = len(bin_data)
    gltf["buffers"][0].pop("uri", None)
    json_bytes = json.dumps(gltf, separators=(",", ":")).encode("utf-8")
    json_bytes += b" " * ((4 - (len(json_bytes) % 4)) % 4)
    total_len = 12 + 8 + len(json_bytes) + 8 + len(bin_data)
    with open(fp, "wb") as f:
        f.write(struct.pack("<4sII", b"glTF", 2, total_len))
        f.write(struct.pack("<I4s", len(json_bytes), b"JSON"))
        f.write(json_bytes)
        f.write(struct.pack("<I4s", len(bin_data), b"BIN\x00"))
        f.write(bin_data)


def patch_glb_materials(glb_path: str, mat_patches: dict) -> None:
    """Enforce Rev 6.2 Physical Albedo baseColorFactor, roughness, and Rev 6.4 wall normal scale <= 0.45."""
    gltf, bin_data = load_glb(glb_path)
    patched = 0
    for m in gltf.get("materials", []):
        mn = m.get("name", "")
        if mn not in mat_patches:
            continue
        spec = mat_patches[mn]
        pbr = m.setdefault("pbrMetallicRoughness", {})
        if "baseColorFactor" in spec:
            pbr["baseColorFactor"] = [round(float(c), 4) for c in spec["baseColorFactor"]]
        if "roughnessFactor" in spec:
            pbr["roughnessFactor"] = round(float(spec["roughnessFactor"]), 4)
        if "metallicFactor" in spec:
            pbr["metallicFactor"] = round(float(spec["metallicFactor"]), 4)
        if "normalScale" in spec and "normalTexture" in m:
            m["normalTexture"]["scale"] = round(float(spec["normalScale"]), 4)
        patched += 1
    assert patched == len(mat_patches), f"Patched {patched}/{len(mat_patches)} mats in {glb_path}"
    for m in gltf.get("materials", []):
        nt = m.get("normalTexture")
        if isinstance(nt, dict):
            assert float(nt.get("scale", 1.0)) <= 0.4501, (
                f"normalTexture.scale={nt.get('scale')} > 0.45 on {m.get('name')} in {glb_path}"
            )
    save_glb(glb_path, gltf, bin_data)


def append_bv(gltf: dict, bin_data: bytearray, raw: bytes, target: int = None) -> int:
    while len(bin_data) % 4 != 0:
        bin_data.append(0)
    off = len(bin_data)
    bin_data.extend(raw)
    bv = {"buffer": 0, "byteOffset": off, "byteLength": len(raw)}
    if target is not None:
        bv["target"] = int(target)
    bvs = gltf.setdefault("bufferViews", [])
    bvs.append(bv)
    return len(bvs) - 1


def append_acc(gltf: dict, bv_idx: int, comp_type: int, count: int, acc_type: str) -> int:
    accs = gltf.setdefault("accessors", [])
    accs.append({"bufferView": bv_idx, "componentType": comp_type, "count": int(count), "type": acc_type})
    return len(accs) - 1


def read_acc_vec3(gltf: dict, bin_data: bytearray, acc_idx: int):
    acc = gltf["accessors"][acc_idx]
    bv = gltf["bufferViews"][acc["bufferView"]]
    off = bv.get("byteOffset", 0) + acc.get("byteOffset", 0)
    stride = bv.get("byteStride") or 12
    return [struct.unpack_from("<fff", bin_data, off + i * stride) for i in range(acc["count"])]


# ===========================================================================
# 1. kit_vn_belt3_urban_horizon_strip.glb (~72m W x 18m D x 11-16m H, 260-380 tris)
# ===========================================================================
def build_01_kit_vn_belt3_urban_horizon_strip() -> dict:
    tku.clear_blender_scene()

    # 3 shared materials (0 new VRAM): facades_res + materials_roof + rev63_street_chaos (blue/red tin & inox tanks)
    m_fac = tku.make_external_pbr_mat(
        "mat_b3_urban_facades",
        albedo_path="vn_facades_res_albedo.jpg",
        normal_path="vn_facades_res_normal.png",
        orm_path="vn_facades_res_orm.png",
        roughness=0.86,
        metallic=0.0,
        normal_strength=0.36,
    )
    m_roof = tku.make_external_pbr_mat(
        "mat_b3_urban_roofs",
        albedo_path="vn_materials_roof_albedo.jpg",
        normal_path="vn_materials_roof_normal.png",
        orm_path="vn_materials_roof_orm.png",
        roughness=0.82,
        metallic=0.0,
        normal_strength=0.38,
    )
    m_tin = tku.make_external_pbr_mat(
        "mat_b3_urban_tin_accents",
        albedo_path="vn_rev63_street_chaos_albedo.jpg",
        normal_path="vn_rev63_street_chaos_normal.png",
        roughness=0.72,
        metallic=0.08,
        normal_strength=0.38,
    )

    bm = bmesh.new()

    # 9 staggered Southern Vietnamese 2F-4F shophouses/townhouses spanning X in [-36.0..+36.0] (72.0m W), Z in [-9.0..+9.0] (18.0m D)
    # Each unit has a distinct ground-floor base (Y=0..3.4m) so COLOR_0 foot dirt (0.58->0.98) sits crisply along the lower wall!
    # Tuple: (x0, x1, z0, z1, h_wall, roof_type, uv_upper, uv_side, uv_roof, mat_roof, has_recess, has_tank)
    units = [
        (-36.0, -28.4, -7.8,  7.4,  9.8, "clay_gable",  UV_FRES_TRAD_MINT,  UV_FRES_OCHRE_WALL, UV_ROOF_CLAY_TILE, 1, True,  False),
        (-28.4, -20.2, -8.8,  8.6, 13.0, "flat_stair",  UV_FRES_BALC_CREAM, UV_FRES_CREAM_WALL, UV_ROOF_CONCRETE,  1, True,  True),
        (-20.2, -12.6, -7.2,  7.8, 11.2, "blue_shed",   UV_FRES_MOD_GREY,   UV_FRES_GREY_WALL,  UV_SC_BLUE_TIN,    2, False, False),
        (-12.6,  -4.4, -8.8,  8.8, 13.9, "flat_parap",  UV_FRES_BALC_CREAM, UV_FRES_CREAM_WALL, UV_ROOF_CONCRETE,  1, True,  True),
        ( -4.4,   3.4, -7.5,  7.6, 10.2, "red_gable",   UV_FRES_TRAD_MINT,  UV_FRES_OCHRE_WALL, UV_SC_RED_TIN,     2, False, False),
        (  3.4,  11.8, -8.6,  8.6, 13.6, "flat_stair",  UV_FRES_MOD_GREY,   UV_FRES_GREY_WALL,  UV_ROOF_CONCRETE,  1, True,  True),
        ( 11.8,  19.4, -7.6,  8.0, 11.4, "clay_gable",  UV_FRES_BALC_CREAM, UV_FRES_CREAM_WALL, UV_ROOF_CLAY_TILE, 1, False, False),
        ( 19.4,  27.8, -8.6,  8.5, 12.6, "blue_gable",  UV_FRES_MOD_GREY,   UV_FRES_GREY_WALL,  UV_SC_BLUE_TIN,    2, True,  False),
        ( 27.8,  36.0, -7.8,  7.9, 10.6, "red_shed",    UV_FRES_TRAD_MINT,  UV_FRES_OCHRE_WALL, UV_SC_RED_TIN,     2, False, True),
    ]

    for idx, (x0, x1, z0, z1, hw, rtype, uv_up, uv_sd, uv_rf, m_rf, has_rec, has_tank) in enumerate(units):
        y_gf = 3.40
        # 1. Ground-floor shopfront volume (Y = 0.0..3.40m) -> crisp lower-wall foot dirt & dark shutter base
        add_box_g(
            bm, x0, x1, 0.0, y_gf, z0, z1,
            uv_front=UV_FRES_SHUTTER,
            uv_back=UV_FRES_SHUTTER,
            uv_side=uv_sd,
            mat_idx=0,
            skip_top=True,
            skip_bottom=True,
        )
        # 2. Upper stories body (Y = 3.40..hw) -> front & back residential/shophouse facade + weathered sidewalls
        skip_top_body = rtype in ("clay_gable", "red_gable", "blue_gable", "blue_shed", "red_shed")
        add_box_g(
            bm, x0, x1, y_gf, hw, z0, z1,
            uv_front=uv_up,
            uv_back=uv_up,
            uv_side=uv_sd,
            uv_top=UV_ROOF_CONCRETE,
            mat_idx=0,
            mat_top=1,
            skip_top=skip_top_body,
            skip_bottom=True,
        )

        # 3. Subtle recessed shadow band / projecting concrete balcony eyebrow on front (+Z) & rear (-Z)
        if has_rec:
            bw = (x1 - x0) * 0.72
            cx = 0.5 * (x0 + x1)
            bx0, bx1 = cx - 0.5 * bw, cx + 0.5 * bw
            yb = hw - 2.65
            # Front recessed window/balcony shadow bay (projecting slab + dark recess panel = 6 tris)
            add_quad_g(bm, (bx0, yb, z1 + 0.06), (bx1, yb, z1 + 0.06), (bx1, yb + 1.65, z1 + 0.06), (bx0, yb + 1.65, z1 + 0.06), UV_FRES_DARK_RECESS, 0)
            add_quad_g(bm, (bx0 - 0.25, yb + 1.65, z1 + 0.58), (bx1 + 0.25, yb + 1.65, z1 + 0.58), (bx1 + 0.25, yb + 1.65, z1), (bx0 - 0.25, yb + 1.65, z1), UV_ROOF_CONCRETE, 1)
            add_quad_g(bm, (bx0 - 0.25, yb + 1.48, z1 + 0.58), (bx1 + 0.25, yb + 1.48, z1 + 0.58), (bx1 + 0.25, yb + 1.65, z1 + 0.58), (bx0 - 0.25, yb + 1.65, z1 + 0.58), UV_ROOF_PLASTER, 1)
            # Rear matching overhang shadow brow
            add_quad_g(bm, (bx1, yb, z0 - 0.06), (bx0, yb, z0 - 0.06), (bx0, yb + 1.65, z0 - 0.06), (bx1, yb + 1.65, z0 - 0.06), UV_FRES_DARK_RECESS, 0)
            add_quad_g(bm, (bx1 + 0.25, yb + 1.65, z0 - 0.58), (bx0 - 0.25, yb + 1.65, z0 - 0.58), (bx0 - 0.25, yb + 1.65, z0), (bx1 + 0.25, yb + 1.65, z0), UV_ROOF_CONCRETE, 1)

        # 4. Varied Vietnamese rooftop geometry (terracotta pitched, blue/red tin gables, flat concrete stair-head)
        if rtype in ("clay_gable", "red_gable", "blue_gable"):
            ridge_h = hw + (2.35 if rtype == "clay_gable" else 2.05)
            add_gable_roof_z(
                bm, x0, x1, z0, z1,
                y_eave=hw - 0.15, y_ridge=ridge_h,
                uv_roof=uv_rf, uv_gable=uv_sd,
                mat_roof=m_rf, mat_gable=0,
                overhang_z=0.52, overhang_x=0.14,
            )
        elif rtype in ("blue_shed", "red_shed"):
            y_lo = hw
            y_hi = hw + 1.85
            yf, yb = (y_lo, y_hi) if (idx % 2 == 0) else (y_hi, y_lo)
            add_shed_roof_z(
                bm, x0, x1, z0, z1,
                y_front=yf, y_back=yb,
                uv_roof=uv_rf, uv_gable=uv_sd,
                mat_roof=m_rf, mat_gable=0,
                overhang_z=0.45,
            )
        elif rtype == "flat_stair":
            # Raised concrete rooftop stair bulkhead (tum tang thuong) + front parapet rim
            cx = 0.5 * (x0 + x1)
            add_box_g(
                bm, cx - 2.2, cx + 2.2, hw, hw + 1.95, -2.4, 2.2,
                uv_front=UV_ROOF_PLASTER, uv_back=UV_ROOF_PLASTER, uv_side=UV_ROOF_PLASTER, uv_top=UV_ROOF_CONCRETE,
                mat_idx=1, skip_top=False, skip_bottom=True,
            )
            add_quad_g(bm, (x0, hw, z1), (x1, hw, z1), (x1, hw + 0.85, z1), (x0, hw + 0.85, z1), UV_ROOF_PLASTER, 1)
            add_quad_g(bm, (x1, hw, z0), (x0, hw, z0), (x0, hw + 0.85, z0), (x1, hw + 0.85, z0), UV_ROOF_PLASTER, 1)
        elif rtype == "flat_parap":
            # Stepped urban parapet crown reaching ~16.0m peak
            add_box_g(
                bm, x0 + 0.3, x1 - 0.3, hw, hw + 0.85, z0 + 0.2, z1 - 0.2,
                uv_front=UV_ROOF_PLASTER, uv_back=UV_ROOF_PLASTER, uv_side=UV_ROOF_PLASTER, uv_top=UV_ROOF_CONCRETE,
                mat_idx=1, skip_top=False, skip_bottom=True,
            )

        # 5. Iconic rooftop stainless-steel horizontal water tank (bon nuoc inox)
        if has_tank:
            cx = 0.5 * (x0 + x1) + (1.4 if idx % 2 == 0 else -1.5)
            tz = 3.2 if idx % 2 == 0 else -2.8
            y_t = (hw + 0.85) if rtype == "flat_parap" else (hw + 1.05 if rtype == "red_shed" else hw)
            add_horizontal_tank_g(bm, cx, y_t, tz, length=1.95, radius=0.58, uv_tank=UV_SC_INOX_TANK, mat_idx=2, segs=6)

    # Ensure grounded flush at Y = 0.000
    for v in bm.verts:
        if v.co.z < 0.01:
            v.co.z = 0.0

    obj = bm_to_object("Kit_VN_Belt3_UrbanHorizonStrip", bm, [m_fac, m_roof, m_tin], smooth=False)

    # Bake BVH crevice AO + 3.4m lower-wall weathered foot dirt into COLOR_0
    ao_stats = tku.bake_vertex_ao_and_dirt(
        obj,
        dirt_height_m=3.60,
        dirt_min=0.58,
        ao_samples=16,
        ao_dist_m=3.20,
        ao_strength=0.38,
        ground_dirt_tint=(0.94, 0.90, 0.83),
    )

    out_path = os.path.join(BUILDINGS_DIR, "kit_vn_belt3_urban_horizon_strip.glb")
    res = tku.export_toe3_glb([obj], out_path, tex_uri_map=TEX_URI_MAP)
    patch_glb_materials(
        out_path,
        {
            "mat_b3_urban_facades":     {"baseColorFactor": [0.79, 0.78, 0.76, 1.0], "normalScale": 0.36},
            "mat_b3_urban_roofs":       {"baseColorFactor": [0.80, 0.78, 0.75, 1.0], "normalScale": 0.38},
            "mat_b3_urban_tin_accents": {"baseColorFactor": [0.78, 0.78, 0.77, 1.0], "roughnessFactor": 0.72, "normalScale": 0.38},
        },
    )
    res["bytes"] = os.path.getsize(out_path)
    res["ao_stats"] = ao_stats
    assert 260 <= res["tris"] <= 380, f"urban_horizon_strip tris={res['tris']} outside [260..380]"
    assert -0.005 <= res["aabb"]["y"][0] <= 0.005, f"urban_horizon_strip minY={res['aabb']['y'][0]}"
    print(f"  [BELT3_URBAN] tris={res['tris']} | {res['bytes']/1024:.1f} KB | AABB={res['aabb']} | AO={ao_stats}")
    return res


# ===========================================================================
# 2. kit_vn_belt3_kcn_horizon_strip.glb (~84m W x 24m D x 10-15m H, 240-360 tris)
# ===========================================================================
def build_02_kit_vn_belt3_kcn_horizon_strip() -> dict:
    tku.clear_blender_scene()

    # 2 shared materials (0 new VRAM): vn_km02_industrial + vn_materials_roof (dusty blue/zinc roofs & concrete fence)
    m_ind = tku.make_external_pbr_mat(
        "mat_b3_kcn_industrial",
        albedo_path="vn_km02_industrial_albedo.jpg",
        normal_path="vn_km02_industrial_normal.png",
        orm_path="vn_km02_industrial_orm.png",
        roughness=0.78,
        metallic=0.06,
        normal_strength=0.36,
    )
    m_roof = tku.make_external_pbr_mat(
        "mat_b3_kcn_roof_conc",
        albedo_path="vn_materials_roof_albedo.jpg",
        normal_path="vn_materials_roof_normal.png",
        orm_path="vn_materials_roof_orm.png",
        roughness=0.84,
        metallic=0.0,
        normal_strength=0.38,
    )

    bm = bmesh.new()

    # --- A. HALL 1 (West, X = -41.5..-16.5, 25m W x 20.4m D): Linked 2-bay Sawtooth Factory Hall ---
    # Split vertically at Y=2.8m for crisp concrete plinth + upper corrugated industrial cladding + foot dirt AO
    add_box_g(bm, -41.5, -16.5, 0.0, 2.8, -10.2, 10.2, UV_ROOF_CONCRETE, mat_idx=1, skip_top=True, skip_bottom=True)
    add_box_g(bm, -41.5, -16.5, 2.8, 8.8, -10.2, 10.2, UV_IND_CLAD_TOP, uv_back=UV_IND_CLAD_TOP, uv_side=UV_IND_WALL_BLUE, mat_idx=0, skip_top=True, skip_bottom=True)
    # 2 sawtooth roof ridges along Z (Z in [-10.2..0.0] and [0.0..+10.2], peak H=12.4m, dusty blue corrugated slopes + vertical glazed clerestory)
    for zb, zf in ((-10.2, 0.0), (0.0, 10.2)):
        y_e, y_p = 8.8, 12.4
        # Sloped dusty blue-grey corrugated roof pitching backward from zf(peak) to zb(valley)
        add_quad_g(bm, (-41.7, y_p, zf), (-16.3, y_p, zf), (-16.3, y_e, zb), (-41.7, y_e, zb), UV_ROOF_BLUE_CORR, 1)
        # Vertical clerestory light-strip facing +Z
        add_quad_g(bm, (-41.5, y_e, zf), (-16.5, y_e, zf), (-16.5, y_p, zf), (-41.5, y_p, zf), UV_IND_CLERESTORY, 0)
        # Side sawtooth triangles (West & East ends)
        add_tri_g(bm, (-41.5, y_e, zb), (-41.5, y_e, zf), (-41.5, y_p, zf), UV_IND_WALL_BLUE, 0)
        add_tri_g(bm, (-16.5, y_e, zf), (-16.5, y_e, zb), (-16.5, y_p, zf), UV_IND_WALL_BLUE, 0)

    # --- B. HALL 2 (Center Tall Main Factory, X = -16.5..+11.5, 28m W x 21.6m D): Gabled Hall + Raised Ridge Monitor ---
    add_box_g(bm, -16.5, 11.5, 0.0, 3.0, -10.8, 10.8, UV_ROOF_CONCRETE, mat_idx=1, skip_top=True, skip_bottom=True)
    add_box_g(bm, -16.5, 11.5, 3.0, 9.8, -10.8, 10.8, UV_IND_CLERESTORY, uv_back=UV_IND_CLAD_TOP, uv_side=UV_IND_CLAD_MID, mat_idx=0, skip_top=True, skip_bottom=True)
    # Wide pitched weathered zinc corrugated gable roof (Y_eave=9.7m -> Y_ridge=13.8m)
    add_gable_roof_z(
        bm, -16.5, 11.5, -10.8, 10.8,
        y_eave=9.7, y_ridge=13.8,
        uv_roof=UV_ROOF_ZINC_CORR, uv_gable=UV_IND_CLAD_MID,
        mat_roof=1, mat_gable=0,
        overhang_z=0.55, overhang_x=0.20,
    )
    # Full-length raised rooftop ridge ventilation monitor (H = 13.5..14.9m!)
    add_box_g(
        bm, -13.8, 8.8, 13.4, 14.85, -1.65, 1.65,
        uv_front=UV_IND_LOUVER, uv_back=UV_IND_LOUVER, uv_side=UV_IND_WALL_BLUE, uv_top=UV_ROOF_BLUE_CORR,
        mat_idx=0, mat_top=1, skip_top=False, skip_bottom=True,
    )
    # Front loading bay cantilevered eave canopy (+Z)
    add_quad_g(bm, (-10.0, 4.4, 12.0), (5.0, 4.4, 12.0), (5.0, 4.9, 10.8), (-10.0, 4.9, 10.8), UV_ROOF_BLUE_CORR, 1)
    add_quad_g(bm, (-10.0, 4.2, 12.0), (5.0, 4.2, 12.0), (5.0, 4.4, 12.0), (-10.0, 4.4, 12.0), UV_IND_WALL_BLUE, 0)

    # --- C. HALL 3 (East Linked Logistics Hall, X = +11.5..+32.8, 21.3m W x 19.2m D) ---
    add_box_g(bm, 11.5, 32.8, 0.0, 2.8, -9.6, 9.6, UV_ROOF_CONCRETE, mat_idx=1, skip_top=True, skip_bottom=True)
    add_box_g(bm, 11.5, 32.8, 2.8, 8.4, -9.6, 9.6, UV_IND_CLAD_TOP, uv_back=UV_IND_CLAD_TOP, uv_side=UV_IND_WALL_BLUE, mat_idx=0, skip_top=True, skip_bottom=True)
    add_gable_roof_z(
        bm, 11.5, 32.8, -9.6, 9.6,
        y_eave=8.3, y_ridge=11.4,
        uv_roof=UV_ROOF_BLUE_CORR, uv_gable=UV_IND_WALL_BLUE,
        mat_roof=1, mat_gable=0,
        overhang_z=0.50, overhang_x=0.18,
    )
    # 3 rooftop industrial exhaust/HVAC vent housings along Hall 3 & Hall 1
    for vx, vy, vz in ((16.5, 10.7, 0.0), (26.5, 10.7, 0.0), (-29.0, 10.8, -4.5)):
        add_box_g(
            bm, vx - 1.6, vx + 1.6, vy, vy + 1.45, vz - 1.3, vz + 1.3,
            uv_front=UV_IND_LOUVER, uv_back=UV_IND_LOUVER, uv_side=UV_IND_WALL_BLUE, uv_top=UV_ROOF_ZINC_CORR,
            mat_idx=0, mat_top=1, skip_top=False, skip_bottom=True,
        )

    # --- D. TWO CYLINDRICAL STEEL WATER / INDUSTRIAL SILOS (East Pad, X = +34.5..+41.8) ---
    # Primary tall steel silo (R=2.55m, H=14.6m) + Secondary silo (R=2.05m, H=11.9m)
    add_vertical_silo_g(bm, 37.6, -2.6, 0.0, 12.8, 14.6, 2.55, UV_IND_CLAD_MID, UV_ROOF_ZINC_CORR, mat_body=0, mat_cap=1, segs=10)
    add_vertical_silo_g(bm, 38.4,  4.4, 0.0, 10.4, 11.9, 2.05, UV_IND_WALL_BLUE, UV_ROOF_BLUE_CORR, mat_body=0, mat_cap=1, segs=10)
    # Overhead steel pipe bridge linking Hall 3 to Primary Silo
    add_box_g(
        bm, 32.5, 37.6, 8.8, 9.6, -3.1, -2.1,
        uv_front=UV_IND_WALL_BLUE, uv_back=UV_IND_WALL_BLUE, uv_side=UV_IND_WALL_BLUE, uv_top=UV_ROOF_ZINC_CORR,
        mat_idx=0, mat_top=1, skip_left=True, skip_right=True, skip_top=False, skip_bottom=False,
    )

    # --- E. CONTINUOUS CONCRETE PERIMETER FENCE BASE + PILLARS + SIDE LOADING DOCK ---
    # Subdivided into 4 anti-stretch wall segments along front & rear (+Z / -Z) + structural fence pillars
    seg_xs = (-42.0, -21.0, 0.0, 21.0, 42.0)
    for si in range(4):
        sx0, sx1 = seg_xs[si], seg_xs[si + 1]
        # Front perimeter fence (+Z = 11.68..12.0)
        add_box_g(
            bm, sx0, sx1, 0.0, 2.35, 11.68, 12.00,
            uv_front=UV_ROOF_CONCRETE, uv_back=UV_ROOF_CONCRETE, uv_side=UV_ROOF_CONCRETE, uv_top=UV_ROOF_PLASTER,
            mat_idx=1, skip_left=(si > 0), skip_right=(si < 3), skip_top=False, skip_bottom=True,
        )
        # Rear perimeter fence (-Z = -12.0..-11.68)
        add_box_g(
            bm, sx0, sx1, 0.0, 2.35, -12.00, -11.68,
            uv_front=UV_ROOF_CONCRETE, uv_back=UV_ROOF_CONCRETE, uv_side=UV_ROOF_CONCRETE, uv_top=UV_ROOF_PLASTER,
            mat_idx=1, skip_left=(si > 0), skip_right=(si < 3), skip_top=False, skip_bottom=True,
        )
    # 5 concrete perimeter fence pillars along front (+Z) + rear loading bay canopy + factory guardhouse office
    for px in (-41.7, -21.0, 0.0, 21.0, 41.7):
        add_box_g(
            bm, px - 0.30, px + 0.30, 0.0, 2.75, 11.55, 12.12,
            uv_front=UV_ROOF_PLASTER, uv_back=UV_ROOF_PLASTER, uv_side=UV_ROOF_PLASTER, uv_top=UV_ROOF_CONCRETE,
            mat_idx=1, skip_top=False, skip_bottom=True,
        )
    # Rear loading dock canopy (-Z on Hall 2) + small concrete KCN security booth at SE yard corner
    add_quad_g(bm, (6.0, 4.4, -12.0), (-9.0, 4.4, -12.0), (-9.0, 4.9, -10.8), (6.0, 4.9, -10.8), UV_ROOF_BLUE_CORR, 1)
    add_box_g(
        bm, 33.8, 38.6, 0.0, 3.6, 7.6, 11.4,
        uv_front=UV_IND_CLERESTORY, uv_back=UV_IND_WALL_BLUE, uv_side=UV_IND_WALL_BLUE, uv_top=UV_ROOF_BLUE_CORR,
        mat_idx=0, mat_top=1, skip_top=False, skip_bottom=True,
    )

    for v in bm.verts:
        if v.co.z < 0.01:
            v.co.z = 0.0

    obj = bm_to_object("Kit_VN_Belt3_KCNHorizonStrip", bm, [m_ind, m_roof], smooth=False)

    ao_stats = tku.bake_vertex_ao_and_dirt(
        obj,
        dirt_height_m=3.10,
        dirt_min=0.58,
        ao_samples=16,
        ao_dist_m=3.50,
        ao_strength=0.40,
        ground_dirt_tint=(0.93, 0.90, 0.85),
    )

    out_path = os.path.join(BUILDINGS_DIR, "kit_vn_belt3_kcn_horizon_strip.glb")
    res = tku.export_toe3_glb([obj], out_path, tex_uri_map=TEX_URI_MAP)
    patch_glb_materials(
        out_path,
        {
            "mat_b3_kcn_industrial": {"baseColorFactor": [0.77, 0.78, 0.79, 1.0], "normalScale": 0.36},
            "mat_b3_kcn_roof_conc":  {"baseColorFactor": [0.79, 0.78, 0.76, 1.0], "normalScale": 0.38},
        },
    )
    res["bytes"] = os.path.getsize(out_path)
    res["ao_stats"] = ao_stats
    assert 240 <= res["tris"] <= 360, f"kcn_horizon_strip tris={res['tris']} outside [240..360]"
    assert -0.005 <= res["aabb"]["y"][0] <= 0.005, f"kcn_horizon_strip minY={res['aabb']['y'][0]}"
    print(f"  [BELT3_KCN]   tris={res['tris']} | {res['bytes']/1024:.1f} KB | AABB={res['aabb']} | AO={ao_stats}")
    return res


# ===========================================================================
# 3. kit_vn_belt2_town_roofline_strip.glb (~46m W x 15m D x 9-14m H, 280-390 tris)
# ===========================================================================
def build_03_kit_vn_belt2_town_roofline_strip() -> dict:
    tku.clear_blender_scene()

    # 3 shared materials (0 new VRAM): facades_res + km02_suburban + materials_roof
    m_fac = tku.make_external_pbr_mat(
        "mat_b2_town_facades",
        albedo_path="vn_facades_res_albedo.jpg",
        normal_path="vn_facades_res_normal.png",
        orm_path="vn_facades_res_orm.png",
        roughness=0.86,
        metallic=0.0,
        normal_strength=0.36,
    )
    m_sub = tku.make_external_pbr_mat(
        "mat_b2_town_suburban",
        albedo_path="vn_km02_suburban_albedo.jpg",
        normal_path="vn_km02_suburban_normal.png",
        orm_path="vn_km02_suburban_orm.png",
        roughness=0.87,
        metallic=0.0,
        normal_strength=0.36,
    )
    m_roof = tku.make_external_pbr_mat(
        "mat_b2_town_roofs",
        albedo_path="vn_materials_roof_albedo.jpg",
        normal_path="vn_materials_roof_normal.png",
        orm_path="vn_materials_roof_orm.png",
        roughness=0.82,
        metallic=0.0,
        normal_strength=0.38,
    )

    bm = bmesh.new()

    # Mid-distance Belt 2 (44-90m) Vietnamese town neighborhood cluster: 46.0m W (X in [-23..+23]), 15.0m D (Z in [-7.5..+7.5])
    # Features a genuine 3.2m shaded Vietnamese alley notch (hem) at X in [+2.0..+5.2] separating West (4 units) & East (3 units).
    # Tuple: (x0, x1, z0, z1, h_wall, gf_mat, gf_uv, up_mat, up_uv, side_uv, roof_kind, balc_y)
    houses = [
        # West neighborhood row (4 varied 1F-3F houses)
        (-23.0, -16.2, -6.8,  6.9,  8.8, 1, UV_SUB_SHOP_AWNING, 1, UV_SUB_WEATHERED_2F, UV_SUB_OCHRE_TRIM,  "clay_gable",  0.0),
        (-16.2,  -9.6, -7.4,  7.5, 11.8, 0, UV_FRES_SHUTTER,    0, UV_FRES_BALC_CREAM,  UV_FRES_CREAM_WALL, "stair_parap", 7.2),
        ( -9.6,  -4.0, -6.4,  6.4,  6.8, 1, UV_SUB_SHOP_AWNING, 1, UV_SUB_OCHRE_TRIM,   UV_SUB_OCHRE_TRIM,  "green_shed",  0.0),
        ( -4.0,   2.0, -7.2,  7.3, 10.6, 0, UV_FRES_SHUTTER,    1, UV_SUB_MOD_THAI,     UV_FRES_CREAM_WALL, "thai_parap",  6.8),
        # --- SHADED ALLEY NOTCH GAP (X = +2.0..+5.2, 3.2m wide hem) ---
        # East neighborhood row (3 varied 2F-3F houses)
        (  5.2,  11.4, -7.5,  7.4, 11.8, 0, UV_FRES_SHUTTER,    0, UV_FRES_MOD_GREY,    UV_FRES_GREY_WALL,  "zinc_cap",    7.6),
        ( 11.4,  17.4, -6.8,  6.9,  8.9, 1, UV_SUB_SHOP_AWNING, 0, UV_FRES_TRAD_MINT,   UV_FRES_OCHRE_WALL, "clay_gable",  0.0),
        ( 17.4,  23.0, -7.1,  7.2,  9.8, 0, UV_FRES_SHUTTER,    1, UV_SUB_WEATHERED_2F, UV_SUB_OCHRE_TRIM,  "blue_shed",   6.2),
    ]

    for idx, (x0, x1, z0, z1, hw, gf_m, gf_uv, up_m, up_uv, sd_uv, rkind, balc_y) in enumerate(houses):
        y_gf = 3.35
        # 1. Ground-floor base (Y = 0.0..3.35m) for crisp lower-wall foot dirt & shopfront awnings
        add_box_g(
            bm, x0, x1, 0.0, y_gf, z0, z1,
            uv_front=gf_uv, uv_back=gf_uv, uv_side=sd_uv,
            mat_idx=gf_m, mat_side=up_m,
            skip_top=True, skip_bottom=True,
        )
        # 2. Upper residential volume (Y = 3.35..hw)
        has_pitched = rkind in ("clay_gable", "green_shed", "blue_shed")
        add_box_g(
            bm, x0, x1, y_gf, hw, z0, z1,
            uv_front=up_uv, uv_back=up_uv, uv_side=sd_uv, uv_top=UV_ROOF_CONCRETE,
            mat_idx=up_m, mat_top=2,
            skip_top=has_pitched, skip_bottom=True,
        )

        # 3. Projecting Vietnamese concrete balcony slabs, recessed shadow bays & overhang eaves (front +Z & rear -Z)
        if balc_y > 1.0:
            bx0, bx1 = x0 + 0.45, x1 - 0.45
            # Front projecting balcony slab + low parapet wall (deep overhang shadow!)
            add_box_g(
                bm, bx0, bx1, balc_y, balc_y + 0.95, z1, z1 + 0.78,
                uv_front=UV_ROOF_PLASTER, uv_back=UV_ROOF_PLASTER, uv_side=UV_ROOF_PLASTER, uv_top=UV_ROOF_CONCRETE,
                mat_idx=2, skip_back=True, skip_top=False, skip_bottom=False,
            )
            # Upper window rain-drip eyebrow ledge & subtle dark recess shadow strip on front (+Z)
            add_quad_g(bm, (bx0 + 0.25, balc_y + 0.98, z1 + 0.05), (bx1 - 0.25, balc_y + 0.98, z1 + 0.05), (bx1 - 0.25, balc_y + 2.30, z1 + 0.05), (bx0 + 0.25, balc_y + 2.30, z1 + 0.05), UV_FRES_DARK_RECESS, 0)
            add_box_g(
                bm, bx0 - 0.15, bx1 + 0.15, balc_y + 2.32, balc_y + 2.52, z1, z1 + 0.55,
                uv_front=UV_ROOF_PLASTER, uv_side=UV_ROOF_PLASTER, uv_top=UV_ROOF_CONCRETE, uv_bottom=UV_ROOF_CONCRETE,
                mat_idx=2, skip_back=True, skip_top=False, skip_bottom=False,
            )
            # Rear matching projecting balcony box & overhang brow (-Z)
            add_box_g(
                bm, bx0, bx1, balc_y, balc_y + 0.85, z0 - 0.65, z0,
                uv_front=UV_ROOF_PLASTER, uv_back=UV_ROOF_PLASTER, uv_side=UV_ROOF_PLASTER, uv_top=UV_ROOF_CONCRETE, uv_bottom=UV_ROOF_CONCRETE,
                mat_idx=2, skip_front=True, skip_top=False, skip_bottom=False,
            )
            add_quad_g(bm, (bx1, balc_y + 2.2, z0 - 0.55), (bx0, balc_y + 2.2, z0 - 0.55), (bx0, balc_y + 2.2, z0), (bx1, balc_y + 2.2, z0), UV_ROOF_CONCRETE, 2)
        else:
            # Ground-floor corrugated rain-drip overhang awning on front (+Z) & rear (-Z) of 1F-2F houses
            add_quad_g(bm, (x0 + 0.15, y_gf - 0.35, z1 + 0.95), (x1 - 0.15, y_gf - 0.35, z1 + 0.95), (x1 - 0.15, y_gf + 0.10, z1), (x0 + 0.15, y_gf + 0.10, z1), UV_ROOF_ZINC_CORR, 2)
            add_quad_g(bm, (x1 - 0.15, y_gf - 0.30, z0 - 0.80), (x0 + 0.15, y_gf - 0.30, z0 - 0.80), (x0 + 0.15, y_gf + 0.10, z0), (x1 - 0.15, y_gf + 0.10, z0), UV_ROOF_ZINC_CORR, 2)
            # Subtle upper-floor window sunhood brow on 2F terracotta/green-tin houses
            if hw >= 8.0:
                add_box_g(
                    bm, x0 + 0.75, x1 - 0.75, hw - 1.35, hw - 1.15, z1, z1 + 0.42,
                    uv_front=UV_ROOF_PLASTER, uv_side=UV_ROOF_PLASTER, uv_top=UV_ROOF_CONCRETE, uv_bottom=UV_ROOF_CONCRETE,
                    mat_idx=2, skip_back=True, skip_top=False, skip_bottom=False,
                )

        # 4. Varied Belt-2 Vietnamese Roofline Caps
        if rkind == "clay_gable":
            add_gable_roof_z(
                bm, x0, x1, z0, z1,
                y_eave=hw - 0.18, y_ridge=hw + 2.45,
                uv_roof=UV_ROOF_CLAY_TILE, uv_gable=sd_uv,
                mat_roof=2, mat_gable=up_m,
                overhang_z=0.62, overhang_x=0.16,
            )
        elif rkind == "green_shed":
            add_shed_roof_z(
                bm, x0, x1, z0, z1,
                y_front=hw - 0.10, y_back=hw + 1.65,
                uv_roof=UV_ROOF_GREEN_CORR, uv_gable=sd_uv,
                mat_roof=2, mat_gable=up_m,
                overhang_z=0.55,
            )
        elif rkind == "blue_shed":
            add_shed_roof_z(
                bm, x0, x1, z0, z1,
                y_front=hw + 1.55, y_back=hw - 0.10,
                uv_roof=UV_ROOF_BLUE_CORR, uv_gable=sd_uv,
                mat_roof=2, mat_gable=up_m,
                overhang_z=0.55,
            )
        elif rkind == "stair_parap":
            # Stepped rooftop terrace parapet + iconic VN rooftop stair tower (reaching 13.8m peak!)
            cx = 0.5 * (x0 + x1)
            add_box_g(
                bm, cx - 1.9, cx + 1.9, hw, hw + 2.00, -2.6, 2.0,
                uv_front=UV_ROOF_PLASTER, uv_back=UV_ROOF_PLASTER, uv_side=UV_ROOF_PLASTER, uv_top=UV_ROOF_CONCRETE,
                mat_idx=2, skip_top=False, skip_bottom=True,
            )
            add_quad_g(bm, (x0, hw, z1), (x1, hw, z1), (x1, hw + 0.90, z1), (x0, hw + 0.90, z1), UV_ROOF_PLASTER, 2)
            add_quad_g(bm, (x1, hw, z0), (x0, hw, z0), (x0, hw + 0.90, z0), (x1, hw + 0.90, z0), UV_ROOF_PLASTER, 2)
        elif rkind == "thai_parap":
            # Stepped front/rear blue-tile mansard parapet crown
            add_quad_g(bm, (x0, hw, z1 + 0.32), (x1, hw, z1 + 0.32), (x1, hw + 1.15, z1 - 0.35), (x0, hw + 1.15, z1 - 0.35), UV_SUB_TILE_ACCENT, 1)
            add_quad_g(bm, (x1, hw, z0 - 0.32), (x0, hw, z0 - 0.32), (x0, hw + 1.15, z0 + 0.35), (x1, hw + 1.15, z0 + 0.35), UV_SUB_TILE_ACCENT, 1)
        elif rkind == "zinc_cap":
            # Modern 3F house w/ stepped concrete parapet + raised zinc anti-heat roof cap (mai ton chong nong)
            add_box_g(
                bm, x0 + 0.25, x1 - 0.25, hw, hw + 0.85, z0 + 0.2, z1 - 0.2,
                uv_front=UV_ROOF_PLASTER, uv_back=UV_ROOF_PLASTER, uv_side=UV_ROOF_PLASTER, uv_top=UV_ROOF_CONCRETE,
                mat_idx=2, skip_top=False, skip_bottom=True,
            )
            add_shed_roof_z(
                bm, x0 + 0.35, x1 - 0.35, z0 + 0.4, z1 - 0.4,
                y_front=hw + 1.05, y_back=hw + 1.85,
                uv_roof=UV_ROOF_ZINC_CORR, uv_gable=UV_ROOF_PLASTER,
                mat_roof=2, mat_gable=2,
                overhang_z=0.30,
            )

    # Shaded Vietnamese Alley Notch (hem) deep-recess rear garden wall & overhead utility portal beam
    # Gives strong architectural framing & crevice AO between House 4 (X=+2.0) and House 5 (X=+5.2)
    add_box_g(
        bm, 2.0, 5.2, 0.0, 2.45, -5.8, -5.2,
        uv_front=UV_ROOF_CONCRETE, uv_back=UV_ROOF_CONCRETE, uv_side=UV_ROOF_CONCRETE, uv_top=UV_ROOF_PLASTER,
        mat_idx=2, skip_left=True, skip_right=True, skip_top=False, skip_bottom=True,
    )
    add_box_g(
        bm, 2.0, 5.2, 4.4, 4.95, 4.8, 5.4,
        uv_front=UV_ROOF_PLASTER, uv_back=UV_ROOF_PLASTER, uv_top=UV_ROOF_CONCRETE, uv_bottom=UV_ROOF_CONCRETE,
        mat_idx=2, skip_left=True, skip_right=True, skip_top=False, skip_bottom=False,
    )

    for v in bm.verts:
        if v.co.z < 0.01:
            v.co.z = 0.0

    obj = bm_to_object("Kit_VN_Belt2_TownRooflineStrip", bm, [m_fac, m_sub, m_roof], smooth=False)

    ao_stats = tku.bake_vertex_ao_and_dirt(
        obj,
        dirt_height_m=3.40,
        dirt_min=0.56,
        ao_samples=16,
        ao_dist_m=3.60,
        ao_strength=0.42,
        ground_dirt_tint=(0.94, 0.90, 0.83),
    )

    out_path = os.path.join(BUILDINGS_DIR, "kit_vn_belt2_town_roofline_strip.glb")
    res = tku.export_toe3_glb([obj], out_path, tex_uri_map=TEX_URI_MAP)
    patch_glb_materials(
        out_path,
        {
            "mat_b2_town_facades":  {"baseColorFactor": [0.79, 0.78, 0.76, 1.0], "normalScale": 0.36},
            "mat_b2_town_suburban": {"baseColorFactor": [0.79, 0.78, 0.76, 1.0], "normalScale": 0.36},
            "mat_b2_town_roofs":    {"baseColorFactor": [0.80, 0.78, 0.75, 1.0], "normalScale": 0.38},
        },
    )
    res["bytes"] = os.path.getsize(out_path)
    res["ao_stats"] = ao_stats
    assert 280 <= res["tris"] <= 390, f"town_roofline_strip tris={res['tris']} outside [280..390]"
    assert -0.005 <= res["aabb"]["y"][0] <= 0.005, f"town_roofline_strip minY={res['aabb']['y'][0]}"
    print(f"  [BELT2_TOWN]  tris={res['tris']} | {res['bytes']/1024:.1f} KB | AABB={res['aabb']} | AO={ao_stats}")
    return res


# ===========================================================================
# 4. forest_vn_belt3_canopy_strip.glb (~76m W x 28m D x 13-19m H, 220-340 tris)
# ===========================================================================
def _bm_add_trunk_g(bm, cx: float, cz: float, y_bot: float, h: float, r_bot: float, r_top: float, lean_x: float, lean_z: float, segs: int = 4, mat_idx: int = 0):
    ring0, ring1 = [], []
    for k in range(segs):
        a = 2.0 * math.pi * k / float(segs)
        ca, sa = math.cos(a), math.sin(a)
        ring0.append(bm.verts.new(tku.g2b(cx + r_bot * ca, y_bot, cz - r_bot * sa)))
        ring1.append(bm.verts.new(tku.g2b(cx + lean_x + r_top * ca, h, cz + lean_z - r_top * sa)))
    u0, v0, u1, v1 = UV_BARK_FULL
    uv_layer = bm.loops.layers.uv.verify()
    for k in range(segs):
        kn = (k + 1) % segs
        tu0 = u0 + (u1 - u0) * (k / float(segs))
        tu1 = u0 + (u1 - u0) * ((k + 1) / float(segs))
        f = bm.faces.new((ring0[k], ring0[kn], ring1[kn], ring1[k]))
        f.material_index = mat_idx
        for lp, uv in zip(f.loops, ((tu0, v0), (tu1, v0), (tu1, v1), (tu0, v1))):
            lp[uv_layer].uv = uv


def _apply_canopy_dome_normals(obj, dome_centers_g: list, face_dome_idx: list, upward_bias: float = 0.58) -> None:
    """Smooth outward + upward dome normals for soft seamless shading out to 660m with vn_foliage_mobile.gdshader."""
    mesh = obj.data
    mesh.polygons.foreach_set("use_smooth", [True] * len(mesh.polygons))
    mesh.update()
    centers_b = [tku.g2b(*c) for c in dome_centers_g]
    up_v = Vector((0.0, 0.0, float(upward_bias)))
    loop_nrms = [(0.0, 0.0, 1.0)] * len(mesh.loops)
    for poly in mesh.polygons:
        cb = centers_b[face_dome_idx[poly.index]]
        pn = poly.normal.normalized() if poly.normal.length > 1e-6 else Vector((0.0, 0.0, 1.0))
        if pn.z < 0.0:
            pn = -pn
        for li in poly.loop_indices:
            vco = mesh.vertices[mesh.loops[li].vertex_index].co
            d = vco - cb
            rv = d.normalized() if d.length > 1e-5 else Vector((0.0, 0.0, 1.0))
            cn = (rv + up_v).normalized()
            fn = (pn * 0.25 + cn * 0.75).normalized()
            if fn.z < 0.20:
                fn = Vector((fn.x, fn.y, 0.20)).normalized()
            loop_nrms[li] = (fn.x, fn.y, fn.z)
    mesh.normals_split_custom_set(loop_nrms)
    mesh.update()


def _inject_belt3_canopy_ao_float(glb_path: str, domes_ao: list) -> dict:
    """Write lossless FLOAT VEC4 COLOR_0:
       - Foliage cards: rich Height + Core Vertex AO from 0.42 (inner/base) -> 0.98 (sunlit outer tips)
       - Bark trunks: grounded dark woodland base (0.42) -> mid bole (0.76) -> shaded canopy collar (0.52)
    """
    gltf, bin_data = load_glb(glb_path)
    mats = gltf.get("materials", [])
    c_min, c_max = 9.0, -9.0

    for mesh in gltf.get("meshes", []):
        for prim in mesh.get("primitives", []):
            mi = prim.get("material", -1)
            is_mask = (0 <= mi < len(mats)) and (mats[mi].get("alphaMode") == "MASK")
            pts = read_acc_vec3(gltf, bin_data, prim["attributes"]["POSITION"])
            cols = []
            if is_mask:
                for (px, py, pz) in pts:
                    best_d = 999.0
                    best_top = 16.0
                    for (dx, dy, dz, rad, htop) in domes_ao:
                        dist = math.sqrt(((px - dx) / rad) ** 2 + ((py - dy) / (rad * 0.68)) ** 2 + ((pz - dz) / (rad * 0.90)) ** 2)
                        if dist < best_d:
                            best_d = dist
                            best_top = htop
                    rn = min(1.0, best_d)
                    hn = max(0.0, min(1.0, (py - 0.8) / max(3.0, best_top - 1.2)))
                    score = max(0.0, min(1.0, 0.42 * rn + 0.58 * hn))
                    ao = 0.42 + 0.56 * (score ** 0.95)
                    c_min = min(c_min, ao)
                    c_max = max(c_max, ao)
                    # Subtle warm-sunlit top & cool-olive base gradient matching tropical canopy
                    cols.append((ao * 0.97, ao * 1.00, ao * 0.92, 1.0))
            else:
                ys = [p[1] for p in pts]
                y0, y1 = min(ys), max(ys)
                for (_, py, _) in pts:
                    ht = max(0.0, min(1.0, (py - y0) / max(0.5, y1 - y0)))
                    ao = 0.42 + 0.34 * math.sin(ht * math.pi * 0.82)
                    c_min = min(c_min, ao)
                    c_max = max(c_max, ao)
                    cols.append((ao, ao * 0.98, ao * 0.93, 1.0))

            raw = b"".join(struct.pack("<ffff", *c) for c in cols)
            bv = append_bv(gltf, bin_data, raw, target=34962)
            acc = append_acc(gltf, bv, 5126, len(cols), "VEC4")
            prim["attributes"]["COLOR_0"] = acc

    save_glb(glb_path, gltf, bin_data)
    return {"min": round(c_min, 3), "max": round(c_max, 3), "span": round(c_max - c_min, 3)}


def build_04_forest_vn_belt3_canopy_strip() -> dict:
    tku.clear_blender_scene()

    m_bark = tku.make_external_pbr_mat(
        "mat_b3_canopy_bark",
        albedo_path="vn_foliage_bark_albedo.jpg",
        normal_path="vn_foliage_bark_normal.png",
        roughness=0.88,
        metallic=0.0,
        double_sided=False,
        normal_strength=0.45,
    )
    m_canopy = tku.make_external_pbr_mat(
        "mat_b3_canopy_foliage",
        albedo_path="vn_foliage_atlas_rgba.png",
        roughness=0.82,
        metallic=0.0,
        alpha_mask=True,
        double_sided=True,
    )

    bm_trunks = bmesh.new()
    bm_canopy = bmesh.new()
    face_dome_idx = []

    # 7 undulating tropical woodland / hillside jungle canopy domes spanning ~76m W (X in [-38..+38]) x 28m D (Z in [-14..+14]) x 13-19m H
    # (cx, core_y, cz, rad_xz, peak_h, trunk_h, r_bot)
    domes = [
        (-30.5,  6.8, -1.8, 10.6, 14.6,  8.2, 0.50),
        (-19.8,  8.2,  2.4, 11.4, 17.4,  9.8, 0.56),
        ( -9.2,  6.4, -3.4, 10.8, 13.8,  7.6, 0.48),
        (  1.2,  8.8,  0.8, 12.2, 18.8, 10.6, 0.62),  # Emergent rainforest giant peak (~18.8m)
        ( 12.2,  7.2, -2.6, 11.0, 15.6,  8.8, 0.52),
        ( 22.4,  7.8,  2.8, 11.2, 16.8,  9.4, 0.55),
        ( 31.2,  6.2, -1.2, 10.2, 13.4,  7.4, 0.46),
    ]
    dome_centers_g = [(d[0], d[1], d[2]) for d in domes]
    domes_ao = [(d[0], d[1], d[2], d[3], d[4]) for d in domes]

    # A. 7 dark wooded bark trunks rooted cleanly at Y = -0.075m (7 x 8 = 56 tris!)
    for idx, (cx, _cy, cz, _rad, _pk, th, rb) in enumerate(domes):
        lx = 0.65 * math.sin(idx * 2.1 + 0.4)
        lz = 0.55 * math.cos(idx * 1.7 + 0.3)
        _bm_add_trunk_g(bm_trunks, cx, cz, -0.075, th, rb, rb * 0.48, lx, lz, segs=4, mat_idx=0)

    def add_tight_card(cx, cy, cz, sw, sh, yaw_deg, tilt_up_deg, roll_deg, uv_rect, dome_i, ccut=0.31):
        yr = math.radians(yaw_deg)
        tr = math.radians(tilt_up_deg)
        n_dir = Vector((math.cos(yr) * math.cos(tr), math.sin(tr), math.sin(yr) * math.cos(tr))).normalized()
        base_up = Vector((0.0, 1.0, 0.0)) if abs(n_dir.y) < 0.92 else Vector((0.0, 0.0, 1.0))
        right0 = base_up.cross(n_dir).normalized()
        up0 = n_dir.cross(right0).normalized()
        rr = math.radians(roll_deg)
        up_dir = (up0 * math.cos(rr) + right0 * math.sin(rr)).normalized()
        faces = tku.bm_add_tight_leaf_card_g(
            bm_canopy,
            center_g=(cx, cy, cz),
            size_w=sw,
            size_h=sh,
            normal_dir_g=(n_dir.x, n_dir.y, n_dir.z),
            up_dir_g=(up_dir.x, up_dir.y, up_dir.z),
            uv_rect=uv_rect,
            mat_idx=0,
            corner_cut=ccut,
        )
        for _ in faces:
            face_dome_idx.append(dome_i)

    # B. Multi-tier tight-cropped octagonal canopy cards (41 cards x 6 tris = 246 tris; total = 56 + 246 = 302 tris!)
    #    - Per dome (7 domes x 4 cards = 28 upper/mid interlocking crown cards covering 360 deg + tilted crest!)
    #    - Plus 13 low-tier grounded woodland undergrowth skirt cards bridging Y = 0.0..6.5m seamlessly!
    for di, (cx, cy, cz, rad, peak_h, _, _) in enumerate(domes):
        uv_main = UV_FOL_LEAF_A if (di % 2 == 0) else UV_FOL_LEAF_B
        uv_alt = UV_FOL_LEAF_B if (di % 2 == 0) else UV_FOL_LEAF_A

        # 1. Front-facing & oblique sunlit mid-crown card (+Z facing toward highway!)
        add_tight_card(
            cx + 0.8 * math.sin(di * 1.3), cy + 1.8, cz + rad * 0.42,
            sw=rad * 1.68, sh=peak_h * 0.68,
            yaw_deg=90.0 + (18.0 if di % 2 == 0 else -18.0),
            tilt_up_deg=24.0, roll_deg=10.0 * (1 if di % 2 == 0 else -1),
            uv_rect=uv_main, dome_i=di,
        )
        # 2. Rear-facing oblique crown card (-Z facing)
        add_tight_card(
            cx - 0.8 * math.cos(di * 1.7), cy + 1.4, cz - rad * 0.42,
            sw=rad * 1.64, sh=peak_h * 0.66,
            yaw_deg=270.0 + (-20.0 if di % 2 == 0 else 20.0),
            tilt_up_deg=22.0, roll_deg=-12.0 * (1 if di % 2 == 0 else -1),
            uv_rect=uv_alt, dome_i=di,
        )
        # 3. Cross-angled lateral volume card (gives lush depth from oblique & side drive-by angles!)
        add_tight_card(
            cx + (1.2 if di % 2 == 0 else -1.2), cy + 2.2, cz,
            sw=rad * 1.72, sh=peak_h * 0.72,
            yaw_deg=16.0 if di % 2 == 0 else 164.0,
            tilt_up_deg=18.0, roll_deg=8.0,
            uv_rect=uv_main, dome_i=di,
        )
        # 4. Sunlit elevated crown peak dome cap (tilted 48 deg so zero knife-edge pancake!)
        add_tight_card(
            cx, peak_h - 3.6, cz + (0.6 if di % 2 == 0 else -0.6),
            sw=rad * 1.56, sh=rad * 1.38,
            yaw_deg=(di * 57.0 + 35.0) % 360.0,
            tilt_up_deg=48.0, roll_deg=(di * 23.0) % 30.0 - 15.0,
            uv_rect=uv_alt, dome_i=di,
        )

    # C. 13 Grounded Woodland Understory / Brush Skirt Cards (Y ~ 0.1..7.5m, fills gaps between trunks!)
    skirt_specs = [
        (-32.5, 3.6,  5.6, 13.5, 7.6,  82.0, 18.0,  6.0, 0),
        (-25.0, 3.8, -6.2, 14.0, 8.0, 260.0, 16.0, -8.0, 1),
        (-18.2, 3.9,  7.4, 14.2, 8.0,  96.0, 20.0,  8.0, 1),
        (-11.5, 3.5,  5.2, 13.6, 7.4,  76.0, 16.0, -6.0, 2),
        ( -4.2, 3.8, -7.2, 14.5, 8.2, 274.0, 18.0,  6.0, 3),
        (  2.0, 4.1,  6.8, 15.0, 8.4,  92.0, 20.0, -8.0, 3),
        (  8.8, 3.6,  5.8, 13.8, 7.6, 104.0, 18.0,  6.0, 4),
        ( 15.8, 3.8, -6.8, 14.2, 8.0, 258.0, 18.0, -6.0, 4),
        ( 22.8, 3.9,  7.2, 14.4, 8.0,  86.0, 20.0,  8.0, 5),
        ( 30.8, 3.5,  5.2, 13.4, 7.4,  98.0, 16.0, -8.0, 6),
        ( 29.5, 3.6, -5.8, 13.2, 7.6, 266.0, 18.0,  6.0, 6),
        (-15.0, 4.2,  0.2, 14.0, 8.2,  24.0, 15.0,  8.0, 1),
        ( 16.5, 4.2,  0.4, 14.0, 8.2, 156.0, 15.0, -8.0, 4),
    ]
    for si, (sx, sy, sz, sw, sh, yw, tu, rl, di) in enumerate(skirt_specs):
        uv_sk = UV_FOL_LEAF_A if (si % 2 == 0) else UV_FOL_LEAF_B
        add_tight_card(sx, sy, sz, sw, sh, yw, tu, rl, uv_sk, di, ccut=0.32)

    # Clamp exact bounding envelope: ~76.0m W (X in [-38..+38]), ~28.0m D (Z in [-14..+14]), Y in [-0.075..18.9]
    for v in bm_trunks.verts:
        v.co.z = max(-0.075, v.co.z)
    for v in bm_canopy.verts:
        v.co.x = max(-38.0, min(38.0, v.co.x))
        v.co.y = max(-14.0, min(14.0, v.co.y))
        v.co.z = max(0.05, min(18.9, v.co.z))

    trunks_obj = bm_to_object("Forest_VN_Belt3_Canopy_Trunks", bm_trunks, [m_bark], smooth=True)
    canopy_obj = bm_to_object("Forest_VN_Belt3_Canopy_Foliage", bm_canopy, [m_canopy], smooth=True)
    _apply_canopy_dome_normals(canopy_obj, dome_centers_g, face_dome_idx, upward_bias=0.60)

    out_path = os.path.join(FOLIAGE_DIR, "forest_vn_belt3_canopy_strip.glb")
    res = tku.export_toe3_glb(
        [trunks_obj, canopy_obj],
        out_path,
        tex_uri_map=TEX_URI_MAP,
        foliage_mats={"mat_b3_canopy_foliage": 0.45},
    )
    patch_glb_materials(
        out_path,
        {
            "mat_b3_canopy_bark":    {"baseColorFactor": [0.74, 0.72, 0.68, 1.0], "roughnessFactor": 0.88, "normalScale": 0.45},
            "mat_b3_canopy_foliage": {"baseColorFactor": [0.78, 0.82, 0.74, 1.0], "roughnessFactor": 0.82},
        },
    )
    ao = _inject_belt3_canopy_ao_float(out_path, domes_ao)
    res["bytes"] = os.path.getsize(out_path)
    res["color_0_luma"] = ao
    assert 220 <= res["tris"] <= 340, f"belt3_canopy_strip tris={res['tris']} outside [220..340]"
    assert -0.08 <= res["aabb"]["y"][0] <= 0.04, f"belt3_canopy_strip minY={res['aabb']['y'][0]}"
    print(f"  [BELT3_CANOP] tris={res['tris']} | {res['bytes']/1024:.1f} KB | AABB={res['aabb']} | COLOR_0={ao}")
    return res


# ===========================================================================
# 2x2 QUAD-PANEL CYCLES DAYLIGHT QA SHEET (1280x720) -> _staging/world_vn_qa/
# ===========================================================================
def render_qa_contact_sheet() -> str:
    """Render 4 dedicated 640x360 Cycles daylight 3/4 showcases and stitch into a crisp 1280x720 QA sheet."""
    os.makedirs(QA_DIR, exist_ok=True)
    panel_specs = [
        ("buildings/kit_vn_belt3_urban_horizon_strip.glb", (34.0, 26.0, 68.0),  (0.0, 7.2, 0.0), 34.0),
        ("buildings/kit_vn_belt3_kcn_horizon_strip.glb",   (38.0, 30.0, 78.0),  (0.0, 6.8, 0.0), 34.0),
        ("buildings/kit_vn_belt2_town_roofline_strip.glb", (24.0, 20.0, 46.0),  (0.0, 6.2, 0.0), 35.0),
        ("foliage/forest_vn_belt3_canopy_strip.glb",       (36.0, 28.0, 74.0),  (0.0, 8.2, 0.0), 34.0),
    ]

    panels = []
    for idx, (rel_path, cam_g, tgt_g, lens_mm) in enumerate(panel_specs):
        tku.clear_blender_scene()
        scene = bpy.context.scene
        scene.render.engine = "CYCLES"
        scene.cycles.device = "CPU"
        scene.cycles.samples = 28
        scene.cycles.use_denoising = True
        scene.cycles.max_bounces = 6
        scene.cycles.transparent_max_bounces = 16
        scene.render.resolution_x = 640
        scene.render.resolution_y = 360
        scene.render.resolution_percentage = 100
        scene.render.image_settings.file_format = "PNG"
        scene.render.image_settings.color_mode = "RGBA"
        scene.view_settings.view_transform = "AgX"
        scene.view_settings.exposure = 0.12

        world = bpy.data.worlds.new(f"QA_World_{idx}")
        scene.world = world
        world.use_nodes = True
        nt = world.node_tree
        nt.nodes.clear()
        bg = nt.nodes.new("ShaderNodeBackground")
        bg.inputs["Color"].default_value = (0.50, 0.70, 0.94, 1.0)
        bg.inputs["Strength"].default_value = 0.85
        out = nt.nodes.new("ShaderNodeOutputWorld")
        nt.links.new(bg.outputs["Background"], out.inputs["Surface"])

        sun_d = bpy.data.lights.new("QA_Sun", type="SUN")
        sun_d.energy = 3.8
        sun_d.angle = math.radians(1.8)
        sun_d.color = (1.0, 0.96, 0.89)
        sun_o = bpy.data.objects.new("QA_Sun", sun_d)
        bpy.context.collection.objects.link(sun_o)
        sun_o.rotation_euler = (math.radians(44.0), math.radians(16.0), math.radians(-36.0))

        # Ground plane with natural tropical dusty soil / grass tone
        bpy.ops.mesh.primitive_plane_add(size=320.0, location=(0.0, 0.0, -0.01))
        gnd = bpy.context.active_object
        gm = bpy.data.materials.new("QA_Ground")
        gm.use_nodes = True
        bsdf_g = gm.node_tree.nodes["Principled BSDF"]
        bsdf_g.inputs["Base Color"].default_value = (0.20, 0.28, 0.16, 1.0) if "foliage" in rel_path else (0.30, 0.29, 0.25, 1.0)
        bsdf_g.inputs["Roughness"].default_value = 0.94
        gnd.data.materials.append(gm)

        full = os.path.join(tku.WORLD_VN_DIR, *rel_path.split("/"))
        bpy.ops.import_scene.gltf(filepath=full)

        # Wire vertex COLOR_0 into Principled BSDF Base Color in QA scene so baked AO/dirt is accurately previewed
        for mat in bpy.data.materials:
            if mat.name == "QA_Ground" or not mat.use_nodes:
                continue
            nt_m = mat.node_tree
            bsdf = next((n for n in nt_m.nodes if n.type == "BSDF_PRINCIPLED"), None)
            if bsdf is None:
                continue
            # Ensure foliage alpha cutoff matches Godot ALPHA_SCISSOR_THRESHOLD=0.45
            a_inp = bsdf.inputs.get("Alpha")
            if a_inp and a_inp.is_linked:
                src_a = a_inp.links[0].from_socket
                nt_m.links.remove(a_inp.links[0])
                gt = nt_m.nodes.new("ShaderNodeMath")
                gt.operation = "GREATER_THAN"
                gt.inputs[1].default_value = 0.45
                nt_m.links.new(src_a, gt.inputs[0])
                nt_m.links.new(gt.outputs["Value"], a_inp)
            bc = bsdf.inputs.get("Base Color")
            if bc and bc.is_linked:
                # Check if vertex color already wired by glTF importer
                already_vc = any(n.type in ("VERTEX_COLOR", "ATTRIBUTE") for n in nt_m.nodes)
                if not already_vc:
                    vc = nt_m.nodes.new("ShaderNodeVertexColor")
                    mul = nt_m.nodes.new("ShaderNodeMix")
                    mul.data_type = "RGBA"
                    mul.blend_type = "MULTIPLY"
                    mul.inputs["Factor"].default_value = 1.0
                    old_lk = bc.links[0]
                    src_s = old_lk.from_socket
                    nt_m.links.remove(old_lk)
                    nt_m.links.new(src_s, mul.inputs["A"])
                    nt_m.links.new(vc.outputs["Color"], mul.inputs["B"])
                    nt_m.links.new(mul.outputs["Result"], bc)

        cam_d = bpy.data.cameras.new("QA_Cam")
        cam_d.lens = lens_mm
        cam_d.clip_end = 500.0
        cam_o = bpy.data.objects.new("QA_Cam", cam_d)
        bpy.context.collection.objects.link(cam_o)
        cam_o.location = tku.g2b(*cam_g)
        direction = tku.g2b(*tgt_g) - cam_o.location
        cam_o.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
        scene.camera = cam_o

        tmp_panel = os.path.join(QA_DIR, f"_tmp_v0227_p{idx}.png")
        scene.render.filepath = tmp_panel
        bpy.ops.render.render(write_still=True)

        img = bpy.data.images.load(tmp_panel)
        arr = np.array(img.pixels[:], dtype=np.float32).reshape((360, 640, 4))
        panels.append(arr)
        bpy.data.images.remove(img)
        try:
            os.remove(tmp_panel)
        except OSError:
            pass

    # Stitch 2x2 grid into 1280x720 (Blender image buffer is bottom-to-top: row0=bottom, row1=top)
    canvas = np.zeros((720, 1280, 4), dtype=np.float32)
    canvas[360:720, 0:640, :]   = panels[0]  # Top-Left: Belt3 Urban Horizon Strip
    canvas[360:720, 640:1280, :] = panels[1] # Top-Right: Belt3 KCN Horizon Strip
    canvas[0:360,   0:640, :]   = panels[2]  # Bottom-Left: Belt2 Town Roofline Strip
    canvas[0:360,   640:1280, :] = panels[3] # Bottom-Right: Belt3 Forest Canopy Strip
    # Clean 2px dark divider lines
    canvas[359:361, :, :] = (0.08, 0.08, 0.08, 1.0)
    canvas[:, 639:641, :] = (0.08, 0.08, 0.08, 1.0)

    out_img = bpy.data.images.new("v0227_belt23_depth_qa", width=1280, height=720, alpha=True)
    out_img.pixels.foreach_set(canvas.ravel())
    out_img.filepath_raw = QA_SHEET_PATH
    out_img.file_format = "PNG"
    out_img.save()
    bpy.data.images.remove(out_img)
    tku.clear_blender_scene()
    print(f"[QA SHEET] Saved 1280x720 2x2 Cycles daylight QA sheet -> {QA_SHEET_PATH}")
    return QA_SHEET_PATH


def build_all_4_belt23_glbs() -> list:
    print("=== BUILDING 4 v0.2.27 BELT 2-3 DEPTH STRIP GLBs (+0 NEW TEXTURES) ===")
    results = [
        build_01_kit_vn_belt3_urban_horizon_strip(),
        build_02_kit_vn_belt3_kcn_horizon_strip(),
        build_03_kit_vn_belt2_town_roofline_strip(),
        build_04_forest_vn_belt3_canopy_strip(),
    ]
    tku.clear_blender_scene()
    tot_tris = sum(r["tris"] for r in results)
    tot_kb = sum(r["bytes"] for r in results) / 1024.0
    print(f"=== COMPLETE: 4/4 v0.2.27 BELT 2-3 DEPTH STRIP GLBs | Total Tris={tot_tris} | Disk={tot_kb:.1f} KB ===")
    for r in results:
        ax, ay, az = r["aabb"]["x"], r["aabb"]["y"], r["aabb"]["z"]
        print(
            f"  {os.path.basename(r['path']):40s} | W={ax[1]-ax[0]:5.2f}m H={ay[1]-ay[0]:5.2f}m "
            f"D={az[1]-az[0]:5.2f}m | minY={ay[0]:+.3f} | tris={r['tris']:3d} | {r['bytes']/1024:4.1f} KB | "
            f"COLOR_0={r.get('color_0_luma', r.get('ao_stats'))}"
        )
    return results


if __name__ == "__main__":
    build_all_4_belt23_glbs()
    if "--no-qa" not in sys.argv[1:]:
        render_qa_contact_sheet()
