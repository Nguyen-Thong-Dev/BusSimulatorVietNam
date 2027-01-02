#!/usr/bin/env python3
"""Stage D Builder — seg_05_deo_baoloc Km 01: TT. Da M'ri -> Cau Da M'Re -> Chan Deo Bao Loc (v0.2.28, BSVN-047).

Opens Sector 6 (index 5, s = 22,920 -> 24,580 m, +1.66 km; rt01_saigon_dalat = 24.58 km) flush on n_ml_22920:
  - Retires temporary seg_04 Km 03 frontier turnaround while preserving n_ml_22920 100% bit-for-bit
  - TT. Da M'ri contiguous shophouses, durian stalls, Overture footprints, orchards & 3 Fishbone side roads
  - LIVE Fuel Station (fuel_damri_ql20 / tram_xang_damri) + Cau Da M'Re over Suoi Da M'Re (218.0 m)
  - Selectable Spawn Zone #15 deo_baoloc_foot (s = 24,040 m) + LIVE Rest Bay rest_chan_deo_baoloc (+6h)
  - Iconic QCVN Gateway hero_baoloc_foot_gateway_gantry (+Z facing uphill drivers)
  - Opening Deo Bao Loc Climb (+6.6..+7.55%, pass_2lane, wet basalt cliffs, concrete buttresses,
    rainforest giants, macro jungle carpets, 2 Open Valley Vistas, valley_mist_layers & 12 3D ridge massifs)
  - Zero spatial clips/floats via corridor_kit.spatial_solver (v0227_spatial_verified=True) & 0 pole/wire issues.
"""

from __future__ import annotations

import json, math, os, random, sys
from typing import Any

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
PIPELINE_DIR = os.path.abspath(os.path.join(SCRIPT_DIR, ".."))
REPO_ROOT = os.path.abspath(os.path.join(PIPELINE_DIR, "..", ".."))
for _p in (PIPELINE_DIR, SCRIPT_DIR):
    if _p not in sys.path: sys.path.insert(0, _p)

import build_seg05_km01_corridor as k1c
import v0218_pole_wire_overhaul as v0218
from corridor_kit.asset_bounds import load_catalog_true_aabbs
from corridor_kit.clearance import RoadClearanceIndex, obb_corners_xz, obb_overlap_sat, point_in_polygon_xz
from corridor_kit.geometry import CorridorFrame, clamp, r2, wrap_pi
from corridor_kit.json_format import dump_compact_route_json, write_compact_route_json
from corridor_kit.packaging import _atomic_write_json, audit_text_neutrality_and_emoji, build_km_survey_evidence, load_sector_prefix_and_strip_frontier, sync_route_manifests, validate_sector_payload
from corridor_kit.scenery import BELT23_FOOTPRINTS, VN_CAR_TINTS, VN_COACH_TINTS, VN_TRUCK_TINTS, build_open_lot_horizon_breakers, build_synced_pole_wire_run, fill_belt1_contiguous_frontage, fill_belt23_sightlines, make_verge_clutter_config, place_organic_foliage, place_real_footprints, scatter_vn_street_clutter
from corridor_kit.spatial_solver import audit_sector_spatial, load_catalog_aabbs_3d, solve_sector_spatial
from v024_seg01_seamless.junction_builder import sample_edge_3d

GEO_PATH = os.path.join(REPO_ROOT, "_staging", "geo", "seg_05_deo_baoloc_km01_real_geo.json")
SURF_PATH = os.path.join(REPO_ROOT, "_staging", "geo", "seg_05_km01_surface_proposals.json")
SV_EV_PATH = os.path.join(REPO_ROOT, "_staging", "geo", "seg_05_km01_sv_evidence.json")
SAT_DIR = os.path.join(REPO_ROOT, "_staging", "geo", "satellite")
BLUEPRINT_REL = "docs/studio/blueprints/seg_05_km01_streetview_blueprint.md"

SEG04_JSON_PATH = os.path.join(REPO_ROOT, "data", "routes", "rt01_saigon_dalat", "sectors", "seg_04_tanphu_madagui.json")
SEG05_JSON_PATH = os.path.join(REPO_ROOT, "data", "routes", "rt01_saigon_dalat", "sectors", "seg_05_deo_baoloc.json")
ROUTE_MANIFEST_PATH = os.path.join(REPO_ROOT, "data", "routes", "rt01_saigon_dalat", "route_manifest.json")
CATALOG_MANIFEST_PATH = os.path.join(REPO_ROOT, "data", "route_manifests", "rt01_saigon_dalat.json")

DISPLAY_NAME_VI = "TP.HCM -> Dầu Giây -> Tân Phú -> Đèo Chuối -> Chân Đèo Bảo Lộc"
DISPLAY_NAME_EN = "HCMC -> Dau Giay -> Tan Phu -> Deo Chuoi -> Bao Loc Pass Foot"
SELECTABLE_ZONES_15 = ("bxmd_moi", "kcn_binh_an", "cau_song_dong_nai", "cau_vuot_vung_tau", "kcn_bien_hoa_seg02", "ham_chui_tam_hiep", "nga_tu_amata", "nga_tu_dau_giay", "pho_cho_kiem_tan", "cau_la_nga", "da_ba_chong", "tt_tan_phu", "madagui", "deo_chuoi", "deo_baoloc_foot")

ASSET_FOOTPRINTS: dict[str, tuple[float, float]] = {
    **BELT23_FOOTPRINTS,
    "hero_kiem_tan_fuel_station": (18.1, 13.1), "hero_baoloc_foot_rest_station": (26.0, 11.0), "hero_baoloc_foot_gateway_gantry": (18.0, 2.2),
    "kit_vn_baoloc_wet_basalt_cliff": (20.0, 7.5), "kit_vn_pass_concrete_buttress_wall": (18.0, 3.8), "kit_vn_pass_gabion_retaining_wall": (16.0, 3.2), "kit_vn_pass_rock_cut_cliff": (18.0, 7.5),
    "tree_vn_baoloc_rainforest_giant": (13.0, 13.0), "forest_vn_baoloc_ridge_massif": (140.0, 85.0), "forest_vn_macro_jungle_carpet": (42.0, 36.0),
    "shrub_vn_pass_verge_ferns_strip": (9.5, 2.6), "foliage_vn_wild_banana_slope_clump": (6.8, 5.2), "forest_vn_belt3_canopy_strip": (48.0, 22.0),
    "kit_vn_ql20_shophouse_row_a": (20.1, 9.1), "kit_vn_ql20_shophouse_row_b": (22.1, 9.1), "kit_vn_ql20_fruit_stall_canopy": (8.1, 4.9),
    "hero_ql20_hammock_cafe_stall": (16.1, 10.0), "kit_vn_shophouse_row_4u_low": (24.1, 11.0), "kit_vn_shophouse_row_3u_a": (21.1, 12.0),
    "kit_vn_shophouse_row_3u_b": (22.1, 12.0), "kit_toe3_bon_nuoc_shophouse_3f": (8.2, 12.1),
    "kit_vn_granite_boulder_cluster": (26.0, 18.0), "prop_vn_durian_fruit_stall": (6.4, 4.2), "prop_vn_sidewalk_awning_stall": (3.8, 2.4), "prop_vn_motorbike_row": (3.2, 2.2),
    "prop_vn_pass_convex_mirror": (1.0, 0.7), "prop_vn_pass_chevron_sign": (1.5, 0.4), "prop_vn_pass_slope_sign_set": (2.7, 0.5),
    "tree_vn_orchard_durian_rambutan": (8.5, 8.6), "forest_vn_orchard_grove_3t": (17.1, 10.1),
    "traffic_vn_coach_45": (2.72, 12.0), "traffic_vn_suv_pickup": (2.08, 5.49), "traffic_vn_sedan": (1.99, 4.63),
    "traffic_vn_box_truck": (2.35, 6.92), "traffic_vn_flatbed_truck": (2.47, 8.43),
}
STAGE23A_REQUIRED = {"kit_vn_baoloc_wet_basalt_cliff", "kit_vn_pass_concrete_buttress_wall", "tree_vn_baoloc_rainforest_giant", "forest_vn_baoloc_ridge_massif", "hero_baoloc_foot_gateway_gantry", "hero_baoloc_foot_rest_station"}
DAMRI_TOWN_POOL = ("kit_vn_ql20_shophouse_row_a", "kit_vn_ql20_shophouse_row_b", "kit_vn_shophouse_row_4u_low", "kit_vn_ql20_shophouse_row_a", "hero_ql20_hammock_cafe_stall", "kit_vn_ql20_shophouse_row_b", "kit_vn_ql20_fruit_stall_canopy", "kit_toe3_bon_nuoc_shophouse_3f")
POOLS_DAMRI_FP = {"large": ("kit_vn_ql20_shophouse_row_a", "kit_vn_ql20_shophouse_row_b", "kit_vn_shophouse_row_4u_low"), "medium": ("hero_ql20_hammock_cafe_stall", "kit_vn_shophouse_row_3u_a", "kit_vn_shophouse_row_3u_b", "kit_vn_ql20_shophouse_row_a"), "small": ("kit_toe3_bon_nuoc_shophouse_3f", "kit_vn_ql20_fruit_stall_canopy", "hero_ql20_hammock_cafe_stall"), "belt3": ("kit_vn_shophouse_row_4u_low", "kit_vn_shophouse_row_3u_a", "kit_vn_shophouse_row_3u_b")}
BRIGHT_TINTS = ([0.99, 0.99, 1.00], [1.00, 0.98, 0.95], [0.96, 1.00, 0.98], [1.02, 0.99, 0.96], [0.97, 0.99, 1.02], [1.01, 0.97, 0.99])
DURIAN_STALL_SLOTS = ((23050.0, +13.2, -1), (23385.0, +13.2, -1), (23635.0, -13.4, +1))

def _ribbon(cor: CorridorFrame, s0: float, s1: float, l0: float, l1: float, step: float = 16.0) -> list[list[float]]:
    n = max(1, int(math.ceil(abs(s1 - s0) / max(step, 2.0))))
    ss = [s0 + (s1 - s0) * (k / float(n)) for k in range(n + 1)]
    return [list(map(r2, cor.xz(sv, l0))) for sv in ss] + [list(map(r2, cor.xz(sv, l1))) for sv in reversed(ss)]

def _clear_water(wx: float, wz: float, margin_m: float, water_polys: list[list[tuple[float, float]]]) -> bool:
    return all(not point_in_polygon_xz(wx, wz, wp) and k1c.dist_to_poly_xz(wx, wz, wp) >= margin_m for wp in water_polys)

def _expected_surface_y(wx: float, wz: float, lot_records: list[tuple[bool, float | None, list[tuple[float, float]]]], dem_y_fn: Any) -> float:
    for is_ft, ly, poly in lot_records:
        if is_ft and ly is not None and point_in_polygon_xz(wx, wz, poly): return float(ly)
    for is_ft, _, poly in lot_records:
        if (not is_ft) and point_in_polygon_xz(wx, wz, poly): return float(dem_y_fn(wx, wz)) + 0.085
    return float(dem_y_fn(wx, wz))

def _max_mainline_grade_pct(edges: list[dict[str, Any]], step_m: float = 2.0, chord_m: float = 10.0) -> tuple[float, str, float]:
    k, worst_g, worst_eid, worst_s, combined = max(1, int(round(chord_m / step_m))), 0.0, "", 0.0, []
    for e in edges:
        if not e.get("is_mainline"): continue
        eid, s0, pts = str(e.get("id", "")), float(e.get("s_start_m", 0.0)), sample_edge_3d(e, step_m=step_m)
        combined.extend((p[0], p[1], p[2], eid, s0 + float(p[9])) for j, p in enumerate(pts) if not (combined and j == 0))
    for i in range(len(combined) - k):
        p0, p1 = combined[i], combined[i + k]; dh = math.hypot(p1[0] - p0[0], p1[2] - p0[2])
        if dh > 1e-3 and (g := abs(p1[1] - p0[1]) / dh * 100.0) > worst_g: worst_g, worst_eid, worst_s = g, p0[3], p0[4]
    return round(worst_g, 2), worst_eid, round(worst_s, 1)

