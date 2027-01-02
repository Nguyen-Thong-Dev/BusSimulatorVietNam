#!/usr/bin/env python3
"""v0.2.10 (ADR-0008 Rev 6.2) 8.00 km Belt 2-3 Depth & Natural Horizon Overhaul.

Idempotently upgrades both shipped rt01_saigon_dalat sectors:
  - data/routes/rt01_saigon_dalat/sectors/seg_01_tphcm_bxmd.json (5.20 km)
  - data/routes/rt01_saigon_dalat/sectors/seg_02_bienhoa_daugay.json (2.80 km)

Strict invariants preserved 100% BIT-FOR-BIT:
  road_graph, connector_in, connector_out, junction_aprons, bridge_spans, river_polygons,
  paved_lots, hero_placements/hero_pois, interact_zones, survey_evidence, road_details,
  verge_clutter, city_blocks ([]), treeline_curtains ([]), scenic_roads, fences,
  overhead_wires, guardrail_spans, retaining_walls, median_breaks, crosswalks,
  and all pre-existing Belt 1 buildings, foliage, props, and QCVN traffic lights.

Idempotency contract:
  - All added items carry `"rev62_tag": "v0210_belt23"` (and landuse IDs start with
    `"rev62_"`), stripped cleanly before re-applying.
  - Horizon ribbons are pushed outward ONLY when current mainline clearance < target.
  - Soft outer DEM berms (|lat| >= 118 m, 0 road/seam/river/building pokes) are gated
    by `dem_heightfield["rev62_dem_berm_applied"]`.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import random
import struct
import sys
from typing import Any, Callable, Sequence

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
REPO_ROOT = os.path.abspath(os.path.join(SCRIPT_DIR, "..", ".."))
if SCRIPT_DIR not in sys.path:
    sys.path.insert(0, SCRIPT_DIR)

from corridor_kit import (  # noqa: E402
    BELT23_FOOTPRINTS,
    FOLIAGE_PALETTES,
    CorridorFrame,
    RoadClearanceIndex,
    audit_text_neutrality_and_emoji,
    build_open_lot_horizon_breakers,
    clamp,
    fill_belt23_sightlines,
    make_natural_horizon_berm_fn,
    obb_corners_xz,
    obb_overlap_sat,
    point_in_polygon_xz,
    r2,
    smoothstep,
    validate_sector_payload,
    wrap_pi,
)

REV62_TAG = "v0210_belt23"
SEG01_PATH = os.path.join(REPO_ROOT, "data", "routes", "rt01_saigon_dalat", "sectors", "seg_01_tphcm_bxmd.json")
SEG02_PATH = os.path.join(REPO_ROOT, "data", "routes", "rt01_saigon_dalat", "sectors", "seg_02_bienhoa_daugay.json")
CATALOG_PATH = os.path.join(REPO_ROOT, "data", "world_catalogs", "rt01_world_vn.json")

FROZEN_KEYS: tuple[str, ...] = (
    "road_graph", "connector_in", "connector_out", "junction_aprons", "bridge_spans",
    "river_polygons", "paved_lots", "hero_placements", "hero_pois", "interact_zones",
    "survey_evidence", "road_details", "verge_clutter", "city_blocks", "treeline_curtains",
    "scenic_roads", "fences", "overhead_wires", "guardrail_spans", "retaining_walls",
    "median_breaks", "crosswalks",
)

BELT23_BLDG_PREFIXES = ("kit_vn_belt2_", "kit_vn_belt3_", "kit_toe3_belt2_", "kit_toe3_belt3_")
BELT23_BLDG_EXACT = frozenset({"kit_vn_corrugated_lot_fence", "kit_vn_aggregate_yard_fence"})
BELT23_GROVE_EXACT = frozenset({
    "forest_vn_hill_grove", "forest_vn_bamboo_grove", "kit_vn_riverbank_treeline_grove",
})


def _sha_obj(obj: Any) -> str:
    return hashlib.sha256(json.dumps(obj, sort_keys=True, ensure_ascii=False).encode("utf-8")).hexdigest()


def _atomic_write_json(path: str, payload: dict[str, Any]) -> None:
    tmp = f"{path}.tmp.{os.getpid()}"
    try:
        with open(tmp, "w", encoding="utf-8", newline="\n") as f:
            f.write(json.dumps(payload, ensure_ascii=False, indent=2) + "\n")
            f.flush()
        os.replace(tmp, path)
    finally:
        if os.path.exists(tmp):
            os.remove(tmp)


def _load_glb_footprints() -> dict[str, tuple[float, float]]:
    """Read exact (W_x, D_z) bounding footprints directly from binary GLB accessors."""
    out: dict[str, tuple[float, float]] = dict(BELT23_FOOTPRINTS)
    if not os.path.isfile(CATALOG_PATH):
        return out
    cat = json.load(open(CATALOG_PATH, "r", encoding="utf-8")).get("asset_catalog") or {}
    for asset_id, res_path in cat.items():
        rel = str(res_path).replace("res://", "")
        absp = os.path.join(REPO_ROOT, *rel.split("/"))
        if not os.path.isfile(absp):
            continue
        try:
            with open(absp, "rb") as f:
                hdr = f.read(20)
                if len(hdr) < 20 or hdr[:4] != b"glTF":
                    continue
                jlen = struct.unpack("<I", hdr[12:16])[0]
                g = json.loads(f.read(jlen).decode("utf-8"))
            xs, zs = [], []
            for acc in g.get("accessors", ()):
                if acc.get("type") == "VEC3" and "min" in acc and "max" in acc:
                    mn, mx = acc["min"], acc["max"]
                    if max(abs(float(v)) for v in (*mn, *mx)) > 1.05:
                        xs.extend((float(mn[0]), float(mx[0])))
                        zs.extend((float(mn[2]), float(mx[2])))
            if xs and zs:
                w_m = max(1.6, round(max(xs) - min(xs), 2))
                d_m = max(1.6, round(max(zs) - min(zs), 2))
                out[asset_id] = (w_m, d_m)
        except Exception:
            continue
    # Ensure thin 16m corrugated fence keeps generous 2.0 m lateral clearance OBB
    out["kit_vn_corrugated_lot_fence"] = (16.4, 2.0)
    return out


def _pt_seg_nearest(px: float, pz: float, ax: float, az: float, bx: float, bz: float) -> tuple[float, float, float]:
    abx, abz = bx - ax, bz - az
    l2 = abx * abx + abz * abz
    t = clamp(((px - ax) * abx + (pz - az) * abz) / l2, 0.0, 1.0) if l2 > 1e-9 else 0.0
    cx, cz = ax + abx * t, az + abz * t
    return math.hypot(px - cx, pz - cz), cx, cz


def _dist_to_poly(px: float, pz: float, poly: Sequence[tuple[float, float]]) -> float:
    if point_in_polygon_xz(px, pz, poly):
        return 0.0
    n = len(poly)
    best = 1e9
    for i in range(n):
        a, b = poly[i], poly[(i + 1) % n]
        d, _, _ = _pt_seg_nearest(px, pz, a[0], a[1], b[0], b[1])
        if d < best:
            best = d
    return best


def _extract_polys(items: Sequence[dict[str, Any]]) -> list[list[tuple[float, float]]]:
    polys: list[list[tuple[float, float]]] = []
    for it in items or ():
        raw = it.get("points_xz") or it.get("polygon_xz") or it.get("xz") or ()
        pts = [(float(p[0]), float(p[-1])) for p in raw if isinstance(p, (list, tuple)) and len(p) >= 2]
        if len(pts) >= 3:
            polys.append(pts)
    return polys


def _poly_bboxes(polys: Sequence[Sequence[tuple[float, float]]]) -> list[tuple[float, float, float, float, Sequence[tuple[float, float]]]]:
    out = []
    for p in polys:
        xs = [pt[0] for pt in p]
        zs = [pt[1] for pt in p]
        out.append((min(xs), max(xs), min(zs), max(zs), p))
    return out


def _make_dem_sampler(dem_hf: dict[str, Any]) -> Callable[[float, float], float]:
    rows = dem_hf["rows_s_to_n"]
    nx, nz = int(dem_hf["nx"]), int(dem_hf["nz"])
    x_min, x_max = float(dem_hf["x_min"]), float(dem_hf["x_max"])
    z_min, z_max = float(dem_hf["z_min"]), float(dem_hf["z_max"])
    dx = max(x_max - x_min, 1e-6)
    dz = max(z_max - z_min, 1e-6)

    def _sample(x: float, z: float) -> float:
        fx = clamp((x - x_min) / dx, 0.0, 1.0) * (nx - 1)
        fz = clamp((z_max - z) / dz, 0.0, 1.0) * (nz - 1)
        ix0, iz0 = int(math.floor(fx)), int(math.floor(fz))
        ix1, iz1 = min(ix0 + 1, nx - 1), min(iz0 + 1, nz - 1)
        tx, tz = fx - ix0, fz - iz0
        r0, r1 = rows[iz0], rows[iz1]
        return (
            (float(r0[ix0]) * (1.0 - tx) + float(r0[ix1]) * tx) * (1.0 - tz)
            + (float(r1[ix0]) * (1.0 - tx) + float(r1[ix1]) * tx) * tz
        )

    return _sample


def _strip_prior_rev62(sector: dict[str, Any]) -> None:
    for key in ("buildings", "foliage", "props"):
        sector[key] = [
            it for it in (sector.get(key) or [])
            if not (isinstance(it, dict) and it.get("rev62_tag") == REV62_TAG)
        ]
    sector["landuse_zones"] = [
        lu for lu in (sector.get("landuse_zones") or [])
        if not (
            isinstance(lu, dict)
            and (lu.get("rev62_tag") == REV62_TAG or str(lu.get("id", "")).startswith("rev62_"))
        )
    ]


def _mainline_segments(sector: dict[str, Any]) -> list[tuple[float, float, float, float]]:
    segs: list[tuple[float, float, float, float]] = []
    for e in (sector.get("road_graph") or {}).get("edges") or []:
        if e.get("is_mainline") is not True:
            continue
        pts = [(float(c[0]), float(c[2])) for c in (e.get("control_points") or []) if len(c) >= 3]
        for i in range(len(pts) - 1):
            segs.append((pts[i][0], pts[i][1], pts[i + 1][0], pts[i + 1][1]))
    return segs


def _push_and_haze_ribbons(sector: dict[str, Any], cor: CorridorFrame, is_seg01: bool) -> dict[str, Any]:
    """Push all horizon_25d_ribbons to >= 440 m mainline clearance and haze_factor 0.58-0.65 (idempotent)."""
    main_segs = _mainline_segments(sector)
    ribbons = sector.get("horizon_25d_ribbons") or []
    min_all_clr = 1e9
    max_all_clr = 0.0

    def _nearest_ml(px: float, pz: float) -> tuple[float, float, float]:
        best_d, best_cx, best_cz = 1e9, px, pz
        for ax, az, bx, bz in main_segs:
            d, cx, cz = _pt_seg_nearest(px, pz, ax, az, bx, bz)
            if d < best_d:
                best_d, best_cx, best_cz = d, cx, cz
        return best_d, best_cx, best_cz

    for rv in ribbons:
        if not isinstance(rv, dict):
            continue
        rid = str(rv.get("id") or "")
        band = str(rv.get("band") or "urban").strip().lower()
        is_cap = ("_cap" in rid) or rid.endswith("_north") or rid.endswith("_south")
        is_forest = band in ("river_forest", "forest", "rural")

        rv["haze_factor"] = 0.64 if is_cap else (0.58 if is_forest else 0.60)
        rv["height_m"] = 90.0 if is_cap else (82.0 if is_forest else 86.0)
        rv["y_base"] = -18.0 if is_seg01 else -12.0

        pts = [[float(p[0]), float(p[1])] for p in (rv.get("points_xz") or []) if len(p) >= 2]
        if len(pts) < 2:
            continue

        target_d = 480.0 if is_cap else 460.0
        cur_min = min(_nearest_ml(p[0], p[1])[0] for p in pts)
        if cur_min < 445.0:
            # Cap ribbons shift cleanly along outward corridor axis first to keep curve smooth
            if is_cap:
                if "_north" in rid:
                    dx_u, dz_u = cor.end_tan[0], cor.end_tan[2]
                else:
                    f0 = cor.samples[0]
                    dx_u, dz_u = -f0[4], -f0[5]
                shift = max(0.0, target_d - cur_min) + 6.0
                pts = [[p[0] + dx_u * shift, p[1] + dz_u * shift] for p in pts]
            # Iterative outward relaxation so every point sits cleanly >= target_d from ALL mainline segs
            for _ in range(8):
                moved = False
                for p in pts:
                    d, cx, cz = _nearest_ml(p[0], p[1])
                    if d < target_d:
                        vx, vz = p[0] - cx, p[1] - cz
                        vl = math.hypot(vx, vz) or 1.0
                        push = (target_d + 2.0) - d
                        p[0] += (vx / vl) * push
                        p[1] += (vz / vl) * push
                        moved = True
                if not moved:
                    break
            # Light interior smoothing (2 passes) then strict clearance lock
            for _ in range(2):
                sm = [pts[0]] + [
                    [0.2 * pts[i - 1][0] + 0.6 * pts[i][0] + 0.2 * pts[i + 1][0],
                     0.2 * pts[i - 1][1] + 0.6 * pts[i][1] + 0.2 * pts[i + 1][1]]
                    for i in range(1, len(pts) - 1)
                ] + [pts[-1]]
                pts = sm
            for _ in range(4):
                for p in pts:
                    d, cx, cz = _nearest_ml(p[0], p[1])
                    if d < target_d:
                        vx, vz = p[0] - cx, p[1] - cz
                        vl = math.hypot(vx, vz) or 1.0
                        push = (target_d + 1.5) - d
                        p[0] += (vx / vl) * push
                        p[1] += (vz / vl) * push
            rv["points_xz"] = [[r2(p[0]), r2(p[1])] for p in pts]

        dists = [_nearest_ml(p[0], p[1])[0] for p in rv["points_xz"]]
        min_all_clr = min(min_all_clr, min(dists))
        max_all_clr = max(max_all_clr, max(dists))
        if min(dists) < 440.0:
            raise AssertionError(f"Ribbon '{rid}' clearance {min(dists):.2f} m < 440.0 m after push.")

    return {"ribbon_count": len(ribbons), "min_clearance_m": r2(min_all_clr), "max_clearance_m": r2(max_all_clr)}


class _FastSpatialMinDist:
    """Coarse XZ grid accelerator for fast exact DEM berm road & building distance checks."""

    def __init__(self, cell_m: float = 80.0) -> None:
        self._cell = float(cell_m)
        self._seg_grid: dict[tuple[int, int], list[tuple[float, float, float, float, float]]] = {}
        self._pt_grid: dict[tuple[int, int], list[tuple[float, float, float]]] = {}

    def add_seg(self, x0: float, z0: float, x1: float, z1: float, hw: float) -> None:
        c = self._cell
        ix0, ix1 = int(math.floor(min(x0, x1) / c)), int(math.floor(max(x0, x1) / c))
        iz0, iz1 = int(math.floor(min(z0, z1) / c)), int(math.floor(max(z0, z1) / c))
        seg = (x0, z0, x1, z1, hw)
        for ix in range(ix0, ix1 + 1):
            for iz in range(iz0, iz1 + 1):
                self._seg_grid.setdefault((ix, iz), []).append(seg)

    def add_pt(self, x: float, z: float, radius: float = 0.0) -> None:
        key = (int(math.floor(x / self._cell)), int(math.floor(z / self._cell)))
        self._pt_grid.setdefault(key, []).append((x, z, float(radius)))

    def min_seg_dist(self, x: float, z: float, cap_m: float = 260.0) -> float:
        c = self._cell
        cx, cz = int(math.floor(x / c)), int(math.floor(z / c))
        rad = int(math.ceil(cap_m / c))
        best = cap_m + 10.0
        for ix in range(cx - rad, cx + rad + 1):
            for iz in range(cz - rad, cz + rad + 1):
                for x0, z0, x1, z1, hw in self._seg_grid.get((ix, iz), ()):
                    d, _, _ = _pt_seg_nearest(x, z, x0, z0, x1, z1)
                    eff = d - hw
                    if eff < best:
                        best = eff
        return best

    def min_pt_dist(self, x: float, z: float, cap_m: float = 70.0) -> float:
        c = self._cell
        cx, cz = int(math.floor(x / c)), int(math.floor(z / c))
        rad = int(math.ceil(cap_m / c))
        best = cap_m + 10.0
        for ix in range(cx - rad, cx + rad + 1):
            for iz in range(cz - rad, cz + rad + 1):
                for px, pz, pr in self._pt_grid.get((ix, iz), ()):
                    d = math.hypot(x - px, z - pz) - pr
                    if d < best:
                        best = d
        return best


def _apply_soft_outer_dem_berm(
    sector: dict[str, Any], cor: CorridorFrame, road_idx: RoadClearanceIndex,
    river_bboxes: Sequence[tuple[float, float, float, float, Sequence[tuple[float, float]]]],
    lot_bboxes: Sequence[tuple[float, float, float, float, Sequence[tuple[float, float]]]],
    seed: int,
) -> dict[str, Any]:
    """Lift outer DEM cells strictly outside |lat| >= 118 m, rivers (+90 m), seams (+90 m) & buildings."""
    dem_hf = sector.get("dem_heightfield")
    if not isinstance(dem_hf, dict) or not dem_hf.get("rows_s_to_n"):
        return {"applied": False, "lifted_cells": 0, "max_dh_m": 0.0}
    if dem_hf.get("rev62_dem_berm_applied") is True:
        return {
            "applied": False, "already_applied": True,
            "elev_min_m": dem_hf.get("elev_min_m"), "elev_max_m": dem_hf.get("elev_max_m"),
        }

    # Build fast spatial grid of ALL road segments + existing buildings/heroes
    grid = _FastSpatialMinDist(cell_m=80.0)
    for _, x0, z0, x1, z1, hw in road_idx.segs:
        grid.add_seg(x0, z0, x1, z1, hw)
    for k in ("buildings", "hero_placements"):
        for it in sector.get(k) or []:
            pos = it.get("pos") if isinstance(it, dict) else None
            if isinstance(pos, (list, tuple)) and len(pos) >= 3:
                grid.add_pt(float(pos[0]), float(pos[2]), radius=12.0)

    berm_fn = make_natural_horizon_berm_fn(start_lat_m=118.0, peak_lat_m=220.0, min_h=4.0, max_h=10.5, seed=seed)
    rows = dem_hf["rows_s_to_n"]
    nx, nz = int(dem_hf["nx"]), int(dem_hf["nz"])
    x_min, x_max = float(dem_hf["x_min"]), float(dem_hf["x_max"])
    z_min, z_max = float(dem_hf["z_min"]), float(dem_hf["z_max"])
    s_start, s_end = float(sector.get("s_start_m", cor.s_start)), float(sector.get("s_end_m", cor.s_max))
    has_in = isinstance(sector.get("connector_in"), dict)
    has_out = isinstance(sector.get("connector_out"), dict)

    lifted = 0
    max_dh = 0.0
    h_min, h_max = 1e9, -1e9
    for iz in range(nz):
        z = z_max - (z_max - z_min) * (iz / float(nz - 1))
        row = rows[iz]
        for ix in range(nx):
            x = x_min + (x_max - x_min) * (ix / float(nx - 1))
            val = float(row[ix])
            d_road = grid.min_seg_dist(x, z, cap_m=240.0)
            if d_road >= 118.0:
                s_m, lat_m = cor.to_slat(x, z)
                seam_w = 1.0
                if has_in:
                    seam_w *= smoothstep(90.0, 155.0, s_m - s_start)
                if has_out:
                    seam_w *= smoothstep(90.0, 155.0, s_end - s_m)
                if seam_w > 1e-4:
                    riv_w = 1.0
                    for rxmin, rxmax, rzmin, rzmax, rpoly in river_bboxes:
                        if rxmin - 150.0 <= x <= rxmax + 150.0 and rzmin - 150.0 <= z <= rzmax + 150.0:
                            riv_w = min(riv_w, smoothstep(90.0, 145.0, _dist_to_poly(x, z, rpoly)))
                            if riv_w <= 1e-4:
                                break
                    if riv_w > 1e-4:
                        in_lot = any(
                            lxmin - 12.0 <= x <= lxmax + 12.0
                            and lzmin - 12.0 <= z <= lzmax + 12.0
                            and _dist_to_poly(x, z, lpoly) < 12.0
                            for lxmin, lxmax, lzmin, lzmax, lpoly in lot_bboxes
                        )
                        if not in_lot:
                            d_bldg = grid.min_pt_dist(x, z, cap_m=56.0)
                            bldg_w = smoothstep(16.0, 40.0, d_bldg)
                            if bldg_w > 1e-4:
                                dh = berm_fn(s_m, math.copysign(d_road, lat_m)) * seam_w * riv_w * bldg_w
                                if dh > 0.01:
                                    val = r2(val + dh)
                                    row[ix] = val
                                    lifted += 1
                                    if dh > max_dh:
                                        max_dh = dh
            if val < h_min:
                h_min = val
            if val > h_max:
                h_max = val

    dem_hf["elev_min_m"] = r2(h_min)
    dem_hf["elev_max_m"] = r2(h_max)
    dem_hf["rev62_dem_berm_applied"] = True
    return {
        "applied": True, "lifted_cells": lifted, "max_dh_m": r2(max_dh),
        "elev_min_m": dem_hf["elev_min_m"], "elev_max_m": dem_hf["elev_max_m"],
    }


def _collect_existing_obbs(sector: dict[str, Any], glb_fps: dict[str, tuple[float, float]]) -> list[list[tuple[float, float]]]:
    obbs: list[list[tuple[float, float]]] = []
    for k in ("buildings", "hero_placements"):
        for it in sector.get(k) or []:
            if not isinstance(it, dict):
                continue
            pos = it.get("pos")
            if not (isinstance(pos, (list, tuple)) and len(pos) >= 3):
                continue
            at = str(it.get("asset_type") or it.get("asset") or "")
            bw, bd = glb_fps.get(at, (14.0, 12.0))
            sc = it.get("scale")
            sx = float(sc[0]) if isinstance(sc, (list, tuple)) and len(sc) >= 1 else 1.0
            sz = float(sc[2]) if isinstance(sc, (list, tuple)) and len(sc) >= 3 else sx
            yw = float(it.get("yaw_rad", 0.0))
            obbs.append(obb_corners_xz(float(pos[0]), float(pos[2]), bw * sx, bd * sz, yw))
    return obbs


def _obb_clear_polys(cx: float, cz: float, pts: Sequence[tuple[float, float]], bboxes: Sequence[Any], margin_m: float = 2.0) -> bool:
    for px, pz in ((cx, cz), *pts):
        for xmin, xmax, zmin, zmax, poly in bboxes:
            if xmin - margin_m <= px <= xmax + margin_m and zmin - margin_m <= pz <= zmax + margin_m:
                if _dist_to_poly(px, pz, poly) < margin_m:
                    return False
    return True


def _tag_items(items: Sequence[dict[str, Any]]) -> list[dict[str, Any]]:
    for it in items:
        it["rev62_tag"] = REV62_TAG
    return list(items)


def _place_compound_corrugated_fences(
    cor: CorridorFrame, road_idx: RoadClearanceIndex, placed_obbs: list[list[tuple[float, float]]],
    lot_bboxes: Sequence[Any], river_bboxes: Sequence[Any], dem_bbox: tuple[float, float, float, float],
    dem_y_fn: Callable[[float, float], float], glb_fps: dict[str, tuple[float, float]], rng: random.Random,
    s_spans: Sequence[tuple[float, float, int, float, float]], spacing_m: float = 110.0, max_bays: int = 30,
    keepout_fn: Callable[[float, float], bool] | None = None,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Place cohesive 2-3 bay connected corrugated tin compound runs + backing shrubs/bamboo on outer lots."""
    fences_out: list[dict[str, Any]] = []
    backing_fol: list[dict[str, Any]] = []
    xmin, xmax, zmin, zmax = dem_bbox
    bay_step = 15.85
    for s_lo, s_hi, side, lat_lo, lat_hi in s_spans:
        s_cur = float(s_lo) + 18.0
        while s_cur <= float(s_hi) - 36.0 and len(fences_out) + 2 <= max_bays:
            placed_run = False
            n_bays = rng.choice((2, 3))
            if len(fences_out) + n_bays > max_bays:
                n_bays = 2
            for _ in range(5):
                lat_run = float(side) * rng.uniform(lat_lo, lat_hi)
                s_mid = clamp(s_cur + rng.uniform(-8.0, 8.0) + 0.5 * (n_bays - 1) * bay_step, s_lo + 16.0, s_hi - 16.0)
                yaw_base = round(wrap_pi(cor.yaw_at(s_mid) - float(side) * (math.pi * 0.5) + rng.uniform(-0.03, 0.03)), 4)
                base_tint = [rng.uniform(0.90, 1.03) for _ in range(3)]
                cand_items: list[dict[str, Any]] = []
                cand_obbs: list[list[tuple[float, float]]] = []
                ok_all = True
                for b_idx in range(n_bays):
                    s_bay = s_mid + (b_idx - 0.5 * (n_bays - 1)) * bay_step
                    if keepout_fn is not None and keepout_fn(s_bay, lat_run):
                        ok_all = False
                        break
                    wx, wz = cor.xz(s_bay, lat_run)
                    if not (xmin + 14.0 <= wx <= xmax - 14.0 and zmin + 14.0 <= wz <= zmax - 14.0):
                        ok_all = False
                        break
                    if not road_idx.obb_clear(wx, wz, 16.2, 2.2, yaw_base, min_gap_m=3.6):
                        ok_all = False
                        break
                    if not road_idx.obb_sidewalk_clear(wx, wz, 16.2, 2.2, yaw_base, min_gap_m=1.8):
                        ok_all = False
                        break
                    obb = obb_corners_xz(wx, wz, 16.0, 2.0, yaw_base)
                    if not _obb_clear_polys(wx, wz, obb, lot_bboxes, margin_m=2.8) or not _obb_clear_polys(wx, wz, obb, river_bboxes, margin_m=5.0):
                        ok_all = False
                        break
                    if any(obb_overlap_sat(obb, prev, pad=1.4) for prev in placed_obbs):
                        ok_all = False
                        break
                    y_seat = min(float(dem_y_fn(px, pz)) for px, pz in [(wx, wz), *obb]) - 0.06
                    tint = [round(clamp(base_tint[c] + rng.uniform(-0.03, 0.03), 0.85, 1.07), 2) for c in range(3)]
                    cand_obbs.append(obb)
                    cand_items.append({
                        "asset": "kit_vn_corrugated_lot_fence", "asset_type": "kit_vn_corrugated_lot_fence",
                        "pos": [r2(wx), r2(y_seat), r2(wz)], "yaw_rad": yaw_base,
                        "s_m": r2(s_bay), "lateral_m": r2(lat_run), "belt": 2,
                        "use_detail_normal": True, "scale": [1.0, round(rng.uniform(0.97, 1.04), 2), 1.0],
                        "tint_rgb": tint, "rev62_tag": REV62_TAG,
                    })
                if ok_all and len(cand_items) >= 2:
                    fences_out.extend(cand_items)
                    placed_obbs.extend(cand_obbs)
                    # Anchor compound run visually with shrubs/bamboo 6..11 m behind the tin hoarding!
                    for b_off, bk_asset in ((-0.35, "shrub_vn_highway_hedge"), (0.35, "forest_vn_bamboo_grove")):
                        sb = s_mid + b_off * n_bays * bay_step * 0.5
                        lb = lat_run + float(side) * (6.2 if bk_asset.startswith("shrub_") else 9.8)
                        if keepout_fn is not None and keepout_fn(sb, lb):
                            continue
                        bx, bz = cor.xz(sb, lb)
                        bw, bd = glb_fps.get(bk_asset, (10.0, 8.0))
                        scb = round(rng.uniform(0.90, 1.12), 2)
                        yb = round(rng.uniform(-math.pi, math.pi), 3)
                        if not road_idx.obb_clear(bx, bz, bw * scb, bd * scb, yb, min_gap_m=3.4):
                            continue
                        if not road_idx.obb_sidewalk_clear(bx, bz, bw * scb, bd * scb, yb, min_gap_m=1.4):
                            continue
                        b_obb = obb_corners_xz(bx, bz, bw * scb, bd * scb, yb)
                        if not _obb_clear_polys(bx, bz, b_obb, lot_bboxes, margin_m=2.0):
                            continue
                        if any(obb_overlap_sat(b_obb, prev, pad=0.8) for prev in placed_obbs):
                            continue
                        by = min(float(dem_y_fn(px, pz)) for px, pz in [(bx, bz), *b_obb]) - 0.08
                        placed_obbs.append(b_obb)
                        pal = rng.choice(FOLIAGE_PALETTES)
                        backing_fol.append({
                            "asset": bk_asset, "asset_type": bk_asset, "pos": [r2(bx), r2(by), r2(bz)],
                            "yaw_rad": yb, "tilt_x_deg": round(rng.uniform(-0.7, 0.7), 2), "tilt_z_deg": round(rng.uniform(-0.7, 0.7), 2),
                            "scale": [scb, round(scb * rng.uniform(0.95, 1.07), 2), scb],
                            "tint_rgb": [round(clamp(rng.uniform(*pal[i]), 0.72, 1.18), 2) for i in range(3)],
                            "s_m": r2(sb), "lateral_m": r2(lb), "belt": 2, "rev62_tag": REV62_TAG,
                        })
                    placed_run = True
                    break
            s_cur += spacing_m if placed_run else (spacing_m * 0.55)
    return fences_out, backing_fol


