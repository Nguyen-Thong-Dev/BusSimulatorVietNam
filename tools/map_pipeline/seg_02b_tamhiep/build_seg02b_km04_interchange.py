#!/usr/bin/env python3
"""2-Level Cau Vuot & Nga Tu Amata, Cong KCN Amata, Duong Dong Khoi & Ho Nai Garage Builder (Km 04).

Builds the drivable Km 04 road graph (s = 9,650.0 -> 11,250.0 m), 300 m 5-span box-girder overpass
(bridge_cau_vuot_amata, unobstructed 60 m central span over sr_amata_crossroad), precast MSE
approach retaining walls, zero-overlap bell-mouth junction aprons, LIVE RepairBayTrigger
(repair_ho_nai), scenic side boulevards, Rev 6.2 zone enrichment & facade/canopy clearance audits.
"""

from __future__ import annotations

import math
import os
import random
import sys
from typing import Any

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
PIPELINE_DIR = os.path.abspath(os.path.join(SCRIPT_DIR, ".."))
if PIPELINE_DIR not in sys.path:
    sys.path.insert(0, PIPELINE_DIR)

import build_seg02b_km03_interchange as km03_ic
from corridor_kit.clearance import (
    RoadClearanceIndex, obb_corners_xz, obb_overlap_sat, point_in_polygon_xz,
)
from corridor_kit.geometry import CorridorFrame, VerticalProfile, clamp, r2, r3, smoothstep, wrap_pi
from v024_seg01_seamless.junction_builder import (
    build_bell_mouth_apron,
    build_parallel_apron_splice,
    sample_edge_3d,
    trim_branch_against_parent,
)

SECTOR_ID = "seg_02b_tamhiep_daugiay"
S_SEC_START_M, S_KM04_START_M, S_END_M = 8000.0, 9650.0, 11250.0
KM04_LEN_M, TOTAL_SEC_LEN_M = 1600.0, 3250.0

CONNECTOR_KM03_OUT: dict[str, Any] = {
    "node_id": "n_ml_9650", "edge_id": "ml_ql1a_km03_north", "s_m": 9650.0,
    "pos": [5892.731, 14.600, -6870.078], "tangent": [0.1502, 0.0, -0.9887],
    "yaw_rad": -0.1507, "yaw_deg": -8.63, "profile": "express_6lane", "width_m": 22.6,
}

# Locked Km 04 Geographic Stations (matching Stage A Blueprint & Street View)
S_GANTRY_M = 10165.0
S_RAMP_S_START_M, S_BRIDGE_START_M, S_AMATA_M, S_BRIDGE_END_M, S_RAMP_N_END_M = (
    10250.0, 10432.0, 10582.0, 10732.0, 10890.0,
)
S_HONAI_JCT_M, S_GARA_M = 11000.0, 11105.0
MAIN_W, FLYOVER_W, FRONTAGE_LAT, FRONTAGE_W = 22.6, 16.4, 16.5, 7.4
GROUND_AMATA_Y, FLYOVER_DECK_Y, GARA_Y = 29.00, 35.20, 28.00
GARA_LANE_LAT, GARA_HERO_LAT = 27.5, 31.55  # local X=-4.05m bay lands dead-center on lat=+27.5m!

GROUND_PROFILE_KM04 = VerticalProfile.from_knots([
    (9564.0, 14.80), (9650.0, 14.60), (9950.0, 20.50), (10210.0, 25.40),
    (10270.0, 26.50), (10440.0, GROUND_AMATA_Y), (10720.0, GROUND_AMATA_Y),
    (10890.0, 29.20), (10960.0, 29.00), (11075.0, GARA_Y), (11135.0, GARA_Y),
    (11250.0, 27.00), (11550.0, 26.00),
])


def y_ground_unified(s_m: float) -> float:
    """Continuous C0 ground elevation across Km 03 (8,000..9,650) + Km 04 (9,650..11,250)."""
    return km03_ic.y_surface(s_m) if s_m <= S_KM04_START_M else GROUND_PROFILE_KM04.y_at(s_m)


def _trapezoidal_ease(s_m: float, s0: float, s1: float, y0: float, y1: float, trans_m: float = 28.0) -> float:
    span = max(s1 - s0, 1.0)
    tr = min(trans_m, span * 0.45)
    u = clamp(s_m - s0, 0.0, span)
    slope = (y1 - y0) / (span - tr)
    if u < tr:
        return y0 + 0.5 * (slope / tr) * (u * u)
    if u > span - tr:
        v = span - u
        return y1 - 0.5 * (slope / tr) * (v * v)
    return y0 + slope * (u - 0.5 * tr)


def y_flyover(s_m: float) -> float:
    """Upper QL.1A mainline profile: ground outside ramps, smooth MSE climb to 35.20m bridge deck."""
    if s_m <= S_RAMP_S_START_M or s_m >= S_RAMP_N_END_M:
        return y_ground_unified(s_m)
    if s_m < S_BRIDGE_START_M:
        return _trapezoidal_ease(s_m, S_RAMP_S_START_M, S_BRIDGE_START_M, y_ground_unified(S_RAMP_S_START_M), FLYOVER_DECK_Y, 28.0)
    if s_m <= S_BRIDGE_END_M:
        return FLYOVER_DECK_Y
    return _trapezoidal_ease(s_m, S_BRIDGE_END_M, S_RAMP_N_END_M, FLYOVER_DECK_Y, y_ground_unified(S_RAMP_N_END_M), 26.0)


def mainline_width_km04(s_m: float) -> float:
    """Smooth carriageway taper 22.6 m (6-lane) -> 16.4 m (4-lane flyover) strictly inside ramp span."""
    if s_m <= 10248.0 or s_m >= 10912.0:
        return MAIN_W
    if s_m < 10290.0:
        return MAIN_W + (FLYOVER_W - MAIN_W) * smoothstep(10248.0, 10290.0, s_m)
    if s_m <= 10870.0:
        return FLYOVER_W
    return FLYOVER_W + (MAIN_W - FLYOVER_W) * smoothstep(10870.0, 10912.0, s_m)


