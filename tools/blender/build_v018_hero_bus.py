#!/usr/bin/env python3
"""Blender 5.3 Production Builder for v0.1.8 (BSVN-018) Hero Sleeper Bus, Dual-UV 1P Cockpit,
Curved 20-VIP Limousine Cabin & Baked-AO Exterior Modules.

Outputs strictly inside v0.1.8 Write Whitelist:
  - assets/models/buses/vn_sleeper_40.glb                  (<= 62,000 tris, <= 16 materials, < 5.5 MB, 55/55 nodes)
  - assets/models/buses/modules/mod_cabin_20vip.glb        (20,000 - 28,000 rendered tris, 5 instanced bays, <= 6 mats)
  - assets/models/buses/modules/mod_grille_chrome.glb      (< 1,800 tris)
  - assets/models/buses/modules/mod_grille_sport.glb       (< 1,800 tris)
  - assets/models/buses/modules/mod_sun_visor.glb          (< 1,800 tris)
  - assets/models/buses/modules/mod_led_board.glb          (< 1,800 tris)
  - assets/models/buses/modules/mod_rim_alcoa_front.glb    (< 1,800 tris, baked rim_alcoa_ao.png occlusionTexture)
  - assets/models/buses/modules/mod_rim_alcoa_rear.glb     (< 1,800 tris, baked rim_alcoa_ao.png occlusionTexture)
  - assets/models/buses/modules/mod_rim_standard_front.glb (< 1,800 tris, baked rim_alcoa_ao.png occlusionTexture)
  - assets/models/buses/modules/mod_rim_standard_rear.glb  (< 1,800 tris, baked rim_alcoa_ao.png occlusionTexture)

STRICT INVARIANTS:
  - NEVER touches or reads/overwrites assets/models/buses/staging/*
  - NEVER calls bpy.ops.wm.read_factory_settings()
  - 100% IP-clean (ADR-0006, zero OEM/operator trademarks, zero raw mod diffuse textures, zero emoji)
"""

import json
import math
import os
import struct
import sys
import tempfile
import zipfile
import numpy as np
import bpy
import bmesh
from mathutils import Vector, Matrix, Euler

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
SCS_PATH = os.environ.get(
    "BSVN_SCS_PATH",
    r"c:\Users\Administrator\Downloads\ThacoMobihome2018_20_gi_____ng\ThacoMobihome2018 20 giường.scs",
)

BUS_DIR = os.path.join(REPO_ROOT, "assets", "models", "buses")
MOD_DIR = os.path.join(BUS_DIR, "modules")
INT_TEX_DIR = os.path.join(REPO_ROOT, "assets", "textures", "interior")
VEH_TEX_DIR = os.path.join(REPO_ROOT, "assets", "textures", "vehicles")
LIV_TEX_DIR = os.path.join(REPO_ROOT, "assets", "textures", "liveries")
AUDIT_DIR = os.environ.get("BSVN_V018_AUDIT_DIR", os.path.join(tempfile.gettempdir(), "bsvn_v018_audit"))

OUT_BUS_GLB = os.path.join(BUS_DIR, "vn_sleeper_40.glb")
OUT_CABIN_GLB = os.path.join(MOD_DIR, "mod_cabin_20vip.glb")

# Production PBR Texture Paths (built by tools/blender/build_v018_hero_bus_textures.py)
LIVERY_DEFAULT_PNG = os.path.join(LIV_TEX_DIR, "vn_sleeper_40_default.png")
BUS_BODY_AO_PNG = os.path.join(VEH_TEX_DIR, "bus_body_ao.png")
BUS_BODY_SEAMS_NRM_PNG = os.path.join(VEH_TEX_DIR, "bus_body_seams_normal.png")
TIRE_ALBEDO_JPG = os.path.join(VEH_TEX_DIR, "tire_coach_albedo.jpg")
TIRE_NORMAL_PNG = os.path.join(VEH_TEX_DIR, "tire_coach_normal.png")
RIM_ALCOA_AO_PNG = os.path.join(VEH_TEX_DIR, "rim_alcoa_ao.png")

COCKPIT_AO_UV2_PNG = os.path.join(INT_TEX_DIR, "cockpit_ao_uv2.png")
DASH_WOOD_JPG = os.path.join(INT_TEX_DIR, "mobihome_dash_trim_wood.jpg")
DASH_CARBON_JPG = os.path.join(INT_TEX_DIR, "mobihome_dash_trim_carbon.jpg")
DASH_VINYL_JPG = os.path.join(INT_TEX_DIR, "dash_vinyl_charcoal_tile.jpg")
DASH_VINYL_NRM_PNG = os.path.join(INT_TEX_DIR, "dash_vinyl_normal.png")
SWHEEL_LEATHER_JPG = os.path.join(INT_TEX_DIR, "swheel_leather_tile.jpg")
SWHEEL_LEATHER_NRM_PNG = os.path.join(INT_TEX_DIR, "swheel_leather_normal.png")
DASH_GAUGES_PNG = os.path.join(INT_TEX_DIR, "mobihome_dash_gauges.png")
SWITCHES_PNG = os.path.join(INT_TEX_DIR, "cockpit_switches.png")
CK_MEDIA_PNG = os.path.join(INT_TEX_DIR, "mobihome_cockpit_media.png")
CAB_FLOOR_JPG = os.path.join(INT_TEX_DIR, "mobihome_cab_floor.jpg")
VN_LED_PALETTE_PNG = os.path.join(INT_TEX_DIR, "mobihome_vn_led_palette.png")
LED_ROUTE_PNG = os.path.join(INT_TEX_DIR, "led_route_dalat.png")

VIP_POD_SHELL_JPG = os.path.join(INT_TEX_DIR, "vip_pod_shell.jpg")
VIP_LEATHER_JPG = os.path.join(INT_TEX_DIR, "vip_leather_quilt.jpg")
VIP_CARPET_JPG = os.path.join(INT_TEX_DIR, "vip_carpet_curtain.jpg")
VIP_CEILING_JPG = os.path.join(INT_TEX_DIR, "vip_suede_ceiling.jpg")

# Exact Metric Coach Normalization Transform (Forward -Z, Right +X, Up +Y, Tires flush Y=0.0)
SX = 2.500 / 2.636
SY = 0.985
SZ = 0.989
OX = 0.0
OY = 0.510 - 0.5644 * SY
OZ = -3.350 - (-3.531 * SZ)

LOC_INTERIOR = np.array([-0.6384, 2.0973, -4.7967], dtype=np.float64)
LOC_MIRROR = np.array([0.0, 2.7216, -5.0587], dtype=np.float64)
EYE_1P = Vector((-0.68, 2.28, -4.24))

# v0.1.8 Ergonomic Alignment: guarantees >= +15 px clearance between SteeringWheel top rim and Dash_LCD_Surface!
DASH_SHIFT = np.array([-0.025, +0.210, +0.150], dtype=np.float64)
SW_SHIFT = np.array([-0.065, +0.010, +0.220], dtype=np.float64)


# ---------------------------------------------------------------------------
# Coordinate, Scene & Dual-UV Helpers
# ---------------------------------------------------------------------------
def g2b(gx: float, gy: float, gz: float) -> Vector:
    return Vector((gx, -gz, gy))


def b2g(v: Vector) -> Vector:
    return Vector((v.x, v.z, -v.y))


def norm_arr(pos: np.ndarray, offset_raw=None) -> np.ndarray:
    p = pos.astype(np.float64)
    if offset_raw is not None:
        p = p + offset_raw
    out = np.empty_like(p)
    out[:, 0] = p[:, 0] * SX + OX
    out[:, 1] = p[:, 1] * SY + OY
    out[:, 2] = p[:, 2] * SZ + OZ
    return out


def clear_scene_safely() -> None:
    if bpy.context.mode != "OBJECT":
        try:
            bpy.ops.object.mode_set(mode="OBJECT")
        except Exception:
            pass
    for obj in list(bpy.data.objects):
        bpy.data.objects.remove(obj, do_unlink=True)
    for col in (bpy.data.meshes, bpy.data.materials, bpy.data.images,
                bpy.data.lights, bpy.data.cameras, bpy.data.curves):
        for item in list(col):
            if item.users == 0:
                col.remove(item)


def load_image_packed(filepath: str, colorspace: str = "sRGB"):
    if not os.path.isfile(filepath):
        raise FileNotFoundError(f"Required texture missing: {filepath}")
    img = bpy.data.images.load(filepath, check_existing=False)
    img.name = os.path.splitext(os.path.basename(filepath))[0]
    try:
        img.colorspace_settings.name = colorspace
    except Exception:
        pass
    try:
        img.pack()
    except Exception:
        pass
    return img


def ensure_dual_uv_layers(bm: bmesh.types.BMesh):
    """Ensure BMesh carries exact ('UVMap', 'UVMap_AO') in slot order [0, 1] for glTF TEXCOORD_0 + TEXCOORD_1."""
    uv0 = bm.loops.layers.uv.get("UVMap")
    if uv0 is None:
        if len(bm.loops.layers.uv) > 0:
            uv0 = bm.loops.layers.uv[0]
            uv0.name = "UVMap"
        else:
            uv0 = bm.loops.layers.uv.new("UVMap")
    uv1 = bm.loops.layers.uv.get("UVMap_AO")
    if uv1 is None:
        uv1 = bm.loops.layers.uv.new("UVMap_AO")
    return uv0, uv1


def map_int_ab_to_uv2(u_pmg: float, v_pmg: float) -> tuple:
    """Map raw int_ab.dds PMG UV0 into Region A (top-left 840x840) of cockpit_ao_uv2.png."""
    u = max(0.0, min(1.0, float(u_pmg))) * (840.0 / 1024.0)
    v = 1.0 - max(0.0, min(1.0, float(v_pmg))) * (840.0 / 1024.0)
    return (u, v)


def map_volang_ab_to_uv2(u_pmg: float, v_pmg: float) -> tuple:
    """Map raw volang_ab.dds PMG UV0 [0.16..0.70]x[0.68..0.95] into Region B (bottom 832x152) of cockpit_ao_uv2.png."""
    un = max(0.0, min(1.0, (float(u_pmg) - 0.16) / (0.70 - 0.16)))
    vn = max(0.0, min(1.0, (float(v_pmg) - 0.68) / (0.95 - 0.68)))
    u = (8.0 + un * 832.0) / 1024.0
    v = 1.0 - (864.0 + vn * 152.0) / 1024.0
    return (u, v)


def map_seal_height_to_uv2(gp) -> tuple:
    """Map unbaked custom cockpit/seat/headliner vertices into non-overlapping Region C [0.88..0.96]^2."""
    ux = max(0.0, min(1.0, (float(gp[0]) + 1.20) / 2.40))
    vy = max(0.0, min(1.0, (float(gp[1]) - 1.15) / 1.95))
    return (0.88 + 0.08 * ux, 0.88 + 0.08 * vy)


def dash_detail_uv0(gp, gn, scale: float = 6.0) -> tuple:
    """Continuous seam-free high-density metric surface projection (~5.5-7.5 repeats/m) across curved 40-deg dash."""
    if abs(float(gn[0])) > 0.72:
        return (float(gp[2]) * scale, float(gp[1]) * scale)
    return (float(gp[0]) * scale, (float(gp[1]) * 0.72 - float(gp[2]) * 0.69) * scale)


# ---------------------------------------------------------------------------
# Deterministic Post-Export Binary glTF 2.0 Occlusion & Normal Scale Patcher
# ---------------------------------------------------------------------------
def patch_glb_pbr_maps(glb_path: str, occlusion_bindings: dict, normal_scales: dict = None) -> None:
    """Embed lossless PNG AO maps into GLB BIN chunk and wire glTF 2.0 material.occlusionTexture
    (with explicit texCoord 0 or 1 and strength 1.0) plus optional normalTexture.scale overrides.
    """
    with open(glb_path, "rb") as f:
        raw = f.read()
    magic, version, _tot = struct.unpack_from("<4sII", raw, 0)
    assert magic == b"glTF" and version == 2, f"Invalid GLB header in {glb_path}"
    j_len, j_type = struct.unpack_from("<I4s", raw, 12)
    assert j_type == b"JSON"
    gltf = json.loads(raw[20:20 + j_len].decode("utf-8"))
    b_off = 20 + j_len
    bin_arr = bytearray()
    if b_off + 8 <= len(raw):
        b_len, b_type = struct.unpack_from("<I4s", raw, b_off)
        if b_type == b"BIN\x00":
            bin_arr.extend(raw[b_off + 8:b_off + 8 + b_len])

    gltf.setdefault("bufferViews", [])
    gltf.setdefault("images", [])
    gltf.setdefault("textures", [])
    if not gltf.get("samplers"):
        gltf["samplers"] = [{"magFilter": 9729, "minFilter": 9987, "wrapS": 10497, "wrapT": 10497}]

    ao_tex_cache = {}

    def get_or_embed_png_texture(png_path: str) -> int:
        abspath = os.path.abspath(png_path)
        if abspath in ao_tex_cache:
            return ao_tex_cache[abspath]
        with open(abspath, "rb") as pf:
            pbytes = pf.read()
        while len(bin_arr) % 4 != 0:
            bin_arr.append(0)
        byte_off = len(bin_arr)
        bin_arr.extend(pbytes)
        while len(bin_arr) % 4 != 0:
            bin_arr.append(0)

        bv_idx = len(gltf["bufferViews"])
        gltf["bufferViews"].append({
            "buffer": 0,
            "byteOffset": byte_off,
            "byteLength": len(pbytes),
        })
        stem = os.path.splitext(os.path.basename(abspath))[0]
        img_idx = len(gltf["images"])
        gltf["images"].append({
            "bufferView": bv_idx,
            "mimeType": "image/png",
            "name": stem,
        })
        tex_idx = len(gltf["textures"])
        gltf["textures"].append({
            "sampler": 0,
            "source": img_idx,
            "name": stem,
        })
        ao_tex_cache[abspath] = tex_idx
        return tex_idx

    for mat in gltf.get("materials", []):
        mname = mat.get("name", "")
        if mname in occlusion_bindings:
            png_p, uv_idx, strength = occlusion_bindings[mname]
            t_idx = get_or_embed_png_texture(png_p)
            mat["occlusionTexture"] = {
                "index": t_idx,
                "texCoord": int(uv_idx),
                "strength": float(strength),
            }
        if normal_scales and mname in normal_scales and "normalTexture" in mat:
            mat["normalTexture"]["scale"] = float(normal_scales[mname])
            mat["normalTexture"].setdefault("texCoord", 0)

    if gltf.get("buffers"):
        gltf["buffers"][0]["byteLength"] = len(bin_arr)

    j_bytes = json.dumps(gltf, separators=(",", ":")).encode("utf-8")
    while len(j_bytes) % 4 != 0:
        j_bytes += b" "
    while len(bin_arr) % 4 != 0:
        bin_arr.append(0)

    total_len = 12 + 8 + len(j_bytes) + 8 + len(bin_arr)
    with open(glb_path, "wb") as wf:
        wf.write(struct.pack("<4sII", b"glTF", 2, total_len))
        wf.write(struct.pack("<I4s", len(j_bytes), b"JSON"))
        wf.write(j_bytes)
        wf.write(struct.pack("<I4s", len(bin_arr), b"BIN\x00"))
        wf.write(bin_arr)


# ---------------------------------------------------------------------------
# Verified SCS PMG v0x12 / v0x13 Binary Decoder
# ---------------------------------------------------------------------------
def decode_pmg_piece(data: bytes, piece_idx: int, uv_channel: int = 0):
    piece_cnt = struct.unpack_from("<i", data, 4)[0]
    piece_off, str_off = struct.unpack_from("<II", data, 0x48)
    stride = (str_off - piece_off) // piece_cnt
    base = piece_off + piece_idx * stride
    edges, verts, _uv_mask, uv_ch, p_bones, _mat_idx = struct.unpack_from("<iiIiii", data, base)
    pos_off, nrm_off, uv_off, rgba_off, rgba2_off, tan_off, idx_o = struct.unpack_from("<7i", data, base + 64)

    ch = min(uv_channel, max(0, uv_ch - 1))
    pos = np.zeros((verts, 3), dtype=np.float32)
    nrm = np.zeros((verts, 3), dtype=np.float32)
    uv = np.zeros((verts, 2), dtype=np.float32)

    if p_bones == 0:
        vstride = (12 + 12
                   + (4 if rgba_off != -1 else 0)
                   + (4 if rgba2_off != -1 else 0)
                   + (uv_ch * 8 if uv_off != -1 else 0)
                   + (16 if tan_off != -1 else 0))
        for vi in range(verts):
            pos[vi] = struct.unpack_from("<3f", data, pos_off + vi * vstride)
            nrm[vi] = struct.unpack_from("<3f", data, nrm_off + vi * vstride)
            if uv_off != -1 and uv_ch > 0:
                uv[vi] = struct.unpack_from("<2f", data, uv_off + vi * vstride + ch * 8)
    else:
        pos = np.frombuffer(data, dtype="<f4", count=verts * 3, offset=pos_off).reshape(verts, 3).copy()
        nrm = np.frombuffer(data, dtype="<f4", count=verts * 3, offset=nrm_off).reshape(verts, 3).copy()
        if uv_off != -1 and uv_ch > 0:
            uv_all = np.frombuffer(data, dtype="<f4", count=uv_ch * verts * 2, offset=uv_off).reshape(uv_ch, verts, 2)
            uv = uv_all[ch, :, :].copy()

    tris = np.frombuffer(data, dtype="<u2", count=edges, offset=idx_o).reshape(-1, 3).copy()
    return pos, nrm, uv, tris


def add_pmg_piece_to_bmesh(
    bm: bmesh.types.BMesh,
    pos_g: np.ndarray,
    uv_pmg: np.ndarray,
    tris: np.ndarray,
    mat_idx: int = 0,
    keep_tri_fn=None,
    flip_winding: bool = True,
    use_pmg_uv: bool = True,
    origin_g=(0.0, 0.0, 0.0),
    uv_override_fn=None,
    uv2_fn=None,
    nrm_g: np.ndarray = None,
) -> list:
    """Append decoded normalized PMG geometry into BMesh with optional second UV layer (UVMap_AO)."""
    if uv2_fn is not None:
        uv_layer, uv2_layer = ensure_dual_uv_layers(bm)
    else:
        uv_layer = bm.loops.layers.uv.verify()
        uv2_layer = None
    ox, oy, oz = origin_g

    if keep_tri_fn is not None:
        keep_mask = np.zeros(len(tris), dtype=bool)
        for ti, (i0, i1, i2) in enumerate(tris):
            c = (pos_g[i0] + pos_g[i1] + pos_g[i2]) / 3.0
            if keep_tri_fn(c, pos_g[i0], pos_g[i1], pos_g[i2]):
                keep_mask[ti] = True
        tris = tris[keep_mask]
    if len(tris) == 0:
        return []

    used_idx = np.unique(tris)
    vmap = {}
    for vi in used_idx:
        px, py, pz = pos_g[vi]
        vmap[int(vi)] = bm.verts.new(g2b(float(px - ox), float(py - oy), float(pz - oz)))

    faces = []
    seen_f = set()
    for i0, i1, i2 in tris:
        a, b, c = int(i0), int(i1), int(i2)
        if a == b or b == c or c == a:
            continue
        tri_seq = (a, c, b) if flip_winding else (a, b, c)
        key = frozenset(tri_seq)
        if key in seen_f:
            continue
        seen_f.add(key)
        try:
            f = bm.faces.new((vmap[tri_seq[0]], vmap[tri_seq[1]], vmap[tri_seq[2]]))
        except ValueError:
            continue
        f.material_index = mat_idx
        if nrm_g is not None:
            vn = nrm_g[tri_seq[0]] + nrm_g[tri_seq[1]] + nrm_g[tri_seq[2]]
            gn = b2g(f.normal)
            if gn.x * vn[0] + gn.y * vn[1] + gn.z * vn[2] < -1e-4:
                f.normal_flip()
        for lp, idx_v in zip(f.loops, tri_seq):
            if uv_override_fn is not None:
                nv = nrm_g[idx_v] if nrm_g is not None else (0.0, 1.0, 0.0)
                lp[uv_layer].uv = uv_override_fn(pos_g[idx_v], nv)
            elif use_pmg_uv:
                lp[uv_layer].uv = (float(uv_pmg[idx_v, 0]), 1.0 - float(uv_pmg[idx_v, 1]))
            if uv2_layer is not None:
                lp[uv2_layer].uv = uv2_fn(pos_g[idx_v], uv_pmg[idx_v])
        faces.append(f)
    return faces


def decimate_object_preserving_uv(obj: bpy.types.Object, ratio: float, delimit_uv: bool = True,
                                  weld_dist: float = 0.0, weighted_normals: bool = False) -> int:
    bpy.context.view_layer.objects.active = obj
    if weld_dist > 0.0:
        w = obj.modifiers.new("WeldClean", type="WELD")
        w.merge_threshold = weld_dist
        bpy.ops.object.modifier_apply(modifier=w.name)
    if ratio < 0.995:
        d = obj.modifiers.new("MobileDecimate", type="DECIMATE")
        d.decimate_type = "COLLAPSE"
        d.ratio = max(0.015, min(1.0, ratio))
        d.use_collapse_triangulate = True
        if delimit_uv:
            try:
                d.delimit = {"UV"}
            except Exception:
                pass
        bpy.ops.object.modifier_apply(modifier=d.name)
    obj.data.polygons.foreach_set("use_smooth", [True] * len(obj.data.polygons))
    obj.data.update()
    if weighted_normals:
        try:
            wn = obj.modifiers.new("WeightedNormal", type="WEIGHTED_NORMAL")
            wn.weight = 50
            wn.keep_sharp = True
            bpy.ops.object.modifier_apply(modifier=wn.name)
        except Exception:
            pass
    obj.data.calc_loop_triangles()
    return len(obj.data.loop_triangles)


def join_temp_objects(objs: list, final_name: str, godot_origin=(0.0, 0.0, 0.0),
                      weighted_normals: bool = False) -> bpy.types.Object:
    valid = [o for o in objs if o is not None and o.type == "MESH" and len(o.data.polygons) > 0]
    assert valid, f"No valid meshes to join for {final_name}"
    bpy.ops.object.select_all(action="DESELECT")
    for o in valid:
        o.select_set(True)
    bpy.context.view_layer.objects.active = valid[0]
    if len(valid) > 1:
        bpy.ops.object.join()
    out = bpy.context.active_object
    out.name = final_name
    out.data.name = final_name
    out.location = g2b(*godot_origin)
    if weighted_normals:
        try:
            wn = out.modifiers.new("WeightedNormal", type="WEIGHTED_NORMAL")
            wn.weight = 50
            wn.keep_sharp = True
            bpy.ops.object.modifier_apply(modifier=wn.name)
        except Exception:
            pass
    return out


# ---------------------------------------------------------------------------
# Procedural BMesh Primitives
# ---------------------------------------------------------------------------
def get_vcol_layer(bm: bmesh.types.BMesh):
    layer = bm.loops.layers.color.get("Col")
    if layer is None:
        layer = bm.loops.layers.color.new("Col")
    return layer


def bm_add_box_g(bm, center_g, size_g, mat_idx=0, bevel_w=0.0, bevel_segs=1, vcol=None, rot_x_deg=0.0) -> list:
    sx, sy, sz = size_g
    rot_m = Matrix.Rotation(math.radians(rot_x_deg), 4, "X") if abs(rot_x_deg) > 1e-4 else Matrix.Identity(4)
    mat_t = Matrix.Translation(g2b(*center_g)) @ rot_m @ Matrix.Diagonal((sx, sz, sy, 1.0))
    ret = bmesh.ops.create_cube(bm, size=1.0, matrix=mat_t)
    verts = ret["verts"]
    faces = list({f for v in verts for f in v.link_faces})
    edges = list({e for v in verts for e in v.link_edges})
    if bevel_w > 0.0:
        bev = bmesh.ops.bevel(bm, geom=edges, offset=bevel_w, segments=bevel_segs,
                              affect="EDGES", clamp_overlap=True)
        all_verts = {v for v in verts if v.is_valid} | set(bev.get("verts", []))
        faces = list({f for v in all_verts for f in v.link_faces if f.is_valid} | set(bev.get("faces", [])))
    for f in faces:
        if f.is_valid:
            f.material_index = mat_idx
    if vcol is not None:
        col_layer = get_vcol_layer(bm)
        for f in faces:
            if f.is_valid:
                for lp in f.loops:
                    lp[col_layer] = vcol
    return faces


def bm_add_cyl_g(bm, center_g, r1, r2, depth, axis_g="Y", segs=18, mat_idx=0,
                 cap_ends=True, vcol=None, rot_x_deg=0.0) -> list:
    if axis_g == "Y":
        rot = Matrix.Identity(4)
    elif axis_g == "X":
        rot = Matrix.Rotation(math.radians(90.0), 4, "Y")
    else:
        rot = Matrix.Rotation(math.radians(90.0), 4, "X")
    if abs(rot_x_deg) > 1e-4:
        rot = Matrix.Rotation(math.radians(rot_x_deg), 4, "X") @ rot
    mat_t = Matrix.Translation(g2b(*center_g)) @ rot
    ret = bmesh.ops.create_cone(
        bm, cap_ends=cap_ends, cap_tris=False, segments=segs,
        radius1=r1, radius2=r2, depth=depth, matrix=mat_t
    )
    faces = list({f for v in ret["verts"] for f in v.link_faces})
    for f in faces:
        f.material_index = mat_idx
    if vcol is not None:
        col_layer = get_vcol_layer(bm)
        for f in faces:
            for lp in f.loops:
                lp[col_layer] = vcol
    return faces


def bm_add_ring_bezel_g(bm, center_g, r_outer: float, r_inner: float, depth: float,
                        tilt_x_deg: float = 0.0, segs: int = 28, mat_idx: int = 0) -> list:
    """Create a 3D circular beveled instrument dial / projector bezel ring in Godot local XY tilted by tilt_x_deg."""
    cx, cy, cz = center_g
    tr = math.radians(tilt_x_deg)
    ct, st = math.cos(tr), math.sin(tr)
    rm = 0.5 * (r_outer + r_inner)
    # 4-point cross-section (inner back -> inner front -> outer front -> outer back)
    prof = [
        (r_inner, -depth * 0.5),
        (r_inner + (r_outer - r_inner) * 0.18, +depth * 0.5),
        (rm + (r_outer - rm) * 0.75, +depth * 0.5),
        (r_outer, -depth * 0.5),
    ]
    rings = []
    for s in range(segs):
        a = 2.0 * math.pi * s / segs
        ca, sa = math.cos(a), math.sin(a)
        ring = []
        for rp, zp in prof:
            lx, ly, lz = ca * rp, sa * rp, zp
            # Rotate around Godot +X by tilt_x_deg
            gy = ly * ct - lz * st
            gz = ly * st + lz * ct
            ring.append(bm.verts.new(g2b(cx + lx, cy + gy, cz + gz)))
        rings.append(ring)
    faces = []
    for s in range(segs):
        sn = (s + 1) % segs
        for j in range(4):
            jn = (j + 1) % 4
            f = bm.faces.new((rings[s][j], rings[sn][j], rings[sn][jn], rings[s][jn]))
            f.material_index = mat_idx
            faces.append(f)
    return faces


def bm_add_quad_g(bm, pts_g: list, mat_idx=0, uvs=None, vcol=None):
    verts = [bm.verts.new(g2b(*p)) for p in pts_g]
    face = bm.faces.new(verts)
    face.material_index = mat_idx
    if uvs is not None:
        uv_layer = bm.loops.layers.uv.get("UVMap") or bm.loops.layers.uv.verify()
        for lp, uv in zip(face.loops, uvs):
            lp[uv_layer].uv = uv
    if vcol is not None:
        col_layer = get_vcol_layer(bm)
        for lp in face.loops:
            lp[col_layer] = vcol
    return face


def bm_add_tube_g(bm, pts_g: list, radii, segs=10, mat_idx=0, cap=True, vcol=None) -> list:
    pts_b = [g2b(*p) for p in pts_g]
    rings = []
    for i, p in enumerate(pts_b):
        r = radii[i] if isinstance(radii, (list, tuple)) else radii
        if i == 0:
            tan = (pts_b[1] - pts_b[0]).normalized()
        elif i == len(pts_b) - 1:
            tan = (pts_b[-1] - pts_b[-2]).normalized()
        else:
            tan = ((pts_b[i + 1] - pts_b[i]).normalized() + (pts_b[i] - pts_b[i - 1]).normalized()).normalized()
        up = Vector((0.0, 0.0, 1.0)) if abs(tan.z) < 0.92 else Vector((1.0, 0.0, 0.0))
        side = tan.cross(up).normalized()
        up2 = side.cross(tan).normalized()
        ring = [bm.verts.new(p + (side * math.cos(2.0 * math.pi * s / segs) +
                                  up2 * math.sin(2.0 * math.pi * s / segs)) * r) for s in range(segs)]
        rings.append(ring)
    faces = []
    col_layer = get_vcol_layer(bm) if vcol is not None else None
    for i in range(len(rings) - 1):
        r0, r1 = rings[i], rings[i + 1]
        for s in range(segs):
            sn = (s + 1) % segs
            f = bm.faces.new((r0[s], r0[sn], r1[sn], r1[s]))
            f.material_index = mat_idx
            faces.append(f)
            if col_layer:
                for lp in f.loops:
                    lp[col_layer] = vcol
    if cap and len(rings) >= 2:
        for ring, rev in ((rings[0], True), (rings[-1], False)):
            f = bm.faces.new(list(reversed(ring)) if rev else ring)
            f.material_index = mat_idx
            faces.append(f)
            if col_layer:
                for lp in f.loops:
                    lp[col_layer] = vcol
    return faces


def bm_loft_g(bm, profile_fn, samples: list, mat_idx=0, closed=False, flip=False, vcol=None) -> list:
    rings = [[bm.verts.new(g2b(*p)) for p in profile_fn(s)] for s in samples]
    faces = []
    col_layer = get_vcol_layer(bm) if vcol is not None else None
    for i in range(len(rings) - 1):
        r0, r1 = rings[i], rings[i + 1]
        n = len(r0)
        limit = n if closed else n - 1
        for j in range(limit):
            jn = (j + 1) % n
            quad = (r0[j], r1[j], r1[jn], r0[jn]) if flip else (r0[j], r0[jn], r1[jn], r1[j])
            try:
                f = bm.faces.new(quad)
                f.material_index = mat_idx
                faces.append(f)
                if col_layer:
                    for lp in f.loops:
                        lp[col_layer] = vcol
            except ValueError:
                pass
    return faces


def catmull_rom_pts(ctrl: list, steps_per_seg: int = 5) -> list:
    pts = [Vector(p) for p in ctrl]
    out = []
    n = len(pts)
    for i in range(n - 1):
        p0 = pts[max(0, i - 1)]
        p1 = pts[i]
        p2 = pts[i + 1]
        p3 = pts[min(n - 1, i + 2)]
        for s in range(steps_per_seg):
            t = s / float(steps_per_seg)
            t2, t3 = t * t, t * t * t
            v = 0.5 * ((2.0 * p1) + (-p0 + p2) * t +
                       (2.0 * p0 - 5.0 * p1 + 4.0 * p2 - p3) * t2 +
                       (-p0 + 3.0 * p1 - 3.0 * p2 + p3) * t3)
            out.append((v.x, v.y, v.z))
    out.append(ctrl[-1])
    return out


def box_project_uvs(bm: bmesh.types.BMesh, scale: float = 1.0, skip_mat_indices=None,
                    populate_uv2_seal: bool = False) -> None:
    if populate_uv2_seal:
        uv_layer, uv2_layer = ensure_dual_uv_layers(bm)
    else:
        uv_layer = bm.loops.layers.uv.get("UVMap") or bm.loops.layers.uv.verify()
        uv2_layer = None
    skip = set(skip_mat_indices or ())
    bm.normal_update()
    for f in bm.faces:
        if uv2_layer is not None:
            for lp in f.loops:
                gp = b2g(lp.vert.co)
                lp[uv2_layer].uv = map_seal_height_to_uv2((gp.x, gp.y, gp.z))
        if f.material_index in skip:
            continue
        n = f.normal
        ax, ay, az = abs(n.x), abs(n.y), abs(n.z)
        for lp in f.loops:
            co = lp.vert.co
            if ax >= ay and ax >= az:
                lp[uv_layer].uv = (co.y * scale, co.z * scale)
            elif ay >= ax and ay >= az:
                lp[uv_layer].uv = (co.x * scale, co.z * scale)
            else:
                lp[uv_layer].uv = (co.x * scale, co.y * scale)


