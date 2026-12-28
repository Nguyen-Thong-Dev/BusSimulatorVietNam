#!/usr/bin/env python3
"""v0.2.12 (Build 38) seg_02b_tamhiep_daugiay Km 04 (Nga Tu Amata & Cong KCN Amata) +4 Rev 6.1/6.2 Hero GLBs.

Authority: ADR-0008 Rev 6.1 & Rev 6.2 (TOE3 100% PBR Reuse -> +0 new textures / +0.00 MB extra VRAM,
           Physical Albedo sRGB <= 0.85, Baked Vertex AO & Ground Dirt COLOR_0, 1-Seg Bevel &
           Face-Area Weighted Split Normals, 3D Recessed Sky-Reflective Glass roughness=0.09,
           100% Political & Commercial IP Neutrality).

Builds ALL 4 stage-12 Hero GLBs into assets/world_vn/heroes/ referencing ONLY existing external
relative ../textures/<file> URIs (ZERO embedded image binaries, +0 new textures!):

  1. assets/world_vn/heroes/hero_amata_kcn_gatehouse.glb  (<= 2,600 tris, clear_W>=16.4m, clear_H>=5.50m)
  2. assets/world_vn/heroes/hero_amata_admin_tower.glb    (<= 2,800 tris, 28x16x21.4m, 5F recessed teal glass)
  3. assets/world_vn/heroes/hero_amata_qcvn_gantry.glb    (<= 1,600 tris, span=25.6m, |X|>=12.2m, clear_H>=6.40m)
  4. assets/world_vn/heroes/hero_honai_garage_bay.glb     (<= 2,400 tris, 20x14x7.7m, bay_W>=7.5m, clear_H>=5.30m)

STRICT STAGE 3+ / ADR-0006 NEUTRALITY:
  - ZERO political flags, flagpoles, stars, slogans, party/state/military/religious emblems.
  - ZERO real copyrighted commercial brands (no real industrial park, bank, or lubricant trademarks).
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
UV_TRIM_NAVY_SINGLE_ROW = (0.010, 0.510, 0.990, 0.620)  # Dark slate matte single row
UV_TRIM_FLUTED_SILVER   = (0.010, 0.264, 0.990, 0.476)  # Fluted light silver-grey aluminum fascia
UV_TRIM_CREAM_STUCCO    = (0.010, 0.134, 0.990, 0.234)  # Warm cream-beige architectural stucco
UV_TRIM_CURB_RW         = (0.004, 0.066, 0.996, 0.114)  # Crisp red-and-off-white painted curbstone
UV_TRIM_PLINTH          = (0.010, 0.004, 0.990, 0.050)  # Weathered grey concrete plinth

# 2. vn_bonnuoc_qcvn_signs_albedo.jpg (512x512)
UV_SIGN_GALV_STEEL      = (0.512, 0.012, 0.988, 0.488)  # Weathered riveted galvanized steel

# 3. vn_km02_signs_props_albedo.jpg (1024x1024)
# BL Blue QCVN 3-lane speed-class board: "80 O TO | 60 XE KHACH | 50 XE MAY" (strictly u<=0.494!)
UV_SIGN_KM02_LANE_BLUE  = (0.006, 0.008, 0.494, 0.184)

# 4. vn_km05_signs_props_albedo.jpg (1024x1024)
# Row 4L top QCVN Blue directional board: "QL.1A | HUONG DAU GIAY - DA LAT"
UV_SIGN_KM05_QL1A_BLUE  = (0.008, 0.310, 0.490, 0.404)
# Row 3L lower QCVN Highway-Green express lane board: "LAN XE O TO - TOC DO TOI DA 60 KM/H - DI THANG"
UV_SIGN_KM05_LANE_GREEN = (0.008, 0.418, 0.556, 0.502)

# 5. vn_km03_signs_props_albedo.jpg (1024x1024)
UV_KM03_CHEVRON_YB      = (0.696, 0.006, 0.994, 0.166)  # Crisp yellow-black safety floor/portal chevron

# 6. vn_km04_bridge_river_albedo.jpg + normal + orm (1024/512/256)
UV_KM04_CONCRETE_WALL   = (0.015, 0.515, 0.485, 0.985)  # Cast-in-place weathered architectural concrete
UV_KM04_RADIAL_STONE    = (0.515, 0.515, 0.985, 0.985)  # Radial granite/stone plaza paving
UV_KM04_DARK_STEEL      = (0.515, 0.265, 0.985, 0.485)  # Dark riveted structural steel
UV_KM04_OCHRE_STONE     = (0.015, 0.015, 0.485, 0.230)  # Warm champagne-ochre sculptural stone/stucco

# 7. vn_materials_roof_albedo.jpg + normal + orm (1024/512/256)
UV_ROOF_PLASTER         = (0.015, 0.515, 0.485, 0.985)  # Matte plaster
UV_ROOF_GREEN_CORR      = (0.014, 0.014, 0.236, 0.486)  # Deep weathered green corrugated workshop roof
UV_ROOF_ZINC_CORR       = (0.264, 0.014, 0.486, 0.486)  # Weathered zinc corrugated steel sheet
UV_ROOF_CONCRETE        = (0.515, 0.265, 0.985, 0.485)  # Weathered precast concrete roof/floor deck
UV_ROOF_DARK_STEEL      = (0.520, 0.020, 0.980, 0.230)  # Dark painted workshop steel & tool cabinets

# 8. vn_km03_port_logistics_albedo.jpg + normal + orm (1024/512/256)
UV_PORT_BLUE_CORR       = (0.025, 0.892, 0.475, 0.984)  # Dusty workshop blue-grey corrugated tin
UV_PORT_RUST_STEEL      = (0.515, 0.585, 0.655, 0.715)  # Industrial dark steel I-beam / workbench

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
    "vn_km03_port_logistics_albedo.jpg":        "../textures/vn_km03_port_logistics_albedo.jpg",
    "vn_km03_port_logistics_normal.png":        "../textures/vn_km03_port_logistics_normal.png",
    "vn_km03_port_logistics_orm.png":           "../textures/vn_km03_port_logistics_orm.png",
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


def add_angled_prism_z_g(bm, quad_xy_0, quad_xy_1, z0, z1, uv_front, uv_side, mat_idx=0):
    """Extrude a 4-vertex XY cross-section cleanly along Z in [z0..z1] (z1 > z0) with outward normals."""
    (xbl, ybl), (xbr, ybr) = quad_xy_0
    (xtl, ytl), (xtr, ytr) = quad_xy_1
    add_quad_g(bm, (xbl, ybl, z1), (xbr, ybr, z1), (xtr, ytr, z1), (xtl, ytl, z1), uv_front, mat_idx)
    add_quad_g(bm, (xbr, ybr, z0), (xbl, ybl, z0), (xtl, ytl, z0), (xtr, ytr, z0), uv_front, mat_idx)
    add_quad_g(bm, (xtl, ytl, z1), (xtr, ytr, z1), (xtr, ytr, z0), (xtl, ytl, z0), uv_side, mat_idx)
    add_quad_g(bm, (xbl, ybl, z0), (xbr, ybr, z0), (xbr, ybr, z1), (xbl, ybl, z1), uv_side, mat_idx)
    add_quad_g(bm, (xbr, ybr, z1), (xbr, ybr, z0), (xtr, ytr, z0), (xtr, ytr, z1), uv_side, mat_idx)
    add_quad_g(bm, (xbl, ybl, z0), (xbl, ybl, z1), (xtl, ytl, z1), (xtl, ytl, z0), uv_side, mat_idx)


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
# 1. hero_amata_kcn_gatehouse.glb (<= 2,600 tris, clear_W>=16.4m, clear_H>=5.50m)
#    Street-View Ref: fb_am_1_v1.png & s06_v1.png (Cong KCN Amata Wing Canopy Gatehouse)
#    STRICTLY ZERO FLAGS, ZERO FLAGPOLES, ZERO STARS, ZERO REAL TRADEMARK TEXT!
# ===========================================================================
def build_01_hero_amata_kcn_gatehouse() -> dict:
    tku.clear_blender_scene()

    m_cream = tku.make_external_pbr_mat(
        "mat_amata_gate_cream",
        albedo_path="vn_bonnuoc_architectural_trim_albedo.jpg",
        roughness=0.84,
        metallic=0.0,
        double_sided=False,
    )
    m_bronze = tku.make_external_pbr_mat(
        "mat_amata_gate_bronze_steel",
        albedo_path="vn_km04_bridge_river_albedo.jpg",
        normal_path="vn_km04_bridge_river_normal.png",
        orm_path="vn_km04_bridge_river_orm.png",
        roughness=0.58,
        metallic=0.22,
        double_sided=False,
        normal_strength=0.85,
    )
    m_alu = tku.make_external_pbr_mat(
        "mat_amata_gate_alu_trim",
        albedo_path="vn_bonnuoc_architectural_trim_albedo.jpg",
        roughness=0.48,
        metallic=0.35,
        double_sided=False,
    )
    m_glass = tku.make_reflective_glass_mat(
        "mat_amata_gate_reflective_glass",
        tint=(0.07, 0.22, 0.20, 1.0),
        roughness=0.09,
        metallic=0.20,
    )
    mats = [m_cream, m_bronze, m_alu, m_glass]
    bm = bmesh.new()

    # STRICT DRIVE-THROUGH CLEARANCE ENVELOPE:
    #   Total Span: W = 25.00m (X in [-12.50..+12.50m]), D = 8.40m (Z in [-4.20..+4.20m]), H = 10.65m
    #   ALL pillars, islands & glazed security booth strictly outside |X| >= 8.38m -> clear_W = 16.76m >= 16.40m!
    #   ALL overhead canopy soffit, ribs & arch segments strictly Y >= 5.65m (>= 5.50m required!) across |X| <= 8.30m!

    # --- A. Twin Outer Boulevard Side Islands & Sweeping Anchored Support Piers (|X| in [8.40..12.30m]) ---
    for side in (-1.0, 1.0):
        ix_c = side * 10.35
        add_box_g(bm, (ix_c, 0.19, 0.0), (3.90, 0.38, 8.20), UV_TRIM_PLINTH, 0, uv_top=UV_TRIM_PLINTH, skip_bottom=True)
        for z_nose in (-4.14, 4.14):
            add_box_g(bm, (ix_c, 0.16, z_nose), (3.60, 0.32, 0.14), UV_TRIM_CURB_RW, 0, uv_top=UV_TRIM_PLINTH, skip_bottom=True)
        # Sweeping slanted twin-V dark-bronze wing-support piers (strictly |X| >= 8.55m!)
        for pz in (-2.55, 2.55):
            add_strut_g(bm, (side * 9.35, 0.38, pz), (side * 8.75, 5.75, pz), 0.28, 4, UV_KM04_DARK_STEEL, 1, cap_ends=True)
            add_strut_g(bm, (side * 9.65, 0.38, pz), (side * 11.45, 6.25, pz), 0.26, 4, UV_KM04_DARK_STEEL, 1, cap_ends=True)
            add_box_g(bm, (side * 9.50, 0.68, pz), (1.25, 0.62, 0.92), UV_TRIM_WHITE_CONC, 0, skip_bottom=True)
        # Tall outer beveled champagne-cream sculptural anchor pylon (|X| in [11.10..12.15m])
        add_box_g(bm, (side * 11.62, 3.65, 0.0), (1.05, 6.54, 2.40), UV_TRIM_CREAM_STUCCO, 0, skip_bottom=True)
        add_box_g(bm, (side * 11.62, 3.65, 0.0), (1.14, 0.24, 2.52), UV_TRIM_FLUTED_SILVER, 2)
        add_box_g(bm, (side * 11.62, 5.45, 0.0), (1.14, 0.24, 2.52), UV_TRIM_FLUTED_SILVER, 2)

    # --- B. Modern Glazed Security Booth on Right Side Island (X in [+8.65..+11.15m], Z in [-2.00..+2.00m]) ---
    bx0, bx1 = 8.65, 11.15
    bz0, bz1 = -2.00, 2.00
    bcx, bcz = 0.5 * (bx0 + bx1), 0.5 * (bz0 + bz1)
    bw, bd = bx1 - bx0, bz1 - bz0
    add_box_g(bm, (bcx, 0.79, bcz), (bw, 0.82, bd), UV_KM04_CONCRETE_WALL, 1, skip_bottom=True)
    # Recessed inner security booth core pulled inward 0.20m (ZERO Z-fighting behind 15cm recessed glass!)
    add_box_g(bm, (bcx + 0.05, 2.38, bcz), (bw - 0.38, 2.36, bd - 0.40), UV_TRIM_NAVY_SINGLE_ROW, 0, skip_bottom=True, skip_top=True)
    for cx_c in (bx0 + 0.16, bx1 - 0.16):
        for cz_c in (bz0 + 0.16, bz1 - 0.16):
            add_box_g(bm, (cx_c, 2.11, cz_c), (0.32, 1.82, 0.32), UV_TRIM_NAVY_ALU, 0, skip_top=True, skip_bottom=True)
    add_box_g(bm, (bcx, 3.27, bcz), (bw, 0.50, bd), UV_TRIM_NAVY_ALU, 0, skip_bottom=True)
    # Cantilevered sloped dark-bronze overhanging booth roof visor (strictly X >= 8.42m!)
    add_box_g(bm, (bcx - 0.04, 3.73, bcz), (bw + 0.36, 0.42, bd + 0.76), UV_KM04_DARK_STEEL, 1, uv_top=UV_KM04_CONCRETE_WALL)
    add_box_g(bm, (bcx - 0.04, 3.84, bcz), (bw + 0.42, 0.12, bd + 0.82), UV_TRIM_FLUTED_SILVER, 2)

    # 3 True 15cm 3D Recessed Panoramic Teal-Green Reflective Glass Windows (-X boulevard side, +Z front, -Z rear!)
    tku.build_recessed_window_cutout(
        bm, center_g=(bx0, 2.11, bcz), width_m=bd - 0.64, height_m=1.82, depth_m=0.15, facing="-X",
        mat_wall_idx=0, mat_frame_idx=2, mat_glass_idx=3,
        uv_jamb=UV_TRIM_NAVY_SINGLE_ROW, uv_frame=UV_TRIM_FLUTED_SILVER, uv_sill=UV_TRIM_PLINTH,
        mullions=2, frame_proud_m=0.045, sill_overhang_m=0.07, add_lintel_hood=False, add_outer_frame_bars=False,
    )
    tku.build_recessed_window_cutout(
        bm, center_g=(bcx, 2.11, bz1), width_m=bw - 0.64, height_m=1.82, depth_m=0.15, facing="+Z",
        mat_wall_idx=0, mat_frame_idx=2, mat_glass_idx=3,
        uv_jamb=UV_TRIM_NAVY_SINGLE_ROW, uv_frame=UV_TRIM_FLUTED_SILVER, uv_sill=UV_TRIM_PLINTH,
        mullions=1, frame_proud_m=0.045, sill_overhang_m=0.07, add_lintel_hood=False, add_outer_frame_bars=False,
    )
    tku.build_recessed_window_cutout(
        bm, center_g=(bcx, 2.11, bz0), width_m=bw - 0.64, height_m=1.82, depth_m=0.15, facing="-Z",
        mat_wall_idx=0, mat_frame_idx=2, mat_glass_idx=3,
        uv_jamb=UV_TRIM_NAVY_SINGLE_ROW, uv_frame=UV_TRIM_FLUTED_SILVER, uv_sill=UV_TRIM_PLINTH,
        mullions=1, frame_proud_m=0.045, sill_overhang_m=0.07, add_lintel_hood=False, add_outer_frame_bars=False,
    )

    # Matching compact landscaped concrete architectural control planter on Left Side Island (X in [-11.05..-8.65m])
    add_box_g(bm, (-9.85, 0.78, 0.0), (2.40, 0.80, 3.60), UV_KM04_CONCRETE_WALL, 1, skip_bottom=True)
    add_box_g(bm, (-9.85, 1.24, 0.0), (2.52, 0.14, 3.72), UV_TRIM_WHITE_CONC, 0)
    add_box_g(bm, (-10.25, 1.92, 0.0), (1.10, 1.24, 1.80), UV_TRIM_CREAM_STUCCO, 0, skip_bottom=True)
    add_box_g(bm, (-10.25, 2.60, 0.0), (1.24, 0.16, 1.94), UV_TRIM_FLUTED_SILVER, 2)

    # --- C. Iconic Sweeping Modern Curved Double-Winged Arch Canopy (X in [-12.50..+12.50m], Z in [-3.35..+3.35m]) ---
    n_seg = 14
    wing_xs = [-12.50 + i * (25.00 / float(n_seg)) for i in range(n_seg + 1)]

    def wing_y_bot(xv: float) -> float:
        ax = abs(xv)
        if ax <= 8.80:
            t = ax / 8.80
            return 7.12 - 1.44 * (t ** 1.75)   # 7.12m at center -> 5.68m at haunch |X|=8.8m (strictly >= 5.68m > 5.50m!)
        t2 = (ax - 8.80) / (12.50 - 8.80)
        return 5.68 + 0.92 * (t2 ** 1.25)

    def wing_thick(xv: float) -> float:
        t = abs(xv) / 12.50
        return 0.78 - 0.36 * (t ** 1.4)

    hz_wing = 3.35
    for i in range(n_seg):
        x0, x1 = wing_xs[i], wing_xs[i + 1]
        yb0, yb1 = wing_y_bot(x0), wing_y_bot(x1)
        yt0, yt1 = yb0 + wing_thick(x0), yb1 + wing_thick(x1)
        add_quad_g(bm, (x0, yt0, hz_wing), (x1, yt1, hz_wing), (x1, yt1, -hz_wing), (x0, yt0, -hz_wing), UV_TRIM_CREAM_STUCCO, 0)
        add_quad_g(bm, (x0, yb0, -hz_wing), (x1, yb1, -hz_wing), (x1, yb1, hz_wing), (x0, yb0, hz_wing), UV_KM04_DARK_STEEL, 1)
        add_quad_g(bm, (x0, yb0, hz_wing), (x1, yb1, hz_wing), (x1, yt1, hz_wing), (x0, yt0, hz_wing), UV_TRIM_WHITE_CONC, 0)
        add_quad_g(bm, (x1, yb1, -hz_wing), (x0, yb0, -hz_wing), (x0, yt0, -hz_wing), (x1, yt1, -hz_wing), UV_TRIM_WHITE_CONC, 0)
        add_quad_g(bm, (x0, yb0, hz_wing + 0.04), (x1, yb1, hz_wing + 0.04),
                   (x1, yb1 + 0.14, hz_wing + 0.04), (x0, yb0 + 0.14, hz_wing + 0.04), UV_TRIM_FLUTED_SILVER, 2)
        add_quad_g(bm, (x1, yb1, -hz_wing - 0.04), (x0, yb0, -hz_wing - 0.04),
                   (x0, yb0 + 0.14, -hz_wing - 0.04), (x1, yb1 + 0.14, -hz_wing - 0.04), UV_TRIM_FLUTED_SILVER, 2)

    for ex, is_r in ((wing_xs[0], False), (wing_xs[-1], True)):
        yb = wing_y_bot(ex)
        yt = yb + wing_thick(ex)
        if is_r:
            add_quad_g(bm, (ex, yb, hz_wing), (ex, yb, -hz_wing), (ex, yt, -hz_wing), (ex, yt, hz_wing), UV_TRIM_FLUTED_SILVER, 2)
        else:
            add_quad_g(bm, (ex, yb, -hz_wing), (ex, yb, hz_wing), (ex, yt, hz_wing), (ex, yt, -hz_wing), UV_TRIM_FLUTED_SILVER, 2)

    # --- D. Signature Sculpted Radial-Fin Modernist Crown Arch (fb_am_1_v1.png silhouette, 0 logos/stars/flags!) ---
    n_cr = 10
    cr_xs = [-7.20 + i * (14.40 / float(n_cr)) for i in range(n_cr + 1)]

    def crest_y_bot(xv: float) -> float:
        t = abs(xv) / 7.20
        return 8.55 - 1.50 * (t ** 1.75)

    def crest_y_top(xv: float) -> float:
        t = abs(xv) / 7.20
        return 9.95 - 1.55 * (t ** 1.75)

    hz_cr = 0.44
    for i in range(n_cr):
        x0, x1 = cr_xs[i], cr_xs[i + 1]
        yb0, yb1 = crest_y_bot(x0), crest_y_bot(x1)
        yt0, yt1 = crest_y_top(x0), crest_y_top(x1)
        add_quad_g(bm, (x0, yb0, hz_cr), (x1, yb1, hz_cr), (x1, yt1, hz_cr), (x0, yt0, hz_cr), UV_KM04_OCHRE_STONE, 1)
        add_quad_g(bm, (x1, yb1, -hz_cr), (x0, yb0, -hz_cr), (x0, yt0, -hz_cr), (x1, yt1, -hz_cr), UV_KM04_OCHRE_STONE, 1)
        add_quad_g(bm, (x0, yt0, hz_cr), (x1, yt1, hz_cr), (x1, yt1, -hz_cr), (x0, yt0, -hz_cr), UV_TRIM_CREAM_STUCCO, 0)
        add_quad_g(bm, (x0, yb0, -hz_cr), (x1, yb1, -hz_cr), (x1, yb1, hz_cr), (x0, yb0, hz_cr), UV_KM04_DARK_STEEL, 1)

    for ex, is_r in ((cr_xs[0], False), (cr_xs[-1], True)):
        yb, yt = crest_y_bot(ex), crest_y_top(ex)
        if is_r:
            add_quad_g(bm, (ex, yb, hz_cr), (ex, yb, -hz_cr), (ex, yt, -hz_cr), (ex, yt, hz_cr), UV_TRIM_CREAM_STUCCO, 0)
        else:
            add_quad_g(bm, (ex, yb, -hz_cr), (ex, yb, hz_cr), (ex, yt, hz_cr), (ex, yt, -hz_cr), UV_TRIM_CREAM_STUCCO, 0)

    # 9 Radiating Architectural Cog-Fin Sculptural Crown Teeth along upper crest (pure geometric modernism!)
    for fi in range(9):
        frac = (fi / 8.0) * 2.0 - 1.0
        fx = frac * 6.00
        dx_s = 0.25
        dy_s = crest_y_top(fx + dx_s) - crest_y_top(fx - dx_s)
        tang_2d = Vector((2.0 * dx_s, dy_s)).normalized()
        nrm_2d = Vector((-tang_2d.y, tang_2d.x)).normalized()
        base_pt = Vector((fx, crest_y_top(fx) - 0.08))
        fin_h = 0.68 if abs(frac) < 0.7 else 0.56
        hw_b, hw_t = 0.34, 0.26
        p_bl = base_pt - tang_2d * hw_b
        p_br = base_pt + tang_2d * hw_b
        p_tl = base_pt + nrm_2d * fin_h - tang_2d * hw_t
        p_tr = base_pt + nrm_2d * fin_h + tang_2d * hw_t
        add_angled_prism_z_g(
            bm,
            ((p_bl.x, p_bl.y), (p_br.x, p_br.y)),
            ((p_tl.x, p_tl.y), (p_tr.x, p_tr.y)),
            -0.36, 0.36, UV_KM04_OCHRE_STONE, UV_KM04_CONCRETE_WALL, mat_idx=1,
        )

    for sx in (-5.60, -2.80, 2.80, 5.60):
        add_strut_g(bm, (sx, wing_y_bot(sx) + wing_thick(sx) - 0.05, 0.0),
                    (sx, crest_y_bot(sx) + 0.08, 0.0), 0.14, 4, UV_KM04_DARK_STEEL, 1)

    obj = bm_to_object("Hero_Amata_KCN_Gatehouse", bm, mats, smooth=False)
    tku.apply_bevel_weighted_normals(
        obj,
        width_m=0.028,
        angle_limit_deg=35.0,
        only_materials={"mat_amata_gate_cream", "mat_amata_gate_bronze_steel"},
        min_edge_len_m=0.48,
        max_edge_count=60,
    )
    tku.bake_vertex_ao_and_dirt(
        obj,
        dirt_height_m=0.90,
        dirt_min=0.58,
        ao_samples=16,
        ao_dist_m=2.20,
        ao_strength=0.42,
        preserve_white_materials={"mat_amata_gate_reflective_glass"},
    )

    out_path = os.path.join(HEROES_DIR, "hero_amata_kcn_gatehouse.glb")
    res = tku.export_toe3_glb([obj], out_path, tex_uri_map=TEX_URI_MAP)
    patch_glb_base_color_factors(
        out_path,
        {
            "mat_amata_gate_cream":        [0.78, 0.76, 0.71, 1.0],
            "mat_amata_gate_bronze_steel": [0.76, 0.72, 0.64, 1.0],
            "mat_amata_gate_alu_trim":     [0.74, 0.76, 0.78, 1.0],
        },
    )
    res["bytes"] = os.path.getsize(out_path)
    return res


# ===========================================================================
# 2. hero_amata_admin_tower.glb (<= 2,800 tris, 28m W x 16m D x 21.4m H)
#    Street-View Ref: s06_v1.png (Toa Nha Dieu Hanh KCN Amata 5-Story Office Landmark)
# ===========================================================================
def build_02_hero_amata_admin_tower() -> dict:
    tku.clear_blender_scene()

    m_cream = tku.make_external_pbr_mat(
        "mat_amata_tower_cream",
        albedo_path="vn_bonnuoc_architectural_trim_albedo.jpg",
        roughness=0.86,
        metallic=0.0,
        double_sided=False,
    )
    m_alu = tku.make_external_pbr_mat(
        "mat_amata_tower_alu",
        albedo_path="vn_bonnuoc_architectural_trim_albedo.jpg",
        roughness=0.48,
        metallic=0.35,
        double_sided=False,
    )
    m_roof = tku.make_external_pbr_mat(
        "mat_amata_tower_roof_slate",
        albedo_path="vn_materials_roof_albedo.jpg",
        normal_path="vn_materials_roof_normal.png",
        orm_path="vn_materials_roof_orm.png",
        roughness=0.82,
        metallic=0.0,
        double_sided=False,
    )
    m_glass = tku.make_reflective_glass_mat(
        "mat_amata_tower_reflective_glass",
        tint=(0.08, 0.22, 0.26, 1.0),
        roughness=0.09,
        metallic=0.20,
    )
    mats = [m_cream, m_alu, m_roof, m_glass]
    bm = bmesh.new()

    # Exact Envelope: W = 28.00m (X:-14.00..+14.00), D = 16.00m (Z:-8.00..+8.00), H = 21.40m
    z_back, z_wing, z_atrium = -7.60, 4.20, 5.40

    # --- A. Stepped Weathered Granite/Concrete Plaza Podium (28.0 x 0.45 x 16.0m, flush Y=0.000m!) ---
    add_box_g(bm, (0.0, 0.225, 0.0), (28.00, 0.45, 16.00), UV_TRIM_PLINTH, 0, uv_top=UV_TRIM_PLINTH, skip_bottom=True)

    # --- B. Recessed Inner Structural Core Behind ALL 16cm Recessed Windows (ZERO Z-fighting!) ---
    add_box_g(bm, (0.0, 9.50, -1.70), (26.76, 18.10, 11.36), UV_TRIM_CREAM_STUCCO, 0, skip_bottom=True)
    add_box_g(bm, (0.0, 9.50, 4.66), (10.76, 18.10, 1.04), UV_TRIM_NAVY_SINGLE_ROW, 0, skip_bottom=True, skip_top=True)

    # --- C. 5 Stories Front Facade (+Z) — Stepped Matte-Cream Wings + Central Recessed Curtain-Glass Atrium ---
    floors = [
        (0.45,  0.57,  3.75,  4.35, True),   # 1F Double-height grand lobby
        (4.35,  5.15,  7.30,  7.90, False),  # 2F Office
        (7.90,  8.70, 10.85, 11.45, False),  # 3F Office
        (11.45, 12.25, 14.40, 15.00, False), # 4F Office
        (15.00, 15.80, 17.95, 18.55, False), # 5F Executive suite
    ]

    wing_bays_x = (-11.00, -7.60, 7.60, 11.00)
    wing_piers_l = ((-13.60, -12.20), (-9.80, -8.80), (-6.40, -5.60))
    wing_piers_r = ((5.60, 6.40), (8.80, 9.80), (12.20, 13.60))

    # Full-height projecting chamfered concrete vertical sun-shading fins (strictly proud Z=+4.21..+4.59m!)
    for fin_x in (-13.20, -9.30, -5.90, 5.90, 9.30, 13.20):
        add_box_g(bm, (fin_x, 9.50, z_wing + 0.20), (0.44, 18.10, 0.38), UV_TRIM_WHITE_CONC, 0, skip_back=True, skip_bottom=True)

    for fy0, wy0, wy1, fy1, _ in floors:
        wyc, wh = 0.5 * (wy0 + wy1), wy1 - wy0
        for wx0, wx1 in ((-13.60, -5.60), (5.60, 13.60)):
            wcx, ww = 0.5 * (wx0 + wx1), wx1 - wx0
            if wy0 > fy0 + 0.02:
                add_box_g(bm, (wcx, 0.5 * (fy0 + wy0), z_wing - 0.08), (ww, wy0 - fy0, 0.16), UV_TRIM_CREAM_STUCCO, 0, skip_back=True)
            add_box_g(bm, (wcx, 0.5 * (wy1 + fy1), z_wing - 0.08), (ww, fy1 - wy1, 0.16), UV_TRIM_WHITE_CONC, 0, skip_back=True)
        for px0, px1 in wing_piers_l + wing_piers_r:
            add_box_g(bm, (0.5 * (px0 + px1), wyc, z_wing - 0.08), (px1 - px0, wh, 0.16), UV_TRIM_CREAM_STUCCO, 0, skip_back=True, skip_top=True, skip_bottom=True)
        for bx in wing_bays_x:
            tku.build_recessed_window_cutout(
                bm, center_g=(bx, wyc, z_wing), width_m=2.40, height_m=wh, depth_m=0.16, facing="+Z",
                mat_wall_idx=0, mat_frame_idx=1, mat_glass_idx=3,
                uv_jamb=UV_TRIM_CREAM_STUCCO, uv_frame=UV_TRIM_FLUTED_SILVER, uv_sill=UV_TRIM_WHITE_CONC,
                mullions=1, frame_proud_m=0.048, sill_overhang_m=0.06, add_lintel_hood=False, add_outer_frame_bars=False,
            )

    # Central Stepped Projecting Curtain-Glass Atrium Bay (X in [-5.60..+5.60m], Z_face = +5.40m!)
    for sgn in (-1.0, 1.0):
        add_box_g(bm, (sgn * 5.45, 9.50, 4.80), (0.30, 18.10, 1.20), UV_TRIM_WHITE_CONC, 0, skip_bottom=True)
    for afx in (-5.20, -1.80, 1.80, 5.20):
        add_box_g(bm, (afx, 9.50, z_atrium + 0.16), (0.34, 18.10, 0.30), UV_TRIM_FLUTED_SILVER, 1, skip_back=True, skip_bottom=True)

    atr_bays_x = (-3.50, 0.00, 3.50)
    atr_piers = ((-5.60, -4.90), (-2.10, -1.50), (1.50, 2.10), (4.90, 5.60))
    for fy0, wy0, wy1, fy1, _ in floors:
        wyc, wh = 0.5 * (wy0 + wy1), wy1 - wy0
        if wy0 > fy0 + 0.02:
            add_box_g(bm, (0.0, 0.5 * (fy0 + wy0), z_atrium - 0.09), (11.20, wy0 - fy0, 0.18), UV_TRIM_NAVY_SINGLE_ROW, 0, skip_back=True)
        add_box_g(bm, (0.0, 0.5 * (wy1 + fy1), z_atrium - 0.09), (11.20, fy1 - wy1, 0.18), UV_TRIM_WHITE_CONC, 0, skip_back=True)
        for px0, px1 in atr_piers:
            add_box_g(bm, (0.5 * (px0 + px1), wyc, z_atrium - 0.09), (px1 - px0, wh, 0.18), UV_TRIM_WHITE_CONC, 0, skip_back=True, skip_top=True, skip_bottom=True)
        for ax in atr_bays_x:
            aw = 3.00 if abs(ax) < 0.5 else 2.80
            tku.build_recessed_window_cutout(
                bm, center_g=(ax, wyc, z_atrium), width_m=aw, height_m=wh, depth_m=0.18, facing="+Z",
                mat_wall_idx=0, mat_frame_idx=1, mat_glass_idx=3,
                uv_jamb=UV_TRIM_WHITE_CONC, uv_frame=UV_TRIM_FLUTED_SILVER, uv_sill=UV_TRIM_FLUTED_SILVER,
                mullions=1, frame_proud_m=0.052, sill_overhang_m=0.06, add_lintel_hood=False, add_outer_frame_bars=False,
            )

    # --- D. Side Flanks (-X, +X) & Rear Facade (-Z) — Finished ALL 4 Sides! ---
    side_zs = (-4.50, 0.80)
    for sx, f_dir in ((-13.60, "-X"), (13.60, "+X")):
        ix = sx + (0.08 if sx < 0 else -0.08)
        sk = {"skip_right": True} if sx < 0 else {"skip_left": True}
        add_box_g(bm, (ix, 2.40, -1.70), (0.16, 3.90, 11.80), UV_TRIM_CREAM_STUCCO, 0, skip_bottom=True, **sk)
        for fz in (-7.20, -1.85, 3.80):
            add_box_g(bm, (sx + (-0.18 if sx < 0 else 0.18), 9.50, fz), (0.34, 18.10, 0.44), UV_TRIM_WHITE_CONC, 0, skip_bottom=True)
        for fy0, wy0, wy1, fy1, _ in floors[1:]:
            wyc, wh = 0.5 * (wy0 + wy1), wy1 - wy0
            add_box_g(bm, (ix, 0.5 * (fy0 + wy0), -1.70), (0.16, wy0 - fy0, 11.80), UV_TRIM_CREAM_STUCCO, 0, **sk)
            add_box_g(bm, (ix, 0.5 * (wy1 + fy1), -1.70), (0.16, fy1 - wy1, 11.80), UV_TRIM_WHITE_CONC, 0, **sk)
            for pz0, pz1 in ((-7.60, -6.00), (-3.00, -0.70), (2.30, 4.20)):
                add_box_g(bm, (ix, wyc, 0.5 * (pz0 + pz1)), (0.16, wh, pz1 - pz0), UV_TRIM_CREAM_STUCCO, 0, skip_top=True, skip_bottom=True, **sk)
            for bz in side_zs:
                tku.build_recessed_window_cutout(
                    bm, center_g=(sx, wyc, bz), width_m=3.00, height_m=wh, depth_m=0.16, facing=f_dir,
                    mat_wall_idx=0, mat_frame_idx=1, mat_glass_idx=3,
                    uv_jamb=UV_TRIM_CREAM_STUCCO, uv_frame=UV_TRIM_FLUTED_SILVER, uv_sill=UV_TRIM_WHITE_CONC,
                    mullions=1, frame_proud_m=0.045, sill_overhang_m=0.06, add_lintel_hood=False, add_outer_frame_bars=False,
                )

    for fy0, _, _, _, _ in floors[1:]:
        add_box_g(bm, (0.0, fy0 + 0.14, z_back - 0.12), (27.40, 0.28, 0.22), UV_TRIM_WHITE_CONC, 0, skip_front=True)
    for rx in (-10.0, -3.5, 3.5, 10.0):
        add_box_g(bm, (rx, 9.50, z_back - 0.12), (0.48, 18.10, 0.22), UV_TRIM_WHITE_CONC, 0, skip_front=True, skip_bottom=True)

    # --- E. Cantilevered Arrival Porte-Cochere Canopy (+Z Front Facade, Z in [+4.20..+7.95m], Y=4.35..5.10m) ---
    add_box_g(bm, (0.0, 4.68, 6.08), (17.60, 0.66, 3.74), UV_TRIM_WHITE_CONC, 0, skip_top=True, uv_bottom=UV_TRIM_FLUTED_SILVER)
    add_quad_g(bm, (-8.80, 5.01, 7.95), (8.80, 5.01, 7.95), (8.80, 5.01, 4.21), (-8.80, 5.01, 4.21), UV_ROOF_CONCRETE, 2)
    add_box_g(bm, (0.0, 4.94, 6.10), (17.80, 0.20, 3.84), UV_TRIM_FLUTED_SILVER, 1, skip_top=True)
    add_box_g(bm, (0.0, 4.66, 7.98), (17.60, 0.14, 0.06), UV_TRIM_BLUE_STRIPE, 0, skip_back=True)
    for cx in (-7.60, 7.60):
        add_box_g(bm, (cx, 0.85, 7.35), (0.78, 0.80, 0.78), UV_TRIM_PLINTH, 0, skip_bottom=True)
        add_box_g(bm, (cx, 2.80, 7.35), (0.58, 3.10, 0.58), UV_TRIM_WHITE_CONC, 0, skip_bottom=True, skip_top=True)
        add_box_g(bm, (cx, 4.26, 7.35), (0.74, 0.22, 0.74), UV_TRIM_FLUTED_SILVER, 1)

    # --- F. Rooftop Parapet, Signature Curved Dark-Slate Crown Barrel & Mechanical Penthouse (Y=18.55..21.40m) ---
    add_box_g(bm, (0.0, 18.74, -1.70), (27.90, 0.38, 12.40), UV_TRIM_WHITE_CONC, 0, skip_top=True)
    add_quad_g(bm, (-13.95, 18.93, 4.50), (13.95, 18.93, 4.50), (13.95, 18.93, -7.90), (-13.95, 18.93, -7.90), UV_ROOF_CONCRETE, 2)
    add_box_g(bm, (0.0, 18.74, 5.00), (11.70, 0.38, 1.30), UV_TRIM_WHITE_CONC, 0, skip_top=True)
    add_quad_g(bm, (-5.85, 18.93, 5.65), (5.85, 18.93, 5.65), (5.85, 18.93, 4.35), (-5.85, 18.93, 4.35), UV_ROOF_CONCRETE, 2)

    add_box_g(bm, (-9.60, 19.22, 4.26), (8.40, 0.58, 0.36), UV_TRIM_CREAM_STUCCO, 0, uv_top=UV_TRIM_PLINTH, skip_bottom=True)
    add_box_g(bm, (9.60, 19.22, 4.26), (8.40, 0.58, 0.36), UV_TRIM_CREAM_STUCCO, 0, uv_top=UV_TRIM_PLINTH, skip_bottom=True)
    add_box_g(bm, (0.0, 19.22, -7.66), (27.60, 0.58, 0.36), UV_TRIM_CREAM_STUCCO, 0, uv_top=UV_TRIM_PLINTH, skip_bottom=True)
    add_box_g(bm, (-13.66, 19.22, -1.70), (0.36, 0.58, 11.56), UV_TRIM_CREAM_STUCCO, 0, uv_top=UV_TRIM_PLINTH, skip_bottom=True)
    add_box_g(bm, (13.66, 19.22, -1.70), (0.36, 0.58, 11.56), UV_TRIM_CREAM_STUCCO, 0, uv_top=UV_TRIM_PLINTH, skip_bottom=True)

    # Signature Curved Dark-Slate Architectural Crown Vault crowning central atrium (s06_v1.png! Y=18.93..21.40m)
    n_v = 8
    v_xs = [-5.70 + i * (11.40 / float(n_v)) for i in range(n_v + 1)]
    vz0, vz1 = -2.80, 5.45

    def vault_y(xv: float) -> float:
        t = abs(xv) / 5.70
        return 21.40 - 1.95 * (t ** 2.0)

    for i in range(n_v):
        x0, x1 = v_xs[i], v_xs[i + 1]
        y0, y1 = vault_y(x0), vault_y(x1)
        add_quad_g(bm, (x0, y0, vz1), (x1, y1, vz1), (x1, y1, vz0), (x0, y0, vz0), UV_ROOF_DARK_STEEL, 2)
        add_quad_g(bm, (x0, 18.93, vz1), (x1, 18.93, vz1), (x1, y1, vz1), (x0, y0, vz1), UV_TRIM_NAVY_ALU, 0)
        add_quad_g(bm, (x1, 18.93, vz0), (x0, 18.93, vz0), (x0, y0, vz0), (x1, y1, vz0), UV_TRIM_NAVY_ALU, 0)
    add_quad_g(bm, (5.70, 18.93, vz1), (5.70, 18.93, vz0), (5.70, vault_y(5.70), vz0), (5.70, vault_y(5.70), vz1), UV_TRIM_CREAM_STUCCO, 0)
    add_quad_g(bm, (-5.70, 18.93, vz0), (-5.70, 18.93, vz1), (-5.70, vault_y(-5.70), vz1), (-5.70, vault_y(-5.70), vz0), UV_TRIM_CREAM_STUCCO, 0)

    for hx in (-9.60, 9.60):
        add_box_g(bm, (hx, 19.45, -3.80), (2.80, 1.04, 2.10), UV_ROOF_DARK_STEEL, 2, skip_bottom=True)

    obj = bm_to_object("Hero_Amata_AdminTower", bm, mats, smooth=False)
    tku.apply_bevel_weighted_normals(
        obj,
        width_m=0.028,
        angle_limit_deg=35.0,
        only_materials={"mat_amata_tower_cream"},
        min_edge_len_m=1.10,
        max_edge_count=28,
    )
    tku.bake_vertex_ao_and_dirt(
        obj,
        dirt_height_m=0.90,
        dirt_min=0.58,
        ao_samples=16,
        ao_dist_m=2.50,
        ao_strength=0.42,
        preserve_white_materials={"mat_amata_tower_reflective_glass"},
    )

    out_path = os.path.join(HEROES_DIR, "hero_amata_admin_tower.glb")
    res = tku.export_toe3_glb([obj], out_path, tex_uri_map=TEX_URI_MAP)
    patch_glb_base_color_factors(
        out_path,
        {
            "mat_amata_tower_cream":      [0.78, 0.77, 0.72, 1.0],
            "mat_amata_tower_alu":        [0.74, 0.76, 0.78, 1.0],
            "mat_amata_tower_roof_slate": [0.74, 0.74, 0.74, 1.0],
        },
    )
    res["bytes"] = os.path.getsize(out_path)
    return res


# ===========================================================================
# 3. hero_amata_qcvn_gantry.glb (<= 1,600 tris, span=25.6m, |X|>=12.2m, clear_H>=6.40m)
#    Street-View Ref: s04_v0.png (6-Lane QL.1A Galvanized Steel-Truss Overhead Gantry)
# ===========================================================================
def build_03_hero_amata_qcvn_gantry() -> dict:
    tku.clear_blender_scene()

    m_lane = tku.make_external_pbr_mat(
        "mat_amata_gantry_lane_blue",
        albedo_path="vn_km02_signs_props_albedo.jpg",
        roughness=0.50,
        metallic=0.06,
        double_sided=False,
    )
    m_dir = tku.make_external_pbr_mat(
        "mat_amata_gantry_qcvn_dir",
        albedo_path="vn_km05_signs_props_albedo.jpg",
        roughness=0.50,
        metallic=0.06,
        double_sided=False,
    )
    m_galv = tku.make_external_pbr_mat(
        "mat_amata_gantry_galv_truss",
        albedo_path="vn_bonnuoc_qcvn_signs_albedo.jpg",
        roughness=0.48,
        metallic=0.42,
        double_sided=False,
    )
    m_conc = tku.make_external_pbr_mat(
        "mat_amata_gantry_concrete",
        albedo_path="vn_bonnuoc_architectural_trim_albedo.jpg",
        roughness=0.86,
        metallic=0.0,
        double_sided=False,
    )
    mats = [m_lane, m_dir, m_galv, m_conc]
    bm = bmesh.new()

    # STRICT DRIVE-THROUGH CLEARANCE ENVELOPE:
    #   Total Width: 25.60m (X in [-12.80..+12.80m])
    #   Twin Pillars & Concrete Footings strictly outside |X| >= 12.20m -> clear_W = 24.40m across all 6 QL.1A lanes!
    #   Overhead Box-Truss & ALL Signboards strictly Y >= 6.52m (>= 6.40m required!) across ALL |X| <= 12.15m!

    for side in (-1.0, 1.0):
        lx_c = side * 12.50
        add_box_g(bm, (lx_c, 0.23, 0.0), (0.60, 0.46, 1.56), UV_TRIM_CURB_RW, 3, uv_top=UV_TRIM_PLINTH, skip_bottom=True)
        add_box_g(bm, (lx_c, 0.62, 0.0), (0.54, 0.32, 1.40), UV_TRIM_PLINTH, 3, skip_bottom=True)

        lx0, lx1 = side * 12.26, side * 12.74
        lz0, lz1 = -0.48, 0.48
        for x_ch in (lx0, lx1):
            for z_ch in (lz0, lz1):
                add_strut_g(bm, (x_ch, 0.76, z_ch), (x_ch, 8.18, z_ch), 0.058, 4, UV_SIGN_GALV_STEEL, 2, cap_ends=True)

        leg_ys = [0.80, 2.26, 3.72, 5.18, 6.64, 8.10]
        for yi, y in enumerate(leg_ys):
            add_strut_g(bm, (lx0, y, lz0), (lx1, y, lz0), 0.036, 3, UV_SIGN_GALV_STEEL, 2)
            add_strut_g(bm, (lx0, y, lz1), (lx1, y, lz1), 0.036, 3, UV_SIGN_GALV_STEEL, 2)
            add_strut_g(bm, (lx0, y, lz0), (lx0, y, lz1), 0.036, 3, UV_SIGN_GALV_STEEL, 2)
            add_strut_g(bm, (lx1, y, lz0), (lx1, y, lz1), 0.036, 3, UV_SIGN_GALV_STEEL, 2)
            if yi < len(leg_ys) - 1:
                yn = leg_ys[yi + 1]
                if yi % 2 == 0:
                    add_strut_g(bm, (lx0, y, lz1), (lx1, yn, lz1), 0.032, 3, UV_SIGN_GALV_STEEL, 2)
                    add_strut_g(bm, (lx1, y, lz0), (lx0, yn, lz0), 0.032, 3, UV_SIGN_GALV_STEEL, 2)
                    add_strut_g(bm, (lx0, y, lz0), (lx0, yn, lz1), 0.032, 3, UV_SIGN_GALV_STEEL, 2)
                    add_strut_g(bm, (lx1, y, lz1), (lx1, yn, lz0), 0.032, 3, UV_SIGN_GALV_STEEL, 2)
                else:
                    add_strut_g(bm, (lx1, y, lz1), (lx0, yn, lz1), 0.032, 3, UV_SIGN_GALV_STEEL, 2)
                    add_strut_g(bm, (lx0, y, lz0), (lx1, yn, lz0), 0.032, 3, UV_SIGN_GALV_STEEL, 2)
                    add_strut_g(bm, (lx0, y, lz1), (lx0, yn, lz0), 0.032, 3, UV_SIGN_GALV_STEEL, 2)
                    add_strut_g(bm, (lx1, y, lz0), (lx1, yn, lz1), 0.032, 3, UV_SIGN_GALV_STEEL, 2)
        add_box_g(bm, (lx_c, 8.22, 0.0), (0.64, 0.12, 1.14), UV_SIGN_GALV_STEEL, 2)

    # Full-Span 6-Lane 3D Galvanized Warren Box-Truss Girder (Y=6.62..8.10m >= 6.40m!)
    ty0, ty1 = 6.62, 8.10
    tz0, tz1 = -0.48, 0.48
    for yc in (ty0, ty1):
        for zc in (tz0, tz1):
            add_strut_g(bm, (-12.74, yc, zc), (12.74, yc, zc), 0.060, 4, UV_SIGN_GALV_STEEL, 2)

    n_bays = 10
    truss_xs = [-12.26 + i * (24.52 / float(n_bays)) for i in range(n_bays + 1)]
    for bi, tx in enumerate(truss_xs):
        if 0 < bi < len(truss_xs) - 1:
            add_strut_g(bm, (tx, ty0, tz1), (tx, ty1, tz1), 0.035, 3, UV_SIGN_GALV_STEEL, 2)
            add_strut_g(bm, (tx, ty0, tz0), (tx, ty1, tz0), 0.035, 3, UV_SIGN_GALV_STEEL, 2)
            add_strut_g(bm, (tx, ty0, tz0), (tx, ty0, tz1), 0.032, 3, UV_SIGN_GALV_STEEL, 2)
            add_strut_g(bm, (tx, ty1, tz0), (tx, ty1, tz1), 0.032, 3, UV_SIGN_GALV_STEEL, 2)
        if bi < len(truss_xs) - 1:
            txn = truss_xs[bi + 1]
            if bi % 2 == 0:
                add_strut_g(bm, (tx, ty0, tz1), (txn, ty1, tz1), 0.032, 3, UV_SIGN_GALV_STEEL, 2)
                add_strut_g(bm, (tx, ty1, tz0), (txn, ty0, tz0), 0.032, 3, UV_SIGN_GALV_STEEL, 2)
            else:
                add_strut_g(bm, (tx, ty1, tz1), (txn, ty0, tz1), 0.032, 3, UV_SIGN_GALV_STEEL, 2)
                add_strut_g(bm, (tx, ty0, tz0), (txn, ty1, tz0), 0.032, 3, UV_SIGN_GALV_STEEL, 2)

    # Crisp QCVN 41:2019 6-Lane Overhead Blue/Green Signboards (ALL strictly Y >= 6.54m > 6.40m!)
    def add_framed_sign(sx_c, y0, y1, sw, uv_front, mat_face):
        sz_b, sz_f = 0.54, 0.68
        yc, sh = 0.5 * (y0 + y1), y1 - y0
        add_box_g(bm, (sx_c, yc, 0.5 * (sz_b + sz_f)), (sw + 0.14, sh + 0.14, sz_f - sz_b),
                  UV_SIGN_GALV_STEEL, 2, skip_front=True, skip_back=True)
        add_quad_g(bm, (sx_c - sw * 0.5, y0, sz_f), (sx_c + sw * 0.5, y0, sz_f),
                   (sx_c + sw * 0.5, y1, sz_f), (sx_c - sw * 0.5, y1, sz_f), uv_front, mat_face)
        add_quad_g(bm, (sx_c + sw * 0.5 + 0.07, y0 - 0.07, sz_b),
                   (sx_c - sw * 0.5 - 0.07, y0 - 0.07, sz_b),
                   (sx_c - sw * 0.5 - 0.07, y1 + 0.07, sz_b),
                   (sx_c + sw * 0.5 + 0.07, y1 + 0.07, sz_b), UV_SIGN_GALV_STEEL, 2)
        for mx in (sx_c - sw * 0.34, sx_c + sw * 0.34):
            add_box_g(bm, (mx, yc, 0.48), (0.10, sh - 0.12, 0.12), UV_SIGN_GALV_STEEL, 2)

    add_framed_sign(-5.40, 6.58, 8.88, 6.40, UV_SIGN_KM02_LANE_BLUE, mat_face=0)
    add_framed_sign(4.70, 7.64, 9.16, 7.40, UV_SIGN_KM05_QL1A_BLUE, mat_face=1)
    add_framed_sign(4.70, 6.54, 7.54, 6.80, UV_SIGN_KM05_LANE_GREEN, mat_face=1)

    for fx, fy in ((-7.20, 8.95), (-3.60, 8.95), (2.50, 9.22), (6.90, 9.22)):
        add_strut_g(bm, (fx, fy, 0.48), (fx, fy + 0.18, 1.38), 0.034, 4, UV_SIGN_GALV_STEEL, 2)
        add_box_g(bm, (fx, fy + 0.14, 1.42), (0.42, 0.12, 0.24), UV_TRIM_NAVY_SINGLE_ROW, 3)
    add_strut_g(bm, (-0.80, 8.10, 0.0), (-0.80, 9.55, 0.0), 0.055, 6, UV_SIGN_GALV_STEEL, 2, cap_ends=True)
    add_box_g(bm, (-0.80, 9.48, 0.26), (0.30, 0.22, 0.52), UV_TRIM_WHITE_CONC, 3)

    obj = bm_to_object("Hero_Amata_QCVN_Gantry", bm, mats, smooth=False)
    tku.apply_bevel_weighted_normals(
        obj,
        width_m=0.024,
        angle_limit_deg=35.0,
        only_materials={"mat_amata_gantry_concrete"},
        min_edge_len_m=0.35,
        max_edge_count=20,
    )
    tku.bake_vertex_ao_and_dirt(
        obj,
        dirt_height_m=1.05,
        dirt_min=0.58,
        ao_samples=16,
        ao_dist_m=1.80,
        ao_strength=0.40,
        preserve_white_materials={"mat_amata_gantry_lane_blue", "mat_amata_gantry_qcvn_dir"},
    )

    out_path = os.path.join(HEROES_DIR, "hero_amata_qcvn_gantry.glb")
    res = tku.export_toe3_glb([obj], out_path, tex_uri_map=TEX_URI_MAP)
    patch_glb_base_color_factors(
        out_path,
        {
            "mat_amata_gantry_lane_blue":  [0.64, 0.64, 0.62, 1.0],
            "mat_amata_gantry_qcvn_dir":   [0.64, 0.64, 0.62, 1.0],
            "mat_amata_gantry_galv_truss": [0.76, 0.77, 0.78, 1.0],
            "mat_amata_gantry_concrete":   [0.76, 0.75, 0.72, 1.0],
        },
    )
    res["bytes"] = os.path.getsize(out_path)
    return res


# ===========================================================================
# 4. hero_honai_garage_bay.glb (<= 2,400 tris, W=20m D=14m H=7.75m, bay_W>=7.5m, clear_H>=5.30m)
#    Street-View Ref: s09_v0.png (Gara Sua Xe Ho Nai — LIVE RepairBayTrigger, 0 brands!)
# ===========================================================================
def build_04_hero_honai_garage_bay() -> dict:
    tku.clear_blender_scene()

    m_plaster = tku.make_external_pbr_mat(
        "mat_honai_gara_plaster",
        albedo_path="vn_bonnuoc_architectural_trim_albedo.jpg",
        roughness=0.86,
        metallic=0.0,
        double_sided=False,
    )
    m_roof = tku.make_external_pbr_mat(
        "mat_honai_gara_roof_steel",
        albedo_path="vn_materials_roof_albedo.jpg",
        normal_path="vn_materials_roof_normal.png",
        orm_path="vn_materials_roof_orm.png",
        roughness=0.78,
        metallic=0.14,
        double_sided=False,
    )
    m_workshop = tku.make_external_pbr_mat(
        "mat_honai_gara_workshop",
        albedo_path="vn_km03_port_logistics_albedo.jpg",
        normal_path="vn_km03_port_logistics_normal.png",
        orm_path="vn_km03_port_logistics_orm.png",
        roughness=0.68,
        metallic=0.22,
        double_sided=False,
    )
    m_safety = tku.make_external_pbr_mat(
        "mat_honai_gara_safety",
        albedo_path="vn_km03_signs_props_albedo.jpg",
        roughness=0.58,
        metallic=0.04,
        double_sided=False,
    )
    m_glass = tku.make_reflective_glass_mat(
        "mat_honai_gara_reflective_glass",
        tint=(0.10, 0.20, 0.27, 1.0),
        roughness=0.09,
        metallic=0.18,
    )
    mats = [m_plaster, m_roof, m_workshop, m_safety, m_glass]
    bm = bmesh.new()

    # STRICT DRIVE-THROUGH REPAIR BAY CLEARANCE ENVELOPE:
    #   Footprint: W = 20.00m (X:-10.00..+10.00), D = 14.00m (Z:-7.00..+7.00), H = 7.75m
    #   Clear unobstructed coach path: X in [-8.65..+0.75m] (W = 9.40m >= 7.50m!), Z in [-7.00..+7.00m]
    #   Flush floor slab <= 0.045m ONLY; ALL overhead trusses, canopy & rear header strictly Y >= 5.45m (>= 5.30m!)

    # --- A. Flush Reinforced Concrete Repair Bay Floor Slab & Yellow-Black Service Pit Borders ---
    add_box_g(bm, (-4.10, 0.02, 0.0), (11.80, 0.04, 14.00), UV_ROOF_CONCRETE, 1, skip_bottom=True)
    for sx_s in (-6.10, -2.00):
        add_quad_g(bm, (sx_s - 0.14, 0.042, 5.20), (sx_s + 0.14, 0.042, 5.20),
                   (sx_s + 0.14, 0.042, -5.20), (sx_s - 0.14, 0.042, -5.20), UV_KM03_CHEVRON_YB, 3)
    add_quad_g(bm, (-4.75, 0.043, 4.40), (-3.35, 0.043, 4.40),
               (-3.35, 0.043, -4.40), (-4.75, 0.043, -4.40), UV_ROOF_DARK_STEEL, 1)

    # --- B. Left Outer Reinforced Concrete Workshop Wall (X in [-10.00..-9.48m], Y=0.00..5.70m) ---
    add_box_g(bm, (-9.74, 2.85, -1.30), (0.52, 5.70, 11.00), UV_TRIM_CREAM_STUCCO, 0, skip_bottom=True)
    add_box_g(bm, (-9.96, 0.45, -1.30), (0.16, 0.90, 11.12), UV_TRIM_PLINTH, 0, skip_bottom=True)
    for pz in (-6.50, -3.10, 0.30, 3.85):
        add_box_g(bm, (-9.96, 2.85, pz), (0.24, 5.70, 0.44), UV_TRIM_WHITE_CONC, 0, skip_bottom=True)
    for wz in (-4.80, -1.40, 2.05):
        add_box_g(bm, (-10.02, 4.75, wz), (0.10, 0.78, 2.30), UV_PORT_BLUE_CORR, 2)

    # Interior Workshop Tool Rack & Compressor strictly tucked against X in [-9.48..-8.82m] (< -8.65m!)
    add_box_g(bm, (-9.16, 1.15, -3.60), (0.62, 2.26, 3.40), UV_PORT_RUST_STEEL, 2, skip_bottom=True)
    add_box_g(bm, (-9.16, 1.05, 1.40), (0.56, 2.04, 2.80), UV_PORT_BLUE_CORR, 2, skip_bottom=True)
    for bx in (-8.85, 1.05):
        for bz in (-6.60, 4.10):
            add_strut_g(bm, (bx, 0.04, bz), (bx, 1.05, bz), 0.075, 6, UV_KM03_CHEVRON_YB, 3, cap_ends=True)

    # --- C. Rear Concrete Framed Drive-Through Portal Header Wall (-Z = -6.80m, finished ALL sides!) ---
    add_box_g(bm, (-9.39, 2.75, -6.68), (1.22, 5.50, 0.44), UV_TRIM_WHITE_CONC, 0, skip_bottom=True)
    add_box_g(bm, (1.34, 2.75, -6.68), (0.92, 5.50, 0.44), UV_TRIM_WHITE_CONC, 0, skip_bottom=True)
    add_box_g(bm, (-4.10, 5.82, -6.68), (11.80, 0.64, 0.44), UV_TRIM_WHITE_CONC, 0)
    add_quad_g(bm, (-8.78, 5.50, -6.91), (0.88, 5.50, -6.91), (0.88, 5.72, -6.91), (-8.78, 5.72, -6.91), UV_KM03_CHEVRON_YB, 3)

    # --- D. Corrugated Gabled Workshop Steel Truss Roof (X in [-10.15..+1.95m], Y=5.58..7.75m!) ---
    ridge_x, ridge_y = -4.10, 7.62
    eave_l_x, eave_r_x, eave_y = -10.15, 1.95, 5.62
    for tz in (-6.40, -2.85, 0.70, 4.15):
        add_strut_g(bm, (-9.55, 5.58, tz), (1.75, 5.58, tz), 0.070, 4, UV_PORT_RUST_STEEL, 2)
        add_strut_g(bm, (-9.65, 5.64, tz), (ridge_x, 7.52, tz), 0.075, 4, UV_PORT_RUST_STEEL, 2)
        add_strut_g(bm, (1.75, 5.64, tz), (ridge_x, 7.52, tz), 0.075, 4, UV_PORT_RUST_STEEL, 2)
        add_strut_g(bm, (ridge_x, 5.58, tz), (ridge_x, 7.52, tz), 0.055, 4, UV_PORT_RUST_STEEL, 2)
        add_strut_g(bm, (-6.85, 5.58, tz), (ridge_x, 7.52, tz), 0.048, 3, UV_PORT_RUST_STEEL, 2)
        add_strut_g(bm, (-1.20, 5.58, tz), (ridge_x, 7.52, tz), 0.048, 3, UV_PORT_RUST_STEEL, 2)

    rz0, rz1 = -7.00, 4.40
    for (xa, ya, xb, yb) in ((eave_l_x, eave_y, ridge_x, ridge_y), (ridge_x, ridge_y, eave_r_x, eave_y)):
        add_quad_g(bm, (xa, ya + 0.10, rz1), (xb, yb + 0.10, rz1), (xb, yb + 0.10, rz0), (xa, ya + 0.10, rz0), UV_ROOF_GREEN_CORR, 1)
        add_quad_g(bm, (xa, ya, rz0), (xb, yb, rz0), (xb, yb, rz1), (xa, ya, rz1), UV_ROOF_ZINC_CORR, 1)
        add_quad_g(bm, (xa, ya, rz1), (xb, yb, rz1), (xb, yb + 0.10, rz1), (xa, ya + 0.10, rz1), UV_ROOF_DARK_STEEL, 1)
        add_quad_g(bm, (xb, yb, rz0), (xa, ya, rz0), (xa, ya + 0.10, rz0), (xb, yb + 0.10, rz0), UV_ROOF_DARK_STEEL, 1)
    add_tri_g(bm, (eave_l_x + 0.35, eave_y + 0.04, 4.25), (eave_r_x - 0.15, eave_y + 0.04, 4.25),
              (ridge_x, ridge_y + 0.02, 4.25), UV_PORT_BLUE_CORR, 2)
    add_tri_g(bm, (eave_r_x - 0.15, eave_y + 0.04, -6.85), (eave_l_x + 0.35, eave_y + 0.04, -6.85),
              (ridge_x, ridge_y + 0.02, -6.85), UV_PORT_BLUE_CORR, 2)
    add_box_g(bm, (ridge_x, ridge_y + 0.12, 0.5 * (rz0 + rz1)), (0.44, 0.10, rz1 - rz0 + 0.10), UV_ROOF_DARK_STEEL, 1)

    # --- E. Drive-Through Front Service Canopy Overhang (Bay X in [-10.00..+1.95m], Y=5.48..6.08m >= 5.30m!) ---
    # + Stepped 1F Veranda Canopy over Right 2-Story Office (X in [+1.80..+10.00m], Y=3.58..3.98m -> 2F windows 100% clear!)
    # Outer left bay canopy steel column strictly at X = -9.65m, Z = +6.65m (outside X in [-8.65..+0.75]!)
    add_box_g(bm, (-9.65, 0.42, 6.65), (0.56, 0.84, 0.56), UV_TRIM_PLINTH, 0, skip_bottom=True)
    add_box_g(bm, (-9.65, 3.16, 6.65), (0.36, 4.68, 0.36), UV_PORT_RUST_STEEL, 2, skip_bottom=True)
    # Center divider steel column at X = +1.55m, Z = +6.65m (strictly outside X in [-8.65..+0.75]!)
    add_box_g(bm, (1.55, 0.42, 6.65), (0.56, 0.84, 0.56), UV_TRIM_PLINTH, 0, skip_bottom=True)
    add_box_g(bm, (1.55, 3.16, 6.65), (0.36, 4.68, 0.36), UV_PORT_RUST_STEEL, 2, skip_bottom=True)
    # High Drive-Through Coach Bay Front Service Canopy (X in [-10.00..+1.95m], soffit strictly Y = 5.48m >= 5.30m!)
    add_box_g(bm, (-4.025, 5.76, 5.60), (11.95, 0.56, 2.80), UV_TRIM_WHITE_CONC, 0, skip_top=True, uv_bottom=UV_TRIM_FLUTED_SILVER)
    add_quad_g(bm, (-10.00, 6.04, 7.00), (1.95, 6.04, 7.00), (1.95, 6.04, 4.20), (-10.00, 6.04, 4.20), UV_ROOF_ZINC_CORR, 1)
    add_box_g(bm, (-4.025, 6.04, 7.02), (11.95, 0.24, 0.08), UV_TRIM_BLUE_STRIPE, 0, skip_back=True)
    add_box_g(bm, (-4.025, 5.56, 7.02), (11.95, 0.14, 0.08), UV_TRIM_FLUTED_SILVER, 0, skip_back=True)
    add_quad_g(bm, (-8.80, 5.48, 7.06), (0.95, 5.48, 7.06), (0.95, 5.66, 7.06), (-8.80, 5.66, 7.06), UV_KM03_CHEVRON_YB, 3)

    # Stepped 1F Office Storefront Veranda Canopy (X in [+1.80..+10.00m], Z in [+4.20..+6.85m], Y=3.58..3.94m!)
    # Leaves BOTH 2F office recessed windows (Y=4.27..6.22m) 100% open & visible!
    add_box_g(bm, (9.65, 0.42, 6.50), (0.52, 0.84, 0.52), UV_TRIM_PLINTH, 0, skip_bottom=True)
    add_box_g(bm, (9.65, 2.22, 6.50), (0.32, 2.76, 0.32), UV_PORT_RUST_STEEL, 2, skip_bottom=True)
    add_box_g(bm, (5.90, 3.76, 5.525), (8.20, 0.36, 2.65), UV_TRIM_WHITE_CONC, 0, skip_top=True, uv_bottom=UV_TRIM_FLUTED_SILVER)
    add_quad_g(bm, (1.80, 3.94, 6.85), (10.00, 3.94, 6.85), (10.00, 3.94, 4.20), (1.80, 3.94, 4.20), UV_ROOF_CONCRETE, 1)
    add_box_g(bm, (5.90, 3.88, 6.87), (8.20, 0.16, 0.06), UV_TRIM_BLUE_STRIPE, 0, skip_back=True)
    # Sleek 2F terrace steel safety rail along top edge of 1F office veranda canopy (Y=3.94..4.88m)
    add_box_g(bm, (5.90, 4.84, 6.76), (7.90, 0.06, 0.06), UV_ROOF_DARK_STEEL, 1)
    for rbx in (2.15, 4.02, 5.90, 7.78, 9.65):
        add_box_g(bm, (rbx, 4.38, 6.76), (0.05, 0.88, 0.05), UV_ROOF_DARK_STEEL, 1, skip_top=True, skip_bottom=True)

    # --- F. Adjacent 2-Story Recessed-Glass Office & Parts Room (X in [+1.80..+10.00m], Z in [-6.80..+4.20m], H=7.54m) ---
    ox0, ox1, oz0, oz1 = 1.80, 10.00, -6.80, 4.20
    ocx, ocz = 0.5 * (ox0 + ox1), 0.5 * (oz0 + oz1)
    ow, od = ox1 - ox0, oz1 - oz0
    add_box_g(bm, (ocx, 0.19, ocz), (ow, 0.38, od), UV_TRIM_PLINTH, 0, skip_bottom=True)
    add_box_g(bm, (ocx - 0.08, 3.66, ocz), (ow - 0.34, 6.56, od - 0.40), UV_TRIM_CREAM_STUCCO, 0, skip_bottom=True)

    # 1. Office Front Facade (+Z = +4.20m)
    add_box_g(bm, (ocx, 0.50, oz1 - 0.08), (ow, 0.24, 0.16), UV_TRIM_PLINTH, 0, skip_back=True)
    add_box_g(bm, (ocx, 3.42, oz1 - 0.08), (ow, 0.46, 0.16), UV_TRIM_WHITE_CONC, 0, skip_back=True)
    for px0, px1 in ((1.80, 2.90), (6.30, 6.95), (9.25, 10.00)):
        add_box_g(bm, (0.5 * (px0 + px1), 1.91, oz1 - 0.08), (px1 - px0, 2.58, 0.16), UV_TRIM_CREAM_STUCCO, 0, skip_back=True, skip_top=True, skip_bottom=True)
    tku.build_recessed_window_cutout(
        bm, center_g=(4.60, 1.91, oz1), width_m=3.40, height_m=2.58, depth_m=0.15, facing="+Z",
        mat_wall_idx=0, mat_frame_idx=0, mat_glass_idx=4,
        uv_jamb=UV_TRIM_WHITE_CONC, uv_frame=UV_TRIM_FLUTED_SILVER, uv_sill=UV_TRIM_PLINTH,
        mullions=2, frame_proud_m=0.045, sill_overhang_m=0.06, add_lintel_hood=False, add_outer_frame_bars=False,
    )
    add_box_g(bm, (8.10, 1.91, oz1 - 0.10), (2.30, 2.56, 0.08), UV_TRIM_FLUTED_SILVER, 0, skip_back=True)

    add_box_g(bm, (ocx, 3.96, oz1 - 0.08), (ow, 0.62, 0.16), UV_TRIM_CREAM_STUCCO, 0, skip_back=True)
    add_box_g(bm, (ocx, 6.58, oz1 - 0.08), (ow, 0.72, 0.16), UV_TRIM_WHITE_CONC, 0, skip_back=True)
    for px0, px1 in ((1.80, 2.90), (5.20, 6.60), (8.90, 10.00)):
        add_box_g(bm, (0.5 * (px0 + px1), 5.245, oz1 - 0.08), (px1 - px0, 1.95, 0.16), UV_TRIM_CREAM_STUCCO, 0, skip_back=True, skip_top=True, skip_bottom=True)
    for wx in (4.05, 7.75):
        tku.build_recessed_window_cutout(
            bm, center_g=(wx, 5.245, oz1), width_m=2.30, height_m=1.95, depth_m=0.15, facing="+Z",
            mat_wall_idx=0, mat_frame_idx=0, mat_glass_idx=4,
            uv_jamb=UV_TRIM_WHITE_CONC, uv_frame=UV_TRIM_FLUTED_SILVER, uv_sill=UV_TRIM_WHITE_CONC,
            mullions=1, frame_proud_m=0.045, sill_overhang_m=0.06, add_lintel_hood=False, add_outer_frame_bars=False,
        )

    # 2. Office Right Side Flank (+X = +10.00m)
    add_box_g(bm, (ox1 - 0.08, 0.85, ocz), (0.16, 0.94, od), UV_TRIM_CREAM_STUCCO, 0, skip_left=True)
    add_box_g(bm, (ox1 - 0.08, 3.75, ocz), (0.16, 1.04, od), UV_TRIM_WHITE_CONC, 0, skip_left=True)
    add_box_g(bm, (ox1 - 0.08, 6.58, ocz), (0.16, 0.72, od), UV_TRIM_WHITE_CONC, 0, skip_left=True)
    for (wy0, wy1) in ((1.32, 3.23), (4.27, 6.22)):
        wyc, wh = 0.5 * (wy0 + wy1), wy1 - wy0
        for pz0, pz1 in ((-6.80, -4.60), (-2.20, -0.20), (2.20, 4.20)):
            add_box_g(bm, (ox1 - 0.08, wyc, 0.5 * (pz0 + pz1)), (0.16, wh, pz1 - pz0), UV_TRIM_CREAM_STUCCO, 0, skip_left=True, skip_top=True, skip_bottom=True)
        for wz in (-3.40, 1.00):
            tku.build_recessed_window_cutout(
                bm, center_g=(ox1, wyc, wz), width_m=2.40, height_m=wh, depth_m=0.15, facing="+X",
                mat_wall_idx=0, mat_frame_idx=0, mat_glass_idx=4,
                uv_jamb=UV_TRIM_WHITE_CONC, uv_frame=UV_TRIM_FLUTED_SILVER, uv_sill=UV_TRIM_WHITE_CONC,
                mullions=1, frame_proud_m=0.045, sill_overhang_m=0.06, add_lintel_hood=False, add_outer_frame_bars=False,
            )

    # 3. Office Rear Wall (-Z = -6.80m): 100% Finished Rear Elevation w/ 2F Recessed Windows + 1F Utility Door + AC!
    add_box_g(bm, (ocx, 2.32, oz0 + 0.08), (ow, 3.88, 0.16), UV_TRIM_CREAM_STUCCO, 0, skip_front=True, skip_bottom=True)
    add_box_g(bm, (ocx, 6.58, oz0 + 0.08), (ow, 0.72, 0.16), UV_TRIM_WHITE_CONC, 0, skip_front=True)
    for px0, px1 in ((1.80, 3.20), (5.40, 6.60), (8.80, 10.00)):
        add_box_g(bm, (0.5 * (px0 + px1), 5.24, oz0 + 0.08), (px1 - px0, 1.96, 0.16), UV_TRIM_CREAM_STUCCO, 0, skip_front=True, skip_top=True, skip_bottom=True)
    for rwx in (4.30, 7.70):
        tku.build_recessed_window_cutout(
            bm, center_g=(rwx, 5.24, oz0), width_m=2.20, height_m=1.96, depth_m=0.15, facing="-Z",
            mat_wall_idx=0, mat_frame_idx=0, mat_glass_idx=4,
            uv_jamb=UV_TRIM_WHITE_CONC, uv_frame=UV_TRIM_FLUTED_SILVER, uv_sill=UV_TRIM_WHITE_CONC,
            mullions=1, frame_proud_m=0.045, sill_overhang_m=0.06, add_lintel_hood=False, add_outer_frame_bars=False,
        )
    add_box_g(bm, (4.30, 1.48, oz0 - 0.06), (1.10, 2.20, 0.10), UV_ROOF_DARK_STEEL, 1, skip_bottom=True)
    add_box_g(bm, (7.70, 2.90, oz0 - 0.24), (1.10, 0.72, 0.42), UV_ROOF_DARK_STEEL, 1)

    # 4. Office Parapet Roof Deck (Y=6.94..7.54m, mat 1 concrete top!)
    add_box_g(bm, (ocx, 7.06, ocz), (ow + 0.24, 0.24, od + 0.24), UV_TRIM_WHITE_CONC, 0, skip_top=True)
    add_quad_g(bm, (ox0 - 0.12, 7.18, oz1 + 0.12), (ox1 + 0.12, 7.18, oz1 + 0.12),
               (ox1 + 0.12, 7.18, oz0 - 0.12), (ox0 - 0.12, 7.18, oz0 - 0.12), UV_ROOF_CONCRETE, 1)
    add_box_g(bm, (ocx, 7.36, oz1 - 0.04), (ow, 0.36, 0.28), UV_TRIM_CREAM_STUCCO, 0, uv_top=UV_TRIM_PLINTH, skip_bottom=True)
    add_box_g(bm, (ocx, 7.36, oz0 + 0.04), (ow, 0.36, 0.28), UV_TRIM_CREAM_STUCCO, 0, uv_top=UV_TRIM_PLINTH, skip_bottom=True)
    add_box_g(bm, (ox1 - 0.04, 7.36, ocz), (0.28, 0.36, od - 0.48), UV_TRIM_CREAM_STUCCO, 0, uv_top=UV_TRIM_PLINTH, skip_bottom=True)

    obj = bm_to_object("Hero_HoNai_GarageBay", bm, mats, smooth=False)
    tku.apply_bevel_weighted_normals(
        obj,
        width_m=0.025,
        angle_limit_deg=35.0,
        only_materials={"mat_honai_gara_plaster"},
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
        preserve_white_materials={"mat_honai_gara_reflective_glass", "mat_honai_gara_safety"},
    )

    out_path = os.path.join(HEROES_DIR, "hero_honai_garage_bay.glb")
    res = tku.export_toe3_glb([obj], out_path, tex_uri_map=TEX_URI_MAP)
    patch_glb_base_color_factors(
        out_path,
        {
            "mat_honai_gara_plaster":    [0.78, 0.77, 0.73, 1.0],
            "mat_honai_gara_roof_steel": [0.76, 0.76, 0.74, 1.0],
            "mat_honai_gara_workshop":   [0.74, 0.76, 0.77, 1.0],
            "mat_honai_gara_safety":     [0.68, 0.67, 0.65, 1.0],
        },
    )
    res["bytes"] = os.path.getsize(out_path)
    return res


# ===========================================================================
# BUILD ALL 4 GLBs + DAYLIGHT CYCLES QA CONTACT SHEET
# Output strictly under _staging/world_vn_qa/km04_amata_heroes_qa.png!
# ===========================================================================
def build_all_4_seg02b_km04_glbs() -> list:
    builders = [
        build_01_hero_amata_kcn_gatehouse,
        build_02_hero_amata_admin_tower,
        build_03_hero_amata_qcvn_gantry,
        build_04_hero_honai_garage_bay,
    ]
    print("=== BUILDING ALL 4 v0.2.12 seg_02b_km04 (NGA TU AMATA) REV 6.1/6.2 HERO GLBs (+0 PBRs) ===")
    results = [fn() for fn in builders]
    tku.clear_blender_scene()

    tot_tris = sum(r["tris"] for r in results)
    tot_kb = sum(r["bytes"] for r in results) / 1024.0
    print(f"=== COMPLETE: {len(results)}/4 HERO GLBs | Total Tris={tot_tris:,d} | GLB Disk={tot_kb:.1f} KB ===")
    for r in results:
        ax, ay, az = r["aabb"]["x"], r["aabb"]["y"], r["aabb"]["z"]
        c0 = r["color_0_luma"]
        print(
            f"  {os.path.basename(r['path']):36s} | W={ax[1]-ax[0]:5.2f}m H={ay[1]-ay[0]:5.2f}m "
            f"D={az[1]-az[0]:5.2f}m | minY={ay[0]:+.3f} | tris={r['tris']:4d} | {r['bytes']/1024:5.1f} KB | "
            f"AO=[{c0['min']:.2f}..{c0['max']:.2f} d={c0['span']:.2f}]"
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

    world = bpy.data.worlds.new("QA_Seg02b_Km04_Daylight")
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
    sun_o.rotation_euler = (math.radians(44.0), math.radians(16.0), math.radians(-30.0))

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

    import_glb("heroes/hero_amata_qcvn_gantry.glb", (-15.0, 0.0, 25.0), rot_y_deg=12.0)
    import_glb("heroes/hero_honai_garage_bay.glb", (18.5, 0.0, 20.5), rot_y_deg=-24.0)
    import_glb("heroes/hero_amata_kcn_gatehouse.glb", (-14.0, 0.0, -5.0), rot_y_deg=14.0)
    import_glb("heroes/hero_amata_admin_tower.glb", (14.5, 0.0, -24.0), rot_y_deg=-12.0)

    cd = bpy.data.cameras.new("QA_Cam")
    cd.lens = 28.0
    cd.clip_end = 600.0
    cam = bpy.data.objects.new("QA_Cam", cd)
    bpy.context.collection.objects.link(cam)
    cam.location = tku.g2b(1.0, 22.0, 77.5)
    target = tku.g2b(0.5, 6.8, 0.0)
    cam.rotation_euler = (target - cam.location).to_track_quat("-Z", "Y").to_euler()
    scene.camera = cam

    out_p = os.path.join(QA_DIR, "km04_amata_heroes_qa.png")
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
    build_all_4_seg02b_km04_glbs()
    if "--qa-renders" in args:
        render_qa_contact_sheet()


if __name__ == "__main__":
    main()
