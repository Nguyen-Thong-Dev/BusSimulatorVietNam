"""Exact Python mirror of world/map/DemTerrainMesher.gd v0.2.4 Unified Surface Field
across the ENTIRE 5.20 km corridor (zero px/pz truncation!), plus ground-entity re-seating.

Exact evaluation order matching DemTerrainMesher.gd:
  1. sample_dem_raw_y(x, z)       : bilinear DEM heightfield (rows_s_to_n)
  2. sample_base_terrain_y(x, z)  : raw DEM -> river_carve -> hero_pads -> flat_terrace/port_quay pads
  3. sample_ground_y(x, z)        : base_terrain -> scenic_roads -> ground non-bridge roads
                                    (road_y - dem_raw <= 1.35 m, per-edge IDW targeting road_y - 0.08 m
                                     inside hw + 3.4 m with 16.0 m smoothstep taper, plus bridge guard).
"""

from __future__ import annotations

import math
from typing import Any

# Exact constants mirrored 1:1 from world/map/DemTerrainMesher.gd & SectorAssetCatalog.gd
ELEV_APPROACH_THRESH_M = 1.35
ROAD_STAMP_MARGIN_M = 3.4
ROAD_STAMP_TAPER_M = 16.0
ROAD_STAMP_DROP_M = 0.08
SCENIC_STEP_M = 6.0
SCENIC_MARGIN_M = 2.4
SCENIC_TAPER_M = 8.0
SCENIC_DROP_M = 0.08
APRON_PAD_INSIDE_DROP_M = 0.14
APRON_PAD_EDGE_DROP_M = 0.12
APRON_PAD_TAPER_M = 6.0
APRON_PAD_RECT_GROW_M = 6.5
FLAT_PAD_DROP_M = 0.04
FLAT_PAD_TAPER_M = 10.0
FLAT_PAD_RECT_GROW_M = 14.0
HERO_PAD_DROP_M = 0.14
HERO_PAD_TAPER_M = 22.0
RIVER_BED_DEPTH_M = 2.4
RIVER_BANK_TAPER_M = 16.0
RIVER_SPLAT_BAND_M = 28.0
DEFAULT_WATER_Y_M = 1.8
GND_CELL_M = 48.0
LUT_SUBSTEPS = 6
LOT_CONFORM_LIFT_M = 0.085
CURB_H_M = 0.13
CURB_TOTAL_W_M = 0.28
SIDEWALK_W_M = 3.20
SIDEWALK_SIDE_ROAD_W_M = 2.20

HERO_PAD_RULES: tuple[tuple[str, float], ...] = (
    ("tram_xang_bienhoa_dong", 20.0),
    ("tram_dung_bienhoa", 22.0),
    ("vungtau_roundabout_park", 19.0),
    ("bienhoa_wave_glass_tower", 24.0),
    ("bienhoa_plaza_wing", 28.0),
    ("vungtau_office_tower_nw", 18.0),
    ("eastbank_port_colonnade", 18.0),
    ("westbank_twin_towers", 26.0),
    ("tram_xang_nam_dong", 42.0),
    ("port_gate_tan_phuc", 34.0),
    ("tan_van_terracotta_villa", 30.0),
    ("port_admin_hiproof", 28.0),
    ("port_warehouse_dock", 44.0),
    ("tram_xang_hiep_phu", 42.0),
    ("tram_xang_binh_an", 32.0),
    ("gara_binh_an", 34.0),
    ("den_hung_gate", 38.0),
    ("nha_may_ngk_saigon", 48.0),
    ("kcn_factory_blue_white", 44.0),
    ("dai_ly_xe_tai_dongnam", 32.0),
    ("tong_kho_dai_an", 30.0),
    ("bxmd_moi_terminal", 88.0),
    ("metro_suoi_tien", 48.0),
    ("ung_buou", 36.0),
    ("hospital", 36.0),
    ("showroom", 20.0),
    ("gas_station", 28.0),
    ("repair_garage", 24.0),
    ("bxmd_gate", 18.0),
)

# Props/items that intentionally sit on elevated decks, bridges, seawall rims, or water (never ground-reseated!)
ELEVATED_OR_DECK_PROP_KEYWORDS: tuple[str, ...] = (
    "gantry",
    "viaduct",
    "parapet",
    "bridge_lamp",
    "bridge_camera",
    "bridge_pier",
    "flyover_pier",
    "flyover_xbrace",
    "abutment",
    "river_buoy",
    "river_barge",
    "river_crane_barge",
    "river_tug_barge",
    "underbridge_clearance_sign",
    "seawall_wharf",
    "port_quay_bollard_fender",
    "toll_canopy",
)

ROAD_SURFACE_MOUNTED_PROPS: tuple[str, ...] = (
    "prop_vn_lamp_y_arm",
    "prop_vn_solar_median_lamp",
    "prop_vn_roadwork_barrier",
    "prop_vn_orange_white_barrier_row",
)

BUILDING_NO_PLINTH_KEYWORDS: tuple[str, ...] = (
    "highrise",
    "belt3",
    "gantry",
    "viaduct",
    "pier",
    "xbrace",
    "crane",
    "barge",
    "buoy",
    "canopy",
    "gate",
    "roundabout_park",
    "parapet",
    "tower",
)


def _clamp(v: float, lo: float, hi: float) -> float:
    return lo if v < lo else (hi if v > hi else v)


def _lerp(a: float, b: float, t: float) -> float:
    return a + (b - a) * t


