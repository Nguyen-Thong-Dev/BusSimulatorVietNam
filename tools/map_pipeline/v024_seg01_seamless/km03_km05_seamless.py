"""Step 4 of v0.2.4 (Build 30): Km 03 (2.10-3.20 km) + Km 04 (3.20-4.20 km) + Km 05 (4.20-5.20 km)
Seamless Overhaul for seg_01_tphcm_bxmd (FULL 5.20 km corridor).

Completes the full-corridor seamless overhaul after km01_km02_seamless.py:
  1. Km 03 (2.10-3.20 km -- Nga Ba Tan Van DT.743, Tram Xang Nam Dong, Cang ICD Tan Van):
       - Replaces narrow overlapping connectors `conn_sh_r_2265`, `conn_sh_r_2360`, `conn_sh_r_2960`
         with flush 3D asphalt crossover `junction_aprons` (0 overlap, dy = 0.000 m).
       - Trims & bell-mouths `sr_dt743_tan_van_w` (+ NW mainline crossover), `apron_nam_dong_fuel_e`
         (preserving NAM_DONG_FUEL_POS = [1382.37, 3.02, -1889.48]), and `sr_icd_port_loop_e`.
       - Snaps adjacent eastern ICD quay boundaries flush (closing BUG-V022-P2-03), sets
         `flat_terrace: True` & `skirt_m >= 5.0` on all port quays / fuel yards, `False` on sloped lots.
  2. Km 04 (3.20-4.20 km -- Duong Dan Tay, Cau Song Dong Nai 453m, 2 U-Turn Loops, Bo Dong Bien Hoa):
       - Trims & merge-gores `song_hanh_right_e_ind` & `song_hanh_left_w_ind` ENDs outside `ml_xalo_km04_west`.
       - Trims & bell-mouths BOTH ends of `sr_cau_dong_nai_uturn_w` & `sr_cau_dong_nai_uturn_e`
         (0 overlap, dy = 0.000 m, preserving min_R >= 22 m, > 5.4 m headroom, 4 portals, >= 2.0 m fences).
       - Sets `flat_terrace: True` & `skirt_m >= 5.0` on all 10 riverfront quays/seawalls (flush seams),
         `flat_terrace: False` on sloped hillside approach lots; preserves all bridge flags.
  3. Km 05 (4.20-5.20 km -- Cau Vuot Nga Tu Vung Tau, 59m 360-Deg Roundabout, QL.51 & Le Van Duyet,
     Bien Hoa Fuel/Rest & Turnaround):
       - Merges `sr_vungtau_roundabout_se` + `sr_vungtau_roundabout_nw` into ONE closed 360-deg ring
         `sr_vungtau_roundabout_ring` (deg = 0, 15, ..., 360, R = 23.0 m, w = 13.0 m, exact Y = 6.20 m,
         preserving UNDERPASS_MID_POS = [3465.54, 6.20, -2907.29]).
       - Splits `sr_vungtau_ground_se` & `sr_vungtau_ground_nw` around the ring into `*_in` & `*_out`,
         trims all 4 mainline joins (fixing 1.60 m & 0.72 m cliffs!) and connects ALL 6 roundabout
         spokes (`se_in`, `se_out`, `nw_in`, `nw_out`, `QL.51`, `Le Van Duyet`) via smooth curved
         bell-mouth `junction_aprons` at exact Y = 6.20 m.
       - Trims & grade-locks `apron_bienhoa_fuel_e` (preserving BIEN_HOA_FUEL_POS = [3682.95, 8.70, -3079.14]),
         `apron_bienhoa_rest_e` (preserving BIEN_HOA_REST_POS = [3727.16, 9.05, -3119.71] and exact
         0.000 m sequential join), and `km05_turnaround_loop` (preserving min_R >= 20.5 m & n_ml_5200).
       - Sets `flat_terrace: True` on Vung Tau 4-corner plazas & Bien Hoa fuel/rest aprons, `False` on sloped lots.
  4. Full Km 03-05 scenic road & entity re-seating onto the final full-corridor Unified Surface Field
     (skipping elevated/bridge/water/seawall/bollard/portal/canopy items) + full 5.20 km overlap audit.
"""

from __future__ import annotations

import math
from typing import Any

from .junction_builder import (
    audit_road_overlaps,
    build_bell_mouth_apron,
    build_crossover_apron,
    build_parallel_apron_splice,
    trim_branch_against_parent,
)
from .km01_km02_seamless import (
    KM01_KM02_S_MAX,
    _lift_interior_fillet_verts_above_ground,
    _poly2_overlap,
    _update_node_pos,
    _verify_drivable_poi,
)
from .unified_ground import (
    UnifiedSurfaceSampler,
    _r2,
    _smoothstep,
    reseat_entities_in_s_range,
)

KM05_S_MAX = 5600.0
ROUNDABOUT_S = 4813.0
ROUNDABOUT_R = 23.0
ROUNDABOUT_W = 13.0
ROUNDABOUT_Y = 6.20

# Narrow-gap SE connectors in Km 03 replaced cleanly by flush 3D crossover aprons
REPLACED_KM03_CONNECTORS: tuple[tuple[str, float, float], ...] = (
    ("conn_sh_r_2265", 2248.0, 2284.0),
    ("conn_sh_r_2360", 2350.0, 2372.0),
    ("conn_sh_r_2960", 2948.0, 2972.0),
)

REPLACED_KM03_NODE_IDS: frozenset[str] = frozenset({
    "n_slip_tv_in", "n_slip_tv_out",
    "n_conn_r2360_e", "n_conn_r2360_w",
    "n_conn_r2960_e", "n_conn_r2960_w",
})

# True flat level port quays, riverfront seawalls, fuel bays & Vung Tau corner plazas in Km 03-05
FLAT_TERRACE_LOT_IDS_KM03_KM05: frozenset[str] = frozenset({
    # Km 03 ICD Port Quays & Nam Dong Fuel/Port Yards
    "lot_km03_port_quay_s1",
    "lot_km03_port_quay_c1",
    "lot_km03_port_quay_c2",
    "lot_km03_port_quay_n1",
    "lot_km03_port_quay_n2",
    "lot_km03_se_nam_dong_port_yard",
    "lot_km03_port_inner_s",
    "lot_km03_port_inner_m",
    "lot_km03_se_nam_dong_island",
    "lot_km03_se_nam_dong_service",
    # Km 04 West & East Riverfront Quays & Under-Bridge Seawalls
    "lot_km04_west_port_quay_se",
    "lot_km04_west_uturn_seawall_se",
    "lot_km04_west_uturn_seawall_nw",
    "lot_km04_west_port_quay_nw",
    "lot_km04_east_port_quay_se_a",
    "lot_km04_east_port_quay_se_b",
    "lot_km04_east_uturn_seawall_se",
    "lot_km04_east_uturn_seawall_nw",
    "lot_km04_east_port_quay_nw_a",
    "lot_km04_east_port_quay_nw_b",
    # Km 05 Vung Tau 4-Corner Plazas & Bien Hoa Fuel/Rest Aprons
    "lot_km05_vt_corner_sw_se",
    "lot_km05_vt_corner_sw_nw",
    "lot_km05_vt_corner_ne_nw",
    "lot_km05_vt_corner_ne_se_mall",
    "lot_km05_bienhoa_fuel_rear_apron",
    "lot_km05_bienhoa_rest_rear_apron",
})

