#!/usr/bin/env python3
"""Stage D Builder — seg_04_tanphu_madagui Km 03: Deo Chuoi Mountain Pass (v0.2.24, BSVN-044).

Closes Sector 5 seamlessly from Km 02 (n_ml_20760, s = 20,760 -> 22,920 m, seg_04 = 5.40 km, rt01 = 22.92 km):
  - Preserves 100% of Km 01 + Km 02 (17,520..20,760 m) & survey_evidence.km01/km02 while retiring Km 02 turnaround
  - Intensive 8.5-10.0% continuous climb (+161.5 m -> Dinh Deo Chuoi Y = 240.00 m, 350 m ASL)
  - 5 authentic mountain curves (Curve 1 CCW, Hairpin 1 CW R~29.8m, Hairpin 2 CCW R~27.6m, Curves 3-4 S-bend)
    with apex widening (10.2 -> 12.4 m), superelevation (+-4.0..5.2 deg) & asymmetric MountainPassMesher spans
  - Cau Can Deo Chuoi (52 m viaduct) bridging Suoi Deo Chuoi ravine (mossy_rip_rap, granite boulders & reeds)
  - Duong Lanh Nan / Bai Kiem Tra Phanh (sr_deochuoi_escape_ramp + hero_deochuoi_escape_ramp_portal + flat terrace)
  - Dinh Deo Chuoi Viewpoint (sr_deochuoi_summit_rest + hero_deochuoi_summit_viewpoint + LIVE RestBayTrigger +6h)
  - 3+1 Open Valley Vistas, 6 QCVN rumble_strips, 6 convex mirrors, 22 chevron signs, 8 slope sign sets,
    ~55 wild banana slope clumps, ~42 tall bamboo clumps, 9 flush parked vehicles, synced poles/wires
  - Selectable Spawn Zone #14 deo_chuoi + locked connector_out n_ml_22920 facing TT. Da M'ri / Deo Bao Loc (seg_05).
"""

from __future__ import annotations

import json, math, os, random, sys
from typing import Any

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
PIPELINE_DIR = os.path.abspath(os.path.join(SCRIPT_DIR, ".."))
REPO_ROOT = os.path.abspath(os.path.join(PIPELINE_DIR, "..", ".."))
for _p in (PIPELINE_DIR, SCRIPT_DIR):
    if _p not in sys.path: sys.path.insert(0, _p)

import build_seg04_km01 as km01
import build_seg04_km02 as km02
import build_seg04_km03_corridor as k3c
import v0215_rev64_overhaul as v0215
import v0218_pole_wire_overhaul as v0218
from corridor_kit.clearance import RoadClearanceIndex, obb_corners_xz, obb_overlap_sat, point_in_polygon_xz
from corridor_kit.geometry import CorridorFrame, clamp, r2, wrap_pi
from corridor_kit.packaging import (
    _atomic_write_json, audit_text_neutrality_and_emoji, build_km_survey_evidence,
    load_sector_prefix_and_strip_frontier, sync_route_manifests, validate_sector_payload,
)
from corridor_kit.scenery import (
    VN_CAR_TINTS, VN_COACH_TINTS, VN_TRUCK_TINTS, build_open_lot_horizon_breakers, build_synced_pole_wire_run,
    fill_belt23_sightlines, make_verge_clutter_config, place_organic_foliage,
)

GEO_KM03_PATH = os.path.join(REPO_ROOT, "_staging", "geo", "seg_04_tanphu_madagui_km03_real_geo.json")
SURF_KM03_PATH = os.path.join(REPO_ROOT, "_staging", "geo", "seg_04_km03_surface_proposals.json")
SV_EV_KM03_PATH = os.path.join(REPO_ROOT, "_staging", "geo", "seg_04_km03_sv_evidence.json")
SAT_DIR = os.path.join(REPO_ROOT, "_staging", "geo", "satellite")
BLUEPRINT_KM03_REL = "docs/studio/blueprints/seg_04_km03_streetview_blueprint.md"

SEG04_JSON_PATH, ROUTE_MANIFEST_PATH, CATALOG_MANIFEST_PATH = km01.SEG04_JSON_PATH, km01.ROUTE_MANIFEST_PATH, km01.CATALOG_MANIFEST_PATH
DISPLAY_NAME_VI = "TP.HCM -> Dầu Giây -> Tân Phú -> Madagui -> Đèo Chuối"
DISPLAY_NAME_EN = "HCMC -> Dau Giay -> Tan Phu -> Madagui -> Deo Chuoi"
SELECTABLE_ZONES_14 = (*km02.SELECTABLE_ZONES_13, "deo_chuoi")

ASSET_FOOTPRINTS: dict[str, tuple[float, float]] = {
    **km02.ASSET_FOOTPRINTS,
    "kit_vn_pass_rock_cut_cliff": (18.0, 7.5), "kit_vn_pass_gabion_retaining_wall": (16.0, 3.2),
    "prop_vn_pass_convex_mirror": (1.0, 0.7), "prop_vn_pass_chevron_sign": (1.5, 0.4), "prop_vn_pass_chevron_sign_left": (1.5, 0.4),
    "prop_vn_pass_slope_sign_set": (2.7, 0.5), "foliage_vn_wild_banana_slope_clump": (6.8, 5.2),
    "hero_deochuoi_summit_viewpoint": (26.0, 10.2), "hero_deochuoi_escape_ramp_portal": (13.1, 2.4),
    "forest_vn_macro_jungle_carpet": (42.0, 36.0), "shrub_vn_pass_verge_ferns_strip": (9.5, 2.6),
    "traffic_vn_coach_45": (2.72, 12.0), "traffic_vn_suv_pickup": (2.08, 5.49),
    "traffic_vn_sedan": (1.99, 4.63), "traffic_vn_box_truck": (2.35, 6.92), "traffic_vn_flatbed_truck": (2.47, 8.43),
}
STAGE20_REQUIRED = {
    "kit_vn_pass_rock_cut_cliff", "kit_vn_pass_gabion_retaining_wall", "prop_vn_pass_convex_mirror",
    "prop_vn_pass_chevron_sign", "prop_vn_pass_chevron_sign_left", "prop_vn_pass_slope_sign_set",
    "foliage_vn_wild_banana_slope_clump", "hero_deochuoi_summit_viewpoint", "hero_deochuoi_escape_ramp_portal",
    "forest_vn_macro_jungle_carpet", "shrub_vn_pass_verge_ferns_strip",
}


def _ribbon(cor: CorridorFrame, s0: float, s1: float, l0: float, l1: float, step: float = 14.0) -> list[list[float]]:
    n = max(1, int(math.ceil(abs(s1 - s0) / max(step, 2.0))))
    ss = [s0 + (s1 - s0) * (k / float(n)) for k in range(n + 1)]
    return [list(map(r2, cor.xz(sv, l0))) for sv in ss] + [list(map(r2, cor.xz(sv, l1))) for sv in reversed(ss)]


def _clear_water(wx: float, wz: float, margin_m: float, water_polys: list[list[tuple[float, float]]]) -> bool:
    return all(not point_in_polygon_xz(wx, wz, wp) and km02.k2c.dist_to_poly_xz(wx, wz, wp) >= margin_m for wp in water_polys)


def _expected_veh_surface_y(wx: float, wz: float, lot_records: list[tuple[bool, float | None, list[tuple[float, float]]]], dem_y_fn: Any) -> float:
    for is_ft, ly, poly in lot_records:
        if is_ft and ly is not None and point_in_polygon_xz(wx, wz, poly): return float(ly)
    for is_ft, _, poly in lot_records:
        if (not is_ft) and point_in_polygon_xz(wx, wz, poly): return float(dem_y_fn(wx, wz)) + 0.085
    return float(dem_y_fn(wx, wz))


def load_clean_km01_km02_prefix() -> tuple[dict[str, Any], list[list[list[float]]]]:
    """Idempotently extract locked seg_04 Km 01 + Km 02 prefix & strip temporary Km 02 frontier items."""
    p = load_sector_prefix_and_strip_frontier(
        SEG04_JSON_PATH, retire_edge_ids=("km02_seg04_turnaround_loop",),
        retire_apron_ids=("apron_s04_km02_turnaround_in", "apron_s04_km02_turnaround_out"),
        retire_interact_ids=("turnaround_seg04_km02",), strip_barrier_stub_edges=("ml_ql20_s04_madagui_hub",),
        retire_scenic_ids=("scenic_s04_km02_ql20_deochuoi_cont",),
        retire_horizon_ids=("horizon_seg04_km02_west", "horizon_seg04_km02_east", "horizon_seg04_km02_north"),
    )
    keep_tags = {"km01", "km02"}
    for key in ("junction_aprons", "scenic_roads", "hero_placements", "buildings", "foliage", "props", "interact_zones", "crosswalks", "overhead_wires", "fences", "landuse_zones", "terrain_zones", "paved_lots", "river_polygons", "bridge_spans", "retaining_walls", "guardrail_spans", "mountain_pass_spans", "rumble_strips"):
        p[key] = [it for it in (p.get(key) or []) if isinstance(it, dict) and it.get("km_tag") in keep_tags]
    rg = p["road_graph"]; rg["edges"] = [e for e in (rg.get("edges") or []) if e.get("km_tag") in keep_tags]
    kept_n = {str(e[k]) for e in rg["edges"] for k in ("from", "to")}
    rg["nodes"] = [n for n in (rg.get("nodes") or []) if n.get("km_tag") in keep_tags and str(n.get("id")) in kept_n]
    p["horizon_25d_ribbons"] = []
    se = p.get("survey_evidence") or {}
    assert "km01" in se and "km02" in se, "Missing survey_evidence.km01 or km02 in seg_04 prefix!"
    p["survey_evidence"] = {"km01": se["km01"], "km02": se["km02"]}

    ox, _, oz = (float(v) for v in k3c.CONNECTOR_KM02_OUT["pos"]); tx, _, tz = (float(v) for v in k3c.CONNECTOR_KM02_OUT["tangent"])
    _ds = lambda x, z: (x - ox) * tx + (z - oz) * tz
    for key in ("props", "buildings", "foliage"):
        p[key] = [it for it in p[key] if _ds(float(it["pos"][0]), float(it["pos"][2])) <= 2.0]
    p["overhead_wires"] = [w for w in p["overhead_wires"] if max(_ds(float(w["p0"][0]), float(w["p0"][2])), _ds(float(w["p1"][0]), float(w["p1"][2]))) <= 4.0]

    e_by_id = {str(e["id"]): e for e in rg["edges"]}
    ml_order = ("ml_ql20_s04_tanphu_orchards", "ml_ql20_s04_tanphu_market", "ml_ql20_s04_nga_ba_talai", "ml_ql20_s04_tanphu_north", "ml_ql20_s04_lamdong_border", "ml_ql20_s04_cau_da_huoai", "ml_ql20_s04_madagui_town", "ml_ql20_s04_madagui_hub")
    prefix_ml_cps = [list(e_by_id[eid]["control_points"]) for eid in ml_order]
    cor_k2 = CorridorFrame.from_control_points(k3c.S_SEC_START_M, prefix_ml_cps, k3c.y_ground_full, width_m=k3c.W_QL20, step_m=2.0)
    trim_lu = {"lu_s04_k2_rest_forest_e", "lu_s04_k2_north_forest_w", "lu_s04_k2_north_forest_e"}
    p["landuse_zones"] = [lu for lu in p["landuse_zones"] if str(lu.get("id", "")) not in trim_lu]
    for lid, s0, s1, l0, l1 in (("lu_s04_k2_rest_forest_e", 20512.0, 20760.0, 42.0, 320.0), ("lu_s04_k2_north_forest_w", 20650.0, 20760.0, -320.0, -7.2), ("lu_s04_k2_north_forest_e", 20668.0, 20760.0, 7.2, 42.0)):
        p["landuse_zones"].append({"id": lid, "kind": "green", "group": "green", "polygon_xz": _ribbon(cor_k2, s0, s1, l0, l1, step=16.0), "km_tag": "km02"})
    return p, prefix_ml_cps


