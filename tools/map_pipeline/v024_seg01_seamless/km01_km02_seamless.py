"""Step 3 of v0.2.4 (Build 30): Km 01 (0.00-1.05 km) + Km 02 (1.05-2.10 km) Seamless Overhaul.

Strictly operates on Km 01-02 (s <= 2,100 m), leaving Km 03-05 untouched for Step 4:
  1. Trims all overlapping Km 01-02 branch ribbons cleanly outside parent carriageways with
     exact 0.000 m elevation matching and smooth curved 3D bell-mouth / crossover `junction_aprons`:
       - `duong_so_13_exit` (END -> `song_hanh_right_e` + crossover `ml_xalo <-> song_hanh_right_e`)
       - `sr_thong_nhat_w` (START -> `song_hanh_left_w_ind` + crossover `ml_xalo <-> song_hanh_left_w_ind`)
       - `sr_duong_thong_nhat_w` (START -> `song_hanh_left_w_ind` + crossover)
       - `sr_duong_so_4_w` (END -> `song_hanh_left_w_ind` + crossover)
       - `conn_sh_r_780`, `conn_sh_r_1135`, `conn_sh_r_1385`, `conn_sh_r_1605`, `conn_sh_r_1880`
         (replaced cleanly with exact 3D flush crossover `junction_aprons` across the 1.60 m divider gap!)
       - `plaza_den_hung_e` (START & END trimmed outside `song_hanh_right_e_ind` + dual flared concrete aprons)
       - `apron_hiep_phu_fuel_e` (START & END trimmed outside `song_hanh_right_e_ind` + dual flared concrete aprons,
         preserving FUEL_PAD_POS = [1074.64, 3.08, -1532.44] 100% flat & drivable!)
  2. Classifies Km 01-02 `paved_lots` into true flat plazas (`flat_terrace: True`) vs slope-conforming
     roadside forecourts (`flat_terrace: False`), verifying zero overlap with all roads & `junction_aprons`.
  3. Builds `UnifiedSurfaceSampler(sector)` (full 5.20 km exact mirror of DemTerrainMesher.gd v0.2.4)
     and re-seats ALL Km 01-02 ground buildings, props, and foliage cleanly onto the Unified Surface Field.
"""

from __future__ import annotations

import math
from typing import Any

from .junction_builder import (
    audit_road_overlaps,
    build_bell_mouth_apron,
    build_crossover_apron,
    build_parallel_apron_splice,
    sample_edge_3d,
    trim_branch_against_parent,
)
from .unified_ground import (
    UnifiedSurfaceSampler,
    _point_in_poly,
    _r2,
    _smoothstep,
    reseat_entities_in_s_range,
)

KM01_KM02_S_MAX = 2100.0

# True flat level plazas/yards in Km 01-02 (receive flat_terrace=True + Unified Flat Collision).
# All other Km 01-02 roadside forecourts get flat_terrace=False (draped smoothly by UrbanGroundLotMesher!).
FLAT_TERRACE_LOT_IDS_KM01_KM02: frozenset[str] = frozenset({
    "lot_bxmd_sw_bus_yard",
    "lot_bxmd_terminal_plinth",
    "lot_bxmd_ne_coach_yard",
    "lot_bxmd_nw_drop_walkway",
    "lot_km02_nw_gara_inner",
    "lot_km02_nw_gara_outer_s",
    "lot_km02_nw_gara_service_apron",
    "lot_km02_nw_gara_outer_n",
    "lot_km02_se_hiep_phu_island",
    "lot_km02_se_hiep_phu_service",
})

# Narrow-gap (1.60 m) SE mainline<->frontage connectors replaced cleanly by exact 3D crossover aprons
REPLACED_KM01_KM02_CONNECTORS: tuple[tuple[str, float, float], ...] = (
    ("conn_sh_r_780", 772.0, 788.0),
    ("conn_sh_r_1135", 1120.0, 1156.0),
    ("conn_sh_r_1385", 1377.0, 1393.0),
    ("conn_sh_r_1605", 1597.0, 1613.0),
    ("conn_sh_r_1880", 1862.0, 1898.0),
)

