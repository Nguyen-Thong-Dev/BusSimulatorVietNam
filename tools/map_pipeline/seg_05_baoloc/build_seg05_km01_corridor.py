#!/usr/bin/env python3
"""Corridor, Vertical Profile, Cau Da M'Re, Fishbone Roads, DEM & Heroes — seg_05_deo_baoloc Km 01.

Opens Sector 6 (index 5, s = 22,920.0 -> 24,580.0 m, +1.66 km; rt01_saigon_dalat = 24.58 km) flush
onto locked seg_04 connector_out n_ml_22920 ([11992.345, 235.5, -16922.212], yaw = -0.676):
  - TT. Da M'ri descent (-1.9% to 226.0 m) + 3 Fishbone side roads (Nguyen Van Cu, North Lane, Le Thi Pha)
  - LIVE Fuel Station (fuel_damri_ql20 / tram_xang_damri, Left/NW flat terrace Y=226.8 m)
  - Cau Da M'Re (42 m bridge, deck Y=228.5 m) spanning Suoi Da M'Re (water Y=218.0 m, mossy_rip_rap)
  - Selectable Spawn Zone #15 deo_baoloc_foot (s=24,040 m) + LIVE Rest Bay rest_chan_deo_baoloc (+6h, Y=229.8 m)
  - QCVN Gateway Gantry hero_baoloc_foot_gateway_gantry at s=24,230 m (+Z facing uphill drivers)
  - Opening Deo Bao Loc Climb (24,220..24,580 m, Y=231.5->254.0 m, +6.6..+7.55%, pass_2lane 10.6->11.6 m, +3.5 deg bank)
  - Real AWS Terrarium DEM blended onto road curve + dramatic mountain walls & deep Right ravine -> n_ml_24580.
"""

from __future__ import annotations

import math, os, random, sys
from typing import Any

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
PIPELINE_DIR = os.path.abspath(os.path.join(SCRIPT_DIR, ".."))
for _p in (PIPELINE_DIR, SCRIPT_DIR):
    if _p not in sys.path: sys.path.insert(0, _p)

from corridor_kit.clearance import RoadClearanceIndex, obb_corners_xz, point_in_polygon_xz
from corridor_kit.geometry import CorridorFrame, VerticalProfile, build_dem_heightfield, clamp, r2, r3, smoothstep, wrap_pi
from corridor_kit.scenery import scatter_riverbank_reeds
from v024_seg01_seamless.junction_builder import build_bell_mouth_apron, build_parallel_apron_splice, sample_edge_3d, trim_branch_against_parent

SECTOR_ID, S_START_M, S_END_M, KM01_LEN_M, WATER_Y_DAMRE_M = "seg_05_deo_baoloc", 22920.0, 24580.0, 1660.0, 218.00
CONNECTOR_IN: dict[str, Any] = {
    "node_id": "n_ml_22920", "edge_id": "ml_ql20_s04_deochuoi_exit", "s_m": 22920.0,
    "pos": [11992.345, 235.5, -16922.212], "tangent": [0.6257, 0.0, -0.7801],
    "yaw_rad": -0.676, "yaw_deg": -38.73, "profile": "ql20_2lane", "width_m": 13.0,
}

S_NVC_JCT_M, S_NORTH_LANE_M, S_FUEL_M = 23269.0, 23565.0, 23780.0
S_BRIDGE_START, S_BRIDGE_END = 23930.0, 23972.0
S_SPAWN_BAOLOC_FOOT_M, S_LTP_JCT_M, S_REST_M, S_GATEWAY_M, S_PASS_START_M = 24040.0, 24065.0, 24115.0, 24230.0, 24250.0
W_QL20, W_PASS_BASE, W_PASS_BEND = 13.0, 10.6, 11.6
Y_START, Y_VALLEY_FLOOR, Y_FUEL, Y_BRIDGE, Y_REST, Y_CLIMB_START, Y_END = 235.50, 226.00, 226.80, 228.50, 229.80, 231.50, 254.00
LAT_FUEL_LANE, LAT_FUEL_HERO, LAT_REST_LANE, LAT_REST_HERO = -19.50, -20.70, +17.50, +31.00

CURVE_SPECS: tuple[tuple[str, float, float, float, float, float, float], ...] = (
    ("Damri_Gentle_CCW", 23035.0, 23215.0, 38.0,  +8.0, 0.0, 0.0),
    ("Damri_Sweep_CW",   23445.0, 23655.0, 42.0, -16.0, 0.0, 0.0),
    ("Baoloc_Bend1_CW",  24345.0, 24545.0, 32.0, -34.0, 1.0, +3.5),
)

GROUND_PROFILE_S05_KM01 = VerticalProfile.from_knots([
    (22720.0, Y_START), (S_START_M, Y_START), (22960.0, 234.95), (23160.0, 231.15),
    (23244.0, 228.95), (23254.0, 228.75), (23284.0, 228.75), (23296.0, 228.50), (23355.0, 227.05),
    (23400.0, Y_VALLEY_FLOOR), (23510.0, Y_VALLEY_FLOOR), (23665.0, 226.52), (23710.0, Y_FUEL), (23850.0, Y_FUEL),
    (23876.0, 227.30), (23905.0, 228.18), (S_BRIDGE_START, Y_BRIDGE), (S_BRIDGE_END, Y_BRIDGE), (24015.0, Y_BRIDGE),
    (24036.0, 228.95), (24058.0, Y_REST), (24178.0, Y_REST), (24200.0, 230.65), (24220.0, Y_CLIMB_START),
    (24250.0, 233.00), (24350.0, 239.65), (24495.0, 250.65), (24535.0, 253.25), (24556.0, Y_END),
    (S_END_M, Y_END), (24860.0, Y_END),
])

def y_ground(s_m: float) -> float: return GROUND_PROFILE_S05_KM01.y_at(s_m)

def _plateau_bell(s_m: float, s0: float, s1: float, ramp: float) -> float:
    sv = float(s_m)
    if sv <= s0 or sv >= s1: return 0.0
    if sv < s0 + ramp: return smoothstep(s0, s0 + ramp, sv)
    return (1.0 - smoothstep(s1 - ramp, s1, sv)) if sv > s1 - ramp else 1.0

def _precompute_curve_kappas() -> tuple[list[float], dict[str, float]]:
    k_list, r_map = [], {}
    for name, s0, s1, ramp, ddeg, _, _ in CURVE_SPECS:
        n = 600; ds = (s1 - s0) / n
        integ = sum(_plateau_bell(s0 + (i + 0.5) * ds, s0, s1, ramp) for i in range(n)) * ds
        kp = math.radians(ddeg) / integ; k_list.append(kp); r_map[name] = round(1.0 / abs(kp), 2)
    return k_list, r_map