def create_mesh_obj(name: str, bm: bmesh.types.BMesh, materials: list,
                    godot_origin=(0.0, 0.0, 0.0), godot_rot_deg=(0.0, 0.0, 0.0),
                    smooth: bool = True, recalc_normals: bool = True,
                    weighted_normals: bool = False) -> bpy.types.Object:
    if recalc_normals:
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    mesh.polygons.foreach_set("use_smooth", [smooth] * len(mesh.polygons))
    mesh.update()
    for m in materials:
        mesh.materials.append(m)
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    obj.location = g2b(*godot_origin)
    rx, ry, rz = [math.radians(a) for a in godot_rot_deg]
    obj.rotation_mode = "XYZ"
    obj.rotation_euler = Euler((rx, -rz, ry), "XYZ")
    if weighted_normals and smooth:
        try:
            mod = obj.modifiers.new("WeightedNormal", type="WEIGHTED_NORMAL")
            mod.weight = 50
            mod.keep_sharp = True
            bpy.context.view_layer.objects.active = obj
            bpy.ops.object.modifier_apply(modifier=mod.name)
        except Exception:
            pass
    return obj


def create_socket_empty(name: str, godot_pos, godot_rot_deg=(0.0, 0.0, 0.0)) -> bpy.types.Object:
    emp = bpy.data.objects.new(name, None)
    emp.empty_display_type = "ARROWS"
    emp.empty_display_size = 0.25
    bpy.context.collection.objects.link(emp)
    emp.location = g2b(*godot_pos)
    rx, ry, rz = [math.radians(a) for a in godot_rot_deg]
    emp.rotation_mode = "XYZ"
    emp.rotation_euler = Euler((rx, -rz, ry), "XYZ")
    return emp


def bm_add_vn_license_plate(bm, center_g, facing_z_sgn: float, m_frame: int, m_yellow: int, m_text: int):
    cx, cy, cz = center_g
    bm_add_box_g(bm, (cx, cy, cz), (0.460, 0.122, 0.014), mat_idx=m_frame, bevel_w=0.003, bevel_segs=1)
    yellow_lin = (0.888, 0.584, 0.018, 1.0)
    bm_add_box_g(bm, (cx, cy, cz + facing_z_sgn * 0.006), (0.432, 0.100, 0.006), mat_idx=m_yellow, vcol=yellow_lin)
    glyphs = {
        "5": [(0.05, 0.88, 0.95, 1.00), (0.05, 0.48, 0.22, 1.00), (0.05, 0.46, 0.92, 0.58),
              (0.78, 0.00, 0.95, 0.56), (0.05, 0.00, 0.95, 0.13)],
        "1": [(0.42, 0.00, 0.62, 1.00), (0.18, 0.78, 0.58, 0.94), (0.20, 0.00, 0.82, 0.12)],
        "B": [(0.05, 0.00, 0.23, 1.00), (0.05, 0.88, 0.84, 1.00), (0.05, 0.46, 0.84, 0.58),
              (0.05, 0.00, 0.86, 0.12), (0.72, 0.52, 0.90, 0.94), (0.76, 0.06, 0.95, 0.52)],
        "-": [(0.15, 0.43, 0.85, 0.57)],
        "2": [(0.05, 0.88, 0.95, 1.00), (0.78, 0.48, 0.95, 0.96), (0.05, 0.44, 0.95, 0.57),
              (0.05, 0.00, 0.22, 0.52), (0.05, 0.00, 0.95, 0.13)],
        "0": [(0.06, 0.00, 0.24, 1.00), (0.76, 0.00, 0.94, 1.00),
              (0.06, 0.88, 0.94, 1.00), (0.06, 0.00, 0.94, 0.12)],
        "8": [(0.06, 0.00, 0.24, 1.00), (0.76, 0.00, 0.94, 1.00),
              (0.06, 0.88, 0.94, 1.00), (0.06, 0.44, 0.94, 0.56), (0.06, 0.00, 0.94, 0.12)],
    }
    plate_str = "51B-20888"
    total_w = 0.382
    step_x = total_w / len(plate_str)
    ch_w, ch_h = step_x * 0.78, 0.066
    z_txt = cz + facing_z_sgn * 0.011
    lr_dir = 1.0 if facing_z_sgn > 0 else -1.0
    for idx, ch in enumerate(plate_str):
        c_left = -total_w * 0.5 + idx * step_x + (step_x - ch_w) * 0.5
        for u0, v0, u1, v1 in glyphs[ch]:
            bw = max(0.003, (u1 - u0) * ch_w)
            bh = max(0.003, (v1 - v0) * ch_h)
            px = cx + lr_dir * (c_left + (u0 + u1) * 0.5 * ch_w)
            py = cy + ((v0 + v1) * 0.5 - 0.5) * ch_h
            bm_add_box_g(bm, (px, py, z_txt), (bw, bh, 0.004), mat_idx=m_text)


# ---------------------------------------------------------------------------
# Exactly 16 Calibrated Mobile PBR Materials for Base v0.1.8 Bus (<= 16)
# ---------------------------------------------------------------------------
def make_bus_materials() -> dict:
    mats = {}

    def new_pbr(name, base_color=(0.5, 0.5, 0.5, 1.0), metallic=0.0, roughness=0.5,
                alpha=1.0, emission=None, emission_strength=0.0, use_vcol=False,
                image_path=None, normal_path=None, normal_strength=0.40, double_sided=False):
        mat = bpy.data.materials.new(name=name)
        mat.use_nodes = True
        nt = mat.node_tree
        nt.nodes.clear()
        out = nt.nodes.new("ShaderNodeOutputMaterial")
        bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
        nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

        bsdf.inputs["Base Color"].default_value = base_color
        bsdf.inputs["Metallic"].default_value = metallic
        bsdf.inputs["Roughness"].default_value = roughness
        bsdf.inputs["Alpha"].default_value = alpha

        if image_path and os.path.isfile(image_path):
            tex = nt.nodes.new("ShaderNodeTexImage")
            tex.image = load_image_packed(image_path, "sRGB")
            nt.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
            if emission_strength > 0.0:
                nt.links.new(tex.outputs["Color"], bsdf.inputs["Emission Color"])
                bsdf.inputs["Emission Strength"].default_value = emission_strength
        elif use_vcol:
            attr = nt.nodes.new("ShaderNodeAttribute")
            attr.attribute_name = "Col"
            nt.links.new(attr.outputs["Color"], bsdf.inputs["Base Color"])
            if emission_strength > 0.0:
                nt.links.new(attr.outputs["Color"], bsdf.inputs["Emission Color"])
                bsdf.inputs["Emission Strength"].default_value = emission_strength
        elif emission is not None and emission_strength > 0.0:
            bsdf.inputs["Emission Color"].default_value = emission
            bsdf.inputs["Emission Strength"].default_value = emission_strength

        if normal_path and os.path.isfile(normal_path):
            ntex = nt.nodes.new("ShaderNodeTexImage")
            ntex.image = load_image_packed(normal_path, "Non-Color")
            nmap = nt.nodes.new("ShaderNodeNormalMap")
            nmap.inputs["Strength"].default_value = normal_strength
            nt.links.new(ntex.outputs["Color"], nmap.inputs["Color"])
            nt.links.new(nmap.outputs["Normal"], bsdf.inputs["Normal"])

        mat.use_backface_culling = not double_sided
        mats[name] = mat
        return mat

    # 1. Custom Livery Clearcoat Body Shell + Livery-Independent Body Seams Normal (scale 0.65) + Body AO (patched UV0!)
    new_pbr("livery_body", base_color=(1.0, 1.0, 1.0, 1.0), metallic=0.24, roughness=0.20,
            image_path=LIVERY_DEFAULT_PNG, normal_path=BUS_BODY_SEAMS_NRM_PNG, normal_strength=0.65, double_sided=True)
    # 2. Satin Automotive Charcoal Rubber, Ceramic-Frit Borders & Window Gaskets
    new_pbr("mat_trim_dark", base_color=(0.092, 0.098, 0.110, 1.0), metallic=0.05, roughness=0.58)
    # 3. Polished Chrome & Satin Alloy
    new_pbr("mat_chrome_alloy", base_color=(0.86, 0.88, 0.91, 1.0), metallic=0.92, roughness=0.14)
    # 4. Crystal-Clear Panoramic Front Windshield, Driver Window, Door Glass & Projector Domes
    new_pbr("glass_windshield", base_color=(0.76, 0.86, 0.90, 1.0), metallic=0.08, roughness=0.04,
            alpha=0.14, double_sided=True)
    # 5. Sleek BUSSID-Style Glossy Dark Panoramic Side & Rear Tinted Glazing
    new_pbr("glass_tinted", base_color=(0.024, 0.042, 0.058, 1.0), metallic=0.18, roughness=0.04,
            alpha=0.78, double_sided=True)
    # 6. Multi-Color VN Night Side-Trim, Skirt Markers & Underbody LED Glow
    new_pbr("mat_vn_led_glow", base_color=(1.0, 1.0, 1.0, 1.0), metallic=0.04, roughness=0.18,
            image_path=VN_LED_PALETTE_PNG, emission_strength=2.8, double_sided=True)
    # 7. Dual-UV Soft-Touch Micro-Pebble Charcoal Dashboard (TEXCOORD_0 tile + TEXCOORD_1 cockpit_ao_uv2.png!)
    new_pbr("mat_interior_dash", base_color=(1.0, 1.0, 1.0, 1.0), metallic=0.02, roughness=0.54,
            image_path=DASH_VINYL_JPG, normal_path=DASH_VINYL_NRM_PNG, normal_strength=0.42, double_sided=True)
    # 8. Dual-UV Swappable Burled Walnut / 2x2 Twill Carbon Dash Trim (TEXCOORD_0 tile + TEXCOORD_1 cockpit_ao_uv2.png!)
    new_pbr("mat_dash_trim", base_color=(1.0, 1.0, 1.0, 1.0), metallic=0.04, roughness=0.24,
            image_path=DASH_WOOD_JPG, double_sided=True)
    # 9. Upgraded 6-Dial Instrument Cluster Face (Speed, RPM + Fuel, Temp, Air 1, Air 2)
    new_pbr("mat_dash_gauges", base_color=(1.0, 1.0, 1.0, 1.0), metallic=0.0, roughness=0.24,
            image_path=DASH_GAUGES_PNG, emission_strength=0.68, double_sided=True)
    # 10. Low-Profile Commercial DIN Rocker Switch Faces
    new_pbr("mat_cockpit_switches", base_color=(1.0, 1.0, 1.0, 1.0), metallic=0.04, roughness=0.38,
            image_path=SWITCHES_PNG, emission_strength=0.80)
    # 11. Live Mirror SubViewport Surface (strictly front-facing toward driver eye, doubleSided=False)
    new_pbr("mat_mirror_surface", base_color=(0.76, 0.82, 0.86, 1.0), metallic=0.94, roughness=0.04,
            double_sided=False)
    # 12. Vertex-Colored Lamps, 3D Needles, LCD, Plates & OEM Pearl-White/Satin-Silver Roof AC Composite Shell
    new_pbr("mat_emissive_parts", base_color=(1.0, 1.0, 1.0, 1.0), metallic=0.10, roughness=0.20,
            use_vcol=True, emission_strength=0.0, double_sided=True)
    # 13. Brand-Free Multimedia, Digital Auto-Climate, Clock, MFB Pods & Cabin Rearview Mirror Reflection
    new_pbr("mat_cockpit_media", base_color=(1.0, 1.0, 1.0, 1.0), metallic=0.04, roughness=0.22,
            image_path=CK_MEDIA_PNG, emission_strength=0.45, double_sided=True)
    # 14. Dual-UV Hero 4-Spoke Steering Wheel Stitched Nappa Leather (TEXCOORD_0 tile + TEXCOORD_1 cockpit_ao_uv2.png!)
    new_pbr("mat_swheel_leather", base_color=(1.0, 1.0, 1.0, 1.0), metallic=0.03, roughness=0.48,
            image_path=SWHEEL_LEATHER_JPG, normal_path=SWHEEL_LEATHER_NRM_PNG, normal_strength=0.48)
    # 15. Commercial Ribbed Anti-Slip Rubber Cab Floor Mat
    new_pbr("mat_cab_floor", base_color=(1.0, 1.0, 1.0, 1.0), metallic=0.04, roughness=0.78,
            image_path=CAB_FLOOR_JPG)
    # 16. Dedicated Matte Vulcanized Radial Highway Tire Rubber (295/80R22.5)
    new_pbr("mat_tire_rubber", base_color=(1.0, 1.0, 1.0, 1.0), metallic=0.0, roughness=0.86,
            image_path=TIRE_ALBEDO_JPG, normal_path=TIRE_NORMAL_PNG, normal_strength=0.85)

    assert len(mats) <= 16, f"Base bus material count > 16: {len(mats)}"
    return mats


# ---------------------------------------------------------------------------
# 1. HERO EXTERIOR SHELL (Body_Chassis: Ceramic-Frit, Bi-LEDs, Contrast Roof AC, Paddle Latches)
# ---------------------------------------------------------------------------
def build_converted_body_chassis(tdata: bytes, wdata: bytes, mats: dict) -> tuple:
    temp_parts = []
    stats = {}

    # --- A. Main Outer Painted Body Shell (p#339 ch1 + 6 closed luggage doors wipers p#39,40,42,44,45,49 ch1) ---
    bm_skin = bmesh.new()
    pos, nrm, uv, tris = decode_pmg_piece(tdata, 339, uv_channel=1)
    pos_g = norm_arr(pos)
    add_pmg_piece_to_bmesh(
        bm_skin, pos_g, uv, tris, mat_idx=0, flip_winding=True, use_pmg_uv=True, nrm_g=nrm,
        keep_tri_fn=lambda c, a, b, d: not (c[1] > 3.16 and c[2] < -5.22),
    )
    for wi in (39, 40, 42, 44, 45, 49):
        wp, wn, wuv, wtr = decode_pmg_piece(wdata, wi, uv_channel=1)
        add_pmg_piece_to_bmesh(
            bm_skin, norm_arr(wp), wuv, wtr, mat_idx=0, flip_winding=True, use_pmg_uv=True, nrm_g=wn,
            keep_tri_fn=lambda c, a, b, d: abs(c[0]) > 1.225,
        )
    obj_skin = create_mesh_obj("_tmp_skin", bm_skin, [mats["livery_body"]], smooth=True, recalc_normals=False)
    stats["skin_tris"] = decimate_object_preserving_uv(obj_skin, ratio=0.32, delimit_uv=True, weld_dist=0.0005, weighted_normals=True)
    temp_parts.append(obj_skin)

    shell_bounds = {
        "x_min": float(pos_g[:, 0].min()), "x_max": float(pos_g[:, 0].max()),
        "y_min": float(pos_g[:, 1].min()), "y_max": float(pos_g[:, 1].max()),
        "z_min": float(pos_g[:, 2].min()), "z_max": float(pos_g[:, 2].max()),
    }

    # --- B. Rear Roof Spoiler (p#265 upper) & Front Roof Brow Fairing (p#356 upper) ---
    bm_aero = bmesh.new()
    p265, n265, u265, t265 = decode_pmg_piece(tdata, 265, uv_channel=0)
    add_pmg_piece_to_bmesh(
        bm_aero, norm_arr(p265), u265, t265, mat_idx=0, flip_winding=True, use_pmg_uv=False, nrm_g=n265,
        keep_tri_fn=lambda c, a, b, d: (c[2] > 4.60 and c[1] > 3.18),
        uv_override_fn=lambda p, _n: (0.85, 1.0 - 0.530),
    )
    p356, n356, u356, t356 = decode_pmg_piece(tdata, 356, uv_channel=0)
    p356_g = norm_arr(p356)
    brow_m = (p356_g[:, 1] > 2.95) & (p356_g[:, 2] < -5.10)
    p356_g[brow_m, 1] += 0.006
    p356_g[brow_m, 2] -= 0.008
    # BUG-V018-001 Fix: Trim p#356 strictly ahead of Roof AC (Z < -1.68m) & smoothly taper rear side fins flush into p#339 cantrail!
    taper_m = p356_g[:, 2] > -3.05
    t_tap = np.clip((p356_g[taper_m, 2] - (-3.05)) / (-1.70 - (-3.05)), 0.0, 1.0)
    y_sub = p356_g[taper_m, 1]
    hi_sub = y_sub > 3.385
    y_sub[hi_sub] = 3.385 + (y_sub[hi_sub] - 3.385) * ((1.0 - t_tap[hi_sub]) ** 1.30)
    p356_g[taper_m, 1] = y_sub
    p356_g[taper_m, 0] *= (1.0 - 0.032 * (t_tap ** 1.35))
    add_pmg_piece_to_bmesh(
        bm_aero, p356_g, u356, t356, mat_idx=0, flip_winding=True, use_pmg_uv=False, nrm_g=n356,
        keep_tri_fn=lambda c, a, b, d: (c[1] > 2.94 and max(a[2], b[2], d[2]) < -1.68),
        uv_override_fn=lambda p, _n: (0.61, 1.0 - 0.550),
    )
    # Closed aerodynamic rear fairing transition behind front forehead dome (Z=-5.14..-4.15m) -> ZERO open back-face hole from CHASE_3P!
    z_brow_cap = [-5.14, -4.90, -4.55, -4.15]

    def brow_rear_prof(z: float):
        t_b = max(0.0, min(1.0, (-4.15 - z) / (-4.15 - (-5.14))))
        h_b = 0.096 * (t_b ** 1.35)
        w_b = 0.96 + 0.08 * t_b
        top_pts = [(u * w_b, 3.410 + h_b * (math.cos(u * math.pi * 0.5) ** 0.62), z)
                   for u in (-1.0, -0.72, -0.38, 0.0, 0.38, 0.72, 1.0)]
        bot_pts = [(w_b * 0.85, 3.392, z), (0.0, 3.395, z), (-w_b * 0.85, 3.392, z)]
        return top_pts + bot_pts

    brow_fs = bm_loft_g(bm_aero, brow_rear_prof, z_brow_cap, mat_idx=0, closed=True)
    bmesh.ops.recalc_face_normals(bm_aero, faces=brow_fs)
    uv_aero = bm_aero.loops.layers.uv.verify()
    for f in brow_fs:
        for lp in f.loops:
            lp[uv_aero].uv = (0.61, 1.0 - 0.550)
    obj_aero = create_mesh_obj("_tmp_aero", bm_aero, [mats["livery_body"]], smooth=True, recalc_normals=False)
    stats["aero_tris"] = decimate_object_preserving_uv(obj_aero, ratio=0.28, delimit_uv=False, weld_dist=0.001, weighted_normals=True)
    temp_parts.append(obj_aero)

    # --- C. Flush Curved Glazing + Convex Bi-LED Projector Glass Domes ---
    bm_glass = bmesh.new()
    p392, n392, u392, t392 = decode_pmg_piece(tdata, 392, uv_channel=0)
    p392_g = norm_arr(p392)
    add_pmg_piece_to_bmesh(
        bm_glass, p392_g, u392, t392, mat_idx=0, flip_winding=True, use_pmg_uv=False, nrm_g=n392,
        keep_tri_fn=lambda c, a, b, d: c[2] < -4.0,
    )
    p14, n14, u14, t14 = decode_pmg_piece(tdata, 14, uv_channel=0)
    add_pmg_piece_to_bmesh(bm_glass, norm_arr(p14), u14, t14, mat_idx=0, flip_winding=True, use_pmg_uv=False, nrm_g=n14)
    p391, n391, u391, t391 = decode_pmg_piece(tdata, 391, uv_channel=0)
    p391_g = norm_arr(p391)
    add_pmg_piece_to_bmesh(
        bm_glass, p391_g, u391, t391, mat_idx=0, flip_winding=True, use_pmg_uv=False, nrm_g=n391,
        keep_tri_fn=lambda c, a, b, d: c[2] < -3.55,
    )
    add_pmg_piece_to_bmesh(
        bm_glass, p391_g, u391, t391, mat_idx=1, flip_winding=True, use_pmg_uv=False, nrm_g=n391,
        keep_tri_fn=lambda c, a, b, d: c[2] >= -3.55,
    )
    for pi in (390, 279):
        pg, ng, ug, tg = decode_pmg_piece(tdata, pi, uv_channel=0)
        add_pmg_piece_to_bmesh(bm_glass, norm_arr(pg), ug, tg, mat_idx=1, flip_winding=True, use_pmg_uv=False, nrm_g=ng)

    # Convex glass Bi-LED projector domes inside front headlamp clusters
    p319_g = norm_arr(decode_pmg_piece(tdata, 319, 0)[0])
    z_hl = float(np.quantile(p319_g[:, 2], 0.15))
    y_hl = float(np.median(p319_g[:, 1]))
    for sx in (-1.0, 1.0):
        for dx_p, dy_p, dz_p in ((-sx * 0.08, -0.015, 0.012), (sx * 0.07, 0.005, 0.038)):
            cx_p, cy_p, cz_p = sx * 0.91 + dx_p, y_hl + dy_p, z_hl + dz_p
            bm_add_cyl_g(bm_glass, (cx_p, cy_p, cz_p - 0.009), 0.022, 0.033, 0.016, axis_g="Z", segs=16, mat_idx=0)

    obj_glass = create_mesh_obj("_tmp_glass", bm_glass, [mats["glass_windshield"], mats["glass_tinted"]],
                                smooth=True, recalc_normals=False)
    stats["glass_tris"] = decimate_object_preserving_uv(obj_glass, ratio=0.28, delimit_uv=False, weld_dist=0.001)
    temp_parts.append(obj_glass)

    # --- D. High-Fidelity Headlamp Bowls (ratio >= 0.55!) + Ceramic Window Frames & OEM Grille Housing ---
    bm_hl_bowls = bmesh.new()
    for pi in (221, 61, 35):
        pt, nt, ut, tt = decode_pmg_piece(tdata, pi, uv_channel=0)
        add_pmg_piece_to_bmesh(bm_hl_bowls, norm_arr(pt), ut, tt, mat_idx=0, flip_winding=True, use_pmg_uv=False, nrm_g=nt)
    obj_hl_bowls = create_mesh_obj("_tmp_hl_bowls", bm_hl_bowls, [mats["mat_trim_dark"]], smooth=True, recalc_normals=False)
    stats["hl_bowl_tris"] = decimate_object_preserving_uv(obj_hl_bowls, ratio=0.555, delimit_uv=False, weld_dist=0.0008, weighted_normals=True)
    temp_parts.append(obj_hl_bowls)

    bm_trim = bmesh.new()
    for pi in (31, 354, 372):
        pt, nt, ut, tt = decode_pmg_piece(tdata, pi, uv_channel=0)
        add_pmg_piece_to_bmesh(bm_trim, norm_arr(pt), ut, tt, mat_idx=0, flip_winding=True, use_pmg_uv=False, nrm_g=nt)
    obj_trim = create_mesh_obj("_tmp_trim", bm_trim, [mats["mat_trim_dark"]], smooth=True, recalc_normals=False)
    stats["trim_tris"] = decimate_object_preserving_uv(obj_trim, ratio=0.25, delimit_uv=False, weld_dist=0.001)
    temp_parts.append(obj_trim)

    # --- E. Chrome Beltline & Lower Side Moldings (p#159, p#212) ---
    bm_chr = bmesh.new()
    for pi in (159, 212):
        pc, nc, uc, tc = decode_pmg_piece(tdata, pi, uv_channel=0)
        add_pmg_piece_to_bmesh(bm_chr, norm_arr(pc), uc, tc, mat_idx=0, flip_winding=True, use_pmg_uv=False, nrm_g=nc)
    obj_chr = create_mesh_obj("_tmp_chrome", bm_chr, [mats["mat_chrome_alloy"]], smooth=True, recalc_normals=False)
    stats["chrome_tris"] = decimate_object_preserving_uv(obj_chr, ratio=0.25, delimit_uv=False, weld_dist=0.001)
    temp_parts.append(obj_chr)

    # --- F. Undercarriage, Wheel-Well Liners & Brake Drums, Contrast Pearl-White Roof AC, Ceramic-Frit Gaskets,
    #        Dual Bi-LED Chrome/Smoked Projector Cups, Lower Fog Lamps, 6 Luggage Paddle Latches & VN Night LEDs ---
    bm_det = bmesh.new()
    M_TRIM, M_CHR, M_LED, M_EMIS = 0, 1, 2, 3
    det_mats = [
        mats["mat_trim_dark"],
        mats["mat_chrome_alloy"],
        mats["mat_vn_led_glow"],
        mats["mat_emissive_parts"],
    ]

    # 1) Sealed dark undercarriage floor pan + solid axles + curved wheel-well liners + deep inner brake drums
    bm_add_box_g(bm_det, (0.0, 0.36, 0.08), (2.22, 0.10, 11.40), mat_idx=M_TRIM)
    bm_add_cyl_g(bm_det, (0.0, 0.51, -3.35), 0.062, 0.062, 1.84, axis_g="X", segs=12, mat_idx=M_TRIM)
    bm_add_cyl_g(bm_det, (0.0, 0.51,  2.85), 0.080, 0.080, 1.62, axis_g="X", segs=12, mat_idx=M_TRIM)
    bm_add_cyl_g(bm_det, (0.0, 0.51,  2.85), 0.175, 0.175, 0.32, axis_g="Z", segs=14, mat_idx=M_TRIM)
    for sx in (-1.0, 1.0):
        for wz, is_rear in ((-3.35, False), (2.85, True)):
            # Curved semicircular inner wheel-well splash liner hugging tire arch R=0.585m
            arch_angs = [-0.12 + 1.24 * math.pi * (k / 7.0) for k in range(8)]
            x_in, x_out = sx * 0.60, sx * 1.225
            bm_loft_g(
                bm_det,
                lambda a, wz=wz: [(x_in, 0.51 + math.sin(a) * 0.585, wz - math.cos(a) * 0.585),
                                  (x_out, 0.51 + math.sin(a) * 0.585, wz - math.cos(a) * 0.585)],
                arch_angs, mat_idx=M_TRIM, flip=(sx < 0),
            )
            bm_add_box_g(bm_det, (sx * 0.60, 0.76, wz), (0.04, 0.90, 1.22), mat_idx=M_TRIM)
            # Heavy cast-iron inner brake drum assembly behind each wheel hub
            bx_hub = sx * (0.86 if is_rear else 0.95)
            bm_add_cyl_g(bm_det, (bx_hub, 0.51, wz), 0.245, 0.235, 0.22 if is_rear else 0.16,
                         axis_g="X", segs=12, mat_idx=M_TRIM)
            # Rear mudflap + chrome anti-spray hanger strip
            bm_add_box_g(bm_det, (sx * 0.96, 0.24, wz + 0.59), (0.44, 0.24, 0.020), mat_idx=M_TRIM, bevel_w=0.003, bevel_segs=1)
            bm_add_box_g(bm_det, (sx * 0.96, 0.34, wz + 0.602), (0.38, 0.024, 0.010), mat_idx=M_CHR)
        bm_add_box_g(bm_det, (sx * 1.14, 0.42, -5.56), (0.14, 0.24, 0.64), mat_idx=M_TRIM)

    for ex in (-0.72, -0.58):
        bm_add_cyl_g(bm_det, (ex, 0.29, 6.02), 0.044, 0.044, 0.24, axis_g="Z", segs=14, mat_idx=M_CHR)
        bm_add_cyl_g(bm_det, (ex, 0.29, 6.13), 0.034, 0.034, 0.04, axis_g="Z", segs=10, mat_idx=M_TRIM)

    # 2) Contrast OEM Pearl-White / Satin-Silver Composite Roof AC Unit + Recessed Dark Condenser Louvers + Black Rubber Seal!
    #    (BUG-V018-001: Watertight closed manifold pod Z=[-1.65..+2.05m], Y_peak=3.602m standing +17.9cm proud above Y=3.423m roof deck!)
    pearl_ac_col = (0.91, 0.92, 0.94, 1.0)
    silver_ac_col = (0.76, 0.78, 0.82, 1.0)
    z_ac = [-1.65, -1.52, -1.24, -0.74, -0.10, 0.55, 1.20, 1.72, 1.94, 2.05]

    def ac_prof(z: float):
        tf = max(0.0, min(1.0, (z + 1.65) / 0.55))
        tr = max(0.0, min(1.0, (2.05 - z) / 0.55))
        e_raw = min(tf, tr)
        env = 0.02 + 0.98 * math.sin(e_raw * math.pi * 0.5)
        y_bot = 3.394
        y_sh_base = 3.410
        y_top = y_sh_base + 0.192 * (env ** 0.62)  # exact peak = 3.602m (+17.9cm proud of 3.423m roof deck!)
        w = 0.52 + 0.36 * (env ** 0.55)            # exact max half-width = 0.880m
        top_arc = [
            (u * w, y_sh_base + (y_top - y_sh_base) * (math.cos(u * math.pi * 0.5) ** 0.38), z)
            for u in (-1.0, -0.90, -0.72, -0.40, 0.0, 0.40, 0.72, 0.90, 1.0)
        ]
        bot_arc = [(w * 0.96, y_bot, z), (0.0, y_bot, z), (-w * 0.96, y_bot, z)]
        return top_arc + bot_arc

    ac_rings = [[bm_det.verts.new(g2b(*p)) for p in ac_prof(zv)] for zv in z_ac]
    col_det = get_vcol_layer(bm_det)
    for ri in range(len(ac_rings) - 1):
        r0, r1 = ac_rings[ri], ac_rings[ri + 1]
        n_r = len(r0)
        for j in range(n_r):
            jn = (j + 1) % n_r
            f_ac_q = bm_det.faces.new((r0[j], r0[jn], r1[jn], r1[j]))
            f_ac_q.material_index = M_EMIS
            for lp in f_ac_q.loops:
                lp[col_det] = pearl_ac_col
    for cap_ring, rev_c in ((ac_rings[0], True), (ac_rings[-1], False)):
        f_cap = bm_det.faces.new(list(reversed(cap_ring)) if rev_c else cap_ring)
        f_cap.material_index = M_EMIS
        for lp in f_cap.loops:
            lp[col_det] = pearl_ac_col

    # Continuous 3D black rubber roof-seal base perimeter gasket hugging Roof AC footprint proud on roof deck
    gasket_pts = []
    for k in range(33):
        ang = 2.0 * math.pi * (k / 32.0)
        ca, sa = math.cos(ang), math.sin(ang)
        gz = 0.20 + math.copysign(abs(ca) ** 0.72, ca) * 1.86
        gx = math.copysign(abs(sa) ** 0.72, sa) * 0.885
        gasket_pts.append((gx, 3.424 - 0.016 * (gx * gx), gz))
    bm_add_tube_g(bm_det, gasket_pts, 0.020, segs=8, mat_idx=M_TRIM, cap=False)

    # Satin-silver upper intake manifold spine + twin sculpted satin-silver shoulder accent moldings
    bm_add_box_g(bm_det, (0.0, 3.597, 0.20), (0.56, 0.016, 2.86), mat_idx=M_EMIS, bevel_w=0.005, bevel_segs=1, vcol=silver_ac_col)
    for sx in (-1.0, 1.0):
        bm_add_box_g(bm_det, (sx * 0.65, 3.574, 0.20), (0.075, 0.014, 2.68), mat_idx=M_EMIS, bevel_w=0.004, bevel_segs=1, vcol=silver_ac_col)
        # 4 Recessed Dark Side Condenser Louver Grilles per flank (boldly visible in pure side profile & 3/4 views!)
        for lz in (-1.00, -0.20, 0.60, 1.36):
            bm_add_box_g(bm_det, (sx * 0.838, 3.496, lz), (0.056, 0.062, 0.56), mat_idx=M_TRIM, bevel_w=0.004, bevel_segs=1)
            for slot_y in (-0.016, 0.0, +0.016):
                bm_add_box_g(bm_det, (sx * 0.868, 3.496 + slot_y, lz), (0.010, 0.005, 0.51), mat_idx=M_EMIS, vcol=silver_ac_col)
    # 3 Top Low-Profile Evaporator/Condenser Fan Shrouds (Y_max = 3.612m <= 3.615m)
    for fz in (-0.65, 0.20, 1.05):
        bm_add_cyl_g(bm_det, (0.0, 3.598, fz), 0.25, 0.24, 0.016, axis_g="Y", segs=18, mat_idx=M_TRIM)
        bm_add_cyl_g(bm_det, (0.0, 3.606, fz), 0.23, 0.20, 0.010, axis_g="Y", segs=18, mat_idx=M_CHR)

    # 3) Ceramic-Frit Borders & 3D Black Rubber Window Perimeter Gaskets (strictly below Y=2.93m at nose -> BrowClr = 0!)
    for sx in (-1.0, 1.0):
        # Panoramic side window upper & lower 3D rubber perimeter gaskets + ceramic-frit inner border band
        bm_add_box_g(bm_det, (sx * 1.224, 3.095, 0.22), (0.014, 0.032, 9.85), mat_idx=M_TRIM, bevel_w=0.003, bevel_segs=1)
        bm_add_box_g(bm_det, (sx * 1.236, 1.935, 0.42), (0.014, 0.028, 9.45), mat_idx=M_TRIM, bevel_w=0.003, bevel_segs=1)
        # Side ceramic-frit inner dark frame strips behind glass edges
        bm_add_box_g(bm_det, (sx * 1.212, 3.035, 0.22), (0.008, 0.075, 9.75), mat_idx=M_TRIM)
        bm_add_box_g(bm_det, (sx * 1.224, 1.985, 0.42), (0.008, 0.065, 9.35), mat_idx=M_TRIM)
        # Vertical B/C/D pillar dark mullion frit dividers behind panoramic glass
        for mz in (-2.05, -0.38, 1.28, 2.94, 4.55):
            bm_add_box_g(bm_det, (sx * 1.218, 2.51, mz), (0.010, 1.06, 0.048), mat_idx=M_TRIM)
    # Front lower windshield wiper-cowl ceramic-frit band & rubber base gasket (Y ~ 1.48..1.58m, strictly low!)
    ws_xs = [-1.10 + 2.20 * (i / 14.0) for i in range(15)]
    ws_low_pts = [(x, 1.525 + 0.035 * (x * x), -5.885 + 0.24 * (x ** 4) + 0.04 * (x * x)) for x in ws_xs]
    bm_add_tube_g(bm_det, ws_low_pts, 0.016, segs=8, mat_idx=M_TRIM)
    # Rear window 3D rubber perimeter gasket + ceramic-frit border
    bm_add_box_g(bm_det, (0.0, 2.98, 6.085), (2.06, 0.036, 0.016), mat_idx=M_TRIM, bevel_w=0.004, bevel_segs=1)
    bm_add_box_g(bm_det, (0.0, 2.24, 6.105), (2.10, 0.034, 0.016), mat_idx=M_TRIM, bevel_w=0.004, bevel_segs=1)
    for sx in (-1.0, 1.0):
        bm_add_box_g(bm_det, (sx * 1.03, 2.61, 6.095), (0.036, 0.76, 0.016), mat_idx=M_TRIM, bevel_w=0.004, bevel_segs=1)

    # 4) Multi-Chamber Bi-LED Headlamp Chrome/Smoked Dual Projector Cups & Recessed Lower-Bumper Fog Lamps!
    fog_glow_col = (0.95, 0.97, 1.00, 1.0)
    for sx in (-1.0, 1.0):
        for dx_p, dy_p, dz_p in ((-sx * 0.08, -0.015, 0.014), (sx * 0.07, 0.005, 0.040)):
            cx_p, cy_p, cz_p = sx * 0.91 + dx_p, y_hl + dy_p, z_hl + dz_p
            # Smoked dark outer turbine shroud + gleaming chrome parabolic projector bezel ring
            bm_add_cyl_g(bm_det, (cx_p, cy_p, cz_p + 0.012), 0.046, 0.040, 0.036, axis_g="Z", segs=12, mat_idx=M_TRIM)
            bm_add_ring_bezel_g(bm_det, (cx_p, cy_p, cz_p - 0.003), 0.043, 0.031, 0.014, segs=12, mat_idx=M_CHR)
        # Recessed lower-bumper fog lamp pod (dark housing + chrome bezel + clear LED fog lens)
        fx, fy, fz = sx * 0.93, 0.515, -5.885
        bm_add_box_g(bm_det, (fx, fy, fz + 0.016), (0.155, 0.078, 0.042), mat_idx=M_TRIM, bevel_w=0.006, bevel_segs=1)
        bm_add_ring_bezel_g(bm_det, (fx, fy, fz - 0.002), 0.032, 0.023, 0.012, segs=12, mat_idx=M_CHR)
        bm_add_cyl_g(bm_det, (fx, fy, fz + 0.002), 0.022, 0.022, 0.008, axis_g="Z", segs=12, mat_idx=M_EMIS, vcol=fog_glow_col)

    # 5) 6 Slim 3D Recessed Paddle Latches along Bottom Sill of the 6 Luggage Doors (Y=0.42m -> ZERO livery text overlap!)
    for sx in (-1.0, 1.0):
        for lz in (-1.92, -0.44, +1.02):
            bm_add_box_g(bm_det, (sx * 1.239, 0.420, lz), (0.012, 0.034, 0.112), mat_idx=M_TRIM, bevel_w=0.003, bevel_segs=1)
            bm_add_box_g(bm_det, (sx * 1.244, 0.422, lz), (0.007, 0.020, 0.084), mat_idx=M_CHR, bevel_w=0.002, bevel_segs=1)

    # 6) OEM Front Intake Backing + VN Yellow Commercial License Plates ("51B-20888")
    bm_add_box_g(bm_det, (0.0, 0.78, -5.92), (1.16, 0.24, 0.04), mat_idx=M_TRIM)
    for gy in (0.72, 0.78, 0.84):
        bm_add_box_g(bm_det, (0.0, gy, -5.995), (1.06, 0.018, 0.022), mat_idx=M_CHR, bevel_w=0.004, bevel_segs=1)
    bm_add_vn_license_plate(bm_det, (0.0, 0.45, -6.025), -1.0, m_frame=M_TRIM, m_yellow=M_EMIS, m_text=M_TRIM)
    bm_add_vn_license_plate(bm_det, (0.0, 1.06, +6.115), +1.0, m_frame=M_TRIM, m_yellow=M_EMIS, m_text=M_TRIM)

    # 7) Iconic Multi-Color VN Night LED Accent Strips (0 rear spoiler poke, 0 luggage text overlap!)
    uv_det = bm_det.loops.layers.uv.verify()

    def add_led_strip(center_g, size_g, swatch_idx: int):
        fs = bm_add_box_g(bm_det, center_g, size_g, mat_idx=M_LED)
        u_sw = (swatch_idx + 0.5) / 4.0
        for f in fs:
            if f.is_valid:
                for lp in f.loops:
                    lp[uv_det].uv = (u_sw, 0.5)
        return fs

    for sx in (-1.0, 1.0):
        add_led_strip((sx * 1.216, 3.162, 0.30), (0.008, 0.012, 9.70), swatch_idx=0)
        add_led_strip((sx * 1.242, 1.280, -0.50), (0.006, 0.009, 4.24), swatch_idx=1)
        for mz in (-1.94, -0.46, +0.98, +4.88):
            bm_add_box_g(bm_det, (sx * 1.244, 0.355, mz), (0.010, 0.024, 0.110), mat_idx=M_TRIM)
            add_led_strip((sx * 1.249, 0.355, mz), (0.008, 0.016, 0.092), swatch_idx=1)
        add_led_strip((sx * 1.195, 0.312, -0.50), (0.022, 0.014, 4.30), swatch_idx=2)
        add_led_strip((sx * 1.195, 0.312,  4.45), (0.022, 0.014, 1.50), swatch_idx=2)
        add_led_strip((sx * 0.90, 3.35, -5.35), (0.075, 0.018, 0.018), swatch_idx=1)
    add_led_strip((0.0, 3.46, 6.124), (0.52, 0.020, 0.014), swatch_idx=3)

    box_project_uvs(bm_det, scale=0.8, skip_mat_indices={M_LED})
    obj_det = create_mesh_obj("_tmp_details", bm_det, det_mats, smooth=True, recalc_normals=True, weighted_normals=True)
    obj_det.data.calc_loop_triangles()
    stats["details_tris"] = len(obj_det.data.loop_triangles)
    temp_parts.append(obj_det)

    body_obj = join_temp_objects(temp_parts, "Body_Chassis", weighted_normals=False)
    body_obj.data.calc_loop_triangles()
    stats["body_total_tris"] = len(body_obj.data.loop_triangles)
    return body_obj, shell_bounds, stats