def retire_seg04_km03_frontier(aabbs_xz: dict[str, tuple[float, float, float, float]]) -> tuple[dict[str, Any], dict[str, Any]]:
    """Idempotently retire seg_04 temporary frontier turnaround while preserving n_ml_22920 bit-for-bit."""
    s04 = load_sector_prefix_and_strip_frontier(SEG04_JSON_PATH, retire_edge_ids=("km03_seg04_turnaround_loop",), retire_apron_ids=("apron_s04_km03_turnaround_in", "apron_s04_km03_turnaround_out"), retire_interact_ids=("turnaround_seg04_km03",), strip_barrier_stub_edges=("ml_ql20_s04_deochuoi_exit",), retire_scenic_ids=("scenic_s04_km03_ql20_damri_cont",))
    c_out = s04["connector_out"]
    assert c_out["node_id"] == "n_ml_22920" and c_out["pos"] == k1c.CONNECTOR_IN["pos"] and abs(float(c_out["yaw_rad"]) - k1c.CONNECTOR_IN["yaw_rad"]) <= 1e-6 and abs(float(c_out["width_m"]) - 13.0) <= 1e-6
    iz_ids = {str(z.get("id") or z.get("trigger_id") or "") for z in (s04.get("interact_zones") or [])}
    assert {"fuel_madagui_ql20", "rest_madagui_ql20", "rest_deochuoi_summit"} <= iz_ids and "turnaround_seg04_km03" not in iz_ids
    audit_s04 = validate_sector_payload(s04, max_step_m=0.025, min_turn_radius_m=21.5)
    pw_s04 = v0218.audit_sector(s04, aabbs_xz)
    assert pw_s04["total_issues"] == 0, f"seg_04 retired pole/wire audit failed: {pw_s04}"
    write_compact_route_json(SEG04_JSON_PATH, s04)
    return audit_s04, pw_s04

def build_s05_surfaces_and_horizons(cor: CorridorFrame, surf_km01: dict[str, Any], road_idx: RoadClearanceIndex, water_polys: list[list[tuple[float, float]]]) -> tuple[list[dict[str, Any]], list[dict[str, Any]], list[dict[str, Any]], list[dict[str, Any]], list[dict[str, Any]]]:
    _rect = lambda s0, s1, l0, l1: [list(map(r2, cor.xz(sv, lv))) for sv, lv in ((s0, l0), (s1, l0), (s1, l1), (s0, l1))]
    paved_lots: list[dict[str, Any]] = [
        {"id": "lot_s05_k1_fuel_apron", "kind": "yard_concrete", "surface": "concrete", "flat_terrace": True, "skirt_m": 1.8, "y": r2(k1c.Y_FUEL - 0.04), "points_xz": _rect(23714.0, 23846.0, -37.5, -6.6), "km_tag": "km01"},
        {"id": "lot_s05_k1_rest_apron", "kind": "yard_concrete", "surface": "concrete", "flat_terrace": True, "skirt_m": 1.8, "y": r2(k1c.Y_REST - 0.04), "points_xz": _rect(24062.0, 24174.0, +6.6, +39.0), "km_tag": "km01"},
        {"id": "lot_s05_k1_damre_truck_yard", "kind": "gravel_yard", "surface": "gravel", "flat_terrace": False, "points_xz": _ribbon(cor, 23986.0, 24048.0, +7.2, +28.0, step=8.0), "km_tag": "km01"},
    ] + [{"id": f"lot_s05_k1_durian_{si:02d}", "kind": "concrete_forecourt", "surface": "concrete", "flat_terrace": False, "points_xz": _ribbon(cor, sv - 12.0, sv + 12.0, 6.8 if lv > 0 else -17.5, 17.5 if lv > 0 else -6.8, step=6.0), "km_tag": "km01"} for si, (sv, lv, _) in enumerate(DURIAN_STALL_SLOTS)]
    for idx, raw_lot in enumerate(surf_km01.get("paved_lots") or []):
        pts_raw = raw_lot.get("points_xz") or raw_lot.get("polygon_xz") or []
        if len(pts_raw) < 3: continue
        pts_w = [cor.map_geo_xz(float(p[0]), float(p[1])) for p in pts_raw]
        cx, cz = sum(p[0] for p in pts_w) / len(pts_w), sum(p[1] for p in pts_w) / len(pts_w); sm, lm = cor.to_slat(cx, cz)
        if not (22940.0 <= sm <= 23700.0) or abs(lm) < 11.5 or abs(lm) > 62.0 or road_idx.min_clearance(cx, cz) < 2.2 or not _clear_water(cx, cz, 8.0, water_polys): continue
        paved_lots.append({"id": f"lot_s05_dm_{idx:03d}", "kind": str(raw_lot.get("kind") or "concrete_forecourt"), "surface": "concrete", "flat_terrace": False, "points_xz": [[r2(px), r2(pz)] for px, pz in pts_w], "km_tag": "km01"})
        if len(paved_lots) >= 20: break

    landuse_zones = [{"id": lid, "kind": grp, "group": grp, "polygon_xz": _ribbon(cor, s0, s1, l0, l1, step=18.0), "km_tag": "km01"} for lid, grp, s0, s1, l0, l1 in (
        ("lu_s05_damri_town_w", "urban", 22920.0, 23715.0, -78.0, -6.5), ("lu_s05_damri_town_e", "urban", 22920.0, 23715.0, +6.5, +78.0),
        ("lu_s05_damri_orch_w", "green", 22920.0, 23890.0, -340.0, -78.0), ("lu_s05_damri_orch_e", "green", 22920.0, 23890.0, +78.0, +340.0),
        ("lu_s05_damre_valley_w", "green", 23890.0, 24215.0, -360.0, -7.2), ("lu_s05_damre_valley_e", "green", 23890.0, 24215.0, +7.2, +360.0),
        ("lu_s05_baoloc_cliff_w", "green", 24215.0, 24720.0, -380.0, -7.0), ("lu_s05_baoloc_ravine_e", "green", 24215.0, 24720.0, +7.0, +380.0),
        ("lu_s05_baoloc_foot_hub", "urban", 23985.0, 24180.0, +6.5, +46.0),
    )]
    terrain_zones = [{"id": f"tz_s05_{i:03d}", "kind": str(tz.get("kind") or "orchard"), "km_tag": "km01", "points_xz": [[r2(p[0]), r2(p[1])] for p in (cor.map_geo_xz(float(q[0]), float(q[1])) for q in (tz.get("points_xz") or tz.get("polygon_xz") or []))]} for i, tz in enumerate((surf_km01.get("terrain_zones") or [])[:16]) if len(tz.get("points_xz") or tz.get("polygon_xz") or []) >= 3]
    horizons = [
        {"id": "horizon_seg05_km01_nw", "band": "forest", "y_base": 212.0, "height_m": 225.0, "tile_m": 280.0, "haze_factor": 0.78, "points_xz": [list(map(r2, cor.xz(float(sv), -780.0))) for sv in range(22880, 25361, 248)]},
        {"id": "horizon_seg05_km01_se", "band": "forest", "y_base": 182.0, "height_m": 245.0, "tile_m": 280.0, "haze_factor": 0.80, "points_xz": [list(map(r2, cor.xz(float(sv), +820.0))) for sv in range(22880, 25361, 248)]},
        {"id": "horizon_seg05_km01_ne", "band": "forest", "y_base": 215.0, "height_m": 250.0, "tile_m": 280.0, "haze_factor": 0.80, "points_xz": [list(map(r2, cor.xz(25360.0, float(lv)))) for lv in range(-780, 821, 200)]},
    ]
    def _oval(s_c: float, l_c: float, rs: float, rl: float, n_pts: int = 16) -> list[list[float]]:
        return [list(map(r2, cor.xz(s_c + rs * math.cos(2.0 * math.pi * k / n_pts), l_c + rl * math.sin(2.0 * math.pi * k / n_pts)))) for k in range(n_pts)]
    valley_mist_layers = [
        {"id": "mist_baoloc_ravine_upper", "y_m": 192.0, "opacity": 0.30, "points_xz": _oval(24405.0, +138.0, 210.0, 78.0, 16)},
        {"id": "mist_damre_valley_lower", "y_m": 189.0, "opacity": 0.28, "points_xz": _oval(24100.0, +158.0, 190.0, 72.0, 16)},
    ]
    return paved_lots, landuse_zones, terrain_zones, horizons, valley_mist_layers