def build_unified_corridor(prefix_s2b: dict[str, Any], geo_km04: dict[str, Any]) -> CorridorFrame:
    """Stitch Km 04 flush onto Km 03 mainline CPs to form 1 unified 3,250 m CorridorFrame."""
    GROUND_PROFILE_KM04.verify_join_dy(S_KM04_START_M, CONNECTOR_KM03_OUT["pos"][1], tol=0.001)
    by_id = {str(e["id"]): e for e in (prefix_s2b.get("road_graph", {}).get("edges") or []) if isinstance(e, dict)}
    prefix_groups = [
        [[float(p[0]), float(p[1]), float(p[2]), 0.0] for p in by_id[eid]["control_points"]]
        for eid in ("ml_ql1a_km03", "ml_cau_suoi_linh", "ml_ql1a_km03_north") if eid in by_id
    ]
    return CorridorFrame.from_real_geo_extension(
        prefix_cps=prefix_groups, geo_km=geo_km04, connector_in=CONNECTOR_KM03_OUT,
        target_len_m=KM04_LEN_M, y_fn=y_ground_unified, lock_straight_m=55.0,
        smooth_passes=38, cp_step_m=25.0, width_m=MAIN_W, step_m=2.0,
        s_start=S_SEC_START_M, heading_probe_idx=5,
    )


def _mk_node(nid: str, pt: list[float], kind: str) -> dict[str, Any]:
    return {"id": nid, "pos": [r3(pt[0]), r3(pt[1]), r3(pt[2])], "kind": kind, "sector_id": SECTOR_ID, "km_tag": "km04"}


def _cp5(cor: CorridorFrame, s_m: float, lat_m: float = 0.0, y_ovr: float | None = None, w_ovr: float | None = None) -> list[float]:
    x, ys, z, _, _, rx, rz = cor.frame_at(s_m)
    yv = ys if y_ovr is None else float(y_ovr)
    base = [r3(x + rx * lat_m), r3(yv), r3(z + rz * lat_m), 0.0]
    return base + [r2(w_ovr)] if w_ovr is not None else base


def _mk_edge(
    eid: str, n0: str, n1: str, profile: str, lf: int, lr: int, w: float, spd: int, zone: str,
    s0: float, cps: list[list[float]], **extra: Any,
) -> dict[str, Any]:
    return {
        "id": eid, "from": n0, "to": n1, "profile": profile, "lanes_fwd": lf, "lanes_rev": lr,
        "width_m": w, "speed_limit_kmh": spd, "bridge": False, "is_mainline": False,
        "zone_id": zone, "s_start_m": s0, "control_points": cps, "km_tag": "km04", **extra,
    }


