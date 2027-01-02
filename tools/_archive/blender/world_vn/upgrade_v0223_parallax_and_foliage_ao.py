#!/usr/bin/env python3
"""v0.2.23 (Build 49, ADR-0008 Rev 6.6) Surgical Shophouse Parallax Split & Foliage Core Vertex AO Upgrader.

Upgrades strictly inside Shard C's approved exclusive Write Whitelist:
  A. 6 Belt-1 Shophouse Row GLBs -> Split ground-floor shopfront opening quads onto dedicated
     material `mat_vn_shop_parallax` with clean per-bay [0..1, 0..1] UVs (glTF V=0 top ceiling,
     V=1 bottom floor), referencing external `../textures/vn_parallax_interiors_albedo.jpg`
     (baseColorFactor=[0.82, 0.82, 0.82, 1.0], roughnessFactor=0.55, doubleSided=false),
     preserving 100% of existing external URIs, dimensions, ground_y, Vertex AO & sealed soffits:
       1. assets/world_vn/buildings/kit_vn_shophouse_row_3u_a.glb
       2. assets/world_vn/buildings/kit_vn_shophouse_row_3u_b.glb
       3. assets/world_vn/buildings/kit_vn_shophouse_row_4u_low.glb
       4. assets/world_vn/modular/kit_vn_dinhquan_town_shophouse_row.glb
       5. assets/world_vn/buildings/kit_vn_ql20_shophouse_row_a.glb
       6. assets/world_vn/buildings/kit_vn_ql20_shophouse_row_b.glb

  B. 11 Key Foliage GLBs -> Bake rich radial+height Core Canopy Vertex AO (0.35 deep inner core ->
     1.05 sunlit upper outer tips) into FLOAT VEC4 COLOR_0 (multi-tree K=3 clustering on *_3t groves;
     natural 0.84..0.98 bark shading on trunk primitives), preserving 100% of external ../textures/
     URIs, alphaMode=MASK, doubleSided=true, spherical normals & meshes/generate_lods=false:
       1.  assets/world_vn/foliage/tree_vn_oil_shade.glb
       2.  assets/world_vn/foliage/tree_vn_banyan_dense.glb
       3.  assets/world_vn/foliage/tree_vn_toe3_spherical_canopy.glb
       4.  assets/world_vn/foliage/tree_vn_tamarind_overhang.glb
       5.  assets/world_vn/foliage/tree_vn_terminalia_canopy.glb
       6.  assets/world_vn/foliage/tree_vn_rubber_single.glb
       7.  assets/world_vn/foliage/forest_vn_rubber_row_3t.glb
       8.  assets/world_vn/foliage/tree_vn_orchard_durian_rambutan.glb
       9.  assets/world_vn/foliage/forest_vn_orchard_grove_3t.glb
       10. assets/world_vn/foliage/forest_vn_rainforest_canopy_3t.glb
       11. assets/world_vn/foliage/foliage_vn_banana_clump.glb

  C. Renders Cycles QA contact sheets into gitignored _staging/v0223_art_qa/:
       - qa_v0223_shophouses_parallax.png
       - qa_v0223_foliage_ao_trees.png

Usage:
  python tools/blender/world_vn/upgrade_v0223_parallax_and_foliage_ao.py
"""

import json
import math
import os
import struct
import subprocess
import sys

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
WORLD_DIR = os.path.join(REPO_ROOT, "assets", "world_vn")
QA_DIR = os.path.join(REPO_ROOT, "_staging", "v0223_art_qa")
BLENDER_EXE = r"C:\Program Files\Blender Foundation\Blender 5.3\blender.exe"

SHOPHOUSE_GLBS = [
    ("buildings/kit_vn_shophouse_row_3u_a.glb",         "rev63_shutter"),
    ("buildings/kit_vn_shophouse_row_3u_b.glb",         "rev63_shutter"),
    ("buildings/kit_vn_shophouse_row_4u_low.glb",       "rev63_shutter"),
    ("modular/kit_vn_dinhquan_town_shophouse_row.glb",  "rev63_shutter"),
    ("buildings/kit_vn_ql20_shophouse_row_a.glb",       "ql20_open"),
    ("buildings/kit_vn_ql20_shophouse_row_b.glb",       "ql20_open"),
]

FOLIAGE_GLBS = [
    ("foliage/tree_vn_oil_shade.glb",                  1),
    ("foliage/tree_vn_banyan_dense.glb",               1),
    ("foliage/tree_vn_toe3_spherical_canopy.glb",      1),
    ("foliage/tree_vn_tamarind_overhang.glb",          1),
    ("foliage/tree_vn_terminalia_canopy.glb",          1),
    ("foliage/tree_vn_rubber_single.glb",              1),
    ("foliage/forest_vn_rubber_row_3t.glb",            3),
    ("foliage/tree_vn_orchard_durian_rambutan.glb",    1),
    ("foliage/forest_vn_orchard_grove_3t.glb",         3),
    ("foliage/forest_vn_rainforest_canopy_3t.glb",     3),
    ("foliage/foliage_vn_banana_clump.glb",            1),
]


