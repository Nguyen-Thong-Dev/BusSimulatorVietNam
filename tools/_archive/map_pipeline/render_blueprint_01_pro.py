#!/usr/bin/env python3
"""Render High-Res Satellite + OSM 3-Ring Living City Scouting Boards (Blueprint #01-Pro).

Reads `_staging/geo/seg_01_city_scouting_data.json` and the cached Esri World Imagery
tiles in `_staging/geo/satellite/` (NEVER written to `assets/` — ADR-0006 safe) and
generates two presentation-grade visual boards for Founder Gate 1B approval:
  1. `seg_01_pro_satellite_overview.png`    — Full 4.55 km corridor Satellite + OSM + 3-Ring map
  2. `seg_01_pro_satellite_zoom_4zones.png` — 2x2 Zoom-17 district close-ups with Ring 1/2/3 overlay
"""

import argparse
import json
import math
import os

from PIL import Image, ImageDraw, ImageFont

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
STAGING_GEO_DIR = os.path.join(REPO_ROOT, "_staging", "geo")
DEFAULT_OUT_DIR = os.path.join(STAGING_GEO_DIR, "boards")

ORIGIN_LAT = 10.8794
ORIGIN_LON = 106.8143


def load_font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    candidates = [
        os.path.join(REPO_ROOT, "assets", "fonts", "BeVietnamPro-Bold.ttf" if bold else "BeVietnamPro-SemiBold.ttf"),
        r"C:\Windows\Fonts\segoeuib.ttf" if bold else r"C:\Windows\Fonts\segoeui.ttf",
        r"C:\Windows\Fonts\arialbd.ttf" if bold else r"C:\Windows\Fonts\arial.ttf",
    ]
    for p in candidates:
        if os.path.isfile(p):
            try:
                return ImageFont.truetype(p, size)
            except Exception:
                pass
    return ImageFont.load_default()


def metric_to_latlon(x_m: float, z_m: float) -> tuple[float, float]:
    r_earth = 6378137.0
    cos_lat = math.cos(math.radians(ORIGIN_LAT))
    lat = ORIGIN_LAT + (-z_m / r_earth) * (180.0 / math.pi)
    lon = ORIGIN_LON + (x_m / (r_earth * cos_lat)) * (180.0 / math.pi)
    return lat, lon


def latlon_to_tile_float(lat_deg: float, lon_deg: float, z: int) -> tuple[float, float]:
    lat_rad = math.radians(lat_deg)
    n = 2.0 ** z
    x = (lon_deg + 180.0) / 360.0 * n
    y = (1.0 - math.asinh(math.tan(lat_rad)) / math.pi) / 2.0 * n
    return x, y


def metric_to_px(x_m: float, z_m: float, meta: dict, w_px: int, h_px: int) -> tuple[float, float]:
    lat, lon = metric_to_latlon(x_m, z_m)
    fx, fy = latlon_to_tile_float(lat, lon, int(meta["zoom"]))
    x0, x1 = float(meta["x0_tile"]), float(meta["x1_tile"])
    y0, y1 = float(meta["y0_tile"]), float(meta["y1_tile"])
    px = (fx - x0) / max(1e-9, (x1 - x0)) * w_px
    py = (fy - y0) / max(1e-9, (y1 - y0)) * h_px
    return px, py


def obb_corners_xz(b: dict) -> list[tuple[float, float]]:
    cx, cz = float(b["x"]), float(b["z"])
    hw, hd = float(b["w"]) * 0.5, float(b["d"]) * 0.5
    yaw = float(b["yaw_rad"])
    c, s = math.cos(yaw), math.sin(yaw)
    out = []
    for lx, lz in [(-hw, -hd), (hw, -hd), (hw, hd), (-hw, hd)]:
        out.append((cx + lx * c - lz * s, cz + lx * s + lz * c))
    return out