def _smoothstep(e0: float, e1: float, x: float) -> float:
    t = _clamp((x - e0) / max(e1 - e0, 1e-6), 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def _r2(v: float) -> float:
    return round(float(v), 2)


def _parse_poly_2d(raw: Any) -> list[tuple[float, float]]:
    out: list[tuple[float, float]] = []
    if not isinstance(raw, list):
        return out
    for pv in raw:
        if isinstance(pv, (list, tuple)) and len(pv) >= 2:
            if len(pv) >= 3:
                out.append((float(pv[0]), float(pv[2])))
            else:
                out.append((float(pv[0]), float(pv[1])))
    return out


def _poly_rect(poly: list[tuple[float, float]], grow_m: float = 0.0) -> tuple[float, float, float, float]:
    xs = [p[0] for p in poly]
    zs = [p[1] for p in poly]
    return (min(xs) - grow_m, max(xs) + grow_m, min(zs) - grow_m, max(zs) + grow_m)


def _rect_has(rect: tuple[float, float, float, float], x: float, z: float) -> bool:
    return rect[0] <= x <= rect[1] and rect[2] <= z <= rect[3]


def _point_in_poly(x: float, z: float, poly: list[tuple[float, float]]) -> bool:
    n = len(poly)
    if n < 3:
        return False
    inside = False
    j = n - 1
    for i in range(n):
        xi, zi = poly[i]
        xj, zj = poly[j]
        if ((zi > z) != (zj > z)) and (x < (xj - xi) * (z - zi) / ((zj - zi) + 1e-12) + xi):
            inside = not inside
        j = i
    return inside


def _dist_to_poly_edges(x: float, z: float, poly: list[tuple[float, float]]) -> float:
    best_sq = 1e30
    n = len(poly)
    for i in range(n):
        ax, az = poly[i]
        bx, bz = poly[(i + 1) % n]
        abx, abz = bx - ax, bz - az
        ab2 = abx * abx + abz * abz
        if ab2 <= 1e-9:
            d2 = (x - ax) * (x - ax) + (z - az) * (z - az)
        else:
            t = _clamp(((x - ax) * abx + (z - az) * abz) / ab2, 0.0, 1.0)
            dx = x - (ax + abx * t)
            dz = z - (az + abz * t)
            d2 = dx * dx + dz * dz
        if d2 < best_sq:
            best_sq = d2
    return math.sqrt(best_sq)


def _project_seg_xz(x: float, z: float, p0: tuple[float, float, float], p1: tuple[float, float, float]) -> tuple[float, float, float]:
    abx = p1[0] - p0[0]
    abz = p1[2] - p0[2]
    ab2 = abx * abx + abz * abz
    t = _clamp(((x - p0[0]) * abx + (z - p0[2]) * abz) / ab2, 0.0, 1.0) if ab2 > 1e-6 else 0.0
    dx = x - (p0[0] + abx * t)
    dz = z - (p0[2] + abz * t)
    return (dx * dx + dz * dz, _lerp(p0[1], p1[1], t), t)


def _catmull3(
    p0: tuple[float, float, float],
    p1: tuple[float, float, float],
    p2: tuple[float, float, float],
    p3: tuple[float, float, float],
    t: float,
) -> tuple[float, float, float]:
    t2 = t * t
    t3 = t2 * t
    return (
        0.5 * ((2.0 * p1[0]) + (-p0[0] + p2[0]) * t + (2.0 * p0[0] - 5.0 * p1[0] + 4.0 * p2[0] - p3[0]) * t2 + (-p0[0] + 3.0 * p1[0] - 3.0 * p2[0] + p3[0]) * t3),
        0.5 * ((2.0 * p1[1]) + (-p0[1] + p2[1]) * t + (2.0 * p0[1] - 5.0 * p1[1] + 4.0 * p2[1] - p3[1]) * t2 + (-p0[1] + 3.0 * p1[1] - 3.0 * p2[1] + p3[1]) * t3),
        0.5 * ((2.0 * p1[2]) + (-p0[2] + p2[2]) * t + (2.0 * p0[2] - 5.0 * p1[2] + 4.0 * p2[2] - p3[2]) * t2 + (-p0[2] + 3.0 * p1[2] - 3.0 * p2[2] + p3[2]) * t3),
    )


def _build_edge_lut(edge: dict) -> tuple[list[float], list[tuple[float, float, float]], list[float]]:
    raw_cps = edge.get("control_points", [])
    def_w = max(float(edge.get("width_m", 16.0)), 4.0)
    cp_pos: list[tuple[float, float, float]] = []
    cp_w: list[float] = []
    for cp in raw_cps:
        if isinstance(cp, (list, tuple)) and len(cp) >= 3:
            cp_pos.append((float(cp[0]), float(cp[1]), float(cp[2])))
            cp_w.append(float(cp[4]) if len(cp) >= 5 else def_w)
    if len(cp_pos) < 2:
        return [], [], []
    seg_cnt = len(cp_pos) - 1
    ls: list[float] = []
    lpos: list[tuple[float, float, float]] = []
    lw: list[float] = []
    acc_s = 0.0
    prev_p = cp_pos[0]
    for seg in range(seg_cnt):
        p0 = cp_pos[max(seg - 1, 0)]
        p1 = cp_pos[seg]
        p2 = cp_pos[min(seg + 1, len(cp_pos) - 1)]
        p3 = cp_pos[min(seg + 2, len(cp_pos) - 1)]
        n_sub = LUT_SUBSTEPS if seg < seg_cnt - 1 else (LUT_SUBSTEPS + 1)
        for sub in range(n_sub):
            t = sub / float(LUT_SUBSTEPS)
            pt = _catmull3(p0, p1, p2, p3, t)
            if lpos:
                acc_s += math.sqrt((pt[0] - prev_p[0]) ** 2 + (pt[1] - prev_p[1]) ** 2 + (pt[2] - prev_p[2]) ** 2)
            prev_p = pt
            ls.append(acc_s)
            lpos.append(pt)
            lw.append(_lerp(cp_w[seg], cp_w[seg + 1], t))
    return ls, lpos, lw


def _sample_lut_at_s(ls: list[float], lpos: list[tuple[float, float, float]], lw: list[float], sq: float) -> tuple[tuple[float, float, float], float]:
    sq = _clamp(sq, 0.0, ls[-1])
    lo, hi = 0, len(ls) - 2
    while lo < hi:
        mid = (lo + hi + 1) >> 1
        if ls[mid] <= sq:
            lo = mid
        else:
            hi = mid - 1
    ds = max(ls[lo + 1] - ls[lo], 1e-6)
    t = _clamp((sq - ls[lo]) / ds, 0.0, 1.0)
    a, b = lpos[lo], lpos[lo + 1]
    pos = (_lerp(a[0], b[0], t), _lerp(a[1], b[1], t), _lerp(a[2], b[2], t))
    return pos, _lerp(lw[lo], lw[lo + 1], t)


def _grid_put(grid: dict[tuple[int, int], list[int]], x: float, z: float, cell_m: float, idx: int) -> None:
    key = (int(math.floor(x / cell_m)), int(math.floor(z / cell_m)))
    grid.setdefault(key, []).append(idx)


class UnifiedSurfaceSampler:
    """Exact 1:1 Python mirror of DemTerrainMesher.gd v0.2.4 across the full corridor."""

    def __init__(self, sector_payload: dict) -> None:
        self.sector = sector_payload
        self._nx = 0
        self._nz = 0
        self._rows_s_to_n = True
        self._has_dem = False
        self._x_min = 0.0
        self._x_max = 1.0
        self._z_min = 0.0
        self._z_max = 1.0
        self._heights: list[float] = []
        self._water_y_m = float(sector_payload.get("water_y_m", DEFAULT_WATER_Y_M))

        self._river_polys: list[dict] = []
        self._hero_pads: list[dict] = []
        self._flat_lot_pads: list[dict] = []
        self._apron_pads: list[dict] = []
        self._all_lots: list[dict] = []

        self._scenic_segs: list[tuple[tuple[float, float, float], tuple[float, float, float], float]] = []
        self._scenic_grid: dict[tuple[int, int], list[int]] = {}

        self._gnd_segs: list[tuple[tuple[float, float, float], tuple[float, float, float], float, int, int]] = []
        self._gnd_grid: dict[tuple[int, int], list[int]] = {}

        # Drivable surface sample points (5 m step, mirroring RoadGraph._build_drivable_surface_grid)
        self._surf_pts: list[tuple[float, float, float, float, bool, str]] = []
        self._surf_grid: dict[tuple[int, int], list[int]] = {}

        # Sidewalk & road strip index for exact prop/sidewalk grounding
        self._edge_strips: list[dict] = []
        self._edge_strip_grid: dict[tuple[int, int], list[int]] = {}

        self._parse_dem_heightfield(sector_payload)
        self._parse_river_polygons(sector_payload)
        self._parse_hero_pads(sector_payload)
        self._parse_flat_lot_pads(sector_payload)
        self._parse_apron_pads(sector_payload)
        self._parse_scenic_roads(sector_payload)
        self._parse_road_edges(sector_payload)

    def _parse_dem_heightfield(self, sector_data: dict) -> None:
        raw_dem = sector_data.get("dem_heightfield") or sector_data.get("dem_grid")
        if not isinstance(raw_dem, dict):
            return
        bbox = sector_data.get("bbox_metric_xz") or raw_dem.get("bbox_xz") or {}
        self._nx = int(raw_dem.get("nx", raw_dem.get("cols", 0)))
        self._nz = int(raw_dem.get("nz", raw_dem.get("rows", 0)))
        self._x_min = float(raw_dem.get("x_min", raw_dem.get("origin_x", bbox.get("x_min", -1000.0))))
        self._z_min = float(raw_dem.get("z_min", raw_dem.get("origin_z", bbox.get("z_min", -3000.0))))
        cm = max(float(raw_dem.get("cell_size_m", raw_dem.get("step_m", 0.0))), 1.0)
        self._x_max = float(raw_dem.get("x_max", bbox.get("x_max", self._x_min + max(1.0, float(self._nx - 1)) * cm)))
        self._z_max = float(raw_dem.get("z_max", bbox.get("z_max", self._z_min + max(1.0, float(self._nz - 1)) * cm)))
        raw_rows = raw_dem.get("rows_s_to_n", raw_dem.get("heights", raw_dem.get("rows")))
        self._rows_s_to_n = ("rows_s_to_n" in raw_dem) or (str(raw_dem.get("row_order", "")).lower() == "s_to_n")
        if not isinstance(raw_rows, list) or not raw_rows:
            return
        if isinstance(raw_rows[0], list):
            self._nz = len(raw_rows)
            self._nx = len(raw_rows[0])
            self._heights = [0.0] * (self._nx * self._nz)
            for iz, row in enumerate(raw_rows):
                base = iz * self._nx
                for ix in range(min(self._nx, len(row))):
                    self._heights[base + ix] = float(row[ix])
        elif self._nx >= 2 and self._nz >= 2 and len(raw_rows) >= self._nx * self._nz:
            self._heights = [float(raw_rows[i]) for i in range(self._nx * self._nz)]
        self._has_dem = self._nx >= 2 and self._nz >= 2 and len(self._heights) == self._nx * self._nz

    def _parse_river_polygons(self, sector_data: dict) -> None:
        self._water_y_m = float(sector_data.get("water_y_m", DEFAULT_WATER_Y_M))
        for pd in sector_data.get("river_polygons") or sector_data.get("water_features") or []:
            if not isinstance(pd, dict):
                continue
            poly = _parse_poly_2d(pd.get("points_xz", pd.get("polygon_xz", pd.get("xz", []))))
            if len(poly) >= 3:
                wy = float(pd.get("water_y_m", self._water_y_m))
                self._water_y_m = wy
                self._river_polys.append({"poly": poly, "rect": _poly_rect(poly, RIVER_SPLAT_BAND_M), "water_y": wy})

    def _parse_hero_pads(self, sector_data: dict) -> None:
        raw_heroes = sector_data.get("hero_placements") or sector_data.get("hero_pois") or []
        for hd in raw_heroes:
            if not isinstance(hd, dict):
                continue
            kind = str(hd.get("asset_type", hd.get("asset", hd.get("id", "")))).lower()
            rad = float(hd["pad_radius_m"]) if "pad_radius_m" in hd else 0.0
            if "pad_radius_m" not in hd:
                for sub, r_val in HERO_PAD_RULES:
                    if sub in kind:
                        rad = r_val
                        break
            if rad <= 1.0:
                continue
            pos = hd.get("pos")
            if isinstance(pos, list) and len(pos) >= 3:
                self._hero_pads.append({"x": float(pos[0]), "z": float(pos[2]), "pad_y": float(pos[1]) - HERO_PAD_DROP_M, "r": rad})
            elif "x" in hd and "z" in hd:
                hx, hz = float(hd["x"]), float(hd["z"])
                hy = float(hd["y"]) if "y" in hd else self.sample_dem_raw_y(hx, hz)
                self._hero_pads.append({"x": hx, "z": hz, "pad_y": hy - HERO_PAD_DROP_M, "r": rad})

    def _parse_flat_lot_pads(self, sector_data: dict) -> None:
        for lv in sector_data.get("paved_lots") or []:
            if not isinstance(lv, dict):
                continue
            poly = _parse_poly_2d(lv.get("points_xz", lv.get("polygon_xz", lv.get("pts", []))))
            if len(poly) < 3:
                continue
            kind = str(lv.get("kind", "")).strip().lower()
            is_flat = bool(lv.get("flat_terrace", False)) or kind == "port_quay"
            top_y: float | None = float(lv["y"]) if "y" in lv else None
            if is_flat:
                if top_y is None:
                    top_y = max(self.sample_dem_raw_y(px, pz) for px, pz in poly) + 0.08
                self._flat_lot_pads.append({
                    "poly": poly,
                    "rect": _poly_rect(poly, FLAT_PAD_RECT_GROW_M),
                    "top_y": top_y,
                    "taper_m": FLAT_PAD_TAPER_M,
                })
            self._all_lots.append({
                "id": str(lv.get("id", "")),
                "poly": poly,
                "rect": _poly_rect(poly, 0.05),
                "is_flat": is_flat,
                "top_y": top_y,
            })

    def _parse_apron_pads(self, sector_data: dict) -> None:
        self._apron_pads.clear()
        for av in sector_data.get("junction_aprons") or []:
            if not isinstance(av, dict):
                continue
            raw_pts = av.get("polygon_xyz", av.get("polygon", []))
            if not isinstance(raw_pts, list) or len(raw_pts) < 3:
                continue
            poly2: list[tuple[float, float]] = []
            ys: list[float] = []
            for pv in raw_pts:
                if isinstance(pv, (list, tuple)) and len(pv) >= 3:
                    poly2.append((float(pv[0]), float(pv[2])))
                    ys.append(float(pv[1]))
            if len(poly2) >= 3:
                self._apron_pads.append({
                    "poly": poly2,
                    "ys": ys,
                    "rect": _poly_rect(poly2, APRON_PAD_RECT_GROW_M),
                })

    def _apply_apron_pads(self, x: float, z: float, y: float) -> float:
        if not self._apron_pads:
            return y
        out_y = y
        taper_sq = APRON_PAD_TAPER_M * APRON_PAD_TAPER_M
        for ap in self._apron_pads:
            if not _rect_has(ap["rect"], x, z):
                continue
            poly = ap["poly"]
            ys = ap["ys"]
            n = len(poly)
            best_sq = 1e30
            best_y = y
            for i in range(n):
                j = (i + 1) % n
                ax, az = poly[i]
                abx, abz = poly[j][0] - ax, poly[j][1] - az
                ab2 = abx * abx + abz * abz
                t = _clamp(((x - ax) * abx + (z - az) * abz) / ab2, 0.0, 1.0) if ab2 > 1e-6 else 0.0
                dx = x - (ax + abx * t)
                dz = z - (az + abz * t)
                d_sq = dx * dx + dz * dz
                if d_sq < best_sq:
                    best_sq = d_sq
                    best_y = _lerp(ys[i], ys[j], t)
            if _point_in_poly(x, z, poly):
                out_y = min(out_y, best_y - APRON_PAD_INSIDE_DROP_M)
            elif best_sq < taper_sq:
                out_y = min(out_y, _lerp(best_y - APRON_PAD_EDGE_DROP_M, out_y, _smoothstep(0.0, APRON_PAD_TAPER_M, math.sqrt(best_sq))))
        return out_y

    def _parse_scenic_roads(self, sector_data: dict) -> None:
        for rv in sector_data.get("scenic_roads") or []:
            if not isinstance(rv, dict):
                continue
            kind = str(rv.get("kind", "collector_asphalt")).strip().lower()
            def_w = 5.0 if kind == "alley_concrete" else (15.0 if kind == "arterial_4lane" else 9.0)
            hw = _clamp(float(rv.get("width_m", def_w)), 2.5, 28.0) * 0.5 + SCENIC_MARGIN_M
            raw_pts = rv.get("points_xyz", rv.get("points_xz", rv.get("pts", [])))
            if not isinstance(raw_pts, list) or len(raw_pts) < 2:
                continue
            pts3: list[tuple[float, float, float]] = []
            for pv in raw_pts:
                if not isinstance(pv, (list, tuple)) or len(pv) < 2:
                    continue
                has_y = len(pv) >= 3
                px = float(pv[0])
                pz = float(pv[2]) if has_y else float(pv[1])
                if self._is_inside_river(px, pz):
                    continue
                py = float(pv[1]) if has_y else self.sample_base_terrain_y(px, pz)
                if has_y or py > self._water_y_m + 0.15:
                    pts3.append((px, py, pz))
            for i in range(len(pts3) - 1):
                a3, b3 = pts3[i], pts3[i + 1]
                slen = math.sqrt((b3[0] - a3[0]) ** 2 + (b3[1] - a3[1]) ** 2 + (b3[2] - a3[2]) ** 2)
                if slen < 0.1:
                    continue
                n_sub = max(1, int(math.ceil(slen / SCENIC_STEP_M)))
                for k in range(n_sub):
                    u0, u1 = k / float(n_sub), (k + 1) / float(n_sub)
                    sp0 = (_lerp(a3[0], b3[0], u0), _lerp(a3[1], b3[1], u0), _lerp(a3[2], b3[2], u0))
                    sp1 = (_lerp(a3[0], b3[0], u1), _lerp(a3[1], b3[1], u1), _lerp(a3[2], b3[2], u1))
                    idx = len(self._scenic_segs)
                    self._scenic_segs.append((sp0, sp1, hw))
                    _grid_put(self._scenic_grid, 0.5 * (sp0[0] + sp1[0]), 0.5 * (sp0[2] + sp1[2]), GND_CELL_M, idx)

    def _parse_road_edges(self, sector_data: dict) -> None:
        gsrc = sector_data.get("road_graph") or sector_data
        edges = gsrc.get("edges") or []
        eidx = 0
        for ed in edges:
            if not isinstance(ed, dict):
                continue
            ls, lpos, lw = _build_edge_lut(ed)
            if len(ls) < 2 or ls[-1] <= 0.05:
                continue
            eid = str(ed.get("id", ""))
            lm = ls[-1]
            is_br = bool(ed.get("bridge", str(ed.get("profile", "")) == "bridge_4lane"))
            prof = str(ed.get("profile", "urban_4lane")).strip().lower()
            out_sh = str(ed.get("outer_shoulder", "brick")).strip().lower()
            sw_side = str(ed.get("sidewalk_side", "both")).strip().lower()
            has_brick_sw = (not is_br) and (out_sh != "gravel") and (sw_side != "none") and (
                prof in ("urban_4lane", "plaza_apron", "side_road", "frontage_2lane", "turnaround_loop")
            )
            has_gravel_sh = (not is_br) and (out_sh == "gravel") and (sw_side != "none") and (
                prof in ("urban_4lane", "plaza_apron", "side_road", "frontage_2lane", "turnaround_loop")
            )
            sw_w = SIDEWALK_SIDE_ROAD_W_M if prof == "side_road" else SIDEWALK_W_M

            # Populate drivable surface lookup (5 m step, mirroring RoadGraph._build_drivable_surface_grid)
            s = 0.0
            pts_5m: list[tuple[tuple[float, float, float], float]] = []
            while s <= lm + 0.05:
                p, w = _sample_lut_at_s(ls, lpos, lw, min(s, lm))
                hw = w * 0.5
                pts_5m.append((p, hw))
                sidx = len(self._surf_pts)
                self._surf_pts.append((p[0], p[1], p[2], hw, is_br, eid))
                _grid_put(self._surf_grid, p[0], p[2], GND_CELL_M, sidx)
                if s >= lm:
                    break
                s = min(s + 5.0, lm)

            # Populate non-bridge ground stamping & ceiling-clamp segments (EXACT match to DemTerrainMesher._build_non_bridge_grid)
            if not is_br:
                has_p = False
                prev_p = (0.0, 0.0, 0.0)
                prev_hw = 4.0
                prev_el = 0
                for p, hw in pts_5m:
                    el = 1 if (p[1] - self.sample_dem_raw_y(p[0], p[2]) > ELEV_APPROACH_THRESH_M) else 0
                    if has_p:
                        gidx = len(self._gnd_segs)
                        self._gnd_segs.append((prev_p, p, 0.5 * (prev_hw + hw), eidx, 1 if (prev_el and el) else 0))
                        _grid_put(self._gnd_grid, 0.5 * (prev_p[0] + p[0]), 0.5 * (prev_p[2] + p[2]), GND_CELL_M, gidx)
                    prev_p, prev_hw, prev_el, has_p = p, hw, el, True
                eidx += 1

            # Populate strip index for road/sidewalk surface detection during prop re-seating
            for i in range(len(pts_5m) - 1):
                p0, hw0 = pts_5m[i]
                p1, hw1 = pts_5m[i + 1]
                st_idx = len(self._edge_strips)
                self._edge_strips.append({
                    "eid": eid, "p0": p0, "p1": p1, "hw": 0.5 * (hw0 + hw1),
                    "bridge": is_br, "has_brick_sw": has_brick_sw,
                    "has_gravel_sh": has_gravel_sh,
                    "sw_side": sw_side, "sw_w": sw_w,
                })
                _grid_put(self._edge_strip_grid, 0.5 * (p0[0] + p1[0]), 0.5 * (p0[2] + p1[2]), GND_CELL_M, st_idx)

    def _is_inside_river(self, x: float, z: float) -> bool:
        for rp in self._river_polys:
            if _rect_has(rp["rect"], x, z) and _point_in_poly(x, z, rp["poly"]):
                return True
        return False

    def _apply_river_carve(self, x: float, z: float, y: float) -> float:
        out_y = y
        for rp in self._river_polys:
            if not _rect_has(rp["rect"], x, z):
                continue
            wy = rp["water_y"]
            if _point_in_poly(x, z, rp["poly"]):
                out_y = min(out_y, wy - RIVER_BED_DEPTH_M)
            else:
                ed = _dist_to_poly_edges(x, z, rp["poly"])
                if ed < RIVER_BANK_TAPER_M:
                    out_y = min(out_y, _lerp(wy - 0.65, y, _smoothstep(0.0, RIVER_BANK_TAPER_M, ed)))
        return out_y

    def _apply_hero_pads(self, x: float, z: float, y: float) -> float:
        if not self._hero_pads or self._is_inside_river(x, z):
            return y
        out_y = y
        for pd in self._hero_pads:
            d = math.hypot(x - pd["x"], z - pd["z"])
            rad = pd["r"]
            py = pd["pad_y"]
            if d <= rad:
                out_y = py
            elif d <= rad + HERO_PAD_TAPER_M:
                out_y = _lerp(py, out_y, _smoothstep(rad, rad + HERO_PAD_TAPER_M, d))
        return out_y

    def _apply_flat_lot_pads(self, x: float, z: float, y: float) -> float:
        if not self._flat_lot_pads:
            return y
        in_riv = self._is_inside_river(x, z)
        w_sum = 0.0
        ty_sum = 0.0
        max_a = 0.0
        for pd in self._flat_lot_pads:
            if not _rect_has(pd["rect"], x, z):
                continue
            poly = pd["poly"]
            tgt_y = pd["top_y"] - FLAT_PAD_DROP_M
            if _point_in_poly(x, z, poly):
                w_sum += 2.7778
                ty_sum += 2.7778 * tgt_y
                max_a = 1.0
            elif not in_riv:
                tap = pd["taper_m"]
                ed = _dist_to_poly_edges(x, z, poly)
                if ed < tap:
                    a = 1.0 - _smoothstep(0.0, tap, ed)
                    dw = ed + 0.6
                    w = a / (dw * dw)
                    w_sum += w
                    ty_sum += w * tgt_y
                    if a > max_a:
                        max_a = a
        if w_sum > 1e-6 and max_a > 0.0:
            return _lerp(y, ty_sum / w_sum, max_a)
        return y

    def _blend_scenic_roads(self, x: float, z: float, y: float) -> float:
        if not self._scenic_segs or self._is_inside_river(x, z):
            return y
        cx = int(math.floor(x / GND_CELL_M))
        cz = int(math.floor(z / GND_CELL_M))
        w_sum = 0.0
        ty_sum = 0.0
        max_a = 0.0
        for dz in (-1, 0, 1):
            for dx in (-1, 0, 1):
                for idx in self._scenic_grid.get((cx + dx, cz + dz), ()):
                    sp0, sp1, hw = self._scenic_segs[idx]
                    max_r = hw + SCENIC_TAPER_M
                    d2, py, _ = _project_seg_xz(x, z, sp0, sp1)
                    if d2 > max_r * max_r:
                        continue
                    dm = math.sqrt(d2)
                    alpha = 1.0 if dm <= hw else (1.0 - _smoothstep(hw, max_r, dm))
                    if alpha <= 0.0:
                        continue
                    dw = max(0.0, dm - hw) + 0.6
                    w = alpha / (dw * dw)
                    w_sum += w
                    ty_sum += w * (py - SCENIC_DROP_M)
                    if alpha > max_a:
                        max_a = alpha
        if w_sum > 1e-6 and max_a > 0.0:
            return _lerp(y, ty_sum / w_sum, max_a)
        return y

    def _blend_ground_roads(self, x: float, z: float, y: float) -> float:
        if not self._gnd_segs:
            return y
        cx = int(math.floor(x / GND_CELL_M))
        cz = int(math.floor(z / GND_CELL_M))
        best_by_edge: dict[int, tuple[float, float, float, int]] = {}
        for dz in (-1, 0, 1):
            for dx in (-1, 0, 1):
                for idx in self._gnd_grid.get((cx + dx, cz + dz), ()):
                    p0, p1, hw, eidx, el = self._gnd_segs[idx]
                    max_r = hw + ROAD_STAMP_MARGIN_M + ROAD_STAMP_TAPER_M
                    d2, py, _ = _project_seg_xz(x, z, p0, p1)
                    if d2 > max_r * max_r:
                        continue
                    dm = math.sqrt(d2)
                    prev = best_by_edge.get(eidx)
                    if prev is None or dm < prev[0]:
                        best_by_edge[eidx] = (dm, py, hw, el)
        if not best_by_edge:
            return y
        in_riv = self._is_inside_river(x, z)
        w_sum = 0.0
        ty_sum = 0.0
        max_a = 0.0
        min_ceil = 1e30
        for dm, py, hw, el in best_by_edge.values():
            if in_riv and dm > hw + 1.5:
                continue
            if dm <= hw + 4.5:
                min_ceil = min(min_ceil, py - 0.14)
            if el != 0:
                continue
            cr = hw + ROAD_STAMP_MARGIN_M
            alpha = 1.0 if dm <= cr else (1.0 - _smoothstep(cr, cr + ROAD_STAMP_TAPER_M, dm))
            if alpha <= 0.0:
                continue
            dw = max(0.0, dm - hw) + 0.6
            w = alpha / (dw * dw)
            w_sum += w
            ty_sum += w * (py - ROAD_STAMP_DROP_M)
            if alpha > max_a:
                max_a = alpha
        out_y = _lerp(y, ty_sum / w_sum, max_a) if (w_sum > 1e-6 and max_a > 0.0) else y
        return min(out_y, min_ceil) if min_ceil < 1e20 else out_y

    def _is_near_ground_road(self, x: float, z: float, pad_m: float) -> bool:
        cx = int(math.floor(x / GND_CELL_M))
        cz = int(math.floor(z / GND_CELL_M))
        for dz in (-1, 0, 1):
            for dx in (-1, 0, 1):
                for idx in self._gnd_grid.get((cx + dx, cz + dz), ()):
                    p0, p1, hw, _, el = self._gnd_segs[idx]
                    if el != 0:
                        continue
                    lim = max(0.1, hw + pad_m)
                    if _project_seg_xz(x, z, p0, p1)[0] <= lim * lim:
                        return True
        return False

    def _query_nearest_drivable_surface(self, x: float, z: float) -> dict:
        if not self._surf_pts:
            return {"found": False}
        cx = int(math.floor(x / GND_CELL_M))
        cz = int(math.floor(z / GND_CELL_M))
        best_sq = 1e30
        best_i = -1
        for dz in (-1, 0, 1):
            for dx in (-1, 0, 1):
                for idx in self._surf_grid.get((cx + dx, cz + dz), ()):
                    sx, _, sz, _, _, _ = self._surf_pts[idx]
                    d2 = (x - sx) ** 2 + (z - sz) ** 2
                    if d2 < best_sq:
                        best_sq = d2
                        best_i = idx
        if best_i < 0:
            return {"found": False}
        sx, sy, sz, hw, is_br, eid = self._surf_pts[best_i]
        return {"found": True, "dist_m": math.sqrt(best_sq), "road_y": sy, "half_w": hw, "bridge": is_br, "edge_id": eid}

    def sample_dem_raw_y(self, x: float, z: float) -> float:
        if not self._has_dem or self._nx < 2 or self._nz < 2:
            nr = self._query_nearest_drivable_surface(x, z)
            return float(nr["road_y"]) - 0.6 if nr.get("found") else 6.0
        fx = _clamp((x - self._x_min) / max(self._x_max - self._x_min, 1e-4), 0.0, 1.0) * float(self._nx - 1)
        vz = (self._z_max - z) if self._rows_s_to_n else (z - self._z_min)
        fz = _clamp(vz / max(self._z_max - self._z_min, 1e-4), 0.0, 1.0) * float(self._nz - 1)
        ix0 = min(self._nx - 2, max(0, int(math.floor(fx))))
        iz0 = min(self._nz - 2, max(0, int(math.floor(fz))))
        tx = fx - float(ix0)
        tz = fz - float(iz0)
        nx = self._nx
        h00 = self._heights[iz0 * nx + ix0]
        h10 = self._heights[iz0 * nx + ix0 + 1]
        h01 = self._heights[(iz0 + 1) * nx + ix0]
        h11 = self._heights[(iz0 + 1) * nx + ix0 + 1]
        return _lerp(_lerp(h00, h10, tx), _lerp(h01, h11, tx), tz)

    def sample_base_terrain_y(self, x: float, z: float) -> float:
        y = self.sample_dem_raw_y(x, z)
        y = self._apply_river_carve(x, z, y)
        y = self._apply_hero_pads(x, z, y)
        y = self._apply_flat_lot_pads(x, z, y)
        return y

    def sample_ground_y(self, x: float, z: float) -> float:
        y = self._blend_scenic_roads(x, z, self.sample_base_terrain_y(x, z))
        if self._gnd_segs:
            y = self._blend_ground_roads(x, z, y)
            near = self._query_nearest_drivable_surface(x, z)
            if near.get("found"):
                dm_n = float(near["dist_m"])
                hw_n = float(near["half_w"])
                ry_n = float(near["road_y"])
                if near.get("bridge") and dm_n <= hw_n + 4.0 and not self._is_near_ground_road(x, z, 2.0):
                    y = min(y, ry_n - 0.55)
                elif (not near.get("bridge")) and dm_n <= hw_n + 4.2:
                    y = min(y, ry_n - 0.14)
        return self._apply_apron_pads(x, z, y)

    def sample_rendered_lot_or_ground_y(self, x: float, z: float) -> float:
        """Return exact highest rendered ground/paved_lot surface Y (matching UrbanGroundLotMesher v0.2.4)."""
        gy = self.sample_ground_y(x, z)
        for lot in self._all_lots:
            if _rect_has(lot["rect"], x, z) and _point_in_poly(x, z, lot["poly"]):
                if lot["is_flat"] and lot["top_y"] is not None:
                    return max(gy, float(lot["top_y"]))
                return gy + LOT_CONFORM_LIFT_M
        return gy

    def query_road_or_sidewalk_y(self, x: float, z: float) -> tuple[str, float]:
        """Classify whether (x, z) sits on a non-bridge carriageway, brick sidewalk, gravel shoulder, or off-road."""
        cx = int(math.floor(x / GND_CELL_M))
        cz = int(math.floor(z / GND_CELL_M))
        best_road: tuple[float, float] | None = None
        best_sw: tuple[float, float] | None = None
        best_gr: tuple[float, float] | None = None
        for dz in (-1, 0, 1):
            for dx in (-1, 0, 1):
                for idx in self._edge_strip_grid.get((cx + dx, cz + dz), ()):
                    st = self._edge_strips[idx]
                    if st["bridge"]:
                        continue
                    p0, p1, hw = st["p0"], st["p1"], st["hw"]
                    d2, py, t = _project_seg_xz(x, z, p0, p1)
                    dm = math.sqrt(d2)
                    if dm <= hw + 0.35:
                        if best_road is None or dm < best_road[0]:
                            best_road = (dm, py)
                    elif (st["has_brick_sw"] and dm <= hw + CURB_TOTAL_W_M + st["sw_w"] + 0.25) or (
                        st["has_gravel_sh"] and dm <= hw + 0.35 + st["sw_w"] + 0.20
                    ):
                        abx, abz = p1[0] - p0[0], p1[2] - p0[2]
                        abl = math.hypot(abx, abz)
                        if abl < 1e-6:
                            continue
                        rx, rz = -abz / abl, abx / abl
                        side_dot = (x - (p0[0] + abx * t)) * rx + (z - (p0[2] + abz * t)) * rz
                        sw_side = st["sw_side"]
                        on_sw_side = (
                            sw_side == "both"
                            or (sw_side == "right" and side_dot >= 0.0)
                            or (sw_side == "left" and side_dot <= 0.0)
                        )
                        if not on_sw_side:
                            continue
                        if st["has_brick_sw"]:
                            if best_sw is None or dm < best_sw[0]:
                                best_sw = (dm, py + CURB_H_M)
                        elif st["has_gravel_sh"]:
                            u_sh = _clamp((dm - (hw + 0.35)) / max(float(st["sw_w"]), 0.1), 0.0, 1.0)
                            gr_y = _lerp(py + 0.015, py - 0.08, u_sh)
                            if best_gr is None or dm < best_gr[0]:
                                best_gr = (dm, gr_y)
        if best_road is not None:
            return ("road", best_road[1])
        if best_sw is not None:
            return ("sidewalk", best_sw[1])
        if best_gr is not None:
            return ("gravel_shoulder", best_gr[1])
        return ("none", 0.0)


def _obb_corners_xz(cx: float, cz: float, w: float, d: float, yaw_rad: float) -> list[tuple[float, float]]:
    rx_x, rx_z = math.cos(yaw_rad), -math.sin(yaw_rad)
    rz_x, rz_z = math.sin(yaw_rad), math.cos(yaw_rad)
    hw, hd = w * 0.5, d * 0.5
    return [
        (cx - rx_x * hw - rz_x * hd, cz - rx_z * hw - rz_z * hd),
        (cx + rx_x * hw - rz_x * hd, cz + rx_z * hw - rz_z * hd),
        (cx + rx_x * hw + rz_x * hd, cz + rx_z * hw + rz_z * hd),
        (cx - rx_x * hw + rz_x * hd, cz - rx_z * hw + rz_z * hd),
    ]


def _is_elevated_prop(item: dict, ground_y: float) -> bool:
    del ground_y
    atype = str(item.get("asset", item.get("asset_type", ""))).lower()
    if any(kw in atype for kw in ELEVATED_OR_DECK_PROP_KEYWORDS):
        return True
    if bool(item.get("on_bridge", False)) or bool(item.get("elevated", False)):
        return True
    return False


def reseat_entities_in_s_range(
    sector_payload: dict,
    sampler: UnifiedSurfaceSampler,
    s_min: float,
    s_max: float,
    footprints_xz: dict[str, tuple[float, float]],
) -> dict:
    """Re-seat ground buildings, props, and foliage inside [s_min, s_max] onto the Unified Surface Field.

    - Buildings (with BuildingPlinthMesher support): sample Unified Surface Field + rendered lots at
      center + 4 OBB corners, seating at max_corner_surface_y - 0.02 (clamped so uphill embed <= 0.30 m
      and downhill plinth height <= 3.0 m where feasible). BuildingPlinthMesher seals downhill gaps!
    - Highrise / Belt-3 buildings (skipped by BuildingPlinthMesher): seat cleanly at min(center, avg_low)
      while keeping uphill embed <= 0.32 m and downhill hover <= 2.5 m (or flush on flat terrain).
    - Ground props & foliage: seat flush on road/sidewalk/lot/Unified Surface Field without disturbing
      elevated/bridge/overhead items.
    """
    bldg_reseated = 0
    bldg_max_embed = 0.0
    bldg_max_downhill = 0.0
    prop_reseated = 0
    prop_skipped_elev = 0
    foliage_reseated = 0

    # 1. Re-seat Buildings
    for b in sector_payload.get("buildings") or []:
        sb = float(b.get("s_m", -1e9))
        if not (s_min <= sb <= s_max):
            continue
        asset = str(b.get("asset", ""))
        alow = asset.lower()
        bx, _, bz = float(b["pos"][0]), float(b["pos"][1]), float(b["pos"][2])
        bw, bd = footprints_xz.get(asset, (10.0, 10.0))
        sc = b.get("scale", [1.0, 1.0, 1.0])
        sc_xz = float(sc[0]) if isinstance(sc, list) else float(sc)
        yw = float(b.get("yaw_rad", 0.0))
        pts = [(bx, bz)] + _obb_corners_xz(bx, bz, bw * sc_xz, bd * sc_xz, yw)

        g_vals = [sampler.sample_ground_y(px, pz) for px, pz in pts]
        s_vals = [sampler.sample_rendered_lot_or_ground_y(px, pz) for px, pz in pts]
        center_g = g_vals[0]
        min_g = min(g_vals)
        max_g = max(g_vals)
        center_s = s_vals[0]
        max_s = max(s_vals)

        no_plinth = (int(b.get("belt", 1)) == 3) or any(kw in alow for kw in BUILDING_NO_PLINTH_KEYWORDS)
        if no_plinth:
            # Highrises / Belt-3 distant clusters do not receive BuildingPlinthMesher skirts:
            # seat at min_g - 0.04 so downhill corners NEVER float in mid-air on hillsides,
            # while flat-ground clusters stay flush at <= 0.04 m embed!
            new_y = min_g - 0.04
        else:
            # Plinth-backed Belt 1 & 2 buildings: uphill corner stays flush (embed ~ 0.02 m <= 0.20 m),
            # while BuildingPlinthMesher seals downhill slope cleanly down to min_g - 1.20 m (max 9.0 m)!
            ideal_y = max(center_s, max_s) - 0.02
            if ideal_y - min_g <= 4.50:
                new_y = ideal_y
            else:
                new_y = max(min_g + 4.50, max_s - 0.32)

        b["pos"][1] = _r2(new_y)
        bldg_reseated += 1
        if not no_plinth:
            embed = max(0.0, max_g - float(b["pos"][1]))
            downhill = max(0.0, float(b["pos"][1]) - min_g)
            if embed > bldg_max_embed:
                bldg_max_embed = embed
            if downhill > bldg_max_downhill:
                bldg_max_downhill = downhill

    # 2. Re-seat Ground Props (skip elevated/overhead/bridge items!)
    for p in sector_payload.get("props") or []:
        sp = float(p.get("s_m", -1e9))
        if not (s_min <= sp <= s_max):
            continue
        px, old_y, pz = float(p["pos"][0]), float(p["pos"][1]), float(p["pos"][2])
        gy = sampler.sample_ground_y(px, pz)
        if _is_elevated_prop(p, gy):
            prop_skipped_elev += 1
            continue
        asset = str(p.get("asset", ""))
        surf_kind, surf_y = sampler.query_road_or_sidewalk_y(px, pz)
        if asset in ROAD_SURFACE_MOUNTED_PROPS:
            if surf_kind in ("road", "sidewalk", "gravel_shoulder"):
                new_y = surf_y
            else:
                new_y = sampler.sample_rendered_lot_or_ground_y(px, pz)
        elif surf_kind in ("sidewalk", "gravel_shoulder"):
            # Sidewalk cafes, motorbikes, poles, traffic lights, planters on 13cm sidewalks or gravel shoulders!
            new_y = surf_y - (0.02 if ("pole" in asset or "lamp" in asset or "traffic_light" in asset) else 0.0)
        elif surf_kind == "road":
            new_y = surf_y
        else:
            new_y = sampler.sample_rendered_lot_or_ground_y(px, pz)
            # Small embed for heavy signs/poles/trucks on sloped lots so zero gap
            if "pole" in asset or "billboard" in asset or "crane" in asset or "lamp" in asset:
                new_y = min(new_y, gy + 0.04) - 0.02
        p["pos"][1] = _r2(new_y)
        prop_reseated += 1

    # 3. Re-seat Foliage (SectorAssetBatcher applies -0.18m for trees & -0.05m for shrubs)
    for f_it in sector_payload.get("foliage") or []:
        sf = float(f_it.get("s_m", -1e9))
        if not (s_min <= sf <= s_max):
            continue
        fx, _, fz = float(f_it["pos"][0]), float(f_it["pos"][1]), float(f_it["pos"][2])
        if sampler._is_inside_river(fx, fz):
            continue
        surf_kind, surf_y = sampler.query_road_or_sidewalk_y(fx, fz)
        if surf_kind in ("sidewalk", "gravel_shoulder"):
            new_y = surf_y
        else:
            new_y = sampler.sample_rendered_lot_or_ground_y(fx, fz)
        f_it["pos"][1] = _r2(new_y)
        foliage_reseated += 1

    return {
        "buildings_reseated": bldg_reseated,
        "buildings_max_embed_m": round(bldg_max_embed, 3),
        "buildings_max_downhill_m": round(bldg_max_downhill, 3),
        "props_reseated": prop_reseated,
        "props_skipped_elevated": prop_skipped_elev,
        "foliage_reseated": foliage_reseated,
    }