# ===========================================================================
# LOSSLESS BINARY GLB READ / WRITE / ACCESSOR HELPERS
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


def append_buffer_view(gltf: dict, bin_data: bytearray, raw_bytes: bytes, target: int = None) -> int:
    while len(bin_data) % 4 != 0:
        bin_data.append(0)
    off = len(bin_data)
    bin_data.extend(raw_bytes)
    bv = {"buffer": 0, "byteOffset": off, "byteLength": len(raw_bytes)}
    if target is not None:
        bv["target"] = int(target)
    bvs = gltf.setdefault("bufferViews", [])
    bvs.append(bv)
    return len(bvs) - 1


def append_accessor(gltf: dict, bv_idx: int, comp_type: int, count: int, acc_type: str, mn=None, mx=None, normalized: bool = False) -> int:
    acc = {"bufferView": bv_idx, "componentType": comp_type, "count": int(count), "type": acc_type}
    if mn is not None:
        acc["min"] = list(mn)
    if mx is not None:
        acc["max"] = list(mx)
    if normalized:
        acc["normalized"] = True
    accs = gltf.setdefault("accessors", [])
    accs.append(acc)
    return len(accs) - 1


def read_accessor_raw(gltf: dict, bin_data: bytearray, acc_idx: int):
    acc = gltf["accessors"][acc_idx]
    bv = gltf["bufferViews"][acc["bufferView"]]
    off = bv.get("byteOffset", 0) + acc.get("byteOffset", 0)
    ct = acc["componentType"]
    tp = acc["type"]
    n_comp = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4}[tp]
    fmt_ch, c_sz = {5120: ("b", 1), 5121: ("B", 1), 5122: ("h", 2), 5123: ("H", 2), 5125: ("I", 4), 5126: ("f", 4)}[ct]
    stride = bv.get("byteStride") or (n_comp * c_sz)
    fmt = "<" + (fmt_ch * n_comp)
    out = []
    for i in range(acc["count"]):
        v = struct.unpack_from(fmt, bin_data, off + i * stride)
        out.append(v[0] if n_comp == 1 else v)
    return out


def ensure_parallax_material(gltf: dict) -> int:
    """Create or update dedicated `mat_vn_shop_parallax` referencing external ../textures/vn_parallax_interiors_albedo.jpg."""
    mats = gltf.setdefault("materials", [])
    images = gltf.setdefault("images", [])
    textures = gltf.setdefault("textures", [])

    # Ensure external URI image exists once
    target_uri = "../textures/vn_parallax_interiors_albedo.jpg"
    img_idx = None
    for i, im in enumerate(images):
        if im.get("uri") == target_uri:
            img_idx = i
            break
    if img_idx is None:
        images.append({"name": "vn_parallax_interiors_albedo", "uri": target_uri})
        img_idx = len(images) - 1

    tex_idx = None
    for i, tx in enumerate(textures):
        if tx.get("source") == img_idx:
            tex_idx = i
            break
    if tex_idx is None:
        tex_obj = {"source": img_idx}
        if gltf.get("samplers"):
            tex_obj["sampler"] = 0
        textures.append(tex_obj)
        tex_idx = len(textures) - 1

    mat_def = {
        "name": "mat_vn_shop_parallax",
        "doubleSided": False,
        "pbrMetallicRoughness": {
            "baseColorFactor": [0.82, 0.82, 0.82, 1.0],
            "baseColorTexture": {"index": tex_idx},
            "metallicFactor": 0.0,
            "roughnessFactor": 0.55,
        },
    }
    for i, m in enumerate(mats):
        if m.get("name") == "mat_vn_shop_parallax":
            mats[i] = mat_def
            return i
    mats.append(mat_def)
    return len(mats) - 1


# ===========================================================================
# PART A: SURGICAL GROUND-FLOOR SHOPFRONT SPLIT ON 6 BELT-1 SHOPHOUSE ROWS
# ===========================================================================

def _group_triangles_into_bays(tri_list, pos_arr, gap_x: float = 0.25):
    """Cluster storefront triangles belonging to distinct shop bays by X span overlap."""
    if not tri_list:
        return []
    items = []
    for tri in tri_list:
        xs = [pos_arr[vi][0] for vi in tri]
        ys = [pos_arr[vi][1] for vi in tri]
        items.append((min(xs), max(xs), min(ys), max(ys), tri))
    items.sort(key=lambda it: it[0])

    bays = []
    for x0, x1, y0, y1, tri in items:
        placed = False
        for bay in bays:
            if x0 <= bay["x1"] + gap_x and x1 >= bay["x0"] - gap_x:
                bay["x0"] = min(bay["x0"], x0)
                bay["x1"] = max(bay["x1"], x1)
                bay["y0"] = min(bay["y0"], y0)
                bay["y1"] = max(bay["y1"], y1)
                bay["tris"].append(tri)
                placed = True
                break
        if not placed:
            bays.append({"x0": x0, "x1": x1, "y0": y0, "y1": y1, "tris": [tri]})
    return bays