def build_s05_structures(cor: CorridorFrame, geo_km01: dict[str, Any], road_idx: RoadClearanceIndex, hero_obbs: list[list[tuple[float, float]]], all_rivers: list[dict[str, Any]], net: dict[str, Any], dem_y_fn: Any, rng: random.Random) -> tuple[list[dict[str, Any]], list[dict[str, Any]], list[dict[str, Any]], list[dict[str, Any]], list[dict[str, Any]], list[list[tuple[float, float]]]]:
    water_polys = [[(float(p[0]), float(p[-1])) for p in rp["points_xz"]] for rp in all_rivers]
    placed_obbs, buildings, stall_props = list(hero_obbs), [], []
    for sv_s, lv_s, face_sgn in DURIAN_STALL_SLOTS:
        sx, sz = cor.xz(sv_s, lv_s); yw_s = round(wrap_pi(cor.yaw_at(sv_s) + face_sgn * math.pi * 0.5), 4)
        stall_props.append({"asset": "prop_vn_durian_fruit_stall", "asset_type": "prop_vn_durian_fruit_stall", "pos": [r2(sx), r2(float(dem_y_fn(sx, sz)) + 0.08), r2(sz)], "yaw_rad": yw_s, "s_m": sv_s, "lateral_m": lv_s, "belt": 1, "km_tag": "km01"})
        placed_obbs.append(obb_corners_xz(sx, sz, 7.0, 4.8, yw_s))

    def _try_bldg(asset: str, wx: float, wz: float, yaw_b: float, belt: int, y_ovr: float | None = None, sc: float = 1.0, min_road: float = 2.4, pad_bldg: float = 0.55, no_snap: bool = False, tint: list[float] | None = None) -> bool:
        bw, bd = ASSET_FOOTPRINTS.get(asset, (10.0, 10.0))
        if not _clear_water(wx, wz, max(bw, bd) * sc * 0.35 + 3.0, water_polys) or not road_idx.obb_clear(wx, wz, bw * sc, bd * sc, yaw_b, min_gap_m=min_road): return False
        obb = obb_corners_xz(wx, wz, bw * sc, bd * sc, yaw_b)
        if any(obb_overlap_sat(obb, prev, pad=pad_bldg) for prev in placed_obbs): return False
        placed_obbs.append(obb); sm, lm = cor.to_slat(wx, wz)
        y_seat = float(y_ovr) if y_ovr is not None else (min(float(dem_y_fn(px, pz)) for px, pz in [(wx, wz)] + obb) - 0.12)
        ent: dict[str, Any] = {"asset": asset, "asset_type": asset, "pos": [r2(wx), r2(y_seat), r2(wz)], "yaw_rad": round(wrap_pi(yaw_b), 4), "s_m": r2(sm), "lateral_m": r2(lm), "belt": belt, "use_detail_normal": True, "scale": [r2(sc), r2(sc), r2(sc)], "tint_rgb": tint if tint is not None else [round(rng.uniform(0.90, 1.04), 2) for _ in range(3)], "km_tag": "km01"}
        if no_snap: ent["no_ground_snap"] = True
        buildings.append(ent); return True

    bldg_ex = [(23034.0, 23068.0, +6.0, +24.0), (23244.0, 23298.0, +6.0, +160.0), (23368.0, 23404.0, +6.0, +24.0), (23542.0, 23590.0, -145.0, -6.0), (23618.0, 23654.0, -24.0, -6.0), (23712.0, 23855.0, -48.0, -6.0), (23905.0, 24002.0, -45.0, +45.0), (24040.0, 24092.0, -150.0, -6.0), (24060.0, 24178.0, +6.0, +48.0), (24200.0, 24680.0, -55.0, +55.0)]
    for sv_c, lm_c, ast_c, tint_c in (
        (22965.0, -18.5, "kit_toe3_bon_nuoc_shophouse_3f", [1.00, 0.98, 0.95]), (22972.0, +18.5, "hero_ql20_hammock_cafe_stall", [0.97, 1.00, 0.98]),
        (23240.0, +18.2, "kit_vn_ql20_fruit_stall_canopy", [1.01, 0.99, 0.96]), (23302.0, +18.2, "kit_vn_ql20_shophouse_row_a", [0.98, 0.99, 1.02]),
        (23535.0, -18.2, "hero_ql20_hammock_cafe_stall", [1.00, 0.97, 0.98]), (23805.0, +18.8, "hero_ql20_hammock_cafe_stall", [1.01, 0.98, 0.95]),
        (23855.0, +19.0, "kit_toe3_bon_nuoc_shophouse_3f", [0.97, 1.00, 0.97]), (23998.0, -23.5, "hero_ql20_hammock_cafe_stall", [0.94, 0.98, 1.03]),
        (24034.0, -19.5, "kit_vn_ql20_fruit_stall_canopy", [1.00, 0.99, 0.97]), (24120.0, -20.5, "hero_ql20_hammock_cafe_stall", [0.99, 0.97, 0.95]),
        (24172.0, +19.2, "kit_vn_ql20_fruit_stall_canopy", [0.98, 1.00, 0.96]),
    ):
        wx, wz = cor.xz(sv_c, lm_c)
        _try_bldg(ast_c, wx, wz, wrap_pi(cor.yaw_at(sv_c) + (1 if lm_c < 0 else -1) * math.pi * 0.5), 1, min_road=2.6, pad_bldg=0.6, tint=tint_c)

    b1_rows = fill_belt1_contiguous_frontage(cor, road_idx, placed_obbs, rng, s_range=(22995.0, 23705.0), sides=(-1, 1), lat_range=(17.2, 20.2), step_m=22.4, max_count=46, pool=DAMRI_TOWN_POOL, interact_zones=net["interact_zones"], exclusions=bldg_ex, asset_footprints=ASSET_FOOTPRINTS, min_road_gap=2.5, min_sw_gap=0.5, min_interact_gap=18.0, pad_bldg=0.55, scale_range=(0.98, 1.02), dem_y_fn=dem_y_fn)
    for idx_r, br in enumerate(b1_rows): br["tint_rgb"] = list(BRIGHT_TINTS[idx_r % len(BRIGHT_TINTS)]); br["km_tag"] = "km01"
    buildings.extend(b1_rows)

    for idx_f, (sv_f, lv_f, ast_f) in enumerate(((23292.0, +42.0, "kit_toe3_bon_nuoc_shophouse_3f"), (23254.0, +68.0, "kit_vn_ql20_fruit_stall_canopy"), (23305.0, +94.0, "kit_toe3_bon_nuoc_shophouse_3f"), (24040.0, -44.0, "kit_vn_ql20_fruit_stall_canopy"), (24082.0, -70.0, "kit_toe3_bon_nuoc_shophouse_3f"), (24034.0, -98.0, "kit_vn_ql20_fruit_stall_canopy"))):
        wx, wz = cor.xz(sv_f, lv_f)
        _try_bldg(ast_f, wx, wz, wrap_pi(cor.yaw_at(sv_f) + (0.0 if idx_f % 2 == 0 else math.pi)), 2, min_road=3.8, pad_bldg=1.2)

    raw_fps = sorted((geo_km01.get("building_footprints") or {}).get("buildings") or [], key=lambda f: -float(f.get("area_m2", 0.0)))
    dm_fps = [fp for fp in raw_fps for wx, wz in [cor.map_geo_xz(float(fp["cx"]), float(fp["cz"]))] if 22935.0 <= cor.to_slat(wx, wz)[0] <= 23700.0 and 24.0 <= abs(cor.to_slat(wx, wz)[1]) <= 95.0 and _clear_water(wx, wz, 10.0, water_polys)]
    fp_bldgs = place_real_footprints(cor, dm_fps[:100], road_idx, placed_obbs, ASSET_FOOTPRINTS, POOLS_DAMRI_FP, rng, s_range=(22935.0, 23700.0), lat_range=(24.0, 95.0), exclusions=bldg_ex, min_road_gap=3.5, pad_bldg=1.2, dem_y_fn=dem_y_fn)
    for fb in fp_bldgs: fb["km_tag"] = "km01"
    buildings.extend(fp_bldgs)

    # Stage-23A Hero Concrete Buttresses (#1 & #2 Left Taluy Duong gateway walls; #3/#4/#5 removed per QA-V0228-P1-02)
    for sv_bw, lat_bw, dy_bw, yw_off in (
        (24250.2, -(k1c.width_km01(24242.0) * 0.5 + 3.35), +0.10, +math.pi * 0.5),
        (24269.0, -(k1c.width_km01(24269.0) * 0.5 + 3.15), +0.10, +math.pi * 0.5),
    ):
        wx, wz = cor.xz(sv_bw, lat_bw)
        _try_bldg("kit_vn_pass_concrete_buttress_wall", wx, wz, wrap_pi(cor.yaw_at(sv_bw) + yw_off), 1, y_ovr=k1c.y_ground(sv_bw) + dy_bw, sc=1.0, min_road=1.05, pad_bldg=0.15, no_snap=True, tint=[0.96, 0.96, 0.94])

    # Stage-23A Wet Basalt Cliffs tightly abutting through upper cut (subtle yaw/scale variation per QA-V0228-P2-03)
    basalt_s = (24289.0, 24309.4, 24329.8, 24350.0, 24370.0, 24389.8, 24409.6, 24429.4, 24449.2, 24469.0, 24488.8, 24508.6, 24528.8)
    for idx_c, sv_cl in enumerate(basalt_s):
        hw = k1c.width_km01(sv_cl) * 0.5; sc_x = round(0.95 + 0.03 * ((idx_c * 2 + 1) % 3), 2); sc_y = round(0.96 + 0.14 * ((idx_c * 5) % 4) / 3.0, 2)
        lat_cl = -(hw + 5.42 + (0.34 if idx_c % 2 else 0.0))
        wx, wz = cor.xz(sv_cl, lat_cl); yw_cl = wrap_pi(cor.yaw_at(sv_cl) + math.pi * 0.5 + (0.032 if idx_c % 2 else -0.032))
        if _try_bldg("kit_vn_baoloc_wet_basalt_cliff", wx, wz, yw_cl, 1, y_ovr=k1c.y_ground(sv_cl) - 0.20, sc=sc_x, min_road=1.05, pad_bldg=0.02, no_snap=True, tint=[round(rng.uniform(0.88, 1.03), 2)] * 3):
            buildings[-1]["scale"] = [sc_x, sc_y, sc_x]
    # Continuous rock-cut backing across cliff joints + upper turnaround cut (exempt in spatial_solver -> 0 green slots!)
    for sv_j in [0.5 * (basalt_s[i] + basalt_s[i + 1]) for i in range(len(basalt_s) - 1)] + [24539.5]:
        hw_j = k1c.width_km01(sv_j) * 0.5; wx_j, wz_j = cor.xz(sv_j, -(hw_j + 6.95)); yw_j = wrap_pi(cor.yaw_at(sv_j) + math.pi * 0.5)
        buildings.append({"asset": "kit_vn_pass_rock_cut_cliff", "asset_type": "kit_vn_pass_rock_cut_cliff", "pos": [r2(wx_j), r2(k1c.y_ground(sv_j) - 0.15), r2(wz_j)], "yaw_rad": round(yw_j, 4), "s_m": r2(sv_j), "lateral_m": r2(-(hw_j + 6.95)), "belt": 1, "use_detail_normal": True, "scale": [1.06, 1.08, 1.06], "tint_rgb": [0.76, 0.78, 0.74], "no_ground_snap": True, "km_tag": "km01"})

    for sv_gb, lat_gb in ((23908.0, -11.4), (24192.0, -11.6)):
        wx, wz = cor.xz(sv_gb, lat_gb)
        _try_bldg("kit_vn_pass_gabion_retaining_wall", wx, wz, wrap_pi(cor.yaw_at(sv_gb) + math.pi * 0.5), 1, y_ovr=k1c.y_ground(sv_gb) + 0.05, sc=0.98, min_road=1.20, pad_bldg=0.20, no_snap=True)

    # Mandatory >= 4 Rev 6.3 Verticality Clusters (forest_vn_belt3_canopy_strip in buildings, 4-corner DEM seated!)
    for sv_v, lv_v, dyw in ((23120.0, -165.0, 0.3), (23420.0, +175.0, -0.4), (23740.0, -185.0, 0.2), (24120.0, -195.0, -0.3), (24380.0, -175.0, 0.4), (24490.0, +255.0, -0.2)):
        wx, wz = cor.xz(sv_v, lv_v); yw_v = wrap_pi(cor.yaw_at(sv_v) + dyw); obb_v = obb_corners_xz(wx, wz, 48.0, 22.0, yw_v)
        y_v = min(float(dem_y_fn(px, pz)) for px, pz in [(wx, wz)] + obb_v) - 0.15
        _try_bldg("forest_vn_belt3_canopy_strip", wx, wz, yw_v, 3, y_ovr=y_v, sc=1.0, min_road=30.0, pad_bldg=2.0, no_snap=True, tint=[0.84, 0.94, 0.84])

    for sv_r, lv_r, sc_r in ((24290.0, -96.0, 1.32), (24420.0, -108.0, 1.38), (24530.0, -116.0, 1.34)):
        wx, wz = cor.xz(sv_r, lv_r)
        _try_bldg("kit_vn_granite_boulder_cluster", wx, wz, wrap_pi(cor.yaw_at(sv_r) + 0.5), 3, y_ovr=float(dem_y_fn(wx, wz)) - 0.65, sc=sc_r, min_road=32.0, pad_bldg=2.0, no_snap=True)

    vista_ex = [(24320.0, 24525.0, 0.0, +95.0), (24545.0, 24680.0, -56.0, +56.0)]
    b23 = fill_belt23_sightlines(cor, road_idx, placed_obbs, rng, s_range=(22940.0, 24545.0), zone_mode="river", sides=(-1, 1), max_gap_m=145.0, belt2_lat_range=(42.0, 96.0), belt3_lat_range=(106.0, 185.0), river_polygons=all_rivers, exclusions=vista_ex, asset_footprints=ASSET_FOOTPRINTS, min_road_gap=5.0, pad_bldg=2.0, dem_y_fn=dem_y_fn)
    ob = build_open_lot_horizon_breakers(cor, road_idx, placed_obbs, rng, s_range=(22940.0, 24545.0), sides=(-1, 1), river_polygons=all_rivers, exclusions=vista_ex, grove_spacing_m=175.0, landuse_spacing_m=105.0, fg_prop_spacing_m=140.0, include_pylons=True, dem_y_fn=dem_y_fn, asset_footprints=ASSET_FOOTPRINTS)
    buildings.extend(b23["buildings"])
    rev62_props: list[dict[str, Any]] = []
    for op in ob["props"]:
        oa = str(op.get("asset") or op.get("asset_type") or "")
        if oa == "prop_vn_telecom_tower_lattice":
            px, pz = float(op["pos"][0]), float(op["pos"][2]); pyw = float(op.get("yaw_rad", 0.0))
            sc_p = float(op["scale"][0]) if isinstance(op.get("scale"), (list, tuple)) and op["scale"] else 1.0
            if not road_idx.obb_clear(px, pz, 9.6 * sc_p, 5.6 * sc_p, pyw, min_gap_m=4.5): continue
            if any(obb_overlap_sat(obb_corners_xz(px, pz, 9.6 * sc_p, 5.6 * sc_p, pyw), prev, pad=1.5) for prev in placed_obbs): continue
            op = {**op, "asset": "prop_vn_hv_lattice_pylon", "asset_type": "prop_vn_hv_lattice_pylon"}
        rev62_props.append(op)
    rev62_fol, rev62_lu = list(b23["foliage"]) + list(ob["foliage"]), list(ob["landuse_zones"])
    for lst in (rev62_fol, rev62_props, rev62_lu):
        for it in lst:
            it["km_tag"] = "km01"
            if abs(float(it.get("lateral_m", 0.0))) > 36.0 and int(it.get("belt", 1)) < 2: it["belt"] = 2

    true_bldg_obbs = list(hero_obbs) + [obb_corners_xz(float(b["pos"][0]), float(b["pos"][2]), ASSET_FOOTPRINTS.get(str(b.get("asset") or ""), (10.0, 10.0))[0] * float(b["scale"][0]), ASSET_FOOTPRINTS.get(str(b.get("asset") or ""), (10.0, 10.0))[1] * float(b["scale"][0]), float(b["yaw_rad"])) for b in buildings]
    return buildings, stall_props, rev62_fol, rev62_props, rev62_lu, true_bldg_obbs