def draw_label_pill(
    draw: ImageDraw.ImageDraw,
    xy: tuple[float, float],
    text: str,
    font: ImageFont.ImageFont,
    bg: tuple[int, int, int, int] = (14, 20, 28, 220),
    fg: tuple[int, int, int, int] = (255, 255, 255, 255),
    border: tuple[int, int, int, int] = (240, 140, 20, 255),
    anchor: str = "lt",
) -> None:
    bbox = draw.textbbox((0, 0), text, font=font)
    tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
    pad_x, pad_y = 9, 5
    x, y = xy
    if anchor == "mt":
        x -= (tw + pad_x * 2) * 0.5
    elif anchor == "mm":
        x -= (tw + pad_x * 2) * 0.5
        y -= (th + pad_y * 2) * 0.5
    rect = [x, y, x + tw + pad_x * 2, y + th + pad_y * 2]
    draw.rounded_rectangle(rect, radius=6, fill=bg, outline=border, width=2)
    draw.text((x + pad_x, y + pad_y - bbox[1]), text, font=font, fill=fg)


def draw_urban_overlays(
    base_rgb: Image.Image, data: dict, meta: dict, detailed: bool = False
) -> Image.Image:
    w_px, h_px = base_rgb.size
    canvas = base_rgb.convert("RGBA")
    ov = Image.new("RGBA", (w_px, h_px), (0, 0, 0, 0))
    dr = ImageDraw.Draw(ov, "RGBA")

    def to_px(pt: list | tuple) -> tuple[float, float]:
        return metric_to_px(float(pt[0]), float(pt[1]), meta, w_px, h_px)

    # 1. Landuse zones (subtle translucent tint)
    for z in data.get("landuse_zones", []):
        pts = [to_px(p) for p in z.get("polygon_xz", [])]
        if len(pts) < 3:
            continue
        grp = z.get("group", "urban")
        if grp == "industrial":
            fill, outl = (55, 135, 215, 48), (90, 185, 255, 130)
        elif grp == "green":
            fill, outl = (40, 190, 85, 42), (75, 235, 115, 120)
        else:
            fill, outl = (245, 185, 55, 36), (255, 210, 95, 110)
        dr.polygon(pts, fill=fill, outline=outl)

    # 2. Real OSM branching side-streets & service roads
    for r in data.get("side_roads", []):
        pts = [to_px(p) for p in r.get("points_xz", [])]
        if len(pts) >= 2:
            lw = 3 if detailed else 2
            dr.line(pts, fill=(245, 250, 255, 175), width=lw)

    # 3. Real OSM Building Footprints (Residential / Industrial / Commercial / High-Rise)
    for b in data.get("buildings", []):
        corners = [to_px(c) for c in obb_corners_xz(b)]
        kind = b.get("kind", "residential")
        if kind == "highrise":
            dr.polygon(corners, fill=(235, 55, 195, 185), outline=(255, 195, 245, 255))
        elif kind == "industrial":
            dr.polygon(corners, fill=(60, 165, 245, 155), outline=(185, 230, 255, 220))
        elif kind == "commercial":
            dr.polygon(corners, fill=(255, 125, 45, 155), outline=(255, 220, 160, 220))
        else:
            dr.polygon(corners, fill=(255, 215, 65, 150), outline=(255, 245, 185, 210))

    # 4. Real OSM Metro Line 1 elevated viaduct & stations
    for ml in data.get("metro_lines", []):
        pts = [to_px(p) for p in ml.get("points_xz", [])]
        if len(pts) >= 2:
            dr.line(pts, fill=(0, 235, 255, 235), width=5 if detailed else 4)
    for ms in data.get("metro_stations", []):
        px, py = to_px((ms["x"], ms["z"]))
        rad = 9 if detailed else 7
        dr.ellipse([px - rad, py - rad, px + rad, py + rad], fill=(0, 235, 255, 255), outline=(10, 25, 40, 255), width=2)

    # 5. Traffic signals & Bus stops (in detailed zoom views)
    if detailed:
        for ts in data.get("traffic_signals", []):
            px, py = to_px((ts["x"], ts["z"]))
            dr.ellipse([px - 5, py - 5, px + 5, py + 5], fill=(255, 65, 65, 240), outline=(255, 255, 255, 240), width=1)
        for bs in data.get("bus_stops", []):
            px, py = to_px((bs["x"], bs["z"]))
            dr.rectangle([px - 4, py - 4, px + 4, py + 4], fill=(60, 245, 140, 235), outline=(12, 30, 20, 240), width=1)

    # 6. Seg 01 Mainline Highway Corridor (bold orange glow)
    main_px = [to_px(p) for p in data.get("mainline_xz", [])]
    if len(main_px) >= 2:
        dr.line(main_px, fill=(20, 10, 0, 190), width=11 if detailed else 9)
        dr.line(main_px, fill=(255, 145, 20, 255), width=6 if detailed else 5)

    return Image.alpha_composite(canvas, ov).convert("RGB")


