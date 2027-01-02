#!/usr/bin/env python3
"""Satellite + OSM 3-Ring Hyper-Real Street-View Living City Builder for seg_01_tphcm_bxmd
(v0.2.0 Rev 3 — ADR-0008 Rev 3).

Reads `_staging/geo/seg_01_city_scouting_data.json` (Esri Satellite + OSM full urban vector data)
alongside the real-geo mainline/DEM/river data and deterministically generates:
  1. Connected Interlinked Side-Road Loop Network:
     - 8 real OSM branching side-roads (5 loop-connected OPEN, 3 outer stubs w/ 3-barrier walls)
     - Loop 1 West (`sr_loop_gara_collector_w`) + drive-through `gara_binh_an_apron` + ramps
     - Loop 2 East (`sr_loop_tanvan_icd_e`) passing factories & ICD Tan Van container yard
     - Loop 3 East-Bank Bien Hoa (`sr_loop_bien_hoa_e`) rejoining `ml_east_bank` @ s=4,475 m
  2. Hero Landmarks: `hero_vn_repair_garage` (dead-centered over `gara_binh_an_apron`),
     `hero_metro_suoi_tien`, `metro_viaduct`, and 2 `hero_pedestrian_overpass`es
  3. Ring 1 High-Diversity Architecture (all 11 building GLBs + per-instance `tint_rgb`):
     - `kit_vn_shophouse_row_a/b/c`, `kit_vn_corner_building` at key intersection corners,
     - `kit_vn_factory_compound` (10..14), `kit_vn_apartment_midrise` (8..12),
     - `kit_vn_shophouse_a..d`, `kit_vn_warehouse_suburban`
  4. Ring 1 Street Life & Open-Median Crosswalks:
     - Explicit `median_breaks` (+-10.5 m) & 7 unobstructed `crosswalks` (`skip_median: false`)
     - 14 live animated countdown `prop_vn_traffic_light` gantries (`-X` arm inward, staggered `phase_offset_s`)
     - 45..60 `prop_vn_sidewalk_life` clusters, 7 `prop_vn_parked_coach` at BXMD, `prop_vn_bus_shelter`,
       `prop_vn_billboard`, `prop_vn_median_lamp`, `prop_vn_parked_street`
  5. Continuous VN Utility Poles (~44 m) & `overhead_wires` (`mode: "pole_span"`, `bundle: true`, ~110..150 spans)
  6. Compound Perimeter `fences` (`bxmd_fence`, `industrial_wall`, `residential_wall`)
  7. Intersection `road_details` (`lane_arrows`, `box_junctions`, `bay_markings`, `storm_grates`)
  8. Ring 2 + Ring 3 `city_blocks` (750..850 incl. >= 24 highrises & >= 140 containers),
     14..16 `treeline_curtains`, and ~30 `landuse_zones`.

Zero forbidden Unicode emojis. Strict roadway, loop, apron, ramp, hero, fence, and river invariants.
"""

from __future__ import annotations

import json
import math
import os
import random
from collections import Counter

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
CITY_SCOUT_PATH = os.path.join(REPO_ROOT, "_staging", "geo", "seg_01_city_scouting_data.json")

WATER_Y_M = 1.8
BRIDGE_EXCL_S0 = 3620.0
BRIDGE_EXCL_S1 = 4210.0

ROW_ASSETS = (
    "kit_vn_shophouse_row_a",
    "kit_vn_shophouse_row_b",
    "kit_vn_shophouse_row_c",
)
SINGLE_SHOP_ASSETS = (
    "kit_vn_shophouse_a",
    "kit_vn_shophouse_b",
    "kit_vn_shophouse_c",
    "kit_vn_shophouse_d",
)
ALL_BUILDING_ASSETS = (
    "kit_vn_shophouse_row_a",
    "kit_vn_shophouse_row_b",
    "kit_vn_shophouse_row_c",
    "kit_vn_corner_building",
    "kit_vn_factory_compound",
    "kit_vn_apartment_midrise",
    "kit_vn_warehouse_suburban",
    "kit_vn_shophouse_a",
    "kit_vn_shophouse_b",
    "kit_vn_shophouse_c",
    "kit_vn_shophouse_d",
)

# Exact verified binary GLB bounding-box widths & depths (width along local X, depth along local Z)
BUILDING_DIMS = {
    "kit_vn_shophouse_row_a": (27.6, 10.7),
    "kit_vn_shophouse_row_b": (27.6, 10.4),
    "kit_vn_shophouse_row_c": (27.6, 11.1),
    "kit_vn_corner_building": (12.4, 12.4),
    "kit_vn_factory_compound": (26.1, 16.4),
    "kit_vn_apartment_midrise": (22.0, 13.0),
    "kit_vn_warehouse_suburban": (17.1, 16.5),
    "kit_vn_shophouse_a": (5.6, 10.8),
    "kit_vn_shophouse_b": (5.8, 10.6),
    "kit_vn_shophouse_c": (6.4, 10.8),
    "kit_vn_shophouse_d": (7.4, 11.6),
}

# Subtle natural Vietnamese stucco/sunlight tint palette [0.88..1.06]
BUILDING_TINT_PALETTE = (
    [1.00, 1.00, 1.00],
    [1.05, 0.99, 0.91],
    [0.92, 1.01, 0.95],
    [0.93, 0.96, 1.04],
    [1.04, 0.94, 0.89],
    [0.96, 0.95, 0.89],
    [0.89, 0.93, 0.97],
    [1.03, 1.02, 0.92],
)

NEW_ASSET_PATHS = {
    "kit_vn_shophouse_row_a": "res://assets/world_vn/buildings/kit_vn_shophouse_row_a.glb",
    "kit_vn_shophouse_row_b": "res://assets/world_vn/buildings/kit_vn_shophouse_row_b.glb",
    "kit_vn_shophouse_row_c": "res://assets/world_vn/buildings/kit_vn_shophouse_row_c.glb",
    "kit_vn_corner_building": "res://assets/world_vn/buildings/kit_vn_corner_building.glb",
    "kit_vn_factory_compound": "res://assets/world_vn/buildings/kit_vn_factory_compound.glb",
    "kit_vn_apartment_midrise": "res://assets/world_vn/buildings/kit_vn_apartment_midrise.glb",
    "prop_vn_median_lamp": "res://assets/world_vn/props/prop_vn_median_lamp.glb",
    "prop_vn_traffic_light": "res://assets/world_vn/props/prop_vn_traffic_light.glb",
    "prop_vn_bus_shelter": "res://assets/world_vn/props/prop_vn_bus_shelter.glb",
    "prop_vn_billboard": "res://assets/world_vn/props/prop_vn_billboard.glb",
    "prop_vn_parked_coach": "res://assets/world_vn/props/prop_vn_parked_coach.glb",
    "prop_vn_parked_street": "res://assets/world_vn/props/prop_vn_parked_street.glb",
    "prop_vn_sidewalk_life": "res://assets/world_vn/props/prop_vn_sidewalk_life.glb",
}

# 8 authentic OSM-aligned branching side-roads (s_m, side, length_m, skew_deg, label, zone_id)
SIDE_ROAD_SPECS = [
    ("sr_hoang_huu_nam_w", 320.0, -1, 114.0, 8.0, "Hoang Huu Nam", "xa_lo_ha_noi"),
    ("sr_kdc710_w", 560.0, -1, 120.0, -10.0, "KDC 710", "xa_lo_ha_noi"),
    ("sr_duong400_e", 680.0, 1, 112.0, 11.0, "Duong 400", "xa_lo_ha_noi"),
    ("sr_binh_an_ind_w", 1180.0, -1, 124.0, 8.0, "Binh An Industrial", "xa_lo_ha_noi"),
    ("sr_binh_thang_e", 2160.0, 1, 116.0, 10.0, "Binh Thang", "tan_van"),
    ("sr_duong_so_15_w", 2630.0, -1, 110.0, 7.0, "Duong So 15", "tan_van"),
    ("sr_tan_van_icd_e", 3040.0, 1, 128.0, 3.0, "Tan Van ICD", "tan_van"),
    ("sr_bien_hoa_e", 4350.0, 1, 104.0, 2.0, "Bien Hoa East", "dong_nai_east"),
]

# Outer frontier stubs stay closed w/ 3-barrier VN roadwork wall (SCEN-v0.2.0-P1-07)
CLOSED_STUB_IDS = ("sr_hoang_huu_nam_w", "sr_duong400_e", "sr_duong_so_15_w")
# Loop-connected side-road arms stay 100% OPEN (0 barriers)
OPEN_LOOP_ARM_IDS = (
    "sr_kdc710_w",
    "sr_binh_an_ind_w",
    "sr_binh_thang_e",
    "sr_tan_van_icd_e",
    "sr_bien_hoa_e",
)

# Pedestrian overpass chainages (perpendicular across ml_urban_4lane, stair towers at |X| >= 15.2m)
OVERPASS_S_LIST = (460.0, 1920.0)

# Signalized intersections (s_m, side_road_side, phase_offset_s)
SIGNALIZED_INTERSECTIONS = (
    (320.0, -1, 0.0),
    (560.0, -1, 14.0),
    (680.0, 1, 28.0),
    (1180.0, -1, 40.0),
    (2160.0, 1, 8.0),
    (2630.0, -1, 22.0),
    (4350.0, 1, 34.0),
)

# Crosswalk chainages (all skip_median=False with matching explicit median_breaks)
CROSSWALK_SPECS = (
    (304.0, 22.0),
    (544.0, 22.0),
    (664.0, 22.0),
    (1164.0, 22.0),
    (2144.0, 22.0),
    (2614.0, 22.0),
    (4334.0, 20.0),
)


def r2(val: float) -> float:
    return round(float(val), 2)


def r4(val: float) -> float:
    return round(float(val), 4)


def clamp(v: float, lo: float, hi: float) -> float:
    return lo if v < lo else (hi if v > hi else v)


