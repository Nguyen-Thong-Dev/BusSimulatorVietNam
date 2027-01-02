#!/usr/bin/env python3
"""Unit test suite for Bus Simulator Viet Nam v0.2.10 Modular Map Pipeline (ADR-0008 Rev 6.2):
- tools/map_pipeline/corridor_kit/{geometry,clearance,scenery,packaging}.py
- tools/map_pipeline/scouting_v6/archive_streetview.py
- tools/ci/run_tests.py (smart tiered impact mapper)

Pure Python stdlib self-test (0 external dependencies, 0 repo side effects).
"""

from __future__ import annotations

import hashlib
import json
import math
import os
import random
import struct
import subprocess
import sys
import tempfile
import zlib

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
MAP_PIPELINE_DIR = os.path.join(REPO_ROOT, "tools", "map_pipeline")
CI_DIR = os.path.join(REPO_ROOT, "tools", "ci")
for _p in (MAP_PIPELINE_DIR, CI_DIR):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import corridor_kit  # noqa: E402
from corridor_kit import (  # noqa: E402
    BELT23_FOOTPRINTS,
    CorridorFrame,
    FacadeDiversityTracker,
    KmSlice,
    RoadClearanceIndex,
    VerticalProfile,
    audit_sector_spatial,
    audit_text_neutrality_and_emoji,
    build_dem_heightfield,
    build_km_survey_evidence,
    build_open_lot_horizon_breakers,
    build_synced_pole_wire_run,
    compute_sha256,
    fill_belt1_contiguous_frontage,
    fill_belt23_sightlines,
    fill_belt25_verticality,
    load_catalog_aabbs_3d,
    load_sector_prefix_and_strip_frontier,
    make_natural_horizon_berm_fn,
    make_qcvn_traffic_light,
    make_verge_clutter_config,
    merge_km_slices,
    min_edge_turn_radius,
    obb_corners_xz,
    obb_overlap_sat,
    place_organic_foliage,
    place_real_footprints,
    point_in_polygon_xz,
    sample_sector_dem_y,
    scatter_riverbank_reeds,
    scatter_vn_street_clutter,
    segment_intersects_poly_xz,
    solve_sector_spatial,
    sync_route_manifests,
    validate_sector_payload,
    verify_qcvn_traffic_lights,
)
import run_tests as ci_run_tests  # noqa: E402

_PASSED = 0
_FAILED = 0


def check(name: str, cond: bool, detail: str = "") -> None:
    global _PASSED, _FAILED
    if cond:
        _PASSED += 1
        print(f"  [PASS] {name}" + (f" ({detail})" if detail else ""))
    else:
        _FAILED += 1
        print(f"  [FAIL] {name}" + (f" ({detail})" if detail else ""))


def _write_png(path: str, w: int, h: int, tag: str) -> str:
    def _chunk(ctype: bytes, data: bytes) -> bytes:
        crc = zlib.crc32(ctype + data) & 0xFFFFFFFF
        return struct.pack(">I", len(data)) + ctype + data + struct.pack(">I", crc)

    ihdr = struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)
    raw = (
        b"\x89PNG\r\n\x1a\n"
        + _chunk(b"IHDR", ihdr)
        + _chunk(b"tEXt", f"bsvn\x00{tag}".encode("ascii"))
        + _chunk(b"IEND", b"")
    )
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "wb") as f:
        f.write(raw)
    return hashlib.sha256(raw).hexdigest()


def test_geometry_module() -> None:
    print("[1/5] Testing corridor_kit.geometry ...")
    vp = VerticalProfile.from_knots([(8000.0, 16.20), (9200.0, 18.60)])
    check("VerticalProfile exact start/end", abs(vp.y_at(8000.0) - 16.20) < 1e-6 and abs(vp.y_at(9200.0) - 18.60) < 1e-6)
    check("VerticalProfile dy=0.000m lock passes", vp.verify_join_dy(8000.0, 16.20) <= 1e-6)
    bad_dy = False
    try:
        vp.verify_join_dy(8000.0, 16.25, tol=0.001)
    except ValueError:
        bad_dy = True
    check("VerticalProfile rejects dy > tol", bad_dy)

    cor = CorridorFrame.from_straight(
        s_start=8000.0,
        s_end=9200.0,
        origin_xyz=(5611.784, 16.20, -5244.295),
        yaw_rad=-0.2117,
        y_fn=vp.y_at,
    )
    px, pz = cor.xz(8500.0, 18.5)
    s_back, lat_back = cor.to_slat(px, pz)
    check(
        "CorridorFrame xz <-> to_slat roundtrip",
        abs(s_back - 8500.0) < 0.05 and abs(lat_back - 18.5) < 0.05,
        f"s={s_back:.3f}, lat={lat_back:.3f}",
    )
    c_out = cor.connector_out("n_ml_9200", "ml_ql1a_bh_km03")
    check(
        "CorridorFrame connector_out matches s_end & yaw",
        c_out["node_id"] == "n_ml_9200"
        and abs(c_out["s_m"] - 9200.0) < 0.05
        and abs(c_out["yaw_rad"] - (-0.2117)) < 0.001,
        f"pos={c_out['pos']} yaw={c_out['yaw_rad']}",
    )

    # Hostile inner berm callback must be clamped strictly outside |lat| >= 28 m -> 0 DEM pokes!
    bbox, dem_hf = build_dem_heightfield(
        cor,
        s_start_m=8000.0,
        s_end_m=9200.0,
        berm_fn=lambda s, lat: 5.0 if abs(lat) < 20.0 else 0.45,
        nx=40,
        nz=40,
        clamp_berm_inner_lat_m=28.0,
    )
    max_poke = max(
        cor.sample_dem_y(*cor.xz(float(sv), 0.0)) - vp.y_at(float(sv))
        for sv in range(8000, 9201, 50)
    )
    check(
        "DEM heightfield clamps inner berms (|lat|<28m) -> 0 DEM pokes",
        dem_hf["nx"] == 40 and dem_hf["nz"] == 40 and max_poke <= -0.02 and bbox["x_max"] > bbox["x_min"],
        f"max_poke={max_poke:+.3f}m",
    )

    # ADR-0008 Rev 6.2 soft outer DEM natural horizon berm (0.0m inside |lat|<=115m, +4..12m outer hills)
    berm_fn = make_natural_horizon_berm_fn(start_lat_m=115.0, peak_lat_m=215.0, min_h=4.0, max_h=12.0, seed=7)
    inner_vals = [
        berm_fn(sv, lv)
        for sv in (8000.0, 8450.0, 9100.0)
        for lv in (-115.0, -114.5, -60.0, 0.0, 42.0, 114.9, 115.0)
    ]
    mid_vals = [berm_fn(sv, lv) for sv in (8100.0, 8600.0, 9000.0) for lv in (-120.0, 120.0, -165.0, 165.0)]
    peak_vals = [berm_fn(sv, lv) for sv in range(8000, 9201, 60) for lv in (-220.0, -215.0, 215.0, 220.0)]
    lr_asym = any(abs(berm_fn(sv, 215.0) - berm_fn(sv, -215.0)) > 0.25 for sv in (8100.0, 8500.0, 8900.0))
    check(
        "make_natural_horizon_berm_fn strictly 0.0m at |lat|<=115m",
        all(abs(v) <= 1e-9 for v in inner_vals),
        f"max_inner={max(abs(v) for v in inner_vals):.6f}m",
    )
    check(
        "make_natural_horizon_berm_fn lifts smoothly at 120..220m with +4..12m organic hills",
        all(v > 0.0 for v in mid_vals)
        and all(4.0 <= v <= 12.0 for v in peak_vals)
        and (max(peak_vals) - min(peak_vals)) > 1.5
        and lr_asym,
        f"mid_min={min(mid_vals):.3f}m, peak=[{min(peak_vals):.2f}..{max(peak_vals):.2f}]m",
    )

    _, dem_flat = build_dem_heightfield(cor, s_start_m=8000.0, s_end_m=9200.0, nx=48, nz=48, outer_berm_enabled=False)
    _, dem_berm = build_dem_heightfield(
        cor, s_start_m=8000.0, s_end_m=9200.0, nx=48, nz=48,
        outer_berm_enabled=True, outer_berm_start_lat_m=115.0, outer_berm_peak_lat_m=215.0, outer_berm_height_m=7.5,
    )
    max_berm_poke = max(
        cor.sample_dem_y(*cor.xz(float(sv), lat_t), berm_fn=berm_fn, clamp_berm_inner_lat_m=28.0) - vp.y_at(float(sv))
        for sv in range(8000, 9201, 100)
        for lat_t in (-80.0, -20.0, 0.0, 20.0, 80.0)
    )
    check(
        "build_dem_heightfield(outer_berm_enabled=True) lifts outer rim with 0 inner/road pokes",
        dem_berm["elev_max_m"] >= dem_flat["elev_max_m"] + 4.0
        and dem_berm["elev_max_m"] <= dem_flat["elev_max_m"] + 12.5
        and max_berm_poke <= -0.02,
        f"flat_max={dem_flat['elev_max_m']}m -> berm_max={dem_berm['elev_max_m']}m, max_inner_poke={max_berm_poke:+.3f}m",
    )


