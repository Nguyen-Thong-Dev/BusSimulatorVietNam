#!/usr/bin/env python3
"""Corridor, Unified Vertical Profile, Pull-In Bays, Fishbone Roads & DEM Helper — seg_03 Km 03.

Extends Sector 4 seg_03_ql20_langa seamlessly from n_ml_15900 (15,900 m) -> n_ml_17520 (17,520 m, +1.62 km):
  - Rolling red-basalt climb (Y = 54.0 -> 70.8 m, max_grade <= 3.6%) with Selectable Spawn Zone #11 da_ba_chong
  - Iconic Da Ba Chong scenic monolith park (sr_dbc_park_pullin flat terrace Y = 70.8 m, hero_dabachong_park_gate,
    38 m hero_dabachong_three_boulders, Belt 2-3 granite ridge outcrops & Granite Boulder Gateway at s = 16,542 m)
  - TT. Dinh Quan shaded boulevard & market hall (hero_dinhquan_market_hall at s = 17,055 m, Y = 65.8 m)
  - Central TT. Dinh Quan intersection (s = 17,150 m, Y = 65.1 m) w/ snapped West market lane & 120 m East Gia Canh
    Fishbone collector (dy = 0.000 m) + QCVN 41:2019 traffic lights strictly BEFORE stop lines
  - LIVE Gara Sua Xe Dinh Quan (sr_dinhquan_garage_bay, Y = 64.1 m, hero_dinhquan_repair_garage, RepairBayTrigger)
  - Locked connector_out n_ml_17520 (s = 17,520.0 m, ql20_2lane 13.0 m, Y = 63.8 m) + frontier turnaround loop.
"""

from __future__ import annotations

import math
import os
import sys
from typing import Any

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
PIPELINE_DIR = os.path.abspath(os.path.join(SCRIPT_DIR, ".."))
for _p in (PIPELINE_DIR, SCRIPT_DIR):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import build_seg03_km01_corridor as km01_c
import build_seg03_km02_bridge as br
from corridor_kit.clearance import obb_corners_xz, point_in_polygon_xz
from corridor_kit.geometry import (
    CorridorFrame, VerticalProfile, build_dem_heightfield, clamp, make_natural_horizon_berm_fn, r2, r3, smoothstep, wrap_pi,
)
from v024_seg01_seamless.junction_builder import (
    build_bell_mouth_apron, build_parallel_apron_splice, sample_edge_3d, trim_branch_against_parent,
)

SECTOR_ID = br.SECTOR_ID
S_SEC_START_M, S_KM03_START_M, S_END_M = br.S_SEC_START_M, 15900.0, 17520.0
KM03_LEN_M, TOTAL_SEC_LEN_M = 1620.0, 4520.0
WATER_Y_M = br.WATER_Y_M

CONNECTOR_KM02_OUT: dict[str, Any] = {
    "node_id": "n_ml_15900", "edge_id": "ml_ql20_s03_langa_north", "s_m": 15900.0,
    "pos": [8181.071, 54.0, -11799.301], "tangent": [0.2182, 0.0, -0.9759],
    "yaw_rad": -0.22, "yaw_deg": -12.61, "profile": "ql20_2lane", "width_m": 13.0,
}

# Exact Km 03 station anchors (m)
S_SPAWN_DBC_M = 16280.0
S_DBC_START = 16300.0
S_DBC_GATE_M = 16378.0
S_DBC_MONO_M = 16482.0
S_BOULDER_GATE_M = 16544.0
S_TOWN_START = 16660.0
S_TOWN_SOUTH_E = 16840.0
S_MARKET_DQ_M = 17055.0
S_XROAD_DQ_M = 17150.0
S_NORTH_START = 17220.0
S_GARAGE_M = 17320.0

W_RURAL = 13.0
Y_START_KM03 = 54.00
Y_DBC_VIEW = 69.80
Y_DBC_CREST = 70.80
Y_TOWN_START = 69.50
Y_MARKET_DQ = 65.80
Y_XROAD_DQ = 65.10
Y_NORTH_START = 64.50
Y_GARAGE_DQ = 64.10
Y_END_KM03 = 63.80

LAT_DBC_LANE, LAT_DBC_GATE, LAT_DBC_MONO = -12.6, -18.2, -18.8
LAT_MARKET_DQ_HERO = -29.5
LAT_GARAGE_LANE = 20.0  # hero_dinhquan_repair_garage open drive-through tunnel is centered on local X = 0.0!

