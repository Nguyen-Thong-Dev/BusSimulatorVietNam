"""Scenery placement, organic 3-tier foliage, QCVN traffic lights & verge clutter (Rev 6.1).

Provides reusable placement helpers for Overture/OSM footprints across Belts 1/2/3,
organic tropical foliage with strict sidewalk/building OBB clearance, QCVN 41:2019
BEFORE-intersection countdown traffic lights, and Rev 6.1 verge clutter configs.
"""

from __future__ import annotations

import math
import random
from typing import Any, Callable, Sequence

from .clearance import FacadeDiversityTracker, RoadClearanceIndex, obb_corners_xz, obb_overlap_sat
from .geometry import CorridorFrame, clamp, r2, wrap_pi

DEFAULT_VERGE_TYPES: tuple[str, ...] = (
    "grass_vn_toe3_verge_tuft_a",
    "grass_vn_toe3_verge_tuft_b",
    "shrub_vn_toe3_verge_weed_c",
)

# Authentic Vietnamese tropical foliage tint palettes (strictly within [0.72..1.18])
FOLIAGE_PALETTES: tuple[tuple[tuple[float, float], tuple[float, float], tuple[float, float]], ...] = (
    ((0.98, 1.14), (0.98, 1.12), (0.76, 0.90)),
    ((0.82, 0.96), (0.94, 1.10), (0.78, 0.92)),
    ((0.76, 0.88), (0.84, 0.98), (0.76, 0.88)),
)

_UPRIGHT_FOLIAGE_ASSETS: frozenset[str] = frozenset({
    "tree_vn_toe3_ashoka_columnar",
    "shrub_vn_toe3_conical_topiary",
})

_FOLIAGE_FOOTPRINT_SPECS: dict[str, tuple[float, float, float, bool]] = {
    "shrub_vn_highway_hedge": (8.0, 1.9, 0.85, True),
    "shrub_vn_toe3_conical_topiary": (1.9, 1.9, 0.55, True),
    "shrub_vn_bougainvillea": (2.5, 2.5, 0.65, True),
    "tree_vn_toe3_ashoka_columnar": (2.2, 2.2, 0.55, True),
    "forest_vn_hill_grove": (16.0, 16.0, 4.0, False),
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
    corridor: CorridorFrame,
    footprints: Any,
    road_idx: RoadClearanceIndex,
    placed_obbs: list[list[tuple[float, float]]],
    asset_footprints: dict[str, tuple[float, float]],
    pools_by_tier: dict[str, Sequence[str]],
    rng: random.Random,
    s_range: tuple[float, float],
    lat_range: tuple[float, float] = (22.0, 138.0),
    exclusions: Sequence[Any] | None = None,
    min_road_gap: float = 3.2,
    pad_bldg: float = 1.4,
    diversity_tracker: FacadeDiversityTracker | None = None,
    geo_mapper: Callable[[float, float], tuple[float, float]] | None = None,
    d_yaw: float = 0.0,
    belt1_max_lat: float = 42.0,
    belt2_max_lat: float = 95.0,
    dem_y_fn: Callable[[float, float], float] | None = None,
) -> list[dict[str, Any]]:
    """Place Overture/OSM footprints across Belts 1/2/3 with OBB clearance & facade diversity."""
    fp_items = sorted(_extract_footprint_list(footprints), key=lambda b: -float(b.get("area_m2", 0.0)))
    tracker = diversity_tracker if diversity_tracker is not None else FacadeDiversityTracker()
    y_sample = dem_y_fn if dem_y_fn is not None else corridor.sample_dem_y
    mapper = geo_mapper or (corridor.map_geo_xz if corridor.has_geo_transform else (lambda gx, gz: (gx, gz)))
    s_lo, s_hi = float(s_range[0]), float(s_range[1])
    lat_lo, lat_hi = float(lat_range[0]), float(lat_range[1])
    placed: list[dict[str, Any]] = []

    for idx, fp in enumerate(fp_items):
        wx, wz = mapper(float(fp["cx"]), float(fp["cz"]))
        s_m, lat_m = corridor.to_slat(wx, wz)
        abs_lat = abs(lat_m)
        if s_m < s_lo or s_m > s_hi or abs_lat < lat_lo or abs_lat > lat_hi:
            continue
        if _is_excluded(s_m, lat_m, wx, wz, exclusions):
            continue

        area = float(fp.get("area_m2", 90.0))
        cat = str(fp.get("category", "industrial")).strip().lower()
        belt = 1 if abs_lat < belt1_max_lat else (2 if abs_lat < belt2_max_lat else 3)
        side = 1 if lat_m >= 0.0 else -1
        yaw_b = wrap_pi(float(fp.get("yaw_rad", corridor.yaw_at(s_m))) + float(d_yaw))
        tint = [round(rng.uniform(0.86, 1.07), 2) for _ in range(3)]

        pool = _resolve_tier_pool(pools_by_tier, area, cat, belt)
        if not pool:
            continue
        asset = tracker.pick_diverse_asset(side, pool, idx, tint, record=False)
        bw, bd = asset_footprints.get(asset, (16.0, 12.0))
        sc_val = clamp(math.sqrt(max(area, 45.0) / max(bw * bd, 55.0)), 0.78, 1.16)
        sc_y = clamp(sc_val, 0.85, 1.14)
        w_eff, d_eff = bw * sc_val, bd * sc_val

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
            "belt": belt, "use_detail_normal": True,
            "scale": [r2(sc_val), r2(sc_y), r2(sc_val)], "tint_rgb": tint,
        })
    return placed