def build_s05_props_wires_fences(cor: CorridorFrame, road_idx: RoadClearanceIndex, bldg_obbs: list[list[tuple[float, float]]], buildings: list[dict[str, Any]], stall_props: list[dict[str, Any]], water_props: list[dict[str, Any]], rev62_props: list[dict[str, Any]], lot_records: list[tuple[bool, float | None, list[tuple[float, float]]]], all_rivers: list[dict[str, Any]], net: dict[str, Any], dem_y_fn: Any, rng: random.Random) -> tuple[list[dict[str, Any]], list[dict[str, Any]], list[dict[str, Any]], list[tuple[float, float]], list[tuple[float, float]]]:
    water_polys = [[(float(p[0]), float(p[-1])) for p in rp["points_xz"]] for rp in all_rivers]
    props: list[dict[str, Any]] = list(stall_props) + list(water_props) + [p for p in rev62_props if _clear_water(float(p["pos"][0]), float(p["pos"][2]), 6.0, water_polys)]
    wires, sign_lamp_pts, veh_pts = [], [], []

    for sv_c in (24384.0, 24410.0, 24436.0, 24462.0, 24488.0, 24514.0):
        lat_c = -(k1c.width_km01(sv_c) * 0.5 + 1.40); cx, cz = cor.xz(sv_c, lat_c)
        if road_idx.min_clearance(cx, cz) >= 1.1:
            props.append({"asset": "prop_vn_pass_chevron_sign", "asset_type": "prop_vn_pass_chevron_sign", "pos": [r2(cx), r2(k1c.y_ground(sv_c) + 0.88), r2(cz)], "yaw_rad": round(wrap_pi(cor.yaw_at(sv_c) - 0.18), 4), "s_m": sv_c, "lateral_m": r2(lat_c), "belt": 1, "no_ground_snap": True, "km_tag": "km01"}); sign_lamp_pts.append((cx, cz))
    for sv_m, side_m, dyw in ((24400.0, -1.0, -0.32), (24496.0, -1.0, -0.30)):
        lat_m = side_m * (k1c.width_km01(sv_m) * 0.5 + 1.50); mx, mz = cor.xz(sv_m, lat_m)
        if road_idx.min_clearance(mx, mz) >= 1.1:
            props.append({"asset": "prop_vn_pass_convex_mirror", "asset_type": "prop_vn_pass_convex_mirror", "pos": [r2(mx), r2(k1c.y_ground(sv_m) + 0.88), r2(mz)], "yaw_rad": round(wrap_pi(cor.yaw_at(sv_m) + dyw), 4), "s_m": sv_m, "lateral_m": r2(lat_m), "belt": 1, "no_ground_snap": True, "km_tag": "km01"}); sign_lamp_pts.append((mx, mz))
    for sv_s, side_s, dyw in ((24212.0, +1.0, 0.0), (24312.0, +1.0, 0.0), (24532.0, +1.0, 0.0)):
        lat_s = side_s * (k1c.width_km01(sv_s) * 0.5 + 1.55); sx, sz = cor.xz(sv_s, lat_s)
        if road_idx.min_clearance(sx, sz) >= 1.1:
            props.append({"asset": "prop_vn_pass_slope_sign_set", "asset_type": "prop_vn_pass_slope_sign_set", "pos": [r2(sx), r2(k1c.y_ground(sv_s)), r2(sz)], "yaw_rad": round(wrap_pi(cor.yaw_at(sv_s) + dyw), 4), "s_m": sv_s, "lateral_m": r2(lat_s), "belt": 1, "no_ground_snap": True, "km_tag": "km01"}); sign_lamp_pts.append((sx, sz))

    for sv_l, side_l in ((22960.0, +1.0), (23045.0, -1.0), (23135.0, +1.0), (23215.0, -1.0), (23335.0, +1.0), (23430.0, -1.0), (23515.0, +1.0), (23620.0, -1.0), (23710.0, +1.0), (23858.0, -1.0), (24018.0, +1.0), (24188.0, +1.0), (24355.0, +1.0), (24445.0, +1.0)):
        lat_l = side_l * (k1c.width_km01(sv_l) * 0.5 + 1.75); lx, lz = cor.xz(sv_l, lat_l); yw_l = round(wrap_pi(cor.yaw_at(sv_l) + (0.0 if side_l > 0 else math.pi)), 4)
        if road_idx.min_clearance(lx, lz) >= 1.3 and not any(obb_overlap_sat(obb_corners_xz(lx, lz, 1.0, 1.0, 0.0), bo, pad=0.35) for bo in bldg_obbs):
            props.append({"asset": "prop_vn_lamp_single_curved", "asset_type": "prop_vn_lamp_single_curved", "pos": [r2(lx), r2(float(dem_y_fn(lx, lz))), r2(lz)], "yaw_rad": yw_l, "s_m": sv_l, "lateral_m": r2(lat_l), "belt": 1, "km_tag": "km01"}); sign_lamp_pts.append((lx, lz))

    for s0, s1, side_p, lat_p in ((22938.0, 23242.0, +1, 9.4), (23308.0, 23695.0, +1, 9.4), (22945.0, 23535.0, -1, 9.4), (23600.0, 23705.0, -1, 9.4), (24098.0, 24212.0, -1, 9.6)):
        sp, sw = build_synced_pole_wire_run(cor, road_idx, bldg_obbs, (s0, s1), side=side_p, lat_fn=lat_p, step_m=42.0, existing_lamps=sign_lamp_pts, dem_y_fn=dem_y_fn, km_tag="km01")
        props.extend(sp); wires.extend(sw)

    # Shot 02 right forecourt awning stall & parked vehicles (s=23,285..23,315 m) + rest/yard vehicles
    for sv_cs, lv_cs in ((23292.0, +14.5), (23254.0, +12.8)):
        csx, csz = cor.xz(sv_cs, lv_cs); csyw = round(wrap_pi(cor.yaw_at(sv_cs) - math.pi * 0.5), 4)
        if road_idx.obb_clear(csx, csz, 3.9, 2.5, csyw, min_gap_m=2.0) and not any(obb_overlap_sat(obb_corners_xz(csx, csz, 3.9, 2.5, csyw), bo, pad=0.4) for bo in bldg_obbs):
            props.append({"asset": "prop_vn_sidewalk_awning_stall", "asset_type": "prop_vn_sidewalk_awning_stall", "pos": [r2(csx), r2(_expected_surface_y(csx, csz, lot_records, dem_y_fn)), r2(csz)], "yaw_rad": csyw, "s_m": sv_cs, "lateral_m": lv_cs, "belt": 1, "km_tag": "km01"})
    for sv_v, lv_v, ast_v, dyw_v, tint_v in (
        (23062.0, +10.2, "traffic_vn_suv_pickup", 0.0, VN_CAR_TINTS[0]), (23302.0, +11.4, "traffic_vn_suv_pickup", 0.0, VN_CAR_TINTS[3]),
        (23289.0, +12.0, "prop_vn_motorbike_row", -math.pi * 0.5, [1.0, 1.0, 1.0]), (23373.0, +10.2, "traffic_vn_box_truck", 0.0, VN_TRUCK_TINTS[0]),
        (23646.0, -10.4, "traffic_vn_sedan", math.pi, VN_CAR_TINTS[2]), (23755.0, -28.0, "traffic_vn_sedan", 0.0, VN_CAR_TINTS[1]),
        (24006.0, +17.5, "traffic_vn_box_truck", 0.15, VN_TRUCK_TINTS[1]), (24024.0, +21.5, "traffic_vn_flatbed_truck", -0.10, VN_TRUCK_TINTS[2]),
        (24092.0, +26.8, "traffic_vn_coach_45", 0.0, VN_COACH_TINTS[0]), (24140.0, +26.2, "traffic_vn_box_truck", 0.0, VN_TRUCK_TINTS[3]),
        (24106.0, +24.8, "prop_vn_motorbike_row", -math.pi * 0.5, [1.0, 1.0, 1.0]), (23160.0, -10.8, "prop_vn_motorbike_row", math.pi * 0.5, [1.0, 1.0, 1.0]),
    ):
        vx, vz = cor.xz(sv_v, lv_v); yw_v = round(wrap_pi(cor.yaw_at(sv_v) + dyw_v), 4); bw, bd = ASSET_FOOTPRINTS.get(ast_v, (2.4, 6.5))
        if road_idx.obb_clear(vx, vz, bw, bd, yw_v, min_gap_m=1.2) and not any(obb_overlap_sat(obb_corners_xz(vx, vz, bw, bd, yw_v), bo, pad=0.35) for bo in bldg_obbs):
            props.append({"asset": ast_v, "asset_type": ast_v, "pos": [r2(vx), r2(_expected_surface_y(vx, vz, lot_records, dem_y_fn)), r2(vz)], "yaw_rad": yw_v, "tint_rgb": list(tint_v), "s_m": sv_v, "lateral_m": lv_v, "belt": 1, "no_ground_snap": True, "km_tag": "km01"}); veh_pts.append((vx, vz))

    for cl in scatter_vn_street_clutter(cor, road_idx, buildings, rng, s_range=(22980.0, 23685.0), interact_zones=net["interact_zones"], river_polygons=all_rivers, placed_obbs=bldg_obbs, asset_footprints=ASSET_FOOTPRINTS, include_rooftop=False, max_sidewalk=24, dem_y_fn=dem_y_fn):
        cx, cz = float(cl["pos"][0]), float(cl["pos"][2])
        if _clear_water(cx, cz, 6.0, water_polys) and not any(math.hypot(cx - vx, cz - vz) < 4.5 for vx, vz in veh_pts):
            cl["km_tag"] = "km01"; props.append(cl)

    fences = [
        {"id": "fence_s05_k1_fuel_nw", "kind": "industrial_wall", "height_m": 1.8, "collidable": False, "points_xz": [list(map(r2, cor.xz(sv, -36.8))) for sv in (23724.0, 23836.0)], "km_tag": "km01"},
        {"id": "fence_s05_k1_rest_se", "kind": "guardrail", "height_m": 1.1, "collidable": False, "points_xz": [list(map(r2, cor.xz(sv, +38.4))) for sv in (24072.0, 24160.0)], "km_tag": "km01"},
    ]
    for lb_b in (-3.6, 0.0, +3.6):
        bx, bz = cor.xz(24584.0, lb_b)
        props.append({"asset": "prop_vn_roadwork_barrier", "asset_type": "prop_vn_roadwork_barrier", "stub_edge_id": "ml_ql20_s05_baoloc_climb1", "pos": [r2(bx), r2(k1c.Y_END), r2(bz)], "yaw_rad": round(cor.yaw_at(24580.0), 4), "s_m": 24584.0, "lateral_m": lb_b, "km_tag": "km01"})
    return props, wires, fences, sign_lamp_pts, veh_pts