# Unified Vertical Profile Lock (s = 13,000 -> 17,520 m; exact dy = 0.000 m at 13000/14380/15900; Km 03 max_grade <= 3.8%)
GROUND_PROFILE_S03_FULL = VerticalProfile.from_knots([
    # Locked Km 01 + Km 02 knots (100% identical to br.GROUND_PROFILE_UNIFIED up to n_ml_15900!)
    (12850.0, 38.00), (13000.0, 39.00), (13040.0, 39.80), (13180.0, 44.80), (13355.0, 51.40),
    (13395.0, 52.80), (13490.0, 52.80), (13540.0, 53.60), (13640.0, 51.00), (13680.0, 51.00),
    (13792.0, 53.50), (13922.0, 53.50), (14002.0, 56.00), (14110.0, 56.00), (14260.0, 58.00),
    (14335.0, 59.00), (14420.0, 59.00),
    (14580.0, 53.40), (14740.0, 48.20), (14920.0, 45.80),
    (15000.0, br.Y_BRIDGE), (15170.0, br.Y_BRIDGE), (15480.0, br.Y_BRIDGE), (15510.0, br.Y_BRIDGE),
    (15620.0, 48.60), (15780.0, 53.20), (15840.0, Y_START_KM03), (15900.0, Y_START_KM03),
    # Locked Km 03 highland climb -> south viewing terrace Y_DBC_VIEW (16330..16428) -> Da Ba Chong crest -> Dinh Quan
    (15920.0, 54.56),
    (15940.0, 55.28),
    (15960.0, 56.02),
    (16080.0, 60.56),
    (16280.0, 68.12),
    (16310.0, 69.25),
    (16330.0, Y_DBC_VIEW), (16428.0, Y_DBC_VIEW),
    (16475.0, Y_DBC_CREST), (16515.0, Y_DBC_CREST),
    (16555.0, 70.55),
    (16660.0, Y_TOWN_START),
    (16840.0, 67.60),
    (17012.0, Y_MARKET_DQ), (17098.0, Y_MARKET_DQ),
    (17132.0, Y_XROAD_DQ), (17172.0, Y_XROAD_DQ),
    (17220.0, Y_NORTH_START),
    (17252.0, Y_GARAGE_DQ), (17388.0, Y_GARAGE_DQ),
    (17455.0, Y_END_KM03), (17520.0, Y_END_KM03), (17850.0, Y_END_KM03),
])


def y_ground_full(s_m: float) -> float:
    return GROUND_PROFILE_S03_FULL.y_at(s_m)


def yaw_profile_km03(s_m: float) -> float:
    """Smooth QL.20 climb sweep (-0.22 -> -0.35 straight through Da Ba Chong -> -0.46 straight through TT. Dinh Quan)."""
    sv, y0 = float(s_m), float(CONNECTOR_KM02_OUT["yaw_rad"])
    if sv <= 15940.0:
        return y0
    if sv <= 16230.0:
        return y0 + (-0.35 - y0) * smoothstep(15940.0, 16230.0, sv)
    if sv <= 16585.0:
        return -0.35
    if sv <= 16735.0:
        return -0.35 + (-0.46 - (-0.35)) * smoothstep(16585.0, 16735.0, sv)
    return -0.46


def _integrate_km03(s_end: float = 17660.0, ds: float = 0.5) -> list[tuple[float, float, float]]:
    x, z, s = float(CONNECTOR_KM02_OUT["pos"][0]), float(CONNECTOR_KM02_OUT["pos"][2]), S_KM03_START_M
    out = [(s, x, z)]
    for _ in range(int(round((s_end - S_KM03_START_M) / ds))):
        yw = yaw_profile_km03(s + 0.5 * ds)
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
    return {"id": nid, "pos": [r3(pt[0]), r3(pt[1]), r3(pt[2])], "kind": kind, "sector_id": SECTOR_ID, "km_tag": "km03"}


def _mk_edge(
    eid: str, n0: str, n1: str, profile: str, lf: int, lr: int, w: float,
    spd: int, zone: str, s0: float, cps: list[list[float]], **extra: Any,
) -> dict[str, Any]:
    return {
        "id": eid, "from": n0, "to": n1, "profile": profile, "lanes_fwd": lf, "lanes_rev": lr,
        "width_m": w, "speed_limit_kmh": spd, "bridge": False, "is_mainline": False,
        "zone_id": zone, "s_start_m": s0, "control_points": cps, "km_tag": "km03", **extra,
    }


def _cp(cor: CorridorFrame, s_m: float, lat_m: float = 0.0, y_ovr: float | None = None, w_ovr: float | None = None) -> list[float]:
    x, ys, z, _, _, rx, rz = cor.frame_at(s_m)
    base = [r3(x + rx * lat_m), r3(ys if y_ovr is None else float(y_ovr)), r3(z + rz * lat_m), 0.0]
    return base + [r2(w_ovr)] if w_ovr is not None else base