def _foliage_footprint(asset: str, sc: float) -> tuple[float, float, float]:
    w, d, gap, scaled = _FOLIAGE_FOOTPRINT_SPECS.get(asset, (2.4, 2.4, 0.75, True))
    return (w * sc, d * sc, gap) if scaled else (w, d, gap)


def _sample_foliage_tilt(asset: str, rng: random.Random, tilt_deg_range: tuple[float, float]) -> tuple[float, float]:
    lo = max(0.0, float(tilt_deg_range[0]))
    hi = max(lo, float(tilt_deg_range[1]))
    if asset in _UPRIGHT_FOLIAGE_ASSETS:
        t_lo, t_hi = min(0.4, lo), min(1.4, hi)
        return round(rng.uniform(t_lo, t_hi) * rng.choice((-1.0, 1.0)), 2), round(rng.uniform(t_lo * 0.8, t_hi) * rng.choice((-1.0, 1.0)), 2)
    if asset.startswith("shrub_"):
        cap = min(1.2, hi)
        return round(rng.uniform(-cap, cap), 2), round(rng.uniform(-cap, cap), 2)
    if asset == "forest_vn_hill_grove":
        cap = min(0.8, hi)
        return round(rng.uniform(-cap, cap), 2), round(rng.uniform(-cap, cap), 2)
    tx = rng.uniform(lo, hi) * rng.choice((-1.0, 1.0))
    tz = rng.uniform(lo * 0.6, hi) * rng.choice((-1.0, 1.0))
    if rng.random() < 0.45:
        tx, tz = tz, tx
    return round(tx, 2), round(tz, 2)


