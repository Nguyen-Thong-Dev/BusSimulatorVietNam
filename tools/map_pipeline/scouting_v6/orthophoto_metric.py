#!/usr/bin/env python3
"""Metric Orthophoto Overlay Renderer (ADR-0008 Rev 6.0).

Renders high-contrast cartographic overlays onto an Esri z18 orthophoto:
  - Mainline centerline + 50 m station tick marks & s_m labels
  - Corridor offset bands at +-20 m (cyan), +-40 m Belt 1 (yellow),
    +-95 m Belt 2 (orange), and +-150 m Belt 3 (magenta)
  - Full OSM side-roads/alleys color-coded by highway class
  - Belt 1 & Belt 2 building footprint polygons (solid outline for OSM,
    dashed outline + distinct tint for Overture/Microsoft) + yaw ticks
  - Crisp title banner, 100 m scale bar, North arrow, and legend (0 emojis)
"""

from __future__ import annotations

import math
import os
from typing import Any

import numpy as np
from PIL import Image, ImageDraw, ImageFont

from . import (
    REPO_ROOT,
    build_polyline_arrays,
    latlon_to_tile_float,
    metric_to_latlon,
    strip_emojis,
)


def load_font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    candidates = [
        os.path.join(
            REPO_ROOT,
            "assets",
            "fonts",
            "BeVietnamPro-Bold.ttf" if bold else "BeVietnamPro-SemiBold.ttf",
        ),
        r"C:\Windows\Fonts\segoeuib.ttf" if bold else r"C:\Windows\Fonts\segoeui.ttf",
        r"C:\Windows\Fonts\arialbd.ttf" if bold else r"C:\Windows\Fonts\arial.ttf",
    ]
    for path in candidates:
        if os.path.isfile(path):
            try:
                return ImageFont.truetype(path, size)
            except Exception:
                pass
    return ImageFont.load_default()


def metric_to_img_px(
    x_m: float,
    z_m: float,
    orig_lat: float,
    orig_lon: float,
    sat_meta: dict[str, Any],
    w_px: int,
    h_px: int,
) -> tuple[float, float]:
    lat, lon = metric_to_latlon(x_m, z_m, orig_lat, orig_lon)
    fx, fy = latlon_to_tile_float(lat, lon, int(sat_meta["zoom"]))
    x0, x1 = float(sat_meta["x0_tile"]), float(sat_meta["x1_tile"])
    y0, y1 = float(sat_meta["y0_tile"]), float(sat_meta["y1_tile"])
    px = (fx - x0) / max(1e-9, (x1 - x0)) * w_px
    py = (fy - y0) / max(1e-9, (y1 - y0)) * h_px
    return px, py