def test_clearance_module() -> None:
    print("[2/5] Testing corridor_kit.clearance ...")
    a = obb_corners_xz(0.0, 0.0, 10.0, 6.0, 0.0)
    b = obb_corners_xz(4.0, 0.0, 10.0, 6.0, 0.0)
    c = obb_corners_xz(20.0, 0.0, 10.0, 6.0, 0.0)
    check("SAT OBB detects overlap & separation", obb_overlap_sat(a, b) and not obb_overlap_sat(a, c))

    # Signed 1-sided sidewalk test: road runs along -Z (x=0, z=0 -> -100), so Right=+X, Left=-X.
    # width_m=10.0 (hw=5.0), profile="side_road" (sw_extra=2.48 => brick outer at 7.48m on right ONLY).
    edge_right_only = {
        "id": "sr_test_right_sw",
        "width_m": 10.0,
        "profile": "side_road",
        "outer_shoulder": "brick",
        "sidewalk_side": "right",
        "control_points": [[0.0, 0.0, 0.0, 0.0], [0.0, 0.0, -100.0, 0.0]],
    }
    ridx = RoadClearanceIndex([edge_right_only], [], [])
    clr_right_at_6_5 = ridx.min_sidewalk_clearance(6.5, -50.0)   # inside right brick sidewalk (5..7.48m) -> < 0
    clr_left_at_6_5 = ridx.min_sidewalk_clearance(-6.5, -50.0)   # left side has NO brick sidewalk -> > 0
    check(
        "RoadClearanceIndex signed 1-sided sidewalk (right vs left)",
        clr_right_at_6_5 < 0.0 and clr_left_at_6_5 > 0.5,
        f"right@6.5m={clr_right_at_6_5:+.2f}m, left@-6.5m={clr_left_at_6_5:+.2f}m",
    )
    check(
        "obb_sidewalk_clear blocks right brick overhang & allows clear left",
        not ridx.obb_sidewalk_clear(7.5, -50.0, 2.0, 2.0, 0.0, min_gap_m=0.5)
        and ridx.obb_sidewalk_clear(-8.5, -50.0, 2.0, 2.0, 0.0, min_gap_m=0.5),
    )

    # Turning radius check on dense curved R=25m arc (Catmull-Rom smooth interior)
    curve_edge = {
        "id": "loop_r25",
        "width_m": 8.0,
        "control_points": [
            [25.0 * math.cos(a_rad), 0.0, 25.0 * math.sin(a_rad), 0.0]
            for a_rad in [i * (math.pi / 24.0) for i in range(25)]
        ],
    }
    mr = min_edge_turn_radius(curve_edge)
    check("min_edge_turn_radius ~25m on dense R=25m semicircle", 22.0 <= mr <= 27.0, f"min_R={mr:.2f}m")

    # Adjacent un-tinted facade diversity guard
    tracker = FacadeDiversityTracker()
    pool = ["kit_a", "kit_b", "kit_c"]
    a1 = tracker.pick_diverse_asset("left", pool, 0, tint_rgb=None)
    tracker.record("left", a1, tint_rgb=None)
    a2 = tracker.pick_diverse_asset("left", pool, 0, tint_rgb=None)
    check("FacadeDiversityTracker prevents identical un-tinted adjacent facades", a1 == "kit_a" and a2 != "kit_a", f"{a1} -> {a2}")


