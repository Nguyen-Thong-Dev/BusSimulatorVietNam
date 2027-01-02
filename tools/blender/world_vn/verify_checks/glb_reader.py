#!/usr/bin/env python3
"""Pure-stdlib Binary GLB v2 reader, accessor decoders & AABB calculators."""

import json
import struct


def parse_glb(glb_path: str):
    """Parse a binary glTF 2.0 (.glb) file and return (gltf_dict, bin_bytes, file_size)."""
    with open(glb_path, "rb") as f:
        data = f.read()
    if len(data) < 20:
        raise ValueError("File too small")
    magic, version, length = struct.unpack_from("<4sII", data, 0)
    if magic != b"glTF" or version != 2:
        raise ValueError(f"Bad GLB header: magic={magic!r}, version={version}")
    if length != len(data):
        raise ValueError(f"GLB length mismatch: header={length} vs file={len(data)}")
    json_len, json_type = struct.unpack_from("<I4s", data, 12)
    if json_type != b"JSON":
        raise ValueError(f"Missing JSON chunk: {json_type!r}")
    gltf = json.loads(data[20:20 + json_len].decode("utf-8"))
    bin_off = 20 + json_len
    bin_data = b""
    if bin_off + 8 <= len(data):
        bin_len, bin_type = struct.unpack_from("<I4s", data, bin_off)
        if bin_type == b"BIN\x00":
            bin_data = data[bin_off + 8:bin_off + 8 + bin_len]
    return gltf, bin_data, len(data)


def read_accessor_vec2(gltf: dict, bin_data: bytes, acc_idx: int) -> list:
    acc = gltf["accessors"][acc_idx]
    bv = gltf["bufferViews"][acc["bufferView"]]
    offset = bv.get("byteOffset", 0) + acc.get("byteOffset", 0)
    stride = bv.get("byteStride", 8)
    return [struct.unpack_from("<ff", bin_data, offset + i * stride) for i in range(acc["count"])]


def read_accessor_vec3(gltf: dict, bin_data: bytes, acc_idx: int) -> list:
    acc = gltf["accessors"][acc_idx]
    bv = gltf["bufferViews"][acc["bufferView"]]
    offset = bv.get("byteOffset", 0) + acc.get("byteOffset", 0)
    stride = bv.get("byteStride", 12)
    return [struct.unpack_from("<fff", bin_data, offset + i * stride) for i in range(acc["count"])]


def read_accessor_color_rgb(gltf: dict, bin_data: bytes, acc_idx: int) -> list:
    """Read glTF 2.0 COLOR_0 accessor (VEC3/VEC4; UNSIGNED_BYTE, UNSIGNED_SHORT, or FLOAT) as normalized RGB."""
    acc = gltf["accessors"][acc_idx]
    bv = gltf["bufferViews"][acc["bufferView"]]
    acc_type = acc.get("type", "VEC4")
    if acc_type == "VEC3":
        n_comps = 3
    elif acc_type == "VEC4":
        n_comps = 4
    else:
        raise ValueError(f"Unsupported COLOR_0 accessor type: {acc_type}")

    ctype = acc.get("componentType")
    if ctype == 5121:      # UNSIGNED_BYTE
        fmt_ch, comp_sz, scale = "B", 1, 1.0 / 255.0
    elif ctype == 5123:    # UNSIGNED_SHORT
        fmt_ch, comp_sz, scale = "H", 2, 1.0 / 65535.0
    elif ctype == 5126:    # FLOAT
        fmt_ch, comp_sz, scale = "f", 4, 1.0
    else:
        raise ValueError(f"Unsupported COLOR_0 componentType: {ctype}")

    offset = bv.get("byteOffset", 0) + acc.get("byteOffset", 0)
    stride = bv.get("byteStride") or (n_comps * comp_sz)
    fmt = "<" + (fmt_ch * n_comps)
    out = []
    for i in range(acc["count"]):
        vals = struct.unpack_from(fmt, bin_data, offset + i * stride)
        out.append((vals[0] * scale, vals[1] * scale, vals[2] * scale))
    return out