def _build_parallax_primitive_from_bays(gltf, bin_data, src_prim, bays, parallax_mat_idx):
    """Build a standalone glTF primitive for split ground-floor shopfront bays with exact [0..1, 0..1] UVs per bay."""
    attrs = src_prim["attributes"]
    pos_arr = read_accessor_raw(gltf, bin_data, attrs["POSITION"])
    nrm_arr = read_accessor_raw(gltf, bin_data, attrs["NORMAL"]) if "NORMAL" in attrs else None
    col_arr = read_accessor_raw(gltf, bin_data, attrs["COLOR_0"]) if "COLOR_0" in attrs else None
    col_acc = gltf["accessors"][attrs["COLOR_0"]] if "COLOR_0" in attrs else None

    new_pos, new_nrm, new_uv, new_col, new_idx = [], [], [], [], []
    for bay in bays:
        dx = max(1e-4, bay["x1"] - bay["x0"])
        dy = max(1e-4, bay["y1"] - bay["y0"])
        for tri in bay["tris"]:
            for vi in tri:
                p = pos_arr[vi]
                new_pos.append(p)
                if nrm_arr is not None:
                    new_nrm.append(nrm_arr[vi])
                # Exact [0..1, 0..1] UV per shop bay (u: left->right [0..1], glTF v: top ceiling=0 -> bottom floor=1)
                u = max(0.0, min(1.0, (p[0] - bay["x0"]) / dx))
                v = max(0.0, min(1.0, (bay["y1"] - p[1]) / dy))
                new_uv.append((u, v))
                if col_arr is not None:
                    c = col_arr[vi]
                    if col_acc["componentType"] == 5121:
                        c = tuple(x / 255.0 for x in c)
                    elif col_acc["componentType"] == 5123:
                        c = tuple(x / 65535.0 for x in c)
                    if len(c) == 3:
                        c = (c[0], c[1], c[2], 1.0)
                    new_col.append(c)
                else:
                    new_col.append((0.92, 0.92, 0.92, 1.0))
                new_idx.append(len(new_pos) - 1)

    p_bytes = b"".join(struct.pack("<fff", *p) for p in new_pos)
    p_bv = append_buffer_view(gltf, bin_data, p_bytes, target=34962)
    p_min = [min(p[i] for p in new_pos) for i in range(3)]
    p_max = [max(p[i] for p in new_pos) for i in range(3)]
    p_acc = append_accessor(gltf, p_bv, 5126, len(new_pos), "VEC3", mn=p_min, mx=p_max)

    uv_bytes = b"".join(struct.pack("<ff", *u) for u in new_uv)
    uv_bv = append_buffer_view(gltf, bin_data, uv_bytes, target=34962)
    uv_acc = append_accessor(gltf, uv_bv, 5126, len(new_uv), "VEC2")

    c_bytes = b"".join(struct.pack("<BBBB", *(int(round(max(0.0, min(1.0, x)) * 255.0)) for x in c)) for c in new_col)
    c_bv = append_buffer_view(gltf, bin_data, c_bytes, target=34962)
    c_acc = append_accessor(gltf, c_bv, 5121, len(new_col), "VEC4", normalized=True)

    i_bytes = b"".join(struct.pack("<H", ix) for ix in new_idx)
    i_bv = append_buffer_view(gltf, bin_data, i_bytes, target=34963)
    i_acc = append_accessor(gltf, i_bv, 5123, len(new_idx), "SCALAR")

    new_attrs = {"POSITION": p_acc, "TEXCOORD_0": uv_acc, "COLOR_0": c_acc}
    if new_nrm:
        n_bytes = b"".join(struct.pack("<fff", *n) for n in new_nrm)
        n_bv = append_buffer_view(gltf, bin_data, n_bytes, target=34962)
        new_attrs["NORMAL"] = append_accessor(gltf, n_bv, 5126, len(new_nrm), "VEC3")

    return {"attributes": new_attrs, "indices": i_acc, "material": parallax_mat_idx, "mode": 4}


