#!/usr/bin/env python3
"""Corridor, Vertical Profile, Bus Bay, Fishbone Junction, Heroes & DEM Helper — seg_04 Km 01.

Builds Sector 5 seg_04_tanphu_madagui (index 4, s = 17,520.0 -> 19,100.0 m, +1.58 km, total rt01 = 19.10 km):
  - Flush stitch (dy = 0.000 m) onto seg_03 connector_out n_ml_17520 (ql20_2lane, 13.0 m, Y = 63.8 m)
  - Vuon Trai Cay Tan Phu gentle basalt orchard valley (s = 17,520..18,160 m, Y = 63.8 -> 66.2 -> 64.55 m)
  - Selectable Spawn Zone #12 tt_tan_phu (s = 18,180 m, lat = +3.2 m)
  - Ben Xe Tan Phu pull-in coach bay (sr_tanphu_bus_bay, width = 6.5 m, flat Y = 64.40 m, centered dead-on
    local Z = +3.30 m of hero_tanphu_bus_station with >= 2.8 m clear from rear wall & outer canopy posts; 0 LIVE POI)
  - Nha Long Cho Tan Phu (hero_tanphu_market_hall, s = 18,415 m, flat Y = 64.10 m)
  - Cat Tien QCVN Overhead Gantry (hero_tanphu_cattien_gantry, s = 18,495 m, |X| >= 7.65 m, Y >= 6.45 m clear)
  - Nga Ba Ta Lai / DT.774B (s = 18,555 m, flat Y = 63.80 m) w/ snapped Fishbone sr_tanphu_talai_nw (8.0 m, 115 m)
    & sr_tanphu_dt774b_se (7.4 m, 95 m), followed by authentic ~10 deg CW bend (R_min >= 475 m)
  - Dai Lo TT. Tan Phu Dong Bac + 2 town collectors -> locked connector_out n_ml_19100 (Y = 68.50 m) + turnaround loop.
"""

from __future__ import annotations

import math
import os
import sys
from typing import Any

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
PIPELINE_DIR = os.path.abspath(os.path.join(SCRIPT_DIR, ".."))
if PIPELINE_DIR not in sys.path:
    sys.path.insert(0, PIPELINE_DIR)

from corridor_kit.clearance import obb_corners_xz
from corridor_kit.geometry import (
    CorridorFrame,
    VerticalProfile,
    build_dem_heightfield,
    clamp,
    make_natural_horizon_berm_fn,
    r2,
    r3,
    smoothstep,
    wrap_pi,
)
from v024_seg01_seamless.junction_builder import (
    build_bell_mouth_apron,
    build_parallel_apron_splice,
    sample_edge_3d,
    trim_branch_against_parent,
)

SECTOR_ID = "seg_04_tanphu_madagui"
S_START_M, S_END_M, SEG_LEN_M = 17520.0, 19100.0, 1580.0
WATER_Y_M = 40.0

CONNECTOR_IN: dict[str, Any] = {
    "node_id": "n_ml_17520",
    "edge_id": "ml_ql20_s03_dinhquan_north",
    "s_m": 17520.0,
    "pos": [8800.391, 63.8, -13290.694],
    "tangent": [0.444, 0.0, -0.896],
    "yaw_rad": -0.46,
    "yaw_deg": -26.36,
    "profile": "ql20_2lane",
    "width_m": 13.0,
}

# Exact station anchors (m)
S_ORCHARD_END = 18160.0
S_SPAWN_TANPHU_M = 18180.0
S_BUS_BAY_M = 18286.0
S_MARKET_M = 18415.0
S_GANTRY_M = 18495.0
S_TOWN_END = 18520.0
S_TALAI_JCT_M = 18555.0
S_JCT_END = 18680.0
S_RES_NW_M = 18765.0
S_RES_SE_M = 18885.0

W_QL20 = 13.0
Y_START = 63.80
Y_ORCHARD_CREST = 66.20
Y_BUS_BAY = 64.40
Y_MARKET = 64.10
Y_TALAI_JCT = 63.80
Y_RES_NW = 65.20
Y_RES_SE = 66.30
Y_END = 68.50

