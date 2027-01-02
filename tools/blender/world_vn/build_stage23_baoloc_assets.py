#!/usr/bin/env python3
"""Stage-23A Deo Bao Loc Master Mountain Pass Asset Kit Builder (v0.2.28 — BSVN-047, ADR-0008 Rev 6.6).

Runs headless in Blender 5.3 CLI:
  "C:\\Program Files\\Blender Foundation\\Blender 5.3\\blender.exe" --background --python ^
      tools/blender/world_vn/build_stage23_baoloc_assets.py

Builds 6 Reusable Highland / Mountain-Pass GLBs into assets/world_vn/ (external ../textures/ URIs ONLY,
ground_y cleanly at 0.00 m, 100% COLOR_0 Vertex AO, Bevel + Weighted Normals on hard architecture,
0 commercial brands, 0 political/religious symbols):
  1. assets/world_vn/buildings/kit_vn_baoloc_wet_basalt_cliff.glb      (900..1,450 tris, 20.0x7.5x15.0 m)
  2. assets/world_vn/buildings/kit_vn_pass_concrete_buttress_wall.glb  (650..1,050 tris, 18.0x3.8x11.0 m)
  3. assets/world_vn/foliage/tree_vn_baoloc_rainforest_giant.glb       (700..1,150 tris, ~12x12x18.0 m, MASK)
  4. assets/world_vn/foliage/forest_vn_baoloc_ridge_massif.glb         (500..900 tris, 140x85x58.0 m, MASK)
  5. assets/world_vn/heroes/hero_baoloc_foot_gateway_gantry.glb        (1,000..1,650 tris, clear>=15.2x6.4 m)
  6. assets/world_vn/heroes/hero_baoloc_foot_rest_station.glb          (2,200..3,400 tris, 26.0x11.0x6.5 m)

Renders a 3x2 Cycles daylight QA contact sheet strictly into gitignored:
  _staging/world_vn_qa/stage23_baoloc_qa.png

NEVER calls bpy.ops.wm.read_factory_settings(); always uses toe3_kit_utils.clear_blender_scene().
"""

from __future__ import annotations

import json
import math
import os
import struct
import sys

import bmesh
import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
if SCRIPT_DIR not in sys.path:
    sys.path.insert(0, SCRIPT_DIR)

import toe3_kit_utils as tku

BUILDINGS_DIR = os.path.join(tku.WORLD_VN_DIR, "buildings")
FOLIAGE_DIR = tku.FOLIAGE_DIR
HEROES_DIR = os.path.join(tku.WORLD_VN_DIR, "heroes")
QA_DIR = tku.QA_DIR
QA_SHEET_PATH = os.path.join(QA_DIR, "stage23_baoloc_qa.png")

for _d in (BUILDINGS_DIR, FOLIAGE_DIR, HEROES_DIR, QA_DIR):
    os.makedirs(_d, exist_ok=True)


# ===========================================================================
# VERIFIED UV REGIONS (Blender UV space: V=0 bottom, V=1 top)
# ===========================================================================
# 1. vn_baoloc_pass_signs_albedo.jpg (1024x1024, compiled by compile_stage23_baoloc_pbr.py)
UV_GW_BANNER      = (0.005, 0.755, 0.495, 0.995)  # Row 0 L: "DEO BAO LOC - QL.20 / DAI 10 KM | 108 KHUC CUA | DOC 10%"
UV_REST_FASCIA    = (0.005, 0.505, 0.495, 0.745)  # Row 1 L: "TRAM DUNG CHAN DEO BAO LOC / KIEM TRA PHANH..."
UV_CLIMBING_LANE  = (0.255, 0.255, 0.495, 0.495)  # Row 2 C1: "LAN LEO DOC" (3 arrows)
UV_ESCAPE_200M    = (0.505, 0.255, 0.745, 0.495)  # Row 2 C2: "DUONG LANH NAN / 200M"
UV_RW_HAZARD      = (0.755, 0.255, 0.870, 0.495)  # Row 2 C3 L: Red-white vertical hazard stripes
UV_GALV_STEEL     = (0.880, 0.255, 0.995, 0.495)  # Row 2 C3 R: Riveted galvanized steel
UV_CONC_BUTTRESS  = (0.005, 0.005, 0.495, 0.245)  # Row 3 L: Weathered mountain concrete w/ mossy foot
UV_CONC_CLEAN     = (0.010, 0.105, 0.490, 0.245)  # Row 3 L upper: Clean weathered mountain concrete
UV_BLUE_CORR_ROOF = (0.506, 0.006, 0.744, 0.244)  # Row 3 C2: Blue corrugated highland metal roof
UV_DARK_TIMBER    = (0.756, 0.006, 0.994, 0.244)  # Row 3 C3: Highland warm dark timber planks

# 2. vn_foliage_atlas_rgba.png (2048x2048 RGBA dense micro-leaf atlas)
UV_FOL_BROADLEAF  = (0.014, 0.514, 0.486, 0.986)  # TL: tropical broadleaf canopy bough
UV_FOL_FEATHERY   = (0.514, 0.014, 0.986, 0.486)  # BR: feathery bipinnate highland sprig

# 3. Existing shared World VN stucco/plaster trim (0 extra VRAM)
UV_SC_STUCCO_WARM = (0.014, 0.264, 0.236, 0.486)  # vn_rev63_street_chaos_albedo.jpg warm highland stucco
UV_SC_INOX_TANK   = (0.764, 0.514, 0.986, 0.736)  # brushed inox water tank drum
UV_SC_BUMPER_YB   = (0.764, 0.014, 0.986, 0.116)  # yellow-black safety bumper stripes

TEX_URI_MAP_S23 = {
    "vn_baoloc_basalt_cliff_albedo.jpg": "../textures/vn_baoloc_basalt_cliff_albedo.jpg",
    "vn_baoloc_basalt_cliff_normal.png": "../textures/vn_baoloc_basalt_cliff_normal.png",
    "vn_baoloc_mossy_bark_albedo.jpg":   "../textures/vn_baoloc_mossy_bark_albedo.jpg",
    "vn_baoloc_mossy_bark_normal.png":   "../textures/vn_baoloc_mossy_bark_normal.png",
    "vn_baoloc_pass_signs_albedo.jpg":   "../textures/vn_baoloc_pass_signs_albedo.jpg",
    "vn_foliage_atlas_rgba.png":         "../textures/vn_foliage_atlas_rgba.png",
    "vn_rev63_street_chaos_albedo.jpg":  "../textures/vn_rev63_street_chaos_albedo.jpg",
    "vn_rev63_street_chaos_normal.png":  "../textures/vn_rev63_street_chaos_normal.png",
}


# ===========================================================================
# SHARED BMESH, MATERIAL & BINARY GLB HELPERS
# ===========================================================================

def make_untextured_mat(name: str, rgb_lin, roughness: float = 0.72, metallic: float = 0.0, emissive=None):
    """Create an ADR-0008 Rev 6.2 compliant untextured PBR material (max linear <= 0.68, rough >= 0.45)."""
    existing = bpy.data.materials.get(name)
    if existing is not None:
        return existing
    mat = bpy.data.materials.new(name=name)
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
    if emissive is not None:
        bsdf.inputs["Emission Color"].default_value = (float(emissive[0]), float(emissive[1]), float(emissive[2]), 1.0)
        bsdf.inputs["Emission Strength"].default_value = 1.0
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
    uv_back=None, uv_side=None, uv_top=None, uv_bottom=None,
    skip_top: bool = False, skip_bottom: bool = True,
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
            skip_left=(bi > 0), skip_right=(bi < nb - 1),
            skip_top=skip_top, skip_bottom=skip_bottom,
        )


def add_cyl_g(
    bm, center_g, r_bot: float, r_top: float, height: float,
    axis_g: str = "Y", segs: int = 8, mat_idx: int = 0, uv_box=UV_GALV_STEEL,
    cap_bot: bool = True, cap_top: bool = True,
):
    cx, cy, cz = center_g
    hh = height * 0.5
    r0, r1 = [], []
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
        r0.append(bm.verts.new(tku.g2b(*p0)))
        r1.append(bm.verts.new(tku.g2b(*p1)))

    u0, v0, u1, v1 = uv_box
    uv_layer = bm.loops.layers.uv.verify()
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
        f = bm.faces.new(list(reversed(r0)))
        f.material_index = mat_idx
        for lp in f.loops:
            lp[uv_layer].uv = (um, vm)
    if cap_top and r_top > 1e-4:
        f = bm.faces.new(r1)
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
    s2 = tan.cross(s1).normalized()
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
    bm, pts_g, radii, segs: int, uv_box=(0.0, 0.0, 1.0, 1.0),
    mat_idx: int = 0, cap_bot: bool = False, cap_top: bool = False, v_tiles: float = 1.0,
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
        tv0 = v0 + (v1 - v0) * (i / float(n_len)) * v_tiles
        tv1 = v0 + (v1 - v0) * ((i + 1) / float(n_len)) * v_tiles
        for s in range(segs):
            sn = (s + 1) % segs
            tu0 = u0 + (u1 - u0) * (s / float(segs))
            tu1 = u0 + (u1 - u0) * ((s + 1) / float(segs))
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


def bm_to_object(name: str, bm, mats: list, smooth: bool = False):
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


def append_bv(gltf: dict, bin_data: bytearray, raw: bytes, target: int = 34962) -> int:
    while len(bin_data) % 4 != 0:
        bin_data.append(0)
    off = len(bin_data)
    bin_data.extend(raw)
    bvs = gltf.setdefault("bufferViews", [])
    bvs.append({"buffer": 0, "byteOffset": off, "byteLength": len(raw), "target": int(target)})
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


def patch_glb_materials(glb_path: str, mat_patches: dict) -> None:
    """Enforce exact ADR-0008 Rev 6.2 & Rev 6.4 binary glTF material parameters post-export."""
    gltf, bin_data = load_glb(glb_path)
    exported_names = [m.get("name", "") for m in gltf.get("materials", [])]
    patched = 0
    for mat in gltf.get("materials", []):
        mn = mat.get("name", "")
        if mn not in mat_patches:
            raise AssertionError(f"Unpatched material '{mn}' in {os.path.basename(glb_path)}")
        spec = mat_patches[mn]
        pbr = mat.setdefault("pbrMetallicRoughness", {})
        if "baseColorFactor" in spec:
            pbr["baseColorFactor"] = [round(float(c), 4) for c in spec["baseColorFactor"]]
        if "roughnessFactor" in spec:
            pbr["roughnessFactor"] = round(float(spec["roughnessFactor"]), 4)
        if "metallicFactor" in spec:
            pbr["metallicFactor"] = round(float(spec["metallicFactor"]), 4)
        if "normalScale" in spec and "normalTexture" in mat:
            mat["normalTexture"]["scale"] = round(float(spec["normalScale"]), 4)
        if "emissiveFactor" in spec:
            mat["emissiveFactor"] = [round(float(c), 4) for c in spec["emissiveFactor"]]
        patched += 1
    assert patched == len(exported_names) and patched > 0, (
        f"Expected {len(exported_names)} patched mats in {os.path.basename(glb_path)}, patched {patched}"
    )
    save_glb(glb_path, gltf, bin_data)


def apply_smooth_rock_normals(obj, smooth_angle_deg: float = 48.0, area_pow: float = 1.4) -> None:
    """Area-weighted split normals on sculpted basalt rock meshes (Blender 5.3 native)."""
    mesh = obj.data
    if len(mesh.polygons) == 0:
        return
    mesh.polygons.foreach_set("use_smooth", [True] * len(mesh.polygons))
    mesh.update()
    v_polys = [[] for _ in range(len(mesh.vertices))]
    p_norms, p_weights = [], []
    for p in mesh.polygons:
        pn = p.normal.copy()
        pn = pn.normalized() if pn.length > 1e-6 else Vector((0.0, 0.0, 1.0))
        p_norms.append(pn)
        p_weights.append(max(1e-6, float(p.area)) ** float(area_pow))
        for vi in p.vertices:
            v_polys[vi].append(p.index)
    cos_lim = math.cos(math.radians(float(smooth_angle_deg)))
    loop_normals = [(0.0, 0.0, 1.0)] * len(mesh.loops)
    for p in mesh.polygons:
        pn = p_norms[p.index]
        for li in p.loop_indices:
            vi = mesh.loops[li].vertex_index
            acc = Vector((0.0, 0.0, 0.0))
            for nb in v_polys[vi]:
                nb_n = p_norms[nb]
                if pn.dot(nb_n) >= cos_lim:
                    acc += nb_n * p_weights[nb]
            acc = acc.normalized() if acc.length > 1e-6 else pn
            loop_normals[li] = (acc.x, acc.y, acc.z)
    mesh.normals_split_custom_set(loop_normals)
    mesh.update()


def add_wall_with_openings_g(
    bm, origin_bl_g, width_m: float, height_m: float, facing: str,
    uv_wall, mat_wall_idx: int, openings: list,
    mat_jamb_idx: int, mat_frame_idx: int, mat_glass_idx: int,
    uv_jamb, uv_frame, uv_sill, max_tile_w: float = 3.8,
):
    """Build a watertight tiled wall with true 14-16 cm 3D recessed sky-reflective windows."""
    basis_map = {
        "+Z": (Vector((1.0, 0.0, 0.0)), Vector((0.0, 0.0, 1.0))),
        "-Z": (Vector((-1.0, 0.0, 0.0)), Vector((0.0, 0.0, -1.0))),
        "+X": (Vector((0.0, 0.0, -1.0)), Vector((1.0, 0.0, 0.0))),
        "-X": (Vector((0.0, 0.0, 1.0)), Vector((-1.0, 0.0, 0.0))),
    }
    u_ax, n_ax = basis_map[facing]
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
        hw, hh, d = float(op["w"]) * 0.5, float(op["h"]) * 0.5, float(op.get("depth", 0.16))

        def _pt(u_val, v_val, n_val):
            p = c_pt + u_ax * u_val + v_ax * v_val + n_ax * n_val
            return (p.x, p.y, p.z)

        def _lbox(u0, u1, v0, v1, n0, n1, uv_box, midx):
            add_quad_g(bm, _pt(u0, v0, n1), _pt(u1, v0, n1), _pt(u1, v1, n1), _pt(u0, v1, n1), uv_box, midx)
            add_quad_g(bm, _pt(u1, v0, n1), _pt(u1, v0, n0), _pt(u1, v1, n0), _pt(u1, v1, n1), uv_box, midx)
            add_quad_g(bm, _pt(u0, v0, n0), _pt(u0, v0, n1), _pt(u0, v1, n1), _pt(u0, v1, n0), uv_box, midx)
            add_quad_g(bm, _pt(u0, v1, n1), _pt(u1, v1, n1), _pt(u1, v1, n0), _pt(u0, v1, n0), uv_box, midx)
            add_quad_g(bm, _pt(u0, v0, n0), _pt(u1, v0, n0), _pt(u1, v0, n1), _pt(u0, v0, n1), uv_box, midx)

        # 4 outward-wound recessed opening jambs facing into opening
        add_quad_g(bm, _pt(-hw, -hh, 0.0), _pt(-hw, -hh, -d), _pt(-hw, hh, -d), _pt(-hw, hh, 0.0), uv_jamb, mat_jamb_idx)
        add_quad_g(bm, _pt(hw, -hh, -d), _pt(hw, -hh, 0.0), _pt(hw, hh, 0.0), _pt(hw, hh, -d), uv_jamb, mat_jamb_idx)
        add_quad_g(bm, _pt(-hw, -hh, 0.0), _pt(hw, -hh, 0.0), _pt(hw, -hh, -d), _pt(-hw, -hh, -d), uv_jamb, mat_jamb_idx)
        add_quad_g(bm, _pt(-hw, hh, -d), _pt(hw, hh, -d), _pt(hw, hh, 0.0), _pt(-hw, hh, 0.0), uv_jamb, mat_jamb_idx)
        # Recessed sky-reflective glass pane facing outward (+n)
        add_quad_g(bm, _pt(-hw, -hh, -d), _pt(hw, -hh, -d), _pt(hw, hh, -d), _pt(-hw, hh, -d), (0.0, 0.0, 1.0, 1.0), mat_glass_idx)
        # Timber/aluminum frame & mullions
        ft, fp = 0.048, 0.046
        _lbox(-hw, -hw + ft, -hh, hh, -d, -d + fp, uv_frame, mat_frame_idx)
        _lbox(hw - ft, hw, -hh, hh, -d, -d + fp, uv_frame, mat_frame_idx)
        _lbox(-hw + ft, hw - ft, hh - ft, hh, -d, -d + fp, uv_frame, mat_frame_idx)
        _lbox(-hw + ft, hw - ft, -hh, -hh + ft, -d, -d + fp, uv_frame, mat_frame_idx)
        mullions = int(op.get("mullions", 1))
        for mi in range(mullions):
            mu = -hw + float(op["w"]) * ((mi + 1) / float(mullions + 1))
            _lbox(mu - 0.022, mu + 0.022, -hh + ft, hh - ft, -d, -d + fp, uv_frame, mat_frame_idx)
        # Projecting sill & rain-drip lintel hood
        _lbox(-hw - 0.08, hw + 0.08, -hh - 0.072, -hh, -0.02, 0.085, uv_sill, mat_frame_idx)
        if bool(op.get("lintel", True)):
            _lbox(-hw - 0.08, hw + 0.08, hh, hh + 0.072, -0.02, 0.085, uv_sill, mat_frame_idx)