def build_km03_structures(cor: CorridorFrame, road_idx: RoadClearanceIndex, hero_obbs: list[list[tuple[float, float]]], all_rivers: list[dict[str, Any]], dem_y_fn: Any, rng: random.Random) -> tuple[list[dict[str, Any]], list[dict[str, Any]], list[dict[str, Any]], list[dict[str, Any]], list[list[tuple[float, float]]]]:
    """Place continuous Taluy Duong rock-cut cliffs & gabion walls (Belt 1), foothills cottages, ridge crags & Belt 2-3."""
    water_polys = [[(float(p[0]), float(p[-1])) for p in rp["points_xz"]] for rp in all_rivers]
    placed_obbs, buildings = list(hero_obbs), []

    def _try_place(asset: str, wx: float, wz: float, yaw_b: float, belt: int, y_val: float, sc: float = 1.0, min_road: float = 1.2, pad_bldg: float = 0.25, no_snap: bool = True, tint: list[float] | None = None) -> bool:
        bw, bd = ASSET_FOOTPRINTS.get(asset, (10.0, 8.0))
        if not _clear_water(wx, wz, max(bw, bd) * sc * 0.45 + 3.0, water_polys): return False
        if not road_idx.obb_clear(wx, wz, bw * sc, bd * sc, yaw_b, min_gap_m=min_road): return False
        obb = obb_corners_xz(wx, wz, bw * sc, bd * sc, yaw_b)
        if any(obb_overlap_sat(obb, prev, pad=pad_bldg) for prev in placed_obbs): return False
        placed_obbs.append(obb); sm, lm = cor.to_slat(wx, wz)
        ent: dict[str, Any] = {"asset": asset, "asset_type": asset, "pos": [r2(wx), r2(y_val), r2(wz)], "yaw_rad": round(wrap_pi(yaw_b), 4), "s_m": r2(sm), "lateral_m": r2(lm), "belt": belt, "use_detail_normal": True, "scale": [r2(sc), r2(sc), r2(sc)], "tint_rgb": tint if tint is not None else [round(rng.uniform(0.88, 1.05), 2) for _ in range(3)], "km_tag": "km03"}
        if no_snap: ent["no_ground_snap"] = True
        buildings.append(ent); return True

    cut_runs = (
        (20855.0, 21045.0, +1, ("g", "c", "c", "g", "c", "c")), (21060.0, 21512.0, +1, ("c", "c", "g", "c", "g", "c", "c", "g")),
        (21612.0, 22055.0, -1, ("g", "c", "c", "g", "c", "c", "g")), (22070.0, 22205.0, -1, ("g", "c", "g", "c")),
        (22220.0, 22585.0, -1, ("c", "c", "g", "c", "c", "g", "c")), (22600.0, 22768.0, -1, ("g", "c", "c", "g", "c")),
    )
    for s_lo, s_hi, side, pat in cut_runs:
        s_cur, pi = s_lo, 0
        while s_cur <= s_hi - 8.0:
            kind = pat[pi % len(pat)]
            # Never place rigid straight 16m gabions inside tight curve/hairpin inner apexes (QA-V0224-P1-03c)
            if kind == "g" and abs(k3c.kappa_km03(s_cur)) > 0.014:
                kind = "c"
            hw = k3c.width_km03(s_cur) * 0.5; y_rd = k3c.y_ground_full(s_cur)
            yw_f = wrap_pi(cor.yaw_at(s_cur) - float(side) * math.pi * 0.5 + rng.uniform(-0.04, 0.04))
            if kind == "c":
                sc = round(rng.uniform(0.95, 1.08), 2); wx, wz = cor.xz(s_cur, float(side) * (hw + 5.20 * sc))
                if not _try_place("kit_vn_pass_rock_cut_cliff", wx, wz, yw_f, 1, y_rd + 0.14, sc=sc, min_road=1.15, pad_bldg=-1.4, tint=[round(rng.uniform(0.90, 1.04), 2)] * 3):
                    wx2, wz2 = cor.xz(s_cur, float(side) * (hw + 6.4))
                    _try_place("kit_vn_pass_rock_cut_cliff", wx2, wz2, yw_f, 1, y_rd + 0.18, sc=0.96, min_road=1.15, pad_bldg=-1.4, tint=[0.96, 0.96, 0.94])
                s_cur += 16.8
            else:
                sc = round(rng.uniform(0.96, 1.04), 2); wx, wz = cor.xz(s_cur, float(side) * (hw + 3.15 * sc))
                if not _try_place("kit_vn_pass_gabion_retaining_wall", wx, wz, yw_f, 1, y_rd + 0.10, sc=sc, min_road=1.15, pad_bldg=-0.8, tint=[round(rng.uniform(0.92, 1.04), 2)] * 3):
                    wx2, wz2 = cor.xz(s_cur, float(side) * (hw + 4.1))
                    _try_place("kit_vn_pass_gabion_retaining_wall", wx2, wz2, yw_f, 1, y_rd + 0.14, sc=0.96, min_road=1.15, pad_bldg=-0.8, tint=[0.98, 0.97, 0.95])
                s_cur += 15.6
            pi += 1

    for sv_eg in (22138.0, 22156.0):
        wx, wz = cor.xz(sv_eg, 30.8)
        _try_place("kit_vn_pass_gabion_retaining_wall", wx, wz, wrap_pi(cor.yaw_at(sv_eg) - math.pi * 0.5), 1, k3c.Y_ESCAPE_PAD + 0.10, sc=1.0, min_road=2.2, pad_bldg=-0.4)

    # Foot apron houses sit flush (y=78.66, no_snap=True) on extended flat lot_s04_k3_foot_apron (QA-V0224-P1-03d)
    for sv_h, lv_h, ast_h, on_apron in (
        (20796.0, -21.5, "kit_vn_house_2f_thai_roof", True), (20822.0, -21.8, "kit_vn_shophouse_1f_tin", True),
        (20806.0, +21.0, "kit_vn_eatery_com_binh_dan", False), (20885.0, -20.0, "kit_vn_shophouse_1f_tin", False),
    ):
        wx, wz = cor.xz(sv_h, lv_h)
        y_h = 78.66 if on_apron else (float(dem_y_fn(wx, wz)) - 0.05)
        _try_place(ast_h, wx, wz, wrap_pi(cor.yaw_at(sv_h) + (1 if lv_h < 0 else -1) * math.pi * 0.5), 1, y_h, sc=0.96, min_road=3.0, pad_bldg=1.2, no_snap=on_apron)

    # Ridge granite crags strictly tucked inside forested upper cliffs (removed 2 bare Hairpin-1 crest boulders per QA-V0224-P2-02)
    for sv_r, lv_r, sc_r, dyw in ((21780.0, -108.0, 1.35, 0.7), (22120.0, -98.0, 1.30, -0.4), (22460.0, -106.0, 1.40, 0.5), (22720.0, -112.0, 1.36, -0.6)):
        wx, wz = cor.xz(sv_r, lv_r)
        _try_place("kit_vn_granite_boulder_cluster", wx, wz, wrap_pi(cor.yaw_at(sv_r) + dyw), 3, float(dem_y_fn(wx, wz)) - 0.6, sc=sc_r, min_road=35.0, pad_bldg=2.0, no_snap=True)

    # Keep only guardrail foreground (<= 26m) open on valleys so Belt 2/3 populates forested valley floors below eye level (QA-V0224-P1-01)
    vista_ex = [(21140.0, 21365.0, -26.0, 0.0), (21660.0, 21940.0, 0.0, +26.0), (22330.0, 22785.0, 0.0, +34.0), (22055.0, 22200.0, 0.0, +38.0), (22885.0, 23060.0, -56.0, +56.0)]
    b23 = fill_belt23_sightlines(cor, road_idx, placed_obbs, rng, s_range=(20790.0, 22890.0), zone_mode="river", sides=(-1, 1), max_gap_m=150.0, belt2_lat_range=(42.0, 96.0), belt3_lat_range=(106.0, 178.0), river_polygons=all_rivers, exclusions=vista_ex, asset_footprints=ASSET_FOOTPRINTS, min_road_gap=5.0, pad_bldg=2.0, dem_y_fn=dem_y_fn)
    ob = build_open_lot_horizon_breakers(cor, road_idx, placed_obbs, rng, s_range=(20790.0, 22890.0), sides=(-1, 1), river_polygons=all_rivers, exclusions=vista_ex, grove_spacing_m=165.0, landuse_spacing_m=95.0, fg_prop_spacing_m=120.0, include_pylons=True, dem_y_fn=dem_y_fn, asset_footprints=ASSET_FOOTPRINTS)
    buildings.extend(b23["buildings"]); rev62_fol, rev62_props, rev62_lu = list(b23["foliage"]) + list(ob["foliage"]), list(ob["props"]), list(ob["landuse_zones"])
    for lst in (rev62_fol, rev62_props, rev62_lu):
        for it in lst:
            it["km_tag"] = "km03"
            if abs(float(it.get("lateral_m", 0.0))) > 36.0 and int(it.get("belt", 1)) < 2: it["belt"] = 2
    # Return ONLY real hero + building OBBs (not rev62_fol grove OBBs!) so interlocking macro jungle carpets leave 0 bald holes
    true_bldg_obbs = list(hero_obbs) + [
        obb_corners_xz(float(b["pos"][0]), float(b["pos"][2]), ASSET_FOOTPRINTS.get(str(b.get("asset") or ""), (10.0, 8.0))[0] * float(b["scale"][0]), ASSET_FOOTPRINTS.get(str(b.get("asset") or ""), (10.0, 8.0))[1] * float(b["scale"][0]), float(b["yaw_rad"]))
        for b in buildings
    ]
    return buildings, rev62_fol, rev62_props, rev62_lu, true_bldg_obbs


