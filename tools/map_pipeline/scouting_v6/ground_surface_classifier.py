#!/usr/bin/env python3
"""Ground Surface Classifier & v0.2.4 Proposal Generator (ADR-0008 Rev 6.0).

Pure Python stdlib + PIL + NumPy (zero shapely / scipy).
Analyzes z18 Esri satellite imagery (RGB/HSV/ExG/saturation/local variance)
combined with OSM landuse/natural tags, corridor road edges (+-12 m), and
Belt 1 building footprints (+-40 m) to propose:
  1. `paved_lots`   : v0.2.4-compatible `concrete_forecourt`, `brick_apron`,
                      `asphalt_yard` with explicit boolean `flat_terrace`,
                      CCW `points_xz`, `confidence`, `s_m`, and `side`.
  2. `terrain_zones`: `red_soil`, `grass`, `orchard`, `water` polygons with
                      CCW `polygon_xz` and `confidence`.
Outputs `_staging/geo/<stem>_surface_proposals.json` and visual overlay
`_staging/geo/satellite/surface_<stem>.png`.
"""

from __future__ import annotations

import json
import math
import os
from collections import deque
from typing import Any

import numpy as np
from PIL import Image, ImageDraw

from . import (
    build_polyline_arrays,
    latlon_to_tile_float,
    metric_to_latlon,
    strip_emojis,
)
from .orthophoto_metric import (
    _draw_dashed_polyline,
    _resample_polyline,
    load_font,
    metric_to_img_px,
)


# ---------------------------------------------------------------------------
# Pure-NumPy Geometry & Grid Helpers
# ---------------------------------------------------------------------------

def _poly_signed_area(pts: list[tuple[float, float]] | list[list[float]]) -> float:
    n = len(pts)
    if n < 3:
        return 0.0
    acc = 0.0
    for i in range(n):
        x0, y0 = float(pts[i][0]), float(pts[i][1])
        x1, y1 = float(pts[(i + 1) % n][0]), float(pts[(i + 1) % n][1])
        acc += x0 * y1 - x1 * y0
    return 0.5 * acc


def _is_simple_polygon(pts: list[list[float]]) -> bool:
    n = len(pts)
    if n < 3:
        return False

    def _orient(a: list[float], b: list[float], c: list[float]) -> float:
        return (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])

    for i in range(n):
        a, b = pts[i], pts[(i + 1) % n]
        for j in range(i + 2, n):
            if i == 0 and j == n - 1:
                continue
            c, d = pts[j], pts[(j + 1) % n]
            if (
                _orient(a, b, c) * _orient(a, b, d) < -1e-6
                and _orient(c, d, a) * _orient(c, d, b) < -1e-6
            ):
                return False
    return True


def _convex_hull_ccw(pts: list[list[float]]) -> list[list[float]]:
    uniq = sorted({(round(p[0], 2), round(p[1], 2)) for p in pts})
    if len(uniq) < 3:
        return [[p[0], p[1]] for p in uniq]

    def cross(o: tuple[float, float], a: tuple[float, float], b: tuple[float, float]) -> float:
        return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])

    lower: list[tuple[float, float]] = []
    for p in uniq:
        while len(lower) >= 2 and cross(lower[-2], lower[-1], p) <= 0:
            lower.pop()
        lower.append(p)
    upper: list[tuple[float, float]] = []
    for p in reversed(uniq):
        while len(upper) >= 2 and cross(upper[-2], upper[-1], p) <= 0:
            upper.pop()
        upper.append(p)
    hull = lower[:-1] + upper[:-1]
    return [[round(p[0], 2), round(p[1], 2)] for p in hull]


def _rdp_simplify_closed(pts: list[tuple[float, float]], eps: float) -> list[tuple[float, float]]:
    if len(pts) <= 4:
        return pts

    def _perp_dist(p: tuple[float, float], a: tuple[float, float], b: tuple[float, float]) -> float:
        dx, dy = b[0] - a[0], b[1] - a[1]
        l2 = dx * dx + dy * dy
        if l2 < 1e-10:
            return math.hypot(p[0] - a[0], p[1] - a[1])
        t = max(0.0, min(1.0, ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / l2))
        return math.hypot(p[0] - (a[0] + t * dx), p[1] - (a[1] + t * dy))

    def _rdp(seq: list[tuple[float, float]]) -> list[tuple[float, float]]:
        if len(seq) <= 2:
            return seq
        a, b = seq[0], seq[-1]
        best_i, best_d = 0, -1.0
        for idx in range(1, len(seq) - 1):
            d = _perp_dist(seq[idx], a, b)
            if d > best_d:
                best_d = d
                best_i = idx
        if best_d > eps:
            left = _rdp(seq[: best_i + 1])
            right = _rdp(seq[best_i:])
            return left[:-1] + right
        return [a, b]

    # Split closed ring at two farthest points to keep simplification symmetric
    n = len(pts)
    i0 = 0
    best_j, best_d2 = n // 2, -1.0
    for j in range(1, n):
        d2 = (pts[j][0] - pts[i0][0]) ** 2 + (pts[j][1] - pts[i0][1]) ** 2
        if d2 > best_d2:
            best_d2 = d2
            best_j = j
    arc1 = _rdp(pts[: best_j + 1])
    arc2 = _rdp(pts[best_j:] + [pts[0]])
    merged = arc1[:-1] + arc2[:-1]
    return merged if len(merged) >= 3 else pts[:3]