def test_scenery_module() -> None:
    print("[3/5] Testing corridor_kit.scenery ...")
    vp = VerticalProfile.from_knots([(8000.0, 16.0), (8400.0, 16.8)])
    cor = CorridorFrame.from_straight(8000.0, 8400.0, (0.0, 16.0, 0.0), 0.0, vp.y_at)
    main_edge = {
        "id": "ml_test",
        "width_m": 22.6,
        "profile": "express_6lane",
        "is_mainline": True,
        "control_points": [[0.0, 16.0, 0.0, 0.0], [0.0, 16.8, -400.0, 0.0]],
    }
    ridx = RoadClearanceIndex([main_edge], [], [])
    rng = random.Random(42)

    fps = [
        {"cx": 32.0, "cz": -60.0, "area_m2": 480.0, "category": "industrial", "yaw_rad": 0.0},
        {"cx": 32.0, "cz": -110.0, "area_m2": 180.0, "category": "commercial", "yaw_rad": 0.0},
        {"cx": -34.0, "cz": -150.0, "area_m2": 75.0, "category": "residential", "yaw_rad": 0.0},
        {"cx": 0.0, "cz": -100.0, "area_m2": 200.0, "category": "commercial", "yaw_rad": 0.0},  # on road -> rejected
    ]
    asset_fps = {"kit_ind": (18.0, 14.0), "kit_com": (12.0, 10.0), "kit_res": (8.0, 10.0)}
    pools = {"large": ["kit_ind"], "medium": ["kit_com"], "small": ["kit_res"]}
    placed_obbs: list = []
    bldgs = place_real_footprints(
        cor, fps, ridx, placed_obbs, asset_fps, pools, rng,
        s_range=(8010.0, 8390.0), lat_range=(20.0, 140.0),
    )
    check(
        "place_real_footprints places clear Belt-1 footprints & rejects carriageway",
        len(bldgs) == 3 and all("tint_rgb" in b for b in bldgs),
        f"placed={len(bldgs)}/4",
    )

    fol_cands = [
        {"asset": "tree_vn_toe3_spherical_canopy", "x": 20.0, "z": -80.0},
        {"asset": "tree_vn_toe3_frangipani_verge", "x": -20.0, "z": -120.0},
        {"asset": "tree_vn_oil_shade", "x": 2.0, "z": -90.0},  # on carriageway -> rejected
    ]
    fol = place_organic_foliage(cor, fol_cands, ridx, placed_obbs, rng)
    fol_ok = len(fol) == 2 and all(
        0.85 <= f["scale"][0] <= 1.18
        and 1.0 <= abs(f["tilt_x_deg"]) <= 4.0
        and len(f["tint_rgb"]) == 3
        for f in fol
    )
    check("place_organic_foliage enforces scale/tilt/tint & rejects road", fol_ok, f"placed={len(fol)}/3")

    # QCVN traffic light strictly BEFORE intersection + arm_dot/led_dot >= 0.999
    tl_nb = make_qcvn_traffic_light(
        pos_xyz=(12.2, 16.4, -180.0),
        approach_fwd_xz=(0.0, -1.0),
        s_m=8180.0,
        junction_s_m=8200.0,
        stop_line_s_m=8182.0,
        approach_dir="nb",
        lane_group="express_nb",
        lat_m=12.2,
    )
    tl_errs = verify_qcvn_traffic_lights([tl_nb], road_idx=ridx)
    check("QCVN traffic light passes BEFORE-intersection & arm_dot/led_dot >= 0.999", len(tl_errs) == 0, f"errs={tl_errs}")

    # Violating AFTER-intersection light must fail verification
    bad_tl = dict(tl_nb)
    bad_tl["s_m"] = 8220.0
    check("verify_qcvn_traffic_lights catches AFTER-intersection placement", len(verify_qcvn_traffic_lights([bad_tl])) >= 1)

    vc = make_verge_clutter_config()
    check("make_verge_clutter_config enables 3 Rev 6.1 tuft types", vc["enabled"] is True and len(vc["types"]) == 3)

    # ADR-0008 Rev 6.2 fill_belt23_sightlines: staggered Belt 2-3 with 0 road/river/OBB collisions
    side_edge = {
        "id": "sr_cross_8200",
        "width_m": 10.0,
        "profile": "side_road",
        "control_points": [[-170.0, 16.4, -200.0, 0.0], [170.0, 16.4, -200.0, 0.0]],
    }
    ridx23 = RoadClearanceIndex([main_edge, side_edge], [], [])
    river_poly = [(40.0, -260.0), (175.0, -260.0), (175.0, -360.0), (40.0, -360.0)]
    river_specs = [{"id": "riv_test", "points_xz": [[x, z] for x, z in river_poly]}]
    b23_obbs: list = [obb_corners_xz(62.0, -80.0, 24.0, 18.0, 0.0)]
    b23_res = fill_belt23_sightlines(
        cor, ridx23, b23_obbs, random.Random(101),
        s_range=(8010.0, 8390.0), zone_mode="mixed", max_gap_m=42.0, river_polygons=river_specs,
    )
    b23_all = b23_res["buildings"] + b23_res["foliage"]
    b2_items = [it for it in b23_all if it.get("belt") == 2]
    b3_items = [it for it in b23_all if it.get("belt") == 3]
    b23_road_ok = all(ridx23.min_clearance(it["pos"][0], it["pos"][2]) >= 3.5 for it in b23_all)
    b23_river_ok = all(not point_in_polygon_xz(it["pos"][0], it["pos"][2], river_poly) for it in b23_all)
    b23_obb_overlaps = sum(
        1 for i in range(len(b23_obbs)) for j in range(i + 1, len(b23_obbs))
        if obb_overlap_sat(b23_obbs[i], b23_obbs[j], pad=0.0)
    )
    check(
        "fill_belt23_sightlines places staggered Belt 2-3 with 0 road/river/OBB collisions",
        len(b2_items) >= 4
        and len(b3_items) >= 4
        and len(b23_res["buildings"]) >= 4
        and len(b23_res["foliage"]) >= 2
        and b23_road_ok
        and b23_river_ok
        and b23_obb_overlaps == 0,
        f"b2={len(b2_items)} b3={len(b3_items)} bldgs={len(b23_res['buildings'])} fol={len(b23_res['foliage'])} ov={b23_obb_overlaps}",
    )

    # ADR-0008 Rev 6.2 build_open_lot_horizon_breakers: 2-layer groves + micro-landuse + 25-85m props
    open_obbs: list = [obb_corners_xz(-35.0, -100.0, 14.0, 12.0, 0.0)]
    open_res = build_open_lot_horizon_breakers(
        cor, ridx23, open_obbs, random.Random(202),
        s_range=(8010.0, 8390.0), river_polygons=river_specs,
    )
    groves_l1 = [it for it in open_res["foliage"] if it.get("belt") == 3 and 95.0 <= abs(it["lateral_m"]) <= 128.5]
    groves_l2 = [it for it in open_res["foliage"] if it.get("belt") == 3 and 131.5 <= abs(it["lateral_m"]) <= 170.5]
    lu_kinds_seen = {z["kind"] for z in open_res["landuse_zones"]}
    fence_assets = {it["asset"] for it in open_res["buildings"]}
    pylon_assets = {it["asset"] for it in open_res["props"]}
    shrub_assets = {it["asset"] for it in open_res["foliage"] if it.get("belt") == 1}
    open_all_pts = [it["pos"] for k in ("buildings", "foliage", "props") for it in open_res[k]]
    open_clear_ok = all(
        ridx23.min_sidewalk_clearance(p[0], p[2]) >= 0.8 and not point_in_polygon_xz(p[0], p[2], river_poly)
        for p in open_all_pts
    )
    lu_clear_ok = all(
        len(z["polygon_xz"]) >= 4
        and all(not point_in_polygon_xz(pt[0], pt[1], river_poly) and ridx23.min_clearance(pt[0], pt[1]) >= 2.0 for pt in z["polygon_xz"])
        for z in open_res["landuse_zones"]
    )
    open_obb_overlaps = sum(
        1 for i in range(len(open_obbs)) for j in range(i + 1, len(open_obbs))
        if obb_overlap_sat(open_obbs[i], open_obbs[j], pad=0.0)
    )
    check(
        "build_open_lot_horizon_breakers emits 2-layer groves, micro-landuse & 25-85m fences/shrubs/pylons",
        len(groves_l1) >= 4
        and len(groves_l2) >= 4
        and {"laterite_dirt", "dry_meadow", "gravel_yard"}.issubset(lu_kinds_seen)
        and {"kit_vn_corrugated_lot_fence", "kit_vn_aggregate_yard_fence"}.issubset(fence_assets)
        and len(shrub_assets) >= 2
        and {"prop_vn_hv_lattice_pylon", "prop_vn_telecom_tower_lattice"}.issubset(pylon_assets)
        and open_clear_ok
        and lu_clear_ok
        and open_obb_overlaps == 0,
        f"l1={len(groves_l1)} l2={len(groves_l2)} lu={len(open_res['landuse_zones'])} fences={len(open_res['buildings'])} pylons={len(open_res['props'])} ov={open_obb_overlaps}",
    )

    # ADR-0008 Rev 6.3 Stage-14 footprints + 4 reusable visual-realism helpers
    stage14_expected = {
        "kit_vn_shophouse_row_3u_a", "kit_vn_shophouse_row_3u_b", "kit_vn_shophouse_row_4u_low",
        "prop_vn_sidewalk_clutter_pots", "prop_vn_sidewalk_awning_stall",
        "prop_vn_rooftop_tank_ac_cluster", "prop_vn_yard_guard_booth_cones",
        "foliage_vn_river_reeds_clump", "foliage_vn_water_hyacinth_patch",
        "kit_vn_midrise_cluster_6f", "kit_vn_skyline_cluster_15f", "kit_vn_kcn_vertical_silhouette",
    }
    check(
        "BELT23_FOOTPRINTS registers all 12 Rev 6.3 stage-14 asset footprints",
        stage14_expected.issubset(set(BELT23_FOOTPRINTS.keys())),
        f"matched={len(stage14_expected & set(BELT23_FOOTPRINTS.keys()))}/12",
    )

    # (1) fill_belt1_contiguous_frontage
    iz_test = [{"id": "iz_fuel_test", "kind": "fuel", "pos": [26.0, 16.2, -100.0]}]
    b1_obbs: list = []
    b1_rows = fill_belt1_contiguous_frontage(
        cor, ridx23, b1_obbs, random.Random(303), s_range=(8010.0, 8390.0),
        lat_range=(22.0, 34.0), step_m=30.0, max_count=12,
        river_polygons=river_specs, interact_zones=iz_test,
    )
    b1_face_ok = all(
        # +Z = (sin(yaw), cos(yaw)) must point toward road (-side, 0) on straight -Z corridor!
        math.sin(it["yaw_rad"]) * (-1.0 if it["lateral_m"] > 0 else 1.0) >= 0.99
        for it in b1_rows
    )
    b1_clear_ok = all(
        it["belt"] == 1
        and it["use_detail_normal"] is True
        and len(it["tint_rgb"]) == 3
        and ridx23.min_sidewalk_clearance(it["pos"][0], it["pos"][2]) >= 1.0
        and not point_in_polygon_xz(it["pos"][0], it["pos"][2], river_poly)
        and math.hypot(it["pos"][0] - 26.0, it["pos"][2] - (-100.0)) >= 20.0
        for it in b1_rows
    )
    b1_ov = sum(1 for i in range(len(b1_obbs)) for j in range(i + 1, len(b1_obbs)) if obb_overlap_sat(b1_obbs[i], b1_obbs[j], pad=0.0))
    check(
        "fill_belt1_contiguous_frontage places road-facing Belt-1 shophouse rows with 0 collisions",
        len(b1_rows) >= 6 and b1_face_ok and b1_clear_ok and b1_ov == 0,
        f"rows={len(b1_rows)} face_ok={b1_face_ok} ov={b1_ov}",
    )

    # (2) scatter_vn_street_clutter (sidewalk pots/awnings + flat rooftop tank/AC + yard guard booth w/ POI guard)
    yard_cands = [
        {"asset": "prop_vn_yard_guard_booth_cones", "s_m": 8100.0, "lat_m": 26.0},   # inside iz_fuel_test -> rejected!
        {"asset": "prop_vn_yard_guard_booth_cones", "s_m": 8040.0, "lat_m": -42.0},  # clean forecourt -> placed!
    ]
    clutter = scatter_vn_street_clutter(
        cor, ridx23, b1_rows, random.Random(404), s_range=(8010.0, 8390.0),
        interact_zones=iz_test, river_polygons=river_specs, placed_obbs=list(b1_obbs),
        yard_spots=yard_cands, max_sidewalk=10, max_rooftop=10, min_road_gap=1.9, min_interact_gap=16.0,
    )
    sw_items = [c for c in clutter if c["asset"] in ("prop_vn_sidewalk_clutter_pots", "prop_vn_sidewalk_awning_stall")]
    rf_items = [c for c in clutter if c["asset"] == "prop_vn_rooftop_tank_ac_cluster"]
    yd_items = [c for c in clutter if c["asset"] == "prop_vn_yard_guard_booth_cones"]
    clutter_clear_ok = all(
        (c["asset"] == "prop_vn_rooftop_tank_ac_cluster" and c["pos"][1] >= 22.0)
        or (
            ridx23.min_clearance(c["pos"][0], c["pos"][2]) >= 1.85
            and math.hypot(c["pos"][0] - 26.0, c["pos"][2] - (-100.0)) >= 16.0
        )
        for c in clutter
    )
    check(
        "scatter_vn_street_clutter emits sidewalk, rooftop & yard props while rejecting POI conflicts",
        len(sw_items) >= 2 and len(rf_items) >= 4 and len(yd_items) == 1 and clutter_clear_ok,
        f"sw={len(sw_items)} roof={len(rf_items)} yard={len(yd_items)}",
    )

    # (3) scatter_riverbank_reeds (bank toes + floating water hyacinth, skipping flat_terrace quays & bridges)
    stream_poly = [(-160.0, -310.0), (160.0, -310.0), (160.0, -345.0), (-160.0, -345.0)]
    stream_spec = [{"id": "stream_test", "bank_style": "mossy_rip_rap", "water_y_m": 10.6, "points_xz": [[x, z] for x, z in stream_poly]}]
    quay_lots = [{"id": "quay_test", "flat_terrace": True, "points_xz": [[-160.0, -308.0], [-40.0, -308.0], [-40.0, -280.0], [-160.0, -280.0]]}]
    reed_fol = scatter_riverbank_reeds(
        cor, ridx23, stream_spec, random.Random(505), paved_lots=quay_lots,
        default_water_y=10.6, max_road_dist_m=150.0, reed_step_m=9.0, hyacinth_step_m=12.0,
    )
    reeds = [f for f in reed_fol if f["asset"] == "foliage_vn_river_reeds_clump"]
    hyas = [f for f in reed_fol if f["asset"] == "foliage_vn_water_hyacinth_patch"]
    reeds_ok = all(
        10.50 <= f["pos"][1] <= 10.90
        and not point_in_polygon_xz(f["pos"][0], f["pos"][2], stream_poly)
        and not (-162.0 <= f["pos"][0] <= -38.0 and -310.5 <= f["pos"][2] <= -279.0)
        and ridx23.min_sidewalk_clearance(f["pos"][0], f["pos"][2]) >= 2.0
        for f in reeds
    )
    hyas_ok = all(
        abs(f["pos"][1] - 10.58) <= 0.02
        and point_in_polygon_xz(f["pos"][0], f["pos"][2], stream_poly)
        and ridx23.min_sidewalk_clearance(f["pos"][0], f["pos"][2]) >= 2.5
        for f in hyas
    )
    check(
        "scatter_riverbank_reeds places bank reeds & water hyacinth while skipping quays & bridges",
        len(reeds) >= 8 and len(hyas) >= 6 and reeds_ok and hyas_ok,
        f"reeds={len(reeds)} hyacinth={len(hyas)}",
    )

    # (4) fill_belt25_verticality (108-330 m staggered urban/KCN vertical clusters, belt=3)
    v_obbs: list = []
    v_cor = CorridorFrame.from_straight(8000.0, 9600.0, (0.0, 16.0, 0.0), 0.0, vp.y_at)
    v_main = {"id": "ml_vert", "width_m": 22.6, "profile": "express_6lane", "is_mainline": True, "control_points": [[0.0, 16.0, 0.0, 0.0], [0.0, 16.8, -1600.0, 0.0]]}
    v_ridx = RoadClearanceIndex([v_main], [], [])
    v_items = fill_belt25_verticality(
        v_cor, v_ridx, v_obbs, random.Random(606), s_range=(8040.0, 9560.0),
        zone_mode="mixed", step_m=220.0, max_count=12, river_polygons=river_specs,
    )
    v_assets = {it["asset"] for it in v_items}
    v_ok = all(
        it["belt"] == 3
        and abs(it["lateral_m"]) >= 105.0
        and 0.90 <= it["scale"][0] <= 1.15
        and v_ridx.min_clearance(it["pos"][0], it["pos"][2]) >= 8.0
        and not point_in_polygon_xz(it["pos"][0], it["pos"][2], river_poly)
        for it in v_items
    )
    v_ov = sum(1 for i in range(len(v_obbs)) for j in range(i + 1, len(v_obbs)) if obb_overlap_sat(v_obbs[i], v_obbs[j], pad=0.0))
    check(
        "fill_belt25_verticality places staggered 3D midrise/skyline/KCN clusters (>=105m, belt=3, 0 overlap)",
        len(v_items) >= 8
        and {"kit_vn_midrise_cluster_6f", "kit_vn_skyline_cluster_15f", "kit_vn_kcn_vertical_silhouette"}.issubset(v_assets)
        and v_ok
        and v_ov == 0,
        f"clusters={len(v_items)} types={len(v_assets)} ov={v_ov}",
    )

    # ADR-0008 Rev 6.5 build_synced_pole_wire_run + segment_intersects_poly_xz
    check(
        "BELT23_FOOTPRINTS registers shrub_vn_rubber_understory_strip (7.6 x 2.6 m)",
        BELT23_FOOTPRINTS.get("shrub_vn_rubber_understory_strip") == (7.6, 2.6),
    )
    box_q = obb_corners_xz(20.0, -100.0, 10.0, 10.0, 0.0)
    check(
        "segment_intersects_poly_xz detects crossing, pad-grazing & clean separation",
        segment_intersects_poly_xz(20.0, -80.0, 20.0, -120.0, box_q, pad=0.0)
        and segment_intersects_poly_xz(14.7, -80.0, 14.7, -120.0, box_q, pad=0.35)
        and not segment_intersects_poly_xz(14.0, -80.0, 14.0, -120.0, box_q, pad=0.35),
    )

    # Curved corridor pole-wire run testing lamp nudge, roadward bldg dodge, span-cut, exclusion break & 0 orphans
    pw_vp = VerticalProfile.from_knots([(0.0, 12.0), (500.0, 18.0)])
    pw_cps = [[r_a * 0.0 + (220.0 * (1.0 - math.cos(k * 0.04))), pw_vp.y_at(k * 20.0), -220.0 * math.sin(k * 0.04), 0.0] for k in range(26) for r_a in (1.0,)]
    pw_cor = CorridorFrame.from_control_points(0.0, [pw_cps], pw_vp.y_at, width_m=13.0)
    pw_edge = {"id": "ml_pw", "width_m": 13.0, "profile": "ql20_2lane", "is_mainline": True, "control_points": pw_cps}
    pw_ridx = RoadClearanceIndex([pw_edge], [], [])
    lamp_hit_x, lamp_hit_z = pw_cor.xz(92.0, 10.0)  # right on nominal station s=92!
    # Building intruding on outer edge of station s=138 (solvable by roadward -2m step -> lat=8.0, road_clr=1.5 >= 1.4)
    bx_dodge, bz_dodge = pw_cor.xz(138.0, 13.2)
    bobb_dodge = obb_corners_xz(bx_dodge, bz_dodge, 6.0, 4.4, pw_cor.yaw_at(138.0) - math.pi * 0.5)
    # Large building blocking the span between s=276 and s=322 completely (forces clean run break!)
    bx_blk, bz_blk = pw_cor.xz(299.0, 10.0)
    bobb_blk = obb_corners_xz(bx_blk, bz_blk, 10.0, 8.0, pw_cor.yaw_at(299.0))
    pw_bldgs = [bobb_dodge, bobb_blk]
    # Exclusion around s=220..240 leaving s=276 isolated before bobb_blk? Test explicit 1-pole island at s=230 between exclusions!
    pw_excls = [(180.0, 210.0, -30.0, 30.0), (245.0, 265.0, -30.0, 30.0)]
    pw_poles, pw_wires = build_synced_pole_wire_run(
        pw_cor, pw_ridx, pw_bldgs, s_range=(0.0, 460.0), side=1, lat_fn=lambda sv: 10.0,
        step_m=46.0, exclusions=pw_excls, existing_lamps=[(lamp_hit_x, lamp_hit_z)],
        min_road_gap=1.4, min_lamp_gap=2.0, bldg_pad=0.8, span_bldg_pad=0.35, max_span_m=68.0,
        sag_m=0.70, km_tag="km_test",
    )
    # Verify ALL 7 pole-wire invariants!
    pw_pos_map = {tuple(p["pos"]): p for p in pw_poles}
    pw_deg = {tuple(p["pos"]): 0 for p in pw_poles}
    pw_max_cos = 0.0
    pw_mode_ok = True
    pw_span_clear = True
    for w in pw_wires:
        k0, k1 = tuple(w["p0"]), tuple(w["p1"])
        if w.get("mode") != "pole_span" or w.get("bundle") is not True or w.get("km_tag") != "km_test":
            pw_mode_ok = False
        if k0 not in pw_pos_map or k1 not in pw_pos_map:
            pw_mode_ok = False
            continue
        pw_deg[k0] += 1; pw_deg[k1] += 1
        dx, dz = k1[0] - k0[0], k1[2] - k0[2]
        ln = math.hypot(dx, dz) or 1.0
        for kp in (k0, k1):
            yw = pw_pos_map[kp]["yaw_rad"]
            pw_max_cos = max(pw_max_cos, abs(math.cos(yw) * (dx / ln) - math.sin(yw) * (dz / ln)))
        if any(segment_intersects_poly_xz(k0[0], k0[2], k1[0], k1[2], bo, pad=0.34) for bo in pw_bldgs):
            pw_span_clear = False
    pw_orphans = sum(1 for d in pw_deg.values() if d == 0)
    pw_lamp_ok = all(math.hypot(p["pos"][0] - lamp_hit_x, p["pos"][2] - lamp_hit_z) >= 2.0 for p in pw_poles)
    pw_bldg_ok = all(
        not any(obb_overlap_sat(obb_corners_xz(p["pos"][0], p["pos"][2], 0.7, 0.7, 0.0), bo, pad=0.79) for bo in pw_bldgs)
        for p in pw_poles
    )
    pw_road_ok = all(pw_ridx.min_clearance(p["pos"][0], p["pos"][2]) >= 1.4 for p in pw_poles)
    pw_no_island = all(not (210.0 <= p["s_m"] <= 245.0) for p in pw_poles)
    check(
        "build_synced_pole_wire_run enforces 0 orphans, perp cross-arms, base pole_span, lamp/bldg/excl clearance",
        len(pw_poles) >= 6
        and len(pw_wires) >= 4
        and pw_orphans == 0
        and pw_mode_ok
        and pw_max_cos < 0.15
        and pw_lamp_ok
        and pw_bldg_ok
        and pw_span_clear
        and pw_road_ok
        and pw_no_island,
        f"poles={len(pw_poles)} wires={len(pw_wires)} orphans={pw_orphans} max_cos={pw_max_cos:.4f} no_island={pw_no_island}",
    )
    # Straight corridor exact cross-arm orthogonality (< 0.005)
    st_poles, st_wires = build_synced_pole_wire_run(
        cor, ridx, [], s_range=(8020.0, 8360.0), side=1, lat_fn=14.0, step_m=46.0,
    )
    st_pmap = {tuple(p["pos"]): p for p in st_poles}
    st_max_cos = max(
        abs(math.cos(st_pmap[kp]["yaw_rad"]) * ((w["p1"][0] - w["p0"][0]) / (math.hypot(w["p1"][0] - w["p0"][0], w["p1"][2] - w["p0"][2]) or 1.0))
            - math.sin(st_pmap[kp]["yaw_rad"]) * ((w["p1"][2] - w["p0"][2]) / (math.hypot(w["p1"][0] - w["p0"][0], w["p1"][2] - w["p0"][2]) or 1.0)))
        for w in st_wires for kp in (tuple(w["p0"]), tuple(w["p1"]))
    )
    check(
        "build_synced_pole_wire_run straight run cross-arm orthogonality < 0.005",
        len(st_poles) >= 6 and len(st_wires) == len(st_poles) - 1 and st_max_cos < 0.005,
        f"poles={len(st_poles)} wires={len(st_wires)} max_cos={st_max_cos:.6f}",
    )