_CURVE_KAPPAS, CURVE_MIN_RADII = _precompute_curve_kappas()

def kappa_km01(s_m: float) -> float:
    return sum(kp * _plateau_bell(s_m, c[1], c[2], c[3]) for c, kp in zip(CURVE_SPECS, _CURVE_KAPPAS))

def width_km01(s_m: float) -> float:
    sv = float(s_m)
    if sv <= 24220.0: return W_QL20
    if sv < 24290.0: return W_QL20 + (W_PASS_BASE - W_QL20) * smoothstep(24220.0, 24290.0, sv)
    w = W_PASS_BASE
    for _, s0, s1, ramp, _, widen, _ in CURVE_SPECS:
        if widen > 0.0: w = max(w, W_PASS_BASE + widen * _plateau_bell(sv, s0 - 12.0, s1 + 12.0, ramp + 8.0))
    return w

def bank_deg_km01(s_m: float) -> float:
    sv = float(s_m)
    if sv < 24320.0 or sv > 24562.0: return 0.0
    return round(sum(b_pk * _plateau_bell(sv, s0 - 10.0, s1 + 10.0, ramp + 6.0) for _, s0, s1, ramp, _, _, b_pk in CURVE_SPECS if abs(b_pk) > 1e-4), 2)

def is_open_valley_vista(s_m: float, side_sgn: float) -> bool:
    sv = float(s_m)
    return side_sgn > 0.0 and ((24330.0 <= sv <= 24420.0) or (24455.0 <= sv <= 24515.0))

def dist_to_poly_xz(px: float, pz: float, poly: list[tuple[float, float]]) -> float:
    if point_in_polygon_xz(px, pz, poly): return 0.0
    best_sq, n = 1e18, len(poly)
    for i in range(n):
        ax, az = poly[i]; bx, bz = poly[(i + 1) % n]; dx, dz = bx - ax, bz - az; lsq = dx * dx + dz * dz
        t = clamp(((px - ax) * dx + (pz - az) * dz) / lsq, 0.0, 1.0) if lsq > 1e-9 else 0.0
        best_sq = min(best_sq, (px - (ax + dx * t)) ** 2 + (pz - (az + dz * t)) ** 2)
    return math.sqrt(best_sq)

def _integrate_km01(s_end: float = 24860.0, ds: float = 0.5) -> list[tuple[float, float, float, float]]:
    x, z, yaw, s = float(CONNECTOR_IN["pos"][0]), float(CONNECTOR_IN["pos"][2]), float(CONNECTOR_IN["yaw_rad"]), S_START_M
    out = [(s, x, z, yaw)]
    for _ in range(int(round((s_end - S_START_M) / ds))):
        yaw += kappa_km01(s + 0.5 * ds) * ds; x += -math.sin(yaw) * ds; z += -math.cos(yaw) * ds; s += ds
        out.append((s, x, z, yaw))
    return out

def _sample_lut(lut: list[tuple[float, float, float, float]], s_q: float) -> tuple[float, float, float]:
    fi = clamp((float(s_q) - lut[0][0]) / (lut[1][0] - lut[0][0]), 0.0, float(len(lut) - 1))
    i0 = int(math.floor(fi)); i1 = min(i0 + 1, len(lut) - 1); t = fi - i0
    return (lut[i0][1] * (1.0 - t) + lut[i1][1] * t, lut[i0][2] * (1.0 - t) + lut[i1][2] * t, lut[i0][3] * (1.0 - t) + lut[i1][3] * t)

def _mk_node(nid: str, pt: list[float], kind: str) -> dict[str, Any]:
    return {"id": nid, "pos": [r3(pt[0]), r3(pt[1]), r3(pt[2])], "kind": kind, "sector_id": SECTOR_ID, "km_tag": "km01"}

def _mk_edge(eid: str, n0: str, n1: str, profile: str, lf: int, lr: int, w: float, spd: int, zone: str, s0: float, cps: list[list[float]], **extra: Any) -> dict[str, Any]:
    return {"id": eid, "from": n0, "to": n1, "profile": profile, "lanes_fwd": lf, "lanes_rev": lr, "width_m": w, "speed_limit_kmh": spd, "bridge": False, "is_mainline": False, "zone_id": zone, "s_start_m": s0, "control_points": cps, "km_tag": "km01", **extra}

def _cp(cor: CorridorFrame, s_m: float, lat_m: float = 0.0, y_ovr: float | None = None, bank: float = 0.0, w_ovr: float | None = None) -> list[float]:
    x, ys, z, _, _, rx, rz = cor.frame_at(s_m)
    base = [r3(x + rx * lat_m), r3(ys if y_ovr is None else float(y_ovr)), r3(z + rz * lat_m), round(float(bank), 2)]
    return base + [r2(w_ovr)] if w_ovr is not None else base

def _s_grid(s0: float, s1: float, step: float = 14.0) -> list[float]:
    n = max(2, int(round((s1 - s0) / step)))
    return [s0 + (s1 - s0) * (k / float(n)) for k in range(n + 1)]

def _cos_lat(s_a: float, s_b: float, l_a: float, l_b: float, n_pts: int) -> list[tuple[float, float]]:
    return [(s_a + (s_b - s_a) * (k / float(n_pts)), l_a + (l_b - l_a) * 0.5 * (1.0 - math.cos(math.pi * k / float(n_pts)))) for k in range(n_pts + 1)]

