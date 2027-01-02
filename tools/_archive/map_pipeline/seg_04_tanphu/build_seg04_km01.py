#!/usr/bin/env python3
"""Stage D Builder — seg_04_tanphu_madagui Km 01 (s = 17,520.0 -> 19,100.0 m, total rt01 = 19.10 km).

Opens Sector 5 (index 4) seamlessly from seg_03 n_ml_17520 through Vuon Trai Cay Tan Phu,
Ben Xe Tan Phu (free drive-through coach bay, 0 LIVE trigger), Selectable Spawn Zone #12 tt_tan_phu,
Nha Long Cho Tan Phu, Cat Tien QCVN Gantry, Nga Ba Ta Lai / DT.774B Fishbone intersection,
and Dai Lo TT. Tan Phu Dong Bac to locked connector_out n_ml_19100.
"""

from __future__ import annotations

import json
import math
import os
import random
import sys
from typing import Any

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
PIPELINE_DIR = os.path.abspath(os.path.join(SCRIPT_DIR, ".."))
REPO_ROOT = os.path.abspath(os.path.join(PIPELINE_DIR, "..", ".."))
for _p in (PIPELINE_DIR, SCRIPT_DIR):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import build_seg04_km01_corridor as ic
import v0215_rev64_overhaul as v0215
import v0218_pole_wire_overhaul as v0218
from corridor_kit.clearance import FacadeDiversityTracker, RoadClearanceIndex, obb_corners_xz, obb_overlap_sat, point_in_polygon_xz
from corridor_kit.geometry import CorridorFrame, clamp, r2, wrap_pi
from corridor_kit.packaging import (
    _atomic_write_json, audit_text_neutrality_and_emoji, build_km_survey_evidence,
    load_sector_prefix_and_strip_frontier, sync_route_manifests, validate_sector_payload,
)
from corridor_kit.scenery import (
    BELT23_FOOTPRINTS, VN_COACH_TINTS, VN_TRUCK_TINTS, build_open_lot_horizon_breakers, build_synced_pole_wire_run,
    fill_belt1_contiguous_frontage, fill_belt23_sightlines, make_qcvn_traffic_light, make_verge_clutter_config,
    pick_parked_car_type_and_tint, place_organic_foliage, place_real_footprints, scatter_vn_street_clutter,
)
from v024_seg01_seamless.junction_builder import sample_edge_3d

GEO_PATH = os.path.join(REPO_ROOT, "_staging", "geo", "seg_04_tanphu_madagui_km01_real_geo.json")
SURF_PATH = os.path.join(REPO_ROOT, "_staging", "geo", "seg_04_km01_surface_proposals.json")
SV_EV_PATH = os.path.join(REPO_ROOT, "_staging", "geo", "seg_04_km01_sv_evidence.json")
SAT_DIR = os.path.join(REPO_ROOT, "_staging", "geo", "satellite")
BLUEPRINT_REL = "docs/studio/blueprints/seg_04_km01_streetview_blueprint.md"

SEG03_JSON_PATH = os.path.join(REPO_ROOT, "data", "routes", "rt01_saigon_dalat", "sectors", "seg_03_ql20_langa.json")
SEG04_JSON_PATH = os.path.join(REPO_ROOT, "data", "routes", "rt01_saigon_dalat", "sectors", "seg_04_tanphu_madagui.json")
ROUTE_MANIFEST_PATH = os.path.join(REPO_ROOT, "data", "routes", "rt01_saigon_dalat", "route_manifest.json")
CATALOG_MANIFEST_PATH = os.path.join(REPO_ROOT, "data", "route_manifests", "rt01_saigon_dalat.json")

DISPLAY_NAME_VI = "TP.HCM -> Dầu Giây -> Đá Ba Chồng -> Tân Phú"
DISPLAY_NAME_EN = "HCMC -> Dau Giay -> Da Ba Chong -> Tan Phu"
SELECTABLE_ZONES_12 = (
    "bxmd_moi", "kcn_binh_an", "cau_song_dong_nai", "cau_vuot_vung_tau", "kcn_bien_hoa_seg02",
    "ham_chui_tam_hiep", "nga_tu_amata", "nga_tu_dau_giay", "pho_cho_kiem_tan", "cau_la_nga",
    "da_ba_chong", "tt_tan_phu",
)

ASSET_FOOTPRINTS: dict[str, tuple[float, float]] = {
    **BELT23_FOOTPRINTS,
    "hero_tanphu_bus_station": (24.0, 14.0), "hero_tanphu_market_hall": (26.0, 16.0),
    "hero_tanphu_cattien_gantry": (17.6, 2.2), "prop_vn_durian_fruit_stall": (6.4, 4.2),
    "tree_vn_orchard_durian_rambutan": (8.5, 8.6), "forest_vn_orchard_grove_3t": (17.1, 10.1),
    "kit_vn_ql20_shophouse_row_a": (20.0, 9.0), "kit_vn_ql20_shophouse_row_b": (22.0, 9.0),
    "prop_vn_shop_signboard_cluster": (3.1, 1.3), "foliage_vn_banana_clump": (4.6, 4.6),
    "prop_vn_orchard_b40_fence": (8.0, 0.4), "prop_vn_sidewalk_cafe_set": (2.6, 2.2),
    "kit_vn_granite_boulder_cluster": (26.0, 18.0), "kit_vn_dinhquan_town_shophouse_row": (21.9, 11.5),
    "kit_vn_alley_shophouse_row_a": (22.0, 11.5), "kit_vn_alley_shophouse_row_b": (22.0, 11.5),
    "kit_toe3_bon_nuoc_shophouse_3f": (8.5, 12.0), "kit_vn_bienhoa_terrace_3f_balcony": (11.5, 11.5),
    "kit_vn_bienhoa_shophouse_4f_cream": (9.0, 11.5), "kit_vn_bienhoa_shop_striped_awning": (12.5, 11.0),
    "kit_vn_bienhoa_commercial_2f_corner": (13.0, 12.0), "kit_vn_tanvan_shophouse_3f_glass": (8.5, 11.0),
    "kit_vn_tanvan_townhouse_2f_balcony": (9.5, 11.5), "kit_vn_house_2f_thai_roof": (9.5, 12.0),
    "kit_vn_house_3f_shutter": (8.5, 11.5), "kit_vn_corner_house_concrete": (11.0, 11.0),
    "kit_vn_corner_cafe": (10.5, 11.0), "kit_vn_shophouse_1f_tin": (9.5, 11.0),
    "kit_vn_eatery_com_binh_dan": (10.5, 11.0), "kit_vn_lube_parts_shop": (11.5, 11.0),
    "kit_vn_blue_tin_garage_shop": (12.0, 14.0), "prop_vn_motorbike_row": (3.2, 2.2),
    "prop_vn_bus_stop_shelter": (4.8, 2.4),
}
QL20_ROW_ASSETS: frozenset[str] = frozenset({"kit_vn_ql20_shophouse_row_a", "kit_vn_ql20_shophouse_row_b"})
BRIGHT_QL20_TINTS: tuple[list[float], ...] = (
    [0.99, 0.99, 1.00], [1.00, 0.98, 0.96], [0.96, 1.00, 0.98],
    [1.02, 1.00, 0.97], [0.97, 0.99, 1.02], [1.01, 0.98, 1.00],
)
QL20_TOWN_ROW_POOL: tuple[str, ...] = (
    "kit_vn_ql20_shophouse_row_a", "kit_vn_ql20_shophouse_row_b",
    "kit_vn_ql20_shophouse_row_a", "kit_vn_ql20_shophouse_row_b",
    "kit_vn_ql20_shophouse_row_a", "kit_vn_ql20_shophouse_row_b",
    "kit_vn_bienhoa_shop_striped_awning", "kit_vn_ql20_shophouse_row_a",
    "kit_vn_ql20_shophouse_row_b", "kit_vn_eatery_com_binh_dan",
)
POOLS_TANPHU: dict[str, tuple[str, ...]] = {
    "large": ("kit_vn_ql20_shophouse_row_a", "kit_vn_ql20_shophouse_row_b", "kit_vn_belt2_neighborhood_block"),
    "medium": ("kit_vn_corner_cafe", "kit_vn_bienhoa_shop_striped_awning", "kit_vn_eatery_com_binh_dan", "kit_vn_house_2f_thai_roof", "kit_vn_lube_parts_shop"),
    "small": ("kit_vn_house_2f_thai_roof", "kit_vn_eatery_com_binh_dan", "kit_vn_bienhoa_shop_striped_awning", "kit_vn_corner_cafe", "kit_vn_shophouse_1f_tin", "kit_vn_tanvan_townhouse_2f_balcony"),
    "belt3": ("kit_vn_belt3_cluster_urban", "kit_vn_belt2_neighborhood_block"),
}
FLAT_ROOFTOP_SLABS: dict[str, tuple[float, float, float]] = {
    "kit_toe3_bon_nuoc_shophouse_3f": (0.0, 10.84, 0.0), "kit_vn_bienhoa_commercial_2f_corner": (0.0, 8.15, 0.0),
    "kit_vn_bienhoa_terrace_3f_balcony": (-1.5, 10.22, 0.0), "kit_vn_corner_house_concrete": (0.0, 7.10, 0.0),
    "kit_vn_house_3f_shutter": (0.0, 11.40, 0.0), "kit_vn_tanvan_townhouse_2f_balcony": (0.0, 7.84, 0.0),
    "kit_vn_bienhoa_shophouse_4f_cream": (0.0, 14.76, 0.0), "kit_vn_tanvan_shophouse_3f_glass": (0.0, 11.20, 0.0),
}
DURIAN_STALL_SLOTS: tuple[tuple[float, float, int], ...] = (
    (17660.0, 12.6, -1), (17795.0, -13.4, 1), (17965.0, 12.6, -1), (18085.0, -13.4, 1),
)
# Layby pad bounds (s_lo, s_hi, lat_lo, lat_hi) giving >= 2.0 m margin around stall + parked pickup/bikes
DURIAN_LAYBY_BOUNDS: tuple[tuple[float, float, float, float], ...] = (
    (17646.5, 17675.0, 6.7, 16.4), (17781.5, 17808.5, -17.0, -6.7),
    (17950.0, 17978.5, 6.7, 16.4), (18071.5, 18098.5, -17.0, -6.7),
)


def _ribbon(cor: CorridorFrame, s0: float, s1: float, l0: float, l1: float, step: float = 20.0) -> list[list[float]]:
    """Sample a curved spline-following multi-vertex ribbon polygon (eliminates chord bow gaps on bends)."""
    n = max(1, int(math.ceil(abs(s1 - s0) / max(step, 2.0))))
    ss = [s0 + (s1 - s0) * (k / float(n)) for k in range(n + 1)]
    return [list(map(r2, cor.xz(sv, l0))) for sv in ss] + [list(map(r2, cor.xz(sv, l1))) for sv in reversed(ss)]