REPLACED_CONNECTOR_NODE_IDS: frozenset[str] = frozenset({
    "n_conn_r780_e", "n_conn_r780_w",
    "n_slip_dh_in", "n_slip_dh_out",
    "n_conn_r1385_e", "n_conn_r1385_w",
    "n_conn_r1605_e", "n_conn_r1605_w",
    "n_slip_hp_in", "n_slip_hp_out",
})


def _is_km01_km02_lot(cor: Any, lot: dict) -> bool:
    lid = str(lot.get("id", ""))
    if any(k in lid for k in ("km03", "km04", "km05", "tanvan", "icd", "dongnai", "vungtau", "bienhoa", "nam_dong")):
        return False
    poly = lot.get("points_xz") or []
    if not poly:
        return False
    cx = sum(float(p[0]) for p in poly) / float(len(poly))
    cz = sum(float(p[1]) for p in poly) / float(len(poly))
    s_c, _ = cor.to_slat(cx, cz)
    return s_c <= KM01_KM02_S_MAX + 5.0


def _update_node_pos(nodes_by_id: dict[str, dict], node_id: str, pos_xyz: list[float]) -> None:
    nd = nodes_by_id.get(node_id)
    if nd is not None:
        nd["pos"] = [round(float(pos_xyz[0]), 3), round(float(pos_xyz[1]), 3), round(float(pos_xyz[2]), 3)]


def _poly2_overlap(poly_a: list[tuple[float, float]], poly_b: list[tuple[float, float]]) -> bool:
    """Fast exact 2D polygon intersection test (vertex-in-poly + edge-segment crossing)."""
    if len(poly_a) < 3 or len(poly_b) < 3:
        return False
    xa0 = min(p[0] for p in poly_a); xa1 = max(p[0] for p in poly_a)
    za0 = min(p[1] for p in poly_a); za1 = max(p[1] for p in poly_a)
    xb0 = min(p[0] for p in poly_b); xb1 = max(p[0] for p in poly_b)
    zb0 = min(p[1] for p in poly_b); zb1 = max(p[1] for p in poly_b)
    if xa1 < xb0 - 0.05 or xb1 < xa0 - 0.05 or za1 < zb0 - 0.05 or zb1 < za0 - 0.05:
        return False

    for px, pz in poly_a:
        if _point_in_poly(px, pz, poly_b):
            return True
    for px, pz in poly_b:
        if _point_in_poly(px, pz, poly_a):
            return True

    def orient(p: tuple[float, float], q: tuple[float, float], r: tuple[float, float]) -> float:
        return (q[0] - p[0]) * (r[1] - p[1]) - (q[1] - p[1]) * (r[0] - p[0])

    na, nb = len(poly_a), len(poly_b)
    for i in range(na):
        a0, a1 = poly_a[i], poly_a[(i + 1) % na]
        for j in range(nb):
            b0, b1 = poly_b[j], poly_b[(j + 1) % nb]
            o1 = orient(a0, a1, b0)
            o2 = orient(a0, a1, b1)
            o3 = orient(b0, b1, a0)
            o4 = orient(b0, b1, a1)
            if (o1 * o2 < -1e-6) and (o3 * o4 < -1e-6):
                return True
    return False


