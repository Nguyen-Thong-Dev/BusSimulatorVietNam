#!/usr/bin/env python3
"""2-Level Nut Giao Nga Tu Dau Giay, BOT Trang Bom & QL.20 Rest Stop Network Builder (Km 05)."""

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

import build_seg02b_km04_interchange as km04_ic
from corridor_kit.clearance import RoadClearanceIndex, obb_corners_xz, obb_overlap_sat
from corridor_kit.geometry import CorridorFrame, VerticalProfile, clamp, r2, r3, smoothstep, wrap_pi
from v024_seg01_seamless.junction_builder import (
    build_bell_mouth_apron, build_parallel_apron_splice, sample_edge_3d, trim_branch_against_parent,
)

SECTOR_ID = "seg_02b_tamhiep_daugiay"
S_SEC_START_M, S_KM05_START_M, S_END_M = 8000.0, 11250.0, 13000.0
KM05_LEN_M, TOTAL_SEC_LEN_M = 1750.0, 5000.0
CONNECTOR_KM04_OUT: dict[str, Any] = {
    "node_id": "n_ml_11250", "edge_id": "ml_ql1a_km04_north", "s_m": 11250.0,
    "pos": [6801.660, 27.000, -8142.425], "tangent": [0.7636, 0.0, -0.6456],
    "yaw_rad": -0.8689, "yaw_deg": -49.78, "profile": "express_6lane", "width_m": 22.6,
}

S_BOT_M, S_GANTRY_DG_M, S_REST_DG_M = 11810.0, 12180.0, 12820.0
MAIN_W, BOT_PLAZA_W, RING_W, FLYOVER_W = 22.6, 24.6, 12.5, 11.5
BOT_Y, DG_GROUND_Y, DG_FLYOVER_Y, REST_Y, END_Y = 31.00, 36.00, 42.30, 38.00, 39.00
R_DG_RING, REST_LANE_LAT = 26.0, 27.0

PHI_IN = math.atan2(-0.6456, 0.7636)
PHI_QL1 = math.atan2(-0.2425356, 0.9701425)
E_UX, E_UZ = math.cos(PHI_QL1), math.sin(PHI_QL1)      # QL.1A East-Northeast (+X, -Z)
N_UX, N_UZ = E_UZ, -E_UX                               # QL.20 North-Northwest (-0.2425, -0.9701) = Driver's LEFT
BOT_YAW = round(math.atan2(-E_UX, -E_UZ), 4)           # -1.3258 rad -> local +Z faces incoming NB traffic

GROUND_PROFILE_KM05 = VerticalProfile.from_knots([
    (11250.0, 27.00), (11450.0, 29.00), (11650.0, 30.80), (11720.0, BOT_Y), (11900.0, BOT_Y),
    (12020.0, 32.60), (12180.0, 34.60), (12280.0, DG_GROUND_Y), (12600.0, DG_GROUND_Y),
    (12760.0, REST_Y), (12885.0, REST_Y), (13000.0, END_Y), (13300.0, 40.50),
])


def y_ground_unified(s_m: float) -> float:
    return km04_ic.y_ground_unified(s_m) if s_m <= S_KM05_START_M else GROUND_PROFILE_KM05.y_at(s_m)


def _trapezoidal_ease(s_m: float, s0: float, s1: float, y0: float, y1: float, trans_m: float = 24.0) -> float:
    span, tr = max(s1 - s0, 1.0), min(trans_m, max(s1 - s0, 1.0) * 0.45)
    u, slope = clamp(s_m - s0, 0.0, span), (y1 - y0) / (span - tr)
    if u < tr:
        return y0 + 0.5 * (slope / tr) * u * u
    if u > span - tr:
        v = span - u
        return y1 - 0.5 * (slope / tr) * v * v
    return y0 + slope * (u - 0.5 * tr)


def y_dg_flyover(de_m: float) -> float:
    if de_m <= -185.0 or de_m >= 185.0:
        return DG_GROUND_Y
    if de_m < -55.0:
        return _trapezoidal_ease(de_m, -185.0, -55.0, DG_GROUND_Y, DG_FLYOVER_Y, 26.0)
    return DG_FLYOVER_Y if de_m <= 55.0 else _trapezoidal_ease(de_m, 55.0, 185.0, DG_FLYOVER_Y, DG_GROUND_Y, 26.0)


def bot_width_at(s_m: float) -> float:
    if s_m <= 11675.0 or s_m >= 11945.0:
        return MAIN_W
    if s_m < 11725.0:
        return MAIN_W + (BOT_PLAZA_W - MAIN_W) * smoothstep(11675.0, 11725.0, s_m)
    return BOT_PLAZA_W if s_m <= 11895.0 else BOT_PLAZA_W + (MAIN_W - BOT_PLAZA_W) * smoothstep(11895.0, 11945.0, s_m)


def _integrate_ql1_approach(s_target: float, ds: float = 0.5) -> list[tuple[float, float, float]]:
    x, z, s = float(CONNECTOR_KM04_OUT["pos"][0]), float(CONNECTOR_KM04_OUT["pos"][2]), S_KM05_START_M
    out = [(s, x, z)]
    for _ in range(int(round((s_target - S_KM05_START_M) / ds))):
        sm = s + 0.5 * ds
        phi = PHI_IN if sm <= 11310.0 else (PHI_QL1 if sm >= 11610.0 else PHI_IN + (PHI_QL1 - PHI_IN) * smoothstep(11310.0, 11610.0, sm))
        x += math.cos(phi) * ds; z += math.sin(phi) * ds; s += ds
        out.append((s, x, z))
    return out


def _sample_lut_xy(lut: list[tuple[float, float, float]], s_q: float) -> tuple[float, float]:
    fi = clamp((s_q - lut[0][0]) / (lut[1][0] - lut[0][0]), 0.0, float(len(lut) - 1))
    i0, i1 = int(math.floor(fi)), min(int(math.floor(fi)) + 1, len(lut) - 1)
    t = fi - i0
    return lut[i0][1] * (1.0 - t) + lut[i1][1] * t, lut[i0][2] * (1.0 - t) + lut[i1][2] * t


def _mk_node(nid: str, pt: list[float], kind: str) -> dict[str, Any]:
    return {"id": nid, "pos": [r3(pt[0]), r3(pt[1]), r3(pt[2])], "kind": kind, "sector_id": SECTOR_ID, "km_tag": "km05"}


def _mk_edge(eid: str, n0: str, n1: str, profile: str, lf: int, lr: int, w: float, spd: int, zone: str, s0: float, cps: list[list[float]], **extra: Any) -> dict[str, Any]:
    return {"id": eid, "from": n0, "to": n1, "profile": profile, "lanes_fwd": lf, "lanes_rev": lr,
            "width_m": w, "speed_limit_kmh": spd, "bridge": False, "is_mainline": False,
            "zone_id": zone, "s_start_m": s0, "control_points": cps, "km_tag": "km05", **extra}