def _dist_to_poly_xz(px: float, pz: float, poly: list[tuple[float, float]]) -> float:
    if point_in_polygon_xz(px, pz, poly):
        return 0.0
    best_sq, n = 1e18, len(poly)
    for i in range(n):
        ax, az = poly[i]; bx, bz = poly[(i + 1) % n]; dx, dz = bx - ax, bz - az; lsq = dx * dx + dz * dz
        t = clamp(((px - ax) * dx + (pz - az) * dz) / lsq, 0.0, 1.0) if lsq > 1e-9 else 0.0
        best_sq = min(best_sq, (px - (ax + dx * t)) ** 2 + (pz - (az + dz * t)) ** 2)
    return math.sqrt(best_sq)


def _max_mainline_grade_pct(edges: list[dict[str, Any]], step_m: float = 2.0, chord_m: float = 10.0) -> tuple[float, str, float]:
    k, worst_g, worst_eid, worst_s = max(1, int(round(chord_m / step_m))), 0.0, "", 0.0
    combined: list[tuple[float, float, float, str, float]] = []
    for e in edges:
        if not e.get("is_mainline"):
            continue
        eid, s0, pts = str(e.get("id", "")), float(e.get("s_start_m", 0.0)), sample_edge_3d(e, step_m=step_m)
        combined.extend((p[0], p[1], p[2], eid, s0 + float(p[9])) for j, p in enumerate(pts) if not (combined and j == 0))
    for i in range(len(combined) - k):
        p0, p1 = combined[i], combined[i + k]
        dh = math.hypot(p1[0] - p0[0], p1[2] - p0[2])
        if dh > 1e-3 and (g := abs(p1[1] - p0[1]) / dh * 100.0) > worst_g:
            worst_g, worst_eid, worst_s = g, p0[3], p0[4]
    return round(worst_g, 2), worst_eid, round(worst_s, 1)


def _expected_surface_y(wx: float, wz: float, lot_records: list[tuple[bool, float | None, list[tuple[float, float]]]], dem_y_fn: Any) -> float:
    """Resolve exact baked support surface Y (flat_terrace Y -> slope lot +0.085 -> exact DEM)."""
    for is_ft, ly, poly in lot_records:
        if is_ft and ly is not None and point_in_polygon_xz(wx, wz, poly):
            return float(ly)
    for is_ft, _, poly in lot_records:
        if (not is_ft) and point_in_polygon_xz(wx, wz, poly):
            return float(dem_y_fn(wx, wz)) + 0.085
    return float(dem_y_fn(wx, wz))


def retire_seg03_km03_frontier(aabbs: dict[str, tuple[float, float, float, float]]) -> tuple[dict[str, Any], dict[str, Any]]:
    """Read-only verify seg_03_ql20_langa (already retired at n_ml_17520) without touching locked seg_03 JSON."""
    s03 = json.load(open(SEG03_JSON_PATH, "r", encoding="utf-8"))
    c_out = s03["connector_out"]
    assert c_out["node_id"] == "n_ml_17520" and c_out["pos"] == ic.CONNECTOR_IN["pos"]
    iz_ids = {str(z.get("id") or z.get("trigger_id") or "") for z in (s03.get("interact_zones") or [])}
    assert {"fuel_kiem_tan_ql20", "rest_cau_la_nga", "repair_dinh_quan"} <= iz_ids and "turnaround_seg03_km03" not in iz_ids
    audit_s03 = validate_sector_payload(s03, max_step_m=0.025, min_turn_radius_m=21.5)
    pw_s03 = v0218.audit_sector(s03, aabbs)
    assert pw_s03["total_issues"] == 0, f"seg_03 pole/wire audit failed: {pw_s03}"
    return audit_s03, pw_s03


def _try_bldg(buildings: list[dict[str, Any]], obbs: list[list[tuple[float, float]]], road_idx: RoadClearanceIndex, cor: CorridorFrame, dem_y_fn: Any, asset: str, wx: float, wz: float, yaw_b: float, belt: int, rng: random.Random, min_road: float = 3.2, pad_bldg: float = 1.2, sc: float = 1.0, y_ovr: float | None = None, no_ground_snap: bool = False) -> bool:
    bw, bd = ASSET_FOOTPRINTS.get(asset, (10.0, 11.0))
    if not road_idx.obb_clear(wx, wz, bw * sc, bd * sc, yaw_b, min_gap_m=min_road) or (belt == 1 and not road_idx.obb_sidewalk_clear(wx, wz, bw * sc, bd * sc, yaw_b, 0.5)): return False
    obb = obb_corners_xz(wx, wz, bw * sc, bd * sc, yaw_b)
    if any(obb_overlap_sat(obb, prev, pad=pad_bldg) for prev in obbs): return False
    sm, lm = cor.to_slat(wx, wz); g_vals = [float(dem_y_fn(px, pz)) for px, pz in [(wx, wz)] + obb]
    y_seat = float(y_ovr) if y_ovr is not None else ((min(g_vals) - 0.12) if belt >= 2 else (max(g_vals) - 0.05))
    obbs.append(obb)
    ent: dict[str, Any] = {"asset": asset, "asset_type": asset, "pos": [r2(wx), r2(y_seat), r2(wz)], "yaw_rad": round(wrap_pi(yaw_b), 4), "s_m": r2(sm), "lateral_m": r2(lm), "belt": belt, "use_detail_normal": True, "scale": [r2(sc), r2(sc), r2(sc)], "tint_rgb": [round(rng.uniform(0.87, 1.06), 2) for _ in range(3)], "km_tag": "km01"}
    if no_ground_snap: ent["no_ground_snap"] = True
    buildings.append(ent); return True


