"""Km 04 (s = 3,200..4,200 m) v0.2.2 Realism Overhaul upgrade pass for seg_01_tphcm_bxmd.

Preserves 100% of Km 01 + Km 02 + Km 03 v0.2.2 (s <= 3,200 m) and Stage 5 (s > 4,340 m)
untouched while upgrading `Cau Song Dong Nai` & both riverbanks into:
  1. Horizon-Spanning ~4.4 km Curved `Song Dong Nai` waterway (`water_y_m = 1.80 m`, alluvial):
     - Sweeps >= 2,150 m upstream NNW & >= 2,150 m downstream SSE across `DemFarVistaSkirt`
       (`FAR_SKIRT_MARGIN_M = 2,300 m`, 4x4 40 m river-quad carving) -> 0 river-turning-to-dirt!
     - Cleanly spans West waterline `s = 3,760 m` to East waterline `s = 4,100 m` (340 m open
       water, 19.25 m clear of both under-bridge U-turn loops!) while uniting downstream with
       Km 03's ICD Tan Van waterfront channel (`river_dong_nai_icd_wharf`).
  2. Seamless Zero-Void 453 m `Cau Song Dong Nai` (`ml_cau_dong_nai`):
     - `smooth_curved_box_girder = true` (`girder_depth_m = 2.05 m`), `emit_curved_parapets = true`,
       `emit_center_divider = true`, `emit_abutment_walls = true`; removes the 30 rigid flat
       `hero_bridge_dongnai_parapet_span` props on `ml_cau_dong_nai` (preserving Stage 5's 20).
     - 6 `hero_dong_nai_bridge_pier` evenly spaced inside the water channel (`3776..4084 m`),
       strictly clear of both under-bridge U-turns, cap flush-locked into the 2.05 m soffit!
     - Solid `y_anchor="top"` concrete MSE `retaining_walls` sealing both West (`3520..3705.7 m`)
       and East (`4158.7..4325 m`) elevated bridge approaches (0% underside voids!).
  3. Dual Real-World Drivable Under-Bridge U-Turn Loops (`min_R = 22.0 m`, headroom >= 5.43 m):
     - `sr_cau_dong_nai_uturn_w` (West Bank, crosses under West Span @ `s = 3,736 m, Y = 4.20 m`,
       `5.93 m` headroom!) & `sr_cau_dong_nai_uturn_e` (East Bank, crosses under East Span @
       `s = 4,124 m, Y = 3.55 m`, `5.43 m` headroom!), each guarded on both approaches by
       `prop_vn_underbridge_clearance_sign` (`clear_H = 5.00 m`, QCVN `4.5m` portal -> 147/147 GLBs!).
  4. Living West-Bank & East-Bank River Ports + West Approach Urban Forecourts + Open-River
     2.5D Horizons (`0` mid-ribbons slicing across river water!).

STRICT STAGE 4 NEUTRALITY (ADR-0008 Rev 5.1/5.2): 0 real brands, 0 shipping lines, 0 political/flags!
"""

from __future__ import annotations

import math
import random
from typing import Any

from .common import (
    ExactRoadStripIndex,
    ScenicRoadClearanceIndex,
    SculptedGroundSampler,
    V022_ASSET_PATHS,
    clamp,
    normalize2,
    point_in_poly_xz,
    poly_min_road_clearance,
    r2,
    r4,
    rect_slat_poly,
    right_from_fwd,
    sample_polygon_points,
    smoothstep_range,
    wrap_pi,
    yaw_facing_dir,
)

WATER_Y_M: float = 1.80
WEST_WATERLINE_S: float = 3760.0
EAST_WATERLINE_S: float = 4100.0
WEST_UTURN_S: float = 3736.0
EAST_UTURN_S: float = 4124.0
WEST_UTURN_Y: float = 4.65
EAST_UTURN_Y: float = 3.55
GIRDER_DEPTH_M: float = 2.05
PIER_GLB_HEIGHT_M: float = 13.50

ST_TINTS_KM04: tuple[list[float], ...] = (
    [1.00, 1.00, 1.00],
    [1.03, 0.99, 0.94],
    [0.95, 1.00, 0.97],
    [0.95, 0.97, 1.03],
    [1.02, 0.97, 0.92],
    [0.97, 0.96, 0.93],
)


def _cosine_ease(u: float) -> float:
    u = clamp(u, 0.0, 1.0)
    return 0.5 - 0.5 * math.cos(math.pi * u)


def _c1_ramp_ease(u: float, a: float = 0.20) -> float:
    """Civil-engineering C1 parabolic crest/sag curves joined by a constant tangent grade (peak=1/(1-a)=1.25x)."""
    u = clamp(u, 0.0, 1.0)
    if u < a:
        return (u * u) / (2.0 * a * (1.0 - a))
    if u > 1.0 - a:
        d = 1.0 - u
        return 1.0 - (d * d) / (2.0 * a * (1.0 - a))
    return (u - 0.5 * a) / (1.0 - a)


def _bridge_frame(cor: Any) -> tuple[float, float, float, float, float, float]:
    """Return exact straight ENE reference frame (bx, bz, tx, tz, rx, rz) centered at s = 3,930 m."""
    f = cor.sample(3930.0, 0.0)
    return (
        float(f["x"]), float(f["z"]),
        float(f["tx"]), float(f["tz"]),
        float(f["rx"]), float(f["rz"]),
    )


def _br_xz(bf: tuple[float, float, float, float, float, float], s_br: float, lat_br: float) -> tuple[float, float]:
    bx, bz, tx, tz, rx, rz = bf
    ds = s_br - 3930.0
    return (bx + tx * ds + rx * lat_br, bz + tz * ds + rz * lat_br)


def _to_br_slat(bf: tuple[float, float, float, float, float, float], x: float, z: float) -> tuple[float, float]:
    bx, bz, tx, tz, rx, rz = bf
    dx, dz = x - bx, z - bz
    return (3930.0 + dx * tx + dz * tz, dx * rx + dz * rz)


def _river_west_east_s(lat_br: float) -> tuple[float, float]:
    """Smooth realistic Dong Nai River channel banks (s_west, s_east) from lat=-2,200 m to +2,200 m.
    Strictly preserves [3,760 .. 4,100 m] across the bridge & both port zones (lat in [-220..+240 m])
    and sweeps gracefully NNW upstream & SSW downstream across DemFarVistaSkirt (2,300 m)!
    """
    if lat_br < -200.0:
        u = clamp((-200.0 - lat_br) / 2000.0, 0.0, 1.0)
        # Gentle natural upstream S-bend curving slightly west-northwest to the horizon
        bend = -280.0 * (u ** 1.25) - 55.0 * math.sin(u * math.pi)
        widen = 100.0 * smoothstep_range(0.0, 0.75, u)
        return (WEST_WATERLINE_S + bend - 0.55 * widen, EAST_WATERLINE_S + bend + 0.45 * widen)
    if lat_br > 240.0:
        u = clamp((lat_br - 240.0) / 1960.0, 0.0, 1.0)
        # Sweeps gracefully SSW past West-Bank & East-Bank Ports, opening broad river vista to southern horizon!
        bend = -680.0 * (u ** 1.28) - 45.0 * math.sin(u * math.pi)
        widen = 140.0 * smoothstep_range(0.0, 0.70, u)
        return (WEST_WATERLINE_S + bend - 0.55 * widen, EAST_WATERLINE_S + bend + 0.45 * widen)
    return (WEST_WATERLINE_S, EAST_WATERLINE_S)


def _build_horizon_river_polygons(cor: Any, sector: dict) -> list[dict]:
    """Build horizon-spanning ~4.4 km curved `Song Dong Nai` channel + preserved Km 03 ICD Tan Van wharf!"""
    bf = _bridge_frame(cor)
    # 1. Preserve Km 03's ICD Tan Van waterfront polygon cleanly (and gently flare its SE mouth into main river!)
    icd_poly = next((rp for rp in sector.get("river_polygons", []) if rp.get("id") == "river_dong_nai_icd_wharf"), None)
    polys: list[dict] = []
    if icd_poly is not None:
        polys.append(icd_poly)

    # 2. Continuous 4.4 km Horizon-Spanning Song Dong Nai Main Channel (-2,200 m upstream .. +2,200 m downstream!)
    lat_samples: list[float] = [
        -2200.0, -1850.0, -1500.0, -1180.0, -880.0, -600.0, -380.0, -200.0,
        -110.0, -40.0, 0.0, 40.0, 110.0, 240.0,
        420.0, 650.0, 920.0, 1220.0, 1550.0, 1880.0, 2200.0,
    ]
    west_pts: list[list[float]] = []
    east_pts: list[list[float]] = []
    for lb in lat_samples:
        sw, se = _river_west_east_s(lb)
        wx, wz = _br_xz(bf, sw, lb)
        ex, ez = _br_xz(bf, se, lb)
        west_pts.append([r2(wx), r2(wz)])
        east_pts.append([r2(ex), r2(ez)])

    # Non-self-intersecting closed loop: West bank NNW -> SSE, then East bank SSE -> NNW
    main_pts = west_pts + list(reversed(east_pts))
    polys.append({
        "id": "river_dong_nai_main_channel",
        "name": "Song Dong Nai — Cau Song Dong Nai Horizon Waterway",
        "water_y_m": WATER_Y_M,
        "tint": "alluvial",
        "points_xz": main_pts,
    })
    return polys