def _verify_drivable_poi(edges_by_id: dict[str, dict], edge_id: str, expected_pos: tuple[float, float, float], label: str) -> dict:
    """Assert a critical interactive POI position lies squarely on its drivable edge at matching elevation."""
    edge = edges_by_id[edge_id]
    hw = float(edge["width_m"]) * 0.5
    pts = sample_edge_3d(edge, step_m=0.5)
    best_d = 1e18
    best_y = 0.0
    ex, ey, ez = expected_pos
    for i in range(len(pts) - 1):
        a, b = pts[i], pts[i + 1]
        abx, abz = b[0] - a[0], b[2] - a[2]
        ab2 = abx * abx + abz * abz
        t = 0.0 if ab2 < 1e-9 else max(0.0, min(1.0, ((ex - a[0]) * abx + (ez - a[2]) * abz) / ab2))
        cx, cy, cz = a[0] + abx * t, a[1] + (b[1] - a[1]) * t, a[2] + abz * t
        d = math.hypot(ex - cx, ez - cz)
        if d < best_d:
            best_d = d
            best_y = cy
    dy = abs(best_y - ey)
    if best_d > hw - 1.5 or dy > 0.015:
        raise AssertionError(
            f"POI '{label}' off drivable edge '{edge_id}': center_dist={best_d:.2f}m (hw={hw:.2f}m), "
            f"road_y={best_y:.3f} vs expected={ey:.3f} (dy={dy:.4f}m)"
        )
    return {"poi": label, "edge_id": edge_id, "center_dist_m": round(best_d, 3), "dy_m": round(dy, 4)}


def _grade_km01_km02_dem_artifacts(cor: Any, sector_payload: dict) -> dict:
    """Fix two localized AWS Terrarium 30m DEM artifacts strictly inside Km 01-02 (s <= 1,075 m):
      1. Binh An quarry noise pits (-4.83 m @ s = 730..1,075 m): v0.2.2's legacy smoothstep_range
         had inverted args (1075, 1040) causing a 0% no-op; properly floor pits to >= max(2.55, road_y - 0.50).
      2. SE Xa Lo Ha Noi -> BXMD Moi SRTM rooftop radar spike (+5.5 m @ s = 40..255 m, lat = +10..+62 m):
         smoothly grade urban strip down to road_y + 0.65 m so Belt-1 shophouses sit naturally at street grade.
    """
    dh = sector_payload["dem_heightfield"]
    nx, nz = int(dh["nx"]), int(dh["nz"])
    x_min, x_max = float(dh["x_min"]), float(dh["x_max"])
    z_min, z_max = float(dh["z_min"]), float(dh["z_max"])
    rows = dh["rows_s_to_n"]
    binh_an_fixed = 0
    bxmd_spike_fixed = 0

    for iz in range(nz):
        z = z_max - (z_max - z_min) * (iz / float(nz - 1))
        if z > 150.0 or z < -1120.0:
            continue
        row = rows[iz]
        for ix in range(nx):
            x = x_min + (x_max - x_min) * (ix / float(nx - 1))
            if x < -140.0 or x > 820.0:
                continue
            s_c, lat_c = cor.to_slat(x, z)
            h = float(row[ix])

            # 1. Binh An raw-DEM quarry noise pits (s = 730..1,075 m, |lat| <= 170 m)
            if 730.0 <= s_c <= 1075.0 and abs(lat_c) <= 170.0:
                w_s = min(_smoothstep(730.0, 775.0, s_c), 1.0 - _smoothstep(1040.0, 1075.0, s_c))
                w_l = 1.0 - _smoothstep(125.0, 170.0, abs(lat_c))
                w = w_s * w_l
                if w > 1e-4:
                    road_y = cor.sample_y(min(max(s_c, 730.0), 1050.0))
                    floor_y = max(2.55, road_y - 0.50)
                    if h < floor_y:
                        row[ix] = _r2(h + (floor_y - h) * w)
                        h = float(row[ix])
                        binh_an_fixed += 1

            # 2. SE Xa Lo -> BXMD Moi SRTM building-rooftop radar spike (s = 30..260 m, lat = +10..+64 m)
            if 30.0 <= s_c <= 260.0 and 10.0 <= lat_c <= 64.0:
                w_s = min(_smoothstep(30.0, 65.0, s_c), 1.0 - _smoothstep(220.0, 260.0, s_c))
                w_l = min(_smoothstep(10.0, 18.0, lat_c), 1.0 - _smoothstep(44.0, 64.0, lat_c))
                w = w_s * w_l
                if w > 1e-4:
                    road_y = cor.sample_y(min(max(s_c, 30.0), 260.0))
                    cap_y = road_y + 0.65
                    if h > cap_y:
                        row[ix] = _r2(h + (cap_y - h) * w)
                        bxmd_spike_fixed += 1

    return {"binh_an_pit_cells": binh_an_fixed, "bxmd_spike_cells": bxmd_spike_fixed}