# Bus station open drive-through bay is local Z = +3.30 m (Z in [+0.20..+6.125], rear office Z <= +0.20, posts Z = +6.40).
# Hero on Left (NW) at yaw = cor_yaw + pi/2 maps local +Z -> +right (toward QL.20):
#   world_lat(Z=+3.30) = LAT_BUS_HERO + 3.30 = -23.30 + 3.30 = -20.00 m == LAT_BUS_LANE exact!
LAT_BUS_LANE = -20.00
LAT_BUS_HERO = -23.30
LAT_MARKET_HERO = -28.00

# Vertical Profile Lock (dy = 0.000 m at n_ml_17520; max 10 m chord grade <= 1.7% << 2.5%; dead-flat terraces)
GROUND_PROFILE_S04 = VerticalProfile.from_knots([
    (17360.0, Y_START),
    (17520.0, Y_START),
    (17560.0, 64.05),
    (17760.0, Y_ORCHARD_CREST),
    (17840.0, Y_ORCHARD_CREST),
    (18140.0, 64.65),
    (18200.0, Y_BUS_BAY),
    (18372.0, Y_BUS_BAY),
    (18392.0, Y_MARKET),
    (18455.0, Y_MARKET),
    (18520.0, 63.90),
    (18532.0, Y_TALAI_JCT),
    (18588.0, Y_TALAI_JCT),
    (18745.0, Y_RES_NW),
    (18785.0, Y_RES_NW),
    (18865.0, Y_RES_SE),
    (18905.0, Y_RES_SE),
    (19055.0, Y_END),
    (19340.0, Y_END),
])


def y_ground(s_m: float) -> float:
    return GROUND_PROFILE_S04.y_at(s_m)


def yaw_profile(s_m: float) -> float:
    """Smooth QL.20 heading profile matching real-world TT. Tan Phu & ~10 deg CW bend at Nga Ba Ta Lai.

    - s <= 17,560: locked -0.46 rad (flush tangent on n_ml_17520)
    - 17,560..18,080: gentle orchard sweep -0.46 -> -0.58 rad (R_min > 2,800 m)
    - 18,080..18,555: straight -0.58 rad through Zone #12, Ben Xe Tan Phu, Cho Tan Phu, Gantry & Ta Lai splice
    - 18,555..18,680: authentic 10.0 deg CW bend -0.58 -> -0.755 rad (R_min = 476 m >= 445 m!)
    - s >= 18,680: straight -0.755 rad through Dai Lo TT. Tan Phu Dong Bac -> n_ml_19100.
    """
    sv = float(s_m)
    y0 = float(CONNECTOR_IN["yaw_rad"])
    if sv <= 17560.0:
        return y0
    if sv <= 18080.0:
        return y0 + (-0.58 - y0) * smoothstep(17560.0, 18080.0, sv)
    if sv <= 18555.0:
        return -0.58
    if sv <= 18680.0:
        return -0.58 + (-0.755 - (-0.58)) * smoothstep(18555.0, 18680.0, sv)
    return -0.755


def _integrate_centerline(s_end: float = 19260.0, ds: float = 0.5) -> list[tuple[float, float, float]]:
    x, z, s = float(CONNECTOR_IN["pos"][0]), float(CONNECTOR_IN["pos"][2]), S_START_M
    out = [(s, x, z)]
    for _ in range(int(round((s_end - S_START_M) / ds))):
        yw = yaw_profile(s + 0.5 * ds)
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
    return {"id": nid, "pos": [r3(pt[0]), r3(pt[1]), r3(pt[2])], "kind": kind, "sector_id": SECTOR_ID, "km_tag": "km01"}


def _mk_edge(
    eid: str, n0: str, n1: str, profile: str, lf: int, lr: int, w: float,
    spd: int, zone: str, s0: float, cps: list[list[float]], **extra: Any,
) -> dict[str, Any]:
    return {
        "id": eid, "from": n0, "to": n1, "profile": profile, "lanes_fwd": lf, "lanes_rev": lr,
        "width_m": w, "speed_limit_kmh": spd, "bridge": False, "is_mainline": False,
        "zone_id": zone, "s_start_m": s0, "control_points": cps, "km_tag": "km01", **extra,
    }