def test_packaging_module() -> None:
    print("[4/5] Testing corridor_kit.packaging ...")
    check("Clean Vietnamese text passes neutrality & emoji gate", audit_text_neutrality_and_emoji("Ngã Tư Tam Hiệp - KCN Biên Hòa 2") == [])
    diacritic_brand = audit_text_neutrality_and_emoji("Cửa hàng Thế Giới Di Động gần UBND Phường")
    check("NFKD neutrality gate catches Vietnamese diacritic brands & political terms", len(diacritic_brand) >= 1, str(diacritic_brand[:2]))
    emoji_hit = audit_text_neutrality_and_emoji("Tram dung chan \U0001F68C")
    check("0-Emoji gate catches bus emoji", len(emoji_hit) >= 1, str(emoji_hit))

    with tempfile.TemporaryDirectory() as tmp:
        # Test build_km_survey_evidence + merge_km_slices + load_sector_prefix_and_strip_frontier + sync_route_manifests
        sv_dir = os.path.join(tmp, "_staging", "geo", "streetview_seg_02_km03")
        sat_dir = os.path.join(tmp, "_staging", "geo", "satellite")
        bp_path = os.path.join(tmp, "docs", "studio", "blueprints", "seg_02_km03_streetview_blueprint.md")
        geo_path = os.path.join(tmp, "_staging", "geo", "seg_02_bienhoa_daugay_km03_real_geo.json")
        os.makedirs(sat_dir, exist_ok=True)
        os.makedirs(os.path.dirname(bp_path), exist_ok=True)
        with open(bp_path, "w", encoding="utf-8") as f:
            f.write("# Blueprint km03\n" + ("Stop 1 10.928 106.868 Left Right Fishbone Vertical Profile Lock\n" * 60))
        with open(geo_path, "w", encoding="utf-8") as f:
            json.dump({"side_roads_full": [{"id": "sr1"}], "building_footprints": [{"id": "b1"}]}, f)
        with open(os.path.join(sat_dir, "seg_02_km03_esri_z18.jpg"), "wb") as f:
            f.write(b"\xff\xd8\xff\xe0" + b"\x00" * 4200 + b"\xff\xd9")
        _write_png(os.path.join(sat_dir, "metric_seg_02_km03.png"), 1024, 1024, "metric_km03")

        samples_spec = []
        flanks = ["fwd", "right", "opp", "left"]
        for i in range(10):
            fn = f"s{i+1:02d}_{flanks[i % 4]}.png"
            _write_png(os.path.join(sv_dir, fn), 1024, 576, f"km03_img_{i}")
            samples_spec.append((fn, flanks[i % 4]))

        ev = build_km_survey_evidence(
            blueprint_path="docs/studio/blueprints/seg_02_km03_streetview_blueprint.md",
            streetview_dir="_staging/geo/streetview_seg_02_km03",
            samples_spec=samples_spec,
            satellite_refs=["seg_02_km03_esri_z18.jpg", "metric_seg_02_km03.png"],
            sat_dir="_staging/geo/satellite",
            geo_scouting_ref="_staging/geo/seg_02_bienhoa_daugay_km03_real_geo.json",
            counts={
                "streetview_stops": 12,
                "streetview_captures": 48,
                "flank_left_captures": 12,
                "flank_right_captures": 12,
                "opposite_dir_captures": 12,
                "side_road_captures": 16,
                "belt2_axis_captures": 8,
            },
            vertical_profile_lock={"max_join_dy_m": 0.0, "streetview_slope_verified": True},
            dem_source={"provider": "AWS Terrarium 30m DEM", "elev_min_m": 15.0, "elev_max_m": 22.0},
            repo_root=tmp,
        )
        check(
            "build_km_survey_evidence generates 10 real SHA-256 digests",
            len(ev["streetview_sha256_samples"]) == 10
            and len(ev["streetview_sha256_samples"][0]["sha256"]) == 64
            and compute_sha256(os.path.join(sv_dir, "s01_fwd.png")) == ev["streetview_sha256_samples"][0]["sha256"],
        )

        # Merge two KmSlices + test load_sector_prefix_and_strip_frontier
        s1 = KmSlice(
            km_key="km01",
            nodes=[{"id": "n0", "pos": [0, 0, 0]}, {"id": "n1", "pos": [0, 0, -1000]}, {"id": "n_ta", "pos": [20, 0, -1000]}],
            edges=[
                {"id": "ml_km01", "from": "n0", "to": "n1", "is_mainline": True, "width_m": 22.6, "control_points": [[0, 0, 0, 0], [0, 0, -1000, 0]]},
                {"id": "km01_ta", "from": "n1", "to": "n_ta", "is_mainline": False, "width_m": 8.0, "control_points": [[0, 0, -1000, 0], [20, 0, -1000, 0]]},
            ],
            junction_aprons=[{"id": "ap_ta", "material": "asphalt", "polygon_xyz": [[0, 0, 0], [1, 0, 0], [1, 0, 1]]}],
            props=[{"asset": "prop_vn_roadwork_barrier", "stub_edge_id": "ml_km01", "pos": [0, 0, -1004]}],
            interact_zones=[{"id": "ta_km01", "kind": "turnaround"}],
            survey_evidence={"km01": ev},
        )
        s2 = KmSlice(
            km_key="km02",
            nodes=[{"id": "n1", "pos": [0, 0, -1000]}, {"id": "n2", "pos": [0, 0, -2000]}],
            edges=[{"id": "ml_km02", "from": "n1", "to": "n2", "is_mainline": True, "width_m": 22.6, "control_points": [[0, 0, -1000, 0], [0, 0, -2000, 0]]}],
            survey_evidence={"km02": ev},
        )
        merged = merge_km_slices(
            {
                "sector_id": "seg_03_test",
                "route_id": "rt01_saigon_dalat",
                "stage": "stage_2_km02",
                "s_start_m": 0.0,
                "s_end_m": 2000.0,
                "origin_gps": {"lat": 10.928, "lon": 106.868},
                "bbox_metric_xz": {"x_min": -300.0, "x_max": 300.0, "z_min": -2100.0, "z_max": 100.0},
                "connector_in": {"node_id": "n0", "pos": [0.0, 0.0, 0.0], "yaw_rad": 0.0},
                "connector_out": {"node_id": "n2", "pos": [0.0, 0.0, -2000.0], "yaw_rad": 0.0},
                "dem_heightfield": {"nx": 2, "nz": 2, "elev_min_m": 0.0, "elev_max_m": 1.0, "rows_s_to_n": [[0, 0], [0, 0]]},
            },
            [s1, s2],
        )
        check(
            "merge_km_slices deduplicates nodes & preserves 0 city_blocks/treeline_curtains",
            len(merged["road_graph"]["nodes"]) == 4
            and len(merged["road_graph"]["edges"]) == 3
            and merged["city_blocks"] == []
            and merged["treeline_curtains"] == []
            and merged["verge_clutter"]["enabled"] is True,
        )

        sec_p = os.path.join(tmp, "seg_03_test.json")
        with open(sec_p, "w", encoding="utf-8") as f:
            json.dump(merged, f)
        stripped = load_sector_prefix_and_strip_frontier(
            sec_p,
            retire_edge_ids=("km01_ta",),
            retire_apron_ids=("ap_ta",),
            retire_interact_ids=("ta_km01",),
            strip_barrier_stub_edges=("ml_km01",),
        )
        edge_ids = [e["id"] for e in stripped["road_graph"]["edges"]]
        node_ids = [n["id"] for n in stripped["road_graph"]["nodes"]]
        check(
            "load_sector_prefix_and_strip_frontier retires turnaround, aprons, barriers & orphan nodes",
            "km01_ta" not in edge_ids
            and "ml_km01" in edge_ids
            and "n_ta" not in node_ids
            and "n1" in node_ids
            and len(stripped["junction_aprons"]) == 0
            and len(stripped["interact_zones"]) == 0
            and len(stripped["props"]) == 0,
        )

        # sync_route_manifests idempotency
        rm_p = os.path.join(tmp, "route_manifest.json")
        cm_p = os.path.join(tmp, "rt01_saigon_dalat.json")
        with open(rm_p, "w", encoding="utf-8") as f:
            json.dump({
                "display_name": "Old",
                "total_length_m": 8000.0,
                "zones": {"z1": {"selectable": True}},
                "pois": [{"id": "poi_old", "s_m": 8000.0}],
                "control_points": [{"x": 0, "y": 0, "z": 0, "zone": "z1"}],
                "sectors": [{"id": "seg_01", "index": 0}],
            }, f)
        with open(cm_p, "w", encoding="utf-8") as f:
            json.dump({"id": "rt01_saigon_dalat", "distance_km": 8.0, "length_km": 8.0, "display_name": "Old"}, f)

        sync_route_manifests(
            rm_p, cm_p,
            sector_entry={"id": "seg_02_bienhoa_daugay", "index": 1, "s_start_m": 5200.0, "s_end_m": 9200.0},
            display_name="TP.HCM - Tam Hiep (9.2 km)",
            total_length_m=9200.0,
            pois_replace_ids=("poi_old",),
            pois_add=[{"id": "poi_tam_hiep", "s_m": 9100.0}],
            expected_selectable_zones={"z1"},
        )
        rm_out = json.load(open(rm_p, encoding="utf-8"))
        cm_out = json.load(open(cm_p, encoding="utf-8"))
        check(
            "sync_route_manifests updates both route & catalog manifests cleanly",
            rm_out["total_length_m"] == 9200.0
            and cm_out["distance_km"] == 9.2
            and len(rm_out["sectors"]) == 2
            and [p["id"] for p in rm_out["pois"]] == ["poi_tam_hiep"],
        )

    # Validate live seg_02_bienhoa_daugay.json if present
    live_seg02 = os.path.join(REPO_ROOT, "data", "routes", "rt01_saigon_dalat", "sectors", "seg_02_bienhoa_daugay.json")
    if os.path.isfile(live_seg02):
        live_data = json.load(open(live_seg02, encoding="utf-8"))
        vres = validate_sector_payload(live_data)
        check(
            "validate_sector_payload passes live seg_02_bienhoa_daugay.json",
            vres["overlap_count"] == 0 and vres["apron_issue_count"] == 0 and vres["traffic_lights"] == 4,
            f"overlaps={vres['overlap_count']} tlights={vres['traffic_lights']} unique={vres['unique_assets']}",
        )


