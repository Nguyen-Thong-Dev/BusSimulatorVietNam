"""Scenery placement, organic 3-tier foliage, Belt 2-3 sightlines & Rev 6.3 urban realism.

Provides reusable placement helpers for Overture/OSM footprints across Belts 1/2/3,
organic tropical foliage with strict sidewalk/building OBB clearance, QCVN 41:2019
BEFORE-intersection countdown traffic lights, Rev 6.1 verge clutter configs, Rev 6.2
Belt 2-3 sightline blocking + open-lot horizon breakers, and Rev 6.3 Belt-1 contiguous
frontage, VN street/yard/rooftop clutter, riverbank reeds/hyacinth & 3D verticality.
"""

from __future__ import annotations

import math
import random
from typing import Any, Callable, Sequence

from .clearance import FacadeDiversityTracker, RoadClearanceIndex, obb_corners_xz, obb_overlap_sat, point_in_polygon_xz
from .geometry import CorridorFrame, clamp, r2, wrap_pi

DEFAULT_VERGE_TYPES: tuple[str, ...] = ("grass_vn_toe3_verge_tuft_a", "grass_vn_toe3_verge_tuft_b", "shrub_vn_toe3_verge_weed_c")

# Authentic Vietnamese tropical foliage tint palettes (strictly within [0.72..1.18])
FOLIAGE_PALETTES: tuple[tuple[tuple[float, float], tuple[float, float], tuple[float, float]], ...] = (
    ((0.98, 1.14), (0.98, 1.12), (0.76, 0.90)),
    ((0.82, 0.96), (0.94, 1.10), (0.78, 0.92)),
    ((0.76, 0.88), (0.84, 0.98), (0.76, 0.88)),
)
_UPRIGHT_FOLIAGE_ASSETS: frozenset[str] = frozenset({"tree_vn_toe3_ashoka_columnar", "shrub_vn_toe3_conical_topiary"})
_FOLIAGE_FOOTPRINT_SPECS: dict[str, tuple[float, float, float, bool]] = {
    "shrub_vn_highway_hedge": (8.0, 1.9, 0.85, True), "shrub_vn_toe3_conical_topiary": (1.9, 1.9, 0.55, True),
    "shrub_vn_bougainvillea": (2.5, 2.5, 0.65, True), "shrub_vn_toe3_verge_weed_c": (1.8, 1.8, 0.55, True),
    "tree_vn_toe3_ashoka_columnar": (2.2, 2.2, 0.55, True), "forest_vn_hill_grove": (16.0, 16.0, 4.0, False),
    "forest_vn_bamboo_grove": (14.0, 14.0, 3.0, False), "kit_vn_riverbank_treeline_grove": (20.0, 13.0, 3.5, False),
}
BELT23_FOOTPRINTS: dict[str, tuple[float, float]] = {
    "kit_vn_belt2_neighborhood_block": (32.0, 18.0), "kit_vn_belt3_cluster_urban": (36.2, 21.0),
    "kit_vn_belt3_kcn_industrial_cluster": (42.0, 24.0), "forest_vn_hill_grove": (23.0, 19.0),
    "forest_vn_bamboo_grove": (12.0, 9.5), "kit_vn_riverbank_treeline_grove": (27.0, 18.0),
    "kit_vn_corrugated_lot_fence": (16.0, 1.2), "kit_vn_aggregate_yard_fence": (22.2, 15.2),
    "prop_vn_hv_lattice_pylon": (9.5, 5.5), "prop_vn_telecom_tower_lattice": (5.0, 5.0),
    # ADR-0008 Rev 6.3 Stage-14 GLB footprints (exact binary accessor W x D)
    "kit_vn_shophouse_row_3u_a": (21.0, 11.9), "kit_vn_shophouse_row_3u_b": (22.0, 11.9),
    "kit_vn_shophouse_row_4u_low": (24.0, 10.9), "prop_vn_sidewalk_clutter_pots": (3.1, 1.3),
    "prop_vn_sidewalk_awning_stall": (3.8, 2.3), "prop_vn_rooftop_tank_ac_cluster": (2.8, 1.7),
    "prop_vn_yard_guard_booth_cones": (4.6, 2.4), "foliage_vn_river_reeds_clump": (5.2, 2.7),
    "foliage_vn_water_hyacinth_patch": (3.7, 2.7), "kit_vn_midrise_cluster_6f": (31.5, 21.1),
    "kit_vn_skyline_cluster_15f": (39.6, 23.6), "kit_vn_kcn_vertical_silhouette": (35.9, 18.6),
}
# Exact GLB-measured flat concrete roof slabs (local_x, roof_y, local_z) for rooftop tank/AC clusters
REV63_ROOFTOP_SLABS: dict[str, tuple[float, float, float]] = {
    "kit_vn_shophouse_row_3u_a": (0.1, 13.40, -0.9), "kit_vn_shophouse_row_3u_b": (7.3, 13.40, -0.9),
    "kit_vn_shophouse_row_4u_low": (3.0, 6.90, -1.0), "kit_vn_townhouse_a": (0.0, 10.53, -0.2),
    "kit_vn_townhouse_b": (0.0, 13.62, -0.3), "kit_vn_bienhoa_shophouse_4f_cream": (0.0, 14.76, -0.2),
    "kit_vn_bienhoa_terrace_3f_balcony": (-3.0, 10.22, -0.6), "kit_vn_bienhoa_commercial_2f_corner": (-0.5, 8.15, -0.4),
    "kit_vn_corner_house_concrete": (-1.1, 7.10, -1.1), "kit_toe3_bon_nuoc_shophouse_3f": (0.0, 10.84, -0.1),
    "kit_vn_tanvan_shophouse_3f_glass": (0.0, 11.20, -0.5), "kit_vn_tanvan_townhouse_2f_balcony": (0.0, 7.84, -0.3),
    "kit_vn_corner_cafe": (0.0, 7.30, 0.0), "kit_vn_house_3f_shutter": (0.0, 11.40, -0.5),
}
_GROVE_ASSETS: frozenset[str] = frozenset({"forest_vn_hill_grove", "forest_vn_bamboo_grove", "kit_vn_riverbank_treeline_grove"})
_BELT23_POOLS: dict[str, tuple[tuple[str, ...], tuple[str, ...]]] = {
    "urban": (("kit_vn_belt2_neighborhood_block", "forest_vn_hill_grove", "forest_vn_bamboo_grove"),
              ("kit_vn_belt3_cluster_urban", "forest_vn_hill_grove", "forest_vn_bamboo_grove")),
    "kcn": (("kit_vn_belt2_neighborhood_block", "kit_vn_belt3_kcn_industrial_cluster", "forest_vn_hill_grove"),
            ("kit_vn_belt3_kcn_industrial_cluster", "kit_vn_belt3_cluster_urban", "forest_vn_hill_grove")),
    "mixed": (("kit_vn_belt2_neighborhood_block", "forest_vn_hill_grove", "forest_vn_bamboo_grove"),
              ("kit_vn_belt3_cluster_urban", "kit_vn_belt3_kcn_industrial_cluster", "forest_vn_hill_grove", "forest_vn_bamboo_grove")),
    "river": (("kit_vn_riverbank_treeline_grove", "forest_vn_bamboo_grove", "forest_vn_hill_grove"),
              ("kit_vn_riverbank_treeline_grove", "forest_vn_hill_grove", "forest_vn_bamboo_grove")),
}


def _extract_footprint_list(footprints: Any) -> list[dict[str, Any]]:
    if isinstance(footprints, dict):
        bf = footprints.get("building_footprints")
        raw = (bf.get("buildings") if isinstance(bf, dict) else footprints.get("buildings")) or []
        return [dict(item) for item in raw if isinstance(item, dict)]
    return [dict(item) for item in footprints if isinstance(item, dict)]


def _is_excluded(s_m: float, lat_m: float, wx: float, wz: float, exclusions: Sequence[Any] | None) -> bool:
    for rule in exclusions or ():
        if callable(rule):
            if bool(rule(s_m, lat_m, wx, wz)):
                return True
        elif isinstance(rule, (tuple, list)) and len(rule) >= 4:
            if float(rule[0]) <= s_m <= float(rule[1]) and float(rule[2]) <= lat_m <= float(rule[3]):
                return True
    return False


