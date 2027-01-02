"""Unified 3D OBB Spatial Conflict Auditor & Deterministic Solver (ADR-0008 Rev 6.6 / v0.2.27).

Audits and deterministically resolves 3D spatial conflicts across real-world Vietnam sector JSONs
prior to Godot .scn baking:
  1. Billboard / roadside sign vs building/hero 3D OBB clipping -> shift or remove
  2. Overhead wire span vs billboard 3D intersection -> nudge billboard laterally or remove
  3. Street prop / awning / pots / pole / pylon / fence vs building/hero clipping -> MTV push or remove
  4. Non-exempt building vs building overlap (> 0.35 m) -> MTV nudge or remove lower-priority duplicate
  5. Foliage vs building/hero penetration -> MTV push or remove
  6. Rooftop tank / AC cluster alignment -> snap onto host roof max_y - 0.04 m (or remove orphan)
  7. River reeds shoreline calibration -> |dem_y - water_y| <= 0.65 m (preserving >= 4/sector)
  8. Belt 2-3 cluster 4-corner ground-seating, parked vehicle seating & concrete-lot tree planter curbs

Pure Python stdlib + corridor_kit (zero v0215/Godot/Blender dependency). Idempotent across repeated runs.
"""

from __future__ import annotations

import json
import math
import os
import struct
from typing import Any, Sequence

from .clearance import RoadClearanceIndex, point_in_polygon_xz
from .geometry import clamp, r2, r3, smoothstep

Aabb3D = tuple[float, float, float, float, float, float]  # (min_x, max_x, min_y, max_y, min_z, max_z)
Point2 = tuple[float, float]
ObbPoly = list[Point2]

RIVER_BED_DEPTH_M: float = 2.4
RIVER_BANK_TAPER_M: float = 16.0

# Intentional geological / infrastructure / structural overlaps exempt from building-vs-building checks
EXEMPT_OVERLAP_KEYWORDS: tuple[str, ...] = (
    "granite_boulder",
    "three_boulders",
    "chevron_cliff",
    "bridge_abutment_wing",
    "flyover_pier",
    "flyover_xbrace",
    "bridge_pier",
    "parapet_span",
    "river_seawall_wharf",
    "langa_raft",
    "floating_raft",
    "old_bridge_span",
    "bridge_portal",
    "pass_rock_cut_cliff",
    "pass_gabion",
    "bxmd_gate",
    "bxmd_moi_terminal",
    "metro_suoi_tien",
    "metro_viaduct_span",
    "overpass_gantry",
    "qcvn_gantry",
    "portal_gantry",
    "welcome_arch",
    "arch_gate",
    "bot_trangbom_plaza",
    "roundabout_island",
    "roundabout_park",
    "port_jib_crane",
    "rtg_gantry_crane",
)

# Locked test_v0225 coordinates that must never be moved or deleted
PROTECTED_COORDS_XZ: tuple[tuple[float, float, float], ...] = (
    (1577.11, -1982.20, 2.5),    # test_v0225 locked seg_01 parked trailer
    (7955.80, -11238.01, 4.0),   # test_seg03_km02_langa Ho Tri An water-pier caisson & pylon
)

BELT23_CLUSTER_TOKENS: tuple[str, ...] = (
    "belt2_neighborhood_block",
    "belt2_town_roofline_strip",
    "belt3_",
    "midrise_cluster",
    "skyline_cluster",
    "kcn_vertical_silhouette",
)

_GLB_AABB_CACHE: dict[str, Aabb3D] = {}
_CATALOG_AABB_CACHE: dict[str, dict[str, Aabb3D]] = {}


def _item_atype(item: dict[str, Any]) -> str:
    return str(item.get("asset_type") or item.get("asset") or item.get("kind") or "").strip()


def _item_yaw(item: dict[str, Any]) -> float:
    if "yaw_rad" in item:
        return float(item["yaw_rad"])
    if "rot_y" in item:
        return float(item["rot_y"])
    return 0.0


def _item_scale3(item: dict[str, Any]) -> tuple[float, float, float]:
    sc = item.get("scale", 1.0)
    if isinstance(sc, (list, tuple)) and len(sc) >= 3:
        return (float(sc[0]), float(sc[1]), float(sc[2]))
    v = float(sc) if isinstance(sc, (int, float)) else 1.0
    return (v, v, v)


def _is_protected_item(item: dict[str, Any]) -> bool:
    pos = item.get("pos")
    if isinstance(pos, (list, tuple)) and len(pos) >= 3:
        px, pz = float(pos[0]), float(pos[2])
        for tx, tz, rad in PROTECTED_COORDS_XZ:
            if math.hypot(px - tx, pz - tz) <= rad:
                return True
    return False


def _is_exempt_overlap(atype: str) -> bool:
    kl = atype.lower()
    return any(tok in kl for tok in EXEMPT_OVERLAP_KEYWORDS)


def _is_fence_type(atype: str) -> bool:
    kl = atype.lower()
    return (
        "corrugated_lot_fence" in kl
        or "aggregate_yard_fence" in kl
        or "orchard_b40_fence" in kl
    )


def classify_asset(atype: str, is_hero: bool = False) -> str:
    """Classify asset into exact categories matching audit_3d_sa01_02_03.gd."""
    k = atype.lower()
    if any(t in k for t in ("hyacinth", "barge", "buoy", "fishing_boat", "floating_raft", "raft_cluster")):
        return "water_asset"
    if any(
        t in k
        for t in (
            "gantry",
            "viaduct",
            "overpass",
            "bridge_pier",
            "parapet",
            "welcome_arch",
            "arch_gate",
            "old_bridge_span",
            "bridge_portal",
        )
    ):
        return "overhead_struct"
    if "rooftop" in k or "ac_unit" in k:
        return "rooftop"
    if (
        k.startswith(("tree_", "shrub_", "forest_", "grass_", "foliage_vn_"))
        or any(t in k for t in ("palm", "treeline", "banana", "flower_"))
    ):
        return "foliage"
    if any(
        t in k
        for t in (
            "parking_car_",
            "parking_suv_",
            "parked_",
            "motorbike",
            "trailer_convoy",
            "traffic_vn_",
            "excavator",
            "reach_stacker",
        )
    ):
        return "vehicle"
    if any(t in k for t in ("billboard", "sign", "banner", "chevron", "km_post", "milestone", "convex_mirror")):
        return "billboard_sign"
    if (
        k.startswith("prop_")
        or k in ("street_lamp", "slalom_cone")
        or any(
            t in k
            for t in (
                "lamp_",
                "utility_pole",
                "traffic_light",
                "barrier",
                "bollard",
                "crane",
                "pylon",
                "telecom_tower",
                "planter",
                "bus_stop",
                "cafe_set",
                "guard_booth",
                "sidewalk_",
                "fence",
                "trash",
                "cabinet",
                "cargo_stack",
            )
        )
    ):
        return "prop"
    if is_hero or k.startswith(("kit_", "hero_")) or any(
        t in k
        for t in (
            "house",
            "shop",
            "factory",
            "warehouse",
            "showroom",
            "tower",
            "terminal",
            "canopy",
            "station",
            "garage",
            "hall",
            "stall",
            "pavilion",
            "cluster",
            "block",
            "depot",
            "yard",
            "eatery",
            "cafe",
            "compound",
            "shed",
            "office",
            "container_canyon",
            "boulder",
            "strip",
        )
    ):
        return "building"
    return "prop"