def test_archive_streetview_and_ci_runner() -> None:
    print("[5/5] Testing archive_streetview.py & tools/ci/run_tests.py ...")
    with tempfile.TemporaryDirectory() as tmp:
        src = os.path.join(tmp, "raw_shots")
        dst = os.path.join(tmp, "streetview_seg_02_km03")
        man_path = os.path.join(tmp, "manifest.json")
        ev_out = os.path.join(tmp, "evidence.json")
        os.makedirs(src, exist_ok=True)

        # Build 9 mainline stops (36 views) + 2 Fishbone side-road stops (8 views) = 11 stops, 44 captures >= 800x500
        stops = []
        raw_idx = 0
        for i in range(1, 10):
            views = []
            for v in range(4):
                raw_idx += 1
                raw_name = f"shot_{raw_idx:03d}.png"
                _write_png(os.path.join(src, raw_name), 1024, 576, f"main_s{i:02d}_v{v}")
                views.append({"src": raw_name})
            stops.append({"id": f"s{i:02d}", "axis": "mainline", "views": views})
        for fb_id, axis in (("fb_th_1", "side_road"), ("fb_th_2", "belt2")):
            views = []
            for v in range(4):
                raw_idx += 1
                raw_name = f"shot_{raw_idx:03d}.png"
                _write_png(os.path.join(src, raw_name), 1024, 576, f"{fb_id}_v{v}")
                views.append({"src": raw_name})
            stops.append({"id": fb_id, "axis": axis, "views": views})

        with open(man_path, "w", encoding="utf-8") as f:
            json.dump({"stops": stops}, f)

        proc = subprocess.run(
            [
                sys.executable, "-B",
                os.path.join(MAP_PIPELINE_DIR, "scouting_v6", "archive_streetview.py"),
                "--src", src, "--dst", dst,
                "--manifest-json", man_path,
                "--out-evidence-json", ev_out,
                "--sample-count", "12",
            ],
            capture_output=True, text=True, timeout=30,
        )
        ev_data = json.load(open(ev_out, encoding="utf-8")) if os.path.isfile(ev_out) else {}
        flanks_seen = {s.get("flank") for s in ev_data.get("streetview_sha256_samples", [])}
        check(
            "archive_streetview CLI copies, normalizes s01_v0..fb_* & emits survey_evidence",
            proc.returncode == 0
            and os.path.isfile(os.path.join(dst, "s01_v0.png"))
            and os.path.isfile(os.path.join(dst, "fb_th_1_v0.png"))
            and ev_data.get("streetview_stops") == 11
            and ev_data.get("streetview_captures") == 44
            and ev_data.get("side_road_captures") == 8
            and ev_data.get("belt2_axis_captures") == 4
            and len(ev_data.get("streetview_sha256_samples", [])) == 12
            and {"left", "right"}.issubset(flanks_seen),
            f"rc={proc.returncode} stops={ev_data.get('streetview_stops')} caps={ev_data.get('streetview_captures')}",
        )

        # Negative test: undersized 400x300 PNG must fail exit code 1!
        bad_src = os.path.join(tmp, "bad_src")
        _write_png(os.path.join(bad_src, "shot_001.png"), 400, 300, "too_small")
        bad_man = os.path.join(tmp, "bad_man.json")
        with open(bad_man, "w", encoding="utf-8") as f:
            json.dump({"stops": [{"id": "s01", "axis": "mainline", "views": [{"src": "shot_001.png"}]}]}, f)
        bad_proc = subprocess.run(
            [
                sys.executable, "-B",
                os.path.join(MAP_PIPELINE_DIR, "scouting_v6", "archive_streetview.py"),
                "--src", bad_src, "--dst", os.path.join(tmp, "bad_dst"),
                "--manifest-json", bad_man,
            ],
            capture_output=True, text=True, timeout=30,
        )
        check("archive_streetview rejects <800x500 PNG & insufficient captures", bad_proc.returncode == 1)

    # Verify tools/ci/run_tests.py smart tier mapper
    smoke_sel = ci_run_tests.select_suites("smoke")["suites"]
    all_sel = ci_run_tests.select_suites("all")["suites"]
    doc_sel = ci_run_tests.select_suites("changed", explicit_files=["tools/map_pipeline/corridor_kit/geometry.py"])["suites"]
    map_sel = ci_run_tests.select_suites("changed", explicit_files=["data/world_catalogs/rt01_world_vn.json"])["suites"]
    core_sel = ci_run_tests.select_suites("changed", explicit_files=["core/EventBus.gd"])["suites"]
    check(
        "run_tests.py smart tier selection (smoke / pipeline-only / world-catalog / core-all)",
        len(smoke_sel) == 1
        and len(doc_sel) == 1
        and len(map_sel) >= 7
        and len(core_sel) == len(all_sel) >= 26,
        f"smoke={len(smoke_sel)} doc={len(doc_sel)} map={len(map_sel)} core={len(core_sel)} all={len(all_sel)}",
    )

    # Verify tools/ci/run_tests.py --shard 1/4..4/4 exact disjoint partition & invalid-spec rejection
    shard_lists = []
    shard_cli_ok = True
    run_tests_py = os.path.join(CI_DIR, "run_tests.py")
    for s_idx in range(1, 5):
        s_proc = subprocess.run(
            [sys.executable, "-B", run_tests_py, "--tier", "all", "--shard", f"{s_idx}/4", "--dry-run", "--json"],
            capture_output=True, text=True, timeout=20,
        )
        if s_proc.returncode != 0:
            shard_cli_ok = False
            shard_lists.append([])
            continue
        s_data = json.loads(s_proc.stdout)
        if s_data.get("shard") != f"{s_idx}/4" or s_data.get("total_suite_count") != len(all_sel):
            shard_cli_ok = False
        shard_lists.append(list(s_data.get("suites") or []))

    union_suites = [s for sl in shard_lists for s in sl]
    pairwise_empty = all(
        set(shard_lists[i]).isdisjoint(set(shard_lists[j]))
        for i in range(4) for j in range(i + 1, 4)
    )
    w1_shard = next((i for i, sl in enumerate(shard_lists, 1) if "tests/audit/test_wave1_v0112_bluesky_physics.gd" in sl), -1)
    w3_shard = next((i for i, sl in enumerate(shard_lists, 1) if "tests/audit/test_wave3_v0115_heavy_physics.gd" in sl), -1)
    check(
        "run_tests.py --shard 1/4..4/4 partitions 100% of all suites disjointly & separates heavy wave1/wave3",
        shard_cli_ok
        and len(union_suites) == len(all_sel)
        and set(union_suites) == set(all_sel)
        and pairwise_empty
        and w1_shard > 0 and w3_shard > 0 and w1_shard != w3_shard,
        f"counts={[len(sl) for sl in shard_lists]} total={len(union_suites)}/{len(all_sel)} w1=s{w1_shard} w3=s{w3_shard}",
    )

    bad_shard_rcs = []
    for bad_spec in ("0/4", "5/4", "1/0", "bad"):
        bp = subprocess.run(
            [sys.executable, "-B", run_tests_py, "--tier", "all", "--shard", bad_spec, "--dry-run"],
            capture_output=True, text=True, timeout=20,
        )
        bad_shard_rcs.append((bad_spec, bp.returncode))
    check(
        "run_tests.py rejects invalid --shard specs (0/4, 5/4, 1/0, bad) with non-zero exit",
        all(rc != 0 for _, rc in bad_shard_rcs),
        str(bad_shard_rcs),
    )