def build_s05_km01_corridor(geo_km01: dict[str, Any]) -> tuple[CorridorFrame, dict[str, Any]]:
    """Build exact 1,660.0 m Sector 6 Km 01 CorridorFrame (22,920 -> 24,580 m) flush on n_ml_22920."""
    GROUND_PROFILE_S05_KM01.verify_join_dy(S_START_M, CONNECTOR_IN["pos"][1], tol=0.0005)
    lut = _integrate_km01(s_end=24860.0, ds=0.5)
    _ecps = lambda s_vals: [[r3(px), r3(y_ground(sv)), r3(pz), bank_deg_km01(sv), r2(width_km01(sv))] for sv in s_vals for px, pz, _ in [_sample_lut(lut, sv)]]

    cps_west = _ecps(_s_grid(S_START_M, 23680.0, 16.0))
    cps_west[0] = [CONNECTOR_IN["pos"][0], CONNECTOR_IN["pos"][1], CONNECTOR_IN["pos"][2], 0.0, W_QL20]
    cps_fuel = _ecps(_s_grid(23680.0, S_BRIDGE_START, 14.0)); cps_fuel[0] = list(cps_west[-1])
    cps_br = _ecps([S_BRIDGE_START, 23940.5, 23951.0, 23961.5, S_BRIDGE_END]); cps_br[0] = list(cps_fuel[-1])
    cps_foot = _ecps(_s_grid(S_BRIDGE_END, S_PASS_START_M, 12.0)); cps_foot[0] = list(cps_br[-1])
    cps_climb = _ecps(_s_grid(S_PASS_START_M, S_END_M, 12.0)); cps_climb[0] = list(cps_foot[-1])
    cps_climb[-1][3], cps_climb[-1][4] = 0.0, W_PASS_BASE

    _elen = lambda cps, w: float(sample_edge_3d({"id": "t", "width_m": w, "control_points": cps}, step_m=2.0)[-1][9])
    l_w, l_f, l_b, l_ft, l_c = _elen(cps_west, W_QL20), _elen(cps_fuel, W_QL20), _elen(cps_br, W_QL20), _elen(cps_foot, W_QL20), _elen(cps_climb, W_PASS_BASE)
    err = KM01_LEN_M - (l_w + l_f + l_b + l_ft + l_c)
    if abs(err) > 0.02:
        _, _, yw_e = _sample_lut(lut, S_END_M)
        cps_climb[-1][0] = r3(cps_climb[-1][0] - math.sin(yw_e) * err); cps_climb[-1][2] = r3(cps_climb[-1][2] - math.cos(yw_e) * err)
        cps_climb[-1][1] = r3(Y_END); l_c = _elen(cps_climb, W_PASS_BASE)

    cor = CorridorFrame.from_control_points(S_START_M, [cps_west, cps_fuel, cps_br, cps_foot, cps_climb], y_ground, width_m=W_QL20, step_m=2.0)
    ml_geo = geo_km01.get("mainline") or []
    gx0, gz0 = float(ml_geo[0]["x"]), float(ml_geo[0]["z"])
    ml_end = min(ml_geo, key=lambda p: abs(float(p.get("s_m", 0.0)) - S_END_M))
    g_dx, g_dz = float(ml_end["x"]) - gx0, float(ml_end["z"]) - gz0; g_len = max(math.hypot(g_dx, g_dz), 1.0)
    g_fx, g_fz = g_dx / g_len, g_dz / g_len; g_rx, g_rz = -g_fz, g_fx
    cor.configure_geo_mapper(lambda gx, gz: cor.xz(S_START_M + clamp(((float(gx) - gx0) * g_fx + (float(gz) - gz0) * g_fz) / g_len, -0.05, 1.08) * KM01_LEN_M, (float(gx) - gx0) * g_rx + (float(gz) - gz0) * g_rz), d_yaw=wrap_pi(-0.82 - math.atan2(-g_fx, -g_fz)))
    return cor, {"cps_west": cps_west, "cps_fuel": cps_fuel, "cps_br": cps_br, "cps_foot": cps_foot, "cps_climb": cps_climb, "seg_lens": (l_w, l_f, l_b, l_ft, l_c), "geo_frame": (gx0, gz0, g_fx, g_fz, g_rx, g_rz, g_len)}

def damre_s_hw(lat_m: float) -> tuple[float, float]:
    u = smoothstep(18.0, 138.0, abs(float(lat_m)))
    return 0.5 * (S_BRIDGE_START + S_BRIDGE_END) + (18.0 if lat_m > 0.0 else -15.0) * (u ** 1.25), 10.5 - 3.5 * (u ** 1.15)

def build_damre_river(cor: CorridorFrame) -> dict[str, Any]:
    lats = (-136.0, -112.0, -88.0, -64.0, -40.0, -18.0, 18.0, 40.0, 64.0, 88.0, 112.0, 136.0)
    pts_slat = [(damre_s_hw(lv)[0] - damre_s_hw(lv)[1], lv) for lv in lats] + [(damre_s_hw(140.0)[0], 140.0)] + [(damre_s_hw(lv)[0] + damre_s_hw(lv)[1], lv) for lv in reversed(lats)] + [(damre_s_hw(-140.0)[0], -140.0)]
    return {"id": "suoi_damre", "name": "Suối Đạ M'Rê", "water_y_m": WATER_Y_DAMRE_M, "tint_rgb": [0.11, 0.27, 0.23], "bank_style": "mossy_rip_rap", "points_xz": [[r2(px), r2(pz)] for sv, lv in pts_slat for px, pz in [cor.xz(sv, lv)]], "km_tag": "km01"}

