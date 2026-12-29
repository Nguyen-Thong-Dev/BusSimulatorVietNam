"""Scenery placement, organic 3-tier foliage, Belt 2-3 sightlines & Rev 6.3-6.4 urban realism."""
from __future__ import annotations
import math, random
from typing import Any, Callable, Sequence
from .clearance import FacadeDiversityTracker, RoadClearanceIndex, obb_corners_xz, obb_overlap_sat, point_in_polygon_xz
from .geometry import CorridorFrame, clamp, r2, wrap_pi

DEFAULT_VERGE_TYPES: tuple[str, ...] = ("grass_vn_toe3_verge_tuft_a", "grass_vn_toe3_verge_tuft_b", "shrub_vn_toe3_verge_weed_c")
FOLIAGE_PALETTES: tuple[tuple[tuple[float, float], tuple[float, float], tuple[float, float]], ...] = (
    ((0.98, 1.14), (0.98, 1.12), (0.76, 0.90)), ((0.82, 0.96), (0.94, 1.10), (0.78, 0.92)), ((0.76, 0.88), (0.84, 0.98), (0.76, 0.88)))
# ADR-0008 Rev 6.4 Vietnamese parked vehicle multi-color tint_rgb palettes (0 B extra VRAM, [0.18..1.00])
VN_CAR_TINTS: tuple[tuple[float, float, float], ...] = (
    (0.94, 0.94, 0.92), (0.76, 0.78, 0.81), (0.46, 0.49, 0.53), (0.22, 0.23, 0.25), (0.22, 0.30, 0.48), (0.58, 0.19, 0.19), (0.82, 0.78, 0.68))
VN_TRUCK_TINTS: tuple[tuple[float, float, float], ...] = ((0.92, 0.93, 0.94), (0.30, 0.52, 0.78), (0.74, 0.77, 0.80), (0.24, 0.52, 0.56), (0.84, 0.58, 0.22))
VN_COACH_TINTS: tuple[tuple[float, float, float], ...] = ((0.26, 0.54, 0.82), (0.22, 0.56, 0.42), (0.86, 0.40, 0.22), (0.93, 0.94, 0.95), (0.84, 0.68, 0.26))
_UPRIGHT_FOLIAGE_ASSETS: frozenset[str] = frozenset({"tree_vn_toe3_ashoka_columnar", "shrub_vn_toe3_conical_topiary"})
_FOLIAGE_FOOTPRINT_SPECS: dict[str, tuple[float, float, float, bool]] = {
    "shrub_vn_highway_hedge": (8.0, 1.9, 0.85, True), "shrub_vn_toe3_conical_topiary": (1.9, 1.9, 0.55, True), "shrub_vn_bougainvillea": (2.5, 2.5, 0.65, True),
    "shrub_vn_toe3_verge_weed_c": (1.8, 1.8, 0.55, True), "tree_vn_toe3_ashoka_columnar": (2.2, 2.2, 0.55, True), "forest_vn_hill_grove": (16.0, 16.0, 4.0, False),
    "forest_vn_bamboo_grove": (14.0, 14.0, 3.0, False), "kit_vn_riverbank_treeline_grove": (20.0, 13.0, 3.5, False)}
BELT23_FOOTPRINTS: dict[str, tuple[float, float]] = {
    "kit_vn_belt2_neighborhood_block": (32.0, 18.0), "kit_vn_belt3_cluster_urban": (36.2, 21.0), "kit_vn_belt3_kcn_industrial_cluster": (42.0, 24.0),
    "forest_vn_hill_grove": (23.0, 19.0), "forest_vn_bamboo_grove": (12.0, 9.5), "kit_vn_riverbank_treeline_grove": (27.0, 18.0),
    "kit_vn_corrugated_lot_fence": (16.0, 1.2), "kit_vn_aggregate_yard_fence": (22.2, 15.2), "prop_vn_hv_lattice_pylon": (9.5, 5.5),
    "prop_vn_telecom_tower_lattice": (5.0, 5.0), "kit_vn_shophouse_row_3u_a": (21.0, 11.9), "kit_vn_shophouse_row_3u_b": (22.0, 11.9),
    "kit_vn_shophouse_row_4u_low": (24.0, 10.9), "prop_vn_sidewalk_clutter_pots": (3.1, 1.3), "prop_vn_sidewalk_awning_stall": (3.8, 2.3),
    "prop_vn_rooftop_tank_ac_cluster": (2.8, 1.7), "prop_vn_yard_guard_booth_cones": (4.6, 2.4), "foliage_vn_river_reeds_clump": (5.2, 2.7),
    "foliage_vn_water_hyacinth_patch": (3.7, 2.7), "kit_vn_midrise_cluster_6f": (31.5, 21.1), "kit_vn_skyline_cluster_15f": (39.6, 23.6),
    "kit_vn_kcn_vertical_silhouette": (35.9, 18.6), "prop_vn_parking_car_sedan": (1.99, 4.63), "prop_vn_parking_suv_pickup": (2.08, 5.49),
    "prop_vn_parked_box_truck": (2.35, 6.92), "prop_vn_parked_flatbed_truck": (2.47, 8.43), "prop_vn_parked_chassis_flatbed": (2.47, 8.43),
    "prop_vn_parked_container_tractor": (2.67, 14.25), "prop_vn_port_trailer_convoy": (2.67, 14.25), "prop_vn_parked_coach": (2.72, 12.0),
    "shrub_vn_rubber_understory_strip": (7.6, 2.6)}
REV63_ROOFTOP_SLABS: dict[str, tuple[float, float, float]] = {
    "kit_vn_shophouse_row_3u_a": (0.1, 13.40, -0.9), "kit_vn_shophouse_row_3u_b": (7.3, 13.40, -0.9), "kit_vn_shophouse_row_4u_low": (3.0, 6.90, -1.0),
    "kit_vn_townhouse_a": (0.0, 10.53, -0.2), "kit_vn_townhouse_b": (0.0, 13.62, -0.3), "kit_vn_bienhoa_shophouse_4f_cream": (0.0, 14.76, -0.2),
    "kit_vn_bienhoa_terrace_3f_balcony": (-3.0, 10.22, -0.6), "kit_vn_bienhoa_commercial_2f_corner": (-0.5, 8.15, -0.4), "kit_vn_corner_house_concrete": (-1.1, 7.10, -1.1),
    "kit_toe3_bon_nuoc_shophouse_3f": (0.0, 10.84, -0.1), "kit_vn_tanvan_shophouse_3f_glass": (0.0, 11.20, -0.5),
    "kit_vn_tanvan_townhouse_2f_balcony": (0.0, 7.84, -0.3), "kit_vn_corner_cafe": (0.0, 7.30, 0.0), "kit_vn_house_3f_shutter": (0.0, 11.40, -0.5)}
_GROVE_ASSETS: frozenset[str] = frozenset({"forest_vn_hill_grove", "forest_vn_bamboo_grove", "kit_vn_riverbank_treeline_grove"})
_BELT23_POOLS: dict[str, tuple[tuple[str, ...], tuple[str, ...]]] = {
    "urban": (("kit_vn_belt2_neighborhood_block", "forest_vn_hill_grove", "forest_vn_bamboo_grove"), ("kit_vn_belt3_cluster_urban", "forest_vn_hill_grove", "forest_vn_bamboo_grove")),
    "kcn": (("kit_vn_belt2_neighborhood_block", "kit_vn_belt3_kcn_industrial_cluster", "forest_vn_hill_grove"), ("kit_vn_belt3_kcn_industrial_cluster", "kit_vn_belt3_cluster_urban", "forest_vn_hill_grove")),
    "mixed": (("kit_vn_belt2_neighborhood_block", "forest_vn_hill_grove", "forest_vn_bamboo_grove"), ("kit_vn_belt3_cluster_urban", "kit_vn_belt3_kcn_industrial_cluster", "forest_vn_hill_grove", "forest_vn_bamboo_grove")),
    "river": (("kit_vn_riverbank_treeline_grove", "forest_vn_bamboo_grove", "forest_vn_hill_grove"), ("kit_vn_riverbank_treeline_grove", "forest_vn_hill_grove", "forest_vn_bamboo_grove"))}
_TRUCK_TINT_ASSETS: frozenset[str] = frozenset({"prop_vn_parked_box_truck", "prop_vn_parked_flatbed_truck", "prop_vn_parked_chassis_flatbed", "prop_vn_parked_container_tractor", "prop_vn_port_trailer_convoy"})

def pick_parked_car_type_and_tint(rng: random.Random | int = 0, suv_ratio: float = 0.40) -> tuple[str, list[float]]:
    """Pick Sedan or SUV/Pickup (~40% SUV) with authentic Vietnamese car paint tint_rgb."""
    r = rng if isinstance(rng, random.Random) else random.Random(int(rng))
    return ("prop_vn_parking_suv_pickup" if r.random() < clamp(float(suv_ratio), 0.0, 1.0) else "prop_vn_parking_car_sedan"), list(r.choice(VN_CAR_TINTS))

def pick_parked_truck_type_and_tint(rng: random.Random | int = 0, box_ratio: float = 0.42) -> tuple[str, list[float]]:
    """Pick Box Truck or Flatbed (~42% Box Truck) with authentic Vietnamese commercial truck tint_rgb."""
    r = rng if isinstance(rng, random.Random) else random.Random(int(rng))
    return ("prop_vn_parked_box_truck" if r.random() < clamp(float(box_ratio), 0.0, 1.0) else "prop_vn_parked_flatbed_truck"), list(r.choice(VN_TRUCK_TINTS))

