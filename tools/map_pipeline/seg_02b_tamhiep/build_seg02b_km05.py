#!/usr/bin/env python3
"""Stage D Builder — seg_02b_tamhiep_daugiay Km 05 (s = 11,250.0 -> 13,000.0 m, total rt01 = 13.00 km)."""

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
import build_seg02b_km04 as km04
import build_seg02b_km05_interchange as ic
from corridor_kit.clearance import FacadeDiversityTracker, RoadClearanceIndex, obb_corners_xz, obb_overlap_sat, point_in_polygon_xz
from corridor_kit.geometry import CorridorFrame, build_dem_heightfield, clamp, make_natural_horizon_berm_fn, r2, smoothstep, wrap_pi
from corridor_kit.packaging import (
    audit_text_neutrality_and_emoji, build_km_survey_evidence,
    load_sector_prefix_and_strip_frontier, sync_route_manifests, validate_sector_payload,
)
from corridor_kit.scenery import (
    build_open_lot_horizon_breakers, fill_belt23_sightlines,
    make_qcvn_traffic_light, make_verge_clutter_config, place_organic_foliage, place_real_footprints,
)

GEO_KM05_PATH = os.path.join(REPO_ROOT, "_staging", "geo", "seg_02b_tamhiep_daugiay_km05_real_geo.json")
SURF_KM05_PATH = os.path.join(REPO_ROOT, "_staging", "geo", "seg_02b_tamhiep_daugiay_km05_surface_proposals.json")
SV_EVIDENCE_KM05_PATH = os.path.join(REPO_ROOT, "_staging", "geo", "seg_02b_km05_sv_evidence.json")
SAT_DIR = os.path.join(REPO_ROOT, "_staging", "geo", "satellite")
BLUEPRINT_KM05_REL = "docs/studio/blueprints/seg_02b_km05_streetview_blueprint.md"

SEG02B_JSON_PATH, ROUTE_MANIFEST_PATH, CATALOG_MANIFEST_PATH = km03.SEG02B_JSON_PATH, km03.ROUTE_MANIFEST_PATH, km03.CATALOG_MANIFEST_PATH
DISPLAY_NAME_KM05 = "TP.HCM (BX Miền Đông Mới) - Biên Hòa - Ngã Tư Dầu Giây"
SELECTABLE_ZONES_8 = ("bxmd_moi", "kcn_binh_an", "cau_song_dong_nai", "cau_vuot_vung_tau", "kcn_bien_hoa_seg02", "ham_chui_tam_hiep", "nga_tu_amata", "nga_tu_dau_giay")
ASSET_FOOTPRINTS: dict[str, tuple[float, float]] = {
    **km04.ASSET_FOOTPRINTS,
    "hero_bot_trangbom_plaza": (28.0, 22.0), "hero_daugiay_roundabout_island": (32.0, 32.0),
    "hero_daugiay_qcvn_gantry": (26.4, 2.4), "hero_tram_dung_dau_giay": (24.0, 23.0),
}
POOLS_BY_TIER = km03.POOLS_BY_TIER


def load_clean_km04_prefix() -> dict[str, Any]:
    """Load seg_02b Km 03+04 prefix, retiring Km 04 frontier + any prior km_tag=='km05' items."""
    km05_edges = (
        "km04_seg02b_turnaround_loop", "ml_ql1a_km05_bot", "ml_daugiay_w_approach", "ml_daugiay_ring_main",
        "ml_daugiay_ql20_exit", "ml_ql20_km05_north", "sr_daugiay_ring_nw", "sr_daugiay_flyover_w_ramp",
        "br_daugiay_ql1a_flyover", "sr_daugiay_ql1a_east", "sr_daugiay_slip_e", "sr_daugiay_dt769_south",
        "sr_daugiay_rest_apron", "km05_seg02b_turnaround_loop",
    )
    km05_aprons = (
        "apron_km04_turnaround_in", "apron_km04_turnaround_out", "apron_dg_ring_ne", "apron_dg_ring_sw",
        "apron_dg_fly_w_fork", "apron_dg_slipe_ring", "apron_dg_slipe_ql1e", "apron_dg_dt769_jct",
        "apron_km05_dg_rest_in", "apron_km05_dg_rest_out", "apron_km05_turnaround_in", "apron_km05_turnaround_out",
    )
    prefix = load_sector_prefix_and_strip_frontier(
        SEG02B_JSON_PATH, retire_edge_ids=km05_edges, retire_apron_ids=km05_aprons,
        retire_interact_ids=("turnaround_seg02b_km04", "bot_trang_bom_etc_1", "bot_trang_bom_etc_2", "rest_dau_giay", "turnaround_seg02b_km05"),
        strip_barrier_stub_edges=("ml_ql1a_km04_north", "ml_ql20_km05_north"),
        retire_scenic_ids=("scenic_km04_ql1a_trangbom_cont", "scenic_km05_ql1a_east_ext", "scenic_km05_dt769_south_ext", "scenic_km05_ql20_langa_cont"),
        retire_horizon_ids=("horizon_seg02b_km03_west", "horizon_seg02b_km03_east", "horizon_seg02b_km04_west", "horizon_seg02b_km04_east", "horizon_seg02b_km04_north", "horizon_seg02b_km05_west_bot", "horizon_seg02b_km05_south", "horizon_seg02b_km05_east", "horizon_seg02b_km05_west", "horizon_seg02b_km05_north"),
    )
    ox, _, oz = (float(v) for v in ic.CONNECTOR_KM04_OUT["pos"])
    tx, _, tz = (float(v) for v in ic.CONNECTOR_KM04_OUT["tangent"])
    _ds = lambda x, z: (x - ox) * tx + (z - oz) * tz
    rg = prefix["road_graph"]
    rg["edges"] = [e for e in rg["edges"] if e.get("km_tag") != "km05"]
    rg["nodes"] = [n for n in rg["nodes"] if n.get("km_tag") != "km05"]
    for key in ("bridge_spans", "retaining_walls", "junction_aprons", "scenic_roads", "crosswalks", "median_breaks", "interact_zones", "hero_placements", "landuse_zones", "terrain_zones", "paved_lots", "fences", "overhead_wires"):
        prefix[key] = [it for it in (prefix.get(key) or []) if not (isinstance(it, dict) and it.get("km_tag") == "km05")]
    for key in ("buildings", "foliage", "props"):
        prefix[key] = [it for it in (prefix.get(key) or []) if it.get("km_tag") != "km05" and _ds(float(it["pos"][0]), float(it["pos"][2])) <= 10.0]
    prefix["overhead_wires"] = [w for w in (prefix.get("overhead_wires") or []) if max(_ds(float(w["p0"][0]), float(w["p0"][2])), _ds(float(w["p1"][0]), float(w["p1"][2]))) <= 10.0]
    prefix["paved_lots"] = [lot for lot in (prefix.get("paved_lots") or []) if max(_ds(float(p[0]), float(p[-1])) for p in (lot.get("points_xz") or lot.get("polygon_xz") or [[ox, oz]])) <= 10.0]
    prefix["hero_pois"] = list(prefix["hero_placements"])
    return prefix