# ===========================================================================
# 1. buildings/kit_vn_baoloc_wet_basalt_cliff.glb
#    (900..1,450 tris, 20.0 m W x 7.5 m D x 15.0 m H, min_y = 0.000 m)
# ===========================================================================
def _bake_basalt_cliff_ao(obj, dirt_height_m: float = 2.40, dirt_min: float = 0.46, ao_dist_m: float = 5.5) -> dict:
    """Bake crevice BVH AO + wet dark roadside foot gradient + mossy olive ledge highlight into COLOR_0."""
    mesh = obj.data
    bm_bvh = bmesh.new()
    bm_bvh.from_mesh(mesh)
    bm_bvh.transform(obj.matrix_world)
    bmesh.ops.triangulate(bm_bvh, faces=bm_bvh.faces)
    bvh = BVHTree.FromBMesh(bm_bvh)
    bm_bvh.free()

    hemi_dirs = tku._fibonacci_hemisphere_dirs(18)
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

        up_f = max(-1.0, min(1.0, pn_w.z))
        moss_t = max(0.0, (up_f - 0.30) / 0.70)
        overhang_dark = max(0.0, (-up_f - 0.12) / 0.88)

        for li in poly.loop_indices:
            vi = mesh.loops[li].vertex_index
            v_w = mw @ mesh.vertices[vi].co
            in_dir = p_cen - v_w
            in_off = in_dir.normalized() * min(0.025, in_dir.length * 0.25) if in_dir.length > 1e-4 else Vector()
            ray_orig = v_w + pn_w * 0.025 + in_off

            occ_acc = 0.0
            for dx, dy, dz in hemi_dirs:
                rdir = t1 * dx + t2 * dy + pn_w * dz
                hit_loc, _hn, _hi, hit_dist = bvh.ray_cast(ray_orig, rdir, float(ao_dist_m))
                if hit_loc is not None and hit_dist is not None:
                    occ_acc += max(0.0, 1.0 - hit_dist * inv_dist) ** 1.15
            occ = occ_acc / n_samp
            ao_f = max(0.38, (1.0 - 0.52 * occ) * (1.0 - 0.22 * overhang_dark))

            # Damp foot darkening near roadside ditch (z = 0.0..2.4 m)
            h_above = max(0.0, float(v_w.z))
            t_d = min(1.0, h_above / float(dirt_height_m))
            s_d = t_d * t_d * (3.0 - 2.0 * t_d)
            dirt_l = float(dirt_min) + (1.0 - float(dirt_min)) * s_d

            # Subtle highland olive moss tint on upward ledges vs cool wet basalt vertical faces
            tr = (0.94 + 0.06 * s_d) * (1.0 - 0.12 * moss_t)
            tg = (0.96 + 0.04 * s_d) * (1.0 + 0.05 * moss_t)
            tb = (0.92 + 0.08 * s_d) * (1.0 - 0.18 * moss_t)

            rc = max(0.28, min(0.98, dirt_l * tr * ao_f))
            gc = max(0.28, min(0.98, dirt_l * tg * ao_f))
            bc = max(0.26, min(0.96, dirt_l * tb * ao_f))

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


def build_01_baoloc_wet_basalt_cliff() -> dict:
    tku.clear_blender_scene()

    # Material named with "boulder" so SectorShaderBinder excludes plaster wall weathering while
    # preserving wet volcanic basalt roughness=0.68 and horizontal bedding UVs.
    m_basalt = tku.make_external_pbr_mat(
        "mat_baoloc_basalt_boulder_cliff",
        albedo_path="vn_baoloc_basalt_cliff_albedo.jpg",
        normal_path="vn_baoloc_basalt_cliff_normal.png",
        roughness=0.68,
        metallic=0.0,
        normal_strength=0.55,
    )

    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.verify()

    # Watertight sculpted horizontally-layered wet volcanic basalt rock-cut cliff wall:
    # Exact envelope: 20.0 m W (X in [-10.0..+10.0]), 7.5 m D (Z in [-4.50..+3.00]), 15.0 m H (Y in [0.00..15.00])
    nx = 20
    ny = 14
    nz_top = 3
    z_back = -4.50
    w_half = 10.0
    h_max = 15.0
    uv_tile = 5.6

    # Define organic horizontal volcanic basalt strata profile (multi-stepped ledges + upper overhang + mossy cap)
    # Plus 3 vertical fracture seams at X = -5.4, +0.8, +6.1 m!
    fracture_xs = (-5.4, +0.8, +6.1)

    def _cliff_front_z(gx: float, gy: float) -> float:
        t = max(0.0, min(1.0, gy / h_max))
        # Base battered toe protruding forward (+1.65 m), stepped ledges, slight dramatic upper overhang at Y=7.5..12.2 m,
        # rounding back smoothly toward the mossy shoulder cap at Y=13.5..15.0 m!
        strata_step = (
            0.48 * math.sin(gy * 1.12 + 0.35 * math.sin(gx * 0.42))
            + 0.28 * math.cos(gy * 2.25 - gx * 0.24)
        )
        # Sharp horizontal volcanic bedding ledges at Y = 3.2, 6.8, 10.4, 13.0 m
        ledge = 0.0
        for ly, l_amp in ((3.2, 0.38), (6.8, 0.52), (10.4, 0.62), (13.0, 0.32)):
            dist_y = gy - ly
            ledge += l_amp * math.tanh(dist_y * 2.4) * 0.42
            if abs(dist_y) < 0.75:
                ledge -= 0.26 * (1.0 - abs(dist_y) / 0.75) ** 1.6  # recessed horizontal bedding fissure

        # Subtle overhanging upper basalt brow peaking near Y=9.5..12.0 m, tapering back into shoulder at Y=15 m
        brow_overhang = 0.72 * math.exp(-((t - 0.72) / 0.20) ** 2) - 1.35 * max(0.0, (t - 0.84) / 0.16) ** 1.5

        # Vertical fracture clefts breaking the cliff into realistic basalt blocks
        cleft = 0.0
        for fx in fracture_xs:
            dx = abs(gx - fx)
            if dx < 1.35:
                cleft -= 0.62 * (1.0 - dx / 1.35) ** 1.8
        # Macro lateral buttress undulation so wall is never planar
        macro_wave = 0.58 * math.sin(gx * 0.34 + 0.6) + 0.34 * math.cos(gx * 0.72 - gy * 0.18)

        # Taper outer X flanks organically so cliff ends look like natural fractured rock (never a flat vertical slice!)
        edge_taper = 1.95 * (abs(gx) / w_half) ** 2.6 + 0.35 * math.sin(gy * 0.9 + gx)
        z_val = 1.25 + strata_step + ledge + brow_overhang + cleft + macro_wave - edge_taper
        return max(-2.20, min(3.00, z_val))

    def _cliff_top_y(gx: float, gz: float) -> float:
        # Undulating mossy shoulder cap cresting cleanly up to Y = 15.0 m
        frac_z = max(0.0, min(1.0, (gz - z_back) / max(0.5, 2.2 - z_back)))
        crest = 13.85 + 0.85 * math.sin(gx * 0.28 + 0.8) + 0.40 * math.cos(gx * 0.62 - gz * 0.45)
        crest -= 0.70 * (frac_z ** 2.0)  # gentle slope toward front brow edge
        crest -= 0.35 * (abs(gx) / w_half) ** 2.4
        return max(11.8, min(15.00, crest))

    # Build front sculpted grid (ny+1 rows x nx+1 cols)
    front_v = []
    front_g = []
    for j in range(ny + 1):
        t = j / float(ny)
        row_v, row_g = [], []
        for i in range(nx + 1):
            gx = -w_half + (2.0 * w_half) * (i / float(nx))
            gy_raw = t * h_max
            gz = _cliff_front_z(gx, gy_raw)
            if j == 0:
                gy = 0.0
            elif j == ny:
                gy = _cliff_top_y(gx, gz)
            else:
                gy = min(_cliff_top_y(gx, gz) - 0.15, gy_raw + 0.18 * math.sin(gx * 0.55 + j * 1.1))
            v = bm.verts.new(tku.g2b(gx, gy, gz))
            row_v.append(v)
            row_g.append((gx, gy, gz))
        front_v.append(row_v)
        front_g.append(row_g)

    # Front sculpted rock-cut basalt faces (+Z outward)
    for j in range(ny):
        for i in range(nx):
            v00, v10 = front_v[j][i], front_v[j][i + 1]
            v11, v01 = front_v[j + 1][i + 1], front_v[j + 1][i]
            p00, p10 = front_g[j][i], front_g[j][i + 1]
            p11, p01 = front_g[j + 1][i + 1], front_g[j + 1][i]
            f = bm.faces.new((v00, v10, v11, v01))
            f.material_index = 0
            for lp, (px, py, _pz) in zip(f.loops, (p00, p10, p11, p01)):
                lp[uv_layer].uv = (px / uv_tile, py / uv_tile)

    # Top mossy shoulder cap grid (front brow -> back edge at z_back = -4.50 m, nz_top rows)
    top_v = [front_v[ny]]
    top_g = [front_g[ny]]
    for k in range(1, nz_top + 1):
        fz = k / float(nz_top)
        row_v, row_g = [], []
        for i in range(nx + 1):
            gx, _, gz_f = front_g[ny][i]
            gz = gz_f + (z_back - gz_f) * fz
            gy = _cliff_top_y(gx, gz)
            if k == nz_top - 1:
                gy = max(gy, 14.35 + 0.65 * math.cos(gx * 0.25))  # Guarantee full 15.0 m crest!
            gy = min(15.00, gy)
            v = bm.verts.new(tku.g2b(gx, gy, gz))
            row_v.append(v)
            row_g.append((gx, gy, gz))
        top_v.append(row_v)
        top_g.append(row_g)

    # Guarantee exact max Y = 15.00 m at the central crest vertex
    mid_i = nx // 2
    gx_m, _, gz_m = top_g[nz_top - 1][mid_i]
    top_g[nz_top - 1][mid_i] = (gx_m, 15.00, gz_m)
    top_v[nz_top - 1][mid_i].co = tku.g2b(gx_m, 15.00, gz_m)

    for k in range(nz_top):
        for i in range(nx):
            v00, v10 = top_v[k][i], top_v[k][i + 1]
            v11, v01 = top_v[k + 1][i + 1], top_v[k + 1][i]
            p00, p10 = top_g[k][i], top_g[k][i + 1]
            p11, p01 = top_g[k + 1][i + 1], top_g[k + 1][i]
            f = bm.faces.new((v00, v10, v11, v01))
            f.material_index = 0
            for lp, (px, _py, pz) in zip(f.loops, (p00, p10, p11, p01)):
                lp[uv_layer].uv = (px / uv_tile, pz / uv_tile)

    # Closed back wall (reuses top_v[nz_top] at top, creates clean bottom row at Y=0.0, Z=z_back)
    back_bot_v = []
    back_bot_g = []
    for i in range(nx + 1):
        gx = top_g[nz_top][i][0]
        v = bm.verts.new(tku.g2b(gx, 0.0, z_back))
        back_bot_v.append(v)
        back_bot_g.append((gx, 0.0, z_back))

    # Build intermediate vertical rows along left (-X) and right (+X) sides so sides close 100% watertightly
    back_mid_l_v = [back_bot_v[0]]
    back_mid_l_g = [back_bot_g[0]]
    back_mid_r_v = [back_bot_v[nx]]
    back_mid_r_g = [back_bot_g[nx]]
    y_top_bl = top_g[nz_top][0][1]
    y_top_br = top_g[nz_top][nx][1]
    for j in range(1, ny):
        t = j / float(ny)
        yl, yr = t * y_top_bl, t * y_top_br
        back_mid_l_v.append(bm.verts.new(tku.g2b(-w_half, yl, z_back)))
        back_mid_l_g.append((-w_half, yl, z_back))
        back_mid_r_v.append(bm.verts.new(tku.g2b(+w_half, yr, z_back)))
        back_mid_r_g.append((+w_half, yr, z_back))
    back_mid_l_v.append(top_v[nz_top][0])
    back_mid_l_g.append(top_g[nz_top][0])
    back_mid_r_v.append(top_v[nz_top][nx])
    back_mid_r_g.append(top_g[nz_top][nx])

    # Left (-X) closed side wall (outward normal -X)
    for j in range(ny):
        f = bm.faces.new((back_mid_l_v[j], front_v[j][0], front_v[j + 1][0], back_mid_l_v[j + 1]))
        f.material_index = 0
        for lp, (_px, py, pz) in zip(f.loops, (back_mid_l_g[j], front_g[j][0], front_g[j + 1][0], back_mid_l_g[j + 1])):
            lp[uv_layer].uv = (pz / uv_tile, py / uv_tile)
    # Left top-shoulder side strip
    for k in range(nz_top - 1):
        f = bm.faces.new((top_v[nz_top][0], top_v[k][0], top_v[k + 1][0]))
        f.material_index = 0
        for lp, (_px, py, pz) in zip(f.loops, (top_g[nz_top][0], top_g[k][0], top_g[k + 1][0])):
            lp[uv_layer].uv = (pz / uv_tile, py / uv_tile)

    # Right (+X) closed side wall (outward normal +X)
    for j in range(ny):
        f = bm.faces.new((front_v[j][nx], back_mid_r_v[j], back_mid_r_v[j + 1], front_v[j + 1][nx]))
        f.material_index = 0
        for lp, (_px, py, pz) in zip(f.loops, (front_g[j][nx], back_mid_r_g[j], back_mid_r_g[j + 1], front_g[j + 1][nx])):
            lp[uv_layer].uv = (pz / uv_tile, py / uv_tile)
    for k in range(nz_top - 1):
        f = bm.faces.new((top_v[nz_top][nx], top_v[k + 1][nx], top_v[k][nx]))
        f.material_index = 0
        for lp, (_px, py, pz) in zip(f.loops, (top_g[nz_top][nx], top_g[k + 1][nx], top_g[k][nx])):
            lp[uv_layer].uv = (pz / uv_tile, py / uv_tile)

    # Back wall (-Z outward) in 20 clean vertical strips
    for i in range(nx):
        v_bl, v_br = back_bot_v[i + 1], back_bot_v[i]
        v_tr, v_tl = top_v[nz_top][i], top_v[nz_top][i + 1]
        p_bl, p_br = back_bot_g[i + 1], back_bot_g[i]
        p_tr, p_tl = top_g[nz_top][i], top_g[nz_top][i + 1]
        f = bm.faces.new((v_bl, v_br, v_tr, v_tl))
        f.material_index = 0
        for lp, (px, py, _pz) in zip(f.loops, (p_bl, p_br, p_tr, p_tl)):
            lp[uv_layer].uv = (px / uv_tile, py / uv_tile)

    # Sealed flat bottom base at Y = 0.00 m (-Y outward) so cliff never shows gaps on mountain slopes!
    for i in range(nx):
        f = bm.faces.new((back_bot_v[i], back_bot_v[i + 1], front_v[0][i + 1], front_v[0][i]))
        f.material_index = 0
        for lp, (px, _py, pz) in zip(f.loops, (back_bot_g[i], back_bot_g[i + 1], front_g[0][i + 1], front_g[0][i])):
            lp[uv_layer].uv = (px / uv_tile, pz / uv_tile)

    # Add 3 sculptural jutting wet basalt stepped block outcrops along the front toe & mid brow
    # Tapered organically at ends & stepped horizontally so zero boxy edges!
    outcrop_specs = [
        # (cx, y0, y1, z_back_o, z_front_o, half_w, seed)
        (-5.8, 0.00, 4.8, -0.35, 2.72, 3.1, 1.1),
        (+3.4, 0.00, 5.6, -0.35, 2.95, 3.5, 2.7),
        (-1.0, 6.20, 10.8, -0.25, 2.98, 3.8, 4.3),
    ]
    for (ocx, oy0, oy1, ozb, ozf, ohw, osd) in outcrop_specs:
        onx, ony = 6, 4
        ov_grid, og_grid = [], []
        for jj in range(ony + 1):
            ty = jj / float(ony)
            r_v, r_g = [], []
            for ii in range(onx + 1):
                tx = -1.0 + 2.0 * (ii / float(onx))
                # Taper width subtly with height so outcrops look like natural geological basalt buttresses
                w_tap = 1.0 - 0.16 * ty
                gx = max(-9.8, min(9.8, ocx + tx * ohw * w_tap))
                gy = oy0 + ty * (oy1 - oy0)
                arch = max(0.0, 1.0 - tx * tx) ** 0.72
                step_j = 0.26 * math.sin(gy * 2.0 + osd) + 0.18 * math.cos(gx * 1.3 - osd)
                bulge = 0.74 + 0.26 * math.sin(ty * math.pi * 0.85 + 0.15)
                gz = ozb + (ozf - ozb) * arch * bulge + step_j * arch
                if ii == 0 or ii == onx:
                    gz = ozb
                gz = min(3.00, gz)
                r_v.append(bm.verts.new(tku.g2b(gx, gy, gz)))
                r_g.append((gx, gy, gz))
            ov_grid.append(r_v)
            og_grid.append(r_g)
        for jj in range(ony):
            for ii in range(onx):
                f = bm.faces.new((ov_grid[jj][ii], ov_grid[jj][ii + 1], ov_grid[jj + 1][ii + 1], ov_grid[jj + 1][ii]))
                f.material_index = 0
                for lp, (px, py, _pz) in zip(f.loops, (og_grid[jj][ii], og_grid[jj][ii + 1], og_grid[jj + 1][ii + 1], og_grid[jj + 1][ii])):
                    lp[uv_layer].uv = (px / uv_tile, py / uv_tile)
        # Top cap & bottom cap of each basalt outcrop ledge
        top_b = [bm.verts.new(tku.g2b(og_grid[ony][ii][0], oy1, ozb)) for ii in range(onx + 1)]
        bot_b = [bm.verts.new(tku.g2b(og_grid[0][ii][0], oy0, ozb)) for ii in range(onx + 1)]
        for ii in range(onx):
            ft = bm.faces.new((ov_grid[ony][ii], ov_grid[ony][ii + 1], top_b[ii + 1], top_b[ii]))
            ft.material_index = 0
            for lp, (px, _py, pz) in zip(ft.loops, (og_grid[ony][ii], og_grid[ony][ii + 1], (og_grid[ony][ii + 1][0], oy1, ozb), (og_grid[ony][ii][0], oy1, ozb))):
                lp[uv_layer].uv = (px / uv_tile, pz / uv_tile)
            fb = bm.faces.new((bot_b[ii], bot_b[ii + 1], ov_grid[0][ii + 1], ov_grid[0][ii]))
            fb.material_index = 0
            for lp, (px, _py, pz) in zip(fb.loops, ((og_grid[0][ii][0], oy0, ozb), (og_grid[0][ii + 1][0], oy0, ozb), og_grid[0][ii + 1], og_grid[0][ii])):
                lp[uv_layer].uv = (px / uv_tile, pz / uv_tile)

    # Guarantee exact flush ground_y = 0.000 m and exact 20.0 x 7.5 x 15.0 m bounds
    for v in bm.verts:
        if v.co.z < 0.005:
            v.co.z = 0.0

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    obj = bm_to_object("Kit_VN_BaoLoc_WetBasaltCliff", bm, [m_basalt], smooth=True)
    apply_smooth_rock_normals(obj, smooth_angle_deg=48.0, area_pow=1.4)
    ao = _bake_basalt_cliff_ao(obj, dirt_height_m=2.50, dirt_min=0.48, ao_dist_m=5.5)

    out_path = os.path.join(BUILDINGS_DIR, "kit_vn_baoloc_wet_basalt_cliff.glb")
    res = tku.export_toe3_glb([obj], out_path, tex_uri_map=TEX_URI_MAP_S23)
    patch_glb_materials(
        out_path,
        {
            "mat_baoloc_basalt_boulder_cliff": {
                "baseColorFactor": [0.80, 0.80, 0.79, 1.0],
                "roughnessFactor": 0.68,
                "metallicFactor": 0.0,
                "normalScale": 0.55,
            },
        },
    )
    res["bytes"] = os.path.getsize(out_path)
    res["ao"] = ao
    assert 900 <= res["tris"] <= 1450, f"wet_basalt_cliff tris={res['tris']} outside [900..1450]"
    assert -0.02 <= res["aabb"]["y"][0] <= 0.02, f"wet_basalt_cliff minY={res['aabb']['y'][0]}"
    assert res["color_0_luma"]["span"] >= 0.08 and res["color_0_luma"]["min"] <= 0.82
    print(f"  [BASALT_CLIFF] tris={res['tris']} (900..1450) | AABB={res['aabb']} | AO={ao}")
    return res


