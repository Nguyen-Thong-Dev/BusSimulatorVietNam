"""Scenery placement, organic 3-tier foliage, Belt 2-3 sightlines & open-lot horizon breakers (Rev 6.2).

Provides reusable placement helpers for Overture/OSM footprints across Belts 1/2/3,
organic tropical foliage with strict sidewalk/building OBB clearance, QCVN 41:2019
BEFORE-intersection countdown traffic lights, Rev 6.1 verge clutter configs, and Rev 6.2
Belt 2-3 sightline blocking + open-lot natural horizon-breaking helpers.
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
