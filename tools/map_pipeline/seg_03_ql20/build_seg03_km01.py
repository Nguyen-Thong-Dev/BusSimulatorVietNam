#!/usr/bin/env python3
"""Stage D Builder — seg_03_ql20_langa Km 01 (s = 13,000.0 -> 14,380.0 m, total rt01 = 14.38 km)."""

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

import build_seg03_km01_corridor as ic
from corridor_kit.clearance import FacadeDiversityTracker, RoadClearanceIndex, obb_corners_xz, obb_overlap_sat, point_in_polygon_xz
from corridor_kit.geometry import CorridorFrame, build_dem_heightfield, clamp, make_natural_horizon_berm_fn, r2, smoothstep, wrap_pi
from corridor_kit.packaging import (
    _atomic_write_json, audit_text_neutrality_and_emoji, build_km_survey_evidence,
    load_sector_prefix_and_strip_frontier, sync_route_manifests, validate_sector_payload,
)
from corridor_kit.scenery import (
    BELT23_FOOTPRINTS, VN_TRUCK_TINTS, build_open_lot_horizon_breakers, build_synced_pole_wire_run, fill_belt1_contiguous_frontage,
    fill_belt23_sightlines, fill_belt25_verticality, make_qcvn_traffic_light, make_verge_clutter_config,
    pick_parked_car_type_and_tint, place_organic_foliage, place_real_footprints, scatter_vn_street_clutter,
)
from v024_seg01_seamless.junction_builder import sample_edge_3d

GEO_PATH = os.path.join(REPO_ROOT, "_staging", "geo", "seg_03_ql20_langa_km01_real_geo.json")
SURF_PATH = os.path.join(REPO_ROOT, "_staging", "geo", "seg_03_km01_surface_proposals.json")
SV_EV_PATH = os.path.join(REPO_ROOT, "_staging", "geo", "seg_03_km01_sv_evidence.json")
SAT_DIR = os.path.join(REPO_ROOT, "_staging", "geo", "satellite")
BLUEPRINT_REL = "docs/studio/blueprints/seg_03_km01_streetview_blueprint.md"

SEG02B_JSON_PATH = os.path.join(REPO_ROOT, "data", "routes", "rt01_saigon_dalat", "sectors", "seg_02b_tamhiep_daugiay.json")
SEG03_JSON_PATH = os.path.join(REPO_ROOT, "data", "routes", "rt01_saigon_dalat", "sectors", "seg_03_ql20_langa.json")
ROUTE_MANIFEST_PATH = os.path.join(REPO_ROOT, "data", "routes", "rt01_saigon_dalat", "route_manifest.json")
CATALOG_MANIFEST_PATH = os.path.join(REPO_ROOT, "data", "route_manifests", "rt01_saigon_dalat.json")

DISPLAY_NAME_S03_KM01 = "TP.HCM (BX Miền Đông Mới) - Biên Hòa - Dầu Giây - QL.20 Kiệm Tân"
SELECTABLE_ZONES_9 = ("bxmd_moi", "kcn_binh_an", "cau_song_dong_nai", "cau_vuot_vung_tau", "kcn_bien_hoa_seg02", "ham_chui_tam_hiep", "nga_tu_amata", "nga_tu_dau_giay", "pho_cho_kiem_tan")

ASSET_FOOTPRINTS: dict[str, tuple[float, float]] = {
    **BELT23_FOOTPRINTS,
    "hero_kiem_tan_market_hall": (22.0, 16.0), "hero_ql20_hammock_cafe_stall": (16.0, 10.0),
    "hero_kiem_tan_fuel_station": (18.0, 13.0), "hero_ql20_kiemtan_qcvn_gantry": (17.4, 2.4),
    "kit_vn_ql20_fruit_stall_canopy": (8.0, 4.8), "tree_vn_rubber_single": (3.2, 3.2),
    "forest_vn_rubber_row_3t": (16.6, 6.4), "shrub_vn_rubber_understory_strip": (7.6, 2.6),
    "kit_toe3_bon_nuoc_shophouse_3f": (8.0, 12.0),
    "kit_vn_bienhoa_terrace_3f_balcony": (8.5, 11.5), "kit_vn_bienhoa_shophouse_4f_cream": (8.5, 11.5),
    "kit_vn_bienhoa_shop_striped_awning": (8.0, 10.5), "kit_vn_bienhoa_commercial_2f_corner": (12.0, 12.0),
    "kit_vn_tanvan_shophouse_3f_glass": (8.0, 11.0), "kit_vn_tanvan_townhouse_2f_balcony": (8.0, 11.0),
    "kit_vn_house_2f_thai_roof": (9.5, 12.0), "kit_vn_house_3f_shutter": (8.5, 11.5),
    "kit_vn_corner_house_concrete": (11.0, 11.0), "kit_vn_corner_cafe": (10.5, 10.5),
    "kit_vn_shophouse_1f_tin": (8.5, 10.5), "kit_vn_eatery_com_binh_dan": (9.0, 10.5),
    "kit_vn_lube_parts_shop": (10.0, 11.0), "kit_vn_blue_tin_garage_shop": (12.0, 14.0),
    "kit_vn_alley_shophouse_row_a": (18.0, 10.5), "kit_vn_alley_shophouse_row_b": (18.0, 10.5),
    "kit_vn_port_office_2f_grey": (14.0, 11.0), "prop_vn_motorbike_row": (3.2, 2.2),
    "prop_vn_bus_stop_shelter": (4.8, 2.4),
}

POOLS_KIEMTAN: dict[str, tuple[str, ...]] = {
    "large": ("kit_vn_alley_shophouse_row_a", "kit_vn_alley_shophouse_row_b", "kit_vn_belt2_neighborhood_block", "kit_vn_blue_tin_garage_shop"),
    "medium": ("kit_vn_bienhoa_commercial_2f_corner", "kit_vn_corner_house_concrete", "kit_vn_corner_cafe", "kit_vn_lube_parts_shop", "kit_vn_house_2f_thai_roof"),
    "small": ("kit_vn_shophouse_1f_tin", "kit_vn_house_2f_thai_roof", "kit_vn_eatery_com_binh_dan", "kit_vn_bienhoa_shop_striped_awning", "kit_vn_tanvan_townhouse_2f_balcony", "kit_vn_bienhoa_terrace_3f_balcony", "kit_toe3_bon_nuoc_shophouse_3f", "kit_vn_house_3f_shutter", "kit_vn_bienhoa_shophouse_4f_cream"),
    "belt3": ("kit_vn_belt3_cluster_urban", "kit_vn_belt2_neighborhood_block"),
}

# GLB-verified flat concrete roof slabs ONLY (max-min < 0.03 m over 3x2 m footprint; excludes pitched/stepped roofs!)
FLAT_ROOFTOP_SLABS: dict[str, tuple[float, float, float]] = {
    "kit_toe3_bon_nuoc_shophouse_3f": (0.0, 10.84, 0.0), "kit_vn_bienhoa_commercial_2f_corner": (0.0, 8.15, 0.0),
    "kit_vn_bienhoa_terrace_3f_balcony": (-1.5, 10.22, 0.0), "kit_vn_corner_house_concrete": (0.0, 7.10, 0.0),
    "kit_vn_house_3f_shutter": (0.0, 11.40, 0.0), "kit_vn_tanvan_townhouse_2f_balcony": (0.0, 7.84, 0.0),
    "kit_vn_bienhoa_shophouse_4f_cream": (0.0, 14.76, 0.0), "kit_vn_tanvan_shophouse_3f_glass": (0.0, 11.20, 0.0),
}


def _dist_to_poly_xz(px: float, pz: float, poly: list[tuple[float, float]]) -> float:
    """Unsigned distance from XZ point to polygon boundary (0.0 when inside polygon)."""
    if point_in_polygon_xz(px, pz, poly):
        return 0.0
    best_sq, n = 1e18, len(poly)
    for i in range(n):
        ax, az = poly[i]; bx, bz = poly[(i + 1) % n]; dx, dz = bx - ax, bz - az; lsq = dx * dx + dz * dz
        t = clamp(((px - ax) * dx + (pz - az) * dz) / lsq, 0.0, 1.0) if lsq > 1e-9 else 0.0
        best_sq = min(best_sq, (px - (ax + dx * t)) ** 2 + (pz - (az + dz * t)) ** 2)
    return math.sqrt(best_sq)


def _max_mainline_grade_pct(edges: list[dict[str, Any]], step_m: float = 2.0, chord_m: float = 10.0) -> tuple[float, str, float]:
    """Compute max 10 m Catmull-Rom chord grade (%) across all mainline edges & edge joins."""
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