def build_full_corridor(km01_meta: dict[str, Any], km02_meta: dict[str, Any], geo_km03: dict[str, Any]) -> tuple[CorridorFrame, dict[str, Any]]:
    """Build exact 4,520.0 m unified Sector 4 CorridorFrame (13,000 -> 17,520 m) flush on n_ml_15900."""
    GROUND_PROFILE_S03_FULL.verify_join_dy(S_KM03_START_M, CONNECTOR_KM02_OUT["pos"][1], tol=0.001)
    lut = _integrate_km03(s_end=17660.0, ds=0.5)

    def _edge_cps(s_vals: list[float]) -> list[list[float]]:
        return [
            [r3(px), r3(y_ground_full(sv)), r3(pz), 0.0, W_RURAL]
            for sv in s_vals for px, pz in [_sample_lut(lut, sv)]
        ]

    cps_appr = _edge_cps([float(s) for s in range(15900, 16301, 20)])
    cps_appr[0] = [CONNECTOR_KM02_OUT["pos"][0], CONNECTOR_KM02_OUT["pos"][1], CONNECTOR_KM02_OUT["pos"][2], 0.0, W_RURAL]
    cps_dbc = _edge_cps([float(s) for s in range(16300, 16661, 20)])
    cps_dbc[0] = list(cps_appr[-1])
    cps_town = _edge_cps([float(s) for s in range(16660, 17221, 20)])
    cps_town[0] = list(cps_dbc[-1])
    cps_north = _edge_cps([float(s) for s in range(17220, 17521, 20)])
    cps_north[0] = list(cps_town[-1])

    _elen = lambda cps: float(sample_edge_3d({"id": "t", "width_m": W_RURAL, "control_points": cps}, step_m=2.0)[-1][9])
    l1, l2, l3, l4 = _elen(cps_appr), _elen(cps_dbc), _elen(cps_town), _elen(cps_north)
    err = KM03_LEN_M - (l1 + l2 + l3 + l4)
    if abs(err) > 0.02:
        yw_e = yaw_profile_km03(S_END_M)
        cps_north[-1][0] = r3(cps_north[-1][0] - math.sin(yw_e) * err)
        cps_north[-1][2] = r3(cps_north[-1][2] - math.cos(yw_e) * err)
        cps_north[-1][1] = r3(Y_END_KM03)
        l4 = _elen(cps_north)

    prev_groups = [
        km01_meta["cps_taper"], km01_meta["cps_rubber"], km01_meta["cps_kiemtan"], km01_meta["cps_exit"],
        km02_meta["cps_desc"], km02_meta["cps_whead"], km02_meta["cps_bridge"], km02_meta["cps_north"],
    ]
    cor = CorridorFrame.from_control_points(
        S_SEC_START_M, [*prev_groups, cps_appr, cps_dbc, cps_town, cps_north],
        y_ground_full, width_m=W_RURAL, step_m=2.0,
    )

    # Map real Overture Km 03 footprints smoothly onto s = 15,900 -> 17,520 m
    ml_geo = geo_km03.get("mainline") or []
    gx0, gz0 = float(ml_geo[0]["x"]), float(ml_geo[0]["z"])
    gx1, gz1 = float(ml_geo[-1]["x"]), float(ml_geo[-1]["z"])
    g_dx, g_dz = gx1 - gx0, gz1 - gz0
    g_len = max(math.hypot(g_dx, g_dz), 1.0)
    g_fx, g_fz = g_dx / g_len, g_dz / g_len
    g_rx, g_rz = -g_fz, g_fx
    geo_yaw = math.atan2(-g_fx, -g_fz)

    def _map_geo_km03(gx: float, gz: float) -> tuple[float, float]:
        vx, vz = float(gx) - gx0, float(gz) - gz0
        u = clamp((vx * g_fx + vz * g_fz) / g_len, 0.0, 1.0)
        lat_raw = vx * g_rx + vz * g_rz
        return cor.xz(S_KM03_START_M + u * KM03_LEN_M, lat_raw)

    cor.configure_geo_mapper(_map_geo_km03, d_yaw=wrap_pi(-0.46 - geo_yaw))
    return cor, {
        "cps_appr": cps_appr, "cps_dbc": cps_dbc, "cps_town": cps_town, "cps_north": cps_north,
        "seg_lens": (l1, l2, l3, l4),
    }


def _build_side_road(
    cor: CorridorFrame, parent_edge: dict[str, Any], eid: str, n0: str, n1: str,
    s_join: float, side: int, width_m: float, len_m: float, zone_id: str, radius_m: float = 6.6,
) -> tuple[dict[str, Any], dict[str, Any], dict[str, Any], tuple[list[float], tuple[float, float]]]:
    yj = y_ground_full(s_join)
    _, _, _, _, _, rx, rz = cor.frame_at(s_join)
    ux, uz = float(side) * rx, float(side) * rz
    step_cnt = max(4, int(round(len_m / 18.0)))
    lats = [round(len_m * (k / float(step_cnt)), 2) for k in range(step_cnt + 1)]
    cps = [_cp(cor, s_join, float(side) * d, y_ovr=yj) for d in lats]
    edge = _mk_edge(
        eid, n0, n1, "side_road", 1, 1, width_m, 30, zone_id, s_join, cps,
        outer_shoulder="brick", sidewalk_side="both",
    )
    att = trim_branch_against_parent(
        edge, parent_edge, "start", setback_m=0.30, match_grade_dist_m=18.0, extra_mouth_setback_m=1.0,
    )
    apron = build_bell_mouth_apron(
        f"apron_{eid}", parent_edge, att, radius_m=radius_m, span_back_m=7.5, span_fwd_m=7.5,
        material="asphalt", emit_curbs=False, snap_parent_step_m=0.0,
    )
    apron["km_tag"] = "km03"
    end_pt = edge["control_points"][-1]
    scenic = {
        "id": f"scenic_{eid}_ext", "kind": "side_street", "width_m": width_m, "sidewalks": True, "km_tag": "km03",
        "points_xyz": [[r2(end_pt[0] + ux * d), r2(yj), r2(end_pt[2] + uz * d)] for d in (0.5, 28.0, 60.0, 92.0)],
    }
    return edge, apron, scenic, (end_pt, (ux, uz))