def _resample_polyline(
    pts_xz: np.ndarray, s_arr: np.ndarray, step_m: float = 12.0
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Resample polyline evenly by arc length and compute smoothed unit right normals."""
    if len(pts_xz) < 2:
        return pts_xz, s_arr, np.zeros_like(pts_xz)
    s0, s1 = float(s_arr[0]), float(s_arr[-1])
    total = max(1.0, s1 - s0)
    n_out = max(2, int(math.ceil(total / step_m)) + 1)
    s_new = np.linspace(s0, s1, n_out)
    x_new = np.interp(s_new, s_arr, pts_xz[:, 0])
    z_new = np.interp(s_new, s_arr, pts_xz[:, 1])
    out_pts = np.column_stack([x_new, z_new])

    # Central-difference tangents -> unit right normals in Godot XZ: right = (-dz, dx)
    tang = np.zeros_like(out_pts)
    tang[1:-1] = out_pts[2:] - out_pts[:-2]
    tang[0] = out_pts[1] - out_pts[0]
    tang[-1] = out_pts[-1] - out_pts[-2]
    tlen = np.hypot(tang[:, 0], tang[:, 1])
    tlen = np.where(tlen > 1e-6, tlen, 1.0)
    tx = tang[:, 0] / tlen
    tz = tang[:, 1] / tlen
    # Light 3-tap normal smoothing to prevent sharp band folds on small bends
    rx = -tz
    rz = tx
    if n_out >= 5:
        for _ in range(2):
            rx_s = rx.copy()
            rz_s = rz.copy()
            rx_s[1:-1] = 0.25 * rx[:-2] + 0.50 * rx[1:-1] + 0.25 * rx[2:]
            rz_s[1:-1] = 0.25 * rz[:-2] + 0.50 * rz[1:-1] + 0.25 * rz[2:]
            nl = np.hypot(rx_s, rz_s)
            nl = np.where(nl > 1e-6, nl, 1.0)
            rx = rx_s / nl
            rz = rz_s / nl
    rights = np.column_stack([rx, rz])
    return out_pts, s_new, rights


def _draw_dashed_polyline(
    draw: ImageDraw.ImageDraw,
    pts: list[tuple[float, float]],
    color: tuple[int, int, int, int],
    width: int = 2,
    dash_px: float = 8.0,
    gap_px: float = 5.0,
    closed: bool = False,
) -> None:
    if len(pts) < 2:
        return
    segs = list(zip(pts[:-1], pts[1:]))
    if closed:
        segs.append((pts[-1], pts[0]))
    period = dash_px + gap_px
    carry = 0.0
    for (x0, y0), (x1, y1) in segs:
        dx, dy = x1 - x0, y1 - y0
        slen = math.hypot(dx, dy)
        if slen < 1e-3:
            continue
        ux, uy = dx / slen, dy / slen
        dist = 0.0
        while dist < slen:
            phase = (carry + dist) % period
            if phase < dash_px:
                step = min(dash_px - phase, slen - dist)
                p0 = (x0 + ux * dist, y0 + uy * dist)
                p1 = (x0 + ux * (dist + step), y0 + uy * (dist + step))
                draw.line([p0, p1], fill=color, width=width)
                dist += step
            else:
                step = min(period - phase, slen - dist)
                dist += step
        carry = (carry + slen) % period


def _draw_pill(
    draw: ImageDraw.ImageDraw,
    xy: tuple[float, float],
    text: str,
    font: ImageFont.ImageFont,
    bg: tuple[int, int, int, int] = (12, 18, 26, 228),
    fg: tuple[int, int, int, int] = (255, 255, 255, 255),
    border: tuple[int, int, int, int] = (255, 210, 80, 240),
    pad_x: int = 6,
    pad_y: int = 3,
    anchor: str = "mm",
) -> None:
    clean = strip_emojis(text)
    bb = draw.textbbox((0, 0), clean, font=font)
    tw, th = bb[2] - bb[0], bb[3] - bb[1]
    bw, bh = tw + pad_x * 2, th + pad_y * 2
    x, y = xy
    if anchor == "mm":
        x -= bw * 0.5
        y -= bh * 0.5
    elif anchor == "lm":
        y -= bh * 0.5
    elif anchor == "rm":
        x -= bw
        y -= bh * 0.5
    draw.rounded_rectangle(
        [x, y, x + bw, y + bh], radius=4, fill=bg, outline=border, width=1
    )
    draw.text((x + pad_x, y + pad_y - bb[1]), clean, font=font, fill=fg)


def _side_road_style(hw: str) -> tuple[str, tuple[int, int, int, int], int]:
    h = (hw or "").lower()
    if h in ("motorway", "trunk", "primary", "motorway_link", "trunk_link", "primary_link"):
        return "arterial", (255, 72, 60, 232), 4
    if h in ("secondary", "tertiary", "secondary_link", "tertiary_link"):
        return "secondary", (68, 196, 255, 224), 3
    if h in ("residential", "living_street", "unclassified"):
        return "residential", (208, 255, 145, 214), 3
    return "service", (212, 178, 245, 182), 2


def render_metric_orthophoto(
    sat_img: Image.Image,
    sat_meta: dict[str, Any],
    real_geo: dict[str, Any],
    out_path: str,
    title_override: str = "",
    target_width_px: int = 2200,
) -> dict[str, Any]:
    """Render metric z18 orthophoto with corridor bands, side roads, and building footprints."""
    orig_gps = real_geo.get("origin_gps") or {}
    orig_lat = float(orig_gps.get("lat", 10.8794))
    orig_lon = float(orig_gps.get("lon", 106.8143))

    base_w, base_h = sat_img.size
    scale = min(1.35, max(0.55, float(target_width_px) / max(1, base_w)))
    map_w = int(round(base_w * scale))
    map_h = int(round(base_h * scale))
    map_rgb = sat_img.resize((map_w, map_h), Image.Resampling.LANCZOS)

    canvas = map_rgb.convert("RGBA")
    ov = Image.new("RGBA", (map_w, map_h), (0, 0, 0, 0))
    dr = ImageDraw.Draw(ov, "RGBA")

    def to_px(xm: float, zm: float) -> tuple[float, float]:
        return metric_to_img_px(xm, zm, orig_lat, orig_lon, sat_meta, map_w, map_h)

    # Compute exact pixels-per-meter at image center for scale bar & yaw ticks
    p_a = to_px(0.0, 0.0)
    p_b = to_px(100.0, 0.0)
    px_per_100m = max(10.0, math.hypot(p_b[0] - p_a[0], p_b[1] - p_a[1]))
    px_per_m = px_per_100m / 100.0

    mainline = real_geo.get("mainline") or []
    pts_xz, s_arr, _y_arr = build_polyline_arrays(mainline)
    res_pts, res_s, res_rights = _resample_polyline(pts_xz, s_arr, step_m=12.0)

    # 1. Corridor offset bands (+-150m magenta, +-95m orange, +-40m yellow, +-20m cyan)
    band_specs = [
        (150.0, (235, 65, 220, 225), "B3 150m", True, 2, 0.20, 0.80),
        (95.0, (255, 145, 30, 230), "B2 95m", True, 2, 0.34, 0.66),
        (40.0, (255, 225, 45, 238), "B1 40m", False, 2, 0.28, 0.72),
        (20.0, (0, 235, 255, 238), "20m", False, 2, 0.58, 0.42),
    ]
    f_band = load_font(12, bold=True)

    for offset_m, col, tag, dashed, lw, frac_l, frac_r in band_specs:
        for sign in (-1.0, 1.0):
            off_xz = res_pts + res_rights * (sign * offset_m)
            off_px = [to_px(float(p[0]), float(p[1])) for p in off_xz]
            if len(off_px) >= 2:
                if dashed:
                    _draw_dashed_polyline(dr, off_px, col, width=lw, dash_px=10.0, gap_px=6.0)
                else:
                    dr.line(off_px, fill=col, width=lw)
                frac = frac_l if sign < 0 else frac_r
                lbl_idx = min(len(off_px) - 1, max(1, int(len(off_px) * frac)))
                lx, ly = off_px[lbl_idx]
                if 36 <= lx <= map_w - 36 and 36 <= ly <= map_h - 36:
                    side_s = "L" if sign < 0 else "R"
                    _draw_pill(
                        dr,
                        (lx, ly),
                        f"{side_s}:{tag}",
                        f_band,
                        bg=(12, 16, 24, 210),
                        fg=col,
                        border=col,
                        pad_x=5,
                        pad_y=2,
                    )

    # 2. Barriers (subtle grey-white dashed lines)
    for bar in real_geo.get("barriers_full") or []:
        bpts = [to_px(float(p[0]), float(p[1])) for p in bar.get("points_xz", [])]
        if len(bpts) >= 2:
            _draw_dashed_polyline(dr, bpts, (220, 225, 230, 165), width=2, dash_px=4.0, gap_px=4.0)

    # 3. Full OSM side-roads / alleys color-coded by class
    side_roads = real_geo.get("side_roads_full") or []
    for sr in side_roads:
        pts_sr = [to_px(float(p[0]), float(p[1])) for p in sr.get("points_xz", [])]
        if len(pts_sr) < 2:
            continue
        _cls, col, lw = _side_road_style(sr.get("highway", ""))
        dr.line(pts_sr, fill=(10, 14, 20, 155), width=lw + 2)
        dr.line(pts_sr, fill=col, width=lw)
        if sr.get("snapped_to_mainline") and sr.get("snap_point_xz"):
            spx, spy = to_px(float(sr["snap_point_xz"][0]), float(sr["snap_point_xz"][1]))
            dr.ellipse(
                [spx - 4, spy - 4, spx + 4, spy + 4],
                fill=(70, 255, 130, 240),
                outline=(10, 24, 14, 255),
                width=1,
            )

    # 4. Belt 1 & Belt 2 Building Footprints (Solid = OSM, Dashed = Overture/MS) + Yaw Ticks
    bf_block = real_geo.get("building_footprints") or {}
    buildings = bf_block.get("buildings") or []
    for b in buildings:
        poly_xz = b.get("polygon_xz") or []
        if len(poly_xz) < 3:
            continue
        ppx = [to_px(float(p[0]), float(p[1])) for p in poly_xz]
        src = str(b.get("source", "osm")).lower()
        cat = str(b.get("category", "residential")).lower()
        if src == "osm":
            if cat == "industrial":
                fill_c = (65, 175, 255, 78)
                out_c = (155, 225, 255, 248)
            elif cat == "commercial":
                fill_c = (255, 150, 55, 78)
                out_c = (255, 215, 130, 248)
            else:
                fill_c = (255, 218, 65, 74)
                out_c = (255, 242, 135, 248)
            dr.polygon(ppx, fill=fill_c, outline=out_c)
            dr.line(ppx + [ppx[0]], fill=out_c, width=2)
        elif src == "microsoft":
            fill_c = (230, 95, 215, 62)
            out_c = (255, 155, 245, 240)
            dr.polygon(ppx, fill=fill_c)
            _draw_dashed_polyline(dr, ppx, out_c, width=2, dash_px=5.0, gap_px=4.0, closed=True)
        else:  # overture
            fill_c = (65, 225, 185, 62)
            out_c = (125, 255, 220, 242)
            dr.polygon(ppx, fill=fill_c)
            _draw_dashed_polyline(dr, ppx, out_c, width=2, dash_px=5.0, gap_px=4.0, closed=True)

        # Yaw orientation tick from centroid
        cx, cz = float(b["cx"]), float(b["cz"])
        yaw = float(b.get("yaw_rad", 0.0))
        tick_m = min(float(b.get("length_m", 8.0)) * 0.45, 7.5)
        cpx, cpy = to_px(cx, cz)
        tpx, tpy = to_px(cx + math.cos(yaw) * tick_m, cz + math.sin(yaw) * tick_m)
        dr.line([(cpx, cpy), (tpx, tpy)], fill=(255, 255, 255, 225), width=2)
        dr.ellipse([cpx - 2, cpy - 2, cpx + 2, cpy + 2], fill=(255, 255, 255, 235))

    # 5. Mainline centerline + 50 m ticks & s_m labels
    main_px = [to_px(float(p[0]), float(p[1])) for p in res_pts]
    if len(main_px) >= 2:
        dr.line(main_px, fill=(10, 12, 16, 225), width=7)
        dr.line(main_px, fill=(255, 255, 255, 255), width=3)

    f_tick = load_font(13, bold=True)
    if len(res_s) >= 2:
        s_start = float(res_s[0])
        s_end = float(res_s[-1])
        first_tick = math.ceil(s_start / 50.0) * 50.0
        tick_stations = [s_start]
        t_cur = first_tick
        while t_cur < s_end - 15.0:
            if t_cur - s_start >= 15.0:
                tick_stations.append(t_cur)
            t_cur += 50.0
        tick_stations.append(s_end)

        for idx_t, st in enumerate(tick_stations):
            xm = float(np.interp(st, res_s, res_pts[:, 0]))
            zm = float(np.interp(st, res_s, res_pts[:, 1]))
            rx = float(np.interp(st, res_s, res_rights[:, 0]))
            rz = float(np.interp(st, res_s, res_rights[:, 1]))
            nl = max(1e-6, math.hypot(rx, rz))
            rx, rz = rx / nl, rz / nl
            p0 = to_px(xm - rx * 8.0, zm - rz * 8.0)
            p1 = to_px(xm + rx * 8.0, zm + rz * 8.0)
            dr.line([p0, p1], fill=(12, 16, 22, 235), width=5)
            dr.line([p0, p1], fill=(255, 240, 90, 255), width=2)
            # Alternate label side cleanly inside +-20m so pills never collide with B1 40m labels
            lbl_side = -1.0 if (idx_t % 2 == 0) else 1.0
            lp = to_px(xm + rx * (lbl_side * 13.0), zm + rz * (lbl_side * 13.0))
            _draw_pill(
                dr,
                lp,
                f"s={int(round(st))}m",
                f_tick,
                bg=(14, 20, 30, 232),
                fg=(255, 246, 175, 255),
                border=(255, 215, 65, 245),
                pad_x=5,
                pad_y=2,
            )

    # 6. Scale Bar (100 m) & North Arrow directly in bottom-left / top-right corners of map
    f_ui = load_font(15, bold=True)
    f_ui_sm = load_font(13, bold=True)
    # Scale bar
    sb_x, sb_y = 26, map_h - 48
    sb_w = max(60, int(round(px_per_100m)))
    sb_txt = f"0     50     100 m  ({1.0 / max(px_per_m, 1e-4):.2f} m/px)"
    sb_bb = dr.textbbox((0, 0), sb_txt, font=f_ui_sm)
    sb_box_w = max(sb_w, sb_bb[2] - sb_bb[0]) + 28
    dr.rounded_rectangle(
        [sb_x - 12, sb_y - 28, sb_x + sb_box_w, sb_y + 22],
        radius=6,
        fill=(12, 16, 24, 224),
        outline=(110, 130, 155, 225),
        width=1,
    )
    dr.rectangle([sb_x, sb_y, sb_x + sb_w // 2, sb_y + 10], fill=(255, 255, 255, 255), outline=(15, 20, 28, 255))
    dr.rectangle([sb_x + sb_w // 2, sb_y, sb_x + sb_w, sb_y + 10], fill=(40, 48, 60, 255), outline=(255, 255, 255, 255))
    dr.text((sb_x, sb_y - 21), sb_txt, font=f_ui_sm, fill=(240, 245, 252, 255))

    # North arrow (top-right)
    na_cx, na_cy = map_w - 52, 54
    dr.ellipse(
        [na_cx - 32, na_cy - 32, na_cx + 32, na_cy + 32],
        fill=(12, 16, 24, 220),
        outline=(240, 175, 55, 240),
        width=2,
    )
    dr.polygon(
        [(na_cx, na_cy - 22), (na_cx + 9, na_cy + 8), (na_cx, na_cy + 2), (na_cx - 9, na_cy + 8)],
        fill=(255, 90, 65, 255),
        outline=(255, 255, 255, 240),
    )
    dr.text((na_cx - 6, na_cy + 8), "N", font=f_ui, fill=(255, 255, 255, 255))

    composited = Image.alpha_composite(canvas, ov).convert("RGB")

    # 7. Assemble final board with crisp Title Banner + Legend Footer
    hdr_h = 84
    ftr_h = 104
    board = Image.new("RGBA", (map_w, hdr_h + map_h + ftr_h), (14, 18, 26, 255))
    board.paste(composited.convert("RGBA"), (0, hdr_h))
    bdr = ImageDraw.Draw(board, "RGBA")

    f_title = load_font(25, bold=True)
    f_sub = load_font(15, bold=False)
    f_leg = load_font(14, bold=True)

    seg_id = str(real_geo.get("segment_id", "segment"))
    metrics = real_geo.get("metrics") or {}
    vlock = real_geo.get("vertical_profile_lock") or {}
    bf_counts = bf_block.get("counts") or {}
    by_src = bf_counts.get("by_source") or {}

    title_txt = strip_emojis(
        title_override
        or f"METRIC ORTHOPHOTO (ESRI Z{sat_meta.get('zoom', 18)}) - {seg_id.upper()} | LENGTH {metrics.get('total_length_m', 0):.0f} M"
    )
    sub_txt = strip_emojis(
        f"Side Roads (+/-180m): {len(side_roads)} (snapped joins: {vlock.get('snapped_side_road_joins', 0)}, "
        f"max_join_dy={vlock.get('max_join_dy_m', 0.0):.3f}m)  |  "
        f"Footprints B1/B2: {bf_counts.get('total', len(buildings))} "
        f"(OSM={by_src.get('osm', 0)}, Overture={by_src.get('overture', 0)}, MS={by_src.get('microsoft', 0)}; "
        f"B1={bf_counts.get('belt_1', 0)}, B2={bf_counts.get('belt_2', 0)})  |  "
        f"DEM: {metrics.get('elev_min_m', 0)}..{metrics.get('elev_max_m', 0)} m"
    )

    bdr.rectangle([0, 0, map_w, hdr_h], fill=(14, 19, 28, 255))
    bdr.line([(0, hdr_h - 2), (map_w, hdr_h - 2)], fill=(245, 165, 35, 255), width=3)
    bdr.text((20, 12), title_txt, font=f_title, fill=(255, 255, 255, 255))
    bdr.text((20, 48), sub_txt, font=f_sub, fill=(205, 218, 232, 255))

    fy0 = hdr_h + map_h
    bdr.rectangle([0, fy0, map_w, fy0 + ftr_h], fill=(14, 19, 28, 255))
    bdr.line([(0, fy0 + 1), (map_w, fy0 + 1)], fill=(65, 82, 105, 255), width=2)

    legend_row1 = [
        ((255, 255, 255, 255), "Mainline + 50m ticks", False),
        ((0, 235, 255, 255), "+/-20m Road Zone", False),
        ((255, 225, 45, 255), "+/-40m Belt 1", False),
        ((255, 145, 30, 255), "+/-95m Belt 2", True),
        ((235, 65, 220, 255), "+/-150m Belt 3", True),
    ]
    legend_row2 = [
        ((255, 72, 60, 255), "OSM Arterial/Trunk", False),
        ((68, 196, 255, 255), "OSM Secondary/Tertiary", False),
        ((208, 255, 145, 255), "OSM Residential/Alley", False),
        ((255, 242, 135, 255), "OSM Building (Solid + Yaw)", False),
        ((125, 255, 220, 255), "Overture/MS Building (Dashed + Yaw)", True),
    ]

    for row_idx, items in enumerate((legend_row1, legend_row2)):
        ly = fy0 + 18 + row_idx * 42
        col_step = max(240, (map_w - 40) // len(items))
        for ci, (col, lbl, is_dash) in enumerate(items):
            lx = 22 + ci * col_step
            if is_dash:
                _draw_dashed_polyline(
                    bdr, [(lx, ly + 10), (lx + 26, ly + 10)], col, width=3, dash_px=6.0, gap_px=4.0
                )
            else:
                bdr.rounded_rectangle(
                    [lx, ly + 2, lx + 26, ly + 18], radius=3, fill=col, outline=(255, 255, 255, 180), width=1
                )
            bdr.text((lx + 34, ly), lbl, font=f_leg, fill=(232, 238, 246, 255))

    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    board.convert("RGB").save(out_path, optimize=True)
    return {
        "image_path": out_path,
        "width_px": board.width,
        "height_px": board.height,
        "map_width_px": map_w,
        "map_height_px": map_h,
        "meters_per_px": round(1.0 / max(px_per_m, 1e-4), 3),
        "buildings_drawn": len(buildings),
        "side_roads_drawn": len(side_roads),
    }