def render_overview_board(data: dict, out_path: str) -> None:
    meta = data["satellite_overview"]
    raw_img = Image.open(meta["image_path"]).convert("RGB")
    overlay_img = draw_urban_overlays(raw_img, data, meta, detailed=False)

    # Resize to crisp 1920px wide + top header + bottom legend bar
    target_w = 1920
    scale = target_w / overlay_img.width
    map_h = int(round(overlay_img.height * scale))
    map_img = overlay_img.resize((target_w, map_h), Image.Resampling.LANCZOS)

    hdr_h = 92
    ftr_h = 112
    board = Image.new("RGBA", (target_w, hdr_h + map_h + ftr_h), (14, 18, 24, 255))
    board.paste(map_img.convert("RGBA"), (0, hdr_h))
    dr = ImageDraw.Draw(board, "RGBA")

    f_title = load_font(30, bold=True)
    f_sub = load_font(18, bold=False)
    f_lbl = load_font(17, bold=True)
    f_leg = load_font(16, bold=True)

    # Header bar
    dr.rectangle([0, 0, target_w, hdr_h], fill=(14, 19, 27, 255))
    dr.line([(0, hdr_h - 2), (target_w, hdr_h - 2)], fill=(240, 130, 0, 255), width=3)
    dr.text(
        (24, 14),
        "BLUEPRINT #01-PRO — KHAO SAT ANH VE TINH ESRI & DU LIEU DO THI OSM THAT (SEG_01: 4.55 KM 1:1)",
        font=f_title,
        fill=(255, 255, 255, 255),
    )
    sm = data["summary"]
    dr.text(
        (24, 54),
        (
            f"Ben xe Mien Dong Moi -> Ga Metro Suoi Tien -> Xa Lo Ha Noi -> ICD Tan Van -> Cau Dong Nai -> Bien Hoa  |  "
            f"OSM That: {sm['total_buildings']} toa nha ({sm['buildings_by_kind']['highrise']} cao oc, {sm['buildings_by_kind']['industrial']} nha xuong), "
            f"{sm['landuse_zones']} vung dat, {sm['side_roads_near_corridor']} duong nhanh, {sm['metro_rail_ways']} doan Metro 1, {sm['traffic_signals']} den GT, {sm['bus_stops']} tram buyt"
        ),
        font=f_sub,
        fill=(205, 218, 232, 255),
    )

    # Callout boxes mapped to scaled coordinates
    def map_pt(xm: float, zm: float) -> tuple[float, float]:
        px, py = metric_to_px(xm, zm, meta, raw_img.width, raw_img.height)
        return px * scale, hdr_h + py * scale

    callouts = [
        (0.0, 0.0, "Z1: BX Mien Dong Moi & Ga Metro Suoi Tien", (0, 225, 255, 255), (18, 35)),
        (-280.0, -40.0, "Skyline: Bcons / East Gate (38m)", (235, 85, 210, 255), (-195, -55)),
        (780.0, -1180.0, "Z2: Xa Lo Ha Noi & Cay Xang VN-Oil Binh An", (255, 165, 35, 255), (-320, -48)),
        (1450.0, -780.0, "Rung xanh CV Van Hoa Dan Toc (Treeline)", (70, 235, 115, 255), (20, 22)),
        (2150.0, -1820.0, "Z3: Nga Ba Tan Van & Cang ICD Container", (80, 185, 255, 255), (-150, 62)),
        (3120.0, -2140.0, "Cau Song Dong Nai (453m) & Song Dong Nai", (255, 165, 35, 255), (-350, -95)),
        (3650.0, -2300.0, "Z4: Bo Dong / Cang & Do Thi Bien Hoa", (255, 215, 75, 255), (-140, 72)),
    ]
    for xm, zm, txt, col, (ox, oy) in callouts:
        tx, ty = map_pt(xm, zm)
        lx = max(16.0, min(target_w - 390.0, tx + ox))
        ly = max(hdr_h + 16.0, min(hdr_h + map_h - 46.0, ty + oy))
        dr.line([(tx, ty), (lx + 90, ly + 14)], fill=col, width=2)
        dr.ellipse([tx - 6, ty - 6, tx + 6, ty + 6], fill=col, outline=(12, 16, 22, 255), width=2)
        draw_label_pill(dr, (lx, ly), txt, f_lbl, border=col)

    # Footer Legend
    fy0 = hdr_h + map_h
    dr.rectangle([0, fy0, target_w, fy0 + ftr_h], fill=(14, 19, 27, 255))
    dr.line([(0, fy0 + 1), (target_w, fy0 + 1)], fill=(60, 75, 95, 255), width=2)
    legend_items = [
        ((255, 145, 20, 255), "Truc chinh seg_01 (4.55 km 1:1)"),
        ((0, 235, 255, 255), "Cau can & Ga Metro so 1 (OSM)"),
        ((245, 250, 255, 220), "Duong nhanh & song hanh OSM (80-150m)"),
        ((255, 215, 65, 230), "Nha pho / Khu dan cu (Tang 1-2)"),
        ((60, 165, 245, 230), "Nha xuong KCN & Bai ICD Container"),
        ((235, 55, 195, 240), "Cao oc chung cu Skyline (Tang 3)"),
        ((55, 215, 100, 230), "Rung cay / Treeline ven song"),
    ]
    lx = 26
    ly = fy0 + 20
    for idx, (col, label) in enumerate(legend_items):
        if idx == 4:
            lx = 26
            ly = fy0 + 64
        dr.rounded_rectangle([lx, ly + 2, lx + 24, ly + 20], radius=4, fill=col, outline=(255, 255, 255, 180), width=1)
        dr.text((lx + 32, ly), label, font=f_leg, fill=(235, 242, 248, 255))
        lx += 465 if idx < 4 else 520

    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    board.convert("RGB").save(out_path, optimize=True)
    print(f"[BOARD] Saved overview board: {out_path} ({board.width}x{board.height})", flush=True)


