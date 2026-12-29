#!/usr/bin/env python3
"""Corridor, Unified Vertical Profile, Twin Bridges, Lake Tri An & Lang Be Helper — seg_03 Km 02.

Extends Sector 4 seg_03_ql20_langa seamlessly from n_ml_14380 (14,380 m) -> n_ml_15900 (15,900 m, +1.52 km):
  - Rolling valley descent through Pho Cho La Nga (Y = 59.0 -> 45.5 m, max_grade <= 3.8% <= 4.3%)
  - LIVE Lakeside Viewpoint Rest Stop (sr_langa_viewpoint_apron + RestBayTrigger + hero_langa_viewpoint_rest_pavilion)
  - Modern Cau La Nga (310 m, bridge: true, Y = 45.5 m) + parallel historic Cau La Nga cu (8x 34.5 m = 276 m, Y = 44.0 m)
  - Lake Tri An / Song La Nga bay (water_y = 34.0 m, bank_style = mossy_rip_rap), Lang Be floating fish-raft village,
    Hybrid 3D fishing boats, navigation buoys, water-pier lattice pylon, reeds/hyacinth & unified carved DEM.
"""

from __future__ import annotations

import math
import os
import random
import sys
from typing import Any

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
PIPELINE_DIR = os.path.abspath(os.path.join(SCRIPT_DIR, ".."))
for _p in (PIPELINE_DIR, SCRIPT_DIR):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import build_seg03_km01_corridor as km01_c
from corridor_kit.clearance import RoadClearanceIndex, obb_corners_xz, obb_overlap_sat, point_in_polygon_xz
from corridor_kit.geometry import (
    CorridorFrame, VerticalProfile, build_dem_heightfield, clamp, make_natural_horizon_berm_fn, r2, r3, smoothstep, wrap_pi,
)
from corridor_kit.scenery import scatter_riverbank_reeds
from v024_seg01_seamless.junction_builder import (
    build_bell_mouth_apron, build_parallel_apron_splice, sample_edge_3d, trim_branch_against_parent,
)

SECTOR_ID = km01_c.SECTOR_ID
S_SEC_START_M, S_KM02_START_M, S_END_M = km01_c.S_START_M, 14380.0, 15900.0
KM02_LEN_M, TOTAL_SEC_LEN_M = 1520.0, 2900.0
WATER_Y_M = 34.0

CONNECTOR_KM01_OUT: dict[str, Any] = {
    "node_id": "n_ml_14380", "edge_id": "ml_ql20_s03_north_exit", "s_m": 14380.0,
    "pos": [7749.188, 59.0, -10354.232], "tangent": [-0.0998, 0.0, -0.995],
    "yaw_rad": 0.1, "yaw_deg": 5.73, "profile": "ql20_2lane", "width_m": 13.0,
}

S_MARKET_W, S_PIER_E, S_DESCENT_END, S_VIEWPOINT_M, S_BRIDGE_START, S_BRIDGE_END = 14720.0, 14835.0, 14960.0, 15060.0, 15170.0, 15480.0
W_RURAL, W_BRIDGE, YAW_BRIDGE = 13.0, 13.6, -0.38
Y_START_KM02, Y_BRIDGE, Y_OLD_BRIDGE, Y_END_KM02 = 59.00, 45.50, 44.60, 54.00
LAT_VIEWPOINT_LANE, LAT_VIEWPOINT_HERO, LAT_OLD_BRIDGE = 17.5, 27.8, -16.5

# Unified Vertical Profile Lock (s = 13,000 -> 15,900 m; exact dy = 0.000 m at n_ml_13000 & n_ml_14380; max grade <= 3.8%)
GROUND_PROFILE_UNIFIED = VerticalProfile.from_knots([
    (12850.0, 38.00), (13000.0, 39.00), (13040.0, 39.80), (13180.0, 44.80), (13355.0, 51.40),
    (13395.0, 52.80), (13490.0, 52.80), (13540.0, 53.60), (13640.0, 51.00), (13680.0, 51.00),
    (13792.0, 53.50), (13922.0, 53.50), (14002.0, 56.00), (14110.0, 56.00), (14260.0, 58.00),
    (14335.0, 59.00), (14420.0, 59.00),
    (14580.0, 53.40), (14740.0, 48.20), (14920.0, 45.80),
    (15000.0, Y_BRIDGE), (15170.0, Y_BRIDGE), (15480.0, Y_BRIDGE), (15510.0, Y_BRIDGE),
    (15620.0, 48.60), (15780.0, 53.20), (15840.0, Y_END_KM02), (16200.0, Y_END_KM02),
])


def y_ground_unified(s_m: float) -> float:
    return GROUND_PROFILE_UNIFIED.y_at(s_m)


def yaw_profile_km02(s_m: float) -> float:
    """Smooth QL.20 descent sweep into La Nga valley, dead-straight across Viewpoint & Twin Bridges, gentle north climb."""
    sv, y0 = float(s_m), float(CONNECTOR_KM01_OUT["yaw_rad"])
    if sv <= 14420.0: return y0
    if sv <= 14620.0: return y0 + (-0.32 - y0) * smoothstep(14420.0, 14620.0, sv)
    if sv <= 14920.0: return -0.32
    if sv <= 15010.0: return -0.32 + (YAW_BRIDGE + 0.32) * smoothstep(14920.0, 15010.0, sv)
    if sv <= 15520.0: return YAW_BRIDGE
    if sv <= 15740.0: return YAW_BRIDGE + (-0.22 - YAW_BRIDGE) * smoothstep(15520.0, 15740.0, sv)
    return -0.22