def _resolve_tier_pool(pools_by_tier: dict[str, Sequence[str]], area_m2: float, category: str, belt: int) -> Sequence[str]:
    if belt == 3 and pools_by_tier.get("belt3"):
        return pools_by_tier["belt3"]
    large = pools_by_tier.get("large") or pools_by_tier.get("ind_large") or ()
    medium = pools_by_tier.get("medium") or pools_by_tier.get("med") or pools_by_tier.get("ind_med") or ()
    small = pools_by_tier.get("small") or pools_by_tier.get("small_res") or pools_by_tier.get("small_kit") or ()
    if area_m2 >= 400.0 or (category == "industrial" and area_m2 >= 180.0):
        return large or medium or small
    if area_m2 >= 150.0 or category == "commercial":
        return medium or large or small
    return small or medium or large


def place_real_footprints(
    corridor: CorridorFrame, footprints: Any, road_idx: RoadClearanceIndex,
    placed_obbs: list[list[tuple[float, float]]], asset_footprints: dict[str, tuple[float, float]],
    pools_by_tier: dict[str, Sequence[str]], rng: random.Random, s_range: tuple[float, float],
    lat_range: tuple[float, float] = (22.0, 138.0), exclusions: Sequence[Any] | None = None,
    min_road_gap: float = 3.2, pad_bldg: float = 1.4, diversity_tracker: FacadeDiversityTracker | None = None,
    geo_mapper: Callable[[float, float], tuple[float, float]] | None = None, d_yaw: float = 0.0,
    belt1_max_lat: float = 42.0, belt2_max_lat: float = 95.0,
    dem_y_fn: Callable[[float, float], float] | None = None,
) -> list[dict[str, Any]]:
    """Place Overture/OSM footprints across Belts 1/2/3 with OBB clearance & facade diversity."""
    fp_items = sorted(_extract_footprint_list(footprints), key=lambda b: -float(b.get("area_m2", 0.0)))
    tracker = diversity_tracker if diversity_tracker is not None else FacadeDiversityTracker()
    y_sample = dem_y_fn if dem_y_fn is not None else corridor.sample_dem_y
    mapper = geo_mapper or (corridor.map_geo_xz if corridor.has_geo_transform else (lambda gx, gz: (gx, gz)))
    s_lo, s_hi, lat_lo, lat_hi = float(s_range[0]), float(s_range[1]), float(lat_range[0]), float(lat_range[1])
    placed: list[dict[str, Any]] = []
    for idx, fp in enumerate(fp_items):
        wx, wz = mapper(float(fp["cx"]), float(fp["cz"]))
        s_m, lat_m = corridor.to_slat(wx, wz)
        abs_lat = abs(lat_m)
        if s_m < s_lo or s_m > s_hi or abs_lat < lat_lo or abs_lat > lat_hi or _is_excluded(s_m, lat_m, wx, wz, exclusions):
            continue
        area, cat = float(fp.get("area_m2", 90.0)), str(fp.get("category", "industrial")).strip().lower()
        belt, side = (1 if abs_lat < belt1_max_lat else (2 if abs_lat < belt2_max_lat else 3)), (1 if lat_m >= 0.0 else -1)
        yaw_b = wrap_pi(float(fp.get("yaw_rad", corridor.yaw_at(s_m))) + float(d_yaw))
        tint = [round(rng.uniform(0.86, 1.07), 2) for _ in range(3)]
        pool = _resolve_tier_pool(pools_by_tier, area, cat, belt)
        if not pool:
            continue
        asset = tracker.pick_diverse_asset(side, pool, idx, tint, record=False)
        bw, bd = asset_footprints.get(asset, (16.0, 12.0))
        sc_val = clamp(math.sqrt(max(area, 45.0) / max(bw * bd, 55.0)), 0.78, 1.16)
        sc_y, w_eff, d_eff = clamp(sc_val, 0.85, 1.14), bw * sc_val, bd * sc_val
        if not road_idx.obb_clear(wx, wz, w_eff, d_eff, yaw_b, min_gap_m=min_road_gap):
            continue
        obb = obb_corners_xz(wx, wz, w_eff, d_eff, yaw_b)
        if any(obb_overlap_sat(obb, prev, pad=pad_bldg) for prev in placed_obbs):
            continue
        g_vals = [float(y_sample(px, pz)) for px, pz in [(wx, wz)] + obb]
        is_no_plinth = (belt == 3) or ("highrise" in asset) or ("belt3" in asset) or asset.startswith("kit_toe3_")
        y_seat = (min(g_vals) - 0.04) if is_no_plinth else (max(g_vals) - 0.05)
        placed_obbs.append(obb)
        tracker.record(side, asset, tint)
        placed.append({
            "asset": asset, "asset_type": asset, "pos": [r2(wx), r2(y_seat), r2(wz)],
            "yaw_rad": round(yaw_b, 4), "s_m": r2(s_m), "lateral_m": r2(lat_m),
            "belt": belt, "use_detail_normal": True, "scale": [r2(sc_val), r2(sc_y), r2(sc_val)], "tint_rgb": tint,
        })
    return placed


def _foliage_footprint(asset: str, sc: float) -> tuple[float, float, float]:
    w, d, gap, scaled = _FOLIAGE_FOOTPRINT_SPECS.get(asset, (2.4, 2.4, 0.75, True))
    return (w * sc, d * sc, gap) if scaled else (w, d, gap)


def _sample_foliage_tilt(asset: str, rng: random.Random, tilt_deg_range: tuple[float, float]) -> tuple[float, float]:
    lo, hi = max(0.0, float(tilt_deg_range[0])), max(max(0.0, float(tilt_deg_range[0])), float(tilt_deg_range[1]))
    if asset in _UPRIGHT_FOLIAGE_ASSETS:
        t_lo, t_hi = min(0.4, lo), min(1.4, hi)
        return round(rng.uniform(t_lo, t_hi) * rng.choice((-1.0, 1.0)), 2), round(rng.uniform(t_lo * 0.8, t_hi) * rng.choice((-1.0, 1.0)), 2)
    if asset.startswith("shrub_") or asset in _GROVE_ASSETS:
        cap = min(0.8 if asset in _GROVE_ASSETS else 1.2, hi)
        return round(rng.uniform(-cap, cap), 2), round(rng.uniform(-cap, cap), 2)
    tx, tz = rng.uniform(lo, hi) * rng.choice((-1.0, 1.0)), rng.uniform(lo * 0.6, hi) * rng.choice((-1.0, 1.0))
    if rng.random() < 0.45:
        tx, tz = tz, tx
    return round(tx, 2), round(tz, 2)