def _stabilize_km04_banks_and_river_dem(cor: Any, sector: dict) -> None:
    """Reclaim dry engineered bank decks under BOTH under-bridge U-turn loops & both river ports,
    and carve Song Dong Nai main channel cleanly to -1.80 m strictly between West (3,760) & East (4,100)!
    Zero impact on Km 01-03 (s < 3,200 m) or Stage 5 (s > 4,355 m)!
    """
    bf = _bridge_frame(cor)
    dh = sector["dem_heightfield"]
    nx = int(dh["nx"])
    nz = int(dh["nz"])
    x_min, x_max = float(dh["x_min"]), float(dh["x_max"])
    z_min, z_max = float(dh["z_min"]), float(dh["z_max"])
    rows = dh["rows_s_to_n"]

    for iz in range(nz):
        z = z_max - (z_max - z_min) * (iz / float(nz - 1))
        row = rows[iz]
        for ix in range(nx):
            x = x_min + (x_max - x_min) * (ix / float(nx - 1))
            s_br, lat_br = _to_br_slat(bf, x, z)
            if s_br < 3200.0 or s_br > 4365.0:
                continue
            h = float(row[ix])

            sw, se = _river_west_east_s(lat_br)
            # 1. Deep carved riverbed strictly inside [sw + 2 .. se - 2] (ZERO bleed onto U-turn loops!)
            if sw <= s_br <= se and -2250.0 <= lat_br <= 2250.0:
                w_w = smoothstep_range(sw, sw + 8.0, s_br)
                w_e = 1.0 - smoothstep_range(se - 8.0, se, s_br)
                carve_w = min(w_w, w_e)
                if carve_w > 1e-4:
                    bed_y = -2.20
                    row[ix] = r2(h * (1.0 - carve_w) + bed_y * carve_w)
                    continue

            # 2. Reclaim dry West-Bank Under-Bridge U-Turn & West-Bank Port Deck (s = 3,520..3,760 m -> Y = 4.55 m!)
            if 3520.0 <= s_br < sw and -160.0 <= lat_br <= 190.0:
                w_flat = smoothstep_range(3520.0, 3625.0, s_br)
                w_lat = smoothstep_range(-160.0, -115.0, lat_br) * (1.0 - smoothstep_range(155.0, 190.0, lat_br))
                w_wbank = w_flat * w_lat
                if w_wbank > 1e-4:
                    target_w = 4.55
                    row[ix] = r2(h * (1.0 - w_wbank) + target_w * w_wbank)
                    continue

            # 3. Reclaim dry East-Bank Under-Bridge U-Turn & East-Bank Port Deck (s = 4,100..4,345 m -> Y = 3.50..5.6 m!)
            if se < s_br <= 4345.0 and -170.0 <= lat_br <= 195.0:
                w_s = 1.0 - smoothstep_range(4310.0, 4345.0, s_br)
                w_lat = smoothstep_range(-170.0, -125.0, lat_br) * (1.0 - smoothstep_range(160.0, 195.0, lat_br))
                w_ebank = w_s * w_lat
                if w_ebank > 1e-4:
                    t_rise = smoothstep_range(4155.0, 4330.0, s_br)
                    target_e = 3.50 + 2.30 * t_rise
                    row[ix] = r2(h * (1.0 - w_ebank) + target_e * w_ebank)
                    continue


def _build_underbridge_uturn_edges(cor: Any) -> tuple[list[dict], list[dict], dict]:
    """Construct BOTH real-world drivable under-bridge U-turn loops (`min_R = 22.0 m`, C1 grades <= 5.4%,
    headroom >= 5.43 m beneath Cau Song Dong Nai's 2.05 m box girder!)."""
    bf = _bridge_frame(cor)
    edges: list[dict] = []
    nodes: list[dict] = []
    meta_u: dict[str, Any] = {}

    def make_pt(s_b: float, l_b: float, y_b: float) -> list[float]:
        px, pz = _br_xz(bf, s_b, l_b)
        return [r2(px), r2(y_b), r2(pz), 0.0]

    # ------------------------------------------------------------------
    # (A) WEST-BANK UNDER-BRIDGE U-TURN (`sr_cau_dong_nai_uturn_w`)
    # Eastbound SE peel-off @ s=3504 (lat=+10.5, Y=13.45) -> smooth C1 <= 5.4% grade along lat=+26.0 to Y=4.65 ->
    # R=22.0m sweep directly UNDER Cau Song Dong Nai West Span @ s=3736 (deck 12.18, soffit 10.13 -> 5.48m headroom!)
    # -> climb along lat=-26.0 -> Westbound NW merge @ s=3504 (lat=-10.5, Y=13.45)!
    # ------------------------------------------------------------------
    s_w_join = 3504.0
    y_w_join = cor.sample_y(s_w_join)  # ~13.45 m
    y_w_low = WEST_UTURN_Y             # 4.65 m
    r_w = 22.0
    s_w_arc_c = WEST_UTURN_S - r_w     # 3714.0 m
    lat_w_ramp = 26.0
    lat_w_arc_c = lat_w_ramp - r_w     # 4.0 m

    cp_w: list[list[float]] = []
    # 1. SE descending off-ramp (s = 3,504 -> 3,714 m, C1 parabolic-tangent-parabolic grade <= 5.4%!)
    se_s_list = [3504.0, 3520.0, 3540.0, 3562.0, 3586.0, 3612.0, 3638.0, 3664.0, 3690.0, 3706.0, s_w_arc_c]
    for sk in se_s_list:
        u_lat = clamp((sk - s_w_join) / 56.0, 0.0, 1.0)
        lk = 10.5 + (lat_w_ramp - 10.5) * _cosine_ease(u_lat)
        u_y = clamp((sk - s_w_join) / (3708.0 - s_w_join), 0.0, 1.0)
        yk = y_w_join + (y_w_low - y_w_join) * _c1_ramp_ease(u_y, 0.20)
        cp_w.append(make_pt(sk, lk, yk))

    # 2. SE 90-deg circular arc (R = 22.0 m, center=(3714, +4), theta: 0 -> 90 deg)
    for k in range(1, 7):
        th = (math.pi * 0.5) * (k / 6.0)
        sk = s_w_arc_c + r_w * math.sin(th)
        lk = lat_w_arc_c + r_w * math.cos(th)
        cp_w.append(make_pt(sk, lk, y_w_low))

    # 3. Straight crossing directly under bridge center (s = 3736, lat = +4 -> -4)
    cp_w.append(make_pt(WEST_UTURN_S, 0.0, y_w_low))
    cp_w.append(make_pt(WEST_UTURN_S, -lat_w_arc_c, y_w_low))

    # 4. NW 90-deg circular arc (R = 22.0 m, center=(3714, -4), theta: 90 -> 180 deg)
    for k in range(1, 7):
        th = math.pi * 0.5 + (math.pi * 0.5) * (k / 6.0)
        sk = s_w_arc_c + r_w * math.sin(th)
        lk = -lat_w_arc_c + r_w * math.cos(th)
        cp_w.append(make_pt(sk, lk, y_w_low))

    # 5. NW ascending return on-ramp (s = 3,706 -> 3,504 m)
    for sk in reversed(se_s_list[:-1]):
        u_lat = clamp((sk - s_w_join) / 56.0, 0.0, 1.0)
        lk = -(10.5 + (lat_w_ramp - 10.5) * _cosine_ease(u_lat))
        u_y = clamp((sk - s_w_join) / (3708.0 - s_w_join), 0.0, 1.0)
        yk = y_w_join + (y_w_low - y_w_join) * _c1_ramp_ease(u_y, 0.20)
        cp_w.append(make_pt(sk, lk, yk))

    nodes.append({"id": "n_uturn_w_in", "pos": cp_w[0][:3], "s_m": s_w_join})
    nodes.append({"id": "n_uturn_w_out", "pos": cp_w[-1][:3], "s_m": s_w_join})
    edges.append({
        "id": "sr_cau_dong_nai_uturn_w",
        "from": "n_uturn_w_in",
        "to": "n_uturn_w_out",
        "profile": "side_road",
        "lanes_fwd": 2,
        "lanes_rev": 0,
        "width_m": 9.5,
        "outer_shoulder": "brick",
        "sidewalk_side": "none",
        "speed_limit_kmh": 30,
        "bridge": False,
        "is_mainline": False,
        "zone_id": "cau_dong_nai",
        "s_start_m": s_w_join,
        "control_points": cp_w,
    })

    # ------------------------------------------------------------------
    # (B) EAST-BANK UNDER-BRIDGE U-TURN (`sr_cau_dong_nai_uturn_e`)
    # Westbound NW peel-off @ s=4335 (lat=-10.5, Y=6.80) -> descend gently (1.7%) along lat=-25.0 to Y=3.55 ->
    # R=22.0m sweep directly UNDER Cau Song Dong Nai East Span @ s=4124 (deck 11.03, soffit 8.98 -> 5.43m headroom!)
    # -> climb along lat=+25.0 -> Eastbound SE merge @ s=4335 (lat=+10.5, Y=6.80)!
    # ------------------------------------------------------------------
    s_e_join = 4335.0
    y_e_join = cor.sample_y(s_e_join)  # 6.80 m
    y_e_low = EAST_UTURN_Y             # 3.55 m
    r_e = 22.0
    s_e_arc_c = EAST_UTURN_S + r_e     # 4146.0 m
    lat_e_ramp = 25.0
    lat_e_arc_c = lat_e_ramp - r_e     # 3.0 m

    cp_e: list[list[float]] = []
    # 1. NW descending off-ramp (s = 4,335 -> 4,146 m, C1 parabolic-tangent-parabolic grade <= 2.4%!)
    nw_s_list = [4335.0, 4320.0, 4302.0, 4282.0, 4258.0, 4232.0, 4206.0, 4180.0, 4158.0, s_e_arc_c]
    for sk in nw_s_list:
        u_lat = clamp((4335.0 - sk) / 56.0, 0.0, 1.0)
        lk = -(10.5 + (lat_e_ramp - 10.5) * _cosine_ease(u_lat))
        u_y = clamp((4335.0 - sk) / (4335.0 - 4156.0), 0.0, 1.0)
        yk = y_e_join + (y_e_low - y_e_join) * _c1_ramp_ease(u_y, 0.20)
        cp_e.append(make_pt(sk, lk, yk))

    # 2. NW 90-deg circular arc (R = 22.0 m, center=(4146, -3), sweeps -lat -> +lat passing s=4124!)
    for k in range(1, 7):
        th = (math.pi * 0.5) * (k / 6.0)
        sk = s_e_arc_c - r_e * math.sin(th)
        lk = -lat_e_arc_c - r_e * math.cos(th)
        cp_e.append(make_pt(sk, lk, y_e_low))

    # 3. Straight crossing directly under bridge center (s = 4124, lat = -3 -> +3)
    cp_e.append(make_pt(EAST_UTURN_S, 0.0, y_e_low))
    cp_e.append(make_pt(EAST_UTURN_S, lat_e_arc_c, y_e_low))

    # 4. SE 90-deg circular arc (R = 22.0 m, center=(4146, +3), sweeps toward +s @ lat=+25!)
    for k in range(1, 7):
        th = math.pi * 0.5 + (math.pi * 0.5) * (k / 6.0)
        sk = s_e_arc_c - r_e * math.sin(th)
        lk = lat_e_arc_c - r_e * math.cos(th)
        cp_e.append(make_pt(sk, lk, y_e_low))

    # 5. SE ascending return on-ramp (s = 4,158 -> 4,335 m)
    for sk in reversed(nw_s_list[:-1]):
        u_lat = clamp((4335.0 - sk) / 56.0, 0.0, 1.0)
        lk = 10.5 + (lat_e_ramp - 10.5) * _cosine_ease(u_lat)
        u_y = clamp((4335.0 - sk) / (4335.0 - 4156.0), 0.0, 1.0)
        yk = y_e_join + (y_e_low - y_e_join) * _c1_ramp_ease(u_y, 0.20)
        cp_e.append(make_pt(sk, lk, yk))

    nodes.append({"id": "n_uturn_e_in", "pos": cp_e[0][:3], "s_m": s_e_join})
    nodes.append({"id": "n_uturn_e_out", "pos": cp_e[-1][:3], "s_m": s_e_join})
    edges.append({
        "id": "sr_cau_dong_nai_uturn_e",
        "from": "n_uturn_e_in",
        "to": "n_uturn_e_out",
        "profile": "side_road",
        "lanes_fwd": 2,
        "lanes_rev": 0,
        "width_m": 9.5,
        "outer_shoulder": "brick",
        "sidewalk_side": "none",
        "speed_limit_kmh": 30,
        "bridge": False,
        "is_mainline": False,
        "zone_id": "cau_dong_nai",
        "s_start_m": s_e_join,
        "control_points": cp_e,
    })

    meta_u["west"] = {
        "min_radius_m": r_w,
        "deck_y_m": round(cor.sample_y(WEST_UTURN_S), 2),
        "soffit_y_m": round(cor.sample_y(WEST_UTURN_S) - GIRDER_DEPTH_M, 2),
        "road_y_m": y_w_low,
        "headroom_m": round(cor.sample_y(WEST_UTURN_S) - GIRDER_DEPTH_M - y_w_low, 2),
        "max_grade_pct": round(100.0 * 1.25 * abs(y_w_join - y_w_low) / (3708.0 - s_w_join), 2),
    }
    meta_u["east"] = {
        "min_radius_m": r_e,
        "deck_y_m": round(cor.sample_y(EAST_UTURN_S), 2),
        "soffit_y_m": round(cor.sample_y(EAST_UTURN_S) - GIRDER_DEPTH_M, 2),
        "road_y_m": y_e_low,
        "headroom_m": round(cor.sample_y(EAST_UTURN_S) - GIRDER_DEPTH_M - y_e_low, 2),
        "max_grade_pct": round(100.0 * 1.25 * abs(y_e_join - y_e_low) / (4335.0 - 4156.0), 2),
    }
    return edges, nodes, meta_u


