#!/usr/bin/env python3
"""Deterministic Stage 1 + Stage 2 (Km 0.00 - Km 2.10) Street-View Corridor Builder (v0.2.1, ADR-0008 Rev 5).

Reads `_staging/geo/seg_01_tphcm_bxmd_real_geo.json` (real GPS alignment + AWS Terrarium 30m DEM)
and deterministically generates:
  1. `data/routes/rt01_saigon_dalat/route_manifest.json` (2,100.0 m, 6 zones, 7 POIs)
  2. `data/routes/rt01_saigon_dalat/sectors/seg_01_tphcm_bxmd.json`

Non-negotiable ADR-0008 Rev 5 invariants enforced automatically:
  - Continuous Km 0.00 -> Km 2.10 real-GPS Xa Lo Ha Noi (22.6 m express_6lane + dual 7.4 m frontage roads),
    preserving ALL Stage 1 (0..1,050 m) Belt 1 road edges, heroes, buildings, MSE walls & signals.
  - Full 3-Belt (0-40 m / 40-95 m / 95-160 m) backfill across Stage 1 (Km 0-1) + Stage 2 (Km 1-2.10).
  - ZERO retro boxes (`city_blocks: []`) and ZERO cardboard `treeline_curtains: []`.
  - ALL 52 verified photorealistic Blender 5.3 GLBs (24 Stage 1 + 28 Stage 2) placed with 0 overlaps & 0 road encroachments.
  - Connected Stage 2 side roads & live interactive POIs:
      * `plaza_den_hung_e` (14.0 m) through `hero_den_hung_gate` central arch + 150 m Doi Den Hung forest.
      * `sr_duong_thong_nhat_w` -> `sr_gara_binh_an_loop` -> `sr_duong_so_4_w` (10.5 m) straight through
        `hero_gara_binh_an` center bay + LIVE `repair_gara_binh_an` (`RepairBayTrigger`).
      * `apron_hiep_phu_fuel_e` (11.0 m) straight through `hero_tram_xang_hiep_phu` open local-X lane
        + LIVE `fuel_tram_xang_hiep_phu` (`FuelPadTrigger`).
      * `km02_turnaround_loop` (`min_R >= 18.0 m`) + 5 roadwork barriers at `s = 2,096 m` + `connector_out` at `s = 2,100.0 m`.
  - 10 QCVN 41:2019 BEFORE-intersection animated countdown traffic lights (`arm_dot >= 0.999, led_dot >= 0.999`)
    + `prop_vn_gantry_lane_blue` at `s = 1,352 m` (`arm_dot >= 0.999, face_dot >= 0.999`).
  - All 8 PBR fence styles (4 Stage 1 + `picket_green`, `blue_grille`, `chevron_hoarding`, `white_precast`).
  - Strict 0-Emoji Gate, Belt 1 adjacency anti-repetition, and smart 100 m chunk prim balance (`<= 330k`).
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

TOTAL_LENGTH_M = 2100.0
WATER_Y_M = 1.8
SHOULDER_SPLIT_S = 680.0
GANTRY_S = 695.0
JCT_1_S = 345.0    # Nut Giao Duong So 13 / Xa Lo Ha Noi
JCT_2_S = 780.0    # Nga Ba Thong Nhat / Binh An (Km 0.8)
JCT_3_S = 1385.0   # Nga Ba Duong Thong Nhat / KCN Binh An
JCT_4_S = 1605.0   # Nga Ba Duong So 4 / Gara Binh An Loop
GANTRY_LANE_S = 1352.0
DEN_HUNG_S = 1185.0
GARA_S = 1520.0
GARA_LAT = -48.0
HIEP_PHU_S = 1960.0
HIEP_PHU_LAT = 35.0
TURNAROUND_S = 2082.0
BARRIER_KM02_S = 2096.0

# Real Xa Lo Ha Noi GPS origin & true NE corridor axis from _staging/geo/seg_01_tphcm_bxmd_real_geo.json
ML_ORIGIN_X = -99.26
ML_ORIGIN_Z = 37.52
ML_FWD_X = 0.5844398
ML_FWD_Z = -0.8114370
ML_RIGHT_X = 0.8114370
ML_RIGHT_Z = 0.5844398

# Complete 52 Blender 5.3 GLB catalog paths (24 Stage 1 + 28 Stage 2)
ASSET_PATHS: dict[str, str] = {
    # 7 Stage 1 Heroes
    "hero_bxmd_moi_terminal": "res://assets/world_vn/landmarks/hero_bxmd_moi_terminal.glb",
    "hero_bxmd_gate": "res://assets/world_vn/landmarks/hero_bxmd_gate.glb",
    "hero_bv_ung_buou_cs2": "res://assets/world_vn/landmarks/hero_bv_ung_buou_cs2.glb",
    "hero_metro_suoi_tien": "res://assets/world_vn/landmarks/hero_metro_suoi_tien.glb",
    "hero_metro_viaduct_span": "res://assets/world_vn/landmarks/hero_metro_viaduct_span.glb",
    "hero_red_showroom_corner": "res://assets/world_vn/landmarks/hero_red_showroom_corner.glb",
    "hero_gantry_qcvn_km01": "res://assets/world_vn/landmarks/hero_gantry_qcvn_km01.glb",
    # 8 NEW Stage 2 Heroes
    "hero_den_hung_gate": "res://assets/world_vn/landmarks/hero_den_hung_gate.glb",
    "hero_tram_xang_hiep_phu": "res://assets/world_vn/landmarks/hero_tram_xang_hiep_phu.glb",
    "hero_tram_xang_binh_an": "res://assets/world_vn/landmarks/hero_tram_xang_binh_an.glb",
    "hero_gara_binh_an": "res://assets/world_vn/landmarks/hero_gara_binh_an.glb",
    "hero_nha_may_ngk_saigon": "res://assets/world_vn/landmarks/hero_nha_may_ngk_saigon.glb",
    "hero_dai_ly_xe_tai_dongnam": "res://assets/world_vn/landmarks/hero_dai_ly_xe_tai_dongnam.glb",
    "hero_tong_kho_dai_an": "res://assets/world_vn/landmarks/hero_tong_kho_dai_an.glb",
    "hero_kcn_factory_blue_white": "res://assets/world_vn/landmarks/hero_kcn_factory_blue_white.glb",
    # 7 Stage 1 Buildings
    "kit_vn_townhouse_a": "res://assets/world_vn/buildings/kit_vn_townhouse_a.glb",
    "kit_vn_townhouse_b": "res://assets/world_vn/buildings/kit_vn_townhouse_b.glb",
    "kit_vn_townhouse_c": "res://assets/world_vn/buildings/kit_vn_townhouse_c.glb",
    "kit_vn_corner_cafe": "res://assets/world_vn/buildings/kit_vn_corner_cafe.glb",
    "kit_vn_highrise_tower": "res://assets/world_vn/buildings/kit_vn_highrise_tower.glb",
    "kit_vn_shop_steel_depot": "res://assets/world_vn/buildings/kit_vn_shop_steel_depot.glb",
    "kit_vn_machinery_yard": "res://assets/world_vn/buildings/kit_vn_machinery_yard.glb",
    # 12 NEW Stage 2 Buildings / Yards / Belt-3
    "kit_vn_truck_showroom_lot": "res://assets/world_vn/buildings/kit_vn_truck_showroom_lot.glb",
    "kit_vn_hydraulic_shop_yellow": "res://assets/world_vn/buildings/kit_vn_hydraulic_shop_yellow.glb",
    "kit_vn_crimson_metal_hall": "res://assets/world_vn/buildings/kit_vn_crimson_metal_hall.glb",
    "kit_vn_excavator_yard_orange": "res://assets/world_vn/buildings/kit_vn_excavator_yard_orange.glb",
    "kit_vn_excavator_yard_teal": "res://assets/world_vn/buildings/kit_vn_excavator_yard_teal.glb",
    "kit_vn_warehouse_rusty_crane": "res://assets/world_vn/buildings/kit_vn_warehouse_rusty_crane.glb",
    "kit_vn_corner_house_concrete": "res://assets/world_vn/buildings/kit_vn_corner_house_concrete.glb",
    "kit_vn_shophouse_1f_tin": "res://assets/world_vn/buildings/kit_vn_shophouse_1f_tin.glb",
    "kit_vn_house_2f_thai_roof": "res://assets/world_vn/buildings/kit_vn_house_2f_thai_roof.glb",
    "kit_vn_house_3f_shutter": "res://assets/world_vn/buildings/kit_vn_house_3f_shutter.glb",
    "kit_vn_kcn_warehouse_twin": "res://assets/world_vn/buildings/kit_vn_kcn_warehouse_twin.glb",
    "kit_vn_belt3_cluster_urban": "res://assets/world_vn/buildings/kit_vn_belt3_cluster_urban.glb",
    # 4 Stage 1 Foliage
    "tree_vn_oil_shade": "res://assets/world_vn/foliage/tree_vn_oil_shade.glb",
    "tree_vn_royal_palm": "res://assets/world_vn/foliage/tree_vn_royal_palm.glb",
    "shrub_vn_conical_bxmd": "res://assets/world_vn/foliage/shrub_vn_conical_bxmd.glb",
    "shrub_vn_bougainvillea": "res://assets/world_vn/foliage/shrub_vn_bougainvillea.glb",
    # 3 NEW Stage 2 Foliage / Forest
    "tree_vn_coconut_palm": "res://assets/world_vn/foliage/tree_vn_coconut_palm.glb",
    "tree_vn_banyan_dense": "res://assets/world_vn/foliage/tree_vn_banyan_dense.glb",
    "forest_vn_hill_grove": "res://assets/world_vn/foliage/forest_vn_hill_grove.glb",
    # 6 Stage 1 Props
    "prop_vn_traffic_light": "res://assets/world_vn/props/prop_vn_traffic_light.glb",
    "prop_vn_lamp_y_arm": "res://assets/world_vn/props/prop_vn_lamp_y_arm.glb",
    "prop_vn_lamp_single_curved": "res://assets/world_vn/props/prop_vn_lamp_single_curved.glb",
    "prop_vn_utility_pole": "res://assets/world_vn/props/prop_vn_utility_pole.glb",
    "prop_vn_parked_coach": "res://assets/world_vn/props/prop_vn_parked_coach.glb",
    "prop_vn_roadwork_barrier": "res://assets/world_vn/props/prop_vn_roadwork_barrier.glb",
    # 5 NEW Stage 2 Highway Props
    "prop_vn_billboard_truss": "res://assets/world_vn/props/prop_vn_billboard_truss.glb",
    "prop_vn_tower_crane": "res://assets/world_vn/props/prop_vn_tower_crane.glb",
    "prop_vn_gantry_lane_blue": "res://assets/world_vn/props/prop_vn_gantry_lane_blue.glb",
    "prop_vn_bus_stop_shelter": "res://assets/world_vn/props/prop_vn_bus_stop_shelter.glb",
    "prop_vn_parked_flatbed_truck": "res://assets/world_vn/props/prop_vn_parked_flatbed_truck.glb",
}

# Exact binary GLB local-space footprint envelopes (width_X, depth_Z) for all 52 GLBs
FOOTPRINTS_XZ: dict[str, tuple[float, float]] = {
    # Stage 1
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
    # Stage 2 Heroes
    "hero_den_hung_gate": (22.47, 4.95),
    "hero_tram_xang_hiep_phu": (24.46, 17.33),
    "hero_tram_xang_binh_an": (21.82, 15.73),
    "hero_gara_binh_an": (20.50, 22.42),
    "hero_nha_may_ngk_saigon": (62.40, 26.07),
    "hero_dai_ly_xe_tai_dongnam": (32.00, 17.80),
    "hero_tong_kho_dai_an": (22.10, 5.40),
    "hero_kcn_factory_blue_white": (46.70, 28.30),
    # Stage 2 Buildings / Yards / Belt-3
    "kit_vn_truck_showroom_lot": (26.00, 15.80),
    "kit_vn_hydraulic_shop_yellow": (16.00, 11.80),
    "kit_vn_crimson_metal_hall": (18.05, 13.80),
    "kit_vn_excavator_yard_orange": (22.04, 14.82),
    "kit_vn_excavator_yard_teal": (24.00, 15.80),
    "kit_vn_warehouse_rusty_crane": (24.00, 16.02),
    "kit_vn_corner_house_concrete": (10.83, 10.86),
    "kit_vn_shophouse_1f_tin": (10.31, 11.11),
    "kit_vn_house_2f_thai_roof": (9.00, 12.34),
    "kit_vn_house_3f_shutter": (7.60, 12.03),
    "kit_vn_kcn_warehouse_twin": (32.10, 20.51),
    "kit_vn_belt3_cluster_urban": (36.20, 21.00),
    # Stage 2 Foliage & Props
    "tree_vn_coconut_palm": (8.30, 8.65),
    "tree_vn_banyan_dense": (11.63, 10.96),
    "forest_vn_hill_grove": (22.94, 19.01),
    "prop_vn_billboard_truss": (10.50, 2.18),
    "prop_vn_tower_crane": (26.00, 3.07),
    "prop_vn_gantry_lane_blue": (8.84, 0.68),
    "prop_vn_bus_stop_shelter": (5.51, 2.20),
    "prop_vn_parked_flatbed_truck": (2.72, 11.89),
}

# Local Z-center offsets for asymmetric hero envelopes (verified from binary GLB AABBs)
HERO_LOCAL_Z_OFFSET: dict[str, float] = {
    "hero_tram_xang_hiep_phu": -2.34,
    "hero_tram_xang_binh_an": -1.02,
    "hero_bv_ung_buou_cs2": 1.92,
}

# Natural Saigon sunlit stucco/cladding tint variations [0.90..1.06]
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
    return (-tz, tx)


def yaw_from_tangent(tx: float, tz: float) -> float:
    return wrap_pi(math.atan2(-tx, -tz))


def yaw_facing_dir(dx: float, dz: float) -> float:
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


def resolve_zone_for_s(s_m: float) -> str:
    if s_m < 345.0:
        return "bxmd_moi"
    if s_m < GANTRY_S:
        return "ga_suoi_tien"
    if s_m < 1060.0:
        return "xa_lo_ha_noi"
    if s_m < 1460.0:
        return "kcn_binh_an"
    if s_m < 1860.0:
        return "gara_binh_an"
    return "tram_xang_hiep_phu"


class RealCorridorSampler:
    """Continuous Real-GPS Xa Lo Ha Noi corridor (s = 0..2,100 m) with exact AWS Terrarium 30m DEM elevation."""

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
        y = self.sample_y(clamp(s_m, 0.0, self.total_len + 60.0)) if y_override is None else y_override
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

    def to_slat(self, x: float, z: float) -> tuple[float, float]:
        dx, dz = x - ML_ORIGIN_X, z - ML_ORIGIN_Z
        return (dx * ML_FWD_X + dz * ML_FWD_Z, dx * ML_RIGHT_X + dz * ML_RIGHT_Z)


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


def hero_world_obb(h: dict, extra_pad: float = 0.0) -> tuple[float, float, float, float, float]:
    """Compute exact world-space OBB accounting for local Z-center offset of asymmetric heroes."""
    atype = str(h["asset"])
    hw, hd = FOOTPRINTS_XZ.get(atype, (16.0, 16.0))
    yw = float(h["yaw_rad"])
    z_off = HERO_LOCAL_Z_OFFSET.get(atype, 0.0)
    cx = float(h["pos"][0]) + math.sin(yw) * z_off
    cz = float(h["pos"][2]) + math.cos(yw) * z_off
    return (cx, cz, hw + extra_pad, hd + extra_pad, yw)


def build_road_graph(cor: RealCorridorSampler, dem: DemSampler) -> tuple[dict, dict]:
    """Build continuous Km 0.00 -> Km 2.10 multi-lane Xa Lo Ha Noi + Stage 1 + Stage 2 connected loops."""
    # 1. ml_xalo_km02: Continuous 2,100 m 6-lane divided expressway (22.6 m) with central anti-glare mesh
    cp_ml: list[list[float]] = []
    n_ml = 105  # 20.0 m exact spacing
    for i in range(n_ml + 1):
        s_i = TOTAL_LENGTH_M * (i / float(n_ml))
        f = cor.sample(s_i, 0.0)
        cp_ml.append([r2(f["x"]), r2(f["y"]), r2(f["z"]), 0.0])

    # 2. bxmd_moi_apron (Stage 1 preserved 100%)
    apron_y = 19.32
    apron_lat = 98.0
    cp_apron: list[list[float]] = []
    for s_a in (60.0, 76.0, 92.0, 108.0, 124.0, 140.0, 156.0):
        f = cor.sample(s_a, apron_lat, y_override=apron_y)
        cp_apron.append([r2(f["x"]), r2(apron_y), r2(f["z"]), 0.0])

    # 3. duong_so_13_exit (Stage 1 preserved 100%)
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
    for k in range(5):
        u = k / 4.0
        ds13_slat.append((156.0 + (arc_start_s - 156.0) * u, apron_lat))
    for k in range(1, 7):
        ang = theta * (k / 6.0)
        ds13_slat.append((arc_cx_s + r_turn * math.sin(ang), arc_cx_lat + r_turn * math.cos(ang)))
    a_end_s, a_end_lat = ds13_slat[-1]
    for k in range(1, 8):
        u = k / 7.0
        ds13_slat.append((a_end_s + (JCT_1_S - a_end_s) * u, a_end_lat + (end_lat - a_end_lat) * u))

    y_jct1 = cor.sample_y(JCT_1_S) - 0.015
    cum_ds13 = [0.0]
    for i in range(1, len(ds13_slat)):
        cum_ds13.append(cum_ds13[-1] + math.hypot(ds13_slat[i][0] - ds13_slat[i - 1][0], ds13_slat[i][1] - ds13_slat[i - 1][1]))
    tot_ds13 = cum_ds13[-1]
    cp_ds13: list[list[float]] = []
    for i, (si, li) in enumerate(ds13_slat):
        if i == 0:
            cp_ds13.append(list(cp_apron[-1]))
            continue
        u_elev = smoothstep(clamp((cum_ds13[i] - 40.0) / max(1.0, tot_ds13 - 40.0), 0.0, 1.0))
        yi = apron_y + (y_jct1 - apron_y) * u_elev
        x, z = cor.xz(si, li)
        cp_ds13.append([r2(x), r2(yi), r2(z), 0.0])

    # 4. Dual Continuous Parallel Frontage Roads (brick 0..680 m -> gravel 680..2,060 m, merging 2,022..2,060 m)
    def build_frontage_pair(side: int) -> tuple[list[list[float]], list[list[float]]]:
        lat_par = side * 16.6
        cp_urb: list[list[float]] = []
        n_u = 34
        for k in range(n_u + 1):
            sk = SHOULDER_SPLIT_S * (k / float(n_u))
            f = cor.sample(sk, lat_par)
            cp_urb.append([r2(f["x"]), r2(f["y"]), r2(f["z"]), 0.0])

        cp_ind: list[list[float]] = [list(cp_urb[-1])]
        n_i1 = 67  # ~20.0 m step from 680..2,022 m
        for k in range(1, n_i1 + 1):
            sk = SHOULDER_SPLIT_S + (2022.0 - SHOULDER_SPLIT_S) * (k / float(n_i1))
            f = cor.sample(sk, lat_par)
            cp_ind.append([r2(f["x"]), r2(f["y"]), r2(f["z"]), 0.0])
        # Smooth merge ramp s = 2,022..2,060 m from +-16.6 m -> +-10.2 m (min_R >= 60 m)
        for k in range(1, 6):
            u = k / 5.0
            sk = 2022.0 + 38.0 * u
            lat_k = side * (16.6 - 6.4 * smoothstep(u))
            f = cor.sample(sk, lat_k)
            cp_ind.append([r2(f["x"]), r2(f["y"] - 0.015 * smoothstep(u)), r2(f["z"]), 0.0])
        return cp_urb, cp_ind

    cp_sh_r_urb, cp_sh_r_ind = build_frontage_pair(1)
    cp_sh_l_urb, cp_sh_l_ind = build_frontage_pair(-1)

    # 4b. Clean junction crossovers & express->SE frontage slip exits (opening right outer Jersey cleanly!)
    def build_cross_conn(s_c: float) -> list[list[float]]:
        yc = cor.sample_y(s_c) - 0.015
        pts = []
        for lat_c in (16.6, 14.4, 12.2, 10.0):
            x, z = cor.xz(s_c, lat_c)
            pts.append([r2(x), r2(yc), r2(z), 0.0])
        return pts

    def build_slip_exit_r(s0: float, s1: float) -> list[list[float]]:
        pts = []
        for k in range(7):
            u = k / 6.0
            sk = s0 + (s1 - s0) * u
            lk = 9.8 + 6.8 * smoothstep(u)
            f = cor.sample(sk, lk)
            pts.append([r2(f["x"]), r2(f["y"] - 0.012), r2(f["z"]), 0.0])
        return pts

    cp_conn_r780 = build_cross_conn(JCT_2_S)
    cp_conn_r1385 = build_cross_conn(JCT_3_S)
    cp_conn_r1605 = build_cross_conn(JCT_4_S)
    cp_slip_den_hung = build_slip_exit_r(1120.0, 1156.0)
    cp_slip_hiep_phu = build_slip_exit_r(1862.0, 1898.0)

    # 5. sr_thong_nhat_w (Stage 1 preserved 100% — 130 m West into Dong Hoa at s = 780 m)
    y_jct2 = cor.sample_y(JCT_2_S) - 0.015
    tn_skew = math.radians(10.0)
    tn_dir_s, tn_dir_lat = math.sin(tn_skew), -math.cos(tn_skew)
    cp_tn: list[list[float]] = []
    y_prev_tn = y_jct2
    for k in range(9):
        d_k = 130.0 * (k / 8.0)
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

    # 6. Stage 2 Stop 8: plaza_den_hung_e (14.0 m wide paved ceremonial loop SE through hero_den_hung_gate!)
    #    Branches off song_hanh_right_e_ind at (1,163, +16.6) with R=22 m -> straight SE at s=1,185.0 m
    #    from lat=+38.6..+66.0 m right through hero_den_hung_gate (s=1,185, lat=+46.0) -> 180 deg forest
    #    loop R=21 m (apex lat=+87 m) -> straight NW at s=1,227.0 m -> R=22 m merge back at (1,249, +16.6)!
    y_dh = cor.sample_y(DEN_HUNG_S)
    dh_slat: list[tuple[float, float]] = []
    # Entry quarter-circle R=22.0 m from (1163, 16.6) tangent +s to (1185, 38.6) tangent +lat
    dh_slat.append((1158.0, 16.6))
    for k in range(7):
        ang = (math.pi * 0.5) * (k / 6.0)
        dh_slat.append((1163.0 + 22.0 * math.sin(ang), 38.6 - 22.0 * math.cos(ang)))
    # Straight through hero_den_hung_gate (s=1185, lat=46.0)
    for lat_k in (46.0, 56.0, 66.0):
        dh_slat.append((DEN_HUNG_S, lat_k))
    # Ceremonial turnaround semicircle R=21.0 m behind gate (center s=1206, lat=66.0)
    for k in range(1, 13):
        ang = math.pi * (k / 12.0)
        dh_slat.append((1206.0 - 21.0 * math.cos(ang), 66.0 + 21.0 * math.sin(ang)))
    # Straight NW return arm at s=1227.0 m
    for lat_k in (56.0, 46.0, 38.6):
        dh_slat.append((1227.0, lat_k))
    # Exit quarter-circle R=22.0 m from (1227, 38.6) tangent -lat to (1249, 16.6) tangent +s
    for k in range(1, 7):
        ang = (math.pi * 0.5) * (k / 6.0)
        dh_slat.append((1249.0 - 22.0 * math.cos(ang), 38.6 - 22.0 * math.sin(ang)))
    dh_slat.append((1254.0, 16.6))
    cp_den_hung = [[r2(cor.xz(si, li)[0]), r2(y_dh), r2(cor.xz(si, li)[1]), 0.0] for si, li in dh_slat]

    # 7. Stage 2 Stop 10-12 Connected NW Repair Loop (10.5 m paved):
    #    sr_duong_thong_nhat_w (s=1,385) -> sr_gara_binh_an_loop (lat=-48 m, straight through hero_gara_binh_an!)
    #    -> sr_duong_so_4_w (s=1,605)! Exact 0.000 m seam continuity, min_R = 20.0 m >= 18.0 m!
    y_jct3 = cor.sample_y(JCT_3_S) - 0.012
    y_gara = cor.sample_y(GARA_S)
    y_jct4 = cor.sample_y(JCT_4_S) - 0.012
    r_gl = 20.0

    # 7a. sr_duong_thong_nhat_w: (1385, -10.2) -> (1385, -28.0) -> quarter arc R=20 m -> (1405, -48.0)
    dt_slat: list[tuple[float, float]] = [(JCT_3_S, -10.2), (JCT_3_S, -19.0), (JCT_3_S, -28.0)]
    for k in range(1, 7):
        ang = (math.pi * 0.5) * (k / 6.0)
        dt_slat.append((JCT_3_S + r_gl * (1.0 - math.cos(ang)), -28.0 - r_gl * math.sin(ang)))
    cp_duong_tn: list[list[float]] = []
    for i, (si, li) in enumerate(dt_slat):
        u = i / float(len(dt_slat) - 1)
        yi = y_jct3 + (y_gara - y_jct3) * smoothstep(u)
        x, z = cor.xz(si, li)
        cp_duong_tn.append([r2(x), r2(yi), r2(z), 0.0])

    # 7b. sr_gara_binh_an_loop: straight NE at lat = -48.0 m from s = 1,405.0 -> 1,585.0 m (180.0 m straight!)
    cp_gara_loop: list[list[float]] = [list(cp_duong_tn[-1])]
    n_gl = 9
    for k in range(1, n_gl + 1):
        sk = 1405.0 + 180.0 * (k / float(n_gl))
        x, z = cor.xz(sk, GARA_LAT)
        cp_gara_loop.append([r2(x), r2(y_gara), r2(z), 0.0])

    # 7c. sr_duong_so_4_w: (1585, -48.0) -> quarter arc R=20 m -> (1605, -28.0) -> (1605, -10.2)
    ds4_slat: list[tuple[float, float]] = []
    for k in range(1, 7):
        ang = (math.pi * 0.5) * (k / 6.0)
        ds4_slat.append((1585.0 + r_gl * math.sin(ang), -28.0 - r_gl * math.cos(ang)))
    ds4_slat.extend([(JCT_4_S, -19.0), (JCT_4_S, -10.2)])
    cp_duong_so4: list[list[float]] = [list(cp_gara_loop[-1])]
    for i, (si, li) in enumerate(ds4_slat):
        u = (i + 1) / float(len(ds4_slat))
        yi = y_gara + (y_jct4 - y_gara) * smoothstep(u)
        x, z = cor.xz(si, li)
        cp_duong_so4.append([r2(x), r2(yi), r2(z), 0.0])

    # 8. Stage 2 Stop 15: apron_hiep_phu_fuel_e (11.0 m paved live fuel apron off song_hanh_right_e_ind!)
    #    Smooth S-curve entry s=1,900..1,948 m (L=48 m -> min_R=20.9 m >= 18.0 m) -> 24 m dead-straight
    #    at lat=+35.0 m through hero_tram_xang_hiep_phu open local-X lane (s=1,948..1,972 m) ->
    #    smooth S-curve exit s=1,972..2,020 m back onto song_hanh_right_e_ind!
    y_hp = cor.sample_y(HIEP_PHU_S)
    cp_hp_fuel: list[list[float]] = []
    for k in range(8):
        u = k / 7.0
        sk = 1900.0 + 48.0 * u
        lk = 16.6 + (HIEP_PHU_LAT - 16.6) * smoothstep(u)
        x, z = cor.xz(sk, lk)
        cp_hp_fuel.append([r2(x), r2(y_hp), r2(z), 0.0])
    for sk in (1956.0, HIEP_PHU_S, 1964.0, 1972.0):
        x, z = cor.xz(sk, HIEP_PHU_LAT)
        cp_hp_fuel.append([r2(x), r2(y_hp), r2(z), 0.0])
    for k in range(1, 8):
        u = k / 7.0
        sk = 1972.0 + 48.0 * u
        lk = HIEP_PHU_LAT - (HIEP_PHU_LAT - 16.6) * smoothstep(u)
        x, z = cor.xz(sk, lk)
        cp_hp_fuel.append([r2(x), r2(y_hp), r2(z), 0.0])

    # 9. Stage 2 Frontier: km02_turnaround_loop (w = 11.0 m, min_R >= 19.5 m >= 18.0 m)
    #    Branches off ml_xalo_km02 at s = 2,060.0 m -> flares cleanly outside the 5 roadwork barriers at
    #    s = 2,096 m (lat = -8..+8 m) -> R = 21.0 m bulb apex at s = 2,125 m -> rejoins SB at s = 2,060 m!
    y_ta = cor.sample_y(TURNAROUND_S)
    ta_s0 = 2060.0
    ta_flare = 44.0
    ta_r = 21.0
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
        {"id": "n_ml_2100", "pos": cp_ml[-1][:3], "kind": "turnaround", "sector_id": "seg_01_tphcm_bxmd"},
        {"id": "n_bxmd_apron_in", "pos": cp_apron[0][:3], "kind": "terminal", "sector_id": "seg_01_tphcm_bxmd"},
        {"id": "n_bxmd_apron_out", "pos": cp_apron[-1][:3], "kind": "junction", "sector_id": "seg_01_tphcm_bxmd"},
        {"id": "n_jct_ds13_xlhn", "pos": cp_ds13[-1][:3], "kind": "junction", "sector_id": "seg_01_tphcm_bxmd"},
        {"id": "n_sh_r_0", "pos": cp_sh_r_urb[0][:3], "kind": "waypoint", "sector_id": "seg_01_tphcm_bxmd"},
        {"id": "n_sh_r_680", "pos": cp_sh_r_urb[-1][:3], "kind": "waypoint", "sector_id": "seg_01_tphcm_bxmd"},
        {"id": "n_sh_r_2060", "pos": cp_sh_r_ind[-1][:3], "kind": "junction", "sector_id": "seg_01_tphcm_bxmd"},
        {"id": "n_sh_l_0", "pos": cp_sh_l_urb[0][:3], "kind": "waypoint", "sector_id": "seg_01_tphcm_bxmd"},
        {"id": "n_sh_l_680", "pos": cp_sh_l_urb[-1][:3], "kind": "waypoint", "sector_id": "seg_01_tphcm_bxmd"},
        {"id": "n_sh_l_2060", "pos": cp_sh_l_ind[-1][:3], "kind": "junction", "sector_id": "seg_01_tphcm_bxmd"},
        {"id": "n_conn_r780_e", "pos": cp_conn_r780[0][:3], "kind": "junction", "sector_id": "seg_01_tphcm_bxmd"},
        {"id": "n_conn_r780_w", "pos": cp_conn_r780[-1][:3], "kind": "junction", "sector_id": "seg_01_tphcm_bxmd"},
        {"id": "n_conn_r1385_e", "pos": cp_conn_r1385[0][:3], "kind": "junction", "sector_id": "seg_01_tphcm_bxmd"},
        {"id": "n_conn_r1385_w", "pos": cp_conn_r1385[-1][:3], "kind": "junction", "sector_id": "seg_01_tphcm_bxmd"},
        {"id": "n_conn_r1605_e", "pos": cp_conn_r1605[0][:3], "kind": "junction", "sector_id": "seg_01_tphcm_bxmd"},
        {"id": "n_conn_r1605_w", "pos": cp_conn_r1605[-1][:3], "kind": "junction", "sector_id": "seg_01_tphcm_bxmd"},
        {"id": "n_slip_dh_in", "pos": cp_slip_den_hung[0][:3], "kind": "junction", "sector_id": "seg_01_tphcm_bxmd"},
        {"id": "n_slip_dh_out", "pos": cp_slip_den_hung[-1][:3], "kind": "junction", "sector_id": "seg_01_tphcm_bxmd"},
        {"id": "n_slip_hp_in", "pos": cp_slip_hiep_phu[0][:3], "kind": "junction", "sector_id": "seg_01_tphcm_bxmd"},
        {"id": "n_slip_hp_out", "pos": cp_slip_hiep_phu[-1][:3], "kind": "junction", "sector_id": "seg_01_tphcm_bxmd"},
        {"id": "n_jct_thong_nhat", "pos": cp_tn[0][:3], "kind": "junction", "sector_id": "seg_01_tphcm_bxmd"},
        {"id": "n_thong_nhat_end", "pos": cp_tn[-1][:3], "kind": "waypoint", "sector_id": "seg_01_tphcm_bxmd"},
        {"id": "n_den_hung_in", "pos": cp_den_hung[0][:3], "kind": "junction", "sector_id": "seg_01_tphcm_bxmd"},
        {"id": "n_den_hung_out", "pos": cp_den_hung[-1][:3], "kind": "junction", "sector_id": "seg_01_tphcm_bxmd"},
        {"id": "n_jct_duong_tn", "pos": cp_duong_tn[0][:3], "kind": "junction", "sector_id": "seg_01_tphcm_bxmd"},
        {"id": "n_gara_loop_in", "pos": cp_duong_tn[-1][:3], "kind": "waypoint", "sector_id": "seg_01_tphcm_bxmd"},
        {"id": "n_gara_loop_out", "pos": cp_gara_loop[-1][:3], "kind": "waypoint", "sector_id": "seg_01_tphcm_bxmd"},
        {"id": "n_jct_duong_so4", "pos": cp_duong_so4[-1][:3], "kind": "junction", "sector_id": "seg_01_tphcm_bxmd"},
        {"id": "n_hp_fuel_in", "pos": cp_hp_fuel[0][:3], "kind": "fuel", "sector_id": "seg_01_tphcm_bxmd"},
        {"id": "n_hp_fuel_out", "pos": cp_hp_fuel[-1][:3], "kind": "junction", "sector_id": "seg_01_tphcm_bxmd"},
        {"id": "n_turnaround_km02_in", "pos": cp_ta[0][:3], "kind": "turnaround", "sector_id": "seg_01_tphcm_bxmd"},
        {"id": "n_turnaround_km02_out", "pos": cp_ta[-1][:3], "kind": "turnaround", "sector_id": "seg_01_tphcm_bxmd"},
    ]

    edges = [
        {
            "id": "ml_xalo_km02",
            "from": "n_ml_0",
            "to": "n_ml_2100",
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
            "to": "n_sh_r_2060",
            "profile": "frontage_2lane",
            "lanes_fwd": 2,
            "lanes_rev": 0,
            "width_m": 7.4,
            "outer_shoulder": "gravel",
            "sidewalk_side": "right",
            "speed_limit_kmh": 40,
            "bridge": False,
            "is_mainline": False,
            "zone_id": "kcn_binh_an",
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
            "to": "n_sh_l_2060",
            "profile": "frontage_2lane",
            "lanes_fwd": 0,
            "lanes_rev": 2,
            "width_m": 7.4,
            "outer_shoulder": "gravel",
            "sidewalk_side": "left",
            "speed_limit_kmh": 40,
            "bridge": False,
            "is_mainline": False,
            "zone_id": "kcn_binh_an",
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
            "id": "conn_sh_r_1135",
            "from": "n_slip_dh_in",
            "to": "n_slip_dh_out",
            "profile": "ramp_1lane",
            "lanes_fwd": 1,
            "lanes_rev": 0,
            "width_m": 8.0,
            "speed_limit_kmh": 40,
            "bridge": False,
            "is_mainline": False,
            "zone_id": "kcn_binh_an",
            "s_start_m": 1120.0,
            "control_points": cp_slip_den_hung,
        },
        {
            "id": "plaza_den_hung_e",
            "from": "n_den_hung_in",
            "to": "n_den_hung_out",
            "profile": "plaza_apron",
            "lanes_fwd": 2,
            "lanes_rev": 0,
            "width_m": 14.0,
            "sidewalk_side": "none",
            "speed_limit_kmh": 30,
            "bridge": False,
            "is_mainline": False,
            "zone_id": "kcn_binh_an",
            "s_start_m": 1158.0,
            "control_points": cp_den_hung,
        },
        {
            "id": "conn_sh_r_1385",
            "from": "n_conn_r1385_e",
            "to": "n_conn_r1385_w",
            "profile": "ramp_1lane",
            "lanes_fwd": 1,
            "lanes_rev": 1,
            "width_m": 9.0,
            "speed_limit_kmh": 30,
            "bridge": False,
            "is_mainline": False,
            "zone_id": "kcn_binh_an",
            "s_start_m": JCT_3_S,
            "control_points": cp_conn_r1385,
        },
        {
            "id": "sr_duong_thong_nhat_w",
            "from": "n_jct_duong_tn",
            "to": "n_gara_loop_in",
            "profile": "side_road",
            "lanes_fwd": 1,
            "lanes_rev": 1,
            "width_m": 10.5,
            "outer_shoulder": "brick",
            "sidewalk_side": "both",
            "speed_limit_kmh": 35,
            "bridge": False,
            "is_mainline": False,
            "zone_id": "kcn_binh_an",
            "s_start_m": JCT_3_S,
            "control_points": cp_duong_tn,
        },
        {
            "id": "sr_gara_binh_an_loop",
            "from": "n_gara_loop_in",
            "to": "n_gara_loop_out",
            "profile": "side_road",
            "lanes_fwd": 1,
            "lanes_rev": 1,
            "width_m": 10.5,
            "outer_shoulder": "gravel",
            "sidewalk_side": "none",
            "speed_limit_kmh": 25,
            "bridge": False,
            "is_mainline": False,
            "zone_id": "gara_binh_an",
            "s_start_m": 1405.0,
            "control_points": cp_gara_loop,
        },
        {
            "id": "sr_duong_so_4_w",
            "from": "n_gara_loop_out",
            "to": "n_jct_duong_so4",
            "profile": "side_road",
            "lanes_fwd": 1,
            "lanes_rev": 1,
            "width_m": 10.5,
            "outer_shoulder": "brick",
            "sidewalk_side": "both",
            "speed_limit_kmh": 35,
            "bridge": False,
            "is_mainline": False,
            "zone_id": "gara_binh_an",
            "s_start_m": 1585.0,
            "control_points": cp_duong_so4,
        },
        {
            "id": "conn_sh_r_1605",
            "from": "n_conn_r1605_e",
            "to": "n_conn_r1605_w",
            "profile": "ramp_1lane",
            "lanes_fwd": 1,
            "lanes_rev": 1,
            "width_m": 9.0,
            "speed_limit_kmh": 30,
            "bridge": False,
            "is_mainline": False,
            "zone_id": "gara_binh_an",
            "s_start_m": JCT_4_S,
            "control_points": cp_conn_r1605,
        },
        {
            "id": "conn_sh_r_1880",
            "from": "n_slip_hp_in",
            "to": "n_slip_hp_out",
            "profile": "ramp_1lane",
            "lanes_fwd": 1,
            "lanes_rev": 0,
            "width_m": 8.0,
            "speed_limit_kmh": 40,
            "bridge": False,
            "is_mainline": False,
            "zone_id": "tram_xang_hiep_phu",
            "s_start_m": 1862.0,
            "control_points": cp_slip_hiep_phu,
        },
        {
            "id": "apron_hiep_phu_fuel_e",
            "from": "n_hp_fuel_in",
            "to": "n_hp_fuel_out",
            "profile": "plaza_apron",
            "lanes_fwd": 2,
            "lanes_rev": 0,
            "width_m": 11.0,
            "sidewalk_side": "none",
            "speed_limit_kmh": 20,
            "bridge": False,
            "is_mainline": False,
            "zone_id": "tram_xang_hiep_phu",
            "s_start_m": 1900.0,
            "control_points": cp_hp_fuel,
        },
        {
            "id": "km02_turnaround_loop",
            "from": "n_turnaround_km02_in",
            "to": "n_turnaround_km02_out",
            "profile": "turnaround_loop",
            "lanes_fwd": 1,
            "lanes_rev": 0,
            "width_m": 11.0,
            "outer_shoulder": "gravel",
            "sidewalk_side": "none",
            "speed_limit_kmh": 25,
            "bridge": False,
            "is_mainline": False,
            "zone_id": "tram_xang_hiep_phu",
            "s_start_m": ta_s0,
            "control_points": cp_ta,
        },
    ]

    connector_out = {
        "node_id": "n_ml_2100",
        "edge_id": "ml_xalo_km02",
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

    gara_pit = cor.sample(GARA_S, GARA_LAT, y_override=y_gara)
    hp_pad = cor.sample(HIEP_PHU_S, HIEP_PHU_LAT, y_override=y_hp)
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
        "gara_loop_cps": cp_gara_loop,
        "gara_pit": gara_pit,
        "gara_y": y_gara,
        "hp_pad": hp_pad,
        "hp_y": y_hp,
        "dh_y": y_dh,
        "ta_cps": cp_ta,
        "connector_out": connector_out,
        "edges_by_id": {e["id"]: e for e in edges},
    }
    return graph, meta


def build_hero_placements(cor: RealCorridorSampler, dem: DemSampler, meta: dict) -> list[dict]:
    """Place ALL 15 Hero Landmark GLBs (11 Stage 1 instances + 9 Stage 2 instances = 20 total)."""
    heroes: list[dict] = []
    ay = meta["apron_y"]
    nw_face_yaw = yaw_facing_dir(ML_RIGHT_X, ML_RIGHT_Z)
    se_face_yaw = yaw_facing_dir(-ML_RIGHT_X, -ML_RIGHT_Z)

    # ---- STAGE 1 HEROES (Preserved 100%) ----
    bx_x, bx_z = cor.xz(108.0, meta["apron_lat"] + 21.5)
    heroes.append({
        "id": "hero_bxmd_moi_terminal",
        "asset": "hero_bxmd_moi_terminal",
        "asset_type": "hero_bxmd_moi_terminal",
        "glb_path": ASSET_PATHS["hero_bxmd_moi_terminal"],
        "pos": [r2(bx_x), r2(ay), r2(bx_z)],
        "yaw_rad": r4(se_face_yaw),
        "yaw_deg": r2(math.degrees(se_face_yaw)),
        "scale": [1.0, 1.0, 1.0],
        "pad_radius_m": 54.0,
        "s_m": 108.0,
        "label_vi": "Bến Xe Miền Đông Mới",
        "label_en": "New Mien Dong Bus Terminal",
    })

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

    sr_f = cor.sample(392.0, 53.5)
    sr_y = r2(sr_f["y"] * 0.75 + dem.sample(sr_f["x"], sr_f["z"]) * 0.25)
    heroes.append({
        "id": "hero_red_showroom_corner",
        "asset": "hero_red_showroom_corner",
        "asset_type": "hero_red_showroom_corner",
        "glb_path": ASSET_PATHS["hero_red_showroom_corner"],
        "pos": [r2(sr_f["x"]), sr_y, r2(sr_f["z"])],
        "yaw_rad": r4(se_face_yaw),
        "yaw_deg": r2(math.degrees(se_face_yaw)),
        "scale": [1.0, 1.0, 1.0],
        "pad_radius_m": 18.0,
        "s_m": 392.0,
        "label_vi": "Showroom Ô Tô Thủ Đức",
        "label_en": "Thu Duc Auto Showroom",
    })

    st_f = cor.sample(490.0, 37.5)
    heroes.append({
        "id": "hero_metro_suoi_tien",
        "asset": "hero_metro_suoi_tien",
        "asset_type": "hero_metro_suoi_tien",
        "glb_path": ASSET_PATHS["hero_metro_suoi_tien"],
        "pos": [r2(st_f["x"]), r2(st_f["y"]), r2(st_f["z"])],
        "yaw_rad": r4(cor.yaw_ml),
        "yaw_deg": r2(math.degrees(cor.yaw_ml)),
        "scale": [1.0, 1.0, 1.0],
        "length_m": 88.0,
        "width_m": 24.04,
        "s_m": 490.0,
        "label_vi": "Ga Metro Bến Xe Suối Tiên",
        "label_en": "Suoi Tien Terminal Metro Station",
    })

    viaduct_specs = [
        (1, 356.4, 37.5, 0.0, 1.12),
        (2, 392.2, 37.5, 0.0, 1.12),
        (3, 428.1, 37.5, 0.0, 1.12),
        (4, 549.5, 39.8, -14.0, 1.02),
        (5, 578.8, 52.8, -34.0, 1.02),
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

    # ---- STAGE 2 HEROES (8 NEW Hero GLBs, 9 instances!) ----
    # 8. hero_kcn_factory_blue_white #1 (Stop 7 NW Belt 2 KCN Binh An) & #2 (Stop 9 Dosan Industrial Block)
    for idx_k, sk, latk in ((1, 1118.0, -68.0), (2, 1320.0, -45.5)):
        fk = cor.sample(sk, latk)
        yk = r2(fk["y"] * 0.75 + dem.sample(fk["x"], fk["z"]) * 0.25)
        heroes.append({
            "id": f"hero_kcn_factory_blue_white_{idx_k:02d}",
            "asset": "hero_kcn_factory_blue_white",
            "asset_type": "hero_kcn_factory_blue_white",
            "glb_path": ASSET_PATHS["hero_kcn_factory_blue_white"],
            "pos": [r2(fk["x"]), yk, r2(fk["z"])],
            "yaw_rad": r4(nw_face_yaw),
            "yaw_deg": r2(math.degrees(nw_face_yaw)),
            "scale": [1.0, 1.0, 1.0],
            "pad_radius_m": 44.0,
            "s_m": r2(sk),
            "label_vi": f"Nhà Máy KCN Bình An #{idx_k}",
            "label_en": f"Binh An Industrial Plant #{idx_k}",
        })

    # 9. hero_den_hung_gate (Stop 8 SE: dead-centered over straight SE arm of plaza_den_hung_e!)
    #    Local +Z faces NW toward Xa Lo Ha Noi (-ML_RIGHT); road drives straight through |X|<=5.80 m arch!
    dh_f = cor.sample(DEN_HUNG_S, 46.0, y_override=meta["dh_y"])
    heroes.append({
        "id": "hero_den_hung_gate",
        "asset": "hero_den_hung_gate",
        "asset_type": "hero_den_hung_gate",
        "glb_path": ASSET_PATHS["hero_den_hung_gate"],
        "pos": [r2(dh_f["x"]), r2(dh_f["y"]), r2(dh_f["z"])],
        "yaw_rad": r4(se_face_yaw),
        "yaw_deg": r2(math.degrees(se_face_yaw)),
        "scale": [1.0, 1.0, 1.0],
        "pad_radius_m": 38.0,
        "s_m": DEN_HUNG_S,
        "label_vi": "Cổng Đền Tưởng Niệm Các Vua Hùng",
        "label_en": "Hung Kings Memorial Park Gate",
    })

    # 10. hero_tram_xang_binh_an (Stop 11 SE: blue/white canopy + orange-roof rear office at local Z=-7 m)
    txba_f = cor.sample(1495.0, 35.5)
    heroes.append({
        "id": "hero_tram_xang_binh_an",
        "asset": "hero_tram_xang_binh_an",
        "asset_type": "hero_tram_xang_binh_an",
        "glb_path": ASSET_PATHS["hero_tram_xang_binh_an"],
        "pos": [r2(txba_f["x"]), r2(txba_f["y"]), r2(txba_f["z"])],
        "yaw_rad": r4(se_face_yaw),
        "yaw_deg": r2(math.degrees(se_face_yaw)),
        "scale": [1.0, 1.0, 1.0],
        "pad_radius_m": 32.0,
        "s_m": 1495.0,
        "label_vi": "Cửa Hàng Xăng Dầu Bình An",
        "label_en": "Binh An Petrol Station",
    })

    # 11. hero_gara_binh_an (Stop 12 LIVE REPAIR BAY on sr_gara_binh_an_loop: open center bay along local Z!)
    gp = meta["gara_pit"]
    heroes.append({
        "id": "hero_gara_binh_an",
        "asset": "hero_gara_binh_an",
        "asset_type": "hero_gara_binh_an",
        "glb_path": ASSET_PATHS["hero_gara_binh_an"],
        "pos": [r2(gp["x"]), r2(gp["y"]), r2(gp["z"])],
        "yaw_rad": r4(cor.yaw_ml),
        "yaw_deg": r2(math.degrees(cor.yaw_ml)),
        "scale": [1.0, 1.0, 1.0],
        "pad_radius_m": 34.0,
        "s_m": GARA_S,
        "label_vi": "Gara Ô Tô Bình An",
        "label_en": "Binh An Coach Repair Garage",
    })

    # 12. hero_tong_kho_dai_an (Stop 14 NW: white/amber drive-through portal facing SE toward highway!)
    tk_f = cor.sample(1825.0, -30.5)
    heroes.append({
        "id": "hero_tong_kho_dai_an",
        "asset": "hero_tong_kho_dai_an",
        "asset_type": "hero_tong_kho_dai_an",
        "glb_path": ASSET_PATHS["hero_tong_kho_dai_an"],
        "pos": [r2(tk_f["x"]), r2(tk_f["y"]), r2(tk_f["z"])],
        "yaw_rad": r4(nw_face_yaw),
        "yaw_deg": r2(math.degrees(nw_face_yaw)),
        "scale": [1.0, 1.0, 1.0],
        "pad_radius_m": 30.0,
        "s_m": 1825.0,
        "label_vi": "Tổng Kho Đại An",
        "label_en": "Dai An Logistics Depot Gate",
    })

    # 13. hero_nha_may_ngk_saigon (Stop 15 NW: silver/blue/red modern beverage plant behind white_precast fence)
    ngk_f = cor.sample(1948.0, -44.5)
    heroes.append({
        "id": "hero_nha_may_ngk_saigon",
        "asset": "hero_nha_may_ngk_saigon",
        "asset_type": "hero_nha_may_ngk_saigon",
        "glb_path": ASSET_PATHS["hero_nha_may_ngk_saigon"],
        "pos": [r2(ngk_f["x"]), r2(ngk_f["y"]), r2(ngk_f["z"])],
        "yaw_rad": r4(nw_face_yaw),
        "yaw_deg": r2(math.degrees(nw_face_yaw)),
        "scale": [1.0, 1.0, 1.0],
        "pad_radius_m": 48.0,
        "s_m": 1948.0,
        "label_vi": "Nhà Máy Nước Giải Khát Sài Gòn",
        "label_en": "Saigon Beverage Plant",
    })

    # 14. hero_tram_xang_hiep_phu (Stop 15 SE LIVE FUEL PAD on apron_hiep_phu_fuel_e!)
    #     Local +Z faces NW (-ML_RIGHT) toward highway -> rear office at local Z=-9.8m sits at lat=+44.8m,
    #     twin pump islands sit at lat=+30.2m & +39.8m, open drive-through lane along local X at lat=+35.0m!
    hp = meta["hp_pad"]
    heroes.append({
        "id": "hero_tram_xang_hiep_phu",
        "asset": "hero_tram_xang_hiep_phu",
        "asset_type": "hero_tram_xang_hiep_phu",
        "glb_path": ASSET_PATHS["hero_tram_xang_hiep_phu"],
        "pos": [r2(hp["x"]), r2(hp["y"]), r2(hp["z"])],
        "yaw_rad": r4(se_face_yaw),
        "yaw_deg": r2(math.degrees(se_face_yaw)),
        "scale": [1.0, 1.0, 1.0],
        "pad_radius_m": 42.0,
        "s_m": HIEP_PHU_S,
        "label_vi": "Trạm Xăng Dầu Hiệp Phú 2",
        "label_en": "Hiep Phu 2 Fuel Station",
    })

    # 15. hero_dai_ly_xe_tai_dongnam (Stop 15 SE: modern glass truck dealership cleanly past fuel exit apron!)
    dn_f = cor.sample(2020.0, 42.5)
    heroes.append({
        "id": "hero_dai_ly_xe_tai_dongnam",
        "asset": "hero_dai_ly_xe_tai_dongnam",
        "asset_type": "hero_dai_ly_xe_tai_dongnam",
        "glb_path": ASSET_PATHS["hero_dai_ly_xe_tai_dongnam"],
        "pos": [r2(dn_f["x"]), r2(dn_f["y"]), r2(dn_f["z"])],
        "yaw_rad": r4(se_face_yaw),
        "yaw_deg": r2(math.degrees(se_face_yaw)),
        "scale": [1.0, 1.0, 1.0],
        "pad_radius_m": 32.0,
        "s_m": 2020.0,
        "label_vi": "Đại Lý Xe Tải Đông Nam",
        "label_en": "Dong Nam Commercial Truck Dealership",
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
    """Place ALL 19 building GLBs across 3 Belts (Km 0.00-2.10) with ZERO city_blocks & ZERO overlaps."""
    placed: list[dict] = []
    obbs: list[tuple[float, float, float, float, float]] = []
    first_path_emitted: set[str] = set()

    # Seed OBB exclusion list with EVERY hero (overhead portals get tight pad; ground heroes get full envelope!)
    for h in heroes:
        atype = h["asset"]
        if atype == "hero_gantry_qcvn_km01":
            continue
        if atype == "hero_metro_viaduct_span":
            obbs.append((h["pos"][0], h["pos"][2], 12.0, 36.0, float(h["yaw_rad"])))
            continue
        if atype in ("hero_bxmd_gate", "hero_den_hung_gate", "hero_tong_kho_dai_an"):
            obbs.append(hero_world_obb(h, extra_pad=4.0))
            continue
        obbs.append(hero_world_obb(h, extra_pad=4.0))

    # Protect BXMD Moi fenced compound core ONLY against Belt 2-3 buildings (NOT BXMD landscaping!)
    bx_cx, bx_cz = cor.xz(108.0, 108.0)
    bxmd_compound_obb = (bx_cx, bx_cz, 62.0, 138.0, cor.yaw_ml)

    tint_idx = 0
    nw_face_yaw = yaw_facing_dir(ML_RIGHT_X, ML_RIGHT_Z)
    se_face_yaw = yaw_facing_dir(-ML_RIGHT_X, -ML_RIGHT_Z)

    def try_place(
        cx: float,
        cz: float,
        y_ref: float,
        yaw_rad: float,
        asset: str,
        s_m: float,
        belt: int,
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

        c0, _ = edge_idx.min_clearance(cx, cz)
        if c0 < min_road_clear + 1.5:
            return False
        for px, pz in obb_corners_xz(cx, cz, ew, ed, yw):
            cp, _ = edge_idx.min_clearance(px, pz)
            if cp < min_road_clear:
                return False

        cand = (cx, cz, ew, ed, yw)
        if obb_overlap_sat(cand, bxmd_compound_obb, pad=pad_obb):
            return False
        for prev in obbs:
            if obb_overlap_sat(cand, prev, pad=pad_obb):
                return False

        y_dem = dem.sample(cx, cz)
        if is_skyline or belt == 3:
            yg = max(WATER_Y_M + 0.45, y_ref * 0.40 + y_dem * 0.60 - 0.25)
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
            "belt": belt,
        }
        if asset not in first_path_emitted:
            item["asset_path"] = ASSET_PATHS[asset]
            first_path_emitted.add(asset)
        if is_skyline or belt == 3:
            item["is_skyline"] = True
        placed.append(item)
        obbs.append(cand)
        return True

    # =========================================================================
    # PART 1: STAGE 1 BELT 1 (Km 0.00 - Km 1.05 — Preserved 100%)
    # =========================================================================
    for s_cc, lat_cc in ((195.0, -29.5), (345.0, -29.8), (520.0, -29.5), (655.0, -29.5), (754.0, -30.5), (806.0, -30.5)):
        f = cor.sample(s_cc, lat_cc)
        try_place(
            f["x"], f["z"], f["y"], nw_face_yaw, "kit_vn_corner_cafe", s_cc, belt=1,
            sc_xz=round(rng.uniform(0.96, 1.04), 2), sc_y=round(rng.uniform(0.96, 1.05), 2),
            min_road_clear=2.6, pad_obb=1.2,
        )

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
        lat_v = -rng.uniform(28.0, 31.8)
        yaw_j = nw_face_yaw + math.radians(rng.uniform(-2.2, 2.2))
        sc_xz = round(rng.uniform(0.95, 1.08), 2)
        sc_y = round(rng.uniform(0.92, 1.12), 2)
        f = cor.sample(s_cur, lat_v)
        if try_place(f["x"], f["z"], f["y"], yaw_j, asset, s_cur, belt=1, sc_xz=sc_xz, sc_y=sc_y, min_road_clear=2.6, pad_obb=0.9):
            th_i += 1
            s_cur += rng.uniform(14.5, 18.5) if (th_i % 4 == 0) else rng.uniform(9.8, 12.6)
        else:
            s_cur += 7.5

    # sr_thong_nhat_w Cross-Street Buildings (Km 0.8)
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
                asset, JCT_2_S, belt=1,
                sc_xz=round(rng.uniform(0.95, 1.05), 2), sc_y=round(rng.uniform(0.94, 1.08), 2),
                min_road_clear=2.6, pad_obb=1.0,
            )

    # Stage 1 SE Steel Depots & Commercial Townhouses + Duong So 13 Houses
    for s_sd in (645.0, 735.0):
        f = cor.sample(s_sd, 32.5)
        try_place(f["x"], f["z"], f["y"], se_face_yaw, "kit_vn_shop_steel_depot", s_sd, belt=1, min_road_clear=2.8, pad_obb=1.5)

    se_spots_km01 = [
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
    for s_se, lat_se, asset_se in se_spots_km01:
        f = cor.sample(s_se, lat_se)
        try_place(
            f["x"], f["z"], f["y"], se_face_yaw + math.radians(rng.uniform(-1.8, 1.8)),
            asset_se, s_se, belt=1,
            sc_xz=round(rng.uniform(0.96, 1.05), 2), sc_y=round(rng.uniform(0.95, 1.08), 2),
            min_road_clear=2.6, pad_obb=1.1,
        )

    for d_d13, atype_d13 in ((112.0, "kit_vn_townhouse_c"), (134.0, "kit_vn_townhouse_a"), (156.0, "kit_vn_townhouse_b")):
        smp = sample_polyline_at_s(meta["ds13_cps"], d_d13)
        px = smp["x"] - smp["rx"] * 18.0
        pz = smp["z"] - smp["rz"] * 18.0
        try_place(px, pz, smp["y"], yaw_facing_dir(smp["rx"], smp["rz"]), atype_d13, 270.0, belt=1, sc_xz=0.98, sc_y=0.96, min_road_clear=2.8, pad_obb=1.2)

    # Stop 6 (s = 840..1,035 m): 4 kit_vn_machinery_yard Compounds (Bai 68) + interspersed houses
    for s_yd, lat_yd, yaw_yd in (
        (868.0, 36.5, se_face_yaw),
        (952.0, 36.5, se_face_yaw),
        (878.0, -36.5, nw_face_yaw),
        (962.0, -36.5, nw_face_yaw),
    ):
        f = cor.sample(s_yd, lat_yd)
        ok = try_place(f["x"], f["z"], f["y"], yaw_yd, "kit_vn_machinery_yard", s_yd, belt=1, min_road_clear=3.0, pad_obb=1.6)
        assert ok, f"Failed placing Stage 1 kit_vn_machinery_yard at s={s_yd}, lat={lat_yd}"

    for s_sub, lat_sub, yaw_sub, atype_sub in (
        (838.0, 31.5, se_face_yaw, "kit_vn_townhouse_c"),
        (910.0, 32.0, se_face_yaw, "kit_vn_shophouse_1f_tin"),
        (992.0, 32.5, se_face_yaw, "kit_vn_house_2f_thai_roof"),
        (1030.0, 32.0, se_face_yaw, "kit_vn_shophouse_1f_tin"),
        (842.0, -31.5, nw_face_yaw, "kit_vn_townhouse_c"),
        (920.0, -32.0, nw_face_yaw, "kit_vn_shophouse_1f_tin"),
        (998.0, -32.5, nw_face_yaw, "kit_vn_house_2f_thai_roof"),
        (1038.0, -32.0, nw_face_yaw, "kit_vn_corner_house_concrete"),
    ):
        f = cor.sample(s_sub, lat_sub)
        try_place(f["x"], f["z"], f["y"], yaw_sub, atype_sub, s_sub, belt=1, min_road_clear=2.8, pad_obb=1.4)

    # =========================================================================
    # PART 2: STAGE 2 BELT 1 (Stops 7..16, s = 1,060..2,090 m — Cinema Anti-Repetition!)
    # =========================================================================
    # Carefully curated per Street-View blueprint: NEVER two identical building GLBs adjacent in Belt 1!
    stage2_belt1_nw: list[tuple[float, float, str]] = [
        # Stop 7 (1,060..1,160 m): Xuong Loi Truck Showroom Lot + local shophouses
        (1096.0, -35.0, "kit_vn_truck_showroom_lot"),
        (1134.0, -31.0, "kit_vn_shophouse_1f_tin"),
        (1158.0, -31.0, "kit_vn_corner_house_concrete"),
        # Stop 8 (1,160..1,275 m): Crimson metal hall + KCN twin warehouse
        (1194.0, -33.5, "kit_vn_crimson_metal_hall"),
        (1242.0, -37.5, "kit_vn_kcn_warehouse_twin"),
        # Stop 9 (1,275..1,355 m): Tire shop before hero_kcn_factory_blue_white (s=1,320)
        (1278.0, -31.0, "kit_vn_shophouse_1f_tin"),
        # Stop 10 (1,355..1,455 m): Nga Ba Duong Thong Nhat (s=1,385)
        (1360.0, -32.0, "kit_vn_hydraulic_shop_yellow"),
        (1408.0, -30.5, "kit_vn_corner_house_concrete"),
        (1426.0, -30.5, "kit_vn_shophouse_1f_tin"),
        (1448.0, -32.5, "kit_vn_crimson_metal_hall"),
        # Stop 11-12 (1,455..1,665 m): Gara Loop strip (leave s=1,498..1,542 open window to hero_gara_binh_an!)
        (1474.0, -31.0, "kit_vn_house_2f_thai_roof"),
        (1490.0, -31.0, "kit_vn_house_3f_shutter"),
        (1552.0, -30.8, "kit_vn_shophouse_1f_tin"),
        (1572.0, -31.0, "kit_vn_house_2f_thai_roof"),
        (1632.0, -31.0, "kit_vn_shophouse_1f_tin"),
        (1652.0, -31.0, "kit_vn_house_3f_shutter"),
        # Stop 13 (1,665..1,775 m): Thai roof + rusty crane warehouse + shutter + corner concrete
        (1674.0, -31.0, "kit_vn_house_2f_thai_roof"),
        (1714.0, -36.5, "kit_vn_warehouse_rusty_crane"),
        (1746.0, -31.0, "kit_vn_house_3f_shutter"),
        (1766.0, -31.0, "kit_vn_corner_house_concrete"),
        # Stop 14-15 (1,775..2,020 m): hero_tong_kho_dai_an (1,825) + hero_nha_may_ngk_saigon (1,948)
        (1882.0, -31.0, "kit_vn_shophouse_1f_tin"),
        (2008.0, -31.5, "kit_vn_corner_house_concrete"),
        # Stop 16 (2,020..2,085 m): Truck showroom / house variety beside coconut palm row
        (2052.0, -38.5, "kit_vn_truck_showroom_lot"),
    ]
    for s_b, lat_b, asset_b in stage2_belt1_nw:
        f = cor.sample(s_b, lat_b)
        ok = try_place(
            f["x"], f["z"], f["y"], nw_face_yaw + math.radians(rng.uniform(-1.5, 1.5)),
            asset_b, s_b, belt=1, min_road_clear=2.6, pad_obb=1.2,
        )
        assert ok, f"Failed placing Stage 2 Belt 1 NW {asset_b} at s={s_b}, lat={lat_b}"

    stage2_belt1_se: list[tuple[float, float, str]] = [
        # Stop 7 (1,060..1,160 m): Yellow machinery showroom before Den Hung Plaza
        (1088.0, 35.5, "kit_vn_machinery_yard"),
        (1126.0, 32.0, "kit_vn_shophouse_1f_tin"),
        # Stop 9-10 (1,275..1,455 m): Hung Auto orange excavator yards (behind picket_green fence!) + teal yard
        (1296.0, 35.5, "kit_vn_excavator_yard_orange"),
        (1328.0, 34.5, "kit_vn_shop_steel_depot"),
        (1360.0, 35.5, "kit_vn_excavator_yard_orange"),
        (1402.0, 36.0, "kit_vn_excavator_yard_teal"),
        (1444.0, 32.5, "kit_vn_hydraulic_shop_yellow"),
        # Stop 11-12 (1,455..1,665 m): hero_tram_xang_binh_an (1,495) + teal yards (Kho Tuyen Duong) + machinery yard
        (1538.0, 36.0, "kit_vn_excavator_yard_teal"),
        (1578.0, 32.5, "kit_vn_shophouse_1f_tin"),
        (1612.0, 36.0, "kit_vn_excavator_yard_teal"),
        (1648.0, 36.0, "kit_vn_machinery_yard"),
        # Stop 13 (1,665..1,775 m): Rusty crane warehouses behind blue_grille fence (anti-rep center depot)
        (1694.0, 37.5, "kit_vn_warehouse_rusty_crane"),
        (1726.0, 35.0, "kit_vn_shop_steel_depot"),
        (1756.0, 37.5, "kit_vn_warehouse_rusty_crane"),
        # Stop 14 (1,775..1,885 m): Binh Thang houses + KCN twin warehouse before Hiep Phu fuel apron
        (1796.0, 32.5, "kit_vn_house_2f_thai_roof"),
        (1820.0, 32.5, "kit_vn_shophouse_1f_tin"),
        (1852.0, 40.5, "kit_vn_kcn_warehouse_twin"),
        # Stop 16 (2,040..2,085 m): Co Gioi Vinh Hung teal excavator yard past Dong Nam showroom!
        (2062.0, 44.5, "kit_vn_excavator_yard_teal"),
    ]
    for s_b, lat_b, asset_b in stage2_belt1_se:
        f = cor.sample(s_b, lat_b)
        ok = try_place(
            f["x"], f["z"], f["y"], se_face_yaw + math.radians(rng.uniform(-1.5, 1.5)),
            asset_b, s_b, belt=1, min_road_clear=2.6, pad_obb=1.2,
        )
        assert ok, f"Failed placing Stage 2 Belt 1 SE {asset_b} at s={s_b}, lat={lat_b}"

    # =========================================================================
    # PART 3: BELT 2 DEEP BACKFILL (48 - 92 m) ACROSS ALL Km 0.00 - Km 2.10!
    # =========================================================================
    b2_res_cycle = (
        "kit_vn_house_2f_thai_roof",
        "kit_vn_house_3f_shutter",
        "kit_vn_shophouse_1f_tin",
        "kit_vn_corner_house_concrete",
    )

    # 3a. Stage 1 NW Belt 2 (s = 40..1,030 m, lat = -54..-88 m — Dong Hoa / Binh Thang residential + KCN)
    for idx_n, s_n in enumerate(range(42, 825, 28)):
        if abs(s_n - JCT_2_S) < 38.0:
            continue
        asset = b2_res_cycle[idx_n % len(b2_res_cycle)]
        lat_n = (-55.0, -72.0, -86.0)[idx_n % 3]
        f = cor.sample(float(s_n), lat_n + rng.uniform(-3.0, 3.0))
        try_place(
            f["x"], f["z"], f["y"], nw_face_yaw + math.radians(rng.uniform(-4.0, 4.0)),
            asset, float(s_n), belt=2, sc_xz=round(rng.uniform(0.96, 1.06), 2),
            sc_y=round(rng.uniform(0.94, 1.08), 2), min_road_clear=4.0, pad_obb=2.2,
        )

    for s_k, lat_k, atype_k in (
        (865.0, -68.0, "kit_vn_kcn_warehouse_twin"),
        (925.0, -66.0, "kit_vn_house_2f_thai_roof"),
        (965.0, -70.0, "kit_vn_kcn_warehouse_twin"),
        (1025.0, -68.0, "kit_vn_house_3f_shutter"),
    ):
        f = cor.sample(s_k, lat_k)
        try_place(f["x"], f["z"], f["y"], nw_face_yaw, atype_k, s_k, belt=2, min_road_clear=4.5, pad_obb=2.5)

    # 3b. Stage 1 SE Belt 2 (s = 430..1,030 m — keep s < 340 m BXMD park strip 100% lush landscaped trees!)
    for s_se2, lat_se2, atype_se2 in (
        (430.0, 74.0, "kit_vn_kcn_warehouse_twin"),
        (490.0, 76.0, "kit_vn_house_2f_thai_roof"),
        (545.0, 76.0, "kit_vn_house_3f_shutter"),
        (635.0, 72.0, "kit_vn_kcn_warehouse_twin"),
        (705.0, 70.0, "kit_vn_shophouse_1f_tin"),
        (755.0, 74.0, "kit_vn_kcn_warehouse_twin"),
        (835.0, 72.0, "kit_vn_house_2f_thai_roof"),
        (895.0, 74.0, "kit_vn_kcn_warehouse_twin"),
        (965.0, 74.0, "kit_vn_kcn_warehouse_twin"),
        (1025.0, 72.0, "kit_vn_shophouse_1f_tin"),
    ):
        f = cor.sample(s_se2, lat_se2)
        try_place(f["x"], f["z"], f["y"], se_face_yaw, atype_se2, s_se2, belt=2, min_road_clear=4.5, pad_obb=2.5)

    # 3c. Stage 2 NW Belt 2 (s = 1,060..2,085 m, lat = -64..-88 m — KCN Binh An + behind Gara Loop + Tong Kho + NGK)
    stage2_belt2_nw = [
        (1062.0, -70.0, "kit_vn_kcn_warehouse_twin"),
        (1188.0, -72.0, "kit_vn_kcn_warehouse_twin"),
        (1248.0, -74.0, "kit_vn_house_2f_thai_roof"),
        (1320.0, -82.0, "kit_vn_kcn_warehouse_twin"),
        (1425.0, -72.0, "kit_vn_house_2f_thai_roof"),
        (1455.0, -74.0, "kit_vn_house_3f_shutter"),
        (1495.0, -76.0, "kit_vn_kcn_warehouse_twin"),
        (1555.0, -76.0, "kit_vn_kcn_warehouse_twin"),
        (1635.0, -70.0, "kit_vn_house_2f_thai_roof"),
        (1690.0, -74.0, "kit_vn_kcn_warehouse_twin"),
        (1755.0, -72.0, "kit_vn_kcn_warehouse_twin"),
        (1825.0, -68.0, "kit_vn_kcn_warehouse_twin"),
        (1885.0, -74.0, "kit_vn_house_2f_thai_roof"),
        (1948.0, -82.0, "kit_vn_kcn_warehouse_twin"),
        (2015.0, -74.0, "kit_vn_kcn_warehouse_twin"),
        (2068.0, -76.0, "kit_vn_house_3f_shutter"),
    ]
    for s_b, lat_b, atype_b in stage2_belt2_nw:
        f = cor.sample(s_b, lat_b)
        try_place(f["x"], f["z"], f["y"], nw_face_yaw, atype_b, s_b, belt=2, min_road_clear=4.5, pad_obb=2.5)

    # 3d. Stage 2 SE Belt 2 (s = 1,460..2,085 m — note s=1,060..1,460 m SE Belt 2-3 is pure Doi Den Hung forest!)
    stage2_belt2_se = [
        (1495.0, 74.0, "kit_vn_kcn_warehouse_twin"),
        (1560.0, 74.0, "kit_vn_house_2f_thai_roof"),
        (1620.0, 76.0, "kit_vn_kcn_warehouse_twin"),
        (1705.0, 76.0, "kit_vn_kcn_warehouse_twin"),
        (1780.0, 74.0, "kit_vn_house_2f_thai_roof"),
        (1855.0, 78.0, "kit_vn_kcn_warehouse_twin"),
        (1955.0, 78.0, "kit_vn_kcn_warehouse_twin"),
        (2030.0, 80.0, "kit_vn_kcn_warehouse_twin"),
    ]
    for s_b, lat_b, atype_b in stage2_belt2_se:
        f = cor.sample(s_b, lat_b)
        try_place(f["x"], f["z"], f["y"], se_face_yaw, atype_b, s_b, belt=2, min_road_clear=4.5, pad_obb=2.5)

    # =========================================================================
    # PART 4: BELT 3 SKYLINE & URBAN ROOFTOP CLUSTERS (98 - 155 m, 76-tris ultra-light!)
    # =========================================================================
    # NW Belt 3 continuous across ALL Km 0.00 - Km 2.10 (lat = -114..-145 m)
    for idx_u, s_u in enumerate(range(55, 2110, 68)):
        lat_u = -116.0 if (idx_u % 2 == 0) else -138.0
        f = cor.sample(float(s_u), lat_u + rng.uniform(-4.0, 4.0))
        yaw_u = nw_face_yaw + math.radians(rng.uniform(-12.0, 12.0))
        try_place(
            f["x"], f["z"], f["y"], yaw_u, "kit_vn_belt3_cluster_urban", float(s_u), belt=3,
            sc_xz=round(rng.uniform(0.95, 1.15), 2), sc_y=round(rng.uniform(0.88, 1.22), 2),
            min_road_clear=12.0, pad_obb=4.0, is_skyline=True,
        )

    # SE Belt 3 behind Stage 1 (s=240..1,020 m) & Stage 2 Binh Thang/Tan Van (s=1,490..2,100 m)
    # (Leaving s=1,040..1,480 m SE pure emerald Doi Den Hung tropical forest!)
    se_belt3_s = list(range(240, 1020, 76)) + list(range(1500, 2110, 72))
    for idx_u, s_u in enumerate(se_belt3_s):
        lat_u = 118.0 if (idx_u % 2 == 0) else 142.0
        f = cor.sample(float(s_u), lat_u + rng.uniform(-4.0, 4.0))
        yaw_u = se_face_yaw + math.radians(rng.uniform(-12.0, 12.0))
        try_place(
            f["x"], f["z"], f["y"], yaw_u, "kit_vn_belt3_cluster_urban", float(s_u), belt=3,
            sc_xz=round(rng.uniform(0.95, 1.15), 2), sc_y=round(rng.uniform(0.88, 1.22), 2),
            min_road_clear=12.0, pad_obb=4.0, is_skyline=True,
        )

    # 8 Real 3D High-Rise Apartment Towers (4 Stage 1 + 4 Stage 2 Binh Thang / Tan Van skyline!)
    skyline_specs = [
        (540.0, -185.0, nw_face_yaw + math.radians(15.0), 1.05, 1.12),
        (690.0, -215.0, nw_face_yaw - math.radians(10.0), 1.00, 1.24),
        (865.0, -195.0, nw_face_yaw + math.radians(22.0), 1.08, 1.18),
        (970.0, 225.0, se_face_yaw - math.radians(18.0), 1.02, 1.15),
        (1340.0, -195.0, nw_face_yaw + math.radians(12.0), 1.04, 1.16),
        (1795.0, -185.0, nw_face_yaw - math.radians(16.0), 1.06, 1.22),
        (1995.0, -195.0, nw_face_yaw + math.radians(18.0), 1.02, 1.18),
        (2085.0, 185.0, se_face_yaw - math.radians(14.0), 1.05, 1.20),
    ]
    for s_hr, lat_hr, yaw_hr, sxz_hr, sy_hr in skyline_specs:
        f = cor.sample(s_hr, lat_hr)
        ok = try_place(
            f["x"], f["z"], f["y"], yaw_hr, "kit_vn_highrise_tower", s_hr, belt=3,
            sc_xz=sxz_hr, sc_y=sy_hr, min_road_clear=35.0, pad_obb=8.0, is_skyline=True,
        )
        assert ok, f"Failed placing skyline kit_vn_highrise_tower at s={s_hr}, lat={lat_hr}"

    return placed, obbs


def build_traffic_and_street_props(
    cor: RealCorridorSampler,
    dem: DemSampler,
    edge_idx: EdgeClearanceIndex,
    heroes: list[dict],
    building_obbs: list[tuple[float, float, float, float, float]],
    meta: dict,
) -> tuple[list[dict], list[dict], list[dict], list[dict], list[dict], dict]:
    """Build 10 BEFORE-intersection countdown traffic lights, blue 3-lane gantry, lamps, poles,
    overhead wires, all 8 fence styles, parked coaches/flatbeds, billboards, cranes, shelters & road_details."""
    props: list[dict] = []
    first_path_emitted: set[str] = set()
    nw_face_yaw = yaw_facing_dir(ML_RIGHT_X, ML_RIGHT_Z)
    se_face_yaw = yaw_facing_dir(-ML_RIGHT_X, -ML_RIGHT_Z)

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

    # 1. Explicit Median Breaks (4 signalized intersections + Stage 2 turnaround!)
    median_breaks = [
        {"s_start_m": 325.0, "s_end_m": 365.0},
        {"s_start_m": 760.0, "s_end_m": 800.0},
        {"s_start_m": 1367.0, "s_end_m": 1403.0},
        {"s_start_m": 1587.0, "s_end_m": 1623.0},
        {"s_start_m": 2050.0, "s_end_m": 2100.0},
    ]

    # 2. Open-Median Zebra Crosswalks (ALL 4 signalized intersections!)
    crosswalks = [
        {"edge_id": "ml_xalo_km02", "s_m": 330.0, "width_m": 22.6, "length_m": 3.6, "skip_median": False},
        {"edge_id": "ml_xalo_km02", "s_m": 360.0, "width_m": 22.6, "length_m": 3.6, "skip_median": False},
        {"edge_id": "ml_xalo_km02", "s_m": 765.0, "width_m": 22.6, "length_m": 3.6, "skip_median": False},
        {"edge_id": "ml_xalo_km02", "s_m": 795.0, "width_m": 22.6, "length_m": 3.6, "skip_median": False},
        {"edge_id": "ml_xalo_km02", "s_m": 765.0, "lateral_m": 16.6, "width_m": 7.4, "length_m": 3.6, "skip_median": False},
        {"edge_id": "ml_xalo_km02", "s_m": 795.0, "lateral_m": -16.6, "width_m": 7.4, "length_m": 3.6, "skip_median": False},
        {"edge_id": "ml_xalo_km02", "s_m": 1372.0, "width_m": 22.6, "length_m": 3.6, "skip_median": False},
        {"edge_id": "ml_xalo_km02", "s_m": 1398.0, "width_m": 22.6, "length_m": 3.6, "skip_median": False},
        {"edge_id": "ml_xalo_km02", "s_m": 1592.0, "width_m": 22.6, "length_m": 3.6, "skip_median": False},
        {"edge_id": "ml_xalo_km02", "s_m": 1618.0, "width_m": 22.6, "length_m": 3.6, "skip_median": False},
    ]

    # 3. ALL 10 QCVN 41:2019 BEFORE-Intersection Animated Countdown Traffic Lights!
    traffic_light_specs = [
        # Stage 1 (6 poles)
        (325.0, 11.60, "nb", JCT_1_S, 326.0, 0.0, "express"),
        (365.0, -11.60, "sb", JCT_1_S, 364.0, 0.0, "express"),
        (760.0, 11.60, "nb", JCT_2_S, 761.0, 14.0, "express"),
        (760.0, 20.65, "nb", JCT_2_S, 761.0, 14.0, "frontage_se"),
        (800.0, -11.60, "sb", JCT_2_S, 799.0, 14.0, "express"),
        (800.0, -20.65, "sb", JCT_2_S, 799.0, 14.0, "frontage_nw"),
        # Stage 2 (4 poles: Nga Ba Duong Thong Nhat s=1,385 + Nga Ba Duong So 4 / Gara Loop s=1,605)
        (1369.0, 11.60, "nb", JCT_3_S, 1370.0, 24.0, "express"),
        (1401.0, -11.60, "sb", JCT_3_S, 1400.0, 24.0, "express"),
        (1589.0, 11.60, "nb", JCT_4_S, 1590.0, 36.0, "express"),
        (1621.0, -11.60, "sb", JCT_4_S, 1620.0, 36.0, "express"),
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

    # 3b. prop_vn_gantry_lane_blue at s = 1,352 m (lat = +12.2 m on NB expressway right shoulder,
    #     -X cantilever arm reaching inward over approaching NB lanes, +Z blue 80/60/50 board facing NB drivers!)
    fg_blue = cor.sample(GANTRY_LANE_S, 12.2)
    add_prop(
        "prop_vn_gantry_lane_blue",
        fg_blue["x"], fg_blue["y"], fg_blue["z"],
        cor.yaw_ml, GANTRY_LANE_S,
        {"lat_m": 12.2, "approach_dir": "nb"},
    )

    # 4. Parked Coaches at BXMD Moi (Stage 1 preserved)
    ay = meta["apron_y"]
    ap_lat = meta["apron_lat"]
    for sc, lc, ang_deg in (
        (66.0, ap_lat + 7.2, -32.0),
        (134.0, ap_lat + 7.2, -32.0),
        (146.0, ap_lat + 7.2, -32.0),
        (68.0, ap_lat - 7.2, 32.0),
        (132.0, ap_lat - 7.2, 32.0),
        (144.0, ap_lat - 7.2, 32.0),
    ):
        cx, cz = cor.xz(sc, lc)
        add_prop("prop_vn_parked_coach", cx, ay, cz, wrap_pi(cor.yaw_ml + math.radians(ang_deg)), sc, {"in_terminal_bay": True})

    # 4b. Stage 2 Highway Props: Billboards, Tower Cranes, Bus Stop Shelters & Parked Flatbed Trucks!
    # Truss billboards (Stop 9 NW, Stop 11 SE, Stop 13 SE rental billboard, Stop 16 NW!)
    for s_bb, lat_bb, yaw_bb in (
        (1290.0, -25.8, wrap_pi(nw_face_yaw - math.radians(18.0))),
        (1564.0, 26.2, wrap_pi(se_face_yaw + math.radians(18.0))),
        (1728.0, 26.2, wrap_pi(se_face_yaw + math.radians(14.0))),
        (2036.0, -27.0, wrap_pi(nw_face_yaw - math.radians(15.0))),
    ):
        fbb = cor.sample(s_bb, lat_bb)
        add_prop("prop_vn_billboard_truss", fbb["x"], fbb["y"], fbb["z"], yaw_bb, s_bb)

    # Construction tower cranes in Belt 3 urban skyline (Stage 1 NW + Stop 14 & Stop 15 NW!)
    for s_tc, lat_tc, yaw_tc in (
        (740.0, -142.0, wrap_pi(cor.yaw_ml + math.radians(28.0))),
        (1835.0, -114.0, wrap_pi(cor.yaw_ml - math.radians(35.0))),
        (1965.0, -126.0, wrap_pi(cor.yaw_ml + math.radians(52.0))),
    ):
        ftc = cor.sample(s_tc, lat_tc)
        ytc = max(WATER_Y_M + 0.5, dem.sample(ftc["x"], ftc["z"]))
        add_prop("prop_vn_tower_crane", ftc["x"], ytc, ftc["z"], yaw_tc, s_tc)

    # Vietnamese bus stop shelters (Stop 8 SE, Stop 10 NW, Stop 15 SE before Hiep Phu fuel apron!)
    for s_bs, lat_bs, yaw_bs in (
        (1142.0, 23.0, se_face_yaw),
        (1344.0, -23.0, nw_face_yaw),
        (1892.0, 23.0, se_face_yaw),
    ):
        fbs = cor.sample(s_bs, lat_bs)
        add_prop("prop_vn_bus_stop_shelter", fbs["x"], fbs["y"], fbs["z"], yaw_bs, s_bs)

    # Parked flatbed trucks (Stop 7 NW, Stop 11 SE, Stop 12 near Gara, Stop 13 NW, Stop 14 SE, Stop 15-16 SE!)
    for s_ft, lat_ft, yaw_ft in (
        (1118.0, -24.4, wrap_pi(cor.yaw_ml + math.pi)),
        (1522.0, 24.4, cor.yaw_ml),
        (1558.0, -60.5, cor.yaw_ml),
        (1684.0, -24.2, wrap_pi(cor.yaw_ml + math.pi)),
        (1842.0, 24.2, cor.yaw_ml),
        (2038.0, 24.4, cor.yaw_ml),
    ):
        fft = cor.sample(s_ft, lat_ft)
        add_prop("prop_vn_parked_flatbed_truck", fft["x"], fft["y"], fft["z"], yaw_ft, s_ft)

    # 5. Street Lamps (Y-arm central median along ALL 2,100 m + single curved along Metro & industrial shoulders)
    for d_l in (56.0, 92.0, 128.0, 164.0):
        smp = sample_polyline_at_s(meta["ds13_cps"], d_l)
        add_prop("prop_vn_lamp_y_arm", smp["x"], smp["y"], smp["z"], smp["yaw"], 156.0 + d_l, {"on_median": True})

    s_l = 35.0
    while s_l <= 2035.0:
        in_brk = any((b["s_start_m"] - 6.0) <= s_l <= (b["s_end_m"] + 6.0) for b in median_breaks)
        if not in_brk and abs(s_l - GANTRY_S) >= 16.0:
            fl = cor.sample(s_l, 0.0)
            add_prop("prop_vn_lamp_y_arm", fl["x"], fl["y"], fl["z"], cor.yaw_ml, s_l, {"on_median": True})
        s_l += 44.0

    for s_c in range(380, 645, 32):
        fc = cor.sample(float(s_c), 21.3)
        add_prop("prop_vn_lamp_single_curved", fc["x"], fc["y"] + 0.12, fc["z"], cor.yaw_ml, float(s_c))

    for s_c in range(820, 2010, 48):
        sf = float(s_c)
        if any(abs(sf - js) < 28.0 for js in (JCT_2_S, JCT_3_S, JCT_4_S)):
            continue
        if not (1152.0 <= sf <= 1258.0 or 1894.0 <= sf <= 2026.0):
            fc_e = cor.sample(sf, 21.4)
            if edge_idx.min_clearance(fc_e["x"], fc_e["z"])[0] >= 1.0:
                add_prop("prop_vn_lamp_single_curved", fc_e["x"], fc_e["y"], fc_e["z"], cor.yaw_ml, sf)
        fc_w = cor.sample(sf, -21.4)
        if edge_idx.min_clearance(fc_w["x"], fc_w["z"])[0] >= 1.0:
            add_prop("prop_vn_lamp_single_curved", fc_w["x"], fc_w["y"], fc_w["z"], wrap_pi(cor.yaw_ml + math.pi), sf)

    # 6. Roadwork Barriers (South boundary + sr_thong_nhat_w end + Stage 2 Frontier s = 2,096 m!)
    #    Old Stage 1 s = 1,042 m barriers are REMOVED so corridor extends cleanly to Km 2.10!
    tn_bar = sample_polyline_at_s(meta["tn_cps"], meta["tn_len"] - 10.0)
    for lb in (-3.0, 0.0, 3.0):
        add_prop(
            "prop_vn_roadwork_barrier",
            tn_bar["x"] + tn_bar["rx"] * lb, tn_bar["y"], tn_bar["z"] + tn_bar["rz"] * lb,
            tn_bar["yaw"], JCT_2_S, {"blocks_closed_arm": True, "stub_edge_id": "sr_thong_nhat_w"},
        )

    for lb in (-8.0, -4.0, 0.0, 4.0, 8.0):
        fb = cor.sample(BARRIER_KM02_S, lb)
        add_prop(
            "prop_vn_roadwork_barrier",
            fb["x"], fb["y"], fb["z"],
            cor.yaw_ml, BARRIER_KM02_S, {"blocks_closed_arm": True, "stub_edge_id": "ml_xalo_km02"},
        )

    for lb in (-16.6, -5.0, 0.0, 5.0, 16.6):
        fb = cor.sample(8.0, lb)
        add_prop(
            "prop_vn_roadwork_barrier",
            fb["x"], fb["y"], fb["z"],
            wrap_pi(cor.yaw_ml + math.pi), 8.0, {"blocks_closed_arm": True, "stub_edge_id": "south_boundary"},
        )

    # 7. Continuous VN Utility Poles & Sagging Overhead Power/Telecom Wires (Km 0.00 -> Km 2.02)
    pole_groups: dict[str, list[tuple[float, float, float, float]]] = {}

    def try_add_pole(gid: str, along_key: float, px: float, py: float, pz: float, yaw_r: float, s_m: float) -> bool:
        if edge_idx.min_clearance(px, pz)[0] < 1.6:
            return False
        for p in props:
            if p["asset"] in ("prop_vn_traffic_light", "prop_vn_lamp_single_curved", "prop_vn_utility_pole", "prop_vn_bus_stop_shelter", "prop_vn_billboard_truss"):
                if math.hypot(px - p["pos"][0], pz - p["pos"][2]) < 4.5:
                    return False
        for bx, bz, bw, bd, byaw in building_obbs:
            if obb_overlap_sat((px, pz, 1.2, 1.2, 0.0), (bx, bz, bw, bd, byaw), pad=0.6):
                return False
        add_prop("prop_vn_utility_pole", px, py, pz, yaw_r, s_m)
        pole_groups.setdefault(gid, []).append((along_key, px, py, pz))
        return True

    for d_p in (60.0, 96.0, 132.0, 168.0):
        smp = sample_polyline_at_s(meta["ds13_cps"], d_p)
        try_add_pole("ds13_se", d_p, smp["x"] + smp["rx"] * 9.8, smp["y"], smp["z"] + smp["rz"] * 9.8, smp["yaw"], 156.0 + d_p)

    # SE utility poles (skipping Metro, Den Hung plaza & Hiep Phu fuel apron openings!)
    for s_lo, s_hi, gid in (
        (36.0, 290.0, "xlhn_se_sw"),
        (575.0, 1130.0, "xlhn_se_mid1"),
        (1268.0, 1875.0, "xlhn_se_mid2"),
    ):
        s_p = s_lo
        while s_p <= s_hi:
            if all(abs(s_p - js) >= 24.0 for js in (JCT_2_S, JCT_3_S, JCT_4_S)):
                fp = cor.sample(s_p, 22.4)
                try_add_pole(gid, s_p, fp["x"], fp["y"], fp["z"], cor.yaw_ml, s_p)
            s_p += 38.0

    # NW utility poles (skipping Thong Nhat Km 0.8, Duong Thong Nhat Km 1.38, Duong So 4 Km 1.60!)
    for s_lo, s_hi, gid in (
        (36.0, 742.0, "xlhn_nw_sw"),
        (818.0, 1345.0, "xlhn_nw_mid1"),
        (1420.0, 1572.0, "xlhn_nw_mid2"),
        (1640.0, 2010.0, "xlhn_nw_ne"),
    ):
        s_p = s_lo
        while s_p <= s_hi:
            fp = cor.sample(s_p, -22.4)
            try_add_pole(gid, s_p, fp["x"], fp["y"], fp["z"], wrap_pi(cor.yaw_ml + math.pi), s_p)
            s_p += 38.0

    # Connected Gara Binh An side-road loop utility poles (NW outer side, clear of hero_gara_binh_an!)
    for s_p in (1418.0, 1456.0, 1492.0, 1548.0, 1580.0):
        fp = cor.sample(s_p, -57.2, y_override=meta["gara_y"])
        try_add_pole("gara_loop_nw", s_p, fp["x"], fp["y"], fp["z"], wrap_pi(cor.yaw_ml + math.pi), s_p)

    # sr_thong_nhat_w cross-street utility poles
    for d_p in (34.0, 70.0, 106.0):
        smp = sample_polyline_at_s(meta["tn_cps"], d_p)
        try_add_pole("tn_n", d_p, smp["x"] + smp["rx"] * 8.6, smp["y"], smp["z"] + smp["rz"] * 8.6, smp["yaw"], JCT_2_S)

    overhead_wires: list[dict] = []
    for gid, plist in pole_groups.items():
        plist.sort(key=lambda t: t[0])
        for i in range(len(plist) - 1):
            _, x0, y0, z0 = plist[i]
            _, x1, y1, z1 = plist[i + 1]
            dist = math.hypot(x1 - x0, z1 - z0)
            if not (15.0 <= dist <= 72.0):
                continue
            if any(edge_idx.min_clearance(x0 + (x1 - x0) * u, z0 + (z1 - z0) * u)[0] < 1.0 for u in (0.25, 0.50, 0.75)):
                continue
            overhead_wires.append({
                "mode": "pole_span",
                "bundle": True,
                "p0": [r2(x0), r2(y0), r2(z0)],
                "p1": [r2(x1), r2(y1), r2(z1)],
                "sag_m": r2(clamp(dist * 0.016, 0.35, 0.90)),
            })

    # 8. ALL 8 Authentic PBR Perimeter Fence Styles (4 Stage 1 + 4 NEW Stage 2!)
    fences: list[dict] = []

    def add_fence(kind: str, pts_xz: list[tuple[float, float]], height_m: float, y_ovr: float | None = None) -> None:
        pts_r = [[r2(p[0]), r2(p[1])] for p in pts_xz]
        for i in range(len(pts_r) - 1):
            ax, az = pts_r[i]
            bx, bz = pts_r[i + 1]
            n_chk = max(2, int(math.ceil(math.hypot(bx - ax, bz - az) / 4.0)))
            for k in range(n_chk + 1):
                u = k / float(n_chk)
                ec, hit = edge_idx.min_clearance(ax + (bx - ax) * u, az + (bz - az) * u)
                if ec < 1.8:
                    raise AssertionError(f"Fence '{kind}' too close to edge '{hit}': clearance={ec:.2f}m (< 1.8m)")
        entry: dict = {"kind": kind, "points_xz": pts_r, "height_m": r2(height_m), "collidable": True}
        if y_ovr is not None:
            entry["y_override"] = r2(y_ovr)
        fences.append(entry)

    # 4 Stage 1 fences
    gs = meta["gate_sample"]
    gate_l = (gs["x"] - gs["rx"] * 10.8, gs["z"] - gs["rz"] * 10.8)
    gate_r = (gs["x"] + gs["rx"] * 10.8, gs["z"] + gs["rz"] * 10.8)
    add_fence("bxmd_fence", [
        gate_l, cor.xz(156.0, ap_lat - 18.0), cor.xz(108.0, ap_lat - 18.0), cor.xz(40.0, ap_lat - 18.0),
        cor.xz(40.0, ap_lat + 38.0), cor.xz(108.0, ap_lat + 38.0), cor.xz(174.0, ap_lat + 38.0), gate_r,
    ], height_m=2.25, y_ovr=ay)

    hosp_pts = []
    for d_h in (78.0, 102.0, 126.0, 150.0, 174.0):
        smp = sample_polyline_at_s(meta["ds13_cps"], d_h)
        hosp_pts.append((smp["x"] + smp["rx"] * 12.2, smp["z"] + smp["rz"] * 12.2))
    add_fence("hospital_blue", hosp_pts, height_m=2.40)

    add_fence("metro_green", [cor.xz(s_f, 24.2) for s_f in (436.0, 463.0, 490.0, 517.0, 544.0)], height_m=2.20)

    for s0_y, s1_y, lat_y in (
        (842.0, 858.0, 24.4), (878.0, 940.0, 24.4), (964.0, 990.0, 24.4),
        (846.0, 868.0, -24.4), (888.0, 950.0, -24.4), (974.0, 995.0, -24.4),
    ):
        add_fence("yard_zinc", [cor.xz(s0_y, lat_y), cor.xz(0.5 * (s0_y + s1_y), lat_y), cor.xz(s1_y, lat_y)], height_m=2.40)

    # 4 NEW Stage 2 fences (exact StreetDetailMesher.gd v0.2.1 styles & blueprint coordinates!)
    # (a) picket_green: Stop 9 Hung Auto SE (s = 1,280..1,350 m)
    add_fence("picket_green", [cor.xz(s_f, 25.0) for s_f in (1280.0, 1296.0, 1312.0)], height_m=2.15)
    add_fence("picket_green", [cor.xz(s_f, 25.0) for s_f in (1322.0, 1336.0, 1350.0)], height_m=2.15)

    # (b) blue_grille: Stop 13 warehouse yards SE (s = 1,675..1,765 m)
    add_fence("blue_grille", [cor.xz(s_f, 25.2) for s_f in (1675.0, 1695.0, 1714.0)], height_m=2.40)
    add_fence("blue_grille", [cor.xz(s_f, 25.2) for s_f in (1728.0, 1746.0, 1765.0)], height_m=2.40)

    # (c) chevron_hoarding: Stop 14 Tong Kho Dai An NW (s = 1,785..1,870 m, split cleanly for portal gate!)
    add_fence("chevron_hoarding", [cor.xz(s_f, -25.8) for s_f in (1785.0, 1798.0, 1812.0)], height_m=2.60)
    add_fence("chevron_hoarding", [cor.xz(s_f, -25.8) for s_f in (1838.0, 1854.0, 1870.0)], height_m=2.60)

    # (d) white_precast: Stop 15 Nha May NGK Sai Gon NW (s = 1,900..1,995 m)
    add_fence("white_precast", [cor.xz(s_f, -25.8) for s_f in (1900.0, 1924.0, 1948.0, 1972.0, 1995.0)], height_m=2.50)

    # 9. Ham Chui BXMD Precast MSE Concrete Retaining Walls (Stage 1 preserved 100%)
    retaining_walls: list[dict] = []
    for side_rw, rw_id in ((1, "ham_chui_mse_se"), (-1, "ham_chui_mse_nw")):
        lat_rw = side_rw * 12.10
        rw_pts4, rw_xz = [], []
        for k in range(15):
            sk = 415.0 + 140.0 * (k / 14.0)
            taper = min(smoothstep((sk - 415.0) / 18.0), smoothstep((555.0 - sk) / 18.0))
            hk = 0.85 + 1.50 * taper
            f = cor.sample(sk, lat_rw)
            rw_pts4.append([r2(f["x"]), r2(f["y"]), r2(f["z"]), r2(hk)])
            rw_xz.append([r2(f["x"]), r2(f["z"])])
        retaining_walls.append({
            "id": rw_id, "kind": "mse_concrete", "s_start_m": 415.0, "s_end_m": 555.0, "side": side_rw,
            "height_m": 2.35, "thickness_m": 0.50, "has_railing": True, "y_anchor": "base",
            "collidable": True, "pts": rw_pts4, "points_xz": rw_xz,
        })

    # 10. Road Details (lane_arrows, stop_lines, box_junctions, bay_markings, storm_grates)
    lane_arrows: list[dict] = []
    arrow_specs = [
        # JCT 1 (345 m) & JCT 2 (780 m)
        (308.0, 2.55, cor.yaw_ml, "straight"), (308.0, 6.05, cor.yaw_ml, "straight"),
        (308.0, 9.55, cor.yaw_ml, "straight_right"), (308.0, 16.60, cor.yaw_ml, "straight_right"),
        (382.0, -2.55, wrap_pi(cor.yaw_ml + math.pi), "left"), (382.0, -6.05, wrap_pi(cor.yaw_ml + math.pi), "straight"),
        (382.0, -9.55, wrap_pi(cor.yaw_ml + math.pi), "straight"),
        (742.0, 2.55, cor.yaw_ml, "left"), (742.0, 6.05, cor.yaw_ml, "straight"),
        (742.0, 9.55, cor.yaw_ml, "straight"), (742.0, 16.60, cor.yaw_ml, "straight"),
        (818.0, -2.55, wrap_pi(cor.yaw_ml + math.pi), "straight"), (818.0, -6.05, wrap_pi(cor.yaw_ml + math.pi), "straight"),
        (818.0, -9.55, wrap_pi(cor.yaw_ml + math.pi), "straight_right"), (818.0, -16.60, wrap_pi(cor.yaw_ml + math.pi), "straight_right"),
        # JCT 3 (1,385 m Nga Ba Duong Thong Nhat) & JCT 4 (1,605 m Nga Ba Duong So 4)
        (1354.0, 2.55, cor.yaw_ml, "left"), (1354.0, 6.05, cor.yaw_ml, "straight"), (1354.0, 9.55, cor.yaw_ml, "straight"),
        (1416.0, -2.55, wrap_pi(cor.yaw_ml + math.pi), "straight"), (1416.0, -6.05, wrap_pi(cor.yaw_ml + math.pi), "straight"),
        (1416.0, -9.55, wrap_pi(cor.yaw_ml + math.pi), "straight_right"),
        (1574.0, 2.55, cor.yaw_ml, "left"), (1574.0, 6.05, cor.yaw_ml, "straight"), (1574.0, 9.55, cor.yaw_ml, "straight"),
        (1636.0, -2.55, wrap_pi(cor.yaw_ml + math.pi), "straight"), (1636.0, -6.05, wrap_pi(cor.yaw_ml + math.pi), "straight"),
        (1636.0, -9.55, wrap_pi(cor.yaw_ml + math.pi), "straight_right"),
    ]
    for sa, la, ya, ka in arrow_specs:
        fa = cor.sample(sa, la)
        lane_arrows.append({"pos": [r2(fa["x"]), r2(fa["y"]), r2(fa["z"])], "yaw_rad": r4(ya), "kind": ka})

    stop_lines: list[dict] = []
    for ssl, lsl, wsl, ysl in (
        (326.0, 5.90, 10.2, cor.yaw_ml), (364.0, -5.90, 10.2, wrap_pi(cor.yaw_ml + math.pi)),
        (761.0, 5.90, 10.2, cor.yaw_ml), (761.0, 16.60, 6.8, cor.yaw_ml),
        (799.0, -5.90, 10.2, wrap_pi(cor.yaw_ml + math.pi)), (799.0, -16.60, 6.8, wrap_pi(cor.yaw_ml + math.pi)),
        (1370.0, 5.90, 10.2, cor.yaw_ml), (1400.0, -5.90, 10.2, wrap_pi(cor.yaw_ml + math.pi)),
        (1590.0, 5.90, 10.2, cor.yaw_ml), (1620.0, -5.90, 10.2, wrap_pi(cor.yaw_ml + math.pi)),
    ):
        fsl = cor.sample(ssl, lsl)
        stop_lines.append({"pos": [r2(fsl["x"]), r2(fsl["y"]), r2(fsl["z"])], "yaw_rad": r4(ysl), "w": r2(wsl), "s_m": r2(ssl)})

    box_junctions: list[dict] = []
    for s_bj in (JCT_1_S, JCT_2_S, JCT_3_S, JCT_4_S):
        fbj = cor.sample(s_bj, 0.0)
        box_junctions.append({"pos": [r2(fbj["x"]), r2(fbj["y"]), r2(fbj["z"])], "yaw_rad": r4(cor.yaw_ml), "w": 21.4, "l": 16.0})

    ap_bay_yaw = yaw_from_tangent(ML_RIGHT_X, ML_RIGHT_Z)
    tb_x, tb_z = cor.xz(108.0, ap_lat + 7.2)
    hb_x, hb_z = cor.xz(108.0, ap_lat - 7.2)
    gp = meta["gara_pit"]
    hp = meta["hp_pad"]
    bay_markings = [
        {"pos": [r2(tb_x), r2(ay), r2(tb_z)], "yaw_rad": r4(ap_bay_yaw), "w": 84.0, "l": 7.6},
        {"pos": [r2(hb_x), r2(ay), r2(hb_z)], "yaw_rad": r4(wrap_pi(ap_bay_yaw + math.pi)), "w": 84.0, "l": 7.6},
        {"pos": [r2(gp["x"]), r2(gp["y"]), r2(gp["z"])], "yaw_rad": r4(cor.yaw_ml), "w": 5.4, "l": 18.0},
        {"pos": [r2(hp["x"]), r2(hp["y"]), r2(hp["z"])], "yaw_rad": r4(cor.yaw_ml), "w": 5.6, "l": 18.0},
    ]

    storm_grates: list[dict] = []
    for s_g in range(45, 2020, 64):
        sf = float(s_g)
        if any(abs(sf - js) < 25.0 for js in (JCT_1_S, JCT_2_S, JCT_3_S, JCT_4_S)):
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
    """Place ALL 7 lush 3D tropical foliage GLBs across 2.10 km (3-Belt + 150 m Doi Den Hung forest!)."""
    foliage: list[dict] = []
    first_path_emitted: set[str] = set()

    def try_add(
        x: float,
        z: float,
        y_ref: float,
        asset: str,
        s_m: float,
        min_road_clear: float = 2.6,
        min_tree_sp: float = 5.5,
        sc_lo: float = 0.88,
        sc_hi: float = 1.22,
        ignore_building_pad: float = 0.8,
        y_exact: float | None = None,
    ) -> bool:
        ec, _ = edge_idx.min_clearance(x, z)
        if ec < min_road_clear:
            return False
        box_sz = 9.0 if asset == "forest_vn_hill_grove" else (1.3 if asset.startswith("shrub_") else 2.2)
        for bx, bz, bw, bd, byaw in building_obbs:
            if obb_overlap_sat((x, z, box_sz, box_sz, 0.0), (bx, bz, bw, bd, byaw), pad=ignore_building_pad):
                return False
        for p in props:
            if p["asset"] in ("prop_vn_traffic_light", "prop_vn_utility_pole", "prop_vn_lamp_single_curved", "prop_vn_bus_stop_shelter", "prop_vn_billboard_truss"):
                if math.hypot(x - p["pos"][0], z - p["pos"][2]) < 3.4:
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

    # ---- (1) Stage 1 BXMD Moi Landscaped Plaza (16 conical shrubs + 8 oil shade + 6 royal palms) ----
    ay = meta["apron_y"]
    ap_lat = meta["apron_lat"]
    conical_placed = 0
    for i in range(16):
        s_sh = 60.0 + i * 6.0
        x, z = cor.xz(s_sh, ap_lat - 14.8)
        if try_add(x, z, ay, "shrub_vn_conical_bxmd", s_sh, min_road_clear=2.0, min_tree_sp=3.2, sc_lo=0.92, sc_hi=1.08, y_exact=ay):
            conical_placed += 1
    assert conical_placed == 16, f"Expected 16 shrub_vn_conical_bxmd, got {conical_placed}"

    for sc_s, lc_s in (
        (43.0, ap_lat - 12.0), (43.0, ap_lat + 2.0), (43.0, ap_lat + 16.0), (54.0, ap_lat + 28.0),
        (162.0, ap_lat + 28.0), (170.0, ap_lat + 18.0), (76.0, ap_lat - 23.0), (134.0, ap_lat - 23.0),
    ):
        x, z = cor.xz(sc_s, lc_s)
        try_add(x, z, ay, "tree_vn_oil_shade", sc_s, min_road_clear=2.6, min_tree_sp=5.5, y_exact=ay)

    for sc_p, lc_p in (
        (60.0, ap_lat + 20.0), (156.0, ap_lat + 20.0), (62.0, ap_lat - 22.0),
        (106.0, ap_lat - 22.0), (150.0, ap_lat - 22.0), (198.0, ap_lat + 15.0),
    ):
        x, z = cor.xz(sc_p, lc_p)
        try_add(x, z, ay, "tree_vn_royal_palm", sc_p, min_road_clear=2.6, min_tree_sp=5.0, y_exact=ay)

    # ---- (2) Duong So 13 & Stage 1 Streetscape Trees + Bougainvillea ----
    for d_t in (46.0, 74.0, 104.0, 134.0, 162.0):
        smp = sample_polyline_at_s(meta["ds13_cps"], d_t)
        try_add(smp["x"] - smp["rx"] * 12.0, smp["z"] - smp["rz"] * 12.0, smp["y"], "tree_vn_oil_shade" if int(d_t) % 2 == 0 else "tree_vn_royal_palm", 156.0 + d_t, min_road_clear=3.0)
        try_add(smp["x"] + smp["rx"] * 16.5, smp["z"] + smp["rz"] * 16.5, smp["y"], "tree_vn_oil_shade", 156.0 + d_t, min_road_clear=3.0)
        try_add(smp["x"] - smp["rx"] * 10.6, smp["z"] - smp["rz"] * 10.6, smp["y"], "shrub_vn_bougainvillea", 156.0 + d_t, min_road_clear=2.2, min_tree_sp=3.5)

    for s_t in range(42, 832, 24):
        sf = float(s_t)
        if abs(sf - JCT_2_S) < 22.0:
            continue
        f_nw = cor.sample(sf, -23.4)
        if (s_t // 24) % 3 == 0:
            try_add(f_nw["x"], f_nw["z"], f_nw["y"], "shrub_vn_bougainvillea", sf, min_road_clear=2.1, min_tree_sp=3.4, ignore_building_pad=0.2)
        else:
            ft = "tree_vn_oil_shade" if rng.random() < 0.70 else "tree_vn_royal_palm"
            try_add(f_nw["x"], f_nw["z"], f_nw["y"], ft, sf, min_road_clear=2.6, min_tree_sp=6.2, ignore_building_pad=0.3)

    # Bougainvillea courtyard accents tucked along Stage 1 & Stage 2 NW/SE pockets
    for s_bg in range(44, 2040, 38):
        if any(abs(s_bg - js) < 26.0 for js in (JCT_2_S, JCT_3_S, JCT_4_S)):
            continue
        for lat_try in (-23.0, -35.8, -39.5, 23.2, 26.5):
            f = cor.sample(float(s_bg), lat_try)
            if try_add(f["x"], f["z"], f["y"], "shrub_vn_bougainvillea", float(s_bg), min_road_clear=2.1, min_tree_sp=3.6, sc_lo=0.90, sc_hi=1.18, ignore_building_pad=0.2):
                break

    # Stage 1 Metro viaduct approach lush grove (s = 255..405 m, lat = +38..+54 m)
    for s_mv in range(255, 405, 18):
        for lat_mv in (38.0, 52.0):
            f = cor.sample(float(s_mv), lat_mv + rng.uniform(-3.0, 4.0))
            ft = "tree_vn_oil_shade" if rng.random() < 0.70 else "tree_vn_royal_palm"
            try_add(f["x"], f["z"], f["y"], ft, float(s_mv), min_road_clear=4.2, min_tree_sp=7.2, sc_lo=1.02, sc_hi=1.35, ignore_building_pad=1.2)

    for s_lo, s_hi in ((44, 285), (568, 1040)):
        for s_t in range(s_lo, s_hi, 26):
            sf = float(s_t)
            if abs(sf - JCT_2_S) < 24.0:
                continue
            f_se = cor.sample(sf, 23.6 if sf < 680.0 else 25.5)
            ft = "tree_vn_oil_shade" if rng.random() < 0.65 else "tree_vn_royal_palm"
            try_add(f_se["x"], f_se["z"], f_se["y"], ft, sf, min_road_clear=2.6, min_tree_sp=6.2, ignore_building_pad=0.4)

    for side_tn in (-1, 1):
        for d_t in (32.0, 62.0, 94.0):
            smp = sample_polyline_at_s(meta["tn_cps"], d_t)
            try_add(smp["x"] + smp["rx"] * (side_tn * 10.2), smp["z"] + smp["rz"] * (side_tn * 10.2), smp["y"], "tree_vn_oil_shade", JCT_2_S, min_road_clear=2.8, min_tree_sp=6.0)

    # ---- (3) Stage 2 Stop 8: Quang Truong Den Hung Flower Island + Royal Palms + Deep 150 m Doi Den Hung Forest! ----
    for sc_d, lc_d, asset_d in (
        (1172.0, 36.0, "tree_vn_royal_palm"),
        (1198.0, 36.0, "tree_vn_royal_palm"),
        (1206.0, 44.0, "shrub_vn_bougainvillea"),
        (1206.0, 52.0, "tree_vn_royal_palm"),
        (1206.0, 60.0, "shrub_vn_bougainvillea"),
        (1206.0, 68.0, "tree_vn_royal_palm"),
        (1170.0, 56.0, "tree_vn_banyan_dense"),
        (1240.0, 56.0, "tree_vn_banyan_dense"),
    ):
        x, z = cor.xz(sc_d, lc_d)
        try_add(x, z, meta["dh_y"], asset_d, sc_d, min_road_clear=2.5, min_tree_sp=4.5, y_exact=meta["dh_y"])

    # DEEP 150 m DOI DEN HUNG TROPICAL WOODLAND (s = 1,050..1,480 m, lat = +52..+156 m)
    for s_f in range(1055, 1480, 26):
        for lat_f in (62.0, 92.0, 122.0, 150.0):
            sf = float(s_f) + rng.uniform(-5.0, 5.0)
            lf = lat_f + rng.uniform(-6.0, 6.0)
            f = cor.sample(sf, lf)
            try_add(f["x"], f["z"], f["y"], "forest_vn_hill_grove", sf, min_road_clear=7.0, min_tree_sp=18.5, sc_lo=0.95, sc_hi=1.28, ignore_building_pad=1.5)
        fb = cor.sample(float(s_f) + 12.0, 52.0 + rng.uniform(-3.0, 6.0))
        try_add(fb["x"], fb["z"], fb["y"], "tree_vn_banyan_dense", float(s_f), min_road_clear=4.5, min_tree_sp=9.5, sc_lo=0.95, sc_hi=1.22)

    # ---- (4) Stage 2 Belt 1 Street Trees: Coconut Palms + Banyan Broadleaf + Gara Loop Framing ----
    for s_cp, lat_cp in (
        (1345.0, -34.0), (1418.0, -39.0), (1438.0, -40.0), (1462.0, -38.0),
        (1504.0, -35.0), (1536.0, -35.0), (1564.0, -39.0), (1622.0, -38.0),
        (1662.0, -36.0), (1778.0, -34.0), (1890.0, -34.0), (1990.0, -34.0),
    ):
        f = cor.sample(s_cp, lat_cp)
        try_add(f["x"], f["z"], f["y"], "tree_vn_coconut_palm", s_cp, min_road_clear=2.8, min_tree_sp=6.5, sc_lo=0.92, sc_hi=1.18)

    # Stop 16 NW iconic row of coconut palms leading to Tan Van Km 2 turnaround!
    for s_cp in (2024.0, 2038.0, 2052.0, 2066.0, 2080.0, 2094.0):
        f = cor.sample(s_cp, -25.5)
        try_add(f["x"], f["z"], f["y"], "tree_vn_coconut_palm", s_cp, min_road_clear=2.8, min_tree_sp=7.5, sc_lo=0.95, sc_hi=1.18)

    # Stop 12-14 SE dense broadleaf banyan canopy & green belt behind yards/warehouses
    for s_bn in range(1500, 1940, 26):
        sf = float(s_bn)
        f1 = cor.sample(sf, 26.5 if (1775 <= s_bn <= 1875) else 52.0)
        try_add(f1["x"], f1["z"], f1["y"], "tree_vn_banyan_dense", sf, min_road_clear=3.5, min_tree_sp=9.0, sc_lo=0.95, sc_hi=1.24)
        if s_bn % 52 == 0:
            f2 = cor.sample(sf + 10.0, 96.0 + rng.uniform(-6.0, 8.0))
            try_add(f2["x"], f2["z"], f2["y"], "forest_vn_hill_grove", sf, min_road_clear=7.0, min_tree_sp=19.0, sc_lo=0.95, sc_hi=1.26)

    # Stage 2 roadside shade trees & palms along both frontage edges
    for s_st in range(1065, 2025, 32):
        sf = float(s_st)
        if any(abs(sf - js) < 24.0 for js in (JCT_3_S, JCT_4_S)):
            continue
        for side_st in (-1, 1):
            if side_st > 0 and (1152.0 <= sf <= 1258.0 or 1892.0 <= sf <= 2026.0):
                continue
            fs = cor.sample(sf, side_st * 24.5)
            ft = "tree_vn_banyan_dense" if (s_st % 64 == 0) else ("tree_vn_coconut_palm" if (s_st % 96 == 0) else ("tree_vn_royal_palm" if (s_st % 160 == 0) else "tree_vn_oil_shade"))
            try_add(fs["x"], fs["z"], fs["y"], ft, sf, min_road_clear=2.8, min_tree_sp=7.8, sc_lo=0.90, sc_hi=1.18, ignore_building_pad=0.4)

    # ---- (5) Stage 1 & Stage 2 Belt 2-3 Woodland Backfill (40 - 150 m on BOTH Flanks!) ----
    for side_bk in (-1, 1):
        for s_bk in range(25, 1055, 28):
            sf = float(s_bk)
            for tier_lat, asset_bk, sp_bk in (
                (54.0, "tree_vn_oil_shade" if (s_bk % 56 == 0) else "tree_vn_banyan_dense", 9.5),
                (76.0, "tree_vn_coconut_palm" if (s_bk % 56 == 0) else "tree_vn_royal_palm", 10.5),
                (96.0, "forest_vn_hill_grove", 20.0),
                (136.0, "forest_vn_hill_grove", 22.0),
            ):
                f = cor.sample(sf + rng.uniform(-5.0, 5.0), side_bk * (tier_lat + rng.uniform(-5.0, 7.0)))
                try_add(f["x"], f["z"], f["y"], asset_bk, sf, min_road_clear=5.5, min_tree_sp=sp_bk, sc_lo=0.95, sc_hi=1.32, ignore_building_pad=1.5)

    for s_bk in range(1075, 2110, 36):
        sf = float(s_bk)
        for lat_bk, asset_bk, sp_bk in (
            (-60.0, "tree_vn_banyan_dense" if (s_bk % 72 == 0) else "tree_vn_coconut_palm", 10.0),
            (-94.0, "forest_vn_hill_grove", 20.0),
            (-144.0, "forest_vn_hill_grove", 22.0),
        ):
            f = cor.sample(sf + rng.uniform(-5.0, 5.0), lat_bk + rng.uniform(-5.0, 5.0))
            try_add(f["x"], f["z"], f["y"], asset_bk, sf, min_road_clear=5.5, min_tree_sp=sp_bk, sc_lo=0.95, sc_hi=1.30, ignore_building_pad=1.5)
        if s_bk >= 1490:
            for lat_bk, asset_bk, sp_bk in (
                (60.0, "tree_vn_banyan_dense" if (s_bk % 72 == 0) else "tree_vn_oil_shade", 10.0),
                (104.0, "forest_vn_hill_grove", 20.0),
                (146.0, "forest_vn_hill_grove", 22.0),
            ):
                f = cor.sample(sf + rng.uniform(-5.0, 5.0), lat_bk + rng.uniform(-5.0, 5.0))
                try_add(f["x"], f["z"], f["y"], asset_bk, sf, min_road_clear=5.5, min_tree_sp=sp_bk, sc_lo=0.95, sc_hi=1.30, ignore_building_pad=1.5)

    # Lush emerald horizon forest screen curving cleanly behind Stage 2 Km 2.10 Turnaround apex!
    for row_s, asset_end, step_l, sp_e in (
        (2142.0, "tree_vn_banyan_dense", 12, 8.5),
        (2164.0, "forest_vn_hill_grove", 20, 17.0),
    ):
        for lat_end in range(-96, 100, step_l):
            f = cor.sample(row_s + rng.uniform(-4.0, 8.0), float(lat_end) + rng.uniform(-3.0, 3.0))
            try_add(f["x"], f["z"], f["y"], asset_end, TOTAL_LENGTH_M, min_road_clear=6.5, min_tree_sp=sp_e, sc_lo=1.05, sc_hi=1.38)

    return foliage


def build_landuse_zones(cor: RealCorridorSampler) -> list[dict]:
    """Authentic urban paved, industrial & Doi Den Hung forest landuse polygons for DemTerrainMesher."""
    def corridor_poly(s0: float, s1: float, lat0: float, lat1: float) -> list[list[float]]:
        return [[r2(x), r2(z)] for x, z in (cor.xz(s0, lat0), cor.xz(s1, lat0), cor.xz(s1, lat1), cor.xz(s0, lat1))]

    return [
        {"kind": "urban", "group": "urban", "name": "BXMD Moi Compound", "polygon_xz": corridor_poly(25.0, 210.0, 62.0, 155.0)},
        {"kind": "urban", "group": "urban", "name": "Dong Hoa Residential NW", "polygon_xz": corridor_poly(-20.0, 835.0, -165.0, -18.0)},
        {"kind": "urban", "group": "urban", "name": "Ga Metro Suoi Tien & Thu Duc SE", "polygon_xz": corridor_poly(-20.0, 680.0, 18.0, 95.0)},
        {"kind": "industrial", "group": "industrial", "name": "KCN Binh An & Gara Loop NW", "polygon_xz": corridor_poly(835.0, 2125.0, -155.0, -18.0)},
        {"kind": "industrial", "group": "industrial", "name": "Binh An Yards SE", "polygon_xz": corridor_poly(680.0, 1055.0, 18.0, 85.0)},
        {"kind": "green", "group": "green", "name": "Doi Rung Den Hung SE", "polygon_xz": corridor_poly(1055.0, 1480.0, 48.0, 175.0)},
        {"kind": "industrial", "group": "industrial", "name": "Binh Thang - Hiep Phu - Tan Van SE", "polygon_xz": corridor_poly(1480.0, 2125.0, 18.0, 130.0)},
    ]


def build_interact_zones(cor: RealCorridorSampler, meta: dict) -> list[dict]:
    """Build 4 Live Interact Zones: rest_bxmd_moi, repair_gara_binh_an, fuel_tram_xang_hiep_phu, turnaround_km02."""
    rest_f = meta["apron_rest"]
    gp = meta["gara_pit"]
    hp = meta["hp_pad"]
    ta_f = cor.sample(TURNAROUND_S, 0.0)
    return [
        {
            "id": "rest_bxmd_moi",
            "trigger_id": "rest_bxmd_moi",
            "kind": "rest",
            "is_terminal": True,
            "edge_id": "bxmd_moi_apron",
            "s_m": 54.0,
            "pos": [r2(rest_f["x"]), r2(meta["apron_y"]), r2(rest_f["z"])],
            "yaw_rad": r4(rest_f["yaw"]),
            "yaw_deg": r2(math.degrees(rest_f["yaw"])),
            "half_extents": [5.5, 10.0],
            "radius_m": 12.0,
            "rest_hours": 6.0,
            "label_vi": "BX Miền Đông Mới",
            "label_en": "Mien Dong Terminal",
            "action_vi": "Điểm Danh & Nghỉ (+6h)",
            "action_en": "Check-In & Rest (+6h)",
        },
        {
            "id": "repair_gara_binh_an",
            "trigger_id": "repair_gara_binh_an",
            "kind": "repair",
            "edge_id": "sr_gara_binh_an_loop",
            "s_m": GARA_S,
            "pos": [r2(gp["x"]), r2(gp["y"]), r2(gp["z"])],
            "yaw_rad": r4(cor.yaw_ml),
            "yaw_deg": r2(math.degrees(cor.yaw_ml)),
            "half_extents": [3.8, 9.8],
            "radius_m": 12.0,
            "label_vi": "Gara Ô Tô Bình An",
            "label_en": "Binh An Coach Repair Garage",
            "action_vi": "Sửa Xe 100%",
            "action_en": "Repair Coach 100%",
        },
        {
            "id": "fuel_tram_xang_hiep_phu",
            "trigger_id": "fuel_tram_xang_hiep_phu",
            "kind": "fuel",
            "edge_id": "apron_hiep_phu_fuel_e",
            "s_m": HIEP_PHU_S,
            "pos": [r2(hp["x"]), r2(hp["y"]), r2(hp["z"])],
            "yaw_rad": r4(cor.yaw_ml),
            "yaw_deg": r2(math.degrees(cor.yaw_ml)),
            "half_extents": [4.0, 10.5],
            "radius_m": 12.0,
            "label_vi": "Trạm Xăng Dầu Hiệp Phú 2",
            "label_en": "Hiep Phu 2 Fuel Station",
            "action_vi": "Đổ Đầy Dầu Diesel",
            "action_en": "Refuel Diesel 100%",
        },
        {
            "id": "turnaround_km02",
            "trigger_id": "turnaround_km02",
            "kind": "turnaround",
            "edge_id": "ml_xalo_km02",
            "s_m": TURNAROUND_S,
            "pos": [r2(ta_f["x"]), r2(ta_f["y"]), r2(ta_f["z"])],
            "yaw_rad": r4(cor.yaw_ml),
            "yaw_deg": r2(math.degrees(cor.yaw_ml)),
            "radius_m": 22.0,
            "label_vi": "Cửa Ngõ Tân Vạn — Quay Đầu Km 2.1",
            "label_en": "Tan Van Gateway — Km 2.1 Turnaround",
            "action_vi": "Quay Đầu Về BX Miền Đông Mới",
            "action_en": "Loop Back to Mien Dong Terminal",
            "hint_vi": "Cuối Chặng 2 (Km 2.10 Cửa Ngõ Tân Vạn) — Vào vòng quay đầu phía trước về BX Miền Đông Mới",
            "hint_en": "End of Stage 2 (Km 2.10 Tan Van Gateway) — Follow turnaround loop ahead back to Mien Dong Terminal",
        },
    ]


def build_route_manifest(cor: RealCorridorSampler, meta: dict, geo: dict) -> dict:
    """Build Stage 1+2 route_manifest.json (total_length_m=2100.0, 6 selectable zones, 7 POIs)."""
    sp = meta["apron_spawn"]
    gara_sp = cor.sample(1476.0, GARA_LAT, y_override=meta["gara_y"])
    hp_sp = cor.sample(1894.0, 16.6)
    f_metro = cor.sample(490.0, 20.0)
    f_dh = cor.sample(DEN_HUNG_S, 46.0)
    f_tn = cor.sample(JCT_3_S, 0.0)
    f_gara = meta["gara_pit"]
    f_hp = meta["hp_pad"]
    f_ta = cor.sample(TURNAROUND_S, 0.0)

    cp_count = 106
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
            "s_end": 1060.0,
            "lateral_offset_m": 4.5,
            "speed_limit_kmh": 80,
            "selectable": False,
        },
        "kcn_binh_an": {
            "label_vi": "KCN Bình An - Đền Hùng",
            "label_en": "Binh An IP - Den Hung",
            "s_m": 1150.0,
            "s_start": 1060.0,
            "s_end": 1460.0,
            "lateral_offset_m": 4.5,
            "speed_limit_kmh": 80,
            "selectable": True,
        },
        "gara_binh_an": {
            "label_vi": "Gara Ô Tô Bình An",
            "label_en": "Binh An Repair Garage",
            "s_m": GARA_S,
            "s_start": 1460.0,
            "s_end": 1860.0,
            "lateral_offset_m": 0.0,
            "speed_limit_kmh": 80,
            "selectable": False,
            "spawn_edge_id": "sr_gara_binh_an_loop",
            "edge_id": "sr_gara_binh_an_loop",
            "spawn_s_m": 71.0,
            "edge_s_m": 71.0,
            "spawn_pos": [r2(gara_sp["x"]), r2(gara_sp["y"]), r2(gara_sp["z"])],
            "spawn_forward": [r4(ML_FWD_X), 0.0, r4(ML_FWD_Z)],
        },
        "tram_xang_hiep_phu": {
            "label_vi": "Trạm Xăng Hiệp Phú 2",
            "label_en": "Hiep Phu 2 Fuel Station",
            "s_m": HIEP_PHU_S,
            "s_start": 1860.0,
            "s_end": TOTAL_LENGTH_M,
            "lateral_offset_m": 0.0,
            "speed_limit_kmh": 80,
            "selectable": True,
            "spawn_edge_id": "song_hanh_right_e_ind",
            "edge_id": "song_hanh_right_e_ind",
            "spawn_pos": [r2(hp_sp["x"]), r2(hp_sp["y"]), r2(hp_sp["z"])],
            "spawn_forward": [r4(ML_FWD_X), 0.0, r4(ML_FWD_Z)],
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
            "id": "poi_den_hung",
            "kind": "pass",
            "label_vi": "Cổng & Đồi Rừng Đền Hùng",
            "label_en": "Hung Kings Memorial Gate",
            "s_m": DEN_HUNG_S,
            "x": r2(f_dh["x"]),
            "z": r2(f_dh["z"]),
            "zone_id": "kcn_binh_an",
        },
        {
            "id": "poi_thong_nhat",
            "kind": "hazard",
            "label_vi": "Ngã Ba Đường Thống Nhất (KCN Bình An)",
            "label_en": "Thong Nhat Junction (Binh An IP)",
            "s_m": JCT_3_S,
            "x": r2(f_tn["x"]),
            "z": r2(f_tn["z"]),
            "zone_id": "kcn_binh_an",
        },
        {
            "id": "poi_gara_binh_an",
            "kind": "fuel",
            "label_vi": "Gara Ô Tô Bình An (Sửa Xe)",
            "label_en": "Binh An Coach Repair Garage",
            "s_m": GARA_S,
            "x": r2(f_gara["x"]),
            "z": r2(f_gara["z"]),
            "zone_id": "gara_binh_an",
        },
        {
            "id": "poi_tram_xang_hiep_phu",
            "kind": "fuel",
            "label_vi": "Trạm Xăng Dầu Hiệp Phú 2",
            "label_en": "Hiep Phu 2 Fuel Station",
            "s_m": HIEP_PHU_S,
            "x": r2(f_hp["x"]),
            "z": r2(f_hp["z"]),
            "zone_id": "tram_xang_hiep_phu",
        },
        {
            "id": "poi_tan_van_km2",
            "kind": "terminal",
            "label_vi": "Cửa Ngõ Tân Vạn (Quay Đầu Km 2.1)",
            "label_en": "Tan Van Gateway (Km 2.1 Turnaround)",
            "s_m": TURNAROUND_S,
            "x": r2(f_ta["x"]),
            "z": r2(f_ta["z"]),
            "zone_id": "tram_xang_hiep_phu",
        },
    ]

    return {
        "id": "rt01_saigon_dalat",
        "format_version": 2,
        "display_name": "TP.HCM (BX Miền Đông Mới) -> Bình An - Hiệp Phú Km 2.1 (QL20 Đà Lạt)",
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
    """Strict ADR-0008 Rev 5 mechanical self-audit before writing outputs."""
    # 1. 0-Emoji Gate
    for name, txt in (("route_manifest.json", manifest_text), ("seg_01_tphcm_bxmd.json", sector_text)):
        hits = EMOJI_RE.findall(txt)
        if hits:
            raise AssertionError(f"0-Emoji Gate failed in {name}: {hits[:4]}")

    # 2. ZERO retro city_blocks & ZERO treeline_curtains Gate
    if len(sector.get("city_blocks", [])) != 0:
        raise AssertionError(f"city_blocks MUST be empty ([]), found {len(sector['city_blocks'])}")
    if len(sector.get("treeline_curtains", [])) != 0:
        raise AssertionError(f"treeline_curtains MUST be empty ([]), found {len(sector['treeline_curtains'])}")

    # 3. Road Graph seam & min turning radius >= 18.0 m Gate
    edges = sector["road_graph"]["edges"]
    edges_by_id = {e["id"]: e for e in edges}
    seams = [
        ("bxmd_moi_apron", "duong_so_13_exit"),
        ("song_hanh_right_e", "song_hanh_right_e_ind"),
        ("song_hanh_left_w", "song_hanh_left_w_ind"),
        ("sr_duong_thong_nhat_w", "sr_gara_binh_an_loop"),
        ("sr_gara_binh_an_loop", "sr_duong_so_4_w"),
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

    # 4. ALL 52 Blender 5.3 GLBs present in sector & exist on disk
    used_assets: set[str] = set()
    for arr_key in ("hero_placements", "buildings", "foliage", "props"):
        for item in sector.get(arr_key, []):
            used_assets.add(str(item["asset"]))
    missing_52 = sorted(set(ASSET_PATHS.keys()) - used_assets)
    if missing_52:
        raise AssertionError(f"Missing required GLB asset(s) in sector JSON ({len(missing_52)}): {missing_52}")
    for key, rpath in ASSET_PATHS.items():
        abs_p = os.path.join(REPO_ROOT, *rpath.replace("res://", "").split("/"))
        if not os.path.isfile(abs_p):
            raise AssertionError(f"GLB asset missing on disk: {rpath}")

    # 5. ALL 10 QCVN Traffic Lights STRICTLY BEFORE Intersection + prop_vn_gantry_lane_blue facing Gate
    tl_report: list[dict] = []
    gantry_report: list[dict] = []
    for p in sector["props"]:
        if p["asset"] == "prop_vn_traffic_light":
            s_p = float(p["s_m"])
            j_s = float(p["junction_s_m"])
            lat_p = float(p["lat_m"])
            dir_p = str(p["approach_dir"])
            yw = float(p["yaw_rad"])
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
        elif p["asset"] == "prop_vn_gantry_lane_blue":
            yw = float(p["yaw_rad"])
            arm_x, arm_z = -math.cos(yw), math.sin(yw)
            face_x, face_z = math.sin(yw), math.cos(yw)
            arm_dot = arm_x * (-ML_RIGHT_X) + arm_z * (-ML_RIGHT_Z)
            face_dot = face_x * (-ML_FWD_X) + face_z * (-ML_FWD_Z)
            ec, hit_e = edge_idx.min_clearance(p["pos"][0], p["pos"][2])
            assert arm_dot >= 0.999, f"Blue gantry arm dot={arm_dot:.4f} < 0.999"
            assert face_dot >= 0.999, f"Blue gantry board face dot={face_dot:.4f} < 0.999"
            assert ec >= 0.25, f"Blue gantry clips edge '{hit_e}' (clear={ec:.2f}m)"
            gantry_report.append({
                "s_m": p["s_m"], "lat_m": p["lat_m"], "pos": p["pos"],
                "arm_dot": round(arm_dot, 4), "face_dot": round(face_dot, 4), "edge_clear_m": round(ec, 2),
            })
    assert len(tl_report) == 10, f"Expected 10 BEFORE-intersection traffic lights, got {len(tl_report)}"
    assert len(gantry_report) >= 1, "Expected prop_vn_gantry_lane_blue verification"

    # 6. Exact 2D SAT Zero-Overlap Gate (All Buildings & Heroes) + Zero Road Encroachments!
    drive_through_heroes = {
        "hero_gantry_qcvn_km01", "hero_bxmd_gate", "hero_metro_viaduct_span",
        "hero_den_hung_gate", "hero_gara_binh_an", "hero_tram_xang_hiep_phu",
    }
    ground_hero_obbs: list[tuple[float, float, float, float, float, str]] = []
    for h in sector["hero_placements"]:
        ha = h["asset"]
        if ha in ("hero_gantry_qcvn_km01", "hero_metro_viaduct_span"):
            continue
        hobb = hero_world_obb(h, extra_pad=0.0)
        for prev_h in ground_hero_obbs:
            if obb_overlap_sat(hobb, prev_h[:5], pad=0.0):
                raise AssertionError(f"Hero overlap between {h['id']} and {prev_h[5]}!")
        if ha not in drive_through_heroes and ha != "hero_bxmd_moi_terminal":
            for px, pz in obb_corners_xz(*hobb):
                ec, hit_e = edge_idx.min_clearance(px, pz)
                if ec < 1.5:
                    raise AssertionError(f"Hero '{h['id']}' encroaches edge '{hit_e}': clear={ec:.2f}m")
        ground_hero_obbs.append((hobb[0], hobb[1], hobb[2], hobb[3], hobb[4], h["id"]))

    b_obbs: list[tuple[float, float, float, float, float, str]] = []
    belt_counts = Counter()
    for idx_b, b in enumerate(sector["buildings"]):
        belt_counts[int(b.get("belt", 1))] += 1
        bw, bd = FOOTPRINTS_XZ[b["asset"]]
        sc_xz = float(b["scale"][0])
        ew, ed = bw * sc_xz, bd * sc_xz
        yw = float(b["yaw_rad"])
        bx, _, bz = b["pos"]
        cur = (bx, bz, ew, ed, yw)
        for prev_h in ground_hero_obbs:
            if obb_overlap_sat(cur, prev_h[:5], pad=0.0):
                raise AssertionError(f"Building #{idx_b} ({b['asset']} @ s={b['s_m']}) overlaps hero {prev_h[5]}!")
        for j, prev in enumerate(b_obbs):
            if obb_overlap_sat(cur, prev[:5], pad=0.0):
                raise AssertionError(f"Building overlap between #{idx_b} ({b['asset']}) and #{j} ({prev[5]})")
        b_obbs.append((bx, bz, ew, ed, yw, b["asset"]))

        for px, pz in obb_corners_xz(*cur):
            c_pt, hit_pt = edge_idx.min_clearance(px, pz)
            if c_pt < 2.2:
                raise AssertionError(f"Building #{idx_b} ({b['asset']} @ s={b['s_m']}) encroaches '{hit_pt}': {c_pt:.2f}m")

    # 7. Stage 2 Belt 1 Strict Adjacency Anti-Repetition Gate
    for flank_sign, flank_lbl in ((-1, "NW"), (1, "SE")):
        b1_flank = []
        for b in sector["buildings"]:
            if int(b.get("belt", 1)) != 1 or float(b["s_m"]) < 1050.0:
                continue
            sb, lb = cor.to_slat(b["pos"][0], b["pos"][2])
            if (lb < 0 and flank_sign < 0) or (lb > 0 and flank_sign > 0):
                b1_flank.append((sb, b["asset"]))
        b1_flank.sort(key=lambda t: t[0])
        for i in range(len(b1_flank) - 1):
            if b1_flank[i][1] == b1_flank[i + 1][1] and abs(b1_flank[i + 1][0] - b1_flank[i][0]) < 45.0:
                raise AssertionError(
                    f"Belt 1 {flank_lbl} adjacent duplicate '{b1_flank[i][1]}' at s={b1_flank[i][0]:.1f} & {b1_flank[i + 1][0]:.1f}"
                )

    # 8. All 8 fence styles, 4 live interact_zones, 6 zones, 7 POIs, connector_out @ 2,100 m
    fence_kinds = {f["kind"] for f in sector["fences"]}
    req_fences = {"bxmd_fence", "hospital_blue", "metro_green", "yard_zinc", "picket_green", "blue_grille", "chevron_hoarding", "white_precast"}
    assert req_fences.issubset(fence_kinds), f"Missing fence styles: {sorted(req_fences - fence_kinds)}"
    assert len(manifest["zones"]) == 6, f"Expected 6 zones, got {len(manifest['zones'])}"
    assert len(manifest["pois"]) == 7, f"Expected 7 POIs, got {len(manifest['pois'])}"
    iz_ids = {z["id"] for z in sector["interact_zones"]}
    req_iz = {"rest_bxmd_moi", "repair_gara_binh_an", "fuel_tram_xang_hiep_phu", "turnaround_km02"}
    assert iz_ids == req_iz, f"Interact zones mismatch: got {sorted(iz_ids)}, expected {sorted(req_iz)}"
    assert abs(float(sector["connector_out"]["s_m"]) - TOTAL_LENGTH_M) < 1e-4

    return {
        "min_r_report": min_r_report,
        "tl_report": tl_report,
        "gantry_report": gantry_report,
        "belt_counts": dict(sorted(belt_counts.items())),
        "unique_assets": len(used_assets),
    }


def main() -> int:
    if not os.path.isfile(REAL_GEO_PATH):
        print(f"[ERROR] Missing real geo dataset: {REAL_GEO_PATH}", file=sys.stderr)
        return 1

    with open(REAL_GEO_PATH, "r", encoding="utf-8") as f:
        geo = json.load(f)

    rng = random.Random(20260221)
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

    sector_payload = {
        "sector_id": "seg_01_tphcm_bxmd",
        "route_id": "rt01_saigon_dalat",
        "format_version": 2,
        "stage": "stage_2_km02",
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
    print(f"[OK] Wrote {SECTOR_OUT_PATH} ({s_kb:.1f} KB, city_blocks=0, treeline_curtains=0, unique_GLBs={report['unique_assets']}/52)")
    print(
        f"[COUNTS] edges={len(road_graph['edges'])} | nodes={len(road_graph['nodes'])} | "
        f"heroes={len(heroes)} | buildings={len(buildings)} (belts={report['belt_counts']}) | "
        f"foliage={len(foliage)} | props={len(props)} | wires={len(overhead_wires)} | "
        f"fences={len(fences)} | retaining_walls={len(sector_payload['retaining_walls'])} | "
        f"interact_zones={len(interact_zones)}"
    )
    print(f"[HEROES] {dict(Counter(h['asset'] for h in heroes))}")
    print(f"[BLDGS]  {dict(Counter(b['asset'] for b in buildings))}")
    print(f"[FOLIAG] {dict(Counter(f['asset'] for f in foliage))}")
    print(f"[PROPS]  {dict(Counter(p['asset'] for p in props))}")
    print(f"[FENCES] {dict(Counter(f['kind'] for f in fences))}")
    print(f"[INTERACT_ZONES] {[(z['id'], z['kind'], z['pos']) for z in interact_zones]}")
    print(f"[CONNECTOR_OUT] {meta['connector_out']}")
    print("[TRAFFIC_LIGHTS_BEFORE_INTERSECTION]")
    for tl in report["tl_report"]:
        print(
            f"  s={tl['s_m']:6.1f}m lat={tl['lat_m']:+6.2f}m dir={tl['dir']} jct={tl['jct_s']:6.1f}m "
            f"pos={tl['pos']} yaw={tl['yaw_rad']:+.4f}rad arm_dot={tl['arm_dot']:.4f} "
            f"led_dot={tl['led_dot']:.4f} clear={tl['edge_clear_m']:.2f}m"
        )
    print("[GANTRY_LANE_BLUE]")
    for gb in report["gantry_report"]:
        print(f"  s={gb['s_m']:6.1f}m lat={gb['lat_m']:+6.2f}m pos={gb['pos']} arm_dot={gb['arm_dot']:.4f} face_dot={gb['face_dot']:.4f} clear={gb['edge_clear_m']:.2f}m")
    print("[EDGES]")
    for e in road_graph["edges"]:
        info = sample_polyline_at_s(e["control_points"], 0.0)
        mr = report["min_r_report"][e["id"]]
        r_txt = f"min_R={mr:.1f}m" if mr < 1e7 else "straight"
        sh_txt = f" shoulder={e['outer_shoulder']}" if "outer_shoulder" in e else ""
        print(
            f"  {e['id']:24s} profile={e['profile']:15s} w={e['width_m']:4.1f}m "
            f"len={info['total_length_m']:6.1f}m pts={len(e['control_points']):3d} {r_txt}{sh_txt}"
        )
    return 0


if __name__ == "__main__":
    sys.exit(main())