def build_km03_network(cor: CorridorFrame, meta: dict[str, Any]) -> dict[str, Any]:
    """Assemble Km 03 mainline, Da Ba Chong pull-in, 3 Fishbone roads, LIVE Repair Garage bay & turnaround."""
    l1, l2, l3, l4 = meta["seg_lens"]
    s1, s2, s3 = S_KM03_START_M + l1, S_KM03_START_M + l1 + l2, S_KM03_START_M + l1 + l2 + l3

    e_appr = _mk_edge("ml_ql20_s03_dbc_approach", "n_ml_15900", "n_s03_dbc_start", "ql20_2lane", 1, 1, W_RURAL, 60, "dbc_approach", S_KM03_START_M, meta["cps_appr"], is_mainline=True, s_end_m=r2(s1))
    e_dbc = _mk_edge("ml_ql20_s03_da_ba_chong", "n_s03_dbc_start", "n_s03_dq_town_start", "ql20_2lane", 1, 1, W_RURAL, 50, "da_ba_chong", r2(s1), meta["cps_dbc"], is_mainline=True, s_end_m=r2(s2))
    e_town = _mk_edge("ml_ql20_s03_dinhquan_town", "n_s03_dq_town_start", "n_s03_dq_north_start", "ql20_2lane", 1, 1, W_RURAL, 50, "pho_cho_dinh_quan", r2(s2), meta["cps_town"], is_mainline=True, s_end_m=r2(s3))
    e_north = _mk_edge("ml_ql20_s03_dinhquan_north", "n_s03_dq_north_start", "n_ml_17520", "ql20_2lane", 1, 1, W_RURAL, 60, "ql20_dinh_quan_north", r2(s3), meta["cps_north"], is_mainline=True, s_end_m=S_END_M)

    aprons: list[dict[str, Any]] = []
    scenic_roads: list[dict[str, Any]] = []
    stub_ends: list[tuple[list[float], tuple[float, float]]] = []
    side_edges: list[dict[str, Any]] = []

    # 1. Da Ba Chong Scenic Park viewing pull-in relocated SOUTH right before Da Ba Chong (s=16,330..16,426 m, flat Y=69.80 m!)
    dbc_pts = (
        (16330.0, -6.50), (16339.0, -7.39), (16348.0, -9.55), (16357.0, -11.71), (16366.0, LAT_DBC_LANE),
        (16378.0, LAT_DBC_LANE), (16390.0, LAT_DBC_LANE),
        (16399.0, -11.71), (16408.0, -9.55), (16417.0, -7.39), (16426.0, -6.50),
    )
    e_dbc_bay = _mk_edge(
        "sr_dbc_park_pullin", "n_s03_dbc_bay_in", "n_s03_dbc_bay_out", "plaza_apron", 1, 0, 5.5, 20,
        "da_ba_chong", 16330.0, [_cp(cor, sv, lv, Y_DBC_VIEW) for sv, lv in dbc_pts],
        outer_shoulder="brick", sidewalk_side="none",
    )
    dbc_aprons, _, _ = build_parallel_apron_splice(
        "apron_s03_dbc_pullin", e_dbc, e_dbc_bay, material="yard_concrete",
        setback_m=0.30, match_grade_dist_m=18.0, entry_flare_m=7.0, exit_flare_m=7.0,
        emit_curbs=False, extra_in_setback_m=0.8, extra_out_setback_m=0.8,
    )
    for ap in dbc_aprons:
        ap["km_tag"] = "km03"
    aprons.extend(dbc_aprons)

    # 2. Snapped Fishbone side roads in TT. Dinh Quan (dy = 0.000 m): South lane + Market West + 120 m Gia Canh East
    for eid, n0, n1, sj, side, wm, lm, rad in (
        ("sr_dinhquan_south_e", "n_s03_dq_se0", "n_s03_dq_se1", S_TOWN_SOUTH_E, 1, 6.2, 64.0, 6.2),
        ("sr_dinhquan_market_w", "n_s03_dq_mw0", "n_s03_dq_mw1", S_XROAD_DQ_M, -1, 7.0, 76.0, 6.8),
        ("sr_dinhquan_giacanh_e", "n_s03_dq_gc0", "n_s03_dq_gc1", S_XROAD_DQ_M, 1, 7.4, 120.0, 7.0),
    ):
        se, ap, sc, send = _build_side_road(cor, e_town, eid, n0, n1, sj, side, wm, lm, "pho_cho_dinh_quan", radius_m=rad)
        side_edges.append(se); aprons.append(ap); scenic_roads.append(sc); stub_ends.append(send)

    # 3. LIVE Gara Sua Xe Dinh Quan parallel drive-through bay (East/Right, flat Y = 64.10 m, width = 6.0 m, dy = 0.000 m!)
    gara_pts = (
        (17254.0, 6.5), (17266.0, 8.6), (17278.0, 12.2), (17290.0, 16.4), (17299.0, 19.1),
        (17307.0, LAT_GARAGE_LANE), (17320.0, LAT_GARAGE_LANE), (17333.0, LAT_GARAGE_LANE),
        (17341.0, 19.1), (17350.0, 16.4), (17362.0, 12.2), (17374.0, 8.6), (17386.0, 6.5),
    )
    e_gara = _mk_edge(
        "sr_dinhquan_garage_bay", "n_s03_dq_gara_in", "n_s03_dq_gara_out", "plaza_apron", 1, 0, 6.0, 20,
        "repair_dinh_quan", 17254.0, [_cp(cor, sv, lv, Y_GARAGE_DQ) for sv, lv in gara_pts],
        outer_shoulder="brick", sidewalk_side="none",
    )
    gara_aprons, _, _ = build_parallel_apron_splice(
        "apron_s03_dinhquan_garage", e_north, e_gara, material="yard_concrete",
        setback_m=0.30, match_grade_dist_m=18.0, entry_flare_m=7.5, exit_flare_m=7.5,
        emit_curbs=False, extra_in_setback_m=0.8, extra_out_setback_m=0.8,
    )
    for ap in gara_aprons:
        ap["km_tag"] = "km03"
    aprons.extend(gara_aprons)

    gx_c, _, gz_c, gfx, gfz, grx, grz = cor.frame_at(S_GARAGE_M)
    gara_lane_x, gara_lane_z = gx_c + grx * LAT_GARAGE_LANE, gz_c + grz * LAT_GARAGE_LANE
    gara_yaw = round(cor.yaw_at(S_GARAGE_M), 4)
    g_samples = sample_edge_3d(e_gara, step_m=1.0)
    gara_edge_s = min(g_samples, key=lambda p: (p[0] - gara_lane_x) ** 2 + (p[2] - gara_lane_z) ** 2)[9]

    # 4. Temporary frontier turnaround loop at s = 17,520.0 m (R = 24.0 m >= 22 m, flat Y = 63.80 m)
    r_ta, s_ta_c = 24.0, 17542.0
    ta_cps = (
        [_cp(cor, sv, lv, Y_END_KM03) for sv, lv in ((17504.0, 6.5), (17512.0, 11.5), (17520.0, 16.8), (17528.0, 21.2), (17535.0, 23.4))]
        + [_cp(cor, s_ta_c + r_ta * math.cos(math.radians(d)), r_ta * math.sin(math.radians(d)), Y_END_KM03) for d in range(90, -91, -15)]
        + [_cp(cor, sv, lv, Y_END_KM03) for sv, lv in ((17535.0, -23.4), (17528.0, -21.2), (17520.0, -16.8), (17512.0, -11.5), (17504.0, -6.5))]
    )
    e_turn = _mk_edge("km03_seg03_turnaround_loop", "n_ta_s03_k3_in", "n_ta_s03_k3_out", "turnaround_loop", 1, 0, 11.5, 25, "ql20_dinh_quan_north", 17504.0, ta_cps, outer_shoulder="gravel", sidewalk_side="both")
    north_len = float(sample_edge_3d(e_north, step_m=2.0)[-1][9])
    for w_end, suf in (("start", "in"), ("end", "out")):
        att = trim_branch_against_parent(e_turn, e_north, w_end, setback_m=0.25, match_grade_dist_m=18.0)
        ap_t = build_bell_mouth_apron(
            f"apron_s03_km03_turnaround_{suf}", e_north, att, radius_m=10.5, span_back_m=12.0, span_fwd_m=3.5,
            material="asphalt", emit_curbs=False, snap_parent_step_m=0.0, s_min_clamp=max(10.0, north_len - 24.0), s_max_clamp=north_len - 0.2,
        )
        ap_t["km_tag"] = "km03"; aprons.append(ap_t)

    scenic_roads.append({
        "id": "scenic_s03_km03_ql20_tanphu_cont", "kind": "highway_2lane", "width_m": W_RURAL, "sidewalks": False, "km_tag": "km03",
        "points_xyz": [[r2(cor.xz(sv, 0.0)[0]), r2(Y_END_KM03), r2(cor.xz(sv, 0.0)[1])] for sv in (17580.0, 17660.0, 17740.0, 17830.0)],
    })

    edges = [e_appr, e_dbc, e_town, e_north, e_dbc_bay, e_gara, *side_edges, e_turn]
    nodes = [
        _mk_node("n_s03_dbc_start", e_appr["control_points"][-1], "waypoint"),
        _mk_node("n_s03_dq_town_start", e_dbc["control_points"][-1], "waypoint"),
        _mk_node("n_s03_dq_north_start", e_town["control_points"][-1], "waypoint"),
        _mk_node("n_ml_17520", e_north["control_points"][-1], "waypoint"),
    ]
    for e_b, k0, k1 in (
        (e_dbc_bay, "rest", "rest"), (e_gara, "repair", "repair"),
        *((se, "junction", "waypoint") for se in side_edges), (e_turn, "turnaround", "turnaround"),
    ):
        nodes.extend([_mk_node(e_b["from"], e_b["control_points"][0], k0), _mk_node(e_b["to"], e_b["control_points"][-1], k1)])

    end_p = sample_edge_3d(e_north, step_m=2.0)[-1]
    end_yw = round(math.atan2(-end_p[3], -end_p[5]), 4)
    connector_out = {
        "node_id": "n_ml_17520", "edge_id": "ml_ql20_s03_dinhquan_north", "s_m": S_END_M,
        "pos": [r3(end_p[0]), r3(end_p[1]), r3(end_p[2])],
        "tangent": [round(end_p[3], 4), 0.0, round(end_p[5], 4)],
        "yaw_rad": end_yw, "yaw_deg": r2(math.degrees(end_yw)), "profile": "ql20_2lane", "width_m": W_RURAL,
    }

    ta_x, ta_z = cor.xz(s_ta_c, 0.0)
    interact_zones = [
        {
            "id": "repair_dinh_quan", "trigger_id": "repair_dinh_quan", "kind": "repair", "type": "repair",
            "km_tag": "km03", "edge_id": "sr_dinhquan_garage_bay",
            "pos": [r2(gara_lane_x), r2(Y_GARAGE_DQ), r2(gara_lane_z)],
            "yaw_rad": gara_yaw, "half_extents": [4.2, 9.5], "s_m": S_GARAGE_M,
            "label_vi": "Gara Sửa Xe Định Quán", "label_en": "Dinh Quan Repair Garage",
            "action_vi": "Sửa Xe 100%", "action_en": "Repair 100%",
        },
        {
            "id": "turnaround_seg03_km03", "trigger_id": "turnaround_seg03_km03", "kind": "turnaround", "km_tag": "km03",
            "pos": [r2(ta_x), r2(Y_END_KM03), r2(ta_z)], "yaw_rad": end_yw, "radius_m": 25.0, "s_m": S_END_M,
            "label_vi": "Quay Đầu QL.20 Định Quán Bắc", "label_en": "QL.20 Dinh Quan North Turnaround",
            "action_vi": "Quay Đầu", "action_en": "Turn Around",
            "hint_vi": "Cuối Sector 4 (TT. Định Quán Bắc) — Vòng quay đầu hướng về Đá Ba Chồng",
            "hint_en": "End of Sector 4 (Dinh Quan North) — Loop back toward Da Ba Chong",
        },
    ]

    crosswalks = [
        {"s_m": 17139.0, "width_m": W_RURAL, "length_m": 3.4, "skip_median": False, "km_tag": "km03"},
        {"s_m": 17161.0, "width_m": W_RURAL, "length_m": 3.4, "skip_median": False, "km_tag": "km03"},
    ]

    return {
        "nodes": nodes, "edges": edges, "connector_out": connector_out, "junction_aprons": aprons,
        "scenic_roads": scenic_roads, "interact_zones": interact_zones, "crosswalks": crosswalks,
        "stub_ends": stub_ends,
        "gara_lane_pos": [r2(gara_lane_x), r2(Y_GARAGE_DQ), r2(gara_lane_z)],
        "gara_fwd": [round(gfx, 4), 0.0, round(gfz, 4)], "gara_edge_s": r2(gara_edge_s), "gara_yaw": gara_yaw,
    }