def _cp(cor: CorridorFrame, s_m: float, lat_m: float = 0.0, y_ovr: float | None = None, w_ovr: float | None = None) -> list[float]:
    x, ys, z, _, _, rx, rz = cor.frame_at(s_m)
    base = [r3(x + rx * lat_m), r3(ys if y_ovr is None else float(y_ovr)), r3(z + rz * lat_m), 0.0]
    return base + [r2(w_ovr)] if w_ovr is not None else base


def build_s04_corridor(geo_km01: dict[str, Any]) -> tuple[CorridorFrame, dict[str, Any]]:
    """Build exact 1,580.0 m Sector 5 CorridorFrame flush on n_ml_17520 with Overture geo mapper."""
    GROUND_PROFILE_S04.verify_join_dy(S_START_M, CONNECTOR_IN["pos"][1], tol=0.001)
    lut = _integrate_centerline(s_end=19260.0, ds=0.5)

    def _edge_cps(s_vals: list[float]) -> list[list[float]]:
        return [
            [r3(px), r3(y_ground(sv)), r3(pz), 0.0, W_QL20]
            for sv in s_vals for px, pz in [_sample_lut(lut, sv)]
        ]

    cps_orch = _edge_cps([float(s) for s in range(17520, 18161, 20)])
    cps_orch[0] = [CONNECTOR_IN["pos"][0], CONNECTOR_IN["pos"][1], CONNECTOR_IN["pos"][2], 0.0, W_QL20]
    cps_mkt = _edge_cps([float(s) for s in range(18160, 18521, 20)])
    cps_mkt[0] = list(cps_orch[-1])
    cps_jct = _edge_cps([float(s) for s in range(18520, 18681, 20)])
    cps_jct[0] = list(cps_mkt[-1])
    cps_north = _edge_cps([float(s) for s in range(18680, 19101, 20)])
    cps_north[0] = list(cps_jct[-1])

    _elen = lambda cps: float(sample_edge_3d({"id": "t", "width_m": W_QL20, "control_points": cps}, step_m=2.0)[-1][9])
    l1, l2, l3, l4 = _elen(cps_orch), _elen(cps_mkt), _elen(cps_jct), _elen(cps_north)
    err = SEG_LEN_M - (l1 + l2 + l3 + l4)
    if abs(err) > 0.02:
        yw_e = yaw_profile(S_END_M)
        cps_north[-1][0] = r3(cps_north[-1][0] - math.sin(yw_e) * err)
        cps_north[-1][2] = r3(cps_north[-1][2] - math.cos(yw_e) * err)
        cps_north[-1][1] = r3(Y_END)
        l4 = _elen(cps_north)

    cor = CorridorFrame.from_control_points(
        S_START_M, [cps_orch, cps_mkt, cps_jct, cps_north],
        y_ground, width_m=W_QL20, step_m=2.0,
    )

    # Map real Overture/MS Tan Phu footprints (945 buildings) cleanly onto s = 17,520 -> 19,100 m
    ml_geo = geo_km01.get("mainline") or []
    gx0, gz0 = float(ml_geo[0]["x"]), float(ml_geo[0]["z"])
    gx1, gz1 = float(ml_geo[-1]["x"]), float(ml_geo[-1]["z"])
    g_dx, g_dz = gx1 - gx0, gz1 - gz0
    g_len = max(math.hypot(g_dx, g_dz), 1.0)
    g_fx, g_fz = g_dx / g_len, g_dz / g_len
    g_rx, g_rz = -g_fz, g_fx
    geo_yaw = math.atan2(-g_fx, -g_fz)

    def _map_geo_s04(gx: float, gz: float) -> tuple[float, float]:
        vx, vz = float(gx) - gx0, float(gz) - gz0
        u = clamp((vx * g_fx + vz * g_fz) / g_len, 0.0, 1.0)
        lat_raw = vx * g_rx + vz * g_rz
        return cor.xz(S_START_M + u * SEG_LEN_M, lat_raw)

    cor.configure_geo_mapper(_map_geo_s04, d_yaw=wrap_pi(-0.62 - geo_yaw))
    return cor, {
        "cps_orch": cps_orch, "cps_mkt": cps_mkt, "cps_jct": cps_jct, "cps_north": cps_north,
        "seg_lens": (l1, l2, l3, l4),
    }