def _cp5(cor: CorridorFrame, s_m: float, lat_m: float = 0.0, y_ovr: float | None = None, w_ovr: float | None = None) -> list[float]:
    x, ys, z, _, _, rx, rz = cor.frame_at(s_m)
    base = [r3(x + rx * lat_m), r3(ys if y_ovr is None else float(y_ovr)), r3(z + rz * lat_m), 0.0]
    return base + [r2(w_ovr)] if w_ovr is not None else base


def build_km05_mainline_and_corridor(prefix_s2b: dict[str, Any], geo_km05: dict[str, Any]) -> tuple[CorridorFrame, dict[str, Any]]:
    """Build exact 1,750.0 m Km 05 mainline (Trang Bom -> BOT -> Vong Xoay Dau Giay -> QL.20 North)."""
    GROUND_PROFILE_KM05.verify_join_dy(S_KM05_START_M, CONNECTOR_KM04_OUT["pos"][1], tol=0.001)
    lut = _integrate_ql1_approach(12195.0, ds=0.5)
    gx_12180, gz_12180 = _sample_lut_xy(lut, S_GANTRY_DG_M)
    dg_cx, dg_cz = gx_12180 + E_UX * 300.0, gz_12180 + E_UZ * 300.0

    def dg_pt(de: float, dn: float, y_v: float, w_v: float | None = None) -> list[float]:
        base = [r3(dg_cx + de * E_UX + dn * N_UX), r3(y_v), r3(dg_cz + de * E_UZ + dn * N_UZ), 0.0]
        return base + [r2(w_v)] if w_v is not None else base

    s_bot_vals = sorted({
        *[float(s) for s in range(11250, 11675, 25)], 11675.0, 11700.0, 11725.0, 11755.0, 11785.0, 11810.0,
        11835.0, 11865.0, 11895.0, 11920.0, 11945.0, *[float(s) for s in range(11970, 12190, 25)], 12180.0, 12190.0,
    })
    ml_bot_cps = [[r3(px), r3(y_ground_unified(sv)), r3(pz), 0.0, r2(bot_width_at(sv))] for sv in s_bot_vals for px, pz in [_sample_lut_xy(lut, sv)]]
    ml_bot_cps[0] = [CONNECTOR_KM04_OUT["pos"][0], CONNECTOR_KM04_OUT["pos"][1], CONNECTOR_KM04_OUT["pos"][2], 0.0, MAIN_W]
    ml_bot_cps[-1] = dg_pt(-290.0, 0.0, y_ground_unified(12190.0), MAIN_W)

    w_de_vals = [-290.0, -270.0, -248.0, -225.0, -205.0, -185.0, -162.0, -138.0, -112.0, -85.0, -58.0, -35.0, -16.0, 0.0]
    ml_w_cps = [
        dg_pt(de, (-16.5 * smoothstep(-290.0, -185.0, de)) if de <= -185.0 else ((-16.5 - 9.5 * smoothstep(-185.0, -58.0, de)) if de <= -58.0 else -R_DG_RING),
              y_ground_unified(12190.0 + (de + 290.0)), (MAIN_W + (RING_W - MAIN_W) * smoothstep(-290.0, -185.0, de)) if de <= -185.0 else RING_W)
        for de in w_de_vals
    ]
    ml_w_cps[0] = list(ml_bot_cps[-1]); ml_w_cps[-1] = dg_pt(0.0, -R_DG_RING, DG_GROUND_Y, RING_W)

    ml_ring_cps = [dg_pt(R_DG_RING * math.cos(math.radians(a)), R_DG_RING * math.sin(math.radians(a)), DG_GROUND_Y, RING_W) for a in range(-90, 1, 5)]
    ml_ring_cps[0] = list(ml_w_cps[-1]); ml_ring_cps[-1] = dg_pt(R_DG_RING, 0.0, DG_GROUND_Y, RING_W)

    # Constant 12.5m exit stub (d_n = 0..55m) for 0-mismatch bell-mouth join with sr_daugiay_ring_nw!
    ml_exit_cps = [dg_pt(R_DG_RING, dn, DG_GROUND_Y, RING_W) for dn in (0.0, 14.0, 28.0, 42.0, 55.0)]
    ml_exit_cps[0] = list(ml_ring_cps[-1])

    _elen = lambda cps, w: float(sample_edge_3d({"id": "t", "width_m": w, "control_points": cps}, step_m=2.0)[-1][9])
    len_a, len_b, len_c, len_ex = _elen(ml_bot_cps, MAIN_W), _elen(ml_w_cps, RING_W), _elen(ml_ring_cps, RING_W), _elen(ml_exit_cps, RING_W)
    rem_ql20 = KM05_LEN_M - (len_a + len_b + len_c + len_ex)
    s_ex_end = S_KM05_START_M + len_a + len_b + len_c + len_ex

    def _build_ql20_cps(dn_end: float) -> list[list[float]]:
        dn_vals = [55.0, 72.0, 92.0, 114.0, 136.0, 158.0, 178.0]
        cur = 200.0
        while cur < dn_end - 18.0:
            dn_vals.append(cur); cur += 25.0
        dn_vals.append(dn_end)
        cps = [
            dg_pt(0.0 if dn >= 175.0 else R_DG_RING * (1.0 - smoothstep(55.0, 175.0, dn)), dn,
                  y_ground_unified(s_ex_end + (dn - 55.0) + 3.0 * clamp((dn - 55.0) / 120.0, 0.0, 1.0)),
                  MAIN_W if dn >= 155.0 else RING_W + (MAIN_W - RING_W) * smoothstep(55.0, 155.0, dn))
            for dn in dn_vals
        ]
        cps[0] = list(ml_exit_cps[-1]); cps[-1][1] = r3(END_Y)
        return cps

    dn_end = 55.0 + rem_ql20 - 3.0
    for _ in range(3):
        ml_ql20_cps = _build_ql20_cps(dn_end)
        dn_end += rem_ql20 - _elen(ml_ql20_cps, MAIN_W)
    ml_ql20_cps = _build_ql20_cps(dn_end)
    len_d = _elen(ml_ql20_cps, MAIN_W)

    by_id = {str(e["id"]): e for e in (prefix_s2b.get("road_graph", {}).get("edges") or []) if isinstance(e, dict)}
    prefix_groups = [
        [[float(p[0]), float(p[1]), float(p[2]), 0.0] for p in by_id[eid]["control_points"]]
        for eid in ("ml_ql1a_km03", "ml_cau_suoi_linh", "ml_ql1a_km03_north",
                    "ml_ql1a_km04_south", "ml_ql1a_km04_amata_flyover", "ml_ql1a_km04_north") if eid in by_id
    ]
    cor = CorridorFrame.from_control_points(
        S_SEC_START_M, prefix_groups + [ml_bot_cps, ml_w_cps, ml_ring_cps, ml_exit_cps, ml_ql20_cps],
        y_ground_unified, width_m=MAIN_W, step_m=2.0,
    )
    gx0, gz0 = 35631.0, -7009.0
    cor.configure_geo_mapper(lambda gx, gz: (dg_cx + (gx - gx0) * E_UX + (gz0 - gz) * N_UX, dg_cz + (gx - gx0) * E_UZ + (gz0 - gz) * N_UZ), d_yaw=PHI_QL1)
    return cor, {
        "dg_center": (dg_cx, DG_GROUND_Y, dg_cz), "dg_pt": dg_pt, "dn_end": dn_end,
        "ml_bot_cps": ml_bot_cps, "ml_w_cps": ml_w_cps, "ml_ring_cps": ml_ring_cps,
        "ml_exit_cps": ml_exit_cps, "ml_ql20_cps": ml_ql20_cps, "seg_lens": (len_a, len_b, len_c, len_ex, len_d),
    }