# ===========================================================================
# 2. buildings/kit_vn_pass_concrete_buttress_wall.glb
#    (650..1,050 tris, 18.0 m W x 3.8 m D x 11.0 m H, min_y = 0.000 m)
# ===========================================================================
def _add_tapered_buttress_pier_g(
    bm, cx: float, w_m: float, y0: float, y1: float, z_back: float, z_bot_front: float, z_top_front: float,
    uv_front, uv_side, mat_idx: int,
):
    """Watertight sloped trapezoidal reinforced-concrete retaining buttress pier."""
    hw = w_m * 0.5
    x0, x1 = cx - hw, cx + hw
    # Front sloped face (+Z/+Y)
    add_quad_g(bm, (x0, y0, z_bot_front), (x1, y0, z_bot_front), (x1, y1, z_top_front), (x0, y1, z_top_front), uv_front, mat_idx)
    # Right sloped trapezoidal flank (+X)
    add_quad_g(bm, (x1, y0, z_bot_front), (x1, y0, z_back), (x1, y1, z_back), (x1, y1, z_top_front), uv_side, mat_idx)
    # Left sloped trapezoidal flank (-X)
    add_quad_g(bm, (x0, y0, z_back), (x0, y0, z_bot_front), (x0, y1, z_top_front), (x0, y1, z_back), uv_side, mat_idx)
    # Top cap (+Y)
    add_quad_g(bm, (x0, y1, z_top_front), (x1, y1, z_top_front), (x1, y1, z_back), (x0, y1, z_back), uv_side, mat_idx)
    # Bottom seal at Y=0 (-Y)
    add_quad_g(bm, (x0, y0, z_back), (x1, y0, z_back), (x1, y0, z_bot_front), (x0, y0, z_bot_front), uv_side, mat_idx)


def build_02_pass_concrete_buttress_wall() -> dict:
    tku.clear_blender_scene()

    m_conc = tku.make_external_pbr_mat(
        "mat_pass_concrete_buttress_wall",
        albedo_path="vn_baoloc_pass_signs_albedo.jpg",
        roughness=0.86,
        metallic=0.0,
    )
    m_drain = make_untextured_mat("mat_pass_buttress_drain_pvc", (0.14, 0.15, 0.16), roughness=0.76, metallic=0.05)
    mats = [m_conc, m_drain]
    M_CONC, M_DRN = 0, 1

    bm = bmesh.new()

    # Exact Dimensions: 18.0 m W (X in [-9.0..+9.0]), 3.8 m D (Z in [-2.20..+1.60]), 11.0 m H (Y in [0.00..11.00])
    # 1. Heavy Battered Concrete Back Retaining Wall (X in [-9.0..+9.0], Z in [-2.20..-0.55], Y in [0.00..10.32 m])
    #    Subdivided into 3 bays x 3 tiers so concrete formwork panels NEVER stretch!
    tier_ys = [(0.00, 3.60, UV_CONC_BUTTRESS), (3.60, 7.10, UV_CONC_CLEAN), (7.10, 10.32, UV_CONC_CLEAN)]
    bay_xs = [(-9.00, -3.00), (-3.00, +3.00), (+3.00, +9.00)]
    for ti, (ya, yb, uv_t) in enumerate(tier_ys):
        for bi, (xa, xb) in enumerate(bay_xs):
            add_box_g(
                bm, (0.5 * (xa + xb), 0.5 * (ya + yb), -1.375), (xb - xa, yb - ya, 1.65),
                uv_t, mat_idx=M_CONC,
                uv_back=uv_t, uv_side=uv_t, uv_top=UV_CONC_CLEAN, uv_bottom=UV_CONC_CLEAN,
                skip_left=(bi > 0), skip_right=(bi < 2),
                skip_top=(ti < 2), skip_bottom=(ti > 0),
            )

    # 2. 4 Deep Vertical Tapered Concrete Piers / Buttresses (X = -8.25, -2.75, +2.75, +8.25 m)
    pier_xs = (-8.25, -2.75, +2.75, +8.25)
    for px in pier_xs:
        # Grounded stepped concrete buttress footing collar (Y = 0.00..1.25 m, Z = -0.55..+1.60 m -> full 3.80 m D!)
        add_box_g(
            bm, (px, 0.625, +0.525), (1.48, 1.25, 2.15),
            UV_CONC_BUTTRESS, mat_idx=M_CONC, uv_side=UV_CONC_BUTTRESS, uv_top=UV_CONC_CLEAN,
            skip_back=True, skip_bottom=False,
        )
        # Main vertical tapered buttress shaft (Y = 1.25..9.88 m, Z_front tapers +1.42 m -> +0.52 m)
        _add_tapered_buttress_pier_g(
            bm, cx=px, w_m=1.22, y0=1.25, y1=9.88,
            z_back=-0.55, z_bot_front=+1.42, z_top_front=+0.52,
            uv_front=UV_CONC_CLEAN, uv_side=UV_CONC_BUTTRESS, mat_idx=M_CONC,
        )
        # Projecting stepped concrete corbel capital supporting the coping beam (Y = 9.88..10.32 m)
        add_box_g(
            bm, (px, 10.10, +0.08), (1.42, 0.44, 1.26),
            UV_CONC_CLEAN, mat_idx=M_CONC, skip_back=True,
        )

    # 3. 3 Recessed Concrete Arch Bays & Mid-Height Tie Beams spanning between the 4 piers
    bay_centers = (-5.50, 0.00, +5.50)
    arch_span = 4.28  # clear width between 1.22m piers at 5.50m spacing!
    for bcx in bay_centers:
        # Lower concrete drainage apron curb ledge at Y = 0.00..0.72 m
        add_box_g(
            bm, (bcx, 0.36, -0.05), (arch_span, 0.72, 1.00),
            UV_CONC_BUTTRESS, mat_idx=M_CONC, uv_top=UV_CONC_CLEAN, skip_back=True, skip_bottom=False,
        )
        # Mid-height reinforced concrete horizontal tie beam (Y = 4.20..4.82 m, proud to Z = +0.28 m)
        add_box_g(
            bm, (bcx, 4.51, -0.14), (arch_span, 0.62, 0.82),
            UV_CONC_CLEAN, mat_idx=M_CONC, skip_back=True,
        )
        # 7-segment recessed segmental concrete arch spandrel crowning each bay (Y = 7.45..10.32 m, Z = -0.55..+0.36 m)
        n_arc = 7
        y_arch_top = 10.32
        y_spring = 7.65
        arch_rise = 1.65
        z_arch_f = +0.36
        z_arch_b = -0.55
        for ai in range(n_arc):
            t0 = -1.0 + 2.0 * (ai / float(n_arc))
            t1 = -1.0 + 2.0 * ((ai + 1) / float(n_arc))
            ax0 = bcx + t0 * (arch_span * 0.5)
            ax1 = bcx + t1 * (arch_span * 0.5)
            ay0 = y_spring + arch_rise * (1.0 - t0 * t0)
            ay1 = y_spring + arch_rise * (1.0 - t1 * t1)
            # Front spandrel face (+Z)
            add_quad_g(bm, (ax0, ay0, z_arch_f), (ax1, ay1, z_arch_f), (ax1, y_arch_top, z_arch_f), (ax0, y_arch_top, z_arch_f), UV_CONC_CLEAN, M_CONC)
            # Deep underside arch intrados soffit facing down into bay!
            add_quad_g(bm, (ax0, ay0, z_arch_b), (ax1, ay1, z_arch_b), (ax1, ay1, z_arch_f), (ax0, ay0, z_arch_f), UV_CONC_CLEAN, M_CONC)

        # 2 rows x 3 weep-drain pipe openings per bay = 18 weep drains total!
        for wy in (2.35, 6.15):
            for dx_w in (-1.28, 0.0, +1.28):
                # Short 8-sided PVC pipe collar protruding out of wall + dark recessed interior disc
                add_cyl_g(
                    bm, (bcx + dx_w, wy, -0.44), r_bot=0.11, r_top=0.11, height=0.28,
                    axis_g="Z", segs=8, mat_idx=M_DRN, uv_box=(0.0, 0.0, 1.0, 1.0),
                    cap_bot=False, cap_top=True,
                )

    # 4. Beveled Heavy Horizontal Concrete Coping Cap Beam crowning entire wall (Y = 10.32..11.00 m)
    add_tiled_box_x(
        bm, (0.0, 10.66, -0.78), (18.00, 0.68, 2.84),
        n_bays_x=3, uv_front=UV_CONC_CLEAN, mat_idx=M_CONC,
        uv_back=UV_CONC_CLEAN, uv_side=UV_CONC_CLEAN, uv_top=UV_CONC_CLEAN,
        skip_top=False, skip_bottom=False,
    )

    for v in bm.verts:
        if v.co.z < 0.005:
            v.co.z = 0.0

    bm.normal_update()
    obj = bm_to_object("Kit_VN_Pass_ConcreteButtressWall", bm, mats, smooth=False)
    bev = tku.apply_bevel_weighted_normals(
        obj, width_m=0.032, angle_limit_deg=35.0,
        only_materials={"mat_pass_concrete_buttress_wall"},
        min_edge_len_m=0.45, max_edge_count=56,
    )
    ao = tku.bake_vertex_ao_and_dirt(
        obj, dirt_height_m=2.10, dirt_min=0.50, ao_samples=16, ao_dist_m=3.20, ao_strength=0.48,
        ground_dirt_tint=(0.90, 0.92, 0.82),
    )

    out_path = os.path.join(BUILDINGS_DIR, "kit_vn_pass_concrete_buttress_wall.glb")
    res = tku.export_toe3_glb([obj], out_path, tex_uri_map=TEX_URI_MAP_S23)
    patch_glb_materials(
        out_path,
        {
            "mat_pass_concrete_buttress_wall": {
                "baseColorFactor": [0.82, 0.82, 0.80, 1.0],
                "roughnessFactor": 0.86,
                "metallicFactor": 0.0,
            },
            "mat_pass_buttress_drain_pvc": {
                "baseColorFactor": [0.14, 0.15, 0.16, 1.0],
                "roughnessFactor": 0.76,
                "metallicFactor": 0.05,
            },
        },
    )
    res["bytes"] = os.path.getsize(out_path)
    res["bevel"] = bev
    res["ao"] = ao
    assert 650 <= res["tris"] <= 1050, f"concrete_buttress_wall tris={res['tris']} outside [650..1050]"
    assert -0.02 <= res["aabb"]["y"][0] <= 0.02, f"concrete_buttress_wall minY={res['aabb']['y'][0]}"
    assert res["color_0_luma"]["span"] >= 0.08 and res["color_0_luma"]["min"] <= 0.82
    print(f"  [BUTTRESS_WL]  tris={res['tris']} (650..1050) | AABB={res['aabb']} | bev={bev} | AO={ao}")
    return res


# ===========================================================================
# 3. foliage/tree_vn_baoloc_rainforest_giant.glb
#    (700..1,150 tris, ~12.2 m W x 12.2 m D x 18.0 m H, min_y = 0.000 m, MASK)
# ===========================================================================
def _apply_canopy_normals(obj, crown_centers_g: list, face_crown_idx: list, upward_bias: float = 0.56) -> None:
    """Smooth outward + upward crown normals (strictly Blender Z >= 0.20) for vn_foliage_mobile.gdshader."""
    mesh = obj.data
    mesh.polygons.foreach_set("use_smooth", [True] * len(mesh.polygons))
    mesh.update()
    centers_b = [tku.g2b(*c) for c in crown_centers_g]
    up_v = Vector((0.0, 0.0, float(upward_bias)))
    loop_nrms = [(0.0, 0.0, 1.0)] * len(mesh.loops)
    for poly in mesh.polygons:
        cb = centers_b[face_crown_idx[poly.index]]
        pn = poly.normal.normalized() if poly.normal.length > 1e-6 else Vector((0.0, 0.0, 1.0))
        if pn.z < 0.0:
            pn = -pn
        for li in poly.loop_indices:
            vco = mesh.vertices[mesh.loops[li].vertex_index].co
            d = vco - cb
            rv = d.normalized() if d.length > 1e-5 else Vector((0.0, 0.0, 1.0))
            cn = (rv + up_v).normalized()
            fn = (pn * 0.26 + cn * 0.74).normalized()
            if fn.z < 0.20:
                fn = Vector((fn.x, fn.y, 0.20)).normalized()
            loop_nrms[li] = (fn.x, fn.y, fn.z)
    mesh.normals_split_custom_set(loop_nrms)
    mesh.update()