def smoothstep(u: float) -> float:
    t = clamp(u, 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def wrap_pi(rad: float) -> float:
    return math.atan2(math.sin(rad), math.cos(rad))


def normalize2(x: float, z: float) -> tuple[float, float]:
    l = math.hypot(x, z)
    if l < 1e-9:
        return (0.0, -1.0)
    return (x / l, z / l)


def right_from_fwd(tx: float, tz: float) -> tuple[float, float]:
    return (-tz, tx)


def yaw_from_tangent(tx: float, tz: float) -> float:
    return math.atan2(-tx, -tz)


def dist_point_to_segment_xz(px: float, pz: float, ax: float, az: float, bx: float, bz: float) -> float:
    abx, abz = bx - ax, bz - az
    l2 = abx * abx + abz * abz
    if l2 < 1e-9:
        return math.hypot(px - ax, pz - az)
    t = clamp(((px - ax) * abx + (pz - az) * abz) / l2, 0.0, 1.0)
    return math.hypot(px - (ax + abx * t), pz - (az + abz * t))


def dist_point_to_polyline_xz(px: float, pz: float, pts: list[list[float]]) -> float:
    best = 1e18
    for i in range(len(pts) - 1):
        d = dist_point_to_segment_xz(px, pz, pts[i][0], pts[i][1], pts[i + 1][0], pts[i + 1][1])
        if d < best:
            best = d
    return best


def sample_cubic_bezier_xz(
    p0: tuple[float, float],
    t0: tuple[float, float],
    p3: tuple[float, float],
    t3: tuple[float, float],
    l0: float,
    l3: float,
    n_segs: int,
) -> list[tuple[float, float]]:
    """Sample C1-continuous cubic Bezier curve from p0 (tangent t0) to p3 (tangent t3)."""
    p1 = (p0[0] + t0[0] * l0, p0[1] + t0[1] * l0)
    p2 = (p3[0] - t3[0] * l3, p3[1] - t3[1] * l3)
    out: list[tuple[float, float]] = []
    for k in range(n_segs + 1):
        u = k / float(n_segs)
        om = 1.0 - u
        b0 = om * om * om
        b1 = 3.0 * om * om * u
        b2 = 3.0 * om * u * u
        b3 = u * u * u
        out.append((
            b0 * p0[0] + b1 * p1[0] + b2 * p2[0] + b3 * p3[0],
            b0 * p0[1] + b1 * p1[1] + b2 * p2[1] + b3 * p3[1],
        ))
    return out


def sample_circular_fillet_xz(
    p0: tuple[float, float],
    t0: tuple[float, float],
    p3: tuple[float, float],
    t3: tuple[float, float],
    n_arc: int = 8,
    min_seg_m: float = 10.0,
) -> list[tuple[float, float]]:
    """Connect ray (p0, +t0) to ray (p3, +t3) via exact constant-radius circular arc + straight tangents.

    Guarantees C1 tangent continuity AND constant maximal turning radius R = t_cut / tan(theta / 2)
    with zero Bezier overshoot or tight corner kinks.
    """
    t0 = normalize2(t0[0], t0[1])
    t3 = normalize2(t3[0], t3[1])
    # Solve p0 + s0 * t0 = p3 - s3 * t3  =>  s0 * t0 + s3 * t3 = (p3 - p0)
    dx, dz = p3[0] - p0[0], p3[1] - p0[1]
    det = t0[0] * t3[1] - t0[1] * t3[0]
    if abs(det) < 1e-4:
        return [p0, p3]
    s0 = (dx * t3[1] - dz * t3[0]) / det
    s3 = (t0[0] * dz - t0[1] * dx) / det
    if s0 <= 2.0 or s3 <= 2.0:
        # Fallback to smooth cubic Bezier if rays do not form a forward corner
        d = math.hypot(dx, dz) * 0.42
        return sample_cubic_bezier_xz(p0, t0, p3, t3, d, d, n_arc)

    vx, vz = p0[0] + t0[0] * s0, p0[1] + t0[1] * s0
    t_cut = min(s0, s3)
    dot_t = clamp(t0[0] * t3[0] + t0[1] * t3[1], -0.9999, 0.9999)
    theta = math.acos(dot_t)
    if theta < 1e-3:
        return [p0, p3]

    # Exact circular arc tangent points A (on incoming ray) and B (on outgoing ray)
    ax, az = vx - t0[0] * t_cut, vz - t0[1] * t_cut
    bx, bz = vx + t3[0] * t_cut, vz + t3[1] * t_cut
    rad = t_cut / math.tan(theta * 0.5)
    # Turn sign: det > 0 => turning toward +right(t0) = (-t0_z, +t0_x)
    turn_sign = 1.0 if det > 0.0 else -1.0
    n0x, n0z = -t0[1] * turn_sign, t0[0] * turn_sign
    cx, cz = ax + n0x * rad, az + n0z * rad
    ang_a = math.atan2(az - cz, ax - cx)
    ang_b = math.atan2(bz - cz, bx - cx)
    d_ang = math.atan2(math.sin(ang_b - ang_a), math.cos(ang_b - ang_a))

    out: list[tuple[float, float]] = [p0]
    # Optional straight approach p0 -> A
    if s0 - t_cut > min_seg_m:
        n_pre = max(1, int(round((s0 - t_cut) / 24.0)))
        for k in range(1, n_pre):
            u = k / float(n_pre)
            out.append((p0[0] + (ax - p0[0]) * u, p0[1] + (az - p0[1]) * u))
    if math.hypot(ax - out[-1][0], az - out[-1][1]) > 1.5:
        out.append((ax, az))

    for k in range(1, n_arc):
        u = k / float(n_arc)
        ang = ang_a + d_ang * u
        out.append((cx + math.cos(ang) * rad, cz + math.sin(ang) * rad))

    if math.hypot(bx - out[-1][0], bz - out[-1][1]) > 1.5:
        out.append((bx, bz))
    # Optional straight runout B -> p3
    if s3 - t_cut > min_seg_m:
        n_post = max(1, int(round((s3 - t_cut) / 24.0)))
        for k in range(1, n_post):
            u = k / float(n_post)
            out.append((bx + (p3[0] - bx) * u, bz + (p3[1] - bz) * u))
    if math.hypot(p3[0] - out[-1][0], p3[1] - out[-1][1]) > 1.5:
        out.append(p3)
    else:
        out[-1] = p3
    return out


def compute_min_radius_xz(pts_xyzb: list[list[float]]) -> float:
    min_r = 1e9
    for i in range(1, len(pts_xyzb) - 1):
        ax, az = pts_xyzb[i - 1][0], pts_xyzb[i - 1][2]
        bx, bz = pts_xyzb[i][0], pts_xyzb[i][2]
        cx, cz = pts_xyzb[i + 1][0], pts_xyzb[i + 1][2]
        ab = math.hypot(bx - ax, bz - az)
        bc = math.hypot(cx - bx, cz - bz)
        ca = math.hypot(ax - cx, az - cz)
        area2 = abs((bx - ax) * (cz - az) - (bz - az) * (cx - ax))
        if area2 > 1e-4:
            rad = (ab * bc * ca) / (2.0 * area2)
            if rad < min_r:
                min_r = rad
    return min_r


def obb_sample_points_xz(
    cx: float,
    cz: float,
    w: float,
    d: float,
    yaw_rad: float,
    include_mids: bool = True,
) -> list[tuple[float, float]]:
    """Sample oriented rectangle (width along local X, depth along local Z) in Godot XZ."""
    rx_x, rx_z = math.cos(yaw_rad), -math.sin(yaw_rad)
    rz_x, rz_z = math.sin(yaw_rad), math.cos(yaw_rad)
    hw, hd = w * 0.5, d * 0.5
    pts = [
        (cx, cz),
        (cx - rx_x * hw - rz_x * hd, cz - rx_z * hw - rz_z * hd),
        (cx + rx_x * hw - rz_x * hd, cz + rx_z * hw - rz_z * hd),
        (cx + rx_x * hw + rz_x * hd, cz + rx_z * hw + rz_z * hd),
        (cx - rx_x * hw + rz_x * hd, cz - rx_z * hw + rz_z * hd),
    ]
    if include_mids:
        pts.extend([
            (cx - rx_x * hw, cz - rx_z * hw),
            (cx + rx_x * hw, cz + rx_z * hw),
            (cx - rz_x * hd, cz - rz_z * hd),
            (cx + rz_x * hd, cz + rz_z * hd),
        ])
    return pts


class FastEdgeIndex:
    """Fast spatial edge-segment query for clearance checks across all drivable road edges."""

    def __init__(self, edges: list[dict], cell_m: float = 80.0) -> None:
        self.cell_m = cell_m
        self.edges = edges
        self.segments: list[tuple[float, float, float, float, float, str, bool]] = []
        self.grid: dict[tuple[int, int], list[int]] = {}
        for e in edges:
            eid = str(e["id"])
            hw = float(e["width_m"]) * 0.5
            is_ml = bool(e.get("is_mainline", False))
            cps = e["control_points"]
            for i in range(len(cps) - 1):
                ax, az = float(cps[i][0]), float(cps[i][2])
                bx, bz = float(cps[i + 1][0]), float(cps[i + 1][2])
                idx = len(self.segments)
                self.segments.append((ax, az, bx, bz, hw, eid, is_ml))
                x0 = int(math.floor((min(ax, bx) - hw - 40.0) / cell_m))
                x1 = int(math.floor((max(ax, bx) + hw + 40.0) / cell_m))
                z0 = int(math.floor((min(az, bz) - hw - 40.0) / cell_m))
                z1 = int(math.floor((max(az, bz) + hw + 40.0) / cell_m))
                for cx in range(x0, x1 + 1):
                    for cz in range(z0, z1 + 1):
                        self.grid.setdefault((cx, cz), []).append(idx)

    def min_clearance(self, px: float, pz: float, ignore_ids: set[str] | None = None) -> tuple[float, str, float]:
        """Return (signed_edge_clear, hit_edge_id, center_dist_to_mainline)."""
        cx = int(math.floor(px / self.cell_m))
        cz = int(math.floor(pz / self.cell_m))
        cand: set[int] = set()
        for dx in (-1, 0, 1):
            for dz in (-1, 0, 1):
                for idx in self.grid.get((cx + dx, cz + dz), ()):
                    cand.add(idx)
        min_clear = 1e18
        hit_eid = ""
        min_ml_center = 1e18
        iter_idxs = cand if cand else range(len(self.segments))
        for idx in iter_idxs:
            ax, az, bx, bz, hw, eid, is_ml = self.segments[idx]
            if ignore_ids and eid in ignore_ids:
                continue
            d = dist_point_to_segment_xz(px, pz, ax, az, bx, bz)
            c = d - hw
            if c < min_clear:
                min_clear = c
                hit_eid = eid
            if is_ml and d < min_ml_center:
                min_ml_center = d
        if min_ml_center > 1e17:
            for ax, az, bx, bz, hw, eid, is_ml in self.segments:
                if is_ml:
                    d = dist_point_to_segment_xz(px, pz, ax, az, bx, bz)
                    if d < min_ml_center:
                        min_ml_center = d
        return min_clear, hit_eid, min_ml_center

    def min_center_dist_by_filter(self, px: float, pz: float, mainline_only: bool) -> tuple[float, float, str]:
        """Return (min_edge_clear, min_center_dist, hit_edge_id) filtered by is_mainline."""
        min_c = 1e18
        min_d = 1e18
        hit_eid = ""
        for ax, az, bx, bz, hw, eid, is_ml in self.segments:
            if is_ml != mainline_only:
                continue
            d = dist_point_to_segment_xz(px, pz, ax, az, bx, bz)
            c = d - hw
            if c < min_c:
                min_c = c
                hit_eid = eid
            if d < min_d:
                min_d = d
        return min_c, min_d, hit_eid


class SpatialHash2D:
    """Fast 2D collision/spacing hash for non-overlapping buildings and city blocks."""

    def __init__(self, cell_m: float = 28.0) -> None:
        self.cell_m = cell_m
        self.items: list[tuple[float, float, float]] = []
        self.grid: dict[tuple[int, int], list[int]] = {}

    def add(self, x: float, z: float, radius: float) -> None:
        idx = len(self.items)
        self.items.append((x, z, radius))
        r = radius + 2.0
        x0 = int(math.floor((x - r) / self.cell_m))
        x1 = int(math.floor((x + r) / self.cell_m))
        z0 = int(math.floor((z - r) / self.cell_m))
        z1 = int(math.floor((z + r) / self.cell_m))
        for cx in range(x0, x1 + 1):
            for cz in range(z0, z1 + 1):
                self.grid.setdefault((cx, cz), []).append(idx)

    def overlaps(self, x: float, z: float, radius: float, pad: float = 0.0) -> bool:
        r = radius + pad + 24.0
        x0 = int(math.floor((x - r) / self.cell_m))
        x1 = int(math.floor((x + r) / self.cell_m))
        z0 = int(math.floor((z - r) / self.cell_m))
        z1 = int(math.floor((z + r) / self.cell_m))
        seen: set[int] = set()
        for cx in range(x0, x1 + 1):
            for cz in range(z0, z1 + 1):
                for idx in self.grid.get((cx, cz), ()):
                    if idx in seen:
                        continue
                    seen.add(idx)
                    ix, iz, ir = self.items[idx]
                    req = radius + ir + pad
                    dx = x - ix
                    dz = z - iz
                    if dx * dx + dz * dz < req * req:
                        return True
        return False


def load_scouting_data(path: str = CITY_SCOUT_PATH) -> dict:
    if not os.path.isfile(path):
        raise FileNotFoundError(f"Missing required city scouting dataset: {path}")
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def _assign_smooth_elevations(
    pts_xz: list[tuple[float, float]],
    y_start: float,
    y_end: float,
    dem,
    flat_range_idx: tuple[int, int] | None = None,
    flat_y: float | None = None,
    max_grade: float = 0.032,
) -> list[list[float]]:
    """Assign smooth DEM-grounded elevations locking exact endpoints & optional flat pad."""
    n = len(pts_xz)
    if n < 2:
        return []
    cum = [0.0]
    for i in range(1, n):
        cum.append(cum[-1] + math.hypot(pts_xz[i][0] - pts_xz[i - 1][0], pts_xz[i][1] - pts_xz[i - 1][1]))
    tot = max(1e-3, cum[-1])

    ys: list[float] = []
    for i, (px, pz) in enumerate(pts_xz):
        u = cum[i] / tot
        y_lin = y_start + (y_end - y_start) * u
        y_dem = max(WATER_Y_M + 0.85, dem.sample(px, pz))
        end_fade = min(smoothstep(cum[i] / 55.0), smoothstep((tot - cum[i]) / 55.0))
        y_val = y_lin + clamp(y_dem - y_lin, -1.6, 1.8) * end_fade * 0.45
        y_val = max(WATER_Y_M + 0.80, y_val)
        ys.append(y_val)
    ys[0] = y_start
    ys[-1] = y_end

    if flat_range_idx is not None and flat_y is not None:
        i0, i1 = flat_range_idx
        for i in range(max(1, i0), min(n - 1, i1 + 1)):
            ys[i] = flat_y

    # Multi-pass Laplacian smoothing keeping endpoints & optional flat pad locked
    for _ in range(8):
        nxt = list(ys)
        for i in range(1, n - 1):
            if flat_range_idx is not None and flat_range_idx[0] <= i <= flat_range_idx[1]:
                continue
            nxt[i] = 0.25 * ys[i - 1] + 0.50 * ys[i] + 0.25 * ys[i + 1]
        ys = nxt

    # Enforce gentle grade cap forward & backward
    for i in range(1, n - 1):
        if flat_range_idx is not None and flat_range_idx[0] <= i <= flat_range_idx[1]:
            continue
        ds = max(1.0, cum[i] - cum[i - 1])
        ys[i] = clamp(ys[i], ys[i - 1] - ds * max_grade, ys[i - 1] + ds * max_grade)
    ys[0] = y_start
    ys[-1] = y_end
    return [[r2(px), r2(py), r2(pz), 0.0] for (px, pz), py in zip(pts_xz, ys)]


def build_side_road_edges(
    ml,
    dem,
    river_poly: list[list[float]],
    helpers: dict,
) -> tuple[list[dict], list[dict], list[dict], list[dict], dict]:
    """Build 8 OSM side-roads + 3 connected collector loops + Gara Binh An drive-through apron."""
    new_nodes: list[dict] = []
    new_edges: list[dict] = []
    barrier_props: list[dict] = []
    sr_meta: list[dict] = []
    sr_by_id: dict[str, dict] = {}

    # ---- PART A: 8 Authentic OSM Branching Side-Roads ----
    for sr_id, s_m, side, length_m, skew_deg, label, zone_id in SIDE_ROAD_SPECS:
        f = ml.sample(s_m)
        half_ml_w = float(f["width_m"]) * 0.5
        lat_start = side * (10.0 if half_ml_w >= 10.9 else 9.5)
        sx0 = f["x"] + f["rx"] * lat_start
        sz0 = f["z"] + f["rz"] * lat_start
        y0 = float(f["y"])

        ox, oz = f["rx"] * side, f["rz"] * side
        ang = math.radians(skew_deg)
        dx, dz = normalize2(
            ox * math.cos(ang) + f["tx"] * math.sin(ang),
            oz * math.cos(ang) + f["tz"] * math.sin(ang),
        )
        sr_rx, sr_rz = right_from_fwd(dx, dz)
        sr_yaw = yaw_from_tangent(dx, dz)

        n_segs = 6
        cps: list[list[float]] = []
        y_prev = y0 - 0.015
        for k in range(n_segs + 1):
            u = k / float(n_segs)
            dist = length_m * u
            px = sx0 + dx * dist
            pz = sz0 + dz * dist
            if k == 0:
                py = y0 - 0.015
            else:
                y_dem = dem.sample(px, pz)
                y_target = max(WATER_Y_M + 0.80, clamp(y_dem, y0 - 1.8, y0 + 2.6))
                blend = smoothstep(clamp((dist - 12.0) / 55.0, 0.0, 1.0))
                py_raw = y0 + (y_target - y0) * blend
                max_step = (length_m / float(n_segs)) * 0.035
                py = clamp(py_raw, y_prev - max_step, y_prev + max_step)
            y_prev = py
            cps.append([r2(px), r2(py), r2(pz), 0.0])

        n_in = f"n_{sr_id}_in"
        n_out = f"n_{sr_id}_out"
        is_closed_stub = sr_id in CLOSED_STUB_IDS
        new_nodes.append({"id": n_in, "pos": cps[0][:3], "kind": "junction", "sector_id": "seg_01_tphcm_bxmd"})
        new_nodes.append({
            "id": n_out,
            "pos": cps[-1][:3],
            "kind": "waypoint" if is_closed_stub else "junction",
            "sector_id": "seg_01_tphcm_bxmd",
        })

        edge_dict = {
            "id": sr_id,
            "from": n_in,
            "to": n_out,
            "profile": "side_road",
            "lanes_fwd": 1,
            "lanes_rev": 1,
            "width_m": 10.0,
            "speed_limit_kmh": 40,
            "bridge": False,
            "is_mainline": False,
            "zone_id": zone_id,
            "s_start_m": r2(s_m),
            "control_points": cps,
        }
        new_edges.append(edge_dict)

        # ONLY close the 3 outer frontier stubs (SCEN-v0.2.0-P1-07); connected loop arms stay 100% OPEN!
        if is_closed_stub:
            bar_dist = length_m - 10.0
            bar_sample = helpers["sample_polyline_at_s"](cps, bar_dist)
            for lat_b in (-3.0, 0.0, 3.0):
                bx = bar_sample["x"] + bar_sample["rx"] * lat_b
                bz = bar_sample["z"] + bar_sample["rz"] * lat_b
                barrier_props.append({
                    "asset": "prop_vn_roadwork_barrier",
                    "prop_type": "prop_vn_roadwork_barrier",
                    "pos": [r2(bx), r2(bar_sample["y"]), r2(bz)],
                    "yaw_rad": r4(sr_yaw),
                    "yaw_deg": r2(math.degrees(sr_yaw)),
                    "s_m": r2(s_m),
                    "blocks_closed_arm": True,
                    "stub_edge_id": sr_id,
                })

        meta_entry = {
            "id": sr_id,
            "s_m": s_m,
            "side": side,
            "length_m": length_m,
            "label": label,
            "zone_id": zone_id,
            "is_closed_stub": is_closed_stub,
            "start_xz": (sx0, sz0),
            "dir_xz": (dx, dz),
            "right_xz": (sr_rx, sr_rz),
            "yaw_rad": sr_yaw,
            "cps": cps,
            "edge": edge_dict,
        }
        sr_meta.append(meta_entry)
        sr_by_id[sr_id] = meta_entry

    # ---- PART B: Loop 1 — West Commercial & Gara Binh An Collector Loop ----
    # Connects sr_kdc710_w (@ s=560) -> sr_loop_gara_collector_w -> sr_binh_an_ind_w (@ s=1180)
    sr_a1 = sr_by_id["sr_kdc710_w"]
    sr_b1 = sr_by_id["sr_binh_an_ind_w"]
    p_a1 = (sr_a1["cps"][-1][0], sr_a1["cps"][-1][2])
    y_a1 = sr_a1["cps"][-1][1]
    t_a1 = sr_a1["dir_xz"]
    p_b1 = (sr_b1["cps"][-1][0], sr_b1["cps"][-1][2])
    y_b1 = sr_b1["cps"][-1][1]
    t_b1_in = (-sr_b1["dir_xz"][0], -sr_b1["dir_xz"][1])

    # Straight parallel trunk centered opposite s=870m at lat = -168.0m (West of Xa Lo Ha Noi)
    f_gmid = ml.sample(870.0)
    gtx, gtz = f_gmid["tx"], f_gmid["tz"]
    grx, grz = f_gmid["rx"], f_gmid["rz"]
    trunk_cx = f_gmid["x"] + grx * (-168.0)
    trunk_cz = f_gmid["z"] + grz * (-168.0)
    gara_y = r2(max(WATER_Y_M + 1.2, clamp(dem.sample(trunk_cx, trunk_cz), 4.5, 7.2)))

    q_a1 = (trunk_cx - gtx * 215.0, trunk_cz - gtz * 215.0)
    q_b1 = (trunk_cx + gtx * 215.0, trunk_cz + gtz * 215.0)
    c1_in = sample_circular_fillet_xz(p_a1, t_a1, q_a1, (gtx, gtz), n_arc=8)
    trunk_pts: list[tuple[float, float]] = []
    # Exact key stations along straight trunk so entry (-88m) & exit (+88m) align cleanly!
    trunk_ds = [
        -215.0, -182.0, -150.0, -118.0, -88.0, -58.0, -28.0,
        0.0, 28.0, 58.0, 88.0, 118.0, 150.0, 182.0, 215.0,
    ]
    for ds_t in trunk_ds:
        trunk_pts.append((trunk_cx + gtx * ds_t, trunk_cz + gtz * ds_t))
    c1_out = sample_circular_fillet_xz(q_b1, (gtx, gtz), p_b1, t_b1_in, n_arc=8)

    loop1_xz = c1_in[:-1] + trunk_pts + c1_out[1:]
    flat_i0 = len(c1_in) - 1 + 4  # ds_t = -88.0
    flat_i1 = len(c1_in) - 1 + 10  # ds_t = +88.0
    cp_loop1 = _assign_smooth_elevations(loop1_xz, y_a1, y_b1, dem, flat_range_idx=(flat_i0, flat_i1), flat_y=gara_y)
    # Guarantee byte-identical shared endpoints with sr_kdc710_w & sr_binh_an_ind_w!
    cp_loop1[0] = list(sr_a1["cps"][-1])
    cp_loop1[-1] = list(sr_b1["cps"][-1])

    edge_loop1 = {
        "id": "sr_loop_gara_collector_w",
        "from": "n_sr_kdc710_w_out",
        "to": "n_sr_binh_an_ind_w_out",
        "profile": "side_road",
        "lanes_fwd": 1,
        "lanes_rev": 1,
        "width_m": 10.0,
        "speed_limit_kmh": 40,
        "bridge": False,
        "is_mainline": False,
        "zone_id": "xa_lo_ha_noi",
        "s_start_m": 560.0,
        "control_points": cp_loop1,
    }
    new_edges.append(edge_loop1)

    # ---- Gara O To Binh An Drive-Through Apron (+28.0m RIGHT/East of straight trunk, lat_ml ~ -140.0m) ----
    # Driving Northbound on sr_loop_gara_collector_w, turn gently RIGHT into gara_binh_an_entry_ramp ->
    # straight 52.0m flat concrete gara_binh_an_apron (18.0m wide) through hero_vn_repair_garage ->
    # gara_binh_an_exit_ramp smoothly back onto sr_loop_gara_collector_w!
    gara_lat_off = 28.0
    gara_apron_half_l = 26.0  # 52.0m total straight apron (~50m required)
    gara_ramp_span = 62.0     # Entry: -88..-26m, Exit: +26..+88m (smooth R >= 38m!)

    def gara_frame_pt(d_along: float, lat_off: float) -> list[float]:
        px = trunk_cx + gtx * d_along + grx * lat_off
        pz = trunk_cz + gtz * d_along + grz * lat_off
        return [r2(px), r2(gara_y), r2(pz), 0.0]

    cp_gara_entry: list[list[float]] = []
    for k in range(8):
        u = k / 7.0
        da = -88.0 + gara_ramp_span * u
        lo = gara_lat_off * smoothstep(u)
        cp_gara_entry.append(gara_frame_pt(da, lo))
    cp_gara_entry[0] = list(cp_loop1[flat_i0])

    cp_gara_apron: list[list[float]] = []
    for k in range(5):
        da = -gara_apron_half_l + (2.0 * gara_apron_half_l) * (k / 4.0)
        cp_gara_apron.append(gara_frame_pt(da, gara_lat_off))
    cp_gara_entry[-1] = list(cp_gara_apron[0])

    cp_gara_exit: list[list[float]] = []
    for k in range(8):
        u = k / 7.0
        da = gara_apron_half_l + gara_ramp_span * u
        lo = gara_lat_off * (1.0 - smoothstep(u))
        cp_gara_exit.append(gara_frame_pt(da, lo))
    cp_gara_exit[0] = list(cp_gara_apron[-1])
    cp_gara_exit[-1] = list(cp_loop1[flat_i1])

    new_nodes.extend([
        {"id": "n_gara_entry_jct", "pos": cp_gara_entry[0][:3], "kind": "junction", "sector_id": "seg_01_tphcm_bxmd"},
        {"id": "n_gara_apron_in", "pos": cp_gara_apron[0][:3], "kind": "waypoint", "sector_id": "seg_01_tphcm_bxmd"},
        {"id": "n_gara_apron_out", "pos": cp_gara_apron[-1][:3], "kind": "waypoint", "sector_id": "seg_01_tphcm_bxmd"},
        {"id": "n_gara_exit_jct", "pos": cp_gara_exit[-1][:3], "kind": "junction", "sector_id": "seg_01_tphcm_bxmd"},
    ])
    edge_gara_entry = {
        "id": "gara_binh_an_entry_ramp",
        "from": "n_gara_entry_jct",
        "to": "n_gara_apron_in",
        "profile": "ramp_1lane",
        "lanes_fwd": 1,
        "lanes_rev": 0,
        "width_m": 9.0,
        "speed_limit_kmh": 20,
        "bridge": False,
        "is_mainline": False,
        "zone_id": "xa_lo_ha_noi",
        "s_start_m": 800.0,
        "control_points": cp_gara_entry,
    }
    edge_gara_apron = {
        "id": "gara_binh_an_apron",
        "from": "n_gara_apron_in",
        "to": "n_gara_apron_out",
        "profile": "plaza_apron",
        "lanes_fwd": 2,
        "lanes_rev": 0,
        "width_m": 18.0,
        "speed_limit_kmh": 20,
        "bridge": False,
        "is_mainline": False,
        "zone_id": "xa_lo_ha_noi",
        "s_start_m": 870.0,
        "control_points": cp_gara_apron,
    }
    edge_gara_exit = {
        "id": "gara_binh_an_exit_ramp",
        "from": "n_gara_apron_out",
        "to": "n_gara_exit_jct",
        "profile": "ramp_1lane",
        "lanes_fwd": 1,
        "lanes_rev": 0,
        "width_m": 9.0,
        "speed_limit_kmh": 20,
        "bridge": False,
        "is_mainline": False,
        "zone_id": "xa_lo_ha_noi",
        "s_start_m": 920.0,
        "control_points": cp_gara_exit,
    }
    new_edges.extend([edge_gara_entry, edge_gara_apron, edge_gara_exit])

    gara_cx = trunk_cx + grx * gara_lat_off
    gara_cz = trunk_cz + grz * gara_lat_off
    gara_yaw = yaw_from_tangent(gtx, gtz)
    gara_meta = {
        "pos": [r2(gara_cx), r2(gara_y), r2(gara_cz)],
        "x": gara_cx,
        "y": gara_y,
        "z": gara_cz,
        "tx": gtx,
        "tz": gtz,
        "rx": grx,
        "rz": grz,
        "yaw_rad": gara_yaw,
        "s_m": 870.0,
        "apron_half_l": gara_apron_half_l,
        "trunk_cx": trunk_cx,
        "trunk_cz": trunk_cz,
        "apron_edge": edge_gara_apron,
    }

    # ---- PART C: Loop 2 — East Industrial & ICD Tan Van Collector Loop ----
    # Connects sr_binh_thang_e (@ s=2160) -> sr_loop_tanvan_icd_e -> sr_tan_van_icd_e (@ s=3040)
    sr_a2 = sr_by_id["sr_binh_thang_e"]
    sr_b2 = sr_by_id["sr_tan_van_icd_e"]
    p_a2 = (sr_a2["cps"][-1][0], sr_a2["cps"][-1][2])
    y_a2 = sr_a2["cps"][-1][1]
    t_a2 = sr_a2["dir_xz"]
    p_b2 = (sr_b2["cps"][-1][0], sr_b2["cps"][-1][2])
    y_b2 = sr_b2["cps"][-1][1]
    t_b2_in = (-sr_b2["dir_xz"][0], -sr_b2["dir_xz"][1])

    # Parallel East industrial collector following mainline curve cleanly at lat = +172.0m (s = 2255..2945m)
    trunk2_pts: list[tuple[float, float]] = []
    s2_samples = [2255.0 + (2945.0 - 2255.0) * (k / 18.0) for k in range(19)]
    for sv in s2_samples:
        fv = ml.sample(sv)
        trunk2_pts.append((fv["x"] + fv["rx"] * 172.0, fv["z"] + fv["rz"] * 172.0))
    t2_start = normalize2(trunk2_pts[1][0] - trunk2_pts[0][0], trunk2_pts[1][1] - trunk2_pts[0][1])
    t2_end = normalize2(trunk2_pts[-1][0] - trunk2_pts[-2][0], trunk2_pts[-1][1] - trunk2_pts[-2][1])

    c2_in = sample_circular_fillet_xz(p_a2, t_a2, trunk2_pts[0], t2_start, n_arc=8)
    c2_out = sample_circular_fillet_xz(trunk2_pts[-1], t2_end, p_b2, t_b2_in, n_arc=8)
    loop2_xz = c2_in[:-1] + trunk2_pts + c2_out[1:]
    cp_loop2 = _assign_smooth_elevations(loop2_xz, y_a2, y_b2, dem, max_grade=0.032)
    cp_loop2[0] = list(sr_a2["cps"][-1])
    cp_loop2[-1] = list(sr_b2["cps"][-1])

    edge_loop2 = {
        "id": "sr_loop_tanvan_icd_e",
        "from": "n_sr_binh_thang_e_out",
        "to": "n_sr_tan_van_icd_e_out",
        "profile": "side_road",
        "lanes_fwd": 1,
        "lanes_rev": 1,
        "width_m": 10.0,
        "speed_limit_kmh": 40,
        "bridge": False,
        "is_mainline": False,
        "zone_id": "tan_van",
        "s_start_m": 2160.0,
        "control_points": cp_loop2,
    }
    new_edges.append(edge_loop2)

    # ---- PART D: Loop 3 — East-Bank TP. Bien Hoa Collector Loop ----
    # Connects sr_bien_hoa_e (@ s=4350) curving smoothly around a Bien Hoa neighborhood block
    # and rejoining ml_east_bank cleanly @ s=4475m (75m clear of dong_nai_turnaround_loop @ 4550.4m!)
    sr_a3 = sr_by_id["sr_bien_hoa_e"]
    p_a3 = (sr_a3["cps"][-1][0], sr_a3["cps"][-1][2])
    y_a3 = sr_a3["cps"][-1][1]
    t_a3 = sr_a3["dir_xz"]

    f_bh_rejoin = ml.sample(4475.0)
    bh_in_x = f_bh_rejoin["x"] + f_bh_rejoin["rx"] * 9.5
    bh_in_z = f_bh_rejoin["z"] + f_bh_rejoin["rz"] * 9.5
    bh_in_y = float(f_bh_rejoin["y"]) - 0.015
    # Return leg approaches ml_east_bank along -right (inward from East)
    bh_ret_dir = (-f_bh_rejoin["rx"], -f_bh_rejoin["rz"])

    # Outer East-bank collector block line at lat = +146.0m (parallel to ml_east_bank, R >= 26m corners!)
    f_bh_c1 = ml.sample(4396.0)
    f_bh_c2 = ml.sample(4438.0)
    q_bh1 = (f_bh_c1["x"] + f_bh_c1["rx"] * 146.0, f_bh_c1["z"] + f_bh_c1["rz"] * 146.0)
    q_bh2 = (f_bh_c2["x"] + f_bh_c2["rx"] * 146.0, f_bh_c2["z"] + f_bh_c2["rz"] * 146.0)
    t_bh_top = normalize2(q_bh2[0] - q_bh1[0], q_bh2[1] - q_bh1[1])
    # Point where second corner finishes and straight return leg starts (lat = +96m)
    q_bh_ret0 = (f_bh_rejoin["x"] + f_bh_rejoin["rx"] * 96.0, f_bh_rejoin["z"] + f_bh_rejoin["rz"] * 96.0)

    c3_in = sample_circular_fillet_xz(p_a3, t_a3, q_bh1, t_bh_top, n_arc=8)
    c3_top = [
        (q_bh1[0] + (q_bh2[0] - q_bh1[0]) * (k / 3.0), q_bh1[1] + (q_bh2[1] - q_bh1[1]) * (k / 3.0))
        for k in range(1, 4)
    ]
    c3_turn = sample_circular_fillet_xz(q_bh2, t_bh_top, q_bh_ret0, bh_ret_dir, n_arc=8)
    c3_ret = [
        (q_bh_ret0[0] + (bh_in_x - q_bh_ret0[0]) * (k / 5.0), q_bh_ret0[1] + (bh_in_z - q_bh_ret0[1]) * (k / 5.0))
        for k in range(1, 6)
    ]
    loop3_xz = c3_in[:-1] + [q_bh1] + c3_top + c3_turn[1:] + c3_ret
    cp_loop3 = _assign_smooth_elevations(loop3_xz, y_a3, bh_in_y, dem, max_grade=0.032)
    cp_loop3[0] = list(sr_a3["cps"][-1])
    cp_loop3[-1] = [r2(bh_in_x), r2(bh_in_y), r2(bh_in_z), 0.0]

    new_nodes.append({
        "id": "n_sr_loop_bien_hoa_rejoin",
        "pos": cp_loop3[-1][:3],
        "kind": "junction",
        "sector_id": "seg_01_tphcm_bxmd",
    })
    edge_loop3 = {
        "id": "sr_loop_bien_hoa_e",
        "from": "n_sr_bien_hoa_e_out",
        "to": "n_sr_loop_bien_hoa_rejoin",
        "profile": "side_road",
        "lanes_fwd": 1,
        "lanes_rev": 1,
        "width_m": 10.0,
        "speed_limit_kmh": 40,
        "bridge": False,
        "is_mainline": False,
        "zone_id": "dong_nai_east",
        "s_start_m": 4350.0,
        "control_points": cp_loop3,
    }
    new_edges.append(edge_loop3)

    loop_meta = {
        "gara": gara_meta,
        "loop1_edge": edge_loop1,
        "loop2_edge": edge_loop2,
        "loop3_edge": edge_loop3,
        "gara_entry_edge": edge_gara_entry,
        "gara_apron_edge": edge_gara_apron,
        "gara_exit_edge": edge_gara_exit,
        "loop_edges": [edge_loop1, edge_loop2, edge_loop3],
        "bien_hoa_rejoin_s": 4475.0,
    }
    return new_nodes, new_edges, barrier_props, sr_meta, loop_meta


def build_metro_and_overpasses(
    ml,
    dem,
    edge_index: FastEdgeIndex,
    scout: dict,
    loop_meta: dict,
) -> tuple[list[dict], dict]:
    """Build hero_vn_repair_garage, hero_metro_suoi_tien, 2 overpasses, and real OSM metro_viaduct."""
    new_heroes: list[dict] = []

    # 0. Hero Roadside Heavy Coach Repair Garage dead-centered over gara_binh_an_apron!
    #    Aligned with exact apron tangent yaw so a 12.2m sleeper coach drives STRAIGHT THROUGH
    #    its 9.2m x 5.85m central bay (signboard "GARA O TO BINH AN" on BOTH +Z and -Z!).
    gm = loop_meta["gara"]
    new_heroes.append({
        "id": "hero_vn_repair_garage",
        "asset": "hero_vn_repair_garage",
        "glb_path": "res://assets/world_vn/landmarks/hero_vn_repair_garage.glb",
        "pos": list(gm["pos"]),
        "yaw_rad": r4(wrap_pi(gm["yaw_rad"])),
        "yaw_deg": r2(math.degrees(wrap_pi(gm["yaw_rad"]))),
        "scale": [1.0, 1.0, 1.0],
        "s_m": r2(gm["s_m"]),
        "label_vi": "Gara Ô Tô Bình An",
        "label_en": "Binh An Coach Repair Garage",
    })

    # 1. Hero Metro Line 1 Station: Ga Ben xe Suoi Tien (88m x 19m, real OSM East alignment)
    s_st = 265.0
    lat_st = 41.5
    f_st = ml.sample(s_st)
    st_x = f_st["x"] + f_st["rx"] * lat_st
    st_z = f_st["z"] + f_st["rz"] * lat_st
    st_y = r2(f_st["y"] * 0.5 + dem.sample(st_x, st_z) * 0.5)
    st_yaw = wrap_pi(f_st["yaw"])

    new_heroes.append({
        "id": "hero_metro_suoi_tien",
        "asset": "hero_metro_suoi_tien",
        "glb_path": "res://assets/world_vn/landmarks/hero_metro_suoi_tien.glb",
        "pos": [r2(st_x), st_y, r2(st_z)],
        "yaw_rad": r4(st_yaw),
        "yaw_deg": r2(math.degrees(st_yaw)),
        "scale": [1.0, 1.0, 1.0],
        "length_m": 88.0,
        "width_m": 19.0,
        "s_m": r2(s_st),
        "label_vi": "Ga Metro Bến Xe Suối Tiên",
        "label_en": "Suoi Tien Terminal Metro Station",
    })

    # 2. Two Pedestrian Overpasses (34m span, stair towers at |X| >= 15.2m, clear >= 6.35m)
    for idx, s_ov in enumerate(OVERPASS_S_LIST, 1):
        f_ov = ml.sample(s_ov)
        ov_yaw = wrap_pi(f_ov["yaw"])
        new_heroes.append({
            "id": f"hero_pedestrian_overpass_{idx:02d}",
            "asset": "hero_pedestrian_overpass",
            "glb_path": "res://assets/world_vn/landmarks/hero_pedestrian_overpass.glb",
            "pos": [r2(f_ov["x"]), r2(f_ov["y"]), r2(f_ov["z"])],
            "yaw_rad": r4(ov_yaw),
            "yaw_deg": r2(math.degrees(ov_yaw)),
            "scale": [1.0, 1.0, 1.0],
            "span_width_m": 34.0,
            "s_m": r2(s_ov),
            "label_vi": f"Cầu Vượt Bộ Hành Xa Lộ Hà Nội #{idx}",
            "label_en": f"Hanoi Highway Pedestrian Overpass #{idx}",
        })

    # 3. Elevated Metro Line 1 Viaduct following real OSM curved way 875447338
    way_curve = None
    for m_way in scout.get("metro_lines", []):
        if m_way.get("id") == 875447338:
            way_curve = m_way["points_xz"]
            break
    if way_curve is None:
        bridged = [m for m in scout.get("metro_lines", []) if m.get("bridge") == "yes"]
        bridged.sort(key=lambda m: len(m.get("points_xz", [])), reverse=True)
        way_curve = bridged[0]["points_xz"] if bridged else []

    raw_xz: list[tuple[float, float]] = []
    f0 = ml.sample(0.0)
    approach_anchors = [
        (-40.0, 88.0),
        (20.0, 88.0),
        (80.0, 86.0),
        (135.0, 74.0),
        (180.0, 56.0),
        (220.0, 42.5),
        (265.0, 41.5),
        (315.0, 42.5),
        (355.0, 45.0),
    ]
    for s_a, lat_a in approach_anchors:
        if s_a < 0.0:
            px = f0["x"] + f0["tx"] * s_a + f0["rx"] * lat_a
            pz = f0["z"] + f0["tz"] * s_a + f0["rz"] * lat_a
        else:
            fa = ml.sample(s_a)
            px = fa["x"] + fa["rx"] * lat_a
            pz = fa["z"] + fa["rz"] * lat_a
        raw_xz.append((px, pz))

    for k_i in range(0, len(way_curve), 2):
        wx, wz = float(way_curve[k_i][0]), float(way_curve[k_i][1])
        if raw_xz and math.hypot(wx - raw_xz[-1][0], wz - raw_xz[-1][1]) < 12.0:
            continue
        raw_xz.append((wx, wz))
        if wx > 485.0:
            break

    raw_ys = [max(11.5, dem.sample(px, pz)) + 8.0 for px, pz in raw_xz]
    smooth_ys = list(raw_ys)
    for _ in range(3):
        nxt = list(smooth_ys)
        for i in range(1, len(smooth_ys) - 1):
            nxt[i] = 0.25 * smooth_ys[i - 1] + 0.50 * smooth_ys[i] + 0.25 * smooth_ys[i + 1]
        smooth_ys = nxt
    for i, (px, pz) in enumerate(raw_xz):
        if math.hypot(px - st_x, pz - st_z) < 55.0:
            smooth_ys[i] = float(st_y) + 8.0

    viaduct_pts_xyz = [[r2(px), r2(py), r2(pz)] for (px, pz), py in zip(raw_xz, smooth_ys)]
    metro_viaduct = {
        "points_xyz": viaduct_pts_xyz,
        "deck_width_m": 10.2,
        "pier_step_m": 28.0,
        "station": {
            "pos": [r2(st_x), st_y, r2(st_z)],
            "yaw_rad": r4(st_yaw),
            "length_m": 88.0,
        },
    }
    return new_heroes, metro_viaduct


def build_ring1_frontages(
    ml,
    dem,
    edge_index: FastEdgeIndex,
    sr_meta: list[dict],
    loop_meta: dict,
    river_poly: list[list[float]],
    all_heroes: list[dict],
    metro_viaduct: dict,
    helpers: dict,
    rng: random.Random,
) -> list[dict]:
    """Place diverse Ring 1 buildings across ALL 11 building GLBs with per-instance tint_rgb."""
    dist_poly_fn = helpers["dist_point_to_polygon_xz"]
    nearest_edge_fn = helpers["nearest_point_on_edges_xz"]
    main_and_sr_edges = [
        e for e in edge_index.edges
        if e.get("is_mainline") or e.get("profile") == "side_road"
    ]
    placed: list[dict] = []
    placed_obbs: list[tuple[float, float, float, float, float]] = []
    viaduct_xz = [[p[0], p[2]] for p in metro_viaduct.get("points_xyz", [])]
    first_hint_emitted: set[str] = set()
    tint_counter = 0

    hero_excls: list[tuple[float, float, float]] = []
    metro_box = None
    for h in all_heroes:
        asset = str(h.get("asset", ""))
        hx, _, hz = h["pos"]
        if asset == "hero_bxmd_moi_terminal":
            hero_excls.append((hx, hz, 52.0))
        elif asset == "hero_bxmd_gate":
            hero_excls.append((hx, hz, 22.0))
        elif asset == "hero_vn_repair_garage":
            hero_excls.append((hx, hz, 24.0))
        elif asset == "hero_vn_gas_station":
            hero_excls.append((hx, hz, 34.0))
        elif asset == "hero_metro_suoi_tien":
            metro_box = (hx, hz, float(h["yaw_rad"]), 94.0, 26.0)
        elif asset == "hero_pedestrian_overpass":
            hero_excls.append((hx, hz, 24.0))
        elif asset == "hero_gantry_qcvn":
            hero_excls.append((hx, hz, 16.0))

    sr_junction_s_side = [(sr["s_m"], sr["side"]) for sr in sr_meta]
    sr_junction_s_side.append((2480.0, -1))
    sr_junction_s_side.append((loop_meta["bien_hoa_rejoin_s"], 1))

    def overlaps_metro_box(px: float, pz: float) -> bool:
        if metro_box is None:
            return False
        mx, mz, myaw, ml_l, ml_w = metro_box
        dx, dz = px - mx, pz - mz
        lx = dx * math.cos(myaw) - dz * math.sin(myaw)
        lz = dx * math.sin(myaw) + dz * math.cos(myaw)
        return abs(lx) < ml_w * 0.5 and abs(lz) < ml_l * 0.5

    def overlaps_existing(cx: float, cz: float, w: float, d: float, yaw: float) -> bool:
        r_new = 0.5 * math.hypot(w, d)
        pts_new = obb_sample_points_xz(cx, cz, w - 0.5, d - 0.5, yaw, include_mids=False)
        for ox, oz, ow, od, oyaw in placed_obbs:
            r_old = 0.5 * math.hypot(ow, od)
            if math.hypot(cx - ox, cz - oz) > r_new + r_old + 1.0:
                continue
            cos_o, sin_o = math.cos(oyaw), math.sin(oyaw)
            for px, pz in pts_new:
                lx = (px - ox) * cos_o - (pz - oz) * sin_o
                lz = (px - ox) * sin_o + (pz - oz) * cos_o
                if abs(lx) < ow * 0.5 + 0.35 and abs(lz) < od * 0.5 + 0.35:
                    return True
            cos_n, sin_n = math.cos(yaw), math.sin(yaw)
            for px, pz in obb_sample_points_xz(ox, oz, ow - 0.5, od - 0.5, oyaw, include_mids=False):
                lx = (px - cx) * cos_n - (pz - cz) * sin_n
                lz = (px - cx) * sin_n + (pz - cz) * cos_n
                if abs(lx) < w * 0.5 + 0.35 and abs(lz) < d * 0.5 + 0.35:
                    return True
        return False

    def pick_tint(idx_seed: int) -> list[float]:
        nonlocal tint_counter
        tint_counter += 1
        t = BUILDING_TINT_PALETTE[(tint_counter + idx_seed) % len(BUILDING_TINT_PALETTE)]
        return [r2(t[0]), r2(t[1]), r2(t[2])]

    def try_place_bldg(
        cx: float,
        cz: float,
        y_ref: float,
        yaw_rad: float,
        asset: str,
        s_hint: float,
        min_edge_corner_clear: float,
        min_center_ml_dist: float,
        sc_xz: float,
        sc_y: float,
        auto_aim_nearest_road: bool = False,
        min_dot: float = 0.87,
    ) -> bool:
        w_m, d_m = BUILDING_DIMS[asset]
        yaw_use = wrap_pi(yaw_rad)
        rx_pt, rz_pt, _ = nearest_edge_fn(cx, cz, main_and_sr_edges)
        to_road = normalize2(rx_pt - cx, rz_pt - cz)
        if auto_aim_nearest_road:
            yaw_use = wrap_pi(yaw_from_tangent(to_road[0], to_road[1]) + math.pi)
        plus_z = (math.sin(yaw_use), math.cos(yaw_use))
        dot_val = plus_z[0] * to_road[0] + plus_z[1] * to_road[1]
        if dot_val < min_dot:
            return False

        pts = obb_sample_points_xz(cx, cz, w_m * sc_xz, d_m * sc_xz, yaw_use, include_mids=True)
        c_ctr, _, ml_center_d = edge_index.min_clearance(cx, cz)
        if ml_center_d < min_center_ml_dist or c_ctr < 7.2:
            return False
        for px, pz in pts:
            ec, _, _ = edge_index.min_clearance(px, pz)
            if ec < min_edge_corner_clear:
                return False
            if dist_poly_fn(px, pz, river_poly) < 22.0:
                return False
            if overlaps_metro_box(px, pz):
                return False
            if viaduct_xz and dist_point_to_polyline_xz(px, pz, viaduct_xz) < 12.0:
                return False
        for hx, hz, hr in hero_excls:
            if math.hypot(cx - hx, cz - hz) < hr + w_m * 0.35:
                return False
        if overlaps_existing(cx, cz, w_m * sc_xz, d_m * sc_xz, yaw_use):
            return False

        y_dem = dem.sample(cx, cz)
        y_ground = y_ref * 0.80 + y_dem * 0.20 - 0.18
        if abs(y_ground - y_ref) > 1.8:
            y_ground = y_ref - 0.18
        if y_ground < WATER_Y_M + 0.35:
            y_ground = WATER_Y_M + 0.35

        entry: dict = {
            "asset": asset,
            "pos": [r2(cx), r2(y_ground), r2(cz)],
            "yaw_rad": r4(yaw_use),
            "yaw_deg": r2(math.degrees(yaw_use)),
            "scale": [sc_xz, sc_y, sc_xz],
            "tint_rgb": pick_tint(len(placed)),
            "s_m": r2(s_hint),
        }
        if asset in NEW_ASSET_PATHS and asset not in first_hint_emitted:
            entry["asset_path"] = NEW_ASSET_PATHS[asset]
            first_hint_emitted.add(asset)
        placed.append(entry)
        placed_obbs.append((cx, cz, w_m * sc_xz, d_m * sc_xz, yaw_use))
        return True

    def near_sr_junction(s_val: float, side_val: int, margin_m: float) -> bool:
        for js, jside in sr_junction_s_side:
            if jside == side_val and abs(s_val - js) < margin_m:
                return True
        return False

    def near_overpass(s_val: float, margin_m: float) -> bool:
        return any(abs(s_val - ov_s) < margin_m for ov_s in OVERPASS_S_LIST)

    # ---- PASS 0: Iconic Chamfered Corner Buildings at ALL 7 Key Side-Road/Mainline Intersections ----
    # Chamfer is at local +X/+Z with dual storefronts (+Z and +X). Try crisp intersection corners
    # clear of skewed side-road mouths, aiming local +Z cleanly toward the nearest intersecting street!
    corner_specs = [
        (320.0, -1, 23.0),
        (320.0, -1, -21.0),
        (560.0, -1, 21.0),
        (560.0, -1, -23.0),
        (680.0, 1, -21.0),
        (680.0, 1, 24.0),
        (1180.0, -1, 23.0),
        (1180.0, -1, -21.0),
        (2160.0, 1, -21.0),
        (2160.0, 1, 24.0),
        (2630.0, -1, 23.0),
        (2630.0, -1, -21.0),
        (4350.0, 1, -20.5),
        (4350.0, 1, 22.0),
    ]
    corner_placed = 0
    for s_j, side_j, ds_c in corner_specs:
        if corner_placed >= 10:
            break
        placed_this = False
        for ds_extra in (0.0, 4.0 if ds_c > 0 else -4.0):
            if placed_this:
                break
            s_try = s_j + ds_c + ds_extra
            f = ml.sample(s_try)
            hw = float(f["width_m"]) * 0.5
            for lat_pad in (9.6, 10.8, 12.2):
                lat = side_j * (hw + lat_pad)
                cx = f["x"] + f["rx"] * lat
                cz = f["z"] + f["rz"] * lat
                yaw_base = yaw_from_tangent(-f["rx"], -f["rz"]) if side_j > 0 else yaw_from_tangent(f["rx"], f["rz"])
                yaw = wrap_pi(yaw_base + math.pi)
                if try_place_bldg(
                    cx, cz, f["y"], yaw, "kit_vn_corner_building", s_try,
                    min_edge_corner_clear=2.2, min_center_ml_dist=19.2,
                    sc_xz=1.0, sc_y=round(rng.uniform(0.95, 1.06), 2),
                    auto_aim_nearest_road=True, min_dot=0.87,
                ):
                    corner_placed += 1
                    placed_this = True
                    break

    # ---- PASS 1: Contiguous Shophouse Rows (Row A, Row B, Row C rotated for street-view variety!) ----
    # Target: 50..64 total rows across mainline + side-roads + connected collector loops!
    mainline_row_spans = [
        # (s_start, s_end, side, lat_abs, step_m, preferred_order)
        (48.0, 645.0, -1, 21.2, 58.0, ("kit_vn_shophouse_row_b", "kit_vn_shophouse_row_a", "kit_vn_shophouse_row_c")),
        (700.0, 2195.0, -1, 21.4, 122.0, ("kit_vn_shophouse_row_c", "kit_vn_shophouse_row_a", "kit_vn_shophouse_row_b")),
        (2225.0, 3530.0, -1, 21.0, 132.0, ("kit_vn_shophouse_row_c", "kit_vn_shophouse_row_b", "kit_vn_shophouse_row_a")),
        (2235.0, 2970.0, 1, 21.0, 125.0, ("kit_vn_shophouse_row_a", "kit_vn_shophouse_row_c", "kit_vn_shophouse_row_b")),
        (4238.0, 4465.0, -1, 20.6, 82.0, ("kit_vn_shophouse_row_b", "kit_vn_shophouse_row_a", "kit_vn_shophouse_row_c")),
        (4238.0, 4445.0, 1, 20.6, 84.0, ("kit_vn_shophouse_row_c", "kit_vn_shophouse_row_b", "kit_vn_shophouse_row_a")),
    ]
    row_idx = 0
    for s0, s1, side, lat_abs, step_m, order in mainline_row_spans:
        s_cur = s0
        while s_cur <= s1:
            if BRIDGE_EXCL_S0 <= s_cur <= BRIDGE_EXCL_S1:
                s_cur += step_m
                continue
            if side > 0 and (s_cur < 330.0 or (1390.0 <= s_cur <= 1655.0)):
                s_cur += step_m
                continue
            if near_sr_junction(s_cur, side, 31.0) or near_overpass(s_cur, 28.0):
                s_cur += 18.0
                continue
            f = ml.sample(s_cur)
            lat = side * (lat_abs + rng.uniform(-0.2, 0.5))
            cx = f["x"] + f["rx"] * lat
            cz = f["z"] + f["rz"] * lat
            yaw_base = yaw_from_tangent(-f["rx"], -f["rz"]) if side > 0 else yaw_from_tangent(f["rx"], f["rz"])
            yaw = wrap_pi(yaw_base + math.pi)
            asset = order[row_idx % len(order)]
            ok = try_place_bldg(
                cx, cz, f["y"], yaw, asset, s_cur,
                min_edge_corner_clear=2.6, min_center_ml_dist=19.8,
                sc_xz=round(rng.uniform(0.96, 1.02), 2),
                sc_y=round(rng.uniform(0.94, 1.06), 2),
                min_dot=0.92,
            )
            if ok:
                row_idx += 1
                s_cur += step_m + rng.uniform(-2.0, 2.5)
            else:
                s_cur += 14.0

    # Side-road flanking shophouse rows (all 8 OSM arms, cycling row_a/b/c!)
    for sr in sr_meta:
        rx, rz = sr["right_xz"]
        cps = sr["cps"]
        sr_len = sr["length_m"]
        for sr_side in (-1, 1):
            d_along = 54.0
            if d_along + 18.0 > sr_len:
                continue
            smp = helpers["sample_polyline_at_s"](cps, d_along)
            cx = smp["x"] + rx * (sr_side * 15.0)
            cz = smp["z"] + rz * (sr_side * 15.0)
            yaw_base = yaw_from_tangent(-rx, -rz) if sr_side > 0 else yaw_from_tangent(rx, rz)
            yaw = wrap_pi(yaw_base + math.pi)
            asset = ROW_ASSETS[row_idx % len(ROW_ASSETS)]
            if try_place_bldg(
                cx, cz, smp["y"], yaw, asset, sr["s_m"],
                min_edge_corner_clear=2.4, min_center_ml_dist=20.0,
                sc_xz=0.98, sc_y=round(rng.uniform(0.94, 1.06), 2),
                min_dot=0.92,
            ):
                row_idx += 1

    # Connected Loop 1 (Gara Collector) & Loop 3 (Bien Hoa Collector) shophouse rows
    loop1_cps = loop_meta["loop1_edge"]["control_points"]
    loop1_len = helpers["sample_polyline_at_s"](loop1_cps, 0.0)["total_length_m"]
    for d_l1, l1_side in ((140.0, -1), (210.0, -1), (345.0, -1), (420.0, -1), (485.0, -1), (155.0, 1), (470.0, 1)):
        if d_l1 >= loop1_len - 70.0:
            continue
        smp = helpers["sample_polyline_at_s"](loop1_cps, d_l1)
        cx = smp["x"] + smp["rx"] * (l1_side * 15.2)
        cz = smp["z"] + smp["rz"] * (l1_side * 15.2)
        yaw_base = yaw_from_tangent(-smp["rx"], -smp["rz"]) if l1_side > 0 else yaw_from_tangent(smp["rx"], smp["rz"])
        yaw = wrap_pi(yaw_base + math.pi)
        asset = ROW_ASSETS[row_idx % len(ROW_ASSETS)]
        if try_place_bldg(
            cx, cz, smp["y"], yaw, asset, 560.0 + d_l1,
            min_edge_corner_clear=2.6, min_center_ml_dist=22.0,
            sc_xz=0.98, sc_y=round(rng.uniform(0.94, 1.06), 2),
            min_dot=0.92,
        ):
            row_idx += 1

    # ---- PASS 2: 10..14 Arched Blue-White Industrial Factories (kit_vn_factory_compound, sv_ref_06!) ----
    # Placed along East industrial Xa Lo Ha Noi, West Binh An industrial corridor, and East ICD Tan Van Loop!
    factory_count = 0
    factory_ml_specs = [
        # (s_m, side, lat_abs)
        (430.0, 1, 27.5),
        (560.0, 1, 28.0),
        (910.0, -1, 44.0),
        (1340.0, -1, 28.0),
        (1660.0, -1, 28.0),
        (1990.0, -1, 28.5),
        (2380.0, 1, 28.0),
        (2710.0, 1, 28.5),
        (3185.0, 1, 27.5),
        (3340.0, 1, 27.5),
        (3490.0, 1, 27.5),
    ]
    for s_fc, side_fc, lat_fc in factory_ml_specs:
        if factory_count >= 14:
            break
        f = ml.sample(s_fc)
        cx = f["x"] + f["rx"] * (side_fc * lat_fc)
        cz = f["z"] + f["rz"] * (side_fc * lat_fc)
        yaw_base = yaw_from_tangent(-f["rx"], -f["rz"]) if side_fc > 0 else yaw_from_tangent(f["rx"], f["rz"])
        yaw = wrap_pi(yaw_base + math.pi)
        if try_place_bldg(
            cx, cz, f["y"], yaw, "kit_vn_factory_compound", s_fc,
            min_edge_corner_clear=2.8, min_center_ml_dist=24.0,
            sc_xz=round(rng.uniform(0.95, 1.04), 2),
            sc_y=round(rng.uniform(0.95, 1.08), 2),
            auto_aim_nearest_road=True, min_dot=0.88,
        ):
            factory_count += 1

    # Additional factories directly along East ICD Tan Van Loop (sr_loop_tanvan_icd_e)
    loop2_cps = loop_meta["loop2_edge"]["control_points"]
    loop2_len = helpers["sample_polyline_at_s"](loop2_cps, 0.0)["total_length_m"]
    for d_l2, l2_side in ((165.0, 1), (285.0, 1), (410.0, 1), (535.0, 1), (225.0, -1), (360.0, -1), (490.0, -1)):
        if factory_count >= 13 or d_l2 >= loop2_len - 85.0:
            break
        smp = helpers["sample_polyline_at_s"](loop2_cps, d_l2)
        cx = smp["x"] + smp["rx"] * (l2_side * 19.5)
        cz = smp["z"] + smp["rz"] * (l2_side * 19.5)
        yaw_base = yaw_from_tangent(-smp["rx"], -smp["rz"]) if l2_side > 0 else yaw_from_tangent(smp["rx"], smp["rz"])
        yaw = wrap_pi(yaw_base + math.pi)
        if try_place_bldg(
            cx, cz, smp["y"], yaw, "kit_vn_factory_compound", 2160.0 + d_l2,
            min_edge_corner_clear=2.8, min_center_ml_dist=24.0,
            sc_xz=round(rng.uniform(0.94, 1.02), 2),
            sc_y=round(rng.uniform(0.95, 1.06), 2),
            auto_aim_nearest_road=True, min_dot=0.88,
        ):
            factory_count += 1

    # ---- PASS 3: 8..12 7-Story Detailed VN Apartments (kit_vn_apartment_midrise) in Ring 1.5 ----
    apt_count = 0
    apt_specs = [
        # Thu Duc / Suoi Tien
        (165.0, -1, 44.0),
        (420.0, -1, 45.0),
        (500.0, 1, 44.0),
        # Binh An (behind frontline shophouses / along corridor)
        (820.0, -1, 46.0),
        (1460.0, -1, 46.0),
        (1820.0, -1, 46.0),
        # Tan Van residential
        (2350.0, -1, 45.0),
        (2540.0, 1, 44.0),
        (2850.0, -1, 45.0),
        # TP. Bien Hoa East Bank
        (4275.0, -1, 44.0),
        (4410.0, -1, 44.0),
        (4415.0, 1, 56.0),
    ]
    for s_ap, side_ap, lat_ap in apt_specs:
        if apt_count >= 11:
            break
        f = ml.sample(s_ap)
        cx = f["x"] + f["rx"] * (side_ap * lat_ap)
        cz = f["z"] + f["rz"] * (side_ap * lat_ap)
        yaw_base = yaw_from_tangent(-f["rx"], -f["rz"]) if side_ap > 0 else yaw_from_tangent(f["rx"], f["rz"])
        yaw = wrap_pi(yaw_base + math.pi)
        if try_place_bldg(
            cx, cz, f["y"], yaw, "kit_vn_apartment_midrise", s_ap,
            min_edge_corner_clear=3.0, min_center_ml_dist=28.0,
            sc_xz=1.0, sc_y=round(rng.uniform(0.94, 1.06), 2),
            auto_aim_nearest_road=True, min_dot=0.88,
        ):
            apt_count += 1

    # ---- PASS 4: Single Shophouses (a..d) & Suburban Warehouses Infill on Side-Roads, Loops & Mainline ----
    for sr in sr_meta:
        rx, rz = sr["right_xz"]
        cps = sr["cps"]
        sr_len = sr["length_m"]
        for sr_side in (-1, 1):
            for d_along in (32.0, 80.0):
                if d_along + 8.0 > sr_len:
                    continue
                smp = helpers["sample_polyline_at_s"](cps, d_along)
                cx = smp["x"] + rx * (sr_side * 14.0)
                cz = smp["z"] + rz * (sr_side * 14.0)
                yaw_base = yaw_from_tangent(-rx, -rz) if sr_side > 0 else yaw_from_tangent(rx, rz)
                yaw = wrap_pi(yaw_base + math.pi)
                asset = SINGLE_SHOP_ASSETS[rng.randrange(len(SINGLE_SHOP_ASSETS))]
                try_place_bldg(
                    cx, cz, smp["y"], yaw, asset, sr["s_m"],
                    min_edge_corner_clear=2.2, min_center_ml_dist=24.0,
                    sc_xz=round(rng.uniform(0.95, 1.06), 2),
                    sc_y=round(rng.uniform(0.92, 1.10), 2),
                    min_dot=0.88,
                )

    # Loop 3 (Bien Hoa Collector) single shophouses lining the neighborhood block
    loop3_cps = loop_meta["loop3_edge"]["control_points"]
    loop3_len = helpers["sample_polyline_at_s"](loop3_cps, 0.0)["total_length_m"]
    for d_l3 in (60.0, 96.0, 145.0, 185.0):
        if d_l3 >= loop3_len - 35.0:
            continue
        smp = helpers["sample_polyline_at_s"](loop3_cps, d_l3)
        for l3_side in (-1, 1):
            cx = smp["x"] + smp["rx"] * (l3_side * 14.0)
            cz = smp["z"] + smp["rz"] * (l3_side * 14.0)
            yaw_base = yaw_from_tangent(-smp["rx"], -smp["rz"]) if l3_side > 0 else yaw_from_tangent(smp["rx"], smp["rz"])
            yaw = wrap_pi(yaw_base + math.pi)
            asset = SINGLE_SHOP_ASSETS[rng.randrange(len(SINGLE_SHOP_ASSETS))]
            try_place_bldg(
                cx, cz, smp["y"], yaw, asset, 4410.0,
                min_edge_corner_clear=2.4, min_center_ml_dist=20.0,
                sc_xz=round(rng.uniform(0.96, 1.04), 2),
                sc_y=round(rng.uniform(0.94, 1.08), 2),
                auto_aim_nearest_road=True, min_dot=0.88,
            )

    # Mainline infill & suburban warehouses
    infill_spans = [
        (80.0, 2180.0, -1, 20.6, 52.0, 0.25),
        (375.0, 625.0, 1, 21.0, 48.0, 0.20),
        (2230.0, 3550.0, -1, 21.5, 52.0, 0.30),
        (2230.0, 2970.0, 1, 21.2, 50.0, 0.25),
        (3110.0, 3540.0, 1, 23.2, 78.0, 0.80),
        (4235.0, 4465.0, -1, 21.0, 44.0, 0.25),
        (4245.0, 4445.0, 1, 21.0, 46.0, 0.25),
    ]
    for s0, s1, side, lat_abs, step_m, wh_prob in infill_spans:
        s_cur = s0
        while s_cur <= s1:
            if BRIDGE_EXCL_S0 <= s_cur <= BRIDGE_EXCL_S1:
                s_cur += step_m
                continue
            if near_sr_junction(s_cur, side, 26.0) or near_overpass(s_cur, 19.0):
                s_cur += 14.0
                continue
            is_wh = rng.random() < wh_prob
            asset = "kit_vn_warehouse_suburban" if is_wh else SINGLE_SHOP_ASSETS[rng.randrange(len(SINGLE_SHOP_ASSETS))]
            lat = side * ((lat_abs + 2.8) if is_wh else lat_abs)
            f = ml.sample(s_cur)
            cx = f["x"] + f["rx"] * lat
            cz = f["z"] + f["rz"] * lat
            yaw_base = yaw_from_tangent(-f["rx"], -f["rz"]) if side > 0 else yaw_from_tangent(f["rx"], f["rz"])
            yaw = wrap_pi(yaw_base + math.pi)
            try_place_bldg(
                cx, cz, f["y"], yaw, asset, s_cur,
                min_edge_corner_clear=2.5, min_center_ml_dist=18.5,
                sc_xz=round(rng.uniform(0.95, 1.06), 2),
                sc_y=round(rng.uniform(0.92, 1.10), 2),
                min_dot=0.88,
            )
            s_cur += step_m

    return placed


def build_ring1_street_life(
    ml,
    dem,
    edge_index: FastEdgeIndex,
    sr_meta: list[dict],
    loop_meta: dict,
    river_poly: list[list[float]],
    all_heroes: list[dict],
    buildings: list[dict],
    branch_meta: dict,
    scout: dict,
    helpers: dict,
    rng: random.Random,
) -> tuple[list[dict], list[dict], list[dict], bool]:
    """Build explicit median_breaks, 7 open-median crosswalks, 14 live countdown traffic lights,
    50..56 sidewalk_life clusters, 7 parked coaches, shelters, billboards, median lamps & parked street."""
    dist_poly_fn = helpers["dist_point_to_polygon_xz"]
    props: list[dict] = []
    first_hint_emitted: set[str] = set()

    def add_prop(
        asset: str,
        x: float,
        y: float,
        z: float,
        yaw_rad: float,
        s_m: float,
        extra: dict | None = None,
    ) -> None:
        item: dict = {
            "asset": asset,
            "prop_type": asset,
            "pos": [r2(x), r2(y), r2(z)],
            "yaw_rad": r4(wrap_pi(yaw_rad)),
            "yaw_deg": r2(math.degrees(wrap_pi(yaw_rad))),
            "s_m": r2(s_m),
        }
        if asset in NEW_ASSET_PATHS and asset not in first_hint_emitted:
            item["asset_path"] = NEW_ASSET_PATHS[asset]
            first_hint_emitted.add(asset)
        if extra:
            item.update(extra)
        props.append(item)

    # 1. Explicit Median Breaks (+-10.5m around EVERY crosswalk AND every mainline junction mouth!)
    #    Guarantees open tapered concrete medians so crosswalks & left-turns into Loop 1/2/3 are unobstructed!
    raw_breaks: list[tuple[float, float]] = []
    for cw_s, _ in CROSSWALK_SPECS:
        raw_breaks.append((cw_s - 10.5, cw_s + 10.5))
    for sr in sr_meta:
        pad_sr = 18.0 if sr["id"] == "sr_tan_van_icd_e" else 10.5
        raw_breaks.append((sr["s_m"] - pad_sr, sr["s_m"] + pad_sr))
    raw_breaks.append((loop_meta["bien_hoa_rejoin_s"] - 18.0, loop_meta["bien_hoa_rejoin_s"] + 18.0))
    raw_breaks.sort()
    merged_breaks: list[tuple[float, float]] = []
    for b0, b1 in raw_breaks:
        if merged_breaks and b0 <= merged_breaks[-1][1] + 0.5:
            merged_breaks[-1] = (merged_breaks[-1][0], max(merged_breaks[-1][1], b1))
        else:
            merged_breaks.append((b0, b1))
    median_breaks = [
        {"s_start_m": r2(b0), "s_end_m": r2(b1)}
        for b0, b1 in merged_breaks
    ]

    def in_median_break(s_val: float, pad: float = 3.0) -> bool:
        return any((b0 - pad) <= s_val <= (b1 + pad) for b0, b1 in merged_breaks)

    # 2. Crosswalks (7 open-median zebra crossings: 6 urban + 1 East-Bank Bien Hoa, skip_median=False!)
    #    Omit 'edge_id' on East Bank (4334m) so SectorBuilder samples global s_m cleanly!
    crosswalks: list[dict] = []
    for cw_s, cw_w in CROSSWALK_SPECS:
        cw_entry: dict = {
            "s_m": r2(cw_s),
            "width_m": r2(cw_w),
            "length_m": 3.6,
            "skip_median": False,
        }
        if cw_s < 2750.0:
            cw_entry["edge_id"] = "ml_urban_4lane"
        crosswalks.append(cw_entry)

    # 3. prop_vn_median_lamp (~54 twin-arm lamps every 42.5m along ml_urban_4lane median, skipping median_breaks!)
    excl_median_s = list(OVERPASS_S_LIST) + [260.0, 1360.0, 2480.0]
    s_lamp = 36.0
    while s_lamp <= 2724.0:
        if (not in_median_break(s_lamp, pad=5.0)) and all(abs(s_lamp - ex_s) >= 14.0 for ex_s in excl_median_s):
            fl = ml.sample(s_lamp)
            add_prop("prop_vn_median_lamp", fl["x"], fl["y"], fl["z"], fl["yaw"], s_lamp, {"on_median": True})
        s_lamp += 42.5

    # 4. prop_vn_traffic_light (14 live animated countdown gantries flanking ALL 7 signalized intersections!)
    #    CRITICAL REV 3 GLB ORIENTATION: prop_vn_traffic_light.glb arm extends along LOCAL -X (X in [-5.0..0.0])!
    #    - At yaw = ft["yaw"], local -X = (-rx, -rz) = LEFT (inward when pole is on RIGHT/East side_tl > 0!).
    #    - At yaw = ft["yaw"] + pi, local -X = (+rx, +rz) = RIGHT (inward when pole is on LEFT/West side_tl < 0!).
    for s_jct, sr_side, phase_s in SIGNALIZED_INTERSECTIONS:
        for ds_off, side_tl in ((-15.5, sr_side), (15.5, -sr_side)):
            s_p = s_jct + ds_off
            ft = ml.sample(s_p)
            hw = float(ft["width_m"]) * 0.5
            lat_abs = hw + 2.0
            tx = ft["x"] + ft["rx"] * (side_tl * lat_abs)
            tz = ft["z"] + ft["rz"] * (side_tl * lat_abs)
            ec, _, _ = edge_index.min_clearance(tx, tz)
            if ec < 1.7:
                lat_abs = hw + 2.8
                tx = ft["x"] + ft["rx"] * (side_tl * lat_abs)
                tz = ft["z"] + ft["rz"] * (side_tl * lat_abs)
            tl_yaw = wrap_pi(ft["yaw"] if side_tl > 0 else (ft["yaw"] + math.pi))
            add_prop(
                "prop_vn_traffic_light",
                tx,
                ft["y"],
                tz,
                tl_yaw,
                s_p,
                {"phase_offset_s": r2(phase_s), "junction_s_m": r2(s_jct)},
            )

    # 5. prop_vn_bus_shelter (8 authentic HCMC shelters near OSM stops)
    shelter_specs = [
        (235.0, -1),
        (632.0, 1),
        (1132.0, 1),
        (1322.0, -1),
        (1845.0, -1),
        (1995.0, 1),
        (2815.0, 1),
        (4300.0, -1),
    ]
    for s_bs, side_bs in shelter_specs:
        fb = ml.sample(s_bs)
        hw = float(fb["width_m"]) * 0.5
        lat_bs = side_bs * (hw + 2.6)
        bx = fb["x"] + fb["rx"] * lat_bs
        bz = fb["z"] + fb["rz"] * lat_bs
        ec, _, _ = edge_index.min_clearance(bx, bz)
        if ec < 1.8:
            lat_bs = side_bs * (hw + 3.2)
            bx = fb["x"] + fb["rx"] * lat_bs
            bz = fb["z"] + fb["rz"] * lat_bs
        yaw_base = yaw_from_tangent(-fb["rx"], -fb["rz"]) if side_bs > 0 else yaw_from_tangent(fb["rx"], fb["rz"])
        bs_yaw = wrap_pi(yaw_base + math.pi)
        add_prop("prop_vn_bus_shelter", bx, fb["y"], bz, bs_yaw, s_bs)

    # 6. prop_vn_billboard (10 highway advertising billboards)
    billboard_specs = [
        (165.0, -1, 17.8),
        (410.0, 1, 18.2),
        (820.0, -1, 18.0),
        (1060.0, 1, 18.5),
        (1685.0, 1, 18.0),
        (2060.0, -1, 18.0),
        (2380.0, 1, 18.0),
        (2920.0, -1, 17.8),
        (3440.0, -1, 17.8),
        (4395.0, -1, 17.8),
    ]
    for s_bb, side_bb, lat_abs in billboard_specs:
        fbb = ml.sample(s_bb)
        bx = fbb["x"] + fbb["rx"] * (side_bb * lat_abs)
        bz = fbb["z"] + fbb["rz"] * (side_bb * lat_abs)
        ec, _, _ = edge_index.min_clearance(bx, bz)
        if ec < 3.5 or dist_poly_fn(bx, bz, river_poly) < 18.0:
            continue
        yaw_bb = wrap_pi(fbb["yaw"] + math.pi + side_bb * math.radians(22.0))
        y_g = max(WATER_Y_M + 0.4, fbb["y"] * 0.7 + dem.sample(bx, bz) * 0.3)
        add_prop("prop_vn_billboard", bx, y_g, bz, yaw_bb, s_bb)

    # 7. prop_vn_parked_coach (7 static touring coaches in herringbone bays at Ben xe Mien Dong Moi)
    #    Strictly >= 18m clear of bxmd_moi spawn (s_ml=22, lat=34) & exit ramp (s_ml>=110),
    #    aligned cleanly inside the painted herringbone bays (lat=46.4 & lat=20.4)!
    f0 = branch_meta["apron_frame_0"]
    ay = branch_meta["apron_y"]
    apron_yaw = f0["yaw"]
    coach_bays = [
        (-4.0, 46.5, -35.0),
        (68.0, 46.5, -35.0),
        (78.0, 46.5, -35.0),
        (88.0, 46.5, -35.0),
        (-2.0, 20.4, 35.0),
        (66.0, 20.4, 35.0),
        (78.0, 20.4, 35.0),
    ]
    for ds_c, lat_c, ang_deg in coach_bays:
        cx = f0["x"] + f0["tx"] * ds_c + f0["rx"] * lat_c
        cz = f0["z"] + f0["tz"] * ds_c + f0["rz"] * lat_c
        cyaw = wrap_pi(apron_yaw + math.radians(ang_deg))
        add_prop("prop_vn_parked_coach", cx, ay, cz, cyaw, max(0.0, ds_c), {"in_terminal_bay": True})

    # 8. prop_vn_parked_street (22 sidewalk parked car+motorbike clusters)
    parked_count = 0
    used_s_side: list[tuple[float, int]] = []
    ps_candidates: list[tuple[float, int]] = []
    for s_val in range(65, 2710, 78):
        ps_candidates.append((float(s_val), -1))
    for s_val in range(2240, 2970, 95):
        ps_candidates.append((float(s_val), 1))
    for s_val in range(4245, 4455, 60):
        ps_candidates.append((float(s_val), -1))
        ps_candidates.append((float(s_val), 1))

    for s_ps, side_ps in ps_candidates:
        if parked_count >= 22:
            break
        if any(abs(s_ps - sr["s_m"]) < 26.0 and sr["side"] == side_ps for sr in sr_meta):
            continue
        if any(abs(s_ps - ov) < 22.0 for ov in OVERPASS_S_LIST):
            continue
        if side_ps < 0 and abs(s_ps - 2480.0) < 35.0:
            continue
        if any(abs(s_ps - us) < 72.0 and side_ps == uside for us, uside in used_s_side):
            continue
        fp = ml.sample(s_ps)
        hw = float(fp["width_m"]) * 0.5
        lat_abs = max(12.8, hw + 2.0)
        px = fp["x"] + fp["rx"] * (side_ps * lat_abs)
        pz = fp["z"] + fp["rz"] * (side_ps * lat_abs)
        ec, _, _ = edge_index.min_clearance(px, pz)
        if ec < 1.65 or dist_poly_fn(px, pz, river_poly) < 18.0:
            continue
        if any(math.hypot(px - p["pos"][0], pz - p["pos"][2]) < 10.0 for p in props):
            continue
        yaw_ps = wrap_pi((fp["yaw"] + math.pi * 0.5) if side_ps > 0 else (fp["yaw"] - math.pi * 0.5))
        add_prop("prop_vn_parked_street", px, fp["y"] + 0.13, pz, yaw_ps, s_ps)
        used_s_side.append((s_ps, side_ps))
        parked_count += 1

    # 9. prop_vn_sidewalk_life (48..56 authentic VN sidewalk cafe umbrella/table/cabinet/bollard/sign clusters!)
    #    Placed along widened 3.2m urban sidewalks of Xa Lo Ha Noi, Loop 1 (Gara collector) & Bien Hoa!
    #    Strictly >= 1.6m outside asphalt edge, 0 overlap with roads/shelters/lights/parked cars!
    sw_life_count = 0
    sw_candidates: list[tuple[float, float, float, float, float]] = []  # (x, y, z, yaw_rad, s_m)

    # 9a. Mainline Xa Lo Ha Noi West & East urban sidewalks (s=75..2705m) & East-bank Bien Hoa (4245..4455m)
    ml_sw_ranges = [
        (75, 2705, 62, -1),
        (365, 640, 68, 1),
        (2235, 2975, 80, 1),
        (4245, 4455, 65, -1),
        (4250, 4440, 75, 1),
    ]
    for s_lo, s_hi, s_step, side_sw in ml_sw_ranges:
        for s_val in range(s_lo, s_hi, s_step):
            s_f = float(s_val)
            if any(abs(s_f - sr["s_m"]) < 24.0 and sr["side"] == side_sw for sr in sr_meta):
                continue
            if any(abs(s_f - ov) < 22.0 for ov in OVERPASS_S_LIST):
                continue
            if side_sw < 0 and abs(s_f - 2480.0) < 35.0:
                continue
            fs = ml.sample(s_f)
            hw = float(fs["width_m"]) * 0.5
            lat_abs = hw + 2.35  # Center on widened 3.2m sidewalk (bollards at +0.76m => >= 1.6m clear of asphalt!)
            px = fs["x"] + fs["rx"] * (side_sw * lat_abs)
            pz = fs["z"] + fs["rz"] * (side_sw * lat_abs)
            # Local +Z faces road so curb bollards (+Z=+0.76) sit along curb & umbrella/cabinet sit back!
            yaw_base = yaw_from_tangent(-fs["rx"], -fs["rz"]) if side_sw > 0 else yaw_from_tangent(fs["rx"], fs["rz"])
            yaw_sw = wrap_pi(yaw_base + math.pi)
            sw_candidates.append((px, fs["y"] + 0.13, pz, yaw_sw, s_f))

    # 9b. Loop 1 (sr_loop_gara_collector_w) neighborhood sidewalks
    loop1_cps = loop_meta["loop1_edge"]["control_points"]
    loop1_len = helpers["sample_polyline_at_s"](loop1_cps, 0.0)["total_length_m"]
    for d_sw in range(115, int(loop1_len) - 90, 75):
        smp = helpers["sample_polyline_at_s"](loop1_cps, float(d_sw))
        for l_side in (-1, 1):
            px = smp["x"] + smp["rx"] * (l_side * 7.15)  # half_w=5.0 -> 2.15m outside asphalt
            pz = smp["z"] + smp["rz"] * (l_side * 7.15)
            yaw_base = yaw_from_tangent(-smp["rx"], -smp["rz"]) if l_side > 0 else yaw_from_tangent(smp["rx"], smp["rz"])
            sw_candidates.append((px, smp["y"] + 0.13, pz, wrap_pi(yaw_base + math.pi), 560.0 + float(d_sw)))

    sw_placed_xz: list[tuple[float, float]] = []
    for px, py, pz, yaw_sw, s_sw in sw_candidates:
        if sw_life_count >= 54:
            break
        # Verify full OBB footprint (4.0m x 1.9m) clear of ALL road edges!
        pts_sw = obb_sample_points_xz(px, pz, 4.0, 1.9, yaw_sw, include_mids=False)
        ec_ctr, _, _ = edge_index.min_clearance(px, pz)
        if ec_ctr < 1.85:
            continue
        if any(edge_index.min_clearance(qx, qz)[0] < 1.15 for qx, qz in pts_sw):
            continue
        if dist_poly_fn(px, pz, river_poly) < 18.0:
            continue
        if any(math.hypot(px - p["pos"][0], pz - p["pos"][2]) < 7.5 for p in props):
            continue
        if any(math.hypot(px - qx, pz - qz) < 28.0 for qx, qz in sw_placed_xz):
            continue
        add_prop("prop_vn_sidewalk_life", px, py, pz, yaw_sw, s_sw)
        sw_placed_xz.append((px, pz))
        sw_life_count += 1

    return crosswalks, median_breaks, props, True


def build_utility_poles_and_overhead_wires(
    ml,
    edge_index: FastEdgeIndex,
    sr_meta: list[dict],
    loop_meta: dict,
    river_poly: list[list[float]],
    existing_props: list[dict],
    all_heroes: list[dict],
    helpers: dict,
) -> tuple[list[dict], list[dict]]:
    """Build continuous VN utility poles (~44m) along Xa Lo Ha Noi, Loop 1, Loop 2 & East-bank Bien Hoa,
    plus ~110..150 sagging 3-phase MV power + thick black telecom overhead_wires spans."""
    dist_poly_fn = helpers["dist_point_to_polygon_xz"]
    catmull_clear_fn = helpers["min_dist_to_any_edge_clearance_catmull"]
    edges = edge_index.edges
    ml_edges = [e for e in edges if e.get("is_mainline")]

    poles: list[dict] = []
    # group_key -> list of (along_s, x, y, z)
    pole_groups: dict[str, list[tuple[float, float, float, float]]] = {}

    hero_pts = [
        (h["pos"][0], h["pos"][2], 22.0 if h["asset"] in ("hero_bxmd_gate", "hero_vn_repair_garage") else 16.0)
        for h in all_heroes
        if h["asset"] in (
            "hero_bxmd_gate",
            "hero_vn_repair_garage",
            "hero_vn_gas_station",
            "hero_pedestrian_overpass",
            "hero_gantry_qcvn",
            "hero_bxmd_moi_terminal",
        )
    ]
    gantry_s_list = [260.0, 1360.0, 3580.0, 4280.0]

    def can_place_pole(px: float, pz: float, min_req_clear: float) -> bool:
        ec_poly, _, _ = edge_index.min_clearance(px, pz)
        if ec_poly < min_req_clear:
            return False
        ec_cm, _ = catmull_clear_fn(px, pz, edges)
        if ec_cm < min_req_clear:
            return False
        if dist_poly_fn(px, pz, river_poly) < 12.0:
            return False
        for hx, hz, hr in hero_pts:
            if math.hypot(px - hx, pz - hz) < hr:
                return False
        for ep in existing_props:
            if ep["asset"] in ("prop_vn_traffic_light", "prop_vn_bus_shelter", "prop_vn_billboard"):
                if math.hypot(px - ep["pos"][0], pz - ep["pos"][2]) < 5.5:
                    return False
        for pp in poles:
            if math.hypot(px - pp["pos"][0], pz - pp["pos"][2]) < 14.0:
                return False
        return True

    def add_pole(group_id: str, along_s: float, x: float, y: float, z: float, yaw_rad: float, s_m: float) -> None:
        poles.append({
            "asset": "prop_vn_utility_pole",
            "prop_type": "prop_vn_utility_pole",
            "pos": [r2(x), r2(y), r2(z)],
            "yaw_rad": r4(wrap_pi(yaw_rad)),
            "yaw_deg": r2(math.degrees(wrap_pi(yaw_rad))),
            "s_m": r2(s_m),
        })
        pole_groups.setdefault(group_id, []).append((along_s, x, y, z))

    # 1. Mainline Xa Lo Ha Noi BOTH sides (s = 160..3,660 m, step = 44 m, clear >= 2.5 m)
    for side in (-1, 1):
        gid = "ml_west_w" if side < 0 else "ml_west_e"
        s_cur = 160.0
        while s_cur <= 3660.0:
            if any(abs(s_cur - ov) < 18.0 for ov in OVERPASS_S_LIST):
                s_cur += 44.0
                continue
            if any(abs(s_cur - gs) < 14.0 for gs in gantry_s_list):
                s_cur += 44.0
                continue
            f = ml.sample(s_cur)
            hw = float(f["width_m"]) * 0.5
            lat_abs = 14.0 if hw >= 10.9 else 13.6
            px = f["x"] + f["rx"] * (side * lat_abs)
            pz = f["z"] + f["rz"] * (side * lat_abs)
            if can_place_pole(px, pz, min_req_clear=2.55):
                # yaw aligns local X with road right (perp to wire) so 3 insulators match overhead_wires!
                yaw = wrap_pi(f["yaw"] if side > 0 else (f["yaw"] + math.pi))
                add_pole(gid, s_cur, px, f["y"], pz, yaw, s_cur)
            s_cur += 44.0

    # 2. East-bank TP. Bien Hoa BOTH sides (s = 4,180..4,510 m, step = 44 m, clear >= 3.4 m)
    for side in (-1, 1):
        gid = "ml_east_w" if side < 0 else "ml_east_e"
        s_cur = 4180.0
        while s_cur <= 4510.0:
            if any(abs(s_cur - gs) < 14.0 for gs in gantry_s_list):
                s_cur += 44.0
                continue
            f = ml.sample(s_cur)
            lat_abs = 13.85  # half_w = 10.0 -> 3.85m outside asphalt (clear >= 3.4m outside guardrails!)
            px = f["x"] + f["rx"] * (side * lat_abs)
            pz = f["z"] + f["rz"] * (side * lat_abs)
            if can_place_pole(px, pz, min_req_clear=3.45):
                yaw = wrap_pi(f["yaw"] if side > 0 else (f["yaw"] + math.pi))
                add_pole(gid, s_cur, px, f["y"], pz, yaw, s_cur)
            s_cur += 44.0

    # 3. Connected Loop 1 (sr_loop_gara_collector_w) outer West side (~46m spacing, clear >= 2.2m)
    #    & Connected Loop 2 (sr_loop_tanvan_icd_e) outer East side (~48m spacing, clear >= 2.2m)
    for loop_key, l_side, step_m, base_s in (
        ("loop1_edge", -1, 46.0, 560.0),
        ("loop2_edge", 1, 48.0, 2160.0),
    ):
        l_cps = loop_meta[loop_key]["control_points"]
        l_len = helpers["sample_polyline_at_s"](l_cps, 0.0)["total_length_m"]
        gid = f"pole_{loop_key}"
        d_cur = 48.0
        while d_cur <= l_len - 48.0:
            smp = helpers["sample_polyline_at_s"](l_cps, d_cur)
            px = smp["x"] + smp["rx"] * (l_side * 7.65)  # half_w = 5.0 -> 2.65m clear of asphalt!
            pz = smp["z"] + smp["rz"] * (l_side * 7.65)
            if can_place_pole(px, pz, min_req_clear=2.25):
                yaw = wrap_pi(smp["yaw"] if l_side > 0 else (smp["yaw"] + math.pi))
                add_pole(gid, d_cur, px, smp["y"], pz, yaw, base_s + d_cur)
            d_cur += step_m

    # 4. Connect EVERY consecutive pair of poles on the same side of the same road (15m <= dist <= 75m)
    #    NEVER crossing the mainline or clipping overpasses!
    ml_idx = FastEdgeIndex(ml_edges)
    overhead_wires: list[dict] = []
    ov_pts = [(ml.sample(ov)["x"], ml.sample(ov)["z"]) for ov in OVERPASS_S_LIST]

    for gid, plist in pole_groups.items():
        plist.sort(key=lambda item: item[0])
        for i in range(len(plist) - 1):
            _, x0, y0, z0 = plist[i]
            _, x1, y1, z1 = plist[i + 1]
            dist = math.hypot(x1 - x0, z1 - z0)
            if not (15.0 <= dist <= 75.0):
                continue
            # Ensure span stays strictly outside mainline pavement & clear of pedestrian overpasses
            span_ok = True
            for u in (0.25, 0.50, 0.75):
                mx = x0 + (x1 - x0) * u
                mz = z0 + (z1 - z0) * u
                ml_c, _, _ = ml_idx.min_clearance(mx, mz)
                if ml_c < 1.2:
                    span_ok = False
                    break
                if any(math.hypot(mx - ox, mz - oz) < 16.0 for ox, oz in ov_pts):
                    span_ok = False
                    break
            if not span_ok:
                continue
            overhead_wires.append({
                "mode": "pole_span",
                "bundle": True,
                "p0": [r2(x0), r2(y0), r2(z0)],
                "p1": [r2(x1), r2(y1), r2(z1)],
                "sag_m": r2(clamp(dist * 0.015, 0.36, 0.96)),
            })

    return poles, overhead_wires


def build_fences_and_road_details(
    ml,
    dem,
    edge_index: FastEdgeIndex,
    sr_meta: list[dict],
    loop_meta: dict,
    branch_meta: dict,
    river_poly: list[list[float]],
    helpers: dict,
) -> tuple[list[dict], dict]:
    """Build compound perimeter fences (bxmd_fence, industrial_wall, residential_wall)
    and StreetDetailMesher road_details (lane_arrows, box_junctions, bay_markings, storm_grates)."""
    dist_poly_fn = helpers["dist_point_to_polygon_xz"]
    catmull_clear_fn = helpers["min_dist_to_any_edge_clearance_catmull"]
    edges = edge_index.edges

    fences: list[dict] = []

    def fence_polyline_safe(pts_xz: list[list[float]], min_clear: float = 2.0) -> bool:
        if len(pts_xz) < 2:
            return False
        for i in range(len(pts_xz) - 1):
            ax, az = pts_xz[i]
            bx, bz = pts_xz[i + 1]
            seg_len = math.hypot(bx - ax, bz - az)
            n_chk = max(2, int(math.ceil(seg_len / 4.0)))
            for k in range(n_chk + 1):
                u = k / float(n_chk)
                px = ax + (bx - ax) * u
                pz = az + (bz - az) * u
                c1, _, _ = edge_index.min_clearance(px, pz)
                c2, _ = catmull_clear_fn(px, pz, edges)
                if min(c1, c2) < min_clear - 0.02:
                    return False
                if dist_poly_fn(px, pz, river_poly) < 14.0:
                    return False
        return True

    def add_fence(
        kind: str,
        pts_xz: list[list[float]],
        height_m: float,
        collidable: bool = True,
        y_override: float | None = None,
        min_clear: float = 2.0,
    ) -> bool:
        rounded = [[r2(p[0]), r2(p[1])] for p in pts_xz]
        if not fence_polyline_safe(rounded, min_clear=min_clear):
            return False
        entry: dict = {
            "kind": kind,
            "points_xz": rounded,
            "height_m": r2(height_m),
            "collidable": bool(collidable),
        }
        if y_override is not None:
            entry["y_override"] = r2(y_override)
        fences.append(entry)
        return True

    # ---- (A) Full Perimeter bxmd_fence Wrapping Ben Xe Mien Dong Moi Compound ----
    # Opens cleanly ONLY at hero_bxmd_gate (|X| = +-10.5m outside guardhouses -> 21m fence gap / 15.2m portal!)
    f0 = branch_meta["apron_frame_0"]
    ay = branch_meta["apron_y"]
    gate_smp = branch_meta["bxmd_gate_sample"]

    def apron_pt(ds_a: float, lat_a: float) -> list[float]:
        return [
            f0["x"] + f0["tx"] * ds_a + f0["rx"] * lat_a,
            f0["z"] + f0["tz"] * ds_a + f0["rz"] * lat_a,
        ]

    # Exact gate outer flank connection anchors (|X| = +-10.65m along gate local X -> cleanly meets buttresses!)
    gate_left_flank = [
        gate_smp["x"] - gate_smp["rx"] * 10.65,
        gate_smp["z"] - gate_smp["rz"] * 10.65,
    ]
    gate_right_flank = [
        gate_smp["x"] + gate_smp["rx"] * 10.65,
        gate_smp["z"] + gate_smp["rz"] * 10.65,
    ]

    # Single continuous U-shaped bxmd_fence starting at gate LEFT buttress -> down West border (lat=+13.00m) ->
    # South border (s_ml=-31.5m, clear of 19m apron capsule!) -> behind terminal hall (lat=+70.5m) ->
    # North border (s_ml=132.0m) -> cleanly meeting gate RIGHT buttress!
    bxmd_perim_pts = [
        gate_left_flank,
        apron_pt(112.0, 13.00),
        apron_pt(60.0, 13.00),
        apron_pt(0.0, 13.00),
        apron_pt(-31.5, 13.00),
        apron_pt(-31.5, 42.0),
        apron_pt(-31.5, 70.5),
        apron_pt(48.0, 70.5),
        apron_pt(132.0, 70.5),
        apron_pt(132.0, 52.0),
        gate_right_flank,
    ]
    if not add_fence("bxmd_fence", bxmd_perim_pts, height_m=2.25, collidable=True, y_override=ay, min_clear=1.96):
        raise AssertionError("BXMD perimeter bxmd_fence violated road clearance invariant!")

    # ---- (B) Industrial Compound Walls Framing Gara Binh An, ICD Tan Van & Factory Yards ----
    # B1. Gara O To Binh An Compound Walls (East back wall + North/South wing returns framing garage yard!)
    gm = loop_meta["gara"]

    def gara_pt(d_along: float, lat_off_from_apron: float) -> list[float]:
        return [
            gm["x"] + gm["tx"] * d_along + gm["rx"] * lat_off_from_apron,
            gm["z"] + gm["tz"] * d_along + gm["rz"] * lat_off_from_apron,
        ]

    # East rear industrial wall behind Gara Binh An (+15.5m East of apron center, clear of 12m garage wall & 9m apron)
    add_fence(
        "industrial_wall",
        [
            gara_pt(-37.0, 12.0),
            gara_pt(-37.0, 16.5),
            gara_pt(0.0, 16.5),
            gara_pt(37.0, 16.5),
            gara_pt(37.0, 12.0),
        ],
        height_m=2.40,
        collidable=True,
        y_override=gm["y"],
        min_clear=2.2,
    )
    # West service divider wall between sr_loop_gara_collector_w & hero_vn_repair_garage (clear of apron & collector!)
    add_fence(
        "industrial_wall",
        [
            gara_pt(-14.0, -14.2),
            gara_pt(0.0, -14.2),
            gara_pt(14.0, -14.2),
        ],
        height_m=2.40,
        collidable=True,
        y_override=gm["y"],
        min_clear=2.2,
    )

    # B2. ICD Tan Van Container Yard & East Industrial Compound Walls (along Xa Lo Ha Noi East & Loop 2!)
    icd_ml_spans = [
        (3085.0, 3260.0, 14.8),
        (3290.0, 3530.0, 14.8),
        (760.0, 1080.0, -16.0),
        (1240.0, 1680.0, -16.0),
        (1740.0, 2120.0, -16.0),
    ]
    for s0_w, s1_w, lat_w in icd_ml_spans:
        w_pts: list[list[float]] = []
        n_w = max(2, int(round((s1_w - s0_w) / 35.0)))
        for k in range(n_w + 1):
            sv = s0_w + (s1_w - s0_w) * (k / float(n_w))
            fw = ml.sample(sv)
            w_pts.append([fw["x"] + fw["rx"] * lat_w, fw["z"] + fw["rz"] * lat_w])
        add_fence("industrial_wall", w_pts, height_m=2.40, collidable=True, min_clear=2.4)

    # B3. East Industrial Compound Walls along sr_loop_tanvan_icd_e (framing ICD yard & factories!)
    l2_cps = loop_meta["loop2_edge"]["control_points"]
    l2_len = helpers["sample_polyline_at_s"](l2_cps, 0.0)["total_length_m"]
    for d0_w, d1_w, l2_side in ((110.0, 240.0, -1), (290.0, 440.0, -1), (485.0, 625.0, -1), (130.0, 250.0, 1), (320.0, 460.0, 1)):
        if d1_w >= l2_len - 55.0:
            continue
        w_pts = []
        n_w = 5
        for k in range(n_w + 1):
            smp = helpers["sample_polyline_at_s"](l2_cps, d0_w + (d1_w - d0_w) * (k / float(n_w)))
            w_pts.append([smp["x"] + smp["rx"] * (l2_side * 9.0), smp["z"] + smp["rz"] * (l2_side * 9.0)])
        add_fence("industrial_wall", w_pts, height_m=2.40, collidable=True, min_clear=2.2)

    # ---- (C) Residential Compound Walls Framing Suburban Neighborhood Yards (Loop 1, Loop 3, Bien Hoa) ----
    l1_cps = loop_meta["loop1_edge"]["control_points"]
    l1_len = helpers["sample_polyline_at_s"](l1_cps, 0.0)["total_length_m"]
    for d0_r, d1_r, l1_side in ((105.0, 190.0, -1), (435.0, 520.0, -1), (110.0, 190.0, 1), (445.0, 525.0, 1)):
        if d1_r >= l1_len - 65.0:
            continue
        r_pts = []
        for k in range(5):
            smp = helpers["sample_polyline_at_s"](l1_cps, d0_r + (d1_r - d0_r) * (k / 4.0))
            r_pts.append([smp["x"] + smp["rx"] * (l1_side * 9.0), smp["z"] + smp["rz"] * (l1_side * 9.0)])
        add_fence("residential_wall", r_pts, height_m=1.85, collidable=True, min_clear=2.2)

    l3_cps = loop_meta["loop3_edge"]["control_points"]
    l3_len = helpers["sample_polyline_at_s"](l3_cps, 0.0)["total_length_m"]
    for d0_r, d1_r, l3_side in ((48.0, 118.0, 1), (145.0, 200.0, 1), (56.0, 115.0, -1)):
        if d1_r >= l3_len - 40.0:
            continue
        r_pts = []
        for k in range(4):
            smp = helpers["sample_polyline_at_s"](l3_cps, d0_r + (d1_r - d0_r) * (k / 3.0))
            r_pts.append([smp["x"] + smp["rx"] * (l3_side * 8.6), smp["z"] + smp["rz"] * (l3_side * 8.6)])
        add_fence("residential_wall", r_pts, height_m=1.85, collidable=True, min_clear=2.2)

    # ---- (D) Road Details (StreetDetailMesher.gd exact schema!) ----
    # D1. Lane Arrows (~18..22m ahead of every signalized intersection, both directions!)
    lane_arrows: list[dict] = []
    for s_jct, sr_side, _ in SIGNALIZED_INTERSECTIONS:
        # Northbound approach (driving +s on right half: lat = +2.9m inner, +7.2m outer)
        f_nb = ml.sample(s_jct - 24.0)
        nb_lanes = (
            [(2.9, "straight"), (7.2, "straight_right")]
            if sr_side > 0
            else [(2.9, "left"), (7.2, "straight")]
        )
        for lat_l, kind_l in nb_lanes:
            lane_arrows.append({
                "pos": [
                    r2(f_nb["x"] + f_nb["rx"] * lat_l),
                    r2(f_nb["y"]),
                    r2(f_nb["z"] + f_nb["rz"] * lat_l),
                ],
                "yaw_rad": r4(wrap_pi(f_nb["yaw"])),
                "kind": kind_l,
            })
        # Southbound approach (driving -s on left half: lat = -2.9m inner, -7.2m outer)
        f_sb = ml.sample(s_jct + 24.0)
        sb_yaw = wrap_pi(f_sb["yaw"] + math.pi)
        sb_lanes = (
            [(-2.9, "left"), (-7.2, "straight")]
            if sr_side > 0
            else [(-2.9, "straight"), (-7.2, "straight_right")]
        )
        for lat_l, kind_l in sb_lanes:
            lane_arrows.append({
                "pos": [
                    r2(f_sb["x"] + f_sb["rx"] * lat_l),
                    r2(f_sb["y"]),
                    r2(f_sb["z"] + f_sb["rz"] * lat_l),
                ],
                "yaw_rad": r4(sb_yaw),
                "kind": kind_l,
            })

    # D2. Yellow Hatched Box Junctions (vach mat vong vang across main intersection boxes!)
    box_junctions: list[dict] = []
    for s_box in (320.0, 560.0, 680.0, 1180.0, 2160.0, 2630.0, 3040.0, 4350.0):
        fb = ml.sample(s_box)
        box_w = 19.6 if float(fb["width_m"]) >= 21.0 else 17.6
        box_junctions.append({
            "pos": [r2(fb["x"]), r2(fb["y"]), r2(fb["z"])],
            "yaw_rad": r4(wrap_pi(fb["yaw"])),
            "w": r2(box_w),
            "l": 14.0,
        })

    # D3. Painted Herringbone Bus Bays (bxmd_moi_apron) & Repair Service Bay (gara_binh_an_apron)!
    #     For w > 7.0: StreetDetailMesher paints herringbone multi-bay stalls (width along rx, depth along fz).
    #     yaw = yaw_from_tangent(apron_rx, apron_rz) aims fz along +right and rx along -fwd (along apron!).
    bay_markings: list[dict] = []
    ap_bay_yaw = wrap_pi(yaw_from_tangent(f0["rx"], f0["rz"]))
    # Terminal-side boarding bays (CUA 1..CUA 8, lat=+46.8m, s_ml centered at 48.0m, 76m wide x 9.4m deep)
    tb_x, tb_z = apron_pt(48.0, 46.8)
    bay_markings.append({
        "pos": [r2(tb_x), r2(ay), r2(tb_z)],
        "yaw_rad": r4(ap_bay_yaw),
        "w": 76.0,
        "l": 9.4,
    })
    # Highway-side staging bays (lat=+21.0m, s_ml centered at 42.0m, 68m wide x 9.0m deep)
    hb_x, hb_z = apron_pt(42.0, 21.0)
    bay_markings.append({
        "pos": [r2(hb_x), r2(ay), r2(hb_z)],
        "yaw_rad": r4(wrap_pi(ap_bay_yaw + math.pi)),
        "w": 68.0,
        "l": 9.0,
    })
    # Gara O To Binh An single heavy-coach repair service bay (w <= 7.0 -> yellow stall + twin wheel rails!)
    bay_markings.append({
        "pos": list(gm["pos"]),
        "yaw_rad": r4(wrap_pi(gm["yaw_rad"])),
        "w": 5.4,
        "l": 16.5,
    })

    # D4. Roadside Storm Grates (~55m along urban curbs, skipping intersection mouths!)
    storm_grates: list[dict] = []
    sr_s_all = [(sr["s_m"], sr["side"]) for sr in sr_meta] + [(2480.0, -1), (loop_meta["bien_hoa_rejoin_s"], 1)]
    for s_lo, s_hi in ((55, 2715), (4225, 4460)):
        for s_g in range(s_lo, s_hi, 55):
            sf = float(s_g)
            fg = ml.sample(sf)
            hw = float(fg["width_m"]) * 0.5
            for side_g in (-1, 1):
                if any(abs(sf - js) < 18.0 and jside == side_g for js, jside in sr_s_all):
                    continue
                if side_g > 0 and (135.0 <= sf <= 220.0 or 1420.0 <= sf <= 1620.0):
                    continue
                lat_g = side_g * (hw - 0.42)
                storm_grates.append({
                    "pos": [
                        r2(fg["x"] + fg["rx"] * lat_g),
                        r2(fg["y"]),
                        r2(fg["z"] + fg["rz"] * lat_g),
                    ],
                    "yaw_rad": r4(wrap_pi(fg["yaw"])),
                })

    road_details = {
        "lane_arrows": lane_arrows,
        "box_junctions": box_junctions,
        "bay_markings": bay_markings,
        "storm_grates": storm_grates,
    }
    return fences, road_details


def build_ring2_ring3_city_blocks(
    ml,
    edge_index: FastEdgeIndex,
    river_poly: list[list[float]],
    all_heroes: list[dict],
    metro_viaduct: dict,
    ring1_buildings: list[dict],
    scout: dict,
    helpers: dict,
    rng: random.Random,
) -> list[dict]:
    """Generate 750..850 Ring 2 urban/industrial/container city_blocks + >= 24 Ring 3 highrise towers."""
    dist_poly_fn = helpers["dist_point_to_polygon_xz"]
    blocks: list[dict] = []
    block_hash = SpatialHash2D(cell_m=30.0)
    viaduct_xz = [[p[0], p[2]] for p in metro_viaduct.get("points_xyz", [])]

    r1_hash = SpatialHash2D(cell_m=28.0)
    for b in ring1_buildings:
        bw, bd = BUILDING_DIMS.get(b["asset"], (8.0, 10.0))
        r1_hash.add(b["pos"][0], b["pos"][2], 0.5 * math.hypot(bw, bd) + 1.0)

    hero_excls: list[tuple[float, float, float]] = []
    for h in all_heroes:
        asset = str(h.get("asset", ""))
        hx, _, hz = h["pos"]
        if asset == "hero_bxmd_moi_terminal":
            hero_excls.append((hx, hz, 54.0))
        elif asset == "hero_bxmd_gate":
            hero_excls.append((hx, hz, 24.0))
        elif asset == "hero_vn_repair_garage":
            hero_excls.append((hx, hz, 30.0))
        elif asset == "hero_vn_gas_station":
            hero_excls.append((hx, hz, 36.0))
        elif asset == "hero_metro_suoi_tien":
            hero_excls.append((hx, hz, 52.0))
        elif asset == "hero_pedestrian_overpass":
            hero_excls.append((hx, hz, 24.0))

    def is_block_valid(
        cx: float,
        cz: float,
        w: float,
        d: float,
        yaw: float,
        kind: str,
        allow_tight_pack: bool = False,
    ) -> bool:
        pts = obb_sample_points_xz(cx, cz, w, d, yaw, include_mids=False)
        _, d_ml_center, _ = edge_index.min_center_dist_by_filter(cx, cz, mainline_only=True)
        if d_ml_center < 26.0:
            return False
        c_br_center, _, _ = edge_index.min_center_dist_by_filter(cx, cz, mainline_only=False)
        req_br_c = 11.5 if allow_tight_pack else 16.0
        if c_br_center < req_br_c:
            return False

        for px, pz in pts:
            ec, _, ml_cd = edge_index.min_clearance(px, pz)
            req_ec = 5.5 if allow_tight_pack else 8.0
            if ec < req_ec or ml_cd < 19.0:
                return False
            if dist_poly_fn(px, pz, river_poly) < 14.0:
                return False
            if viaduct_xz and dist_point_to_polyline_xz(px, pz, viaduct_xz) < 13.0:
                return False

        for hx, hz, hr in hero_excls:
            if math.hypot(cx - hx, cz - hz) < hr + 0.35 * max(w, d):
                return False

        r_eff = (0.36 * math.hypot(w, d)) if allow_tight_pack else (0.44 * math.hypot(w, d))
        if kind != "highrise" and r1_hash.overlaps(cx, cz, r_eff, pad=2.0):
            return False
        if block_hash.overlaps(cx, cz, r_eff, pad=0.4 if allow_tight_pack else 1.5):
            return False
        return True

    def add_block(
        cx: float,
        cz: float,
        w: float,
        d: float,
        h: float,
        yaw: float,
        kind: str,
        roof_tint: int,
        s_m: float,
        allow_tight_pack: bool = False,
        force_highrise: bool = False,
    ) -> bool:
        if not force_highrise:
            if not is_block_valid(cx, cz, w, d, yaw, kind, allow_tight_pack=allow_tight_pack):
                return False
        else:
            if dist_poly_fn(cx, cz, river_poly) < 18.0:
                return False
            ec, _, ml_cd = edge_index.min_clearance(cx, cz)
            if ec < 22.0 or ml_cd < 40.0:
                return False

        blocks.append({
            "x": r2(cx),
            "z": r2(cz),
            "w": r2(w),
            "d": r2(d),
            "h": r2(h),
            "yaw_rad": r4(wrap_pi(yaw)),
            "kind": kind,
            "roof_tint": int(roof_tint),
            "s_m": r2(clamp(s_m, 0.0, ml.total_len)),
        })
        r_reg = (0.34 * math.hypot(w, d)) if allow_tight_pack else (0.42 * math.hypot(w, d))
        block_hash.add(cx, cz, r_reg)
        return True

    # 1. Ingest ALL 16 real OSM highrise towers
    osm_highrises = [b for b in scout.get("buildings", []) if b.get("kind") == "highrise"]
    for idx_h, hb in enumerate(osm_highrises):
        hx = float(hb["x"])
        hz = float(hb["z"])
        hw = clamp(float(hb.get("w", 40.0)), 18.0, 88.0)
        hd = clamp(float(hb.get("d", 22.0)), 14.0, 44.0)
        hh = clamp(float(hb.get("h", 32.0)), 22.0, 42.0)
        hyaw = float(hb.get("yaw_rad", 0.0))
        hs = float(hb.get("s_m", 0.0))
        add_block(hx, hz, hw, hd, hh, hyaw, "highrise", idx_h % 4, hs, force_highrise=True)

    # 2. Add 8 TP. Bien Hoa East-Bank Skyline Apartment Towers
    bien_hoa_towers = [
        (4290.0, -175.0, 38.0, 20.0, 32.0, 0),
        (4370.0, -235.0, 44.0, 22.0, 38.0, 1),
        (4470.0, -185.0, 36.0, 20.0, 34.0, 2),
        (4530.0, -295.0, 48.0, 24.0, 44.0, 3),
        (4340.0, 245.0, 42.0, 22.0, 36.0, 1),
        (4430.0, 205.0, 36.0, 20.0, 30.0, 0),
        (4500.0, 270.0, 46.0, 22.0, 42.0, 2),
        (4540.0, 195.0, 34.0, 19.0, 28.0, 3),
    ]
    for ts, tlat, tw, td, th, ttint in bien_hoa_towers:
        ft = ml.sample(ts)
        tx = ft["x"] + ft["rx"] * tlat
        tz = ft["z"] + ft["rz"] * tlat
        add_block(tx, tz, tw, td, th, ft["yaw"], "highrise", ttint, ts, force_highrise=True)

    # 3. Ingest valid real OSM residential / industrial / commercial buildings
    osm_non_hr = [b for b in scout.get("buildings", []) if b.get("kind") != "highrise"]
    for idx_b, ob in enumerate(osm_non_hr):
        ox = float(ob["x"])
        oz = float(ob["z"])
        olat = float(ob.get("lat_m", 0.0))
        os_m = float(ob.get("s_m", 0.0))
        if abs(olat) > 340.0:
            continue
        if 760.0 <= os_m <= 1950.0 and olat > 25.0:
            continue
        okind = str(ob.get("kind", "residential")).lower()
        if okind not in ("residential", "industrial", "commercial"):
            okind = "residential"
        ow = clamp(float(ob.get("w", 14.0)), 6.0, 68.0)
        od = clamp(float(ob.get("d", 10.0)), 6.0, 48.0)
        oh = clamp(float(ob.get("h", 9.0)), 5.5, 17.0)
        oyaw = float(ob.get("yaw_rad", 0.0))
        add_block(ox, oz, ow, od, oh, oyaw, okind, idx_b % 4, os_m)

    # 4. Z3 Cang Can ICD Tan Van Container Yard (~108 stacks + port warehouses, clear of Loop 2!)
    icd_cont_count = 0
    for s_row in range(2880, 3655, 20):
        fi = ml.sample(float(s_row))
        if s_row in (2940, 3100, 3260, 3420, 3560):
            for lat_wh in (58.0, 198.0):
                wx = fi["x"] + fi["rx"] * lat_wh
                wz = fi["z"] + fi["rz"] * lat_wh
                add_block(wx, wz, 38.0, 20.0, round(rng.uniform(9.0, 11.8), 1), fi["yaw"], "industrial", rng.randrange(2), float(s_row))
        for lane_i, lat_c in enumerate((76.0, 85.0, 94.0, 106.0, 115.0, 124.0, 134.0, 144.0, 154.0)):
            if icd_cont_count >= 108:
                break
            if (s_row // 20 + lane_i) % 3 == 2:
                continue
            cx = fi["x"] + fi["rx"] * lat_c
            cz = fi["z"] + fi["rz"] * lat_c
            h_cont = 7.9 if rng.random() < 0.58 else 5.3
            if add_block(cx, cz, 12.2, 2.5, h_cont, fi["yaw"] + math.pi * 0.5, "container", rng.randrange(5), float(s_row), allow_tight_pack=True):
                icd_cont_count += 1

    # 5. Z4 Cang Dong Nai East-Bank Container Yard (~56 stacks + port warehouses)
    cdn_cont_count = 0
    for s_row in range(4155, 4326, 17):
        fc = ml.sample(float(s_row))
        if s_row in (4189, 4240, 4291):
            for lat_wh in (56.0, 202.0):
                wx = fc["x"] + fc["rx"] * lat_wh
                wz = fc["z"] + fc["rz"] * lat_wh
                add_block(wx, wz, 36.0, 19.0, round(rng.uniform(9.2, 12.0), 1), fc["yaw"], "industrial", rng.randrange(2), float(s_row))
        for lane_i, lat_c in enumerate((82.0, 90.0, 98.0, 112.0, 120.0, 128.0, 142.0, 150.0, 162.0, 172.0)):
            if cdn_cont_count >= 58:
                break
            cx = fc["x"] + fc["rx"] * lat_c
            cz = fc["z"] + fc["rz"] * lat_c
            h_cont = 7.9 if rng.random() < 0.55 else 5.3
            if add_block(cx, cz, 12.2, 2.5, h_cont, fc["yaw"] + math.pi * 0.5, "container", rng.randrange(5), float(s_row), allow_tight_pack=True):
                cdn_cont_count += 1

    # 6. Satellite-Validated Dense District Fill (targeting total 760..835 blocks)
    def fill_grid(
        s_start: float,
        s_end: float,
        s_step: float,
        lat_rows: list[float],
        kind_weights: list[tuple[str, float]],
        max_add: int,
    ) -> int:
        added = 0
        s_cur = s_start
        while s_cur <= s_end and added < max_add:
            if len(blocks) >= 835:
                break
            f = ml.sample(clamp(s_cur, 0.0, ml.total_len))
            extra_s = s_cur - clamp(s_cur, 0.0, ml.total_len)
            base_x = f["x"] + f["tx"] * extra_s
            base_z = f["z"] + f["tz"] * extra_s
            for lat in lat_rows:
                if added >= max_add or len(blocks) >= 835:
                    break
                lat_j = lat + rng.uniform(-3.0, 3.0)
                s_j = rng.uniform(-4.0, 4.0)
                cx = base_x + f["tx"] * s_j + f["rx"] * lat_j
                cz = base_z + f["tz"] * s_j + f["rz"] * lat_j
                roll = rng.random()
                acc = 0.0
                kind = kind_weights[-1][0]
                for kname, kw in kind_weights:
                    acc += kw
                    if roll <= acc:
                        kind = kname
                        break
                if kind == "industrial":
                    w = rng.uniform(22.0, 36.0)
                    d = rng.uniform(14.0, 22.0)
                    h = rng.uniform(7.8, 12.2)
                elif kind == "commercial":
                    w = rng.uniform(14.0, 22.0)
                    d = rng.uniform(11.0, 16.0)
                    h = rng.uniform(10.5, 16.5)
                elif kind == "container":
                    w, d, h = 12.2, 2.5, (7.9 if rng.random() < 0.5 else 5.3)
                else:
                    w = rng.uniform(11.0, 19.0)
                    d = rng.uniform(9.5, 14.5)
                    h = rng.uniform(7.5, 14.5)
                if add_block(cx, cz, w, d, h, f["yaw"], kind, rng.randrange(5 if kind == "container" else 4), s_cur):
                    added += 1
            s_cur += s_step
        return added

    fill_grid(-30.0, 660.0, 28.0, [-44.0, -76.0, -112.0, -152.0], [("residential", 0.72), ("commercial", 0.28)], 95)
    fill_grid(690.0, 2180.0, 42.0, [-46.0, -88.0, -138.0, -206.0], [("industrial", 0.50), ("residential", 0.30), ("commercial", 0.12), ("container", 0.08)], 125)
    fill_grid(440.0, 645.0, 34.0, [48.0, 84.0, 122.0], [("residential", 0.75), ("commercial", 0.25)], 20)
    fill_grid(2000.0, 2200.0, 34.0, [46.0, 82.0, 120.0], [("residential", 0.78), ("commercial", 0.22)], 18)
    fill_grid(2210.0, 3620.0, 40.0, [-46.0, -82.0, -124.0, -168.0], [("residential", 0.60), ("commercial", 0.20), ("industrial", 0.20)], 115)
    fill_grid(2210.0, 2885.0, 36.0, [46.0, 80.0, 118.0, 205.0], [("residential", 0.68), ("commercial", 0.20), ("industrial", 0.12)], 70)
    fill_grid(4215.0, 4635.0, 26.0, [-44.0, -76.0, -110.0, -148.0, -190.0], [("residential", 0.62), ("commercial", 0.24), ("industrial", 0.14)], 80)
    fill_grid(4345.0, 4635.0, 26.0, [44.0, 76.0, 172.0, 210.0], [("residential", 0.68), ("commercial", 0.24), ("industrial", 0.08)], 70)

    return blocks


def build_treeline_curtains(ml, edge_index: FastEdgeIndex, river_poly: list[list[float]], helpers: dict) -> list[dict]:
    """Build 14..16 continuous tropical treeline curtain ribbons wrapping park, riverbanks, and horizons."""
    dist_poly_fn = helpers["dist_point_to_polygon_xz"]
    curtains: list[dict] = []

    def sample_corridor_ribbon(s0: float, s1: float, lat_m: float, step_m: float, height_m: float, biome: str) -> None:
        pts: list[list[float]] = []
        n = max(2, int(round((s1 - s0) / step_m)))
        for i in range(n + 1):
            s_val = s0 + (s1 - s0) * (i / float(n))
            s_clamped = clamp(s_val, 0.0, ml.total_len)
            extra = s_val - s_clamped
            f = ml.sample(s_clamped)
            px = f["x"] + f["tx"] * extra + f["rx"] * lat_m
            pz = f["z"] + f["tz"] * extra + f["rz"] * lat_m
            ec, _, ml_cd = edge_index.min_clearance(px, pz)
            if ec < 10.0 or ml_cd < 24.0:
                continue
            if dist_poly_fn(px, pz, river_poly) < 14.0:
                continue
            pts.append([r2(px), r2(pz)])
        if len(pts) >= 2:
            curtains.append({
                "points_xz": pts,
                "height_m": r2(height_m),
                "biome": biome,
                "s_m": r2(clamp(0.5 * (s0 + s1), 0.0, ml.total_len)),
            })

    def sample_bank_ribbon(s_start_guess: float, dir_s: int, lat0: float, lat1: float, step_lat: float, height_m: float) -> None:
        pts: list[list[float]] = []
        n = max(3, int(round(abs(lat1 - lat0) / step_lat)))
        for i in range(n + 1):
            lat_val = lat0 + (lat1 - lat0) * (i / float(n))
            s_probe = s_start_guess
            placed_pt = None
            for _ in range(28):
                f = ml.sample(clamp(s_probe, 0.0, ml.total_len))
                px = f["x"] + f["rx"] * lat_val
                pz = f["z"] + f["rz"] * lat_val
                d_riv = dist_poly_fn(px, pz, river_poly)
                ec, _, ml_cd = edge_index.min_clearance(px, pz)
                if d_riv >= 18.0 and ec >= 12.0 and ml_cd >= 26.0:
                    placed_pt = [r2(px), r2(pz)]
                    break
                s_probe += dir_s * 12.0
            if placed_pt is not None:
                pts.append(placed_pt)
        if len(pts) >= 2:
            curtains.append({
                "points_xz": pts,
                "height_m": r2(height_m),
                "biome": "riverside",
                "s_m": r2(clamp(s_start_guess, 0.0, ml.total_len)),
            })

    # 1-4. Cong vien Lich su - Van hoa Dan toc dense multi-tier emerald forest hill
    sample_corridor_ribbon(745.0, 1410.0, 29.0, 75.0, 14.5, "lowland")
    sample_corridor_ribbon(1645.0, 2115.0, 29.0, 75.0, 15.0, "lowland")
    sample_corridor_ribbon(710.0, 2240.0, 76.0, 110.0, 17.5, "lowland")
    sample_corridor_ribbon(740.0, 2220.0, 148.0, 130.0, 18.0, "lowland")

    # 5-9. West, Loop 1 outer & BXMD/ICD East horizon framing curtains
    sample_corridor_ribbon(40.0, 620.0, 175.0, 95.0, 14.0, "lowland")
    sample_corridor_ribbon(-40.0, 860.0, -245.0, 110.0, 14.5, "lowland")
    sample_corridor_ribbon(880.0, 2220.0, -250.0, 130.0, 15.0, "lowland")
    sample_corridor_ribbon(2240.0, 3600.0, -240.0, 130.0, 14.5, "lowland")
    sample_corridor_ribbon(2240.0, 3550.0, 245.0, 125.0, 14.5, "lowland")

    # 10-13. Song Dong Nai riverside palm & forest curtains on BOTH West & East banks
    sample_bank_ribbon(3715.0, -1, -34.0, -275.0, 40.0, 13.5)
    sample_bank_ribbon(3715.0, -1, 34.0, 275.0, 40.0, 13.0)
    sample_bank_ribbon(4170.0, 1, -34.0, -265.0, 40.0, 14.0)
    sample_bank_ribbon(4160.0, 1, 34.0, 265.0, 40.0, 13.5)

    # 14-15. TP. Bien Hoa far West & East horizon framing curtains
    sample_corridor_ribbon(4220.0, 4660.0, -275.0, 90.0, 15.0, "lowland")
    sample_corridor_ribbon(4220.0, 4660.0, 275.0, 90.0, 15.0, "lowland")

    return curtains


def build_landuse_zones(ml, river_poly: list[list[float]], scout: dict, helpers: dict) -> list[dict]:
    """Export ~30 clean corridor landuse polygons ('urban', 'industrial', 'green') for DemTerrainMesher."""
    rdp_fn = helpers["rdp_polyline"]
    zones: list[dict] = []

    def corridor_quad(s0: float, s1: float, lat0: float, lat1: float, kind: str) -> None:
        pts: list[list[float]] = []
        steps = max(3, int(round((s1 - s0) / 220.0)))
        for i in range(steps + 1):
            sv = s0 + (s1 - s0) * (i / float(steps))
            sc = clamp(sv, 0.0, ml.total_len)
            ex = sv - sc
            f = ml.sample(sc)
            pts.append([r2(f["x"] + f["tx"] * ex + f["rx"] * lat0), r2(f["z"] + f["tz"] * ex + f["rz"] * lat0)])
        for i in range(steps, -1, -1):
            sv = s0 + (s1 - s0) * (i / float(steps))
            sc = clamp(sv, 0.0, ml.total_len)
            ex = sv - sc
            f = ml.sample(sc)
            pts.append([r2(f["x"] + f["tx"] * ex + f["rx"] * lat1), r2(f["z"] + f["tz"] * ex + f["rz"] * lat1)])
        zones.append({"kind": kind, "polygon_xz": pts})

    corridor_quad(-50.0, 680.0, -240.0, -12.0, "urban")
    corridor_quad(-40.0, 360.0, 12.0, 125.0, "urban")
    corridor_quad(360.0, 680.0, 12.0, 170.0, "urban")
    corridor_quad(680.0, 2200.0, -250.0, -12.0, "industrial")
    corridor_quad(680.0, 2180.0, 14.0, 320.0, "green")
    corridor_quad(1415.0, 1625.0, 12.0, 62.0, "urban")
    corridor_quad(2180.0, 3640.0, -240.0, -12.0, "urban")
    corridor_quad(2180.0, 2900.0, 12.0, 210.0, "urban")
    corridor_quad(2900.0, 3680.0, 14.0, 250.0, "industrial")
    corridor_quad(3650.0, 3760.0, -280.0, 280.0, "green")
    corridor_quad(4120.0, 4215.0, -280.0, 280.0, "green")
    corridor_quad(4170.0, 4350.0, 16.0, 240.0, "industrial")
    corridor_quad(4210.0, 4680.0, -280.0, -12.0, "urban")
    corridor_quad(4340.0, 4680.0, 12.0, 280.0, "urban")

    osm_candidates = []
    for lu in scout.get("landuse_zones", []):
        grp = str(lu.get("group", "")).lower()
        if grp not in ("urban", "industrial", "green"):
            continue
        if abs(float(lu.get("lat_m", 999.0))) > 360.0:
            continue
        poly = lu.get("polygon_xz", [])
        if len(poly) < 4:
            continue
        xs = [float(p[0]) for p in poly]
        zs = [float(p[1]) for p in poly]
        area = (max(xs) - min(xs)) * (max(zs) - min(zs))
        if area < 15000.0:
            continue
        osm_candidates.append((area, grp, poly))

    osm_candidates.sort(key=lambda t: t[0], reverse=True)
    added_osm = 0
    for _, grp, poly in osm_candidates:
        if added_osm >= 16:
            break
        raw = [[float(p[0]), float(p[1])] for p in poly]
        if len(raw) > 2 and math.hypot(raw[0][0] - raw[-1][0], raw[0][1] - raw[-1][1]) < 1.0:
            raw = raw[:-1]
        simp = rdp_fn(raw, 8.0)
        if len(simp) > 14:
            simp = rdp_fn(raw, 18.0)
        if len(simp) < 3 or len(simp) > 16:
            continue
        rounded = [[r2(p[0]), r2(p[1])] for p in simp]
        zones.append({"kind": grp, "polygon_xz": rounded})
        added_osm += 1

    return zones


def build_living_city_layers(
    ml,
    dem,
    road_graph: dict,
    branch_meta: dict,
    river_poly: list[list[float]],
    base_heroes: list[dict],
    helpers: dict,
    rng: random.Random,
) -> dict:
    """Master entry point invoked by build_seg01_data.py to construct all Rev 3 Living City layers."""
    scout = load_scouting_data()

    # 1. Build 8 OSM side-roads + 3 connected collector loops + Gara Binh An drive-through apron
    sr_nodes, sr_edges, sr_barriers, sr_meta, loop_meta = build_side_road_edges(ml, dem, river_poly, helpers)
    road_graph["nodes"] = list(road_graph["nodes"]) + sr_nodes
    road_graph["edges"] = list(road_graph["edges"]) + sr_edges
    all_edges = road_graph["edges"]
    edge_index = FastEdgeIndex(all_edges)

    # 2. Hero Repair Garage, Hero Metro Station, 2 Pedestrian Overpasses & Real OSM Metro Line 1 Viaduct
    city_heroes, metro_viaduct = build_metro_and_overpasses(ml, dem, edge_index, scout, loop_meta)
    all_heroes = list(base_heroes) + city_heroes

    # 3. Ring 1 High-Diversity Architecture (all 11 building GLBs + tint_rgb)
    buildings = build_ring1_frontages(
        ml, dem, edge_index, sr_meta, loop_meta, river_poly, all_heroes, metro_viaduct, helpers, rng
    )

    # 4. Ring 1 Street Life (crosswalks, median_breaks, countdown traffic lights, sidewalk_life, coaches, etc.)
    crosswalks, median_breaks, street_props, median_planters = build_ring1_street_life(
        ml, dem, edge_index, sr_meta, loop_meta, river_poly, all_heroes, buildings, branch_meta, scout, helpers, rng
    )

    # 5. Continuous VN Utility Poles (~44m) & Overhead Power/Telecom Wire Bundles (~110..150 spans)
    utility_poles, overhead_wires = build_utility_poles_and_overhead_wires(
        ml, edge_index, sr_meta, loop_meta, river_poly, street_props, all_heroes, helpers
    )

    # 6. Compound Perimeter Fences & Intersection Road Details
    fences, road_details = build_fences_and_road_details(
        ml, dem, edge_index, sr_meta, loop_meta, branch_meta, river_poly, helpers
    )

    # 7. Ring 2 + Ring 3 Baked City Blocks (750..850 incl. >= 24 Highrises & >= 140 Containers)
    city_blocks = build_ring2_ring3_city_blocks(
        ml, edge_index, river_poly, all_heroes, metro_viaduct, buildings, scout, helpers, rng
    )

    # 8. Ring 3 Continuous Treeline Curtains (14..16 ribbons)
    treeline_curtains = build_treeline_curtains(ml, edge_index, river_poly, helpers)

    # 9. Corridor Landuse Zones (~30 polygons)
    landuse_zones = build_landuse_zones(ml, river_poly, scout, helpers)

    return {
        "heroes": all_heroes,
        "buildings": buildings,
        "street_props": sr_barriers + street_props + utility_poles,
        "crosswalks": crosswalks,
        "median_breaks": median_breaks,
        "median_planters": median_planters,
        "overhead_wires": overhead_wires,
        "fences": fences,
        "road_details": road_details,
        "metro_viaduct": metro_viaduct,
        "city_blocks": city_blocks,
        "treeline_curtains": treeline_curtains,
        "landuse_zones": landuse_zones,
        "side_road_edges": sr_edges,
        "sr_meta": sr_meta,
        "loop_meta": loop_meta,
    }


def audit_living_city_layers(
    sector: dict,
    river_poly: list[list[float]],
    branch_meta: dict,
    helpers: dict,
) -> dict:
    """Comprehensive Rev 3 geometric, connectivity, street-detail & content audit."""
    edges = sector["road_graph"]["edges"]
    edges_by_id = {e["id"]: e for e in edges}
    main_and_sr_edges = [e for e in edges if e.get("is_mainline") or e.get("profile") == "side_road"]
    edge_index = FastEdgeIndex(edges)
    dist_poly_fn = helpers["dist_point_to_polygon_xz"]
    nearest_edge_fn = helpers["nearest_point_on_edges_xz"]
    catmull_clear_fn = helpers["min_dist_to_any_edge_clearance_catmull"]

    # 1. Verify connected side-road loop network + exact endpoint stitches + min_R
    req_loop_specs = [
        ("sr_loop_gara_collector_w", 22.0, "sr_kdc710_w", "sr_binh_an_ind_w"),
        ("sr_loop_tanvan_icd_e", 24.0, "sr_binh_thang_e", "sr_tan_van_icd_e"),
        ("sr_loop_bien_hoa_e", 20.0, "sr_bien_hoa_e", None),
    ]
    loop_min_r: dict[str, float] = {}
    for lid, req_r, start_sr, end_sr in req_loop_specs:
        if lid not in edges_by_id:
            raise AssertionError(f"Missing required connected loop edge '{lid}'!")
        lcps = edges_by_id[lid]["control_points"]
        mr = compute_min_radius_xz(lcps)
        loop_min_r[lid] = mr
        if mr < req_r:
            raise AssertionError(f"Loop edge '{lid}' min_R={mr:.2f}m < {req_r:.1f}m!")
        p0 = lcps[0][:3]
        ps = edges_by_id[start_sr]["control_points"][-1][:3]
        if math.sqrt(sum((p0[k] - ps[k]) ** 2 for k in range(3))) > 0.02:
            raise AssertionError(f"Loop '{lid}' start does not stitch seamlessly to '{start_sr}'!")
        if end_sr is not None:
            p1 = lcps[-1][:3]
            pe = edges_by_id[end_sr]["control_points"][-1][:3]
            if math.sqrt(sum((p1[k] - pe[k]) ** 2 for k in range(3))) > 0.02:
                raise AssertionError(f"Loop '{lid}' end does not stitch seamlessly to '{end_sr}'!")

    for req_g in ("gara_binh_an_entry_ramp", "gara_binh_an_apron", "gara_binh_an_exit_ramp"):
        if req_g not in edges_by_id:
            raise AssertionError(f"Missing required Gara Binh An edge '{req_g}'!")

    sr_edges = [e for e in edges if e.get("profile") == "side_road"]
    if len(sr_edges) != 11:
        raise AssertionError(f"Expected 11 side_road edges (8 OSM arms + 3 loops), found {len(sr_edges)}")

    # 2. Verify barrier discipline: exact 3 barriers on each of the 3 outer stubs, 0 on connected loops!
    barriers = [p for p in sector["props"] if p["asset"] == "prop_vn_roadwork_barrier"]
    stub_barrier_counts = Counter(p.get("stub_edge_id", "") for p in barriers if p.get("stub_edge_id"))
    for sid in CLOSED_STUB_IDS:
        if stub_barrier_counts[sid] != 3:
            raise AssertionError(f"Closed outer stub '{sid}' has {stub_barrier_counts[sid]} barriers (expected 3)!")
    open_loop_edge_ids = set(OPEN_LOOP_ARM_IDS) | {
        "sr_loop_gara_collector_w",
        "sr_loop_tanvan_icd_e",
        "sr_loop_bien_hoa_e",
        "gara_binh_an_entry_ramp",
        "gara_binh_an_apron",
        "gara_binh_an_exit_ramp",
    }
    open_loop_idx = FastEdgeIndex([edges_by_id[eid] for eid in open_loop_edge_ids])
    for bp in barriers:
        c_open, hit_open, _ = open_loop_idx.min_clearance(bp["pos"][0], bp["pos"][2])
        if c_open < 3.0:
            raise AssertionError(f"Roadwork barrier encroaches open loop edge '{hit_open}': clear={c_open:.2f}m!")

    # 3. Verify Ring 1 Building Diversity (ALL 11 kits), tint_rgb, 100% road facing & 0 encroachments
    b_counts = Counter(b["asset"] for b in sector["buildings"])
    missing_kits = [k for k in ALL_BUILDING_ASSETS if b_counts[k] == 0]
    if missing_kits:
        raise AssertionError(f"Missing Ring 1 building kit(s): {missing_kits}")
    rows_total = sum(b_counts[r] for r in ROW_ASSETS)
    if not (45 <= rows_total <= 75):
        raise AssertionError(f"Shophouse rows a/b/c count {rows_total} outside 45..75!")
    if not (10 <= b_counts["kit_vn_factory_compound"] <= 14):
        raise AssertionError(f"kit_vn_factory_compound count {b_counts['kit_vn_factory_compound']} outside 10..14!")
    if not (8 <= b_counts["kit_vn_apartment_midrise"] <= 12):
        raise AssertionError(f"kit_vn_apartment_midrise count {b_counts['kit_vn_apartment_midrise']} outside 8..12!")
    if b_counts["kit_vn_corner_building"] < 7:
        raise AssertionError(f"kit_vn_corner_building count {b_counts['kit_vn_corner_building']} < 7!")

    min_row_dot = 1.0
    min_bldg_dot = 1.0
    for idx_b, b in enumerate(sector["buildings"]):
        bx, _, bz = b["pos"]
        yaw_r = float(b["yaw_rad"])
        sc_xz = float(b["scale"][0])
        is_row = b["asset"] in ROW_ASSETS
        w_base, d_base = BUILDING_DIMS[b["asset"]]
        for px, pz in obb_sample_points_xz(bx, bz, w_base * sc_xz, d_base * sc_xz, yaw_r, include_mids=True):
            ec, eid, _ = edge_index.min_clearance(px, pz)
            if ec < 1.5:
                raise AssertionError(f"Building #{idx_b} ({b['asset']}) corner encroaches edge '{eid}': clear={ec:.2f}m")
            if dist_poly_fn(px, pz, river_poly) < 15.0:
                raise AssertionError(f"Building #{idx_b} ({b['asset']}) encroaches Song Dong Nai river!")
        if "tint_rgb" not in b or len(b["tint_rgb"]) != 3:
            raise AssertionError(f"Building #{idx_b} ({b['asset']}) missing tint_rgb!")
        rx_pt, rz_pt, _ = nearest_edge_fn(bx, bz, main_and_sr_edges)
        to_road = normalize2(rx_pt - bx, rz_pt - bz)
        bldg_plus_z = (math.sin(yaw_r), math.cos(yaw_r))
        dot_val = bldg_plus_z[0] * to_road[0] + bldg_plus_z[1] * to_road[1]
        min_bldg_dot = min(min_bldg_dot, dot_val)
        if is_row:
            min_row_dot = min(min_row_dot, dot_val)
            if dot_val < 0.90:
                raise AssertionError(f"Shophouse row #{idx_b} ({b['asset']}) facing dot={dot_val:.4f} < 0.90!")
        elif dot_val < 0.85:
            raise AssertionError(f"Building #{idx_b} ({b['asset']}) facing dot={dot_val:.4f} < 0.85!")

    # 4. Verify Hero Placements: hero_bxmd_gate, hero_vn_repair_garage, hero_metro_suoi_tien, overpasses
    heroes_by_asset: dict[str, list[dict]] = {}
    for h in sector["hero_placements"]:
        heroes_by_asset.setdefault(h["asset"], []).append(h)

    # 4a. hero_bxmd_gate astride bxmd_moi_exit_ramp (guardhouses |X| >= 7.6m clear of all road pavement!)
    if not heroes_by_asset.get("hero_bxmd_gate"):
        raise AssertionError("Missing hero_bxmd_gate in hero_placements!")
    gate_h = heroes_by_asset["hero_bxmd_gate"][0]
    gx, _, gz = gate_h["pos"]
    gyaw = float(gate_h["yaw_rad"])
    grx, grz = math.cos(gyaw), -math.sin(gyaw)
    gtz_x, gtz_z = math.sin(gyaw), math.cos(gyaw)
    min_gate_guard_clear = 1e9
    for sx in (-10.2, -8.9, -7.6, 7.6, 8.9, 10.2):
        for sz in (-2.2, 0.0, 2.2):
            px = gx + grx * sx + gtz_x * sz
            pz = gz + grz * sx + gtz_z * sz
            ec_all, eid_all, _ = edge_index.min_clearance(px, pz)
            min_gate_guard_clear = min(min_gate_guard_clear, ec_all)
            if ec_all < 1.0:
                raise AssertionError(f"hero_bxmd_gate guardhouse encroaches '{eid_all}': clear={ec_all:.2f}m!")

    # 4b. hero_vn_repair_garage dead-centered on gara_binh_an_apron (side walls |X|>=5.0m clear of drive path!)
    if not heroes_by_asset.get("hero_vn_repair_garage"):
        raise AssertionError("Missing hero_vn_repair_garage in hero_placements!")
    gara_h = heroes_by_asset["hero_vn_repair_garage"][0]
    rgx, _, rgz = gara_h["pos"]
    rgyaw = float(gara_h["yaw_rad"])
    rgrx, rgrz = math.cos(rgyaw), -math.sin(rgyaw)
    rgtz_x, rgtz_z = math.sin(rgyaw), math.cos(rgyaw)
    non_gara_edges = [e for e in edges if e["id"] != "gara_binh_an_apron"]
    non_gara_idx = FastEdgeIndex(non_gara_edges)
    for sx in (-11.8, -5.0, 5.0, 11.8):
        for sz in (-9.3, 0.0, 9.3):
            px = rgx + rgrx * sx + rgtz_x * sz
            pz = rgz + rgrz * sx + rgtz_z * sz
            ec_ng, eid_ng, _ = non_gara_idx.min_clearance(px, pz)
            if ec_ng < 2.0:
                raise AssertionError(f"hero_vn_repair_garage side wall encroaches '{eid_ng}': clear={ec_ng:.2f}m!")
    # Verify central bay aligns with gara_binh_an_apron center
    ap_mid = helpers["sample_polyline_at_s"](edges_by_id["gara_binh_an_apron"]["control_points"], 26.0)
    if math.hypot(rgx - ap_mid["x"], rgz - ap_mid["z"]) > 0.25:
        raise AssertionError("hero_vn_repair_garage is not dead-centered on gara_binh_an_apron!")

    # 4c. hero_metro_suoi_tien & overpasses
    metro_hero = heroes_by_asset.get("hero_metro_suoi_tien", [None])[0]
    if metro_hero is None:
        raise AssertionError("Missing hero_metro_suoi_tien!")
    mx, _, mz = metro_hero["pos"]
    myaw = float(metro_hero["yaw_rad"])
    ml_edges = [e for e in edges if e["id"] == "ml_urban_4lane"]
    bx_edges = [e for e in edges if e["id"] in ("bxmd_moi_apron", "bxmd_moi_exit_ramp")]
    _, _, metro_ml_center = FastEdgeIndex(ml_edges).min_clearance(mx, mz)
    if metro_ml_center < 22.0:
        raise AssertionError(f"hero_metro_suoi_tien center dist to ml_urban_4lane is {metro_ml_center:.1f}m (< 22m)")
    metro_bx_clear = 1e9
    for px, pz in obb_sample_points_xz(mx, mz, 19.0, 88.0, myaw, include_mids=True):
        c_bx, _, _ = FastEdgeIndex(bx_edges).min_clearance(px, pz)
        metro_bx_clear = min(metro_bx_clear, c_bx)
        c_all, eid_all, _ = edge_index.min_clearance(px, pz)
        if c_all < 10.0:
            raise AssertionError(f"hero_metro_suoi_tien encroaches '{eid_all}': clear={c_all:.1f}m")
    if metro_bx_clear < 18.0:
        raise AssertionError(f"hero_metro_suoi_tien clearance to BXMD apron/ramp is {metro_bx_clear:.1f}m (< 18m)")

    if len(heroes_by_asset.get("hero_pedestrian_overpass", [])) != 2:
        raise AssertionError("Expected 2 hero_pedestrian_overpass!")

    # 5. Verify Metro Viaduct clearances
    mv_pts = sector.get("metro_viaduct", {}).get("points_xyz", [])
    min_viaduct_clear = 1e9
    for i in range(len(mv_pts) - 1):
        ax, az = mv_pts[i][0], mv_pts[i][2]
        bx, bz = mv_pts[i + 1][0], mv_pts[i + 1][2]
        for u in (0.0, 0.5, 1.0):
            ec, eid, _ = edge_index.min_clearance(ax + (bx - ax) * u, az + (bz - az) * u)
            min_viaduct_clear = min(min_viaduct_clear, ec)
            if ec < 12.0:
                raise AssertionError(f"metro_viaduct encroaches '{eid}': clear={ec:.1f}m")

    # 6. Verify Parked Coaches (6..8) >= 18m from bxmd_moi spawn & exit ramp
    ap_sp = branch_meta["apron_spawn"]
    ramp_idx = FastEdgeIndex([edges_by_id["bxmd_moi_exit_ramp"]])
    ml_idx = FastEdgeIndex(ml_edges)
    coaches = [p for p in sector["props"] if p["asset"] == "prop_vn_parked_coach"]
    if not (6 <= len(coaches) <= 8):
        raise AssertionError(f"prop_vn_parked_coach count {len(coaches)} outside 6..8!")
    min_coach_spawn_d = 1e9
    min_coach_ramp_c = 1e9
    for cp in coaches:
        cx, _, cz = cp["pos"]
        ds = math.hypot(cx - ap_sp["x"], cz - ap_sp["z"])
        rc, _, _ = ramp_idx.min_clearance(cx, cz)
        mc, _, _ = ml_idx.min_clearance(cx, cz)
        min_coach_spawn_d = min(min_coach_spawn_d, ds)
        min_coach_ramp_c = min(min_coach_ramp_c, rc)
        if ds < 18.0:
            raise AssertionError(f"prop_vn_parked_coach too close to spawn: {ds:.1f}m (< 18m)")
        if rc < 18.0:
            raise AssertionError(f"prop_vn_parked_coach too close to exit ramp: {rc:.1f}m (< 18m)")
        if mc < 4.5:
            raise AssertionError(f"prop_vn_parked_coach encroaches mainline: {mc:.1f}m (< 4.5m)")

    # 7. Verify Traffic Lights (12..14), phase_offset_s & 100% inward -X cantilever arm orientation!
    tlights = [p for p in sector["props"] if p["asset"] == "prop_vn_traffic_light"]
    if not (12 <= len(tlights) <= 14):
        raise AssertionError(f"prop_vn_traffic_light count {len(tlights)} outside 12..14!")
    ml_all_edges = [e for e in edges if e.get("is_mainline")]
    for idx_t, tl in enumerate(tlights):
        if "phase_offset_s" not in tl:
            raise AssertionError(f"prop_vn_traffic_light #{idx_t} missing phase_offset_s!")
        tx, _, tz = tl["pos"]
        tyaw = float(tl["yaw_rad"])
        # Local -X cantilever arm world direction = (-cos(yaw), sin(yaw))
        arm_dir = (-math.cos(tyaw), math.sin(tyaw))
        rx_pt, rz_pt, _ = nearest_edge_fn(tx, tz, ml_all_edges)
        to_road = normalize2(rx_pt - tx, rz_pt - tz)
        arm_dot = arm_dir[0] * to_road[0] + arm_dir[1] * to_road[1]
        if arm_dot < 0.90:
            raise AssertionError(
                f"prop_vn_traffic_light #{idx_t} @ s={tl['s_m']} arm points AWAY from road (dot={arm_dot:.3f})!"
            )

    # 8. Verify sidewalk_life (45..60), overhead_wires (~110..160), fences (>= 2.0m clear), road_details
    sw_life = [p for p in sector["props"] if p["asset"] == "prop_vn_sidewalk_life"]
    if not (45 <= len(sw_life) <= 60):
        raise AssertionError(f"prop_vn_sidewalk_life count {len(sw_life)} outside 45..60!")
    for idx_s, swp in enumerate(sw_life):
        ec, eid, _ = edge_index.min_clearance(swp["pos"][0], swp["pos"][2])
        if ec < 1.6:
            raise AssertionError(f"prop_vn_sidewalk_life #{idx_s} encroaches '{eid}': clear={ec:.2f}m (< 1.6m)")

    wires = sector.get("overhead_wires", [])
    if not (100 <= len(wires) <= 180):
        raise AssertionError(f"overhead_wires count {len(wires)} outside 100..180!")

    fences = sector.get("fences", [])
    fence_kinds = Counter(f["kind"] for f in fences)
    for fk in ("bxmd_fence", "industrial_wall", "residential_wall"):
        if fence_kinds[fk] < 1:
            raise AssertionError(f"Missing fence kind '{fk}' in fences!")
    min_fence_clear = 1e9
    for idx_f, f_item in enumerate(fences):
        pts_xz = f_item["points_xz"]
        for i in range(len(pts_xz) - 1):
            ax, az = pts_xz[i]
            bx, bz = pts_xz[i + 1]
            n_chk = max(2, int(math.ceil(math.hypot(bx - ax, bz - az) / 4.0)))
            for k in range(n_chk + 1):
                u = k / float(n_chk)
                px = ax + (bx - ax) * u
                pz = az + (bz - az) * u
                c1, eid1, _ = edge_index.min_clearance(px, pz)
                c2, eid2 = catmull_clear_fn(px, pz, edges)
                c_eff = min(c1, c2)
                min_fence_clear = min(min_fence_clear, c_eff)
                if c_eff < 1.95:
                    raise AssertionError(
                        f"Fence #{idx_f} ({f_item['kind']}) encroaches '{eid1 if c1 <= c2 else eid2}': {c_eff:.2f}m (< 2.0m)"
                    )

    rd = sector.get("road_details", {})
    for rk in ("lane_arrows", "box_junctions", "bay_markings", "storm_grates"):
        if not rd.get(rk):
            raise AssertionError(f"road_details missing non-empty '{rk}'!")

    # 9. Verify city_blocks (750..850, highrise >= 24, container >= 140) & 0 encroachments
    cb_list = sector.get("city_blocks", [])
    if not (750 <= len(cb_list) <= 850):
        raise AssertionError(f"city_blocks count {len(cb_list)} outside 750..850!")
    cb_counts = Counter(b["kind"] for b in cb_list)
    if cb_counts["highrise"] < 24:
        raise AssertionError(f"Expected >= 24 highrise towers, found {cb_counts['highrise']}")
    if cb_counts["container"] < 140:
        raise AssertionError(f"Expected >= 140 container stacks, found {cb_counts['container']}")

    min_cb_ml_d = 1e9
    for idx_c, cb in enumerate(cb_list):
        cx, cz = float(cb["x"]), float(cb["z"])
        if dist_poly_fn(cx, cz, river_poly) < 10.0:
            raise AssertionError(f"city_block #{idx_c} ({cb['kind']}) inside Song Dong Nai river!")
        _, d_ml, _ = edge_index.min_center_dist_by_filter(cx, cz, mainline_only=True)
        min_cb_ml_d = min(min_cb_ml_d, d_ml)
        if d_ml < 26.0:
            raise AssertionError(f"city_block #{idx_c} ({cb['kind']}) too close to mainline: {d_ml:.1f}m (< 26m)")
        c_br, _, eid_br = edge_index.min_center_dist_by_filter(cx, cz, mainline_only=False)
        req_br = 11.0 if cb["kind"] == "container" else 15.5
        if c_br < req_br:
            raise AssertionError(f"city_block #{idx_c} ({cb['kind']}) too close to '{eid_br}': {c_br:.1f}m (< {req_br}m)")

    # 10. Verify treeline_curtains (14..16), landuse_zones (25..35), crosswalks (7), median_breaks (>= 6)
    tl_list = sector.get("treeline_curtains", [])
    lu_list = sector.get("landuse_zones", [])
    cw_list = sector.get("crosswalks", [])
    mb_list = sector.get("median_breaks", [])
    if not (14 <= len(tl_list) <= 16):
        raise AssertionError(f"treeline_curtains count {len(tl_list)} outside 14..16!")
    if not (25 <= len(lu_list) <= 35):
        raise AssertionError(f"landuse_zones count {len(lu_list)} outside 25..35!")
    if len(cw_list) != 7 or any(cw.get("skip_median", True) for cw in cw_list):
        raise AssertionError(f"Expected 7 open-median crosswalks (skip_median=False), found {len(cw_list)}!")
    if len(mb_list) < 6:
        raise AssertionError(f"Expected >= 6 median_breaks, found {len(mb_list)}!")

    prop_counts = Counter(p["asset"] for p in sector["props"])
    return {
        "side_roads": len(sr_edges),
        "loop_min_r": {k: round(v, 1) for k, v in loop_min_r.items()},
        "shophouse_rows": rows_total,
        "buildings_by_asset": dict(b_counts),
        "min_row_dot": min_row_dot,
        "min_bldg_dot": min_bldg_dot,
        "min_gate_guard_clear": min_gate_guard_clear,
        "min_fence_clear": min_fence_clear,
        "overhead_wires": len(wires),
        "fences_total": len(fences),
        "fences_by_kind": dict(fence_kinds),
        "road_details_counts": {k: len(v) for k, v in rd.items()},
        "city_blocks_total": len(cb_list),
        "city_blocks_by_kind": dict(cb_counts),
        "min_cb_ml_d": min_cb_ml_d,
        "treeline_curtains": len(tl_list),
        "landuse_zones": len(lu_list),
        "crosswalks": len(cw_list),
        "median_breaks": len(mb_list),
        "metro_ml_center": metro_ml_center,
        "metro_bx_clear": metro_bx_clear,
        "min_viaduct_clear": min_viaduct_clear,
        "min_coach_spawn_d": min_coach_spawn_d,
        "min_coach_ramp_c": min_coach_ramp_c,
        "prop_counts": dict(prop_counts),
    }