def build_s05_km01_network(cor: CorridorFrame, meta: dict[str, Any]) -> dict[str, Any]:
    """Assemble mainline edges, Cau Da M'Re, 3 Fishbone roads, Fuel & Rest bays, Pass Span & Turnaround."""
    l_w, l_f, l_b, l_ft, l_c = meta["seg_lens"]
    s1, s2, s3, s4 = S_START_M + l_w, S_START_M + l_w + l_f, S_START_M + l_w + l_f + l_b, S_START_M + l_w + l_f + l_b + l_ft

    e_west = _mk_edge("ml_ql20_s05_damri_west", "n_ml_22920", "n_s05_k1_fuel_s", "ql20_2lane", 1, 1, W_QL20, 50, "tt_damri", S_START_M, meta["cps_west"], is_mainline=True, s_end_m=r2(s1))
    e_fuel = _mk_edge("ml_ql20_s05_damri_fuel", "n_s05_k1_fuel_s", "n_s05_k1_br_s", "ql20_2lane", 1, 1, W_QL20, 50, "tram_xang_damri", r2(s1), meta["cps_fuel"], is_mainline=True, s_end_m=r2(s2))
    e_br = _mk_edge("ml_ql20_s05_cau_damre", "n_s05_k1_br_s", "n_s05_k1_br_n", "ql20_2lane", 1, 1, W_QL20, 50, "cau_damre", r2(s2), meta["cps_br"], bridge=True, is_mainline=True, s_end_m=r2(s3))
    e_foot = _mk_edge("ml_ql20_s05_baoloc_foot", "n_s05_k1_br_n", "n_s05_k1_pass_s", "ql20_2lane", 1, 1, W_QL20, 40, "deo_baoloc_foot", r2(s3), meta["cps_foot"], is_mainline=True, s_end_m=r2(s4))
    e_climb = _mk_edge("ml_ql20_s05_baoloc_climb1", "n_s05_k1_pass_s", "n_ml_24580", "pass_2lane", 1, 1, W_PASS_BASE, 40, "deo_baoloc_climb", r2(s4), meta["cps_climb"], is_mainline=True, s_end_m=S_END_M, pass_sides=-1)
    aprons, scenic_roads = [], []

    def _add_branch(eid: str, n0: str, n1: str, parent: dict[str, Any], ap_id: str, w: float, zone: str, s0: float, cps: list[list[float]], rad: float) -> dict[str, Any]:
        ed = _mk_edge(eid, n0, n1, "rural_2lane", 1, 1, w, 30, zone, s0, cps, outer_shoulder="gravel", sidewalk_side="none")
        att = trim_branch_against_parent(ed, parent, "start", setback_m=0.25, match_grade_dist_m=14.0)
        ap = build_bell_mouth_apron(ap_id, parent, att, radius_m=rad, span_back_m=9.0, span_fwd_m=9.0, material="asphalt", emit_curbs=False, snap_parent_step_m=0.0)
        ap["km_tag"] = "km01"; aprons.append(ap); return ed

    y_nvc, y_nl, y_ltp = y_ground(S_NVC_JCT_M), y_ground(S_NORTH_LANE_M), y_ground(S_LTP_JCT_M)
    e_nvc = _add_branch("sr_damri_nguyen_van_cu", "n_s05_nvc_jct", "n_s05_nvc_end", e_west, "apron_s05_k1_nguyen_van_cu", 6.4, "tt_damri", S_NVC_JCT_M, [_cp(cor, S_NVC_JCT_M + ds, lv, y_ovr=y_nvc - 0.008 * max(0.0, lv - 20.0)) for ds, lv in ((0.0, 6.5), (1.0, 18.0), (2.8, 36.0), (5.5, 58.0), (9.5, 84.0), (14.5, 114.0), (19.0, 146.5))], 7.5)
    e_nl = _add_branch("sr_damri_north_lane", "n_s05_nl_jct", "n_s05_nl_end", e_west, "apron_s05_k1_north_lane", 6.0, "tt_damri", S_NORTH_LANE_M, [_cp(cor, S_NORTH_LANE_M + ds, lv, y_ovr=y_nl + 0.012 * max(0.0, abs(lv) - 20.0)) for ds, lv in ((0.0, -6.5), (-0.5, -18.0), (-2.0, -38.0), (-5.0, -66.0), (-8.5, -98.0), (-11.0, -131.5))], 7.0)
    e_ltp = _add_branch("sr_damri_le_thi_pha", "n_s05_ltp_jct", "n_s05_ltp_end", e_foot, "apron_s05_k1_le_thi_pha", 6.2, "deo_baoloc_foot", S_LTP_JCT_M, [_cp(cor, S_LTP_JCT_M + ds, lv, y_ovr=y_ltp + 0.015 * max(0.0, abs(lv) - 20.0)) for ds, lv in ((0.0, -6.5), (-1.5, -19.0), (-4.0, -40.0), (-7.5, -68.0), (-11.5, -100.0), (-15.0, -136.5))], 7.2)

    fuel_pts = _cos_lat(23716.0, 23760.0, -6.5, LAT_FUEL_LANE, 7) + [(23770.0, LAT_FUEL_LANE), (S_FUEL_M, LAT_FUEL_LANE), (23790.0, LAT_FUEL_LANE), (23800.0, LAT_FUEL_LANE)] + _cos_lat(23800.0, 23844.0, LAT_FUEL_LANE, -6.5, 7)[1:]
    e_fbay = _mk_edge("sr_damri_fuel_bay", "n_s05_fuel_in", "n_s05_fuel_out", "plaza_apron", 1, 0, 7.2, 20, "tram_xang_damri", 23716.0, [_cp(cor, sv, lv, Y_FUEL) for sv, lv in fuel_pts], outer_shoulder="concrete", sidewalk_side="none")
    aps_f, _, _ = build_parallel_apron_splice("apron_s05_k1_fuel_bay", e_fuel, e_fbay, material="yard_concrete", setback_m=0.28, match_grade_dist_m=14.0, entry_flare_m=7.0, exit_flare_m=7.0, emit_curbs=False, extra_in_setback_m=0.6, extra_out_setback_m=0.6)
    for ap in aps_f: ap["km_tag"] = "km01"
    aprons.extend(aps_f)

    rest_pts = _cos_lat(24064.0, 24104.0, +6.5, LAT_REST_LANE, 7) + [(24112.0, LAT_REST_LANE), (S_REST_M, LAT_REST_LANE), (24124.0, LAT_REST_LANE), (24132.0, LAT_REST_LANE)] + _cos_lat(24132.0, 24172.0, LAT_REST_LANE, +6.5, 7)[1:]
    e_rbay = _mk_edge("sr_baoloc_foot_rest_bay", "n_s05_rest_in", "n_s05_rest_out", "plaza_apron", 1, 0, 8.6, 20, "deo_baoloc_foot", 24064.0, [_cp(cor, sv, lv, Y_REST) for sv, lv in rest_pts], outer_shoulder="brick", sidewalk_side="none")
    aps_r, _, _ = build_parallel_apron_splice("apron_s05_k1_rest_bay", e_foot, e_rbay, material="yard_concrete", setback_m=0.28, match_grade_dist_m=14.0, entry_flare_m=7.0, exit_flare_m=7.0, emit_curbs=False, extra_in_setback_m=0.6, extra_out_setback_m=0.6)
    for ap in aps_r: ap["km_tag"] = "km01"
    aprons.extend(aps_r)

    r_ta, s_ta_c = 23.2, 24602.0
    ta_cps = [_cp(cor, sv, lv, Y_END) for sv, lv in ((24564.0, 5.3), (24572.0, 11.2), (24580.0, 16.4), (24588.0, 20.5), (24596.0, 22.7))] + [_cp(cor, s_ta_c + r_ta * math.cos(math.radians(d)), r_ta * math.sin(math.radians(d)), Y_END) for d in range(90, -91, -15)] + [_cp(cor, sv, lv, Y_END) for sv, lv in ((24596.0, -22.7), (24588.0, -20.5), (24580.0, -16.4), (24572.0, -11.2), (24564.0, -5.3))]
    e_turn = _mk_edge("km01_seg05_turnaround_loop", "n_ta_s05_k1_in", "n_ta_s05_k1_out", "turnaround_loop", 1, 0, 11.2, 25, "deo_baoloc_climb", 24564.0, ta_cps, outer_shoulder="gravel", sidewalk_side="both")
    c_len = float(sample_edge_3d(e_climb, step_m=2.0)[-1][9])
    for w_end, suf in (("start", "in"), ("end", "out")):
        att = trim_branch_against_parent(e_turn, e_climb, w_end, setback_m=0.25, match_grade_dist_m=14.0)
        ap_t = build_bell_mouth_apron(f"apron_s05_km01_turnaround_{suf}", e_climb, att, radius_m=9.5, span_back_m=11.0, span_fwd_m=3.2, material="asphalt", emit_curbs=False, snap_parent_step_m=0.0, s_min_clamp=max(10.0, c_len - 22.0), s_max_clamp=c_len - 0.2)
        ap_t["km_tag"] = "km01"; aprons.append(ap_t)

    scenic_roads.append({"id": "scenic_s05_km01_baoloc_cont", "kind": "highway_2lane", "width_m": W_PASS_BASE, "sidewalks": False, "km_tag": "km01", "points_xyz": [[r2(cor.xz(sv, 0.0)[0]), r2(Y_END + 0.070 * (sv - 24635.0)), r2(cor.xz(sv, 0.0)[1])] for sv in (24635.0, 24705.0, 24775.0, 24845.0)]})

    fx_f, _, fz_f, _, _, frx_f, frz_f = cor.frame_at(S_FUEL_M); fuel_yaw = round(cor.yaw_at(S_FUEL_M), 4)
    fuel_lane_pos = [r2(fx_f + frx_f * LAT_FUEL_LANE), r2(Y_FUEL), r2(fz_f + frz_f * LAT_FUEL_LANE)]
    fuel_hero_pos = [r2(fx_f + frx_f * LAT_FUEL_HERO), r2(Y_FUEL), r2(fz_f + frz_f * LAT_FUEL_HERO)]
    fuel_hero_yaw = round(wrap_pi(fuel_yaw - math.pi * 0.5), 4)

    rx_r, _, rz_r, _, _, rrx_r, rrz_r = cor.frame_at(S_REST_M); rest_yaw = round(cor.yaw_at(S_REST_M), 4)
    rest_lane_pos = [r2(rx_r + rrx_r * LAT_REST_LANE), r2(Y_REST), r2(rz_r + rrz_r * LAT_REST_LANE)]
    rest_hero_pos = [r2(rx_r + rrx_r * LAT_REST_HERO), r2(Y_REST), r2(rz_r + rrz_r * LAT_REST_HERO)]
    rest_hero_yaw = round(wrap_pi(rest_yaw - math.pi * 0.5), 4)

    gx_g, gy_g, gz_g, gfx_g, gfz_g, _, _ = cor.frame_at(S_GATEWAY_M); gw_yaw = round(cor.yaw_at(S_GATEWAY_M), 4)
    assert math.sin(gw_yaw) * (-gfx_g) + math.cos(gw_yaw) * (-gfz_g) >= 0.999, "Gateway +Z must face oncoming uphill drivers!"
    assert 7.70 - width_km01(S_GATEWAY_M) * 0.5 >= 1.10, "Gateway pier clearance < 1.10m!"

    edges = [e_west, e_fuel, e_br, e_foot, e_climb, e_nvc, e_nl, e_fbay, e_ltp, e_rbay, e_turn]
    nodes = [_mk_node("n_ml_22920", e_west["control_points"][0], "waypoint"), _mk_node("n_s05_k1_fuel_s", e_west["control_points"][-1], "waypoint"), _mk_node("n_s05_k1_br_s", e_fuel["control_points"][-1], "bridge"), _mk_node("n_s05_k1_br_n", e_br["control_points"][-1], "bridge"), _mk_node("n_s05_k1_pass_s", e_foot["control_points"][-1], "waypoint"), _mk_node("n_ml_24580", e_climb["control_points"][-1], "waypoint")]
    for e_b, k0, k1 in ((e_nvc, "junction", "waypoint"), (e_nl, "junction", "waypoint"), (e_fbay, "fuel", "fuel"), (e_ltp, "junction", "waypoint"), (e_rbay, "rest", "rest"), (e_turn, "turnaround", "turnaround")):
        nodes.extend([_mk_node(e_b["from"], e_b["control_points"][0], k0), _mk_node(e_b["to"], e_b["control_points"][-1], k1)])

    end_p = sample_edge_3d(e_climb, step_m=2.0)[-1]; end_yw = round(math.atan2(-end_p[3], -end_p[5]), 4)
    connector_out = {"node_id": "n_ml_24580", "edge_id": "ml_ql20_s05_baoloc_climb1", "s_m": S_END_M, "pos": [r3(end_p[0]), r3(end_p[1]), r3(end_p[2])], "tangent": [round(end_p[3], 4), 0.0, round(end_p[5], 4)], "yaw_rad": end_yw, "yaw_deg": r2(math.degrees(end_yw)), "profile": "pass_2lane", "width_m": W_PASS_BASE}

    bridge_spans = [{"id": "bridge_cau_damre", "name": "Cầu Đạ M'Rê", "edge_id": "ml_ql20_s05_cau_damre", "s_start_m": 0.0, "s_end_m": r2(l_b), "span_count": 2, "deck_width_m": W_QL20, "water_y_m": WATER_Y_DAMRE_M, "glb_path": "", "emit_procedural_deck": False, "emit_procedural_piers": True, "emit_procedural_rails": False, "smooth_curved_box_girder": True, "girder_depth_m": 1.65, "emit_curved_parapets": True, "emit_center_divider": False, "emit_abutment_walls": True, "km_tag": "km01"}]
    mountain_pass_spans = [{"id": "pass_s05_k1_climb1", "edge_id": "ml_ql20_s05_baoloc_climb1", "s_start_m": 0.0, "s_end_m": r2(max(40.0, l_c - 24.0)), "uphill_side": -1, "km_tag": "km01"}]
    rumble_strips = [
        {"id": "rumble_s05_k1_gateway", "edge_id": "ml_ql20_s05_baoloc_climb1", "s_m": 24268.0, "bars": 6, "spacing_m": 1.15, "bar_len_m": 0.42, "side": 0, "km_tag": "km01"},
        {"id": "rumble_s05_k1_bend1_in", "edge_id": "ml_ql20_s05_baoloc_climb1", "s_m": 24338.0, "bars": 6, "spacing_m": 1.15, "bar_len_m": 0.42, "side": 0, "km_tag": "km01"},
        {"id": "rumble_s05_k1_bend1_out", "edge_id": "ml_ql20_s05_baoloc_climb1", "s_m": 24530.0, "bars": 5, "spacing_m": 1.15, "bar_len_m": 0.42, "side": 0, "km_tag": "km01"},
    ]
    ta_x, ta_z = cor.xz(s_ta_c, 0.0)
    interact_zones = [
        {"id": "fuel_damri_ql20", "trigger_id": "fuel_damri_ql20", "kind": "fuel", "km_tag": "km01", "edge_id": "sr_damri_fuel_bay", "pos": fuel_lane_pos, "yaw_rad": fuel_yaw, "half_extents": [3.6, 9.0], "price_per_liter_vnd": 22600, "fuel_price_vnd_per_l": 22600, "s_m": S_FUEL_M, "label_vi": "Trạm Xăng Dầu Đạ M'ri", "label_en": "Da M'ri Fuel Station", "action_vi": "Đổ Đầy Dầu", "action_en": "Refuel Diesel"},
        {"id": "rest_chan_deo_baoloc", "trigger_id": "rest_chan_deo_baoloc", "kind": "rest", "km_tag": "km01", "edge_id": "sr_baoloc_foot_rest_bay", "pos": rest_lane_pos, "yaw_rad": rest_yaw, "half_extents": [4.5, 11.0], "radius_m": 12.5, "rest_hours": 6.0, "advance_hours": 6.0, "repair_bonus_ratio": 0.25, "s_m": S_REST_M, "label_vi": "Trạm Dừng Chân & Kiểm Tra Phanh Chân Đèo Bảo Lộc", "label_en": "Bao Loc Pass Foot Rest & Brake-Check Bay", "action_vi": "Nghỉ Ngơi (+6h)", "action_en": "Rest Stop (+6h)"},
        {"id": "turnaround_seg05_km01", "trigger_id": "turnaround_seg05_km01", "kind": "turnaround", "km_tag": "km01", "pos": [r2(ta_x), r2(Y_END), r2(ta_z)], "yaw_rad": end_yw, "radius_m": 24.0, "s_m": S_END_M, "label_vi": "Quay Đầu Cửa Ngõ Đèo Bảo Lộc (Km 24.58)", "label_en": "Bao Loc Pass Opening Climb Turnaround (Km 24.58)", "action_vi": "Quay Đầu", "action_en": "Turn Around", "hint_vi": "Cuối Sector 6 Km 01 (Chân Đèo Bảo Lộc Km 24.58) — Quay đầu thử phanh về Đạ M'ri & Đèo Chuối", "hint_en": "Sector 6 Km 01 Frontier (Km 24.58) — Loop back toward Da M'ri & Chuoi Pass"},
    ]
    return {
        "nodes": nodes, "edges": edges, "connector_in": CONNECTOR_IN, "connector_out": connector_out,
        "junction_aprons": aprons, "scenic_roads": scenic_roads, "bridge_spans": bridge_spans,
        "mountain_pass_spans": mountain_pass_spans, "rumble_strips": rumble_strips,
        "damre_river": build_damre_river(cor), "interact_zones": interact_zones,
        "fuel_hero_pos": fuel_hero_pos, "fuel_hero_yaw": fuel_hero_yaw, "fuel_lane_pos": fuel_lane_pos,
        "rest_hero_pos": rest_hero_pos, "rest_hero_yaw": rest_hero_yaw, "rest_lane_pos": rest_lane_pos,
        "gateway_pos": [r2(gx_g), r2(gy_g), r2(gz_g)], "gateway_yaw": gw_yaw,
    }