def build_km05_interchange_and_network(cor: CorridorFrame, meta: dict[str, Any]) -> dict[str, Any]:
    """Assemble all 13 Km 05 drivable edges, 5-span flyover, zero-overlap aprons, BOT & Rest triggers."""
    dg_cx, dg_y, dg_cz = meta["dg_center"]
    dg_pt = meta["dg_pt"]
    len_a, len_b, len_c, len_ex, len_d = meta["seg_lens"]
    s_b, s_c = S_KM05_START_M + len_a, S_KM05_START_M + len_a + len_b
    s_ex, s_d = s_c + len_c, s_c + len_c + len_ex

    e_ml_bot = _mk_edge("ml_ql1a_km05_bot", "n_ml_11250", "n_dg_w_fork", "express_6lane", 3, 3, MAIN_W, 60, "bot_trang_bom", S_KM05_START_M, meta["ml_bot_cps"], outer_jersey=False, median_mesh_fence=True, is_mainline=True, s_end_m=r2(s_b))
    e_ml_w = _mk_edge("ml_daugiay_w_approach", "n_dg_w_fork", "n_dg_ring_s", "frontage_2lane", 2, 1, RING_W, 40, "nga_tu_dau_giay", r2(s_b), meta["ml_w_cps"], outer_shoulder="brick", sidewalk_side="both", is_mainline=True, s_end_m=r2(s_c))
    e_ml_ring = _mk_edge("ml_daugiay_ring_main", "n_dg_ring_s", "n_dg_ring_e", "turnaround_loop", 2, 0, RING_W, 30, "nga_tu_dau_giay", r2(s_c), meta["ml_ring_cps"], outer_shoulder="brick", sidewalk_side="both", is_mainline=True, s_end_m=r2(s_ex))
    e_ml_exit = _mk_edge("ml_daugiay_ql20_exit", "n_dg_ring_e", "n_dg_ql20_join", "frontage_2lane", 2, 1, RING_W, 40, "nga_tu_dau_giay", r2(s_ex), meta["ml_exit_cps"], outer_shoulder="brick", sidewalk_side="both", is_mainline=True, s_end_m=r2(s_d))
    e_ml_ql20 = _mk_edge("ml_ql20_km05_north", "n_dg_ql20_join", "n_ml_13000", "express_6lane", 3, 3, MAIN_W, 60, "ql20_dau_giay", r2(s_d), meta["ml_ql20_cps"], outer_jersey=False, median_mesh_fence=True, is_mainline=True, s_end_m=S_END_M)

    e_ring_nw = _mk_edge("sr_daugiay_ring_nw", "n_dg_ring_ne", "n_dg_ring_sw", "turnaround_loop", 2, 0, RING_W, 30, "nga_tu_dau_giay", r2(s_c), [dg_pt(R_DG_RING * math.cos(math.radians(a)), R_DG_RING * math.sin(math.radians(a)), DG_GROUND_Y) for a in range(15, 256, 15)], outer_shoulder="brick", sidewalk_side="both")

    w_ramp_cps = [dg_pt(de, dn, y_ground_unified(12480.0 + de) if de < -202.0 else DG_GROUND_Y) for de, dn in ((-262.0, -3.5), (-242.0, -1.6), (-222.0, -0.4), (-202.0, 0.0), (-185.0, 0.0))]
    e_fly_w = _mk_edge("sr_daugiay_flyover_w_ramp", "n_dg_fly_w_in", "n_dg_br_w", "urban_4lane", 1, 1, FLYOVER_W, 60, "nga_tu_dau_giay", r2(s_b + 28.0), w_ramp_cps, outer_shoulder="brick", sidewalk_side="none")
    br_cps = [dg_pt(de, 0.0, y_dg_flyover(de), FLYOVER_W) for de in (-185.0, -162.0, -138.0, -111.0, -82.0, -55.0, -28.0, 0.0, 28.0, 55.0, 82.0, 111.0, 138.0, 162.0, 185.0)]
    br_cps[0] = list(w_ramp_cps[-1]) + [FLYOVER_W]
    e_bridge = _mk_edge("br_daugiay_ql1a_flyover", "n_dg_br_w", "n_dg_br_e", "bridge_4lane", 1, 1, FLYOVER_W, 60, "nga_tu_dau_giay", r2(s_b + 105.0), br_cps, bridge=True, outer_jersey=False, median_mesh_fence=False)

    ql1e_cps = [dg_pt(de, 0.0, DG_GROUND_Y, FLYOVER_W + (16.0 - FLYOVER_W) * smoothstep(185.0, 215.0, de)) for de in (185.0, 198.0, 215.0, 235.0, 260.0, 286.0, 314.0, 345.0)]
    ql1e_cps[0] = list(br_cps[-1])
    e_ql1_east = _mk_edge("sr_daugiay_ql1a_east", "n_dg_br_e", "n_dg_ql1e_end", "side_road", 2, 2, 16.0, 40, "nga_tu_dau_giay", r2(s_c), ql1e_cps, outer_shoulder="brick", sidewalk_side="both")
    slip_e_cps = [dg_pt(de, dn, DG_GROUND_Y) for de, dn in ((20.0, -16.5), (42.0, -16.5), (72.0, -16.5), (112.0, -16.5), (156.0, -16.5), (198.0, -16.2), (232.0, -13.5), (264.0, -7.8), (294.0, -1.0))]
    e_slip_e = _mk_edge("sr_daugiay_slip_e", "n_dg_slipe_in", "n_dg_slipe_out", "frontage_2lane", 2, 0, 7.4, 40, "nga_tu_dau_giay", r2(s_c), slip_e_cps, outer_shoulder="brick", sidewalk_side="right")
    e_dt769 = _mk_edge("sr_daugiay_dt769_south", "n_dg_dt769_jct", "n_dg_dt769_end", "side_road", 2, 2, 14.0, 40, "nga_tu_dau_giay", r2(s_c), [dg_pt(-14.0, dn, DG_GROUND_Y) for dn in (-26.0, -38.0, -56.0, -82.0, -112.0, -144.0, -176.0)], outer_shoulder="brick", sidewalk_side="both")

    rest_cps = [_cp5(cor, sv, lv, REST_Y if 12780.0 <= sv <= 12860.0 else y_ground_unified(sv)) for sv, lv in (
        (12740.0, 11.0), (12758.0, 16.0), (12776.0, 22.0), (12794.0, 26.2), (12808.0, REST_LANE_LAT),
        (12820.0, REST_LANE_LAT), (12832.0, REST_LANE_LAT), (12846.0, 26.2), (12864.0, 22.0), (12882.0, 16.0), (12900.0, 11.0),
    )]
    e_rest = _mk_edge("sr_daugiay_rest_apron", "n_dg_rest_in", "n_dg_rest_out", "plaza_apron", 1, 0, 8.4, 20, "tram_dung_dau_giay", 12740.0, rest_cps, outer_shoulder="brick", sidewalk_side="none")

    r_ta, s_ta_c = 24.5, 13022.0
    ta_cps = (
        [_cp5(cor, sv, lv, y_ground_unified(sv) if sv < S_END_M else END_Y) for sv, lv in ((12985.0, 11.0), (12993.0, 15.5), (13001.0, 20.0), (13008.5, 22.8), (13015.5, 24.2))]
        + [_cp5(cor, s_ta_c + r_ta * math.cos(math.radians(d)), r_ta * math.sin(math.radians(d)), END_Y) for d in range(90, -91, -15)]
        + [_cp5(cor, sv, lv, y_ground_unified(sv) if sv < S_END_M else END_Y) for sv, lv in ((13015.5, -24.2), (13008.5, -22.8), (13001.0, -20.0), (12993.0, -15.5), (12985.0, -11.0))]
    )
    e_turnaround = _mk_edge("km05_seg02b_turnaround_loop", "n_ta_km05_in", "n_ta_km05_out", "turnaround_loop", 1, 0, 13.0, 25, "ql20_dau_giay", 12985.0, ta_cps, outer_shoulder="gravel", sidewalk_side="both")

    aprons: list[dict[str, Any]] = []
    for br_e, par_e, w_end, ap_id, rad, sb, sf, ex_m in (
        (e_ring_nw, e_ml_exit, "start", "apron_dg_ring_ne", 6.0, 8.0, 8.0, 1.4),
        (e_ring_nw, e_ml_w, "end", "apron_dg_ring_sw", 6.0, 8.0, 8.0, 1.4),
        (e_fly_w, e_ml_w, "start", "apron_dg_fly_w_fork", 7.0, 10.0, 7.0, 1.8),
        (e_slip_e, e_ml_ring, "start", "apron_dg_slipe_ring", 5.5, 7.0, 6.0, 1.4),
        (e_slip_e, e_ql1_east, "end", "apron_dg_slipe_ql1e", 7.0, 8.0, 7.0, 1.4),
        (e_dt769, e_ml_w, "start", "apron_dg_dt769_jct", 6.5, 7.5, 7.5, 1.2),
    ):
        att = trim_branch_against_parent(br_e, par_e, w_end, setback_m=0.35, match_grade_dist_m=18.0, extra_mouth_setback_m=ex_m)
        if br_e is e_ring_nw and w_end == "end":
            p0, p1 = e_ring_nw["control_points"][0], e_ring_nw["control_points"][-1]
            a0 = math.atan2((p0[0] - dg_cx) * N_UX + (p0[2] - dg_cz) * N_UZ, (p0[0] - dg_cx) * E_UX + (p0[2] - dg_cz) * E_UZ)
            a1 = math.atan2((p1[0] - dg_cx) * N_UX + (p1[2] - dg_cz) * N_UZ, (p1[0] - dg_cx) * E_UX + (p1[2] - dg_cz) * E_UZ)
            if a1 < a0:
                a1 += 2.0 * math.pi
            n_arc = max(12, int(round((a1 - a0) / math.radians(10.0))))
            e_ring_nw["control_points"] = [p0] + [dg_pt(R_DG_RING * math.cos(a0 + (a1 - a0) * k / n_arc), R_DG_RING * math.sin(a0 + (a1 - a0) * k / n_arc), DG_GROUND_Y) for k in range(1, n_arc)] + [p1]
        aprons.append(build_bell_mouth_apron(ap_id, par_e, att, radius_m=rad, span_back_m=sb, span_fwd_m=sf, material="asphalt", emit_curbs=False, snap_parent_step_m=0.0))
    rest_aprons, _, _ = build_parallel_apron_splice("apron_km05_dg_rest", e_ml_ql20, e_rest, material="yard_concrete", setback_m=0.30, match_grade_dist_m=18.0, entry_flare_m=7.5, exit_flare_m=7.5, emit_curbs=False, extra_in_setback_m=0.8, extra_out_setback_m=0.8)
    aprons.extend(rest_aprons)
    ql20_len = float(sample_edge_3d(e_ml_ql20, step_m=2.0)[-1][9])
    for w_end, suf in (("start", "in"), ("end", "out")):
        att = trim_branch_against_parent(e_turnaround, e_ml_ql20, w_end, setback_m=0.25, match_grade_dist_m=22.0)
        aprons.append(build_bell_mouth_apron(f"apron_km05_turnaround_{suf}", e_ml_ql20, att, radius_m=12.0, span_back_m=14.0, span_fwd_m=4.0, material="asphalt", emit_curbs=False, snap_parent_step_m=0.0, s_min_clamp=max(10.0, ql20_len - 26.0), s_max_clamp=ql20_len - 0.2))
    for ap in aprons:
        ap["km_tag"] = "km05"

    edges = [e_ml_bot, e_ml_w, e_ml_ring, e_ml_exit, e_ml_ql20, e_ring_nw, e_fly_w, e_bridge, e_ql1_east, e_slip_e, e_dt769, e_rest, e_turnaround]
    nodes = [
        _mk_node("n_dg_w_fork", e_ml_bot["control_points"][-1], "junction"), _mk_node("n_dg_ring_s", e_ml_w["control_points"][-1], "junction"),
        _mk_node("n_dg_ring_e", e_ml_ring["control_points"][-1], "junction"), _mk_node("n_dg_ql20_join", e_ml_exit["control_points"][-1], "junction"),
        _mk_node("n_ml_13000", e_ml_ql20["control_points"][-1], "waypoint"),
    ]
    for e_b, k0, k1 in ((e_ring_nw, "junction", "junction"), (e_fly_w, "junction", "waypoint"), (e_bridge, "waypoint", "waypoint"), (e_ql1_east, "waypoint", "waypoint"), (e_slip_e, "junction", "junction"), (e_dt769, "junction", "waypoint"), (e_rest, "rest", "rest"), (e_turnaround, "turnaround", "turnaround")):
        nodes.extend([_mk_node(e_b["from"], e_b["control_points"][0], k0), _mk_node(e_b["to"], e_b["control_points"][-1], k1)])

    end_pts = sample_edge_3d(e_ml_ql20, step_m=2.0)[-1]
    end_yw = round(math.atan2(-end_pts[3], -end_pts[5]), 4)
    connector_out = {
        "node_id": "n_ml_13000", "edge_id": "ml_ql20_km05_north", "s_m": S_END_M,
        "pos": [r3(end_pts[0]), r3(end_pts[1]), r3(end_pts[2])], "tangent": [round(end_pts[3], 4), 0.0, round(end_pts[5], 4)],
        "yaw_rad": end_yw, "yaw_deg": r2(math.degrees(end_yw)), "profile": "express_6lane", "width_m": MAIN_W,
    }
    bridge_spans = [{
        "id": "bridge_cau_vuot_dau_giay", "name": "Cầu Vượt Ngã Tư Dầu Giây", "edge_id": "br_daugiay_ql1a_flyover",
        "s_start_m": 0.0, "s_end_m": 370.0, "span_count": 5, "deck_width_m": FLYOVER_W, "water_y_m": 35.8, "glb_path": "",
        "emit_procedural_deck": True, "emit_procedural_piers": True, "emit_procedural_rails": True, "smooth_curved_box_girder": True,
        "girder_depth_m": 1.00, "emit_curved_parapets": True, "emit_center_divider": False, "emit_abutment_walls": False, "km_tag": "km05",
    }]

    ql1e_end, dt_end = e_ql1_east["control_points"][-1], e_dt769["control_points"][-1]
    scenic_roads = [
        {"id": "scenic_km05_ql1a_east_ext", "kind": "arterial_4lane", "width_m": 16.0, "sidewalks": True, "km_tag": "km05", "points_xyz": [[r2(ql1e_end[0] + E_UX * d), r2(DG_GROUND_Y), r2(ql1e_end[2] + E_UZ * d)] for d in (0.5, 48.0, 105.0, 165.0)]},
        {"id": "scenic_km05_dt769_south_ext", "kind": "arterial_4lane", "width_m": 14.0, "sidewalks": True, "km_tag": "km05", "points_xyz": [[r2(dt_end[0] - N_UX * d), r2(DG_GROUND_Y), r2(dt_end[2] - N_UZ * d)] for d in (0.5, 48.0, 105.0, 165.0)]},
        {"id": "scenic_km05_ql20_langa_cont", "kind": "arterial_4lane", "width_m": 22.0, "sidewalks": False, "km_tag": "km05", "points_xyz": [[r2(cor.xz(sv, 0.0)[0]), r2(y_ground_unified(sv)), r2(cor.xz(sv, 0.0)[1])] for sv in (13058.0, 13130.0, 13215.0, 13290.0)]},
    ]
    median_breaks = [{"s_start_m": a, "s_end_m": b, "km_tag": "km05"} for a, b in ((11720.0, 11900.0), (12180.0, 12720.0), (12740.0, 12905.0), (12970.0, 13030.0))]
    crosswalks = [{"s_m": sv, "width_m": MAIN_W, "length_m": 3.4, "skip_median": True, "km_tag": "km05"} for sv in (11710.0, 12728.0)]

    bx, _, bz, bfx, bfz, brx, brz = cor.frame_at(S_BOT_M)
    rx_p, rz_p = cor.xz(S_REST_DG_M, REST_LANE_LAT)
    r_yaw = round(cor.yaw_at(S_REST_DG_M), 4)
    ta_x, ta_z = cor.xz(s_ta_c, 0.0)
    interact_zones = [
        {"id": f"bot_trang_bom_etc_{idx}", "trigger_id": f"bot_trang_bom_etc_{idx}", "station_id": "bot_trang_bom_ql1a", "kind": "bot", "km_tag": "km05",
         "pos": [r3(bx + brx * lat_l + bfx * 4.20), r3(BOT_Y), r3(bz + brz * lat_l + bfz * 4.20)], "yaw_rad": BOT_YAW,
         "lane_width_m": 4.0, "half_extents": [2.05, 16.0], "fee_vnd": 45000, "s_m": S_BOT_M + 4.20,
         "label_vi": f"Trạm Thu Phí QL.1A - Trảng Bom (ETC {idx})", "label_en": f"QL.1A Trang Bom BOT Toll (ETC {idx})",
         "action_vi": "Thu Phí ETC", "action_en": "ETC Toll Pass"}
        for idx, lat_l in ((1, 2.85), (2, 8.55))
    ] + [
        {"id": "rest_dau_giay", "trigger_id": "rest_dau_giay", "kind": "rest", "km_tag": "km05",
         "pos": [r2(rx_p), r2(REST_Y), r2(rz_p)], "yaw_rad": r_yaw, "half_extents": [4.5, 10.0], "rest_hours": 6.0, "advance_hours": 6.0,
         "repair_bonus_ratio": 0.25, "s_m": S_REST_DG_M, "label_vi": "Trạm Dừng Nghỉ Dầu Giây", "label_en": "Dau Giay Coach Rest Stop",
         "action_vi": "Nghỉ Ngơi (+6h)", "action_en": "Rest Stop (+6h)"},
        {"id": "turnaround_seg02b_km05", "trigger_id": "turnaround_seg02b_km05", "kind": "turnaround", "km_tag": "km05",
         "pos": [r2(ta_x), r2(END_Y), r2(ta_z)], "yaw_rad": end_yw, "radius_m": 26.0, "s_m": S_END_M,
         "label_vi": "Quay Đầu Cửa Ngõ QL.20 Dầu Giây", "label_en": "QL.20 Dau Giay Gateway Turnaround", "action_vi": "Quay Đầu", "action_en": "Turn Around",
         "hint_vi": "Cuối tuyến hiện tại (Cửa Ngõ QL.20 Dầu Giây) — Vòng quay đầu trở lại Ngã Tư Dầu Giây",
         "hint_en": "Current route frontier (QL.20 Dau Giay Gateway) — Loop back toward Dau Giay Interchange"},
    ]
    return {
        "nodes": nodes, "edges": edges, "connector_out": connector_out, "bridge_spans": bridge_spans, "retaining_walls": [],
        "junction_aprons": aprons, "scenic_roads": scenic_roads, "crosswalks": crosswalks, "median_breaks": median_breaks,
        "interact_zones": interact_zones, "dg_center": (dg_cx, dg_y, dg_cz), "dg_pt": dg_pt,
        "rest_pos": [r2(rx_p), r2(REST_Y), r2(rz_p)], "rest_yaw": r_yaw, "bot_pos": [r2(bx), r2(BOT_Y), r2(bz)],
        "turn_in_ends": [(ql1e_end, (E_UX, E_UZ)), (dt_end, (-N_UX, -N_UZ))],
    }


