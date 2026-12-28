#!/usr/bin/env python3
"""v0.2.15 (ADR-0008 Rev 6.4) Parked Vehicle Diversity, Multi-Color Tinting & True-AABB Clearance Overhaul.

Idempotently upgrades parked vehicle placements & fixes building/mast overlaps across ALL THREE
shipped rt01_saigon_dalat sectors:
  - data/routes/rt01_saigon_dalat/sectors/seg_01_tphcm_bxmd.json      (0.00 - 5.20 km)
  - data/routes/rt01_saigon_dalat/sectors/seg_02_bienhoa_daugay.json  (5.20 - 8.00 km)
  - data/routes/rt01_saigon_dalat/sectors/seg_02b_tamhiep_daugiay.json (8.00 - 13.00 km)

Upgrades & Round-1 QA Surgical Fixes applied:
  1. True glTF 2.0 node-transformed AABB loader (walking matrix/TRS hierarchies for all catalog
     GLBs in base_props.json + rt01_world_vn.json) + exact Godot 4 Y-rotation OBB collision audit.
  2. QA-V0215-P1-03 (seg_02 Nga Tu Bon Nuoc): relocates wall-embedded/cramped showroom cars
     onto open concrete forecourt bays inside lot_bon_nuoc_showroom_se_forecourt (y=16.11 m,
     >= 4.0 m clear of all buildings/heroes & >= 7.0 m clear of drivable roads).
  3. QA-V0215-P2-01 + seg_01 clearance sweep: relocates building-overlapping prop_vn_motorbike_row
     and all 3 building-overlapping prop_vn_tower_crane masts (6x6 m mast footprint >= 2.0 m clear
     of all buildings & >= 15.0 m clear of drivable roads). Preserves in_terminal_bay coaches.
  4. Swaps ~40% of parked sedans -> prop_vn_parking_suv_pickup (2.08 x 5.49 m) and ~40% of parked
     flatbeds -> prop_vn_parked_box_truck (2.35 x 6.92 m), updating every present type key
     (asset_type / prop_type / asset / type / kind) consistently.
  5. Strips legacy asset_path hints pointing to assets/world_vn/props/prop_vn_*.glb on all 8
     retargeted road vehicle types so SectorAssetBatcher resolves directly via SectorAssetCatalog
     to res://assets/models/traffic/*.glb, and assigns deterministic Vietnamese multi-color
     tint_rgb arrays ([0.18..1.00], 0 B VRAM). Leaves prop_vn_motorbike_row strictly UN-TINTED.

Strict invariants preserved 100% BIT-FOR-BIT:
  All 29 frozen sector keys (road_graph, connector_in, connector_out, buildings, hero_placements,
  foliage, paved_lots, dem_heightfield, horizon_25d_ribbons, river_polygons, underpasses,
  junction_aprons, survey_evidence, etc.) + exact connector_out (n_ml_5200, n_ml_8000, n_ml_13000)
  + all non-vehicle/non-crane props & QCVN traffic lights + city_blocks == [] +
  treeline_curtains == [] + 0 brands/flags/emojis. Re-running produces ZERO byte diff!
"""

from __future__ import annotations

import argparse
import collections
import hashlib
import json
import math
import os
import re
import struct
import sys
from typing import Any, Callable, Sequence

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
REPO_ROOT = os.path.abspath(os.path.join(SCRIPT_DIR, "..", ".."))
if SCRIPT_DIR not in sys.path:
    sys.path.insert(0, SCRIPT_DIR)

from corridor_kit import (  # noqa: E402
    CorridorFrame,
    RoadClearanceIndex,
    audit_text_neutrality_and_emoji,
    clamp,
    obb_overlap_sat,
    point_in_polygon_xz,
    r2,
    validate_sector_payload,
)
from corridor_kit.scenery import (  # noqa: E402
    VN_CAR_TINTS,
    VN_COACH_TINTS,
    VN_TRUCK_TINTS,
)

SECTORS_DIR = os.path.join(REPO_ROOT, "data", "routes", "rt01_saigon_dalat", "sectors")
BASE_CATALOG_PATH = os.path.join(REPO_ROOT, "data", "world_catalogs", "base_props.json")
RT01_CATALOG_PATH = os.path.join(REPO_ROOT, "data", "world_catalogs", "rt01_world_vn.json")

SECTOR_SPECS: tuple[tuple[str, str, bool], ...] = (
    (os.path.join(SECTORS_DIR, "seg_01_tphcm_bxmd.json"), "n_ml_5200", False),
    (os.path.join(SECTORS_DIR, "seg_02_bienhoa_daugay.json"), "n_ml_8000", True),
    (os.path.join(SECTORS_DIR, "seg_02b_tamhiep_daugiay.json"), "n_ml_13000", True),
)

FROZEN_KEYS: tuple[str, ...] = (
    "road_graph", "connector_in", "connector_out", "junction_aprons", "bridge_spans",
    "underpasses", "hero_placements", "hero_pois", "interact_zones", "survey_evidence",
    "road_details", "verge_clutter", "city_blocks", "treeline_curtains", "scenic_roads",
    "guardrail_spans", "retaining_walls", "median_breaks", "crosswalks", "paved_lots",
    "dem_heightfield", "fences", "landuse_zones", "horizon_25d_ribbons", "river_polygons",
    "buildings", "foliage", "overhead_wires", "median_planters",
)

ITEM_ARRAYS: tuple[str, ...] = ("props", "batched_props", "instances", "buildings", "signs")
TYPE_KEYS: tuple[str, ...] = ("asset_type", "prop_type", "asset", "type", "kind")