def _read_glb_aabb_3d(glb_path: str) -> Aabb3D | None:
    if glb_path in _GLB_AABB_CACHE:
        return _GLB_AABB_CACHE[glb_path]
    if not os.path.isfile(glb_path):
        return None
    try:
        with open(glb_path, "rb") as f:
            data = f.read()
        if len(data) < 20 or data[:4] != b"glTF":
            return None
        json_len = struct.unpack_from("<I", data, 12)[0]
        gltf = json.loads(data[20 : 20 + json_len].decode("utf-8"))
        bin_off = 20 + json_len
        bin_data = b""
        if bin_off + 8 <= len(data):
            bin_len, bin_type = struct.unpack_from("<I4s", data, bin_off)
            if bin_type == b"BIN\x00":
                bin_data = data[bin_off + 8 : bin_off + 8 + bin_len]
    except Exception:
        return None

    min_x = min_y = min_z = 1e30
    max_x = max_y = max_z = -1e30
    found = False
    for mesh in gltf.get("meshes", []):
        for prim in mesh.get("primitives", []):
            pos_idx = prim.get("attributes", {}).get("POSITION")
            if pos_idx is None:
                continue
            acc = gltf["accessors"][pos_idx]
            amn, amx = acc.get("min"), acc.get("max")
            if isinstance(amn, list) and isinstance(amx, list) and len(amn) >= 3 and len(amx) >= 3:
                min_x, min_y, min_z = min(min_x, float(amn[0])), min(min_y, float(amn[1])), min(min_z, float(amn[2]))
                max_x, max_y, max_z = max(max_x, float(amx[0])), max(max_y, float(amx[1])), max(max_z, float(amx[2]))
                found = True
            elif bin_data:
                bv = gltf["bufferViews"][acc["bufferView"]]
                off = bv.get("byteOffset", 0) + acc.get("byteOffset", 0)
                stride = bv.get("byteStride", 12)
                for i in range(int(acc["count"])):
                    vx, vy, vz = struct.unpack_from("<fff", bin_data, off + i * stride)
                    min_x, min_y, min_z = min(min_x, vx), min(min_y, vy), min(min_z, vz)
                    max_x, max_y, max_z = max(max_x, vx), max(max_y, vy), max(max_z, vz)
                    found = True
    if not found:
        return None
    res: Aabb3D = (min_x, max_x, min_y, max_y, min_z, max_z)
    _GLB_AABB_CACHE[glb_path] = res
    return res


def load_catalog_aabbs_3d(repo_root: str) -> dict[str, Aabb3D]:
    """Load exact 3D local AABBs from all GLBs referenced in data/world_catalogs/*.json."""
    root_abs = os.path.abspath(repo_root)
    if root_abs in _CATALOG_AABB_CACHE:
        return _CATALOG_AABB_CACHE[root_abs]
    cat_dir = os.path.join(root_abs, "data", "world_catalogs")
    out: dict[str, Aabb3D] = {}
    if os.path.isdir(cat_dir):
        for fn in sorted(os.listdir(cat_dir)):
            if not fn.endswith(".json"):
                continue
            try:
                with open(os.path.join(cat_dir, fn), "r", encoding="utf-8") as f:
                    cdata = json.load(f)
            except Exception:
                continue
            ac = cdata.get("asset_catalog")
            if not isinstance(ac, dict):
                continue
            for atype, res_path in ac.items():
                if not isinstance(res_path, str):
                    continue
                rel = res_path.replace("res://", "").replace("/", os.sep)
                aabb = _read_glb_aabb_3d(os.path.join(root_abs, rel))
                if aabb is not None:
                    out[str(atype)] = aabb
    _CATALOG_AABB_CACHE[root_abs] = out
    return out


def item_world_obb_and_y(
    item: dict[str, Any],
    aabb: Aabb3D,
    inset_frac: float = 0.0,
) -> tuple[ObbPoly, float, float, float, float]:
    """Compute world XZ OBB polygon (4 corners), center (cx, cz), and (wmin_y, wmax_y)."""
    pos = item.get("pos", [0.0, 0.0, 0.0])
    px, py, pz = float(pos[0]), float(pos[1]), float(pos[2])
    sx, sy, sz = _item_scale3(item)
    yaw = _item_yaw(item)
    c, s = math.cos(yaw), math.sin(yaw)

    min_x, max_x, min_y, max_y, min_z, max_z = aabb
    ix = (max_x - min_x) * inset_frac
    iz = (max_z - min_z) * inset_frac
    lx0, lx1 = (min_x + ix) * sx, (max_x - ix) * sx
    lz0, lz1 = (min_z + iz) * sz, (max_z - iz) * sz
    # Godot Basis.from_euler(0, yaw, 0): X' = (c, 0, -s), Z' = (s, 0, c)
    corners: ObbPoly = [
        (px + c * lx0 + s * lz0, pz - s * lx0 + c * lz0),
        (px + c * lx1 + s * lz0, pz - s * lx1 + c * lz0),
        (px + c * lx1 + s * lz1, pz - s * lx1 + c * lz1),
        (px + c * lx0 + s * lz1, pz - s * lx0 + c * lz1),
    ]
    cx = 0.25 * (corners[0][0] + corners[1][0] + corners[2][0] + corners[3][0])
    cz = 0.25 * (corners[0][1] + corners[1][1] + corners[2][1] + corners[3][1])
    wy0, wy1 = py + min_y * sy, py + max_y * sy
    if wy0 > wy1:
        wy0, wy1 = wy1, wy0
    return corners, cx, cz, wy0, wy1


def sat_penetration_mtv(a: Sequence[Point2], b: Sequence[Point2]) -> tuple[float, float, float]:
    """Return (penetration_m, mtv_dx, mtv_dz) pushing A out of B (0.0 if separated)."""
    min_ov = 1e30
    best_ax = best_az = 0.0
    acx = 0.25 * sum(p[0] for p in a)
    acz = 0.25 * sum(p[1] for p in a)
    bcx = 0.25 * sum(p[0] for p in b)
    bcz = 0.25 * sum(p[1] for p in b)
    for poly in (a, b):
        n = len(poly)
        for i in range(n):
            p0, p1 = poly[i], poly[(i + 1) % n]
            ax, az = -(p1[1] - p0[1]), (p1[0] - p0[0])
            ln = math.hypot(ax, az)
            if ln < 1e-8:
                continue
            ax, az = ax / ln, az / ln
            pa = [p[0] * ax + p[1] * az for p in a]
            pb = [p[0] * ax + p[1] * az for p in b]
            ov = min(max(pa), max(pb)) - max(min(pa), min(pb))
            if ov <= 0.0:
                return 0.0, 0.0, 0.0
            if ov < min_ov:
                min_ov = ov
                # Ensure normal points from B toward A
                if (acx - bcx) * ax + (acz - bcz) * az < 0.0:
                    ax, az = -ax, -az
                best_ax, best_az = ax, az
    return (min_ov if min_ov < 1e29 else 0.0), best_ax, best_az


def y_overlaps(a0: float, a1: float, b0: float, b1: float, margin: float = 0.0) -> bool:
    return (a1 - margin) > b0 and (b1 - margin) > a0


def _seg_cross_2d(a: Point2, b: Point2, c: Point2, d: Point2) -> bool:
    def _ccw(p: Point2, q: Point2, r: Point2) -> float:
        return (q[0] - p[0]) * (r[1] - p[1]) - (q[1] - p[1]) * (r[0] - p[0])

    d1, d2 = _ccw(c, d, a), _ccw(c, d, b)
    d3, d4 = _ccw(a, b, c), _ccw(a, b, d)
    return ((d1 > 0.0 and d2 < 0.0) or (d1 < 0.0 and d2 > 0.0)) and (
        (d3 > 0.0 and d4 < 0.0) or (d3 < 0.0 and d4 > 0.0)
    )


def _expand_obb_xz(obb: Sequence[Point2], pad_m: float) -> ObbPoly:
    if pad_m <= 1e-6 or len(obb) < 4:
        return list(obb)
    cx = 0.25 * sum(p[0] for p in obb)
    cz = 0.25 * sum(p[1] for p in obb)
    out: ObbPoly = []
    for px, pz in obb:
        dx, dz = px - cx, pz - cz
        ln = math.hypot(dx, dz) or 1.0
        out.append((px + (dx / ln) * pad_m, pz + (dz / ln) * pad_m))
    return out


def seg_intersects_obb_xz(p0: Point2, p1: Point2, obb: Sequence[Point2], pad_m: float = 0.0) -> bool:
    test_obb = _expand_obb_xz(obb, pad_m) if pad_m > 0.0 else obb
    if point_in_polygon_xz(p0[0], p0[1], test_obb) or point_in_polygon_xz(p1[0], p1[1], test_obb):
        return True
    for i in range(len(test_obb)):
        if _seg_cross_2d(p0, p1, test_obb[i], test_obb[(i + 1) % len(test_obb)]):
            return True
    return False