def build_km05_heroes(cor: CorridorFrame, net: dict[str, Any]) -> tuple[list[dict[str, Any]], list[list[tuple[float, float]]]]:
    """Place all +4 Stage 13 Rev 6.1/6.2 Km 05 Hero GLBs with verified drive-through & yaw axes."""
    bx, by, bz = net["bot_pos"]
    gx_g, gz_g = cor.xz(ic.S_GANTRY_DG_M, 0.0)
    dg_cx, dg_y, dg_cz = net["dg_center"]
    rx_p, ry_p, rz_p = net["rest_pos"]
    r_yaw = net["rest_yaw"]
    specs = (
        ("hero_bot_trangbom_plaza_01", "hero_bot_trangbom_plaza", [bx, by, bz], ic.BOT_YAW, ic.S_BOT_M, 0.0, 0.0),
        ("hero_daugiay_qcvn_gantry_01", "hero_daugiay_qcvn_gantry", [gx_g, ic.y_ground_unified(ic.S_GANTRY_DG_M), gz_g], ic.BOT_YAW, ic.S_GANTRY_DG_M, 0.0, 0.0),
        ("hero_daugiay_roundabout_island_01", "hero_daugiay_roundabout_island", [dg_cx, dg_y, dg_cz], ic.BOT_YAW, 12500.0, 0.0, 18.0),
        ("hero_tram_dung_dau_giay_01", "hero_tram_dung_dau_giay", [rx_p, ry_p, rz_p], r_yaw, ic.S_REST_DG_M, ic.REST_LANE_LAT, 32.0),
    )
    heroes = [{"id": hid, "asset": a, "asset_type": a, "pos": [r2(p[0]), r2(p[1]), r2(p[2])], "yaw_rad": round(yw, 4), "s_m": sm, "lateral_m": lm, "pad_radius_m": pr, "km_tag": "km05"} for hid, a, p, yw, sm, lm, pr in specs]
    _, _, _, _, _, r_rx, r_rz = cor.frame_at(ic.S_REST_DG_M)
    hero_obbs = [
        obb_corners_xz(bx, bz, 28.5, 24.0, ic.BOT_YAW), obb_corners_xz(gx_g, gz_g, 26.8, 3.0, ic.BOT_YAW),
        obb_corners_xz(dg_cx, dg_cz, 33.0, 33.0, ic.BOT_YAW), obb_corners_xz(rx_p, rz_p, 12.0, 19.0, r_yaw),
        obb_corners_xz(rx_p + r_rx * 11.4, rz_p + r_rz * 11.4, 13.0, 24.0, r_yaw),
    ]
    return heroes, hero_obbs


