#!/usr/bin/env python3
"""Stage D Builder — seg_04_tanphu_madagui Km 02: Ranh Gioi Lam Dong & Madagui (v0.2.22).

Extends Sector 5 seamlessly from Km 01 (n_ml_19100, s = 17,520 -> 20,760 m, total rt01 = 20.76 km):
  - Preserves 100% of Km 01 (17,520..19,100 m) & survey_evidence.km01 while retiring Km 01 turnaround
  - Cua Ngo Ranh Gioi Lam Dong border gantry (s = 19,165 m) + tall bamboo & rainforest gateway
  - Cau Da Huoai (40.6 m span) over Suoi Da Guoi (mossy_rip_rap, reeds/hyacinth & granite boulders)
  - TT. Madaguoi (Duong Hung Vuong) contiguous shophouses, snapped OSM side streets & curved urban ribbons
  - LIVE Tram Xang Dau Madagui (FuelPadTrigger fuel_madagui_ql20, flat forecourt & clear drive-through lane)
  - Nga Ba DT.721 (4-lane divided Fishbone arterial, QCVN BEFORE traffic lights, 100% secular park corner)
  - Ho Canh Quan Ma Da Guoi (mossy_rip_rap lake, concrete promenade, white rail, palms & reeds)
  - Cong Rung Sinh Thai Madagui + LIVE Tram Dung Chan Madagui (+6h RestBayTrigger rest_madagui_ql20)
  - Selectable Spawn Zone #13 madagui + locked connector_out n_ml_20760 facing foot of Deo Chuoi.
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

import build_seg04_km01 as km01
import build_seg04_km02_corridor as k2c
import v0215_rev64_overhaul as v0215
import v0218_pole_wire_overhaul as v0218
from corridor_kit.clearance import FacadeDiversityTracker, RoadClearanceIndex, obb_corners_xz, obb_overlap_sat, point_in_polygon_xz
from corridor_kit.geometry import CorridorFrame, clamp, r2, wrap_pi
from corridor_kit.packaging import (
    _atomic_write_json, audit_text_neutrality_and_emoji, build_km_survey_evidence,
    load_sector_prefix_and_strip_frontier, sync_route_manifests, validate_sector_payload,
)
from corridor_kit.scenery import (
    VN_COACH_TINTS, VN_TRUCK_TINTS, build_open_lot_horizon_breakers, build_synced_pole_wire_run,
    fill_belt1_contiguous_frontage, fill_belt23_sightlines, make_qcvn_traffic_light, make_verge_clutter_config,
    pick_parked_car_type_and_tint, place_organic_foliage, place_real_footprints, scatter_vn_street_clutter,
)

GEO_KM02_PATH = os.path.join(REPO_ROOT, "_staging", "geo", "seg_04_tanphu_madagui_km02_real_geo.json")
SURF_KM02_PATH = os.path.join(REPO_ROOT, "_staging", "geo", "seg_04_km02_surface_proposals.json")
SV_EV_KM02_PATH = os.path.join(REPO_ROOT, "_staging", "geo", "seg_04_km02_sv_evidence.json")
SAT_DIR = os.path.join(REPO_ROOT, "_staging", "geo", "satellite")
BLUEPRINT_KM02_REL = "docs/studio/blueprints/seg_04_km02_streetview_blueprint.md"

SEG04_JSON_PATH, ROUTE_MANIFEST_PATH, CATALOG_MANIFEST_PATH = km01.SEG04_JSON_PATH, km01.ROUTE_MANIFEST_PATH, km01.CATALOG_MANIFEST_PATH
DISPLAY_NAME_VI, DISPLAY_NAME_EN = "TP.HCM -> Dầu Giây -> Tân Phú -> Madagui", "HCMC -> Dau Giay -> Tan Phu -> Madagui"
SELECTABLE_ZONES_13 = (*km01.SELECTABLE_ZONES_12, "madagui")

ASSET_FOOTPRINTS: dict[str, tuple[float, float]] = {
    **km01.ASSET_FOOTPRINTS,
    "hero_madagui_lamdong_border_gantry": (18.2, 2.4), "hero_madagui_fuel_station": (24.0, 15.0),
    "hero_madagui_eco_forest_gate": (18.0, 6.0), "hero_madagui_rest_stop": (28.0, 15.5),
    "tree_vn_bamboo_clump_tall": (7.6, 7.6), "forest_vn_rainforest_canopy_3t": (14.4, 12.4),
    "forest_vn_macro_jungle_carpet": (42.0, 36.0), "shrub_vn_pass_verge_ferns_strip": (9.5, 2.6),
    "prop_vn_granite_roadside_boulder": (6.4, 11.2),
}
POOLS_MADAGUI, FLAT_ROOFTOP_SLABS = km01.POOLS_TANPHU, km01.FLAT_ROOFTOP_SLABS


def _ribbon(cor: CorridorFrame, s0: float, s1: float, l0: float, l1: float, step: float = 14.0) -> list[list[float]]:
    n = max(1, int(math.ceil(abs(s1 - s0) / max(step, 2.0))))
    ss = [s0 + (s1 - s0) * (k / float(n)) for k in range(n + 1)]
    return [list(map(r2, cor.xz(sv, l0))) for sv in ss] + [list(map(r2, cor.xz(sv, l1))) for sv in reversed(ss)]


def load_clean_km01_prefix() -> tuple[dict[str, Any], list[list[list[float]]]]:
    """Idempotently extract locked seg_04 Km 01 prefix & strip temporary Km 01 north frontier items."""
    p1 = load_sector_prefix_and_strip_frontier(
        SEG04_JSON_PATH, retire_edge_ids=("km01_seg04_turnaround_loop",),
        retire_apron_ids=("apron_s04_km01_turnaround_in", "apron_s04_km01_turnaround_out"),
        retire_interact_ids=("turnaround_seg04_km01",), strip_barrier_stub_edges=("ml_ql20_s04_tanphu_north",),
        retire_scenic_ids=("scenic_s04_km01_ql20_madagui_cont",),
        retire_horizon_ids=("horizon_seg04_km01_west", "horizon_seg04_km01_east", "horizon_seg04_km01_north"),
    )
    for key in ("junction_aprons", "scenic_roads", "hero_placements", "buildings", "foliage", "props", "interact_zones", "crosswalks", "overhead_wires", "fences", "landuse_zones", "terrain_zones", "paved_lots", "river_polygons", "bridge_spans", "retaining_walls", "guardrail_spans"):
        p1[key] = [it for it in (p1.get(key) or []) if isinstance(it, dict) and it.get("km_tag") == "km01"]
    rg = p1["road_graph"]
    rg["edges"] = [e for e in (rg.get("edges") or []) if e.get("km_tag") == "km01"]
    kept_n_ids = {str(e[k]) for e in rg["edges"] for k in ("from", "to")}
    rg["nodes"] = [n for n in (rg.get("nodes") or []) if n.get("km_tag") == "km01" and str(n.get("id")) in kept_n_ids]
    p1["horizon_25d_ribbons"] = []
    assert "km01" in (p1.get("survey_evidence") or {}), "Missing survey_evidence.km01 in seg_04 prefix!"
    p1["survey_evidence"] = {"km01": p1["survey_evidence"]["km01"]}

    ox, _, oz = (float(v) for v in k2c.CONNECTOR_KM01_OUT["pos"]); tx, _, tz = (float(v) for v in k2c.CONNECTOR_KM01_OUT["tangent"])
    _ds = lambda x, z: (x - ox) * tx + (z - oz) * tz
    for key in ("props", "buildings", "foliage"):
        p1[key] = [it for it in p1[key] if _ds(float(it["pos"][0]), float(it["pos"][2])) <= 8.0]
    p1["overhead_wires"] = [w for w in p1["overhead_wires"] if max(_ds(float(w["p0"][0]), float(w["p0"][2])), _ds(float(w["p1"][0]), float(w["p1"][2]))) <= 8.0]
    p1["paved_lots"] = [lt for lt in p1["paved_lots"] if max(_ds(float(p[0]), float(p[-1])) for p in (lt.get("points_xz") or [[ox, oz]])) <= 8.0]

    e_by_id = {str(e["id"]): e for e in rg["edges"]}
    km01_ml_cps = [list(e_by_id[eid]["control_points"]) for eid in ("ml_ql20_s04_tanphu_orchards", "ml_ql20_s04_tanphu_market", "ml_ql20_s04_nga_ba_talai", "ml_ql20_s04_tanphu_north")]
    cor_k1 = CorridorFrame.from_control_points(k2c.S_SEC_START_M, km01_ml_cps, k2c.y_ground_full, width_m=k2c.W_QL20, step_m=2.0)
    p1["landuse_zones"] = [lu for lu in p1["landuse_zones"] if not str(lu.get("id", "")).startswith("lu_s04_north_")]
    for lid, grp, l0, l1 in (("lu_s04_north_hills_w", "green", -320.0, -7.8), ("lu_s04_north_hills_e", "green", 7.8, 320.0)):
        p1["landuse_zones"].append({"id": lid, "kind": grp, "group": grp, "polygon_xz": _ribbon(cor_k1, 18950.0, 19100.0, l0, l1, step=20.0), "km_tag": "km01"})
    return p1, km01_ml_cps


def _clear_water(wx: float, wz: float, margin_m: float, water_polys: list[list[tuple[float, float]]]) -> bool:
    return all(not point_in_polygon_xz(wx, wz, wp) and k2c.dist_to_poly_xz(wx, wz, wp) >= margin_m for wp in water_polys)


def _try_bldg(buildings: list[dict[str, Any]], obbs: list[list[tuple[float, float]]], road_idx: RoadClearanceIndex, water_polys: list[list[tuple[float, float]]], cor: CorridorFrame, dem_y_fn: Any, asset: str, wx: float, wz: float, yaw_b: float, belt: int, rng: random.Random, min_road: float = 3.2, pad_bldg: float = 1.2, sc: float = 1.0, y_ovr: float | None = None, no_ground_snap: bool = False) -> bool:
    bw, bd = ASSET_FOOTPRINTS.get(asset, (10.0, 11.0))
    if not _clear_water(wx, wz, max(bw, bd) * sc * 0.52 + 4.5, water_polys): return False
    if not road_idx.obb_clear(wx, wz, bw * sc, bd * sc, yaw_b, min_gap_m=min_road) or (belt == 1 and not road_idx.obb_sidewalk_clear(wx, wz, bw * sc, bd * sc, yaw_b, 0.5)): return False
    obb = obb_corners_xz(wx, wz, bw * sc, bd * sc, yaw_b)
    if any(obb_overlap_sat(obb, prev, pad=pad_bldg) for prev in obbs): return False
    sm, lm = cor.to_slat(wx, wz); g_vals = [float(dem_y_fn(px, pz)) for px, pz in [(wx, wz)] + obb]
    y_seat = float(y_ovr) if y_ovr is not None else ((min(g_vals) - 0.12) if belt >= 2 else (max(g_vals) - 0.05))
    obbs.append(obb)
    ent: dict[str, Any] = {"asset": asset, "asset_type": asset, "pos": [r2(wx), r2(y_seat), r2(wz)], "yaw_rad": round(wrap_pi(yaw_b), 4), "s_m": r2(sm), "lateral_m": r2(lm), "belt": belt, "use_detail_normal": True, "scale": [r2(sc), r2(sc), r2(sc)], "tint_rgb": [round(rng.uniform(0.87, 1.06), 2) for _ in range(3)], "km_tag": "km02"}
    if no_ground_snap: ent["no_ground_snap"] = True
    buildings.append(ent); return True


def build_km02_buildings(cor: CorridorFrame, geo_km02: dict[str, Any], road_idx: RoadClearanceIndex, drivable_idx: RoadClearanceIndex, hero_obbs: list[list[tuple[float, float]]], net: dict[str, Any], dem_y_fn: Any, rng: random.Random) -> tuple[list[dict[str, Any]], list[dict[str, Any]], list[dict[str, Any]], list[dict[str, Any]], list[list[tuple[float, float]]]]:
    """Build TT. Madaguoi contiguous shophouses, secular opposite-fuel facades, DT.721 Fishbone, Overture & Belt 2-3."""
    rpolys = net["river_polygons"]; water_polys = [[(float(p[0]), float(p[-1])) for p in rp["points_xz"]] for rp in rpolys]
    placed_obbs, buildings = list(hero_obbs), []
    bldg_ex = [(19145.0, 19190.0, -24.0, 24.0), (19268.0, 19396.0, -200.0, 200.0), (20246.0, 20384.0, 6.0, 52.0), (20378.0, 20446.0, -34.0, 34.0), (20440.0, 20638.0, -165.0, -6.0), (20504.0, 20672.0, 6.0, 54.0), (20725.0, 20960.0, -70.0, 70.0)]

    # Secular pitched-roof/windowed corners & opposite-fuel facades (omitting church; 0 blank sand gable walls!)
    for sv, lv, ast in (
        (19406.0, -17.6, "kit_vn_corner_cafe"), (19406.0, 17.4, "kit_vn_ql20_shophouse_row_a"),
        (19504.0, -17.6, "kit_vn_corner_cafe"), (20252.0, -17.6, "kit_vn_ql20_shophouse_row_b"),
        (20252.0, 17.6, "kit_vn_corner_cafe"), (20296.0, -17.8, "kit_vn_ql20_shophouse_row_a"),
        (20320.0, -17.8, "kit_vn_house_2f_thai_roof"), (20344.0, -17.8, "kit_vn_corner_cafe"),
        (19212.0, -21.0, "kit_vn_house_2f_thai_roof"), (19238.0, 22.0, "kit_vn_shophouse_1f_tin"), (19268.0, -21.5, "kit_vn_eatery_com_binh_dan"),
        (20686.0, 20.5, "kit_vn_house_2f_thai_roof"), (20710.0, 21.0, "kit_vn_bienhoa_shop_striped_awning"),
    ):
        wx, wz = cor.xz(sv, lv)
        _try_bldg(buildings, placed_obbs, road_idx, water_polys, cor, dem_y_fn, ast, wx, wz, wrap_pi(cor.yaw_at(sv) + (1 if lv < 0 else -1) * math.pi * 0.5), 1, rng, min_road=2.6, pad_bldg=0.45)

    # Tight contiguous vibrant QL.20 market-town frontage (>=70% open-front pitched-roof row_a/b, 6m lively sidewalk!)
    buildings.extend(fill_belt1_contiguous_frontage(cor, road_idx, placed_obbs, rng, s_range=(19398.0, 20270.0), sides=(-1, 1), lat_range=(17.0, 19.8), step_m=21.2, max_count=72, pool=km01.QL20_TOWN_ROW_POOL, river_polygons=rpolys, interact_zones=net["interact_zones"], exclusions=bldg_ex, asset_footprints=ASSET_FOOTPRINTS, min_road_gap=2.5, min_sw_gap=0.5, min_interact_gap=18.0, pad_bldg=0.45, scale_range=(0.98, 1.03), dem_y_fn=dem_y_fn))

    raw_fps = sorted((geo_km02.get("building_footprints") or {}).get("buildings") or [], key=lambda f: -float(f.get("area_m2", 0.0)))
    bins, balanced_fps = {}, []
    for fp in raw_fps:
        wx, wz = cor.map_geo_xz(float(fp["cx"]), float(fp["cz"])); sm, lm = cor.to_slat(wx, wz)
        if 19405.0 <= sm <= 20715.0 and 24.0 <= abs(lm) <= 118.0 and _clear_water(wx, wz, 14.0, water_polys):
            bk = (int(sm // 72.0), -1 if lm < 0 else 1, 2)
            if bins.get(bk, 0) < 3: bins[bk] = bins.get(bk, 0) + 1; balanced_fps.append(fp)
    b2_pools = {**POOLS_MADAGUI, "large": ("kit_vn_belt2_neighborhood_block", "kit_vn_house_2f_thai_roof", "kit_vn_eatery_com_binh_dan")}
    buildings.extend(place_real_footprints(cor, balanced_fps, road_idx, placed_obbs, ASSET_FOOTPRINTS, b2_pools, rng, s_range=(19405.0, 20715.0), lat_range=(24.0, 118.0), exclusions=bldg_ex, min_road_gap=3.2, pad_bldg=1.2, diversity_tracker=FacadeDiversityTracker(window=2), d_yaw=cor.d_yaw, belt1_max_lat=32.0, belt2_max_lat=104.0, dem_y_fn=dem_y_fn))

    fb_pool = ("kit_vn_house_2f_thai_roof", "kit_vn_eatery_com_binh_dan", "kit_vn_bienhoa_shop_striped_awning", "kit_vn_corner_cafe", "kit_vn_shophouse_1f_tin")
    for di, dist_m in enumerate((30.0, 54.0, 78.0, 102.0, 126.0, 150.0)):
        wx, wz = cor.xz(k2c.S_DT721_M - 17.5, -dist_m)
        _try_bldg(buildings, placed_obbs, road_idx, water_polys, cor, dem_y_fn, fb_pool[di % len(fb_pool)], wx, wz, wrap_pi(cor.yaw_at(k2c.S_DT721_M) + math.pi), 2, rng, min_road=2.6, pad_bldg=1.0)
    for sj, side, dists in ((k2c.S_LEHONGPHONG_W, -1, (30.0, 54.0, 76.0)), (k2c.S_TRANBINHTRONG_W, -1, (30.0, 54.0)), (k2c.S_PHANCHUTRINH_W, -1, (30.0, 54.0)), (k2c.S_NGUYENDU_W, -1, (30.0, 54.0)), (k2c.S_PHUNGHUNG_E, 1, (30.0, 54.0)), (k2c.S_TRANHUNGDAO_W, -1, (32.0, 58.0))):
        for di, dist_m in enumerate(dists):
            for s_off in (-12.5, 12.5):
                wx, wz = cor.xz(sj + s_off, float(side) * dist_m)
                _try_bldg(buildings, placed_obbs, road_idx, water_polys, cor, dem_y_fn, fb_pool[(di + (1 if s_off > 0 else 0)) % len(fb_pool)], wx, wz, wrap_pi(cor.yaw_at(sj) + (0.0 if s_off > 0 else math.pi)), 2, rng, min_road=2.6, pad_bldg=1.0)

    for sv_f, lv_f in ((19620.0, -162.0), (19850.0, 168.0), (20120.0, -172.0), (20340.0, 174.0)):
        wx, wz = cor.xz(sv_f, lv_f)
        if drivable_idx.min_clearance(wx, wz) >= 115.0:
            _try_bldg(buildings, placed_obbs, road_idx, water_polys, cor, dem_y_fn, "kit_vn_midrise_cluster_6f", wx, wz, cor.yaw_at(sv_f), 3, rng, min_road=24.0, pad_bldg=3.5)
    for sv_g, lv_g, sc_g, dyw in ((19210.0, -148.0, 1.24, 0.4), (19255.0, 144.0, 1.20, -0.5), (20525.0, -178.0, 1.32, 0.6), (20685.0, 146.0, 1.28, -0.4)):
        wx, wz = cor.xz(sv_g, lv_g)
        _try_bldg(buildings, placed_obbs, road_idx, water_polys, cor, dem_y_fn, "kit_vn_granite_boulder_cluster", wx, wz, wrap_pi(cor.yaw_at(sv_g) + dyw), 3, rng, min_road=48.0, pad_bldg=2.5, sc=sc_g, no_ground_snap=True)

    rev62_fol, rev62_props, rev62_lu = [], [], []
    for s_rng, zmode in (((19108.0, 19392.0), "river"), ((19398.0, 20258.0), "mixed"), ((20265.0, 20820.0), "river")):
        b23 = fill_belt23_sightlines(cor, road_idx, placed_obbs, rng, s_range=s_rng, zone_mode=zmode, sides=(-1, 1), max_gap_m=52.0, belt2_lat_range=(48.0, 94.0), belt3_lat_range=(114.0, 165.0), river_polygons=rpolys, exclusions=bldg_ex, asset_footprints=ASSET_FOOTPRINTS, min_road_gap=4.4, pad_bldg=1.8, dem_y_fn=dem_y_fn)
        buildings.extend(b23["buildings"]); rev62_fol.extend(b23["foliage"])
        ob = build_open_lot_horizon_breakers(cor, road_idx, placed_obbs, rng, s_range=s_rng, sides=(-1, 1), river_polygons=rpolys, exclusions=bldg_ex, grove_spacing_m=64.0, landuse_spacing_m=76.0, fg_prop_spacing_m=76.0, include_pylons=True, dem_y_fn=dem_y_fn, asset_footprints=ASSET_FOOTPRINTS)
        buildings.extend([b for b in ob["buildings"] if "lot_fence" not in str(b.get("asset") or "") and "yard_fence" not in str(b.get("asset") or "")])
        rev62_fol.extend(ob["foliage"]); rev62_props.extend(ob["props"]); rev62_lu.extend(ob["landuse_zones"])

    clean_bldgs, ql20_idx = [], 0
    for b in buildings:
        bx, _, bz = (float(v) for v in b["pos"]); asset = str(b.get("asset") or "")
        if not _clear_water(bx, bz, 6.0, water_polys): continue
        sm_b, lm_b = cor.to_slat(bx, bz)
        if "belt3" in asset and drivable_idx.min_clearance(bx, bz) < 110.0: b["asset"] = b["asset_type"] = "kit_vn_belt2_neighborhood_block"; b["belt"] = 2
        if abs(lm_b) > 34.0 and int(b.get("belt", 1)) < 2: b["belt"] = 2
        if asset in km01.QL20_ROW_ASSETS: b["tint_rgb"] = list(km01.BRIGHT_QL20_TINTS[ql20_idx % len(km01.BRIGHT_QL20_TINTS)]); ql20_idx += 1
        if int(b.get("belt", 1)) == 1 and asset != "kit_vn_granite_boulder_cluster":
            cx, cz = cor.xz(clamp(sm_b, k2c.S_KM02_START_M, k2c.S_END_M), 0.0); vx, vz = cx - bx, cz - bz; vl, yw = math.hypot(vx, vz) or 1.0, float(b.get("yaw_rad", 0.0))
            if (math.sin(yw) * vx + math.cos(yw) * vz) / vl < 0.0: b["yaw_rad"] = round(wrap_pi(yw + math.pi), 4)
        b["km_tag"] = "km02"; clean_bldgs.append(b)
    for lst in (rev62_fol, rev62_props, rev62_lu):
        for it in lst:
            it["km_tag"] = "km02"
            if abs(float(it.get("lateral_m", 0.0))) > 38.0 and int(it.get("belt", 1)) < 2: it["belt"] = 2

    all_obbs = list(hero_obbs) + [obb_corners_xz(float(b["pos"][0]), float(b["pos"][2]), ASSET_FOOTPRINTS.get(str(b.get("asset") or ""), (10.0, 11.0))[0] * float(b["scale"][0]), ASSET_FOOTPRINTS.get(str(b.get("asset") or ""), (10.0, 11.0))[1] * float(b["scale"][0]), float(b["yaw_rad"])) for b in clean_bldgs]
    return clean_bldgs, rev62_fol, rev62_props, rev62_lu, all_obbs


def build_km02_foliage(cor: CorridorFrame, road_idx: RoadClearanceIndex, bldg_obbs: list[list[tuple[float, float]]], net: dict[str, Any], rev62_fol: list[dict[str, Any]], all_lot_records: list[tuple[bool, float | None, list[tuple[float, float]]]], all_urb_polys: list[list[tuple[float, float]]], pole_lamp_tl_pts: list[tuple[float, float]], veh_pts: list[tuple[float, float]], dem_y_fn: Any, rng: random.Random) -> list[dict[str, Any]]:
    """Build Madagui tall bamboo, interlocking macro jungle carpets, verge ferns, >=32 town shade trees & palms."""
    all_lot_polys = [(ft, poly) for ft, _, poly in all_lot_records]
    water_polys = [[(float(p[0]), float(p[-1])) for p in rp["points_xz"]] for rp in net["river_polygons"]]
    groves = {"forest_vn_hill_grove", "forest_vn_bamboo_grove", "kit_vn_riverbank_treeline_grove", "forest_vn_rainforest_canopy_3t", "forest_vn_macro_jungle_carpet"}
    cands, fol_out, grove_obbs, macro_pts = [], [f for f in rev62_fol if _clear_water(float(f["pos"][0]), float(f["pos"][2]), 9.5 if str(f.get("asset") or "") in groves else 6.0, water_polys)], [], []
    _rain_tint = lambda: [round(rng.uniform(0.78, 1.10), 2), round(rng.uniform(0.86, 1.14), 2), round(rng.uniform(0.76, 1.00), 2)]

    def _try_rainforest(s_v: float, lat_v: float, sc_lo: float, sc_hi: float, ast_f: str = "forest_vn_rainforest_canopy_3t") -> None:
        wx, wz = cor.xz(s_v, lat_v)
        if not _clear_water(wx, wz, 9.5, water_polys): return
        sc, yw = round(rng.uniform(sc_lo, sc_hi), 2), round(rng.uniform(-math.pi, math.pi), 3)
        if not road_idx.obb_clear(wx, wz, 14.0 * sc, 12.0 * sc, yw, min_gap_m=4.5) or road_idx.min_sidewalk_clearance(wx, wz) < 3.0: return
        obb = obb_corners_xz(wx, wz, 13.6 * sc, 11.6 * sc, yw)
        if any(obb_overlap_sat(obb, bo, pad=1.2) for bo in bldg_obbs) or any(obb_overlap_sat(obb, go, pad=0.4) for go in grove_obbs): return
        grove_obbs.append(obb)
        fol_out.append({"asset": ast_f, "asset_type": ast_f, "pos": [r2(wx), r2(float(dem_y_fn(wx, wz)) - 0.18), r2(wz)], "yaw_rad": yw, "tilt_x_deg": round(rng.uniform(-1.0, 1.0), 2), "tilt_z_deg": round(rng.uniform(-1.0, 1.0), 2), "scale": [sc, round(clamp(sc * rng.uniform(0.95, 1.12), 0.90, 1.44), 2), sc], "tint_rgb": _rain_tint(), "s_m": r2(s_v), "lateral_m": r2(lat_v), "belt": 2 if abs(lat_v) < 88.0 else 3, "km_tag": "km02"})

    def _try_macro_carpet(s_v: float, lat_v: float, sc_lo: float = 0.94, sc_hi: float = 1.18, min_sep: float = 28.0) -> None:
        wx, wz = cor.xz(s_v, lat_v)
        if not _clear_water(wx, wz, 14.5, water_polys) or any(k2c.dist_to_poly_xz(wx, wz, fp) < 9.0 for _, fp in all_lot_polys): return
        if any(math.hypot(wx - mx, wz - mz) < min_sep for mx, mz in macro_pts): return
        sc, yw = round(rng.uniform(sc_lo, sc_hi), 2), round(rng.uniform(-math.pi, math.pi), 3)
        if road_idx.min_clearance(wx, wz) < 20.0 or not road_idx.obb_clear(wx, wz, 28.0 * sc, 24.0 * sc, yw, min_gap_m=8.0): return
        obb = obb_corners_xz(wx, wz, 28.0 * sc, 24.0 * sc, yw)
        if any(obb_overlap_sat(obb, bo, pad=1.8) for bo in bldg_obbs): return
        macro_pts.append((wx, wz))
        fol_out.append({"asset": "forest_vn_macro_jungle_carpet", "asset_type": "forest_vn_macro_jungle_carpet", "pos": [r2(wx), r2(float(dem_y_fn(wx, wz)) - 0.25), r2(wz)], "yaw_rad": yw, "tilt_x_deg": round(rng.uniform(-0.8, 0.8), 2), "tilt_z_deg": round(rng.uniform(-0.8, 0.8), 2), "scale": [sc, round(clamp(sc * rng.uniform(0.92, 1.10), 0.84, 1.24), 2), sc], "tint_rgb": _rain_tint(), "s_m": r2(s_v), "lateral_m": r2(lat_v), "belt": 2 if abs(lat_v) < 88.0 else 3, "km_tag": "km02"})

    # 1. Lam Dong border & Suoi Da Guoi rainforest + interlocking macro jungle hills + tall bamboo gateway (exclude bridge wings 19,312..19,382!)
    for side in (-1.0, 1.0):
        for sv_b in range(19112, 19398, 24):
            if 19312 <= sv_b <= 19382: continue
            lat_b = side * (14.5 if 19152 <= sv_b <= 19178 else rng.uniform(13.5, 17.5))
            cands.append({"asset": "tree_vn_bamboo_clump_tall", "s_m": float(sv_b), "lat_m": lat_b, "min_road": 2.6, "min_tree_gap": 7.5, "scale_range": (0.90, 1.16), "tint_rgb": _rain_tint()})
        s_cur = 19116.0
        while s_cur <= 19402.0: _try_rainforest(s_cur, side * 32.0, 0.98, 1.14); s_cur += 36.0
        for rk_i, (lat_r, step_r, slo, shi) in enumerate(((52.0, 33.0, 0.94, 1.12), (86.0, 35.0, 1.00, 1.16), (122.0, 36.0, 1.04, 1.18), (160.0, 38.0, 1.06, 1.18), (200.0, 38.0, 1.08, 1.18))):
            s_cur = 19112.0 + (rk_i % 2) * (step_r * 0.5)
            while s_cur <= 19402.0: _try_macro_carpet(s_cur + rng.uniform(-3.0, 3.0), side * (lat_r + rng.uniform(-2.5, 2.5)), slo, shi); s_cur += step_r

    # 1b. Suoi Da Guoi curved-bank lush dressing (ferns/understory on clay slopes, bamboo & bend-closing macro jungle)
    for side in (-1.0, 1.0):
        for al_u in (22.0, 34.0, 48.0, 64.0, 82.0, 102.0, 122.0, 140.0):
            lv = side * al_u; sc_c, hw_c = k2c.creek_s_hw(lv)
            for sgn_b in (-1.0, 1.0):
                for d_off in ((5.8, 12.8, 20.5) if (sgn_b > 0 and 22.0 <= al_u <= 82.0) else (5.8, 13.0)):
                    sv_u = sc_c + sgn_b * (hw_c + d_off); ux, uz = cor.xz(sv_u, lv)
                    if not _clear_water(ux, uz, 4.5, water_polys) or road_idx.min_clearance(ux, uz) < 4.5: continue
                    if any(k2c.dist_to_poly_xz(ux, uz, up) < 1.5 for up in all_urb_polys) or any(obb_overlap_sat(obb_corners_xz(ux, uz, 2.4, 2.4, 0.0), bo, pad=1.4) for bo in bldg_obbs): continue
                    sc_u = round(rng.uniform(1.22, 1.52), 2)
                    fol_out.append({"asset": "shrub_vn_rubber_understory_strip", "asset_type": "shrub_vn_rubber_understory_strip", "pos": [r2(ux), r2(float(dem_y_fn(ux, uz)) - 0.10), r2(uz)], "yaw_rad": round(wrap_pi(cor.yaw_at(sv_u) + math.pi * 0.5 + rng.uniform(-0.25, 0.25)), 4), "scale": [sc_u, round(sc_u * rng.uniform(0.95, 1.18), 2), sc_u], "tint_rgb": _rain_tint(), "s_m": r2(sv_u), "lateral_m": r2(lv), "belt": 2, "km_tag": "km02"})
        for al_b in (30.0, 56.0, 84.0, 114.0, 138.0):
            lv = side * al_b; sc_c, hw_c = k2c.creek_s_hw(lv)
            for sgn_b in (-1.0, 1.0): cands.append({"asset": "tree_vn_bamboo_clump_tall", "s_m": r2(sc_c + sgn_b * (hw_c + 8.8)), "lat_m": lv, "min_road": 4.5, "min_tree_gap": 7.5, "scale_range": (0.94, 1.20), "tint_rgb": _rain_tint()})
        cands.append({"asset": "tree_vn_bamboo_clump_tall", "s_m": 19298.0, "lat_m": side * 154.0, "min_road": 4.5, "min_tree_gap": 7.0, "scale_range": (1.05, 1.24), "tint_rgb": _rain_tint()})
        for al_f in (34.0, 70.0):
            lv = side * al_f; sc_c, hw_c = k2c.creek_s_hw(lv)
            for sgn_b in (-1.0, 1.0): _try_rainforest(sc_c + sgn_b * (hw_c + 17.0), lv, 1.08, 1.28)
        for sv_end, lv_end in ((19284.0, 158.0), (19306.0, 158.0), (19334.0, 148.0), (19362.0, 138.0), (19298.0, 174.0), (19336.0, 170.0)):
            _try_macro_carpet(sv_end, side * lv_end, 0.96, 1.16)

    # 2. 5x-6x Denser TT. Madaguoi curbside shade trees (>=32 mature trees) + interlocking macro jungle wall behind town roofs (|lat| >= 58 m)!
    town_t = ("tree_vn_oil_shade", "tree_vn_tamarind_overhang", "tree_vn_terminalia_canopy", "tree_vn_toe3_spherical_canopy")
    side_skips = (k2c.S_LEHONGPHONG_W, k2c.S_TRANBINHTRONG_W, k2c.S_PHANCHUTRINH_W, k2c.S_NGUYENDU_W, k2c.S_PHUNGHUNG_E)
    town_trees, town_tree_pts = [], []
    for side in (-1.0, 1.0):
        # Near dark-green rainforest canopy behind town roofs + interlocking macro jungle wall (trim unseen outer carpets behind town rows for Suite 38 <= 330k Prims!)
        s_cur = 19412.0
        while s_cur <= 20370.0: _try_rainforest(s_cur + rng.uniform(-4.0, 4.0), side * (44.0 + rng.uniform(-3.0, 3.0)), 1.16, 1.34); s_cur += 58.0
        for rk_i, (lat_r, step_r, slo, shi) in enumerate(((70.0, 36.0, 0.94, 1.14), (108.0, 38.0, 1.00, 1.18), (152.0, 40.0, 1.04, 1.18), (194.0, 40.0, 1.06, 1.18))):
            s_cur = 19410.0 + (rk_i % 2) * (step_r * 0.5)
            while s_cur <= 20380.0:
                if not ((lat_r >= 100.0 and 19430.0 <= s_cur <= 20250.0) or (lat_r >= 180.0 and 20250.0 <= s_cur <= 20380.0)):
                    _try_macro_carpet(s_cur + rng.uniform(-3.0, 3.0), side * (lat_r + rng.uniform(-3.0, 3.0)), slo, shi)
                s_cur += step_r
        s_t, ti = 19412.0 + (12.0 if side > 0 else 0.0), 0
        while s_t <= 20266.0:
            if not any(abs(s_t - sj) <= 16.0 for sj in side_skips):
                for ds_try in (0.0, 5.5, -5.5, 9.5):
                    sv_t = s_t + ds_try; lv_t = side * rng.uniform(9.3, 10.3); wx, wz = cor.xz(sv_t, lv_t)
                    if road_idx.min_clearance(wx, wz) < 2.1 or not _clear_water(wx, wz, 6.0, water_polys): continue
                    if any(math.hypot(wx - px, wz - pz) < 4.0 for px, pz in pole_lamp_tl_pts) or any(math.hypot(wx - vx, wz - vz) < 3.6 for vx, vz in veh_pts): continue
                    if any(math.hypot(wx - tx, wz - tz) < 12.0 for tx, tz in town_tree_pts) or any(obb_overlap_sat(obb_corners_xz(wx, wz, 1.4, 1.4, 0.0), bo, pad=1.0) for bo in bldg_obbs): continue
                    sc_t = round(rng.uniform(0.92, 1.16), 2); ast_t = town_t[(ti + (1 if side > 0 else 0)) % len(town_t)]
                    town_tree_pts.append((wx, wz))
                    town_trees.append({"asset": ast_t, "asset_type": ast_t, "pos": [r2(wx), r2(float(dem_y_fn(wx, wz)) - 0.14), r2(wz)], "yaw_rad": round(rng.uniform(-math.pi, math.pi), 3), "tilt_x_deg": round(rng.uniform(-1.5, 1.5), 2), "tilt_z_deg": round(rng.uniform(-1.5, 1.5), 2), "scale": [sc_t, round(sc_t * rng.uniform(0.96, 1.10), 2), sc_t], "tint_rgb": _rain_tint(), "s_m": r2(sv_t), "lateral_m": r2(lv_t), "belt": 1, "km_tag": "km02"})
                    break
            s_t += 26.0; ti += 1

    for sv_pk, lv_pk, ast_pk in ((20392.0, 13.5, "tree_vn_royal_palm"), (20416.0, 14.5, "tree_vn_terminalia_canopy"), (20438.0, 13.8, "tree_vn_royal_palm"), (20444.0, -14.5, "tree_vn_royal_palm")):
        cands.append({"asset": ast_pk, "s_m": sv_pk, "lat_m": lv_pk, "min_road": 2.4, "min_tree_gap": 6.0})
    for i_p, sv_p in enumerate(range(20462, 20618, 22)):
        cands.append({"asset": "tree_vn_coconut_palm" if i_p % 2 == 0 else "tree_vn_royal_palm", "s_m": float(sv_p), "lat_m": -14.2, "min_road": 2.4, "min_tree_gap": 6.5, "scale_range": (0.94, 1.14)})
    for rk_l, (lat_l, step_l) in enumerate(((-160.0, 32.0), (-196.0, 34.0))):
        for sv_lk in range(20455 + rk_l * 16, 20645, int(step_l)): _try_macro_carpet(float(sv_lk), lat_l, 0.94, 1.16)

    # 3. Madagui Eco Forest Gate, Rest Stop bamboo, wild banana clumps (~32) & macro jungle foothills -> foot of Deo Chuoi
    for sv_b, lv_b in ((20472.0, 14.8), (20492.0, 15.6), (20510.0, 16.5), (20516.0, 28.5), (20544.0, 28.5), (20548.0, 36.0), (20572.0, 37.5), (20605.0, 38.5), (20638.0, 37.5), (20672.0, 16.0), (20698.0, 15.5), (20724.0, 15.5), (20702.0, -15.5), (20728.0, -15.5)):
        cands.append({"asset": "tree_vn_bamboo_clump_tall", "s_m": sv_b, "lat_m": lv_b, "min_road": 2.8, "min_tree_gap": 7.0, "scale_range": (0.94, 1.16), "tint_rgb": _rain_tint()})
    for side in (-1.0, 1.0):
        s_cur = 20468.0
        while s_cur <= 20760.0: _try_rainforest(s_cur, side * 40.0, 1.02, 1.18); s_cur += 36.0
        for rk_i, (lat_r, step_r, slo, shi) in enumerate(((52.0, 33.0, 0.94, 1.12), (86.0, 35.0, 1.00, 1.16), (122.0, 36.0, 1.04, 1.18), (160.0, 38.0, 1.06, 1.18), (200.0, 38.0, 1.08, 1.18))):
            s_cur = 20468.0 + (rk_i % 2) * (step_r * 0.5)
            while s_cur <= 20865.0:
                if not (side > 0.0 and lat_r >= 190.0 and s_cur <= 20760.0):
                    _try_macro_carpet(s_cur + rng.uniform(-3.0, 3.0), side * (lat_r + rng.uniform(-2.5, 2.5)), slo, shi)
                s_cur += step_r
    for gi, lv in enumerate(range(-128, 132, 34)):
        if abs(lv) >= 24: _try_macro_carpet(20838.0 + (gi % 2) * 18.0, float(lv), 0.96, 1.16)

    # 3b. Tangential rural roadside verge ferns along border hills (19,112..19,310) & Eco Forest foothills (20,468..20,745)
    verge_ferns, fern_pts = [], []
    for side in (-1.0, 1.0):
        for s_lo, s_hi, step_f in ((19112.0, 19310.0, 11.2), (20468.0, 20745.0, 11.4)):
            sf = s_lo + (4.5 if side > 0 else 0.0)
            while sf <= s_hi:
                if (19152.0 <= sf <= 19178.0) or (side < 0 and 20445.0 <= sf <= 20640.0): sf += step_f; continue
                sv_f = sf + rng.uniform(-0.9, 0.9); lv_f = side * rng.uniform(9.4, 11.8); fx, fz = cor.xz(sv_f, lv_f)
                sc_x, sc_y, sc_z = round(rng.uniform(0.92, 1.18), 2), round(rng.uniform(0.86, 1.14), 2), round(rng.uniform(0.92, 1.15), 2)
                # GLB local X = 9.5 m strip length -> yaw = cor.yaw + +-pi/2 aligns 9.5 m strip tangentially along QL.20!
                yw_f = round(wrap_pi(cor.yaw_at(sv_f) + (math.pi * 0.5 if rng.random() < 0.5 else -math.pi * 0.5) + rng.uniform(-0.12, 0.12)), 4)
                if (_clear_water(fx, fz, 5.0, water_polys) and road_idx.min_clearance(fx, fz) >= 2.4 and road_idx.min_sidewalk_clearance(fx, fz) >= 0.7
                        and road_idx.obb_clear(fx, fz, 9.5 * sc_x, 2.6 * sc_z, yw_f, min_gap_m=1.1)
                        and not any(k2c.dist_to_poly_xz(fx, fz, fp) < 5.5 for _, fp in all_lot_polys)
                        and not any(k2c.dist_to_poly_xz(fx, fz, up) < 1.5 for up in all_urb_polys)
                        and not any(math.hypot(fx - vx, fz - vz) < 6.0 for vx, vz in veh_pts)
                        and not any(math.hypot(fx - px, fz - pz) < 1.9 for px, pz in pole_lamp_tl_pts)
                        and not any(math.hypot(fx - ox, fz - oz) < 7.5 for ox, oz in fern_pts)
                        and not any(obb_overlap_sat(obb_corners_xz(fx, fz, 9.5 * sc_x, 2.6 * sc_z, yw_f), bo, pad=0.8) for bo in bldg_obbs)):
                    fern_pts.append((fx, fz))
                    verge_ferns.append({"asset": "shrub_vn_pass_verge_ferns_strip", "asset_type": "shrub_vn_pass_verge_ferns_strip", "pos": [r2(fx), r2(float(dem_y_fn(fx, fz)) - 0.10), r2(fz)], "yaw_rad": yw_f, "scale": [sc_x, sc_y, sc_z], "tint_rgb": _rain_tint(), "s_m": r2(sv_f), "lateral_m": r2(lv_f), "belt": 1, "km_tag": "km02"})
                sf += step_f

    bananas, banana_pts = [], []
    for side in (-1.0, 1.0):
        for s_lo, s_hi, step_b in ((19112.0, 19312.0, 22.0), (20468.0, 20732.0, 28.0)):
            sb = s_lo + (10.0 if side > 0 else 0.0)
            while sb <= s_hi:
                if side < 0 and 20445.0 <= sb <= 20640.0: sb += step_b; continue
                sv_b = sb + rng.uniform(-3.5, 3.5); lv_b = side * rng.uniform(11.6, 17.8); bx, bz = cor.xz(sv_b, lv_b)
                if _clear_water(bx, bz, 5.0, water_polys) and road_idx.min_clearance(bx, bz) >= 3.4 and not any(k2c.dist_to_poly_xz(bx, bz, fp) < 2.4 for _, fp in all_lot_polys) and not any(k2c.dist_to_poly_xz(bx, bz, up) < 1.5 for up in all_urb_polys) and not any(math.hypot(bx - vx, bz - vz) < 5.8 for vx, vz in veh_pts) and not any(math.hypot(bx - ox, bz - oz) < 5.5 for ox, oz in banana_pts) and not any(obb_overlap_sat(obb_corners_xz(bx, bz, 3.6, 3.6, 0.0), bo, pad=0.8) for bo in bldg_obbs):
                    sc_b = round(rng.uniform(0.88, 1.24), 2); banana_pts.append((bx, bz))
                    bananas.append({"asset": "foliage_vn_banana_clump", "asset_type": "foliage_vn_banana_clump", "pos": [r2(bx), r2(_expected_veh_surface_y(bx, bz, all_lot_records, dem_y_fn) - 0.04), r2(bz)], "yaw_rad": round(rng.uniform(-math.pi, math.pi), 3), "scale": [sc_b, round(sc_b * rng.uniform(0.92, 1.14), 2), sc_b], "tint_rgb": _rain_tint(), "s_m": r2(sv_b), "lateral_m": r2(lv_b), "belt": 1 if abs(lv_b) <= 17.5 else 2, "km_tag": "km02"})
                sb += step_b
        for al_cb in (26.0, 52.0, 82.0, 112.0):
            lv_cb = side * al_cb; sc_c, hw_c = k2c.creek_s_hw(lv_cb); sv_cb = sc_c + hw_c + 7.2; bx, bz = cor.xz(sv_cb, lv_cb)
            if _clear_water(bx, bz, 5.0, water_polys) and road_idx.min_clearance(bx, bz) >= 4.0 and not any(k2c.dist_to_poly_xz(bx, bz, up) < 1.5 for up in all_urb_polys) and not any(math.hypot(bx - vx, bz - vz) < 5.8 for vx, vz in veh_pts):
                sc_b = round(rng.uniform(0.92, 1.24), 2); banana_pts.append((bx, bz))
                bananas.append({"asset": "foliage_vn_banana_clump", "asset_type": "foliage_vn_banana_clump", "pos": [r2(bx), r2(float(dem_y_fn(bx, bz)) - 0.06), r2(bz)], "yaw_rad": round(rng.uniform(-math.pi, math.pi), 3), "scale": [sc_b, round(sc_b * rng.uniform(0.94, 1.14), 2), sc_b], "tint_rgb": _rain_tint(), "s_m": r2(sv_cb), "lateral_m": r2(lv_cb), "belt": 2, "km_tag": "km02"})

    existing_pts = [(float(f["pos"][0]), float(f["pos"][2]), 5.6) for f in fol_out if not str(f.get("asset") or "").startswith("shrub_")] + [(tx, tz, 5.5) for tx, tz in town_tree_pts]
    placed = place_organic_foliage(cor, cands, road_idx, bldg_obbs, rng, existing_pts=existing_pts, min_road=2.2, min_tree_gap=6.2, dem_y_fn=dem_y_fn)
    out_fol: list[dict[str, Any]] = []
    for f in fol_out + placed + town_trees + bananas + verge_ferns:
        ast, fx, fz = str(f.get("asset") or ""), float(f["pos"][0]), float(f["pos"][2])
        w_margin = 14.0 if ast == "forest_vn_macro_jungle_carpet" else (9.0 if ast in groves else (4.8 if "palm" in ast else (6.0 if ast.startswith("tree_") else (4.6 if ast == "foliage_vn_banana_clump" else 4.2))))
        if not _clear_water(fx, fz, w_margin, water_polys): continue
        if ast.startswith("shrub_") and (any(k2c.dist_to_poly_xz(fx, fz, fp) < 5.5 for _, fp in all_lot_polys) or any(k2c.dist_to_poly_xz(fx, fz, up) < 1.5 for up in all_urb_polys)): continue
        if ast.startswith("tree_") and any(k2c.dist_to_poly_xz(fx, fz, fp) < 1.6 for is_ft, fp in all_lot_polys if is_ft): continue
        if ast in groves or ast in ("shrub_vn_rubber_understory_strip", "shrub_vn_pass_verge_ferns_strip", "foliage_vn_banana_clump") or (f in town_trees) or not any(obb_overlap_sat(obb_corners_xz(fx, fz, 1.2, 1.2, 0.0), bo, pad=1.6 if ast.startswith("shrub_") else 2.6) for bo in bldg_obbs):
            al = abs(float(f.get("lateral_m", 0.0)))
            f["belt"] = max(2, int(f.get("belt", 2))) if (ast in groves or ast == "shrub_vn_rubber_understory_strip") else (1 if ast == "shrub_vn_pass_verge_ferns_strip" else ((1 if al <= 22.0 else 2) if ast == "tree_vn_bamboo_clump_tall" else (1 if al <= 34.0 else 2)))
            f["km_tag"] = "km02"; out_fol.append(f)
    return out_fol


def _expected_veh_surface_y(wx: float, wz: float, lot_records: list[tuple[bool, float | None, list[tuple[float, float]]]], dem_y_fn: Any) -> float:
    """Resolve exact baked support surface Y for a parked vehicle (flat_terrace Y -> slope lot +0.085 -> DEM)."""
    for is_ft, ly, poly in lot_records:
        if is_ft and ly is not None and point_in_polygon_xz(wx, wz, poly): return float(ly)
    for is_ft, _, poly in lot_records:
        if (not is_ft) and point_in_polygon_xz(wx, wz, poly): return float(dem_y_fn(wx, wz)) + 0.085
    return float(dem_y_fn(wx, wz))


def build_km02_props_wires_fences(cor: CorridorFrame, road_idx: RoadClearanceIndex, bldg_obbs: list[list[tuple[float, float]]], buildings: list[dict[str, Any]], net: dict[str, Any], water_props: list[dict[str, Any]], rev62_props: list[dict[str, Any]], lot_records: list[tuple[bool, float | None, list[tuple[float, float]]]], dem_y_fn: Any, rng: random.Random) -> tuple[list[dict[str, Any]], list[dict[str, Any]], list[dict[str, Any]], list[tuple[float, float]], list[tuple[float, float]]]:
    """Build QCVN BEFORE lights, CORRECTED Right lamps, synced poles, VN signboards, cafe/awnings, B40 & grounded vehicles."""
    water_polys = [[(float(p[0]), float(p[-1])) for p in rp["points_xz"]] for rp in net["river_polygons"]]
    props: list[dict[str, Any]] = list(water_props) + [p for p in rev62_props if _clear_water(float(p["pos"][0]), float(p["pos"][2]), 6.0, water_polys)]
    wires, prop_obbs, pole_lamp_tl_pts = [], [], []

    for sv, stp, adir, lgrp, lv, sgn in ((20393.5, 20395.0, "nb", "madagui_dt721_nb", 8.6, 1.0), (20426.5, 20425.0, "sb", "madagui_dt721_sb", -8.6, -1.0)):
        px, py, pz, fx, fz, rx, rz = cor.frame_at(sv)
        tl = make_qcvn_traffic_light([px + rx * lv, py, pz + rz * lv], (sgn * fx, sgn * fz), sv, k2c.S_DT721_M, stp, adir, lgrp, lv, 0.0)
        tl["km_tag"] = "km02"; props.append(tl); pole_lamp_tl_pts.append((px + rx * lv, pz + rz * lv))

    # Wave 2B Fix #1: Right-side prop_vn_lamp_single_curved extends local -X -> yaw = cor.yaw_at(sv) (arm over road!)
    lamp_pts: list[tuple[float, float]] = []
    for sv in range(19118, 20710, 48):
        if any(lo <= sv <= hi for lo, hi in ((19148, 19184), (19308, 19388), (20116, 20160), (20246, 20384), (20390, 20434), (20504, 20672))): continue
        lat_r = k2c.W_QL20 * 0.5 + 2.4; px, pz = cor.xz(float(sv), lat_r)
        if road_idx.min_clearance(px, pz) >= 1.4 and not any(obb_overlap_sat(obb_corners_xz(px, pz, 1.0, 1.0, 0.0), b, pad=0.45) for b in bldg_obbs):
            props.append({"asset": "prop_vn_lamp_single_curved", "asset_type": "prop_vn_lamp_single_curved", "pos": [r2(px), r2(float(dem_y_fn(px, pz))), r2(pz)], "yaw_rad": round(wrap_pi(cor.yaw_at(float(sv))), 4), "s_m": float(sv), "lateral_m": r2(lat_r), "km_tag": "km02"})
            lamp_pts.append((px, pz)); pole_lamp_tl_pts.append((px, pz))

    pole_ex = [(19148.0, 19182.0, -45.0, 45.0), (19308.0, 19388.0, -45.0, 45.0), (19502.0, 19542.0, -45.0, 45.0), (19656.0, 19696.0, -45.0, 45.0), (19802.0, 19842.0, -45.0, 45.0), (19977.0, 20017.0, -45.0, 45.0), (20386.0, 20696.0, -45.0, 45.0)]
    for s0, s1 in ((19184.0, 19306.0), (19390.0, 19500.0), (19544.0, 19654.0), (19698.0, 19800.0), (19844.0, 19975.0), (20019.0, 20384.0)):
        sp, sw = build_synced_pole_wire_run(cor, road_idx, bldg_obbs, s_range=(s0, s1), side=-1, lat_fn=9.2, step_m=44.0, exclusions=pole_ex, existing_lamps=lamp_pts, min_road_gap=1.4, min_lamp_gap=2.2, bldg_pad=1.0, span_bldg_pad=0.55, max_span_m=66.0, sag_m=0.70, dem_y_fn=dem_y_fn, km_tag="km02")
        props.extend(sp); wires.extend(sw); pole_lamp_tl_pts.extend((float(p["pos"][0]), float(p["pos"][2])) for p in sp)

    clutter = scatter_vn_street_clutter(cor, road_idx, buildings, rng, s_range=(19405.0, 20250.0), interact_zones=net["interact_zones"], river_polygons=net["river_polygons"], placed_obbs=list(bldg_obbs), asset_footprints=ASSET_FOOTPRINTS, include_rooftop=False, max_sidewalk=40, max_rooftop=0, min_road_gap=1.8, min_interact_gap=22.0, dem_y_fn=dem_y_fn)
    for cl in clutter: cl["km_tag"] = "km02"
    props.extend(clutter)

    roof_cands = [b for b in buildings if str(b.get("asset") or "") in FLAT_ROOFTOP_SLABS and 19405.0 <= float(b.get("s_m", 0.0)) <= 20360.0 and 14.0 <= abs(float(b.get("lateral_m", 0.0))) <= 48.0]
    rng.shuffle(roof_cands)
    for b in roof_cands[:10]:
        bx, by, bz = (float(v) for v in b["pos"]); sc_raw, yw_b = b.get("scale", (1.0, 1.0, 1.0)), float(b.get("yaw_rad", 0.0))
        sx, sy, sz = float(sc_raw[0]), float(sc_raw[1]), float(sc_raw[2]); lx, roof_y, lz = FLAT_ROOFTOP_SLABS[str(b["asset"])]; c_y, s_y = math.cos(yw_b), math.sin(yw_b); sc_r = round(rng.uniform(0.92, 1.06), 2)
        props.append({"asset": "prop_vn_rooftop_tank_ac_cluster", "asset_type": "prop_vn_rooftop_tank_ac_cluster", "pos": [r2(bx + c_y * (lx * sx) + s_y * (lz * sz)), r2(by + roof_y * sy - 0.06), r2(bz - s_y * (lx * sx) + c_y * (lz * sz))], "yaw_rad": round(wrap_pi(yw_b + rng.choice((0.0, math.pi * 0.5, math.pi))), 4), "s_m": r2(float(b["s_m"])), "lateral_m": r2(float(b["lateral_m"])), "belt": 1, "scale": [sc_r, sc_r, sc_r], "km_tag": "km02"})

    veh_pts: list[tuple[float, float]] = []
    def _place_veh(asset: str, sv: float, lat_v: float, dyaw: float = 0.0, tint: list[float] | None = None) -> None:
        wx, wz = cor.xz(sv, lat_v); yw, (bw, bd) = round(wrap_pi(cor.yaw_at(sv) + dyaw), 4), ASSET_FOOTPRINTS.get(asset, (2.2, 5.2))
        if not road_idx.obb_clear(wx, wz, bw, bd, yw, min_gap_m=1.4): return
        obb = obb_corners_xz(wx, wz, bw, bd, yw)
        if any(obb_overlap_sat(obb, prev, pad=0.65) for prev in bldg_obbs + prop_obbs): return
        prop_obbs.append(obb); veh_pts.append((wx, wz))
        y_surf = _expected_veh_surface_y(wx, wz, lot_records, dem_y_fn)
        ent: dict[str, Any] = {"asset": asset, "asset_type": asset, "pos": [r2(wx), r2(y_surf), r2(wz)], "yaw_rad": yw, "s_m": r2(sv), "lateral_m": r2(lat_v), "belt": 1, "km_tag": "km02"}
        if tint is not None: ent["tint_rgb"] = tint
        props.append(ent)

    for mode, sv, lv, dyw in (("car", 19456.0, 10.6, 0.0), ("bike", 19484.0, -10.8, math.pi * 0.5), ("box", 19578.0, 10.8, 0.0), ("car", 19624.0, -10.6, math.pi), ("bike", 19732.0, 10.6, -math.pi * 0.5), ("suv", 19774.0, -10.6, 0.0), ("flatbed", 19882.0, 10.8, 0.0), ("car", 19938.0, -10.6, math.pi), ("bike", 20058.0, 10.6, -math.pi * 0.5), ("car", 20102.0, -10.6, 0.0), ("bike", 20188.0, 10.6, -math.pi * 0.5), ("bike", 19608.0, 10.4, -math.pi * 0.5), ("bike", 19868.0, -10.4, math.pi * 0.5), ("bike", 20218.0, -10.4, math.pi * 0.5), ("car", 20308.0, -11.4, math.pi), ("bike", 20336.0, -11.2, math.pi * 0.5), ("coach", 20566.0, 29.0, 0.0), ("suv", 20644.0, 28.0, math.pi), ("bike", 20580.0, 11.4, -math.pi * 0.5)):
        ast, tnt = (pick_parked_car_type_and_tint(rng, suv_ratio=0.45) if mode == "car" else ("prop_vn_parking_suv_pickup", [0.82, 0.78, 0.68]) if mode == "suv" else ("prop_vn_parked_box_truck", list(rng.choice(VN_TRUCK_TINTS))) if mode == "box" else ("prop_vn_parked_flatbed_truck", list(rng.choice(VN_TRUCK_TINTS))) if mode == "flatbed" else ("prop_vn_parked_coach", list(rng.choice(VN_COACH_TINTS))) if mode == "coach" else ("prop_vn_motorbike_row", None))
        _place_veh(ast, sv, lv, dyw, tnt)

    # Wave 2B: Lively VN curbside signboards (~16), sidewalk cafe/awnings (~16) & rural B40 fences (~10)!
    def _try_curb_prop(ast_p: str, sv_p: float, lv_p: float, yaw_p: float, bw: float, bd: float, min_rd: float = 1.6, min_pl: float = 1.8) -> bool:
        px, pz = cor.xz(sv_p, lv_p)
        if not _clear_water(px, pz, 5.5, water_polys) or not road_idx.obb_clear(px, pz, bw, bd, yaw_p, min_gap_m=min_rd) or any(math.hypot(px - ux, pz - uz) < min_pl for ux, uz in pole_lamp_tl_pts): return False
        obb = obb_corners_xz(px, pz, bw, bd, yaw_p)
        if any(obb_overlap_sat(obb, prev, pad=0.45) for prev in bldg_obbs + prop_obbs): return False
        prop_obbs.append(obb)
        props.append({"asset": ast_p, "asset_type": ast_p, "pos": [r2(px), r2(_expected_veh_surface_y(px, pz, lot_records, dem_y_fn) - 0.02), r2(pz)], "yaw_rad": round(wrap_pi(yaw_p), 4), "s_m": r2(sv_p), "lateral_m": r2(lv_p), "belt": 1, "km_tag": "km02"})
        return True

    side_skips = (k2c.S_LEHONGPHONG_W, k2c.S_TRANBINHTRONG_W, k2c.S_PHANCHUTRINH_W, k2c.S_NGUYENDU_W, k2c.S_PHUNGHUNG_E)
    sign_cnt = 0
    for side in (-1.0, 1.0):
        for sv_s in range(19420 if side > 0 else 19446, 20256, 48):
            if sign_cnt >= 18 or any(abs(sv_s - sj) <= 16.0 for sj in side_skips): continue
            for ds_s in (0.0, 7.0, -7.0):
                if _try_curb_prop("prop_vn_shop_signboard_cluster", float(sv_s) + ds_s, side * 10.4, cor.yaw_at(float(sv_s) + ds_s) + (0.20 if side > 0 else -0.20), 3.1, 1.3, 1.6, 1.8):
                    sign_cnt += 1; break
        for ci, sv_c in enumerate(range(19438 if side > 0 else 19474, 20245, 76)):
            if any(abs(sv_c - sj) <= 18.0 for sj in side_skips): continue
            ast_c = ("prop_vn_sidewalk_cafe_set", "prop_vn_sidewalk_awning_stall", "prop_vn_sidewalk_clutter_pots")[ci % 3]
            _try_curb_prop(ast_c, float(sv_c), side * 11.2, cor.yaw_at(float(sv_c)) - side * math.pi * 0.5, 2.6, 2.0, 1.6, 1.8)
        for s_run0, segs in ((19122.0, 2), (19194.0, 2), (19252.0, 2), (20680.0, 2)):
            for k_seg in range(segs):
                sv_f = s_run0 + k_seg * 8.15 + (8.0 if side < 0 else 0.0)
                if sv_f < 19146.0 or (19186.0 <= sv_f < 19295.0) or (side > 0 and 20676.0 <= sv_f <= 20726.0):
                    _try_curb_prop("prop_vn_orchard_b40_fence", sv_f, side * 10.8, cor.yaw_at(sv_f) - side * math.pi * 0.5, 8.0, 0.5, 2.2, 1.4)

    for ast, sv, lv, dyw in (("prop_vn_sign_urban_zone", 19396.0, 8.8, 0.0), ("prop_vn_sign_pedestrian_vn", 19498.0, 8.8, 0.0), ("prop_vn_sign_pedestrian_vn", 20382.0, 8.8, 0.0), ("prop_vn_bus_stop_shelter", 19748.0, 10.4, -math.pi * 0.5), ("prop_vn_bus_stop_shelter", 20066.0, -10.4, math.pi * 0.5)):
        px, pz = cor.xz(sv, lv)
        if road_idx.min_clearance(px, pz) >= 1.3 and not any(obb_overlap_sat(obb_corners_xz(px, pz, 2.4, 2.0, cor.yaw_at(sv) + dyw), b, pad=0.3) for b in bldg_obbs):
            props.append({"asset": ast, "asset_type": ast, "pos": [r2(px), r2(float(dem_y_fn(px, pz))), r2(pz)], "yaw_rad": round(wrap_pi(cor.yaw_at(sv) + dyw), 4), "s_m": sv, "lateral_m": lv, "km_tag": "km02"})

    yaw_end = round(cor.yaw_at(k2c.S_END_M), 4)
    for lat_b in (-4.5, 0.0, 4.5):
        bx, bz = cor.xz(k2c.S_END_M + 4.5, lat_b)
        props.append({"asset": "prop_vn_roadwork_barrier", "asset_type": "prop_vn_roadwork_barrier", "stub_edge_id": "ml_ql20_s04_madagui_hub", "pos": [r2(bx), r2(k2c.Y_END), r2(bz)], "yaw_rad": yaw_end, "s_m": k2c.S_END_M + 4.5, "lateral_m": lat_b, "km_tag": "km02"})
    for end_pt, (ux, uz) in net["stub_ends"]:
        rx_b, rz_b, byw = -uz, ux, round(math.atan2(-ux, -uz), 4)
        for off in (-2.0, 2.0):
            props.append({"asset": "prop_vn_roadwork_barrier", "asset_type": "prop_vn_roadwork_barrier", "pos": [r2(end_pt[0] + ux * 2.2 + rx_b * off), r2(end_pt[1]), r2(end_pt[2] + uz * 2.2 + rz_b * off)], "yaw_rad": byw, "s_m": k2c.S_DT721_M, "lateral_m": 0.0, "km_tag": "km02"})

    fences = [
        {"id": "fence_s04_k2_lake_promenade_ql20", "kind": "accordion_white", "height_m": 1.05, "collidable": True, "points_xz": [list(map(r2, cor.xz(float(sv), -16.8))) for sv in range(20456, 20621, 12)], "km_tag": "km02"},
        {"id": "fence_s04_k2_lake_dt721_edge", "kind": "accordion_white", "height_m": 1.05, "collidable": False, "points_xz": [list(map(r2, cor.xz(20446.0, float(lv)))) for lv in (-22.0, -48.0, -78.0, -108.0)], "km_tag": "km02"},
        {"id": "fence_s04_k2_north_res_e", "kind": "residential_wall", "height_m": 1.6, "collidable": False, "points_xz": [list(map(r2, cor.xz(sv, 16.5))) for sv in (20680.0, 20722.0)], "km_tag": "km02"},
    ]
    return props, wires, fences, pole_lamp_tl_pts, veh_pts


def build_km02_surfaces_and_unified_horizons(cor: CorridorFrame, surf_km02: dict[str, Any], road_idx: RoadClearanceIndex, net: dict[str, Any], rev62_lu: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], list[dict[str, Any]], list[dict[str, Any]], list[dict[str, Any]]]:
    """Curate flat POI forecourts, lakeside promenade, 14m-sampled urban ribbons & >=720 m unified horizons."""
    water_polys = [[(float(p[0]), float(p[-1])) for p in rp["points_xz"]] for rp in net["river_polygons"]]
    _rect = lambda s0, s1, l0, l1: [list(map(r2, cor.xz(sv, lv))) for sv, lv in ((s0, l0), (s1, l0), (s1, l1), (s0, l1))]

    paved_lots: list[dict[str, Any]] = [
        {"id": "lot_s04_k2_fuel_forecourt", "kind": "yard_concrete", "flat_terrace": True, "skirt_m": 1.8, "y": r2(k2c.Y_FUEL - 0.04), "points_xz": _rect(20262.0, 20368.0, 6.7, 34.5), "km_tag": "km02"},
        {"id": "lot_s04_k2_rest_forecourt", "kind": "yard_concrete", "flat_terrace": True, "skirt_m": 1.8, "y": r2(k2c.Y_REST - 0.04), "points_xz": _rect(20552.0, 20658.0, 6.7, 34.5), "km_tag": "km02"},
        {"id": "lot_s04_k2_eco_gate_drive", "kind": "concrete_forecourt", "flat_terrace": False, "points_xz": _rect(20518.0, 20542.0, 6.7, 27.5), "km_tag": "km02"},
        *[
            {"id": f"lot_s04_k2_lake_promenade{suf}", "kind": "brick_apron", "flat_terrace": False, "points_xz": _ribbon(cor, 20454.0, 20624.0, l0, l1, step=5.5), "km_tag": "km02"}
            for suf, l0, l1 in (("", -16.8, -14.2), ("_b", -14.2, -11.6), ("_c", -11.6, -9.2), ("_d", -9.2, -6.7))
        ],
    ]
    for idx, raw_lot in enumerate(surf_km02.get("paved_lots") or []):
        pts_raw = raw_lot.get("points_xz") or raw_lot.get("polygon_xz") or []
        if len(pts_raw) < 3: continue
        pts_w = [cor.map_geo_xz(float(p[0]), float(p[1])) for p in pts_raw]
        cx, cz = sum(p[0] for p in pts_w) / len(pts_w), sum(p[1] for p in pts_w) / len(pts_w); sm, lm = cor.to_slat(cx, cz)
        if not (19412.0 <= sm <= 20248.0) or abs(lm) < 11.0 or abs(lm) > 66.0 or road_idx.min_clearance(cx, cz) < 2.2 or not _clear_water(cx, cz, 8.0, water_polys): continue
        paved_lots.append({"id": f"lot_s04_k2_tp_{idx:03d}", "kind": str(raw_lot.get("kind") or "concrete_forecourt"), "flat_terrace": False, "points_xz": [[r2(px), r2(pz)] for px, pz in pts_w], "km_tag": "km02"})
        if len(paved_lots) >= 20: break

    landuse_zones = [
        {"id": lid, "kind": grp, "group": grp, "polygon_xz": _ribbon(cor, s0, s1, l0, l1, step=14.0), "km_tag": "km02"}
        for lid, grp, s0, s1, l0, l1 in (
            ("lu_s04_k2_border_forest_w", "green", 19100.0, 19395.0, -320.0, -7.2), ("lu_s04_k2_border_forest_e", "green", 19100.0, 19395.0, 7.2, 320.0),
            ("lu_s04_k2_town_w", "urban", 19395.0, 20378.0, -96.0, -6.4), ("lu_s04_k2_town_e", "urban", 19395.0, 20382.0, 6.4, 96.0),
            ("lu_s04_k2_town_hills_w", "green", 19395.0, 20378.0, -320.0, -96.0), ("lu_s04_k2_town_hills_e", "green", 19395.0, 20382.0, 96.0, 320.0),
            ("lu_s04_k2_park_corner_e", "green", 20382.0, 20512.0, 7.2, 320.0), ("lu_s04_k2_dt721_park_w", "green", 20378.0, 20650.0, -320.0, -7.2),
            ("lu_s04_k2_rest_hub_e", "urban", 20512.0, 20668.0, 6.4, 42.0), ("lu_s04_k2_rest_forest_e", "green", 20512.0, 20960.0, 42.0, 320.0),
            ("lu_s04_k2_north_forest_w", "green", 20650.0, 20960.0, -320.0, -7.2), ("lu_s04_k2_north_forest_e", "green", 20668.0, 20960.0, 7.2, 42.0),
        )
    ] + list(rev62_lu)
    terrain_zones = [{"id": f"tz_s04_k2_{i:03d}", "kind": str(tz.get("kind") or "orchard"), "km_tag": "km02", "points_xz": [[r2(p[0]), r2(p[1])] for p in (cor.map_geo_xz(float(q[0]), float(q[1])) for q in (tz.get("points_xz") or tz.get("polygon_xz") or []))]} for i, tz in enumerate((surf_km02.get("terrain_zones") or [])[:16]) if len(tz.get("points_xz") or tz.get("polygon_xz") or []) >= 3]
    horizons = [
        {"id": "horizon_seg04_km02_west", "band": "forest", "y_base": 58.0, "height_m": 138.0, "tile_m": 260.0, "haze_factor": 0.72, "points_xz": [list(map(r2, cor.xz(float(sv), -740.0))) for sv in range(17560, 21541, 265)]},
        {"id": "horizon_seg04_km02_east", "band": "forest", "y_base": 58.0, "height_m": 138.0, "tile_m": 260.0, "haze_factor": 0.72, "points_xz": [list(map(r2, cor.xz(float(sv), 740.0))) for sv in range(17560, 21541, 265)]},
        {"id": "horizon_seg04_km02_north", "band": "forest", "y_base": 68.0, "height_m": 148.0, "tile_m": 260.0, "haze_factor": 0.74, "points_xz": [list(map(r2, cor.xz(21540.0, float(lv)))) for lv in range(-740, 741, 246)]},
    ]
    return paved_lots, landuse_zones, terrain_zones, horizons


def build_survey_evidence_km02(dem_hf: dict[str, Any]) -> dict[str, Any]:
    sv_raw = json.load(open(SV_EV_KM02_PATH, "r", encoding="utf-8"))
    return build_km_survey_evidence(
        blueprint_path=BLUEPRINT_KM02_REL, streetview_dir=sv_raw["streetview_dir"], samples_spec=sv_raw["streetview_sha256_samples"],
        satellite_refs=["seg_04_km02_esri_z18.jpg", "metric_seg_04_km02.png", "surface_seg_04_km02.png"], sat_dir=SAT_DIR,
        geo_scouting_ref="_staging/geo/seg_04_tanphu_madagui_km02_real_geo.json", counts=sv_raw,
        vertical_profile_lock={"max_join_dy_m": 0.0, "connector_in_y_locked": True, "connector_in_y_m": k2c.Y_KM02_START, "cau_da_huoai_deck_y_m": k2c.Y_BRIDGE, "suoi_da_guoi_water_y_m": k2c.WATER_Y_CREEK_M, "madagui_fuel_y_m": k2c.Y_FUEL, "dt721_jct_y_m": k2c.Y_DT721, "ho_madaguoi_water_y_m": k2c.WATER_Y_LAKE_M, "madagui_rest_y_m": k2c.Y_REST, "connector_out_y_m": k2c.Y_END, "streetview_slope_verified": True},
        dem_source={"provider": "AWS Mapzen/Copernicus Terrarium 30m DEM (Street-View Vertical Lock)", "elev_min_m": float(dem_hf["elev_min_m"]), "elev_max_m": float(dem_hf["elev_max_m"])},
        staging_archived=False, repo_root=REPO_ROOT,
    )


def sync_manifests_km02(cor: CorridorFrame, net: dict[str, Any], connector_in: dict[str, Any]) -> dict[str, Any]:
    """Sync route_manifest.json & data/route_manifests/rt01_saigon_dalat.json to 20.76 km & 13 selectable zones."""
    br_x, br_z = cor.xz(0.5 * (k2c.S_BRIDGE_START + k2c.S_BRIDGE_END), 0.0); gt_x, gt_z = cor.xz(k2c.S_GANTRY_M, 0.0)
    fx, fy, fz = net["fuel_lane_pos"]; dt_x, dt_z = cor.xz(k2c.S_DT721_M, 0.0); lk_x, lk_z = cor.xz(20540.0, -55.0)
    eg_x, eg_z = cor.xz(k2c.S_ECO_GATE_M, k2c.LAT_ECO_GATE); rx, ry, rz = net["rest_lane_pos"]; ta_x, ta_z = cor.xz(20750.0, 0.0)

    zones_update = {
        "ranh_gioi_lam_dong": {"label_vi": "Cửa Ngõ Lâm Đồng - Đạ Huoai", "label_en": "Lam Dong Border - Da Huoai", "sector_id": k2c.SECTOR_ID, "s_m": 19250.0, "s_start": 19100.0, "s_end": k2c.S_TOWN_START, "lateral_offset_m": 3.2, "speed_limit_kmh": 60, "selectable": False},
        "tt_madagui": {"label_vi": "Thị Trấn Mađaguôi (QL.20)", "label_en": "Madaguoi Town (QL.20)", "sector_id": k2c.SECTOR_ID, "s_m": 19820.0, "s_start": k2c.S_TOWN_START, "s_end": k2c.S_TOWN_END, "lateral_offset_m": 3.2, "speed_limit_kmh": 50, "selectable": False},
        "tram_xang_madagui": {"label_vi": "Trạm Xăng Dầu Madagui", "label_en": "Madagui Fuel Station", "sector_id": k2c.SECTOR_ID, "s_m": k2c.S_FUEL_M, "s_start": k2c.S_FUEL_M, "s_end": k2c.S_FUEL_M, "lateral_offset_m": 0.0, "speed_limit_kmh": 20, "selectable": False, "spawn_edge_id": "sr_madagui_fuel_bay", "edge_id": "sr_madagui_fuel_bay", "spawn_s_m": net["fuel_edge_s"], "edge_s_m": net["fuel_edge_s"], "spawn_pos": [fx, fy, fz], "spawn_forward": net["fuel_fwd"]},
        "madagui": {"label_vi": "Madagui - Ranh Giới Lâm Đồng", "label_en": "Madagui - Lam Dong Gateway", "sector_id": k2c.SECTOR_ID, "s_m": k2c.S_SPAWN_MADAGUI_M, "s_start": k2c.S_TOWN_END, "s_end": k2c.S_END_M, "lateral_offset_m": 3.2, "speed_limit_kmh": 50, "selectable": True},
        "rest_madagui_ql20": {"label_vi": "Trạm Dừng Chân Madagui", "label_en": "Madagui Coach Rest Stop", "sector_id": k2c.SECTOR_ID, "s_m": k2c.S_REST_M, "s_start": k2c.S_REST_M, "s_end": k2c.S_REST_M, "lateral_offset_m": 0.0, "speed_limit_kmh": 20, "selectable": False, "spawn_edge_id": "sr_madagui_rest_bay", "edge_id": "sr_madagui_rest_bay", "spawn_s_m": net["rest_edge_s"], "edge_s_m": net["rest_edge_s"], "spawn_pos": [rx, ry, rz], "spawn_forward": net["rest_fwd"]},
    }
    for zid, zobj in zones_update.items(): assert len(zobj["label_vi"]) <= 28, f"Zone '{zid}' label_vi > 28 chars!"
    pois_add = [
        {"id": "poi_ranh_gioi_lam_dong", "kind": "pass", "label_vi": "Ranh Giới Tỉnh Lâm Đồng (QL.20)", "label_en": "Lam Dong Provincial Border (QL.20)", "s_m": k2c.S_GANTRY_M, "x": r2(gt_x), "z": r2(gt_z), "zone_id": "ranh_gioi_lam_dong"},
        {"id": "poi_cau_da_huoai", "kind": "landmark", "label_vi": "Cầu Đạ Huoai - Suối Đạ Guôi", "label_en": "Da Huoai Bridge - Da Guoi Creek", "s_m": 19347.0, "x": r2(br_x), "z": r2(br_z), "zone_id": "ranh_gioi_lam_dong"},
        {"id": "poi_tram_xang_madagui", "kind": "fuel", "label_vi": "Trạm Xăng Dầu Madagui", "label_en": "Madagui Fuel Station", "s_m": k2c.S_FUEL_M, "x": r2(fx), "z": r2(fz), "zone_id": "tram_xang_madagui"},
        {"id": "poi_nga_ba_dt721", "kind": "pass", "label_vi": "Ngã Ba ĐT.721 - Đường Trần Phú", "label_en": "DT.721 Junction - Tran Phu Ave", "s_m": k2c.S_DT721_M, "x": r2(dt_x), "z": r2(dt_z), "zone_id": "madagui"},
        {"id": "poi_ho_madaguoi", "kind": "landmark", "label_vi": "Hồ Cảnh Quan Ma Đa Guôi", "label_en": "Ma Da Guoi Scenic Lake", "s_m": 20540.0, "x": r2(lk_x), "z": r2(lk_z), "zone_id": "madagui"},
        {"id": "poi_cong_rung_madagui", "kind": "landmark", "label_vi": "Cổng Rừng Sinh Thái Madagui", "label_en": "Madagui Eco-Forest Gate", "s_m": k2c.S_ECO_GATE_M, "x": r2(eg_x), "z": r2(eg_z), "zone_id": "madagui"},
        {"id": "poi_rest_madagui", "kind": "rest", "label_vi": "Trạm Dừng Chân Madagui (+6h)", "label_en": "Madagui Coach Rest Stop (+6h)", "s_m": k2c.S_REST_M, "x": r2(rx), "z": r2(rz), "zone_id": "rest_madagui_ql20"},
        {"id": "poi_seg04_km02_turnaround", "kind": "terminal", "label_vi": "Madagui - Chân Đèo Chuối (Quay Đầu Km 20.76)", "label_en": "Madagui - Deo Chuoi Foot (Km 20.76 Turnaround)", "s_m": 20750.0, "x": r2(ta_x), "z": r2(ta_z), "zone_id": "madagui"},
    ]
    cps_add = [{"x": r2(cor.xz(float(sv), 0.0)[0]), "y": r2(k2c.y_ground_full(float(sv))), "z": r2(cor.xz(float(sv), 0.0)[1]), "width_m": r2(k2c.width_km02(float(sv))), "bank_deg": 0.0, "zone": "ranh_gioi_lam_dong" if sv < k2c.S_TOWN_START else ("tt_madagui" if sv < k2c.S_TOWN_END else "madagui")} for sv in range(19120, 20761, 20)]
    sector_entry = {"id": k2c.SECTOR_ID, "index": 4, "s_start_m": k2c.S_SEC_START_M, "s_end_m": k2c.S_END_M, "data_path": f"res://data/routes/rt01_saigon_dalat/sectors/{k2c.SECTOR_ID}.json", "json_path": f"res://data/routes/rt01_saigon_dalat/sectors/{k2c.SECTOR_ID}.json", "baked_path": f"res://assets/routes_baked/rt01_saigon_dalat/{k2c.SECTOR_ID}.scn", "connector_in": connector_in, "connector_out": net["connector_out"]}
    rm_cur = json.load(open(ROUTE_MANIFEST_PATH, "r", encoding="utf-8"))
    exp_sel = (*SELECTABLE_ZONES_13, "deo_chuoi") if isinstance((rm_cur.get("zones") or {}).get("deo_chuoi"), dict) and rm_cur["zones"]["deo_chuoi"].get("selectable") is True else SELECTABLE_ZONES_13
    res = sync_route_manifests(ROUTE_MANIFEST_PATH, CATALOG_MANIFEST_PATH, sector_entry, DISPLAY_NAME_VI, k2c.S_END_M, zones_update=zones_update, pois_replace_ids=("poi_seg04_km01_turnaround", "poi_seg04_km02_turnaround"), pois_add=pois_add, control_points_replace_zones=("ranh_gioi_lam_dong", "tt_madagui", "tram_xang_madagui", "madagui", "rest_madagui_ql20"), control_points_add=cps_add, expected_selectable_zones=exp_sel)
    for mp in (ROUTE_MANIFEST_PATH, CATALOG_MANIFEST_PATH):
        doc = json.load(open(mp, "r", encoding="utf-8")); doc["display_name_en"] = DISPLAY_NAME_EN; _atomic_write_json(mp, doc)
    return res


def main() -> int:
    geo_km02, surf_km02, rng = json.load(open(GEO_KM02_PATH, "r", encoding="utf-8")), json.load(open(SURF_KM02_PATH, "r", encoding="utf-8")), random.Random(20260222)
    prefix, km01_ml_cps = load_clean_km01_prefix()
    cor, meta = k2c.build_unified_s04_corridor(km01_ml_cps, geo_km02)
    net = k2c.build_km02_network(cor, meta)

    all_edges, all_scenic, all_aprons = list(prefix["road_graph"]["edges"]) + net["edges"], list(prefix["scenic_roads"]) + net["scenic_roads"], list(prefix["junction_aprons"]) + net["junction_aprons"]
    road_idx, drivable_idx = RoadClearanceIndex(all_edges, all_scenic, all_aprons), RoadClearanceIndex(all_edges, [], [])
    bbox_xz, dem_hf, dem_y_fn = k2c.make_s04_full_dem_heightfield(cor, net["river_polygons"])

    lots_pre, _, _, _ = build_km02_surfaces_and_unified_horizons(cor, surf_km02, road_idx, net, [])
    ws = k2c.build_km02_heroes_and_water_scene(cor, net, road_idx, list(prefix["paved_lots"]) + lots_pre, dem_y_fn, rng)
    bldg_k2, rev62_fol, rev62_props, rev62_lu, bldg_obbs = build_km02_buildings(cor, geo_km02, road_idx, drivable_idx, ws["hero_obbs"], net, dem_y_fn, rng)
    lots_k2, lu_k2, tz_k2, horizons = build_km02_surfaces_and_unified_horizons(cor, surf_km02, road_idx, net, rev62_lu)
    all_paved_lots = list(prefix["paved_lots"]) + lots_k2
    all_lot_polys = [(lt.get("flat_terrace") is True, [(float(p[0]), float(p[-1])) for p in (lt.get("points_xz") or ())]) for lt in all_paved_lots if len(lt.get("points_xz") or ()) >= 3]
    all_lot_records = [(lt.get("flat_terrace") is True, float(lt["y"]) if lt.get("y") is not None else None, [(float(p[0]), float(p[-1])) for p in (lt.get("points_xz") or ())]) for lt in all_paved_lots if len(lt.get("points_xz") or ()) >= 3]
    all_lu_pre = list(prefix["landuse_zones"]) + lu_k2
    all_urb_polys = [[(float(p[0]), float(p[-1])) for p in lu["polygon_xz"]] for lu in all_lu_pre if str(lu.get("group") or lu.get("kind") or "") in ("urban", "industrial")]
    props_k2, wires_k2, fences_k2, pole_lamp_tl_pts, veh_pts = build_km02_props_wires_fences(cor, road_idx, bldg_obbs, bldg_k2, net, ws["water_props"], rev62_props, all_lot_records, dem_y_fn, rng)
    fol_k2 = build_km02_foliage(cor, road_idx, bldg_obbs, net, rev62_fol, all_lot_records, all_urb_polys, pole_lamp_tl_pts, veh_pts, dem_y_fn, rng) + ws["reeds"]

    all_heroes, all_bldgs, all_fol, all_props, all_lu = list(prefix["hero_placements"]) + ws["heroes"], list(prefix["buildings"]) + bldg_k2, list(prefix["foliage"]) + fol_k2, list(prefix["props"]) + props_k2, all_lu_pre

    # Hard Programmatic Invariants: Water Bounds & Clearance, Vehicle Grounding, Shrub-Lot/Urban/Vehicle, Ribbon, 0 Throat Lamps
    water_polys = [[(float(p[0]), float(p[-1])) for p in rp["points_xz"]] for rp in net["river_polygons"]]
    for rp in net["river_polygons"]:
        assert all(abs(cor.to_slat(float(p[0]), float(p[-1]))[1]) <= 148.0 for p in rp["points_xz"]), f"River {rp['id']} exceeds |lat|<=148m Near-DEM safety bound!"
    for f in fol_k2:
        ast = str(f.get("asset") or "")
        if ast in ("foliage_vn_river_reeds_clump", "foliage_vn_water_hyacinth_patch"): continue
        fx, fz = float(f["pos"][0]), float(f["pos"][2])
        req_w = 8.8 if ("forest_" in ast or "treeline" in ast) else (4.6 if ("palm" in ast or "banana" in ast) else (5.8 if ast.startswith("tree_") else 4.0))
        assert _clear_water(fx, fz, req_w, water_polys), f"Foliage {ast} at ({fx},{fz}) violates water margin {req_w}m!"
    veh_props = [p for p in all_props if any(k in str(p.get("asset") or "") for k in ("motorbike_row", "parking_car", "parking_suv", "parked_", "traffic_vn_"))]
    for vp in veh_props:
        if vp.get("km_tag") == "km02":
            vx, vy, vz = (float(c) for c in vp["pos"])
            exp_y = _expected_veh_surface_y(vx, vz, all_lot_records, dem_y_fn)
            assert abs(vy - exp_y) <= 0.03, f"Km 02 vehicle {vp['asset']} s={vp.get('s_m')} grounding delta {vy - exp_y:+.3f}m > 0.03m!"
    all_fol = [f for f in all_fol if not (str(f.get("asset") or "").startswith("shrub_") and any(math.hypot(float(f["pos"][0]) - float(v["pos"][0]), float(f["pos"][2]) - float(v["pos"][2])) < 5.8 for v in veh_props))]
    shrub_pts = [(float(f["pos"][0]), float(f["pos"][2])) for f in all_fol if str(f.get("asset") or "").startswith("shrub_")]
    assert not (shrub_pts and veh_props) or min(math.hypot(sx - float(v["pos"][0]), sz - float(v["pos"][2])) for sx, sz in shrub_pts for v in veh_props) >= 5.8, "Shrub < 5.8 m from parked vehicle!"
    for f in all_fol:
        if f.get("km_tag") == "km02" and str(f.get("asset") or "").startswith("shrub_"):
            sx, sz = float(f["pos"][0]), float(f["pos"][2])
            assert all(k2c.dist_to_poly_xz(sx, sz, fp) >= 1.0 for _, fp in all_lot_polys), f"Km 02 shrub on paved_lot at ({sx},{sz})!"
            assert all(k2c.dist_to_poly_xz(sx, sz, up) >= 1.0 for up in all_urb_polys), f"Km 02 shrub on urban concrete at ({sx},{sz})!"
    urb_polys = all_urb_polys
    assert all(any(point_in_polygon_xz(*cor.xz(float(sv_u), lv_u), up) for up in urb_polys) for sv_u in range(19405, 20258, 10) for lv_u in (-7.2, -10.0, 7.2, 10.0)), "Km 02 urban landuse bow gap!"
    for lu in lu_k2:
        if str(lu.get("group") or "") == "urban":
            pts = lu["polygon_xz"]
            for i in range(len(pts) // 2 - 1):
                mx, mz = 0.5 * (pts[i][0] + pts[i + 1][0]), 0.5 * (pts[i][1] + pts[i + 1][1]); sm_m, lm_m = cor.to_slat(mx, mz)
                if abs(lm_m) <= 10.0:
                    cx, cz = cor.xz(sm_m, math.copysign(6.4, lm_m))
                    assert math.hypot(mx - cx, mz - cz) <= 0.15, f"Urban ribbon {lu['id']} chord dev > 0.15m!"
    ta_aprons = [[(float(p[0]), float(p[2])) for p in ap["polygon_xyz"]] for ap in all_aprons if "turnaround" in str(ap.get("id") or "")]
    assert all(k2c.dist_to_poly_xz(float(p["pos"][0]), float(p["pos"][2]), tap) >= 4.0 for p in all_props if str(p.get("asset") or "") == "prop_vn_lamp_single_curved" for tap in ta_aprons), "Throat lamp < 4.0 m from turnaround!"

    sector_payload: dict[str, Any] = {
        **prefix, "stage": "v0.2.22_km02", "s_start_m": k2c.S_SEC_START_M, "s_end_m": k2c.S_END_M, "total_length_m": k2c.TOTAL_SEC_LEN_M,
        "water_y_m": k2c.WATER_Y_CREEK_M, "bbox_metric_xz": bbox_xz, "connector_in": prefix["connector_in"], "connector_out": net["connector_out"],
        "survey_evidence": {**dict(prefix.get("survey_evidence") or {}), "km02": build_survey_evidence_km02(dem_hf)},
        "road_graph": {"nodes": list(prefix["road_graph"]["nodes"]) + net["nodes"], "edges": all_edges, "sector_connectors": {"in": prefix["connector_in"], "out": net["connector_out"]}},
        "junction_aprons": all_aprons, "dem_heightfield": dem_hf, "river_polygons": net["river_polygons"], "bridge_spans": net["bridge_spans"],
        "hero_placements": all_heroes, "hero_pois": all_heroes, "buildings": all_bldgs, "foliage": all_fol,
        "verge_clutter": make_verge_clutter_config(density_scale=0.76, vis_range_m=92.0, max_instances=2100),
        "props": all_props, "interact_zones": list(prefix["interact_zones"]) + net["interact_zones"],
        "crosswalks": list(prefix.get("crosswalks") or []) + net["crosswalks"], "overhead_wires": list(prefix["overhead_wires"]) + wires_k2,
        "fences": list(prefix["fences"]) + fences_k2, "city_blocks": [], "treeline_curtains": [], "landuse_zones": all_lu,
        "terrain_zones": list(prefix["terrain_zones"]) + tz_k2, "paved_lots": all_paved_lots, "scenic_roads": all_scenic,
        "horizon_25d_ribbons": horizons, "far_ring_band": "forest",
    }

    audit_res = validate_sector_payload(sector_payload, road_idx=road_idx, corridor=cor, y_fn=k2c.y_ground_full, max_step_m=0.015, min_turn_radius_m=21.5, min_foliage_sw_clearance_m=0.10, max_dem_poke_m=-0.02)
    k2_grade, g_eid, g_s = km01._max_mainline_grade_pct([e for e in net["edges"] if e.get("is_mainline")])
    assert k2_grade <= 1.20, f"Km 02 mainline 10m chord grade {k2_grade}% > 1.20% at {g_eid} s={g_s}m!"
    req_s19 = {"hero_madagui_lamdong_border_gantry", "hero_madagui_fuel_station", "hero_madagui_eco_forest_gate", "hero_madagui_rest_stop", "tree_vn_bamboo_clump_tall", "forest_vn_rainforest_canopy_3t"}
    used = {str(it.get("asset") or "") for k in ("hero_placements", "buildings", "foliage", "props") for it in sector_payload[k]}
    assert not (req_s19 - used), f"Missing Stage 19 asset(s): {sorted(req_s19 - used)}"
    iz_ids = {str(z.get("id") or "") for z in sector_payload["interact_zones"]}
    assert {"fuel_madagui_ql20", "rest_madagui_ql20", "turnaround_seg04_km02"} <= iz_ids and "turnaround_seg04_km01" not in iz_ids
    assert not audit_text_neutrality_and_emoji(json.dumps(sector_payload, ensure_ascii=False)), "Neutrality/Emoji violation!"
    ml_pts = [(s[1], s[3]) for s in cor.samples[::4]]
    for h in horizons:
        min_hd = min(math.hypot(float(p[0]) - mx, float(p[1]) - mz) for p in h["points_xz"] for mx, mz in ml_pts)
        assert min_hd >= 680.0, f"Horizon {h['id']} too close to mainline: {min_hd:.1f}m < 680m!"
    assert sum(1 for b in all_bldgs if b.get("asset") == "kit_vn_midrise_cluster_6f") >= 4, "REV63_VERTICALITY requires >= 4 midrise clusters!"
    aabbs = v0215.load_catalog_true_aabbs()
    pw_s04 = v0218.audit_sector(sector_payload, aabbs)
    assert pw_s04["total_issues"] == 0, f"seg_04 Km 02 pole/wire 7-check audit failed: {pw_s04}"

    text_out = json.dumps(sector_payload, ensure_ascii=False, separators=(",", ":")) + "\n"
    tmp_p = f"{SEG04_JSON_PATH}.tmp.{os.getpid()}"
    with open(tmp_p, "w", encoding="utf-8", newline="\n") as f: f.write(text_out)
    os.replace(tmp_p, SEG04_JSON_PATH)
    man_res = sync_manifests_km02(cor, net, prefix["connector_in"])

    c_out = net["connector_out"]; sx_sp, sy_sp, sz_sp, _, _, srx, srz = cor.frame_at(k2c.S_SPAWN_MADAGUI_M)
    _cnt = lambda lst, ast: sum(1 for it in lst if it.get("asset") == ast)
    print(f"[OK] Wrote {SEG04_JSON_PATH} ({len(text_out.encode('utf-8')) / 1024.0:.1f} KB, 3.24 km unified Km01+Km02)\n"
          f"     connector_out n_ml_20760: pos={c_out['pos']} tan={c_out['tangent']} yaw={c_out['yaw_rad']} ({c_out['yaw_deg']}deg)\n"
          f"     madagui spawn #13 (s={k2c.S_SPAWN_MADAGUI_M}m, lat=+3.2m): pos={[r2(sx_sp + srx * 3.2), r2(sy_sp), r2(sz_sp + srz * 3.2)]} yaw={round(cor.yaw_at(k2c.S_SPAWN_MADAGUI_M), 4)}\n"
          f"     LIVE POIs: fuel_madagui_ql20={net['fuel_lane_pos']} (edge_s={net['fuel_edge_s']}) | rest_madagui_ql20={net['rest_lane_pos']} (edge_s={net['rest_edge_s']})\n"
          f"     Km 02 max_grade={k2_grade:.2f}% ({g_eid} s={g_s}m) | nodes={len(sector_payload['road_graph']['nodes'])} edges={len(all_edges)} aprons={len(all_aprons)}\n"
          f"     Stage19+20: bamboo={_cnt(all_fol,'tree_vn_bamboo_clump_tall')} rainforest3t={_cnt(all_fol,'forest_vn_rainforest_canopy_3t')} macro_carpet={_cnt(all_fol,'forest_vn_macro_jungle_carpet')} verge_ferns={_cnt(all_fol,'shrub_vn_pass_verge_ferns_strip')} reeds_suoi={ws['reeds_suoi_count']} reeds_lake={ws['reeds_lake_count']} heroes={len(all_heroes)}\n"
          f"     Totals: bldg={len(all_bldgs)} fol={len(all_fol)} props={len(all_props)} (veh={len(veh_props)}, TL={audit_res['traffic_lights']}) wires={len(sector_payload['overhead_wires'])}\n"
          f"     Poles/Wires seg_04: poles={pw_s04['poles']} wires={pw_s04['pole_wires']} issues={pw_s04['total_issues']} (0/0/0/0/0/0/0)\n"
          f"     Audit: overlaps={audit_res['overlap_count']} apron_issues={audit_res['apron_issue_count']} max_step={audit_res['max_step_m']:.4f}m dem_poke={audit_res['max_dem_poke']:+.3f}m unique_GLBs={audit_res['unique_assets']}\n"
          f"     Manifests: {man_res['distance_km']} km | sectors={man_res['sectors_count']} | selectable={len(man_res['selectable_zones'])} | pois={man_res['pois_count']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
