#!/usr/bin/env python3
"""Renders a visual Top-Down Real OSM Map + Real DEM Elevation Profile PNG
from `_staging/geo/<segment_id>_real_geo.json` for Founder Gate 1 Blueprint Review (ADR-0008).
"""

import argparse
import json
import math
import os
import sys

from PIL import Image, ImageDraw, ImageFont

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
STAGING_GEO_DIR = os.path.join(REPO_ROOT, "_staging", "geo")


def _load_font(size: int):
    for candidate in (
        "C:/Windows/Fonts/segoeui.ttf",
        "C:/Windows/Fonts/arial.ttf",
        os.path.join(REPO_ROOT, "assets", "fonts", "BeVietnamPro-SemiBold.ttf"),
    ):
        if os.path.isfile(candidate):
            try:
                return ImageFont.truetype(candidate, size)
            except Exception:
                pass
    return ImageFont.load_default()


def _elev_to_rgb(ev: float, emin: float, emax: float) -> tuple[int, int, int]:
    t = 0.0 if emax <= emin else max(0.0, min(1.0, (ev - emin) / (emax - emin)))
    # Low alluvial valley green -> warm upland ochre -> highland olive
    if t < 0.25:
        u = t / 0.25
        return (int(28 + 16 * u), int(50 + 24 * u), int(58 + 10 * u))
    if t < 0.65:
        u = (t - 0.25) / 0.40
        return (int(44 + 34 * u), int(74 + 22 * u), int(68 - 18 * u))
    u = (t - 0.65) / 0.35
    return (int(78 + 42 * u), int(96 + 14 * u), int(50 - 8 * u))