def build_s05_foliage_and_massifs(cor: CorridorFrame, road_idx: RoadClearanceIndex, bldg_obbs: list[list[tuple[float, float]]], all_rivers: list[dict[str, Any]], river_reeds: list[dict[str, Any]], rev62_fol: list[dict[str, Any]], lot_records: list[tuple[bool, float | None, list[tuple[float, float]]]], veh_pts: list[tuple[float, float]], sign_lamp_pts: list[tuple[float, float]], dem_hf: dict[str, Any], dem_y_fn: Any, rng: random.Random) -> list[dict[str, Any]]:
    water_polys = [[(float(p[0]), float(p[-1])) for p in rp["points_xz"]] for rp in all_rivers]
    all_lot_polys = [(ft, poly) for ft, _, poly in lot_records]
    _pt = lambda: [round(rng.uniform(0.74, 1.08), 2), round(rng.uniform(0.84, 1.14), 2), round(rng.uniform(0.72, 0.96), 2)]
    fol_out: list[dict[str, Any]] = list(river_reeds) + [f for f in rev62_fol if _clear_water(float(f["pos"][0]), float(f["pos"][2]), 7.5, water_polys) and not (k1c.is_open_valley_vista(*cor.to_slat(float(f["pos"][0]), float(f["pos"][2]))) and abs(cor.to_slat(float(f["pos"][0]), float(f["pos"][2]))[1]) < 36.0)]

    # Emergent rainforest giants masking Gateway Left slope + Buttress #1 left edge + cliff crest + upper turnaround dome
    for sv_g, lv_g, sink_g in (
        (23892.0, -24.0, 0.35), (23916.0, -28.0, 0.35), (23988.0, +34.0, 0.35), (24180.0, -22.0, 0.40),
        (24204.0, -18.5, 0.45), (24222.0, -24.0, 0.45), (24241.0, -19.0, 0.80), (24252.0, -24.0, 1.00),
        (24286.0, -23.0, 1.40), (24322.0, -22.5, 1.40), (24360.0, -23.0, 1.40), (24402.0, -23.5, 1.40),
        (24448.0, -23.5, 1.40), (24496.0, -23.0, 1.40), (24536.0, -22.5, 1.20), (24565.0, -34.0, 0.60),
        (24280.0, +24.0, 0.40), (24308.0, +26.5, 0.40), (24534.0, +28.0, 0.45), (24562.0, +38.0, 0.45),
        (24648.0, -22.0, 0.45), (24658.0, +22.0, 0.45), (24380.0, +240.0, 0.45),
    ):
        gx, gz = cor.xz(sv_g, lv_g); sc_g = round(rng.uniform(0.96, 1.24), 2); yw_g = round(rng.uniform(-math.pi, math.pi), 3)
        if _clear_water(gx, gz, 6.0, water_polys) and road_idx.min_clearance(gx, gz) >= 4.8 and not any(k1c.dist_to_poly_xz(gx, gz, fp) < 2.2 for _, fp in all_lot_polys) and not any(obb_overlap_sat(obb_corners_xz(gx, gz, 9.2 * sc_g, 9.2 * sc_g, yw_g), bo, pad=0.55) for bo in bldg_obbs):
            ent_g: dict[str, Any] = {"asset": "tree_vn_baoloc_rainforest_giant", "asset_type": "tree_vn_baoloc_rainforest_giant", "pos": [r2(gx), r2(float(dem_y_fn(gx, gz)) - sink_g), r2(gz)], "yaw_rad": yw_g, "scale": [sc_g, round(sc_g * rng.uniform(0.96, 1.14), 2), sc_g], "tint_rgb": _pt(), "s_m": sv_g, "lateral_m": lv_g, "belt": 1 if abs(lv_g) <= 30.0 else 2, "km_tag": "km01"}
            if sink_g >= 1.0: ent_g["no_ground_snap"] = True
            fol_out.append(ent_g)

    cands: list[dict[str, Any]] = [
        {"asset": "tree_vn_tropical_shade", "s_m": 23298.0, "lat_m": +21.5, "min_road": 4.0, "min_tree_gap": 6.0, "scale_range": (0.95, 1.08), "tint_rgb": _pt()},
        {"asset": "tree_vn_orchard_durian_rambutan", "s_m": 23318.0, "lat_m": +22.0, "min_road": 4.0, "min_tree_gap": 6.0, "scale_range": (0.95, 1.08), "tint_rgb": _pt()},
    ]
    for side in (-1.0, 1.0):
        for sv_o in range(22950, 23855, 52): cands.append({"asset": "tree_vn_orchard_durian_rambutan", "s_m": float(sv_o), "lat_m": r2(side * rng.uniform(34.0, 76.0)), "min_road": 4.5, "min_tree_gap": 8.0, "scale_range": (0.96, 1.18), "tint_rgb": _pt()})
        for sv_g in range(22970, 23850, 96):
            lv_g = side * rng.uniform(56.0, 126.0); gx, gz = cor.xz(float(sv_g), lv_g)
            if _clear_water(gx, gz, 9.0, water_polys) and road_idx.min_clearance(gx, gz) >= 8.0 and not any(k1c.dist_to_poly_xz(gx, gz, fp) < 4.0 for _, fp in all_lot_polys):
                sc_o = round(rng.uniform(0.98, 1.24), 2)
                fol_out.append({"asset": "forest_vn_orchard_grove_3t", "asset_type": "forest_vn_orchard_grove_3t", "pos": [r2(gx), r2(float(dem_y_fn(gx, gz)) - 0.25), r2(gz)], "yaw_rad": round(rng.uniform(-math.pi, math.pi), 3), "scale": [sc_o, sc_o, sc_o], "tint_rgb": _pt(), "s_m": float(sv_g), "lateral_m": r2(lv_g), "belt": 2 if abs(lv_g) < 95.0 else 3, "km_tag": "km01"})
        for sv_b in range(23885, 24560, 44):
            if not k1c.is_open_valley_vista(float(sv_b), side): cands.append({"asset": "tree_vn_bamboo_clump_tall", "s_m": float(sv_b), "lat_m": r2(side * rng.uniform(16.0, 28.0)), "min_road": 3.5, "min_tree_gap": 7.0, "scale_range": (0.92, 1.18), "tint_rgb": _pt()})
        for sv_sc in (24650.0, 24695.0, 24745.0, 24795.0):
            cands.append({"asset": "tree_vn_bamboo_clump_tall", "s_m": sv_sc, "lat_m": side * 16.5, "min_road": 4.0, "min_tree_gap": 7.0, "scale_range": (0.96, 1.18), "tint_rgb": _pt()})

    # Lush bamboo, wild banana & ferns clothing Cau Da M'Re banks (Shot 05) + Gateway Left slope + Turnaround Right dome + Scenic cont!
    for sv_rb, lv_rb, ast_rb in (
        (23922.0, +13.5, "foliage_vn_wild_banana_slope_clump"), (23922.0, -13.5, "foliage_vn_wild_banana_slope_clump"),
        (23926.0, +21.0, "tree_vn_bamboo_clump_tall"), (23926.0, -21.0, "tree_vn_bamboo_clump_tall"),
        (23934.0, +19.5, "foliage_vn_wild_banana_slope_clump"), (23934.0, -19.5, "foliage_vn_wild_banana_slope_clump"),
        (23936.0, +30.0, "foliage_vn_wild_banana_slope_clump"), (23936.0, -30.0, "foliage_vn_wild_banana_slope_clump"),
        (23966.0, +19.5, "foliage_vn_wild_banana_slope_clump"), (23966.0, -19.5, "foliage_vn_wild_banana_slope_clump"),
        (23970.0, +30.0, "tree_vn_bamboo_clump_tall"), (23970.0, -30.0, "tree_vn_bamboo_clump_tall"),
        (23978.0, +14.5, "foliage_vn_wild_banana_slope_clump"), (23978.0, -14.5, "foliage_vn_wild_banana_slope_clump"),
        (23978.0, +24.0, "shrub_vn_pass_verge_ferns_strip"), (23978.0, -24.0, "shrub_vn_pass_verge_ferns_strip"),
        (23925.0, +26.0, "shrub_vn_pass_verge_ferns_strip"), (23925.0, -26.0, "shrub_vn_pass_verge_ferns_strip"),
        # Gateway Left bare slope blanket (QA-V0228-P1-02: s=24,196..24,245 Left)
        (24198.0, -13.0, "foliage_vn_wild_banana_slope_clump"), (24210.0, -15.5, "foliage_vn_wild_banana_slope_clump"),
        (24222.0, -14.0, "foliage_vn_wild_banana_slope_clump"), (24236.0, -15.0, "foliage_vn_wild_banana_slope_clump"),
        (24200.0, -10.5, "shrub_vn_pass_verge_ferns_strip"), (24214.0, -10.5, "shrub_vn_pass_verge_ferns_strip"),
        (24236.0, -10.8, "shrub_vn_pass_verge_ferns_strip"),
        # Right Taluy Am sub-guardrail skirt + dome approaching Turnaround (QA-V0228-P1-02) + Scenic Cont flanks
        (24406.0, +15.5, "foliage_vn_wild_banana_slope_clump"), (24424.0, +16.5, "foliage_vn_wild_banana_slope_clump"),
        (24442.0, +16.0, "foliage_vn_wild_banana_slope_clump"), (24462.0, +14.5, "foliage_vn_wild_banana_slope_clump"),
        (24486.0, +15.0, "foliage_vn_wild_banana_slope_clump"), (24510.0, +15.0, "foliage_vn_wild_banana_slope_clump"),
        (24532.0, +16.5, "foliage_vn_wild_banana_slope_clump"), (24552.0, +24.0, "foliage_vn_wild_banana_slope_clump"),
        (24542.0, +34.0, "foliage_vn_wild_banana_slope_clump"), (24416.0, +24.0, "foliage_vn_wild_banana_slope_clump"),
        (24438.0, +24.0, "foliage_vn_wild_banana_slope_clump"), (24472.0, +24.0, "foliage_vn_wild_banana_slope_clump"),
        (24498.0, +24.0, "foliage_vn_wild_banana_slope_clump"), (24456.0, +10.2, "shrub_vn_pass_verge_ferns_strip"),
        (24476.0, +10.2, "shrub_vn_pass_verge_ferns_strip"), (24496.0, +10.2, "shrub_vn_pass_verge_ferns_strip"),
        (24518.0, +10.5, "shrub_vn_pass_verge_ferns_strip"), (24536.0, +11.2, "shrub_vn_pass_verge_ferns_strip"),
        (24658.0, -12.0, "foliage_vn_wild_banana_slope_clump"), (24668.0, +12.0, "foliage_vn_wild_banana_slope_clump"),
        (24715.0, -13.0, "shrub_vn_pass_verge_ferns_strip"), (24725.0, +13.0, "shrub_vn_pass_verge_ferns_strip"),
        (24775.0, -13.0, "foliage_vn_wild_banana_slope_clump"), (24785.0, +13.0, "foliage_vn_wild_banana_slope_clump"),
    ):
        bx, bz = cor.xz(sv_rb, lv_rb)
        if _clear_water(bx, bz, 3.6, water_polys) and road_idx.min_clearance(bx, bz) >= 2.6 and not any(k1c.dist_to_poly_xz(bx, bz, fp) < 2.2 for _, fp in all_lot_polys):
            sc_rb = round(rng.uniform(0.98, 1.24), 2)
            fol_out.append({"asset": ast_rb, "asset_type": ast_rb, "pos": [r2(bx), r2(float(dem_y_fn(bx, bz)) - 0.14), r2(bz)], "yaw_rad": round(wrap_pi(cor.yaw_at(clamp(sv_rb, k1c.S_START_M, k1c.S_END_M)) + rng.uniform(-0.4, 0.4)), 3), "scale": [sc_rb, round(sc_rb * 1.08, 2), sc_rb], "tint_rgb": _pt(), "s_m": sv_rb, "lateral_m": lv_rb, "belt": 1, "km_tag": "km01"})

    for sv_wb in range(23875, 24200, 30):
        for side_wb in (-1.0, 1.0):
            if side_wb > 0 and 24055 <= sv_wb <= 24172: continue
            lv_wb = side_wb * (k1c.width_km01(float(sv_wb)) * 0.5 + rng.uniform(5.2, 10.5)); bx, bz = cor.xz(float(sv_wb), lv_wb); sc_b = round(rng.uniform(0.94, 1.20), 2)
            if _clear_water(bx, bz, 5.0, water_polys) and road_idx.min_clearance(bx, bz) >= 3.0 and not any(k1c.dist_to_poly_xz(bx, bz, fp) < 3.5 for _, fp in all_lot_polys) and not any(obb_overlap_sat(obb_corners_xz(bx, bz, 6.2 * sc_b, 4.6 * sc_b, cor.yaw_at(float(sv_wb))), bo, pad=0.45) for bo in bldg_obbs):
                fol_out.append({"asset": "foliage_vn_wild_banana_slope_clump", "asset_type": "foliage_vn_wild_banana_slope_clump", "pos": [r2(bx), r2(float(dem_y_fn(bx, bz)) - 0.14), r2(bz)], "yaw_rad": round(wrap_pi(cor.yaw_at(float(sv_wb)) - side_wb * math.pi * 0.5), 3), "scale": [sc_b, round(sc_b * 1.05, 2), sc_b], "tint_rgb": _pt(), "s_m": float(sv_wb), "lateral_m": r2(lv_wb), "belt": 1, "km_tag": "km01"})

    # Optimized Macro Jungle Carpets (<= 370 m inside 20m Far Skirt adaptive ridge zone; prunes occluded duplicates -> SB <= 322k Prims!)
    macro_pts: list[tuple[float, float]] = []
    def _try_macro(s_val: float, l_val: float, sc_lo: float, sc_hi: float, min_sep: float, min_rd: float = 14.0) -> None:
        if abs(l_val) > 370.0: return
        wx, wz = cor.xz(s_val, l_val); yc = float(dem_y_fn(wx, wz))
        if l_val > 0.0 and k1c.is_open_valley_vista(s_val, 1.0) and l_val < 34.0: return
        if l_val > 0.0 and k1c.is_open_valley_vista(s_val, 1.0) and l_val < 82.0 and (yc + 16.0) > (k1c.y_ground(s_val) - 5.0): return
        if not (_clear_water(wx, wz, 8.5, water_polys) and road_idx.min_clearance(wx, wz) >= min_rd): return
        if any(k1c.dist_to_poly_xz(wx, wz, fp) < 6.0 for _, fp in all_lot_polys) or any(math.hypot(wx - mx, wz - mz) < min_sep for mx, mz in macro_pts): return
        gx = (float(dem_y_fn(wx + 8.0, wz)) - float(dem_y_fn(wx - 8.0, wz))) / 16.0; gz = (float(dem_y_fn(wx, wz + 8.0)) - float(dem_y_fn(wx, wz - 8.0))) / 16.0
        gmag = math.hypot(gx, gz); sl_rad = math.atan(gmag); is_steep = math.degrees(sl_rad) >= 18.0
        sc = round(rng.uniform(sc_lo, sc_hi), 2); yw = round(wrap_pi(math.atan2(-gx / max(gmag, 1e-5), -gz / max(gmag, 1e-5)) if is_steep else rng.uniform(-math.pi, math.pi)), 3)
        if any(obb_overlap_sat(obb_corners_xz(wx, wz, 22.0 * sc, 18.0 * sc, yw), bo, pad=0.8) for bo in bldg_obbs): return
        macro_pts.append((wx, wz))
        ent_m: dict[str, Any] = {"asset": "forest_vn_macro_jungle_carpet", "asset_type": "forest_vn_macro_jungle_carpet", "pos": [r2(wx), r2(yc - (2.45 if is_steep else 0.45)), r2(wz)], "yaw_rad": yw, "scale": [round(sc * (0.90 if is_steep else 1.0), 2), round(sc * (1.20 if is_steep else 1.06), 2), round(sc * (0.90 if is_steep else 1.0), 2)], "tint_rgb": _pt(), "s_m": r2(s_val), "lateral_m": r2(l_val), "belt": 2 if abs(l_val) < 96.0 else 3, "km_tag": "km01"}
        if is_steep: ent_m["no_ground_snap"] = True; ent_m["pitch_rad"] = round(clamp(sl_rad * 0.30, 0.0, math.radians(12.0)), 4)
        fol_out.append(ent_m)

    # Priority Hero Slopes (QA-V0228-P1-02): Left Gateway, Upper Left Ridge, Right Sub-Guardrail/Dome & Scenic Cont flanks!
    for sv_p, lv_p in (
        (24198.0, -32.0), (24222.0, -34.0), (24246.0, -34.0), (24212.0, -56.0), (24244.0, -58.0),
        (24475.0, -72.0), (24515.0, -72.0), (24555.0, -68.0), (24595.0, -66.0), (24635.0, -68.0), (24685.0, -72.0),
        (24535.0, -112.0), (24585.0, -114.0), (24635.0, -114.0), (24695.0, -114.0), (24740.0, -74.0),
        (24435.0, +36.0), (24472.0, +36.0), (24502.0, +34.0), (24522.0, +32.0), (24546.0, +36.0),
        (24572.0, +48.0), (24598.0, +52.0), (24535.0, +62.0), (24565.0, +72.0),
        (24645.0, -34.0), (24695.0, -34.0), (24755.0, -36.0), (24655.0, +34.0), (24710.0, +34.0), (24765.0, +36.0),
    ):
        _try_macro(sv_p, lv_p, 1.02, 1.26, 22.0, min_rd=12.0)

    # Left hillside & TT. Da M'ri outer slopes (efficient non-duplicated grid; skips deep back-cliff occluded cells!)
    for lat_abs, step_s, min_sep in ((46.0, 48.0, 40.0), (102.0, 56.0, 46.0), (168.0, 64.0, 54.0), (246.0, 74.0, 62.0), (330.0, 86.0, 72.0)):
        s_cur = 22960.0 if lat_abs >= 140.0 else 23845.0
        while s_cur <= 24680.0:
            _try_macro(s_cur + rng.uniform(-3.0, 3.0), -(lat_abs + rng.uniform(-3.0, 3.0)), 1.12, 1.38, min_sep)
            if s_cur <= 24050.0: _try_macro(s_cur + rng.uniform(-3.0, 3.0), +(lat_abs + rng.uniform(-3.0, 3.0)), 1.12, 1.38, min_sep)
            s_cur += step_s

    # Lush Opposite Valley Slope (Shot 10: lat=+44..+365, s=24,060..24,700) — full coverage with clean 32-44m brick grid!
    for row_i, lat_v in enumerate((46.0, 82.0, 122.0, 166.0, 214.0, 266.0, 322.0, 366.0)):
        step_v = 34.0 if lat_v <= 170.0 else 42.0; sep_v = 28.0 if lat_v <= 170.0 else 36.0
        s_v = 24060.0 + (row_i % 2) * (step_v * 0.5)
        while s_v <= 24700.0:
            _try_macro(s_v + rng.uniform(-3.0, 3.0), lat_v + rng.uniform(-3.0, 3.0), 1.18, 1.46, sep_v)
            s_v += step_v

    fern_pts: list[tuple[float, float]] = []
    for side in (-1.0, 1.0):
        sf = 23860.0 + (4.5 if side > 0 else 0.0)
        while sf <= 24555.0:
            if (23925.0 <= sf <= 23978.0) or (side > 0 and 24062.0 <= sf <= 24168.0) or (side < 0 and 24045.0 <= sf <= 24088.0): sf += 11.0; continue
            lv_f = side * (k1c.width_km01(sf) * 0.5 + (2.75 if side > 0 else 3.30)); fx, fz = cor.xz(sf, lv_f); yw_f = round(wrap_pi(cor.yaw_at(sf) + math.pi * 0.5), 4)
            if _clear_water(fx, fz, 4.5, water_polys) and road_idx.min_clearance(fx, fz) >= 2.0 and road_idx.min_sidewalk_clearance(fx, fz) >= 0.45 and not any(k1c.dist_to_poly_xz(fx, fz, fp) < 4.5 for _, fp in all_lot_polys) and not any(math.hypot(fx - sx, fz - sz) < 2.2 for sx, sz in sign_lamp_pts) and not any(math.hypot(fx - ox, fz - oz) < 7.5 for ox, oz in fern_pts) and not any(obb_overlap_sat(obb_corners_xz(fx, fz, 9.2, 2.5, yw_f), bo, pad=0.4) for bo in bldg_obbs):
                fern_pts.append((fx, fz))
                fol_out.append({"asset": "shrub_vn_pass_verge_ferns_strip", "asset_type": "shrub_vn_pass_verge_ferns_strip", "pos": [r2(fx), r2(float(dem_y_fn(fx, fz)) - 0.10), r2(fz)], "yaw_rad": yw_f, "scale": [round(rng.uniform(0.92, 1.16), 2), round(rng.uniform(0.75, 1.02), 2), 1.0], "tint_rgb": _pt(), "s_m": r2(sf), "lateral_m": r2(lv_f), "belt": 1, "km_tag": "km01"})
            sf += rng.uniform(10.5, 13.0)

    # Stage-23A 3D Far Mountain Ridge Massifs: strictly >= 180 m inside DEM bbox & embedded -18 m below min footprint + 160m Far Skirt DEM!
    dx0, dx1, dz0, dz1 = float(dem_hf["x_min"]), float(dem_hf["x_max"]), float(dem_hf["z_min"]), float(dem_hf["z_max"])
    def _min_massif_dem(mx: float, mz: float, sc: float, yw: float) -> float:
        hw, hd = 70.0 * sc, 42.5 * sc; c, s = math.cos(yw), math.sin(yw)
        pts = [(mx, mz)] + [(mx + c * lx + s * lz, mz - s * lx + c * lz) for lx in (-hw, 0.0, hw) for lz in (-hd, 0.0, hd)] + [(mx + ox, mz + oz) for ox in (-160.0, 160.0) for oz in (-160.0, 160.0)]
        return min(float(dem_y_fn(px, pz)) for px, pz in pts)

    for sv_rm, lv_rm, sc_rm, dyw_rm, tint_rm in (
        (23350.0, -340.0, 1.08, 0.25, [0.76, 0.90, 0.84]), (23720.0, -355.0, 1.16, -0.40, [0.73, 0.88, 0.85]),
        (24080.0, -345.0, 1.24, 0.55, [0.74, 0.89, 0.83]), (24380.0, -330.0, 1.28, -0.20, [0.71, 0.86, 0.85]),
        (24560.0, -295.0, 1.32, 0.15, [0.70, 0.85, 0.86]), (23420.0, +340.0, 1.10, -0.30, [0.75, 0.89, 0.84]),
        (23780.0, +350.0, 1.18, 0.20, [0.73, 0.88, 0.85]), (24100.0, +345.0, 1.26, -0.45, [0.72, 0.87, 0.86]),
        (24340.0, +330.0, 1.32, 0.35, [0.71, 0.86, 0.86]), (24540.0, +315.0, 1.35, -0.50, [0.70, 0.85, 0.87]),
        (24640.0, +195.0, 1.25, 0.18, [0.72, 0.86, 0.86]), (24650.0, -175.0, 1.28, -0.28, [0.71, 0.85, 0.86]),
    ):
        mx, mz = cor.xz(sv_rm, lv_rm)
        if not (dx0 + 180.0 <= mx <= dx1 - 180.0 and dz0 + 180.0 <= mz <= dz1 - 180.0): continue
        yw_rm = round(wrap_pi(cor.yaw_at(clamp(sv_rm, k1c.S_START_M, k1c.S_END_M)) + dyw_rm), 4)
        min_dy = _min_massif_dem(mx, mz, sc_rm, yw_rm)
        y_seat = r2(min_dy - 18.0)
        assert y_seat <= min_dy - 12.0, f"Massif not deeply embedded: {y_seat} > {min_dy - 12.0}"
        fol_out.append({"asset": "forest_vn_baoloc_ridge_massif", "asset_type": "forest_vn_baoloc_ridge_massif", "pos": [r2(mx), y_seat, r2(mz)], "yaw_rad": yw_rm, "scale": [sc_rm, round(sc_rm * 1.18, 2), sc_rm], "tint_rgb": tint_rm, "s_m": sv_rm, "lateral_m": lv_rm, "belt": 3, "no_ground_snap": True, "km_tag": "km01"})

    existing_pts = [(float(f["pos"][0]), float(f["pos"][2]), 5.5) for f in fol_out if not str(f.get("asset") or "").startswith("shrub_")]
    for pf in place_organic_foliage(cor, cands, road_idx, bldg_obbs, rng, existing_pts=existing_pts, min_road=3.4, min_tree_gap=7.5, dem_y_fn=dem_y_fn):
        px, pz = float(pf["pos"][0]), float(pf["pos"][2])
        if _clear_water(px, pz, 5.5, water_polys) and not any(k1c.dist_to_poly_xz(px, pz, fp) < 2.2 for _, fp in all_lot_polys):
            pf["km_tag"] = "km01"; pf["belt"] = max(int(pf.get("belt", 1)), 2 if abs(float(pf.get("lateral_m", 0.0))) > 26.0 else 1); fol_out.append(pf)
    # Final guard: strictly exclude ANY foliage from inside ANY paved_lot polygon (QA-V0228-P1-03!)
    return [f for f in fol_out if not any(point_in_polygon_xz(float(f["pos"][0]), float(f["pos"][2]), fp) for _, fp in all_lot_polys)]

