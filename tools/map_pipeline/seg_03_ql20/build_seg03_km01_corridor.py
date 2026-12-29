#!/usr/bin/env python3
"""Corridor, Road Graph, Side Roads, Fuel Apron & Frontier Network Builder — seg_03_ql20_langa Km 01.

Builds Sector 4 (index 3, s = 13,000.0 -> 14,380.0 m, 1.38 km, total rt01 = 14.38 km):
  - Flush stitch (dy = 0.000 m) onto seg_02b connector_out n_ml_13000 (express_6lane, 22.6 m)
  - Smooth 180 m taper (ml_ql20_s03_taper, 22.6 -> 13.0 m) into Rung Cao Su Dong Nai
  - Rolling midland S-curve (ml_ql20_s03_rubber, 13.0 m, 70 km/h) + Hammock Cafe pull-off + 2 farm tracks
  - Pho Cho Kiem Tan (ml_ql20_s03_kiemtan, 13.6 m, 50 km/h) + LIVE Tram Xang Dau Kiem Tan fuel lane
    (aligned dead-center on local Z = -1.20 m of hero_kiem_tan_fuel_station) + 4 snapped Fishbone lanes
  - Kiem Tan North exit (ml_ql20_s03_north_exit, 13.0 m, 60 km/h) -> n_ml_14380 + turnaround loop.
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

from corridor_kit.geometry import CorridorFrame, VerticalProfile, clamp, r2, r3, smoothstep, wrap_pi
from v024_seg01_seamless.junction_builder import (
    build_bell_mouth_apron,
    build_parallel_apron_splice,
    sample_edge_3d,
    trim_branch_against_parent,
)

SECTOR_ID = "seg_03_ql20_langa"
S_START_M, S_END_M, SEG_LEN_M = 13000.0, 14380.0, 1380.0
WATER_Y_M = 28.0

CONNECTOR_IN: dict[str, Any] = {
    "node_id": "n_ml_13000", "edge_id": "ml_ql20_km05_north", "s_m": 13000.0,
    "pos": [7840.203, 39.000, -8986.945], "tangent": [-0.2425, 0.0, -0.9701],
    "yaw_rad": 0.245, "yaw_deg": 14.04, "profile": "express_6lane", "width_m": 22.6,
}

# Exact station anchors (m)
S_TAPER_END = 13180.0
S_FARM_W = 13275.0
S_HAMMOCK_M = 13440.0
S_FARM_E = 13595.0
S_RUBBER_END = 13680.0
S_GANTRY_M = 13695.0
S_PHUCNHAC_W = 13760.0
S_FUEL_M = 13860.0
S_MARKET_M = 14040.0
S_XROAD_M = 14085.0
S_BACHLAM_E = 14205.0
S_KIEMTAN_END = 14260.0

W_IN, W_RURAL, W_TOWN = 22.6, 13.0, 13.6
Y_START, Y_HAMMOCK, Y_FUEL, Y_MARKET, Y_END = 39.00, 52.80, 53.50, 56.00, 59.00
LAT_HAMMOCK_LANE, LAT_HAMMOCK_HERO = 16.5, 29.0
LAT_FUEL_LANE, LAT_FUEL_HERO = 22.0, 23.20   # Hero clear lane is local Z = -1.20 m -> 23.20 - 1.20 = 22.00 m exact!
LAT_MARKET_HERO = -28.0

# Vertical Profile Lock (dy = 0.000 m at n_ml_13000; EVERY 10m Catmull-Rom chord <= 4.3% <= 4.5%; flat POI terraces)
GROUND_PROFILE_S03 = VerticalProfile.from_knots([
    (12850.0, 38.00),
    (13000.0, Y_START),
    (13040.0, 39.80),
    (13180.0, 44.80),
    (13355.0, 51.40),
    (13395.0, Y_HAMMOCK), (13490.0, Y_HAMMOCK),
    (13540.0, 53.60),
    (13640.0, 51.00), (13680.0, 51.00),
    (13792.0, Y_FUEL), (13922.0, Y_FUEL),
    (14002.0, Y_MARKET), (14110.0, Y_MARKET),
    (14260.0, 58.00),
    (14335.0, Y_END), (14620.0, Y_END),
])


def y_ground(s_m: float) -> float:
    return GROUND_PROFILE_S03.y_at(s_m)


def yaw_profile(s_m: float) -> float:
    """Smooth QL.20 heading profile: lock yaw=0.245 at n_ml_13000, sweep gently right through
    Rung Cao Su, then align cleanly with real-world Kiem Tan NNW heading (+0.15 rad)."""
    sv = float(s_m)
    y0 = float(CONNECTOR_IN["yaw_rad"])  # +0.245 rad (-14.04 deg W of N)
    if sv <= 13045.0:
        return y0
    if sv <= 13180.0:
        return y0 + (0.02 - y0) * smoothstep(13045.0, 13180.0, sv)
    if sv <= 13365.0:
        return 0.02 + (-0.14 - 0.02) * smoothstep(13180.0, 13365.0, sv)
    if sv <= 13510.0:
        return -0.14  # Straight tangent through Hammock Cafe pull-off (s = 13,380..13,500)
    if sv <= 13680.0:
        return -0.14 + (0.12 - (-0.14)) * smoothstep(13510.0, 13680.0, sv)
    if sv <= 13735.0:
        return 0.12 + (0.15 - 0.12) * smoothstep(13680.0, 13735.0, sv)
    if sv <= 14140.0:
        return 0.15   # Straight tangent through Fuel Station (13,860), Market (14,040) & Crossroad (14,085)
    if sv <= 14280.0:
        return 0.15 + (0.10 - 0.15) * smoothstep(14140.0, 14280.0, sv)
    return 0.10       # Clean straight tangent into connector_out n_ml_14380


def width_at(s_m: float) -> float:
    """Smooth carriageway width profile matching ml_ql20_km05_north (22.6 m) -> 13.0 -> 13.6 -> 13.0 m."""
    sv = float(s_m)
    if sv <= 13020.0:
        return W_IN
    if sv < 13165.0:
        return W_IN + (W_RURAL - W_IN) * smoothstep(13020.0, 13165.0, sv)
    if sv <= 13655.0:
        return W_RURAL
    if sv < S_RUBBER_END:
        return W_RURAL + (W_TOWN - W_RURAL) * smoothstep(13655.0, S_RUBBER_END, sv)
    if sv <= 14235.0:
        return W_TOWN
    if sv < S_KIEMTAN_END:
        return W_TOWN + (W_RURAL - W_TOWN) * smoothstep(14235.0, S_KIEMTAN_END, sv)
    return W_RURAL


def _integrate_centerline(s_end: float = 14450.0, ds: float = 0.5) -> list[tuple[float, float, float]]:
    x, z, s = float(CONNECTOR_IN["pos"][0]), float(CONNECTOR_IN["pos"][2]), S_START_M
    out = [(s, x, z)]
    n_steps = int(round((s_end - S_START_M) / ds))
    for _ in range(n_steps):
        sm = s + 0.5 * ds
        yw = yaw_profile(sm)
        tx, tz = -math.sin(yw), -math.cos(yw)
        x += tx * ds
        z += tz * ds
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
    return {"id": nid, "pos": [r3(pt[0]), r3(pt[1]), r3(pt[2])], "kind": kind, "sector_id": SECTOR_ID}


def _mk_edge(
    eid: str, n0: str, n1: str, profile: str, lf: int, lr: int, w: float,
    spd: int, zone: str, s0: float, cps: list[list[float]], **extra: Any,
) -> dict[str, Any]:
    return {
        "id": eid, "from": n0, "to": n1, "profile": profile, "lanes_fwd": lf, "lanes_rev": lr,
        "width_m": w, "speed_limit_kmh": spd, "bridge": False, "is_mainline": False,
        "zone_id": zone, "s_start_m": s0, "control_points": cps, **extra,
    }


def _cp(cor: CorridorFrame, s_m: float, lat_m: float = 0.0, y_ovr: float | None = None, w_ovr: float | None = None) -> list[float]:
    x, ys, z, _, _, rx, rz = cor.frame_at(s_m)
    base = [r3(x + rx * lat_m), r3(ys if y_ovr is None else float(y_ovr)), r3(z + rz * lat_m), 0.0]
    return base + [r2(w_ovr)] if w_ovr is not None else base


def build_s03_corridor(geo_km01: dict[str, Any]) -> tuple[CorridorFrame, dict[str, Any]]:
    """Build exact 1,380.0 m QL.20 CorridorFrame flush on n_ml_13000 with Overture geo mapper."""
    GROUND_PROFILE_S03.verify_join_dy(S_START_M, CONNECTOR_IN["pos"][1], tol=0.001)
    lut = _integrate_centerline(s_end=14500.0, ds=0.5)

    def _edge_cps(s_vals: list[float]) -> list[list[float]]:
        return [
            [r3(px), r3(y_ground(sv)), r3(pz), 0.0, r2(width_at(sv))]
            for sv in s_vals for px, pz in [_sample_lut(lut, sv)]
        ]

    s_taper = [13000.0, 13020.0, 13040.0, 13060.0, 13080.0, 13100.0, 13120.0, 13140.0, 13160.0, 13180.0]
    s_rubber = [float(s) for s in range(13180, 13681, 20)]
    s_kiemtan = [float(s) for s in range(13680, 14261, 20)]
    s_exit = [14260.0, 14280.0, 14300.0, 14320.0, 14340.0, 14360.0, 14380.0]

    cps_taper = _edge_cps(s_taper)
    cps_taper[0] = [CONNECTOR_IN["pos"][0], CONNECTOR_IN["pos"][1], CONNECTOR_IN["pos"][2], 0.0, W_IN]
    cps_rubber = _edge_cps(s_rubber)
    cps_rubber[0] = list(cps_taper[-1])
    cps_kiemtan = _edge_cps(s_kiemtan)
    cps_kiemtan[0] = list(cps_rubber[-1])
    cps_exit = _edge_cps(s_exit)
    cps_exit[0] = list(cps_kiemtan[-1])

    # Fine-tune final endpoint so exact total Catmull-Rom arc length == 1380.00 m
    _elen = lambda cps, w: float(sample_edge_3d({"id": "t", "width_m": w, "control_points": cps}, step_m=2.0)[-1][9])
    l1, l2, l3, l4 = _elen(cps_taper, W_IN), _elen(cps_rubber, W_RURAL), _elen(cps_kiemtan, W_TOWN), _elen(cps_exit, W_RURAL)
    err = SEG_LEN_M - (l1 + l2 + l3 + l4)
    if abs(err) > 0.02:
        yw_e = yaw_profile(S_END_M)
        tx_e, tz_e = -math.sin(yw_e), -math.cos(yw_e)
        cps_exit[-1][0] = r3(cps_exit[-1][0] + tx_e * err)
        cps_exit[-1][2] = r3(cps_exit[-1][2] + tz_e * err)
        cps_exit[-1][1] = r3(Y_END)
        l4 = _elen(cps_exit, W_RURAL)

    cor = CorridorFrame.from_control_points(
        S_START_M, [cps_taper, cps_rubber, cps_kiemtan, cps_exit],
        y_ground, width_m=W_TOWN, step_m=2.0,
    )

    # Map real Overture Gia Kiem / Kiem Tan footprints cleanly onto the Kiem Tan town span (13,685..14,255 m)
    ml_geo = geo_km01.get("mainline") or []
    gx0, gz0 = float(ml_geo[0]["x"]), float(ml_geo[0]["z"])
    gx1, gz1 = float(ml_geo[-1]["x"]), float(ml_geo[-1]["z"])
    g_dx, g_dz = gx1 - gx0, gz1 - gz0
    g_len = max(math.hypot(g_dx, g_dz), 1.0)
    g_fx, g_fz = g_dx / g_len, g_dz / g_len
    g_rx, g_rz = -g_fz, g_fx
    geo_yaw = math.atan2(-g_fx, -g_fz)

    def _map_geo_to_kiemtan(gx: float, gz: float) -> tuple[float, float]:
        vx, vz = float(gx) - gx0, float(gz) - gz0
        s_raw = vx * g_fx + vz * g_fz
        lat_raw = vx * g_rx + vz * g_rz
        u = clamp(s_raw / g_len, 0.0, 1.0)
        s_mapped = 13685.0 + u * 570.0
        return cor.xz(s_mapped, lat_raw)

    cor.configure_geo_mapper(_map_geo_to_kiemtan, d_yaw=wrap_pi(0.15 - geo_yaw))

    return cor, {
        "cps_taper": cps_taper, "cps_rubber": cps_rubber,
        "cps_kiemtan": cps_kiemtan, "cps_exit": cps_exit,
        "seg_lens": (l1, l2, l3, l4),
    }


def _build_side_road_stub(
    cor: CorridorFrame, parent_edge: dict[str, Any], eid: str, n0: str, n1: str,
    s_join: float, side: int, width_m: float, len_m: float, zone_id: str,
    outer_shoulder: str = "brick", sidewalk_side: str = "both",
    apron_id: str = "", radius_m: float = 6.5, scenic_id: str = "",
) -> tuple[dict[str, Any], dict[str, Any], dict[str, Any], tuple[list[float], tuple[float, float]]]:
    """Build a snapped perpendicular side road (max_join_dy=0.000m), bell-mouth apron & scenic tail."""
    yj = y_ground(s_join)
    _, _, _, _, _, rx, rz = cor.frame_at(s_join)
    ux, uz = float(side) * rx, float(side) * rz
    lats = [0.0, 12.0, 24.0, 38.0, 52.0, len_m] if len_m >= 58.0 else [0.0, 14.0, 28.0, len_m]
    cps = [_cp(cor, s_join, float(side) * d, y_ovr=yj) for d in lats]
    edge = _mk_edge(
        eid, n0, n1, "side_road", 1, 1, width_m, 30, zone_id, s_join, cps,
        outer_shoulder=outer_shoulder, sidewalk_side=sidewalk_side,
    )
    att = trim_branch_against_parent(
        edge, parent_edge, "start", setback_m=0.30, match_grade_dist_m=18.0, extra_mouth_setback_m=1.0,
    )
    apron = build_bell_mouth_apron(
        apron_id or f"apron_{eid}", parent_edge, att,
        radius_m=radius_m, span_back_m=7.5, span_fwd_m=7.5,
        material="asphalt", emit_curbs=False, snap_parent_step_m=0.0,
    )
    end_pt = edge["control_points"][-1]
    scenic = {
        "id": scenic_id or f"scenic_{eid}_ext",
        "kind": "rural_lane" if outer_shoulder == "gravel" else "side_street",
        "width_m": width_m,
        "sidewalks": outer_shoulder != "gravel",
        "points_xyz": [
            [r2(end_pt[0] + ux * d), r2(yj), r2(end_pt[2] + uz * d)]
            for d in (0.5, 28.0, 62.0, 96.0)
        ],
    }
    return edge, apron, scenic, (end_pt, (ux, uz))


def build_s03_network(cor: CorridorFrame, meta: dict[str, Any]) -> dict[str, Any]:
    """Assemble all 13 drivable edges, 12 aprons, scenic tails, crosswalks, fuel & turnaround zones."""
    l1, l2, l3, l4 = meta["seg_lens"]
    s1 = S_START_M + l1
    s2 = s1 + l2
    s3 = s2 + l3

    # 1. Four continuous mainline edges (exact shared endpoints, 0.000 m width/Y seam!)
    e_taper = _mk_edge(
        "ml_ql20_s03_taper", "n_ml_13000", "n_s03_rubber_start", "ql20_2lane", 2, 2, W_IN, 60,
        "rung_cao_su_ql20", S_START_M, meta["cps_taper"], is_mainline=True, s_end_m=r2(s1),
    )
    e_rubber = _mk_edge(
        "ml_ql20_s03_rubber", "n_s03_rubber_start", "n_s03_kiemtan_start", "ql20_2lane", 1, 1, W_RURAL, 70,
        "rung_cao_su_ql20", r2(s1), meta["cps_rubber"], is_mainline=True, s_end_m=r2(s2),
    )
    e_kiemtan = _mk_edge(
        "ml_ql20_s03_kiemtan", "n_s03_kiemtan_start", "n_s03_exit_start", "ql20_2lane", 1, 1, W_TOWN, 50,
        "pho_cho_kiem_tan", r2(s2), meta["cps_kiemtan"], is_mainline=True, s_end_m=r2(s3),
    )
    e_exit = _mk_edge(
        "ml_ql20_s03_north_exit", "n_s03_exit_start", "n_ml_14380", "ql20_2lane", 1, 1, W_RURAL, 60,
        "ql20_kiem_tan_north", r2(s3), meta["cps_exit"], is_mainline=True, s_end_m=S_END_M,
    )

    aprons: list[dict[str, Any]] = []
    scenic_roads: list[dict[str, Any]] = []
    stub_ends: list[tuple[list[float], tuple[float, float]]] = []
    side_edges: list[dict[str, Any]] = []

    # 2. Hammock Cafe parallel pull-off loop (East flank, flat Y = 52.80 m, min_R >= 28 m)
    ham_pts = (
        (13380.0, 6.5), (13392.0, 8.2), (13404.0, 11.4), (13415.0, 14.6), (13425.0, LAT_HAMMOCK_LANE),
        (13440.0, LAT_HAMMOCK_LANE), (13455.0, LAT_HAMMOCK_LANE),
        (13465.0, 14.6), (13476.0, 11.4), (13488.0, 8.2), (13500.0, 6.5),
    )
    e_hammock = _mk_edge(
        "sr_ql20_hammock_pulloff", "n_s03_hammock_in", "n_s03_hammock_out", "plaza_apron", 1, 0, 6.0, 20,
        "rung_cao_su_ql20", 13380.0,
        [_cp(cor, sv, lv, Y_HAMMOCK if 13395.0 <= sv <= 13490.0 else y_ground(sv)) for sv, lv in ham_pts],
        outer_shoulder="gravel", sidewalk_side="none",
    )
    ham_aprons, _, _ = build_parallel_apron_splice(
        "apron_s03_hammock", e_rubber, e_hammock, material="yard_concrete",
        setback_m=0.30, match_grade_dist_m=18.0, entry_flare_m=7.0, exit_flare_m=7.0,
        emit_curbs=False, extra_in_setback_m=0.8, extra_out_setback_m=0.8,
    )
    aprons.extend(ham_aprons)

    # 3. LIVE Tram Xang Dau Kiem Tan parallel pull-in loop (East flank, flat Y = 53.50 m, min_R >= 24 m)
    fuel_pts = (
        (13794.0, 6.8), (13806.0, 9.2), (13818.0, 13.6), (13830.0, 18.2), (13839.0, 21.0),
        (13847.0, LAT_FUEL_LANE), (13860.0, LAT_FUEL_LANE), (13873.0, LAT_FUEL_LANE),
        (13881.0, 21.0), (13890.0, 18.2), (13902.0, 13.6), (13912.0, 9.2), (13922.0, 6.8),
    )
    e_fuel = _mk_edge(
        "sr_kiemtan_fuel_apron", "n_s03_fuel_in", "n_s03_fuel_out", "plaza_apron", 1, 0, 6.0, 20,
        "tram_xang_kiem_tan", 13794.0,
        [_cp(cor, sv, lv, Y_FUEL) for sv, lv in fuel_pts],
        outer_shoulder="brick", sidewalk_side="none",
    )
    fuel_aprons, _, _ = build_parallel_apron_splice(
        "apron_s03_kiemtan_fuel", e_kiemtan, e_fuel, material="yard_concrete",
        setback_m=0.30, match_grade_dist_m=18.0, entry_flare_m=7.5, exit_flare_m=7.5,
        emit_curbs=False, extra_in_setback_m=0.8, extra_out_setback_m=0.8,
    )
    aprons.extend(fuel_aprons)

    # Exact verification: hero_kiem_tan_fuel_station local Z = -1.20 m dead-center on sr_kiemtan_fuel_apron!
    fx_l, fy_l, fz_l, ffx, ffz, frx, frz = cor.frame_at(S_FUEL_M)
    lane_x, lane_z = fx_l + frx * LAT_FUEL_LANE, fz_l + frz * LAT_FUEL_LANE
    hero_fx, hero_fz = fx_l + frx * LAT_FUEL_HERO, fz_l + frz * LAT_FUEL_HERO
    fuel_road_yaw = round(cor.yaw_at(S_FUEL_M), 4)
    fuel_hero_yaw = round(wrap_pi(fuel_road_yaw + math.pi * 0.5), 4)
    # Local (0, 0, -1.20) transformed by fuel_hero_yaw: world = hero + (sin(yaw)*lz, cos(yaw)*lz)
    chk_x = hero_fx + math.sin(fuel_hero_yaw) * (-1.20)
    chk_z = hero_fz + math.cos(fuel_hero_yaw) * (-1.20)
    assert math.hypot(chk_x - lane_x, chk_z - lane_z) < 0.02, "Fuel station lane misalignment!"

    # Compute exact local s along sr_kiemtan_fuel_apron closest to (lane_x, lane_z)
    f_samples = sample_edge_3d(e_fuel, step_m=1.0)
    fuel_edge_s = min(f_samples, key=lambda p: (p[0] - lane_x) ** 2 + (p[2] - lane_z) ** 2)[9]

    # 4. Two rural farm tracks (Rubber Plantation) + 4 Fishbone residential lanes (Pho Cho Kiem Tan)
    stub_specs = (
        (e_rubber, "sr_rubber_farm_w", "n_s03_farm_w0", "n_s03_farm_w1", S_FARM_W, -1, 6.0, 64.0, "rung_cao_su_ql20", "gravel", "none", 6.0),
        (e_rubber, "sr_rubber_farm_e", "n_s03_farm_e0", "n_s03_farm_e1", S_FARM_E, 1, 6.0, 64.0, "rung_cao_su_ql20", "gravel", "none", 6.0),
        (e_kiemtan, "sr_phucnhac_west", "n_s03_pn_w0", "n_s03_pn_w1", S_PHUCNHAC_W, -1, 6.4, 70.0, "pho_cho_kiem_tan", "brick", "both", 6.2),
        (e_kiemtan, "sr_kiemtan_west_lane", "n_s03_kt_w0", "n_s03_kt_w1", S_XROAD_M, -1, 7.4, 78.0, "pho_cho_kiem_tan", "brick", "both", 6.8),
        (e_kiemtan, "sr_kiemtan_east_lane", "n_s03_kt_e0", "n_s03_kt_e1", S_XROAD_M, 1, 7.4, 78.0, "pho_cho_kiem_tan", "brick", "both", 6.8),
        (e_kiemtan, "sr_bachlam_east", "n_s03_bl_e0", "n_s03_bl_e1", S_BACHLAM_E, 1, 6.4, 70.0, "pho_cho_kiem_tan", "brick", "both", 6.2),
    )
    for par_e, eid, n0, n1, sj, side, wm, lm, zid, osh, sws, rad in stub_specs:
        se, ap, sc, send = _build_side_road_stub(cor, par_e, eid, n0, n1, sj, side, wm, lm, zid, osh, sws, radius_m=rad)
        side_edges.append(se)
        aprons.append(ap)
        scenic_roads.append(sc)
        stub_ends.append(send)

    # 5. Temporary frontier turnaround loop at s = 14,380 m (R = 24.0 m >= 22 m, flat Y = 59.0 m)
    r_ta, s_ta_c = 24.0, 14402.0
    ta_cps = (
        [_cp(cor, sv, lv, Y_END) for sv, lv in ((14364.0, 6.5), (14372.0, 11.5), (14380.0, 16.8), (14388.0, 21.2), (14395.0, 23.4))]
        + [_cp(cor, s_ta_c + r_ta * math.cos(math.radians(d)), r_ta * math.sin(math.radians(d)), Y_END) for d in range(90, -91, -15)]
        + [_cp(cor, sv, lv, Y_END) for sv, lv in ((14395.0, -23.4), (14388.0, -21.2), (14380.0, -16.8), (14372.0, -11.5), (14364.0, -6.5))]
    )
    e_turn = _mk_edge(
        "km01_seg03_turnaround_loop", "n_ta_s03_in", "n_ta_s03_out", "turnaround_loop", 1, 0, 11.5, 25,
        "ql20_kiem_tan_north", 14364.0, ta_cps, outer_shoulder="gravel", sidewalk_side="both",
    )
    exit_len = float(sample_edge_3d(e_exit, step_m=2.0)[-1][9])
    for w_end, suf in (("start", "in"), ("end", "out")):
        att = trim_branch_against_parent(e_turn, e_exit, w_end, setback_m=0.25, match_grade_dist_m=18.0)
        aprons.append(build_bell_mouth_apron(
            f"apron_s03_km01_turnaround_{suf}", e_exit, att,
            radius_m=10.5, span_back_m=12.0, span_fwd_m=3.5, material="asphalt",
            emit_curbs=False, snap_parent_step_m=0.0,
            s_min_clamp=max(10.0, exit_len - 24.0), s_max_clamp=exit_len - 0.2,
        ))

    scenic_roads.append({
        "id": "scenic_s03_km01_ql20_langa_cont",
        "kind": "highway_2lane",
        "width_m": W_RURAL,
        "sidewalks": False,
        "points_xyz": [
            [r2(cor.xz(sv, 0.0)[0]), r2(Y_END), r2(cor.xz(sv, 0.0)[1])]
            for sv in (14440.0, 14510.0, 14590.0, 14680.0)
        ],
    })

    edges = [e_taper, e_rubber, e_kiemtan, e_exit, e_hammock, e_fuel, *side_edges, e_turn]
    nodes = [
        _mk_node("n_ml_13000", e_taper["control_points"][0], "waypoint"),
        _mk_node("n_s03_rubber_start", e_taper["control_points"][-1], "waypoint"),
        _mk_node("n_s03_kiemtan_start", e_rubber["control_points"][-1], "waypoint"),
        _mk_node("n_s03_exit_start", e_kiemtan["control_points"][-1], "waypoint"),
        _mk_node("n_ml_14380", e_exit["control_points"][-1], "waypoint"),
    ]
    for e_b, k0, k1 in (
        (e_hammock, "rest", "rest"), (e_fuel, "fuel", "fuel"),
        *((se, "junction", "waypoint") for se in side_edges),
        (e_turn, "turnaround", "turnaround"),
    ):
        nodes.extend([_mk_node(e_b["from"], e_b["control_points"][0], k0), _mk_node(e_b["to"], e_b["control_points"][-1], k1)])

    end_p = sample_edge_3d(e_exit, step_m=2.0)[-1]
    end_yw = round(math.atan2(-end_p[3], -end_p[5]), 4)
    connector_out = {
        "node_id": "n_ml_14380", "edge_id": "ml_ql20_s03_north_exit", "s_m": S_END_M,
        "pos": [r3(end_p[0]), r3(end_p[1]), r3(end_p[2])],
        "tangent": [round(end_p[3], 4), 0.0, round(end_p[5], 4)],
        "yaw_rad": end_yw, "yaw_deg": r2(math.degrees(end_yw)),
        "profile": "ql20_2lane", "width_m": W_RURAL,
    }

    ta_x, ta_z = cor.xz(s_ta_c, 0.0)
    interact_zones = [
        {
            "id": "fuel_kiem_tan_ql20", "trigger_id": "fuel_kiem_tan_ql20", "kind": "fuel",
            "pos": [r2(lane_x), r2(Y_FUEL), r2(lane_z)], "yaw_rad": fuel_road_yaw,
            "half_extents": [3.2, 8.5], "price_per_liter_vnd": 22500, "fuel_price_vnd_per_l": 22500,
            "s_m": S_FUEL_M,
            "label_vi": "Trạm Xăng Dầu Kiệm Tân", "label_en": "Kiem Tan Fuel Station",
            "action_vi": "Đổ Đầy Dầu", "action_en": "Refuel Diesel",
        },
        {
            "id": "turnaround_seg03_km01", "trigger_id": "turnaround_seg03_km01", "kind": "turnaround",
            "pos": [r2(ta_x), r2(Y_END), r2(ta_z)], "yaw_rad": end_yw, "radius_m": 25.0, "s_m": S_END_M,
            "label_vi": "Quay Đầu QL.20 Kiệm Tân Bắc", "label_en": "QL.20 Kiem Tan North Turnaround",
            "action_vi": "Quay Đầu", "action_en": "Turn Around",
            "hint_vi": "Cuối tuyến hiện tại (QL.20 Kiệm Tân Bắc) — Vòng quay đầu hướng về Dầu Giây",
            "hint_en": "Current route frontier (QL.20 Kiem Tan North) — Loop back toward Dau Giay",
        },
    ]

    crosswalks = [
        {"s_m": 14074.0, "width_m": W_TOWN, "length_m": 3.4, "skip_median": False},
        {"s_m": 14096.0, "width_m": W_TOWN, "length_m": 3.4, "skip_median": False},
    ]

    return {
        "nodes": nodes, "edges": edges, "connector_in": dict(CONNECTOR_IN), "connector_out": connector_out,
        "junction_aprons": aprons, "scenic_roads": scenic_roads, "crosswalks": crosswalks,
        "median_breaks": [], "interact_zones": interact_zones, "stub_ends": stub_ends,
        "fuel_lane_pos": [r2(lane_x), r2(Y_FUEL), r2(lane_z)],
        "fuel_hero_pos": [r2(hero_fx), r2(Y_FUEL), r2(hero_fz)],
        "fuel_road_yaw": fuel_road_yaw, "fuel_hero_yaw": fuel_hero_yaw,
        "fuel_fwd": [round(ffx, 4), 0.0, round(ffz, 4)], "fuel_edge_s": r2(fuel_edge_s),
    }