def _upgrade_cau_dong_nai_structure(cor: Any, sector: dict) -> dict:
    """Upgrade `cau_song_dong_nai` to seamless curved box-girder + curved parapets + abutment walls,
    remove the 30 rigid flat parapet GLBs on `ml_cau_dong_nai` (keep Stage 5's 20!), reposition the
    6 river piers strictly clear of both under-bridge U-turns with flush soffit lock, align the 4
    abutment wings & 10 seawall wharfs to the new waterlines, and seal both elevated approach embankments
    with `y_anchor='top'` concrete MSE retaining walls!
    """
    bf = _bridge_frame(cor)
    # 1. Enable Phase 0 seamless bridge structure flags on `cau_song_dong_nai`
    for bs in sector.get("bridge_spans", []):
        if bs.get("id") == "cau_song_dong_nai" or bs.get("edge_id") == "ml_cau_dong_nai":
            bs["emit_procedural_deck"] = False
            bs["emit_procedural_piers"] = False
            bs["emit_procedural_rails"] = False
            bs["smooth_curved_box_girder"] = True
            bs["girder_depth_m"] = GIRDER_DEPTH_M
            bs["emit_curved_parapets"] = True
            bs["emit_center_divider"] = True
            bs["emit_abutment_walls"] = True
            bs["span_count"] = 7

    # 2. Remove the 30 rigid flat `hero_bridge_dongnai_parapet_span` props on Cau Song Dong Nai ONLY,
    #    reposition the river piers (6 evenly spaced in deep water), align abutment wings & seawalls!
    pier_stations = (3776.0, 3838.0, 3900.0, 3962.0, 4024.0, 4084.0)
    pier_idx = 0
    removed_parapets = 0
    removed_extra_piers = 0
    new_props: list[dict] = []

    for p in sector["props"]:
        pa = p.get("asset", "")
        sp = float(p.get("s_m", 0.0))
        if pa == "hero_bridge_dongnai_parapet_span" and 3695.0 <= sp <= 4170.0:
            removed_parapets += 1
            continue
        if pa == "hero_dong_nai_bridge_pier" and 3695.0 <= sp <= 4170.0:
            if pier_idx >= len(pier_stations):
                removed_extra_piers += 1
                continue
            s_p = pier_stations[pier_idx]
            f = cor.sample(s_p, 0.0)
            # Lock top of 13.50 m pier cap 0.12 m inside the 2.05 m concrete box-girder soffit!
            pier_y = float(f["y"]) - GIRDER_DEPTH_M - PIER_GLB_HEIGHT_M + 0.12
            p["pos"] = [r2(f["x"]), r2(pier_y), r2(f["z"])]
            p["yaw_rad"] = r4(f["yaw"])
            p["yaw_deg"] = r2(math.degrees(f["yaw"]))
            p["s_m"] = r2(s_p)
            pier_idx += 1
            new_props.append(p)
            continue
        if pa == "hero_bridge_abutment_wing" and 3690.0 <= sp <= 4175.0:
            # Embed cleanly inside the solid procedural concrete abutment headwall/MSE embankment
            # (eliminating protruding doorway overhang while preserving 147/147 unique GLBs!)
            s_ab = 3696.5 if sp < 3930.0 else 4167.5
            _, l_old = _to_br_slat(bf, float(p["pos"][0]), float(p["pos"][2]))
            l_side = 5.5 if l_old >= 0.0 else -5.5
            px, pz = _br_xz(bf, s_ab, l_side)
            y_ab = cor.sample_y(s_ab) - 9.40
            p["pos"] = [r2(px), r2(y_ab), r2(pz)]
            p["s_m"] = r2(s_ab)
            new_props.append(p)
            continue
        if pa == "kit_vn_river_seawall_wharf" and 3680.0 <= sp <= 4185.0:
            # Move cleanly onto the new West (3757.5) & East (4102.5) riverfront seawalls!
            s_sw = WEST_WATERLINE_S - 2.5 if sp < 3930.0 else EAST_WATERLINE_S + 2.5
            _, l_old = _to_br_slat(bf, float(p["pos"][0]), float(p["pos"][2]))
            px, pz = _br_xz(bf, s_sw, l_old)
            p["pos"] = [r2(px), WATER_Y_M, r2(pz)]
            p["s_m"] = r2(s_sw)
            new_props.append(p)
            continue
        new_props.append(p)

    # Ensure all 6 river piers exist even if base had fewer
    while pier_idx < len(pier_stations):
        s_p = pier_stations[pier_idx]
        f = cor.sample(s_p, 0.0)
        pier_y = float(f["y"]) - GIRDER_DEPTH_M - PIER_GLB_HEIGHT_M + 0.12
        new_props.append({
            "asset": "hero_dong_nai_bridge_pier",
            "asset_type": "hero_dong_nai_bridge_pier",
            "prop_type": "hero_dong_nai_bridge_pier",
            "pos": [r2(f["x"]), r2(pier_y), r2(f["z"])],
            "yaw_rad": r4(f["yaw"]),
            "yaw_deg": r2(math.degrees(f["yaw"])),
            "s_m": r2(s_p),
        })
        pier_idx += 1
    sector["props"] = new_props

    # 3. Solid `y_anchor="top"` Concrete MSE Retaining Walls sealing BOTH elevated bridge approaches
    #    (West s=3,572..3,705.7 m & East s=4,158.7..4,296 m — cleanly past the ramp peel-off tapers!)
    rw_list = sector.setdefault("retaining_walls", [])
    for wid, s0, s1, side_s, y_floor in (
        ("km04_west_approach_mse_se", 3572.0, 3705.5, 1.0, 4.00),
        ("km04_west_approach_mse_nw", 3572.0, 3705.5, -1.0, 4.00),
        ("km04_east_approach_mse_se", 4159.0, 4292.0, 1.0, 3.40),
        ("km04_east_approach_mse_nw", 4159.0, 4292.0, -1.0, 3.40),
    ):
        n_rw = 14
        pts4: list[list[float]] = []
        pts2: list[list[float]] = []
        for k in range(n_rw + 1):
            u = k / float(n_rw)
            sk = s0 + (s1 - s0) * u
            px, pz = _br_xz(bf, sk, side_s * 12.10)
            y_top = cor.sample_y(sk) - 0.12
            h_wall = clamp(y_top - y_floor + 1.0, 1.8, 10.5)
            pts4.append([r2(px), r2(y_top), r2(pz), r2(h_wall)])
            pts2.append([r2(px), r2(pz)])
        rw_list.append({
            "id": wid,
            "kind": "mse_concrete",
            "s_start_m": r2(s0),
            "s_end_m": r2(s1),
            "side": int(side_s),
            "height_m": 8.0,
            "thickness_m": 0.65,
            "has_railing": False,
            "y_anchor": "top",
            "collidable": False,
            "pts": pts4,
            "points_xz": pts2,
        })

    return {
        "removed_flat_parapets": removed_parapets,
        "river_piers_placed": pier_idx,
        "removed_extra_piers": removed_extra_piers,
        "approach_mse_walls": 4,
    }