def place_organic_foliage(
    corridor: CorridorFrame, candidates: Sequence[Any], road_idx: RoadClearanceIndex,
    bldg_obbs: Sequence[Sequence[tuple[float, float]]], rng: random.Random,
    existing_pts: list[tuple[float, float, float]] | None = None, min_road: float = 2.4,
    min_tree_gap: float = 5.0, scale_range: tuple[float, float] = (0.85, 1.18),
    tilt_deg_range: tuple[float, float] = (1.0, 4.0), dem_y_fn: Callable[[float, float], float] | None = None,
) -> list[dict[str, Any]]:
    """Place 3-tier organic foliage with strict scale, tilt, tint, sidewalk & OBB clearance."""
    placed_pts = existing_pts if existing_pts is not None else []
    y_sample = dem_y_fn if dem_y_fn is not None else corridor.sample_dem_y
    out: list[dict[str, Any]] = []
    for cand in candidates:
        if isinstance(cand, dict):
            asset = str(cand["asset"])
            x, z = (float(cand["x"]), float(cand["z"])) if ("x" in cand and "z" in cand) else corridor.xz(float(cand["s_m"]), float(cand.get("lat_m", 0.0)))
            c_min_road, c_min_gap = float(cand.get("min_road", min_road)), float(cand.get("min_tree_gap", min_tree_gap))
            c_scale_rng = tuple(cand.get("scale_range", scale_range))
            yaw_ovr, tint_ovr = cand.get("yaw_override", cand.get("yaw_rad")), cand.get("tint_rgb")
        else:
            asset, x, z = str(cand[0]), float(cand[1]), float(cand[2])
            c_min_road, c_min_gap, c_scale_rng = float(min_road), float(min_tree_gap), scale_range
            yaw_ovr, tint_ovr = (cand[3] if len(cand) >= 4 else None), None
        if road_idx.min_clearance(x, z) < c_min_road or any(math.hypot(x - px, z - pz) < max(c_min_gap, pr) for px, pz, pr in placed_pts):
            continue
        sc_lo = clamp(float(c_scale_rng[0]), 0.85, 1.18)
        sc = round(rng.uniform(sc_lo, clamp(float(c_scale_rng[1]), sc_lo, 1.18)), 2)
        sc_y = round(clamp(sc * rng.uniform(0.94, 1.07), 0.85, 1.24), 2)
        yaw_val = round(wrap_pi(float(yaw_ovr) + rng.uniform(-0.06, 0.06)), 3) if yaw_ovr is not None else round(rng.uniform(-math.pi, math.pi), 3)
        fw, fd, sw_gap = _foliage_footprint(asset, sc)
        if not road_idx.obb_sidewalk_clear(x, z, fw, fd, yaw_val, min_gap_m=sw_gap):
            continue
        t_obb = obb_corners_xz(x, z, max(2.0, fw * 0.85), max(2.0, fd * 0.85), yaw_val)
        if any(obb_overlap_sat(t_obb, bobb, pad=0.70) for bobb in bldg_obbs):
            continue
        s_m, lat_m = corridor.to_slat(x, z)
        if tint_ovr is not None and len(tint_ovr) >= 3:
            tint = [round(clamp(float(tint_ovr[i]), 0.72, 1.18), 2) for i in range(3)]
        else:
            pal = rng.choice(FOLIAGE_PALETTES)
            tint = [round(clamp(rng.uniform(*pal[i]), 0.72, 1.18), 2) for i in range(3)]
        tilt_x, tilt_z = _sample_foliage_tilt(asset, rng, tilt_deg_range)
        out.append({
            "asset": asset, "asset_type": asset, "pos": [r2(x), r2(float(y_sample(x, z))), r2(z)],
            "yaw_rad": yaw_val, "tilt_x_deg": tilt_x, "tilt_z_deg": tilt_z,
            "scale": [sc, sc_y, sc], "tint_rgb": tint, "s_m": r2(s_m), "lateral_m": r2(lat_m),
        })
        placed_pts.append((x, z, c_min_gap * 0.85))
    return out


def make_qcvn_traffic_light(
    pos_xyz: Sequence[float], approach_fwd_xz: Sequence[float], s_m: float, junction_s_m: float,
    stop_line_s_m: float, approach_dir: str, lane_group: str, lat_m: float,
    phase_offset_s: float = 0.0, cross_approach: str | None = None,
) -> dict[str, Any]:
    """Emit a QCVN 41:2019 cantilever countdown traffic light strictly BEFORE stop line."""
    adir = str(approach_dir).strip().lower()
    if adir not in ("nb", "sb"):
        raise ValueError(f"approach_dir must be 'nb' or 'sb', got {approach_dir!r}.")
    s_val, j_val, st_val = float(s_m), float(junction_s_m), float(stop_line_s_m)
    if (adir == "nb" and not (s_val <= st_val + 1e-6 and s_val < j_val and st_val < j_val)) or (
        adir == "sb" and not (s_val >= st_val - 1e-6 and s_val > j_val and st_val > j_val)
    ):
        raise ValueError(f"{adir.upper()} traffic light '{lane_group}' must sit BEFORE stop line & junction: s_m={s_val}, stop={st_val}, jct={j_val}.")
    fx_raw, fz_raw = float(approach_fwd_xz[0]), float(approach_fwd_xz[1])
    flen = math.hypot(fx_raw, fz_raw)
    if flen < 1e-6:
        raise ValueError(f"approach_fwd_xz for '{lane_group}' must be non-zero.")
    ufx, ufz = fx_raw / flen, fz_raw / flen
    yaw = round(wrap_pi(math.atan2(-ufx, -ufz)), 4)
    rx, rz = -ufz, ufx
    arm_dot = (-math.cos(yaw)) * (-rx) + math.sin(yaw) * (-rz)
    led_dot = math.sin(yaw) * (-ufx) + math.cos(yaw) * (-ufz)
    if arm_dot < 0.999 or led_dot < 0.999:
        raise AssertionError(f"Traffic light '{lane_group}' yaw check failed: arm={arm_dot:.5f}, led={led_dot:.5f}.")
    return {
        "asset": "prop_vn_traffic_light", "asset_type": "prop_vn_traffic_light", "prop_type": "prop_vn_traffic_light",
        "pos": [r2(pos_xyz[0]), r2(pos_xyz[1]), r2(pos_xyz[2])], "yaw_rad": yaw, "yaw_deg": r2(math.degrees(yaw)),
        "s_m": r2(s_val), "lateral_m": r2(lat_m), "lat_m": r2(lat_m), "junction_s_m": r2(j_val),
        "stop_line_s_m": r2(st_val), "approach_dir": adir, "cross_approach": str(cross_approach if cross_approach is not None else adir),
        "lane_group": str(lane_group), "phase_offset_s": r2(phase_offset_s), "expect_fwd": [round(ufx, 5), round(ufz, 5)],
    }


def verify_qcvn_traffic_lights(
    props: Sequence[dict[str, Any]], road_idx: RoadClearanceIndex | None = None, min_clearance_m: float = 0.30,
) -> list[str]:
    """Audit all QCVN traffic light props for orientation dots, BEFORE order & carriageway gap."""
    errors: list[str] = []
    for idx, prop in enumerate(props):
        if not isinstance(prop, dict) or "traffic_light" not in str(prop.get("asset_type") or prop.get("asset") or prop.get("prop_type") or ""):
            continue
        tag = str(prop.get("lane_group") or f"traffic_light[{idx}]")
        adir = str(prop.get("approach_dir") or "").strip().lower()
        s_val, j_val, st_val = prop.get("s_m"), prop.get("junction_s_m"), prop.get("stop_line_s_m")
        if adir not in ("nb", "sb") or s_val is None or j_val is None:
            errors.append(f"{tag}: missing BEFORE-intersection metadata (approach_dir/s_m/junction_s_m).")
        else:
            sf, jf = float(s_val), float(j_val)
            if adir == "nb":
                if sf >= jf:
                    errors.append(f"{tag}: NB traffic light AFTER junction (s_m={sf} >= junction_s_m={jf}).")
                if st_val is not None and (sf > float(st_val) + 0.05 or float(st_val) >= jf):
                    errors.append(f"{tag}: NB stop_line order violation (s={sf}, stop={st_val}, jct={jf}).")
            else:
                if sf <= jf:
                    errors.append(f"{tag}: SB traffic light AFTER junction (s_m={sf} <= junction_s_m={jf}).")
                if st_val is not None and (sf < float(st_val) - 0.05 or float(st_val) <= jf):
                    errors.append(f"{tag}: SB stop_line order violation (s={sf}, stop={st_val}, jct={jf}).")
        expect_fwd = prop.get("expect_fwd")
        if isinstance(expect_fwd, (list, tuple)) and len(expect_fwd) >= 2 and "yaw_rad" in prop:
            fl = math.hypot(float(expect_fwd[0]), float(expect_fwd[1]))
            if fl < 1e-6:
                errors.append(f"{tag}: zero expect_fwd vector.")
            else:
                ufx, ufz, yw = float(expect_fwd[0]) / fl, float(expect_fwd[1]) / fl, float(prop["yaw_rad"])
                rx, rz = -ufz, ufx
                arm_dot, led_dot = (-math.cos(yw)) * (-rx) + math.sin(yw) * (-rz), math.sin(yw) * (-ufx) + math.cos(yw) * (-ufz)
                if arm_dot < 0.999:
                    errors.append(f"{tag}: arm_dot={arm_dot:.5f} < 0.999.")
                if led_dot < 0.999:
                    errors.append(f"{tag}: led_dot={led_dot:.5f} < 0.999.")
        if road_idx is not None:
            pos = prop.get("pos")
            if isinstance(pos, (list, tuple)) and len(pos) >= 3:
                ec = road_idx.min_clearance(float(pos[0]), float(pos[2]))
                if ec < float(min_clearance_m):
                    errors.append(f"{tag}: clips carriageway (clearance={ec:.3f}m < {min_clearance_m:.2f}m).")
    return errors