def build_km05_buildings(cor: CorridorFrame, geo_km05: dict[str, Any], road_idx: RoadClearanceIndex, drivable_idx: RoadClearanceIndex, hero_obbs: list[list[tuple[float, float]]], net: dict[str, Any], dem_y_fn: Any, rng: random.Random) -> tuple[list[dict[str, Any]], list[dict[str, Any]], list[dict[str, Any]], list[dict[str, Any]], list[list[tuple[float, float]]]]:
    """Place spatially balanced Overture footprints + Rev 6.2 Belt 2-3 sightlines (0 Belt-3 <112m)."""
    placed_obbs = list(hero_obbs)
    dg_cx, _, dg_cz = net["dg_center"]
    exclusions = [
        (11725.0, 11895.0, -28.0, 28.0), (12745.0, 12895.0, 14.0, 56.0), (12600.0, 13160.0, -145.0, -18.0),
        lambda sm, lm, wx, wz: math.hypot(wx - dg_cx, wz - dg_cz) < 46.0,
    ]
    raw_fps = sorted((geo_km05.get("building_footprints") or {}).get("buildings") or [], key=lambda f: -float(f.get("area_m2", 0.0)))
    bins: dict[tuple[int, int], int] = {}
    balanced_fps: list[dict[str, Any]] = []
    for fp in raw_fps:
        wx, wz = cor.map_geo_xz(float(fp["cx"]), float(fp["cz"]))
        sm, lm = cor.to_slat(wx, wz)
        if 11265.0 <= sm <= 13110.0 and 20.0 <= abs(lm) <= 155.0:
            bk = (int(sm // 100.0), -1 if lm < 0 else 1)
            if bins.get(bk, 0) < 6:
                bins[bk] = bins.get(bk, 0) + 1; balanced_fps.append(fp)

    tracker = FacadeDiversityTracker(window=2)
    buildings = place_real_footprints(cor, balanced_fps, road_idx, placed_obbs, ASSET_FOOTPRINTS, POOLS_BY_TIER, rng, s_range=(11265.0, 13110.0), lat_range=(21.0, 148.0), exclusions=exclusions, min_road_gap=3.8, pad_bldg=1.7, diversity_tracker=tracker, d_yaw=cor.d_yaw, belt1_max_lat=42.0, belt2_max_lat=114.0, dem_y_fn=dem_y_fn)

    b1_slots = ([(sv, -23.5, 1) for sv in range(11285, 11710, 32)] + [(sv, 23.5, -1) for sv in range(11295, 11710, 34)]
                + [(sv, -24.0, 1) for sv in range(11915, 12215, 32)] + [(sv, 24.0, -1) for sv in range(11915, 12215, 32)]
                + [(sv, 24.5, -1) for sv in range(12615, 12735, 30)])
    for idx, (sv, lm, face_sgn) in enumerate(b1_slots):
        wx, wz = cor.xz(float(sv), lm)
        if any((r[0] <= sv <= r[1] and r[2] <= lm <= r[3]) if isinstance(r, tuple) else r(sv, lm, wx, wz) for r in exclusions):
            continue
        tint = [round(rng.uniform(0.86, 1.07), 2) for _ in range(3)]
        asset = tracker.pick_diverse_asset(-1 if lm < 0 else 1, POOLS_BY_TIER["small"], idx, tint, record=False)
        bw, bd = ASSET_FOOTPRINTS.get(asset, (9.0, 11.0))
        yaw_b = round(wrap_pi(cor.yaw_at(float(sv)) + face_sgn * math.pi * 0.5), 4)
        if not (road_idx.obb_clear(wx, wz, bw, bd, yaw_b, 3.4) and road_idx.obb_sidewalk_clear(wx, wz, bw, bd, yaw_b, 0.8)):
            continue
        obb = obb_corners_xz(wx, wz, bw, bd, yaw_b)
        if any(obb_overlap_sat(obb, prev, pad=1.5) for prev in placed_obbs):
            continue
        y_seat = max(float(dem_y_fn(px, pz)) for px, pz in [(wx, wz)] + obb) - 0.05
        placed_obbs.append(obb); tracker.record(-1 if lm < 0 else 1, asset, tint)
        buildings.append({"asset": asset, "asset_type": asset, "pos": [r2(wx), r2(y_seat), r2(wz)], "yaw_rad": yaw_b, "s_m": r2(sv), "lateral_m": r2(lm), "belt": 1, "use_detail_normal": True, "scale": [1.0, 1.0, 1.0], "tint_rgb": tint, "km_tag": "km05"})

    rev62_fol, rev62_props, rev62_lu = [], [], []
    for s_rng, zmode, sides in (((11280.0, 11715.0), "mixed", (-1, 1)), ((11905.0, 12260.0), "urban", (-1, 1)), ((12610.0, 13120.0), "urban", (1,))):
        res = fill_belt23_sightlines(cor, road_idx, placed_obbs, rng, s_range=s_rng, zone_mode=zmode, sides=sides, max_gap_m=46.0, exclusions=exclusions, asset_footprints=ASSET_FOOTPRINTS, min_road_gap=4.4, pad_bldg=1.9, dem_y_fn=dem_y_fn)
        buildings.extend(res["buildings"]); rev62_fol.extend(res["foliage"])
    ob = build_open_lot_horizon_breakers(cor, road_idx, placed_obbs, rng, s_range=(11310.0, 13150.0), sides=(-1, 1), exclusions=exclusions, grove_spacing_m=54.0, landuse_spacing_m=82.0, fg_prop_spacing_m=78.0, include_pylons=True, dem_y_fn=dem_y_fn, asset_footprints=ASSET_FOOTPRINTS)
    # Filter out solo floating fence panels in open interchange lawns (QA-V0213-P2-01)
    buildings.extend([b for b in ob["buildings"] if "lot_fence" not in str(b.get("asset") or "") and "yard_fence" not in str(b.get("asset") or "")])
    rev62_fol.extend(ob["foliage"]); rev62_props.extend(ob["props"])
    for lu in ob["landuse_zones"]:
        lu["km_tag"] = "km05"; rev62_lu.append(lu)

    _obbs = lambda bl: list(hero_obbs) + [obb_corners_xz(float(b["pos"][0]), float(b["pos"][2]), ASSET_FOOTPRINTS.get(str(b.get("asset") or ""), (10.0, 11.5))[0] * float(b["scale"][0]), ASSET_FOOTPRINTS.get(str(b.get("asset") or ""), (10.0, 11.5))[1] * float(b["scale"][0]), float(b["yaw_rad"])) for b in bl]
    bldg_obbs = _obbs(buildings)
    ic.build_km05_zone_enrichment(cor, net, road_idx, drivable_idx, buildings, bldg_obbs, rev62_fol, ASSET_FOOTPRINTS, dem_y_fn, rng)
    ic.orient_facades_km05(buildings, cor, net, drivable_idx, road_idx=road_idx, footprints=ASSET_FOOTPRINTS)
    for lst in (buildings, rev62_fol, rev62_props):
        for it in lst:
            it["km_tag"] = "km05"
    return buildings, rev62_fol, rev62_props, rev62_lu, _obbs(buildings)


def _dist_to_poly_xz(px: float, pz: float, poly: list[tuple[float, float]]) -> float:
    if point_in_polygon_xz(px, pz, poly):
        return 0.0
    best_sq, n = 1e18, len(poly)
    for i in range(n):
        ax, az = poly[i]; bx, bz = poly[(i + 1) % n]; dx, dz = bx - ax, bz - az; lsq = dx * dx + dz * dz
        t = clamp(((px - ax) * dx + (pz - az) * dz) / lsq, 0.0, 1.0) if lsq > 1e-9 else 0.0
        best_sq = min(best_sq, (px - (ax + dx * t)) ** 2 + (pz - (az + dz * t)) ** 2)
    return math.sqrt(best_sq)


def build_km05_foliage(cor: CorridorFrame, road_idx: RoadClearanceIndex, bldg_obbs: list[list[tuple[float, float]]], net: dict[str, Any], rev62_fol: list[dict[str, Any]], dem_y_fn: Any, rng: random.Random, hard_polys: list[list[tuple[float, float]]] | None = None) -> list[dict[str, Any]]:
    """Build 3-tier organic foliage: Trang Bom orchards, BOT palms, Dau Giay town & lush QL.20 rubber groves."""
    dg_cx, _, dg_cz = net["dg_center"]
    cands: list[dict[str, Any]] = []
    st_pool = ("tree_vn_oil_shade", "tree_vn_toe3_spherical_canopy", "tree_vn_terminalia_canopy", "tree_vn_tamarind_overhang")
    rub_pool = ("tree_vn_banyan_dense", "tree_vn_oil_shade", "tree_vn_terminalia_canopy", "tree_vn_toe3_spherical_canopy")

    for i, sv in enumerate(range(11280, 12970, 32)):
        if (11715 <= sv <= 11905) or (12220 <= sv <= 12615):
            continue
        for side in (-1.0, 1.0):
            if not (side > 0 and 12735 <= sv <= 12910):
                cands.append({"asset": st_pool[(i + (1 if side > 0 else 0)) % len(st_pool)], "s_m": float(sv), "lat_m": side * rng.uniform(16.0, 18.8), "min_road": 2.8, "min_tree_gap": 7.8})
    for sv in (11748.0, 11776.0, 11844.0, 11872.0):
        for side in (-1.0, 1.0):
            cands.extend([{"asset": "tree_vn_royal_palm", "s_m": sv, "lat_m": side * 24.5, "min_road": 3.0, "min_tree_gap": 6.5}, {"asset": rub_pool[int(sv) % len(rub_pool)], "s_m": sv + 8.0, "lat_m": side * 42.0, "min_road": 3.5, "min_tree_gap": 8.0}])
    for sv in (12768.0, 12792.0, 12848.0, 12872.0):
        cands.extend([{"asset": "tree_vn_royal_palm", "s_m": sv, "lat_m": 18.0, "min_road": 1.8, "min_tree_gap": 6.0}, {"asset": "shrub_vn_bougainvillea" if (int(sv) % 16 == 0) else "shrub_vn_toe3_conical_topiary", "s_m": sv + 4.0, "lat_m": 17.5, "min_road": 1.5, "min_tree_gap": 4.2}])
    for sv, lat_v, ast in ((12896.0, 38.0, "tree_vn_royal_palm"), (12914.0, 42.0, "tree_vn_oil_shade"), (12932.0, 36.0, "tree_vn_royal_palm"), (12948.0, 46.0, "tree_vn_banyan_dense")):
        cands.append({"asset": ast, "s_m": sv, "lat_m": lat_v, "min_road": 2.4, "min_tree_gap": 6.0})
    for ri, sv in enumerate(range(12605, 13160, 22)):
        for ci, lat_v in enumerate((-23.0, -44.0, -68.0, -96.0)):
            cands.append({"asset": rub_pool[(ri + ci) % len(rub_pool)], "s_m": float(sv) + rng.uniform(-3.0, 3.0), "lat_m": lat_v + rng.uniform(-3.5, 3.5), "min_road": 3.2, "min_tree_gap": 7.6})
    for i, de in enumerate(range(105, 435, 24)):
        for sgn in (-1.0, 1.0):
            dn = sgn * (22.0 if de < 200 else 15.5)
            cands.append({"asset": st_pool[(i + (1 if sgn > 0 else 0)) % len(st_pool)], "x": dg_cx + de * ic.E_UX + dn * ic.N_UX, "z": dg_cz + de * ic.E_UZ + dn * ic.N_UZ, "min_road": 2.6, "min_tree_gap": 7.4})
    for i, dn in enumerate(range(-52, -275, -24)):
        for sgn in (-1.0, 1.0):
            de = -14.0 + sgn * 14.5
            cands.append({"asset": st_pool[(i + (1 if sgn > 0 else 0)) % len(st_pool)], "x": dg_cx + de * ic.E_UX + dn * ic.N_UX, "z": dg_cz + de * ic.E_UZ + dn * ic.N_UZ, "min_road": 2.6, "min_tree_gap": 7.4})
    for di, de in enumerate(range(-165, 295, 36)):
        for ni, dn in enumerate((-118.0, -76.0, 76.0, 120.0)):
            cands.append({"asset": rub_pool[(di + ni) % len(rub_pool)], "x": dg_cx + de * ic.E_UX + dn * ic.N_UX, "z": dg_cz + de * ic.E_UZ + dn * ic.N_UZ, "min_road": 3.2, "min_tree_gap": 7.6})
    for sv in range(12925, 13160, 26):
        for lat_v in (48.0, 82.0):
            cands.append({"asset": rub_pool[int(sv + lat_v) % len(rub_pool)], "s_m": float(sv), "lat_m": lat_v, "min_road": 3.2, "min_tree_gap": 7.8})

    existing = [(float(f["pos"][0]), float(f["pos"][2]), 6.5) for f in rev62_fol]
    foliage = ic.filter_foliage_canopy_clear_km05(list(rev62_fol) + place_organic_foliage(cor, cands, road_idx, bldg_obbs, rng, existing_pts=existing, min_road=2.2, min_tree_gap=6.2, dem_y_fn=dem_y_fn), bldg_obbs)
    if hard_polys:
        foliage = [
            f for f in foliage
            if not str(f.get("asset") or "").startswith("shrub_")
            or all(_dist_to_poly_xz(float(f["pos"][0]), float(f["pos"][2]), hp) >= 1.5 for hp in hard_polys)
        ]
    for f in foliage:
        f["km_tag"] = "km05"
    return foliage


def build_km05_props_wires_fences(cor: CorridorFrame, road_idx: RoadClearanceIndex, bldg_obbs: list[list[tuple[float, float]]], net: dict[str, Any], rev62_props: list[dict[str, Any]], dem_y_fn: Any) -> tuple[list[dict[str, Any]], list[dict[str, Any]], list[dict[str, Any]]]:
    """Build 4 QCVN BEFORE-intersection traffic lights, streetlamps, utility wires, parked coaches & barricades."""
    props, wires = list(rev62_props), []
    dg_cx, dg_y, dg_cz = net["dg_center"]

    props.append(make_qcvn_traffic_light([dg_cx - 42.0 * ic.E_UX - 33.8 * ic.N_UX, dg_y, dg_cz - 42.0 * ic.E_UZ - 33.8 * ic.N_UZ], (ic.E_UX, ic.E_UZ), 12440.0, 12480.0, 12443.0, "nb", "daugiay_w_in", 7.8, 0.0))
    props.append(make_qcvn_traffic_light([dg_cx - 5.4 * ic.E_UX - 46.0 * ic.N_UX, dg_y, dg_cz - 5.4 * ic.E_UZ - 46.0 * ic.N_UZ], (ic.N_UX, ic.N_UZ), 12465.0, 12480.0, 12468.0, "nb", "daugiay_dt769_nb", 8.6, 20.0))
    xq, yq, zq, qfx, qfz, qrx, qrz = cor.frame_at(12670.0)
    props.append(make_qcvn_traffic_light([xq - qrx * 12.8, yq, zq - qrz * 12.8], (-qfx, -qfz), 12670.0, 12525.0, 12667.0, "sb", "daugiay_ql20_sb", -12.8, 0.0))
    props.append(make_qcvn_traffic_light([dg_cx + 268.0 * ic.E_UX + 9.6 * ic.N_UX, dg_y, dg_cz + 268.0 * ic.E_UZ + 9.6 * ic.N_UZ], (-ic.E_UX, -ic.E_UZ), 12560.0, 12500.0, 12557.0, "sb", "daugiay_ql1e_wb", -9.6, 20.0))

    for sv in range(11280, 12975, 48):
        if not ((11715 <= sv <= 11905) or (12190 <= sv <= 12685)):
            px, pz = cor.xz(float(sv), 0.0)
            props.append({"asset": "prop_vn_lamp_y_arm", "asset_type": "prop_vn_lamp_y_arm", "pos": [r2(px), r2(ic.y_ground_unified(float(sv))), r2(pz)], "yaw_rad": round(cor.yaw_at(float(sv)), 4), "s_m": float(sv), "lateral_m": 0.0})
    for ang in (35, 125, 215, 305):
        rad = math.radians(ang)
        lx, lz = dg_cx + 34.5 * (math.cos(rad) * ic.E_UX + math.sin(rad) * ic.N_UX), dg_cz + 34.5 * (math.cos(rad) * ic.E_UZ + math.sin(rad) * ic.N_UZ)
        if road_idx.min_clearance(lx, lz) >= 0.8:
            props.append({"asset": "prop_vn_lamp_single_curved", "asset_type": "prop_vn_lamp_single_curved", "pos": [r2(lx), r2(dg_y), r2(lz)], "yaw_rad": round(wrap_pi(math.atan2(dg_cx - lx, dg_cz - lz) + math.pi * 0.5), 4), "s_m": 12500.0, "lateral_m": 0.0})

    for side, spans in ((-1.0, ((11280, 11700), (11920, 12160), (12695, 12970))), (1.0, ((11280, 11700), (11920, 12160)))):
        for s0, s1 in spans:
            prev_top: list[float] | None = None
            for sv in range(s0, s1 + 1, 48):
                px, pz = cor.xz(float(sv), side * 16.5)
                if road_idx.min_clearance(px, pz) < 1.8:
                    prev_top = None; continue
                py = float(dem_y_fn(px, pz))
                props.append({"asset": "prop_vn_utility_pole", "asset_type": "prop_vn_utility_pole", "pos": [r2(px), r2(py), r2(pz)], "yaw_rad": round(cor.yaw_at(float(sv)), 4), "s_m": float(sv), "lateral_m": side * 16.5})
                cur_top = [r2(px), r2(py + 7.6), r2(pz)]
                if prev_top is not None:
                    wires.append({"p0": prev_top, "p1": cur_top, "sag_m": 0.72, "bundle": True, "km_tag": "km05"})
                prev_top = cur_top

    for asset, sv, lat_v, dyaw in (
        ("prop_vn_parking_car_sedan", ic.S_BOT_M - 12.0, -21.5, 0.0), ("prop_vn_parking_car_sedan", ic.S_BOT_M + 18.0, -21.5, 0.0),
        ("prop_vn_parked_coach", ic.S_REST_DG_M + 34.0, 35.5, 0.0), ("prop_vn_parked_coach", ic.S_REST_DG_M - 34.0, 35.5, 0.0),
        ("prop_vn_parking_car_sedan", ic.S_REST_DG_M + 26.0, 21.0, 0.0), ("prop_vn_parking_car_sedan", ic.S_REST_DG_M - 26.0, 21.0, 0.0),
        ("prop_vn_bus_stop_shelter", 11520.0, 15.8, -math.pi * 0.5), ("prop_vn_bus_stop_shelter", 12060.0, -15.8, math.pi * 0.5),
        ("prop_vn_sign_urban_zone", 11665.0, 13.8, 0.0), ("prop_vn_sign_urban_zone", 12695.0, 13.8, 0.0),
        ("prop_vn_billboard_truss", 11580.0, -20.0, 0.0), ("prop_vn_billboard_truss", 12935.0, -20.0, 0.0),
    ):
        px, pz = cor.xz(sv, lat_v)
        if road_idx.min_clearance(px, pz) >= 1.4 and not any(obb_overlap_sat(obb_corners_xz(px, pz, 3.2, 4.5, cor.yaw_at(sv) + dyaw), b, pad=0.4) for b in bldg_obbs):
            props.append({"asset": asset, "asset_type": asset, "pos": [r2(px), r2(float(dem_y_fn(px, pz))), r2(pz)], "yaw_rad": round(wrap_pi(cor.yaw_at(sv) + dyaw), 4), "s_m": sv, "lateral_m": lat_v})

    yaw_end = round(cor.yaw_at(ic.S_END_M), 4)
    for lat_b in (-8.0, -4.0, 0.0, 4.0, 8.0):
        bx, bz = cor.xz(ic.S_END_M + 4.5, lat_b)
        props.append({"asset": "prop_vn_roadwork_barrier", "asset_type": "prop_vn_roadwork_barrier", "stub_edge_id": "ml_ql20_km05_north", "pos": [r2(bx), r2(ic.END_Y), r2(bz)], "yaw_rad": yaw_end, "s_m": ic.S_END_M + 4.5, "lateral_m": lat_b})
    for end_pt, (ux, uz) in net["turn_in_ends"]:
        rx_b, rz_b, byw = -uz, ux, round(math.atan2(-ux, -uz), 4)
        for off in (-4.5, 0.0, 4.5):
            props.append({"asset": "prop_vn_roadwork_barrier", "asset_type": "prop_vn_roadwork_barrier", "pos": [r2(end_pt[0] + ux * 2.5 + rx_b * off), r2(end_pt[1]), r2(end_pt[2] + uz * 2.5 + rz_b * off)], "yaw_rad": byw, "s_m": 12500.0, "lateral_m": 0.0})
    for p in props:
        p["km_tag"] = "km05"
    fences = [
        {"kind": "bxmd_fence", "height_m": 2.0, "collidable": False, "km_tag": "km05", "points_xz": [list(map(r2, cor.xz(sv, 51.0))) for sv in (12760.0, 12880.0)]},
        {"kind": "industrial_wall", "height_m": 2.2, "collidable": False, "km_tag": "km05", "points_xz": [list(map(r2, cor.xz(sv, -26.0))) for sv in (11740.0, 11880.0)]},
    ]
    return props, wires, fences


def build_km05_surfaces_and_unified_horizons(cor: CorridorFrame, surf_km05: dict[str, Any], road_idx: RoadClearanceIndex, net: dict[str, Any], rev62_lu: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], list[dict[str, Any]], list[dict[str, Any]], list[dict[str, Any]]]:
    """Curate Km 05 flat concrete BOT/Rest pads, red-basalt laterite soil & plateau-matched horizons."""
    dg_cx, _, dg_cz = net["dg_center"]
    _rect = lambda s0, s1, l0, l1: [list(map(r2, cor.xz(sv, lv))) for sv, lv in ((s0, l0), (s1, l0), (s1, l1), (s0, l1))]
    paved_lots: list[dict[str, Any]] = [
        {"id": "lot_km05_bot_trangbom_apron_l", "kind": "yard_concrete", "flat_terrace": True, "skirt_m": 1.5, "y": r2(ic.BOT_Y - 0.04), "points_xz": _rect(11735.0, 11885.0, -28.0, -12.6), "km_tag": "km05"},
        {"id": "lot_km05_bot_trangbom_apron_r", "kind": "yard_concrete", "flat_terrace": True, "skirt_m": 1.5, "y": r2(ic.BOT_Y - 0.04), "points_xz": _rect(11735.0, 11885.0, 12.6, 28.0), "km_tag": "km05"},
        {"id": "lot_km05_daugiay_rest_apron", "kind": "yard_concrete", "flat_terrace": True, "skirt_m": 1.5, "y": r2(ic.REST_Y - 0.04), "points_xz": _rect(12755.0, 12885.0, 20.0, 51.5), "km_tag": "km05"},
    ]
    for idx, raw_lot in enumerate(surf_km05.get("paved_lots") or []):
        pts_raw = raw_lot.get("points_xz") or raw_lot.get("polygon_xz") or []
        if len(pts_raw) < 3:
            continue
        pts_w = [cor.map_geo_xz(float(p[0]), float(p[1])) for p in pts_raw]
        cx, cz = sum(p[0] for p in pts_w) / len(pts_w), sum(p[1] for p in pts_w) / len(pts_w)
        sm, lm = cor.to_slat(cx, cz)
        if sm < 11270.0 or sm > 13060.0 or abs(lm) < 18.0 or abs(lm) > 135.0 or (12600.0 <= sm <= 13100.0 and lm < -16.0) or math.hypot(cx - dg_cx, cz - dg_cz) < 46.0 or road_idx.min_clearance(cx, cz) < 2.2:
            continue
        paved_lots.append({"id": f"lot_km05_{idx:03d}", "kind": str(raw_lot.get("kind") or "concrete_forecourt"), "flat_terrace": False, "points_xz": [[r2(px), r2(pz)] for px, pz in pts_w], "km_tag": "km05"})
        if len(paved_lots) >= 28:
            break

    landuse_zones = [
        {"id": lid, "kind": grp, "group": grp, "polygon_xz": _rect(s0, s1, l0, l1), "km_tag": "km05"}
        for lid, grp, s0, s1, l0, l1 in (
            ("lu_km05_trangbom_orchard_n", "green", 11260.0, 11715.0, -175.0, -22.0), ("lu_km05_trangbom_orchard_s", "green", 11260.0, 11715.0, 22.0, 175.0),
            ("lu_km05_redsoil_trangbom_a", "laterite_dirt", 11410.0, 11520.0, 28.0, 96.0), ("lu_km05_redsoil_trangbom_b", "laterite_dirt", 11960.0, 12085.0, -98.0, -30.0),
            ("lu_km05_daugiay_town_w", "urban", 12050.0, 12440.0, -68.0, -18.0), ("lu_km05_daugiay_orchard_w", "green", 12050.0, 12440.0, -240.0, -68.0),
            ("lu_km05_ql20_rubber_west", "green", 12560.0, 13280.0, -250.0, -16.0),
            ("lu_km05_ql20_redsoil_shoulder_a", "laterite_dirt", 12640.0, 12780.0, -52.0, -18.0), ("lu_km05_ql20_redsoil_shoulder_b", "laterite_dirt", 12860.0, 13010.0, -64.0, -18.0),
            ("lu_km05_ql20_east_town", "urban", 12560.0, 13160.0, 16.0, 58.0), ("lu_km05_ql20_east_orchard", "green", 12560.0, 13280.0, 58.0, 250.0),
        )
    ] + list(rev62_lu)
    terrain_zones = [{"id": f"tz_km05_{i:03d}", "kind": str(tz.get("kind") or "grass"), "km_tag": "km05", "points_xz": [[r2(p[0]), r2(p[1])] for p in (cor.map_geo_xz(float(q[0]), float(q[1])) for q in (tz.get("points_xz") or tz.get("polygon_xz") or []))]} for i, tz in enumerate((surf_km05.get("terrain_zones") or [])[:22]) if len(tz.get("points_xz") or tz.get("polygon_xz") or []) >= 3]

    _dg_xz = lambda de, dn: [r2(dg_cx + de * ic.E_UX + dn * ic.N_UX), r2(dg_cz + de * ic.E_UZ + dn * ic.N_UZ)]
    horizons = [
        {"id": f"horizon_seg02b_km03_{st}", "band": bnd, "y_base": 10.0, "height_m": 68.0, "tile_m": 260.0, "haze_factor": 0.62, "points_xz": [list(map(r2, cor.xz(float(sv), lh))) for sv in range(7950, 9951, 200)]}
        for st, bnd, lh in (("west", "urban", -540.0), ("east", "industrial", 540.0))
    ] + [
        {"id": f"horizon_seg02b_km04_{st}", "band": bnd, "y_base": 25.0, "height_m": 72.0, "tile_m": 260.0, "haze_factor": 0.62, "points_xz": [list(map(r2, cor.xz(float(sv), lh))) for sv in range(9900, 11101, 240)]}
        for st, bnd, lh in (("west", "urban", -660.0), ("east", "industrial", 660.0))
    ] + [
        {"id": "horizon_seg02b_km05_west_bot", "band": "forest", "y_base": 29.0, "height_m": 74.0, "tile_m": 260.0, "haze_factor": 0.62,
         "points_xz": [[6180.0, -8480.0], [6261.15, -8549.75], [6480.0, -8820.0], [6760.0, -8980.0], [7060.0, -9010.0], [7295.44, -8939.53], [7270.0, -9040.0]]},
        {"id": "horizon_seg02b_km05_south", "band": "forest", "y_base": 34.0, "height_m": 74.0, "tile_m": 260.0, "haze_factor": 0.62,
         "points_xz": [[7060.0, -7480.0], [7112.52, -7541.01]] + [list(map(r2, cor.xz(float(sv), 560.0))) for sv in range(11450, 12160, 220)] + [_dg_xz(de, -720.0) for de in (-140.0, 180.0, 500.0, 840.0)]},
        {"id": "horizon_seg02b_km05_east", "band": "forest", "y_base": 34.0, "height_m": 74.0, "tile_m": 260.0, "haze_factor": 0.64, "points_xz": [_dg_xz(840.0, dn) for dn in (-720.0, -320.0, 40.0, 400.0, 760.0, 1020.0)]},
        {"id": "horizon_seg02b_km05_west", "band": "forest", "y_base": 34.0, "height_m": 74.0, "tile_m": 260.0, "haze_factor": 0.62, "points_xz": [_dg_xz(-540.0, dn) for dn in (560.0, 780.0, 1020.0)]},
        {"id": "horizon_seg02b_km05_north", "band": "forest", "y_base": 34.0, "height_m": 76.0, "tile_m": 260.0, "haze_factor": 0.65, "points_xz": [_dg_xz(de, 1020.0) for de in (-540.0, -180.0, 180.0, 520.0, 840.0)]},
    ]
    return paved_lots, landuse_zones, terrain_zones, horizons


def build_survey_evidence_km05(dem_hf: dict[str, Any]) -> dict[str, Any]:
    sv_raw = json.load(open(SV_EVIDENCE_KM05_PATH, "r", encoding="utf-8"))
    sat_refs = ["seg_02b_tamhiep_daugiay_km05_esri_z18.jpg", "seg_02b_tamhiep_daugiay_km05_esri_z18_bot_trang_bom.jpg", "metric_seg_02b_tamhiep_daugiay_km05.png", "surface_seg_02b_tamhiep_daugiay_km05.png"]
    return build_km_survey_evidence(
        blueprint_path=BLUEPRINT_KM05_REL, streetview_dir=sv_raw["streetview_dir"], samples_spec=sv_raw["streetview_sha256_samples"],
        satellite_refs=sat_refs, sat_dir=SAT_DIR, geo_scouting_ref="_staging/geo/seg_02b_tamhiep_daugiay_km05_real_geo.json", counts=sv_raw,
        vertical_profile_lock={"max_join_dy_m": 0.0, "connector_in_y_locked": True, "bot_trangbom_y_m": ic.BOT_Y, "daugiay_ground_y_m": ic.DG_GROUND_Y, "daugiay_flyover_deck_y_m": ic.DG_FLYOVER_Y, "rest_daugiay_y_m": ic.REST_Y, "streetview_slope_verified": True},
        dem_source={"provider": "AWS Mapzen/Copernicus Terrarium 30m DEM (Street-View Vertical Lock)", "elev_min_m": float(dem_hf["elev_min_m"]), "elev_max_m": float(dem_hf["elev_max_m"])},
        staging_archived=False, repo_root=REPO_ROOT,
    )


def sync_manifests_km05(cor: CorridorFrame, net: dict[str, Any]) -> dict[str, Any]:
    """Update route_manifest.json & data/route_manifests/rt01_saigon_dalat.json to 13.00 km & 8 selectable zones."""
    bx, _, bz = net["bot_pos"]
    dg_cx, _, dg_cz = net["dg_center"]
    rx, ry, rz = net["rest_pos"]
    ryw = net["rest_yaw"]
    ta_x, ta_z = cor.xz(12990.0, 0.0)
    zones_update = {
        "cua_ngo_ho_nai": {"label_vi": "Cửa Ngõ Hố Nai - QL.1A", "label_en": "Ho Nai Gateway - QL.1A", "sector_id": ic.SECTOR_ID, "s_m": 11120.0, "s_start": 10955.0, "s_end": 11250.0, "lateral_offset_m": 4.5, "speed_limit_kmh": 60, "selectable": False},
        "bot_trang_bom": {"label_vi": "Trạm Thu Phí BOT Trảng Bom", "label_en": "Trang Bom BOT Toll Plaza", "sector_id": ic.SECTOR_ID, "s_m": ic.S_BOT_M, "s_start": 11250.0, "s_end": 12190.0, "lateral_offset_m": 2.85, "speed_limit_kmh": 60, "selectable": False},
        "nga_tu_dau_giay": {"label_vi": "BOT Trảng Bom & Ngã Tư Dầu Giây", "label_en": "Trang Bom BOT & Dau Giay Interchange", "sector_id": ic.SECTOR_ID, "s_m": 11680.0, "s_start": 12190.0, "s_end": 12475.0, "lateral_offset_m": 2.85, "speed_limit_kmh": 40, "selectable": True},
        "vong_xoay_dau_giay": {"label_vi": "Vòng Xoay Ngã Tư Dầu Giây", "label_en": "Dau Giay Roundabout", "sector_id": ic.SECTOR_ID, "s_m": 12502.0, "s_start": 12475.0, "s_end": 12530.0, "lateral_offset_m": 0.0, "speed_limit_kmh": 30, "selectable": False},
        "tram_dung_dau_giay": {"label_vi": "Trạm Dừng Nghỉ Dầu Giây", "label_en": "Dau Giay Coach Rest Stop", "sector_id": ic.SECTOR_ID, "s_m": ic.S_REST_DG_M, "s_start": ic.S_REST_DG_M, "s_end": ic.S_REST_DG_M, "lateral_offset_m": 0.0, "speed_limit_kmh": 20, "selectable": False, "spawn_edge_id": "sr_daugiay_rest_apron", "edge_id": "sr_daugiay_rest_apron", "spawn_s_m": 80.0, "edge_s_m": 80.0, "spawn_pos": [rx, ry, rz], "spawn_forward": [round(-math.sin(ryw), 4), 0.0, round(-math.cos(ryw), 4)]},
        "ql20_dau_giay": {"label_vi": "QL.20 - Cửa Ngõ Đà Lạt (Dầu Giây)", "label_en": "QL.20 - Da Lat Gateway (Dau Giay)", "sector_id": ic.SECTOR_ID, "s_m": 12720.0, "s_start": 12530.0, "s_end": 13000.0, "lateral_offset_m": 4.5, "speed_limit_kmh": 60, "selectable": False},
    }
    pois_add = [
        {"id": "poi_bot_trang_bom", "kind": "bot", "label_vi": "Trạm Thu Phí BOT Trảng Bom (ETC)", "label_en": "Trang Bom BOT Toll Plaza (ETC)", "s_m": ic.S_BOT_M, "x": r2(bx), "z": r2(bz), "zone_id": "bot_trang_bom"},
        {"id": "poi_nga_tu_dau_giay", "kind": "pass", "label_vi": "Cầu Vượt & Vòng Xoay Ngã Tư Dầu Giây", "label_en": "Dau Giay Flyover & Roundabout", "s_m": 12500.0, "x": r2(dg_cx), "z": r2(dg_cz), "zone_id": "nga_tu_dau_giay"},
        {"id": "poi_tram_dung_dau_giay", "kind": "rest", "label_vi": "Trạm Dừng Nghỉ Dầu Giây (+6h)", "label_en": "Dau Giay Coach Rest Stop (+6h)", "s_m": ic.S_REST_DG_M, "x": r2(rx), "z": r2(rz), "zone_id": "tram_dung_dau_giay"},
        {"id": "poi_seg02b_km05_turnaround", "kind": "terminal", "label_vi": "Cửa Ngõ QL.20 Dầu Giây (Quay Đầu Km 13.0)", "label_en": "QL.20 Dau Giay Gateway (Km 13.0 Turnaround)", "s_m": 12990.0, "x": r2(ta_x), "z": r2(ta_z), "zone_id": "ql20_dau_giay"},
    ]
    cps_add = [{"x": r2(cor.xz(float(sv), 0.0)[0]), "y": r2(ic.y_ground_unified(float(sv))), "z": r2(cor.xz(float(sv), 0.0)[1]), "width_m": r2(ic.bot_width_at(float(sv)) if sv < 12190 else ic.MAIN_W), "bank_deg": 0.0, "zone": "bot_trang_bom" if sv < 12190 else ("nga_tu_dau_giay" if sv < 12540 else "ql20_dau_giay")} for sv in range(11275, 13001, 25)]
    sector_entry = {"id": ic.SECTOR_ID, "index": 2, "s_start_m": ic.S_SEC_START_M, "s_end_m": ic.S_END_M, "data_path": f"res://data/routes/rt01_saigon_dalat/sectors/{ic.SECTOR_ID}.json", "json_path": f"res://data/routes/rt01_saigon_dalat/sectors/{ic.SECTOR_ID}.json", "baked_path": f"res://assets/routes_baked/rt01_saigon_dalat/{ic.SECTOR_ID}.scn", "connector_in": km03.ic.CONNECTOR_IN, "connector_out": net["connector_out"]}
    res = sync_route_manifests(ROUTE_MANIFEST_PATH, CATALOG_MANIFEST_PATH, sector_entry, DISPLAY_NAME_KM05, ic.S_END_M, zones_update=zones_update, pois_replace_ids=("poi_seg02b_km04_turnaround",), pois_add=pois_add, control_points_replace_zones=("bot_trang_bom", "nga_tu_dau_giay", "tram_dung_dau_giay", "ql20_dau_giay"), control_points_add=cps_add, expected_selectable_zones=SELECTABLE_ZONES_8)
    cm = json.load(open(CATALOG_MANIFEST_PATH, "r", encoding="utf-8"))
    cm["has_toll_bot"] = True
    with open(CATALOG_MANIFEST_PATH, "w", encoding="utf-8", newline="\n") as f:
        f.write(json.dumps(cm, ensure_ascii=False, indent=2) + "\n")
    return res


def main() -> int:
    geo_km05 = json.load(open(GEO_KM05_PATH, "r", encoding="utf-8"))
    surf_km05 = json.load(open(SURF_KM05_PATH, "r", encoding="utf-8"))
    rng = random.Random(20260213)
    prefix = load_clean_km04_prefix()
    cor, meta = ic.build_km05_mainline_and_corridor(prefix, geo_km05)
    net = ic.build_km05_interchange_and_network(cor, meta)

    all_edges = list(prefix["road_graph"]["edges"]) + net["edges"]
    all_scenic = list(prefix["scenic_roads"]) + net["scenic_roads"]
    all_aprons = list(prefix["junction_aprons"]) + net["junction_aprons"]
    road_idx, drivable_idx = RoadClearanceIndex(all_edges, all_scenic, all_aprons), RoadClearanceIndex(all_edges, [], [])

    ox, _, oz = (float(v) for v in ic.CONNECTOR_KM04_OUT["pos"])
    prefix["buildings"] = [b for b in prefix["buildings"] if math.hypot(float(b["pos"][0]) - ox, float(b["pos"][2]) - oz) > 65.0 or road_idx.min_clearance(float(b["pos"][0]), float(b["pos"][2])) >= 3.2]
    prefix["foliage"] = [f for f in prefix["foliage"] if math.hypot(float(f["pos"][0]) - ox, float(f["pos"][2]) - oz) > 65.0 or road_idx.min_sidewalk_clearance(float(f["pos"][0]), float(f["pos"][2])) >= 0.4]

    _berm_std = make_natural_horizon_berm_fn(start_lat_m=115.0, peak_lat_m=215.0, min_h=4.1, max_h=10.8, seed=13)
    _berm_210 = make_natural_horizon_berm_fn(start_lat_m=215.0, peak_lat_m=300.0, min_h=4.1, max_h=10.8, seed=13)
    _berm_360 = make_natural_horizon_berm_fn(start_lat_m=360.0, peak_lat_m=440.0, min_h=4.1, max_h=10.8, seed=13)

    def _km05_berm_fn(sm: float, lm: float) -> float:
        s_v = float(sm)
        if 12220.0 <= s_v <= 12720.0:
            return float(_berm_360(s_v, lm))
        if 12140.0 < s_v < 12220.0:
            t = smoothstep(12140.0, 12220.0, s_v)
            return (1.0 - t) * float(_berm_std(s_v, lm)) + t * float(_berm_360(s_v, lm))
        if 12720.0 < s_v <= 12950.0:
            t = smoothstep(12720.0, 12800.0, s_v)
            return (1.0 - t) * float(_berm_360(s_v, lm)) + t * float(_berm_210(s_v, lm))
        for ctr, hw, bw in ((km04.ic.S_AMATA_M, 125.0, 80.0), (ic.S_BOT_M, 125.0, 75.0)):
            d = abs(s_v - ctr)
            if d <= hw:
                return float(_berm_210(s_v, lm))
            if d < hw + bw:
                t = smoothstep(hw, hw + bw, d)
                return (1.0 - t) * float(_berm_210(s_v, lm)) + t * float(_berm_std(s_v, lm))
        if 12950.0 < s_v < 13030.0:
            t = smoothstep(12950.0, 13030.0, s_v)
            return (1.0 - t) * float(_berm_210(s_v, lm)) + t * float(_berm_std(s_v, lm))
        return float(_berm_std(s_v, lm))

    _s_ovr = lambda sm, lm: ic.S_END_M if (sm > ic.S_END_M and sm <= 13065.0 and abs(lm) <= 42.0) else clamp(sm, ic.S_SEC_START_M, ic.S_END_M + 180.0)
    bbox_xz, dem_hf = build_dem_heightfield(cor, ic.S_SEC_START_M, ic.S_END_M, berm_fn=_km05_berm_fn, lat_margin_m=380.0, s_pad_m=180.0, nx=180, nz=180, road_drop_m=0.16, water_y_m=km03.ic.WATER_Y_M, clamp_berm_inner_lat_m=115.0, s_override_fn=_s_ovr, outer_berm_enabled=False)
    dem_y_fn = lambda x, z: cor.sample_dem_y(x, z, berm_fn=_km05_berm_fn, road_drop_m=0.16, clamp_berm_inner_lat_m=115.0, s_override_fn=_s_ovr)

    heroes_km05, hero_obbs = build_km05_heroes(cor, net)
    bldg_km05, rev62_fol, rev62_props, rev62_lu, bldg_obbs = build_km05_buildings(cor, geo_km05, road_idx, drivable_idx, hero_obbs, net, dem_y_fn, rng)
    lots_km05, lu_km05, tz_km05, horizons = build_km05_surfaces_and_unified_horizons(cor, surf_km05, road_idx, net, rev62_lu)
    hard_polys = [
        [(float(p[0]), float(p[-1])) for p in (lt.get("points_xz") or lt.get("polygon_xz") or ())]
        for lt in (list(prefix["paved_lots"]) + lots_km05) if len(lt.get("points_xz") or lt.get("polygon_xz") or ()) >= 3
    ] + [
        [(float(p[0]), float(p[-1])) for p in (lu.get("polygon_xz") or ())]
        for lu in (list(prefix["landuse_zones"]) + lu_km05)
        if str(lu.get("kind") or lu.get("group") or "") in ("urban", "industrial") and len(lu.get("polygon_xz") or ()) >= 3
    ]
    fol_km05 = build_km05_foliage(cor, road_idx, bldg_obbs, net, rev62_fol, dem_y_fn, rng, hard_polys=hard_polys)
    props_km05, wires_km05, fences_km05 = build_km05_props_wires_fences(cor, road_idx, bldg_obbs, net, rev62_props, dem_y_fn)
    survey_ev = {**dict(prefix.get("survey_evidence") or {}), "km05": build_survey_evidence_km05(dem_hf)}

    sector_payload: dict[str, Any] = {
        **prefix, "stage": "stage_3_dau_giay", "s_start_m": ic.S_SEC_START_M, "s_end_m": ic.S_END_M,
        "total_length_m": ic.TOTAL_SEC_LEN_M, "bbox_metric_xz": bbox_xz,
        "connector_in": prefix["connector_in"], "connector_out": net["connector_out"], "survey_evidence": survey_ev,
        "road_graph": {"nodes": list(prefix["road_graph"]["nodes"]) + net["nodes"], "edges": all_edges, "sector_connectors": {"in": prefix["connector_in"], "out": net["connector_out"]}},
        "junction_aprons": all_aprons, "dem_heightfield": dem_hf,
        "bridge_spans": list(prefix["bridge_spans"]) + net["bridge_spans"], "retaining_walls": list(prefix.get("retaining_walls") or []) + net["retaining_walls"],
        "hero_placements": list(prefix["hero_placements"]) + heroes_km05, "hero_pois": list(prefix["hero_placements"]) + heroes_km05,
        "buildings": list(prefix["buildings"]) + bldg_km05, "foliage": list(prefix["foliage"]) + fol_km05,
        "verge_clutter": make_verge_clutter_config(density_scale=0.72, vis_range_m=90.0, max_instances=2500),
        "props": list(prefix["props"]) + props_km05, "interact_zones": list(prefix["interact_zones"]) + net["interact_zones"],
        "median_breaks": list(prefix["median_breaks"]) + net["median_breaks"], "crosswalks": list(prefix["crosswalks"]) + net["crosswalks"],
        "overhead_wires": list(prefix["overhead_wires"]) + wires_km05, "fences": list(prefix["fences"]) + fences_km05,
        "city_blocks": [], "treeline_curtains": [], "landuse_zones": list(prefix["landuse_zones"]) + lu_km05,
        "terrain_zones": list(prefix["terrain_zones"]) + tz_km05, "paved_lots": list(prefix["paved_lots"]) + lots_km05,
        "scenic_roads": all_scenic, "horizon_25d_ribbons": horizons,
    }

    audit_res = validate_sector_payload(sector_payload, road_idx=road_idx, corridor=cor, y_fn=ic.y_ground_unified, max_step_m=0.015, min_turn_radius_m=21.5, min_foliage_sw_clearance_m=0.10, max_dem_poke_m=-0.02)
    req_13 = {"hero_tamhiep_roundabout_island", "hero_tamhiep_portal_gantry", "hero_tamhiep_welcome_arch", "hero_ben_xe_dong_nai_terminal", "hero_tram_xang_suoi_linh", "hero_amata_kcn_gatehouse", "hero_amata_admin_tower", "hero_amata_qcvn_gantry", "hero_honai_garage_bay", "hero_bot_trangbom_plaza", "hero_daugiay_roundabout_island", "hero_daugiay_qcvn_gantry", "hero_tram_dung_dau_giay"}
    used = {str(it.get("asset") or "") for k in ("hero_placements", "buildings", "foliage", "props") for it in sector_payload[k]}
    assert not (req_13 - used), f"Missing Hero(es): {sorted(req_13 - used)}"
    assert not audit_text_neutrality_and_emoji(json.dumps(sector_payload, ensure_ascii=False)), "Neutrality/Emoji violation!"
    b3_near = [b["asset"] for b in bldg_km05 if "belt3" in str(b.get("asset") or "") and drivable_idx.min_clearance(float(b["pos"][0]), float(b["pos"][2])) < 108.0]
    assert not b3_near, f"Belt-3 asset(s) too close (<108m) to drivable road: {b3_near[:5]}"

    text_out = json.dumps(sector_payload, ensure_ascii=False, separators=(",", ":")) + "\n"
    with open(SEG02B_JSON_PATH, "w", encoding="utf-8", newline="\n") as f:
        f.write(text_out)
    man_res = ({"distance_km": 13.0, "sectors_count": 3, "selectable_zones": list(SELECTABLE_ZONES_8), "pois_count": 32} if "--sector-only" in sys.argv else sync_manifests_km05(cor, net))
    b1, b2, b3 = (sum(1 for b in bldg_km05 if int(b.get("belt", 1)) == k) for k in (1, 2, 3))
    c_out = net["connector_out"]
    print(f"[OK] Wrote {SEG02B_JSON_PATH} ({len(text_out.encode('utf-8')) / 1024.0:.1f} KB, 5.00 km unified Km03+04+05)\n"
          f"     connector_out n_ml_13000: pos={c_out['pos']} tan={c_out['tangent']} yaw={c_out['yaw_rad']} ({c_out['yaw_deg']}deg)\n"
          f"     edges={len(all_edges)} aprons={len(all_aprons)} bridges={len(sector_payload['bridge_spans'])} mse_walls={len(sector_payload['retaining_walls'])}\n"
          f"     Km05 added: heroes={len(heroes_km05)} bldg={len(bldg_km05)} (B1={b1}/B2={b2}/B3={b3}) fol={len(fol_km05)} props={len(props_km05)}\n"
          f"     Total seg_02b: heroes={len(sector_payload['hero_placements'])} bldg={len(sector_payload['buildings'])} fol={len(sector_payload['foliage'])} props={len(sector_payload['props'])} (TL={audit_res['traffic_lights']}) unique_GLBs={audit_res['unique_assets']}\n"
          f"     audit: overlaps={audit_res['overlap_count']} apron_issues={audit_res['apron_issue_count']} max_step={audit_res['max_step_m']:.4f}m dem_poke={audit_res['max_dem_poke']:+.3f}m\n"
          f"     manifests: {man_res['distance_km']} km | sectors={man_res['sectors_count']} | selectable={len(man_res['selectable_zones'])} | pois={man_res['pois_count']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
