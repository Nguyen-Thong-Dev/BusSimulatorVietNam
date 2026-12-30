#!/usr/bin/env python3
"""Corridor, Unified Vertical Profile, Bridges, Lakes, Side Roads, LIVE POIs & DEM Helper — seg_04 Km 02.

Extends Sector 5 seg_04_tanphu_madagui (index 4, s = 17,520.0 -> 20,760.0 m, total rt01 = 20.76 km):
  - Flush stitch (dy = 0.000 m) onto Km 01 n_ml_19100 (ql20_2lane, 13.0 m, Y = 68.500 m, yaw = -0.755)
  - Cua Ngo Ranh Gioi Lam Dong border gantry (s = 19,165 m, clear 15.32 m W x 6.49 m H)
  - Cau Da Huoai (40.6 m bridge span, s = 19,327..19,367.6 m, deck Y = 69.00 m) over Suoi Da Guoi (Y = 62.60 m)
  - TT. Madaguoi (Duong Hung Vuong, s = 19,400..20,260 m) w/ 5 snapped OSM side streets + gentle CW curve
  - LIVE Tram Xang Dau Madagui (s = 20,315 m, sr_madagui_fuel_bay dead-on hero Z=+5.30 m, FuelPadTrigger)
  - Nga Ba DT.721 (Duong Tran Phu, s = 20,410 m): 4-lane divided Fishbone arterial (170 m NW)
  - Ho Canh Quan Ma Da Guoi (s = 20,455..20,625 m, Left, Y = 75.50 m, mossy_rip_rap + reeds/hyacinth)
  - Selectable Spawn Zone #13 madagui (s = 20,510 m, lat = +3.2 m) facing Eco Forest Gate & Rest Stop
  - Cong Rung Sinh Thai Madagui (s = 20,530 m) + LIVE Tram Dung Chan Madagui (+6h, s = 20,605 m, RestBayTrigger)
  - Locked connector_out n_ml_20760 (Y = 78.500 m, width = 13.0 m, yaw = -1.025 -> foot of Deo Chuoi) + turnaround.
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

import build_seg04_km01_corridor as km01_c
from corridor_kit.clearance import RoadClearanceIndex, obb_corners_xz, point_in_polygon_xz
from corridor_kit.geometry import (
    CorridorFrame, VerticalProfile, build_dem_heightfield, clamp, make_natural_horizon_berm_fn, r2, r3, smoothstep, wrap_pi,
)
from corridor_kit.scenery import scatter_riverbank_reeds
from v024_seg01_seamless.junction_builder import (
    build_bell_mouth_apron, build_parallel_apron_splice, sample_edge_3d, trim_branch_against_parent,
)

SECTOR_ID = km01_c.SECTOR_ID
S_SEC_START_M, S_KM02_START_M, S_END_M = km01_c.S_START_M, 19100.0, 20760.0
KM02_LEN_M, TOTAL_SEC_LEN_M = 1660.0, 3240.0
WATER_Y_CREEK_M, WATER_Y_LAKE_M = 62.60, 75.50

CONNECTOR_KM01_OUT: dict[str, Any] = {
    "node_id": "n_ml_19100", "edge_id": "ml_ql20_s04_tanphu_north", "s_m": 19100.0,
    "pos": [9701.636, 68.5, -14578.556], "tangent": [0.6853, 0.0, -0.7283],
    "yaw_rad": -0.755, "yaw_deg": -43.26, "profile": "ql20_2lane", "width_m": 13.0,
}

# Exact Km 02 station anchors (m), widths & terrace elevations
S_GANTRY_M, S_BRIDGE_START, S_BRIDGE_END, S_TOWN_START = 19165.0, 19327.0, 19367.6, 19400.0
S_LEHONGPHONG_W, S_TRANBINHTRONG_W, S_PHANCHUTRINH_W, S_NGUYENDU_W, S_PHUNGHUNG_E = 19522.0, 19676.0, 19822.0, 19997.0, 20138.0
S_TOWN_END, S_FUEL_M, S_DT721_M, S_SPAWN_MADAGUI_M, S_ECO_GATE_M, S_REST_M, S_TRANHUNGDAO_W = 20260.0, 20315.0, 20410.0, 20510.0, 20530.0, 20605.0, 20675.0
W_QL20, W_BRIDGE, W_DT721, YAW_KM02_NORTH = 13.0, 13.6, 15.2, -1.025
Y_KM02_START, Y_BRIDGE, Y_FUEL, Y_DT721, Y_REST, Y_END = 68.50, 69.00, 76.80, 77.00, 77.80, 78.50

# Right-flank hero offsets (hero yaw = cor_yaw - pi/2 -> local +Z points -Right toward QL.20):
#   fuel Z=+5.30 -> world_lat = 24.80 - 5.30 = +19.50 m; rest Z=+3.75 -> world_lat = 23.25 - 3.75 = +19.50 m!
LAT_FUEL_LANE, LAT_FUEL_HERO, LAT_ECO_GATE, LAT_REST_LANE, LAT_REST_HERO = 19.50, 24.80, 22.50, 19.50, 23.25

# Unified Vertical Profile Lock (17,520 -> 20,760 m; exact dy = 0.000 m at 17520 & 19100; Km 02 grade <= 1.10%!)
GROUND_PROFILE_S04_FULL = VerticalProfile.from_knots([
    (17360.0, km01_c.Y_START), (17520.0, km01_c.Y_START), (17560.0, 64.05),
    (17760.0, km01_c.Y_ORCHARD_CREST), (17840.0, km01_c.Y_ORCHARD_CREST), (18140.0, 64.65),
    (18200.0, km01_c.Y_BUS_BAY), (18372.0, km01_c.Y_BUS_BAY), (18392.0, km01_c.Y_MARKET), (18455.0, km01_c.Y_MARKET),
    (18520.0, 63.90), (18532.0, km01_c.Y_TALAI_JCT), (18588.0, km01_c.Y_TALAI_JCT),
    (18745.0, km01_c.Y_RES_NW), (18785.0, km01_c.Y_RES_NW), (18865.0, km01_c.Y_RES_SE), (18905.0, km01_c.Y_RES_SE),
    (19055.0, Y_KM02_START), (19100.0, Y_KM02_START),
    (19200.0, 68.75), (19315.0, Y_BRIDGE), (19380.0, Y_BRIDGE), (19400.0, 69.05),
    (19650.0, 71.40), (19950.0, 74.20), (20248.0, Y_FUEL), (20378.0, Y_FUEL),
    (20398.0, Y_DT721), (20430.0, Y_DT721), (20515.0, Y_REST), (20668.0, Y_REST),
    (20738.0, Y_END), (20760.0, Y_END), (21020.0, Y_END),
])


def y_ground_full(s_m: float) -> float:
    return GROUND_PROFILE_S04_FULL.y_at(s_m)


def yaw_profile_km02(s_m: float) -> float:
    """Smooth QL.20 heading through Lam Dong border, Cau Da Huoai, TT. Madaguoi & authentic CW bend to Madagui."""
    sv, y0 = float(s_m), float(CONNECTOR_KM01_OUT["yaw_rad"])
    if sv <= 20145.0: return y0
    if sv <= 20275.0: return y0 + (YAW_KM02_NORTH - y0) * smoothstep(20145.0, 20275.0, sv)
    return YAW_KM02_NORTH


def width_km02(s_m: float) -> float:
    """Smooth carriageway width: 13.0 m -> 13.6 m across Cau Da Huoai (19,327..19,367.6 m) -> 13.0 m."""
    sv = float(s_m)
    if sv <= 19295.0: return W_QL20
    if sv < S_BRIDGE_START: return W_QL20 + (W_BRIDGE - W_QL20) * smoothstep(19295.0, S_BRIDGE_START, sv)
    if sv <= S_BRIDGE_END: return W_BRIDGE
    if sv < 19400.0: return W_BRIDGE + (W_QL20 - W_BRIDGE) * smoothstep(S_BRIDGE_END, 19400.0, sv)
    return W_QL20


def _integrate_km02(s_end: float = 20960.0, ds: float = 0.5) -> list[tuple[float, float, float]]:
    x, z, s = float(CONNECTOR_KM01_OUT["pos"][0]), float(CONNECTOR_KM01_OUT["pos"][2]), S_KM02_START_M
    out = [(s, x, z)]
    for _ in range(int(round((s_end - S_KM02_START_M) / ds))):
        yw = yaw_profile_km02(s + 0.5 * ds)
        x += -math.sin(yw) * ds; z += -math.cos(yw) * ds; s += ds; out.append((s, x, z))
    return out


def _sample_lut(lut: list[tuple[float, float, float]], s_q: float) -> tuple[float, float]:
    fi = clamp((float(s_q) - lut[0][0]) / (lut[1][0] - lut[0][0]), 0.0, float(len(lut) - 1))
    i0 = int(math.floor(fi)); i1 = min(i0 + 1, len(lut) - 1); t = fi - i0
    return lut[i0][1] * (1.0 - t) + lut[i1][1] * t, lut[i0][2] * (1.0 - t) + lut[i1][2] * t


def _mk_node(nid: str, pt: list[float], kind: str) -> dict[str, Any]:
    return {"id": nid, "pos": [r3(pt[0]), r3(pt[1]), r3(pt[2])], "kind": kind, "sector_id": SECTOR_ID, "km_tag": "km02"}


def _mk_edge(eid: str, n0: str, n1: str, profile: str, lf: int, lr: int, w: float, spd: int, zone: str, s0: float, cps: list[list[float]], **extra: Any) -> dict[str, Any]:
    return {"id": eid, "from": n0, "to": n1, "profile": profile, "lanes_fwd": lf, "lanes_rev": lr, "width_m": w, "speed_limit_kmh": spd, "bridge": False, "is_mainline": False, "zone_id": zone, "s_start_m": s0, "control_points": cps, "km_tag": "km02", **extra}


def _cp(cor: CorridorFrame, s_m: float, lat_m: float = 0.0, y_ovr: float | None = None, w_ovr: float | None = None) -> list[float]:
    x, ys, z, _, _, rx, rz = cor.frame_at(s_m)
    base = [r3(x + rx * lat_m), r3(ys if y_ovr is None else float(y_ovr)), r3(z + rz * lat_m), 0.0]
    return base + [r2(w_ovr)] if w_ovr is not None else base


def dist_to_poly_xz(px: float, pz: float, poly: list[tuple[float, float]]) -> float:
    if point_in_polygon_xz(px, pz, poly): return 0.0
    best_sq, n = 1e18, len(poly)
    for i in range(n):
        ax, az = poly[i]; bx, bz = poly[(i + 1) % n]; dx, dz = bx - ax, bz - az; lsq = dx * dx + dz * dz
        t = clamp(((px - ax) * dx + (pz - az) * dz) / lsq, 0.0, 1.0) if lsq > 1e-9 else 0.0
        best_sq = min(best_sq, (px - (ax + dx * t)) ** 2 + (pz - (az + dz * t)) ** 2)
    return math.sqrt(best_sq)


def build_unified_s04_corridor(km01_ml_cps: list[list[list[float]]], geo_km02: dict[str, Any]) -> tuple[CorridorFrame, dict[str, Any]]:
    """Build exact 3,240.0 m unified Sector 5 CorridorFrame (17,520 -> 20,760 m) flush on n_ml_19100."""
    GROUND_PROFILE_S04_FULL.verify_join_dy(S_KM02_START_M, CONNECTOR_KM01_OUT["pos"][1], tol=0.001)
    lut = _integrate_km02(s_end=20960.0, ds=0.5)
    _ecps = lambda s_vals: [[r3(px), r3(y_ground_full(sv)), r3(pz), 0.0, r2(width_km02(sv))] for sv in s_vals for px, pz in [_sample_lut(lut, sv)]]

    cps_border = _ecps([float(s) for s in range(19100, 19321, 20)] + [S_BRIDGE_START])
    cps_border[0] = [CONNECTOR_KM01_OUT["pos"][0], CONNECTOR_KM01_OUT["pos"][1], CONNECTOR_KM01_OUT["pos"][2], 0.0, W_QL20]
    cps_bridge = _ecps([S_BRIDGE_START, 19337.15, 19347.3, 19357.45, S_BRIDGE_END]); cps_bridge[0] = list(cps_border[-1])
    cps_town = _ecps([S_BRIDGE_END, 19380.0] + [float(s) for s in range(19400, 20261, 20)]); cps_town[0] = list(cps_bridge[-1])
    cps_hub = _ecps([float(s) for s in range(20260, 20761, 20)]); cps_hub[0] = list(cps_town[-1])

    _elen = lambda cps, w: float(sample_edge_3d({"id": "t", "width_m": w, "control_points": cps}, step_m=2.0)[-1][9])
    l1, l2, l3, l4 = _elen(cps_border, W_QL20), _elen(cps_bridge, W_BRIDGE), _elen(cps_town, W_QL20), _elen(cps_hub, W_QL20)
    err = KM02_LEN_M - (l1 + l2 + l3 + l4)
    if abs(err) > 0.02:
        yw_e = yaw_profile_km02(S_END_M)
        cps_hub[-1][0] = r3(cps_hub[-1][0] - math.sin(yw_e) * err)
        cps_hub[-1][2] = r3(cps_hub[-1][2] - math.cos(yw_e) * err)
        cps_hub[-1][1] = r3(Y_END); l4 = _elen(cps_hub, W_QL20)

    cor = CorridorFrame.from_control_points(S_SEC_START_M, [*km01_ml_cps, cps_border, cps_bridge, cps_town, cps_hub], y_ground_full, width_m=W_BRIDGE, step_m=2.0)
    ml_geo = geo_km02.get("mainline") or []
    gx0, gz0, gx1, gz1 = float(ml_geo[0]["x"]), float(ml_geo[0]["z"]), float(ml_geo[-1]["x"]), float(ml_geo[-1]["z"])
    g_dx, g_dz = gx1 - gx0, gz1 - gz0; g_len = max(math.hypot(g_dx, g_dz), 1.0)
    g_fx, g_fz = g_dx / g_len, g_dz / g_len; g_rx, g_rz = -g_fz, g_fx

    def _map_geo_km02(gx: float, gz: float) -> tuple[float, float]:
        vx, vz = float(gx) - gx0, float(gz) - gz0
        return cor.xz(S_KM02_START_M + clamp((vx * g_fx + vz * g_fz) / g_len, 0.0, 1.0) * KM02_LEN_M, vx * g_rx + vz * g_rz)

    cor.configure_geo_mapper(_map_geo_km02, d_yaw=wrap_pi(-0.84 - math.atan2(-g_fx, -g_fz)))
    return cor, {"cps_border": cps_border, "cps_bridge": cps_bridge, "cps_town": cps_town, "cps_hub": cps_hub, "seg_lens": (l1, l2, l3, l4)}


def creek_s_hw(lat_m: float) -> tuple[float, float]:
    """Curved Suoi Da Guoi centerline station & half-width (stays strictly inside |lat| <= 145 m!)."""
    u = smoothstep(24.0, 144.0, abs(float(lat_m)))
    return 19347.5 - 48.0 * (u ** 1.35), 13.0 - 6.5 * (u ** 1.2)


def build_km02_rivers(cor: CorridorFrame) -> list[dict[str, Any]]:
    """Build BOTH Km 02 water bodies with bank_style='mossy_rip_rap' strictly inside |lat| <= 146 m (0 DEM seam holes)."""
    lats = (-140.0, -116.0, -92.0, -68.0, -44.0, -20.0, 20.0, 44.0, 68.0, 92.0, 116.0, 140.0)
    s_tip, _ = creek_s_hw(144.0)
    creek_slat = (
        [(creek_s_hw(lv)[0] - creek_s_hw(lv)[1], lv) for lv in lats]
        + [(s_tip, 144.0)]
        + [(creek_s_hw(lv)[0] + creek_s_hw(lv)[1], lv) for lv in reversed(lats)]
        + [(s_tip, -144.0)]
    )
    lake_slat = (
        (20456.0, -25.5), (20476.0, -21.8), (20512.0, -21.5), (20552.0, -21.5), (20592.0, -22.0),
        (20616.0, -26.5), (20625.0, -45.0), (20622.0, -72.0), (20604.0, -98.0), (20572.0, -118.0),
        (20536.0, -134.0), (20496.0, -142.0), (20468.0, -132.0), (20456.0, -104.0), (20454.0, -70.0), (20454.0, -42.0),
    )
    return [
        {"id": "suoi_da_guoi", "name": "Suối Đạ Guôi", "water_y_m": WATER_Y_CREEK_M, "tint_rgb": [0.14, 0.27, 0.20], "bank_style": "mossy_rip_rap", "points_xz": [[r2(px), r2(pz)] for sv, lv in creek_slat for px, pz in [cor.xz(sv, lv)]], "km_tag": "km02"},
        {"id": "ho_canh_quan_madaguoi", "name": "Hồ Cảnh Quan Ma Đa Guôi", "water_y_m": WATER_Y_LAKE_M, "tint_rgb": [0.10, 0.30, 0.25], "bank_style": "mossy_rip_rap", "points_xz": [[r2(px), r2(pz)] for sv, lv in lake_slat for px, pz in [cor.xz(sv, lv)]], "km_tag": "km02"},
    ]


def _build_side_road(
    cor: CorridorFrame, parent_edge: dict[str, Any], eid: str, n0: str, n1: str, s_join: float, side: int,
    width_m: float, len_m: float, zone_id: str, profile: str = "side_road", lf: int = 1, lr: int = 1,
    speed_kmh: int = 30, radius_m: float = 6.6, span_m: float = 7.5, scenic_ext_m: float = 84.0,
) -> tuple[dict[str, Any], dict[str, Any], dict[str, Any], tuple[list[float], tuple[float, float]]]:
    yj = y_ground_full(s_join); _, _, _, _, _, rx, rz = cor.frame_at(s_join); ux, uz = float(side) * rx, float(side) * rz
    step_cnt = max(4, int(round(len_m / 18.0)))
    cps = [_cp(cor, s_join, float(side) * round(len_m * (k / float(step_cnt)), 2), y_ovr=yj) for k in range(step_cnt + 1)]
    edge = _mk_edge(eid, n0, n1, profile, lf, lr, width_m, speed_kmh, zone_id, s_join, cps, outer_shoulder="brick", sidewalk_side="both")
    att = trim_branch_against_parent(edge, parent_edge, "start", setback_m=0.30, match_grade_dist_m=18.0, extra_mouth_setback_m=1.0)
    apron = build_bell_mouth_apron(f"apron_{eid}", parent_edge, att, radius_m=radius_m, span_back_m=span_m, span_fwd_m=span_m, material="asphalt", emit_curbs=False, snap_parent_step_m=0.0)
    apron["km_tag"] = "km02"; end_pt = edge["control_points"][-1]
    scenic = {"id": f"scenic_{eid}_ext", "kind": "side_street", "width_m": width_m, "sidewalks": True, "km_tag": "km02", "points_xyz": [[r2(end_pt[0] + ux * d), r2(yj), r2(end_pt[2] + uz * d)] for d in (0.5, scenic_ext_m * 0.34, scenic_ext_m * 0.68, scenic_ext_m)]}
    return edge, apron, scenic, (end_pt, (ux, uz))


def _cos_lat(s_a: float, s_b: float, l_a: float, l_b: float, n_pts: int) -> list[tuple[float, float]]:
    return [(s_a + (s_b - s_a) * (k / float(n_pts)), l_a + (l_b - l_a) * 0.5 * (1.0 - math.cos(math.pi * k / float(n_pts)))) for k in range(n_pts + 1)]


def _verify_bay_in_hero_frame(bay_edge: dict[str, Any], hx: float, hz: float, hyaw: float, exp_z: float, half_x: float, z_min: float, z_max: float, lbl: str) -> None:
    c_hy, s_hy, checked = math.cos(hyaw), math.sin(hyaw), 0
    for pt in sample_edge_3d(bay_edge, step_m=1.0):
        dx, dz = float(pt[0]) - hx, float(pt[2]) - hz
        lx, lz = c_hy * dx - s_hy * dz, s_hy * dx + c_hy * dz
        if abs(lx) <= half_x:
            checked += 1
            assert abs(lz - exp_z) <= 0.06, f"{lbl} misaligned: lx={lx:.2f}, lz={lz:.3f} != {exp_z:.2f}"
            assert (lz - z_min) >= 2.20 and (z_max - lz) >= 1.50, f"{lbl} bay margin violation: lz={lz:.2f}"
    assert checked >= 20, f"{lbl} expected >= 20 canopy centerline samples, got {checked}"


def build_km02_network(cor: CorridorFrame, meta: dict[str, Any]) -> dict[str, Any]:
    """Assemble Km 02 mainline, Cau Da Huoai bridge, 6 side streets, DT.721 4-lane, BOTH LIVE POI bays & turnaround."""
    l1, l2, l3, l4 = meta["seg_lens"]
    s1, s2, s3 = S_KM02_START_M + l1, S_KM02_START_M + l1 + l2, S_KM02_START_M + l1 + l2 + l3

    e_border = _mk_edge("ml_ql20_s04_lamdong_border", "n_ml_19100", "n_s04_k2_br_s", "ql20_2lane", 1, 1, W_QL20, 60, "ranh_gioi_lam_dong", S_KM02_START_M, meta["cps_border"], is_mainline=True, s_end_m=r2(s1))
    e_bridge = _mk_edge("ml_ql20_s04_cau_da_huoai", "n_s04_k2_br_s", "n_s04_k2_br_n", "ql20_2lane", 1, 1, W_BRIDGE, 60, "ranh_gioi_lam_dong", r2(s1), meta["cps_bridge"], bridge=True, is_mainline=True, s_end_m=r2(s2))
    e_town = _mk_edge("ml_ql20_s04_madagui_town", "n_s04_k2_br_n", "n_s04_k2_hub_s", "ql20_2lane", 1, 1, W_QL20, 50, "tt_madagui", r2(s2), meta["cps_town"], is_mainline=True, s_end_m=r2(s3))
    e_hub = _mk_edge("ml_ql20_s04_madagui_hub", "n_s04_k2_hub_s", "n_ml_20760", "ql20_2lane", 1, 1, W_QL20, 50, "madagui", r2(s3), meta["cps_hub"], is_mainline=True, s_end_m=S_END_M)

    aprons, scenic_roads, stub_ends, side_edges = [], [], [], []
    for spec in (
        (e_town, "sr_madagui_lehongphong_w", "n_s04_lhp0", "n_s04_lhp1", S_LEHONGPHONG_W, -1, 7.4, 86.0, "tt_madagui", "side_road", 1, 1, 30, 7.0, 7.5, 84.0),
        (e_town, "sr_madagui_tranbinhtrong_w", "n_s04_tbt0", "n_s04_tbt1", S_TRANBINHTRONG_W, -1, 6.4, 72.0, "tt_madagui", "side_road", 1, 1, 30, 6.2, 7.5, 80.0),
        (e_town, "sr_madagui_phanchutrinh_w", "n_s04_pct0", "n_s04_pct1", S_PHANCHUTRINH_W, -1, 6.4, 72.0, "tt_madagui", "side_road", 1, 1, 30, 6.2, 7.5, 80.0),
        (e_town, "sr_madagui_nguyendu_w", "n_s04_nd0", "n_s04_nd1", S_NGUYENDU_W, -1, 6.6, 78.0, "tt_madagui", "side_road", 1, 1, 30, 6.4, 7.5, 80.0),
        (e_town, "sr_madagui_phunghung_e", "n_s04_ph0", "n_s04_ph1", S_PHUNGHUNG_E, 1, 6.4, 72.0, "tt_madagui", "side_road", 1, 1, 30, 6.2, 7.5, 80.0),
        (e_hub, "sr_madagui_dt721_nw", "n_s04_dt721_0", "n_s04_dt721_1", S_DT721_M, -1, W_DT721, 170.0, "madagui", "urban_4lane", 2, 2, 40, 8.8, 9.2, 92.0),
        (e_hub, "sr_madagui_tranhungdao_w", "n_s04_thd0", "n_s04_thd1", S_TRANHUNGDAO_W, -1, 7.0, 80.0, "madagui", "side_road", 1, 1, 30, 6.6, 7.5, 80.0),
    ):
        se, ap, sc, send = _build_side_road(cor, *spec)
        side_edges.append(se); aprons.append(ap); scenic_roads.append(sc); stub_ends.append(send)

    # LIVE Fuel & Rest parallel drive-through bays (Right flank, dead-flat terraces, R_min >= 27.5 m)
    def _build_poi_bay(eid: str, n0: str, n1: str, ap_pref: str, zid: str, s_c: float, s0: float, s1: float, s2: float, s3: float, w_b: float, y_b: float, lat_l: float, lat_h: float, exp_z: float, half_x: float, z_min: float, z_max: float) -> dict[str, Any]:
        pts = _cos_lat(s0, s1, 6.50, lat_l, 6) + [(s1 + 9.0, lat_l), (s_c, lat_l), (s2 - 9.0, lat_l), (s2, lat_l)] + _cos_lat(s2, s3, lat_l, 6.50, 6)[1:]
        edge = _mk_edge(eid, n0, n1, "plaza_apron", 1, 0, w_b, 20, zid, s0, [_cp(cor, sv, lv, y_b) for sv, lv in pts], outer_shoulder="brick", sidewalk_side="none")
        aps, _, _ = build_parallel_apron_splice(ap_pref, e_hub, edge, material="yard_concrete", setback_m=0.30, match_grade_dist_m=18.0, entry_flare_m=7.5, exit_flare_m=7.5, emit_curbs=False, extra_in_setback_m=0.8, extra_out_setback_m=0.8)
        for ap in aps: ap["km_tag"] = "km02"
        aprons.extend(aps)
        xc, _, zc, fx, fz, rx, rz = cor.frame_at(s_c)
        lx, lz = xc + rx * lat_l, zc + rz * lat_l; hx, hz = xc + rx * lat_h, zc + rz * lat_h
        lyw = round(cor.yaw_at(s_c), 4); hyw = round(wrap_pi(lyw - math.pi * 0.5), 4)
        _verify_bay_in_hero_frame(edge, hx, hz, hyw, exp_z, half_x, z_min, z_max, eid)
        es = min(sample_edge_3d(edge, step_m=1.0), key=lambda p: (p[0] - lx) ** 2 + (p[2] - lz) ** 2)[9]
        return {"edge": edge, "lane_pos": [r2(lx), r2(y_b), r2(lz)], "fwd": [round(fx, 4), 0.0, round(fz, 4)], "edge_s": r2(es), "lane_yaw": lyw, "hero_pos": [r2(hx), r2(y_b), r2(hz)], "hero_yaw": hyw}

    fuel_b = _build_poi_bay("sr_madagui_fuel_bay", "n_s04_k2_fuel_in", "n_s04_k2_fuel_out", "apron_s04_k2_madagui_fuel", "tram_xang_madagui", S_FUEL_M, 20255.0, 20297.0, 20333.0, 20375.0, 6.2, Y_FUEL, LAT_FUEL_LANE, LAT_FUEL_HERO, 5.30, 11.2, 2.32, 7.20)
    rest_b = _build_poi_bay("sr_madagui_rest_bay", "n_s04_k2_rest_in", "n_s04_k2_rest_out", "apron_s04_k2_madagui_rest", "rest_madagui_ql20", S_REST_M, 20545.0, 20587.0, 20623.0, 20665.0, 6.5, Y_REST, LAT_REST_LANE, LAT_REST_HERO, 3.75, 11.8, -0.05, 7.22)
    e_fuel, e_rest = fuel_b["edge"], rest_b["edge"]

    # Temporary frontier turnaround loop at s = 20,760.0 m (R = 24.0 m >= 22 m, flat Y = 78.50 m, 0 throat lamps!)
    r_ta, s_ta_c = 24.0, 20782.0
    ta_cps = (
        [_cp(cor, sv, lv, Y_END) for sv, lv in ((20744.0, 6.5), (20752.0, 11.5), (20760.0, 16.8), (20768.0, 21.2), (20775.0, 23.4))]
        + [_cp(cor, s_ta_c + r_ta * math.cos(math.radians(d)), r_ta * math.sin(math.radians(d)), Y_END) for d in range(90, -91, -15)]
        + [_cp(cor, sv, lv, Y_END) for sv, lv in ((20775.0, -23.4), (20768.0, -21.2), (20760.0, -16.8), (20752.0, -11.5), (20744.0, -6.5))]
    )
    e_turn = _mk_edge("km02_seg04_turnaround_loop", "n_ta_s04_k2_in", "n_ta_s04_k2_out", "turnaround_loop", 1, 0, 11.5, 25, "madagui", 20744.0, ta_cps, outer_shoulder="gravel", sidewalk_side="both")
    hub_len = float(sample_edge_3d(e_hub, step_m=2.0)[-1][9])
    for w_end, suf in (("start", "in"), ("end", "out")):
        att = trim_branch_against_parent(e_turn, e_hub, w_end, setback_m=0.25, match_grade_dist_m=18.0)
        ap_t = build_bell_mouth_apron(f"apron_s04_km02_turnaround_{suf}", e_hub, att, radius_m=10.5, span_back_m=12.0, span_fwd_m=3.5, material="asphalt", emit_curbs=False, snap_parent_step_m=0.0, s_min_clamp=max(10.0, hub_len - 24.0), s_max_clamp=hub_len - 0.2)
        ap_t["km_tag"] = "km02"; aprons.append(ap_t)

    scenic_roads.append({"id": "scenic_s04_km02_ql20_deochuoi_cont", "kind": "highway_2lane", "width_m": W_QL20, "sidewalks": False, "km_tag": "km02", "points_xyz": [[r2(cor.xz(sv, 0.0)[0]), r2(Y_END + 0.02 * (sv - 20820.0)), r2(cor.xz(sv, 0.0)[1])] for sv in (20820.0, 20900.0, 20980.0, 21070.0)]})

    edges = [e_border, e_bridge, e_town, e_hub, e_fuel, e_rest, *side_edges, e_turn]
    nodes = [_mk_node("n_s04_k2_br_s", e_border["control_points"][-1], "bridge"), _mk_node("n_s04_k2_br_n", e_bridge["control_points"][-1], "bridge"), _mk_node("n_s04_k2_hub_s", e_town["control_points"][-1], "waypoint"), _mk_node("n_ml_20760", e_hub["control_points"][-1], "waypoint")]
    for e_b, k0, k1 in ((e_fuel, "fuel", "fuel"), (e_rest, "rest", "rest"), *((se, "junction", "waypoint") for se in side_edges), (e_turn, "turnaround", "turnaround")):
        nodes.extend([_mk_node(e_b["from"], e_b["control_points"][0], k0), _mk_node(e_b["to"], e_b["control_points"][-1], k1)])

    end_p = sample_edge_3d(e_hub, step_m=2.0)[-1]; end_yw = round(math.atan2(-end_p[3], -end_p[5]), 4)
    connector_out = {"node_id": "n_ml_20760", "edge_id": "ml_ql20_s04_madagui_hub", "s_m": S_END_M, "pos": [r3(end_p[0]), r3(end_p[1]), r3(end_p[2])], "tangent": [round(end_p[3], 4), 0.0, round(end_p[5], 4)], "yaw_rad": end_yw, "yaw_deg": r2(math.degrees(end_yw)), "profile": "ql20_2lane", "width_m": W_QL20}
    bridge_spans = [{"id": "bridge_cau_da_huoai", "name": "Cầu Đạ Huoai", "edge_id": "ml_ql20_s04_cau_da_huoai", "s_start_m": 0.0, "s_end_m": r2(l2), "span_count": 2, "deck_width_m": W_BRIDGE, "water_y_m": WATER_Y_CREEK_M, "glb_path": "", "emit_procedural_deck": False, "emit_procedural_piers": True, "emit_procedural_rails": False, "smooth_curved_box_girder": True, "girder_depth_m": 1.65, "emit_curved_parapets": True, "emit_center_divider": False, "emit_abutment_walls": True, "km_tag": "km02"}]

    ta_x, ta_z = cor.xz(s_ta_c, 0.0)
    interact_zones = [
        {"id": "fuel_madagui_ql20", "trigger_id": "fuel_madagui_ql20", "kind": "fuel", "km_tag": "km02", "edge_id": "sr_madagui_fuel_bay", "pos": fuel_b["lane_pos"], "yaw_rad": fuel_b["lane_yaw"], "half_extents": [3.5, 9.0], "price_per_liter_vnd": 22500, "fuel_price_vnd_per_l": 22500, "s_m": S_FUEL_M, "label_vi": "Trạm Xăng Dầu Madagui", "label_en": "Madagui Fuel Station", "action_vi": "Đổ Đầy Dầu", "action_en": "Refuel Diesel"},
        {"id": "rest_madagui_ql20", "trigger_id": "rest_madagui_ql20", "kind": "rest", "km_tag": "km02", "edge_id": "sr_madagui_rest_bay", "pos": rest_b["lane_pos"], "yaw_rad": rest_b["lane_yaw"], "half_extents": [4.2, 10.5], "radius_m": 12.0, "rest_hours": 6.0, "advance_hours": 6.0, "repair_bonus_ratio": 0.25, "s_m": S_REST_M, "label_vi": "Trạm Dừng Chân Madagui", "label_en": "Madagui Coach Rest Stop", "action_vi": "Nghỉ Ngơi (+6h)", "action_en": "Rest Stop (+6h)"},
        {"id": "turnaround_seg04_km02", "trigger_id": "turnaround_seg04_km02", "kind": "turnaround", "km_tag": "km02", "pos": [r2(ta_x), r2(Y_END), r2(ta_z)], "yaw_rad": end_yw, "radius_m": 25.0, "s_m": S_END_M, "label_vi": "Quay Đầu QL.20 Chân Đèo Chuối", "label_en": "QL.20 Deo Chuoi Foot Turnaround", "action_vi": "Quay Đầu", "action_en": "Turn Around", "hint_vi": "Cuối tuyến hiện tại (Madagui - Chân Đèo Chuối) — Vòng quay đầu hướng về Tân Phú", "hint_en": "Current route frontier (Madagui - Deo Chuoi Foot) — Loop back toward Tan Phu"},
    ]
    crosswalks = [{"s_m": sm_cw, "width_m": W_QL20, "length_m": 3.4, "skip_median": False, "km_tag": "km02"} for sm_cw in (19512.0, 20396.5, 20423.5)]
    return {
        "nodes": nodes, "edges": edges, "connector_out": connector_out, "junction_aprons": aprons, "scenic_roads": scenic_roads,
        "bridge_spans": bridge_spans, "river_polygons": build_km02_rivers(cor), "interact_zones": interact_zones, "crosswalks": crosswalks, "stub_ends": stub_ends,
        "fuel_lane_pos": fuel_b["lane_pos"], "fuel_fwd": fuel_b["fwd"], "fuel_edge_s": fuel_b["edge_s"], "fuel_hero_pos": fuel_b["hero_pos"], "fuel_hero_yaw": fuel_b["hero_yaw"],
        "rest_lane_pos": rest_b["lane_pos"], "rest_fwd": rest_b["fwd"], "rest_edge_s": rest_b["edge_s"], "rest_hero_pos": rest_b["hero_pos"], "rest_hero_yaw": rest_b["hero_yaw"],
    }


def make_s04_full_dem_heightfield(cor: CorridorFrame, rivers: list[dict[str, Any]]) -> tuple[dict[str, float], dict[str, Any], Any]:
    """Build unified s=17,520..20,760 m DEM preserving Km 01 + carving Suoi Da Guoi & Ho Canh Quan Ma Da Guoi."""
    suoi_xz = [(float(p[0]), float(p[-1])) for p in rivers[0]["points_xz"]]
    lake_xz = [(float(p[0]), float(p[-1])) for p in rivers[1]["points_xz"]]
    _bk1 = make_natural_horizon_berm_fn(start_lat_m=115.0, peak_lat_m=235.0, min_h=10.5, max_h=22.0, seed=21)
    _bk1_r = make_natural_horizon_berm_fn(start_lat_m=185.0, peak_lat_m=295.0, min_h=10.5, max_h=22.0, seed=21)
    _bk1_t = make_natural_horizon_berm_fn(start_lat_m=228.0, peak_lat_m=335.0, min_h=10.5, max_h=22.5, seed=23)
    _bk2 = make_natural_horizon_berm_fn(start_lat_m=115.0, peak_lat_m=235.0, min_h=12.0, max_h=24.0, seed=29)
    _bk2_s = make_natural_horizon_berm_fn(start_lat_m=192.0, peak_lat_m=305.0, min_h=12.0, max_h=24.0, seed=29)
    _bk2_dt = make_natural_horizon_berm_fn(start_lat_m=282.0, peak_lat_m=375.0, min_h=12.0, max_h=24.0, seed=31)
    k2_sides = (S_LEHONGPHONG_W, S_TRANBINHTRONG_W, S_PHANCHUTRINH_W, S_NGUYENDU_W, S_PHUNGHUNG_E, S_TRANHUNGDAO_W)

    def _s04_full_berm_fn(sm: float, lm: float) -> float:
        sv, lv, al = float(sm), float(lm), abs(float(lm))
        y_base = y_ground_full(sv) - 0.14
        if 19245.0 <= sv <= 19425.0:
            wx, wz = cor.xz(sv, lv)
            if point_in_polygon_xz(wx, wz, suoi_xz):
                d_in = min(dist_to_poly_xz(wx, wz, [suoi_xz[i], suoi_xz[(i + 1) % len(suoi_xz)]]) for i in range(len(suoi_xz)))
                t_in = smoothstep(0.0, 8.0, d_in)
                return ((WATER_Y_CREEK_M - 0.45) * (1.0 - t_in) + (WATER_Y_CREEK_M - 2.10) * t_in) - y_base
            d_sh = dist_to_poly_xz(wx, wz, suoi_xz)
            if d_sh < 26.0:
                w_appr = (1.0 - smoothstep(10.0, 24.0, al)) if (sv <= S_BRIDGE_START + 1.0 or sv >= S_BRIDGE_END - 1.0) else 0.0
                blended = (WATER_Y_CREEK_M + 0.15 + (y_base - (WATER_Y_CREEK_M + 0.15)) * (smoothstep(0.0, 24.0, d_sh) ** 1.15)) * (1.0 - w_appr) + y_base * w_appr
                return (blended - y_base) + (0.0 if (al < 115.0 or d_sh < 10.0) else float(_bk2(sv, lm)) * smoothstep(10.0, 26.0, d_sh))
        if 20432.0 <= sv <= 20655.0 and lv < -16.5:
            wx, wz = cor.xz(sv, lv)
            if point_in_polygon_xz(wx, wz, lake_xz):
                d_in = min(dist_to_poly_xz(wx, wz, [lake_xz[i], lake_xz[(i + 1) % len(lake_xz)]]) for i in range(len(lake_xz)))
                t_in = smoothstep(0.0, 14.0, d_in)
                return ((WATER_Y_LAKE_M - 0.45) * (1.0 - t_in) + (WATER_Y_LAKE_M - 2.40) * t_in) - y_base
            d_sh = dist_to_poly_xz(wx, wz, lake_xz)
            if d_sh < 22.0:
                w_keep = max(1.0 - smoothstep(17.5, 21.5, -lv), 1.0 - smoothstep(20432.0, 20450.0, sv))
                blended = (WATER_Y_LAKE_M + 0.15 + (y_base - (WATER_Y_LAKE_M + 0.15)) * (smoothstep(0.0, 20.0, d_sh) ** 1.1)) * (1.0 - w_keep) + y_base * w_keep
                return (blended - y_base) + (0.0 if (al < 115.0 or d_sh < 14.0) else float(_bk2(sv, lm)) * smoothstep(12.0, 22.0, d_sh))
        if al < 115.0:
            if sv >= 20855.0 and al >= 30.0:
                return 14.0 * smoothstep(20855.0, 21060.0, sv) * smoothstep(30.0, 115.0, al)
            return 0.0
        if sv <= 19080.0:
            d_tl = abs(sv - km01_c.S_TALAI_JCT_M)
            if d_tl <= 36.0: return float(_bk1_t(sv, lm))
            if d_tl < 72.0: t = smoothstep(36.0, 72.0, d_tl); return (1.0 - t) * float(_bk1_t(sv, lm)) + t * float(_bk1(sv, lm))
            for ctr in (km01_c.S_RES_NW_M, km01_c.S_RES_SE_M):
                d = abs(sv - ctr)
                if d <= 28.0: return float(_bk1_r(sv, lm))
                if d < 58.0: t = smoothstep(28.0, 58.0, d); return (1.0 - t) * float(_bk1_r(sv, lm)) + t * float(_bk1(sv, lm))
            return float(_bk1(sv, lm))
        if lv < 0.0:
            d_dt = abs(sv - S_DT721_M)
            if d_dt <= 38.0: return float(_bk2_dt(sv, lm))
            if d_dt < 74.0: t = smoothstep(38.0, 74.0, d_dt); return (1.0 - t) * float(_bk2_dt(sv, lm)) + t * float(_bk2(sv, lm))
        for ctr in k2_sides:
            d = abs(sv - ctr)
            if d <= 28.0: return float(_bk2_s(sv, lm))
            if d < 58.0: t = smoothstep(28.0, 58.0, d); return (1.0 - t) * float(_bk2_s(sv, lm)) + t * float(_bk2(sv, lm))
        if sv >= 20705.0: t = smoothstep(20705.0, 20755.0, sv); return (1.0 - t) * float(_bk2(sv, lm)) + t * float(_bk2_s(sv, lm))
        if sv < 19140.0: t = smoothstep(19080.0, 19140.0, sv); return (1.0 - t) * float(_bk1(sv, lm)) + t * float(_bk2(sv, lm))
        return float(_bk2(sv, lm))

    _s_ovr = lambda sm, lm: S_END_M if (sm > S_END_M and sm <= 20840.0 and abs(lm) <= 46.0) else clamp(sm, S_SEC_START_M, S_END_M + 180.0)
    bbox_xz, dem_hf = build_dem_heightfield(cor, S_SEC_START_M, S_END_M, berm_fn=_s04_full_berm_fn, lat_margin_m=380.0, s_pad_m=180.0, nx=220, nz=240, road_drop_m=0.14, water_y_m=WATER_Y_CREEK_M, clamp_berm_inner_lat_m=0.0, s_override_fn=_s_ovr, outer_berm_enabled=False)
    dem_y_fn = lambda x, z: cor.sample_dem_y(x, z, berm_fn=_s04_full_berm_fn, road_drop_m=0.14, clamp_berm_inner_lat_m=0.0, s_override_fn=_s_ovr)
    return bbox_xz, dem_hf, dem_y_fn


def build_km02_heroes_and_water_scene(
    cor: CorridorFrame, net: dict[str, Any], road_idx: RoadClearanceIndex, paved_lots: list[dict[str, Any]], dem_y_fn: Any, rng: random.Random,
) -> dict[str, Any]:
    """Place all 4 Stage-19 Madagui Heroes, Suoi Da Guoi boulders, bridge lamps & riverbank reeds/hyacinth."""
    gx, gz = cor.xz(S_GANTRY_M, 0.0); g_yaw = round(cor.yaw_at(S_GANTRY_M), 4)
    _, _, _, _, _, grx, grz = cor.frame_at(S_GANTRY_M)
    assert abs(math.cos(g_yaw) * grx - math.sin(g_yaw) * grz) > 0.999, "Border gantry local +X must align with corridor Right!"

    fhx, fhy, fhz = net["fuel_hero_pos"]; fh_yaw = net["fuel_hero_yaw"]
    egx, egz = cor.xz(S_ECO_GATE_M, LAT_ECO_GATE); eg_yaw = round(wrap_pi(cor.yaw_at(S_ECO_GATE_M) - math.pi * 0.5), 4)
    rhx, rhy, rhz = net["rest_hero_pos"]; rh_yaw = net["rest_hero_yaw"]

    heroes = [
        {"id": "hero_madagui_lamdong_border_gantry_01", "asset": "hero_madagui_lamdong_border_gantry", "asset_type": "hero_madagui_lamdong_border_gantry", "pos": [r2(gx), r2(y_ground_full(S_GANTRY_M)), r2(gz)], "yaw_rad": g_yaw, "s_m": S_GANTRY_M, "lateral_m": 0.0, "belt": 1, "pad_radius_m": 0.0, "km_tag": "km02"},
        {"id": "hero_madagui_fuel_station_01", "asset": "hero_madagui_fuel_station", "asset_type": "hero_madagui_fuel_station", "pos": [r2(fhx), r2(fhy), r2(fhz)], "yaw_rad": fh_yaw, "s_m": S_FUEL_M, "lateral_m": LAT_FUEL_HERO, "belt": 1, "pad_radius_m": 18.0, "km_tag": "km02"},
        {"id": "hero_madagui_eco_forest_gate_01", "asset": "hero_madagui_eco_forest_gate", "asset_type": "hero_madagui_eco_forest_gate", "pos": [r2(egx), r2(Y_REST), r2(egz)], "yaw_rad": eg_yaw, "s_m": S_ECO_GATE_M, "lateral_m": LAT_ECO_GATE, "belt": 1, "pad_radius_m": 12.0, "km_tag": "km02"},
        {"id": "hero_madagui_rest_stop_01", "asset": "hero_madagui_rest_stop", "asset_type": "hero_madagui_rest_stop", "pos": [r2(rhx), r2(rhy), r2(rhz)], "yaw_rad": rh_yaw, "s_m": S_REST_M, "lateral_m": LAT_REST_HERO, "belt": 1, "pad_radius_m": 20.0, "km_tag": "km02"},
    ]
    hero_obbs = [obb_corners_xz(gx, gz, 18.4, 2.8, g_yaw), obb_corners_xz(fhx, fhz, 24.6, 15.6, fh_yaw), obb_corners_xz(egx, egz, 18.6, 6.6, eg_yaw), obb_corners_xz(rhx, rhz, 28.6, 16.0, rh_yaw)]

    water_props: list[dict[str, Any]] = []
    boulder_specs: list[tuple[float, float, float, float]] = [(20516.0, 18.5, 0.52, 0.4), (20542.0, 26.5, 0.55, -0.6)]
    for side_s in (-1.0, 1.0):
        for bi, (al_b, sc_s, sc_n, dyw) in enumerate(((23.0, 0.72, 0.78, 0.35), (38.0, 0.80, 0.76, -0.55), (56.0, 0.86, 0.82, 0.85), (78.0, 0.88, 0.84, -0.95), (104.0, 0.94, 0.90, 0.65))):
            lb = side_s * al_b; sc_c, hw_c = creek_s_hw(lb)
            boulder_specs.append((sc_c - hw_c - (2.8 if bi < 2 else 3.6), lb, sc_s, dyw))
            boulder_specs.append((sc_c + hw_c + (2.8 if bi < 2 else 3.6), lb, sc_n, -dyw))
    for sb, lb, sc_b, dyw in boulder_specs:
        bx, bz = cor.xz(sb, lb)
        if road_idx.min_clearance(bx, bz) >= 5.5:
            water_props.append({"asset": "prop_vn_granite_roadside_boulder", "asset_type": "prop_vn_granite_roadside_boulder", "pos": [r2(bx), r2(float(dem_y_fn(bx, bz)) - 0.35), r2(bz)], "yaw_rad": round(wrap_pi(cor.yaw_at(sb) + dyw), 4), "scale": [r2(sc_b), r2(sc_b), r2(sc_b)], "s_m": r2(sb), "lateral_m": r2(lb), "belt": 1 if abs(lb) <= 42.0 else 2, "no_ground_snap": True, "km_tag": "km02"})

    br_yaw = round(cor.yaw_at(0.5 * (S_BRIDGE_START + S_BRIDGE_END)), 4)
    for sv_l in (19337.0, 19357.5):
        for side, dyw in ((1.0, 0.0), (-1.0, math.pi)):
            lx, lz = cor.xz(sv_l, side * 7.02)
            water_props.append({"asset": "prop_vn_bridge_lamp_single", "asset_type": "prop_vn_bridge_lamp_single", "pos": [r2(lx), r2(Y_BRIDGE + 0.42), r2(lz)], "yaw_rad": round(wrap_pi(br_yaw + dyw), 4), "s_m": sv_l, "lateral_m": r2(side * 7.02), "km_tag": "km02"})

    reeds_suoi = scatter_riverbank_reeds(cor, road_idx, [net["river_polygons"][0]], rng, paved_lots=paved_lots, default_water_y=WATER_Y_CREEK_M, max_road_dist_m=142.0, reed_step_m=7.5, hyacinth_step_m=11.0, min_road_gap=5.5, min_sw_gap=3.0, max_reeds=26, max_hyacinth=14)
    reeds_lake = scatter_riverbank_reeds(cor, road_idx, [net["river_polygons"][1]], rng, paved_lots=paved_lots, default_water_y=WATER_Y_LAKE_M, max_road_dist_m=165.0, reed_step_m=12.0, hyacinth_step_m=16.0, min_road_gap=5.5, min_sw_gap=3.0, max_reeds=16, max_hyacinth=10)
    reeds = reeds_suoi + reeds_lake
    for r in reeds: r["km_tag"] = "km02"
    assert len(reeds_suoi) >= 6 and len(reeds_lake) >= 6, f"Need >=6 reeds/hyacinth per water body (suoi={len(reeds_suoi)}, lake={len(reeds_lake)})"
    return {"heroes": heroes, "hero_obbs": hero_obbs, "water_props": water_props, "reeds": reeds, "reeds_suoi_count": len(reeds_suoi), "reeds_lake_count": len(reeds_lake)}