def test_spatial_solver_module() -> None:
    print("[6/6] Testing corridor_kit.spatial_solver (v0.2.27 3D OBB conflict solver) ...")
    aabbs = load_catalog_aabbs_3d(REPO_ROOT)
    check("load_catalog_aabbs_3d loads >= 240 GLB 3D AABBs", len(aabbs) >= 240, f"loaded={len(aabbs)}")

    # Build synthetic sector with billboard-in-house, wire-vs-billboard, floating rooftop, floating Belt-3,
    # concrete-lot shade + palm trees, fence-vs-fence (allowed) vs fence-vs-building (disallowed), and deep-water reed
    syn = {
        "road_graph": {
            "edges": [
                {
                    "id": "ml_syn",
                    "width_m": 14.0,
                    "profile": "urban_4lane",
                    "control_points": [[0.0, 10.0, 0.0, 0.0], [0.0, 10.0, -200.0, 0.0]],
                }
            ]
        },
        "dem_heightfield": {
            "x_min": -100.0, "x_max": 100.0, "z_min": -250.0, "z_max": 50.0,
            "nx": 5, "nz": 5,
            "rows_s_to_n": [[10.0] * 5 for _ in range(5)],
        },
        "river_polygons": [
            {
                "id": "riv_syn",
                "water_y_m": 10.0,
                "points_xz": [[-80.0, -150.0], [-40.0, -150.0], [-40.0, -190.0], [-80.0, -190.0]],
            }
        ],
        "paved_lots": [
            {"id": "lot1", "surface": "concrete", "flat_terrace": True, "y_m": 10.0, "points_xz": [[12.0, -90.0], [45.0, -90.0], [45.0, -140.0], [12.0, -140.0]]}
        ],
        "buildings": [
            {"asset_type": "kit_vn_townhouse_a", "pos": [24.0, 10.0, -40.0], "yaw_rad": 0.0, "scale": 1.0},
            {"asset_type": "kit_vn_belt3_cluster_urban", "pos": [70.0, 17.2, -120.0], "yaw_rad": 0.0, "scale": 1.0},
            # Gapless fence-to-fence pair (15.6m spacing on 16m panels -> 0.4m overlap MUST be allowed)
            {"asset_type": "kit_vn_corrugated_lot_fence", "pos": [-24.0, 10.0, -20.0], "yaw_rad": math.pi * 0.5, "scale": 1.0},
            {"asset_type": "kit_vn_corrugated_lot_fence", "pos": [-24.0, 10.0, -35.6], "yaw_rad": math.pi * 0.5, "scale": 1.0},
            # Fence clipping townhouse_a -> MUST be caught & resolved (V0227-QA-P1-07)
            {"asset_type": "kit_vn_corrugated_lot_fence", "pos": [24.0, 10.0, -40.0], "yaw_rad": 0.0, "scale": 1.0},
        ],
        "props": [
            {"asset_type": "prop_vn_billboard_truss", "pos": [24.0, 10.0, -40.0], "yaw_rad": 0.0, "scale": 1.0},
            {"asset_type": "prop_vn_billboard_safety_mono", "pos": [-15.0, 10.0, -70.0], "yaw_rad": 0.0, "scale": 1.0},
            {"asset_type": "prop_vn_rooftop_tank_ac_cluster", "pos": [24.0, 26.5, -40.0], "yaw_rad": 0.0, "scale": 1.0},
        ],
        "overhead_wires": [
            {"mode": "pole_span", "p0": [-15.0, 10.0, -40.0], "p1": [-15.0, 10.0, -100.0]},
        ],
        "foliage": [
            {"asset_type": "tree_vn_oil_shade", "pos": [28.0, 10.0, -115.0], "yaw_rad": 0.0, "scale": 1.0},
            {"asset_type": "tree_vn_royal_palm", "pos": [34.0, 10.0, -115.0], "yaw_rad": 0.0, "scale": 1.0},
            {"asset_type": "tree_vn_coconut_palm", "pos": [40.0, 10.0, -115.0], "yaw_rad": 0.0, "scale": 1.0},
            {"asset_type": "tree_vn_oil_shade", "pos": [24.0, 10.0, -40.0], "yaw_rad": 0.0, "scale": 1.0},
            # Deep-water reed inside river_polygons where raw DEM == water_y=10.0 but carved DEM == 7.6 (V0227-QA-P1-04)
            {"asset_type": "foliage_vn_river_reeds_clump", "pos": [-60.0, 10.0, -170.0], "yaw_rad": 0.0, "scale": 1.0},
            {"asset_type": "foliage_vn_water_hyacinth_patch", "pos": [-55.0, 10.0, -170.0], "yaw_rad": 0.0, "scale": 1.0},
            {"asset_type": "foliage_vn_water_hyacinth_patch", "pos": [-58.0, 10.0, -165.0], "yaw_rad": 0.0, "scale": 1.0},
            {"asset_type": "foliage_vn_water_hyacinth_patch", "pos": [-62.0, 10.0, -165.0], "yaw_rad": 0.0, "scale": 1.0},
            {"asset_type": "foliage_vn_water_hyacinth_patch", "pos": [-65.0, 10.0, -175.0], "yaw_rad": 0.0, "scale": 1.0},
        ],
    }
    pre = audit_sector_spatial(syn, REPO_ROOT, aabbs)["counts"]
    check(
        "audit_sector_spatial detects billboard, wire, fence-vs-bldg (ignoring fence-vs-fence), foliage, rooftop, deep-water reed & belt3",
        pre["billboard_vs_building"] >= 1
        and pre["wire_vs_billboard"] >= 1
        and (pre["prop_vs_building"] + pre["building_vs_building"]) == 1
        and pre["foliage_vs_building"] >= 1
        and pre["rooftop_misaligned"] >= 1
        and pre["reeds_off_waterline"] == 1
        and pre["belt23_floating"] >= 1,
        str(pre),
    )
    ops = solve_sector_spatial(syn, REPO_ROOT, aabbs=aabbs, add_lot_tree_curbs=True)
    post = audit_sector_spatial(syn, REPO_ROOT, aabbs)["counts"]
    curb_cnt = sum(1 for p in syn["props"] if "planter_curb" in str(p.get("asset_type", "")).lower())
    rem_fences = sum(1 for b in syn["buildings"] if "corrugated_lot_fence" in str(b.get("asset_type", "")).lower())
    check(
        "solve_sector_spatial resolves all synthetic conflicts to 0, keeps fence-vs-fence pair & curbs shade + royal/coconut palms",
        all(v == 0 for v in post.values()) and ops["lot_tree_curbs_added"] == 3 and curb_cnt == 3 and rem_fences == 2,
        f"post={post} ops={ops} curbs={curb_cnt} rem_fences={rem_fences}",
    )

    # V0227-QA-P0-01 regression: outer DEM peripheral berms MUST NOT invert onto connectors or roads!
    from v0227_sa01_03_overhaul import _apply_outer_dem_peripheral_berms

    b_cor = CorridorFrame.from_straight(0.0, 2000.0, (0.0, 10.0, 0.0), 0.0, lambda sv: 10.0)
    b_edges = [
        {"id": "ml_b", "width_m": 22.6, "profile": "express_6lane", "control_points": [[0.0, 10.0, 0.0, 0.0], [0.0, 10.0, -2000.0, 0.0]]},
        {"id": "sr_b", "width_m": 10.0, "profile": "side_road", "control_points": [[0.0, 10.0, -1000.0, 0.0], [260.0, 10.0, -1000.0, 0.0]]},
    ]
    b_ridx = RoadClearanceIndex(b_edges, [], [])
    nx_b, nz_b = 51, 51
    orig_rows = [[10.0] * nx_b for _ in range(nz_b)]
    b_sd = {
        "s_start_m": 0.0,
        "s_end_m": 2000.0,
        "dem_heightfield": {
            "bbox_xz": {"x_min": -260.0, "x_max": 260.0, "z_min": -2100.0, "z_max": 100.0},
            "nx": nx_b,
            "nz": nz_b,
            "rows_s_to_n": [list(r) for r in orig_rows],
        },
        "hero_placements": [],
    }
    lifted_cnt = _apply_outer_dem_peripheral_berms(b_sd, b_cor, b_ridx, [], [], seed=11)
    bad_conn_b = bad_road_b = mid_lifted_b = 0
    max_dh_b = 0.0
    for iz in range(nz_b):
        z = 100.0 - 2200.0 * (iz / float(nz_b - 1))
        for ix in range(nx_b):
            x = -260.0 + 520.0 * (ix / float(nx_b - 1))
            dh = float(b_sd["dem_heightfield"]["rows_s_to_n"][iz][ix]) - 10.0
            if dh > 1e-4:
                sm, lm = b_cor.to_slat(x, z)
                if sm <= 80.0 or sm >= 1920.0:
                    bad_conn_b += 1
                if b_ridx.min_clearance(x, z) < 15.0:
                    bad_road_b += 1
                if abs(lm) >= 125.0 and 80.0 < sm < 1920.0 and 0.5 <= dh <= 14.0:
                    mid_lifted_b += 1
                max_dh_b = max(max_dh_b, dh)
    check(
        "outer DEM peripheral berm non-inversion (0 conn/road changes, >=500 middle |lat|>=125m cells lifted)",
        bad_conn_b == 0 and bad_road_b == 0 and mid_lifted_b >= 500 and 5.0 <= max_dh_b <= 14.0,
        f"lifted={lifted_cnt} mid={mid_lifted_b} max_dh={max_dh_b:.2f}m bad_conn={bad_conn_b} bad_road={bad_road_b}",
    )


