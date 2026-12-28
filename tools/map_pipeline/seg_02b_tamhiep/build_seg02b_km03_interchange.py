#!/usr/bin/env python3
"""2-Level Tam Hiep Interchange, Mainline, Suoi Linh Bridge & Frontier Network Builder (Km 03).

Builds the drivable road graph, underpass spec, zero-overlap bell-mouth junction aprons,
Cau Suoi Linh bridge & stream polygon, scenic side roads, crosswalks, median breaks, and
live interactive zones for seg_02b_tamhiep_daugiay (s = 8,000.0 -> 9,650.0 m).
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

from corridor_kit.clearance import (
    FacadeDiversityTracker, RoadClearanceIndex, obb_corners_xz, obb_overlap_sat, point_in_polygon_xz,
)
from corridor_kit.geometry import CorridorFrame, VerticalProfile, clamp, r2, r3, smoothstep, wrap_pi
from v024_seg01_seamless.junction_builder import (
    build_bell_mouth_apron,
    build_parallel_apron_splice,
    sample_edge_3d,
    trim_branch_against_parent,
)

SECTOR_ID = "seg_02b_tamhiep_daugiay"
S_START_M, S_END_M, SEG_LEN_M = 8000.0, 9650.0, 1650.0
CONNECTOR_IN: dict[str, Any] = {
    "node_id": "n_ml_8000", "edge_id": "ml_ql1a_bh_km02", "s_m": 8000.0,
    "pos": [5611.784, 16.200, -5244.295], "tangent": [0.2102, 0.0, -0.9777],
    "yaw_rad": -0.2117, "yaw_deg": -12.13, "profile": "express_6lane", "width_m": 22.6,
}

S_VHP_JCT_M, S_BXDN_M = 8240.0, 8814.0
S_UP_START_M, S_ROOF_START_M, S_TAMHIEP_M, S_ROOF_END_M, S_UP_END_M = 9050.0, 9225.0, 9270.0, 9315.0, 9470.0
S_FUEL_SL_M, S_BRIDGE_START_M, S_BRIDGE_END_M, S_HVL_M = 9415.0, 9532.0, 9564.0, 9600.0
MAIN_W, TUNNEL_W = 22.6, 16.4
SURFACE_TH_Y, TUNNEL_FLOOR_Y, WATER_Y_M = 17.00, 11.15, 10.60
R_RING_CENTER, RING_W, FRONTAGE_LAT, FRONTAGE_W, FUEL_LANE_LAT = 24.5, 11.2, 16.5, 7.4, 31.4

SURFACE_PROFILE = VerticalProfile.from_knots([
    (7800.0, 15.80), (8000.0, 16.20), (8500.0, 16.75), (9050.0, 17.00),
    (9225.0, 17.00), (9315.0, 17.00), (9470.0, 17.00),
    (9480.0, 16.82), (9492.0, 16.36), (9508.0, 15.62), (9522.0, 15.02),
    (9532.0, 14.80), (9564.0, 14.80), (9650.0, 14.60), (9950.0, 14.20),
])


def y_surface(s_m: float) -> float:
    return SURFACE_PROFILE.y_at(s_m)


def _trapezoidal_ease(s_m: float, s0: float, s1: float, y0: float, y1: float, trans_m: float = 25.0) -> float:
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


def y_mainline(s_m: float) -> float:
    """Mainline vertical profile: tracks y_surface except inside Ham Chui Tam Hiep (9,050..9,470 m)."""
    if s_m <= S_UP_START_M or s_m >= S_UP_END_M:
        return y_surface(s_m)
    if s_m < S_ROOF_START_M:
        return _trapezoidal_ease(s_m, S_UP_START_M, S_ROOF_START_M, y_surface(S_UP_START_M), TUNNEL_FLOOR_Y, 25.0)
    if s_m <= S_ROOF_END_M:
        return TUNNEL_FLOOR_Y
    return _trapezoidal_ease(s_m, S_ROOF_END_M, S_UP_END_M, TUNNEL_FLOOR_Y, y_surface(S_UP_END_M), 25.0)


def mainline_width_at(s_m: float) -> float:
    """Smooth carriageway width taper 22.6 m -> 16.4 m through underpass trough -> 22.6 m."""
    if s_m <= 9015.0 or s_m >= 9488.0:
        return MAIN_W
    if s_m < S_UP_START_M:
        return MAIN_W + (TUNNEL_W - MAIN_W) * smoothstep(9015.0, S_UP_START_M, s_m)
    if s_m <= S_UP_END_M:
        return TUNNEL_W
    return TUNNEL_W + (MAIN_W - TUNNEL_W) * smoothstep(S_UP_END_M, 9488.0, s_m)


def build_km03_corridor(geo_km03: dict[str, Any]) -> CorridorFrame:
    """Build exact 1,650 m curved QL.1A CorridorFrame stitched flush to n_ml_8000 (min_R >= 300 m)."""
    SURFACE_PROFILE.verify_join_dy(S_START_M, CONNECTOR_IN["pos"][1], tol=0.001)
    return CorridorFrame.from_real_geo_extension(
        prefix_cps=[], geo_km=geo_km03, connector_in=CONNECTOR_IN, target_len_m=SEG_LEN_M,
        y_fn=y_surface, lock_straight_m=60.0, smooth_passes=40, cp_step_m=25.0,
        width_m=MAIN_W, step_m=2.0, s_start=S_START_M, heading_probe_idx=5,
    )


def _mk_node(nid: str, pt: list[float], kind: str) -> dict[str, Any]:
    return {"id": nid, "pos": [r3(pt[0]), r3(pt[1]), r3(pt[2])], "kind": kind, "sector_id": SECTOR_ID}


def _cp5(cor: CorridorFrame, s_m: float, lat_m: float = 0.0, y_ovr: float | None = None, w_ovr: float | None = None) -> list[float]:
    x, ys, z, _, _, rx, rz = cor.frame_at(s_m)
    yv = ys if y_ovr is None else float(y_ovr)
    base = [r3(x + rx * lat_m), r3(yv), r3(z + rz * lat_m), 0.0]
    return base + [r2(w_ovr)] if w_ovr is not None else base


def _ring_pt(cx: float, cz: float, fx: float, fz: float, rx: float, rz: float, radius: float, deg: float) -> list[float]:
    rad = math.radians(deg)
    ca, sa = math.cos(rad), math.sin(rad)
    return [r3(cx + radius * (ca * rx + sa * fx)), r3(SURFACE_TH_Y), r3(cz + radius * (ca * rz + sa * fz)), 0.0]


def _mk_edge(
    eid: str, n_from: str, n_to: str, prof: str, lf: int, lr: int, width: float, spd: int,
    zone: str, s0: float, cps: list[list[float]], **extra: Any,
) -> dict[str, Any]:
    d: dict[str, Any] = {
        "id": eid, "from": n_from, "to": n_to, "profile": prof, "lanes_fwd": lf, "lanes_rev": lr,
        "width_m": width, "speed_limit_kmh": spd, "bridge": False, "is_mainline": False,
        "zone_id": zone, "s_start_m": s0, "control_points": cps,
    }
    d.update(extra)
    return d


def build_interchange_and_network(cor: CorridorFrame) -> dict[str, Any]:
    """Assemble all 12 drivable edges, underpass spec, bridge/river, 14 aprons, scenic roads & POIs."""
    s_ml_a = sorted({
        *[float(s) for s in range(8000, 9001, 25)], 9015.0, 9032.0, 9050.0,
        *[9050.0 + 12.5 * k for k in range(1, 14)],
        9225.0, 9240.0, 9255.0, 9270.0, 9285.0, 9300.0, 9315.0,
        *[9315.0 + 12.5 * k for k in range(1, 12)],
        9470.0, 9480.0, 9488.0, 9502.0, 9518.0, 9532.0,
    })
    ml_a_cps = [_cp5(cor, sv, 0.0, y_mainline(sv), mainline_width_at(sv)) for sv in s_ml_a]
    ml_a_cps[0] = [CONNECTOR_IN["pos"][0], CONNECTOR_IN["pos"][1], CONNECTOR_IN["pos"][2], 0.0, MAIN_W]
    e_ml_a = _mk_edge(
        "ml_ql1a_km03", "n_ml_8000", "n_br_suoilinh_s", "express_6lane", 3, 3, MAIN_W, 60,
        "ben_xe_dong_nai", S_START_M, ml_a_cps, outer_jersey=False, median_mesh_fence=True,
        is_mainline=True, s_end_m=S_BRIDGE_START_M,
    )

    br_cps = [_cp5(cor, sv, 0.0, 14.80, MAIN_W) for sv in (9532.0, 9540.0, 9548.0, 9556.0, 9564.0)]
    br_cps[0] = list(ml_a_cps[-1])
    e_bridge = _mk_edge(
        "ml_cau_suoi_linh", "n_br_suoilinh_s", "n_br_suoilinh_n", "express_6lane", 3, 3, MAIN_W, 60,
        "cau_suoi_linh", S_BRIDGE_START_M, br_cps, outer_jersey=False, median_mesh_fence=False,
        bridge=True, is_mainline=True, s_end_m=S_BRIDGE_END_M,
    )

    ml_n_cps = [_cp5(cor, sv, 0.0, y_mainline(sv), MAIN_W) for sv in (9564.0, 9574.0, 9590.0, 9608.0, 9626.0, 9638.0, 9650.0)]
    ml_n_cps[0] = list(br_cps[-1])
    e_ml_n = _mk_edge(
        "ml_ql1a_km03_north", "n_br_suoilinh_n", "n_ml_9650", "express_6lane", 3, 3, MAIN_W, 60,
        "cau_suoi_linh", S_BRIDGE_END_M, ml_n_cps, outer_jersey=False, median_mesh_fence=True,
        is_mainline=True, s_end_m=S_END_M,
    )

    th_x, _, th_z, th_fx, th_fz, th_rx, th_rz = cor.frame_at(S_TAMHIEP_M)
    underpasses = [{
        "id": "underpass_tam_hiep", "edge_id": "ml_ql1a_km03",
        "s_start_m": 1050.0, "s_end_m": 1470.0, "roof_s_start_m": 1225.0, "roof_s_end_m": 1315.0,
        "surface_y_m": SURFACE_TH_Y, "clearance_m": 5.05, "width_m": TUNNEL_W,
        "wall_thickness_m": 0.75, "parapet_h_m": 1.05, "roof_thickness_m": 0.85, "ceiling_lights": True,
    }]

    # 360-deg CCW Roundabout Ring (72 CPs every 5 deg -> min_R >= 24.1 m, closes at South -90 deg)
    ring_cps = [_ring_pt(th_x, th_z, th_fx, th_fz, th_rx, th_rz, R_RING_CENTER, -90.0 + k * 5.0) for k in range(73)]
    ring_cps[-1] = list(ring_cps[0])
    e_ring = _mk_edge(
        "sr_tamhiep_roundabout_ring", "n_th_ring_s", "n_th_ring_s", "turnaround_loop", 2, 0, RING_W, 30,
        "ham_chui_tam_hiep", S_TAMHIEP_M, ring_cps, outer_shoulder="brick", sidewalk_side="right",
    )

    def _south_ramp(side: float, eid: str, sw: str) -> dict[str, Any]:
        pts = [_cp5(cor, sv, side * lv, y_surface(sv)) for sv, lv in (
            (8935.0, 9.5), (8955.0, 12.2), (8978.0, 14.8), (9002.0, 16.1), (9028.0, FRONTAGE_LAT),
        )] + [_cp5(cor, sv, side * FRONTAGE_LAT, y_surface(sv)) for sv in (
            9055.0, 9085.0, 9115.0, 9145.0, 9175.0, 9205.0, 9225.0, 9238.0, 9250.0,
        )]
        return _mk_edge(eid, f"n_{eid}_s", f"n_{eid}_n", "frontage_2lane", 2, 0, FRONTAGE_W, 40,
                        "ham_chui_tam_hiep", 8935.0, pts, outer_shoulder="brick", sidewalk_side=sw)

    def _north_ramp(side: float, eid: str, sw: str) -> dict[str, Any]:
        pts = [_cp5(cor, sv, side * FRONTAGE_LAT, y_surface(sv)) for sv in (
            9290.0, 9302.0, 9318.0, 9342.0, 9368.0, 9394.0, 9420.0, 9446.0, 9468.0,
        )] + [_cp5(cor, sv, side * lv, y_surface(sv)) for sv, lv in (
            (9484.0, 15.6), (9496.0, 14.0), (9508.0, 11.8), (9520.0, 9.2),
        )]
        return _mk_edge(eid, f"n_{eid}_s", f"n_{eid}_n", "frontage_2lane", 2, 0, FRONTAGE_W, 40,
                        "ham_chui_tam_hiep", 9290.0, pts, outer_shoulder="brick", sidewalk_side=sw)

    e_front_e = _south_ramp(1.0, "sr_tamhiep_frontage_e", "right")
    e_front_w = _south_ramp(-1.0, "sr_tamhiep_frontage_w", "left")
    e_exit_e = _north_ramp(1.0, "sr_tamhiep_exit_e", "right")
    e_exit_w = _north_ramp(-1.0, "sr_tamhiep_exit_w", "left")

    e_pvt_w = _mk_edge(
        "sr_pham_van_thuan_w", "n_pvt_ring", "n_pvt_end", "side_road", 2, 2, 14.0, 40, "ham_chui_tam_hiep",
        S_TAMHIEP_M, [_ring_pt(th_x, th_z, th_fx, th_fz, th_rx, th_rz, r_v, 180.0) for r_v in (24.5, 30.5, 38.0, 48.0, 60.0, 74.0, 88.0)],
        outer_shoulder="brick", sidewalk_side="both",
    )
    e_bvh_se = _mk_edge(
        "sr_bui_van_hoa_se", "n_bvh_ring", "n_bvh_end", "side_road", 2, 2, 14.0, 40, "ham_chui_tam_hiep",
        S_TAMHIEP_M, [_ring_pt(th_x, th_z, th_fx, th_fz, th_rx, th_rz, r_v, ang) for r_v, ang in (
            (24.5, 0.0), (31.0, 0.0), (39.0, -2.0), (50.0, -6.0), (62.0, -11.0), (75.0, -15.0), (88.0, -18.0)
        )], outer_shoulder="brick", sidewalk_side="both",
    )

    y_fuel = y_surface(S_FUEL_SL_M)
    fuel_cps = [_cp5(cor, sv, lv, y_fuel if 9386.0 <= sv <= 9444.0 else y_surface(sv)) for sv, lv in (
        (9344.0, FRONTAGE_LAT), (9358.0, 19.5), (9372.0, 24.5), (9386.0, 29.2),
        (9400.0, FUEL_LANE_LAT), (9415.0, FUEL_LANE_LAT), (9430.0, FUEL_LANE_LAT),
        (9444.0, 29.2), (9458.0, 24.5), (9472.0, 19.5), (9486.0, FRONTAGE_LAT),
    )]
    e_fuel = _mk_edge(
        "apron_suoi_linh_fuel_e", "n_fuel_sl_in", "n_fuel_sl_out", "plaza_apron", 1, 0, 7.4, 20,
        "tram_xang_suoi_linh", 9344.0, fuel_cps, outer_shoulder="brick", sidewalk_side="none",
    )

    y_end = y_surface(S_END_M)
    r_ta, s_ta_c = 24.5, 9672.0
    ta_cps = (
        [_cp5(cor, sv, lv, y_surface(sv) if sv < 9650.0 else y_end) for sv, lv in (
            (9635.0, 11.0), (9643.0, 15.5), (9651.0, 20.0), (9658.5, 22.8), (9665.5, 24.2))]
        + [_cp5(cor, s_ta_c + r_ta * math.cos(math.radians(d)), r_ta * math.sin(math.radians(d)), y_end)
           for d in range(90, -91, -15)]
        + [_cp5(cor, sv, lv, y_surface(sv) if sv < 9650.0 else y_end) for sv, lv in (
            (9665.5, -24.2), (9658.5, -22.8), (9651.0, -20.0), (9643.0, -15.5), (9635.0, -11.0))]
    )
    e_turnaround = _mk_edge(
        "km03_seg02b_turnaround_loop", "n_ta_seg02b_in", "n_ta_seg02b_out", "turnaround_loop", 1, 0, 13.0, 25,
        "cau_suoi_linh", 9635.0, ta_cps, outer_shoulder="gravel", sidewalk_side="both",
    )

    # Trim ALL 14 branch mouths outside parent carriageways & emit zero-overlap aprons
    aprons: list[dict[str, Any]] = []
    for e_r, tag in ((e_front_e, "frontage_e"), (e_front_w, "frontage_w")):
        att = trim_branch_against_parent(e_r, e_ml_a, "start", setback_m=0.35, match_grade_dist_m=22.0, extra_mouth_setback_m=1.0)
        aprons.append(build_bell_mouth_apron(
            f"apron_th_{tag}_ql1a", e_ml_a, att, radius_m=8.0, span_back_m=9.0, span_fwd_m=6.0,
            material="asphalt", emit_curbs=False, snap_parent_step_m=0.0, s_min_clamp=920.0, s_max_clamp=1004.0,
        ))
    for e_r, tag in ((e_exit_e, "exit_e"), (e_exit_w, "exit_w")):
        att = trim_branch_against_parent(e_r, e_ml_a, "end", setback_m=0.35, match_grade_dist_m=22.0, extra_mouth_setback_m=1.0)
        aprons.append(build_bell_mouth_apron(
            f"apron_th_{tag}_ql1a", e_ml_a, att, radius_m=7.0, span_back_m=6.0, span_fwd_m=6.0,
            material="asphalt", emit_curbs=False, snap_parent_step_m=0.0, s_min_clamp=1490.0, s_max_clamp=1530.5,
        ))
    for br_edge, w_end, ap_id, rad_m, s_cl in (
        (e_front_e, "end", "apron_th_ring_frontage_e", 4.2, (5.0, 26.0)),
        (e_bvh_se, "start", "apron_th_ring_bui_van_hoa", 3.5, (28.0, 50.0)),
        (e_exit_e, "start", "apron_th_ring_exit_e", 4.2, (52.0, 74.0)),
        (e_exit_w, "start", "apron_th_ring_exit_w", 4.2, (80.0, 102.0)),
        (e_pvt_w, "start", "apron_th_ring_pham_van_thuan", 3.5, (104.0, 126.0)),
        (e_front_w, "end", "apron_th_ring_frontage_w", 4.2, (128.0, 149.0)),
    ):
        att = trim_branch_against_parent(br_edge, e_ring, w_end, setback_m=0.30, match_grade_dist_m=16.0, extra_mouth_setback_m=1.0)
        aprons.append(build_bell_mouth_apron(
            ap_id, e_ring, att, radius_m=rad_m, span_back_m=rad_m, span_fwd_m=rad_m,
            material="asphalt", emit_curbs=False, snap_parent_step_m=0.0, s_min_clamp=s_cl[0], s_max_clamp=s_cl[1],
        ))
    fuel_aprons, _, _ = build_parallel_apron_splice(
        "apron_suoi_linh_fuel", e_exit_e, e_fuel, material="yard_concrete",
        setback_m=0.30, match_grade_dist_m=18.0, entry_flare_m=7.5, exit_flare_m=7.5,
        emit_curbs=False, extra_in_setback_m=0.8, extra_out_setback_m=0.8,
    )
    aprons.extend(fuel_aprons)
    for w_end, suf in (("start", "in"), ("end", "out")):
        att = trim_branch_against_parent(e_turnaround, e_ml_n, w_end, setback_m=0.25, match_grade_dist_m=22.0)
        aprons.append(build_bell_mouth_apron(
            f"apron_seg02b_km03_turnaround_{suf}", e_ml_n, att, radius_m=12.0, span_back_m=14.0, span_fwd_m=4.0,
            material="asphalt", emit_curbs=False, snap_parent_step_m=0.0, s_min_clamp=56.0, s_max_clamp=85.8,
        ))

    edges = [
        e_ml_a, e_bridge, e_ml_n, e_ring, e_front_e, e_front_w,
        e_exit_e, e_exit_w, e_pvt_w, e_bvh_se, e_fuel, e_turnaround,
    ]
    nodes = [
        _mk_node("n_ml_8000", ml_a_cps[0], "waypoint"),
        _mk_node("n_br_suoilinh_s", br_cps[0], "waypoint"),
        _mk_node("n_br_suoilinh_n", br_cps[-1], "waypoint"),
        _mk_node("n_ml_9650", ml_n_cps[-1], "waypoint"),
        _mk_node("n_th_ring_s", ring_cps[0], "roundabout"),
    ]
    for e_b, k0, k1 in (
        (e_front_e, "junction", "roundabout"), (e_front_w, "junction", "roundabout"),
        (e_exit_e, "roundabout", "junction"), (e_exit_w, "roundabout", "junction"),
        (e_pvt_w, "roundabout", "waypoint"), (e_bvh_se, "roundabout", "waypoint"),
        (e_fuel, "fuel", "fuel"), (e_turnaround, "turnaround", "turnaround"),
    ):
        nodes.append(_mk_node(e_b["from"], e_b["control_points"][0], k0))
        nodes.append(_mk_node(e_b["to"], e_b["control_points"][-1], k1))

    end_pts = sample_edge_3d(e_ml_n, step_m=2.0)[-1]
    end_yw = round(math.atan2(-end_pts[3], -end_pts[5]), 4)
    connector_out = {
        "node_id": "n_ml_9650", "edge_id": "ml_ql1a_km03_north", "s_m": S_END_M,
        "pos": [r3(end_pts[0]), r3(end_pts[1]), r3(end_pts[2])],
        "tangent": [round(end_pts[3], 4), 0.0, round(end_pts[5], 4)],
        "yaw_rad": end_yw, "yaw_deg": r2(math.degrees(end_yw)), "profile": "express_6lane", "width_m": MAIN_W,
    }

    bridge_spans = [{
        "id": "bridge_cau_suoi_linh", "name": "Cầu Suối Linh", "edge_id": "ml_cau_suoi_linh",
        "s_start_m": 0.0, "s_end_m": 32.0, "span_count": 1, "deck_width_m": MAIN_W, "water_y_m": WATER_Y_M,
        "glb_path": "", "emit_procedural_deck": True, "emit_procedural_piers": False, "emit_procedural_rails": True,
        "smooth_curved_box_girder": True, "girder_depth_m": 1.65, "emit_curved_parapets": True,
        "emit_center_divider": True, "emit_abutment_walls": True,
    }]

    st_lats = (-230.0, -170.0, -110.0, -55.0, -18.0, 0.0, 18.0, 55.0, 110.0, 170.0, 230.0)
    st_s_c = (9556.0, 9553.0, 9549.0, 9548.0, 9548.0, 9548.0, 9548.0, 9547.0, 9543.0, 9538.0, 9534.0)
    st_hw = (9.5, 10.5, 11.5, 11.5, 11.2, 11.0, 11.2, 11.5, 12.0, 12.5, 13.0)
    river_polygons = [{
        "id": "suoi_linh_stream", "name": "Suối Linh", "water_y_m": WATER_Y_M, "tint": "alluvial",
        "points_xz": ([list(map(r2, cor.xz(sc - hw, lm))) for sc, hw, lm in zip(st_s_c, st_hw, st_lats)]
                      + [list(map(r2, cor.xz(sc + hw, lm))) for sc, hw, lm in zip(reversed(st_s_c), reversed(st_hw), reversed(st_lats))]),
    }]

    def _scenic(sid: str, kind: str, w: float, sw: bool, pts_slat: list[tuple[float, float]]) -> dict[str, Any]:
        return {"id": sid, "kind": kind, "width_m": w, "sidewalks": sw,
                "points_xyz": [[r2(cor.xz(sv, lv)[0]), r2(y_surface(sv)), r2(cor.xz(sv, lv)[1])] for sv, lv in pts_slat]}

    pvt_end, bvh_end = e_pvt_w["control_points"][-1], e_bvh_se["control_points"][-1]
    bdx, bdz = bvh_end[0] - e_bvh_se["control_points"][-2][0], bvh_end[2] - e_bvh_se["control_points"][-2][2]
    bdl = math.hypot(bdx, bdz) or 1.0
    bux, buz = bdx / bdl, bdz / bdl

    scenic_roads = [
        _scenic("scenic_vhp_west_s8240", "collector_asphalt", 10.0, True, [(S_VHP_JCT_M, -15.5), (S_VHP_JCT_M, -65.0), (S_VHP_JCT_M + 10.0, -125.0), (S_VHP_JCT_M + 24.0, -195.0)]),
        _scenic("scenic_duong13a_east_s8240", "collector_asphalt", 10.0, True, [(S_VHP_JCT_M, 15.5), (S_VHP_JCT_M, 75.0), (S_VHP_JCT_M - 6.0, 145.0), (S_VHP_JCT_M - 10.0, 200.0)]),
        _scenic("scenic_song_hanh_anbinh_w", "collector_asphalt", 8.5, True, [(8005.0, -28.0), (8240.0, -28.0), (8450.0, -28.0), (8660.0, -28.0), (8750.0, -28.0)]),
        _scenic("scenic_duong19a_east_s8450", "collector_asphalt", 9.0, False, [(8450.0, 16.0), (8450.0, 80.0), (8450.0, 165.0)]),
        _scenic("scenic_vhp_bxdn_collector_w", "collector_asphalt", 10.0, True, [(8740.0, -76.0), (8814.0, -76.0), (8900.0, -76.0), (8980.0, -78.0)]),
        _scenic("scenic_bxdn_entry_w", "collector_asphalt", 12.0, True, [(S_BXDN_M, -15.5), (S_BXDN_M, -32.0)]),
        {"id": "scenic_pham_van_thuan_ext_w", "kind": "arterial_4lane", "width_m": 14.0, "sidewalks": True,
         "points_xyz": [[r2(pvt_end[0] - th_rx * d), r2(SURFACE_TH_Y), r2(pvt_end[2] - th_rz * d)] for d in (0.5, 45.0, 95.0, 150.0, 195.0)]},
        {"id": "scenic_bui_van_hoa_ext_se", "kind": "arterial_4lane", "width_m": 14.0, "sidewalks": True,
         "points_xyz": [[r2(bvh_end[0] + bux * d), r2(SURFACE_TH_Y), r2(bvh_end[2] + buz * d)] for d in (0.5, 45.0, 95.0, 150.0, 195.0)]},
        _scenic("scenic_ho_van_leo_e_s9600", "collector_asphalt", 9.0, True, [(S_HVL_M, 15.5), (S_HVL_M, 75.0), (S_HVL_M + 8.0, 145.0), (S_HVL_M + 14.0, 195.0)]),
        _scenic("scenic_le_nguyen_dat_w_s9600", "alley_concrete", 6.5, False, [(S_HVL_M, -15.5), (S_HVL_M, -75.0), (S_HVL_M - 6.0, -145.0), (S_HVL_M - 10.0, -185.0)]),
        _scenic("scenic_ql1a_amata_cont", "arterial_4lane", 22.0, False, [(9708.0, 0.0), (9780.0, 0.0), (9860.0, 0.0), (9940.0, 0.0)]),
    ]

    crosswalks = [{"s_m": sv, "width_m": MAIN_W, "length_m": 3.4, "skip_median": True} for sv in (8226.0, 8254.0, 8800.0, 8828.0)]
    median_breaks = [{"s_start_m": a, "s_end_m": b} for a, b in (
        (8220.0, 8260.0), (8794.0, 8834.0), (8945.0, 8988.0), (9486.0, 9522.0), (9626.0, 9650.0),
    )]

    fx, fz = cor.xz(S_FUEL_SL_M, FUEL_LANE_LAT)
    ta_x, ta_z = cor.xz(s_ta_c, 0.0)
    interact_zones = [
        {
            "id": "fuel_suoi_linh", "trigger_id": "fuel_suoi_linh", "kind": "fuel",
            "pos": [r2(fx), r2(y_fuel), r2(fz)], "yaw_rad": round(cor.yaw_at(S_FUEL_SL_M), 4),
            "half_extents": [4.0, 9.5], "s_m": S_FUEL_SL_M,
            "label_vi": "Trạm Xăng Dầu Suối Linh", "label_en": "Suoi Linh Fuel Station",
            "action_vi": "Đổ Đầy Dầu Diesel", "action_en": "Refuel Diesel",
        },
        {
            "id": "turnaround_seg02b_km03", "trigger_id": "turnaround_seg02b_km03", "kind": "turnaround",
            "pos": [r2(ta_x), r2(y_end), r2(ta_z)], "yaw_rad": end_yw, "radius_m": 26.0, "s_m": S_END_M,
            "label_vi": "Quay Đầu Km 9.65 — Cầu Suối Linh", "label_en": "Km 9.65 Turnaround — Suoi Linh Bridge",
            "action_vi": "Quay Đầu", "action_en": "Turn Around",
            "hint_vi": "Cuối phân đoạn Km 03 (Cầu Suối Linh) — Vòng quay đầu trở lại Hầm Chui Tam Hiệp",
            "hint_en": "End of Km 03 (Suoi Linh Bridge) — Loop back toward Tam Hiep Underpass",
        },
    ]

    return {
        "road_graph": {"nodes": nodes, "edges": edges, "sector_connectors": {"in": CONNECTOR_IN, "out": connector_out}},
        "connector_in": CONNECTOR_IN, "connector_out": connector_out, "underpasses": underpasses,
        "bridge_spans": bridge_spans, "river_polygons": river_polygons, "junction_aprons": aprons,
        "scenic_roads": scenic_roads, "crosswalks": crosswalks, "median_breaks": median_breaks,
        "interact_zones": interact_zones, "tamhiep_center": (th_x, SURFACE_TH_Y, th_z, th_fx, th_fz, th_rx, th_rz),
        "fuel_pos": [r2(fx), r2(y_fuel), r2(fz)],
        "turn_in_ends": [(pvt_end, (-th_rx, -th_rz)), (bvh_end, (bux, buz))],
        "bvh_dir": (bux, buz), "bvh_end": bvh_end,
    }


def _try_place_bldg(
    buildings: list[dict[str, Any]], placed_obbs: list[list[tuple[float, float]]],
    road_idx: RoadClearanceIndex, rpoly_pts: list[list[tuple[float, float]]],
    cor: CorridorFrame, dem_y_fn: Any, footprints: dict[str, tuple[float, float]],
    asset: str, wx: float, wz: float, yaw_b: float, belt: int, rng: random.Random,
    min_road: float = 3.2, pad_bldg: float = 1.4, sc: float = 1.0,
) -> bool:
    bw, bd = footprints.get(asset, (10.0, 11.5))
    w_eff, d_eff = bw * sc, bd * sc
    if not road_idx.obb_clear(wx, wz, w_eff, d_eff, yaw_b, min_gap_m=min_road):
        return False
    if belt == 1 and not road_idx.obb_sidewalk_clear(wx, wz, w_eff, d_eff, yaw_b, 0.7):
        return False
    obb = obb_corners_xz(wx, wz, w_eff, d_eff, yaw_b)
    if any(point_in_polygon_xz(px, pz, rp) for px, pz in [(wx, wz)] + obb for rp in rpoly_pts):
        return False
    if any(obb_overlap_sat(obb, prev, pad=pad_bldg) for prev in placed_obbs):
        return False
    sm, lm = cor.to_slat(wx, wz)
    g_vals = [float(dem_y_fn(px, pz)) for px, pz in [(wx, wz)] + obb]
    y_seat = (min(g_vals) - 0.04) if (belt == 3 or "belt3" in asset or asset.startswith("kit_toe3_")) else (max(g_vals) - 0.05)
    placed_obbs.append(obb)
    buildings.append({
        "asset": asset, "asset_type": asset, "pos": [r2(wx), r2(y_seat), r2(wz)],
        "yaw_rad": round(wrap_pi(yaw_b), 4), "s_m": r2(sm), "lateral_m": r2(lm), "belt": belt,
        "use_detail_normal": True, "scale": [r2(sc), r2(sc), r2(sc)], "tint_rgb": [round(rng.uniform(0.86, 1.07), 2) for _ in range(3)],
    })
    return True


def build_qa_zone_enrichment(
    cor: CorridorFrame, net: dict[str, Any], road_idx: RoadClearanceIndex,
    buildings: list[dict[str, Any]], bldg_obbs: list[list[tuple[float, float]]],
    rev62_fol: list[dict[str, Any]], footprints: dict[str, tuple[float, float]],
    dem_y_fn: Any, rng: random.Random,
) -> None:
    """Fill all 4 Rev 6.2 Belt 2-3 QA zones (Roundabout SE, Pham Van Thuan W, Suoi Linh E/BXDN, Cau Suoi Linh)."""
    th_x, _, th_z, th_fx, th_fz, th_rx, th_rz = net["tamhiep_center"]
    bux, buz = net["bvh_dir"]
    brx, brz = buz, -bux  # True Left/North normal of Bui Van Hoa SE (+0.694, -0.720)
    rpoly_pts = [[(float(p[0]), float(p[1])) for p in rp["points_xz"]] for rp in net["river_polygons"]]
    shops = (
        "kit_toe3_bon_nuoc_shophouse_3f", "kit_vn_bienhoa_terrace_3f_balcony", "kit_vn_bienhoa_shophouse_4f_cream",
        "kit_vn_bienhoa_shop_striped_awning", "kit_vn_tanvan_shophouse_3f_glass", "kit_vn_bienhoa_commercial_2f_corner",
        "kit_vn_house_2f_thai_roof", "kit_vn_house_3f_shutter", "kit_vn_alley_shophouse_row_a",
    )
    meds = ("kit_vn_blue_tin_garage_shop", "kit_vn_lube_parts_shop", "kit_vn_alley_shophouse_row_b", "kit_vn_eastbank_warehouse_teal")
    idx = 0
    # 1. Pham Van Thuan West (shophouses at +/-23m so street trees at +/-12m have >=5.2m wall clearance!)
    for r_d in (44.0, 66.0, 82.0, 98.0, 114.0, 130.0, 148.0, 166.0):
        for sgn in (-1.0, 1.0):
            wx, wz = th_x - th_rx * r_d + th_fx * (sgn * 23.0), th_z - th_rz * r_d + th_fz * (sgn * 23.0)
            _try_place_bldg(buildings, bldg_obbs, road_idx, rpoly_pts, cor, dem_y_fn, footprints, shops[idx % len(shops)], wx, wz, math.atan2(-sgn * th_fx, -sgn * th_fz), 1 if r_d < 70 else 2, rng)
            idx += 1
    for r_d, n_off, asset in ((82.0, 48.0, "kit_vn_belt2_neighborhood_block"), (126.0, 50.0, "kit_vn_belt2_neighborhood_block"), (166.0, 50.0, "kit_vn_belt3_cluster_urban"), (92.0, -48.0, "kit_vn_belt2_neighborhood_block"), (138.0, -50.0, "kit_vn_belt3_cluster_urban"), (174.0, -48.0, "kit_vn_belt3_cluster_urban")):
        wx, wz = th_x - th_rx * r_d + th_fx * n_off, th_z - th_rz * r_d + th_fz * n_off
        _try_place_bldg(buildings, bldg_obbs, road_idx, rpoly_pts, cor, dem_y_fn, footprints, asset, wx, wz, math.atan2((-1.0 if n_off > 0 else 1.0) * th_fx, (-1.0 if n_off > 0 else 1.0) * th_fz), 2 if r_d < 130 else 3, rng, min_road=3.8)

    # 2. Bui Van Hoa SE flanks (North flank from 48m; South flank from 84m keeping inner SE Cong Vien Tam Hiep green!)
    for r_d in (48.0, 66.0, 84.0, 102.0, 120.0, 138.0, 156.0):
        for sgn in (1.0, -1.0):
            if sgn < 0 and r_d < 84.0:
                continue
            px, pz = th_x + th_rx * 30.0 + bux * (r_d - 30.0) + brx * (sgn * 22.8), th_z + th_rz * 30.0 + buz * (r_d - 30.0) + brz * (sgn * 22.8)
            _try_place_bldg(buildings, bldg_obbs, road_idx, rpoly_pts, cor, dem_y_fn, footprints, shops[idx % len(shops)], px, pz, math.atan2(-sgn * brx, -sgn * brz), 2 if r_d < 110 else 3, rng)
            idx += 1

    # 3. Park rear, Suoi Linh East rear, BXDN rear & Cau Suoi Linh W/E (systematic grid fill within budget)
    grid_zones = (
        ((8950, 9240, 32), (102.0, 134.0), 1),  # Rear skyline behind Cong Vien Tam Hiep
        ((9340, 9495, 22), (60.0, 96.0, 136.0), 1),  # Behind Tram Xang Suoi Linh East
        ((8735, 8925, 24), (-96.0, -134.0), -1),  # Behind Ben Xe Dong Nai West
        ((9482, 9518, 18), (-32.0, -64.0, -100.0, -136.0), -1),  # Cau Suoi Linh SW
        ((9578, 9660, 20), (-54.0, -90.0, -132.0), -1),  # Cau Suoi Linh NW
        ((9482, 9518, 18), (38.0, 68.0, 104.0, 138.0), 1),  # Cau Suoi Linh SE
        ((9578, 9660, 20), (58.0, 96.0, 136.0), 1),  # Cau Suoi Linh NE
    )
    for (s0, s1, st), lats, side_sgn in grid_zones:
        for sv in range(s0, s1 + 1, st):
            for lat_v in lats:
                if len(buildings) >= 262:
                    break
                wx, wz = cor.xz(float(sv), lat_v)
                yaw_in = wrap_pi(cor.yaw_at(float(sv)) + (math.pi * 0.5 if side_sgn < 0 else -math.pi * 0.5))
                alat = abs(lat_v)
                asset = ("kit_vn_belt3_cluster_urban" if (alat >= 125 and idx % 2 == 0) else ("kit_vn_belt2_neighborhood_block" if (alat >= 88 and idx % 2 == 0) else (meds[idx % len(meds)] if (alat >= 55 and idx % 3 == 0) else shops[idx % len(shops)])))
                if _try_place_bldg(buildings, bldg_obbs, road_idx, rpoly_pts, cor, dem_y_fn, footprints, asset, wx, wz, yaw_in, 1 if alat < 42 else (2 if alat < 115 else 3), rng, min_road=3.6):
                    idx += 1

    # 4. Lush riparian & park backdrop groves (batched MultiMesh, +0 new species DC)
    grove_obbs: list[list[tuple[float, float]]] = []
    for sv, lat_v, asset in (
        (9524.0, -48.0, "forest_vn_bamboo_grove"), (9526.0, -84.0, "kit_vn_riverbank_treeline_grove"), (9524.0, -124.0, "forest_vn_hill_grove"),
        (9572.0, -52.0, "forest_vn_bamboo_grove"), (9572.0, -88.0, "kit_vn_riverbank_treeline_grove"), (9570.0, -128.0, "forest_vn_hill_grove"),
        (9524.0, 52.0, "forest_vn_bamboo_grove"), (9522.0, 92.0, "kit_vn_riverbank_treeline_grove"), (9572.0, 54.0, "forest_vn_bamboo_grove"),
        (9572.0, 96.0, "kit_vn_riverbank_treeline_grove"), (9215.0, 88.0, "forest_vn_hill_grove"), (9165.0, 74.0, "forest_vn_bamboo_grove"),
    ):
        wx, wz = cor.xz(sv, lat_v)
        gw, gd = footprints.get(asset, (14.0, 10.0))
        yw = round(rng.uniform(-math.pi, math.pi), 3)
        obb = obb_corners_xz(wx, wz, gw, gd, yw)
        if not road_idx.obb_clear(wx, wz, gw, gd, yw, min_gap_m=4.0) or any(point_in_polygon_xz(px, pz, rp) for px, pz in [(wx, wz)] + obb for rp in rpoly_pts) or any(obb_overlap_sat(obb, prev, pad=2.5) for prev in bldg_obbs + grove_obbs):
            continue
        grove_obbs.append(obb)
        rev62_fol.append({"asset": asset, "asset_type": asset, "pos": [r2(wx), r2(float(dem_y_fn(wx, wz)) - 0.12), r2(wz)], "yaw_rad": yw, "tilt_x_deg": 0.0, "tilt_z_deg": 0.0, "scale": [1.0, 1.0, 1.0], "tint_rgb": [round(rng.uniform(0.84, 1.02), 2), round(rng.uniform(0.92, 1.08), 2), round(rng.uniform(0.78, 0.94), 2)], "s_m": r2(sv), "lateral_m": r2(lat_v)})


def orient_facades_toward_view(
    buildings: list[dict[str, Any]], cor: CorridorFrame, net: dict[str, Any],
    road_idx: RoadClearanceIndex, footprints: dict[str, tuple[float, float]],
) -> int:
    """Guarantee zero blank back walls face Vong Xoay Tam Hiep or QL.1A (QA-V0211-P1-03a)."""
    th_x, _, th_z, _, _, _, _ = net["tamhiep_center"]
    all_obbs = [obb_corners_xz(float(b["pos"][0]), float(b["pos"][2]), footprints.get(str(b.get("asset") or ""), (10.0, 11.5))[0] * float((b.get("scale") or [1.0])[0]), footprints.get(str(b.get("asset") or ""), (10.0, 11.5))[1] * float((b.get("scale") or [1.0])[0]), float(b.get("yaw_rad", 0.0))) for b in buildings]
    fixed = 0
    for idx, b in enumerate(buildings):
        bx, _, bz = (float(v) for v in b["pos"])
        yw, asset = float(b.get("yaw_rad", 0.0)), str(b.get("asset") or "")
        dist_th = math.hypot(bx - th_x, bz - th_z)
        if dist_th <= 115.0:
            vx, vz = th_x - bx, th_z - bz
            if asset == "kit_vn_kcn_showroom_white_blue" and dist_th <= 95.0:
                aim_yw, sc = wrap_pi(math.atan2(vx, vz)), float((b.get("scale") or [1.0])[0])
                bw, bd = footprints.get(asset, (22.0, 15.0))
                cand_obb = obb_corners_xz(bx, bz, bw * sc, bd * sc, aim_yw)
                if road_idx.obb_clear(bx, bz, bw * sc, bd * sc, aim_yw, min_gap_m=2.8) and not any(obb_overlap_sat(cand_obb, o, pad=1.0) for o in all_obbs[:idx] + all_obbs[idx + 1:]):
                    b["yaw_rad"], all_obbs[idx] = round(aim_yw, 4), cand_obb
                else:
                    b["asset"] = b["asset_type"] = "kit_vn_bienhoa_commercial_2f_corner"
                    b["yaw_rad"], b["scale"], all_obbs[idx] = round(aim_yw, 4), [1.05, 1.05, 1.05], obb_corners_xz(bx, bz, 12.6, 12.6, aim_yw)
                fixed += 1
                continue
        elif int(b.get("belt", 1)) <= 2:
            sm, _ = cor.to_slat(bx, bz)
            cx, cz = cor.xz(clamp(sm, S_START_M, S_END_M), 0.0)
            vx, vz = cx - bx, cz - bz
        else:
            continue
        if math.sin(yw) * vx + math.cos(yw) * vz < 0.0:
            b["yaw_rad"] = round(wrap_pi(yw + math.pi), 4)
            fixed += 1
    return fixed


def filter_foliage_canopy_clear(foliage: list[dict[str, Any]], bldg_obbs: list[list[tuple[float, float]]]) -> list[dict[str, Any]]:
    """Enforce >=4.6m (>=5.2m near Cau Suoi Linh) trunk-to-building-wall clearance (QA-V0211-P2-03)."""
    kept: list[dict[str, Any]] = []
    for f in foliage:
        asset = str(f.get("asset") or "")
        if asset in ("forest_vn_hill_grove", "forest_vn_bamboo_grove", "kit_vn_riverbank_treeline_grove"):
            kept.append(f)
            continue
        fx, _, fz = (float(v) for v in f["pos"])
        pad = 2.0 if asset.startswith("shrub_") else (5.2 if 9470.0 <= float(f.get("s_m", 0.0)) <= 9665.0 else 4.6)
        if not any(obb_overlap_sat(obb_corners_xz(fx, fz, 1.2, 1.2, 0.0), b_obb, pad=pad) for b_obb in bldg_obbs):
            kept.append(f)
    return kept