def upgrade_shophouse_glb(rel: str, mode: str) -> dict:
    fp = os.path.join(WORLD_DIR, *rel.split("/"))
    gltf, bin_data = load_glb(fp)
    mats = gltf.get("materials", [])
    parallax_mi = ensure_parallax_material(gltf)

    bays_count = 0
    tris_converted = 0

    for mesh in gltf.get("meshes", []):
        prims = mesh.get("primitives", [])
        # Idempotency check: if already upgraded, verify & refresh UVs cleanly
        already_parallax = [pi for pi, p in enumerate(prims) if p.get("material") == parallax_mi]
        if already_parallax:
            for pi in already_parallax:
                p = prims[pi]
                pos = read_accessor_raw(gltf, bin_data, p["attributes"]["POSITION"])
                idx = read_accessor_raw(gltf, bin_data, p["indices"]) if "indices" in p else list(range(len(pos)))
                tris = [(idx[t], idx[t + 1], idx[t + 2]) for t in range(0, len(idx), 3)]
                bays = _group_triangles_into_bays(tris, pos)
                prims[pi] = _build_parallax_primitive_from_bays(gltf, bin_data, p, bays, parallax_mi)
                bays_count += len(bays)
                tris_converted += len(tris)
            continue

        if mode == "ql20_open":
            for pi, p in enumerate(prims):
                mi = p.get("material", -1)
                if 0 <= mi < len(mats) and mats[mi].get("name") == "mat_ql20_shop_interior":
                    pos = read_accessor_raw(gltf, bin_data, p["attributes"]["POSITION"])
                    idx = read_accessor_raw(gltf, bin_data, p["indices"]) if "indices" in p else list(range(len(pos)))
                    tris = [(idx[t], idx[t + 1], idx[t + 2]) for t in range(0, len(idx), 3)]
                    bays = _group_triangles_into_bays(tris, pos)
                    prims[pi] = _build_parallax_primitive_from_bays(gltf, bin_data, p, bays, parallax_mi)
                    bays_count += len(bays)
                    tris_converted += len(tris)
        else:  # rev63_shutter
            extra_prims = []
            for pi, p in enumerate(prims):
                mi = p.get("material", -1)
                mname = mats[mi].get("name", "") if 0 <= mi < len(mats) else ""
                if "street_chaos" not in mname and "stucco_tin" not in mname:
                    continue
                pos = read_accessor_raw(gltf, bin_data, p["attributes"]["POSITION"])
                uvs = read_accessor_raw(gltf, bin_data, p["attributes"]["TEXCOORD_0"])
                idx = read_accessor_raw(gltf, bin_data, p["indices"]) if "indices" in p else list(range(len(pos)))
                keep_tris = []
                shop_tris = []
                for t in range(0, len(idx), 3):
                    i0, i1, i2 = idx[t], idx[t + 1], idx[t + 2]
                    p0, p1, p2 = pos[i0], pos[i1], pos[i2]
                    e1 = (p1[0] - p0[0], p1[1] - p0[1], p1[2] - p0[2])
                    e2 = (p2[0] - p0[0], p2[1] - p0[1], p2[2] - p0[2])
                    nx = e1[1] * e2[2] - e1[2] * e2[1]
                    ny = e1[2] * e2[0] - e1[0] * e2[2]
                    nz = e1[0] * e2[1] - e1[1] * e2[0]
                    nl = math.sqrt(nx * nx + ny * ny + nz * nz)
                    is_shop = False
                    if nl > 1e-6 and (nz / nl) > 0.90:
                        ys = (p0[1], p1[1], p2[1])
                        if -0.15 <= min(ys) and max(ys) <= 3.55:
                            um = (uvs[i0][0] + uvs[i1][0] + uvs[i2][0]) / 3.0
                            vm = (uvs[i0][1] + uvs[i1][1] + uvs[i2][1]) / 3.0
                            if 0.0 <= um <= 0.50 and 0.25 <= vm <= 0.50:
                                is_shop = True
                    if is_shop:
                        shop_tris.append((i0, i1, i2))
                    else:
                        keep_tris.append((i0, i1, i2))
                if shop_tris:
                    # Replace parent primitive's index buffer with non-shopfront triangles only!
                    max_vi = max(max(tri) for tri in keep_tris) if keep_tris else 0
                    if max_vi < 65536:
                        k_bytes = b"".join(struct.pack("<HHH", *tri) for tri in keep_tris)
                        k_ct = 5123
                    else:
                        k_bytes = b"".join(struct.pack("<III", *tri) for tri in keep_tris)
                        k_ct = 5125
                    k_bv = append_buffer_view(gltf, bin_data, k_bytes, target=34963)
                    p["indices"] = append_accessor(gltf, k_bv, k_ct, len(keep_tris) * 3, "SCALAR")

                    bays = _group_triangles_into_bays(shop_tris, pos)
                    extra_prims.append(_build_parallax_primitive_from_bays(gltf, bin_data, p, bays, parallax_mi))
                    bays_count += len(bays)
                    tris_converted += len(shop_tris)
            prims.extend(extra_prims)

    assert bays_count > 0, f"No ground-floor shopfront bays detected on {rel}!"
    save_glb(fp, gltf, bin_data)
    print(f"  [SHOP PARALLAX] {rel:46s} | bays={bays_count:2d} | tris={tris_converted:2d} -> mat_vn_shop_parallax [0..1]")
    return {"file": rel, "bays": bays_count, "tris": tris_converted, "kb": round(os.path.getsize(fp) / 1024.0, 1)}


