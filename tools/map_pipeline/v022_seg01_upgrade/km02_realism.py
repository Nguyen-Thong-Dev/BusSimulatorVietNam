"""Km 02 (s = 1,050..2,100 m) v0.2.2 Realism Overhaul upgrade pass for seg_01_tphcm_bxmd.

Preserves 100% of Km 01 v0.2.2 (s <= 1,050 m) and Stages 3..5 (s > 2,100 m) untouched while
upgrading Km 02 (`Dai Ly Xe Tai Xuong Loi` -> `Cong & Doi Rung Den Hung` -> `KCN Binh An`
-> `Nga Ba Duong Thong Nhat` -> `CHXD Binh An` -> LIVE `Gara O To Binh An` -> `Duong So 4`
-> `Tong Kho Dai An` -> `Nha May NGK Sai Gon` -> LIVE `Tram Xang Dau Hiep Phu 2`
-> `Co Gioi Vinh Hung`) with:
  1. Gentle Km 02 flat-yard DEM noise-pit floor (< 2.55 m only; preserves Doi Den Hung hills!).
  2. Continuous paved concrete/plaza forecourts (`paved_lots`, min_road_clear >= 0.50 m).
  3. KCN Binh An Belt-2 spine road, 5 perpendicular concrete access alleys, two 250 m deep NW
     urban/industrial continuations behind `sr_duong_thong_nhat_w` & `sr_duong_so_4_w`, and
     a curved 220 m SE Doi Den Hung forested park boulevard (`scenic_roads`).
  4. Tile-parity Belt 2-3 NW urban/KCN backfill + lush continuous SE Doi Den Hung tropical
     forest + co-located industrial/sidewalk micro-props.
  5. Updated Km 02 2.5D horizon ribbons (NW KCN/Di An urban + SE Doi Den Hung forest).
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
    r2,
    r4,
    rect_slat_poly,
    right_from_fwd,
    sample_polygon_points,
    smoothstep_range,
    wrap_pi,
    yaw_facing_dir,
)

KCN_ALLEY_STATIONS: tuple[float, ...] = (1146.0, 1290.0, 1755.2, 1825.0, 1893.6)
ST_TINTS_KM02: tuple[list[float], ...] = (
    [1.00, 1.00, 1.00],
    [1.04, 0.99, 0.93],
    [0.94, 1.00, 0.96],
    [0.95, 0.97, 1.03],
    [1.02, 0.96, 0.91],
    [0.97, 0.96, 0.92],
)


def _stabilize_km02_industrial_dem(cor: Any, sector: dict) -> None:
    """Floor raw-DEM noise pits (< 2.55 m) inside Km 02 industrial flats (s = 1,045..2,105 m) ONLY.

    Preserves all elevated Doi Den Hung hillside cells (> 2.55 m), Km 01 (s < 1,045 m), and
    Stages 3..5 (s > 2,105 m) 100% intact. Matches Stage 3's 2.55 m reclaimed floor seamlessly!
    """
    dh = sector["dem_heightfield"]
    nx = int(dh["nx"])
    nz = int(dh["nz"])
    x_min, x_max = float(dh["x_min"]), float(dh["x_max"])
    z_min, z_max = float(dh["z_min"]), float(dh["z_max"])
    rows = dh["rows_s_to_n"]
    for iz in range(nz):
        z = z_max - (z_max - z_min) * (iz / float(nz - 1))
        if z > -580.0 or z < -2040.0:
            continue
        row = rows[iz]
        for ix in range(nx):
            x = x_min + (x_max - x_min) * (ix / float(nx - 1))
            if x < 120.0 or x > 1520.0:
                continue
            s_c, lat_c = cor.to_slat(x, z)
            if 1045.0 <= s_c <= 2110.0 and -335.0 <= lat_c <= 170.0:
                w_s = min(
                    smoothstep_range(1045.0, 1075.0, s_c),
                    1.0 - smoothstep_range(2080.0, 2110.0, s_c),
                )
                w_l = (
                    smoothstep_range(-335.0, -280.0, lat_c)
                    if lat_c < 0.0
                    else (1.0 - smoothstep_range(125.0, 170.0, lat_c))
                )
                w = w_s * w_l
                if w <= 1e-4:
                    continue
                floor_y = 2.55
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


def _build_km02_paved_lots(
    cor: Any,
    ground: SculptedGroundSampler,
    road_strip_idx: ExactRoadStripIndex,
) -> list[dict]:
    """Build continuous Km 02 paved concrete compound yards, ceremonial plazas & fuel/garage aprons."""
    lots: list[dict] = []

    def add_lot(
        lot_id: str,
        poly: list[list[float]],
        kind: str,
        marking: str,
        y_target: float,
        min_skirt: float = 0.85,
        auto_lift: bool = True,
        max_lift_m: float = 0.35,
    ) -> None:
        c_min, hit_e = poly_min_road_clearance(poly, road_strip_idx)
        if c_min < 0.50:
            raise AssertionError(
                f"Km02 paved_lot '{lot_id}' too close to drivable road '{hit_e}': clear={c_min:.2f}m (< 0.50m)"
            )
        pts = sample_polygon_points(poly, edge_step=3.5, grid_step=6.0)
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

    # 1. NW KCN Binh An Concrete Compound Aprons (s = 1,055..2,095 m, lat = -22.4..-74.0 m)
    # Cleanly split around the 5 perpendicular KCN alleys & Gara Binh An connected loop!
    nw_yard_specs: list[tuple[str, float, float, float, float, str, float | None]] = [
        ("lot_km02_nw_xuong_loi", 1055.0, 1142.4, -74.0, -22.4, "none", None),
        ("lot_km02_nw_kcn_a", 1149.6, 1218.0, -74.0, -22.4, "none", None),
        ("lot_km02_nw_kcn_b", 1218.6, 1286.4, -74.0, -22.4, "none", None),
        ("lot_km02_nw_kcn_c", 1293.6, 1372.0, -74.0, -22.4, "none", None),
        # Gara O To Binh An Loop (sr_gara_binh_an_loop occupies lat = -42.75..-53.25)
        ("lot_km02_nw_gara_inner", 1413.0, 1577.0, -41.6, -22.4, "none", 3.13),
        ("lot_km02_nw_gara_outer_s", 1413.0, 1492.0, -74.0, -54.4, "none", 3.14),
        ("lot_km02_nw_gara_service_apron", 1492.6, 1548.0, -74.0, -54.4, "parking_bays", 3.14),
        ("lot_km02_nw_gara_outer_n", 1548.6, 1577.0, -74.0, -54.4, "none", 3.14),
        # North KCN Binh An -> Tong Kho Dai An -> Nha May NGK Sai Gon -> Km 2.10
        ("lot_km02_nw_duong4_n", 1618.0, 1686.0, -74.0, -22.4, "none", None),
        ("lot_km02_nw_crane_yard", 1686.6, 1751.6, -74.0, -22.4, "none", None),
        ("lot_km02_nw_tongkho_s", 1758.8, 1821.0, -74.0, -22.4, "none", None),
        ("lot_km02_nw_tongkho_n", 1829.0, 1890.0, -74.0, -22.4, "none", None),
        ("lot_km02_nw_ngk_plant", 1897.2, 1998.0, -74.0, -22.4, "curb_border", 3.06),
        ("lot_km02_nw_binhan_end", 1998.6, 2095.0, -74.0, -22.4, "none", None),
    ]
    for lid, s0, s1, l0, l1, mrk, y_ovr in nw_yard_specs:
        yt = y_ovr if y_ovr is not None else (cor.sample_y(0.5 * (s0 + s1)) + 0.02)
        add_lot(
            lid, rect_slat_poly(cor, s0, s1, l0, l1, step_s=22.0),
            "concrete_forecourt", mrk, yt, min_skirt=0.85, auto_lift=(y_ovr is None),
        )

    # 2. SE Forecourts, Quang Truong Den Hung Ceremonial Plazas, Machinery Yards & LIVE Fuel Apron!
    # Cleanly clear of plaza_den_hung_e (s=1158..1254) and apron_hiep_phu_fuel_e (s=1900..2020)!
    add_lot(
        "lot_km02_se_machinery_s",
        rect_slat_poly(cor, 1055.0, 1146.0, 22.4, 60.0, step_s=22.0),
        "concrete_forecourt", "none", cor.sample_y(1100.0) + 0.02, min_skirt=0.85, auto_lift=True,
    )
    # Quang Truong & Cong Den Hung ceremonial concrete plazas & visitor parking wings (flush y=2.99 with plaza_den_hung_e!)
    add_lot(
        "lot_km02_se_den_hung_center_plaza",
        rect_slat_poly(cor, 1193.5, 1218.5, 25.5, 58.0, step_s=15.0),
        "concrete_forecourt", "curb_border", 2.99, min_skirt=0.85, auto_lift=False,
    )
    add_lot(
        "lot_km02_se_den_hung_south_wing",
        rect_slat_poly(cor, 1147.0, 1173.0, 38.0, 66.0, step_s=15.0),
        "concrete_forecourt", "parking_bays", 2.99, min_skirt=0.85, auto_lift=False,
    )
    add_lot(
        "lot_km02_se_den_hung_north_wing",
        rect_slat_poly(cor, 1239.0, 1261.0, 38.0, 68.0, step_s=15.0),
        "concrete_forecourt", "none", 2.99, min_skirt=0.85, auto_lift=False,
    )

    # Continuous SE Machinery Yards, CHXD Binh An & Warehouses (s = 1,264..1,894 m, lat = +22.4..+64.0 m)
    se_yard_specs: list[tuple[str, float, float, float, float, str, float | None]] = [
        ("lot_km02_se_excavator_a", 1264.0, 1355.0, 22.4, 62.0, "none", None),
        ("lot_km02_se_excavator_b", 1355.6, 1455.0, 22.4, 62.0, "none", None),
        ("lot_km02_se_chxd_binh_an", 1455.6, 1555.0, 22.4, 64.0, "parking_bays", 3.12),
        ("lot_km02_se_kho_tuyen_duong", 1555.6, 1665.0, 22.4, 64.0, "none", None),
        ("lot_km02_se_blue_grille_yard", 1665.6, 1775.0, 22.4, 64.0, "none", None),
        ("lot_km02_se_kcn_warehouse", 1775.6, 1894.0, 22.4, 66.0, "none", None),
        # LIVE Tram Xang Dau Hiep Phu 2 flush concrete fuel forecourts (clear of apron_hiep_phu_fuel_e lat=29.5..40.5!)
        ("lot_km02_se_hiep_phu_island", 1947.0, 1973.0, 22.4, 28.0, "none", 3.07),
        ("lot_km02_se_hiep_phu_service", 1916.0, 2002.0, 41.6, 68.0, "parking_bays", 3.07),
        # Dai Ly Xe Tai Dong Nam & Co Gioi Vinh Hung concrete yards
        ("lot_km02_se_dongnam_dealer", 2003.0, 2026.0, 32.0, 68.0, "none", 3.11),
        ("lot_km02_se_vinh_hung", 2027.0, 2095.0, 22.4, 68.0, "none", 3.14),
    ]
    for lid, s0, s1, l0, l1, mrk, y_ovr in se_yard_specs:
        yt = y_ovr if y_ovr is not None else (cor.sample_y(0.5 * (s0 + s1)) + 0.02)
        add_lot(
            lid, rect_slat_poly(cor, s0, s1, l0, l1, step_s=22.0),
            "concrete_forecourt", mrk, yt, min_skirt=0.85, auto_lift=(y_ovr is None),
        )

    return lots


def _seat_existing_km02_on_lots(sector: dict, km02_lots: list[dict]) -> int:
    """Seat existing Km 02 Belt 1-2 buildings (and sunken KCN background factories) flush onto Km 02 paved_lots."""
    seated = 0
    lot_boxes = []
    for lot in km02_lots:
        poly = lot["points_xz"]
        xs = [p[0] for p in poly]
        zs = [p[1] for p in poly]
        lot_boxes.append((min(xs), max(xs), min(zs), max(zs), float(lot["y"]), poly))

    for b in sector["buildings"]:
        sb = float(b.get("s_m", 0.0))
        if not (1050.0 <= sb <= 2100.0) or int(b.get("belt", 1)) == 3:
            continue
        bx, _, bz = float(b["pos"][0]), float(b["pos"][1]), float(b["pos"][2])
        for x0, x1, z0, z1, ly, poly in lot_boxes:
            if x0 <= bx <= x1 and z0 <= bz <= z1 and point_in_poly_xz(bx, bz, poly):
                b["pos"][1] = r2(ly - 0.02)
                seated += 1
                break

    # Also flush-seat the two non-POI background KCN factories (previously at y=2.24..2.31 in raw DEM pits)
    for h in sector["hero_placements"]:
        if h.get("asset") == "hero_kcn_factory_blue_white":
            hx, _, hz = float(h["pos"][0]), float(h["pos"][1]), float(h["pos"][2])
            for x0, x1, z0, z1, ly, poly in lot_boxes:
                if x0 <= hx <= x1 and z0 <= hz <= z1 and point_in_poly_xz(hx, hz, poly):
                    h["pos"][1] = r2(ly - 0.02)
                    seated += 1
                    break
    return seated


def _build_km02_scenic_roads(
    cor: Any,
    ground: SculptedGroundSampler,
) -> tuple[list[dict], dict]:
    """Build Km 02 KCN Binh An internal street grid, 2 deep 250 m NW stubs & curved 220 m Doi Den Hung park blvd."""
    scenic_roads: list[dict] = []

    def add_corridor_spine(rid: str, s0: float, s1: float, lat_m: float, width_m: float) -> None:
        n_seg = max(2, int(round((s1 - s0) / 22.0)))
        xz_pts = [cor.xz(s0 + (s1 - s0) * (k / float(n_seg)), lat_m) for k in range(n_seg + 1)]
        ys = [max(ground.sample_max_rendered_terrain_y(px, pz) + 0.14, 2.72) for px, pz in xz_pts]
        ys = _smooth_y_series(ys, lock_first=False, lock_last=False)
        for idx_y, (px, pz) in enumerate(xz_pts):
            ys[idx_y] = max(ys[idx_y], ground.sample_max_rendered_terrain_y(px, pz) + 0.12)
        scenic_roads.append({
            "id": rid,
            "kind": "collector_asphalt",
            "width_m": width_m,
            "curbs": True,
            "sidewalks": True,
            "markings": "center_dash",
            "points_xyz": [[r2(px), r2(py), r2(pz)] for (px, pz), py in zip(xz_pts, ys)],
        })

    # 1. Parallel NW Belt-2 KCN Spine Road (lat = -82 m, width = 9.5 m, split cleanly around Duong TN & Duong So 4!)
    add_corridor_spine("scenic_km02_nw_kcn_spine_s", 1060.0, 1376.0, -82.0, 9.5)
    add_corridor_spine("scenic_km02_nw_kcn_spine_m", 1394.0, 1596.0, -82.0, 9.5)
    add_corridor_spine("scenic_km02_nw_kcn_spine_n", 1614.0, 2080.0, -82.0, 9.5)

    # 2. 5 Perpendicular 5.5 m concrete KCN access alleys connecting Belt-1 yards to Belt-2 KCN spine road
    alley_lats = (-21.5, -24.5, -42.0, -62.0, -82.0)
    for idx_a, s_al in enumerate(KCN_ALLEY_STATIONS):
        ry_al = cor.sample_y(s_al)
        xz_pts = [cor.xz(s_al, l_a) for l_a in alley_lats]
        ys = []
        for l_a, (px, pz) in zip(alley_lats, xz_pts):
            if l_a >= -24.6:
                ys.append(ry_al + 0.05)
            elif abs(l_a - (-82.0)) < 0.5:
                ys.append(ground.sample_ground_y(px, pz) + 0.095)
            else:
                ys.append(ground.sample_ground_y(px, pz) + 0.09)
        scenic_roads.append({
            "id": f"scenic_km02_kcn_alley_{idx_a + 1:02d}",
            "kind": "alley_concrete",
            "width_m": 5.5,
            "curbs": False,
            "sidewalks": False,
            "markings": "none",
            "s_m": s_al,
            "points_xyz": [[r2(px), r2(py), r2(pz)] for (px, pz), py in zip(xz_pts, ys)],
        })

    # 3. Two Deep 250 m NW KCN Continuations extending smoothly past sr_duong_thong_nhat_w & sr_duong_so_4_w elbows!
    ext_meta: dict[str, dict] = {}
    for key, rid, s_jct in (
        ("tn_kcn_ext", "scenic_km02_duong_thong_nhat_ext", 1385.0),
        ("ds4_kcn_ext", "scenic_km02_duong_so_4_ext", 1605.0),
    ):
        # Start flush at lat = -51.8 m (meeting outer asphalt of sr_gara_binh_an_loop / elbows with ZERO gap!)
        ox, oz = cor.xz(s_jct, -51.8)
        ex, ez = cor.xz(s_jct, -305.0)
        tx, tz = normalize2(ex - ox, ez - oz)
        rx, rz = right_from_fwd(tx, tz)
        length = 253.2
        n_seg = 13
        y0 = 3.16
        xz_pts = [(ox + tx * (length * k / n_seg), oz + tz * (length * k / n_seg)) for k in range(n_seg + 1)]
        ys = []
        for k, (px, pz) in enumerate(xz_pts):
            d_k = length * k / n_seg
            gy = max(ground.sample_max_rendered_terrain_y(px, pz) + 0.14, 2.72)
            blend = smoothstep_range(0.0, 42.0, d_k)
            ys.append(max(y0 * (1.0 - blend) + gy * blend, ground.sample_max_rendered_terrain_y(px, pz) + 0.12))
        ys = _smooth_y_series(ys, lock_first=True)
        for k, (px, pz) in enumerate(xz_pts):
            if k > 0:
                ys[k] = max(ys[k], ground.sample_max_rendered_terrain_y(px, pz) + 0.12)
        scenic_roads.append({
            "id": rid,
            "kind": "collector_asphalt",
            "width_m": 10.5,
            "curbs": True,
            "sidewalks": True,
            "markings": "center_dash",
            "s_m": s_jct,
            "points_xyz": [[r2(px), r2(py), r2(pz)] for (px, pz), py in zip(xz_pts, ys)],
        })
        ext_meta[key] = {
            "ox": ox, "oz": oz, "tx": tx, "tz": tz, "rx": rx, "rz": rz,
            "len_m": length, "ys": ys, "n": n_seg, "s_jct": s_jct,
        }

    # 4. Curved 220 m SE Doi Den Hung Park Boulevard curving behind hero_den_hung_gate into emerald hillside forest!
    dh_slat: list[tuple[float, float]] = []
    n_dh = 14
    for k in range(n_dh + 1):
        u = k / float(n_dh)
        # Starts cleanly at (s=1206, lat=93.5) flush behind plaza_den_hung_e apex (lat=94.0), sweeps SE up Doi Den Hung!
        sk = 1206.0 + 155.0 * (u ** 1.35)
        lk = 93.5 + 162.0 * u
        dh_slat.append((sk, lk))
    dh_xz = [cor.xz(sk, lk) for sk, lk in dh_slat]
    dh_ys = []
    for k, (px, pz) in enumerate(dh_xz):
        u = k / float(n_dh)
        gy = max(ground.sample_max_rendered_terrain_y(px, pz) + 0.14, 2.95)
        blend = smoothstep_range(0.0, 0.25, u)
        dh_ys.append(3.01 * (1.0 - blend) + gy * blend)
    dh_ys = _smooth_y_series(dh_ys, lock_first=True)
    for k, (px, pz) in enumerate(dh_xz):
        if k > 0:
            dh_ys[k] = max(dh_ys[k], ground.sample_max_rendered_terrain_y(px, pz) + 0.12)
    scenic_roads.append({
        "id": "scenic_km02_den_hung_park_blvd",
        "kind": "collector_asphalt",
        "width_m": 10.0,
        "curbs": True,
        "sidewalks": True,
        "markings": "center_dash",
        "s_m": 1206.0,
        "points_xyz": [[r2(px), r2(py), r2(pz)] for (px, pz), py in zip(dh_xz, dh_ys)],
    })
    ext_meta["den_hung_blvd"] = {"pts_xyz": [[px, py, pz] for (px, pz), py in zip(dh_xz, dh_ys)]}

    return scenic_roads, ext_meta


def _interp_ext_y(ext: dict, dist_m: float) -> float:
    u = clamp(dist_m / max(ext["len_m"], 1.0), 0.0, 1.0) * ext["n"]
    i0 = min(ext["n"] - 1, max(0, int(math.floor(u))))
    t = u - i0
    ys = ext["ys"]
    return ys[i0] * (1.0 - t) + ys[i0 + 1] * t


def _update_km02_horizon_ribbons(cor: Any, sector: dict) -> None:
    """Preserve Km 01 urban ribbons (s <= 1,050 m) & upgrade Km 02 (1,050..2,100 m) to NW urban KCN/Di An
    (-290..-355 m) & SE Doi Den Hung green forest (+275..+325 m, band='river_forest'), seamlessly joining Stages 3..5."""
    # Keep Km 01 SW cap, plus trim Km 01 NW/SE cleanly to s = -220..1,060 m so Km 02 joins seamlessly at 1,060 m!
    ribbons: list[dict] = []

    def emit(rid: str, s_vals: list[float], lat_fn: Any, band: str, yb: float, hm: float, tm: float, hf: float) -> None:
        pts = [[r2(cor.xz(sv, lat_fn(sv))[0]), r2(cor.xz(sv, lat_fn(sv))[1])] for sv in s_vals]
        ribbons.append({
            "id": rid, "band": band, "y_base": r2(yb), "height_m": r2(hm),
            "tile_m": r2(tm), "haze_factor": r2(hf), "points_xz": pts,
        })

    # 1. Km 01 NW & SE Thu Duc Urban ribbons (s = -220..1,060 m, identical Km 01 silhouette!)
    s_km1 = [-220.0, -100.0, 20.0, 140.0, 260.0, 380.0, 500.0, 620.0, 740.0, 860.0, 980.0, 1060.0]
    emit(
        "horizon_km01_thuduc_nw", s_km1,
        lambda s: -310.0 - 125.0 * math.exp(-((s - 835.0) / 210.0) ** 2),
        "urban", -16.0, 76.0, 260.0, 0.36,
    )
    emit(
        "horizon_km01_thuduc_se", s_km1,
        lambda s: 320.0 + 24.0 * math.sin(clamp((s + 220.0) / 1460.0, 0.0, 1.0) * math.pi),
        "urban", -16.0, 76.0, 260.0, 0.36,
    )
    for r_old in sector.get("horizon_25d_ribbons", []):
        if r_old.get("id") == "horizon_km01_saigon_sw_cap":
            ribbons.append(r_old)

    # 2. Km 02 NW KCN Binh An / Di An Urban Skyline Ribbon (lat ~ -290 m, bowing to -355 m behind 250 m NW stubs!)
    s_km2 = [1060.0, 1180.0, 1300.0, 1420.0, 1540.0, 1660.0, 1780.0, 1920.0, 2100.0]
    emit(
        "horizon_km02_kcn_dian_nw", s_km2,
        lambda s: -290.0 - 20.0 * (1.0 - smoothstep_range(1060.0, 1200.0, s)) - 65.0 * math.exp(-((s - 1495.0) / 210.0) ** 2),
        "urban", -17.0, 76.0, 260.0, 0.37,
    )

    # 3. Km 02 SE Doi Den Hung Lush Forest Horizon Ribbon (band='river_forest', lat = +275..+325 m!)
    emit(
        "horizon_km02_doi_den_hung_se", s_km2,
        lambda s: 275.0 + 45.0 * (1.0 - smoothstep_range(1060.0, 1200.0, s)) + 52.0 * math.exp(-((s - 1340.0) / 220.0) ** 2),
        "river_forest", -16.0, 72.0, 280.0, 0.36,
    )

    # 4. Seamless Stages 3..5 perimeter continuations + NE Bien Hoa cap (s = 2,100..5,500 m)
    emit(
        "horizon_stg3_4_dian_nw", [2100.0, 2450.0, 2850.0, 3250.0, 3550.0],
        lambda s: -290.0 - 80.0 * smoothstep_range(2100.0, 2750.0, s),
        "urban", -18.0, 74.0, 260.0, 0.38,
    )
    emit(
        "horizon_stg3_4_river_forest_se", [2100.0, 2550.0, 3050.0, 3600.0, 4150.0],
        lambda s: 275.0 + 115.0 * smoothstep_range(2100.0, 2800.0, s),
        "river_forest", -18.0, 70.0, 280.0, 0.38,
    )
    for r_old in sector.get("horizon_25d_ribbons", []):
        if r_old.get("id") in ("horizon_stg4_5_bienhoa_nw", "horizon_stg5_bienhoa_se", "horizon_stg5_bienhoa_ne_cap"):
            ribbons.append(r_old)

    sector["horizon_25d_ribbons"] = ribbons


def apply_km02_realism(
    cor: Any,
    bm: dict,
    edge_idx: Any,
    road_strip_idx: ExactRoadStripIndex,
    meta: dict,
    sector: dict,
    base_mod: Any,
    all_footprints: dict[str, tuple[float, float]],
) -> dict:
    """Apply complete Km 02 (s = 1,050..2,100 m) v0.2.2 Realism Overhaul cleanly on top of Km 01 v0.2.2."""
    rng = random.Random(20260223)

    # 1. Floor Km 02 industrial DEM noise pits (< 2.55 m ONLY; preserves Doi Den Hung hills & Km 01/Stages 3-5!)
    _stabilize_km02_industrial_dem(cor, sector)
    dem = base_mod.DemSampler(bm, dict(sector["dem_heightfield"]))
    ground = SculptedGroundSampler(
        dem, sector["hero_placements"], sector["road_graph"]["edges"], base_mod.sample_edge_catmull_xz
    )

    # 2. Continuous Km 02 paved_lots appended cleanly after Km 01 lots
    km02_lots = _build_km02_paved_lots(cor, ground, road_strip_idx)
    sector.setdefault("paved_lots", []).extend(km02_lots)
    seated_km02 = _seat_existing_km02_on_lots(sector, km02_lots)

    lot_boxes = []
    for lot in km02_lots:
        poly = lot["points_xz"]
        xs = [p[0] for p in poly]
        zs = [p[1] for p in poly]
        lot_boxes.append((min(xs), max(xs), min(zs), max(zs), float(lot["y"]), poly))

    def query_lot_y(px: float, pz: float) -> float | None:
        for x0, x1, z0, z1, ly, poly in lot_boxes:
            if x0 <= px <= x1 and z0 <= pz <= z1 and point_in_poly_xz(px, pz, poly):
                return ly
        return None

    # 3. KCN Binh An internal street grid + 2 deep 250 m NW stubs + curved 220 m Doi Den Hung park blvd
    km02_scenic, ext_meta = _build_km02_scenic_roads(cor, ground)
    sector.setdefault("scenic_roads", []).extend(km02_scenic)
    scenic_idx = ScenicRoadClearanceIndex(sector["scenic_roads"])

    # 3b. Prune ONLY old Km 02 Belt 2-3 buildings/foliage (1,050 < s <= 2,100 m) that clip the new scenic_roads!
    #     Belt-1 buildings, Km 01 (s <= 1,050 m) & Stages 3..5 (s > 2,100 m) remain 100% untouched!
    kept_b: list[dict] = []
    pruned_b = 0
    for b in sector["buildings"]:
        sb = float(b.get("s_m", 0.0))
        if 1050.0 < sb <= 2100.0 and int(b.get("belt", 1)) >= 2:
            bx, _, bz = float(b["pos"][0]), float(b["pos"][1]), float(b["pos"][2])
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

    kept_f: list[dict] = []
    pruned_f = 0
    for f_it in sector["foliage"]:
        sf = float(f_it.get("s_m", 0.0))
        if 1050.0 < sf <= 2100.0:
            fx, _, fz = float(f_it["pos"][0]), float(f_it["pos"][1]), float(f_it["pos"][2])
            _, lat_c = cor.to_slat(fx, fz)
            if abs(lat_c) >= 24.5 and scenic_idx.min_clearance(fx, fz)[0] < 1.2:
                pruned_f += 1
                continue
        kept_f.append(f_it)
    sector["foliage"] = kept_f

    # 4. Build full 2D SAT OBB registry across ALL existing heroes & buildings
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
        sat_obbs.append(base_mod.hero_world_obb(h, extra_pad=1.2))
    for b in sector["buildings"]:
        bw, bd = all_footprints[b["asset"]]
        sc_xz = float(b["scale"][0])
        sat_obbs.append((float(b["pos"][0]), float(b["pos"][2]), bw * sc_xz, bd * sc_xz, float(b["yaw_rad"])))

    # Also protect Km 02 billboards, shelters & parked trucks from new buildings/micro-props
    km02_prop_xy: list[tuple[float, float, float]] = []
    for p in sector["props"]:
        sp = float(p.get("s_m", 0.0))
        if 1040.0 <= sp <= 2110.0:
            km02_prop_xy.append((float(p["pos"][0]), float(p["pos"][2]), 3.0))

    emitted_paths: set[str] = {
        str(x["asset"])
        for arr_k in ("buildings", "props", "foliage")
        for x in sector.get(arr_k, [])
        if "asset_path" in x
    }
    tint_i = 0
    added_bldgs: dict[str, int] = {}
    added_props: dict[str, int] = {}
    added_forest = {"forest_vn_hill_grove": 0, "tree_vn_banyan_dense": 0, "tree_vn_oil_shade": 0}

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
        min_drivable: float = 2.4,
        min_scenic: float = 1.2,
        pad_obb: float = 0.9,
        y_override: float | None = None,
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
            if scenic_idx.min_clearance(px, pz)[0] < min_scenic:
                return False
        if scenic_idx.min_clearance(cx, cz)[0] < min_scenic:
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

        tint = ST_TINTS_KM02[tint_i % len(ST_TINTS_KM02)]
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

    # 5. Dress BOTH 250 m deep NW KCN continuations (`sr_duong_thong_nhat_w` & `sr_duong_so_4_w`)!
    def dress_kcn_continuation(ext: dict) -> None:
        ox, oz = ext["ox"], ext["oz"]
        tx, tz = ext["tx"], ext["tz"]
        rx, rz = ext["rx"], ext["rz"]
        length = ext["len_m"]
        s_tag = float(ext["s_jct"])
        # Sidewalk outer edge is at 5.25 + 0.26 + 2.20 = 7.71 m -> row center at 15.2 m, warehouse at 19.8 m!
        d = 48.0  # start cleanly past lat = -82 m Belt-2 KCN spine road (at d = 30.2 m)!
        idx_k = 0
        while d <= length - 16.0:
            y_rd = _interp_ext_y(ext, d)
            for side in (-1.0, 1.0):
                face_dx, face_dz = (-rx * side, -rz * side)
                placed_side = False
                # Alternate KCN twin warehouses & tile-parity shophouse rows; fallback to nimble shophouse row if tight!
                if idx_k % 2 == 0:
                    px = ox + tx * d + rx * (side * 19.8)
                    pz = oz + tz * d + rz * (side * 19.8)
                    placed_side = try_add_bldg(
                        px, pz, yaw_facing_dir(face_dx, face_dz), "kit_vn_kcn_warehouse_twin", s_tag, belt=2,
                        sc_xz=1.0, sc_y=1.0, min_drivable=2.6, min_scenic=1.1, pad_obb=1.2,
                        y_override=min(y_rd, ground.sample_ground_y(px, pz)) - 0.10,
                    )
                if not placed_side:
                    px = ox + tx * d + rx * (side * 15.2)
                    pz = oz + tz * d + rz * (side * 15.2)
                    try_add_bldg(
                        px, pz, yaw_facing_dir(face_dx, face_dz), row_asset_for_tile(px, pz), s_tag, belt=2,
                        sc_xz=1.0, sc_y=round(rng.uniform(0.95, 1.05), 2), min_drivable=2.6, min_scenic=1.0, pad_obb=1.0,
                        y_override=min(y_rd, ground.sample_ground_y(px, pz)) - 0.10,
                    )
            idx_k += 1
            d += 35.0

        # Belt-2 neighborhood blocks behind the KCN street frontage
        d = 56.0
        while d <= length - 22.0:
            for side in (-1.0, 1.0):
                px = ox + tx * d + rx * (side * 42.0)
                pz = oz + tz * d + rz * (side * 42.0)
                try_add_bldg(
                    px, pz, yaw_facing_dir(-rx * side, -rz * side), "kit_vn_belt2_neighborhood_block", s_tag, belt=2,
                    sc_xz=round(rng.uniform(0.96, 1.05), 2), sc_y=round(rng.uniform(0.94, 1.12), 2),
                    min_drivable=3.5, min_scenic=1.6, pad_obb=1.5,
                )
            d += 46.0

        # Streetlamps, utility poles + wires & shade trees along both sidewalks
        yaw_fwd = base_mod.yaw_from_tangent(tx, tz)
        yaw_rev = wrap_pi(yaw_fwd + math.pi)
        d = 40.0
        while d <= length - 14.0:
            y_rd = _interp_ext_y(ext, d) + 0.13
            for side, yw_l in ((1.0, yaw_fwd), (-1.0, yaw_rev)):
                px = ox + tx * d + rx * (side * 6.2)
                pz = oz + tz * d + rz * (side * 6.2)
                if edge_idx.min_clearance(px, pz)[0] >= 2.4:
                    add_prop_raw("prop_vn_lamp_single_curved", px, y_rd, pz, yw_l, s_tag)
            d += 44.0

        pole_pts: list[tuple[float, float, float]] = []
        d = 38.0
        while d <= length - 12.0:
            y_rd = _interp_ext_y(ext, d) + 0.13
            px = ox + tx * d + rx * 7.2
            pz = oz + tz * d + rz * 7.2
            if edge_idx.min_clearance(px, pz)[0] >= 2.4:
                add_prop_raw("prop_vn_utility_pole", px, y_rd, pz, yaw_fwd, s_tag)
                pole_pts.append((px, y_rd, pz))
            d += 48.0
        for i in range(len(pole_pts) - 1):
            x0, y0, z0 = pole_pts[i]
            x1, y1, z1 = pole_pts[i + 1]
            dist = math.hypot(x1 - x0, z1 - z0)
            if 15.0 <= dist <= 68.0:
                sector["overhead_wires"].append({
                    "mode": "pole_span", "bundle": True,
                    "p0": [r2(x0), r2(y0), r2(z0)], "p1": [r2(x1), r2(y1), r2(z1)],
                    "sag_m": r2(clamp(dist * 0.016, 0.35, 0.85)),
                })

        d = 52.0
        while d <= length - 18.0:
            y_rd = _interp_ext_y(ext, d) + 0.12
            for side in (-1.0, 1.0):
                px = ox + tx * d + rx * (side * 6.8)
                pz = oz + tz * d + rz * (side * 6.8)
                if edge_idx.min_clearance(px, pz)[0] >= 2.6:
                    ok_t = all(not base_mod.obb_overlap_sat((px, pz, 1.8, 1.8, 0.0), obb, pad=0.25) for obb in sat_obbs)
                    if ok_t:
                        sc = round(rng.uniform(0.92, 1.15), 2)
                        sector["foliage"].append({
                            "asset": "tree_vn_oil_shade", "asset_type": "tree_vn_oil_shade",
                            "pos": [r2(px), r2(y_rd), r2(pz)],
                            "yaw_rad": r4(wrap_pi(rng.uniform(-math.pi, math.pi))),
                            "yaw_deg": r2(rng.uniform(-180.0, 180.0)),
                            "scale": [sc, round(sc * 1.02, 2), sc], "s_m": r2(s_tag),
                        })
                        added_forest["tree_vn_oil_shade"] += 1
            d += 42.0

    dress_kcn_continuation(ext_meta["tn_kcn_ext"])
    dress_kcn_continuation(ext_meta["ds4_kcn_ext"])

    # 6. Dense NW Belt 2-3 KCN/Urban Backfill along lat = -82 m spine road & outer Belt 2-3 (s = 1,075..2,080 m!)
    nw_face_yaw = yaw_facing_dir(base_mod.ML_RIGHT_X, base_mod.ML_RIGHT_Z)
    se_face_yaw = yaw_facing_dir(-base_mod.ML_RIGHT_X, -base_mod.ML_RIGHT_Z)

    # Along NW side of lat = -82 m KCN spine road (lat = -97 m): alternating tile-parity shophouse rows & KCN warehouses
    for idx_s, s_sp in enumerate(range(1080, 2075, 42)):
        sf = float(s_sp)
        if abs(sf - 1385.0) < 28.0 or abs(sf - 1605.0) < 28.0:
            continue
        px, pz = cor.xz(sf, -97.0)
        if idx_s % 3 == 0:
            try_add_bldg(px, pz, nw_face_yaw, "kit_vn_kcn_warehouse_twin", sf, belt=2, min_drivable=3.2, min_scenic=1.4, pad_obb=1.5)
        else:
            try_add_bldg(px, pz, nw_face_yaw, row_asset_for_tile(px, pz), sf, belt=2, min_drivable=3.0, min_scenic=1.2, pad_obb=1.2)

    # Outer NW Belt 2-3 neighborhood blocks & urban skyline clusters (lat = -126..-158 m)
    for idx_b2, s_b2 in enumerate(range(1090, 2075, 52)):
        sf = float(s_b2)
        if abs(sf - 1385.0) < 34.0 or abs(sf - 1605.0) < 34.0:
            continue
        px1, pz1 = cor.xz(sf, -124.0)
        try_add_bldg(
            px1, pz1, nw_face_yaw if (idx_b2 % 2 == 0) else se_face_yaw,
            "kit_vn_belt2_neighborhood_block", sf, belt=2,
            sc_xz=round(rng.uniform(0.96, 1.06), 2), sc_y=round(rng.uniform(0.92, 1.15), 2),
            min_drivable=4.0, min_scenic=1.8, pad_obb=1.8,
        )
        if idx_b2 % 2 == 0:
            px2, pz2 = cor.xz(sf + 16.0, -158.0)
            try_add_bldg(
                px2, pz2, nw_face_yaw, "kit_vn_belt3_cluster_urban", sf, belt=3,
                sc_xz=round(rng.uniform(0.95, 1.12), 2), sc_y=round(rng.uniform(0.90, 1.18), 2),
                min_drivable=10.0, min_scenic=2.5, pad_obb=3.0,
            )

    # 7. Lush Unbroken SE Doi Den Hung Tropical Hillside Forest (s = 1,080..1,880 m, lat = +65..+195 m!)
    existing_tree_xy: list[tuple[float, float]] = [
        (float(f_it["pos"][0]), float(f_it["pos"][2]))
        for f_it in sector["foliage"]
        if 1040.0 <= float(f_it.get("s_m", 0.0)) <= 2120.0
    ]

    def try_add_forest(x: float, z: float, asset: str, s_m: float, min_sp: float, sc_lo: float, sc_hi: float) -> bool:
        if edge_idx.min_clearance(x, z)[0] < 5.0:
            return False
        if scenic_idx.min_clearance(x, z)[0] < 3.0:
            return False
        box_sz = 9.0 if asset == "forest_vn_hill_grove" else 4.5
        for obb in sat_obbs:
            if base_mod.obb_overlap_sat((x, z, box_sz, box_sz, 0.0), obb, pad=1.2):
                return False
        for ox_t, oz_t in existing_tree_xy:
            if math.hypot(x - ox_t, z - oz_t) < min_sp:
                return False
        yg = max(base_mod.WATER_Y_M + 0.35, ground.sample_ground_y(x, z) - 0.15)
        sc = round(rng.uniform(sc_lo, sc_hi), 2)
        sy = round(sc * rng.uniform(0.94, 1.16), 2)
        yw = wrap_pi(rng.uniform(-math.pi, math.pi))
        sector["foliage"].append({
            "asset": asset, "asset_type": asset,
            "pos": [r2(x), r2(yg), r2(z)],
            "yaw_rad": r4(yw), "yaw_deg": r2(math.degrees(yw)),
            "scale": [sc, sy, sc], "s_m": r2(s_m),
        })
        existing_tree_xy.append((x, z))
        added_forest[asset] = added_forest.get(asset, 0) + 1
        return True

    # Deep unbroken tropical canopy tiers climbing Doi Den Hung (+74..+195 m) + lining the curved park blvd!
    for s_f in range(1080, 1885, 32):
        sf = float(s_f)
        for lat_f, asset_f, sp_f, slo, shi in (
            (78.0, "tree_vn_banyan_dense", 11.5, 0.98, 1.26),
            (110.0, "forest_vn_hill_grove", 21.0, 1.00, 1.32),
            (148.0, "forest_vn_hill_grove", 22.0, 1.05, 1.35),
            (184.0, "forest_vn_hill_grove", 23.0, 1.08, 1.38),
        ):
            px, pz = cor.xz(sf + rng.uniform(-5.0, 5.0), lat_f + rng.uniform(-5.0, 6.0))
            try_add_forest(px, pz, asset_f, sf, sp_f, slo, shi)

    # Frame the curved Doi Den Hung park boulevard with stately banyan shade trees & streetlamps
    dh_pts = ext_meta["den_hung_blvd"]["pts_xyz"]
    for i in range(1, len(dh_pts) - 1, 2):
        ax, ay_p, az = dh_pts[i]
        bx, _, bz = dh_pts[i + 1]
        tx_d, tz_d = normalize2(bx - ax, bz - az)
        rx_d, rz_d = right_from_fwd(tx_d, tz_d)
        yw_d = base_mod.yaw_from_tangent(tx_d, tz_d)
        for side_d in (-1.0, 1.0):
            lx, lz = ax + rx_d * (side_d * 5.9), az + rz_d * (side_d * 5.9)
            if edge_idx.min_clearance(lx, lz)[0] >= 3.0:
                add_prop_raw("prop_vn_lamp_single_curved", lx, ay_p + 0.13, lz, yw_d if side_d > 0 else wrap_pi(yw_d + math.pi), 1220.0)
            tx_tr, tz_tr = ax + rx_d * (side_d * 11.5), az + rz_d * (side_d * 11.5)
            try_add_forest(tx_tr, tz_tr, "tree_vn_banyan_dense", 1220.0 + i * 10.0, 9.5, 0.96, 1.24)

    # 8. Lively Industrial & Sidewalk Micro-Props (co-located in 5 focal 100 m tiles for low DC, >= 1.85 m road clear!)
    def can_place_micro(px: float, pz: float, asset: str, yaw_rad: float, min_drv: float = 1.95, min_sep: float = 3.0) -> bool:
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
        for ox_m, oz_m, kr in km02_prop_xy:
            if math.hypot(px - ox_m, pz - oz_m) < max(min_sep, kr):
                return False
        return True

    def y_for_lot_or_road(px: float, pz: float, s_m: float) -> float:
        ly = query_lot_y(px, pz)
        return ly if ly is not None else (cor.sample_y(s_m) + 0.02)

    # 8a. Motorbike rows (10-12 clusters across Den Hung plaza, Gara Binh An, Nga Ba Duong TN, CHXD Binh An & Hiep Phu 2)
    moto_km02 = [
        (1156.0, 44.0, se_face_yaw),
        (1346.0, -24.8, nw_face_yaw), (1418.0, -24.8, nw_face_yaw),
        (1480.0, -24.8, nw_face_yaw), (1502.0, -56.2, nw_face_yaw),
        (1538.0, -56.2, nw_face_yaw), (1482.0, 25.0, se_face_yaw),
        (1510.0, 25.0, se_face_yaw), (1628.0, -24.8, nw_face_yaw),
        (1930.0, 44.5, se_face_yaw), (1988.0, 44.5, se_face_yaw),
        (2016.0, -24.8, nw_face_yaw),
    ]
    for sm, lm, ywm in moto_km02:
        if added_props.get("prop_vn_motorbike_row", 0) >= 12:
            break
        px, pz = cor.xz(sm, lm)
        if can_place_micro(px, pz, "prop_vn_motorbike_row", ywm, min_drv=1.95, min_sep=2.8):
            add_prop_raw("prop_vn_motorbike_row", px, y_for_lot_or_road(px, pz, sm), pz, ywm, sm)
            km02_prop_xy.append((px, pz, 2.8))

    # 8b. Sidewalk cafe sets (6-8 lively sets at Den Hung visitor wing, Nga Ba Duong TN, Gara Loop, CHXD & Hiep Phu 2)
    cafe_km02 = [
        (1162.0, 46.5, se_face_yaw),
        (1370.0, -26.2, nw_face_yaw), (1422.0, -26.2, nw_face_yaw),
        (1542.0, -58.5, nw_face_yaw), (1622.0, -26.2, nw_face_yaw),
        (1474.0, 26.5, se_face_yaw), (1516.0, 26.5, se_face_yaw),
        (1924.0, 45.5, se_face_yaw), (1992.0, 45.5, se_face_yaw),
    ]
    for sc, lc, ywc in cafe_km02:
        if added_props.get("prop_vn_sidewalk_cafe_set", 0) >= 8:
            break
        px, pz = cor.xz(sc, lc)
        if can_place_micro(px, pz, "prop_vn_sidewalk_cafe_set", ywc, min_drv=1.95, min_sep=3.2):
            add_prop_raw("prop_vn_sidewalk_cafe_set", px, y_for_lot_or_road(px, pz, sc), pz, ywc, sc)
            km02_prop_xy.append((px, pz, 3.2))

    # 8c. Parked sedans (10-12 sedans in Den Hung visitor wing, Gara Binh An service apron, CHXD Binh An & Hiep Phu 2!)
    sedan_km02 = [
        # Quang Truong Den Hung visitor parking wing (south_wing + center plaza)
        (1154.0, 56.0, se_face_yaw), (1160.0, 56.0, se_face_yaw),
        (1201.0, 32.0, se_face_yaw), (1206.5, 32.0, se_face_yaw),
        # Gara O To Binh An service bay apron (lat = -61.5 m)
        (1502.0, -61.5, nw_face_yaw), (1510.0, -61.5, nw_face_yaw), (1536.0, -61.5, nw_face_yaw),
        # CHXD Binh An forecourt
        (1472.0, 33.0, se_face_yaw), (1522.0, 33.0, se_face_yaw),
        # LIVE Tram Xang Dau Hiep Phu 2 rear parking bays (lat = +48 m)
        (1934.0, 48.0, se_face_yaw), (1940.0, 48.0, se_face_yaw), (1984.0, 48.0, se_face_yaw),
    ]
    for ss, ls, yws in sedan_km02:
        if added_props.get("prop_vn_parking_car_sedan", 0) >= 12:
            break
        px, pz = cor.xz(ss, ls)
        if can_place_micro(px, pz, "prop_vn_parking_car_sedan", yws, min_drv=2.2, min_sep=3.6):
            add_prop_raw("prop_vn_parking_car_sedan", px, y_for_lot_or_road(px, pz, ss), pz, yws, ss)
            pw, pd = all_footprints["prop_vn_parking_car_sedan"]
            sat_obbs.append((px, pz, pw, pd, wrap_pi(yws)))
            km02_prop_xy.append((px, pz, 3.8))

    # 8d. Utility cabinets (co-located strictly in Gara/CHXD/Hiep Phu focal tiles s >= 1450 for low DC at Km 01-02 seam!)
    cab_km02 = [
        (1460.0, -24.5, nw_face_yaw), (1650.0, -24.5, nw_face_yaw),
        (1898.0, -24.5, nw_face_yaw), (1532.0, 24.5, se_face_yaw),
        (1920.0, 43.0, se_face_yaw),
    ]
    for sc, lc, ywc in cab_km02:
        if added_props.get("prop_vn_utility_cabinet", 0) >= 5:
            break
        px, pz = cor.xz(sc, lc)
        if can_place_micro(px, pz, "prop_vn_utility_cabinet", ywc, min_drv=1.95, min_sep=2.8):
            add_prop_raw("prop_vn_utility_cabinet", px, y_for_lot_or_road(px, pz, sc), pz, ywc, sc)
            km02_prop_xy.append((px, pz, 2.8))

    # 8e. Parked flatbed trucks (co-located in Gara Binh An service apron, Tong Kho Dai An & truck showrooms!)
    truck_km02 = [
        (1476.0, -63.0, cor.yaw_ml),
        (1556.0, -63.0, wrap_pi(cor.yaw_ml + math.pi)),
        (1802.0, -42.0, cor.yaw_ml),
        (2024.0, 56.0, cor.yaw_ml),
    ]
    for st, lt, ywt in truck_km02:
        px, pz = cor.xz(st, lt)
        if can_place_micro(px, pz, "prop_vn_parked_flatbed_truck", ywt, min_drv=2.4, min_sep=4.5):
            add_prop_raw("prop_vn_parked_flatbed_truck", px, y_for_lot_or_road(px, pz, st), pz, ywt, st)
            pw, pd = all_footprints["prop_vn_parked_flatbed_truck"]
            sat_obbs.append((px, pz, pw, pd, wrap_pi(ywt)))
            km02_prop_xy.append((px, pz, 5.0))

    # 9. Update Km 02 2.5D Horizon Ribbons (NW KCN/Di An urban + SE Doi Den Hung forest)
    _update_km02_horizon_ribbons(cor, sector)

    return {
        "km02_paved_lots": len(km02_lots),
        "seated_existing_km02": seated_km02,
        "pruned_clipping_b2_bldgs": pruned_b,
        "pruned_clipping_foliage": pruned_f,
        "km02_scenic_roads": len(km02_scenic),
        "horizon_ribbons_total": len(sector["horizon_25d_ribbons"]),
        "added_buildings": added_bldgs,
        "added_props": added_props,
        "added_forest": added_forest,
    }