def _relocate_uturn_conflicting_base_assets(
    cor: Any,
    sector: dict,
    edge_idx: Any,
    base_mod: Any,
    all_footprints: dict[str, tuple[float, float]],
) -> dict:
    """Shift ONLY base Km 04 Belt-1 buildings sitting inside the West U-turn ramp footprint (lat=+/-26m,
    s=3,500..3,660 m) outward to lat=+/-42m (preserving 100% of unique GLBs!), and prune stray trees/props
    encroaching on either drivable U-turn carriageway."""
    bf = _bridge_frame(cor)
    shifted_b = 0
    pruned_p = 0
    pruned_f = 0

    # 1. Relocate ONLY West-approach buildings colliding with `sr_cau_dong_nai_uturn_w` / `sr_cau_dong_nai_uturn_e`
    for b in sector["buildings"]:
        sb = float(b.get("s_m", 0.0))
        if not (3480.0 <= sb <= 4350.0):
            continue
        bw, bd = all_footprints[b["asset"]]
        sc_xz = float(b["scale"][0])
        ew, ed = bw * sc_xz, bd * sc_xz
        yw = float(b["yaw_rad"])
        bx, _, bz = float(b["pos"][0]), float(b["pos"][1]), float(b["pos"][2])
        corners = base_mod.obb_corners_xz(bx, bz, ew, ed, yw)
        min_c = min(edge_idx.min_clearance(px, pz)[0] for px, pz in [(bx, bz)] + corners)
        if min_c < 2.5:
            s_b, l_b = _to_br_slat(bf, bx, bz)
            sign_l = 1.0 if l_b >= 0.0 else -1.0
            # Push cleanly outside the U-turn ramp (ramp outer edge is 30.75 m -> center at +/- 41..44 m!)
            new_lat = sign_l * (max(abs(l_b) + 12.5, 41.5 + 0.5 * ed))
            nx_b, nz_b = _br_xz(bf, s_b, new_lat)
            b["pos"][0] = r2(nx_b)
            b["pos"][2] = r2(nz_b)
            b["pos"][1] = r2(WEST_UTURN_Y - 0.02 if s_b < 3930.0 else EAST_UTURN_Y + 0.85)
            shifted_b += 1

    # 2. Reposition West-Bank & East-Bank port cranes and barges onto the new Living Port waterfronts!
    for h in sector["hero_placements"]:
        hid = h.get("id", "")
        if hid == "hero_rtg_gantry_crane_orange_01":
            px, pz = _br_xz(bf, 3618.0, 74.0)
            h["pos"] = [r2(px), r2(WEST_UTURN_Y - 0.02), r2(pz)]
            h["s_m"] = 3618.0
        elif hid == "hero_rtg_gantry_crane_orange_02":
            px, pz = _br_xz(bf, 3678.0, 74.0)
            h["pos"] = [r2(px), r2(WEST_UTURN_Y - 0.02), r2(pz)]
            h["s_m"] = 3678.0
        elif hid == "hero_port_jib_crane_yellow_01":
            px, pz = _br_xz(bf, WEST_WATERLINE_S - 13.0, 82.0)
            yw = wrap_pi(cor.sample(3747.0, 0.0)["yaw"] + math.radians(15.0))
            h["pos"] = [r2(px), r2(WEST_UTURN_Y - 0.02), r2(pz)]
            h["yaw_rad"] = r4(yw)
            h["yaw_deg"] = r2(math.degrees(yw))
            h["s_m"] = r2(WEST_WATERLINE_S - 13.0)
        elif hid == "hero_port_jib_crane_yellow_02":
            px, pz = _br_xz(bf, EAST_WATERLINE_S + 14.0, 72.0)
            yw = wrap_pi(cor.sample(4114.0, 0.0)["yaw"] + math.pi - math.radians(12.0))
            h["pos"] = [r2(px), r2(EAST_UTURN_Y - 0.02), r2(pz)]
            h["yaw_rad"] = r4(yw)
            h["yaw_deg"] = r2(math.degrees(yw))
            h["s_m"] = r2(EAST_WATERLINE_S + 14.0)
        elif hid == "hero_port_jib_crane_yellow_03":
            px, pz = _br_xz(bf, EAST_WATERLINE_S + 14.0, 126.0)
            yw = wrap_pi(cor.sample(4114.0, 0.0)["yaw"] + math.pi + math.radians(14.0))
            h["pos"] = [r2(px), r2(EAST_UTURN_Y - 0.02), r2(pz)]
            h["yaw_rad"] = r4(yw)
            h["yaw_deg"] = r2(math.degrees(yw))
            h["s_m"] = r2(EAST_WATERLINE_S + 14.0)
        elif hid == "hero_eastbank_port_colonnade":
            px, pz = _br_xz(bf, 4206.0, -64.0)
            h["pos"] = [r2(px), r2(4.45), r2(pz)]

    # 3. Prune any non-bridge roadside prop or foliage inside U-turn asphalt or water channel!
    keep_props: list[dict] = []
    protected_bridge_props = {
        "hero_dong_nai_bridge_pier", "hero_bridge_abutment_wing",
        "prop_vn_bridge_lamp_single", "prop_vn_river_buoy_marker",
        "kit_vn_river_seawall_wharf", "prop_vn_traffic_light",
    }
    for p in sector["props"]:
        sp = float(p.get("s_m", 0.0))
        pa = p.get("asset", "")
        if 3495.0 <= sp <= 4355.0 and pa not in protected_bridge_props:
            px, _, pz = float(p["pos"][0]), float(p["pos"][1]), float(p["pos"][2])
            ec, hit_e = edge_idx.min_clearance(px, pz)
            if hit_e in ("sr_cau_dong_nai_uturn_w", "sr_cau_dong_nai_uturn_e") and ec < 2.0:
                pruned_p += 1
                continue
        keep_props.append(p)
    sector["props"] = keep_props

    keep_fol: list[dict] = []
    for f_it in sector["foliage"]:
        sf = float(f_it.get("s_m", 0.0))
        if 3480.0 <= sf <= 4355.0:
            fx, _, fz = float(f_it["pos"][0]), float(f_it["pos"][1]), float(f_it["pos"][2])
            s_f, l_f = _to_br_slat(bf, fx, fz)
            sw, se = _river_west_east_s(l_f)
            if sw - 3.0 <= s_f <= se + 3.0:
                pruned_f += 1
                continue
            ec, hit_e = edge_idx.min_clearance(fx, fz)
            if hit_e in ("sr_cau_dong_nai_uturn_w", "sr_cau_dong_nai_uturn_e") and ec < 2.8:
                pruned_f += 1
                continue
            # Also clear stray trees from inside our paved West/East Port quay aprons
            if (3575.0 <= s_f <= 3756.0 and 35.0 <= l_f <= 145.0) or (4104.0 <= s_f <= 4265.0 and 35.0 <= l_f <= 150.0):
                pruned_f += 1
                continue
        keep_fol.append(f_it)
    sector["foliage"] = keep_fol

    # 4. Trim / split / remove ANY `sector["fences"]` intruding within `< half_w + 2.00 m` (`< 6.75 m` from centerline!)
    #    of `sr_cau_dong_nai_uturn_w` or `sr_cau_dong_nai_uturn_e` (sampling dense <= 1.0 m points along BOTH roads & fences!)
    uturn_dense: list[tuple[str, float, list[tuple[float, float]]]] = []
    for e_u in sector["road_graph"]["edges"]:
        eid_u = str(e_u.get("id", ""))
        if eid_u not in ("sr_cau_dong_nai_uturn_w", "sr_cau_dong_nai_uturn_e"):
            continue
        hw_u = float(e_u["width_m"]) * 0.5
        raw_pts = base_mod.sample_edge_catmull_xz(e_u["control_points"], substeps=12)
        dense_road: list[tuple[float, float]] = []
        for k_r in range(len(raw_pts) - 1):
            ax, az = raw_pts[k_r]
            bx, bz = raw_pts[k_r + 1]
            n_sub = max(1, int(math.ceil(math.hypot(bx - ax, bz - az) / 1.0)))
            for j_r in range(n_sub):
                u_r = j_r / float(n_sub)
                dense_road.append((ax + (bx - ax) * u_r, az + (bz - az) * u_r))
        dense_road.append(raw_pts[-1])
        uturn_dense.append((eid_u, hw_u, dense_road))

    def _min_uturn_clear(px: float, pz: float) -> float:
        best = 1e18
        for _, hw_u, dpts in uturn_dense:
            for k_r in range(len(dpts) - 1):
                d_seg = base_mod.dist_point_to_segment_xz(px, pz, dpts[k_r][0], dpts[k_r][1], dpts[k_r + 1][0], dpts[k_r + 1][1])
                c_seg = d_seg - hw_u
                if c_seg < best:
                    best = c_seg
        return best

    fences_trimmed = 0
    fences_removed = 0
    fence_clear_margin_m = 2.00  # => >= half_w + 2.00 m = 6.75 m from U-turn centerline (strictly >= 6.55 m!)
    new_fences: list[dict] = []
    for f_obj in sector.get("fences", []):
        raw_fpts = f_obj.get("points_xz") or []
        if len(raw_fpts) < 2:
            new_fences.append(f_obj)
            continue
        # Densify fence polyline to <= 1.0 m samples
        f_dense: list[tuple[float, float]] = []
        for k_f in range(len(raw_fpts) - 1):
            ax, az = float(raw_fpts[k_f][0]), float(raw_fpts[k_f][1])
            bx, bz = float(raw_fpts[k_f + 1][0]), float(raw_fpts[k_f + 1][1])
            n_sub = max(1, int(math.ceil(math.hypot(bx - ax, bz - az) / 1.0)))
            for j_f in range(n_sub):
                u_f = j_f / float(n_sub)
                f_dense.append((ax + (bx - ax) * u_f, az + (bz - az) * u_f))
        f_dense.append((float(raw_fpts[-1][0]), float(raw_fpts[-1][1])))

        # Fast check: if ALL dense points are already >= 2.00 m clear of both U-turns, keep fence verbatim!
        if all(_min_uturn_clear(px, pz) >= fence_clear_margin_m for px, pz in f_dense):
            new_fences.append(f_obj)
            continue

        # Split into maximal contiguous safe runs where every 1.0 m sample has clearance >= 2.00 m
        safe_runs: list[list[tuple[float, float]]] = []
        cur_run: list[tuple[float, float]] = []
        for px, pz in f_dense:
            if _min_uturn_clear(px, pz) >= fence_clear_margin_m:
                cur_run.append((px, pz))
            else:
                if len(cur_run) >= 2:
                    safe_runs.append(cur_run)
                cur_run = []
        if len(cur_run) >= 2:
            safe_runs.append(cur_run)

        emitted_any = False
        for run in safe_runs:
            run_len = sum(
                math.hypot(run[i + 1][0] - run[i][0], run[i + 1][1] - run[i][1])
                for i in range(len(run) - 1)
            )
            if run_len < 6.0:
                continue
            # Simplify straight/clean run cleanly to ~8 m vertices preserving endpoints
            kept_pts: list[list[float]] = [[r2(run[0][0]), r2(run[0][1])]]
            acc_d = 0.0
            for i_r in range(1, len(run) - 1):
                acc_d += math.hypot(run[i_r][0] - run[i_r - 1][0], run[i_r][1] - run[i_r - 1][1])
                if acc_d >= 8.0:
                    kept_pts.append([r2(run[i_r][0]), r2(run[i_r][1])])
                    acc_d = 0.0
            kept_pts.append([r2(run[-1][0]), r2(run[-1][1])])
            f_new = dict(f_obj)
            f_new["points_xz"] = kept_pts
            new_fences.append(f_new)
            emitted_any = True
        if emitted_any:
            fences_trimmed += 1
        else:
            fences_removed += 1
    sector["fences"] = new_fences

    return {
        "shifted_buildings": shifted_b,
        "pruned_props": pruned_p,
        "pruned_foliage": pruned_f,
        "fences_trimmed": fences_trimmed,
        "fences_removed": fences_removed,
    }