def build_km04_interchange_and_network(cor: CorridorFrame) -> dict[str, Any]:
    """Build 2-level Cau Vuot Amata, ground frontage/crossroad, Dong Khoi, KCN Amata & Ho Nai garage."""
    # 1. Three sequential upper mainline edges (south approach + 300m bridge + north approach to n_ml_11250)
    s_south_vals = (
        list(range(9650, 10250, 25))
        + [10250, 10268, 10290, 10315, 10342, 10370, 10398, 10418, 10432]
    )
    ml_s_cps = [_cp5(cor, float(sv), 0.0, y_flyover(float(sv)), mainline_width_km04(float(sv))) for sv in s_south_vals]
    ml_s_cps[0] = [CONNECTOR_KM03_OUT["pos"][0], CONNECTOR_KM03_OUT["pos"][1], CONNECTOR_KM03_OUT["pos"][2], 0.0, MAIN_W]
    e_ml_s = _mk_edge(
        "ml_ql1a_km04_south", "n_ml_9650", "n_amata_br_s", "express_6lane", 3, 3, MAIN_W, 60,
        "ql1a_long_binh_km04", S_KM04_START_M, ml_s_cps, outer_jersey=False, median_mesh_fence=True,
        is_mainline=True, s_end_m=S_BRIDGE_START_M,
    )

    br_s_vals = [10432, 10462, 10492, 10522, 10552, 10582, 10612, 10642, 10672, 10702, 10732]
    br_cps = [_cp5(cor, float(sv), 0.0, FLYOVER_DECK_Y, FLYOVER_W) for sv in br_s_vals]
    br_cps[0] = list(ml_s_cps[-1])
    e_bridge = _mk_edge(
        "ml_ql1a_km04_amata_flyover", "n_amata_br_s", "n_amata_br_n", "express_6lane", 2, 2, FLYOVER_W, 60,
        "nga_tu_amata", S_BRIDGE_START_M, br_cps, outer_jersey=False, median_mesh_fence=False,
        bridge=True, is_mainline=True, s_end_m=S_BRIDGE_END_M,
    )

    s_north_vals = (
        [10732, 10748, 10772, 10800, 10830, 10860, 10885, 10912, 10935, 10960]
        + list(range(10985, 11250, 25)) + [11250]
    )
    ml_n_cps = [_cp5(cor, float(sv), 0.0, y_flyover(float(sv)), mainline_width_km04(float(sv))) for sv in s_north_vals]
    ml_n_cps[0] = list(br_cps[-1])
    e_ml_n = _mk_edge(
        "ml_ql1a_km04_north", "n_amata_br_n", "n_ml_11250", "express_6lane", 3, 3, MAIN_W, 60,
        "cua_ngo_ho_nai", S_BRIDGE_END_M, ml_n_cps, outer_jersey=False, median_mesh_fence=True,
        is_mainline=True, s_end_m=S_END_M,
    )

    # 2. Ground frontage lanes (split strictly BEFORE 10,248m taper & merge strictly AFTER 10,912m taper!)
    def _frontage(side: float, eid: str, sw: str) -> dict[str, Any]:
        s_lat = (
            [(10185.0, 9.2), (10202.0, 12.2), (10220.0, 14.8), (10238.0, 16.2), (10256.0, FRONTAGE_LAT)]
            + [(float(sv), FRONTAGE_LAT) for sv in range(10282, 10890, 32)]
            + [(10896.0, FRONTAGE_LAT), (10918.0, 16.0), (10936.0, 14.2), (10954.0, 11.8), (10970.0, 9.2)]
        )
        # Ensure exact control point at s=10582.0 for crisp perpendicular intersection aprons
        s_lat_sorted = sorted(set(s_lat + [(S_AMATA_M, FRONTAGE_LAT), (10545.0, FRONTAGE_LAT), (10619.0, FRONTAGE_LAT)]), key=lambda t: t[0])
        pts = [_cp5(cor, sv, side * lv, y_ground_unified(sv)) for sv, lv in s_lat_sorted]
        return _mk_edge(eid, f"n_{eid}_s", f"n_{eid}_n", "frontage_2lane", 2, 0, FRONTAGE_W, 40,
                        "nga_tu_amata", 10185.0, pts, outer_shoulder="brick", sidewalk_side=sw)

    e_fw = _frontage(-1.0, "sr_amata_frontage_w", "left")
    e_fe = _frontage(1.0, "sr_amata_frontage_e", "right")

    # 3. Ground Crossroad directly under Cau Vuot Amata (s=10,582m, y=29.00m) + Dong Khoi NW + Cong KCN Amata SE
    am_x, am_y, am_z, am_fx, am_fz, am_rx, am_rz = cor.frame_at(S_AMATA_M)

    def _cross_pt(lat_v: float, y_v: float = GROUND_AMATA_Y) -> list[float]:
        return [r3(am_x + am_rx * lat_v), r3(y_v), r3(am_z + am_rz * lat_v), 0.0]

    e_cross = _mk_edge(
        "sr_amata_crossroad", "n_amata_cross_w", "n_amata_cross_e", "side_road", 2, 2, 14.0, 40,
        "nga_tu_amata", S_AMATA_M, [_cross_pt(lv) for lv in (-16.5, -11.0, -5.5, 0.0, 5.5, 11.0, 16.5)],
        outer_shoulder="brick", sidewalk_side="none",
    )
    e_dong_khoi = _mk_edge(
        "sr_duong_dong_khoi_nw", "n_dong_khoi_jct", "n_dong_khoi_end", "side_road", 2, 2, 14.0, 40,
        "nga_tu_amata", S_AMATA_M,
        [_cross_pt(lv) for lv in (-16.5, -24.0, -36.0, -56.0, -80.0, -108.0, -138.0, -168.0)],
        outer_shoulder="brick", sidewalk_side="both",
    )
    e_kcn_amata = _mk_edge(
        "sr_cong_kcn_amata_se", "n_kcn_amata_jct", "n_kcn_amata_end", "side_road", 2, 2, 14.0, 40,
        "nga_tu_amata", S_AMATA_M,
        [_cross_pt(lv) for lv in (16.5, 24.0, 36.0, 52.0, 68.0, 88.0, 112.0, 140.0, 172.0)],
        outer_shoulder="brick", sidewalk_side="both",
    )

    # 4. Ho Nai Service Garage Pull-Through Apron (s=11,030..11,180m, lat=+27.5m, 20 km/h, flat 28.00m!)
    gara_cps = [_cp5(cor, sv, lv, GARA_Y if 11075.0 <= sv <= 11135.0 else y_ground_unified(sv)) for sv, lv in (
        (11030.0, 11.0), (11045.0, 15.8), (11061.0, 21.5), (11077.0, 26.2),
        (11091.0, GARA_LANE_LAT), (11105.0, GARA_LANE_LAT), (11119.0, GARA_LANE_LAT),
        (11133.0, 26.2), (11149.0, 21.5), (11165.0, 15.8), (11180.0, 11.0),
    )]
    e_gara = _mk_edge(
        "sr_honai_garage_apron", "n_honai_gara_in", "n_honai_gara_out", "plaza_apron", 1, 0, 7.4, 20,
        "gara_ho_nai", 11030.0, gara_cps, outer_shoulder="brick", sidewalk_side="none",
    )

    # 5. Temporary Km 04 Frontier Turnaround Loop (s=11,250m, min_R >= 22 m, 25 km/h)
    y_end = y_ground_unified(S_END_M)
    r_ta, s_ta_c = 24.5, 11272.0
    ta_cps = (
        [_cp5(cor, sv, lv, y_ground_unified(sv) if sv < S_END_M else y_end) for sv, lv in (
            (11235.0, 11.0), (11243.0, 15.5), (11251.0, 20.0), (11258.5, 22.8), (11265.5, 24.2))]
        + [_cp5(cor, s_ta_c + r_ta * math.cos(math.radians(d)), r_ta * math.sin(math.radians(d)), y_end)
           for d in range(90, -91, -15)]
        + [_cp5(cor, sv, lv, y_ground_unified(sv) if sv < S_END_M else y_end) for sv, lv in (
            (11265.5, -24.2), (11258.5, -22.8), (11251.0, -20.0), (11243.0, -15.5), (11235.0, -11.0))]
    )
    e_turnaround = _mk_edge(
        "km04_seg02b_turnaround_loop", "n_ta_km04_in", "n_ta_km04_out", "turnaround_loop", 1, 0, 13.0, 25,
        "cua_ngo_ho_nai", 11235.0, ta_cps, outer_shoulder="gravel", sidewalk_side="both",
    )

    # 6. Trim ALL branch mouths cleanly & emit zero-overlap CCW junction_aprons
    aprons: list[dict[str, Any]] = []
    for e_r, tag in ((e_fw, "fw"), (e_fe, "fe")):
        att_s = trim_branch_against_parent(e_r, e_ml_s, "start", setback_m=0.35, match_grade_dist_m=22.0, extra_mouth_setback_m=1.0)
        aprons.append(build_bell_mouth_apron(
            f"apron_km04_{tag}_south", e_ml_s, att_s, radius_m=8.0, span_back_m=9.0, span_fwd_m=6.0,
            material="asphalt", emit_curbs=False, snap_parent_step_m=0.0, s_min_clamp=500.0, s_max_clamp=595.0,
        ))
        att_n = trim_branch_against_parent(e_r, e_ml_n, "end", setback_m=0.35, match_grade_dist_m=22.0, extra_mouth_setback_m=1.0)
        aprons.append(build_bell_mouth_apron(
            f"apron_km04_{tag}_north", e_ml_n, att_n, radius_m=8.0, span_back_m=6.0, span_fwd_m=9.0,
            material="asphalt", emit_curbs=False, snap_parent_step_m=0.0, s_min_clamp=182.0, s_max_clamp=260.0,
        ))
    for br_edge, par_edge, w_end, ap_id in (
        (e_cross, e_fw, "start", "apron_km04_cross_fw"),
        (e_cross, e_fe, "end", "apron_km04_cross_fe"),
        (e_dong_khoi, e_fw, "start", "apron_km04_dong_khoi_fw"),
        (e_kcn_amata, e_fe, "start", "apron_km04_kcn_amata_fe"),
    ):
        att = trim_branch_against_parent(br_edge, par_edge, w_end, setback_m=0.30, match_grade_dist_m=14.0, extra_mouth_setback_m=1.0)
        aprons.append(build_bell_mouth_apron(
            ap_id, par_edge, att, radius_m=5.0, span_back_m=6.0, span_fwd_m=6.0,
            material="asphalt", emit_curbs=False, snap_parent_step_m=0.0,
        ))
    gara_aprons, _, _ = build_parallel_apron_splice(
        "apron_km04_honai_gara", e_ml_n, e_gara, material="yard_concrete",
        setback_m=0.30, match_grade_dist_m=18.0, entry_flare_m=7.5, exit_flare_m=7.5,
        emit_curbs=False, extra_in_setback_m=0.8, extra_out_setback_m=0.8,
    )
    aprons.extend(gara_aprons)
    for w_end, suf in (("start", "in"), ("end", "out")):
        att = trim_branch_against_parent(e_turnaround, e_ml_n, w_end, setback_m=0.25, match_grade_dist_m=22.0)
        aprons.append(build_bell_mouth_apron(
            f"apron_km04_turnaround_{suf}", e_ml_n, att, radius_m=12.0, span_back_m=14.0, span_fwd_m=4.0,
            material="asphalt", emit_curbs=False, snap_parent_step_m=0.0, s_min_clamp=492.0, s_max_clamp=517.8,
        ))
    for ap in aprons:
        ap["km_tag"] = "km04"

    # 7. Nodes & Exact Locked connector_out n_ml_11250
    edges = [e_ml_s, e_bridge, e_ml_n, e_fw, e_fe, e_cross, e_dong_khoi, e_kcn_amata, e_gara, e_turnaround]
    nodes = [
        _mk_node("n_amata_br_s", br_cps[0], "waypoint"),
        _mk_node("n_amata_br_n", br_cps[-1], "waypoint"),
        _mk_node("n_ml_11250", ml_n_cps[-1], "waypoint"),
    ]
    for e_b, k0, k1 in (
        (e_fw, "junction", "junction"), (e_fe, "junction", "junction"),
        (e_cross, "junction", "junction"), (e_dong_khoi, "junction", "waypoint"),
        (e_kcn_amata, "junction", "waypoint"), (e_gara, "repair", "repair"),
        (e_turnaround, "turnaround", "turnaround"),
    ):
        nodes.append(_mk_node(e_b["from"], e_b["control_points"][0], k0))
        nodes.append(_mk_node(e_b["to"], e_b["control_points"][-1], k1))

    end_pts = sample_edge_3d(e_ml_n, step_m=2.0)[-1]
    end_yw = round(math.atan2(-end_pts[3], -end_pts[5]), 4)
    connector_out = {
        "node_id": "n_ml_11250", "edge_id": "ml_ql1a_km04_north", "s_m": S_END_M,
        "pos": [r3(end_pts[0]), r3(end_pts[1]), r3(end_pts[2])],
        "tangent": [round(end_pts[3], 4), 0.0, round(end_pts[5], 4)],
        "yaw_rad": end_yw, "yaw_deg": r2(math.degrees(end_yw)), "profile": "express_6lane", "width_m": MAIN_W,
    }

    # 8. Bridge Span (span_count=5 -> piers at 10492, 10552, 10612, 10672 -> 60m clear span over 10,582m!)
    bridge_spans = [{
        "id": "bridge_cau_vuot_amata", "name": "Cầu Vượt Ngã Tư Amata", "edge_id": "ml_ql1a_km04_amata_flyover",
        "s_start_m": 0.0, "s_end_m": 300.0, "span_count": 5, "deck_width_m": FLYOVER_W, "water_y_m": 28.8,
        "glb_path": "", "emit_procedural_deck": True, "emit_procedural_piers": True, "emit_procedural_rails": True,
        "smooth_curved_box_girder": True, "girder_depth_m": 1.05, "emit_curved_parapets": True,
        "emit_center_divider": True, "emit_abutment_walls": True, "km_tag": "km04",
    }]

    # 9. Precast MSE Concrete Retaining Walls flanking South & North approach ramps
    retaining_walls: list[dict[str, Any]] = []
    for rw_id, s0, s1 in (("rw_amata_mse_s", 10265.0, 10432.0), ("rw_amata_mse_n", 10732.0, 10882.0)):
        n_st = 14
        s_list = [s0 + (s1 - s0) * (k / n_st) for k in range(n_st + 1)]
        for side, tag in ((-1.0, "w"), (1.0, "e")):
            pts4 = []
            for sv in s_list:
                wx, wz = cor.xz(sv, side * (FLYOVER_W * 0.5 + 0.25))
                yt, yg = y_flyover(sv), y_ground_unified(sv)
                h_m = clamp(yt - yg + 0.45, 0.85, 8.5)
                pts4.append([r2(wx), r2(yt), r2(wz), r2(h_m)])
            retaining_walls.append({
                "id": f"{rw_id}_{tag}", "kind": "mse_concrete", "s_start_m": s0, "s_end_m": s1,
                "side": int(side), "height_m": 6.2, "thickness_m": 0.50, "has_railing": True,
                "y_anchor": "top", "collidable": True, "pts": pts4,
                "points_xz": [[p[0], p[2]] for p in pts4], "km_tag": "km04",
            })

    # 10. Scenic Side Boulevards & Extensions
    def _scenic(sid: str, kind: str, w: float, sw: bool, pts_slat: list[tuple[float, float]]) -> dict[str, Any]:
        return {"id": sid, "kind": kind, "width_m": w, "sidewalks": sw, "km_tag": "km04",
                "points_xyz": [[r2(cor.xz(sv, lv)[0]), r2(y_ground_unified(sv)), r2(cor.xz(sv, lv)[1])] for sv, lv in pts_slat]}

    dk_end, am_end = e_dong_khoi["control_points"][-1], e_kcn_amata["control_points"][-1]
    scenic_roads = [
        _scenic("scenic_km04_le_nguyen_dat_e", "collector_asphalt", 8.5, True, [(9830.0, 15.5), (9828.0, 75.0), (9824.0, 155.0), (9820.0, 210.0)]),
        _scenic("scenic_km04_dang_nguyen_e", "collector_asphalt", 8.5, True, [(10048.0, 15.5), (10042.0, 80.0), (10035.0, 165.0), (10028.0, 215.0)]),
        _scenic("scenic_km04_da_tuong_w", "collector_asphalt", 8.5, True, [(10085.0, -15.5), (10078.0, -80.0), (10068.0, -165.0), (10060.0, -210.0)]),
        {"id": "scenic_km04_dong_khoi_ext_nw", "kind": "arterial_4lane", "width_m": 14.0, "sidewalks": True, "km_tag": "km04",
         "points_xyz": [[r2(dk_end[0] - am_rx * d), r2(GROUND_AMATA_Y), r2(dk_end[2] - am_rz * d)] for d in (0.5, 45.0, 95.0, 155.0, 210.0)]},
        {"id": "scenic_km04_kcn_amata_ext_se", "kind": "arterial_4lane", "width_m": 14.0, "sidewalks": True, "km_tag": "km04",
         "points_xyz": [[r2(am_end[0] + am_rx * d), r2(GROUND_AMATA_Y), r2(am_end[2] + am_rz * d)] for d in (0.5, 45.0, 95.0, 155.0, 210.0)]},
        _scenic("scenic_km04_yet_kieu_w", "collector_asphalt", 10.0, True, [(S_HONAI_JCT_M, -15.5), (S_HONAI_JCT_M - 4.0, -75.0), (S_HONAI_JCT_M - 10.0, -155.0), (S_HONAI_JCT_M - 16.0, -205.0)]),
        _scenic("scenic_km04_duong518_e", "collector_asphalt", 9.5, True, [(S_HONAI_JCT_M, 15.5), (S_HONAI_JCT_M + 4.0, 75.0), (S_HONAI_JCT_M + 10.0, 155.0), (S_HONAI_JCT_M + 16.0, 205.0)]),
        _scenic("scenic_km04_ql1a_trangbom_cont", "arterial_4lane", 22.0, False, [(11308.0, 0.0), (11385.0, 0.0), (11470.0, 0.0), (11550.0, 0.0)]),
    ]

    crosswalks = [{"s_m": sv, "width_m": MAIN_W, "length_m": 3.4, "skip_median": True, "km_tag": "km04"} for sv in (10986.0, 11014.0)]
    median_breaks = [{"s_start_m": a, "s_end_m": b, "km_tag": "km04"} for a, b in (
        (10180.0, 10235.0), (10920.0, 10975.0), (10982.0, 11020.0), (11226.0, 11250.0),
    )]

    # 11. LIVE RepairBayTrigger (repair_ho_nai) & Clean Frontier Turnaround (turnaround_seg02b_km04)
    gx, gz = cor.xz(S_GARA_M, GARA_LANE_LAT)
    g_yaw = round(cor.yaw_at(S_GARA_M), 4)
    ta_x, ta_z = cor.xz(s_ta_c, 0.0)
    interact_zones = [
        {
            "id": "repair_ho_nai", "trigger_id": "repair_ho_nai", "kind": "repair", "km_tag": "km04",
            "pos": [r2(gx), r2(GARA_Y), r2(gz)], "yaw_rad": g_yaw, "half_extents": [4.2, 9.5], "s_m": S_GARA_M,
            "label_vi": "Gara Sửa Xe Hố Nai", "label_en": "Ho Nai Coach Service Garage",
            "action_vi": "Sửa Xe 100%", "action_en": "Repair 100%",
        },
        {
            "id": "turnaround_seg02b_km04", "trigger_id": "turnaround_seg02b_km04", "kind": "turnaround", "km_tag": "km04",
            "pos": [r2(ta_x), r2(y_end), r2(ta_z)], "yaw_rad": end_yw, "radius_m": 26.0, "s_m": S_END_M,
            "label_vi": "Quay Đầu Cửa Ngõ Hố Nai", "label_en": "Ho Nai Gateway Turnaround",
            "action_vi": "Quay Đầu", "action_en": "Turn Around",
            "hint_vi": "Cuối tuyến hiện tại (Cửa Ngõ Hố Nai) — Vòng quay đầu trở lại Ngã Tư Amata",
            "hint_en": "Current route frontier (Ho Nai Gateway) — Loop back toward Amata Flyover",
        },
    ]

    return {
        "nodes": nodes, "edges": edges, "connector_out": connector_out, "bridge_spans": bridge_spans,
        "retaining_walls": retaining_walls, "junction_aprons": aprons, "scenic_roads": scenic_roads,
        "crosswalks": crosswalks, "median_breaks": median_breaks, "interact_zones": interact_zones,
        "amata_center": (am_x, GROUND_AMATA_Y, am_z, am_fx, am_fz, am_rx, am_rz),
        "gara_pos": [r2(gx), r2(GARA_Y), r2(gz)], "gara_yaw": g_yaw,
        "turn_in_ends": [(dk_end, (-am_rx, -am_rz)), (am_end, (am_rx, am_rz))],
    }


