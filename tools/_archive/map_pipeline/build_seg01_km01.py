#!/usr/bin/env python3
"""Deterministic Stage 1 (Km 0.00 - Km 1.05) Street-View Route & Scenery Builder (v0.2.1, ADR-0008 Rev 4).

Reads `_staging/geo/seg_01_tphcm_bxmd_real_geo.json` (real GPS alignment + AWS Terrarium 30m DEM)
and deterministically generates:
  1. `data/routes/rt01_saigon_dalat/route_manifest.json`
  2. `data/routes/rt01_saigon_dalat/sectors/seg_01_tphcm_bxmd.json`

Non-negotiable ADR-0008 Rev 4 invariants enforced automatically:
  - ZERO procedural `city_blocks` (`"city_blocks": []`) and ZERO cardboard `treeline_curtains`.
  - Every building, hero landmark, tree, shrub, lamp, and street prop uses the 24 real Blender 5.3 GLBs.
  - QCVN 41:2019 animated countdown `prop_vn_traffic_light` poles stand STRICTLY BEFORE (`TRUOC`)
    approaching stop lines, with `-X` cantilever arm reaching inward over approaching lanes and
    `+Z` LED countdown lenses facing squarely into oncoming drivers (`dot >= 0.999`).
  - Authentic Xa Lo Ha Noi multi-lane cross-section (`22.6 m` 6-lane express + `1.6 m` separator +
    dual `7.4 m` parallel frontage roads `song_hanh_right_e` / `song_hanh_left_w` transitioning
    cleanly from `"brick"` to `"gravel"` outer shoulder at `s = 680 m`) + `bxmd_moi_apron` +
    `duong_so_13_exit` + `sr_thong_nhat_w` + `km01_turnaround_loop` (`min_R >= 18.0 m`).
  - Strict 2D SAT non-overlapping building check, road clearance check, and 0-Emoji Gate.
"""

from __future__ import annotations

import json
import math
import os
import random
import re
import sys
from collections import Counter

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
REAL_GEO_PATH = os.path.join(REPO_ROOT, "_staging", "geo", "seg_01_tphcm_bxmd_real_geo.json")
MANIFEST_OUT_PATH = os.path.join(REPO_ROOT, "data", "routes", "rt01_saigon_dalat", "route_manifest.json")
SECTOR_OUT_PATH = os.path.join(REPO_ROOT, "data", "routes", "rt01_saigon_dalat", "sectors", "seg_01_tphcm_bxmd.json")

EMOJI_RE = re.compile(r"[\U0001F300-\U0001FAFF\u2600-\u27BF\u2300-\u23FF\u25A0-\u25FF\uFE0F]")

TOTAL_LENGTH_M = 1050.0
WATER_Y_M = 1.8
SHOULDER_SPLIT_S = 680.0
GANTRY_S = 695.0
JCT_1_S = 345.0   # Nut Giao Duong So 13 / Xa Lo Ha Noi
JCT_2_S = 780.0   # Nga Ba Thong Nhat / Binh An
TURNAROUND_S = 1025.0

# Real Xa Lo Ha Noi GPS origin & true NE corridor axis from _staging/geo/seg_01_tphcm_bxmd_real_geo.json
ML_ORIGIN_X = -99.26
ML_ORIGIN_Z = 37.52
ML_FWD_X = 0.5844398
ML_FWD_Z = -0.8114370
ML_RIGHT_X = 0.8114370
ML_RIGHT_Z = 0.5844398

# Exact 24 Stage 1 Blender 5.3 GLB catalog paths (assets/world_vn/)
ASSET_PATHS: dict[str, str] = {
    # 7 Heroes (landmarks/)
    "hero_bxmd_moi_terminal": "res://assets/world_vn/landmarks/hero_bxmd_moi_terminal.glb",
    "hero_bxmd_gate": "res://assets/world_vn/landmarks/hero_bxmd_gate.glb",
    "hero_bv_ung_buou_cs2": "res://assets/world_vn/landmarks/hero_bv_ung_buou_cs2.glb",
    "hero_metro_suoi_tien": "res://assets/world_vn/landmarks/hero_metro_suoi_tien.glb",
    "hero_metro_viaduct_span": "res://assets/world_vn/landmarks/hero_metro_viaduct_span.glb",
    "hero_red_showroom_corner": "res://assets/world_vn/landmarks/hero_red_showroom_corner.glb",
    "hero_gantry_qcvn_km01": "res://assets/world_vn/landmarks/hero_gantry_qcvn_km01.glb",
    # 7 Buildings (buildings/)
    "kit_vn_townhouse_a": "res://assets/world_vn/buildings/kit_vn_townhouse_a.glb",
    "kit_vn_townhouse_b": "res://assets/world_vn/buildings/kit_vn_townhouse_b.glb",
    "kit_vn_townhouse_c": "res://assets/world_vn/buildings/kit_vn_townhouse_c.glb",
    "kit_vn_corner_cafe": "res://assets/world_vn/buildings/kit_vn_corner_cafe.glb",
    "kit_vn_highrise_tower": "res://assets/world_vn/buildings/kit_vn_highrise_tower.glb",
    "kit_vn_shop_steel_depot": "res://assets/world_vn/buildings/kit_vn_shop_steel_depot.glb",
    "kit_vn_machinery_yard": "res://assets/world_vn/buildings/kit_vn_machinery_yard.glb",
    # 4 Foliage (foliage/)
    "tree_vn_oil_shade": "res://assets/world_vn/foliage/tree_vn_oil_shade.glb",
    "tree_vn_royal_palm": "res://assets/world_vn/foliage/tree_vn_royal_palm.glb",
    "shrub_vn_conical_bxmd": "res://assets/world_vn/foliage/shrub_vn_conical_bxmd.glb",
    "shrub_vn_bougainvillea": "res://assets/world_vn/foliage/shrub_vn_bougainvillea.glb",
    # 6 Props (props/)
    "prop_vn_traffic_light": "res://assets/world_vn/props/prop_vn_traffic_light.glb",
    "prop_vn_lamp_y_arm": "res://assets/world_vn/props/prop_vn_lamp_y_arm.glb",
    "prop_vn_lamp_single_curved": "res://assets/world_vn/props/prop_vn_lamp_single_curved.glb",
    "prop_vn_utility_pole": "res://assets/world_vn/props/prop_vn_utility_pole.glb",
    "prop_vn_parked_coach": "res://assets/world_vn/props/prop_vn_parked_coach.glb",
    "prop_vn_roadwork_barrier": "res://assets/world_vn/props/prop_vn_roadwork_barrier.glb",
}

# Exact binary GLB local-space footprint envelopes (width_X, depth_Z) verified from assets/world_vn/**/*.glb
FOOTPRINTS_XZ: dict[str, tuple[float, float]] = {
    "hero_bxmd_moi_terminal": (76.40, 24.43),
    "hero_bxmd_gate": (22.50, 5.20),
    "hero_bv_ung_buou_cs2": (48.00, 19.06),
    "hero_metro_suoi_tien": (24.04, 88.00),
    "hero_metro_viaduct_span": (10.60, 32.00),
    "hero_red_showroom_corner": (18.44, 15.42),
    "hero_gantry_qcvn_km01": (24.50, 1.40),
    "kit_vn_townhouse_a": (7.02, 11.74),
    "kit_vn_townhouse_b": (7.20, 12.36),
    "kit_vn_townhouse_c": (8.96, 11.06),
    "kit_vn_corner_cafe": (10.86, 11.83),
    "kit_vn_highrise_tower": (24.40, 18.35),
    "kit_vn_shop_steel_depot": (14.70, 12.71),
    "kit_vn_machinery_yard": (22.15, 15.63),
}

# Natural Saigon sunlit stucco tint variations [0.90..1.06]
ST_TINTS: tuple[list[float], ...] = (
    [1.00, 1.00, 1.00],
    [1.05, 0.99, 0.92],
    [0.93, 1.01, 0.96],
    [0.94, 0.97, 1.04],
    [1.04, 0.95, 0.90],
    [0.97, 0.96, 0.91],
    [0.91, 0.95, 0.99],
    [1.02, 1.01, 0.93],
)


def r2(v: float) -> float:
    return round(float(v), 2)


def r4(v: float) -> float:
    return round(float(v), 4)


def clamp(v: float, lo: float, hi: float) -> float:
    return lo if v < lo else (hi if v > hi else v)