def make_verge_clutter_config(
    density_scale: float = 0.90, vis_range_m: float = 96.0, max_instances: int = 1650, types: Sequence[str] | None = None,
) -> dict[str, Any]:
    """Emit a validated ADR-0008 Rev 6.1 roadside verge_clutter configuration dict."""
    resolved_types = [str(t).strip() for t in (types if types is not None else DEFAULT_VERGE_TYPES) if str(t).strip()]
    if len(resolved_types) < 2:
        raise ValueError("verge_clutter requires at least 2 foliage tuft types.")
    return {
        "enabled": True, "density_scale": r2(clamp(float(density_scale), 0.15, 3.0)),
        "vis_range_m": r2(clamp(float(vis_range_m), 40.0, 220.0)),
        "max_instances": max(0, min(2500, int(max_instances))), "types": resolved_types,
    }


def _parse_river_polys(river_polygons: Sequence[Any] | None) -> list[list[tuple[float, float]]]:
    polys: list[list[tuple[float, float]]] = []
    for rp in river_polygons or ():
        raw = rp.get("points_xz", rp.get("polygon_xz", rp.get("xz", ()))) if isinstance(rp, dict) else rp
        pts = [(float(p[0]), float(p[-1])) for p in raw if isinstance(p, (list, tuple)) and len(p) >= 2]
        if len(pts) >= 3:
            polys.append(pts)
    return polys


def _clear_rivers(cx: float, cz: float, pts: Sequence[tuple[float, float]], rpolys: Sequence[Sequence[tuple[float, float]]]) -> bool:
    if not rpolys:
        return True
    for px, pz in ((cx, cz), *pts):
        if any(point_in_polygon_xz(px, pz, rp) for rp in rpolys):
            return False
    return True


def _gap_stations(occ_s: Sequence[float], s_lo: float, s_hi: float, max_gap: float, stagger: float) -> list[float]:
    occ = sorted(sv for sv in occ_s if s_lo <= sv <= s_hi)
    anchors = [s_lo, *occ, s_hi]
    out: list[float] = []
    for i in range(len(anchors) - 1):
        sa, sb = anchors[i], anchors[i + 1]
        span = sb - sa
        if span <= max_gap:
            continue
        both_occ = (sa > s_lo) and (sb < s_hi)
        n_slots = max(1, int(math.ceil(span / max_gap)) - (1 if both_occ else 0))
        step = span / float(n_slots + 1)
        for k in range(1, n_slots + 1):
            st = sa + step * k + stagger
            if s_lo + 4.0 <= st <= s_hi - 4.0:
                out.append(st)
    return out


def _try_place_rev62_item(
    corridor: CorridorFrame, road_idx: RoadClearanceIndex, placed_obbs: list[list[tuple[float, float]]],
    rpolys: Sequence[Sequence[tuple[float, float]]], exclusions: Sequence[Any] | None,
    y_sample: Callable[[float, float], float], rng: random.Random, asset: str, s_try: float, lat_try: float,
    belt: int, fp_map: dict[str, tuple[float, float]], min_road_gap: float, pad_bldg: float,
    is_fol: bool, scale_rng: tuple[float, float], align_corridor: bool, yaw_override: float | None = None,
) -> dict[str, Any] | None:
    wx, wz = corridor.xz(s_try, lat_try)
    if _is_excluded(s_try, lat_try, wx, wz, exclusions):
        return None
    sc = round(rng.uniform(scale_rng[0], scale_rng[1]), 2)
    sc_y = round(clamp(sc * rng.uniform(0.94, 1.08), 0.85, 1.18), 2)
    bw, bd = fp_map.get(asset, _FOLIAGE_FOOTPRINT_SPECS.get(asset, (16.0, 12.0, 1.0, True))[:2])
    w_eff, d_eff = bw * sc, bd * sc
    if yaw_override is not None:
        yaw_v = round(wrap_pi(yaw_override), 4)
    elif align_corridor:
        yaw_v = round(wrap_pi(corridor.yaw_at(s_try) + rng.choice((0.0, math.pi)) + rng.uniform(-0.14, 0.14)), 4)
    else:
        yaw_v = round(rng.uniform(-math.pi, math.pi), 3)
    if not road_idx.obb_clear(wx, wz, w_eff, d_eff, yaw_v, min_gap_m=min_road_gap):
        return None
    if not road_idx.obb_sidewalk_clear(wx, wz, w_eff, d_eff, yaw_v, min_gap_m=1.2):
        return None
    obb = obb_corners_xz(wx, wz, w_eff, d_eff, yaw_v)
    if not _clear_rivers(wx, wz, obb, rpolys) or any(obb_overlap_sat(obb, prev, pad=pad_bldg) for prev in placed_obbs):
        return None
    y_seat = min(float(y_sample(px, pz)) for px, pz in [(wx, wz)] + obb) - 0.08
    placed_obbs.append(obb)
    if is_fol:
        pal = rng.choice(FOLIAGE_PALETTES)
        tint = [round(clamp(rng.uniform(*pal[i]), 0.72, 1.18), 2) for i in range(3)]
        tx, tz = _sample_foliage_tilt(asset, rng, (0.5, 2.2))
        return {
            "asset": asset, "asset_type": asset, "pos": [r2(wx), r2(y_seat), r2(wz)],
            "yaw_rad": yaw_v, "tilt_x_deg": tx, "tilt_z_deg": tz,
            "scale": [sc, sc_y, sc], "tint_rgb": tint, "s_m": r2(s_try), "lateral_m": r2(lat_try), "belt": belt,
        }
    return {
        "asset": asset, "asset_type": asset, "pos": [r2(wx), r2(y_seat), r2(wz)],
        "yaw_rad": yaw_v, "s_m": r2(s_try), "lateral_m": r2(lat_try), "belt": belt,
        "use_detail_normal": True, "scale": [sc, sc_y, sc],
        "tint_rgb": [round(rng.uniform(0.86, 1.08), 2) for _ in range(3)],
    }


def fill_belt23_sightlines(
    corridor: CorridorFrame, road_idx: RoadClearanceIndex, placed_obbs: list[list[tuple[float, float]]],
    rng: random.Random, s_range: tuple[float, float], zone_mode: str = "urban", sides: Sequence[int] = (-1, 1),
    max_gap_m: float = 42.0, belt2_lat_range: tuple[float, float] = (46.0, 88.0),
    belt3_lat_range: tuple[float, float] = (102.0, 156.0), belt2_pool: Sequence[str] | None = None,
    belt3_pool: Sequence[str] | None = None, river_polygons: Sequence[Any] | None = None,
    exclusions: Sequence[Any] | None = None, asset_footprints: dict[str, tuple[float, float]] | None = None,
    min_road_gap: float = 4.0, pad_bldg: float = 1.6, dem_y_fn: Callable[[float, float], float] | None = None,
) -> dict[str, list[dict[str, Any]]]:
    """Place staggered Belt 2 (40-95 m) & Belt 3 (95-165 m) sightline blockers across corridor gaps."""
    s_lo, s_hi = float(s_range[0]), float(s_range[1])
    y_sample = dem_y_fn if dem_y_fn is not None else corridor.sample_dem_y
    rpolys = _parse_river_polys(river_polygons)
    fp_map = {**BELT23_FOOTPRINTS, **(asset_footprints or {})}
    def_b2, def_b3 = _BELT23_POOLS.get(str(zone_mode).strip().lower(), _BELT23_POOLS["urban"])
    b2_p, b3_p = tuple(belt2_pool or def_b2), tuple(belt3_pool or def_b3)
    occ_pts = [corridor.to_slat(sum(p[0] for p in o) / len(o), sum(p[1] for p in o) / len(o)) for o in placed_obbs if o]
    bldgs, fol = [], []
    specs = ((2, belt2_lat_range, b2_p, 0.0), (3, belt3_lat_range, b3_p, min(16.0, max_gap_m * 0.38)))
    for belt, lat_rng, pool, stagger in specs:
        if not pool:
            continue
        for side in sides:
            occ_s = [sv for sv, lv in occ_pts if (lv * side) >= 0.0 and (lat_rng[0] - 12.0) <= abs(lv) <= (lat_rng[1] + 12.0)]
            for idx, s_base in enumerate(_gap_stations(occ_s, s_lo, s_hi, float(max_gap_m), stagger)):
                asset = str(pool[(idx + (1 if side < 0 else 0) + belt) % len(pool)])
                is_fol = asset in _GROVE_ASSETS or asset.startswith(("forest_", "shrub_")) or "treeline" in asset
                for attempt in range(4):
                    ds = 0.0 if attempt == 0 else rng.uniform(-10.0, 10.0)
                    frac = clamp(0.18 + 0.24 * attempt + rng.uniform(-0.10, 0.10), 0.05, 0.95)
                    s_try = clamp(s_base + ds, s_lo + 2.0, s_hi - 2.0)
                    lat_try = float(side) * (lat_rng[0] + (lat_rng[1] - lat_rng[0]) * frac)
                    item = _try_place_rev62_item(
                        corridor, road_idx, placed_obbs, rpolys, exclusions, y_sample, rng, asset,
                        s_try, lat_try, belt, fp_map, min_road_gap, pad_bldg, is_fol, (0.90, 1.15), not is_fol,
                    )
                    if item is not None:
                        (fol if is_fol else bldgs).append(item)
                        occ_pts.append((s_try, lat_try))
                        break
    return {"buildings": bldgs, "foliage": fol}