def _extract_outer_contour_grid(comp_cells: list[tuple[int, int]]) -> list[tuple[float, float]]:
    """Extract outer boundary loop (in grid-vertex coordinates) of a connected component."""
    cell_set = set(comp_cells)
    # Emit CCW directed boundary edges around filled cells in (col=x, row=y) space
    adj: dict[tuple[int, int], list[tuple[int, int]]] = {}
    for r, c in cell_set:
        # Top edge (r-1 empty): (c+1, r) -> (c, r)
        if (r - 1, c) not in cell_set:
            adj.setdefault((c + 1, r), []).append((c, r))
        # Bottom edge (r+1 empty): (c, r+1) -> (c+1, r+1)
        if (r + 1, c) not in cell_set:
            adj.setdefault((c, r + 1), []).append((c + 1, r + 1))
        # Left edge (c-1 empty): (c, r) -> (c, r+1)
        if (r, c - 1) not in cell_set:
            adj.setdefault((c, r), []).append((c, r + 1))
        # Right edge (c+1 empty): (c+1, r+1) -> (c+1, r)
        if (r, c + 1) not in cell_set:
            adj.setdefault((c + 1, r + 1), []).append((c + 1, r))

    used_edges: set[tuple[tuple[int, int], tuple[int, int]]] = set()
    best_loop: list[tuple[float, float]] = []
    best_area = 0.0

    for start_u, nbrs in adj.items():
        for first_v in nbrs:
            if (start_u, first_v) in used_edges:
                continue
            loop = [start_u]
            prev_u, cur_v = start_u, first_v
            used_edges.add((prev_u, cur_v))
            guard = 0
            while cur_v != start_u and guard < 20000:
                guard += 1
                loop.append(cur_v)
                cands = [w for w in adj.get(cur_v, []) if (cur_v, w) not in used_edges]
                if not cands:
                    break
                if len(cands) == 1:
                    nxt = cands[0]
                else:
                    # Prefer right-most turn so outer loop stays non-crossing at pinch corners
                    dx0, dy0 = cur_v[0] - prev_u[0], cur_v[1] - prev_u[1]
                    def _turn_score(w: tuple[int, int]) -> float:
                        dx1, dy1 = w[0] - cur_v[0], w[1] - cur_v[1]
                        return math.atan2(dx0 * dy1 - dy0 * dx1, dx0 * dx1 + dy0 * dy1)
                    nxt = max(cands, key=_turn_score)
                used_edges.add((cur_v, nxt))
                prev_u, cur_v = cur_v, nxt
            if len(loop) >= 4 and cur_v == start_u:
                # Collapse strictly collinear vertices
                clean: list[tuple[float, float]] = []
                m = len(loop)
                for idx in range(m):
                    pa = loop[(idx - 1) % m]
                    pb = loop[idx]
                    pc = loop[(idx + 1) % m]
                    if (pb[0] - pa[0]) * (pc[1] - pb[1]) != (pb[1] - pa[1]) * (pc[0] - pb[0]):
                        clean.append((float(pb[0]), float(pb[1])))
                area = abs(_poly_signed_area(clean))
                if area > best_area and len(clean) >= 3:
                    best_area = area
                    best_loop = clean

    return best_loop


def _points_in_poly_batch(xs: np.ndarray, zs: np.ndarray, poly_xz: list[list[float]]) -> np.ndarray:
    """Vectorized ray-casting point-in-polygon check for 1D arrays xs, zs."""
    n = len(poly_xz)
    if n < 3:
        return np.zeros(len(xs), dtype=bool)
    px = np.array([float(p[0]) for p in poly_xz], dtype=np.float64)
    pz = np.array([float(p[1]) for p in poly_xz], dtype=np.float64)
    min_x, max_x = float(px.min()), float(px.max())
    min_z, max_z = float(pz.min()), float(pz.max())
    cand = (xs >= min_x) & (xs <= max_x) & (zs >= min_z) & (zs <= max_z)
    inside = np.zeros(len(xs), dtype=bool)
    idx = np.where(cand)[0]
    if len(idx) == 0:
        return inside
    qx = xs[idx]
    qz = zs[idx]
    hit = np.zeros(len(idx), dtype=bool)
    j = n - 1
    for i in range(n):
        yi, yj = pz[i], pz[j]
        xi, xj = px[i], px[j]
        cond = (yi > qz) != (yj > qz)
        x_int = (xj - xi) * (qz - yi) / ((yj - yi) + 1e-12) + xi
        hit ^= cond & (qx < x_int)
        j = i
    inside[idx] = hit
    return inside


def _box_mean_2d(arr: np.ndarray, radius: int) -> np.ndarray:
    """Fast pure-NumPy 2D box filter using summed-area table."""
    h, w = arr.shape
    pad = np.pad(arr, ((radius, radius), (radius, radius)), mode="edge")
    cs = np.cumsum(np.cumsum(pad, axis=0), axis=1)
    cs = np.pad(cs, ((1, 0), (1, 0)), mode="constant", constant_values=0.0)
    k = 2 * radius + 1
    out = (
        cs[k : k + h, k : k + w]
        - cs[0:h, k : k + w]
        - cs[k : k + h, 0:w]
        + cs[0:h, 0:w]
    ) / float(k * k)
    return out


def _sample_dem_slope_pct(
    poly_xz: list[list[float]], real_geo: dict[str, Any]
) -> float:
    """Estimate maximum DEM ground slope (%) across a polygon using real_geo dem_grid."""
    dem_g = real_geo.get("dem_grid") or {}
    rows = dem_g.get("rows_s_to_n") or []
    bb = real_geo.get("bbox_metric_xz") or {}
    if not rows or not bb:
        return 1.0
    nz = len(rows)
    nx = len(rows[0]) if nz > 0 else 0
    if nx < 2 or nz < 2:
        return 1.0
    x_min, x_max = float(bb["x_min"]), float(bb["x_max"])
    z_min, z_max = float(bb["z_min"]), float(bb["z_max"])

    def sample_h(x: float, z: float) -> float:
        fx = max(0.0, min(1.0, (x - x_min) / max(1e-4, x_max - x_min))) * (nx - 1)
        fz = max(0.0, min(1.0, (z_max - z) / max(1e-4, z_max - z_min))) * (nz - 1)
        ix0 = max(0, min(nx - 2, int(math.floor(fx))))
        iz0 = max(0, min(nz - 2, int(math.floor(fz))))
        tx, tz = fx - ix0, fz - iz0
        v00 = float(rows[iz0][ix0])
        v10 = float(rows[iz0][ix0 + 1])
        v01 = float(rows[iz0 + 1][ix0])
        v11 = float(rows[iz0 + 1][ix0 + 1])
        return (v00 * (1 - tx) + v10 * tx) * (1 - tz) + (v01 * (1 - tx) + v11 * tx) * tz

    hs = [sample_h(p[0], p[1]) for p in poly_xz]
    xs = [p[0] for p in poly_xz]
    zs = [p[1] for p in poly_xz]
    span = max(8.0, math.hypot(max(xs) - min(xs), max(zs) - min(zs)))
    return round(abs(max(hs) - min(hs)) / span * 100.0, 2)