# ---------------------------------------------------------------------------
# 2. DUAL-UV HIGH-TEXEL 1P COCKPIT (Cockpit_Interior + Dash_Trim_Inlay)
# ---------------------------------------------------------------------------
def build_converted_cockpit_and_trim(idata: bytes, mats: dict) -> tuple:
    """Dual-UV (TEXCOORD_0 high-density detail + TEXCOORD_1 non-overlapping cockpit_ao_uv2.png) 1P cockpit:
      - Eliminates all 76 floating orphan mat_cockpit_media triangles next to right stepwell grab rail!
      - Smooth A-pillars/window frames (p#39, p#102 front ratio=0.52 + WeightedNormal) & front headliner (p#59 ratio=0.38)
      - Co-driver jump seat p#136 preserved at ratio=0.58 + side hinges & headrest contouring
      - 3D circular bevel gauge bezels, left-side 3D auxiliary DIN rocker switches, cabin rearview reflection,
        driver window gasket + sliding divider rail + latch, left A-pillar grab handle, sunvisor hinges,
        upper Vietnamese pleated valance (Y >= 2.86m, inside inner_brow_z), column floor boot & grab-rail flanges!
    """
    temp_parts = []
    ck_stats = {}

    def shift_dash_arr(pos_g: np.ndarray, clamp_x: float = 1.212) -> np.ndarray:
        out = pos_g + DASH_SHIFT
        out[:, 0] = np.clip(out[:, 0], -clamp_x, clamp_x)
        return out

    # --- A. Dual-UV Swappable Upper Dashboard Trim (Dash_Trim_Inlay -> 6.0 repeats/m UV0 + int_ab UV2!) ---
    p41_raw, n41_raw, u41_raw, t41_raw = decode_pmg_piece(idata, 41, uv_channel=0)
    p41_g = shift_dash_arr(norm_arr(p41_raw, offset_raw=LOC_INTERIOR), clamp_x=1.205)
    bm_tr = bmesh.new()
    add_pmg_piece_to_bmesh(
        bm_tr, p41_g, u41_raw, t41_raw, mat_idx=0, flip_winding=True,
        use_pmg_uv=False, nrm_g=n41_raw,
        uv_override_fn=lambda p, n: dash_detail_uv0(p, n, scale=6.0),
        uv2_fn=lambda _p, uv_raw: map_int_ab_to_uv2(uv_raw[0], uv_raw[1]),
    )
    trim_obj = create_mesh_obj("Dash_Trim_Inlay", bm_tr, [mats["mat_dash_trim"]],
                               smooth=True, recalc_normals=False)
    ck_stats["dash_trim_p41_tris"] = decimate_object_preserving_uv(
        trim_obj, ratio=0.84, delimit_uv=True, weld_dist=0.0008, weighted_normals=True
    )
    p41_surf = (p41_g.copy(), n41_raw.copy())

    # --- B. Dual-UV Sculpted Charcoal Dashboard, Wrap-Around Cowl, Console & Binnacle (7.0 repeats/m UV0 + int_ab UV2!) ---
    dash_charcoal_pieces = [
        (48,  0.18, 1.205, True),
        (75,  0.32, 1.205, True),
        (109, 0.19, 1.205, True),
        (43,  0.29, 1.205, True),
        (110, 0.22, 1.205, True),
        (38,  0.84, 1.205, True),
        (96,  0.60, 1.205, True),
        (20,  0.56, 1.205, False),  # column shroud -> Region C height-graded UV2 [0.88..0.96]
    ]
    dial_ctr = Vector((-0.634, 1.822, -5.365))
    for pid, ratio, cx_lim, has_int_ab in dash_charcoal_pieces:
        pp, nn, uu, tt = decode_pmg_piece(idata, pid, uv_channel=0)
        pg = shift_dash_arr(norm_arr(pp, offset_raw=LOC_INTERIOR), clamp_x=cx_lim)
        if pid == 38:
            dial_ctr = Vector((
                float(pg[:, 0].mean()),
                float(pg[:, 1].mean()) + 0.032,
                float(pg[:, 2].mean()) + 0.030,
            ))
        bm_p = bmesh.new()
        keep_fn = None
        if pid == 43:
            keep_fn = lambda c, a, b, d: not (-0.335 <= c[0] <= 0.14 and c[1] > 1.56 and c[2] > -5.48)
        elif pid == 48:
            keep_fn = lambda c, a, b, d: not (
                (c[0] > 0.44 and c[1] < 1.24 and -5.62 < c[2] < -4.52)
                or (-0.33 <= c[0] <= 0.04 and 1.79 <= c[1] <= 1.88 and c[2] >= -5.44)
                or (-0.33 <= c[0] <= -0.11 and 1.66 <= c[1] <= 1.77 and c[2] >= -5.40)
            )
        elif pid in (109, 110):
            keep_fn = lambda c, a, b, d: not (c[0] > 0.44 and c[1] < 1.24 and -5.62 < c[2] < -4.52)

        uv2_mapper = (
            (lambda _p, uv_raw: map_int_ab_to_uv2(uv_raw[0], uv_raw[1]))
            if has_int_ab else
            (lambda p, _uv: map_seal_height_to_uv2(p))
        )
        add_pmg_piece_to_bmesh(
            bm_p, pg, uu, tt, mat_idx=0, flip_winding=True, use_pmg_uv=False,
            nrm_g=nn, keep_tri_fn=keep_fn,
            uv_override_fn=lambda p, n: dash_detail_uv0(p, n, scale=7.0),
            uv2_fn=uv2_mapper,
        )
        obj_p = create_mesh_obj(f"_tmp_ck_p{pid}", bm_p, [mats["mat_interior_dash"]],
                                smooth=True, recalc_normals=False)
        ck_stats[f"p{pid}_tris"] = decimate_object_preserving_uv(
            obj_p, ratio=ratio, delimit_uv=False, weld_dist=0.0010, weighted_normals=True
        )
        temp_parts.append(obj_p)

    # --- C. CLEANED Brand-Free Center Multimedia, Stereo & Left Armrest Glyphs (ZERO floating stepwell tris!) ---
    bm_med = bmesh.new()
    for pid in (47, 91, 133):
        pm, nm, um, tm = decode_pmg_piece(idata, pid, uv_channel=0)
        pm_g = shift_dash_arr(norm_arr(pm, offset_raw=LOC_INTERIOR), clamp_x=1.200)
        if pid == 47:
            # Keep VIETBUS NAV multimedia/stereo + left armrest switches; strip hidden behind-gauge dial & right wing!
            k_fn = lambda c, a, b, d: (
                c[0] < 0.25
                and not (-0.36 <= c[0] <= 0.06 and c[1] > 1.66)
                and not (-0.86 <= c[0] <= -0.40 and c[1] > 1.70)
            )
        elif pid == 91:
            # Strip blurry front-left flat switch decal (replaced by sculpted 3D DIN rockers below!) & right switch zone
            k_fn = lambda c, a, b, d: (
                c[0] < 0.25
                and not (-0.36 <= c[0] <= 0.06 and c[1] > 1.66)
                and not (c[0] < -0.95 and c[2] < -5.12)
            )
        else:
            k_fn = lambda c, a, b, d: c[0] < 0.25

        add_pmg_piece_to_bmesh(
            bm_med, pm_g, um, tm, mat_idx=0, flip_winding=True, use_pmg_uv=True, nrm_g=nm,
            keep_tri_fn=k_fn,
            uv2_fn=lambda p, _uv: map_seal_height_to_uv2(p),
        )
    obj_med = create_mesh_obj("_tmp_ck_media", bm_med, [mats["mat_cockpit_media"]],
                              smooth=True, recalc_normals=False)
    ck_stats["media_tris"] = decimate_object_preserving_uv(obj_med, ratio=0.88, delimit_uv=True, weld_dist=0.0004)
    temp_parts.append(obj_med)

    # --- D. Air-Ride Driver Seat (p#35) & High-Craft Co-Driver Jump Seat (p#136 at ratio >= 0.55!) ---
    bm_dseat = bmesh.new()
    ps, ns, us, ts = decode_pmg_piece(idata, 35, uv_channel=0)
    ps_g = norm_arr(ps, offset_raw=LOC_INTERIOR)
    ps_g[:, 0] += (-0.66 - float(ps_g[:, 0].mean()))
    ps_g[:, 1] += 0.14
    ps_g[:, 2] += 0.62
    add_pmg_piece_to_bmesh(
        bm_dseat, ps_g, us, ts, mat_idx=0, flip_winding=True, use_pmg_uv=False, nrm_g=ns,
        uv_override_fn=lambda p, n: dash_detail_uv0(p, n, scale=6.5),
        uv2_fn=lambda p, _uv: map_seal_height_to_uv2(p),
    )
    obj_dseat = create_mesh_obj("_tmp_ck_dseat", bm_dseat, [mats["mat_interior_dash"]], smooth=True, recalc_normals=False)
    ck_stats["driver_seat_tris"] = decimate_object_preserving_uv(
        obj_dseat, ratio=0.26, delimit_uv=False, weld_dist=0.0015, weighted_normals=True
    )
    temp_parts.append(obj_dseat)

    bm_cseat = bmesh.new()
    pc, nc, uc, tc = decode_pmg_piece(idata, 136, uv_channel=0)
    pc_g = norm_arr(pc, offset_raw=LOC_INTERIOR)
    pc_g[:, 1] += 0.16
    pc_g[:, 2] += 0.08
    add_pmg_piece_to_bmesh(
        bm_cseat, pc_g, uc, tc, mat_idx=0, flip_winding=True, use_pmg_uv=False, nrm_g=nc,
        uv_override_fn=lambda p, n: dash_detail_uv0(p, n, scale=6.5),
        uv2_fn=lambda p, _uv: map_seal_height_to_uv2(p),
    )
    obj_cseat = create_mesh_obj("_tmp_ck_cseat", bm_cseat, [mats["mat_interior_dash"]], smooth=True, recalc_normals=False)
    ck_stats["codriver_seat_tris"] = decimate_object_preserving_uv(
        obj_cseat, ratio=0.58, delimit_uv=False, weld_dist=0.0010, weighted_normals=True
    )
    temp_parts.append(obj_cseat)

    # --- E. Smooth Front A-Pillars & Driver Window Frames (p#39, p#102 at ratio >= 0.48 + WeightedNormal!) ---
    bm_pil_front = bmesh.new()
    bm_pil_rear = bmesh.new()
    for pid in (39, 102):
        pf, nf, uf, tf = decode_pmg_piece(idata, pid, uv_channel=0)
        pf_g = norm_arr(pf, offset_raw=LOC_INTERIOR)
        pf_g[:, 0] = np.clip(pf_g[:, 0], -1.205, 1.205)
        add_pmg_piece_to_bmesh(
            bm_pil_front, pf_g, uf, tf, mat_idx=0, flip_winding=True, use_pmg_uv=False, nrm_g=nf,
            keep_tri_fn=lambda c, a, b, d: c[2] < -3.45,
            uv_override_fn=lambda p, n: dash_detail_uv0(p, n, scale=3.0),
            uv2_fn=lambda p, _uv: map_seal_height_to_uv2(p),
        )
        add_pmg_piece_to_bmesh(
            bm_pil_rear, pf_g, uf, tf, mat_idx=0, flip_winding=True, use_pmg_uv=False, nrm_g=nf,
            keep_tri_fn=lambda c, a, b, d: c[2] >= -3.45,
            uv_override_fn=lambda p, n: dash_detail_uv0(p, n, scale=3.0),
            uv2_fn=lambda p, _uv: map_seal_height_to_uv2(p),
        )
    p127, n127, u127, t127 = decode_pmg_piece(idata, 127, uv_channel=0)
    add_pmg_piece_to_bmesh(
        bm_pil_front, norm_arr(p127, offset_raw=LOC_INTERIOR), u127, t127,
        mat_idx=0, flip_winding=True, use_pmg_uv=False, nrm_g=n127,
        uv_override_fn=lambda p, n: dash_detail_uv0(p, n, scale=3.0),
        uv2_fn=lambda p, _uv: map_seal_height_to_uv2(p),
    )
    obj_pil_f = create_mesh_obj("_tmp_ck_pillars_f", bm_pil_front, [mats["mat_trim_dark"]], smooth=True, recalc_normals=False)
    ck_stats["pillars_front_tris"] = decimate_object_preserving_uv(
        obj_pil_f, ratio=0.49, delimit_uv=False, weld_dist=0.0010, weighted_normals=True
    )
    temp_parts.append(obj_pil_f)

    obj_pil_r = create_mesh_obj("_tmp_ck_pillars_r", bm_pil_rear, [mats["mat_trim_dark"]], smooth=True, recalc_normals=False)
    ck_stats["pillars_rear_tris"] = decimate_object_preserving_uv(
        obj_pil_r, ratio=0.05, delimit_uv=False, weld_dist=0.0025, weighted_normals=True
    )
    temp_parts.append(obj_pil_r)

    # Smooth Front Cockpit Headliner (p#59 front slice at ratio >= 0.35 + WeightedNormal!)
    bm_cfront = bmesh.new()
    p59, n59, u59, t59 = decode_pmg_piece(idata, 59, uv_channel=0)
    p59_g = norm_arr(p59, offset_raw=LOC_INTERIOR)
    p59_g[:, 0] *= 0.94
    p59_g[:, 1] = np.minimum(3.18, 3.04 + (p59_g[:, 1] - 3.04) * 0.65)
    add_pmg_piece_to_bmesh(
        bm_cfront, p59_g, u59, t59, mat_idx=0, flip_winding=True, use_pmg_uv=False, nrm_g=n59,
        keep_tri_fn=lambda c, a, b, d: (
            c[2] < -3.68 and min(a[2], b[2], d[2]) > -5.12 and max(abs(a[0]), abs(b[0]), abs(d[0])) < 1.02
        ),
        uv_override_fn=lambda p, n: dash_detail_uv0(p, n, scale=7.0),
        uv2_fn=lambda p, _uv: map_seal_height_to_uv2(p),
    )
    obj_cfront = create_mesh_obj("_tmp_ck_ceil_front", bm_cfront, [mats["mat_interior_dash"]], smooth=True, recalc_normals=False)
    ck_stats["ceil_front_tris"] = decimate_object_preserving_uv(
        obj_cfront, ratio=0.355, delimit_uv=False, weld_dist=0.0025, weighted_normals=True
    )
    temp_parts.append(obj_cfront)

    # --- F. High-Craft 1P Architectural Seals, 3D Bezels, DIN Switch Collars, Left Aux Switch Bank & Pleated Valance ---
    bm_seal = bmesh.new()
    M_TRIM, M_CHR, M_GAUGE, M_MEDIA, M_FLOOR, M_SW, M_EMIS = 0, 1, 2, 3, 4, 5, 6
    seal_mats = [
        mats["mat_trim_dark"],
        mats["mat_chrome_alloy"],
        mats["mat_dash_gauges"],
        mats["mat_cockpit_media"],
        mats["mat_cab_floor"],
        mats["mat_cockpit_switches"],
        mats["mat_emissive_parts"],
    ]
    uv_seal, _uv2_seal = ensure_dual_uv_layers(bm_seal)

    # 1) Ribbed Anti-Slip Cab Floor + Recessed Footwell Mat Border + Steering-Column Rubber Floor Boot
    fl_cab_fs = bm_add_box_g(bm_seal, (-0.32, 1.22, -4.60), (1.56, 0.06, 1.76), mat_idx=M_FLOOR)
    for f in fl_cab_fs:
        for lp in f.loops:
            gp = b2g(lp.vert.co)
            lp[uv_seal].uv = (gp.x * 1.6, gp.z * 1.6)
    bm_add_box_g(bm_seal, (-0.02, 1.256, -3.73), (0.86, 0.012, 0.042), mat_idx=M_CHR)
    # Recessed driver footwell mat perimeter border & heel pad
    bm_add_box_g(bm_seal, (-0.66, 1.254, -5.04), (0.48, 0.008, 0.44), mat_idx=M_TRIM, bevel_w=0.003, bevel_segs=1)
    for bx_b, bz_b, sx_b, sz_b in (
        (-0.66, -4.82, 0.48, 0.018), (-0.66, -5.26, 0.48, 0.018),
        (-0.90, -5.04, 0.018, 0.44), (-0.42, -5.04, 0.018, 0.44),
    ):
        bm_add_box_g(bm_seal, (bx_b, 1.260, bz_b), (sx_b, 0.012, sz_b), mat_idx=M_TRIM, bevel_w=0.003, bevel_segs=1)
    # Sculpted accordion steering-column floor boot
    for bi, (ry_b, r_b) in enumerate(((1.258, 0.072), (1.276, 0.062), (1.294, 0.056), (1.312, 0.048))):
        bm_add_cyl_g(bm_seal, (-0.645, ry_b, -5.26 - bi * 0.006), r_b, r_b * 0.92, 0.020, axis_g="Y", segs=16, mat_idx=M_TRIM)
    bm_add_box_g(bm_seal, (-0.26, 1.258, -4.76), (0.24, 0.018, 0.34), mat_idx=M_TRIM, bevel_w=0.005, bevel_segs=1)

    # Co-driver jump seat side hinge brackets & contoured headrest bolster cushion
    c_xc = float(pc_g[:, 0].mean())
    c_ymax = float(pc_g[:, 1].max())
    c_zc = float(pc_g[:, 2].max()) - 0.05
    for hsx in (-0.21, +0.21):
        bm_add_box_g(bm_seal, (c_xc + hsx, 1.12, c_zc - 0.06), (0.024, 0.12, 0.09), mat_idx=M_TRIM, bevel_w=0.004, bevel_segs=1)
        bm_add_cyl_g(bm_seal, (c_xc + hsx, 1.10, c_zc - 0.08), 0.020, 0.020, 0.032, axis_g="X", segs=12, mat_idx=M_CHR)
    bm_add_box_g(bm_seal, (c_xc, c_ymax + 0.045, c_zc - 0.02), (0.26, 0.105, 0.075), mat_idx=M_TRIM, bevel_w=0.018, bevel_segs=2)

    # 2) 3-Step Boarding Stairwell + Sealed Front Bulkhead + Passenger Grab Rail WITH Chrome Mounting Flanges!
    bm_add_box_g(bm_seal, (0.80, 0.86, -5.50), (0.76, 0.96, 0.036), mat_idx=M_TRIM)
    st_z_ctr, st_z_len = -5.06, 0.84
    for sx_c, sx_w, sy_top, sy_bot in ((1.07, 0.25, 0.45, 0.36), (0.84, 0.26, 0.72, 0.45), (0.60, 0.26, 0.99, 0.72)):
        ts_fs = bm_add_box_g(bm_seal, (sx_c, sy_top - 0.020, st_z_ctr), (sx_w, 0.040, st_z_len), mat_idx=M_FLOOR, bevel_w=0.004, bevel_segs=1)
        for f in ts_fs:
            for lp in f.loops:
                gp = b2g(lp.vert.co)
                lp[uv_seal].uv = (gp.x * 2.0, gp.z * 2.0)
        riser_h = max(0.06, sy_top - sy_bot)
        bm_add_box_g(bm_seal, (sx_c + sx_w * 0.5 - 0.015, sy_bot + riser_h * 0.5, st_z_ctr), (0.030, riser_h, st_z_len), mat_idx=M_TRIM)
        bm_add_box_g(bm_seal, (sx_c + sx_w * 0.5 - 0.012, sy_top + 0.004, st_z_ctr), (0.036, 0.014, st_z_len - 0.02), mat_idx=M_CHR)
    bm_add_box_g(bm_seal, (0.465, 1.105, st_z_ctr), (0.030, 0.23, st_z_len), mat_idx=M_TRIM)
    bm_add_box_g(bm_seal, (0.465, 1.252, st_z_ctr), (0.038, 0.014, st_z_len - 0.02), mat_idx=M_CHR)
    bm_add_box_g(bm_seal, (0.82, 0.80, st_z_ctr + st_z_len * 0.5 + 0.015), (0.74, 0.88, 0.030), mat_idx=M_TRIM)
    rail_ctrl = [
        (0.42, 1.25, -4.42), (0.42, 1.96, -4.42), (0.42, 2.10, -4.56),
        (0.42, 2.10, -5.06), (0.46, 1.88, -5.24), (0.50, 1.25, -5.30),
    ]
    bm_add_tube_g(bm_seal, catmull_rom_pts(rail_ctrl, 4), 0.016, segs=12, mat_idx=M_CHR)
    # Sculpted chrome circular mounting flanges + rubber base gaskets at both ends of passenger grab rail
    for fl_x, fl_z in ((0.42, -4.42), (0.50, -5.30)):
        bm_add_cyl_g(bm_seal, (fl_x, 1.254, fl_z), 0.042, 0.044, 0.008, axis_g="Y", segs=16, mat_idx=M_TRIM)
        bm_add_cyl_g(bm_seal, (fl_x, 1.264, fl_z), 0.034, 0.024, 0.018, axis_g="Y", segs=16, mat_idx=M_CHR)

    # 3) Driver Cab Window 3D Black Rubber Perimeter Gasket + Sliding-Window Vertical Divider Rail + Latch + Left A-Pillar Grab Handle!
    bm_add_box_g(bm_seal, (-1.192, 1.72, -4.54), (0.018, 0.018, 1.48), mat_idx=M_TRIM, bevel_w=0.003, bevel_segs=1)
    bm_add_box_g(bm_seal, (-1.190, 2.76, -4.54), (0.018, 0.020, 1.46), mat_idx=M_TRIM, bevel_w=0.003, bevel_segs=1)
    # Vertical sliding-window center divider channel & ergonomic pinch-latch handle
    bm_add_box_g(bm_seal, (-1.188, 2.24, -4.58), (0.020, 1.04, 0.026), mat_idx=M_TRIM, bevel_w=0.003, bevel_segs=1)
    bm_add_box_g(bm_seal, (-1.170, 1.80, -4.545), (0.026, 0.068, 0.024), mat_idx=M_TRIM, bevel_w=0.004, bevel_segs=1)
    bm_add_box_g(bm_seal, (-1.158, 1.80, -4.545), (0.010, 0.042, 0.014), mat_idx=M_CHR)
    # Left A-pillar driver entry grab handle (mounted at Y=[2.46..2.70] strictly ABOVE MirrorSurface_L sightline!)
    ap_grab = [(-1.145, 2.46, -5.21), (-1.105, 2.48, -5.19), (-1.110, 2.66, -5.25), (-1.150, 2.69, -5.28)]
    bm_add_tube_g(bm_seal, catmull_rom_pts(ap_grab, 3), 0.012, segs=10, mat_idx=M_TRIM)
    for gx_m, gy_m, gz_m in ((-1.145, 2.46, -5.21), (-1.150, 2.69, -5.28)):
        bm_add_cyl_g(bm_seal, (gx_m, gy_m, gz_m), 0.018, 0.018, 0.016, axis_g="X", segs=10, mat_idx=M_CHR)

    # 4) Overhead Cockpit Header, Articulated Sunvisor Hinge Brackets, Subtle Upper Pleated Valance (Y >= 2.86m!)
    #    & Interior Passenger-Cabin Rearview Mirror Mapped to Warm 20-VIP Corridor Reflection!
    def inner_brow_z(x: float) -> float:
        u = min(1.0, abs(x) / 1.12)
        return -5.47 + 0.020 * (u * u) + 0.240 * (u ** 4)

    n_hdr = 16
    hdr_rings = []
    for hi in range(n_hdr + 1):
        xh = -1.04 + 2.08 * (hi / float(n_hdr))
        zf = inner_brow_z(xh)
        zb = zf + 0.32
        pts_h = [
            (xh, 3.04, zb),
            (xh, 3.02, zf + 0.03),
            (xh, 2.90, zf + 0.01),
            (xh, 2.875, zf + 0.05),
            (xh, 2.895, zb),
        ]
        hdr_rings.append([bm_seal.verts.new(g2b(*p)) for p in pts_h])
    for hi in range(n_hdr):
        r0, r1 = hdr_rings[hi], hdr_rings[hi + 1]
        for j in range(5):
            jn = (j + 1) % 5
            f = bm_seal.faces.new((r0[j], r0[jn], r1[jn], r1[j]))
            f.material_index = M_TRIM
    for end_r, rev in ((hdr_rings[0], True), (hdr_rings[-1], False)):
        fe = bm_seal.faces.new(list(reversed(end_r)) if rev else end_r)
        fe.material_index = M_TRIM

    # Subtle Upper-Windshield Vietnamese Pleated Fabric Valance Trim (strictly Y >= 2.862m & Z >= inner_brow_z + 0.025m -> BrowClr = 0!)
    val_crim = (0.48, 0.06, 0.14, 1.0)
    val_gold = (0.86, 0.68, 0.26, 1.0)
    n_val = 26
    val_rings = []
    for vi in range(n_val + 1):
        xv = -1.02 + 2.04 * (vi / float(n_val))
        zv_base = inner_brow_z(xv) + 0.032
        pleat_z = math.sin((vi / float(n_val)) * 22.0 * math.pi) * 0.008
        scallop_y = 2.864 + 0.008 * abs(math.cos((vi / float(n_val)) * 11.0 * math.pi))  # min Y = 2.864m >= 2.860m!
        val_rings.append((xv, scallop_y, zv_base + pleat_z))
    for vi in range(n_val):
        x0, y0_v, z0_v = val_rings[vi]
        x1, y1_v, z1_v = val_rings[vi + 1]
        bm_add_quad_g(
            bm_seal,
            [(x0, y0_v + 0.005, z0_v), (x1, y1_v + 0.005, z1_v), (x1, 2.912, z1_v + 0.004), (x0, 2.912, z0_v + 0.004)],
            mat_idx=M_EMIS, vcol=val_crim,
        )
        bm_add_quad_g(
            bm_seal,
            [(x0, y0_v, z0_v - 0.001), (x1, y1_v, z1_v - 0.001), (x1, y1_v + 0.006, z1_v), (x0, y0_v + 0.006, z0_v)],
            mat_idx=M_EMIS, vcol=val_gold,
        )

    # Molded driver & co-driver sunvisor roller housings + 4 sculpted 3D articulated sunvisor hinge brackets!
    bm_add_box_g(bm_seal, (-0.58, 2.872, -5.37), (0.54, 0.036, 0.062), mat_idx=M_TRIM, bevel_w=0.006, bevel_segs=1)
    bm_add_box_g(bm_seal, ( 0.56, 2.872, -5.37), (0.52, 0.036, 0.062), mat_idx=M_TRIM, bevel_w=0.006, bevel_segs=1)
    for hx_b in (-0.80, -0.36, +0.34, +0.78):
        bm_add_box_g(bm_seal, (hx_b, 2.898, -5.34), (0.026, 0.024, 0.044), mat_idx=M_TRIM, bevel_w=0.003, bevel_segs=1)
        bm_add_tube_g(bm_seal, [(hx_b, 2.895, -5.34), (hx_b, 2.874, -5.368)], 0.007, segs=8, mat_idx=M_CHR)

    for mx in (-0.42, +0.42):
        bm_add_cyl_g(bm_seal, (mx, 2.892, -5.26), 0.032, 0.028, 0.012, axis_g="Y", segs=12, mat_idx=M_CHR)
        bm_add_cyl_g(bm_seal, (mx, 2.885, -5.26), 0.022, 0.022, 0.006, axis_g="Y", segs=12, mat_idx=M_EMIS, vcol=(1.0, 0.90, 0.72, 1.0))

    # Interior Passenger-Cabin Rearview Mirror at (-0.14, 2.785, -5.455) + Warm 20-VIP Corridor Reflection Quad!
    bm_add_tube_g(bm_seal, [(-0.14, 2.89, -5.42), (-0.14, 2.835, -5.445), (-0.14, 2.785, -5.455)], 0.008, segs=8, mat_idx=M_TRIM)
    bm_add_box_g(bm_seal, (-0.14, 2.785, -5.455), (0.242, 0.080, 0.020), mat_idx=M_TRIM, bevel_w=0.006, bevel_segs=1)
    # Mirror inner chrome rim collar
    bm_add_box_g(bm_seal, (-0.14, 2.785, -5.446), (0.224, 0.064, 0.004), mat_idx=M_CHR)

    # 5) 3D Circular Bevel Bezels Framing Speed & RPM Dials + Center Dash_LCD_Surface Bezel inside p#38 Binnacle!
    tilt_rad = math.radians(40.0)
    n_dial = Vector((0.0, math.sin(tilt_rad), math.cos(tilt_rad)))
    dx_dial = (228.0 / 1024.0 - 0.5) * 0.390
    for sgn_d in (-1.0, +1.0):
        b_ctr = dial_ctr + Vector((sgn_d * dx_dial, 0.0, 0.0)) + n_dial * 0.005
        bm_add_ring_bezel_g(bm_seal, (b_ctr.x, b_ctr.y, b_ctr.z), 0.078, 0.070, 0.011, tilt_x_deg=-40.0, segs=20, mat_idx=M_CHR)
        bm_add_ring_bezel_g(bm_seal, (b_ctr.x, b_ctr.y, b_ctr.z - 0.002), 0.083, 0.077, 0.009, tilt_x_deg=-40.0, segs=20, mat_idx=M_TRIM)
    # Center portrait LCD raised satin-chrome micro-bezel frame (0.108 x 0.148m)
    lcd_c = dial_ctr + n_dial * 0.004
    rot_dial = Matrix.Translation(g2b(lcd_c.x, lcd_c.y, lcd_c.z)) @ Matrix.Rotation(math.radians(-40.0), 4, "X")
    for ox_l, oy_l, sx_l, sy_l in ((0.0, 0.073, 0.108, 0.004), (0.0, -0.073, 0.108, 0.004),
                                    (-0.053, 0.0, 0.004, 0.144), (0.053, 0.0, 0.004, 0.144)):
        ret_lb = bmesh.ops.create_cube(bm_seal, size=1.0, matrix=rot_dial @ Matrix.Translation((ox_l, 0.0, oy_l)) @ Matrix.Diagonal((sx_l, 0.006, sy_l, 1.0)))
        for f in {f for v in ret_lb["verts"] for f in v.link_faces}:
            f.material_index = M_CHR

    # 6) Digital Auto-Climate Module + Aux/USB Trim + Slotted Pneumatic Parking-Brake Gate Collar!
    ac_ctr = (-0.175, 1.516, -5.204)
    bm_add_box_g(bm_seal, ac_ctr, (0.244, 0.106, 0.036), mat_idx=M_TRIM, bevel_w=0.006, bevel_segs=1)
    for dx_k in (-0.088, +0.088):
        bm_add_cyl_g(bm_seal, (ac_ctr[0] + dx_k, ac_ctr[1] + 0.004, ac_ctr[2] + 0.021), 0.020, 0.018, 0.014, axis_g="Z", segs=18, mat_idx=M_CHR)
        bm_add_cyl_g(bm_seal, (ac_ctr[0] + dx_k, ac_ctr[1] + 0.004, ac_ctr[2] + 0.026), 0.015, 0.014, 0.012, axis_g="Z", segs=18, mat_idx=M_TRIM)
    bm_add_box_g(bm_seal, (-0.175, 1.430, -5.218), (0.246, 0.072, 0.032), mat_idx=M_TRIM, bevel_w=0.005, bevel_segs=1)
    bm_add_box_g(bm_seal, (-0.175, 1.454, -5.201), (0.212, 0.006, 0.006), mat_idx=M_CHR)
    for ux in (-0.235, -0.195):
        bm_add_cyl_g(bm_seal, (ux, 1.425, -5.201), 0.011, 0.011, 0.006, axis_g="Z", segs=12, mat_idx=M_CHR)

    # Slotted commercial pneumatic Parking-Brake Gate Collar housing seated proudly on right-hand driver console!
    pb_base = (-0.365, 1.575, -5.184)
    bm_add_box_g(bm_seal, (pb_base[0], pb_base[1] - 0.004, pb_base[2] - 0.008), (0.064, 0.088, 0.044),
                 mat_idx=M_TRIM, bevel_w=0.006, bevel_segs=1)
    # Left & right raised slotted detent rails flanking the valve lever travel slot + chrome bezel trim
    for sx_g in (-0.016, +0.016):
        bm_add_box_g(bm_seal, (pb_base[0] + sx_g, pb_base[1] + 0.004, pb_base[2] + 0.016), (0.012, 0.068, 0.022),
                     mat_idx=M_TRIM, bevel_w=0.003, bevel_segs=1)
    bm_add_box_g(bm_seal, (pb_base[0], pb_base[1] + 0.004, pb_base[2] + 0.012), (0.056, 0.078, 0.006), mat_idx=M_CHR)

    # 7) Contoured Right-Wing 8-Switch DIN Surround Frame WITH Individual Dark Recessed Slot Collars!
    sw_bezel_ctr = (-0.198, 1.780, -5.326)
    rot_swb = Matrix.Translation(g2b(*sw_bezel_ctr)) @ Matrix.Rotation(math.radians(-43.0), 4, "X")
    ret_swb = bmesh.ops.create_cube(bm_seal, size=1.0, matrix=rot_swb @ Matrix.Diagonal((0.308, 0.014, 0.138, 1.0)))
    swb_verts = ret_swb["verts"]
    bev_swb = bmesh.ops.bevel(bm_seal, geom=list({e for v in swb_verts for e in v.link_edges}),
                              offset=0.004, segments=1, affect="EDGES", clamp_overlap=True)
    for f in ({f for v in swb_verts if v.is_valid for f in v.link_faces} | set(bev_swb.get("faces", []))):
        if f.is_valid:
            f.material_index = M_TRIM

    # 8) Left-Side Driver Auxiliary Switch Bank: Compact Flush DIN Bezel + 6 Sculpted 3D Dummy DIN Rocker Switch Caps!
    #    Fits 100% flush inside the lower-left wood cutout below the 5 upper blank rockers without overhanging wood borders!
    lsw_ctr = (-1.046, 1.644, -5.222)
    rot_lsw = (Matrix.Translation(g2b(*lsw_ctr))
               @ Matrix.Rotation(math.radians(6.0), 4, "Z")
               @ Matrix.Rotation(math.radians(-42.0), 4, "X"))
    ret_lsw = bmesh.ops.create_cube(bm_seal, size=1.0, matrix=rot_lsw @ Matrix.Diagonal((0.104, 0.012, 0.078, 1.0)))
    for f in {f for v in ret_lsw["verts"] for f in v.link_faces}:
        f.material_index = M_TRIM

    bmesh.ops.recalc_face_normals(bm_seal, faces=bm_seal.faces)

    # Add 6 sculpted 3D dummy DIN rocker caps (3x2 grid) onto the left auxiliary switch bank mapped to cockpit_switches.png
    aux_cells = [(0, 0), (1, 0), (3, 0), (0, 1), (1, 1), (3, 1)]
    for idx_a, (ci_a, ri_a) in enumerate(aux_cells):
        col_a = idx_a % 3
        row_a = idx_a // 3
        ox_a = (col_a - 1.0) * 0.031
        oz_a = (0.5 - row_a) * 0.035
        cap_m = rot_lsw @ Matrix.Translation((ox_a, -0.008, oz_a))
        hw_a, hh_a = 0.0115, 0.0135
        u0_a, u1_a = ci_a * 0.25 + 0.012, (ci_a + 1) * 0.25 - 0.012
        vt_a, vb_a = (1.0 - ri_a * 0.5) - 0.020, (0.5 - ri_a * 0.5) + 0.020
        # Sculpted 3D DIN rocker body + angled top face
        ret_cb = bmesh.ops.create_cube(bm_seal, size=1.0, matrix=cap_m @ Matrix.Diagonal((hw_a * 2.0, 0.009, hh_a * 2.0, 1.0)))
        for f in {f for v in ret_cb["verts"] for f in v.link_faces}:
            f.material_index = M_TRIM
        p_face = [
            cap_m @ Vector((-hw_a, -0.005, -hh_a)),
            cap_m @ Vector(( hw_a, -0.005, -hh_a)),
            cap_m @ Vector(( hw_a, -0.007,  hh_a)),
            cap_m @ Vector((-hw_a, -0.007,  hh_a)),
        ]
        f_aux = bm_seal.faces.new([bm_seal.verts.new(p) for p in p_face])
        f_aux.material_index = M_SW
        for lp, uvp in zip(f_aux.loops, ((u0_a, vb_a), (u1_a, vb_a), (u1_a, vt_a), (u0_a, vt_a))):
            lp[uv_seal].uv = uvp

    # Interior Passenger-Cabin Rearview Mirror Reflection Quad at (-0.14, 2.785, -5.443) -> Top-Left 256x128 of CK_MEDIA_PNG!
    f_rvm = bm_add_quad_g(
        bm_seal,
        [(-0.248, 2.756, -5.443), (-0.032, 2.756, -5.443), (-0.032, 2.814, -5.443), (-0.248, 2.814, -5.443)],
        mat_idx=M_MEDIA,
        uvs=[(0.006, 0.756), (0.494, 0.756), (0.494, 0.994), (0.006, 0.994)],
    )
    bm_seal.normal_update()
    if b2g(f_rvm.normal).z < 0.0:
        f_rvm.normal_flip()

    # Overhead Clock / Cabin Climate Strip
    f_clk = bm_add_quad_g(
        bm_seal,
        [(-0.34, 2.845, -5.415), (0.06, 2.845, -5.415), (0.06, 2.888, -5.432), (-0.34, 2.888, -5.432)],
        mat_idx=M_MEDIA,
        uvs=[(0.012, 0.012), (0.570, 0.012), (0.570, 0.109), (0.012, 0.109)],
    )
    bm_seal.normal_update()
    if b2g(f_clk.normal).z < 0.0:
        f_clk.normal_flip()

    # Digital Auto-Climate Faceplate
    f_ac = bm_add_quad_g(
        bm_seal,
        [(ac_ctr[0] - 0.114, ac_ctr[1] - 0.046, ac_ctr[2] + 0.020),
         (ac_ctr[0] + 0.114, ac_ctr[1] - 0.046, ac_ctr[2] + 0.020),
         (ac_ctr[0] + 0.114, ac_ctr[1] + 0.046, ac_ctr[2] + 0.020),
         (ac_ctr[0] - 0.114, ac_ctr[1] + 0.046, ac_ctr[2] + 0.020)],
        mat_idx=M_MEDIA,
        uvs=[(0.012, 0.293), (0.410, 0.293), (0.410, 0.477), (0.012, 0.477)],
    )
    bm_seal.normal_update()
    if b2g(f_ac.normal).z < 0.0:
        f_ac.normal_flip()

    # Recessed 6-Dial Instrument Cluster Gauge Face inside p#38 Binnacle
    hw_g, hh_g = 0.195, 0.090
    cx, cy, cz = dial_ctr.x, dial_ctr.y, dial_ctr.z
    dy_h = hh_g * math.cos(tilt_rad)
    dz_h = hh_g * math.sin(tilt_rad)
    gauge_face = bm_add_quad_g(
        bm_seal,
        [(cx - hw_g, cy - dy_h, cz + dz_h), (cx + hw_g, cy - dy_h, cz + dz_h),
         (cx + hw_g, cy + dy_h, cz - dz_h), (cx - hw_g, cy + dy_h, cz - dz_h)],
        mat_idx=M_GAUGE,
        uvs=[(0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0)],
    )
    bm_seal.normal_update()
    if b2g(gauge_face.normal).z < 0.0:
        gauge_face.normal_flip()

    box_project_uvs(bm_seal, scale=1.6, skip_mat_indices={M_GAUGE, M_MEDIA, M_FLOOR, M_SW}, populate_uv2_seal=True)
    obj_seal = create_mesh_obj("_tmp_ck_seal", bm_seal, seal_mats, smooth=True, recalc_normals=False, weighted_normals=True)
    obj_seal.data.calc_loop_triangles()
    ck_stats["seal_and_bezels_tris"] = len(obj_seal.data.loop_triangles)
    temp_parts.append(obj_seal)

    cockpit_obj = join_temp_objects(temp_parts, "Cockpit_Interior", weighted_normals=False)
    cockpit_obj.data.calc_loop_triangles()
    ck_stats["cockpit_total_tris"] = len(cockpit_obj.data.loop_triangles)
    print(f"[COCKPIT v0.1.8] Dual-UV High-Texel Mobihome Cockpit: {ck_stats}")
    return cockpit_obj, trim_obj, p41_surf, dial_ctr