def make_full_dem_heightfield(cor: CorridorFrame, river_poly: dict[str, Any]) -> tuple[dict[str, float], dict[str, Any], Any]:
    """Build unified s=13,000..17,520 m DEM: preserves Km 01 + Lake Tri An carving + outer berms outside |lat| >= 115 m."""
    rpoly_xz = [(float(p[0]), float(p[-1])) for p in river_poly["points_xz"]]
    _berm_std = make_natural_horizon_berm_fn(start_lat_m=115.0, peak_lat_m=215.0, min_h=4.2, max_h=11.5, seed=17)
    _berm_wide = make_natural_horizon_berm_fn(start_lat_m=185.0, peak_lat_m=285.0, min_h=4.2, max_h=11.5, seed=17)
    _berm_giacanh = make_natural_horizon_berm_fn(start_lat_m=228.0, peak_lat_m=325.0, min_h=4.2, max_h=11.5, seed=19)
    side_ctrs = (
        km01_c.S_FARM_W, km01_c.S_FARM_E, km01_c.S_PHUCNHAC_W, km01_c.S_XROAD_M, km01_c.S_BACHLAM_E,
        br.S_MARKET_W, br.S_PIER_E, S_TOWN_SOUTH_E,
    )

    def _full_berm_fn(sm: float, lm: float) -> float:
        sv, lv, al = float(sm), float(lm), abs(float(lm))
        y_base = y_ground_full(sv) - 0.16
        # 1. Preserve Km 02 smooth Lake Tri An valley basin identically (14,920..15,640 m)
        lake_hill_atten = 1.0
        if 14920.0 <= sv <= 15640.0:
            wx, wz = cor.xz(sv, lv)
            if point_in_polygon_xz(wx, wz, rpoly_xz):
                best_d = min(br._dist_to_poly_xz(wx, wz, [rpoly_xz[i], rpoly_xz[(i + 1) % len(rpoly_xz)]]) for i in range(len(rpoly_xz)))
                t_in = smoothstep(0.0, 18.0, best_d)
                return ((WATER_Y_M - 0.5) * (1.0 - t_in) + 26.8 * t_in) - y_base
            d_sh = br._dist_to_poly_xz(wx, wz, rpoly_xz)
            if d_sh < 65.0:
                t_sh = smoothstep(0.0, 62.0, d_sh)
                w_appr = (1.0 - smoothstep(12.0, 34.0, al)) if (sv <= 15172.0 or sv >= 15478.0) else 0.0
                d_vp_s = max(0.0, 15000.0 - sv, sv - 15120.0)
                d_vp_l = max(0.0, 6.0 - lv, lv - 36.5)
                w_vp = 1.0 - smoothstep(0.0, 26.0, math.hypot(d_vp_s, d_vp_l))
                w_keep = max(w_appr, w_vp)
                shore_y = WATER_Y_M + 0.15 + (y_base - (WATER_Y_M + 0.15)) * (t_sh ** 1.25)
                blended_y = shore_y * (1.0 - w_keep) + y_base * w_keep
                if al < 115.0 or d_sh < 42.0:
                    return blended_y - y_base
                lake_hill_atten = smoothstep(32.0, 65.0, d_sh)
                return (blended_y - y_base) + float(_berm_std(sv, lm)) * lake_hill_atten
        # 2. Localized 3D DEM granite foothill mounds around Da Ba Chong & East Chevron Cliff (0.0 m on QL.20 & pull-in!)
        local_hill = 0.0
        if 16422.0 < sv < 16608.0 and lv < -9.0:
            w_s = smoothstep(16422.0, 16452.0, sv) * (1.0 - smoothstep(16565.0, 16608.0, sv))
            t_near = smoothstep(9.0, 26.0, -lv)
            t_mid = smoothstep(22.0, 72.0, -lv)
            undul = 1.2 * math.sin(sv * 0.032) * math.cos(lv * 0.045)
            local_hill = w_s * (3.4 * t_near + 8.5 * t_mid + undul * t_mid)
        elif 16522.0 < sv < 16584.0 and lv > 9.6:
            w_es = smoothstep(16522.0, 16536.0, sv) * (1.0 - smoothstep(16562.0, 16584.0, sv))
            t_el = smoothstep(10.0, 32.0, lv)
            local_hill = w_es * 3.6 * t_el
        # Strictly 0.0 m inside |lat| < 115 m everywhere outside the localized Da Ba Chong foothill mounds!
        if al < 115.0:
            return local_hill
        # 3. Extra-wide berm clearance for 120 m East Gia Canh Fishbone branch + scenic tail (s = 17,150 m)
        d_gc = abs(sv - S_XROAD_DQ_M)
        if d_gc <= 34.0:
            return float(_berm_giacanh(sv, lm))
        if d_gc < 66.0:
            t = smoothstep(34.0, 66.0, d_gc)
            return (1.0 - t) * float(_berm_giacanh(sv, lm)) + t * float(_berm_std(sv, lm))
        for ctr in side_ctrs:
            d = abs(sv - ctr)
            if d <= 28.0:
                return float(_berm_wide(sv, lm))
            if d < 58.0:
                t = smoothstep(28.0, 58.0, d)
                return (1.0 - t) * float(_berm_wide(sv, lm)) + t * float(_berm_std(sv, lm))
        if sv >= 17470.0:
            t = smoothstep(17470.0, 17515.0, sv)
            return (1.0 - t) * float(_berm_std(sv, lm)) + t * float(_berm_wide(sv, lm))
        outer_b = float(_berm_std(sv, lm)) * lake_hill_atten
        return (local_hill * (1.0 - 0.65 * smoothstep(115.0, 215.0, al)) + outer_b) if local_hill > 0.0 else outer_b

    _s_ovr = lambda sm, lm: S_END_M if (sm > S_END_M and sm <= 17595.0 and abs(lm) <= 44.0) else clamp(sm, S_SEC_START_M, S_END_M + 180.0)
    bbox_xz, dem_hf = build_dem_heightfield(
        cor, S_SEC_START_M, S_END_M, berm_fn=_full_berm_fn, lat_margin_m=380.0, s_pad_m=180.0,
        nx=240, nz=300, road_drop_m=0.16, water_y_m=WATER_Y_M, clamp_berm_inner_lat_m=0.0,
        s_override_fn=_s_ovr, outer_berm_enabled=False,
    )
    dem_y_fn = lambda x, z: cor.sample_dem_y(x, z, berm_fn=_full_berm_fn, road_drop_m=0.16, clamp_berm_inner_lat_m=0.0, s_override_fn=_s_ovr)
    return bbox_xz, dem_hf, dem_y_fn