def sample_sector_dem_y(sd: dict[str, Any], x: float, z: float, fallback: float = 0.0) -> float:
    """Bilinearly sample sector dem_heightfield matching DemTerrainMesher.gd."""
    dem = sd.get("dem_heightfield")
    if not isinstance(dem, dict):
        return fallback
    rows = dem.get("rows_s_to_n")
    if not isinstance(rows, list) or len(rows) < 2:
        return fallback
    nx = int(dem.get("nx", len(rows[0]) if rows[0] else 0))
    nz = int(dem.get("nz", len(rows)))
    if nx < 2 or nz < 2:
        return fallback
    bbox = dem.get("bbox_xz") if isinstance(dem.get("bbox_xz"), dict) else dem
    x0, x1 = float(bbox.get("x_min", 0.0)), float(bbox.get("x_max", 1.0))
    z0, z1 = float(bbox.get("z_min", 0.0)), float(bbox.get("z_max", 1.0))
    if abs(x1 - x0) < 1e-6 or abs(z1 - z0) < 1e-6:
        return fallback
    fx = clamp((x - x0) / (x1 - x0), 0.0, 1.0) * (nx - 1)
    fz = clamp((z1 - z) / (z1 - z0), 0.0, 1.0) * (nz - 1)
    ix = min(int(math.floor(fx)), nx - 2)
    iz = min(int(math.floor(fz)), nz - 2)
    tx, tz = fx - ix, fz - iz
    h00 = float(rows[iz][ix])
    h10 = float(rows[iz][ix + 1])
    h01 = float(rows[iz + 1][ix])
    h11 = float(rows[iz + 1][ix + 1])
    return (h00 * (1.0 - tx) + h10 * tx) * (1.0 - tz) + (h01 * (1.0 - tx) + h11 * tx) * tz


def _parse_poly_xz(raw: Any) -> list[Point2]:
    if not isinstance(raw, list):
        return []
    pts: list[Point2] = []
    for p in raw:
        if isinstance(p, (list, tuple)) and len(p) >= 2:
            pts.append((float(p[0]), float(p[-1])))
    return pts


def _extract_paved_lots(sd: dict[str, Any]) -> list[tuple[list[Point2], bool, float, str]]:
    out: list[tuple[list[Point2], bool, float, str]] = []
    for lv in sd.get("paved_lots") or []:
        if not isinstance(lv, dict):
            continue
        poly = _parse_poly_xz(lv.get("points_xz") or lv.get("polygon_xz") or lv.get("polygon_xyz") or [])
        if len(poly) >= 3:
            kind = str(lv.get("kind", "concrete_forecourt")).strip().lower()
            is_flat = bool(lv.get("flat_terrace", kind == "port_quay"))
            if is_flat:
                if "y" in lv:
                    top_y = float(lv["y"])
                elif "y_m" in lv:
                    top_y = float(lv["y_m"])
                else:
                    top_y = max(sample_sector_dem_y(sd, px, pz, 0.0) for px, pz in poly) + 0.08
            else:
                top_y = 0.0
            surf = str(lv.get("surface", "concrete")).strip().lower()
            out.append((poly, is_flat, top_y, surf))
    return out


def _sample_surface_info(
    sd: dict[str, Any],
    lots: list[tuple[list[Point2], bool, float, str]],
    x: float,
    z: float,
    fallback: float,
) -> tuple[float, bool, bool, str]:
    dem_y = sample_sector_dem_y(sd, x, z, fallback)
    matched = False
    best_flat = False
    best_y = -1e30
    best_surf = "dem"
    for poly, is_flat, top_y, surf in lots:
        if point_in_polygon_xz(x, z, poly):
            ly = top_y if is_flat else (dem_y + 0.085)
            if (not matched) or (is_flat and not best_flat) or (is_flat == best_flat and ly > best_y):
                matched = True
                best_flat = is_flat
                best_y = ly
                best_surf = surf
    if matched:
        return best_y, True, best_flat, best_surf
    return dem_y, False, False, "dem"


def _sample_surface_y(
    sd: dict[str, Any],
    lots: list[tuple[list[Point2], bool, float, str]],
    x: float,
    z: float,
    fallback: float,
) -> tuple[float, bool, str]:
    sy, in_lot, _, surf = _sample_surface_info(sd, lots, x, z, fallback)
    return sy, in_lot, surf


def _extract_rivers(sd: dict[str, Any]) -> list[tuple[list[Point2], float, str, tuple[float, float, float, float]]]:
    out: list[tuple[list[Point2], float, str, tuple[float, float, float, float]]] = []
    for rv in sd.get("river_polygons") or []:
        if not isinstance(rv, dict):
            continue
        poly = _parse_poly_xz(rv.get("points_xz") or rv.get("polygon_xz") or rv.get("polygon_xyz") or [])
        if len(poly) >= 3:
            wy = float(rv.get("water_y_m", rv.get("water_y", 0.0)))
            xs = [p[0] for p in poly]
            zs = [p[1] for p in poly]
            out.append((poly, wy, str(rv.get("id", "river")), (min(xs), max(xs), min(zs), max(zs))))
    return out


def _nearest_poly_edge_point(px: float, pz: float, poly: Sequence[Point2]) -> tuple[float, float, float, float, float]:
    """Return (dist, closest_x, closest_z, out_nx, out_nz) from point to polygon boundary."""
    best_d = 1e30
    bcx = px
    bcz = pz
    bnx, bnz = 1.0, 0.0
    n = len(poly)
    for i in range(n):
        x0, z0 = poly[i]
        x1, z1 = poly[(i + 1) % n]
        dx, dz = x1 - x0, z1 - z0
        l2 = dx * dx + dz * dz
        t = clamp(((px - x0) * dx + (pz - z0) * dz) / l2, 0.0, 1.0) if l2 > 1e-8 else 0.0
        cx, cz = x0 + dx * t, z0 + dz * t
        d = math.hypot(px - cx, pz - cz)
        if d < best_d:
            best_d = d
            bcx, bcz = cx, cz
            ll = math.sqrt(l2) or 1.0
            bnx, bnz = -dz / ll, dx / ll
    return best_d, bcx, bcz, bnx, bnz


def _sample_carved_dem_y(
    sd: dict[str, Any],
    x: float,
    z: float,
    rivers: Sequence[tuple[list[Point2], float, str, tuple[float, float, float, float]]] | Sequence[tuple[list[Point2], float, str]],
    fallback: float = 0.0,
) -> float:
    """Sample DEM height matching DemTerrainMesher.gd _apply_river_carve() exactly."""
    y = sample_sector_dem_y(sd, x, z, fallback)
    if not rivers:
        return y
    out_y = y
    for rv in rivers:
        poly, wy = rv[0], rv[1]
        if len(rv) >= 4:
            x0, x1, z0, z1 = rv[3]
            if x < x0 - RIVER_BANK_TAPER_M or x > x1 + RIVER_BANK_TAPER_M or z < z0 - RIVER_BANK_TAPER_M or z > z1 + RIVER_BANK_TAPER_M:
                continue
        if point_in_polygon_xz(x, z, poly):
            out_y = min(out_y, wy - RIVER_BED_DEPTH_M)
        else:
            ed, _, _, _, _ = _nearest_poly_edge_point(x, z, poly)
            if ed < RIVER_BANK_TAPER_M:
                t = smoothstep(0.0, RIVER_BANK_TAPER_M, ed)
                out_y = min(out_y, (wy - 0.65) * (1.0 - t) + y * t)
    return out_y


def _build_scene_records(
    sd: dict[str, Any], aabbs: dict[str, Aabb3D]
) -> dict[str, list[dict[str, Any]]]:
    buckets: dict[str, list[dict[str, Any]]] = {
        "building": [],
        "billboard_sign": [],
        "prop": [],
        "foliage": [],
        "vehicle": [],
        "rooftop": [],
    }
    sources = (
        ("hero_placements", True),
        ("buildings", False),
        ("props", False),
        ("foliage", False),
    )
    for list_key, is_hero in sources:
        arr = sd.get(list_key)
        if not isinstance(arr, list):
            continue
        for idx, item in enumerate(arr):
            if not isinstance(item, dict) or not isinstance(item.get("pos"), list):
                continue
            atype = _item_atype(item)
            aabb = aabbs.get(atype)
            if aabb is None:
                continue
            cat = classify_asset(atype, is_hero=is_hero)
            if cat not in buckets:
                continue
            obb, cx, cz, wy0, wy1 = item_world_obb_and_y(item, aabb, 0.0)
            obb_in, _, _, _, _ = item_world_obb_and_y(item, aabb, 0.05)
            buckets[cat].append(
                {
                    "list_key": list_key,
                    "idx": idx,
                    "item": item,
                    "atype": atype,
                    "is_hero": is_hero,
                    "aabb": aabb,
                    "obb": obb,
                    "obb_inset": obb_in,
                    "cx": cx,
                    "cz": cz,
                    "wmin_y": wy0,
                    "wmax_y": wy1,
                }
            )
    return buckets