# ---------------------------------------------------------------------------
# 3. FRONT PASSENGER DOOR, ARTICULATED PNEUMATIC DOOR_FRONT_ARM (#55) & DOOR_MID
# ---------------------------------------------------------------------------
def build_converted_doors_and_arm(wdata: bytes, mats: dict) -> tuple:
    door_origin = (1.23, 1.45, -5.56)
    temp_d = []

    # Outer painted door skin (p#46 ch1 -> livery_body with bus_body_ao + bus_body_seams_normal!)
    bm_ds = bmesh.new()
    p46, n46, u46, t46 = decode_pmg_piece(wdata, 46, uv_channel=1)
    add_pmg_piece_to_bmesh(bm_ds, norm_arr(p46), u46, t46, mat_idx=0, flip_winding=True,
                           use_pmg_uv=True, origin_g=door_origin, nrm_g=n46)
    obj_ds = create_mesh_obj("_tmp_door_skin", bm_ds, [mats["livery_body"]], smooth=True, recalc_normals=False)
    decimate_object_preserving_uv(obj_ds, ratio=0.38, delimit_uv=True, weld_dist=0.0005, weighted_normals=True)
    temp_d.append(obj_ds)

    # Door inner frame, 3D rubber perimeter gasket, ceramic-frit border & inner hinge receiver clevis
    bm_df = bmesh.new()
    for pi in (28, 29, 33):
        pf, nf, uf, tf = decode_pmg_piece(wdata, pi, uv_channel=0)
        add_pmg_piece_to_bmesh(bm_df, norm_arr(pf), uf, tf, mat_idx=0, flip_winding=True,
                               use_pmg_uv=False, origin_g=door_origin, nrm_g=nf)
    # 3D inner door-arm receiver bracket at world (1.21, 0.90, -5.16) -> local (-0.02, -0.55, +0.40)
    bm_add_box_g(bm_df, (-0.022, -0.55, 0.40), (0.032, 0.24, 0.068), mat_idx=0, bevel_w=0.004, bevel_segs=1)
    # Door window perimeter rubber gasket seal
    bm_add_box_g(bm_df, (-0.004, 0.99, 0.46), (0.022, 0.024, 0.82), mat_idx=0, bevel_w=0.003, bevel_segs=1)
    bm_add_box_g(bm_df, (-0.004, -0.27, 0.46), (0.022, 0.024, 0.82), mat_idx=0, bevel_w=0.003, bevel_segs=1)
    obj_df = create_mesh_obj("_tmp_door_frame", bm_df, [mats["mat_trim_dark"]], smooth=True, recalc_normals=False)
    decimate_object_preserving_uv(obj_df, ratio=0.24, delimit_uv=False, weld_dist=0.001)
    temp_d.append(obj_df)

    # Door upper clear glass (p#47 -> glass_windshield)
    bm_dg = bmesh.new()
    p47, n47, u47, t47 = decode_pmg_piece(wdata, 47, uv_channel=0)
    add_pmg_piece_to_bmesh(bm_dg, norm_arr(p47), u47, t47, mat_idx=0, flip_winding=True,
                           use_pmg_uv=False, origin_g=door_origin, nrm_g=n47)
    obj_dg = create_mesh_obj("_tmp_door_glass", bm_dg, [mats["glass_windshield"]], smooth=True, recalc_normals=False)
    decimate_object_preserving_uv(obj_dg, ratio=0.32, delimit_uv=False, weld_dist=0.001)
    temp_d.append(obj_dg)

    door_front = join_temp_objects(temp_d, "Door_Front", godot_origin=door_origin)

    # --- NEW MeshNode #55: Door_Front_Arm (Articulated Twin-Tube Pneumatic Pantograph Swing-Plug Hinge Arm!) ---
    # Local origin at forward-inner stepwell rotary actuator pivot (1.06, 0.72, -5.48), reaching out to Door_Front's
    # lower/mid inner bracket (1.21, 0.90, -5.16) = local (+0.15, +0.18, +0.32).
    # Rotating Door_Front_Arm around Vector3.UP (+Y) by +45 deg swings tip smoothly outward (+X=1.39m) with Door_Front!
    arm_origin = (1.060, 0.720, -5.480)
    bm_arm = bmesh.new()
    # Vertical rotary pneumatic actuator cylinder & stepwell mounting bearings at local (0, y, 0)
    bm_add_cyl_g(bm_arm, (0.0, 0.09, 0.0), 0.032, 0.032, 0.42, axis_g="Y", segs=10, mat_idx=0)
    bm_add_cyl_g(bm_arm, (0.0, -0.09, 0.0), 0.044, 0.044, 0.045, axis_g="Y", segs=10, mat_idx=1)
    bm_add_cyl_g(bm_arm, (0.0, +0.26, 0.0), 0.044, 0.044, 0.045, axis_g="Y", segs=10, mat_idx=1)
    bm_add_box_g(bm_arm, (-0.024, 0.09, -0.014), (0.046, 0.38, 0.056), mat_idx=0, bevel_w=0.004, bevel_segs=1)
    # Lower & upper parallel pantograph tubular steel arms sweeping from (0, y, 0) to (+0.150, y_end, +0.320)
    low_arm_pts = catmull_rom_pts([(0.0, -0.03, 0.0), (0.045, 0.01, 0.11), (0.105, 0.05, 0.23), (0.150, 0.08, 0.320)], 3)
    up_arm_pts = catmull_rom_pts([(0.0, 0.22, 0.0), (0.045, 0.24, 0.11), (0.105, 0.26, 0.23), (0.150, 0.28, 0.320)], 3)
    bm_add_tube_g(bm_arm, low_arm_pts, 0.016, segs=8, mat_idx=0)
    bm_add_tube_g(bm_arm, up_arm_pts, 0.015, segs=8, mat_idx=0)
    # Chrome pneumatic damper rod & diagonal stiffening strut
    bm_add_tube_g(bm_arm, [(0.02, 0.02, 0.04), (0.125, 0.23, 0.265)], 0.010, segs=8, mat_idx=1)
    # Door-side vertical carrier bar & twin clevis knuckles at local (+0.150, +0.180, +0.320) = world (1.21, 0.90, -5.16)
    bm_add_cyl_g(bm_arm, (0.150, 0.180, 0.320), 0.018, 0.018, 0.26, axis_g="Y", segs=10, mat_idx=1)
    for ky in (0.08, 0.28):
        bm_add_box_g(bm_arm, (0.152, ky, 0.320), (0.036, 0.042, 0.048), mat_idx=0, bevel_w=0.004, bevel_segs=1)
    box_project_uvs(bm_arm, scale=1.5)
    door_arm = create_mesh_obj("Door_Front_Arm", bm_arm, [mats["mat_trim_dark"], mats["mat_chrome_alloy"]],
                               godot_origin=arm_origin, smooth=True, weighted_normals=True)

    # Door_Mid marker
    bm_dm = bmesh.new()
    bm_add_box_g(bm_dm, (0.0, 0.0, 0.0), (0.012, 0.028, 0.09), mat_idx=0)
    door_mid = create_mesh_obj("Door_Mid", bm_dm, [mats["mat_trim_dark"]],
                               godot_origin=(1.22, 1.56, -0.86), smooth=False)
    return door_front, door_arm, door_mid