def place_organic_foliage(
    corridor: CorridorFrame,
    candidates: Sequence[Any],
    road_idx: RoadClearanceIndex,
    bldg_obbs: Sequence[Sequence[tuple[float, float]]],
    rng: random.Random,
    existing_pts: list[tuple[float, float, float]] | None = None,
    min_road: float = 2.4,
    min_tree_gap: float = 5.0,
    scale_range: tuple[float, float] = (0.85, 1.18),
    tilt_deg_range: tuple[float, float] = (1.0, 4.0),
    dem_y_fn: Callable[[float, float], float] | None = None,
) -> list[dict[str, Any]]:
    """Place 3-tier organic foliage with strict scale, tilt, tint, sidewalk & OBB clearance."""
    placed_pts = existing_pts if existing_pts is not None else []
    y_sample = dem_y_fn if dem_y_fn is not None else corridor.sample_dem_y
    out: list[dict[str, Any]] = []

    for cand in candidates:
        if isinstance(cand, dict):
            asset = str(cand["asset"])
            x, z = (float(cand["x"]), float(cand["z"])) if ("x" in cand and "z" in cand) else corridor.xz(float(cand["s_m"]), float(cand.get("lat_m", 0.0)))
            c_min_road = float(cand.get("min_road", min_road))
            c_min_gap = float(cand.get("min_tree_gap", min_tree_gap))
            c_scale_rng = tuple(cand.get("scale_range", scale_range))
            yaw_ovr, tint_ovr = cand.get("yaw_override", cand.get("yaw_rad")), cand.get("tint_rgb")
        else:
            asset, x, z = str(cand[0]), float(cand[1]), float(cand[2])
            c_min_road, c_min_gap, c_scale_rng = float(min_road), float(min_tree_gap), scale_range
            yaw_ovr, tint_ovr = (cand[3] if len(cand) >= 4 else None), None

        if road_idx.min_clearance(x, z) < c_min_road:
            continue
        if any(math.hypot(x - px, z - pz) < max(c_min_gap, pr) for px, pz, pr in placed_pts):
            continue

        sc_lo = clamp(float(c_scale_rng[0]), 0.85, 1.18)
        sc_hi = clamp(float(c_scale_rng[1]), sc_lo, 1.18)
        sc = round(rng.uniform(sc_lo, sc_hi), 2)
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
    pos_xyz: Sequence[float],
    approach_fwd_xz: Sequence[float],
    s_m: float,
    junction_s_m: float,
    stop_line_s_m: float,
    approach_dir: str,
    lane_group: str,
    lat_m: float,
    phase_offset_s: float = 0.0,
    cross_approach: str | None = None,
) -> dict[str, Any]:
    """Emit a QCVN 41:2019 cantilever countdown traffic light strictly BEFORE stop line."""
    adir = str(approach_dir).strip().lower()
    if adir not in ("nb", "sb"):
        raise ValueError(f"approach_dir must be 'nb' or 'sb', got {approach_dir!r}.")

    s_val, j_val, st_val = float(s_m), float(junction_s_m), float(stop_line_s_m)
    if (adir == "nb" and not (s_val <= st_val + 1e-6 and s_val < j_val and st_val < j_val)) or (
        adir == "sb" and not (s_val >= st_val - 1e-6 and s_val > j_val and st_val > j_val)
    ):
        raise ValueError(
            f"{adir.upper()} traffic light '{lane_group}' must sit BEFORE stop line & junction: "
            f"s_m={s_val}, stop_line_s_m={st_val}, junction_s_m={j_val}."
        )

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
        "pos": [r2(pos_xyz[0]), r2(pos_xyz[1]), r2(pos_xyz[2])],
        "yaw_rad": yaw, "yaw_deg": r2(math.degrees(yaw)),
        "s_m": r2(s_val), "lateral_m": r2(lat_m), "lat_m": r2(lat_m),
        "junction_s_m": r2(j_val), "stop_line_s_m": r2(st_val),
        "approach_dir": adir, "cross_approach": str(cross_approach if cross_approach is not None else adir),
        "lane_group": str(lane_group), "phase_offset_s": r2(phase_offset_s),
        "expect_fwd": [round(ufx, 5), round(ufz, 5)],
    }


def verify_qcvn_traffic_lights(
    props: Sequence[dict[str, Any]],
    road_idx: RoadClearanceIndex | None = None,
    min_clearance_m: float = 0.30,
) -> list[str]:
    """Audit all QCVN traffic light props for orientation dots, BEFORE order & carriageway gap."""
    errors: list[str] = []
    for idx, prop in enumerate(props):
        if not isinstance(prop, dict):
            continue
        atype = str(prop.get("asset_type") or prop.get("asset") or prop.get("prop_type") or "")
        if "traffic_light" not in atype:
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
                ufx, ufz = float(expect_fwd[0]) / fl, float(expect_fwd[1]) / fl
                rx, rz, yw = -ufz, ufx, float(prop["yaw_rad"])
                arm_dot = (-math.cos(yw)) * (-rx) + math.sin(yw) * (-rz)
                led_dot = math.sin(yw) * (-ufx) + math.cos(yw) * (-ufz)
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
    density_scale: float = 0.90,
    vis_range_m: float = 96.0,
    max_instances: int = 1650,
    types: Sequence[str] | None = None,
) -> dict[str, Any]:
    """Emit a validated ADR-0008 Rev 6.1 roadside verge_clutter configuration dict."""
    resolved_types = [str(t).strip() for t in (types if types is not None else DEFAULT_VERGE_TYPES) if str(t).strip()]
    if len(resolved_types) < 2:
        raise ValueError("verge_clutter requires at least 2 foliage tuft types.")
    return {
        "enabled": True,
        "density_scale": r2(clamp(float(density_scale), 0.15, 3.0)),
        "vis_range_m": r2(clamp(float(vis_range_m), 40.0, 220.0)),
        "max_instances": max(0, min(2500, int(max_instances))),
        "types": resolved_types,
    }