def _wire_spans(sd: dict[str, Any]) -> list[tuple[int, Point2, Point2, float, float]]:
    out: list[tuple[int, Point2, Point2, float, float]] = []
    for wi, wd in enumerate(sd.get("overhead_wires") or []):
        if not isinstance(wd, dict):
            continue
        rp0, rp1 = wd.get("p0"), wd.get("p1")
        if not (isinstance(rp0, list) and isinstance(rp1, list) and len(rp0) >= 3 and len(rp1) >= 3):
            continue
        p0 = (float(rp0[0]), float(rp0[2]))
        p1 = (float(rp1[0]), float(rp1[2]))
        mode = str(wd.get("mode", "")).lower()
        y0 = sample_sector_dem_y(sd, p0[0], p0[1], float(rp0[1])) if mode == "pole_span" else float(rp0[1])
        y1 = sample_sector_dem_y(sd, p1[0], p1[1], float(rp1[1])) if mode == "pole_span" else float(rp1[1])
        ymin, ymax = min(y0, y1), max(y0, y1)
        wmin = ymin + (5.2 if mode == "pole_span" else -0.8)
        wmax = ymax + (8.4 if mode == "pole_span" else 2.5)
        out.append((wi, p0, p1, wmin, wmax))
    return out


def audit_sector_spatial(
    sd: dict[str, Any],
    repo_root: str,
    aabbs: dict[str, Aabb3D] | None = None,
) -> dict[str, Any]:
    """Audit all 8 3D spatial conflict & grounding classes on a sector JSON dict."""
    cat_aabbs = aabbs if aabbs is not None else load_catalog_aabbs_3d(repo_root)
    buckets = _build_scene_records(sd, cat_aabbs)
    buildings = buckets["building"]
    signs = buckets["billboard_sign"]
    props = buckets["prop"]
    foliage = buckets["foliage"]
    vehicles = buckets["vehicle"]
    rooftops = buckets["rooftop"]
    wires = _wire_spans(sd)
    lots = _extract_paved_lots(sd)
    rivers = _extract_rivers(sd)

    res: dict[str, list[dict[str, Any]]] = {
        "billboard_vs_building": [],
        "wire_vs_billboard": [],
        "prop_vs_building": [],
        "building_vs_building": [],
        "foliage_vs_building": [],
        "rooftop_misaligned": [],
        "reeds_off_waterline": [],
        "belt23_floating": [],
        "vehicles_floating": [],
    }

    # 1. Billboard / sign vs building
    for sr in signs:
        for br in buildings:
            if abs(sr["cx"] - br["cx"]) > 55.0 or abs(sr["cz"] - br["cz"]) > 55.0:
                continue
            if not y_overlaps(sr["wmin_y"], sr["wmax_y"], br["wmin_y"], br["wmax_y"], 0.05):
                continue
            pen, _, _ = sat_penetration_mtv(sr["obb"], br["obb"])
            if pen > 0.02:
                res["billboard_vs_building"].append(
                    {"list_key": sr["list_key"], "idx": sr["idx"], "sign_type": sr["atype"], "bldg_type": br["atype"], "pen_m": r2(pen), "pos": sr["item"]["pos"]}
                )

    # 2. Wire vs billboard
    for wi, p0, p1, wy0, wy1 in wires:
        mx, mz = 0.5 * (p0[0] + p1[0]), 0.5 * (p0[1] + p1[1])
        hlen = 0.5 * math.hypot(p1[0] - p0[0], p1[1] - p0[1]) + 25.0
        for sr in signs:
            if "billboard" not in sr["atype"].lower():
                continue
            if math.hypot(sr["cx"] - mx, sr["cz"] - mz) > hlen:
                continue
            if y_overlaps(wy0, wy1, sr["wmin_y"], sr["wmax_y"], 0.0) and seg_intersects_obb_xz(p0, p1, sr["obb"], pad_m=1.45):
                res["wire_vs_billboard"].append(
                    {"list_key": sr["list_key"], "idx": sr["idx"], "wire_idx": wi, "billboard": sr["atype"], "pos": sr["item"]["pos"]}
                )

    # 3. Prop vs building (allow fence-vs-fence joints; detect fence-vs-building clips)
    for pr in props:
        if _is_exempt_overlap(pr["atype"]):
            continue
        p_fence = _is_fence_type(pr["atype"])
        for br in buildings:
            if _is_exempt_overlap(br["atype"]):
                continue
            if p_fence and _is_fence_type(br["atype"]):
                continue
            if abs(pr["cx"] - br["cx"]) > 55.0 or abs(pr["cz"] - br["cz"]) > 55.0:
                continue
            if not y_overlaps(pr["wmin_y"], pr["wmax_y"], br["wmin_y"], br["wmax_y"], 0.10):
                continue
            pen, _, _ = sat_penetration_mtv(pr["obb"], br["obb"])
            if pen > 0.18:
                res["prop_vs_building"].append(
                    {"list_key": pr["list_key"], "idx": pr["idx"], "prop_type": pr["atype"], "bldg_type": br["atype"], "pen_m": r2(pen), "pos": pr["item"]["pos"]}
                )

    # 4. Non-exempt building vs building (allow fence-vs-fence joints; detect fence-vs-building clips)
    nb = len(buildings)
    for i in range(nb):
        a = buildings[i]
        if _is_exempt_overlap(a["atype"]):
            continue
        a_fence = _is_fence_type(a["atype"])
        for j in range(i + 1, nb):
            b = buildings[j]
            if _is_exempt_overlap(b["atype"]):
                continue
            if a_fence and _is_fence_type(b["atype"]):
                continue
            if abs(a["cx"] - b["cx"]) > 85.0 or abs(a["cz"] - b["cz"]) > 85.0:
                continue
            if not y_overlaps(a["wmin_y"], a["wmax_y"], b["wmin_y"], b["wmax_y"], 0.25):
                continue
            pen, _, _ = sat_penetration_mtv(a["obb"], b["obb"])
            if pen > 0.35:
                res["building_vs_building"].append(
                    {"a_key": a["list_key"], "a_idx": a["idx"], "b_key": b["list_key"], "b_idx": b["idx"], "a": a["atype"], "b": b["atype"], "pen_m": r2(pen), "pos_a": a["item"]["pos"]}
                )

    # 5. Foliage vs building (tightened Rev 6.7 OBB inset=0.05, min_pen=0.60 forest / 0.35 tree)
    for fr in foliage:
        fkl = fr["atype"].lower()
        min_pen = 0.60 if (fkl.startswith("forest_") or "treeline" in fkl) else 0.35
        for br in buildings:
            if _is_exempt_overlap(br["atype"]):
                continue
            if abs(fr["cx"] - br["cx"]) > 75.0 or abs(fr["cz"] - br["cz"]) > 75.0:
                continue
            if not y_overlaps(fr["wmin_y"], fr["wmax_y"], br["wmin_y"], br["wmax_y"], 0.25):
                continue
            pen, _, _ = sat_penetration_mtv(fr["obb_inset"], br["obb"])
            if pen > min_pen:
                res["foliage_vs_building"].append(
                    {"list_key": fr["list_key"], "idx": fr["idx"], "fol_type": fr["atype"], "bldg_type": br["atype"], "pen_m": r2(pen), "pos": fr["item"]["pos"]}
                )

    # 6. Rooftop tank/AC sync
    for rr in rooftops:
        best_y = -1e30
        host = ""
        for br in buildings:
            if abs(rr["cx"] - br["cx"]) > 40.0 or abs(rr["cz"] - br["cz"]) > 40.0:
                continue
            if point_in_polygon_xz(rr["cx"], rr["cz"], br["obb"]) and br["wmax_y"] > best_y:
                best_y = br["wmax_y"]
                host = br["atype"]
        if best_y < -1e20 or abs(rr["wmin_y"] - best_y) > 0.35:
            res["rooftop_misaligned"].append(
                {"list_key": rr["list_key"], "idx": rr["idx"], "atype": rr["atype"], "wmin_y": r2(rr["wmin_y"]), "host_y": r2(best_y) if best_y > -1e20 else -999.0, "host": host, "pos": rr["item"]["pos"]}
            )

    # 7. River reeds waterline calibration (matching DemTerrainMesher._apply_river_carve)
    if rivers:
        rg_edges = (sd.get("road_graph") or {}).get("edges") or []
        audit_ridx = RoadClearanceIndex(rg_edges, sd.get("scenic_roads") or [], sd.get("junction_aprons") or []) if rg_edges else None
        for fr in foliage:
            if "river_reeds" not in fr["atype"].lower():
                continue
            pos = fr["item"]["pos"]
            rx, rz = float(pos[0]), float(pos[2])
            raw_y = sample_sector_dem_y(sd, rx, rz, float(pos[1]))
            carved_y = _sample_carved_dem_y(sd, rx, rz, rivers, float(pos[1]))
            in_river = any(point_in_polygon_xz(rx, rz, rv[0]) for rv in rivers)
            best_d = 1e30
            best_wy = 0.0
            for rv in rivers:
                poly, wy = rv[0], rv[1]
                d, _, _, _, _ = _nearest_poly_edge_point(rx, rz, poly)
                if d < best_d:
                    best_d = d
                    best_wy = wy
            bridge_cliff = (raw_y > best_wy + 2.5) and (audit_ridx is not None and audit_ridx.min_clearance(rx, rz) < 16.0)
            if in_river or bridge_cliff or best_d > 35.0 or abs(carved_y - best_wy) > 0.65:
                res["reeds_off_waterline"].append(
                    {
                        "list_key": fr["list_key"],
                        "idx": fr["idx"],
                        "pos": pos,
                        "dem_y": r2(carved_y),
                        "water_y": r2(best_wy),
                        "dy": r2(carved_y - best_wy),
                        "in_river": in_river,
                        "bridge_cliff": bridge_cliff,
                    }
                )

    # 8. Belt 2-3 clusters, non-hero regular buildings & parked vehicles ground-seating
    for br in buildings:
        kl = br["atype"].lower()
        is_b23 = any(tok in kl for tok in BELT23_CLUSTER_TOKENS)
        if is_b23:
            min_g = min(_sample_carved_dem_y(sd, cx, cz, rivers, br["wmin_y"]) for cx, cz in br["obb"])
            if br["wmin_y"] - min_g > 0.35:
                res["belt23_floating"].append(
                    {"list_key": br["list_key"], "idx": br["idx"], "atype": br["atype"], "gap_m": r2(br["wmin_y"] - min_g), "pos": br["item"]["pos"]}
                )
        elif (
            not br["is_hero"]
            and not _is_protected_item(br["item"])
            and not _is_exempt_overlap(br["atype"])
            and not _is_fence_type(br["atype"])
            and not bool(br["item"].get("no_ground_snap", False))
        ):
            surf_y, _, is_flat, _ = _sample_surface_info(sd, lots, br["cx"], br["cz"], br["wmin_y"])
            if not is_flat:
                # Check if any footprint corner sits on a flat_terrace lot (e.g. port quay edge)
                for cx, cz in br["obb"]:
                    cy_f, _, c_flat, _ = _sample_surface_info(sd, lots, cx, cz, br["wmin_y"])
                    if c_flat:
                        surf_y, is_flat = cy_f, True
                        break
            if is_flat:
                if br["wmin_y"] - surf_y > 0.65:
                    res["belt23_floating"].append(
                        {"list_key": br["list_key"], "idx": br["idx"], "atype": br["atype"], "gap_m": r2(br["wmin_y"] - surf_y), "pos": br["item"]["pos"]}
                    )
            else:
                min_g = min(_sample_carved_dem_y(sd, cx, cz, rivers, br["wmin_y"]) for cx, cz in br["obb"])
                if br["wmin_y"] - min_g > 0.65:
                    res["belt23_floating"].append(
                        {"list_key": br["list_key"], "idx": br["idx"], "atype": br["atype"], "gap_m": r2(br["wmin_y"] - min_g), "pos": br["item"]["pos"]}
                    )
    for vr in vehicles:
        if _is_protected_item(vr["item"]) or bool(vr["item"].get("in_terminal_bay", False)):
            continue
        sy, _, _ = _sample_surface_y(sd, lots, vr["cx"], vr["cz"], vr["wmin_y"])
        # Skip carved lower terminal plazas / underpasses (>2.5m delta matches SectorAssetBatcher._align_parked_vehicle_to_surface)
        if abs(vr["wmin_y"] - sy) > 2.5:
            continue
        if vr["wmin_y"] - sy > 0.25:
            res["vehicles_floating"].append(
                {"list_key": vr["list_key"], "idx": vr["idx"], "atype": vr["atype"], "gap_m": r2(vr["wmin_y"] - sy), "pos": vr["item"]["pos"]}
            )

    counts = {k: len(v) for k, v in res.items()}
    return {"counts": counts, "issues": res}


