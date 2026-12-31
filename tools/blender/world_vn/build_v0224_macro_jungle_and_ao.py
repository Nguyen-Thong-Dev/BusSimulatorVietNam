#!/usr/bin/env python3
"""v0.2.24 Pre-Release Foliage Overhaul Builder (Blender 5.3 + Lossless Binary GLB Vertex AO).

Authority: ADR-0008 Rev 6.2 / Rev 6.5 / Rev 6.6.
Runs headless in Blender 5.3 CLI:
  "C:\\Program Files\\Blender Foundation\\Blender 5.3\\blender.exe" --background --python ^
      tools/blender/world_vn/build_v0224_macro_jungle_and_ao.py

Deliverables (strictly inside Shard 1 Write Whitelist):
  1. NEW assets/world_vn/foliage/forest_vn_macro_jungle_carpet.glb
       (~42 m W x 36 m D x 16.5 m H, 220-280 tris <= 320, ground_y [0.00..0.05],
        5 trunks + 6-peak undulating rainforest carpet + dark grounded undercut skirt [0.22..0.34],
        FLOAT VEC4 COLOR_0 [0.22..1.00], +0 extra Draw Calls!)
  2. NEW assets/world_vn/foliage/shrub_vn_pass_verge_ferns_strip.glb
       (~9.5 m W x 2.6 m D x 2.05 m H, 150-210 tris <= 240, ground_y [0.00..0.05],
        single mat_foliage_mask 1-DC arching ferns + broadleaf scrub, FLOAT VEC4 COLOR_0 [0.24..1.00])
  3. UPGRADED assets/world_vn/foliage/forest_vn_hill_grove.glb (<= 320 tris)
     &        assets/world_vn/foliage/kit_vn_riverbank_treeline_grove.glb (<= 340 tris)
       (lossless grounded dark contact-shadow foliage undercut skirt + FLOAT VEC4 COLOR_0 [0.22..1.00], +0 DC)
  4. UPGRADED 5 Legacy Stage-1 Foliage GLBs with lossless FLOAT VEC4 COLOR_0 [0.26..1.00]
       (shrub_vn_bougainvillea, shrub_vn_conical_bxmd, shrub_vn_highway_hedge,
        tree_vn_coconut_palm, tree_vn_royal_palm -> 100% 32/32 foliage GLBs carry COLOR_0!)
  5. Cycles QA Sheet -> _staging/v0224_overhaul_qa/qa_macro_jungle_and_ferns.png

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

FOLIAGE_DIR = tku.FOLIAGE_DIR
QA_DIR = os.path.join(tku.REPO_ROOT, "_staging", "v0224_overhaul_qa")
QA_SHEET_PATH = os.path.join(QA_DIR, "qa_macro_jungle_and_ferns.png")

os.makedirs(FOLIAGE_DIR, exist_ok=True)
os.makedirs(QA_DIR, exist_ok=True)

# Exact full-margin UV regions on upgraded 2048x2048 vn_foliage_atlas_rgba.png (Blender V=0 bottom, V=1 top)
UV_FOL_LEAF_A = (0.014, 0.514, 0.486, 0.986)   # TL: dense rainforest hardwood micro-leaf bough
UV_FOL_LEAF_B = (0.514, 0.014, 0.986, 0.486)   # BR: delicate highland rainforest bipinnate bough
UV_FOL_PALM   = (0.510, 0.510, 0.990, 0.975)   # TR: enriched tropical palm / fern fan
UV_BARK_FULL  = (0.025, 0.020, 0.475, 0.980)   # vn_foliage_bark_albedo.jpg left rainforest bark

TEX_URI_MAP_FOL = {
    "vn_foliage_atlas_rgba.png":  "../textures/vn_foliage_atlas_rgba.png",
    "vn_foliage_bark_albedo.jpg": "../textures/vn_foliage_bark_albedo.jpg",
    "vn_foliage_bark_normal.png": "../textures/vn_foliage_bark_normal.png",
}


# ===========================================================================
# LOSSLESS BINARY GLB HELPERS (FOR FLOAT VEC4 COLOR_0 & GROUNDED SKIRT INJECTION)
# ===========================================================================

def load_glb(fp: str):
    with open(fp, "rb") as f:
        data = f.read()
    magic, ver, length = struct.unpack_from("<4sII", data, 0)
    assert magic == b"glTF" and ver == 2 and length == len(data), f"Bad GLB: {fp}"
    jl, jt = struct.unpack_from("<I4s", data, 12)
    assert jt == b"JSON"
    gltf = json.loads(data[20:20 + jl].decode("utf-8"))
    bo = 20 + jl
    bl, bt = struct.unpack_from("<I4s", data, bo)
    assert bt == b"BIN\x00"
    bin_data = bytearray(data[bo + 8:bo + 8 + bl])
    return gltf, bin_data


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


def append_acc(gltf: dict, bv_idx: int, comp_type: int, count: int, acc_type: str, mn=None, mx=None) -> int:
    acc = {"bufferView": bv_idx, "componentType": comp_type, "count": int(count), "type": acc_type}
    if mn is not None:
        acc["min"] = [float(x) for x in mn]
    if mx is not None:
        acc["max"] = [float(x) for x in mx]
    accs = gltf.setdefault("accessors", [])
    accs.append(acc)
    return len(accs) - 1


def read_acc(gltf: dict, bin_data: bytearray, acc_idx: int):
    acc = gltf["accessors"][acc_idx]
    bv = gltf["bufferViews"][acc["bufferView"]]
    off = bv.get("byteOffset", 0) + acc.get("byteOffset", 0)
    ct = acc["componentType"]
    tp = acc["type"]
    nc = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4}[tp]
    ch, sz = {5120: ("b", 1), 5121: ("B", 1), 5122: ("h", 2), 5123: ("H", 2), 5125: ("I", 4), 5126: ("f", 4)}[ct]
    stride = bv.get("byteStride") or (nc * sz)
    fmt = "<" + (ch * nc)
    out = []
    for i in range(acc["count"]):
        v = struct.unpack_from(fmt, bin_data, off + i * stride)
        out.append(v[0] if nc == 1 else v)
    return out


def patch_glb_materials(glb_path: str, mat_patches: dict) -> None:
    gltf, bin_data = load_glb(glb_path)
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
    save_glb(glb_path, gltf, bin_data)


# ===========================================================================
# BLENDER 5.3 BMESH FOLIAGE BUILDERS
# ===========================================================================

def _bm_add_quad_card_g(
    bm, center_g, size_w: float, size_h: float, normal_dir_g, up_dir_g,
    uv_rect, mat_idx: int, face_tags: list, tag: tuple,
):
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
    hw, hh = float(size_w) * 0.5, float(size_h) * 0.5
    u0, v0, u1, v1 = uv_rect
    pts = [
        c_vec - right * hw - up * hh,
        c_vec + right * hw - up * hh,
        c_vec + right * hw + up * hh,
        c_vec - right * hw + up * hh,
    ]
    vs = [bm.verts.new(p) for p in pts]
    uv_layer = bm.loops.layers.uv.verify()
    f = bm.faces.new(vs)
    f.material_index = mat_idx
    for lp, uv in zip(f.loops, ((u0, v0), (u1, v0), (u1, v1), (u0, v1))):
        lp[uv_layer].uv = uv
    face_tags.append(tag)
    return f


def _bm_add_arched_bough_2seg(
    bm, base_g, yaw_rad: float, start_pitch_deg: float, droop_deg: float,
    length_m: float, width_m: float, uv_rect, mat_idx: int,
    face_tags: list, tag: tuple, w_prof=(0.76, 1.00, 0.88),
):
    """2-segment (4 tris) curved arching rainforest bough or roadside fern frond."""
    ca, sa = math.cos(yaw_rad), math.sin(yaw_rad)
    fwd = Vector((ca, 0.0, sa))
    right = Vector((-sa, 0.0, ca))
    up = Vector((0.0, 1.0, 0.0))

    ts = (0.0, 0.50, 1.0)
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
        lift = 0.06 * w_prof[idx]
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
        face_tags.append(tag)


def _bm_add_trunk_g(bm, cx: float, cz: float, h: float, r_bot: float, r_top: float, lean_x: float, lean_z: float, segs: int = 4, mat_idx: int = 0):
    """4-sided tapered rainforest trunk seated strictly at Y = 0.00 m (8 tris!)."""
    ring0, ring1 = [], []
    for k in range(segs):
        a = 2.0 * math.pi * k / float(segs)
        ca, sa = math.cos(a), math.sin(a)
        ring0.append(bm.verts.new(tku.g2b(cx + r_bot * ca, 0.0, cz - r_bot * sa)))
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


def _apply_soft_dome_normals(obj, dome_centers_g: list, face_tags: list, upward_bias: float = 0.65) -> None:
    """Apply smooth upward+outward radial dome normals (strictly Blender Z >= +0.20 -> lush sunlit crowns!)."""
    mesh = obj.data
    mesh.polygons.foreach_set("use_smooth", [True] * len(mesh.polygons))
    mesh.update()
    centers_b = [tku.g2b(*c) for c in dome_centers_g]
    up_v = Vector((0.0, 0.0, float(upward_bias)))
    loop_nrms = [(0.0, 0.0, 1.0)] * len(mesh.loops)
    for poly in mesh.polygons:
        dome_idx, _is_skirt = face_tags[poly.index]
        cb = centers_b[dome_idx]
        pn = poly.normal.normalized() if poly.normal.length > 1e-6 else Vector((0.0, 0.0, 1.0))
        if pn.z < 0.0:
            pn = -pn
        for li in poly.loop_indices:
            vco = mesh.vertices[mesh.loops[li].vertex_index].co
            d = vco - cb
            rv = d.normalized() if d.length > 1e-5 else Vector((0.0, 0.0, 1.0))
            cn = (rv + up_v).normalized()
            fn = (pn * 0.28 + cn * 0.72).normalized()
            if fn.z < 0.20:
                fn = Vector((fn.x, fn.y, 0.20)).normalized()
            loop_nrms[li] = (fn.x, fn.y, fn.z)
    mesh.normals_split_custom_set(loop_nrms)
    mesh.update()


def _bm_to_obj(name: str, bm, mats: list, smooth: bool = True):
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


# ===========================================================================
# 1. NEW: assets/world_vn/foliage/forest_vn_macro_jungle_carpet.glb
#    (~42 m W x 36 m D x 15-17 m H, 220-280 tris <= 320, ground_y [0.00..0.05])
# ===========================================================================
def _inject_macro_carpet_ao_float(glb_path: str, domes_g: list, skirt_vert_start: int = -1, skirt_y_cut: float = 2.85) -> dict:
    """Write lossless FLOAT VEC4 COLOR_0:
       - Grounded contact-shadow foliage undercut skirt: smooth grounded [0.22..0.42]
       - Main multi-peak canopy domes: radial + vertical [0.28..1.00]
       - Bark trunks: earthy grounded [0.45..0.85]
    """
    gltf, bin_data = load_glb(glb_path)
    mats = gltf.get("materials", [])
    c_min, c_max = 9.0, -9.0

    for mesh in gltf.get("meshes", []):
        for prim in mesh.get("primitives", []):
            mi = prim.get("material", -1)
            is_mask = (0 <= mi < len(mats)) and (mats[mi].get("alphaMode") == "MASK")
            pts = read_acc(gltf, bin_data, prim["attributes"]["POSITION"])
            cols = []
            if is_mask:
                for vi, (px, py, pz) in enumerate(pts):
                    is_sk = (skirt_vert_start >= 0 and vi >= skirt_vert_start) or (py <= skirt_y_cut)
                    if is_sk and py <= 4.65:
                        # Grounded contact-shadow foliage undercut skirt: deep root shadow 0.22 -> shaded bush tips 0.44
                        t_sk = max(0.0, min(1.0, (py - 0.25) / 3.80))
                        ao = 0.22 + 0.22 * (t_sk ** 0.90)
                    else:
                        # Distance to nearest canopy dome core + vertical crown exposure
                        best_d = 999.0
                        best_top = 12.0
                        for (dx, dy, dz, rad, htop) in domes_g:
                            dist = math.sqrt(((px - dx) / rad) ** 2 + ((py - dy) / (rad * 0.65)) ** 2 + ((pz - dz) / rad) ** 2)
                            if dist < best_d:
                                best_d = dist
                                best_top = htop
                        rn = min(1.0, best_d)
                        hn = max(0.0, min(1.0, (py - 2.0) / max(2.0, best_top - 2.0)))
                        score = 0.40 * rn + 0.60 * hn
                        ao = 0.28 + 0.72 * (max(0.0, min(1.0, score)) ** 0.92)
                    c_min = min(c_min, ao)
                    c_max = max(c_max, ao)
                    cols.append((ao, ao, ao, 1.0))
            else:
                ys = [p[1] for p in pts]
                y0, y1 = min(ys), max(ys)
                for (_, py, _) in pts:
                    ht = max(0.0, min(1.0, (py - y0) / max(0.5, y1 - y0)))
                    # Grounded root contact (0.45) -> mid bole (0.85) -> shaded canopy collar (0.62)
                    ao = 0.45 + 0.40 * math.sin(ht * math.pi * 0.78)
                    cols.append((ao, ao, ao, 1.0))

            raw = b"".join(struct.pack("<ffff", *c) for c in cols)
            bv = append_bv(gltf, bin_data, raw, target=34962)
            acc = append_acc(gltf, bv, 5126, len(cols), "VEC4")
            prim["attributes"]["COLOR_0"] = acc

    save_glb(glb_path, gltf, bin_data)
    return {"min": round(c_min, 3), "max": round(c_max, 3), "span": round(c_max - c_min, 3)}


def build_01_macro_jungle_carpet() -> dict:
    tku.clear_blender_scene()

    m_bark = tku.make_external_pbr_mat(
        "mat_foliage_bark",
        albedo_path="vn_foliage_bark_albedo.jpg",
        normal_path="vn_foliage_bark_normal.png",
        roughness=0.88,
        metallic=0.0,
        double_sided=False,
        normal_strength=0.45,
    )
    m_canopy = tku.make_external_pbr_mat(
        "mat_foliage_mask",
        albedo_path="vn_foliage_atlas_rgba.png",
        roughness=0.82,
        metallic=0.0,
        alpha_mask=True,
        double_sided=True,
    )

    bm_trunks = bmesh.new()
    bm_canopy = bmesh.new()
    face_tags = []

    # 6 distinct organic mountain rainforest crown domes spanning ~42 m W x 36 m D x 16.5 m H!
    # Lowered canopy cores so foliage cascades seamlessly from 16.5 m peaks down into the understory skirt!
    # (cx, core_y, cz, rad_xz, peak_h, has_trunk, trunk_h, r_bot)
    domes = [
        (  0.0,  7.4, -1.0, 11.4, 16.4, True,   9.2, 0.52),  # 0: Central emergent rainforest giant (16.4 m)
        (-11.8,  6.2, -7.2,  9.8, 14.2, True,   7.6, 0.44),  # 1: NW mountain ridge canopy (14.2 m)
        (+12.2,  5.9, -6.8,  9.8, 13.6, True,   7.2, 0.42),  # 2: NE mountain ridge canopy (13.6 m)
        (-11.2,  5.0, +7.2,  9.6, 11.8, True,   6.0, 0.40),  # 3: SW hillside canopy (11.8 m)
        (+11.4,  4.8, +7.0,  9.4, 11.2, True,   5.6, 0.38),  # 4: SE hillside canopy (11.2 m)
        (  0.4,  4.4, +8.8,  9.0, 10.2, False,  0.0, 0.00),  # 5: Front valley shelf dome (10.2 m)
    ]
    dome_centers_g = [(d[0], d[1], d[2]) for d in domes]
    domes_ao = [(d[0], d[1], d[2], d[3], d[4]) for d in domes]

    # A. 5 sturdy low-poly dark bark trunks grounded strictly at Y = 0.00 m (5 x 8 = 40 tris!)
    for idx, (cx, _cy, cz, _rad, _pk, has_tr, th, rb) in enumerate(domes):
        if has_tr:
            lx = 0.55 * math.sin(idx * 2.1 + 0.5)
            lz = 0.45 * math.cos(idx * 1.7 + 0.3)
            _bm_add_trunk_g(bm_trunks, cx, cz, th, rb, rb * 0.48, lx, lz, segs=4, mat_idx=0)

    # B. 20 large undulating multi-height domed rainforest canopy boughs (20 x 4 = 80 tris)
    #    + 50 overlapping volumetric crown & cascading lower-eave cards (50 x 2 = 100 tris) = 180 canopy tris!
    for di, (cx, cy, cz, rad, peak_h, _, _, _) in enumerate(domes):
        # 3-4 sweeping 2-seg umbrella canopy arms per dome radiating outward & drooping down to mid-skirt!
        n_arms = 4 if di in (0, 1) else 3
        for ai in range(n_arms):
            yaw = (2.0 * math.pi * ai / float(n_arms)) + di * 0.85
            uv_pick = UV_FOL_LEAF_A if ((di + ai) % 2 == 0) else UV_FOL_LEAF_B
            _bm_add_arched_bough_2seg(
                bm_canopy,
                base_g=(cx, peak_h - 4.8, cz),
                yaw_rad=yaw,
                start_pitch_deg=28.0 + 7.0 * (ai % 2),
                droop_deg=68.0,
                length_m=rad * 1.08,
                width_m=rad * 1.18,
                uv_rect=uv_pick,
                mat_idx=0,
                face_tags=face_tags,
                tag=(di, False),
                w_prof=(0.82, 1.00, 0.88),
            )

        # 8-9 crossing oblique dome & cascading eave cards per crown peak (zero flat horizontal pancakes!)
        n_cards = 9 if di in (0, 1) else 8
        for ci in range(n_cards):
            az = (2.0 * math.pi * ci / float(n_cards)) + di * 1.13 + 0.25 * math.sin(ci * 2.1)
            ca, sa = math.cos(az), math.sin(az)
            if ci == 0:
                # Gently tilted crown crest card (~32 deg tilt so no sharp horizontal knife-edge!)
                px, py, pz = cx + ca * 1.1, peak_h - 2.4, cz + sa * 1.1
                n_dir = (0.50 * ca, 0.84, 0.50 * sa)
                sw, sh = rad * 1.24, rad * 1.08
            elif ci % 3 == 1:
                # Cascading lower-eave bough card bridging seamlessly from Y ~ 2.0 m to mid crown!
                r_off = rad * 0.68
                px = cx + ca * r_off
                pz = cz + sa * r_off
                py = cy * 0.68 + 0.8
                n_dir = (ca * 0.88, 0.44, sa * 0.88)
                sw = rad * 1.12
                sh = (peak_h - 1.6) * 0.68
            else:
                r_off = rad * (0.46 + 0.18 * (ci % 2))
                px = cx + ca * r_off
                pz = cz + sa * r_off
                py = cy + (peak_h - cy) * (0.18 + 0.36 * ((ci % 3) / 2.0))
                n_dir = (ca * 0.80, 0.58, sa * 0.80)
                sw = rad * (1.16 + 0.12 * (ci % 2))
                sh = (peak_h - 1.8) * 0.84
            uv_pick = UV_FOL_LEAF_A if ((di + ci) % 2 == 0) else UV_FOL_LEAF_B
            _bm_add_quad_card_g(
                bm_canopy, (px, py, pz), size_w=sw, size_h=sh,
                normal_dir_g=n_dir, up_dir_g=(0.0, 1.0, 0.0),
                uv_rect=uv_pick, mat_idx=0, face_tags=face_tags, tag=(di, False),
            )

    # C. Grounded Dark Contact-Shadow Foliage Undercut Skirt (16 full-bodied understory bush cards = 32 tris!)
    #    Natural 1.6:1 leaf aspect (sw ~ 7.5 m, sh ~ 4.4 m, Y = 0.25..4.6 m) tucked INSIDE the canopy eaves
    #    with ZERO detached stray cards & ZERO thin collar gap! Same mat_foliage_mask (+0 extra Draw Calls!)
    skirt_pts = [
        (  0.0, 2.25, -0.8, 8.8, 4.6, 0), (-10.8, 2.20, -6.6, 8.2, 4.4, 1),
        (+11.0, 2.20, -6.2, 8.2, 4.4, 2), (-10.2, 2.15, +6.6, 8.2, 4.4, 3),
        (+10.4, 2.15, +6.4, 8.2, 4.4, 4), (  0.4, 2.15, +8.2, 8.4, 4.4, 5),
        (-13.8, 2.05, -0.4, 7.8, 4.2, 1), (+14.0, 2.05, -0.2, 7.8, 4.2, 2),
        (  0.0, 2.10, -9.8, 8.4, 4.4, 0), ( -5.8, 2.25,  0.4, 8.2, 4.5, 0),
        ( +6.0, 2.25,  0.4, 8.2, 4.5, 0), ( -5.8, 2.10, -8.8, 7.8, 4.2, 1),
        ( +6.0, 2.10, -8.6, 7.8, 4.2, 2), ( -6.2, 2.10, +9.6, 7.8, 4.2, 3),
        ( +6.2, 2.10, +9.4, 7.8, 4.2, 4), (  0.2, 2.10, +11.4, 8.0, 4.2, 5),
    ]
    for si, (sx, sy, sz, sw, sh, di) in enumerate(skirt_pts):
        ang = math.atan2(sz, sx) + (0.35 if (si % 2 == 0) else -0.35) if (abs(sx) + abs(sz) > 0.5) else (si * 0.9)
        ca, sa = math.cos(ang), math.sin(ang)
        _bm_add_quad_card_g(
            bm_canopy, (sx, sy, sz), size_w=sw, size_h=sh,
            normal_dir_g=(ca * 0.86, 0.48, sa * 0.86), up_dir_g=(0.0, 1.0, 0.0),
            uv_rect=UV_FOL_LEAF_A if (si % 2 == 0) else UV_FOL_LEAF_B,
            mat_idx=0, face_tags=face_tags, tag=(di, True),
        )

    # Clamp exact bounding envelope: ~42.0 m W (X in [-21..+21]), 36.0 m D (Z in [-18..+18]), Y in [0.00..16.55]
    for v in bm_trunks.verts:
        v.co.z = max(0.0, v.co.z)
    for v in bm_canopy.verts:
        v.co.x = max(-21.0, min(21.0, v.co.x))
        v.co.y = max(-18.0, min(18.0, v.co.y))
        v.co.z = max(0.25, min(16.55, v.co.z))

    trunks_obj = _bm_to_obj("Forest_VN_MacroJungleCarpet_Trunks", bm_trunks, [m_bark], smooth=True)
    canopy_obj = _bm_to_obj("Forest_VN_MacroJungleCarpet_Canopy", bm_canopy, [m_canopy], smooth=True)
    _apply_soft_dome_normals(canopy_obj, dome_centers_g, face_tags, upward_bias=0.68)

    out_path = os.path.join(FOLIAGE_DIR, "forest_vn_macro_jungle_carpet.glb")
    res = tku.export_toe3_glb(
        [trunks_obj, canopy_obj],
        out_path,
        tex_uri_map=TEX_URI_MAP_FOL,
        foliage_mats={"mat_foliage_mask": 0.38},
    )
    patch_glb_materials(
        out_path,
        {
            "mat_foliage_bark": {"baseColorFactor": [0.74, 0.72, 0.68, 1.0], "roughnessFactor": 0.88, "normalScale": 0.45},
            "mat_foliage_mask": {"baseColorFactor": [0.78, 0.82, 0.74, 1.0], "roughnessFactor": 0.82},
        },
    )
    ao = _inject_macro_carpet_ao_float(out_path, domes_ao, skirt_y_cut=3.20)
    res["bytes"] = os.path.getsize(out_path)
    res["color_0_luma"] = ao
    assert 220 <= res["tris"] <= 280, f"forest_vn_macro_jungle_carpet tris={res['tris']} outside [220..280]"
    assert 0.0 <= res["aabb"]["y"][0] <= 0.05, f"forest_vn_macro_jungle_carpet y_min={res['aabb']['y'][0]}"
    print(f"  [MACRO_CARPET] tris={res['tris']} (220..280) | {res['bytes']/1024:.1f} KB | "
          f"AABB={res['aabb']} | COLOR_0={ao}")
    return res


# ===========================================================================
# 2. NEW: assets/world_vn/foliage/shrub_vn_pass_verge_ferns_strip.glb
#    (~9.5 m W x 2.6 m D x 1.6-2.2 m H, 150-210 tris <= 240, 1 DC, ground_y [0.00..0.05])
# ===========================================================================
def _inject_verge_ferns_ao_float(glb_path: str, ao_min: float = 0.24, ao_max: float = 1.00) -> dict:
    gltf, bin_data = load_glb(glb_path)
    c_min, c_max = 9.0, -9.0
    for mesh in gltf.get("meshes", []):
        for prim in mesh.get("primitives", []):
            pts = read_acc(gltf, bin_data, prim["attributes"]["POSITION"])
            ys = [p[1] for p in pts]
            y0, y1 = min(ys), max(ys)
            zs = [abs(p[2]) for p in pts]
            zmax = max(0.5, max(zs))
            cols = []
            for (px, py, pz) in pts:
                hn = max(0.0, min(1.0, (py - y0) / max(0.3, y1 - y0)))
                zn = min(1.0, abs(pz) / zmax)
                # Deep dark root contact at Y=0 (0.24) -> lush sunlit arching frond tips (0.96..1.00)
                t = max(0.0, min(1.0, 0.78 * hn + 0.22 * zn))
                ao = ao_min + (ao_max - ao_min) * (t ** 0.90)
                c_min = min(c_min, ao)
                c_max = max(c_max, ao)
                cols.append((ao, ao, ao, 1.0))
            raw = b"".join(struct.pack("<ffff", *c) for c in cols)
            bv = append_bv(gltf, bin_data, raw, target=34962)
            acc = append_acc(gltf, bv, 5126, len(cols), "VEC4")
            prim["attributes"]["COLOR_0"] = acc
    save_glb(glb_path, gltf, bin_data)
    return {"min": round(c_min, 3), "max": round(c_max, 3), "span": round(c_max - c_min, 3)}


def build_02_pass_verge_ferns_strip() -> dict:
    tku.clear_blender_scene()

    m_fol = tku.make_external_pbr_mat(
        "mat_foliage_mask",
        albedo_path="vn_foliage_atlas_rgba.png",
        roughness=0.82,
        metallic=0.0,
        alpha_mask=True,
        double_sided=True,
    )

    bm = bmesh.new()
    face_tags = []
    # 5 clump anchors along the 9.5 m roadside strip (X = -3.8, -1.9, 0.0, +1.9, +3.8)
    clump_xs = (-3.80, -1.90, 0.00, +1.90, +3.80)
    clump_centers_g = [(cx, 0.65, 0.0) for cx in clump_xs]

    # A. 26 gracefully arching 2-segment tropical fern / elephant-grass fronds (26 x 4 = 104 tris!)
    for ci, cx in enumerate(clump_xs):
        n_f = 6 if ci == 2 else 5
        for fi in range(n_f):
            # Fan fronds outward across both +Z (over guardrail/V-drain) and -Z (up hillside) & along X!
            yaw = (2.0 * math.pi * fi / float(n_f)) + ci * 0.72 + 0.25 * math.sin(fi * 1.9)
            ca, sa = math.cos(yaw), math.sin(yaw)
            bx = cx + ca * 0.22
            bz = sa * 0.18
            _bm_add_arched_bough_2seg(
                bm,
                base_g=(bx, 0.00, bz),
                yaw_rad=yaw,
                start_pitch_deg=44.0 + 12.0 * (fi % 2),
                droop_deg=72.0 + 8.0 * (ci % 2),
                length_m=1.78 + 0.22 * ((ci + fi) % 3),
                width_m=1.22 + 0.14 * (fi % 2),
                uv_rect=UV_FOL_PALM,
                mat_idx=0,
                face_tags=face_tags,
                tag=(ci, False),
                w_prof=(0.74, 1.00, 0.90),
            )

    # B. 38 dense crossing low tropical broadleaf scrub cards (38 x 2 = 76 tris -> total 180 tris!)
    for k in range(38):
        frac = (k + 0.5) / 38.0
        px = -4.35 + 8.70 * frac + 0.16 * math.sin(k * 2.7)
        pz = 0.58 * math.sin(k * 1.85 + 0.4)
        py = 0.62 + 0.46 * (0.5 + 0.5 * math.cos(k * 2.3))
        az = k * 1.37
        ca, sa = math.cos(az), math.sin(az)
        sw = 1.65 + 0.35 * (k % 3) * 0.5
        sh = 1.30 + 0.38 * ((k + 1) % 3) * 0.5
        ci = min(len(clump_xs) - 1, int(frac * len(clump_xs)))
        _bm_add_quad_card_g(
            bm, (px, py, pz), size_w=sw, size_h=sh,
            normal_dir_g=(ca * 0.80, 0.46, sa * 0.80), up_dir_g=(0.0, 1.0, 0.0),
            uv_rect=UV_FOL_LEAF_A if (k % 2 == 0) else UV_FOL_LEAF_B,
            mat_idx=0, face_tags=face_tags, tag=(ci, False),
        )

    # Enforce exact envelope: ~9.5 m W (X in [-4.75..+4.75]), 2.6 m D (Z in [-1.30..+1.30]), Y in [0.00..2.08 m]
    for v in bm.verts:
        v.co.x = max(-4.75, min(4.75, v.co.x))
        v.co.y = max(-1.30, min(1.30, v.co.y))
        v.co.z = max(0.00, min(2.08, v.co.z))

    obj = _bm_to_obj("Shrub_VN_Pass_VergeFernsStrip", bm, [m_fol], smooth=True)
    _apply_soft_dome_normals(obj, clump_centers_g, face_tags, upward_bias=0.72)

    out_path = os.path.join(FOLIAGE_DIR, "shrub_vn_pass_verge_ferns_strip.glb")
    res = tku.export_toe3_glb(
        [obj],
        out_path,
        tex_uri_map=TEX_URI_MAP_FOL,
        foliage_mats={"mat_foliage_mask": 0.35},
    )
    patch_glb_materials(
        out_path,
        {
            "mat_foliage_mask": {"baseColorFactor": [0.78, 0.82, 0.74, 1.0], "roughnessFactor": 0.82},
        },
    )
    ao = _inject_verge_ferns_ao_float(out_path, ao_min=0.24, ao_max=1.00)
    res["bytes"] = os.path.getsize(out_path)
    res["color_0_luma"] = ao
    assert 150 <= res["tris"] <= 210, f"shrub_vn_pass_verge_ferns_strip tris={res['tris']} outside [150..210]"
    assert 0.0 <= res["aabb"]["y"][0] <= 0.05, f"shrub_vn_pass_verge_ferns_strip y_min={res['aabb']['y'][0]}"
    print(f"  [VERGE_FERNS]  tris={res['tris']} (150..210) | {res['bytes']/1024:.1f} KB | "
          f"AABB={res['aabb']} | COLOR_0={ao}")
    return res


# ===========================================================================
# 3. UPGRADE EXISTING GROVES (hill_grove & riverbank_treeline_grove) WITH
#    GROUNDED DARK CONTACT-SHADOW UNDERCUT SKIRT (+0 DC!) & DEEP COLOR_0 [0.22..1.00]
# ===========================================================================
def upgrade_grove_with_grounded_skirt_and_ao(rel: str, n_skirt_quads: int, max_tris_cap: int) -> dict:
    fp = os.path.join(tku.WORLD_VN_DIR, *rel.split("/"))
    gltf, bin_data = load_glb(fp)
    mats = gltf.get("materials", [])

    # Locate the MASK canopy primitive and check existing tri count
    total_tris = 0
    mask_prim = None
    for mesh in gltf.get("meshes", []):
        for prim in mesh.get("primitives", []):
            mi = prim.get("material", -1)
            tc = gltf["accessors"][prim["indices"]]["count"] // 3 if "indices" in prim else gltf["accessors"][prim["attributes"]["POSITION"]]["count"] // 3
            total_tris += tc
            if 0 <= mi < len(mats) and mats[mi].get("alphaMode") == "MASK":
                mask_prim = prim

    assert mask_prim is not None, f"Missing MASK primitive in {rel}"

    # Check if already upgraded (idempotent: only append skirt if current total_tris + 2*n_skirt <= max_tris_cap and no skirt yet)
    pts_canopy = read_acc(gltf, bin_data, mask_prim["attributes"]["POSITION"])
    nrms_canopy = read_acc(gltf, bin_data, mask_prim["attributes"]["NORMAL"])
    uvs_canopy = read_acc(gltf, bin_data, mask_prim["attributes"]["TEXCOORD_0"])
    has_tan = "TANGENT" in mask_prim["attributes"]
    tans_canopy = read_acc(gltf, bin_data, mask_prim["attributes"]["TANGENT"]) if has_tan else None
    idxs_canopy = read_acc(gltf, bin_data, mask_prim["indices"]) if "indices" in mask_prim else list(range(len(pts_canopy)))

    xs = [p[0] for p in pts_canopy]
    ys = [p[1] for p in pts_canopy]
    zs = [p[2] for p in pts_canopy]
    x_lo, x_hi = min(xs), max(xs)
    z_lo, z_hi = min(zs), max(zs)
    cx, cz = 0.5 * (x_lo + x_hi), 0.5 * (z_lo + z_hi)
    rx = max(2.0, 0.5 * (x_hi - x_lo))
    rz = max(2.0, 0.5 * (z_hi - z_lo))

    orig_vert_count = len(pts_canopy)
    # Only append undercut skirt if total_tris has headroom (idempotent across reruns!)
    skirt_vert_start = orig_vert_count
    if total_tris + 2 * n_skirt_quads <= max_tris_cap:
        new_pts = list(pts_canopy)
        new_nrms = list(nrms_canopy)
        new_uvs = list(uvs_canopy)
        new_tans = list(tans_canopy) if has_tan else None
        new_idxs = list(idxs_canopy)

        # Place n_skirt_quads natural lush understory bush cards at Y = 0.25..3.10 m hugging the grove trunks!
        for k in range(n_skirt_quads):
            az = (2.0 * math.pi * k / float(n_skirt_quads)) + 0.22
            ca, sa = math.cos(az), math.sin(az)
            r_f = 0.60 if (k % 2 == 0) else 0.30
            px = cx + ca * rx * r_f
            pz = cz + sa * rz * r_f
            py = 1.65 if (k % 2 == 0) else 1.85
            # Natural bush aspect ratio (width ~ 5.0..5.8 m, height ~ 2.7..3.0 m -> Y in [0.25..3.35])
            hw = 2.85 if (k % 2 == 0) else 2.50
            hh = 1.40 if (k % 2 == 0) else 1.50
            yaw_off = 0.32 if (k % 3 == 0) else (-0.28 if (k % 3 == 1) else 0.0)
            ca2, sa2 = math.cos(az + yaw_off), math.sin(az + yaw_off)
            tx, tz = -sa2, ca2  # tangent right
            # Upward-blended bush normal so leaves catch filtered canopy light cleanly
            nx, ny, nz = ca2 * 0.72, 0.69, sa2 * 0.72
            nl = math.sqrt(nx * nx + ny * ny + nz * nz)
            nx, ny, nz = nx / nl, ny / nl, nz / nl

            # glTF V=0 is top, V=1 is bottom -> TL Leaf A: u=[0.015..0.485], v=[0.015..0.485]; BR Leaf B: u=[0.515..0.985], v=[0.515..0.985]
            if k % 2 == 0:
                u0, v0, u1, v1 = 0.015, 0.485, 0.485, 0.015
            else:
                u0, v0, u1, v1 = 0.515, 0.985, 0.985, 0.515

            base_i = len(new_pts)
            q_pts = [
                (max(x_lo, min(x_hi, px - tx * hw)), max(0.25, py - hh), max(z_lo, min(z_hi, pz - tz * hw))),
                (max(x_lo, min(x_hi, px + tx * hw)), max(0.25, py - hh), max(z_lo, min(z_hi, pz + tz * hw))),
                (max(x_lo, min(x_hi, px + tx * hw)), py + hh, max(z_lo, min(z_hi, pz + tz * hw))),
                (max(x_lo, min(x_hi, px - tx * hw)), py + hh, max(z_lo, min(z_hi, pz - tz * hw))),
            ]
            q_uvs = [(u0, v0), (u1, v0), (u1, v1), (u0, v1)]
            for qp, quv in zip(q_pts, q_uvs):
                new_pts.append(qp)
                new_nrms.append((nx, ny, nz))
                new_uvs.append(quv)
                if has_tan:
                    new_tans.append((tx, 0.0, tz, 1.0))
            new_idxs.extend([base_i, base_i + 1, base_i + 2, base_i, base_i + 2, base_i + 3])

        # Write expanded POSITION, NORMAL, TEXCOORD_0, optional TANGENT, and indices back to mask_prim
        p_raw = b"".join(struct.pack("<fff", *p) for p in new_pts)
        p_min = [min(p[i] for p in new_pts) for i in range(3)]
        p_max = [max(p[i] for p in new_pts) for i in range(3)]
        mask_prim["attributes"]["POSITION"] = append_acc(gltf, append_bv(gltf, bin_data, p_raw, 34962), 5126, len(new_pts), "VEC3", p_min, p_max)

        n_raw = b"".join(struct.pack("<fff", *n) for n in new_nrms)
        mask_prim["attributes"]["NORMAL"] = append_acc(gltf, append_bv(gltf, bin_data, n_raw, 34962), 5126, len(new_nrms), "VEC3")

        uv_raw = b"".join(struct.pack("<ff", *u) for u in new_uvs)
        mask_prim["attributes"]["TEXCOORD_0"] = append_acc(gltf, append_bv(gltf, bin_data, uv_raw, 34962), 5126, len(new_uvs), "VEC2")

        if has_tan:
            t_raw = b"".join(struct.pack("<ffff", *t) for t in new_tans)
            mask_prim["attributes"]["TANGENT"] = append_acc(gltf, append_bv(gltf, bin_data, t_raw, 34962), 5126, len(new_tans), "VEC4")

        idx_fmt = "<H" if len(new_pts) < 65535 else "<I"
        idx_ct = 5123 if len(new_pts) < 65535 else 5125
        i_raw = b"".join(struct.pack(idx_fmt, i) for i in new_idxs)
        mask_prim["indices"] = append_acc(gltf, append_bv(gltf, bin_data, i_raw, 34963), idx_ct, len(new_idxs), "SCALAR")

    # Bake deep radial + vertical FLOAT VEC4 COLOR_0 across ALL primitives ([0.22..1.00] canopy, [0.45..0.85] bark)
    c_min, c_max = 9.0, -9.0
    final_tris = 0
    for mesh in gltf.get("meshes", []):
        for prim in mesh.get("primitives", []):
            mi = prim.get("material", -1)
            is_mask = (0 <= mi < len(mats)) and (mats[mi].get("alphaMode") == "MASK")
            pts = read_acc(gltf, bin_data, prim["attributes"]["POSITION"])
            tc = gltf["accessors"][prim["indices"]]["count"] // 3 if "indices" in prim else len(pts) // 3
            final_tris += tc
            cols = []
            if is_mask:
                cy_c = sum(p[1] for p in pts[:skirt_vert_start]) / max(1, skirt_vert_start)
                ry_c = max(1.5, max(abs(p[1] - cy_c) for p in pts[:skirt_vert_start]))
                ylo_c = min(p[1] for p in pts[:skirt_vert_start])
                yhi_c = max(p[1] for p in pts[:skirt_vert_start])
                for vi, (px, py, pz) in enumerate(pts):
                    if vi >= skirt_vert_start or py < 2.60:
                        # Grounded shaded understory skirt: root contact 0.24 -> shaded bush crown 0.48
                        tsk = max(0.0, min(1.0, (py - 0.25) / 2.85))
                        ao = 0.24 + 0.24 * tsk
                    else:
                        rn = min(1.0, math.sqrt(((px - cx) / rx) ** 2 + ((py - cy_c) / ry_c) ** 2 + ((pz - cz) / rz) ** 2))
                        hn = max(0.0, min(1.0, (py - ylo_c) / max(1.0, yhi_c - ylo_c)))
                        score = 0.45 * rn + 0.55 * hn
                        ao = 0.28 + 0.72 * (max(0.0, min(1.0, score)) ** 0.95)
                    c_min = min(c_min, ao)
                    c_max = max(c_max, ao)
                    cols.append((ao, ao, ao, 1.0))
            else:
                ys_b = [p[1] for p in pts]
                yb0, yb1 = min(ys_b), max(ys_b)
                for (_, py, _) in pts:
                    ht = max(0.0, min(1.0, (py - yb0) / max(0.5, yb1 - yb0)))
                    ao = 0.45 + 0.40 * math.sin(ht * math.pi * 0.78)
                    cols.append((ao, ao, ao, 1.0))

            c_raw = b"".join(struct.pack("<ffff", *c) for c in cols)
            prim["attributes"]["COLOR_0"] = append_acc(gltf, append_bv(gltf, bin_data, c_raw, 34962), 5126, len(cols), "VEC4")

    save_glb(fp, gltf, bin_data)
    kb = round(os.path.getsize(fp) / 1024.0, 1)
    assert final_tris <= max_tris_cap, f"{rel} tris={final_tris} > {max_tris_cap}"
    print(f"  [GROVE+SKIRT]  {rel:44s} | tris={final_tris:3d}/{max_tris_cap} | {kb:5.1f} KB | COLOR_0=[{c_min:.2f}..{c_max:.2f}]")
    return {"path": fp, "tris": final_tris, "kb": kb, "ao": (round(c_min, 3), round(c_max, 3))}


# ===========================================================================
# 4. LOSSLESS COLOR_0 VERTEX AO ([0.26..1.00]) ON REMAINING 5 LEGACY FOLIAGE GLBs
# ===========================================================================
def bake_legacy_foliage_ao(rel: str, ao_min: float = 0.26, ao_max: float = 1.00) -> dict:
    fp = os.path.join(tku.WORLD_VN_DIR, *rel.split("/"))
    gltf, bin_data = load_glb(fp)
    mats = gltf.get("materials", [])

    canopy_pts = []
    for mesh in gltf.get("meshes", []):
        for prim in mesh.get("primitives", []):
            mi = prim.get("material", -1)
            if 0 <= mi < len(mats) and mats[mi].get("alphaMode") == "MASK":
                canopy_pts.extend(read_acc(gltf, bin_data, prim["attributes"]["POSITION"]))
    assert canopy_pts, f"No MASK canopy in {rel}"

    cx = sum(p[0] for p in canopy_pts) / len(canopy_pts)
    cy = sum(p[1] for p in canopy_pts) / len(canopy_pts)
    cz = sum(p[2] for p in canopy_pts) / len(canopy_pts)
    rx = max(0.45, max(abs(p[0] - cx) for p in canopy_pts))
    ry = max(0.45, max(abs(p[1] - cy) for p in canopy_pts))
    rz = max(0.45, max(abs(p[2] - cz) for p in canopy_pts))
    ylo = min(p[1] for p in canopy_pts)
    yhi = max(p[1] for p in canopy_pts)

    raws = []
    for (px, py, pz) in canopy_pts:
        rn = min(1.0, math.sqrt(((px - cx) / rx) ** 2 + ((py - cy) / ry) ** 2 + ((pz - cz) / rz) ** 2))
        hn = max(0.0, min(1.0, (py - ylo) / max(0.25, yhi - ylo)))
        raws.append(0.48 * rn + 0.52 * hn)
    r_lo, r_hi = min(raws), max(raws)

    c_min, c_max = 9.0, -9.0
    total_tris = 0
    for mesh in gltf.get("meshes", []):
        for prim in mesh.get("primitives", []):
            mi = prim.get("material", -1)
            is_mask = (0 <= mi < len(mats)) and (mats[mi].get("alphaMode") == "MASK")
            pts = read_acc(gltf, bin_data, prim["attributes"]["POSITION"])
            tc = gltf["accessors"][prim["indices"]]["count"] // 3 if "indices" in prim else len(pts) // 3
            total_tris += tc
            cols = []
            if is_mask:
                for (px, py, pz) in pts:
                    rn = min(1.0, math.sqrt(((px - cx) / rx) ** 2 + ((py - cy) / ry) ** 2 + ((pz - cz) / rz) ** 2))
                    hn = max(0.0, min(1.0, (py - ylo) / max(0.25, yhi - ylo)))
                    sc = 0.48 * rn + 0.52 * hn
                    t = max(0.0, min(1.0, (sc - r_lo) / max(0.05, r_hi - r_lo)))
                    ao = ao_min + (ao_max - ao_min) * (t ** 1.02)
                    c_min = min(c_min, ao)
                    c_max = max(c_max, ao)
                    cols.append((ao, ao, ao, 1.0))
            else:
                ys = [p[1] for p in pts]
                y0, y1 = min(ys), max(ys)
                for (_, py, _) in pts:
                    ht = max(0.0, min(1.0, (py - y0) / max(0.3, y1 - y0)))
                    ao = 0.55 + 0.37 * math.sin(ht * math.pi * 0.80)
                    cols.append((ao, ao, ao, 1.0))

            c_raw = b"".join(struct.pack("<ffff", *c) for c in cols)
            prim["attributes"]["COLOR_0"] = append_acc(gltf, append_bv(gltf, bin_data, c_raw, 34962), 5126, len(cols), "VEC4")

    save_glb(fp, gltf, bin_data)
    kb = round(os.path.getsize(fp) / 1024.0, 1)
    print(f"  [LEGACY_AO]    {rel:44s} | tris={total_tris:3d}     | {kb:5.1f} KB | COLOR_0=[{c_min:.2f}..{c_max:.2f}]")
    return {"path": fp, "tris": total_tris, "kb": kb, "ao": (round(c_min, 3), round(c_max, 3))}


# ===========================================================================
# 5. CYCLES VISUAL QA CONTACT SHEET (_staging/v0224_overhaul_qa/qa_macro_jungle_and_ferns.png)
# ===========================================================================
def _setup_cycles(scene, w: int, h: int, samples: int = 24):
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = int(samples)
    scene.cycles.use_denoising = True
    scene.cycles.max_bounces = 4
    scene.cycles.diffuse_bounces = 2
    scene.cycles.glossy_bounces = 1
    scene.cycles.transparent_max_bounces = 14
    scene.render.resolution_x = w
    scene.render.resolution_y = h
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    scene.view_settings.view_transform = "AgX"
    scene.view_settings.exposure = 0.0

    if scene.world is None:
        scene.world = bpy.data.worlds.new("QA_World")
    w_obj = scene.world
    if w_obj.node_tree is None:
        w_obj.use_nodes = True
    nt = w_obj.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputWorld")
    bg = nt.nodes.new("ShaderNodeBackground")
    sky = nt.nodes.new("ShaderNodeTexSky")
    for st in ("MULTIPLE_SCATTERING", "SINGLE_SCATTERING", "HOSEK_WILKIE", "NISHITA"):
        try:
            sky.sky_type = st
            break
        except Exception:
            continue
    if hasattr(sky, "sun_disc"):
        sky.sun_disc = False
    if hasattr(sky, "sun_elevation"):
        sky.sun_elevation = math.radians(40.0)
    if hasattr(sky, "sun_rotation"):
        sky.sun_rotation = math.radians(30.0)
    bg.inputs["Strength"].default_value = 0.62
    nt.links.new(sky.outputs["Color"], bg.inputs["Color"])
    nt.links.new(bg.outputs["Background"], out.inputs["Surface"])


def _patch_cycles_foliage_preview():
    for mat in bpy.data.materials:
        if mat.node_tree is None:
            continue
        bsdf = next((n for n in mat.node_tree.nodes if n.type == "BSDF_PRINCIPLED"), None)
        if bsdf is None:
            continue
        if "mask" in mat.name.lower() or not mat.use_backface_culling:
            if "Specular IOR Level" in bsdf.inputs:
                bsdf.inputs["Specular IOR Level"].default_value = 0.14


def render_macro_qa_sheet() -> None:
    p_carpet = os.path.join(FOLIAGE_DIR, "forest_vn_macro_jungle_carpet.glb")
    p_ferns  = os.path.join(FOLIAGE_DIR, "shrub_vn_pass_verge_ferns_strip.glb")
    p_hill   = os.path.join(FOLIAGE_DIR, "forest_vn_hill_grove.glb")
    p_river  = os.path.join(FOLIAGE_DIR, "kit_vn_riverbank_treeline_grove.glb")
    p_rpalm  = os.path.join(FOLIAGE_DIR, "tree_vn_royal_palm.glb")
    p_cpalm  = os.path.join(FOLIAGE_DIR, "tree_vn_coconut_palm.glb")
    p_boug   = os.path.join(FOLIAGE_DIR, "shrub_vn_bougainvillea.glb")
    p_hedge  = os.path.join(FOLIAGE_DIR, "shrub_vn_highway_hedge.glb")
    p_conic  = os.path.join(FOLIAGE_DIR, "shrub_vn_conical_bxmd.glb")

    entries = [
        # TL: NEW 42x36x16.5 m Macro Jungle Carpet (oblique mountain angle showing 6 peaks + grounded contact skirt!)
        {
            "items": [{"path": p_carpet, "loc_g": (0.0, 0.0, 0.0), "yaw_deg": 0.0}],
            "cam_g": (34.0, 14.5, 42.0), "tgt_g": (0.0, 6.2, 0.0), "lens": 34.0,
            "ground": (0.13, 0.11, 0.08),
        },
        # TR: NEW 9.5 m Pass Verge Ferns Strip close-up (verifying arching ferns + dense scrub + base-to-tip AO!)
        {
            "items": [{"path": p_ferns, "loc_g": (0.0, 0.0, 0.0), "yaw_deg": 0.0}],
            "cam_g": (5.2, 2.2, 7.6), "tgt_g": (0.0, 0.9, 0.0), "lens": 36.0,
            "ground": (0.15, 0.13, 0.10),
        },
        # BL: UPGRADED forest_vn_hill_grove & kit_vn_riverbank_treeline_grove (with dark undercut skirts + 2048 atlas!)
        {
            "items": [
                {"path": p_hill,  "loc_g": (-13.5, 0.0, 0.0), "yaw_deg": 15.0},
                {"path": p_river, "loc_g": (+14.5, 0.0, 0.0), "yaw_deg": -10.0},
            ],
            "cam_g": (2.0, 11.5, 42.0), "tgt_g": (0.5, 5.2, 0.0), "lens": 34.0,
            "ground": (0.14, 0.14, 0.10),
        },
        # BR: UPGRADED 5 Legacy Stage-1 Foliage GLBs (verifying COLOR_0 AO + enriched palms/bougainvillea!)
        {
            "items": [
                {"path": p_rpalm, "loc_g": (-6.5, 0.0, -1.5), "yaw_deg": 0.0},
                {"path": p_cpalm, "loc_g": (+6.5, 0.0, -1.5), "yaw_deg": 20.0},
                {"path": p_hedge, "loc_g": ( 0.0, 0.0, +1.5), "yaw_deg": 0.0},
                {"path": p_boug,  "loc_g": (-4.0, 0.0, +3.5), "yaw_deg": 10.0},
                {"path": p_conic, "loc_g": (+4.0, 0.0, +3.5), "yaw_deg": 0.0},
            ],
            "cam_g": (0.0, 4.8, 17.5), "tgt_g": (0.0, 3.6, 0.0), "lens": 35.0,
            "ground": (0.16, 0.16, 0.14),
        },
    ]

    cols, rows, tw, th = 2, 2, 960, 540
    canvas = np.zeros((rows * th, cols * tw, 4), dtype=np.float32)
    tmp_dir = tempfile.mkdtemp(prefix="bsvn_v0224_qa_")
    try:
        for idx, ent in enumerate(entries):
            tku.clear_blender_scene()
            scene = bpy.context.scene
            _setup_cycles(scene, tw, th, samples=24)

            for it in ent["items"]:
                before = set(bpy.data.objects)
                bpy.ops.import_scene.gltf(filepath=it["path"])
                new_objs = [o for o in bpy.data.objects if o not in before]
                loc_b = tku.g2b(*it["loc_g"])
                yaw_r = math.radians(float(it["yaw_deg"]))
                for o in new_objs:
                    if o.parent is None:
                        o.location += loc_b
                        o.rotation_euler.z += yaw_r

            _patch_cycles_foliage_preview()

            bpy.ops.mesh.primitive_plane_add(size=240.0, location=(0.0, 0.0, -0.01))
            fl = bpy.context.active_object
            fm = bpy.data.materials.new("QA_Floor")
            if fm.node_tree is None:
                fm.use_nodes = True
            fbsdf = fm.node_tree.nodes.get("Principled BSDF")
            gc = ent["ground"]
            fbsdf.inputs["Base Color"].default_value = (gc[0], gc[1], gc[2], 1.0)
            fbsdf.inputs["Roughness"].default_value = 0.90
            fl.data.materials.append(fm)

            sd = bpy.data.lights.new("QA_Sun", type="SUN")
            sd.energy = 3.5
            sd.angle = math.radians(1.6)
            sd.color = (1.0, 0.96, 0.90)
            so = bpy.data.objects.new("QA_Sun", sd)
            bpy.context.collection.objects.link(so)
            so.rotation_euler = Euler((math.radians(42.0), math.radians(14.0), math.radians(-34.0)), "XYZ")

            cd = bpy.data.cameras.new("QA_Cam")
            cd.lens = float(ent["lens"])
            co = bpy.data.objects.new("QA_Cam", cd)
            bpy.context.collection.objects.link(co)
            scene.camera = co
            cp = tku.g2b(*ent["cam_g"])
            tg = tku.g2b(*ent["tgt_g"])
            co.location = cp
            co.rotation_euler = (tg - cp).to_track_quat("-Z", "Y").to_euler()

            tfp = os.path.join(tmp_dir, f"t_{idx}.png")
            scene.render.filepath = tfp
            bpy.ops.render.render(write_still=True)

            img = bpy.data.images.load(tfp)
            px = np.array(img.pixels[:], dtype=np.float32).reshape((th, tw, 4))
            ri, ci = idx // cols, idx % cols
            y0 = (rows - 1 - ri) * th
            x0 = ci * tw
            canvas[y0:y0 + th, x0:x0 + tw, :] = px
            bpy.data.images.remove(img)

        canvas[th - 2:th + 2, :, :3] = 0.08
        canvas[:, tw - 2:tw + 2, :3] = 0.08
        out_img = bpy.data.images.new("QA_V0224_Foliage", width=cols * tw, height=rows * th, alpha=True)
        out_img.pixels.foreach_set(canvas.ravel())
        out_img.filepath_raw = QA_SHEET_PATH
        out_img.file_format = "PNG"
        out_img.save()
        bpy.data.images.remove(out_img)
        print(f"[QA SHEET] Saved 1920x1080 Cycles foliage sheet -> {QA_SHEET_PATH}")
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)


def main() -> int:
    print("=== BUILDING v0.2.24 MACRO JUNGLE CARPET, VERGE FERNS & 100% FOLIAGE COLOR_0 AO ===")
    build_01_macro_jungle_carpet()
    build_02_pass_verge_ferns_strip()
    tku.clear_blender_scene()

    print("\n=== UPGRADING EXISTING FOREST GROVES WITH GROUNDED CONTACT-SHADOW SKIRTS & AO ===")
    upgrade_grove_with_grounded_skirt_and_ao("foliage/forest_vn_hill_grove.glb", n_skirt_quads=14, max_tris_cap=320)
    upgrade_grove_with_grounded_skirt_and_ao("foliage/kit_vn_riverbank_treeline_grove.glb", n_skirt_quads=16, max_tris_cap=340)

    print("\n=== BAKING LOSSLESS COLOR_0 VERTEX AO ON REMAINING 5 LEGACY FOLIAGE GLBs ===")
    for rel in (
        "foliage/shrub_vn_bougainvillea.glb",
        "foliage/shrub_vn_conical_bxmd.glb",
        "foliage/shrub_vn_highway_hedge.glb",
        "foliage/tree_vn_coconut_palm.glb",
        "foliage/tree_vn_royal_palm.glb",
    ):
        bake_legacy_foliage_ao(rel, ao_min=0.26, ao_max=1.00)

    if "--skip-qa-render" not in sys.argv:
        render_macro_qa_sheet()

    print("\n[DONE] Task B Macro Jungle Carpet, Verge Ferns & 32/32 Foliage Vertex AO Complete!")
    return 0


if __name__ == "__main__":
    sys.exit(main())