def test_asset_bounds_module() -> None:
    print("[7/7] Testing corridor_kit.asset_bounds (AUDIT-V0225-P2-01) ...")
    from corridor_kit.asset_bounds import (
        ALL_PARKED_VEHICLES,
        get_asset_type,
        godot_obb_xz,
        item_xz_yaw_scale,
        load_catalog_true_aabbs,
        make_dem_sampler,
        obb_min_dist_xz,
    )

    aabbs = load_catalog_true_aabbs()
    check(
        "asset_bounds.load_catalog_true_aabbs loads >=250 World VN + Base Traffic GLBs incl. Stage-23A",
        len(aabbs) >= 250
        and "kit_vn_baoloc_wet_basalt_cliff" in aabbs
        and "hero_baoloc_foot_gateway_gantry" in aabbs
        and "traffic_vn_coach_45" in aabbs,
        f"count={len(aabbs)}",
    )
    o1 = godot_obb_xz(0.0, 0.0, (-2.0, 2.0, -3.0, 3.0), 0.0, 1.0, 1.0)
    o2 = godot_obb_xz(6.0, 0.0, (-1.0, 1.0, -1.0, 1.0), 0.0, 1.0, 1.0)
    d12 = obb_min_dist_xz(o1, o2)
    sam, _ = make_dem_sampler({
        "bbox_xz": {"x_min": 0.0, "x_max": 100.0, "z_min": -100.0, "z_max": 0.0},
        "nx": 2, "nz": 2, "rows_s_to_n": [[10.0, 20.0], [30.0, 40.0]],
    })
    it = {"asset": "prop_vn_parked_coach", "pos": [10.0, 0.0, -20.0], "yaw_rad": 0.5, "scale": [1.2, 1.0, 1.5]}
    check(
        "asset_bounds OBB distance, item pose & bilinear DEM sampler accurate",
        abs(d12 - 3.0) < 1e-4
        and get_asset_type(it) in ALL_PARKED_VEHICLES
        and item_xz_yaw_scale(it) == (10.0, -20.0, 0.5, 1.2, 1.5)
        and abs(sam(50.0, -50.0) - 25.0) < 1e-4,
        f"d12={d12:.3f}, dem_mid={sam(50.0, -50.0):.2f}",
    )