def width_km02(s_m: float) -> float:
    """Smooth carriageway width: 13.0 m -> 13.6 m bridge deck (15,170..15,480) -> 13.0 m north exit."""
    sv = float(s_m)
    if sv <= 15120.0: return W_RURAL
    if sv < S_BRIDGE_START: return W_RURAL + (W_BRIDGE - W_RURAL) * smoothstep(15120.0, S_BRIDGE_START, sv)
    if sv <= S_BRIDGE_END: return W_BRIDGE
    if sv < 15530.0: return W_BRIDGE + (W_RURAL - W_BRIDGE) * smoothstep(S_BRIDGE_END, 15530.0, sv)
    return W_RURAL


def _integrate_km02(s_end: float = 16020.0, ds: float = 0.5) -> list[tuple[float, float, float]]:
    x, z, s = float(CONNECTOR_KM01_OUT["pos"][0]), float(CONNECTOR_KM01_OUT["pos"][2]), S_KM02_START_M
    out = [(s, x, z)]
    for _ in range(int(round((s_end - S_KM02_START_M) / ds))):
        yw = yaw_profile_km02(s + 0.5 * ds)
        x += -math.sin(yw) * ds
        z += -math.cos(yw) * ds
        s += ds
        out.append((s, x, z))
    return out


def _sample_lut(lut: list[tuple[float, float, float]], s_q: float) -> tuple[float, float]:
    step = lut[1][0] - lut[0][0]
    fi = clamp((float(s_q) - lut[0][0]) / step, 0.0, float(len(lut) - 1))
    i0 = int(math.floor(fi))
    i1 = min(i0 + 1, len(lut) - 1)
    t = fi - i0
    return lut[i0][1] * (1.0 - t) + lut[i1][1] * t, lut[i0][2] * (1.0 - t) + lut[i1][2] * t


def _mk_node(nid: str, pt: list[float], kind: str) -> dict[str, Any]:
    return {"id": nid, "pos": [r3(pt[0]), r3(pt[1]), r3(pt[2])], "kind": kind, "sector_id": SECTOR_ID, "km_tag": "km02"}


def _mk_edge(
    eid: str, n0: str, n1: str, profile: str, lf: int, lr: int, w: float,
    spd: int, zone: str, s0: float, cps: list[list[float]], **extra: Any,
) -> dict[str, Any]:
    return {
        "id": eid, "from": n0, "to": n1, "profile": profile, "lanes_fwd": lf, "lanes_rev": lr,
        "width_m": w, "speed_limit_kmh": spd, "bridge": False, "is_mainline": False,
        "zone_id": zone, "s_start_m": s0, "control_points": cps, "km_tag": "km02", **extra,
    }


def _cp(cor: CorridorFrame, s_m: float, lat_m: float = 0.0, y_ovr: float | None = None, w_ovr: float | None = None) -> list[float]:
    x, ys, z, _, _, rx, rz = cor.frame_at(s_m)
    base = [r3(x + rx * lat_m), r3(ys if y_ovr is None else float(y_ovr)), r3(z + rz * lat_m), 0.0]
    return base + [r2(w_ovr)] if w_ovr is not None else base


def _dist_to_poly_xz(px: float, pz: float, poly: list[tuple[float, float]]) -> float:
    if point_in_polygon_xz(px, pz, poly):
        return 0.0
    best_sq, n = 1e18, len(poly)
    for i in range(n):
        ax, az = poly[i]; bx, bz = poly[(i + 1) % n]; dx, dz = bx - ax, bz - az; lsq = dx * dx + dz * dz
        t = clamp(((px - ax) * dx + (pz - az) * dz) / lsq, 0.0, 1.0) if lsq > 1e-9 else 0.0
        best_sq = min(best_sq, (px - (ax + dx * t)) ** 2 + (pz - (az + dz * t)) ** 2)
    return math.sqrt(best_sq)


def build_unified_corridor(km01_meta: dict[str, Any], geo_km02: dict[str, Any]) -> tuple[CorridorFrame, dict[str, Any]]:
    """Build exact 2,900.0 m unified Sector 4 CorridorFrame (13,000 -> 15,900 m) flush on n_ml_14380."""
    GROUND_PROFILE_UNIFIED.verify_join_dy(S_KM02_START_M, CONNECTOR_KM01_OUT["pos"][1], tol=0.001)
    lut = _integrate_km02(s_end=16020.0, ds=0.5)

    def _edge_cps(s_vals: list[float]) -> list[list[float]]:
        return [
            [r3(px), r3(y_ground_unified(sv)), r3(pz), 0.0, r2(width_km02(sv))]
            for sv in s_vals for px, pz in [_sample_lut(lut, sv)]
        ]

    cps_desc = _edge_cps([float(s) for s in range(14380, 14961, 20)])
    cps_desc[0] = [CONNECTOR_KM01_OUT["pos"][0], CONNECTOR_KM01_OUT["pos"][1], CONNECTOR_KM01_OUT["pos"][2], 0.0, W_RURAL]
    cps_whead = _edge_cps([float(s) for s in range(14960, 15161, 20)] + [15170.0])
    cps_whead[0] = list(cps_desc[-1])
    cps_bridge = _edge_cps([15170.0] + [float(s) for s in range(15190, 15471, 20)] + [15480.0])
    cps_bridge[0] = list(cps_whead[-1])
    cps_north = _edge_cps([float(s) for s in range(15480, 15901, 20)])
    cps_north[0] = list(cps_bridge[-1])

    _elen = lambda cps, w: float(sample_edge_3d({"id": "t", "width_m": w, "control_points": cps}, step_m=2.0)[-1][9])
    l1, l2, l3, l4 = _elen(cps_desc, W_RURAL), _elen(cps_whead, W_RURAL), _elen(cps_bridge, W_BRIDGE), _elen(cps_north, W_RURAL)
    err = KM02_LEN_M - (l1 + l2 + l3 + l4)
    if abs(err) > 0.02:
        yw_e = yaw_profile_km02(S_END_M)
        cps_north[-1][0] = r3(cps_north[-1][0] - math.sin(yw_e) * err)
        cps_north[-1][2] = r3(cps_north[-1][2] - math.cos(yw_e) * err)
        cps_north[-1][1] = r3(Y_END_KM02)
        l4 = _elen(cps_north, W_RURAL)

    km01_groups = [km01_meta["cps_taper"], km01_meta["cps_rubber"], km01_meta["cps_kiemtan"], km01_meta["cps_exit"]]
    cor = CorridorFrame.from_control_points(
        S_SEC_START_M, [*km01_groups, cps_desc, cps_whead, cps_bridge, cps_north],
        y_ground_unified, width_m=W_BRIDGE, step_m=2.0,
    )

    # Map real Overture Km 02 footprints smoothly along the Km 02 corridor (s = 14,380 -> 15,900 m)
    ml_geo = geo_km02.get("mainline") or []
    gx0, gz0 = float(ml_geo[0]["x"]), float(ml_geo[0]["z"])
    gx1, gz1 = float(ml_geo[-1]["x"]), float(ml_geo[-1]["z"])
    g_dx, g_dz = gx1 - gx0, gz1 - gz0
    g_len = max(math.hypot(g_dx, g_dz), 1.0)
    g_fx, g_fz = g_dx / g_len, g_dz / g_len
    g_rx, g_rz = -g_fz, g_fx
    geo_yaw = math.atan2(-g_fx, -g_fz)

    def _map_geo_km02(gx: float, gz: float) -> tuple[float, float]:
        vx, vz = float(gx) - gx0, float(gz) - gz0
        u = clamp((vx * g_fx + vz * g_fz) / g_len, 0.0, 1.0)
        lat_raw = vx * g_rx + vz * g_rz
        return cor.xz(S_KM02_START_M + u * KM02_LEN_M, lat_raw)

    cor.configure_geo_mapper(_map_geo_km02, d_yaw=wrap_pi(-0.32 - geo_yaw))
    return cor, {"cps_desc": cps_desc, "cps_whead": cps_whead, "cps_bridge": cps_bridge, "cps_north": cps_north, "seg_lens": (l1, l2, l3, l4)}