def _building_keep_priority(rec: dict[str, Any]) -> int:
    if rec["is_hero"] or _is_protected_item(rec["item"]):
        return 100
    if _is_fence_type(rec["atype"]):
        return 20
    it = rec["item"]
    kl = rec["atype"].lower()
    if it.get("v0227_tag") or it.get("v0225_tag"):
        return 85
    if any(t in kl for t in ("shophouse_row", "town_shophouse", "belt2_town_roofline", "belt3_urban_horizon", "belt3_kcn_horizon")):
        return 75
    if any(t in kl for t in ("factory_complex", "highway_showroom", "market_hall", "silo_mega", "factory_white")):
        return 65
    if any(t in kl for t in ("belt3_", "belt2_", "midrise_cluster", "skyline_cluster", "kcn_vertical")):
        return 30
    return 50


def _try_shift_item(
    item: dict[str, Any],
    aabb: Aabb3D,
    dx: float,
    dz: float,
    buildings: Sequence[dict[str, Any]],
    skip_id: int,
    road_idx: RoadClearanceIndex | None,
    min_road_gap: float,
    wires: Sequence[tuple[int, Point2, Point2, float, float]] = (),
    check_wires: bool = False,
    inset_frac: float = 0.0,
    bldg_pen_tol: float = 0.02,
    self_atype: str = "",
) -> bool:
    old_pos = list(item["pos"])
    item["pos"] = [r3(old_pos[0] + dx), old_pos[1], r3(old_pos[2] + dz)]
    obb, cx, cz, wy0, wy1 = item_world_obb_and_y(item, aabb, inset_frac)
    ok = True
    if road_idx is not None:
        for px, pz in [(cx, cz)] + list(obb):
            if road_idx.min_clearance(px, pz) < min_road_gap:
                ok = False
                break
    if ok:
        self_fence = _is_fence_type(self_atype) if self_atype else False
        for br in buildings:
            if id(br["item"]) == skip_id or _is_exempt_overlap(br["atype"]):
                continue
            if self_fence and _is_fence_type(br["atype"]):
                continue
            if abs(cx - br["cx"]) > 85.0 or abs(cz - br["cz"]) > 85.0:
                continue
            if not y_overlaps(wy0, wy1, br["wmin_y"], br["wmax_y"], 0.05):
                continue
            pen, _, _ = sat_penetration_mtv(obb, br["obb"])
            if pen > bldg_pen_tol:
                ok = False
                break
    if ok and check_wires:
        full_obb, _, _, fwy0, fwy1 = item_world_obb_and_y(item, aabb, 0.0)
        for _, p0, p1, wy_min, wy_max in wires:
            if y_overlaps(wy_min, wy_max, fwy0, fwy1, 0.0) and seg_intersects_obb_xz(p0, p1, full_obb, pad_m=1.45):
                ok = False
                break
    if not ok:
        item["pos"] = old_pos
    return ok