def test_json_format_module() -> None:
    print("[8/8] Testing corridor_kit.json_format (deterministic compact route/sector JSON) ...")
    from corridor_kit.json_format import dump_compact_route_json, write_compact_route_json

    sample = {
        "sector_id": "seg_05_deo_baoloc",
        "display_name": "TT. Đạ M'ri -> Cầu Đạ M'Rê -> Chân Đèo Bảo Lộc",
        "total_length_m": 1660.0,
        "origin_gps": {"lat": 11.425, "lon": 107.705},
        "zones": {
            "tt_damri": {"label_vi": "TT. Đạ M'ri (QL.20)", "label_en": "Da M'ri Town", "s_m": 23260.0},
            "deo_baoloc_foot": {"label_vi": "Chân Đèo Bảo Lộc", "label_en": "Bao Loc Pass Foot", "s_m": 24040.0},
        },
        "buildings": [
            {"asset_type": "kit_vn_townhouse_a", "pos": [12.5, 220.0, -100.0], "yaw_rad": 0.0, "tint_rgb": [0.95, 0.94, 0.92]},
            {"asset_type": "kit_vn_baoloc_wet_basalt_cliff", "pos": [-28.0, 232.0, -450.0], "yaw_rad": -1.2},
        ],
        "props": [
            {"asset_type": "prop_vn_lamp_single_curved", "pos": [8.2, 220.0, -120.0], "yaw_rad": 0.0},
        ],
        "survey_evidence": {
            "km01": {
                "blueprint_path": "docs/studio/blueprints/seg_05_km01_streetview_blueprint.md",
                "streetview_sha256_samples": [
                    {"file": "s01_v0.png", "sha256": "a" * 64, "flank": "left"},
                    {"file": "s01_v1.png", "sha256": "b" * 64, "flank": "right"},
                ],
            }
        },
        "empty_list": [],
        "empty_dict": {},
    }

    txt1 = dump_compact_route_json(sample)
    txt2 = dump_compact_route_json(sample)
    check(
        "dump_compact_route_json is deterministic with LF trailing newline & unescaped Vietnamese UTF-8",
        txt1 == txt2
        and txt1.endswith("\n")
        and "\r\n" not in txt1
        and "TT. Đạ M'ri -> Cầu Đạ M'Rê -> Chân Đèo Bảo Lộc" in txt1
        and "\\u" not in txt1,
        f"len={len(txt1)}",
    )
    check(
        "dump_compact_route_json round-trips identically through json.loads",
        json.loads(txt1) == sample,
    )

    lines = txt1.splitlines()
    bldg_lines = [ln for ln in lines if '"kit_vn_townhouse_a"' in ln or '"kit_vn_baoloc_wet_basalt_cliff"' in ln]
    zone_lines = [ln for ln in lines if '"tt_damri":' in ln or '"deo_baoloc_foot":' in ln]
    sample_lines = [ln for ln in lines if '"s01_v0.png"' in ln or '"s01_v1.png"' in ln]
    check(
        "dump_compact_route_json renders buildings, zones & survey_evidence samples 1-entry-per-line",
        len(bldg_lines) == 2
        and all(ln.lstrip().startswith("{") and ln.rstrip().rstrip(",").endswith("}") for ln in bldg_lines)
        and len(zone_lines) == 2
        and all(ln.rstrip().rstrip(",").endswith("}") for ln in zone_lines)
        and len(sample_lines) == 2
        and all(ln.lstrip().startswith("{") and ln.rstrip().rstrip(",").endswith("}") for ln in sample_lines),
        f"bldgs={len(bldg_lines)} zones={len(zone_lines)} samples={len(sample_lines)}",
    )

    bad_type_rejected = False
    try:
        dump_compact_route_json(["not", "a", "dict"])  # type: ignore[arg-type]
    except TypeError:
        bad_type_rejected = True
    check("dump_compact_route_json rejects non-dict root with TypeError", bad_type_rejected)

    with tempfile.TemporaryDirectory() as tmp_jf:
        out_p = os.path.join(tmp_jf, "nested", "seg_compact.json")
        write_compact_route_json(out_p, sample)
        raw_first = open(out_p, "rb").read()
        # Backdate mtime so idempotent rewrite skip is observably verified
        old_ts = 1700000000
        os.utime(out_p, (old_ts, old_ts))
        write_compact_route_json(out_p, sample)
        mtime_after_same = int(os.path.getmtime(out_p))
        raw_second = open(out_p, "rb").read()
        check(
            "write_compact_route_json writes UTF-8 LF atomically & skips rewrite when byte-identical",
            raw_first == txt1.encode("utf-8")
            and raw_second == raw_first
            and mtime_after_same == old_ts
            and json.loads(raw_first.decode("utf-8")) == sample,
            f"bytes={len(raw_first)} mtime_preserved={mtime_after_same == old_ts}",
        )


def main() -> int:
    print("=== BSVN v0.2.28 CORRIDOR KIT (REV 6.6 + SPATIAL SOLVER + ASSET BOUNDS + JSON FORMAT), STREETVIEW ARCHIVER & CI RUNNER UNIT TESTS ===")
    test_geometry_module()
    test_clearance_module()
    test_scenery_module()
    test_packaging_module()
    test_archive_streetview_and_ci_runner()
    test_spatial_solver_module()
    test_asset_bounds_module()
    test_json_format_module()
    print(f"=== BSVN CORRIDOR KIT SUMMARY: PASSED={_PASSED} FAILED={_FAILED} ===")
    return 0 if _FAILED == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