def build_survey_evidence_s05(dem_hf: dict[str, Any]) -> dict[str, Any]:
    sv_raw = json.load(open(SV_EV_PATH, "r", encoding="utf-8"))
    return {"km01": build_km_survey_evidence(blueprint_path=BLUEPRINT_REL, streetview_dir=sv_raw["streetview_dir"], samples_spec=sv_raw["streetview_sha256_samples"], satellite_refs=["seg_05_km01_esri_z18.jpg", "metric_seg_05_km01.png", "surface_seg_05_km01.png"], sat_dir=SAT_DIR, geo_scouting_ref="_staging/geo/seg_05_deo_baoloc_km01_real_geo.json", counts=sv_raw, vertical_profile_lock={"max_join_dy_m": 0.0, "connector_in_y_locked": True, "connector_in_y_m": k1c.Y_START, "damri_valley_y_m": k1c.Y_VALLEY_FLOOR, "fuel_terrace_y_m": k1c.Y_FUEL, "cau_damre_deck_y_m": k1c.Y_BRIDGE, "suoi_damre_water_y_m": k1c.WATER_Y_DAMRE_M, "rest_terrace_y_m": k1c.Y_REST, "connector_out_y_m": k1c.Y_END, "streetview_slope_verified": True}, dem_source={"provider": "AWS Mapzen/Copernicus Terrarium 30m DEM (Street-View Vertical Lock)", "elev_min_m": float(dem_hf["elev_min_m"]), "elev_max_m": float(dem_hf["elev_max_m"])}, staging_archived=False, repo_root=REPO_ROOT)}