# ===========================================================================
# PART B: DEEP CORE CANOPY VERTEX AO (0.35 -> 1.05) ON 11 KEY FOLIAGE GLBs
# ===========================================================================

def _kmeans_canopy_centers(pts, k: int):
    """Deterministic K-means clustering along X/Y/Z for 1-tree or 3-tree grove crowns."""
    if k <= 1 or len(pts) < k * 3:
        cx = sum(p[0] for p in pts) / len(pts)
        cy = sum(p[1] for p in pts) / len(pts)
        cz = sum(p[2] for p in pts) / len(pts)
        return [(cx, cy, cz)]
    xs_sorted = sorted(p[0] for p in pts)
    n = len(xs_sorted)
    # Seed evenly across X percentiles (matches 3-tree row layout!)
    centers = []
    for ci in range(k):
        idx = int(((ci + 0.5) / float(k)) * n)
        tx = xs_sorted[min(n - 1, idx)]
        near = [p for p in pts if abs(p[0] - tx) <= (xs_sorted[-1] - xs_sorted[0]) / float(k)]
        if not near:
            near = pts
        centers.append((
            sum(p[0] for p in near) / len(near),
            sum(p[1] for p in near) / len(near),
            sum(p[2] for p in near) / len(near),
        ))
    for _ in range(12):
        buckets = [[] for _ in range(k)]
        for p in pts:
            bi = min(range(k), key=lambda ci: (p[0] - centers[ci][0]) ** 2 + (p[1] - centers[ci][1]) ** 2 + (p[2] - centers[ci][2]) ** 2)
            buckets[bi].append(p)
        for ci in range(k):
            if buckets[ci]:
                b = buckets[ci]
                centers[ci] = (
                    sum(p[0] for p in b) / len(b),
                    sum(p[1] for p in b) / len(b),
                    sum(p[2] for p in b) / len(b),
                )
    return centers


