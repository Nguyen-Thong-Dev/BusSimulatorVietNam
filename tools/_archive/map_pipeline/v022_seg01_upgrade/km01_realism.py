"""Km 01 (s = 0..1,050 m) v0.2.2 Realism Overhaul upgrade pass for seg_01_tphcm_bxmd.

Upgrades ONLY Km 01 (leaving Stages 2..5 untouched, except seamless outer 2.5D horizon
perimeter continuation so there are no abrupt ribbon cutoffs during Km 01 shots):
  1. Stabilizes Km 01 Binh An raw-DEM quarry dips (s = 740..1,050 m only) so yards & Belt-2
     lanes sit solidly on real flat urban ground.
  2. Builds continuous curbed `paved_lots` (BXMD Moi bus yards, BV Ung Buou & Duong So 13
     courtyards, Ga Metro Suoi Tien & Red Showroom plazas, slope-hugging NW forecourts,
     and SE Binh An machinery yard concrete aprons) with zero road overlap & anti-float skirts.
  3. Builds satellite-verified `scenic_roads` (7 NW concrete hem alleys, 2 parallel NW Belt-2/3
     collectors split cleanly around sr_thong_nhat_w, 1 SE Belt-2 industrial lane, plus deep
     220-260 m urban continuations behind sr_thong_nhat_w, Duong So 13 SE & Xa Lo south).
  4. Places dense 2D-SAT-verified Belt 1-2 `kit_vn_alley_shophouse_row_a/b` and
     `kit_vn_belt2_neighborhood_block`, plus authentic VN sidewalk micro-props
     (`prop_vn_motorbike_row`, `prop_vn_sidewalk_cafe_set`, `prop_vn_tree_planter_curb`,
     `prop_vn_utility_cabinet`, `prop_vn_parking_car_sedan`).
  5. Emits layered `horizon_25d_ribbons` covering Thu Duc / Di An urban skyline around Km 01
     and seamlessly continuing around the Stages 2..5 corridor perimeter.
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
    V022_FOOTPRINTS_XZ,
    clamp,
    normalize2,
    point_in_poly_xz,
    poly_min_road_clearance,
    quad_from_local_frame,
    r2,
    r4,
    rect_slat_poly,
    right_from_fwd,
    sample_polygon_points,
    smoothstep_range,
    wrap_pi,
    yaw_facing_dir,
)

HEM_ALLEY_STATIONS: tuple[float, ...] = (390.0, 465.0, 550.0, 635.0, 720.0, 845.0, 925.0)
ST_TINTS_V022: tuple[list[float], ...] = (
    [1.00, 1.00, 1.00],
    [1.04, 0.99, 0.93],
    [0.94, 1.00, 0.96],
    [0.95, 0.97, 1.03],
    [1.03, 0.96, 0.91],
    [0.97, 0.96, 0.92],
)


def _stabilize_km01_binh_an_dem(cor: Any, sector: dict) -> None:
    """Smoothly floor Binh An raw-DEM quarry noise dips inside Km 01 (s = 735..1,065 m) ONLY.

    Stages 2..5 (s > 1,075 m) remain 100% untouched. Prevents yards & the Belt-2 SE industrial
    access lane at s = 800..1,040 m from hovering above raw -4.4 m DEM noise pits.
    """
    dh = sector["dem_heightfield"]
    nx = int(dh["nx"])
    nz = int(dh["nz"])
    x_min, x_max = float(dh["x_min"]), float(dh["x_max"])
    z_min, z_max = float(dh["z_min"]), float(dh["z_max"])
    rows = dh["rows_s_to_n"]
    for iz in range(nz):
        z = z_max - (z_max - z_min) * (iz / float(nz - 1))
        if z > -420.0 or z < -1050.0:
            continue
        row = rows[iz]
        for ix in range(nx):
            x = x_min + (x_max - x_min) * (ix / float(nx - 1))
            if x < 120.0 or x > 760.0:
                continue
            s_c, lat_c = cor.to_slat(x, z)
            if 730.0 <= s_c <= 1075.0 and abs(lat_c) <= 165.0:
                w_s = min(
                    smoothstep_range(730.0, 775.0, s_c),
                    smoothstep_range(1075.0, 1040.0, s_c),
                )
                w_l = smoothstep_range(165.0, 125.0, abs(lat_c))
                w = w_s * w_l
                if w <= 1e-4:
                    continue
                road_y = cor.sample_y(clamp(s_c, 730.0, 1050.0))
                floor_y = max(2.45, road_y - 0.55)
                h = float(row[ix])
                if h < floor_y:
                    row[ix] = r2(h + (floor_y - h) * w)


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


def _build_km01_paved_lots(
    cor: Any,
    ground: SculptedGroundSampler,
    road_strip_idx: ExactRoadStripIndex,
    meta: dict,
    base_mod: Any,
) -> list[dict]:
    """Build all Km 01 continuous paved concrete/brick forecourts & aprons with zero road overlap."""
    lots: list[dict] = []

    def add_lot(
        lot_id: str,
        poly: list[list[float]],
        kind: str,
        marking: str,
        y_target: float,
        min_skirt: float = 0.85,
        auto_lift: bool = True,
        max_lift_m: float = 0.55,
    ) -> None:
        c_min, hit_e = poly_min_road_clearance(poly, road_strip_idx)
        if c_min < 0.22:
            raise AssertionError(f"Km01 paved_lot '{lot_id}' overlaps drivable road '{hit_e}': clear={c_min:.2f}m")
        pts = sample_polygon_points(poly, edge_step=3.5, grid_step=5.0)
        terr_max = max(ground.sample_max_rendered_terrain_y(px, pz) for px, pz in pts)
        terr_min = min(ground.sample_ground_y(px, pz) for px, pz in pts)
        top_y = y_target
        if auto_lift and terr_max + 0.04 > top_y:
            top_y = min(y_target + max_lift_m, terr_max + 0.04)
        skirt_m = max(min_skirt, top_y - terr_min + 0.65)
        lots.append({
            "id": lot_id,
            "kind": kind,
            "marking": marking,
            "y": r2(top_y),
            "skirt_m": r2(skirt_m),
            "points_xz": poly,
        })

    # 1. BXMD Moi wide paved concrete terminal forecourts & bus parking aprons (y = 19.32 flush with bxmd_moi_apron!)
    ay = float(meta["apron_y"])  # 19.32
    ap_lat = float(meta["apron_lat"])  # 98.0
    add_lot(
        "lot_bxmd_sw_bus_yard",
        rect_slat_poly(cor, 40.5, 59.0, ap_lat - 17.5, ap_lat + 37.5, step_s=15.0),
        "concrete_forecourt", "parking_bays", ay, min_skirt=0.80, auto_lift=False,
    )
    add_lot(
        "lot_bxmd_terminal_plinth",
        rect_slat_poly(cor, 59.4, 156.4, ap_lat + 15.8, ap_lat + 37.5, step_s=24.0),
        "concrete_forecourt", "curb_border", ay, min_skirt=0.80, auto_lift=False,
    )
    add_lot(
        "lot_bxmd_ne_coach_yard",
        rect_slat_poly(cor, 156.8, 173.5, ap_lat + 12.2, ap_lat + 37.5, step_s=15.0),
        "concrete_forecourt", "parking_bays", ay, min_skirt=0.80, auto_lift=False,
    )
    add_lot(
        "lot_bxmd_west_visitor_lot",
        rect_slat_poly(cor, 42.0, 158.0, ap_lat - 44.0, ap_lat - 18.6, step_s=24.0),
        "concrete_forecourt", "parking_bays", ay - 0.06, min_skirt=0.85, auto_lift=False,
    )
    add_lot(
        "lot_bxmd_nw_drop_walkway",
        rect_slat_poly(cor, 156.8, 173.5, ap_lat - 17.5, ap_lat - 11.4, step_s=12.0),
        "brick_apron", "none", ay, min_skirt=0.80, auto_lift=False,
    )

    # 2. BV Ung Buou CS2 & Duong So 13 paved perimeter courtyards
    ds_mid = base_mod.sample_polyline_at_s(meta["ds13_cps"], 136.0)
    add_lot(
        "lot_bv_ung_buou_courtyard",
        quad_from_local_frame(ds_mid["x"], ds_mid["z"], ds_mid["tx"], ds_mid["tz"], -44.0, 38.0, 12.8, 52.0),
        "commercial_plaza", "curb_border", 18.22, min_skirt=0.85, auto_lift=False,
    )
    ds_sw_a = base_mod.sample_polyline_at_s(meta["ds13_cps"], 115.0)
    add_lot(
        "lot_duong13_sw_shops_a",
        quad_from_local_frame(ds_sw_a["x"], ds_sw_a["z"], ds_sw_a["tx"], ds_sw_a["tz"], -16.0, 16.0, -28.0, -11.6),
        "concrete_forecourt", "curb_border", ds_sw_a["y"] + 0.08, min_skirt=0.85, auto_lift=True,
    )
    ds_sw_b = base_mod.sample_polyline_at_s(meta["ds13_cps"], 150.0)
    add_lot(
        "lot_duong13_sw_shops_b",
        quad_from_local_frame(ds_sw_b["x"], ds_sw_b["z"], ds_sw_b["tx"], ds_sw_b["tz"], -17.0, 15.0, -28.0, -11.6),
        "concrete_forecourt", "curb_border", ds_sw_b["y"] + 0.08, min_skirt=0.85, auto_lift=True,
    )

    # 3. SE Urban Shops South (s = 42..276 m) + Red Showroom + Ga Metro Suoi Tien Plazas + Mid Shops
    se_south_spans = ((42.0, 88.0), (88.6, 136.0), (136.6, 184.0), (184.6, 232.0), (232.6, 276.0))
    for idx_s, (s0, s1) in enumerate(se_south_spans):
        y_ref = cor.sample_y(0.5 * (s0 + s1)) + 0.08
        kind = "brick_apron" if (idx_s % 2 == 1) else "concrete_forecourt"
        add_lot(
            f"lot_se_urban_south_{idx_s:02d}",
            rect_slat_poly(cor, s0, s1, 24.0, 44.0, step_s=20.0),
            kind, "none", y_ref, min_skirt=0.85, auto_lift=True,
        )

    # Red Showroom front apron & elevated showroom parking courtyard (flush with hero_red_showroom_corner y=15.13)
    add_lot(
        "lot_red_showroom_front",
        rect_slat_poly(cor, 366.0, 421.0, 24.0, 42.2, step_s=20.0),
        "brick_apron", "none", cor.sample_y(393.5) + 0.12, min_skirt=0.85, auto_lift=True,
    )
    add_lot(
        "lot_red_showroom_plaza",
        rect_slat_poly(cor, 366.0, 421.0, 42.6, 72.0, step_s=20.0),
        "commercial_plaza", "parking_bays", 15.12, min_skirt=0.90, auto_lift=False,
    )

    # Ga Metro Suoi Tien stepped brick/commercial forecourt plazas (s = 422..568 m)
    metro_slabs = (
        ("lot_metro_south_a", 422.0, 444.5, 24.0, 60.0, "brick_apron", "none", None, True),
        ("lot_metro_south_b", 445.0, 467.5, 24.0, 60.0, "brick_apron", "none", None, True),
        ("lot_metro_main_plaza", 468.0, 518.0, 24.4, 64.0, "commercial_plaza", "none", 11.76, False),
        ("lot_metro_north_a", 518.5, 542.0, 24.0, 60.0, "brick_apron", "none", None, True),
        ("lot_metro_north_b", 542.5, 568.0, 24.0, 60.0, "brick_apron", "none", None, True),
    )
    for lid, s0, s1, l0, l1, knd, mrk, y_ovr, auto_l in metro_slabs:
        yt = y_ovr if y_ovr is not None else (cor.sample_y(s0 + 0.35 * (s1 - s0)) + 0.12)
        add_lot(lid, rect_slat_poly(cor, s0, s1, l0, l1, step_s=20.0), knd, mrk, yt, min_skirt=0.90, auto_lift=auto_l)

    se_mid_spans = ((570.0, 606.0), (606.6, 642.0), (642.6, 678.0))
    for idx_m, (s0, s1) in enumerate(se_mid_spans):
        yt = cor.sample_y(s0 + 0.35 * (s1 - s0)) + 0.12
        add_lot(
            f"lot_se_urban_mid_{idx_m:02d}",
            rect_slat_poly(cor, s0, s1, 24.0, 54.0, step_s=18.0),
            "concrete_forecourt" if idx_m != 1 else "brick_apron",
            "none",
            yt, min_skirt=0.85, auto_lift=True,
        )

    # 4. Segmented slope-hugging NW urban concrete/brick forecourts (s = 35..1,040 m, lat = -24.0..-54.2 m)
    # Cleanly split around all 7 perpendicular hem alleys (390..925) & sr_thong_nhat_w (780) -> ZERO Z-fighting!
    # Marking="none" on roadside forecourts so they blend seamlessly behind RoadCurbs_13cm & save Draw Calls!
    nw_spans: list[tuple[float, float, str, str]] = [
        (35.0, 86.0, "concrete_forecourt", "none"),
        (86.6, 138.0, "concrete_forecourt", "none"),
        (138.6, 190.0, "brick_apron", "none"),
        (190.6, 242.0, "concrete_forecourt", "none"),
        (242.6, 295.0, "concrete_forecourt", "none"),
        (295.6, 348.0, "brick_apron", "none"),
        # s = 350..1,040 m segmented between alleys (slot [s_alley - 3.2, s_alley + 3.2] stays open for 5.2 m alley!)
        (350.0, 386.6, "concrete_forecourt", "none"),
        (393.4, 427.0, "concrete_forecourt", "none"),
        (427.6, 461.6, "concrete_forecourt", "none"),
        (468.4, 507.0, "concrete_forecourt", "none"),
        (507.6, 546.6, "concrete_forecourt", "none"),
        (553.4, 592.0, "concrete_forecourt", "none"),
        (592.6, 631.6, "concrete_forecourt", "none"),
        (638.4, 677.0, "concrete_forecourt", "none"),
        (677.6, 716.6, "concrete_forecourt", "none"),
        (723.4, 765.0, "concrete_forecourt", "none"),
        # Open gap [765..799] for sr_thong_nhat_w (width 13 m + 3.5 m sidewalks + 10 deg skew!)
        (799.5, 841.6, "concrete_forecourt", "none"),
        (848.4, 885.0, "concrete_forecourt", "none"),
        (885.6, 921.6, "concrete_forecourt", "none"),
        (928.4, 983.5, "concrete_forecourt", "none"),
        (984.1, 1040.0, "concrete_forecourt", "none"),
    ]
    for idx_n, (s0, s1, knd, mrk) in enumerate(nw_spans):
        # Sample slightly toward the uphill 35% station so descending slab never gets buried by uphill shoulder apron
        s_ref = s0 + 0.35 * (s1 - s0) if s0 >= 300.0 and s1 <= 820.0 else 0.5 * (s0 + s1)
        yt = cor.sample_y(s_ref) + 0.08
        # Slight extra setback near sr_thong_nhat_w skew corners so zero overlap with its 10-deg skewed carriageway
        lat_outer = -54.2
        if s1 == 765.0:
            lat_outer = -52.0
        elif s0 == 799.5:
            lat_outer = -52.0
        add_lot(
            f"lot_nw_forecourt_{idx_n:02d}",
            rect_slat_poly(cor, s0, s1, lat_outer, -23.95, step_s=18.0),
            knd, mrk, yt, min_skirt=0.85, auto_lift=True, max_lift_m=0.42,
        )

    # 5. Segmented SE industrial / machinery yard concrete aprons (s = 680..1,040 m, lat = +23.2..+62.0 m)
    se_ind_spans = (
        (680.0, 724.5, "none"),
        (725.1, 769.5, "none"),
        (770.1, 814.5, "none"),
        (815.1, 859.5, "none"),
        (860.1, 904.5, "none"),
        (905.1, 949.5, "none"),
        (950.1, 994.5, "none"),
        (995.1, 1040.0, "none"),
    )
    for idx_i, (s0, s1, mrk) in enumerate(se_ind_spans):
        s_ref = s0 + 0.35 * (s1 - s0) if s1 <= 820.0 else 0.5 * (s0 + s1)
        yt = cor.sample_y(s_ref) + 0.04
        add_lot(
            f"lot_se_machinery_apron_{idx_i:02d}",
            rect_slat_poly(cor, s0, s1, 23.2, 62.0, step_s=18.0),
            "concrete_forecourt", mrk, yt, min_skirt=0.85, auto_lift=True, max_lift_m=0.35,
        )

    return lots


def _seat_existing_km01_buildings_on_lots(sector: dict, lots: list[dict]) -> int:
    """Ensure every existing Stage 1 building standing on a paved_lot sits flush at lot.y - 0.02 m."""
    seated = 0
    lot_boxes = []
    for lot in lots:
        poly = lot["points_xz"]
        xs = [p[0] for p in poly]
        zs = [p[1] for p in poly]
        lot_boxes.append((min(xs), max(xs), min(zs), max(zs), float(lot["y"]), poly))

    for b in sector["buildings"]:
        if float(b.get("s_m", 9999.0)) > 1048.0:
            continue
        if int(b.get("belt", 1)) == 3:
            continue
        bx, _, bz = float(b["pos"][0]), float(b["pos"][1]), float(b["pos"][2])
        for x0, x1, z0, z1, ly, poly in lot_boxes:
            if x0 <= bx <= x1 and z0 <= bz <= z1 and point_in_poly_xz(bx, bz, poly):
                b["pos"][1] = r2(ly - 0.02)
                seated += 1
                break
    return seated


def _build_km01_scenic_roads(
    cor: Any,
    ground: SculptedGroundSampler,
    sector: dict,
    meta: dict,
) -> tuple[list[dict], dict]:
    """Build satellite-verified NW urban grid + SE industrial lane + 3 deep 220-260 m urban continuations."""
    scenic_roads: list[dict] = []

    def sample_corridor_collector(
        rid: str,
        s_start: float,
        s_end: float,
        lat_m: float,
        width_m: float,
        curbs: bool,
        sidewalks: bool,
        step_m: float = 20.0,
    ) -> list[list[float]]:
        n_seg = max(2, int(round((s_end - s_start) / step_m)))
        xz_pts = [cor.xz(s_start + (s_end - s_start) * (k / float(n_seg)), lat_m) for k in range(n_seg + 1)]
        ys = [ground.sample_ground_y(px, pz) + 0.12 for px, pz in xz_pts]
        ys = _smooth_y_series(ys, lock_first=False, lock_last=False)
        pts = [[r2(px), r2(py), r2(pz)] for (px, pz), py in zip(xz_pts, ys)]
        scenic_roads.append({
            "id": rid,
            "kind": "collector_asphalt",
            "width_m": width_m,
            "curbs": curbs,
            "sidewalks": sidewalks,
            "markings": "center_dash",
            "points_xyz": pts,
        })
        return pts

    # 1. Parallel Belt-2 & Belt-3 NW collector streets (split cleanly around sr_thong_nhat_w so 0 Z-fighting!)
    # sr_thong_nhat_w crosses lat=-62 at s=789.1 (clear +/-11 m -> 778..800), lat=-118 at s=799.0 (788..810)
    sample_corridor_collector("scenic_nw_collector_b2_s", 370.0, 777.5, -62.0, 8.5, True, True)
    sample_corridor_collector("scenic_nw_collector_b2_n", 800.5, 1035.0, -62.0, 8.5, True, True)
    sample_corridor_collector("scenic_nw_collector_b3_s", 370.0, 787.5, -118.0, 8.5, True, True)
    sample_corridor_collector("scenic_nw_collector_b3_n", 810.5, 1035.0, -118.0, 8.5, True, True)

    # 2. Parallel Belt-2 SE industrial access lane (lat = +68 m, s = 690..1,035 m)
    sample_corridor_collector("scenic_se_industrial_b2", 690.0, 1035.0, 68.0, 8.0, True, False)

    # 3. 7 Perpendicular concrete hem alleys branching NW off Song Hanh NW (lat = -21.5 m -> -125 m)
    alley_lats = (-21.5, -24.5, -42.5, -62.0, -80.0, -99.0, -118.0, -125.0)
    for idx_a, s_al in enumerate(HEM_ALLEY_STATIONS):
        ry_al = cor.sample_y(s_al)
        xz_pts = [cor.xz(s_al, l_a) for l_a in alley_lats]
        ys = []
        for l_a, (px, pz) in zip(alley_lats, xz_pts):
            if l_a >= -24.6:
                # Flush driveway lip (+0.145 m) kissing Song Hanh NW sidewalk (+0.13 m) without overlapping asphalt!
                ys.append(ry_al + (0.145 if s_al < 680.0 else 0.05))
            else:
                gy = ground.sample_ground_y(px, pz) + 0.09
                # Sit 2 cm under the two collector streets (-62, -118) so zero Z-fighting at 4-way intersections
                if abs(l_a - (-62.0)) < 0.5 or abs(l_a - (-118.0)) < 0.5:
                    gy = ground.sample_ground_y(px, pz) + 0.095
                ys.append(gy)
        pts = [[r2(px), r2(py), r2(pz)] for (px, pz), py in zip(xz_pts, ys)]
        scenic_roads.append({
            "id": f"scenic_nw_hem_alley_{idx_a + 1:02d}",
            "kind": "alley_concrete",
            "width_m": 5.2,
            "curbs": False,
            "sidewalks": False,
            "markings": "none",
            "s_m": s_al,
            "points_xyz": pts,
        })

    # 4. Deep 260 m visual-only continuation behind blocked sr_thong_nhat_w (read EXACT endpoint & heading from road_graph!)
    tn_edge = next(e for e in sector["road_graph"]["edges"] if e["id"] == "sr_thong_nhat_w")
    tn_p_prev = tn_edge["control_points"][-2]
    tn_p_end = tn_edge["control_points"][-1]
    tn_tx, tn_tz = normalize2(float(tn_p_end[0]) - float(tn_p_prev[0]), float(tn_p_end[2]) - float(tn_p_prev[2]))
    tn_rx, tn_rz = right_from_fwd(tn_tx, tn_tz)
    tn_start_x = float(tn_p_end[0]) + tn_tx * 0.5
    tn_start_y = float(tn_p_end[1])
    tn_start_z = float(tn_p_end[2]) + tn_tz * 0.5
    tn_len_m = 260.0
    tn_n = 13
    tn_xz = [(tn_start_x + tn_tx * (tn_len_m * k / tn_n), tn_start_z + tn_tz * (tn_len_m * k / tn_n)) for k in range(tn_n + 1)]
    tn_ys = []
    for k, (px, pz) in enumerate(tn_xz):
        d_k = tn_len_m * k / tn_n
        gy = ground.sample_ground_y(px, pz) + 0.11
        blend = smoothstep_range(0.0, 45.0, d_k)
        tn_ys.append(tn_start_y * (1.0 - blend) + gy * blend)
    tn_ys = _smooth_y_series(tn_ys, lock_first=True)
    scenic_roads.append({
        "id": "scenic_thong_nhat_nw_ext",
        "kind": "arterial_4lane",
        "width_m": 13.0,
        "curbs": True,
        "sidewalks": True,
        "markings": "lanes_4",
        "points_xyz": [[r2(px), r2(py), r2(pz)] for (px, pz), py in zip(tn_xz, tn_ys)],
    })

    # 5. Deep 220 m visual-only continuation of Duong So 13 SE behind BXMD junction
    # Runs cleanly SE along Duong So 13 straight tangent (-cos40, +sin40) in (s, lat), >= 15 m clear of bxmd_fence & hospital!
    theta = math.radians(40.0)
    ds_s0, ds_lat0 = 228.0, 109.5
    ds_ox, ds_oz = cor.xz(ds_s0, ds_lat0)
    ds_ex, ds_ez = cor.xz(ds_s0 - math.cos(theta) * 220.0, ds_lat0 + math.sin(theta) * 220.0)
    ds_tx, ds_tz = normalize2(ds_ex - ds_ox, ds_ez - ds_oz)
    ds_rx, ds_rz = right_from_fwd(ds_tx, ds_tz)
    ds_y0 = 19.05
    ds_len_m = 220.0
    ds_n = 11
    ds_xz = [(ds_ox + ds_tx * (ds_len_m * k / ds_n), ds_oz + ds_tz * (ds_len_m * k / ds_n)) for k in range(ds_n + 1)]
    ds_ys = []
    for k, (px, pz) in enumerate(ds_xz):
        d_k = ds_len_m * k / ds_n
        gy = ground.sample_ground_y(px, pz) + 0.11
        blend = smoothstep_range(0.0, 50.0, d_k)
        ds_ys.append(ds_y0 * (1.0 - blend) + gy * blend)
    ds_ys = _smooth_y_series(ds_ys, lock_first=True)
    scenic_roads.append({
        "id": "scenic_duong_so_13_se_ext",
        "kind": "arterial_4lane",
        "width_m": 14.0,
        "curbs": True,
        "sidewalks": True,
        "markings": "lanes_4",
        "points_xyz": [[r2(px), r2(py), r2(pz)] for (px, pz), py in zip(ds_xz, ds_ys)],
    })

    # 6. Deep 220 m visual-only continuation south behind Xa Lo Ha Noi south_boundary barriers (s = -0.5 -> -220.5 m)
    xl_ox, xl_oz = cor.xz(-0.5, 0.0)
    xl_tx, xl_tz = -0.5844398, 0.8114370  # exact -ML_FWD
    xl_rx, xl_rz = right_from_fwd(xl_tx, xl_tz)
    xl_y0 = cor.sample_y(0.0)
    xl_len_m = 220.0
    xl_n = 11
    xl_xz = [(xl_ox + xl_tx * (xl_len_m * k / xl_n), xl_oz + xl_tz * (xl_len_m * k / xl_n)) for k in range(xl_n + 1)]
    xl_ys = []
    for k, (px, pz) in enumerate(xl_xz):
        d_k = xl_len_m * k / xl_n
        gy = ground.sample_ground_y(px, pz) + 0.11
        blend = smoothstep_range(0.0, 50.0, d_k)
        xl_ys.append(xl_y0 * (1.0 - blend) + gy * blend)
    xl_ys = _smooth_y_series(xl_ys, lock_first=True)
    scenic_roads.append({
        "id": "scenic_xalo_south_ext",
        "kind": "arterial_4lane",
        "width_m": 22.0,
        "curbs": True,
        "sidewalks": True,
        "markings": "lanes_4",
        "points_xyz": [[r2(px), r2(py), r2(pz)] for (px, pz), py in zip(xl_xz, xl_ys)],
    })

    ext_meta = {
        "tn_ext": {
            "ox": tn_start_x, "oz": tn_start_z, "tx": tn_tx, "tz": tn_tz,
            "rx": tn_rx, "rz": tn_rz, "len_m": tn_len_m, "ys": tn_ys, "n": tn_n,
        },
        "ds13_ext": {
            "ox": ds_ox, "oz": ds_oz, "tx": ds_tx, "tz": ds_tz,
            "rx": ds_rx, "rz": ds_rz, "len_m": ds_len_m, "ys": ds_ys, "n": ds_n,
        },
        "xalo_s_ext": {
            "ox": xl_ox, "oz": xl_oz, "tx": xl_tx, "tz": xl_tz,
            "rx": xl_rx, "rz": xl_rz, "len_m": xl_len_m, "ys": xl_ys, "n": xl_n,
        },
    }
    return scenic_roads, ext_meta


def _interp_ext_y(ext: dict, dist_m: float) -> float:
    u = clamp(dist_m / max(ext["len_m"], 1.0), 0.0, 1.0) * ext["n"]
    i0 = min(ext["n"] - 1, max(0, int(math.floor(u))))
    t = u - i0
    ys = ext["ys"]
    return ys[i0] * (1.0 - t) + ys[i0 + 1] * t


def _build_km01_horizon_ribbons(cor: Any) -> list[dict]:
    """Emit curved Thu Duc / Di An urban mid-ribbons around Km 01 and seamless perimeter along Stages 2..5."""
    ribbons: list[dict] = []

    def emit_corridor_ribbon(
        rid: str,
        s_vals: list[float],
        lat_fn: Any,
        band: str,
        y_base: float,
        height_m: float,
        tile_m: float,
        haze_factor: float,
    ) -> None:
        pts = []
        for sv in s_vals:
            x, z = cor.xz(sv, lat_fn(sv))
            pts.append([r2(x), r2(z)])
        ribbons.append({
            "id": rid,
            "band": band,
            "y_base": r2(y_base),
            "height_m": r2(height_m),
            "tile_m": r2(tile_m),
            "haze_factor": r2(haze_factor),
            "points_xz": pts,
        })

    # 1. Km 01 Thu Duc / Di An curved NW urban skyline ribbon (lat ~ -310 m, bowing cleanly to -435 m
    # behind sr_thong_nhat_w's 260 m continuation endpoint at lat=-394 m so ZERO ribbon slice across street!)
    s_km1 = [float(s) for s in range(-220, 1260, 120)]
    if s_km1[-1] < 1240.0:
        s_km1.append(1240.0)
    emit_corridor_ribbon(
        "horizon_km01_thuduc_nw",
        s_km1,
        lambda s: -310.0 - 125.0 * math.exp(-((s - 835.0) / 210.0) ** 2),
        band="urban", y_base=-16.0, height_m=76.0, tile_m=260.0, haze_factor=0.36,
    )

    # 2. Km 01 Thu Duc / Linh Trung curved SE urban skyline ribbon (lat ~ +320 m, s = -220..1,240 m)
    emit_corridor_ribbon(
        "horizon_km01_thuduc_se",
        s_km1,
        lambda s: 320.0 + 24.0 * math.sin(clamp((s + 220.0) / 1460.0, 0.0, 1.0) * math.pi),
        band="urban", y_base=-16.0, height_m=76.0, tile_m=260.0, haze_factor=0.36,
    )

    # 3. Curved SW Saigon cap behind BXMD / Xa Lo south so looking SW has continuous urban skyline
    sw_pts = []
    for k in range(9):
        ang = math.pi * (k / 8.0)  # 0 -> pi from NW (-310) across SW (-340, 0) to SE (+320)
        lat_k = -310.0 * math.cos(ang) + 5.0 * (1.0 - math.cos(ang))
        s_k = -220.0 - 150.0 * math.sin(ang)
        x, z = cor.xz(s_k, lat_k)
        sw_pts.append([r2(x), r2(z)])
    ribbons.append({
        "id": "horizon_km01_saigon_sw_cap",
        "band": "urban",
        "y_base": -16.0,
        "height_m": 76.0,
        "tile_m": 260.0,
        "haze_factor": 0.38,
        "points_xz": sw_pts,
    })

    # 4. Seamless outer perimeter continuations along Stages 2..5 (prevents abrupt cutoffs at s = 1,240 m!)
    s_nw_mid = [1240.0, 1550.0, 1900.0, 2250.0, 2650.0, 3100.0, 3550.0]
    emit_corridor_ribbon(
        "horizon_stg2_4_dian_nw",
        s_nw_mid,
        lambda s: -310.0 - 60.0 * smoothstep_range(1240.0, 2000.0, s),
        band="urban", y_base=-18.0, height_m=74.0, tile_m=260.0, haze_factor=0.38,
    )
    emit_corridor_ribbon(
        "horizon_stg4_5_bienhoa_nw",
        [3550.0, 3950.0, 4350.0, 4750.0, 5150.0, 5500.0],
        lambda s: -370.0,
        band="urban", y_base=-18.0, height_m=76.0, tile_m=260.0, haze_factor=0.38,
    )
    emit_corridor_ribbon(
        "horizon_stg2_4_river_forest_se",
        [1240.0, 1600.0, 2050.0, 2550.0, 3100.0, 3650.0, 4150.0],
        lambda s: 320.0 + 70.0 * smoothstep_range(1240.0, 2100.0, s),
        band="river_forest", y_base=-18.0, height_m=70.0, tile_m=280.0, haze_factor=0.38,
    )
    emit_corridor_ribbon(
        "horizon_stg5_bienhoa_se",
        [4150.0, 4500.0, 4850.0, 5200.0, 5500.0],
        lambda s: 390.0,
        band="urban", y_base=-18.0, height_m=76.0, tile_m=260.0, haze_factor=0.38,
    )

    # 5. Curved NE Bien Hoa horizon cap closing s = 5,500 m cleanly
    ne_pts = []
    for k in range(9):
        ang = math.pi * (k / 8.0)
        lat_k = -370.0 * math.cos(ang) + 10.0 * (1.0 - math.cos(ang))
        s_k = 5500.0 + 160.0 * math.sin(ang)
        x, z = cor.xz(s_k, lat_k)
        ne_pts.append([r2(x), r2(z)])
    ribbons.append({
        "id": "horizon_stg5_bienhoa_ne_cap",
        "band": "urban",
        "y_base": -18.0,
        "height_m": 76.0,
        "tile_m": 260.0,
        "haze_factor": 0.40,
        "points_xz": ne_pts,
    })

    return ribbons


def apply_km01_realism(
    cor: Any,
    bm: dict,
    edge_idx: Any,
    road_strip_idx: ExactRoadStripIndex,
    meta: dict,
    sector: dict,
    base_mod: Any,
    all_footprints: dict[str, tuple[float, float]],
) -> dict:
    """Apply complete Km 01 (s = 0..1,050 m) v0.2.2 Realism Overhaul onto `sector` in place."""
    rng = random.Random(20260222)

    # 1. Stabilize Km 01 Binh An DEM noise dips (s = 730..1,075 m ONLY; Stages 2..5 untouched!)
    _stabilize_km01_binh_an_dem(cor, sector)
    dg_updated = dict(sector["dem_heightfield"])
    dem = base_mod.DemSampler(bm, dg_updated)
    ground = SculptedGroundSampler(
        dem, sector["hero_placements"], sector["road_graph"]["edges"], base_mod.sample_edge_catmull_xz
    )

    # 2. Continuous Km 01 paved_lots (zero road overlap, zero terrain bleed, anti-float skirts)
    paved_lots = _build_km01_paved_lots(cor, ground, road_strip_idx, meta, base_mod)
    sector["paved_lots"] = paved_lots
    seated_existing = _seat_existing_km01_buildings_on_lots(sector, paved_lots)

    # Pre-index lot polygons for fast lookup when grounding new buildings & micro-props
    lot_boxes = []
    for lot in paved_lots:
        poly = lot["points_xz"]
        xs = [p[0] for p in poly]
        zs = [p[1] for p in poly]
        lot_boxes.append((min(xs), max(xs), min(zs), max(zs), float(lot["y"]), poly))

    def query_lot_y(px: float, pz: float) -> float | None:
        for x0, x1, z0, z1, ly, poly in lot_boxes:
            if x0 <= px <= x1 and z0 <= pz <= z1 and point_in_poly_xz(px, pz, poly):
                return ly
        return None

    # 3. Satellite-verified NW urban grid + SE industrial lane + 3 deep 220-260 m urban continuations
    scenic_roads, ext_meta = _build_km01_scenic_roads(cor, ground, sector, meta)
    sector["scenic_roads"] = scenic_roads
    scenic_idx = ScenicRoadClearanceIndex(scenic_roads)

    # 3b. Cleanly upgrade Km 01 NW Belt-2/3 scattered placeholders & prune any old s<=1,045 m
    #     buildings/foliage that would clip the new scenic_roads or crowd the NW urban street grid!
    #     (Strictly s <= 1,045 m ONLY — Stages 2..5 remain 100% untouched! Belt-1 buildings &
    #     sidewalk trees are preserved 100%!)
    kept_buildings: list[dict] = []
    pruned_old_b2 = 0
    for b in sector["buildings"]:
        sb_m = float(b.get("s_m", 9999.0))
        if sb_m <= 1045.0:
            bx, _, bz = float(b["pos"][0]), float(b["pos"][1]), float(b["pos"][2])
            s_c, lat_c = cor.to_slat(bx, bz)
            belt_i = int(b.get("belt", 1))
            # Replace old scattered Belt-2 single houses & inner Belt-3 clusters inside the new NW urban street grid
            if belt_i == 2 and 340.0 <= s_c <= 1045.0 and lat_c <= -44.0:
                pruned_old_b2 += 1
                continue
            if belt_i == 3 and b["asset"] == "kit_vn_belt3_cluster_urban" and 340.0 <= s_c <= 1045.0 and lat_c <= -90.0:
                pruned_old_b2 += 1
                continue
            # Also prune any Belt 2-3 building whose footprint clips a new scenic_road carriageway
            if belt_i >= 2:
                bw, bd = all_footprints[b["asset"]]
                sc_xz = float(b["scale"][0])
                corners_b = base_mod.obb_corners_xz(bx, bz, bw * sc_xz, bd * sc_xz, float(b["yaw_rad"]))
                if scenic_idx.min_clearance(bx, bz)[0] < 0.8 or any(
                    scenic_idx.min_clearance(px, pz)[0] < 0.5 for px, pz in corners_b
                ):
                    pruned_old_b2 += 1
                    continue
        kept_buildings.append(b)
    sector["buildings"] = kept_buildings

    kept_foliage: list[dict] = []
    pruned_old_fol = 0
    for f_it in sector["foliage"]:
        sf_m = float(f_it.get("s_m", 9999.0))
        if sf_m <= 1045.0:
            fx, _, fz = float(f_it["pos"][0]), float(f_it["pos"][1]), float(f_it["pos"][2])
            s_c, lat_c = cor.to_slat(fx, fz)
            # Keep ALL Belt-1 roadside & BXMD/Duong13 trees; prune trees landing on scenic_roads
            # or dense woodland groves occupying the paved NW urban residential street grid (-44..-165 m)!
            if abs(lat_c) >= 24.5 and scenic_idx.min_clearance(fx, fz)[0] < 1.0:
                pruned_old_fol += 1
                continue
            if 345.0 <= s_c <= 1045.0 and -165.0 <= lat_c <= -44.0:
                pruned_old_fol += 1
                continue
            if 60.0 <= s_c < 345.0 and lat_c <= -68.0 and f_it["asset"] == "forest_vn_hill_grove":
                pruned_old_fol += 1
                continue
            if 350.0 <= s_c <= 1045.0 and 60.0 <= lat_c <= 165.0 and f_it["asset"] == "forest_vn_hill_grove":
                pruned_old_fol += 1
                continue
        kept_foliage.append(f_it)
    sector["foliage"] = kept_foliage

    # 4. Seed 2D SAT OBB registry from ALL existing heroes + buildings + bxmd compound
    sat_obbs: list[tuple[float, float, float, float, float]] = []
    skip_heroes = {
        "hero_gantry_qcvn_km01",
        "hero_tan_van_overpass_gantry",
        "hero_bridge_entry_gantry",
        "hero_vungtau_qcvn_gantry",
    }
    for h in sector["hero_placements"]:
        ha = h["asset"]
        if ha in skip_heroes:
            continue
        if ha == "hero_metro_viaduct_span":
            sat_obbs.append((float(h["pos"][0]), float(h["pos"][2]), 12.0, 36.0, float(h["yaw_rad"])))
            continue
        sat_obbs.append(base_mod.hero_world_obb(h, extra_pad=1.5))

    bx_cx, bx_cz = cor.xz(108.0, 108.0)
    bxmd_compound_obb = (bx_cx, bx_cz, 62.0, 138.0, cor.yaw_ml)
    for b in sector["buildings"]:
        bw, bd = all_footprints[b["asset"]]
        sc_xz = float(b["scale"][0])
        sat_obbs.append((float(b["pos"][0]), float(b["pos"][2]), bw * sc_xz, bd * sc_xz, float(b["yaw_rad"])))

    emitted_asset_paths: set[str] = {
        str(x["asset"])
        for arr_k in ("buildings", "props", "foliage")
        for x in sector.get(arr_k, [])
        if "asset_path" in x
    }
    tint_i = 0
    added_bldgs: dict[str, int] = {
        "kit_vn_alley_shophouse_row_a": 0,
        "kit_vn_alley_shophouse_row_b": 0,
        "kit_vn_belt2_neighborhood_block": 0,
    }
    added_props: dict[str, int] = {k: 0 for k in V022_ASSET_PATHS if k.startswith("prop_")}
    added_ext_lamps = 0
    added_ext_poles = 0
    added_ext_trees = 0

    def try_add_bldg(
        cx: float,
        cz: float,
        yaw_rad: float,
        asset: str,
        s_m: float,
        belt: int,
        sc_xz: float = 1.0,
        sc_y: float = 1.0,
        min_drivable: float = 2.0,
        min_scenic: float = 1.1,
        pad_obb: float = 0.8,
        y_override: float | None = None,
    ) -> bool:
        nonlocal tint_i
        bw, bd = V022_FOOTPRINTS_XZ[asset]
        ew, ed = bw * sc_xz, bd * sc_xz
        yw = wrap_pi(yaw_rad)
        corners = base_mod.obb_corners_xz(cx, cz, ew, ed, yw)

        c0, _ = edge_idx.min_clearance(cx, cz)
        if c0 < min_drivable:
            return False
        for px, pz in corners:
            if edge_idx.min_clearance(px, pz)[0] < min_drivable:
                return False
            if scenic_idx.min_clearance(px, pz)[0] < min_scenic:
                return False
        if scenic_idx.min_clearance(cx, cz)[0] < min_scenic:
            return False

        cand = (cx, cz, ew, ed, yw)
        if base_mod.obb_overlap_sat(cand, bxmd_compound_obb, pad=pad_obb):
            return False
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
                yg = max(base_mod.WATER_Y_M + 0.45, min(ys_c) - 0.16)

        tint = ST_TINTS_V022[tint_i % len(ST_TINTS_V022)]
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
        if asset not in emitted_asset_paths:
            item["asset_path"] = V022_ASSET_PATHS[asset]
            emitted_asset_paths.add(asset)
        sector["buildings"].append(item)
        sat_obbs.append(cand)
        added_bldgs[asset] += 1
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
        if asset not in emitted_asset_paths and asset in V022_ASSET_PATHS:
            item["asset_path"] = V022_ASSET_PATHS[asset]
            emitted_asset_paths.add(asset)
        if extra:
            item.update(extra)
        sector["props"].append(item)
        if asset in added_props:
            added_props[asset] += 1

    # Tile-parity selector for shophouse row A/B so each 100 m MultiMesh tile holds ONLY ONE
    # row variant (4 DC/tile instead of 8 DC/tile -> saves ~35-45 Draw Calls in view while keeping
    # rich visual A/B alternation across adjacent 100 m blocks!).
    def row_asset_for_tile(px: float, pz: float) -> str:
        tx = int(math.floor(px / 100.0))
        tz = int(math.floor(pz / 100.0))
        return "kit_vn_alley_shophouse_row_a" if ((tx + tz) % 2 == 0) else "kit_vn_alley_shophouse_row_b"

    # 5. Populate deep 220-260 m scenic urban continuations (buildings + lamps + poles + wires + trees!)
    def dress_deep_continuation(
        ext: dict,
        road_w: float,
        s_tag: float,
        row_step: float = 30.0,
        b2_step: float = 44.0,
        include_poles: bool = True,
        max_rows_per_side: int = 8,
        max_b2_per_side: int = 4,
    ) -> None:
        nonlocal added_ext_lamps, added_ext_poles, added_ext_trees
        ox, oz = ext["ox"], ext["oz"]
        tx, tz = ext["tx"], ext["tz"]
        rx, rz = ext["rx"], ext["rz"]
        length = ext["len_m"]
        hw_sw = road_w * 0.5 + 0.26 + 2.20
        lat_row = hw_sw + 5.75 + 1.15   # clean facade right along sidewalk outer edge!
        lat_b2 = lat_row + 22.0         # Belt-2 neighborhood blocks behind shophouse rows

        row_idx = 0
        d = 18.0
        while d <= length - 14.0 and row_idx < max_rows_per_side:
            y_rd = _interp_ext_y(ext, d)
            for side in (-1.0, 1.0):
                px = ox + tx * d + rx * (side * lat_row)
                pz = oz + tz * d + rz * (side * lat_row)
                face_dx, face_dz = (-rx * side, -rz * side)
                asset = row_asset_for_tile(px, pz)
                gy = min(y_rd, ground.sample_ground_y(px, pz)) - 0.10
                try_add_bldg(
                    px, pz, yaw_facing_dir(face_dx, face_dz), asset, s_tag, belt=2,
                    sc_xz=1.0, sc_y=round(rng.uniform(0.95, 1.06), 2),
                    min_drivable=2.2, min_scenic=0.8, pad_obb=0.7, y_override=gy,
                )
            row_idx += 1
            d += row_step

        b2_idx = 0
        d = 26.0
        while d <= length - 20.0 and b2_idx < max_b2_per_side:
            for side in (-1.0, 1.0):
                px = ox + tx * d + rx * (side * lat_b2)
                pz = oz + tz * d + rz * (side * lat_b2)
                face_dx, face_dz = (-rx * side, -rz * side)
                try_add_bldg(
                    px, pz, yaw_facing_dir(face_dx, face_dz), "kit_vn_belt2_neighborhood_block", s_tag, belt=2,
                    sc_xz=round(rng.uniform(0.95, 1.05), 2), sc_y=round(rng.uniform(0.92, 1.12), 2),
                    min_drivable=3.5, min_scenic=1.5, pad_obb=1.4,
                )
            b2_idx += 1
            d += b2_step

        # Streetlamps along both sidewalks of deep continuation
        lamp_lat = road_w * 0.5 + 0.95
        yaw_fwd = base_mod.yaw_from_tangent(tx, tz)
        yaw_rev = wrap_pi(yaw_fwd + math.pi)
        d = 22.0
        while d <= length - 12.0:
            y_rd = _interp_ext_y(ext, d) + 0.13
            for side, yw_l in ((1.0, yaw_fwd), (-1.0, yaw_rev)):
                px = ox + tx * d + rx * (side * lamp_lat)
                pz = oz + tz * d + rz * (side * lamp_lat)
                if edge_idx.min_clearance(px, pz)[0] >= 2.2:
                    add_prop_raw("prop_vn_lamp_single_curved", px, y_rd, pz, yw_l, s_tag)
                    added_ext_lamps += 1
            d += 40.0

        # Utility poles + sagging overhead wires on +right sidewalk
        if include_poles:
            pole_lat = road_w * 0.5 + 2.05
            pole_pts: list[tuple[float, float, float]] = []
            d = 16.0
            while d <= length - 10.0:
                y_rd = _interp_ext_y(ext, d) + 0.13
                px = ox + tx * d + rx * pole_lat
                pz = oz + tz * d + rz * pole_lat
                if edge_idx.min_clearance(px, pz)[0] >= 2.2:
                    add_prop_raw("prop_vn_utility_pole", px, y_rd, pz, yaw_fwd, s_tag)
                    pole_pts.append((px, y_rd, pz))
                    added_ext_poles += 1
                d += 46.0
            for i in range(len(pole_pts) - 1):
                x0, y0, z0 = pole_pts[i]
                x1, y1, z1 = pole_pts[i + 1]
                dist = math.hypot(x1 - x0, z1 - z0)
                if 15.0 <= dist <= 68.0:
                    sector["overhead_wires"].append({
                        "mode": "pole_span",
                        "bundle": True,
                        "p0": [r2(x0), r2(y0), r2(z0)],
                        "p1": [r2(x1), r2(y1), r2(z1)],
                        "sag_m": r2(clamp(dist * 0.016, 0.35, 0.85)),
                    })

        # Shade trees staggered neatly between lamps in the middle of the 2.2 m sidewalks
        tree_lat = road_w * 0.5 + 1.55
        d = 34.0
        while d <= length - 16.0:
            y_rd = _interp_ext_y(ext, d) + 0.12
            for side in (-1.0, 1.0):
                px = ox + tx * d + rx * (side * tree_lat)
                pz = oz + tz * d + rz * (side * tree_lat)
                if edge_idx.min_clearance(px, pz)[0] >= 2.6:
                    ok_tree = True
                    for obb in sat_obbs:
                        if base_mod.obb_overlap_sat((px, pz, 1.8, 1.8, 0.0), obb, pad=0.25):
                            ok_tree = False
                            break
                    if ok_tree:
                        sc = round(rng.uniform(0.92, 1.15), 2)
                        sector["foliage"].append({
                            "asset": "tree_vn_oil_shade",
                            "asset_type": "tree_vn_oil_shade",
                            "pos": [r2(px), r2(y_rd), r2(pz)],
                            "yaw_rad": r4(wrap_pi(rng.uniform(-math.pi, math.pi))),
                            "yaw_deg": r2(rng.uniform(-180.0, 180.0)),
                            "scale": [sc, round(sc * 1.02, 2), sc],
                            "s_m": r2(s_tag),
                        })
                        added_ext_trees += 1
            d += 38.0

    dress_deep_continuation(ext_meta["tn_ext"], 13.0, base_mod.JCT_2_S, row_step=30.0, b2_step=48.0, include_poles=True, max_rows_per_side=8, max_b2_per_side=4)
    dress_deep_continuation(ext_meta["ds13_ext"], 14.0, 228.0, row_step=34.0, b2_step=56.0, include_poles=True, max_rows_per_side=5, max_b2_per_side=2)
    dress_deep_continuation(ext_meta["xalo_s_ext"], 22.0, 0.0, row_step=50.0, b2_step=70.0, include_poles=False, max_rows_per_side=3, max_b2_per_side=2)

    # 6. Dense Belt 1-2 architectural fill across Km 01 (s = 80..1,035 m), tile-parity batched for <350 DC & <=360k 1P Prims!
    nw_face_yaw = yaw_facing_dir(base_mod.ML_RIGHT_X, base_mod.ML_RIGHT_Z)
    se_face_yaw = yaw_facing_dir(-base_mod.ML_RIGHT_X, -base_mod.ML_RIGHT_Z)

    # 6a. NW Belt-1 remaining wide gaps + Belt-2 collector (-62 m) BOTH sides (tile-parity A/B!)
    nw_block_centers = (
        125.0, 225.0, 325.0,
        368.0, 412.0, 444.0, 488.0, 526.0, 572.0, 612.0,
        658.0, 696.0, 744.0, 822.0, 868.0, 902.0, 954.0, 996.0,
    )
    for sc in nw_block_centers:
        # Belt-1 NW wide gap fill
        x1, z1 = cor.xz(sc, -31.8)
        try_add_bldg(x1, z1, nw_face_yaw, row_asset_for_tile(x1, z1), sc, belt=1, min_drivable=2.2, min_scenic=1.4, pad_obb=0.7)
        # Belt-2 collector (-62 m) SE frontage (lat = -47.2 m, facing NW toward collector)
        if sc >= 350.0:
            x2, z2 = cor.xz(sc, -47.2)
            try_add_bldg(x2, z2, se_face_yaw, row_asset_for_tile(x2, z2), sc, belt=2, min_drivable=2.4, min_scenic=1.2, pad_obb=0.7)
            # Belt-2 collector (-62 m) NW frontage (lat = -76.5 m, facing SE toward collector)
            x3, z3 = cor.xz(sc, -76.5)
            try_add_bldg(x3, z3, nw_face_yaw, row_asset_for_tile(x3, z3), sc, belt=2, min_drivable=2.6, min_scenic=1.2, pad_obb=0.7)

    # 6b. Dense Belt 2-3 `kit_vn_belt2_neighborhood_block` across NW (-94, -138 m) & SE (+88, +136 m), s = 100..1,035 m!
    for s_nb in range(100, 1035, 48):
        sf = float(s_nb)
        for lat_nb, yw_nb in ((-94.0, nw_face_yaw), (-138.0, se_face_yaw)):
            px, pz = cor.xz(sf + rng.uniform(-3.0, 3.0), lat_nb + rng.uniform(-2.0, 2.0))
            try_add_bldg(
                px, pz, yw_nb + math.radians(rng.uniform(-4.0, 4.0)),
                "kit_vn_belt2_neighborhood_block", sf, belt=2,
                sc_xz=round(rng.uniform(0.96, 1.06), 2), sc_y=round(rng.uniform(0.92, 1.15), 2),
                min_drivable=3.5, min_scenic=1.5, pad_obb=1.5,
            )
        if sf >= 160.0:
            for lat_nb, yw_nb in ((88.0, se_face_yaw), (136.0, nw_face_yaw)):
                px, pz = cor.xz(sf + rng.uniform(-3.0, 3.0), lat_nb + rng.uniform(-2.0, 2.0))
                try_add_bldg(
                    px, pz, yw_nb + math.radians(rng.uniform(-4.0, 4.0)),
                    "kit_vn_belt2_neighborhood_block", sf, belt=2,
                    sc_xz=round(rng.uniform(0.96, 1.06), 2), sc_y=round(rng.uniform(0.92, 1.15), 2),
                    min_drivable=3.5, min_scenic=1.5, pad_obb=1.5,
                )

    # 7. Authentic VN Sidewalk & Forecourt Street Life Micro-Props (STRICT >= 1.8 m clear of ALL drivable asphalt!)
    micro_placed_xy: list[tuple[float, float, float]] = []  # (x, z, keepout_r)
    for p in sector["props"]:
        if float(p.get("s_m", 9999.0)) <= 1060.0:
            micro_placed_xy.append((float(p["pos"][0]), float(p["pos"][2]), 2.6))

    def can_place_micro(
        px: float,
        pz: float,
        asset: str,
        yaw_rad: float,
        min_drivable: float = 1.85,
        min_scenic: float = 0.25,
        min_sep: float = 2.6,
        allow_on_bldg_pad: float = 0.0,
        skip_micro_sep: bool = False,
    ) -> bool:
        pw, pd = V022_FOOTPRINTS_XZ[asset]
        yw = wrap_pi(yaw_rad)
        corners = base_mod.obb_corners_xz(px, pz, pw, pd, yw)
        if edge_idx.min_clearance(px, pz)[0] < min_drivable:
            return False
        for cx_p, cz_p in corners:
            if edge_idx.min_clearance(cx_p, cz_p)[0] < min_drivable:
                return False
            if min_scenic > 0.0 and scenic_idx.min_clearance(cx_p, cz_p)[0] < min_scenic:
                return False
        pobb = (px, pz, pw, pd, yw)
        for obb in sat_obbs:
            if base_mod.obb_overlap_sat(pobb, obb, pad=allow_on_bldg_pad):
                return False
        if not skip_micro_sep:
            for ox_m, oz_m, kr in micro_placed_xy:
                if math.hypot(px - ox_m, pz - oz_m) < max(min_sep, kr):
                    return False
        return True

    def resolve_sidewalk_or_lot_y(px: float, pz: float, s_m: float, fallback_y: float) -> float:
        ly = query_lot_y(px, pz)
        if ly is not None:
            return ly
        return fallback_y

    # 7a. `prop_vn_tree_planter_curb` DIRECTLY under existing urban sidewalk trees (BXMD, Duong So 13, Song Hanh 0..680 m!)
    for tr in sector["foliage"]:
        if tr["asset"] not in ("tree_vn_oil_shade", "tree_vn_royal_palm"):
            continue
        st = float(tr.get("s_m", 9999.0))
        if st > 695.0:
            continue
        tx_p, ty_p, tz_p = float(tr["pos"][0]), float(tr["pos"][1]), float(tr["pos"][2])
        ec_t, eid_t = edge_idx.min_clearance(tx_p, tz_p)
        if not (2.85 <= ec_t <= 6.2):
            continue
        # Orient planter aligned to corridor / Duong So 13
        yw_p = cor.yaw_ml
        if not can_place_micro(tx_p, tz_p, "prop_vn_tree_planter_curb", yw_p, min_drivable=1.85, min_scenic=0.0, skip_micro_sep=True):
            continue
        if eid_t == "bxmd_moi_apron":
            py_p = float(meta["apron_y"])
        elif eid_t == "duong_so_13_exit":
            py_p = ty_p + 0.06
        else:
            s_loc, _ = cor.to_slat(tx_p, tz_p)
            py_p = cor.sample_y(clamp(s_loc, 0.0, 695.0)) + 0.125
        add_prop_raw("prop_vn_tree_planter_curb", tx_p, py_p, tz_p, yw_p, st)
        micro_placed_xy.append((tx_p, tz_p, 2.2))

    # 7b. `prop_vn_sidewalk_cafe_set` (12 lively sets clustered in 5 focal 100 m tiles for optimal Draw Calls!)
    ay_loc = float(meta["apron_y"])
    ap_lat_loc = float(meta["apron_lat"])
    cafe_candidates: list[tuple[float, float, float, float | None]] = [
        # Cluster 1: BXMD Moi West Visitor Forecourt (3 patio sets in same 100 m tile!)
        (82.0, ap_lat_loc - 23.0, nw_face_yaw, ay_loc - 0.06),
        (110.0, ap_lat_loc - 23.0, nw_face_yaw, ay_loc - 0.06),
        (118.0, ap_lat_loc - 23.0, nw_face_yaw, ay_loc - 0.06),
        # Cluster 2: Suoi Tien / Corner Cafe NW patio (s = 508..540, 3 sets in 1 tile!)
        (511.0, -25.8, nw_face_yaw, None),
        (529.0, -25.8, nw_face_yaw, None),
        (536.0, -25.8, nw_face_yaw, None),
        # Cluster 3: Ga Metro South & North brick plazas (5 sets across 2 plaza tiles!)
        (434.0, 27.2, se_face_yaw, None),
        (444.0, 29.5, se_face_yaw, None),
        (454.0, 27.2, se_face_yaw, None),
        (530.0, 27.2, se_face_yaw, None),
        (542.0, 29.5, se_face_yaw, None),
        (552.0, 27.2, se_face_yaw, None),
        # Cluster 4: Nga Ba Thong Nhat NW & SE corners (s = 740..816, 4 sets!)
        (745.0, -25.8, nw_face_yaw, None),
        (752.0, -25.8, nw_face_yaw, None),
        (814.0, -25.8, nw_face_yaw, None),
        (755.0, 26.2, se_face_yaw, None),
        (762.0, 26.2, se_face_yaw, None),
        (746.0, 26.2, se_face_yaw, None),
    ]
    for sc, lc, ywc, y_ovr in cafe_candidates:
        if added_props["prop_vn_sidewalk_cafe_set"] >= 12:
            break
        for d_lat in (0.0, -1.6 if lc < 0 else 1.6, 1.4 if lc < 0 else -1.4):
            px, pz = cor.xz(sc, lc + d_lat)
            if can_place_micro(px, pz, "prop_vn_sidewalk_cafe_set", ywc, min_drivable=1.95, min_scenic=0.6, min_sep=3.2):
                py = y_ovr if y_ovr is not None else resolve_sidewalk_or_lot_y(px, pz, sc, cor.sample_y(sc) + 0.13)
                add_prop_raw("prop_vn_sidewalk_cafe_set", px, py, pz, ywc, sc)
                micro_placed_xy.append((px, pz, 3.2))
                break

    # 7c. `prop_vn_motorbike_row` (20 clusters paired neatly inside 6-7 focal 100 m urban tiles!)
    moto_candidates: list[tuple[float, float, float, float | None]] = [
        # Cluster 1: BXMD Moi West Visitor Forecourt (5 rows in 1 tile!)
        (56.0, ap_lat_loc - 21.5, nw_face_yaw, ay_loc - 0.06),
        (74.0, ap_lat_loc - 21.5, nw_face_yaw, ay_loc - 0.06),
        (90.0, ap_lat_loc - 21.5, nw_face_yaw, ay_loc - 0.06),
        (126.0, ap_lat_loc - 21.5, nw_face_yaw, ay_loc - 0.06),
        (142.0, ap_lat_loc - 21.5, nw_face_yaw, ay_loc - 0.06),
        # Cluster 2: Red Showroom & Metro South plaza (5 rows in 1-2 tiles!)
        (376.0, 26.5, se_face_yaw, None),
        (384.0, 26.5, se_face_yaw, None),
        (430.0, 26.8, se_face_yaw, None),
        (438.0, 26.8, se_face_yaw, None),
        (448.0, 26.8, se_face_yaw, None),
        # Cluster 3: Suoi Tien NW shophouses (s = 490..544, 4 rows in 1 tile!)
        (492.0, -24.4, nw_face_yaw, None),
        (500.0, -24.4, nw_face_yaw, None),
        (518.0, -24.6, nw_face_yaw, None),
        (538.0, -24.6, nw_face_yaw, None),
        # Cluster 4: Metro North SE plaza (4 rows in 1 tile!)
        (524.0, 26.8, se_face_yaw, None),
        (536.0, 26.8, se_face_yaw, None),
        (544.0, 26.8, se_face_yaw, None),
        (560.0, 26.8, se_face_yaw, None),
        # Cluster 5: Nga Ba Thong Nhat NW & SE corners (5 rows in 1-2 tiles!)
        (730.0, 26.2, se_face_yaw, None),
        (738.0, 26.2, se_face_yaw, None),
        (736.0, -24.8, nw_face_yaw, None),
        (824.0, -24.8, nw_face_yaw, None),
        (832.0, -24.8, nw_face_yaw, None),
        # Cluster 6: Binh An shops & yards (4 rows in 1 tile!)
        (896.0, -25.2, nw_face_yaw, None),
        (904.0, -25.2, nw_face_yaw, None),
        (916.0, 25.4, se_face_yaw, None),
        (924.0, 25.4, se_face_yaw, None),
    ]
    for sm, lm, ywm, y_ovr in moto_candidates:
        if added_props["prop_vn_motorbike_row"] >= 20:
            break
        for d_lat in (0.0, -1.2 if lm < 0 else 1.2):
            px, pz = cor.xz(sm, lm + d_lat)
            if can_place_micro(px, pz, "prop_vn_motorbike_row", ywm, min_drivable=1.95, min_scenic=0.6, min_sep=2.8):
                py = y_ovr if y_ovr is not None else resolve_sidewalk_or_lot_y(px, pz, sm, cor.sample_y(sm) + (0.13 if sm < 680.0 else 0.04))
                add_prop_raw("prop_vn_motorbike_row", px, py, pz, ywm, sm)
                micro_placed_xy.append((px, pz, 2.7))
                break

    # Add 2 motorbike rows along Duong So 13 SW shop apron
    for d_m in (122.0, 146.0):
        smp = base_mod.sample_polyline_at_s(meta["ds13_cps"], d_m)
        px = smp["x"] - smp["rx"] * 12.6
        pz = smp["z"] - smp["rz"] * 12.6
        ywm = yaw_facing_dir(smp["rx"], smp["rz"])
        if can_place_micro(px, pz, "prop_vn_motorbike_row", ywm, min_drivable=2.0, min_scenic=0.5, min_sep=2.8):
            py = resolve_sidewalk_or_lot_y(px, pz, 270.0, smp["y"] + 0.13)
            add_prop_raw("prop_vn_motorbike_row", px, py, pz, ywm, 270.0)
            micro_placed_xy.append((px, pz, 2.7))

    # 7d. `prop_vn_utility_cabinet` (9 instances paired cleanly inside 4-5 sidewalk focal tiles!)
    cab_candidates: list[tuple[float, float, float, float | None]] = [
        (60.0, ap_lat_loc - 19.6, nw_face_yaw, ay_loc - 0.06),
        (106.0, ap_lat_loc - 19.6, nw_face_yaw, ay_loc - 0.06),
        (146.0, ap_lat_loc - 19.6, nw_face_yaw, ay_loc - 0.06),
        (370.0, 25.0, se_face_yaw, None),
        (426.0, 25.2, se_face_yaw, None),
        (556.0, 25.2, se_face_yaw, None),
        (564.0, -24.4, nw_face_yaw, None),
        (728.0, -24.6, nw_face_yaw, None),
        (748.0, 25.0, se_face_yaw, None),
        (818.0, -24.8, nw_face_yaw, None),
        (838.0, 25.2, se_face_yaw, None),
        (934.0, -25.0, nw_face_yaw, None),
    ]
    for sc, lc, ywc, y_ovr in cab_candidates:
        if added_props["prop_vn_utility_cabinet"] >= 9:
            break
        for d_lat in (0.0, -1.2 if lc < 0 else 1.2, 0.8 if lc < 0 else -0.8):
            px, pz = cor.xz(sc, lc + d_lat)
            if can_place_micro(px, pz, "prop_vn_utility_cabinet", ywc, min_drivable=1.95, min_scenic=0.6, min_sep=2.6):
                py = y_ovr if y_ovr is not None else resolve_sidewalk_or_lot_y(px, pz, sc, cor.sample_y(sc) + (0.13 if sc < 680.0 else 0.04))
                add_prop_raw("prop_vn_utility_cabinet", px, py, pz, ywc, sc)
                micro_placed_xy.append((px, pz, 2.6))
                break

    # 7e. `prop_vn_parking_car_sedan` (14 sedans tightly grouped in 4 real parking lots -> minimal Draw Calls!)
    ay = float(meta["apron_y"])
    ap_lat = float(meta["apron_lat"])
    ds_mid = base_mod.sample_polyline_at_s(meta["ds13_cps"], 136.0)
    sedan_candidates: list[tuple[float, float, float, float, float | None]] = [
        # Lot 1: BXMD Moi West Visitor Concrete Lot (6 sedans in 1 tile!)
        (62.0, ap_lat - 28.0, nw_face_yaw, 62.0, ay - 0.06),
        (69.0, ap_lat - 28.0, nw_face_yaw, 69.0, ay - 0.06),
        (96.0, ap_lat - 28.0, nw_face_yaw, 96.0, ay - 0.06),
        (103.0, ap_lat - 28.0, nw_face_yaw, 103.0, ay - 0.06),
        (130.0, ap_lat - 28.0, nw_face_yaw, 130.0, ay - 0.06),
        (137.0, ap_lat - 28.0, nw_face_yaw, 137.0, ay - 0.06),
        # Lot 2: Red Showroom Commercial Plaza (3 showroom sedans in 1 tile!)
        (376.0, 48.0, se_face_yaw, 376.0, 15.12),
        (381.0, 48.0, se_face_yaw, 381.0, 15.12),
        (408.0, 48.0, se_face_yaw, 408.0, 15.12),
        # Lot 3: Nga Ba Thong Nhat & Binh An SE Forecourt Driveways (3 sedans in 1-2 tiles!)
        (710.0, 27.5, se_face_yaw, 710.0, None),
        (716.0, 27.5, se_face_yaw, 716.0, None),
        (830.0, 27.5, se_face_yaw, 830.0, None),
    ]
    for s_sd, lat_sd, yw_sd, s_tag, y_ovr in sedan_candidates:
        if added_props["prop_vn_parking_car_sedan"] >= 14:
            break
        px, pz = cor.xz(s_sd, lat_sd)
        if can_place_micro(px, pz, "prop_vn_parking_car_sedan", yw_sd, min_drivable=2.2, min_scenic=1.0, min_sep=3.6, allow_on_bldg_pad=0.3):
            py = y_ovr if y_ovr is not None else resolve_sidewalk_or_lot_y(px, pz, s_sd, cor.sample_y(s_sd) + 0.08)
            add_prop_raw("prop_vn_parking_car_sedan", px, py, pz, yw_sd, s_tag)
            pw, pd = V022_FOOTPRINTS_XZ["prop_vn_parking_car_sedan"]
            sat_obbs.append((px, pz, pw, pd, wrap_pi(yw_sd)))
            micro_placed_xy.append((px, pz, 3.8))

    # Lot 4: 2 visitor sedans cleanly in BV Ung Buou courtyard (1 tile!)
    for d_off in (-28.0, -22.5):
        px = ds_mid["x"] + ds_mid["tx"] * d_off + ds_mid["rx"] * 18.5
        pz = ds_mid["z"] + ds_mid["tz"] * d_off + ds_mid["rz"] * 18.5
        yw_h = yaw_facing_dir(-ds_mid["rx"], -ds_mid["rz"])
        if added_props["prop_vn_parking_car_sedan"] < 14 and can_place_micro(
            px, pz, "prop_vn_parking_car_sedan", yw_h, min_drivable=2.2, min_scenic=1.0, min_sep=3.6, allow_on_bldg_pad=0.3
        ):
            add_prop_raw("prop_vn_parking_car_sedan", px, 18.22, pz, yw_h, 285.0)
            pw, pd = V022_FOOTPRINTS_XZ["prop_vn_parking_car_sedan"]
            sat_obbs.append((px, pz, pw, pd, wrap_pi(yw_h)))
            micro_placed_xy.append((px, pz, 3.8))

    # 8. 2.5D Layered Horizon Mid-Ribbons (Thu Duc / Di An urban skyline + seamless Stages 2..5 perimeter)
    sector["horizon_25d_ribbons"] = _build_km01_horizon_ribbons(cor)

    return {
        "paved_lots": len(paved_lots),
        "seated_existing_km01_buildings": seated_existing,
        "pruned_old_km01_b2_bldgs": pruned_old_b2,
        "pruned_old_km01_grid_foliage": pruned_old_fol,
        "scenic_roads": len(scenic_roads),
        "horizon_25d_ribbons": len(sector["horizon_25d_ribbons"]),
        "added_buildings": added_bldgs,
        "added_props": added_props,
        "ext_street_furniture": {
            "lamps": added_ext_lamps,
            "poles": added_ext_poles,
            "trees": added_ext_trees,
        },
    }