def _make_raw_dem_sampler(geo_km01: dict[str, Any], meta: dict[str, Any]) -> Any:
    dg, bb = geo_km01["dem_grid"], geo_km01["bbox_metric_xz"]
    rows, nx, nz = dg["rows_s_to_n"], int(dg["nx"]), int(dg["nz"])
    x0, x1, z0, z1 = float(bb["x_min"]), float(bb["x_max"]), float(bb["z_min"]), float(bb["z_max"])
    gx0, gz0, g_fx, g_fz, g_rx, g_rz, g_len = meta["geo_frame"]
    def _raw_at(gx: float, gz: float) -> float:
        fx = clamp((gx - x0) / max(x1 - x0, 1e-4), 0.0, 1.0) * (nx - 1); fz = clamp((z1 - gz) / max(z1 - z0, 1e-4), 0.0, 1.0) * (nz - 1)
        ix0, iz0 = min(nx - 2, int(math.floor(fx))), min(nz - 2, int(math.floor(fz))); tx, tz = fx - ix0, fz - iz0
        return (float(rows[iz0][ix0]) * (1.0 - tx) + float(rows[iz0][ix0 + 1]) * tx) * (1.0 - tz) + (float(rows[iz0 + 1][ix0]) * (1.0 - tx) + float(rows[iz0 + 1][ix0 + 1]) * tx) * tz
    def _rel_dy(s_m: float, lat_m: float) -> float:
        t = clamp((float(s_m) - S_START_M) / KM01_LEN_M, -0.08, 1.15); cx, cz = gx0 + g_fx * (t * g_len), gz0 + g_fz * (t * g_len)
        return _raw_at(cx + g_rx * lat_m, cz + g_rz * lat_m) - _raw_at(cx, cz)
    return _rel_dy