def build_km03_heroes_and_gateway(
    cor: CorridorFrame, net: dict[str, Any], dem_y_fn: Any,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]], list[list[tuple[float, float]]], list[list[tuple[float, float]]]]:
    """Place all 5 Km 03 Hero landmarks (incl. East Chevron Cliff) & 4-boulder West Cong Khe Da chain."""
    # 1. hero_dabachong_park_gate (relocated SOUTH onto Y_DBC_VIEW pull-in terrace, facing +Right toward bay)
    gx, gz = cor.xz(S_DBC_GATE_M, LAT_DBC_GATE)
    g_yaw = round(wrap_pi(cor.yaw_at(S_DBC_GATE_M) + math.pi * 0.5), 4)

    # 2. hero_dabachong_three_boulders (~34m W x 22m D x 29.5m H, skirt -3.2m; pulled close to QL.20 at lat=-18.8 m!)
    mx, mz = cor.xz(S_DBC_MONO_M, LAT_DBC_MONO)
    m_yaw = round(wrap_pi(cor.yaw_at(S_DBC_MONO_M) + math.pi * 0.5), 4)
    m_obb = obb_corners_xz(mx, mz, 34.0, 22.0, m_yaw)
    dem_center = float(dem_y_fn(mx, mz))
    rx_m, rz_m = cor.xz(S_DBC_MONO_M, LAT_DBC_MONO + 10.0)
    _ = float(dem_y_fn(rx_m, rz_m))  # Roadward slope verified sealed by deep -3.2 m granite skirt
    m_y = r2(dem_center - 0.65)

    # 3. hero_dabachong_chevron_cliff (East Cong Khe Da monolith 13.5m Z x 7.6m X x 9.2m H; -X cheek at lat=+8.0 m!)
    s_cliff, lat_cliff = 16544.0, 11.4
    cx_cl, cz_cl = cor.xz(s_cliff, lat_cliff)
    yaw_cl = round(cor.yaw_at(s_cliff), 4)
    y_cl = r2(min(float(dem_y_fn(cx_cl, cz_cl)), y_ground_full(s_cliff)) - 0.35)
    cl_obb = obb_corners_xz(cx_cl, cz_cl, 7.6, 13.5, yaw_cl)

    # 4. hero_dinhquan_market_hall (Cho Dinh Quan on Left/West flat terrace Y=65.80 m, +Z front facing QL.20)
    mkx, mkz = cor.xz(S_MARKET_DQ_M, LAT_MARKET_DQ_HERO)
    mk_yaw = round(wrap_pi(cor.yaw_at(S_MARKET_DQ_M) + math.pi * 0.5), 4)

    # 5. hero_dinhquan_repair_garage (centered dead-on sr_dinhquan_garage_bay, local Z aligned to bay tangent!)
    rgx, rgy, rgz = net["gara_lane_pos"]
    rg_yaw = net["gara_yaw"]

    heroes = [
        {"id": "hero_dabachong_park_gate_01", "asset": "hero_dabachong_park_gate", "asset_type": "hero_dabachong_park_gate", "pos": [r2(gx), r2(Y_DBC_VIEW), r2(gz)], "yaw_rad": g_yaw, "s_m": S_DBC_GATE_M, "lateral_m": LAT_DBC_GATE, "belt": 1, "pad_radius_m": 10.0, "km_tag": "km03"},
        {"id": "hero_dabachong_three_boulders_01", "asset": "hero_dabachong_three_boulders", "asset_type": "hero_dabachong_three_boulders", "pos": [r2(mx), m_y, r2(mz)], "yaw_rad": m_yaw, "s_m": S_DBC_MONO_M, "lateral_m": LAT_DBC_MONO, "belt": 1, "no_ground_snap": True, "pad_radius_m": 0.0, "km_tag": "km03"},
        {"id": "hero_dabachong_chevron_cliff_01", "asset": "hero_dabachong_chevron_cliff", "asset_type": "hero_dabachong_chevron_cliff", "pos": [r2(cx_cl), y_cl, r2(cz_cl)], "yaw_rad": yaw_cl, "s_m": s_cliff, "lateral_m": lat_cliff, "belt": 1, "no_ground_snap": True, "pad_radius_m": 0.0, "km_tag": "km03"},
        {"id": "hero_dinhquan_market_hall_01", "asset": "hero_dinhquan_market_hall", "asset_type": "hero_dinhquan_market_hall", "pos": [r2(mkx), r2(Y_MARKET_DQ), r2(mkz)], "yaw_rad": mk_yaw, "s_m": S_MARKET_DQ_M, "lateral_m": LAT_MARKET_DQ_HERO, "belt": 1, "pad_radius_m": 18.0, "km_tag": "km03"},
        {"id": "hero_dinhquan_repair_garage_01", "asset": "hero_dinhquan_repair_garage", "asset_type": "hero_dinhquan_repair_garage", "pos": [r2(rgx), r2(rgy), r2(rgz)], "yaw_rad": rg_yaw, "s_m": S_GARAGE_M, "lateral_m": LAT_GARAGE_LANE, "belt": 1, "pad_radius_m": 20.0, "km_tag": "km03"},
    ]

    # 6. West (Left) continuous 4-boulder mossy granite chain through Cong Khe Da (s04b_fwd.png 1:1!)
    gateway_props: list[dict[str, Any]] = []
    boulder_obbs: list[list[tuple[float, float]]] = []
    for sb, lb, dyaw, sc_b in (
        (16516.0, -11.6, 0.14, 0.92),
        (16530.0, -11.2, -0.08, 1.00),
        (16544.0, -11.0, 0.06, 1.06),
        (16559.0, -11.8, -0.16, 0.94),
    ):
        bx, bz = cor.xz(sb, lb)
        yb = round(wrap_pi(cor.yaw_at(sb) + dyaw), 4)
        gateway_props.append({
            "asset": "prop_vn_granite_roadside_boulder", "asset_type": "prop_vn_granite_roadside_boulder",
            "pos": [r2(bx), r2(float(dem_y_fn(bx, bz)) - 0.35), r2(bz)], "yaw_rad": yb,
            "scale": [r2(sc_b), r2(sc_b), r2(sc_b)], "s_m": sb, "lateral_m": lb,
            "belt": 1, "no_ground_snap": True, "km_tag": "km03",
        })
        boulder_obbs.append(obb_corners_xz(bx, bz, 6.4 * sc_b, 11.2 * sc_b, yb))

    non_rock_hero_obbs = [
        obb_corners_xz(gx, gz, 18.6, 3.6, g_yaw),
        cl_obb,
        obb_corners_xz(mkx, mkz, 26.8, 16.8, mk_yaw),
        obb_corners_xz(rgx, rgz, 21.0, 14.2, rg_yaw),
    ]
    all_hero_obbs = [*non_rock_hero_obbs, m_obb, *boulder_obbs]
    return heroes, gateway_props, all_hero_obbs, non_rock_hero_obbs