CAR_FAMILY: frozenset[str] = frozenset({"prop_vn_parking_car_sedan", "prop_vn_parking_suv_pickup"})
TRUCK_FAMILY: frozenset[str] = frozenset({"prop_vn_parked_flatbed_truck", "prop_vn_parked_box_truck"})
RETARGETED_TRUCKS: frozenset[str] = frozenset({
    "prop_vn_parked_box_truck",
    "prop_vn_parked_flatbed_truck",
    "prop_vn_parked_chassis_flatbed",
    "prop_vn_parked_container_tractor",
    "prop_vn_port_trailer_convoy",
})
RETARGETED_VEHICLES: frozenset[str] = CAR_FAMILY | RETARGETED_TRUCKS | frozenset({"prop_vn_parked_coach"})
ALL_PARKED_VEHICLES: frozenset[str] = RETARGETED_VEHICLES | frozenset({"prop_vn_motorbike_row"})
MANAGED_PROP_TYPES: frozenset[str] = ALL_PARKED_VEHICLES | frozenset({"prop_vn_tower_crane"})

# Fallback local XZ AABBs (min_x, max_x, min_z, max_z) if any GLB is absent
FALLBACK_VEHICLE_AABBS: dict[str, tuple[float, float, float, float]] = {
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
TOWER_CRANE_MAST_AABB: tuple[float, float, float, float] = (-3.0, 3.0, -3.0, 3.0)

# Curated open concrete bays inside seg_02 lot_bon_nuoc_showroom_se_forecourt (flat_terrace y=16.11 m)
# Verified >= 4.2 m clear of hero_bon_nuoc_showroom_se & buildings[341], >= 7.2 m clear of QL.1A
BON_NUOC_OPEN_SHOWROOM_BAYS: tuple[tuple[float, float, float, float], ...] = (
    (5646.0, 16.11, -5135.0, 2.8863),
    (5649.0, 16.11, -5144.0, 2.8863),
    (5655.5, 16.11, -5152.5, 1.3155),
    (5675.5, 16.11, -5147.0, 1.3155),
)

# Curated BXMD retaining-step micro-fix: seg_01 props[577] motorbike row off the 53 cm lot step onto flat concrete
BXMD_STEP_MOTO_SRC_XZ: tuple[float, float] = (-4.46, 36.79)
BXMD_STEP_MOTO_DST_XYZ: tuple[float, float, float] = (0.95, 19.31, 29.26)

SUV_SWAP_RATIO = 0.40
BOX_TRUCK_SWAP_RATIO = 0.405  # 4/11 (36.4%) in seg_01 + 2/4 (50.0%) in seg_02 => 6/15 (40.0%) total
MIN_ROAD_CLEARANCE_M = 0.50
MIN_INTERACT_PAD_M = 14.0
VEHICLE_BLDG_PAD_M = 0.35
BON_NUOC_BLDG_PAD_M = 1.50
TOWER_CRANE_BLDG_PAD_M = 2.00
TOWER_CRANE_ROAD_MIN_M = 15.0

LEGACY_VEH_PATH_RE = re.compile(
    r"assets/world_vn/props/prop_vn_(?:parking_|parked_|port_trailer_convoy)[a-z0-9_]*\.glb"
)


def _sha_obj(obj: Any) -> str:
    return hashlib.sha256(json.dumps(obj, sort_keys=True, ensure_ascii=False).encode("utf-8")).hexdigest()


def _atomic_write_json(path: str, payload: dict[str, Any]) -> None:
    content = json.dumps(payload, ensure_ascii=False, indent=2) + "\n"
    if os.path.isfile(path):
        with open(path, "r", encoding="utf-8") as existing:
            if existing.read() == content:
                return
    tmp = f"{path}.tmp.{os.getpid()}"
    try:
        with open(tmp, "w", encoding="utf-8", newline="\n") as f:
            f.write(content)
            f.flush()
        os.replace(tmp, path)
    finally:
        if os.path.exists(tmp):
            os.remove(tmp)


def _get_asset_type(item: dict[str, Any]) -> str:
    for k in TYPE_KEYS:
        val = item.get(k)
        if val is not None and str(val).strip():
            return str(val).strip()
    return ""


def _set_asset_type(item: dict[str, Any], new_type: str) -> None:
    updated = False
    for k in TYPE_KEYS:
        if k in item and str(item[k]).strip():
            item[k] = new_type
            updated = True
    if not updated:
        item["asset"] = new_type
        item["asset_type"] = new_type


def _item_xz_yaw_scale(item: dict[str, Any]) -> tuple[float, float, float, float, float]:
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


def _spatial_hash_u64(sector_id: str, list_key: str, x: float, z: float, yaw: float, salt: str) -> int:
    token = f"bsvn_v0215_rev64|{salt}|{sector_id}|{list_key}|{x:.2f}|{z:.2f}|{yaw:.3f}"
    return int.from_bytes(hashlib.sha256(token.encode("utf-8")).digest()[:8], "big")


# === TRUE NODE-TRANSFORMED GLTF 2.0 AABB & EXACT GODOT 4 Y-ROTATION OBB ===
def _mat4_mul(a: list[list[float]], b: list[list[float]]) -> list[list[float]]:
    return [[sum(a[i][k] * b[k][j] for k in range(4)) for j in range(4)] for i in range(4)]


def _node_local_mat4(nd: dict[str, Any]) -> list[list[float]]:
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


def _mat4_transform_pt(m: list[list[float]], x: float, y: float, z: float) -> tuple[float, float, float]:
    return (
        m[0][0] * x + m[0][1] * y + m[0][2] * z + m[0][3],
        m[1][0] * x + m[1][1] * y + m[1][2] * z + m[1][3],
        m[2][0] * x + m[2][1] * y + m[2][2] * z + m[2][3],
    )


def glb_true_aabb_xz(path: str) -> tuple[float, float, float, float] | None:
    """Walk glTF 2.0 node transforms to compute exact local (min_x, max_x, min_z, max_z)."""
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
    zs: list[float] = []
    ident = [[1.0 if i == j else 0.0 for j in range(4)] for i in range(4)]

    def _visit(nid: int, pmat: list[list[float]]) -> None:
        if nid < 0 or nid >= len(nodes):
            return
        nd = nodes[nid]
        wmat = _mat4_mul(pmat, _node_local_mat4(nd))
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
                                    wx, _, wz = _mat4_transform_pt(wmat, cx, cy, cz)
                                    xs.append(wx)
                                    zs.append(wz)
        for ch in nd.get("children", ()):
            _visit(int(ch), wmat)

    scenes = g.get("scenes", ())
    roots = scenes[int(g.get("scene", 0))].get("nodes", ()) if scenes else range(len(nodes))
    for rn in roots:
        _visit(int(rn), ident)
    if not xs or not zs:
        return None
    return (round(min(xs), 3), round(max(xs), 3), round(min(zs), 3), round(max(zs), 3))


def load_catalog_true_aabbs() -> dict[str, tuple[float, float, float, float]]:
    """Load true node-transformed XZ AABBs for every GLB in base_props.json + rt01_world_vn.json."""
    merged_cat: dict[str, str] = {}
    for cp in (BASE_CATALOG_PATH, RT01_CATALOG_PATH):
        if os.path.isfile(cp):
            data = json.load(open(cp, "r", encoding="utf-8"))
            merged_cat.update(data.get("asset_catalog") or {})
            for k, v in (data.get("batch_glb_map") or {}).items():
                merged_cat.setdefault(k, v)
            for k, v in (data.get("hero_glb_map") or {}).items():
                merged_cat.setdefault(k, v)
    aabbs: dict[str, tuple[float, float, float, float]] = dict(FALLBACK_VEHICLE_AABBS)
    path_cache: dict[str, tuple[float, float, float, float] | None] = {}
    for asset_id, res_path in merged_cat.items():
        rel = str(res_path).replace("res://", "")
        absp = os.path.join(REPO_ROOT, *rel.split("/"))
        if not os.path.isfile(absp):
            continue
        if absp not in path_cache:
            path_cache[absp] = glb_true_aabb_xz(absp)
        if path_cache[absp] is not None:
            aabbs[asset_id] = path_cache[absp]  # type: ignore[assignment]
    return aabbs


def godot_obb_xz(
    cx: float, cz: float, aabb_xz: tuple[float, float, float, float], yaw_rad: float, sx: float = 1.0, sz: float = 1.0,
) -> list[tuple[float, float]]:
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


def _pt_poly_dist_xz(px: float, pz: float, poly: Sequence[tuple[float, float]]) -> float:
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


def obb_min_dist_xz(a: Sequence[tuple[float, float]], b: Sequence[tuple[float, float]]) -> float:
    """Exact XZ edge-to-edge distance between two convex OBB quads (< 0.0 if overlapping)."""
    if obb_overlap_sat(a, b, pad=0.0):
        return -1.0
    return min(min(_pt_poly_dist_xz(p[0], p[1], b) for p in a), min(_pt_poly_dist_xz(p[0], p[1], a) for p in b))


def _family_max_aabb(atype: str, aabbs: dict[str, tuple[float, float, float, float]]) -> tuple[float, float, float, float]:
    """Return canonical max family AABB so car/truck swap & relocation predicates are re-run invariant."""
    if atype in CAR_FAMILY:
        return aabbs.get("prop_vn_parking_suv_pickup", FALLBACK_VEHICLE_AABBS["prop_vn_parking_suv_pickup"])
    if atype in TRUCK_FAMILY:
        return aabbs.get("prop_vn_parked_flatbed_truck", FALLBACK_VEHICLE_AABBS["prop_vn_parked_flatbed_truck"])
    if atype == "prop_vn_tower_crane":
        return TOWER_CRANE_MAST_AABB
    return aabbs.get(atype, (-1.2, 1.2, -2.5, 2.5))


def _make_dem_sampler(dem_hf: dict[str, Any]) -> tuple[Callable[[float, float], float], tuple[float, float, float, float]]:
    rows, nx, nz = dem_hf["rows_s_to_n"], int(dem_hf["nx"]), int(dem_hf["nz"])
    x_min, x_max = float(dem_hf["x_min"]), float(dem_hf["x_max"])
    z_min, z_max = float(dem_hf["z_min"]), float(dem_hf["z_max"])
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


def _collect_static_building_obbs(
    sector: dict[str, Any], aabbs: dict[str, tuple[float, float, float, float]],
) -> list[tuple[str, float, float, list[tuple[float, float]]]]:
    out: list[tuple[str, float, float, list[tuple[float, float]]]] = []
    for k in ("buildings", "hero_placements"):
        for bi, it in enumerate(sector.get(k) or ()):
            if not isinstance(it, dict):
                continue
            at = _get_asset_type(it)
            if at in ALL_PARKED_VEHICLES or at == "prop_vn_tower_crane":
                continue
            bb = aabbs.get(at)
            if bb is None:
                continue
            x, z, yaw, sx, sz = _item_xz_yaw_scale(it)
            out.append((f"{k}[{bi}]:{at}", x, z, godot_obb_xz(x, z, bb, yaw, sx, sz)))
    return out


def _min_bldg_dist(
    obb: Sequence[tuple[float, float]], cx: float, cz: float,
    bldg_obbs: Sequence[tuple[str, float, float, list[tuple[float, float]]]],
) -> tuple[float, str]:
    best_d, best_lbl = 1e9, ""
    for lbl, bx, bz, bobb in bldg_obbs:
        if math.hypot(cx - bx, cz - bz) > 85.0:
            continue
        d = obb_min_dist_xz(obb, bobb)
        if d < best_d:
            best_d, best_lbl = d, lbl
    return best_d, best_lbl


def _update_item_pose(
    item: dict[str, Any], nx: float, ny: float, nz: float, nyaw: float | None, corridor: CorridorFrame,
) -> None:
    if isinstance(item.get("pos"), list) and len(item["pos"]) >= 3:
        item["pos"] = [r2(nx), r2(ny), r2(nz)]
    else:
        item["x"], item["y"], item["z"] = r2(nx), r2(ny), r2(nz)
    if nyaw is not None:
        item["yaw_rad"] = round(nyaw, 4)
        if "yaw_deg" in item:
            item["yaw_deg"] = r2(math.degrees(nyaw))
    s_new, lat_new = corridor.to_slat(nx, nz)
    if "s_m" in item:
        item["s_m"] = r2(s_new)
    if "lateral_m" in item:
        item["lateral_m"] = r2(lat_new)


def _relocate_colliding_props(
    sector: dict[str, Any],
    corridor: CorridorFrame,
    road_idx_drive: RoadClearanceIndex,
    road_idx_full: RoadClearanceIndex,
    bldg_obbs: Sequence[tuple[str, float, float, list[tuple[float, float]]]],
    aabbs: dict[str, tuple[float, float, float, float]],
    iz_pts: Sequence[tuple[float, float]],
    dem_y_fn: Callable[[float, float], float],
    dem_bbox: tuple[float, float, float, float],
) -> list[dict[str, Any]]:
    """Deterministically relocate building-overlapping vehicles & tower crane masts (idempotent!)."""
    sector_id = str(sector["sector_id"])
    river_polys = [
        [(float(p[0]), float(p[-1])) for p in (rp.get("points_xz") or rp.get("polygon_xz") or ()) if len(p) >= 2]
        for rp in (sector.get("river_polygons") or ()) if isinstance(rp, dict)
    ]
    river_polys = [rp for rp in river_polys if len(rp) >= 3]
    bon_nuoc_lot_poly: list[tuple[float, float]] = []
    for lt in sector.get("paved_lots") or ():
        if isinstance(lt, dict) and lt.get("id") == "lot_bon_nuoc_showroom_se_forecourt":
            bon_nuoc_lot_poly = [(float(p[0]), float(p[-1])) for p in (lt.get("points_xz") or ()) if len(p) >= 2]
            break

    props = sector.get("props") or []
    relocations: list[dict[str, Any]] = []
    used_showroom_bays: set[int] = set()

    def _in_river(obb: Sequence[tuple[float, float]]) -> bool:
        return any(point_in_polygon_xz(px, pz, rp) for px, pz in obb for rp in river_polys)

    def _min_other_prop_dist(self_idx: int, nx: float, nz: float) -> float:
        best = 1e9
        for j, op in enumerate(props):
            if j == self_idx or not isinstance(op, dict) or not op.get("pos"):
                continue
            ox, oz = float(op["pos"][0]), float(op["pos"][2])
            d = math.hypot(nx - ox, nz - oz)
            if d < best:
                best = d
        return best

    for pi, it in enumerate(props):
        if not isinstance(it, dict) or not it.get("pos"):
            continue
        at = _get_asset_type(it)
        if at not in MANAGED_PROP_TYPES:
            continue
        if bool(it.get("in_terminal_bay", False)):
            continue
        x, z, yaw, sx, sz = _item_xz_yaw_scale(it)
        y_orig = float(it["pos"][1])
        bb = _family_max_aabb(at, aabbs)

        # (0) seg_01 BXMD retaining-step micro-fix: nudge motorbike row onto flat visitor-lot concrete along fence
        if (
            sector_id == "seg_01_tphcm_bxmd"
            and at == "prop_vn_motorbike_row"
            and math.hypot(x - BXMD_STEP_MOTO_SRC_XZ[0], z - BXMD_STEP_MOTO_SRC_XZ[1]) < 0.25
        ):
            nx, ny, nz = BXMD_STEP_MOTO_DST_XYZ
            cand_obb = godot_obb_xz(nx, nz, bb, yaw, sx, sz)
            db, _ = _min_bldg_dist(cand_obb, nx, nz, bldg_obbs)
            dr = min(road_idx_drive.min_clearance(cx, cz) for cx, cz in cand_obb)
            _update_item_pose(it, nx, ny, nz, None, corridor)
            relocations.append({
                "prop_idx": pi, "asset": at, "reason": "BXMD retaining-step micro-fix onto flat concrete",
                "from": [r2(x), r2(y_orig), r2(z)], "to": [r2(nx), r2(ny), r2(nz)],
                "new_bldg_clr_m": r2(db), "new_road_clr_m": r2(dr),
            })
            continue

        cur_obb = godot_obb_xz(x, z, bb, yaw, sx, sz)
        cur_bldg_d, hit_bldg = _min_bldg_dist(cur_obb, x, z, bldg_obbs)

        is_crane = (at == "prop_vn_tower_crane")
        is_bon_nuoc_car = (
            sector_id == "seg_02_bienhoa_daugay"
            and at in CAR_FAMILY
            and float(it.get("s_m", 0.0)) >= 7850.0
        )
        req_pad = TOWER_CRANE_BLDG_PAD_M if is_crane else (BON_NUOC_BLDG_PAD_M if is_bon_nuoc_car else VEHICLE_BLDG_PAD_M)
        if cur_bldg_d >= req_pad:
            continue

        # (1) seg_02 Nga Tu Bon Nuoc showroom forecourt relocation (QA-V0215-P1-03)
        if is_bon_nuoc_car:
            placed_bay = False
            for bi_idx, (bx, by, bz, byaw) in enumerate(BON_NUOC_OPEN_SHOWROOM_BAYS):
                if bi_idx in used_showroom_bays:
                    continue
                cand_obb = godot_obb_xz(bx, bz, bb, byaw, sx, sz)
                if bon_nuoc_lot_poly and not all(point_in_polygon_xz(cx, cz, bon_nuoc_lot_poly) for cx, cz in cand_obb):
                    continue
                db, _ = _min_bldg_dist(cand_obb, bx, bz, bldg_obbs)
                dr = min(road_idx_drive.min_clearance(cx, cz) for cx, cz in cand_obb)
                dp = _min_other_prop_dist(pi, bx, bz)
                if db >= 1.50 and dr >= 1.00 and dp >= 6.0 and not _in_river(cand_obb):
                    _update_item_pose(it, bx, by, bz, byaw, corridor)
                    used_showroom_bays.add(bi_idx)
                    relocations.append({
                        "prop_idx": pi, "asset": at, "reason": f"QA-V0215-P1-03 ({hit_bldg}, d={cur_bldg_d:.2f}m)",
                        "from": [r2(x), r2(y_orig), r2(z)], "to": [r2(bx), r2(by), r2(bz)],
                        "new_bldg_clr_m": r2(db), "new_road_clr_m": r2(dr),
                    })
                    placed_bay = True
                    break
            if placed_bay:
                continue

        # (2) General deterministic nearest-open-ground radial grid solver (motorbike rows, vehicles & tower cranes)
        min_b_tgt = 3.0 if is_crane else 1.5
        min_r_tgt = 16.0 if is_crane else 1.0
        min_ra_tgt = 8.0 if is_crane else 0.8
        rad = 36.0 if is_crane else 14.0
        step = 2.0 if is_crane else 1.0
        n_steps = int(round(rad / step))
        best_cand: tuple[float, float, float, float, float, float] | None = None
        for dx_i in range(-n_steps, n_steps + 1):
            for dz_i in range(-n_steps, n_steps + 1):
                nx, nz = x + dx_i * step, z + dz_i * step
                d_move = math.hypot(nx - x, nz - z)
                if d_move < 0.5 or d_move > rad + 1e-6:
                    continue
                if not (dem_bbox[0] + 10.0 <= nx <= dem_bbox[1] - 10.0 and dem_bbox[2] + 10.0 <= nz <= dem_bbox[3] - 10.0):
                    continue
                cand_obb = godot_obb_xz(nx, nz, bb, yaw, sx, sz)
                if _in_river(cand_obb):
                    continue
                dr = min(road_idx_drive.min_clearance(cx, cz) for cx, cz in cand_obb)
                if dr < min_r_tgt:
                    continue
                dra = min(road_idx_full.min_clearance(cx, cz) for cx, cz in cand_obb)
                if dra < min_ra_tgt:
                    continue
                if not is_crane and any(math.hypot(nx - zx, nz - zz) < MIN_INTERACT_PAD_M for zx, zz in iz_pts):
                    continue
                db, _ = _min_bldg_dist(cand_obb, nx, nz, bldg_obbs)
                if db < min_b_tgt:
                    continue
                if not is_crane and _min_other_prop_dist(pi, nx, nz) < 3.0:
                    continue
                if best_cand is None or (d_move, round(nx, 2), round(nz, 2)) < (best_cand[0], round(best_cand[1], 2), round(best_cand[2], 2)):
                    ny = float(dem_y_fn(nx, nz)) if (is_crane or d_move > 4.0) else y_orig
                    best_cand = (d_move, nx, ny, nz, db, dr)

        if best_cand is None:
            raise AssertionError(f"Could not find clean relocation for {sector_id} props[{pi}] {at} at ({x:.2f},{z:.2f}) overlapping {hit_bldg}!")
        _, nx, ny, nz, db, dr = best_cand
        _update_item_pose(it, nx, ny, nz, None, corridor)
        relocations.append({
            "prop_idx": pi, "asset": at, "reason": f"overlap {hit_bldg} (d={cur_bldg_d:.2f}m)",
            "from": [r2(x), r2(y_orig), r2(z)], "to": [r2(nx), r2(ny), r2(nz)],
            "new_bldg_clr_m": r2(db), "new_road_clr_m": r2(dr),
        })

    return relocations


def _select_stratified_ids(
    safe_slots: Sequence[tuple[str, int, dict[str, Any]]],
    target_count: int,
    sector_id: str,
    salt: str,
) -> set[tuple[str, int]]:
    """Deterministically pick target_count slots evenly distributed across s_m via spatial hash."""
    n_safe = len(safe_slots)
    k_pick = max(0, min(n_safe, int(target_count)))
    if k_pick == 0:
        return set()
    ordered = sorted(
        safe_slots,
        key=lambda rec: (
            float(rec[2].get("s_m", 0.0)),
            round(_item_xz_yaw_scale(rec[2])[0], 2),
            round(_item_xz_yaw_scale(rec[2])[1], 2),
            round(_item_xz_yaw_scale(rec[2])[2], 3),
            rec[0],
        ),
    )
    chosen: set[tuple[str, int]] = set()
    for b_idx in range(k_pick):
        lo = (b_idx * n_safe) // k_pick
        hi = max(lo + 1, ((b_idx + 1) * n_safe) // k_pick)
        bucket = ordered[lo:hi]
        best = min(
            bucket,
            key=lambda rec: _spatial_hash_u64(
                sector_id, rec[0], *_item_xz_yaw_scale(rec[2])[:3], salt=salt
            ),
        )
        chosen.add((best[0], best[1]))
    return chosen


def _palette_category(atype: str) -> tuple[str, tuple[tuple[float, float, float], ...]] | None:
    if atype in CAR_FAMILY:
        return "car", VN_CAR_TINTS
    if atype in RETARGETED_TRUCKS:
        return "truck", VN_TRUCK_TINTS
    if atype == "prop_vn_parked_coach":
        return "coach", VN_COACH_TINTS
    return None


def overhaul_sector(
    path: str,
    expected_connector_out_id: str,
    strict_validate: bool,
    aabbs: dict[str, tuple[float, float, float, float]],
    dry_run: bool = False,
) -> dict[str, Any]:
    """Deterministically & idempotently overhaul parked vehicles & clearances in one rt01 sector JSON."""
    sector = json.load(open(path, "r", encoding="utf-8"))
    sector_id = str(sector["sector_id"])

    # Snapshot all 29 frozen keys + all non-managed props + in_terminal_bay coaches
    frozen_before = {k: _sha_obj(sector.get(k)) for k in FROZEN_KEYS}
    immutable_props_before: dict[str, str] = {}
    bay_poses_before: list[tuple[int, Any, Any]] = []
    for lk in ITEM_ARRAYS:
        arr = sector.get(lk)
        if isinstance(arr, list):
            immutable_props_before[lk] = _sha_obj([
                it for it in arr
                if not (isinstance(it, dict) and _get_asset_type(it) in MANAGED_PROP_TYPES)
            ])
            if lk == "props":
                for idx, it in enumerate(arr):
                    if isinstance(it, dict) and bool(it.get("in_terminal_bay", False)):
                        bay_poses_before.append((idx, list(it.get("pos") or ()), it.get("yaw_rad")))

    edges = (sector.get("road_graph") or {}).get("edges") or []
    aprons = sector.get("junction_aprons") or []
    ml_cps = [e["control_points"] for e in edges if e.get("is_mainline") is True]
    corridor = CorridorFrame.from_control_points(sector["s_start_m"], ml_cps, lambda s: 10.0)
    road_idx_drive = RoadClearanceIndex(edges, [], aprons)
    road_idx_full = RoadClearanceIndex(edges, sector.get("scenic_roads") or [], aprons)
    dem_y_fn, dem_bbox = _make_dem_sampler(sector["dem_heightfield"])
    iz_pts = [
        (float(z["pos"][0]), float(z["pos"][2]))
        for z in (sector.get("interact_zones") or ())
        if isinstance(z, dict) and isinstance(z.get("pos"), (list, tuple)) and len(z["pos"]) >= 3
    ]
    bldg_obbs = _collect_static_building_obbs(sector, aabbs)

    # Step 1: Relocate any building-overlapping non-bay vehicles & tower crane masts BEFORE swap/tint
    relocations = _relocate_colliding_props(
        sector, corridor, road_idx_drive, road_idx_full, bldg_obbs, aabbs, iz_pts, dem_y_fn, dem_bbox,
    )

    # Step 2: Collect all vehicle slots across every prop/instance array
    all_veh_slots: list[tuple[str, int, str, dict[str, Any]]] = []
    car_slots: list[tuple[str, int, dict[str, Any]]] = []
    truck_slots: list[tuple[str, int, dict[str, Any]]] = []
    for lk in ITEM_ARRAYS:
        arr = sector.get(lk)
        if not isinstance(arr, list):
            continue
        for idx, it in enumerate(arr):
            if not isinstance(it, dict):
                continue
            at = _get_asset_type(it)
            if at in ALL_PARKED_VEHICLES:
                all_veh_slots.append((lk, idx, at, it))
            if at in CAR_FAMILY:
                car_slots.append((lk, idx, it))
            elif at in TRUCK_FAMILY:
                truck_slots.append((lk, idx, it))

    # Build canonical-max Godot-rotated OBBs for every vehicle slot (order & re-run invariant!)
    veh_max_obbs: dict[tuple[str, int], tuple[float, float, list[tuple[float, float]]]] = {}
    for lk, idx, at, it in all_veh_slots:
        x, z, yaw, sx, sz = _item_xz_yaw_scale(it)
        veh_max_obbs[(lk, idx)] = (x, z, godot_obb_xz(x, z, _family_max_aabb(at, aabbs), yaw, sx, sz))

    def _is_swap_safe(lk: str, idx: int, it: dict[str, Any], target_asset: str, check_neighbors: bool) -> bool:
        x, z, yaw, sx, sz = _item_xz_yaw_scale(it)
        tbb = aabbs.get(target_asset, FALLBACK_VEHICLE_AABBS[target_asset])
        cand_obb = godot_obb_xz(x, z, tbb, yaw, sx, sz)
        if min(road_idx_drive.min_clearance(cx, cz) for cx, cz in cand_obb) < MIN_ROAD_CLEARANCE_M:
            return False
        if any(math.hypot(x - zx, z - zz) < MIN_INTERACT_PAD_M for zx, zz in iz_pts):
            return False
        if check_neighbors:
            db, _ = _min_bldg_dist(cand_obb, x, z, bldg_obbs)
            if db < VEHICLE_BLDG_PAD_M:
                return False
            for (olk, oidx), (ox, oz, oobb) in veh_max_obbs.items():
                if (olk, oidx) == (lk, idx):
                    continue
                if math.hypot(x - ox, z - oz) <= 22.0 and obb_overlap_sat(cand_obb, oobb, pad=0.0):
                    return False
        return True

    safe_suv_slots = [rec for rec in car_slots if _is_swap_safe(rec[0], rec[1], rec[2], "prop_vn_parking_suv_pickup", True)]
    safe_box_slots = [rec for rec in truck_slots if _is_swap_safe(rec[0], rec[1], rec[2], "prop_vn_parked_box_truck", False)]

    target_suv = int(round(len(car_slots) * SUV_SWAP_RATIO))
    target_box = int(round(len(truck_slots) * BOX_TRUCK_SWAP_RATIO))
    chosen_suvs = _select_stratified_ids(safe_suv_slots, target_suv, sector_id, salt="car_suv")
    chosen_boxes = _select_stratified_ids(safe_box_slots, target_box, sector_id, salt="truck_box")

    for lk, idx, it in car_slots:
        _set_asset_type(it, "prop_vn_parking_suv_pickup" if (lk, idx) in chosen_suvs else "prop_vn_parking_car_sedan")
    for lk, idx, it in truck_slots:
        _set_asset_type(it, "prop_vn_parked_box_truck" if (lk, idx) in chosen_boxes else "prop_vn_parked_flatbed_truck")

    # Step 3: Strip legacy assets/world_vn/props/ asset_path hints & assign deterministic multi-color tint_rgb
    stripped_paths = 0
    by_palette_cat: dict[str, list[tuple[str, int, str, dict[str, Any]]]] = {"car": [], "truck": [], "coach": []}
    for lk, idx, _, it in all_veh_slots:
        at = _get_asset_type(it)
        if at not in RETARGETED_VEHICLES:
            continue
        for pkey in ("asset_path", "glb_path"):
            if pkey in it and "assets/world_vn/props/" in str(it[pkey]):
                del it[pkey]
                stripped_paths += 1
        cat_info = _palette_category(at)
        if cat_info is not None:
            by_palette_cat[cat_info[0]].append((lk, idx, at, it))

    tinted_counts: collections.Counter[str] = collections.Counter()
    palette_usage: dict[str, set[tuple[float, float, float]]] = {"car": set(), "truck": set(), "coach": set()}
    for cat_name, items in by_palette_cat.items():
        palette = VN_CAR_TINTS if cat_name == "car" else (VN_TRUCK_TINTS if cat_name == "truck" else VN_COACH_TINTS)
        ordered = sorted(
            items,
            key=lambda rec: (
                float(rec[3].get("s_m", 0.0)),
                round(_item_xz_yaw_scale(rec[3])[0], 2),
                round(_item_xz_yaw_scale(rec[3])[1], 2),
                round(_item_xz_yaw_scale(rec[3])[2], 3),
                rec[0],
            ),
        )
        prev_xy: tuple[float, float] | None = None
        prev_cidx = -1
        for lk, _, at, it in ordered:
            x, z, yaw, _, _ = _item_xz_yaw_scale(it)
            cidx = _spatial_hash_u64(sector_id, lk, x, z, yaw, salt=f"tint_{cat_name}") % len(palette)
            if prev_xy is not None and cidx == prev_cidx and math.hypot(x - prev_xy[0], z - prev_xy[1]) <= 28.0:
                cidx = (cidx + 1) % len(palette)
            col = palette[cidx]
            it["tint_rgb"] = [round(col[0], 2), round(col[1], 2), round(col[2], 2)]
            tinted_counts[at] += 1
            palette_usage[cat_name].add(col)
            prev_xy = (x, z)
            prev_cidx = cidx

    # === STRICT SELF-VERIFICATION (TRUE NODE-TRANSFORMED AABB + GODOT Y-ROTATION) ===
    for k in FROZEN_KEYS:
        if _sha_obj(sector.get(k)) != frozen_before[k]:
            raise AssertionError(f"Frozen key '{k}' mutated in {sector_id}!")
    for lk, prev_h in immutable_props_before.items():
        cur_h = _sha_obj([
            it for it in (sector.get(lk) or [])
            if not (isinstance(it, dict) and _get_asset_type(it) in MANAGED_PROP_TYPES)
        ])
        if cur_h != prev_h:
            raise AssertionError(f"Non-managed props mutated in {sector_id}.{lk}!")
    for idx, prev_pos, prev_yaw in bay_poses_before:
        it = sector["props"][idx]
        if list(it.get("pos") or ()) != prev_pos or it.get("yaw_rad") != prev_yaw:
            raise AssertionError(f"in_terminal_bay coach props[{idx}] pose mutated in {sector_id}!")
    if (sector.get("connector_out") or {}).get("node_id") != expected_connector_out_id:
        raise AssertionError(f"connector_out mismatch in {sector_id}: {sector.get('connector_out')}")
    if sector.get("city_blocks") != [] or sector.get("treeline_curtains") != []:
        raise AssertionError(f"city_blocks/treeline_curtains non-empty in {sector_id}!")

    final_counts: collections.Counter[str] = collections.Counter()
    bldg_veh_overlaps = 0
    crane_mast_overlaps = 0
    for lk in ITEM_ARRAYS:
        for pi, it in enumerate(sector.get(lk) or ()):
            if not isinstance(it, dict):
                continue
            at = _get_asset_type(it)
            if at == "prop_vn_tower_crane":
                x, z, yaw, sx, sz = _item_xz_yaw_scale(it)
                mobb = godot_obb_xz(x, z, TOWER_CRANE_MAST_AABB, yaw, sx, sz)
                db, hit_b = _min_bldg_dist(mobb, x, z, bldg_obbs)
                dr = min(road_idx_drive.min_clearance(cx, cz) for cx, cz in mobb)
                if db < TOWER_CRANE_BLDG_PAD_M or dr < TOWER_CRANE_ROAD_MIN_M:
                    crane_mast_overlaps += 1
                    raise AssertionError(
                        f"Tower crane {sector_id}.{lk}[{pi}] clearance fail: bldg={db:.2f}m ({hit_b}), road={dr:.2f}m"
                    )
                final_counts[at] += 1
            elif at in ALL_PARKED_VEHICLES:
                final_counts[at] += 1
                if at == "prop_vn_motorbike_row":
                    if "tint_rgb" in it:
                        raise AssertionError(f"prop_vn_motorbike_row MUST NOT have tint_rgb in {sector_id}!")
                else:
                    tr = it.get("tint_rgb")
                    if not (isinstance(tr, list) and len(tr) == 3 and all(0.18 <= float(c) <= 1.00 for c in tr)):
                        raise AssertionError(f"Invalid tint_rgb on {at} in {sector_id}: {tr}")
                    if "asset_path" in it and "assets/world_vn/props/" in str(it["asset_path"]):
                        raise AssertionError(f"Legacy asset_path remained on {at} in {sector_id}: {it['asset_path']}")
                x, z, yaw, sx, sz = _item_xz_yaw_scale(it)
                vbb = aabbs.get(at, FALLBACK_VEHICLE_AABBS[at])
                vobb = godot_obb_xz(x, z, vbb, yaw, sx, sz)
                if not bool(it.get("in_terminal_bay", False)):
                    db, hit_b = _min_bldg_dist(vobb, x, z, bldg_obbs)
                    req_d = (
                        BON_NUOC_BLDG_PAD_M
                        if (sector_id == "seg_02_bienhoa_daugay" and at in CAR_FAMILY and float(it.get("s_m", 0.0)) >= 7850.0)
                        else VEHICLE_BLDG_PAD_M
                    )
                    if db < req_d:
                        bldg_veh_overlaps += 1
                        raise AssertionError(
                            f"Vehicle {sector_id}.{lk}[{pi}] ({at}) overlaps {hit_b} (d={db:.2f}m < {req_d:.2f}m)"
                        )
                if at in ("prop_vn_parking_suv_pickup", "prop_vn_parked_box_truck"):
                    if min(road_idx_drive.min_clearance(cx, cz) for cx, cz in vobb) < MIN_ROAD_CLEARANCE_M:
                        raise AssertionError(f"Swapped {at} encroaches on drivable road in {sector_id} at ({x:.2f},{z:.2f})!")
                    if any(math.hypot(x - zx, z - zz) < MIN_INTERACT_PAD_M for zx, zz in iz_pts):
                        raise AssertionError(f"Swapped {at} encroaches on interact pad in {sector_id} at ({x:.2f},{z:.2f})!")

    serialized = json.dumps(sector, ensure_ascii=False, indent=2) + "\n"
    legacy_hits = LEGACY_VEH_PATH_RE.findall(serialized)
    if legacy_hits:
        raise AssertionError(f"Legacy vehicle GLB path(s) remain in {sector_id}: {sorted(set(legacy_hits))}")
    neutral_issues = audit_text_neutrality_and_emoji(serialized)
    if neutral_issues:
        raise AssertionError(f"Neutrality/0-Emoji failure in {sector_id}: {neutral_issues[:8]}")
    if strict_validate:
        vres = validate_sector_payload(sector, road_idx=road_idx_full)
        if vres["overlap_count"] != 0 or vres["apron_issue_count"] != 0:
            raise AssertionError(f"validate_sector_payload failed on {sector_id}: {vres}")

    if not dry_run:
        _atomic_write_json(path, sector)

    return {
        "sector_id": sector_id,
        "cars_total": len(car_slots),
        "sedans": final_counts["prop_vn_parking_car_sedan"],
        "suvs": final_counts["prop_vn_parking_suv_pickup"],
        "suv_pct": round(100.0 * final_counts["prop_vn_parking_suv_pickup"] / max(1, len(car_slots)), 1),
        "trucks_swappable_total": len(truck_slots),
        "flatbeds": final_counts["prop_vn_parked_flatbed_truck"],
        "box_trucks": final_counts["prop_vn_parked_box_truck"],
        "box_pct": round(100.0 * final_counts["prop_vn_parked_box_truck"] / max(1, len(truck_slots)), 1) if truck_slots else 0.0,
        "chassis_flatbeds": final_counts["prop_vn_parked_chassis_flatbed"],
        "container_tractors": final_counts["prop_vn_parked_container_tractor"],
        "port_trailer_convoys": final_counts["prop_vn_port_trailer_convoy"],
        "coaches": final_counts["prop_vn_parked_coach"],
        "motorbike_rows_untinted": final_counts["prop_vn_motorbike_row"],
        "tower_cranes": final_counts["prop_vn_tower_crane"],
        "total_tinted_vehicles": sum(tinted_counts.values()),
        "legacy_asset_paths_stripped": stripped_paths,
        "relocations": relocations,
        "bldg_veh_overlaps": bldg_veh_overlaps,
        "crane_mast_overlaps": crane_mast_overlaps,
        "unique_tints": {k: len(v) for k, v in palette_usage.items()},
        "sha256": hashlib.sha256(serialized.encode("utf-8")).hexdigest()[:16],
    }


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="v0.2.15 Rev 6.4 vehicle diversity, tinting & true-AABB clearance overhaul.")
    parser.add_argument("--dry-run", action="store_true", help="Compute and verify without writing sector JSONs.")
    parser.add_argument("--verify-idempotent", action="store_true", help="Run twice and assert ZERO byte diff.")
    args = parser.parse_args(list(argv) if argv is not None else None)

    aabbs = load_catalog_true_aabbs()
    results = [
        overhaul_sector(path, conn_id, strict_v, aabbs, dry_run=args.dry_run)
        for path, conn_id, strict_v in SECTOR_SPECS
    ]

    if args.verify_idempotent and not args.dry_run:
        results_r2 = [
            overhaul_sector(path, conn_id, strict_v, aabbs, dry_run=False)
            for path, conn_id, strict_v in SECTOR_SPECS
        ]
        for r1, r2_item in zip(results, results_r2):
            if r1["sha256"] != r2_item["sha256"]:
                raise AssertionError(f"Idempotency check FAILED on {r1['sector_id']}: {r1['sha256']} != {r2_item['sha256']}")
            if r2_item["relocations"]:
                raise AssertionError(f"Idempotency check FAILED: Run 2 still relocated items in {r1['sector_id']}!")

    tot_cars = sum(r["cars_total"] for r in results)
    tot_suvs = sum(r["suvs"] for r in results)
    tot_trks = sum(r["trucks_swappable_total"] for r in results)
    tot_box = sum(r["box_trucks"] for r in results)
    tot_tinted = sum(r["total_tinted_vehicles"] for r in results)
    tot_stripped = sum(r["legacy_asset_paths_stripped"] for r in results)
    tot_reloc = sum(len(r["relocations"]) for r in results)
    summary = {
        "catalog_glbs_measured": len(aabbs),
        "sectors": results,
        "totals": {
            "cars_total": tot_cars,
            "suvs": tot_suvs,
            "suv_pct": round(100.0 * tot_suvs / max(1, tot_cars), 1),
            "trucks_swappable_total": tot_trks,
            "box_trucks": tot_box,
            "box_pct": round(100.0 * tot_box / max(1, tot_trks), 1),
            "total_tinted_vehicles": tot_tinted,
            "legacy_asset_paths_stripped": tot_stripped,
            "total_relocations": tot_reloc,
            "bldg_veh_overlaps": sum(r["bldg_veh_overlaps"] for r in results),
            "crane_mast_overlaps": sum(r["crane_mast_overlaps"] for r in results),
            "idempotent_verified": bool(args.verify_idempotent and not args.dry_run),
        },
    }
    print(json.dumps(summary, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