def render_blueprint_chart(geo_json_path: str, out_png_path: str) -> str:
    with open(geo_json_path, "r", encoding="utf-8") as f:
        data = json.load(f)

    W, H = 1600, 1080
    img = Image.new("RGB", (W, H), (18, 22, 28))
    draw = ImageDraw.Draw(img)

    f_title = _load_font(24)
    f_sub = _load_font(15)
    f_sm = _load_font(13)
    f_xs = _load_font(11)

    # Header bar
    draw.rectangle([0, 0, W, 64], fill=(24, 30, 39))
    draw.line([0, 64, W, 64], fill=(240, 130, 0), width=2)
    draw.text((22, 12), f"BSVN REAL-DATA SEGMENT BLUEPRINT  |  {data['title']}", fill=(248, 250, 252), font=f_title)
    m = data.get("metrics", {})
    sub = (
        f"Sources: {data['data_sources']['osm']}  +  {data['data_sources']['dem']}   |   "
        f"Mainline: {m.get('total_length_m', 0):.0f} m   |   "
        f"Elev: {m.get('elev_min_m', 0):.1f}m .. {m.get('elev_max_m', 0):.1f}m   |   "
        f"Max Grade (50m): {m.get('max_grade_pct_50m', 0):.2f}%   |   "
        f"Corridor Buildings (<=160m): {data.get('corridor_buildings_count', 0)}"
    )
    draw.text((22, 41), sub, fill=(180, 195, 212), font=f_sm)

    # Top-Down Map viewport (top panel)
    map_x0, map_y0, map_w, map_h = 24, 82, 1552, 650
    draw.rectangle([map_x0 - 1, map_y0 - 1, map_x0 + map_w + 1, map_y0 + map_h + 1], outline=(70, 84, 102), width=2)

    bm = data["bbox_metric_xz"]
    x_min, x_max = bm["x_min"], bm["x_max"]
    z_min, z_max = bm["z_min"], bm["z_max"]
    span_x = max(1.0, x_max - x_min)
    span_z = max(1.0, z_max - z_min)
    scale = min(map_w / span_x, map_h / span_z)
    pad_x = (map_w - span_x * scale) * 0.5
    pad_y = (map_h - span_z * scale) * 0.5

    # Render top-down map onto an isolated clipped canvas so no road/label bleeds outside frame
    map_img = Image.new("RGB", (map_w, map_h), (18, 22, 28))
    mdraw = ImageDraw.Draw(map_img)

    def to_px(wx: float, wz: float) -> tuple[float, float]:
        px = pad_x + (wx - x_min) * scale
        py = pad_y + (wz - z_min) * scale
        return px, py

    # 1. DEM raster backdrop
    dg = data["dem_grid"]
    nx, nz = dg["nx"], dg["nz"]
    emin, emax = dg["elev_min_m"], dg["elev_max_m"]
    rows = dg["rows_s_to_n"]
    dem_img = Image.new("RGB", (nx, nz))
    dem_px = dem_img.load()
    for iz in range(nz):
        img_y = nz - 1 - iz
        row = rows[iz]
        for ix in range(nx):
            dem_px[ix, img_y] = _elev_to_rgb(row[ix], emin, emax)
    rw = max(1, int(round(span_x * scale)))
    rh = max(1, int(round(span_z * scale)))
    dem_resized = dem_img.resize((rw, rh), Image.Resampling.BILINEAR)
    map_img.paste(dem_resized, (int(round(pad_x)), int(round(pad_y))))

    # 2. Water features (Dong Nai River polygons + streams)
    for wf in data.get("water_features", []):
        pts = [to_px(c[0], c[1]) for c in wf["xz"]]
        is_closed = bool(wf.get("closed", False)) or (len(pts) >= 3 and wf["xz"][0] == wf["xz"][-1])
        if len(pts) >= 3 and (is_closed or wf.get("kind") == "water_multipolygon"):
            mdraw.polygon(pts, fill=(30, 96, 152), outline=(72, 160, 222))
        elif len(pts) >= 2:
            mdraw.line(pts, fill=(56, 138, 202), width=3)

    # 3. Corridor buildings (<=160m)
    for b in data.get("corridor_buildings", []):
        pts = [to_px(c[0], c[1]) for c in b["footprint_xz"]]
        if len(pts) >= 3:
            mdraw.polygon(pts, fill=(108, 100, 90), outline=(156, 146, 134))

    # 4. Context road network
    for r in data.get("roads_network", []):
        pts = [to_px(c[0], c[1]) for c in r["xz"]]
        if len(pts) >= 2:
            hw = r["highway"]
            col = (128, 140, 156) if hw in ("trunk", "motorway") else (84, 96, 112)
            w_px = 3 if hw in ("trunk", "motorway") else 2
            mdraw.line(pts, fill=col, width=w_px)

    # 5. Mainline trace (vivid amber) + bridge overlay (cyan)
    ml = data.get("mainline", [])
    ml_px = [to_px(p["x"], p["z"]) for p in ml]
    if len(ml_px) >= 2:
        mdraw.line(ml_px, fill=(248, 154, 24), width=6)
        for i in range(len(ml) - 1):
            if ml[i]["bridge"] or ml[i + 1]["bridge"]:
                mdraw.line([ml_px[i], ml_px[i + 1]], fill=(56, 224, 242), width=9)

        next_km = 500.0
        for p in ml:
            if p["s_m"] >= next_km:
                px, py = to_px(p["x"], p["z"])
                mdraw.ellipse([px - 5, py - 5, px + 5, py + 5], fill=(255, 255, 255), outline=(24, 24, 24), width=2)
                mdraw.text((px + 9, py - 15), f"{p['s_m']/1000.0:.1f} km", fill=(255, 244, 206), font=f_xs)
                next_km += 500.0

    # 6. Bus stations & Fuel stations (deduplicated near-duplicates for crisp labels)
    placed_labels = []
    for bs in data.get("bus_stations", [])[:6]:
        if bs["dist_to_mainline_m"] > 350.0:
            continue
        px, py = to_px(bs["x"], bs["z"])
        if any(math.hypot(px - lx0, py - ly0) < 42.0 for lx0, ly0 in placed_labels):
            continue
        placed_labels.append((px, py))
        mdraw.ellipse([px - 9, py - 9, px + 9, py + 9], fill=(34, 197, 94), outline=(255, 255, 255), width=2)
        mdraw.text((px + 13, py - 9), f"TERMINAL: {bs['name'][:26]}", fill=(160, 255, 195), font=f_sm)

    for fp in data.get("fuel_stations", []):
        if fp["dist_to_mainline_m"] > 140.0 or fp["s_m"] > (ml[-1]["s_m"] if ml else 99999.0):
            continue
        px, py = to_px(fp["x"], fp["z"])
        if any(math.hypot(px - lx0, py - ly0) < 34.0 for lx0, ly0 in placed_labels):
            continue
        placed_labels.append((px, py))
        mdraw.rectangle([px - 6, py - 6, px + 6, py + 6], fill=(239, 68, 68), outline=(255, 236, 150), width=2)
        label = fp["name"] or fp["brand"] or "Fuel"
        mdraw.text((px + 10, py - 7), f"FUEL ({fp['s_m']:.0f}m): {label[:20]}", fill=(255, 214, 194), font=f_xs)

    if ml:
        sx, sy = to_px(ml[0]["x"], ml[0]["z"])
        ex, ey = to_px(ml[-1]["x"], ml[-1]["z"])
        mdraw.ellipse([sx - 10, sy - 10, sx + 10, sy + 10], fill=(16, 185, 129), outline=(255, 255, 255), width=2)
        mdraw.text((sx - 10, sy + 14), "START (0.0 km): BX Mien Dong Moi", fill=(140, 255, 210), font=f_sm)
        mdraw.ellipse([ex - 10, ey - 10, ex + 10, ey + 10], fill=(249, 115, 22), outline=(255, 255, 255), width=2)
        mdraw.text((ex + 12, ey - 10), f"SEG_01 END ({ml[-1]['s_m']/1000.0:.2f} km) -> SEG_02", fill=(255, 206, 148), font=f_sm)

    # Legend box top-left inside map
    lx, ly = 14, 14
    mdraw.rectangle([lx, ly, lx + 306, ly + 152], fill=(16, 20, 27), outline=(85, 102, 122), width=1)
    mdraw.text((lx + 10, ly + 8), "LEGEND (REAL OSM + DEM 30m)", fill=(240, 244, 248), font=f_sm)
    legend_rows = [
        ((248, 154, 24), "Mainline Road (QL1A / Xa Lo Ha Noi)"),
        ((56, 224, 242), "Bridge Span (Cau Dong Nai 453m)"),
        ((30, 96, 152), "Real River Polygon (Song Dong Nai)"),
        ((34, 197, 94), "Terminal (Ben xe Mien Dong Moi)"),
        ((239, 68, 68), "Real OSM Gas Stations (<=140m)"),
        ((130, 122, 112), "OSM Corridor Buildings (<=160m)"),
    ]
    for i, (col, txt) in enumerate(legend_rows):
        ry = ly + 32 + i * 19
        mdraw.rectangle([lx + 12, ry + 3, lx + 28, ry + 13], fill=col)
        mdraw.text((lx + 36, ry), txt, fill=(210, 222, 236), font=f_xs)

    img.paste(map_img, (map_x0, map_y0))

    # Bottom Panel: Real DEM Elevation Profile along Mainline
    px0, py0, pw, ph = 24, 752, 1552, 304
    draw.rectangle([px0, py0, px0 + pw, py0 + ph], fill=(22, 27, 35), outline=(70, 84, 102), width=2)
    draw.text((px0 + 16, py0 + 10), "ELEVATION PROFILE: Raw 30m Satellite DEM (dim) vs. Civil-Engineered Highway + Bridge Arch (emerald)", fill=(242, 246, 250), font=f_sub)

    gx0, gy0, gw, gh = px0 + 68, py0 + 42, pw - 96, ph - 82
    draw.rectangle([gx0, gy0, gx0 + gw, gy0 + gh], fill=(16, 20, 27), outline=(54, 66, 82), width=1)

    if ml:
        s_max = max(1.0, ml[-1]["s_m"])
        all_y = [p["y"] for p in ml] + [p.get("y_raw_dem", p["y"]) for p in ml]
        y_lo = math.floor((min(all_y) - 3.0) / 5.0) * 5.0
        y_hi = math.ceil((max(all_y) + 5.0) / 5.0) * 5.0
        y_span = max(10.0, y_hi - y_lo)

        # Horizontal elevation grid
        step_y = 5.0 if y_span <= 40.0 else 10.0
        yv = y_lo
        while yv <= y_hi + 0.01:
            gy = gy0 + gh - ((yv - y_lo) / y_span) * gh
            draw.line([gx0, gy, gx0 + gw, gy], fill=(38, 48, 62), width=1)
            draw.text((gx0 - 54, gy - 7), f"{yv:4.0f} m", fill=(165, 180, 198), font=f_xs)
            yv += step_y

        # Vertical distance grid (every 500m)
        sv = 0.0
        while sv <= s_max + 1.0:
            gx = gx0 + (sv / s_max) * gw
            draw.line([gx, gy0, gx, gy0 + gh], fill=(34, 42, 54), width=1)
            draw.text((gx - 18, gy0 + gh + 8), f"{sv/1000.0:.1f}km", fill=(165, 180, 198), font=f_xs)
            sv += 500.0

        # Highlight bridge spans on elevation chart + water datum line
        gy_water = gy0 + gh - ((1.8 - y_lo) / y_span) * gh
        for bs in data.get("bridge_spans", []):
            bx0 = gx0 + (bs["s_start_m"] / s_max) * gw
            bx1 = gx0 + (bs["s_end_m"] / s_max) * gw
            draw.rectangle([bx0, gy0, bx1, gy0 + gh], fill=(18, 48, 66))
            draw.rectangle([bx0, gy_water, bx1, gy0 + gh], fill=(24, 78, 126))
            draw.text((bx0 + 6, gy0 + 8), f"CAU DONG NAI {bs['length_m']:.0f}m (Clearance >=7m)", fill=(120, 236, 250), font=f_xs)

        # Raw DEM curve (dim orange)
        raw_pts = []
        for p in ml:
            gx = gx0 + (p["s_m"] / s_max) * gw
            gy = gy0 + gh - ((p.get("y_raw_dem", p["y"]) - y_lo) / y_span) * gh
            raw_pts.append((gx, gy))
        draw.line(raw_pts, fill=(148, 96, 36), width=2)

        # Conditioned highway/bridge curve (crisp emerald)
        prof_pts = []
        for p in ml:
            gx = gx0 + (p["s_m"] / s_max) * gw
            gy = gy0 + gh - ((p["y"] - y_lo) / y_span) * gh
            prof_pts.append((gx, gy))
        draw.line(prof_pts, fill=(52, 211, 153), width=4)

        # Mark fuel stations on elevation axis
        for fp in data.get("fuel_stations", []):
            if fp["dist_to_mainline_m"] <= 140.0 and fp["s_m"] <= s_max:
                fx = gx0 + (fp["s_m"] / s_max) * gw
                draw.line([fx, gy0 + gh - 20, fx, gy0 + gh], fill=(239, 68, 68), width=3)

    os.makedirs(os.path.dirname(out_png_path), exist_ok=True)
    img.save(out_png_path, "PNG")
    print(f"[CHART] Saved {out_png_path} ({W}x{H})")
    return out_png_path


def main() -> int:
    parser = argparse.ArgumentParser(description="Render visual blueprint chart from real geo JSON.")
    parser.add_argument("--segment", default="seg_01_tphcm_bxmd", help="Segment ID")
    parser.add_argument("--out", default="", help="Optional output PNG path")
    args = parser.parse_args()
    in_path = os.path.join(STAGING_GEO_DIR, f"{args.segment}_real_geo.json")
    out_path = args.out or os.path.join(STAGING_GEO_DIR, f"{args.segment}_blueprint_chart.png")
    render_blueprint_chart(in_path, out_path)
    return 0


if __name__ == "__main__":
    sys.exit(main())