def upgrade_foliage_core_ao(rel: str, n_trees: int) -> dict:
    fp = os.path.join(WORLD_DIR, *rel.split("/"))
    gltf, bin_data = load_glb(fp)
    mats = gltf.get("materials", [])

    # Collect canopy vertices across all alphaMode == 'MASK' primitives
    canopy_pts = []
    for mesh in gltf.get("meshes", []):
        for prim in mesh.get("primitives", []):
            mi = prim.get("material", -1)
            is_mask = (0 <= mi < len(mats)) and (mats[mi].get("alphaMode") == "MASK")
            if is_mask:
                canopy_pts.extend(read_accessor_raw(gltf, bin_data, prim["attributes"]["POSITION"]))

    assert canopy_pts, f"No alphaMode=MASK canopy primitives found in {rel}!"
    centers = _kmeans_canopy_centers(canopy_pts, n_trees)

    # Compute per-cluster half-extents (rx, ry, rz) & vertical range (y_min, y_max)
    cluster_pts = [[] for _ in range(len(centers))]
    for p in canopy_pts:
        bi = min(range(len(centers)), key=lambda ci: (p[0] - centers[ci][0]) ** 2 + (p[1] - centers[ci][1]) ** 2 + (p[2] - centers[ci][2]) ** 2)
        cluster_pts[bi].append(p)
    cluster_stats = []
    for ci, cen in enumerate(centers):
        cpts = cluster_pts[ci] or canopy_pts
        rx = max(0.65, max(abs(p[0] - cen[0]) for p in cpts))
        ry = max(0.65, max(abs(p[1] - cen[1]) for p in cpts))
        rz = max(0.65, max(abs(p[2] - cen[2]) for p in cpts))
        ylo = min(p[1] for p in cpts)
        yhi = max(p[1] for p in cpts)
        cluster_stats.append((cen, rx, ry, rz, ylo, yhi))

    # Precompute raw radial+height canopy score per cluster so every crown spans FULL [0.35..1.05] depth!
    cluster_raw_bounds = []
    for ci, (cen, rx, ry, rz, ylo, yhi) in enumerate(cluster_stats):
        cpts = cluster_pts[ci] or canopy_pts
        raws = []
        for p in cpts:
            rn = min(1.0, math.sqrt(((p[0] - cen[0]) / rx) ** 2 + ((p[1] - cen[1]) / ry) ** 2 + ((p[2] - cen[2]) / rz) ** 2))
            hn = max(0.0, min(1.0, (p[1] - ylo) / max(0.4, yhi - ylo)))
            raws.append(0.65 * rn + 0.35 * hn)
        cluster_raw_bounds.append((min(raws), max(raws)))

    canopy_min_ao, canopy_max_ao = 9.0, -9.0
    trunk_min_ao, trunk_max_ao = 9.0, -9.0

    for mesh in gltf.get("meshes", []):
        for prim in mesh.get("primitives", []):
            mi = prim.get("material", -1)
            is_mask = (0 <= mi < len(mats)) and (mats[mi].get("alphaMode") == "MASK")
            pts = read_accessor_raw(gltf, bin_data, prim["attributes"]["POSITION"])
            cols_f = []
            if is_mask:
                for p in pts:
                    bi = min(range(len(centers)), key=lambda ci: (p[0] - centers[ci][0]) ** 2 + (p[1] - centers[ci][1]) ** 2 + (p[2] - centers[ci][2]) ** 2)
                    cen, rx, ry, rz, ylo, yhi = cluster_stats[bi]
                    r_lo, r_hi = cluster_raw_bounds[bi]
                    dx = (p[0] - cen[0]) / rx
                    dy = (p[1] - cen[1]) / ry
                    dz = (p[2] - cen[2]) / rz
                    r_norm = min(1.0, math.sqrt(dx * dx + dy * dy + dz * dz))
                    h_norm = max(0.0, min(1.0, (p[1] - ylo) / max(0.4, yhi - ylo)))
                    raw_s = 0.65 * r_norm + 0.35 * h_norm
                    t = max(0.0, min(1.0, (raw_s - r_lo) / max(0.05, r_hi - r_lo)))
                    ao = 0.35 + (1.05 - 0.35) * (t ** 1.05)
                    canopy_min_ao = min(canopy_min_ao, ao)
                    canopy_max_ao = max(canopy_max_ao, ao)
                    cols_f.append((ao, ao, ao, 1.0))
            else:
                # Natural grounded trunk / bark shading (~0.84 at root base -> 0.98 mid -> 0.86 under canopy!)
                ys = [p[1] for p in pts]
                ty0, ty1 = min(ys), max(ys)
                tspan = max(0.5, ty1 - ty0)
                for p in pts:
                    ht = max(0.0, min(1.0, (p[1] - ty0) / tspan))
                    # Gentle arch peaking at mid-trunk (~0.98), soft contact shadow at roots & canopy collar
                    ao = 0.85 + 0.13 * math.sin(ht * math.pi)
                    trunk_min_ao = min(trunk_min_ao, ao)
                    trunk_max_ao = max(trunk_max_ao, ao)
                    cols_f.append((ao, ao, ao, 1.0))

            # Write lossless FLOAT VEC4 COLOR_0 so exact [0.35 .. 1.05] dynamic range reaches Godot shaders!
            c_bytes = b"".join(struct.pack("<ffff", *c) for c in cols_f)
            c_bv = append_buffer_view(gltf, bin_data, c_bytes, target=34962)
            c_acc = append_accessor(gltf, c_bv, 5126, len(cols_f), "VEC4")
            prim["attributes"]["COLOR_0"] = c_acc

    # Verify foliage .glb.import preserves meshes/generate_lods=false!
    imp_fp = fp + ".import"
    lod_ok = "N/A"
    if os.path.isfile(imp_fp):
        txt = open(imp_fp, "r", encoding="utf-8").read()
        lod_ok = "generate_lods=false" if "meshes/generate_lods=false" in txt else "WARN_LOD_TRUE"

    save_glb(fp, gltf, bin_data)
    print(
        f"  [FOLIAGE AO]    {rel:46s} | K={n_trees} | canopy_AO=[{canopy_min_ao:.2f}..{canopy_max_ao:.2f}] | "
        f"trunk_AO=[{trunk_min_ao:.2f}..{trunk_max_ao:.2f}] | {lod_ok}"
    )
    return {
        "file": rel,
        "canopy_ao": (round(canopy_min_ao, 3), round(canopy_max_ao, 3)),
        "trunk_ao": (round(trunk_min_ao, 3), round(trunk_max_ao, 3)),
        "kb": round(os.path.getsize(fp) / 1024.0, 1),
    }


# ===========================================================================
# PART C: CYCLES VISUAL QA CONTACT SHEETS (SHOPS + AO TREES)
# ===========================================================================

