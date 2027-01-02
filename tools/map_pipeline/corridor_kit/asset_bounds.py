"""Shared glTF 2.0 node-transformed AABB, Godot 4 OBB, item-pose & DEM sampler helpers.

Extracted from historical ``v0215_rev64_overhaul.py`` (AUDIT-V0225-P2-01 / ADR-0008 Rev 6.6)
so modern map pipeline scripts import reusable geometry/bounds utilities strictly from
``corridor_kit`` with zero dependency on versioned overhaul scripts.

Pure Python stdlib + ``corridor_kit.{geometry,clearance}``.
"""

from __future__ import annotations

import json
import math
import os
import struct
from typing import Any, Callable, Sequence

from .clearance import obb_overlap_sat, point_in_polygon_xz
from .geometry import clamp

AabbXZ = tuple[float, float, float, float]  # (min_x, max_x, min_z, max_z)
Point2 = tuple[float, float]
Mat4 = list[list[float]]

_REPO_ROOT: str = os.path.abspath(
    os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..")
)
BASE_CATALOG_PATH: str = os.path.join(_REPO_ROOT, "data", "world_catalogs", "base_props.json")
RT01_CATALOG_PATH: str = os.path.join(_REPO_ROOT, "data", "world_catalogs", "rt01_world_vn.json")

TYPE_KEYS: tuple[str, ...] = ("asset_type", "prop_type", "asset", "type", "kind")

CAR_FAMILY: frozenset[str] = frozenset({
    "prop_vn_parking_car_sedan",
    "prop_vn_parking_suv_pickup",
})
TRUCK_FAMILY: frozenset[str] = frozenset({
    "prop_vn_parked_flatbed_truck",
    "prop_vn_parked_box_truck",
})
RETARGETED_TRUCKS: frozenset[str] = frozenset({
    "prop_vn_parked_box_truck",
    "prop_vn_parked_flatbed_truck",
    "prop_vn_parked_chassis_flatbed",
    "prop_vn_parked_container_tractor",
    "prop_vn_port_trailer_convoy",
})
RETARGETED_VEHICLES: frozenset[str] = (
    CAR_FAMILY | RETARGETED_TRUCKS | frozenset({"prop_vn_parked_coach"})
)
ALL_PARKED_VEHICLES: frozenset[str] = (
    RETARGETED_VEHICLES | frozenset({"prop_vn_motorbike_row"})
)

# Fallback local XZ AABBs (min_x, max_x, min_z, max_z) when a vehicle GLB is absent
FALLBACK_VEHICLE_AABBS: dict[str, AabbXZ] = {
    "prop_vn_parking_car_sedan": (-0.99, 0.99, -2.32, 2.30),
    "prop_vn_parking_suv_pickup": (-1.04, 1.04, -2.72, 2.76),
    "prop_vn_parked_box_truck": (-1.17, 1.17, -3.56, 3.36),
    "prop_vn_parked_flatbed_truck": (-1.24, 1.24, -4.26, 4.17),
    "prop_vn_parked_chassis_flatbed": (-1.24, 1.24, -4.26, 4.17),
    "prop_vn_parked_container_tractor": (-1.33, 1.33, -7.16, 7.09),
    "prop_vn_port_trailer_convoy": (-1.33, 1.33, -7.16, 7.09),
    "prop_vn_parked_coach": (-1.36, 1.36, -6.07, 5.93),
    "prop_vn_motorbike_row": (-1.32, 1.49, -0.95, 1.02),
}

# 6.0 x 6.0 m mast/base footprint around prop_vn_tower_crane origin (actual mast Y<20m is 2.90 x 2.90 m)
TOWER_CRANE_MAST_AABB: AabbXZ = (-3.0, 3.0, -3.0, 3.0)


def get_asset_type(item: dict[str, Any]) -> str:
    """Return the first non-empty asset type identifier across canonical JSON type keys."""
    for k in TYPE_KEYS:
        val = item.get(k)
        if val is not None and str(val).strip():
            return str(val).strip()
    return ""