# Riverfront port quays & seawalls that require deep skirts (skirt_m >= 5.0 m) for 100% solid water edges
DEEP_SKIRT_QUAY_LOT_IDS: frozenset[str] = frozenset({
    "lot_km03_port_quay_s1",
    "lot_km03_port_quay_c1",
    "lot_km03_port_quay_c2",
    "lot_km03_port_quay_n1",
    "lot_km03_port_quay_n2",
    "lot_km03_se_nam_dong_port_yard",
    "lot_km03_port_inner_s",
    "lot_km03_port_inner_m",
    "lot_km04_west_port_quay_se",
    "lot_km04_west_uturn_seawall_se",
    "lot_km04_west_uturn_seawall_nw",
    "lot_km04_west_port_quay_nw",
    "lot_km04_east_port_quay_se_a",
    "lot_km04_east_port_quay_se_b",
    "lot_km04_east_uturn_seawall_se",
    "lot_km04_east_uturn_seawall_nw",
    "lot_km04_east_port_quay_nw_a",
    "lot_km04_east_port_quay_nw_b",
})


def _r3(v: float) -> float:
    return round(float(v), 3)


def _is_km03_km05_lot(cor: Any, lot: dict) -> bool:
    lid = str(lot.get("id", ""))
    if any(k in lid for k in ("km03", "km04", "km05", "tanvan", "icd", "dongnai", "vungtau", "bienhoa", "nam_dong")):
        return True
    poly = lot.get("points_xz") or []
    if not poly:
        return False
    cx = sum(float(p[0]) for p in poly) / float(len(poly))
    cz = sum(float(p[1]) for p in poly) / float(len(poly))
    s_c, _ = cor.to_slat(cx, cz)
    return s_c > KM01_KM02_S_MAX + 5.0


def _snap_lot_slat_edges(
    cor: Any,
    lot: dict,
    s_snaps: dict[float, float] | None = None,
    lat_snaps: dict[float, float] | None = None,
    tol_m: float = 0.25,
) -> int:
    """Snap specific (s, lat) boundary edges of a corridor-aligned lot polygon to eliminate 0.6 m quay seams."""
    pts = lot.get("points_xz") or []
    snapped = 0
    for i, p in enumerate(pts):
        s_v, l_v = cor.to_slat(float(p[0]), float(p[1]))
        changed = False
        if s_snaps:
            for src_s, dst_s in s_snaps.items():
                if abs(s_v - src_s) <= tol_m:
                    s_v = dst_s
                    changed = True
                    break
        if lat_snaps:
            for src_l, dst_l in lat_snaps.items():
                if abs(l_v - src_l) <= tol_m:
                    l_v = dst_l
                    changed = True
                    break
        if changed:
            nx, nz = cor.xz(s_v, l_v)
            pts[i] = [_r2(nx), _r2(nz)]
            snapped += 1
    return snapped


def _snap_adjacent_quay_seams(cor: Any, paved_lots: list[dict]) -> int:
    """Eliminate 0.60-0.80 m inter-slab gaps on eastern ICD quays (BUG-V022-P2-03) and Km 04 seawalls."""
    lots_by_id = {str(l.get("id", "")): l for l in paved_lots}
    total_snapped = 0

    # Km 03 eastern ICD quays & Nam Dong port yard (zero-gap continuous concrete waterfront!)
    km03_s_rules: dict[str, dict[float, float]] = {
        "lot_km03_se_nam_dong_service": {2485.4: 2486.0},
        "lot_km03_se_nam_dong_port_yard": {2515.4: 2516.0},
        "lot_km03_port_quay_c1": {2618.6: 2618.0},
        "lot_km03_port_quay_c2": {2708.6: 2708.0},
        "lot_km03_port_quay_n1": {2798.6: 2798.0},
        "lot_km03_port_quay_n2": {2874.6: 2874.0},
        "lot_km03_port_inner_m": {2680.6: 2680.0},
    }
    for lid, s_map in km03_s_rules.items():
        if lid in lots_by_id:
            total_snapped += _snap_lot_slat_edges(cor, lots_by_id[lid], s_snaps=s_map)

    # Km 04 riverfront quays & seawalls (zero-gap concrete river edges!)
    km04_rules: dict[str, tuple[dict[float, float] | None, dict[float, float] | None]] = {
        "lot_km04_west_uturn_seawall_se": (None, {32.0: 33.0}),
        "lot_km04_west_uturn_seawall_nw": (None, {-32.0: -33.0}),
        "lot_km04_east_uturn_seawall_se": (None, {31.0: 32.0}),
        "lot_km04_east_uturn_seawall_nw": (None, {-31.0: -32.0}),
        "lot_km04_east_port_quay_se_b": ({4210.8: 4210.0}, None),
        "lot_km04_east_port_quay_nw_b": ({4225.8: 4225.0}, None),
    }
    for lid, (s_map, l_map) in km04_rules.items():
        if lid in lots_by_id:
            total_snapped += _snap_lot_slat_edges(cor, lots_by_id[lid], s_snaps=s_map, lat_snaps=l_map)

    return total_snapped


def _build_roundabout_ring_edge(cor: Any) -> dict:
    """Build ONE closed 360-deg roundabout ring edge `sr_vungtau_roundabout_ring` at exact Y = 6.20 m."""
    cps: list[list[float]] = []
    for deg in range(0, 361, 15):
        rad = math.radians(deg)
        s_pt = ROUNDABOUT_S - ROUNDABOUT_R * math.cos(rad)
        lat_pt = ROUNDABOUT_R * math.sin(rad)
        x, z = cor.xz(s_pt, lat_pt)
        cps.append([_r3(x), _r3(ROUNDABOUT_Y), _r3(z), 0.0])
    # Exact closure: last CP identical to first CP
    cps[-1] = list(cps[0])
    return {
        "id": "sr_vungtau_roundabout_ring",
        "from": "n_vt_ring_sw",
        "to": "n_vt_ring_sw",
        "profile": "turnaround_loop",
        "width_m": ROUNDABOUT_W,
        "lanes": 3,
        "speed_limit_kmh": 40,
        "zone_id": "cau_vuot_vung_tau",
        "bridge": False,
        "is_mainline": False,
        "sidewalk_side": "none",
        "outer_shoulder": "brick",
        "control_points": cps,
    }