def render_zoom_4zones_board(data: dict, out_path: str) -> None:
    z_keys = ["z1_bxmd_metro", "z2_xalohanoi_binhan", "z3_tanvan_icd", "z4_caudongnai_bienhoa"]
    notes = {
        "z1_bxmd_metro": "Tang 1: BXMD + xe khach do tinh + Ga Metro Suoi Tien | Tang 2: KDC 710 kin pho | Tang 3: Cao oc Bcons/East Gate",
        "z2_xalohanoi_binhan": "Trai: Nha xuong & Depot Nam Hoa II / Binh An + VN-Oil | Phai: Rung xanh CV Van Hoa Dan Toc (Treeline day)",
        "z3_tanvan_icd": "Tang 1: Nut giao Tan Van + nha pho lien ke | Tang 2: Bai Container ICD Tan Van & kho cang | Tang 3: Chung cu Samsora",
        "z4_caudongnai_bienhoa": "Cau Song Dong Nai 453m (nuoc xanh phu sa tram) -> Cang Container + Do thi Bien Hoa day dac + KCN Bien Hoa 1",
    }
    tile_w, tile_h = 940, 718
    gap = 20
    hdr_h = 84
    cap_h = 56
    board_w = tile_w * 2 + gap * 3
    board_h = hdr_h + (tile_h + cap_h) * 2 + gap * 3
    board = Image.new("RGBA", (board_w, board_h), (14, 18, 24, 255))
    dr = ImageDraw.Draw(board, "RGBA")

    f_title = load_font(28, bold=True)
    f_sub = load_font(17, bold=False)
    f_card = load_font(19, bold=True)
    f_note = load_font(15, bold=False)

    dr.rectangle([0, 0, board_w, hdr_h], fill=(14, 19, 27, 255))
    dr.line([(0, hdr_h - 2), (board_w, hdr_h - 2)], fill=(240, 130, 0, 255), width=3)
    dr.text(
        (24, 14),
        "BLUEPRINT #01-PRO — CAN CANH VE TINH ZOOM-17 & PHAN TANG 3 LOP TAI 4 TRONG DIEM SEG_01",
        font=f_title,
        fill=(255, 255, 255, 255),
    )
    dr.text(
        (24, 50),
        "Cham do = Den giao thong OSM  |  O xanh la = Tram buyt OSM  |  Xanh ngoc = Metro 1  |  Cam = Truc chinh  |  Trang = Duong nhanh that",
        font=f_sub,
        fill=(205, 218, 232, 255),
    )

    zmap = data["satellite_zoom_zones"]
    for idx, zk in enumerate(z_keys):
        meta = zmap[zk]
        raw = Image.open(meta["image_path"]).convert("RGB")
        ov = draw_urban_overlays(raw, data, meta, detailed=True).resize((tile_w, tile_h), Image.Resampling.LANCZOS)
        col = idx % 2
        row = idx // 2
        x0 = gap + col * (tile_w + gap)
        y0 = hdr_h + gap + row * (tile_h + cap_h + gap)
        # Card frame
        dr.rounded_rectangle([x0 - 2, y0 - 2, x0 + tile_w + 2, y0 + tile_h + cap_h + 2], radius=8, fill=(22, 29, 40, 255), outline=(72, 90, 112, 255), width=2)
        board.paste(ov.convert("RGBA"), (x0, y0))
        dr.rectangle([x0, y0 + tile_h, x0 + tile_w, y0 + tile_h + cap_h], fill=(18, 24, 34, 255))
        dr.text((x0 + 12, y0 + tile_h + 6), meta["title"], font=f_card, fill=(255, 190, 70, 255))
        dr.text((x0 + 12, y0 + tile_h + 32), notes[zk], font=f_note, fill=(220, 230, 242, 255))

    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    board.convert("RGB").save(out_path, optimize=True)
    print(f"[BOARD] Saved 4-zone zoom board: {out_path} ({board.width}x{board.height})", flush=True)


def main() -> int:
    parser = argparse.ArgumentParser(description="Render Blueprint #01-Pro Satellite + OSM visual boards")
    parser.add_argument("--out-dir", default=DEFAULT_OUT_DIR, help="Output directory for PNG boards")
    args = parser.parse_args()

    json_path = os.path.join(STAGING_GEO_DIR, "seg_01_city_scouting_data.json")
    with open(json_path, "r", encoding="utf-8") as f:
        data = json.load(f)

    render_overview_board(data, os.path.join(args.out_dir, "seg_01_pro_satellite_overview.png"))
    render_zoom_4zones_board(data, os.path.join(args.out_dir, "seg_01_pro_satellite_zoom_4zones.png"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