def sync_manifests_s05(cor: CorridorFrame, net: dict[str, Any]) -> dict[str, Any]:
    dm_x, dm_z = cor.xz(23269.0, 0.0); br_x, br_z = cor.xz(23951.0, 0.0); ta_x, ta_z = cor.xz(24570.0, 0.0)
    zones_update = {
        "tt_damri": {"label_vi": "TT. Đạ M'ri (QL.20)", "label_en": "Da M'ri Town (QL.20)", "sector_id": k1c.SECTOR_ID, "s_m": 23260.0, "s_start": 22920.0, "s_end": 23680.0, "lateral_offset_m": 3.2, "speed_limit_kmh": 50, "selectable": False},
        "tram_xang_damri": {"label_vi": "Trạm Xăng Dầu Đạ M'ri", "label_en": "Da M'ri Fuel Station", "sector_id": k1c.SECTOR_ID, "s_m": k1c.S_FUEL_M, "s_start": 23680.0, "s_end": 23930.0, "lateral_offset_m": 3.2, "speed_limit_kmh": 50, "selectable": False},
        "cau_damre": {"label_vi": "Cầu Đạ M'Rê", "label_en": "Da M'Re Bridge", "sector_id": k1c.SECTOR_ID, "s_m": 23951.0, "s_start": 23930.0, "s_end": 23972.0, "lateral_offset_m": 3.2, "speed_limit_kmh": 50, "selectable": False},
        "deo_baoloc_foot": {"label_vi": "Chân Đèo Bảo Lộc (QL.20)", "label_en": "Bao Loc Pass Foot (QL.20)", "sector_id": k1c.SECTOR_ID, "s_m": k1c.S_SPAWN_BAOLOC_FOOT_M, "s_start": 23972.0, "s_end": 24250.0, "lateral_offset_m": 3.2, "speed_limit_kmh": 40, "selectable": True},
        "deo_baoloc_climb": {"label_vi": "Cửa Ngõ Leo Đèo Bảo Lộc", "label_en": "Bao Loc Pass Opening Climb", "sector_id": k1c.SECTOR_ID, "s_m": 24360.0, "s_start": 24250.0, "s_end": k1c.S_END_M, "lateral_offset_m": 2.6, "speed_limit_kmh": 40, "selectable": False},
    }
    pois_add = [
        {"id": "poi_tt_damri", "kind": "landmark", "label_vi": "TT. Đạ M'ri - Ngã Ba Nguyễn Văn Cừ", "label_en": "Da M'ri Town - Nguyen Van Cu Jct", "s_m": 23269.0, "x": r2(dm_x), "z": r2(dm_z), "zone_id": "tt_damri"},
        {"id": "poi_tram_xang_damri", "kind": "fuel", "label_vi": "Trạm Xăng Dầu Đạ M'ri (QL.20)", "label_en": "Da M'ri Fuel Station (QL.20)", "s_m": k1c.S_FUEL_M, "x": r2(net["fuel_lane_pos"][0]), "z": r2(net["fuel_lane_pos"][2]), "zone_id": "tram_xang_damri"},
        {"id": "poi_cau_damre", "kind": "landmark", "label_vi": "Cầu Đạ M'Rê - Suối Đạ M'Rê", "label_en": "Da M'Re Bridge & Stream", "s_m": 23951.0, "x": r2(br_x), "z": r2(br_z), "zone_id": "cau_damre"},
        {"id": "poi_chan_deo_baoloc_rest", "kind": "rest", "label_vi": "Trạm Dừng Chân & Kiểm Tra Phanh Chân Đèo Bảo Lộc (+6h)", "label_en": "Bao Loc Pass Foot Rest & Brake-Check Bay (+6h)", "s_m": k1c.S_REST_M, "x": r2(net["rest_lane_pos"][0]), "z": r2(net["rest_lane_pos"][2]), "zone_id": "deo_baoloc_foot"},
        {"id": "poi_cong_deo_baoloc", "kind": "pass", "label_vi": "Cổng Chào QCVN Đèo Bảo Lộc (Dài 10km - Dốc 10%)", "label_en": "Bao Loc Pass QCVN Gateway (10 km / 10% Grade)", "s_m": k1c.S_GATEWAY_M, "x": r2(net["gateway_pos"][0]), "z": r2(net["gateway_pos"][2]), "zone_id": "deo_baoloc_foot"},
        {"id": "poi_seg05_km01_turnaround", "kind": "terminal", "label_vi": "Cửa Ngõ Đèo Bảo Lộc (Quay Đầu Km 24.58)", "label_en": "Bao Loc Pass Opening Climb (Km 24.58 Turnaround)", "s_m": 24570.0, "x": r2(ta_x), "z": r2(ta_z), "zone_id": "deo_baoloc_climb"},
    ]
    cps_add = [{"x": r2(cor.xz(float(sv), 0.0)[0]), "y": r2(k1c.y_ground(float(sv))), "z": r2(cor.xz(float(sv), 0.0)[1]), "width_m": r2(k1c.width_km01(float(sv))), "bank_deg": k1c.bank_deg_km01(float(sv)), "zone": "tt_damri" if sv < 23680 else ("tram_xang_damri" if sv < 23930 else ("cau_damre" if sv < 23972 else ("deo_baoloc_foot" if sv < 24250 else "deo_baoloc_climb")))} for sv in range(22940, 24581, 20)]
    sector_entry = {"id": k1c.SECTOR_ID, "index": 5, "s_start_m": k1c.S_START_M, "s_end_m": k1c.S_END_M, "data_path": f"res://data/routes/rt01_saigon_dalat/sectors/{k1c.SECTOR_ID}.json", "json_path": f"res://data/routes/rt01_saigon_dalat/sectors/{k1c.SECTOR_ID}.json", "baked_path": f"res://assets/routes_baked/rt01_saigon_dalat/{k1c.SECTOR_ID}.scn", "connector_in": net["connector_in"], "connector_out": net["connector_out"]}
    res = sync_route_manifests(ROUTE_MANIFEST_PATH, CATALOG_MANIFEST_PATH, sector_entry, DISPLAY_NAME_VI, k1c.S_END_M, zones_update=zones_update, pois_replace_ids=("poi_seg04_km03_turnaround",), pois_add=pois_add, control_points_replace_zones=("tt_damri", "tram_xang_damri", "cau_damre", "deo_baoloc_foot", "deo_baoloc_climb"), control_points_add=cps_add, expected_selectable_zones=SELECTABLE_ZONES_15)
    for mp in (ROUTE_MANIFEST_PATH, CATALOG_MANIFEST_PATH):
        doc = json.load(open(mp, "r", encoding="utf-8")); doc["display_name_en"] = DISPLAY_NAME_EN; _atomic_write_json(mp, doc)
    return res