def _try_place_bldg(
    buildings: list[dict[str, Any]], bldg_obbs: list[list[tuple[float, float]]],
    road_idx: RoadClearanceIndex, cor: CorridorFrame, dem_y_fn: Any,
    footprints: dict[str, tuple[float, float]], asset: str, wx: float, wz: float,
    yaw_b: float, belt: int, rng: random.Random, min_road: float = 3.2, pad_bldg: float = 1.4, sc: float = 1.0,
) -> bool:
    bw, bd = footprints.get(asset, (10.0, 11.5))
    w_eff, d_eff = bw * sc, bd * sc
    if not road_idx.obb_clear(wx, wz, w_eff, d_eff, yaw_b, min_gap_m=min_road):
        return False
    if belt == 1 and not road_idx.obb_sidewalk_clear(wx, wz, w_eff, d_eff, yaw_b, 0.7):
        return False
    obb = obb_corners_xz(wx, wz, w_eff, d_eff, yaw_b)
    if any(obb_overlap_sat(obb, prev, pad=pad_bldg) for prev in bldg_obbs):
        return False
    sm, lm = cor.to_slat(wx, wz)
    g_vals = [float(dem_y_fn(px, pz)) for px, pz in [(wx, wz)] + obb]
    y_seat = (min(g_vals) - 0.04) if (belt == 3 or "belt3" in asset or asset.startswith("kit_toe3_")) else (max(g_vals) - 0.05)
    bldg_obbs.append(obb)
    buildings.append({
        "asset": asset, "asset_type": asset, "pos": [r2(wx), r2(y_seat), r2(wz)],
        "yaw_rad": round(wrap_pi(yaw_b), 4), "s_m": r2(sm), "lateral_m": r2(lm), "belt": belt,
        "use_detail_normal": True, "scale": [r2(sc), r2(sc), r2(sc)],
        "tint_rgb": [round(rng.uniform(0.86, 1.07), 2) for _ in range(3)], "km_tag": "km04",
    })
    return True