def _inject_rainforest_giant_ao(glb_path: str, crown_center_g=(0.0, 13.0, 0.0), crown_rad_xz=6.2, h_top=18.0) -> dict:
    """Write lossless FLOAT VEC4 COLOR_0 inner-core & height Vertex AO ([0.34..1.00], span >= 0.60)."""
    gltf, bin_data = load_glb(glb_path)
    mats = gltf.get("materials", [])
    c_min, c_max = 9.0, -9.0
    cx, cy, cz = crown_center_g

    for mesh in gltf.get("meshes", []):
        for prim in mesh.get("primitives", []):
            mi = prim.get("material", -1)
            is_mask = (0 <= mi < len(mats)) and (mats[mi].get("alphaMode") == "MASK")
            pts = read_acc_vec3(gltf, bin_data, prim["attributes"]["POSITION"])
            cols = []
            if is_mask:
                for (px, py, pz) in pts:
                    r_norm = math.sqrt(((px - cx) / crown_rad_xz) ** 2 + ((py - cy) / 4.8) ** 2 + ((pz - cz) / crown_rad_xz) ** 2)
                    rn = max(0.0, min(1.0, r_norm))
                    hn = max(0.0, min(1.0, (py - 8.2) / max(2.0, h_top - 8.2)))
                    score = max(0.0, min(1.0, 0.44 * rn + 0.56 * hn))
                    ao = 0.34 + 0.66 * (score ** 0.92)
                    c_min = min(c_min, ao)
                    c_max = max(c_max, ao)
                    cols.append((ao * 0.96, ao * 1.00, ao * 0.92, 1.0))
            else:
                for (_, py, _) in pts:
                    ht = max(0.0, min(1.0, py / 13.5))
                    # Dark mossy buttress foot (0.36) -> mid sunlit trunk (0.78) -> shaded crown fork (0.48)
                    ao = 0.36 + 0.42 * math.sin(ht * math.pi * 0.85)
                    c_min = min(c_min, ao)
                    c_max = max(c_max, ao)
                    cols.append((ao * 0.95, ao * 0.98, ao * 0.90, 1.0))

            raw = b"".join(struct.pack("<ffff", *c) for c in cols)
            bv = append_bv(gltf, bin_data, raw, target=34962)
            acc = append_acc(gltf, bv, 5126, len(cols), "VEC4")
            prim["attributes"]["COLOR_0"] = acc

    save_glb(glb_path, gltf, bin_data)
    return {"min": round(c_min, 3), "max": round(c_max, 3), "span": round(c_max - c_min, 3)}


def build_03_baoloc_rainforest_giant() -> dict:
    tku.clear_blender_scene()

    m_bark = tku.make_external_pbr_mat(
        "mat_baoloc_mossy_bark",
        albedo_path="vn_baoloc_mossy_bark_albedo.jpg",
        normal_path="vn_baoloc_mossy_bark_normal.png",
        roughness=0.88,
        metallic=0.0,
        double_sided=False,
        normal_strength=0.55,
    )
    m_canopy = tku.make_external_pbr_mat(
        "mat_baoloc_rainforest_canopy",
        albedo_path="vn_foliage_atlas_rgba.png",
        roughness=0.82,
        metallic=0.0,
        alpha_mask=True,
        double_sided=True,
    )

    bm_trunk = bmesh.new()
    bm_canopy = bmesh.new()

    # 1. Gnarled Towering Old-Growth Trunk (Y = 0.00..13.2 m, 7-sided x 5 segs = 70 tris)
    trunk_pts = [
        (0.00,  0.00,  0.00),
        (0.14,  2.80, -0.08),
        (0.26,  6.10,  0.12),
        (0.06,  9.60,  0.20),
        (-0.12, 12.20, 0.05),
        (-0.08, 13.60, -0.06),
    ]
    trunk_rad = [0.68, 0.52, 0.44, 0.36, 0.25, 0.16]
    add_tapered_tube_g(bm_trunk, trunk_pts, trunk_rad, segs=7, uv_box=(0.0, 0.0, 1.0, 1.0), mat_idx=0, cap_bot=False, cap_top=True, v_tiles=5.0)

    # 2. 5 Sculpted Rainforest Buttress Plank Roots flaring out at Y = 0.00..2.85 m (~5 x 14 = 70 tris)
    for bi in range(5):
        ang = (2.0 * math.pi * bi / 5.0) + 0.28
        ca, sa = math.cos(ang), math.sin(ang)
        r_pts = [
            (ca * 1.48, 0.00, sa * 1.48),
            (ca * 0.92, 0.95, sa * 0.92),
            (ca * 0.48, 2.25, sa * 0.48),
            (ca * 0.22, 3.05, sa * 0.22),
        ]
        add_tapered_tube_g(bm_trunk, r_pts, [0.30, 0.26, 0.18, 0.11], segs=4, uv_box=(0.0, 0.0, 1.0, 1.0), mat_idx=0, cap_bot=False, cap_top=False, v_tiles=2.0)

    # 3. 5 Spreading Primary Upper Boughs forking widely into multi-tier umbrella sub-crowns (~120 tris)
    bough_specs = [
        (0.06,  8.80,  0.18,  0.18, 4.9, 12.6),
        (0.02,  9.50,  0.15,  1.42, 5.2, 13.5),
        (-0.04, 10.10, 0.10,  2.66, 4.8, 13.0),
        (-0.10, 10.80, 0.06,  3.94, 5.1, 14.1),
        (-0.08, 11.40, 0.02,  5.18, 4.5, 13.7),
    ]
    crown_centers_g = [(0.0, 15.6, 0.0)]
    bough_tips = []
    for (bx, by, bz, bang, blen, btop) in bough_specs:
        ca, sa = math.cos(bang), math.sin(bang)
        p0 = (bx, by, bz)
        p1 = (bx + ca * blen * 0.45, by + (btop - by) * 0.45, bz + sa * blen * 0.45)
        p2 = (bx + ca * blen * 0.84, by + (btop - by) * 0.85, bz + sa * blen * 0.84)
        p3 = (bx + ca * blen, btop, bz + sa * blen)
        add_tapered_tube_g(bm_trunk, [p0, p1, p2, p3], [0.24, 0.18, 0.13, 0.08], segs=4, uv_box=(0.0, 0.0, 1.0, 1.0), mat_idx=0, cap_bot=False, cap_top=True, v_tiles=2.5)
        crown_centers_g.append((p3[0], p3[1] + 0.85, p3[2]))
        bough_tips.append((p3[0], p3[1] + 0.85, p3[2]))

    # 4. Multi-Tier Spreading Umbrella Rainforest Canopy (118 tight octagonal cards x 6 tris = 708 tris!)
    #    Built as 5 distinct spreading outer bough umbrella lobes + 1 elevated emergent summit umbrella
    #    so the silhouette is a genuine multi-tiered emergent rainforest giant (NOT a round mushroom ball!).
    face_crown_idx = []

    def _add_card(cx, cy, cz, sw, sh, yaw_deg, tilt_up_deg, roll_deg, uv_rect, ci):
        yr = math.radians(yaw_deg)
        tr = math.radians(tilt_up_deg)
        n_dir = Vector((math.cos(yr) * math.cos(tr), math.sin(tr), math.sin(yr) * math.cos(tr))).normalized()
        base_up = Vector((0.0, 1.0, 0.0)) if abs(n_dir.y) < 0.92 else Vector((0.0, 0.0, 1.0))
        r0 = base_up.cross(n_dir).normalized()
        u0 = n_dir.cross(r0).normalized()
        rr = math.radians(roll_deg)
        up_dir = (u0 * math.cos(rr) + r0 * math.sin(rr)).normalized()
        faces = tku.bm_add_tight_leaf_card_g(
            bm_canopy,
            center_g=(cx, cy, cz),
            size_w=sw, size_h=sh,
            normal_dir_g=(n_dir.x, n_dir.y, n_dir.z),
            up_dir_g=(up_dir.x, up_dir.y, up_dir.z),
            uv_rect=uv_rect, mat_idx=0, corner_cut=0.31,
        )
        for _ in faces:
            face_crown_idx.append(ci)

    # A. 5 Distinct Spreading Bough Sub-Crown Umbrella Lobes (5 x 16 = 80 cards!)
    for bi, (tx, ty, tz) in enumerate(bough_tips):
        for k in range(16):
            az = (2.0 * math.pi * k / 16.0) + bi * 0.72
            ring = k % 3
            if ring == 0:
                rad, dy, sw, sh, tilt = 2.05, -0.35, 3.35, 2.75, 16.0
            elif ring == 1:
                rad, dy, sw, sh, tilt = 1.40, +0.55, 3.45, 2.85, 28.0
            else:
                rad, dy, sw, sh, tilt = 0.65, +1.25, 3.20, 2.65, 42.0
            px = tx + math.cos(az) * rad
            pz = tz + math.sin(az) * rad
            py = ty + dy + 0.28 * math.sin(k * 2.1 + bi)
            uv_p = UV_FOL_FEATHERY if ((k + bi) % 4 == 0) else UV_FOL_BROADLEAF
            _add_card(
                px, py, pz, sw=sw, sh=sh,
                yaw_deg=math.degrees(az) + (28.0 if k % 2 == 0 else -28.0),
                tilt_up_deg=tilt, roll_deg=((k + bi) % 5 - 2) * 9.0,
                uv_rect=uv_p, ci=bi + 1,
            )

    # B. Elevated Central Emergent Umbrella Crown Tier peaking at Y = 18.0 m (38 cards!)
    for k in range(38):
        az = (2.0 * math.pi * k / 38.0) + 0.35
        tier = k % 3
        if tier == 0:
            rad, py, sw, sh, tilt = 3.20, 15.10, 3.80, 3.05, 18.0
        elif tier == 1:
            rad, py, sw, sh, tilt = 2.15, 16.15, 3.60, 2.95, 32.0
        else:
            rad, py, sw, sh, tilt = 0.95, 17.05, 3.35, 2.75, 46.0
        px = math.cos(az) * rad + 0.25 * math.sin(k * 1.9)
        pz = math.sin(az) * rad + 0.25 * math.cos(k * 1.7)
        py += 0.35 * math.sin(k * 2.3)
        uv_p = UV_FOL_FEATHERY if (k % 5 == 0) else UV_FOL_BROADLEAF
        _add_card(
            px, py, pz, sw=sw, sh=sh,
            yaw_deg=math.degrees(az) + (24.0 if k % 2 == 0 else -24.0),
            tilt_up_deg=tilt, roll_deg=(k % 5 - 2) * 10.0,
            uv_rect=uv_p, ci=0,
        )

    # Clamp strictly to grounded Y=0.00 m and clean 13.0 m wide x 18.0 m tall emergent silhouette
    for v in bm_trunk.verts:
        if v.co.z < 0.005:
            v.co.z = 0.0
    for v in bm_canopy.verts:
        v.co.x = max(-6.50, min(6.50, v.co.x))
        v.co.y = max(-6.50, min(6.50, v.co.y))
        v.co.z = max(8.20, min(18.00, v.co.z))

    trunk_obj = bm_to_object("Tree_VN_BaoLoc_Giant_Trunk", bm_trunk, [m_bark], smooth=True)
    canopy_obj = bm_to_object("Tree_VN_BaoLoc_Giant_Canopy", bm_canopy, [m_canopy], smooth=True)
    _apply_canopy_normals(canopy_obj, crown_centers_g, face_crown_idx, upward_bias=0.58)

    out_path = os.path.join(FOLIAGE_DIR, "tree_vn_baoloc_rainforest_giant.glb")
    res = tku.export_toe3_glb(
        [trunk_obj, canopy_obj],
        out_path,
        tex_uri_map=TEX_URI_MAP_S23,
        foliage_mats={"mat_baoloc_rainforest_canopy": 0.45},
    )
    patch_glb_materials(
        out_path,
        {
            "mat_baoloc_mossy_bark": {
                "baseColorFactor": [0.76, 0.78, 0.72, 1.0],
                "roughnessFactor": 0.88,
                "metallicFactor": 0.0,
                "normalScale": 0.55,
            },
            "mat_baoloc_rainforest_canopy": {
                "baseColorFactor": [0.74, 0.80, 0.70, 1.0],
                "roughnessFactor": 0.82,
                "metallicFactor": 0.0,
            },
        },
    )
    ao = _inject_rainforest_giant_ao(out_path, crown_center_g=(0.0, 13.0, 0.0), crown_rad_xz=6.2, h_top=18.0)
    res["bytes"] = os.path.getsize(out_path)
    res["color_0_luma"] = ao
    assert 700 <= res["tris"] <= 1150, f"rainforest_giant tris={res['tris']} outside [700..1150]"
    assert -0.02 <= res["aabb"]["y"][0] <= 0.02, f"rainforest_giant minY={res['aabb']['y'][0]}"
    assert ao["span"] >= 0.25, f"rainforest_giant AO span {ao['span']} < 0.25"
    print(f"  [GIANT_TREE]   tris={res['tris']} (700..1150) | AABB={res['aabb']} | COLOR_0={ao}")
    return res


# ===========================================================================
# 4. foliage/forest_vn_baoloc_ridge_massif.glb
#    (500..900 tris, 140.0 m W x 85.0 m D x 58.0 m H, min_y = 0.000 m, MASK)
# ===========================================================================
def _inject_ridge_massif_ao(glb_path: str, h_max: float = 58.0) -> dict:
    """Write lossless FLOAT VEC4 COLOR_0 ridge-to-valley AO ([0.35..0.98]) blending organically into mist."""
    gltf, bin_data = load_glb(glb_path)
    mats = gltf.get("materials", [])
    c_min, c_max = 9.0, -9.0

    for mesh in gltf.get("meshes", []):
        for prim in mesh.get("primitives", []):
            mi = prim.get("material", -1)
            is_mask = (0 <= mi < len(mats)) and (mats[mi].get("alphaMode") == "MASK")
            pts = read_acc_vec3(gltf, bin_data, prim["attributes"]["POSITION"])
            cols = []
            for (px, py, pz) in pts:
                ht = max(0.0, min(1.0, py / max(1.0, h_max)))
                # Natural sunlight-vs-shadow relief across ridge crest + valley foot mist darkening
                slope_relief = 0.5 + 0.5 * math.sin(px * 0.055 + pz * 0.045 + 0.6)
                base_ao = 0.36 + 0.58 * (ht ** 0.78) + 0.06 * slope_relief * ht
                if is_mask:
                    ao = max(0.42, min(0.99, base_ao + 0.04))
                    # Cool misty valley green -> sunlit highland emerald crest
                    rc = ao * (0.86 + 0.11 * ht)
                    gc = ao * (0.96 + 0.04 * ht)
                    bc = ao * (0.92 - 0.04 * ht)
                else:
                    ao = max(0.35, min(0.94, base_ao))
                    rc = ao * (0.84 + 0.12 * ht)
                    gc = ao * (0.96 + 0.04 * ht)
                    bc = ao * (0.90 - 0.05 * ht)
                lv = 0.2126 * rc + 0.7152 * gc + 0.0722 * bc
                c_min = min(c_min, lv)
                c_max = max(c_max, lv)
                cols.append((rc, gc, bc, 1.0))

            raw = b"".join(struct.pack("<ffff", *c) for c in cols)
            bv = append_bv(gltf, bin_data, raw, target=34962)
            acc = append_acc(gltf, bv, 5126, len(cols), "VEC4")
            prim["attributes"]["COLOR_0"] = acc

    save_glb(glb_path, gltf, bin_data)
    return {"min": round(c_min, 3), "max": round(c_max, 3), "span": round(c_max - c_min, 3)}