def solve_sector_spatial(
    sd: dict[str, Any],
    repo_root: str,
    aabbs: dict[str, Aabb3D] | None = None,
    road_clearance: RoadClearanceIndex | None = None,
    add_lot_tree_curbs: bool = True,
) -> dict[str, int]:
    """Deterministically resolve all 3D spatial overlaps, floating roofs/clusters & shoreline reeds in-place."""
    cat_aabbs = aabbs if aabbs is not None else load_catalog_aabbs_3d(repo_root)
    road_idx = road_clearance
    if road_idx is None:
        edges = (sd.get("road_graph") or {}).get("edges") or sd.get("edges") or []
        scenic = sd.get("scenic_roads") or []
        aprons = sd.get("junction_aprons") or []
        if edges or scenic:
            road_idx = RoadClearanceIndex(edges, scenic, aprons)

    lots = _extract_paved_lots(sd)
    rivers = _extract_rivers(sd)
    stats: dict[str, int] = {
        "billboards_shifted": 0,
        "billboards_removed": 0,
        "wire_billboards_shifted": 0,
        "wire_billboards_removed": 0,
        "props_shifted": 0,
        "props_removed": 0,
        "buildings_shifted": 0,
        "buildings_removed": 0,
        "foliage_shifted": 0,
        "foliage_removed": 0,
        "rooftops_snapped": 0,
        "rooftops_removed": 0,
        "reeds_calibrated": 0,
        "reeds_removed": 0,
        "belt23_grounded": 0,
        "vehicles_grounded": 0,
        "lot_tree_curbs_added": 0,
    }

    def _delete_indices(list_key: str, indices: set[int]) -> None:
        if not indices:
            return
        arr = sd.get(list_key)
        if isinstance(arr, list):
            sd[list_key] = [it for i, it in enumerate(arr) if i not in indices]

    # --- PASS 4 FIRST: Resolve non-exempt building-vs-building overlaps so downstream passes see clean footprints ---
    buckets = _build_scene_records(sd, cat_aabbs)
    buildings = buckets["building"]
    del_bldg: dict[str, set[int]] = {"buildings": set(), "props": set()}
    for i in range(len(buildings)):
        a = buildings[i]
        if a["idx"] in del_bldg.get(a["list_key"], set()) or _is_exempt_overlap(a["atype"]):
            continue
        a_fence = _is_fence_type(a["atype"])
        for j in range(i + 1, len(buildings)):
            b = buildings[j]
            if b["idx"] in del_bldg.get(b["list_key"], set()) or _is_exempt_overlap(b["atype"]):
                continue
            if a_fence and _is_fence_type(b["atype"]):
                continue
            if abs(a["cx"] - b["cx"]) > 85.0 or abs(a["cz"] - b["cz"]) > 85.0:
                continue
            if not y_overlaps(a["wmin_y"], a["wmax_y"], b["wmin_y"], b["wmax_y"], 0.25):
                continue
            pen, mx, mz = sat_penetration_mtv(a["obb"], b["obb"])
            if pen <= 0.35:
                continue
            pa, pb = _building_keep_priority(a), _building_keep_priority(b)
            loser, winner, dir_s = (b, a, -1.0) if pa >= pb else (a, b, 1.0)
            if loser["is_hero"] or _is_protected_item(loser["item"]):
                continue
            active_b = [r for r in buildings if r["idx"] not in del_bldg.get(r["list_key"], set())]
            moved = False
            for mult in (1.0, 1.4, 2.0):
                step = (pen + 0.35) * mult
                if _try_shift_item(
                    loser["item"], loser["aabb"], mx * dir_s * step, mz * dir_s * step,
                    active_b, id(loser["item"]), road_idx, 2.2, bldg_pen_tol=0.32,
                    self_atype=loser["atype"],
                ):
                    obb, cx, cz, wy0, wy1 = item_world_obb_and_y(loser["item"], loser["aabb"], 0.0)
                    loser["obb"], loser["cx"], loser["cz"], loser["wmin_y"], loser["wmax_y"] = obb, cx, cz, wy0, wy1
                    stats["buildings_shifted"] += 1
                    moved = True
                    break
            if not moved and loser["list_key"] in del_bldg:
                del_bldg[loser["list_key"]].add(loser["idx"])
                stats["buildings_removed"] += 1
    for lk, idxs in del_bldg.items():
        _delete_indices(lk, idxs)

    # --- PASS 8A BEFORE ROOFTOP SYNC: Ground-seat Belt 2-3 clusters & floating non-hero regular buildings ---
    buckets = _build_scene_records(sd, cat_aabbs)
    for br in buckets["building"]:
        kl = br["atype"].lower()
        is_b23 = any(tok in kl for tok in BELT23_CLUSTER_TOKENS)
        sy = _item_scale3(br["item"])[1]
        if is_b23:
            min_g = min(_sample_carved_dem_y(sd, cx, cz, rivers, br["wmin_y"]) for cx, cz in br["obb"])
            tgt_y = r3(min_g - br["aabb"][2] * sy - 0.25)
            if br["wmin_y"] - min_g > 0.20:
                br["item"]["pos"][1] = tgt_y
                stats["belt23_grounded"] += 1
        elif (
            not br["is_hero"]
            and not _is_protected_item(br["item"])
            and not _is_exempt_overlap(br["atype"])
            and not _is_fence_type(br["atype"])
            and not bool(br["item"].get("no_ground_snap", False))
        ):
            surf_y, _, is_flat, _ = _sample_surface_info(sd, lots, br["cx"], br["cz"], br["wmin_y"])
            if not is_flat:
                for cx, cz in br["obb"]:
                    cy_f, _, c_flat, _ = _sample_surface_info(sd, lots, cx, cz, br["wmin_y"])
                    if c_flat:
                        surf_y, is_flat = cy_f, True
                        break
            if is_flat:
                if br["wmin_y"] - surf_y > 0.65:
                    br["item"]["pos"][1] = r3(surf_y - br["aabb"][2] * sy - 0.08)
                    stats["belt23_grounded"] += 1
            else:
                min_g = min(_sample_carved_dem_y(sd, cx, cz, rivers, br["wmin_y"]) for cx, cz in br["obb"])
                if br["wmin_y"] - min_g > 0.65:
                    br["item"]["pos"][1] = r3(min_g - br["aabb"][2] * sy - 0.15)
                    stats["belt23_grounded"] += 1

    # Rebuild after building overlap & ground-seating passes so Pass 1, 2, 3, 5, 6 see final roof/wall heights
    buckets = _build_scene_records(sd, cat_aabbs)
    buildings = buckets["building"]
    wires = _wire_spans(sd)

    # --- PASS 1 & 2: Billboard / Sign vs Building & Overhead Wires ---
    del_sign: dict[str, set[int]] = {"props": set(), "buildings": set(), "foliage": set()}
    for sr in buckets["billboard_sign"]:
        if sr["is_hero"] or _is_protected_item(sr["item"]):
            continue
        hit_bldg = None
        hit_mtv = (0.0, 0.0, 0.0)
        for br in buildings:
            if abs(sr["cx"] - br["cx"]) > 55.0 or abs(sr["cz"] - br["cz"]) > 55.0:
                continue
            if not y_overlaps(sr["wmin_y"], sr["wmax_y"], br["wmin_y"], br["wmax_y"], 0.05):
                continue
            pen, mx, mz = sat_penetration_mtv(sr["obb"], br["obb"])
            if pen > 0.02:
                hit_bldg = br
                hit_mtv = (pen, mx, mz)
                break
        is_bb = "billboard" in sr["atype"].lower()
        hit_wire = None
        if is_bb:
            for wi, p0, p1, wy0, wy1 in wires:
                if y_overlaps(wy0, wy1, sr["wmin_y"], sr["wmax_y"], 0.0) and seg_intersects_obb_xz(p0, p1, sr["obb"], pad_m=1.45):
                    hit_wire = (p0, p1)
                    break
        if hit_bldg is None and hit_wire is None:
            continue

        shifted = False
        cands: list[tuple[float, float]] = []
        if hit_bldg is not None:
            pen, mx, mz = hit_mtv
            tx, tz = -mz, mx
            for d in (pen + 0.6, pen + 1.8, pen + 3.2, pen + 5.0):
                cands.append((mx * d, mz * d))
                cands.append((mx * d + tx * 2.5, mz * d + tz * 2.5))
                cands.append((mx * d - tx * 2.5, mz * d - tz * 2.5))
        if hit_wire is not None:
            p0, p1 = hit_wire
            wdx, wdz = p1[0] - p0[0], p1[1] - p0[1]
            wl = math.hypot(wdx, wdz) or 1.0
            nx, nz = -wdz / wl, wdx / wl
            for d in (3.0, -3.0, 5.0, -5.0, 7.0, -7.0):
                cands.append((nx * d, nz * d))
        for dx, dz in cands:
            if _try_shift_item(
                sr["item"], sr["aabb"], dx, dz, buildings, id(sr["item"]),
                road_idx, 1.5, wires=wires, check_wires=is_bb, bldg_pen_tol=0.01,
            ):
                if hit_bldg is not None:
                    stats["billboards_shifted"] += 1
                else:
                    stats["wire_billboards_shifted"] += 1
                shifted = True
                break
        if not shifted and sr["list_key"] in del_sign:
            del_sign[sr["list_key"]].add(sr["idx"])
            if hit_bldg is not None:
                stats["billboards_removed"] += 1
            else:
                stats["wire_billboards_removed"] += 1

    # --- PASS 3: Street Props / Awnings / Pots / Poles / Pylons / Fences vs Building ---
    for pr in buckets["prop"]:
        if pr["is_hero"] or _is_protected_item(pr["item"]) or _is_exempt_overlap(pr["atype"]):
            continue
        p_fence = _is_fence_type(pr["atype"])
        hit_mtv = None
        for br in buildings:
            if _is_exempt_overlap(br["atype"]):
                continue
            if p_fence and _is_fence_type(br["atype"]):
                continue
            if abs(pr["cx"] - br["cx"]) > 55.0 or abs(pr["cz"] - br["cz"]) > 55.0:
                continue
            if not y_overlaps(pr["wmin_y"], pr["wmax_y"], br["wmin_y"], br["wmax_y"], 0.10):
                continue
            pen, mx, mz = sat_penetration_mtv(pr["obb"], br["obb"])
            if pen > 0.18:
                hit_mtv = (pen, mx, mz)
                break
        if hit_mtv is None:
            continue
        pen, mx, mz = hit_mtv
        old_x, old_z = float(pr["item"]["pos"][0]), float(pr["item"]["pos"][2])
        is_pole = "utility_pole" in pr["atype"].lower()
        shifted = False
        for d in (pen + 0.35, pen + 0.90, pen + 1.80, pen + 3.20):
            if _try_shift_item(
                pr["item"], pr["aabb"], mx * d, mz * d, buildings, id(pr["item"]),
                road_idx, 1.35, bldg_pen_tol=0.14, self_atype=pr["atype"],
            ):
                if is_pole:
                    nx, nz = float(pr["item"]["pos"][0]), float(pr["item"]["pos"][2])
                    for wd in sd.get("overhead_wires") or []:
                        if not isinstance(wd, dict):
                            continue
                        for ek in ("p0", "p1"):
                            ep = wd.get(ek)
                            if isinstance(ep, list) and len(ep) >= 3 and math.hypot(float(ep[0]) - old_x, float(ep[2]) - old_z) <= 0.65:
                                ep[0], ep[2] = r3(nx), r3(nz)
                stats["props_shifted"] += 1
                shifted = True
                break
        if not shifted and not is_pole and pr["list_key"] in del_sign:
            del_sign[pr["list_key"]].add(pr["idx"])
            stats["props_removed"] += 1

    # --- PASS 5: Foliage vs Building (tightened Rev 6.7 inset=0.05, min_pen=0.60 forest / 0.35 tree) ---
    for fr in buckets["foliage"]:
        if _is_protected_item(fr["item"]):
            continue
        fkl = fr["atype"].lower()
        min_pen = 0.60 if (fkl.startswith("forest_") or "treeline" in fkl) else 0.35
        hit_mtv = None
        for br in buildings:
            if _is_exempt_overlap(br["atype"]):
                continue
            if abs(fr["cx"] - br["cx"]) > 75.0 or abs(fr["cz"] - br["cz"]) > 75.0:
                continue
            if not y_overlaps(fr["wmin_y"], fr["wmax_y"], br["wmin_y"], br["wmax_y"], 0.25):
                continue
            pen, mx, mz = sat_penetration_mtv(fr["obb_inset"], br["obb"])
            if pen > min_pen:
                hit_mtv = (pen, mx, mz)
                break
        if hit_mtv is None:
            continue
        pen, mx, mz = hit_mtv
        tx, tz = -mz, mx
        shifted = False
        cands_f: list[tuple[float, float]] = []
        for d in (pen + 0.55, pen + 1.40, pen + 2.80, pen + 4.50):
            cands_f.append((mx * d, mz * d))
            cands_f.append((mx * d + tx * 2.2, mz * d + tz * 2.2))
            cands_f.append((mx * d - tx * 2.2, mz * d - tz * 2.2))
        road_gap_f = 3.80 if fkl == "shrub_vn_highway_hedge" else 1.40
        for dx, dz in cands_f:
            if _try_shift_item(
                fr["item"], fr["aabb"], dx, dz, buildings, id(fr["item"]),
                road_idx, road_gap_f, inset_frac=0.05, bldg_pen_tol=min_pen * 0.85,
            ):
                stats["foliage_shifted"] += 1
                shifted = True
                break
        if not shifted and fr["list_key"] in del_sign:
            del_sign[fr["list_key"]].add(fr["idx"])
            stats["foliage_removed"] += 1

    # --- PASS 6: Rooftop Tank/AC Sync ---
    for rr in buckets["rooftop"]:
        best_y = -1e30
        host_r = None
        for br in buildings:
            if abs(rr["cx"] - br["cx"]) > 40.0 or abs(rr["cz"] - br["cz"]) > 40.0:
                continue
            if point_in_polygon_xz(rr["cx"], rr["cz"], br["obb"]) and br["wmax_y"] > best_y:
                best_y = br["wmax_y"]
                host_r = br
        if host_r is None:
            # Search nearest non-exempt building within 6.0 m and center onto its roof
            best_d = 6.0
            for br in buildings:
                if _is_exempt_overlap(br["atype"]):
                    continue
                d = math.hypot(rr["cx"] - br["cx"], rr["cz"] - br["cz"])
                if d < best_d:
                    best_d = d
                    host_r = br
                    best_y = br["wmax_y"]
            if host_r is not None:
                rr["item"]["pos"][0] = r3(host_r["cx"])
                rr["item"]["pos"][2] = r3(host_r["cz"])
        if host_r is not None and best_y > -1e20:
            sy = _item_scale3(rr["item"])[1]
            target_py = r3(best_y - rr["aabb"][2] * sy - 0.04)
            if abs(float(rr["item"]["pos"][1]) - target_py) > 0.03 or not rr["item"].get("no_ground_snap"):
                rr["item"]["pos"][1] = target_py
                rr["item"]["no_ground_snap"] = True
                stats["rooftops_snapped"] += 1
        elif rr["list_key"] in del_sign:
            del_sign[rr["list_key"]].add(rr["idx"])
            stats["rooftops_removed"] += 1

    # --- PASS 7: River Reeds Waterline Calibration (carved DEM, outside deep riverbed, keep >= 4/sector) ---
    if rivers:
        flat_polys = [poly for poly, is_flat, _, _ in lots if is_flat]
        hyacinth_cnt = sum(1 for fr in buckets["foliage"] if "hyacinth" in fr["atype"].lower())
        reed_recs = [fr for fr in buckets["foliage"] if "river_reeds" in fr["atype"].lower() and fr["idx"] not in del_sign.get(fr["list_key"], set())]
        calibrated_ok: list[dict[str, Any]] = []
        uncalibratable: list[dict[str, Any]] = []
        for fr in reed_recs:
            pos = fr["item"]["pos"]
            rx, rz = float(pos[0]), float(pos[2])
            raw_y = sample_sector_dem_y(sd, rx, rz, float(pos[1]))
            carved_y = _sample_carved_dem_y(sd, rx, rz, rivers, float(pos[1]))
            in_river = any(point_in_polygon_xz(rx, rz, rv[0]) for rv in rivers)
            best_riv = None
            best_d = 1e30
            for rv in rivers:
                poly, wy = rv[0], rv[1]
                d, ecx, ecz, enx, enz = _nearest_poly_edge_point(rx, rz, poly)
                if d < best_d:
                    best_d = d
                    best_riv = (poly, wy, ecx, ecz, enx, enz)
            if best_riv is None:
                uncalibratable.append(fr)
                continue
            poly, wy, ecx, ecz, enx, enz = best_riv
            bridge_cliff = (raw_y > wy + 2.5) and (road_idx is not None and road_idx.min_clearance(rx, rz) < 16.0)
            if (not in_river) and (not bridge_cliff) and best_d <= 35.0 and abs(carved_y - wy) <= 0.60:
                fr["item"]["pos"][1] = r3(min(carved_y, wy + 0.12) - 0.05)
                calibrated_ok.append(fr)
                continue
            # Search along outward edge normal for true shoreline bank outside ALL river polygons
            # where carved DEM meets waterline (|carved_y - wy| <= 0.45 m), avoiding roads/bridge ramps/quays/buildings
            found_pt = None
            best_score = 1e30
            for off in [k * 0.5 for k in range(-56, 57)]:
                tx, tz = ecx + enx * off, ecz + enz * off
                if any(point_in_polygon_xz(tx, tz, rv[0]) for rv in rivers):
                    continue
                rclr_t = road_idx.min_clearance(tx, tz) if road_idx is not None else 999.0
                if rclr_t < 3.0:
                    continue
                raw_ty = sample_sector_dem_y(sd, tx, tz, wy)
                if raw_ty > wy + 2.5 and rclr_t < 16.0:
                    continue
                if any(point_in_polygon_xz(tx, tz, fp) for fp in flat_polys):
                    continue
                ty = _sample_carved_dem_y(sd, tx, tz, rivers, wy)
                err = abs(ty - wy)
                if err > 0.45:
                    continue
                # Verify candidate shoreline point does not clip any non-exempt building
                hits_b = False
                for br in buildings:
                    if _is_exempt_overlap(br["atype"]):
                        continue
                    if abs(tx - br["cx"]) > 45.0 or abs(tz - br["cz"]) > 45.0:
                        continue
                    if point_in_polygon_xz(tx, tz, br["obb"]):
                        hits_b = True
                        break
                if hits_b:
                    continue
                # Prefer tight waterline fit close to the river bank edge
                score = err + 0.008 * abs(off)
                if score < best_score:
                    best_score = score
                    found_pt = (tx, min(ty, wy + 0.12) - 0.05, tz)
            if found_pt is not None:
                fr["item"]["pos"] = [r3(found_pt[0]), r3(found_pt[1]), r3(found_pt[2])]
                stats["reeds_calibrated"] += 1
                calibrated_ok.append(fr)
            else:
                uncalibratable.append(fr)
        total_valid = len(calibrated_ok) + hyacinth_cnt
        for fr in uncalibratable:
            if total_valid >= 4 and fr["list_key"] in del_sign:
                del_sign[fr["list_key"]].add(fr["idx"])
                stats["reeds_removed"] += 1
            else:
                total_valid += 1

    # Apply deletions from passes 1, 2, 3, 5, 6, 7
    for lk, idxs in del_sign.items():
        _delete_indices(lk, idxs)

    # --- PASS 8B: Parked Vehicle Seating & Concrete-Lot Tree Planter Curbs (including palms!) ---
    buckets = _build_scene_records(sd, cat_aabbs)

    for vr in buckets["vehicle"]:
        if _is_protected_item(vr["item"]) or bool(vr["item"].get("in_terminal_bay", False)):
            continue
        surf_y, _, _ = _sample_surface_y(sd, lots, vr["cx"], vr["cz"], vr["wmin_y"])
        # Preserve vehicles seated on carved plazas / road decks (matches SectorAssetBatcher.gd:467 2.5m guard)
        if abs(vr["wmin_y"] - surf_y) > 2.5:
            continue
        sy = _item_scale3(vr["item"])[1]
        tgt_y = r3(surf_y - vr["aabb"][2] * sy)
        if vr["wmin_y"] - surf_y > 0.20:
            vr["item"]["pos"][1] = tgt_y
            stats["vehicles_grounded"] += 1

    urban_lus: list[tuple[list[Point2], float, float, float, float]] = []
    for lu in sd.get("landuse_zones") or []:
        if not isinstance(lu, dict):
            continue
        if str(lu.get("kind", "")).strip().lower() not in ("urban", "commercial"):
            continue
        lpoly = _parse_poly_xz(lu.get("points_xz") or lu.get("polygon_xz") or lu.get("polygon_xyz") or [])
        if len(lpoly) >= 3:
            xs = [p[0] for p in lpoly]
            zs = [p[1] for p in lpoly]
            urban_lus.append((lpoly, min(xs), max(xs), min(zs), max(zs)))

    if add_lot_tree_curbs and (lots or urban_lus):
        props_list = sd.setdefault("props", [])
        existing_curbs = [
            (float(p["pos"][0]), float(p["pos"][2]))
            for p in props_list
            if isinstance(p, dict) and "planter_curb" in _item_atype(p).lower() and isinstance(p.get("pos"), list)
        ]
        curb_aabb = cat_aabbs.get("prop_vn_tree_planter_curb", (-0.90, 0.90, 0.0, 0.26, -0.90, 0.90))
        hard_lots = [
            (poly, is_flat, top_y, lsurf, min(p[0] for p in poly), max(p[0] for p in poly), min(p[1] for p in poly), max(p[1] for p in poly))
            for poly, is_flat, top_y, lsurf in lots
            if lsurf in ("concrete", "asphalt", "brick")
        ]
        for fr in buckets["foliage"]:
            kl = fr["atype"].lower()
            if not kl.startswith("tree_vn_"):
                continue
            pos = fr["item"]["pos"]
            tx, tz = float(pos[0]), float(pos[2])
            rclr = road_idx.min_clearance(tx, tz) if road_idx is not None else 999.0
            if rclr < 1.8:
                continue
            surf_y, in_lot, surf = _sample_surface_y(sd, lots, tx, tz, float(pos[1]))
            if not in_lot or surf not in ("concrete", "asphalt", "brick"):
                for poly, is_flat, top_y, lsurf, bx0, bx1, bz0, bz1 in hard_lots:
                    if tx < bx0 - 0.15 or tx > bx1 + 0.15 or tz < bz0 - 0.15 or tz > bz1 + 0.15:
                        continue
                    if _nearest_poly_edge_point(tx, tz, poly)[0] <= 0.10:
                        in_lot = True
                        surf = lsurf
                        surf_y = top_y if is_flat else (sample_sector_dem_y(sd, tx, tz, float(pos[1])) + 0.085)
                        break
            # QA-V0227-V2-P1-02: Also curb royal/coconut palms on urban/commercial concrete splat landuse (1.8..24m from road)
            if (not in_lot or surf not in ("concrete", "asphalt", "brick")) and kl in ("tree_vn_royal_palm", "tree_vn_coconut_palm") and rclr <= 24.0:
                for lpoly, bx0, bx1, bz0, bz1 in urban_lus:
                    if tx < bx0 or tx > bx1 or tz < bz0 or tz > bz1:
                        continue
                    if point_in_polygon_xz(tx, tz, lpoly):
                        in_lot = True
                        surf = "concrete"
                        surf_y = sample_sector_dem_y(sd, tx, tz, float(pos[1]))
                        break
            if not in_lot or surf not in ("concrete", "asphalt", "brick"):
                continue
            if any(math.hypot(tx - cx, tz - cz) <= 1.10 for cx, cz in existing_curbs):
                continue
            # Try standard 1.0 curb; fallback to compact 0.72 curb if close to a wall
            placed_curb = None
            for c_sc in (1.0, 0.72):
                cand = {
                    "asset_type": "prop_vn_tree_planter_curb",
                    "pos": [r3(tx), r3(surf_y), r3(tz)],
                    "yaw_rad": r3(_item_yaw(fr["item"])),
                    "scale": c_sc,
                    "v0227_tag": "v0227_lot_curb",
                }
                c_obb, ccx, ccz, cwy0, cwy1 = item_world_obb_and_y(cand, curb_aabb, 0.0)
                clips_b = False
                for br in buckets["building"]:
                    if _is_exempt_overlap(br["atype"]):
                        continue
                    if abs(ccx - br["cx"]) > 40.0 or abs(ccz - br["cz"]) > 40.0:
                        continue
                    if y_overlaps(cwy0, cwy1, br["wmin_y"], br["wmax_y"], 0.05) and sat_penetration_mtv(c_obb, br["obb"])[0] > 0.10:
                        clips_b = True
                        break
                if not clips_b:
                    placed_curb = cand
                    break
            if placed_curb is not None:
                props_list.append(placed_curb)
                existing_curbs.append((tx, tz))
                stats["lot_tree_curbs_added"] += 1

    return stats