def _build_side_road(
    cor: CorridorFrame, parent_edge: dict[str, Any], eid: str, n0: str, n1: str,
    s_join: float, side: int, width_m: float, len_m: float, zone_id: str, radius_m: float = 6.4,
) -> tuple[dict[str, Any], dict[str, Any], dict[str, Any], tuple[list[float], tuple[float, float]]]:
    yj = y_ground_unified(s_join)
    _, _, _, _, _, rx, rz = cor.frame_at(s_join)
    ux, uz = float(side) * rx, float(side) * rz
    cps = [_cp(cor, s_join, float(side) * d, y_ovr=yj) for d in (0.0, 14.0, 28.0, 44.0, 58.0, len_m)]
    edge = _mk_edge(eid, n0, n1, "side_road", 1, 1, width_m, 30, zone_id, s_join, cps, outer_shoulder="brick", sidewalk_side="both")
    att = trim_branch_against_parent(edge, parent_edge, "start", setback_m=0.30, match_grade_dist_m=18.0, extra_mouth_setback_m=1.0)
    apron = build_bell_mouth_apron(
        f"apron_{eid}", parent_edge, att, radius_m=radius_m, span_back_m=7.5, span_fwd_m=7.5,
        material="asphalt", emit_curbs=False, snap_parent_step_m=0.0,
    )
    apron["km_tag"] = "km02"
    end_pt = edge["control_points"][-1]
    scenic = {
        "id": f"scenic_{eid}_ext", "kind": "side_street", "width_m": width_m, "sidewalks": True, "km_tag": "km02",
        "points_xyz": [[r2(end_pt[0] + ux * d), r2(yj), r2(end_pt[2] + uz * d)] for d in (0.5, 26.0, 58.0, 90.0)],
    }
    return edge, apron, scenic, (end_pt, (ux, uz))


def build_lake_tri_an_polygon(cor: CorridorFrame) -> dict[str, Any]:
    """Build expansive natural Lake Tri An / Song La Nga bay (water_y=34.0 m, deep jade-olive, mossy_rip_rap)."""
    # Generous +-480 m lateral bay extends cleanly past DemNearTerrain (200 m) into distant wooded ridges;
    # pulls neatly to modern bridge abutments (15,176/15,473) & natural earthen ends of Cau La Nga cu (15,188/15,462).
    shore_slat = (
        (15115.0, -480.0), (15126.0, -340.0), (15140.0, -220.0), (15155.0, -125.0), (15172.0, -58.0),
        (15188.0, -24.0), (15188.0, -14.0), (15177.0, -6.0), (15176.0, 0.0), (15175.0, 14.0),
        (15165.0, 34.0), (15142.0, 56.0), (15098.0, 76.0), (15048.0, 82.0), (15012.0, 112.0),
        (15018.0, 178.0), (15046.0, 260.0), (15072.0, 355.0), (15095.0, 480.0),
        (15540.0, 480.0), (15532.0, 355.0), (15520.0, 260.0), (15505.0, 175.0), (15494.0, 110.0),
        (15482.0, 58.0), (15474.0, 24.0), (15473.0, 0.0), (15474.0, -8.0), (15462.0, -14.0),
        (15462.0, -24.0), (15478.0, -58.0), (15496.0, -125.0), (15514.0, -220.0), (15528.0, -340.0), (15540.0, -480.0),
    )
    pts_xz = [[r2(px), r2(pz)] for sv, lv in shore_slat for px, pz in [cor.xz(sv, lv)]]
    return {
        "id": "river_song_la_nga_tri_an", "name": "Sông La Ngà - Hồ Trị An", "water_y_m": WATER_Y_M,
        "tint_rgb": [0.12, 0.25, 0.19], "bank_style": "mossy_rip_rap", "points_xz": pts_xz, "km_tag": "km02",
    }