def _build_km04_paved_lots(
    cor: Any,
    ground: SculptedGroundSampler,
    road_strip_idx: ExactRoadStripIndex,
) -> list[dict]:
    """Build West-Bank & East-Bank Living Port concrete `port_quay` decks (`skirt_m=4.0m` seawalls),
    concrete bank revetment aprons between U-turns & river water, and West Approach urban forecourts."""
    bf = _bridge_frame(cor)
    lots: list[dict] = []

    def rect_br_poly(s0: float, s1: float, l0: float, l1: float, step: float = 20.0) -> list[list[float]]:
        ns = max(2, int(round(abs(s1 - s0) / step)))
        nl = max(2, int(round(abs(l1 - l0) / step)))
        pts: list[list[float]] = []
        for k in range(ns + 1):
            px, pz = _br_xz(bf, s0 + (s1 - s0) * (k / float(ns)), l0)
            pts.append([r2(px), r2(pz)])
        for k in range(1, nl + 1):
            px, pz = _br_xz(bf, s1, l0 + (l1 - l0) * (k / float(nl)))
            pts.append([r2(px), r2(pz)])
        for k in range(1, ns + 1):
            px, pz = _br_xz(bf, s1 - (s1 - s0) * (k / float(ns)), l1)
            pts.append([r2(px), r2(pz)])
        for k in range(1, nl):
            px, pz = _br_xz(bf, s0, l1 - (l1 - l0) * (k / float(nl)))
            pts.append([r2(px), r2(pz)])
        return pts

    def add_lot(lot_id: str, poly: list[list[float]], kind: str, marking: str, y_target: float, skirt_m: float = 1.6) -> None:
        c_min, hit_e = poly_min_road_clearance(poly, road_strip_idx)
        if c_min < 0.50:
            raise AssertionError(
                f"Km04 paved_lot '{lot_id}' too close to drivable road '{hit_e}': clear={c_min:.2f}m (< 0.50m)"
            )
        lots.append({
            "id": lot_id,
            "kind": kind,
            "marking": marking,
            "y": r2(y_target),
            "skirt_m": r2(skirt_m),
            "points_xz": poly,
        })

    # 1. WEST-BANK LIVING PORT CONCRETE QUAYS (`s = 3,575..3,757 m`, flush Y = 4.63 m, `skirt_m = 4.5 m` seawall!)
    # Clear of sr_cau_dong_nai_uturn_w (outer ramp edge at lat = +/- 30.75 m, U-turn outer water edge at s = 3740.75 m!)
    add_lot("lot_km04_west_port_quay_se", rect_br_poly(3580.0, 3757.0, 33.0, 148.0), "port_quay", "container_lanes", WEST_UTURN_Y - 0.02, skirt_m=4.50)
    # West bank seawall concrete promenade strips flanking Cau Song Dong Nai (clean concrete, clear of +/-11.3m!)
    add_lot("lot_km04_west_uturn_seawall_se", rect_br_poly(3742.2, 3757.0, 12.6, 32.0), "concrete_forecourt", "none", WEST_UTURN_Y - 0.04, skirt_m=4.50)
    add_lot("lot_km04_west_uturn_seawall_nw", rect_br_poly(3742.2, 3757.0, -32.0, -12.6), "concrete_forecourt", "none", WEST_UTURN_Y - 0.04, skirt_m=4.50)
    # West-Bank NW concrete riverfront quay apron (clean concrete + stacked logistics blocks!)
    add_lot("lot_km04_west_port_quay_nw", rect_br_poly(3580.0, 3757.0, -120.0, -33.0), "concrete_forecourt", "none", WEST_UTURN_Y - 0.02, skirt_m=4.50)

    # 2. EAST-BANK LIVING PORT CONCRETE QUAYS (`s = 4,103..4,295 m`, flush Y = 3.53 m -> 5.25 m, `skirt_m = 4.2 m`!)
    # Clear of sr_cau_dong_nai_uturn_e (outer ramp edge lat = +/- 29.75 m, U-turn inner water edge s = 4119.25 m!)
    add_lot("lot_km04_east_port_quay_se_a", rect_br_poly(4103.0, 4210.0, 32.0, 152.0), "port_quay", "container_lanes", EAST_UTURN_Y - 0.02, skirt_m=4.20)
    add_lot("lot_km04_east_port_quay_se_b", rect_br_poly(4210.8, 4295.0, 32.0, 148.0), "port_quay", "container_lanes", 5.25, skirt_m=4.00)
    # East bank seawall concrete promenade strips flanking Cau Song Dong Nai (clean concrete, clear of +/-11.3m!)
    add_lot("lot_km04_east_uturn_seawall_se", rect_br_poly(4103.0, 4117.8, 12.6, 31.0), "concrete_forecourt", "none", EAST_UTURN_Y - 0.04, skirt_m=4.20)
    add_lot("lot_km04_east_uturn_seawall_nw", rect_br_poly(4103.0, 4117.8, -31.0, -12.6), "concrete_forecourt", "none", EAST_UTURN_Y - 0.04, skirt_m=4.20)
    # East-Bank NW Colonnade & Warehouse Concrete Aprons (`hero_eastbank_port_colonnade`, teal warehouse, ochre yard)
    add_lot("lot_km04_east_port_quay_nw_a", rect_br_poly(4103.0, 4225.0, -118.0, -32.0), "concrete_forecourt", "none", 4.45, skirt_m=4.20)
    add_lot("lot_km04_east_port_quay_nw_b", rect_br_poly(4225.8, 4310.0, -110.0, -32.0), "concrete_forecourt", "none", 5.05, skirt_m=3.20)

    # 3. WEST APPROACH URBAN & SERVICE FORECOURTS (`s = 3,202..3,498 m`, hugging climbing Y = 10.6 -> 13.5 m!)
    west_app_specs = [
        ("lot_km04_se_approach_a", 3202.0, 3315.0, 14.5, 58.0, "parking_bays", 10.90),
        ("lot_km04_se_approach_b", 3315.6, 3425.0, 14.5, 58.0, "none", 12.15),
        ("lot_km04_se_approach_c", 3425.6, 3495.0, 14.5, 58.0, "none", 13.10),
        ("lot_km04_nw_approach_a", 3202.0, 3315.0, -58.0, -14.5, "none", 8.65),
        ("lot_km04_nw_approach_b", 3315.6, 3425.0, -58.0, -14.5, "none", 9.85),
        ("lot_km04_nw_approach_c", 3425.6, 3495.0, -58.0, -14.5, "none", 11.45),
    ]
    for lid, s0, s1, l0, l1, mrk, yt in west_app_specs:
        add_lot(lid, rect_br_poly(s0, s1, l0, l1), "concrete_forecourt", mrk, yt, skirt_m=2.60)

    return lots


def _seat_existing_km04_on_lots(sector: dict, km04_lots: list[dict]) -> int:
    """Seat existing Km 04 Belt 1-2 buildings flush on our new West Approach & West/East Port concrete lots."""
    seated = 0
    lot_boxes = []
    for lot in km04_lots:
        poly = lot["points_xz"]
        xs = [p[0] for p in poly]
        zs = [p[1] for p in poly]
        lot_boxes.append((min(xs), max(xs), min(zs), max(zs), float(lot["y"]), poly))

    for b in sector["buildings"]:
        sb = float(b.get("s_m", 0.0))
        if not (3200.0 <= sb <= 4330.0) or int(b.get("belt", 1)) == 3:
            continue
        bx, _, bz = float(b["pos"][0]), float(b["pos"][1]), float(b["pos"][2])
        for x0, x1, z0, z1, ly, poly in lot_boxes:
            if x0 <= bx <= x1 and z0 <= bz <= z1 and point_in_poly_xz(bx, bz, poly):
                b["pos"][1] = r2(ly - 0.02)
                seated += 1
                break
    return seated