def make_s05_km01_dem_heightfield(cor: CorridorFrame, geo_km01: dict[str, Any], meta: dict[str, Any], damre_river: dict[str, Any]) -> tuple[dict[str, float], dict[str, Any], Any]:
    """Blend real AWS Terrarium DEM with sculpted mountain walls, Suoi Da M'Re & deep Right ravine."""
    riv_poly = [(float(p[0]), float(p[-1])) for p in damre_river["points_xz"]]
    rel_dem_fn = _make_raw_dem_sampler(geo_km01, meta)

    def _berm_fn(sm: float, lm: float) -> float:
        sv, lv, al = float(sm), float(lm), abs(float(lm)); y_base = y_ground(sv) - 0.14
        if 23875.0 <= sv <= 24030.0:
            wx, wz = cor.xz(sv, lv)
            if point_in_polygon_xz(wx, wz, riv_poly):
                d_in = min(dist_to_poly_xz(wx, wz, [riv_poly[i], riv_poly[(i + 1) % len(riv_poly)]]) for i in range(len(riv_poly)))
                t_in = smoothstep(0.0, 7.0, d_in)
                return ((WATER_Y_DAMRE_M - 0.45) * (1.0 - t_in) + (WATER_Y_DAMRE_M - 2.35) * t_in) - y_base
            d_sh = dist_to_poly_xz(wx, wz, riv_poly)
            if d_sh < 30.0:
                w_appr = (1.0 - smoothstep(10.5, 24.0, al)) if (sv <= S_BRIDGE_START + 2.0 or sv >= S_BRIDGE_END - 2.0) else 0.0
                return ((WATER_Y_DAMRE_M + 0.30 + (y_base - (WATER_Y_DAMRE_M + 0.30)) * (smoothstep(0.0, 28.0, d_sh) ** 1.15)) * (1.0 - w_appr) + y_base * w_appr) - y_base
        if (23708.0 <= sv <= 23852.0 and lv < 0.0 and al <= 42.0) or (24056.0 <= sv <= 24180.0 and lv > 0.0 and al <= 44.0) or (sv >= 24555.0 and al <= 48.0): return 0.0
        if lv > 0.0 and abs(sv - (S_NVC_JCT_M + 0.13 * lv)) <= 16.0 and al <= 155.0: return -0.008 * max(0.0, lv - 20.0)
        if lv < 0.0 and abs(sv - (S_NORTH_LANE_M - 0.08 * al)) <= 16.0 and al <= 140.0: return 0.012 * max(0.0, al - 20.0)
        if lv < 0.0 and abs(sv - (S_LTP_JCT_M - 0.11 * al)) <= 16.0 and al <= 145.0: return 0.015 * max(0.0, al - 20.0)

        real_dy = clamp(rel_dem_fn(sv, lv), -65.0, 125.0)
        ridge_var = 0.88 + 0.12 * math.sin(sv * 0.014 + al * 0.018) + 0.08 * math.cos(sv * 0.031 - al * 0.011)
        if sv < 24195.0:
            if al < 115.0: return 0.0
            t_b = smoothstep(115.0, 290.0, al)
            if lv < 0.0:
                wall_h = (36.0 * smoothstep(115.0, 250.0, al) + 64.0 * smoothstep(220.0, 420.0, al)) * ridge_var
                return max(wall_h * 0.72 + max(0.0, real_dy) * 0.45 * t_b, 14.0 * t_b)
            w_rav = smoothstep(23850.0, 24195.0, sv)
            hill_se = (26.0 * smoothstep(115.0, 260.0, al) + 46.0 * smoothstep(240.0, 420.0, al)) * ridge_var
            rav_se = -34.0 * smoothstep(115.0, 220.0, al) + 52.0 * smoothstep(255.0, 425.0, al)
            return hill_se * (1.0 - w_rav) + rav_se * w_rav + clamp(real_dy, -24.0, 48.0) * 0.30 * t_b

        w_pass = smoothstep(24195.0, 24258.0, sv)
        if lv < 0.0:
            if al <= 14.0: return 0.0
            up_wall = (36.0 * smoothstep(14.0, 56.0, al) + 58.0 * smoothstep(52.0, 190.0, al) + 46.0 * smoothstep(185.0, 460.0, al)) * ridge_var
            return (up_wall + max(0.0, real_dy) * 0.35 * smoothstep(30.0, 160.0, al)) * w_pass
        if al <= 11.0: return 0.0
        drop_h = -(32.0 * smoothstep(11.0, 42.0, al) + 48.0 * smoothstep(40.0, 150.0, al)) * (0.92 + 0.08 * math.sin(sv * 0.015))
        far_ridge = 112.0 * smoothstep(215.0, 445.0, al) * (0.90 + 0.12 * math.sin(sv * 0.011 + al * 0.012))
        return (drop_h + far_ridge + clamp(real_dy, -30.0, 35.0) * 0.22 * smoothstep(35.0, 180.0, al)) * w_pass

    _s_ovr = lambda sm, lm: S_END_M if (sm > S_END_M and sm <= 24655.0 and abs(lm) <= 52.0) else clamp(sm, S_START_M, S_END_M + 260.0)
    bbox_xz, dem_hf = build_dem_heightfield(cor, S_START_M, S_END_M, berm_fn=_berm_fn, lat_margin_m=580.0, s_pad_m=260.0, nx=260, nz=260, road_drop_m=0.14, water_y_m=WATER_Y_DAMRE_M, clamp_berm_inner_lat_m=0.0, s_override_fn=_s_ovr, outer_berm_enabled=False)

    nx_i, nz_i = int(dem_hf["nx"]), int(dem_hf["nz"])
    hx0, hx1, hz0, hz1 = float(dem_hf["x_min"]), float(dem_hf["x_max"]), float(dem_hf["z_min"]), float(dem_hf["z_max"])
    grid = [[float(v) for v in row] for row in dem_hf["rows_s_to_n"]]
    unlock = [[False] * nx_i for _ in range(nz_i)]
    for iz in range(nz_i):
        wz = hz1 - (hz1 - hz0) * (iz / float(nz_i - 1))
        for ix in range(nx_i):
            wx = hx0 + (hx1 - hx0) * (ix / float(nx_i - 1)); sm, lm = cor.to_slat(wx, wz); al = abs(lm)
            if al < 18.0 or (23875.0 <= sm <= 24030.0 and dist_to_poly_xz(wx, wz, riv_poly) < 22.0): continue
            if (23708.0 <= sm <= 23852.0 and lm < 0.0 and al <= 46.0) or (24056.0 <= sm <= 24180.0 and lm > 0.0 and al <= 48.0) or (sm >= 24555.0 and al <= 54.0): continue
            if (lm > 0.0 and abs(sm - (S_NVC_JCT_M + 0.13 * lm)) <= 20.0 and al <= 160.0) or (lm < 0.0 and abs(sm - (S_NORTH_LANE_M - 0.08 * al)) <= 20.0 and al <= 145.0) or (lm < 0.0 and abs(sm - (S_LTP_JCT_M - 0.11 * al)) <= 20.0 and al <= 150.0): continue
            unlock[iz][ix] = True
    for _ in range(18):
        nxt = [row[:] for row in grid]
        for iz in range(nz_i):
            u_r, g_m, n_r = unlock[iz], grid[iz], nxt[iz]; g_u, g_d = grid[max(0, iz - 1)], grid[min(nz_i - 1, iz + 1)]
            for ix in range(nx_i):
                if u_r[ix]: n_r[ix] = 0.50 * g_m[ix] + 0.125 * (g_u[ix] + g_d[ix] + g_m[max(0, ix - 1)] + g_m[min(nx_i - 1, ix + 1)])
        grid = nxt
    dem_hf["rows_s_to_n"] = [[r2(v) for v in row] for row in grid]
    dem_hf["elev_min_m"] = r2(min(min(r) for r in grid)); dem_hf["elev_max_m"] = r2(max(max(r) for r in grid))

    def _dem_y_smoothed(x: float, z: float) -> float:
        sm, lm = cor.to_slat(x, z)
        if abs(lm) >= 18.0:
            fx = clamp((x - hx0) / max(hx1 - hx0, 1e-4), 0.0, 1.0) * (nx_i - 1); fz = clamp((hz1 - z) / max(hz1 - hz0, 1e-4), 0.0, 1.0) * (nz_i - 1)
            ix0, iz0 = min(nx_i - 2, int(math.floor(fx))), min(nz_i - 2, int(math.floor(fz))); tx, tz = fx - ix0, fz - iz0
            return (grid[iz0][ix0] * (1.0 - tx) + grid[iz0][ix0 + 1] * tx) * (1.0 - tz) + (grid[iz0 + 1][ix0] * (1.0 - tx) + grid[iz0 + 1][ix0 + 1] * tx) * tz
        return cor.sample_dem_y(x, z, berm_fn=_berm_fn, road_drop_m=0.14, clamp_berm_inner_lat_m=0.0, s_override_fn=_s_ovr)

    return bbox_xz, dem_hf, _dem_y_smoothed