def build_04_baoloc_ridge_massif() -> dict:
    tku.clear_blender_scene()

    # Material 1: Opaque forested mountain ridge core (deep mossy emerald-tinted textured slopes -> 0 sky-leak holes!)
    m_slope = tku.make_external_pbr_mat(
        "mat_baoloc_ridge_forest_slope",
        albedo_path="vn_baoloc_basalt_cliff_albedo.jpg",
        roughness=0.92,
        metallic=0.0,
        double_sided=False,
    )
    # Material 2: Layered feathered rainforest canopy tree-crest cards (alphaMode=MASK, doubleSided=true)
    m_canopy = tku.make_external_pbr_mat(
        "mat_baoloc_ridge_canopy_mask",
        albedo_path="vn_foliage_atlas_rgba.png",
        roughness=0.86,
        metallic=0.0,
        alpha_mask=True,
        double_sided=True,
    )

    bm_core = bmesh.new()
    bm_canopy = bmesh.new()
    uv_core = bm_core.loops.layers.uv.verify()

    # Exact footprint: 140.0 m W (X in [-70..+70]), 85.0 m D (Z in [-42.5..+42.5]), 58.0 m H (Y in [0.0..58.0])
    # Built on an organic elliptical mountain footprint (radial concentric rings -> ZERO rectangular skirt corners!)
    w_half = 70.0
    d_half = 42.5
    n_ang = 24
    n_rad = 6  # center fan (24 tris) + 5 concentric rings x 24 x 2 (240 tris) = 264 tris for organic mountain core!

    peaks = [
        (-10.0, -3.5, 49.5, 36.0, 23.0),   # Dominant central forested Bao Loc peak
        (+34.0, +4.0, 41.5, 29.0, 20.5),   # Eastern shoulder peak
        (-44.0, +5.5, 35.0, 25.0, 19.0),   # Western ridge spur
        (+12.0, -14.0, 32.0, 24.0, 17.0),  # Rear secondary saddle crest
        (-24.0, +16.0, 26.0, 22.0, 16.0),  # Front-west forested foothill buttress
        (+26.0, +18.0, 24.0, 21.0, 15.5),  # Front-east forested foothill buttress
    ]

    def _ridge_h(gx: float, gz: float, r_frac: float = None) -> float:
        if r_frac is None:
            r_frac = math.hypot(gx / w_half, gz / d_half)
        if r_frac >= 0.999:
            return 0.0
        env = math.cos(min(1.0, r_frac) * math.pi * 0.5) ** 0.72
        h_sum = 0.0
        for (px, pz, ph, rx, rz) in peaks:
            d2 = ((gx - px) / rx) ** 2 + ((gz - pz) / rz) ** 2
            h_sum = max(h_sum, ph * math.exp(-d2 * 1.12))
        gully = 3.2 * math.sin(gx * 0.085 + gz * 0.06) + 2.1 * math.cos(gx * 0.14 - gz * 0.11)
        return max(0.0, min(51.5, (h_sum + gully) * env))

    # Center vertex + n_rad concentric organic elliptical rings
    c_y = _ridge_h(0.0, 0.0, 0.0)
    v_center = bm_core.verts.new(tku.g2b(0.0, c_y, 0.0))
    rings_v, rings_g = [], []
    for ri in range(1, n_rad + 1):
        rf = ri / float(n_rad)
        rv, rg = [], []
        for ai in range(n_ang):
            ang = 2.0 * math.pi * ai / float(n_ang)
            # Subtle organic mountain foot-spur outline modulation (still spans full 140x85m!)
            spur = 0.92 + 0.08 * math.cos(ang * 3.0 + 0.4)
            if abs(math.cos(ang)) > 0.96 or abs(math.sin(ang)) > 0.96:
                spur = 1.0  # preserve exact 140.0m x 85.0m cardinal span!
            gx = math.cos(ang) * w_half * rf * spur
            gz = math.sin(ang) * d_half * rf * spur
            gy = 0.0 if ri == n_rad else _ridge_h(gx, gz, rf)
            rv.append(bm_core.verts.new(tku.g2b(gx, gy, gz)))
            rg.append((gx, gy, gz))
        rings_v.append(rv)
        rings_g.append(rg)

    # Center fan (CCW from +Y above)
    for ai in range(n_ang):
        an = (ai + 1) % n_ang
        f = bm_core.faces.new((v_center, rings_v[0][an], rings_v[0][ai]))
        f.material_index = 0
        for lp, (px, _py, pz) in zip(f.loops, ((0.0, c_y, 0.0), rings_g[0][an], rings_g[0][ai])):
            lp[uv_core].uv = (px / 22.0, pz / 22.0)

    # Concentric slope rings (CCW from +Y above)
    for ri in range(n_rad - 1):
        for ai in range(n_ang):
            an = (ai + 1) % n_ang
            f = bm_core.faces.new((rings_v[ri][ai], rings_v[ri][an], rings_v[ri + 1][an], rings_v[ri + 1][ai]))
            f.material_index = 0
            for lp, (px, _py, pz) in zip(f.loops, (rings_g[ri][ai], rings_g[ri][an], rings_g[ri + 1][an], rings_g[ri + 1][ai])):
                lp[uv_core].uv = (px / 22.0, pz / 22.0)

    # Layer 76 large organic rainforest canopy crest, slope & perimeter skirt cards (76 x 6 = 456 tris!)
    # Total tris = 264 + 456 = 720 tris (right in the middle of 500..900!)
    crown_centers_g = [(0.0, 26.0, 0.0)]
    face_crown_idx = []

    def _add_massif_card(cx, cy, cz, sw, sh, yaw_deg, tilt_up_deg, roll_deg, uv_rect):
        yr = math.radians(yaw_deg)
        tr = math.radians(tilt_up_deg)
        n_dir = Vector((math.cos(yr) * math.cos(tr), math.sin(tr), math.sin(yr) * math.cos(tr))).normalized()
        base_up = Vector((0.0, 1.0, 0.0)) if abs(n_dir.y) < 0.92 else Vector((0.0, 0.0, 1.0))
        r0 = base_up.cross(n_dir).normalized()
        u0 = n_dir.cross(r0).normalized()
        rr = math.radians(roll_deg)
        up_dir = (u0 * math.cos(rr) + r0 * math.sin(rr)).normalized()
        faces = tku.bm_add_tight_leaf_card_g(
            bm_canopy,
            center_g=(cx, cy, cz),
            size_w=sw, size_h=sh,
            normal_dir_g=(n_dir.x, n_dir.y, n_dir.z),
            up_dir_g=(up_dir.x, up_dir.y, up_dir.z),
            uv_rect=uv_rect, mat_idx=0, corner_cut=0.31,
        )
        for _ in faces:
            face_crown_idx.append(0)

    # A. 24 Summit & Crestline Tree-Clad Silhouette Cards crowning the massif up to Y = 58.0 m!
    for k in range(24):
        fx = -56.0 + (112.0 * k / 23.0)
        fz = 4.0 * math.sin(k * 0.72) - 2.0
        base_h = _ridge_h(fx, fz)
        sw = 22.0 + 4.5 * math.sin(k * 1.4)
        sh = 17.5 + 3.5 * math.cos(k * 1.9)
        cy = base_h + sh * 0.28
        if abs(fx + 10.0) < 9.0:
            cy = max(cy, 49.0)
        uv_p = UV_FOL_BROADLEAF if (k % 2 == 0) else UV_FOL_FEATHERY
        _add_massif_card(
            fx, cy, fz, sw=sw, sh=sh,
            yaw_deg=90.0 + (22.0 if k % 2 == 0 else -22.0),
            tilt_up_deg=20.0 + 10.0 * (k % 3),
            roll_deg=(k % 5 - 2) * 7.0,
            uv_rect=uv_p,
        )

    # B. 36 Mid-Slope Layered Forest Texture Cards distributed inside the organic oval slope
    for k in range(36):
        ring_f = 0.42 if (k < 16) else 0.72
        ang = (2.0 * math.pi * (k % (16 if k < 16 else 20)) / float(16 if k < 16 else 20)) + (0.25 if k >= 16 else 0.0)
        fx = math.cos(ang) * w_half * ring_f
        fz = math.sin(ang) * d_half * ring_f
        base_h = _ridge_h(fx, fz, ring_f)
        sw = 24.0 + 4.0 * math.cos(k * 1.3)
        sh = 16.5 + 3.0 * math.sin(k * 2.1)
        cy = max(sh * 0.36, base_h + sh * 0.20)
        uv_p = UV_FOL_FEATHERY if (k % 3 == 0) else UV_FOL_BROADLEAF
        _add_massif_card(
            fx, cy, fz, sw=sw, sh=sh,
            yaw_deg=math.degrees(ang) + (24.0 if k % 2 == 0 else -24.0),
            tilt_up_deg=24.0 + 10.0 * (k % 2),
            roll_deg=(k % 5 - 2) * 8.0,
            uv_rect=uv_p,
        )

    # C. 16 Low Foothill Perimeter Tree-Skirt Cards blending the organic oval foot smoothly into valley mist!
    for k in range(16):
        ang = (2.0 * math.pi * k / 16.0) + 0.19
        fx = math.cos(ang) * w_half * 0.88
        fz = math.sin(ang) * d_half * 0.88
        base_h = _ridge_h(fx, fz, 0.88)
        _add_massif_card(
            fx, max(6.8, base_h + 4.2), fz, sw=25.0, sh=14.5,
            yaw_deg=math.degrees(ang) + (18.0 if k % 2 == 0 else -18.0),
            tilt_up_deg=20.0, roll_deg=(k % 3 - 1) * 8.0,
            uv_rect=UV_FOL_BROADLEAF if (k % 2 == 0) else UV_FOL_FEATHERY,
        )

    # Clamp strictly to 140 m x 85 m x 58 m envelope with ground_y = 0.00 m
    for v in bm_core.verts:
        if v.co.z < 0.005:
            v.co.z = 0.0
    for v in bm_canopy.verts:
        v.co.x = max(-70.0, min(70.0, v.co.x))
        v.co.y = max(-42.5, min(42.5, v.co.y))
        v.co.z = max(0.50, min(58.00, v.co.z))

    core_obj = bm_to_object("Forest_VN_BaoLoc_Ridge_Core", bm_core, [m_slope], smooth=True)
    canopy_obj = bm_to_object("Forest_VN_BaoLoc_Ridge_Canopy", bm_canopy, [m_canopy], smooth=True)
    _apply_canopy_normals(canopy_obj, crown_centers_g, face_crown_idx, upward_bias=0.68)

    out_path = os.path.join(FOLIAGE_DIR, "forest_vn_baoloc_ridge_massif.glb")
    res = tku.export_toe3_glb(
        [core_obj, canopy_obj],
        out_path,
        tex_uri_map=TEX_URI_MAP_S23,
        foliage_mats={"mat_baoloc_ridge_canopy_mask": 0.45},
    )
    patch_glb_materials(
        out_path,
        {
            "mat_baoloc_ridge_forest_slope": {
                "baseColorFactor": [0.36, 0.50, 0.34, 1.0],
                "roughnessFactor": 0.92,
                "metallicFactor": 0.0,
            },
            "mat_baoloc_ridge_canopy_mask": {
                "baseColorFactor": [0.64, 0.74, 0.62, 1.0],
                "roughnessFactor": 0.86,
                "metallicFactor": 0.0,
            },
        },
    )
    ao = _inject_ridge_massif_ao(out_path, h_max=58.0)
    res["bytes"] = os.path.getsize(out_path)
    res["color_0_luma"] = ao
    assert 500 <= res["tris"] <= 900, f"ridge_massif tris={res['tris']} outside [500..900]"
    assert -0.02 <= res["aabb"]["y"][0] <= 0.02, f"ridge_massif minY={res['aabb']['y'][0]}"
    print(f"  [RIDGE_MASSIF] tris={res['tris']} (500..900) | AABB={res['aabb']} | COLOR_0={ao}")
    return res