def _split_vungtau_ground_bypass(cor: Any, orig_edge: dict, side_sign: float) -> tuple[dict, dict]:
    """Split `sr_vungtau_ground_{se|nw}` cleanly around the 59m roundabout into `*_in` & `*_out`.

    Preserves exact s = 4465..4730 (in) and s = 4910..5012 (out) approach geometry while routing
    smoothly into/out of the circular ring at deg = 50 / 130 (SE) and 310 / 230 (NW) at exact Y = 6.20 m!
    """
    orig_cps = orig_edge["control_points"]
    tag = "se" if side_sign > 0.0 else "nw"
    sw_side = "right" if side_sign > 0.0 else "left"

    def _pt(s_v: float, lat_abs: float, y_v: float = ROUNDABOUT_Y) -> list[float]:
        x, z = cor.xz(s_v, side_sign * lat_abs)
        return [_r3(x), _r3(y_v), _r3(z), 0.0]

    # Incoming leg (s = 4465 -> ring mouth @ deg ~ 50 / 310, R = 23 m)
    in_cps = [list(c) for c in orig_cps[:11]]  # s = 4465 .. 4730
    in_cps.extend([
        _pt(4760.0, 18.50),
        _pt(4782.0, 18.30),
        _pt(4797.5, 17.60),  # inside ring centerline (s=4798.2, lat=17.6) for crisp trim_branch_against_parent!
    ])

    # Outgoing leg (ring mouth @ deg ~ 130 / 230 -> s = 5012)
    out_cps = [
        _pt(4828.5, 17.60),  # inside ring centerline (s=4827.8, lat=17.6) for crisp trim_branch_against_parent!
        _pt(4844.0, 18.30),
        _pt(4866.0, 18.50),
        _pt(4888.0, 18.50),
    ]
    out_cps.extend([list(c) for c in orig_cps[16:]])  # s = 4910 .. 5012

    base_meta = {
        "profile": str(orig_edge.get("profile", "frontage_2lane")),
        "width_m": float(orig_edge.get("width_m", 8.0)),
        "lanes": int(orig_edge.get("lanes", 2)),
        "speed_limit_kmh": int(orig_edge.get("speed_limit_kmh", orig_edge.get("speed_limit_kph", 50))),
        "zone_id": str(orig_edge.get("zone_id", "cau_vuot_vung_tau")),
        "bridge": False,
        "is_mainline": False,
        "sidewalk_side": sw_side,
        "outer_shoulder": str(orig_edge.get("outer_shoulder", "brick")),
    }
    edge_in = dict(base_meta, id=f"sr_vungtau_ground_{tag}_in", **{"from": f"n_vt_{tag}_in", "to": f"n_vt_ring_{tag}_in"}, control_points=in_cps)
    edge_out = dict(base_meta, id=f"sr_vungtau_ground_{tag}_out", **{"from": f"n_vt_ring_{tag}_out", "to": f"n_vt_{tag}_out"}, control_points=out_cps)
    return edge_in, edge_out


def _grade_km03_km05_dem_artifacts(cor: Any, sector_payload: dict) -> dict:
    """Fix localized raw-SRTM non-river noise pits in Km 05 off-corridor NW Le Van Duyet suburbs
    (s = 4700..4900, lat = -420..-290 where raw Terrarium drops to -3.10 m inside urban blocks)
    without disturbing any river polygon or main corridor DEM!"""
    dh = sector_payload["dem_heightfield"]
    nx, nz = int(dh["nx"]), int(dh["nz"])
    x_min, x_max = float(dh["x_min"]), float(dh["x_max"])
    z_min, z_max = float(dh["z_min"]), float(dh["z_max"])
    rows = dh["rows_s_to_n"]
    lvd_pit_cells = 0

    for iz in range(nz):
        z = z_max - (z_max - z_min) * (iz / float(nz - 1))
        if z > -2980.0 or z < -3420.0:
            continue
        row = rows[iz]
        for ix in range(nx):
            x = x_min + (x_max - x_min) * (ix / float(nx - 1))
            if x < 3050.0 or x > 3460.0:
                continue
            s_c, lat_c = cor.to_slat(x, z)
            if 4700.0 <= s_c <= 4920.0 and -420.0 <= lat_c <= -260.0:
                w_s = min(_smoothstep(4700.0, 4745.0, s_c), 1.0 - _smoothstep(4875.0, 4920.0, s_c))
                w_l = min(_smoothstep(-420.0, -385.0, lat_c), 1.0 - _smoothstep(-290.0, -260.0, lat_c))
                w = w_s * w_l
                if w > 1e-4:
                    h = float(row[ix])
                    floor_y = 2.05
                    if h < floor_y:
                        row[ix] = _r2(h + (floor_y - h) * w)
                        lvd_pit_cells += 1

    return {"lvd_nw_pit_cells": lvd_pit_cells}


def _reseat_km03_km05_scenic_roads(
    cor: Any,
    sector_payload: dict,
    pre_sampler: UnifiedSurfaceSampler,
) -> int:
    """Re-seat Km 03-05 scenic_roads smoothly onto the graded base terrain:
      - Preserves flat port quay lanes (`scenic_km03_port_*`) sitting directly on flat quays.
      - Smoothly grades arterial boulevard extensions (`scenic_km03_dt743_ext`,
        `scenic_km05_ql51_se_blvd`, `scenic_km05_levanduyet_nw_blvd`) from their exact drivable
        mouth elevation onto base_terrain_y + 0.06 m over 65 m (eliminating +4.2 m levee cliffs!).
      - Smoothly grades hem alleys from curbside mouth onto base_terrain_y + 0.06 m and seats
        back-street collectors cleanly on base_terrain_y + 0.06 m.
    """
    reseated = 0
    for sr in sector_payload.get("scenic_roads") or []:
        pts = sr.get("points_xyz") or []
        if len(pts) < 2:
            continue
        s_avg = sum(cor.to_slat(float(p[0]), float(p[2]))[0] for p in pts) / float(len(pts))
        if s_avg <= KM01_KM02_S_MAX + 5.0:
            continue
        sid = str(sr.get("id", ""))
        # Keep flat ICD port quay lanes locked flush onto their flat_terrace quay slabs!
        if "port_lane" in sid or "port_quay" in sid:
            continue

        is_alley = ("hem_" in sid) or (str(sr.get("kind", "")).lower() == "alley_concrete")
        is_blvd_ext = ("_ext" in sid) or ("_blvd" in sid)

        # Determine which endpoint of a boulevard/alley touches the corridor (smaller |lat|)
        lat_start = abs(cor.to_slat(float(pts[0][0]), float(pts[0][2]))[1])
        lat_end = abs(cor.to_slat(float(pts[-1][0]), float(pts[-1][2]))[1])
        mouth_at_end = lat_end < lat_start
        work_pts = list(reversed(pts)) if mouth_at_end else list(pts)

        cum = [0.0]
        for i in range(1, len(work_pts)):
            cum.append(
                cum[-1] + math.hypot(
                    float(work_pts[i][0]) - float(work_pts[i - 1][0]),
                    float(work_pts[i][2]) - float(work_pts[i - 1][2]),
                )
            )

        y_mouth = float(work_pts[0][1])
        ys: list[float] = []
        for i, p in enumerate(work_pts):
            px, pz = float(p[0]), float(p[2])
            by = pre_sampler.sample_base_terrain_y(px, pz)
            if is_blvd_ext:
                blend = _smoothstep(0.0, 68.0, cum[i])
                ys.append(y_mouth * (1.0 - blend) + (by + 0.06) * blend)
            elif is_alley:
                if i == 0:
                    ys.append(y_mouth)
                else:
                    blend = _smoothstep(0.0, 26.0, cum[i])
                    ys.append(y_mouth * (1.0 - blend) + (by + 0.06) * blend)
            else:
                ys.append(by + 0.06)

        # 2-pass gentle vertical smoothing while keeping locked mouth endpoint exact
        lock_n = 1 if (is_blvd_ext or is_alley) else 0
        if len(ys) >= 3:
            for _ in range(2):
                nxt = list(ys)
                for i in range(max(1, lock_n), len(ys) - 1):
                    nxt[i] = 0.25 * ys[i - 1] + 0.50 * ys[i] + 0.25 * ys[i + 1]
                ys = nxt

        if mouth_at_end:
            ys = list(reversed(ys))
        for i, yv in enumerate(ys):
            pts[i][1] = _r2(yv)
        reseated += 1
    return reseated