def _extract_footprint_list(footprints: Any) -> list[dict[str, Any]]:
    raw = (footprints.get("building_footprints", {}).get("buildings") or footprints.get("buildings") or []) if isinstance(footprints, dict) else footprints
    return [dict(item) for item in raw if isinstance(item, dict)]

def _is_excluded(s_m: float, lat_m: float, wx: float, wz: float, exclusions: Sequence[Any] | None) -> bool:
    return any((bool(r(s_m, lat_m, wx, wz)) if callable(r) else (isinstance(r, (tuple, list)) and len(r) >= 4 and float(r[0]) <= s_m <= float(r[1]) and float(r[2]) <= lat_m <= float(r[3]))) for r in (exclusions or ()))

def _resolve_tier_pool(pools_by_tier: dict[str, Sequence[str]], area_m2: float, category: str, belt: int) -> Sequence[str]:
    if belt == 3 and pools_by_tier.get("belt3"): return pools_by_tier["belt3"]
    large = pools_by_tier.get("large") or pools_by_tier.get("ind_large") or ()
    medium = pools_by_tier.get("medium") or pools_by_tier.get("med") or pools_by_tier.get("ind_med") or ()
    small = pools_by_tier.get("small") or pools_by_tier.get("small_res") or pools_by_tier.get("small_kit") or ()
    if area_m2 >= 400.0 or (category == "industrial" and area_m2 >= 180.0): return large or medium or small
    return (medium or large or small) if (area_m2 >= 150.0 or category == "commercial") else (small or medium or large)

def _bldg_dict(asset: str, wx: float, wy: float, wz: float, yaw_v: float, s_m: float, lat_m: float, belt: int, sc: float, sc_y: float, tint: list[float]) -> dict[str, Any]:
    return {"asset": asset, "asset_type": asset, "pos": [r2(wx), r2(wy), r2(wz)], "yaw_rad": yaw_v, "s_m": r2(s_m), "lateral_m": r2(lat_m),
            "belt": belt, "use_detail_normal": True, "scale": [r2(sc), r2(sc_y), r2(sc)], "tint_rgb": tint}

def _parse_river_polys(river_polygons: Sequence[Any] | None) -> list[list[tuple[float, float]]]:
    return [pts for rp in (river_polygons or ()) for pts in ([[(float(p[0]), float(p[-1])) for p in (rp.get("points_xz", rp.get("polygon_xz", rp.get("xz", ()))) if isinstance(rp, dict) else rp) if isinstance(p, (list, tuple)) and len(p) >= 2]]) if len(pts) >= 3]

def _clear_rivers(cx: float, cz: float, pts: Sequence[tuple[float, float]], rpolys: Sequence[Sequence[tuple[float, float]]]) -> bool:
    return (not rpolys) or not any(point_in_polygon_xz(px, pz, rp) for px, pz in ((cx, cz), *pts) for rp in rpolys)

def _check_obb(road_idx: RoadClearanceIndex, placed_obbs: Sequence[Sequence[tuple[float, float]]], rpolys: Sequence[Sequence[tuple[float, float]]],
               wx: float, wz: float, w: float, d: float, yaw_v: float, min_road: float, min_sw: float | None, pad_bldg: float) -> list[tuple[float, float]] | None:
    if not road_idx.obb_clear(wx, wz, w, d, yaw_v, min_gap_m=min_road) or (min_sw is not None and not road_idx.obb_sidewalk_clear(wx, wz, w, d, yaw_v, min_gap_m=min_sw)): return None
    obb = obb_corners_xz(wx, wz, w, d, yaw_v)
    return None if (not _clear_rivers(wx, wz, obb, rpolys) or any(obb_overlap_sat(obb, prev, pad=pad_bldg) for prev in placed_obbs)) else obb

def _fol_tint(rng: random.Random) -> list[float]:
    return [round(clamp(rng.uniform(*c), 0.72, 1.18), 2) for c in rng.choice(FOLIAGE_PALETTES)]

def place_real_footprints(
    corridor: CorridorFrame, footprints: Any, road_idx: RoadClearanceIndex, placed_obbs: list[list[tuple[float, float]]],
    asset_footprints: dict[str, tuple[float, float]], pools_by_tier: dict[str, Sequence[str]], rng: random.Random,
    s_range: tuple[float, float], lat_range: tuple[float, float] = (22.0, 138.0), exclusions: Sequence[Any] | None = None,
    min_road_gap: float = 3.2, pad_bldg: float = 1.4, diversity_tracker: FacadeDiversityTracker | None = None,
    geo_mapper: Callable[[float, float], tuple[float, float]] | None = None, d_yaw: float = 0.0,
    belt1_max_lat: float = 42.0, belt2_max_lat: float = 95.0, dem_y_fn: Callable[[float, float], float] | None = None,
) -> list[dict[str, Any]]:
    """Place Overture/OSM footprints across Belts 1/2/3 with OBB clearance & facade diversity."""
    fp_items = sorted(_extract_footprint_list(footprints), key=lambda b: -float(b.get("area_m2", 0.0)))
    tracker, y_sample = (diversity_tracker if diversity_tracker is not None else FacadeDiversityTracker()), (dem_y_fn or corridor.sample_dem_y)
    mapper = geo_mapper or (corridor.map_geo_xz if corridor.has_geo_transform else (lambda gx, gz: (gx, gz)))
    s_lo, s_hi, lat_lo, lat_hi, placed = float(s_range[0]), float(s_range[1]), float(lat_range[0]), float(lat_range[1]), []
    for idx, fp in enumerate(fp_items):
        wx, wz = mapper(float(fp["cx"]), float(fp["cz"])); s_m, lat_m = corridor.to_slat(wx, wz); abs_lat = abs(lat_m)
        if s_m < s_lo or s_m > s_hi or abs_lat < lat_lo or abs_lat > lat_hi or _is_excluded(s_m, lat_m, wx, wz, exclusions): continue
        area, cat = float(fp.get("area_m2", 90.0)), str(fp.get("category", "industrial")).strip().lower()
        belt, side = (1 if abs_lat < belt1_max_lat else (2 if abs_lat < belt2_max_lat else 3)), (1 if lat_m >= 0.0 else -1)
        yaw_b = round(wrap_pi(float(fp.get("yaw_rad", corridor.yaw_at(s_m))) + float(d_yaw)), 4)
        tint, pool = [round(rng.uniform(0.86, 1.07), 2) for _ in range(3)], _resolve_tier_pool(pools_by_tier, area, cat, belt)
        if not pool: continue
        asset = tracker.pick_diverse_asset(side, pool, idx, tint, record=False); bw, bd = asset_footprints.get(asset, (16.0, 12.0))
        sc_val = clamp(math.sqrt(max(area, 45.0) / max(bw * bd, 55.0)), 0.78, 1.16); sc_y = clamp(sc_val, 0.85, 1.14)
        obb = _check_obb(road_idx, placed_obbs, (), wx, wz, bw * sc_val, bd * sc_val, yaw_b, min_road_gap, None, pad_bldg)
        if obb is None: continue
        g_vals = [float(y_sample(px, pz)) for px, pz in [(wx, wz)] + obb]
        is_no_plinth = (belt == 3) or ("highrise" in asset) or ("belt3" in asset) or asset.startswith("kit_toe3_")
        placed_obbs.append(obb); tracker.record(side, asset, tint)
        placed.append(_bldg_dict(asset, wx, (min(g_vals) - 0.04) if is_no_plinth else (max(g_vals) - 0.05), wz, yaw_b, s_m, lat_m, belt, sc_val, sc_y, tint))
    return placed

def _foliage_footprint(asset: str, sc: float) -> tuple[float, float, float]:
    w, d, gap, scaled = _FOLIAGE_FOOTPRINT_SPECS.get(asset, (2.4, 2.4, 0.75, True))
    return (w * sc, d * sc, gap) if scaled else (w, d, gap)

def _sample_foliage_tilt(asset: str, rng: random.Random, tilt_deg_range: tuple[float, float]) -> tuple[float, float]:
    lo, hi = max(0.0, float(tilt_deg_range[0])), max(max(0.0, float(tilt_deg_range[0])), float(tilt_deg_range[1]))
    if asset in _UPRIGHT_FOLIAGE_ASSETS:
        t_lo, t_hi = min(0.4, lo), min(1.4, hi); return round(rng.uniform(t_lo, t_hi) * rng.choice((-1.0, 1.0)), 2), round(rng.uniform(t_lo * 0.8, t_hi) * rng.choice((-1.0, 1.0)), 2)
    if asset.startswith("shrub_") or asset in _GROVE_ASSETS:
        cap = min(0.8 if asset in _GROVE_ASSETS else 1.2, hi); return round(rng.uniform(-cap, cap), 2), round(rng.uniform(-cap, cap), 2)
    tx, tz = rng.uniform(lo, hi) * rng.choice((-1.0, 1.0)), rng.uniform(lo * 0.6, hi) * rng.choice((-1.0, 1.0))
    return (round(tz, 2), round(tx, 2)) if rng.random() < 0.45 else (round(tx, 2), round(tz, 2))