def _reseat_km01_km02_scenic_roads(
    cor: Any,
    sector_payload: dict,
    pre_sampler: UnifiedSurfaceSampler,
) -> int:
    """Re-seat Km 01-02 scenic_roads cleanly onto the graded base terrain (fixing legacy v0.2.2
    -4.83 m Binh An DEM pit trenches & +4.10 m Doi Den Hung hover spikes while preserving exact
    mouth elevation where a scenic continuation joins a drivable road or alley curb lip)."""
    reseated = 0
    for sr in sector_payload.get("scenic_roads") or []:
        pts = sr.get("points_xyz") or []
        if len(pts) < 2:
            continue
        s0, _ = cor.to_slat(float(pts[0][0]), float(pts[0][2]))
        if s0 > KM01_KM02_S_MAX + 5.0:
            continue
        sid = str(sr.get("id", ""))
        is_alley = ("alley" in sid) or (str(sr.get("kind", "")).lower() == "alley_concrete")
        is_ext = ("_ext" in sid) or ("park_blvd" in sid)

        # Compute cumulative arc length along polyline
        cum = [0.0]
        for i in range(1, len(pts)):
            cum.append(cum[-1] + math.hypot(float(pts[i][0]) - float(pts[i - 1][0]), float(pts[i][2]) - float(pts[i - 1][2])))

        y0 = float(pts[0][1])
        ys: list[float] = []
        for i, p in enumerate(pts):
            px, pz = float(p[0]), float(p[2])
            by = pre_sampler.sample_base_terrain_y(px, pz)
            if is_alley and i <= 1:
                # Preserve flush driveway apron kissing Song Hanh sidewalk
                ys.append(float(p[1]))
            elif is_ext:
                blend = _smoothstep(0.0, 42.0, cum[i])
                ys.append(y0 * (1.0 - blend) + (by + 0.06) * blend)
            else:
                ys.append(by + 0.06)

        # 2-pass gentle vertical smoothing (preserving locked mouth points)
        lock_n = 2 if is_alley else (1 if is_ext else 0)
        if len(ys) >= 3:
            for _ in range(2):
                nxt = list(ys)
                for i in range(max(1, lock_n), len(ys) - 1):
                    nxt[i] = 0.25 * ys[i - 1] + 0.50 * ys[i] + 0.25 * ys[i + 1]
                ys = nxt

        for i, yv in enumerate(ys):
            pts[i][1] = _r2(yv)
        reseated += 1
    return reseated


def _lift_interior_fillet_verts_above_ground(
    aprons: list[dict],
    edges: list[dict],
    sampler: UnifiedSurfaceSampler,
) -> int:
    """Lift any non-seam interior fillet vertex (strictly > 0.60 m from all road edges) above sculpted ground
    by +0.030 m so sloped-cut hillsides never poke through curved bell-mouth asphalt, keeping curb_arcs synced."""
    non_br = [e for e in edges if not bool(e.get("bridge", False))]
    edge_samples = [(float(e["width_m"]) * 0.5, sample_edge_3d(e, step_m=2.0)) for e in non_br]

    def _near_any_road_edge(px: float, pz: float) -> bool:
        for hw, pts in edge_samples:
            for i in range(len(pts) - 1):
                a, b = pts[i], pts[i + 1]
                abx, abz = b[0] - a[0], b[2] - a[2]
                l2 = abx * abx + abz * abz
                t = 0.0 if l2 < 1e-9 else max(0.0, min(1.0, ((px - a[0]) * abx + (pz - a[2]) * abz) / l2))
                d = math.hypot(px - (a[0] + abx * t), pz - (a[2] + abz * t))
                if d <= hw + 0.60:
                    return True
        return False

    lifted = 0
    for ap in aprons:
        poly = ap.get("polygon_xyz") or []
        lifted_map: dict[tuple[float, float], float] = {}
        for p in poly:
            px, py, pz = float(p[0]), float(p[1]), float(p[2])
            if _near_any_road_edge(px, pz):
                continue
            gy = sampler.sample_ground_y(px, pz)
            if gy + 0.025 > py:
                new_y = round(gy + 0.030, 3)
                p[1] = new_y
                lifted_map[(round(px, 2), round(pz, 2))] = new_y
                lifted += 1
        if lifted_map:
            for arc in ap.get("curb_arcs") or []:
                for cp in arc.get("points_xyz") or []:
                    key = (round(float(cp[0]), 2), round(float(cp[2]), 2))
                    if key in lifted_map:
                        cp[1] = lifted_map[key]
    return lifted