# ---------------------------------------------------------------------------
# Main Classification & Visual Preview Pipeline
# ---------------------------------------------------------------------------

def classify_ground_surfaces(
    sat_img: Image.Image,
    sat_meta: dict[str, Any],
    real_geo: dict[str, Any],
    out_json_path: str,
    out_preview_png: str,
    cell_m: float = 4.0,
    road_half_width_m: float = 12.0,
    setback_outer_m: float = 68.0,
    terrain_outer_m: float = 155.0,
) -> dict[str, Any]:
    """Classify z18 satellite pixels + OSM landuse into v0.2.4 paved_lots & terrain_zones."""
    orig_gps = real_geo.get("origin_gps") or {}
    orig_lat = float(orig_gps.get("lat", 10.8794))
    orig_lon = float(orig_gps.get("lon", 106.8143))

    mainline = real_geo.get("mainline") or []
    pts_xz, s_arr, _y_arr = build_polyline_arrays(mainline)
    if len(pts_xz) < 2:
        raise ValueError("Mainline has < 2 points for ground surface classification.")

    res_pts, res_s, res_rights = _resample_polyline(pts_xz, s_arr, step_m=cell_m)
    s0, s1 = float(res_s[0]), float(res_s[-1])
    n_cols = len(res_pts)

    lat_vals = np.arange(-terrain_outer_m, terrain_outer_m + 0.5 * cell_m, cell_m, dtype=np.float64)
    n_rows = len(lat_vals)

    # Compute world XZ coordinates [n_rows, n_cols] of every corridor grid cell center
    grid_x = res_pts[None, :, 0] + res_rights[None, :, 0] * lat_vals[:, None]
    grid_z = res_pts[None, :, 1] + res_rights[None, :, 1] * lat_vals[:, None]
    flat_x = grid_x.ravel()
    flat_z = grid_z.ravel()

    # Precompute pixel-level spectral & texture features on z18 RGB image
    rgb = np.asarray(sat_img.convert("RGB"), dtype=np.float32) / 255.0
    img_h, img_w = rgb.shape[:2]
    R_img, G_img, B_img = rgb[:, :, 0], rgb[:, :, 1], rgb[:, :, 2]
    lum_img = 0.299 * R_img + 0.587 * G_img + 0.114 * B_img
    # Local 5x5 std deviation of luminance for canopy/gravel vs smooth concrete/asphalt
    mean_lum = _box_mean_2d(lum_img, 2)
    mean_lum2 = _box_mean_2d(lum_img * lum_img, 2)
    std_img = np.sqrt(np.maximum(0.0, mean_lum2 - mean_lum * mean_lum))
    # Smooth RGB with 3x3 box filter so sampled cell centers suppress 1px cars/noise
    R_sm = _box_mean_2d(R_img, 1)
    G_sm = _box_mean_2d(G_img, 1)
    B_sm = _box_mean_2d(B_img, 1)

    # Map every grid cell (flat_x, flat_z) -> z18 pixel (px, py)
    r_earth = 6378137.0
    cos_lat = math.cos(math.radians(orig_lat))
    lats_flat = orig_lat + (-flat_z / r_earth) * (180.0 / math.pi)
    lons_flat = orig_lon + (flat_x / (r_earth * cos_lat)) * (180.0 / math.pi)

    z_zoom = int(sat_meta["zoom"])
    n_tiles = 2.0 ** z_zoom
    fx_flat = (lons_flat + 180.0) / 360.0 * n_tiles
    lat_rad_flat = np.radians(np.clip(lats_flat, -85.0, 85.0))
    fy_flat = (1.0 - np.arcsinh(np.tan(lat_rad_flat)) / math.pi) * 0.5 * n_tiles
    x0_t, x1_t = float(sat_meta["x0_tile"]), float(sat_meta["x1_tile"])
    y0_t, y1_t = float(sat_meta["y0_tile"]), float(sat_meta["y1_tile"])
    px_f = (fx_flat - x0_t) / max(1e-9, x1_t - x0_t) * img_w
    py_f = (fy_flat - y0_t) / max(1e-9, y1_t - y0_t) * img_h
    in_img = (px_f >= 0) & (px_f < img_w - 1) & (py_f >= 0) & (py_f < img_h - 1)
    px_i = np.clip(np.round(px_f).astype(np.int32), 0, img_w - 1)
    py_i = np.clip(np.round(py_f).astype(np.int32), 0, img_h - 1)

    r_v = R_sm[py_i, px_i].reshape(n_rows, n_cols)
    g_v = G_sm[py_i, px_i].reshape(n_rows, n_cols)
    b_v = B_sm[py_i, px_i].reshape(n_rows, n_cols)
    lum = lum_img[py_i, px_i].reshape(n_rows, n_cols)
    tex_std = std_img[py_i, px_i].reshape(n_rows, n_cols)
    valid_mask = in_img.reshape(n_rows, n_cols)

    # Self-calibrate Esri mosaic color cast using mainline asphalt road centerline (|lat| <= 6m)
    abs_lat_2d = np.abs(lat_vals)[:, None] * np.ones((1, n_cols), dtype=np.float64)
    rd_ref_mask = valid_mask & (abs_lat_2d <= 6.0)
    wb_gains = [1.0, 1.0, 1.0]
    if int(np.sum(rd_ref_mask)) >= 20:
        med_r = max(0.08, float(np.median(r_v[rd_ref_mask])))
        med_g = max(0.08, float(np.median(g_v[rd_ref_mask])))
        med_b = max(0.08, float(np.median(b_v[rd_ref_mask])))
        med_avg = (med_r + med_g + med_b) / 3.0
        g_r = max(0.75, min(1.35, med_avg / med_r))
        g_g = max(0.75, min(1.35, med_avg / med_g))
        g_b = max(0.75, min(1.35, med_avg / med_b))
        wb_gains = [round(g_r, 3), round(g_g, 3), round(g_b, 3)]
        r_wb = np.clip(r_v * g_r, 0.0, 1.0)
        g_wb = np.clip(g_v * g_g, 0.0, 1.0)
        b_wb = np.clip(b_v * g_b, 0.0, 1.0)
    else:
        r_wb, g_wb, b_wb = r_v, g_v, b_v

    lum_wb = 0.299 * r_wb + 0.587 * g_wb + 0.114 * b_wb
    cmax = np.maximum(np.maximum(r_wb, g_wb), b_wb)
    cmin = np.minimum(np.minimum(r_wb, g_wb), b_wb)
    sat = np.where(cmax > 1e-4, (cmax - cmin) / np.maximum(cmax, 1e-4), 0.0)
    exg = 2.0 * g_wb - r_wb - b_wb

    # Build exclusion masks: buildings (OBB + 0.5m pad) & major side roads
    bldg_mask = np.zeros(len(flat_x), dtype=bool)
    buildings = (real_geo.get("building_footprints") or {}).get("buildings") or []
    for b in buildings:
        cx, cz = float(b["cx"]), float(b["cz"])
        hl = float(b["length_m"]) * 0.5 + 0.6
        hw = float(b["width_m"]) * 0.5 + 0.6
        rad = math.hypot(hl, hw)
        dx = flat_x - cx
        dz = flat_z - cz
        cand = (np.abs(dx) <= rad) & (np.abs(dz) <= rad)
        idx = np.where(cand)[0]
        if len(idx) == 0:
            continue
        c, s = math.cos(-float(b["yaw_rad"])), math.sin(-float(b["yaw_rad"]))
        lx = dx[idx] * c - dz[idx] * s
        lz = dx[idx] * s + dz[idx] * c
        hit = (np.abs(lx) <= hl) & (np.abs(lz) <= hw)
        bldg_mask[idx[hit]] = True
    bldg_mask_2d = bldg_mask.reshape(n_rows, n_cols)

    # Mask major arterial/collector side-road strips tightly so paved_lots don't overlap drivable lanes
    road_mask = np.zeros(len(flat_x), dtype=bool)
    for sr in real_geo.get("side_roads_full") or []:
        if sr.get("scenic_kind") not in ("arterial_4lane", "collector_asphalt"):
            continue
        sr_hw = 4.6 if sr.get("scenic_kind") == "arterial_4lane" else 3.4
        spts = sr.get("points_xz") or []
        for k in range(len(spts) - 1):
            ax, az = float(spts[k][0]), float(spts[k][1])
            bx, bz = float(spts[k + 1][0]), float(spts[k + 1][1])
            min_x, max_x = min(ax, bx) - sr_hw, max(ax, bx) + sr_hw
            min_z, max_z = min(az, bz) - sr_hw, max(az, bz) + sr_hw
            cand = (flat_x >= min_x) & (flat_x <= max_x) & (flat_z >= min_z) & (flat_z <= max_z)
            idx = np.where(cand)[0]
            if len(idx) == 0:
                continue
            abx, abz = bx - ax, bz - az
            l2 = max(1e-6, abx * abx + abz * abz)
            t = np.clip(((flat_x[idx] - ax) * abx + (flat_z[idx] - az) * abz) / l2, 0.0, 1.0)
            ex = flat_x[idx] - (ax + abx * t)
            ez = flat_z[idx] - (az + abz * t)
            road_mask[idx[(ex * ex + ez * ez) <= sr_hw * sr_hw]] = True
    road_mask_2d = road_mask.reshape(n_rows, n_cols)

    # OSM landuse & water prior masks
    osm_water = np.zeros(len(flat_x), dtype=bool)
    osm_orchard = np.zeros(len(flat_x), dtype=bool)
    osm_grass = np.zeros(len(flat_x), dtype=bool)
    osm_industrial = np.zeros(len(flat_x), dtype=bool)

    for wf in real_geo.get("water_features") or []:
        poly = wf.get("xz") or []
        if len(poly) >= 3:
            osm_water |= _points_in_poly_batch(flat_x, flat_z, poly)

    for lf in real_geo.get("landuse_features") or []:
        poly = lf.get("polygon_xz") or []
        if len(poly) < 3:
            continue
        raw_k = str(lf.get("raw_kind", "")).lower()
        if raw_k in ("water", "wetland", "basin", "reservoir"):
            osm_water |= _points_in_poly_batch(flat_x, flat_z, poly)
        elif raw_k in ("wood", "forest", "orchard", "scrub", "tree_row"):
            osm_orchard |= _points_in_poly_batch(flat_x, flat_z, poly)
        elif raw_k in ("grass", "grassland", "meadow", "farmland", "park", "recreation_ground"):
            osm_grass |= _points_in_poly_batch(flat_x, flat_z, poly)
        elif raw_k in ("industrial", "commercial", "retail", "port", "depot"):
            osm_industrial |= _points_in_poly_batch(flat_x, flat_z, poly)

    osm_water_2d = osm_water.reshape(n_rows, n_cols)
    osm_orchard_2d = osm_orchard.reshape(n_rows, n_cols)
    osm_grass_2d = osm_grass.reshape(n_rows, n_cols)
    osm_ind_2d = osm_industrial.reshape(n_rows, n_cols)

    # --- 1. Pixel-level Terrain Classification (calibrated white-balanced RGB + OSM) ---
    # Labels: 0=none/urban, 1=water, 2=orchard, 3=grass, 4=red_soil
    terr_cls = np.zeros((n_rows, n_cols), dtype=np.uint8)
    terr_conf = np.zeros((n_rows, n_cols), dtype=np.float32)

    is_water = osm_water_2d | (
        valid_mask & (exg < 0.01) & (b_wb >= r_wb * 1.04) & (lum_wb < 0.30) & (tex_std < 0.038)
    )
    # Require genuine green excess ABOVE white-balanced neutral grey (ExG > 0.048 & G > R * 1.06)
    is_veg_px = valid_mask & (exg > 0.048) & (g_wb > r_wb * 1.06) & (g_wb > 0.10) & (lum_wb < 0.62)
    # OSM green polygons boost vegetation where pixels are NOT clearly bright/neutral concrete or asphalt
    not_clearly_paved = ~((sat < 0.16) & (exg < 0.025) & (lum_wb >= 0.24))
    is_orchard = (osm_orchard_2d & not_clearly_paved & (~bldg_mask_2d)) | (
        is_veg_px & ((lum_wb < 0.34) | (tex_std > 0.042) | (exg > 0.095))
    )
    is_grass = (osm_grass_2d & not_clearly_paved & (~bldg_mask_2d) & (~is_orchard)) | (
        is_veg_px & (~is_orchard)
    )
    is_red_soil = (
        valid_mask
        & (~is_water)
        & (~is_orchard)
        & (~is_grass)
        & (~bldg_mask_2d)
        & (r_wb > g_wb * 1.15)
        & (r_wb > b_wb * 1.32)
        & (sat >= 0.24)
        & (sat <= 0.72)
        & (lum_wb >= 0.18)
        & (lum_wb <= 0.64)
        & (tex_std >= 0.024)
    )

    free_terr = valid_mask & (abs_lat_2d >= road_half_width_m) & (~bldg_mask_2d) & (~road_mask_2d)
    terr_cls[free_terr & is_red_soil] = 4
    terr_conf[free_terr & is_red_soil] = 0.74
    terr_cls[free_terr & is_grass] = 3
    terr_conf[free_terr & is_grass] = np.where(osm_grass_2d[free_terr & is_grass], 0.88, 0.78)
    terr_cls[free_terr & is_orchard] = 2
    terr_conf[free_terr & is_orchard] = np.where(osm_orchard_2d[free_terr & is_orchard], 0.92, 0.82)
    terr_cls[free_terr & is_water] = 1
    terr_conf[free_terr & is_water] = np.where(osm_water_2d[free_terr & is_water], 0.96, 0.80)

    # --- 2. Setback Paved Lot Classification (12m <= |lat| <= 40m, outside buildings & side roads) ---
    # Labels: 0=none, 1=concrete_forecourt, 2=brick_apron, 3=asphalt_yard
    lot_cls = np.zeros((n_rows, n_cols), dtype=np.uint8)
    lot_conf = np.zeros((n_rows, n_cols), dtype=np.float32)

    in_setback = (
        valid_mask
        & (abs_lat_2d >= road_half_width_m)
        & (abs_lat_2d <= setback_outer_m)
        & (~bldg_mask_2d)
        & (~road_mask_2d)
        & (terr_cls == 0)
    )

    is_asphalt = in_setback & (sat < 0.26) & (lum_wb >= 0.14) & (lum_wb < 0.40) & (exg < 0.048)
    is_brick = (
        in_setback
        & (~is_asphalt)
        & (r_wb > g_wb * 1.05)
        & (r_wb > b_wb * 1.12)
        & (sat >= 0.16)
        & (sat <= 0.46)
        & (lum_wb >= 0.32)
        & (lum_wb <= 0.78)
        & (tex_std < 0.12)
    )
    is_concrete = (
        in_setback
        & (~is_asphalt)
        & (~is_brick)
        & (sat < 0.32)
        & (lum_wb >= 0.40)
        & (lum_wb <= 0.96)
        & (exg < 0.052)
    )

    lot_cls[is_concrete] = 1
    lot_conf[is_concrete] = np.clip(0.88 - sat[is_concrete] * 0.9 - tex_std[is_concrete] * 1.1, 0.58, 0.94)
    lot_cls[is_brick] = 2
    lot_conf[is_brick] = np.clip(0.83 - np.abs(sat[is_brick] - 0.25) * 0.8, 0.56, 0.90)
    lot_cls[is_asphalt] = 3
    lot_conf[is_asphalt] = np.clip(0.88 - sat[is_asphalt] * 1.0, 0.60, 0.93)

    # Pure-NumPy 3x3 domain-aware morphological smoothing (buildings/roads never erode adjacent forecourts!)
    def _smooth_labels(lbl: np.ndarray, domain_mask: np.ndarray, n_classes: int) -> np.ndarray:
        padded = np.pad(lbl, 1, mode="constant", constant_values=0)
        dom_pad = np.pad(domain_mask, 1, mode="constant", constant_values=False)
        counts = np.zeros((n_classes + 1, lbl.shape[0], lbl.shape[1]), dtype=np.int32)
        for dr_i in (-1, 0, 1):
            for dc_i in (-1, 0, 1):
                sl = padded[1 + dr_i : 1 + dr_i + lbl.shape[0], 1 + dc_i : 1 + dc_i + lbl.shape[1]]
                dm = dom_pad[1 + dr_i : 1 + dr_i + lbl.shape[0], 1 + dc_i : 1 + dc_i + lbl.shape[1]]
                counts[0] += dm & (sl == 0)
                for cls_id in range(1, n_classes + 1):
                    counts[cls_id] += dm & (sl == cls_id)
        out = np.argmax(counts, axis=0).astype(np.uint8)
        out[~domain_mask] = 0
        return out

    lot_cls = _smooth_labels(lot_cls, in_setback, 3)
    terr_cls = _smooth_labels(terr_cls, free_terr, 4)

    # Helper to convert grid vertex (col_v, row_v) to metric (x, z)
    def _grid_vertex_to_xz(col_v: float, row_v: float) -> list[float]:
        # Vertex sits on cell corners offset by -0.5 cells from cell centers
        c_f = max(0.0, min(float(n_cols - 1), col_v - 0.5))
        r_f = max(0.0, min(float(n_rows - 1), row_v - 0.5))
        c0 = int(math.floor(c_f))
        c1 = min(n_cols - 1, c0 + 1)
        ct = c_f - c0
        cx = float(res_pts[c0, 0]) * (1.0 - ct) + float(res_pts[c1, 0]) * ct
        cz = float(res_pts[c0, 1]) * (1.0 - ct) + float(res_pts[c1, 1]) * ct
        rx = float(res_rights[c0, 0]) * (1.0 - ct) + float(res_rights[c1, 0]) * ct
        rz = float(res_rights[c0, 1]) * (1.0 - ct) + float(res_rights[c1, 1]) * ct
        nl = max(1e-6, math.hypot(rx, rz))
        rx, rz = rx / nl, rz / nl
        lat_v = -terrain_outer_m + r_f * cell_m
        return [round(cx + rx * lat_v, 2), round(cz + rz * lat_v, 2)]

    def _extract_components(
        lbl_grid: np.ndarray,
        conf_grid: np.ndarray,
        class_names: dict[int, str],
        min_cells: int,
        split_sides: bool,
    ) -> list[dict[str, Any]]:
        visited = np.zeros_like(lbl_grid, dtype=bool)
        mid_row = int(np.argmin(np.abs(lat_vals)))
        results: list[dict[str, Any]] = []

        for r in range(n_rows):
            for c in range(n_cols):
                cls_id = int(lbl_grid[r, c])
                if cls_id == 0 or visited[r, c]:
                    continue
                side_sign = -1 if lat_vals[r] < 0 else 1
                q: deque[tuple[int, int]] = deque([(r, c)])
                visited[r, c] = True
                cells: list[tuple[int, int]] = []
                while q:
                    cr, cc = q.popleft()
                    cells.append((cr, cc))
                    for nr, nc in ((cr - 1, cc), (cr + 1, cc), (cr, cc - 1), (cr, cc + 1)):
                        if 0 <= nr < n_rows and 0 <= nc < n_cols and not visited[nr, nc]:
                            if int(lbl_grid[nr, nc]) != cls_id:
                                continue
                            if split_sides and ((lat_vals[nr] < 0) != (side_sign < 0)):
                                continue
                            visited[nr, nc] = True
                            q.append((nr, nc))

                if len(cells) < min_cells:
                    continue
                contour_g = _extract_outer_contour_grid(cells)
                if len(contour_g) < 3:
                    continue
                simp_g = _rdp_simplify_closed(contour_g, eps=0.75)
                poly_xz = [_grid_vertex_to_xz(u, v) for u, v in simp_g]
                # Ensure strictly simple CCW polygon (v0.2.4 UrbanGroundLotMesher safe)
                if _poly_signed_area(poly_xz) < 0.0:
                    poly_xz.reverse()
                if not _is_simple_polygon(poly_xz) or abs(_poly_signed_area(poly_xz)) < 25.0:
                    poly_xz = _convex_hull_ccw(poly_xz)
                area_m2 = abs(_poly_signed_area(poly_xz))
                if len(poly_xz) < 3 or area_m2 < 40.0:
                    continue

                rs = [p[0] for p in cells]
                cs = [p[1] for p in cells]
                mean_s = float(np.mean(res_s[cs]))
                mean_lat = float(np.mean(lat_vals[rs]))
                has_l = any(lat_vals[ri] < 0 for ri in rs)
                has_r = any(lat_vals[ri] >= 0 for ri in rs)
                side_str = "left" if (has_l and not has_r) else ("right" if (has_r and not has_l) else "both")
                c_vals = [float(conf_grid[ri, ci]) for ri, ci in cells if conf_grid[ri, ci] > 0]
                conf = round(float(np.mean(c_vals)) if c_vals else 0.72, 2)
                ind_frac = float(np.mean([1.0 if osm_ind_2d[ri, ci] else 0.0 for ri, ci in cells]))

                results.append({
                    "kind": class_names[cls_id],
                    "poly_xz": poly_xz,
                    "area_m2": round(area_m2, 1),
                    "s_m": round(mean_s, 1),
                    "lat_m": round(mean_lat, 1),
                    "side": side_str,
                    "confidence": conf,
                    "industrial_frac": ind_frac,
                })
        return results

    lot_raw = _extract_components(
        lot_cls,
        lot_conf,
        {1: "concrete_forecourt", 2: "brick_apron", 3: "asphalt_yard"},
        min_cells=3,
        split_sides=True,
    )
    lot_raw.sort(key=lambda it: (it["s_m"], it["side"]))

    paved_lots: list[dict[str, Any]] = []
    for idx, item in enumerate(lot_raw, start=1):
        slope_pct = _sample_dem_slope_pct(item["poly_xz"], real_geo)
        # Explicit v0.2.4 boolean flat_terrace: true for larger low-slope industrial/asphalt/concrete yards
        is_flat = bool(
            item["area_m2"] >= 180.0
            and slope_pct <= 3.5
            and (item["kind"] in ("asphalt_yard", "concrete_forecourt") or item["industrial_frac"] >= 0.35)
        )
        marking = "parking_bays" if (item["kind"] == "asphalt_yard" and item["area_m2"] >= 320.0) else (
            "curb_border" if item["kind"] == "brick_apron" else "none"
        )
        s_tag = "L" if item["side"] == "left" else "R"
        paved_lots.append({
            "id": f"prop_lot_{s_tag}_{idx:03d}",
            "kind": item["kind"],
            "flat_terrace": is_flat,
            "marking": marking,
            "points_xz": item["poly_xz"],
            "confidence": item["confidence"],
            "s_m": item["s_m"],
            "side": item["side"],
            "area_m2": item["area_m2"],
            "est_dem_slope_pct": slope_pct,
        })

    terr_raw = _extract_components(
        terr_cls,
        terr_conf,
        {1: "water", 2: "orchard", 3: "grass", 4: "red_soil"},
        min_cells=10,
        split_sides=False,
    )
    terr_raw.sort(key=lambda it: (it["s_m"], -it["area_m2"]))

    terrain_zones: list[dict[str, Any]] = []
    for idx, item in enumerate(terr_raw, start=1):
        kind = item["kind"]
        lu_grp = "water" if kind == "water" else ("green" if kind in ("grass", "orchard") else "soil")
        terrain_zones.append({
            "id": f"prop_tz_{kind}_{idx:03d}",
            "kind": kind,
            "landuse_group": lu_grp,
            "polygon_xz": item["poly_xz"],
            "confidence": item["confidence"],
            "s_m": item["s_m"],
            "side": item["side"],
            "area_m2": item["area_m2"],
        })

    # Summary counts
    lot_by_kind: dict[str, int] = {"concrete_forecourt": 0, "brick_apron": 0, "asphalt_yard": 0}
    flat_cnt = 0
    for pl in paved_lots:
        lot_by_kind[pl["kind"]] = lot_by_kind.get(pl["kind"], 0) + 1
        if pl["flat_terrace"]:
            flat_cnt += 1
    tz_by_kind: dict[str, int] = {"red_soil": 0, "grass": 0, "orchard": 0, "water": 0}
    for tz in terrain_zones:
        tz_by_kind[tz["kind"]] = tz_by_kind.get(tz["kind"], 0) + 1

    payload = {
        "schema_version": 2,
        "segment_id": str(real_geo.get("segment_id", "")),
        "origin_gps": {"lat": orig_lat, "lon": orig_lon},
        "classifier_params": {
            "cell_m": cell_m,
            "road_half_width_m": road_half_width_m,
            "setback_outer_m": setback_outer_m,
            "terrain_outer_m": terrain_outer_m,
            "satellite_zoom": int(sat_meta.get("zoom", 18)),
            "road_auto_wb_gains_rgb": wb_gains,
        },
        "summary": {
            "paved_lots_total": len(paved_lots),
            "paved_lots_by_kind": lot_by_kind,
            "paved_lots_flat_terrace": flat_cnt,
            "paved_lots_conforming": len(paved_lots) - flat_cnt,
            "terrain_zones_total": len(terrain_zones),
            "terrain_zones_by_kind": tz_by_kind,
        },
        "paved_lots": paved_lots,
        "terrain_zones": terrain_zones,
    }

    os.makedirs(os.path.dirname(out_json_path), exist_ok=True)
    with open(out_json_path, "w", encoding="utf-8") as f:
        json.dump(payload, f, indent=2, ensure_ascii=False)

    # Render crisp visual preview PNG
    preview_meta = _render_surface_preview(
        sat_img, sat_meta, real_geo, payload, out_preview_png
    )
    payload["preview"] = preview_meta
    return payload


