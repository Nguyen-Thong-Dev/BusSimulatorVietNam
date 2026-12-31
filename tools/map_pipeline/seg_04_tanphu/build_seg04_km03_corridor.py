#!/usr/bin/env python3
"""Corridor, Asymmetric Mountain Pass Alignment, Vertical Profile, Viaduct, Escape Ramp, Summit & DEM — seg_04 Km 03.

Extends Sector 5 seg_04_tanphu_madagui seamlessly from Km 02 (n_ml_20760, s = 20,760.0 -> 22,920.0 m,
+2.16 km selective-compression mountain climb; Sector 5 = 5.40 km, total rt01_saigon_dalat = 22.92 km):
  - Flush stitch (dy = 0.000 m) onto locked n_ml_20760 ([10932.836, 78.5, -15672.803], yaw = -1.025)
  - Selectable Spawn Zone #14 deo_chuoi (s = 20,820 m, lat = +2.6 m, speed 40 km/h) at Chan Deo Chuoi
  - Intensive 8.5-10.0% continuous climb (+161.5 m -> Summit Y = 240.00 m) through 5 authentic curves:
      Curve 1 CCW (R~41.6m), Hairpin 1 CW (R~29.8m, -104 deg), Hairpin 2 CCW (R~27.6m, +110 deg),
      Curve 3 CW (R~34.1m, -94 deg), Curve 4 CCW (R~38.6m, +46 deg) with apex widening & +-4.0..5.2 deg bank
  - Cau Can Deo Chuoi (52.0 m viaduct, s = 21,538..21,590 m, deck Y = 145.9..149.4 m) over Suoi Deo Chuoi (130.0 m)
  - Duong Lanh Nan / Bai Kiem Tra Phanh (sr_deochuoi_escape_ramp + hero_deochuoi_escape_ramp_portal + flat terrace)
  - Dinh Deo Chuoi (350 m ASL, Y = 240.00 m): drive-through bay sr_deochuoi_summit_rest + hero_deochuoi_summit_viewpoint
      + LIVE RestBayTrigger rest_deochuoi_summit (+6h) overlooking deep misty mountain valley
  - Asymmetric MountainPassMesher spans (climb1 uphill_side=+1, climb2 uphill_side=-1) + 6 QCVN rumble_strips
  - Locked connector_out n_ml_22920 (Y = 235.500 m, width = 13.0 m, NE toward TT. Da M'ri / Deo Bao Loc seg_05)
      + R = 23.0 m frontier turnaround loop km03_seg04_turnaround_loop (0 throat lamps).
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
import build_seg04_km02_corridor as km02_c
from corridor_kit.clearance import RoadClearanceIndex, obb_corners_xz, point_in_polygon_xz
from corridor_kit.geometry import (
    CorridorFrame, VerticalProfile, build_dem_heightfield, clamp, make_natural_horizon_berm_fn, r2, r3, smoothstep, wrap_pi,
)
from corridor_kit.scenery import scatter_riverbank_reeds
from v024_seg01_seamless.junction_builder import (
    build_bell_mouth_apron, build_parallel_apron_splice, sample_edge_3d, trim_branch_against_parent,
)

SECTOR_ID = km01_c.SECTOR_ID
S_SEC_START_M, S_KM03_START_M, S_END_M = km01_c.S_START_M, 20760.0, 22920.0
KM03_LEN_M, TOTAL_SEC_LEN_M = 2160.0, 5400.0
WATER_Y_RAVINE_M = 130.00

CONNECTOR_KM02_OUT: dict[str, Any] = {
    "node_id": "n_ml_20760", "edge_id": "ml_ql20_s04_madagui_hub", "s_m": 20760.0,
    "pos": [10932.836, 78.5, -15672.803], "tangent": [0.8547, 0.0, -0.5191],
    "yaw_rad": -1.025, "yaw_deg": -58.73, "profile": "ql20_2lane", "width_m": 13.0,
}

# Exact Km 03 station anchors (m), widths & elevations
S_PASS_START_M, S_SPAWN_DEOCHUOI_M = 20800.0, 20820.0
S_VIADUCT_START, S_VIADUCT_END = 21538.0, 21590.0
S_ESCAPE_JOIN_M, S_ESCAPE_BENCH_END = 22072.0, 22180.0
S_SUMMIT_FLAT_START, S_SUMMIT_REST_M, S_SUMMIT_FLAT_END = 22605.0, 22672.5, 22740.0
S_PASS_END_M = 22780.0
W_QL20, W_PASS_BASE, W_VIADUCT, W_ESCAPE, W_SUMMIT_BAY = 13.0, 10.2, 11.4, 8.4, 9.0
Y_KM03_START, Y_ESCAPE_PAD, Y_SUMMIT, Y_END = 78.50, 203.00, 240.00, 235.50
LAT_SUMMIT_BAY, LAT_SUMMIT_HERO = 15.00, 28.00

# Curvature profile: (name, s0, s1, ramp_m, target_dyaw_deg, widen_m, bank_peak_deg)
# Sign convention: dyaw > 0 = CCW Left turn (bank < 0); dyaw < 0 = CW Right turn (bank > 0)
CURVE_SPECS: tuple[tuple[str, float, float, float, float, float, float], ...] = (
    ("Curve1_CCW",   20930.0, 21010.0, 35.0,  +62.0, 1.4, -4.2),
    ("Hairpin1_CW",  21175.0, 21259.0, 30.0, -104.0, 2.0, +5.0),
    ("Hairpin2_CCW", 21680.0, 21763.0, 30.0, +110.0, 2.2, -5.2),
    ("Curve3_CW",    22225.0, 22311.0, 30.0,  -94.0, 1.8, +4.8),
    ("Curve4_CCW",   22370.0, 22430.0, 28.0,  +46.0, 1.4, -4.0),
)

# Unified Vertical Profile Lock (17,520 -> 22,920 m; exact dy = 0.000 m at 17520, 19100 & 20760; max grade = 10.00%!)
_KM01_KM02_KNOTS = [k for k in km02_c.GROUND_PROFILE_S04_FULL.knots if k[0] <= S_KM03_START_M]
GROUND_PROFILE_S04_FULL = VerticalProfile.from_knots([
    *_KM01_KM02_KNOTS,
    (20808.0, 78.65), (20852.0, 81.25), (20885.0, 84.15), (20920.0, 87.35),
    (21160.0, 110.40), (21360.0, 130.00), (21520.0, 144.60),
    (S_VIADUCT_START, 145.90), (S_VIADUCT_END, 149.40), (21620.0, 151.80),
    (21820.0, 171.80), (22040.0, 193.80), (22070.0, 196.10),
    (22180.0, 202.20), (22210.0, 204.50), (22520.0, 235.50),
    (22560.0, 238.50), (22590.0, 239.80), (S_SUMMIT_FLAT_START, Y_SUMMIT),
    (S_SUMMIT_FLAT_END, Y_SUMMIT), (22770.0, 239.60), (22868.0, 236.00), (22892.0, Y_END), (S_END_M, Y_END), (23220.0, Y_END),
])


def y_ground_full(s_m: float) -> float:
    return GROUND_PROFILE_S04_FULL.y_at(s_m)


def _plateau_bell(s_m: float, s0: float, s1: float, ramp: float) -> float:
    sv = float(s_m)
    if sv <= s0 or sv >= s1: return 0.0
    if sv < s0 + ramp: return smoothstep(s0, s0 + ramp, sv)
    if sv > s1 - ramp: return 1.0 - smoothstep(s1 - ramp, s1, sv)
    return 1.0


def _precompute_curve_kappas() -> tuple[list[float], dict[str, float]]:
    k_list, r_map = [], {}
    for name, s0, s1, ramp, ddeg, _, _ in CURVE_SPECS:
        n = 800; ds = (s1 - s0) / n
        integ = sum(_plateau_bell(s0 + (i + 0.5) * ds, s0, s1, ramp) for i in range(n)) * ds
        kp = math.radians(ddeg) / integ
        k_list.append(kp); r_map[name] = round(1.0 / abs(kp), 2)
    return k_list, r_map


_CURVE_KAPPAS, CURVE_MIN_RADII = _precompute_curve_kappas()


def kappa_km03(s_m: float) -> float:
    return sum(kp * _plateau_bell(s_m, c[1], c[2], c[3]) for c, kp in zip(CURVE_SPECS, _CURVE_KAPPAS))


def width_km03(s_m: float) -> float:
    """Smooth mountain pass width: 13.0->10.2 m, apex widening to 11.6-12.4 m, 11.4 m viaduct, 10.2->13.0 m exit."""
    sv = float(s_m)
    if sv <= S_KM03_START_M: return W_QL20
    if sv < 20860.0: return W_QL20 + (W_PASS_BASE - W_QL20) * smoothstep(S_KM03_START_M, 20860.0, sv)
    if sv > S_PASS_END_M: return W_PASS_BASE + (W_QL20 - W_PASS_BASE) * smoothstep(S_PASS_END_M, S_END_M, sv)
    w = W_PASS_BASE
    if 21508.0 <= sv <= 21620.0:
        t_br = smoothstep(21508.0, S_VIADUCT_START, sv) if sv < S_VIADUCT_START else (1.0 - smoothstep(S_VIADUCT_END, 21620.0, sv) if sv > S_VIADUCT_END else 1.0)
        w = max(w, W_PASS_BASE + (W_VIADUCT - W_PASS_BASE) * t_br)
    for _, s0, s1, ramp, _, widen, _ in CURVE_SPECS:
        w = max(w, W_PASS_BASE + widen * _plateau_bell(sv, s0 - 12.0, s1 + 12.0, ramp + 8.0))
    return w


def bank_deg_km03(s_m: float) -> float:
    """Superelevation banked INTO each curve (+bank on CW Right turns, -bank on CCW Left turns)."""
    sv = float(s_m)
    if 21520.0 <= sv <= 21608.0 or sv < 20905.0 or sv > 22460.0: return 0.0
    b = 0.0
    for _, s0, s1, ramp, _, _, b_pk in CURVE_SPECS:
        b += b_pk * _plateau_bell(sv, s0 - 10.0, s1 + 10.0, ramp + 6.0)
    return round(b, 2)


def uphill_side_at(s_m: float) -> int:
    """Return mountain-cut side (+1 Right before Cau Can viaduct, -1 Left after viaduct)."""
    return 1 if float(s_m) < 0.5 * (S_VIADUCT_START + S_VIADUCT_END) else -1


def is_open_valley_vista(s_m: float, side_sgn: float) -> bool:
    """True on the Taluy Am side of our 3+1 deliberate panoramic mountain valley vistas (guardrail foreground only)."""
    sv = float(s_m)
    if side_sgn < 0.0 and 21150.0 <= sv <= 21350.0: return True   # Vista #1: outside Hairpin 1 (Left chasm)
    if side_sgn > 0.0 and 21670.0 <= sv <= 21930.0: return True   # Vista #2: outside Hairpin 2 (Right chasm)
    if side_sgn > 0.0 and 22340.0 <= sv <= 22780.0: return True   # Vista #3 + Summit Overlook (Right chasm)
    return False


def _integrate_km03(s_end: float = 23180.0, ds: float = 0.5) -> list[tuple[float, float, float, float]]:
    x, z, yaw = float(CONNECTOR_KM02_OUT["pos"][0]), float(CONNECTOR_KM02_OUT["pos"][2]), float(CONNECTOR_KM02_OUT["yaw_rad"])
    s = S_KM03_START_M; out = [(s, x, z, yaw)]
    for _ in range(int(round((s_end - S_KM03_START_M) / ds))):
        yaw += kappa_km03(s + 0.5 * ds) * ds
        x += -math.sin(yaw) * ds; z += -math.cos(yaw) * ds; s += ds
        out.append((s, x, z, yaw))
    return out


def _sample_lut(lut: list[tuple[float, float, float, float]], s_q: float) -> tuple[float, float, float]:
    fi = clamp((float(s_q) - lut[0][0]) / (lut[1][0] - lut[0][0]), 0.0, float(len(lut) - 1))
    i0 = int(math.floor(fi)); i1 = min(i0 + 1, len(lut) - 1); t = fi - i0
    return (
        lut[i0][1] * (1.0 - t) + lut[i1][1] * t,
        lut[i0][2] * (1.0 - t) + lut[i1][2] * t,
        lut[i0][3] * (1.0 - t) + lut[i1][3] * t,
    )


def _mk_node(nid: str, pt: list[float], kind: str) -> dict[str, Any]:
    return {"id": nid, "pos": [r3(pt[0]), r3(pt[1]), r3(pt[2])], "kind": kind, "sector_id": SECTOR_ID, "km_tag": "km03"}


def _mk_edge(eid: str, n0: str, n1: str, profile: str, lf: int, lr: int, w: float, spd: int, zone: str, s0: float, cps: list[list[float]], **extra: Any) -> dict[str, Any]:
    return {"id": eid, "from": n0, "to": n1, "profile": profile, "lanes_fwd": lf, "lanes_rev": lr, "width_m": w, "speed_limit_kmh": spd, "bridge": False, "is_mainline": False, "zone_id": zone, "s_start_m": s0, "control_points": cps, "km_tag": "km03", **extra}


def _cp(cor: CorridorFrame, s_m: float, lat_m: float = 0.0, y_ovr: float | None = None, bank: float = 0.0, w_ovr: float | None = None) -> list[float]:
    x, ys, z, _, _, rx, rz = cor.frame_at(s_m)
    base = [r3(x + rx * lat_m), r3(ys if y_ovr is None else float(y_ovr)), r3(z + rz * lat_m), round(float(bank), 2)]
    return base + [r2(w_ovr)] if w_ovr is not None else base


def _s_grid(s0: float, s1: float, step: float = 12.0) -> list[float]:
    n = max(2, int(round((s1 - s0) / step)))
    return [s0 + (s1 - s0) * (k / float(n)) for k in range(n + 1)]


def build_unified_s04_km03_corridor(prefix_ml_cps: list[list[list[float]]], geo_km03: dict[str, Any]) -> tuple[CorridorFrame, dict[str, Any]]:
    """Build exact 5,400.0 m unified Sector 5 CorridorFrame (17,520 -> 22,920 m) flush on n_ml_20760."""
    GROUND_PROFILE_S04_FULL.verify_join_dy(S_KM03_START_M, CONNECTOR_KM02_OUT["pos"][1], tol=0.001)
    lut = _integrate_km03(s_end=23180.0, ds=0.5)
    _ecps = lambda s_vals: [
        [r3(px), r3(y_ground_full(sv)), r3(pz), bank_deg_km03(sv), r2(width_km03(sv))]
        for sv in s_vals for px, pz, _ in [_sample_lut(lut, sv)]
    ]

    cps_foot = _ecps([20760.0, 20773.33, 20786.67, S_PASS_START_M])
    cps_foot[0] = [CONNECTOR_KM02_OUT["pos"][0], CONNECTOR_KM02_OUT["pos"][1], CONNECTOR_KM02_OUT["pos"][2], 0.0, W_QL20]
    cps_climb1 = _ecps(_s_grid(S_PASS_START_M, S_VIADUCT_START, 12.0)); cps_climb1[0] = list(cps_foot[-1])
    cps_viaduct = _ecps([S_VIADUCT_START, 21551.0, 21564.0, 21577.0, S_VIADUCT_END]); cps_viaduct[0] = list(cps_climb1[-1])
    cps_climb2 = _ecps(_s_grid(S_VIADUCT_END, S_PASS_END_M, 12.0)); cps_climb2[0] = list(cps_viaduct[-1])
    cps_exit = _ecps(_s_grid(S_PASS_END_M, S_END_M, 14.0)); cps_exit[0] = list(cps_climb2[-1])

    _elen = lambda cps, w: float(sample_edge_3d({"id": "t", "width_m": w, "control_points": cps}, step_m=2.0)[-1][9])
    l_ft, l_c1, l_br, l_c2, l_ex = (
        _elen(cps_foot, W_QL20), _elen(cps_climb1, W_PASS_BASE), _elen(cps_viaduct, W_VIADUCT),
        _elen(cps_climb2, W_PASS_BASE), _elen(cps_exit, W_QL20),
    )
    err = KM03_LEN_M - (l_ft + l_c1 + l_br + l_c2 + l_ex)
    if abs(err) > 0.02:
        _, _, yw_e = _sample_lut(lut, S_END_M)
        cps_exit[-1][0] = r3(cps_exit[-1][0] - math.sin(yw_e) * err)
        cps_exit[-1][2] = r3(cps_exit[-1][2] - math.cos(yw_e) * err)
        cps_exit[-1][1] = r3(Y_END); l_ex = _elen(cps_exit, W_QL20)

    # Verify non-adjacent horizontal separation >= 55 m across all Km 03 mainline samples!
    k3_pts = [(p[0], p[2], S_KM03_START_M + idx * 5.0) for idx, p in enumerate(sample_edge_3d({"id": "k3", "width_m": W_PASS_BASE, "control_points": cps_foot[:-1] + cps_climb1[:-1] + cps_viaduct[:-1] + cps_climb2[:-1] + cps_exit}, step_m=5.0))]
    min_sep = min(
        math.hypot(k3_pts[j][0] - k3_pts[i][0], k3_pts[j][1] - k3_pts[i][1])
        for i in range(len(k3_pts)) for j in range(i + 24, len(k3_pts))
    )
    assert min_sep >= 55.0, f"Km 03 non-adjacent horizontal separation {min_sep:.1f}m < 55.0m!"

    cor = CorridorFrame.from_control_points(
        S_SEC_START_M, [*prefix_ml_cps, cps_foot, cps_climb1, cps_viaduct, cps_climb2, cps_exit],
        y_ground_full, width_m=W_QL20, step_m=2.0,
    )
    ml_geo = geo_km03.get("mainline") or []
    gx0, gz0, gx1, gz1 = float(ml_geo[0]["x"]), float(ml_geo[0]["z"]), float(ml_geo[-1]["x"]), float(ml_geo[-1]["z"])
    g_dx, g_dz = gx1 - gx0, gz1 - gz0; g_len = max(math.hypot(g_dx, g_dz), 1.0)
    g_fx, g_fz = g_dx / g_len, g_dz / g_len; g_rx, g_rz = -g_fz, g_fx

    def _map_geo_km03(gx: float, gz: float) -> tuple[float, float]:
        vx, vz = float(gx) - gx0, float(gz) - gz0
        return cor.xz(S_KM03_START_M + clamp((vx * g_fx + vz * g_fz) / g_len, 0.0, 1.0) * KM03_LEN_M, vx * g_rx + vz * g_rz)

    cor.configure_geo_mapper(_map_geo_km03, d_yaw=wrap_pi(-0.85 - math.atan2(-g_fx, -g_fz)))
    return cor, {
        "cps_foot": cps_foot, "cps_climb1": cps_climb1, "cps_viaduct": cps_viaduct, "cps_climb2": cps_climb2, "cps_exit": cps_exit,
        "seg_lens": (l_ft, l_c1, l_br, l_c2, l_ex), "min_sep_m": round(min_sep, 1),
    }


def ravine_s_hw(lat_m: float) -> tuple[float, float]:
    """Curved mountain ravine creek under Cau Can Deo Chuoi (strictly inside |lat| <= 136 m!)."""
    u = smoothstep(20.0, 134.0, abs(float(lat_m)))
    return 0.5 * (S_VIADUCT_START + S_VIADUCT_END) + (16.0 if lat_m > 0.0 else -14.0) * (u ** 1.3), 11.5 - 4.5 * (u ** 1.2)


def build_km03_ravine_river(cor: CorridorFrame) -> dict[str, Any]:
    lats = (-132.0, -108.0, -84.0, -60.0, -36.0, -16.0, 16.0, 36.0, 60.0, 84.0, 108.0, 132.0)
    s_tip_p, _ = ravine_s_hw(136.0); s_tip_n, _ = ravine_s_hw(-136.0)
    pts_slat = (
        [(ravine_s_hw(lv)[0] - ravine_s_hw(lv)[1], lv) for lv in lats]
        + [(s_tip_p, 136.0)]
        + [(ravine_s_hw(lv)[0] + ravine_s_hw(lv)[1], lv) for lv in reversed(lats)]
        + [(s_tip_n, -136.0)]
    )
    return {
        "id": "suoi_deo_chuoi", "name": "Suối Khe Đèo Chuối", "water_y_m": WATER_Y_RAVINE_M,
        "tint_rgb": [0.12, 0.28, 0.22], "bank_style": "mossy_rip_rap",
        "points_xz": [[r2(px), r2(pz)] for sv, lv in pts_slat for px, pz in [cor.xz(sv, lv)]],
        "km_tag": "km03",
    }


def _cos_lat(s_a: float, s_b: float, l_a: float, l_b: float, n_pts: int) -> list[tuple[float, float]]:
    return [(s_a + (s_b - s_a) * (k / float(n_pts)), l_a + (l_b - l_a) * 0.5 * (1.0 - math.cos(math.pi * k / float(n_pts)))) for k in range(n_pts + 1)]


def build_km03_network(cor: CorridorFrame, meta: dict[str, Any]) -> dict[str, Any]:
    """Assemble Km 03 mainline, Cau Can viaduct, Escape Ramp, Summit Rest Bay, Pass Spans, Rumble Strips & Turnaround."""
    l_ft, l_c1, l_br, l_c2, l_ex = meta["seg_lens"]
    s1 = S_KM03_START_M + l_ft; s2 = s1 + l_c1; s3 = s2 + l_br; s4 = s3 + l_c2

    e_foot = _mk_edge("ml_ql20_s04_deochuoi_foot", "n_ml_20760", "n_s04_k3_pass_s", "ql20_2lane", 1, 1, W_QL20, 50, "deo_chuoi", S_KM03_START_M, meta["cps_foot"], is_mainline=True, s_end_m=r2(s1))
    e_climb1 = _mk_edge("ml_ql20_s04_deochuoi_climb1", "n_s04_k3_pass_s", "n_s04_k3_br_s", "pass_2lane", 1, 1, W_PASS_BASE, 40, "deo_chuoi", r2(s1), meta["cps_climb1"], is_mainline=True, s_end_m=r2(s2), pass_sides=1)
    e_viaduct = _mk_edge("ml_ql20_s04_cau_can_deochuoi", "n_s04_k3_br_s", "n_s04_k3_br_n", "pass_2lane", 1, 1, W_VIADUCT, 40, "cau_can_deochuoi", r2(s2), meta["cps_viaduct"], bridge=True, is_mainline=True, s_end_m=r2(s3))
    e_climb2 = _mk_edge("ml_ql20_s04_deochuoi_climb2", "n_s04_k3_br_n", "n_s04_k3_pass_e", "pass_2lane", 1, 1, W_PASS_BASE, 40, "deo_chuoi", r2(s3), meta["cps_climb2"], is_mainline=True, s_end_m=r2(s4), pass_sides=-1)
    e_exit = _mk_edge("ml_ql20_s04_deochuoi_exit", "n_s04_k3_pass_e", "n_ml_22920", "ql20_2lane", 1, 1, W_QL20, 50, "deo_chuoi", r2(s4), meta["cps_exit"], is_mainline=True, s_end_m=S_END_M)

    aprons, scenic_roads = [], []

    # 1. Drivable Escape Ramp / Brake-Check Bay (sr_deochuoi_escape_ramp, width 8.4m, ~95m, Right side of climb2)
    #    Finishes climbing cleanly to flat Y = 203.00m at s = 22,125.0m (1.5m BEFORE lot_s04_k3_escape_check starts at 22,126.5m -> 0.00m step!)
    esc_s0, esc_s1, esc_s2 = 22066.0, 22114.0, 22164.0
    esc_lat_end = 18.2
    esc_pts_slat = _cos_lat(esc_s0, esc_s1, 5.10, esc_lat_end, 6) + [(22125.0, esc_lat_end), (22138.0, esc_lat_end), (22151.0, esc_lat_end), (esc_s2, esc_lat_end)]
    y_esc_start = y_ground_full(esc_s0)
    esc_cps = [
        _cp(cor, sv, lv, y_ovr=y_esc_start + (Y_ESCAPE_PAD - y_esc_start) * smoothstep(esc_s0, 22125.0, sv))
        for sv, lv in esc_pts_slat
    ]
    e_escape = _mk_edge("sr_deochuoi_escape_ramp", "n_s04_k3_esc_in", "n_s04_k3_esc_end", "plaza_apron", 1, 0, W_ESCAPE, 25, "lanh_nan_deochuoi", esc_s0, esc_cps, outer_shoulder="gravel", sidewalk_side="none")
    att_esc = trim_branch_against_parent(e_escape, e_climb2, "start", setback_m=0.30, match_grade_dist_m=18.0, extra_mouth_setback_m=1.2)
    ap_esc = build_bell_mouth_apron("apron_s04_k3_escape_ramp", e_climb2, att_esc, radius_m=7.0, span_back_m=9.5, span_fwd_m=9.5, material="asphalt", emit_curbs=False, snap_parent_step_m=0.0)
    ap_esc["km_tag"] = "km03"; aprons.append(ap_esc)

    # Escape portal straddles sr_deochuoi_escape_ramp squarely inside flat terrace (s = 22,132 m -> 4.25m inside lot_s04_k3_escape_check!)
    esc_smps = sample_edge_3d(e_escape, step_m=1.0)
    px_t, pz_t = cor.xz(22132.0, esc_lat_end)
    p_esc_smp = min(esc_smps, key=lambda p: (p[0] - px_t) ** 2 + (p[2] - pz_t) ** 2)
    esc_portal_pos = [r2(p_esc_smp[0]), r2(p_esc_smp[1]), r2(p_esc_smp[2])]
    esc_portal_yaw = round(math.atan2(-p_esc_smp[3], -p_esc_smp[5]), 4)

    # 2. Dinh Deo Chuoi Summit Viewpoint Drive-Through Pullout Bay (sr_deochuoi_summit_rest, width 9.0m, flat Y = 240.00m)
    sum_pts = (
        _cos_lat(22607.0, 22645.0, 5.10, LAT_SUMMIT_BAY, 6)
        + [(22656.0, LAT_SUMMIT_BAY), (S_SUMMIT_REST_M, LAT_SUMMIT_BAY), (22689.0, LAT_SUMMIT_BAY), (22700.0, LAT_SUMMIT_BAY)]
        + _cos_lat(22700.0, 22738.0, LAT_SUMMIT_BAY, 5.10, 6)[1:]
    )
    e_summit = _mk_edge("sr_deochuoi_summit_rest", "n_s04_k3_sum_in", "n_s04_k3_sum_out", "plaza_apron", 1, 0, W_SUMMIT_BAY, 20, "dinh_deochuoi", 22607.0, [_cp(cor, sv, lv, Y_SUMMIT) for sv, lv in sum_pts], outer_shoulder="brick", sidewalk_side="none")
    aps_sum, _, _ = build_parallel_apron_splice("apron_s04_k3_summit_rest", e_climb2, e_summit, material="yard_concrete", setback_m=0.30, match_grade_dist_m=16.0, entry_flare_m=7.5, exit_flare_m=7.5, emit_curbs=False, extra_in_setback_m=0.8, extra_out_setback_m=0.8)
    for ap in aps_sum: ap["km_tag"] = "km03"
    aprons.extend(aps_sum)

    xc, _, zc, fx, fz, rx, rz = cor.frame_at(S_SUMMIT_REST_M)
    rest_lx, rest_lz = xc + rx * LAT_SUMMIT_BAY, zc + rz * LAT_SUMMIT_BAY
    vp_hx, vp_hz = xc + rx * LAT_SUMMIT_HERO, zc + rz * LAT_SUMMIT_HERO
    rest_yaw = round(cor.yaw_at(S_SUMMIT_REST_M), 4)
    vp_yaw = round(wrap_pi(rest_yaw - math.pi * 0.5), 4)  # local +Z points -R (toward bay), local -Z overlooks valley!
    # Verify >= 4.5 m open clearance between pullout bay right edge and viewpoint Z_max (+3.71 m)!
    c_hy, s_hy, checked_vp = math.cos(vp_yaw), math.sin(vp_yaw), 0
    for pt in sample_edge_3d(e_summit, step_m=1.0):
        dx, dz = float(pt[0]) - vp_hx, float(pt[2]) - vp_hz
        lx, lz = c_hy * dx - s_hy * dz, s_hy * dx + c_hy * dz
        if abs(lx) <= 13.0:
            checked_vp += 1
            assert lz >= 3.71 + W_SUMMIT_BAY * 0.5 + 4.5, f"Summit bay too close to viewpoint +Z face: lz={lz:.2f}m"
    assert checked_vp >= 24, f"Expected >=24 summit bay samples in front of viewpoint, got {checked_vp}"
    rest_edge_s = min(sample_edge_3d(e_summit, step_m=1.0), key=lambda p: (p[0] - rest_lx) ** 2 + (p[2] - rest_lz) ** 2)[9]

    # 3. Frontier Turnaround Loop beyond n_ml_22920 (R = 23.0 m >= 21.5 m, flat Y = 235.50 m, 0 throat lamps!)
    r_ta, s_ta_c = 23.0, 22941.0
    ta_cps = (
        [_cp(cor, sv, lv, Y_END) for sv, lv in ((22904.0, 6.5), (22912.0, 11.4), (22920.0, 16.4), (22928.0, 20.4), (22935.0, 22.5))]
        + [_cp(cor, s_ta_c + r_ta * math.cos(math.radians(d)), r_ta * math.sin(math.radians(d)), Y_END) for d in range(90, -91, -15)]
        + [_cp(cor, sv, lv, Y_END) for sv, lv in ((22935.0, -22.5), (22928.0, -20.4), (22920.0, -16.4), (22912.0, -11.4), (22904.0, -6.5))]
    )
    e_turn = _mk_edge("km03_seg04_turnaround_loop", "n_ta_s04_k3_in", "n_ta_s04_k3_out", "turnaround_loop", 1, 0, 11.5, 25, "deo_chuoi", 22904.0, ta_cps, outer_shoulder="gravel", sidewalk_side="both")
    ex_len = float(sample_edge_3d(e_exit, step_m=2.0)[-1][9])
    for w_end, suf in (("start", "in"), ("end", "out")):
        att = trim_branch_against_parent(e_turn, e_exit, w_end, setback_m=0.25, match_grade_dist_m=18.0)
        ap_t = build_bell_mouth_apron(f"apron_s04_km03_turnaround_{suf}", e_exit, att, radius_m=10.0, span_back_m=11.5, span_fwd_m=3.5, material="asphalt", emit_curbs=False, snap_parent_step_m=0.0, s_min_clamp=max(10.0, ex_len - 24.0), s_max_clamp=ex_len - 0.2)
        ap_t["km_tag"] = "km03"; aprons.append(ap_t)

    scenic_roads.append({"id": "scenic_s04_km03_ql20_damri_cont", "kind": "highway_2lane", "width_m": W_QL20, "sidewalks": False, "km_tag": "km03", "points_xyz": [[r2(cor.xz(sv, 0.0)[0]), r2(Y_END - 0.012 * (sv - 22978.0)), r2(cor.xz(sv, 0.0)[1])] for sv in (22978.0, 23050.0, 23130.0, 23210.0)]})

    edges = [e_foot, e_climb1, e_viaduct, e_climb2, e_exit, e_escape, e_summit, e_turn]
    nodes = [
        _mk_node("n_s04_k3_pass_s", e_foot["control_points"][-1], "waypoint"),
        _mk_node("n_s04_k3_br_s", e_climb1["control_points"][-1], "bridge"),
        _mk_node("n_s04_k3_br_n", e_viaduct["control_points"][-1], "bridge"),
        _mk_node("n_s04_k3_pass_e", e_climb2["control_points"][-1], "waypoint"),
        _mk_node("n_ml_22920", e_exit["control_points"][-1], "waypoint"),
    ]
    for e_b, k0, k1 in ((e_escape, "junction", "waypoint"), (e_summit, "rest", "rest"), (e_turn, "turnaround", "turnaround")):
        nodes.extend([_mk_node(e_b["from"], e_b["control_points"][0], k0), _mk_node(e_b["to"], e_b["control_points"][-1], k1)])

    end_p = sample_edge_3d(e_exit, step_m=2.0)[-1]; end_yw = round(math.atan2(-end_p[3], -end_p[5]), 4)
    connector_out = {
        "node_id": "n_ml_22920", "edge_id": "ml_ql20_s04_deochuoi_exit", "s_m": S_END_M,
        "pos": [r3(end_p[0]), r3(end_p[1]), r3(end_p[2])], "tangent": [round(end_p[3], 4), 0.0, round(end_p[5], 4)],
        "yaw_rad": end_yw, "yaw_deg": r2(math.degrees(end_yw)), "profile": "ql20_2lane", "width_m": W_QL20,
    }

    bridge_spans = [{
        "id": "bridge_cau_can_deochuoi", "name": "Cầu Cạn Đèo Chuối", "edge_id": "ml_ql20_s04_cau_can_deochuoi",
        "s_start_m": 0.0, "s_end_m": r2(l_br), "span_count": 2, "deck_width_m": W_VIADUCT, "water_y_m": WATER_Y_RAVINE_M,
        "glb_path": "", "emit_procedural_deck": False, "emit_procedural_piers": True, "emit_procedural_rails": False,
        "smooth_curved_box_girder": True, "girder_depth_m": 1.85, "emit_curved_parapets": True,
        "emit_center_divider": False, "emit_abutment_walls": True, "km_tag": "km03",
    }]
    mountain_pass_spans = [
        {"id": "pass_s04_k3_climb1", "edge_id": "ml_ql20_s04_deochuoi_climb1", "s_start_m": 0.0, "s_end_m": r2(l_c1), "uphill_side": 1, "km_tag": "km03"},
        {"id": "pass_s04_k3_climb2", "edge_id": "ml_ql20_s04_deochuoi_climb2", "s_start_m": 0.0, "s_end_m": r2(l_c2), "uphill_side": -1, "km_tag": "km03"},
    ]
    rumble_strips = [
        {"id": "rumble_k3_hairpin1",  "edge_id": "ml_ql20_s04_deochuoi_climb1", "s_m": 21145.0, "bars": 6, "spacing_m": 1.15, "bar_len_m": 0.42, "side": 0, "km_tag": "km03"},
        {"id": "rumble_k3_viaduct",   "edge_id": "ml_ql20_s04_deochuoi_climb1", "s_m": 21512.0, "bars": 5, "spacing_m": 1.15, "bar_len_m": 0.42, "side": 0, "km_tag": "km03"},
        {"id": "rumble_k3_hairpin2",  "edge_id": "ml_ql20_s04_deochuoi_climb2", "s_m": 21652.0, "bars": 6, "spacing_m": 1.15, "bar_len_m": 0.42, "side": 0, "km_tag": "km03"},
        {"id": "rumble_k3_escape",    "edge_id": "ml_ql20_s04_deochuoi_climb2", "s_m": 22042.0, "bars": 5, "spacing_m": 1.15, "bar_len_m": 0.42, "side": 0, "km_tag": "km03"},
        {"id": "rumble_k3_scurve",    "edge_id": "ml_ql20_s04_deochuoi_climb2", "s_m": 22198.0, "bars": 6, "spacing_m": 1.15, "bar_len_m": 0.42, "side": 0, "km_tag": "km03"},
        {"id": "rumble_k3_downhill",  "edge_id": "ml_ql20_s04_deochuoi_climb2", "s_m": 22755.0, "bars": 6, "spacing_m": 1.15, "bar_len_m": 0.42, "side": 0, "km_tag": "km03"},
    ]

    ta_x, ta_z = cor.xz(s_ta_c, 0.0)
    interact_zones = [
        {
            "id": "rest_deochuoi_summit", "trigger_id": "rest_deochuoi_summit", "kind": "rest", "km_tag": "km03",
            "edge_id": "sr_deochuoi_summit_rest", "pos": [r2(rest_lx), r2(Y_SUMMIT), r2(rest_lz)], "yaw_rad": rest_yaw,
            "half_extents": [4.5, 11.0], "radius_m": 12.5, "rest_hours": 6.0, "advance_hours": 6.0, "repair_bonus_ratio": 0.25,
            "s_m": S_SUMMIT_REST_M, "label_vi": "Điểm Dừng Ngắm Cảnh Đỉnh Đèo Chuối", "label_en": "Chuoi Pass Summit Viewpoint",
            "action_vi": "Nghỉ Ngơi (+6h)", "action_en": "Rest Stop (+6h)",
        },
        {
            "id": "turnaround_seg04_km03", "trigger_id": "turnaround_seg04_km03", "kind": "turnaround", "km_tag": "km03",
            "pos": [r2(ta_x), r2(Y_END), r2(ta_z)], "yaw_rad": end_yw, "radius_m": 24.0, "s_m": S_END_M,
            "label_vi": "Quay Đầu Đỉnh Đèo Chuối - Cửa Ngõ Đạ M'ri", "label_en": "Chuoi Pass Summit - Da M'ri Turnaround",
            "action_vi": "Quay Đầu", "action_en": "Turn Around",
            "hint_vi": "Cuối Sector 5 (Đỉnh Đèo Chuối Km 22.92) — Vòng quay đầu thử phanh Retarder đổ đèo về Madagui",
            "hint_en": "Sector 5 Frontier (Chuoi Pass Km 22.92) — Loop back to test Retarder downhill toward Madagui",
        },
    ]
    return {
        "nodes": nodes, "edges": edges, "connector_out": connector_out, "junction_aprons": aprons, "scenic_roads": scenic_roads,
        "bridge_spans": bridge_spans, "mountain_pass_spans": mountain_pass_spans, "rumble_strips": rumble_strips,
        "ravine_river": build_km03_ravine_river(cor), "interact_zones": interact_zones,
        "esc_portal_pos": esc_portal_pos, "esc_portal_yaw": esc_portal_yaw,
        "rest_lane_pos": [r2(rest_lx), r2(Y_SUMMIT), r2(rest_lz)], "rest_fwd": [round(fx, 4), 0.0, round(fz, 4)],
        "rest_edge_s": r2(rest_edge_s), "rest_yaw": rest_yaw,
        "vp_hero_pos": [r2(vp_hx), r2(Y_SUMMIT), r2(vp_hz)], "vp_hero_yaw": vp_yaw,
    }


def make_s04_full_dem_heightfield(cor: CorridorFrame, all_rivers: list[dict[str, Any]]) -> tuple[dict[str, float], dict[str, Any], Any]:
    """Build unified s=17,520..22,920 m DEM preserving Km 01-02 + sculpting asymmetric Km 03 mountain pass."""
    r_by_id = {str(rp["id"]): [(float(p[0]), float(p[-1])) for p in rp["points_xz"]] for rp in all_rivers}
    suoi_k2 = r_by_id["suoi_da_guoi"]; lake_k2 = r_by_id["ho_canh_quan_madaguoi"]; ravine_k3 = r_by_id["suoi_deo_chuoi"]
    _bk1 = make_natural_horizon_berm_fn(start_lat_m=115.0, peak_lat_m=235.0, min_h=10.5, max_h=22.0, seed=21)
    _bk1_r = make_natural_horizon_berm_fn(start_lat_m=185.0, peak_lat_m=295.0, min_h=10.5, max_h=22.0, seed=21)
    _bk1_t = make_natural_horizon_berm_fn(start_lat_m=228.0, peak_lat_m=335.0, min_h=10.5, max_h=22.5, seed=23)
    _bk2 = make_natural_horizon_berm_fn(start_lat_m=115.0, peak_lat_m=235.0, min_h=12.0, max_h=24.0, seed=29)
    _bk2_s = make_natural_horizon_berm_fn(start_lat_m=192.0, peak_lat_m=305.0, min_h=12.0, max_h=24.0, seed=29)
    _bk2_dt = make_natural_horizon_berm_fn(start_lat_m=282.0, peak_lat_m=375.0, min_h=12.0, max_h=24.0, seed=31)
    k2_sides = (km02_c.S_LEHONGPHONG_W, km02_c.S_TRANBINHTRONG_W, km02_c.S_PHANCHUTRINH_W, km02_c.S_NGUYENDU_W, km02_c.S_PHUNGHUNG_E, km02_c.S_TRANHUNGDAO_W)

    def _pass_berm(sv: float, lv: float, y_base: float) -> float:
        al = abs(lv)
        # 1. Ravine creek carve under Cau Can Deo Chuoi (s = 21,500..21,630 m)
        if 21475.0 <= sv <= 21655.0:
            wx, wz = cor.xz(sv, lv)
            if point_in_polygon_xz(wx, wz, ravine_k3):
                d_in = min(km02_c.dist_to_poly_xz(wx, wz, [ravine_k3[i], ravine_k3[(i + 1) % len(ravine_k3)]]) for i in range(len(ravine_k3)))
                t_in = smoothstep(0.0, 7.0, d_in)
                return ((WATER_Y_RAVINE_M - 0.45) * (1.0 - t_in) + (WATER_Y_RAVINE_M - 2.30) * t_in) - y_base
            d_sh = km02_c.dist_to_poly_xz(wx, wz, ravine_k3)
            if d_sh < 34.0:
                w_appr = (1.0 - smoothstep(12.0, 32.0, al)) if (sv <= S_VIADUCT_START + 2.5 or sv >= S_VIADUCT_END - 2.5) else 0.0
                blended = (WATER_Y_RAVINE_M + 0.35 + (y_base - (WATER_Y_RAVINE_M + 0.35)) * (smoothstep(0.0, 32.0, d_sh) ** 1.15)) * (1.0 - w_appr) + y_base * w_appr
                return blended - y_base

        # 2. Flat shelves for Foot Apron (West), Escape Ramp spur & Summit Viewpoint bay (Right side lv > 0)
        if 20760.0 <= sv <= 20842.0 and lv < 0.0 and al <= 31.0:
            return 0.0
        if 22052.0 <= sv <= 22192.0 and lv > 0.0:
            if al <= 32.0:
                return 0.0
            return 18.0 * smoothstep(32.0, 95.0, al) * smoothstep(22052.0, 22085.0, sv) * (1.0 - smoothstep(22165.0, 22192.0, sv))
        if 22585.0 <= sv <= 22755.0 and lv > 0.0:
            if al <= 33.5: return 0.0
            return -58.0 * smoothstep(33.5, 115.0, al)
        if sv >= 22875.0 and al <= 48.0:
            return 0.0  # Keep frontier turnaround flat

        # 3. Asymmetric mountain pass Taluy Duong (+26..54 m cliff ridge) vs Taluy Am (-22..-62 m valley gorge)
        w_pass = smoothstep(20770.0, 20860.0, sv) * (1.0 - 0.55 * smoothstep(22790.0, 22940.0, sv))
        # Smooth transition of uphill_side across Cau Can ravine (21520..21608)
        up_f = 1.0 - 2.0 * smoothstep(21520.0, 21608.0, sv)  # +1 before viaduct -> -1 after viaduct
        signed_up = (1.0 if lv >= 0.0 else -1.0) * up_f
        ridge_var = 0.85 + 0.15 * math.sin(sv * 0.017 + al * 0.021) + 0.10 * math.cos(sv * 0.039 - al * 0.013)
        # Keep strict 0.0 m inside |lat| <= 14.0 m on uphill & <= 11.0 m on downhill (0 bilinear DEM pokes!)
        up_h = (22.0 * smoothstep(14.0, 48.0, al) + 20.0 * smoothstep(46.0, 145.0, al)) * ridge_var
        dn_h = -(22.0 * smoothstep(11.0, 40.0, al) + 30.0 * smoothstep(38.0, 130.0, al)) * (0.90 + 0.10 * math.sin(sv * 0.013))
        if signed_up >= 0.0:
            val = up_h * signed_up
        else:
            val = dn_h * (-signed_up)
        # Extra gentle outer highland rim far across valley (> 155 m) so sky never meets flat abyss (stronger rolling hills across Hairpin 2 SE valley!)
        if signed_up < 0.0 and al > 155.0:
            rim_boost = 44.0 if (sv >= 21610.0 and lv > 0.0) else 30.0
            val += rim_boost * smoothstep(155.0, 340.0, al) * (0.90 + 0.14 * math.sin(sv * 0.011 + al * 0.015))
        return val * w_pass

    def _s04_full_berm_fn(sm: float, lm: float) -> float:
        sv, lv, al = float(sm), float(lm), abs(float(lm))
        y_base = y_ground_full(sv) - 0.14
        if sv >= 20760.0:
            return _pass_berm(sv, lv, y_base)
        if 19245.0 <= sv <= 19425.0:
            wx, wz = cor.xz(sv, lv)
            if point_in_polygon_xz(wx, wz, suoi_k2):
                d_in = min(km02_c.dist_to_poly_xz(wx, wz, [suoi_k2[i], suoi_k2[(i + 1) % len(suoi_k2)]]) for i in range(len(suoi_k2)))
                t_in = smoothstep(0.0, 8.0, d_in)
                return ((km02_c.WATER_Y_CREEK_M - 0.45) * (1.0 - t_in) + (km02_c.WATER_Y_CREEK_M - 2.10) * t_in) - y_base
            d_sh = km02_c.dist_to_poly_xz(wx, wz, suoi_k2)
            if d_sh < 26.0:
                w_appr = (1.0 - smoothstep(10.0, 24.0, al)) if (sv <= km02_c.S_BRIDGE_START + 1.0 or sv >= km02_c.S_BRIDGE_END - 1.0) else 0.0
                blended = (km02_c.WATER_Y_CREEK_M + 0.15 + (y_base - (km02_c.WATER_Y_CREEK_M + 0.15)) * (smoothstep(0.0, 24.0, d_sh) ** 1.15)) * (1.0 - w_appr) + y_base * w_appr
                return (blended - y_base) + (0.0 if (al < 115.0 or d_sh < 10.0) else float(_bk2(sv, lm)) * smoothstep(10.0, 26.0, d_sh))
        if 20432.0 <= sv <= 20655.0 and lv < -16.5:
            wx, wz = cor.xz(sv, lv)
            if point_in_polygon_xz(wx, wz, lake_k2):
                d_in = min(km02_c.dist_to_poly_xz(wx, wz, [lake_k2[i], lake_k2[(i + 1) % len(lake_k2)]]) for i in range(len(lake_k2)))
                t_in = smoothstep(0.0, 14.0, d_in)
                return ((km02_c.WATER_Y_LAKE_M - 0.45) * (1.0 - t_in) + (km02_c.WATER_Y_LAKE_M - 2.40) * t_in) - y_base
            d_sh = km02_c.dist_to_poly_xz(wx, wz, lake_k2)
            if d_sh < 22.0:
                w_keep = max(1.0 - smoothstep(17.5, 21.5, -lv), 1.0 - smoothstep(20432.0, 20450.0, sv))
                blended = (km02_c.WATER_Y_LAKE_M + 0.15 + (y_base - (km02_c.WATER_Y_LAKE_M + 0.15)) * (smoothstep(0.0, 20.0, d_sh) ** 1.1)) * (1.0 - w_keep) + y_base * w_keep
                return (blended - y_base) + (0.0 if (al < 115.0 or d_sh < 14.0) else float(_bk2(sv, lm)) * smoothstep(12.0, 22.0, d_sh))
        if al < 115.0: return 0.0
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
            d_dt = abs(sv - km02_c.S_DT721_M)
            if d_dt <= 38.0: return float(_bk2_dt(sv, lm))
            if d_dt < 74.0: t = smoothstep(38.0, 74.0, d_dt); return (1.0 - t) * float(_bk2_dt(sv, lm)) + t * float(_bk2(sv, lm))
        for ctr in k2_sides:
            d = abs(sv - ctr)
            if d <= 28.0: return float(_bk2_s(sv, lm))
            if d < 58.0: t = smoothstep(28.0, 58.0, d); return (1.0 - t) * float(_bk2_s(sv, lm)) + t * float(_bk2(sv, lm))
        if sv < 19140.0: t = smoothstep(19080.0, 19140.0, sv); return (1.0 - t) * float(_bk1(sv, lm)) + t * float(_bk2(sv, lm))
        return float(_bk2(sv, lm))

    _s_ovr = lambda sm, lm: S_END_M if (sm > S_END_M and sm <= 23010.0 and abs(lm) <= 52.0) else clamp(sm, S_SEC_START_M, S_END_M + 180.0)
    bbox_xz, dem_hf = build_dem_heightfield(cor, S_SEC_START_M, S_END_M, berm_fn=_s04_full_berm_fn, lat_margin_m=380.0, s_pad_m=180.0, nx=320, nz=320, road_drop_m=0.14, water_y_m=km02_c.WATER_Y_CREEK_M, clamp_berm_inner_lat_m=0.0, s_override_fn=_s_ovr, outer_berm_enabled=False)

    # Masked 28-pass harmonic terrain fairing on unlocked Km 03 off-road cells (|lat| >= 18 m):
    # eliminates switchback Voronoi cliff jumps between lower Hairpin 1 & upper Hairpin 2/Summit
    # while pinning Km 01-02, all road corridors, ravine creek, escape & summit shelves to 0.000 m!
    nx_i, nz_i = int(dem_hf["nx"]), int(dem_hf["nz"])
    hx0, hx1, hz0, hz1 = float(dem_hf["x_min"]), float(dem_hf["x_max"]), float(dem_hf["z_min"]), float(dem_hf["z_max"])
    grid = [[float(v) for v in row] for row in dem_hf["rows_s_to_n"]]
    unlock = [[False] * nx_i for _ in range(nz_i)]
    for iz in range(nz_i):
        wz = hz1 - (hz1 - hz0) * (iz / float(nz_i - 1))
        for ix in range(nx_i):
            wx = hx0 + (hx1 - hx0) * (ix / float(nx_i - 1))
            sm, lm = cor.to_slat(wx, wz); al = abs(lm)
            if sm < 20760.0 or al < 18.0: continue
            if (21475.0 <= sm <= 21655.0 and km02_c.dist_to_poly_xz(wx, wz, ravine_k3) < 20.0): continue
            if (22052.0 <= sm <= 22192.0 and lm > 0.0 and al <= 34.0) or (22585.0 <= sm <= 22755.0 and lm > 0.0 and al <= 38.0) or (sm >= 22875.0 and al <= 52.0): continue
            unlock[iz][ix] = True
    for _pass in range(36):
        nxt = [row[:] for row in grid]
        for iz in range(nz_i):
            u_r = unlock[iz]; g_m = grid[iz]; g_u = grid[max(0, iz - 1)]; g_d = grid[min(nz_i - 1, iz + 1)]; n_r = nxt[iz]
            for ix in range(nx_i):
                if u_r[ix]:
                    n_r[ix] = 0.50 * g_m[ix] + 0.125 * (g_u[ix] + g_d[ix] + g_m[max(0, ix - 1)] + g_m[min(nx_i - 1, ix + 1)])
        grid = nxt
    dem_hf["rows_s_to_n"] = [[r2(v) for v in row] for row in grid]
    dem_hf["elev_min_m"] = r2(min(min(r) for r in grid)); dem_hf["elev_max_m"] = r2(max(max(r) for r in grid))

    def _dem_y_smoothed(x: float, z: float) -> float:
        sm, lm = cor.to_slat(x, z)
        if sm >= 20760.0 and abs(lm) >= 18.0:
            fx = clamp((x - hx0) / max(hx1 - hx0, 1e-4), 0.0, 1.0) * (nx_i - 1)
            fz = clamp((hz1 - z) / max(hz1 - hz0, 1e-4), 0.0, 1.0) * (nz_i - 1)
            ix0, iz0 = min(nx_i - 2, int(math.floor(fx))), min(nz_i - 2, int(math.floor(fz)))
            tx, tz = fx - ix0, fz - iz0
            a = grid[iz0][ix0] * (1.0 - tx) + grid[iz0][ix0 + 1] * tx
            b = grid[iz0 + 1][ix0] * (1.0 - tx) + grid[iz0 + 1][ix0 + 1] * tx
            return a * (1.0 - tz) + b * tz
        return cor.sample_dem_y(x, z, berm_fn=_s04_full_berm_fn, road_drop_m=0.14, clamp_berm_inner_lat_m=0.0, s_override_fn=_s_ovr)

    return bbox_xz, dem_hf, _dem_y_smoothed


def build_km03_heroes_and_ravine_scene(
    cor: CorridorFrame, net: dict[str, Any], road_idx: RoadClearanceIndex, paved_lots: list[dict[str, Any]], dem_y_fn: Any, rng: random.Random,
) -> dict[str, Any]:
    """Place Stage-20 Heroes (Escape Ramp Portal & Summit Viewpoint), ravine boulders, viaduct lamps & creek reeds."""
    epx, epy, epz = net["esc_portal_pos"]; ep_yaw = net["esc_portal_yaw"]
    vpx, vpy, vpz = net["vp_hero_pos"]; vp_yaw = net["vp_hero_yaw"]

    heroes = [
        {"id": "hero_deochuoi_escape_ramp_portal_01", "asset": "hero_deochuoi_escape_ramp_portal", "asset_type": "hero_deochuoi_escape_ramp_portal", "pos": [r2(epx), r2(epy), r2(epz)], "yaw_rad": ep_yaw, "s_m": 22132.0, "lateral_m": 18.2, "belt": 1, "pad_radius_m": 0.0, "km_tag": "km03"},
        {"id": "hero_deochuoi_summit_viewpoint_01", "asset": "hero_deochuoi_summit_viewpoint", "asset_type": "hero_deochuoi_summit_viewpoint", "pos": [r2(vpx), r2(vpy), r2(vpz)], "yaw_rad": vp_yaw, "s_m": S_SUMMIT_REST_M, "lateral_m": LAT_SUMMIT_HERO, "belt": 1, "pad_radius_m": 0.0, "km_tag": "km03"},
    ]
    hero_obbs = [obb_corners_xz(epx, epz, 13.4, 2.8, ep_yaw), obb_corners_xz(vpx, vpz, 26.4, 10.6, vp_yaw)]

    water_props: list[dict[str, Any]] = []
    # Granite boulders lining Suoi Deo Chuoi ravine banks + key mountain rock toes
    boulder_specs: list[tuple[float, float, float, float]] = [
        (21165.0, 11.2, 0.65, 0.3), (21310.0, 10.6, 0.62, -0.5),
        (21720.0, -11.4, 0.68, 0.7), (22280.0, -10.8, 0.64, -0.4),
    ]
    for side_s in (-1.0, 1.0):
        for al_b, sc_b, dyw in ((20.0, 0.76, 0.4), (36.0, 0.84, -0.6), (56.0, 0.90, 0.8), (82.0, 0.92, -0.7)):
            lb = side_s * al_b; sc_c, hw_c = ravine_s_hw(lb)
            boulder_specs.append((sc_c - hw_c - 2.6, lb, sc_b, dyw))
            boulder_specs.append((sc_c + hw_c + 2.6, lb, sc_b * 0.96, -dyw))
    for sb, lb, sc_b, dyw in boulder_specs:
        bx, bz = cor.xz(sb, lb)
        if road_idx.min_clearance(bx, bz) >= 4.2:
            water_props.append({"asset": "prop_vn_granite_roadside_boulder", "asset_type": "prop_vn_granite_roadside_boulder", "pos": [r2(bx), r2(float(dem_y_fn(bx, bz)) - 0.38), r2(bz)], "yaw_rad": round(wrap_pi(cor.yaw_at(sb) + dyw), 4), "scale": [r2(sc_b), r2(sc_b), r2(sc_b)], "s_m": r2(sb), "lateral_m": r2(lb), "belt": 1 if abs(lb) <= 42.0 else 2, "no_ground_snap": True, "km_tag": "km03"})

    br_yaw = round(cor.yaw_at(0.5 * (S_VIADUCT_START + S_VIADUCT_END)), 4)
    for sv_l in (21552.0, 21576.0):
        y_l = y_ground_full(sv_l) + 0.42
        for side, dyw in ((1.0, 0.0), (-1.0, math.pi)):
            lx, lz = cor.xz(sv_l, side * (W_VIADUCT * 0.5 + 0.22))
            water_props.append({"asset": "prop_vn_bridge_lamp_single", "asset_type": "prop_vn_bridge_lamp_single", "pos": [r2(lx), r2(y_l), r2(lz)], "yaw_rad": round(wrap_pi(br_yaw + dyw), 4), "s_m": sv_l, "lateral_m": r2(side * (W_VIADUCT * 0.5 + 0.22)), "km_tag": "km03"})

    reeds_ravine = scatter_riverbank_reeds(cor, road_idx, [net["ravine_river"]], rng, paved_lots=paved_lots, default_water_y=WATER_Y_RAVINE_M, max_road_dist_m=132.0, reed_step_m=7.0, hyacinth_step_m=14.0, min_road_gap=5.0, min_sw_gap=2.8, max_reeds=18, max_hyacinth=0)
    for r in reeds_ravine: r["km_tag"] = "km03"
    assert len(reeds_ravine) >= 6, f"Need >=6 reeds in Suoi Deo Chuoi ravine, got {len(reeds_ravine)}"
    return {"heroes": heroes, "hero_obbs": hero_obbs, "water_props": water_props, "reeds": reeds_ravine}
