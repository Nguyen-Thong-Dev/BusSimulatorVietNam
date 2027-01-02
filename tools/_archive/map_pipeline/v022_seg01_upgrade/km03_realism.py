"""Km 03 (s = 2,100..3,200 m) v0.2.2 Realism Overhaul upgrade pass for seg_01_tphcm_bxmd.

Preserves 100% of Km 01 + Km 02 v0.2.2 (s <= 2,100 m) and Stages 4..5 (s > 3,200 m) untouched
while transforming Km 03 (`Nga Ba Tan Van DT.743` -> LIVE `Tram Xang Dau Nam Dong`
-> LIVING `ICD Tan Van River Port` -> `Cau Vuot Tan Van` -> `Cau Dong Nai West Approach`) with:
  1. Carving `river_dong_nai_icd_wharf` riverbed cleanly below `WATER_Y_M = 1.80 m` (-1.60 m)
     so 100% pure Dong Nai River water meets the concrete quay seawall + stabilizing NW DT.743
     lowlands (< 2.55 m only; zero effect on Km 01-02 or Stages 4-5!).
  2. Continuous heavy concrete `port_quay` decks (`skirt_m = 3.80 m` seawall plunging below
     waterline, `marking = "container_lanes"`) + SE/NW urban, fuel, machinery & eatery forecourts.
  3. Deep 250 m 4-lane `DT.743` NW urban boulevard behind `sr_dt743_tan_van_w`, NW Tan Van
     Belt-2 collector + 5 perpendicular concrete `hem` alleys, and internal ICD port concrete
     haul lanes (`scenic_roads`).
  4. Full Living ICD Tan Van River Port: 22 continuous `prop_vn_port_quay_bollard_fender` edge
     modules along `lat = 136.6 m`, 10-14 dense 5-high `kit_vn_port_container_canyon_5h` terminal
     canyons, 2 `kit_vn_port_weighbridge_booth` gates, 6 quay jib cranes + 2 orange RTGs over
     5 moored river barges (`hero_river_barge_cargo`, `hero_river_crane_barge`, `hero_river_tug_barge`)
     floating cleanly at `Y = 1.80 m`, 6-8 `prop_vn_port_cargo_stack`, 6-8 `prop_vn_port_trailer_convoy`,
     and 5 `prop_vn_highmast_floodlight` towers illuminating the quay at night.
  5. Tile-parity NW Tan Van Belt 2-3 backfill, co-located VN sidewalk life micro-props, and
     updated Km 03 2.5D horizons (NW Di An/Tan Van `urban` + SE Dong Nai far-bank `river_forest`).

STRICT STAGE 3+ NEUTRALITY (ADR-0008 Rev 5.1): 0 real brands, 0 shipping lines, 0 political/flags!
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

NW_HEM_STATIONS_KM03: tuple[float, ...] = (2188.0, 2290.0, 2502.0, 2658.0, 2838.0)
PORT_CROSS_LANES_KM03: tuple[float, ...] = (2592.0, 2748.0, 2862.0)

ST_TINTS_KM03: tuple[list[float], ...] = (
    [1.00, 1.00, 1.00],
    [1.03, 0.99, 0.94],
    [0.95, 1.00, 0.97],
    [0.95, 0.97, 1.03],
    [1.02, 0.97, 0.92],
    [0.97, 0.96, 0.93],
)


def _port_quay_y(s_m: float) -> float:
    """Smooth quay concrete deck elevation hugging `sr_icd_port_loop_e` along s = 2,475..2,945 m."""
    if s_m <= 2520.0:
        return 3.02
    if s_m <= 2618.0:
        return 3.05
    if s_m <= 2708.0:
        return 3.16
    if s_m <= 2798.0:
        return 3.38
    return 3.45


def _stabilize_km03_port_and_river_dem(cor: Any, sector: dict) -> None:
    """Carve `river_dong_nai_icd_wharf` bed cleanly below `WATER_Y_M = 1.80 m` (-1.60 m)
    and floor NW DT.743 / Tan Van & flat ICD quay pits (< 2.55 m) ONLY inside s = 2,095..3,205 m.
    Zero impact on Km 01-02 (s < 2,095 m) or Stages 4-5 (s > 3,205 m)!
    """
    dh = sector["dem_heightfield"]
    nx = int(dh["nx"])
    nz = int(dh["nz"])
    x_min, x_max = float(dh["x_min"]), float(dh["x_max"])
    z_min, z_max = float(dh["z_min"]), float(dh["z_max"])
    rows = dh["rows_s_to_n"]
    for iz in range(nz):
        z = z_max - (z_max - z_min) * (iz / float(nz - 1))
        if z > -1450.0 or z < -2580.0:
            continue
        row = rows[iz]
        for ix in range(nx):
            x = x_min + (x_max - x_min) * (ix / float(nx - 1))
            if x < 720.0 or x > 2280.0:
                continue
            s_c, lat_c = cor.to_slat(x, z)
            if not (2095.0 <= s_c <= 3205.0):
                continue
            h = float(row[ix])

            # 1. Carve ICD Tan Van Dong Nai riverfront channel cleanly below WATER_Y_M (1.80 m -> -1.60 m)!
            if 2512.0 <= s_c <= 2952.0 and 133.5 <= lat_c <= 278.0:
                w_s = min(
                    smoothstep_range(2512.0, 2524.0, s_c),
                    1.0 - smoothstep_range(2936.0, 2952.0, s_c),
                )
                w_l = min(
                    smoothstep_range(133.5, 141.0, lat_c),
                    1.0 - smoothstep_range(250.0, 276.0, lat_c),
                )
                carve_w = w_s * w_l
                if carve_w > 1e-4:
                    bed_y = -1.60
                    row[ix] = r2(min(h, h * (1.0 - carve_w) + bed_y * carve_w))
                    continue

            # 2. Floor NW DT.743 / Tan Van lowlands (-395..-22 m) & flat SE port yard pits (+22..+132 m)
            if -395.0 <= lat_c <= -20.0:
                w_s = min(
                    smoothstep_range(2095.0, 2125.0, s_c),
                    1.0 - smoothstep_range(3175.0, 3205.0, s_c),
                )
                w_l = smoothstep_range(-395.0, -355.0, lat_c)
                w = w_s * w_l
                if w > 1e-4 and h < 2.55:
                    row[ix] = r2(h + (2.55 - h) * w)
            elif 20.0 <= lat_c <= 132.5 and 2460.0 <= s_c <= 2940.0:
                w_s = min(
                    smoothstep_range(2460.0, 2480.0, s_c),
                    1.0 - smoothstep_range(2920.0, 2940.0, s_c),
                )
                w_l = 1.0 - smoothstep_range(128.0, 132.5, lat_c)
                w = w_s * w_l
                if w > 1e-4 and h < 2.65:
                    row[ix] = r2(h + (2.65 - h) * w)


def _smooth_y_series(ys: list[float], lock_first: bool = True, lock_last: bool = False) -> list[float]:
    if len(ys) < 3:
        return list(ys)
    out = list(ys)
    for _ in range(2):
        nxt = list(out)
        for i in range(1, len(out) - 1):
            nxt[i] = 0.25 * out[i - 1] + 0.50 * out[i] + 0.25 * out[i + 1]
        if lock_first:
            nxt[0] = ys[0]
        if lock_last:
            nxt[-1] = ys[-1]
        out = nxt
    return out


def _build_km03_paved_lots(
    cor: Any,
    ground: SculptedGroundSampler,
    road_strip_idx: ExactRoadStripIndex,
) -> list[dict]:
    """Build continuous Living ICD Tan Van `port_quay` concrete seawall decks & Km 03 urban/service aprons."""
    lots: list[dict] = []

    def add_lot(
        lot_id: str,
        poly: list[list[float]],
        kind: str,
        marking: str,
        y_target: float,
        min_skirt: float = 0.90,
        auto_lift: bool = True,
        max_lift_m: float = 0.35,
    ) -> None:
        c_min, hit_e = poly_min_road_clearance(poly, road_strip_idx)
        if c_min < 0.50:
            raise AssertionError(
                f"Km03 paved_lot '{lot_id}' too close to drivable road '{hit_e}': clear={c_min:.2f}m (< 0.50m)"
            )
        pts = sample_polygon_points(poly, edge_step=3.5, grid_step=6.5)
        terr_max = max(ground.sample_max_rendered_terrain_y(px, pz) for px, pz in pts)
        terr_min = min(ground.sample_ground_y(px, pz) for px, pz in pts)
        top_y = y_target
        if auto_lift and terr_max + 0.04 > top_y:
            top_y = min(y_target + max_lift_m, terr_max + 0.04)
        skirt_m = max(min_skirt, top_y - terr_min + 0.70)
        lots.append({
            "id": lot_id,
            "kind": kind,
            "marking": marking,
            "y": r2(top_y),
            "skirt_m": r2(skirt_m),
            "points_xz": poly,
        })

    # 1. LIVING ICD TAN VAN WATERFRONT CONCRETE QUAY DECKS (`kind='port_quay'`, `skirt_m=3.80 m` seawall!)
    # Outer waterfront apron (lat = 67.2..137.0 m, flush against carved river edge at 137.0 m, clear of sr_icd_port_loop_e!)
    port_quay_specs: list[tuple[str, float, float, float, float, str, float]] = [
        ("lot_km03_port_quay_s1", 2516.0, 2618.0, 74.2, 137.0, "container_lanes", 3.05),
        ("lot_km03_port_quay_c1", 2618.6, 2708.0, 67.2, 137.0, "container_lanes", 3.16),
        ("lot_km03_port_quay_c2", 2708.6, 2798.0, 67.2, 137.0, "container_lanes", 3.38),
        ("lot_km03_port_quay_n1", 2798.6, 2874.0, 67.2, 137.0, "container_lanes", 3.45),
        ("lot_km03_port_quay_n2", 2874.6, 2942.0, 67.2, 137.0, "container_lanes", 3.45),
        # South container staging yard seamlessly linking Tram Xang Nam Dong rear lot to ICD quay!
        ("lot_km03_se_nam_dong_port_yard", 2486.0, 2515.4, 46.0, 132.0, "container_lanes", 3.02),
        # Inner ICD container yard (between song_hanh_right_e_ind & sr_icd_port_loop_e inner edge lat=54.5!)
        ("lot_km03_port_inner_s", 2560.0, 2680.0, 22.8, 52.8, "container_lanes", 3.08),
        ("lot_km03_port_inner_m", 2680.6, 2808.0, 26.5, 52.8, "none", 3.35),
    ]
    for lid, s0, s1, l0, l1, mrk, yt in port_quay_specs:
        add_lot(
            lid, rect_slat_poly(cor, s0, s1, l0, l1, step_s=18.0),
            "port_quay", mrk, yt, min_skirt=3.80, auto_lift=False,
        )

    # Upper inner terrace under Cau Vuot Tan Van seating Gara Co Khi Minh Tam (s=2872, y=6.76) & stack (2908)
    add_lot(
        "lot_km03_port_inner_n",
        rect_slat_poly(cor, 2848.0, 2936.0, 26.5, 52.8, step_s=18.0),
        "concrete_forecourt", "none", 6.80, min_skirt=3.60, auto_lift=False,
    )

    # 2. SE Roadside Machinery Yards, LIVE Tram Xang Dau Nam Dong Forecourt & Upper Eatery/Garage Row!
    se_service_specs: list[tuple[str, float, float, float, float, str, float | None]] = [
        ("lot_km03_se_machinery_a", 2102.0, 2240.0, 22.4, 96.0, "none", 3.12),
        ("lot_km03_se_depot_b", 2240.6, 2376.0, 22.4, 96.0, "none", 3.05),
        # LIVE Tram Xang Dau Nam Dong (apron_nam_dong_fuel_e occupies s=2382..2508, lat=16.6..36.0, hw=5.5 -> 30.5..41.5!)
        ("lot_km03_se_nam_dong_island", 2431.0, 2459.0, 22.4, 29.0, "none", 3.01),
        ("lot_km03_se_nam_dong_service", 2402.0, 2485.4, 43.2, 96.0, "parking_bays", 3.01),
        # Upper Tan Van SE service row past sr_icd_port_loop_e exit (s=2960): Mam Vo Hoa Binh, Com Binh Dan, Gara!
        ("lot_km03_se_eatery_a", 2976.0, 3048.0, 22.8, 56.0, "parking_bays", 9.05),
        ("lot_km03_se_eatery_b", 3048.6, 3118.0, 22.8, 56.0, "none", 10.15),
        ("lot_km03_se_eatery_c", 3118.6, 3192.0, 22.8, 56.0, "none", 10.55),
    ]
    for lid, s0, s1, l0, l1, mrk, y_ovr in se_service_specs:
        yt = y_ovr if y_ovr is not None else (cor.sample_y(0.5 * (s0 + s1)) + 0.02)
        add_lot(
            lid, rect_slat_poly(cor, s0, s1, l0, l1, step_s=18.0),
            "concrete_forecourt", mrk, yt, min_skirt=1.20, auto_lift=False,
        )

    # 3. NW Tan Van Residential & Machinery Yard Concrete Forecourts (split around 5 hem alleys & DT.743!)
    # Note: sr_dt743_tan_van_w runs s=2360..2373.9 (width 13m -> clear outside s <= 2348 and s >= 2384!)
    nw_yard_specs: list[tuple[str, float, float, float, float, str, float]] = [
        ("lot_km03_nw_tanvan_01", 2102.0, 2184.4, -60.0, -22.6, "none", 3.12),
        ("lot_km03_nw_tanvan_02", 2191.6, 2286.4, -60.0, -22.6, "none", 3.08),
        ("lot_km03_nw_tanvan_03", 2293.6, 2347.0, -60.0, -22.6, "none", 3.04),
        ("lot_km03_nw_tanvan_04", 2385.0, 2498.4, -60.0, -22.6, "none", 3.01),
        ("lot_km03_nw_tanvan_05", 2505.6, 2584.0, -60.0, -22.6, "none", 3.18),
        ("lot_km03_nw_tanvan_06", 2584.6, 2654.4, -60.0, -22.6, "none", 4.15),
        ("lot_km03_nw_tanvan_07", 2661.6, 2728.0, -60.0, -22.6, "none", 5.55),
        ("lot_km03_nw_tanvan_08", 2728.6, 2834.4, -60.0, -22.6, "none", 6.50),
        ("lot_km03_nw_tanvan_09", 2841.6, 2948.0, -60.0, -22.6, "none", 7.80),
        ("lot_km03_nw_tanvan_10", 2948.6, 3050.0, -60.0, -22.6, "none", 8.95),
        ("lot_km03_nw_tanvan_11", 3050.6, 3192.0, -60.0, -22.6, "none", 10.15),
    ]
    for lid, s0, s1, l0, l1, mrk, yt in nw_yard_specs:
        add_lot(
            lid, rect_slat_poly(cor, s0, s1, l0, l1, step_s=18.0),
            "concrete_forecourt", mrk, yt, min_skirt=1.40, auto_lift=False,
        )

    return lots


def _seat_existing_km03_on_lots(sector: dict, km03_lots: list[dict], cor: Any) -> int:
    """Seat existing Km 03 Belt 1-2 buildings & port heroes flush on Km 03 concrete/quay lots!"""
    seated = 0
    lot_boxes = []
    for lot in km03_lots:
        poly = lot["points_xz"]
        xs = [p[0] for p in poly]
        zs = [p[1] for p in poly]
        lot_boxes.append((min(xs), max(xs), min(zs), max(zs), float(lot["y"]), poly))

    for b in sector["buildings"]:
        sb = float(b.get("s_m", 0.0))
        if not (2100.0 <= sb <= 3200.0) or int(b.get("belt", 1)) == 3:
            continue
        bx, _, bz = float(b["pos"][0]), float(b["pos"][1]), float(b["pos"][2])
        for x0, x1, z0, z1, ly, poly in lot_boxes:
            if x0 <= bx <= x1 and z0 <= bz <= z1 and point_in_poly_xz(bx, bz, poly):
                b["pos"][1] = r2(ly - 0.02)
                seated += 1
                break

    # Flush-seat port warehouse, terracotta villa, port admin & reposition the 4 base jib cranes cleanly onto quay lip!
    jib_idx = 0
    jib_s_targets = (2648.0, 2708.0, 2768.0, 2838.0)
    barge_idx = 0
    barge_targets = (2664.0, 2834.0)
    for h in sector["hero_placements"]:
        ha = h.get("asset", "")
        sh, lh = cor.to_slat(float(h["pos"][0]), float(h["pos"][2]))
        if not (2100.0 <= sh <= 3200.0):
            continue
        if ha == "hero_port_jib_crane_pair" and jib_idx < len(jib_s_targets):
            sj = jib_s_targets[jib_idx]
            f = cor.sample(sj, 126.5)
            # Point jib crane boom outward over moored river barges (+right) with slight lively work angle!
            yaw_out = wrap_pi(yaw_facing_dir(f["rx"], f["rz"]) + math.radians((-14.0, 12.0, -10.0, 16.0)[jib_idx]))
            h["pos"] = [r2(f["x"]), r2(_port_quay_y(sj) - 0.02), r2(f["z"])]
            h["yaw_rad"] = r4(yaw_out)
            h["yaw_deg"] = r2(math.degrees(yaw_out))
            h["s_m"] = r2(sj)
            jib_idx += 1
            seated += 1
        elif ha == "hero_river_barge_cargo" and barge_idx < len(barge_targets):
            sb_t = barge_targets[barge_idx]
            # hero_river_barge_cargo is 38.0 m X x 11.4 m Z -> yaw_facing_dir(rx, rz) berths it parallel to seawall!
            f = cor.sample(sb_t, 146.5)
            yw_b = wrap_pi(yaw_facing_dir(f["rx"], f["rz"]) + (0.0 if barge_idx == 0 else math.pi))
            h["pos"] = [r2(f["x"]), 1.80, r2(f["z"])]
            h["yaw_rad"] = r4(yw_b)
            h["yaw_deg"] = r2(math.degrees(yw_b))
            h["s_m"] = r2(sb_t)
            barge_idx += 1
            seated += 1
        elif ha in ("hero_port_warehouse_dock", "hero_tan_van_terracotta_villa", "hero_port_admin_hiproof"):
            hx, _, hz = float(h["pos"][0]), float(h["pos"][1]), float(h["pos"][2])
            for x0, x1, z0, z1, ly, poly in lot_boxes:
                if x0 <= hx <= x1 and z0 <= hz <= z1 and point_in_poly_xz(hx, hz, poly):
                    h["pos"][1] = r2(ly - 0.02)
                    seated += 1
                    break
    return seated


def _build_km03_scenic_roads(
    cor: Any,
    ground: SculptedGroundSampler,
    sector: dict,
) -> tuple[list[dict], dict]:
    """Build Km 03 deep 250 m DT.743 4-lane NW urban boulevard, NW Belt-2 collector + 5 hem alleys,
    and internal ICD Tan Van concrete container-yard haul lanes."""
    scenic_roads: list[dict] = []
    ext_meta: dict[str, Any] = {}

    # 1. Deep 250 m DT.743 4-Lane Urban Boulevard behind sr_dt743_tan_van_w barrier!
    dt_edge = next((e for e in sector["road_graph"]["edges"] if e.get("id") == "sr_dt743_tan_van_w"), None)
    if dt_edge is None:
        raise AssertionError("Missing drivable edge 'sr_dt743_tan_van_w' for Km 03 DT.743 continuation")
    pts_dt = dt_edge["control_points"]
    p_prev, p_end = pts_dt[-2], pts_dt[-1]
    tx, tz = normalize2(float(p_end[0]) - float(p_prev[0]), float(p_end[2]) - float(p_prev[2]))
    rx, rz = right_from_fwd(tx, tz)
    # Start flush with sr_dt743_tan_van_w end-cap (-0.4 m tuck, -0.015 m below asphalt) for ZERO terrain sliver!
    ox = float(p_end[0]) - tx * 0.4
    oz = float(p_end[2]) - tz * 0.4
    y0 = float(p_end[1]) - 0.015
    length_dt = 252.4
    n_seg = 13
    xz_dt = [(ox + tx * (length_dt * k / n_seg), oz + tz * (length_dt * k / n_seg)) for k in range(n_seg + 1)]
    ys_dt = []
    for k, (px, pz) in enumerate(xz_dt):
        d_k = length_dt * k / n_seg
        gy = max(ground.sample_max_rendered_terrain_y(px, pz) + 0.14, 2.68)
        blend = smoothstep_range(0.0, 42.0, d_k)
        ys_dt.append(max(y0 * (1.0 - blend) + gy * blend, ground.sample_max_rendered_terrain_y(px, pz) + 0.12))
    ys_dt = _smooth_y_series(ys_dt, lock_first=True)
    for k, (px, pz) in enumerate(xz_dt):
        if k > 0:
            ys_dt[k] = max(ys_dt[k], ground.sample_max_rendered_terrain_y(px, pz) + 0.12)
    scenic_roads.append({
        "id": "scenic_km03_dt743_ext",
        "kind": "arterial_4lane",
        "width_m": 13.0,
        "curbs": True,
        "sidewalks": True,
        "markings": "lanes_4",
        "s_m": 2360.0,
        "points_xyz": [[r2(px), r2(py), r2(pz)] for (px, pz), py in zip(xz_dt, ys_dt)],
    })
    ext_meta["dt743_ext"] = {
        "ox": ox, "oz": oz, "tx": tx, "tz": tz, "rx": rx, "rz": rz,
        "len_m": length_dt, "ys": ys_dt, "n": n_seg, "s_jct": 2360.0,
    }

    # 2. Parallel NW Tan Van Belt-2 Collector Street (lat = -68 m, split cleanly around sr_dt743_tan_van_w!)
    for rid, s0, s1 in (
        ("scenic_km03_nw_collector_s", 2108.0, 2348.0),
        ("scenic_km03_nw_collector_n", 2388.0, 3180.0),
    ):
        n_c = max(3, int(round((s1 - s0) / 24.0)))
        xz_c = [cor.xz(s0 + (s1 - s0) * (k / float(n_c)), -68.0) for k in range(n_c + 1)]
        ys_c = [max(ground.sample_max_rendered_terrain_y(px, pz) + 0.14, 2.70) for px, pz in xz_c]
        ys_c = _smooth_y_series(ys_c, lock_first=False, lock_last=False)
        for idx_y, (px, pz) in enumerate(xz_c):
            ys_c[idx_y] = max(ys_c[idx_y], ground.sample_max_rendered_terrain_y(px, pz) + 0.12)
        scenic_roads.append({
            "id": rid,
            "kind": "collector_asphalt",
            "width_m": 8.5,
            "curbs": True,
            "sidewalks": True,
            "markings": "center_dash",
            "points_xyz": [[r2(px), r2(py), r2(pz)] for (px, pz), py in zip(xz_c, ys_c)],
        })

    # 3. Five Perpendicular 5.2 m Concrete NW Tan Van `hem` Alleys connecting Song Hanh NW to Belt-2 collector!
    hem_lats = (-21.5, -26.0, -45.0, -68.0)
    for idx_h, s_h in enumerate(NW_HEM_STATIONS_KM03):
        ry_h = cor.sample_y(s_h)
        xz_h = [cor.xz(s_h, lh) for lh in hem_lats]
        ys_h = []
        for lh, (px, pz) in zip(hem_lats, xz_h):
            if lh >= -26.5:
                ys_h.append(ry_h + 0.04)
            else:
                ys_h.append(max(ground.sample_max_rendered_terrain_y(px, pz) + 0.11, 2.68))
        scenic_roads.append({
            "id": f"scenic_km03_nw_hem_{idx_h + 1:02d}",
            "kind": "alley_concrete",
            "width_m": 5.2,
            "curbs": False,
            "sidewalks": False,
            "markings": "none",
            "s_m": s_h,
            "points_xyz": [[r2(px), r2(py), r2(pz)] for (px, pz), py in zip(xz_h, ys_h)],
        })

    # 4. Internal ICD Tan Van Concrete Port Haul Lanes (branching off sr_icd_port_loop_e straight to quay cranes!)
    for idx_p, s_pl in enumerate(PORT_CROSS_LANES_KM03):
        yq = _port_quay_y(s_pl) + 0.03
        lats_p = (66.5, 86.0, 108.0, 124.0)
        scenic_roads.append({
            "id": f"scenic_km03_port_lane_{idx_p + 1:02d}",
            "kind": "alley_concrete",
            "width_m": 8.0,
            "curbs": False,
            "sidewalks": False,
            "markings": "none",
            "s_m": s_pl,
            "points_xyz": [[r2(cor.xz(s_pl, lp)[0]), r2(yq), r2(cor.xz(s_pl, lp)[1])] for lp in lats_p],
        })

    # Longitudinal quay-apron crane haul road running s = 2,535..2,930 m at lat = 117.5 m!
    s_ql = [2535.0, 2610.0, 2690.0, 2770.0, 2850.0, 2930.0]
    scenic_roads.append({
        "id": "scenic_km03_port_quay_apron_lane",
        "kind": "alley_concrete",
        "width_m": 7.5,
        "curbs": False,
        "sidewalks": False,
        "markings": "none",
        "s_m": 2730.0,
        "points_xyz": [[r2(cor.xz(sq, 117.5)[0]), r2(_port_quay_y(sq) + 0.03), r2(cor.xz(sq, 117.5)[1])] for sq in s_ql],
    })

    return scenic_roads, ext_meta


def _interp_ext_y(ext: dict, dist_m: float) -> float:
    u = clamp(dist_m / max(ext["len_m"], 1.0), 0.0, 1.0) * ext["n"]
    i0 = min(ext["n"] - 1, max(0, int(math.floor(u))))
    t = u - i0
    ys = ext["ys"]
    return ys[i0] * (1.0 - t) + ys[i0 + 1] * t


def _update_km03_horizon_ribbons(cor: Any, sector: dict) -> None:
    """Preserve Km 01 + Km 02 ribbons untouched; upgrade Km 03 (2,100..3,200 m) to NW Di An/Tan Van
    urban skyline (bowing cleanly to -430 m behind DT.743's 250 m endpoint at lat=-375 m!) and SE
    far-bank Dong Nai forest (`band='river_forest'`, lat=+310..+345 m cleanly behind water polygon!)."""
    ribbons: list[dict] = []

    def emit(rid: str, s_vals: list[float], lat_fn: Any, band: str, yb: float, hm: float, tm: float, hf: float) -> None:
        pts = [[r2(cor.xz(sv, lat_fn(sv))[0]), r2(cor.xz(sv, lat_fn(sv))[1])] for sv in s_vals]
        ribbons.append({
            "id": rid, "band": band, "y_base": r2(yb), "height_m": r2(hm),
            "tile_m": r2(tm), "haze_factor": r2(hf), "points_xz": pts,
        })

    # Keep Km 01 + Km 02 ribbons + SW cap 100% verbatim!
    keep_ids = {
        "horizon_km01_thuduc_nw", "horizon_km01_thuduc_se", "horizon_km01_saigon_sw_cap",
        "horizon_km02_kcn_dian_nw", "horizon_km02_doi_den_hung_se",
    }
    for r_old in sector.get("horizon_25d_ribbons", []):
        if r_old.get("id") in keep_ids:
            ribbons.append(r_old)

    # Km 03 NW Di An / Tan Van Urban Skyline (meets Km 02 -290 m @ s=2100, bows out to -435 m behind DT.743!)
    s_km3 = [2100.0, 2220.0, 2360.0, 2500.0, 2650.0, 2820.0, 3000.0, 3200.0]
    emit(
        "horizon_km03_tanvan_dian_nw", s_km3,
        lambda s: -290.0 - 145.0 * math.exp(-((s - 2375.0) / 185.0) ** 2) - 45.0 * smoothstep_range(2800.0, 3200.0, s),
        "urban", -17.0, 76.0, 260.0, 0.37,
    )

    # Km 03 SE Far-Bank Dong Nai River Forest (meets Km 02 +275 m @ s=2100, arcs cleanly behind river +255 m!)
    emit(
        "horizon_km03_dongnai_farbank_se", s_km3,
        lambda s: 275.0 + 70.0 * smoothstep_range(2120.0, 2520.0, s),
        "river_forest", -16.0, 72.0, 280.0, 0.37,
    )

    # Seamless Stages 4..5 perimeter continuations + NE Bien Hoa cap (s = 3,200..5,500 m)
    emit(
        "horizon_stg4_5_bienhoa_nw", [3200.0, 3650.0, 4150.0, 4650.0, 5150.0, 5500.0],
        lambda s: -335.0 - 55.0 * smoothstep_range(3200.0, 4000.0, s),
        "urban", -16.0, 78.0, 260.0, 0.38,
    )
    emit(
        "horizon_stg4_5_river_se", [3200.0, 3650.0, 4150.0, 4650.0, 5150.0, 5500.0],
        lambda s: 345.0 + 65.0 * smoothstep_range(3400.0, 4200.0, s),
        "river_forest", -16.0, 72.0, 280.0, 0.38,
    )
    emit(
        "horizon_km05_bienhoa_ne_cap", [5480.0, 5480.0, 5480.0, 5480.0, 5480.0],
        lambda _s: 0.0, "urban", -16.0, 78.0, 260.0, 0.38,
    )
    ribbons[-1]["points_xz"] = [
        [r2(cor.xz(5480.0, l_v)[0]), r2(cor.xz(5480.0, l_v)[1])]
        for l_v in (-380.0, -190.0, 0.0, 190.0, 380.0)
    ]
    sector["horizon_25d_ribbons"] = ribbons


def apply_km03_realism(
    cor: Any,
    bm: dict,
    edge_idx: Any,
    road_strip_idx: ExactRoadStripIndex,
    meta: dict,
    sector: dict,
    base_mod: Any,
    all_footprints: dict[str, tuple[float, float]],
) -> dict:
    """Apply complete Km 03 (s = 2,100..3,200 m) v0.2.2 Living Port & Urban Overhaul cleanly on top of Km 01+02."""
    rng = random.Random(20260324)

    # 1. Carve ICD Dong Nai riverbed (-1.60 m) & stabilize NW DT.743 / flat port DEM pits
    _stabilize_km03_port_and_river_dem(cor, sector)
    dem = base_mod.DemSampler(bm, dict(sector["dem_heightfield"]))
    ground = SculptedGroundSampler(
        dem, sector["hero_placements"], sector["road_graph"]["edges"], base_mod.sample_edge_catmull_xz
    )

    # 2. Continuous Km 03 paved_lots (`port_quay` seawall decks + SE/NW urban/service concrete forecourts)
    km03_lots = _build_km03_paved_lots(cor, ground, road_strip_idx)
    sector.setdefault("paved_lots", []).extend(km03_lots)
    seated_km03 = _seat_existing_km03_on_lots(sector, km03_lots, cor)

    lot_boxes = []
    for lot in km03_lots:
        poly = lot["points_xz"]
        xs = [p[0] for p in poly]
        zs = [p[1] for p in poly]
        lot_boxes.append((min(xs), max(xs), min(zs), max(zs), float(lot["y"]), poly))

    def query_lot_y(px: float, pz: float) -> float | None:
        for x0, x1, z0, z1, ly, poly in lot_boxes:
            if x0 <= px <= x1 and z0 <= pz <= z1 and point_in_poly_xz(px, pz, poly):
                return ly
        return None

    # 3. Km 03 scenic_roads (250 m DT.743 4-lane NW blvd, NW collector + 5 hem alleys, internal ICD port haul lanes)
    km03_scenic, ext_meta = _build_km03_scenic_roads(cor, ground, sector)
    sector.setdefault("scenic_roads", []).extend(km03_scenic)
    scenic_idx = ScenicRoadClearanceIndex(km03_scenic)

    # Prune ONLY sparse Km 03 Belt 2-3 placeholders colliding with new scenic roads OR inside new 5-high quay canyons
    # (Preserves >=1 of every Stage 3 GLB so 100% unique GLB catalog stays intact!)
    kept_b: list[dict] = []
    pruned_b = 0
    for b in sector["buildings"]:
        sb = float(b.get("s_m", 0.0))
        belt_b = int(b.get("belt", 1))
        if 2100.0 < sb <= 3200.0 and belt_b >= 2:
            bx, _, bz = float(b["pos"][0]), float(b["pos"][1]), float(b["pos"][2])
            sc_c, lc_c = cor.to_slat(bx, bz)
            # Clear sparse Belt-2/3 container placeholders inside the new dense 5-high ICD quay zone (s=2520..2940, lat=72..135)
            # while keeping all s < 2520 & s > 2940 stacks + kit_vn_belt3_port_horizon!
            if 2525.0 <= sc_c <= 2940.0 and 72.0 <= lc_c <= 134.0 and b["asset"] in (
                "kit_vn_container_stack_4h_a", "kit_vn_container_stack_4h_b",
                "kit_vn_container_stack_3h_lshape", "kit_vn_belt3_port_horizon",
            ):
                pruned_b += 1
                continue
            bw, bd = all_footprints[b["asset"]]
            sc_xz = float(b["scale"][0])
            corners_b = base_mod.obb_corners_xz(bx, bz, bw * sc_xz, bd * sc_xz, float(b["yaw_rad"]))
            if scenic_idx.min_clearance(bx, bz)[0] < 0.8 or any(
                scenic_idx.min_clearance(px, pz)[0] < 0.5 for px, pz in corners_b
            ):
                pruned_b += 1
                continue
        kept_b.append(b)
    sector["buildings"] = kept_b

    # Prune ONLY foliage landing on new Km 03 scenic roads or inside the paved ICD port quay deck!
    kept_f: list[dict] = []
    pruned_f = 0
    for f_it in sector["foliage"]:
        sf = float(f_it.get("s_m", 0.0))
        if 2100.0 < sf <= 3200.0:
            fx, _, fz = float(f_it["pos"][0]), float(f_it["pos"][1]), float(f_it["pos"][2])
            sc_c, lc_c = cor.to_slat(fx, fz)
            if 2515.0 <= sc_c <= 2945.0 and lc_c >= 66.0:
                pruned_f += 1
                continue
            if abs(lc_c) >= 24.5 and scenic_idx.min_clearance(fx, fz)[0] < 1.2:
                pruned_f += 1
                continue
        kept_f.append(f_it)
    sector["foliage"] = kept_f

    # 4. Add LIVING ICD PORT HEROES: +2 Yellow Quay Jib Cranes, +2 Orange RTG Cranes, +3 Moored River Barges!
    added_heroes: dict[str, int] = {}

    def add_hero_raw(hid: str, asset: str, x: float, y: float, z: float, yaw_rad: float, s_m: float, extra: dict | None = None) -> None:
        yw = wrap_pi(yaw_rad)
        h: dict = {
            "id": hid,
            "asset": asset,
            "asset_type": asset,
            "glb_path": base_mod.ASSET_PATHS[asset],
            "pos": [r2(x), r2(y), r2(z)],
            "yaw_rad": r4(yw),
            "yaw_deg": r2(math.degrees(yw)),
            "scale": [1.0, 1.0, 1.0],
            "s_m": r2(s_m),
        }
        if extra:
            h.update(extra)
        sector["hero_placements"].append(h)
        added_heroes[asset] = added_heroes.get(asset, 0) + 1

    # 4a. +2 Yellow Quay Jib Cranes flanking the south & north ICD wharf berths (lat = 127.0 m, facing river!)
    for idx_yc, s_yc, ang_off in ((1, 2566.0, 15.0), (2, 2902.0, -18.0)):
        f = cor.sample(s_yc, 127.0)
        yw_c = wrap_pi(yaw_facing_dir(f["rx"], f["rz"]) + math.radians(ang_off))
        add_hero_raw(
            f"hero_km03_port_jib_yellow_{idx_yc:02d}", "hero_port_jib_crane_yellow",
            f["x"], _port_quay_y(s_yc) - 0.02, f["z"], yw_c, s_yc,
        )

    # 4b. +2 Orange RTG Gantry Cranes positioned cleanly in open ICD terminal slots (zero SAT overlap!)
    for idx_rtg, s_rtg, lat_rtg in ((1, 2682.0, 106.0), (2, 2862.0, 102.0)):
        f = cor.sample(s_rtg, lat_rtg)
        yw_r = wrap_pi(yaw_facing_dir(f["rx"], f["rz"]))
        add_hero_raw(
            f"hero_km03_rtg_crane_{idx_rtg:02d}", "hero_rtg_gantry_crane_orange",
            f["x"], _port_quay_y(s_rtg) - 0.02, f["z"], yw_r, s_rtg,
        )

    # 4c. +3 Moored River Barges (1 Crane Barge + 2 Tug Barges -> 5 total moored barges flush along fenders @ Y = 1.80 m!)
    # Note: hero_river_crane_barge (11.84 W_x x 36.0 D_z) & hero_river_tug_barge (10.90 W_x x 38.22 D_z) have long axis along Z!
    for idx_b, (hid, asset_b, sb_m, lat_b, flip) in enumerate((
        ("hero_km03_icd_crane_barge_01", "hero_river_crane_barge", 2572.0, 146.8, False),
        ("hero_km03_icd_tug_barge_01", "hero_river_tug_barge", 2748.0, 147.2, True),
        ("hero_km03_icd_tug_barge_02", "hero_river_tug_barge", 2904.0, 147.8, False),
    )):
        f = cor.sample(sb_m, lat_b)
        yw_b = wrap_pi(yaw_facing_dir(f["tx"], f["tz"]) + (math.pi if flip else 0.0))
        add_hero_raw(hid, asset_b, f["x"], base_mod.WATER_Y_M, f["z"], yw_b, sb_m)

    # 5. Build full 2D SAT OBB registry across ALL existing heroes (incl. newly added port cranes/barges) & buildings
    sat_obbs: list[tuple[float, float, float, float, float]] = []
    skip_heroes = {
        "hero_gantry_qcvn_km01",
        "hero_tan_van_overpass_gantry",
        "hero_bridge_entry_gantry",
        "hero_vungtau_qcvn_gantry",
        "hero_metro_viaduct_span",
    }
    for h in sector["hero_placements"]:
        ha = h["asset"]
        if ha in skip_heroes:
            continue
        sat_obbs.append(base_mod.hero_world_obb(h, extra_pad=0.8))
    for b in sector["buildings"]:
        bw, bd = all_footprints[b["asset"]]
        sc_xz = float(b["scale"][0])
        sat_obbs.append((float(b["pos"][0]), float(b["pos"][2]), bw * sc_xz, bd * sc_xz, float(b["yaw_rad"])))

    km03_prop_xy: list[tuple[float, float, float]] = []
    equip_props_to_protect = {
        "prop_vn_reach_stacker_port",
        "prop_vn_parked_container_tractor",
        "prop_vn_parked_flatbed_truck",
        "prop_vn_bus_stop_shelter",
        "prop_vn_billboard_frame_bare",
        "prop_vn_billboard_safety_mono",
        "prop_vn_telecom_tower_lattice",
    }
    for p in sector["props"]:
        sp = float(p.get("s_m", 0.0))
        if 2090.0 <= sp <= 3210.0:
            px_e, _, pz_e = float(p["pos"][0]), float(p["pos"][1]), float(p["pos"][2])
            km03_prop_xy.append((px_e, pz_e, 2.8))
            pa = p.get("asset", "")
            if pa in equip_props_to_protect and pa in all_footprints:
                ew_p, ed_p = all_footprints[pa]
                sat_obbs.append((px_e, pz_e, ew_p, ed_p, float(p.get("yaw_rad", 0.0))))
                # Also flush-seat existing Km 03 port equipment onto our concrete quay / forecourt lots!
                ly_e = query_lot_y(px_e, pz_e)
                if ly_e is not None and pa in ("prop_vn_reach_stacker_port", "prop_vn_parked_container_tractor"):
                    p["pos"][1] = r2(ly_e - 0.01)

    emitted_paths: set[str] = {
        str(x["asset"])
        for arr_k in ("buildings", "props", "foliage")
        for x in sector.get(arr_k, [])
        if "asset_path" in x
    }
    tint_i = 0
    added_bldgs: dict[str, int] = {}
    added_props: dict[str, int] = {}
    added_foliage: dict[str, int] = {}

    def row_asset_for_tile(px: float, pz: float) -> str:
        tx = int(math.floor(px / 100.0))
        tz = int(math.floor(pz / 100.0))
        return "kit_vn_alley_shophouse_row_a" if ((tx + tz) % 2 == 0) else "kit_vn_alley_shophouse_row_b"

    def try_add_bldg(
        cx: float,
        cz: float,
        yaw_rad: float,
        asset: str,
        s_m: float,
        belt: int,
        sc_xz: float = 1.0,
        sc_y: float = 1.0,
        min_drivable: float = 2.2,
        min_scenic: float = 1.0,
        pad_obb: float = 0.8,
        y_override: float | None = None,
        check_scenic: bool = True,
    ) -> bool:
        nonlocal tint_i
        bw, bd = all_footprints[asset]
        ew, ed = bw * sc_xz, bd * sc_xz
        yw = wrap_pi(yaw_rad)
        corners = base_mod.obb_corners_xz(cx, cz, ew, ed, yw)
        if edge_idx.min_clearance(cx, cz)[0] < min_drivable:
            return False
        for px, pz in corners:
            if edge_idx.min_clearance(px, pz)[0] < min_drivable:
                return False
            if check_scenic and scenic_idx.min_clearance(px, pz)[0] < min_scenic:
                return False
        if check_scenic and scenic_idx.min_clearance(cx, cz)[0] < min_scenic:
            return False

        cand = (cx, cz, ew, ed, yw)
        for prev in sat_obbs:
            if base_mod.obb_overlap_sat(cand, prev, pad=pad_obb):
                return False

        if y_override is not None:
            yg = y_override
        else:
            ly = query_lot_y(cx, cz)
            if ly is not None:
                yg = ly - 0.02
            else:
                ys_c = [ground.sample_ground_y(cx, cz)] + [ground.sample_ground_y(px, pz) for px, pz in corners]
                yg = max(base_mod.WATER_Y_M + 0.50, min(ys_c) - 0.14)

        tint = ST_TINTS_KM03[tint_i % len(ST_TINTS_KM03)]
        tint_i += 1
        item: dict = {
            "asset": asset,
            "asset_type": asset,
            "pos": [r2(cx), r2(yg), r2(cz)],
            "yaw_rad": r4(yw),
            "yaw_deg": r2(math.degrees(yw)),
            "scale": [r2(sc_xz), r2(sc_y), r2(sc_xz)],
            "tint_rgb": [r2(tint[0]), r2(tint[1]), r2(tint[2])],
            "s_m": r2(s_m),
            "belt": belt,
        }
        if belt == 3:
            item["is_skyline"] = True
        if asset not in emitted_paths and asset in V022_ASSET_PATHS:
            item["asset_path"] = V022_ASSET_PATHS[asset]
            emitted_paths.add(asset)
        sector["buildings"].append(item)
        sat_obbs.append(cand)
        added_bldgs[asset] = added_bldgs.get(asset, 0) + 1
        return True

    def add_prop_raw(asset: str, x: float, y: float, z: float, yaw_rad: float, s_m: float, extra: dict | None = None) -> None:
        yw = wrap_pi(yaw_rad)
        item: dict = {
            "asset": asset,
            "asset_type": asset,
            "prop_type": asset,
            "pos": [r2(x), r2(y), r2(z)],
            "yaw_rad": r4(yw),
            "yaw_deg": r2(math.degrees(yw)),
            "s_m": r2(s_m),
        }
        if asset not in emitted_paths and asset in V022_ASSET_PATHS:
            item["asset_path"] = V022_ASSET_PATHS[asset]
            emitted_paths.add(asset)
        if extra:
            item.update(extra)
        sector["props"].append(item)
        added_props[asset] = added_props.get(asset, 0) + 1

    # 6. LIVING ICD TAN VAN RIVER PORT — 5-HIGH CONTAINER CANYONS, WEIGHBRIDGES, FENDERS, CARGO, CONVOYS & FLOODLIGHTS!
    # 6a. 22 Seamless Quay Edge Modules (`prop_vn_port_quay_bollard_fender`, 18 m each along lat=136.5 m, +Z facing river!)
    for idx_q in range(23):
        sq = 2527.0 + idx_q * 18.0
        if sq > 2934.0:
            break
        f = cor.sample(sq, 136.5)
        yw_q = wrap_pi(yaw_facing_dir(f["rx"], f["rz"]))
        # Top of concrete capping beam is at local Y = +0.72 m -> seat at quay_top_y - 0.70 m so curb & bollards sit flush!
        add_prop_raw("prop_vn_port_quay_bollard_fender", f["x"], _port_quay_y(sq) - 0.70, f["z"], yw_q, sq)

    # 6b. 2 Drive-Over Port Weighbridge & Checker Booths (`kit_vn_port_weighbridge_booth`, 16x6.2 m, 0 collider)
    # Placed right beside `hero_port_gate_tan_phuc` inbound & near `hero_port_admin_hiproof` outbound!
    for s_wb, lat_wb in ((2564.0, 81.0), (2882.0, 74.0)):
        f = cor.sample(s_wb, lat_wb)
        # X-axis is 14 m weigh deck -> yaw_facing_dir(rx, rz) aligns deck parallel to +s with checker booth on landward side!
        try_add_bldg(
            f["x"], f["z"], yaw_facing_dir(f["rx"], f["rz"]), "kit_vn_port_weighbridge_booth", s_wb, belt=2,
            min_drivable=2.4, min_scenic=0.8, pad_obb=0.6, y_override=_port_quay_y(s_wb) - 0.02,
        )

    # 6c. 11-14 Dense 5-High Container Canyon Blocks (`kit_vn_port_container_canyon_5h`, 28x14 m, H=13.0 m, 1 mat!)
    # Organized in Esri-z17 satellite-verified parallel terminal rows separated by crisp concrete haul lanes!
    canyon_specs: list[tuple[float, float, bool]] = [
        # (s_m, lat_m, rot_90_perp_to_quay)
        # South staging yard behind Tram Xang Nam Dong
        (2502.0, 102.0, False),
        (2524.0, 84.0, False),
        # South ICD terminal bay (between s=2525 and cross-lane s=2592)
        (2530.0, 104.0, False),
        (2564.0, 104.0, False),
        # Central-South ICD terminal canyon (between Warehouse Dock s=2620 & cross-lane s=2748)
        (2660.0, 82.0, False),
        (2704.0, 82.0, False),
        (2718.0, 102.0, False),
        # Central-North ICD terminal canyon (cleanly clear of reach stacker @ s=2752, lat=105!)
        (2778.0, 104.0, False),
        (2818.0, 104.0, False),
        (2858.0, 84.0, False),
        # North ICD quay canyon (between cross-lane s=2862 & north quay wall s=2942)
        (2900.0, 84.0, False),
        (2900.0, 104.0, False),
        (2930.0, 84.0, False),
        # Inner ICD container yard (between Song Hanh SE & sr_icd_port_loop_e, visible from Cau Vuot Tan Van!)
        (2714.0, 36.5, False),
        (2756.0, 36.5, False),
        (2792.0, 36.5, False),
    ]
    for idx_c, (sc_m, lat_c, perp) in enumerate(canyon_specs):
        f = cor.sample(sc_m, lat_c)
        if perp:
            yw_c = wrap_pi(yaw_facing_dir(f["tx"], f["tz"]))
        else:
            yw_c = wrap_pi(yaw_facing_dir(f["rx"], f["rz"]) + (math.pi if idx_c % 2 == 1 else 0.0))
        yq_c = query_lot_y(f["x"], f["z"])
        if yq_c is None:
            yq_c = _port_quay_y(sc_m)
        try_add_bldg(
            f["x"], f["z"], yw_c, "kit_vn_port_container_canyon_5h", sc_m, belt=2,
            min_drivable=2.6, min_scenic=0.9, pad_obb=0.9, y_override=yq_c - 0.02,
        )

    # 6d. 6-8 Port Freight Cargo Stacks (`prop_vn_port_cargo_stack`, 8.2x5.8 m, 1 mat, 0 collider)
    cargo_specs: list[tuple[float, float, float]] = [
        (2538.0, 96.0, 0.0),
        (2574.0, 110.0, 0.4),
        (2614.0, 110.0, 0.0),
        (2634.0, 110.0, 1.57),
        (2734.0, 114.0, 0.0),
        (2842.0, 108.0, 0.0),
        (2882.0, 110.0, 1.57),
        (2924.0, 110.0, 0.0),
    ]
    for sc_s, lc_s, ang_s in cargo_specs:
        f = cor.sample(sc_s, lc_s)
        yw_cs = wrap_pi(yaw_facing_dir(f["rx"], f["rz"]) + ang_s)
        pw, pd = all_footprints["prop_vn_port_cargo_stack"]
        pobb = (f["x"], f["z"], pw, pd, yw_cs)
        if edge_idx.min_clearance(f["x"], f["z"])[0] >= 2.2 and all(
            not base_mod.obb_overlap_sat(pobb, obb, pad=0.3) for obb in sat_obbs
        ):
            add_prop_raw("prop_vn_port_cargo_stack", f["x"], _port_quay_y(sc_s) - 0.01, f["z"], yw_cs, sc_s)
            sat_obbs.append(pobb)

    # 6e. 6-8 Queued Container Trailer Convoys (`prop_vn_port_trailer_convoy`, 2.79x28.5 m, 2 mats, 0 collider)
    # Note: 28.5 m length runs along Z -> yaw_facing_dir(tx, tz) aligns convoy along haul lane!
    convoy_specs: list[tuple[float, float, bool, bool]] = [
        # (s_m, lat_m, along_cross_lane, reverse)
        (2592.0, 96.0, True, False),
        (2620.0, 71.5, False, False),
        (2666.0, 71.5, False, False),
        (2724.0, 71.5, False, True),
        (2748.0, 94.0, True, True),
        (2792.0, 117.5, False, False),
        (2848.0, 71.5, False, False),
        (2892.0, 117.5, False, True),
        (2676.0, 48.0, False, False),
    ]
    for sc_t, lc_t, is_cross, rev in convoy_specs:
        f = cor.sample(sc_t, lc_t)
        if is_cross:
            yw_t = wrap_pi(yaw_facing_dir(f["rx"], f["rz"]) + (math.pi if rev else 0.0))
        else:
            yw_t = wrap_pi(yaw_facing_dir(f["tx"], f["tz"]) + (math.pi if rev else 0.0))
        pw, pd = all_footprints["prop_vn_port_trailer_convoy"]
        pobb = (f["x"], f["z"], pw, pd, yw_t)
        corners_t = base_mod.obb_corners_xz(*pobb)
        if (
            edge_idx.min_clearance(f["x"], f["z"])[0] >= 2.2
            and all(edge_idx.min_clearance(cx_t, cz_t)[0] >= 2.0 for cx_t, cz_t in corners_t)
            and all(not base_mod.obb_overlap_sat(pobb, obb, pad=0.4) for obb in sat_obbs)
        ):
            yq_t = query_lot_y(f["x"], f["z"])
            if yq_t is None:
                yq_t = _port_quay_y(sc_t)
            add_prop_raw("prop_vn_port_trailer_convoy", f["x"], yq_t + 0.02, f["z"], yw_t, sc_t)
            sat_obbs.append(pobb)

    # 6f. 5 Highmast Port Floodlight Towers illuminating the container canyons & quay wall at night!
    for s_fl, lat_fl in ((2542.0, 122.0), (2636.0, 122.0), (2736.0, 122.0), (2826.0, 122.0), (2918.0, 122.0)):
        f = cor.sample(s_fl, lat_fl)
        yw_fl = wrap_pi(yaw_facing_dir(-f["rx"], -f["rz"]))
        add_prop_raw("prop_vn_highmast_floodlight", f["x"], _port_quay_y(s_fl) - 0.02, f["z"], yw_fl, s_fl)

    # 7. Dress the Deep 250 m DT.743 4-Lane NW Urban Boulevard (both sides: shophouses, Belt-2 blocks, lamps, poles, trees!)
    dt = ext_meta["dt743_ext"]
    ox, oz = dt["ox"], dt["oz"]
    tx, tz = dt["tx"], dt["tz"]
    rx, rz = dt["rx"], dt["rz"]
    len_dt = dt["len_m"]
    # Width 13.0 m -> half 6.5 + 0.26 curb + 2.20 sidewalk = 8.96 m -> shophouse row center at 16.4 m!
    d = 18.0
    while d <= len_dt - 14.0:
        y_rd = _interp_ext_y(dt, d)
        for side in (-1.0, 1.0):
            px = ox + tx * d + rx * (side * 16.4)
            pz = oz + tz * d + rz * (side * 16.4)
            try_add_bldg(
                px, pz, yaw_facing_dir(-rx * side, -rz * side), row_asset_for_tile(px, pz), 2360.0, belt=2,
                sc_xz=1.0, sc_y=round(rng.uniform(0.95, 1.06), 2), min_drivable=2.6, min_scenic=1.0, pad_obb=1.0,
                y_override=min(y_rd, ground.sample_ground_y(px, pz)) - 0.10,
            )
        d += 31.0

    # Belt-2 neighborhood blocks behind DT.743 frontage
    d = 30.0
    while d <= len_dt - 20.0:
        for side in (-1.0, 1.0):
            px = ox + tx * d + rx * (side * 42.5)
            pz = oz + tz * d + rz * (side * 42.5)
            try_add_bldg(
                px, pz, yaw_facing_dir(-rx * side, -rz * side), "kit_vn_belt2_neighborhood_block", 2360.0, belt=2,
                sc_xz=round(rng.uniform(0.96, 1.05), 2), sc_y=round(rng.uniform(0.94, 1.12), 2),
                min_drivable=3.5, min_scenic=1.5, pad_obb=1.5,
            )
        d += 44.0

    # DT.743 Streetlamps, utility poles + wires & shade trees along both sidewalks
    yaw_dt_fwd = base_mod.yaw_from_tangent(tx, tz)
    yaw_dt_rev = wrap_pi(yaw_dt_fwd + math.pi)
    d = 14.0
    while d <= len_dt - 12.0:
        y_rd = _interp_ext_y(dt, d) + 0.13
        for side, yw_l in ((1.0, yaw_dt_fwd), (-1.0, yaw_dt_rev)):
            px = ox + tx * d + rx * (side * 7.45)
            pz = oz + tz * d + rz * (side * 7.45)
            if edge_idx.min_clearance(px, pz)[0] >= 2.2:
                add_prop_raw("prop_vn_lamp_single_curved", px, y_rd, pz, yw_l, 2360.0)
        d += 36.0

    dt_poles: list[list[float]] = []
    d = 24.0
    while d <= len_dt - 14.0:
        y_rd = _interp_ext_y(dt, d) + 0.13
        px = ox + tx * d + rx * 8.45
        pz = oz + tz * d + rz * 8.45
        if edge_idx.min_clearance(px, pz)[0] >= 2.4:
            add_prop_raw("prop_vn_utility_pole", px, y_rd, pz, yaw_dt_fwd, 2360.0)
            dt_poles.append([r2(px), r2(y_rd), r2(pz)])
        d += 46.0
    if len(dt_poles) >= 2:
        sector.setdefault("overhead_wires", []).append({
            "id": "wires_km03_dt743_ext",
            "poles_xyz": dt_poles,
            "wire_heights_m": [7.55, 8.20],
            "sag_m": 0.48,
        })

    d = 28.0
    t_idx = 0
    while d <= len_dt - 16.0:
        y_rd = _interp_ext_y(dt, d) + 0.13
        for side in (-1.0, 1.0):
            px = ox + tx * d + rx * (side * 8.15)
            pz = oz + tz * d + rz * (side * 8.15)
            if edge_idx.min_clearance(px, pz)[0] >= 2.4:
                if all(not base_mod.obb_overlap_sat((px, pz, 1.8, 1.8, 0.0), obb, pad=0.25) for obb in sat_obbs):
                    t_asset = "tree_vn_tamarind_overhang" if (t_idx % 2 == 0) else "tree_vn_oil_shade"
                    sc = round(rng.uniform(0.92, 1.14), 2)
                    sector["foliage"].append({
                        "asset": t_asset, "asset_type": t_asset,
                        "pos": [r2(px), r2(y_rd), r2(pz)],
                        "yaw_rad": r4(wrap_pi(rng.uniform(-math.pi, math.pi))),
                        "yaw_deg": r2(rng.uniform(-180.0, 180.0)),
                        "scale": [sc, round(sc * 1.02, 2), sc], "s_m": 2360.0,
                    })
                    added_foliage[t_asset] = added_foliage.get(t_asset, 0) + 1
                    t_idx += 1
        d += 36.0

    # 8. NW Tan Van Belt-2 Urban Backfill along lat = -68 m collector & outer Belt 2 (lat = -84..-145 m!)
    for idx_nw, s_nw in enumerate(range(2122, 3172, 38)):
        sf = float(s_nw)
        if abs(sf - 2368.0) < 34.0:
            continue
        px, pz = cor.xz(sf, -83.0)
        try_add_bldg(
            px, pz, cor.nw_face_yaw(sf), row_asset_for_tile(px, pz), sf, belt=2,
            sc_xz=1.0, sc_y=round(rng.uniform(0.94, 1.06), 2), min_drivable=3.0, min_scenic=1.1, pad_obb=1.2,
        )
        if idx_nw % 2 == 0:
            px2, pz2 = cor.xz(sf + 10.0, -112.0)
            try_add_bldg(
                px2, pz2, cor.nw_face_yaw(sf) if (idx_nw % 4 == 0) else cor.se_face_yaw(sf),
                "kit_vn_belt2_neighborhood_block", sf, belt=2,
                sc_xz=round(rng.uniform(0.95, 1.06), 2), sc_y=round(rng.uniform(0.92, 1.14), 2),
                min_drivable=4.0, min_scenic=1.6, pad_obb=1.6,
            )

    # 9. Authentic VN Sidewalk Life Micro-Props (co-located in 4 focal Km 03 zones for low DC, >= 1.95 m road clear!)
    def can_place_micro(px: float, pz: float, asset: str, yaw_rad: float, min_drv: float = 1.95, min_sep: float = 2.8) -> bool:
        pw, pd = all_footprints[asset]
        yw = wrap_pi(yaw_rad)
        corners = base_mod.obb_corners_xz(px, pz, pw, pd, yw)
        if edge_idx.min_clearance(px, pz)[0] < min_drv:
            return False
        for cx_p, cz_p in corners:
            if edge_idx.min_clearance(cx_p, cz_p)[0] < min_drv:
                return False
            if scenic_idx.min_clearance(cx_p, cz_p)[0] < 0.6:
                return False
        pobb = (px, pz, pw, pd, yw)
        for obb in sat_obbs:
            if base_mod.obb_overlap_sat(pobb, obb, pad=0.15):
                return False
        for ox_m, oz_m, kr in km03_prop_xy:
            if math.hypot(px - ox_m, pz - oz_m) < max(min_sep, kr):
                return False
        return True

    def y_lot_or_road(px: float, pz: float, s_m: float) -> float:
        ly = query_lot_y(px, pz)
        return ly if ly is not None else (cor.sample_y(s_m) + 0.02)

    # 9a. Motorbike rows (8-10 clusters at Nga Ba Tan Van, Tram Xang Nam Dong, Gara Minh Tam & Com Binh Dan!)
    moto_km03 = [
        (2332.0, -25.0), (2392.0, -25.0), (2422.0, 46.5), (2468.0, 46.5),
        (2866.0, 29.0), (2994.0, 25.5), (3022.0, 25.5), (3084.0, 25.5),
        (3114.0, 25.5), (2510.0, -25.0),
    ]
    for sm, lm in moto_km03:
        if added_props.get("prop_vn_motorbike_row", 0) >= 10:
            break
        px, pz = cor.xz(sm, lm)
        ywm = cor.nw_face_yaw(sm) if lm < 0 else cor.se_face_yaw(sm)
        if can_place_micro(px, pz, "prop_vn_motorbike_row", ywm, min_drv=1.95, min_sep=2.6):
            add_prop_raw("prop_vn_motorbike_row", px, y_lot_or_road(px, pz, sm), pz, ywm, sm)
            km03_prop_xy.append((px, pz, 2.8))

    # 9b. Sidewalk cafe sets (6-8 lively sets at Nga Ba Tan Van, Tram Xang Nam Dong & Com Binh Dan Dong Que!)
    cafe_km03 = [
        (2338.0, -26.2), (2398.0, -26.2), (2418.0, 47.5), (2474.0, 47.5),
        (3006.0, 26.2), (3036.0, 26.2), (3104.0, 26.2), (3132.0, 26.2),
    ]
    for sc, lc in cafe_km03:
        if added_props.get("prop_vn_sidewalk_cafe_set", 0) >= 7:
            break
        px, pz = cor.xz(sc, lc)
        ywc = cor.nw_face_yaw(sc) if lc < 0 else cor.se_face_yaw(sc)
        if can_place_micro(px, pz, "prop_vn_sidewalk_cafe_set", ywc, min_drv=1.95, min_sep=3.0):
            add_prop_raw("prop_vn_sidewalk_cafe_set", px, y_lot_or_road(px, pz, sc), pz, ywc, sc)
            km03_prop_xy.append((px, pz, 3.2))

    # 9c. Parked sedans (8-10 sedans at Tram Xang Nam Dong bays, Port Admin, Gara Minh Tam & Com Binh Dan pull-in!)
    sedan_km03 = [
        (2426.0, 52.0), (2433.0, 52.0), (2462.0, 52.0),
        (2816.0, 72.0), (2823.0, 72.0),
        (2988.0, 32.0), (3016.0, 30.5), (3044.0, 32.0), (3138.0, 32.0),
    ]
    for ss, ls in sedan_km03:
        if added_props.get("prop_vn_parking_car_sedan", 0) >= 9:
            break
        px, pz = cor.xz(ss, ls)
        yws = cor.se_face_yaw(ss)
        if can_place_micro(px, pz, "prop_vn_parking_car_sedan", yws, min_drv=2.2, min_sep=3.4):
            add_prop_raw("prop_vn_parking_car_sedan", px, y_lot_or_road(px, pz, ss), pz, yws, ss)
            pw, pd = all_footprints["prop_vn_parking_car_sedan"]
            sat_obbs.append((px, pz, pw, pd, wrap_pi(yws)))
            km03_prop_xy.append((px, pz, 3.6))

    # 9d. Utility cabinets (4 cabinets co-located in focal Km 03 urban tiles)
    for sc, lc in ((2342.0, -24.5), (2410.0, 44.5), (2990.0, 24.5), (3110.0, 24.5)):
        px, pz = cor.xz(sc, lc)
        ywc = cor.nw_face_yaw(sc) if lc < 0 else cor.se_face_yaw(sc)
        if can_place_micro(px, pz, "prop_vn_utility_cabinet", ywc, min_drv=1.95, min_sep=2.6):
            add_prop_raw("prop_vn_utility_cabinet", px, y_lot_or_road(px, pz, sc), pz, ywc, sc)
            km03_prop_xy.append((px, pz, 2.8))

    # 10. Update Km 03 2.5D Horizon Ribbons (NW Di An/Tan Van urban + SE Dong Nai far-bank forest)
    _update_km03_horizon_ribbons(cor, sector)

    return {
        "km03_paved_lots": len(km03_lots),
        "km03_scenic_roads": len(km03_scenic),
        "km03_seated_existing": seated_km03,
        "km03_pruned_buildings": pruned_b,
        "km03_pruned_foliage": pruned_f,
        "km03_added_heroes": added_heroes,
        "km03_added_buildings": added_bldgs,
        "km03_added_props": added_props,
        "km03_added_foliage": added_foliage,
    }