def build_km03_foliage(cor: CorridorFrame, road_idx: RoadClearanceIndex, bldg_obbs: list[list[tuple[float, float]]], all_rivers: list[dict[str, Any]], rev62_fol: list[dict[str, Any]], all_lot_records: list[tuple[bool, float | None, list[tuple[float, float]]]], veh_pts: list[tuple[float, float]], sign_mirror_pts: list[tuple[float, float]], dem_y_fn: Any, rng: random.Random) -> list[dict[str, Any]]:
    """Build interlocking macro jungle sea (40..365 m), near-treeline groves, verge ferns, wild banana & tall bamboo."""
    water_polys = [[(float(p[0]), float(p[-1])) for p in rp["points_xz"]] for rp in all_rivers]
    all_lot_polys = [(ft, poly) for ft, _, poly in all_lot_records]
    groves = {"forest_vn_hill_grove", "forest_vn_bamboo_grove", "kit_vn_riverbank_treeline_grove", "forest_vn_rainforest_canopy_3t", "forest_vn_macro_jungle_carpet"}
    _pt = lambda: [round(rng.uniform(0.76, 1.10), 2), round(rng.uniform(0.86, 1.15), 2), round(rng.uniform(0.74, 0.98), 2)]

    fol_out, grove_obbs, macro_pts = [], [], []
    def _in_summit_vista_cutout(sv_c: float, lv_c: float) -> bool:
        return 22595.0 <= sv_c <= 22772.0 and 28.0 <= lv_c < 82.0

    for f in rev62_fol:
        ast, fx, fz = str(f.get("asset") or ""), float(f["pos"][0]), float(f["pos"][2]); sm, lm = cor.to_slat(fx, fz)
        if (k3c.is_open_valley_vista(sm, lm) and abs(lm) < 28.0) or ((ast in groves or ast.startswith("tree_")) and _in_summit_vista_cutout(sm, lm)) or not _clear_water(fx, fz, 8.5 if ast in groves else 4.5, water_polys): continue
        if ast in groves: f["belt"] = 2 if abs(lm) < 92.0 else 3
        fol_out.append(f)

    def _try_grove(s_v: float, lat_v: float, sc_lo: float, sc_hi: float, ast_f: str) -> None:
        if (k3c.is_open_valley_vista(s_v, lat_v) and abs(lat_v) < 28.0) or _in_summit_vista_cutout(s_v, lat_v): return
        wx, wz = cor.xz(s_v, lat_v)
        if not _clear_water(wx, wz, 8.5, water_polys) or any(km02.k2c.dist_to_poly_xz(wx, wz, fp) < 5.0 for _, fp in all_lot_polys): return
        sc, yw = round(rng.uniform(sc_lo, sc_hi), 2), round(rng.uniform(-math.pi, math.pi), 3)
        if not road_idx.obb_clear(wx, wz, 14.0 * sc, 12.0 * sc, yw, min_gap_m=5.0): return
        obb = obb_corners_xz(wx, wz, 13.4 * sc, 11.4 * sc, yw)
        if any(obb_overlap_sat(obb, bo, pad=1.0) for bo in bldg_obbs) or any(obb_overlap_sat(obb, go, pad=0.4) for go in grove_obbs): return
        grove_obbs.append(obb)
        fol_out.append({"asset": ast_f, "asset_type": ast_f, "pos": [r2(wx), r2(float(dem_y_fn(wx, wz)) - 0.25), r2(wz)], "yaw_rad": yw, "tilt_x_deg": round(rng.uniform(-1.0, 1.0), 2), "tilt_z_deg": round(rng.uniform(-1.0, 1.0), 2), "scale": [sc, round(clamp(sc * rng.uniform(0.95, 1.16), 0.90, 1.48), 2), sc], "tint_rgb": _pt(), "s_m": r2(s_v), "lateral_m": r2(lat_v), "belt": 2 if abs(lat_v) < 92.0 else 3, "km_tag": "km03"})

    def _try_macro_world(wx: float, wz: float, sc_lo: float, sc_hi: float, min_sep: float = 22.0, steep_only: bool = False) -> None:
        sm_w, lm_w = cor.to_slat(wx, wz)
        if (k3c.is_open_valley_vista(sm_w, lm_w) and abs(lm_w) < 28.0) or _in_summit_vista_cutout(sm_w, lm_w): return
        if 20765.0 <= sm_w <= 21165.0 and lm_w >= 200.0: return
        if not _clear_water(wx, wz, 8.5, water_polys) or any(km02.k2c.dist_to_poly_xz(wx, wz, fp) < 6.0 for _, fp in all_lot_polys): return
        yc = float(dem_y_fn(wx, wz))
        gx = (float(dem_y_fn(wx + 8.0, wz)) - float(dem_y_fn(wx - 8.0, wz))) / 16.0
        gz = (float(dem_y_fn(wx, wz + 8.0)) - float(dem_y_fn(wx, wz - 8.0))) / 16.0
        gmag = math.hypot(gx, gz); sl_rad = math.atan(gmag); sl_deg = math.degrees(sl_rad)
        is_steep = sl_deg >= 18.0
        if steep_only and not is_steep: return
        if any(math.hypot(wx - mx, wz - mz) < min_sep for mx, mz in macro_pts): return
        sc = round(rng.uniform(sc_lo, sc_hi), 2)
        sc_xz = round(sc * 0.82, 2) if is_steep else sc
        sc_y = round(clamp(sc * 1.32, 1.15, 1.72), 2) if is_steep else round(clamp(sc * rng.uniform(0.94, 1.14), 0.86, 1.46), 2)
        y_m = yc - (1.15 if is_steep else 0.25)
        if 22595.0 <= sm_w <= 22772.0 and 0.0 <= lm_w < 88.0 and (y_m + 16.5 * sc_y) > 237.5: return
        if is_steep:
            ux, uz = gx / max(gmag, 1e-5), gz / max(gmag, 1e-5)
            flip = 1.0 if rng.random() < 0.5 else -1.0
            yw = round(wrap_pi((math.atan2(-ux, -uz) if flip > 0.0 else math.atan2(ux, uz)) + rng.uniform(-0.26, 0.26)), 3)
            pitch_r = round(flip * clamp(sl_rad * 0.35, 0.0, math.radians(14.0)), 4)
            tx_d, tz_d = round(clamp(math.degrees(pitch_r) * 0.25, -4.0, 4.0), 2), round(rng.uniform(-2.0, 2.0), 2)
        else:
            yw = round(rng.uniform(-math.pi, math.pi), 3)
            pitch_r, tx_d, tz_d = 0.0, round(rng.uniform(-0.8, 0.8), 2), round(rng.uniform(-0.8, 0.8), 2)
        if road_idx.min_clearance(wx, wz) < 20.0 or not road_idx.obb_clear(wx, wz, 26.0 * sc_xz, 22.0 * sc_xz, yw, min_gap_m=10.0): return
        obb = obb_corners_xz(wx, wz, 26.0 * sc_xz, 22.0 * sc_xz, yw)
        if any(obb_overlap_sat(obb, bo, pad=1.4) for bo in bldg_obbs): return
        macro_pts.append((wx, wz))
        ent_m: dict[str, Any] = {
            "asset": "forest_vn_macro_jungle_carpet", "asset_type": "forest_vn_macro_jungle_carpet",
            "pos": [r2(wx), r2(yc - (1.15 if is_steep else 0.25)), r2(wz)], "yaw_rad": yw,
            "tilt_x_deg": tx_d, "tilt_z_deg": tz_d, "scale": [sc_xz, sc_y, sc_xz], "tint_rgb": _pt(),
            "s_m": r2(sm_w), "lateral_m": r2(lm_w), "belt": 2 if abs(lm_w) < 92.0 else 3, "km_tag": "km03",
        }
        if is_steep:
            ent_m["no_ground_snap"] = True
            ent_m["pitch_rad"] = pitch_r
        fol_out.append(ent_m)

    # 1. Near treeline (|lat| = 22..46 m): detailed rainforest/hill/bamboo groves for rich foreground silhouette variety
    near_cycle = ("forest_vn_hill_grove", "forest_vn_bamboo_grove", "forest_vn_hill_grove", "forest_vn_rainforest_canopy_3t")
    gi = 0
    for side in (-1.0, 1.0):
        s_cur = 20795.0 + (22.0 if side > 0 else 0.0)
        while s_cur <= 22960.0:
            if not (22885.0 <= s_cur <= 22995.0):
                is_v = k3c.is_open_valley_vista(s_cur, side)
                lat_n = (34.0 + rng.uniform(0.0, 6.0)) if is_v else rng.uniform(24.0, 38.0)
                _try_grove(s_cur + rng.uniform(-3.5, 3.5), side * lat_n, 0.96, 1.18, near_cycle[gi % len(near_cycle)]); gi += 1
            s_cur += 44.0

    # 2. Priority Steep-Wall Blanket: Hairpin-1 opposite 34-56 deg mountain cliff face (x=11020..11460, z=-16480..-16120):
    #    Dense step=26m/min_sep=20m on steep >=18 deg cliff cells, then clean min_sep=35m on gentle floor cells -> 100% cliff wall, Prim-neutral!
    for gz_i, wz_g in enumerate(range(-16480, -16119, 26)):
        for wx_g in range(11020 + (gz_i % 2) * 13, 11461, 26):
            _try_macro_world(float(wx_g) + rng.uniform(-2.5, 2.5), float(wz_g) + rng.uniform(-2.5, 2.5), 1.06, 1.24, min_sep=20.0, steep_only=True)
    for gz_i, wz_g in enumerate(range(-16480, -16119, 36)):
        for wx_g in range(11020 + (gz_i % 2) * 18, 11461, 36):
            _try_macro_world(float(wx_g) + rng.uniform(-3.0, 3.0), float(wz_g) + rng.uniform(-3.0, 3.0), 1.12, 1.28, min_sep=35.0)

    # 3. 100% Interlocking Sea-of-Trees Mountain Canopy (40..365 m, 252 tris each, belt 2/3 SHADOW_OFF, mirror-culled!)
    #    Inner shoulder rank (46 m) + uniform 3-tier world-space brick grid keeping Suite 40 strictly <= 332k Prims!
    for side in (-1.0, 1.0):
        s_cur = 20785.0 + (20.0 if side > 0 else 0.0)
        while s_cur <= 22985.0:
            if not (22885.0 <= s_cur <= 22995.0):
                wx_m, wz_m = cor.xz(s_cur + rng.uniform(-3.0, 3.0), side * (46.0 + rng.uniform(-2.5, 2.5)))
                _try_macro_world(wx_m, wz_m, 1.04, 1.22, min_sep=35.0)
            s_cur += 40.0
    k3_ml_xy = [cor.xz(float(sv), 0.0) for sv in range(20760, 23061, 20)]
    gx0, gx1 = int(min(p[0] for p in k3_ml_xy) - 368), int(max(p[0] for p in k3_ml_xy) + 368)
    gz0, gz1 = int(min(p[1] for p in k3_ml_xy) - 368), int(max(p[1] for p in k3_ml_xy) + 368)
    for iz, wz_g in enumerate(range(gz0, gz1 + 1, 42)):
        for wx_g in range(gx0 + (iz % 2) * 23, gx1 + 1, 46):
            sm_g, lm_g = cor.to_slat(float(wx_g), float(wz_g)); al_g = abs(lm_g)
            if 20765.0 <= sm_g <= 23060.0 and 42.0 <= al_g <= 168.0 and not (22885.0 <= sm_g <= 22995.0 and al_g < 52.0):
                _try_macro_world(float(wx_g) + rng.uniform(-3.5, 3.5), float(wz_g) + rng.uniform(-3.5, 3.5), 1.12, 1.28, min_sep=36.0)
    for iz, wz_g in enumerate(range(gz0, gz1 + 1, 48)):
        for wx_g in range(gx0 + (iz % 2) * 26, gx1 + 1, 52):
            sm_g, lm_g = cor.to_slat(float(wx_g), float(wz_g)); al_g = abs(lm_g)
            if 20765.0 <= sm_g <= 23070.0 and 156.0 <= al_g < 240.0:
                _try_macro_world(float(wx_g) + rng.uniform(-4.0, 4.0), float(wz_g) + rng.uniform(-4.0, 4.0), 1.20, 1.30, min_sep=40.0)
    for iz, wz_g in enumerate(range(gz0, gz1 + 1, 56)):
        for wx_g in range(gx0 + (iz % 2) * 30, gx1 + 1, 60):
            sm_g, lm_g = cor.to_slat(float(wx_g), float(wz_g)); al_g = abs(lm_g)
            if 20765.0 <= sm_g <= 23070.0 and 240.0 <= al_g <= 368.0:
                _try_macro_world(float(wx_g) + rng.uniform(-4.0, 4.0), float(wz_g) + rng.uniform(-4.0, 4.0), 1.24, 1.30, min_sep=45.0)

    # 4. Hairpin-2 SE outer fan & Curve-4/Summit deep valley blankets (Prim-neutral outer spacing!)
    for gz_i, wz_g in enumerate(range(-16060, -15459, 40)):
        for wx_g in range(11540 + (gz_i % 2) * 20, 12101, 40):
            _, lm_h2 = cor.to_slat(float(wx_g), float(wz_g))
            _try_macro_world(float(wx_g) + rng.uniform(-3.5, 3.5), float(wz_g) + rng.uniform(-3.5, 3.5), 1.16, 1.30, min_sep=44.0 if abs(lm_h2) >= 240.0 else 36.0)
    for rk_v, lat_v in enumerate((44.0, 84.0, 126.0, 170.0, 218.0, 272.0, 330.0)):
        step_v = 40 if lat_v <= 170.0 else (44 if lat_v < 240.0 else 52)
        for sv_v in range(22320 + (rk_v % 2) * (step_v // 2), 22961, step_v):
            vx_g, vz_g = cor.xz(float(sv_v) + rng.uniform(-3.5, 3.5), lat_v + rng.uniform(-3.0, 3.0))
            _try_macro_world(vx_g, vz_g, 1.16, 1.30, min_sep=44.0 if lat_v >= 240.0 else 36.0)

    # 4. Dense 0-15 m Roadside Verge Understory (shrub_vn_pass_verge_ferns_strip along BOTH flanks + viaduct approaches)
    verge_ferns, fern_pts = [], []
    def _try_pass_fern(sv_f: float, lv_f: float, sc_x: float, sc_y: float, sc_z: float, yaw_ovr: float | None = None, min_rd: float = 1.9, min_sw: float = 0.35, min_sgn: float = 2.2) -> bool:
        fx, fz = cor.xz(sv_f, lv_f)
        # GLB local X = 9.5 m strip length -> yaw = cor.yaw + +-pi/2 aligns 9.5 m strip tangentially along pass!
        yw_f = round(wrap_pi(yaw_ovr if yaw_ovr is not None else (cor.yaw_at(sv_f) + (math.pi * 0.5 if rng.random() < 0.5 else -math.pi * 0.5) + rng.uniform(-0.14, 0.14))), 4)
        if not _clear_water(fx, fz, 4.4, water_polys): return False
        if road_idx.min_clearance(fx, fz) < min_rd or road_idx.min_sidewalk_clearance(fx, fz) < min_sw: return False
        if not road_idx.obb_clear(fx, fz, 9.5 * sc_x, 2.6 * sc_z, yw_f, min_gap_m=1.05): return False
        if any(km02.k2c.dist_to_poly_xz(fx, fz, fp) < 5.0 for _, fp in all_lot_polys): return False
        if any(math.hypot(fx - vx, fz - vz) < 5.8 for vx, vz in veh_pts): return False
        if any(math.hypot(fx - sx, fz - sz) < min_sgn for sx, sz in sign_mirror_pts): return False
        if any(math.hypot(fx - ox, fz - oz) < 7.2 for ox, oz in fern_pts): return False
        fern_pts.append((fx, fz))
        verge_ferns.append({"asset": "shrub_vn_pass_verge_ferns_strip", "asset_type": "shrub_vn_pass_verge_ferns_strip", "pos": [r2(fx), r2(float(dem_y_fn(fx, fz)) - 0.10), r2(fz)], "yaw_rad": yw_f, "scale": [sc_x, sc_y, sc_z], "tint_rgb": _pt(), "s_m": r2(sv_f), "lateral_m": r2(lv_f), "belt": 1 if abs(lv_f) <= 24.0 else 2, "km_tag": "km03"})
        return True

    for side in (-1.0, 1.0):
        sf = 20785.0 + (4.8 if side > 0 else 0.0)
        while sf <= 22895.0:
            if (21528.0 <= sf <= 21602.0) or (side < 0 and 20765.0 <= sf <= 20838.0) or (side > 0 and 22055.0 <= sf <= 22190.0) or (side > 0 and 22595.0 <= sf <= 22750.0):
                sf += 10.5; continue
            is_up = (side * k3c.uphill_side_at(sf)) > 0
            is_v = (not is_up) and k3c.is_open_valley_vista(sf, side)
            hw_f = k3c.width_km03(sf) * 0.5
            sc_x = round(rng.uniform(0.90, 1.25), 2)
            sc_y = round(rng.uniform(0.72, 0.90) if is_v else rng.uniform(0.85, 1.20), 2)
            sc_z = round(rng.uniform(0.90, 1.25), 2)
            off_lat = rng.uniform(2.85, 4.60 if (20855.0 <= sf <= 22768.0) else 5.20) if is_up else rng.uniform(2.35, 3.95)
            for ds_try in (0.0, 2.8, -2.8):
                if _try_pass_fern(sf + ds_try + rng.uniform(-0.6, 0.6), side * (hw_f + off_lat), sc_x, sc_y, sc_z):
                    break
            sf += rng.uniform(9.2, 11.8)

    # Extra dense ferns + wild bananas dressing Cau Can Deo Chuoi ravine approaches & creek slopes (s = 21,510..21,620 m)
    for sv_rf, lv_rf in (
        (21512.0, -10.4), (21514.0, +10.4), (21524.0, -11.8), (21525.0, +11.8), (21534.0, -14.8), (21535.0, +14.8),
        (21546.0, -16.8), (21548.0, +16.8), (21582.0, -16.8), (21584.0, +16.8),
        (21596.0, -14.5), (21598.0, +14.5), (21608.0, -11.6), (21609.0, +11.6), (21618.0, -10.4), (21619.0, +10.4),
    ):
        _try_pass_fern(sv_rf, lv_rf, round(rng.uniform(1.00, 1.24), 2), round(rng.uniform(0.95, 1.22), 2), round(rng.uniform(1.00, 1.22), 2), min_rd=2.4, min_sw=0.8)
    for side in (-1.0, 1.0):
        for al_rf in (20.0, 32.0, 44.0):
            lv_rf = side * al_rf; sc_c, hw_c = k3c.ravine_s_hw(lv_rf)
            for sgn_b in (-1.0, 1.0):
                _try_pass_fern(sc_c + sgn_b * (hw_c + 5.8), lv_rf, round(rng.uniform(1.05, 1.25), 2), round(rng.uniform(0.95, 1.20), 2), round(rng.uniform(1.05, 1.22), 2), yaw_ovr=cor.yaw_at(sc_c) + rng.uniform(-0.22, 0.22), min_rd=3.5, min_sw=1.5)

    banana_pts: list[tuple[float, float]] = []
    # Extra lush wild banana clumps framing Cau Can Deo Chuoi ravine approaches & creek slopes (QA-V0224-P2-02)
    for sv_vb, lv_vb in (
        (21506.0, -14.5), (21514.0, +13.5), (21520.0, -16.5), (21528.0, +15.0), (21536.0, -17.0), (21542.0, +18.5), (21544.0, -18.5),
        (21552.0, -24.0), (21554.0, +24.0), (21566.0, -28.0), (21568.0, +28.0), (21578.0, -24.0), (21580.0, +24.0),
        (21586.0, +18.5), (21588.0, -18.5), (21596.0, -16.5), (21602.0, +15.5), (21608.0, -15.0), (21616.0, -13.5), (21622.0, +14.5),
    ):
        bx, bz = cor.xz(sv_vb, lv_vb)
        if _clear_water(bx, bz, 4.5, water_polys) and road_idx.min_clearance(bx, bz) >= 3.2:
            sc_b = round(rng.uniform(1.02, 1.28), 2); banana_pts.append((bx, bz))
            fol_out.append({"asset": "foliage_vn_wild_banana_slope_clump", "asset_type": "foliage_vn_wild_banana_slope_clump", "pos": [r2(bx), r2(float(dem_y_fn(bx, bz)) - 0.14), r2(bz)], "yaw_rad": round(wrap_pi(cor.yaw_at(sv_vb) + rng.uniform(-0.5, 0.5)), 3), "scale": [sc_b, round(sc_b * 1.06, 2), sc_b], "tint_rgb": _pt(), "s_m": r2(sv_vb), "lateral_m": r2(lv_vb), "belt": 1, "km_tag": "km03"})
    for side in (-1.0, 1.0):
        s_b = 20815.0 + (16.0 if side > 0 else 0.0)
        while s_b <= 22890.0:
            if 21528.0 <= s_b <= 21602.0 or (side > 0 and 22060.0 <= s_b <= 22185.0) or (side > 0 and 22595.0 <= s_b <= 22748.0):
                s_b += 34.0; continue
            is_up = (side * k3c.uphill_side_at(s_b)) > 0
            if (not is_up) and k3c.is_open_valley_vista(s_b, side): s_b += 38.0; continue
            sv_b = s_b + rng.uniform(-4.0, 4.0); lv_b = side * (rng.uniform(13.5, 19.5) if is_up else rng.uniform(11.0, 15.5)); bx, bz = cor.xz(sv_b, lv_b)
            if _clear_water(bx, bz, 4.8, water_polys) and road_idx.min_clearance(bx, bz) >= 3.2 and not any(km02.k2c.dist_to_poly_xz(bx, bz, fp) < 2.2 for _, fp in all_lot_polys) and not any(math.hypot(bx - vx, bz - vz) < 5.8 for vx, vz in veh_pts) and not any(math.hypot(bx - ox, bz - oz) < 7.5 for ox, oz in banana_pts):
                sc_b = round(rng.uniform(0.92, 1.24), 2); banana_pts.append((bx, bz))
                fol_out.append({"asset": "foliage_vn_wild_banana_slope_clump", "asset_type": "foliage_vn_wild_banana_slope_clump", "pos": [r2(bx), r2(float(dem_y_fn(bx, bz)) - 0.12), r2(bz)], "yaw_rad": round(wrap_pi(cor.yaw_at(sv_b) - side * math.pi * 0.5 + rng.uniform(-0.35, 0.35)), 3), "scale": [sc_b, round(sc_b * rng.uniform(0.94, 1.14), 2), sc_b], "tint_rgb": _pt(), "s_m": r2(sv_b), "lateral_m": r2(lv_b), "belt": 1, "km_tag": "km03"})
            s_b += 26.0 if is_up else 54.0

    cands: list[dict[str, Any]] = []
    for side in (-1.0, 1.0):
        s_t = 20810.0 + (14.0 if side < 0 else 0.0)
        while s_t <= 22885.0:
            if not (21520.0 <= s_t <= 21610.0 or (side > 0 and 22055.0 <= s_t <= 22190.0) or (side > 0 and 22595.0 <= s_t <= 22750.0) or k3c.is_open_valley_vista(s_t, side)):
                lv_t = side * (rng.uniform(14.5, 22.0) if (side * k3c.uphill_side_at(s_t)) > 0 else rng.uniform(12.0, 18.0))
                cands.append({"asset": "tree_vn_bamboo_clump_tall", "s_m": r2(s_t), "lat_m": r2(lv_t), "min_road": 3.2, "min_tree_gap": 7.0, "scale_range": (0.94, 1.20), "tint_rgb": _pt()})
            s_t += 28.0
    for sv_o, lv_o in ((22545.0, -24.0), (22575.0, -26.0), (22788.0, +20.0), (22806.0, +22.0), (22832.0, +21.0), (22860.0, +22.0)):
        cands.append({"asset": "tree_vn_orchard_durian_rambutan", "s_m": sv_o, "lat_m": lv_o, "min_road": 4.0, "min_tree_gap": 8.0, "scale_range": (0.92, 1.12)})

    for side in (-1.0, 1.0):
        for al_u in (24.0, 42.0, 62.0, 84.0, 108.0):
            lv = side * al_u; sc_c, hw_c = k3c.ravine_s_hw(lv)
            for sgn_b in (-1.0, 1.0):
                sv_u = sc_c + sgn_b * (hw_c + 6.5); ux, uz = cor.xz(sv_u, lv)
                if _clear_water(ux, uz, 4.5, water_polys) and road_idx.min_clearance(ux, uz) >= 4.5 and not any(math.hypot(ux - vx, uz - vz) < 6.0 for vx, vz in veh_pts):
                    sc_u = round(rng.uniform(1.18, 1.46), 2)
                    fol_out.append({"asset": "shrub_vn_rubber_understory_strip", "asset_type": "shrub_vn_rubber_understory_strip", "pos": [r2(ux), r2(float(dem_y_fn(ux, uz)) - 0.10), r2(uz)], "yaw_rad": round(wrap_pi(cor.yaw_at(sv_u) + math.pi * 0.5), 4), "scale": [sc_u, round(sc_u * 1.05, 2), sc_u], "tint_rgb": _pt(), "s_m": r2(sv_u), "lateral_m": r2(lv), "belt": 2, "km_tag": "km03"})
        for sv_s in range(20835, 22865, 92):
            if 21520 <= sv_s <= 21610 or (side > 0 and 22055 <= sv_s <= 22195) or (side > 0 and 22595 <= sv_s <= 22755): continue
            lv_s = side * rng.uniform(12.2, 16.5); ux, uz = cor.xz(float(sv_s), lv_s)
            if _clear_water(ux, uz, 4.5, water_polys) and road_idx.min_clearance(ux, uz) >= 3.4 and not any(km02.k2c.dist_to_poly_xz(ux, uz, fp) < 5.5 for _, fp in all_lot_polys) and not any(math.hypot(ux - vx, uz - vz) < 6.2 for vx, vz in veh_pts):
                sc_u = round(rng.uniform(1.02, 1.28), 2)
                fol_out.append({"asset": "shrub_vn_rubber_understory_strip", "asset_type": "shrub_vn_rubber_understory_strip", "pos": [r2(ux), r2(float(dem_y_fn(ux, uz)) - 0.10), r2(uz)], "yaw_rad": round(wrap_pi(cor.yaw_at(float(sv_s)) + rng.uniform(-0.3, 0.3)), 4), "scale": [sc_u, sc_u, sc_u], "tint_rgb": _pt(), "s_m": float(sv_s), "lateral_m": r2(lv_s), "belt": 2, "km_tag": "km03"})

    # 5b. Two staggered low-profile slope skirt rows (|lat|=13.5m & 20.5m, step=12m, belt=2) along all 3 Open Valley Vista drop-offs!
    vista_skirt, skirt_pts = [], []
    for s_lo, s_hi, side in ((21140.0, 21365.0, -1.0), (21660.0, 21940.0, +1.0), (22330.0, 22600.0, +1.0)):
        for row_i, (lat_abs, s_off) in enumerate(((13.5, 0.0), (20.5, 6.0))):
            sv_k, ki = s_lo + s_off, 0
            while sv_k <= s_hi:
                sv_p = sv_k + rng.uniform(-1.0, 1.0); lv_p = side * (lat_abs + rng.uniform(-1.0, 1.0))
                fx, fz = cor.xz(sv_p, lv_p)
                if (_clear_water(fx, fz, 4.5, water_polys) and road_idx.min_clearance(fx, fz) >= 4.2 and road_idx.min_sidewalk_clearance(fx, fz) >= 1.8
                        and not any(km02.k2c.dist_to_poly_xz(fx, fz, fp) < 5.0 for _, fp in all_lot_polys)
                        and not any(math.hypot(fx - vx, fz - vz) < 5.8 for vx, vz in veh_pts)
                        and not any(math.hypot(fx - sx, fz - sz) < 2.4 for sx, sz in sign_mirror_pts)
                        and not any(math.hypot(fx - ox, fz - oz) < 5.8 for ox, oz in skirt_pts)):
                    use_fern = ((ki + row_i) % 3 != 2)
                    sc_x = round(rng.uniform(0.96, 1.20), 2); sc_y = round(rng.uniform(0.85, 1.10), 2)
                    yw_s = round(wrap_pi(cor.yaw_at(sv_p) + ((math.pi * 0.5 if rng.random() < 0.5 else -math.pi * 0.5) if use_fern else (-side * math.pi * 0.5)) + rng.uniform(-0.22, 0.22)), 4)
                    ast_s = "shrub_vn_pass_verge_ferns_strip" if use_fern else "foliage_vn_wild_banana_slope_clump"
                    skirt_pts.append((fx, fz))
                    vista_skirt.append({"asset": ast_s, "asset_type": ast_s, "pos": [r2(fx), r2(float(dem_y_fn(fx, fz)) - 0.12), r2(fz)], "yaw_rad": yw_s, "scale": [sc_x, sc_y, sc_x], "tint_rgb": _pt(), "s_m": r2(sv_p), "lateral_m": r2(lv_p), "belt": 2, "km_tag": "km03"})
                sv_k += 12.0; ki += 1

    # 5c. Low-profile balustrade drop rim ferns (H=1.8m, tops <= 236.5m, strictly >=3.5m below 240m Summit deck!)
    for lat_rim, s_off_r in ((38.0, 0.0), (47.5, 6.5)):
        sv_r = 22612.0 + s_off_r
        while sv_r <= 22742.0:
            fx, fz = cor.xz(sv_r + rng.uniform(-0.8, 0.8), lat_rim + rng.uniform(-0.8, 0.8))
            sc_x, sc_y = round(rng.uniform(0.95, 1.16), 2), round(rng.uniform(0.75, 0.90), 2)
            dy_r = float(dem_y_fn(fx, fz))
            if (dy_r <= 234.5 and (dy_r + 1.8 * sc_y) <= 236.5 and _clear_water(fx, fz, 4.5, water_polys)
                    and road_idx.min_clearance(fx, fz) >= 6.0 and not any(km02.k2c.dist_to_poly_xz(fx, fz, fp) < 5.0 for _, fp in all_lot_polys)
                    and not any(math.hypot(fx - ox, fz - oz) < 6.5 for ox, oz in skirt_pts)):
                yw_r = round(wrap_pi(cor.yaw_at(sv_r) + (math.pi * 0.5 if rng.random() < 0.5 else -math.pi * 0.5) + rng.uniform(-0.14, 0.14)), 4)
                skirt_pts.append((fx, fz))
                vista_skirt.append({"asset": "shrub_vn_pass_verge_ferns_strip", "asset_type": "shrub_vn_pass_verge_ferns_strip", "pos": [r2(fx), r2(dy_r - 0.10), r2(fz)], "yaw_rad": yw_r, "scale": [sc_x, sc_y, sc_x], "tint_rgb": _pt(), "s_m": r2(sv_r), "lateral_m": r2(lat_rim), "belt": 2, "km_tag": "km03"})
            sv_r += 13.0

    existing_pts = [(float(f["pos"][0]), float(f["pos"][2]), 5.2) for f in fol_out if not str(f.get("asset") or "").startswith("shrub_")]
    placed = place_organic_foliage(cor, cands, road_idx, bldg_obbs, rng, existing_pts=existing_pts, min_road=3.0, min_tree_gap=7.5, dem_y_fn=dem_y_fn)
    out_fol: list[dict[str, Any]] = []
    for f in fol_out + placed + verge_ferns + vista_skirt:
        ast, fx, fz = str(f.get("asset") or ""), float(f["pos"][0]), float(f["pos"][2])
        if ast in groves or ast.startswith("tree_"):
            sm_f, lm_f = cor.to_slat(fx, fz)
            sy_f = float((f.get("scale") or [1.0, 1.0, 1.0])[1])
            if _in_summit_vista_cutout(sm_f, lm_f) or (22595.0 <= sm_f <= 22772.0 and 0.0 <= lm_f < 88.0 and (float(f["pos"][1]) + 16.5 * sy_f) > 237.5):
                continue
            if ast in groves and 20850.0 <= sm_f <= 21450.0 and lm_f >= 68.0:
                continue
        if not _clear_water(fx, fz, 8.2 if ast in groves else (5.5 if ast.startswith("tree_") else 4.2), water_polys): continue
        if ast.startswith("shrub_") and (any(km02.k2c.dist_to_poly_xz(fx, fz, fp) < 5.0 for _, fp in all_lot_polys) or any(math.hypot(fx - vx, fz - vz) < 5.8 for vx, vz in veh_pts)): continue
        if ast.startswith("tree_") and any(km02.k2c.dist_to_poly_xz(fx, fz, fp) < 1.8 for is_ft, fp in all_lot_polys if is_ft): continue
        f["belt"] = max(2, int(f.get("belt", 2))) if (ast in groves or ast == "shrub_vn_rubber_understory_strip") else max(int(f.get("belt", 1)), 2 if abs(float(f.get("lateral_m", 0.0))) > 24.0 else 1)
        f["km_tag"] = "km03"; out_fol.append(f)
    return out_fol


def build_km03_props_wires_fences(cor: CorridorFrame, road_idx: RoadClearanceIndex, bldg_obbs: list[list[tuple[float, float]]], net: dict[str, Any], water_props: list[dict[str, Any]], rev62_props: list[dict[str, Any]], lot_records: list[tuple[bool, float | None, list[tuple[float, float]]]], all_rivers: list[dict[str, Any]], dem_y_fn: Any, rng: random.Random) -> tuple[list[dict[str, Any]], list[dict[str, Any]], list[dict[str, Any]], list[tuple[float, float]], list[tuple[float, float]]]:
    """Place QCVN convex mirrors, curve chevrons, slope signs, synced poles/wires, 9 flush vehicles & safety fences."""
    water_polys = [[(float(p[0]), float(p[-1])) for p in rp["points_xz"]] for rp in all_rivers]
    props: list[dict[str, Any]] = list(water_props) + [p for p in rev62_props if _clear_water(float(p["pos"][0]), float(p["pos"][2]), 6.0, water_polys)]
    wires, prop_obbs, lamp_pts, sign_mirror_pts = [], [], [], []

    for sv, side, dyw in ((20970.0, +1.0, +0.32), (21216.0, -1.0, -0.32), (21722.0, +1.0, +0.34), (22268.0, -1.0, -0.32), (22400.0, +1.0, +0.30), (22748.0, -1.0, math.pi + 0.28)):
        lat_m = side * (k3c.width_km03(sv) * 0.5 + 1.55); mx, mz = cor.xz(sv, lat_m)
        if road_idx.min_clearance(mx, mz) >= 1.1:
            y_cm = k3c.y_ground_full(sv) + (0.88 if (side * k3c.uphill_side_at(sv) > 0) else 0.0)
            props.append({"asset": "prop_vn_pass_convex_mirror", "asset_type": "prop_vn_pass_convex_mirror", "pos": [r2(mx), r2(y_cm), r2(mz)], "yaw_rad": round(wrap_pi(cor.yaw_at(sv) + dyw), 4), "s_m": sv, "lateral_m": r2(lat_m), "belt": 1, "no_ground_snap": True, "km_tag": "km03"})
            sign_mirror_pts.append((mx, mz))

    # QCVN yellow-black chevrons: CCW Left curves use prop_vn_pass_chevron_sign_left (<<<), CW Right curves use prop_vn_pass_chevron_sign (>>>) (QA-V0224-P1-02)
    for s_list, side, dyw, chev_ast in (
        ([20942.0, 20968.0, 20994.0], +1.0, +0.22, "prop_vn_pass_chevron_sign_left"),
        ([21178.0, 21194.0, 21210.0, 21226.0, 21242.0, 21256.0], -1.0, -0.22, "prop_vn_pass_chevron_sign"),
        ([21684.0, 21699.0, 21714.0, 21729.0, 21744.0, 21759.0], +1.0, +0.22, "prop_vn_pass_chevron_sign_left"),
        ([22230.0, 22248.0, 22266.0, 22284.0, 22302.0], -1.0, -0.22, "prop_vn_pass_chevron_sign"),
        ([22382.0, 22416.0], +1.0, +0.22, "prop_vn_pass_chevron_sign_left"),
    ):
        for sv in s_list:
            lat_c = side * (k3c.width_km03(sv) * 0.5 + 1.45); cx, cz = cor.xz(sv, lat_c)
            if road_idx.min_clearance(cx, cz) >= 1.1:
                y_cv = k3c.y_ground_full(sv) + (0.88 if (side * k3c.uphill_side_at(sv) > 0) else 0.0)
                props.append({"asset": chev_ast, "asset_type": chev_ast, "pos": [r2(cx), r2(y_cv), r2(cz)], "yaw_rad": round(wrap_pi(cor.yaw_at(sv) + dyw), 4), "s_m": sv, "lateral_m": r2(lat_c), "belt": 1, "no_ground_snap": True, "km_tag": "km03"})
                sign_mirror_pts.append((cx, cz))

    # Grounded slope sign sets at y = y_rd (0.00 m lift; discs raised +0.55m & coc tieu extended -0.85m) on TRUE driving flank only (QA-V0224-P1-03b + P2-01)
    for sv, side, dyw in ((20832.0, +1.0, 0.0), (21095.0, +1.0, 0.0), (21628.0, +1.0, 0.0), (22195.0, +1.0, 0.0), (22752.0, -1.0, math.pi), (21845.0, -1.0, math.pi), (21345.0, -1.0, math.pi), (20875.0, -1.0, math.pi)):
        placed_ss = False
        for ds_try in (0.0, -6.0, +6.0, -12.0, +12.0, -18.0, +18.0):
            sv_t = sv + ds_try
            for lat_off in (1.50, 1.85, 1.25):
                lat_s = side * (k3c.width_km03(sv_t) * 0.5 + lat_off); sx, sz = cor.xz(sv_t, lat_s)
                if road_idx.min_clearance(sx, sz) >= 1.10 and not any(obb_overlap_sat(obb_corners_xz(sx, sz, 2.2, 0.45, cor.yaw_at(sv_t) + dyw), bo, pad=0.02) for bo in bldg_obbs):
                    props.append({"asset": "prop_vn_pass_slope_sign_set", "asset_type": "prop_vn_pass_slope_sign_set", "pos": [r2(sx), r2(k3c.y_ground_full(sv_t)), r2(sz)], "yaw_rad": round(wrap_pi(cor.yaw_at(sv_t) + dyw), 4), "s_m": r2(sv_t), "lateral_m": r2(lat_s), "belt": 1, "no_ground_snap": True, "km_tag": "km03"})
                    sign_mirror_pts.append((sx, sz)); placed_ss = True; break
            if placed_ss: break
        if not placed_ss:
            lat_s = side * (k3c.width_km03(sv) * 0.5 + 1.30); sx, sz = cor.xz(sv, lat_s)
            if road_idx.min_clearance(sx, sz) >= 1.05:
                props.append({"asset": "prop_vn_pass_slope_sign_set", "asset_type": "prop_vn_pass_slope_sign_set", "pos": [r2(sx), r2(k3c.y_ground_full(sv)), r2(sz)], "yaw_rad": round(wrap_pi(cor.yaw_at(sv) + dyw), 4), "s_m": sv, "lateral_m": r2(lat_s), "belt": 1, "no_ground_snap": True, "km_tag": "km03"})
                sign_mirror_pts.append((sx, sz))

    for sv_l, side_l in ((20782.0, +1.0), (20826.0, +1.0), (22596.0, -1.0), (22748.0, -1.0)):
        lat_l = side_l * (k3c.width_km03(sv_l) * 0.5 + 1.85); lx, lz = cor.xz(sv_l, lat_l); yw_l = round(wrap_pi(cor.yaw_at(sv_l) + (0.0 if side_l > 0 else math.pi)), 4)
        if road_idx.min_clearance(lx, lz) >= 1.3 and not any(obb_overlap_sat(obb_corners_xz(lx, lz, 1.0, 1.0, 0.0), bo, pad=0.4) for bo in bldg_obbs):
            props.append({"asset": "prop_vn_lamp_single_curved", "asset_type": "prop_vn_lamp_single_curved", "pos": [r2(lx), r2(float(dem_y_fn(lx, lz))), r2(lz)], "yaw_rad": yw_l, "s_m": sv_l, "lateral_m": r2(lat_l), "km_tag": "km03"})
            lamp_pts.append((lx, lz)); sign_mirror_pts.append((lx, lz))

    for s0, s1, side_p, lat_p in ((20776.0, 20906.0, -1, 9.6), (22768.0, 22892.0, -1, 9.8)):
        sp, sw = build_synced_pole_wire_run(cor, road_idx, bldg_obbs, s_range=(s0, s1), side=side_p, lat_fn=lat_p, step_m=42.0, existing_lamps=lamp_pts, min_road_gap=1.4, min_lamp_gap=2.2, bldg_pad=0.9, span_bldg_pad=0.5, max_span_m=64.0, sag_m=0.70, dem_y_fn=dem_y_fn, km_tag="km03")
        props.extend(sp); wires.extend(sw); sign_mirror_pts.extend((float(p["pos"][0]), float(p["pos"][2])) for p in sp)

    # 9 Flush Parked Vehicles on Flat Terraces (Summit Viewpoint bay flanking pavilion 5 + Escape Ramp 2 + Foot apron 2)
    veh_pts: list[tuple[float, float]] = []
    veh_specs = (
        ("traffic_vn_coach_45",      22638.0, +23.0, 0.0,            list(VN_COACH_TINTS[0])),
        ("prop_vn_motorbike_row",    22653.0, +22.4, -math.pi * 0.5, None),
        ("traffic_vn_suv_pickup",    22693.0, +22.4, 0.0,            list(VN_CAR_TINTS[4])),
        ("traffic_vn_sedan",         22704.0, +22.8, math.pi,        list(VN_CAR_TINTS[0])),
        ("traffic_vn_suv_pickup",    22715.0, +22.6, 0.0,            list(VN_CAR_TINTS[5])),
        ("traffic_vn_box_truck",     22146.0, +24.8, 0.0,            list(VN_TRUCK_TINTS[1])),
        ("traffic_vn_flatbed_truck", 22160.0, +24.9, 0.0,            list(VN_TRUCK_TINTS[4])),
        ("traffic_vn_suv_pickup",    20782.0, -12.8, 0.0,            list(VN_CAR_TINTS[2])),
        ("prop_vn_motorbike_row",    20796.0, -14.0, math.pi * 0.5,  None),
    )
    for ast, sv, lv, dyw, tint in veh_specs:
        wx, wz = cor.xz(sv, lv); yw = round(wrap_pi(cor.yaw_at(sv) + dyw), 4); bw, bd = ASSET_FOOTPRINTS.get(ast, (2.2, 5.2))
        assert road_idx.obb_clear(wx, wz, bw, bd, yw, min_gap_m=0.8), f"Km 03 parked vehicle {ast} at s={sv}, lat={lv} overlaps road!"
        obb = obb_corners_xz(wx, wz, bw, bd, yw)
        assert not any(obb_overlap_sat(obb, prev, pad=0.35) for prev in bldg_obbs + prop_obbs), f"Km 03 vehicle {ast} s={sv} overlaps building/vehicle!"
        prop_obbs.append(obb); veh_pts.append((wx, wz))
        ent: dict[str, Any] = {"asset": ast, "asset_type": ast, "pos": [r2(wx), r2(_expected_veh_surface_y(wx, wz, lot_records, dem_y_fn)), r2(wz)], "yaw_rad": yw, "s_m": r2(sv), "lateral_m": r2(lv), "belt": 1, "km_tag": "km03"}
        if tint is not None: ent["tint_rgb"] = tint
        props.append(ent)

    yaw_end = round(cor.yaw_at(k3c.S_END_M), 4)
    for lat_b in (-4.5, 0.0, 4.5):
        bx, bz = cor.xz(k3c.S_END_M + 4.5, lat_b)
        props.append({"asset": "prop_vn_roadwork_barrier", "asset_type": "prop_vn_roadwork_barrier", "stub_edge_id": "ml_ql20_s04_deochuoi_exit", "pos": [r2(bx), r2(k3c.Y_END), r2(bz)], "yaw_rad": yaw_end, "s_m": k3c.S_END_M + 4.5, "lateral_m": lat_b, "km_tag": "km03"})
    esc_yaw = round(cor.yaw_at(22168.0), 4)
    for lat_e in (15.5, 18.2, 20.9):
        ex, ez = cor.xz(22169.0, lat_e)
        props.append({"asset": "prop_vn_orange_white_barrier_row", "asset_type": "prop_vn_orange_white_barrier_row", "pos": [r2(ex), r2(k3c.Y_ESCAPE_PAD - 0.04), r2(ez)], "yaw_rad": esc_yaw, "s_m": 22169.0, "lateral_m": lat_e, "belt": 1, "km_tag": "km03"})

    fences = [
        {"id": "fence_s04_k3_summit_overlook_s", "kind": "accordion_white", "height_m": 1.10, "collidable": True, "points_xz": [list(map(r2, cor.xz(sv, 31.2))) for sv in (22616.0, 22636.0, 22657.0)], "km_tag": "km03"},
        {"id": "fence_s04_k3_summit_overlook_n", "kind": "accordion_white", "height_m": 1.10, "collidable": True, "points_xz": [list(map(r2, cor.xz(sv, 31.2))) for sv in (22688.0, 22708.0, 22730.0)], "km_tag": "km03"},
    ]
    return props, wires, fences, veh_pts, sign_mirror_pts


def build_km03_surfaces_and_unified_horizons(cor: CorridorFrame, surf_km03: dict[str, Any], rev62_lu: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], list[dict[str, Any]], list[dict[str, Any]], list[dict[str, Any]]]:
    """Build flat POI terraces (foot apron, escape brake-check bed, summit viewpoint bay), landuse & >=720m horizons."""
    _rect = lambda s0, s1, l0, l1: [list(map(r2, cor.xz(sv, lv))) for sv, lv in ((s0, l0), (s1, l0), (s1, l1), (s0, l1))]
    paved_lots: list[dict[str, Any]] = [
        {"id": "lot_s04_k3_foot_apron", "kind": "yard_concrete", "flat_terrace": True, "skirt_m": 2.4, "y": 78.66, "points_xz": _rect(20768.0, 20832.0, -28.0, -6.6), "km_tag": "km03"},
        {"id": "lot_s04_k3_escape_check", "kind": "gravel_yard", "flat_terrace": True, "skirt_m": 4.2, "y": r2(k3c.Y_ESCAPE_PAD - 0.04), "points_xz": _rect(22126.5, 22175.0, 11.2, 29.6), "km_tag": "km03"},
        {"id": "lot_s04_k3_summit_bay", "kind": "yard_concrete", "flat_terrace": True, "skirt_m": 6.5, "y": r2(k3c.Y_SUMMIT - 0.04), "points_xz": _rect(22612.0, 22734.0, 5.15, 32.0), "km_tag": "km03"},
    ]
    landuse_zones = [
        {"id": lid, "kind": grp, "group": grp, "polygon_xz": _ribbon(cor, s0, s1, l0, l1, step=16.0), "km_tag": "km03"}
        for lid, grp, s0, s1, l0, l1 in (
            ("lu_s04_k3_climb1_valley_l", "green", 20760.0, 21540.0, -320.0, -6.5), ("lu_s04_k3_climb1_cut_r", "laterite_dirt", 20840.0, 21480.0, 6.2, 24.0),
            ("lu_s04_k3_climb1_ridge_r", "green", 20760.0, 21540.0, 24.0, 320.0), ("lu_s04_k3_viaduct_ravine_r", "green", 21480.0, 21625.0, 6.2, 320.0),
            ("lu_s04_k3_climb2_cut_l", "laterite_dirt", 21625.0, 22770.0, -24.0, -6.2), ("lu_s04_k3_viaduct_ravine_l", "green", 21480.0, 21625.0, -320.0, -6.2),
            ("lu_s04_k3_climb2_ridge_l", "green", 21540.0, 23100.0, -320.0, -24.0), ("lu_s04_k3_climb2_valley_r", "green", 21540.0, 22605.0, 6.5, 320.0),
            ("lu_s04_k3_summit_apron_r", "urban", 22605.0, 22742.0, 6.0, 34.0), ("lu_s04_k3_summit_valley_r", "green", 22605.0, 23100.0, 34.0, 320.0), ("lu_s04_k3_exit_forest_r", "green", 22742.0, 23100.0, 6.5, 34.0),
        )
    ] + list(rev62_lu)
    terrain_zones = [{"id": f"tz_s04_k3_{i:03d}", "kind": str(tz.get("kind") or "forest"), "km_tag": "km03", "points_xz": [[r2(p[0]), r2(p[1])] for p in (cor.map_geo_xz(float(q[0]), float(q[1])) for q in (tz.get("points_xz") or tz.get("polygon_xz") or []))]} for i, tz in enumerate((surf_km03.get("terrain_zones") or [])[:12]) if len(tz.get("points_xz") or tz.get("polygon_xz") or []) >= 3]

    # Single seamless closed 360-deg horizon ring (y_base=25m, height=365m -> Y=25..390m, haze=0.85; 0 bottom/side cutoffs per QA-V0224-P1-01)
    ml_pts = [(s[1], s[3]) for s in cor.samples[::4]]; xs_ml, zs_ml = [p[0] for p in ml_pts], [p[1] for p in ml_pts]
    cx_ml, cz_ml = 0.5 * (min(xs_ml) + max(xs_ml)), 0.5 * (min(zs_ml) + max(zs_ml))
    rx_ml, rz_ml = 0.5 * (max(xs_ml) - min(xs_ml)) + 780.0, 0.5 * (max(zs_ml) - min(zs_ml)) + 780.0
    def _push(px: float, pz: float, md: float = 745.0) -> list[float]:
        for _ in range(8):
            dn = min(math.hypot(px - mx, pz - mz) for mx, mz in ml_pts)
            if dn >= md: break
            vx, vz = px - cx_ml, pz - cz_ml; vl = math.hypot(vx, vz) or 1.0
            px += (vx / vl) * (md - dn + 25.0); pz += (vz / vl) * (md - dn + 25.0)
        return [r2(px), r2(pz)]
    ring_pts = [_push(cx_ml + rx_ml * math.cos(2.0 * math.pi * k / 40.0), cz_ml + rz_ml * math.sin(2.0 * math.pi * k / 40.0)) for k in range(40)]
    ring_pts.append(list(ring_pts[0]))
    horizons = [
        {"id": "horizon_seg04_km03_ring", "band": "forest", "y_base": 25.0, "height_m": 365.0, "tile_m": 320.0, "haze_factor": 0.85, "points_xz": ring_pts},
    ]
    return paved_lots, landuse_zones, terrain_zones, horizons


def build_survey_evidence_km03(dem_hf: dict[str, Any]) -> dict[str, Any]:
    sv_raw = json.load(open(SV_EV_KM03_PATH, "r", encoding="utf-8"))
    return build_km_survey_evidence(
        blueprint_path=BLUEPRINT_KM03_REL, streetview_dir=sv_raw["streetview_dir"], samples_spec=sv_raw["streetview_sha256_samples"],
        satellite_refs=["seg_04_km03_esri_z18.jpg", "metric_seg_04_km03.png", "surface_seg_04_km03.png"], sat_dir=SAT_DIR,
        geo_scouting_ref="_staging/geo/seg_04_tanphu_madagui_km03_real_geo.json", counts=sv_raw,
        vertical_profile_lock={"max_join_dy_m": 0.0, "connector_in_y_locked": True, "connector_in_y_m": k3c.Y_KM03_START, "cau_can_deochuoi_deck_y_m": 147.65, "suoi_deo_chuoi_water_y_m": k3c.WATER_Y_RAVINE_M, "escape_ramp_pad_y_m": k3c.Y_ESCAPE_PAD, "dinh_deochuoi_summit_y_m": k3c.Y_SUMMIT, "connector_out_y_m": k3c.Y_END, "streetview_slope_verified": True},
        dem_source={"provider": "AWS Mapzen/Copernicus Terrarium 30m DEM (Street-View Vertical Lock)", "elev_min_m": float(dem_hf["elev_min_m"]), "elev_max_m": float(dem_hf["elev_max_m"])},
        staging_archived=False, repo_root=REPO_ROOT,
    )


def sync_manifests_km03(cor: CorridorFrame, net: dict[str, Any], connector_in: dict[str, Any]) -> dict[str, Any]:
    """Sync route_manifest.json & data/route_manifests/rt01_saigon_dalat.json to 22.92 km & 14 selectable zones."""
    ft_x, ft_z = cor.xz(k3c.S_SPAWN_DEOCHUOI_M, 0.0); br_x, br_z = cor.xz(0.5 * (k3c.S_VIADUCT_START + k3c.S_VIADUCT_END), 0.0)
    es_x, es_z = cor.xz(22126.0, 18.2); rx, ry, rz = net["rest_lane_pos"]; ta_x, ta_z = cor.xz(22910.0, 0.0)
    zones_update = {
        "deo_chuoi": {"label_vi": "Đèo Chuối (QL.20)", "label_en": "Chuoi Mountain Pass (QL.20)", "sector_id": k3c.SECTOR_ID, "s_m": k3c.S_SPAWN_DEOCHUOI_M, "s_start": k3c.S_KM03_START_M, "s_end": k3c.S_END_M, "lateral_offset_m": 2.6, "speed_limit_kmh": 40, "selectable": True},
        "cau_can_deochuoi": {"label_vi": "Cầu Cạn Đèo Chuối", "label_en": "Chuoi Pass Viaduct", "sector_id": k3c.SECTOR_ID, "s_m": 21564.0, "s_start": k3c.S_VIADUCT_START, "s_end": k3c.S_VIADUCT_END, "lateral_offset_m": 2.6, "speed_limit_kmh": 40, "selectable": False},
        "lanh_nan_deochuoi": {"label_vi": "Đường Lánh Nạn Đèo Chuối", "label_en": "Chuoi Pass Escape Ramp", "sector_id": k3c.SECTOR_ID, "s_m": 22126.0, "s_start": 22066.0, "s_end": 22174.0, "lateral_offset_m": 0.0, "speed_limit_kmh": 25, "selectable": False},
        "dinh_deochuoi": {"label_vi": "Đỉnh Đèo Chuối (350m)", "label_en": "Chuoi Pass Summit (350m)", "sector_id": k3c.SECTOR_ID, "s_m": k3c.S_SUMMIT_REST_M, "s_start": k3c.S_SUMMIT_REST_M, "s_end": k3c.S_SUMMIT_REST_M, "lateral_offset_m": 0.0, "speed_limit_kmh": 20, "selectable": False, "spawn_edge_id": "sr_deochuoi_summit_rest", "edge_id": "sr_deochuoi_summit_rest", "spawn_s_m": net["rest_edge_s"], "edge_s_m": net["rest_edge_s"], "spawn_pos": [rx, ry, rz], "spawn_forward": net["rest_fwd"]},
    }
    for zid, zobj in zones_update.items(): assert len(zobj["label_vi"]) <= 28, f"Zone '{zid}' label_vi > 28 chars!"
    pois_add = [
        {"id": "poi_chan_deo_chuoi", "kind": "pass", "label_vi": "Chân Đèo Chuối (QL.20 - Dốc 10%)", "label_en": "Chuoi Pass Foot (QL.20 - 10% Grade)", "s_m": k3c.S_SPAWN_DEOCHUOI_M, "x": r2(ft_x), "z": r2(ft_z), "zone_id": "deo_chuoi"},
        {"id": "poi_cau_can_deo_chuoi", "kind": "landmark", "label_vi": "Cầu Cạn Đèo Chuối", "label_en": "Chuoi Pass Ravine Viaduct", "s_m": 21564.0, "x": r2(br_x), "z": r2(br_z), "zone_id": "deo_chuoi"},
        {"id": "poi_duong_lanh_nan_deochuoi", "kind": "hazard", "label_vi": "Đường Lánh Nạn Đèo Chuối", "label_en": "Chuoi Pass Emergency Escape Ramp", "s_m": 22126.0, "x": r2(es_x), "z": r2(es_z), "zone_id": "deo_chuoi"},
        {"id": "poi_dinh_deo_chuoi_rest", "kind": "rest", "label_vi": "Đỉnh Đèo Chuối 350m (+6h)", "label_en": "Chuoi Pass Summit 350m (+6h)", "s_m": k3c.S_SUMMIT_REST_M, "x": r2(rx), "z": r2(rz), "zone_id": "dinh_deochuoi"},
        {"id": "poi_seg04_km03_turnaround", "kind": "terminal", "label_vi": "Đỉnh Đèo Chuối - Cửa Ngõ Đạ M'ri (Quay Đầu Km 22.92)", "label_en": "Chuoi Pass - Da M'ri Gate (Km 22.92 Turnaround)", "s_m": 22910.0, "x": r2(ta_x), "z": r2(ta_z), "zone_id": "deo_chuoi"},
    ]
    cps_add = [{"x": r2(cor.xz(float(sv), 0.0)[0]), "y": r2(k3c.y_ground_full(float(sv))), "z": r2(cor.xz(float(sv), 0.0)[1]), "width_m": r2(k3c.width_km03(float(sv))), "bank_deg": k3c.bank_deg_km03(float(sv)), "zone": "deo_chuoi"} for sv in range(20780, 22921, 20)]
    sector_entry = {"id": k3c.SECTOR_ID, "index": 4, "s_start_m": k3c.S_SEC_START_M, "s_end_m": k3c.S_END_M, "data_path": f"res://data/routes/rt01_saigon_dalat/sectors/{k3c.SECTOR_ID}.json", "json_path": f"res://data/routes/rt01_saigon_dalat/sectors/{k3c.SECTOR_ID}.json", "baked_path": f"res://assets/routes_baked/rt01_saigon_dalat/{k3c.SECTOR_ID}.scn", "connector_in": connector_in, "connector_out": net["connector_out"]}
    res = sync_route_manifests(ROUTE_MANIFEST_PATH, CATALOG_MANIFEST_PATH, sector_entry, DISPLAY_NAME_VI, k3c.S_END_M, zones_update=zones_update, pois_replace_ids=("poi_seg04_km02_turnaround", "poi_seg04_km03_turnaround"), pois_add=pois_add, control_points_replace_zones=("deo_chuoi", "cau_can_deochuoi", "lanh_nan_deochuoi", "dinh_deochuoi"), control_points_add=cps_add, expected_selectable_zones=SELECTABLE_ZONES_14)
    for mp in (ROUTE_MANIFEST_PATH, CATALOG_MANIFEST_PATH):
        doc = json.load(open(mp, "r", encoding="utf-8")); doc["display_name_en"] = DISPLAY_NAME_EN; doc["has_mountain_pass"] = True; _atomic_write_json(mp, doc)
    return res


def main() -> int:
    geo_km03, surf_km03, rng = json.load(open(GEO_KM03_PATH, "r", encoding="utf-8")), json.load(open(SURF_KM03_PATH, "r", encoding="utf-8")), random.Random(20260224)
    prefix, prefix_ml_cps = load_clean_km01_km02_prefix()
    cor, meta = k3c.build_unified_s04_km03_corridor(prefix_ml_cps, geo_km03)
    net = k3c.build_km03_network(cor, meta)

    all_edges, all_scenic, all_aprons = list(prefix["road_graph"]["edges"]) + net["edges"], list(prefix["scenic_roads"]) + net["scenic_roads"], list(prefix["junction_aprons"]) + net["junction_aprons"]
    all_rivers, all_bridges = list(prefix["river_polygons"]) + [net["ravine_river"]], list(prefix["bridge_spans"]) + net["bridge_spans"]
    road_idx = RoadClearanceIndex(all_edges, all_scenic, all_aprons)
    bbox_xz, dem_hf, dem_y_fn = k3c.make_s04_full_dem_heightfield(cor, all_rivers)

    lots_k3, _, tz_k3, horizons = build_km03_surfaces_and_unified_horizons(cor, surf_km03, [])
    ws = k3c.build_km03_heroes_and_ravine_scene(cor, net, road_idx, list(prefix["paved_lots"]) + lots_k3, dem_y_fn, rng)
    bldg_k3, rev62_fol, rev62_props, rev62_lu, bldg_obbs = build_km03_structures(cor, road_idx, ws["hero_obbs"], all_rivers, dem_y_fn, rng)
    lots_k3, lu_k3, tz_k3, horizons = build_km03_surfaces_and_unified_horizons(cor, surf_km03, rev62_lu)
    all_paved_lots = list(prefix["paved_lots"]) + lots_k3
    all_lot_records = [(lt.get("flat_terrace") is True, float(lt["y"]) if lt.get("y") is not None else None, [(float(p[0]), float(p[-1])) for p in (lt.get("points_xz") or ())]) for lt in all_paved_lots if len(lt.get("points_xz") or ()) >= 3]
    props_k3, wires_k3, fences_k3, veh_pts, sign_mirror_pts = build_km03_props_wires_fences(cor, road_idx, bldg_obbs, net, ws["water_props"], rev62_props, all_lot_records, all_rivers, dem_y_fn, rng)
    fol_k3 = build_km03_foliage(cor, road_idx, bldg_obbs, all_rivers, rev62_fol, all_lot_records, veh_pts, sign_mirror_pts, dem_y_fn, rng) + ws["reeds"]

    all_heroes, all_bldgs, all_fol, all_props, all_lu = list(prefix["hero_placements"]) + ws["heroes"], list(prefix["buildings"]) + bldg_k3, list(prefix["foliage"]) + fol_k3, list(prefix["props"]) + props_k3, list(prefix["landuse_zones"]) + lu_k3
    for rp in all_rivers:
        assert all(abs(cor.to_slat(float(p[0]), float(p[-1]))[1]) <= 150.0 for p in rp["points_xz"]), f"River {rp['id']} exceeds Near-DEM bound!"
    k3_vehs = [p for p in props_k3 if any(k in str(p.get("asset") or "") for k in ("motorbike_row", "parking_car", "parking_suv", "parked_", "traffic_vn_"))]
    assert len(k3_vehs) == 9, f"Expected 9 Km 03 parked vehicles, got {len(k3_vehs)}"
    for vp in k3_vehs:
        vx, vy, vz = (float(c) for c in vp["pos"]); exp_y = _expected_veh_surface_y(vx, vz, all_lot_records, dem_y_fn)
        assert abs(vy - exp_y) <= 0.03, f"Km 03 vehicle {vp['asset']} grounding delta {vy - exp_y:+.3f}m > 0.03m!"
    all_vehs = [p for p in all_props if any(k in str(p.get("asset") or "") for k in ("motorbike_row", "parking_car", "parking_suv", "parked_", "traffic_vn_"))]
    all_fol = [f for f in all_fol if not (str(f.get("asset") or "").startswith("shrub_") and any(math.hypot(float(f["pos"][0]) - float(v["pos"][0]), float(f["pos"][2]) - float(v["pos"][2])) < 5.8 for v in all_vehs))]
    ta_aprons = [[(float(p[0]), float(p[2])) for p in ap["polygon_xyz"]] for ap in all_aprons if "turnaround" in str(ap.get("id") or "")]
    assert all(km02.k2c.dist_to_poly_xz(float(p["pos"][0]), float(p["pos"][2]), tap) >= 4.0 for p in all_props if str(p.get("asset") or "") == "prop_vn_lamp_single_curved" for tap in ta_aprons), "Throat lamp < 4.0 m from turnaround!"
    tall_groves_k3 = {"forest_vn_hill_grove", "forest_vn_bamboo_grove", "kit_vn_riverbank_treeline_grove", "forest_vn_rainforest_canopy_3t", "forest_vn_macro_jungle_carpet"}
    for f in all_fol:
        ast_f = str(f.get("asset") or "")
        if ast_f in tall_groves_k3 or ast_f.startswith("tree_"):
            sm_f, lm_f = cor.to_slat(float(f["pos"][0]), float(f["pos"][2]))
            sy_f = float((f.get("scale") or [1.0, 1.0, 1.0])[1])
            if 22600.0 <= sm_f <= 22750.0:
                assert not (28.0 <= lm_f < 82.0), f"Summit Vista #3 blocked by {ast_f} at s={sm_f:.1f}, lat={lm_f:.1f}!"
                assert not (0.0 <= lm_f < 88.0 and (float(f["pos"][1]) + 16.5 * sy_f) > 237.5), f"Summit Vista #3 crown poke {ast_f} at s={sm_f:.1f}, lat={lm_f:.1f}, top={float(f['pos'][1]) + 16.5 * sy_f:.1f}m > 237.5m!"

    sector_payload: dict[str, Any] = {
        **prefix, "stage": "v0.2.24_km03", "s_start_m": k3c.S_SEC_START_M, "s_end_m": k3c.S_END_M, "total_length_m": k3c.TOTAL_SEC_LEN_M,
        "water_y_m": km02.k2c.WATER_Y_CREEK_M, "bbox_metric_xz": bbox_xz, "connector_in": prefix["connector_in"], "connector_out": net["connector_out"],
        "survey_evidence": {**dict(prefix.get("survey_evidence") or {}), "km03": build_survey_evidence_km03(dem_hf)},
        "road_graph": {"nodes": list(prefix["road_graph"]["nodes"]) + net["nodes"], "edges": all_edges, "sector_connectors": {"in": prefix["connector_in"], "out": net["connector_out"]}},
        "junction_aprons": all_aprons, "dem_heightfield": dem_hf, "river_polygons": all_rivers, "bridge_spans": all_bridges,
        "mountain_pass_spans": net["mountain_pass_spans"], "rumble_strips": net["rumble_strips"],
        "hero_placements": all_heroes, "hero_pois": all_heroes, "buildings": all_bldgs, "foliage": all_fol,
        "verge_clutter": make_verge_clutter_config(density_scale=0.72, vis_range_m=90.0, max_instances=2200),
        "props": all_props, "interact_zones": list(prefix["interact_zones"]) + net["interact_zones"],
        "crosswalks": list(prefix.get("crosswalks") or []), "overhead_wires": list(prefix["overhead_wires"]) + wires_k3,
        "fences": list(prefix["fences"]) + fences_k3, "city_blocks": [], "treeline_curtains": [], "landuse_zones": all_lu,
        "terrain_zones": list(prefix["terrain_zones"]) + tz_k3, "paved_lots": all_paved_lots, "scenic_roads": all_scenic,
        "horizon_25d_ribbons": horizons, "far_ring_band": "forest",
    }

    audit_res = validate_sector_payload(sector_payload, road_idx=road_idx, corridor=cor, y_fn=k3c.y_ground_full, max_step_m=0.015, min_turn_radius_m=21.5, min_foliage_sw_clearance_m=0.10, max_dem_poke_m=-0.02)
    k3_grade, g_eid, g_s = km01._max_mainline_grade_pct([e for e in net["edges"] if e.get("is_mainline")])
    assert 8.5 <= k3_grade <= 10.5, f"Km 03 max mainline grade {k3_grade:.2f}% outside [8.5..10.5%] at {g_eid} s={g_s}m!"
    used = {str(it.get("asset") or "") for k in ("hero_placements", "buildings", "foliage", "props") for it in sector_payload[k]}
    assert not (STAGE20_REQUIRED - used), f"Missing Stage 20 asset(s): {sorted(STAGE20_REQUIRED - used)}"
    iz_ids = {str(z.get("id") or "") for z in sector_payload["interact_zones"]}
    assert {"rest_deochuoi_summit", "turnaround_seg04_km03"} <= iz_ids and "turnaround_seg04_km02" not in iz_ids
    assert not audit_text_neutrality_and_emoji(json.dumps(sector_payload, ensure_ascii=False)), "Neutrality/Emoji violation!"
    ml_pts = [(s[1], s[3]) for s in cor.samples[::4]]
    for h in horizons:
        min_hd = min(math.hypot(float(p[0]) - mx, float(p[1]) - mz) for p in h["points_xz"] for mx, mz in ml_pts)
        assert min_hd >= 680.0, f"Horizon {h['id']} too close to mainline: {min_hd:.1f}m < 680m!"
    aabbs = v0215.load_catalog_true_aabbs()
    pw_s04 = v0218.audit_sector(sector_payload, aabbs)
    assert pw_s04["total_issues"] == 0, f"seg_04 Km 03 pole/wire/lamp 8-check audit failed: {pw_s04}"

    text_out = json.dumps(sector_payload, ensure_ascii=False, separators=(",", ":")) + "\n"
    tmp_p = f"{SEG04_JSON_PATH}.tmp.{os.getpid()}"
    with open(tmp_p, "w", encoding="utf-8", newline="\n") as f: f.write(text_out)
    os.replace(tmp_p, SEG04_JSON_PATH)
    man_res = sync_manifests_km03(cor, net, prefix["connector_in"])

    c_out = net["connector_out"]; _cnt = lambda lst, ast: sum(1 for it in lst if it.get("asset") == ast)
    print(
        f"[OK] Wrote {SEG04_JSON_PATH} ({len(text_out.encode('utf-8')) / 1024.0:.1f} KB, 5.40 km unified Km01+Km02+Km03)\n"
        f"     connector_out n_ml_22920: pos={c_out['pos']} tan={c_out['tangent']} yaw={c_out['yaw_rad']} ({c_out['yaw_deg']}deg) w={c_out['width_m']}m\n"
        f"     Curves R_min: {k3c.CURVE_MIN_RADII} | min_non_adj_sep={meta['min_sep_m']}m | max_grade={k3_grade:.2f}% ({g_eid} s={g_s}m)\n"
        f"     DEM elev: min={dem_hf['elev_min_m']}m max={dem_hf['elev_max_m']}m | summit_rest={net['rest_lane_pos']} (edge_s={net['rest_edge_s']})\n"
        f"     Stage20: cliffs={_cnt(bldg_k3,'kit_vn_pass_rock_cut_cliff')} gabions={_cnt(bldg_k3,'kit_vn_pass_gabion_retaining_wall')} "
        f"mirrors={_cnt(props_k3,'prop_vn_pass_convex_mirror')} chev_R={_cnt(props_k3,'prop_vn_pass_chevron_sign')} chev_L={_cnt(props_k3,'prop_vn_pass_chevron_sign_left')} "
        f"slope_signs={_cnt(props_k3,'prop_vn_pass_slope_sign_set')} wild_banana={_cnt(fol_k3,'foliage_vn_wild_banana_slope_clump')} "
        f"bamboo={_cnt(fol_k3,'tree_vn_bamboo_clump_tall')} rainforest={_cnt(fol_k3,'forest_vn_rainforest_canopy_3t')} "
        f"macro_carpet={_cnt(fol_k3,'forest_vn_macro_jungle_carpet')} verge_ferns={_cnt(fol_k3,'shrub_vn_pass_verge_ferns_strip')} rumbles={len(net['rumble_strips'])}\n"
        f"     Totals: bldg={len(all_bldgs)} fol={len(all_fol)} props={len(all_props)} (k3_veh={len(k3_vehs)}, TL={audit_res['traffic_lights']}) wires={len(sector_payload['overhead_wires'])}\n"
        f"     Poles/Wires/Lamps seg_04: poles={pw_s04['poles']} wires={pw_s04['pole_wires']} issues={pw_s04['total_issues']} (0/0/0/0/0/0/0/0)\n"
        f"     Audit: overlaps={audit_res['overlap_count']} apron_issues={audit_res['apron_issue_count']} max_step={audit_res['max_step_m']:.4f}m dem_poke={audit_res['max_dem_poke']:+.3f}m unique_GLBs={audit_res['unique_assets']}\n"
        f"     Manifests: {man_res['distance_km']} km | sectors={man_res['sectors_count']} | selectable={len(man_res['selectable_zones'])} | pois={man_res['pois_count']}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