def set_asset_type(item: dict[str, Any], new_type: str) -> None:
    """Update every present non-empty canonical type key on a placement item consistently."""
    updated = False
    for k in TYPE_KEYS:
        if k in item and str(item[k]).strip():
            item[k] = new_type
            updated = True
    if not updated:
        item["asset"] = new_type
        item["asset_type"] = new_type


def item_xz_yaw_scale(item: dict[str, Any]) -> tuple[float, float, float, float, float]:
    """Extract (x, z, yaw_rad, scale_x, scale_z) from a sector placement item dictionary."""
    pos = item.get("pos")
    if isinstance(pos, (list, tuple)) and len(pos) >= 3:
        x, z = float(pos[0]), float(pos[2])
    else:
        x, z = float(item.get("x", 0.0)), float(item.get("z", 0.0))
    yaw = float(item.get("yaw_rad", math.radians(float(item.get("yaw_deg", 0.0)))))
    sc = item.get("scale", 1.0)
    if isinstance(sc, (list, tuple)) and len(sc) >= 3:
        sx, sz = max(0.1, float(sc[0])), max(0.1, float(sc[2]))
    elif isinstance(sc, (int, float)):
        sx = sz = max(0.1, float(sc))
    else:
        sx = sz = 1.0
    return x, z, yaw, sx, sz


def mat4_mul(a: Mat4, b: Mat4) -> Mat4:
    """Multiply two row-major 4x4 transformation matrices."""
    return [[sum(a[i][k] * b[k][j] for k in range(4)) for j in range(4)] for i in range(4)]


def node_local_mat4(nd: dict[str, Any]) -> Mat4:
    """Build row-major 4x4 local transform matrix from a glTF 2.0 node (matrix or TRS)."""
    if "matrix" in nd:
        m = nd["matrix"]  # glTF 2.0 column-major 16-float matrix
        return [[float(m[c * 4 + r]) for c in range(4)] for r in range(4)]
    tx, ty, tz = (float(v) for v in nd.get("translation", (0.0, 0.0, 0.0)))
    qx, qy, qz, qw = (float(v) for v in nd.get("rotation", (0.0, 0.0, 0.0, 1.0)))
    sx, sy, sz = (float(v) for v in nd.get("scale", (1.0, 1.0, 1.0)))
    xx, yy, zz = qx * qx, qy * qy, qz * qz
    xy, xz, yz = qx * qy, qx * qz, qy * qz
    wx, wy, wz = qw * qx, qw * qy, qw * qz
    return [
        [(1.0 - 2.0 * (yy + zz)) * sx, (2.0 * (xy - wz)) * sy, (2.0 * (xz + wy)) * sz, tx],
        [(2.0 * (xy + wz)) * sx, (1.0 - 2.0 * (xx + zz)) * sy, (2.0 * (yz - wx)) * sz, ty],
        [(2.0 * (xz - wy)) * sx, (2.0 * (yz + wx)) * sy, (1.0 - 2.0 * (xx + yy)) * sz, tz],
        [0.0, 0.0, 0.0, 1.0],
    ]


def mat4_transform_pt(m: Mat4, x: float, y: float, z: float) -> tuple[float, float, float]:
    """Transform a 3D point (x, y, z) by a row-major 4x4 affine matrix."""
    return (
        m[0][0] * x + m[0][1] * y + m[0][2] * z + m[0][3],
        m[1][0] * x + m[1][1] * y + m[1][2] * z + m[1][3],
        m[2][0] * x + m[2][1] * y + m[2][2] * z + m[2][3],
    )