def build_s04_buildings(
    cor: CorridorFrame, geo_km01: dict[str, Any], road_idx: RoadClearanceIndex, drivable_idx: RoadClearanceIndex,
    hero_obbs: list[list[tuple[float, float]]], stall_obbs: list[list[tuple[float, float]]],
    net: dict[str, Any], dem_y_fn: Any, rng: random.Random,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]], list[dict[str, Any]], list[dict[str, Any]], list[list[tuple[float, float]]]]:
    """Build orchard garden homes, contiguous TT. Tan Phu shophouses, Overture footprints, Belt 2-3 & verticality."""
    placed_obbs, buildings = list(hero_obbs) + list(stall_obbs), []
    bldg_ex = [
        (18200.0, 18372.0, -52.0, -6.0), (18385.0, 18456.0, -48.0, -6.0), (18480.0, 18510.0, -20.0, 20.0),
        (18524.0, 18586.0, -36.0, 36.0), (18746.0, 18784.0, -82.0, -6.0), (18866.0, 18904.0, 6.0, 82.0), (19060.0, 19280.0, -68.0, 68.0),
    ]

    orch_homes = ("kit_vn_house_2f_thai_roof", "kit_vn_shophouse_1f_tin", "kit_vn_eatery_com_binh_dan", "kit_vn_corner_cafe")
    for idx, (sv, lm) in enumerate(((17572.0, -22.5), (17608.0, 23.0), (17720.0, -24.0), (17748.0, 23.5), (17875.0, -23.0), (17902.0, 24.0), (18025.0, -22.0), (18042.0, 21.5), (18125.0, 19.5))):
        wx, wz = cor.xz(sv, lm)
        _try_bldg(buildings, placed_obbs, road_idx, cor, dem_y_fn, orch_homes[idx % len(orch_homes)], wx, wz, wrap_pi(cor.yaw_at(sv) + (1 if lm < 0 else -1) * math.pi * 0.5), 1, rng, min_road=3.0, pad_bldg=1.2)

    # Anchor visible side-road & plaza corners with bright pitched-roof/windowed VN buildings (0 blank sand gables!)
    for sv_c, lm_c, ast_c in (
        (18172.0, -17.6, "kit_vn_corner_cafe"), (18172.0, 17.4, "kit_vn_ql20_shophouse_row_a"),
        (18310.0, 17.4, "kit_vn_ql20_shophouse_row_b"), (18510.0, -18.0, "kit_vn_corner_cafe"),
        (18510.0, 17.6, "kit_vn_ql20_shophouse_row_a"), (18602.0, -17.6, "kit_vn_ql20_shophouse_row_a"),
        (18602.0, 17.6, "kit_vn_ql20_shophouse_row_b"), (18736.0, -17.6, "kit_vn_corner_cafe"),
        (18854.0, 17.6, "kit_vn_corner_cafe"),
    ):
        wx, wz = cor.xz(sv_c, lm_c)
        _try_bldg(buildings, placed_obbs, road_idx, cor, dem_y_fn, ast_c, wx, wz, wrap_pi(cor.yaw_at(sv_c) - (1 if lm_c > 0 else -1) * math.pi * 0.5), 1, rng, min_road=2.6, pad_bldg=0.45)

    # Tight contiguous vibrant QL.20 market-town frontage (>=70% open-front pitched-roof row_a/b, 6m lively sidewalk!)
    buildings.extend(fill_belt1_contiguous_frontage(cor, road_idx, placed_obbs, rng, s_range=(18158.0, 18945.0), sides=(-1, 1), lat_range=(17.0, 19.8), step_m=21.2, max_count=62, pool=QL20_TOWN_ROW_POOL, interact_zones=net["interact_zones"], exclusions=bldg_ex, asset_footprints=ASSET_FOOTPRINTS, min_road_gap=2.5, min_sw_gap=0.5, min_interact_gap=18.0, pad_bldg=0.45, scale_range=(0.98, 1.03), dem_y_fn=dem_y_fn))

    raw_fps = sorted((geo_km01.get("building_footprints") or {}).get("buildings") or [], key=lambda f: -float(f.get("area_m2", 0.0)))
    bins, balanced_fps = {}, []
    for fp in raw_fps:
        wx, wz = cor.map_geo_xz(float(fp["cx"]), float(fp["cz"]))
        sm, lm = cor.to_slat(wx, wz)
        if 18150.0 <= sm <= 18965.0 and 24.0 <= abs(lm) <= 118.0:
            bk = (int(sm // 70.0), -1 if lm < 0 else 1, 2)
            if bins.get(bk, 0) < 3:
                bins[bk] = bins.get(bk, 0) + 1; balanced_fps.append(fp)
    b2_pools = {**POOLS_TANPHU, "large": ("kit_vn_belt2_neighborhood_block", "kit_vn_house_2f_thai_roof", "kit_vn_eatery_com_binh_dan")}
    buildings.extend(place_real_footprints(cor, balanced_fps, road_idx, placed_obbs, ASSET_FOOTPRINTS, b2_pools, rng, s_range=(18150.0, 18965.0), lat_range=(24.0, 118.0), exclusions=bldg_ex, min_road_gap=3.2, pad_bldg=1.2, diversity_tracker=FacadeDiversityTracker(window=2), d_yaw=cor.d_yaw, belt1_max_lat=32.0, belt2_max_lat=104.0, dem_y_fn=dem_y_fn))

    fb_pool = ("kit_vn_house_2f_thai_roof", "kit_vn_eatery_com_binh_dan", "kit_vn_bienhoa_shop_striped_awning", "kit_vn_corner_cafe", "kit_vn_shophouse_1f_tin")
    for sj, side, dists in ((ic.S_TALAI_JCT_M, -1, (28.0, 50.0, 72.0, 94.0)), (ic.S_TALAI_JCT_M, 1, (28.0, 50.0, 72.0)), (ic.S_RES_NW_M, -1, (28.0, 50.0)), (ic.S_RES_SE_M, 1, (28.0, 50.0))):
        for di, dist_m in enumerate(dists):
            for s_off in (-12.5, 12.5):
                wx, wz = cor.xz(sj + s_off, float(side) * dist_m)
                ast = fb_pool[(di + (1 if s_off > 0 else 0)) % len(fb_pool)]
                _try_bldg(buildings, placed_obbs, road_idx, cor, dem_y_fn, ast, wx, wz, wrap_pi(cor.yaw_at(sj) + (0.0 if s_off > 0 else math.pi)), 2, rng, min_road=2.6, pad_bldg=1.0)

    # Mandatory >= 4 Rev 6.3 Belt-3 verticality silhouettes + distant highland granite foothill clusters BEFORE Belt 2-3 fill!
    for sv_f, lv_f in ((18245.0, -172.0), (18320.0, 158.0), (18435.0, 174.0), (18675.0, -178.0), (18790.0, 168.0), (18860.0, -162.0)):
        if sum(1 for b in buildings if b.get("asset") == "kit_vn_midrise_cluster_6f") >= 5:
            break
        wx, wz = cor.xz(sv_f, lv_f)
        if drivable_idx.min_clearance(wx, wz) >= 115.0:
            _try_bldg(buildings, placed_obbs, road_idx, cor, dem_y_fn, "kit_vn_midrise_cluster_6f", wx, wz, cor.yaw_at(sv_f), 3, rng, min_road=24.0, pad_bldg=3.5)
    for sv_g, lv_g, sc_g, dyw in ((17740.0, -142.0, 1.18, 0.4), (17920.0, 146.0, 1.15, -0.5), (18960.0, -138.0, 1.24, 0.7), (19055.0, 142.0, 1.22, -0.6)):
        wx, wz = cor.xz(sv_g, lv_g)
        _try_bldg(buildings, placed_obbs, road_idx, cor, dem_y_fn, "kit_vn_granite_boulder_cluster", wx, wz, wrap_pi(cor.yaw_at(sv_g) + dyw), 3, rng, min_road=50.0, pad_bldg=2.5, sc=sc_g, no_ground_snap=True)

    rev62_fol, rev62_props, rev62_lu = [], [], []
    for s_rng, zmode in (((17530.0, 18155.0), "rural"), ((18160.0, 18935.0), "mixed"), ((18935.0, 19165.0), "rural")):
        b23 = fill_belt23_sightlines(cor, road_idx, placed_obbs, rng, s_range=s_rng, zone_mode=zmode, sides=(-1, 1), max_gap_m=50.0, belt2_lat_range=(48.0, 94.0), belt3_lat_range=(114.0, 165.0), exclusions=bldg_ex, asset_footprints=ASSET_FOOTPRINTS, min_road_gap=4.4, pad_bldg=1.8, dem_y_fn=dem_y_fn)
        buildings.extend(b23["buildings"]); rev62_fol.extend(b23["foliage"])
        ob = build_open_lot_horizon_breakers(cor, road_idx, placed_obbs, rng, s_range=s_rng, sides=(-1, 1), exclusions=bldg_ex, grove_spacing_m=64.0, landuse_spacing_m=72.0, fg_prop_spacing_m=74.0, include_pylons=True, dem_y_fn=dem_y_fn, asset_footprints=ASSET_FOOTPRINTS)
        buildings.extend([b for b in ob["buildings"] if "lot_fence" not in str(b.get("asset") or "") and "yard_fence" not in str(b.get("asset") or "")])
        rev62_fol.extend(ob["foliage"]); rev62_props.extend(ob["props"]); rev62_lu.extend(ob["landuse_zones"])

    clean_bldgs: list[dict[str, Any]] = []
    ql20_idx = 0
    for b in buildings:
        bx, _, bz = (float(v) for v in b["pos"]); asset = str(b.get("asset") or ""); sm_b, lm_b = cor.to_slat(bx, bz)
        if "belt3" in asset and drivable_idx.min_clearance(bx, bz) < 110.0:
            b["asset"] = b["asset_type"] = "kit_vn_belt2_neighborhood_block"; b["belt"] = 2
        if abs(lm_b) > 34.0 and int(b.get("belt", 1)) < 2:
            b["belt"] = 2
        if asset in QL20_ROW_ASSETS:
            b["tint_rgb"] = list(BRIGHT_QL20_TINTS[ql20_idx % len(BRIGHT_QL20_TINTS)]); ql20_idx += 1
        if int(b.get("belt", 1)) == 1 and asset != "kit_vn_granite_boulder_cluster":
            cx, cz = cor.xz(clamp(sm_b, ic.S_START_M, ic.S_END_M), 0.0)
            vx, vz = cx - bx, cz - bz; vl, yw = math.hypot(vx, vz) or 1.0, float(b.get("yaw_rad", 0.0))
            if (math.sin(yw) * vx + math.cos(yw) * vz) / vl < 0.0:
                b["yaw_rad"] = round(wrap_pi(yw + math.pi), 4)
        b["km_tag"] = "km01"; clean_bldgs.append(b)
    for lst in (rev62_fol, rev62_props, rev62_lu):
        for it in lst:
            it["km_tag"] = "km01"
            if abs(float(it.get("lateral_m", 0.0))) > 38.0 and int(it.get("belt", 1)) < 2:
                it["belt"] = 2

    all_obbs = list(hero_obbs) + [obb_corners_xz(float(b["pos"][0]), float(b["pos"][2]), ASSET_FOOTPRINTS.get(str(b.get("asset") or ""), (10.0, 11.0))[0] * float(b["scale"][0]), ASSET_FOOTPRINTS.get(str(b.get("asset") or ""), (10.0, 11.0))[1] * float(b["scale"][0]), float(b["yaw_rad"])) for b in clean_bldgs]
    return clean_bldgs, rev62_fol, rev62_props, rev62_lu, all_obbs


def build_s04_foliage(
    cor: CorridorFrame, road_idx: RoadClearanceIndex, bldg_obbs: list[list[tuple[float, float]]],
    stall_obbs: list[list[tuple[float, float]]], rev62_fol: list[dict[str, Any]],
    all_lot_records: list[tuple[bool, float | None, list[tuple[float, float]]]],
    all_urb_polys: list[list[tuple[float, float]]], pole_lamp_tl_pts: list[tuple[float, float]],
    veh_pts: list[tuple[float, float]], dem_y_fn: Any, rng: random.Random,
) -> list[dict[str, Any]]:
    """Build wild organic Dong Nai orchards w/ banana clumps, >=32 town shade trees & lush Belt 2-3 jungle hills."""
    all_lot_polys = [(ft, poly) for ft, _, poly in all_lot_records]
    cands, fol_out, grove_obbs, all_block_obbs = [], list(rev62_fol), [], list(bldg_obbs) + list(stall_obbs)
    _orch_tint = lambda: [round(rng.uniform(0.76, 1.12), 2), round(rng.uniform(0.86, 1.16), 2), round(rng.uniform(0.74, 1.00), 2)]

    # 1. Wild organic Dong Nai orchards (randomized positions/scales, mixed tropical species)
    orch_accents = ("tree_vn_coconut_palm", "tree_vn_tamarind_overhang", "tree_vn_oil_shade")
    for side in (-1.0, 1.0):
        for base_lat, step_s, s_stag in ((15.5, 16.5, 0.0), (28.5, 20.0, 9.0)):
            s_cur, oi = 17532.0 + s_stag, 0
            while s_cur <= 18150.0:
                ast_o = orch_accents[oi % len(orch_accents)] if (oi % 5 == 2) else "tree_vn_orchard_durian_rambutan"
                cands.append({"asset": ast_o, "s_m": s_cur + rng.uniform(-3.8, 3.8), "lat_m": side * (base_lat + rng.uniform(-2.6, 3.0)), "min_road": 2.6, "min_tree_gap": 7.6, "scale_range": (0.82, 1.22), "tint_rgb": _orch_tint()})
                s_cur += step_s; oi += 1

    def _try_grove(s_v: float, lat_v: float, sc_lo: float, sc_hi: float, ast_g: str = "forest_vn_orchard_grove_3t") -> None:
        wx, wz = cor.xz(s_v, lat_v)
        sc, yw = round(rng.uniform(sc_lo, sc_hi), 2), round(rng.uniform(-math.pi, math.pi), 3)
        gw, gd = (14.4, 12.4) if "rainforest" in ast_g else (16.8, 9.8)
        if not road_idx.obb_clear(wx, wz, gw * sc, gd * sc, yw, min_gap_m=4.5) or road_idx.min_sidewalk_clearance(wx, wz) < 3.0:
            return
        obb = obb_corners_xz(wx, wz, (gw - 0.5) * sc, (gd - 0.5) * sc, yw)
        if any(obb_overlap_sat(obb, bo, pad=1.2) for bo in all_block_obbs) or any(obb_overlap_sat(obb, go, pad=0.4) for go in grove_obbs):
            return
        grove_obbs.append(obb)
        fol_out.append({"asset": ast_g, "asset_type": ast_g, "pos": [r2(wx), r2(float(dem_y_fn(wx, wz)) - 0.18), r2(wz)], "yaw_rad": yw, "tilt_x_deg": round(rng.uniform(-1.2, 1.2), 2), "tilt_z_deg": round(rng.uniform(-1.2, 1.2), 2), "scale": [sc, round(clamp(sc * rng.uniform(0.96, 1.12), 0.92, 1.44), 2), sc], "tint_rgb": _orch_tint(), "s_m": r2(s_v), "lateral_m": r2(lat_v), "belt": 2 if abs(lat_v) < 88.0 else 3, "km_tag": "km01"})

    for side in (-1.0, 1.0):
        for rk_idx, (lat_r, step_r, slo, shi) in enumerate(((44.0, 30.0, 1.00, 1.18), (74.0, 38.0, 1.08, 1.28), (112.0, 48.0, 1.18, 1.38))):
            s_cur = 17538.0 + (rk_idx % 2) * (step_r * 0.5)
            while s_cur <= 18172.0:
                _try_grove(s_cur + rng.uniform(-3.0, 3.0), side * (lat_r + rng.uniform(-3.0, 3.0)), slo, shi, "forest_vn_rainforest_canopy_3t" if rk_idx == 2 else "forest_vn_orchard_grove_3t"); s_cur += step_r
        # Dark-green elevated rainforest & orchard canopy wall towering right behind TT. Tan Phu roofs (kills flat beige horizon!)
        for rk_idx, (lat_r, step_r, slo, shi, ast_t) in enumerate(((42.0, 58.0, 1.22, 1.42, "forest_vn_rainforest_canopy_3t"), (96.0, 68.0, 1.26, 1.46, "forest_vn_orchard_grove_3t"))):
            s_cur = 18175.0 + (rk_idx % 2) * (step_r * 0.5)
            while s_cur <= 18945.0:
                _try_grove(s_cur + rng.uniform(-4.0, 4.0), side * (lat_r + rng.uniform(-4.0, 4.0)), slo, shi, ast_t); s_cur += step_r
        for rk_idx, (lat_r, step_r, slo, shi) in enumerate(((44.0, 34.0, 1.04, 1.22), (82.0, 42.0, 1.16, 1.34))):
            s_cur = 18930.0 + (rk_idx % 2) * (step_r * 0.5)
            while s_cur <= 19230.0:
                _try_grove(s_cur, side * lat_r, slo, shi, "forest_vn_rainforest_canopy_3t" if rk_idx == 1 else "forest_vn_orchard_grove_3t"); s_cur += step_r
        for sv_n in range(18935, 19100, 22):
            cands.append({"asset": "tree_vn_orchard_durian_rambutan", "s_m": float(sv_n) + rng.uniform(-2.5, 2.5), "lat_m": side * rng.uniform(14.5, 18.0), "min_road": 2.8, "min_tree_gap": 7.8, "scale_range": (0.88, 1.18), "tint_rgb": _orch_tint()})
            cands.append({"asset": "tree_vn_orchard_durian_rambutan", "s_m": float(sv_n) + 10.0, "lat_m": side * rng.uniform(26.5, 32.0), "min_road": 3.0, "min_tree_gap": 8.0, "scale_range": (0.90, 1.18), "tint_rgb": _orch_tint()})
    for gi, lv in enumerate(range(-108, 112, 36)):
        if abs(lv) >= 20:
            _try_grove(19178.0 + (gi % 2) * 18.0, float(lv), 1.16, 1.36, "forest_vn_rainforest_canopy_3t")

    # 2. 5x-6x Denser TT. Tan Phu curbside shade trees (>=32 mature trees, >=4.0 m clear of poles/lamps/TLs!)
    town_t = ("tree_vn_oil_shade", "tree_vn_tamarind_overhang", "tree_vn_terminalia_canopy", "tree_vn_toe3_spherical_canopy")
    for sv_p, lv_p in ((18204.0, -14.0), (18368.0, -14.0), (18388.0, -15.5), (18456.0, -15.5)):
        cands.append({"asset": "tree_vn_royal_palm", "s_m": sv_p, "lat_m": lv_p, "min_road": 2.2, "min_tree_gap": 5.0})
    town_trees: list[dict[str, Any]] = []
    town_tree_pts: list[tuple[float, float]] = []
    for side in (-1.0, 1.0):
        s_t, ti = 18176.0 + (14.0 if side > 0 else 0.0), 0
        while s_t <= 18936.0:
            if not (18524.0 <= s_t <= 18588.0) and not (side < 0 and (18202.0 <= s_t <= 18460.0 or 18744.0 <= s_t <= 18786.0)) and not (side > 0 and 18864.0 <= s_t <= 18906.0):
                for ds_try in (0.0, 5.5, -5.5, 9.5):
                    sv_t = s_t + ds_try; lv_t = side * rng.uniform(9.3, 10.3); wx, wz = cor.xz(sv_t, lv_t)
                    if road_idx.min_clearance(wx, wz) < 2.1 or any(math.hypot(wx - px, wz - pz) < 4.0 for px, pz in pole_lamp_tl_pts): continue
                    if any(math.hypot(wx - vx, wz - vz) < 3.6 for vx, vz in veh_pts) or any(math.hypot(wx - tx, wz - tz) < 12.0 for tx, tz in town_tree_pts): continue
                    if any(_dist_to_poly_xz(wx, wz, fp) < 1.6 for is_ft, fp in all_lot_polys if is_ft): continue
                    if any(obb_overlap_sat(obb_corners_xz(wx, wz, 1.4, 1.4, 0.0), bo, pad=1.0) for bo in all_block_obbs): continue
                    sc_t = round(rng.uniform(0.92, 1.16), 2); ast_t = town_t[(ti + (1 if side > 0 else 0)) % len(town_t)]
                    town_tree_pts.append((wx, wz))
                    town_trees.append({"asset": ast_t, "asset_type": ast_t, "pos": [r2(wx), r2(float(dem_y_fn(wx, wz)) - 0.14), r2(wz)], "yaw_rad": round(rng.uniform(-math.pi, math.pi), 3), "tilt_x_deg": round(rng.uniform(-1.5, 1.5), 2), "tilt_z_deg": round(rng.uniform(-1.5, 1.5), 2), "scale": [sc_t, round(sc_t * rng.uniform(0.96, 1.10), 2), sc_t], "tint_rgb": _orch_tint(), "s_m": r2(sv_t), "lateral_m": r2(lv_t), "belt": 1, "km_tag": "km01"})
                    break
            s_t += 29.0; ti += 1

    # 3. Wild banana clumps (foliage_vn_banana_clump, ~58 clumps across orchards, stalls & rural ditches!)
    bananas: list[dict[str, Any]] = []
    banana_pts: list[tuple[float, float]] = []
    for side in (-1.0, 1.0):
        for s_lo, s_hi, step_b in ((17532.0, 18146.0, 21.0), (18942.0, 19092.0, 26.0)):
            sb, bi_b = s_lo + (10.0 if side > 0 else 0.0), 0
            while sb <= s_hi:
                lat_b = rng.uniform(11.4, 15.2) if (bi_b % 2 == 0) else rng.uniform(18.5, 25.0)
                sv_b = sb + rng.uniform(-3.8, 3.8); lv_b = side * lat_b; bx, bz = cor.xz(sv_b, lv_b)
                if road_idx.min_clearance(bx, bz) >= 3.4 and not any(_dist_to_poly_xz(bx, bz, fp) < 2.4 for _, fp in all_lot_polys) and not any(math.hypot(bx - vx, bz - vz) < 5.8 for vx, vz in veh_pts) and not any(math.hypot(bx - ox, bz - oz) < 5.5 for ox, oz in banana_pts) and not any(obb_overlap_sat(obb_corners_xz(bx, bz, 3.6, 3.6, 0.0), bo, pad=0.8) for bo in all_block_obbs):
                    sc_b = round(rng.uniform(0.86, 1.22), 2); banana_pts.append((bx, bz))
                    bananas.append({"asset": "foliage_vn_banana_clump", "asset_type": "foliage_vn_banana_clump", "pos": [r2(bx), r2(_expected_surface_y(bx, bz, all_lot_records, dem_y_fn) - 0.04), r2(bz)], "yaw_rad": round(rng.uniform(-math.pi, math.pi), 3), "scale": [sc_b, round(sc_b * rng.uniform(0.92, 1.14), 2), sc_b], "tint_rgb": _orch_tint(), "s_m": r2(sv_b), "lateral_m": r2(lv_b), "belt": 1 if lat_b <= 17.5 else 2, "km_tag": "km01"})
                sb += step_b; bi_b += 1

    # 4. Rich orchard understory strips + roadside wild weeds & bougainvillea (strictly outside lots/urban & >=5.8m veh!)
    brush_strips: list[dict[str, Any]] = []
    for side in (-1.0, 1.0):
        s_cur, bi = 17532.0 + (4.5 if side > 0 else 0.0), 0
        while s_cur <= 18146.0:
            if any((side * lv_st > 0.0) and (b_s0 - 8.5 <= s_cur <= b_s1 + 8.5) for (sv_st, lv_st, _), (b_s0, b_s1, _, _) in zip(DURIAN_STALL_SLOTS, DURIAN_LAYBY_BOUNDS)):
                s_cur += 11.5; bi += 1; continue
            lv = side * rng.uniform(11.6, 14.5); wx, wz = cor.xz(s_cur, lv)
            ast_s = "shrub_vn_bougainvillea" if (bi % 9 == 4) else "shrub_vn_rubber_understory_strip"
            sc_x, sc_y, sc_z = (round(rng.uniform(0.95, 1.25), 2), round(rng.uniform(0.88, 1.16), 2), round(rng.uniform(0.95, 1.20), 2))
            yw = round(wrap_pi(cor.yaw_at(s_cur) + math.pi * 0.5 + rng.uniform(-0.22, 0.22)), 3)
            b_obb = obb_corners_xz(wx, wz, 6.8 * sc_x, 2.4 * sc_z, yw)
            if road_idx.min_sidewalk_clearance(wx, wz) >= 0.7 and road_idx.obb_clear(wx, wz, 6.8 * sc_x, 2.4 * sc_z, yw, min_gap_m=1.2) and not any(_dist_to_poly_xz(wx, wz, fp) < 6.0 for _, fp in all_lot_polys) and not any(math.hypot(wx - vx, wz - vz) < 6.0 for vx, vz in veh_pts) and not any(obb_overlap_sat(b_obb, bo, pad=1.0) for bo in all_block_obbs):
                brush_strips.append({"asset": ast_s, "asset_type": ast_s, "pos": [r2(wx), r2(float(dem_y_fn(wx, wz)) - 0.04), r2(wz)], "yaw_rad": yw, "tilt_x_deg": 0.0, "tilt_z_deg": 0.0, "scale": [sc_x, sc_y, sc_z], "tint_rgb": _orch_tint(), "s_m": r2(s_cur), "lateral_m": r2(lv), "belt": 2 if ast_s == "shrub_vn_rubber_understory_strip" else 1, "km_tag": "km01"})
            s_cur += 11.5; bi += 1

    existing_pts = [(float(f["pos"][0]), float(f["pos"][2]), 5.8) for f in fol_out] + [(tx, tz, 5.5) for tx, tz in town_tree_pts]
    placed = place_organic_foliage(cor, cands, road_idx, all_block_obbs, rng, existing_pts=existing_pts, min_road=2.2, min_tree_gap=6.2, dem_y_fn=dem_y_fn)
    groves = {"forest_vn_hill_grove", "forest_vn_bamboo_grove", "kit_vn_riverbank_treeline_grove", "forest_vn_orchard_grove_3t", "forest_vn_rainforest_canopy_3t"}
    out_fol: list[dict[str, Any]] = []
    for f in fol_out + placed + town_trees + bananas + brush_strips:
        ast, fx, fz = str(f.get("asset") or ""), float(f["pos"][0]), float(f["pos"][2])
        if ast.startswith("shrub_") and (any(_dist_to_poly_xz(fx, fz, fp) < 5.5 for _, fp in all_lot_polys) or any(_dist_to_poly_xz(fx, fz, up) < 1.5 for up in all_urb_polys)):
            continue
        if ast.startswith("tree_") and any(_dist_to_poly_xz(fx, fz, fp) < 1.6 for is_ft, fp in all_lot_polys if is_ft):
            continue
        if ast in groves or ast in ("shrub_vn_rubber_understory_strip", "foliage_vn_banana_clump") or (f in town_trees) or not any(obb_overlap_sat(obb_corners_xz(fx, fz, 1.2, 1.2, 0.0), bo, pad=1.6 if ast.startswith("shrub_") else 2.6) for bo in all_block_obbs):
            al = abs(float(f.get("lateral_m", 0.0)))
            f["belt"] = max(2, int(f.get("belt", 2))) if (ast in groves or ast == "shrub_vn_rubber_understory_strip") else ((1 if al <= 21.0 else 2) if ast == "tree_vn_orchard_durian_rambutan" else (1 if al <= 34.0 else 2))
            f["km_tag"] = "km01"; out_fol.append(f)
    return out_fol


def build_s04_durian_stalls(cor: CorridorFrame, dem_y_fn: Any) -> tuple[list[dict[str, Any]], list[list[tuple[float, float]]]]:
    """Build 4 roadside durian/rambutan fruit stalls along Vuon Trai Cay Tan Phu with exact OBBs."""
    stalls, stall_obbs = [], []
    for sv, lv, face_sgn in DURIAN_STALL_SLOTS:
        wx, wz = cor.xz(sv, lv); yw = round(wrap_pi(cor.yaw_at(sv) + face_sgn * math.pi * 0.5), 4)
        stalls.append({"asset": "prop_vn_durian_fruit_stall", "asset_type": "prop_vn_durian_fruit_stall", "pos": [r2(wx), r2(float(dem_y_fn(wx, wz))), r2(wz)], "yaw_rad": yw, "s_m": sv, "lateral_m": lv, "belt": 1, "km_tag": "km01"})
        stall_obbs.append(obb_corners_xz(wx, wz, 6.8, 4.6, yw))
    return stalls, stall_obbs


def build_s04_props_wires_fences(cor: CorridorFrame, road_idx: RoadClearanceIndex, bldg_obbs: list[list[tuple[float, float]]], stall_props: list[dict[str, Any]], stall_obbs: list[list[tuple[float, float]]], buildings: list[dict[str, Any]], net: dict[str, Any], rev62_props: list[dict[str, Any]], all_lot_records: list[tuple[bool, float | None, list[tuple[float, float]]]], dem_y_fn: Any, rng: random.Random) -> tuple[list[dict[str, Any]], list[dict[str, Any]], list[dict[str, Any]], list[tuple[float, float]], list[tuple[float, float]]]:
    """Build QCVN BEFORE lights, Left MV poles, CORRECTED Right lamps, VN signboards, cafe/awnings, B40 & grounded vehicles."""
    props, wires, prop_obbs, pole_block_obbs = list(stall_props) + list(rev62_props), [], list(stall_obbs), list(bldg_obbs) + list(stall_obbs)
    pole_lamp_tl_pts: list[tuple[float, float]] = []

    for sv, stp, adir, lgrp, lv, sgn in ((18540.5, 18542.0, "nb", "tanphu_talai_nb", 8.6, 1.0), (18569.5, 18568.0, "sb", "tanphu_talai_sb", -8.6, -1.0)):
        px, py, pz, fx, fz, rx, rz = cor.frame_at(sv)
        tl = make_qcvn_traffic_light([px + rx * lv, py, pz + rz * lv], (sgn * fx, sgn * fz), sv, ic.S_TALAI_JCT_M, stp, adir, lgrp, lv, 0.0)
        tl["km_tag"] = "km01"; props.append(tl); pole_lamp_tl_pts.append((px + rx * lv, pz + rz * lv))

    # Wave 2B Fix #1: Right-side prop_vn_lamp_single_curved extends local -X -> yaw = cor.yaw_at(sv) (arm over road!)
    lamp_pts: list[tuple[float, float]] = []
    for sv in range(17545, 19090, 48):
        if (18480 <= sv <= 18510) or (18526 <= sv <= 18584) or (18864 <= sv <= 18906) or (19055 <= sv <= 19105): continue
        lat_r = ic.W_QL20 * 0.5 + 2.4; px, pz = cor.xz(float(sv), lat_r)
        if road_idx.min_clearance(px, pz) >= 1.4 and not any(obb_overlap_sat(obb_corners_xz(px, pz, 1.0, 1.0, 0.0), b, pad=0.45) for b in pole_block_obbs):
            props.append({"asset": "prop_vn_lamp_single_curved", "asset_type": "prop_vn_lamp_single_curved", "pos": [r2(px), r2(float(dem_y_fn(px, pz))), r2(pz)], "yaw_rad": round(wrap_pi(cor.yaw_at(float(sv))), 4), "s_m": float(sv), "lateral_m": r2(lat_r), "km_tag": "km01"})
            lamp_pts.append((px, pz)); pole_lamp_tl_pts.append((px, pz))

    pole_ex = [(18198.0, 18372.0, -45.0, 45.0), (18482.0, 18584.0, -45.0, 45.0), (18746.0, 18784.0, -45.0, 45.0)]
    for s0, s1, lat_p in ((17535.0, 18195.0, 9.2), (18374.0, 18480.0, 9.4), (18586.0, 18744.0, 9.2), (18786.0, 19085.0, 9.2)):
        sp, sw = build_synced_pole_wire_run(cor, road_idx, pole_block_obbs, s_range=(s0, s1), side=-1, lat_fn=lat_p, step_m=44.0, exclusions=pole_ex, existing_lamps=lamp_pts, min_road_gap=1.4, min_lamp_gap=2.2, bldg_pad=1.0, span_bldg_pad=0.55, max_span_m=66.0, sag_m=0.70, dem_y_fn=dem_y_fn, km_tag="km01")
        props.extend(sp); wires.extend(sw); pole_lamp_tl_pts.extend((float(p["pos"][0]), float(p["pos"][2])) for p in sp)

    clutter = scatter_vn_street_clutter(cor, road_idx, buildings, rng, s_range=(18165.0, 18935.0), interact_zones=net["interact_zones"], placed_obbs=list(pole_block_obbs), asset_footprints=ASSET_FOOTPRINTS, include_rooftop=False, max_sidewalk=40, max_rooftop=0, min_road_gap=1.8, min_interact_gap=18.0, dem_y_fn=dem_y_fn)
    for cl in clutter: cl["km_tag"] = "km01"
    props.extend(clutter)

    roof_cands = [b for b in buildings if str(b.get("asset") or "") in FLAT_ROOFTOP_SLABS and 18165.0 <= float(b.get("s_m", 0.0)) <= 18935.0 and 14.0 <= abs(float(b.get("lateral_m", 0.0))) <= 48.0]
    rng.shuffle(roof_cands)
    for b in roof_cands[:10]:
        bx, by, bz = (float(v) for v in b["pos"]); sc_raw, yw_b = b.get("scale", (1.0, 1.0, 1.0)), float(b.get("yaw_rad", 0.0))
        sx, sy, sz = float(sc_raw[0]), float(sc_raw[1]), float(sc_raw[2]); lx, roof_y, lz = FLAT_ROOFTOP_SLABS[str(b["asset"])]; c_y, s_y = math.cos(yw_b), math.sin(yw_b); sc_r = round(rng.uniform(0.92, 1.06), 2)
        props.append({"asset": "prop_vn_rooftop_tank_ac_cluster", "asset_type": "prop_vn_rooftop_tank_ac_cluster", "pos": [r2(bx + c_y * (lx * sx) + s_y * (lz * sz)), r2(by + roof_y * sy - 0.06), r2(bz - s_y * (lx * sx) + c_y * (lz * sz))], "yaw_rad": round(wrap_pi(yw_b + rng.choice((0.0, math.pi * 0.5, math.pi))), 4), "s_m": r2(float(b["s_m"])), "lateral_m": r2(float(b["lateral_m"])), "belt": 1, "scale": [sc_r, sc_r, sc_r], "km_tag": "km01"})

    veh_pts: list[tuple[float, float]] = []
    def _place_veh(asset: str, sv: float, lat_v: float, dyaw: float = 0.0, tint: list[float] | None = None) -> None:
        wx, wz = cor.xz(sv, lat_v); yw, (bw, bd) = round(wrap_pi(cor.yaw_at(sv) + dyaw), 4), ASSET_FOOTPRINTS.get(asset, (2.2, 5.2))
        if not road_idx.obb_clear(wx, wz, bw, bd, yw, min_gap_m=1.2): return
        obb = obb_corners_xz(wx, wz, bw, bd, yw)
        if any(obb_overlap_sat(obb, prev, pad=0.55) for prev in bldg_obbs + prop_obbs): return
        prop_obbs.append(obb); veh_pts.append((wx, wz))
        ent: dict[str, Any] = {"asset": asset, "asset_type": asset, "pos": [r2(wx), r2(_expected_surface_y(wx, wz, all_lot_records, dem_y_fn)), r2(wz)], "yaw_rad": yw, "s_m": r2(sv), "lateral_m": r2(lat_v), "belt": 1, "km_tag": "km01"}
        if tint is not None: ent["tint_rgb"] = tint
        props.append(ent)

    for mode, sv, lv, dyw in (("bike", 17652.0, 10.6, -math.pi * 0.5), ("suv", 17669.5, 9.8, 0.0), ("bike", 17787.0, -11.4, math.pi * 0.5), ("car", 17955.5, 9.8, 0.0), ("bike", 18093.5, -11.4, math.pi * 0.5), ("coach", 18244.0, -28.0, 0.0), ("coach", 18328.0, -28.0, math.pi), ("car", 18268.0, -11.4, 0.0), ("bike", 18284.0, -11.2, math.pi * 0.5), ("car", 18304.0, -11.4, math.pi), ("bike", 18400.0, -16.2, math.pi * 0.5), ("bike", 18412.0, -16.2, math.pi * 0.5), ("bike", 18432.0, -16.2, math.pi * 0.5), ("car", 18404.0, -11.4, 0.0), ("car", 18426.0, -11.4, math.pi), ("box", 18442.0, -12.0, 0.0), ("car", 18224.0, 10.2, 0.0), ("bike", 18276.0, 10.4, -math.pi * 0.5), ("box", 18332.0, 10.4, 0.0), ("car", 18410.0, 10.4, math.pi), ("bike", 18468.0, 10.2, -math.pi * 0.5), ("car", 18625.0, 10.2, 0.0), ("bike", 18665.0, -10.4, math.pi * 0.5), ("flatbed", 18712.0, 10.6, 0.0), ("car", 18824.0, -10.4, math.pi), ("bike", 18845.0, 10.4, -math.pi * 0.5), ("bike", 18192.0, 10.4, -math.pi * 0.5), ("bike", 18642.0, -10.4, math.pi * 0.5), ("bike", 18758.0, 10.4, -math.pi * 0.5), ("bike", 18898.0, -10.4, math.pi * 0.5)):
        ast, tnt = (pick_parked_car_type_and_tint(rng, suv_ratio=0.45) if mode == "car" else ("prop_vn_parking_suv_pickup", [0.82, 0.78, 0.68]) if mode == "suv" else ("prop_vn_parked_box_truck", list(rng.choice(VN_TRUCK_TINTS))) if mode == "box" else ("prop_vn_parked_flatbed_truck", list(rng.choice(VN_TRUCK_TINTS))) if mode == "flatbed" else ("prop_vn_parked_coach", list(rng.choice(VN_COACH_TINTS))) if mode == "coach" else ("prop_vn_motorbike_row", None))
        _place_veh(ast, sv, lv, dyw, tnt)

    # Wave 2B: Lively VN curbside signboards (~16), sidewalk cafe sets & awnings (~18) & rustic orchard B40 fences (~24)!
    def _try_curb_prop(ast_p: str, sv_p: float, lv_p: float, yaw_p: float, bw: float, bd: float, min_rd: float = 1.6, min_pl: float = 1.8) -> bool:
        px, pz = cor.xz(sv_p, lv_p)
        if not road_idx.obb_clear(px, pz, bw, bd, yaw_p, min_gap_m=min_rd) or any(math.hypot(px - ux, pz - uz) < min_pl for ux, uz in pole_lamp_tl_pts):
            return False
        obb = obb_corners_xz(px, pz, bw, bd, yaw_p)
        if any(obb_overlap_sat(obb, prev, pad=0.45) for prev in bldg_obbs + prop_obbs):
            return False
        prop_obbs.append(obb)
        props.append({"asset": ast_p, "asset_type": ast_p, "pos": [r2(px), r2(_expected_surface_y(px, pz, all_lot_records, dem_y_fn) - 0.02), r2(pz)], "yaw_rad": round(wrap_pi(yaw_p), 4), "s_m": r2(sv_p), "lateral_m": r2(lv_p), "belt": 1, "km_tag": "km01"})
        return True

    sign_cnt = 0
    for side in (-1.0, 1.0):
        for sv_s in range(18184 if side > 0 else 18218, 18932, 46):
            if sign_cnt >= 18 or (18520 <= sv_s <= 18592) or (side < 0 and (18204 <= sv_s <= 18460 or 18744 <= sv_s <= 18786)) or (side > 0 and 18864 <= sv_s <= 18906):
                continue
            for ds_s in (0.0, 7.0, -7.0):
                if _try_curb_prop("prop_vn_shop_signboard_cluster", float(sv_s) + ds_s, side * 10.4, cor.yaw_at(float(sv_s) + ds_s) + (0.20 if side > 0 else -0.20), 3.1, 1.3, 1.6, 1.8):
                    sign_cnt += 1; break
        for ci, sv_c in enumerate(range(18198 if side > 0 else 18478, 18920, 68)):
            if (18518 <= sv_c <= 18594) or (side < 0 and (18202 <= sv_c <= 18462 or 18744 <= sv_c <= 18786)) or (side > 0 and 18864 <= sv_c <= 18906):
                continue
            ast_c = ("prop_vn_sidewalk_cafe_set", "prop_vn_sidewalk_awning_stall", "prop_vn_sidewalk_clutter_pots")[ci % 3]
            _try_curb_prop(ast_c, float(sv_c), side * 11.2, cor.yaw_at(float(sv_c)) - side * math.pi * 0.5, 2.6, 2.0, 1.6, 1.8)

    b40_cnt = 0
    for side in (-1.0, 1.0):
        for s_run0, segs in ((17546.0, 3), (17696.0, 3), (17836.0, 3), (17912.0, 2), (17996.0, 3), (18960.0, 2), (19016.0, 2)):
            for k_seg in range(segs):
                sv_f = s_run0 + k_seg * 8.15 + (14.0 if side < 0 else 0.0)
                if sv_f > 19075.0 or (18135.0 <= sv_f <= 18945.0): continue
                if any((side * lv_st > 0.0) and (b_s0 - 6.0 <= sv_f <= b_s1 + 6.0) for (_, lv_st, _), (b_s0, b_s1, _, _) in zip(DURIAN_STALL_SLOTS, DURIAN_LAYBY_BOUNDS)):
                    continue
                if _try_curb_prop("prop_vn_orchard_b40_fence", sv_f, side * 10.6, cor.yaw_at(sv_f) - side * math.pi * 0.5, 8.0, 0.5, 2.2, 1.4):
                    b40_cnt += 1

    for ast, sv, lv, dyw in (("prop_vn_sign_urban_zone", 18145.0, 8.8, 0.0), ("prop_vn_sign_pedestrian_vn", 18392.0, 8.8, 0.0), ("prop_vn_sign_pedestrian_vn", 18522.0, 8.8, 0.0), ("prop_vn_bus_stop_shelter", 18376.0, 10.4, -math.pi * 0.5), ("prop_vn_bus_stop_shelter", 18708.0, -10.4, math.pi * 0.5), ("prop_vn_telecom_tower_lattice", 18110.0, 56.0, 0.0)):
        px, pz = cor.xz(sv, lv)
        if road_idx.min_clearance(px, pz) >= 1.3 and not any(obb_overlap_sat(obb_corners_xz(px, pz, 2.4, 2.0, cor.yaw_at(sv) + dyw), b, pad=0.3) for b in pole_block_obbs):
            props.append({"asset": ast, "asset_type": ast, "pos": [r2(px), r2(float(dem_y_fn(px, pz))), r2(pz)], "yaw_rad": round(wrap_pi(cor.yaw_at(sv) + dyw), 4), "s_m": sv, "lateral_m": lv, "km_tag": "km01"})

    yaw_end = round(cor.yaw_at(ic.S_END_M), 4)
    for lat_b in (-4.5, 0.0, 4.5):
        bx, bz = cor.xz(ic.S_END_M + 4.5, lat_b)
        props.append({"asset": "prop_vn_roadwork_barrier", "asset_type": "prop_vn_roadwork_barrier", "stub_edge_id": "ml_ql20_s04_tanphu_north", "pos": [r2(bx), r2(ic.Y_END), r2(bz)], "yaw_rad": yaw_end, "s_m": ic.S_END_M + 4.5, "lateral_m": lat_b, "km_tag": "km01"})
    for end_pt, (ux, uz) in net["stub_ends"]:
        rx_b, rz_b, byw = -uz, ux, round(math.atan2(-ux, -uz), 4)
        for off in (-2.0, 2.0):
            props.append({"asset": "prop_vn_roadwork_barrier", "asset_type": "prop_vn_roadwork_barrier", "pos": [r2(end_pt[0] + ux * 2.2 + rx_b * off), r2(end_pt[1]), r2(end_pt[2] + uz * 2.2 + rz_b * off)], "yaw_rad": byw, "s_m": ic.S_TALAI_JCT_M, "lateral_m": 0.0, "km_tag": "km01"})

    fences = [
        {"id": "fence_s04_orch_w_1", "kind": "residential_wall", "height_m": 1.6, "collidable": False, "points_xz": [list(map(r2, cor.xz(sv, -16.8))) for sv in (17555.0, 17595.0)], "km_tag": "km01"},
        {"id": "fence_s04_orch_e_1", "kind": "residential_wall", "height_m": 1.6, "collidable": False, "points_xz": [list(map(r2, cor.xz(sv, 16.8))) for sv in (17592.0, 17628.0)], "km_tag": "km01"},
        {"id": "fence_s04_bus_yard_w", "kind": "industrial_wall", "height_m": 2.0, "collidable": False, "points_xz": [list(map(r2, cor.xz(sv, -33.2))) for sv in (18220.0, 18352.0)], "km_tag": "km01"},
    ]
    return props, wires, fences, pole_lamp_tl_pts, veh_pts


def build_s04_surfaces_and_horizons(
    cor: CorridorFrame, surf_km01: dict[str, Any], road_idx: RoadClearanceIndex, rev62_lu: list[dict[str, Any]],
) -> tuple[list[dict[str, Any]], list[dict[str, Any]], list[dict[str, Any]], list[dict[str, Any]]]:
    """Curate flat Ben Xe & Cho Tan Phu aprons, town forecourts, basalt soil/orchard landuse & >=720 m horizons."""
    _rect = lambda s0, s1, l0, l1: [list(map(r2, cor.xz(sv, lv))) for sv, lv in ((s0, l0), (s1, l0), (s1, l1), (s0, l1))]
    paved_lots: list[dict[str, Any]] = [
        {"id": "lot_s04_tanphu_bus_apron", "kind": "yard_concrete", "flat_terrace": True, "skirt_m": 1.8, "y": r2(ic.Y_BUS_BAY - 0.04), "points_xz": _rect(18215.0, 18358.0, -33.8, -6.7), "km_tag": "km01"},
        {"id": "lot_s04_tanphu_market_plaza", "kind": "yard_concrete", "flat_terrace": True, "skirt_m": 1.8, "y": r2(ic.Y_MARKET - 0.04), "points_xz": _rect(18392.0, 18452.0, -39.5, -6.8), "km_tag": "km01"},
    ] + [{"id": f"lot_s04_durian_layby_{si:02d}", "kind": "concrete_forecourt", "flat_terrace": False, "points_xz": _ribbon(cor, s0, s1, l0, l1, step=5.0), "km_tag": "km01"} for si, (s0, s1, l0, l1) in enumerate(DURIAN_LAYBY_BOUNDS)]

    for idx, raw_lot in enumerate(surf_km01.get("paved_lots") or []):
        pts_raw = raw_lot.get("points_xz") or raw_lot.get("polygon_xz") or []
        if len(pts_raw) < 3:
            continue
        pts_w = [cor.map_geo_xz(float(p[0]), float(p[1])) for p in pts_raw]
        cx, cz = sum(p[0] for p in pts_w) / len(pts_w), sum(p[1] for p in pts_w) / len(pts_w)
        sm, lm = cor.to_slat(cx, cz)
        if not (18170.0 <= sm <= 18930.0) or abs(lm) < 11.0 or abs(lm) > 68.0 or road_idx.min_clearance(cx, cz) < 2.2 or (18205.0 <= sm <= 18460.0 and lm < -5.0) or (18525.0 <= sm <= 18585.0 and abs(lm) < 32.0):
            continue
        paved_lots.append({"id": f"lot_s04_tp_{idx:03d}", "kind": str(raw_lot.get("kind") or "concrete_forecourt"), "flat_terrace": False, "points_xz": [[r2(px), r2(pz)] for px, pz in pts_w], "km_tag": "km01"})
        if len(paved_lots) >= 22:
            break

    landuse_zones = [
        {"id": lid, "kind": grp, "group": grp, "polygon_xz": _ribbon(cor, s0, s1, l0, l1, step=20.0), "km_tag": "km01"}
        for lid, grp, s0, s1, l0, l1 in (
            ("lu_s04_orch_lush_w", "green", 17520.0, 18160.0, -320.0, -7.8), ("lu_s04_orch_lush_e", "green", 17520.0, 18160.0, 7.8, 320.0),
            ("lu_s04_orch_meadow_w", "dry_meadow", 17620.0, 17820.0, -24.0, -9.0), ("lu_s04_orch_meadow_e", "dry_meadow", 17880.0, 18060.0, 9.0, 24.0),
            ("lu_s04_tanphu_town_w", "urban", 18160.0, 18950.0, -110.0, -6.4), ("lu_s04_tanphu_town_e", "urban", 18160.0, 18950.0, 6.4, 110.0),
            ("lu_s04_tanphu_orch_back_w", "green", 18160.0, 18950.0, -320.0, -110.0), ("lu_s04_tanphu_orch_back_e", "green", 18160.0, 18950.0, 110.0, 320.0),
            ("lu_s04_north_hills_w", "green", 18950.0, 19280.0, -320.0, -7.8), ("lu_s04_north_hills_e", "green", 18950.0, 19280.0, 7.8, 320.0),
        )
    ] + list(rev62_lu)
    terrain_zones = [{"id": f"tz_s04_{i:03d}", "kind": str(tz.get("kind") or "orchard"), "km_tag": "km01", "points_xz": [[r2(p[0]), r2(p[1])] for p in (cor.map_geo_xz(float(q[0]), float(q[1])) for q in (tz.get("points_xz") or tz.get("polygon_xz") or []))]} for i, tz in enumerate((surf_km01.get("terrain_zones") or [])[:18]) if len(tz.get("points_xz") or tz.get("polygon_xz") or []) >= 3]
    horizons = [
        {"id": "horizon_seg04_km01_west", "band": "forest", "y_base": 54.0, "height_m": 134.0, "tile_m": 260.0, "haze_factor": 0.72, "points_xz": [list(map(r2, cor.xz(float(sv), -740.0))) for sv in range(17560, 19861, 230)]},
        {"id": "horizon_seg04_km01_east", "band": "forest", "y_base": 54.0, "height_m": 134.0, "tile_m": 260.0, "haze_factor": 0.72, "points_xz": [list(map(r2, cor.xz(float(sv), 740.0))) for sv in range(17560, 19861, 230)]},
        {"id": "horizon_seg04_km01_north", "band": "forest", "y_base": 60.0, "height_m": 144.0, "tile_m": 260.0, "haze_factor": 0.74, "points_xz": [list(map(r2, cor.xz(19860.0, float(lv)))) for lv in range(-740, 741, 246)]},
    ]
    return paved_lots, landuse_zones, terrain_zones, horizons


def build_survey_evidence_s04(dem_hf: dict[str, Any]) -> dict[str, Any]:
    sv_raw = json.load(open(SV_EV_PATH, "r", encoding="utf-8"))
    sat_refs = ["seg_04_km01_esri_z18.jpg", "metric_seg_04_km01.png", "surface_seg_04_km01.png"]
    return {"km01": build_km_survey_evidence(blueprint_path=BLUEPRINT_REL, streetview_dir=sv_raw["streetview_dir"], samples_spec=sv_raw["streetview_sha256_samples"], satellite_refs=sat_refs, sat_dir=SAT_DIR, geo_scouting_ref="_staging/geo/seg_04_tanphu_madagui_km01_real_geo.json", counts=sv_raw, vertical_profile_lock={"max_join_dy_m": 0.0, "connector_in_y_locked": True, "connector_in_y_m": ic.Y_START, "orchard_crest_y_m": ic.Y_ORCHARD_CREST, "tanphu_bus_bay_y_m": ic.Y_BUS_BAY, "tanphu_market_y_m": ic.Y_MARKET, "talai_jct_y_m": ic.Y_TALAI_JCT, "connector_out_y_m": ic.Y_END, "streetview_slope_verified": True}, dem_source={"provider": "AWS Mapzen/Copernicus Terrarium 30m DEM (Street-View Vertical Lock)", "elev_min_m": float(dem_hf["elev_min_m"]), "elev_max_m": float(dem_hf["elev_max_m"])}, staging_archived=False, repo_root=REPO_ROOT)}


def sync_manifests_s04(cor: CorridorFrame, net: dict[str, Any]) -> dict[str, Any]:
    """Update route manifests for standalone Km 01, or preserve Km 02+ 20.76 km / 13-zone manifest if already present."""
    cur_m = json.load(open(ROUTE_MANIFEST_PATH, "r", encoding="utf-8"))
    if "madagui" in (cur_m.get("zones") or {}):
        return {"distance_km": cur_m.get("distance_km", cur_m.get("length_km", 20.76)), "sectors_count": len(cur_m.get("sectors") or []), "selectable_zones": [z for z, v in (cur_m.get("zones") or {}).items() if v.get("selectable")], "pois_count": len(cur_m.get("pois") or [])}
    bx_x, bx_z = cor.xz(ic.S_BUS_BAY_M, ic.LAT_BUS_LANE); mk_x, mk_z = cor.xz(ic.S_MARKET_M, ic.LAT_MARKET_HERO)
    tl_x, tl_z = cor.xz(ic.S_TALAI_JCT_M, 0.0); ta_x, ta_z = cor.xz(19090.0, 0.0)
    zones_update = {
        "vuon_trai_cay_tan_phu": {"label_vi": "Vườn Trái Cây Tân Phú", "label_en": "Tan Phu Fruit Orchards", "sector_id": ic.SECTOR_ID, "s_m": 17840.0, "s_start": 17520.0, "s_end": ic.S_ORCHARD_END, "lateral_offset_m": 3.2, "speed_limit_kmh": 60, "selectable": False},
        "tt_tan_phu": {"label_vi": "TT. Tân Phú - Ngã Ba Cát Tiên", "label_en": "Tan Phu Town - Cat Tien Jct", "sector_id": ic.SECTOR_ID, "s_m": ic.S_SPAWN_TANPHU_M, "s_start": ic.S_ORCHARD_END, "s_end": ic.S_TOWN_END, "lateral_offset_m": 3.2, "speed_limit_kmh": 50, "selectable": True},
        "nga_ba_ta_lai": {"label_vi": "Ngã Ba Tà Lài - ĐT.774B", "label_en": "Ta Lai Junction - DT.774B", "sector_id": ic.SECTOR_ID, "s_m": ic.S_TALAI_JCT_M, "s_start": ic.S_TOWN_END, "s_end": ic.S_JCT_END, "lateral_offset_m": 3.2, "speed_limit_kmh": 50, "selectable": False},
        "ql20_tan_phu_north": {"label_vi": "QL.20 - TT. Tân Phú Bắc", "label_en": "QL.20 - Tan Phu North", "sector_id": ic.SECTOR_ID, "s_m": 18880.0, "s_start": ic.S_JCT_END, "s_end": ic.S_END_M, "lateral_offset_m": 3.2, "speed_limit_kmh": 60, "selectable": False},
    }
    pois_add = [
        {"id": "poi_ben_xe_tan_phu", "kind": "terminal", "label_vi": "Bến Xe Tân Phú (QL.20)", "label_en": "Tan Phu Bus Station (QL.20)", "s_m": ic.S_BUS_BAY_M, "x": r2(bx_x), "z": r2(bx_z), "zone_id": "tt_tan_phu"},
        {"id": "poi_cho_tan_phu", "kind": "landmark", "label_vi": "Nhà Lồng Chợ Tân Phú", "label_en": "Tan Phu Market Hall", "s_m": ic.S_MARKET_M, "x": r2(mk_x), "z": r2(mk_z), "zone_id": "tt_tan_phu"},
        {"id": "poi_nga_ba_ta_lai", "kind": "pass", "label_vi": "Ngã Ba Tà Lài - VQG Cát Tiên", "label_en": "Ta Lai Jct - Cat Tien National Park", "s_m": ic.S_TALAI_JCT_M, "x": r2(tl_x), "z": r2(tl_z), "zone_id": "nga_ba_ta_lai"},
        {"id": "poi_seg04_km01_turnaround", "kind": "terminal", "label_vi": "QL.20 Tân Phú Bắc (Quay Đầu Km 19.10)", "label_en": "QL.20 Tan Phu North (Km 19.10 Turnaround)", "s_m": 19090.0, "x": r2(ta_x), "z": r2(ta_z), "zone_id": "ql20_tan_phu_north"},
    ]
    cps_add = [{"x": r2(cor.xz(float(sv), 0.0)[0]), "y": r2(ic.y_ground(float(sv))), "z": r2(cor.xz(float(sv), 0.0)[1]), "width_m": ic.W_QL20, "bank_deg": 0.0, "zone": "vuon_trai_cay_tan_phu" if sv < ic.S_ORCHARD_END else ("tt_tan_phu" if sv < ic.S_TOWN_END else ("nga_ba_ta_lai" if sv < ic.S_JCT_END else "ql20_tan_phu_north"))} for sv in range(17540, 19101, 20)]
    sector_entry = {"id": ic.SECTOR_ID, "index": 4, "s_start_m": ic.S_START_M, "s_end_m": ic.S_END_M, "data_path": f"res://data/routes/rt01_saigon_dalat/sectors/{ic.SECTOR_ID}.json", "json_path": f"res://data/routes/rt01_saigon_dalat/sectors/{ic.SECTOR_ID}.json", "baked_path": f"res://assets/routes_baked/rt01_saigon_dalat/{ic.SECTOR_ID}.scn", "connector_in": net["connector_in"], "connector_out": net["connector_out"]}
    res = sync_route_manifests(ROUTE_MANIFEST_PATH, CATALOG_MANIFEST_PATH, sector_entry, DISPLAY_NAME_VI, ic.S_END_M, zones_update=zones_update, pois_replace_ids=("poi_seg03_km03_turnaround", "poi_seg04_km01_turnaround"), pois_add=pois_add, control_points_replace_zones=("vuon_trai_cay_tan_phu", "tt_tan_phu", "nga_ba_ta_lai", "ql20_tan_phu_north"), control_points_add=cps_add, expected_selectable_zones=SELECTABLE_ZONES_12)
    for mp in (ROUTE_MANIFEST_PATH, CATALOG_MANIFEST_PATH):
        doc = json.load(open(mp, "r", encoding="utf-8")); doc["display_name_en"] = DISPLAY_NAME_EN; _atomic_write_json(mp, doc)
    return res


def main() -> int:
    geo_km01, surf_km01, rng = json.load(open(GEO_PATH, "r", encoding="utf-8")), json.load(open(SURF_PATH, "r", encoding="utf-8")), random.Random(20260221)
    cor, meta = ic.build_s04_corridor(geo_km01); net = ic.build_s04_network(cor, meta)
    road_idx, drivable_idx = RoadClearanceIndex(net["edges"], net["scenic_roads"], net["junction_aprons"]), RoadClearanceIndex(net["edges"], [], [])
    bbox_xz, dem_hf, dem_y_fn = ic.make_s04_dem_heightfield(cor)

    heroes, hero_obbs = ic.build_s04_heroes(cor, net)
    stall_props, stall_obbs = build_s04_durian_stalls(cor, dem_y_fn)
    buildings, rev62_fol, rev62_props, rev62_lu, bldg_obbs = build_s04_buildings(cor, geo_km01, road_idx, drivable_idx, hero_obbs, stall_obbs, net, dem_y_fn, rng)
    paved_lots, landuse_zones, terrain_zones, horizons = build_s04_surfaces_and_horizons(cor, surf_km01, road_idx, rev62_lu)
    all_lot_records = [(lt.get("flat_terrace") is True, float(lt["y"]) if lt.get("y") is not None else None, [(float(p[0]), float(p[-1])) for p in (lt.get("points_xz") or ())]) for lt in paved_lots if len(lt.get("points_xz") or ()) >= 3]
    urb_polys = [[(float(p[0]), float(p[-1])) for p in lu["polygon_xz"]] for lu in landuse_zones if str(lu.get("group") or lu.get("kind") or "") in ("urban", "industrial")]
    props, wires, fences, pole_lamp_tl_pts, veh_pts = build_s04_props_wires_fences(cor, road_idx, bldg_obbs, stall_props, stall_obbs, buildings, net, rev62_props, all_lot_records, dem_y_fn, rng)
    foliage = build_s04_foliage(cor, road_idx, bldg_obbs, stall_obbs, rev62_fol, all_lot_records, urb_polys, pole_lamp_tl_pts, veh_pts, dem_y_fn, rng)

    # QA-V0221-P1-01/P1-02 + Wave 2B grounding & urban-shrub mechanical guards
    veh_props = [p for p in props if any(k in str(p.get("asset") or "") for k in ("motorbike_row", "parking_car", "parking_suv", "parked_"))]
    for vp in veh_props:
        vx, vy, vz = (float(c) for c in vp["pos"])
        assert abs(vy - _expected_surface_y(vx, vz, all_lot_records, dem_y_fn)) <= 0.03, f"Km 01 vehicle {vp['asset']} s={vp.get('s_m')} grounding > 0.03m!"
    foliage = [f for f in foliage if not (str(f.get("asset") or "").startswith("shrub_") and any(math.hypot(float(f["pos"][0]) - float(v["pos"][0]), float(f["pos"][2]) - float(v["pos"][2])) < 5.8 for v in veh_props))]
    shrub_pts = [(float(f["pos"][0]), float(f["pos"][2])) for f in foliage if str(f.get("asset") or "").startswith("shrub_")]
    assert not (shrub_pts and veh_props) or min(math.hypot(sx - float(v["pos"][0]), sz - float(v["pos"][2])) for sx, sz in shrub_pts for v in veh_props) >= 5.0, "QA-V0221-P1-01: shrub < 5.0 m from parked vehicle!"
    layby_polys = [[(float(p[0]), float(p[-1])) for p in lt["points_xz"]] for lt in paved_lots if str(lt.get("id") or "").startswith("lot_s04_durian_layby_")]
    for v in veh_props:
        if float(v.get("s_m", 0.0)) < 18140.0:
            v_obb = obb_corners_xz(float(v["pos"][0]), float(v["pos"][2]), *ASSET_FOOTPRINTS.get(str(v["asset"]), (2.2, 5.5)), float(v["yaw_rad"]))
            assert any(all(point_in_polygon_xz(cx, cz, lp) and min(_dist_to_poly_xz(cx, cz, [lp[i], lp[(i + 1) % len(lp)]]) for i in range(len(lp))) >= 1.0 for cx, cz in v_obb) for lp in layby_polys), f"QA-V0221-P1-01: {v['asset']} s={v['s_m']} hangs off layby!"
    assert all(any(point_in_polygon_xz(*cor.xz(float(sv_u), lv_u), up) for up in urb_polys) for sv_u in range(18165, 18945, 10) for lv_u in (-7.2, -10.0, 7.2, 10.0)), "QA-V0221-P1-02 urban bow gap!"
    ta_aprons = [[(float(p[0]), float(p[2])) for p in ap["polygon_xyz"]] for ap in net["junction_aprons"] if "turnaround" in str(ap.get("id") or "")]
    assert all(_dist_to_poly_xz(float(p["pos"][0]), float(p["pos"][2]), tap) >= 4.0 for p in props if str(p.get("asset") or "") == "prop_vn_lamp_single_curved" for tap in ta_aprons), "SCEN-P2-01 lamp < 4.0 m from turnaround!"

    sector_payload: dict[str, Any] = {
        "sector_id": ic.SECTOR_ID, "route_id": "rt01_saigon_dalat", "format_version": 2, "seam_audit_version": 2,
        "stage": "stage_1_ql20_tanphu_km01", "index": 4, "s_start_m": ic.S_START_M, "s_end_m": ic.S_END_M,
        "total_length_m": ic.SEG_LEN_M, "water_y_m": ic.WATER_Y_M, "origin_gps": geo_km01["origin_gps"],
        "bbox_metric_xz": bbox_xz, "connector_in": net["connector_in"], "connector_out": net["connector_out"],
        "survey_evidence": build_survey_evidence_s04(dem_hf),
        "road_graph": {"nodes": net["nodes"], "edges": net["edges"], "sector_connectors": {"in": net["connector_in"], "out": net["connector_out"]}},
        "junction_aprons": net["junction_aprons"], "dem_heightfield": dem_hf, "river_polygons": [], "bridge_spans": [],
        "retaining_walls": [], "guardrail_spans": [], "hero_placements": heroes, "hero_pois": heroes,
        "buildings": buildings, "foliage": foliage, "verge_clutter": make_verge_clutter_config(density_scale=0.78, vis_range_m=92.0, max_instances=1350),
        "props": props, "interact_zones": net["interact_zones"], "median_planters": False, "median_breaks": net["median_breaks"],
        "crosswalks": net["crosswalks"], "overhead_wires": wires, "fences": fences,
        "road_details": {"lane_arrows": [], "stop_lines": [], "box_junctions": [], "bay_markings": [], "storm_grates": []},
        "city_blocks": [], "treeline_curtains": [], "landuse_zones": landuse_zones, "terrain_zones": terrain_zones,
        "paved_lots": paved_lots, "scenic_roads": net["scenic_roads"], "horizon_25d_ribbons": horizons, "far_ring_band": "forest",
    }

    audit_res = validate_sector_payload(sector_payload, road_idx=road_idx, corridor=cor, y_fn=ic.y_ground, max_step_m=0.015, min_turn_radius_m=21.5, min_foliage_sw_clearance_m=0.10, max_dem_poke_m=-0.02)
    max_grade, g_eid, g_s = _max_mainline_grade_pct(net["edges"])
    assert max_grade <= 2.5, f"Mainline 10m chord grade {max_grade}% > 2.5% at {g_eid} s={g_s}m!"
    req_s18 = {"tree_vn_orchard_durian_rambutan", "forest_vn_orchard_grove_3t", "prop_vn_durian_fruit_stall", "hero_tanphu_bus_station", "hero_tanphu_market_hall", "hero_tanphu_cattien_gantry"}
    used = {str(it.get("asset") or "") for k in ("hero_placements", "buildings", "foliage", "props") for it in sector_payload[k]}
    assert not (req_s18 - used), f"Missing Stage 18 asset(s): {sorted(req_s18 - used)}"
    assert not audit_text_neutrality_and_emoji(json.dumps(sector_payload, ensure_ascii=False)), "Neutrality/Emoji violation!"
    ml_pts = [(s[1], s[3]) for s in cor.samples[::4]]
    for h in horizons:
        min_hd = min(math.hypot(float(p[0]) - mx, float(p[1]) - mz) for p in h["points_xz"] for mx, mz in ml_pts)
        assert min_hd >= 680.0, f"Horizon {h['id']} too close to mainline: {min_hd:.1f}m < 680m!"
    bad_orch_belt = [f for f in foliage if (f.get("asset") == "forest_vn_orchard_grove_3t" and int(f.get("belt", 1)) < 2) or (f.get("asset") == "tree_vn_orchard_durian_rambutan" and abs(float(f.get("lateral_m", 0.0))) > 21.0 and int(f.get("belt", 1)) < 2)]
    assert not bad_orch_belt, f"Orchard belt-2 budget violation: {len(bad_orch_belt)} items"
    assert sum(1 for b in buildings if b.get("asset") == "kit_vn_midrise_cluster_6f") >= 4, "REV63_VERTICALITY requires >= 4 midrise clusters!"
    assert sum(1 for b in buildings if b.get("asset") == "kit_vn_granite_boulder_cluster") >= 4, "Expected >= 4 highland granite foothill clusters!"
    aabbs = v0215.load_catalog_true_aabbs()
    pw_s04 = v0218.audit_sector(sector_payload, aabbs)
    assert pw_s04["total_issues"] == 0, f"seg_04 pole/wire 7-check audit failed: {pw_s04}"

    text_out = json.dumps(sector_payload, ensure_ascii=False, separators=(",", ":")) + "\n"
    os.makedirs(os.path.dirname(SEG04_JSON_PATH), exist_ok=True)
    with open(SEG04_JSON_PATH, "w", encoding="utf-8", newline="\n") as f:
        f.write(text_out)

    audit_s03, pw_s03 = retire_seg03_km03_frontier(aabbs)
    man_res = sync_manifests_s04(cor, net)
    b1, b2, b3 = (sum(1 for b in buildings if int(b.get("belt", 1)) == k) for k in (1, 2, 3))
    veh_cnt = sum(1 for p in props if any(k in str(p.get("asset") or "") for k in ("motorbike_row", "parking_car", "parking_suv", "parked_")))
    _cnt = lambda lst, ast: sum(1 for it in lst if it.get("asset") == ast)
    c_out = net["connector_out"]; sx_sp, sy_sp, sz_sp, _, _, srx, srz = cor.frame_at(ic.S_SPAWN_TANPHU_M)
    print(f"[OK] Wrote {SEG04_JSON_PATH} ({len(text_out.encode('utf-8')) / 1024.0:.1f} KB, 1.58 km)\n"
          f"     connector_out n_ml_19100: pos={c_out['pos']} tan={c_out['tangent']} yaw={c_out['yaw_rad']} ({c_out['yaw_deg']}deg)\n"
          f"     tt_tan_phu spawn (s={ic.S_SPAWN_TANPHU_M}m, lat=+3.2m): pos={[r2(sx_sp + srx * 3.2), r2(sy_sp), r2(sz_sp + srz * 3.2)]} yaw={round(cor.yaw_at(ic.S_SPAWN_TANPHU_M), 4)}\n"
          f"     max_grade={max_grade:.2f}% ({g_eid} s={g_s}m) | nodes={len(net['nodes'])} edges={len(net['edges'])} aprons={len(net['junction_aprons'])} scenic={len(net['scenic_roads'])}\n"
          f"     Stage18: orchard_trees={_cnt(foliage,'tree_vn_orchard_durian_rambutan')} orchard_groves={_cnt(foliage,'forest_vn_orchard_grove_3t')} durian_stalls={_cnt(props,'prop_vn_durian_fruit_stall')} heroes={len(heroes)}\n"
          f"     Counts: bldg={len(buildings)} (B1={b1}/B2={b2}/B3={b3}, midrise6f={_cnt(buildings,'kit_vn_midrise_cluster_6f')}) fol={len(foliage)} props={len(props)} (veh={veh_cnt}, TL={audit_res['traffic_lights']})\n"
          f"     Poles/Wires seg_04: poles={pw_s04['poles']} wires={pw_s04['pole_wires']} issues={pw_s04['total_issues']} | seg_03 retire: poles={pw_s03['poles']} wires={pw_s03['pole_wires']} issues={pw_s03['total_issues']}\n"
          f"     seg_04 audit: overlaps={audit_res['overlap_count']} apron_issues={audit_res['apron_issue_count']} max_step={audit_res['max_step_m']:.4f}m dem_poke={audit_res['max_dem_poke']:+.3f}m unique_GLBs={audit_res['unique_assets']}\n"
          f"     seg_03 retire audit: overlaps={audit_s03['overlap_count']} apron_issues={audit_s03['apron_issue_count']} max_step={audit_s03['max_step_m']:.4f}m\n"
          f"     manifests: {man_res['distance_km']} km | sectors={man_res['sectors_count']} | selectable={len(man_res['selectable_zones'])} | pois={man_res['pois_count']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