def build_km02_network(cor: CorridorFrame, meta: dict[str, Any]) -> dict[str, Any]:
    """Assemble Km 02 mainline, Cau La Nga bridge, Viewpoint RestBay apron, 2 Fishbone lanes & frontier turnaround."""
    l1, l2, l3, l4 = meta["seg_lens"]
    s1, s2, s3 = S_KM02_START_M + l1, S_KM02_START_M + l1 + l2, S_KM02_START_M + l1 + l2 + l3

    e_desc = _mk_edge("ml_ql20_s03_langa_descent", "n_ml_14380", "n_s03_langa_whead", "ql20_2lane", 1, 1, W_RURAL, 50, "pho_cho_la_nga", S_KM02_START_M, meta["cps_desc"], is_mainline=True, s_end_m=r2(s1))
    e_whead = _mk_edge("ml_ql20_s03_langa_west_head", "n_s03_langa_whead", "n_s03_bridge_w", "ql20_2lane", 1, 1, W_RURAL, 50, "cau_la_nga", r2(s1), meta["cps_whead"], is_mainline=True, s_end_m=r2(s2))
    e_bridge = _mk_edge("ml_ql20_s03_cau_la_nga", "n_s03_bridge_w", "n_s03_bridge_e", "ql20_2lane", 1, 1, W_BRIDGE, 60, "cau_la_nga", r2(s2), meta["cps_bridge"], bridge=True, is_mainline=True, s_end_m=r2(s3))
    e_north = _mk_edge("ml_ql20_s03_langa_north", "n_s03_bridge_e", "n_ml_15900", "ql20_2lane", 1, 1, W_RURAL, 60, "ql20_la_nga_north", r2(s3), meta["cps_north"], is_mainline=True, s_end_m=S_END_M)

    aprons: list[dict[str, Any]] = []
    scenic_roads: list[dict[str, Any]] = []
    stub_ends: list[tuple[list[float], tuple[float, float]]] = []
    side_edges: list[dict[str, Any]] = []

    # 1. Two snapped Fishbone side roads in Pho Cho La Nga (dy = 0.000 m)
    for eid, n0, n1, sj, side, wm, lm in (
        ("sr_langa_market_w", "n_s03_ln_mw0", "n_s03_ln_mw1", S_MARKET_W, -1, 6.6, 72.0),
        ("sr_langa_pier_e", "n_s03_ln_pe0", "n_s03_ln_pe1", S_PIER_E, 1, 6.2, 66.0),
    ):
        se, ap, sc, send = _build_side_road(cor, e_desc, eid, n0, n1, sj, side, wm, lm, "pho_cho_la_nga")
        side_edges.append(se); aprons.append(ap); scenic_roads.append(sc); stub_ends.append(send)

    # 2. LIVE Lakeside Viewpoint RestBay pull-in loop (flat Y = 45.50 m, min_R >= 24 m, 0 collisions!)
    vp_pts = (
        (14992.0, 6.5), (15004.0, 8.6), (15016.0, 12.2), (15028.0, 15.6), (15040.0, LAT_VIEWPOINT_LANE),
        (15060.0, LAT_VIEWPOINT_LANE), (15080.0, LAT_VIEWPOINT_LANE),
        (15092.0, 15.6), (15104.0, 12.2), (15116.0, 8.6), (15128.0, 6.5),
    )
    e_vp = _mk_edge(
        "sr_langa_viewpoint_apron", "n_s03_vp_in", "n_s03_vp_out", "plaza_apron", 1, 0, 6.0, 20,
        "rest_cau_la_nga", 14992.0, [_cp(cor, sv, lv, Y_BRIDGE) for sv, lv in vp_pts],
        outer_shoulder="brick", sidewalk_side="none",
    )
    vp_aprons, _, _ = build_parallel_apron_splice(
        "apron_s03_langa_viewpoint", e_whead, e_vp, material="yard_concrete",
        setback_m=0.30, match_grade_dist_m=18.0, entry_flare_m=7.5, exit_flare_m=7.5,
        emit_curbs=False, extra_in_setback_m=0.8, extra_out_setback_m=0.8,
    )
    for ap in vp_aprons:
        ap["km_tag"] = "km02"
    aprons.extend(vp_aprons)

    vp_x, _, vp_z, vfx, vfz, vrx, vrz = cor.frame_at(S_VIEWPOINT_M)
    rest_lane_x, rest_lane_z = vp_x + vrx * LAT_VIEWPOINT_LANE, vp_z + vrz * LAT_VIEWPOINT_LANE
    rest_yaw = round(cor.yaw_at(S_VIEWPOINT_M), 4)
    vp_samples = sample_edge_3d(e_vp, step_m=1.0)
    vp_edge_s = min(vp_samples, key=lambda p: (p[0] - rest_lane_x) ** 2 + (p[2] - rest_lane_z) ** 2)[9]

    # 3. Temporary frontier turnaround loop at s = 15,900 m (R = 24.0 m >= 22 m, flat Y = 54.0 m)
    r_ta, s_ta_c = 24.0, 15922.0
    ta_cps = (
        [_cp(cor, sv, lv, Y_END_KM02) for sv, lv in ((15884.0, 6.5), (15892.0, 11.5), (15900.0, 16.8), (15908.0, 21.2), (15915.0, 23.4))]
        + [_cp(cor, s_ta_c + r_ta * math.cos(math.radians(d)), r_ta * math.sin(math.radians(d)), Y_END_KM02) for d in range(90, -91, -15)]
        + [_cp(cor, sv, lv, Y_END_KM02) for sv, lv in ((15915.0, -23.4), (15908.0, -21.2), (15900.0, -16.8), (15892.0, -11.5), (15884.0, -6.5))]
    )
    e_turn = _mk_edge("km02_seg03_turnaround_loop", "n_ta_s03_k2_in", "n_ta_s03_k2_out", "turnaround_loop", 1, 0, 11.5, 25, "ql20_la_nga_north", 15884.0, ta_cps, outer_shoulder="gravel", sidewalk_side="both")
    north_len = float(sample_edge_3d(e_north, step_m=2.0)[-1][9])
    for w_end, suf in (("start", "in"), ("end", "out")):
        att = trim_branch_against_parent(e_turn, e_north, w_end, setback_m=0.25, match_grade_dist_m=18.0)
        ap_t = build_bell_mouth_apron(
            f"apron_s03_km02_turnaround_{suf}", e_north, att, radius_m=10.5, span_back_m=12.0, span_fwd_m=3.5,
            material="asphalt", emit_curbs=False, snap_parent_step_m=0.0, s_min_clamp=max(10.0, north_len - 24.0), s_max_clamp=north_len - 0.2,
        )
        ap_t["km_tag"] = "km02"; aprons.append(ap_t)

    scenic_roads.append({
        "id": "scenic_s03_km02_ql20_dinhquan_cont", "kind": "highway_2lane", "width_m": W_RURAL, "sidewalks": False, "km_tag": "km02",
        "points_xyz": [[r2(cor.xz(sv, 0.0)[0]), r2(Y_END_KM02), r2(cor.xz(sv, 0.0)[1])] for sv in (15960.0, 16040.0, 16120.0, 16210.0)],
    })

    edges = [e_desc, e_whead, e_bridge, e_north, e_vp, *side_edges, e_turn]
    nodes = [
        _mk_node("n_s03_langa_whead", e_desc["control_points"][-1], "waypoint"),
        _mk_node("n_s03_bridge_w", e_whead["control_points"][-1], "bridge"),
        _mk_node("n_s03_bridge_e", e_bridge["control_points"][-1], "bridge"),
        _mk_node("n_ml_15900", e_north["control_points"][-1], "waypoint"),
    ]
    for e_b, k0, k1 in ((e_vp, "rest", "rest"), *((se, "junction", "waypoint") for se in side_edges), (e_turn, "turnaround", "turnaround")):
        nodes.extend([_mk_node(e_b["from"], e_b["control_points"][0], k0), _mk_node(e_b["to"], e_b["control_points"][-1], k1)])

    end_p = sample_edge_3d(e_north, step_m=2.0)[-1]
    end_yw = round(math.atan2(-end_p[3], -end_p[5]), 4)
    connector_out = {
        "node_id": "n_ml_15900", "edge_id": "ml_ql20_s03_langa_north", "s_m": S_END_M,
        "pos": [r3(end_p[0]), r3(end_p[1]), r3(end_p[2])],
        "tangent": [round(end_p[3], 4), 0.0, round(end_p[5], 4)],
        "yaw_rad": end_yw, "yaw_deg": r2(math.degrees(end_yw)), "profile": "ql20_2lane", "width_m": W_RURAL,
    }

    bridge_spans = [{
        "id": "bridge_cau_la_nga", "name": "Cầu La Ngà", "edge_id": "ml_ql20_s03_cau_la_nga",
        "s_start_m": 0.0, "s_end_m": 310.0, "span_count": 6, "deck_width_m": W_BRIDGE, "water_y_m": WATER_Y_M,
        "glb_path": "", "emit_procedural_deck": False, "emit_procedural_piers": True, "emit_procedural_rails": False,
        "smooth_curved_box_girder": True, "girder_depth_m": 1.85, "emit_curved_parapets": True,
        "emit_center_divider": False, "emit_abutment_walls": True, "km_tag": "km02",
    }]

    ta_x, ta_z = cor.xz(s_ta_c, 0.0)
    interact_zones = [
        {
            "id": "rest_cau_la_nga", "trigger_id": "rest_cau_la_nga", "kind": "rest", "km_tag": "km02",
            "edge_id": "sr_langa_viewpoint_apron", "pos": [r2(rest_lane_x), r2(Y_BRIDGE), r2(rest_lane_z)],
            "yaw_rad": rest_yaw, "half_extents": [4.5, 10.5], "radius_m": 12.0,
            "rest_hours": 6.0, "advance_hours": 6.0, "repair_bonus_ratio": 0.25, "s_m": S_VIEWPOINT_M,
            "label_vi": "Điểm Dừng Chân Cầu La Ngà", "label_en": "La Nga Bridge Viewpoint Rest",
            "action_vi": "Nghỉ Ngơi (+6h)", "action_en": "Rest Stop (+6h)",
        },
        {
            "id": "turnaround_seg03_km02", "trigger_id": "turnaround_seg03_km02", "kind": "turnaround", "km_tag": "km02",
            "pos": [r2(ta_x), r2(Y_END_KM02), r2(ta_z)], "yaw_rad": end_yw, "radius_m": 25.0, "s_m": S_END_M,
            "label_vi": "Quay Đầu QL.20 La Ngà Bắc", "label_en": "QL.20 La Nga North Turnaround",
            "action_vi": "Quay Đầu", "action_en": "Turn Around",
            "hint_vi": "Cuối tuyến hiện tại (Bờ Bắc Cầu La Ngà) — Vòng quay đầu hướng về Kiệm Tân",
            "hint_en": "Current route frontier (La Nga North Bank) — Loop back toward Kiem Tan",
        },
    ]

    return {
        "nodes": nodes, "edges": edges, "connector_out": connector_out, "junction_aprons": aprons,
        "scenic_roads": scenic_roads, "bridge_spans": bridge_spans, "river_polygons": [build_lake_tri_an_polygon(cor)],
        "interact_zones": interact_zones, "stub_ends": stub_ends,
        "rest_lane_pos": [r2(rest_lane_x), r2(Y_BRIDGE), r2(rest_lane_z)],
        "rest_fwd": [round(vfx, 4), 0.0, round(vfz, 4)], "rest_edge_s": r2(vp_edge_s), "rest_yaw": rest_yaw,
    }