def build_s05_heroes_and_river_scene(cor: CorridorFrame, net: dict[str, Any], road_idx: RoadClearanceIndex, paved_lots: list[dict[str, Any]], dem_y_fn: Any, rng: random.Random) -> dict[str, Any]:
    """Place Fuel, Rest & Gateway Heroes, Suoi Da M'Re boulders, Cau Da M'Re bridge lamps & >=10 river reeds."""
    fpx, fpy, fpz = net["fuel_hero_pos"]; f_yaw = net["fuel_hero_yaw"]
    rpx, rpy, rpz = net["rest_hero_pos"]; r_yaw = net["rest_hero_yaw"]
    gpx, gpy, gpz = net["gateway_pos"]; g_yaw = net["gateway_yaw"]

    heroes = [
        {"id": "hero_damri_fuel_station_01", "asset": "hero_kiem_tan_fuel_station", "asset_type": "hero_kiem_tan_fuel_station", "pos": [r2(fpx), r2(fpy), r2(fpz)], "yaw_rad": f_yaw, "s_m": S_FUEL_M, "lateral_m": LAT_FUEL_HERO, "belt": 1, "pad_radius_m": 0.0, "km_tag": "km01"},
        {"id": "hero_baoloc_foot_rest_station_01", "asset": "hero_baoloc_foot_rest_station", "asset_type": "hero_baoloc_foot_rest_station", "pos": [r2(rpx), r2(rpy), r2(rpz)], "yaw_rad": r_yaw, "s_m": S_REST_M, "lateral_m": LAT_REST_HERO, "belt": 1, "pad_radius_m": 0.0, "km_tag": "km01"},
        {"id": "hero_baoloc_foot_gateway_gantry_01", "asset": "hero_baoloc_foot_gateway_gantry", "asset_type": "hero_baoloc_foot_gateway_gantry", "pos": [r2(gpx), r2(gpy), r2(gpz)], "yaw_rad": g_yaw, "s_m": S_GATEWAY_M, "lateral_m": 0.0, "belt": 1, "pad_radius_m": 0.0, "km_tag": "km01"},
    ]
    hero_obbs = [obb_corners_xz(fpx, fpz, 18.4, 13.4, f_yaw), obb_corners_xz(rpx, rpz, 26.4, 11.4, r_yaw), obb_corners_xz(gpx, gpz, 18.2, 2.4, g_yaw)]

    water_props: list[dict[str, Any]] = []
    for side_s in (-1.0, 1.0):
        for al_b, sc_b, dyw in ((22.0, 0.78, 0.4), (38.0, 0.86, -0.6)):
            lb = side_s * al_b; sc_c, hw_c = damre_s_hw(lb)
            for sgn in (-1.0, 1.0):
                sb = sc_c + sgn * (hw_c + 2.8); bx, bz = cor.xz(sb, lb)
                if road_idx.min_clearance(bx, bz) >= 4.5:
                    water_props.append({"asset": "prop_vn_granite_roadside_boulder", "asset_type": "prop_vn_granite_roadside_boulder", "pos": [r2(bx), r2(min(float(dem_y_fn(bx, bz)), WATER_Y_DAMRE_M) - 1.55), r2(bz)], "yaw_rad": round(wrap_pi(cor.yaw_at(sb) + dyw * sgn), 4), "scale": [r2(sc_b), r2(sc_b), r2(sc_b)], "s_m": r2(sb), "lateral_m": r2(lb), "belt": 1, "no_ground_snap": True, "km_tag": "km01"})

    br_yaw = round(cor.yaw_at(0.5 * (S_BRIDGE_START + S_BRIDGE_END)), 4)
    for sv_l in (23938.0, 23964.0):
        for side_l, dyw in ((1.0, 0.0), (-1.0, math.pi)):
            lat_l = side_l * (W_QL20 * 0.5 + 0.22); lx, lz = cor.xz(sv_l, lat_l)
            water_props.append({"asset": "prop_vn_bridge_lamp_single", "asset_type": "prop_vn_bridge_lamp_single", "pos": [r2(lx), r2(Y_BRIDGE + 0.42), r2(lz)], "yaw_rad": round(wrap_pi(br_yaw + dyw), 4), "s_m": sv_l, "lateral_m": r2(lat_l), "belt": 1, "km_tag": "km01"})

    reeds_raw = scatter_riverbank_reeds(cor, road_idx, [net["damre_river"]], rng, paved_lots=paved_lots, default_water_y=WATER_Y_DAMRE_M, max_road_dist_m=136.0, reed_step_m=4.6, min_road_gap=18.5, min_sw_gap=14.0, max_reeds=30, max_hyacinth=0, dem_y_fn=dem_y_fn)
    reeds = [rf for rf in reeds_raw if abs(cor.to_slat(float(rf["pos"][0]), float(rf["pos"][2]))[1]) >= 25.0][:28]
    for rf in reeds: rf["km_tag"] = "km01"
    return {"heroes": heroes, "hero_obbs": hero_obbs, "water_props": water_props, "river_reeds": reeds}