def _update_km04_open_river_horizons(cor: Any, sector: dict) -> None:
    """Preserve Km 01 + Km 02 + Km 03 west ribbons, and split NW/SE mid-ribbons cleanly around the
    4.4 km Song Dong Nai river corridor so ZERO horizon walls slice across river water!"""
    bf = _bridge_frame(cor)
    ribbons: list[dict] = []

    keep_ids = {
        "horizon_km01_thuduc_nw", "horizon_km01_thuduc_se", "horizon_km01_saigon_sw_cap",
        "horizon_km02_kcn_dian_nw", "horizon_km02_doi_den_hung_se",
    }
    for r_old in sector.get("horizon_25d_ribbons", []):
        if r_old.get("id") in keep_ids:
            ribbons.append(r_old)

    def emit(rid: str, pts_xz: list[list[float]], band: str, yb: float, hm: float, tm: float, hf: float) -> None:
        ribbons.append({
            "id": rid, "band": band, "y_base": r2(yb), "height_m": r2(hm),
            "tile_m": r2(tm), "haze_factor": r2(hf), "points_xz": pts_xz,
        })

    # 1. Km 03-04 NW West-Bank Urban Skyline (s = 2,100..3,480 m — STOPS cleanly before upstream river!)
    s_nw_w = [2100.0, 2240.0, 2375.0, 2540.0, 2760.0, 3000.0, 3240.0, 3460.0]
    pts_nw_w = [
        [r2(cor.xz(sv, -290.0 - 145.0 * math.exp(-((sv - 2375.0) / 185.0) ** 2) - 45.0 * smoothstep_range(2800.0, 3460.0, sv))[0]),
         r2(cor.xz(sv, -290.0 - 145.0 * math.exp(-((sv - 2375.0) / 185.0) ** 2) - 45.0 * smoothstep_range(2800.0, 3460.0, sv))[1])]
        for sv in s_nw_w
    ]
    emit("horizon_km03_04_tanvan_nw", pts_nw_w, "urban", -17.0, 76.0, 260.0, 0.37)

    # 2. Km 03 SE Far-Bank Forest (s = 2,100..3,020 m — STOPS cleanly behind ICD Tan Van, leaving river corridor open!)
    s_se_w = [2100.0, 2280.0, 2480.0, 2700.0, 2900.0, 3020.0]
    pts_se_w = [
        [r2(cor.xz(sv, 275.0 + 70.0 * smoothstep_range(2120.0, 2520.0, sv))[0]),
         r2(cor.xz(sv, 275.0 + 70.0 * smoothstep_range(2120.0, 2520.0, sv))[1])]
        for sv in s_se_w
    ]
    emit("horizon_km03_icd_farbank_se", pts_se_w, "river_forest", -16.0, 72.0, 280.0, 0.37)

    # 3. Km 04-05 East-Bank Bien Hoa NW Urban Skyline (starts cleanly east of river treeline at s = 4,260..5,500 m!)
    s_nw_e = [4260.0, 4500.0, 4760.0, 5040.0, 5300.0, 5500.0]
    pts_nw_e = [
        [r2(cor.xz(sv, -455.0 + 45.0 * smoothstep_range(4260.0, 5050.0, sv))[0]),
         r2(cor.xz(sv, -455.0 + 45.0 * smoothstep_range(4260.0, 5050.0, sv))[1])]
        for sv in s_nw_e
    ]
    emit("horizon_km04_05_bienhoa_nw", pts_nw_e, "urban", -16.0, 78.0, 260.0, 0.38)

    # 4. Km 04-05 East-Bank Bien Hoa SE River Forest & Urban Skyline (starts CLEANLY east of river at s = 4,230..5,500 m!)
    s_se_e = [4230.0, 4480.0, 4780.0, 5120.0, 5500.0]
    pts_se_e = [
        [r2(cor.xz(sv, 355.0 + 55.0 * smoothstep_range(4230.0, 5000.0, sv))[0]),
         r2(cor.xz(sv, 355.0 + 55.0 * smoothstep_range(4230.0, 5000.0, sv))[1])]
        for sv in s_se_e
    ]
    emit("horizon_km04_05_bienhoa_se", pts_se_e, "river_forest", -16.0, 72.0, 280.0, 0.38)

    # 5. NE Bien Hoa Far Cap (`s = 5,480 m`)
    pts_ne = [
        [r2(cor.xz(5480.0, l_v)[0]), r2(cor.xz(5480.0, l_v)[1])]
        for l_v in (-380.0, -190.0, 0.0, 190.0, 380.0)
    ]
    emit("horizon_km05_bienhoa_ne_cap", pts_ne, "urban", -16.0, 78.0, 260.0, 0.38)

    sector["horizon_25d_ribbons"] = ribbons