# ---------------------------------------------------------------------------
# 4. TWIN-TIER "RABBIT-EAR" (GUONG TAI THO) AERODYNAMIC MIRRORS + FRONT CROSSOVER MIRROR
# ---------------------------------------------------------------------------
def build_rabbit_ear_mirrors(mdata: bytes, mats: dict) -> list:
    """Authentic Vietnamese 'Guong Tai Tho' twin-tier aerodynamic coach mirrors:
      - Watertight A-pillar mounting boss (|X|_min <= 1.10m <= 1.15m) + sculpted flat-blade twin-arm geometry
      - Smooth contoured maroon outer hood (mirror_01.pmg p#3 at ratio=0.45 >= 0.42 + Weighted Normals)
      - Dual-tier black inner bezel: live MirrorSurface_L/R (doubleSided=False) strictly inset in upper main chamber
        + secondary 3D convex wide-angle glass lens in lower chamber!
      - Round front crossover blind-spot convex mirror ('guong cau loi soi can truoc') mounted cleanly on Mirror_R's
        forward boom at (1.03, 2.66, -6.18), high in top-right (1P py ~ 152 px) with ZERO 1P road or mirror obstruction!
    """
    out_objs = []
    p3_raw, n3_raw, u3_raw, t3_raw = decode_pmg_piece(mdata, 3, uv_channel=0)
    p3_norm = norm_arr(p3_raw, offset_raw=LOC_MIRROR)

    mirror_specs = [
        (
            "Mirror_L", "MirrorSurface_L", True,
            (-1.16, 2.78, -5.34),
            Vector((-1.430, 2.264, -5.610)),
            # Primary upper flat-blade aero boom (x, y, z, half_w_horiz, half_h_blade)
            [
                (-1.09, 2.79, -5.32, 0.046, 0.032),
                (-1.19, 2.80, -5.36, 0.052, 0.028),
                (-1.32, 2.80, -5.47, 0.048, 0.024),
                (-1.42, 2.73, -5.57, 0.042, 0.022),
                (-1.44, 2.58, -5.61, 0.036, 0.024),
                (-1.430, 2.44, -5.610, 0.032, 0.026),
            ],
            # Secondary lower twin-arm stabilizer blade ("Rabbit-Ear" twin-strut loop!)
            [
                (-1.10, 2.68, -5.33, 0.032, 0.018),
                (-1.22, 2.67, -5.41, 0.034, 0.016),
                (-1.35, 2.63, -5.53, 0.030, 0.015),
                (-1.43, 2.52, -5.60, 0.028, 0.016),
            ],
        ),
        (
            "Mirror_R", "MirrorSurface_R", False,
            ( 1.16, 2.78, -5.39),
            Vector(( 1.210, 2.274, -6.440)),
            [
                ( 1.09, 2.79, -5.38, 0.046, 0.032),
                ( 1.19, 2.80, -5.45, 0.052, 0.028),
                ( 1.29, 2.81, -5.68, 0.050, 0.025),
                ( 1.32, 2.80, -6.04, 0.046, 0.023),
                ( 1.26, 2.72, -6.34, 0.040, 0.022),
                ( 1.22, 2.57, -6.43, 0.035, 0.024),
                ( 1.210, 2.44, -6.440, 0.032, 0.026),
            ],
            [
                ( 1.10, 2.68, -5.40, 0.032, 0.018),
                ( 1.23, 2.68, -5.60, 0.034, 0.016),
                ( 1.29, 2.67, -5.98, 0.032, 0.015),
                ( 1.25, 2.60, -6.32, 0.029, 0.015),
                ( 1.215, 2.50, -6.43, 0.028, 0.016),
            ],
        ),
    ]

    def build_flat_blade_arm(bm_arm, spine_pts, origin_g, mat_i=0):
        """Loft a sleek flat-blade aerodynamic airfoil cross-section along spine_pts."""
        ox, oy, oz = origin_g
        segs = 10
        ctrl_xyz = [(p[0], p[1], p[2]) for p in spine_pts]
        smooth_xyz = catmull_rom_pts(ctrl_xyz, 2)
        n_sm = len(smooth_xyz)
        n_raw = len(spine_pts)
        r_ws, r_hs = [], []
        for idx in range(n_sm):
            t = (idx / float(max(1, n_sm - 1))) * (n_raw - 1)
            i0 = min(n_raw - 2, int(t))
            fr = t - i0
            r_ws.append(spine_pts[i0][3] * (1.0 - fr) + spine_pts[i0 + 1][3] * fr)
            r_hs.append(spine_pts[i0][4] * (1.0 - fr) + spine_pts[i0 + 1][4] * fr)

        pts3 = [Vector(p) for p in smooth_xyz]
        rings = []
        prev_bx = None
        for idx, c in enumerate(pts3):
            if idx == 0:
                tang = (pts3[1] - pts3[0]).normalized()
            elif idx == n_sm - 1:
                tang = (pts3[-1] - pts3[-2]).normalized()
            else:
                tang = (pts3[idx + 1] - pts3[idx - 1]).normalized()
            if prev_bx is None:
                ref = Vector((0.0, 1.0, 0.0)) if abs(tang.y) < 0.85 else Vector((0.0, 0.0, 1.0))
                b_x = tang.cross(ref).normalized()
            else:
                b_x = prev_bx - tang * prev_bx.dot(tang)
                if b_x.length < 1e-4:
                    b_x = tang.cross(Vector((1.0, 0.0, 0.0))).normalized()
                else:
                    b_x.normalize()
            b_y = tang.cross(b_x).normalized()
            prev_bx = b_x
            rw, rh = r_ws[idx], r_hs[idx]
            ring = []
            for s in range(segs):
                a = 2.0 * math.pi * s / segs
                # Superellipse airfoil flat-blade profile
                ca, sa = math.cos(a), math.sin(a)
                sx_e = math.copysign(abs(ca) ** 0.78, ca) * rw
                sy_e = math.copysign(abs(sa) ** 0.88, sa) * rh
                wp = c + b_x * sx_e + b_y * sy_e
                ring.append(bm_arm.verts.new(g2b(wp.x - ox, wp.y - oy, wp.z - oz)))
            rings.append(ring)
        for i in range(len(rings) - 1):
            r0, r1 = rings[i], rings[i + 1]
            for s in range(segs):
                sn = (s + 1) % segs
                f = bm_arm.faces.new((r0[s], r0[sn], r1[sn], r1[s]))
                f.material_index = mat_i
        for end_ring, rev in ((rings[0], True), (rings[-1], False)):
            f = bm_arm.faces.new(list(reversed(end_ring)) if rev else end_ring)
            f.material_index = mat_i

    for m_name, s_name, is_left, mount_g, head_c, upper_spine, lower_spine in mirror_specs:
        temp_m = []
        ox, oy, oz = mount_g

        to_eye = (EYE_1P - head_c).normalized()
        up_world = Vector((0.0, 1.0, 0.0))
        right_m = up_world.cross(to_eye).normalized()
        up_m = to_eye.cross(right_m).normalized()
        if up_m.y < 0.0:
            up_m = -up_m
        R_eye = np.column_stack([
            [right_m.x, right_m.y, right_m.z],
            [up_m.x,    up_m.y,    up_m.z],
            [to_eye.x,  to_eye.y,  to_eye.z],
        ])

        # 1) Twin-Arm Flat-Blade Boom + Watertight A-Pillar Boss + Dual-Tier Inner Bezel + Lower Wide-Angle Convex Lens
        bm_arm = bmesh.new()
        build_flat_blade_arm(bm_arm, upper_spine, mount_g, mat_i=0)
        build_flat_blade_arm(bm_arm, lower_spine, mount_g, mat_i=0)
        sgn = -1.0 if is_left else 1.0
        # Sculpted A-pillar aerodynamic twin-arm mounting boss (|X|_min <= 1.09m!)
        bm_add_box_g(bm_arm, (sgn * 0.005, -0.035, -0.005), (0.115, 0.215, 0.165), mat_idx=0, bevel_w=0.016, bevel_segs=2)

        def add_oriented_box(bm_t, loc_c, loc_sz, mat_i=0):
            hx, hy, hz = loc_sz[0] * 0.5, loc_sz[1] * 0.5, loc_sz[2] * 0.5
            cx, cy, cz = loc_c
            corners_l = [
                (cx - hx, cy - hy, cz - hz), (cx + hx, cy - hy, cz - hz),
                (cx + hx, cy + hy, cz - hz), (cx - hx, cy + hy, cz - hz),
                (cx - hx, cy - hy, cz + hz), (cx + hx, cy - hy, cz + hz),
                (cx + hx, cy + hy, cz + hz), (cx - hx, cy + hy, cz + hz),
            ]
            vs = []
            for p_l in corners_l:
                wp = head_c + right_m * p_l[0] + up_m * p_l[1] + to_eye * p_l[2]
                vs.append(bm_t.verts.new(g2b(wp.x - ox, wp.y - oy, wp.z - oz)))
            for quad in ((0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (2, 3, 7, 6), (0, 4, 7, 3), (1, 2, 6, 5)):
                f = bm_t.faces.new([vs[i] for i in quad])
                f.material_index = mat_i

        # Dual-tier recessed black inner bezel frame (Upper main chamber + Horizontal divider bar + Lower convex chamber)
        add_oriented_box(bm_arm, (0.0,  0.0,   0.052), (0.180, 0.402, 0.046), mat_i=0)
        add_oriented_box(bm_arm, (0.0,  0.193, 0.082), (0.184, 0.018, 0.018), mat_i=0)  # Top rim
        add_oriented_box(bm_arm, (0.0, -0.193, 0.082), (0.184, 0.018, 0.018), mat_i=0)  # Bottom rim
        add_oriented_box(bm_arm, (0.0, -0.072, 0.083), (0.182, 0.018, 0.020), mat_i=0)  # Dual-tier divider bar!
        add_oriented_box(bm_arm, (-0.084, 0.0, 0.082), (0.018, 0.378, 0.018), mat_i=0)  # Left rim
        add_oriented_box(bm_arm, ( 0.084, 0.0, 0.082), (0.018, 0.378, 0.018), mat_i=0)  # Right rim

        # Secondary 3D Curved Convex Wide-Angle Glass Lens in Lower Chamber (y_loc in [-0.180..-0.086], mat_chrome_alloy!)
        nx_g, ny_g = 4, 4
        conv_grid = []
        for iy in range(ny_g + 1):
            ty = -1.0 + 2.0 * (iy / float(ny_g))
            yl = -0.133 + ty * 0.046
            row_v = []
            for ix in range(nx_g + 1):
                tx = -1.0 + 2.0 * (ix / float(nx_g))
                xl = tx * 0.070
                bulge = 0.080 + 0.007 * max(0.0, 1.0 - 0.55 * (tx * tx + ty * ty))
                wp = head_c + right_m * xl + up_m * yl + to_eye * bulge
                row_v.append(bm_arm.verts.new(g2b(wp.x - ox, wp.y - oy, wp.z - oz)))
            conv_grid.append(row_v)
        for iy in range(ny_g):
            for ix in range(nx_g):
                fc = bm_arm.faces.new((conv_grid[iy][ix], conv_grid[iy][ix + 1], conv_grid[iy + 1][ix + 1], conv_grid[iy + 1][ix]))
                fc.material_index = 1

        # Round Front Crossover Blind-Spot Convex Mirror ('guong cau loi soi can truoc') mounted on Mirror_R's forward boom!
        if not is_left:
            xo_ctr = Vector((1.03, 2.66, -6.18))
            # Curved support stalk branching cleanly off Mirror_R's forward boom (1.27, 2.75, -6.16)
            xo_arm = [(1.27 - ox, 2.75 - oy, -6.16 - oz), (1.15 - ox, 2.72 - oy, -6.18 - oz), (xo_ctr.x - ox, xo_ctr.y - oy, xo_ctr.z - oz)]
            bm_add_tube_g(bm_arm, catmull_rom_pts(xo_arm, 3), 0.013, segs=10, mat_idx=0)
            # Aimed diagonally downward/back toward front bumper & driver eye
            xo_dir = (Vector((0.15, 1.35, -5.20)) - xo_ctr).normalized()
            xo_r = Vector((0.0, 1.0, 0.0)).cross(xo_dir).normalized()
            xo_u = xo_dir.cross(xo_r).normalized()
            r_xo = 0.082
            # Black aerodynamic circular backing dome + gleaming convex blind-spot mirror face
            n_az, n_rr = 16, 3
            for is_glass_face, mat_xo, z_sgn, bulge_h in ((False, 0, -1.0, 0.036), (True, 1, +1.0, 0.016)):
                ctr_v = bm_arm.verts.new(g2b(
                    xo_ctr.x + xo_dir.x * z_sgn * bulge_h - ox,
                    xo_ctr.y + xo_dir.y * z_sgn * bulge_h - oy,
                    xo_ctr.z + xo_dir.z * z_sgn * bulge_h - oz,
                ))
                rings_xo = []
                for ir in range(1, n_rr + 1):
                    fr = ir / float(n_rr)
                    rad_cur = r_xo * fr * (0.93 if is_glass_face else 1.0)
                    zz = z_sgn * bulge_h * math.sqrt(max(0.0, 1.0 - fr * fr * 0.88))
                    ring_x = []
                    for ia in range(n_az):
                        aa = 2.0 * math.pi * ia / n_az
                        wp = xo_ctr + xo_r * (math.cos(aa) * rad_cur) + xo_u * (math.sin(aa) * rad_cur) + xo_dir * zz
                        ring_x.append(bm_arm.verts.new(g2b(wp.x - ox, wp.y - oy, wp.z - oz)))
                    rings_xo.append(ring_x)
                for ia in range(n_az):
                    ian = (ia + 1) % n_az
                    tri = (ctr_v, rings_xo[0][ia], rings_xo[0][ian]) if is_glass_face else (ctr_v, rings_xo[0][ian], rings_xo[0][ia])
                    ft = bm_arm.faces.new(tri)
                    ft.material_index = mat_xo
                for ir in range(n_rr - 1):
                    for ia in range(n_az):
                        ian = (ia + 1) % n_az
                        q = (
                            (rings_xo[ir][ia], rings_xo[ir + 1][ia], rings_xo[ir + 1][ian], rings_xo[ir][ian])
                            if is_glass_face else
                            (rings_xo[ir][ia], rings_xo[ir][ian], rings_xo[ir + 1][ian], rings_xo[ir + 1][ia])
                        )
                        fq = bm_arm.faces.new(q)
                        fq.material_index = mat_xo

        box_project_uvs(bm_arm, scale=1.5)
        bmesh.ops.recalc_face_normals(bm_arm, faces=bm_arm.faces)
        obj_arm = create_mesh_obj(f"_tmp_{m_name}_arm", bm_arm, [mats["mat_trim_dark"], mats["mat_chrome_alloy"]],
                                  smooth=True, recalc_normals=False, weighted_normals=True)
        temp_m.append(obj_arm)

        # 2) Smooth Contoured Maroon Outer Mirror Hood (p#3 at ratio=0.45 >= 0.42 + Weighted Normals!)
        side_mask = (p3_norm[:, 0] < -0.5) if is_left else (p3_norm[:, 0] > 0.5)
        p3_side = p3_norm[side_mask]
        p3_ctr_raw = 0.5 * (p3_side.min(axis=0) + p3_side.max(axis=0))
        p3_rot = (p3_norm - p3_ctr_raw) @ R_eye.T + np.array([head_c.x, head_c.y, head_c.z])
        n3_rot = n3_raw @ R_eye.T

        bm_cap = bmesh.new()
        add_pmg_piece_to_bmesh(
            bm_cap, p3_rot, u3_raw, t3_raw, mat_idx=0,
            flip_winding=True, use_pmg_uv=False, origin_g=mount_g,
            keep_tri_fn=lambda c, a, b, d, hc=head_c: (abs(c[0] - hc.x) < 0.35 and abs(c[2] - hc.z) < 0.35),
            nrm_g=n3_rot,
            uv_override_fn=lambda p, _n: (0.61, 1.0 - 0.550),
        )
        obj_cap = create_mesh_obj(f"_tmp_{m_name}_cap", bm_cap, [mats["livery_body"]],
                                  smooth=True, recalc_normals=False)
        decimate_object_preserving_uv(obj_cap, ratio=0.43, delimit_uv=False, weld_dist=0.0008, weighted_normals=True)
        temp_m.append(obj_cap)

        m_obj = join_temp_objects(temp_m, m_name, godot_origin=mount_g)
        out_objs.append(m_obj)

        # 3) Live MirrorSurface_L/R Quad strictly inset inside Upper Main Chamber (doubleSided=False!)
        bm_s = bmesh.new()
        surf_g = head_c + up_m * 0.060 + to_eye * 0.084
        hw, hh = 0.070, 0.114
        p_bl = -right_m * hw - up_m * hh
        p_br = +right_m * hw - up_m * hh
        p_tr = +right_m * hw + up_m * hh
        p_tl = -right_m * hw + up_m * hh
        f_surf = bm_add_quad_g(
            bm_s,
            [(p_bl.x, p_bl.y, p_bl.z), (p_br.x, p_br.y, p_br.z),
             (p_tr.x, p_tr.y, p_tr.z), (p_tl.x, p_tl.y, p_tl.z)],
            mat_idx=0, uvs=[(0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0)],
        )
        bm_s.normal_update()
        if b2g(f_surf.normal).dot(to_eye) < 0.0:
            f_surf.normal_flip()
        s_obj = create_mesh_obj(s_name, bm_s, [mats["mat_mirror_surface"]],
                                godot_origin=(surf_g.x, surf_g.y, surf_g.z),
                                smooth=False, recalc_normals=False)
        out_objs.append(s_obj)
    return out_objs


# ---------------------------------------------------------------------------
# 5. PBR VULCANIZED RADIAL TIRES (mat_tire_rubber: 4-Groove Tread + 295/80R22.5 Sidewall UVs)
# ---------------------------------------------------------------------------
def build_wheel_tire(name: str, godot_origin, is_dual: bool, is_right: bool, mats: dict) -> bpy.types.Object:
    bm = bmesh.new()
    uv_l = bm.loops.layers.uv.verify()
    sgn = 1.0 if is_right else -1.0

    def add_radial_tire(x_off: float, width: float):
        r_out, r_sh, r_mid, r_bd = 0.510, 0.494, 0.398, 0.281
        hw = width * 0.5
        # Smooth rounded radial carcass profile (normal map carries fine 4-groove & sidewall lettering relief!)
        # j=0..2: left sidewall; j=3..6: highway tread crown; j=6..8: right sidewall
        profile = [
            (x_off - hw * 0.88, r_bd),
            (x_off - hw * 1.02, r_mid),
            (x_off - hw * 0.92, r_sh),
            (x_off - hw * 0.72, r_out),
            (x_off - hw * 0.24, r_out + 0.001),
            (x_off + hw * 0.24, r_out + 0.001),
            (x_off + hw * 0.72, r_out),
            (x_off + hw * 0.92, r_sh),
            (x_off + hw * 1.02, r_mid),
            (x_off + hw * 0.88, r_bd),
        ]
        n_rad = 28
        rings = []
        for s in range(n_rad):
            a = 2.0 * math.pi * s / n_rad
            ca, sa = math.cos(a), math.sin(a)
            rings.append([bm.verts.new(g2b(px, pr * sa, pr * ca)) for px, pr in profile])

        for s in range(n_rad):
            sn = (s + 1) % n_rad
            a0 = 2.0 * math.pi * s / n_rad
            a1 = 2.0 * math.pi * (s + 1) / n_rad
            u0_tr = (s / float(n_rad)) * 3.0
            u1_tr = ((s + 1) / float(n_rad)) * 3.0
            for j in range(len(profile) - 1):
                f = bm.faces.new((rings[s][j], rings[sn][j], rings[sn][j + 1], rings[s][j + 1]))
                f.material_index = 0
                if j in (0, 1, 7, 8):
                    # Polar sidewall UV mapped onto top disk (0.5, 0.75) of tire_coach_albedo/normal (un-mirrored on both -X and +X outer faces!)
                    r0_n = max(0.0, min(1.0, (profile[j][1] - r_bd) / (r_sh - r_bd)))
                    r1_n = max(0.0, min(1.0, (profile[j + 1][1] - r_bd) / (r_sh - r_bd)))
                    ruv0 = 0.122 + 0.112 * r0_n
                    ruv1 = 0.122 + 0.112 * r1_n
                    dir_s = 1.0 if j < 3 else -1.0
                    uvs_q = [
                        (0.5 + dir_s * math.cos(a0) * ruv0, 0.75 + math.sin(a0) * ruv0),
                        (0.5 + dir_s * math.cos(a1) * ruv0, 0.75 + math.sin(a1) * ruv0),
                        (0.5 + dir_s * math.cos(a1) * ruv1, 0.75 + math.sin(a1) * ruv1),
                        (0.5 + dir_s * math.cos(a0) * ruv1, 0.75 + math.sin(a0) * ruv1),
                    ]
                else:
                    # Circumferential 4-groove highway tread band (Blender v in [0.02..0.46])
                    t0_v = 0.02 + 0.44 * ((j - 2) / 5.0)
                    t1_v = 0.02 + 0.44 * ((j - 1) / 5.0)
                    uvs_q = [(u0_tr, t0_v), (u1_tr, t0_v), (u1_tr, t1_v), (u0_tr, t1_v)]
                for lp, uvp in zip(f.loops, uvs_q):
                    lp[uv_l].uv = uvp

    if is_dual:
        add_radial_tire(-0.148, 0.246)
        add_radial_tire(+0.148, 0.246)
        hub_fs = bm_add_cyl_g(bm, (-sgn * 0.11, 0.0, 0.0), 0.245, 0.245, 0.18, axis_g="X", segs=18, mat_idx=1)
    else:
        add_radial_tire(0.0, 0.295)
        hub_fs = bm_add_cyl_g(bm, (-sgn * 0.06, 0.0, 0.0), 0.238, 0.238, 0.14, axis_g="X", segs=18, mat_idx=1)
    for f in hub_fs:
        for lp in f.loops:
            lp[uv_l].uv = (0.5, 0.75)

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return create_mesh_obj(name, bm, [mats["mat_tire_rubber"], mats["mat_trim_dark"]],
                           godot_origin=godot_origin, smooth=True, recalc_normals=False, weighted_normals=True)


# ---------------------------------------------------------------------------
# 6. DUAL-UV HERO STEERING WHEEL, PANTOGRAPH WIPERS, DIN SWITCHES & PARKINGBRAKELEVER (#54)
# ---------------------------------------------------------------------------
def build_steering_wheel(adata: bytes, mats: dict) -> tuple:
    p15, n15, u15, t15 = decode_pmg_piece(adata, 15, uv_channel=0)
    p15_g = norm_arr(p15, offset_raw=LOC_INTERIOR)
    ctr_rough = p15_g.mean(axis=0)

    centered = p15_g - ctr_rough
    _, _, vt = np.linalg.svd(centered, full_matrices=False)
    ez = vt[2].astype(np.float64)
    if ez[2] < 0.0:
        ez = -ez
    ez /= np.linalg.norm(ez)
    world_up = np.array([0.0, 1.0, 0.0], dtype=np.float64)
    ex0 = np.cross(world_up, ez)
    ex0 /= np.linalg.norm(ex0)
    ey0 = np.cross(ez, ex0)
    ey0 /= np.linalg.norm(ey0)
    R0 = np.vstack([ex0, ey0, ez])

    R_rot90 = np.array([[0.0, 1.0, 0.0], [-1.0, 0.0, 0.0], [0.0, 0.0, 1.0]], dtype=np.float64)
    R_to_local = R_rot90 @ R0

    lp15_pre = (p15_g - ctr_rough) @ R_to_local.T
    rim_xy_ctr = np.array([
        0.5 * (lp15_pre[:, 0].min() + lp15_pre[:, 0].max()),
        0.5 * (lp15_pre[:, 1].min() + lp15_pre[:, 1].max()),
        0.0,
    ], dtype=np.float64)
    ctr_true = ctr_rough + rim_xy_ctr @ R_to_local

    def to_sw_local(pts_g: np.ndarray, nrms_g: np.ndarray):
        return (pts_g - ctr_true) @ R_to_local.T, nrms_g @ R_to_local.T

    temp_sw = []
    # 1) Dual-UV Sculpted 4-Spoke Leather Wheel (TEXCOORD_0 = 7.5 repeats/m stitched Nappa tile; TEXCOORD_1 = volang_ab.dds!)
    bm15 = bmesh.new()
    lp15, ln15 = to_sw_local(p15_g, n15)
    add_pmg_piece_to_bmesh(
        bm15, lp15, u15, t15, mat_idx=0, flip_winding=True, use_pmg_uv=False, nrm_g=ln15,
        uv_override_fn=lambda p, _n: (float(p[0]) * 7.5, float(p[1]) * 7.5),
        uv2_fn=lambda _p, uv_raw: map_volang_ab_to_uv2(uv_raw[0], uv_raw[1]),
    )
    o15 = create_mesh_obj("_tmp_sw_rim", bm15, [mats["mat_swheel_leather"]], smooth=True, recalc_normals=False)
    decimate_object_preserving_uv(o15, ratio=0.70, delimit_uv=False, weld_dist=0.0004, weighted_normals=True)
    temp_sw.append(o15)

    # 2) Metallic spoke U-bezel & multifunction pod chrome surrounds (anim#18, 14, 16)
    bm_chr = bmesh.new()
    for pid in (18, 14, 16):
        pc, nc, uc, tc = decode_pmg_piece(adata, pid, uv_channel=0)
        lpc, lnc = to_sw_local(norm_arr(pc, offset_raw=LOC_INTERIOR), nc)
        add_pmg_piece_to_bmesh(
            bm_chr, lpc, uc, tc, mat_idx=0, flip_winding=True, use_pmg_uv=False, nrm_g=lnc,
            uv_override_fn=lambda p, _n: (float(p[0]) * 2.0, float(p[1]) * 2.0),
            uv2_fn=lambda _p, _uv: (0.92, 0.94),
        )
    o_chr = create_mesh_obj("_tmp_sw_chrome", bm_chr, [mats["mat_chrome_alloy"]], smooth=True, recalc_normals=False)
    decimate_object_preserving_uv(o_chr, ratio=0.52, delimit_uv=False, weld_dist=0.0006)
    temp_sw.append(o_chr)

    # 3) Multifunction Thumb Button Pods (anim#12 Left + anim#17 Right)
    bm_pods = bmesh.new()
    for pid, u_lo, u_hi in ((12, 0.595, 0.785), (17, 0.795, 0.985)):
        pp, np_n, up, tp = decode_pmg_piece(adata, pid, uv_channel=0)
        lpp, lnp = to_sw_local(norm_arr(pp, offset_raw=LOC_INTERIOR), np_n)
        x0, x1 = float(lpp[:, 0].min()), float(lpp[:, 0].max())
        y0, y1 = float(lpp[:, 1].min()), float(lpp[:, 1].max())
        dx_s, dy_s = max(1e-4, x1 - x0), max(1e-4, y1 - y0)
        add_pmg_piece_to_bmesh(
            bm_pods, lpp, up, tp, mat_idx=0, flip_winding=True, use_pmg_uv=False, nrm_g=lnp,
            uv_override_fn=lambda p, _n, x0=x0, dx_s=dx_s, y0=y0, dy_s=dy_s, u_lo=u_lo, u_hi=u_hi: (
                u_lo + float(np.clip(((p[0] - x0) / dx_s - 0.10) / 0.80, 0.0, 1.0)) * (u_hi - u_lo),
                0.016 + float(np.clip(((p[1] - y0) / dy_s - 0.08) / 0.84, 0.0, 1.0)) * (0.135 - 0.016),
            ),
            uv2_fn=lambda _p, _uv: (0.92, 0.94),
        )
    o_pods = create_mesh_obj("_tmp_sw_mfb", bm_pods, [mats["mat_cockpit_media"]], smooth=True, recalc_normals=False)
    decimate_object_preserving_uv(o_pods, ratio=0.45, delimit_uv=False, weld_dist=0.0006)
    temp_sw.append(o_pods)

    # 4) Sculpted 3D Center Airbag Boss Medallion + Original VietBus Chrome Diamond Crest
    bm_crest = bmesh.new()
    hub_mask = (np.hypot(lp15[:, 0], lp15[:, 1]) < 0.055)
    z_hub = float(np.quantile(lp15[hub_mask, 2], 0.96)) if hub_mask.any() else 0.026
    bm_add_cyl_g(bm_crest, (0.0, 0.0, z_hub + 0.008), 0.046, 0.042, 0.012, axis_g="Z", segs=24, mat_idx=0)
    bm_add_cyl_g(bm_crest, (0.0, 0.0, z_hub + 0.014), 0.040, 0.038, 0.004, axis_g="Z", segs=24, mat_idx=1)
    bm_add_cyl_g(bm_crest, (0.0, 0.0, z_hub + 0.015), 0.034, 0.033, 0.004, axis_g="Z", segs=24, mat_idx=0)
    mat_d = Matrix.Translation(g2b(0.0, 0.0, z_hub + 0.019)) @ Matrix.Rotation(math.radians(45.0), 4, "Y") @ Matrix.Diagonal((0.022, 0.006, 0.022, 1.0))
    ret = bmesh.ops.create_cube(bm_crest, size=1.0, matrix=mat_d)
    for f in {f for v in ret["verts"] for f in v.link_faces}:
        f.material_index = 1
    box_project_uvs(bm_crest, scale=4.0, populate_uv2_seal=True)
    o_crest = create_mesh_obj("_tmp_sw_crest", bm_crest, [mats["mat_trim_dark"], mats["mat_chrome_alloy"]],
                              smooth=True, recalc_normals=True)
    temp_sw.append(o_crest)

    sw_origin = ctr_true + SW_SHIFT
    sw_obj = join_temp_objects(temp_sw, "SteeringWheel", godot_origin=(float(sw_origin[0]), float(sw_origin[1]), float(sw_origin[2])))
    sw_obj.data.calc_loop_triangles()
    print(f"[SWHEEL v0.1.8] Dual-UV Hero 4-Spoke Wheel = {len(sw_obj.data.loop_triangles)} tris")
    sw_obj.rotation_mode = "XYZ"
    sw_obj.rotation_euler = Euler((math.radians(-58.0), 0.0, 0.0), "XYZ")
    return sw_obj, Vector((float(sw_origin[0]), float(sw_origin[1]), float(sw_origin[2])))


def build_wiper(name: str, godot_origin, side_sign: float, mats: dict) -> bpy.types.Object:
    """Upgraded commercial dual-arm pantograph wiper linkage, motor pivot caps, bridge clips & sub-yokes!"""
    bm = bmesh.new()
    # Molded motor drive pivot cap + secondary idler pivot cap
    bm_add_cyl_g(bm, (0.0, 0.0, 0.0), 0.025, 0.022, 0.048, axis_g="Z", segs=14, mat_idx=0)
    bm_add_cyl_g(bm, (0.0, 0.0, -0.024), 0.016, 0.012, 0.014, axis_g="Z", segs=12, mat_idx=1)
    bm_add_cyl_g(bm, (side_sign * 0.085, -0.012, 0.004), 0.018, 0.016, 0.036, axis_g="Z", segs=12, mat_idx=0)
    # Dual parallel pantograph tubular arms + center cross-bridge clip + wrist clevis
    bm_add_tube_g(bm, [(0.0, 0.008, -0.012), (side_sign * 0.24, 0.145, 0.012), (side_sign * 0.48, 0.222, 0.062)],
                  [0.010, 0.009, 0.008], segs=8, mat_idx=0)
    bm_add_tube_g(bm, [(side_sign * 0.085, -0.012, -0.008), (side_sign * 0.30, 0.118, 0.016), (side_sign * 0.48, 0.198, 0.062)],
                  [0.008, 0.007, 0.007], segs=8, mat_idx=0)
    # Mid-span pantograph bridge clip & upper wrist saddle clip
    bm_add_box_g(bm, (side_sign * 0.26, 0.132, 0.014), (0.022, 0.042, 0.018), mat_idx=0, bevel_w=0.003, bevel_segs=1)
    bm_add_box_g(bm, (side_sign * 0.48, 0.212, 0.063), (0.034, 0.040, 0.022), mat_idx=0, bevel_w=0.004, bevel_segs=1)
    # Whippletree primary aero bridge + twin sub-yoke clips + long curved rubber squeegee blade
    bm_add_tube_g(bm, [(side_sign * 0.22, 0.196, 0.020), (side_sign * 0.48, 0.224, 0.064), (side_sign * 0.74, 0.244, 0.120)],
                  0.007, segs=6, mat_idx=0)
    for bx_c, by_c, bz_c in ((0.22, 0.192, 0.020), (0.74, 0.240, 0.120)):
        bm_add_box_g(bm, (side_sign * bx_c, by_c, bz_c), (0.024, 0.016, 0.014), mat_idx=0)
    bm_add_tube_g(bm, [(side_sign * 0.06, 0.180, 0.004), (side_sign * 0.48, 0.216, 0.065), (side_sign * 0.88, 0.248, 0.148)],
                  0.010, segs=8, mat_idx=0)
    box_project_uvs(bm, scale=2.0)
    return create_mesh_obj(name, bm, [mats["mat_trim_dark"], mats["mat_chrome_alloy"]], godot_origin=godot_origin, smooth=True)


def build_cockpit_animated_parts(idata: bytes, mats: dict, p41_surf: tuple, dial_ctr: Vector, sw_origin: Vector) -> list:
    """Build 3D Needles, Dash_LCD_Surface, Dash_Backlight, Smooth-Boot GearLever (ratio >= 0.65),
    ParkingBrakeLever (#54), Stalks, Pedals & 8 Low-Profile Commercial DIN Rocker Switches (Btn_*)!
    """
    objs = []
    tilt_deg = -40.0
    tilt_rad = math.radians(40.0)
    n_dial = Vector((0.0, math.sin(tilt_rad), math.cos(tilt_rad)))

    # 1. Solid 3D Needles
    dx_dial = (228.0 / 1024.0 - 0.5) * 0.390
    for nname, dx in (("Needle_Speed", dx_dial), ("Needle_RPM", -dx_dial)):
        bm = bmesh.new()
        orange_col = (1.00, 0.28, 0.06, 1.0)
        pf = [(-0.0042, -0.011,  0.002), (0.0042, -0.011,  0.002),
              ( 0.0014,  0.062,  0.002), (-0.0014,  0.062,  0.002)]
        pb = [(-0.0042, -0.011, -0.002), (0.0042, -0.011, -0.002),
              ( 0.0014,  0.062, -0.002), (-0.0014,  0.062, -0.002)]
        vf = [bm.verts.new(g2b(*p)) for p in pf]
        vb = [bm.verts.new(g2b(*p)) for p in pb]
        col_layer = get_vcol_layer(bm)
        nfs = [bm.faces.new(vf), bm.faces.new(list(reversed(vb)))]
        for i in range(4):
            inext = (i + 1) % 4
            nfs.append(bm.faces.new((vf[i], vb[i], vb[inext], vf[inext])))
        for f in nfs:
            f.material_index = 0
            for lp in f.loops:
                lp[col_layer] = orange_col
        bm_add_cyl_g(bm, (0.0, 0.0, 0.001), 0.009, 0.008, 0.007, axis_g="Z", segs=12, mat_idx=1)
        pos = dial_ctr + Vector((dx, 0.0, 0.0)) + n_dial * 0.008
        objs.append(create_mesh_obj(nname, bm, [mats["mat_emissive_parts"], mats["mat_trim_dark"]],
                                    godot_origin=(pos.x, pos.y, pos.z), godot_rot_deg=(tilt_deg, 0.0, 0.0), smooth=False))

    # 2. Exact 1:1.4 Portrait Dash_LCD_Surface (0.100m x 0.140m)
    bm_lcd = bmesh.new()
    lw, lh = 0.050, 0.070
    f_lcd = bm_add_quad_g(
        bm_lcd, [(-lw, -lh, 0.0), (lw, -lh, 0.0), (lw, lh, 0.0), (-lw, lh, 0.0)],
        mat_idx=0, uvs=[(0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0)],
        vcol=(0.06, 0.24, 0.34, 1.0),
    )
    bm_lcd.normal_update()
    if b2g(f_lcd.normal).z < 0.0:
        f_lcd.normal_flip()
    lcd_pos = dial_ctr + n_dial * 0.003
    objs.append(create_mesh_obj("Dash_LCD_Surface", bm_lcd, [mats["mat_emissive_parts"]],
                                godot_origin=(lcd_pos.x, lcd_pos.y, lcd_pos.z),
                                godot_rot_deg=(tilt_deg, 0.0, 0.0), smooth=False, recalc_normals=False))

    # 3. Hollow Perimeter Dash_Backlight Bezel
    bm_bl = bmesh.new()
    bl_col = (0.34, 0.82, 0.96, 1.0)
    fw, fh, bar, thick = 0.386, 0.178, 0.005, 0.004
    bm_add_box_g(bm_bl, (0.0,  fh * 0.5, 0.0), (fw, bar, thick), mat_idx=0, vcol=bl_col)
    bm_add_box_g(bm_bl, (0.0, -fh * 0.5, 0.0), (fw, bar, thick), mat_idx=0, vcol=bl_col)
    bm_add_box_g(bm_bl, (-fw * 0.5, 0.0, 0.0), (bar, fh - bar, thick), mat_idx=0, vcol=bl_col)
    bm_add_box_g(bm_bl, ( fw * 0.5, 0.0, 0.0), (bar, fh - bar, thick), mat_idx=0, vcol=bl_col)
    bl_pos = dial_ctr - n_dial * 0.003
    objs.append(create_mesh_obj("Dash_Backlight", bm_bl, [mats["mat_emissive_parts"]],
                                godot_origin=(bl_pos.x, bl_pos.y, bl_pos.z),
                                godot_rot_deg=(tilt_deg, 0.0, 0.0), smooth=False))

    # 4. Smooth-Boot Sculpted Floor GearLever (p#2 accordion boot at ratio=0.68 >= 0.65 + Weighted Normals!)
    p2, n2, u2, t2 = decode_pmg_piece(idata, 2, uv_channel=0)
    p2_g = norm_arr(p2, offset_raw=LOC_INTERIOR) + DASH_SHIFT
    gl_origin = (float(p2_g[:, 0].mean()), float(p2_g[:, 1].min()) + 0.04, float(p2_g[:, 2].mean()))
    temp_gl = []
    for pid, mat_k, ratio in ((2, "mat_trim_dark", 0.68), (10, "mat_chrome_alloy", 0.55), (22, "mat_trim_dark", 0.66)):
        pg_i, ng_i, ug_i, tg_i = decode_pmg_piece(idata, pid, uv_channel=0)
        pg_s = norm_arr(pg_i, offset_raw=LOC_INTERIOR) + DASH_SHIFT
        bm_g = bmesh.new()
        add_pmg_piece_to_bmesh(bm_g, pg_s, ug_i, tg_i, mat_idx=0, flip_winding=True,
                               use_pmg_uv=False, origin_g=gl_origin, nrm_g=ng_i)
        og = create_mesh_obj(f"_tmp_gl_{pid}", bm_g, [mats[mat_k]], smooth=True, recalc_normals=False)
        decimate_object_preserving_uv(og, ratio=ratio, delimit_uv=False, weld_dist=0.0006, weighted_normals=True)
        temp_gl.append(og)
    objs.append(join_temp_objects(temp_gl, "GearLever", godot_origin=gl_origin, weighted_normals=True))

    # 5. NEW MeshNode #54: ParkingBrakeLever (Commercial Pneumatic Air-Valve Lever on Right-Hand Console!)
    #    Local origin at pivot base (-0.365, 1.575, -5.168) proud of p#48 console wall (Z=-5.191), rest Basis.IDENTITY:
    #    Rotating +28 deg around local Vector3.RIGHT (+X) pulls handle cleanly rearward-and-down (+Z) toward driver!
    pb_origin = (-0.365, 1.575, -5.168)
    bm_pbl = bmesh.new()
    # Pivot trunnion drum inside slotted gate + polished chrome air-valve shaft angled up-and-outward (+Y, +Z) at 0 deg release
    bm_add_cyl_g(bm_pbl, (0.0, 0.0, 0.0), 0.012, 0.012, 0.026, axis_g="X", segs=14, mat_idx=1)
    bm_add_tube_g(bm_pbl, [(0.0, 0.0, 0.0), (0.0, 0.036, +0.024), (0.0, 0.068, +0.045)], [0.0075, 0.0075, 0.0085], segs=12, mat_idx=1)
    # Red commercial pneumatic spring-lock pull collar + ergonomic contoured T-grip valve knob proud in driver reach
    bm_add_cyl_g(bm_pbl, (0.0, 0.055, +0.036), 0.0135, 0.0120, 0.018, axis_g="Y", segs=16, mat_idx=2, vcol=(0.92, 0.16, 0.12, 1.0))
    bm_add_box_g(bm_pbl, (0.0, 0.076, +0.050), (0.048, 0.024, 0.030), mat_idx=0, bevel_w=0.007, bevel_segs=2)
    bm_add_cyl_g(bm_pbl, (0.0, 0.089, +0.050), 0.011, 0.009, 0.006, axis_g="Y", segs=14, mat_idx=1)
    box_project_uvs(bm_pbl, scale=4.0)
    objs.append(create_mesh_obj(
        "ParkingBrakeLever", bm_pbl,
        [mats["mat_trim_dark"], mats["mat_chrome_alloy"], mats["mat_emissive_parts"]],
        godot_origin=pb_origin, godot_rot_deg=(0.0, 0.0, 0.0), smooth=True, weighted_normals=True,
    ))

    # 6. Steering Column Stalks
    for sname, sx_off, side_dir in (("Stalk_Left", -0.065, -1.0), ("Stalk_Right", +0.065, +1.0)):
        bm_st = bmesh.new()
        bm_add_tube_g(bm_st, [(0.0, 0.0, 0.0), (side_dir * 0.07, 0.016, 0.006), (side_dir * 0.145, 0.034, 0.012)],
                      [0.009, 0.009, 0.012], segs=8, mat_idx=0)
        bm_add_tube_g(bm_st, [(side_dir * 0.145, 0.034, 0.012), (side_dir * 0.185, 0.042, 0.014)],
                      [0.013, 0.014], segs=10, mat_idx=0)
        bm_add_tube_g(bm_st, [(side_dir * 0.136, 0.032, 0.011), (side_dir * 0.148, 0.035, 0.012)],
                      0.0135, segs=10, mat_idx=1)
        objs.append(create_mesh_obj(sname, bm_st, [mats["mat_trim_dark"], mats["mat_chrome_alloy"]],
                                    godot_origin=(sw_origin.x + sx_off, sw_origin.y - 0.075, sw_origin.z - 0.085), smooth=True))

    # 7. Floor Coach Pedals
    bm_pg = bmesh.new()
    bm_add_box_g(bm_pg, (0.0, 0.09, 0.03), (0.068, 0.19, 0.016), mat_idx=0, bevel_w=0.004, bevel_segs=1)
    for ry in (0.04, 0.08, 0.12, 0.16):
        bm_add_box_g(bm_pg, (0.0, ry, 0.040), (0.056, 0.010, 0.006), mat_idx=1)
    objs.append(create_mesh_obj("Pedal_Gas", bm_pg, [mats["mat_trim_dark"], mats["mat_chrome_alloy"]],
                                godot_origin=(-0.56, 1.25, -5.30), godot_rot_deg=(-26.0, 0.0, 0.0), smooth=True))

    bm_pb = bmesh.new()
    bm_add_box_g(bm_pb, (0.0, 0.075, 0.025), (0.125, 0.115, 0.020), mat_idx=0, bevel_w=0.005, bevel_segs=1)
    for rx_r in (-0.036, 0.0, 0.036):
        bm_add_box_g(bm_pb, (rx_r, 0.075, 0.038), (0.016, 0.092, 0.006), mat_idx=1)
    objs.append(create_mesh_obj("Pedal_Brake", bm_pb, [mats["mat_trim_dark"], mats["mat_chrome_alloy"]],
                                godot_origin=(-0.74, 1.27, -5.26), godot_rot_deg=(-22.0, 0.0, 0.0), smooth=True))

    # 8. Eight Low-Profile Commercial DIN Rocker Switches (~8mm proud + individual dark recessed slot collars!)
    #    ALL 8/8 strictly inside 1280x720 [700..980] x [440..600] at FOV=62!
    p41_pts, p41_nrms = p41_surf

    def sample_p41_surface(x_target: float, y_target: float, z_floor: float = -5.40):
        m = (np.abs(p41_pts[:, 0] - x_target) < 0.060) & (np.abs(p41_pts[:, 1] - y_target) < 0.065) & (p41_nrms[:, 2] > 0.25)
        if not m.any():
            m = (np.abs(p41_pts[:, 0] - x_target) < 0.10) & (p41_nrms[:, 2] > 0.15)
        sub_p = p41_pts[m]
        sub_n = p41_nrms[m]
        d2 = (sub_p[:, 0] - x_target) ** 2 + (sub_p[:, 1] - y_target) ** 2
        k = np.argsort(d2)[:min(8, len(d2))]
        best_z = max(z_floor, float(np.quantile(sub_p[k, 2], 0.92)))
        n_avg = sub_n[k].mean(axis=0)
        n_len = float(np.linalg.norm(n_avg))
        n_avg = (n_avg / n_len) if n_len > 1e-4 else np.array([0.0, 0.70, 0.71])
        pitch_d = max(-48.0, min(-38.0, -math.degrees(math.asin(float(np.clip(n_avg[1], -0.88, 0.88))))))
        yaw_d = max(-10.0, min(8.0, math.degrees(math.atan2(float(n_avg[0]), max(0.25, float(n_avg[2]))))))
        pos_surf = (
            x_target + float(n_avg[0]) * 0.004,
            y_target + float(n_avg[1]) * 0.004,
            best_z   + float(n_avg[2]) * 0.004,
        )
        return pos_surf, (pitch_d, yaw_d, 0.0)

    buttons_spec = [
        ("Btn_Headlights",   -0.312, 1.812, -5.348, 0, 0),
        ("Btn_HighBeam",     -0.236, 1.812, -5.344, 1, 0),
        ("Btn_Hazard",       -0.160, 1.812, -5.342, 2, 0),
        ("Btn_Wiper",        -0.084, 1.812, -5.340, 3, 0),
        ("Btn_DoorFront",    -0.312, 1.748, -5.278, 0, 1),
        ("Btn_DoorMid",      -0.236, 1.748, -5.276, 1, 1),
        ("Btn_ParkingBrake", -0.160, 1.748, -5.274, 2, 1),
        ("Btn_Retarder",     -0.084, 1.748, -5.272, 3, 1),
    ]
    for bname, bx, by, z_fl, col_i, row_i in buttons_spec:
        pos, rot_deg = sample_p41_surface(bx, by, z_floor=z_fl)
        bm_b = bmesh.new()
        # Individual dark DIN slot collar flange flush on dash + slim ~8mm proud concave DIN rocker cap
        bm_add_box_g(bm_b, (0.0, 0.0, 0.000), (0.044, 0.044, 0.007), mat_idx=1, bevel_w=0.002, bevel_segs=1)
        hw, hh = 0.017, 0.018
        u0 = col_i * 0.25 + 0.010
        u1 = (col_i + 1) * 0.25 - 0.010
        v_top = (1.0 - row_i * 0.5) - 0.016
        v_bot = (0.5 - row_i * 0.5) + 0.016
        ys = [-hh, -hh * 0.35, hh * 0.35, hh]
        zs_f = [0.0078, 0.0062, 0.0066, 0.0086]  # ~8mm proud concave commercial DIN rocker profile!
        vs_u = [v_bot, v_bot + (v_top - v_bot) * 0.325, v_bot + (v_top - v_bot) * 0.675, v_top]
        fl_v, fr_v, bl_v, br_v = [], [], [], []
        for yv, zf in zip(ys, zs_f):
            fl_v.append(bm_b.verts.new(g2b(-hw, yv, zf)))
            fr_v.append(bm_b.verts.new(g2b( hw, yv, zf)))
            bl_v.append(bm_b.verts.new(g2b(-hw * 1.05, yv * 1.04, -0.004)))
            br_v.append(bm_b.verts.new(g2b( hw * 1.05, yv * 1.04, -0.004)))
        uv_b = bm_b.loops.layers.uv.verify()
        for k in range(3):
            f = bm_b.faces.new((fl_v[k], fr_v[k], fr_v[k + 1], fl_v[k + 1]))
            f.material_index = 0
            for lp, uv in zip(f.loops, ((u0, vs_u[k]), (u1, vs_u[k]), (u1, vs_u[k + 1]), (u0, vs_u[k + 1]))):
                lp[uv_b].uv = uv
        for q in [
            (bl_v[0], fl_v[0], fl_v[1], bl_v[1]), (bl_v[1], fl_v[1], fl_v[2], bl_v[2]), (bl_v[2], fl_v[2], fl_v[3], bl_v[3]),
            (fr_v[0], br_v[0], br_v[1], fr_v[1]), (fr_v[1], br_v[1], br_v[2], fr_v[2]), (fr_v[2], br_v[2], br_v[3], fr_v[3]),
            (fl_v[3], fr_v[3], br_v[3], bl_v[3]), (bl_v[0], br_v[0], fr_v[0], fl_v[0]), (br_v[0], bl_v[0], bl_v[3], br_v[3]),
        ]:
            f = bm_b.faces.new(q)
            f.material_index = 1
        objs.append(create_mesh_obj(bname, bm_b, [mats["mat_cockpit_switches"], mats["mat_trim_dark"]],
                                    godot_origin=pos, godot_rot_deg=rot_deg, smooth=True))
    return objs


def build_exterior_lights(tdata: bytes, mats: dict) -> list:
    """Multi-chamber Bi-LED dual projector cores + crisp LED DRL boomerang lightguides + rear ruby/amber/white LEDs."""
    objs = []
    p319 = norm_arr(decode_pmg_piece(tdata, 319, 0)[0])
    p246 = norm_arr(decode_pmg_piece(tdata, 246, 0)[0])
    z_head = float(np.quantile(p319[:, 2], 0.15))
    y_head = float(np.median(p319[:, 1]))
    z_tail = float(np.quantile(p246[:, 2], 0.85))

    for lname, sx in (("Light_Head_L", -1.0), ("Light_Head_R", +1.0)):
        bm = bmesh.new()
        col_w = (0.98, 0.99, 1.00, 1.0)
        # Dual Bi-LED projector cores nested inside Body_Chassis chrome/smoked projector cups
        bm_add_cyl_g(bm, (-sx * 0.08, -0.015, 0.003), 0.026, 0.028, 0.014, axis_g="Z", segs=16, mat_idx=0, vcol=col_w)
        bm_add_cyl_g(bm, ( sx * 0.07,  0.005, 0.029), 0.028, 0.030, 0.014, axis_g="Z", segs=16, mat_idx=0, vcol=col_w)
        # Crisp sculpted LED DRL boomerang lightguide sweeping under & up the outer headlamp wing!
        drl_pts = catmull_rom_pts([
            (-sx * 0.16, -0.048, -0.006),
            (-sx * 0.04, -0.056,  0.004),
            ( sx * 0.11, -0.036,  0.034),
            ( sx * 0.17,  0.068,  0.066),
        ], 4)
        bm_add_tube_g(bm, drl_pts, 0.0095, segs=8, mat_idx=0, vcol=col_w)
        objs.append(create_mesh_obj(lname, bm, [mats["mat_emissive_parts"]],
                                    godot_origin=(sx * 0.91, y_head, z_head + 0.015), smooth=True))

    light_specs = [
        ("Light_Turn_FL",   (-1.08, y_head + 0.06, z_head + 0.105), (0.070, 0.072, 0.028), (0.98, 0.44, 0.02, 1.0)),
        ("Light_Turn_FR",   ( 1.08, y_head + 0.06, z_head + 0.105), (0.070, 0.072, 0.028), (0.98, 0.44, 0.02, 1.0)),
        ("Light_Brake_L",   (-1.05, 1.24, z_tail + 0.010), (0.24, 0.14, 0.034), (0.86, 0.03, 0.03, 1.0)),
        ("Light_Brake_R",   ( 1.05, 1.24, z_tail + 0.010), (0.24, 0.14, 0.034), (0.86, 0.03, 0.03, 1.0)),
        ("Light_Turn_RL",   (-1.05, 1.08, z_tail + 0.010), (0.24, 0.10, 0.034), (0.98, 0.44, 0.02, 1.0)),
        ("Light_Turn_RR",   ( 1.05, 1.08, z_tail + 0.010), (0.24, 0.10, 0.034), (0.98, 0.44, 0.02, 1.0)),
        ("Light_Reverse_L", (-1.05, 0.94, z_tail + 0.010), (0.22, 0.08, 0.034), (0.94, 0.96, 1.00, 1.0)),
        ("Light_Reverse_R", ( 1.05, 0.94, z_tail + 0.010), (0.22, 0.08, 0.034), (0.94, 0.96, 1.00, 1.0)),
    ]
    for lname, pos, sz, col in light_specs:
        bm = bmesh.new()
        bm_add_box_g(bm, (0.0, 0.0, 0.0), sz, mat_idx=0, bevel_w=0.008, bevel_segs=1, vcol=col)
        objs.append(create_mesh_obj(lname, bm, [mats["mat_emissive_parts"]], godot_origin=pos, smooth=True))
    return objs


def build_modular_sockets() -> list:
    sockets_spec = [
        ("Socket_Grille",        ( 0.00, 0.78, -5.98)),
        ("Socket_SunVisor",      ( 0.00, 3.02, -5.58)),
        ("Socket_LedBoard",      ( 0.46, 1.54, -5.72)),
        ("Socket_PlateFront",    ( 0.00, 0.45, -6.025)),
        ("Socket_PlateRear",     ( 0.00, 1.06,  6.115)),
        ("Socket_Mirrors",       ( 0.00, 2.74, -5.58)),
        ("Socket_Wheels",        ( 0.00, 0.51,  0.00)),
        ("Socket_RoofAC",        ( 0.00, 3.42,  0.20)),
        ("Socket_CabinInterior", ( 0.00, 0.00,  0.00)),
        ("Anchor_CockpitEye",    (-0.68, 2.28, -4.24)),
    ]
    return [create_socket_empty(sname, pos) for sname, pos in sockets_spec]


# ---------------------------------------------------------------------------
# 7. CURVED LUXURY 20-VIP LIMOUSINE CABIN + SCULPTED HALF-BULKHEAD (mod_cabin_20vip.glb)
# ---------------------------------------------------------------------------
def build_and_export_cabin_20vip(idata: bytes) -> dict:
    """Build mod_cabin_20vip.glb (20,000 - 28,000 rendered tris, 5 instanced VIP_Bay_0..4 sharing 1 mesh, <= 6 mats):
      - Sculpted curved Warm Cream-Ivory ABS Composite pod shells accented with rounded 3D Honey-Walnut arched
        doorway moldings ('bo cong vom cua buong Limousine', smooth 4-corner beveled arches + Weighted Normals!)
      - Curved Honey-Walnut mattress coaming lip, satin-champagne curtain rail + tied-back pleated velvet curtains
        (>= +6.5 cm clear above quilted leather beds), satin-champagne ladders (>= +5.5 cm clear of lower beds),
        personal wall TVs, jet-vent pods & warm champagne-gold cove LEDs!
      - Sculpted Cockpit-to-Cabin Half-Bulkhead Partition ('vach ngan lung bo cong kem nga/go oc cho + nep crom')
        at Z = -3.73m on left X in [-1.13..-0.30] and right X in [+0.30..+1.13], leaving center aisle |X| < 0.30m open!
    """
    clear_scene_safely()

    def make_cabin_mat(name, base_color=(1.0, 1.0, 1.0, 1.0), metallic=0.0, roughness=0.55,
                       image_path=None, emission=None, emission_strength=0.0, double_sided=False):
        mat = bpy.data.materials.new(name=name)
        mat.use_nodes = True
        nt = mat.node_tree
        nt.nodes.clear()
        out = nt.nodes.new("ShaderNodeOutputMaterial")
        bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
        nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
        bsdf.inputs["Base Color"].default_value = base_color
        bsdf.inputs["Metallic"].default_value = metallic
        bsdf.inputs["Roughness"].default_value = roughness
        if image_path and os.path.isfile(image_path):
            tex = nt.nodes.new("ShaderNodeTexImage")
            tex.image = load_image_packed(image_path, "sRGB")
            nt.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
        if emission is not None and emission_strength > 0.0:
            bsdf.inputs["Emission Color"].default_value = emission
            bsdf.inputs["Emission Strength"].default_value = emission_strength
        mat.use_backface_culling = not double_sided
        return mat

    # Strictly 6 Luxury Materials (mat_vip_walnut holds dual-zone vip_pod_shell.jpg: top=Cream ABS, bottom=Honey Walnut!)
    m_walnut  = make_cabin_mat("mat_vip_walnut",  metallic=0.03, roughness=0.30, image_path=VIP_POD_SHELL_JPG, double_sided=True)
    m_leather = make_cabin_mat("mat_vip_leather", metallic=0.02, roughness=0.50, image_path=VIP_LEATHER_JPG, double_sided=False)
    m_carpet  = make_cabin_mat("mat_vip_carpet",  metallic=0.00, roughness=0.84, image_path=VIP_CARPET_JPG, double_sided=True)
    m_ceiling = make_cabin_mat("mat_vip_ceiling", metallic=0.02, roughness=0.60, image_path=VIP_CEILING_JPG, double_sided=True)
    m_chrome  = make_cabin_mat("mat_vip_chrome",  base_color=(0.78, 0.75, 0.69, 1.0), metallic=0.58, roughness=0.38)
    m_led     = make_cabin_mat("mat_vip_led_glow", base_color=(1.00, 0.90, 0.72, 1.0), metallic=0.04, roughness=0.18,
                               emission=(1.00, 0.78, 0.46, 1.0), emission_strength=2.3, double_sided=True)
    cab_mats = [m_walnut, m_leather, m_carpet, m_ceiling, m_chrome, m_led]

    BAY_Z0_RAW = -3.527
    BAY_PITCH = 1.660
    BAY_SCALE_Z = BAY_PITCH / 2.066

    def to_bay_local(pos_g: np.ndarray) -> np.ndarray:
        out = pos_g.copy()
        out[:, 0] = np.clip(out[:, 0], -1.145, 1.145)
        out[:, 1] = np.clip(out[:, 1], 1.24, 3.295)
        out[:, 2] = (out[:, 2] - BAY_Z0_RAW) * BAY_SCALE_Z
        return out

    # --- A. Build 1 Shared Prototype Mesh (`Proto_VIP_Bay_4Rooms`: Sculpted Curved Cream-ABS & Honey-Walnut Pods!) ---
    bay_temp = []
    bay_stats = {}

    bm_pods = bmesh.new()
    uv_pods = bm_pods.loops.layers.uv.verify()

    def set_faces_zone_uv(faces_list, is_cream: bool, scale: float = 0.9):
        """Map faces cleanly into Cream-Ivory ABS zone (v in [0.55..0.95]) or Honey-Walnut zone (v in [0.05..0.45])."""
        v_lo, v_span = (0.55, 0.40) if is_cream else (0.05, 0.40)
        for f in faces_list:
            if not f.is_valid:
                continue
            for lp in f.loops:
                gp = b2g(lp.vert.co)
                u_v = (gp.z * scale + gp.x * 0.5) % 1.0
                v_v = v_lo + ((gp.y * scale) % 1.0) * v_span
                lp[uv_pods].uv = (u_v, v_v)

    def add_curved_limousine_portal(side_sgn: float, y_lo: float, y_hi: float):
        """Sculpt a continuous curved Cream-Ivory ABS pod corridor facade (Z=[-0.825..+0.825]) with a smooth
        4-corner rounded Limousine doorway arch (Z_open=[-0.45..+0.35], Y_open=[y_lo+0.095..y_hi-0.095], R=0.135m)
        and a 3D rounded Honey-Walnut arch molding + curved mattress coaming lip!
        """
        z_o0, z_o1 = -0.825, +0.825
        y_o0, y_o1 = y_lo, y_hi
        z_i0, z_i1 = -0.450, +0.350
        y_i0, y_i1 = y_lo + 0.098, y_hi - 0.096
        rc = 0.130
        n_arc = 3  # 4 corners x 3 segs = 12 smooth curved arch segments per portal!

        inner_yz = []
        corners = [
            (z_i1 - rc, y_i1 - rc, 0.0,           math.pi * 0.5),   # top-rear (+Z, +Y)
            (z_i0 + rc, y_i1 - rc, math.pi * 0.5, math.pi),         # top-front (-Z, +Y)
            (z_i0 + rc, y_i0 + rc, math.pi,       math.pi * 1.5),   # bot-front (-Z, -Y)
            (z_i1 - rc, y_i0 + rc, math.pi * 1.5, math.pi * 2.0),   # bot-rear (+Z, -Y)
        ]
        for cz_c, cy_c, a0, a1 in corners:
            for k in range(n_arc + 1):
                a = a0 + (a1 - a0) * (k / float(n_arc))
                pt_c = (cz_c + math.cos(a) * rc, cy_c + math.sin(a) * rc)
                if not inner_yz or math.hypot(pt_c[0] - inner_yz[-1][0], pt_c[1] - inner_yz[-1][1]) > 1e-4:
                    inner_yz.append(pt_c)

        # Project ray from doorway center (-0.05, 0.5*(y_i0+y_i1)) out to outer pod rectangle [z_o0..z_o1] x [y_o0..y_o1]
        zc_m, yc_m = 0.5 * (z_i0 + z_i1), 0.5 * (y_i0 + y_i1)
        hz_o, hy_o = 0.5 * (z_o1 - z_o0), 0.5 * (y_o1 - y_o0)
        zc_o, yc_o = 0.5 * (z_o0 + z_o1), 0.5 * (y_o0 + y_o1)
        outer_yz = []
        for zi, yi in inner_yz:
            dz, dy = zi - zc_o, yi - yc_o
            tz = (hz_o / abs(dz)) if abs(dz) > 1e-5 else 1e9
            ty = (hy_o / abs(dy)) if abs(dy) > 1e-5 else 1e9
            t = min(tz, ty)
            outer_yz.append((zc_o + dz * t, yc_o + dy * t))

        # Gently crown the corridor wall outward by +10mm around mid-height for true automotive molded ABS curvature!
        def x_crown(y_val: float, base_x: float) -> float:
            yn = (y_val - y_o0) / max(1e-4, y_o1 - y_o0)
            return side_sgn * (base_x + 0.010 * math.sin(yn * math.pi))

        n_p = len(inner_yz)
        v_out_cor, v_in_cor, v_in_pod, v_out_pod = [], [], [], []
        v_mld_a, v_mld_b, v_mld_c = [], [], []
        for (zi, yi), (zo, yo) in zip(inner_yz, outer_yz):
            # Pull inner arch lip slightly inward toward corridor (+4mm) with smooth beveled depth
            dz_n = zi - zc_m
            dy_n = yi - yc_m
            dl = max(1e-4, math.hypot(dz_n, dy_n))
            uz, uy = dz_n / dl, dy_n / dl
            v_out_cor.append(bm_pods.verts.new(g2b(x_crown(yo, 0.288), yo, zo)))
            v_in_cor.append(bm_pods.verts.new(g2b(x_crown(yi, 0.290), yi + uy * 0.014, zi + uz * 0.014)))
            v_in_pod.append(bm_pods.verts.new(g2b(x_crown(yi, 0.320), yi + uy * 0.014, zi + uz * 0.014)))
            v_out_pod.append(bm_pods.verts.new(g2b(x_crown(yo, 0.320), yo, zo)))
            # Rounded 3D Honey-Walnut doorway arch molding ring hugging the portal opening!
            v_mld_a.append(bm_pods.verts.new(g2b(x_crown(yi, 0.282), yi + uy * 0.018, zi + uz * 0.018)))
            v_mld_b.append(bm_pods.verts.new(g2b(x_crown(yi, 0.284), yi, zi)))
            v_mld_c.append(bm_pods.verts.new(g2b(x_crown(yi, 0.324), yi, zi)))

        cream_fs, walnut_fs = [], []
        for i in range(n_p):
            inext = (i + 1) % n_p
            for q, bucket in (
                ((v_out_cor[i], v_out_cor[inext], v_in_cor[inext], v_in_cor[i]), cream_fs),
                ((v_out_pod[i], v_in_pod[i], v_in_pod[inext], v_out_pod[inext]), cream_fs),
                ((v_in_cor[i], v_mld_a[i], v_mld_a[inext], v_in_cor[inext]), walnut_fs),
                ((v_mld_a[i], v_mld_b[i], v_mld_b[inext], v_mld_a[inext]), walnut_fs),
                ((v_mld_b[i], v_mld_c[i], v_mld_c[inext], v_mld_b[inext]), walnut_fs),
                ((v_mld_c[i], v_in_pod[i], v_in_pod[inext], v_mld_c[inext]), walnut_fs),
            ):
                if side_sgn < 0:
                    q = (q[0], q[3], q[2], q[1])
                try:
                    f = bm_pods.faces.new(q)
                    f.material_index = 0
                    bucket.append(f)
                except ValueError:
                    pass

        # Curved Honey-Walnut lower mattress coaming sill lip along bottom of doorway arch
        coam_fs = bm_add_box_g(bm_pods, (side_sgn * 0.304, y_i0 - 0.012, -0.050), (0.044, 0.028, 0.72),
                               mat_idx=0, bevel_w=0.006, bevel_segs=1)
        walnut_fs.extend(coam_fs)
        set_faces_zone_uv(cream_fs, is_cream=True, scale=0.85)
        set_faces_zone_uv(walnut_fs, is_cream=False, scale=1.10)

    for side_sgn in (-1.0, +1.0):
        # Full-height transverse privacy bulkheads separating bays (Warm Cream-Ivory ABS + Walnut trim cap)
        for z_wall in (-0.814, +0.814):
            w_fs = bm_add_box_g(bm_pods, (side_sgn * 0.718, 2.275, z_wall), (0.845, 1.98, 0.032),
                                mat_idx=0)
            set_faces_zone_uv(w_fs, is_cream=True, scale=0.8)
        # Upper-bunk structural divider deck (Cream-Ivory ABS ceiling/floor + rounded Honey-Walnut corridor bullnose!)
        d_fs = bm_add_box_g(bm_pods, (side_sgn * 0.728, 2.265, 0.0), (0.825, 0.054, 1.630),
                            mat_idx=0)
        set_faces_zone_uv(d_fs, is_cream=True, scale=0.8)
        bn_fs = bm_add_box_g(bm_pods, (side_sgn * 0.296, 2.265, 0.0), (0.038, 0.058, 1.640),
                             mat_idx=0, bevel_w=0.010, bevel_segs=1)
        set_faces_zone_uv(bn_fs, is_cream=False, scale=1.0)
        # Upper ceiling fascia molding
        uf_fs = bm_add_box_g(bm_pods, (side_sgn * 0.715, 3.245, 0.0), (0.845, 0.050, 1.635),
                             mat_idx=0, bevel_w=0.008, bevel_segs=1)
        set_faces_zone_uv(uf_fs, is_cream=False, scale=1.0)

        for y_lo, y_hi in ((1.28, 2.24), (2.29, 3.22)):
            add_curved_limousine_portal(side_sgn, y_lo, y_hi)
            # Window-side lower Honey-Walnut wainscot sill (leaves panoramic side glass 100% open & inset >= 10cm clear of bed!)
            ws_fs = bm_add_box_g(bm_pods, (side_sgn * 1.116, y_lo + 0.115, 0.0), (0.040, 0.225, 1.600),
                                 mat_idx=0, bevel_w=0.006, bevel_segs=1)
            set_faces_zone_uv(ws_fs, is_cream=False, scale=1.0)

    o_pods = create_mesh_obj("_tmp_bay_pods", bm_pods, [m_walnut], smooth=True, recalc_normals=True, weighted_normals=True)
    o_pods.data.calc_loop_triangles()
    bay_stats["curved_pods_4"] = len(o_pods.data.loop_triangles)
    bay_temp.append(o_pods)

    # 2) 4 Real Sculpted Curved Diamond-Quilted Sleeper Beds & Pillows (p#77, 80, 86, 90 -> mat_vip_leather)
    bm_beds = bmesh.new()
    for pid, is_right, y_bot_tgt, y_top_tgt in (
        (77, False, 1.305, 1.590),
        (80, False, 2.305, 2.590),
        (86, True,  1.305, 1.590),
        (90, True,  2.305, 2.590),
    ):
        pp, nn, uu, tt = decode_pmg_piece(idata, pid, uv_channel=0)
        pg = to_bay_local(norm_arr(pp, offset_raw=LOC_INTERIOR))
        x_lo_r, x_hi_r = float(pg[:, 0].min()), float(pg[:, 0].max())
        y_lo_r, y_hi_r = float(pg[:, 1].min()), float(pg[:, 1].max())
        z_lo_r, z_hi_r = float(pg[:, 2].min()), float(pg[:, 2].max())
        if is_right:
            pg[:, 0] = 0.344 + (pg[:, 0] - x_lo_r) / max(1e-4, x_hi_r - x_lo_r) * (1.032 - 0.344)
        else:
            pg[:, 0] = -1.032 + (pg[:, 0] - x_lo_r) / max(1e-4, x_hi_r - x_lo_r) * (-0.344 - (-1.032))
        pg[:, 1] = y_bot_tgt + (pg[:, 1] - y_lo_r) / max(1e-4, y_hi_r - y_lo_r) * (y_top_tgt - y_bot_tgt)
        pg[:, 2] = -0.750 + (pg[:, 2] - z_lo_r) / max(1e-4, z_hi_r - z_lo_r) * (0.750 - (-0.750))
        add_pmg_piece_to_bmesh(bm_beds, pg, uu, tt, mat_idx=0, flip_winding=True, use_pmg_uv=False, nrm_g=nn)
    box_project_uvs(bm_beds, scale=1.55)
    o_beds = create_mesh_obj("_tmp_bay_beds", bm_beds, [m_leather], smooth=True, recalc_normals=False)
    bay_stats["beds_4"] = decimate_object_preserving_uv(o_beds, ratio=0.023, delimit_uv=False, weld_dist=0.0035, weighted_normals=True)
    bay_temp.append(o_beds)

    # 3) Satin-Champagne Upper-Bunk Step Ladders (>= +6.0 cm clear of lower beds!) + Aluminum Curtain Rails!
    bm_lad = bmesh.new()
    for pid, side_sgn in ((95, -1.0), (24, +1.0)):
        pp, nn, uu, tt = decode_pmg_piece(idata, pid, uv_channel=0)
        pg = to_bay_local(norm_arr(pp, offset_raw=LOC_INTERIOR))
        x_lo_r, x_hi_r = float(pg[:, 0].min()), float(pg[:, 0].max())
        z_lo_r, z_hi_r = float(pg[:, 2].min()), float(pg[:, 2].max())
        if side_sgn > 0:
            pg[:, 0] = 0.246 + (pg[:, 0] - x_lo_r) / max(1e-4, x_hi_r - x_lo_r) * (0.280 - 0.246)
        else:
            pg[:, 0] = -0.280 + (pg[:, 0] - x_lo_r) / max(1e-4, x_hi_r - x_lo_r) * (-0.246 - (-0.280))
        pg[:, 2] = -0.735 + (pg[:, 2] - z_lo_r) / max(1e-4, z_hi_r - z_lo_r) * (-0.545 - (-0.735))
        add_pmg_piece_to_bmesh(bm_lad, pg, uu, tt, mat_idx=0, flip_winding=True, use_pmg_uv=False, nrm_g=nn)
    o_lad = create_mesh_obj("_tmp_bay_ladders", bm_lad, [m_chrome], smooth=True, recalc_normals=False)
    bay_stats["ladders_2"] = decimate_object_preserving_uv(o_lad, ratio=0.12, delimit_uv=False, weld_dist=0.002)
    bay_temp.append(o_lad)

    # 4) Aluminum Curtain Track Rails + Overhead Pod AC Jet-Vent / Reading-Lamp Consoles
    bm_ac = bmesh.new()
    for side_sgn in (-1.0, +1.0):
        # Aluminum curtain track rails tucked neatly inside upper arch header (|X|=0.330, strictly clear of lower bed!)
        for y_rail in (2.155, 3.135):
            bm_add_box_g(bm_ac, (side_sgn * 0.332, y_rail, -0.050), (0.014, 0.014, 0.78), mat_idx=0)
        # Tied-back satin-champagne curtain holdback clips at waist height (Y=1.88 / 2.88, |X|=0.334)
        for y_tie in (1.88, 2.88):
            bm_add_box_g(bm_ac, (side_sgn * 0.330, y_tie, 0.285), (0.024, 0.014, 0.135), mat_idx=0)
        for y_ac, x_mag in ((2.22, 1.03), (3.20, 0.96)):
            ax = side_sgn * x_mag
            bm_add_box_g(bm_ac, (ax, y_ac, 0.0), (0.095, 0.036, 1.44), mat_idx=0, bevel_w=0.006, bevel_segs=1)
            for vz in (-0.36, +0.36):
                bm_add_cyl_g(bm_ac, (ax - side_sgn * 0.012, y_ac - 0.018, vz), 0.022, 0.018, 0.014, axis_g="Y", segs=10, mat_idx=0)
    box_project_uvs(bm_ac, scale=2.0)
    o_ac = create_mesh_obj("_tmp_bay_ac", bm_ac, [m_chrome], smooth=True, recalc_normals=True)
    o_ac.data.calc_loop_triangles()
    bay_stats["ac_rails_4"] = len(o_ac.data.loop_triangles)
    bay_temp.append(o_ac)

    # 5) Warm Champagne-Gold Pod Cove & Reading LEDs
    bm_pled = bmesh.new()
    for side_sgn in (-1.0, +1.0):
        for y_led in (2.228, 3.208):
            bm_add_box_g(bm_pled, (side_sgn * 0.312, y_led, -0.050), (0.014, 0.012, 0.760), mat_idx=0)
            bm_add_box_g(bm_pled, (side_sgn * 0.680, y_led,  0.000), (0.440, 0.010, 0.032), mat_idx=0)
    box_project_uvs(bm_pled, scale=2.0)
    o_pled = create_mesh_obj("_tmp_bay_leds", bm_pled, [m_led], smooth=False, recalc_normals=True)
    o_pled.data.calc_loop_triangles()
    bay_stats["leds_4"] = len(o_pled.data.loop_triangles)
    bay_temp.append(o_pled)

    # 6) Tied-Back 6-Wave Pleated Velvet Doorway Curtains (bottom hem Y=1.66/2.66 -> +7.0 cm air gap above mattresses!)
    bm_curt = bmesh.new()
    uv_curt = bm_curt.loops.layers.uv.verify()
    for side_sgn in (-1.0, +1.0):
        for y_bot, y_top in ((1.660, 2.150), (2.660, 3.130)):
            n_w, n_h = 10, 4
            grid = []
            for hi in range(n_h + 1):
                ty = hi / float(n_h)
                yv = y_bot + (y_top - y_bot) * ty
                gather = 0.74 + 0.26 * abs(2.0 * ty - 0.85)
                z_start = 0.345 - 0.175 * gather
                z_end = 0.345
                row_v = []
                for wi in range(n_w + 1):
                    tz = wi / float(n_w)
                    zv = z_start + (z_end - z_start) * tz
                    pleat = math.sin(tz * 6.0 * math.pi) * 0.013 * gather
                    xv = side_sgn * (0.330 + pleat)
                    row_v.append(bm_curt.verts.new(g2b(xv, yv, zv)))
                grid.append(row_v)
            for hi in range(n_h):
                v0 = 0.04 + (hi / float(n_h)) * 0.42
                v1 = 0.04 + ((hi + 1) / float(n_h)) * 0.42
                for wi in range(n_w):
                    u0, u1 = wi / float(n_w), (wi + 1) / float(n_w)
                    f = bm_curt.faces.new((grid[hi][wi], grid[hi][wi + 1], grid[hi + 1][wi + 1], grid[hi + 1][wi]))
                    f.material_index = 0
                    for lp, uvp in zip(f.loops, ((u0, v0), (u1, v0), (u1, v1), (u0, v1))):
                        lp[uv_curt].uv = uvp
    o_curt = create_mesh_obj("_tmp_bay_curtains", bm_curt, [m_carpet], smooth=True, recalc_normals=True)
    o_curt.data.calc_loop_triangles()
    bay_stats["curtains_4"] = len(o_curt.data.loop_triangles)
    bay_temp.append(o_curt)

    # 7) 4 Personal Wall-Mounted Flat-Screen Entertainment TVs
    bm_tv = bmesh.new()
    for side_sgn in (-1.0, +1.0):
        for y_tv in (1.76, 2.76):
            tx, tz = side_sgn * 0.68, -0.785
            bm_add_box_g(bm_tv, (tx, y_tv, tz), (0.34, 0.21, 0.018), mat_idx=0, bevel_w=0.004, bevel_segs=1)
            f_scr = bm_add_quad_g(
                bm_tv,
                [(tx - 0.155, y_tv - 0.090, tz + 0.011), (tx + 0.155, y_tv - 0.090, tz + 0.011),
                 (tx + 0.155, y_tv + 0.090, tz + 0.011), (tx - 0.155, y_tv + 0.090, tz + 0.011)],
                mat_idx=1,
                uvs=[(0.81, 0.88), (0.85, 0.88), (0.85, 0.90), (0.81, 0.90)],
            )
            bm_tv.normal_update()
            if b2g(f_scr.normal).z < 0.0:
                f_scr.normal_flip()
    box_project_uvs(bm_tv, scale=2.0, skip_mat_indices={1})
    o_tv = create_mesh_obj("_tmp_bay_tvs", bm_tv, [m_chrome, m_ceiling], smooth=True, recalc_normals=False)
    o_tv.data.calc_loop_triangles()
    bay_stats["tvs_4"] = len(o_tv.data.loop_triangles)
    bay_temp.append(o_tv)

    # Parent 5 instanced VIP_Bay_0..4 nodes sharing 1 mesh (Proto_VIP_Bay_4Rooms) under Cabin_20VIP_Root!
    cabin_root = create_socket_empty("Cabin_20VIP_Root", (0.0, 0.0, 0.0))
    bay0_obj = join_temp_objects(bay_temp, "VIP_Bay_0", godot_origin=(0.0, 0.0, -2.89))
    bay0_obj.parent = cabin_root
    proto_mesh = bay0_obj.data
    proto_mesh.name = "Proto_VIP_Bay_4Rooms"
    proto_mesh.validate(clean_customdata=False)
    proto_mesh.calc_loop_triangles()
    bay_tris = len(proto_mesh.loop_triangles)

    bay_objs = [bay0_obj]
    for bi in range(1, 5):
        z_ctr = -2.89 + bi * BAY_PITCH
        b_inst = bpy.data.objects.new(f"VIP_Bay_{bi}", proto_mesh)
        bpy.context.collection.objects.link(b_inst)
        b_inst.parent = cabin_root
        b_inst.location = g2b(0.0, 0.0, z_ctr)
        bay_objs.append(b_inst)

    # --- B. Cabin_Shell_Ceiling_Floor_WC: Ceiling + Floor + Rear WC + SCULPTED COCKPIT-TO-CABIN HALF-BULKHEAD! ---
    shell_temp = []

    bm_ceil = bmesh.new()
    p59, n59, u59, t59 = decode_pmg_piece(idata, 59, uv_channel=0)
    p59_g = norm_arr(p59, offset_raw=LOC_INTERIOR)
    p59_g[:, 0] *= 0.98
    p59_g[:, 1] = 3.06 + (p59_g[:, 1] - 3.06) * 0.78
    p59_clamped = p59_g.copy()
    p59_clamped[:, 2] = np.clip(p59_clamped[:, 2], -3.74, 5.65)
    add_pmg_piece_to_bmesh(
        bm_ceil, p59_clamped, u59, t59, mat_idx=0, flip_winding=True, use_pmg_uv=True, nrm_g=n59,
        keep_tri_fn=lambda c, a, b, d: (max(a[2], b[2], d[2]) > -3.70 and min(a[2], b[2], d[2]) < 5.64),
    )
    o_ceil = create_mesh_obj("_tmp_cab_ceil", bm_ceil, [m_ceiling], smooth=True, recalc_normals=False)
    ceil_tris = decimate_object_preserving_uv(o_ceil, ratio=0.28, delimit_uv=True, weld_dist=0.002, weighted_normals=True)
    shell_temp.append(o_ceil)

    bm_sh = bmesh.new()
    S_WAL, S_CAR, S_CEIL, S_CHR, S_LED = 0, 1, 2, 3, 4
    sh_mats = [m_walnut, m_carpet, m_ceiling, m_chrome, m_led]
    uv_sh = bm_sh.loops.layers.uv.verify()

    # Sealed ceiling top headliner cap
    cap_fs = bm_add_box_g(bm_sh, (0.0, 3.320, 0.94), (2.22, 0.022, 9.32), mat_idx=S_CEIL)
    for f in cap_fs:
        for lp in f.loops:
            lp[uv_sh].uv = (0.18, 0.50)

    # Woven corridor carpet floor
    fl_fs = bm_add_box_g(bm_sh, (0.0, 1.245, 0.95), (2.26, 0.055, 9.34), mat_idx=S_CAR)
    for f in fl_fs:
        for lp in f.loops:
            gp = b2g(lp.vert.co)
            lp[uv_sh].uv = (gp.z * 0.85, 0.54 + max(0.0, min(1.0, (gp.x + 1.15) / 2.30)) * 0.42)

    # Warm champagne-gold aisle runner & ceiling cove LEDs
    for sx in (-1.0, 1.0):
        bm_add_box_g(bm_sh, (sx * 0.228, 1.276, 0.43), (0.014, 0.008, 8.26), mat_idx=S_LED)
        bm_add_box_g(bm_sh, (sx * 0.305, 3.242, 0.43), (0.018, 0.012, 8.26), mat_idx=S_LED)
        bm_add_box_g(bm_sh, (sx * 0.244, 1.275, 0.43), (0.012, 0.006, 8.26), mat_idx=S_CHR)
    bm_add_box_g(bm_sh, (0.0, 3.258, 0.43), (0.048, 0.010, 8.20), mat_idx=S_LED)

    # SCULPTED COCKPIT-TO-CABIN HALF-BULKHEAD PARTITION at Z = -3.73m!
    # Left X in [-1.13..-0.30] & Right X in [+0.30..+1.13], leaving center aisle |X| < 0.30m 100% open!
    z_bh = -3.730
    for sx in (-1.0, 1.0):
        # Smooth S-curved half-bulkhead profile rising from |X|=0.305 (Y_top=2.04m) out to |X|=1.125 (Y_top=2.34m)
        n_bh = 10
        xs_bh = [sx * (0.305 + (1.125 - 0.305) * (k / float(n_bh))) for k in range(n_bh + 1)]

        def bh_top_y(x_abs: float) -> float:
            t = max(0.0, min(1.0, (x_abs - 0.305) / (1.125 - 0.305)))
            return 2.04 + 0.30 * (t * t * (3.0 - 2.0 * t))

        # Lower Honey-Walnut wainscot panel (Y=1.27..1.66) + Upper Warm Cream-Ivory ABS sculpted panel (Y=1.66..bh_top_y)
        low_rings, up_rings, cap_pts = [], [], []
        for xv in xs_bh:
            yt = bh_top_y(abs(xv))
            zb_bow = z_bh - 0.016 * math.sin(((abs(xv) - 0.305) / 0.82) * math.pi)  # gentle forward sculptural bow!
            low_rings.append([
                (xv, 1.27, zb_bow - 0.022), (xv, 1.66, zb_bow - 0.022),
                (xv, 1.66, zb_bow + 0.022), (xv, 1.27, zb_bow + 0.022),
            ])
            up_rings.append([
                (xv, 1.66, zb_bow - 0.020), (xv, yt,   zb_bow - 0.016),
                (xv, yt,   zb_bow + 0.016), (xv, 1.66, zb_bow + 0.020),
            ])
            cap_pts.append((xv, yt + 0.012, zb_bow - 0.002))

        low_fs = bm_loft_g(bm_sh, lambda pts: pts, low_rings, mat_idx=S_WAL, closed=True, flip=(sx < 0))
        up_fs = bm_loft_g(bm_sh, lambda pts: pts, up_rings, mat_idx=S_WAL, closed=True, flip=(sx < 0))
        for f in low_fs:
            for lp in f.loops:
                gp = b2g(lp.vert.co)
                lp[uv_sh].uv = ((gp.x * 1.1) % 1.0, 0.06 + ((gp.y * 1.1) % 1.0) * 0.38)  # Honey-Walnut zone
        for f in up_fs:
            for lp in f.loops:
                gp = b2g(lp.vert.co)
                lp[uv_sh].uv = ((gp.x * 1.1) % 1.0, 0.56 + ((gp.y * 1.1) % 1.0) * 0.38)  # Cream-Ivory ABS zone

        # Rounded Honey-Walnut top handrail molding + gleaming Chrome grab rail & aisle stanchion post (|X|=0.304 >= 0.30!)
        wal_cap_fs = bm_add_tube_g(bm_sh, cap_pts, 0.024, segs=10, mat_idx=S_WAL)
        for f in wal_cap_fs:
            for lp in f.loops:
                lp[uv_sh].uv = (0.25, 0.22)
        chr_rail_pts = [(p[0], p[1] + 0.036, p[2] - 0.004) for p in cap_pts]
        bm_add_tube_g(bm_sh, chr_rail_pts, 0.013, segs=10, mat_idx=S_CHR)
        # Chrome waist molding strip at Y=1.66 + vertical aisle corner trim post + warm indirect LED accent!
        waist_pts = [(xv, 1.66, z_bh - 0.016 * math.sin(((abs(xv) - 0.305) / 0.82) * math.pi) - 0.023) for xv in xs_bh]
        bm_add_tube_g(bm_sh, waist_pts, 0.008, segs=8, mat_idx=S_CHR)
        bm_add_cyl_g(bm_sh, (sx * 0.312, 2.20, z_bh), 0.016, 0.016, 1.86, axis_g="Y", segs=12, mat_idx=S_CHR)
        led_pts = [(p[0], p[1] - 0.022, p[2] - 0.020) for p in cap_pts]
        bm_add_tube_g(bm_sh, led_pts, 0.006, segs=6, mat_idx=S_LED)

    # Rear WC Room & Luxury 'WC / NO SMOKING' Door closing rear corridor (Z=+4.60..+5.62)
    wal_fs = []
    for sx in (-1.0, 1.0):
        wal_fs += bm_add_box_g(bm_sh, (sx * 1.135, 1.44, 0.44), (0.024, 0.36, 8.32), mat_idx=S_WAL)
        wal_fs += bm_add_box_g(bm_sh, (sx * 0.71, 2.26, 4.63), (0.84, 1.98, 0.045), mat_idx=S_WAL)
        wal_fs += bm_add_box_g(bm_sh, (sx * 1.11, 2.26, 5.12), (0.045, 1.98, 1.00), mat_idx=S_WAL)
    wal_fs += bm_add_box_g(bm_sh, (0.0, 2.26, 5.60), (2.24, 1.98, 0.05), mat_idx=S_WAL)
    wal_fs += bm_add_box_g(bm_sh, (0.0, 3.14, 4.63), (0.62, 0.24, 0.045), mat_idx=S_WAL)
    for f in wal_fs:
        for lp in f.loops:
            gp = b2g(lp.vert.co)
            lp[uv_sh].uv = ((gp.x * 0.8 + gp.z * 0.5) % 1.0, 0.05 + ((gp.y * 0.8) % 1.0) * 0.40)

    bm_add_box_g(bm_sh, (-0.30, 2.15, 4.61), (0.028, 1.76, 0.055), mat_idx=S_CHR)
    bm_add_box_g(bm_sh, ( 0.30, 2.15, 4.61), (0.028, 1.76, 0.055), mat_idx=S_CHR)
    bm_add_box_g(bm_sh, ( 0.00, 3.02, 4.61), (0.628, 0.030, 0.055), mat_idx=S_CHR)
    bm_add_box_g(bm_sh, ( 0.00, 3.06, 4.60), (0.52,  0.016, 0.012), mat_idx=S_LED)

    f_wc = bm_add_quad_g(
        bm_sh,
        [(0.285, 1.28, 4.605), (-0.285, 1.28, 4.605), (-0.285, 3.005, 4.605), (0.285, 3.005, 4.605)],
        mat_idx=S_CEIL,
        uvs=[(0.753, 0.476), (0.997, 0.476), (0.997, 0.997), (0.753, 0.997)],
    )
    bm_sh.normal_update()
    if b2g(f_wc.normal).z > 0.0:
        f_wc.normal_flip()

    o_sh = create_mesh_obj("_tmp_cab_shell_extra", bm_sh, sh_mats, smooth=True, recalc_normals=False, weighted_normals=True)
    o_sh.data.calc_loop_triangles()
    shell_extra_tris = len(o_sh.data.loop_triangles)
    shell_temp.append(o_sh)

    shell_obj = join_temp_objects(shell_temp, "Cabin_Shell_Ceiling_Floor_WC", godot_origin=(0.0, 0.0, 0.0))
    shell_obj.parent = cabin_root
    shell_obj.data.validate(clean_customdata=False)
    shell_obj.data.calc_loop_triangles()
    shell_tris = len(shell_obj.data.loop_triangles)

    os.makedirs(MOD_DIR, exist_ok=True)
    bpy.ops.object.select_all(action="DESELECT")
    for o in [cabin_root] + bay_objs + [shell_obj]:
        o.select_set(True)
    bpy.ops.export_scene.gltf(
        filepath=OUT_CABIN_GLB,
        export_format="GLB",
        use_selection=True,
        export_yup=True,
        export_apply=False,
        export_texcoords=True,
        export_normals=True,
        export_attributes=True,
        export_materials="EXPORT",
        export_image_format="AUTO",
        export_lights=False,
        export_cameras=False,
    )
    kb = os.path.getsize(OUT_CABIN_GLB) / 1024.0
    unique_tris = bay_tris + shell_tris
    rendered_tris = bay_tris * 5 + shell_tris
    print(f"[CABIN 20-VIP v0.1.8] Exported {OUT_CABIN_GLB}")
    print(f"[CABIN 20-VIP v0.1.8] BayProto={bay_tris} x 5 + Shell={shell_tris} (ceil={ceil_tris}, extra/bh={shell_extra_tris}) -> Rendered={rendered_tris} (Unique={unique_tris}) | Mats={len(cab_mats)} | {kb:.1f} KB")
    print(f"[CABIN 20-VIP v0.1.8] Bay Breakdown: {bay_stats}")
    return {"tris": rendered_tris, "unique_tris": unique_tris, "mats": len(cab_mats), "kb": kb}


# ---------------------------------------------------------------------------
# 8. 8 EXTERIOR MODULAR GLBs (Contoured Front Modules + Baked-AO Alcoa & Standard Rims!)
# ---------------------------------------------------------------------------
def build_and_export_exterior_modules() -> dict:
    os.makedirs(MOD_DIR, exist_ok=True)
    mod_metrics = {}

    def make_mod_mat(name, base_color=(0.5, 0.5, 0.5, 1.0), metallic=0.0, roughness=0.5,
                     emission=None, emission_strength=0.0, image_path=None, double_sided=False):
        mat = bpy.data.materials.new(name=name)
        mat.use_nodes = True
        nt = mat.node_tree
        nt.nodes.clear()
        out = nt.nodes.new("ShaderNodeOutputMaterial")
        bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
        nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
        bsdf.inputs["Base Color"].default_value = base_color
        bsdf.inputs["Metallic"].default_value = metallic
        bsdf.inputs["Roughness"].default_value = roughness
        if image_path and os.path.isfile(image_path):
            tex = nt.nodes.new("ShaderNodeTexImage")
            tex.image = load_image_packed(image_path)
            nt.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
            if emission_strength > 0.0:
                nt.links.new(tex.outputs["Color"], bsdf.inputs["Emission Color"])
                bsdf.inputs["Emission Strength"].default_value = emission_strength
        elif emission is not None and emission_strength > 0.0:
            bsdf.inputs["Emission Color"].default_value = emission
            bsdf.inputs["Emission Strength"].default_value = emission_strength
        mat.use_backface_culling = not double_sided
        return mat

    def bm_add_curved_bar_mod(bm, x_samples, y_ctr, thickness_y, z_front_fn, z_back_fn, mat_idx=0):
        rings = []
        hy = thickness_y * 0.5
        for x in x_samples:
            zf, zb = z_front_fn(x), z_back_fn(x)
            zm = zf + (zb - zf) * 0.28
            pts = [
                (x, y_ctr - hy,        zb),
                (x, y_ctr - hy * 0.88, zm),
                (x, y_ctr - hy * 0.36, zf),
                (x, y_ctr + hy * 0.36, zf),
                (x, y_ctr + hy * 0.88, zm),
                (x, y_ctr + hy,        zb),
            ]
            rings.append([bm.verts.new(g2b(*p)) for p in pts])
        for i in range(len(rings) - 1):
            r0, r1 = rings[i], rings[i + 1]
            for j in range(6):
                f = bm.faces.new((r0[j], r0[(j + 1) % 6], r1[(j + 1) % 6], r1[j]))
                f.material_index = mat_idx
        for er, rev in ((rings[0], True), (rings[-1], False)):
            f = bm.faces.new(list(reversed(er)) if rev else er)
            f.material_index = mat_idx

    def bm_revolve_rim_x(bm, profile_xr: list, segs: int = 32, mat_idx: int = 0):
        rings = []
        for s in range(segs):
            a = 2.0 * math.pi * s / segs
            ca, sa = math.cos(a), math.sin(a)
            rings.append([bm.verts.new(g2b(px, pr * sa, pr * ca)) for px, pr in profile_xr])
        for s in range(segs):
            sn = (s + 1) % segs
            for j in range(len(profile_xr) - 1):
                if profile_xr[j][1] < 1e-5 and profile_xr[j + 1][1] < 1e-5:
                    continue
                try:
                    f = bm.faces.new((rings[s][j], rings[sn][j], rings[sn][j + 1], rings[s][j + 1]))
                    f.material_index = mat_idx
                except ValueError:
                    pass

    def apply_rim_face_uv0(bm):
        """Planar wheel-face projection u = 0.5 + gy/0.58, v = 0.5 + gz/0.58 matching rim_alcoa_ao.png 1:1!"""
        uv_l = bm.loops.layers.uv.verify()
        for f in bm.faces:
            for lp in f.loops:
                gp = b2g(lp.vert.co)
                lp[uv_l].uv = (0.5 + gp.y / 0.58, 0.5 + gp.z / 0.58)

    def export_mod(name: str, bm, mats: list, filename: str, recalc_normals: bool = True,
                   ao_patch: dict = None):
        if recalc_normals:
            bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        uv_l = bm.loops.layers.uv.verify()
        for f in bm.faces:
            if not any(lp[uv_l].uv.length_squared > 1e-8 for lp in f.loops):
                for lp in f.loops:
                    co = lp.vert.co
                    lp[uv_l].uv = (co.x * 0.5 + 0.5, co.z * 0.5 + 0.5)
        mesh = bpy.data.meshes.new(name)
        bm.to_mesh(mesh)
        bm.free()
        mesh.polygons.foreach_set("use_smooth", [True] * len(mesh.polygons))
        mesh.update()
        for m in mats:
            mesh.materials.append(m)
        obj = bpy.data.objects.new(name, mesh)
        bpy.context.collection.objects.link(obj)
        try:
            wn = obj.modifiers.new("WN", type="WEIGHTED_NORMAL")
            wn.weight = 50
            wn.keep_sharp = True
            bpy.context.view_layer.objects.active = obj
            bpy.ops.object.modifier_apply(modifier=wn.name)
        except Exception:
            pass
        bpy.ops.object.select_all(action="DESELECT")
        obj.select_set(True)
        obj.data.calc_loop_triangles()
        tris = len(obj.data.loop_triangles)
        out_p = os.path.join(MOD_DIR, filename)
        bpy.ops.export_scene.gltf(
            filepath=out_p,
            export_format="GLB",
            use_selection=True,
            export_yup=True,
            export_apply=True,
            export_texcoords=True,
            export_normals=True,
            export_materials="EXPORT",
            export_image_format="AUTO",
            export_lights=False,
            export_cameras=False,
        )
        if ao_patch:
            patch_glb_pbr_maps(out_p, occlusion_bindings=ao_patch)
        kb = os.path.getsize(out_p) / 1024.0
        mod_metrics[filename] = {"tris": tris, "mats": len(mats), "kb": kb}
        print(f"[MOD v0.1.8] {filename:28s} | tris={tris:4d} | mats={len(mats)} | {kb:6.1f} KB")

    mobihome_bumper_z = lambda x: -0.028 + 0.011 * (min(1.0, abs(x) / 0.60) ** 2)
    mobihome_brow_z = lambda u: 0.015 * (u * u) + 0.255 * (u ** 4)

    # 1. mod_grille_chrome.glb
    clear_scene_safely()
    m_c = make_mod_mat("mat_mod_chrome", (0.86, 0.88, 0.91, 1.0), metallic=0.94, roughness=0.14)
    m_d = make_mod_mat("mat_mod_mesh_dark", (0.048, 0.052, 0.060, 1.0), metallic=0.15, roughness=0.68)
    m_g = make_mod_mat("mat_mod_emblem_gold", (0.90, 0.74, 0.34, 1.0), metallic=0.84, roughness=0.20)
    m_cr = make_mod_mat("mat_mod_emblem_crimson", (0.52, 0.06, 0.14, 1.0), metallic=0.30, roughness=0.22)
    bm = bmesh.new()
    xs = [-0.585 + 1.170 * (i / 12.0) for i in range(13)]
    xs_in = [-0.560 + 1.120 * (i / 10.0) for i in range(11)]
    bm_add_curved_bar_mod(bm, xs, 0.0, 0.285, lambda x: mobihome_bumper_z(x) - 0.002, lambda x: mobihome_bumper_z(x) + 0.044, 1)
    bm_add_curved_bar_mod(bm, xs,  0.148, 0.024, lambda x: mobihome_bumper_z(x) - 0.016, lambda x: mobihome_bumper_z(x) + 0.036, 0)
    bm_add_curved_bar_mod(bm, xs, -0.148, 0.024, lambda x: mobihome_bumper_z(x) - 0.016, lambda x: mobihome_bumper_z(x) + 0.036, 0)
    for ry in (-0.090, -0.030, +0.030, +0.090):
        bm_add_curved_bar_mod(bm, xs_in, ry, 0.016, lambda x: mobihome_bumper_z(x) - 0.014, lambda x: mobihome_bumper_z(x) + 0.012, 0)
    for sx in (-1.0, 1.0):
        bm_add_box_g(bm, (sx * 0.582, 0.0, mobihome_bumper_z(0.585) + 0.010), (0.026, 0.314, 0.050), 0, bevel_w=0.005, bevel_segs=1)
    zc = mobihome_bumper_z(0.0) - 0.018
    bm_add_box_g(bm, (0.0, 0.0, zc + 0.006), (0.165, 0.088, 0.018), 1, bevel_w=0.005, bevel_segs=1)
    bm_add_box_g(bm, (0.0, 0.0, zc + 0.001), (0.146, 0.072, 0.012), 3, bevel_w=0.004, bevel_segs=1)
    for dz_d, sz_d, mi_d in ((-0.005, 0.056, 2), (-0.009, 0.034, 3)):
        md = Matrix.Translation(g2b(0.0, 0.0, zc + dz_d)) @ Matrix.Rotation(math.radians(45.0), 4, "Y") @ Matrix.Diagonal((sz_d, 0.011, sz_d, 1.0))
        ret = bmesh.ops.create_cube(bm, size=1.0, matrix=md)
        for f in {f for v in ret["verts"] for f in v.link_faces}:
            f.material_index = mi_d
    export_mod("Mod_Grille_Chrome", bm, [m_c, m_d, m_g, m_cr], "mod_grille_chrome.glb")

    # 2. mod_grille_sport.glb
    clear_scene_safely()
    m_sc = make_mod_mat("mat_sport_charcoal", (0.055, 0.060, 0.068, 1.0), metallic=0.16, roughness=0.56)
    m_sg = make_mod_mat("mat_sport_gunmetal", (0.16, 0.18, 0.21, 1.0), metallic=0.74, roughness=0.30)
    m_sr = make_mod_mat("mat_sport_crimson", (0.76, 0.07, 0.14, 1.0), metallic=0.28, roughness=0.20)
    bm = bmesh.new()
    bm_add_curved_bar_mod(bm, xs, 0.0, 0.285, lambda x: mobihome_bumper_z(x) - 0.001, lambda x: mobihome_bumper_z(x) + 0.044, 0)
    bm_add_curved_bar_mod(bm, xs,  0.148, 0.026, lambda x: mobihome_bumper_z(x) - 0.016, lambda x: mobihome_bumper_z(x) + 0.036, 1)
    bm_add_curved_bar_mod(bm, xs, -0.148, 0.026, lambda x: mobihome_bumper_z(x) - 0.016, lambda x: mobihome_bumper_z(x) + 0.036, 1)
    for sx in (-1.0, 1.0):
        bm_add_box_g(bm, (sx * 0.582, 0.0, mobihome_bumper_z(0.585) + 0.010), (0.028, 0.316, 0.052), 1, bevel_w=0.006, bevel_segs=1)
    for xi in range(-5, 6):
        xc = xi * 0.098
        for tilt in (34.0, -34.0):
            mr = Matrix.Translation(g2b(xc, 0.0, mobihome_bumper_z(xc) - 0.006)) @ Matrix.Rotation(math.radians(tilt), 4, "Y") @ Matrix.Diagonal((0.012, 0.016, 0.285, 1.0))
            ret = bmesh.ops.create_cube(bm, size=1.0, matrix=mr)
            for f in {f for v in ret["verts"] for f in v.link_faces}:
                f.material_index = 0
    xs_sp = [-0.545 + 1.090 * (i / 10.0) for i in range(11)]
    bm_add_curved_bar_mod(bm, xs_sp, -0.068, 0.020, lambda x: mobihome_bumper_z(x) - 0.022, lambda x: mobihome_bumper_z(x) + 0.006, 2)
    for sx in (-1.0, 1.0):
        bm_add_box_g(bm, (sx * 0.525, 0.010, mobihome_bumper_z(0.525) - 0.012), (0.018, 0.185, 0.024), 2, bevel_w=0.003, bevel_segs=1)
    bm_add_box_g(bm, (0.0, 0.032, mobihome_bumper_z(0.0) - 0.016), (0.210, 0.056, 0.020), 1, bevel_w=0.005, bevel_segs=1)
    export_mod("Mod_Grille_Sport", bm, [m_sc, m_sg, m_sr], "mod_grille_sport.glb")

    # 3. mod_sun_visor.glb (zero 1P road obstruction: Y_world_min >= 2.92m!)
    clear_scene_safely()
    m_vb = make_mod_mat("mat_visor_body", (0.068, 0.074, 0.084, 1.0), metallic=0.28, roughness=0.16)
    m_vu = make_mod_mat("mat_visor_under", (0.095, 0.102, 0.114, 1.0), metallic=0.06, roughness=0.68)
    m_vt = make_mod_mat("mat_visor_accent", (0.82, 0.72, 0.50, 1.0), metallic=0.78, roughness=0.22)
    m_vl = make_mod_mat("mat_visor_amber_led", (1.0, 0.66, 0.10, 1.0), metallic=0.0, roughness=0.16,
                        emission=(1.0, 0.62, 0.08, 1.0), emission_strength=3.6)
    bm = bmesh.new()
    rings = []
    for i in range(25):
        u = -1.0 + 2.0 * (i / 24.0)
        x = u * 1.21
        zb = mobihome_brow_z(u)
        ext = 0.210 * (1.0 - 0.38 * (u * u)) + 0.040
        y_drop = -0.050 * (abs(u) ** 2.4)
        pts = [
            (x,  0.098 + y_drop, zb + 0.055),
            (x,  0.084 + y_drop, zb - ext * 0.44),
            (x,  0.028 + y_drop, zb - ext * 0.88),
            (x, -0.024 + y_drop, zb - ext),
            (x, -0.046 + y_drop, zb - ext * 0.88),
            (x, -0.030 + y_drop, zb - ext * 0.38),
            (x, -0.018 + y_drop, zb + 0.055),
        ]
        rings.append([bm.verts.new(g2b(*p)) for p in pts])
    for i in range(24):
        r0, r1 = rings[i], rings[i + 1]
        for j in range(7):
            f = bm.faces.new((r0[j], r0[(j + 1) % 7], r1[(j + 1) % 7], r1[j]))
            f.material_index = 0 if j < 3 else (2 if j == 3 else 1)
    for er, rev in ((rings[0], True), (rings[-1], False)):
        f = bm.faces.new(list(reversed(er)) if rev else er)
        f.material_index = 0
    for lx in (-0.30, 0.0, 0.30):
        u = lx / 1.21
        z_nose = mobihome_brow_z(u) - (0.210 * (1.0 - 0.38 * (u * u)) + 0.040)
        bm_add_box_g(bm, (lx, -0.015, z_nose + 0.016), (0.098, 0.028, 0.022), 1, bevel_w=0.004, bevel_segs=1)
        bm_add_box_g(bm, (lx, -0.015, z_nose + 0.004), (0.078, 0.018, 0.014), 3, bevel_w=0.003, bevel_segs=1)
    export_mod("Mod_SunVisor", bm, [m_vb, m_vu, m_vt, m_vl], "mod_sun_visor.glb")

    # 4. mod_led_board.glb
    clear_scene_safely()
    m_lh = make_mod_mat("mat_led_housing", (0.055, 0.062, 0.072, 1.0), metallic=0.34, roughness=0.48)
    m_ls = make_mod_mat("mat_led_matrix", (1.0, 1.0, 1.0, 1.0), metallic=0.0, roughness=0.22,
                        image_path=LED_ROUTE_PNG, emission_strength=2.6, double_sided=True)
    bm = bmesh.new()
    x_off, y_ctr, z_ctr, tilt_d = 0.04, 0.285, -0.018, 6.0
    bm_add_box_g(bm, (x_off, y_ctr, z_ctr), (0.58, 0.150, 0.042), 0, bevel_w=0.007, bevel_segs=2, rot_x_deg=-tilt_d)
    for fx in (-0.19, 0.19):
        bm_add_box_g(bm, (x_off + fx, 0.105, z_ctr + 0.016), (0.022, 0.235, 0.024), 0, bevel_w=0.003, bevel_segs=1)
        bm_add_box_g(bm, (x_off + fx, -0.010, z_ctr + 0.020), (0.068, 0.022, 0.078), 0, bevel_w=0.003, bevel_segs=1)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    hw, hh = 0.272, 0.062
    dy, dz = hh * math.cos(math.radians(tilt_d)), hh * math.sin(math.radians(tilt_d))
    zf = z_ctr - 0.0235
    f_led = bm.faces.new([bm.verts.new(g2b(*p)) for p in (
        (x_off + hw, y_ctr - dy, zf + dz), (x_off - hw, y_ctr - dy, zf + dz),
        (x_off - hw, y_ctr + dy, zf - dz), (x_off + hw, y_ctr + dy, zf - dz),
    )])
    f_led.material_index = 1
    uv_l = bm.loops.layers.uv.verify()
    for lp, uv in zip(f_led.loops, ((0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0))):
        lp[uv_l].uv = uv
    bm.normal_update()
    if b2g(f_led.normal).z > 0.0:
        f_led.normal_flip()
    export_mod("Mod_LedBoard", bm, [m_lh, m_ls], "mod_led_board.glb", recalc_normals=False)

    # 5. mod_rim_alcoa_front.glb (Baked rim_alcoa_ao.png occlusionTexture!)
    clear_scene_safely()
    m_ap = make_mod_mat("mat_alcoa_polish", (0.91, 0.93, 0.96, 1.0), metallic=0.95, roughness=0.11)
    m_ac = make_mod_mat("mat_alcoa_chrome", (0.96, 0.97, 0.99, 1.0), metallic=0.97, roughness=0.08)
    m_ar = make_mod_mat("mat_alcoa_recess", (0.042, 0.046, 0.054, 1.0), metallic=0.20, roughness=0.68)
    bm = bmesh.new()
    bm_revolve_rim_x(bm, [
        (-0.125, 0.282), (-0.125, 0.268), (0.040, 0.262), (0.095, 0.256),
        (0.138, 0.284), (0.148, 0.284), (0.148, 0.266), (0.128, 0.242),
        (0.112, 0.195), (0.130, 0.145), (0.136, 0.105), (0.118, 0.092),
    ], segs=32, mat_idx=0)
    bm_revolve_rim_x(bm, [(0.118, 0.092), (0.148, 0.088), (0.166, 0.072), (0.172, 0.042), (0.174, 0.002)], segs=20, mat_idx=1)
    for i in range(10):
        a = 2.0 * math.pi * i / 10.0
        hy, hz = math.sin(a) * 0.212, math.cos(a) * 0.212
        bm_add_cyl_g(bm, (0.118, hy, hz), 0.025, 0.023, 0.020, axis_g="X", segs=8, mat_idx=2)
        al = a + math.pi / 10.0
        ly, lz = math.sin(al) * 0.136, math.cos(al) * 0.136
        bm_add_cyl_g(bm, (0.145, ly, lz), 0.014, 0.012, 0.032, axis_g="X", segs=6, mat_idx=1)
    apply_rim_face_uv0(bm)
    export_mod("Mod_Rim_Alcoa_Front", bm, [m_ap, m_ac, m_ar], "mod_rim_alcoa_front.glb",
               ao_patch={"mat_alcoa_polish": (RIM_ALCOA_AO_PNG, 0, 1.0), "mat_alcoa_chrome": (RIM_ALCOA_AO_PNG, 0, 0.85)})

    # 6. mod_rim_alcoa_rear.glb (Baked rim_alcoa_ao.png occlusionTexture!)
    clear_scene_safely()
    m_ap = make_mod_mat("mat_alcoa_polish", (0.91, 0.93, 0.96, 1.0), metallic=0.92, roughness=0.14)
    m_ac = make_mod_mat("mat_alcoa_chrome", (0.96, 0.97, 0.99, 1.0), metallic=0.96, roughness=0.09)
    m_ar = make_mod_mat("mat_alcoa_recess", (0.042, 0.046, 0.054, 1.0), metallic=0.20, roughness=0.68)
    bm = bmesh.new()
    bm_revolve_rim_x(bm, [
        (-0.265, 0.280), (0.268, 0.280), (0.282, 0.284), (0.282, 0.262),
        (0.238, 0.242), (0.178, 0.214), (0.155, 0.178), (0.155, 0.096),
    ], segs=32, mat_idx=0)
    bm_revolve_rim_x(bm, [(0.155, 0.096), (0.228, 0.092), (0.256, 0.080), (0.266, 0.062), (0.270, 0.002)], segs=20, mat_idx=1)
    for i in range(10):
        a = 2.0 * math.pi * i / 10.0
        hy, hz = math.sin(a) * 0.212, math.cos(a) * 0.212
        bm_add_cyl_g(bm, (0.194, hy, hz), 0.024, 0.022, 0.026, axis_g="X", segs=10, mat_idx=2)
        al = a + math.pi / 10.0
        ly, lz = math.sin(al) * 0.136, math.cos(al) * 0.136
        bm_add_cyl_g(bm, (0.178, ly, lz), 0.015, 0.013, 0.044, axis_g="X", segs=6, mat_idx=1)
        # Planetary hub bolt heads around outer hub cap face
        bm_add_cyl_g(bm, (0.258, math.sin(a) * 0.068, math.cos(a) * 0.068), 0.006, 0.006, 0.010, axis_g="X", segs=6, mat_idx=1)
    apply_rim_face_uv0(bm)
    export_mod("Mod_Rim_Alcoa_Rear", bm, [m_ap, m_ac, m_ar], "mod_rim_alcoa_rear.glb",
               ao_patch={"mat_alcoa_polish": (RIM_ALCOA_AO_PNG, 0, 1.0), "mat_alcoa_chrome": (RIM_ALCOA_AO_PNG, 0, 0.85)})

    # 7. mod_rim_standard_front.glb (10-hole, 10-lug satin steel + Baked rim_alcoa_ao.png occlusionTexture!)
    clear_scene_safely()
    m_ss = make_mod_mat("mat_steel_silver", (0.70, 0.73, 0.77, 1.0), metallic=0.76, roughness=0.32)
    m_hc = make_mod_mat("mat_hub_chrome", (0.90, 0.92, 0.95, 1.0), metallic=0.94, roughness=0.12)
    m_sd = make_mod_mat("mat_steel_dark", (0.055, 0.060, 0.068, 1.0), metallic=0.28, roughness=0.62)
    bm = bmesh.new()
    bm_revolve_rim_x(bm, [
        (-0.125, 0.280), (0.135, 0.282), (0.144, 0.280),
        (0.144, 0.264), (0.116, 0.240), (0.124, 0.155), (0.112, 0.095),
    ], segs=32, mat_idx=0)
    bm_revolve_rim_x(bm, [(0.112, 0.096), (0.138, 0.092), (0.156, 0.072), (0.162, 0.032), (0.164, 0.002)], segs=20, mat_idx=1)
    for i in range(10):
        a = 2.0 * math.pi * i / 10.0
        bm_add_cyl_g(bm, (0.116, math.sin(a) * 0.212, math.cos(a) * 0.212), 0.025, 0.023, 0.018, axis_g="X", segs=10, mat_idx=2)
        al = a + math.pi / 10.0
        bm_add_cyl_g(bm, (0.132, math.sin(al) * 0.136, math.cos(al) * 0.136), 0.013, 0.012, 0.026, axis_g="X", segs=6, mat_idx=2)
    apply_rim_face_uv0(bm)
    export_mod("Mod_Rim_Standard_Front", bm, [m_ss, m_hc, m_sd], "mod_rim_standard_front.glb",
               ao_patch={"mat_steel_silver": (RIM_ALCOA_AO_PNG, 0, 1.0), "mat_hub_chrome": (RIM_ALCOA_AO_PNG, 0, 0.85)})

    # 8. mod_rim_standard_rear.glb (10-hole, 10-lug deep dual-rear steel + Baked rim_alcoa_ao.png occlusionTexture!)
    clear_scene_safely()
    m_ss = make_mod_mat("mat_steel_silver", (0.68, 0.71, 0.75, 1.0), metallic=0.76, roughness=0.34)
    m_sd = make_mod_mat("mat_steel_dark", (0.055, 0.060, 0.068, 1.0), metallic=0.28, roughness=0.62)
    bm = bmesh.new()
    bm_revolve_rim_x(bm, [
        (-0.265, 0.278), (0.272, 0.280), (0.280, 0.262),
        (0.195, 0.238), (0.115, 0.205), (0.095, 0.165), (0.095, 0.095),
    ], segs=32, mat_idx=0)
    bm_revolve_rim_x(bm, [(0.095, 0.096), (0.188, 0.090), (0.215, 0.074), (0.220, 0.002)], segs=20, mat_idx=1)
    for i in range(10):
        a = 2.0 * math.pi * i / 10.0
        bm_add_cyl_g(bm, (0.150, math.sin(a) * 0.212, math.cos(a) * 0.212), 0.025, 0.023, 0.022, axis_g="X", segs=10, mat_idx=1)
        al = a + math.pi / 10.0
        bm_add_cyl_g(bm, (0.112, math.sin(al) * 0.136, math.cos(al) * 0.136), 0.013, 0.013, 0.036, axis_g="X", segs=6, mat_idx=1)
    apply_rim_face_uv0(bm)
    export_mod("Mod_Rim_Standard_Rear", bm, [m_ss, m_sd], "mod_rim_standard_rear.glb",
               ao_patch={"mat_steel_silver": (RIM_ALCOA_AO_PNG, 0, 1.0)})

    return mod_metrics


# ---------------------------------------------------------------------------
# 9. MULTI-ANGLE BLENDER CYCLES VERIFICATION PREVIEW RENDERER (--render-audit)
# ---------------------------------------------------------------------------
def render_v018_audit_previews() -> None:
    """Import actual exported v0.1.8 GLBs, wire TEXCOORD_1 AO in Cycles for visual fidelity, and render 6 close-ups."""
    os.makedirs(AUDIT_DIR, exist_ok=True)
    clear_scene_safely()
    bpy.ops.import_scene.gltf(filepath=OUT_BUS_GLB)

    def import_parented(glb_path: str, parent_name: str, rot_z_rad: float = 0.0):
        parent_obj = bpy.data.objects.get(parent_name)
        if not parent_obj or not os.path.isfile(glb_path):
            return
        before = set(bpy.data.objects)
        bpy.ops.import_scene.gltf(filepath=glb_path)
        for o in [x for x in bpy.data.objects if x not in before]:
            if o.parent is None:
                o.parent = parent_obj
                o.location = Vector((0.0, 0.0, 0.0))
                o.rotation_mode = "XYZ"
                o.rotation_euler = Euler((0.0, 0.0, rot_z_rad), "XYZ")

    import_parented(OUT_CABIN_GLB, "Socket_CabinInterior", 0.0)
    import_parented(os.path.join(MOD_DIR, "mod_grille_chrome.glb"), "Socket_Grille", 0.0)
    import_parented(os.path.join(MOD_DIR, "mod_sun_visor.glb"), "Socket_SunVisor", 0.0)
    import_parented(os.path.join(MOD_DIR, "mod_led_board.glb"), "Socket_LedBoard", 0.0)
    import_parented(os.path.join(MOD_DIR, "mod_rim_alcoa_front.glb"), "Wheel_FR", 0.0)
    import_parented(os.path.join(MOD_DIR, "mod_rim_alcoa_front.glb"), "Wheel_FL", math.pi)
    import_parented(os.path.join(MOD_DIR, "mod_rim_alcoa_rear.glb"),  "Wheel_RR", 0.0)
    import_parented(os.path.join(MOD_DIR, "mod_rim_alcoa_rear.glb"),  "Wheel_RL", math.pi)

    # Wire glTF occlusionTexture into Cycles diffuse multiply so Cycles previews show exact Godot AO!
    def wire_cycles_ao(mat_name: str, ao_path: str, uv_idx: int):
        mat = bpy.data.materials.get(mat_name)
        if not mat or not mat.use_nodes or not os.path.isfile(ao_path):
            return
        nt = mat.node_tree
        bsdf = next((n for n in nt.nodes if n.type == "BSDF_PRINCIPLED"), None)
        if not bsdf or not bsdf.inputs["Base Color"].links:
            return
        src_socket = bsdf.inputs["Base Color"].links[0].from_socket
        ao_tex = nt.nodes.new("ShaderNodeTexImage")
        ao_tex.image = load_image_packed(ao_path, "Non-Color")
        uvm = nt.nodes.new("ShaderNodeUVMap")
        # Blender glTF importer names TEXCOORD_0="UVMap", TEXCOORD_1="UVMap.001" (or second uv layer)
        uvm.uv_map = "UVMap.001" if uv_idx == 1 else "UVMap"
        nt.links.new(uvm.outputs["UV"], ao_tex.inputs["Vector"])
        mix = nt.nodes.new("ShaderNodeMix")
        mix.data_type = "RGBA"
        mix.blend_type = "MULTIPLY"
        mix.inputs["Factor"].default_value = 0.85
        nt.links.new(src_socket, mix.inputs[6])
        nt.links.new(ao_tex.outputs["Color"], mix.inputs[7])
        nt.links.new(mix.outputs[2], bsdf.inputs["Base Color"])

    wire_cycles_ao("mat_interior_dash", COCKPIT_AO_UV2_PNG, 1)
    wire_cycles_ao("mat_dash_trim", COCKPIT_AO_UV2_PNG, 1)
    wire_cycles_ao("mat_swheel_leather", COCKPIT_AO_UV2_PNG, 1)
    wire_cycles_ao("livery_body", BUS_BODY_AO_PNG, 0)

    bpy.ops.mesh.primitive_plane_add(size=80.0, location=(0.0, 0.0, 0.0))
    floor = bpy.context.active_object
    m_fl = bpy.data.materials.new("AuditFloor")
    m_fl.use_nodes = True
    bsdf_f = m_fl.node_tree.nodes.get("Principled BSDF")
    bsdf_f.inputs["Base Color"].default_value = (0.24, 0.25, 0.27, 1.0)
    bsdf_f.inputs["Roughness"].default_value = 0.84
    floor.data.materials.append(m_fl)

    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = 24
    try:
        scene.cycles.use_denoising = True
    except Exception:
        pass
    scene.render.resolution_x = 1280
    scene.render.resolution_y = 720
    scene.render.image_settings.file_format = "PNG"
    scene.view_settings.view_transform = "AgX"

    world = scene.world or bpy.data.worlds.new("AuditWorld")
    scene.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    bg.inputs[0].default_value = (0.56, 0.72, 0.90, 1.0)
    bg.inputs[1].default_value = 0.92

    sun_d = bpy.data.lights.new("AuditSun", type="SUN")
    sun_d.energy = 3.8
    sun_d.color = (1.0, 0.96, 0.89)
    sun_o = bpy.data.objects.new("AuditSun", sun_d)
    bpy.context.collection.objects.link(sun_o)
    sun_o.rotation_euler = Euler((math.radians(48), math.radians(18), math.radians(-36)), "XYZ")

    for ln, lpos, en, col in (
        ("AuditCabFill",   (-0.22, 2.48, -4.55), 52.0, (1.0, 0.96, 0.90)),
        ("AuditCorLight1", ( 0.00, 2.85, -2.20), 36.0, (1.0, 0.90, 0.72)),
        ("AuditCorLight2", ( 0.00, 2.85,  0.45), 36.0, (1.0, 0.90, 0.72)),
        ("AuditCorLight3", ( 0.00, 2.85,  2.95), 36.0, (1.0, 0.90, 0.72)),
    ):
        ld = bpy.data.lights.new(ln, type="POINT")
        ld.energy = en
        ld.color = col
        ld.shadow_soft_size = 0.45
        lo = bpy.data.objects.new(ln, ld)
        bpy.context.collection.objects.link(lo)
        lo.location = g2b(*lpos)

    cam_d = bpy.data.cameras.new("AuditCam")
    cam_d.clip_start = 0.05
    cam_o = bpy.data.objects.new("AuditCam", cam_d)
    bpy.context.collection.objects.link(cam_o)
    scene.camera = cam_o

    def aim(pos_g, target_g, fov_v=38.0):
        cam_d.sensor_fit = "VERTICAL"
        cam_d.lens_unit = "FOV"
        cam_d.angle = math.radians(fov_v)
        p, t = g2b(*pos_g), g2b(*target_g)
        cam_o.location = p
        cam_o.rotation_euler = (t - p).normalized().to_track_quat("-Z", "Y").to_euler()

    def snap(fname):
        outp = os.path.join(AUDIT_DIR, fname)
        scene.render.filepath = outp
        bpy.ops.render.render(write_still=True)
        print(f"[AUDIT v0.1.8] {outp}")

    # 1. Exact 1P Commanding Driver View (Anchor_CockpitEye=(-0.68, 2.28, -4.24), Pitch=-8.0 deg, FOV=62.0 deg)
    cam_d.sensor_fit = "VERTICAL"
    cam_d.lens_unit = "FOV"
    cam_d.angle = math.radians(62.0)
    cam_o.location = g2b(-0.68, 2.28, -4.24)
    cam_o.rotation_euler = Euler((math.radians(82.0), 0.0, 0.0), "XYZ")
    snap("01_1p_cockpit_wood_dual_uv.png")

    # 2. Swap Dash_Trim_Inlay to Fine 2x2 Twill Carbon Fiber & Render Close-Up of Gauges, DIN Switches & ParkingBrakeLever!
    m_trim = bpy.data.materials.get("mat_dash_trim")
    if m_trim and m_trim.use_nodes and os.path.isfile(DASH_CARBON_JPG):
        for nd in m_trim.node_tree.nodes:
            if nd.type == "TEX_IMAGE" and nd.image and "wood" in nd.image.name.lower():
                nd.image = load_image_packed(DASH_CARBON_JPG, "sRGB")
    aim((-0.52, 2.04, -4.48), (-0.36, 1.70, -5.32), fov_v=50.0)
    snap("02_1p_carbon_din_pbrake_closeup.png")

    # 3. Wide Cockpit + Stepwell (verifying 0 floating media triangles, Door_Front_Arm, Co-Driver Seat & Half-Bulkhead!)
    aim((-0.78, 2.22, -4.45), (0.58, 1.48, -4.85), fov_v=58.0)
    snap("03_1p_right_stepwell_door_arm_bulkhead.png")

    # 4. Curved 20-VIP Limousine Corridor + Sculpted Half-Bulkhead Partition
    aim((0.0, 2.18, -4.05), (0.0, 1.98, 3.60), fov_v=58.0)
    snap("04_20vip_curved_limousine_corridor.png")

    # 5. Exterior Front-Right 3/4 Hero Shot (Rabbit-Ear Mirrors + Front Crossover Mirror + Bi-LEDs + Contrast Roof AC + Paddle Latches)
    aim((3.35, 1.95, -9.40), (0.10, 1.65, -3.20), fov_v=35.0)
    snap("05_ext_front_rabbit_ear_mirrors_biled.png")

    # 6. Vulcanized Radial Tire (295/80R22.5) + Baked-AO Alcoa Rim + Wheel-Arch Body AO/Seam Close-Up!
    aim((2.28, 0.62, -3.72), (1.06, 0.52, -3.35), fov_v=36.0)
    snap("06_tire_295_80r225_alcoa_ao_closeup.png")

    # 7. BUG-V018-001 Roof AC Pure Side Profile Check (X=-15m, Y=2.0m) + Front-Left 3/4 + Rear 3/4 CHASE_3P Fairing Check!
    aim((-15.0, 2.0, 0.10), (0.0, 2.05, 0.10), fov_v=22.0)
    snap("07_side_profile_roof_ac_check.png")
    aim((-5.0, 2.6, -12.0), (0.0, 2.15, -0.40), fov_v=28.0)
    snap("08_front_left_34_roof_ac_check.png")
    aim((-4.2, 4.3, 10.6), (0.0, 3.15, -1.60), fov_v=28.0)
    snap("09_rear_34_chase_3p_fairing_check.png")


def render_v018_roof_ac_audit() -> None:
    """Quick 3-angle Cycles audit specifically verifying BUG-V018-001 Contrast Roof AC & p#356 Fairing Transition."""
    os.makedirs(AUDIT_DIR, exist_ok=True)
    clear_scene_safely()
    bpy.ops.import_scene.gltf(filepath=OUT_BUS_GLB)
    for mod_fn, sock_name in (
        ("mod_cabin_20vip.glb", "Socket_CabinInterior"),
        ("mod_grille_chrome.glb", "Socket_Grille"),
        ("mod_sun_visor.glb", "Socket_SunVisor"),
        ("mod_led_board.glb", "Socket_LedBoard"),
        ("mod_rim_alcoa_front.glb", "Socket_Rim_FL"),
        ("mod_rim_alcoa_front.glb", "Socket_Rim_FR"),
        ("mod_rim_alcoa_rear.glb", "Socket_Rim_RL"),
        ("mod_rim_alcoa_rear.glb", "Socket_Rim_RR"),
    ):
        mp = os.path.join(MOD_DIR, mod_fn)
        if not os.path.isfile(mp):
            continue
        before = set(bpy.data.objects)
        bpy.ops.import_scene.gltf(filepath=mp)
        sock = bpy.data.objects.get(sock_name)
        for o in (set(bpy.data.objects) - before):
            if sock and o.parent is None:
                o.parent = sock

    bm_fl = bmesh.new()
    bmesh.ops.create_grid(bm_fl, x_segments=1, y_segments=1, size=36.0)
    m_fl = bpy.data.materials.new("mat_audit_ground")
    m_fl.use_nodes = True
    m_fl.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.20, 0.22, 0.25, 1.0)
    m_fl.node_tree.nodes["Principled BSDF"].inputs["Roughness"].default_value = 0.85
    create_mesh_obj("_AuditFloor", bm_fl, [m_fl], smooth=False)

    scn = bpy.context.scene
    scn.render.engine = "CYCLES"
    try:
        prefs = bpy.context.preferences.addons["cycles"].preferences
        prefs.compute_device_type = "CUDA"
        prefs.get_devices()
        for d in prefs.devices:
            d.use = True
        scn.cycles.device = "GPU"
    except Exception:
        scn.cycles.device = "CPU"
    scn.cycles.samples = 48
    scn.cycles.use_denoising = True
    scn.render.resolution_x = 1280
    scn.render.resolution_y = 720
    scn.view_settings.view_transform = "AgX"

    world = scn.world or bpy.data.worlds.new("AuditWorld")
    scn.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    if bg:
        bg.inputs[0].default_value = (0.58, 0.67, 0.78, 1.0)
        bg.inputs[1].default_value = 1.15

    sun_d = bpy.data.lights.new("AuditSun", type="SUN")
    sun_d.energy = 3.8
    sun_d.angle = math.radians(4.0)
    sun_o = bpy.data.objects.new("AuditSun", sun_d)
    bpy.context.collection.objects.link(sun_o)
    sun_o.rotation_euler = Euler((math.radians(46.0), math.radians(-22.0), math.radians(28.0)), "XYZ")

    cam_d = bpy.data.cameras.new("AuditCam")
    cam_d.clip_start = 0.04
    cam_d.clip_end = 150.0
    cam_o = bpy.data.objects.new("AuditCam", cam_d)
    bpy.context.collection.objects.link(cam_o)
    scn.camera = cam_o

    def aim(pos_g, tgt_g, fov_v=28.0):
        cam_d.sensor_fit = "VERTICAL"
        cam_d.lens_unit = "FOV"
        cam_d.angle = math.radians(fov_v)
        p_b, t_b = g2b(*pos_g), g2b(*tgt_g)
        cam_o.location = p_b
        cam_o.rotation_euler = (t_b - p_b).to_track_quat("-Z", "Y").to_euler("XYZ")

    for fn, c_pos, c_tgt, fv in (
        ("07_side_profile_roof_ac_check.png", (-15.0, 2.0, 0.10), (0.0, 2.05, 0.10), 22.0),
        ("08_front_left_34_roof_ac_check.png", (-5.0, 2.6, -12.0), (0.0, 2.15, -0.40), 28.0),
        ("09_rear_34_chase_3p_fairing_check.png", (-4.2, 4.3, 10.6), (0.0, 3.15, -1.60), 28.0),
    ):
        aim(c_pos, c_tgt, fov_v=fv)
        outp = os.path.join(AUDIT_DIR, fn)
        scn.render.filepath = outp
        bpy.ops.render.render(write_still=True)
        print(f"[AUDIT ROOF AC] {outp}")