def _place_horizon_curtain_grid(
    cor: CorridorFrame, road_idx: RoadClearanceIndex, placed_obbs: list[list[tuple[float, float]]],
    lot_bboxes: Sequence[Any], river_bboxes: Sequence[Any], dem_y_fn: Callable[[float, float], float],
    glb_fps: dict[str, tuple[float, float]], rng: random.Random,
    bands: Sequence[tuple[float, float, float, float, float, float, Sequence[str], bool]],
    keepout_fn: Callable[[float, float], bool] | None = None,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Place staggered 2-layer 3D grove + Belt 2-3 cluster curtains blocking distant 2.5D ribbon gaps.

    Each band tuple: (s_lo, s_hi, s_step, lat_lo, lat_hi, lat_step, asset_pool, is_building_band).
    """
    bldgs_out: list[dict[str, Any]] = []
    fol_out: list[dict[str, Any]] = []
    for band_idx, (s_lo, s_hi, s_step, lat_lo, lat_hi, lat_step, pool, is_bldg) in enumerate(bands):
        l_cur = float(lat_lo)
        row_i = 0
        while l_cur <= float(lat_hi) + 1e-3:
            stag = (s_step * 0.5) if (row_i % 2 == 1) else 0.0
            s_cur = float(s_lo) + stag
            col_i = 0
            while s_cur <= float(s_hi) + 1e-3:
                asset = str(pool[(col_i + row_i + band_idx) % len(pool)])
                bw, bd = glb_fps.get(asset, (18.0, 14.0))
                for _ in range(4):
                    s_try = clamp(s_cur + rng.uniform(-s_step * 0.22, s_step * 0.22), s_lo, s_hi)
                    l_try = clamp(l_cur + rng.uniform(-lat_step * 0.22, lat_step * 0.22), lat_lo, lat_hi)
                    if keepout_fn is not None and keepout_fn(s_try, l_try):
                        continue
                    wx, wz = cor.xz(s_try, l_try)
                    sc = round(rng.uniform(0.94, 1.16), 2)
                    sc_y = round(clamp(sc * rng.uniform(0.96, 1.09), 0.90, 1.18), 2)
                    yaw_v = (
                        round(wrap_pi(cor.yaw_at(s_try) + rng.choice((0.0, math.pi, math.pi * 0.5, -math.pi * 0.5)) + rng.uniform(-0.14, 0.14)), 4)
                        if is_bldg else round(rng.uniform(-math.pi, math.pi), 3)
                    )
                    w_eff, d_eff = bw * sc, bd * sc
                    if not road_idx.obb_clear(wx, wz, w_eff, d_eff, yaw_v, min_gap_m=4.0):
                        continue
                    if not road_idx.obb_sidewalk_clear(wx, wz, w_eff, d_eff, yaw_v, min_gap_m=1.6):
                        continue
                    obb = obb_corners_xz(wx, wz, w_eff, d_eff, yaw_v)
                    if not _obb_clear_polys(wx, wz, obb, lot_bboxes, margin_m=2.0) or not _obb_clear_polys(wx, wz, obb, river_bboxes, margin_m=5.0):
                        continue
                    if any(obb_overlap_sat(obb, prev, pad=1.2) for prev in placed_obbs):
                        continue
                    y_seat = min(float(dem_y_fn(px, pz)) for px, pz in [(wx, wz), *obb]) - 0.08
                    placed_obbs.append(obb)
                    belt = 2 if abs(l_try) < 95.0 else 3
                    if is_bldg:
                        bldgs_out.append({
                            "asset": asset, "asset_type": asset, "pos": [r2(wx), r2(y_seat), r2(wz)],
                            "yaw_rad": yaw_v, "s_m": r2(s_try), "lateral_m": r2(l_try), "belt": belt,
                            "use_detail_normal": True, "scale": [sc, sc_y, sc],
                            "tint_rgb": [round(rng.uniform(0.86, 1.07), 2) for _ in range(3)], "rev62_tag": REV62_TAG,
                        })
                    else:
                        pal = rng.choice(FOLIAGE_PALETTES)
                        fol_out.append({
                            "asset": asset, "asset_type": asset, "pos": [r2(wx), r2(y_seat), r2(wz)],
                            "yaw_rad": yaw_v, "tilt_x_deg": round(rng.uniform(-0.7, 0.7), 2),
                            "tilt_z_deg": round(rng.uniform(-0.7, 0.7), 2), "scale": [sc, sc_y, sc],
                            "tint_rgb": [round(clamp(rng.uniform(*pal[i]), 0.72, 1.18), 2) for i in range(3)],
                            "s_m": r2(s_try), "lateral_m": r2(l_try), "belt": belt, "rev62_tag": REV62_TAG,
                        })
                    break
                s_cur += s_step
                col_i += 1
            l_cur += lat_step
            row_i += 1
    return bldgs_out, fol_out


def _place_parallel_corrugated_fences(
    cor: CorridorFrame, road_idx: RoadClearanceIndex, placed_obbs: list[list[tuple[float, float]]],
    lot_bboxes: Sequence[Any], river_bboxes: Sequence[Any], dem_bbox: tuple[float, float, float, float],
    dem_y_fn: Callable[[float, float], float], rng: random.Random,
    s_spans: Sequence[tuple[float, float, int, float, float]], spacing_m: float = 52.0, max_count: int = 30,
) -> list[dict[str, Any]]:
    """Place parallel road-aligned Vietnamese corrugated tin hoarding fences strictly clear of all roads/lots."""
    out: list[dict[str, Any]] = []
    xmin, xmax, zmin, zmax = dem_bbox
    for s_lo, s_hi, side, lat_lo, lat_hi in s_spans:
        s_cur = float(s_lo) + 12.0
        while s_cur <= float(s_hi) - 12.0 and len(out) < max_count:
            placed_one = False
            for _ in range(5):
                s_try = clamp(s_cur + rng.uniform(-7.0, 7.0), s_lo + 4.0, s_hi - 4.0)
                lat_try = float(side) * rng.uniform(lat_lo, lat_hi)
                wx, wz = cor.xz(s_try, lat_try)
                if not (xmin + 14.0 <= wx <= xmax - 14.0 and zmin + 14.0 <= wz <= zmax - 14.0):
                    continue
                sc = round(rng.uniform(0.94, 1.10), 2)
                # X-axis is 16.0m length: yaw = cor.yaw - side*pi/2 aligns fence PARALLEL to road facing road!
                yaw_v = round(wrap_pi(cor.yaw_at(s_try) - float(side) * (math.pi * 0.5) + rng.uniform(-0.07, 0.07)), 4)
                w_eff, d_eff = 16.4 * sc, 2.2 * sc
                if not road_idx.obb_clear(wx, wz, w_eff, d_eff, yaw_v, min_gap_m=3.4):
                    continue
                if not road_idx.obb_sidewalk_clear(wx, wz, w_eff, d_eff, yaw_v, min_gap_m=1.6):
                    continue
                obb = obb_corners_xz(wx, wz, w_eff, d_eff, yaw_v)
                if not _obb_clear_polys(wx, wz, obb, lot_bboxes, margin_m=2.5):
                    continue
                if not _obb_clear_polys(wx, wz, obb, river_bboxes, margin_m=5.0):
                    continue
                if any(obb_overlap_sat(obb, prev, pad=1.6) for prev in placed_obbs):
                    continue
                y_seat = min(float(dem_y_fn(px, pz)) for px, pz in [(wx, wz), *obb]) - 0.06
                placed_obbs.append(obb)
                out.append({
                    "asset": "kit_vn_corrugated_lot_fence", "asset_type": "kit_vn_corrugated_lot_fence",
                    "pos": [r2(wx), r2(y_seat), r2(wz)], "yaw_rad": yaw_v,
                    "s_m": r2(s_try), "lateral_m": r2(lat_try), "belt": 1 if abs(lat_try) < 42.0 else 2,
                    "use_detail_normal": True, "scale": [sc, round(rng.uniform(0.95, 1.06), 2), sc],
                    "tint_rgb": [round(rng.uniform(0.88, 1.05), 2) for _ in range(3)],
                    "rev62_tag": REV62_TAG,
                })
                placed_one = True
                break
            s_cur += spacing_m if placed_one else (spacing_m * 0.65)
    return out


def _place_micro_landuse_patches(
    cor: CorridorFrame, road_idx: RoadClearanceIndex, lot_bboxes: Sequence[Any], river_bboxes: Sequence[Any],
    dem_bbox: tuple[float, float, float, float], rng: random.Random, prefix: str,
    s_range: tuple[float, float], spacing_m: float, lat_range: tuple[float, float], target_count: int,
) -> list[dict[str, Any]]:
    """Generate +0 DC micro-landuse polygons (laterite_dirt, dry_meadow, gravel_yard) breaking flat lawns."""
    kinds = ("laterite_dirt", "dry_meadow", "gravel_yard")
    xmin, xmax, zmin, zmax = dem_bbox
    out: list[dict[str, Any]] = []
    s_lo, s_hi = float(s_range[0]), float(s_range[1])
    k_idx = 0
    for side in (-1, 1):
        s_cur = s_lo + (spacing_m * 0.35 if side < 0 else spacing_m * 0.72)
        while s_cur <= s_hi - 20.0 and len(out) < target_count:
            for _ in range(4):
                lat_c = float(side) * rng.uniform(lat_range[0], lat_range[1])
                cx, cz = cor.xz(s_cur, lat_c)
                if not (xmin + 26.0 <= cx <= xmax - 26.0 and zmin + 26.0 <= cz <= zmax - 26.0):
                    continue
                if road_idx.min_clearance(cx, cz) < 8.0:
                    continue
                rs, rl = rng.uniform(18.0, 29.0), rng.uniform(14.0, 22.0)
                poly = [
                    cor.xz(s_cur + rs * math.cos(a) * rng.uniform(0.82, 1.12), lat_c + rl * math.sin(a) * rng.uniform(0.82, 1.12))
                    for a in (i * (2.0 * math.pi / 6.0) for i in range(6))
                ]
                if not _obb_clear_polys(cx, cz, poly, river_bboxes, margin_m=10.0):
                    continue
                if not _obb_clear_polys(cx, cz, poly, lot_bboxes, margin_m=3.0):
                    continue
                if any(road_idx.min_clearance(px, pz) < 3.0 for px, pz in poly):
                    continue
                kind = kinds[k_idx % len(kinds)]
                k_idx += 1
                out.append({
                    "id": f"rev62_{prefix}_lu_{len(out):02d}",
                    "kind": kind, "group": kind,
                    "name": f"Rev62 {kind.replace('_', ' ').title()} {len(out):02d}",
                    "polygon_xz": [[r2(px), r2(pz)] for px, pz in poly],
                    "rev62_tag": REV62_TAG,
                })
                break
            s_cur += spacing_m
    return out


def _place_targeted_grove_row(
    cor: CorridorFrame, road_idx: RoadClearanceIndex, placed_obbs: list[list[tuple[float, float]]],
    lot_bboxes: Sequence[Any], river_bboxes: Sequence[Any], dem_bbox: tuple[float, float, float, float],
    dem_y_fn: Callable[[float, float], float], glb_fps: dict[str, tuple[float, float]], rng: random.Random,
    specs: Sequence[tuple[float, float, int, float, float, Sequence[str], float]], max_count: int,
) -> list[dict[str, Any]]:
    """Place ultra-light staggered 3D grove/bamboo horizon breakers strictly clear of all obstacles."""
    out: list[dict[str, Any]] = []
    xmin, xmax, zmin, zmax = dem_bbox
    for s_lo, s_hi, side, lat_lo, lat_hi, pool, step_m in specs:
        s_cur, idx = float(s_lo), 0
        while s_cur <= float(s_hi) and len(out) < max_count:
            asset = str(pool[idx % len(pool)])
            bw, bd = glb_fps.get(asset, (14.0, 11.0))
            for _ in range(4):
                s_try = clamp(s_cur + rng.uniform(-5.0, 5.0), s_lo, s_hi)
                lat_try = float(side) * rng.uniform(lat_lo, lat_hi)
                wx, wz = cor.xz(s_try, lat_try)
                if not (xmin + 14.0 <= wx <= xmax - 14.0 and zmin + 14.0 <= wz <= zmax - 14.0):
                    continue
                sc = round(rng.uniform(0.92, 1.16), 2)
                sc_y = round(clamp(sc * rng.uniform(0.95, 1.08), 0.88, 1.18), 2)
                yaw_v = round(rng.uniform(-math.pi, math.pi), 3)
                w_eff, d_eff = bw * sc, bd * sc
                if not road_idx.obb_clear(wx, wz, w_eff, d_eff, yaw_v, min_gap_m=3.8):
                    continue
                if not road_idx.obb_sidewalk_clear(wx, wz, w_eff, d_eff, yaw_v, min_gap_m=1.5):
                    continue
                obb = obb_corners_xz(wx, wz, w_eff, d_eff, yaw_v)
                if not _obb_clear_polys(wx, wz, obb, lot_bboxes, margin_m=2.0):
                    continue
                if not _obb_clear_polys(wx, wz, obb, river_bboxes, margin_m=5.0):
                    continue
                if any(obb_overlap_sat(obb, prev, pad=1.2) for prev in placed_obbs):
                    continue
                y_seat = min(float(dem_y_fn(px, pz)) for px, pz in [(wx, wz), *obb]) - 0.08
                placed_obbs.append(obb)
                pal = rng.choice(FOLIAGE_PALETTES)
                tint = [round(clamp(rng.uniform(*pal[i]), 0.72, 1.18), 2) for i in range(3)]
                out.append({
                    "asset": asset, "asset_type": asset,
                    "pos": [r2(wx), r2(y_seat), r2(wz)], "yaw_rad": yaw_v,
                    "tilt_x_deg": round(rng.uniform(-0.7, 0.7), 2), "tilt_z_deg": round(rng.uniform(-0.7, 0.7), 2),
                    "scale": [sc, sc_y, sc], "tint_rgb": tint,
                    "s_m": r2(s_try), "lateral_m": r2(lat_try),
                    "belt": 2 if abs(lat_try) < 95.0 else 3, "rev62_tag": REV62_TAG,
                })
                break
            s_cur += step_m
            idx += 1
    return out


def _count_rev62_depth(sector: dict[str, Any]) -> tuple[int, int, int]:
    b_cnt = sum(
        1 for k in ("buildings", "props") for it in (sector.get(k) or [])
        if isinstance(it, dict) and (
            str(it.get("asset_type") or it.get("asset") or "").lower().startswith(BELT23_BLDG_PREFIXES)
            or str(it.get("asset_type") or it.get("asset") or "").lower() in BELT23_BLDG_EXACT
        )
    )
    g_cnt = sum(
        1 for it in (sector.get("foliage") or [])
        if isinstance(it, dict) and (
            str(it.get("asset_type") or it.get("asset") or "").lower() in BELT23_GROVE_EXACT
            or str(it.get("asset_type") or it.get("asset") or "").lower().startswith("forest_vn_")
            or str(it.get("asset_type") or it.get("asset") or "").lower().endswith("_grove")
        )
    )
    return b_cnt, g_cnt, b_cnt + g_cnt


def _verify_new_items_clean(
    sector: dict[str, Any], road_idx: RoadClearanceIndex,
    lot_bboxes: Sequence[Any], river_bboxes: Sequence[Any],
    cor: CorridorFrame, dem_hf: dict[str, Any],
    dem_before_y: Callable[[float, float], float] | None = None,
) -> dict[str, float]:
    """Audit all newly tagged Rev 6.2 items for 0 road/sidewalk/lot/river/DEM/neutrality violations."""
    issues = audit_text_neutrality_and_emoji(json.dumps(sector, ensure_ascii=False, separators=(",", ":")))
    if issues:
        raise AssertionError(f"Neutrality/0-Emoji check failed: {issues[:8]}")

    for k in ("buildings", "foliage", "props"):
        for it in sector.get(k) or []:
            if not (isinstance(it, dict) and it.get("rev62_tag") == REV62_TAG):
                continue
            pos = it["pos"]
            x, z = float(pos[0]), float(pos[2])
            c_road = road_idx.min_clearance(x, z)
            c_sw = road_idx.min_sidewalk_clearance(x, z)
            if c_road < 2.2 or c_sw < 0.8:
                raise AssertionError(f"Rev62 {k} '{it['asset']}' clips road/sw: road={c_road:.2f}m sw={c_sw:.2f}m")
            if not _obb_clear_polys(x, z, (), river_bboxes, margin_m=2.0):
                raise AssertionError(f"Rev62 {k} '{it['asset']}' inside river polygon at ({x:.1f}, {z:.1f})")
            if not _obb_clear_polys(x, z, (), lot_bboxes, margin_m=0.5):
                raise AssertionError(f"Rev62 {k} '{it['asset']}' inside paved_lot at ({x:.1f}, {z:.1f})")

    # Verify ZERO DEM delta along road centerline, Belt 1-2 (|lat| <= 85 m) & connector seams!
    dem_y = _make_dem_sampler(dem_hf)
    s0, s1 = float(sector["s_start_m"]), float(sector["s_end_m"])
    n_chk = max(20, int(math.ceil((s1 - s0) / 25.0)))
    max_road_delta = 0.0
    max_seam_delta = 0.0
    if dem_before_y is not None:
        for i in range(n_chk + 1):
            sv = s0 + (s1 - s0) * (i / float(n_chk))
            for lv in (-60.0, 0.0, 60.0):
                px, pz = cor.xz(sv, lv)
                if road_idx.min_clearance(px, pz) < 80.0:
                    d_y = abs(dem_y(px, pz) - dem_before_y(px, pz))
                    if d_y > max_road_delta:
                        max_road_delta = d_y
        for seam_k in ("connector_in", "connector_out"):
            cn = sector.get(seam_k)
            if isinstance(cn, dict) and isinstance(cn.get("pos"), list) and len(cn["pos"]) >= 3:
                sx, sz = float(cn["pos"][0]), float(cn["pos"][2])
                d_s = abs(dem_y(sx, sz) - dem_before_y(sx, sz))
                if d_s > max_seam_delta:
                    max_seam_delta = d_s
        if max_road_delta > 0.001 or max_seam_delta > 0.001:
            raise AssertionError(f"DEM berm leaked near road/seam: road_dy={max_road_delta:.4f}m seam_dy={max_seam_delta:.4f}m")
    return {"max_road_dem_delta_m": round(max_road_delta, 4), "max_seam_dem_delta_m": round(max_seam_delta, 4)}


def overhaul_seg02(glb_fps: dict[str, tuple[float, float]]) -> dict[str, Any]:
    """Rev 6.2 major visual overhaul for seg_02_bienhoa_daugay.json (2.80 km)."""
    sector = json.load(open(SEG02_PATH, "r", encoding="utf-8"))
    frozen_before = {k: _sha_obj(sector.get(k)) for k in FROZEN_KEYS}
    _strip_prior_rev62(sector)

    edges = sector["road_graph"]["edges"]
    ml_cps = [e["control_points"] for e in edges if e.get("is_mainline") is True]
    cor = CorridorFrame.from_control_points(sector["s_start_m"], ml_cps, lambda s: 12.6 + (s - 6200.0) * 0.002 if s >= 6200.0 else 9.2 + (s - 5200.0) * 0.0034)
    road_idx = RoadClearanceIndex(edges, sector.get("scenic_roads") or [], sector.get("junction_aprons") or [])
    river_polys = _extract_polys(sector.get("river_polygons") or [])
    lot_polys = _extract_polys(sector.get("paved_lots") or [])
    river_bboxes, lot_bboxes = _poly_bboxes(river_polys), _poly_bboxes(lot_polys)

    rib_stats = _push_and_haze_ribbons(sector, cor, is_seg01=False)
    dem_before_copy = {**sector["dem_heightfield"], "rows_s_to_n": [list(r) for r in sector["dem_heightfield"]["rows_s_to_n"]]}
    dem_before_y = _make_dem_sampler(dem_before_copy)
    dem_stats = _apply_soft_outer_dem_berm(sector, cor, road_idx, river_bboxes, lot_bboxes, seed=202)
    dem_hf = sector["dem_heightfield"]
    dem_y_fn = _make_dem_sampler(dem_hf)
    dem_bbox = (float(dem_hf["x_min"]), float(dem_hf["x_max"]), float(dem_hf["z_min"]), float(dem_hf["z_max"]))

    placed_obbs = _collect_existing_obbs(sector, glb_fps)
    rng = random.Random(20261002)

    def _bon_nuoc_fg_keepout(s_m: float, lat_m: float) -> bool:
        """Keep manicured Nga Tu Bon Nuoc intersection corner lawns clean in near foreground."""
        if 7875.0 <= s_m <= 8022.0 and 0.0 <= lat_m <= 64.0:
            return True
        if 7885.0 <= s_m <= 8022.0 and -48.0 <= lat_m <= 0.0:
            return True
        return False

    def _excl(s_m: float, lat_m: float, wx: float, wz: float) -> bool:
        if _bon_nuoc_fg_keepout(s_m, lat_m):
            return True
        if not (dem_bbox[0] + 18.0 <= wx <= dem_bbox[1] - 18.0 and dem_bbox[2] + 18.0 <= wz <= dem_bbox[3] - 18.0):
            return True
        if not _obb_clear_polys(wx, wz, (), lot_bboxes, margin_m=4.0):
            return True
        return not _obb_clear_polys(wx, wz, (), river_bboxes, margin_m=6.0)

    # Zone 1: Km 01 (s = 5240..6160 m) — +0 DC reuse of existing Km 01 assets only!
    km01_b23 = fill_belt23_sightlines(
        cor, road_idx, placed_obbs, rng, s_range=(5240.0, 6160.0), zone_mode="kcn", max_gap_m=52.0,
        belt2_lat_range=(56.0, 92.0), belt3_lat_range=(100.0, 162.0),
        belt2_pool=("kit_vn_belt3_kcn_industrial_cluster", "forest_vn_hill_grove"),
        belt3_pool=("kit_vn_belt3_kcn_industrial_cluster", "forest_vn_hill_grove"),
        river_polygons=sector.get("river_polygons"), exclusions=[_excl],
        asset_footprints=glb_fps, min_road_gap=4.2, pad_bldg=1.8, dem_y_fn=dem_y_fn,
    )

    # Zone 2: Km 02 KCN Bien Hoa 2 -> Nga Tu Bon Nuoc (s = 6220..7980 m) — Full Rev 6.2 Belt 2-3 depth!
    km02_b23 = fill_belt23_sightlines(
        cor, road_idx, placed_obbs, rng, s_range=(6220.0, 7980.0), zone_mode="kcn", max_gap_m=34.0,
        belt2_lat_range=(58.0, 98.0), belt3_lat_range=(102.0, 164.0),
        belt2_pool=("kit_vn_belt2_neighborhood_block", "kit_vn_belt3_kcn_industrial_cluster", "kit_vn_belt3_cluster_urban", "forest_vn_bamboo_grove"),
        belt3_pool=("kit_vn_belt3_kcn_industrial_cluster", "kit_vn_belt3_cluster_urban", "forest_vn_bamboo_grove", "forest_vn_hill_grove", "kit_vn_riverbank_treeline_grove"),
        river_polygons=sector.get("river_polygons"), exclusions=[_excl],
        asset_footprints=glb_fps, min_road_gap=4.0, pad_bldg=1.5, dem_y_fn=dem_y_fn,
    )

    # Zone 2b: Open-lot 2-layer staggered forest/bamboo horizon breakers + wild shrubs + pylons (s = 6350..7970 m)
    km02_open = build_open_lot_horizon_breakers(
        cor, road_idx, placed_obbs, rng, s_range=(6350.0, 7970.0),
        river_polygons=sector.get("river_polygons"), exclusions=[_excl],
        grove_spacing_m=34.0,
        grove_pool=("forest_vn_bamboo_grove", "forest_vn_hill_grove", "kit_vn_riverbank_treeline_grove"),
        landuse_kinds=(), fg_prop_spacing_m=56.0, include_pylons=True, dem_y_fn=dem_y_fn,
    )
    km02_open_bldgs = [
        b for b in km02_open["buildings"]
        if b["asset"] != "kit_vn_corrugated_lot_fence" and abs(float(b["lateral_m"])) >= 56.0
    ]

    # Zone 3: Nga Tu Bon Nuoc Frontier & Open Corners (s = 8025..8235 m, Shots 3, 4 & 11!)
    bn_b23 = fill_belt23_sightlines(
        cor, road_idx, placed_obbs, rng, s_range=(8025.0, 8235.0), zone_mode="mixed", max_gap_m=30.0,
        belt2_lat_range=(30.0, 96.0), belt3_lat_range=(98.0, 162.0),
        belt2_pool=("kit_vn_belt2_neighborhood_block", "kit_vn_belt3_cluster_urban", "forest_vn_bamboo_grove", "forest_vn_hill_grove"),
        belt3_pool=("kit_vn_belt3_cluster_urban", "kit_vn_belt3_kcn_industrial_cluster", "forest_vn_bamboo_grove", "kit_vn_riverbank_treeline_grove"),
        river_polygons=sector.get("river_polygons"), exclusions=[_excl],
        asset_footprints=glb_fps, min_road_gap=4.0, pad_bldg=1.5, dem_y_fn=dem_y_fn,
    )
    # Extra lush mid-ground bamboo/grove clusters in open KCN lawns (s=6380..7860, strictly clear of Bon Nuoc FG lawn!)
    extra_groves = _place_targeted_grove_row(
        cor, road_idx, placed_obbs, lot_bboxes, river_bboxes, dem_bbox, dem_y_fn, glb_fps, rng,
        specs=(
            (6380.0, 7850.0, 1, 64.0, 112.0, ("forest_vn_bamboo_grove", "forest_vn_hill_grove"), 56.0),
            (6380.0, 7850.0, -1, 44.0, 64.0, ("forest_vn_bamboo_grove", "kit_vn_riverbank_treeline_grove"), 60.0),
        ),
        max_count=34,
    )

    # Zone 3b: Lush 2-Layer Horizon-Blocking Curtains for Shot 11 (East of Duong 17A barrier) & Shots 03/04 (North of n_ml_8000!)
    grove_curtain_pool = ("forest_vn_hill_grove", "forest_vn_bamboo_grove", "kit_vn_riverbank_treeline_grove")
    bldg_curtain_pool = ("kit_vn_belt3_cluster_urban", "kit_vn_belt2_neighborhood_block", "kit_vn_belt3_kcn_industrial_cluster")
    curtain_bldgs, curtain_fol = _place_horizon_curtain_grid(
        cor, road_idx, placed_obbs, lot_bboxes, river_bboxes, dem_y_fn, glb_fps, rng,
        bands=(
            # Shot 11 East of Duong 17A barrier: flanking South & North of scenic_bon_nuoc_duong17a_ext (lat 75..230 m)
            (7820.0, 7918.0, 26.0, 78.0, 195.0, 32.0, grove_curtain_pool, False),
            (7962.0, 8070.0, 26.0, 76.0, 195.0, 32.0, grove_curtain_pool, False),
            (7820.0, 7912.0, 38.0, 118.0, 225.0, 42.0, bldg_curtain_pool, True),
            (7968.0, 8075.0, 38.0, 112.0, 225.0, 42.0, bldg_curtain_pool, True),
            # Shot 11 far-East end-cap behind scenic_bon_nuoc_duong17a_ext (lat 268..322 m) blocking 2.5D skyline feet!
            (7845.0, 8045.0, 24.0, 268.0, 308.0, 26.0, grove_curtain_pool, False),
            (7855.0, 8035.0, 36.0, 295.0, 330.0, 32.0, bldg_curtain_pool, True),
            # Shots 03/04 North of n_ml_8000 frontier barrier: flanking QL.1A scenic cont (s 8045..8268 m)
            (8045.0, 8265.0, 24.0, 22.0, 92.0, 26.0, grove_curtain_pool, False),
            (8045.0, 8265.0, 24.0, -96.0, -52.0, 26.0, grove_curtain_pool, False),
            (8065.0, 8255.0, 28.0, -29.0, -19.0, 14.0, ("forest_vn_bamboo_grove",), False),
            # Shots 03/04 direct North end-cap behind scenic_ql1a_tamhiep_cont (s 8292..8348 m, lat -105..+105 m)!
            (8292.0, 8324.0, 20.0, -100.0, 100.0, 22.0, grove_curtain_pool, False),
            (8318.0, 8352.0, 26.0, -108.0, 108.0, 34.0, bldg_curtain_pool, True),
        ),
        keepout_fn=_bon_nuoc_fg_keepout,
    )

    # Extra HV/telecom skyline pylons in KCN Bien Hoa 2 open lots (s = 6420..8140 m, 60..112 m)
    extra_pylons: list[dict[str, Any]] = []
    for p_idx, (sp, side_p, p_asset) in enumerate((
        (6520.0, 1, "prop_vn_hv_lattice_pylon"), (6860.0, -1, "prop_vn_telecom_tower_lattice"),
        (7180.0, 1, "prop_vn_telecom_tower_lattice"), (7520.0, -1, "prop_vn_hv_lattice_pylon"),
        (7780.0, 1, "prop_vn_hv_lattice_pylon"), (8110.0, 1, "prop_vn_telecom_tower_lattice"),
    )):
        pw, pd = glb_fps.get(p_asset, (8.0, 8.0))
        for att in range(5):
            st = sp + rng.uniform(-22.0, 22.0)
            lt = float(side_p) * rng.uniform(62.0, 108.0)
            wx, wz = cor.xz(st, lt)
            if not (dem_bbox[0] + 18.0 <= wx <= dem_bbox[1] - 18.0 and dem_bbox[2] + 18.0 <= wz <= dem_bbox[3] - 18.0):
                continue
            yw = round(rng.uniform(-math.pi, math.pi), 3)
            if not road_idx.obb_clear(wx, wz, pw, pd, yw, min_gap_m=5.0) or not road_idx.obb_sidewalk_clear(wx, wz, pw, pd, yw, min_gap_m=2.0):
                continue
            obb = obb_corners_xz(wx, wz, pw, pd, yw)
            if not _obb_clear_polys(wx, wz, obb, lot_bboxes, margin_m=3.0) or any(obb_overlap_sat(obb, prev, pad=2.0) for prev in placed_obbs):
                continue
            y_seat = min(float(dem_y_fn(px, pz)) for px, pz in [(wx, wz), *obb]) - 0.08
            placed_obbs.append(obb)
            extra_pylons.append({
                "asset": p_asset, "asset_type": p_asset, "pos": [r2(wx), r2(y_seat), r2(wz)],
                "yaw_rad": yw, "s_m": r2(st), "lateral_m": r2(lt), "belt": 2,
                "scale": [1.0, 1.0, 1.0], "rev62_tag": REV62_TAG,
            })
            break

    # Cohesive 2-3 bay connected corrugated tin compound fences ONLY on outer lot perimeters (NEVER in narrow QL.1A/Duong2A median!)
    corr_fences, fence_backing_fol = _place_compound_corrugated_fences(
        cor, road_idx, placed_obbs, lot_bboxes, river_bboxes, dem_bbox, dem_y_fn, glb_fps, rng,
        s_spans=(
            (6360.0, 7820.0, 1, 59.0, 78.0),   # Right flank strictly OUTSIDE sr_kcn_bh2_duong2a (+46..52 m)
            (6360.0, 7820.0, -1, 44.0, 58.0),  # Left flank outer open lots
            (6360.0, 7820.0, -1, 82.0, 96.0),  # Left flank strictly OUTSIDE scenic_bh1_duong1_km02_nw (-73..-65 m)
            (8030.0, 8210.0, 1, 46.0, 72.0),   # North of Bon Nuoc right outer lots
            (8030.0, 8210.0, -1, 54.0, 82.0),  # North of Bon Nuoc left outer lots
        ),
        spacing_m=118.0, max_bays=28, keepout_fn=_bon_nuoc_fg_keepout,
    )

    # +0 DC Micro-Landuse polygons across ALL of seg_02 (s = 5400..8140 m, target 18-22 patches)
    lu_patches = _place_micro_landuse_patches(
        cor, road_idx, lot_bboxes, river_bboxes, dem_bbox, rng, prefix="seg02",
        s_range=(5400.0, 8140.0), spacing_m=95.0, lat_range=(22.0, 128.0), target_count=20,
    )

    new_bldgs = _tag_items(km01_b23["buildings"] + km02_b23["buildings"] + km02_open_bldgs + bn_b23["buildings"] + curtain_bldgs + corr_fences)
    new_fol = _tag_items(km01_b23["foliage"] + km02_b23["foliage"] + km02_open["foliage"] + bn_b23["foliage"] + extra_groves + curtain_fol + fence_backing_fol)
    new_props = _tag_items(km02_open["props"] + extra_pylons)

    # Filter any corridor_kit item whose corners landed on a paved_lot
    new_bldgs = [b for b in new_bldgs if _obb_clear_polys(b["pos"][0], b["pos"][2], (), lot_bboxes, margin_m=1.2)]
    new_fol = [f for f in new_fol if _obb_clear_polys(f["pos"][0], f["pos"][2], (), lot_bboxes, margin_m=1.0)]
    new_props = [p for p in new_props if _obb_clear_polys(p["pos"][0], p["pos"][2], (), lot_bboxes, margin_m=1.5)]

    sector["buildings"].extend(new_bldgs)
    sector["foliage"].extend(new_fol)
    sector["props"].extend(new_props)
    sector["landuse_zones"].extend(lu_patches)

    # Verify frozen invariants, Rev 6.2 checks & full validate_sector_payload()
    for k in FROZEN_KEYS:
        if _sha_obj(sector.get(k)) != frozen_before[k]:
            raise AssertionError(f"seg_02 frozen key '{k}' mutated!")
    _verify_new_items_clean(sector, road_idx, lot_bboxes, river_bboxes, cor, dem_hf, dem_before_y=dem_before_y)
    vres = validate_sector_payload(sector, road_idx=road_idx, corridor=cor)

    _atomic_write_json(SEG02_PATH, sector)
    b_cnt, g_cnt, tot_depth = _count_rev62_depth(sector)
    return {
        "ribbons": rib_stats, "dem_berm": dem_stats,
        "added_buildings": len(new_bldgs), "added_fences": len(corr_fences),
        "added_foliage": len(new_fol), "added_props": len(new_props),
        "added_landuse": len(lu_patches), "total_landuse": len(sector["landuse_zones"]),
        "belt23_bldg": b_cnt, "belt23_groves": g_cnt, "belt23_total": tot_depth,
        "belt23_per_km": round(tot_depth / 2.8, 1),
        "validate_sector": vres,
    }


def overhaul_seg01(glb_fps: dict[str, tuple[float, float]]) -> dict[str, Any]:
    """Rev 6.2 surgical horizon, DEM berm, micro-landuse & ultra-light gap fill for seg_01 (5.20 km)."""
    sector = json.load(open(SEG01_PATH, "r", encoding="utf-8"))
    frozen_before = {k: _sha_obj(sector.get(k)) for k in FROZEN_KEYS}
    _strip_prior_rev62(sector)

    edges = sector["road_graph"]["edges"]
    ml_cps = [e["control_points"] for e in edges if e.get("is_mainline") is True]
    cor = CorridorFrame.from_control_points(sector["s_start_m"], ml_cps, lambda s: 10.0)
    road_idx = RoadClearanceIndex(edges, sector.get("scenic_roads") or [], sector.get("junction_aprons") or [])
    river_polys = _extract_polys(sector.get("river_polygons") or [])
    lot_polys = _extract_polys(sector.get("paved_lots") or [])
    river_bboxes, lot_bboxes = _poly_bboxes(river_polys), _poly_bboxes(lot_polys)

    rib_stats = _push_and_haze_ribbons(sector, cor, is_seg01=True)
    dem_before_copy = {**sector["dem_heightfield"], "rows_s_to_n": [list(r) for r in sector["dem_heightfield"]["rows_s_to_n"]]}
    dem_before_y = _make_dem_sampler(dem_before_copy)
    dem_stats = _apply_soft_outer_dem_berm(sector, cor, road_idx, river_bboxes, lot_bboxes, seed=101)
    dem_hf = sector["dem_heightfield"]
    dem_y_fn = _make_dem_sampler(dem_hf)
    dem_bbox = (float(dem_hf["x_min"]), float(dem_hf["x_max"]), float(dem_hf["z_min"]), float(dem_hf["z_max"]))

    placed_obbs = _collect_existing_obbs(sector, glb_fps)
    rng = random.Random(20261001)

    # 1. +0 DC / +0 Prim Micro-Landuse patches across open verges/lots (19 -> ~33-34 >= 26 CI gate)
    lu_patches = _place_micro_landuse_patches(
        cor, road_idx, lot_bboxes, river_bboxes, dem_bbox, rng, prefix="seg01",
        s_range=(550.0, 5080.0), spacing_m=240.0, lat_range=(32.0, 134.0), target_count=15,
    )

    # 2. Surgical ultra-light bamboo groves (~18-22) along Xa Lo Ha Noi (Shot 9 s=1400..2900) & Eastbank (4300..5100)
    new_fol = _place_targeted_grove_row(
        cor, road_idx, placed_obbs, lot_bboxes, river_bboxes, dem_bbox, dem_y_fn, glb_fps, rng,
        specs=(
            (1400.0, 2880.0, -1, 44.0, 128.0, ("forest_vn_bamboo_grove",), 115.0),
            (1400.0, 2880.0, 1, 46.0, 128.0, ("forest_vn_bamboo_grove",), 125.0),
            (4300.0, 5100.0, -1, 46.0, 132.0, ("forest_vn_bamboo_grove",), 130.0),
            (4300.0, 5100.0, 1, 46.0, 132.0, ("forest_vn_bamboo_grove",), 130.0),
        ),
        max_count=20,
    )

    # 3. Surgical parallel corrugated lot fences (~10-12, 180 tris each) along open Belt 1-2 lots
    corr_fences = _place_parallel_corrugated_fences(
        cor, road_idx, placed_obbs, lot_bboxes, river_bboxes, dem_bbox, dem_y_fn, rng,
        s_spans=(
            (1380.0, 2900.0, -1, 36.0, 82.0),
            (1380.0, 2900.0, 1, 38.0, 84.0),
            (4320.0, 5080.0, -1, 38.0, 86.0),
            (4320.0, 5080.0, 1, 38.0, 86.0),
        ),
        spacing_m=140.0, max_count=12,
    )

    # 4. Surgical ultra-light Belt 3 urban silhouettes (76 tris each, +0 DC already in seg_01, <= 10 instances)
    b3_urban: list[dict[str, Any]] = []
    bw3, bd3 = glb_fps.get("kit_vn_belt3_cluster_urban", (36.2, 21.0))
    for s_lo3, s_hi3, side3, step3 in ((1440.0, 2880.0, -1, 210.0), (1500.0, 2880.0, 1, 220.0), (4340.0, 5060.0, 1, 220.0), (4340.0, 5060.0, -1, 220.0)):
        s_cur = s_lo3
        while s_cur <= s_hi3 and len(b3_urban) < 10:
            for _ in range(4):
                s_try = clamp(s_cur + rng.uniform(-18.0, 18.0), s_lo3, s_hi3)
                lat_try = float(side3) * rng.uniform(106.0, 160.0)
                wx, wz = cor.xz(s_try, lat_try)
                if not (dem_bbox[0] + 20.0 <= wx <= dem_bbox[1] - 20.0 and dem_bbox[2] + 20.0 <= wz <= dem_bbox[3] - 20.0):
                    continue
                sc = round(rng.uniform(0.94, 1.12), 2)
                yaw_v = round(wrap_pi(cor.yaw_at(s_try) + rng.choice((0.0, math.pi)) + rng.uniform(-0.14, 0.14)), 4)
                if not road_idx.obb_clear(wx, wz, bw3 * sc, bd3 * sc, yaw_v, min_gap_m=4.5):
                    continue
                obb = obb_corners_xz(wx, wz, bw3 * sc, bd3 * sc, yaw_v)
                if not _obb_clear_polys(wx, wz, obb, lot_bboxes, margin_m=3.0) or not _obb_clear_polys(wx, wz, obb, river_bboxes, margin_m=8.0):
                    continue
                if any(obb_overlap_sat(obb, prev, pad=2.0) for prev in placed_obbs):
                    continue
                y_seat = min(float(dem_y_fn(px, pz)) for px, pz in [(wx, wz), *obb]) - 0.08
                placed_obbs.append(obb)
                b3_urban.append({
                    "asset": "kit_vn_belt3_cluster_urban", "asset_type": "kit_vn_belt3_cluster_urban",
                    "pos": [r2(wx), r2(y_seat), r2(wz)], "yaw_rad": yaw_v, "s_m": r2(s_try), "lateral_m": r2(lat_try),
                    "belt": 3, "use_detail_normal": True, "scale": [sc, round(sc * rng.uniform(0.95, 1.06), 2), sc],
                    "tint_rgb": [round(rng.uniform(0.86, 1.06), 2) for _ in range(3)], "rev62_tag": REV62_TAG,
                })
                break
            s_cur += step3
    new_bldgs = _tag_items(corr_fences + b3_urban)

    sector["buildings"].extend(new_bldgs)
    sector["foliage"].extend(_tag_items(new_fol))
    sector["landuse_zones"].extend(lu_patches)

    for k in FROZEN_KEYS:
        if _sha_obj(sector.get(k)) != frozen_before[k]:
            raise AssertionError(f"seg_01 frozen key '{k}' mutated!")
    _verify_new_items_clean(sector, road_idx, lot_bboxes, river_bboxes, cor, dem_hf, dem_before_y=dem_before_y)

    _atomic_write_json(SEG01_PATH, sector)
    b_cnt, g_cnt, tot_depth = _count_rev62_depth(sector)
    est_added_tris = len(new_fol) * 234 + len(corr_fences) * 180 + len(b3_urban) * 76
    return {
        "ribbons": rib_stats, "dem_berm": dem_stats,
        "added_buildings": len(new_bldgs), "added_fences": len(corr_fences),
        "added_belt3_urban": len(b3_urban), "added_foliage": len(new_fol),
        "added_landuse": len(lu_patches), "total_landuse": len(sector["landuse_zones"]),
        "belt23_bldg": b_cnt, "belt23_groves": g_cnt, "belt23_total": tot_depth,
        "belt23_per_km": round(tot_depth / 5.2, 1),
        "est_added_total_tris": est_added_tris,
    }


def main() -> int:
    ap = argparse.ArgumentParser(description="v0.2.10 Rev 6.2 8.00 km Belt 2-3 Depth & Horizon Overhaul")
    ap.add_argument("--seg", choices=("all", "seg_01", "seg_02"), default="all", help="Which sector(s) to overhaul.")
    args = ap.parse_args()
    glb_fps = _load_glb_footprints()
    print(f"[REV62_OVERHAUL] Loaded {len(glb_fps)} exact binary GLB footprints.")
    if args.seg in ("all", "seg_01"):
        s1 = overhaul_seg01(glb_fps)
        print("[REV62_OVERHAUL] seg_01 PASS:", json.dumps(s1, ensure_ascii=False))
    if args.seg in ("all", "seg_02"):
        s2 = overhaul_seg02(glb_fps)
        print("[REV62_OVERHAUL] seg_02 PASS:", json.dumps(s2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