def _render_surface_preview(
    sat_img: Image.Image,
    sat_meta: dict[str, Any],
    real_geo: dict[str, Any],
    proposals: dict[str, Any],
    out_path: str,
    target_width_px: int = 2000,
) -> dict[str, Any]:
    orig_gps = real_geo.get("origin_gps") or {}
    orig_lat = float(orig_gps.get("lat", 10.8794))
    orig_lon = float(orig_gps.get("lon", 106.8143))

    base_w, base_h = sat_img.size
    scale = min(1.25, max(0.55, float(target_width_px) / max(1, base_w)))
    map_w = int(round(base_w * scale))
    map_h = int(round(base_h * scale))
    map_rgb = sat_img.resize((map_w, map_h), Image.Resampling.LANCZOS)

    canvas = map_rgb.convert("RGBA")
    ov = Image.new("RGBA", (map_w, map_h), (0, 0, 0, 0))
    dr = ImageDraw.Draw(ov, "RGBA")

    def to_px(xm: float, zm: float) -> tuple[float, float]:
        return metric_to_img_px(xm, zm, orig_lat, orig_lon, sat_meta, map_w, map_h)

    # 1. Terrain zones (translucent fill + subtle border)
    tz_styles = {
        "red_soil": ((215, 92, 48, 95), (255, 138, 85, 220)),
        "grass": ((110, 225, 85, 85), (160, 255, 125, 215)),
        "orchard": ((26, 155, 72, 105), (70, 225, 125, 225)),
        "water": ((40, 145, 250, 125), (115, 205, 255, 240)),
    }
    for tz in proposals.get("terrain_zones", []):
        ppx = [to_px(float(p[0]), float(p[1])) for p in tz.get("polygon_xz", [])]
        if len(ppx) < 3:
            continue
        fill_c, out_c = tz_styles.get(tz.get("kind", "grass"), ((120, 200, 120, 80), (180, 255, 180, 200)))
        dr.polygon(ppx, fill=fill_c, outline=out_c)

    # 2. Paved lots in setback band (+-12..40 m)
    lot_styles = {
        "concrete_forecourt": ((215, 232, 245, 125), (235, 248, 255, 245)),
        "brick_apron": ((245, 145, 90, 130), (255, 195, 135, 248)),
        "asphalt_yard": ((95, 125, 185, 135), (155, 195, 255, 248)),
    }
    for pl in proposals.get("paved_lots", []):
        ppx = [to_px(float(p[0]), float(p[1])) for p in pl.get("points_xz", [])]
        if len(ppx) < 3:
            continue
        fill_c, out_c = lot_styles.get(pl.get("kind", "concrete_forecourt"), ((215, 230, 245, 120), (255, 255, 255, 240)))
        dr.polygon(ppx, fill=fill_c)
        if pl.get("flat_terrace"):
            dr.line(ppx + [ppx[0]], fill=(255, 235, 65, 255), width=3)
        else:
            dr.line(ppx + [ppx[0]], fill=out_c, width=2)

    # 3. Overlay Belt 1 building outlines faintly so setbacks read clearly
    for b in (real_geo.get("building_footprints") or {}).get("buildings", []):
        if int(b.get("belt", 2)) != 1:
            continue
        ppx = [to_px(float(p[0]), float(p[1])) for p in b.get("polygon_xz", [])]
        if len(ppx) >= 3:
            dr.polygon(ppx, fill=(30, 32, 38, 95), outline=(255, 255, 255, 170))

    # 4. Mainline + +-40m setback guide
    pts_xz, s_arr, _y_arr = build_polyline_arrays(real_geo.get("mainline") or [])
    res_pts, _res_s, res_rights = _resample_polyline(pts_xz, s_arr, step_m=12.0)
    for sign in (-1.0, 1.0):
        b1_px = [to_px(float(p[0]), float(p[1])) for p in (res_pts + res_rights * (sign * 40.0))]
        if len(b1_px) >= 2:
            _draw_dashed_polyline(dr, b1_px, (255, 225, 55, 210), width=2, dash_px=8.0, gap_px=5.0)
    main_px = [to_px(float(p[0]), float(p[1])) for p in res_pts]
    if len(main_px) >= 2:
        dr.line(main_px, fill=(10, 12, 18, 220), width=7)
        dr.line(main_px, fill=(255, 165, 30, 255), width=3)

    composited = Image.alpha_composite(canvas, ov).convert("RGB")

    # Banner + Legend
    hdr_h = 80
    ftr_h = 96
    board = Image.new("RGBA", (map_w, hdr_h + map_h + ftr_h), (14, 18, 26, 255))
    board.paste(composited.convert("RGBA"), (0, hdr_h))
    bdr = ImageDraw.Draw(board, "RGBA")

    f_title = load_font(24, bold=True)
    f_sub = load_font(15, bold=False)
    f_leg = load_font(14, bold=True)

    sm = proposals["summary"]
    lk = sm["paved_lots_by_kind"]
    tk = sm["terrain_zones_by_kind"]
    seg_id = str(real_geo.get("segment_id", "segment")).upper()
    bdr.rectangle([0, 0, map_w, hdr_h], fill=(14, 19, 28, 255))
    bdr.line([(0, hdr_h - 2), (map_w, hdr_h - 2)], fill=(95, 205, 255, 255), width=3)
    bdr.text(
        (20, 10),
        strip_emojis(f"GROUND SURFACE PROPOSALS (V0.2.4 COMPATIBLE) - {seg_id}"),
        font=f_title,
        fill=(255, 255, 255, 255),
    )
    sb_outer = int(round(float((proposals.get("classifier_params") or {}).get("setback_outer_m", 68.0))))
    bdr.text(
        (20, 44),
        strip_emojis(
            f"Paved Lots (+-12..{sb_outer}m): {sm['paved_lots_total']} "
            f"(concrete={lk['concrete_forecourt']}, brick={lk['brick_apron']}, asphalt={lk['asphalt_yard']}; "
            f"flat_terrace={sm['paved_lots_flat_terrace']}, conforming={sm['paved_lots_conforming']})  |  "
            f"Terrain Zones: {sm['terrain_zones_total']} "
            f"(orchard={tk['orchard']}, grass={tk['grass']}, red_soil={tk['red_soil']}, water={tk['water']})"
        ),
        font=f_sub,
        fill=(205, 220, 235, 255),
    )

    fy0 = hdr_h + map_h
    bdr.rectangle([0, fy0, map_w, fy0 + ftr_h], fill=(14, 19, 28, 255))
    bdr.line([(0, fy0 + 1), (map_w, fy0 + 1)], fill=(65, 82, 105, 255), width=2)

    leg1 = [
        ((215, 232, 245, 255), "concrete_forecourt"),
        ((245, 145, 90, 255), "brick_apron"),
        ((95, 125, 185, 255), "asphalt_yard"),
        ((255, 235, 65, 255), "Yellow Border = flat_terrace:true"),
    ]
    leg2 = [
        ((26, 155, 72, 255), "orchard (dense canopy)"),
        ((110, 225, 85, 255), "grass (open green)"),
        ((215, 92, 48, 255), "red_soil (laterite)"),
        ((40, 145, 250, 255), "water"),
    ]
    for r_i, items in enumerate((leg1, leg2)):
        ly = fy0 + 16 + r_i * 40
        step = max(280, (map_w - 40) // len(items))
        for ci, (col, lbl) in enumerate(items):
            lx = 22 + ci * step
            bdr.rounded_rectangle(
                [lx, ly + 2, lx + 24, ly + 18], radius=3, fill=col, outline=(255, 255, 255, 190), width=1
            )
            bdr.text((lx + 32, ly), lbl, font=f_leg, fill=(235, 240, 248, 255))

    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    board.convert("RGB").save(out_path, optimize=True)
    return {
        "image_path": out_path,
        "width_px": board.width,
        "height_px": board.height,
    }