def _try_place_bldg(buildings: list[dict[str, Any]], bldg_obbs: list[list[tuple[float, float]]], road_idx: RoadClearanceIndex, cor: CorridorFrame, dem_y_fn: Any, footprints: dict[str, tuple[float, float]], asset: str, wx: float, wz: float, yaw_b: float, belt: int, rng: random.Random, min_road: float = 3.4, pad_bldg: float = 1.5, sc: float = 1.0) -> bool:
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
    buildings.append({"asset": asset, "asset_type": asset, "pos": [r2(wx), r2(y_seat), r2(wz)], "yaw_rad": round(wrap_pi(yaw_b), 4), "s_m": r2(sm), "lateral_m": r2(lm), "belt": belt, "use_detail_normal": True, "scale": [r2(sc), r2(sc), r2(sc)], "tint_rgb": [round(rng.uniform(0.86, 1.07), 2) for _ in range(3)], "km_tag": "km05"})
    return True


def build_km05_zone_enrichment(cor: CorridorFrame, net: dict[str, Any], road_idx: RoadClearanceIndex, drivable_idx: RoadClearanceIndex, buildings: list[dict[str, Any]], bldg_obbs: list[list[tuple[float, float]]], rev62_fol: list[dict[str, Any]], footprints: dict[str, tuple[float, float]], dem_y_fn: Any, rng: random.Random) -> None:
    """Enrich BOT office, Dau Giay town corners, QL.1A East & DT.769 South vistas, QL.20 rubber/bamboo groves."""
    dg_cx, _, dg_cz = net["dg_center"]
    shops = ("kit_toe3_bon_nuoc_shophouse_3f", "kit_vn_bienhoa_terrace_3f_balcony", "kit_vn_bienhoa_shophouse_4f_cream", "kit_vn_bienhoa_shop_striped_awning", "kit_vn_bienhoa_commercial_2f_corner", "kit_vn_house_2f_thai_roof", "kit_vn_house_3f_shutter", "kit_vn_corner_house_concrete", "kit_vn_corner_cafe")
    idx = 0
    ox, oz = cor.xz(S_BOT_M + 4.0, -32.0)
    _try_place_bldg(buildings, bldg_obbs, road_idx, cor, dem_y_fn, footprints, "kit_vn_port_office_2f_grey", ox, oz, wrap_pi(BOT_YAW + math.pi * 0.5), 1, rng, min_road=4.0)

    for de, dn, asset in ((-58.0, 44.0, "kit_vn_bienhoa_shophouse_4f_cream"), (-84.0, 46.0, "kit_vn_bienhoa_commercial_2f_corner"), (64.0, 44.0, "kit_vn_bienhoa_shophouse_4f_cream"), (92.0, 46.0, "kit_vn_corner_house_concrete"), (56.0, -48.0, "kit_vn_bienhoa_commercial_2f_corner"), (86.0, -50.0, "kit_vn_bienhoa_terrace_3f_balcony"), (-62.0, -56.0, "kit_vn_corner_cafe"), (-92.0, -58.0, "kit_vn_house_3f_shutter")):
        wx, wz = dg_cx + de * E_UX + dn * N_UX, dg_cz + de * E_UZ + dn * N_UZ
        _try_place_bldg(buildings, bldg_obbs, road_idx, cor, dem_y_fn, footprints, asset, wx, wz, math.atan2(dg_cx - wx, dg_cz - wz), 1, rng, min_road=4.0)

    # Rich Belt 1-3 Thi tran Dau Giay town panorama filling ALL 4 quadrants + outer prairies (110..255 m)!
    for de in range(-185, 495, 34):
        for dn in (-220.0, -165.0, -112.0, -68.0, 68.0, 112.0, 165.0, 220.0):
            if abs(de) < 42.0 and abs(dn) < 62.0:
                continue
            wx, wz = dg_cx + de * E_UX + dn * N_UX, dg_cz + de * E_UZ + dn * N_UZ
            driv_d = drivable_idx.min_clearance(wx, wz)
            if driv_d >= 115.0 and (abs(dn) >= 145.0 or de >= 355.0):
                asset, belt = ("kit_vn_belt3_cluster_urban" if (idx % 3 != 2) else "kit_vn_belt3_kcn_industrial_cluster"), 3
            elif abs(dn) >= 95.0 or de >= 335.0:
                asset, belt = ("kit_vn_belt2_neighborhood_block" if (idx % 2 == 0) else shops[idx % len(shops)]), 2
            else:
                asset, belt = shops[idx % len(shops)], 2
            _try_place_bldg(buildings, bldg_obbs, road_idx, cor, dem_y_fn, footprints, asset, wx, wz, math.atan2((-1.0 if dn > 0 else 1.0) * N_UX, (-1.0 if dn > 0 else 1.0) * N_UZ), belt, rng, min_road=4.0)
            idx += 1

    # BOT Trang Bom West/East suburban + outer Belt 2-3 backdrop (fills 04/03 West prairie & right flank!)
    corners_4 = ("kit_vn_bienhoa_commercial_2f_corner", "kit_vn_corner_house_concrete", "kit_vn_corner_cafe", "kit_vn_port_office_2f_grey")
    for sv in range(11440, 12060, 36):
        for lat_v, sgn in ((-56.0, 1), (-105.0, 1), (-165.0, 1), (-220.0, 1), (42.0, -1), (84.0, -1), (145.0, -1)):
            if lat_v > 0 and not (11710 <= sv <= 11930):
                continue
            wx, wz = cor.xz(float(sv), lat_v)
            driv_d = drivable_idx.min_clearance(wx, wz)
            if abs(lat_v) >= 140.0 and driv_d >= 115.0:
                asset, belt = ("kit_vn_belt3_cluster_urban" if (idx % 2 == 0) else "kit_vn_belt3_kcn_industrial_cluster"), 3
            elif abs(lat_v) >= 75.0:
                asset, belt = "kit_vn_belt2_neighborhood_block", 2
            else:
                asset, belt = corners_4[idx % len(corners_4)], 2
            _try_place_bldg(buildings, bldg_obbs, road_idx, cor, dem_y_fn, footprints, asset, wx, wz, wrap_pi(cor.yaw_at(float(sv)) + sgn * math.pi * 0.5), belt, rng, min_road=4.0)
            idx += 1

    for de in range(120, 465, 28):
        for sgn in (-1.0, 1.0):
            dn = sgn * (28.0 if de < 210 else 25.0)
            _try_place_bldg(buildings, bldg_obbs, road_idx, cor, dem_y_fn, footprints, shops[idx % len(shops)], dg_cx + de * E_UX + dn * N_UX, dg_cz + de * E_UZ + dn * N_UZ, math.atan2(-sgn * N_UX, -sgn * N_UZ), 1 if de < 330 else 2, rng)
            idx += 1
    for dn in range(-58, -335, -28):
        for sgn in (-1.0, 1.0):
            de = -14.0 + sgn * 24.0
            _try_place_bldg(buildings, bldg_obbs, road_idx, cor, dem_y_fn, footprints, shops[idx % len(shops)], dg_cx + de * E_UX + dn * N_UX, dg_cz + de * E_UZ + dn * N_UZ, math.atan2(-sgn * E_UX, -sgn * E_UZ), 1 if dn > -175 else 2, rng)
            idx += 1
        for de_out in (-145.0, -85.0, 75.0, 145.0):
            wx, wz = dg_cx + de_out * E_UX + dn * N_UX, dg_cz + de_out * E_UZ + dn * N_UZ
            if drivable_idx.min_clearance(wx, wz) >= 115.0:
                _try_place_bldg(buildings, bldg_obbs, road_idx, cor, dem_y_fn, footprints, "kit_vn_belt3_cluster_urban" if (idx % 2 == 0) else "kit_vn_belt2_neighborhood_block", wx, wz, math.atan2(N_UX, N_UZ), 3 if (idx % 2 == 0) else 2, rng, min_road=4.2)
                idx += 1
    # QL.20 East & NE behind Tram Dung Nghi + Km 13.00 Turnaround (rich glazed corners + Belt 2-3!)
    for sv in range(12680, 13230, 32):
        for lat_v, sgn in ((36.0, -1), (78.0, -1), (138.0, -1), (195.0, -1), (-46.0, 1)):
            if lat_v < 58.0 and sv < 12915:
                continue
            wx, wz = cor.xz(float(sv), lat_v)
            driv_d = drivable_idx.min_clearance(wx, wz)
            if lat_v >= 130.0 and driv_d >= 115.0:
                asset, belt = ("kit_vn_belt3_cluster_urban" if (idx % 2 == 0) else "kit_vn_belt2_neighborhood_block"), 3
            elif lat_v >= 70.0:
                asset, belt = ("kit_vn_belt2_neighborhood_block" if (sv < 12920) else corners_4[idx % len(corners_4)]), 2
            else:
                asset, belt = corners_4[idx % len(corners_4)], 1 if abs(lat_v) < 42 else 2
            _try_place_bldg(buildings, bldg_obbs, road_idx, cor, dem_y_fn, footprints, asset, wx, wz, wrap_pi(cor.yaw_at(float(sv)) + sgn * math.pi * 0.5), belt, rng)
            idx += 1

    # Dense scaled MultiMesh rubber/bamboo forest groves (scale 1.35..1.75) filling ALL 4 outer prairie zones!
    grove_obbs: list[list[tuple[float, float]]] = []
    grove_specs = [
        # (c) Thick NW Dong Nai rubber plantation (45..245 m, 28 m staggered!) & (d) Km 13.00 turnaround + La Nga wrap!
        (cor.xz(float(sv), lg), ga, 1.55 if abs(lg) > 90 else 1.35)
        for sv in range(12560, 13285, 28) for lg, ga in ((-38.0, "forest_vn_hill_grove"), (-78.0, "forest_vn_bamboo_grove"), (-128.0, "forest_vn_hill_grove"), (-182.0, "forest_vn_bamboo_grove"), (-238.0, "forest_vn_hill_grove"))
    ] + [
        # (c) NE behind Tram Dung Nghi & (d) East/North behind Km 13.00 turnaround + scenic_km05_ql20_langa_cont!
        (cor.xz(float(sv), lg), "forest_vn_bamboo_grove" if ((sv + int(lg)) % 2 == 0) else "forest_vn_hill_grove", 1.60 if lg > 110 else 1.40)
        for sv in range(12680, 13285, 30) for lg in (78.0, 122.0, 174.0, 228.0)
    ] + [
        (cor.xz(float(sv), lg), "forest_vn_hill_grove" if (int(lg) % 2 == 0) else "forest_vn_bamboo_grove", 1.65)
        for sv in (13085, 13135, 13185, 13235, 13285) for lg in (-34.0, 34.0)
    ] + [
        # (a) West prairie behind BOT Trang Bom wall (11,420..12,120 W, 56..240 m) & South orchards!
        (cor.xz(float(sv), lg), "forest_vn_bamboo_grove" if ((sv + int(abs(lg))) % 2 == 0) else "forest_vn_hill_grove", 1.60 if abs(lg) > 105 else 1.38)
        for sv in range(11400, 12160, 32) for lg in (-64.0, -112.0, -168.0, -226.0, 74.0, 132.0, 192.0)
    ] + [
        # (b) East/SE past QL.1A East (de=160..535) & DT.769 South (dn=-140..-350) wrapping ALL 4 Dau Giay outer quadrants!
        ((dg_cx + de * E_UX + dn * N_UX, dg_cz + de * E_UZ + dn * N_UZ), "forest_vn_bamboo_grove" if ((de + int(dn)) % 2 == 0) else "forest_vn_hill_grove", 1.55)
        for de in range(-180, 540, 42) for dn in (-245.0, -185.0, -125.0, -78.0, 82.0, 134.0, 194.0, 248.0)
        if not (-55 <= de <= 55 and -65 <= dn <= 65)
    ] + [
        ((dg_cx + de * E_UX + dn * N_UX, dg_cz + de * E_UZ + dn * N_UZ), "forest_vn_hill_grove" if (int(de + dn) % 2 == 0) else "forest_vn_bamboo_grove", 1.65)
        for de, dn in ((385.0, 30.0), (395.0, -30.0), (445.0, 0.0), (495.0, 28.0), (495.0, -28.0), (535.0, 0.0),
                       (-14.0, -218.0), (26.0, -242.0), (-54.0, -242.0), (-14.0, -295.0), (38.0, -310.0), (-68.0, -310.0), (-14.0, -345.0))
    ]
    for (wx, wz), asset, g_sc in grove_specs:
        gw, gd = footprints.get(asset, (14.0, 10.0))
        sc_eff = round(g_sc * rng.uniform(0.94, 1.08), 2)
        yw = round(rng.uniform(-math.pi, math.pi), 3)
        obb = obb_corners_xz(wx, wz, gw * sc_eff, gd * sc_eff, yw)
        if not road_idx.obb_clear(wx, wz, gw * sc_eff, gd * sc_eff, yw, min_gap_m=4.5) or any(obb_overlap_sat(obb, prev, pad=2.0) for prev in bldg_obbs + grove_obbs):
            continue
        grove_obbs.append(obb)
        sm, lm = cor.to_slat(wx, wz)
        rev62_fol.append({"asset": asset, "asset_type": asset, "pos": [r2(wx), r2(float(dem_y_fn(wx, wz)) - 0.16), r2(wz)], "yaw_rad": yw, "tilt_x_deg": 0.0, "tilt_z_deg": 0.0, "scale": [sc_eff, sc_eff, sc_eff], "tint_rgb": [round(rng.uniform(0.80, 1.00), 2), round(rng.uniform(0.88, 1.06), 2), round(rng.uniform(0.74, 0.92), 2)], "s_m": r2(sm), "lateral_m": r2(lm), "km_tag": "km05"})