def place_organic_foliage(
    corridor: CorridorFrame, candidates: Sequence[Any], road_idx: RoadClearanceIndex, bldg_obbs: Sequence[Sequence[tuple[float, float]]],
    rng: random.Random, existing_pts: list[tuple[float, float, float]] | None = None, min_road: float = 2.4, min_tree_gap: float = 5.0,
    scale_range: tuple[float, float] = (0.85, 1.18), tilt_deg_range: tuple[float, float] = (1.0, 4.0), dem_y_fn: Callable[[float, float], float] | None = None,
) -> list[dict[str, Any]]:
    """Place 3-tier organic foliage with strict scale, tilt, tint, sidewalk & OBB clearance."""
    placed_pts, y_sample, out = (existing_pts if existing_pts is not None else []), (dem_y_fn or corridor.sample_dem_y), []
    for cand in candidates:
        if isinstance(cand, dict):
            asset = str(cand["asset"])
            x, z = (float(cand["x"]), float(cand["z"])) if ("x" in cand and "z" in cand) else corridor.xz(float(cand["s_m"]), float(cand.get("lat_m", 0.0)))
            c_min_road, c_min_gap, c_scale_rng = float(cand.get("min_road", min_road)), float(cand.get("min_tree_gap", min_tree_gap)), tuple(cand.get("scale_range", scale_range))
            yaw_ovr, tint_ovr = cand.get("yaw_override", cand.get("yaw_rad")), cand.get("tint_rgb")
        else:
            asset, x, z = str(cand[0]), float(cand[1]), float(cand[2])
            c_min_road, c_min_gap, c_scale_rng, yaw_ovr, tint_ovr = float(min_road), float(min_tree_gap), scale_range, (cand[3] if len(cand) >= 4 else None), None
        if road_idx.min_clearance(x, z) < c_min_road or any(math.hypot(x - px, z - pz) < max(c_min_gap, pr) for px, pz, pr in placed_pts): continue
        sc_lo = clamp(float(c_scale_rng[0]), 0.85, 1.18); sc = round(rng.uniform(sc_lo, clamp(float(c_scale_rng[1]), sc_lo, 1.18)), 2)
        sc_y = round(clamp(sc * rng.uniform(0.94, 1.07), 0.85, 1.24), 2)
        yaw_val = round(wrap_pi(float(yaw_ovr) + rng.uniform(-0.06, 0.06)), 3) if yaw_ovr is not None else round(rng.uniform(-math.pi, math.pi), 3)
        fw, fd, sw_gap = _foliage_footprint(asset, sc)
        if not road_idx.obb_sidewalk_clear(x, z, fw, fd, yaw_val, min_gap_m=sw_gap): continue
        t_obb = obb_corners_xz(x, z, max(2.0, fw * 0.85), max(2.0, fd * 0.85), yaw_val)
        if any(obb_overlap_sat(t_obb, bobb, pad=0.70) for bobb in bldg_obbs): continue
        s_m, lat_m = corridor.to_slat(x, z)
        tint = [round(clamp(float(tint_ovr[i]), 0.72, 1.18), 2) for i in range(3)] if (tint_ovr is not None and len(tint_ovr) >= 3) else _fol_tint(rng)
        tx, tz = _sample_foliage_tilt(asset, rng, tilt_deg_range)
        out.append({"asset": asset, "asset_type": asset, "pos": [r2(x), r2(float(y_sample(x, z))), r2(z)], "yaw_rad": yaw_val,
                    "tilt_x_deg": tx, "tilt_z_deg": tz, "scale": [sc, sc_y, sc], "tint_rgb": tint, "s_m": r2(s_m), "lateral_m": r2(lat_m)})
        placed_pts.append((x, z, c_min_gap * 0.85))
    return out

def make_qcvn_traffic_light(
    pos_xyz: Sequence[float], approach_fwd_xz: Sequence[float], s_m: float, junction_s_m: float, stop_line_s_m: float,
    approach_dir: str, lane_group: str, lat_m: float, phase_offset_s: float = 0.0, cross_approach: str | None = None,
) -> dict[str, Any]:
    """Emit a QCVN 41:2019 cantilever countdown traffic light strictly BEFORE stop line."""
    adir = str(approach_dir).strip().lower()
    if adir not in ("nb", "sb"): raise ValueError(f"approach_dir must be 'nb' or 'sb', got {approach_dir!r}.")
    s_val, j_val, st_val = float(s_m), float(junction_s_m), float(stop_line_s_m)
    if (adir == "nb" and not (s_val <= st_val + 1e-6 and s_val < j_val and st_val < j_val)) or (adir == "sb" and not (s_val >= st_val - 1e-6 and s_val > j_val and st_val > j_val)):
        raise ValueError(f"{adir.upper()} traffic light '{lane_group}' must sit BEFORE stop line & junction: s_m={s_val}, stop={st_val}, jct={j_val}.")
    fx_raw, fz_raw = float(approach_fwd_xz[0]), float(approach_fwd_xz[1]); flen = math.hypot(fx_raw, fz_raw)
    if flen < 1e-6: raise ValueError(f"approach_fwd_xz for '{lane_group}' must be non-zero.")
    ufx, ufz = fx_raw / flen, fz_raw / flen; yaw = round(wrap_pi(math.atan2(-ufx, -ufz)), 4); rx, rz = -ufz, ufx
    arm_dot, led_dot = (-math.cos(yaw)) * (-rx) + math.sin(yaw) * (-rz), math.sin(yaw) * (-ufx) + math.cos(yaw) * (-ufz)
    if arm_dot < 0.999 or led_dot < 0.999: raise AssertionError(f"Traffic light '{lane_group}' yaw check failed: arm={arm_dot:.5f}, led={led_dot:.5f}.")
    return {"asset": "prop_vn_traffic_light", "asset_type": "prop_vn_traffic_light", "prop_type": "prop_vn_traffic_light",
            "pos": [r2(pos_xyz[0]), r2(pos_xyz[1]), r2(pos_xyz[2])], "yaw_rad": yaw, "yaw_deg": r2(math.degrees(yaw)), "s_m": r2(s_val),
            "lateral_m": r2(lat_m), "lat_m": r2(lat_m), "junction_s_m": r2(j_val), "stop_line_s_m": r2(st_val), "approach_dir": adir,
            "cross_approach": str(cross_approach if cross_approach is not None else adir), "lane_group": str(lane_group),
            "phase_offset_s": r2(phase_offset_s), "expect_fwd": [round(ufx, 5), round(ufz, 5)]}

def verify_qcvn_traffic_lights(props: Sequence[dict[str, Any]], road_idx: RoadClearanceIndex | None = None, min_clearance_m: float = 0.30) -> list[str]:
    """Audit all QCVN traffic light props for orientation dots, BEFORE order & carriageway gap."""
    errors: list[str] = []
    for idx, prop in enumerate(props):
        if not isinstance(prop, dict) or "traffic_light" not in str(prop.get("asset_type") or prop.get("asset") or prop.get("prop_type") or ""): continue
        tag, adir = str(prop.get("lane_group") or f"traffic_light[{idx}]"), str(prop.get("approach_dir") or "").strip().lower()
        s_val, j_val, st_val = prop.get("s_m"), prop.get("junction_s_m"), prop.get("stop_line_s_m")
        if adir not in ("nb", "sb") or s_val is None or j_val is None: errors.append(f"{tag}: missing BEFORE-intersection metadata (approach_dir/s_m/junction_s_m).")
        else:
            sf, jf = float(s_val), float(j_val)
            if (adir == "nb" and sf >= jf) or (adir == "sb" and sf <= jf): errors.append(f"{tag}: {adir.upper()} traffic light AFTER junction (s_m={sf}, junction_s_m={jf}).")
            if st_val is not None and ((adir == "nb" and (sf > float(st_val) + 0.05 or float(st_val) >= jf)) or (adir == "sb" and (sf < float(st_val) - 0.05 or float(st_val) <= jf))):
                errors.append(f"{tag}: {adir.upper()} stop_line order violation (s={sf}, stop={st_val}, jct={jf}).")
        ef = prop.get("expect_fwd")
        if isinstance(ef, (list, tuple)) and len(ef) >= 2 and "yaw_rad" in prop:
            fl = math.hypot(float(ef[0]), float(ef[1]))
            if fl < 1e-6: errors.append(f"{tag}: zero expect_fwd vector.")
            else:
                ufx, ufz, yw = float(ef[0]) / fl, float(ef[1]) / fl, float(prop["yaw_rad"]); rx, rz = -ufz, ufx
                arm_dot, led_dot = (-math.cos(yw)) * (-rx) + math.sin(yw) * (-rz), math.sin(yw) * (-ufx) + math.cos(yw) * (-ufz)
                if arm_dot < 0.999: errors.append(f"{tag}: arm_dot={arm_dot:.5f} < 0.999.")
                if led_dot < 0.999: errors.append(f"{tag}: led_dot={led_dot:.5f} < 0.999.")
        if road_idx is not None and isinstance(prop.get("pos"), (list, tuple)) and len(prop["pos"]) >= 3:
            ec = road_idx.min_clearance(float(prop["pos"][0]), float(prop["pos"][2]))
            if ec < float(min_clearance_m): errors.append(f"{tag}: clips carriageway (clearance={ec:.3f}m < {min_clearance_m:.2f}m).")
    return errors

def make_verge_clutter_config(density_scale: float = 0.90, vis_range_m: float = 96.0, max_instances: int = 1650, types: Sequence[str] | None = None) -> dict[str, Any]:
    """Emit a validated ADR-0008 Rev 6.1 roadside verge_clutter configuration dict."""
    resolved = [str(t).strip() for t in (types if types is not None else DEFAULT_VERGE_TYPES) if str(t).strip()]
    if len(resolved) < 2: raise ValueError("verge_clutter requires at least 2 foliage tuft types.")
    return {"enabled": True, "density_scale": r2(clamp(float(density_scale), 0.15, 3.0)), "vis_range_m": r2(clamp(float(vis_range_m), 40.0, 220.0)),
            "max_instances": max(0, min(2500, int(max_instances))), "types": resolved}