def retire_seg02b_km05_frontier() -> dict[str, Any]:
    """Retire ONLY temporary Km 13.00 frontier items on seg_02b (closes QA-V0213-P2-01 & SCEN-v0.2.13-P2-01)."""
    s2b = load_sector_prefix_and_strip_frontier(
        SEG02B_JSON_PATH, retire_edge_ids=("km05_seg02b_turnaround_loop",),
        retire_apron_ids=("apron_km05_turnaround_in", "apron_km05_turnaround_out"),
        retire_interact_ids=("turnaround_seg02b_km05",), strip_barrier_stub_edges=("ml_ql20_km05_north",),
        retire_scenic_ids=("scenic_km05_ql20_langa_cont",), retire_horizon_ids=("horizon_seg02b_km05_north",),
    )
    c_out = s2b["connector_out"]
    ox, _, oz = (float(v) for v in c_out["pos"])
    tx, _, tz = (float(v) for v in c_out["tangent"])
    _ds = lambda x, z: (x - ox) * tx + (z - oz) * tz

    s2b["props"] = [
        p for p in (s2b.get("props") or [])
        if _ds(float(p["pos"][0]), float(p["pos"][2])) <= 10.0
        and not (float(p.get("s_m", 0.0)) >= 12975.0 and any(k in str(p.get("asset") or p.get("asset_type") or "") for k in ("barrier", "cone", "pole")))
    ]
    for key in ("buildings", "foliage"):
        s2b[key] = [it for it in (s2b.get(key) or []) if _ds(float(it["pos"][0]), float(it["pos"][2])) <= 10.0]
    s2b["overhead_wires"] = [w for w in (s2b.get("overhead_wires") or []) if max(_ds(float(w["p0"][0]), float(w["p0"][2])), _ds(float(w["p1"][0]), float(w["p1"][2]))) <= 10.0]
    s2b["paved_lots"] = [lot for lot in (s2b.get("paved_lots") or []) if max(_ds(float(p[0]), float(p[-1])) for p in (lot.get("points_xz") or lot.get("polygon_xz") or [[ox, oz]])) <= 10.0]
    for mb in s2b.get("median_breaks") or []:
        if float(mb.get("s_start_m", 0.0)) >= 12960.0 and float(mb.get("s_end_m", 0.0)) >= 13000.0:
            mb["s_start_m"], mb["s_end_m"] = 12966.0, 13005.0

    assert c_out["node_id"] == "n_ml_13000" and c_out["pos"] == ic.CONNECTOR_IN["pos"]
    assert set((s2b.get("survey_evidence") or {}).keys()) >= {"km03", "km04", "km05"}
    iz_ids = {str(z.get("id") or z.get("trigger_id") or "") for z in (s2b.get("interact_zones") or [])}
    assert {"bot_trang_bom_etc_1", "bot_trang_bom_etc_2", "rest_dau_giay", "fuel_suoi_linh", "repair_ho_nai"} <= iz_ids and "turnaround_seg02b_km05" not in iz_ids

    audit_s2b = validate_sector_payload(s2b, max_step_m=0.025, min_turn_radius_m=21.5)
    _atomic_write_json(SEG02B_JSON_PATH, s2b)
    return audit_s2b


def build_s03_heroes(cor: CorridorFrame, net: dict[str, Any]) -> tuple[list[dict[str, Any]], list[list[tuple[float, float]]]]:
    """Place all 4 Stage-15 QL.20 Hero GLBs with verified yaw axes & drive-through fuel lane clearance."""
    hx, hz = cor.xz(ic.S_HAMMOCK_M, ic.LAT_HAMMOCK_HERO)
    h_yaw = round(wrap_pi(cor.yaw_at(ic.S_HAMMOCK_M) - math.pi * 0.5), 4)
    gx, gz = cor.xz(ic.S_GANTRY_M, 0.0)
    g_yaw = round(cor.yaw_at(ic.S_GANTRY_M), 4)
    fx, fy, fz = net["fuel_hero_pos"]
    f_yaw = net["fuel_hero_yaw"]
    mx, mz = cor.xz(ic.S_MARKET_M, ic.LAT_MARKET_HERO)
    m_yaw = round(wrap_pi(cor.yaw_at(ic.S_MARKET_M) + math.pi * 0.5), 4)

    specs = (
        ("hero_ql20_hammock_cafe_stall_01", "hero_ql20_hammock_cafe_stall", [hx, ic.Y_HAMMOCK, hz], h_yaw, ic.S_HAMMOCK_M, ic.LAT_HAMMOCK_HERO, 11.0),
        ("hero_ql20_kiemtan_qcvn_gantry_01", "hero_ql20_kiemtan_qcvn_gantry", [gx, ic.y_ground(ic.S_GANTRY_M), gz], g_yaw, ic.S_GANTRY_M, 0.0, 0.0),
        ("hero_kiem_tan_fuel_station_01", "hero_kiem_tan_fuel_station", [fx, fy, fz], f_yaw, ic.S_FUEL_M, ic.LAT_FUEL_HERO, 14.0),
        ("hero_kiem_tan_market_hall_01", "hero_kiem_tan_market_hall", [mx, ic.Y_MARKET, mz], m_yaw, ic.S_MARKET_M, ic.LAT_MARKET_HERO, 15.0),
    )
    heroes = [{"id": hid, "asset": a, "asset_type": a, "pos": [r2(p[0]), r2(p[1]), r2(p[2])], "yaw_rad": yw, "s_m": sm, "lateral_m": lm, "pad_radius_m": pr} for hid, a, p, yw, sm, lm, pr in specs]
    hero_obbs = [obb_corners_xz(hx, hz, 16.5, 10.5, h_yaw), obb_corners_xz(gx, gz, 17.8, 3.0, g_yaw), obb_corners_xz(fx, fz, 19.0, 14.0, f_yaw), obb_corners_xz(mx, mz, 22.8, 16.8, m_yaw)]
    return heroes, hero_obbs


def _try_bldg(buildings: list[dict[str, Any]], obbs: list[list[tuple[float, float]]], road_idx: RoadClearanceIndex, cor: CorridorFrame, dem_y_fn: Any, asset: str, wx: float, wz: float, yaw_b: float, belt: int, rng: random.Random, min_road: float = 3.2, pad_bldg: float = 1.3, sc: float = 1.0, y_ovr: float | None = None) -> bool:
    bw, bd = ASSET_FOOTPRINTS.get(asset, (10.0, 11.0))
    if not road_idx.obb_clear(wx, wz, bw * sc, bd * sc, yaw_b, min_gap_m=min_road) or (belt == 1 and not road_idx.obb_sidewalk_clear(wx, wz, bw * sc, bd * sc, yaw_b, 0.5)):
        return False
    obb = obb_corners_xz(wx, wz, bw * sc, bd * sc, yaw_b)
    if any(obb_overlap_sat(obb, prev, pad=pad_bldg) for prev in obbs):
        return False
    sm, lm = cor.to_slat(wx, wz)
    g_vals = [float(dem_y_fn(px, pz)) for px, pz in [(wx, wz)] + obb]
    y_seat = float(y_ovr) if y_ovr is not None else ((min(g_vals) - 0.06) if belt == 3 else (max(g_vals) - 0.05))
    obbs.append(obb)
    buildings.append({"asset": asset, "asset_type": asset, "pos": [r2(wx), r2(y_seat), r2(wz)], "yaw_rad": round(wrap_pi(yaw_b), 4), "s_m": r2(sm), "lateral_m": r2(lm), "belt": belt, "use_detail_normal": True, "scale": [r2(sc), r2(sc), r2(sc)], "tint_rgb": [round(rng.uniform(0.87, 1.06), 2) for _ in range(3)]})
    return True