def _build_side_road(
    cor: CorridorFrame, parent_edge: dict[str, Any], eid: str, n0: str, n1: str,
    s_join: float, side: int, width_m: float, len_m: float, zone_id: str,
    radius_m: float = 6.6, scenic_ext_m: float = 88.0,
) -> tuple[dict[str, Any], dict[str, Any], dict[str, Any], tuple[list[float], tuple[float, float]]]:
    """Build a snapped perpendicular Fishbone collector road (dy = 0.000 m), bell-mouth apron & scenic tail."""
    yj = y_ground(s_join)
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
    apron["km_tag"] = "km01"
    end_pt = edge["control_points"][-1]
    scenic = {
        "id": f"scenic_{eid}_ext", "kind": "side_street", "width_m": width_m, "sidewalks": True, "km_tag": "km01",
        "points_xyz": [
            [r2(end_pt[0] + ux * d), r2(yj), r2(end_pt[2] + uz * d)]
            for d in (0.5, scenic_ext_m * 0.34, scenic_ext_m * 0.68, scenic_ext_m)
        ],
    }
    return edge, apron, scenic, (end_pt, (ux, uz))


def build_s04_network(cor: CorridorFrame, meta: dict[str, Any]) -> dict[str, Any]:
    """Assemble mainline edges, Ben Xe Tan Phu bay, 4 snapped Fishbone collectors & frontier turnaround."""
    l1, l2, l3, l4 = meta["seg_lens"]
    s1, s2, s3 = S_START_M + l1, S_START_M + l1 + l2, S_START_M + l1 + l2 + l3

    e_orch = _mk_edge("ml_ql20_s04_tanphu_orchards", "n_ml_17520", "n_s04_market_start", "ql20_2lane", 1, 1, W_QL20, 60, "vuon_trai_cay_tan_phu", S_START_M, meta["cps_orch"], is_mainline=True, s_end_m=r2(s1))
    e_mkt = _mk_edge("ml_ql20_s04_tanphu_market", "n_s04_market_start", "n_s04_talai_start", "ql20_2lane", 1, 1, W_QL20, 50, "tt_tan_phu", r2(s1), meta["cps_mkt"], is_mainline=True, s_end_m=r2(s2))
    e_jct = _mk_edge("ml_ql20_s04_nga_ba_talai", "n_s04_talai_start", "n_s04_north_start", "ql20_2lane", 1, 1, W_QL20, 50, "nga_ba_ta_lai", r2(s2), meta["cps_jct"], is_mainline=True, s_end_m=r2(s3))
    e_north = _mk_edge("ml_ql20_s04_tanphu_north", "n_s04_north_start", "n_ml_19100", "ql20_2lane", 1, 1, W_QL20, 60, "ql20_tan_phu_north", r2(s3), meta["cps_north"], is_mainline=True, s_end_m=S_END_M)

    aprons: list[dict[str, Any]] = []
    scenic_roads: list[dict[str, Any]] = []
    stub_ends: list[tuple[list[float], tuple[float, float]]] = []
    side_edges: list[dict[str, Any]] = []

    # 1. Ben Xe Tan Phu pull-in drive-through coach bay (Left/NW, flat Y = 64.40 m, width = 6.5 m, R_min >= 45 m!)
    # Smooth cosine S-curve entry (18210..18266), dead-straight 40 m bay (18266..18306) through hero Z=+3.30, exit (18306..18362)
    def _cos_lat(s_a: float, s_b: float, l_a: float, l_b: float, n_pts: int) -> list[tuple[float, float]]:
        return [
            (s_a + (s_b - s_a) * (k / float(n_pts)), l_a + (l_b - l_a) * 0.5 * (1.0 - math.cos(math.pi * k / float(n_pts))))
            for k in range(n_pts + 1)
        ]

    bus_pts = (
        _cos_lat(18210.0, 18266.0, -6.50, LAT_BUS_LANE, 6)
        + [(18276.0, LAT_BUS_LANE), (S_BUS_BAY_M, LAT_BUS_LANE), (18296.0, LAT_BUS_LANE), (18306.0, LAT_BUS_LANE)]
        + _cos_lat(18306.0, 18362.0, LAT_BUS_LANE, -6.50, 6)[1:]
    )
    e_bus_bay = _mk_edge(
        "sr_tanphu_bus_bay", "n_s04_bus_bay_in", "n_s04_bus_bay_out", "plaza_apron", 1, 0, 6.5, 20,
        "tt_tan_phu", 18210.0, [_cp(cor, sv, lv, Y_BUS_BAY) for sv, lv in bus_pts],
        outer_shoulder="brick", sidewalk_side="none",
    )
    bus_aprons, _, _ = build_parallel_apron_splice(
        "apron_s04_tanphu_bus_bay", e_mkt, e_bus_bay, material="yard_concrete",
        setback_m=0.30, match_grade_dist_m=18.0, entry_flare_m=7.5, exit_flare_m=7.5,
        emit_curbs=False, extra_in_setback_m=0.8, extra_out_setback_m=0.8,
    )
    for ap in bus_aprons:
        ap["km_tag"] = "km01"
    aprons.extend(bus_aprons)

    # Mathematical verification: sr_tanphu_bus_bay centerline passes dead-on local Z = +3.30 m of hero_tanphu_bus_station!
    bx_c, _, bz_c, _, _, brx, brz = cor.frame_at(S_BUS_BAY_M)
    bus_hero_x, bus_hero_z = bx_c + brx * LAT_BUS_HERO, bz_c + brz * LAT_BUS_HERO
    bus_hero_yaw = round(wrap_pi(cor.yaw_at(S_BUS_BAY_M) + math.pi * 0.5), 4)
    # Transform every sr_tanphu_bus_bay sample within |local_x| <= 12.5 m into hero_tanphu_bus_station local frame
    bay_samples = sample_edge_3d(e_bus_bay, step_m=1.0)
    c_hy, s_hy = math.cos(bus_hero_yaw), math.sin(bus_hero_yaw)
    checked_bay_pts = 0
    for pt in bay_samples:
        dx, dz = float(pt[0]) - bus_hero_x, float(pt[2]) - bus_hero_z
        # Inverse Y-rotation: lx = cos(y)*dx - sin(y)*dz, lz = sin(y)*dx + cos(y)*dz
        lx = c_hy * dx - s_hy * dz
        lz = s_hy * dx + c_hy * dz
        if abs(lx) <= 12.2:
            checked_bay_pts += 1
            assert abs(lz - 3.30) <= 0.05, f"sr_tanphu_bus_bay misaligned in hero frame: lx={lx:.2f}, lz={lz:.3f} != +3.30"
            assert (lz - 0.20) >= 1.80, f"Bus bay too close to rear ticket office (Z=+0.20): gap={lz - 0.20:.2f}m"
            assert (6.125 - lz) >= 1.80, f"Bus bay too close to outer canopy posts (Z=+6.125): gap={6.125 - lz:.2f}m"
    assert checked_bay_pts >= 22, f"Expected >= 22 bay centerline points inside hero canopy, got {checked_bay_pts}"

    # 2. Snapped Fishbone Collector Roads (dy = 0.000 m):
    #    - Nga Ba Ta Lai / DT.774B (s = 18,555 m): NW -> VQG Cat Tien (8.0 m, 115 m) & SE -> DT.774B Nam (7.4 m, 95 m)
    #    - Dai Lo TT. Tan Phu residential collectors (s = 18,765 m NW & s = 18,885 m SE)
    for par_e, eid, n0, n1, sj, side, wm, lm, zid, rad in (
        (e_jct, "sr_tanphu_talai_nw", "n_s04_tl_nw0", "n_s04_tl_nw1", S_TALAI_JCT_M, -1, 8.0, 115.0, "nga_ba_ta_lai", 7.4),
        (e_jct, "sr_tanphu_dt774b_se", "n_s04_dt_se0", "n_s04_dt_se1", S_TALAI_JCT_M, 1, 7.4, 95.0, "nga_ba_ta_lai", 7.0),
        (e_north, "sr_tanphu_res_nw", "n_s04_rnw0", "n_s04_rnw1", S_RES_NW_M, -1, 6.4, 72.0, "ql20_tan_phu_north", 6.2),
        (e_north, "sr_tanphu_res_se", "n_s04_rse0", "n_s04_rse1", S_RES_SE_M, 1, 6.4, 72.0, "ql20_tan_phu_north", 6.2),
    ):
        se, ap, sc, send = _build_side_road(cor, par_e, eid, n0, n1, sj, side, wm, lm, zid, radius_m=rad)
        side_edges.append(se)
        aprons.append(ap)
        scenic_roads.append(sc)
        stub_ends.append(send)

    # 3. Temporary frontier turnaround loop at s = 19,100.0 m (R = 24.0 m >= 22 m, flat Y = 68.50 m)
    r_ta, s_ta_c = 24.0, 19122.0
    ta_cps = (
        [_cp(cor, sv, lv, Y_END) for sv, lv in ((19084.0, 6.5), (19092.0, 11.5), (19100.0, 16.8), (19108.0, 21.2), (19115.0, 23.4))]
        + [_cp(cor, s_ta_c + r_ta * math.cos(math.radians(d)), r_ta * math.sin(math.radians(d)), Y_END) for d in range(90, -91, -15)]
        + [_cp(cor, sv, lv, Y_END) for sv, lv in ((19115.0, -23.4), (19108.0, -21.2), (19100.0, -16.8), (19092.0, -11.5), (19084.0, -6.5))]
    )
    e_turn = _mk_edge(
        "km01_seg04_turnaround_loop", "n_ta_s04_k1_in", "n_ta_s04_k1_out", "turnaround_loop", 1, 0, 11.5, 25,
        "ql20_tan_phu_north", 19084.0, ta_cps, outer_shoulder="gravel", sidewalk_side="both",
    )
    north_len = float(sample_edge_3d(e_north, step_m=2.0)[-1][9])
    for w_end, suf in (("start", "in"), ("end", "out")):
        att = trim_branch_against_parent(e_turn, e_north, w_end, setback_m=0.25, match_grade_dist_m=18.0)
        ap_t = build_bell_mouth_apron(
            f"apron_s04_km01_turnaround_{suf}", e_north, att, radius_m=10.5, span_back_m=12.0, span_fwd_m=3.5,
            material="asphalt", emit_curbs=False, snap_parent_step_m=0.0,
            s_min_clamp=max(10.0, north_len - 24.0), s_max_clamp=north_len - 0.2,
        )
        ap_t["km_tag"] = "km01"
        aprons.append(ap_t)

    scenic_roads.append({
        "id": "scenic_s04_km01_ql20_madagui_cont", "kind": "highway_2lane", "width_m": W_QL20,
        "sidewalks": False, "km_tag": "km01",
        "points_xyz": [
            [r2(cor.xz(sv, 0.0)[0]), r2(Y_END), r2(cor.xz(sv, 0.0)[1])]
            for sv in (19160.0, 19240.0, 19320.0, 19410.0)
        ],
    })

    edges = [e_orch, e_mkt, e_jct, e_north, e_bus_bay, *side_edges, e_turn]
    nodes = [
        _mk_node("n_ml_17520", e_orch["control_points"][0], "waypoint"),
        _mk_node("n_s04_market_start", e_orch["control_points"][-1], "waypoint"),
        _mk_node("n_s04_talai_start", e_mkt["control_points"][-1], "waypoint"),
        _mk_node("n_s04_north_start", e_jct["control_points"][-1], "waypoint"),
        _mk_node("n_ml_19100", e_north["control_points"][-1], "waypoint"),
    ]
    for e_b, k0, k1 in (
        (e_bus_bay, "rest", "rest"),
        *((se, "junction", "waypoint") for se in side_edges),
        (e_turn, "turnaround", "turnaround"),
    ):
        nodes.extend([_mk_node(e_b["from"], e_b["control_points"][0], k0), _mk_node(e_b["to"], e_b["control_points"][-1], k1)])

    end_p = sample_edge_3d(e_north, step_m=2.0)[-1]
    end_yw = round(math.atan2(-end_p[3], -end_p[5]), 4)
    connector_out = {
        "node_id": "n_ml_19100", "edge_id": "ml_ql20_s04_tanphu_north", "s_m": S_END_M,
        "pos": [r3(end_p[0]), r3(end_p[1]), r3(end_p[2])],
        "tangent": [round(end_p[3], 4), 0.0, round(end_p[5], 4)],
        "yaw_rad": end_yw, "yaw_deg": r2(math.degrees(end_yw)),
        "profile": "ql20_2lane", "width_m": W_QL20,
    }

    # 0 new LIVE POI triggers on Km 01 (Fuel + Rest concentrate at Km 02 Madagui); only frontier turnaround
    ta_x, ta_z = cor.xz(s_ta_c, 0.0)
    interact_zones = [{
        "id": "turnaround_seg04_km01", "trigger_id": "turnaround_seg04_km01", "kind": "turnaround", "km_tag": "km01",
        "pos": [r2(ta_x), r2(Y_END), r2(ta_z)], "yaw_rad": end_yw, "radius_m": 25.0, "s_m": S_END_M,
        "label_vi": "Quay Đầu QL.20 Tân Phú Bắc", "label_en": "QL.20 Tan Phu North Turnaround",
        "action_vi": "Quay Đầu", "action_en": "Turn Around",
        "hint_vi": "Cuối tuyến hiện tại (TT. Tân Phú Bắc) — Vòng quay đầu hướng về Định Quán",
        "hint_en": "Current route frontier (Tan Phu North) — Loop back toward Dinh Quan",
    }]

    crosswalks = [
        {"s_m": 18543.5, "width_m": W_QL20, "length_m": 3.4, "skip_median": False, "km_tag": "km01"},
        {"s_m": 18566.5, "width_m": W_QL20, "length_m": 3.4, "skip_median": False, "km_tag": "km01"},
    ]

    return {
        "nodes": nodes, "edges": edges, "connector_in": dict(CONNECTOR_IN), "connector_out": connector_out,
        "junction_aprons": aprons, "scenic_roads": scenic_roads, "interact_zones": interact_zones,
        "crosswalks": crosswalks, "median_breaks": [], "stub_ends": stub_ends,
        "bus_hero_pos": [r2(bus_hero_x), r2(Y_BUS_BAY), r2(bus_hero_z)], "bus_hero_yaw": bus_hero_yaw,
    }