def apply_km03_km05_seamless(
    cor: Any,
    sector_payload: dict,
    all_footprints: dict[str, tuple[float, float]],
    base_mod: Any,
) -> dict:
    """Apply Step 4 v0.2.4 Seamless Overhaul across Km 03, Km 04 & Km 05 (FULL 5.20 km corridor)."""
    del base_mod
    rg = sector_payload["road_graph"]
    edges: list[dict] = rg["edges"]
    nodes: list[dict] = rg["nodes"]
    edges_by_id: dict[str, dict] = {str(e["id"]): e for e in edges}
    nodes_by_id: dict[str, dict] = {str(n["id"]): n for n in nodes}

    ml_west = edges_by_id["ml_xalo_km04_west"]
    ml_east = edges_by_id["ml_xalo_km05_east"]
    ml_kcn = edges_by_id["ml_ql1a_kcn_bienhoa"]
    sh_r_ind = edges_by_id["song_hanh_right_e_ind"]
    sh_l_ind = edges_by_id["song_hanh_left_w_ind"]

    aprons: list[dict] = list(sector_payload.get("junction_aprons") or [])
    aprons_before = len(aprons)
    trim_log: list[dict] = []

    # ==================================================================
    # 1. KM 03 (2.10 - 3.20 km): Nga Ba Tan Van, Nam Dong Fuel, ICD Port
    # ==================================================================

    # 1a. Replace narrow overlapping SE connectors (conn_sh_r_2265, 2360, 2960) with flush 3D crossover aprons
    replaced_km03_ids = {cid for cid, _, _ in REPLACED_KM03_CONNECTORS}
    for cid, s0, s1 in REPLACED_KM03_CONNECTORS:
        aprons.append(build_crossover_apron(
            f"apron_{cid}", ml_west, sh_r_ind,
            s_start_a=s0, s_end_a=s1, side_a=1.0, side_b=-1.0, material="asphalt", emit_markings=True,
        ))
    edges = [e for e in edges if str(e["id"]) not in replaced_km03_ids]
    nodes = [n for n in nodes if str(n["id"]) not in REPLACED_KM03_NODE_IDS]
    rg["edges"] = edges
    rg["nodes"] = nodes
    edges_by_id = {str(e["id"]): e for e in edges}
    nodes_by_id = {str(n["id"]): n for n in nodes}

    # 1b. sr_dt743_tan_van_w (START -> song_hanh_left_w_ind @ 82 deg, s = 2360 m) + JCT_5 NW crossover
    e_dt743 = edges_by_id["sr_dt743_tan_van_w"]
    att_dt743 = trim_branch_against_parent(
        e_dt743, sh_l_ind, "start",
        setback_m=0.20, match_grade_dist_m=32.0, extra_mouth_setback_m=3.2,
    )
    _update_node_pos(nodes_by_id, "n_jct_dt743_tv", e_dt743["control_points"][0])
    # song_hanh_left_w_ind starts at corridor s=680 -> corridor [2350..2380] = s_local [1670..1700]
    aprons.append(build_bell_mouth_apron(
        "apron_sr_dt743_tan_van_w_start", sh_l_ind, att_dt743,
        radius_m=6.0, material="asphalt", emit_curbs=True, sidewalk_w=2.2, gravel=True,
        snap_parent_step_m=5.0, s_min_clamp=1670.0, s_max_clamp=1700.0, emit_yield_marking=True,
    ))
    aprons.append(build_crossover_apron(
        "apron_jct5_xalo_sh_l", ml_west, sh_l_ind,
        s_start_a=2348.0, s_end_a=2374.0, side_a=-1.0, side_b=1.0, material="asphalt", emit_markings=True,
    ))
    trim_log.append({"edge": "sr_dt743_tan_van_w", "end": "start", "dy_fixed": round(att_dt743["dy_fixed"], 4)})

    # 1c. apron_nam_dong_fuel_e (START & END -> song_hanh_right_e_ind, preserving NAM_DONG_FUEL_POS @ Y=3.02!)
    e_nd = edges_by_id["apron_nam_dong_fuel_e"]
    nd_aprons, att_nd_in, att_nd_out = build_parallel_apron_splice(
        "apron_nam_dong_fuel", sh_r_ind, e_nd,
        material="yard_concrete", setback_m=0.20, match_grade_dist_m=20.0,
        entry_flare_m=13.0, exit_flare_m=13.0, emit_curbs=False,
        s_in_clamp=(1700.0, 1749.0), s_out_clamp=(1781.0, 1835.0),
    )
    _update_node_pos(nodes_by_id, "n_nd_fuel_in", e_nd["control_points"][0])
    _update_node_pos(nodes_by_id, "n_nd_fuel_out", e_nd["control_points"][-1])
    aprons.extend(nd_aprons)
    trim_log.append({
        "edge": "apron_nam_dong_fuel_e", "end": "both",
        "dy_in": round(att_nd_in["dy_fixed"], 4), "dy_out": round(att_nd_out["dy_fixed"], 4),
    })

    # 1d. sr_icd_port_loop_e (START & END -> song_hanh_right_e_ind, s = 2520..2960 m)
    e_icd = edges_by_id["sr_icd_port_loop_e"]
    icd_aprons, att_icd_in, att_icd_out = build_parallel_apron_splice(
        "apron_sr_icd_port_loop", sh_r_ind, e_icd,
        material="asphalt", setback_m=0.20, match_grade_dist_m=28.0,
        entry_flare_m=12.0, exit_flare_m=12.0, emit_curbs=False,
        s_in_clamp=(1838.0, 1878.0), s_out_clamp=(2258.0, 2294.0),
        extra_out_setback_m=1.8,
    )
    _update_node_pos(nodes_by_id, "n_icd_port_in", e_icd["control_points"][0])
    _update_node_pos(nodes_by_id, "n_icd_port_out", e_icd["control_points"][-1])
    aprons.extend(icd_aprons)
    trim_log.append({
        "edge": "sr_icd_port_loop_e", "end": "both",
        "dy_in": round(att_icd_in["dy_fixed"], 4), "dy_out": round(att_icd_out["dy_fixed"], 4),
    })

    # ==================================================================
    # 2. KM 04 (3.20 - 4.20 km): Song Hanh Merges & Dong Nai Bridge U-Turns
    # ==================================================================

    # 2a. song_hanh_right_e_ind END & song_hanh_left_w_ind END -> ml_xalo_km04_west (s = 3122..3160 m)
    att_shr_end = trim_branch_against_parent(
        sh_r_ind, ml_west, "end",
        setback_m=0.20, match_grade_dist_m=28.0, extra_mouth_setback_m=0.0,
    )
    _update_node_pos(nodes_by_id, "n_sh_r_3160", sh_r_ind["control_points"][-1])
    aprons.append(build_bell_mouth_apron(
        "apron_sh_r_ind_merge_end", ml_west, att_shr_end,
        radius_m=12.0, span_back_m=8.0, span_fwd_m=22.0,
        material="asphalt", emit_curbs=False, snap_parent_step_m=0.0,
        s_min_clamp=3110.0, s_max_clamp=3182.0, emit_yield_marking=True,
    ))
    trim_log.append({"edge": "song_hanh_right_e_ind", "end": "end", "dy_fixed": round(att_shr_end["dy_fixed"], 4)})

    att_shl_end = trim_branch_against_parent(
        sh_l_ind, ml_west, "end",
        setback_m=0.20, match_grade_dist_m=28.0, extra_mouth_setback_m=0.0,
    )
    _update_node_pos(nodes_by_id, "n_sh_l_3160", sh_l_ind["control_points"][-1])
    aprons.append(build_bell_mouth_apron(
        "apron_sh_l_ind_merge_end", ml_west, att_shl_end,
        radius_m=12.0, span_back_m=8.0, span_fwd_m=22.0,
        material="asphalt", emit_curbs=False, snap_parent_step_m=0.0,
        s_min_clamp=3110.0, s_max_clamp=3182.0, emit_yield_marking=True,
    ))
    trim_log.append({"edge": "song_hanh_left_w_ind", "end": "end", "dy_fixed": round(att_shl_end["dy_fixed"], 4)})

    # 2b. sr_cau_dong_nai_uturn_w (BOTH ends -> ml_xalo_km04_west @ s = 3504..3562 m)
    e_utw = edges_by_id["sr_cau_dong_nai_uturn_w"]
    att_utw_in = trim_branch_against_parent(
        e_utw, ml_west, "start",
        setback_m=0.20, match_grade_dist_m=36.0, extra_mouth_setback_m=0.0,
    )
    att_utw_out = trim_branch_against_parent(
        e_utw, ml_west, "end",
        setback_m=0.20, match_grade_dist_m=36.0, extra_mouth_setback_m=0.0,
    )
    _update_node_pos(nodes_by_id, "n_uturn_w_in", e_utw["control_points"][0])
    _update_node_pos(nodes_by_id, "n_uturn_w_out", e_utw["control_points"][-1])
    aprons.append(build_bell_mouth_apron(
        "apron_uturn_w_in", ml_west, att_utw_in,
        radius_m=12.0, span_back_m=16.0, span_fwd_m=10.0,
        material="asphalt", emit_curbs=False, snap_parent_step_m=0.0,
        s_min_clamp=3498.0, s_max_clamp=3562.0, emit_yield_marking=True,
    ))
    aprons.append(build_bell_mouth_apron(
        "apron_uturn_w_out", ml_west, att_utw_out,
        radius_m=12.0, span_back_m=16.0, span_fwd_m=10.0,
        material="asphalt", emit_curbs=False, snap_parent_step_m=0.0,
        s_min_clamp=3498.0, s_max_clamp=3562.0, emit_yield_marking=True,
    ))
    trim_log.append({
        "edge": "sr_cau_dong_nai_uturn_w", "end": "both",
        "dy_in": round(att_utw_in["dy_fixed"], 4), "dy_out": round(att_utw_out["dy_fixed"], 4),
    })

    # 2c. sr_cau_dong_nai_uturn_e (BOTH ends -> ml_xalo_km05_east @ s_local = 132..186 m)
    e_ute = edges_by_id["sr_cau_dong_nai_uturn_e"]
    att_ute_in = trim_branch_against_parent(
        e_ute, ml_east, "start",
        setback_m=0.20, match_grade_dist_m=36.0, extra_mouth_setback_m=1.2,
    )
    att_ute_out = trim_branch_against_parent(
        e_ute, ml_east, "end",
        setback_m=0.20, match_grade_dist_m=36.0, extra_mouth_setback_m=1.2,
    )
    _update_node_pos(nodes_by_id, "n_uturn_e_in", e_ute["control_points"][0])
    _update_node_pos(nodes_by_id, "n_uturn_e_out", e_ute["control_points"][-1])
    aprons.append(build_bell_mouth_apron(
        "apron_uturn_e_in", ml_east, att_ute_in,
        radius_m=12.0, span_back_m=10.0, span_fwd_m=16.0,
        material="asphalt", emit_curbs=False, snap_parent_step_m=0.0,
        s_min_clamp=132.0, s_max_clamp=186.0, emit_yield_marking=True,
    ))
    aprons.append(build_bell_mouth_apron(
        "apron_uturn_e_out", ml_east, att_ute_out,
        radius_m=12.0, span_back_m=10.0, span_fwd_m=16.0,
        material="asphalt", emit_curbs=False, snap_parent_step_m=0.0,
        s_min_clamp=132.0, s_max_clamp=186.0, emit_yield_marking=True,
    ))
    trim_log.append({
        "edge": "sr_cau_dong_nai_uturn_e", "end": "both",
        "dy_in": round(att_ute_in["dy_fixed"], 4), "dy_out": round(att_ute_out["dy_fixed"], 4),
    })

    # ==================================================================
    # 3. KM 05 (4.20 - 5.20 km): 360-Deg Vung Tau Roundabout, 4 Split Bypasses,
    #    QL.51 & Le Van Duyet Spokes, Bien Hoa Fuel/Rest & Turnaround Loop
    # ==================================================================

    # 3a. Merge sr_vungtau_roundabout_se + sr_vungtau_roundabout_nw -> single closed sr_vungtau_roundabout_ring (Y=6.20)
    ring_edge = _build_roundabout_ring_edge(cor)
    orig_vt_se = edges_by_id["sr_vungtau_roundabout_se"]
    del orig_vt_se
    se_in, se_out = _split_vungtau_ground_bypass(cor, edges_by_id["sr_vungtau_ground_se"], +1.0)
    nw_in, nw_out = _split_vungtau_ground_bypass(cor, edges_by_id["sr_vungtau_ground_nw"], -1.0)

    remove_km05_edges = {
        "sr_vungtau_roundabout_se",
        "sr_vungtau_roundabout_nw",
        "sr_vungtau_ground_se",
        "sr_vungtau_ground_nw",
    }
    edges = [e for e in edges if str(e["id"]) not in remove_km05_edges]
    edges.extend([ring_edge, se_in, se_out, nw_in, nw_out])
    rg["edges"] = edges
    edges_by_id = {str(e["id"]): e for e in edges}

    # Snap roundabout ring cardinal nodes to exact Y = 6.20 m and add split-leg mouth nodes
    for nid_ring in ("n_vt_ring_sw", "n_vt_ring_ne", "n_vt_ring_se", "n_vt_ring_nw"):
        if nid_ring in nodes_by_id:
            nodes_by_id[nid_ring]["pos"][1] = _r3(ROUNDABOUT_Y)
    for new_nid, init_pos in (
        ("n_vt_ring_se_in", se_in["control_points"][-1][:3]),
        ("n_vt_ring_se_out", se_out["control_points"][0][:3]),
        ("n_vt_ring_nw_in", nw_in["control_points"][-1][:3]),
        ("n_vt_ring_nw_out", nw_out["control_points"][0][:3]),
    ):
        if new_nid not in nodes_by_id:
            nd_new = {"id": new_nid, "pos": [_r3(init_pos[0]), _r3(init_pos[1]), _r3(init_pos[2])], "kind": "junction", "sector_id": "seg_01_tphcm_bxmd"}
            nodes.append(nd_new)
            nodes_by_id[new_nid] = nd_new

    # 3b. Trim & grade-lock ALL 4 split ground bypasses at mainline (fixing 1.60 m & 0.72 m cliffs!)
    #     AND at the 360-deg roundabout ring (exact Y = 6.20 m)!
    att_sein_ml = trim_branch_against_parent(se_in, ml_east, "start", setback_m=0.20, match_grade_dist_m=65.0, extra_mouth_setback_m=2.4)
    att_nwin_ml = trim_branch_against_parent(nw_in, ml_east, "start", setback_m=0.20, match_grade_dist_m=65.0, extra_mouth_setback_m=2.4)
    _update_node_pos(nodes_by_id, "n_vt_se_in", se_in["control_points"][0])
    _update_node_pos(nodes_by_id, "n_vt_nw_in", nw_in["control_points"][0])
    aprons.append(build_bell_mouth_apron(
        "apron_vt_se_in_ml", ml_east, att_sein_ml,
        radius_m=12.0, span_back_m=18.0, span_fwd_m=10.0,
        material="asphalt", emit_curbs=False, snap_parent_step_m=0.0,
        s_min_clamp=305.0, s_max_clamp=368.0, emit_yield_marking=True,
    ))
    aprons.append(build_bell_mouth_apron(
        "apron_vt_nw_in_ml", ml_east, att_nwin_ml,
        radius_m=12.0, span_back_m=18.0, span_fwd_m=10.0,
        material="asphalt", emit_curbs=False, snap_parent_step_m=0.0,
        s_min_clamp=305.0, s_max_clamp=368.0, emit_yield_marking=True,
    ))

    att_seout_ml = trim_branch_against_parent(se_out, ml_kcn, "end", setback_m=0.20, match_grade_dist_m=72.0, extra_mouth_setback_m=2.4)
    att_nwout_ml = trim_branch_against_parent(nw_out, ml_kcn, "end", setback_m=0.20, match_grade_dist_m=72.0, extra_mouth_setback_m=2.4)
    _update_node_pos(nodes_by_id, "n_vt_se_out", se_out["control_points"][-1])
    _update_node_pos(nodes_by_id, "n_vt_nw_out", nw_out["control_points"][-1])
    aprons.append(build_bell_mouth_apron(
        "apron_vt_se_out_ml", ml_kcn, att_seout_ml,
        radius_m=12.0, span_back_m=10.0, span_fwd_m=18.0,
        material="asphalt", emit_curbs=False, snap_parent_step_m=0.0,
        s_min_clamp=20.0, s_max_clamp=74.0, emit_yield_marking=True,
    ))
    aprons.append(build_bell_mouth_apron(
        "apron_vt_nw_out_ml", ml_kcn, att_nwout_ml,
        radius_m=12.0, span_back_m=10.0, span_fwd_m=18.0,
        material="asphalt", emit_curbs=False, snap_parent_step_m=0.0,
        s_min_clamp=20.0, s_max_clamp=74.0, emit_yield_marking=True,
    ))

    # Connect all 4 split bypass mouths cleanly onto sr_vungtau_roundabout_ring (exact Y = 6.20 m!)
    att_sein_rg = trim_branch_against_parent(se_in, ring_edge, "end", setback_m=0.20, match_grade_dist_m=22.0, extra_mouth_setback_m=1.2)
    att_seout_rg = trim_branch_against_parent(se_out, ring_edge, "start", setback_m=0.20, match_grade_dist_m=22.0, extra_mouth_setback_m=1.2)
    att_nwout_rg = trim_branch_against_parent(nw_out, ring_edge, "start", setback_m=0.20, match_grade_dist_m=22.0, extra_mouth_setback_m=1.2)
    att_nwin_rg = trim_branch_against_parent(nw_in, ring_edge, "end", setback_m=0.20, match_grade_dist_m=22.0, extra_mouth_setback_m=1.2)
    _update_node_pos(nodes_by_id, "n_vt_ring_se_in", se_in["control_points"][-1])
    _update_node_pos(nodes_by_id, "n_vt_ring_se_out", se_out["control_points"][0])
    _update_node_pos(nodes_by_id, "n_vt_ring_nw_out", nw_out["control_points"][0])
    _update_node_pos(nodes_by_id, "n_vt_ring_nw_in", nw_in["control_points"][-1])

    aprons.append(build_bell_mouth_apron(
        "apron_vt_ring_se_in", ring_edge, att_sein_rg,
        radius_m=5.0, material="asphalt", emit_curbs=False, snap_parent_step_m=0.0,
        s_min_clamp=12.5, s_max_clamp=26.5, emit_yield_marking=True,
    ))
    aprons.append(build_bell_mouth_apron(
        "apron_vt_ring_se_out", ring_edge, att_seout_rg,
        radius_m=5.0, material="asphalt", emit_curbs=False, snap_parent_step_m=0.0,
        s_min_clamp=46.0, s_max_clamp=60.0, emit_yield_marking=True,
    ))
    aprons.append(build_bell_mouth_apron(
        "apron_vt_ring_nw_out", ring_edge, att_nwout_rg,
        radius_m=5.0, material="asphalt", emit_curbs=False, snap_parent_step_m=0.0,
        s_min_clamp=84.5, s_max_clamp=98.5, emit_yield_marking=True,
    ))
    aprons.append(build_bell_mouth_apron(
        "apron_vt_ring_nw_in", ring_edge, att_nwin_rg,
        radius_m=5.0, material="asphalt", emit_curbs=False, snap_parent_step_m=0.0,
        s_min_clamp=118.0, s_max_clamp=132.0, emit_yield_marking=True,
    ))
    trim_log.extend([
        {"edge": "sr_vungtau_ground_se_in", "dy_ml": round(att_sein_ml["dy_fixed"], 4), "dy_ring": round(att_sein_rg["dy_fixed"], 4)},
        {"edge": "sr_vungtau_ground_se_out", "dy_ml": round(att_seout_ml["dy_fixed"], 4), "dy_ring": round(att_seout_rg["dy_fixed"], 4)},
        {"edge": "sr_vungtau_ground_nw_in", "dy_ml": round(att_nwin_ml["dy_fixed"], 4), "dy_ring": round(att_nwin_rg["dy_fixed"], 4)},
        {"edge": "sr_vungtau_ground_nw_out", "dy_ml": round(att_nwout_ml["dy_fixed"], 4), "dy_ring": round(att_nwout_rg["dy_fixed"], 4)},
    ])

    # 3c. Trim QL.51 SE spoke & Le Van Duyet NW spoke cleanly outside R_out = 29.5 m + curved ring aprons!
    e_ql51 = edges_by_id["sr_ql51_levanduyet_underpass"]
    e_lvd = edges_by_id["sr_levanduyet_nw_spoke"]
    att_ql51 = trim_branch_against_parent(e_ql51, ring_edge, "start", setback_m=0.20, match_grade_dist_m=16.0, extra_mouth_setback_m=1.0)
    att_lvd = trim_branch_against_parent(e_lvd, ring_edge, "end", setback_m=0.20, match_grade_dist_m=16.0, extra_mouth_setback_m=1.0)
    aprons.append(build_bell_mouth_apron(
        "apron_vt_ring_ql51", ring_edge, att_ql51,
        radius_m=4.5, material="asphalt", emit_curbs=False, snap_parent_step_m=0.0,
        s_min_clamp=27.5, s_max_clamp=45.0, emit_yield_marking=True,
    ))
    aprons.append(build_bell_mouth_apron(
        "apron_vt_ring_lvd", ring_edge, att_lvd,
        radius_m=4.5, material="asphalt", emit_curbs=False, snap_parent_step_m=0.0,
        s_min_clamp=99.5, s_max_clamp=117.0, emit_yield_marking=True,
    ))
    trim_log.extend([
        {"edge": "sr_ql51_levanduyet_underpass", "end": "start", "dy_fixed": round(att_ql51["dy_fixed"], 4)},
        {"edge": "sr_levanduyet_nw_spoke", "end": "end", "dy_fixed": round(att_lvd["dy_fixed"], 4)},
    ])

    # 3d. Trim apron_bienhoa_fuel_e (START) & apron_bienhoa_rest_e (END) against ml_ql1a_kcn_bienhoa
    #     preserving exact 0.000 m sequential join @ s=5102 and exact BIEN_HOA_FUEL_POS / BIEN_HOA_REST_POS!
    e_bh_fuel = edges_by_id["apron_bienhoa_fuel_e"]
    e_bh_rest = edges_by_id["apron_bienhoa_rest_e"]
    att_bh_in = trim_branch_against_parent(e_bh_fuel, ml_kcn, "start", setback_m=0.20, match_grade_dist_m=22.0, extra_mouth_setback_m=1.6)
    att_bh_out = trim_branch_against_parent(e_bh_rest, ml_kcn, "end", setback_m=0.20, match_grade_dist_m=22.0, extra_mouth_setback_m=1.2)
    _update_node_pos(nodes_by_id, "n_bh_fuel_in", e_bh_fuel["control_points"][0])
    _update_node_pos(nodes_by_id, "n_bh_rest_out", e_bh_rest["control_points"][-1])
    aprons.append(build_bell_mouth_apron(
        "apron_bienhoa_fuel_in", ml_kcn, att_bh_in,
        radius_m=12.0, span_back_m=14.0, span_fwd_m=6.0,
        material="yard_concrete", emit_curbs=False, snap_parent_step_m=0.0,
        s_min_clamp=76.0, s_max_clamp=116.0, emit_yield_marking=True,
    ))
    aprons.append(build_bell_mouth_apron(
        "apron_bienhoa_rest_out", ml_kcn, att_bh_out,
        radius_m=12.0, span_back_m=6.0, span_fwd_m=12.0,
        material="yard_concrete", emit_curbs=False, snap_parent_step_m=0.0,
        s_min_clamp=205.0, s_max_clamp=237.5, emit_yield_marking=True,
    ))
    trim_log.extend([
        {"edge": "apron_bienhoa_fuel_e", "end": "start", "dy_fixed": round(att_bh_in["dy_fixed"], 4)},
        {"edge": "apron_bienhoa_rest_e", "end": "end", "dy_fixed": round(att_bh_out["dy_fixed"], 4)},
    ])

    # 3e. Trim km05_turnaround_loop (BOTH ends) outside ml_ql1a_kcn_bienhoa (preserving min_R >= 20.5 m & n_ml_5200!)
    e_ta = edges_by_id["km05_turnaround_loop"]
    att_ta_in = trim_branch_against_parent(e_ta, ml_kcn, "start", setback_m=0.20, match_grade_dist_m=20.0)
    att_ta_out = trim_branch_against_parent(e_ta, ml_kcn, "end", setback_m=0.20, match_grade_dist_m=20.0)
    _update_node_pos(nodes_by_id, "n_turnaround_km05_in", e_ta["control_points"][0])
    _update_node_pos(nodes_by_id, "n_turnaround_km05_out", e_ta["control_points"][-1])
    aprons.append(build_bell_mouth_apron(
        "apron_km05_turnaround_in", ml_kcn, att_ta_in,
        radius_m=18.0, span_back_m=20.0, span_fwd_m=4.0,
        material="asphalt", emit_curbs=False, snap_parent_step_m=0.0,
        s_min_clamp=238.5, s_max_clamp=259.8, emit_yield_marking=True,
    ))
    aprons.append(build_bell_mouth_apron(
        "apron_km05_turnaround_out", ml_kcn, att_ta_out,
        radius_m=18.0, span_back_m=20.0, span_fwd_m=4.0,
        material="asphalt", emit_curbs=False, snap_parent_step_m=0.0,
        s_min_clamp=238.5, s_max_clamp=259.8, emit_yield_marking=True,
    ))
    trim_log.append({
        "edge": "km05_turnaround_loop", "end": "both",
        "dy_in": round(att_ta_in["dy_fixed"], 4), "dy_out": round(att_ta_out["dy_fixed"], 4),
    })

    sector_payload["junction_aprons"] = aprons

    # Verify ALL 4 Km 03-05 live interactive/underpass POIs sit squarely on drivable surfaces!
    poi_checks = [
        _verify_drivable_poi(edges_by_id, "apron_nam_dong_fuel_e", (1382.37, 3.02, -1889.48), "NAM_DONG_FUEL_POS"),
        _verify_drivable_poi(edges_by_id, "sr_vungtau_roundabout_ring", (3465.54, 6.20, -2907.29), "UNDERPASS_MID_POS"),
        _verify_drivable_poi(edges_by_id, "apron_bienhoa_fuel_e", (3682.95, 8.70, -3079.14), "BIEN_HOA_FUEL_POS"),
        _verify_drivable_poi(edges_by_id, "apron_bienhoa_rest_e", (3727.16, 9.05, -3119.71), "BIEN_HOA_REST_POS"),
    ]

    # ==================================================================
    # 4. Km 03-05 `paved_lots` Conformance Tagging, Deep Quay Skirts,
    #    Flush Quay Seam Snapping (BUG-V022-P2-03) & Zero Apron Overlap!
    # ==================================================================
    paved_lots = sector_payload.get("paved_lots") or []
    quay_seams_snapped = _snap_adjacent_quay_seams(cor, paved_lots)

    flat_cnt = 0
    conform_cnt = 0
    apron_polys_2d = [
        (str(ap["id"]), [(float(p[0]), float(p[2])) for p in ap["polygon_xyz"]])
        for ap in aprons
    ]
    lot_apron_hits: list[str] = []
    for lot in paved_lots:
        if not _is_km03_km05_lot(cor, lot):
            continue
        lid = str(lot.get("id", ""))
        if lid in FLAT_TERRACE_LOT_IDS_KM03_KM05:
            lot["flat_terrace"] = True
            if lid in DEEP_SKIRT_QUAY_LOT_IDS:
                lot["skirt_m"] = round(max(float(lot.get("skirt_m", 5.0)), 5.0), 2)
            flat_cnt += 1
        else:
            lot["flat_terrace"] = False
            conform_cnt += 1
        lpoly2 = [(float(p[0]), float(p[1])) for p in (lot.get("points_xz") or [])]
        for aid, apoly2 in apron_polys_2d:
            if _poly2_overlap(lpoly2, apoly2):
                lot_apron_hits.append(f"{lid}<->{aid}")

    if lot_apron_hits:
        raise AssertionError(f"Km 03-05 paved_lot overlaps junction_apron(s): {lot_apron_hits[:12]}")

    # ==================================================================
    # 5. Grade Km 05 Off-Corridor DEM Pit, Re-Seat Scenic Roads &
    #    Build Final Full-Corridor UnifiedSurfaceSampler (0..5.20 km!)
    # ==================================================================
    dem_fix_stats = _grade_km03_km05_dem_artifacts(cor, sector_payload)
    pre_sampler = UnifiedSurfaceSampler(sector_payload)
    scenic_reseated = _reseat_km03_km05_scenic_roads(cor, sector_payload, pre_sampler)

    # Final sampler reflects ALL 5.20 km road edits, flat terraces, scenic roads & apron pads!
    sampler = UnifiedSurfaceSampler(sector_payload)
    fillet_lifted = _lift_interior_fillet_verts_above_ground(aprons[aprons_before:], rg["edges"], sampler)

    # Verify ZERO DEM bleed across EVERY vertex of EVERY junction_apron in the ENTIRE 5.20 km corridor!
    max_apron_dem_bleed = -1e9
    worst_apron_bleed_id = ""
    for ap in aprons:
        for p in ap.get("polygon_xyz") or []:
            qx, qy, qz = float(p[0]), float(p[1]), float(p[2])
            bleed = sampler.sample_ground_y(qx, qz) - qy
            if bleed > max_apron_dem_bleed:
                max_apron_dem_bleed = bleed
                worst_apron_bleed_id = str(ap["id"])

    # Re-seat ALL Km 03-05 buildings, ground props & foliage (skipping elevated/bridge/water/quay-rim items!)
    reseat_stats = reseat_entities_in_s_range(
        sector_payload, sampler, KM01_KM02_S_MAX + 0.001, KM05_S_MAX, all_footprints
    )

    # Seat bridge streetlamps squarely onto the concrete parapet cap (hw - 0.05 m, deck_y + 0.54 m)
    # instead of floating outside the handrail!
    bridge_lamps_seated = 0
    bridge_edge_lists = [
        (eid_b, [(float(c[0]), float(c[1]), float(c[2])) for c in edges_by_id[eid_b]["control_points"]], float(edges_by_id[eid_b].get("width_m", 21.0)) * 0.5)
        for eid_b in ("ml_cau_dong_nai", "ml_cau_vuot_vung_tau")
        if eid_b in edges_by_id
    ]
    for p in sector_payload.get("props") or []:
        if not isinstance(p, dict) or str(p.get("asset_type") or p.get("asset") or "") != "prop_vn_bridge_lamp_single":
            continue
        pos = p.get("pos")
        if not isinstance(pos, list) or len(pos) < 3:
            continue
        px, pz = float(pos[0]), float(pos[2])
        best_info = None
        for _eid_b, pts_b, hw_b in bridge_edge_lists:
            for j in range(len(pts_b) - 1):
                ax, ay, az = pts_b[j][0], pts_b[j][1], pts_b[j][2]
                bx, by, bz = pts_b[j + 1][0], pts_b[j + 1][1], pts_b[j + 1][2]
                dx, dz = bx - ax, bz - az
                l2 = dx * dx + dz * dz
                if l2 < 1e-6:
                    continue
                t = max(0.0, min(1.0, ((px - ax) * dx + (pz - az) * dz) / l2))
                cx, cy, cz = ax + dx * t, ay + (by - ay) * t, az + dz * t
                ln = math.sqrt(l2)
                rx, rz = -dz / ln, dx / ln  # right vector (cross(fwd, UP) = (-dz, 0, dx) in Godot RHS!)
                lat_signed = (px - cx) * rx + (pz - cz) * rz
                dist = math.hypot(px - cx, pz - cz)
                if dist < hw_b + 4.5 and (best_info is None or dist < best_info[0]):
                    best_info = (dist, cx, cy, cz, rx, rz, 1.0 if lat_signed >= 0.0 else -1.0, hw_b)
        if best_info is not None:
            _d, cx, cy, cz, rx, rz, sgn, hw_b = best_info
            parapet_lat = sgn * (hw_b - 0.05)
            p["pos"] = [_r3(cx + rx * parapet_lat), _r3(cy + 0.54), _r3(cz + rz * parapet_lat)]
            bridge_lamps_seated += 1
    reseat_stats["bridge_lamps_seated"] = bridge_lamps_seated

    # Full-corridor 0.00 - 5.20 km road overlap & vertical seam audit!
    full_overlap_audit = audit_road_overlaps(
        rg["edges"],
        junction_aprons=aprons,
        s_filter_fn=None,
        step_m=2.0,
        intrusion_tol_m=0.35,
        max_allowed_step_m=0.015,
    )

    return {
        "km03_km05_aprons_added": len(aprons) - aprons_before,
        "total_junction_aprons": len(aprons),
        "replaced_connectors": sorted(replaced_km03_ids),
        "trimmed_branches": trim_log,
        "poi_checks": poi_checks,
        "quay_seams_snapped_verts": quay_seams_snapped,
        "km03_km05_lots_flat_terrace": flat_cnt,
        "km03_km05_lots_slope_conforming": conform_cnt,
        "dem_fix": dem_fix_stats,
        "scenic_roads_reseated": scenic_reseated,
        "fillet_verts_lifted": fillet_lifted,
        "max_apron_dem_bleed_m": round(max_apron_dem_bleed, 4),
        "worst_apron_dem_bleed_id": worst_apron_bleed_id,
        "reseat": reseat_stats,
        "full_overlap_audit": full_overlap_audit,
        "sampler": sampler,
    }