def build_km04_zone_enrichment(
    cor: CorridorFrame, net: dict[str, Any], road_idx: RoadClearanceIndex,
    drivable_idx: RoadClearanceIndex, buildings: list[dict[str, Any]],
    bldg_obbs: list[list[tuple[float, float]]], rev62_fol: list[dict[str, Any]],
    footprints: dict[str, tuple[float, float]], dem_y_fn: Any, rng: random.Random,
) -> None:
    """Fill NW Amata, Dong Khoi, KCN Amata gate/rear, Admin Plaza, Gara exit & Km 11.25 turnaround."""
    am_x, _, am_z, am_fx, am_fz, am_rx, am_rz = net["amata_center"]
    shops = (
        "kit_toe3_bon_nuoc_shophouse_3f", "kit_vn_bienhoa_terrace_3f_balcony", "kit_vn_bienhoa_shophouse_4f_cream",
        "kit_vn_bienhoa_shop_striped_awning", "kit_vn_tanvan_shophouse_3f_glass", "kit_vn_bienhoa_commercial_2f_corner",
        "kit_vn_house_2f_thai_roof", "kit_vn_house_3f_shutter", "kit_vn_alley_shophouse_row_a",
    )
    corners = ("kit_vn_bienhoa_commercial_2f_corner", "kit_vn_corner_house_concrete", "kit_vn_corner_cafe")
    # Strictly Belt 1-2 detailed KCN offices/factories beside gatehouse (ZERO kit_vn_belt3_*!)
    kcn_b12 = (
        "kit_vn_port_office_2f_grey", "kit_vn_westbank_yard_office", "kit_vn_kcn_factory_white_tall",
        "kit_vn_eastbank_warehouse_teal", "kit_vn_bienhoa_commercial_2f_corner", "kit_vn_kcn_warehouse_twin",
    )
    idx = 0

    # 1. Duong Dong Khoi NW (flanks +/-23m extending 15-105m BEHIND barricade r=42..268m + Belt 2 rear!)
    for r_d in (42.0, 60.0, 78.0, 96.0, 114.0, 134.0, 154.0, 174.0, 194.0, 214.0, 236.0, 258.0):
        for sgn in (-1.0, 1.0):
            wx, wz = am_x - am_rx * r_d + am_fx * (sgn * 23.0), am_z - am_rz * r_d + am_fz * (sgn * 23.0)
            asset = corners[idx % len(corners)] if r_d <= 62.0 else shops[idx % len(shops)]
            _try_place_bldg(buildings, bldg_obbs, road_idx, cor, dem_y_fn, footprints, asset, wx, wz, math.atan2(-sgn * am_fx, -sgn * am_fz), 1 if r_d < 70 else 2, rng)
            idx += 1
    for r_d, n_off in ((82.0, 50.0), (134.0, 52.0), (192.0, 52.0), (242.0, 48.0), (86.0, -50.0), (140.0, -52.0), (196.0, -52.0), (246.0, -48.0)):
        wx, wz = am_x - am_rx * r_d + am_fx * n_off, am_z - am_rz * r_d + am_fz * n_off
        _try_place_bldg(buildings, bldg_obbs, road_idx, cor, dem_y_fn, footprints, "kit_vn_belt2_neighborhood_block", wx, wz, math.atan2((-1.0 if n_off > 0 else 1.0) * am_fx, (-1.0 if n_off > 0 else 1.0) * am_fz), 2, rng, min_road=3.8)

    # 2. Cong KCN Amata SE (detailed Belt 1-2 offices/factories beside gatehouse & 15-100m behind barricade!)
    for r_d in (98.0, 128.0, 160.0, 192.0, 224.0, 254.0):
        for sgn in (1.0, -1.0):
            wx, wz = am_x + am_rx * r_d + am_fx * (sgn * 28.0), am_z + am_rz * r_d + am_fz * (sgn * 28.0)
            _try_place_bldg(buildings, bldg_obbs, road_idx, cor, dem_y_fn, footprints, kcn_b12[idx % len(kcn_b12)], wx, wz, math.atan2(-sgn * am_fx, -sgn * am_fz), 2, rng, min_road=4.0)
            idx += 1

    # 3. Clean commercial replacement right of Admin Tower & multi-sided glazed storefronts ahead of Gara Ho Nai exit!
    for sv, lat_v, asset, yaw_off in (
        (10636.0, 76.0, "kit_vn_port_office_2f_grey", -math.pi * 0.5),
        (10676.0, 74.0, "kit_vn_bienhoa_commercial_2f_corner", -math.pi * 0.5),
        (10708.0, 48.0, "kit_vn_bienhoa_commercial_2f_corner", -math.pi * 0.65),
        (11180.0, 30.0, "kit_vn_bienhoa_commercial_2f_corner", -math.pi * 0.72),
        (11206.0, 28.0, "kit_vn_corner_house_concrete", -math.pi * 0.68),
        (11232.0, 30.0, "kit_vn_corner_cafe", -math.pi * 0.65),
    ):
        wx, wz = cor.xz(sv, lat_v)
        _try_place_bldg(buildings, bldg_obbs, road_idx, cor, dem_y_fn, footprints, asset, wx, wz, wrap_pi(cor.yaw_at(sv) + yaw_off), 1 if lat_v < 42 else 2, rng, min_road=3.4)

    # 4. NW Amata 300m Fill (10650..11050 W), Park Rear, East KCN & Km 11.25 Turnaround + Trang Bom Frontier!
    grid_zones = (
        ((10650, 11045, 24), (-32.0, -64.0, -96.0), -1),      # NW Amata Belt 1-2 (eliminates 300m desert!)
        ((10665, 11035, 44), (-136.0,), -1),                  # NW Amata Belt 3 (>=115m from drivable roads!)
        ((10345, 10545, 34), (96.0, 134.0), 1),               # Rear urban/KCN backdrop behind green Cong Vien Amata
        ((10715, 10960, 30), (54.0, 92.0, 136.0), 1),         # East KCN Amata north of Admin Plaza
        ((10980, 11175, 28), (64.0, 100.0, 140.0), 1),        # Behind Gara Sua Xe Ho Nai East
        ((11155, 11385, 24), (-40.0, -76.0, -118.0), -1),     # Km 11.25 Turnaround & Trang Bom cont West!
        ((11160, 11385, 24), (40.0, 76.0, 118.0), 1),         # Km 11.25 Turnaround & Trang Bom cont East!
    )
    for (s0, s1, st), lats, side_sgn in grid_zones:
        for sv in range(s0, s1 + 1, st):
            for lat_v in lats:
                wx, wz = cor.xz(float(sv), lat_v)
                yaw_in = wrap_pi(cor.yaw_at(float(sv)) + (math.pi * 0.5 if side_sgn < 0 else -math.pi * 0.5))
                alat = abs(lat_v)
                driv_d = drivable_idx.min_clearance(wx, wz)
                if alat >= 115.0 and driv_d >= 115.0:
                    asset = "kit_vn_belt3_cluster_urban" if (idx % 2 == 0) else "kit_vn_belt2_neighborhood_block"
                    belt = 3
                elif alat >= 74.0:
                    asset = "kit_vn_belt2_neighborhood_block" if (idx % 2 == 0) else (kcn_b12[idx % len(kcn_b12)] if side_sgn > 0 and sv < 10980 else shops[idx % len(shops)])
                    belt = 2
                else:
                    asset = shops[idx % len(shops)]
                    belt = 1 if alat < 42.0 else 2
                if _try_place_bldg(buildings, bldg_obbs, road_idx, cor, dem_y_fn, footprints, asset, wx, wz, yaw_in, belt, rng, min_road=3.6):
                    idx += 1

    # 5. Lush backdrop groves behind Cong Vien Amata, Dong Khoi/KCN barricades & Km 11.25 Turnaround!
    grove_obbs: list[list[tuple[float, float]]] = []
    grove_specs = [
        (cor.xz(10410.0, 72.0), "forest_vn_hill_grove"), (cor.xz(10485.0, 78.0), "forest_vn_bamboo_grove"),
        (cor.xz(10530.0, 62.0), "forest_vn_hill_grove"), (cor.xz(10735.0, -76.0), "forest_vn_bamboo_grove"),
        (cor.xz(10865.0, -80.0), "forest_vn_hill_grove"), (cor.xz(10980.0, -78.0), "forest_vn_bamboo_grove"),
        (cor.xz(11185.0, -56.0), "forest_vn_bamboo_grove"), (cor.xz(11260.0, -64.0), "forest_vn_hill_grove"),
        (cor.xz(11335.0, -58.0), "forest_vn_bamboo_grove"), (cor.xz(11395.0, -42.0), "forest_vn_hill_grove"),
        (cor.xz(11195.0, 62.0), "forest_vn_bamboo_grove"), (cor.xz(11265.0, 64.0), "forest_vn_hill_grove"),
        (cor.xz(11340.0, 58.0), "forest_vn_bamboo_grove"), (cor.xz(11395.0, 44.0), "forest_vn_hill_grove"),
        ((am_x - am_rx * 228.0 + am_fx * 28.0, am_z - am_rz * 228.0 + am_fz * 28.0), "forest_vn_hill_grove"),
        ((am_x - am_rx * 238.0 - am_fx * 28.0, am_z - am_rz * 238.0 - am_fz * 28.0), "forest_vn_bamboo_grove"),
        ((am_x + am_rx * 224.0 + am_fx * 30.0, am_z + am_rz * 224.0 + am_fz * 30.0), "forest_vn_hill_grove"),
        ((am_x + am_rx * 234.0 - am_fx * 30.0, am_z + am_rz * 234.0 - am_fz * 30.0), "forest_vn_bamboo_grove"),
    ]
    for (wx, wz), asset in grove_specs:
        gw, gd = footprints.get(asset, (14.0, 10.0))
        yw = round(rng.uniform(-math.pi, math.pi), 3)
        obb = obb_corners_xz(wx, wz, gw, gd, yw)
        if not road_idx.obb_clear(wx, wz, gw, gd, yw, min_gap_m=4.0) or any(obb_overlap_sat(obb, prev, pad=2.5) for prev in bldg_obbs + grove_obbs):
            continue
        grove_obbs.append(obb)
        sm, lm = cor.to_slat(wx, wz)
        rev62_fol.append({
            "asset": asset, "asset_type": asset, "pos": [r2(wx), r2(float(dem_y_fn(wx, wz)) - 0.12), r2(wz)],
            "yaw_rad": yw, "tilt_x_deg": 0.0, "tilt_z_deg": 0.0, "scale": [1.0, 1.0, 1.0],
            "tint_rgb": [round(rng.uniform(0.84, 1.02), 2), round(rng.uniform(0.92, 1.08), 2), round(rng.uniform(0.78, 0.94), 2)],
            "s_m": r2(sm), "lateral_m": r2(lm), "km_tag": "km04",
        })


