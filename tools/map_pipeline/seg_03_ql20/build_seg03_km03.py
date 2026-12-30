#!/usr/bin/env python3
"""Stage D Builder — seg_03_ql20_langa Km 03 (s = 13,000.0 -> 17,520.0 m, total rt01 = 17.52 km).

Extends Sector 4 seamlessly from Km 02 (n_ml_15900) through the Da Ba Chong highland climb
(Selectable Spawn Zone #11 da_ba_chong), Da Ba Chong 38 m Granite Monolith Park & Granite Boulder
Gateway, TT. Dinh Quan shaded boulevard, Cho Dinh Quan Market Hall, Gia Canh Fishbone collector,
and LIVE Gara Sua Xe Dinh Quan (RepairBayTrigger) to locked connector_out n_ml_17520.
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
import build_seg03_km02 as km02
import build_seg03_km02_bridge as br
import build_seg03_km03_corridor as k3c
from corridor_kit.clearance import FacadeDiversityTracker, RoadClearanceIndex, obb_corners_xz, obb_overlap_sat
from corridor_kit.geometry import CorridorFrame, clamp, r2, wrap_pi
from corridor_kit.packaging import (
    _atomic_write_json, audit_text_neutrality_and_emoji, build_km_survey_evidence,
    sync_route_manifests, validate_sector_payload,
)
from corridor_kit.scenery import (
    VN_COACH_TINTS, VN_TRUCK_TINTS, build_open_lot_horizon_breakers, build_synced_pole_wire_run,
    fill_belt1_contiguous_frontage, fill_belt23_sightlines, fill_belt25_verticality,
    make_qcvn_traffic_light, make_verge_clutter_config, pick_parked_car_type_and_tint,
    place_organic_foliage, place_real_footprints, scatter_vn_street_clutter,
)

GEO_KM03_PATH = os.path.join(REPO_ROOT, "_staging", "geo", "seg_03_ql20_langa_km03_real_geo.json")
SURF_KM03_PATH = os.path.join(REPO_ROOT, "_staging", "geo", "seg_03_km03_surface_proposals.json")
SV_EV_KM03_PATH = os.path.join(REPO_ROOT, "_staging", "geo", "seg_03_km03_sv_evidence.json")
SAT_DIR = os.path.join(REPO_ROOT, "_staging", "geo", "satellite")
BLUEPRINT_KM03_REL = "docs/studio/blueprints/seg_03_km03_streetview_blueprint.md"

SEG03_JSON_PATH, ROUTE_MANIFEST_PATH, CATALOG_MANIFEST_PATH = km01.SEG03_JSON_PATH, km01.ROUTE_MANIFEST_PATH, km01.CATALOG_MANIFEST_PATH
DISPLAY_NAME_VI = "TP.HCM -> Dầu Giây -> Cầu La Ngà -> Đá Ba Chồng"
DISPLAY_NAME_EN = "HCMC -> Dau Giay -> La Nga Bridge -> Da Ba Chong"
SELECTABLE_ZONES_11 = (*km02.SELECTABLE_ZONES_10, "da_ba_chong")

ASSET_FOOTPRINTS: dict[str, tuple[float, float]] = {
    **km02.ASSET_FOOTPRINTS,
    "hero_dabachong_three_boulders": (34.0, 22.0), "hero_dabachong_park_gate": (18.3, 3.2),
    "hero_dabachong_chevron_cliff": (7.6, 13.5),
    "hero_dinhquan_repair_garage": (20.4, 13.6), "hero_dinhquan_market_hall": (26.3, 16.2),
    "kit_vn_granite_boulder_cluster": (26.0, 18.0), "kit_vn_dinhquan_town_shophouse_row": (21.9, 11.5),
    "prop_vn_granite_roadside_boulder": (6.4, 11.2),
    "kit_vn_alley_shophouse_row_a": (26.0, 11.5), "kit_vn_alley_shophouse_row_b": (26.0, 11.5),
    "kit_vn_bienhoa_shop_striped_awning": (14.0, 11.5), "kit_vn_bienhoa_terrace_3f_balcony": (12.0, 11.5),
    "kit_vn_bienhoa_commercial_2f_corner": (14.0, 12.0), "kit_vn_lube_parts_shop": (14.0, 11.5),
    "kit_vn_eatery_com_binh_dan": (12.2, 11.2), "kit_vn_shophouse_1f_tin": (10.4, 11.2),
    "kit_vn_tanvan_townhouse_2f_balcony": (9.7, 11.8), "kit_vn_house_2f_thai_roof": (9.5, 12.4),
    "kit_vn_house_3f_shutter": (8.5, 12.1), "kit_vn_corner_cafe": (10.9, 11.9),
}
POOLS_DINHQUAN: dict[str, tuple[str, ...]] = {
    "large": ("kit_vn_dinhquan_town_shophouse_row", "kit_vn_alley_shophouse_row_a", "kit_vn_alley_shophouse_row_b", "kit_vn_belt2_neighborhood_block"),
    "medium": ("kit_vn_bienhoa_commercial_2f_corner", "kit_vn_corner_house_concrete", "kit_vn_corner_cafe", "kit_vn_lube_parts_shop", "kit_vn_house_2f_thai_roof"),
    "small": ("kit_vn_shophouse_1f_tin", "kit_vn_house_2f_thai_roof", "kit_vn_eatery_com_binh_dan", "kit_vn_bienhoa_shop_striped_awning", "kit_vn_tanvan_townhouse_2f_balcony", "kit_vn_bienhoa_terrace_3f_balcony", "kit_toe3_bon_nuoc_shophouse_3f", "kit_vn_house_3f_shutter"),
    "belt3": ("kit_vn_belt3_cluster_urban", "kit_vn_belt2_neighborhood_block"),
}
FLAT_ROOFTOP_SLABS = km01.FLAT_ROOFTOP_SLABS


def build_clean_km02_prefix() -> tuple[dict[str, Any], dict[str, Any], dict[str, Any]]:
    """Build live Km 01 + Km 02 prefix (including bridge/pylon P2 fix) & strip Km 02 frontier cleanly."""
    geo_km02 = json.load(open(km02.GEO_KM02_PATH, "r", encoding="utf-8"))
    surf_km02 = json.load(open(km02.SURF_KM02_PATH, "r", encoding="utf-8"))
    rng_k2 = random.Random(20260217)

    p1, km01_meta = km02.build_clean_km01_prefix()
    cor_k2, km02_meta = br.build_unified_corridor(km01_meta, geo_km02)
    net_k2 = br.build_km02_network(cor_k2, km02_meta)
    all_e = list(p1["road_graph"]["edges"]) + net_k2["edges"]
    all_sc = list(p1["scenic_roads"]) + net_k2["scenic_roads"]
    all_ap = list(p1["junction_aprons"]) + net_k2["junction_aprons"]
    r_idx_k2, drv_k2 = RoadClearanceIndex(all_e, all_sc, all_ap), RoadClearanceIndex(all_e, [], [])

    bbox_k2, dem_k2, dem_y_k2 = br.make_unified_dem_heightfield(cor_k2, net_k2["river_polygons"][0])
    lots_pre, _, _, _ = km02.build_km02_surfaces_and_unified_horizons(cor_k2, surf_km02, r_idx_k2, net_k2, [])
    lake = br.build_langa_lake_and_bridges_scene(cor_k2, net_k2, r_idx_k2, list(p1["paved_lots"]) + lots_pre, rng_k2)
    bldg_k2, r62_f, r62_p, r62_lu, b_obbs = km02.build_km02_buildings(cor_k2, geo_km02, r_idx_k2, drv_k2, lake["hero_obbs"], net_k2, dem_y_k2, rng_k2)
    lots_k2, lu_k2, tz_k2, hor_k2 = km02.build_km02_surfaces_and_unified_horizons(cor_k2, surf_km02, r_idx_k2, net_k2, r62_lu)
    all_lots_k2 = list(p1["paved_lots"]) + lots_k2
    lot_polys_k2 = [(lt.get("flat_terrace") is True, [(float(p[0]), float(p[-1])) for p in (lt.get("points_xz") or ())]) for lt in all_lots_k2 if len(lt.get("points_xz") or ()) >= 3]
    fol_k2 = km02.build_km02_foliage(cor_k2, r_idx_k2, b_obbs, net_k2, r62_f, lot_polys_k2, dem_y_k2, rng_k2) + lake["reeds"]
    props_k2, wires_k2, fences_k2 = km02.build_km02_props_wires_fences(cor_k2, r_idx_k2, b_obbs, bldg_k2, net_k2, r62_p, dem_y_k2, rng_k2)

    p2: dict[str, Any] = {
        **p1, "water_y_m": br.WATER_Y_M, "bbox_metric_xz": bbox_k2, "connector_out": net_k2["connector_out"],
        "survey_evidence": {**dict(p1.get("survey_evidence") or {}), "km02": km02.build_survey_evidence_km02(dem_k2)},
        "road_graph": {"nodes": list(p1["road_graph"]["nodes"]) + net_k2["nodes"], "edges": all_e, "sector_connectors": {"in": p1["connector_in"], "out": net_k2["connector_out"]}},
        "junction_aprons": all_ap, "river_polygons": net_k2["river_polygons"], "bridge_spans": net_k2["bridge_spans"],
        "hero_placements": list(p1["hero_placements"]) + lake["heroes"],
        "buildings": list(p1["buildings"]) + bldg_k2 + lake["lake_bldgs"],
        "foliage": list(p1["foliage"]) + fol_k2, "props": list(p1["props"]) + props_k2 + lake["lake_props"],
        "interact_zones": list(p1["interact_zones"]) + net_k2["interact_zones"],
        "overhead_wires": list(p1["overhead_wires"]) + wires_k2, "fences": list(p1["fences"]) + fences_k2,
        "landuse_zones": list(p1["landuse_zones"]) + lu_k2, "terrain_zones": list(p1["terrain_zones"]) + tz_k2,
        "paved_lots": all_lots_k2, "scenic_roads": all_sc, "horizon_25d_ribbons": hor_k2,
    }

    ox, _, oz = (float(v) for v in k3c.CONNECTOR_KM02_OUT["pos"])
    tx, _, tz = (float(v) for v in k3c.CONNECTOR_KM02_OUT["tangent"])
    _ds = lambda x, z: (x - ox) * tx + (z - oz) * tz

    rg = p2["road_graph"]
    kept_e = [e for e in rg["edges"] if e["id"] != "km02_seg03_turnaround_loop"]
    kept_n_ids = {str(e[k]) for e in kept_e for k in ("from", "to")}
    rg["edges"], rg["nodes"] = kept_e, [n for n in rg["nodes"] if n["id"] in kept_n_ids]

    p2["junction_aprons"] = [a for a in p2["junction_aprons"] if a["id"] not in ("apron_s03_km02_turnaround_in", "apron_s03_km02_turnaround_out")]
    p2["interact_zones"] = [z for z in p2["interact_zones"] if z.get("id") != "turnaround_seg03_km02" and z.get("trigger_id") != "turnaround_seg03_km02"]
    p2["scenic_roads"] = [s for s in p2["scenic_roads"] if s["id"] != "scenic_s03_km02_ql20_dinhquan_cont"]
    p2["horizon_25d_ribbons"] = [h for h in p2["horizon_25d_ribbons"] if h["id"] not in ("horizon_seg03_unified_west", "horizon_seg03_unified_east", "horizon_seg03_unified_north")]
    p2["props"] = [p for p in p2["props"] if not (str(p.get("asset") or "") == "prop_vn_roadwork_barrier" and str(p.get("stub_edge_id") or "") == "ml_ql20_s03_langa_north") and _ds(float(p["pos"][0]), float(p["pos"][2])) <= 8.0]
    for key in ("buildings", "foliage"):
        p2[key] = [it for it in p2[key] if _ds(float(it["pos"][0]), float(it["pos"][2])) <= 8.0]
    p2["overhead_wires"] = [w for w in p2["overhead_wires"] if max(_ds(float(w["p0"][0]), float(w["p0"][2])), _ds(float(w["p1"][0]), float(w["p1"][2]))) <= 8.0]
    p2["paved_lots"] = [lt for lt in p2["paved_lots"] if max(_ds(float(p[0]), float(p[-1])) for p in (lt.get("points_xz") or [[ox, oz]])) <= 8.0]
    p2["landuse_zones"] = [lu for lu in p2["landuse_zones"] if lu.get("id") not in ("lu_s03_langa_north_grn_w", "lu_s03_langa_north_grn_e")]
    _rect2 = lambda s0, s1, l0, l1: [list(map(r2, cor_k2.xz(sv, lv))) for sv, lv in ((s0, l0), (s1, l0), (s1, l1), (s0, l1))]
    p2["landuse_zones"].extend([
        {"id": "lu_s03_langa_north_grn_w", "kind": "green", "group": "green", "polygon_xz": _rect2(15495.0, 15900.0, -340.0, -20.0), "km_tag": "km02"},
        {"id": "lu_s03_langa_north_grn_e", "kind": "green", "group": "green", "polygon_xz": _rect2(15495.0, 15900.0, 20.0, 340.0), "km_tag": "km02"},
    ])
    return p2, km01_meta, km02_meta


def _try_bldg(buildings: list[dict[str, Any]], obbs: list[list[tuple[float, float]]], road_idx: RoadClearanceIndex, cor: CorridorFrame, dem_y_fn: Any, asset: str, wx: float, wz: float, yaw_b: float, belt: int, rng: random.Random, min_road: float = 3.2, pad_bldg: float = 1.2, sc: float = 1.0, y_ovr: float | None = None, no_ground_snap: bool = False) -> bool:
    bw, bd = ASSET_FOOTPRINTS.get(asset, (10.0, 11.0))
    if not road_idx.obb_clear(wx, wz, bw * sc, bd * sc, yaw_b, min_gap_m=min_road) or (belt == 1 and not road_idx.obb_sidewalk_clear(wx, wz, bw * sc, bd * sc, yaw_b, 0.5)):
        return False
    obb = obb_corners_xz(wx, wz, bw * sc, bd * sc, yaw_b)
    if any(obb_overlap_sat(obb, prev, pad=pad_bldg) for prev in obbs):
        return False
    sm, lm = cor.to_slat(wx, wz)
    g_vals = [float(dem_y_fn(px, pz)) for px, pz in [(wx, wz)] + obb]
    y_seat = float(y_ovr) if y_ovr is not None else ((min(g_vals) - 0.12) if belt >= 2 else (max(g_vals) - 0.05))
    obbs.append(obb)
    ent: dict[str, Any] = {"asset": asset, "asset_type": asset, "pos": [r2(wx), r2(y_seat), r2(wz)], "yaw_rad": round(wrap_pi(yaw_b), 4), "s_m": r2(sm), "lateral_m": r2(lm), "belt": belt, "use_detail_normal": True, "scale": [r2(sc), r2(sc), r2(sc)], "tint_rgb": [round(rng.uniform(0.87, 1.06), 2) for _ in range(3)], "km_tag": "km03"}
    if no_ground_snap:
        ent["no_ground_snap"] = True
    buildings.append(ent); return True


def _place_granite_cluster(
    buildings: list[dict[str, Any]], obbs: list[list[tuple[float, float]]], road_idx: RoadClearanceIndex,
    cor: CorridorFrame, dem_y_fn: Any, sv: float, lv: float, belt: int, sc: float, dyw: float, rng: random.Random,
) -> bool:
    """Place an interlocking granite massif cluster (road-safe only; allows rock-to-rock overlap & embeds -3.2m skirt)."""
    bw, bd = ASSET_FOOTPRINTS["kit_vn_granite_boulder_cluster"]
    wx, wz = cor.xz(sv, lv)
    yw = round(wrap_pi(cor.yaw_at(sv) + dyw), 4)
    if not road_idx.obb_clear(wx, wz, bw * sc, bd * sc, yw, min_gap_m=2.8):
        return False
    obb = obb_corners_xz(wx, wz, bw * sc, bd * sc, yw)
    g_min = min(float(dem_y_fn(px, pz)) for px, pz in [(wx, wz), *obb])
    obbs.append(obb)
    buildings.append({
        "asset": "kit_vn_granite_boulder_cluster", "asset_type": "kit_vn_granite_boulder_cluster",
        "pos": [r2(wx), r2(g_min - 0.50), r2(wz)], "yaw_rad": yw, "s_m": r2(sv), "lateral_m": r2(lv),
        "belt": belt, "use_detail_normal": True, "no_ground_snap": True,
        "scale": [r2(sc), r2(sc), r2(sc)], "tint_rgb": [round(rng.uniform(0.88, 1.05), 2) for _ in range(3)],
        "km_tag": "km03",
    })
    return True


def build_km03_buildings(
    cor: CorridorFrame, geo_km03: dict[str, Any], road_idx: RoadClearanceIndex, drivable_idx: RoadClearanceIndex,
    hero_obbs: list[list[tuple[float, float]]], non_rock_hero_obbs: list[list[tuple[float, float]]],
    net: dict[str, Any], dem_y_fn: Any, rng: random.Random,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]], list[dict[str, Any]], list[dict[str, Any]], list[list[tuple[float, float]]], list[list[tuple[float, float]]]]:
    """Build interlocking Da Ba Chong granite massif, forefront eatery, TT. Dinh Quan boulevard rows & Belt 2-3."""
    placed_obbs, buildings = list(hero_obbs), []
    bldg_ex = [
        (16325.0, 16605.0, -180.0, -6.0), (16512.0, 16596.0, 6.0, 72.0), (17005.0, 17102.0, -50.0, -6.0),
        (17122.0, 17178.0, -40.0, 40.0), (17242.0, 17395.0, 6.0, 46.0), (17485.0, 17660.0, -70.0, 70.0),
    ]

    # 1. Forefront East roadside eatery & fruit stall right before East Chevron Cliff (s04_fwd.png & s04b_fwd.png!)
    for sv, lv, ast in ((16502.0, 14.8, "kit_vn_eatery_com_binh_dan"), (16476.0, 14.0, "kit_vn_ql20_fruit_stall_canopy")):
        wx, wz = cor.xz(sv, lv)
        _try_bldg(buildings, placed_obbs, road_idx, cor, dem_y_fn, ast, wx, wz, wrap_pi(cor.yaw_at(sv) - math.pi * 0.5), 1, rng, min_road=2.4, pad_bldg=0.8)

    # 2. Continuous interlocking granite massif hugging Da Ba Chong, mid-hill ridges, deep peaks & East cliff hillside
    granite_massif_specs = (
        # Tier 1 Immediate Flanking & Rear Massif (West, interlocking organically with hero_dabachong_three_boulders!)
        (16446.0, -32.0, 1, 0.95, math.pi * 0.5 + 0.18), (16462.0, -44.0, 2, 1.12, math.pi * 0.5 - 0.35),
        (16486.0, -42.0, 2, 1.22, math.pi * 0.5 + 0.12), (16514.0, -34.0, 1, 1.08, math.pi * 0.5 - 0.28),
        (16536.0, -30.0, 1, 0.96, math.pi * 0.5 + 0.16), (16564.0, -36.0, 1, 1.05, math.pi * 0.5 - 0.22),
        # South approach + Mid-hill park ridges (lat=-62..-98 m, 7 overlapping clusters across 16395..16625 m)
        (16135.0, -72.0, 2, 1.05, 0.35), (16245.0, -84.0, 2, 1.18, -0.55), (16335.0, -74.0, 2, 1.12, 0.90),
        (16395.0, -68.0, 2, 1.10, 0.75), (16435.0, -76.0, 2, 1.24, -0.25), (16475.0, -70.0, 2, 1.28, 0.40),
        (16515.0, -82.0, 2, 1.20, 1.10), (16555.0, -74.0, 2, 1.16, -0.65), (16590.0, -86.0, 2, 1.14, 0.55),
        (16625.0, -94.0, 2, 1.08, -0.80),
        # Deep hill peaks (lat=-118..-148 m, 4 clusters)
        (16310.0, -128.0, 3, 1.32, 0.60), (16420.0, -138.0, 3, 1.38, -0.40),
        (16515.0, -142.0, 3, 1.34, 0.30), (16605.0, -146.0, 3, 1.26, 0.85),
        # East hillside outcrops behind East Chevron Cliff + existing Belt-2/3 East ridges
        (16548.0, 26.5, 1, 0.92, math.pi * 0.5 + 0.14), (16566.0, 36.0, 1, 1.05, math.pi * 0.5 - 0.18),
        (16180.0, 82.0, 2, 1.02, -0.70), (16395.0, 96.0, 2, 1.14, 0.45), (16545.0, 132.0, 3, 1.25, -1.05),
    )
    for sv, lv, blt, sc_g, dyw in granite_massif_specs:
        _place_granite_cluster(buildings, placed_obbs, road_idx, cor, dem_y_fn, sv, lv, blt, sc_g, dyw, rng)

    # 3. Contiguous Belt-1 Dinh Quan town shophouse rows + real Overture footprints + Gia Canh Fishbone collector
    dq_row_pool = ("kit_vn_dinhquan_town_shophouse_row", "kit_vn_shophouse_row_4u_low", "kit_vn_shophouse_row_3u_a", "kit_vn_shophouse_row_3u_b")
    for s_rng, sds, mc in (((16130.0, 16435.0), (1,), 11), ((16600.0, 17445.0), (-1, 1), 46)):
        buildings.extend(fill_belt1_contiguous_frontage(cor, road_idx, placed_obbs, rng, s_range=s_rng, sides=sds, lat_range=(17.8, 24.5), step_m=24.5, max_count=mc, pool=dq_row_pool, interact_zones=net["interact_zones"], exclusions=bldg_ex, asset_footprints=ASSET_FOOTPRINTS, min_road_gap=2.8, min_sw_gap=0.6, min_interact_gap=20.0, pad_bldg=0.9, dem_y_fn=dem_y_fn))

    raw_fps = sorted((geo_km03.get("building_footprints") or {}).get("buildings") or [], key=lambda f: -float(f.get("area_m2", 0.0)))
    bins, balanced_fps = {}, []
    for fp in raw_fps:
        wx, wz = cor.map_geo_xz(float(fp["cx"]), float(fp["cz"]))
        sm, lm = cor.to_slat(wx, wz)
        if 15980.0 <= sm <= 17455.0 and 16.0 <= abs(lm) <= 120.0:
            bk = (int(sm // 70.0), -1 if lm < 0 else 1, 1 if abs(lm) < 38.0 else 2)
            if bins.get(bk, 0) < (4 if abs(lm) < 38.0 else 3):
                bins[bk] = bins.get(bk, 0) + 1; balanced_fps.append(fp)
    buildings.extend(place_real_footprints(cor, balanced_fps, road_idx, placed_obbs, ASSET_FOOTPRINTS, POOLS_DINHQUAN, rng, s_range=(15980.0, 17455.0), lat_range=(16.5, 120.0), exclusions=bldg_ex, min_road_gap=3.2, pad_bldg=1.2, diversity_tracker=FacadeDiversityTracker(window=2), d_yaw=cor.d_yaw, belt1_max_lat=38.0, belt2_max_lat=106.0, dem_y_fn=dem_y_fn))

    fb_pool = ("kit_vn_dinhquan_town_shophouse_row", "kit_vn_shophouse_1f_tin", "kit_vn_house_2f_thai_roof", "kit_vn_eatery_com_binh_dan", "kit_vn_corner_cafe")
    for di, dist_m in enumerate((26.0, 48.0, 70.0, 92.0, 112.0)):
        for s_off in (-12.5, 12.5):
            wx, wz = cor.xz(k3c.S_XROAD_DQ_M + s_off, dist_m)
            ast = fb_pool[0] if (di % 2 == 0 and s_off > 0) else fb_pool[1 + (di + (1 if s_off > 0 else 0)) % (len(fb_pool) - 1)]
            _try_bldg(buildings, placed_obbs, road_idx, cor, dem_y_fn, ast, wx, wz, wrap_pi(cor.yaw_at(k3c.S_XROAD_DQ_M) + (0.0 if s_off > 0 else math.pi)), 2, rng, min_road=2.6, pad_bldg=1.0)
    for sj, side in ((k3c.S_XROAD_DQ_M, -1), (k3c.S_TOWN_SOUTH_E, 1)):
        for di, dist_m in enumerate((26.0, 44.0, 62.0)):
            for s_off in (-11.5, 11.5):
                wx, wz = cor.xz(sj + s_off, float(side) * dist_m)
                _try_bldg(buildings, placed_obbs, road_idx, cor, dem_y_fn, fb_pool[1 + (di + (1 if s_off > 0 else 0)) % (len(fb_pool) - 1)], wx, wz, wrap_pi(cor.yaw_at(sj) + (0.0 if s_off > 0 else math.pi)), 2, rng, min_road=2.6, pad_bldg=1.0)

    # 3. Belt 2-3 sightlines, open-lot horizon breakers & tasteful TT. Dinh Quan Belt-3 verticality clusters
    rev62_fol, rev62_props, rev62_lu = [], [], []
    for s_rng, zmode in (((15920.0, 16590.0), "rural"), ((16600.0, 17490.0), "mixed")):
        b23 = fill_belt23_sightlines(cor, road_idx, placed_obbs, rng, s_range=s_rng, zone_mode=zmode, sides=(-1, 1), max_gap_m=52.0, belt2_lat_range=(48.0, 94.0), belt3_lat_range=(114.0, 165.0), exclusions=bldg_ex, asset_footprints=ASSET_FOOTPRINTS, min_road_gap=4.4, pad_bldg=1.8, dem_y_fn=dem_y_fn)
        buildings.extend(b23["buildings"]); rev62_fol.extend(b23["foliage"])
        ob = build_open_lot_horizon_breakers(cor, road_idx, placed_obbs, rng, s_range=s_rng, sides=(-1, 1), exclusions=bldg_ex, grove_spacing_m=66.0, landuse_spacing_m=78.0, fg_prop_spacing_m=78.0, include_pylons=True, dem_y_fn=dem_y_fn, asset_footprints=ASSET_FOOTPRINTS)
        buildings.extend([b for b in ob["buildings"] if "lot_fence" not in str(b.get("asset") or "") and "yard_fence" not in str(b.get("asset") or "")])
        rev62_fol.extend(ob["foliage"]); rev62_props.extend(ob["props"]); rev62_lu.extend(ob["landuse_zones"])

    vert_dq = fill_belt25_verticality(cor, road_idx, placed_obbs, rng, s_range=(16740.0, 17340.0), zone_mode="urban", sides=(-1, 1), step_m=185.0, max_count=4, midrise_lat_range=(132.0, 185.0), skyline_lat_range=(195.0, 260.0), exclusions=bldg_ex, asset_footprints=ASSET_FOOTPRINTS, min_road_gap=115.0, pad_bldg=4.0, dem_y_fn=dem_y_fn)
    buildings.extend([v for v in vert_dq if str(v.get("asset") or "") == "kit_vn_midrise_cluster_6f"])

    clean_bldgs: list[dict[str, Any]] = []
    for b in buildings:
        bx, _, bz = (float(v) for v in b["pos"])
        asset = str(b.get("asset") or "")
        sm_b, lm_b = cor.to_slat(bx, bz)
        if "belt3" in asset and drivable_idx.min_clearance(bx, bz) < 110.0:
            b["asset"] = b["asset_type"] = "kit_vn_belt2_neighborhood_block"; b["belt"] = 2
        if abs(lm_b) > 38.0 and int(b.get("belt", 1)) < 2:
            b["belt"] = 2
        if int(b.get("belt", 1)) == 1 and asset not in ("kit_vn_ql20_fruit_stall_canopy", "kit_vn_granite_boulder_cluster"):
            cx, cz = cor.xz(clamp(sm_b, k3c.S_KM03_START_M, k3c.S_END_M), 0.0)
            vx, vz = cx - bx, cz - bz; vl, yw = math.hypot(vx, vz) or 1.0, float(b.get("yaw_rad", 0.0))
            if (math.sin(yw) * vx + math.cos(yw) * vz) / vl < 0.0:
                b["yaw_rad"] = round(wrap_pi(yw + math.pi), 4)
        b["km_tag"] = "km03"; clean_bldgs.append(b)
    for lst in (rev62_fol, rev62_props, rev62_lu):
        for it in lst:
            it["km_tag"] = "km03"
            if abs(float(it.get("lateral_m", 0.0))) > 38.0 and int(it.get("belt", 1)) < 2:
                it["belt"] = 2

    all_obbs = list(hero_obbs) + [obb_corners_xz(float(b["pos"][0]), float(b["pos"][2]), ASSET_FOOTPRINTS.get(str(b.get("asset") or ""), (10.0, 11.0))[0] * float(b["scale"][0]), ASSET_FOOTPRINTS.get(str(b.get("asset") or ""), (10.0, 11.0))[1] * float(b["scale"][0]), float(b["yaw_rad"])) for b in clean_bldgs]
    non_rock_obbs = list(non_rock_hero_obbs) + [obb_corners_xz(float(b["pos"][0]), float(b["pos"][2]), ASSET_FOOTPRINTS.get(str(b.get("asset") or ""), (10.0, 11.0))[0] * float(b["scale"][0]), ASSET_FOOTPRINTS.get(str(b.get("asset") or ""), (10.0, 11.0))[1] * float(b["scale"][0]), float(b["yaw_rad"])) for b in clean_bldgs if str(b.get("asset") or "") != "kit_vn_granite_boulder_cluster"]
    return clean_bldgs, rev62_fol, rev62_props, rev62_lu, all_obbs, non_rock_obbs


def build_km03_foliage(
    cor: CorridorFrame, road_idx: RoadClearanceIndex, bldg_obbs: list[list[tuple[float, float]]],
    non_rock_obbs: list[list[tuple[float, float]]], rev62_fol: list[dict[str, Any]],
    all_lot_polys: list[tuple[bool, list[tuple[float, float]]]], dem_y_fn: Any, rng: random.Random,
) -> list[dict[str, Any]]:
    """Build red-basalt orchards, Da Ba Chong rock-crevice forest, Cong Khe Da canopy, boulevard trees & NE wrap."""
    cands, fol_out = [], list(rev62_fol)
    orch = ("tree_vn_banyan_dense", "tree_vn_oil_shade", "tree_vn_terminalia_canopy", "tree_vn_tamarind_overhang", "tree_vn_toe3_spherical_canopy")
    for i, sv in enumerate(range(15915, 16325, 24)):
        for side in (-1.0, 1.0):
            ast = "tree_vn_rubber_single" if (i % 3 == 0 and side < 0) else orch[(i + (1 if side > 0 else 0)) % len(orch)]
            cands.append({"asset": ast, "s_m": float(sv) + rng.uniform(-2.0, 2.0), "lat_m": side * rng.uniform(13.5, 16.5), "min_road": 2.6, "min_tree_gap": 7.2})
            if i % 2 == 0:
                cands.append({"asset": orch[(i + 2) % len(orch)], "s_m": float(sv) + 6.0, "lat_m": side * rng.uniform(32.0, 46.0), "min_road": 3.2, "min_tree_gap": 8.0})

    # Curated Da Ba Chong pedestal-slope, rock-crevice & Cong Khe Da forest (bypasses granite rock OBBs, >= 2.2 m clear of QL.20!)
    crevice_fol: list[dict[str, Any]] = []
    def _add_crevice_tree(sv: float, lv: float, ast: str, sc_lo: float = 0.88, sc_hi: float = 1.15) -> None:
        wx, wz = cor.xz(sv, lv)
        if road_idx.min_clearance(wx, wz) < 2.2 or road_idx.min_sidewalk_clearance(wx, wz) < 1.0:
            return
        if any(br._dist_to_poly_xz(wx, wz, fp) < 1.8 for is_ft, fp in all_lot_polys if is_ft):
            return
        if any(obb_overlap_sat(obb_corners_xz(wx, wz, 1.2, 1.2, 0.0), bo, pad=1.1) for bo in non_rock_obbs):
            return
        sc = round(rng.uniform(sc_lo, sc_hi), 2)
        crevice_fol.append({
            "asset": ast, "asset_type": ast, "pos": [r2(wx), r2(float(dem_y_fn(wx, wz)) - 0.08), r2(wz)],
            "yaw_rad": round(rng.uniform(-math.pi, math.pi), 3),
            "tilt_x_deg": round(rng.uniform(-2.6, 2.6), 2), "tilt_z_deg": round(rng.uniform(-2.6, 2.6), 2),
            "scale": [sc, round(clamp(sc * rng.uniform(0.94, 1.12), 0.86, 1.24), 2), sc],
            "tint_rgb": [round(rng.uniform(0.78, 1.08), 2), round(rng.uniform(0.88, 1.14), 2), round(rng.uniform(0.72, 0.98), 2)],
            "s_m": r2(sv), "lateral_m": r2(lv), "belt": 1 if abs(lv) <= 38.0 else 2, "km_tag": "km03",
        })

    # 22 West Da Ba Chong pedestal-slope, rock-crevice & Cong Khe Da trees (s = 16,426..16,585 m, lat = -9.8..-38 m)
    west_crevice_trees = (
        # Roadside pedestal veil growing right on the brown slope against lower granite skirt (s04_fwd.png!)
        (16434.0, -10.8, "tree_vn_oil_shade", 0.86, 1.02), (16446.0, -12.4, "tree_vn_banyan_dense", 0.90, 1.06),
        (16458.0, -10.5, "tree_vn_terminalia_canopy", 0.88, 1.04), (16468.0, -11.4, "tree_vn_rubber_single", 0.92, 1.08),
        (16478.0, -10.6, "tree_vn_oil_shade", 0.85, 1.00), (16490.0, -11.2, "tree_vn_banyan_dense", 0.88, 1.04),
        (16501.0, -10.8, "tree_vn_terminalia_canopy", 0.90, 1.06), (16508.0, -13.6, "tree_vn_rubber_single", 0.92, 1.10),
        # Mid-slope & crevice trees framing Da Ba Chong massif
        (16436.0, -24.0, "tree_vn_banyan_dense", 0.96, 1.16), (16452.0, -26.5, "tree_vn_rubber_single", 0.95, 1.14),
        (16466.0, -33.5, "tree_vn_oil_shade", 0.98, 1.18), (16486.0, -31.5, "tree_vn_banyan_dense", 1.00, 1.18),
        (16504.0, -27.0, "tree_vn_rubber_single", 0.95, 1.15), (16514.0, -21.5, "tree_vn_oil_shade", 0.94, 1.12),
        # Behind West Cong Khe Da boulder chain & white-pillared park fence (s04b_fwd.png!)
        (16524.0, -18.5, "tree_vn_banyan_dense", 0.96, 1.16), (16536.0, -19.2, "tree_vn_tamarind_overhang", 0.95, 1.14),
        (16548.0, -18.8, "tree_vn_oil_shade", 0.94, 1.14), (16560.0, -19.5, "tree_vn_banyan_dense", 0.96, 1.16),
        (16574.0, -18.4, "tree_vn_terminalia_canopy", 0.94, 1.12), (16584.0, -21.0, "tree_vn_oil_shade", 0.95, 1.15),
        (16534.0, -31.0, "tree_vn_banyan_dense", 1.00, 1.18), (16568.0, -32.0, "tree_vn_rubber_single", 0.98, 1.16),
    )
    # East Cong Khe Da overhanging bang shade canopy (s04_fwd.png & s04b_fwd.png!) + forested hillside behind East Cliff
    east_gateway_trees = (
        (16492.0, 10.2, "tree_vn_terminalia_canopy", 0.94, 1.08), (16510.0, 11.4, "tree_vn_terminalia_canopy", 0.94, 1.06),
        (16568.0, 11.2, "tree_vn_terminalia_canopy", 0.94, 1.10),
        (16532.0, 18.5, "tree_vn_banyan_dense", 0.95, 1.14), (16546.0, 20.5, "tree_vn_oil_shade", 0.94, 1.14),
        (16560.0, 19.5, "tree_vn_banyan_dense", 0.96, 1.16), (16578.0, 18.0, "tree_vn_terminalia_canopy", 0.94, 1.12),
        (16590.0, 21.5, "tree_vn_oil_shade", 0.95, 1.14), (16540.0, 32.0, "tree_vn_banyan_dense", 1.00, 1.18),
        (16562.0, 30.0, "tree_vn_rubber_single", 0.96, 1.14), (16582.0, 34.0, "tree_vn_banyan_dense", 1.00, 1.18),
    )
    for sv, lv, ast, slo, shi in (*west_crevice_trees, *east_gateway_trees):
        _add_crevice_tree(sv, lv, ast, slo, shi)

    bvd = ("tree_vn_oil_shade", "tree_vn_banyan_dense", "tree_vn_terminalia_canopy", "tree_vn_tamarind_overhang")
    for i, sv in enumerate(range(16605, 17460, 26)):
        if (17008 <= sv <= 17098) or (17126 <= sv <= 17174):
            continue
        cands.append({"asset": bvd[i % len(bvd)], "s_m": float(sv), "lat_m": -rng.uniform(10.6, 12.2), "min_road": 2.1, "min_tree_gap": 7.4})
        if sv <= 16760 or (17200 <= sv <= 17245) or sv >= 17405:
            cands.append({"asset": bvd[(i + 2) % len(bvd)], "s_m": float(sv) + 6.0, "lat_m": rng.uniform(11.4, 13.4), "min_road": 2.2, "min_tree_gap": 7.6})

    grove_pool = ("forest_vn_hill_grove", "forest_vn_bamboo_grove", "kit_vn_riverbank_treeline_grove")
    def _add_grove(sv: float, lv: float, ast: str, sc_lo: float = 1.12, sc_hi: float = 1.42, allow_rock: bool = False) -> None:
        wx, wz = cor.xz(sv, lv)
        check_obbs = non_rock_obbs if allow_rock else bldg_obbs
        if road_idx.min_clearance(wx, wz) < (6.0 if allow_rock else 9.0) or road_idx.min_sidewalk_clearance(wx, wz) < 3.0 or any(br._dist_to_poly_xz(wx, wz, fp) < 5.0 for is_ft, fp in all_lot_polys if is_ft) or any(obb_overlap_sat(obb_corners_xz(wx, wz, 10.0 if allow_rock else 14.0, 10.0 if allow_rock else 14.0, 0.0), bo, pad=1.2) for bo in check_obbs):
            return
        sc = round(rng.uniform(sc_lo, sc_hi), 2)
        fol_out.append({"asset": ast, "asset_type": ast, "pos": [r2(wx), r2(float(dem_y_fn(wx, wz)) - 0.30), r2(wz)], "yaw_rad": round(rng.uniform(-math.pi, math.pi), 3), "tilt_x_deg": 0.0, "tilt_z_deg": 0.0, "scale": [sc, round(clamp(sc * rng.uniform(0.95, 1.12), 0.95, 1.50), 2), sc], "tint_rgb": [round(rng.uniform(0.84, 1.06), 2), round(rng.uniform(0.92, 1.14), 2), round(rng.uniform(0.76, 0.96), 2)], "s_m": r2(sv), "lateral_m": r2(lv), "belt": 2 if abs(lv) < 88.0 else 3, "km_tag": "km03"})

    # Tropical banana/bamboo groves against Da Ba Chong slope & behind West boulders/fence + hill groves behind East cliff!
    for sv, lv in ((16448.0, -23.0), (16506.0, -21.0), (16528.0, -21.5), (16546.0, -22.5), (16568.0, -22.0)):
        _add_grove(sv, lv, "forest_vn_bamboo_grove", 0.92, 1.14, allow_rock=True)
    for sv, lv in ((16536.0, 36.0), (16558.0, 44.0), (16582.0, 42.0)):
        _add_grove(sv, lv, "forest_vn_hill_grove", 1.08, 1.32, allow_rock=True)

    for gi, sv in enumerate(range(15960, 16620, 48)):
        _add_grove(float(sv), -56.0 - (gi % 2) * 18.0, grove_pool[gi % 3])
        _add_grove(float(sv) + 20.0, -112.0 - (gi % 2) * 22.0, grove_pool[(gi + 1) % 3], 1.22, 1.48)
        if gi % 2 == 0:
            _add_grove(float(sv) + 12.0, 62.0 + (gi % 3) * 14.0, grove_pool[(gi + 2) % 3])
    for gi, sv in enumerate(range(17430, 17660, 42)):
        for side in (-1.0, 1.0):
            _add_grove(float(sv), side * ((42.0 if sv < 17490 else 50.0) + (gi % 2) * 14.0), grove_pool[gi % 3], 1.18, 1.46)
    for gi, lv in enumerate(range(-108, 112, 36)):
        if abs(lv) >= 18:
            _add_grove(17592.0 + (gi % 2) * 18.0, float(lv), grove_pool[gi % 3], 1.22, 1.48)

    # 16 West Da Ba Chong slope/rock-crevice/fence understory strips + 5 East cliff hillside understory strips
    foot_shrubs = []
    shrub_coords = (
        (16432.0, -10.2), (16444.0, -10.8), (16456.0, -10.4), (16468.0, -10.2), (16480.0, -10.0), (16492.0, -10.2),
        (16504.0, -10.4), (16516.0, -14.4), (16528.0, -14.2), (16540.0, -14.0), (16552.0, -14.4), (16564.0, -14.6),
        (16578.0, -14.5), (16450.0, -21.5), (16476.0, -29.5), (16502.0, -24.0),
        (16524.0, 14.5), (16536.0, 17.5), (16556.0, 16.5), (16572.0, 16.0), (16584.0, 17.5),
    )
    for sv, lv in shrub_coords:
        wx, wz = cor.xz(sv, lv)
        if road_idx.min_clearance(wx, wz) >= 2.2 and road_idx.min_sidewalk_clearance(wx, wz) >= 1.0 and not any(br._dist_to_poly_xz(wx, wz, fp) < 1.8 for _, fp in all_lot_polys):
            sc_s = round(rng.uniform(0.92, 1.14), 2)
            foot_shrubs.append({"asset": "shrub_vn_rubber_understory_strip", "asset_type": "shrub_vn_rubber_understory_strip", "pos": [r2(wx), r2(float(dem_y_fn(wx, wz)) - 0.05), r2(wz)], "yaw_rad": round(wrap_pi(cor.yaw_at(sv) + math.pi * 0.5 + rng.uniform(-0.22, 0.22)), 3), "tilt_x_deg": 0.0, "tilt_z_deg": 0.0, "scale": [sc_s, round(sc_s * rng.uniform(0.95, 1.12), 2), sc_s], "tint_rgb": [round(rng.uniform(0.78, 0.96), 2), round(rng.uniform(0.92, 1.08), 2), round(rng.uniform(0.72, 0.88), 2)], "s_m": sv, "lateral_m": lv, "belt": 1, "km_tag": "km03"})

    existing_pts = [(float(f["pos"][0]), float(f["pos"][2]), 5.5) for f in fol_out + crevice_fol]
    placed = place_organic_foliage(cor, cands, road_idx, bldg_obbs, rng, existing_pts=existing_pts, min_road=2.1, min_tree_gap=6.0, dem_y_fn=dem_y_fn)
    groves = {"forest_vn_hill_grove", "forest_vn_bamboo_grove", "kit_vn_riverbank_treeline_grove", "forest_vn_rubber_row_3t"}
    out_fol: list[dict[str, Any]] = list(crevice_fol)
    for f in fol_out + placed + foot_shrubs:
        ast, fx, fz = str(f.get("asset") or ""), float(f["pos"][0]), float(f["pos"][2])
        if ast.startswith("shrub_") and any(br._dist_to_poly_xz(fx, fz, fp) < 1.6 for _, fp in all_lot_polys):
            continue
        if ast.startswith("tree_") and any(br._dist_to_poly_xz(fx, fz, fp) < 1.6 for is_ft, fp in all_lot_polys if is_ft):
            continue
        if ast in groves or ast == "shrub_vn_rubber_understory_strip" or not any(obb_overlap_sat(obb_corners_xz(fx, fz, 1.2, 1.2, 0.0), bo, pad=1.6 if ast.startswith("shrub_") else 3.0) for bo in bldg_obbs):
            f["belt"] = 1 if (abs(float(f.get("lateral_m", 0.0))) <= 38.0 and ast not in groves) else max(2, int(f.get("belt", 2)))
            f["km_tag"] = "km03"; out_fol.append(f)
    return out_fol


def build_km03_props_wires(cor: CorridorFrame, road_idx: RoadClearanceIndex, bldg_obbs: list[list[tuple[float, float]]], buildings: list[dict[str, Any]], net: dict[str, Any], gateway_props: list[dict[str, Any]], rev62_props: list[dict[str, Any]], dem_y_fn: Any, rng: random.Random) -> tuple[list[dict[str, Any]], list[dict[str, Any]], list[dict[str, Any]]]:
    """Build QCVN BEFORE lights, West lamps, synced East utility pole_span runs, park fence, clutter & parked vehicles."""
    props, wires, prop_obbs = list(gateway_props) + list(rev62_props), [], []

    # 1. QCVN 41:2019 Traffic Lights strictly BEFORE Central TT. Dinh Quan Intersection (s = 17,150 m!)
    for sv, stp, adir, lgrp, lv, sgn in ((17135.5, 17137.0, "nb", "dinhquan_xroad_nb", 8.6, 1.0), (17164.5, 17163.0, "sb", "dinhquan_xroad_sb", -8.6, -1.0)):
        px, py, pz, fx, fz, rx, rz = cor.frame_at(sv)
        tl = make_qcvn_traffic_light([px + rx * lv, py, pz + rz * lv], (sgn * fx, sgn * fz), sv, k3c.S_XROAD_DQ_M, stp, adir, lgrp, lv, 0.0)
        tl["km_tag"] = "km03"; props.append(tl)

    # 2. West-flank curved steel streetlights & East-flank synchronized pole_span utility runs (0/0/0/0/0/0/0!)
    lamp_pts: list[tuple[float, float]] = []
    for sv in range(15930, 17485, 48):
        if (16330 <= sv <= 16575) or (17015 <= sv <= 17095) or (17128 <= sv <= 17172):
            continue
        lat_l = -(k3c.W_RURAL * 0.5 + 2.4); px, pz = cor.xz(float(sv), lat_l)
        if road_idx.min_clearance(px, pz) >= 1.4 and not any(obb_overlap_sat(obb_corners_xz(px, pz, 1.0, 1.0, 0.0), b, pad=0.4) for b in bldg_obbs):
            props.append({"asset": "prop_vn_lamp_single_curved", "asset_type": "prop_vn_lamp_single_curved", "pos": [r2(px), r2(float(dem_y_fn(px, pz))), r2(pz)], "yaw_rad": round(wrap_pi(cor.yaw_at(float(sv)) + math.pi), 4), "s_m": float(sv), "lateral_m": r2(lat_l), "km_tag": "km03"})
            lamp_pts.append((px, pz))

    k3_pole_ex = [(16518.0, 16568.0, -40.0, 40.0), (16818.0, 16862.0, -40.0, 40.0), (17122.0, 17178.0, -40.0, 40.0), (17242.0, 17398.0, -40.0, 40.0)]
    for s0, s1 in ((15925.0, 16515.0), (16570.0, 17118.0), (17402.0, 17488.0)):
        kp, kw = build_synced_pole_wire_run(cor, road_idx, bldg_obbs, s_range=(s0, s1), side=1, lat_fn=k3c.W_RURAL * 0.5 + 2.6, step_m=44.0, exclusions=k3_pole_ex, existing_lamps=lamp_pts, min_road_gap=1.4, min_lamp_gap=2.2, bldg_pad=1.0, span_bldg_pad=0.55, max_span_m=66.0, sag_m=0.70, dem_y_fn=dem_y_fn, km_tag="km03")
        props.extend(kp); wires.extend(kw)

    # 3. TT. Dinh Quan sidewalk clutter & GLB-verified flush rooftop clusters
    clutter = scatter_vn_street_clutter(cor, road_idx, buildings, rng, s_range=(16600.0, 17430.0), interact_zones=net["interact_zones"], placed_obbs=list(bldg_obbs), asset_footprints=ASSET_FOOTPRINTS, include_rooftop=False, max_sidewalk=24, max_rooftop=0, min_road_gap=1.8, min_interact_gap=18.0, dem_y_fn=dem_y_fn)
    for cl in clutter:
        cl["km_tag"] = "km03"
    props.extend(clutter)

    roof_cands = [b for b in buildings if str(b.get("asset") or "") in FLAT_ROOFTOP_SLABS and 16600.0 <= float(b.get("s_m", 0.0)) <= 17430.0 and 14.0 <= abs(float(b.get("lateral_m", 0.0))) <= 48.0]
    rng.shuffle(roof_cands)
    for b in roof_cands[:10]:
        bx, by, bz = (float(v) for v in b["pos"])
        sc_raw, yw_b = b.get("scale", (1.0, 1.0, 1.0)), float(b.get("yaw_rad", 0.0))
        sx, sy, sz = float(sc_raw[0]), float(sc_raw[1]), float(sc_raw[2])
        lx, roof_y, lz = FLAT_ROOFTOP_SLABS[str(b["asset"])]; c_y, s_y = math.cos(yw_b), math.sin(yw_b)
        sc_r = round(rng.uniform(0.92, 1.06), 2)
        props.append({"asset": "prop_vn_rooftop_tank_ac_cluster", "asset_type": "prop_vn_rooftop_tank_ac_cluster", "pos": [r2(bx + c_y * (lx * sx) + s_y * (lz * sz)), r2(by + roof_y * sy - 0.06), r2(bz - s_y * (lx * sx) + c_y * (lz * sz))], "yaw_rad": round(wrap_pi(yw_b + rng.choice((0.0, math.pi * 0.5, math.pi))), 4), "s_m": r2(float(b["s_m"])), "lateral_m": r2(float(b["lateral_m"])), "belt": 1, "scale": [sc_r, sc_r, sc_r], "km_tag": "km03"})

    # 4. Rev 6.4 Hybrid 3D parked vehicles (eatery opposite Da Ba Chong, town strip, Market & Garage outer apron)
    def _place_veh(asset: str, sv: float, lat_v: float, dyaw: float = 0.0, y_o: float | None = None, tint: list[float] | None = None) -> None:
        wx, wz = cor.xz(sv, lat_v); yw, (bw, bd) = round(wrap_pi(cor.yaw_at(sv) + dyaw), 4), ASSET_FOOTPRINTS.get(asset, (2.2, 5.2))
        if not road_idx.obb_clear(wx, wz, bw, bd, yw, min_gap_m=1.2):
            return
        obb = obb_corners_xz(wx, wz, bw, bd, yw)
        if any(obb_overlap_sat(obb, prev, pad=0.55) for prev in bldg_obbs + prop_obbs):
            return
        prop_obbs.append(obb)
        ent: dict[str, Any] = {"asset": asset, "asset_type": asset, "pos": [r2(wx), r2(float(y_o) if y_o is not None else float(dem_y_fn(wx, wz))), r2(wz)], "yaw_rad": yw, "s_m": r2(sv), "lateral_m": r2(lat_v), "belt": 1, "km_tag": "km03"}
        if tint is not None:
            ent["tint_rgb"] = tint
        props.append(ent)

    for mode, sv, lv, dyw, yo in (
        ("bike", 16472.0, 9.8, -math.pi * 0.5, None), ("suv", 16486.0, 10.6, 0.0, None),
        ("car", 16640.0, 10.8, 0.0, None), ("bike", 16685.0, 10.8, -math.pi * 0.5, None), ("box", 16730.0, 11.4, 0.0, None),
        ("car", 16785.0, -11.0, math.pi, None), ("bike", 16895.0, 10.8, -math.pi * 0.5, None), ("car", 16935.0, 10.8, 0.0, None),
        ("flatbed", 16975.0, 11.6, 0.0, None), ("bike", 17205.0, 10.8, -math.pi * 0.5, None),
        ("bike", 17032.0, -17.0, math.pi * 0.5, k3c.Y_MARKET_DQ), ("bike", 17046.0, -17.0, math.pi * 0.5, k3c.Y_MARKET_DQ),
        ("bike", 17072.0, -17.0, math.pi * 0.5, k3c.Y_MARKET_DQ), ("car", 17028.0, -11.4, 0.0, k3c.Y_MARKET_DQ),
        ("car", 17062.0, -11.4, math.pi, k3c.Y_MARKET_DQ), ("box", 17080.0, -11.8, 0.0, k3c.Y_MARKET_DQ),
        ("coach", 17278.0, 29.0, 0.0, k3c.Y_GARAGE_DQ), ("box", 17360.0, 29.2, math.pi, k3c.Y_GARAGE_DQ), ("car", 17356.0, 12.0, 0.0, k3c.Y_GARAGE_DQ),
    ):
        ast, tnt = (pick_parked_car_type_and_tint(rng, suv_ratio=0.45) if mode == "car" else
                    ("prop_vn_parking_suv_pickup", [0.82, 0.78, 0.68]) if mode == "suv" else
                    ("prop_vn_parked_box_truck", list(rng.choice(VN_TRUCK_TINTS))) if mode == "box" else
                    ("prop_vn_parked_flatbed_truck", list(rng.choice(VN_TRUCK_TINTS))) if mode == "flatbed" else
                    ("prop_vn_parked_coach", list(rng.choice(VN_COACH_TINTS))) if mode == "coach" else ("prop_vn_motorbike_row", None))
        _place_veh(ast, sv, lv, dyw, yo, tnt)

    for ast, sv, lv, dyw in (("prop_vn_sign_urban_zone", 16310.0, 8.8, 0.0), ("prop_vn_sign_pedestrian_vn", 16295.0, 8.8, 0.0), ("prop_vn_sign_pedestrian_vn", 17118.0, 8.8, 0.0), ("prop_vn_bus_stop_shelter", 16760.0, 10.2, -math.pi * 0.5), ("prop_vn_bus_stop_shelter", 16965.0, -10.2, math.pi * 0.5)):
        px, pz = cor.xz(sv, lv)
        if road_idx.min_clearance(px, pz) >= 1.3 and not any(obb_overlap_sat(obb_corners_xz(px, pz, 2.4, 2.0, cor.yaw_at(sv) + dyw), b, pad=0.3) for b in bldg_obbs):
            props.append({"asset": ast, "asset_type": ast, "pos": [r2(px), r2(float(dem_y_fn(px, pz))), r2(pz)], "yaw_rad": round(wrap_pi(cor.yaw_at(sv) + dyw), 4), "s_m": sv, "lateral_m": lv, "km_tag": "km03"})

    # 5. Side-road end barriers, temporary Km 03 frontier barriers & West Da Ba Chong white-pillared park fence (s04b_fwd.png!)
    yaw_end = round(cor.yaw_at(k3c.S_END_M), 4)
    for lat_b in (-4.5, 0.0, 4.5):
        bx, bz = cor.xz(k3c.S_END_M + 4.5, lat_b)
        props.append({"asset": "prop_vn_roadwork_barrier", "asset_type": "prop_vn_roadwork_barrier", "stub_edge_id": "ml_ql20_s03_dinhquan_north", "pos": [r2(bx), r2(k3c.Y_END_KM03), r2(bz)], "yaw_rad": yaw_end, "s_m": k3c.S_END_M + 4.5, "lateral_m": lat_b, "km_tag": "km03"})
    for end_pt, (ux, uz) in net["stub_ends"]:
        rx_b, rz_b, byw = -uz, ux, round(math.atan2(-ux, -uz), 4)
        for off in (-2.0, 2.0):
            props.append({"asset": "prop_vn_roadwork_barrier", "asset_type": "prop_vn_roadwork_barrier", "pos": [r2(end_pt[0] + ux * 2.2 + rx_b * off), r2(end_pt[1]), r2(end_pt[2] + uz * 2.2 + rz_b * off)], "yaw_rad": byw, "s_m": k3c.S_XROAD_DQ_M, "lateral_m": 0.0, "km_tag": "km03"})
    fences_k3 = [{
        "id": "fence_s03_dbc_park_west", "kind": "iron_pillar", "height_m": 2.15, "collidable": True,
        "points_xz": [list(map(r2, cor.xz(float(sv), -15.5))) for sv in range(16515, 16596, 8)], "km_tag": "km03",
    }]
    return props, wires, fences_k3


def build_km03_surfaces_and_unified_horizons(cor: CorridorFrame, surf_km03: dict[str, Any], road_idx: RoadClearanceIndex, rev62_lu: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], list[dict[str, Any]], list[dict[str, Any]], list[dict[str, Any]]]:
    """Curate flat POI terraces (relocated south Da Ba Chong viewing bay, Market, Garage), landuse & >=680 m horizons."""
    _rect = lambda s0, s1, l0, l1: [list(map(r2, cor.xz(sv, lv))) for sv, lv in ((s0, l0), (s1, l0), (s1, l1), (s0, l1))]
    paved_lots: list[dict[str, Any]] = [
        {"id": "lot_s03_dbc_park_apron", "kind": "yard_concrete", "flat_terrace": True, "skirt_m": 1.8, "y": r2(k3c.Y_DBC_VIEW - 0.04), "points_xz": _rect(16340.0, 16418.0, -20.0, -6.6), "km_tag": "km03"},
        {"id": "lot_s03_dinhquan_market_plaza", "kind": "yard_concrete", "flat_terrace": True, "skirt_m": 1.8, "y": r2(k3c.Y_MARKET_DQ - 0.04), "points_xz": _rect(17016.0, 17094.0, -42.0, -6.8), "km_tag": "km03"},
        {"id": "lot_s03_dinhquan_garage_apron", "kind": "yard_concrete", "flat_terrace": True, "skirt_m": 1.8, "y": r2(k3c.Y_GARAGE_DQ - 0.04), "points_xz": _rect(17262.0, 17378.0, 6.6, 33.5), "km_tag": "km03"},
    ]
    for idx, raw_lot in enumerate(surf_km03.get("paved_lots") or []):
        pts_raw = raw_lot.get("points_xz") or raw_lot.get("polygon_xz") or []
        if len(pts_raw) < 3:
            continue
        pts_w = [cor.map_geo_xz(float(p[0]), float(p[1])) for p in pts_raw]
        cx, cz = sum(p[0] for p in pts_w) / len(pts_w), sum(p[1] for p in pts_w) / len(pts_w)
        sm, lm = cor.to_slat(cx, cz)
        if not (16140.0 <= sm <= 17440.0) or abs(lm) < 11.0 or abs(lm) > 68.0 or road_idx.min_clearance(cx, cz) < 2.2:
            continue
        if (16330.0 <= sm <= 16595.0 and lm < -5.0) or (16515.0 <= sm <= 16595.0 and lm > 6.0) or (17005.0 <= sm <= 17102.0 and lm < -5.0) or (17250.0 <= sm <= 17390.0 and lm > 5.0):
            continue
        paved_lots.append({"id": f"lot_s03_dq_{idx:03d}", "kind": str(raw_lot.get("kind") or "concrete_forecourt"), "flat_terrace": False, "points_xz": [[r2(px), r2(pz)] for px, pz in pts_w], "km_tag": "km03"})
        if len(paved_lots) >= 20:
            break

    _ribbon = lambda s0, s1, l0, l1, st=20.0: (lambda ss: [list(map(r2, cor.xz(sv, l0))) for sv in ss] + [list(map(r2, cor.xz(sv, l1))) for sv in reversed(ss)])([s0 + (s1 - s0) * (k / float(max(1, int(math.ceil((s1 - s0) / st))))) for k in range(max(1, int(math.ceil((s1 - s0) / st))) + 1)])
    landuse_zones = [
        {"id": lid, "kind": grp, "group": grp, "polygon_xz": _ribbon(s0, s1, l0, l1) if grp == "urban" else _rect(s0, s1, l0, l1), "km_tag": "km03"}
        for lid, grp, s0, s1, l0, l1 in (
            ("lu_s03_k3_redsoil_w", "laterite_dirt", 15900.0, 16335.0, -44.0, -7.5), ("lu_s03_k3_redsoil_e", "laterite_dirt", 15900.0, 16130.0, 7.5, 44.0),
            ("lu_s03_k3_orchard_w", "green", 15900.0, 16595.0, -340.0, -44.0), ("lu_s03_k3_orchard_e", "green", 15900.0, 16595.0, 44.0, 340.0),
            ("lu_s03_k3_dbc_park_w", "laterite_dirt", 16335.0, 16595.0, -44.0, -6.5), ("lu_s03_k3_dbc_shop_e", "urban", 16130.0, 16518.0, 6.4, 44.0),
            ("lu_s03_k3_dbc_cliff_e_soil", "laterite_dirt", 16518.0, 16595.0, 6.5, 22.0), ("lu_s03_k3_dbc_cliff_e_hill", "green", 16518.0, 16595.0, 22.0, 56.0),
            ("lu_s03_k3_dq_town_w", "urban", 16595.0, 17440.0, -72.0, -6.4), ("lu_s03_k3_dq_town_e", "urban", 16595.0, 17440.0, 6.4, 128.0),
            ("lu_s03_k3_dq_hills_w", "green", 16595.0, 17750.0, -340.0, -72.0), ("lu_s03_k3_dq_hills_e", "green", 16595.0, 17750.0, 128.0, 340.0),
            ("lu_s03_k3_north_grn_w", "green", 17440.0, 17750.0, -72.0, -14.0), ("lu_s03_k3_north_grn_e", "green", 17440.0, 17750.0, 14.0, 128.0),
        )
    ] + list(rev62_lu)
    terrain_zones = [{"id": f"tz_s03_k3_{i:03d}", "kind": str(tz.get("kind") or "orchard"), "km_tag": "km03", "points_xz": [[r2(p[0]), r2(p[1])] for p in (cor.map_geo_xz(float(q[0]), float(q[1])) for q in (tz.get("points_xz") or tz.get("polygon_xz") or []))]} for i, tz in enumerate((surf_km03.get("terrain_zones") or [])[:16]) if len(tz.get("points_xz") or tz.get("polygon_xz") or []) >= 3]
    horizons = [
        {"id": "horizon_seg03_full_west", "band": "forest", "y_base": 40.0, "height_m": 112.0, "tile_m": 260.0, "haze_factor": 0.72, "points_xz": [list(map(r2, cor.xz(float(sv), -780.0))) for sv in range(13100, 18301, 260)]},
        {"id": "horizon_seg03_full_east", "band": "forest", "y_base": 40.0, "height_m": 112.0, "tile_m": 260.0, "haze_factor": 0.72, "points_xz": [list(map(r2, cor.xz(float(sv), 780.0))) for sv in range(13100, 18301, 260)]},
        {"id": "horizon_seg03_full_north", "band": "forest", "y_base": 52.0, "height_m": 118.0, "tile_m": 260.0, "haze_factor": 0.76, "points_xz": [list(map(r2, cor.xz(18300.0, float(lv)))) for lv in range(-780, 781, 260)]},
    ]
    return paved_lots, landuse_zones, terrain_zones, horizons


def build_survey_evidence_km03(dem_hf: dict[str, Any]) -> dict[str, Any]:
    sv_raw = json.load(open(SV_EV_KM03_PATH, "r", encoding="utf-8"))
    sat_refs = ["seg_03_km03_esri_z18.jpg", "metric_seg_03_km03.png", "surface_seg_03_km03.png"]
    return build_km_survey_evidence(
        blueprint_path=BLUEPRINT_KM03_REL, streetview_dir=sv_raw["streetview_dir"], samples_spec=sv_raw["streetview_sha256_samples"],
        satellite_refs=sat_refs, sat_dir=SAT_DIR, geo_scouting_ref="_staging/geo/seg_03_ql20_langa_km03_real_geo.json", counts=sv_raw,
        vertical_profile_lock={"max_join_dy_m": 0.0, "connector_in_y_locked": True, "connector_in_y_m": k3c.Y_START_KM03, "dabachong_view_y_m": k3c.Y_DBC_VIEW, "dabachong_crest_y_m": k3c.Y_DBC_CREST, "dinhquan_market_y_m": k3c.Y_MARKET_DQ, "dinhquan_xroad_y_m": k3c.Y_XROAD_DQ, "dinhquan_garage_y_m": k3c.Y_GARAGE_DQ, "connector_out_y_m": k3c.Y_END_KM03, "streetview_slope_verified": True},
        dem_source={"provider": "AWS Mapzen/Copernicus Terrarium 30m DEM (Street-View Vertical Lock)", "elev_min_m": float(dem_hf["elev_min_m"]), "elev_max_m": float(dem_hf["elev_max_m"])},
        staging_archived=False, repo_root=REPO_ROOT,
    )


def sync_manifests_km03(cor: CorridorFrame, net: dict[str, Any]) -> dict[str, Any]:
    """Sync route_manifest.json & data/route_manifests/rt01_saigon_dalat.json to 17.52 km & 11 selectable zones."""
    dbc_x, dbc_z = cor.xz(k3c.S_DBC_MONO_M, k3c.LAT_DBC_MONO)
    mk_x, mk_z = cor.xz(k3c.S_MARKET_DQ_M, k3c.LAT_MARKET_DQ_HERO)
    gx, gy, gz = net["gara_lane_pos"]; ta_x, ta_z = cor.xz(17510.0, 0.0)
    zones_update = {
        "dbc_approach": {"label_vi": "QL.20 - Dốc Đá Ba Chồng", "label_en": "QL.20 - Da Ba Chong Climb", "sector_id": k3c.SECTOR_ID, "s_m": 16120.0, "s_start": 15900.0, "s_end": k3c.S_DBC_START, "lateral_offset_m": 3.2, "speed_limit_kmh": 60, "selectable": False},
        "da_ba_chong": {"label_vi": "Đá Ba Chồng - TT. Định Quán", "label_en": "Da Ba Chong - Dinh Quan Town", "sector_id": k3c.SECTOR_ID, "s_m": k3c.S_SPAWN_DBC_M, "s_start": k3c.S_DBC_START, "s_end": 16660.0, "lateral_offset_m": 3.2, "speed_limit_kmh": 50, "selectable": True},
        "pho_cho_dinh_quan": {"label_vi": "Phố Chợ TT. Định Quán", "label_en": "Dinh Quan Market Avenue", "sector_id": k3c.SECTOR_ID, "s_m": 16940.0, "s_start": 16660.0, "s_end": 17220.0, "lateral_offset_m": 3.2, "speed_limit_kmh": 50, "selectable": False},
        "repair_dinh_quan": {"label_vi": "Gara Sửa Xe Định Quán", "label_en": "Dinh Quan Repair Garage", "sector_id": k3c.SECTOR_ID, "s_m": k3c.S_GARAGE_M, "s_start": k3c.S_GARAGE_M, "s_end": k3c.S_GARAGE_M, "lateral_offset_m": 0.0, "speed_limit_kmh": 20, "selectable": False, "spawn_edge_id": "sr_dinhquan_garage_bay", "edge_id": "sr_dinhquan_garage_bay", "spawn_s_m": net["gara_edge_s"], "edge_s_m": net["gara_edge_s"], "spawn_pos": [gx, gy, gz], "spawn_forward": net["gara_fwd"]},
        "ql20_dinh_quan_north": {"label_vi": "QL.20 - Định Quán Bắc", "label_en": "QL.20 - Dinh Quan North", "sector_id": k3c.SECTOR_ID, "s_m": 17420.0, "s_start": 17220.0, "s_end": 17520.0, "lateral_offset_m": 3.2, "speed_limit_kmh": 60, "selectable": False},
    }
    for zid, zobj in zones_update.items():
        assert len(zobj["label_vi"]) <= 28, f"Zone '{zid}' label_vi > 28 chars: {zobj['label_vi']!r}"
    pois_add = [
        {"id": "poi_da_ba_chong", "kind": "landmark", "label_vi": "Danh Thắng Đá Ba Chồng (38m)", "label_en": "Da Ba Chong Granite Monolith (38m)", "s_m": k3c.S_DBC_MONO_M, "x": r2(dbc_x), "z": r2(dbc_z), "zone_id": "da_ba_chong"},
        {"id": "poi_cho_dinh_quan", "kind": "landmark", "label_vi": "Chợ Định Quán (QL.20)", "label_en": "Dinh Quan Market Hall (QL.20)", "s_m": k3c.S_MARKET_DQ_M, "x": r2(mk_x), "z": r2(mk_z), "zone_id": "pho_cho_dinh_quan"},
        {"id": "poi_repair_dinh_quan", "kind": "repair", "label_vi": "Gara Sửa Xe Định Quán", "label_en": "Dinh Quan Repair Garage", "s_m": k3c.S_GARAGE_M, "x": r2(gx), "z": r2(gz), "zone_id": "repair_dinh_quan"},
        {"id": "poi_seg03_km03_turnaround", "kind": "terminal", "label_vi": "QL.20 Định Quán Bắc (Quay Đầu Km 17.52)", "label_en": "QL.20 Dinh Quan North (Km 17.52 Turnaround)", "s_m": 17510.0, "x": r2(ta_x), "z": r2(ta_z), "zone_id": "ql20_dinh_quan_north"},
    ]
    cps_add = [{"x": r2(cor.xz(float(sv), 0.0)[0]), "y": r2(k3c.y_ground_full(float(sv))), "z": r2(cor.xz(float(sv), 0.0)[1]), "width_m": k3c.W_RURAL, "bank_deg": 0.0, "zone": "dbc_approach" if sv < k3c.S_DBC_START else ("da_ba_chong" if sv < 16660 else ("pho_cho_dinh_quan" if sv < 17220 else "ql20_dinh_quan_north"))} for sv in range(15920, 17521, 20)]
    sector_entry = {"id": k3c.SECTOR_ID, "index": 3, "s_start_m": k3c.S_SEC_START_M, "s_end_m": k3c.S_END_M, "data_path": f"res://data/routes/rt01_saigon_dalat/sectors/{k3c.SECTOR_ID}.json", "json_path": f"res://data/routes/rt01_saigon_dalat/sectors/{k3c.SECTOR_ID}.json", "baked_path": f"res://assets/routes_baked/rt01_saigon_dalat/{k3c.SECTOR_ID}.scn", "connector_in": km01.ic.CONNECTOR_IN, "connector_out": net["connector_out"]}
    res = sync_route_manifests(ROUTE_MANIFEST_PATH, CATALOG_MANIFEST_PATH, sector_entry, DISPLAY_NAME_VI, k3c.S_END_M, zones_update=zones_update, pois_replace_ids=("poi_seg03_km02_turnaround", "poi_seg03_km03_turnaround"), pois_add=pois_add, control_points_replace_zones=("dbc_approach", "da_ba_chong", "pho_cho_dinh_quan", "repair_dinh_quan", "ql20_dinh_quan_north"), control_points_add=cps_add, expected_selectable_zones=SELECTABLE_ZONES_11)
    for mp in (ROUTE_MANIFEST_PATH, CATALOG_MANIFEST_PATH):
        doc = json.load(open(mp, "r", encoding="utf-8")); doc["display_name_en"] = DISPLAY_NAME_EN; _atomic_write_json(mp, doc)
    return res


def main() -> int:
    geo_km03, surf_km03, rng = json.load(open(GEO_KM03_PATH, "r", encoding="utf-8")), json.load(open(SURF_KM03_PATH, "r", encoding="utf-8")), random.Random(20260219)
    prefix, km01_meta, km02_meta = build_clean_km02_prefix()
    cor, meta = k3c.build_full_corridor(km01_meta, km02_meta, geo_km03)
    net = k3c.build_km03_network(cor, meta)

    all_edges, all_scenic, all_aprons = list(prefix["road_graph"]["edges"]) + net["edges"], list(prefix["scenic_roads"]) + net["scenic_roads"], list(prefix["junction_aprons"]) + net["junction_aprons"]
    road_idx, drivable_idx = RoadClearanceIndex(all_edges, all_scenic, all_aprons), RoadClearanceIndex(all_edges, [], [])
    bbox_xz, dem_hf, dem_y_fn = k3c.make_full_dem_heightfield(cor, prefix["river_polygons"][0])
    heroes_k3, gateway_props, hero_obbs, non_rock_hero_obbs = k3c.build_km03_heroes_and_gateway(cor, net, dem_y_fn)
    bldg_k3, rev62_fol, rev62_props, rev62_lu, bldg_obbs, non_rock_obbs = build_km03_buildings(cor, geo_km03, road_idx, drivable_idx, hero_obbs, non_rock_hero_obbs, net, dem_y_fn, rng)
    lots_k3, lu_k3, tz_k3, horizons = build_km03_surfaces_and_unified_horizons(cor, surf_km03, road_idx, rev62_lu)
    all_paved_lots = list(prefix["paved_lots"]) + lots_k3
    all_lot_polys = [(lt.get("flat_terrace") is True, [(float(p[0]), float(p[-1])) for p in (lt.get("points_xz") or ())]) for lt in all_paved_lots if len(lt.get("points_xz") or ()) >= 3]
    fol_k3 = build_km03_foliage(cor, road_idx, bldg_obbs, non_rock_obbs, rev62_fol, all_lot_polys, dem_y_fn, rng)
    props_k3, wires_k3, fences_k3 = build_km03_props_wires(cor, road_idx, bldg_obbs, bldg_k3, net, gateway_props, rev62_props, dem_y_fn, rng)

    all_heroes, all_bldgs, all_fol, all_props = list(prefix["hero_placements"]) + heroes_k3, list(prefix["buildings"]) + bldg_k3, list(prefix["foliage"]) + fol_k3, list(prefix["props"]) + props_k3
    sector_payload: dict[str, Any] = {
        **prefix, "stage": "stage_3_ql20_dabachong_km03", "s_start_m": k3c.S_SEC_START_M, "s_end_m": k3c.S_END_M,
        "total_length_m": k3c.TOTAL_SEC_LEN_M, "water_y_m": k3c.WATER_Y_M, "bbox_metric_xz": bbox_xz,
        "connector_in": prefix["connector_in"], "connector_out": net["connector_out"],
        "survey_evidence": {**dict(prefix.get("survey_evidence") or {}), "km03": build_survey_evidence_km03(dem_hf)},
        "road_graph": {"nodes": list(prefix["road_graph"]["nodes"]) + net["nodes"], "edges": all_edges, "sector_connectors": {"in": prefix["connector_in"], "out": net["connector_out"]}},
        "junction_aprons": all_aprons, "dem_heightfield": dem_hf, "hero_placements": all_heroes, "hero_pois": all_heroes,
        "buildings": all_bldgs, "foliage": all_fol, "verge_clutter": make_verge_clutter_config(density_scale=0.76, vis_range_m=92.0, max_instances=2200),
        "props": all_props, "interact_zones": list(prefix["interact_zones"]) + net["interact_zones"],
        "crosswalks": list(prefix.get("crosswalks") or []) + net["crosswalks"], "overhead_wires": list(prefix["overhead_wires"]) + wires_k3,
        "fences": list(prefix["fences"]) + fences_k3, "city_blocks": [], "treeline_curtains": [],
        "landuse_zones": list(prefix["landuse_zones"]) + lu_k3, "terrain_zones": list(prefix["terrain_zones"]) + tz_k3,
        "paved_lots": all_paved_lots, "scenic_roads": all_scenic, "horizon_25d_ribbons": horizons, "far_ring_band": "forest",
    }

    audit_res = validate_sector_payload(sector_payload, road_idx=road_idx, corridor=cor, y_fn=k3c.y_ground_full, max_step_m=0.015, min_turn_radius_m=21.5, min_foliage_sw_clearance_m=0.10, max_dem_poke_m=-0.02)
    km03_grade, g_eid, g_s = km01._max_mainline_grade_pct([e for e in net["edges"] if e.get("is_mainline")])
    assert km03_grade <= 3.8, f"Km 03 mainline 10m chord grade {km03_grade}% > 3.8% at {g_eid} s={g_s}m!"
    shrub_bad = [f for f in all_fol if str(f.get("asset") or "").startswith("shrub_") and any(br._dist_to_poly_xz(float(f["pos"][0]), float(f["pos"][2]), fp) < (1.5 if is_ft else 1.2) for is_ft, fp in all_lot_polys)]
    assert not shrub_bad, f"Shrub(s) too close to paved_lots: {len(shrub_bad)}"
    req_s17 = {"hero_dabachong_three_boulders", "hero_dabachong_park_gate", "hero_dabachong_chevron_cliff", "hero_dinhquan_repair_garage", "hero_dinhquan_market_hall", "kit_vn_granite_boulder_cluster", "kit_vn_dinhquan_town_shophouse_row", "prop_vn_granite_roadside_boulder"}
    used = {str(it.get("asset") or "") for k in ("hero_placements", "buildings", "foliage", "props") for it in sector_payload[k]}
    assert not (req_s17 - used), f"Missing Stage 17 asset(s): {sorted(req_s17 - used)}"
    assert not audit_text_neutrality_and_emoji(json.dumps(sector_payload, ensure_ascii=False)), "Neutrality/Emoji violation!"
    ml_pts = [(s[1], s[3]) for s in cor.samples[::4]]
    for h in horizons:
        min_hd = min(math.hypot(float(p[0]) - mx, float(p[1]) - mz) for p in h["points_xz"] for mx, mz in ml_pts)
        assert min_hd >= 680.0, f"Horizon {h['id']} too close to mainline: {min_hd:.1f}m < 680m!"

    text_out = json.dumps(sector_payload, ensure_ascii=False, separators=(",", ":")) + "\n"
    with open(SEG03_JSON_PATH, "w", encoding="utf-8", newline="\n") as f:
        f.write(text_out)
    man_res = sync_manifests_km03(cor, net)

    c_out = net["connector_out"]
    sx_sp, sy_sp, sz_sp, _, _, srx, srz = cor.frame_at(k3c.S_SPAWN_DBC_M)
    _cnt = lambda lst, ast: sum(1 for it in lst if it.get("asset") == ast)
    print(f"[OK] Wrote {SEG03_JSON_PATH} ({len(text_out.encode('utf-8')) / 1024.0:.1f} KB, 4.52 km unified Km01+02+03)\n"
          f"     connector_out n_ml_17520: pos={c_out['pos']} tan={c_out['tangent']} yaw={c_out['yaw_rad']} ({c_out['yaw_deg']}deg)\n"
          f"     da_ba_chong spawn (s={k3c.S_SPAWN_DBC_M}m, lat=+3.2m): pos={[r2(sx_sp + srx * 3.2), r2(sy_sp), r2(sz_sp + srz * 3.2)]} yaw={round(cor.yaw_at(k3c.S_SPAWN_DBC_M), 4)}\n"
          f"     repair_dinh_quan center: pos={net['gara_lane_pos']} yaw={net['gara_yaw']}\n"
          f"     km03 max_grade={km03_grade:.2f}% ({g_eid} s={g_s}m) | edges={len(all_edges)} aprons={len(all_aprons)} TL={audit_res['traffic_lights']}\n"
          f"     Stage17+: boulders_3={_cnt(all_heroes,'hero_dabachong_three_boulders')} chevron_cliff={_cnt(all_heroes,'hero_dabachong_chevron_cliff')} clusters={_cnt(all_bldgs,'kit_vn_granite_boulder_cluster')} rows_dq={_cnt(all_bldgs,'kit_vn_dinhquan_town_shophouse_row')} gw_boulders={_cnt(all_props,'prop_vn_granite_roadside_boulder')}\n"
          f"     Total seg_03: heroes={len(all_heroes)} bldg={len(all_bldgs)} fol={len(all_fol)} props={len(all_props)} wires={len(sector_payload['overhead_wires'])} fences={len(sector_payload['fences'])} lots={len(all_paved_lots)} lu={len(sector_payload['landuse_zones'])} unique_GLBs={audit_res['unique_assets']}\n"
          f"     audit: overlaps={audit_res['overlap_count']} apron_issues={audit_res['apron_issue_count']} max_step={audit_res['max_step_m']:.4f}m dem_poke={audit_res['max_dem_poke']:+.3f}m\n"
          f"     manifests: {man_res['distance_km']} km | sectors={man_res['sectors_count']} | selectable={len(man_res['selectable_zones'])} | pois={man_res['pois_count']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