def _walk_glb_transformed_corners(path: str) -> tuple[list[float], list[float], list[float]] | None:
    """Parse GLB JSON chunk and collect all node-transformed accessor AABB corner coordinates."""
    try:
        with open(path, "rb") as f:
            hdr = f.read(20)
            if len(hdr) < 20 or hdr[:4] != b"glTF":
                return None
            jlen = struct.unpack("<I", hdr[12:16])[0]
            g = json.loads(f.read(jlen).decode("utf-8"))
    except Exception:
        return None
    nodes, meshes, accs = g.get("nodes", ()), g.get("meshes", ()), g.get("accessors", ())
    xs: list[float] = []
    ys: list[float] = []
    zs: list[float] = []
    ident: Mat4 = [[1.0 if i == j else 0.0 for j in range(4)] for i in range(4)]

    def _visit(nid: int, pmat: Mat4) -> None:
        if nid < 0 or nid >= len(nodes):
            return
        nd = nodes[nid]
        wmat = mat4_mul(pmat, node_local_mat4(nd))
        if "mesh" in nd and 0 <= int(nd["mesh"]) < len(meshes):
            for prim in meshes[int(nd["mesh"])].get("primitives", ()):
                pi = (prim.get("attributes") or {}).get("POSITION")
                if pi is not None and 0 <= int(pi) < len(accs):
                    acc = accs[int(pi)]
                    if "min" in acc and "max" in acc:
                        mn, mx = acc["min"], acc["max"]
                        for cx in (float(mn[0]), float(mx[0])):
                            for cy in (float(mn[1]), float(mx[1])):
                                for cz in (float(mn[2]), float(mx[2])):
                                    wx, wy, wz = mat4_transform_pt(wmat, cx, cy, cz)
                                    xs.append(wx)
                                    ys.append(wy)
                                    zs.append(wz)
        for ch in nd.get("children", ()):
            _visit(int(ch), wmat)

    scenes = g.get("scenes", ())
    roots = scenes[int(g.get("scene", 0))].get("nodes", ()) if scenes else range(len(nodes))
    for rn in roots:
        _visit(int(rn), ident)
    if not xs or not ys or not zs:
        return None
    return xs, ys, zs


def glb_true_aabb_xz(path: str) -> AabbXZ | None:
    """Walk glTF 2.0 node transforms to compute exact local (min_x, max_x, min_z, max_z)."""
    res = _walk_glb_transformed_corners(path)
    if res is None:
        return None
    xs, _, zs = res
    return (round(min(xs), 3), round(max(xs), 3), round(min(zs), 3), round(max(zs), 3))


def glb_true_max_y(path: str) -> float | None:
    """Walk glTF 2.0 node transforms to compute exact local max_y (true roof height)."""
    res = _walk_glb_transformed_corners(path)
    if res is None:
        return None
    _, ys, _ = res
    return round(max(ys), 3)


def load_catalog_true_aabbs(
    repo_root: str | None = None,
    catalog_paths: Sequence[str] | None = None,
) -> dict[str, AabbXZ]:
    """Load true node-transformed XZ AABBs for every GLB in base_props.json + rt01_world_vn.json."""
    root = os.path.abspath(repo_root) if repo_root is not None else _REPO_ROOT
    if catalog_paths is None:
        cats: tuple[str, ...] = (
            os.path.join(root, "data", "world_catalogs", "base_props.json"),
            os.path.join(root, "data", "world_catalogs", "rt01_world_vn.json"),
        )
    else:
        cats = tuple(catalog_paths)
    merged_cat: dict[str, str] = {}
    for cp in cats:
        if os.path.isfile(cp):
            with open(cp, "r", encoding="utf-8") as f:
                data = json.load(f)
            merged_cat.update(data.get("asset_catalog") or {})
            for k, v in (data.get("batch_glb_map") or {}).items():
                merged_cat.setdefault(k, v)
            for k, v in (data.get("hero_glb_map") or {}).items():
                merged_cat.setdefault(k, v)
    aabbs: dict[str, AabbXZ] = dict(FALLBACK_VEHICLE_AABBS)
    path_cache: dict[str, AabbXZ | None] = {}
    for asset_id, res_path in merged_cat.items():
        rel = str(res_path).replace("res://", "")
        absp = os.path.join(root, *rel.split("/"))
        if not os.path.isfile(absp):
            continue
        if absp not in path_cache:
            path_cache[absp] = glb_true_aabb_xz(absp)
        if path_cache[absp] is not None:
            aabbs[asset_id] = path_cache[absp]  # type: ignore[assignment]
    return aabbs