def main() -> int:
    geo_km01, surf_km01, rng = json.load(open(GEO_PATH, "r", encoding="utf-8")), json.load(open(SURF_PATH, "r", encoding="utf-8")), random.Random(20260228)
    cor, meta = k1c.build_s05_km01_corridor(geo_km01); net = k1c.build_s05_km01_network(cor, meta)
    all_rivers = [net["damre_river"]]; water_polys = [[(float(p[0]), float(p[-1])) for p in rp["points_xz"]] for rp in all_rivers]
    road_idx = RoadClearanceIndex(net["edges"], net["scenic_roads"], net["junction_aprons"])
    bbox_xz, dem_hf, dem_y_fn = k1c.make_s05_km01_dem_heightfield(cor, geo_km01, meta, net["damre_river"])

    paved_lots, landuse_zones, terrain_zones, horizons, valley_mist_layers = build_s05_surfaces_and_horizons(cor, surf_km01, road_idx, water_polys)
    hero_pack = k1c.build_s05_heroes_and_river_scene(cor, net, road_idx, paved_lots, dem_y_fn, rng)
    buildings, stall_props, rev62_fol, rev62_props, rev62_lu, bldg_obbs = build_s05_structures(cor, geo_km01, road_idx, hero_pack["hero_obbs"], all_rivers, net, dem_y_fn, rng)
    landuse_zones.extend(rev62_lu)
    lot_records = [(lt.get("flat_terrace") is True, float(lt["y"]) if lt.get("y") is not None else None, [(float(p[0]), float(p[-1])) for p in (lt.get("points_xz") or ())]) for lt in paved_lots if len(lt.get("points_xz") or ()) >= 3]
    props, wires, fences, sign_lamp_pts, veh_pts = build_s05_props_wires_fences(cor, road_idx, bldg_obbs, buildings, stall_props, hero_pack["water_props"], rev62_props, lot_records, all_rivers, net, dem_y_fn, rng)
    foliage = build_s05_foliage_and_massifs(cor, road_idx, bldg_obbs, all_rivers, hero_pack["river_reeds"], rev62_fol, lot_records, veh_pts, sign_lamp_pts, dem_hf, dem_y_fn, rng)

    sector_payload: dict[str, Any] = {
        "sector_id": k1c.SECTOR_ID, "route_id": "rt01_saigon_dalat", "format_version": 2, "seam_audit_version": 2,
        "stage": "v0.2.28_km01", "index": 5, "s_start_m": k1c.S_START_M, "s_end_m": k1c.S_END_M,
        "total_length_m": k1c.KM01_LEN_M, "water_y_m": k1c.WATER_Y_DAMRE_M, "origin_gps": geo_km01["origin_gps"],
        "bbox_metric_xz": bbox_xz, "connector_in": net["connector_in"], "connector_out": net["connector_out"],
        "survey_evidence": build_survey_evidence_s05(dem_hf),
        "road_graph": {"nodes": net["nodes"], "edges": net["edges"], "sector_connectors": {"in": net["connector_in"], "out": net["connector_out"]}},
        "junction_aprons": net["junction_aprons"], "dem_heightfield": dem_hf, "river_polygons": all_rivers,
        "bridge_spans": net["bridge_spans"], "mountain_pass_spans": net["mountain_pass_spans"], "rumble_strips": net["rumble_strips"],
        "retaining_walls": [], "guardrail_spans": [], "hero_placements": hero_pack["heroes"], "hero_pois": hero_pack["heroes"],
        "buildings": buildings, "foliage": foliage, "verge_clutter": make_verge_clutter_config(density_scale=0.74, vis_range_m=92.0, max_instances=1800),
        "props": props, "interact_zones": net["interact_zones"], "median_planters": False, "median_breaks": [], "crosswalks": [],
        "overhead_wires": wires, "fences": fences, "road_details": {"lane_arrows": [], "stop_lines": [], "box_junctions": [], "bay_markings": [], "storm_grates": []},
        "city_blocks": [], "treeline_curtains": [], "landuse_zones": landuse_zones, "terrain_zones": terrain_zones,
        "paved_lots": paved_lots, "scenic_roads": net["scenic_roads"], "horizon_25d_ribbons": horizons,
        "valley_mist_layers": valley_mist_layers, "far_ring_band": "highland_pass",
    }

    aabbs_3d = load_catalog_aabbs_3d(REPO_ROOT)
    sp_stats = solve_sector_spatial(sector_payload, REPO_ROOT, aabbs=aabbs_3d, road_clearance=road_idx, add_lot_tree_curbs=True)
    sp_audit = audit_sector_spatial(sector_payload, REPO_ROOT, aabbs=aabbs_3d)
    assert sum(sp_audit["counts"].values()) == 0, f"seg_05 spatial conflicts remain: {sp_audit['counts']} :: { {k: v[:2] for k, v in sp_audit['issues'].items() if v} }"
    sector_payload["v0227_spatial_verified"] = True

    audit_res = validate_sector_payload(sector_payload, road_idx=road_idx, corridor=cor, y_fn=k1c.y_ground, max_step_m=0.015, min_turn_radius_m=21.5, min_foliage_sw_clearance_m=0.10, max_dem_poke_m=-0.02)
    max_grade, g_eid, g_s = _max_mainline_grade_pct([e for e in net["edges"] if e.get("is_mainline")])
    assert 6.5 <= max_grade <= 8.2, f"Opening climb grade {max_grade}% outside [6.5..8.2%] at {g_eid} s={g_s}m!"
    used = {str(it.get("asset") or it.get("asset_type") or "") for k in ("hero_placements", "buildings", "foliage", "props") for it in sector_payload[k]}
    assert not (STAGE23A_REQUIRED - used), f"Missing Stage-23A asset(s): {sorted(STAGE23A_REQUIRED - used)}"
    assert not audit_text_neutrality_and_emoji(json.dumps(sector_payload, ensure_ascii=False)), "Neutrality/Emoji violation!"
    ml_pts = [(s[1], s[3]) for s in cor.samples[::4]]
    for h in horizons:
        min_hd = min(math.hypot(float(p[0]) - mx, float(p[1]) - mz) for p in h["points_xz"] for mx, mz in ml_pts)
        assert min_hd >= 680.0, f"Horizon {h['id']} too close to mainline: {min_hd:.1f}m < 680m!"
    reeds_cnt = sum(1 for f in sector_payload["foliage"] if f.get("asset") == "foliage_vn_river_reeds_clump")
    assert reeds_cnt >= 8, f"Expected >= 8 Suoi Da M'Re reeds, got {reeds_cnt}"
    # Hard QA-V0228-P1-03 guard: 0 uncurbed trees/shrubs/bamboo inside ANY paved_lots polygon!
    curb_pts = [(float(p["pos"][0]), float(p["pos"][2])) for p in sector_payload["props"] if "planter_curb" in str(p.get("asset") or p.get("asset_type") or "")]
    lot_polys_all = [[(float(pt[0]), float(pt[-1])) for pt in (lt.get("points_xz") or ())] for lt in sector_payload["paved_lots"] if len(lt.get("points_xz") or ()) >= 3]
    unc_in_lots = [
        f for f in sector_payload["foliage"]
        if any(point_in_polygon_xz(float(f["pos"][0]), float(f["pos"][2]), lp) for lp in lot_polys_all)
        and not any(math.hypot(float(f["pos"][0]) - cx, float(f["pos"][2]) - cz) <= 1.2 for cx, cz in curb_pts)
    ]
    assert not unc_in_lots, f"QA-V0228-P1-03: {len(unc_in_lots)} uncurbed foliage item(s) inside paved_lots: {unc_in_lots[:2]}"
    massifs = [f for f in sector_payload["foliage"] if f.get("asset") == "forest_vn_baoloc_ridge_massif"]
    assert len(massifs) >= 8, f"Expected >= 8 embedded ridge massifs, got {len(massifs)}"
    dx0, dx1, dz0, dz1 = float(dem_hf["x_min"]), float(dem_hf["x_max"]), float(dem_hf["z_min"]), float(dem_hf["z_max"])
    for mf in massifs:
        mx, my, mz = float(mf["pos"][0]), float(mf["pos"][1]), float(mf["pos"][2])
        assert dx0 + 180.0 <= mx <= dx1 - 180.0 and dz0 + 180.0 <= mz <= dz1 - 180.0, f"Massif outside DEM inner margin: {mf['pos']}"
        assert my <= float(dem_y_fn(mx, mz)) - 12.0, f"Massif not embedded <= dem_y-12m: y={my} dem={dem_y_fn(mx, mz)}"

    aabbs_xz = load_catalog_true_aabbs()
    pw_s05 = v0218.audit_sector(sector_payload, aabbs_xz)
    assert pw_s05["total_issues"] == 0, f"seg_05 pole/wire/lamp 8-check audit failed: {pw_s05}"

    text_out = dump_compact_route_json(sector_payload)
    write_compact_route_json(SEG05_JSON_PATH, sector_payload)

    audit_s04, pw_s04 = retire_seg04_km03_frontier(aabbs_xz)
    man_res = sync_manifests_s05(cor, net)
    _cnt = lambda lst, ast: sum(1 for it in lst if (it.get("asset") or it.get("asset_type")) == ast)
    c_out = net["connector_out"]
    print(
        f"[OK] Wrote {SEG05_JSON_PATH} ({len(text_out.encode('utf-8')) / 1024.0:.1f} KB, 1.66 km)\n"
        f"     connector_out n_ml_24580: pos={c_out['pos']} tan={c_out['tangent']} yaw={c_out['yaw_rad']} ({c_out['yaw_deg']}deg) w={c_out['width_m']}m\n"
        f"     Curves R_min: {k1c.CURVE_MIN_RADII} | max_grade={max_grade:.2f}% ({g_eid} s={g_s}m) | DEM=[{dem_hf['elev_min_m']}..{dem_hf['elev_max_m']}m]\n"
        f"     Stage23A: basalt_cliffs={_cnt(sector_payload['buildings'],'kit_vn_baoloc_wet_basalt_cliff')} buttresses={_cnt(sector_payload['buildings'],'kit_vn_pass_concrete_buttress_wall')} "
        f"giants={_cnt(sector_payload['foliage'],'tree_vn_baoloc_rainforest_giant')} massifs={_cnt(sector_payload['foliage'],'forest_vn_baoloc_ridge_massif')} "
        f"macro={_cnt(sector_payload['foliage'],'forest_vn_macro_jungle_carpet')} ferns={_cnt(sector_payload['foliage'],'shrub_vn_pass_verge_ferns_strip')} reeds={reeds_cnt}\n"
        f"     Totals: bldg={len(sector_payload['buildings'])} fol={len(sector_payload['foliage'])} props={len(sector_payload['props'])} wires={len(sector_payload['overhead_wires'])} lu={len(sector_payload['landuse_zones'])}\n"
        f"     Spatial Solver: {sp_stats} | Audit counts: {sp_audit['counts']} | Pole/Wire issues: s05={pw_s05['total_issues']} s04={pw_s04['total_issues']}\n"
        f"     Audit: overlaps={audit_res['overlap_count']} aprons={audit_res['apron_issue_count']} step={audit_res['max_step_m']:.4f}m dem_poke={audit_res['max_dem_poke']:+.3f}m unique_GLBs={audit_res['unique_assets']}\n"
        f"     Manifests: {man_res['distance_km']} km | sectors={man_res['sectors_count']} | selectable={len(man_res['selectable_zones'])} | pois={man_res['pois_count']}"
    )
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