def make_unified_dem_heightfield(cor: CorridorFrame, river_poly: dict[str, Any]) -> tuple[dict[str, float], dict[str, Any], Any]:
    """Build unified s=13,000..15,900 m DEM: preserves Km 01, gently slopes Lake Tri An shores (55-65 m, 0 cliffs/notches!)."""
    rpoly_xz = [(float(p[0]), float(p[-1])) for p in river_poly["points_xz"]]
    _berm_std = make_natural_horizon_berm_fn(start_lat_m=115.0, peak_lat_m=215.0, min_h=4.2, max_h=11.5, seed=17)
    _berm_wide = make_natural_horizon_berm_fn(start_lat_m=185.0, peak_lat_m=285.0, min_h=4.2, max_h=11.5, seed=17)
    side_ctrs = (km01_c.S_FARM_W, km01_c.S_FARM_E, km01_c.S_PHUCNHAC_W, km01_c.S_XROAD_M, km01_c.S_BACHLAM_E, S_MARKET_W, S_PIER_E)

    def _unified_berm_fn(sm: float, lm: float) -> float:
        sv, lv, al = float(sm), float(lm), abs(float(lm))
        y_base = y_ground_unified(sv) - 0.14
        # 1. Gentle smooth Lake Tri An valley basin (smoothstep over 62 m -> low natural mossy banks, 0 vertical cliffs!)
        lake_hill_atten = 1.0
        if 14920.0 <= sv <= 15640.0:
            wx, wz = cor.xz(sv, lv)
            if point_in_polygon_xz(wx, wz, rpoly_xz):
                best_d = min(_dist_to_poly_xz(wx, wz, [rpoly_xz[i], rpoly_xz[(i + 1) % len(rpoly_xz)]]) for i in range(len(rpoly_xz)))
                t_in = smoothstep(0.0, 18.0, best_d)
                return ((WATER_Y_M - 0.5) * (1.0 - t_in) + 26.8 * t_in) - y_base
            d_sh = _dist_to_poly_xz(wx, wz, rpoly_xz)
            if d_sh < 65.0:
                t_sh = smoothstep(0.0, 62.0, d_sh)
                # Keep road approach causeways (|lat|<=12, blending smoothly over 22m) & Viewpoint terrace smoothly supported!
                w_appr = (1.0 - smoothstep(12.0, 34.0, al)) if (sv <= 15172.0 or sv >= 15478.0) else 0.0
                d_vp_s = max(0.0, 15000.0 - sv, sv - 15120.0)
                d_vp_l = max(0.0, 6.0 - lv, lv - 36.5)
                w_vp = 1.0 - smoothstep(0.0, 26.0, math.hypot(d_vp_s, d_vp_l))
                w_keep = max(w_appr, w_vp)
                # Gentle curved bank profile: near shore rises slowly (34.1 -> 36.8 m over first 25 m), then blends up to hills
                shore_y = WATER_Y_M + 0.15 + (y_base - (WATER_Y_M + 0.15)) * (t_sh ** 1.25)
                blended_y = shore_y * (1.0 - w_keep) + y_base * w_keep
                if al < 115.0 or d_sh < 42.0:
                    return blended_y - y_base
                lake_hill_atten = smoothstep(32.0, 65.0, d_sh)
                return (blended_y - y_base) + float(_berm_std(sv, lm)) * lake_hill_atten
        # 2. Strictly 0.0 m inside |lat| < 115 m (0 road or Belt 1-2 DEM pokes!)
        if al < 115.0:
            return 0.0
        for ctr in side_ctrs:
            d = abs(sv - ctr)
            if d <= 28.0: return float(_berm_wide(sv, lm))
            if d < 58.0:
                t = smoothstep(28.0, 58.0, d)
                return (1.0 - t) * float(_berm_wide(sv, lm)) + t * float(_berm_std(sv, lm))
        if sv >= 15850.0:
            t = smoothstep(15850.0, 15895.0, sv)
            return (1.0 - t) * float(_berm_std(sv, lm)) + t * float(_berm_wide(sv, lm))
        return float(_berm_std(sv, lm)) * lake_hill_atten

    _s_ovr = lambda sm, lm: S_END_M if (sm > S_END_M and sm <= 15975.0 and abs(lm) <= 44.0) else clamp(sm, S_SEC_START_M, S_END_M + 180.0)
    bbox_xz, dem_hf = build_dem_heightfield(
        cor, S_SEC_START_M, S_END_M, berm_fn=_unified_berm_fn, lat_margin_m=380.0, s_pad_m=180.0,
        nx=200, nz=200, road_drop_m=0.14, water_y_m=WATER_Y_M, clamp_berm_inner_lat_m=0.0,
        s_override_fn=_s_ovr, outer_berm_enabled=False,
    )
    dem_y_fn = lambda x, z: cor.sample_dem_y(x, z, berm_fn=_unified_berm_fn, road_drop_m=0.14, clamp_berm_inner_lat_m=0.0, s_override_fn=_s_ovr)
    return bbox_xz, dem_hf, dem_y_fn


