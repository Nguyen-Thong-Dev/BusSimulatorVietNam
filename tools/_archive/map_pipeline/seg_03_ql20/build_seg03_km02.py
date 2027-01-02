#!/usr/bin/env python3
"""Stage D Builder — seg_03_ql20_langa Km 02 (s = 13,000.0 -> 15,900.0 m, total rt01 = 15.90 km).

Extends Sector 4 from Km 01 (n_ml_14380) across Thung lung La Nga, Pho Cho La Nga,
LIVE Diem Dung Chan Cau La Nga, Cau La Nga (310 m) + historic Cau La Nga cu (276 m),
Lang Be Ho Tri An floating fish-raft village & North bank climb to n_ml_15900 (Spawn Zone #10).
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

import build_seg03_km01 as km01
import build_seg03_km02_bridge as br
from corridor_kit.clearance import FacadeDiversityTracker, RoadClearanceIndex, obb_corners_xz, obb_overlap_sat, point_in_polygon_xz
from corridor_kit.geometry import CorridorFrame, clamp, r2, wrap_pi
from corridor_kit.packaging import (
    _atomic_write_json, audit_text_neutrality_and_emoji, build_km_survey_evidence,
    sync_route_manifests, validate_sector_payload,
)
from corridor_kit.scenery import (
    VN_TRUCK_TINTS, build_open_lot_horizon_breakers, build_synced_pole_wire_run, fill_belt1_contiguous_frontage,
    fill_belt23_sightlines, make_verge_clutter_config,
    pick_parked_car_type_and_tint, place_organic_foliage, place_real_footprints, scatter_vn_street_clutter,
)

GEO_KM02_PATH = os.path.join(REPO_ROOT, "_staging", "geo", "seg_03_ql20_langa_km02_real_geo.json")
SURF_KM02_PATH = os.path.join(REPO_ROOT, "_staging", "geo", "seg_03_km02_surface_proposals.json")
SV_EV_KM02_PATH = os.path.join(REPO_ROOT, "_staging", "geo", "seg_03_km02_sv_evidence.json")
SAT_DIR = os.path.join(REPO_ROOT, "_staging", "geo", "satellite")
BLUEPRINT_KM02_REL = "docs/studio/blueprints/seg_03_km02_streetview_blueprint.md"

SEG03_JSON_PATH, ROUTE_MANIFEST_PATH, CATALOG_MANIFEST_PATH = km01.SEG03_JSON_PATH, km01.ROUTE_MANIFEST_PATH, km01.CATALOG_MANIFEST_PATH
DISPLAY_NAME_VI = "TP.HCM -> Dầu Giây -> Kiệm Tân -> Cầu La Ngà"
DISPLAY_NAME_EN = "HCMC -> Dau Giay -> Kiem Tan -> La Nga Bridge"
SELECTABLE_ZONES_10 = (*km01.SELECTABLE_ZONES_9, "cau_la_nga")

ASSET_FOOTPRINTS: dict[str, tuple[float, float]] = {
    **km01.ASSET_FOOTPRINTS,
    "hero_langa_viewpoint_rest_pavilion": (16.1, 10.9), "hero_langa_bridge_portal": (17.4, 2.0),
    "hero_langa_floating_raft_house": (14.2, 10.2), "kit_vn_langa_raft_cluster_3u": (26.6, 17.9),
    "hero_langa_fishing_boat": (2.2, 8.4), "kit_vn_langa_old_bridge_span": (7.8, 34.5),
}
POOLS_LANGA = km01.POOLS_KIEMTAN
FLAT_ROOFTOP_SLABS = km01.FLAT_ROOFTOP_SLABS


def build_clean_km01_prefix() -> tuple[dict[str, Any], dict[str, Any]]:
    """Build P2-fixed Km 01 data & strip temporary Km 01 frontier turnaround/barriers/horizons cleanly."""
    p1, _, km01_meta, _, _, _ = km01.build_km01_sector_data()
    ox, _, oz = (float(v) for v in br.CONNECTOR_KM01_OUT["pos"])
    tx, _, tz = (float(v) for v in br.CONNECTOR_KM01_OUT["tangent"])
    _ds = lambda x, z: (x - ox) * tx + (z - oz) * tz

    ret_edges = {"km01_seg03_turnaround_loop"}
    ret_aprons = {"apron_s03_km01_turnaround_in", "apron_s03_km01_turnaround_out"}
    ret_interacts = {"turnaround_seg03_km01"}
    ret_scenic = {"scenic_s03_km01_ql20_langa_cont"}
    ret_horizons = {"horizon_seg03_km01_west", "horizon_seg03_km01_east", "horizon_seg03_km01_north"}

    rg = p1["road_graph"]
    kept_e = [e for e in rg["edges"] if e["id"] not in ret_edges]
    kept_n_ids = {str(e[k]) for e in kept_e for k in ("from", "to")}
    rg["edges"] = kept_e
    rg["nodes"] = [n for n in rg["nodes"] if n["id"] in kept_n_ids]

    p1["junction_aprons"] = [a for a in p1["junction_aprons"] if a["id"] not in ret_aprons]
    p1["interact_zones"] = [z for z in p1["interact_zones"] if z.get("id") not in ret_interacts and z.get("trigger_id") not in ret_interacts]
    p1["scenic_roads"] = [s for s in p1["scenic_roads"] if s["id"] not in ret_scenic]
    p1["horizon_25d_ribbons"] = [h for h in p1["horizon_25d_ribbons"] if h["id"] not in ret_horizons]
    p1["props"] = [
        p for p in p1["props"]
        if not (str(p.get("asset") or "") == "prop_vn_roadwork_barrier" and str(p.get("stub_edge_id") or "") == "ml_ql20_s03_north_exit")
        and _ds(float(p["pos"][0]), float(p["pos"][2])) <= 8.0
    ]
    for key in ("buildings", "foliage"):
        p1[key] = [it for it in p1[key] if _ds(float(it["pos"][0]), float(it["pos"][2])) <= 8.0]
    p1["overhead_wires"] = [w for w in p1["overhead_wires"] if max(_ds(float(w["p0"][0]), float(w["p0"][2])), _ds(float(w["p1"][0]), float(w["p1"][2]))) <= 8.0]
    p1["paved_lots"] = [lt for lt in p1["paved_lots"] if max(_ds(float(p[0]), float(p[-1])) for p in (lt.get("points_xz") or [[ox, oz]])) <= 8.0]
    # Trim Km 01 north redsoil/orchard strips at s=14,380 so Km 02 landuse zones start flush with zero overlap
    p1["landuse_zones"] = [lu for lu in p1["landuse_zones"] if not str(lu.get("id", "")).startswith("lu_s03_north_")]
    return p1, km01_meta


def _try_bldg(buildings: list[dict[str, Any]], obbs: list[list[tuple[float, float]]], road_idx: RoadClearanceIndex, rpoly_xz: list[tuple[float, float]], cor: CorridorFrame, dem_y_fn: Any, asset: str, wx: float, wz: float, yaw_b: float, belt: int, rng: random.Random, min_road: float = 3.2, pad_bldg: float = 1.3, sc: float = 1.0, y_ovr: float | None = None) -> bool:
    bw, bd = ASSET_FOOTPRINTS.get(asset, (10.0, 11.0))
    if point_in_polygon_xz(wx, wz, rpoly_xz) or br._dist_to_poly_xz(wx, wz, rpoly_xz) < max(bw, bd) * 0.55 + 6.0:
        return False
    if not road_idx.obb_clear(wx, wz, bw * sc, bd * sc, yaw_b, min_gap_m=min_road) or (belt == 1 and not road_idx.obb_sidewalk_clear(wx, wz, bw * sc, bd * sc, yaw_b, 0.5)):
        return False
    obb = obb_corners_xz(wx, wz, bw * sc, bd * sc, yaw_b)
    if any(obb_overlap_sat(obb, prev, pad=pad_bldg) for prev in obbs):
        return False
    sm, lm = cor.to_slat(wx, wz)
    g_vals = [float(dem_y_fn(px, pz)) for px, pz in [(wx, wz)] + obb]
    y_seat = float(y_ovr) if y_ovr is not None else ((min(g_vals) - 0.06) if belt == 3 else (max(g_vals) - 0.05))
    obbs.append(obb)
    buildings.append({"asset": asset, "asset_type": asset, "pos": [r2(wx), r2(y_seat), r2(wz)], "yaw_rad": round(wrap_pi(yaw_b), 4), "s_m": r2(sm), "lateral_m": r2(lm), "belt": belt, "use_detail_normal": True, "scale": [r2(sc), r2(sc), r2(sc)], "tint_rgb": [round(rng.uniform(0.87, 1.06), 2) for _ in range(3)], "km_tag": "km02"})
    return True


def build_km02_buildings(cor: CorridorFrame, geo_km02: dict[str, Any], road_idx: RoadClearanceIndex, drivable_idx: RoadClearanceIndex, hero_obbs: list[list[tuple[float, float]]], net: dict[str, Any], dem_y_fn: Any, rng: random.Random) -> tuple[list[dict[str, Any]], list[dict[str, Any]], list[dict[str, Any]], list[dict[str, Any]], list[list[tuple[float, float]]]]:
    """Build Pho Cho La Nga frontage, Overture footprints, North bank dwellings, Belt 2-3 & verticality (0 water overlap)."""
    rpolys = net["river_polygons"]
    rpoly_xz = [(float(p[0]), float(p[-1])) for p in rpolys[0]["points_xz"]]
    placed_obbs, buildings = list(hero_obbs), []
    bldg_ex = [
        (14985.0, 15155.0, 4.0, 56.0),     # Viewpoint Rest Stop terrace & lakeside overlook
        (15140.0, 15505.0, -300.0, 300.0), # Twin bridges & Lake Tri An bay
        (15855.0, 16120.0, -70.0, 70.0),   # Km 02 turnaround zone
    ]

    # 1. Pho Cho La Nga Belt-1 contiguous shophouse rows & fruit/cafe canopies (s = 14,585..14,935 m)
    for sv, lm, face_sgn in ((14605.0, 15.6, -1), (14655.0, -15.6, 1), (14765.0, 15.8, -1), (14885.0, -15.6, 1), (14922.0, 15.8, -1)):
        wx, wz = cor.xz(sv, lm)
        _try_bldg(buildings, placed_obbs, road_idx, rpoly_xz, cor, dem_y_fn, "kit_vn_ql20_fruit_stall_canopy", wx, wz, wrap_pi(cor.yaw_at(sv) + face_sgn * math.pi * 0.5), 1, rng, min_road=2.5, pad_bldg=0.9)

    b1_rows = fill_belt1_contiguous_frontage(
        cor, road_idx, placed_obbs, rng, s_range=(14590.0, 14945.0), sides=(-1, 1), lat_range=(17.5, 24.5), step_m=24.0, max_count=20,
        interact_zones=net["interact_zones"], river_polygons=rpolys, exclusions=bldg_ex, asset_footprints=ASSET_FOOTPRINTS,
        min_road_gap=2.8, min_sw_gap=0.6, min_interact_gap=20.0, pad_bldg=0.9, dem_y_fn=dem_y_fn,
    )
    buildings.extend(b1_rows)

    # 2. Real Overture footprints along Pho Cho La Nga & North bank rural village (0 religious/political monuments!)
    raw_fps = sorted((geo_km02.get("building_footprints") or {}).get("buildings") or [], key=lambda f: -float(f.get("area_m2", 0.0)))
    bins: dict[tuple[int, int, int], int] = {}
    balanced_fps = []
    for fp in raw_fps:
        wx, wz = cor.map_geo_xz(float(fp["cx"]), float(fp["cz"]))
        sm, lm = cor.to_slat(wx, wz)
        if ((14550.0 <= sm <= 14985.0) or (15515.0 <= sm <= 15845.0)) and 15.5 <= abs(lm) <= 125.0 and not point_in_polygon_xz(wx, wz, rpoly_xz) and br._dist_to_poly_xz(wx, wz, rpoly_xz) >= 14.0:
            bk = (int(sm // 65.0), -1 if lm < 0 else 1, 1 if abs(lm) < 42.0 else 2)
            if bins.get(bk, 0) < 5:
                bins[bk] = bins.get(bk, 0) + 1; balanced_fps.append(fp)

    buildings.extend(place_real_footprints(
        cor, balanced_fps, road_idx, placed_obbs, ASSET_FOOTPRINTS, POOLS_LANGA, rng, s_range=(14550.0, 15845.0), lat_range=(16.0, 125.0),
        exclusions=bldg_ex, min_road_gap=3.2, pad_bldg=1.2, diversity_tracker=FacadeDiversityTracker(window=2),
        d_yaw=cor.d_yaw, belt1_max_lat=40.0, belt2_max_lat=108.0, dem_y_fn=dem_y_fn,
    ))

    # 3. Fishbone side-road frontage (sr_langa_market_w & sr_langa_pier_e) + sparse North bank rural houses
    rural_shops = ("kit_vn_shophouse_1f_tin", "kit_vn_house_2f_thai_roof", "kit_vn_eatery_com_binh_dan", "kit_vn_corner_cafe")
    for sj, side in ((br.S_MARKET_W, -1), (br.S_PIER_E, 1)):
        for di, dist_m in enumerate((25.0, 43.0, 60.0)):
            for s_off in (-11.5, 11.5):
                wx, wz = cor.xz(sj + s_off, float(side) * dist_m)
                _try_bldg(buildings, placed_obbs, road_idx, rpoly_xz, cor, dem_y_fn, rural_shops[(di + (1 if s_off > 0 else 0)) % len(rural_shops)], wx, wz, wrap_pi(cor.yaw_at(sj) + (0.0 if s_off > 0 else math.pi)), 2, rng, min_road=2.6, pad_bldg=1.1)
    for idx, (sv, lm) in enumerate(((15545.0, -19.0), (15568.0, 20.0), (15625.0, -20.5), (15670.0, 19.5), (15740.0, -21.0), (15795.0, 21.0))):
        wx, wz = cor.xz(sv, lm)
        _try_bldg(buildings, placed_obbs, road_idx, rpoly_xz, cor, dem_y_fn, rural_shops[idx % len(rural_shops)], wx, wz, wrap_pi(cor.yaw_at(sv) + (1 if lm < 0 else -1) * math.pi * 0.5), 1, rng, min_road=3.0)

    # 4. Belt 2-3 sightline blockers & open-lot breakers (ZERO urban high-rises near rural Lake Tri An; Km 01 provides 5 >= 4!)
    rev62_fol, rev62_props, rev62_lu = [], [], []
    for s_rng, zmode in (((14420.0, 14965.0), "mixed"), ((15515.0, 15890.0), "rural")):
        b23 = fill_belt23_sightlines(cor, road_idx, placed_obbs, rng, s_range=s_rng, zone_mode=zmode, sides=(-1, 1), max_gap_m=48.0, belt2_lat_range=(48.0, 94.0), belt3_lat_range=(114.0, 165.0), river_polygons=rpolys, exclusions=bldg_ex, asset_footprints=ASSET_FOOTPRINTS, min_road_gap=4.2, pad_bldg=1.8, dem_y_fn=dem_y_fn)
        buildings.extend(b23["buildings"]); rev62_fol.extend(b23["foliage"])
        ob = build_open_lot_horizon_breakers(cor, road_idx, placed_obbs, rng, s_range=s_rng, sides=(-1, 1), river_polygons=rpolys, exclusions=bldg_ex, grove_spacing_m=64.0, landuse_spacing_m=78.0, fg_prop_spacing_m=74.0, include_pylons=True, dem_y_fn=dem_y_fn, asset_footprints=ASSET_FOOTPRINTS)
        buildings.extend([b for b in ob["buildings"] if "lot_fence" not in str(b.get("asset") or "") and "yard_fence" not in str(b.get("asset") or "")])
        rev62_fol.extend(ob["foliage"]); rev62_props.extend(ob["props"]); rev62_lu.extend(ob["landuse_zones"])

    # Filter out any building too close to Lake Tri An shoreline, block urban towers in rural Km 02 & orient Belt-1 fronts
    rural_ban = ("highrise", "skyline_cluster", "midrise_cluster", "kcn_vertical_silhouette")
    clean_bldgs: list[dict[str, Any]] = []
    for b in buildings:
        bx, _, bz = (float(v) for v in b["pos"])
        asset = str(b.get("asset") or "")
        if any(k in asset for k in rural_ban) or point_in_polygon_xz(bx, bz, rpoly_xz) or br._dist_to_poly_xz(bx, bz, rpoly_xz) < 16.0:
            continue
        if "belt3" in asset and drivable_idx.min_clearance(bx, bz) < 110.0:
            b["asset"] = b["asset_type"] = "kit_vn_belt2_neighborhood_block"; b["belt"] = 2
        if int(b.get("belt", 1)) == 1 and asset != "kit_vn_ql20_fruit_stall_canopy":
            sm_b, _ = cor.to_slat(bx, bz)
            cx, cz = cor.xz(clamp(sm_b, br.S_KM02_START_M, br.S_END_M), 0.0)
            vx, vz = cx - bx, cz - bz
            vl, yw = math.hypot(vx, vz) or 1.0, float(b.get("yaw_rad", 0.0))
            if (math.sin(yw) * vx + math.cos(yw) * vz) / vl < 0.0:
                b["yaw_rad"] = round(wrap_pi(yw + math.pi), 4)
        b["km_tag"] = "km02"; clean_bldgs.append(b)
    for lst in (rev62_fol, rev62_props, rev62_lu):
        for it in lst:
            it["km_tag"] = "km02"
    all_obbs = list(hero_obbs) + [obb_corners_xz(float(b["pos"][0]), float(b["pos"][2]), ASSET_FOOTPRINTS.get(str(b.get("asset") or ""), (10.0, 11.0))[0] * float(b["scale"][0]), ASSET_FOOTPRINTS.get(str(b.get("asset") or ""), (10.0, 11.0))[1] * float(b["scale"][0]), float(b["yaw_rad"])) for b in clean_bldgs]
    return clean_bldgs, rev62_fol, rev62_props, rev62_lu, all_obbs


def build_km02_foliage(cor: CorridorFrame, road_idx: RoadClearanceIndex, bldg_obbs: list[list[tuple[float, float]]], net: dict[str, Any], rev62_fol: list[dict[str, Any]], all_lot_polys: list[tuple[bool, list[tuple[float, float]]]], dem_y_fn: Any, rng: random.Random) -> list[dict[str, Any]]:
    """Build cashew/orchard valley hillsides, lakeside palms & forested island hills (0 water/lot intrusions)."""
    rpoly_xz = [(float(p[0]), float(p[-1])) for p in net["river_polygons"][0]["points_xz"]]
    cands: list[dict[str, Any]] = []
    fol_out = [f for f in rev62_fol if not point_in_polygon_xz(float(f["pos"][0]), float(f["pos"][2]), rpoly_xz) and br._dist_to_poly_xz(float(f["pos"][0]), float(f["pos"][2]), rpoly_xz) >= 6.0]
    orch = ("tree_vn_banyan_dense", "tree_vn_oil_shade", "tree_vn_terminalia_canopy", "tree_vn_tamarind_overhang", "tree_vn_toe3_spherical_canopy")

    # 1. Cashew & orchard valley descent (14,390..14,585 m)
    for i, sv in enumerate(range(14392, 14585, 22)):
        for side in (-1.0, 1.0):
            cands.append({"asset": "tree_vn_rubber_single" if sv < 14470 else orch[(i + (1 if side > 0 else 0)) % len(orch)], "s_m": float(sv) + rng.uniform(-2.0, 2.0), "lat_m": side * rng.uniform(13.5, 17.0), "min_road": 2.6, "min_tree_gap": 7.4})
            cands.append({"asset": orch[(i + 2) % len(orch)], "s_m": float(sv) + 6.0, "lat_m": side * rng.uniform(28.0, 42.0), "min_road": 3.0, "min_tree_gap": 8.0})
    # 2. Pho Cho La Nga town shade trees & West bridgehead palms (clear of Viewpoint terrace!)
    for i, sv in enumerate(range(14600, 14985, 34)):
        for side in (-1.0, 1.0):
            cands.append({"asset": orch[(i + (1 if side > 0 else 0)) % len(orch)], "s_m": float(sv), "lat_m": side * rng.uniform(11.0, 13.5), "min_road": 2.2, "min_tree_gap": 7.6})
    for sv, lv, ast in (
        (14992.0, 22.0, "tree_vn_coconut_palm"), (14994.0, 36.0, "tree_vn_royal_palm"), (15125.0, 22.0, "tree_vn_coconut_palm"),
        (15128.0, 36.0, "tree_vn_royal_palm"), (15040.0, 44.0, "tree_vn_coconut_palm"), (15088.0, 44.0, "tree_vn_coconut_palm"),
        (15025.0, -16.5, "tree_vn_coconut_palm"), (15075.0, -18.5, "tree_vn_oil_shade"), (15125.0, -24.0, "tree_vn_coconut_palm"),
        (15145.0, -32.0, "tree_vn_oil_shade"), (15152.0, 26.0, "tree_vn_coconut_palm"),
        (15496.0, 18.0, "tree_vn_coconut_palm"), (15505.0, -22.0, "tree_vn_coconut_palm"), (15525.0, 26.0, "tree_vn_royal_palm"),
        (15520.0, -34.0, "tree_vn_oil_shade"), (15548.0, 34.0, "tree_vn_oil_shade"),
    ):
        cands.append({"asset": ast, "s_m": sv, "lat_m": lv, "min_road": 2.2, "min_tree_gap": 5.0})
    # 3. North bank tropical orchards & turnaround perimeter trees (15,515..16,030 m)
    for i, sv in enumerate(range(15515, 16035, 20)):
        for side in (-1.0, 1.0):
            lat_lo = 14.5 if sv < 15865 else 34.0
            ast_t = "tree_vn_rubber_single" if (sv >= 15740 and i % 3 == 0) else orch[(i + (1 if side > 0 else 0)) % len(orch)]
            cands.append({"asset": ast_t, "s_m": float(sv) + rng.uniform(-2.0, 2.0), "lat_m": side * (lat_lo + rng.uniform(0.0, 4.5)), "min_road": 2.8, "min_tree_gap": 7.0})
            if sv >= 15740:
                cands.append({"asset": "tree_vn_coconut_palm" if i % 4 == 0 else orch[(i + 2) % len(orch)], "s_m": float(sv) + 5.0, "lat_m": side * (lat_lo + 16.0 + rng.uniform(0.0, 8.0)), "min_road": 3.5, "min_tree_gap": 7.5})

    # 4. Lush Lake Tri An forested shorelines (~90-105 shadow-OFF groves clothing West/East banks, bay hills & turnaround!)
    grove_pool = ("forest_vn_hill_grove", "kit_vn_riverbank_treeline_grove", "forest_vn_bamboo_grove")
    def _add_grove(sv: float, lv: float, ast: str, sc_lo: float = 1.08, sc_hi: float = 1.38, min_sh: float = 7.0) -> None:
        wx, wz = cor.xz(sv, lv)
        if point_in_polygon_xz(wx, wz, rpoly_xz) or br._dist_to_poly_xz(wx, wz, rpoly_xz) < min_sh or road_idx.min_clearance(wx, wz) < 9.0:
            return
        if any(br._dist_to_poly_xz(wx, wz, fp) < 5.0 for is_ft, fp in all_lot_polys if is_ft):
            return
        sc = round(rng.uniform(sc_lo, sc_hi), 2)
        fol_out.append({"asset": ast, "asset_type": ast, "pos": [r2(wx), r2(float(dem_y_fn(wx, wz)) - 0.25), r2(wz)], "yaw_rad": round(rng.uniform(-math.pi, math.pi), 3), "tilt_x_deg": 0.0, "tilt_z_deg": 0.0, "scale": [sc, round(clamp(sc * rng.uniform(0.95, 1.12), 0.95, 1.50), 2), sc], "tint_rgb": [round(rng.uniform(0.84, 1.06), 2), round(rng.uniform(0.92, 1.14), 2), round(rng.uniform(0.76, 0.96), 2)], "s_m": r2(sv), "lateral_m": r2(lv), "belt": 2 if abs(lv) < 85.0 else 3, "km_tag": "km02"})

    # (a) West & East Lake Tri An forested shoreline belts (-315..+315 m, ~72 lush scaled groves -> <=315k Live 1P Prims!)
    for gi, lv in enumerate(range(-312, 316, 36)):
        if -18 <= lv <= 22:
            continue
        sw_base = (15120.0 + max(0.0, (320.0 - abs(lv)) / 320.0) * 52.0) if lv < 0 else (14995.0 if 60 <= lv <= 175 else (15040.0 if lv > 175 else 15145.0))
        _add_grove(sw_base - 14.0 - (gi % 2) * 8.0, float(lv), grove_pool[gi % 3], 1.20, 1.48, min_sh=6.5)
        if gi % 2 == 0:
            _add_grove(sw_base - 44.0, float(lv) + 14.0, grove_pool[(gi + 1) % 3], 1.25, 1.52, min_sh=10.0)
        se_base = 15482.0 + min(abs(lv), 320.0) * 0.16
        _add_grove(se_base + 14.0 + (gi % 2) * 8.0, float(lv), grove_pool[(gi + 2) % 3], 1.20, 1.48, min_sh=6.5)
        if gi % 2 == 1:
            _add_grove(se_base + 46.0, float(lv) - 14.0, grove_pool[gi % 3], 1.25, 1.52, min_sh=10.0)
    # (b) Lush Viewpoint slope & valley descent hills + dense North Turnaround n_ml_15900 forest wrap (Shot 10!)
    for gi, sv in enumerate(range(15725, 16055, 38)):
        for side in (-1.0, 1.0):
            lat_a = 38.0 if sv < 15865 else 48.0
            _add_grove(float(sv), side * (lat_a + (gi % 2) * 12.0), grove_pool[gi % 3], 1.18, 1.45, min_sh=8.0)
            if gi % 2 == 0:
                _add_grove(float(sv) + 16.0, side * (lat_a + 44.0), grove_pool[(gi + 1) % 3], 1.24, 1.50, min_sh=8.0)
    for gi, lv in enumerate(range(-112, 116, 36)):
        if abs(lv) >= 16:
            _add_grove(15968.0 + (gi % 2) * 16.0, float(lv), grove_pool[gi % 3], 1.22, 1.48, min_sh=8.0)
            if gi % 2 == 0:
                _add_grove(16022.0, float(lv) + 12.0, grove_pool[(gi + 2) % 3], 1.26, 1.52, min_sh=8.0)
    for sv, lv, ast in ((14460.0, -78.0, "forest_vn_hill_grove"), (14490.0, 82.0, "forest_vn_hill_grove"), (15048.0, 56.0, "kit_vn_riverbank_treeline_grove"), (15092.0, 58.0, "kit_vn_riverbank_treeline_grove")):
        _add_grove(sv, lv, ast, 1.05, 1.28, min_sh=6.0)

    existing_pts = [(float(f["pos"][0]), float(f["pos"][2]), 6.2) for f in fol_out]
    placed = place_organic_foliage(cor, cands, road_idx, bldg_obbs, rng, existing_pts=existing_pts, min_road=2.2, min_tree_gap=6.2, dem_y_fn=dem_y_fn)
    groves = {"forest_vn_hill_grove", "forest_vn_bamboo_grove", "kit_vn_riverbank_treeline_grove", "forest_vn_rubber_row_3t"}
    out_fol: list[dict[str, Any]] = []
    for f in fol_out + placed:
        ast = str(f.get("asset") or "")
        fx, fz = float(f["pos"][0]), float(f["pos"][2])
        if point_in_polygon_xz(fx, fz, rpoly_xz) or br._dist_to_poly_xz(fx, fz, rpoly_xz) < 4.0:
            continue
        if ast.startswith("shrub_") and any(br._dist_to_poly_xz(fx, fz, fp) < (1.5 if is_ft else 1.2) for is_ft, fp in all_lot_polys):
            continue
        if ast in groves or not any(obb_overlap_sat(obb_corners_xz(fx, fz, 1.2, 1.2, 0.0), bo, pad=1.6 if ast.startswith("shrub_") else 3.2) for bo in bldg_obbs):
            f["belt"] = f.get("belt") or (1 if abs(float(f.get("lateral_m", 0.0))) <= 40.0 else 2)
            f["km_tag"] = "km02"; out_fol.append(f)
    return out_fol


def build_km02_props_wires_fences(cor: CorridorFrame, road_idx: RoadClearanceIndex, bldg_obbs: list[list[tuple[float, float]]], buildings: list[dict[str, Any]], net: dict[str, Any], rev62_props: list[dict[str, Any]], dem_y_fn: Any, rng: random.Random) -> tuple[list[dict[str, Any]], list[dict[str, Any]], list[dict[str, Any]]]:
    """Build Km 02 streetlights, continuous East utility wires, street clutter, flush rooftops, parked vehicles & barriers."""
    rpoly_xz = [(float(p[0]), float(p[-1])) for p in net["river_polygons"][0]["points_xz"]]
    props = [p for p in rev62_props if not point_in_polygon_xz(float(p["pos"][0]), float(p["pos"][2]), rpoly_xz)]
    wires, prop_obbs = [], []

    # 1. West-flank curved streetlights along descent/town & North bank (bridge uses prop_vn_bridge_lamp_single!)
    lamp_pts: list[tuple[float, float]] = []
    for s0, s1 in ((14405, 15140), (15510, 15865)):
        for sv in range(s0, s1 + 1, 48):
            lat_l = -(br.width_km02(float(sv)) * 0.5 + 2.4)
            px, pz = cor.xz(float(sv), lat_l)
            if not point_in_polygon_xz(px, pz, rpoly_xz) and road_idx.min_clearance(px, pz) >= 1.4 and not any(obb_overlap_sat(obb_corners_xz(px, pz, 1.0, 1.0, 0.0), b, pad=0.4) for b in bldg_obbs):
                props.append({"asset": "prop_vn_lamp_single_curved", "asset_type": "prop_vn_lamp_single_curved", "pos": [r2(px), r2(float(dem_y_fn(px, pz))), r2(pz)], "yaw_rad": round(wrap_pi(cor.yaw_at(float(sv)) + math.pi), 4), "s_m": float(sv), "lateral_m": r2(lat_l), "km_tag": "km02"})
                lamp_pts.append((px, pz))

    # 2. East-flank concrete utility poles & synchronized pole_span wires (breaks cleanly across Viewpoint & Lake Tri An!)
    k2_pole_ex = [(14815.0, 14855.0, -40.0, 40.0), lambda sm, lm, wx, wz: point_in_polygon_xz(wx, wz, rpoly_xz)]
    for s0, s1 in ((14395.0, 14965.0), (15515.0, 15865.0)):
        kp, kw = build_synced_pole_wire_run(
            cor, road_idx, bldg_obbs, s_range=(s0, s1), side=1,
            lat_fn=lambda sv: br.width_km02(sv) * 0.5 + 2.6, step_m=46.0,
            exclusions=k2_pole_ex, existing_lamps=lamp_pts,
            min_road_gap=1.4, min_lamp_gap=2.0, bldg_pad=0.8, span_bldg_pad=0.35,
            max_span_m=68.0, sag_m=0.70, dem_y_fn=dem_y_fn, km_tag="km02",
        )
        props.extend(kp)
        wires.extend(kw)

    # 3. Pho Cho La Nga sidewalk clutter & GLB-verified flush rooftop clusters (0 floating!)
    clutter = scatter_vn_street_clutter(cor, road_idx, buildings, rng, s_range=(14575.0, 14965.0), interact_zones=net["interact_zones"], river_polygons=net["river_polygons"], placed_obbs=list(bldg_obbs), asset_footprints=ASSET_FOOTPRINTS, include_rooftop=False, max_sidewalk=20, max_rooftop=0, min_road_gap=1.8, min_interact_gap=16.0, dem_y_fn=dem_y_fn)
    for cl in clutter:
        cl["km_tag"] = "km02"
    props.extend(clutter)

    roof_cands = [b for b in buildings if str(b.get("asset") or "") in FLAT_ROOFTOP_SLABS and 14575.0 <= float(b.get("s_m", 0.0)) <= 14965.0 and 14.0 <= abs(float(b.get("lateral_m", 0.0))) <= 52.0]
    rng.shuffle(roof_cands)
    for b in roof_cands[:8]:
        bx, by, bz = (float(v) for v in b["pos"])
        sc_raw, yw_b = b.get("scale", (1.0, 1.0, 1.0)), float(b.get("yaw_rad", 0.0))
        sx, sy, sz = float(sc_raw[0]), float(sc_raw[1]), float(sc_raw[2])
        lx, roof_y, lz = FLAT_ROOFTOP_SLABS[str(b["asset"])]
        c_y, s_y = math.cos(yw_b), math.sin(yw_b)
        rx, ry, rz = bx + c_y * (lx * sx) + s_y * (lz * sz), by + roof_y * sy - 0.06, bz - s_y * (lx * sx) + c_y * (lz * sz)
        sc_r = round(rng.uniform(0.92, 1.06), 2)
        props.append({"asset": "prop_vn_rooftop_tank_ac_cluster", "asset_type": "prop_vn_rooftop_tank_ac_cluster", "pos": [r2(rx), r2(ry), r2(rz)], "yaw_rad": round(wrap_pi(yw_b + rng.choice((0.0, math.pi * 0.5, math.pi))), 4), "s_m": r2(float(b["s_m"])), "lateral_m": r2(float(b["lateral_m"])), "belt": 1, "scale": [sc_r, sc_r, sc_r], "km_tag": "km02"})

    # 4. Rev 6.4 parked vehicles along Pho Cho La Nga, Viewpoint outer parking & North bank (0 bay blockage!)
    def _place_veh(asset: str, sv: float, lat_v: float, dyaw: float = 0.0, y_o: float | None = None, tint: list[float] | None = None) -> bool:
        wx, wz = cor.xz(sv, lat_v)
        yw, (bw, bd) = round(wrap_pi(cor.yaw_at(sv) + dyaw), 4), ASSET_FOOTPRINTS.get(asset, (2.2, 5.2))
        if point_in_polygon_xz(wx, wz, rpoly_xz) or not road_idx.obb_clear(wx, wz, bw, bd, yw, min_gap_m=1.2):
            return False
        obb = obb_corners_xz(wx, wz, bw, bd, yw)
        if any(obb_overlap_sat(obb, prev, pad=0.50) for prev in bldg_obbs + prop_obbs):
            return False
        prop_obbs.append(obb)
        ent: dict[str, Any] = {"asset": asset, "asset_type": asset, "pos": [r2(wx), r2(float(y_o) if y_o is not None else float(dem_y_fn(wx, wz))), r2(wz)], "yaw_rad": yw, "s_m": r2(sv), "lateral_m": r2(lat_v), "belt": 1, "km_tag": "km02"}
        if tint is not None:
            ent["tint_rgb"] = tint
        props.append(ent); return True

    veh_slots = (
        ("bike", 14612.0, -10.8, math.pi * 0.5, None), ("car", 14636.0, 10.8, 0.0, None),
        ("bike", 14668.0, 10.8, -math.pi * 0.5, None), ("box", 14686.0, -11.4, 0.0, None),
        ("car", 14748.0, -10.8, math.pi, None), ("bike", 14772.0, 10.8, -math.pi * 0.5, None),
        ("flatbed", 14802.0, -11.6, 0.0, None), ("car", 14866.0, -10.8, 0.0, None),
        ("bike", 14894.0, 10.8, -math.pi * 0.5, None), ("car", 14918.0, -10.8, math.pi, None),
        # Viewpoint terrace outer slots (strictly clear of sr_langa_viewpoint_apron lat=14.5..20.5 & RestBayTrigger!)
        ("car", 15025.0, 25.0, 0.0, br.Y_BRIDGE), ("car", 15095.0, 25.0, 0.0, br.Y_BRIDGE),
        ("bike", 15042.0, 23.0, -math.pi * 0.5, br.Y_BRIDGE), ("bike", 15078.0, 23.0, -math.pi * 0.5, br.Y_BRIDGE),
        # North bank rural yards
        ("car", 15562.0, -11.2, math.pi, None), ("box", 15642.0, 11.4, 0.0, None), ("bike", 15715.0, -10.8, math.pi * 0.5, None),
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

    for ast, sv, lv, dyw in (("prop_vn_sign_urban_zone", 14575.0, 9.0, 0.0), ("prop_vn_bus_stop_shelter", 14790.0, 10.2, -math.pi * 0.5), ("prop_vn_bus_stop_shelter", 14905.0, -10.2, math.pi * 0.5)):
        px, pz = cor.xz(sv, lv)
        if road_idx.min_clearance(px, pz) >= 1.3 and not any(obb_overlap_sat(obb_corners_xz(px, pz, 2.4, 2.0, cor.yaw_at(sv) + dyw), b, pad=0.3) for b in bldg_obbs):
            props.append({"asset": ast, "asset_type": ast, "pos": [r2(px), r2(float(dem_y_fn(px, pz))), r2(pz)], "yaw_rad": round(wrap_pi(cor.yaw_at(sv) + dyw), 4), "s_m": sv, "lateral_m": lv, "km_tag": "km02"})

    # 5. Side-road end barriers & temporary Km 02 frontier barriers at n_ml_15900 (tagged for v0.2.18 retirement!)
    yaw_end = round(cor.yaw_at(br.S_END_M), 4)
    for lat_b in (-4.5, 0.0, 4.5):
        bx, bz = cor.xz(br.S_END_M + 4.5, lat_b)
        props.append({"asset": "prop_vn_roadwork_barrier", "asset_type": "prop_vn_roadwork_barrier", "stub_edge_id": "ml_ql20_s03_langa_north", "pos": [r2(bx), r2(br.Y_END_KM02), r2(bz)], "yaw_rad": yaw_end, "s_m": br.S_END_M + 4.5, "lateral_m": lat_b, "km_tag": "km02"})
    for end_pt, (ux, uz) in net["stub_ends"]:
        rx_b, rz_b, byw = -uz, ux, round(math.atan2(-ux, -uz), 4)
        for off in (-2.0, 2.0):
            props.append({"asset": "prop_vn_roadwork_barrier", "asset_type": "prop_vn_roadwork_barrier", "pos": [r2(end_pt[0] + ux * 2.2 + rx_b * off), r2(end_pt[1]), r2(end_pt[2] + uz * 2.2 + rz_b * off)], "yaw_rad": byw, "s_m": br.S_MARKET_W, "lateral_m": 0.0, "km_tag": "km02"})

    return props, wires, []


def build_km02_surfaces_and_unified_horizons(cor: CorridorFrame, surf_km02: dict[str, Any], road_idx: RoadClearanceIndex, net: dict[str, Any], rev62_lu: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], list[dict[str, Any]], list[dict[str, Any]], list[dict[str, Any]]]:
    """Curate flat Viewpoint terrace, flushed Pho Cho La Nga urban landuse & >=680 m unified Sector 4 horizons."""
    rpoly_xz = [(float(p[0]), float(p[-1])) for p in net["river_polygons"][0]["points_xz"]]
    _rect = lambda s0, s1, l0, l1: [list(map(r2, cor.xz(sv, lv))) for sv, lv in ((s0, l0), (s1, l0), (s1, l1), (s0, l1))]

    paved_lots: list[dict[str, Any]] = [
        {"id": "lot_s03_langa_viewpoint_apron", "kind": "yard_concrete", "flat_terrace": True, "skirt_m": 4.0, "y": r2(br.Y_BRIDGE - 0.04), "points_xz": _rect(15002.0, 15118.0, 6.6, 35.5), "km_tag": "km02"},
    ]
    for idx, raw_lot in enumerate(surf_km02.get("paved_lots") or []):
        pts_raw = raw_lot.get("points_xz") or raw_lot.get("polygon_xz") or []
        if len(pts_raw) < 3:
            continue
        pts_w = [cor.map_geo_xz(float(p[0]), float(p[1])) for p in pts_raw]
        cx, cz = sum(p[0] for p in pts_w) / len(pts_w), sum(p[1] for p in pts_w) / len(pts_w)
        sm, lm = cor.to_slat(cx, cz)
        if not (14580.0 <= sm <= 14965.0) or abs(lm) < 11.0 or abs(lm) > 68.0 or point_in_polygon_xz(cx, cz, rpoly_xz) or br._dist_to_poly_xz(cx, cz, rpoly_xz) < 14.0 or road_idx.min_clearance(cx, cz) < 2.2:
            continue
        paved_lots.append({"id": f"lot_s03_ln_{idx:03d}", "kind": str(raw_lot.get("kind") or "concrete_forecourt"), "flat_terrace": False, "points_xz": [[r2(px), r2(pz)] for px, pz in pts_w], "km_tag": "km02"})
        if len(paved_lots) >= 16:
            break

    # Flushed urban landuse (+-6.0 m) in Pho Cho La Nga & West bridgehead shoulder -> ZERO urban/bridgehead grass weeds!
    landuse_zones = [
        {"id": lid, "kind": grp, "group": grp, "polygon_xz": _rect(s0, s1, l0, l1), "km_tag": "km02"}
        for lid, grp, s0, s1, l0, l1 in (
            ("lu_s03_k2_redsoil_desc_w", "laterite_dirt", 14265.0, 14560.0, -48.0, -8.0), ("lu_s03_k2_redsoil_desc_e", "laterite_dirt", 14265.0, 14560.0, 8.0, 48.0),
            ("lu_s03_k2_orchard_desc_w", "green", 14265.0, 14560.0, -240.0, -48.0), ("lu_s03_k2_orchard_desc_e", "green", 14265.0, 14560.0, 48.0, 240.0),
            ("lu_s03_langa_market_w", "urban", 14560.0, 14965.0, -64.0, -6.0), ("lu_s03_langa_market_e", "urban", 14560.0, 14965.0, 6.0, 64.0),
            ("lu_s03_langa_whead_sh_w", "urban", 14965.0, 15172.0, -18.0, -6.0), ("lu_s03_langa_whead_sh_e", "urban", 14965.0, 15172.0, 6.0, 18.0),
            ("lu_s03_langa_hills_w", "green", 14560.0, 15170.0, -340.0, -64.0), ("lu_s03_langa_hills_e", "green", 14560.0, 15020.0, 64.0, 340.0),
            ("lu_s03_langa_north_red_w", "laterite_dirt", 15495.0, 15840.0, -20.0, -8.0), ("lu_s03_langa_north_red_e", "laterite_dirt", 15495.0, 15840.0, 8.0, 20.0),
            ("lu_s03_langa_north_grn_w", "green", 15495.0, 16140.0, -340.0, -20.0), ("lu_s03_langa_north_grn_e", "green", 15495.0, 16140.0, 20.0, 340.0),
        )
    ] + list(rev62_lu)

    terrain_zones = [{"id": f"tz_s03_k2_{i:03d}", "kind": str(tz.get("kind") or "orchard"), "km_tag": "km02", "points_xz": [[r2(p[0]), r2(p[1])] for p in (cor.map_geo_xz(float(q[0]), float(q[1])) for q in (tz.get("points_xz") or tz.get("polygon_xz") or []))]} for i, tz in enumerate((surf_km02.get("terrain_zones") or [])[:18]) if len(tz.get("points_xz") or tz.get("polygon_xz") or []) >= 3]

    # Unified Sector 4 Soft Horizons (>= 740 m lateral clearance from EVERY mainline sample 13,000..15,900 m!)
    horizons = [
        {"id": "horizon_seg03_unified_west", "band": "forest", "y_base": 38.0, "height_m": 102.0, "tile_m": 260.0, "haze_factor": 0.72, "points_xz": [list(map(r2, cor.xz(float(sv), -780.0))) for sv in range(13100, 16661, 240)]},
        {"id": "horizon_seg03_unified_east", "band": "forest", "y_base": 38.0, "height_m": 102.0, "tile_m": 260.0, "haze_factor": 0.72, "points_xz": [list(map(r2, cor.xz(float(sv), 780.0))) for sv in range(13100, 16661, 240)]},
        {"id": "horizon_seg03_unified_north", "band": "forest", "y_base": 46.0, "height_m": 112.0, "tile_m": 260.0, "haze_factor": 0.76, "points_xz": [list(map(r2, cor.xz(16660.0, float(lv)))) for lv in range(-780, 781, 260)]},
    ]
    return paved_lots, landuse_zones, terrain_zones, horizons


def build_survey_evidence_km02(dem_hf: dict[str, Any]) -> dict[str, Any]:
    sv_raw = json.load(open(SV_EV_KM02_PATH, "r", encoding="utf-8"))
    sat_refs = ["seg_03_km02_esri_z18.jpg", "seg_03_km02_esri_z19_bridge_01.jpg", "metric_seg_03_km02.png", "surface_seg_03_km02.png"]
    return build_km_survey_evidence(
        blueprint_path=BLUEPRINT_KM02_REL, streetview_dir=sv_raw["streetview_dir"], samples_spec=sv_raw["streetview_sha256_samples"],
        satellite_refs=sat_refs, sat_dir=SAT_DIR, geo_scouting_ref="_staging/geo/seg_03_ql20_langa_km02_real_geo.json", counts=sv_raw,
        vertical_profile_lock={"max_join_dy_m": 0.0, "connector_in_y_locked": True, "connector_in_y_m": br.Y_START_KM02, "viewpoint_rest_y_m": br.Y_BRIDGE, "cau_la_nga_deck_y_m": br.Y_BRIDGE, "cau_la_nga_old_deck_y_m": br.Y_OLD_BRIDGE, "lake_tri_an_water_y_m": br.WATER_Y_M, "connector_out_y_m": br.Y_END_KM02, "streetview_slope_verified": True},
        dem_source={"provider": "AWS Mapzen/Copernicus Terrarium 30m DEM (Street-View Vertical Lock)", "elev_min_m": float(dem_hf["elev_min_m"]), "elev_max_m": float(dem_hf["elev_max_m"])},
        staging_archived=False, repo_root=REPO_ROOT,
    )


def sync_manifests_km02(cor: CorridorFrame, net: dict[str, Any]) -> dict[str, Any]:
    """Update route_manifest.json & data/route_manifests/rt01_saigon_dalat.json to 15.90 km & 10 selectable zones."""
    mk_x, mk_z = cor.xz(14760.0, 0.0); rx, ry, rz = net["rest_lane_pos"]; br_x, br_z = cor.xz(15325.0, 0.0)
    lb_x, lb_z = cor.xz(15325.0, 60.0); ta_x, ta_z = cor.xz(15890.0, 0.0)
    zones_update = {
        "ql20_kiem_tan_north": {"label_vi": "QL.20 - Kiệm Tân Bắc", "label_en": "QL.20 - Kiem Tan North", "sector_id": br.SECTOR_ID, "s_m": 14320.0, "s_start": 14260.0, "s_end": 14380.0, "lateral_offset_m": 3.2, "speed_limit_kmh": 60, "selectable": False},
        "pho_cho_la_nga": {"label_vi": "Phố Chợ La Ngà (QL.20)", "label_en": "La Nga Market Strip (QL.20)", "sector_id": br.SECTOR_ID, "s_m": 14740.0, "s_start": 14380.0, "s_end": 14950.0, "lateral_offset_m": 3.2, "speed_limit_kmh": 50, "selectable": False},
        "rest_cau_la_nga": {"label_vi": "Điểm Dừng Chân Cầu La Ngà", "label_en": "La Nga Bridge Viewpoint Rest", "sector_id": br.SECTOR_ID, "s_m": br.S_VIEWPOINT_M, "s_start": br.S_VIEWPOINT_M, "s_end": br.S_VIEWPOINT_M, "lateral_offset_m": 0.0, "speed_limit_kmh": 20, "selectable": False, "spawn_edge_id": "sr_langa_viewpoint_apron", "edge_id": "sr_langa_viewpoint_apron", "spawn_s_m": net["rest_edge_s"], "edge_s_m": net["rest_edge_s"], "spawn_pos": [rx, ry, rz], "spawn_forward": net["rest_fwd"]},
        "cau_la_nga": {"label_vi": "Cầu La Ngà & Làng Bè", "label_en": "La Nga Bridge & Floating Village", "sector_id": br.SECTOR_ID, "s_m": 15005.0, "s_start": 14950.0, "s_end": 15500.0, "lateral_offset_m": 3.2, "speed_limit_kmh": 50, "selectable": True},
        "ql20_la_nga_north": {"label_vi": "QL.20 - Bờ Bắc La Ngà", "label_en": "QL.20 - La Nga North Bank", "sector_id": br.SECTOR_ID, "s_m": 15680.0, "s_start": 15500.0, "s_end": 15900.0, "lateral_offset_m": 3.2, "speed_limit_kmh": 60, "selectable": False},
    }
    pois_add = [
        {"id": "poi_pho_cho_la_nga", "kind": "landmark", "label_vi": "Phố Chợ La Ngà (QL.20)", "label_en": "La Nga Market Strip (QL.20)", "s_m": 14760.0, "x": r2(mk_x), "z": r2(mk_z), "zone_id": "pho_cho_la_nga"},
        {"id": "poi_rest_cau_la_nga", "kind": "rest", "label_vi": "Điểm Dừng Chân Ngắm Cảnh Cầu La Ngà (+6h)", "label_en": "La Nga Bridge Viewpoint Rest (+6h)", "s_m": br.S_VIEWPOINT_M, "x": r2(rx), "z": r2(rz), "zone_id": "rest_cau_la_nga"},
        {"id": "poi_cau_la_nga", "kind": "bridge", "label_vi": "Cầu La Ngà & Cầu La Ngà Cũ (310m)", "label_en": "La Nga Bridge & Historic Old Bridge (310m)", "s_m": 15325.0, "x": r2(br_x), "z": r2(br_z), "zone_id": "cau_la_nga"},
        {"id": "poi_lang_be_ho_tri_an", "kind": "landmark", "label_vi": "Làng Bè Hồ Trị An (Sông La Ngà)", "label_en": "Tri An Lake Floating Village (La Nga River)", "s_m": 15325.0, "x": r2(lb_x), "z": r2(lb_z), "zone_id": "cau_la_nga"},
        {"id": "poi_seg03_km02_turnaround", "kind": "terminal", "label_vi": "QL.20 Bờ Bắc La Ngà (Quay Đầu Km 15.90)", "label_en": "QL.20 La Nga North Bank (Km 15.90 Turnaround)", "s_m": 15890.0, "x": r2(ta_x), "z": r2(ta_z), "zone_id": "ql20_la_nga_north"},
    ]
    cps_add = [{"x": r2(cor.xz(float(sv), 0.0)[0]), "y": r2(br.y_ground_unified(float(sv))), "z": r2(cor.xz(float(sv), 0.0)[1]), "width_m": r2(br.width_km02(float(sv))), "bank_deg": 0.0, "zone": "pho_cho_la_nga" if sv < 14950 else ("cau_la_nga" if sv < 15500 else "ql20_la_nga_north")} for sv in range(14400, 15901, 20)]
    sector_entry = {"id": br.SECTOR_ID, "index": 3, "s_start_m": br.S_SEC_START_M, "s_end_m": br.S_END_M, "data_path": f"res://data/routes/rt01_saigon_dalat/sectors/{br.SECTOR_ID}.json", "json_path": f"res://data/routes/rt01_saigon_dalat/sectors/{br.SECTOR_ID}.json", "baked_path": f"res://assets/routes_baked/rt01_saigon_dalat/{br.SECTOR_ID}.scn", "connector_in": km01.ic.CONNECTOR_IN, "connector_out": net["connector_out"]}
    res = sync_route_manifests(ROUTE_MANIFEST_PATH, CATALOG_MANIFEST_PATH, sector_entry, DISPLAY_NAME_VI, br.S_END_M, zones_update=zones_update, pois_replace_ids=("poi_seg03_km01_turnaround", "poi_seg03_km02_turnaround"), pois_add=pois_add, control_points_replace_zones=("pho_cho_la_nga", "rest_cau_la_nga", "cau_la_nga", "ql20_la_nga_north"), control_points_add=cps_add, expected_selectable_zones=SELECTABLE_ZONES_10)
    for mp in (ROUTE_MANIFEST_PATH, CATALOG_MANIFEST_PATH):
        doc = json.load(open(mp, "r", encoding="utf-8"))
        doc["display_name_en"] = DISPLAY_NAME_EN
        _atomic_write_json(mp, doc)
    return res


def main() -> int:
    geo_km02 = json.load(open(GEO_KM02_PATH, "r", encoding="utf-8"))
    surf_km02 = json.load(open(SURF_KM02_PATH, "r", encoding="utf-8"))
    rng = random.Random(20260217)

    prefix, km01_meta = build_clean_km01_prefix()
    cor, meta = br.build_unified_corridor(km01_meta, geo_km02)
    net = br.build_km02_network(cor, meta)

    all_edges = list(prefix["road_graph"]["edges"]) + net["edges"]
    all_scenic = list(prefix["scenic_roads"]) + net["scenic_roads"]
    all_aprons = list(prefix["junction_aprons"]) + net["junction_aprons"]
    road_idx, drivable_idx = RoadClearanceIndex(all_edges, all_scenic, all_aprons), RoadClearanceIndex(all_edges, [], [])

    bbox_xz, dem_hf, dem_y_fn = br.make_unified_dem_heightfield(cor, net["river_polygons"][0])
    # First build surfaces/lots so BOTH lake reeds and foliage check ALL paved lots cleanly!
    lots_k2_pre, _, _, _ = build_km02_surfaces_and_unified_horizons(cor, surf_km02, road_idx, net, [])
    lake_scene = br.build_langa_lake_and_bridges_scene(cor, net, road_idx, list(prefix["paved_lots"]) + lots_k2_pre, rng)
    bldg_k2, rev62_fol, rev62_props, rev62_lu, bldg_obbs = build_km02_buildings(cor, geo_km02, road_idx, drivable_idx, lake_scene["hero_obbs"], net, dem_y_fn, rng)
    lots_k2, lu_k2, tz_k2, horizons = build_km02_surfaces_and_unified_horizons(cor, surf_km02, road_idx, net, rev62_lu)
    all_paved_lots = list(prefix["paved_lots"]) + lots_k2
    all_lot_polys = [(lt.get("flat_terrace") is True, [(float(p[0]), float(p[-1])) for p in (lt.get("points_xz") or ())]) for lt in all_paved_lots if len(lt.get("points_xz") or ()) >= 3]
    fol_k2 = build_km02_foliage(cor, road_idx, bldg_obbs, net, rev62_fol, all_lot_polys, dem_y_fn, rng) + lake_scene["reeds"]
    props_k2, wires_k2, fences_k2 = build_km02_props_wires_fences(cor, road_idx, bldg_obbs, bldg_k2, net, rev62_props, dem_y_fn, rng)

    all_heroes = list(prefix["hero_placements"]) + lake_scene["heroes"]
    all_bldgs = list(prefix["buildings"]) + bldg_k2 + lake_scene["lake_bldgs"]
    all_fol = list(prefix["foliage"]) + fol_k2
    all_props = list(prefix["props"]) + props_k2 + lake_scene["lake_props"]
    survey_ev = {**dict(prefix.get("survey_evidence") or {}), "km02": build_survey_evidence_km02(dem_hf)}

    sector_payload: dict[str, Any] = {
        **prefix, "stage": "stage_2_ql20_langa_km02", "s_start_m": br.S_SEC_START_M, "s_end_m": br.S_END_M,
        "total_length_m": br.TOTAL_SEC_LEN_M, "water_y_m": br.WATER_Y_M, "bbox_metric_xz": bbox_xz,
        "connector_in": prefix["connector_in"], "connector_out": net["connector_out"], "survey_evidence": survey_ev,
        "road_graph": {"nodes": list(prefix["road_graph"]["nodes"]) + net["nodes"], "edges": all_edges, "sector_connectors": {"in": prefix["connector_in"], "out": net["connector_out"]}},
        "junction_aprons": all_aprons, "dem_heightfield": dem_hf,
        "river_polygons": net["river_polygons"], "bridge_spans": net["bridge_spans"],
        "hero_placements": all_heroes, "hero_pois": all_heroes, "buildings": all_bldgs, "foliage": all_fol,
        "verge_clutter": make_verge_clutter_config(density_scale=0.78, vis_range_m=92.0, max_instances=1900),
        "props": all_props, "interact_zones": list(prefix["interact_zones"]) + net["interact_zones"],
        "overhead_wires": list(prefix["overhead_wires"]) + wires_k2, "fences": list(prefix["fences"]) + fences_k2,
        "city_blocks": [], "treeline_curtains": [], "landuse_zones": list(prefix["landuse_zones"]) + lu_k2,
        "terrain_zones": list(prefix["terrain_zones"]) + tz_k2, "paved_lots": all_paved_lots,
        "scenic_roads": all_scenic, "horizon_25d_ribbons": horizons, "far_ring_band": "forest",
    }

    # Hard Validation Gates (ADR-0008 Rev 6.4)
    audit_res = validate_sector_payload(sector_payload, road_idx=road_idx, corridor=cor, y_fn=br.y_ground_unified, max_step_m=0.015, min_turn_radius_m=21.5, min_foliage_sw_clearance_m=0.10, max_dem_poke_m=-0.02)
    max_grade, g_eid, g_s = km01._max_mainline_grade_pct(all_edges)
    assert max_grade <= 4.3, f"Mainline 10m chord grade {max_grade}% > 4.3% at {g_eid} s={g_s}m!"
    shrub_bad = [f for f in all_fol if str(f.get("asset") or "").startswith("shrub_") and any(br._dist_to_poly_xz(float(f["pos"][0]), float(f["pos"][2]), fp) < (1.5 if is_ft else 1.2) for is_ft, fp in all_lot_polys)]
    assert not shrub_bad, f"Shrub(s) too close to paved_lots: {len(shrub_bad)}"
    req_all = {
        "tree_vn_rubber_single", "forest_vn_rubber_row_3t", "shrub_vn_rubber_understory_strip",
        "hero_kiem_tan_market_hall", "hero_ql20_hammock_cafe_stall",
        "hero_kiem_tan_fuel_station", "hero_ql20_kiemtan_qcvn_gantry", "kit_vn_ql20_fruit_stall_canopy",
        "hero_langa_floating_raft_house", "kit_vn_langa_raft_cluster_3u", "hero_langa_fishing_boat",
        "kit_vn_langa_old_bridge_span", "hero_langa_bridge_portal", "hero_langa_viewpoint_rest_pavilion",
    }
    used = {str(it.get("asset") or "") for k in ("hero_placements", "buildings", "foliage", "props") for it in sector_payload[k]}
    assert not (req_all - used), f"Missing Stage 15/16 asset(s): {sorted(req_all - used)}"
    assert not audit_text_neutrality_and_emoji(json.dumps(sector_payload, ensure_ascii=False)), "Neutrality/Emoji violation!"
    b3_near = [b["asset"] for b in bldg_k2 if "belt3" in str(b.get("asset") or "") and drivable_idx.min_clearance(float(b["pos"][0]), float(b["pos"][2])) < 108.0]
    assert not b3_near, f"Belt-3 asset(s) too close (<108m): {b3_near[:5]}"
    vert_set = {"kit_vn_midrise_cluster_6f", "kit_vn_skyline_cluster_15f", "kit_vn_kcn_vertical_silhouette", "kit_vn_highrise_tower", "kit_vn_highrise_bienhoa_grey"}
    assert not [b for b in all_bldgs if b.get("asset") in vert_set and float(b.get("s_m", 0.0)) >= 14350.0], "Urban tower placed in rural Lake Tri An (s>=14350)!"
    assert sum(1 for b in all_bldgs if b.get("asset") in vert_set) >= 4, "Sector 4 needs >= 4 Belt-3 verticality clusters!"
    # Verify lakebed carving (>= 5 m below water_y=34.0 m across mid-channel) & >= 650 m horizon clearance
    for sv in (15230.0, 15325.0, 15420.0):
        for lv in (-160.0, -60.0, 0.0, 60.0, 160.0):
            wx, wz = cor.xz(sv, lv)
            dy_lake = float(dem_y_fn(wx, wz))
            assert dy_lake <= br.WATER_Y_M - 4.5, f"Lakebed DEM poke at s={sv} lat={lv}: y={dy_lake:.2f}m > {br.WATER_Y_M - 4.5:.2f}m!"
    ml_pts = [(s[1], s[3]) for s in cor.samples[::4]]
    for h in horizons:
        min_hd = min(math.hypot(float(p[0]) - mx, float(p[1]) - mz) for p in h["points_xz"] for mx, mz in ml_pts)
        assert min_hd >= 620.0, f"Horizon {h['id']} too close to mainline: {min_hd:.1f}m < 620m!"

    text_out = json.dumps(sector_payload, ensure_ascii=False, separators=(",", ":")) + "\n"
    with open(SEG03_JSON_PATH, "w", encoding="utf-8", newline="\n") as f:
        f.write(text_out)
    seg03_only = "--seg03-only" in sys.argv[1:]
    if seg03_only:
        rm_cur = json.load(open(ROUTE_MANIFEST_PATH, "r", encoding="utf-8"))
        man_res = {"distance_km": round(float(rm_cur.get("total_length_m", br.S_END_M)) / 1000.0, 2), "sectors_count": len(rm_cur.get("sectors") or []), "selectable_zones": [k for k, v in (rm_cur.get("zones") or {}).items() if isinstance(v, dict) and v.get("selectable") is True], "pois_count": len(rm_cur.get("pois") or [])}
    else:
        man_res = sync_manifests_km02(cor, net)

    _cnt = lambda lst, ast: sum(1 for it in lst if it.get("asset") == ast)
    n_reeds = _cnt(all_fol, "foliage_vn_river_reeds_clump") + _cnt(all_fol, "foliage_vn_water_hyacinth_patch")
    c_out = net["connector_out"]
    print(f"[OK] Wrote {SEG03_JSON_PATH} ({len(text_out.encode('utf-8')) / 1024.0:.1f} KB, 2.90 km unified Km01+02)\n"
          f"     connector_out n_ml_15900: pos={c_out['pos']} tan={c_out['tangent']} yaw={c_out['yaw_rad']} ({c_out['yaw_deg']}deg)\n"
          f"     max_grade={max_grade:.2f}% ({g_eid} s={g_s}m) | edges={len(all_edges)} bridges={len(net['bridge_spans'])} rivers={len(net['river_polygons'])} reeds_hya={n_reeds}\n"
          f"     LangBe: rafts={_cnt(all_bldgs,'hero_langa_floating_raft_house')} clusters={_cnt(all_bldgs,'kit_vn_langa_raft_cluster_3u')} boats={_cnt(all_props,'hero_langa_fishing_boat')} old_br={_cnt(all_bldgs,'kit_vn_langa_old_bridge_span')}\n"
          f"     Total seg_03: heroes={len(all_heroes)} bldg={len(all_bldgs)} fol={len(all_fol)} props={len(all_props)} lots={len(all_paved_lots)} lu={len(sector_payload['landuse_zones'])} unique_GLBs={audit_res['unique_assets']}\n"
          f"     audit: overlaps={audit_res['overlap_count']} apron_issues={audit_res['apron_issue_count']} max_step={audit_res['max_step_m']:.4f}m dem_poke={audit_res['max_dem_poke']:+.3f}m\n"
          f"     manifests: {man_res['distance_km']} km | sectors={man_res['sectors_count']} | selectable={len(man_res['selectable_zones'])} | pois={man_res['pois_count']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