def orient_facades_km05(buildings: list[dict[str, Any]], cor: CorridorFrame, net: dict[str, Any], drivable_idx: RoadClearanceIndex, road_idx: RoadClearanceIndex | None = None, footprints: dict[str, tuple[float, float]] | None = None) -> int:
    """Enforce 0 Belt-3 <112 m from drivable roads, swap blank sightline walls & aim +Z toward roads."""
    dg_cx, _, dg_cz = net["dg_center"]
    b2_alts = ("kit_vn_belt2_neighborhood_block", "kit_vn_port_office_2f_grey", "kit_vn_bienhoa_commercial_2f_corner", "kit_vn_corner_house_concrete")
    glazed = ("kit_vn_bienhoa_commercial_2f_corner", "kit_vn_corner_house_concrete", "kit_vn_corner_cafe", "kit_vn_bienhoa_terrace_3f_balcony")
    blank_sided = {"kit_vn_kcn_factory_white_tall", "kit_vn_kcn_warehouse_twin", "kit_vn_kcn_showroom_white_blue", "kit_vn_blue_tin_garage_shop", "kit_vn_tanvan_shophouse_3f_glass", "kit_vn_house_3f_shutter", "kit_toe3_bon_nuoc_shophouse_3f", "kit_vn_alley_shophouse_row_a", "kit_vn_alley_shophouse_row_b", "kit_vn_house_2f_thai_roof", "kit_vn_shophouse_1f_tin"}
    fixed = 0
    for idx, b in enumerate(buildings):
        bx, _, bz = (float(v) for v in b["pos"])
        yw, asset = float(b.get("yaw_rad", 0.0)), str(b.get("asset") or "")
        if "belt3" in asset and drivable_idx.min_clearance(bx, bz) < 112.0:
            alt = b2_alts[idx % len(b2_alts)]
            b["asset"] = b["asset_type"] = alt; b["belt"], b["scale"] = 2, [0.95, 0.95, 0.95]; asset = alt; fixed += 1
        sm_c, lm_c = cor.to_slat(bx, bz)
        de, dn = (bx - dg_cx) * E_UX + (bz - dg_cz) * E_UZ, (bx - dg_cx) * N_UX + (bz - dg_cz) * N_UZ
        # Swap blank-sided walls at ALL 4 primary sightlines: Rest Exit (22), BOT Right (01/04), Flyover North (12), Gantry & Km 13 Turnaround (23)!
        at_rest_exit = (12855.0 <= sm_c <= 13010.0 and 18.0 <= lm_c <= 95.0)
        at_bot_right = (11705.0 <= sm_c <= 11935.0 and 18.0 <= lm_c <= 80.0)
        at_fly_north = (-180.0 <= de <= 180.0 and 18.0 <= dn <= 85.0)
        at_gantry = (12130.0 <= sm_c <= 12260.0 and abs(lm_c) <= 46.0)
        at_km13_east = (12920.0 <= sm_c <= 13155.0 and 18.0 <= lm_c <= 90.0)
        if asset == "kit_vn_kcn_showroom_white_blue" and drivable_idx.min_clearance(bx, bz) < 85.0:
            asset = "kit_vn_bienhoa_commercial_2f_corner"; b["asset"] = b["asset_type"] = asset; fixed += 1
        elif (at_rest_exit or at_bot_right or at_fly_north or at_gantry or at_km13_east) and asset in blank_sided:
            asset = glazed[idx % len(glazed)]; b["asset"] = b["asset_type"] = asset; b["scale"] = [1.0, 1.0, 1.0]; fixed += 1
        if de > 85.0 and abs(dn) < 55.0:
            vx, vz = (-N_UX, -N_UZ) if dn >= 0.0 else (N_UX, N_UZ)
        elif dn < -45.0 and abs(de + 14.0) < 55.0:
            vx, vz = (-E_UX, -E_UZ) if (de + 14.0) >= 0.0 else (E_UX, E_UZ)
        elif at_fly_north:
            vx, vz = -N_UX, -N_UZ
        elif math.hypot(de, dn) <= 115.0:
            vx, vz = dg_cx - bx, dg_cz - bz
        elif int(b.get("belt", 1)) <= 2:
            cx, cz = cor.xz(clamp(sm_c, S_KM05_START_M, S_END_M), 0.0)
            vx, vz = cx - bx, cz - bz
        else:
            continue
        vl = math.hypot(vx, vz) or 1.0
        dot = (math.sin(yw) * vx + math.cos(yw) * vz) / vl
        if dot < 0.65 and (at_rest_exit or at_bot_right or at_fly_north or at_km13_east):
            cand_yw = round(wrap_pi(math.atan2(vx, vz)), 4)
            bw, bd = (footprints or {}).get(asset, (11.0, 11.0))
            sc_b = float((b.get("scale") or [1.0])[0])
            if road_idx is None or road_idx.obb_clear(bx, bz, bw * sc_b, bd * sc_b, cand_yw, min_gap_m=2.4):
                b["yaw_rad"] = cand_yw; fixed += 1
            elif dot < 0.0:
                b["yaw_rad"] = round(wrap_pi(yw + math.pi), 4); fixed += 1
        elif dot < 0.0:
            b["yaw_rad"] = round(wrap_pi(yw + math.pi), 4); fixed += 1
    return fixed


def filter_foliage_canopy_clear_km05(foliage: list[dict[str, Any]], bldg_obbs: list[list[tuple[float, float]]]) -> list[dict[str, Any]]:
    kept: list[dict[str, Any]] = []
    for f in foliage:
        asset = str(f.get("asset") or "")
        if asset in ("forest_vn_hill_grove", "forest_vn_bamboo_grove", "kit_vn_riverbank_treeline_grove"):
            kept.append(f); continue
        fx, _, fz = (float(v) for v in f["pos"])
        if not any(obb_overlap_sat(obb_corners_xz(fx, fz, 1.2, 1.2, 0.0), b_obb, pad=2.0 if asset.startswith("shrub_") else 5.0) for b_obb in bldg_obbs):
            kept.append(f)
    return kept