def apply_km01_km02_seamless(
    cor: Any,
    sector_payload: dict,
    all_footprints: dict[str, tuple[float, float]],
    base_mod: Any,
) -> dict:
    """Apply Step 3 v0.2.4 Seamless Terrain, Junctions & Conforming Lots Overhaul to Km 01 & Km 02."""
    rg = sector_payload["road_graph"]
    edges: list[dict] = rg["edges"]
    nodes: list[dict] = rg["nodes"]
    edges_by_id: dict[str, dict] = {str(e["id"]): e for e in edges}
    nodes_by_id: dict[str, dict] = {str(n["id"]): n for n in nodes}

    ml_west = edges_by_id["ml_xalo_km04_west"]
    sh_r_urb = edges_by_id["song_hanh_right_e"]
    sh_r_ind = edges_by_id["song_hanh_right_e_ind"]
    sh_l_ind = edges_by_id["song_hanh_left_w_ind"]

    aprons: list[dict] = list(sector_payload.get("junction_aprons") or [])
    trim_log: list[dict] = []

    # ------------------------------------------------------------------
    # 1. Trim Km 01-02 Branch Ribbons & Emit Watertight 3D Junction Aprons
    # ------------------------------------------------------------------

    # 1a. duong_so_13_exit (END -> song_hanh_right_e @ 40 deg, s ~ 345 m) + JCT_1 crossover ml <-> sh_r
    e_ds13 = edges_by_id["duong_so_13_exit"]
    att_ds13 = trim_branch_against_parent(
        e_ds13, sh_r_urb, "end",
        setback_m=0.20, match_grade_dist_m=48.0, extra_mouth_setback_m=1.6,
    )
    _update_node_pos(nodes_by_id, "n_jct_ds13_xlhn", e_ds13["control_points"][-1])
    aprons.append(build_bell_mouth_apron(
        "apron_duong_so_13_exit_end", sh_r_urb, att_ds13,
        radius_m=6.0, span_back_m=7.5, span_fwd_m=5.0,
        material="asphalt", emit_curbs=True, sidewalk_w=2.6, gravel=False,
        snap_parent_step_m=5.0, s_min_clamp=295.0, s_max_clamp=365.0, emit_yield_marking=True,
    ))
    aprons.append(build_crossover_apron(
        "apron_jct1_xalo_sh_r", ml_west, sh_r_urb,
        s_start_a=325.0, s_end_a=363.0, side_a=1.0, side_b=-1.0, material="asphalt", emit_markings=True,
    ))
    trim_log.append({"edge": "duong_so_13_exit", "end": "end", "dy_fixed": round(att_ds13["dy_fixed"], 4)})

    # 1b. sr_thong_nhat_w (START -> song_hanh_left_w_ind @ 80 deg, s = 780 m) + JCT_2 NW crossover
    e_tn = edges_by_id["sr_thong_nhat_w"]
    att_tn = trim_branch_against_parent(
        e_tn, sh_l_ind, "start",
        setback_m=0.20, match_grade_dist_m=32.0, extra_mouth_setback_m=3.2,
    )
    _update_node_pos(nodes_by_id, "n_jct_thong_nhat", e_tn["control_points"][0])
    # song_hanh_left_w_ind starts at corridor s=680 -> open gap [765..799.5] = s_local [85.0..119.5]
    aprons.append(build_bell_mouth_apron(
        "apron_sr_thong_nhat_w_start", sh_l_ind, att_tn,
        radius_m=6.0, material="asphalt", emit_curbs=True, sidewalk_w=2.2, gravel=False,
        snap_parent_step_m=5.0, s_min_clamp=85.0, s_max_clamp=115.0, emit_yield_marking=True,
    ))
    aprons.append(build_crossover_apron(
        "apron_jct2_xalo_sh_l", ml_west, sh_l_ind,
        s_start_a=768.0, s_end_a=794.0, side_a=-1.0, side_b=1.0, material="asphalt", emit_markings=True,
    ))
    trim_log.append({"edge": "sr_thong_nhat_w", "end": "start", "dy_fixed": round(att_tn["dy_fixed"], 4)})

    # 1c. sr_duong_thong_nhat_w (START -> song_hanh_left_w_ind @ s = 1385 m) + JCT_3 NW crossover
    e_dtn = edges_by_id["sr_duong_thong_nhat_w"]
    att_dtn = trim_branch_against_parent(
        e_dtn, sh_l_ind, "start",
        setback_m=0.20, match_grade_dist_m=18.0, extra_mouth_setback_m=3.6,
    )
    _update_node_pos(nodes_by_id, "n_jct_duong_tn", e_dtn["control_points"][0])
    # Open gap [1372..1413] -> s_local [692..733] on song_hanh_left_w_ind
    aprons.append(build_bell_mouth_apron(
        "apron_sr_duong_thong_nhat_w_start", sh_l_ind, att_dtn,
        radius_m=6.0, material="asphalt", emit_curbs=True, sidewalk_w=2.2, gravel=False,
        snap_parent_step_m=5.0, s_min_clamp=695.0, s_max_clamp=720.0, emit_yield_marking=True,
    ))
    aprons.append(build_crossover_apron(
        "apron_jct3_xalo_sh_l", ml_west, sh_l_ind,
        s_start_a=1374.0, s_end_a=1396.0, side_a=-1.0, side_b=1.0, material="asphalt", emit_markings=True,
    ))
    trim_log.append({"edge": "sr_duong_thong_nhat_w", "end": "start", "dy_fixed": round(att_dtn["dy_fixed"], 4)})

    # 1d. sr_duong_so_4_w (END -> song_hanh_left_w_ind @ s = 1605 m) + JCT_4 NW crossover
    e_ds4 = edges_by_id["sr_duong_so_4_w"]
    att_ds4 = trim_branch_against_parent(
        e_ds4, sh_l_ind, "end",
        setback_m=0.20, match_grade_dist_m=18.0, extra_mouth_setback_m=3.6,
    )
    _update_node_pos(nodes_by_id, "n_jct_duong_so4", e_ds4["control_points"][-1])
    # Open gap [1577..1618] -> s_local [897..938] on song_hanh_left_w_ind
    aprons.append(build_bell_mouth_apron(
        "apron_sr_duong_so_4_w_end", sh_l_ind, att_ds4,
        radius_m=6.0, material="asphalt", emit_curbs=True, sidewalk_w=2.2, gravel=False,
        snap_parent_step_m=5.0, s_min_clamp=910.0, s_max_clamp=935.0, emit_yield_marking=True,
    ))
    aprons.append(build_crossover_apron(
        "apron_jct4_xalo_sh_l", ml_west, sh_l_ind,
        s_start_a=1594.0, s_end_a=1616.0, side_a=-1.0, side_b=1.0, material="asphalt", emit_markings=True,
    ))
    trim_log.append({"edge": "sr_duong_so_4_w", "end": "end", "dy_fixed": round(att_ds4["dy_fixed"], 4)})

    # 1e. Replace 5 narrow-gap SE connectors (conn_sh_r_780, 1135, 1385, 1605, 1880) with flush 3D crossover aprons!
    replaced_ids = {cid for cid, _, _ in REPLACED_KM01_KM02_CONNECTORS}
    for cid, s0, s1 in REPLACED_KM01_KM02_CONNECTORS:
        aprons.append(build_crossover_apron(
            f"apron_{cid}", ml_west, sh_r_ind,
            s_start_a=s0, s_end_a=s1, side_a=1.0, side_b=-1.0, material="asphalt", emit_markings=True,
        ))
    rg["edges"] = [e for e in edges if str(e["id"]) not in replaced_ids]
    rg["nodes"] = [n for n in nodes if str(n["id"]) not in REPLACED_CONNECTOR_NODE_IDS]
    edges_by_id = {str(e["id"]): e for e in rg["edges"]}
    nodes_by_id = {str(n["id"]): n for n in rg["nodes"]}

    # 1f. plaza_den_hung_e (START & END -> song_hanh_right_e_ind, s = 1158..1254 m)
    e_dh = edges_by_id["plaza_den_hung_e"]
    # Clear of lot_km02_se_machinery_s (<=1146 -> s_local 466), center plaza (1193.5..1218.5 -> 513.5..538.5),
    # and lot_km02_se_excavator_a (>=1264 -> s_local 584)!
    dh_aprons, att_dh_in, att_dh_out = build_parallel_apron_splice(
        "apron_plaza_den_hung", sh_r_ind, e_dh,
        material="yard_concrete", setback_m=0.20, match_grade_dist_m=24.0,
        entry_flare_m=14.0, exit_flare_m=14.0, emit_curbs=False,
        s_in_clamp=(470.0, 512.0), s_out_clamp=(540.0, 580.0),
    )
    _update_node_pos(nodes_by_id, "n_den_hung_in", e_dh["control_points"][0])
    _update_node_pos(nodes_by_id, "n_den_hung_out", e_dh["control_points"][-1])
    aprons.extend(dh_aprons)
    trim_log.append({
        "edge": "plaza_den_hung_e", "end": "both",
        "dy_in": round(att_dh_in["dy_fixed"], 4), "dy_out": round(att_dh_out["dy_fixed"], 4),
    })

    # 1g. apron_hiep_phu_fuel_e (START & END -> song_hanh_right_e_ind, s = 1900..2020 m)
    # Match grade over 20.0 m from each trimmed mouth so middle bay [s=1948..1972] stays EXACT Y = 3.080!
    e_hp = edges_by_id["apron_hiep_phu_fuel_e"]
    # Clear of lot_km02_se_kcn_warehouse (<=1894 -> s_local 1214), hiep_phu_island (1947..1973 -> 1267..1293),
    # and lot_km02_se_vinh_hung (>=2027 -> s_local 1347)!
    hp_aprons, att_hp_in, att_hp_out = build_parallel_apron_splice(
        "apron_hiep_phu_fuel", sh_r_ind, e_hp,
        material="yard_concrete", setback_m=0.20, match_grade_dist_m=20.0,
        entry_flare_m=13.0, exit_flare_m=13.0, emit_curbs=False,
        s_in_clamp=(1216.0, 1265.0), s_out_clamp=(1295.0, 1344.0),
    )
    _update_node_pos(nodes_by_id, "n_hp_fuel_in", e_hp["control_points"][0])
    _update_node_pos(nodes_by_id, "n_hp_fuel_out", e_hp["control_points"][-1])
    aprons.extend(hp_aprons)
    trim_log.append({
        "edge": "apron_hiep_phu_fuel_e", "end": "both",
        "dy_in": round(att_hp_in["dy_fixed"], 4), "dy_out": round(att_hp_out["dy_fixed"], 4),
    })

    sector_payload["junction_aprons"] = aprons

    # Verify critical Km 01-02 live POI drivable coverage & exact elevations
    poi_checks = [
        _verify_drivable_poi(edges_by_id, "bxmd_moi_apron", (46.89, 19.32, 2.29), "REST_BAY_POS"),
        _verify_drivable_poi(edges_by_id, "sr_gara_binh_an_loop", (750.14, 3.15, -1223.92), "GARA_BAY_POS"),
        _verify_drivable_poi(edges_by_id, "apron_hiep_phu_fuel_e", (1074.64, 3.08, -1532.44), "FUEL_PAD_POS"),
    ]

    # ------------------------------------------------------------------
    # 2. Classify Km 01-02 `paved_lots` (flat_terrace: True vs False)
    #    & Verify Zero Overlap Against ALL New `junction_aprons`!
    # ------------------------------------------------------------------
    flat_cnt = 0
    conform_cnt = 0
    apron_polys_2d = [
        (str(ap["id"]), [(float(p[0]), float(p[2])) for p in ap["polygon_xyz"]])
        for ap in aprons
    ]
    lot_apron_hits: list[str] = []
    for lot in sector_payload.get("paved_lots") or []:
        if not _is_km01_km02_lot(cor, lot):
            continue
        lid = str(lot.get("id", ""))
        if lid in FLAT_TERRACE_LOT_IDS_KM01_KM02:
            lot["flat_terrace"] = True
            flat_cnt += 1
        else:
            lot["flat_terrace"] = False
            conform_cnt += 1
        lpoly2 = [(float(p[0]), float(p[1])) for p in (lot.get("points_xz") or [])]
        for aid, apoly2 in apron_polys_2d:
            if _poly2_overlap(lpoly2, apoly2):
                lot_apron_hits.append(f"{lid}<->{aid}")

    if lot_apron_hits:
        raise AssertionError(f"Km 01-02 paved_lot overlaps junction_apron(s): {lot_apron_hits}")

    # ------------------------------------------------------------------
    # 3. Grade Km 01-02 DEM Artifacts, Re-Seat Scenic Roads & Build UnifiedSurfaceSampler
    # ------------------------------------------------------------------
    dem_fix_stats = _grade_km01_km02_dem_artifacts(cor, sector_payload)
    pre_sampler = UnifiedSurfaceSampler(sector_payload)
    scenic_reseated = _reseat_km01_km02_scenic_roads(cor, sector_payload, pre_sampler)
    sampler = UnifiedSurfaceSampler(sector_payload)
    fillet_lifted = _lift_interior_fillet_verts_above_ground(aprons, rg["edges"], sampler)

    # Verify ZERO DEM bleed across every vertex of every Km 01-02 junction_apron!
    max_apron_dem_bleed = -1e9
    worst_apron_bleed_id = ""
    for ap in aprons:
        poly = ap.get("polygon_xyz") or []
        for p in poly:
            qx, qy, qz = float(p[0]), float(p[1]), float(p[2])
            bleed = sampler.sample_ground_y(qx, qz) - qy
            if bleed > max_apron_dem_bleed:
                max_apron_dem_bleed = bleed
                worst_apron_bleed_id = str(ap["id"])

    reseat_stats = reseat_entities_in_s_range(
        sector_payload, sampler, 0.0, KM01_KM02_S_MAX, all_footprints
    )

    # Re-verify Km 01-02 road overlaps & join steps strictly
    def _km01_km02_filter(x: float, z: float) -> bool:
        s_c, _ = cor.to_slat(x, z)
        return s_c <= KM01_KM02_S_MAX + 5.0

    overlap_audit = audit_road_overlaps(
        rg["edges"],
        junction_aprons=aprons,
        s_filter_fn=_km01_km02_filter,
        step_m=2.0,
        intrusion_tol_m=0.35,
        max_allowed_step_m=0.015,
    )

    return {
        "junction_aprons_count": len(aprons),
        "replaced_connectors": sorted(replaced_ids),
        "trimmed_branches": trim_log,
        "poi_checks": poi_checks,
        "dem_fix": dem_fix_stats,
        "scenic_roads_reseated": scenic_reseated,
        "fillet_verts_lifted": fillet_lifted,
        "km01_km02_lots_flat_terrace": flat_cnt,
        "km01_km02_lots_slope_conforming": conform_cnt,
        "max_apron_dem_bleed_m": round(max_apron_dem_bleed, 4),
        "worst_apron_dem_bleed_id": worst_apron_bleed_id,
        "reseat": reseat_stats,
        "overlap_audit": overlap_audit,
        "sampler": sampler,
    }