def build_s03_buildings(cor: CorridorFrame, geo_km01: dict[str, Any], road_idx: RoadClearanceIndex, drivable_idx: RoadClearanceIndex, hero_obbs: list[list[tuple[float, float]]], net: dict[str, Any], dem_y_fn: Any, rng: random.Random) -> tuple[list[dict[str, Any]], list[dict[str, Any]], list[dict[str, Any]], list[dict[str, Any]], list[list[tuple[float, float]]]]:
    """Build Kiem Tan contiguous shophouse rows, fruit stalls, Overture footprints, Belt 2-3 & verticality."""
    placed_obbs, buildings = list(hero_obbs), []
    bldg_ex = [(12990.0, 13615.0, -180.0, 180.0), (13792.0, 13932.0, 6.0, 40.0), (13998.0, 14078.0, -44.0, -6.0), (14065.0, 14105.0, -34.0, 34.0), (14320.0, 14560.0, -70.0, 70.0)]

    for sv, lm, face_sgn, y_o in ((13416.0, 26.5, -1, ic.Y_HAMMOCK), (13464.0, 26.5, -1, ic.Y_HAMMOCK), (13648.0, 15.2, -1, None), (13662.0, -15.2, 1, None), (13734.0, 15.6, -1, None), (13954.0, -15.6, 1, None), (14014.0, -21.5, 1, ic.Y_MARKET), (14062.0, -21.5, 1, ic.Y_MARKET), (14145.0, 15.6, -1, None), (14242.0, -15.4, 1, None)):
        wx, wz = cor.xz(sv, lm)
        _try_bldg(buildings, placed_obbs, road_idx, cor, dem_y_fn, "kit_vn_ql20_fruit_stall_canopy", wx, wz, wrap_pi(cor.yaw_at(sv) + face_sgn * math.pi * 0.5), 1, rng, min_road=2.4, pad_bldg=0.9, y_ovr=y_o)

    buildings.extend(fill_belt1_contiguous_frontage(cor, road_idx, placed_obbs, rng, s_range=(13695.0, 14258.0), sides=(-1, 1), lat_range=(17.5, 24.0), step_m=23.5, max_count=34, interact_zones=net["interact_zones"], exclusions=bldg_ex, asset_footprints=ASSET_FOOTPRINTS, min_road_gap=2.8, min_sw_gap=0.6, min_interact_gap=20.0, pad_bldg=0.9, dem_y_fn=dem_y_fn))

    raw_fps = sorted((geo_km01.get("building_footprints") or {}).get("buildings") or [], key=lambda f: -float(f.get("area_m2", 0.0)))
    bins: dict[tuple[int, int, int], int] = {}
    balanced_fps = []
    for fp in raw_fps:
        wx, wz = cor.map_geo_xz(float(fp["cx"]), float(fp["cz"]))
        sm, lm = cor.to_slat(wx, wz)
        if 13680.0 <= sm <= 14268.0 and 15.5 <= abs(lm) <= 132.0:
            bk = (int(sm // 60.0), -1 if lm < 0 else 1, 1 if abs(lm) < 42.0 else 2)
            if bins.get(bk, 0) < 6:
                bins[bk] = bins.get(bk, 0) + 1; balanced_fps.append(fp)

    buildings.extend(place_real_footprints(cor, balanced_fps, road_idx, placed_obbs, ASSET_FOOTPRINTS, POOLS_KIEMTAN, rng, s_range=(13680.0, 14268.0), lat_range=(16.0, 130.0), exclusions=bldg_ex, min_road_gap=3.2, pad_bldg=1.2, diversity_tracker=FacadeDiversityTracker(window=2), d_yaw=cor.d_yaw, belt1_max_lat=40.0, belt2_max_lat=108.0, dem_y_fn=dem_y_fn))

    rural_shops = ("kit_vn_shophouse_1f_tin", "kit_vn_house_2f_thai_roof", "kit_vn_eatery_com_binh_dan", "kit_vn_corner_cafe")
    for idx, (sv, lm) in enumerate(((13630.0, -17.5), (13634.0, 18.0), (13655.0, -18.5), (13672.0, 18.0))):
        wx, wz = cor.xz(sv, lm)
        _try_bldg(buildings, placed_obbs, road_idx, cor, dem_y_fn, rural_shops[idx % len(rural_shops)], wx, wz, wrap_pi(cor.yaw_at(sv) + (1 if lm < 0 else -1) * math.pi * 0.5), 1, rng, min_road=2.8)
    for sj, side in ((ic.S_PHUCNHAC_W, -1), (ic.S_XROAD_M, -1), (ic.S_XROAD_M, 1), (ic.S_BACHLAM_E, 1)):
        for di, dist_m in enumerate((26.0, 44.0, 62.0)):
            for s_off in (-11.5, 11.5):
                wx, wz = cor.xz(sj + s_off, float(side) * dist_m)
                _try_bldg(buildings, placed_obbs, road_idx, cor, dem_y_fn, rural_shops[(di + (1 if s_off > 0 else 0)) % len(rural_shops)], wx, wz, wrap_pi(cor.yaw_at(sj) + (0.0 if s_off > 0 else math.pi)), 2, rng, min_road=2.6, pad_bldg=1.1)

    b23 = fill_belt23_sightlines(cor, road_idx, placed_obbs, rng, s_range=(13675.0, 14340.0), zone_mode="mixed", sides=(-1, 1), max_gap_m=42.0, belt2_lat_range=(46.0, 92.0), belt3_lat_range=(112.0, 162.0), exclusions=[(14325.0, 14560.0, -55.0, 55.0)], asset_footprints=ASSET_FOOTPRINTS, min_road_gap=4.2, pad_bldg=1.8, dem_y_fn=dem_y_fn)
    ob = build_open_lot_horizon_breakers(cor, road_idx, placed_obbs, rng, s_range=(13030.0, 14450.0), sides=(-1, 1), exclusions=[(13788.0, 13935.0, 6.0, 48.0), (13995.0, 14080.0, -48.0, -6.0), (14320.0, 14560.0, -55.0, 55.0)], grove_spacing_m=68.0, landuse_spacing_m=72.0, fg_prop_spacing_m=68.0, include_pylons=True, dem_y_fn=dem_y_fn, asset_footprints=ASSET_FOOTPRINTS)
    vert = fill_belt25_verticality(cor, road_idx, placed_obbs, rng, s_range=(13650.0, 14350.0), zone_mode="mixed", sides=(-1, 1), step_m=145.0, max_count=8, midrise_lat_range=(126.0, 195.0), skyline_lat_range=(205.0, 290.0), kcn_lat_range=(135.0, 225.0), asset_footprints=ASSET_FOOTPRINTS, min_road_gap=112.0, pad_bldg=4.0, dem_y_fn=dem_y_fn)
    buildings.extend(b23["buildings"] + [b for b in ob["buildings"] if float(b.get("s_m", 0.0)) >= 13560.0] + vert)
    rev62_fol, rev62_props, rev62_lu = b23["foliage"] + ob["foliage"], ob["props"], ob["landuse_zones"]

    for b in buildings:
        bx, _, bz = (float(v) for v in b["pos"])
        asset = str(b.get("asset") or "")
        if "belt3" in asset and drivable_idx.min_clearance(bx, bz) < 110.0:
            b["asset"] = b["asset_type"] = "kit_vn_belt2_neighborhood_block"; b["belt"] = 2
        if int(b.get("belt", 1)) == 1 and asset != "kit_vn_ql20_fruit_stall_canopy":
            sm_b, _ = cor.to_slat(bx, bz)
            cx, cz = cor.xz(clamp(sm_b, ic.S_START_M, ic.S_END_M), 0.0)
            vx, vz = cx - bx, cz - bz
            vl, yw = math.hypot(vx, vz) or 1.0, float(b.get("yaw_rad", 0.0))
            if (math.sin(yw) * vx + math.cos(yw) * vz) / vl < 0.0:
                b["yaw_rad"] = round(wrap_pi(yw + math.pi), 4)

    all_obbs = list(hero_obbs) + [obb_corners_xz(float(b["pos"][0]), float(b["pos"][2]), ASSET_FOOTPRINTS.get(str(b.get("asset") or ""), (10.0, 11.0))[0] * float(b["scale"][0]), ASSET_FOOTPRINTS.get(str(b.get("asset") or ""), (10.0, 11.0))[1] * float(b["scale"][0]), float(b["yaw_rad"])) for b in buildings]
    return buildings, rev62_fol, rev62_props, rev62_lu, all_obbs


def build_s03_foliage(cor: CorridorFrame, road_idx: RoadClearanceIndex, bldg_obbs: list[list[tuple[float, float]]], rev62_fol: list[dict[str, Any]], all_lot_polys: list[tuple[bool, list[tuple[float, float]]]], dem_y_fn: Any, rng: random.Random) -> list[dict[str, Any]]:
    """Build lush Dong Nai Rubber Plantation rows + roadside understory brush belt (<=320k 1P Prims) & Kiem Tan trees."""
    cands: list[dict[str, Any]] = []
    fol_out, row_obbs = list(rev62_fol), []

    # 1. Dong Nai Rubber Plantation single trees: Row 1 belt=1 (PSSM shadows + mirror), Row 2 belt=2 (shadow/mirror-off!)
    for side in (-1.0, 1.0):
        for r_idx, (base_lat, step_s, s_stag) in enumerate(((12.8, 10.2, 0.0), (22.2, 13.5, 6.75))):
            s_cur = 13012.0 + s_stag
            while s_cur <= 13668.0:
                if not (side > 0 and 13370.0 <= s_cur <= 13510.0 and base_lat < 36.0):
                    lat_eff = side * max(base_lat, ic.width_at(s_cur) * 0.5 + 4.4 + r_idx * 9.4) + rng.uniform(-0.55, 0.55)
                    cands.append({"asset": "tree_vn_rubber_single", "s_m": s_cur + rng.uniform(-0.5, 0.5), "lat_m": lat_eff, "min_road": 2.4, "min_tree_gap": 6.2, "scale_range": (0.94, 1.18)})
                s_cur += step_s

    # 2. BELT 2-3 Dense Staggered Dong Nai Rubber Plantation Ranks (forest_vn_rubber_row_3t, shadow-off, built-in fern skirt!)
    for side in (-1.0, 1.0):
        for rk_idx, (lat_r, step_r, sc_lo, sc_hi) in enumerate(((34.0, 26.0, 1.04, 1.20), (60.0, 32.0, 1.12, 1.28), (96.0, 42.0, 1.20, 1.38))):
            s_cur = 13018.0 + (rk_idx % 2) * (step_r * 0.5)
            while s_cur <= 13672.0:
                if side > 0 and 13375.0 <= s_cur <= 13508.0 and lat_r < 44.0:
                    s_cur += step_r
                    continue
                wx, wz = cor.xz(s_cur, side * lat_r)
                sc = round(rng.uniform(sc_lo, sc_hi), 2)
                yw = round(wrap_pi(cor.yaw_at(s_cur) + math.pi * 0.5 + rng.uniform(-0.07, 0.07)), 3)
                obb = obb_corners_xz(wx, wz, 16.0 * sc, 6.2 * sc, yw)
                if (road_idx.obb_clear(wx, wz, 16.0 * sc, 6.2 * sc, yw, min_gap_m=3.4)
                        and not any(obb_overlap_sat(obb, prev, pad=1.2) for prev in bldg_obbs)
                        and not any(obb_overlap_sat(obb, prev, pad=0.2) for prev in row_obbs)):
                    row_obbs.append(obb)
                    fol_out.append({"asset": "forest_vn_rubber_row_3t", "asset_type": "forest_vn_rubber_row_3t", "pos": [r2(wx), r2(float(dem_y_fn(wx, wz)) - 0.16), r2(wz)], "yaw_rad": yw, "tilt_x_deg": round(rng.uniform(-1.5, 1.5), 2), "tilt_z_deg": round(rng.uniform(-1.5, 1.5), 2), "scale": [sc, round(clamp(sc * rng.uniform(0.95, 1.06), 0.95, 1.45), 2), sc], "tint_rgb": [round(rng.uniform(0.84, 1.06), 2), round(rng.uniform(0.90, 1.12), 2), round(rng.uniform(0.78, 0.96), 2)], "s_m": r2(s_cur), "lateral_m": r2(side * lat_r), "belt": 2 if lat_r < 85.0 else 3})
                s_cur += step_r

    # 3. Hammock Cafe soil-verge palms & bougainvillea (strictly >= 1.5 m off concrete aprons!), Kiem Tan shade trees & North wrap
    for sv, lv, ast in ((13389.0, 26.0, "tree_vn_coconut_palm"), (13390.0, 36.5, "tree_vn_rubber_single"), (13492.0, 26.0, "tree_vn_coconut_palm"), (13491.0, 36.5, "tree_vn_rubber_single"), (13389.0, 19.5, "shrub_vn_bougainvillea"), (13492.0, 19.5, "shrub_vn_bougainvillea"), (13799.5, 28.0, "tree_vn_royal_palm"), (13920.5, 28.0, "tree_vn_royal_palm"), (14001.0, -14.5, "tree_vn_royal_palm"), (14076.0, -14.5, "tree_vn_royal_palm")):
        cands.append({"asset": ast, "s_m": sv, "lat_m": lv, "min_road": 1.6, "min_tree_gap": 4.2})
    town_t = ("tree_vn_oil_shade", "tree_vn_terminalia_canopy", "tree_vn_tamarind_overhang", "tree_vn_toe3_spherical_canopy")
    for idx, sv in enumerate(range(13705, 14255, 36)):
        for side in (-1.0, 1.0):
            if not ((side > 0 and 13792 <= sv <= 13932) or (side < 0 and 13998 <= sv <= 14098)):
                cands.append({"asset": town_t[(idx + (1 if side > 0 else 0)) % len(town_t)], "s_m": float(sv), "lat_m": side * rng.uniform(10.8, 12.6), "min_road": 2.2, "min_tree_gap": 7.5})
    for sv in range(14276, 14548, 26):
        for side in (-1.0, 1.0):
            lat_lo = 14.2 if sv < 14345 else 35.0
            cands.append({"asset": "tree_vn_rubber_single", "s_m": float(sv), "lat_m": side * lat_lo, "min_road": 3.0, "min_tree_gap": 7.2})
    for sv in range(14292, 14620, 52):
        for side in (-1.0, 1.0):
            for lat_r in (52.0, 102.0):
                wx, wz = cor.xz(float(sv), side * lat_r)
                sc, yw = round(rng.uniform(1.16, 1.36), 2), round(wrap_pi(cor.yaw_at(float(sv)) + math.pi * 0.5), 3)
                if road_idx.obb_clear(wx, wz, 16.0 * sc, 6.5 * sc, yw, min_gap_m=4.0):
                    fol_out.append({"asset": "forest_vn_rubber_row_3t", "asset_type": "forest_vn_rubber_row_3t", "pos": [r2(wx), r2(float(dem_y_fn(wx, wz)) - 0.16), r2(wz)], "yaw_rad": yw, "tilt_x_deg": 0.0, "tilt_z_deg": 0.0, "scale": [sc, sc, sc], "tint_rgb": [round(rng.uniform(0.84, 1.04), 2), round(rng.uniform(0.90, 1.10), 2), round(rng.uniform(0.76, 0.94), 2)], "s_m": float(sv), "lateral_m": side * lat_r, "belt": 2 if lat_r < 80 else 3})

    existing_pts = [(float(f["pos"][0]), float(f["pos"][2]), 5.8) for f in fol_out]
    placed = place_organic_foliage(cor, cands, road_idx, bldg_obbs, rng, existing_pts=existing_pts, min_road=2.2, min_tree_gap=5.8, dem_y_fn=dem_y_fn)
    for f in placed:
        if str(f.get("asset") or "") == "tree_vn_rubber_single":
            f["belt"] = 1 if abs(float(f.get("lateral_m", 0.0))) <= 17.5 else 2
        else:
            f["belt"] = 1 if abs(float(f.get("lateral_m", 0.0))) <= 40.0 else 2

    # 4. Dense Roadside Understory Brush Belt (1.0-2.4 m green wall matching sv_s01_rubber.png) + inner gap scatter!
    brush_strips: list[dict[str, Any]] = []
    def _try_brush(s_v: float, lat_v: float) -> None:
        wx, wz = cor.xz(s_v, lat_v)
        sc_x = round(rng.uniform(0.95, 1.20), 2)
        sc_y = round(rng.uniform(0.85, 1.25), 2)
        sc_z = round(rng.uniform(0.95, 1.18), 2)
        yw = round(wrap_pi(cor.yaw_at(s_v) + math.pi * 0.5 + rng.uniform(-0.18, 0.18)), 3)
        if road_idx.min_sidewalk_clearance(wx, wz) < 0.45:
            return
        if not road_idx.obb_clear(wx, wz, 7.6 * sc_x, 2.6 * sc_z, yw, min_gap_m=0.80):
            return
        if any(_dist_to_poly_xz(wx, wz, fp) < (1.6 if is_ft else 1.3) for is_ft, fp in all_lot_polys):
            return
        b_obb = obb_corners_xz(wx, wz, 7.6 * sc_x, 2.6 * sc_z, yw)
        if any(obb_overlap_sat(b_obb, bo, pad=0.8) for bo in bldg_obbs):
            return
        brush_strips.append({
            "asset": "shrub_vn_rubber_understory_strip", "asset_type": "shrub_vn_rubber_understory_strip",
            "pos": [r2(wx), r2(float(dem_y_fn(wx, wz)) - 0.04), r2(wz)], "yaw_rad": yw,
            "tilt_x_deg": round(rng.uniform(-1.0, 1.0), 2), "tilt_z_deg": round(rng.uniform(-1.0, 1.0), 2),
            "scale": [sc_x, sc_y, sc_z],
            "tint_rgb": [round(rng.uniform(0.76, 0.98), 2), round(rng.uniform(0.88, 1.12), 2), round(rng.uniform(0.70, 0.88), 2)],
            "s_m": r2(s_v), "lateral_m": r2(lat_v), "belt": 1,
        })

    for side in (-1.0, 1.0):
        s_cur = 13012.0 + (3.8 if side > 0 else 0.0)
        while s_cur <= 13668.0:
            if not (side > 0 and 13380.0 <= s_cur <= 13505.0):
                hw_eff = max(ic.width_at(s_cur) * 0.5, 11.3 if s_cur < 13185.0 else 6.5)
                _try_brush(s_cur + rng.uniform(-0.35, 0.35), side * (hw_eff + rng.uniform(3.2, 4.5)))
            s_cur += 7.6
        s_in = 13040.0 + (45.0 if side > 0 else 0.0)
        while s_in <= 13655.0:
            if not (side > 0 and 13375.0 <= s_in <= 13510.0):
                _try_brush(s_in + rng.uniform(-2.0, 2.0), side * rng.uniform(16.0, 23.0))
            s_in += 92.0

    groves = {"forest_vn_hill_grove", "forest_vn_bamboo_grove", "kit_vn_riverbank_treeline_grove", "forest_vn_rubber_row_3t"}
    out_fol = []
    for f in fol_out + placed + brush_strips:
        ast = str(f.get("asset") or "")
        fx, fz = float(f["pos"][0]), float(f["pos"][2])
        if ast.startswith("shrub_") and any(_dist_to_poly_xz(fx, fz, fp) < (1.5 if is_ft else 1.2) for is_ft, fp in all_lot_polys):
            continue
        if ast in groves or ast == "shrub_vn_rubber_understory_strip" or not any(obb_overlap_sat(obb_corners_xz(fx, fz, 1.2, 1.2, 0.0), bo, pad=1.6 if ast.startswith("shrub_") else 3.2) for bo in bldg_obbs):
            out_fol.append(f)
    return out_fol


def build_s03_props_wires_fences(cor: CorridorFrame, road_idx: RoadClearanceIndex, bldg_obbs: list[list[tuple[float, float]]], buildings: list[dict[str, Any]], net: dict[str, Any], rev62_props: list[dict[str, Any]], dem_y_fn: Any, rng: random.Random) -> tuple[list[dict[str, Any]], list[dict[str, Any]], list[dict[str, Any]]]:
    """Build QCVN BEFORE lights, continuous East wires, West lamps, street chaos & 26-30 Rev 6.4 parked vehicles."""
    props, wires, prop_obbs = list(rev62_props), [], []

    x_nb, y_nb, z_nb, f_nbx, f_nbz, r_nbx, r_nbz = cor.frame_at(14070.5)
    props.append(make_qcvn_traffic_light([x_nb + r_nbx * 8.6, y_nb, z_nb + r_nbz * 8.6], (f_nbx, f_nbz), 14070.5, ic.S_XROAD_M, 14072.0, "nb", "kiemtan_xroad_nb", 8.6, 0.0))
    x_sb, y_sb, z_sb, f_sbx, f_sbz, r_sbx, r_sbz = cor.frame_at(14099.5)
    props.append(make_qcvn_traffic_light([x_sb - r_sbx * 8.6, y_sb, z_sb - r_sbz * 8.6], (-f_sbx, -f_sbz), 14099.5, ic.S_XROAD_M, 14098.0, "sb", "kiemtan_xroad_sb", -8.6, 0.0))

    lamp_pts: list[tuple[float, float]] = []
    for sv in range(13040, 14325, 48):
        lat_l = -(ic.width_at(float(sv)) * 0.5 + 2.4)
        px, pz = cor.xz(float(sv), lat_l)
        if road_idx.min_clearance(px, pz) >= 1.4 and not any(obb_overlap_sat(obb_corners_xz(px, pz, 1.0, 1.0, 0.0), b, pad=0.4) for b in bldg_obbs):
            props.append({"asset": "prop_vn_lamp_single_curved", "asset_type": "prop_vn_lamp_single_curved", "pos": [r2(px), r2(float(dem_y_fn(px, pz))), r2(pz)], "yaw_rad": round(wrap_pi(cor.yaw_at(float(sv)) + math.pi), 4), "s_m": float(sv), "lateral_m": r2(lat_l)})
            lamp_pts.append((px, pz))

    pole_ex = [(13380.0, 13502.0, -40.0, 40.0), (13792.0, 13928.0, -40.0, 40.0), (14070.0, 14100.0, -40.0, 40.0)]
    s_poles, s_wires = build_synced_pole_wire_run(
        cor, road_idx, bldg_obbs, s_range=(13025.0, 14325.0), side=1,
        lat_fn=lambda sv: ic.width_at(sv) * 0.5 + 2.6, step_m=46.0,
        exclusions=pole_ex, existing_lamps=lamp_pts,
        min_road_gap=1.4, min_lamp_gap=2.0, bldg_pad=0.8, span_bldg_pad=0.35,
        max_span_m=68.0, sag_m=0.70, dem_y_fn=dem_y_fn,
    )
    props.extend(s_poles)
    wires.extend(s_wires)

    props.extend(scatter_vn_street_clutter(cor, road_idx, buildings, rng, s_range=(13680.0, 14265.0), interact_zones=net["interact_zones"], placed_obbs=list(bldg_obbs), asset_footprints=ASSET_FOOTPRINTS, include_rooftop=False, max_sidewalk=26, max_rooftop=0, min_road_gap=1.8, min_interact_gap=16.0, dem_y_fn=dem_y_fn))

    # Seat rooftop tank/AC clusters strictly flush (roof_y * sy - 0.06 m) ONLY on GLB-verified flat concrete slabs!
    roof_cands = [b for b in buildings if str(b.get("asset") or "") in FLAT_ROOFTOP_SLABS and 13680.0 <= float(b.get("s_m", 0.0)) <= 14265.0 and 14.0 <= abs(float(b.get("lateral_m", 0.0))) <= 52.0]
    rng.shuffle(roof_cands)
    for b in roof_cands[:14]:
        bx, by, bz = (float(v) for v in b["pos"])
        sc_raw, yw_b = b.get("scale", (1.0, 1.0, 1.0)), float(b.get("yaw_rad", 0.0))
        sx, sy, sz = float(sc_raw[0]), float(sc_raw[1]), float(sc_raw[2])
        lx, roof_y, lz = FLAT_ROOFTOP_SLABS[str(b["asset"])]
        lx += rng.uniform(-0.20, 0.20); lz += rng.uniform(-0.20, 0.20)
        c_y, s_y = math.cos(yw_b), math.sin(yw_b)
        rx, ry, rz = bx + c_y * (lx * sx) + s_y * (lz * sz), by + roof_y * sy - 0.06, bz - s_y * (lx * sx) + c_y * (lz * sz)
        sc_r = round(rng.uniform(0.92, 1.06), 2)
        props.append({"asset": "prop_vn_rooftop_tank_ac_cluster", "asset_type": "prop_vn_rooftop_tank_ac_cluster", "pos": [r2(rx), r2(ry), r2(rz)], "yaw_rad": round(wrap_pi(yw_b + rng.choice((0.0, math.pi * 0.5, math.pi))), 4), "s_m": r2(float(b["s_m"])), "lateral_m": r2(float(b["lateral_m"])), "belt": 1, "scale": [sc_r, sc_r, sc_r]})

    def _place_veh(asset: str, sv: float, lat_v: float, dyaw: float = 0.0, y_o: float | None = None, tint: list[float] | None = None) -> bool:
        wx, wz = cor.xz(sv, lat_v)
        yw, (bw, bd) = round(wrap_pi(cor.yaw_at(sv) + dyaw), 4), ASSET_FOOTPRINTS.get(asset, (2.2, 5.2))
        if not road_idx.obb_clear(wx, wz, bw, bd, yw, min_gap_m=1.2):
            return False
        obb = obb_corners_xz(wx, wz, bw, bd, yw)
        if any(obb_overlap_sat(obb, prev, pad=0.50) for prev in bldg_obbs + prop_obbs):
            return False
        prop_obbs.append(obb)
        ent: dict[str, Any] = {"asset": asset, "asset_type": asset, "pos": [r2(wx), r2(float(y_o) if y_o is not None else float(dem_y_fn(wx, wz))), r2(wz)], "yaw_rad": yw, "s_m": r2(sv), "lateral_m": r2(lat_v), "belt": 1}
        if tint is not None:
            ent["tint_rgb"] = tint
        props.append(ent); return True

    veh_slots = (
        # (a) Hammock Cafe forecourt (flat Y=52.80, clear of pull-off lane lat=16.5+-3.0 & cafe front lat=24.0)
        ("car", 13407.0, 23.0, 0.0, ic.Y_HAMMOCK), ("car", 13473.0, 23.0, math.pi, ic.Y_HAMMOCK),
        ("bike", 13433.0, 22.0, -math.pi * 0.5, ic.Y_HAMMOCK), ("bike", 13447.0, 22.0, -math.pi * 0.5, ic.Y_HAMMOCK),
        ("box", 13424.0, 21.8, 0.0, ic.Y_HAMMOCK),
        # (b) Tram Xang Dau Kiem Tan outer apron (strictly outside drive-through lane lat=19..25 & islands!)
        ("car", 13846.0, 12.6, 0.0, ic.Y_FUEL), ("car", 13874.0, 12.6, 0.0, ic.Y_FUEL),
        ("bike", 13855.0, 12.2, -math.pi * 0.5, ic.Y_FUEL), ("bike", 13865.0, 12.2, -math.pi * 0.5, ic.Y_FUEL),
        ("flatbed", 13895.0, 28.8, 0.0, ic.Y_FUEL), ("box", 13825.0, 28.8, 0.0, ic.Y_FUEL),
        # (c) Nha Long Cho Kiem Tan wide market plaza (flat Y=56.00, West flank lat=-10.8..-17.5)
        ("bike", 14020.0, -17.0, math.pi * 0.5, ic.Y_MARKET), ("bike", 14030.0, -17.0, math.pi * 0.5, ic.Y_MARKET),
        ("bike", 14048.0, -17.0, math.pi * 0.5, ic.Y_MARKET), ("bike", 14058.0, -17.0, math.pi * 0.5, ic.Y_MARKET),
        ("car", 14015.0, -11.4, 0.0, ic.Y_MARKET), ("car", 14034.0, -11.4, math.pi, ic.Y_MARKET),
        ("car", 14054.0, -11.4, 0.0, ic.Y_MARKET), ("box", 14025.0, -12.0, 0.0, ic.Y_MARKET),
        ("box", 14063.0, -12.0, math.pi, ic.Y_MARKET), ("flatbed", 14044.0, -12.2, 0.0, ic.Y_MARKET),
        # (d) Pho Cho Kiem Tan roadside shophouse aprons (both flanks, clear of QL.20 6.8m & B1 shophouses)
        ("bike", 13716.0, -10.8, math.pi * 0.5, None), ("car", 13748.0, 10.8, 0.0, None),
        ("bike", 13784.0, -10.8, math.pi * 0.5, None), ("car", 13826.0, -10.8, math.pi, None),
        ("box", 13878.0, -11.2, 0.0, None), ("car", 13918.0, -10.8, 0.0, None),
        ("bike", 13965.0, 10.8, -math.pi * 0.5, None), ("car", 13986.0, 10.8, 0.0, None),
        ("car", 14132.0, -10.8, math.pi, None), ("bike", 14162.0, 10.8, -math.pi * 0.5, None),
        ("box", 14178.0, -11.2, 0.0, None), ("car", 14232.0, 10.8, 0.0, None),
        ("bike", 14242.0, -10.8, math.pi * 0.5, None),
    )
    for mode, sv, lv, dyw, yo in veh_slots:
        if mode == "car":
            ast, tnt = pick_parked_car_type_and_tint(rng, suv_ratio=0.45)
        elif mode == "box":
            ast, tnt = "prop_vn_parked_box_truck", list(rng.choice(VN_TRUCK_TINTS))
        elif mode == "flatbed":
            ast, tnt = "prop_vn_parked_flatbed_truck", list(rng.choice(VN_TRUCK_TINTS))
        else:
            ast, tnt = "prop_vn_motorbike_row", None
        _place_veh(ast, sv, lv, dyw, yo, tnt)

    for ast, sv, lv, dyw in (("prop_vn_sign_urban_zone", 13680.0, 9.0, 0.0), ("prop_vn_sign_pedestrian_vn", 14056.0, 8.8, 0.0), ("prop_vn_bus_stop_shelter", 13950.0, 10.2, -math.pi * 0.5), ("prop_vn_bus_stop_shelter", 14152.0, -10.2, math.pi * 0.5), ("prop_vn_telecom_tower_lattice", 13560.0, -48.0, 0.0), ("prop_vn_telecom_tower_lattice", 13965.0, 44.0, 0.0)):
        px, pz = cor.xz(sv, lv)
        if road_idx.min_clearance(px, pz) >= 1.3 and not any(obb_overlap_sat(obb_corners_xz(px, pz, 2.4, 2.0, cor.yaw_at(sv) + dyw), b, pad=0.3) for b in bldg_obbs):
            props.append({"asset": ast, "asset_type": ast, "pos": [r2(px), r2(float(dem_y_fn(px, pz))), r2(pz)], "yaw_rad": round(wrap_pi(cor.yaw_at(sv) + dyw), 4), "s_m": sv, "lateral_m": lv})

    yaw_end = round(cor.yaw_at(ic.S_END_M), 4)
    for lat_b in (-4.5, 0.0, 4.5):
        bx, bz = cor.xz(ic.S_END_M + 4.5, lat_b)
        props.append({"asset": "prop_vn_roadwork_barrier", "asset_type": "prop_vn_roadwork_barrier", "stub_edge_id": "ml_ql20_s03_north_exit", "pos": [r2(bx), r2(ic.Y_END), r2(bz)], "yaw_rad": yaw_end, "s_m": ic.S_END_M + 4.5, "lateral_m": lat_b})
    for end_pt, (ux, uz) in net["stub_ends"]:
        rx_b, rz_b, byw = -uz, ux, round(math.atan2(-ux, -uz), 4)
        for off in (-2.0, 2.0):
            props.append({"asset": "prop_vn_roadwork_barrier", "asset_type": "prop_vn_roadwork_barrier", "pos": [r2(end_pt[0] + ux * 2.2 + rx_b * off), r2(end_pt[1]), r2(end_pt[2] + uz * 2.2 + rz_b * off)], "yaw_rad": byw, "s_m": ic.S_XROAD_M, "lateral_m": 0.0})

    fences = [
        {"kind": "residential_wall", "height_m": 1.9, "collidable": False, "points_xz": [list(map(r2, cor.xz(sv, 37.6))) for sv in (13402.0, 13478.0)]},
        {"kind": "industrial_wall", "height_m": 2.1, "collidable": False, "points_xz": [list(map(r2, cor.xz(sv, 33.8))) for sv in (13812.0, 13908.0)]},
    ]
    return props, wires, fences


def build_s03_surfaces_and_horizons(cor: CorridorFrame, surf_km01: dict[str, Any], road_idx: RoadClearanceIndex, rev62_lu: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], list[dict[str, Any]], list[dict[str, Any]], list[dict[str, Any]]]:
    """Curate flat POI aprons, Kiem Tan forecourts, red-basalt soil zones & >=660 m soft horizons."""
    _rect = lambda s0, s1, l0, l1: [list(map(r2, cor.xz(sv, lv))) for sv, lv in ((s0, l0), (s1, l0), (s1, l1), (s0, l1))]
    paved_lots: list[dict[str, Any]] = [
        {"id": "lot_s03_hammock_cafe_apron", "kind": "yard_concrete", "flat_terrace": True, "skirt_m": 1.6, "y": r2(ic.Y_HAMMOCK - 0.04), "points_xz": _rect(13395.0, 13486.0, 7.0, 38.2)},
        {"id": "lot_s03_kiemtan_fuel_apron", "kind": "yard_concrete", "flat_terrace": True, "skirt_m": 1.6, "y": r2(ic.Y_FUEL - 0.04), "points_xz": _rect(13804.0, 13916.0, 7.2, 34.2)},
        {"id": "lot_s03_kiemtan_market_plaza", "kind": "yard_concrete", "flat_terrace": True, "skirt_m": 1.6, "y": r2(ic.Y_MARKET - 0.04), "points_xz": _rect(14006.0, 14072.0, -40.5, -7.2)},
    ]
    for idx, raw_lot in enumerate(surf_km01.get("paved_lots") or []):
        pts_raw = raw_lot.get("points_xz") or raw_lot.get("polygon_xz") or []
        if len(pts_raw) < 3:
            continue
        pts_w = [cor.map_geo_xz(float(p[0]), float(p[1])) for p in pts_raw]
        cx, cz = sum(p[0] for p in pts_w) / len(pts_w), sum(p[1] for p in pts_w) / len(pts_w)
        sm, lm = cor.to_slat(cx, cz)
        if sm < 13690.0 or sm > 14255.0 or abs(lm) < 11.0 or abs(lm) > 75.0 or (13792.0 <= sm <= 13930.0 and lm > 6.0) or (14000.0 <= sm <= 14078.0 and lm < -6.0) or road_idx.min_clearance(cx, cz) < 2.2:
            continue
        paved_lots.append({"id": f"lot_s03_kt_{idx:03d}", "kind": str(raw_lot.get("kind") or "concrete_forecourt"), "flat_terrace": False, "points_xz": [[r2(px), r2(pz)] for px, pz in pts_w]})
        if len(paved_lots) >= 24:
            break

    landuse_zones = [
        {"id": lid, "kind": grp, "group": grp, "polygon_xz": _rect(s0, s1, l0, l1)}
        for lid, grp, s0, s1, l0, l1 in (
            ("lu_s03_redsoil_w_1", "laterite_dirt", 13005.0, 13350.0, -64.0, -8.5), ("lu_s03_redsoil_e_1", "laterite_dirt", 13005.0, 13380.0, 8.5, 64.0),
            ("lu_s03_redsoil_w_2", "laterite_dirt", 13350.0, 13665.0, -64.0, -8.5), ("lu_s03_redsoil_e_2", "laterite_dirt", 13495.0, 13665.0, 8.5, 64.0),
            ("lu_s03_rubber_forest_w", "green", 13005.0, 13675.0, -240.0, -64.0), ("lu_s03_rubber_forest_e", "green", 13005.0, 13675.0, 64.0, 240.0),
            ("lu_s03_kiemtan_town_w", "urban", 13675.0, 14265.0, -68.0, -6.4), ("lu_s03_kiemtan_town_e", "urban", 13675.0, 14265.0, 6.4, 68.0),
            ("lu_s03_kiemtan_orchard_w", "green", 13675.0, 14265.0, -240.0, -68.0), ("lu_s03_kiemtan_orchard_e", "green", 13675.0, 14265.0, 68.0, 240.0),
            ("lu_s03_north_redsoil_w", "laterite_dirt", 14265.0, 14560.0, -58.0, -8.5), ("lu_s03_north_redsoil_e", "laterite_dirt", 14265.0, 14560.0, 8.5, 58.0),
            ("lu_s03_north_orchard_w", "green", 14265.0, 14620.0, -240.0, -58.0), ("lu_s03_north_orchard_e", "green", 14265.0, 14620.0, 58.0, 240.0),
        )
    ] + list(rev62_lu)
    terrain_zones = [{"id": f"tz_s03_{i:03d}", "kind": str(tz.get("kind") or "orchard"), "points_xz": [[r2(p[0]), r2(p[1])] for p in (cor.map_geo_xz(float(q[0]), float(q[1])) for q in (tz.get("points_xz") or tz.get("polygon_xz") or []))]} for i, tz in enumerate((surf_km01.get("terrain_zones") or [])[:20]) if len(tz.get("points_xz") or tz.get("polygon_xz") or []) >= 3]
    horizons = [
        {"id": "horizon_seg03_km01_west", "band": "forest", "y_base": 44.0, "height_m": 96.0, "tile_m": 260.0, "haze_factor": 0.72, "points_xz": [list(map(r2, cor.xz(float(sv), -715.0))) for sv in range(13060, 15081, 200)]},
        {"id": "horizon_seg03_km01_east", "band": "forest", "y_base": 44.0, "height_m": 96.0, "tile_m": 260.0, "haze_factor": 0.72, "points_xz": [list(map(r2, cor.xz(float(sv), 715.0))) for sv in range(13060, 15081, 200)]},
        {"id": "horizon_seg03_km01_north", "band": "forest", "y_base": 52.0, "height_m": 108.0, "tile_m": 260.0, "haze_factor": 0.76, "points_xz": [list(map(r2, cor.xz(15095.0, float(lv)))) for lv in range(-715, 716, 238)]},
    ]
    return paved_lots, landuse_zones, terrain_zones, horizons


def build_survey_evidence_s03(dem_hf: dict[str, Any]) -> dict[str, Any]:
    sv_raw = json.load(open(SV_EV_PATH, "r", encoding="utf-8"))
    sat_refs = ["seg_03_km01_esri_z18.jpg", "seg_03_km01_esri_z18_rubber_daugiay.jpg", "metric_seg_03_km01.png", "surface_seg_03_km01.png"]
    return {"km01": build_km_survey_evidence(blueprint_path=BLUEPRINT_REL, streetview_dir=sv_raw["streetview_dir"], samples_spec=sv_raw["streetview_sha256_samples"], satellite_refs=sat_refs, sat_dir=SAT_DIR, geo_scouting_ref="_staging/geo/seg_03_ql20_langa_km01_real_geo.json", counts=sv_raw, vertical_profile_lock={"max_join_dy_m": 0.0, "connector_in_y_locked": True, "connector_in_y_m": ic.Y_START, "hammock_cafe_y_m": ic.Y_HAMMOCK, "kiemtan_fuel_y_m": ic.Y_FUEL, "kiemtan_market_y_m": ic.Y_MARKET, "connector_out_y_m": ic.Y_END, "streetview_slope_verified": True}, dem_source={"provider": "AWS Mapzen/Copernicus Terrarium 30m DEM (Street-View Vertical Lock)", "elev_min_m": float(dem_hf["elev_min_m"]), "elev_max_m": float(dem_hf["elev_max_m"])}, staging_archived=False, repo_root=REPO_ROOT)}


def sync_manifests_s03(cor: CorridorFrame, net: dict[str, Any], update_catalog: bool = True) -> dict[str, Any]:
    """Update route_manifest.json (and optionally data/route_manifests/rt01_saigon_dalat.json) to 14.38 km."""
    rc_x, rc_z = cor.xz(13300.0, 0.0); hc_x, hc_z = cor.xz(ic.S_HAMMOCK_M, ic.LAT_HAMMOCK_HERO)
    fx, fy, fz = net["fuel_lane_pos"]; mk_x, mk_z = cor.xz(ic.S_MARKET_M, ic.LAT_MARKET_HERO); ta_x, ta_z = cor.xz(14370.0, 0.0)
    zones_update = {
        "rung_cao_su_ql20": {"label_vi": "QL.20 - Rừng Cao Su Đồng Nai", "label_en": "QL.20 - Dong Nai Rubber Plantation", "sector_id": ic.SECTOR_ID, "s_m": 13300.0, "s_start": 13000.0, "s_end": 13680.0, "lateral_offset_m": 3.2, "speed_limit_kmh": 70, "selectable": False},
        "tram_xang_kiem_tan": {"label_vi": "Trạm Xăng Dầu Kiệm Tân", "label_en": "Kiem Tan Fuel Station", "sector_id": ic.SECTOR_ID, "s_m": ic.S_FUEL_M, "s_start": ic.S_FUEL_M, "s_end": ic.S_FUEL_M, "lateral_offset_m": 0.0, "speed_limit_kmh": 20, "selectable": False, "spawn_edge_id": "sr_kiemtan_fuel_apron", "edge_id": "sr_kiemtan_fuel_apron", "spawn_s_m": net["fuel_edge_s"], "edge_s_m": net["fuel_edge_s"], "spawn_pos": [fx, fy, fz], "spawn_forward": net["fuel_fwd"]},
        "pho_cho_kiem_tan": {"label_vi": "Phố Chợ Kiệm Tân (QL.20)", "label_en": "Kiem Tan Market Town (QL.20)", "sector_id": ic.SECTOR_ID, "s_m": 13720.0, "s_start": 13680.0, "s_end": 14260.0, "lateral_offset_m": 3.3, "speed_limit_kmh": 50, "selectable": True},
        "ql20_kiem_tan_north": {"label_vi": "QL.20 - Kiệm Tân Bắc", "label_en": "QL.20 - Kiem Tan North", "sector_id": ic.SECTOR_ID, "s_m": 14320.0, "s_start": 14260.0, "s_end": 14380.0, "lateral_offset_m": 3.2, "speed_limit_kmh": 60, "selectable": False},
    }
    pois_add = [
        {"id": "poi_rung_cao_su_ql20", "kind": "pass", "label_vi": "Rừng Cao Su Đồng Nai (QL.20)", "label_en": "Dong Nai Rubber Plantation (QL.20)", "s_m": 13300.0, "x": r2(rc_x), "z": r2(rc_z), "zone_id": "rung_cao_su_ql20"},
        {"id": "poi_ca_phe_vong_ql20", "kind": "landmark", "label_vi": "Quán Cà Phê Võng & Sạp Trái Cây QL.20", "label_en": "QL.20 Roadside Hammock Cafe & Fruit Stall", "s_m": ic.S_HAMMOCK_M, "x": r2(hc_x), "z": r2(hc_z), "zone_id": "rung_cao_su_ql20"},
        {"id": "poi_tram_xang_kiem_tan", "kind": "fuel", "label_vi": "Trạm Xăng Dầu Kiệm Tân", "label_en": "Kiem Tan Fuel Station", "s_m": ic.S_FUEL_M, "x": r2(fx), "z": r2(fz), "zone_id": "tram_xang_kiem_tan"},
        {"id": "poi_cho_kiem_tan", "kind": "landmark", "label_vi": "Nhà Lồng Chợ Kiệm Tân", "label_en": "Kiem Tan Market Hall", "s_m": ic.S_MARKET_M, "x": r2(mk_x), "z": r2(mk_z), "zone_id": "pho_cho_kiem_tan"},
        {"id": "poi_seg03_km01_turnaround", "kind": "terminal", "label_vi": "QL.20 Kiệm Tân Bắc (Quay Đầu Km 14.38)", "label_en": "QL.20 Kiem Tan North (Km 14.38 Turnaround)", "s_m": 14370.0, "x": r2(ta_x), "z": r2(ta_z), "zone_id": "ql20_kiem_tan_north"},
    ]
    cps_add = [{"x": r2(cor.xz(float(sv), 0.0)[0]), "y": r2(ic.y_ground(float(sv))), "z": r2(cor.xz(float(sv), 0.0)[1]), "width_m": r2(ic.width_at(float(sv))), "bank_deg": 0.0, "zone": "rung_cao_su_ql20" if sv < 13680 else ("pho_cho_kiem_tan" if sv < 14260 else "ql20_kiem_tan_north")} for sv in range(13020, 14381, 20)]
    sector_entry = {"id": ic.SECTOR_ID, "index": 3, "s_start_m": ic.S_START_M, "s_end_m": ic.S_END_M, "data_path": f"res://data/routes/rt01_saigon_dalat/sectors/{ic.SECTOR_ID}.json", "json_path": f"res://data/routes/rt01_saigon_dalat/sectors/{ic.SECTOR_ID}.json", "baked_path": f"res://assets/routes_baked/rt01_saigon_dalat/{ic.SECTOR_ID}.scn", "connector_in": net["connector_in"], "connector_out": net["connector_out"]}
    if update_catalog:
        return sync_route_manifests(ROUTE_MANIFEST_PATH, CATALOG_MANIFEST_PATH, sector_entry, DISPLAY_NAME_S03_KM01, ic.S_END_M, zones_update=zones_update, pois_replace_ids=("poi_seg02b_km05_turnaround", "poi_seg03_km01_turnaround"), pois_add=pois_add, control_points_replace_zones=("rung_cao_su_ql20", "tram_xang_kiem_tan", "pho_cho_kiem_tan", "ql20_kiem_tan_north"), control_points_add=cps_add, expected_selectable_zones=SELECTABLE_ZONES_9)
    rm = json.load(open(ROUTE_MANIFEST_PATH, "r", encoding="utf-8"))
    rm["zones"].update(zones_update)
    rep_p = {"poi_seg02b_km05_turnaround", "poi_seg03_km01_turnaround"} | {p["id"] for p in pois_add}
    rm["pois"] = [p for p in (rm.get("pois") or []) if p.get("id") not in rep_p] + pois_add
    rep_z = {"rung_cao_su_ql20", "tram_xang_kiem_tan", "pho_cho_kiem_tan", "ql20_kiem_tan_north"}
    rm["control_points"] = [cp for cp in (rm.get("control_points") or []) if cp.get("zone") not in rep_z] + cps_add
    rm["sectors"] = sorted([s for s in (rm.get("sectors") or []) if s.get("id") != ic.SECTOR_ID] + [sector_entry], key=lambda s: int(s.get("index", 0)))
    _atomic_write_json(ROUTE_MANIFEST_PATH, rm)
    return {"distance_km": round(ic.S_END_M / 1000.0, 2), "sectors_count": len(rm["sectors"]), "selectable_zones": sorted(k for k, v in rm["zones"].items() if v.get("selectable") is True), "pois_count": len(rm["pois"])}


def build_km01_sector_data() -> tuple[dict[str, Any], CorridorFrame, dict[str, Any], dict[str, Any], RoadClearanceIndex, RoadClearanceIndex]:
    """Build P2-fixed seg_03 Km 01 payload, CorridorFrame, meta & network (reused cleanly by Km 02!)."""
    geo_km01 = json.load(open(GEO_PATH, "r", encoding="utf-8"))
    surf_km01 = json.load(open(SURF_PATH, "r", encoding="utf-8"))
    rng = random.Random(20260216)

    cor, meta = ic.build_s03_corridor(geo_km01)
    net = ic.build_s03_network(cor, meta)
    road_idx, drivable_idx = RoadClearanceIndex(net["edges"], net["scenic_roads"], net["junction_aprons"]), RoadClearanceIndex(net["edges"], [], [])

    _berm_std = make_natural_horizon_berm_fn(start_lat_m=115.0, peak_lat_m=215.0, min_h=4.2, max_h=11.0, seed=16)
    _berm_wide = make_natural_horizon_berm_fn(start_lat_m=185.0, peak_lat_m=285.0, min_h=4.2, max_h=11.0, seed=16)

    _s03_berm_fn = lambda sm, lm: (
        (lambda sv: (
            next(((1.0 - smoothstep(28.0, 58.0, d)) * float(_berm_wide(sv, lm)) + smoothstep(28.0, 58.0, d) * float(_berm_std(sv, lm))
                  for ctr in (ic.S_FARM_W, ic.S_FARM_E, ic.S_PHUCNHAC_W, ic.S_XROAD_M, ic.S_BACHLAM_E) if (d := abs(sv - ctr)) < 58.0),
                 ((1.0 - smoothstep(14330.0, 14370.0, sv)) * float(_berm_std(sv, lm)) + smoothstep(14330.0, 14370.0, sv) * float(_berm_wide(sv, lm))) if sv >= 14330.0 else float(_berm_std(sv, lm)))
        ))(float(sm))
    )

    _s_ovr = lambda sm, lm: ic.S_END_M if (sm > ic.S_END_M and sm <= 14455.0 and abs(lm) <= 44.0) else clamp(sm, ic.S_START_M, ic.S_END_M + 180.0)
    bbox_xz, dem_hf = build_dem_heightfield(cor, ic.S_START_M, ic.S_END_M, berm_fn=_s03_berm_fn, lat_margin_m=320.0, s_pad_m=180.0, nx=140, nz=140, road_drop_m=0.14, water_y_m=ic.WATER_Y_M, clamp_berm_inner_lat_m=115.0, s_override_fn=_s_ovr, outer_berm_enabled=False)
    dem_y_fn = lambda x, z: cor.sample_dem_y(x, z, berm_fn=_s03_berm_fn, road_drop_m=0.14, clamp_berm_inner_lat_m=115.0, s_override_fn=_s_ovr)

    heroes, hero_obbs = build_s03_heroes(cor, net)
    buildings, rev62_fol, rev62_props, rev62_lu, bldg_obbs = build_s03_buildings(cor, geo_km01, road_idx, drivable_idx, hero_obbs, net, dem_y_fn, rng)
    paved_lots, landuse_zones, terrain_zones, horizons = build_s03_surfaces_and_horizons(cor, surf_km01, road_idx, rev62_lu)
    all_lot_polys = [(lt.get("flat_terrace") is True, [(float(p[0]), float(p[-1])) for p in (lt.get("points_xz") or ())]) for lt in paved_lots if len(lt.get("points_xz") or ()) >= 3]
    foliage = build_s03_foliage(cor, road_idx, bldg_obbs, rev62_fol, all_lot_polys, dem_y_fn, rng)
    props, wires, fences = build_s03_props_wires_fences(cor, road_idx, bldg_obbs, buildings, net, rev62_props, dem_y_fn, rng)

    sector_payload: dict[str, Any] = {
        "sector_id": ic.SECTOR_ID, "route_id": "rt01_saigon_dalat", "format_version": 2, "seam_audit_version": 2,
        "stage": "stage_1_ql20_kiem_tan", "index": 3, "s_start_m": ic.S_START_M, "s_end_m": ic.S_END_M,
        "total_length_m": ic.SEG_LEN_M, "water_y_m": ic.WATER_Y_M, "origin_gps": geo_km01["origin_gps"],
        "bbox_metric_xz": bbox_xz, "connector_in": net["connector_in"], "connector_out": net["connector_out"],
        "survey_evidence": build_survey_evidence_s03(dem_hf),
        "road_graph": {"nodes": net["nodes"], "edges": net["edges"], "sector_connectors": {"in": net["connector_in"], "out": net["connector_out"]}},
        "junction_aprons": net["junction_aprons"], "dem_heightfield": dem_hf,
        "river_polygons": [], "bridge_spans": [], "retaining_walls": [], "guardrail_spans": [],
        "hero_placements": heroes, "hero_pois": heroes, "buildings": buildings, "foliage": foliage,
        "verge_clutter": make_verge_clutter_config(density_scale=0.82, vis_range_m=92.0, max_instances=1500),
        "props": props, "interact_zones": net["interact_zones"], "median_planters": False,
        "median_breaks": net["median_breaks"], "crosswalks": net["crosswalks"], "overhead_wires": wires, "fences": fences,
        "road_details": {"lane_arrows": [], "stop_lines": [], "box_junctions": [], "bay_markings": [], "storm_grates": []},
        "city_blocks": [], "treeline_curtains": [], "landuse_zones": landuse_zones, "terrain_zones": terrain_zones,
        "paved_lots": paved_lots, "scenic_roads": net["scenic_roads"], "horizon_25d_ribbons": horizons,
    }
    shrub_bad = [f for f in foliage if str(f.get("asset") or "").startswith("shrub_") and any(_dist_to_poly_xz(float(f["pos"][0]), float(f["pos"][2]), fp) < (1.5 if is_ft else 1.2) for is_ft, fp in all_lot_polys)]
    assert not shrub_bad, f"Shrub(s) too close to paved_lots: {len(shrub_bad)}"
    return sector_payload, cor, meta, net, road_idx, drivable_idx


def main() -> int:
    seg03_only = "--seg03-only" in sys.argv[1:]
    sector_payload, cor, _, net, road_idx, drivable_idx = build_km01_sector_data()
    heroes, buildings, foliage, props = sector_payload["hero_placements"], sector_payload["buildings"], sector_payload["foliage"], sector_payload["props"]
    paved_lots, landuse_zones, wires, horizons = sector_payload["paved_lots"], sector_payload["landuse_zones"], sector_payload["overhead_wires"], sector_payload["horizon_25d_ribbons"]

    audit_res = validate_sector_payload(sector_payload, road_idx=road_idx, corridor=cor, y_fn=ic.y_ground, max_step_m=0.015, min_turn_radius_m=21.5, min_foliage_sw_clearance_m=0.10, max_dem_poke_m=-0.02)
    max_grade, g_eid, g_s = _max_mainline_grade_pct(net["edges"])
    assert max_grade <= 4.5, f"Mainline 10m chord grade {max_grade}% > 4.5% at {g_eid} s={g_s}m!"
    req_7 = {"tree_vn_rubber_single", "forest_vn_rubber_row_3t", "hero_kiem_tan_market_hall", "hero_ql20_hammock_cafe_stall", "hero_kiem_tan_fuel_station", "hero_ql20_kiemtan_qcvn_gantry", "kit_vn_ql20_fruit_stall_canopy"}
    used = {str(it.get("asset") or "") for k in ("hero_placements", "buildings", "foliage", "props") for it in sector_payload[k]}
    assert not (req_7 - used), f"Missing Stage 15 asset(s): {sorted(req_7 - used)}"
    assert not audit_text_neutrality_and_emoji(json.dumps(sector_payload, ensure_ascii=False)), "Neutrality/Emoji violation!"
    b3_near = [b["asset"] for b in buildings if "belt3" in str(b.get("asset") or "") and drivable_idx.min_clearance(float(b["pos"][0]), float(b["pos"][2])) < 108.0]
    assert not b3_near, f"Belt-3 asset(s) too close (<108m): {b3_near[:5]}"

    text_out = json.dumps(sector_payload, ensure_ascii=False, separators=(",", ":")) + "\n"
    os.makedirs(os.path.dirname(SEG03_JSON_PATH), exist_ok=True)
    with open(SEG03_JSON_PATH, "w", encoding="utf-8", newline="\n") as f:
        f.write(text_out)

    audit_s2b = None if seg03_only else retire_seg02b_km05_frontier()
    man_res = sync_manifests_s03(cor, net, update_catalog=not seg03_only)
    b1, b2, b3 = (sum(1 for b in buildings if int(b.get("belt", 1)) == k) for k in (1, 2, 3))
    veh_cnt = sum(1 for p in props if any(k in str(p.get("asset") or "") for k in ("motorbike_row", "parking_car", "parking_suv", "parked_")))
    n_rub_s = sum(1 for f in foliage if f.get("asset") == "tree_vn_rubber_single")
    n_rub_r = sum(1 for f in foliage if f.get("asset") == "forest_vn_rubber_row_3t")
    n_roof = sum(1 for p in props if p.get("asset") == "prop_vn_rooftop_tank_ac_cluster")
    c_out = net["connector_out"]
    s2b_msg = "skipped (--seg03-only)" if audit_s2b is None else f"overlaps={audit_s2b['overlap_count']} apron_issues={audit_s2b['apron_issue_count']} max_step={audit_s2b['max_step_m']:.4f}m"
    print(f"[OK] Wrote {SEG03_JSON_PATH} ({len(text_out.encode('utf-8')) / 1024.0:.1f} KB, 1.38 km)\n"
          f"     connector_out n_ml_14380: pos={c_out['pos']} tan={c_out['tangent']} yaw={c_out['yaw_rad']} ({c_out['yaw_deg']}deg)\n"
          f"     max_grade={max_grade:.2f}% ({g_eid} s={g_s}m) | rubber_single={n_rub_s} | rubber_row_3t={n_rub_r} | rooftops={n_roof}\n"
          f"     edges={len(net['edges'])} aprons={len(net['junction_aprons'])} scenic={len(net['scenic_roads'])} interacts={len(net['interact_zones'])}\n"
          f"     heroes={len(heroes)} bldg={len(buildings)} (B1={b1}/B2={b2}/B3={b3}) fol={len(foliage)} props={len(props)} (veh={veh_cnt}, TL={audit_res['traffic_lights']})\n"
          f"     lots={len(paved_lots)} landuse={len(landuse_zones)} wires={len(wires)} horizons={len(horizons)} unique_GLBs={audit_res['unique_assets']}\n"
          f"     seg_03 audit: overlaps={audit_res['overlap_count']} apron_issues={audit_res['apron_issue_count']} max_step={audit_res['max_step_m']:.4f}m dem_poke={audit_res['max_dem_poke']:+.3f}m\n"
          f"     seg_02b retire audit: {s2b_msg}\n"
          f"     manifests: {man_res['distance_km']} km | sectors={man_res['sectors_count']} | selectable={len(man_res['selectable_zones'])} | pois={man_res['pois_count']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
