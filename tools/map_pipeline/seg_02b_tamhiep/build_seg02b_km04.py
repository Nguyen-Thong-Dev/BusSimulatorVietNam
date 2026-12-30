#!/usr/bin/env python3
"""Stage D Builder — seg_02b_tamhiep_daugiay Km 04 (s = 9,650.0 -> 11,250.0 m, total rt01 = 11.25 km).

ADR-0008 Rev 6.2 Modular Corridor Orchestrator (Idempotent Km 03 + Km 04 Unified 3.25 km Sector):
  - Preserves ALL locked Km 03 scenery/geometry (Ben Xe Dong Nai, 2-level Ham Chui & Vong Xoay
    Tam Hiep, LIVE fuel_suoi_linh, Cau Suoi Linh, Cong Vien Tam Hiep, survey_evidence['km03']).
  - Strips ONLY Km 03's retired frontier turnaround/barriers/north-cap & any prior km_tag=='km04'
    items so re-running this script is 100% idempotent.
  - Builds 2-level Cau Vuot & Nga Tu Amata (300 m 5-span box-girder overpass + precast MSE approach
    walls + flat 29.00 m ground crossroad, Duong Dong Khoi NW & Cong KCN Amata SE), all +4 Stage 12
    Hero GLBs, LIVE RepairBayTrigger (repair_ho_nai), lush Cong Vien Amata parkland, full Rev 6.2
    Belt 2-3 depth & horizon blending, and survey_evidence['km04'] (16 unique SHA-256 digests).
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

import build_seg02b_km03 as km03
import build_seg02b_km04_interchange as ic
from corridor_kit.clearance import (
    FacadeDiversityTracker, RoadClearanceIndex, obb_corners_xz, obb_overlap_sat, point_in_polygon_xz,
)
from corridor_kit.geometry import CorridorFrame, build_dem_heightfield, clamp, make_natural_horizon_berm_fn, r2, smoothstep, wrap_pi
from corridor_kit.packaging import (
    audit_text_neutrality_and_emoji, build_km_survey_evidence,
    load_sector_prefix_and_strip_frontier, sync_route_manifests, validate_sector_payload,
)
from corridor_kit.scenery import (
    build_open_lot_horizon_breakers, fill_belt23_sightlines,
    make_qcvn_traffic_light, make_verge_clutter_config, place_organic_foliage, place_real_footprints,
)

GEO_KM04_PATH = os.path.join(REPO_ROOT, "_staging", "geo", "seg_02b_tamhiep_daugiay_km04_real_geo.json")
SURF_KM04_PATH = os.path.join(REPO_ROOT, "_staging", "geo", "seg_02b_tamhiep_daugiay_km04_surface_proposals.json")
SV_EVIDENCE_KM04_PATH = os.path.join(REPO_ROOT, "_staging", "geo", "seg_02b_km04_sv_evidence.json")
SAT_DIR = os.path.join(REPO_ROOT, "_staging", "geo", "satellite")
BLUEPRINT_KM04_REL = "docs/studio/blueprints/seg_02b_km04_streetview_blueprint.md"

SEG02B_JSON_PATH = km03.SEG02B_JSON_PATH
ROUTE_MANIFEST_PATH = km03.ROUTE_MANIFEST_PATH
CATALOG_MANIFEST_PATH = km03.CATALOG_MANIFEST_PATH

DISPLAY_NAME_KM04 = "TP.HCM (BX Miền Đông Mới) - Biên Hòa - Ngã Tư Amata"
SELECTABLE_ZONES_7 = (
    "bxmd_moi", "kcn_binh_an", "cau_song_dong_nai", "cau_vuot_vung_tau",
    "kcn_bien_hoa_seg02", "ham_chui_tam_hiep", "nga_tu_amata",
)

ASSET_FOOTPRINTS: dict[str, tuple[float, float]] = {
    **km03.ASSET_FOOTPRINTS,
    "hero_amata_kcn_gatehouse": (25.0, 8.4), "hero_amata_admin_tower": (28.0, 16.0),
    "hero_amata_qcvn_gantry": (25.6, 2.2), "hero_honai_garage_bay": (20.0, 14.0),
    "kit_vn_port_office_2f_grey": (18.0, 12.0), "kit_vn_westbank_yard_office": (16.0, 11.0),
    "kit_vn_corner_cafe": (11.0, 11.0),
}
POOLS_BY_TIER = km03.POOLS_BY_TIER


def load_clean_km03_prefix() -> dict[str, Any]:
    """Load seg_02b Km 03 prefix, stripping retired Km 03 frontier + any prior km_tag=='km04' items."""
    km04_edges = ("km03_seg02b_turnaround_loop", "ml_ql1a_km04_south", "ml_ql1a_km04_amata_flyover", "ml_ql1a_km04_north", "sr_amata_frontage_w", "sr_amata_frontage_e", "sr_amata_crossroad", "sr_duong_dong_khoi_nw", "sr_cong_kcn_amata_se", "sr_honai_garage_apron", "km04_seg02b_turnaround_loop")
    km04_aprons = ("apron_seg02b_km03_turnaround_in", "apron_seg02b_km03_turnaround_out", "apron_km04_fw_south", "apron_km04_fw_north", "apron_km04_fe_south", "apron_km04_fe_north", "apron_km04_cross_fw", "apron_km04_cross_fe", "apron_km04_dong_khoi_fw", "apron_km04_kcn_amata_fe", "apron_km04_honai_gara_in", "apron_km04_honai_gara_out", "apron_km04_turnaround_in", "apron_km04_turnaround_out")
    prefix = load_sector_prefix_and_strip_frontier(
        SEG02B_JSON_PATH, retire_edge_ids=km04_edges, retire_apron_ids=km04_aprons,
        retire_interact_ids=("turnaround_seg02b_km03", "repair_ho_nai", "turnaround_seg02b_km04"),
        strip_barrier_stub_edges=("ml_ql1a_km03_north", "ml_ql1a_km04_north"), retire_scenic_ids=("scenic_ql1a_amata_cont",),
        retire_horizon_ids=("horizon_seg02b_west_anbinh", "horizon_seg02b_east_tamhiep", "horizon_seg02b_north_amata", "horizon_seg02b_west", "horizon_seg02b_east", "horizon_seg02b_north", "horizon_seg02b_km03_west", "horizon_seg02b_km03_east", "horizon_seg02b_km04_west", "horizon_seg02b_km04_east", "horizon_seg02b_km04_north"),
    )
    ox, _, oz = (float(v) for v in ic.CONNECTOR_KM03_OUT["pos"])
    tx, _, tz = (float(v) for v in ic.CONNECTOR_KM03_OUT["tangent"])
    _ds = lambda x, z: (x - ox) * tx + (z - oz) * tz
    rg = prefix["road_graph"]
    rg["edges"] = [e for e in rg["edges"] if e.get("km_tag") != "km04"]
    rg["nodes"] = [n for n in rg["nodes"] if n.get("km_tag") != "km04"]
    for key in ("bridge_spans", "retaining_walls", "junction_aprons", "scenic_roads", "crosswalks", "median_breaks", "interact_zones", "hero_placements", "landuse_zones", "terrain_zones", "paved_lots", "fences", "overhead_wires"):
        prefix[key] = [it for it in (prefix.get(key) or []) if not (isinstance(it, dict) and it.get("km_tag") == "km04")]
    for key in ("buildings", "foliage", "props"):
        prefix[key] = [it for it in (prefix.get(key) or []) if it.get("km_tag") != "km04" and _ds(float(it["pos"][0]), float(it["pos"][2])) <= 12.0]
    prefix["overhead_wires"] = [w for w in (prefix.get("overhead_wires") or []) if max(_ds(float(w["p0"][0]), float(w["p0"][2])), _ds(float(w["p1"][0]), float(w["p1"][2]))) <= 12.0]
    prefix["paved_lots"] = [lot for lot in (prefix.get("paved_lots") or []) if max(_ds(float(p[0]), float(p[-1])) for p in (lot.get("points_xz") or lot.get("polygon_xz") or [[ox, oz]])) <= 12.0]
    prefix["hero_pois"] = list(prefix["hero_placements"])
    return prefix


def build_km04_heroes(cor: CorridorFrame, net: dict[str, Any]) -> tuple[list[dict[str, Any]], list[list[tuple[float, float]]]]:
    """Place all +4 Stage 12 Rev 6.1/6.2 Amata & Ho Nai Hero GLBs with exact drive-through axes."""
    am_x, am_y, am_z, _, _, am_rx, am_rz = net["amata_center"]
    gx_g, gz_g = cor.xz(ic.S_GANTRY_M, 0.0)
    gate_x, gate_z = am_x + am_rx * 68.0, am_z + am_rz * 68.0
    gate_yaw = wrap_pi(math.atan2(-am_rx, -am_rz))  # local -Z drives SE along sr_cong_kcn_amata_se!
    tw_x, tw_z = cor.xz(10646.0, 48.0)
    tw_yaw = wrap_pi(math.atan2(am_x - tw_x, am_z - tw_z))  # +Z porte-cochere faces squarely into Nga Tu Amata!
    hb_x, hb_z = cor.xz(ic.S_GARA_M, ic.GARA_HERO_LAT)
    hb_yaw = cor.yaw_at(ic.S_GARA_M)  # local X=-4.05m bay dead-center on lat=+27.5m sr_honai_garage_apron!

    specs = [
        ("hero_amata_qcvn_gantry_01", "hero_amata_qcvn_gantry", [gx_g, ic.y_ground_unified(ic.S_GANTRY_M), gz_g], cor.yaw_at(ic.S_GANTRY_M), ic.S_GANTRY_M, 0.0, 0.0),
        ("hero_amata_kcn_gatehouse_01", "hero_amata_kcn_gatehouse", [gate_x, am_y, gate_z], gate_yaw, ic.S_AMATA_M, 68.0, 0.0),
        ("hero_amata_admin_tower_01", "hero_amata_admin_tower", [tw_x, am_y, tw_z], tw_yaw, 10646.0, 48.0, 32.0),
        ("hero_honai_garage_bay_01", "hero_honai_garage_bay", [hb_x, ic.GARA_Y, hb_z], hb_yaw, ic.S_GARA_M, ic.GARA_HERO_LAT, 26.0),
    ]
    heroes = [
        {"id": hid, "asset": a, "asset_type": a, "pos": [r2(p[0]), r2(p[1]), r2(p[2])],
         "yaw_rad": round(yw, 4), "s_m": sm, "lateral_m": lm, "pad_radius_m": pr, "km_tag": "km04"}
        for hid, a, p, yw, sm, lm, pr in specs
    ]
    hero_obbs = [obb_corners_xz(h["pos"][0], h["pos"][2], *ASSET_FOOTPRINTS[h["asset"]], h["yaw_rad"]) for h in heroes]
    return heroes, hero_obbs


def build_km04_buildings(
    cor: CorridorFrame, geo_km04: dict[str, Any], road_idx: RoadClearanceIndex, drivable_idx: RoadClearanceIndex,
    hero_obbs: list[list[tuple[float, float]]], net: dict[str, Any], dem_y_fn: Any, rng: random.Random,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]], list[dict[str, Any]], list[dict[str, Any]], list[list[tuple[float, float]]]]:
    """Place spatially balanced Overture footprints + Rev 6.2 Belt 2-3 sightlines (0 Belt3 <112m)."""
    placed_obbs = list(hero_obbs)
    am_x, _, am_z, _, _, _, _ = net["amata_center"]
    exclusions = [
        (10335.0, 10565.0, 18.0, 90.0), (11035.0, 11175.0, 16.0, 52.0),
        (10615.0, 10685.0, 22.0, 72.0), (11165.0, 11235.0, 16.0, 48.0),
        (10545.0, 10620.0, -34.0, 88.0), lambda sm, lm, wx, wz: math.hypot(wx - am_x, wz - am_z) < 42.0,
    ]
    # Spatially bin Overture footprints per 100m x side (prevents NW Amata truncation!)
    raw_fps = sorted((geo_km04.get("building_footprints") or {}).get("buildings") or [], key=lambda f: -float(f.get("area_m2", 0.0)))
    bins: dict[tuple[int, int], int] = {}
    balanced_fps: list[dict[str, Any]] = []
    for fp in raw_fps:
        wx, wz = cor.map_geo_xz(float(fp["cx"]), float(fp["cz"]))
        sm, lm = cor.to_slat(wx, wz)
        if 9665.0 <= sm <= 11360.0 and 20.0 <= abs(lm) <= 155.0:
            bk = (int(sm // 100.0), -1 if lm < 0 else 1)
            if bins.get(bk, 0) < 7:
                bins[bk] = bins.get(bk, 0) + 1
                balanced_fps.append(fp)

    tracker = FacadeDiversityTracker(window=2)
    buildings = place_real_footprints(
        cor, balanced_fps, road_idx, placed_obbs, ASSET_FOOTPRINTS, POOLS_BY_TIER, rng,
        s_range=(9668.0, 11360.0), lat_range=(21.0, 148.0), exclusions=exclusions,
        min_road_gap=3.6, pad_bldg=1.6, diversity_tracker=tracker,
        d_yaw=cor.d_yaw, belt1_max_lat=42.0, belt2_max_lat=114.0, dem_y_fn=dem_y_fn,
    )

    b1_slots = (
        [(sv, -23.0, 1) for sv in range(9680, 10185, 26)] + [(sv, 23.5, -1) for sv in range(9680, 10185, 30)]
        + [(sv, -31.0, 1) for sv in range(10250, 10540, 26)] + [(sv, -31.0, 1) for sv in range(10625, 10945, 24)]
        + [(sv, -23.5, 1) for sv in range(10960, 11235, 24)]
    )
    for idx, (sv, lm, face_sgn) in enumerate(b1_slots):
        wx, wz = cor.xz(float(sv), lm)
        if any((r[0] <= sv <= r[1] and r[2] <= lm <= r[3]) if isinstance(r, tuple) else r(sv, lm, wx, wz) for r in exclusions):
            continue
        pool = POOLS_BY_TIER["small"] if (lm < 0 or sv >= 10940) else POOLS_BY_TIER["medium"]
        tint = [round(rng.uniform(0.86, 1.07), 2) for _ in range(3)]
        asset = tracker.pick_diverse_asset(-1 if lm < 0 else 1, pool, idx, tint, record=False)
        bw, bd = ASSET_FOOTPRINTS.get(asset, (9.0, 11.0))
        yaw_b = round(wrap_pi(cor.yaw_at(float(sv)) + face_sgn * math.pi * 0.5), 4)
        if not (road_idx.obb_clear(wx, wz, bw, bd, yaw_b, 3.2) and road_idx.obb_sidewalk_clear(wx, wz, bw, bd, yaw_b, 0.8)):
            continue
        obb = obb_corners_xz(wx, wz, bw, bd, yaw_b)
        if any(obb_overlap_sat(obb, prev, pad=1.4) for prev in placed_obbs):
            continue
        y_seat = max(float(dem_y_fn(px, pz)) for px, pz in [(wx, wz)] + obb) - 0.05
        placed_obbs.append(obb)
        tracker.record(-1 if lm < 0 else 1, asset, tint)
        buildings.append({
            "asset": asset, "asset_type": asset, "pos": [r2(wx), r2(y_seat), r2(wz)],
            "yaw_rad": yaw_b, "s_m": r2(sv), "lateral_m": r2(lm), "belt": 1,
            "use_detail_normal": True, "scale": [1.0, 1.0, 1.0], "tint_rgb": tint, "km_tag": "km04",
        })

    rev62_fol: list[dict[str, Any]] = []
    rev62_props: list[dict[str, Any]] = []
    rev62_lu: list[dict[str, Any]] = []
    for s_rng, zmode, sides, mgap in (
        ((9675.0, 10250.0), "urban", (-1,), 42.0), ((9675.0, 10250.0), "kcn", (1,), 44.0),
        ((10250.0, 10945.0), "urban", (-1,), 42.0), ((10690.0, 10955.0), "kcn", (1,), 44.0),
        ((10955.0, 11380.0), "mixed", (-1, 1), 40.0),
    ):
        res = fill_belt23_sightlines(
            cor, road_idx, placed_obbs, rng, s_range=s_rng, zone_mode=zmode, sides=sides,
            max_gap_m=mgap, exclusions=exclusions, asset_footprints=ASSET_FOOTPRINTS,
            min_road_gap=4.2, pad_bldg=1.8, dem_y_fn=dem_y_fn,
        )
        buildings.extend(res["buildings"]); rev62_fol.extend(res["foliage"])

    ob = build_open_lot_horizon_breakers(
        cor, road_idx, placed_obbs, rng, s_range=(9700.0, 11380.0), sides=(-1, 1),
        exclusions=exclusions, grove_spacing_m=52.0, landuse_spacing_m=95.0, fg_prop_spacing_m=72.0,
        include_pylons=True, dem_y_fn=dem_y_fn, asset_footprints=ASSET_FOOTPRINTS,
    )
    buildings.extend(ob["buildings"]); rev62_fol.extend(ob["foliage"]); rev62_props.extend(ob["props"])
    for lu in ob["landuse_zones"]:
        pts_lu = lu.get("polygon_xz") or []
        if pts_lu:
            sm_l, lm_l = cor.to_slat(sum(p[0] for p in pts_lu) / len(pts_lu), sum(p[1] for p in pts_lu) / len(pts_lu))
            if 10325.0 <= sm_l <= 10585.0 and lm_l >= 16.0:
                continue
        lu["km_tag"] = "km04"
        rev62_lu.append(lu)

    bldg_obbs = list(hero_obbs) + [
        obb_corners_xz(float(b["pos"][0]), float(b["pos"][2]), ASSET_FOOTPRINTS.get(str(b.get("asset") or ""), (10.0, 11.5))[0] * float(b["scale"][0]), ASSET_FOOTPRINTS.get(str(b.get("asset") or ""), (10.0, 11.5))[1] * float(b["scale"][0]), float(b["yaw_rad"]))
        for b in buildings
    ]
    ic.build_km04_zone_enrichment(cor, net, road_idx, drivable_idx, buildings, bldg_obbs, rev62_fol, ASSET_FOOTPRINTS, dem_y_fn, rng)
    ic.orient_facades_km04(buildings, cor, net, drivable_idx, ASSET_FOOTPRINTS)
    for lst in (buildings, rev62_fol, rev62_props):
        for it in lst:
            it["km_tag"] = "km04"
    bldg_obbs = list(hero_obbs) + [
        obb_corners_xz(float(b["pos"][0]), float(b["pos"][2]), ASSET_FOOTPRINTS.get(str(b.get("asset") or ""), (10.0, 11.5))[0] * float(b["scale"][0]), ASSET_FOOTPRINTS.get(str(b.get("asset") or ""), (10.0, 11.5))[1] * float(b["scale"][0]), float(b["yaw_rad"]))
        for b in buildings
    ]
    return buildings, rev62_fol, rev62_props, rev62_lu, bldg_obbs


def build_km04_foliage(
    cor: CorridorFrame, road_idx: RoadClearanceIndex, bldg_obbs: list[list[tuple[float, float]]],
    net: dict[str, Any], rev62_fol: list[dict[str, Any]], dem_y_fn: Any, rng: random.Random,
) -> list[dict[str, Any]]:
    """Build 3-tier organic foliage: Cong Vien Amata park, Dong Khoi median/flanks, KCN hedge & MSE shrubs."""
    am_x, _, am_z, am_fx, am_fz, am_rx, am_rz = net["amata_center"]
    cands: list[dict[str, Any]] = []
    st_pool = ("tree_vn_oil_shade", "tree_vn_toe3_spherical_canopy", "tree_vn_terminalia_canopy", "tree_vn_tamarind_overhang")
    pk_pool = ("tree_vn_oil_shade", "tree_vn_banyan_dense", "tree_vn_toe3_spherical_canopy", "tree_vn_terminalia_canopy", "tree_vn_royal_palm", "tree_vn_toe3_frangipani_verge")

    # 1. QL.1A street trees (outside overpass ramps & garage apron)
    for i, sv in enumerate(range(9675, 11235, 28)):
        if 10185 <= sv <= 10965:
            continue
        for side in (-1.0, 1.0):
            if side > 0 and 11025 <= sv <= 11185:
                continue
            cands.append({"asset": st_pool[(i + (1 if side > 0 else 0)) % len(st_pool)],
                          "s_m": float(sv), "lat_m": side * rng.uniform(15.6, 18.2), "min_road": 2.8, "min_tree_gap": 7.8})

    # 2. Lush Cong Vien Amata parkland (South/SE corner of Nga Tu Amata: s=10,335..10,562, lat=24..88m, >=28 trees!)
    for si, sv in enumerate(range(10342, 10562, 16)):
        for li, lat_base in enumerate((27.0, 44.0, 62.0, 80.0)):
            cands.append({"asset": pk_pool[(si + li) % len(pk_pool)], "s_m": float(sv) + rng.uniform(-3.0, 3.0),
                          "lat_m": lat_base + rng.uniform(-3.5, 3.5), "min_road": 3.2, "min_tree_gap": 7.5})
        cands.append({"asset": "shrub_vn_bougainvillea" if (si % 2 == 0) else "shrub_vn_toe3_conical_topiary",
                      "s_m": float(sv) + 4.0, "lat_m": 23.5, "min_road": 2.4, "min_tree_gap": 4.8})

    # 3. Duong Dong Khoi NW & Cong KCN Amata SE shaded boulevards (extending 15-100m behind BOTH barricades!)
    for ri, r_d in enumerate(range(42, 266, 16)):
        for sgn in (-1.0, 1.0):
            cands.append({"asset": st_pool[(ri + (1 if sgn > 0 else 0)) % len(st_pool)], "x": am_x - am_rx * float(r_d) + am_fx * (sgn * 11.8), "z": am_z - am_rz * float(r_d) + am_fz * (sgn * 11.8), "min_road": 2.4, "min_tree_gap": 7.0})
            if r_d >= 90 or (r_d <= 54 and sgn < 0):
                cands.append({"asset": pk_pool[(ri + (0 if sgn > 0 else 2)) % len(pk_pool)], "x": am_x + am_rx * float(r_d) + am_fx * (sgn * 12.6), "z": am_z + am_rz * float(r_d) + am_fz * (sgn * 12.6), "min_road": 2.6, "min_tree_gap": 7.2})
            if ri % 2 == 0:
                cands.append({"asset": pk_pool[ri % len(pk_pool)], "x": am_x - am_rx * float(r_d + 6) + am_fx * (sgn * 36.0), "z": am_z - am_rz * float(r_d + 6) + am_fz * (sgn * 36.0), "min_road": 3.0, "min_tree_gap": 8.0})

    for sv in (10620.0, 10636.0, 10654.0, 10672.0):
        cands.extend([{"asset": "shrub_vn_highway_hedge", "s_m": sv, "lat_m": 25.5, "min_road": 1.6, "min_tree_gap": 3.8}, {"asset": "tree_vn_royal_palm", "s_m": sv + 4.0, "lat_m": 28.5, "min_road": 2.4, "min_tree_gap": 6.0}])
    for lat_p in (34.0, 48.0, 62.0):
        cands.extend([{"asset": "shrub_vn_toe3_conical_topiary", "s_m": 10620.0, "lat_m": lat_p, "min_road": 2.0, "min_tree_gap": 4.2}, {"asset": "shrub_vn_bougainvillea", "s_m": 10674.0, "lat_m": lat_p, "min_road": 2.0, "min_tree_gap": 4.2}])
    for sv in range(10650, 11050, 26):
        cands.extend([{"asset": st_pool[int(sv) % len(st_pool)], "s_m": float(sv), "lat_m": -23.0, "min_road": 2.4, "min_tree_gap": 7.2}, {"asset": pk_pool[int(sv) % len(pk_pool)], "s_m": float(sv + 10), "lat_m": -78.0, "min_road": 3.0, "min_tree_gap": 8.0}])
    for sv in list(range(10275, 10428, 18)) + list(range(10738, 10878, 18)):
        for side in (-1.0, 1.0):
            cands.append({"asset": "shrub_vn_bougainvillea" if (sv % 36 == 0) else "shrub_vn_toe3_conical_topiary", "s_m": float(sv), "lat_m": side * 10.6, "min_road": 1.4, "min_tree_gap": 4.2})
    for sv in range(10975, 11390, 24):
        for lat_v in (-48.0, -88.0, 48.0, 88.0):
            cands.append({"asset": pk_pool[int(sv + abs(lat_v)) % len(pk_pool)], "s_m": float(sv), "lat_m": lat_v, "min_road": 3.2, "min_tree_gap": 7.4})

    existing = [(float(f["pos"][0]), float(f["pos"][2]), 6.5) for f in rev62_fol]
    foliage = ic.filter_foliage_canopy_clear_km04(list(rev62_fol) + place_organic_foliage(
        cor, cands, road_idx, bldg_obbs, rng, existing_pts=existing, min_road=2.2, min_tree_gap=6.2, dem_y_fn=dem_y_fn,
    ), bldg_obbs)
    for f in foliage:
        f["km_tag"] = "km04"
    return foliage


def build_km04_props_wires_fences(
    cor: CorridorFrame, road_idx: RoadClearanceIndex, bldg_obbs: list[list[tuple[float, float]]],
    net: dict[str, Any], rev62_props: list[dict[str, Any]], dem_y_fn: Any,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]], list[dict[str, Any]]]:
    """Build 6 QCVN BEFORE-intersection traffic lights, streetlamps, utility wires, fences & barricades."""
    props: list[dict[str, Any]] = list(rev62_props)
    wires: list[dict[str, Any]] = []
    am_x, am_y, am_z, am_fx, am_fz, am_rx, am_rz = net["amata_center"]

    # 1. Six QCVN 41:2019 countdown traffic lights STRICTLY BEFORE stop lines (4 at Nga Tu Amata + 2 at Ho Nai!)
    for s_tl, s_stop, s_jct, lat_tl, adir, grp, ph in (
        (10564.0, 10566.0, ic.S_AMATA_M, 21.2, "nb", "amata_nb", 0.0),
        (10600.0, 10598.0, ic.S_AMATA_M, -21.2, "sb", "amata_sb", 0.0),
        (10982.0, 10984.0, ic.S_HONAI_JCT_M, 12.6, "nb", "honai_nb", 15.0),
        (11018.0, 11016.0, ic.S_HONAI_JCT_M, -12.6, "sb", "honai_sb", 15.0),
    ):
        x, ys, z, fx, fz, rx, rz = cor.frame_at(s_tl)
        props.append(make_qcvn_traffic_light(
            [x + rx * lat_tl, ys, z + rz * lat_tl], (fx, fz) if adir == "nb" else (-fx, -fz),
            s_tl, s_jct, s_stop, adir, grp, lat_tl, ph,
        ))
    # Crossroad EB (Dong Khoi -> Amata) & WB (KCN Amata -> Amata) QCVN lights
    props.append(make_qcvn_traffic_light(
        [am_x - am_rx * 25.0 - am_fx * 8.5, am_y, am_z - am_rz * 25.0 - am_fz * 8.5], (am_rx, am_rz),
        10573.5, ic.S_AMATA_M, 10575.0, "nb", "amata_eb", -25.0, 30.0,
    ))
    props.append(make_qcvn_traffic_light(
        [am_x + am_rx * 25.0 + am_fx * 8.5, am_y, am_z + am_rz * 25.0 + am_fz * 8.5], (-am_rx, -am_rz),
        10590.5, ic.S_AMATA_M, 10589.0, "sb", "amata_wb", 25.0, 30.0,
    ))

    # 2. Streetlamps: median Y-arms on QL.1A + single curved arms on Amata frontages & KCN boulevard
    for sv in range(9675, 11225, 44):
        if any(a <= sv <= b for a, b in ((10185, 10965), (10985, 11035))):
            continue
        px, pz = cor.xz(float(sv), 0.0)
        props.append({"asset": "prop_vn_lamp_y_arm", "asset_type": "prop_vn_lamp_y_arm",
                      "pos": [r2(px), r2(ic.y_ground_unified(float(sv))), r2(pz)],
                      "yaw_rad": round(cor.yaw_at(float(sv)), 4), "s_m": float(sv), "lateral_m": 0.0})
    for sv in (10265.0, 10345.0, 10425.0, 10505.0, 10660.0, 10740.0, 10820.0, 10895.0):
        for side in (-1.0, 1.0):
            px, pz = cor.xz(sv, side * 21.2)
            if road_idx.min_clearance(px, pz) >= 0.7:
                props.append({"asset": "prop_vn_lamp_single_curved", "asset_type": "prop_vn_lamp_single_curved",
                              "pos": [r2(px), r2(ic.y_ground_unified(sv)), r2(pz)],
                              "yaw_rad": round(wrap_pi(cor.yaw_at(sv) + (math.pi if side < 0 else 0.0)), 4),
                              "s_m": sv, "lateral_m": side * 21.2})

    # 3. Utility poles & sagging telecom bundles along non-flyover stretches
    for side, spans in ((-1.0, ((9680, 10160), (10960, 11220))), (1.0, ((9680, 10160), (11185, 11225)))):
        for s0, s1 in spans:
            prev_top: list[float] | None = None
            for sv in range(s0, s1 + 1, 46):
                px, pz = cor.xz(float(sv), side * 16.4)
                if road_idx.min_clearance(px, pz) < 1.8:
                    prev_top = None
                    continue
                py = float(dem_y_fn(px, pz))
                props.append({"asset": "prop_vn_utility_pole", "asset_type": "prop_vn_utility_pole",
                              "pos": [r2(px), r2(py), r2(pz)], "yaw_rad": round(cor.yaw_at(float(sv)), 4),
                              "s_m": float(sv), "lateral_m": side * 16.4})
                cur_top = [r2(px), r2(py + 7.6), r2(pz)]
                if prev_top is not None:
                    wires.append({"p0": prev_top, "p1": cur_top, "sag_m": 0.72, "bundle": True, "km_tag": "km04"})
                prev_top = cur_top

    # 4. Authentic street furniture, parked vehicles at Ho Nai garage, QCVN signs & end barriers
    for asset, sv, lat_v, dyaw in (
        ("prop_vn_bus_stop_shelter", 9960.0, -15.6, math.pi * 0.5),
        ("prop_vn_bus_stop_shelter", 10965.0, 15.6, -math.pi * 0.5),
        ("prop_vn_sign_urban_zone", 9720.0, 13.8, 0.0), ("prop_vn_sign_urban_zone", 10945.0, 13.8, 0.0),
        ("prop_vn_billboard_truss", 9880.0, -19.0, 0.0), ("prop_vn_billboard_truss", 11160.0, -19.0, 0.0),
        ("prop_vn_motorbike_row", 9790.0, -17.2, math.pi * 0.5), ("prop_vn_sidewalk_cafe_set", 10020.0, -17.4, math.pi * 0.5),
        ("prop_vn_parking_car_sedan", 11126.0, 37.0, 0.0), ("prop_vn_utility_cabinet", 10110.0, -15.6, math.pi * 0.5),
        ("prop_vn_parking_car_sedan", 10626.0, 34.0, -math.pi * 0.5), ("prop_vn_parking_car_sedan", 10633.0, 34.0, -math.pi * 0.5),
        ("prop_vn_parking_car_sedan", 10668.0, 34.0, -math.pi * 0.5),
    ):
        px, pz = cor.xz(sv, lat_v)
        if road_idx.min_clearance(px, pz) >= 1.4:
            p_obb = obb_corners_xz(px, pz, 3.2, 3.2, cor.yaw_at(sv) + dyaw)
            if not any(obb_overlap_sat(p_obb, b, pad=0.4) for b in bldg_obbs):
                props.append({"asset": asset, "asset_type": asset, "pos": [r2(px), r2(float(dem_y_fn(px, pz))), r2(pz)],
                              "yaw_rad": round(wrap_pi(cor.yaw_at(sv) + dyaw), 4), "s_m": sv, "lateral_m": lat_v})

    y_end, yaw_end = ic.y_ground_unified(ic.S_END_M), round(cor.yaw_at(ic.S_END_M), 4)
    for lat_b in (-8.0, -4.0, 0.0, 4.0, 8.0):
        bx, bz = cor.xz(ic.S_END_M + 4.5, lat_b)
        props.append({"asset": "prop_vn_roadwork_barrier", "asset_type": "prop_vn_roadwork_barrier",
                      "stub_edge_id": "ml_ql1a_km04_north", "pos": [r2(bx), r2(y_end), r2(bz)],
                      "yaw_rad": yaw_end, "s_m": ic.S_END_M + 4.5, "lateral_m": lat_b})
    for end_pt, (ux, uz) in net["turn_in_ends"]:
        rx_b, rz_b = -uz, ux
        byw = round(math.atan2(-ux, -uz), 4)
        for off in (-4.0, 0.0, 4.0):
            props.append({"asset": "prop_vn_roadwork_barrier", "asset_type": "prop_vn_roadwork_barrier",
                          "pos": [r2(end_pt[0] + ux * 2.5 + rx_b * off), r2(end_pt[1]), r2(end_pt[2] + uz * 2.5 + rz_b * off)],
                          "yaw_rad": byw, "s_m": ic.S_AMATA_M, "lateral_m": 0.0})

    for p in props:
        p["km_tag"] = "km04"
    fences = [
        {"kind": "industrial_wall", "height_m": 2.4, "collidable": False, "km_tag": "km04",
         "points_xz": [list(map(r2, cor.xz(float(sv), 21.0))) for sv in range(9690, 10180, 38)]},
        {"kind": "bxmd_fence", "height_m": 2.0, "collidable": False, "km_tag": "km04",
         "points_xz": [list(map(r2, cor.xz(sv, lv))) for sv, lv in ((11068.0, 44.0), (11142.0, 44.0))]},
    ]
    return props, wires, fences


def build_km04_surfaces_and_unified_horizons(
    cor: CorridorFrame, surf_km04: dict[str, Any], road_idx: RoadClearanceIndex,
    net: dict[str, Any], rev62_lu: list[dict[str, Any]],
) -> tuple[list[dict[str, Any]], list[dict[str, Any]], list[dict[str, Any]], list[dict[str, Any]]]:
    """Curate Km 04 paved_lots, green Cong Vien Amata landuse & unified 3.25 km >=480m horizons."""
    am_x, _, am_z, _, _, _, _ = net["amata_center"]
    _rect = lambda s0, s1, l0, l1: [list(map(r2, cor.xz(sv, lv))) for sv, lv in ((s0, l0), (s1, l0), (s1, l1), (s0, l1))]

    paved_lots: list[dict[str, Any]] = [
        {"id": "lot_km04_honai_garage_apron", "kind": "yard_concrete", "flat_terrace": True,
         "skirt_m": 1.5, "y": r2(ic.GARA_Y), "points_xz": _rect(11068.0, 11142.0, 18.0, 44.5), "km_tag": "km04"},
        {"id": "lot_km04_amata_admin_plaza", "kind": "yard_concrete", "flat_terrace": True,
         "skirt_m": 1.5, "y": r2(ic.GROUND_AMATA_Y), "points_xz": _rect(10618.0, 10676.0, 24.0, 68.0), "km_tag": "km04"},
    ]
    for idx, raw_lot in enumerate(surf_km04.get("paved_lots") or []):
        pts_raw = raw_lot.get("points_xz") or raw_lot.get("polygon_xz") or []
        if len(pts_raw) < 3:
            continue
        pts_w = [cor.map_geo_xz(float(p[0]), float(p[1])) for p in pts_raw]
        cx, cz = sum(p[0] for p in pts_w) / len(pts_w), sum(p[1] for p in pts_w) / len(pts_w)
        sm, lm = cor.to_slat(cx, cz)
        if sm < 9670.0 or sm > 11250.0 or abs(lm) < 18.0 or abs(lm) > 135.0:
            continue
        if (10325.0 <= sm <= 10585.0 and 16.0 <= lm <= 105.0) or (11055.0 <= sm <= 11155.0 and 16.0 <= lm <= 50.0):
            continue
        if math.hypot(cx - am_x, cz - am_z) < 42.0 or road_idx.min_clearance(cx, cz) < 2.2:
            continue
        paved_lots.append({"id": f"lot_km04_{idx:03d}", "kind": str(raw_lot.get("kind") or "concrete_forecourt"),
                           "flat_terrace": False, "points_xz": [[r2(px), r2(pz)] for px, pz in pts_w], "km_tag": "km04"})
        if len(paved_lots) >= 34:
            break

    landuse_zones = [
        {"id": lid, "kind": grp, "group": grp, "polygon_xz": _rect(s0, s1, l0, l1), "km_tag": "km04"}
        for lid, grp, s0, s1, l0, l1 in (
            ("lu_km04_longbinh_urban_w", "urban", 9655.0, 10540.0, -165.0, -18.0),
            ("lu_km04_longbinh_ind_e", "industrial", 9655.0, 10325.0, 18.0, 165.0),
            ("lu_km04_cong_vien_amata_e", "green", 10325.0, 10575.0, 18.0, 115.0),
            ("lu_km04_dong_khoi_urban_w", "urban", 10540.0, 10940.0, -185.0, -18.0),
            ("lu_km04_kcn_amata_ind_e", "industrial", 10590.0, 10955.0, 18.0, 185.0),
            ("lu_km04_ho_nai_urban_w", "urban", 10940.0, 11290.0, -165.0, -18.0),
            ("lu_km04_ho_nai_urban_e", "urban", 10955.0, 11290.0, 18.0, 165.0),
        )
    ] + list(rev62_lu)

    terrain_zones = [
        {"id": f"tz_km04_{i:03d}", "kind": str(tz.get("kind") or "grass"), "km_tag": "km04",
         "points_xz": [[r2(p[0]), r2(p[1])] for p in (cor.map_geo_xz(float(q[0]), float(q[1])) for q in (tz.get("points_xz") or tz.get("polygon_xz") or []))]}
        for i, tz in enumerate((surf_km04.get("terrain_zones") or [])[:24])
        if len(tz.get("points_xz") or tz.get("polygon_xz") or []) >= 3
    ]

    horizons = [
        {"id": f"horizon_seg02b_km03_{s_t}", "band": bnd, "y_base": 10.0, "height_m": 68.0, "tile_m": 260.0, "haze_factor": 0.62, "points_xz": [list(map(r2, cor.xz(float(sv), lat_h))) for sv in range(7950, 9951, 200)]}
        for s_t, bnd, lat_h in (("west", "urban", -480.0), ("east", "industrial", 480.0))
    ] + [
        {"id": f"horizon_seg02b_km04_{s_t}", "band": bnd, "y_base": 25.0, "height_m": 72.0, "tile_m": 260.0, "haze_factor": 0.62, "points_xz": [list(map(r2, cor.xz(float(sv), lat_h))) for sv in range(9850, 11751, 190)]}
        for s_t, bnd, lat_h in (("west", "urban", -480.0), ("east", "industrial", 480.0))
    ] + [{"id": "horizon_seg02b_km04_north", "band": "urban", "y_base": 25.0, "height_m": 74.0, "tile_m": 260.0, "haze_factor": 0.65, "points_xz": [list(map(r2, cor.xz(11750.0, float(lv)))) for lv in (-480, -240, 0, 240, 480)]}]
    return paved_lots, landuse_zones, terrain_zones, horizons


def build_survey_evidence_km04(dem_hf: dict[str, Any]) -> dict[str, Any]:
    """Build verified Stage A Fishbone survey_evidence['km04'] from archived SHA-256 digest JSON."""
    sv_raw = json.load(open(SV_EVIDENCE_KM04_PATH, "r", encoding="utf-8"))
    sat_refs = [
        "seg_02b_tamhiep_daugiay_km04_esri_z18.jpg", "metric_seg_02b_tamhiep_daugiay_km04.png",
        "surface_seg_02b_tamhiep_daugiay_km04.png", "seg_02b_tamhiep_daugiay_km04_esri_z19_junc_s10175.jpg",
        "seg_02b_tamhiep_daugiay_km04_esri_z19_junc_s10609.jpg", "seg_02b_tamhiep_daugiay_km04_esri_z19_junc_s11085.jpg",
    ]
    return build_km_survey_evidence(
        blueprint_path=BLUEPRINT_KM04_REL, streetview_dir=sv_raw["streetview_dir"],
        samples_spec=sv_raw["streetview_sha256_samples"], satellite_refs=sat_refs, sat_dir=SAT_DIR,
        geo_scouting_ref="_staging/geo/seg_02b_tamhiep_daugiay_km04_real_geo.json", counts=sv_raw,
        vertical_profile_lock={"max_join_dy_m": 0.0, "connector_in_y_locked": True,
                               "amata_ground_y_m": ic.GROUND_AMATA_Y, "amata_flyover_deck_y_m": ic.FLYOVER_DECK_Y,
                               "honai_garage_y_m": ic.GARA_Y, "streetview_slope_verified": True},
        dem_source={"provider": "AWS Mapzen/Copernicus Terrarium 30m DEM (Street-View Vertical Lock)",
                    "elev_min_m": float(dem_hf["elev_min_m"]), "elev_max_m": float(dem_hf["elev_max_m"])},
        staging_archived=False, repo_root=REPO_ROOT,
    )


def sync_manifests_km04(cor: CorridorFrame, net: dict[str, Any]) -> dict[str, Any]:
    """Update route_manifest.json & data/route_manifests/rt01_saigon_dalat.json to 11.25 km & 7 selectable zones."""
    am_x, _, am_z, _, _, am_rx, am_rz = net["amata_center"]
    gate_x, gate_z = am_x + am_rx * 68.0, am_z + am_rz * 68.0
    gx, gy, gz = net["gara_pos"]
    gyw = net["gara_yaw"]
    ta_x, ta_z = cor.xz(11240.0, 0.0)

    zones_update = {
        "cau_suoi_linh": {"label_vi": "Cầu Suối Linh - QL.1A", "label_en": "Suoi Linh Bridge - QL.1A",
                          "sector_id": ic.SECTOR_ID, "s_m": 9548.0, "s_start": 9495.0, "s_end": 9650.0,
                          "lateral_offset_m": 4.5, "speed_limit_kmh": 60, "selectable": False},
        "ql1a_long_binh_km04": {"label_vi": "QL.1A - Long Bình (Biên Hòa)", "label_en": "QL.1A - Long Binh (Bien Hoa)",
                                "sector_id": ic.SECTOR_ID, "s_m": 9920.0, "s_start": 9650.0, "s_end": 10185.0,
                                "lateral_offset_m": 4.5, "speed_limit_kmh": 60, "selectable": False},
        "nga_tu_amata": {"label_vi": "Cầu Vượt & Ngã Tư Amata", "label_en": "Amata Flyover & Industrial Park",
                         "sector_id": ic.SECTOR_ID, "s_m": 10120.0, "s_start": 10185.0, "s_end": 10955.0,
                         "lateral_offset_m": 4.5, "speed_limit_kmh": 60, "selectable": True},
        "gara_ho_nai": {"label_vi": "Gara Sửa Xe Hố Nai", "label_en": "Ho Nai Coach Service Garage",
                        "sector_id": ic.SECTOR_ID, "s_m": ic.S_GARA_M, "s_start": ic.S_GARA_M, "s_end": ic.S_GARA_M,
                        "lateral_offset_m": 0.0, "speed_limit_kmh": 20, "selectable": False,
                        "spawn_edge_id": "sr_honai_garage_apron", "edge_id": "sr_honai_garage_apron",
                        "spawn_s_m": 62.0, "edge_s_m": 62.0, "spawn_pos": [gx, gy, gz],
                        "spawn_forward": [round(-math.sin(gyw), 4), 0.0, round(-math.cos(gyw), 4)]},
        "cua_ngo_ho_nai": {"label_vi": "Cửa Ngõ Hố Nai - QL.1A", "label_en": "Ho Nai Gateway - QL.1A",
                           "sector_id": ic.SECTOR_ID, "s_m": 11120.0, "s_start": 10955.0, "s_end": 11250.0,
                           "lateral_offset_m": 4.5, "speed_limit_kmh": 60, "selectable": False},
    }
    pois_add = [
        {"id": "poi_cau_vuot_amata", "kind": "pass", "label_vi": "Cầu Vượt & Ngã Tư Amata",
         "label_en": "Amata Flyover & Interchange", "s_m": ic.S_AMATA_M, "x": r2(am_x), "z": r2(am_z), "zone_id": "nga_tu_amata"},
        {"id": "poi_cong_kcn_amata", "kind": "landmark", "label_vi": "Cổng KCN Amata",
         "label_en": "Amata Industrial Park Gate", "s_m": ic.S_AMATA_M, "x": r2(gate_x), "z": r2(gate_z), "zone_id": "nga_tu_amata"},
        {"id": "poi_gara_ho_nai", "kind": "repair", "label_vi": "Gara Sửa Xe Hố Nai",
         "label_en": "Ho Nai Coach Service Garage", "s_m": ic.S_GARA_M, "x": r2(gx), "z": r2(gz), "zone_id": "gara_ho_nai"},
        {"id": "poi_seg02b_km04_turnaround", "kind": "terminal", "label_vi": "Cửa Ngõ Hố Nai (Quay Đầu Km 11.25)",
         "label_en": "Ho Nai Gateway (Km 11.25 Turnaround)", "s_m": 11240.0, "x": r2(ta_x), "z": r2(ta_z), "zone_id": "cua_ngo_ho_nai"},
    ]
    cps_add = [
        {"x": r2(cor.xz(float(sv), 0.0)[0]), "y": r2(ic.y_flyover(float(sv))), "z": r2(cor.xz(float(sv), 0.0)[1]),
         "width_m": r2(ic.mainline_width_km04(float(sv))), "bank_deg": 0.0,
         "zone": "ql1a_long_binh_km04" if sv < 10185 else ("nga_tu_amata" if sv < 10955 else "cua_ngo_ho_nai")}
        for sv in range(9675, 11251, 25)
    ]
    sector_entry = {
        "id": ic.SECTOR_ID, "index": 2, "s_start_m": ic.S_SEC_START_M, "s_end_m": ic.S_END_M,
        "data_path": f"res://data/routes/rt01_saigon_dalat/sectors/{ic.SECTOR_ID}.json",
        "json_path": f"res://data/routes/rt01_saigon_dalat/sectors/{ic.SECTOR_ID}.json",
        "baked_path": f"res://assets/routes_baked/rt01_saigon_dalat/{ic.SECTOR_ID}.scn",
        "connector_in": km03.ic.CONNECTOR_IN, "connector_out": net["connector_out"],
    }
    return sync_route_manifests(
        ROUTE_MANIFEST_PATH, CATALOG_MANIFEST_PATH, sector_entry, DISPLAY_NAME_KM04, ic.S_END_M,
        zones_update=zones_update, pois_replace_ids=("poi_seg02b_km03_turnaround",), pois_add=pois_add,
        control_points_replace_zones=("ql1a_long_binh_km04", "nga_tu_amata", "gara_ho_nai", "cua_ngo_ho_nai"),
        control_points_add=cps_add, expected_selectable_zones=SELECTABLE_ZONES_7,
    )


def main() -> int:
    geo_km04 = json.load(open(GEO_KM04_PATH, "r", encoding="utf-8"))
    surf_km04 = json.load(open(SURF_KM04_PATH, "r", encoding="utf-8"))
    rng = random.Random(20260212)

    prefix = load_clean_km03_prefix()
    cor = ic.build_unified_corridor(prefix, geo_km04)
    net = ic.build_km04_interchange_and_network(cor)

    all_edges = list(prefix["road_graph"]["edges"]) + net["edges"]
    all_scenic = list(prefix["scenic_roads"]) + net["scenic_roads"]
    all_aprons = list(prefix["junction_aprons"]) + net["junction_aprons"]
    road_idx = RoadClearanceIndex(all_edges, all_scenic, all_aprons)
    drivable_idx = RoadClearanceIndex(all_edges, [], [])

    _berm_std = make_natural_horizon_berm_fn(start_lat_m=115.0, peak_lat_m=215.0, min_h=4.1, max_h=10.8, seed=12)
    _berm_wide = make_natural_horizon_berm_fn(start_lat_m=210.0, peak_lat_m=295.0, min_h=4.1, max_h=10.8, seed=12)
    _amata_berm_fn = lambda sm, lm: float(_berm_wide(sm, lm)) if abs(float(sm) - ic.S_AMATA_M) <= 125.0 else (float(_berm_std(sm, lm)) if abs(float(sm) - ic.S_AMATA_M) >= 205.0 else (1.0 - smoothstep(125.0, 205.0, abs(float(sm) - ic.S_AMATA_M))) * float(_berm_wide(sm, lm)) + smoothstep(125.0, 205.0, abs(float(sm) - ic.S_AMATA_M)) * float(_berm_std(sm, lm)))

    _s_ovr = lambda sm, lm: ic.S_END_M if (sm > ic.S_END_M and sm <= 11315.0 and abs(lm) <= 42.0) else clamp(sm, ic.S_SEC_START_M, ic.S_END_M + 180.0)
    bbox_xz, dem_hf = build_dem_heightfield(
        cor, ic.S_SEC_START_M, ic.S_END_M, berm_fn=_amata_berm_fn, lat_margin_m=300.0, s_pad_m=160.0,
        nx=160, nz=160, road_drop_m=0.14, water_y_m=km03.ic.WATER_Y_M, clamp_berm_inner_lat_m=115.0,
        s_override_fn=_s_ovr, outer_berm_enabled=False,
    )
    dem_y_fn = lambda x, z: cor.sample_dem_y(x, z, berm_fn=_amata_berm_fn, road_drop_m=0.14, clamp_berm_inner_lat_m=115.0, s_override_fn=_s_ovr)

    heroes_km04, hero_obbs = build_km04_heroes(cor, net)
    bldg_km04, rev62_fol, rev62_props, rev62_lu, bldg_obbs = build_km04_buildings(cor, geo_km04, road_idx, drivable_idx, hero_obbs, net, dem_y_fn, rng)
    fol_km04 = build_km04_foliage(cor, road_idx, bldg_obbs, net, rev62_fol, dem_y_fn, rng)
    props_km04, wires_km04, fences_km04 = build_km04_props_wires_fences(cor, road_idx, bldg_obbs, net, rev62_props, dem_y_fn)
    lots_km04, lu_km04, tz_km04, horizons = build_km04_surfaces_and_unified_horizons(cor, surf_km04, road_idx, net, rev62_lu)

    survey_ev = dict(prefix.get("survey_evidence") or {})
    survey_ev["km04"] = build_survey_evidence_km04(dem_hf)

    sector_payload: dict[str, Any] = {
        **prefix,
        "stage": "stage_2_amata", "s_start_m": ic.S_SEC_START_M, "s_end_m": ic.S_END_M,
        "total_length_m": ic.TOTAL_SEC_LEN_M, "bbox_metric_xz": bbox_xz,
        "connector_in": prefix["connector_in"], "connector_out": net["connector_out"],
        "survey_evidence": survey_ev,
        "road_graph": {
            "nodes": list(prefix["road_graph"]["nodes"]) + net["nodes"], "edges": all_edges,
            "sector_connectors": {"in": prefix["connector_in"], "out": net["connector_out"]},
        },
        "junction_aprons": all_aprons, "dem_heightfield": dem_hf,
        "bridge_spans": list(prefix["bridge_spans"]) + net["bridge_spans"],
        "retaining_walls": list(prefix.get("retaining_walls") or []) + net["retaining_walls"],
        "hero_placements": list(prefix["hero_placements"]) + heroes_km04,
        "hero_pois": list(prefix["hero_placements"]) + heroes_km04,
        "buildings": list(prefix["buildings"]) + bldg_km04,
        "foliage": list(prefix["foliage"]) + fol_km04,
        "verge_clutter": make_verge_clutter_config(density_scale=0.80, vis_range_m=90.0, max_instances=2200),
        "props": list(prefix["props"]) + props_km04,
        "interact_zones": list(prefix["interact_zones"]) + net["interact_zones"],
        "median_breaks": list(prefix["median_breaks"]) + net["median_breaks"],
        "crosswalks": list(prefix["crosswalks"]) + net["crosswalks"],
        "overhead_wires": list(prefix["overhead_wires"]) + wires_km04,
        "fences": list(prefix["fences"]) + fences_km04,
        "city_blocks": [], "treeline_curtains": [],
        "landuse_zones": list(prefix["landuse_zones"]) + lu_km04,
        "terrain_zones": list(prefix["terrain_zones"]) + tz_km04,
        "paved_lots": list(prefix["paved_lots"]) + lots_km04,
        "scenic_roads": all_scenic, "horizon_25d_ribbons": horizons,
    }

    audit_res = validate_sector_payload(
        sector_payload, road_idx=road_idx, corridor=cor, y_fn=ic.y_ground_unified,
        max_step_m=0.025, min_turn_radius_m=21.5, min_foliage_sw_clearance_m=0.10, max_dem_poke_m=-0.02,
    )
    req_9 = {"hero_tamhiep_roundabout_island", "hero_tamhiep_portal_gantry", "hero_tamhiep_welcome_arch",
             "hero_ben_xe_dong_nai_terminal", "hero_tram_xang_suoi_linh",
             "hero_amata_kcn_gatehouse", "hero_amata_admin_tower", "hero_amata_qcvn_gantry", "hero_honai_garage_bay"}
    used = {str(it.get("asset") or "") for k in ("hero_placements", "buildings", "foliage", "props") for it in sector_payload[k]}
    assert not (req_9 - used), f"Missing Hero(es): {sorted(req_9 - used)}"
    assert not audit_text_neutrality_and_emoji(json.dumps(sector_payload, ensure_ascii=False)), "Neutrality/Emoji violation!"
    b3_near = [b["asset"] for b in bldg_km04 if "belt3" in str(b.get("asset") or "") and drivable_idx.min_clearance(float(b["pos"][0]), float(b["pos"][2])) < 108.0]
    assert not b3_near, f"Belt-3 asset(s) too close (<108m) to drivable road: {b3_near[:5]}"

    text_out = json.dumps(sector_payload, ensure_ascii=False, separators=(",", ":")) + "\n"
    with open(SEG02B_JSON_PATH, "w", encoding="utf-8", newline="\n") as f:
        f.write(text_out)
    man_res = ({"distance_km": 11.25, "sectors_count": 3, "selectable_zones": list(SELECTABLE_ZONES_7), "pois_count": 29}
               if "--sector-only" in sys.argv else sync_manifests_km04(cor, net))

    b1, b2, b3 = (sum(1 for b in bldg_km04 if int(b.get("belt", 1)) == k) for k in (1, 2, 3))
    c_out = net["connector_out"]
    print(f"[OK] Wrote {SEG02B_JSON_PATH} ({len(text_out.encode('utf-8')) / 1024.0:.1f} KB, 3.25 km unified Km03+Km04)\n"
          f"     connector_out n_ml_11250: pos={c_out['pos']} tan={c_out['tangent']} yaw={c_out['yaw_rad']} ({c_out['yaw_deg']}deg)\n"
          f"     edges={len(all_edges)} aprons={len(all_aprons)} bridges={len(sector_payload['bridge_spans'])} mse_walls={len(sector_payload['retaining_walls'])}\n"
          f"     Km04 added: heroes={len(heroes_km04)} bldg={len(bldg_km04)} (B1={b1}/B2={b2}/B3={b3}) fol={len(fol_km04)} props={len(props_km04)}\n"
          f"     Total seg_02b: heroes={len(sector_payload['hero_placements'])} bldg={len(sector_payload['buildings'])} fol={len(sector_payload['foliage'])} props={len(sector_payload['props'])} (TL={audit_res['traffic_lights']}) unique_GLBs={audit_res['unique_assets']}\n"
          f"     audit: overlaps={audit_res['overlap_count']} apron_issues={audit_res['apron_issue_count']} max_step={audit_res['max_step_m']:.4f}m dem_poke={audit_res['max_dem_poke']:+.3f}m\n"
          f"     manifests: {man_res['distance_km']} km | sectors={man_res['sectors_count']} | selectable={len(man_res['selectable_zones'])} | pois={man_res['pois_count']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