def godot_obb_xz(
    cx: float,
    cz: float,
    aabb_xz: AabbXZ,
    yaw_rad: float,
    sx: float = 1.0,
    sz: float = 1.0,
) -> list[Point2]:
    """Exact Godot 4 Basis.rotated(Vector3.UP, yaw) XZ quad supporting non-centered local AABBs.

    Godot 4 right-handed Y-up rotation:
      x' = cx + lx * cos(yaw) + lz * sin(yaw)
      z' = cz - lx * sin(yaw) + lz * cos(yaw)
    """
    c, s = math.cos(yaw_rad), math.sin(yaw_rad)
    x0, x1 = aabb_xz[0] * sx, aabb_xz[1] * sx
    z0, z1 = aabb_xz[2] * sz, aabb_xz[3] * sz
    return [
        (cx + lx * c + lz * s, cz - lx * s + lz * c)
        for lx, lz in ((x0, z0), (x1, z0), (x1, z1), (x0, z1))
    ]


def _pt_poly_dist_xz(px: float, pz: float, poly: Sequence[Point2]) -> float:
    if point_in_polygon_xz(px, pz, poly):
        return -1.0
    best, n = 1e9, len(poly)
    for i in range(n):
        ax, az = poly[i]
        bx, bz = poly[(i + 1) % n]
        abx, abz = bx - ax, bz - az
        l2 = abx * abx + abz * abz
        t = clamp(((px - ax) * abx + (pz - az) * abz) / l2, 0.0, 1.0) if l2 > 1e-9 else 0.0
        best = min(best, math.hypot(px - (ax + abx * t), pz - (az + abz * t)))
    return best


def obb_min_dist_xz(a: Sequence[Point2], b: Sequence[Point2]) -> float:
    """Exact XZ edge-to-edge distance between two convex OBB quads (< 0.0 if overlapping)."""
    if obb_overlap_sat(a, b, pad=0.0):
        return -1.0
    return min(
        min(_pt_poly_dist_xz(p[0], p[1], b) for p in a),
        min(_pt_poly_dist_xz(p[0], p[1], a) for p in b),
    )


def make_dem_sampler(
    dem_hf: dict[str, Any],
) -> tuple[Callable[[float, float], float], AabbXZ]:
    """Build a bilinear DEM elevation sampler and return (sample_fn, (x_min, x_max, z_min, z_max))."""
    rows, nx, nz = dem_hf["rows_s_to_n"], int(dem_hf["nx"]), int(dem_hf["nz"])
    bbox = dem_hf.get("bbox_xz") if isinstance(dem_hf.get("bbox_xz"), dict) else dem_hf
    x_min = float(dem_hf.get("x_min", bbox["x_min"]))
    x_max = float(dem_hf.get("x_max", bbox["x_max"]))
    z_min = float(dem_hf.get("z_min", bbox["z_min"]))
    z_max = float(dem_hf.get("z_max", bbox["z_max"]))
    dx, dz = max(x_max - x_min, 1e-6), max(z_max - z_min, 1e-6)

    def _sample(x: float, z: float) -> float:
        fx = clamp((x - x_min) / dx, 0.0, 1.0) * (nx - 1)
        fz = clamp((z_max - z) / dz, 0.0, 1.0) * (nz - 1)
        ix0, iz0 = int(math.floor(fx)), int(math.floor(fz))
        ix1, iz1 = min(ix0 + 1, nx - 1), min(iz0 + 1, nz - 1)
        tx, tz = fx - ix0, fz - iz0
        r0, r1 = rows[iz0], rows[iz1]
        return (
            (float(r0[ix0]) * (1.0 - tx) + float(r0[ix1]) * tx) * (1.0 - tz)
            + (float(r1[ix0]) * (1.0 - tx) + float(r1[ix1]) * tx) * tz
        )

    return _sample, (x_min, x_max, z_min, z_max)