def orient_facades_km04(
    buildings: list[dict[str, Any]], cor: CorridorFrame, net: dict[str, Any],
    drivable_idx: RoadClearanceIndex, footprints: dict[str, tuple[float, float]],
) -> int:
    """Enforce 0 Belt-3 monoliths <110m from roads, replace blank sightline walls & aim +Z toward roads."""
    am_x, _, am_z, am_fx, am_fz, am_rx, am_rz = net["amata_center"]
    b2_alts = ("kit_vn_belt2_neighborhood_block", "kit_vn_port_office_2f_grey", "kit_vn_eastbank_warehouse_teal", "kit_vn_bienhoa_commercial_2f_corner")
    fixed = 0
    for idx, b in enumerate(buildings):
        bx, _, bz = (float(v) for v in b["pos"])
        yw, asset = float(b.get("yaw_rad", 0.0)), str(b.get("asset") or "")
        sm, lm = cor.to_slat(bx, bz)
        # 1. Hard guard: ZERO kit_vn_belt3_* within < 112 m of ANY drivable road edge!
        if "belt3" in asset and drivable_idx.min_clearance(bx, bz) < 112.0:
            alt = b2_alts[idx % len(b2_alts)]
            b["asset"] = b["asset_type"] = alt
            b["belt"] = 2
            b["scale"] = [0.95, 0.95, 0.95]
            asset = alt
            fixed += 1
        # 2. Replace lone blue tin garage near Admin Tower or blank narrow shophouse at Gara exit!
        if 10605.0 <= sm <= 10725.0 and 24.0 <= lm <= 90.0 and asset in ("kit_vn_blue_tin_garage_shop", "kit_vn_alley_shophouse_row_b"):
            b["asset"] = b["asset_type"] = "kit_vn_port_office_2f_grey" if lm > 62.0 else "kit_vn_bienhoa_commercial_2f_corner"
            b["scale"] = [1.0, 1.0, 1.0]
            fixed += 1
        if 11160.0 <= sm <= 11235.0 and 16.0 <= lm <= 52.0 and asset in ("kit_toe3_kcn_factory_wall_gate", "kit_vn_tanvan_shophouse_3f_glass"):
            b["asset"] = b["asset_type"] = "kit_vn_bienhoa_commercial_2f_corner" if (idx % 2 == 0) else "kit_vn_corner_house_concrete"
            b["scale"] = [1.0, 1.0, 1.0]
            fixed += 1
        # 3. Orient front +Z facade cleanly toward the nearest adjacent road/boulevard/plaza!
        dist_am = math.hypot(bx - am_x, bz - am_z)
        if abs(sm - S_AMATA_M) <= 44.0 and abs(lm) >= 34.0:
            # Facing perpendicular cross-boulevard (Dong Khoi NW or Cong KCN Amata SE)
            sgn_n = 1.0 if ((bx - am_x) * am_fx + (bz - am_z) * am_fz) >= 0.0 else -1.0
            vx, vz = -sgn_n * am_fx, -sgn_n * am_fz
        elif dist_am <= 110.0:
            vx, vz = am_x - bx, am_z - bz
            if asset == "kit_vn_kcn_showroom_white_blue" and dist_am <= 95.0:
                b["asset"] = b["asset_type"] = "kit_vn_bienhoa_commercial_2f_corner"
                b["yaw_rad"], b["scale"] = round(wrap_pi(math.atan2(vx, vz)), 4), [1.05, 1.05, 1.05]
                fixed += 1
                continue
        elif int(b.get("belt", 1)) <= 2:
            cx, cz = cor.xz(clamp(sm, S_KM04_START_M, S_END_M), 0.0)
            vx, vz = cx - bx, cz - bz
        else:
            continue
        if math.sin(yw) * vx + math.cos(yw) * vz < 0.0:
            b["yaw_rad"] = round(wrap_pi(yw + math.pi), 4)
            fixed += 1
    return fixed


def filter_foliage_canopy_clear_km04(foliage: list[dict[str, Any]], bldg_obbs: list[list[tuple[float, float]]]) -> list[dict[str, Any]]:
    """Enforce >=5.0m trunk-to-building-wall clearance for every Km 04 tree/palm (0 balcony clips!)."""
    kept: list[dict[str, Any]] = []
    for f in foliage:
        asset = str(f.get("asset") or "")
        if asset in ("forest_vn_hill_grove", "forest_vn_bamboo_grove", "kit_vn_riverbank_treeline_grove"):
            kept.append(f)
            continue
        fx, _, fz = (float(v) for v in f["pos"])
        pad = 2.0 if asset.startswith("shrub_") else 5.0
        if not any(obb_overlap_sat(obb_corners_xz(fx, fz, 1.2, 1.2, 0.0), b_obb, pad=pad) for b_obb in bldg_obbs):
            kept.append(f)
    return kept