# ===========================================================================
# 5. heroes/hero_baoloc_foot_gateway_gantry.glb
#    (1,000..1,650 tris, clear_W >= 15.2 m, clear_H >= 6.4 m, min_y = 0.000 m)
# ===========================================================================
def build_05_baoloc_foot_gateway_gantry() -> dict:
    tku.clear_blender_scene()

    # Sign material contains "qcvn" so SectorShaderBinder keeps Vietnamese sign lettering razor-sharp!
    m_signs = tku.make_external_pbr_mat(
        "mat_baoloc_qcvn_gateway_signs",
        albedo_path="vn_baoloc_pass_signs_albedo.jpg",
        roughness=0.46,
        metallic=0.06,
    )
    m_steel = tku.make_external_pbr_mat(
        "mat_baoloc_gateway_galv_steel",
        albedo_path="vn_baoloc_pass_signs_albedo.jpg",
        roughness=0.50,
        metallic=0.38,
    )
    m_conc = tku.make_external_pbr_mat(
        "mat_baoloc_gateway_concrete",
        albedo_path="vn_baoloc_pass_signs_albedo.jpg",
        roughness=0.86,
        metallic=0.0,
    )
    m_amber = make_untextured_mat(
        "mat_baoloc_amber_beacon",
        rgb_lin=(0.68, 0.40, 0.04),
        roughness=0.46,
        metallic=0.08,
        emissive=(0.82, 0.46, 0.04),
    )
    mats = [m_signs, m_steel, m_conc, m_amber]
    M_SIGN, M_STL, M_CONC, M_AMB = 0, 1, 2, 3

    bm = bmesh.new()

    # STRICT DRIVE-THROUGH CLEARANCE CONTRACT:
    # - Twin piers centered at X = +-8.35 m, footing width 1.30 m -> inner face at |X| = 7.70 m
    #   -> Clear horizontal span = 15.40 m >= 15.20 m!
    # - Lowest overhead truss chord & sign frame strictly at Y >= 6.48 m >= 6.40 m!
    # - Grounded flush at Y = 0.000 m!
    pier_cx = 8.35
    y_plinth_top = 1.32
    y_truss_bot = 6.56   # radius 0.052 -> min_Y = 6.508 m >= 6.40 m!
    y_truss_top = 8.18
    z_truss_h = 0.40

    # 1. Twin Concrete-Plinth + Red-White Striped Steel Lattice Portal Towers
    for side in (-1.0, +1.0):
        px = side * pier_cx
        # Grounded concrete plinth base (Y = 0.00..1.16 m, 1.30 m W x 1.84 m D -> |X_in| = 7.70 m!)
        add_box_g(bm, (px, 0.58, 0.0), (1.30, 1.16, 1.84), UV_CONC_BUTTRESS, M_CONC, skip_bottom=False)
        # Beveled concrete plinth cap (Y = 1.16..1.32 m) + galvanized base plate
        add_box_g(bm, (px, 1.24, 0.0), (1.26, 0.16, 1.76), UV_CONC_CLEAN, M_CONC)
        add_box_g(bm, (px, 1.36, 0.0), (0.94, 0.08, 1.12), UV_GALV_STEEL, M_STL)

        # Red-White Hazard Striped Steel Lower Portal Guard Collar (Y = 1.40..3.20 m, strictly |X| >= 7.82 m!)
        add_box_g(
            bm, (px, 2.30, 0.0), (1.02, 1.80, 1.16),
            uv_front=UV_RW_HAZARD, mat_idx=M_SIGN,
            uv_back=UV_RW_HAZARD, uv_side=UV_RW_HAZARD,
            uv_top=UV_GALV_STEEL, mat_top=M_STL, uv_bottom=UV_GALV_STEEL, mat_bottom=M_STL,
        )

        # 4 Vertical Steel Portal Tower Chords (px +- 0.34 -> inner edge |X| = 7.96 m!)
        cx_a, cx_b = px - 0.34, px + 0.34
        for cxc in (cx_a, cx_b):
            for czc in (-z_truss_h, +z_truss_h):
                add_strut_g(bm, (cxc, y_plinth_top + 0.04, czc), (cxc, y_truss_top + 0.24, czc), 0.052, 4, UV_GALV_STEEL, M_STL, cap_ends=True)

        # Tower Horizontal Battens & Diagonal Lattice Bracing (Y = 3.25..8.18 m)
        tower_ys = [3.25, 4.35, 5.45, y_truss_bot, y_truss_top]
        for yi, yt in enumerate(tower_ys):
            add_strut_g(bm, (cx_a, yt, +z_truss_h), (cx_b, yt, +z_truss_h), 0.028, 4, UV_GALV_STEEL, M_STL)
            add_strut_g(bm, (cx_a, yt, -z_truss_h), (cx_b, yt, -z_truss_h), 0.028, 4, UV_GALV_STEEL, M_STL)
            add_strut_g(bm, (cx_a, yt, -z_truss_h), (cx_a, yt, +z_truss_h), 0.026, 4, UV_GALV_STEEL, M_STL)
            add_strut_g(bm, (cx_b, yt, -z_truss_h), (cx_b, yt, +z_truss_h), 0.026, 4, UV_GALV_STEEL, M_STL)
            if yi < len(tower_ys) - 1:
                yn = tower_ys[yi + 1]
                if yi % 2 == 0:
                    add_strut_g(bm, (cx_a, yt, +z_truss_h), (cx_b, yn, +z_truss_h), 0.024, 4, UV_GALV_STEEL, M_STL)
                    add_strut_g(bm, (cx_b, yt, -z_truss_h), (cx_a, yn, -z_truss_h), 0.024, 4, UV_GALV_STEEL, M_STL)
                else:
                    add_strut_g(bm, (cx_b, yt, +z_truss_h), (cx_a, yn, +z_truss_h), 0.024, 4, UV_GALV_STEEL, M_STL)
                    add_strut_g(bm, (cx_a, yt, -z_truss_h), (cx_b, yn, -z_truss_h), 0.024, 4, UV_GALV_STEEL, M_STL)

        # Tower Shoulder Amber Reflective Warning Beacon Pod (Y = 8.48 m, Z = +0.44 m)
        add_box_g(bm, (px, y_truss_top + 0.24, 0.0), (0.86, 0.10, 0.94), UV_GALV_STEEL, M_STL)
        add_cyl_g(bm, (px, y_truss_top + 0.48, +0.26), 0.17, 0.14, 0.36, axis_g="Y", segs=8, mat_idx=M_AMB, uv_box=(0.0, 0.0, 1.0, 1.0))
        add_cyl_g(bm, (px, y_truss_top + 0.68, +0.26), 0.15, 0.04, 0.08, axis_g="Y", segs=8, mat_idx=M_STL, uv_box=UV_GALV_STEEL, cap_bot=False)

    # 2. Overhead Galvanized Space-Frame Box Cross-Truss (X = -8.72..+8.72 m, Y = 6.56..8.18 m)
    for yt in (y_truss_bot, y_truss_top):
        for zc in (-z_truss_h, +z_truss_h):
            add_strut_g(bm, (-8.72, yt, zc), (+8.72, yt, zc), 0.052, 4, UV_GALV_STEEL, M_STL, cap_ends=True)

    n_span = 8
    span_xs = [-8.00 + (16.00 * i / float(n_span)) for i in range(n_span + 1)]
    for i, xs in enumerate(span_xs):
        add_strut_g(bm, (xs, y_truss_bot, +z_truss_h), (xs, y_truss_top, +z_truss_h), 0.028, 4, UV_GALV_STEEL, M_STL)
        add_strut_g(bm, (xs, y_truss_bot, -z_truss_h), (xs, y_truss_top, -z_truss_h), 0.028, 4, UV_GALV_STEEL, M_STL)
        add_strut_g(bm, (xs, y_truss_bot, -z_truss_h), (xs, y_truss_bot, +z_truss_h), 0.024, 4, UV_GALV_STEEL, M_STL)
        add_strut_g(bm, (xs, y_truss_top, -z_truss_h), (xs, y_truss_top, +z_truss_h), 0.024, 4, UV_GALV_STEEL, M_STL)
        if i < len(span_xs) - 1:
            xn = span_xs[i + 1]
            if i % 2 == 0:
                add_strut_g(bm, (xs, y_truss_bot, +z_truss_h), (xn, y_truss_top, +z_truss_h), 0.024, 4, UV_GALV_STEEL, M_STL)
                add_strut_g(bm, (xs, y_truss_top, -z_truss_h), (xn, y_truss_bot, -z_truss_h), 0.024, 4, UV_GALV_STEEL, M_STL)
                add_strut_g(bm, (xs, y_truss_top, -z_truss_h), (xn, y_truss_top, +z_truss_h), 0.020, 4, UV_GALV_STEEL, M_STL)
            else:
                add_strut_g(bm, (xs, y_truss_top, +z_truss_h), (xn, y_truss_bot, +z_truss_h), 0.024, 4, UV_GALV_STEEL, M_STL)
                add_strut_g(bm, (xs, y_truss_bot, -z_truss_h), (xn, y_truss_top, -z_truss_h), 0.024, 4, UV_GALV_STEEL, M_STL)
                add_strut_g(bm, (xs, y_truss_top, +z_truss_h), (xn, y_truss_top, -z_truss_h), 0.020, 4, UV_GALV_STEEL, M_STL)

    # 3. Hero Front-Facing QCVN Green Deo Bao Loc Entry Banner (+Z face, UN-MIRRORED, Y = 6.52..8.92 m!)
    #    5.40 m W x 2.40 m H (2.25:1 near-exact match to 512x256 2:1 source!) + dark galvanized steel backing on -Z!
    add_box_g(
        bm, (0.0, 7.72, +0.52), (5.40, 2.40, 0.11),
        uv_front=UV_GW_BANNER, mat_idx=M_SIGN,
        uv_back=UV_GALV_STEEL, mat_back=M_STL,
        uv_side=UV_GALV_STEEL, mat_side=M_STL,
        uv_top=UV_GALV_STEEL, mat_top=M_STL,
        uv_bottom=UV_GALV_STEEL, mat_bottom=M_STL,
    )
    # Beveled galvanized steel perimeter bezel frame around main gateway banner (min Y = 6.465 m >= 6.40 m!)
    add_box_g(bm, (0.0, 8.95, +0.53), (5.54, 0.065, 0.14), UV_GALV_STEEL, M_STL)
    add_box_g(bm, (0.0, 6.49, +0.53), (5.54, 0.065, 0.14), UV_GALV_STEEL, M_STL)
    add_box_g(bm, (-2.735, 7.72, +0.53), (0.07, 2.40, 0.14), UV_GALV_STEEL, M_STL)
    add_box_g(bm, (+2.735, 7.72, +0.53), (0.07, 2.40, 0.14), UV_GALV_STEEL, M_STL)

    # Flanking Left & Right QCVN Square Pass Warning Boards (1.84 x 1.84 m exact 1:1 aspect, Y = 6.62..8.46 m!)
    for bx_w, uv_w in ((-4.65, UV_CLIMBING_LANE), (+4.65, UV_ESCAPE_200M)):
        add_box_g(
            bm, (bx_w, 7.54, +0.50), (1.84, 1.84, 0.09),
            uv_front=uv_w, mat_idx=M_SIGN,
            uv_back=UV_GALV_STEEL, mat_back=M_STL,
            uv_side=UV_GALV_STEEL, mat_side=M_STL,
            uv_top=UV_GALV_STEEL, mat_top=M_STL,
            uv_bottom=UV_GALV_STEEL, mat_bottom=M_STL,
        )
        # Bezel framing
        add_box_g(bm, (bx_w, 8.485, +0.51), (1.94, 0.055, 0.11), UV_GALV_STEEL, M_STL)
        add_box_g(bm, (bx_w, 6.595, +0.51), (1.94, 0.055, 0.11), UV_GALV_STEEL, M_STL)

    # Twin Amber Reflective Warning Beacons flanking top corners of the central banner + 3 sign floodlamp brackets
    for abx in (-3.15, +3.15):
        add_box_g(bm, (abx, 8.65, +0.52), (0.34, 0.34, 0.16), UV_GALV_STEEL, M_STL)
        add_cyl_g(bm, (abx, 8.65, +0.62), 0.13, 0.12, 0.08, axis_g="Z", segs=8, mat_idx=M_AMB, uv_box=(0.0, 0.0, 1.0, 1.0))
    for flx in (-1.85, 0.0, +1.85):
        add_strut_g(bm, (flx, 8.95, +0.46), (flx, 9.25, +0.98), 0.024, 4, UV_GALV_STEEL, M_STL)
        add_box_g(bm, (flx, 9.22, +1.02), (0.36, 0.10, 0.18), UV_GALV_STEEL, M_STL)

    for v in bm.verts:
        if v.co.z < 0.005:
            v.co.z = 0.0

    bm.normal_update()
    obj = bm_to_object("Hero_BaoLoc_FootGatewayGantry", bm, mats, smooth=False)
    bev = tku.apply_bevel_weighted_normals(
        obj, width_m=0.020, angle_limit_deg=35.0,
        only_materials={"mat_baoloc_gateway_concrete"},
        min_edge_len_m=0.25, max_edge_count=32,
    )
    ao = tku.bake_vertex_ao_and_dirt(
        obj, dirt_height_m=1.35, dirt_min=0.55, ao_samples=16, ao_dist_m=2.20, ao_strength=0.40,
        preserve_white_materials={"mat_baoloc_amber_beacon"},
    )

    # MECHANICAL CLEARANCE SELF-ASSERTION (clear_W >= 15.20 m, clear_H >= 6.40 m)
    min_pier_x = 99.0
    min_over_y = 99.0
    for v in obj.data.vertices:
        gx, gy, gz = v.co.x, v.co.z, -v.co.y
        if abs(gx) < 7.60 and gy < 6.40:
            raise AssertionError(f"Gateway Gantry clearance violation at ({gx:.3f}, {gy:.3f}, {gz:.3f})!")
        if abs(gx) < 7.50:
            min_over_y = min(min_over_y, gy)
        if 0.0 <= gy < 6.40:
            min_pier_x = min(min_pier_x, abs(gx))
    assert 2.0 * min_pier_x >= 15.20, f"Gateway clear_W={2.0*min_pier_x:.3f} < 15.20 m"
    assert min_over_y >= 6.40, f"Gateway clear_H={min_over_y:.3f} < 6.40 m"

    out_path = os.path.join(HEROES_DIR, "hero_baoloc_foot_gateway_gantry.glb")
    res = tku.export_toe3_glb([obj], out_path, tex_uri_map=TEX_URI_MAP_S23)
    patch_glb_materials(
        out_path,
        {
            "mat_baoloc_qcvn_gateway_signs": {
                "baseColorFactor": [0.76, 0.76, 0.75, 1.0],
                "roughnessFactor": 0.46,
                "metallicFactor": 0.06,
            },
            "mat_baoloc_gateway_galv_steel": {
                "baseColorFactor": [0.78, 0.80, 0.82, 1.0],
                "roughnessFactor": 0.50,
                "metallicFactor": 0.38,
            },
            "mat_baoloc_gateway_concrete": {
                "baseColorFactor": [0.82, 0.81, 0.79, 1.0],
                "roughnessFactor": 0.86,
                "metallicFactor": 0.0,
            },
            "mat_baoloc_amber_beacon": {
                "baseColorFactor": [0.68, 0.40, 0.04, 1.0],
                "roughnessFactor": 0.46,
                "metallicFactor": 0.08,
                "emissiveFactor": [0.82, 0.46, 0.04],
            },
        },
    )
    res["bytes"] = os.path.getsize(out_path)
    res["bevel"] = bev
    res["ao"] = ao
    res["clearance"] = {"clear_w_m": round(2.0 * min_pier_x, 3), "clear_h_m": round(min_over_y, 3)}
    assert 1000 <= res["tris"] <= 1650, f"gateway_gantry tris={res['tris']} outside [1000..1650]"
    assert -0.02 <= res["aabb"]["y"][0] <= 0.02, f"gateway_gantry minY={res['aabb']['y'][0]}"
    assert res["color_0_luma"]["span"] >= 0.08 and res["color_0_luma"]["min"] <= 0.82
    print(f"  [GATEWAY_GNT]  tris={res['tris']} (1000..1650) | CLEAR={res['clearance']} | AO={ao}")
    return res


# ===========================================================================
# 6. heroes/hero_baoloc_foot_rest_station.glb
#    (2,200..3,400 tris, 26.0 m W x 11.0 m D x 6.5 m H, min_y = 0.000 m)
# ===========================================================================
def _add_watertight_gable_roof_g(
    bm, x0: float, x1: float, z0: float, z1: float, y_eave: float, y_ridge: float,
    thick: float, uv_roof, uv_soffit, uv_gable, uv_trim,
    mat_roof: int, mat_soffit: int, mat_gable: int, mat_trim: int, n_bays_x: int = 5,
):
    """Double-shelled watertight blue corrugated highland gable roof with sealed soffit & gable walls."""
    zm = 0.5 * (z0 + z1)
    nb = max(1, int(n_bays_x))
    bw = (x1 - x0) / float(nb)
    t = float(thick)
    for bi in range(nb):
        xa = x0 + bi * bw
        xb = xa + bw
        # Front (+Z) upper corrugated slope + sealed underside soffit + front eave fascia
        add_quad_g(bm, (xa, y_eave, z1), (xb, y_eave, z1), (xb, y_ridge, zm), (xa, y_ridge, zm), uv_roof, mat_roof)
        add_quad_g(bm, (xa, y_ridge - t, zm), (xb, y_ridge - t, zm), (xb, y_eave - t, z1), (xa, y_eave - t, z1), uv_soffit, mat_soffit)
        add_quad_g(bm, (xa, y_eave - t, z1), (xb, y_eave - t, z1), (xb, y_eave, z1), (xa, y_eave, z1), uv_trim, mat_trim)
        # Rear (-Z) upper corrugated slope + sealed underside soffit + rear eave fascia
        add_quad_g(bm, (xb, y_eave, z0), (xa, y_eave, z0), (xa, y_ridge, zm), (xb, y_ridge, zm), uv_roof, mat_roof)
        add_quad_g(bm, (xb, y_ridge - t, zm), (xa, y_ridge - t, zm), (xa, y_eave - t, z0), (xb, y_eave - t, z0), uv_soffit, mat_soffit)
        add_quad_g(bm, (xb, y_eave - t, z0), (xa, y_eave - t, z0), (xa, y_eave, z0), (xb, y_eave, z0), uv_trim, mat_trim)

    # Left (-X) & Right (+X) triangular gable infill walls + bargeboard trim
    add_tri_g(bm, (x0 + 0.16, y_eave - t, z0 + 0.18), (x0 + 0.16, y_eave - t, z1 - 0.18), (x0 + 0.16, y_ridge - t, zm), uv_gable, mat_gable)
    add_tri_g(bm, (x1 - 0.16, y_eave - t, z1 - 0.18), (x1 - 0.16, y_eave - t, z0 + 0.18), (x1 - 0.16, y_ridge - t, zm), uv_gable, mat_gable)
    # Bargeboard edge quads closing roof thickness along X=x0 & X=x1
    add_quad_g(bm, (x0, y_eave - t, z1), (x0, y_ridge - t, zm), (x0, y_ridge, zm), (x0, y_eave, z1), uv_trim, mat_trim)
    add_quad_g(bm, (x0, y_ridge - t, zm), (x0, y_eave - t, z0), (x0, y_eave, z0), (x0, y_ridge, zm), uv_trim, mat_trim)
    add_quad_g(bm, (x1, y_ridge - t, zm), (x1, y_eave - t, z1), (x1, y_eave, z1), (x1, y_ridge, zm), uv_trim, mat_trim)
    add_quad_g(bm, (x1, y_eave - t, z0), (x1, y_ridge - t, zm), (x1, y_ridge, zm), (x1, y_eave, z0), uv_trim, mat_trim)
    # Ridge cap beam
    add_box_g(bm, (0.5 * (x0 + x1), y_ridge + 0.04, zm), (x1 - x0 + 0.08, 0.12, 0.24), uv_trim, mat_trim)


def _add_octa_fruit_g(bm, cx: float, cy: float, cz: float, rx: float, ry: float, rz: float, mat_idx: int):
    """Low-poly 8-tri sculpted highland durian / jackfruit accent."""
    pts = [
        (cx, cy + ry, cz), (cx, cy - ry, cz),
        (cx + rx, cy, cz), (cx - rx, cy, cz),
        (cx, cy, cz + rz), (cx, cy, cz - rz),
    ]
    vs = [bm.verts.new(tku.g2b(*p)) for p in pts]
    uv_layer = bm.loops.layers.uv.verify()
    tris = [
        (0, 4, 2), (0, 2, 5), (0, 5, 3), (0, 3, 4),
        (1, 2, 4), (1, 5, 2), (1, 3, 5), (1, 4, 3),
    ]
    for i0, i1, i2 in tris:
        f = bm.faces.new((vs[i0], vs[i1], vs[i2]))
        f.material_index = mat_idx
        for lp, uv in zip(f.loops, ((0.2, 0.2), (0.8, 0.2), (0.5, 0.8))):
            lp[uv_layer].uv = uv