def _gap_stations(occ_s: Sequence[float], s_lo: float, s_hi: float, max_gap: float, stagger: float) -> list[float]:
    anchors, out = [s_lo, *sorted(sv for sv in occ_s if s_lo <= sv <= s_hi), s_hi], []
    for sa, sb in zip(anchors, anchors[1:]):
        span = sb - sa
        if span <= max_gap: continue
        n_slots = max(1, int(math.ceil(span / max_gap)) - (1 if (sa > s_lo and sb < s_hi) else 0)); step = span / float(n_slots + 1)
        out.extend(st for k in range(1, n_slots + 1) if s_lo + 4.0 <= (st := sa + step * k + stagger) <= s_hi - 4.0)
    return out

def _try_place_rev62_item(
    corridor: CorridorFrame, road_idx: RoadClearanceIndex, placed_obbs: list[list[tuple[float, float]]], rpolys: Sequence[Sequence[tuple[float, float]]],
    exclusions: Sequence[Any] | None, y_sample: Callable[[float, float], float], rng: random.Random, asset: str, s_try: float, lat_try: float, belt: int,
    fp_map: dict[str, tuple[float, float]], min_road_gap: float, pad_bldg: float, is_fol: bool, scale_rng: tuple[float, float], align_corridor: bool, yaw_override: float | None = None,
) -> dict[str, Any] | None:
    wx, wz = corridor.xz(s_try, lat_try)
    if _is_excluded(s_try, lat_try, wx, wz, exclusions): return None
    sc = round(rng.uniform(scale_rng[0], scale_rng[1]), 2); sc_y = round(clamp(sc * rng.uniform(0.94, 1.08), 0.85, 1.18), 2)
    bw, bd = fp_map.get(asset, _FOLIAGE_FOOTPRINT_SPECS.get(asset, (16.0, 12.0, 1.0, True))[:2])
    yaw_v = (round(wrap_pi(yaw_override), 4) if yaw_override is not None else
             round(wrap_pi(corridor.yaw_at(s_try) + rng.choice((0.0, math.pi)) + rng.uniform(-0.14, 0.14)), 4) if align_corridor else round(rng.uniform(-math.pi, math.pi), 3))
    obb = _check_obb(road_idx, placed_obbs, rpolys, wx, wz, bw * sc, bd * sc, yaw_v, min_road_gap, 1.2, pad_bldg)
    if obb is None: return None
    y_seat = min(float(y_sample(px, pz)) for px, pz in [(wx, wz)] + obb) - 0.08; placed_obbs.append(obb)
    if is_fol:
        tx, tz = _sample_foliage_tilt(asset, rng, (0.5, 2.2))
        return {"asset": asset, "asset_type": asset, "pos": [r2(wx), r2(y_seat), r2(wz)], "yaw_rad": yaw_v, "tilt_x_deg": tx, "tilt_z_deg": tz,
                "scale": [sc, sc_y, sc], "tint_rgb": _fol_tint(rng), "s_m": r2(s_try), "lateral_m": r2(lat_try), "belt": belt}
    return _bldg_dict(asset, wx, y_seat, wz, yaw_v, s_try, lat_try, belt, sc, sc_y, [round(rng.uniform(0.86, 1.08), 2) for _ in range(3)])

def fill_belt23_sightlines(
    corridor: CorridorFrame, road_idx: RoadClearanceIndex, placed_obbs: list[list[tuple[float, float]]], rng: random.Random, s_range: tuple[float, float],
    zone_mode: str = "urban", sides: Sequence[int] = (-1, 1), max_gap_m: float = 42.0, belt2_lat_range: tuple[float, float] = (46.0, 88.0),
    belt3_lat_range: tuple[float, float] = (102.0, 156.0), belt2_pool: Sequence[str] | None = None, belt3_pool: Sequence[str] | None = None,
    river_polygons: Sequence[Any] | None = None, exclusions: Sequence[Any] | None = None, asset_footprints: dict[str, tuple[float, float]] | None = None,
    min_road_gap: float = 4.0, pad_bldg: float = 1.6, dem_y_fn: Callable[[float, float], float] | None = None,
) -> dict[str, list[dict[str, Any]]]:
    """Place staggered Belt 2 (40-95 m) & Belt 3 (95-165 m) sightline blockers across corridor gaps."""
    s_lo, s_hi, y_sample = float(s_range[0]), float(s_range[1]), (dem_y_fn or corridor.sample_dem_y)
    rpolys, fp_map = _parse_river_polys(river_polygons), {**BELT23_FOOTPRINTS, **(asset_footprints or {})}
    def_b2, def_b3 = _BELT23_POOLS.get(str(zone_mode).strip().lower(), _BELT23_POOLS["urban"])
    occ_pts = [corridor.to_slat(sum(p[0] for p in o) / len(o), sum(p[1] for p in o) / len(o)) for o in placed_obbs if o]
    bldgs, fol = [], []
    for belt, lat_rng, pool, stagger in ((2, belt2_lat_range, tuple(belt2_pool or def_b2), 0.0), (3, belt3_lat_range, tuple(belt3_pool or def_b3), min(16.0, max_gap_m * 0.38))):
        if not pool: continue
        for side in sides:
            occ_s = [sv for sv, lv in occ_pts if (lv * side) >= 0.0 and (lat_rng[0] - 12.0) <= abs(lv) <= (lat_rng[1] + 12.0)]
            for idx, s_base in enumerate(_gap_stations(occ_s, s_lo, s_hi, float(max_gap_m), stagger)):
                asset = str(pool[(idx + (1 if side < 0 else 0) + belt) % len(pool)])
                is_fol = asset in _GROVE_ASSETS or asset.startswith(("forest_", "shrub_")) or "treeline" in asset
                for attempt in range(4):
                    s_try = clamp(s_base + (0.0 if attempt == 0 else rng.uniform(-10.0, 10.0)), s_lo + 2.0, s_hi - 2.0)
                    lat_try = float(side) * (lat_rng[0] + (lat_rng[1] - lat_rng[0]) * clamp(0.18 + 0.24 * attempt + rng.uniform(-0.10, 0.10), 0.05, 0.95))
                    item = _try_place_rev62_item(corridor, road_idx, placed_obbs, rpolys, exclusions, y_sample, rng, asset, s_try, lat_try, belt, fp_map, min_road_gap, pad_bldg, is_fol, (0.90, 1.15), not is_fol)
                    if item is not None: (fol if is_fol else bldgs).append(item); occ_pts.append((s_try, lat_try)); break
    return {"buildings": bldgs, "foliage": fol}