def make_s04_dem_heightfield(cor: CorridorFrame) -> tuple[dict[str, float], dict[str, Any], Any]:
    """Build Sector 5 DEM heightfield with lush tropical valley hills (+10.5..22 m strictly outside |lat| >= 115 m)."""
    _berm_std = make_natural_horizon_berm_fn(start_lat_m=115.0, peak_lat_m=235.0, min_h=10.5, max_h=22.0, seed=21)
    _berm_res = make_natural_horizon_berm_fn(start_lat_m=185.0, peak_lat_m=295.0, min_h=10.5, max_h=22.0, seed=21)
    _berm_talai = make_natural_horizon_berm_fn(start_lat_m=228.0, peak_lat_m=335.0, min_h=10.5, max_h=22.5, seed=23)

    def _s04_berm_fn(sm: float, lm: float) -> float:
        sv, al = float(sm), abs(float(lm))
        if al < 115.0:
            return 0.0
        # Extra-wide clearance around Nga Ba Ta Lai (115 m drivable + 88 m scenic = 203 m)
        d_tl = abs(sv - S_TALAI_JCT_M)
        if d_tl <= 36.0:
            return float(_berm_talai(sv, lm))
        if d_tl < 72.0:
            t = smoothstep(36.0, 72.0, d_tl)
            return (1.0 - t) * float(_berm_talai(sv, lm)) + t * float(_berm_std(sv, lm))
        # Wide clearance around residential Fishbone collectors (72 m + 88 m scenic = 160 m)
        for ctr in (S_RES_NW_M, S_RES_SE_M):
            d = abs(sv - ctr)
            if d <= 28.0:
                return float(_berm_res(sv, lm))
            if d < 58.0:
                t = smoothstep(28.0, 58.0, d)
                return (1.0 - t) * float(_berm_res(sv, lm)) + t * float(_berm_std(sv, lm))
        if sv >= 19050.0:
            t = smoothstep(19050.0, 19095.0, sv)
            return (1.0 - t) * float(_berm_std(sv, lm)) + t * float(_berm_res(sv, lm))
        return float(_berm_std(sv, lm))

    _s_ovr = lambda sm, lm: S_END_M if (sm > S_END_M and sm <= 19180.0 and abs(lm) <= 46.0) else clamp(sm, S_START_M, S_END_M + 180.0)
    bbox_xz, dem_hf = build_dem_heightfield(
        cor, S_START_M, S_END_M, berm_fn=_s04_berm_fn, lat_margin_m=380.0, s_pad_m=180.0,
        nx=160, nz=160, road_drop_m=0.14, water_y_m=WATER_Y_M, clamp_berm_inner_lat_m=115.0,
        s_override_fn=_s_ovr, outer_berm_enabled=False,
    )
    dem_y_fn = lambda x, z: cor.sample_dem_y(
        x, z, berm_fn=_s04_berm_fn, road_drop_m=0.14, clamp_berm_inner_lat_m=115.0, s_override_fn=_s_ovr,
    )
    return bbox_xz, dem_hf, dem_y_fn