def build_06_baoloc_foot_rest_station() -> dict:
    tku.clear_blender_scene()

    # Material 0: Blue corrugated roof & concrete trim (vn_baoloc_pass_signs_albedo.jpg)
    m_roof_conc = tku.make_external_pbr_mat(
        "mat_baoloc_rest_corrug_roof",
        albedo_path="vn_baoloc_pass_signs_albedo.jpg",
        roughness=0.68,
        metallic=0.14,
    )
    # Material 1: Highland dark timber (excluded from wall plaster streaks via "timber" keyword!)
    m_timber = tku.make_external_pbr_mat(
        "mat_baoloc_rest_dark_timber",
        albedo_path="vn_baoloc_pass_signs_albedo.jpg",
        roughness=0.78,
        metallic=0.0,
    )
    # Material 2: Crisp fascia signboard ("qcvn_signboard" keeps lettering sharp!)
    m_signs = tku.make_external_pbr_mat(
        "mat_baoloc_rest_signboard",
        albedo_path="vn_baoloc_pass_signs_albedo.jpg",
        roughness=0.46,
        metallic=0.06,
    )
    # Material 3: Highland warm plaster walls + inox water tank + safety stripes (0 extra VRAM!)
    m_stucco = tku.make_external_pbr_mat(
        "mat_baoloc_rest_stucco_wall",
        albedo_path="vn_rev63_street_chaos_albedo.jpg",
        normal_path="vn_rev63_street_chaos_normal.png",
        roughness=0.86,
        metallic=0.0,
        normal_strength=0.34,
    )
    # Material 4: Sky-reflective glazing named "mat_toe3_reflective_glass" so SectorShaderBinder auto-binds vn_parallax_interior!
    m_glass = tku.make_reflective_glass_mat(
        "mat_toe3_reflective_glass",
        tint=(0.08, 0.16, 0.22, 1.0),
        roughness=0.08,
        metallic=0.22,
    )
    # Material 5: Matte highland durian / produce fruit stand accent (olive-green natural fruit)
    m_produce = make_untextured_mat("mat_baoloc_rest_produce", (0.28, 0.36, 0.12), roughness=0.76, metallic=0.0)
    # Material 6: Matte black rubber brake-cooling water hose & valves
    m_hose = make_untextured_mat("mat_baoloc_brake_hose_rubber", (0.07, 0.08, 0.09), roughness=0.84, metallic=0.05)

    mats = [m_roof_conc, m_timber, m_signs, m_stucco, m_glass, m_produce, m_hose]
    M_ROOF, M_TIMB, M_SIGN, M_STUC, M_GLS, M_PROD, M_HOSE = 0, 1, 2, 3, 4, 5, 6

    bm = bmesh.new()

    # Exact Footprint: 26.0 m W (X in [-13.0..+13.0]), 11.0 m D (Z in [-5.50..+5.50]), 6.50 m H (Y in [0.00..6.50])
    # Local +Z faces highway / coach parking apron!
    y_deck = 0.26

    # 1. Grounded Concrete Station Foundation Apron & Front Entry Steps (Y = 0.00..0.26 m)
    add_tiled_box_x(
        bm, (0.0, 0.13, -0.10), (26.00, y_deck, 10.60),
        n_bays_x=6, uv_front=UV_CONC_BUTTRESS, mat_idx=M_ROOF,
        uv_back=UV_CONC_BUTTRESS, uv_side=UV_CONC_BUTTRESS, uv_top=UV_CONC_CLEAN, skip_bottom=False,
    )
    # Welcoming front concrete step along main café porch (Z = +5.20..+5.50 m)
    add_tiled_box_x(
        bm, (-3.40, 0.065, +5.35), (17.80, 0.13, 0.30),
        n_bays_x=4, uv_front=UV_CONC_CLEAN, mat_idx=M_ROOF, uv_top=UV_CONC_CLEAN, skip_bottom=False,
    )

    # 2. MAIN HIGHLAND COFFEE SHOP & REST PAVILION (X = -12.40..+5.20 m, 17.6 m W)
    hx0, hx1 = -12.10, +4.90
    hz0, hz1 = -4.95, -0.45
    hw, hd = hx1 - hx0, hz1 - hz0
    y_wain = 1.24
    y_wall_top = 4.10

    # Lower highland dark-timber wainscot dado around enclosed coffee shop (Y = 0.26..1.24 m)
    add_tiled_box_x(
        bm, (0.5 * (hx0 + hx1), 0.5 * (y_deck + y_wain), 0.5 * (hz0 + hz1)), (hw, y_wain - y_deck, hd),
        n_bays_x=5, uv_front=UV_DARK_TIMBER, mat_idx=M_TIMB, skip_top=True, skip_bottom=True,
    )
    # Upper warm highland plaster walls with 3D RECESSED REFLECTIVE COFFEE SHOP GLAZING (auto-binds vn_parallax_interior!)
    add_wall_with_openings_g(
        bm, (hx0, y_wain, hz1), hw, y_wall_top - y_wain, "+Z", UV_SC_STUCCO_WARM, M_STUC,
        [
            {"u_c": 2.40, "v_c": 1.22, "w": 2.50, "h": 1.65, "mullions": 2},
            {"u_c": 6.40, "v_c": 1.22, "w": 2.80, "h": 1.65, "mullions": 2},
            {"u_c": 10.60, "v_c": 1.22, "w": 2.80, "h": 1.65, "mullions": 2},
            {"u_c": 14.60, "v_c": 1.22, "w": 2.50, "h": 1.65, "mullions": 2},
        ],
        M_STUC, M_TIMB, M_GLS, UV_SC_STUCCO_WARM, UV_DARK_TIMBER, UV_DARK_TIMBER, max_tile_w=3.8,
    )
    # Rear wall (-Z at Z=-4.95) with 3 recessed windows
    add_wall_with_openings_g(
        bm, (hx1, y_wain, hz0), hw, y_wall_top - y_wain, "-Z", UV_SC_STUCCO_WARM, M_STUC,
        [
            {"u_c": 3.00, "v_c": 1.22, "w": 2.20, "h": 1.45, "mullions": 1},
            {"u_c": 8.50, "v_c": 1.22, "w": 2.40, "h": 1.45, "mullions": 2},
            {"u_c": 14.00, "v_c": 1.22, "w": 2.20, "h": 1.45, "mullions": 1},
        ],
        M_STUC, M_TIMB, M_GLS, UV_SC_STUCCO_WARM, UV_DARK_TIMBER, UV_DARK_TIMBER, max_tile_w=3.8,
    )
    # Left (-X) & Right (+X) cafe side walls with recessed highland glazing
    add_wall_with_openings_g(
        bm, (hx0, y_wain, hz0), hd, y_wall_top - y_wain, "-X", UV_SC_STUCCO_WARM, M_STUC,
        [{"u_c": 2.25, "v_c": 1.22, "w": 2.10, "h": 1.50, "mullions": 1}],
        M_STUC, M_TIMB, M_GLS, UV_SC_STUCCO_WARM, UV_DARK_TIMBER, UV_DARK_TIMBER, max_tile_w=3.8,
    )
    add_wall_with_openings_g(
        bm, (hx1, y_wain, hz1), hd, y_wall_top - y_wain, "+X", UV_SC_STUCCO_WARM, M_STUC,
        [{"u_c": 2.25, "v_c": 1.22, "w": 1.85, "h": 1.45, "mullions": 1}],
        M_STUC, M_TIMB, M_GLS, UV_SC_STUCCO_WARM, UV_DARK_TIMBER, UV_DARK_TIMBER, max_tile_w=3.8,
    )
    # Timber corner pilasters & highland coffee serving counter bar along front shop wall
    for px_p in (hx0 + 0.14, hx0 + 4.40, hx0 + 8.50, hx0 + 12.60, hx1 - 0.14):
        add_box_g(bm, (px_p, 0.5 * (y_deck + y_wall_top), hz1 + 0.04), (0.22, y_wall_top - y_deck, 0.12), UV_DARK_TIMBER, M_TIMB, skip_back=True)
    add_box_g(bm, (-3.60, 1.16, hz1 + 0.28), (5.60, 0.09, 0.52), UV_DARK_TIMBER, M_TIMB)

    # 2b. Concrete-Footed Timber Canopy Columns, Braces & Highland Timber Deck Railing (Z = +4.45 m)
    col_xs = (-12.10, -7.85, -3.60, +0.65, +4.90)
    for cx_c in col_xs:
        # Weathered concrete pedestal foot (Y = 0.26..0.96 m)
        add_box_g(bm, (cx_c, 0.61, +4.45), (0.44, 0.70, 0.44), UV_CONC_CLEAN, M_ROOF, skip_bottom=True)
        # Highland dark timber square column (Y = 0.96..4.10 m)
        add_box_g(bm, (cx_c, 2.53, +4.45), (0.25, 3.14, 0.25), UV_DARK_TIMBER, M_TIMB, skip_bottom=True)
        # Timber diagonal knee braces + transverse roof tie beam back to main cafe wall
        add_strut_g(bm, (cx_c, 3.45, +4.45), (cx_c, 4.02, +3.75), 0.064, 4, UV_DARK_TIMBER, M_TIMB)
        if cx_c > -11.5:
            add_strut_g(bm, (cx_c, 3.48, +4.45), (cx_c - 0.58, 4.02, +4.45), 0.058, 4, UV_DARK_TIMBER, M_TIMB)
        if cx_c < +4.2:
            add_strut_g(bm, (cx_c, 3.48, +4.45), (cx_c + 0.58, 4.02, +4.45), 0.058, 4, UV_DARK_TIMBER, M_TIMB)
        add_box_g(bm, (cx_c, 4.04, +2.00), (0.20, 0.22, 4.95), UV_DARK_TIMBER, M_TIMB)

    # Front header beam spanning all 5 veranda columns
    add_tiled_box_x(bm, (-3.60, 4.06, +4.45), (17.30, 0.26, 0.26), n_bays_x=4, uv_front=UV_DARK_TIMBER, mat_idx=M_TIMB, skip_bottom=False)

    # Highland Timber Deck Railing enclosing left coffee deck (X = -12.10..-3.60, Z = +4.45 + left side return)
    add_tiled_box_x(bm, (-7.85, y_deck + 0.96, +4.45), (8.25, 0.09, 0.12), n_bays_x=2, uv_front=UV_DARK_TIMBER, mat_idx=M_TIMB, skip_bottom=False)
    add_tiled_box_x(bm, (-7.85, y_deck + 0.50, +4.45), (8.25, 0.07, 0.07), n_bays_x=2, uv_front=UV_DARK_TIMBER, mat_idx=M_TIMB, skip_bottom=False)
    for rx_bal in (-10.95, -9.85, -8.75, -6.95, -5.85, -4.75):
        add_box_g(bm, (rx_bal, y_deck + 0.48, +4.45), (0.08, 0.92, 0.08), UV_DARK_TIMBER, M_TIMB, skip_bottom=True)
    # Left veranda return railing (X = -12.10, Z = -0.45..+4.45)
    add_box_g(bm, (-12.10, y_deck + 0.96, +2.00), (0.12, 0.09, 4.90), UV_DARK_TIMBER, M_TIMB)
    add_box_g(bm, (-12.10, y_deck + 0.50, +2.00), (0.07, 0.07, 4.90), UV_DARK_TIMBER, M_TIMB)
    for rz_bal in (+0.75, +2.00, +3.25):
        add_box_g(bm, (-12.10, y_deck + 0.48, rz_bal), (0.08, 0.92, 0.08), UV_DARK_TIMBER, M_TIMB, skip_bottom=True)

    # 3 Highland Timber Coffee Tables & Benches under the veranda porch (Z = +1.85 m)
    for tx in (-9.95, -5.70, -1.45):
        tz = +1.95
        add_box_g(bm, (tx, y_deck + 0.72, tz), (1.30, 0.065, 0.76), UV_DARK_TIMBER, M_TIMB)
        for lx in (tx - 0.52, tx + 0.52):
            for lz in (tz - 0.28, tz + 0.28):
                add_box_g(bm, (lx, y_deck + 0.35, lz), (0.06, 0.70, 0.06), UV_DARK_TIMBER, M_TIMB, skip_top=True, skip_bottom=True)
        for bz_o in (-0.64, +0.64):
            add_box_g(bm, (tx, y_deck + 0.43, tz + bz_o), (1.16, 0.055, 0.30), UV_DARK_TIMBER, M_TIMB)
            for blx in (tx - 0.44, tx + 0.44):
                add_box_g(bm, (blx, y_deck + 0.21, tz + bz_o), (0.055, 0.42, 0.24), UV_DARK_TIMBER, M_TIMB, skip_top=True, skip_bottom=True)

    # 2c. Wide Blue Corrugated Highland Metal Gable Roof (X = -12.95..+5.75 m, Z = -5.45..+5.35 m, Y = 4.20..6.42 m!)
    _add_watertight_gable_roof_g(
        bm, x0=-12.95, x1=+5.75, z0=-5.45, z1=+5.35,
        y_eave=4.20, y_ridge=6.42, thick=0.15,
        uv_roof=UV_BLUE_CORR_ROOF, uv_soffit=UV_CONC_CLEAN,
        uv_gable=UV_DARK_TIMBER, uv_trim=UV_GALV_STEEL,
        mat_roof=M_ROOF, mat_soffit=M_ROOF, mat_gable=M_TIMB, mat_trim=M_ROOF, n_bays_x=5,
    )
    # Sealed veranda flat ceiling soffit panel + 2 recessed under-eave warm lamp housings at (-6.8, +2.4) & (+1.2, +2.4)
    add_tiled_box_x(
        bm, (-3.60, 4.14, +2.00), (17.20, 0.08, 4.90), n_bays_x=4,
        uv_front=UV_DARK_TIMBER, mat_idx=M_TIMB, uv_bottom=UV_CONC_CLEAN, skip_top=True, skip_bottom=False,
    )
    for lx_lamp in (-6.80, +1.20):
        add_box_g(bm, (lx_lamp, 4.07, +2.40), (0.85, 0.07, 0.30), UV_GALV_STEEL, M_ROOF, skip_top=True)

    # 2d. Prominent Front Fascia Signboard: "TRAM DUNG CHAN DEO BAO LOC / KIEM TRA PHANH - CA PHE CAO NGUYEN - DAC SAN"
    #     Exact 2.3:1 aspect (4.60 m W x 1.85 m H -> crisp readable Vietnamese text, facing +Z UN-MIRRORED!)
    add_box_g(
        bm, (-3.60, 4.32, +5.38), (4.60, 1.85, 0.13),
        uv_front=UV_REST_FASCIA, mat_idx=M_SIGN,
        uv_back=UV_GALV_STEEL, mat_back=M_ROOF,
        uv_side=UV_DARK_TIMBER, mat_side=M_TIMB,
        uv_top=UV_DARK_TIMBER, mat_top=M_TIMB,
        uv_bottom=UV_DARK_TIMBER, mat_bottom=M_TIMB,
    )
    # Timber signboard perimeter frame bezel
    add_box_g(bm, (-3.60, 5.275, +5.40), (4.74, 0.07, 0.16), UV_DARK_TIMBER, M_TIMB)
    add_box_g(bm, (-3.60, 3.365, +5.40), (4.74, 0.07, 0.16), UV_DARK_TIMBER, M_TIMB)
    add_box_g(bm, (-5.935, 4.32, +5.40), (0.07, 1.85, 0.16), UV_DARK_TIMBER, M_TIMB)
    add_box_g(bm, (-1.265, 4.32, +5.40), (0.07, 1.85, 0.16), UV_DARK_TIMBER, M_TIMB)

    # 3. ROADSIDE DURIAN & HIGHLAND FRUIT WOODEN DISPLAY STAND (X = +5.60..+8.70 m, Z = +0.80..+4.35 m)
    fx_c = +7.15
    # 4 corner timber posts + lean-to blue corrugated awning (Y = 2.80..3.55 m)
    for spx in (+5.72, +8.58):
        for spz in (+0.95, +4.15):
            add_box_g(bm, (spx, y_deck + 1.48, spz), (0.12, 2.96, 0.12), UV_DARK_TIMBER, M_TIMB, skip_bottom=True)
    # Sloped corrugated metal fruit-stall roof (double-shelled watertight!)
    add_quad_g(bm, (+5.48, 2.98, +4.48), (+8.82, 2.98, +4.48), (+8.82, 3.62, +0.65), (+5.48, 3.62, +0.65), UV_BLUE_CORR_ROOF, M_ROOF)
    add_quad_g(bm, (+5.48, 3.52, +0.65), (+8.82, 3.52, +0.65), (+8.82, 2.88, +4.48), (+5.48, 2.88, +4.48), UV_CONC_CLEAN, M_ROOF)
    add_quad_g(bm, (+5.48, 2.88, +4.48), (+8.82, 2.88, +4.48), (+8.82, 2.98, +4.48), (+5.48, 2.98, +4.48), UV_GALV_STEEL, M_ROOF)
    # Stepped 3-tier highland wooden display rack
    for ti, (tz_r, ty_r) in enumerate(((+3.45, 0.64), (+2.55, 0.96), (+1.65, 1.28))):
        add_box_g(bm, (fx_c, y_deck + ty_r, tz_r), (2.74, 0.08, 0.78), UV_DARK_TIMBER, M_TIMB)
        for lx_r in (+5.95, +8.35):
            add_box_g(bm, (lx_r, y_deck + ty_r * 0.5, tz_r), (0.09, ty_r, 0.62), UV_DARK_TIMBER, M_TIMB, skip_top=True, skip_bottom=True)
        # Sculpted highland durians arranged along each stepped wooden shelf (3 x 4 = 12 durians x 8 tris = 96 tris!)
        for di in range(4):
            dx_f = +6.15 + di * 0.66 + 0.05 * ((di + ti) % 2)
            _add_octa_fruit_g(bm, dx_f, y_deck + ty_r + 0.19, tz_r + (0.06 if di % 2 == 0 else -0.05), 0.15, 0.18, 0.15, M_PROD)

    # 4. DEDICATED CONCRETE BRAKE-CHECK WATER HOSE BAY (X = +6.00..+12.80 m, Z = -5.00..+4.60 m)
    # Concrete splash-guard rear & right retaining walls (Y = 0.26..2.80 m)
    add_tiled_box_x(bm, (+9.40, 1.53, -4.85), (6.60, 2.54, 0.34), n_bays_x=2, uv_front=UV_CONC_BUTTRESS, mat_idx=M_ROOF, skip_bottom=True)
    add_box_g(bm, (+12.55, 1.53, -2.20), (0.34, 2.54, 5.20), UV_CONC_BUTTRESS, M_ROOF, skip_bottom=True)

    # Concrete brake-cooling catch basin curb on apron floor (X = +9.10..+12.20, Z = +0.80..+4.40)
    add_box_g(bm, (+9.18, y_deck + 0.14, +2.60), (0.18, 0.28, 3.60), UV_CONC_CLEAN, M_ROOF, skip_bottom=True)
    add_box_g(bm, (+12.22, y_deck + 0.14, +2.60), (0.18, 0.28, 3.60), UV_CONC_CLEAN, M_ROOF, skip_bottom=True)
    add_box_g(bm, (+10.70, y_deck + 0.14, +0.88), (2.90, 0.28, 0.18), UV_CONC_CLEAN, M_ROOF, skip_bottom=True)

    # Elevated Concrete Water Tank Tower & Horizontal Brushed Inox Brake-Water Drum (X = +10.85, Z = -2.85 m)
    add_box_g(bm, (+10.85, 1.48, -2.85), (2.75, 2.44, 2.25), UV_CONC_BUTTRESS, M_ROOF, uv_top=UV_CONC_CLEAN, skip_bottom=True)
    # Concrete tank cradles + brushed inox horizontal water tank drum (Y = 2.85..4.15 m!)
    for cx_cr in (+10.05, +11.65):
        add_box_g(bm, (cx_cr, 2.86, -2.85), (0.28, 0.34, 1.38), UV_CONC_CLEAN, M_ROOF)
    add_cyl_g(
        bm, (+10.85, 3.62, -2.85), r_bot=0.68, r_top=0.68, height=2.55,
        axis_g="X", segs=12, mat_idx=M_STUC, uv_box=UV_SC_INOX_TANK, cap_bot=True, cap_top=True,
    )

    # Overhead Blue Corrugated Shelter Extension covering Brake-Check Service Bay (X = +5.75..+12.85, Z = -5.35..+0.75)
    for bcx in (+9.30, +12.45):
        add_box_g(bm, (bcx, 2.22, +0.35), (0.24, 3.92, 0.24), UV_GALV_STEEL, M_ROOF, skip_bottom=True)
    add_quad_g(bm, (+5.75, 4.18, +0.75), (+12.85, 4.18, +0.75), (+12.85, 4.82, -5.35), (+5.75, 4.82, -5.35), UV_BLUE_CORR_ROOF, M_ROOF)
    add_quad_g(bm, (+5.75, 4.70, -5.35), (+12.85, 4.70, -5.35), (+12.85, 4.06, +0.75), (+5.75, 4.06, +0.75), UV_CONC_CLEAN, M_ROOF)
    add_quad_g(bm, (+5.75, 4.06, +0.75), (+12.85, 4.06, +0.75), (+12.85, 4.18, +0.75), (+5.75, 4.18, +0.75), UV_GALV_STEEL, M_ROOF)

    # Steel Brake-Cooling Water Hose Stanchion, Standpipe, Hose Reel & Coiled Rubber Hose (X = +12.15, Z = +1.85 m)
    # Yellow-black safety striped concrete guard plinth + galvanized standpipe + coiled black rubber brake hose!
    add_box_g(bm, (+12.15, y_deck + 0.44, +1.85), (0.52, 0.88, 0.52), UV_SC_BUMPER_YB, M_STUC, uv_top=UV_CONC_CLEAN, mat_top=M_ROOF, skip_bottom=True)
    add_cyl_g(bm, (+12.15, y_deck + 1.48, +1.85), 0.055, 0.055, 1.32, axis_g="Y", segs=6, mat_idx=M_ROOF, uv_box=UV_GALV_STEEL)
    # Pipe feed connecting elevated tank to hose stanchion
    add_strut_g(bm, (+11.85, 2.95, -2.20), (+12.15, 2.10, +1.85), 0.045, 5, UV_GALV_STEEL, M_ROOF)
    # Hose reel drum & hanging coiled rubber brake-cooling water hose loop!
    add_cyl_g(bm, (+11.88, y_deck + 1.56, +1.85), 0.28, 0.28, 0.22, axis_g="X", segs=10, mat_idx=M_HOSE, uv_box=(0.0, 0.0, 1.0, 1.0))
    add_cyl_g(bm, (+11.74, y_deck + 1.56, +1.85), 0.16, 0.16, 0.06, axis_g="X", segs=8, mat_idx=M_ROOF, uv_box=UV_GALV_STEEL)
    # Draped black rubber water hose sweeping down onto brake-check concrete bay!
    hose_pts = [
        (+11.82, y_deck + 1.45, +1.85),
        (+11.45, y_deck + 0.92, +2.05),
        (+11.15, y_deck + 0.26, +2.35),
        (+10.75, y_deck + 0.08, +2.65),
        (+10.35, y_deck + 0.12, +2.25),
    ]
    add_tapered_tube_g(bm, hose_pts, [0.036, 0.036, 0.036, 0.034, 0.028], segs=6, uv_box=(0.0, 0.0, 1.0, 1.0), mat_idx=M_HOSE, cap_bot=False, cap_top=True)

    # Red-white safety corner guard bollards guarding the brake-check entrance (X = +12.55, Z = +4.65 & +8.95, +4.65)
    for bpx in (+8.95, +12.55):
        add_cyl_g(bm, (bpx, y_deck + 0.48, +4.65), 0.095, 0.095, 0.96, axis_g="Y", segs=8, mat_idx=M_SIGN, uv_box=UV_RW_HAZARD, cap_bot=False)

    for v in bm.verts:
        if v.co.z < 0.005:
            v.co.z = 0.0

    bm.normal_update()
    obj = bm_to_object("Hero_BaoLoc_FootRestStation", bm, mats, smooth=False)
    bev = tku.apply_bevel_weighted_normals(
        obj, width_m=0.018, angle_limit_deg=35.0,
        only_materials={"mat_baoloc_rest_corrug_roof", "mat_baoloc_rest_dark_timber"},
        min_edge_len_m=0.45, max_edge_count=48,
    )
    ao = tku.bake_vertex_ao_and_dirt(
        obj, dirt_height_m=1.10, dirt_min=0.56, ao_samples=16, ao_dist_m=2.40, ao_strength=0.42,
        preserve_white_materials={"mat_toe3_reflective_glass"},
    )

    out_path = os.path.join(HEROES_DIR, "hero_baoloc_foot_rest_station.glb")
    res = tku.export_toe3_glb([obj], out_path, tex_uri_map=TEX_URI_MAP_S23)
    patch_glb_materials(
        out_path,
        {
            "mat_baoloc_rest_corrug_roof": {
                "baseColorFactor": [0.80, 0.80, 0.80, 1.0],
                "roughnessFactor": 0.68,
                "metallicFactor": 0.14,
            },
            "mat_baoloc_rest_dark_timber": {
                "baseColorFactor": [0.80, 0.78, 0.76, 1.0],
                "roughnessFactor": 0.78,
                "metallicFactor": 0.0,
            },
            "mat_baoloc_rest_signboard": {
                "baseColorFactor": [0.76, 0.76, 0.75, 1.0],
                "roughnessFactor": 0.46,
                "metallicFactor": 0.06,
            },
            "mat_baoloc_rest_stucco_wall": {
                "baseColorFactor": [0.82, 0.80, 0.76, 1.0],
                "roughnessFactor": 0.86,
                "metallicFactor": 0.0,
                "normalScale": 0.34,
            },
            "mat_toe3_reflective_glass": {
                "baseColorFactor": [0.08, 0.16, 0.22, 1.0],
                "roughnessFactor": 0.08,
                "metallicFactor": 0.22,
            },
            "mat_baoloc_rest_produce": {
                "baseColorFactor": [0.28, 0.36, 0.12, 1.0],
                "roughnessFactor": 0.76,
                "metallicFactor": 0.0,
            },
            "mat_baoloc_brake_hose_rubber": {
                "baseColorFactor": [0.07, 0.08, 0.09, 1.0],
                "roughnessFactor": 0.84,
                "metallicFactor": 0.05,
            },
        },
    )
    res["bytes"] = os.path.getsize(out_path)
    res["bevel"] = bev
    res["ao"] = ao
    assert 2200 <= res["tris"] <= 3400, f"rest_station tris={res['tris']} outside [2200..3400]"
    assert -0.02 <= res["aabb"]["y"][0] <= 0.02, f"rest_station minY={res['aabb']['y'][0]}"
    assert res["color_0_luma"]["span"] >= 0.08 and res["color_0_luma"]["min"] <= 0.82
    print(f"  [REST_STATION] tris={res['tris']} (2200..3400) | AABB={res['aabb']} | bev={bev} | AO={ao}")
    return res