def build_open_lot_horizon_breakers(
    corridor: CorridorFrame, road_idx: RoadClearanceIndex, placed_obbs: list[list[tuple[float, float]]], rng: random.Random, s_range: tuple[float, float],
    sides: Sequence[int] = (-1, 1), river_polygons: Sequence[Any] | None = None, exclusions: Sequence[Any] | None = None, grove_spacing_m: float = 28.0,
    grove_pool: Sequence[str] = ("forest_vn_bamboo_grove", "forest_vn_hill_grove", "kit_vn_riverbank_treeline_grove"),
    landuse_kinds: Sequence[str] = ("laterite_dirt", "dry_meadow", "gravel_yard"), landuse_spacing_m: float = 70.0, fg_prop_spacing_m: float = 48.0,
    include_pylons: bool = True, dem_y_fn: Callable[[float, float], float] | None = None, asset_footprints: dict[str, tuple[float, float]] | None = None,
) -> dict[str, list[dict[str, Any]]]:
    """Generate Rev 6.2 open-lot horizon breakers: 2-layer groves, micro-landuse & 25-85 m grounding props."""
    s_lo, s_hi, y_sample = float(s_range[0]), float(s_range[1]), (dem_y_fn or corridor.sample_dem_y)
    rpolys, fp_map, bldgs, fol, props, lu_zones, g_step = _parse_river_polys(river_polygons), {**BELT23_FOOTPRINTS, **(asset_footprints or {})}, [], [], [], [], max(16.0, float(grove_spacing_m))
    for layer_idx, (lat_lo, lat_hi, stag) in enumerate(((95.0, 128.0, 0.0), (132.0, 170.0, g_step * 0.5))):
        for side in sides:
            s_cur, k = s_lo + 8.0 + stag, 0
            while s_cur <= s_hi - 8.0:
                asset = str(grove_pool[(k + layer_idx + (1 if side < 0 else 0)) % len(grove_pool)])
                for _ in range(3):
                    it = _try_place_rev62_item(corridor, road_idx, placed_obbs, rpolys, exclusions, y_sample, rng, asset, clamp(s_cur + rng.uniform(-5.0, 5.0), s_lo + 2.0, s_hi - 2.0), float(side) * rng.uniform(lat_lo, lat_hi), 3, fp_map, 4.0, 1.4, True, (0.90, 1.18), False)
                    if it is not None: fol.append(it); break
                s_cur += g_step; k += 1
    lu_step = max(32.0, float(landuse_spacing_m))
    for side in (sides if landuse_kinds else ()):
        s_cur, k = s_lo + lu_step * 0.45, 0
        while s_cur <= s_hi - 16.0:
            kind, lat_c = str(landuse_kinds[(k + (1 if side < 0 else 0)) % len(landuse_kinds)]), float(side) * rng.uniform(42.0, 96.0); cx, cz = corridor.xz(s_cur, lat_c)
            if not _is_excluded(s_cur, lat_c, cx, cz, exclusions) and road_idx.min_clearance(cx, cz) >= 6.0:
                rs, rl = rng.uniform(16.0, 26.0), rng.uniform(12.0, 20.0)
                poly = [corridor.xz(s_cur + rs * math.cos(i * math.pi / 3.0) * rng.uniform(0.82, 1.12), lat_c + rl * math.sin(i * math.pi / 3.0) * rng.uniform(0.82, 1.12)) for i in range(6)]
                if _clear_rivers(cx, cz, poly, rpolys) and all(road_idx.min_clearance(px, pz) >= 2.5 for px, pz in poly):
                    lu_zones.append({"id": f"open_lu_{'r' if side > 0 else 'l'}_{k}", "kind": kind, "group": kind, "name": f"Open Lot {kind.replace('_', ' ').title()}", "polygon_xz": [[r2(px), r2(pz)] for px, pz in poly]})
            s_cur += lu_step; k += 1
    fg_step, fences_p = max(24.0, float(fg_prop_spacing_m)), ("kit_vn_corrugated_lot_fence", "kit_vn_aggregate_yard_fence")
    shrubs_p, pylons_p = ("shrub_vn_highway_hedge", "shrub_vn_bougainvillea", "shrub_vn_toe3_verge_weed_c"), ("prop_vn_hv_lattice_pylon", "prop_vn_telecom_tower_lattice")
    for side in sides:
        s_cur, k = s_lo + 16.0, 0
        while s_cur <= s_hi - 16.0:
            f_asset, s_f = fences_p[k % len(fences_p)], clamp(s_cur + rng.uniform(-6.0, 6.0), s_lo + 4.0, s_hi - 4.0)
            f_yaw = (corridor.yaw_at(s_f) - float(side) * (math.pi * 0.5)) if f_asset == "kit_vn_corrugated_lot_fence" else None
            f_it = _try_place_rev62_item(corridor, road_idx, placed_obbs, rpolys, exclusions, y_sample, rng, f_asset, s_f, float(side) * rng.uniform(26.0, 44.0), 1, fp_map, 3.2, 1.2, False, (0.92, 1.12), True, yaw_override=f_yaw)
            if f_it is not None: bldgs.append(f_it)
            sh_it = _try_place_rev62_item(corridor, road_idx, placed_obbs, rpolys, exclusions, y_sample, rng, shrubs_p[k % len(shrubs_p)], clamp(s_cur + fg_step * 0.45 + rng.uniform(-5.0, 5.0), s_lo + 4.0, s_hi - 4.0), float(side) * rng.uniform(27.0, 62.0), 1, fp_map, 2.8, 0.9, True, (0.86, 1.16), False)
            if sh_it is not None: fol.append(sh_it)
            if include_pylons and (k % 2 == 0):
                p_it = _try_place_rev62_item(corridor, road_idx, placed_obbs, rpolys, exclusions, y_sample, rng, pylons_p[(k // 2) % len(pylons_p)], clamp(s_cur + rng.uniform(-8.0, 8.0), s_lo + 6.0, s_hi - 6.0), float(side) * rng.uniform(54.0, 84.0), 2, fp_map, 4.0, 1.8, False, (0.94, 1.08), False)
                if p_it is not None: props.append(p_it)
            s_cur += fg_step; k += 1
    return {"buildings": bldgs, "foliage": fol, "props": props, "landuse_zones": lu_zones}

def _dist_to_poly_xz(px: float, pz: float, poly: Sequence[tuple[float, float]]) -> float:
    if point_in_polygon_xz(px, pz, poly): return 0.0
    best, n = 1e9, len(poly)
    for i in range(n):
        ax, az, bx, bz = poly[i][0], poly[i][1], poly[(i + 1) % n][0], poly[(i + 1) % n][1]; abx, abz = bx - ax, bz - az; l2 = abx * abx + abz * abz
        t = clamp(((px - ax) * abx + (pz - az) * abz) / l2, 0.0, 1.0) if l2 > 1e-9 else 0.0; best = min(best, math.hypot(px - (ax + abx * t), pz - (az + abz * t)))
    return best

def _clear_interact_zones(wx: float, wz: float, zones: Sequence[dict[str, Any]] | None, min_gap: float) -> bool:
    return not any(isinstance(z, dict) and isinstance(z.get("pos"), (list, tuple)) and len(z["pos"]) >= 3 and math.hypot(wx - float(z["pos"][0]), wz - float(z["pos"][2])) < min_gap for z in (zones or ()))

def fill_belt1_contiguous_frontage(
    corridor: CorridorFrame, road_idx: RoadClearanceIndex, placed_obbs: list[list[tuple[float, float]]], rng: random.Random, s_range: tuple[float, float],
    sides: Sequence[int] = (-1, 1), lat_range: tuple[float, float] = (20.0, 38.0), step_m: float = 24.0, max_count: int = 24,
    pool: Sequence[str] = ("kit_vn_shophouse_row_3u_a", "kit_vn_shophouse_row_3u_b", "kit_vn_shophouse_row_4u_low"), river_polygons: Sequence[Any] | None = None,
    interact_zones: Sequence[dict[str, Any]] | None = None, exclusions: Sequence[Any] | None = None, asset_footprints: dict[str, tuple[float, float]] | None = None,
    min_road_gap: float = 3.2, min_sw_gap: float = 1.0, min_interact_gap: float = 20.0, pad_bldg: float = 1.1, scale_range: tuple[float, float] = (0.94, 1.06), dem_y_fn: Callable[[float, float], float] | None = None,
) -> list[dict[str, Any]]:
    """Fill Belt-1 urban frontage gaps with contiguous 20-24 m road-facing VN shophouse rows (+Z -> road)."""
    s_lo, s_hi, y_sample = float(s_range[0]), float(s_range[1]), (dem_y_fn or corridor.sample_dem_y)
    rpolys, fp_map, tracker, out = _parse_river_polys(river_polygons), {**BELT23_FOOTPRINTS, **(asset_footprints or {})}, FacadeDiversityTracker(), []
    if not pool or max_count <= 0: return out
    lat_lo, lat_hi, step, s_cur, k = float(lat_range[0]), max(float(lat_range[0]), float(lat_range[1])), max(16.0, float(step_m)), s_lo + 14.0, 0
    while s_cur <= s_hi - 14.0 and len(out) < max_count:
        for side in sides:
            if len(out) >= max_count: break
            tint = [round(rng.uniform(0.88, 1.06), 2) for _ in range(3)]
            asset = tracker.pick_diverse_asset(side, pool, k + (1 if side > 0 else 0), tint, record=False); bw, bd = fp_map.get(asset, (22.0, 11.9))
            for att in range(5):
                s_try = clamp(s_cur + (0.0 if att == 0 else rng.uniform(-5.5, 5.5)), s_lo + 12.0, s_hi - 12.0)
                lat_try = float(side) * (lat_lo + (lat_hi - lat_lo) * (att / 4.0) if lat_hi > lat_lo else lat_lo); wx, wz = corridor.xz(s_try, lat_try)
                if _is_excluded(s_try, lat_try, wx, wz, exclusions) or not _clear_interact_zones(wx, wz, interact_zones, min_interact_gap): continue
                sc, yaw_v = round(rng.uniform(scale_range[0], scale_range[1]), 2), round(wrap_pi(corridor.yaw_at(s_try) - float(side) * (math.pi * 0.5) + rng.uniform(-0.025, 0.025)), 4)
                sc_y = round(clamp(sc * rng.uniform(0.96, 1.05), 0.90, 1.12), 2)
                obb = _check_obb(road_idx, placed_obbs, rpolys, wx, wz, bw * sc, bd * sc, yaw_v, min_road_gap, min_sw_gap, pad_bldg)
                if obb is None: continue
                y_seat = max(float(y_sample(px, pz)) for px, pz in [(wx, wz), *obb]) - 0.05; placed_obbs.append(obb); tracker.record(side, asset, tint)
                out.append(_bldg_dict(asset, wx, y_seat, wz, yaw_v, s_try, lat_try, 1, sc, sc_y, tint)); break
        s_cur += step; k += 1
    return out

def scatter_vn_street_clutter(
    corridor: CorridorFrame, road_idx: RoadClearanceIndex, frontage_buildings: Sequence[dict[str, Any]], rng: random.Random,
    s_range: tuple[float, float] | None = None, interact_zones: Sequence[dict[str, Any]] | None = None, river_polygons: Sequence[Any] | None = None,
    exclusions: Sequence[Any] | None = None, placed_obbs: list[list[tuple[float, float]]] | None = None, yard_spots: Sequence[dict[str, Any]] | None = None,
    asset_footprints: dict[str, tuple[float, float]] | None = None, include_sidewalk: bool = True, include_rooftop: bool = True,
    max_sidewalk: int = 36, max_rooftop: int = 24, min_road_gap: float = 1.9, min_interact_gap: float = 16.0, dem_y_fn: Callable[[float, float], float] | None = None,
) -> list[dict[str, Any]]:
    """Scatter VN sidewalk pots/awnings, flat-rooftop tank/AC clusters & yard forecourt/vehicle props."""
    y_sample, rpolys, fp_map = (dem_y_fn or corridor.sample_dem_y), _parse_river_polys(river_polygons), {**BELT23_FOOTPRINTS, **(asset_footprints or {})}
    obbs, (s_lo, s_hi) = (placed_obbs if placed_obbs is not None else []), ((float(s_range[0]), float(s_range[1])) if s_range is not None else (-1e9, 1e9))
    out, sw_pts, sw_count, roof_count, sw_pool = [], [], 0, 0, ("prop_vn_sidewalk_clutter_pots", "prop_vn_sidewalk_awning_stall")
    cands = [b for b in frontage_buildings if isinstance(b, dict) and isinstance(b.get("pos"), (list, tuple)) and len(b["pos"]) >= 3]
    rng.shuffle(cands)
    for idx, b in enumerate(cands):
        bx, by, bz = float(b["pos"][0]), float(b["pos"][1]), float(b["pos"][2]); s_b, lat_b = corridor.to_slat(bx, bz)
        if not (s_lo <= s_b <= s_hi) or not (14.0 <= abs(lat_b) <= 52.0): continue
        asset_b, sc_raw, yw_b = str(b.get("asset_type") or b.get("asset") or ""), b.get("scale", (1.0, 1.0, 1.0)), float(b.get("yaw_rad", 0.0))
        sx = float(sc_raw[0]) if isinstance(sc_raw, (list, tuple)) and sc_raw else (float(sc_raw) if isinstance(sc_raw, (int, float)) else 1.0)
        sy, sz = (float(sc_raw[1]) if isinstance(sc_raw, (list, tuple)) and len(sc_raw) >= 2 else sx), (float(sc_raw[2]) if isinstance(sc_raw, (list, tuple)) and len(sc_raw) >= 3 else sx)
        if include_rooftop and roof_count < max_rooftop and asset_b in REV63_ROOFTOP_SLABS:
            lx, roof_y, lz = REV63_ROOFTOP_SLABS[asset_b]; lx += rng.uniform(-0.45, 0.45); lz += rng.uniform(-0.45, 0.45); c_y, s_y = math.cos(yw_b), math.sin(yw_b)
            rx, ry, rz = bx + c_y * (lx * sx) + s_y * (lz * sz), by + roof_y * sy - 0.02, bz - s_y * (lx * sx) + c_y * (lz * sz)
            if not _is_excluded(s_b, lat_b, rx, rz, exclusions):
                sc_r = round(rng.uniform(0.92, 1.08), 2); roof_count += 1
                out.append({"asset": "prop_vn_rooftop_tank_ac_cluster", "asset_type": "prop_vn_rooftop_tank_ac_cluster", "pos": [r2(rx), r2(ry), r2(rz)],
                            "yaw_rad": round(wrap_pi(yw_b + rng.choice((0.0, math.pi * 0.5, math.pi))), 4), "s_m": r2(s_b), "lateral_m": r2(lat_b), "belt": 1, "scale": [sc_r, sc_r, sc_r]})
        if include_sidewalk and sw_count < max_sidewalk and abs(lat_b) <= 44.0 and any(k in asset_b for k in ("shophouse", "townhouse", "shop_", "cafe", "eatery", "corner_", "terrace")):
            side, (bw_b, bd_b) = (1 if lat_b >= 0.0 else -1), fp_map.get(asset_b, (12.0, 11.5))
            near_lat = min(corridor.to_slat(cx, cz)[1] * side for cx, cz in obb_corners_xz(bx, bz, bw_b * sx, bd_b * sz, yw_b))
            p_asset = sw_pool[idx % len(sw_pool)]; pw, pd, sc_p = *fp_map.get(p_asset, (3.4, 1.8)), round(rng.uniform(0.92, 1.08), 2)
            s_p, lat_p = s_b + rng.uniform(-min(3.5, bw_b * 0.25), min(3.5, bw_b * 0.25)), float(side) * (near_lat - (pd * sc_p * 0.5 + 0.55))
            wx, wz = corridor.xz(s_p, lat_p); yw_p = round(wrap_pi(corridor.yaw_at(s_p) - float(side) * (math.pi * 0.5) + rng.uniform(-0.08, 0.08)), 4)
            if (not _is_excluded(s_p, lat_p, wx, wz, exclusions) and _clear_interact_zones(wx, wz, interact_zones, min_interact_gap)
                    and all(math.hypot(wx - px, wz - pz) >= 5.5 for px, pz in sw_pts)
                    and _check_obb(road_idx, obbs, rpolys, wx, wz, pw * sc_p, pd * sc_p, yw_p, min_road_gap, None, 0.12) is not None):
                sw_pts.append((wx, wz)); sw_count += 1
                out.append({"asset": p_asset, "asset_type": p_asset, "pos": [r2(wx), r2(float(y_sample(wx, wz)) - 0.02), r2(wz)],
                            "yaw_rad": yw_p, "s_m": r2(s_p), "lateral_m": r2(lat_p), "belt": 1, "scale": [sc_p, sc_p, sc_p]})
    for sp in yard_spots or ():
        if not isinstance(sp, dict): continue
        asset, tint = str(sp.get("asset") or "prop_vn_yard_guard_booth_cones"), (list(sp["tint_rgb"]) if sp.get("tint_rgb") else None)
        if tint is None and bool(sp.get("auto_mix", True)):
            if asset == "prop_vn_parking_car_sedan": asset, tint = pick_parked_car_type_and_tint(rng)
            elif asset == "prop_vn_parked_flatbed_truck": asset, tint = pick_parked_truck_type_and_tint(rng)
            elif asset == "prop_vn_parking_suv_pickup": tint = list(rng.choice(VN_CAR_TINTS))
            elif asset in _TRUCK_TINT_ASSETS: tint = list(rng.choice(VN_TRUCK_TINTS))
            elif asset == "prop_vn_parked_coach": tint = list(rng.choice(VN_COACH_TINTS))
        wx, wz = (float(sp["x"]), float(sp["z"])) if ("x" in sp and "z" in sp) else corridor.xz(float(sp["s_m"]), float(sp["lat_m"]))
        s_v, lat_v = corridor.to_slat(wx, wz); sc, (bw, bd) = float(sp.get("scale", 1.0)), fp_map.get(asset, (4.6, 2.4))
        yw = float(sp["yaw_rad"]) if "yaw_rad" in sp else wrap_pi(corridor.yaw_at(s_v) - (1.0 if lat_v >= 0.0 else -1.0) * (math.pi * 0.5))
        if _is_excluded(s_v, lat_v, wx, wz, exclusions) or not _clear_interact_zones(wx, wz, interact_zones, float(sp.get("min_interact_gap", min_interact_gap))): continue
        y_obb = _check_obb(road_idx, obbs, rpolys, wx, wz, bw * sc, bd * sc, yw, float(sp.get("min_road_gap", max(min_road_gap, 2.4))), None, 0.45)
        if y_obb is None: continue
        obbs.append(y_obb); y_val = float(sp["y"]) if sp.get("y") is not None else float(y_sample(wx, wz))
        entry = {"asset": asset, "asset_type": asset, "pos": [r2(wx), r2(y_val), r2(wz)], "yaw_rad": round(wrap_pi(yw), 4), "s_m": r2(s_v), "lateral_m": r2(lat_v), "belt": 1, "scale": [r2(sc), r2(sc), r2(sc)]}
        if tint: entry["tint_rgb"] = tint
        out.append(entry)
    return out

def scatter_riverbank_reeds(
    corridor: CorridorFrame, road_idx: RoadClearanceIndex, river_polygons: Sequence[Any], rng: random.Random,
    paved_lots: Sequence[dict[str, Any]] | None = None, exclusions: Sequence[Any] | None = None, default_water_y: float = 1.8,
    max_road_dist_m: float = 240.0, reed_step_m: float = 9.0, hyacinth_step_m: float = 13.0, min_road_gap: float = 4.0,
    min_sw_gap: float = 2.5, max_reeds: int = 72, max_hyacinth: int = 44, dem_y_fn: Callable[[float, float], float] | None = None,
) -> list[dict[str, Any]]:
    """Scatter riverbank reeds on natural bank toes & floating water hyacinth slightly inset on water."""
    _ = dem_y_fn; all_rpolys = _parse_river_polys(river_polygons)
    flat_polys = [pts for lt in (paved_lots or ()) if isinstance(lt, dict) and bool(lt.get("flat_terrace", False))
                  for pts in ([[(float(p[0]), float(p[-1])) for p in (lt.get("points_xz") or lt.get("polygon_xz") or ()) if isinstance(p, (list, tuple)) and len(p) >= 2]]) if len(pts) >= 3]
    reed_cands, hya_cands = [], []
    for rp in river_polygons or ():
        if not isinstance(rp, dict) or str(rp.get("bank_style", "mossy_rip_rap")).strip().lower() == "none": continue
        poly = [(float(p[0]), float(p[-1])) for p in rp.get("points_xz", rp.get("polygon_xz", rp.get("xz", ()))) if isinstance(p, (list, tuple)) and len(p) >= 2]
        if len(poly) < 3: continue
        wy, n = float(rp.get("water_y_m", default_water_y)), len(poly)
        out_sign = 1.0 if sum(poly[i][0] * poly[(i + 1) % n][1] - poly[(i + 1) % n][0] * poly[i][1] for i in range(n)) >= 0.0 else -1.0
        for ei in range(n):
            p0, p1 = poly[ei], poly[(ei + 1) % n]; dx, dz = p1[0] - p0[0], p1[1] - p0[1]; elen = math.hypot(dx, dz)
            if elen < 1.5: continue
            ux, uz = dx / elen, dz / elen; ox, oz, mx, mz = uz * out_sign, -ux * out_sign, 0.5 * (p0[0] + p1[0]), 0.5 * (p0[1] + p1[1])
            if point_in_polygon_xz(mx + ox * 0.5, mz + oz * 0.5, poly) and not point_in_polygon_xz(mx - ox * 0.5, mz - oz * 0.5, poly): ox, oz = -ox, -oz
            edge_yaw = math.atan2(-ux, -uz)
            for is_hya, step_v in ((False, reed_step_m), (True, hyacinth_step_m)):
                d_cur = rng.uniform(1.5, step_v * 0.70)
                while d_cur < elen - 1.0:
                    bx, bz = p0[0] + ux * d_cur, p0[1] + uz * d_cur; s_b, lat_b = corridor.to_slat(bx, bz)
                    if abs(lat_b) <= max_road_dist_m and (corridor.s_start - 80.0) <= s_b <= (corridor.s_max + 80.0):
                        off = -rng.uniform(1.5, 4.0) if is_hya else rng.uniform(0.40, 1.35); wx, wz, sc = bx + ox * off, bz + oz * off, round(rng.uniform(0.85, 1.18), 2)
                        yw = round(rng.uniform(-math.pi, math.pi), 3) if is_hya else round(wrap_pi(edge_yaw + rng.uniform(-0.35, 0.35)), 3)
                        in_ok = point_in_polygon_xz(wx, wz, poly) if is_hya else (not any(point_in_polygon_xz(wx, wz, rpl) for rpl in all_rpolys))
                        fw, fd, fpad = (3.8 * sc, 2.8 * sc, 2.2) if is_hya else (5.2 * sc, 2.7 * sc, 3.2)
                        if (in_ok and not _is_excluded(s_b, lat_b, wx, wz, exclusions) and not any(_dist_to_poly_xz(wx, wz, fp) < fpad for fp in flat_polys)
                                and road_idx.obb_clear(wx, wz, fw, fd, yw, min_gap_m=min_road_gap + (1.5 if is_hya else 0.0))
                                and road_idx.obb_sidewalk_clear(wx, wz, fw, fd, yw, min_gap_m=min_sw_gap + (1.0 if is_hya else 0.0))):
                            asset = "foliage_vn_water_hyacinth_patch" if is_hya else "foliage_vn_river_reeds_clump"
                            (hya_cands if is_hya else reed_cands).append((wx, wz, {
                                "asset": asset, "asset_type": asset, "yaw_rad": yw, "s_m": r2(s_b), "lateral_m": r2(lat_b), "belt": 1,
                                "pos": [r2(wx), r2(wy - 0.02 if is_hya else wy + rng.uniform(-0.05, 0.25)), r2(wz)],
                                "tilt_x_deg": 0.0 if is_hya else round(rng.uniform(-1.5, 1.5), 2), "tilt_z_deg": 0.0 if is_hya else round(rng.uniform(-1.5, 1.5), 2),
                                "scale": [sc, round(clamp(sc * rng.uniform(0.92, 1.12), 0.85, 1.24), 2), sc], "tint_rgb": _fol_tint(rng),
                            }))
                    d_cur += step_v * rng.uniform(0.85, 1.18)
    out: list[dict[str, Any]] = []
    for cands, cap, min_d in ((reed_cands, max_reeds, 4.2), (hya_cands, max_hyacinth, 4.0)):
        rng.shuffle(cands); kept: list[tuple[float, float]] = []
        for wx, wz, item in cands:
            if len(kept) >= cap: break
            if all(math.hypot(wx - px, wz - pz) >= min_d for px, pz in kept): kept.append((wx, wz)); out.append(item)
    return out

def fill_belt25_verticality(
    corridor: CorridorFrame, road_idx: RoadClearanceIndex, placed_obbs: list[list[tuple[float, float]]], rng: random.Random, s_range: tuple[float, float],
    zone_mode: str = "urban", sides: Sequence[int] = (-1, 1), step_m: float = 220.0, max_count: int = 18,
    midrise_lat_range: tuple[float, float] = (108.0, 198.0), skyline_lat_range: tuple[float, float] = (196.0, 325.0),
    kcn_lat_range: tuple[float, float] = (122.0, 248.0), river_polygons: Sequence[Any] | None = None, exclusions: Sequence[Any] | None = None,
    asset_footprints: dict[str, tuple[float, float]] | None = None, min_road_gap: float = 8.0, pad_bldg: float = 4.0,
    scale_range: tuple[float, float] = (0.90, 1.15), dem_y_fn: Callable[[float, float], float] | None = None,
) -> list[dict[str, Any]]:
    """Scatter Belt 2.5 / Belt 3 3D verticality silhouette clusters (108-330 m, SHADOW_OFF, belt=3)."""
    s_lo, s_hi, y_sample = float(s_range[0]), float(s_range[1]), (dem_y_fn or corridor.sample_dem_y)
    rpolys, fp_map, mode = _parse_river_polys(river_polygons), {**BELT23_FOOTPRINTS, **(asset_footprints or {})}, str(zone_mode).strip().lower()
    sched = ((("kit_vn_kcn_vertical_silhouette", kcn_lat_range), ("kit_vn_midrise_cluster_6f", midrise_lat_range), ("kit_vn_kcn_vertical_silhouette", kcn_lat_range)) if mode == "kcn" else
             (("kit_vn_midrise_cluster_6f", midrise_lat_range), ("kit_vn_kcn_vertical_silhouette", kcn_lat_range), ("kit_vn_skyline_cluster_15f", skyline_lat_range)) if mode == "mixed" else
             (("kit_vn_midrise_cluster_6f", midrise_lat_range), ("kit_vn_skyline_cluster_15f", skyline_lat_range)))
    out, step, s_cur, k = [], max(80.0, float(step_m)), float(s_range[0]) + max(80.0, float(step_m)) * 0.25, 0
    while s_cur <= s_hi - 20.0 and len(out) < max_count:
        for side in sides:
            if len(out) >= max_count: break
            asset, lat_rng = sched[(k + (1 if side > 0 else 0)) % len(sched)]; bw, bd, s_base = *fp_map.get(asset, (35.0, 21.0)), s_cur + (step * 0.35 if side > 0 else 0.0)
            for _ in range(5):
                s_try, lat_try = clamp(s_base + rng.uniform(-step * 0.25, step * 0.25), s_lo + 16.0, s_hi - 16.0), float(side) * max(105.0, rng.uniform(lat_rng[0], lat_rng[1]))
                wx, wz = corridor.xz(s_try, lat_try)
                if _is_excluded(s_try, lat_try, wx, wz, exclusions): continue
                sc, sc_y = round(rng.uniform(scale_range[0], scale_range[1]), 2), 0.0; sc_y = round(clamp(sc * rng.uniform(0.95, 1.08), 0.88, 1.20), 2)
                yaw_v = round(wrap_pi(corridor.yaw_at(s_try) - float(side) * (math.pi * 0.5) + rng.choice((0.0, math.pi)) + rng.uniform(-0.22, 0.22)), 4)
                obb = _check_obb(road_idx, placed_obbs, rpolys, wx, wz, bw * sc, bd * sc, yaw_v, min_road_gap, 2.5, pad_bldg)
                if obb is None: continue
                y_seat = min(float(y_sample(px, pz)) for px, pz in [(wx, wz), *obb]) - 0.15; placed_obbs.append(obb)
                out.append(_bldg_dict(asset, wx, y_seat, wz, yaw_v, s_try, lat_try, 3, sc, sc_y, [round(rng.uniform(0.86, 1.08), 2) for _ in range(3)])); break
        s_cur += step; k += 1
    return out

def _cross2_xz(ox: float, oz: float, px: float, pz: float, qx: float, qz: float) -> float:
    return (px - ox) * (qz - oz) - (pz - oz) * (qx - ox)

def _on_seg_xz(px: float, pz: float, ax: float, az: float, bx: float, bz: float, eps: float = 1e-7) -> bool:
    return min(ax, bx) - eps <= px <= max(ax, bx) + eps and min(az, bz) - eps <= pz <= max(az, bz) + eps

def _segments_intersect_xz(ax: float, az: float, bx: float, bz: float, cx: float, cz: float, dx: float, dz: float) -> bool:
    d1, d2 = _cross2_xz(cx, cz, dx, dz, ax, az), _cross2_xz(cx, cz, dx, dz, bx, bz)
    d3, d4 = _cross2_xz(ax, az, bx, bz, cx, cz), _cross2_xz(ax, az, bx, bz, dx, dz)
    if ((d1 > 1e-9 and d2 < -1e-9) or (d1 < -1e-9 and d2 > 1e-9)) and ((d3 > 1e-9 and d4 < -1e-9) or (d3 < -1e-9 and d4 > 1e-9)):
        return True
    return ((abs(d1) <= 1e-9 and _on_seg_xz(ax, az, cx, cz, dx, dz)) or (abs(d2) <= 1e-9 and _on_seg_xz(bx, bz, cx, cz, dx, dz))
            or (abs(d3) <= 1e-9 and _on_seg_xz(cx, cz, ax, az, bx, bz)) or (abs(d4) <= 1e-9 and _on_seg_xz(dx, dz, ax, az, bx, bz)))

def _pt_seg_dist_xz(px: float, pz: float, ax: float, az: float, bx: float, bz: float) -> float:
    abx, abz = bx - ax, bz - az
    l2 = abx * abx + abz * abz
    t = clamp(((px - ax) * abx + (pz - az) * abz) / l2, 0.0, 1.0) if l2 > 1e-9 else 0.0
    return math.hypot(px - (ax + abx * t), pz - (az + abz * t))

def segment_intersects_poly_xz(ax: float, az: float, bx: float, bz: float, poly: Sequence[tuple[float, float]], pad: float = 0.0) -> bool:
    """Exact 2D segment-vs-convex-polygon intersection check with Euclidean pad expansion."""
    n = len(poly)
    if n < 3:
        return False
    pad_v = max(0.0, float(pad))
    pxs, pzs = [p[0] for p in poly], [p[1] for p in poly]
    if max(pxs) + pad_v < min(ax, bx) or min(pxs) - pad_v > max(ax, bx) or max(pzs) + pad_v < min(az, bz) or min(pzs) - pad_v > max(az, bz):
        return False
    if point_in_polygon_xz(ax, az, poly) or point_in_polygon_xz(bx, bz, poly):
        return True
    best_d = 1e18
    for i in range(n):
        p0, p1 = poly[i], poly[(i + 1) % n]
        if _segments_intersect_xz(ax, az, bx, bz, p0[0], p0[1], p1[0], p1[1]):
            return True
        if pad_v > 0.0:
            best_d = min(best_d, _pt_seg_dist_xz(ax, az, p0[0], p0[1], p1[0], p1[1]),
                         _pt_seg_dist_xz(bx, bz, p0[0], p0[1], p1[0], p1[1]), _pt_seg_dist_xz(p0[0], p0[1], ax, az, bx, bz))
            if best_d <= pad_v:
                return True
    return False

def build_synced_pole_wire_run(
    corridor: CorridorFrame,
    road_idx: RoadClearanceIndex,
    bldg_obbs: Sequence[Sequence[tuple[float, float]]],
    s_range: tuple[float, float],
    side: int,
    lat_fn: Callable[[float], float] | float,
    step_m: float = 46.0,
    exclusions: Sequence[Any] | None = None,
    existing_lamps: Sequence[tuple[float, float]] | None = None,
    min_road_gap: float = 1.4,
    min_lamp_gap: float = 2.0,
    bldg_pad: float = 0.8,
    span_bldg_pad: float = 0.35,
    max_span_m: float = 68.0,
    sag_m: float = 0.70,
    dem_y_fn: Callable[[float, float], float] | None = None,
    km_tag: str | None = None,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Emit synchronized utility poles (cross-arm perpendicular to wires) & pole_span base wires."""
    s_lo, s_hi = float(s_range[0]), float(s_range[1])
    if s_hi <= s_lo:
        return [], []
    step = max(8.0, float(step_m))
    side_sgn = 1.0 if int(side) >= 0 else -1.0
    y_sample = dem_y_fn or corridor.sample_dem_y
    lamps = [(float(lp[0]), float(lp[-1])) for lp in (existing_lamps or ()) if isinstance(lp, (list, tuple)) and len(lp) >= 2]
    b_list = [list(bo) for bo in (bldg_obbs or ()) if len(bo) >= 3]

    def _eval_abs_lat(sv: float) -> float:
        return abs(float(lat_fn(sv))) if callable(lat_fn) else abs(float(lat_fn))

    def _span_clear(x0: float, z0: float, x1: float, z1: float) -> bool:
        return not any(segment_intersects_poly_xz(x0, z0, x1, z1, bo, pad=span_bldg_pad) for bo in b_list)

    def _span_excluded(pa: dict[str, Any], pb: dict[str, Any]) -> bool:
        if not exclusions:
            return False
        for k in range(1, 8):
            t = k / 8.0
            sx = pa["x"] + (pb["x"] - pa["x"]) * t
            sz = pa["z"] + (pb["z"] - pa["z"]) * t
            sm_t, lm_t = corridor.to_slat(sx, sz)
            if _is_excluded(sm_t, lm_t, sx, sz, exclusions):
                return True
        return False

    def _try_point(s_try: float, lat_try: float, prev_pt: dict[str, Any] | None) -> tuple[float, float] | None:
        if s_try < s_lo - 1e-6 or s_try > s_hi + 1e-6:
            return None
        wx, wz = corridor.xz(s_try, lat_try)
        if _is_excluded(s_try, lat_try, wx, wz, exclusions):
            return None
        if road_idx.min_clearance(wx, wz) < min_road_gap:
            return None
        if any(math.hypot(wx - lx, wz - lz) < min_lamp_gap for lx, lz in lamps):
            return None
        p_obb = obb_corners_xz(wx, wz, 0.7, 0.7, 0.0)
        if any(obb_overlap_sat(p_obb, bo, pad=bldg_pad) for bo in b_list):
            return None
        if prev_pt is not None and math.hypot(wx - prev_pt["x"], wz - prev_pt["z"]) < 8.0:
            return None
        return wx, wz

    runs: list[list[dict[str, Any]]] = []
    cur_run: list[dict[str, Any]] = []
    had_excl = False
    s_cur = s_lo
    while s_cur <= s_hi + 1e-6:
        base_abs = _eval_abs_lat(s_cur)
        nom_lat = side_sgn * base_abs
        nom_x, nom_z = corridor.xz(s_cur, nom_lat)
        if _is_excluded(s_cur, nom_lat, nom_x, nom_z, exclusions):
            had_excl = True
            s_cur += step
            continue

        prev_pt = cur_run[-1] if cur_run else None
        fallback_cand: dict[str, Any] | None = None
        chosen_cand: dict[str, Any] | None = None
        for lat_shift in (0.0, -1.0, -2.0):
            abs_try = max(0.0, base_abs + lat_shift)
            lat_try = side_sgn * abs_try
            for s_shift in (0.0, 4.0, -4.0, 8.0, -8.0):
                s_try = s_cur + s_shift
                pt = _try_point(s_try, lat_try, prev_pt)
                if pt is None:
                    continue
                wx, wz = pt
                cand = {"s_m": s_try, "lat_m": lat_try, "x": r2(wx), "y": r2(float(y_sample(wx, wz))), "z": r2(wz)}
                if prev_pt is None or had_excl:
                    chosen_cand = cand
                    break
                d_prev = math.hypot(cand["x"] - prev_pt["x"], cand["z"] - prev_pt["z"])
                if 8.0 <= d_prev <= max_span_m and not _span_excluded(prev_pt, cand) and _span_clear(prev_pt["x"], prev_pt["z"], cand["x"], cand["z"]):
                    chosen_cand = cand
                    break
                if fallback_cand is None:
                    fallback_cand = cand
            if chosen_cand is not None:
                break

        cand_final = chosen_cand if chosen_cand is not None else fallback_cand
        if cand_final is not None:
            can_connect = False
            if prev_pt is not None and not had_excl:
                d_prev = math.hypot(cand_final["x"] - prev_pt["x"], cand_final["z"] - prev_pt["z"])
                can_connect = (
                    8.0 <= d_prev <= max_span_m
                    and not _span_excluded(prev_pt, cand_final)
                    and _span_clear(prev_pt["x"], prev_pt["z"], cand_final["x"], cand_final["z"])
                )
            if can_connect:
                cur_run.append(cand_final)
            else:
                if len(cur_run) >= 2:
                    runs.append(cur_run)
                cur_run = [cand_final]
            had_excl = False
        s_cur += step

    if len(cur_run) >= 2:
        runs.append(cur_run)

    poles_out: list[dict[str, Any]] = []
    wires_out: list[dict[str, Any]] = []
    sag_r = round(float(sag_m), 2)
    for run in runs:
        run_poles: list[dict[str, Any]] = []
        n_r = len(run)
        for i, p in enumerate(run):
            if i == 0:
                dx, dz = run[1]["x"] - p["x"], run[1]["z"] - p["z"]
                ln = math.hypot(dx, dz) or 1.0
                ux, uz = dx / ln, dz / ln
            elif i == n_r - 1:
                dx, dz = p["x"] - run[i - 1]["x"], p["z"] - run[i - 1]["z"]
                ln = math.hypot(dx, dz) or 1.0
                ux, uz = dx / ln, dz / ln
            else:
                dx0, dz0 = p["x"] - run[i - 1]["x"], p["z"] - run[i - 1]["z"]
                l0 = math.hypot(dx0, dz0) or 1.0
                dx1, dz1 = run[i + 1]["x"] - p["x"], run[i + 1]["z"] - p["z"]
                l1 = math.hypot(dx1, dz1) or 1.0
                tx, tz = (dx0 / l0) + (dx1 / l1), (dz0 / l0) + (dz1 / l1)
                tl = math.hypot(tx, tz)
                ux, uz = (tx / tl, tz / tl) if tl > 1e-6 else (dx0 / l0, dz0 / l0)
            yaw_v = round(wrap_pi(math.atan2(-ux, -uz)), 4)
            pole_ent: dict[str, Any] = {
                "asset": "prop_vn_utility_pole",
                "asset_type": "prop_vn_utility_pole",
                "pos": [p["x"], p["y"], p["z"]],
                "yaw_rad": yaw_v,
                "s_m": r2(p["s_m"]),
                "lateral_m": r2(p["lat_m"]),
            }
            if km_tag:
                pole_ent["km_tag"] = str(km_tag)
            run_poles.append(pole_ent)
            poles_out.append(pole_ent)

        for i in range(n_r - 1):
            w_ent: dict[str, Any] = {
                "p0": list(run_poles[i]["pos"]),
                "p1": list(run_poles[i + 1]["pos"]),
                "mode": "pole_span",
                "sag_m": sag_r,
                "bundle": True,
            }
            if km_tag:
                w_ent["km_tag"] = str(km_tag)
            wires_out.append(w_ent)

    return poles_out, wires_out