def _blender_qa_render():
    import bpy
    import numpy as np
    from mathutils import Euler, Vector

    def _clear():
        if bpy.context.mode != "OBJECT":
            try:
                bpy.ops.object.mode_set(mode="OBJECT")
            except Exception:
                pass
        for o in list(bpy.data.objects):
            bpy.data.objects.remove(o, do_unlink=True)
        aw = bpy.context.scene.world if bpy.context.scene else None
        for col in (bpy.data.meshes, bpy.data.materials, bpy.data.images, bpy.data.lights, bpy.data.cameras, bpy.data.worlds):
            for it in list(col):
                if col is bpy.data.worlds and it == aw:
                    continue
                try:
                    if it.users == 0:
                        col.remove(it)
                except Exception:
                    pass

    def _render_grid(glb_rels, out_png, cols, rows, az_deg, el_deg, dist_mul, wire_vcol=True):
        import tempfile, shutil
        tw, th = 640, 480
        canvas = np.zeros((rows * th, cols * tw, 4), dtype=np.float32)
        tmp = tempfile.mkdtemp(prefix="bsvn_v0223_uqa_")
        try:
            for idx, rel in enumerate(glb_rels):
                _clear()
                sc = bpy.context.scene
                sc.render.engine = "CYCLES"
                sc.cycles.device = "CPU"
                sc.cycles.samples = 20
                sc.cycles.use_denoising = True
                sc.render.resolution_x, sc.render.resolution_y = tw, th
                sc.render.image_settings.file_format = "PNG"
                sc.render.image_settings.color_mode = "RGBA"
                sc.view_settings.view_transform = "AgX"
                sc.view_settings.exposure = -0.55

                if sc.world is None:
                    sc.world = bpy.data.worlds.new("UQAWorld")
                sc.world.use_nodes = True
                wnt = sc.world.node_tree
                wnt.nodes.clear()
                wo = wnt.nodes.new("ShaderNodeOutputWorld")
                wb = wnt.nodes.new("ShaderNodeBackground")
                day_exr = os.path.join(REPO_ROOT, "assets", "textures", "sky", "sky_vn_day.exr")
                if os.path.isfile(day_exr):
                    we = wnt.nodes.new("ShaderNodeTexEnvironment")
                    we.image = bpy.data.images.load(day_exr, check_existing=True)
                    wb.inputs["Strength"].default_value = 0.72
                    wnt.links.new(we.outputs["Color"], wb.inputs["Color"])
                else:
                    wb.inputs["Color"].default_value = (0.55, 0.72, 0.92, 1.0)
                wnt.links.new(wb.outputs["Background"], wo.inputs["Surface"])

                fp = os.path.join(WORLD_DIR, *rel.split("/"))
                bpy.ops.import_scene.gltf(filepath=fp)
                meshes = [o for o in bpy.data.objects if o.type == "MESH"]

                # Ensure COLOR_0 AO multiplies cleanly into Base Color in Cycles preview!
                if wire_vcol:
                    for mat in bpy.data.materials:
                        if not mat.node_tree:
                            continue
                        nt = mat.node_tree
                        bsdf = next((n for n in nt.nodes if n.type == "BSDF_PRINCIPLED"), None)
                        if bsdf and bsdf.inputs["Base Color"].is_linked:
                            src = bsdf.inputs["Base Color"].links[0].from_socket
                            # Only add vertex color multiply if not already linked to Attribute/VertexColor
                            if src.node.type not in ("MIX", "VERTEX_COLOR", "ATTRIBUTE"):
                                vc = nt.nodes.new("ShaderNodeAttribute")
                                vc.attribute_name = "Color"
                                mix = nt.nodes.new("ShaderNodeMix")
                                mix.data_type = "RGBA"
                                mix.blend_type = "MULTIPLY"
                                mix.inputs["Factor"].default_value = 1.0
                                nt.links.new(src, mix.inputs["A"])
                                nt.links.new(vc.outputs["Color"], mix.inputs["B"])
                                nt.links.new(mix.outputs["Result"], bsdf.inputs["Base Color"])

                xs, ys, zs = [], [], []
                for o in meshes:
                    for v in o.data.vertices:
                        wc = o.matrix_world @ v.co
                        xs.append(wc.x); ys.append(wc.y); zs.append(wc.z)
                cx, cy, cz = 0.5 * (min(xs) + max(xs)), 0.5 * (min(ys) + max(ys)), 0.5 * (min(zs) + max(zs))
                span = max(max(xs) - min(xs), max(ys) - min(ys), max(zs) - min(zs))

                bpy.ops.mesh.primitive_plane_add(size=max(40.0, span * 5.0), location=(cx, cy, 0.0))
                fl = bpy.context.active_object
                fm = bpy.data.materials.new("UQAFloor")
                fm.use_nodes = True
                fm.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.18, 0.19, 0.17, 1.0)
                fm.node_tree.nodes["Principled BSDF"].inputs["Roughness"].default_value = 0.85
                fl.data.materials.append(fm)

                sd = bpy.data.lights.new("UQASun", type="SUN")
                sd.energy = 3.0
                so = bpy.data.objects.new("UQASun", sd)
                bpy.context.collection.objects.link(so)
                so.rotation_euler = Euler((math.radians(48.0), math.radians(10.0), math.radians(-35.0)), "XYZ")

                cd = bpy.data.cameras.new("UQACam")
                cd.lens = 42.0
                co = bpy.data.objects.new("UQACam", cd)
                bpy.context.collection.objects.link(co)
                sc.camera = co

                az, el = math.radians(az_deg), math.radians(el_deg)
                dist = span * dist_mul
                tgt = Vector((cx, cy, max(0.8, cz * 0.92)))
                cpos = tgt + Vector((dist * math.cos(el) * math.cos(az), dist * math.cos(el) * math.sin(az), dist * math.sin(el)))
                co.location = cpos
                co.rotation_euler = (tgt - cpos).to_track_quat("-Z", "Y").to_euler()

                tfp = os.path.join(tmp, f"t_{idx}.png")
                sc.render.filepath = tfp
                bpy.ops.render.render(write_still=True)
                img = bpy.data.images.load(tfp)
                px = np.array(img.pixels[:], dtype=np.float32).reshape((th, tw, 4))
                r_i, c_i = idx // cols, idx % cols
                y0, x0 = (rows - 1 - r_i) * th, c_i * tw
                canvas[y0:y0 + th, x0:x0 + tw, :] = px
                bpy.data.images.remove(img)

            for r in range(1, rows):
                canvas[r * th - 2:r * th + 2, :, :3] = 0.08
            for c in range(1, cols):
                canvas[:, c * tw - 2:c * tw + 2, :3] = 0.08
            os.makedirs(os.path.dirname(out_png), exist_ok=True)
            oimg = bpy.data.images.new("UQASheet", width=cols * tw, height=rows * th, alpha=True)
            oimg.pixels.foreach_set(canvas.ravel())
            oimg.filepath_raw = out_png
            oimg.file_format = "PNG"
            oimg.save()
            bpy.data.images.remove(oimg)
            print(f"[QA SHEET] Saved {out_png}")
        finally:
            shutil.rmtree(tmp, ignore_errors=True)

    # Sheet 1: All 6 Belt-1 Shophouses (Front +Z in glTF -> -Y in Blender! So az=-72 deg shows front-right oblique!)
    _render_grid(
        [r for r, _ in SHOPHOUSE_GLBS],
        os.path.join(QA_DIR, "qa_v0223_shophouses_parallax.png"),
        cols=3, rows=2, az_deg=-72.0, el_deg=11.0, dist_mul=1.18, wire_vcol=True,
    )
    # Sheet 2: 6 Hero/Representative Upgraded AO Trees (Oil Shade, Banyan, Spherical, Rubber, Orchard 3t, Rainforest 3t)
    _render_grid(
        [
            "foliage/tree_vn_oil_shade.glb",
            "foliage/tree_vn_banyan_dense.glb",
            "foliage/tree_vn_toe3_spherical_canopy.glb",
            "foliage/tree_vn_rubber_single.glb",
            "foliage/forest_vn_orchard_grove_3t.glb",
            "foliage/foliage_vn_banana_clump.glb",
        ],
        os.path.join(QA_DIR, "qa_v0223_foliage_ao_trees.png"),
        cols=3, rows=2, az_deg=-60.0, el_deg=14.0, dist_mul=1.35, wire_vcol=True,
    )