def smoothstep(u: float) -> float:
    t = clamp(u, 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def smootherstep(u: float) -> float:
    t = clamp(u, 0.0, 1.0)
    return t * t * t * (t * (6.0 * t - 15.0) + 10.0)


def wrap_pi(rad: float) -> float:
    return math.atan2(math.sin(rad), math.cos(rad))


def normalize2(x: float, z: float) -> tuple[float, float]:
    l = math.hypot(x, z)
    if l < 1e-9:
        return (0.0, -1.0)
    return (x / l, z / l)


def right_from_fwd(tx: float, tz: float) -> tuple[float, float]:
    """Horizontal right vector F x Up in Godot 4 (+X East, +Y Up, -Z North)."""
    return (-tz, tx)


def yaw_from_tangent(tx: float, tz: float) -> float:
    """Godot 4 Node3D rotation.y aligning local -Z with horizontal forward (tx, tz)."""
    return wrap_pi(math.atan2(-tx, -tz))


def yaw_facing_dir(dx: float, dz: float) -> float:
    """Godot 4 rotation.y aligning local +Z = (sin(yaw), cos(yaw)) with horizontal vector (dx, dz)."""
    nx, nz = normalize2(dx, dz)
    return wrap_pi(math.atan2(nx, nz))


def dist_point_to_segment_xz(px: float, pz: float, ax: float, az: float, bx: float, bz: float) -> float:
    abx, abz = bx - ax, bz - az
    l2 = abx * abx + abz * abz
    if l2 < 1e-9:
        return math.hypot(px - ax, pz - az)
    t = clamp(((px - ax) * abx + (pz - az) * abz) / l2, 0.0, 1.0)
    return math.hypot(px - (ax + abx * t), pz - (az + abz * t))


def sample_edge_catmull_xz(pts_xyzb: list[list[float]], substeps: int = 6) -> list[tuple[float, float]]:
    """Match RoadGraph.gd Catmull-Rom LUT (LUT_SUBSTEPS = 6) exactly."""
    n = len(pts_xyzb)
    if n < 2:
        return [(float(p[0]), float(p[2])) for p in pts_xyzb]
    out: list[tuple[float, float]] = []
    for seg in range(n - 1):
        p0 = pts_xyzb[max(seg - 1, 0)]
        p1 = pts_xyzb[seg]
        p2 = pts_xyzb[min(seg + 1, n - 1)]
        p3 = pts_xyzb[min(seg + 2, n - 1)]
        sub_end = substeps if seg < n - 2 else (substeps + 1)
        for sub in range(sub_end):
            t = sub / float(substeps)
            t2 = t * t
            t3 = t2 * t
            x = 0.5 * (
                (2.0 * p1[0])
                + (-p0[0] + p2[0]) * t
                + (2.0 * p0[0] - 5.0 * p1[0] + 4.0 * p2[0] - p3[0]) * t2
                + (-p0[0] + 3.0 * p1[0] - 3.0 * p2[0] + p3[0]) * t3
            )
            z = 0.5 * (
                (2.0 * p1[2])
                + (-p0[2] + p2[2]) * t
                + (2.0 * p0[2] - 5.0 * p1[2] + 4.0 * p2[2] - p3[2]) * t2
                + (-p0[2] + 3.0 * p1[2] - 3.0 * p2[2] + p3[2]) * t3
            )
            out.append((x, z))
    return out


def sample_polyline_at_s(pts_xyzb: list[list[float]], s_query: float) -> dict:
    cum = [0.0]
    for i in range(1, len(pts_xyzb)):
        dx = pts_xyzb[i][0] - pts_xyzb[i - 1][0]
        dy = pts_xyzb[i][1] - pts_xyzb[i - 1][1]
        dz = pts_xyzb[i][2] - pts_xyzb[i - 1][2]
        cum.append(cum[-1] + math.sqrt(dx * dx + dy * dy + dz * dz))
    total = cum[-1]
    sq = clamp(s_query, 0.0, total)
    idx = 0
    for i in range(len(cum) - 1):
        if cum[i] <= sq <= cum[i + 1]:
            idx = i
            break
    ds = max(1e-6, cum[idx + 1] - cum[idx])
    t = clamp((sq - cum[idx]) / ds, 0.0, 1.0)
    a, b = pts_xyzb[idx], pts_xyzb[idx + 1]
    x = a[0] + (b[0] - a[0]) * t
    y = a[1] + (b[1] - a[1]) * t
    z = a[2] + (b[2] - a[2]) * t
    tx, tz = normalize2(b[0] - a[0], b[2] - a[2])
    rx, rz = right_from_fwd(tx, tz)
    return {
        "s_m": sq,
        "total_length_m": total,
        "x": x,
        "y": y,
        "z": z,
        "tx": tx,
        "tz": tz,
        "rx": rx,
        "rz": rz,
        "yaw": yaw_from_tangent(tx, tz),
    }


def compute_min_turn_radius_xz(pts_xyzb: list[list[float]]) -> float:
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


class RealCorridorSampler:
    """Real-GPS Xa Lo Ha Noi corridor (s = 0..1,050 m) with exact AWS Terrarium 30m DEM elevation."""

    def __init__(self, raw_mainline: list[dict]) -> None:
        self.s_src = [float(p["s_m"]) for p in raw_mainline]
        self.y_src = [float(p["y"]) for p in raw_mainline]
        self.total_len = TOTAL_LENGTH_M
        self.yaw_ml = yaw_from_tangent(ML_FWD_X, ML_FWD_Z)

    def sample_y(self, s_m: float) -> float:
        sq = clamp(s_m, self.s_src[0], self.s_src[-1])
        lo, hi = 0, len(self.s_src) - 2
        while lo < hi:
            mid = (lo + hi + 1) >> 1
            if self.s_src[mid] <= sq:
                lo = mid
            else:
                hi = mid - 1
        ds = max(1e-6, self.s_src[lo + 1] - self.s_src[lo])
        t = clamp((sq - self.s_src[lo]) / ds, 0.0, 1.0)
        return self.y_src[lo] + (self.y_src[lo + 1] - self.y_src[lo]) * t

    def sample(self, s_m: float, lat_m: float = 0.0, y_override: float | None = None) -> dict:
        x = ML_ORIGIN_X + ML_FWD_X * s_m + ML_RIGHT_X * lat_m
        z = ML_ORIGIN_Z + ML_FWD_Z * s_m + ML_RIGHT_Z * lat_m
        y = self.sample_y(clamp(s_m, 0.0, self.total_len)) if y_override is None else y_override
        return {
            "s_m": s_m,
            "lat_m": lat_m,
            "x": x,
            "y": y,
            "z": z,
            "tx": ML_FWD_X,
            "tz": ML_FWD_Z,
            "rx": ML_RIGHT_X,
            "rz": ML_RIGHT_Z,
            "yaw": self.yaw_ml,
            "width_m": 22.6,
            "zone": resolve_zone_for_s(s_m),
        }

    def xz(self, s_m: float, lat_m: float) -> tuple[float, float]:
        return (
            ML_ORIGIN_X + ML_FWD_X * s_m + ML_RIGHT_X * lat_m,
            ML_ORIGIN_Z + ML_FWD_Z * s_m + ML_RIGHT_Z * lat_m,
        )


class DemSampler:
    """Bilinear sampler matching DemTerrainMesher.gd rows_s_to_n convention."""

    def __init__(self, bbox: dict, dem_grid: dict) -> None:
        self.x_min = float(bbox["x_min"])
        self.x_max = float(bbox["x_max"])
        self.z_min = float(bbox["z_min"])
        self.z_max = float(bbox["z_max"])
        self.nx = int(dem_grid["nx"])
        self.nz = int(dem_grid["nz"])
        self.rows = dem_grid["rows_s_to_n"]

    def sample(self, x: float, z: float) -> float:
        u = clamp((x - self.x_min) / max(1e-4, self.x_max - self.x_min), 0.0, 1.0)
        v = clamp((self.z_max - z) / max(1e-4, self.z_max - self.z_min), 0.0, 1.0)
        fx = u * (self.nx - 1)
        fz = v * (self.nz - 1)
        ix = min(self.nx - 2, max(0, int(math.floor(fx))))
        iz = min(self.nz - 2, max(0, int(math.floor(fz))))
        tx = fx - ix
        tz = fz - iz
        h00 = float(self.rows[iz][ix])
        h10 = float(self.rows[iz][ix + 1])
        h01 = float(self.rows[iz + 1][ix])
        h11 = float(self.rows[iz + 1][ix + 1])
        return (h00 * (1.0 - tx) + h10 * tx) * (1.0 - tz) + (h01 * (1.0 - tx) + h11 * tx) * tz


class EdgeClearanceIndex:
    """Exact Catmull-Rom clearance index over all drivable road edges."""

    def __init__(self, edges: list[dict]) -> None:
        self.edges = edges
        self.polylines: list[tuple[str, float, bool, list[tuple[float, float]]]] = []
        for e in edges:
            pts = sample_edge_catmull_xz(e["control_points"], substeps=6)
            self.polylines.append((e["id"], float(e["width_m"]) * 0.5, bool(e.get("is_mainline", False)), pts))

    def min_clearance(self, px: float, pz: float, ignore_ids: set[str] | None = None) -> tuple[float, str]:
        best_c = 1e18
        hit_id = ""
        for eid, hw, _, pts in self.polylines:
            if ignore_ids and eid in ignore_ids:
                continue
            for i in range(len(pts) - 1):
                d = dist_point_to_segment_xz(px, pz, pts[i][0], pts[i][1], pts[i + 1][0], pts[i + 1][1])
                c = d - hw
                if c < best_c:
                    best_c = c
                    hit_id = eid
        return best_c, hit_id

    def nearest_road_point(self, px: float, pz: float) -> tuple[float, float, float, str]:
        best_d = 1e18
        bx, bz, hit = px, pz, ""
        for eid, _, _, pts in self.polylines:
            for i in range(len(pts) - 1):
                ax, az = pts[i]
                cx, cz = pts[i + 1]
                abx, abz = cx - ax, cz - az
                l2 = abx * abx + abz * abz
                t = clamp(((px - ax) * abx + (pz - az) * abz) / l2, 0.0, 1.0) if l2 > 1e-9 else 0.0
                qx, qz = ax + abx * t, az + abz * t
                d = math.hypot(px - qx, pz - qz)
                if d < best_d:
                    best_d = d
                    bx, bz, hit = qx, qz, eid
        return bx, bz, best_d, hit


def obb_corners_xz(cx: float, cz: float, w: float, d: float, yaw_rad: float) -> list[tuple[float, float]]:
    """Return 4 XZ corners of an oriented box (width along local X, depth along local Z)."""
    rx_x, rx_z = math.cos(yaw_rad), -math.sin(yaw_rad)
    rz_x, rz_z = math.sin(yaw_rad), math.cos(yaw_rad)
    hw, hd = w * 0.5, d * 0.5
    return [
        (cx - rx_x * hw - rz_x * hd, cz - rx_z * hw - rz_z * hd),
        (cx + rx_x * hw - rz_x * hd, cz + rx_z * hw - rz_z * hd),
        (cx + rx_x * hw + rz_x * hd, cz + rx_z * hw + rz_z * hd),
        (cx - rx_x * hw + rz_x * hd, cz - rx_z * hw + rz_z * hd),
    ]


def obb_overlap_sat(a: tuple[float, float, float, float, float], b: tuple[float, float, float, float, float], pad: float = 0.0) -> bool:
    """Exact 2D Separating Axis Theorem (SAT) overlap test for two OBBs (cx, cz, w, d, yaw)."""
    ax, az, aw, ad, ay = a
    bx, bz, bw, bd, by = b
    ra = 0.5 * math.hypot(aw + 2.0 * pad, ad + 2.0 * pad)
    rb = 0.5 * math.hypot(bw, bd)
    if math.hypot(ax - bx, az - bz) > ra + rb + 0.25:
        return False
    ca = obb_corners_xz(ax, az, aw + 2.0 * pad, ad + 2.0 * pad, ay)
    cb = obb_corners_xz(bx, bz, bw, bd, by)
    axes = [
        (math.cos(ay), -math.sin(ay)),
        (math.sin(ay), math.cos(ay)),
        (math.cos(by), -math.sin(by)),
        (math.sin(by), math.cos(by)),
    ]
    for nx, nz in axes:
        pa = [p[0] * nx + p[1] * nz for p in ca]
        pb = [p[0] * nx + p[1] * nz for p in cb]
        if max(pa) <= min(pb) + 1e-4 or max(pb) <= min(pa) + 1e-4:
            return False
    return True


def resolve_zone_for_s(s_m: float) -> str:
    if s_m < 345.0:
        return "bxmd_moi"
    if s_m < GANTRY_S:
        return "ga_suoi_tien"
    if s_m < 840.0:
        return "xa_lo_ha_noi"
    return "binh_an_km1"


def build_road_graph(cor: RealCorridorSampler, dem: DemSampler) -> tuple[dict, dict]:
    """Build Stage 1 Multi-Lane Xa Lo Ha Noi + 2 Parallel Frontage Roads + BXMD + Thong Nhat + Turnaround."""
    # 1. ml_xalo_km01: 6-lane divided expressway (22.6m) with central steel anti-glare mesh fence
    cp_ml: list[list[float]] = []
    n_ml = 52  # ~20.2m spacing from 0.0 to 1,050.0 m
    for i in range(n_ml + 1):
        s_i = TOTAL_LENGTH_M * (i / float(n_ml))
        f = cor.sample(s_i, 0.0)
        cp_ml.append([r2(f["x"]), r2(f["y"]), r2(f["z"]), 0.0])

    # 2. bxmd_moi_apron: Flat wide 24.0 m boarding plaza (Y = 19.32 m) along s_ml = 60..156 m, lat = +98.0 m
    apron_y = 19.32
    apron_lat = 98.0
    cp_apron: list[list[float]] = []
    for s_a in (60.0, 76.0, 92.0, 108.0, 124.0, 140.0, 156.0):
        f = cor.sample(s_a, apron_lat, y_override=apron_y)
        cp_apron.append([r2(f["x"]), r2(apron_y), r2(f["z"]), 0.0])

    # 3. duong_so_13_exit: Divided 4-lane boulevard (w = 15.0 m) leaving bxmd_moi_apron straight through
    #    hero_bxmd_gate (s=182m), sweeping smoothly (R = 52.0 m) past hero_bv_ung_buou_cs2 & under Metro
    #    viaduct across song_hanh_right_e into ml_xalo_km01 cleanly at Intersection 1 (s = 345.0 m)!
    theta_deg = 40.0
    theta = math.radians(theta_deg)
    diag_s, diag_lat = math.cos(theta), -math.sin(theta)
    r_turn = 52.0
    t_cut = r_turn * math.tan(theta * 0.5)
    end_lat = 10.2
    d_out = (apron_lat - end_lat) / math.sin(theta)
    v_s = JCT_1_S - d_out * diag_s
    arc_start_s = v_s - t_cut
    arc_cx_s = arc_start_s
    arc_cx_lat = apron_lat - r_turn

    ds13_slat: list[tuple[float, float]] = []
    # Straight section from apron end (s=156) through gate (s=182) to curve entry (arc_start_s ~ 221.4)
    n_st1 = 4
    for k in range(n_st1 + 1):
        u = k / float(n_st1)
        ds13_slat.append((156.0 + (arc_start_s - 156.0) * u, apron_lat))
    # Smooth circular arc R = 52.0 m turning 40 deg left (NW)
    n_arc = 6
    for k in range(1, n_arc + 1):
        ang = theta * (k / float(n_arc))
        ds13_slat.append((arc_cx_s + r_turn * math.sin(ang), arc_cx_lat + r_turn * math.cos(ang)))
    # Straight diagonal boulevard descending to Intersection 1 (s = 345.0, lat = +10.2)
    a_end_s, a_end_lat = ds13_slat[-1]
    n_st2 = 7
    for k in range(1, n_st2 + 1):
        u = k / float(n_st2)
        ds13_slat.append((a_end_s + (JCT_1_S - a_end_s) * u, a_end_lat + (end_lat - a_end_lat) * u))

    # Compute arc-length along duong_so_13_exit for smooth elevation transition (flat through gate -> y_ml(345))
    y_jct1 = cor.sample_y(JCT_1_S) - 0.015
    cum_ds13 = [0.0]
    for i in range(1, len(ds13_slat)):
        cum_ds13.append(
            cum_ds13[-1] + math.hypot(ds13_slat[i][0] - ds13_slat[i - 1][0], ds13_slat[i][1] - ds13_slat[i - 1][1])
        )
    tot_ds13 = cum_ds13[-1]
    cp_ds13: list[list[float]] = []
    for i, (si, li) in enumerate(ds13_slat):
        if i == 0:
            cp_ds13.append(list(cp_apron[-1]))
            continue
        # Keep flat 19.32m through BXMD gate (first 40m), then smoothstep descend to Intersection 1
        u_elev = smoothstep(clamp((cum_ds13[i] - 40.0) / max(1.0, tot_ds13 - 40.0), 0.0, 1.0))
        yi = apron_y + (y_jct1 - apron_y) * u_elev
        x, z = cor.xz(si, li)
        cp_ds13.append([r2(x), r2(yi), r2(z), 0.0])

    # 4. Parallel Frontage Roads (song_hanh_right_e @ +16.6m, song_hanh_left_w @ -16.6m)
    #    Split cleanly at s = 680.0 m: outer_shoulder="brick" (0..680) -> outer_shoulder="gravel" (680..1,010)
    #    Smoothly curving inward from s = 972..1,010 m (R >= 55 m) to merge cleanly into ml_xalo_km01 at s = 1,010 m!
    def build_frontage_pair(side: int) -> tuple[list[list[float]], list[list[float]]]:
        lat_par = side * 16.6
        cp_urb: list[list[float]] = []
        n_u = 34  # 20.0m step from 0..680m
        for k in range(n_u + 1):
            sk = SHOULDER_SPLIT_S * (k / float(n_u))
            f = cor.sample(sk, lat_par)
            cp_urb.append([r2(f["x"]), r2(f["y"]), r2(f["z"]), 0.0])

        cp_ind: list[list[float]] = [list(cp_urb[-1])]
        # Parallel industrial section s = 680..972 m
        n_i1 = 15
        for k in range(1, n_i1 + 1):
            sk = SHOULDER_SPLIT_S + (972.0 - SHOULDER_SPLIT_S) * (k / float(n_i1))
            f = cor.sample(sk, lat_par)
            cp_ind.append([r2(f["x"]), r2(f["y"]), r2(f["z"]), 0.0])
        # Smooth merge ramp s = 972..1,010 m from +-16.6m -> +-10.2m (min_R >= 65 m!)
        n_i2 = 5
        for k in range(1, n_i2 + 1):
            u = k / float(n_i2)
            sk = 972.0 + (1010.0 - 972.0) * u
            lat_k = side * (16.6 - 6.4 * smoothstep(u))
            y_off = -0.015 * smoothstep(u)
            f = cor.sample(sk, lat_k)
            cp_ind.append([r2(f["x"]), r2(f["y"] + y_off), r2(f["z"]), 0.0])
        return cp_urb, cp_ind

    cp_sh_r_urb, cp_sh_r_ind = build_frontage_pair(1)
    cp_sh_l_urb, cp_sh_l_ind = build_frontage_pair(-1)

    # 4b. Short clean crossover connecting song_hanh_right_e_ind <-> ml_xalo_km01 at Intersection 2 (s = 780 m)
    y_jct2 = cor.sample_y(JCT_2_S) - 0.015
    cp_conn_r780: list[list[float]] = []
    for lat_c in (16.6, 14.4, 12.2, 10.0):
        x, z = cor.xz(JCT_2_S, lat_c)
        cp_conn_r780.append([r2(x), r2(y_jct2), r2(z), 0.0])

    # 5. sr_thong_nhat_w: Authentic 130 m branching 4-lane boulevard (w = 13.0 m) heading West from s = 780 m
    #    Crosses song_hanh_left_w_ind cleanly and runs 130m into Dong Hoa / Binh Thang (skewed +10 deg NE)
    tn_skew = math.radians(10.0)
    tn_dir_s = math.sin(tn_skew)
    tn_dir_lat = -math.cos(tn_skew)
    tn_len = 130.0
    cp_tn: list[list[float]] = []
    y_prev_tn = y_jct2
    n_tn = 8
    for k in range(n_tn + 1):
        d_k = tn_len * (k / float(n_tn))
        sk = JCT_2_S + tn_dir_s * d_k
        lk = -10.2 + tn_dir_lat * d_k
        x, z = cor.xz(sk, lk)
        if k == 0:
            yk = y_jct2
        else:
            y_dem = max(WATER_Y_M + 0.9, clamp(dem.sample(x, z), y_jct2 - 1.2, y_jct2 + 2.4))
            blend = smoothstep(clamp((d_k - 14.0) / 55.0, 0.0, 1.0))
            yk = clamp(y_jct2 + (y_dem - y_jct2) * blend, y_prev_tn - 0.45, y_prev_tn + 0.45)
        y_prev_tn = yk
        cp_tn.append([r2(x), r2(yk), r2(z), 0.0])

    # 6. km01_turnaround_loop: Wide sweeping coach turnaround bulb (w = 11.0 m, min_R >= 19.5 m >= 18.0 m)
    #    Branches cleanly off ml_xalo_km01 at s = 1,010 m (lat = +6.0) -> flares to R = 20.0 m bulb around
    #    s = 1,042 m (apex at s = 1,062 m, clear of 3-barrier roadwork wall at s = 1,048.5 m) ->
    #    rejoins ml_xalo_km01 southbound at s = 1,010 m (lat = -6.0)!
    y_ta = cor.sample_y(TURNAROUND_S)
    ta_s0 = 1010.0
    ta_flare = 48.0
    ta_r = 20.5
    cp_ta: list[list[float]] = []
    for k in range(8):
        u = k / 7.0
        sk = ta_s0 + ta_flare * u
        lk = 6.0 + (ta_r - 6.0) * smootherstep(u)
        x, z = cor.xz(sk, lk)
        cp_ta.append([r2(x), r2(y_ta), r2(z), 0.0])
    for k in range(1, 13):
        ang = math.pi * (k / 12.0)
        sk = (ta_s0 + ta_flare) + ta_r * math.sin(ang)
        lk = ta_r * math.cos(ang)
        x, z = cor.xz(sk, lk)
        cp_ta.append([r2(x), r2(y_ta), r2(z), 0.0])
    for k in range(1, 8):
        u = k / 7.0
        sk = ta_s0 + ta_flare * (1.0 - u)
        lk = -ta_r + (ta_r - 6.0) * smootherstep(u)
        x, z = cor.xz(sk, lk)
        cp_ta.append([r2(x), r2(y_ta), r2(z), 0.0])

    nodes = [
        {"id": "n_ml_0", "pos": cp_ml[0][:3], "kind": "waypoint", "sector_id": "seg_01_tphcm_bxmd"},
        {"id": "n_ml_1050", "pos": cp_ml[-1][:3], "kind": "turnaround", "sector_id": "seg_01_tphcm_bxmd"},
        {"id": "n_bxmd_apron_in", "pos": cp_apron[0][:3], "kind": "terminal", "sector_id": "seg_01_tphcm_bxmd"},
        {"id": "n_bxmd_apron_out", "pos": cp_apron[-1][:3], "kind": "junction", "sector_id": "seg_01_tphcm_bxmd"},
        {"id": "n_jct_ds13_xlhn", "pos": cp_ds13[-1][:3], "kind": "junction", "sector_id": "seg_01_tphcm_bxmd"},
        {"id": "n_sh_r_0", "pos": cp_sh_r_urb[0][:3], "kind": "waypoint", "sector_id": "seg_01_tphcm_bxmd"},
        {"id": "n_sh_r_680", "pos": cp_sh_r_urb[-1][:3], "kind": "waypoint", "sector_id": "seg_01_tphcm_bxmd"},
        {"id": "n_sh_r_1010", "pos": cp_sh_r_ind[-1][:3], "kind": "junction", "sector_id": "seg_01_tphcm_bxmd"},
        {"id": "n_sh_l_0", "pos": cp_sh_l_urb[0][:3], "kind": "waypoint", "sector_id": "seg_01_tphcm_bxmd"},
        {"id": "n_sh_l_680", "pos": cp_sh_l_urb[-1][:3], "kind": "waypoint", "sector_id": "seg_01_tphcm_bxmd"},
        {"id": "n_sh_l_1010", "pos": cp_sh_l_ind[-1][:3], "kind": "junction", "sector_id": "seg_01_tphcm_bxmd"},
        {"id": "n_conn_r780_e", "pos": cp_conn_r780[0][:3], "kind": "junction", "sector_id": "seg_01_tphcm_bxmd"},
        {"id": "n_conn_r780_w", "pos": cp_conn_r780[-1][:3], "kind": "junction", "sector_id": "seg_01_tphcm_bxmd"},
        {"id": "n_jct_thong_nhat", "pos": cp_tn[0][:3], "kind": "junction", "sector_id": "seg_01_tphcm_bxmd"},
        {"id": "n_thong_nhat_end", "pos": cp_tn[-1][:3], "kind": "waypoint", "sector_id": "seg_01_tphcm_bxmd"},
        {"id": "n_turnaround_in", "pos": cp_ta[0][:3], "kind": "turnaround", "sector_id": "seg_01_tphcm_bxmd"},
        {"id": "n_turnaround_out", "pos": cp_ta[-1][:3], "kind": "turnaround", "sector_id": "seg_01_tphcm_bxmd"},
    ]

    edges = [
        {
            "id": "ml_xalo_km01",
            "from": "n_ml_0",
            "to": "n_ml_1050",
            "profile": "express_6lane",
            "lanes_fwd": 3,
            "lanes_rev": 3,
            "width_m": 22.6,
            "median_mesh_fence": True,
            "speed_limit_kmh": 60,
            "speed_zones": [
                {"s_start_m": 0.0, "s_end_m": GANTRY_S, "speed_limit_kmh": 60},
                {"s_start_m": GANTRY_S, "s_end_m": TOTAL_LENGTH_M, "speed_limit_kmh": 80},
            ],
            "bridge": False,
            "is_mainline": True,
            "zone_id": "ga_suoi_tien",
            "s_start_m": 0.0,
            "s_end_m": TOTAL_LENGTH_M,
            "control_points": cp_ml,
        },
        {
            "id": "bxmd_moi_apron",
            "from": "n_bxmd_apron_in",
            "to": "n_bxmd_apron_out",
            "profile": "plaza_apron",
            "lanes_fwd": 3,
            "lanes_rev": 0,
            "width_m": 24.0,
            "speed_limit_kmh": 20,
            "bridge": False,
            "is_mainline": False,
            "zone_id": "bxmd_moi",
            "s_start_m": 60.0,
            "control_points": cp_apron,
        },
        {
            "id": "duong_so_13_exit",
            "from": "n_bxmd_apron_out",
            "to": "n_jct_ds13_xlhn",
            "profile": "urban_4lane",
            "lanes_fwd": 2,
            "lanes_rev": 2,
            "width_m": 15.0,
            "outer_shoulder": "brick",
            "speed_limit_kmh": 40,
            "bridge": False,
            "is_mainline": False,
            "zone_id": "bxmd_moi",
            "s_start_m": 156.0,
            "control_points": cp_ds13,
        },
        {
            "id": "song_hanh_right_e",
            "from": "n_sh_r_0",
            "to": "n_sh_r_680",
            "profile": "frontage_2lane",
            "lanes_fwd": 2,
            "lanes_rev": 0,
            "width_m": 7.4,
            "outer_shoulder": "brick",
            "sidewalk_side": "right",
            "speed_limit_kmh": 40,
            "bridge": False,
            "is_mainline": False,
            "zone_id": "ga_suoi_tien",
            "s_start_m": 0.0,
            "control_points": cp_sh_r_urb,
        },
        {
            "id": "song_hanh_right_e_ind",
            "from": "n_sh_r_680",
            "to": "n_sh_r_1010",
            "profile": "frontage_2lane",
            "lanes_fwd": 2,
            "lanes_rev": 0,
            "width_m": 7.4,
            "outer_shoulder": "gravel",
            "sidewalk_side": "right",
            "speed_limit_kmh": 40,
            "bridge": False,
            "is_mainline": False,
            "zone_id": "binh_an_km1",
            "s_start_m": SHOULDER_SPLIT_S,
            "control_points": cp_sh_r_ind,
        },
        {
            "id": "song_hanh_left_w",
            "from": "n_sh_l_0",
            "to": "n_sh_l_680",
            "profile": "frontage_2lane",
            "lanes_fwd": 0,
            "lanes_rev": 2,
            "width_m": 7.4,
            "outer_shoulder": "brick",
            "sidewalk_side": "left",
            "speed_limit_kmh": 40,
            "bridge": False,
            "is_mainline": False,
            "zone_id": "ga_suoi_tien",
            "s_start_m": 0.0,
            "control_points": cp_sh_l_urb,
        },
        {
            "id": "song_hanh_left_w_ind",
            "from": "n_sh_l_680",
            "to": "n_sh_l_1010",
            "profile": "frontage_2lane",
            "lanes_fwd": 0,
            "lanes_rev": 2,
            "width_m": 7.4,
            "outer_shoulder": "gravel",
            "sidewalk_side": "left",
            "speed_limit_kmh": 40,
            "bridge": False,
            "is_mainline": False,
            "zone_id": "binh_an_km1",
            "s_start_m": SHOULDER_SPLIT_S,
            "control_points": cp_sh_l_ind,
        },
        {
            "id": "conn_sh_r_780",
            "from": "n_conn_r780_e",
            "to": "n_conn_r780_w",
            "profile": "ramp_1lane",
            "lanes_fwd": 1,
            "lanes_rev": 1,
            "width_m": 9.0,
            "speed_limit_kmh": 30,
            "bridge": False,
            "is_mainline": False,
            "zone_id": "xa_lo_ha_noi",
            "s_start_m": JCT_2_S,
            "control_points": cp_conn_r780,
        },
        {
            "id": "sr_thong_nhat_w",
            "from": "n_jct_thong_nhat",
            "to": "n_thong_nhat_end",
            "profile": "urban_4lane",
            "lanes_fwd": 2,
            "lanes_rev": 2,
            "width_m": 13.0,
            "outer_shoulder": "brick",
            "speed_limit_kmh": 40,
            "bridge": False,
            "is_mainline": False,
            "zone_id": "xa_lo_ha_noi",
            "s_start_m": JCT_2_S,
            "control_points": cp_tn,
        },
        {
            "id": "km01_turnaround_loop",
            "from": "n_turnaround_in",
            "to": "n_turnaround_out",
            "profile": "turnaround_loop",
            "lanes_fwd": 1,
            "lanes_rev": 0,
            "width_m": 11.0,
            "outer_shoulder": "gravel",
            "sidewalk_side": "none",
            "speed_limit_kmh": 25,
            "bridge": False,
            "is_mainline": False,
            "zone_id": "binh_an_km1",
            "s_start_m": ta_s0,
            "control_points": cp_ta,
        },
    ]

    f_end = cor.sample(TOTAL_LENGTH_M, 0.0)
    connector_out = {
        "node_id": "n_ml_1050",
        "edge_id": "ml_xalo_km01",
        "s_m": TOTAL_LENGTH_M,
        "pos": cp_ml[-1][:3],
        "tangent": [r4(ML_FWD_X), 0.0, r4(ML_FWD_Z)],
        "yaw_rad": r4(cor.yaw_ml),
        "yaw_deg": r2(math.degrees(cor.yaw_ml)),
        "profile": "express_6lane",
        "width_m": 22.6,
    }

    graph = {
        "nodes": nodes,
        "edges": edges,
        "sector_connectors": {"in": None, "out": connector_out},
    }

    meta = {
        "apron_y": apron_y,
        "apron_lat": apron_lat,
        "apron_spawn": sample_polyline_at_s(cp_apron, 26.0),
        "apron_rest": sample_polyline_at_s(cp_apron, 54.0),
        "gate_sample": sample_polyline_at_s(cp_ds13, 26.0),
        "ds13_cps": cp_ds13,
        "ds13_len": tot_ds13,
        "tn_cps": cp_tn,
        "tn_len": sample_polyline_at_s(cp_tn, 0.0)["total_length_m"],
        "ta_cps": cp_ta,
        "connector_out": connector_out,
        "edges_by_id": {e["id"]: e for e in edges},
    }
    return graph, meta


def build_hero_placements(cor: RealCorridorSampler, dem: DemSampler, meta: dict) -> list[dict]:
    """Place all 7 Hero Landmark GLBs (11 instances incl. 5 chained Metro Line 1 viaduct spans)."""
    heroes: list[dict] = []
    ay = meta["apron_y"]

    # 1. hero_bxmd_moi_terminal: Pure-white Alu & glass airport hall (76.4m W x 24.43m D) on SE side of bxmd_moi_apron
    #    Front canopy (+Z reaches +12.03m) overhangs drop-off bay at lat=+107.5m; hall core sits at lat=+117..+132m!
    bx_x, bx_z = cor.xz(108.0, meta["apron_lat"] + 21.5)
    bx_yaw = yaw_facing_dir(-ML_RIGHT_X, -ML_RIGHT_Z)
    heroes.append({
        "id": "hero_bxmd_moi_terminal",
        "asset": "hero_bxmd_moi_terminal",
        "asset_type": "hero_bxmd_moi_terminal",
        "glb_path": ASSET_PATHS["hero_bxmd_moi_terminal"],
        "pos": [r2(bx_x), r2(ay), r2(bx_z)],
        "yaw_rad": r4(bx_yaw),
        "yaw_deg": r2(math.degrees(bx_yaw)),
        "scale": [1.0, 1.0, 1.0],
        "pad_radius_m": 54.0,
        "s_m": 108.0,
        "label_vi": "Bến Xe Miền Đông Mới",
        "label_en": "New Mien Dong Bus Terminal",
    })

    # 2. hero_bxmd_gate: Steel portal arch dead-centered over straight start of duong_so_13_exit
    gs = meta["gate_sample"]
    heroes.append({
        "id": "hero_bxmd_gate",
        "asset": "hero_bxmd_gate",
        "asset_type": "hero_bxmd_gate",
        "glb_path": ASSET_PATHS["hero_bxmd_gate"],
        "pos": [r2(gs["x"]), r2(gs["y"]), r2(gs["z"])],
        "yaw_rad": r4(gs["yaw"]),
        "yaw_deg": r2(math.degrees(gs["yaw"])),
        "scale": [1.0, 1.0, 1.0],
        "pad_radius_m": 18.0,
        "s_m": 182.0,
        "label_vi": "Cổng Bến Xe Miền Đông Mới",
        "label_en": "New Mien Dong Terminal Gate",
    })

    # 3. hero_bv_ung_buou_cs2: Multi-story hospital campus set back SE of duong_so_13_exit behind blue fence
    ds_mid = sample_polyline_at_s(meta["ds13_cps"], 136.0)
    bv_x = ds_mid["x"] + ds_mid["rx"] * 34.0
    bv_z = ds_mid["z"] + ds_mid["rz"] * 34.0
    bv_y = r2(ds_mid["y"] * 0.75 + dem.sample(bv_x, bv_z) * 0.25)
    bv_yaw = yaw_facing_dir(-ds_mid["rx"], -ds_mid["rz"])
    heroes.append({
        "id": "hero_bv_ung_buou_cs2",
        "asset": "hero_bv_ung_buou_cs2",
        "asset_type": "hero_bv_ung_buou_cs2",
        "glb_path": ASSET_PATHS["hero_bv_ung_buou_cs2"],
        "pos": [r2(bv_x), bv_y, r2(bv_z)],
        "yaw_rad": r4(bv_yaw),
        "yaw_deg": r2(math.degrees(bv_yaw)),
        "scale": [1.0, 1.0, 1.0],
        "pad_radius_m": 32.0,
        "s_m": 285.0,
        "label_vi": "Bệnh Viện Đa Khoa Cơ Sở 2",
        "label_en": "General Hospital Campus 2",
    })

    # 4. hero_red_showroom_corner: 3-story red-framed glass showroom at s = 392 m SE (behind Metro viaduct)
    #    Front +Z reaches +8.32m -> at lat=+53.5m, front sits at +45.18m cleanly clear of viaduct edge (+42.8m)!
    sr_f = cor.sample(392.0, 53.5)
    sr_y = r2(sr_f["y"] * 0.75 + dem.sample(sr_f["x"], sr_f["z"]) * 0.25)
    sr_yaw = yaw_facing_dir(-ML_RIGHT_X, -ML_RIGHT_Z)
    heroes.append({
        "id": "hero_red_showroom_corner",
        "asset": "hero_red_showroom_corner",
        "asset_type": "hero_red_showroom_corner",
        "glb_path": ASSET_PATHS["hero_red_showroom_corner"],
        "pos": [r2(sr_f["x"]), sr_y, r2(sr_f["z"])],
        "yaw_rad": r4(sr_yaw),
        "yaw_deg": r2(math.degrees(sr_yaw)),
        "scale": [1.0, 1.0, 1.0],
        "pad_radius_m": 18.0,
        "s_m": 392.0,
        "label_vi": "Showroom Ô Tô Thủ Đức",
        "label_en": "Thu Duc Auto Showroom",
    })

    # 5. hero_metro_suoi_tien: Elevated Metro Line 1 station at s = 490 m, SE flush behind metro_green fence!
    #    GLB X in [-12.80..+11.24], Z in [-44..+44]. Sidewalk outer edge = +23.78m; metro_green fence = +24.20m;
    #    Station centered at lat = +37.50m puts -X edge at +24.70m (0.50m cleanly behind metro_green fence!).
    st_f = cor.sample(490.0, 37.5)
    st_y = r2(st_f["y"])
    heroes.append({
        "id": "hero_metro_suoi_tien",
        "asset": "hero_metro_suoi_tien",
        "asset_type": "hero_metro_suoi_tien",
        "glb_path": ASSET_PATHS["hero_metro_suoi_tien"],
        "pos": [r2(st_f["x"]), st_y, r2(st_f["z"])],
        "yaw_rad": r4(cor.yaw_ml),
        "yaw_deg": r2(math.degrees(cor.yaw_ml)),
        "scale": [1.0, 1.0, 1.0],
        "length_m": 88.0,
        "width_m": 24.04,
        "s_m": 490.0,
        "label_vi": "Ga Metro Bến Xe Suối Tiên",
        "label_en": "Suoi Tien Terminal Metro Station",
    })

    # 6. Five chained hero_metro_viaduct_span spans (GLB length = 32.0m; Z-scale 1.12 -> 35.84m exact pitch):
    #    3 spans sweeping seamlessly from SW (s = 338.5m above Duong So 13 junction) straight into station south
    #    portal (s = 446.0m, lat = +37.5m), plus 2 spans curving clockwise SE/East out of north portal (s = 534.0m)!
    viaduct_specs = [
        # (idx, s_m, lat_m, delta_yaw_deg, sc_z)
        (1, 356.4, 37.5, 0.0, 1.12),    # Directly overhead at Nut Giao Duong So 13 / Xa Lo Ha Noi!
        (2, 392.2, 37.5, 0.0, 1.12),    # Passing in front of red showroom corner
        (3, 428.1, 37.5, 0.0, 1.12),    # Seamless join into South portal of Ga Metro Suoi Tien (446.0m)
        (4, 549.5, 39.8, -14.0, 1.02),  # Exiting North portal (534.0m), curving smoothly clockwise SE/East
        (5, 578.8, 52.8, -34.0, 1.02),  # Sweeping East behind corridor toward Depot Long Binh
    ]
    for idx_v, sv, latv, dyaw_deg, scz_v in viaduct_specs:
        fv = cor.sample(sv, latv)
        vyaw = wrap_pi(cor.yaw_ml + math.radians(dyaw_deg))
        heroes.append({
            "id": f"hero_metro_viaduct_span_{idx_v:02d}",
            "asset": "hero_metro_viaduct_span",
            "asset_type": "hero_metro_viaduct_span",
            "glb_path": ASSET_PATHS["hero_metro_viaduct_span"],
            "pos": [r2(fv["x"]), r2(fv["y"]), r2(fv["z"])],
            "yaw_rad": r4(vyaw),
            "yaw_deg": r2(math.degrees(vyaw)),
            "scale": [1.0, 1.0, scz_v],
            "s_m": r2(sv),
            "label_vi": f"Cầu Cạn Metro Tuyến 1 #{idx_v}",
            "label_en": f"Metro Line 1 Viaduct Span #{idx_v}",
        })

    # 7. hero_gantry_qcvn_km01: Overhead QCVN 80 / 60 / 60 portal gantry at s = 695 m spanning ml_xalo_km01
    #    GLB W = 24.5m (legs at X = +-11.90m seated squarely on the 1.6m express/frontage separators!),
    #    80/60/60 circular speed plates at X = +2.85, +6.05, +9.25m right above the 3 NB express lanes!
    gf = cor.sample(GANTRY_S, 0.0)
    heroes.append({
        "id": "hero_gantry_qcvn_km01",
        "asset": "hero_gantry_qcvn_km01",
        "asset_type": "hero_gantry_qcvn_km01",
        "glb_path": ASSET_PATHS["hero_gantry_qcvn_km01"],
        "pos": [r2(gf["x"]), r2(gf["y"]), r2(gf["z"])],
        "yaw_rad": r4(cor.yaw_ml),
        "yaw_deg": r2(math.degrees(cor.yaw_ml)),
        "scale": [1.0, 1.0, 1.0],
        "span_width_m": 24.5,
        "s_m": GANTRY_S,
        "sign_text_vi": "XA LO HA NOI - QL1A | 80 / 60 KM/H | DONG NAI",
    })

    return heroes


def build_buildings(
    cor: RealCorridorSampler,
    dem: DemSampler,
    edge_idx: EdgeClearanceIndex,
    heroes: list[dict],
    meta: dict,
    rng: random.Random,
) -> tuple[list[dict], list[tuple[float, float, float, float, float]]]:
    """Place authentic, non-repetitive 3D Vietnamese buildings (ZERO city_blocks, ZERO overlaps)."""
    placed: list[dict] = []
    obbs: list[tuple[float, float, float, float, float]] = []
    first_path_emitted: set[str] = set()

    # Seed OBB exclusion list with non-overhead ground heroes
    for h in heroes:
        atype = h["asset"]
        if atype in ("hero_gantry_qcvn_km01", "hero_bxmd_gate", "hero_metro_viaduct_span"):
            continue
        hw, hd = FOOTPRINTS_XZ.get(atype, (16.0, 16.0))
        obbs.append((h["pos"][0], h["pos"][2], hw + 4.0, hd + 4.0, float(h["yaw_rad"])))

    # Protect Metro viaduct pier footprints (X: 5m, Z: 5m centered at each span)
    for h in heroes:
        if h["asset"] == "hero_metro_viaduct_span":
            obbs.append((h["pos"][0], h["pos"][2], 12.0, 36.0, float(h["yaw_rad"])))

    tint_idx = 0

    def try_place(
        cx: float,
        cz: float,
        y_ref: float,
        yaw_rad: float,
        asset: str,
        s_m: float,
        sc_xz: float = 1.0,
        sc_y: float = 1.0,
        min_road_clear: float = 2.6,
        pad_obb: float = 0.8,
        is_skyline: bool = False,
    ) -> bool:
        nonlocal tint_idx
        bw, bd = FOOTPRINTS_XZ[asset]
        ew, ed = bw * sc_xz, bd * sc_xz
        yw = wrap_pi(yaw_rad)

        # Check center & all 4 corners clear of EVERY drivable road edge
        if not is_skyline:
            c0, _ = edge_idx.min_clearance(cx, cz)
            if c0 < min_road_clear + 2.0:
                return False
            for px, pz in obb_corners_xz(cx, cz, ew, ed, yw):
                cp, _ = edge_idx.min_clearance(px, pz)
                if cp < min_road_clear:
                    return False

        cand = (cx, cz, ew, ed, yw)
        for prev in obbs:
            if obb_overlap_sat(cand, prev, pad=pad_obb):
                return False

        y_dem = dem.sample(cx, cz)
        if is_skyline:
            yg = max(WATER_Y_M + 0.5, y_dem - 0.35)
        else:
            yg = y_ref * 0.80 + y_dem * 0.20 - 0.14
            if abs(yg - y_ref) > 1.6:
                yg = y_ref - 0.14
            yg = max(WATER_Y_M + 0.4, yg)

        tint = ST_TINTS[tint_idx % len(ST_TINTS)]
        tint_idx += 1
        item: dict = {
            "asset": asset,
            "asset_type": asset,
            "pos": [r2(cx), r2(yg), r2(cz)],
            "yaw_rad": r4(yw),
            "yaw_deg": r2(math.degrees(yw)),
            "scale": [r2(sc_xz), r2(sc_y), r2(sc_xz)],
            "tint_rgb": [r2(tint[0]), r2(tint[1]), r2(tint[2])],
            "s_m": r2(s_m),
        }
        if asset not in first_path_emitted:
            item["asset_path"] = ASSET_PATHS[asset]
            first_path_emitted.add(asset)
        if is_skyline:
            item["is_skyline"] = True
        placed.append(item)
        obbs.append(cand)
        return True

    # ---- (A) Stop 3-5 NW Residential Neighborhood along song_hanh_left_w (s = 32..828 m, lat = -27.5..-31.5 m) ----
    # Authentic varied Saigon street rhythm: alternating townhouse a/b/c + corner cafes at alley/junction mouths,
    # realistic setbacks, slight scale/yaw variety (NEVER a monotonous flat row!).
    nw_face_yaw = yaw_facing_dir(ML_RIGHT_X, ML_RIGHT_Z)
    se_face_yaw = yaw_facing_dir(-ML_RIGHT_X, -ML_RIGHT_Z)

    # Corner cafes anchoring Nga Ba Thong Nhat (s = 780 m) & urban alley junctions on NW side
    for s_cc, lat_cc in ((195.0, -29.5), (345.0, -29.8), (520.0, -29.5), (655.0, -29.5), (754.0, -30.5), (806.0, -30.5)):
        f = cor.sample(s_cc, lat_cc)
        try_place(
            f["x"], f["z"], f["y"], nw_face_yaw, "kit_vn_corner_cafe", s_cc,
            sc_xz=round(rng.uniform(0.96, 1.04), 2), sc_y=round(rng.uniform(0.96, 1.05), 2),
            min_road_clear=2.6, pad_obb=1.2,
        )

    # Non-repetitive townhouse rhythm along NW frontage (s = 32..828 m, leaving alley/courtyard tree pockets!)
    th_cycle = (
        "kit_vn_townhouse_a",
        "kit_vn_townhouse_b",
        "kit_vn_townhouse_c",
        "kit_vn_townhouse_b",
        "kit_vn_townhouse_a",
        "kit_vn_townhouse_c",
    )
    s_cur = 36.0
    th_i = 0
    while s_cur <= 828.0:
        if abs(s_cur - JCT_2_S) < 28.0:
            s_cur += 14.0
            continue
        asset = th_cycle[th_i % len(th_cycle)]
        # Varied natural setback & slight organic yaw jitter (+-2.2 deg)
        lat_v = -rng.uniform(28.0, 31.8)
        yaw_j = nw_face_yaw + math.radians(rng.uniform(-2.2, 2.2))
        sc_xz = round(rng.uniform(0.95, 1.08), 2)
        sc_y = round(rng.uniform(0.92, 1.12), 2)
        f = cor.sample(s_cur, lat_v)
        if try_place(f["x"], f["z"], f["y"], yaw_j, asset, s_cur, sc_xz, sc_y, min_road_clear=2.6, pad_obb=0.9):
            th_i += 1
            # Occasional 14-18m courtyard / side-alley tree gap every 4 houses for organic depth
            gap = rng.uniform(14.5, 18.5) if (th_i % 4 == 0) else rng.uniform(9.8, 12.6)
            s_cur += gap
        else:
            s_cur += 7.5

    # Second-row recessed NW neighborhood townhouses (lat = -48..-54 m) for real depth behind alleys!
    for s_r2 in range(95, 735, 42):
        if abs(s_r2 - JCT_2_S) < 40.0:
            continue
        asset = th_cycle[(s_r2 // 42) % len(th_cycle)]
        lat_v = -rng.uniform(47.5, 53.5)
        f = cor.sample(float(s_r2), lat_v)
        try_place(
            f["x"], f["z"], f["y"], nw_face_yaw + math.radians(rng.uniform(-3.0, 3.0)),
            asset, float(s_r2), round(rng.uniform(0.96, 1.08), 2), round(rng.uniform(0.94, 1.10), 2),
            min_road_clear=3.0, pad_obb=1.5,
        )

    # ---- (B) sr_thong_nhat_w Cross-Street Buildings (BOTH flanks of 130 m Dong Hoa boulevard) ----
    tn_cps = meta["tn_cps"]
    for side_tn in (-1, 1):
        for idx_t, d_t in enumerate((38.0, 52.0, 68.0, 84.0, 100.0)):
            smp = sample_polyline_at_s(tn_cps, d_t)
            asset = "kit_vn_corner_cafe" if idx_t == 0 else th_cycle[(idx_t + (side_tn + 1)) % len(th_cycle)]
            lat_off = side_tn * (16.2 if asset == "kit_vn_corner_cafe" else rng.uniform(14.6, 16.4))
            px = smp["x"] + smp["rx"] * lat_off
            pz = smp["z"] + smp["rz"] * lat_off
            face_v = (-smp["rx"], -smp["rz"]) if side_tn > 0 else (smp["rx"], smp["rz"])
            try_place(
                px, pz, smp["y"], yaw_facing_dir(face_v[0], face_v[1]),
                asset, JCT_2_S, round(rng.uniform(0.95, 1.05), 2), round(rng.uniform(0.94, 1.08), 2),
                min_road_clear=2.6, pad_obb=1.0,
            )

    # ---- (C) Stop 2 & 3-5 SE Side: Local Houses near Duong So 13 + Steel Depots (Sat Thep Dong Nai) ----
    # 2 authentic Steel / Construction Material Depots on SE frontage past Ga Metro Suoi Tien (Stop 5)
    for s_sd in (645.0, 735.0):
        f = cor.sample(s_sd, 32.5)
        try_place(
            f["x"], f["z"], f["y"], se_face_yaw, "kit_vn_shop_steel_depot", s_sd,
            sc_xz=1.0, sc_y=1.0, min_road_clear=2.8, pad_obb=1.5,
        )

    # SE commercial storefronts & townhouses between s = 40..280m (SW of Duong So 13) & s = 580..835m
    se_spots = [
        (55.0, 30.5, "kit_vn_townhouse_b"),
        (72.0, 30.0, "kit_vn_townhouse_c"),
        (92.0, 31.0, "kit_vn_townhouse_a"),
        (115.0, 30.5, "kit_vn_corner_cafe"),
        (140.0, 31.0, "kit_vn_townhouse_b"),
        (165.0, 30.0, "kit_vn_townhouse_c"),
        (205.0, 31.0, "kit_vn_townhouse_a"),
        (230.0, 30.5, "kit_vn_townhouse_c"),
        (260.0, 31.0, "kit_vn_corner_cafe"),
        (588.0, 30.5, "kit_vn_corner_cafe"),
        (612.0, 30.0, "kit_vn_townhouse_c"),
        (676.0, 30.0, "kit_vn_townhouse_a"),
        (696.0, 30.5, "kit_vn_townhouse_c"),
        (764.0, 30.5, "kit_vn_corner_cafe"),
        (806.0, 30.5, "kit_vn_townhouse_c"),
    ]
    for s_se, lat_se, asset_se in se_spots:
        f = cor.sample(s_se, lat_se)
        try_place(
            f["x"], f["z"], f["y"], se_face_yaw + math.radians(rng.uniform(-1.8, 1.8)),
            asset_se, s_se, round(rng.uniform(0.96, 1.05), 2), round(rng.uniform(0.95, 1.08), 2),
            min_road_clear=2.6, pad_obb=1.1,
        )

    # Local 1-2 story houses near Duong So 13 / Xa Lo Ha Noi junction (SW flank of Duong So 13)
    for d_d13, atype_d13 in ((112.0, "kit_vn_townhouse_c"), (134.0, "kit_vn_townhouse_a"), (156.0, "kit_vn_townhouse_b")):
        smp = sample_polyline_at_s(meta["ds13_cps"], d_d13)
        px = smp["x"] - smp["rx"] * 18.0
        pz = smp["z"] - smp["rz"] * 18.0
        try_place(
            px, pz, smp["y"], yaw_facing_dir(smp["rx"], smp["rz"]),
            atype_d13, 270.0, 0.98, 0.96, min_road_clear=2.8, pad_obb=1.2,
        )

    # ---- (D) Stop 6 (s = 840..1,015 m): 4 kit_vn_machinery_yard Compounds (Bai 68) on BOTH Flanks ----
    # Interspersed with weathered suburban kit_vn_townhouse_c houses!
    yard_specs = [
        (868.0, 36.5, se_face_yaw),    # SE Yard #1 (Bai Co Gioi 68)
        (952.0, 36.5, se_face_yaw),    # SE Yard #2
        (878.0, -36.5, nw_face_yaw),   # NW Yard #3
        (962.0, -36.5, nw_face_yaw),   # NW Yard #4
    ]
    for s_yd, lat_yd, yaw_yd in yard_specs:
        f = cor.sample(s_yd, lat_yd)
        ok = try_place(f["x"], f["z"], f["y"], yaw_yd, "kit_vn_machinery_yard", s_yd, 1.0, 1.0, min_road_clear=3.0, pad_obb=1.6)
        if not ok:
            raise AssertionError(f"Failed placing required kit_vn_machinery_yard at s={s_yd}, lat={lat_yd}")

    for s_sub, lat_sub, yaw_sub in (
        (838.0, 31.5, se_face_yaw),
        (910.0, 32.0, se_face_yaw),
        (992.0, 32.5, se_face_yaw),
        (842.0, -31.5, nw_face_yaw),
        (920.0, -32.0, nw_face_yaw),
        (996.0, -33.0, nw_face_yaw),
    ):
        f = cor.sample(s_sub, lat_sub)
        try_place(
            f["x"], f["z"], f["y"], yaw_sub, "kit_vn_townhouse_c", s_sub,
            round(rng.uniform(0.95, 1.05), 2), round(rng.uniform(0.90, 1.02), 2),
            min_road_clear=2.8, pad_obb=1.4,
        )

    # ---- (E) 4 Real 3D High-Rise Apartment Towers (165..260 m out in NE/NW Skyline, step_35 & step_94!) ----
    skyline_specs = [
        (540.0, -185.0, nw_face_yaw + math.radians(15.0), 1.05, 1.12),
        (690.0, -215.0, nw_face_yaw - math.radians(10.0), 1.00, 1.24),
        (865.0, -195.0, nw_face_yaw + math.radians(22.0), 1.08, 1.18),
        (970.0, 225.0, se_face_yaw - math.radians(18.0), 1.02, 1.15),
    ]
    for s_hr, lat_hr, yaw_hr, sxz_hr, sy_hr in skyline_specs:
        f = cor.sample(s_hr, lat_hr)
        ok = try_place(
            f["x"], f["z"], f["y"], yaw_hr, "kit_vn_highrise_tower", s_hr,
            sxz_hr, sy_hr, min_road_clear=40.0, pad_obb=8.0, is_skyline=True,
        )
        if not ok:
            raise AssertionError(f"Failed placing skyline kit_vn_highrise_tower at s={s_hr}, lat={lat_hr}")

    return placed, obbs


def build_traffic_and_street_props(
    cor: RealCorridorSampler,
    dem: DemSampler,
    edge_idx: EdgeClearanceIndex,
    heroes: list[dict],
    building_obbs: list[tuple[float, float, float, float, float]],
    meta: dict,
) -> tuple[list[dict], list[dict], list[dict], list[dict], list[dict], dict]:
    """Build BEFORE-intersection countdown traffic lights, lamps, utility poles, overhead wires,
    parked coaches, roadwork barriers, crosswalks, median_breaks, fences, retaining_walls & road_details."""
    props: list[dict] = []
    first_path_emitted: set[str] = set()

    def add_prop(asset: str, x: float, y: float, z: float, yaw_rad: float, s_m: float, extra: dict | None = None) -> None:
        yw = wrap_pi(yaw_rad)
        item: dict = {
            "asset": asset,
            "asset_type": asset,
            "prop_type": asset,
            "pos": [r2(x), r2(y), r2(z)],
            "yaw_rad": r4(yw),
            "yaw_deg": r2(math.degrees(yw)),
            "s_m": r2(s_m),
        }
        if asset not in first_path_emitted:
            item["asset_path"] = ASSET_PATHS[asset]
            first_path_emitted.add(asset)
        if extra:
            item.update(extra)
        props.append(item)

    # -----------------------------------------------------------------------
    # 1. Explicit Median Breaks (40m open breaks at BOTH signalized intersections + turnaround!)
    # -----------------------------------------------------------------------
    median_breaks = [
        {"s_start_m": 325.0, "s_end_m": 365.0},
        {"s_start_m": 760.0, "s_end_m": 800.0},
        {"s_start_m": 1000.0, "s_end_m": 1050.0},
    ]

    # -----------------------------------------------------------------------
    # 2. Open-Median Zebra Crosswalks (south & north of BOTH intersections + frontage approaches)
    # -----------------------------------------------------------------------
    crosswalks = [
        {"edge_id": "ml_xalo_km01", "s_m": 330.0, "width_m": 22.6, "length_m": 3.6, "skip_median": False},
        {"edge_id": "ml_xalo_km01", "s_m": 360.0, "width_m": 22.6, "length_m": 3.6, "skip_median": False},
        {"edge_id": "ml_xalo_km01", "s_m": 765.0, "width_m": 22.6, "length_m": 3.6, "skip_median": False},
        {"edge_id": "ml_xalo_km01", "s_m": 795.0, "width_m": 22.6, "length_m": 3.6, "skip_median": False},
        {"edge_id": "ml_xalo_km01", "s_m": 765.0, "lateral_m": 16.6, "width_m": 7.4, "length_m": 3.6, "skip_median": False},
        {"edge_id": "ml_xalo_km01", "s_m": 795.0, "lateral_m": -16.6, "width_m": 7.4, "length_m": 3.6, "skip_median": False},
    ]

    # -----------------------------------------------------------------------
    # 3. QCVN 41:2019 BEFORE-Intersection Animated Countdown Traffic Lights (CRITICAL FOUNDER RULE!)
    #    prop_vn_traffic_light.glb: mast at X=0, arm reaches along local -X (reach_X = -5.2m),
    #    LED countdown lenses face local +Z.
    #    - NB (+s approach, lat > 0, pole BEFORE jct): yaw = yaw_ml
    #        => local -X = -right (reaches inward over NB lanes!)
    #        => local +Z = -fwd   (faces squarely into approaching +s driver!)
    #    - SB (-s approach, lat < 0, pole BEFORE jct): yaw = wrap_pi(yaw_ml + pi)
    #        => local -X = +right (reaches inward over SB lanes!)
    #        => local +Z = +fwd   (faces squarely into approaching -s driver!)
    #    Express separator sits at lat = [11.30..12.90], so lat = +-11.60m sits cleanly 0.30m outside
    #    express asphalt (0 collider overlap!) and arm reaches +-6.40..+-11.60m over approaching lanes.
    #    Outer frontage curb sits at lat = +-20.30m, so lat = +-20.65m sits cleanly 0.35m on sidewalk!
    # -----------------------------------------------------------------------
    traffic_light_specs = [
        # (s_pole, lat_pole, direction, junction_s, stop_line_s, phase_s, lane_group)
        (325.0, 11.60, "nb", JCT_1_S, 326.0, 0.0, "express"),
        (365.0, -11.60, "sb", JCT_1_S, 364.0, 0.0, "express"),
        (760.0, 11.60, "nb", JCT_2_S, 761.0, 14.0, "express"),
        (760.0, 20.65, "nb", JCT_2_S, 761.0, 14.0, "frontage_se"),
        (800.0, -11.60, "sb", JCT_2_S, 799.0, 14.0, "express"),
        (800.0, -20.65, "sb", JCT_2_S, 799.0, 14.0, "frontage_nw"),
    ]
    for s_tl, lat_tl, dir_tl, jct_s, sl_s, phase_s, lgrp in traffic_light_specs:
        ft = cor.sample(s_tl, lat_tl)
        yaw_tl = cor.yaw_ml if dir_tl == "nb" else wrap_pi(cor.yaw_ml + math.pi)
        add_prop(
            "prop_vn_traffic_light",
            ft["x"], ft["y"], ft["z"],
            yaw_tl, s_tl,
            {
                "phase_offset_s": r2(phase_s),
                "junction_s_m": r2(jct_s),
                "stop_line_s_m": r2(sl_s),
                "approach_dir": dir_tl,
                "lane_group": lgrp,
                "lat_m": r2(lat_tl),
            },
        )

    # -----------------------------------------------------------------------
    # 4. Stop 1: 6 prop_vn_parked_coach in Angled Herringbone Bays at BXMD Moi
    #    Strictly >= 18m clear of player spawn (s_ml=86, lat=98) & open center travel lane!
    # -----------------------------------------------------------------------
    ay = meta["apron_y"]
    ap_lat = meta["apron_lat"]
    coach_bays = [
        (66.0, ap_lat + 7.2, -32.0),
        (134.0, ap_lat + 7.2, -32.0),
        (146.0, ap_lat + 7.2, -32.0),
        (68.0, ap_lat - 7.2, 32.0),
        (132.0, ap_lat - 7.2, 32.0),
        (144.0, ap_lat - 7.2, 32.0),
    ]
    for sc, lc, ang_deg in coach_bays:
        cx, cz = cor.xz(sc, lc)
        add_prop(
            "prop_vn_parked_coach",
            cx, ay, cz,
            wrap_pi(cor.yaw_ml + math.radians(ang_deg)),
            sc,
            {"in_terminal_bay": True},
        )

    # -----------------------------------------------------------------------
    # 5. Street Lamps:
    #    - prop_vn_lamp_y_arm along duong_so_13_exit divider & ml_xalo_km01 central median (skipping breaks/gantry!)
    #    - prop_vn_lamp_single_curved along Ga Metro Suoi Tien SE sidewalk & Stop 6 Binh An outer shoulders!
    # -----------------------------------------------------------------------
    # 5a. Y-arm double streetlamps along duong_so_13_exit divider
    for d_l in (56.0, 92.0, 128.0, 164.0):
        smp = sample_polyline_at_s(meta["ds13_cps"], d_l)
        add_prop("prop_vn_lamp_y_arm", smp["x"], smp["y"], smp["z"], smp["yaw"], 156.0 + d_l, {"on_median": True})

    # 5b. Tall Y-arm double highway lamps along ml_xalo_km01 central median (every 42 m, clear of breaks & gantry)
    s_l = 35.0
    while s_l <= 985.0:
        in_brk = any((b["s_start_m"] - 6.0) <= s_l <= (b["s_end_m"] + 6.0) for b in median_breaks)
        if not in_brk and abs(s_l - GANTRY_S) >= 16.0:
            fl = cor.sample(s_l, 0.0)
            add_prop("prop_vn_lamp_y_arm", fl["x"], fl["y"], fl["z"], cor.yaw_ml, s_l, {"on_median": True})
        s_l += 42.0

    # 5c. Navy/galvanized single-arm curved lamps along Ga Metro Suoi Tien SE sidewalk (step_67/74)
    #     and along Stop 6 Binh An outer shoulders (step_112), arm reaching inward (-X) over frontage road!
    for s_c in range(380, 645, 32):
        fc = cor.sample(float(s_c), 21.3)
        add_prop("prop_vn_lamp_single_curved", fc["x"], fc["y"] + 0.12, fc["z"], cor.yaw_ml, float(s_c))

    for s_c in range(820, 975, 36):
        fc_e = cor.sample(float(s_c), 21.4)
        add_prop("prop_vn_lamp_single_curved", fc_e["x"], fc_e["y"], fc_e["z"], cor.yaw_ml, float(s_c))
        fc_w = cor.sample(float(s_c), -21.4)
        add_prop("prop_vn_lamp_single_curved", fc_w["x"], fc_w["y"], fc_w["z"], wrap_pi(cor.yaw_ml + math.pi), float(s_c))

    # -----------------------------------------------------------------------
    # 6. Roadwork Barriers Closing:
    #    - Far end of sr_thong_nhat_w (3 solid barriers at lat = -3.0, 0.0, +3.0)
    #    - Mainline forward closure past s = 1,050 m ("CONG TRUONG PHIA TRUOC", 3 solid barriers)
    #    - South entry closure at s = 10 m on ml_xalo_km01 & frontage roads (prevent driving into south void)
    # -----------------------------------------------------------------------
    tn_bar = sample_polyline_at_s(meta["tn_cps"], meta["tn_len"] - 10.0)
    for lb in (-3.0, 0.0, 3.0):
        add_prop(
            "prop_vn_roadwork_barrier",
            tn_bar["x"] + tn_bar["rx"] * lb,
            tn_bar["y"],
            tn_bar["z"] + tn_bar["rz"] * lb,
            tn_bar["yaw"],
            JCT_2_S,
            {"blocks_closed_arm": True, "stub_edge_id": "sr_thong_nhat_w"},
        )

    # North Stage 1 frontier roadwork wall at s = 1,042.0 m (5 solid 4.0m barriers = 20.0m wall across ml_xalo_km01,
    # keeping the sweeping lat = +-20.5m km01_turnaround_loop bulb 100% clear!)
    for lb in (-8.0, -4.0, 0.0, 4.0, 8.0):
        fb = cor.sample(1042.0, lb)
        add_prop(
            "prop_vn_roadwork_barrier",
            fb["x"], fb["y"], fb["z"],
            cor.yaw_ml, 1042.0,
            {"blocks_closed_arm": True, "stub_edge_id": "ml_xalo_km01"},
        )

    # South corridor entry closure at s = 8.0 m (expressway + frontage roads)
    for lb in (-16.6, -5.0, 0.0, 5.0, 16.6):
        fb = cor.sample(8.0, lb)
        add_prop(
            "prop_vn_roadwork_barrier",
            fb["x"], fb["y"], fb["z"],
            wrap_pi(cor.yaw_ml + math.pi), 8.0,
            {"blocks_closed_arm": True, "stub_edge_id": "south_boundary"},
        )

    # -----------------------------------------------------------------------
    # 7. Continuous VN Utility Poles & Sagging Overhead Power/Telecom Wires
    # -----------------------------------------------------------------------
    pole_groups: dict[str, list[tuple[float, float, float, float]]] = {}

    def try_add_pole(gid: str, along_key: float, px: float, py: float, pz: float, yaw_r: float, s_m: float) -> bool:
        ec, _ = edge_idx.min_clearance(px, pz)
        if ec < 1.6:
            return False
        # Avoid clipping any traffic light, lamp, or building
        for p in props:
            if p["asset"] in ("prop_vn_traffic_light", "prop_vn_lamp_single_curved", "prop_vn_utility_pole"):
                if math.hypot(px - p["pos"][0], pz - p["pos"][2]) < 4.5:
                    return False
        for bx, bz, bw, bd, byaw in building_obbs:
            if obb_overlap_sat((px, pz, 1.2, 1.2, 0.0), (bx, bz, bw, bd, byaw), pad=0.6):
                return False
        add_prop("prop_vn_utility_pole", px, py, pz, yaw_r, s_m)
        pole_groups.setdefault(gid, []).append((along_key, px, py, pz))
        return True

    # 7a. Duong So 13 SE sidewalk utility poles (in front of hospital fence)
    for d_p in (60.0, 96.0, 132.0, 168.0):
        smp = sample_polyline_at_s(meta["ds13_cps"], d_p)
        px = smp["x"] + smp["rx"] * 9.8
        pz = smp["z"] + smp["rz"] * 9.8
        try_add_pole("ds13_se", d_p, px, smp["y"], pz, smp["yaw"], 156.0 + d_p)

    # 7b. Xa Lo Ha Noi SE frontage outer sidewalk (lat = +22.4m, SW of Metro + NE of Metro -> Binh An)
    for s_lo, s_hi, gid in ((36.0, 290.0, "xlhn_se_sw"), (575.0, 965.0, "xlhn_se_ne")):
        s_p = s_lo
        while s_p <= s_hi:
            if abs(s_p - JCT_2_S) >= 24.0:
                fp = cor.sample(s_p, 22.4)
                try_add_pole(gid, s_p, fp["x"], fp["y"], fp["z"], cor.yaw_ml, s_p)
            s_p += 42.0

    # 7c. Xa Lo Ha Noi NW frontage outer sidewalk (lat = -22.4m, full corridor skipping Thong Nhat mouth)
    for s_lo, s_hi, gid in ((36.0, 742.0, "xlhn_nw_sw"), (818.0, 965.0, "xlhn_nw_ne")):
        s_p = s_lo
        while s_p <= s_hi:
            fp = cor.sample(s_p, -22.4)
            try_add_pole(gid, s_p, fp["x"], fp["y"], fp["z"], wrap_pi(cor.yaw_ml + math.pi), s_p)
            s_p += 42.0

    # Connect consecutive poles in each group with sagging MV power + VN telecom cable bundles
    overhead_wires: list[dict] = []
    for gid, plist in pole_groups.items():
        plist.sort(key=lambda t: t[0])
        for i in range(len(plist) - 1):
            _, x0, y0, z0 = plist[i]
            _, x1, y1, z1 = plist[i + 1]
            dist = math.hypot(x1 - x0, z1 - z0)
            if not (15.0 <= dist <= 65.0):
                continue
            # Ensure span stays strictly outside every road carriageway
            span_ok = True
            for u in (0.25, 0.50, 0.75):
                mx = x0 + (x1 - x0) * u
                mz = z0 + (z1 - z0) * u
                if edge_idx.min_clearance(mx, mz)[0] < 1.0:
                    span_ok = False
                    break
            if not span_ok:
                continue
            overhead_wires.append({
                "mode": "pole_span",
                "bundle": True,
                "p0": [r2(x0), r2(y0), r2(z0)],
                "p1": [r2(x1), r2(y1), r2(z1)],
                "sag_m": r2(clamp(dist * 0.016, 0.35, 0.90)),
            })

    # -----------------------------------------------------------------------
    # 8. Authentic Compound Perimeter Fences (bxmd_fence, hospital_blue, metro_green, yard_zinc)
    # -----------------------------------------------------------------------
    fences: list[dict] = []

    def add_fence(kind: str, pts_xz: list[tuple[float, float]], height_m: float, y_ovr: float | None = None) -> None:
        pts_r = [[r2(p[0]), r2(p[1])] for p in pts_xz]
        # Verify clearance to all roads (>= 1.8m)
        for i in range(len(pts_r) - 1):
            ax, az = pts_r[i]
            bx, bz = pts_r[i + 1]
            n_chk = max(2, int(math.ceil(math.hypot(bx - ax, bz - az) / 4.0)))
            for k in range(n_chk + 1):
                u = k / float(n_chk)
                ec, hit = edge_idx.min_clearance(ax + (bx - ax) * u, az + (bz - az) * u)
                if ec < 1.8:
                    raise AssertionError(f"Fence '{kind}' too close to edge '{hit}': clearance={ec:.2f}m (< 1.8m)")
        entry: dict = {
            "kind": kind,
            "points_xz": pts_r,
            "height_m": r2(height_m),
            "collidable": True,
        }
        if y_ovr is not None:
            entry["y_override"] = r2(y_ovr)
        fences.append(entry)

    # 8a. bxmd_fence wrapping BXMD Moi compound & opening cleanly ONLY at hero_bxmd_gate (|X| = +-10.8m)
    gs = meta["gate_sample"]
    gate_l = (gs["x"] - gs["rx"] * 10.8, gs["z"] - gs["rz"] * 10.8)
    gate_r = (gs["x"] + gs["rx"] * 10.8, gs["z"] + gs["rz"] * 10.8)
    bxmd_ring = [
        gate_l,
        cor.xz(156.0, ap_lat - 18.0),
        cor.xz(108.0, ap_lat - 18.0),
        cor.xz(40.0, ap_lat - 18.0),
        cor.xz(40.0, ap_lat + 38.0),
        cor.xz(108.0, ap_lat + 38.0),
        cor.xz(174.0, ap_lat + 38.0),
        gate_r,
    ]
    add_fence("bxmd_fence", bxmd_ring, height_m=2.25, y_ovr=ay)

    # 8b. hospital_blue corrugated campus perimeter fence along SE side of duong_so_13_exit (in front of BV Ung Buou)
    hosp_pts: list[tuple[float, float]] = []
    for d_h in (78.0, 102.0, 126.0, 150.0, 174.0):
        smp = sample_polyline_at_s(meta["ds13_cps"], d_h)
        hosp_pts.append((smp["x"] + smp["rx"] * 12.2, smp["z"] + smp["rz"] * 12.2))
    add_fence("hospital_blue", hosp_pts, height_m=2.40)

    # 8c. metro_green corrugated plinth fence flush behind SE frontage sidewalk along Ga Metro Suoi Tien (step_67/74)
    #     Sidewalk outer edge is +23.78m; metro_green sits at +24.20m; station -X wall sits at +24.70m!
    metro_fence_pts = [cor.xz(s_f, 24.2) for s_f in (436.0, 463.0, 490.0, 517.0, 544.0)]
    add_fence("metro_green", metro_fence_pts, height_m=2.20)

    # 8d. yard_zinc corrugated-zinc walls framing Stop 6 machinery yards (Bai 68) on BOTH flanks (leaving gate gaps!)
    yard_wall_spans = [
        (842.0, 858.0, 24.4),
        (878.0, 940.0, 24.4),
        (964.0, 990.0, 24.4),
        (846.0, 868.0, -24.4),
        (888.0, 950.0, -24.4),
        (974.0, 995.0, -24.4),
    ]
    for s0_y, s1_y, lat_y in yard_wall_spans:
        add_fence("yard_zinc", [cor.xz(s0_y, lat_y), cor.xz(0.5 * (s0_y + s1_y), lat_y), cor.xz(s1_y, lat_y)], height_m=2.40)

    # -----------------------------------------------------------------------
    # 9. Ham Chui BXMD Precast MSE Concrete Curved-Relief Retaining Walls (s = 415..555 m, step_86!)
    #    Uses exact StreetDetailMesher.gd Rev 4 schema: pts = [[x, y, z, h], ...], has_railing = true!
    #    Centered at lat = +-12.10m on the 1.60m separator between ml_xalo_km01 (+-11.30m) and
    #    song_hanh frontage (+-12.90m) -> 0.55m clear of BOTH carriageways, smoothly tapering 0.85 -> 2.35 -> 0.85m!
    # -----------------------------------------------------------------------
    retaining_walls: list[dict] = []
    for side_rw, rw_id in ((1, "ham_chui_mse_se"), (-1, "ham_chui_mse_nw")):
        lat_rw = side_rw * 12.10
        rw_pts4: list[list[float]] = []
        rw_xz: list[list[float]] = []
        n_rw = 14
        for k in range(n_rw + 1):
            u = k / float(n_rw)
            sk = 415.0 + (555.0 - 415.0) * u
            taper = min(smoothstep((sk - 415.0) / 18.0), smoothstep((555.0 - sk) / 18.0))
            hk = 0.85 + 1.50 * taper
            f = cor.sample(sk, lat_rw)
            rw_pts4.append([r2(f["x"]), r2(f["y"]), r2(f["z"]), r2(hk)])
            rw_xz.append([r2(f["x"]), r2(f["z"])])
        retaining_walls.append({
            "id": rw_id,
            "kind": "mse_concrete",
            "s_start_m": 415.0,
            "s_end_m": 555.0,
            "side": side_rw,
            "height_m": 2.35,
            "thickness_m": 0.50,
            "has_railing": True,
            "y_anchor": "base",
            "collidable": True,
            "pts": rw_pts4,
            "points_xz": rw_xz,
        })

    # -----------------------------------------------------------------------
    # 10. Road Details (lane_arrows, stop_lines, box_junctions, bay_markings, storm_grates)
    # -----------------------------------------------------------------------
    lane_arrows: list[dict] = []
    # Ahead of Intersection 1 (s = 345m) & Intersection 2 (s = 780m), both NB (+s) and SB (-s) approaches!
    arrow_specs = [
        # Intersection 1 NB (s = 308m) & SB (s = 382m)
        (308.0, 2.55, cor.yaw_ml, "straight"),
        (308.0, 6.05, cor.yaw_ml, "straight"),
        (308.0, 9.55, cor.yaw_ml, "straight_right"),
        (308.0, 16.60, cor.yaw_ml, "straight_right"),
        (382.0, -2.55, wrap_pi(cor.yaw_ml + math.pi), "left"),
        (382.0, -6.05, wrap_pi(cor.yaw_ml + math.pi), "straight"),
        (382.0, -9.55, wrap_pi(cor.yaw_ml + math.pi), "straight"),
        # Intersection 2 NB (s = 742m) & SB (s = 818m)
        (742.0, 2.55, cor.yaw_ml, "left"),
        (742.0, 6.05, cor.yaw_ml, "straight"),
        (742.0, 9.55, cor.yaw_ml, "straight"),
        (742.0, 16.60, cor.yaw_ml, "straight"),
        (818.0, -2.55, wrap_pi(cor.yaw_ml + math.pi), "straight"),
        (818.0, -6.05, wrap_pi(cor.yaw_ml + math.pi), "straight"),
        (818.0, -9.55, wrap_pi(cor.yaw_ml + math.pi), "straight_right"),
        (818.0, -16.60, wrap_pi(cor.yaw_ml + math.pi), "straight_right"),
    ]
    for sa, la, ya, ka in arrow_specs:
        fa = cor.sample(sa, la)
        lane_arrows.append({"pos": [r2(fa["x"]), r2(fa["y"]), r2(fa["z"])], "yaw_rad": r4(ya), "kind": ka})

    # White stop_lines aligned 1:1 with our 6 BEFORE-intersection traffic light poles (s = 326, 364, 761, 799m!)
    stop_lines: list[dict] = []
    stop_specs = [
        (326.0, 5.90, 10.2, cor.yaw_ml),
        (364.0, -5.90, 10.2, wrap_pi(cor.yaw_ml + math.pi)),
        (761.0, 5.90, 10.2, cor.yaw_ml),
        (761.0, 16.60, 6.8, cor.yaw_ml),
        (799.0, -5.90, 10.2, wrap_pi(cor.yaw_ml + math.pi)),
        (799.0, -16.60, 6.8, wrap_pi(cor.yaw_ml + math.pi)),
    ]
    for ssl, lsl, wsl, ysl in stop_specs:
        fsl = cor.sample(ssl, lsl)
        stop_lines.append({
            "pos": [r2(fsl["x"]), r2(fsl["y"]), r2(fsl["z"])],
            "yaw_rad": r4(ysl),
            "w": r2(wsl),
            "s_m": r2(ssl),
        })

    # Yellow hatched box junctions at BOTH signalized intersections
    box_junctions: list[dict] = []
    for s_bj in (JCT_1_S, JCT_2_S):
        fbj = cor.sample(s_bj, 0.0)
        box_junctions.append({
            "pos": [r2(fbj["x"]), r2(fbj["y"]), r2(fbj["z"])],
            "yaw_rad": r4(cor.yaw_ml),
            "w": 21.4,
            "l": 16.0,
        })

    # Herringbone bus bays on bxmd_moi_apron
    ap_bay_yaw = yaw_from_tangent(ML_RIGHT_X, ML_RIGHT_Z)
    tb_x, tb_z = cor.xz(108.0, ap_lat + 7.2)
    hb_x, hb_z = cor.xz(108.0, ap_lat - 7.2)
    bay_markings = [
        {"pos": [r2(tb_x), r2(ay), r2(tb_z)], "yaw_rad": r4(ap_bay_yaw), "w": 84.0, "l": 7.6},
        {"pos": [r2(hb_x), r2(ay), r2(hb_z)], "yaw_rad": r4(wrap_pi(ap_bay_yaw + math.pi)), "w": 84.0, "l": 7.6},
    ]

    # Storm grates along outer curbs of expressway & frontage roads (skipping intersection openings!)
    storm_grates: list[dict] = []
    for s_g in range(45, 975, 48):
        sf = float(s_g)
        if abs(sf - JCT_1_S) < 25.0 or abs(sf - JCT_2_S) < 25.0:
            continue
        for lg in (-19.9, -10.9, 10.9, 19.9):
            fg = cor.sample(sf, lg)
            storm_grates.append({"pos": [r2(fg["x"]), r2(fg["y"]), r2(fg["z"])], "yaw_rad": r4(cor.yaw_ml)})

    road_details = {
        "lane_arrows": lane_arrows,
        "stop_lines": stop_lines,
        "box_junctions": box_junctions,
        "bay_markings": bay_markings,
        "storm_grates": storm_grates,
    }
    return props, crosswalks, median_breaks, overhead_wires, fences, {"retaining_walls": retaining_walls, "road_details": road_details}


def build_foliage(
    cor: RealCorridorSampler,
    dem: DemSampler,
    edge_idx: EdgeClearanceIndex,
    building_obbs: list[tuple[float, float, float, float, float]],
    props: list[dict],
    meta: dict,
    rng: random.Random,
) -> list[dict]:
    """Place lush multi-tier 3D tropical trees & ornamental shrubs (BXMD + residential + dense backdrop)."""
    foliage: list[dict] = []
    first_path_emitted: set[str] = set()

    def try_add(
        x: float,
        z: float,
        y_ref: float,
        asset: str,
        s_m: float,
        min_road_clear: float = 2.6,
        min_tree_sp: float = 5.0,
        sc_lo: float = 0.88,
        sc_hi: float = 1.22,
        ignore_building_pad: float = 0.8,
        y_exact: float | None = None,
    ) -> bool:
        ec, _ = edge_idx.min_clearance(x, z)
        if ec < min_road_clear:
            return False
        for bx, bz, bw, bd, byaw in building_obbs:
            if obb_overlap_sat((x, z, 2.2, 2.2, 0.0), (bx, bz, bw, bd, byaw), pad=ignore_building_pad):
                return False
        for p in props:
            if p["asset"] in ("prop_vn_traffic_light", "prop_vn_utility_pole", "prop_vn_lamp_single_curved"):
                if math.hypot(x - p["pos"][0], z - p["pos"][2]) < 3.2:
                    return False
        for prev in foliage:
            if math.hypot(x - prev["pos"][0], z - prev["pos"][2]) < min_tree_sp:
                return False

        if y_exact is not None:
            yg = y_exact
        else:
            y_dem = dem.sample(x, z)
            yg = y_ref if ec < 10.0 else (y_ref * 0.45 + y_dem * 0.55)
            yg = max(WATER_Y_M + 0.35, yg)
        sc = round(rng.uniform(sc_lo, sc_hi), 2)
        sy = round(sc * rng.uniform(0.92, 1.12), 2)
        yw = wrap_pi(rng.uniform(-math.pi, math.pi))
        item: dict = {
            "asset": asset,
            "asset_type": asset,
            "pos": [r2(x), r2(yg), r2(z)],
            "yaw_rad": r4(yw),
            "yaw_deg": r2(math.degrees(yw)),
            "scale": [sc, sy, sc],
            "s_m": r2(s_m),
        }
        if asset not in first_path_emitted:
            item["asset_path"] = ASSET_PATHS[asset]
            first_path_emitted.add(asset)
        foliage.append(item)
        return True

    # ---- (1) Stop 1: BXMD Moi Landscaped Plaza (16 shrub_vn_conical_bxmd + 8 tree_vn_oil_shade + 6 tree_vn_royal_palm) ----
    ay = meta["apron_y"]
    ap_lat = meta["apron_lat"]
    # Exact 16 neat ornamental conical shrubs framing the NW front median border of BXMD Moi apron
    conical_placed = 0
    for i in range(16):
        s_sh = 60.0 + i * 6.0
        x, z = cor.xz(s_sh, ap_lat - 14.8)
        if try_add(x, z, ay, "shrub_vn_conical_bxmd", s_sh, min_road_clear=2.0, min_tree_sp=3.2, sc_lo=0.92, sc_hi=1.08, y_exact=ay):
            conical_placed += 1
    assert conical_placed == 16, f"Expected 16 shrub_vn_conical_bxmd at BXMD Moi, got {conical_placed}"

    # 8 straight-trunked tropical oil shade trees framing BXMD Moi courtyard & perimeter (clear of 76.4m terminal & 24m apron!)
    bxmd_shade_coords = [
        (43.0, ap_lat - 12.0),
        (43.0, ap_lat + 2.0),
        (43.0, ap_lat + 16.0),
        (54.0, ap_lat + 28.0),
        (162.0, ap_lat + 28.0),
        (170.0, ap_lat + 18.0),
        (76.0, ap_lat - 23.0),
        (134.0, ap_lat - 23.0),
    ]
    bxmd_shade_ok = 0
    for sc_s, lc_s in bxmd_shade_coords:
        x, z = cor.xz(sc_s, lc_s)
        if try_add(x, z, ay, "tree_vn_oil_shade", sc_s, min_road_clear=2.6, min_tree_sp=5.5, y_exact=ay):
            bxmd_shade_ok += 1
    assert bxmd_shade_ok == 8, f"Expected 8 BXMD tree_vn_oil_shade, got {bxmd_shade_ok}"

    # 6 graceful royal palms flanking BXMD Moi terminal entrance & exit plaza (clear of 76.4m terminal!)
    bxmd_palm_coords = [
        (60.0, ap_lat + 20.0),
        (156.0, ap_lat + 20.0),
        (62.0, ap_lat - 22.0),
        (106.0, ap_lat - 22.0),
        (150.0, ap_lat - 22.0),
        (198.0, ap_lat + 15.0),
    ]
    bxmd_palm_ok = 0
    for sc_p, lc_p in bxmd_palm_coords:
        x, z = cor.xz(sc_p, lc_p)
        if try_add(x, z, ay, "tree_vn_royal_palm", sc_p, min_road_clear=2.6, min_tree_sp=5.0, y_exact=ay):
            bxmd_palm_ok += 1
    assert bxmd_palm_ok == 6, f"Expected 6 BXMD tree_vn_royal_palm, got {bxmd_palm_ok}"

    # ---- (2) Stop 2: Duong So 13 Landscaped Flanks & Hospital Campus Trees ----
    for d_t in (46.0, 74.0, 104.0, 134.0, 162.0):
        smp = sample_polyline_at_s(meta["ds13_cps"], d_t)
        # NW green flank
        x1, z1 = smp["x"] - smp["rx"] * 12.0, smp["z"] - smp["rz"] * 12.0
        try_add(x1, z1, smp["y"], "tree_vn_oil_shade" if int(d_t) % 2 == 0 else "tree_vn_royal_palm", 156.0 + d_t, min_road_clear=3.0)
        # Behind hospital blue fence on SE flank
        x2, z2 = smp["x"] + smp["rx"] * 16.5, smp["z"] + smp["rz"] * 16.5
        try_add(x2, z2, smp["y"], "tree_vn_oil_shade", 156.0 + d_t, min_road_clear=3.0)

    # ---- (3) Stop 3-5: NW Residential Courtyard Shade Trees & Bougainvillea + SE Avenue Trees ----
    for s_t in range(42, 832, 24):
        sf = float(s_t)
        if abs(sf - JCT_2_S) < 22.0:
            continue
        f_nw = cor.sample(sf, -23.4)
        # Alternate shade trees and vibrant bougainvillea tucked along residential courtyards
        if (s_t // 24) % 3 == 0:
            try_add(f_nw["x"], f_nw["z"], f_nw["y"], "shrub_vn_bougainvillea", sf, min_road_clear=2.2, min_tree_sp=3.8, sc_lo=0.90, sc_hi=1.18)
        else:
            ft = "tree_vn_oil_shade" if rng.random() < 0.72 else "tree_vn_royal_palm"
            try_add(f_nw["x"], f_nw["z"], f_nw["y"], ft, sf, min_road_clear=2.8, min_tree_sp=6.5)

    # Bougainvillea & courtyard pockets tucked between NW houses & Duong So 13 garden flanks
    for s_bg in range(44, 824, 28):
        if abs(s_bg - JCT_2_S) < 28.0:
            continue
        for lat_try in (-23.2, -35.5, -39.0):
            f = cor.sample(float(s_bg), lat_try)
            if try_add(f["x"], f["z"], f["y"], "shrub_vn_bougainvillea", float(s_bg), min_road_clear=2.1, min_tree_sp=3.5, sc_lo=0.90, sc_hi=1.18, ignore_building_pad=0.2):
                break
    for d_bg in (42.0, 68.0, 96.0, 124.0, 152.0):
        smp = sample_polyline_at_s(meta["ds13_cps"], d_bg)
        px = smp["x"] - smp["rx"] * 10.6
        pz = smp["z"] - smp["rz"] * 10.6
        try_add(px, pz, smp["y"], "shrub_vn_bougainvillea", 156.0 + d_bg, min_road_clear=2.2, min_tree_sp=3.5, sc_lo=0.92, sc_hi=1.15)

    # SE avenue shade trees & palms (SW of Metro + NE of Metro through Stop 5 & Stop 6)
    for s_lo, s_hi in ((44, 285), (568, 975)):
        for s_t in range(s_lo, s_hi, 28):
            sf = float(s_t)
            if abs(sf - JCT_2_S) < 24.0:
                continue
            f_se = cor.sample(sf, 23.6 if sf < 680.0 else 25.5)
            ft = "tree_vn_oil_shade" if rng.random() < 0.68 else "tree_vn_royal_palm"
            try_add(f_se["x"], f_se["z"], f_se["y"], ft, sf, min_road_clear=2.8, min_tree_sp=6.5)

    # Trees lining sr_thong_nhat_w cross-street
    for side_tn in (-1, 1):
        for d_t in (32.0, 58.0, 86.0, 112.0):
            smp = sample_polyline_at_s(meta["tn_cps"], d_t)
            px = smp["x"] + smp["rx"] * (side_tn * 10.2)
            pz = smp["z"] + smp["rz"] * (side_tn * 10.2)
            try_add(px, pz, smp["y"], "tree_vn_oil_shade", JCT_2_S, min_road_clear=2.8, min_tree_sp=6.0)

    # ---- (4) Dense Multi-Tier Tropical Canopy Backdrop Behind EVERY Lot + Around Stage 1 Turnaround Horizon ----
    # Ensures rich natural horizon depth with ZERO bare flat voids and ZERO cardboard treeline curtains!
    for side_bk in (-1, 1):
        for s_bk in range(20, 1085, 24):
            sf = float(s_bk)
            for tier_lat in (56.0, 78.0):
                lat_bk = side_bk * (tier_lat + rng.uniform(-6.0, 8.0))
                f = cor.sample(sf, lat_bk)
                ft = "tree_vn_oil_shade" if rng.random() < 0.62 else "tree_vn_royal_palm"
                try_add(
                    f["x"], f["z"], f["y"], ft, sf,
                    min_road_clear=5.0, min_tree_sp=11.0, sc_lo=1.05, sc_hi=1.42, ignore_building_pad=2.0,
                )

    # Lush green grove framing right side behind Metro viaduct approach (s = 250..405 m, lat = +36..+60 m)
    for s_mv in range(255, 405, 18):
        for lat_mv in (38.0, 52.0):
            f = cor.sample(float(s_mv), lat_mv + rng.uniform(-3.0, 4.0))
            ft = "tree_vn_oil_shade" if rng.random() < 0.72 else "tree_vn_royal_palm"
            try_add(f["x"], f["z"], f["y"], ft, float(s_mv), min_road_clear=4.5, min_tree_sp=7.5, sc_lo=1.05, sc_hi=1.40, ignore_building_pad=1.5)

    # Lush horizon screen curving cleanly behind Stage 1 Turnaround apex (double staggered emerald grove!)
    for row_s in (1086.0, 1106.0):
        for lat_end in range(-72, 76, 10):
            s_end = row_s + rng.uniform(-4.0, 12.0)
            f = cor.sample(s_end, float(lat_end) + rng.uniform(-2.5, 2.5))
            ft = "tree_vn_oil_shade" if rng.random() < 0.72 else "tree_vn_royal_palm"
            try_add(f["x"], f["z"], f["y"], ft, TOTAL_LENGTH_M, min_road_clear=6.0, min_tree_sp=7.2, sc_lo=1.08, sc_hi=1.48)

    return foliage


def build_landuse_zones(cor: RealCorridorSampler) -> list[dict]:
    """Authentic urban paved & industrial landuse polygons for DemTerrainMesher 4-layer splatting."""
    def corridor_poly(s0: float, s1: float, lat0: float, lat1: float) -> list[list[float]]:
        corners = [cor.xz(s0, lat0), cor.xz(s1, lat0), cor.xz(s1, lat1), cor.xz(s0, lat1)]
        return [[r2(x), r2(z)] for x, z in corners]

    return [
        {"kind": "urban", "group": "urban", "name": "BXMD Moi Compound", "polygon_xz": corridor_poly(25.0, 210.0, 62.0, 155.0)},
        {"kind": "urban", "group": "urban", "name": "Dong Hoa Residential NW", "polygon_xz": corridor_poly(-20.0, 835.0, -165.0, -18.0)},
        {"kind": "urban", "group": "urban", "name": "Ga Metro Suoi Tien & Thu Duc SE", "polygon_xz": corridor_poly(-20.0, 680.0, 18.0, 95.0)},
        {"kind": "industrial", "group": "industrial", "name": "Binh An Machinery Yards SE", "polygon_xz": corridor_poly(680.0, 1065.0, 18.0, 85.0)},
        {"kind": "industrial", "group": "industrial", "name": "Binh An Machinery Yards NW", "polygon_xz": corridor_poly(835.0, 1065.0, -85.0, -18.0)},
    ]


def build_interact_zones(cor: RealCorridorSampler, meta: dict) -> list[dict]:
    """Build 2 Stage 1 Interact Zones: bxmd_rest_bay (rest) + km01_turnaround (turnaround)."""
    rest_f = meta["apron_rest"]
    ta_f = cor.sample(TURNAROUND_S, 0.0)
    return [
        {
            "id": "bxmd_rest_bay",
            "trigger_id": "bxmd_rest_bay",
            "kind": "rest",
            "is_terminal": True,
            "edge_id": "bxmd_moi_apron",
            "s_m": 54.0,
            "pos": [r2(rest_f["x"]), r2(meta["apron_y"]), r2(rest_f["z"])],
            "yaw_rad": r4(rest_f["yaw"]),
            "yaw_deg": r2(math.degrees(rest_f["yaw"])),
            "half_extents": [5.5, 10.0],
            "rest_hours": 6.0,
            "label_vi": "BX Miền Đông Mới",
            "label_en": "Mien Dong Terminal",
            "action_vi": "Điểm Danh & Nghỉ (+6h)",
            "action_en": "Check-In & Rest (+6h)",
        },
        {
            "id": "km01_turnaround",
            "trigger_id": "km01_turnaround",
            "kind": "turnaround",
            "edge_id": "ml_xalo_km01",
            "s_m": TURNAROUND_S,
            "pos": [r2(ta_f["x"]), r2(ta_f["y"]), r2(ta_f["z"])],
            "yaw_rad": r4(cor.yaw_ml),
            "yaw_deg": r2(math.degrees(cor.yaw_ml)),
            "radius_m": 22.0,
            "label_vi": "Cửa Ngõ Bình An — Quay Đầu Km 1",
            "label_en": "Binh An Gateway — Km 1 Turnaround",
            "action_vi": "Quay Đầu Về BX Miền Đông Mới",
            "action_en": "Loop Back to Mien Dong Terminal",
            "hint_vi": "Cuối Chặng 1 (Km 1.05 Bình An) — Vào vòng quay đầu phía trước về BX Miền Đông Mới",
            "hint_en": "End of Stage 1 (Km 1.05 Binh An) — Follow turnaround loop ahead back to Mien Dong Terminal",
        },
    ]


def build_route_manifest(cor: RealCorridorSampler, meta: dict, geo: dict) -> dict:
    """Build Stage 1 route_manifest.json (total_length_m=1050.0, 4 zones, 4 POIs)."""
    sp = meta["apron_spawn"]
    f_metro = cor.sample(490.0, 20.0)
    f_tn = cor.sample(JCT_2_S, 0.0)
    f_ta = cor.sample(TURNAROUND_S, 0.0)

    cp_count = 53
    manifest_cps = []
    for i in range(cp_count):
        si = TOTAL_LENGTH_M * (i / float(cp_count - 1))
        f = cor.sample(si, 0.0)
        manifest_cps.append({
            "x": r2(f["x"]),
            "y": r2(f["y"]),
            "z": r2(f["z"]),
            "width_m": 22.6,
            "bank_deg": 0.0,
            "zone": f["zone"],
        })

    zones = {
        "bxmd_moi": {
            "label_vi": "BX Miền Đông Mới",
            "label_en": "Mien Dong Terminal",
            "s_m": 0.0,
            "s_start": 0.0,
            "s_end": 345.0,
            "lateral_offset_m": 0.0,
            "speed_limit_kmh": 20,
            "selectable": True,
            "spawn_edge_id": "bxmd_moi_apron",
            "edge_id": "bxmd_moi_apron",
            "spawn_s_m": 26.0,
            "edge_s_m": 26.0,
            "spawn_pos": [r2(sp["x"]), r2(meta["apron_y"]), r2(sp["z"])],
            "spawn_forward": [r4(sp["tx"]), 0.0, r4(sp["tz"])],
        },
        "ga_suoi_tien": {
            "label_vi": "Ga Metro Suối Tiên",
            "label_en": "Suoi Tien Metro Station",
            "s_m": 490.0,
            "s_start": 345.0,
            "s_end": GANTRY_S,
            "lateral_offset_m": 4.5,
            "speed_limit_kmh": 60,
            "selectable": True,
        },
        "xa_lo_ha_noi": {
            "label_vi": "Xa Lộ Hà Nội - Thống Nhất",
            "label_en": "Hanoi Hwy - Thong Nhat",
            "s_m": 720.0,
            "s_start": GANTRY_S,
            "s_end": 840.0,
            "lateral_offset_m": 4.5,
            "speed_limit_kmh": 80,
            "selectable": True,
        },
        "binh_an_km1": {
            "label_vi": "Cửa Ngõ Bình An (Km 1)",
            "label_en": "Binh An Gateway (Km 1)",
            "s_m": 940.0,
            "s_start": 840.0,
            "s_end": TOTAL_LENGTH_M,
            "lateral_offset_m": 4.5,
            "speed_limit_kmh": 80,
            "selectable": True,
        },
    }

    pois = [
        {
            "id": "poi_bxmd_moi",
            "kind": "terminal",
            "label_vi": "Bến Xe Miền Đông Mới",
            "label_en": "New Mien Dong Terminal",
            "s_m": 26.0,
            "x": r2(sp["x"]),
            "z": r2(sp["z"]),
            "zone_id": "bxmd_moi",
        },
        {
            "id": "poi_ga_suoi_tien",
            "kind": "pass",
            "label_vi": "Ga Metro Bến Xe Suối Tiên",
            "label_en": "Suoi Tien Metro Station",
            "s_m": 490.0,
            "x": r2(f_metro["x"]),
            "z": r2(f_metro["z"]),
            "zone_id": "ga_suoi_tien",
        },
        {
            "id": "poi_thong_nhat",
            "kind": "hazard",
            "label_vi": "Ngã Ba Thống Nhất (Xa Lộ Hà Nội)",
            "label_en": "Thong Nhat Junction (Hanoi Hwy)",
            "s_m": JCT_2_S,
            "x": r2(f_tn["x"]),
            "z": r2(f_tn["z"]),
            "zone_id": "xa_lo_ha_noi",
        },
        {
            "id": "poi_binh_an_km1",
            "kind": "terminal",
            "label_vi": "Cửa Ngõ Bình An (Quay Đầu Km 1)",
            "label_en": "Binh An Gateway (Km 1 Turnaround)",
            "s_m": TURNAROUND_S,
            "x": r2(f_ta["x"]),
            "z": r2(f_ta["z"]),
            "zone_id": "binh_an_km1",
        },
    ]

    return {
        "id": "rt01_saigon_dalat",
        "format_version": 2,
        "display_name": "TP.HCM (BX Miền Đông Mới) -> Bình An Km 1 (Chặng 1 / QL20 Đà Lạt)",
        "is_closed_loop": False,
        "total_length_m": TOTAL_LENGTH_M,
        "default_spawn_zone": "bxmd_moi",
        "origin_gps": geo["origin_gps"],
        "zones": zones,
        "pois": pois,
        "control_points": manifest_cps,
        "sectors": [
            {
                "id": "seg_01_tphcm_bxmd",
                "index": 0,
                "s_start_m": 0.0,
                "s_end_m": TOTAL_LENGTH_M,
                "data_path": "res://data/routes/rt01_saigon_dalat/sectors/seg_01_tphcm_bxmd.json",
                "json_path": "res://data/routes/rt01_saigon_dalat/sectors/seg_01_tphcm_bxmd.json",
                "baked_path": "res://assets/routes_baked/rt01_saigon_dalat/seg_01_tphcm_bxmd.scn",
                "connector_out": meta["connector_out"],
            }
        ],
    }


def run_validation_gates(
    cor: RealCorridorSampler,
    edge_idx: EdgeClearanceIndex,
    manifest: dict,
    sector: dict,
    manifest_text: str,
    sector_text: str,
) -> dict:
    """Strict Rev 4 mechanical self-audit before writing outputs."""
    # 1. 0-Emoji Gate
    for name, txt in (("route_manifest.json", manifest_text), ("seg_01_tphcm_bxmd.json", sector_text)):
        hits = EMOJI_RE.findall(txt)
        if hits:
            raise AssertionError(f"0-Emoji Gate failed in {name}: {hits[:4]}")

    # 2. ZERO city_blocks Gate (ADR-0008 Rev 4)
    if len(sector.get("city_blocks", [])) != 0:
        raise AssertionError(f"city_blocks MUST be empty ([]), found {len(sector['city_blocks'])}")

    # 3. Road Graph seam & min turning radius >= 18.0 m Gate
    edges = sector["road_graph"]["edges"]
    edges_by_id = {e["id"]: e for e in edges}
    seams = [
        ("bxmd_moi_apron", "duong_so_13_exit"),
        ("song_hanh_right_e", "song_hanh_right_e_ind"),
        ("song_hanh_left_w", "song_hanh_left_w_ind"),
    ]
    for ea, eb in seams:
        pa = edges_by_id[ea]["control_points"][-1][:3]
        pb = edges_by_id[eb]["control_points"][0][:3]
        d = math.sqrt(sum((pa[k] - pb[k]) ** 2 for k in range(3)))
        if d > 1e-4:
            raise AssertionError(f"Edge seam gap {d:.4f}m between {ea} and {eb}")

    min_r_report: dict[str, float] = {}
    for e in edges:
        mr = compute_min_turn_radius_xz(e["control_points"])
        min_r_report[e["id"]] = mr
        if len(e["control_points"]) >= 3 and mr < 18.0:
            raise AssertionError(f"Edge '{e['id']}' tight turn radius {mr:.2f}m (< 18.0m)")

    # 4. All 24 Blender 5.3 GLBs present in sector
    used_assets: set[str] = set()
    for arr_key in ("hero_placements", "buildings", "foliage", "props"):
        for item in sector.get(arr_key, []):
            used_assets.add(str(item["asset"]))
    missing_24 = sorted(set(ASSET_PATHS.keys()) - used_assets)
    if missing_24:
        raise AssertionError(f"Missing required Stage 1 GLB asset(s) in sector JSON: {missing_24}")

    # 5. QCVN Traffic Lights STRICTLY BEFORE Intersection + Mathematical Yaw Verification
    tl_report: list[dict] = []
    for p in sector["props"]:
        if p["asset"] != "prop_vn_traffic_light":
            continue
        s_p = float(p["s_m"])
        j_s = float(p["junction_s_m"])
        lat_p = float(p["lat_m"])
        dir_p = str(p["approach_dir"])
        yw = float(p["yaw_rad"])
        # Godot 4 rotated(UP, yw): local -X = (-cos(yw), +sin(yw)), local +Z = (sin(yw), cos(yw))
        arm_x, arm_z = -math.cos(yw), math.sin(yw)
        led_x, led_z = math.sin(yw), math.cos(yw)
        if dir_p == "nb":
            assert lat_p > 0.0 and s_p <= j_s - 15.0, f"NB traffic light s={s_p} NOT BEFORE jct s={j_s}!"
            arm_dot = arm_x * (-ML_RIGHT_X) + arm_z * (-ML_RIGHT_Z)
            led_dot = led_x * (-ML_FWD_X) + led_z * (-ML_FWD_Z)
        else:
            assert lat_p < 0.0 and s_p >= j_s + 15.0, f"SB traffic light s={s_p} NOT BEFORE jct s={j_s}!"
            arm_dot = arm_x * ML_RIGHT_X + arm_z * ML_RIGHT_Z
            led_dot = led_x * ML_FWD_X + led_z * ML_FWD_Z
        ec, hit_e = edge_idx.min_clearance(p["pos"][0], p["pos"][2])
        assert arm_dot >= 0.999, f"Traffic light arm dot={arm_dot:.4f} < 0.999 at s={s_p}"
        assert led_dot >= 0.999, f"Traffic light LED face dot={led_dot:.4f} < 0.999 at s={s_p}"
        assert ec >= 0.25, f"Traffic light clips edge '{hit_e}' (clear={ec:.2f}m) at s={s_p}"
        tl_report.append({
            "s_m": s_p, "lat_m": lat_p, "dir": dir_p, "jct_s": j_s,
            "pos": p["pos"], "yaw_rad": yw, "yaw_deg": p["yaw_deg"],
            "arm_dot": round(arm_dot, 4), "led_dot": round(led_dot, 4), "edge_clear_m": round(ec, 2),
        })
    assert len(tl_report) == 6, f"Expected 6 BEFORE-intersection traffic lights, got {len(tl_report)}"

    # 6. Zero Overlapping Buildings & Non-Overhead Ground Heroes (Exact 2D SAT) + Roadside +Z Facing Gate
    ground_hero_obbs: list[tuple[float, float, float, float, float, str]] = []
    for h in sector["hero_placements"]:
        ha = h["asset"]
        if ha in ("hero_gantry_qcvn_km01", "hero_bxmd_gate", "hero_metro_viaduct_span"):
            continue
        hw, hd = FOOTPRINTS_XZ[ha]
        hobb = (h["pos"][0], h["pos"][2], hw, hd, float(h["yaw_rad"]))
        for prev_h in ground_hero_obbs:
            if obb_overlap_sat(hobb, prev_h[:5], pad=0.0):
                raise AssertionError(f"Hero overlap between {h['id']} and {prev_h[5]}!")
        ground_hero_obbs.append((hobb[0], hobb[1], hobb[2], hobb[3], hobb[4], h["id"]))

    b_obbs: list[tuple[float, float, float, float, float, str]] = []
    min_bldg_dot = 1.0
    for idx_b, b in enumerate(sector["buildings"]):
        bw, bd = FOOTPRINTS_XZ[b["asset"]]
        sc_xz = float(b["scale"][0])
        ew, ed = bw * sc_xz, bd * sc_xz
        yw = float(b["yaw_rad"])
        bx, _, bz = b["pos"]
        cur = (bx, bz, ew, ed, yw)
        for prev_h in ground_hero_obbs:
            if obb_overlap_sat(cur, prev_h[:5], pad=0.0):
                raise AssertionError(f"Building #{idx_b} ({b['asset']}) overlaps hero {prev_h[5]}!")
        for j, prev in enumerate(b_obbs):
            if obb_overlap_sat(cur, prev[:5], pad=0.0):
                raise AssertionError(f"Building overlap between #{idx_b} ({b['asset']}) and #{j} ({prev[5]})")
        b_obbs.append((bx, bz, ew, ed, yw, b["asset"]))

        if not b.get("is_skyline"):
            c0, hit0 = edge_idx.min_clearance(bx, bz)
            if c0 < 2.5:
                raise AssertionError(f"Building #{idx_b} ({b['asset']}) too close to '{hit0}': {c0:.2f}m")
            rx_pt, rz_pt, _, _ = edge_idx.nearest_road_point(bx, bz)
            to_rd = normalize2(rx_pt - bx, rz_pt - bz)
            pz_vec = (math.sin(yw), math.cos(yw))
            dv = pz_vec[0] * to_rd[0] + pz_vec[1] * to_rd[1]
            min_bldg_dot = min(min_bldg_dot, dv)
            if dv < 0.85:
                raise AssertionError(f"Building #{idx_b} ({b['asset']} @ s={b['s_m']}) facing away: dot={dv:.3f}")

    # 7. Manifest zones/POIs/interact counts
    assert len(manifest["zones"]) == 4, f"Expected 4 zones, got {len(manifest['zones'])}"
    assert len(manifest["pois"]) == 4, f"Expected 4 POIs, got {len(manifest['pois'])}"
    assert len(sector["interact_zones"]) == 2, f"Expected 2 interact_zones, got {len(sector['interact_zones'])}"

    return {
        "min_r_report": min_r_report,
        "tl_report": tl_report,
        "min_bldg_dot": round(min_bldg_dot, 4),
        "unique_assets": len(used_assets),
    }


def main() -> int:
    if not os.path.isfile(REAL_GEO_PATH):
        print(f"[ERROR] Missing real geo dataset: {REAL_GEO_PATH}", file=sys.stderr)
        return 1

    with open(REAL_GEO_PATH, "r", encoding="utf-8") as f:
        geo = json.load(f)

    rng = random.Random(20260210)
    cor = RealCorridorSampler(geo["mainline"])
    bm = geo["bbox_metric_xz"]
    bbox_xz = {
        "x_min": r2(bm["x_min"]),
        "x_max": r2(bm["x_max"]),
        "z_min": r2(bm["z_min"]),
        "z_max": r2(bm["z_max"]),
    }
    dg = geo["dem_grid"]
    dem = DemSampler(bm, dg)

    # 1. Road Graph
    road_graph, meta = build_road_graph(cor, dem)
    edge_idx = EdgeClearanceIndex(road_graph["edges"])

    # 2. Heroes, Buildings, Street Props/Wires/Fences/RetainingWalls, Foliage, Landuse, Interact Zones
    heroes = build_hero_placements(cor, dem, meta)
    buildings, bldg_obbs = build_buildings(cor, dem, edge_idx, heroes, meta, rng)
    props, crosswalks, median_breaks, overhead_wires, fences, extra_street = build_traffic_and_street_props(
        cor, dem, edge_idx, heroes, bldg_obbs, meta
    )
    foliage = build_foliage(cor, dem, edge_idx, bldg_obbs, props, meta, rng)
    landuse_zones = build_landuse_zones(cor)
    interact_zones = build_interact_zones(cor, meta)

    # 3. Real AWS Terrarium 30m DEM Heightfield
    dem_heightfield = {
        "bbox_xz": bbox_xz,
        "x_min": bbox_xz["x_min"],
        "x_max": bbox_xz["x_max"],
        "z_min": bbox_xz["z_min"],
        "z_max": bbox_xz["z_max"],
        "nx": int(dg["nx"]),
        "nz": int(dg["nz"]),
        "elev_min_m": r2(dg["elev_min_m"]),
        "elev_max_m": r2(dg["elev_max_m"]),
        "water_y_m": WATER_Y_M,
        "rows_s_to_n": [[r2(v) for v in row] for row in dg["rows_s_to_n"]],
    }

    # 4. Assemble Stage 1 Sector JSON (ZERO city_blocks!)
    sector_payload = {
        "sector_id": "seg_01_tphcm_bxmd",
        "route_id": "rt01_saigon_dalat",
        "format_version": 2,
        "stage": "stage_1_km01",
        "index": 0,
        "s_start_m": 0.0,
        "s_end_m": TOTAL_LENGTH_M,
        "total_length_m": TOTAL_LENGTH_M,
        "water_y_m": WATER_Y_M,
        "origin_gps": geo["origin_gps"],
        "bbox_metric_xz": bbox_xz,
        "connector_out": meta["connector_out"],
        "road_graph": road_graph,
        "dem_heightfield": dem_heightfield,
        "river_polygons": [],
        "bridge_spans": [],
        "hero_placements": heroes,
        "hero_pois": heroes,
        "buildings": buildings,
        "foliage": foliage,
        "props": props,
        "interact_zones": interact_zones,
        "median_planters": False,
        "median_breaks": median_breaks,
        "crosswalks": crosswalks,
        "overhead_wires": overhead_wires,
        "fences": fences,
        "retaining_walls": extra_street["retaining_walls"],
        "road_details": extra_street["road_details"],
        "city_blocks": [],
        "treeline_curtains": [],
        "landuse_zones": landuse_zones,
    }

    manifest_payload = build_route_manifest(cor, meta, geo)

    manifest_text = json.dumps(manifest_payload, ensure_ascii=False, indent=2) + "\n"
    sector_text = json.dumps(sector_payload, ensure_ascii=False, separators=(",", ":")) + "\n"

    # 5. Strict Validation Gates
    report = run_validation_gates(cor, edge_idx, manifest_payload, sector_payload, manifest_text, sector_text)

    os.makedirs(os.path.dirname(MANIFEST_OUT_PATH), exist_ok=True)
    os.makedirs(os.path.dirname(SECTOR_OUT_PATH), exist_ok=True)
    with open(MANIFEST_OUT_PATH, "w", encoding="utf-8", newline="\n") as mf:
        mf.write(manifest_text)
    with open(SECTOR_OUT_PATH, "w", encoding="utf-8", newline="\n") as sf:
        sf.write(sector_text)

    m_kb = len(manifest_text.encode("utf-8")) / 1024.0
    s_kb = len(sector_text.encode("utf-8")) / 1024.0
    print(f"[OK] Wrote {MANIFEST_OUT_PATH} ({m_kb:.1f} KB, {len(manifest_payload['zones'])} zones, {len(manifest_payload['pois'])} POIs)")
    print(f"[OK] Wrote {SECTOR_OUT_PATH} ({s_kb:.1f} KB, city_blocks=0, unique_GLBs={report['unique_assets']}/24)")
    print(
        f"[COUNTS] edges={len(road_graph['edges'])} | nodes={len(road_graph['nodes'])} | "
        f"heroes={len(heroes)} | buildings={len(buildings)} | foliage={len(foliage)} | "
        f"props={len(props)} | wires={len(overhead_wires)} | fences={len(fences)} | "
        f"retaining_walls={len(sector_payload['retaining_walls'])} | interact_zones={len(interact_zones)}"
    )
    print(f"[HEROES] {dict(Counter(h['asset'] for h in heroes))}")
    print(f"[BLDGS]  {dict(Counter(b['asset'] for b in buildings))} (min_road_facing_dot={report['min_bldg_dot']})")
    print(f"[FOLIAG] {dict(Counter(f['asset'] for f in foliage))}")
    print(f"[PROPS]  {dict(Counter(p['asset'] for p in props))}")
    print(f"[FENCES] {dict(Counter(f['kind'] for f in fences))}")
    print(f"[ROAD_DETAILS] { {k: len(v) for k, v in extra_street['road_details'].items()} }")
    print("[TRAFFIC_LIGHTS_BEFORE_INTERSECTION]")
    for tl in report["tl_report"]:
        print(
            f"  s={tl['s_m']:6.1f}m lat={tl['lat_m']:+6.2f}m dir={tl['dir']} jct={tl['jct_s']:5.1f}m "
            f"pos={tl['pos']} yaw={tl['yaw_rad']:+.4f}rad ({tl['yaw_deg']:+6.2f}deg) "
            f"arm_dot={tl['arm_dot']:.4f} led_dot={tl['led_dot']:.4f} clear={tl['edge_clear_m']:.2f}m"
        )
    print("[EDGES]")
    for e in road_graph["edges"]:
        info = sample_polyline_at_s(e["control_points"], 0.0)
        mr = report["min_r_report"][e["id"]]
        r_txt = f"min_R={mr:.1f}m" if mr < 1e7 else "straight"
        sh_txt = f" shoulder={e['outer_shoulder']}" if "outer_shoulder" in e else ""
        print(
            f"  {e['id']:24s} profile={e['profile']:15s} w={e['width_m']:4.1f}m "
            f"len={info['total_length_m']:6.1f}m pts={len(e['control_points']):2d} {r_txt}{sh_txt}"
        )
    return 0


if __name__ == "__main__":
    sys.exit(main())