# ===========================================================================
# 3x2 CYCLES DAYLIGHT QA CONTACT SHEET (1920x1080) -> _staging/world_vn_qa/
# ===========================================================================
def render_qa_contact_sheet() -> str:
    """Render 6 crisp 640x540 Cycles daylight showcases and stitch into 1920x1080 QA sheet."""
    os.makedirs(QA_DIR, exist_ok=True)
    # Panels (top row left->right: Basalt Cliff, Buttress Wall, Giant Tree;
    #         bottom row left->right: Ridge Massif, Gateway Gantry front, Rest Station front)
    panel_specs = [
        ("buildings/kit_vn_baoloc_wet_basalt_cliff.glb",     (15.0, 10.5, 25.5),  (0.0,  7.2,  0.0), 34.0),
        ("buildings/kit_vn_pass_concrete_buttress_wall.glb", (13.0,  8.2, 22.0),  (0.0,  5.4,  0.0), 34.0),
        ("foliage/tree_vn_baoloc_rainforest_giant.glb",      (12.5, 11.2, 23.0),  (0.0,  9.2,  0.0), 34.0),
        ("foliage/forest_vn_baoloc_ridge_massif.glb",        (68.0, 52.0, 152.0), (0.0, 22.0,  0.0), 34.0),
        ("heroes/hero_baoloc_foot_gateway_gantry.glb",       ( 2.8,  7.0, 18.2),  (0.0,  5.6,  0.0), 30.0),
        ("heroes/hero_baoloc_foot_rest_station.glb",         ( 6.5,  6.2, 26.5),  (0.0,  3.1,  0.0), 34.0),
    ]

    pw, ph = 640, 540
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
        scene.render.resolution_x = pw
        scene.render.resolution_y = ph
        scene.render.resolution_percentage = 100
        scene.render.image_settings.file_format = "PNG"
        scene.render.image_settings.color_mode = "RGBA"
        scene.view_settings.view_transform = "AgX"
        scene.view_settings.exposure = 0.14

        world = bpy.data.worlds.new(f"QA_S23_World_{idx}")
        scene.world = world
        world.use_nodes = True
        nt = world.node_tree
        nt.nodes.clear()
        bg = nt.nodes.new("ShaderNodeBackground")
        bg.inputs["Color"].default_value = (0.52, 0.72, 0.94, 1.0)
        bg.inputs["Strength"].default_value = 0.88
        out = nt.nodes.new("ShaderNodeOutputWorld")
        nt.links.new(bg.outputs["Background"], out.inputs["Surface"])

        sun_d = bpy.data.lights.new("QA_Sun", type="SUN")
        sun_d.energy = 3.9
        sun_d.angle = math.radians(1.8)
        sun_d.color = (1.0, 0.96, 0.90)
        sun_o = bpy.data.objects.new("QA_Sun", sun_d)
        bpy.context.collection.objects.link(sun_o)
        sun_o.rotation_euler = (math.radians(42.0), math.radians(14.0), math.radians(-30.0))

        # Ground plane at Y = -0.01 m
        bpy.ops.mesh.primitive_plane_add(size=420.0, location=(0.0, 0.0, -0.01))
        gnd = bpy.context.active_object
        gm = bpy.data.materials.new("QA_Ground")
        gm.use_nodes = True
        bsdf_g = gm.node_tree.nodes["Principled BSDF"]
        bsdf_g.inputs["Base Color"].default_value = (0.18, 0.26, 0.14, 1.0) if "foliage" in rel_path else (0.26, 0.25, 0.22, 1.0)
        bsdf_g.inputs["Roughness"].default_value = 0.94
        gnd.data.materials.append(gm)

        full = os.path.join(tku.WORLD_VN_DIR, *rel_path.split("/"))
        bpy.ops.import_scene.gltf(filepath=full)

        # Wire COLOR_0 + alpha scissor 0.45 preview identically to Forward Mobile Godot
        for mat in bpy.data.materials:
            if mat.name == "QA_Ground" or not mat.use_nodes:
                continue
            nt_m = mat.node_tree
            bsdf = next((n for n in nt_m.nodes if n.type == "BSDF_PRINCIPLED"), None)
            if bsdf is None:
                continue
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
        cam_d.clip_end = 700.0
        cam_o = bpy.data.objects.new("QA_Cam", cam_d)
        bpy.context.collection.objects.link(cam_o)
        cam_o.location = tku.g2b(*cam_g)
        direction = tku.g2b(*tgt_g) - cam_o.location
        cam_o.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
        scene.camera = cam_o

        tmp_panel = os.path.join(QA_DIR, f"_tmp_s23_p{idx}.png")
        scene.render.filepath = tmp_panel
        bpy.ops.render.render(write_still=True)

        img = bpy.data.images.load(tmp_panel)
        arr = np.array(img.pixels[:], dtype=np.float32).reshape((ph, pw, 4))
        panels.append(arr)
        bpy.data.images.remove(img)
        try:
            os.remove(tmp_panel)
        except OSError:
            pass

    # Stitch 3x2 grid into 1920x1080 (Blender image buffer is bottom-to-top)
    canvas = np.zeros((1080, 1920, 4), dtype=np.float32)
    canvas[540:1080,    0:640,  :] = panels[0]  # Top-Left: Wet Basalt Cliff
    canvas[540:1080,  640:1280, :] = panels[1]  # Top-Mid: Concrete Buttress Wall
    canvas[540:1080, 1280:1920, :] = panels[2]  # Top-Right: Rainforest Giant Tree
    canvas[  0:540,     0:640,  :] = panels[3]  # Bot-Left: Forested Ridge Massif
    canvas[  0:540,   640:1280, :] = panels[4]  # Bot-Mid: Deo Bao Loc Gateway Gantry
    canvas[  0:540,  1280:1920, :] = panels[5]  # Bot-Right: Foot Rest & Brake-Check Station
    canvas[539:541, :, :] = (0.08, 0.08, 0.08, 1.0)
    canvas[:, 639:641, :] = (0.08, 0.08, 0.08, 1.0)
    canvas[:, 1279:1281, :] = (0.08, 0.08, 0.08, 1.0)

    out_img = bpy.data.images.new("stage23_baoloc_qa", width=1920, height=1080, alpha=True)
    out_img.pixels.foreach_set(canvas.ravel())
    out_img.filepath_raw = QA_SHEET_PATH
    out_img.file_format = "PNG"
    out_img.save()
    bpy.data.images.remove(out_img)
    tku.clear_blender_scene()
    print(f"[QA SHEET] Saved 1920x1080 3x2 Cycles daylight QA sheet -> {QA_SHEET_PATH}")
    return QA_SHEET_PATH


def build_all_stage23a_glbs() -> list:
    print("=== BUILDING 6 STAGE-23A DEO BAO LOC HIGHLAND / PASS GLBs (v0.2.28) ===")
    results = [
        build_01_baoloc_wet_basalt_cliff(),
        build_02_pass_concrete_buttress_wall(),
        build_03_baoloc_rainforest_giant(),
        build_04_baoloc_ridge_massif(),
        build_05_baoloc_foot_gateway_gantry(),
        build_06_baoloc_foot_rest_station(),
    ]
    tku.clear_blender_scene()
    tot_tris = sum(r["tris"] for r in results)
    tot_kb = sum(r["bytes"] for r in results) / 1024.0
    print(f"=== COMPLETE: 6/6 STAGE-23A DEO BAO LOC GLBs | Total Tris={tot_tris:,d} | Disk={tot_kb:.1f} KB ===")
    for r in results:
        ax, ay, az = r["aabb"]["x"], r["aabb"]["y"], r["aabb"]["z"]
        print(
            f"  {os.path.basename(r['path']):42s} | W={ax[1]-ax[0]:6.2f}m H={ay[1]-ay[0]:5.2f}m "
            f"D={az[1]-az[0]:5.2f}m | minY={ay[0]:+.3f} | tris={r['tris']:4d} | {r['bytes']/1024:5.1f} KB"
        )
    return results


if __name__ == "__main__":
    build_all_stage23a_glbs()
    if "--no-qa" not in sys.argv[1:]:
        render_qa_contact_sheet()