def count_tris_and_aabb(gltf: dict, bin_data: bytes):
    """Count triangles and compute raw mesh-space AABB across all primitives."""
    tris = 0
    all_pts = []
    for mesh in gltf.get("meshes", []):
        for prim in mesh.get("primitives", []):
            pts = read_accessor_vec3(gltf, bin_data, prim["attributes"]["POSITION"])
            all_pts.extend(pts)
            if "indices" in prim:
                tris += gltf["accessors"][prim["indices"]]["count"] // 3
            else:
                tris += len(pts) // 3
    xs = [p[0] for p in all_pts]
    ys = [p[1] for p in all_pts]
    zs = [p[2] for p in all_pts]
    aabb = ((min(xs), max(xs)), (min(ys), max(ys)), (min(zs), max(zs)))
    return tris, aabb, all_pts


def _mat4_mul(a: list, b: list) -> list:
    return [
        [
            a[r][0] * b[0][c] + a[r][1] * b[1][c] + a[r][2] * b[2][c] + a[r][3] * b[3][c]
            for c in range(4)
        ]
        for r in range(4)
    ]


def _node_local_mat4(node: dict) -> list:
    if "matrix" in node and len(node["matrix"]) == 16:
        m = node["matrix"]
        return [[float(m[c * 4 + r]) for c in range(4)] for r in range(4)]
    tx, ty, tz = [float(v) for v in node.get("translation", (0.0, 0.0, 0.0))]
    qx, qy, qz, qw = [float(v) for v in node.get("rotation", (0.0, 0.0, 0.0, 1.0))]
    sx, sy, sz = [float(v) for v in node.get("scale", (1.0, 1.0, 1.0))]
    xx, yy, zz = qx * qx, qy * qy, qz * qz
    xy, xz, yz = qx * qy, qx * qz, qy * qz
    wx, wy, wz = qw * qx, qw * qy, qw * qz
    return [
        [(1.0 - 2.0 * (yy + zz)) * sx, 2.0 * (xy - wz) * sy,         2.0 * (xz + wy) * sz,         tx],
        [2.0 * (xy + wz) * sx,         (1.0 - 2.0 * (xx + zz)) * sy, 2.0 * (yz - wx) * sz,         ty],
        [2.0 * (xz - wy) * sx,         2.0 * (yz + wx) * sy,         (1.0 - 2.0 * (xx + yy)) * sz, tz],
        [0.0, 0.0, 0.0, 1.0],
    ]


def count_tris_and_world_aabb(gltf: dict, bin_data: bytes):
    """Count triangles and compute glTF node-world-transformed AABB (handles wheel node translations)."""
    nodes = gltf.get("nodes", [])
    parents = {}
    for idx, nd in enumerate(nodes):
        for ch in nd.get("children", []):
            parents[ch] = idx
    world_cache = {}

    def _get_world(idx: int) -> list:
        if idx in world_cache:
            return world_cache[idx]
        lm = _node_local_mat4(nodes[idx])
        wm = _mat4_mul(_get_world(parents[idx]), lm) if idx in parents else lm
        world_cache[idx] = wm
        return wm

    tris = 0
    all_pts = []
    visited_mesh_nodes = False
    for idx, nd in enumerate(nodes):
        if "mesh" not in nd:
            continue
        visited_mesh_nodes = True
        wm = _get_world(idx)
        mesh = gltf["meshes"][nd["mesh"]]
        for prim in mesh.get("primitives", []):
            pts = read_accessor_vec3(gltf, bin_data, prim["attributes"]["POSITION"])
            for x, y, z in pts:
                all_pts.append((
                    wm[0][0] * x + wm[0][1] * y + wm[0][2] * z + wm[0][3],
                    wm[1][0] * x + wm[1][1] * y + wm[1][2] * z + wm[1][3],
                    wm[2][0] * x + wm[2][1] * y + wm[2][2] * z + wm[2][3],
                ))
            if "indices" in prim:
                tris += gltf["accessors"][prim["indices"]]["count"] // 3
            else:
                tris += len(pts) // 3

    if not visited_mesh_nodes:
        return count_tris_and_aabb(gltf, bin_data)
    xs = [p[0] for p in all_pts]
    ys = [p[1] for p in all_pts]
    zs = [p[2] for p in all_pts]
    aabb = ((min(xs), max(xs)), (min(ys), max(ys)), (min(zs), max(zs)))
    return tris, aabb, all_pts