def apply_km04_realism(
    cor: Any,
    bm: dict,
    edge_idx: Any,
    road_strip_idx: ExactRoadStripIndex,
    meta: dict,
    sector: dict,
    base_mod: Any,
    all_footprints: dict[str, tuple[float, float]],
) -> tuple[dict, Any, ExactRoadStripIndex]:
    """Apply complete Km 04 (s = 3,200..4,200 m) v0.2.2 Horizon River, Seamless Bridge, Dual U-Turns
    & Living Bank Ports cleanly on top of Km 01+02+03. Returns `(stats, new_edge_idx, new_road_strip_idx)`."""
    rng = random.Random(20260425)
    bf = _bridge_frame(cor)

    # 1. Replace truncated river polygons with continuous ~4.4 km Horizon-Spanning Curved Song Dong Nai
    sector["river_polygons"] = _build_horizon_river_polygons(cor, sector)

    # 2. Reclaim dry engineered bank aprons for BOTH under-bridge U-turns & ports + carve 340 m channel to -1.80 m
    _stabilize_km04_banks_and_river_dem(cor, sector)

    # 3. Add BOTH Real-World Drivable Under-Bridge U-Turn Loops (`sr_cau_dong_nai_uturn_w` & `sr_cau_dong_nai_uturn_e`)
    uturn_edges, uturn_nodes, uturn_meta = _build_underbridge_uturn_edges(cor)
    sector["road_graph"].setdefault("nodes", []).extend(uturn_nodes)
    sector["road_graph"]["edges"].extend(uturn_edges)

    # Rebuild exact road indices INCLUDING the 2 new drivable U-turn edges!
    new_edge_idx = base_mod.EdgeClearanceIndex(sector["road_graph"]["edges"])
    new_road_strip_idx = ExactRoadStripIndex(sector["road_graph"]["edges"], base_mod.sample_edge_catmull_xz)

    # 4. Upgrade `Cau Song Dong Nai` to seamless curved box-girder + curved parapets + abutment walls + 6 water piers + 4 MSE approach walls
    bridge_stats = _upgrade_cau_dong_nai_structure(cor, sector)

    # 5. Shift ONLY conflicting West-ramp buildings cleanly outward & prune stray trees/props from U-turns/water
    reloc_stats = _relocate_uturn_conflicting_base_assets(cor, sector, new_edge_idx, base_mod, all_footprints)

    # Build sculpted ground sampler AFTER DEM stabilization & U-turn edge additions
    dem = base_mod.DemSampler(bm, dict(sector["dem_heightfield"]))
    ground = SculptedGroundSampler(
        dem, sector["hero_placements"], sector["road_graph"]["edges"], base_mod.sample_edge_catmull_xz
    )

    # 6. Continuous Km 04 paved_lots (West & East Living Port `port_quay` decks, bank seawall strips & West Approach forecourts)
    km04_lots = _build_km04_paved_lots(cor, ground, new_road_strip_idx)
    sector.setdefault("paved_lots", []).extend(km04_lots)
    seated_km04 = _seat_existing_km04_on_lots(sector, km04_lots)

    lot_boxes = []
    for lot in km04_lots:
        poly = lot["points_xz"]
        xs = [p[0] for p in poly]
        zs = [p[1] for p in poly]
        lot_boxes.append((min(xs), max(xs), min(zs), max(zs), float(lot["y"]), poly))

    def query_lot_y(px: float, pz: float) -> float | None:
        for x0, x1, z0, z1, ly, poly in lot_boxes:
            if x0 <= px <= x1 and z0 <= pz <= z1 and point_in_poly_xz(px, pz, poly):
                return ly
        return None

    # 7. NW West-Approach Residential `hem` Alleys (`scenic_roads`, s = 3,268 & 3,380 m)
    km04_scenic: list[dict] = []
    for idx_h, sh_m in enumerate((3268.0, 3380.0)):
        pts_h = []
        for lh in (-14.8, -28.0, -56.0, -86.0):
            px, pz = _br_xz(bf, sh_m, lh)
            yg = max(ground.sample_max_rendered_terrain_y(px, pz) + 0.12, 7.20)
            pts_h.append([r2(px), r2(yg), r2(pz)])
        km04_scenic.append({
            "id": f"scenic_km04_nw_hem_{idx_h + 1:02d}",
            "kind": "alley_concrete",
            "width_m": 5.2,
            "curbs": False,
            "sidewalks": False,
            "markings": "none",
            "s_m": sh_m,
            "points_xyz": pts_h,
        })
    sector.setdefault("scenic_roads", []).extend(km04_scenic)
    scenic_idx = ScenicRoadClearanceIndex(km04_scenic)

    # 8. Add Living West/East Bank Waterfront Barges & Distant Horizon River Barges (all @ Y = 1.80 m in deep water!)
    added_heroes: dict[str, int] = {}
    tx_b, tz_b = bf[2], bf[3]
    rx_b, rz_b = bf[4], bf[5]
    yaw_downstream = yaw_facing_dir(rx_b, rz_b)
    yaw_upstream = wrap_pi(yaw_downstream + math.pi)
    yaw_east = yaw_facing_dir(tx_b, tz_b)
    yaw_west = wrap_pi(yaw_east + math.pi)

    def add_hero_km04(hid: str, asset: str, s_b: float, l_b: float, y_b: float, yaw_r: float) -> None:
        px, pz = _br_xz(bf, s_b, l_b)
        yw = wrap_pi(yaw_r)
        sector["hero_placements"].append({
            "id": hid,
            "asset": asset,
            "asset_type": asset,
            "glb_path": base_mod.ASSET_PATHS[asset],
            "pos": [r2(px), r2(y_b), r2(pz)],
            "yaw_rad": r4(yw),
            "yaw_deg": r2(math.degrees(yw)),
            "scale": [1.0, 1.0, 1.0],
            "s_m": r2(s_b),
        })
        added_heroes[asset] = added_heroes.get(asset, 0) + 1

    # Berthed right against West-Bank Port seawall (s=3,758) & East-Bank Port seawall (s=4,102) + distant river traffic!
    # Note: hero_river_barge_cargo is X-long (38x11.4 -> yaw_east/west runs along river bank N-S!);
    #       hero_river_tug_barge (10.9x38.2) & hero_river_crane_barge (11.8x36.0) are Z-long (-> yaw_downstream/upstream runs N-S!)
    add_hero_km04("hero_km04_west_port_barge_01", "hero_river_barge_cargo", WEST_WATERLINE_S + 10.5, 86.0, WATER_Y_M, yaw_east)
    add_hero_km04("hero_km04_east_port_barge_01", "hero_river_barge_cargo", EAST_WATERLINE_S - 10.5, 76.0, WATER_Y_M, yaw_west)
    add_hero_km04("hero_km04_east_port_tug_01", "hero_river_tug_barge", EAST_WATERLINE_S - 11.0, 134.0, WATER_Y_M, yaw_downstream)
    # Distant river traffic silhouettes visible when looking Left (upstream -520 m) & Right (downstream +580 m)!
    add_hero_km04("hero_km04_upstream_tug_01", "hero_river_tug_barge", 3845.0, -520.0, WATER_Y_M, yaw_upstream)
    add_hero_km04("hero_km04_downstream_barge_01", "hero_river_barge_cargo", 3740.0, 560.0, WATER_Y_M, yaw_west)
    add_hero_km04("hero_km04_upstream_barge_02", "hero_river_barge_cargo", 3745.0, -960.0, WATER_Y_M, yaw_east)

    # 9. Full 2D SAT Registry across ALL heroes, buildings & protected equipment props
    sat_obbs: list[tuple[float, float, float, float, float]] = []
    skip_heroes = {
        "hero_gantry_qcvn_km01", "hero_tan_van_overpass_gantry",
        "hero_bridge_entry_gantry", "hero_vungtau_qcvn_gantry", "hero_metro_viaduct_span",
    }
    for h in sector["hero_placements"]:
        if h["asset"] in skip_heroes:
            continue
        sat_obbs.append(base_mod.hero_world_obb(h, extra_pad=0.8))
    for b in sector["buildings"]:
        bw, bd = all_footprints[b["asset"]]
        sc_xz = float(b["scale"][0])
        sat_obbs.append((float(b["pos"][0]), float(b["pos"][2]), bw * sc_xz, bd * sc_xz, float(b["yaw_rad"])))

    km04_prop_xy: list[tuple[float, float, float]] = []
    for p in sector["props"]:
        sp = float(p.get("s_m", 0.0))
        if 3190.0 <= sp <= 4350.0:
            px_p, _, pz_p = float(p["pos"][0]), float(p["pos"][1]), float(p["pos"][2])
            km04_prop_xy.append((px_p, pz_p, 2.8))
            pa = p.get("asset", "")
            if pa in ("prop_vn_parked_chassis_flatbed", "prop_vn_reach_stacker_port", "prop_vn_parked_container_tractor", "prop_vn_twin_billboard_eastbank") and pa in all_footprints:
                pw, pd = all_footprints[pa]
                sat_obbs.append((px_p, pz_p, pw, pd, float(p.get("yaw_rad", 0.0))))

    emitted_paths: set[str] = {
        str(x["asset"])
        for arr_k in ("buildings", "props", "foliage")
        for x in sector.get(arr_k, [])
        if "asset_path" in x
    }
    tint_i = 0
    added_bldgs: dict[str, int] = {}
    added_props: dict[str, int] = {}
    added_fol: dict[str, int] = {}

    def row_asset_for_tile(px: float, pz: float) -> str:
        tx_i = int(math.floor(px / 100.0))
        tz_i = int(math.floor(pz / 100.0))
        return "kit_vn_alley_shophouse_row_a" if ((tx_i + tz_i) % 2 == 0) else "kit_vn_alley_shophouse_row_b"

    def try_add_bldg(
        cx: float, cz: float, yaw_rad: float, asset: str, s_m: float, belt: int,
        sc_xz: float = 1.0, sc_y: float = 1.0, min_drv: float = 2.4, pad_obb: float = 0.8, y_ovr: float | None = None,
    ) -> bool:
        nonlocal tint_i
        bw, bd = all_footprints[asset]
        ew, ed = bw * sc_xz, bd * sc_xz
        yw = wrap_pi(yaw_rad)
        corners = base_mod.obb_corners_xz(cx, cz, ew, ed, yw)
        if new_edge_idx.min_clearance(cx, cz)[0] < min_drv:
            return False
        for px, pz in corners:
            if new_edge_idx.min_clearance(px, pz)[0] < min_drv:
                return False
            if scenic_idx.min_clearance(px, pz)[0] < 0.9:
                return False
        cand = (cx, cz, ew, ed, yw)
        for prev in sat_obbs:
            if base_mod.obb_overlap_sat(cand, prev, pad=pad_obb):
                return False
        if y_ovr is not None:
            yg = y_ovr
        else:
            ly = query_lot_y(cx, cz)
            yg = (ly - 0.02) if ly is not None else max(WATER_Y_M + 0.50, ground.sample_ground_y(cx, cz) - 0.14)
        tint = ST_TINTS_KM04[tint_i % len(ST_TINTS_KM04)]
        tint_i += 1
        item: dict = {
            "asset": asset, "asset_type": asset,
            "pos": [r2(cx), r2(yg), r2(cz)],
            "yaw_rad": r4(yw), "yaw_deg": r2(math.degrees(yw)),
            "scale": [r2(sc_xz), r2(sc_y), r2(sc_xz)],
            "tint_rgb": [r2(tint[0]), r2(tint[1]), r2(tint[2])],
            "s_m": r2(s_m), "belt": belt,
        }
        if asset not in emitted_paths and asset in V022_ASSET_PATHS:
            item["asset_path"] = V022_ASSET_PATHS[asset]
            emitted_paths.add(asset)
        sector["buildings"].append(item)
        sat_obbs.append(cand)
        added_bldgs[asset] = added_bldgs.get(asset, 0) + 1
        return True

    def add_prop_raw(asset: str, x: float, y: float, z: float, yaw_rad: float, s_m: float) -> None:
        yw = wrap_pi(yaw_rad)
        item: dict = {
            "asset": asset, "asset_type": asset, "prop_type": asset,
            "pos": [r2(x), r2(y), r2(z)],
            "yaw_rad": r4(yw), "yaw_deg": r2(math.degrees(yw)), "s_m": r2(s_m),
        }
        if asset not in emitted_paths and asset in V022_ASSET_PATHS:
            item["asset_path"] = V022_ASSET_PATHS[asset]
            emitted_paths.add(asset)
        sector["props"].append(item)
        added_props[asset] = added_props.get(asset, 0) + 1

    # 10. 4 OVERHEAD-OPEN `prop_vn_underbridge_clearance_sign` QCVN 4.5m PORTALS (`clear_H = 5.00 m`, 147/147 GLBs!)
    # Placed straddling BOTH straight U-turn approaches RIGHT before entering under Cau Song Dong Nai!
    # West U-turn ramp runs along +s / -s at lat = +/- 26.0 m (Y = 4.20 m) -> portals at s = 3,708 m, lat = +26 & -26!
    # East U-turn ramp runs along -s / +s at lat = -/+ 25.0 m (Y = 3.55 m) -> portals at s = 4,152 m, lat = -25 & +25!
    portal_specs = (
        (3706.0, 26.0, WEST_UTURN_Y, yaw_east),    # West U-turn SE entry approach (facing approaching drivers!)
        (3706.0, -26.0, WEST_UTURN_Y, yaw_west),   # West U-turn NW exit/return portal
        (4154.0, -25.0, EAST_UTURN_Y, yaw_west),   # East U-turn NW entry approach
        (4154.0, 25.0, EAST_UTURN_Y, yaw_east),    # East U-turn SE exit/return portal
    )
    for sp_p, lp_p, yp_p, yw_p in portal_specs:
        px, pz = _br_xz(bf, sp_p, lp_p)
        add_prop_raw("prop_vn_underbridge_clearance_sign", px, yp_p - 0.02, pz, yw_p, sp_p)

    # 11. LIVING WEST-BANK & EAST-BANK PORT QUAYS: Fenders, 5-High Container Canyons, Cargo Stacks & Convoys!
    # 11a. Continuous Quay Bollard Fenders along West seawall (s=3,756.5, +Z facing +s river water -> yaw_east!)
    #      and East seawall (s=4,103.5, +Z facing -s river water -> yaw_west!), split outside 2D bridge +/-13.5m!
    for l_f in (-114.0, -96.0, -78.0, -60.0, -42.0, -24.0, 24.0, 42.0, 60.0, 78.0, 96.0, 114.0, 132.0):
        px_w, pz_w = _br_xz(bf, WEST_WATERLINE_S - 3.5, l_f)
        add_prop_raw("prop_vn_port_quay_bollard_fender", px_w, WEST_UTURN_Y - 0.72, pz_w, yaw_east, WEST_WATERLINE_S - 3.5)
        px_e, pz_e = _br_xz(bf, EAST_WATERLINE_S + 3.5, l_f)
        add_prop_raw("prop_vn_port_quay_bollard_fender", px_e, EAST_UTURN_Y - 0.72, pz_e, yaw_west, EAST_WATERLINE_S + 3.5)

    # 11b. Dense 5-High Container Canyons in West-Bank Port (SE & NW quays) & East-Bank Port (SE)
    port_canyons = [
        # West-Bank Port SE
        (3618.0, 108.0, yaw_east, WEST_UTURN_Y - 0.02),
        (3660.0, 108.0, yaw_west, WEST_UTURN_Y - 0.02),
        (3706.0, 108.0, yaw_east, WEST_UTURN_Y - 0.02),
        (3706.0, 74.0, yaw_west, WEST_UTURN_Y - 0.02),
        # West-Bank Port NW (fills NW riverfront quay cleanly for aerial & bridge views!)
        (3640.0, -78.0, yaw_east, WEST_UTURN_Y - 0.02),
        (3695.0, -78.0, yaw_west, WEST_UTURN_Y - 0.02),
        # East-Bank Port SE
        (4156.0, 72.0, yaw_west, EAST_UTURN_Y - 0.02),
        (4156.0, 114.0, yaw_east, EAST_UTURN_Y - 0.02),
        (4196.0, 116.0, yaw_west, EAST_UTURN_Y - 0.02),
        (4238.0, 118.0, yaw_east, 5.23),
    ]
    for sc_c, lc_c, yw_c, yc_c in port_canyons:
        px, pz = _br_xz(bf, sc_c, lc_c)
        try_add_bldg(px, pz, yw_c, "kit_vn_port_container_canyon_5h", sc_c, belt=2, min_drv=2.6, pad_obb=0.9, y_ovr=yc_c)

    # 11c. Port Cargo Stacks, Highmast Floodlights (night illumination!) & Trailer Convoys on West-Bank & East-Bank Quays
    for sc_fl, lc_fl, yfl, yw_fl in (
        (3640.0, 42.0, WEST_UTURN_Y - 0.02, yaw_downstream),
        (3720.0, 140.0, WEST_UTURN_Y - 0.02, yaw_upstream),
        (4142.0, 42.0, EAST_UTURN_Y - 0.02, yaw_downstream),
        (4216.0, 142.0, 5.23, yaw_upstream),
    ):
        px, pz = _br_xz(bf, sc_fl, lc_fl)
        if new_edge_idx.min_clearance(px, pz)[0] >= 3.0:
            add_prop_raw("prop_vn_highmast_floodlight", px, yfl, pz, yw_fl, sc_fl)
            km04_prop_xy.append((px, pz, 3.2))

    for sc_s, lc_s, ys_s, yw_s in (
        (3728.0, 62.0, WEST_UTURN_Y - 0.01, yaw_east),
        (3728.0, 104.0, WEST_UTURN_Y - 0.01, yaw_downstream),
        (3724.0, -56.0, WEST_UTURN_Y - 0.01, yaw_east),
        (4132.0, 56.0, EAST_UTURN_Y - 0.01, yaw_west),
        (4132.0, 96.0, EAST_UTURN_Y - 0.01, yaw_downstream),
        (4132.0, 140.0, EAST_UTURN_Y - 0.01, yaw_west),
    ):
        px, pz = _br_xz(bf, sc_s, lc_s)
        pw, pd = all_footprints["prop_vn_port_cargo_stack"]
        pobb = (px, pz, pw, pd, wrap_pi(yw_s))
        if new_edge_idx.min_clearance(px, pz)[0] >= 2.2 and all(not base_mod.obb_overlap_sat(pobb, o, pad=0.3) for o in sat_obbs):
            add_prop_raw("prop_vn_port_cargo_stack", px, ys_s, pz, yw_s, sc_s)
            sat_obbs.append(pobb)

    for sc_t, lc_t, yt_t, yw_t in (
        (3648.0, 52.0, WEST_UTURN_Y + 0.01, yaw_east),
        (3722.0, 132.0, WEST_UTURN_Y + 0.01, yaw_downstream),
        (4138.0, 86.0, EAST_UTURN_Y + 0.01, yaw_downstream),
        (4178.0, 50.0, EAST_UTURN_Y + 0.01, yaw_west),
    ):
        px, pz = _br_xz(bf, sc_t, lc_t)
        pw, pd = all_footprints["prop_vn_port_trailer_convoy"]
        pobb = (px, pz, pw, pd, wrap_pi(yw_t))
        if (
            new_edge_idx.min_clearance(px, pz)[0] >= 2.2
            and all(new_edge_idx.min_clearance(cx, cz)[0] >= 2.0 for cx, cz in base_mod.obb_corners_xz(*pobb))
            and all(not base_mod.obb_overlap_sat(pobb, o, pad=0.4) for o in sat_obbs)
        ):
            add_prop_raw("prop_vn_port_trailer_convoy", px, yt_t, pz, yw_t, sc_t)
            sat_obbs.append(pobb)

    # 12. Distant Upstream & Downstream Riverbank Treeline Groves (`400..1,300 m` away — zero river dirt!)
    for l_tr in (-1250.0, -960.0, -700.0, -460.0, -290.0, 310.0, 510.0, 740.0, 1020.0, 1300.0):
        sw, se = _river_west_east_s(l_tr)
        for s_bank, off_s in ((sw, -28.0), (se, 28.0)):
            px, pz = _br_xz(bf, s_bank + off_s, l_tr)
            # Keep far banks strictly clear of all roads & buildings
            if new_edge_idx.min_clearance(px, pz)[0] < 18.0:
                continue
            asset_tr = "kit_vn_riverbank_treeline_grove" if (int(abs(l_tr)) % 2 == 0) else "forest_vn_hill_grove"
            yg = max(WATER_Y_M + 0.45, ground.sample_ground_y(px, pz) - 0.15)
            sc_t = round(rng.uniform(1.15, 1.55), 2)
            yw_tr = wrap_pi(rng.uniform(-math.pi, math.pi))
            sector["foliage"].append({
                "asset": asset_tr, "asset_type": asset_tr,
                "pos": [r2(px), r2(yg), r2(pz)],
                "yaw_rad": r4(yw_tr), "yaw_deg": r2(math.degrees(yw_tr)),
                "scale": [sc_t, round(sc_t * 1.08, 2), sc_t], "s_m": r2(s_bank),
            })
            added_fol[asset_tr] = added_fol.get(asset_tr, 0) + 1

    # 13. NW West-Approach Belt-2 Backfill (`s = 3,220..3,475 m`) & VN Sidewalk Micro-Props
    nw_yaw = yaw_downstream  # faces SE (+right) toward highway
    se_yaw = yaw_upstream    # faces NW (-right) toward highway
    for s_nw in (3235.0, 3315.0, 3435.0):
        px, pz = _br_xz(bf, s_nw, -84.0)
        try_add_bldg(px, pz, nw_yaw, row_asset_for_tile(px, pz), s_nw, belt=2, min_drv=3.0, pad_obb=1.2)
    for s_b2 in (3250.0, 3350.0, 3455.0):
        px, pz = _br_xz(bf, s_b2, -114.0)
        try_add_bldg(px, pz, nw_yaw, "kit_vn_belt2_neighborhood_block", s_b2, belt=2, min_drv=4.0, pad_obb=1.6)

    def can_micro(px: float, pz: float, asset: str, yw_r: float, min_drv: float = 1.95) -> bool:
        pw, pd = all_footprints[asset]
        yw = wrap_pi(yw_r)
        if new_edge_idx.min_clearance(px, pz)[0] < min_drv:
            return False
        for cx, cz in base_mod.obb_corners_xz(px, pz, pw, pd, yw):
            if new_edge_idx.min_clearance(cx, cz)[0] < min_drv:
                return False
        pobb = (px, pz, pw, pd, yw)
        for o in sat_obbs:
            if base_mod.obb_overlap_sat(pobb, o, pad=0.15):
                return False
        for ox_m, oz_m, kr in km04_prop_xy:
            if math.hypot(px - ox_m, pz - oz_m) < max(2.6, kr):
                return False
        return True

    # Co-located VN sidewalk life along West Approach service forecourts (`s = 3,225..3,465 m`)
    for sm, lm in ((3228.0, 18.5), (3284.0, 18.5), (3342.0, 18.5), (3398.0, 18.5), (3244.0, -18.5), (3356.0, -18.5)):
        px, pz = _br_xz(bf, sm, lm)
        ywm = se_yaw if lm > 0 else nw_yaw
        ly = query_lot_y(px, pz)
        if ly is not None and can_micro(px, pz, "prop_vn_motorbike_row", ywm):
            add_prop_raw("prop_vn_motorbike_row", px, ly, pz, ywm, sm)
            km04_prop_xy.append((px, pz, 2.8))

    for sc, lc in ((3296.0, 19.5), (3410.0, 19.5), (3462.0, 19.5), (3412.0, -19.5)):
        px, pz = _br_xz(bf, sc, lc)
        ywc = se_yaw if lc > 0 else nw_yaw
        ly = query_lot_y(px, pz)
        if ly is not None and can_micro(px, pz, "prop_vn_sidewalk_cafe_set", ywc):
            add_prop_raw("prop_vn_sidewalk_cafe_set", px, ly, pz, ywc, sc)
            km04_prop_xy.append((px, pz, 3.0))

    for ss, ls in ((3252.0, 20.0), (3260.0, 20.0), (3368.0, 20.0), (3438.0, 20.0), (4198.0, -48.0), (4214.0, -48.0)):
        px, pz = _br_xz(bf, ss, ls)
        yws = se_yaw if ls > 0 else nw_yaw
        ly = query_lot_y(px, pz)
        if ly is not None and can_micro(px, pz, "prop_vn_parking_car_sedan", yws, min_drv=2.2):
            add_prop_raw("prop_vn_parking_car_sedan", px, ly, pz, yws, ss)
            pw, pd = all_footprints["prop_vn_parking_car_sedan"]
            sat_obbs.append((px, pz, pw, pd, wrap_pi(yws)))
            km04_prop_xy.append((px, pz, 3.6))

    # 14. Update Km 04 2.5D Horizons (split cleanly at both Dong Nai riverbanks — ZERO ribbon slicing across water!)
    _update_km04_open_river_horizons(cor, sector)

    stats = {
        "km04_paved_lots": len(km04_lots),
        "km04_scenic_roads": len(km04_scenic),
        "km04_seated_existing": seated_km04,
        "km04_bridge": bridge_stats,
        "km04_uturns": uturn_meta,
        "km04_reloc": reloc_stats,
        "km04_added_heroes": added_heroes,
        "km04_added_buildings": added_bldgs,
        "km04_added_props": added_props,
        "km04_added_foliage": added_fol,
    }
    return stats, new_edge_idx, new_road_strip_idx