def main() -> int:
    if "--blender-qa" in sys.argv:
        _blender_qa_render()
        return 0

    print("=== PART A: UPGRADING 6 BELT-1 SHOPHOUSE ROWS -> mat_vn_shop_parallax ===")
    sh_stats = [upgrade_shophouse_glb(rel, mode) for rel, mode in SHOPHOUSE_GLBS]

    print("\n=== PART B: BAKING CORE CANOPY VERTEX AO (0.35 -> 1.05) ON 11 FOLIAGE GLBs ===")
    fol_stats = [upgrade_foliage_core_ao(rel, k) for rel, k in FOLIAGE_GLBS]

    if "--skip-qa" not in sys.argv:
        print("\n=== PART C: RENDERING CYCLES QA CONTACT SHEETS ===")
        cmd = [BLENDER_EXE, "--background", "--python-exit-code", "1", "--python", os.path.abspath(__file__), "--", "--blender-qa"]
        res = subprocess.run(cmd, capture_output=True, text=True)
        for line in res.stdout.splitlines():
            if "[QA" in line or "[OK" in line:
                print(line)
        if res.returncode != 0:
            print(res.stdout[-2000:])
            print(res.stderr[-2000:])
            return 1

    print(
        f"\n[PASS] Upgraded {len(sh_stats)} shophouse rows ({sum(s['bays'] for s in sh_stats)} parallax bays) "
        f"& {len(fol_stats)} foliage GLBs with Core Canopy Vertex AO [0.35..1.05]!"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