def build_open_lot_horizon_breakers(
    corridor: CorridorFrame, road_idx: RoadClearanceIndex, placed_obbs: list[list[tuple[float, float]]],
    rng: random.Random, s_range: tuple[float, float], sides: Sequence[int] = (-1, 1),
    river_polygons: Sequence[Any] | None = None, exclusions: Sequence[Any] | None = None,
    grove_spacing_m: float = 28.0,
    grove_pool: Sequence[str] = ("forest_vn_bamboo_grove", "forest_vn_hill_grove", "kit_vn_riverbank_treeline_grove"),
    landuse_kinds: Sequence[str] = ("laterite_dirt", "dry_meadow", "gravel_yard"),
    landuse_spacing_m: float = 70.0, fg_prop_spacing_m: float = 48.0, include_pylons: bool = True,
    dem_y_fn: Callable[[float, float], float] | None = None,
    asset_footprints: dict[str, tuple[float, float]] | None = None,
) -> dict[str, list[dict[str, Any]]]:
    """Generate Rev 6.2 open-lot horizon breakers: 2-layer groves, micro-landuse & 25-85 m grounding props."""
    s_lo, s_hi = float(s_range[0]), float(s_range[1])
    y_sample = dem_y_fn if dem_y_fn is not None else corridor.sample_dem_y
    rpolys = _parse_river_polys(river_polygons)
    fp_map = {**BELT23_FOOTPRINTS, **(asset_footprints or {})}
    bldgs, fol, props, lu_zones = [], [], [], []
    # (a) 2-layer staggered 3D forest/bamboo horizon-breaker belts at 95-170 m
    g_step = max(16.0, float(grove_spacing_m))
    for layer_idx, (lat_lo, lat_hi, stag) in enumerate(((95.0, 128.0, 0.0), (132.0, 170.0, g_step * 0.5))):
        for side in sides:
            s_cur, k = s_lo + 8.0 + stag, 0
            while s_cur <= s_hi - 8.0:
                asset = str(grove_pool[(k + layer_idx + (1 if side < 0 else 0)) % len(grove_pool)])
                for att in range(3):
                    s_try = clamp(s_cur + rng.uniform(-5.0, 5.0), s_lo + 2.0, s_hi - 2.0)
                    lat_try = float(side) * rng.uniform(lat_lo, lat_hi)
                    item = _try_place_rev62_item(
                        corridor, road_idx, placed_obbs, rpolys, exclusions, y_sample, rng, asset,
                        s_try, lat_try, 3, fp_map, 4.0, 1.4, True, (0.90, 1.18), False,
                    )
                    if item is not None:
                        fol.append(item)
                        break
                s_cur += g_step; k += 1
    # (b) Micro-landuse patches (laterite_dirt, dry_meadow, gravel_yard — +0 DC)
    lu_step = max(32.0, float(landuse_spacing_m))
    if landuse_kinds:
        for side in sides:
            s_cur, k = s_lo + lu_step * 0.45, 0
            while s_cur <= s_hi - 16.0:
                kind = str(landuse_kinds[(k + (1 if side < 0 else 0)) % len(landuse_kinds)])
                lat_c = float(side) * rng.uniform(42.0, 96.0)
                cx, cz = corridor.xz(s_cur, lat_c)
                if not _is_excluded(s_cur, lat_c, cx, cz, exclusions) and road_idx.min_clearance(cx, cz) >= 6.0:
                    rs, rl = rng.uniform(16.0, 26.0), rng.uniform(12.0, 20.0)
                    poly = [
                        corridor.xz(s_cur + rs * math.cos(a) * rng.uniform(0.82, 1.12), lat_c + rl * math.sin(a) * rng.uniform(0.82, 1.12))
                        for a in (i * (2.0 * math.pi / 6.0) for i in range(6))
                    ]
                    if _clear_rivers(cx, cz, poly, rpolys) and all(road_idx.min_clearance(px, pz) >= 2.5 for px, pz in poly):
                        lu_zones.append({
                            "id": f"open_lu_{'r' if side > 0 else 'l'}_{k}", "kind": kind, "group": kind,
                            "name": f"Open Lot {kind.replace('_', ' ').title()}",
                            "polygon_xz": [[r2(px), r2(pz)] for px, pz in poly],
                        })
                s_cur += lu_step; k += 1
    # (c) Foreground/midground grounding props at 25-85 m (fences, wild shrubs, HV/telecom pylons)
    fg_step = max(24.0, float(fg_prop_spacing_m))
    fences_p = ("kit_vn_corrugated_lot_fence", "kit_vn_aggregate_yard_fence")
    shrubs_p = ("shrub_vn_highway_hedge", "shrub_vn_bougainvillea", "shrub_vn_toe3_verge_weed_c")
    pylons_p = ("prop_vn_hv_lattice_pylon", "prop_vn_telecom_tower_lattice")
    for side in sides:
        s_cur, k = s_lo + 16.0, 0
        while s_cur <= s_hi - 16.0:
            f_asset = fences_p[k % len(fences_p)]
            s_f = clamp(s_cur + rng.uniform(-6.0, 6.0), s_lo + 4.0, s_hi - 4.0)
            f_yaw = (corridor.yaw_at(s_f) - float(side) * (math.pi * 0.5)) if f_asset == "kit_vn_corrugated_lot_fence" else None
            f_item = _try_place_rev62_item(
                corridor, road_idx, placed_obbs, rpolys, exclusions, y_sample, rng, f_asset,
                s_f, float(side) * rng.uniform(26.0, 44.0),
                1, fp_map, 3.2, 1.2, False, (0.92, 1.12), True, yaw_override=f_yaw,
            )
            if f_item is not None:
                bldgs.append(f_item)
            sh_item = _try_place_rev62_item(
                corridor, road_idx, placed_obbs, rpolys, exclusions, y_sample, rng, shrubs_p[k % len(shrubs_p)],
                clamp(s_cur + fg_step * 0.45 + rng.uniform(-5.0, 5.0), s_lo + 4.0, s_hi - 4.0), float(side) * rng.uniform(27.0, 62.0),
                1, fp_map, 2.8, 0.9, True, (0.86, 1.16), False,
            )
            if sh_item is not None:
                fol.append(sh_item)
            if include_pylons and (k % 2 == 0):
                p_item = _try_place_rev62_item(
                    corridor, road_idx, placed_obbs, rpolys, exclusions, y_sample, rng, pylons_p[(k // 2) % len(pylons_p)],
                    clamp(s_cur + rng.uniform(-8.0, 8.0), s_lo + 6.0, s_hi - 6.0), float(side) * rng.uniform(54.0, 84.0),
                    2, fp_map, 4.0, 1.8, False, (0.94, 1.08), False,
                )
                if p_item is not None:
                    props.append(p_item)
            s_cur += fg_step; k += 1
    return {"buildings": bldgs, "foliage": fol, "props": props, "landuse_zones": lu_zones}


def _dist_to_poly_xz(px: float, pz: float, poly: Sequence[tuple[float, float]]) -> float:
    if point_in_polygon_xz(px, pz, poly):
        return 0.0
    best, n = 1e9, len(poly)
    for i in range(n):
        ax, az, bx, bz = poly[i][0], poly[i][1], poly[(i + 1) % n][0], poly[(i + 1) % n][1]
        abx, abz = bx - ax, bz - az
        l2 = abx * abx + abz * abz
        t = clamp(((px - ax) * abx + (pz - az) * abz) / l2, 0.0, 1.0) if l2 > 1e-9 else 0.0
        best = min(best, math.hypot(px - (ax + abx * t), pz - (az + abz * t)))
    return best


def _clear_interact_zones(wx: float, wz: float, zones: Sequence[dict[str, Any]] | None, min_gap: float) -> bool:
    return not any(
        isinstance(z, dict) and isinstance(z.get("pos"), (list, tuple)) and len(z["pos"]) >= 3
        and math.hypot(wx - float(z["pos"][0]), wz - float(z["pos"][2])) < min_gap
        for z in (zones or ())
    )


def _rev63_bldg_dict(asset: str, wx: float, wy: float, wz: float, yaw_v: float, s_m: float, lat_m: float, belt: int, sc: float, sc_y: float, tint: list[float]) -> dict[str, Any]:
    return {"asset": asset, "asset_type": asset, "pos": [r2(wx), r2(wy), r2(wz)], "yaw_rad": yaw_v, "s_m": r2(s_m), "lateral_m": r2(lat_m),
            "belt": belt, "use_detail_normal": True, "scale": [sc, sc_y, sc], "tint_rgb": tint}


def fill_belt1_contiguous_frontage(
    corridor: CorridorFrame, road_idx: RoadClearanceIndex, placed_obbs: list[list[tuple[float, float]]],
    rng: random.Random, s_range: tuple[float, float], sides: Sequence[int] = (-1, 1),
    lat_range: tuple[float, float] = (20.0, 38.0), step_m: float = 24.0, max_count: int = 24,
    pool: Sequence[str] = ("kit_vn_shophouse_row_3u_a", "kit_vn_shophouse_row_3u_b", "kit_vn_shophouse_row_4u_low"),
    river_polygons: Sequence[Any] | None = None, interact_zones: Sequence[dict[str, Any]] | None = None,
    exclusions: Sequence[Any] | None = None, asset_footprints: dict[str, tuple[float, float]] | None = None,
    min_road_gap: float = 3.2, min_sw_gap: float = 1.0, min_interact_gap: float = 20.0, pad_bldg: float = 1.1,
    scale_range: tuple[float, float] = (0.94, 1.06), dem_y_fn: Callable[[float, float], float] | None = None,
) -> list[dict[str, Any]]:
    """Fill Belt-1 urban frontage gaps with contiguous 20-24 m road-facing VN shophouse rows (+Z -> road)."""
    s_lo, s_hi, y_sample = float(s_range[0]), float(s_range[1]), (dem_y_fn or corridor.sample_dem_y)
    rpolys, fp_map, tracker, out = _parse_river_polys(river_polygons), {**BELT23_FOOTPRINTS, **(asset_footprints or {})}, FacadeDiversityTracker(), []
    if not pool or max_count <= 0:
        return out
    lat_lo, lat_hi, step = float(lat_range[0]), max(float(lat_range[0]), float(lat_range[1])), max(16.0, float(step_m))
    s_cur, k = s_lo + 14.0, 0
    while s_cur <= s_hi - 14.0 and len(out) < max_count:
        for side in sides:
            if len(out) >= max_count:
                break
            tint = [round(rng.uniform(0.88, 1.06), 2) for _ in range(3)]
            asset = tracker.pick_diverse_asset(side, pool, k + (1 if side > 0 else 0), tint, record=False)
            bw, bd = fp_map.get(asset, (22.0, 11.9))
            for att in range(5):
                s_try = clamp(s_cur + (0.0 if att == 0 else rng.uniform(-5.5, 5.5)), s_lo + 12.0, s_hi - 12.0)
                lat_try = float(side) * (lat_lo + (lat_hi - lat_lo) * (att / 4.0) if lat_hi > lat_lo else lat_lo)
                wx, wz = corridor.xz(s_try, lat_try)
                if _is_excluded(s_try, lat_try, wx, wz, exclusions) or not _clear_interact_zones(wx, wz, interact_zones, min_interact_gap):
                    continue
                sc = round(rng.uniform(scale_range[0], scale_range[1]), 2)
                sc_y = round(clamp(sc * rng.uniform(0.96, 1.05), 0.90, 1.12), 2)
                yaw_v = round(wrap_pi(corridor.yaw_at(s_try) - float(side) * (math.pi * 0.5) + rng.uniform(-0.025, 0.025)), 4)
                w_eff, d_eff = bw * sc, bd * sc
                if not road_idx.obb_clear(wx, wz, w_eff, d_eff, yaw_v, min_gap_m=min_road_gap) or not road_idx.obb_sidewalk_clear(wx, wz, w_eff, d_eff, yaw_v, min_gap_m=min_sw_gap):
                    continue
                obb = obb_corners_xz(wx, wz, w_eff, d_eff, yaw_v)
                if not _clear_rivers(wx, wz, obb, rpolys) or any(obb_overlap_sat(obb, prev, pad=pad_bldg) for prev in placed_obbs):
                    continue
                y_seat = max(float(y_sample(px, pz)) for px, pz in [(wx, wz), *obb]) - 0.05
                placed_obbs.append(obb); tracker.record(side, asset, tint)
                out.append(_rev63_bldg_dict(asset, wx, y_seat, wz, yaw_v, s_try, lat_try, 1, sc, sc_y, tint))
                break
        s_cur += step; k += 1
    return out


def scatter_vn_street_clutter(
    corridor: CorridorFrame, road_idx: RoadClearanceIndex, frontage_buildings: Sequence[dict[str, Any]],
    rng: random.Random, s_range: tuple[float, float] | None = None,
    interact_zones: Sequence[dict[str, Any]] | None = None, river_polygons: Sequence[Any] | None = None,
    exclusions: Sequence[Any] | None = None, placed_obbs: list[list[tuple[float, float]]] | None = None,
    yard_spots: Sequence[dict[str, Any]] | None = None, asset_footprints: dict[str, tuple[float, float]] | None = None,
    include_sidewalk: bool = True, include_rooftop: bool = True, max_sidewalk: int = 36, max_rooftop: int = 24,
    min_road_gap: float = 1.9, min_interact_gap: float = 16.0, dem_y_fn: Callable[[float, float], float] | None = None,
) -> list[dict[str, Any]]:
    """Scatter VN sidewalk pots/awnings, flat-rooftop tank/AC clusters & yard guard-booth/forecourt props."""
    y_sample = dem_y_fn or corridor.sample_dem_y
    rpolys, fp_map = _parse_river_polys(river_polygons), {**BELT23_FOOTPRINTS, **(asset_footprints or {})}
    obbs = placed_obbs if placed_obbs is not None else []
    s_lo, s_hi = (float(s_range[0]), float(s_range[1])) if s_range is not None else (-1e9, 1e9)
    out, sw_pts, sw_count, roof_count, sw_pool = [], [], 0, 0, ("prop_vn_sidewalk_clutter_pots", "prop_vn_sidewalk_awning_stall")
    cands = [b for b in frontage_buildings if isinstance(b, dict) and isinstance(b.get("pos"), (list, tuple)) and len(b["pos"]) >= 3]
    rng.shuffle(cands)
    for idx, b in enumerate(cands):
        bx, by, bz = float(b["pos"][0]), float(b["pos"][1]), float(b["pos"][2])
        s_b, lat_b = corridor.to_slat(bx, bz)
        if not (s_lo <= s_b <= s_hi) or not (14.0 <= abs(lat_b) <= 52.0): continue
        asset_b, sc_raw, yw_b = str(b.get("asset_type") or b.get("asset") or ""), b.get("scale", (1.0, 1.0, 1.0)), float(b.get("yaw_rad", 0.0))
        sx = float(sc_raw[0]) if isinstance(sc_raw, (list, tuple)) and sc_raw else (float(sc_raw) if isinstance(sc_raw, (int, float)) else 1.0)
        sy = float(sc_raw[1]) if isinstance(sc_raw, (list, tuple)) and len(sc_raw) >= 2 else sx
        sz = float(sc_raw[2]) if isinstance(sc_raw, (list, tuple)) and len(sc_raw) >= 3 else sx
        if include_rooftop and roof_count < max_rooftop and asset_b in REV63_ROOFTOP_SLABS:
            lx, roof_y, lz = REV63_ROOFTOP_SLABS[asset_b]
            lx += rng.uniform(-0.45, 0.45); lz += rng.uniform(-0.45, 0.45); c_y, s_y = math.cos(yw_b), math.sin(yw_b)
            rx, ry, rz = bx + c_y * (lx * sx) + s_y * (lz * sz), by + roof_y * sy - 0.02, bz - s_y * (lx * sx) + c_y * (lz * sz)
            if not _is_excluded(s_b, lat_b, rx, rz, exclusions):
                sc_r = round(rng.uniform(0.92, 1.08), 2); roof_count += 1
                out.append({"asset": "prop_vn_rooftop_tank_ac_cluster", "asset_type": "prop_vn_rooftop_tank_ac_cluster",
                            "pos": [r2(rx), r2(ry), r2(rz)], "yaw_rad": round(wrap_pi(yw_b + rng.choice((0.0, math.pi * 0.5, math.pi))), 4),
                            "s_m": r2(s_b), "lateral_m": r2(lat_b), "belt": 1, "scale": [sc_r, sc_r, sc_r]})
        if include_sidewalk and sw_count < max_sidewalk and abs(lat_b) <= 44.0 and any(k in asset_b for k in ("shophouse", "townhouse", "shop_", "cafe", "eatery", "corner_", "terrace")):
            side, (bw_b, bd_b) = (1 if lat_b >= 0.0 else -1), fp_map.get(asset_b, (12.0, 11.5))
            near_lat = min(corridor.to_slat(cx, cz)[1] * side for cx, cz in obb_corners_xz(bx, bz, bw_b * sx, bd_b * sz, yw_b))
            p_asset = sw_pool[idx % len(sw_pool)]
            pw, pd, sc_p = *fp_map.get(p_asset, (3.4, 1.8)), round(rng.uniform(0.92, 1.08), 2)
            s_p, lat_p = s_b + rng.uniform(-min(3.5, bw_b * 0.25), min(3.5, bw_b * 0.25)), float(side) * (near_lat - (pd * sc_p * 0.5 + 0.55))
            wx, wz = corridor.xz(s_p, lat_p)
            yw_p = round(wrap_pi(corridor.yaw_at(s_p) - float(side) * (math.pi * 0.5) + rng.uniform(-0.08, 0.08)), 4)
            if (not _is_excluded(s_p, lat_p, wx, wz, exclusions) and _clear_interact_zones(wx, wz, interact_zones, min_interact_gap)
                    and road_idx.obb_clear(wx, wz, pw * sc_p, pd * sc_p, yw_p, min_gap_m=min_road_gap)
                    and all(math.hypot(wx - px, wz - pz) >= 5.5 for px, pz in sw_pts)):
                p_obb = obb_corners_xz(wx, wz, pw * sc_p, pd * sc_p, yw_p)
                if _clear_rivers(wx, wz, p_obb, rpolys) and not any(obb_overlap_sat(p_obb, bobb, pad=0.12) for bobb in obbs):
                    sw_pts.append((wx, wz)); sw_count += 1
                    out.append({"asset": p_asset, "asset_type": p_asset, "pos": [r2(wx), r2(float(y_sample(wx, wz)) - 0.02), r2(wz)],
                                "yaw_rad": yw_p, "s_m": r2(s_p), "lateral_m": r2(lat_p), "belt": 1, "scale": [sc_p, sc_p, sc_p]})
    for sp in yard_spots or ():
        if not isinstance(sp, dict): continue
        asset = str(sp.get("asset") or "prop_vn_yard_guard_booth_cones")
        wx, wz = (float(sp["x"]), float(sp["z"])) if ("x" in sp and "z" in sp) else corridor.xz(float(sp["s_m"]), float(sp["lat_m"]))
        s_v, lat_v = corridor.to_slat(wx, wz)
        yw = float(sp["yaw_rad"]) if "yaw_rad" in sp else wrap_pi(corridor.yaw_at(s_v) - (1.0 if lat_v >= 0.0 else -1.0) * (math.pi * 0.5))
        sc, (bw, bd) = float(sp.get("scale", 1.0)), fp_map.get(asset, (4.6, 2.4))
        if (_is_excluded(s_v, lat_v, wx, wz, exclusions) or not _clear_interact_zones(wx, wz, interact_zones, float(sp.get("min_interact_gap", min_interact_gap)))
                or not road_idx.obb_clear(wx, wz, bw * sc, bd * sc, yw, min_gap_m=float(sp.get("min_road_gap", max(min_road_gap, 2.4))))): continue
        y_obb = obb_corners_xz(wx, wz, bw * sc, bd * sc, yw)
        if not _clear_rivers(wx, wz, y_obb, rpolys) or any(obb_overlap_sat(y_obb, prev, pad=0.45) for prev in obbs): continue
        obbs.append(y_obb); y_val = float(sp["y"]) if sp.get("y") is not None else float(y_sample(wx, wz))
        entry: dict[str, Any] = {"asset": asset, "asset_type": asset, "pos": [r2(wx), r2(y_val), r2(wz)],
                                 "yaw_rad": round(wrap_pi(yw), 4), "s_m": r2(s_v), "lateral_m": r2(lat_v), "belt": 1, "scale": [r2(sc), r2(sc), r2(sc)]}
        if sp.get("tint_rgb"): entry["tint_rgb"] = list(sp["tint_rgb"])
        out.append(entry)
    return out


def scatter_riverbank_reeds(
    corridor: CorridorFrame, road_idx: RoadClearanceIndex, river_polygons: Sequence[Any], rng: random.Random,
    paved_lots: Sequence[dict[str, Any]] | None = None, exclusions: Sequence[Any] | None = None,
    default_water_y: float = 1.8, max_road_dist_m: float = 240.0, reed_step_m: float = 9.0,
    hyacinth_step_m: float = 13.0, min_road_gap: float = 4.0, min_sw_gap: float = 2.5,
    max_reeds: int = 72, max_hyacinth: int = 44, dem_y_fn: Callable[[float, float], float] | None = None,
) -> list[dict[str, Any]]:
    """Scatter riverbank reeds on natural bank toes & floating water hyacinth slightly inset on water."""
    _ = dem_y_fn
    all_rpolys = _parse_river_polys(river_polygons)
    flat_polys = [
        pts for lt in (paved_lots or ()) if isinstance(lt, dict) and bool(lt.get("flat_terrace", False))
        for pts in ([[(float(p[0]), float(p[-1])) for p in (lt.get("points_xz") or lt.get("polygon_xz") or ()) if isinstance(p, (list, tuple)) and len(p) >= 2]])
        if len(pts) >= 3
    ]
    reed_cands: list[tuple[float, float, dict[str, Any]]] = []
    hya_cands: list[tuple[float, float, dict[str, Any]]] = []
    for rp in river_polygons or ():
        if not isinstance(rp, dict) or str(rp.get("bank_style", "mossy_rip_rap")).strip().lower() == "none":
            continue
        poly = [(float(p[0]), float(p[-1])) for p in rp.get("points_xz", rp.get("polygon_xz", rp.get("xz", ()))) if isinstance(p, (list, tuple)) and len(p) >= 2]
        if len(poly) < 3:
            continue
        wy, n = float(rp.get("water_y_m", default_water_y)), len(poly)
        out_sign = 1.0 if sum(poly[i][0] * poly[(i + 1) % n][1] - poly[(i + 1) % n][0] * poly[i][1] for i in range(n)) >= 0.0 else -1.0
        for ei in range(n):
            p0, p1 = poly[ei], poly[(ei + 1) % n]
            dx, dz = p1[0] - p0[0], p1[1] - p0[1]
            elen = math.hypot(dx, dz)
            if elen < 1.5:
                continue
            ux, uz = dx / elen, dz / elen
            ox, oz, mx, mz = uz * out_sign, -ux * out_sign, 0.5 * (p0[0] + p1[0]), 0.5 * (p0[1] + p1[1])
            if point_in_polygon_xz(mx + ox * 0.5, mz + oz * 0.5, poly) and not point_in_polygon_xz(mx - ox * 0.5, mz - oz * 0.5, poly):
                ox, oz = -ox, -oz
            edge_yaw = math.atan2(-ux, -uz)
            for is_hya, step_v in ((False, reed_step_m), (True, hyacinth_step_m)):
                d_cur = rng.uniform(1.5, step_v * 0.70)
                while d_cur < elen - 1.0:
                    bx, bz = p0[0] + ux * d_cur, p0[1] + uz * d_cur
                    s_b, lat_b = corridor.to_slat(bx, bz)
                    if abs(lat_b) <= max_road_dist_m and (corridor.s_start - 80.0) <= s_b <= (corridor.s_max + 80.0):
                        off = -rng.uniform(1.5, 4.0) if is_hya else rng.uniform(0.40, 1.35)
                        wx, wz, sc = bx + ox * off, bz + oz * off, round(rng.uniform(0.85, 1.18), 2)
                        yw = round(rng.uniform(-math.pi, math.pi), 3) if is_hya else round(wrap_pi(edge_yaw + rng.uniform(-0.35, 0.35)), 3)
                        in_ok = point_in_polygon_xz(wx, wz, poly) if is_hya else (not any(point_in_polygon_xz(wx, wz, rpl) for rpl in all_rpolys))
                        fw, fd, fpad = ((3.8 * sc, 2.8 * sc, 2.2) if is_hya else (5.2 * sc, 2.7 * sc, 3.2))
                        if (in_ok and not _is_excluded(s_b, lat_b, wx, wz, exclusions) and not any(_dist_to_poly_xz(wx, wz, fp) < fpad for fp in flat_polys)
                                and road_idx.obb_clear(wx, wz, fw, fd, yw, min_gap_m=min_road_gap + (1.5 if is_hya else 0.0))
                                and road_idx.obb_sidewalk_clear(wx, wz, fw, fd, yw, min_gap_m=min_sw_gap + (1.0 if is_hya else 0.0))):
                            pal = rng.choice(FOLIAGE_PALETTES)
                            asset = "foliage_vn_water_hyacinth_patch" if is_hya else "foliage_vn_river_reeds_clump"
                            item = {"asset": asset, "asset_type": asset, "yaw_rad": yw, "s_m": r2(s_b), "lateral_m": r2(lat_b), "belt": 1,
                                    "pos": [r2(wx), r2(wy - 0.02 if is_hya else wy + rng.uniform(-0.05, 0.25)), r2(wz)],
                                    "tilt_x_deg": 0.0 if is_hya else round(rng.uniform(-1.5, 1.5), 2),
                                    "tilt_z_deg": 0.0 if is_hya else round(rng.uniform(-1.5, 1.5), 2),
                                    "scale": [sc, round(clamp(sc * rng.uniform(0.92, 1.12), 0.85, 1.24), 2), sc],
                                    "tint_rgb": [round(clamp(rng.uniform(*pal[i]), 0.72, 1.18), 2) for i in range(3)]}
                            (hya_cands if is_hya else reed_cands).append((wx, wz, item))
                    d_cur += step_v * rng.uniform(0.85, 1.18)
    out: list[dict[str, Any]] = []
    for cands, cap, min_d in ((reed_cands, max_reeds, 4.2), (hya_cands, max_hyacinth, 4.0)):
        rng.shuffle(cands); kept: list[tuple[float, float]] = []
        for wx, wz, item in cands:
            if len(kept) >= cap:
                break
            if all(math.hypot(wx - px, wz - pz) >= min_d for px, pz in kept):
                kept.append((wx, wz)); out.append(item)
    return out


def fill_belt25_verticality(
    corridor: CorridorFrame, road_idx: RoadClearanceIndex, placed_obbs: list[list[tuple[float, float]]],
    rng: random.Random, s_range: tuple[float, float], zone_mode: str = "urban", sides: Sequence[int] = (-1, 1),
    step_m: float = 220.0, max_count: int = 18,
    midrise_lat_range: tuple[float, float] = (108.0, 198.0), skyline_lat_range: tuple[float, float] = (196.0, 325.0),
    kcn_lat_range: tuple[float, float] = (122.0, 248.0), river_polygons: Sequence[Any] | None = None,
    exclusions: Sequence[Any] | None = None, asset_footprints: dict[str, tuple[float, float]] | None = None,
    min_road_gap: float = 8.0, pad_bldg: float = 4.0, scale_range: tuple[float, float] = (0.90, 1.15),
    dem_y_fn: Callable[[float, float], float] | None = None,
) -> list[dict[str, Any]]:
    """Scatter Belt 2.5 / Belt 3 3D verticality silhouette clusters (108-330 m, SHADOW_OFF, belt=3)."""
    s_lo, s_hi, y_sample = float(s_range[0]), float(s_range[1]), (dem_y_fn or corridor.sample_dem_y)
    rpolys, fp_map, mode = _parse_river_polys(river_polygons), {**BELT23_FOOTPRINTS, **(asset_footprints or {})}, str(zone_mode).strip().lower()
    sched = (
        (("kit_vn_kcn_vertical_silhouette", kcn_lat_range), ("kit_vn_midrise_cluster_6f", midrise_lat_range), ("kit_vn_kcn_vertical_silhouette", kcn_lat_range)) if mode == "kcn" else
        (("kit_vn_midrise_cluster_6f", midrise_lat_range), ("kit_vn_kcn_vertical_silhouette", kcn_lat_range), ("kit_vn_skyline_cluster_15f", skyline_lat_range)) if mode == "mixed" else
        (("kit_vn_midrise_cluster_6f", midrise_lat_range), ("kit_vn_skyline_cluster_15f", skyline_lat_range))
    )
    out, step, s_cur, k = [], max(80.0, float(step_m)), float(s_range[0]) + max(80.0, float(step_m)) * 0.25, 0
    while s_cur <= s_hi - 20.0 and len(out) < max_count:
        for side in sides:
            if len(out) >= max_count:
                break
            asset, lat_rng = sched[(k + (1 if side > 0 else 0)) % len(sched)]
            bw, bd, s_base = *fp_map.get(asset, (35.0, 21.0)), s_cur + (step * 0.35 if side > 0 else 0.0)
            for _ in range(5):
                s_try = clamp(s_base + rng.uniform(-step * 0.25, step * 0.25), s_lo + 16.0, s_hi - 16.0)
                lat_try = float(side) * max(105.0, rng.uniform(lat_rng[0], lat_rng[1]))
                wx, wz = corridor.xz(s_try, lat_try)
                if _is_excluded(s_try, lat_try, wx, wz, exclusions):
                    continue
                sc = round(rng.uniform(scale_range[0], scale_range[1]), 2)
                sc_y = round(clamp(sc * rng.uniform(0.95, 1.08), 0.88, 1.20), 2)
                yaw_v = round(wrap_pi(corridor.yaw_at(s_try) - float(side) * (math.pi * 0.5) + rng.choice((0.0, math.pi)) + rng.uniform(-0.22, 0.22)), 4)
                w_eff, d_eff = bw * sc, bd * sc
                if not road_idx.obb_clear(wx, wz, w_eff, d_eff, yaw_v, min_gap_m=min_road_gap) or not road_idx.obb_sidewalk_clear(wx, wz, w_eff, d_eff, yaw_v, min_gap_m=2.5):
                    continue
                obb = obb_corners_xz(wx, wz, w_eff, d_eff, yaw_v)
                if not _clear_rivers(wx, wz, obb, rpolys) or any(obb_overlap_sat(obb, prev, pad=pad_bldg) for prev in placed_obbs):
                    continue
                y_seat = min(float(y_sample(px, pz)) for px, pz in [(wx, wz), *obb]) - 0.15
                placed_obbs.append(obb)
                out.append(_rev63_bldg_dict(asset, wx, y_seat, wz, yaw_v, s_try, lat_try, 3, sc, sc_y, [round(rng.uniform(0.86, 1.08), 2) for _ in range(3)]))
                break
        s_cur += step; k += 1
    return out