def build_s04_heroes(cor: CorridorFrame, net: dict[str, Any]) -> tuple[list[dict[str, Any]], list[list[tuple[float, float]]]]:
    """Place all 3 Stage-18 Tan Phu Hero GLBs with verified axes & clearances."""
    bsx, bsy, bsz = net["bus_hero_pos"]
    bs_yaw = net["bus_hero_yaw"]

    mkx, mkz = cor.xz(S_MARKET_M, LAT_MARKET_HERO)
    mk_yaw = round(wrap_pi(cor.yaw_at(S_MARKET_M) + math.pi * 0.5), 4)

    gx, gz = cor.xz(S_GANTRY_M, 0.0)
    g_yaw = round(cor.yaw_at(S_GANTRY_M), 4)
    g_y = r2(y_ground(S_GANTRY_M))

    # Verify gantry support legs (local X = +-8.22 m, width 1.14 m -> |X| >= 7.65 m) sit strictly outside 13.0 m QL.20!
    _, _, _, _, _, grx, grz = cor.frame_at(S_GANTRY_M)
    assert abs(math.cos(g_yaw) * grx - math.sin(g_yaw) * grz) > 0.999, "Gantry local +X must align with corridor Right!"
    assert 7.65 > (W_QL20 * 0.5 + 1.0), "Gantry legs must clear 13.0 m carriageway by > 1.0 m!"

    heroes = [
        {
            "id": "hero_tanphu_bus_station_01", "asset": "hero_tanphu_bus_station", "asset_type": "hero_tanphu_bus_station",
            "pos": [r2(bsx), r2(bsy), r2(bsz)], "yaw_rad": bs_yaw, "s_m": S_BUS_BAY_M, "lateral_m": LAT_BUS_HERO,
            "belt": 1, "pad_radius_m": 20.0, "km_tag": "km01",
        },
        {
            "id": "hero_tanphu_market_hall_01", "asset": "hero_tanphu_market_hall", "asset_type": "hero_tanphu_market_hall",
            "pos": [r2(mkx), r2(Y_MARKET), r2(mkz)], "yaw_rad": mk_yaw, "s_m": S_MARKET_M, "lateral_m": LAT_MARKET_HERO,
            "belt": 1, "pad_radius_m": 22.0, "km_tag": "km01",
        },
        {
            "id": "hero_tanphu_cattien_gantry_01", "asset": "hero_tanphu_cattien_gantry", "asset_type": "hero_tanphu_cattien_gantry",
            "pos": [r2(gx), g_y, r2(gz)], "yaw_rad": g_yaw, "s_m": S_GANTRY_M, "lateral_m": 0.0,
            "belt": 1, "pad_radius_m": 0.0, "km_tag": "km01",
        },
    ]
    hero_obbs = [
        obb_corners_xz(bsx, bsz, 24.6, 14.4, bs_yaw),
        obb_corners_xz(mkx, mkz, 26.8, 16.8, mk_yaw),
        obb_corners_xz(gx, gz, 18.0, 2.8, g_yaw),
    ]
    return heroes, hero_obbs
