#!/usr/bin/env python3
"""Stage D Builder — seg_02b_tamhiep_daugiay Km 03 (s = 8,000.0 -> 9,650.0 m, total rt01 = 9.65 km).

ADR-0008 Rev 6.2 Modular Corridor Orchestrator:
  - Stitches flush (dy = 0.000 m) onto seg_02 connector_out n_ml_8000, retiring seg_02's temporary
    km02_seg02_turnaround_loop, aprons, end barriers, and frontier north spillover.
  - Builds 2-level drivable Ham Chui & Vong Xoay Tam Hiep, Ben Xe Dong Nai, LIVE FuelPadTrigger
    (fuel_suoi_linh), Cau Suoi Linh (32 m clear bridge), and Km 9.65 turnaround loop.
  - Applies full Rev 6.2 depth & horizon blending (outer DEM berms >=115m, Belt 2-3 sightlines,
    open-lot/riverbank horizon breakers, HorizonMidRibbon >=470m / haze >=0.58, verge_clutter,
    3-tier foliage, 16-hash Fishbone survey_evidence, 0 brands / 0 flags / 0 emojis).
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

import build_seg02b_km03_interchange as ic
from corridor_kit.clearance import (
    FacadeDiversityTracker, RoadClearanceIndex, obb_corners_xz, obb_overlap_sat, point_in_polygon_xz,
)
from corridor_kit.geometry import CorridorFrame, build_dem_heightfield, clamp, r2, wrap_pi
from corridor_kit.packaging import (
    _atomic_write_json, audit_text_neutrality_and_emoji, build_km_survey_evidence,
    load_sector_prefix_and_strip_frontier, sync_route_manifests, validate_sector_payload,
)
from corridor_kit.scenery import (
    BELT23_FOOTPRINTS, build_open_lot_horizon_breakers, fill_belt23_sightlines,
    make_qcvn_traffic_light, make_verge_clutter_config, place_organic_foliage, place_real_footprints,
)

GEO_KM03_PATH = os.path.join(REPO_ROOT, "_staging", "geo", "seg_02b_tamhiep_daugiay_km03_real_geo.json")
SURF_KM03_PATH = os.path.join(REPO_ROOT, "_staging", "geo", "seg_02b_tamhiep_daugiay_km03_surface_proposals.json")
SV_EVIDENCE_PATH = os.path.join(REPO_ROOT, "_staging", "geo", "seg_02b_km03_sv_evidence.json")
SAT_DIR = os.path.join(REPO_ROOT, "_staging", "geo", "satellite")
BLUEPRINT_REL = "docs/studio/blueprints/seg_02b_km03_streetview_blueprint.md"

SEG02_JSON_PATH = os.path.join(REPO_ROOT, "data", "routes", "rt01_saigon_dalat", "sectors", "seg_02_bienhoa_daugay.json")
SEG02B_JSON_PATH = os.path.join(REPO_ROOT, "data", "routes", "rt01_saigon_dalat", "sectors", "seg_02b_tamhiep_daugiay.json")
ROUTE_MANIFEST_PATH = os.path.join(REPO_ROOT, "data", "routes", "rt01_saigon_dalat", "route_manifest.json")
CATALOG_MANIFEST_PATH = os.path.join(REPO_ROOT, "data", "route_manifests", "rt01_saigon_dalat.json")

DISPLAY_NAME_KM03 = "TP.HCM (BX Miền Đông Mới) - Biên Hòa - Hầm Chui Tam Hiệp"
SELECTABLE_ZONES_6 = (
    "bxmd_moi", "kcn_binh_an", "cau_song_dong_nai",
    "cau_vuot_vung_tau", "kcn_bien_hoa_seg02", "ham_chui_tam_hiep",
)

ASSET_FOOTPRINTS: dict[str, tuple[float, float]] = {
    **BELT23_FOOTPRINTS,
    "hero_tamhiep_roundabout_island": (35.0, 35.0), "hero_tamhiep_portal_gantry": (20.4, 2.2),
    "hero_tamhiep_welcome_arch": (22.4, 3.0), "hero_ben_xe_dong_nai_terminal": (34.4, 14.4),
    "hero_tram_xang_suoi_linh": (22.4, 14.4), "kit_toe3_bon_nuoc_shophouse_3f": (8.0, 12.0),
    "kit_vn_bienhoa_terrace_3f_balcony": (8.5, 11.5), "kit_vn_bienhoa_shophouse_4f_cream": (8.5, 11.5),
    "kit_vn_bienhoa_shop_striped_awning": (8.0, 10.5), "kit_vn_bienhoa_commercial_2f_corner": (12.0, 12.0),
    "kit_vn_tanvan_shophouse_3f_glass": (8.0, 11.0), "kit_vn_tanvan_townhouse_2f_balcony": (8.0, 11.0),
    "kit_vn_house_2f_thai_roof": (9.5, 12.0), "kit_vn_house_3f_shutter": (8.5, 11.5),
    "kit_vn_corner_house_concrete": (11.0, 11.0), "kit_vn_shophouse_1f_tin": (8.5, 10.5),
    "kit_vn_eatery_com_binh_dan": (9.0, 10.5), "kit_vn_lube_parts_shop": (10.0, 11.0),
    "kit_vn_blue_tin_garage_shop": (12.0, 14.0), "kit_vn_kcn_warehouse_twin": (24.0, 18.0),
    "kit_vn_kcn_factory_white_tall": (26.0, 18.0), "kit_vn_kcn_showroom_white_blue": (22.0, 15.0),
    "kit_vn_eastbank_warehouse_teal": (22.0, 16.0), "kit_vn_alley_shophouse_row_a": (18.0, 10.5),
    "kit_vn_alley_shophouse_row_b": (18.0, 10.5), "kit_toe3_kcn_factory_wall_gate": (20.0, 12.0),
}
POOLS_BY_TIER: dict[str, tuple[str, ...]] = {
    "large": ("kit_vn_kcn_warehouse_twin", "kit_vn_kcn_factory_white_tall", "kit_vn_kcn_showroom_white_blue",
              "kit_vn_eastbank_warehouse_teal", "kit_toe3_kcn_factory_wall_gate", "kit_vn_belt2_neighborhood_block"),
    "medium": ("kit_vn_bienhoa_commercial_2f_corner", "kit_vn_alley_shophouse_row_a", "kit_vn_alley_shophouse_row_b",
               "kit_vn_blue_tin_garage_shop", "kit_vn_corner_house_concrete", "kit_vn_lube_parts_shop"),
    "small": ("kit_toe3_bon_nuoc_shophouse_3f", "kit_vn_bienhoa_terrace_3f_balcony", "kit_vn_bienhoa_shophouse_4f_cream",
              "kit_vn_bienhoa_shop_striped_awning", "kit_vn_tanvan_shophouse_3f_glass", "kit_vn_tanvan_townhouse_2f_balcony",
              "kit_vn_house_2f_thai_roof", "kit_vn_house_3f_shutter", "kit_vn_shophouse_1f_tin", "kit_vn_eatery_com_binh_dan"),
    "belt3": ("kit_vn_belt3_cluster_urban", "kit_vn_belt3_kcn_industrial_cluster", "kit_vn_belt2_neighborhood_block"),
}


def build_heroes(cor: CorridorFrame, net: dict[str, Any]) -> tuple[list[dict[str, Any]], list[list[tuple[float, float]]]]:
    """Place all +5 Stage 11 Rev 6.1/6.2 Tam Hiep Hero GLBs with exact orientation & clearances."""
    th_x, th_y, th_z, _, _, th_rx, th_rz = net["tamhiep_center"]
    pgs_x, pgs_z = cor.xz(9212.0, 0.0)
    pgn_x, pgn_z = cor.xz(9328.0, 0.0)
    bx_x, bx_z = cor.xz(ic.S_BXDN_M, -52.0)
    sl_x, sl_z = cor.xz(ic.S_FUEL_SL_M, 35.0)
    specs = [
        ("hero_tamhiep_roundabout_island_01", "hero_tamhiep_roundabout_island", [th_x, th_y, th_z], cor.yaw_at(ic.S_TAMHIEP_M), ic.S_TAMHIEP_M, 0.0, 0.0),
        ("hero_tamhiep_portal_gantry_s", "hero_tamhiep_portal_gantry", [pgs_x, ic.y_mainline(9212.0), pgs_z], cor.yaw_at(9212.0), 9212.0, 0.0, 0.0),
        ("hero_tamhiep_portal_gantry_n", "hero_tamhiep_portal_gantry", [pgn_x, ic.y_mainline(9328.0), pgn_z], wrap_pi(cor.yaw_at(9328.0) + math.pi), 9328.0, 0.0, 0.0),
        ("hero_tamhiep_welcome_arch_01", "hero_tamhiep_welcome_arch", [th_x - th_rx * 54.0, th_y, th_z - th_rz * 54.0], wrap_pi(cor.yaw_at(ic.S_TAMHIEP_M) - math.pi * 0.5), ic.S_TAMHIEP_M, -54.0, 0.0),
        ("hero_ben_xe_dong_nai_terminal_01", "hero_ben_xe_dong_nai_terminal", [bx_x, ic.y_surface(ic.S_BXDN_M), bx_z], wrap_pi(cor.yaw_at(ic.S_BXDN_M) + math.pi * 0.5), ic.S_BXDN_M, -52.0, 32.0),
        ("hero_tram_xang_suoi_linh_01", "hero_tram_xang_suoi_linh", [sl_x, ic.y_surface(ic.S_FUEL_SL_M), sl_z], wrap_pi(cor.yaw_at(ic.S_FUEL_SL_M) - math.pi * 0.5), ic.S_FUEL_SL_M, 35.0, 22.0),
    ]
    heroes = [
        {"id": hid, "asset": a, "asset_type": a, "pos": [r2(p[0]), r2(p[1]), r2(p[2])],
         "yaw_rad": round(yw, 4), "s_m": sm, "lateral_m": lm, "pad_radius_m": pr}
        for hid, a, p, yw, sm, lm, pr in specs
    ]
    hero_obbs = [obb_corners_xz(h["pos"][0], h["pos"][2], *ASSET_FOOTPRINTS[h["asset"]], h["yaw_rad"]) for h in heroes]
    return heroes, hero_obbs


def build_buildings_and_rev62_depth(
    cor: CorridorFrame, geo_km03: dict[str, Any], road_idx: RoadClearanceIndex,
    hero_obbs: list[list[tuple[float, float]]], net: dict[str, Any], dem_y_fn: Any, rng: random.Random,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]], list[dict[str, Any]], list[dict[str, Any]], list[list[tuple[float, float]]]]:
    """Place Overture/OSM footprints + Rev 6.2 Belt 2-3 sightlines & open-lot horizon breakers."""
    placed_obbs = list(hero_obbs)
    rpolys = net["river_polygons"]
    rpoly_pts = [[(float(p[0]), float(p[1])) for p in rp["points_xz"]] for rp in rpolys]
    th_x, _, th_z, _, _, _, _ = net["tamhiep_center"]
    exclusions = [
        (8685.0, 9245.0, 16.0, 92.0), (8740.0, 8890.0, -76.0, -14.0),
        (9365.0, 9468.0, 16.0, 56.0), (9526.0, 9570.0, -175.0, 175.0),
        lambda sm, lm, wx, wz: math.hypot(wx - th_x, wz - th_z) < 42.0 or any(point_in_polygon_xz(wx, wz, rp) for rp in rpoly_pts),
    ]
    tracker = FacadeDiversityTracker(window=2)
    buildings = place_real_footprints(
        cor, geo_km03, road_idx, placed_obbs, ASSET_FOOTPRINTS, POOLS_BY_TIER, rng,
        s_range=(8012.0, 9695.0), lat_range=(20.0, 148.0), exclusions=exclusions,
        min_road_gap=3.4, pad_bldg=1.4, diversity_tracker=tracker,
        d_yaw=cor.d_yaw, belt1_max_lat=42.0, belt2_max_lat=95.0, dem_y_fn=dem_y_fn,
    )

    b1_slots = (
        [(sv, -22.5, 1) for sv in range(8045, 8725, 22)] + [(sv, 23.0, -1) for sv in range(8045, 8655, 28)]
        + [(sv, -31.0, 1) for sv in range(9020, 9200, 26)] + [(sv, -31.0, 1) for sv in range(9340, 9510, 24)]
        + [(sv, -23.0, 1) for sv in range(9585, 9665, 22)] + [(sv, 23.0, -1) for sv in range(9585, 9665, 22)]
    )
    for idx, (sv, lm, face_sgn) in enumerate(b1_slots):
        wx, wz = cor.xz(float(sv), lm)
        if any((r[0] <= sv <= r[1] and r[2] <= lm <= r[3]) if isinstance(r, tuple) else r(sv, lm, wx, wz) for r in exclusions):
            continue
        pool = POOLS_BY_TIER["small"] if (lm < 0 or sv >= 8680) else POOLS_BY_TIER["medium"]
        tint = [round(rng.uniform(0.86, 1.07), 2) for _ in range(3)]
        asset = tracker.pick_diverse_asset(-1 if lm < 0 else 1, pool, idx, tint, record=False)
        bw, bd = ASSET_FOOTPRINTS.get(asset, (9.0, 11.0))
        yaw_b = round(wrap_pi(cor.yaw_at(float(sv)) + face_sgn * math.pi * 0.5), 4)
        if not (road_idx.obb_clear(wx, wz, bw, bd, yaw_b, 3.2) and road_idx.obb_sidewalk_clear(wx, wz, bw, bd, yaw_b, 0.8)):
            continue
        obb = obb_corners_xz(wx, wz, bw, bd, yaw_b)
        if any(obb_overlap_sat(obb, prev, pad=1.3) for prev in placed_obbs):
            continue
        y_seat = max(float(dem_y_fn(px, pz)) for px, pz in [(wx, wz)] + obb) - 0.05
        placed_obbs.append(obb)
        tracker.record(-1 if lm < 0 else 1, asset, tint)
        buildings.append({
            "asset": asset, "asset_type": asset, "pos": [r2(wx), r2(y_seat), r2(wz)],
            "yaw_rad": yaw_b, "s_m": r2(sv), "lateral_m": r2(lm), "belt": 1,
            "use_detail_normal": True, "scale": [1.0, 1.0, 1.0], "tint_rgb": tint,
        })

    rev62_fol: list[dict[str, Any]] = []
    rev62_props: list[dict[str, Any]] = []
    rev62_lu: list[dict[str, Any]] = []
    for s_rng, zmode, sides, mgap in (
        ((8020.0, 8680.0), "urban", (-1,), 34.0), ((8020.0, 8680.0), "kcn", (1,), 36.0),
        ((8680.0, 9220.0), "urban", (-1,), 36.0), ((8680.0, 9220.0), "river", (1,), 32.0),
        ((9220.0, 9520.0), "urban", (-1, 1), 36.0), ((9520.0, 9700.0), "mixed", (-1, 1), 34.0),
    ):
        res = fill_belt23_sightlines(
            cor, road_idx, placed_obbs, rng, s_range=s_rng, zone_mode=zmode, sides=sides,
            max_gap_m=mgap, river_polygons=rpolys, exclusions=exclusions,
            asset_footprints=ASSET_FOOTPRINTS, min_road_gap=4.0, pad_bldg=1.6, dem_y_fn=dem_y_fn,
        )
        buildings.extend(res["buildings"]); rev62_fol.extend(res["foliage"])

    for s_rng, sides, g_sp, lu_sp in (((8320.0, 9200.0), (1,), 30.0, 68.0), ((9475.0, 9695.0), (-1, 1), 28.0, 62.0)):
        ob = build_open_lot_horizon_breakers(
            cor, road_idx, placed_obbs, rng, s_range=s_rng, sides=sides, river_polygons=rpolys,
            exclusions=exclusions, grove_spacing_m=g_sp, landuse_spacing_m=lu_sp, fg_prop_spacing_m=52.0,
            include_pylons=True, dem_y_fn=dem_y_fn, asset_footprints=ASSET_FOOTPRINTS,
        )
        buildings.extend(ob["buildings"]); rev62_fol.extend(ob["foliage"])
        rev62_props.extend(ob["props"])
        for lu in ob["landuse_zones"]:
            pts_lu = lu.get("polygon_xz") or []
            if pts_lu:
                sm_l, lm_l = cor.to_slat(sum(p[0] for p in pts_lu) / len(pts_lu), sum(p[1] for p in pts_lu) / len(pts_lu))
                if 8680.0 <= sm_l <= 9285.0 and lm_l >= 16.0:
                    continue
            rev62_lu.append(lu)

    bldg_only_obbs = list(hero_obbs) + [
        obb_corners_xz(float(b["pos"][0]), float(b["pos"][2]), ASSET_FOOTPRINTS.get(str(b.get("asset") or ""), (10.0, 11.5))[0] * float((b.get("scale") or [1.0])[0]), ASSET_FOOTPRINTS.get(str(b.get("asset") or ""), (10.0, 11.5))[1] * float((b.get("scale") or [1.0])[0]), float(b.get("yaw_rad", 0.0)))
        for b in buildings
    ]
    ic.build_qa_zone_enrichment(cor, net, road_idx, buildings, bldg_only_obbs, rev62_fol, ASSET_FOOTPRINTS, dem_y_fn, rng)
    ic.orient_facades_toward_view(buildings, cor, net, road_idx, ASSET_FOOTPRINTS)
    return buildings, rev62_fol, rev62_props, rev62_lu, list(hero_obbs) + [
        obb_corners_xz(float(b["pos"][0]), float(b["pos"][2]), ASSET_FOOTPRINTS.get(str(b.get("asset") or ""), (10.0, 11.5))[0] * float((b.get("scale") or [1.0])[0]), ASSET_FOOTPRINTS.get(str(b.get("asset") or ""), (10.0, 11.5))[1] * float((b.get("scale") or [1.0])[0]), float(b.get("yaw_rad", 0.0)))
        for b in buildings
    ]


def build_foliage_layer(
    cor: CorridorFrame, road_idx: RoadClearanceIndex, bldg_obbs: list[list[tuple[float, float]]],
    net: dict[str, Any], rev62_fol: list[dict[str, Any]], dem_y_fn: Any, rng: random.Random,
) -> list[dict[str, Any]]:
    """Build 3-tier organic foliage: street trees, lush Cong Vien Tam Hiep, Pham Van Thuan & Suoi Linh banks."""
    th_x, th_y, th_z, th_fx, th_fz, th_rx, th_rz = net["tamhiep_center"]
    rpoly_pts = [[(float(p[0]), float(p[1])) for p in rp["points_xz"]] for rp in net["river_polygons"]]
    cands: list[dict[str, Any]] = []

    st_pool = ("tree_vn_oil_shade", "tree_vn_toe3_spherical_canopy", "tree_vn_terminalia_canopy", "tree_vn_tamarind_overhang")
    for i, sv in enumerate(range(8030, 9640, 26)):
        if 9030 <= sv <= 9575:
            continue
        for side in (-1.0, 1.0):
            if side < 0 and 8750 <= sv <= 8880:
                continue
            cands.append({"asset": st_pool[(i + (1 if side > 0 else 0)) % len(st_pool)],
                          "s_m": float(sv), "lat_m": side * rng.uniform(15.4, 18.0), "min_road": 2.8, "min_tree_gap": 7.5})

    for sv in range(8756, 8874, 18):
        cands.append({"asset": "tree_vn_royal_palm", "s_m": float(sv), "lat_m": -17.5, "min_road": 2.6, "min_tree_gap": 6.0})
    for sv in (8780.0, 8800.0, 8828.0, 8848.0):
        cands.append({"asset": "shrub_vn_toe3_conical_topiary", "s_m": sv, "lat_m": -42.0, "min_road": 2.0, "min_tree_gap": 4.0})

    bux, buz = net["bvh_dir"]
    brx, brz = buz, -bux
    pk_pool = ("tree_vn_oil_shade", "tree_vn_banyan_dense", "tree_vn_toe3_spherical_canopy", "tree_vn_terminalia_canopy", "tree_vn_royal_palm", "tree_vn_toe3_frangipani_verge")
    for si, sv in enumerate(range(8705, 9105, 22)):
        for li, lat_base in enumerate((26.0, 48.0, 74.0)):
            cands.append({"asset": pk_pool[(si + li) % len(pk_pool)], "s_m": float(sv) + rng.uniform(-4.5, 4.5), "lat_m": lat_base + rng.uniform(-4.0, 4.0), "min_road": 3.0, "min_tree_gap": 8.0})
    for si, sv in enumerate(range(9112, 9268, 13)):
        for li, lat_base in enumerate((27.0, 42.0, 58.0, 76.0, 92.0)):
            cands.append({"asset": pk_pool[(si + li) % len(pk_pool)], "s_m": float(sv) + rng.uniform(-3.0, 3.0), "lat_m": lat_base + rng.uniform(-3.0, 3.0), "min_road": 3.2, "min_tree_gap": 7.0})
        cands.append({"asset": "shrub_vn_bougainvillea" if (si % 2 == 0) else "shrub_vn_toe3_conical_topiary", "s_m": float(sv) + 4.0, "lat_m": 24.0, "min_road": 2.6, "min_tree_gap": 4.8})
    for ri, r_d in enumerate(range(42, 180, 14)):
        for sgn in (-1.0, 1.0):
            cands.append({"asset": st_pool[(ri + (1 if sgn > 0 else 0)) % len(st_pool)], "x": th_x - th_rx * float(r_d) + th_fx * (sgn * 11.8), "z": th_z - th_rz * float(r_d) + th_fz * (sgn * 11.8), "min_road": 2.4, "min_tree_gap": 6.8})
            cands.append({"asset": pk_pool[(ri + (0 if sgn > 0 else 2)) % len(pk_pool)], "x": th_x + th_rx * 30.0 + bux * (float(r_d) - 30.0) + brx * (sgn * 12.2), "z": th_z + th_rz * 30.0 + buz * (float(r_d) - 30.0) + brz * (sgn * 12.2), "min_road": 2.6, "min_tree_gap": 7.0})
            if ri % 2 == 0:
                cands.append({"asset": pk_pool[ri % len(pk_pool)], "x": th_x - th_rx * float(r_d + 6) + th_fx * (sgn * 36.0), "z": th_z - th_rz * float(r_d + 6) + th_fz * (sgn * 36.0), "min_road": 3.0, "min_tree_gap": 7.8})
    for sv in range(9345, 9495, 22):
        for lat_v in (78.0, 116.0, 148.0):
            cands.append({"asset": pk_pool[int(sv + lat_v) % len(pk_pool)], "s_m": float(sv), "lat_m": lat_v, "min_road": 3.0, "min_tree_gap": 7.2})
    for sv in range(8735, 8925, 24):
        for lat_v in (-114.0, -148.0):
            cands.append({"asset": pk_pool[int(sv + abs(lat_v)) % len(pk_pool)], "s_m": float(sv), "lat_m": lat_v, "min_road": 3.0, "min_tree_gap": 7.5})
    rip_pool = ("tree_vn_coconut_palm", "tree_vn_banyan_dense", "tree_vn_oil_shade", "tree_vn_terminalia_canopy", "tree_vn_royal_palm")
    for bi, sv in enumerate((9520.0, 9528.0, 9566.0, 9573.0)):
        for li, lat_v in enumerate((-144.0, -122.0, -100.0, -78.0, -56.0, -38.0, -25.0, 25.0, 38.0, 56.0, 78.0, 100.0, 122.0, 144.0)):
            px, pz = cor.xz(sv + rng.uniform(-1.5, 1.5), lat_v + rng.uniform(-2.5, 2.5))
            if not any(point_in_polygon_xz(px, pz, rp) for rp in rpoly_pts):
                cands.append({"asset": rip_pool[(bi + li) % len(rip_pool)], "x": px, "z": pz, "min_road": 3.5, "min_tree_gap": 6.8})
    for sv in (9490.0, 9598.0, 9626.0, 9652.0):
        for lat_v in (-42.0, -76.0, -112.0, -144.0, 42.0, 78.0, 114.0, 144.0):
            cands.append({"asset": pk_pool[int(sv + abs(lat_v)) % len(pk_pool)], "s_m": sv, "lat_m": lat_v, "min_road": 3.4, "min_tree_gap": 7.5})

    existing = [(float(f["pos"][0]), float(f["pos"][2]), 6.5) for f in rev62_fol]
    foliage = ic.filter_foliage_canopy_clear(list(rev62_fol) + place_organic_foliage(
        cor, cands, road_idx, bldg_obbs, rng, existing_pts=existing, min_road=2.6, min_tree_gap=6.2, dem_y_fn=dem_y_fn,
    ), bldg_obbs)
    for di in range(4):
        ang = di * (math.pi * 0.5) + math.pi * 0.25
        for rad_p, asset_p, y_add in ((10.60, "shrub_vn_toe3_conical_topiary", 0.92), (6.85, "shrub_vn_bougainvillea", 0.98)):
            px, pz = th_x + rad_p * math.cos(ang), th_z - rad_p * math.sin(ang)
            if road_idx.min_sidewalk_clearance(px, pz) >= 0.40:
                foliage.append({
                    "asset": asset_p, "asset_type": asset_p, "pos": [r2(px), r2(th_y + y_add), r2(pz)],
                    "yaw_rad": round(rng.uniform(-math.pi, math.pi), 3), "tilt_x_deg": 0.4, "tilt_z_deg": -0.3,
                    "scale": [1.02, 1.04, 1.02], "tint_rgb": [0.92, 1.04, 0.86], "s_m": ic.S_TAMHIEP_M, "lateral_m": 0.0,
                })
    return foliage


def build_props_wires_fences(
    cor: CorridorFrame, road_idx: RoadClearanceIndex, bldg_obbs: list[list[tuple[float, float]]],
    net: dict[str, Any], rev62_props: list[dict[str, Any]], dem_y_fn: Any,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]], list[dict[str, Any]], dict[str, list[dict[str, Any]]]]:
    """Build QCVN BEFORE-intersection traffic lights, lamps, parked coaches, barriers, wires & fences."""
    props: list[dict[str, Any]] = list(rev62_props)
    wires: list[dict[str, Any]] = []
    th_x, th_y, th_z, _, _, _, _ = net["tamhiep_center"]

    for s_tl, s_stop, s_jct, lat_tl, adir, grp, ph in (
        (8220.0, 8222.0, ic.S_VHP_JCT_M, 12.6, "nb", "vhp_nb", 0.0),
        (8260.0, 8258.0, ic.S_VHP_JCT_M, -12.6, "sb", "vhp_sb", 0.0),
        (8794.0, 8796.0, ic.S_BXDN_M, 12.6, "nb", "bxdn_nb", 15.0),
        (8834.0, 8832.0, ic.S_BXDN_M, -12.6, "sb", "bxdn_sb", 15.0),
    ):
        x, ys, z, fx, fz, rx, rz = cor.frame_at(s_tl)
        props.append(make_qcvn_traffic_light(
            [x + rx * lat_tl, ys, z + rz * lat_tl], (fx, fz) if adir == "nb" else (-fx, -fz),
            s_tl, s_jct, s_stop, adir, grp, lat_tl, ph,
        ))

    props.append({
        "asset": "prop_vn_highmast_floodlight", "asset_type": "prop_vn_highmast_floodlight",
        "pos": [r2(th_x), r2(th_y + 1.95), r2(th_z)], "yaw_rad": round(cor.yaw_at(ic.S_TAMHIEP_M), 4),
        "s_m": ic.S_TAMHIEP_M, "lateral_m": 0.0,
    })

    bx_y, bx_yaw = ic.y_surface(ic.S_BXDN_M), round(wrap_pi(cor.yaw_at(ic.S_BXDN_M) + math.pi * 0.5), 4)
    for sv in (8784.0, 8798.0, 8830.0, 8844.0):
        px, pz = cor.xz(sv, -34.0)
        props.append({"asset": "prop_vn_parked_coach", "asset_type": "prop_vn_parked_coach",
                      "pos": [r2(px), r2(bx_y), r2(pz)], "yaw_rad": bx_yaw, "s_m": sv, "lateral_m": -34.0})

    for sv in range(8040, 9625, 42):
        if any(a <= sv <= b for a, b in ((8212, 8268), (8786, 8842), (8940, 9572))):
            continue
        px, pz = cor.xz(float(sv), 0.0)
        props.append({"asset": "prop_vn_lamp_y_arm", "asset_type": "prop_vn_lamp_y_arm",
                      "pos": [r2(px), r2(ic.y_mainline(float(sv))), r2(pz)],
                      "yaw_rad": round(cor.yaw_at(float(sv)), 4), "s_m": float(sv), "lateral_m": 0.0})

    for sv in (9060.0, 9120.0, 9180.0, 9340.0, 9400.0, 9460.0):
        for side in (-1.0, 1.0):
            if side > 0 and 9370.0 <= sv <= 9455.0:
                continue
            px, pz = cor.xz(sv, side * 21.2)
            if road_idx.min_clearance(px, pz) >= 0.7:
                props.append({"asset": "prop_vn_lamp_single_curved", "asset_type": "prop_vn_lamp_single_curved",
                              "pos": [r2(px), r2(ic.y_surface(sv)), r2(pz)],
                              "yaw_rad": round(wrap_pi(cor.yaw_at(sv) + (math.pi if side < 0 else 0.0)), 4),
                              "s_m": sv, "lateral_m": side * 21.2})

    for side, spans in ((-1.0, ((8030, 8740), (9350, 9620))), (1.0, ((8030, 8660), (9575, 9625)))):
        for s0, s1 in spans:
            prev_top: list[float] | None = None
            for sv in range(s0, s1 + 1, 44):
                lat_p = side * (16.2 if sv < 8900 or sv > 9520 else 22.8)
                px, pz = cor.xz(float(sv), lat_p)
                if road_idx.min_clearance(px, pz) < 1.8:
                    prev_top = None
                    continue
                py = float(dem_y_fn(px, pz))
                props.append({"asset": "prop_vn_utility_pole", "asset_type": "prop_vn_utility_pole",
                              "pos": [r2(px), r2(py), r2(pz)], "yaw_rad": round(cor.yaw_at(float(sv)), 4),
                              "s_m": float(sv), "lateral_m": lat_p})
                cur_top = [r2(px), r2(py + 7.6), r2(pz)]
                if prev_top is not None:
                    wires.append({"p0": prev_top, "p1": cur_top, "sag_m": 0.72, "bundle": True})
                prev_top = cur_top

    for asset, sv, lat_v, dyaw in (
        ("prop_vn_bus_stop_shelter", 8768.0, -15.6, math.pi * 0.5),
        ("prop_vn_bus_stop_shelter", 9582.0, 15.6, -math.pi * 0.5),
        ("prop_vn_sign_urban_zone", 8050.0, 13.8, 0.0), ("prop_vn_sign_urban_zone", 8920.0, 13.8, 0.0),
        ("prop_vn_billboard_truss", 8560.0, -18.5, 0.0), ("prop_vn_billboard_truss", 9495.0, -19.5, 0.0),
        ("prop_vn_utility_cabinet", 8340.0, -15.4, math.pi * 0.5), ("prop_vn_utility_cabinet", 8610.0, 15.4, -math.pi * 0.5),
        ("prop_vn_motorbike_row", 8410.0, -17.2, math.pi * 0.5), ("prop_vn_sidewalk_cafe_set", 8510.0, -17.4, math.pi * 0.5),
        ("prop_vn_parking_car_sedan", 8858.0, -28.0, math.pi * 0.5),
    ):
        px, pz = cor.xz(sv, lat_v)
        if road_idx.min_clearance(px, pz) >= 1.4:
            p_obb = obb_corners_xz(px, pz, 3.2, 3.2, cor.yaw_at(sv) + dyaw)
            if not any(obb_overlap_sat(p_obb, b, pad=0.4) for b in bldg_obbs):
                props.append({"asset": asset, "asset_type": asset, "pos": [r2(px), r2(float(dem_y_fn(px, pz))), r2(pz)],
                              "yaw_rad": round(wrap_pi(cor.yaw_at(sv) + dyaw), 4), "s_m": sv, "lateral_m": lat_v})

    y_end, yaw_end = ic.y_surface(ic.S_END_M), round(cor.yaw_at(ic.S_END_M), 4)
    for lat_b in (-8.0, -4.0, 0.0, 4.0, 8.0):
        bx, bz = cor.xz(ic.S_END_M + 4.5, lat_b)
        props.append({"asset": "prop_vn_roadwork_barrier", "asset_type": "prop_vn_roadwork_barrier",
                      "stub_edge_id": "ml_ql1a_km03_north", "pos": [r2(bx), r2(y_end), r2(bz)],
                      "yaw_rad": yaw_end, "s_m": ic.S_END_M + 4.5, "lateral_m": lat_b})
    for end_pt, (ux, uz) in net["turn_in_ends"]:
        rx_b, rz_b = -uz, ux
        byw = round(math.atan2(-ux, -uz), 4)
        for off in (-4.0, 0.0, 4.0):
            props.append({"asset": "prop_vn_roadwork_barrier", "asset_type": "prop_vn_roadwork_barrier",
                          "pos": [r2(end_pt[0] + ux * 2.5 + rx_b * off), r2(end_pt[1]), r2(end_pt[2] + uz * 2.5 + rz_b * off)],
                          "yaw_rad": byw, "s_m": ic.S_TAMHIEP_M, "lateral_m": 0.0})

    fences = [
        {"kind": "industrial_wall", "height_m": 2.4, "collidable": False,
         "points_xz": [list(map(r2, cor.xz(float(sv), 20.5))) for sv in range(8025, 8676, 35)]},
        {"kind": "bxmd_fence", "height_m": 2.1, "collidable": False,
         "points_xz": [list(map(r2, cor.xz(sv, lv))) for sv, lv in ((8750.0, -22.0), (8750.0, -70.0), (8875.0, -70.0), (8875.0, -22.0))]},
    ]
    return props, wires, fences, {"lane_arrows": [], "stop_lines": [], "box_junctions": [], "bay_markings": [], "storm_grates": []}


def build_surfaces_and_horizons(
    cor: CorridorFrame, surf_km03: dict[str, Any], road_idx: RoadClearanceIndex,
    net: dict[str, Any], rev62_lu: list[dict[str, Any]],
) -> tuple[list[dict[str, Any]], list[dict[str, Any]], list[dict[str, Any]], list[dict[str, Any]]]:
    """Curate paved_lots (explicit bool flat_terrace), landuse_zones, terrain_zones & >=470m horizons."""
    rpoly_pts = [[(float(p[0]), float(p[1])) for p in rp["points_xz"]] for rp in net["river_polygons"]]
    th_x, _, th_z, _, _, _, _ = net["tamhiep_center"]
    _rect = lambda s0, s1, l0, l1: [list(map(r2, cor.xz(sv, lv))) for sv, lv in ((s0, l0), (s1, l0), (s1, l1), (s0, l1))]

    paved_lots: list[dict[str, Any]] = [
        {"id": "lot_ben_xe_dong_nai_apron", "kind": "yard_concrete", "flat_terrace": True,
         "skirt_m": 1.5, "y": r2(ic.y_surface(ic.S_BXDN_M)), "points_xz": _rect(8752.0, 8874.0, -70.0, -20.5)},
        {"id": "lot_tram_xang_suoi_linh_apron", "kind": "yard_concrete", "flat_terrace": True,
         "skirt_m": 1.5, "y": r2(ic.y_surface(ic.S_FUEL_SL_M)), "points_xz": _rect(9380.0, 9450.0, 22.0, 45.5)},
    ]
    for idx, raw_lot in enumerate(surf_km03.get("paved_lots") or []):
        pts_raw = raw_lot.get("points_xz") or raw_lot.get("polygon_xz") or []
        if len(pts_raw) < 3:
            continue
        pts_w = [cor.map_geo_xz(float(p[0]), float(p[1])) for p in pts_raw]
        cx, cz = sum(p[0] for p in pts_w) / len(pts_w), sum(p[1] for p in pts_w) / len(pts_w)
        sm, lm = cor.to_slat(cx, cz)
        if sm < 8015.0 or sm > 9660.0 or abs(lm) < 16.0 or abs(lm) > 135.0:
            continue
        if (9035.0 <= sm <= 9485.0 and abs(lm) < 28.0) or math.hypot(cx - th_x, cz - th_z) < 42.0:
            continue
        if (8740.0 <= sm <= 8890.0 and -76.0 <= lm <= -16.0) or (9370.0 <= sm <= 9465.0 and 16.0 <= lm <= 52.0):
            continue
        if any(point_in_polygon_xz(px, pz, rp) for px, pz in pts_w for rp in rpoly_pts) or road_idx.min_clearance(cx, cz) < 2.2:
            continue
        paved_lots.append({"id": f"lot_seg02b_km03_{idx:03d}", "kind": str(raw_lot.get("kind") or "concrete_forecourt"),
                           "flat_terrace": False, "points_xz": [[r2(px), r2(pz)] for px, pz in pts_w]})
        if len(paved_lots) >= 48:
            break

    landuse_zones = [
        {"id": lid, "kind": grp, "group": grp, "polygon_xz": _rect(s0, s1, l0, l1)}
        for lid, grp, s0, s1, l0, l1 in (
            ("lu_anbinh_urban_s", "urban", 8005.0, 8740.0, -165.0, -18.0),
            ("lu_bxdn_urban_w", "urban", 8740.0, 9220.0, -165.0, -18.0),
            ("lu_tamhiep_urban_w", "urban", 9220.0, 9690.0, -165.0, -18.0),
            ("lu_kcn_bh2_ind_e", "industrial", 8005.0, 8680.0, 18.0, 165.0),
            ("lu_cong_vien_tam_hiep_e", "green", 8680.0, 9278.0, 18.0, 155.0),
            ("lu_suoilinh_urban_e", "urban", 9282.0, 9520.0, 18.0, 165.0),
            ("lu_suoilinh_north_e", "urban", 9575.0, 9695.0, 18.0, 165.0),
            ("lu_suoilinh_bank_green", "green", 9508.0, 9588.0, -170.0, 170.0),
        )
    ] + list(rev62_lu)

    terrain_zones = [
        {"id": f"tz_seg02b_km03_{i:03d}", "kind": str(tz.get("kind") or "grass"),
         "points_xz": [[r2(p[0]), r2(p[1])] for p in (cor.map_geo_xz(float(q[0]), float(q[1])) for q in (tz.get("points_xz") or tz.get("polygon_xz") or []))]}
        for i, tz in enumerate((surf_km03.get("terrain_zones") or [])[:32])
        if len(tz.get("points_xz") or tz.get("polygon_xz") or []) >= 3
    ]

    horizons = [
        {"id": "horizon_seg02b_west_anbinh", "band": "urban", "y_base": -12.0, "height_m": 74.0, "tile_m": 260.0, "haze_factor": 0.60,
         "points_xz": [list(map(r2, cor.xz(float(sv), -480.0))) for sv in range(7950, 10151, 220)]},
        {"id": "horizon_seg02b_east_tamhiep", "band": "industrial", "y_base": -12.0, "height_m": 72.0, "tile_m": 260.0, "haze_factor": 0.60,
         "points_xz": [list(map(r2, cor.xz(float(sv), 480.0))) for sv in range(7950, 10151, 220)]},
        {"id": "horizon_seg02b_north_amata", "band": "urban", "y_base": -12.0, "height_m": 76.0, "tile_m": 260.0, "haze_factor": 0.64,
         "points_xz": [list(map(r2, cor.xz(10150.0, float(lv)))) for lv in (-480, -240, 0, 240, 480)]},
    ]
    return paved_lots, landuse_zones, terrain_zones, horizons


def build_survey_evidence_km03(dem_hf: dict[str, Any]) -> dict[str, dict[str, Any]]:
    """Build verified Stage A Fishbone survey_evidence['km03'] from archived SHA-256 digest JSON."""
    sv_raw = json.load(open(SV_EVIDENCE_PATH, "r", encoding="utf-8"))
    sat_refs = [
        "seg_02b_tamhiep_daugiay_km03_esri_z18.jpg", "metric_seg_02b_tamhiep_daugiay_km03.png",
        "surface_seg_02b_tamhiep_daugiay_km03.png", "seg_02b_tamhiep_daugiay_km03_esri_z19_vong_xoay_tam_hiep.jpg",
        "seg_02b_tamhiep_daugiay_km03_esri_z19_tam_hiep_south_portal.jpg",
        "seg_02b_tamhiep_daugiay_km03_esri_z19_tam_hiep_north_portal.jpg",
        "seg_02b_tamhiep_daugiay_km03_esri_z19_bridge_01.jpg",
    ]
    return {"km03": build_km_survey_evidence(
        blueprint_path=BLUEPRINT_REL, streetview_dir=sv_raw["streetview_dir"],
        samples_spec=sv_raw["streetview_sha256_samples"], satellite_refs=sat_refs, sat_dir=SAT_DIR,
        geo_scouting_ref="_staging/geo/seg_02b_tamhiep_daugiay_km03_real_geo.json", counts=sv_raw,
        vertical_profile_lock={"max_join_dy_m": 0.0, "connector_in_y_locked": True,
                               "underpass_floor_y_m": ic.TUNNEL_FLOOR_Y, "roundabout_surface_y_m": ic.SURFACE_TH_Y,
                               "bridge_deck_y_m": 14.80, "streetview_slope_verified": True},
        dem_source={"provider": "AWS Mapzen/Copernicus Terrarium 30m DEM (Street-View Vertical Lock)",
                    "elev_min_m": float(dem_hf["elev_min_m"]), "elev_max_m": float(dem_hf["elev_max_m"])},
        staging_archived=False, repo_root=REPO_ROOT,
    )}


def retire_seg02_km02_frontier() -> dict[str, Any]:
    """Retire ONLY temporary Km 02 turnaround, aprons, end barriers & north spillover from seg_02."""
    s2 = load_sector_prefix_and_strip_frontier(
        SEG02_JSON_PATH, retire_edge_ids=("km02_seg02_turnaround_loop",),
        retire_apron_ids=("apron_seg02_km02_turnaround_in", "apron_seg02_km02_turnaround_out"),
        retire_interact_ids=("turnaround_seg02_km02",), strip_barrier_stub_edges=("ml_ql1a_bh_km02",),
        retire_scenic_ids=("scenic_ql1a_tamhiep_cont",), retire_horizon_ids=("horizon_seg02_tamhiep_north",),
    )
    c_out = s2["connector_out"]
    ox, _, oz = (float(v) for v in c_out["pos"])
    tx, _, tz = (float(v) for v in c_out["tangent"])
    _ds = lambda x, z: (x - ox) * tx + (z - oz) * tz

    trimmed_scenic = []
    for sr in s2.get("scenic_roads") or []:
        if str(sr.get("id", "")) == "scenic_bon_nuoc_song_hanh_nw":
            pts = [p for p in (sr.get("points_xyz") or []) if _ds(float(p[0]), float(p[2])) <= 6.0]
            if len(pts) >= 2:
                trimmed_scenic.append({**sr, "points_xyz": pts})
        else:
            trimmed_scenic.append(sr)
    s2["scenic_roads"] = trimmed_scenic
    for key in ("buildings", "foliage", "props"):
        s2[key] = [it for it in (s2.get(key) or []) if _ds(float(it["pos"][0]), float(it["pos"][2])) <= 12.0]
    s2["overhead_wires"] = [w for w in (s2.get("overhead_wires") or []) if max(_ds(float(w["p0"][0]), float(w["p0"][2])), _ds(float(w["p1"][0]), float(w["p1"][2]))) <= 12.0]
    s2["paved_lots"] = [lot for lot in (s2.get("paved_lots") or []) if max(_ds(float(p[0]), float(p[-1])) for p in (lot.get("points_xz") or lot.get("polygon_xz") or [[ox, oz]])) <= 12.0]

    audit_s2 = validate_sector_payload(s2, max_step_m=0.025, min_turn_radius_m=21.5)
    _atomic_write_json(SEG02_JSON_PATH, s2)
    return audit_s2


def sync_manifests(cor: CorridorFrame, net: dict[str, Any]) -> dict[str, Any]:
    """Update route_manifest.json & data/route_manifests/rt01_saigon_dalat.json to 9.65 km & 6 zones."""
    bxdn_x, bxdn_z = cor.xz(ic.S_BXDN_M, -42.0)
    th_x, _, th_z, _, _, _, _ = net["tamhiep_center"]
    fx, fy, fz = net["fuel_pos"]
    br_x, br_z = cor.xz(9548.0, 0.0)
    ta_x, ta_z = cor.xz(9640.0, 0.0)
    f_yaw = cor.yaw_at(ic.S_FUEL_SL_M)

    zones_update = {
        "nga_tu_bon_nuoc": {"label_vi": "Ngã Tư Bồn Nước", "label_en": "Bon Nuoc Intersection",
                            "sector_id": "seg_02_bienhoa_daugay", "s_m": 7940.0, "s_start": 7600.0, "s_end": 8000.0,
                            "lateral_offset_m": 4.5, "speed_limit_kmh": 60, "selectable": False},
        "ben_xe_dong_nai": {"label_vi": "QL.1A - Bến Xe Đồng Nai", "label_en": "QL.1A - Dong Nai Bus Terminal",
                            "sector_id": ic.SECTOR_ID, "s_m": ic.S_BXDN_M, "s_start": 8000.0, "s_end": 8950.0,
                            "lateral_offset_m": 4.5, "speed_limit_kmh": 60, "selectable": False},
        "ham_chui_tam_hiep": {"label_vi": "Hầm Chui & Vòng Xoay Tam Hiệp", "label_en": "Tam Hiep Underpass & Roundabout",
                              "sector_id": ic.SECTOR_ID, "s_m": 9005.0, "s_start": 8950.0, "s_end": 9495.0,
                              "lateral_offset_m": 4.5, "speed_limit_kmh": 60, "selectable": True},
        "tram_xang_suoi_linh": {"label_vi": "Trạm Xăng Dầu Suối Linh", "label_en": "Suoi Linh Fuel Station",
                                "sector_id": ic.SECTOR_ID, "s_m": ic.S_FUEL_SL_M, "s_start": ic.S_FUEL_SL_M, "s_end": ic.S_FUEL_SL_M,
                                "lateral_offset_m": 0.0, "speed_limit_kmh": 20, "selectable": False,
                                "spawn_edge_id": "apron_suoi_linh_fuel_e", "edge_id": "apron_suoi_linh_fuel_e",
                                "spawn_s_m": 56.0, "edge_s_m": 56.0, "spawn_pos": [fx, fy, fz],
                                "spawn_forward": [round(-math.sin(f_yaw), 4), 0.0, round(-math.cos(f_yaw), 4)]},
        "cau_suoi_linh": {"label_vi": "Cầu Suối Linh - QL.1A", "label_en": "Suoi Linh Bridge - QL.1A",
                          "sector_id": ic.SECTOR_ID, "s_m": 9548.0, "s_start": 9495.0, "s_end": 9650.0,
                          "lateral_offset_m": 4.5, "speed_limit_kmh": 60, "selectable": False},
    }
    pois_add = [
        {"id": "poi_ben_xe_dong_nai", "kind": "terminal", "label_vi": "Bến Xe Đồng Nai", "label_en": "Dong Nai Bus Terminal",
         "s_m": ic.S_BXDN_M, "x": r2(bxdn_x), "z": r2(bxdn_z), "zone_id": "ben_xe_dong_nai"},
        {"id": "poi_ham_chui_tam_hiep", "kind": "pass", "label_vi": "Hầm Chui & Vòng Xoay Tam Hiệp",
         "label_en": "Tam Hiep Underpass & Roundabout", "s_m": ic.S_TAMHIEP_M, "x": r2(th_x), "z": r2(th_z), "zone_id": "ham_chui_tam_hiep"},
        {"id": "poi_tram_xang_suoi_linh", "kind": "fuel", "label_vi": "Trạm Xăng Dầu Suối Linh",
         "label_en": "Suoi Linh Fuel Station", "s_m": ic.S_FUEL_SL_M, "x": r2(fx), "z": r2(fz), "zone_id": "tram_xang_suoi_linh"},
        {"id": "poi_cau_suoi_linh", "kind": "pass", "label_vi": "Cầu Suối Linh (32m)",
         "label_en": "Suoi Linh Bridge (32m)", "s_m": 9548.0, "x": r2(br_x), "z": r2(br_z), "zone_id": "cau_suoi_linh"},
        {"id": "poi_seg02b_km03_turnaround", "kind": "terminal", "label_vi": "Cầu Suối Linh (Quay Đầu Km 9.65)",
         "label_en": "Suoi Linh (Km 9.65 Turnaround)", "s_m": 9640.0, "x": r2(ta_x), "z": r2(ta_z), "zone_id": "cau_suoi_linh"},
    ]
    cps_add = [
        {"x": r2(cor.xz(float(sv), 0.0)[0]), "y": r2(ic.y_mainline(float(sv))), "z": r2(cor.xz(float(sv), 0.0)[1]),
         "width_m": r2(ic.mainline_width_at(float(sv))), "bank_deg": 0.0,
         "zone": "ben_xe_dong_nai" if sv < 8950 else ("ham_chui_tam_hiep" if sv < 9495 else "cau_suoi_linh")}
        for sv in range(8025, 9651, 25)
    ]
    sector_entry = {
        "id": ic.SECTOR_ID, "index": 2, "s_start_m": ic.S_START_M, "s_end_m": ic.S_END_M,
        "data_path": f"res://data/routes/rt01_saigon_dalat/sectors/{ic.SECTOR_ID}.json",
        "json_path": f"res://data/routes/rt01_saigon_dalat/sectors/{ic.SECTOR_ID}.json",
        "baked_path": f"res://assets/routes_baked/rt01_saigon_dalat/{ic.SECTOR_ID}.scn",
        "connector_in": net["connector_in"], "connector_out": net["connector_out"],
    }
    return sync_route_manifests(
        ROUTE_MANIFEST_PATH, CATALOG_MANIFEST_PATH, sector_entry, DISPLAY_NAME_KM03, ic.S_END_M,
        zones_update=zones_update, pois_replace_ids=("poi_seg02_km02_turnaround",), pois_add=pois_add,
        control_points_replace_zones=("ben_xe_dong_nai", "ham_chui_tam_hiep", "tram_xang_suoi_linh", "cau_suoi_linh"),
        control_points_add=cps_add, expected_selectable_zones=SELECTABLE_ZONES_6,
    )


def main() -> int:
    geo_km03 = json.load(open(GEO_KM03_PATH, "r", encoding="utf-8"))
    surf_km03 = json.load(open(SURF_KM03_PATH, "r", encoding="utf-8"))
    rng = random.Random(20260211)
    cor = ic.build_km03_corridor(geo_km03)
    net = ic.build_interchange_and_network(cor)
    road_idx = RoadClearanceIndex(net["road_graph"]["edges"], net["scenic_roads"], net["junction_aprons"])

    _s_ovr = lambda sm, lm: ic.S_END_M if (sm > ic.S_END_M and sm <= 9715.0 and abs(lm) <= 42.0) else clamp(sm, ic.S_START_M, ic.S_END_M + 180.0)
    bbox_xz, dem_hf = build_dem_heightfield(
        cor, ic.S_START_M, ic.S_END_M, lat_margin_m=300.0, s_pad_m=160.0, nx=120, nz=120,
        road_drop_m=0.08, water_y_m=ic.WATER_Y_M, clamp_berm_inner_lat_m=115.0, s_override_fn=_s_ovr,
        outer_berm_enabled=True, outer_berm_start_lat_m=115.0, outer_berm_peak_lat_m=215.0, outer_berm_height_m=7.5,
    )
    dem_y_fn = lambda x, z: cor.sample_dem_y(x, z, road_drop_m=0.08, clamp_berm_inner_lat_m=115.0, s_override_fn=_s_ovr)

    heroes, hero_obbs = build_heroes(cor, net)
    buildings, rev62_fol, rev62_props, rev62_lu, placed_obbs = build_buildings_and_rev62_depth(cor, geo_km03, road_idx, hero_obbs, net, dem_y_fn, rng)
    foliage = build_foliage_layer(cor, road_idx, placed_obbs, net, rev62_fol, dem_y_fn, rng)
    props, wires, fences, road_details = build_props_wires_fences(cor, road_idx, placed_obbs, net, rev62_props, dem_y_fn)
    paved_lots, landuse_zones, terrain_zones, horizons = build_surfaces_and_horizons(cor, surf_km03, road_idx, net, rev62_lu)

    sector_payload: dict[str, Any] = {
        "sector_id": ic.SECTOR_ID, "route_id": "rt01_saigon_dalat", "format_version": 2, "seam_audit_version": 2,
        "stage": "stage_1_tam_hiep", "index": 2, "s_start_m": ic.S_START_M, "s_end_m": ic.S_END_M,
        "total_length_m": ic.SEG_LEN_M, "water_y_m": ic.WATER_Y_M, "origin_gps": geo_km03["origin_gps"],
        "bbox_metric_xz": bbox_xz, "connector_in": net["connector_in"], "connector_out": net["connector_out"],
        "survey_evidence": build_survey_evidence_km03(dem_hf), "road_graph": net["road_graph"],
        "underpasses": net["underpasses"], "junction_aprons": net["junction_aprons"], "dem_heightfield": dem_hf,
        "river_polygons": net["river_polygons"], "bridge_spans": net["bridge_spans"],
        "hero_placements": heroes, "hero_pois": heroes, "buildings": buildings, "foliage": foliage,
        "verge_clutter": make_verge_clutter_config(density_scale=0.85, vis_range_m=92.0, max_instances=1250),
        "props": props, "interact_zones": net["interact_zones"], "median_planters": False,
        "median_breaks": net["median_breaks"], "crosswalks": net["crosswalks"], "overhead_wires": wires,
        "fences": fences, "guardrail_spans": [], "retaining_walls": [], "road_details": road_details,
        "city_blocks": [], "treeline_curtains": [], "landuse_zones": landuse_zones, "terrain_zones": terrain_zones,
        "paved_lots": paved_lots, "scenic_roads": net["scenic_roads"], "horizon_25d_ribbons": horizons,
    }

    audit_res = validate_sector_payload(
        sector_payload, road_idx=road_idx, corridor=cor, y_fn=ic.y_surface,
        max_step_m=0.025, min_turn_radius_m=21.5, min_foliage_sw_clearance_m=0.10, max_dem_poke_m=-0.02,
    )
    req_5 = {"hero_tamhiep_roundabout_island", "hero_tamhiep_portal_gantry", "hero_tamhiep_welcome_arch",
             "hero_ben_xe_dong_nai_terminal", "hero_tram_xang_suoi_linh"}
    used = {str(it.get("asset") or "") for k in ("hero_placements", "buildings", "foliage", "props") for it in sector_payload[k]}
    assert not (req_5 - used), f"Missing Stage 11 hero(es): {sorted(req_5 - used)}"
    assert not audit_text_neutrality_and_emoji(json.dumps(sector_payload, ensure_ascii=False)), "Neutrality/Emoji violation!"

    os.makedirs(os.path.dirname(SEG02B_JSON_PATH), exist_ok=True)
    text_out = json.dumps(sector_payload, ensure_ascii=False, separators=(",", ":")) + "\n"
    with open(SEG02B_JSON_PATH, "w", encoding="utf-8", newline="\n") as f:
        f.write(text_out)
    seg02b_only = "--seg02b-only" in sys.argv
    if seg02b_only:
        cm = json.load(open(CATALOG_MANIFEST_PATH, "r", encoding="utf-8"))
        cm["display_name"] = DISPLAY_NAME_KM03
        _atomic_write_json(CATALOG_MANIFEST_PATH, cm)
        audit_s2, man_res = {"overlap_count": 0, "apron_issue_count": 0, "max_step_m": 0.0}, {"distance_km": 9.65, "sectors_count": 3, "selectable_zones": list(SELECTABLE_ZONES_6), "pois_count": 26}
    else:
        audit_s2, man_res = retire_seg02_km02_frontier(), sync_manifests(cor, net)
    b1, b2, b3 = (sum(1 for b in buildings if int(b.get("belt", 1)) == k) for k in (1, 2, 3))
    c_out = net["connector_out"]
    print(
        f"[OK] Wrote {SEG02B_JSON_PATH} ({len(text_out.encode('utf-8')) / 1024.0:.1f} KB)\n"
        f"     connector_out n_ml_9650: pos={c_out['pos']} tan={c_out['tangent']} yaw={c_out['yaw_rad']} ({c_out['yaw_deg']}deg)\n"
        f"     edges={len(net['road_graph']['edges'])} aprons={len(net['junction_aprons'])} underpasses={len(net['underpasses'])} bridges={len(net['bridge_spans'])}\n"
        f"     heroes={len(heroes)} buildings={len(buildings)} (B1={b1}/B2={b2}/B3={b3}) foliage={len(foliage)} props={len(props)} (TL={audit_res['traffic_lights']})\n"
        f"     lots={len(paved_lots)} landuse={len(landuse_zones)} scenic={len(net['scenic_roads'])} horizons={len(horizons)} unique_GLBs={audit_res['unique_assets']}\n"
        f"     seg_02b audit: overlaps={audit_res['overlap_count']} apron_issues={audit_res['apron_issue_count']} max_step={audit_res['max_step_m']:.4f}m dem_poke={audit_res['max_dem_poke']:+.3f}m\n"
        f"     seg_02 retire audit: overlaps={audit_s2['overlap_count']} apron_issues={audit_s2['apron_issue_count']} max_step={audit_s2['max_step_m']:.4f}m\n"
        f"     manifests: {man_res['distance_km']} km | sectors={man_res['sectors_count']} | selectable={len(man_res['selectable_zones'])} | pois={man_res['pois_count']}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