def build_langa_lake_and_bridges_scene(
    cor: CorridorFrame, net: dict[str, Any], road_idx: RoadClearanceIndex, paved_lots: list[dict[str, Any]], rng: random.Random,
) -> dict[str, Any]:
    """Place Viewpoint Pavilion, 2 Bridge Portals, 8 Old Bridge Spans, Lang Be Raft Village, Boats, Buoys & Reeds."""
    rpoly_xz = [(float(p[0]), float(p[-1])) for p in net["river_polygons"][0]["points_xz"]]
    br_yaw = round(cor.yaw_at(15325.0), 4)
    vp_yaw = round(wrap_pi(cor.yaw_at(S_VIEWPOINT_M) - math.pi * 0.5), 4)  # -Z balcony faces +Right (Lake Tri An!)

    px_vp, pz_vp = cor.xz(S_VIEWPOINT_M, LAT_VIEWPOINT_HERO)
    px_pw, pz_pw = cor.xz(S_BRIDGE_START + 4.0, 0.0)
    px_pe, pz_pe = cor.xz(S_BRIDGE_END - 4.0, 0.0)
    heroes = [
        {"id": "hero_langa_viewpoint_rest_pavilion_01", "asset": "hero_langa_viewpoint_rest_pavilion", "asset_type": "hero_langa_viewpoint_rest_pavilion", "pos": [r2(px_vp), r2(Y_BRIDGE), r2(pz_vp)], "yaw_rad": vp_yaw, "s_m": S_VIEWPOINT_M, "lateral_m": LAT_VIEWPOINT_HERO, "pad_radius_m": 12.0, "km_tag": "km02"},
        {"id": "hero_langa_bridge_portal_west", "asset": "hero_langa_bridge_portal", "asset_type": "hero_langa_bridge_portal", "pos": [r2(px_pw), r2(Y_BRIDGE), r2(pz_pw)], "yaw_rad": br_yaw, "s_m": S_BRIDGE_START + 4.0, "lateral_m": 0.0, "pad_radius_m": 0.0, "km_tag": "km02"},
        {"id": "hero_langa_bridge_portal_east", "asset": "hero_langa_bridge_portal", "asset_type": "hero_langa_bridge_portal", "pos": [r2(px_pe), r2(Y_BRIDGE), r2(pz_pe)], "yaw_rad": round(wrap_pi(br_yaw + math.pi), 4), "s_m": S_BRIDGE_END - 4.0, "lateral_m": 0.0, "pad_radius_m": 0.0, "km_tag": "km02"},
    ]
    hero_obbs = [
        obb_corners_xz(px_vp, pz_vp, 16.8, 11.6, vp_yaw),
        obb_corners_xz(px_pw, pz_pw, 17.8, 2.4, br_yaw),
        obb_corners_xz(px_pe, pz_pe, 17.8, 2.4, br_yaw),
    ]

    lake_bldgs: list[dict[str, Any]] = []
    lake_props: list[dict[str, Any]] = []
    lake_obbs: list[list[tuple[float, float]]] = []

    # 1. Parallel historic Cau La Nga cu (8x kit_vn_langa_old_bridge_span = 276 m, lat = -14.5 m, deck Y = 44.0 m)
    for k in range(8):
        sv = 15204.25 + k * 34.5; ox, oz = cor.xz(sv, LAT_OLD_BRIDGE)
        lake_bldgs.append({"asset": "kit_vn_langa_old_bridge_span", "asset_type": "kit_vn_langa_old_bridge_span", "pos": [r2(ox), r2(Y_OLD_BRIDGE), r2(oz)], "yaw_rad": br_yaw, "s_m": r2(sv), "lateral_m": LAT_OLD_BRIDGE, "belt": 2, "scale": [1.0, 1.0, 1.0], "km_tag": "km02"})
        lake_obbs.append(obb_corners_xz(ox, oz, 8.8, 34.8, br_yaw))

    for sv in range(15175, 15480, 26):
        bx, bz = cor.xz(float(sv), 0.0); lake_obbs.append(obb_corners_xz(bx, bz, 18.0, 26.0, br_yaw))

    # 2. Iconic water-pier HV lattice pylon on engineered concrete caisson plinth (QA-V0217-P2-02 / SCEN-v0.2.17-P2-01)
    # Shifted cleanly to (s=15292, lat=-44): >=27.5m from old bridge/buoys, >=55.4m from every raft house & >=116m from 3-raft clusters.
    # hero_dong_nai_bridge_pier scaled [0.34, 0.56, 2.20] at Y=27.34 submerges cap bottom (-0.28m underwater)
    # and rises +0.70m above water (cap top Y=34.70m, 8.50x6.95m concrete island caisson);
    # pylon (4.5x4.5m base) seats flush at Y=34.65m (5cm embed into cap), no_ground_snap=True on both.
    py_x, py_z = cor.xz(15292.0, -44.0)
    lake_props.append({"asset": "hero_dong_nai_bridge_pier", "asset_type": "hero_dong_nai_bridge_pier", "pos": [r2(py_x), r2(WATER_Y_M - 6.66), r2(py_z)], "yaw_rad": br_yaw, "scale": [0.34, 0.56, 2.20], "s_m": 15292.0, "lateral_m": -44.0, "belt": 2, "no_ground_snap": True, "km_tag": "km02"})
    lake_props.append({"asset": "prop_vn_telecom_tower_lattice", "asset_type": "prop_vn_telecom_tower_lattice", "pos": [r2(py_x), r2(WATER_Y_M + 0.65), r2(py_z)], "yaw_rad": br_yaw, "s_m": 15292.0, "lateral_m": -44.0, "belt": 2, "no_ground_snap": True, "km_tag": "km02"})
    lake_obbs.append(obb_corners_xz(py_x, py_z, 26.0, 26.0, br_yaw))

    def _in_lake(wx: float, wz: float, min_shore: float) -> bool:
        return point_in_polygon_xz(wx, wz, rpoly_xz) and min(_dist_to_poly_xz(wx, wz, [rpoly_xz[i], rpoly_xz[(i + 1) % len(rpoly_xz)]]) for i in range(len(rpoly_xz))) >= min_shore

    # 3. 10x hero_langa_floating_raft_house (bright natural tints [0.95..1.06] so roofs & timber pop in sun!)
    for sv, lv, dyw in ((15235.0, -56.0, 0.08), (15345.0, -60.0, -0.10), (15415.0, -54.0, 0.14), (15270.0, -98.0, -0.06), (15385.0, -104.0, 0.12), (15112.0, 114.0, 0.18), (15195.0, 88.0, -0.12), (15262.0, 48.0, 0.06), (15350.0, 56.0, -0.14), (15420.0, 74.0, 0.09)):
        wx, wz = cor.xz(sv, lv); yw = round(wrap_pi(br_yaw + dyw), 4); obb = obb_corners_xz(wx, wz, 14.8, 10.8, yw)
        if _in_lake(wx, wz, 10.0) and not any(obb_overlap_sat(obb, prev, pad=2.5) for prev in lake_obbs):
            lake_obbs.append(obb)
            lake_bldgs.append({"asset": "hero_langa_floating_raft_house", "asset_type": "hero_langa_floating_raft_house", "pos": [r2(wx), r2(WATER_Y_M), r2(wz)], "yaw_rad": yw, "s_m": r2(sv), "lateral_m": r2(lv), "belt": 2, "scale": [1.0, 1.0, 1.0], "tint_rgb": [round(rng.uniform(0.95, 1.06), 2) for _ in range(3)], "km_tag": "km02"})

    # 4. 10x kit_vn_langa_raft_cluster_3u (mid/far Lake Tri An bay — shadow-OFF, mirror-culled!)
    for sv, lv, dyw in ((15230.0, -148.0, 0.12), (15325.0, -156.0, -0.15), (15425.0, -146.0, 0.08), (15275.0, -218.0, -0.05), (15395.0, -212.0, 0.16), (15125.0, 162.0, -0.10), (15225.0, 138.0, 0.14), (15340.0, 142.0, -0.08), (15435.0, 152.0, 0.12), (15280.0, 214.0, -0.14)):
        wx, wz = cor.xz(sv, lv); yw = round(wrap_pi(br_yaw + dyw), 4); obb = obb_corners_xz(wx, wz, 27.2, 18.6, yw)
        if _in_lake(wx, wz, 16.0) and not any(obb_overlap_sat(obb, prev, pad=4.0) for prev in lake_obbs):
            lake_obbs.append(obb)
            lake_bldgs.append({"asset": "kit_vn_langa_raft_cluster_3u", "asset_type": "kit_vn_langa_raft_cluster_3u", "pos": [r2(wx), r2(WATER_Y_M), r2(wz)], "yaw_rad": yw, "s_m": r2(sv), "lateral_m": r2(lv), "belt": 3, "scale": [1.0, 1.0, 1.0], "tint_rgb": [round(rng.uniform(0.94, 1.06), 2) for _ in range(3)], "km_tag": "km02"})

    # 5. 8x hero_langa_fishing_boat (vivid bright marine tints so authentic blue-white wooden hulls shine!)
    boat_tints = ([1.0, 1.0, 1.0], [0.96, 1.02, 1.08], [1.05, 0.99, 0.95])
    for bi, (sv, lv, dyw) in enumerate(((15235.0, -40.0, 0.55), (15342.0, -76.0, -0.55), (15295.0, -118.0, 1.25), (15400.0, -82.0, 0.60), (15135.0, 96.0, -0.55), (15255.0, 34.0, 0.72), (15325.0, 74.0, -0.95), (15405.0, 48.0, 0.48))):
        wx, wz = cor.xz(sv, lv); yw = round(wrap_pi(br_yaw + dyw), 4); obb = obb_corners_xz(wx, wz, 3.0, 9.0, yw)
        if _in_lake(wx, wz, 6.0) and not any(obb_overlap_sat(obb, prev, pad=1.5) for prev in lake_obbs):
            lake_obbs.append(obb)
            lake_props.append({"asset": "hero_langa_fishing_boat", "asset_type": "hero_langa_fishing_boat", "pos": [r2(wx), r2(WATER_Y_M), r2(wz)], "yaw_rad": yw, "s_m": r2(sv), "lateral_m": r2(lv), "belt": 1, "scale": [1.0, 1.0, 1.0], "tint_rgb": list(boat_tints[bi % len(boat_tints)]), "km_tag": "km02"})

    # 6. 6x prop_vn_river_buoy_marker (channel navigation buoys)
    for sv, lv in ((15318.0, -34.0), (15322.0, -86.0), (15330.0, -138.0), (15315.0, 30.0), (15325.0, 82.0), (15335.0, 130.0)):
        wx, wz = cor.xz(sv, lv)
        if _in_lake(wx, wz, 8.0):
            lake_props.append({"asset": "prop_vn_river_buoy_marker", "asset_type": "prop_vn_river_buoy_marker", "pos": [r2(wx), r2(WATER_Y_M), r2(wz)], "yaw_rad": 0.0, "s_m": sv, "lateral_m": lv, "belt": 2, "km_tag": "km02"})

    # 7. Curved steel bridge streetlamps along both Cau La Nga parapets (local -X arm faces inward!)
    for sv in range(15196, 15460, 42):
        for side, dyw in ((1.0, 0.0), (-1.0, math.pi)):
            lx, lz = cor.xz(float(sv), side * 7.02)
            lake_props.append({"asset": "prop_vn_bridge_lamp_single", "asset_type": "prop_vn_bridge_lamp_single", "pos": [r2(lx), r2(Y_BRIDGE + 0.42), r2(lz)], "yaw_rad": round(wrap_pi(br_yaw + dyw), 4), "s_m": float(sv), "lateral_m": r2(side * 7.02), "km_tag": "km02"})

    # 8. Lush riverbank reeds & floating water hyacinth ([REV63_RIVERBANK] >= 4; ~44 clumps framing both visible shores!)
    reeds = scatter_riverbank_reeds(
        cor, road_idx, net["river_polygons"], rng, paved_lots=paved_lots, default_water_y=WATER_Y_M,
        max_road_dist_m=280.0, reed_step_m=12.0, hyacinth_step_m=18.0, min_road_gap=4.5, min_sw_gap=2.5, max_reeds=28, max_hyacinth=18,
    )
    for r in reeds:
        r["km_tag"] = "km02"
    return {"heroes": heroes, "hero_obbs": hero_obbs, "lake_bldgs": lake_bldgs, "lake_props": lake_props, "reeds": reeds, "lake_obbs": lake_obbs}