# ---------------------------------------------------------------------------
# Main Build & Export Pipeline
# ---------------------------------------------------------------------------
def build_and_export_bus() -> tuple:
    os.makedirs(BUS_DIR, exist_ok=True)
    clear_scene_safely()
    mats = make_bus_materials()

    with zipfile.ZipFile(SCS_PATH, "r") as zf:
        tdata = zf.read("vehicle/truck/man_tgx_sample/truck.pmg")
        wdata = zf.read("vehicle/truck/man_tgx_sample/wipers.pmg")
        idata = zf.read("vehicle/truck/man_tgx_sample/interior/model.pmg")
        adata = zf.read("vehicle/truck/man_tgx_sample/interior/anim.pmg")
        mdata = zf.read("vehicle/truck/upgrade/ext_interior/man_tgx_sample/mirror_01.pmg")

    body_obj, shell_bounds, body_stats = build_converted_body_chassis(tdata, wdata, mats)
    cockpit_obj, trim_obj, p41_surf, dial_ctr = build_converted_cockpit_and_trim(idata, mats)

    build_wheel_tire("Wheel_FL", (-1.06, 0.51, -3.35), is_dual=False, is_right=False, mats=mats)
    build_wheel_tire("Wheel_FR", ( 1.06, 0.51, -3.35), is_dual=False, is_right=True,  mats=mats)
    build_wheel_tire("Wheel_RL", (-1.00, 0.51,  2.85), is_dual=True,  is_right=False, mats=mats)
    build_wheel_tire("Wheel_RR", ( 1.00, 0.51,  2.85), is_dual=True,  is_right=True,  mats=mats)

    sw_obj, sw_origin = build_steering_wheel(adata, mats)
    build_wiper("Wiper_L", (-0.28, 1.51, -5.90), side_sign=-1.0, mats=mats)
    build_wiper("Wiper_R", ( 0.28, 1.51, -5.90), side_sign= 1.0, mats=mats)
    build_converted_doors_and_arm(wdata, mats)
    build_rabbit_ear_mirrors(mdata, mats)
    build_cockpit_animated_parts(idata, mats, p41_surf, dial_ctr, sw_origin)
    build_exterior_lights(tdata, mats)
    build_modular_sockets()

    bpy.ops.object.select_all(action="DESELECT")
    export_objs = [o for o in bpy.data.objects if o.type in ("MESH", "EMPTY")]
    total_tris, mesh_cnt, empty_cnt = 0, 0, 0
    for o in export_objs:
        o.select_set(True)
        if o.type == "MESH":
            o.data.validate(clean_customdata=False)
            mesh_cnt += 1
            o.data.calc_loop_triangles()
            total_tris += len(o.data.loop_triangles)
        else:
            empty_cnt += 1

    bpy.ops.export_scene.gltf(
        filepath=OUT_BUS_GLB,
        export_format="GLB",
        use_selection=True,
        export_yup=True,
        export_apply=False,
        export_texcoords=True,
        export_normals=True,
        export_attributes=True,
        export_materials="EXPORT",
        export_image_format="AUTO",
        export_lights=False,
        export_cameras=False,
    )

    # Deterministically embed & bind glTF 2.0 occlusionTexture (TEXCOORD_1 for cockpit, TEXCOORD_0 for livery_body)
    # and enforce normalTexture.scale = 0.65 on livery_body!
    patch_glb_pbr_maps(
        OUT_BUS_GLB,
        occlusion_bindings={
            "mat_interior_dash":  (COCKPIT_AO_UV2_PNG, 1, 1.0),
            "mat_dash_trim":      (COCKPIT_AO_UV2_PNG, 1, 1.0),
            "mat_swheel_leather": (COCKPIT_AO_UV2_PNG, 1, 1.0),
            "livery_body":        (BUS_BODY_AO_PNG,    0, 1.0),
        },
        normal_scales={
            "livery_body": 0.65,
        },
    )

    kb = os.path.getsize(OUT_BUS_GLB) / 1024.0
    print(f"[BUS v0.1.8] Exported {OUT_BUS_GLB}")
    print(f"[BUS v0.1.8] Meshes={mesh_cnt} | Sockets={empty_cnt} (TotalNodes={mesh_cnt + empty_cnt}) | Materials={len(mats)} | Tris={total_tris} | Size={kb:.1f} KB")
    print(f"[BUS v0.1.8] Body Breakdown: {body_stats}")
    print(f"[BUS v0.1.8] Shell Bounds: {shell_bounds}")
    return {"tris": total_tris, "mats": len(mats), "kb": kb, "meshes": mesh_cnt, "sockets": empty_cnt}, idata


def main():
    bus_info, idata = build_and_export_bus()
    if "--bus-only" not in sys.argv:
        cabin_info = build_and_export_cabin_20vip(idata)
        mod_info = build_and_export_exterior_modules()
        active_ext = (
            mod_info["mod_grille_chrome.glb"]["tris"]
            + mod_info["mod_sun_visor.glb"]["tris"]
            + mod_info["mod_led_board.glb"]["tris"]
            + 2 * mod_info["mod_rim_alcoa_front.glb"]["tris"]
            + 2 * mod_info["mod_rim_alcoa_rear.glb"]["tris"]
        )
        comb = bus_info["tris"] + cabin_info["tris"] + active_ext
        print(f"[COMBINED v0.1.8] Base={bus_info['tris']} + Cabin20VIP={cabin_info['tris']} + ExtMods={active_ext} = {comb} tris (Budget <= 92,000)")
    if "--render-audit" in sys.argv:
        render_v018_audit_previews()
    elif "--render-roof-audit" in sys.argv:
        render_v018_roof_ac_audit()


if __name__ == "__main__":
    main()
