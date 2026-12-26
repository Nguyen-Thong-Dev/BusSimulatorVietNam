#!/usr/bin/env python3
"""v0.2.0 Rev 3 Hyper-Real Street-View Living City Asset Kit Builder (ADR-0008 Rev 3).

Portable dual-mode deterministic builder (ZERO hardcoded paths, ZERO forbidden emojis,
NEVER calls bpy.ops.wm.read_factory_settings()):
  1. System Python mode (with Pillow + NumPy):
       python tools/blender/world_vn/build_city_kit_rev3.py --textures-only
     Generates 2 strictly Square PoT variety textures in assets/world_vn/textures/:
       - vn_buildings_variety_albedo.jpg    (1024x1024 ICC-free baseline JPEG q=88)
       - vn_buildings_variety_emissive.png  (256x256 sRGB PNG night illumination)
  2. Blender 5.3 mode (headless CLI or Blender MCP):
       blender --background --python tools/blender/world_vn/build_city_kit_rev3.py
     Builds & exports 12 upgraded/new Rev 3 GLBs (base Y=0.0, front +Z, CULL_BACK,
     external shared ../textures/ URIs):
       - assets/world_vn/landmarks/hero_bxmd_moi_terminal.glb    (<= 12,000 tris, canopy >= 5.80m)
       - assets/world_vn/landmarks/hero_bxmd_gate.glb            (<= 2,200 tris, clear W>=14m H>=6.35m)
       - assets/world_vn/landmarks/hero_vn_repair_garage.glb     (<= 3,200 tris, clear W>=9.2m H>=5.85m)
       - assets/world_vn/buildings/kit_vn_shophouse_row_a.glb    (<= 1,450 tris)
       - assets/world_vn/buildings/kit_vn_shophouse_row_b.glb    (<= 1,450 tris)
       - assets/world_vn/buildings/kit_vn_shophouse_row_c.glb    (<= 1,450 tris)
       - assets/world_vn/buildings/kit_vn_corner_building.glb    (<= 1,450 tris)
       - assets/world_vn/buildings/kit_vn_factory_compound.glb   (<= 1,450 tris)
       - assets/world_vn/buildings/kit_vn_apartment_midrise.glb  (<= 1,450 tris)
       - assets/world_vn/props/prop_vn_utility_pole.glb          (<= 550 tris)
       - assets/world_vn/props/prop_vn_traffic_light.glb         (<= 450 tris, dual-mat live countdown)
       - assets/world_vn/props/prop_vn_sidewalk_life.glb         (<= 450 tris)
  3. Optional QA render mode (writes strictly to gitignored _staging/world_vn_qa/):
       blender --background --python tools/blender/world_vn/build_city_kit_rev3.py -- --qa-renders
"""

import math
import os
import subprocess
import sys

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
REPO_ROOT = os.path.abspath(os.path.join(SCRIPT_DIR, "..", "..", ".."))
WORLD_VN_DIR = os.path.join(REPO_ROOT, "assets", "world_vn")
TEX_DIR = os.path.join(WORLD_VN_DIR, "textures")
BUILDINGS_DIR = os.path.join(WORLD_VN_DIR, "buildings")
LANDMARKS_DIR = os.path.join(WORLD_VN_DIR, "landmarks")
PROPS_DIR = os.path.join(WORLD_VN_DIR, "props")
QA_DIR = os.path.join(REPO_ROOT, "_staging", "world_vn_qa")
FONT_BOLD = os.path.join(REPO_ROOT, "assets", "fonts", "BeVietnamPro-Bold.ttf")
FONT_SEMI = os.path.join(REPO_ROOT, "assets", "fonts", "BeVietnamPro-SemiBold.ttf")

for _d in (TEX_DIR, BUILDINGS_DIR, LANDMARKS_DIR, PROPS_DIR):
    os.makedirs(_d, exist_ok=True)


# ===========================================================================
# PART 1: PROCEDURAL SQUARE POT VARIETY TEXTURES (System Python + Pillow)
# ===========================================================================
def generate_variety_textures() -> list:
    """Generate vn_buildings_variety_albedo.jpg (1024) & emissive.png (512)."""
    import numpy as np
    from PIL import Image, ImageDraw, ImageFilter, ImageFont

    def get_font(size: int, bold: bool = True):
        candidates = [
            FONT_BOLD if bold else FONT_SEMI,
            FONT_SEMI if bold else FONT_BOLD,
            "DejaVuSans-Bold.ttf" if bold else "DejaVuSans.ttf",
            "arialbd.ttf" if bold else "arial.ttf",
        ]
        for path in candidates:
            try:
                if path and (os.path.isfile(path) or not os.path.isabs(path)):
                    return ImageFont.truetype(path, size)
            except (OSError, IOError):
                continue
        try:
            return ImageFont.load_default(size=size)
        except TypeError:
            return ImageFont.load_default()

    def draw_centered(draw, box, text: str, font, fill, stroke_w: int = 0, stroke_fill=(0, 0, 0)):
        x0, y0, x1, y1 = box
        bbox = draw.textbbox((0, 0), text, font=font, stroke_width=stroke_w)
        tw = bbox[2] - bbox[0]
        th = bbox[3] - bbox[1]
        tx = x0 + (x1 - x0 - tw) * 0.5 - bbox[0]
        ty = y0 + (y1 - y0 - th) * 0.5 - bbox[1]
        draw.text((tx, ty), text, font=font, fill=fill, stroke_width=stroke_w, stroke_fill=stroke_fill)

    def resize_sq(img: Image.Image, dim: int) -> Image.Image:
        if img.size == (dim, dim):
            return img
        return img.resize((dim, dim), resample=Image.Resampling.LANCZOS)

    def save_jpeg_clean(img_rgb: Image.Image, path: str, quality: int = 88) -> None:
        w, h = img_rgb.size
        assert w == h and (w & (w - 1)) == 0, f"Non-square/non-PoT: {path} ({w}x{h})"
        img_rgb.convert("RGB").save(
            path, format="JPEG", quality=quality, subsampling=0, optimize=True, progressive=False
        )

    def save_png_clean(img: Image.Image, path: str) -> None:
        w, h = img.size
        assert w == h and (w & (w - 1)) == 0, f"Non-square/non-PoT: {path} ({w}x{h})"
        img.save(path, format="PNG", optimize=True)

    # Supersampled 2048x2048 master canvas -> downsampled cleanly to 1024 / 512
    S = 2048
    alb = Image.new("RGB", (S, S), (226, 228, 232))
    emi = Image.new("RGB", (S, S), (0, 0, 0))
    da = ImageDraw.Draw(alb)
    de = ImageDraw.Draw(emi)

    # -----------------------------------------------------------------------
    # ROW 0 (y: 0..512): Hero BXMD Moi, BXMD Gate, Repair Garage, Glass CW, Swatches
    # -----------------------------------------------------------------------

    # 0A (x: 0..1024, y: 0..144): Pure-White BXMD Moi Roof Fascia w/ Royal-Blue Lettering
    # Matches real sv_ref_03.png & sv_ref_10.png!
    da.rectangle([0, 0, 1024, 144], fill=(246, 248, 250))
    for vx in range(64, 1024, 128):
        da.line([(vx, 0), (vx, 144)], fill=(228, 232, 238), width=2)
    # 3D shadow offset + bold royal-blue "BEN XE MIEN DONG" + bright cobalt "Moi"
    f_bx_main = get_font(62, True)
    f_bx_moi = get_font(54, True)
    # Subtle architectural cast shadow behind letters
    draw_centered(da, (14, 18, 846, 134), "BẾN XE MIỀN ĐÔNG", f_bx_main, (176, 190, 212))
    draw_centered(da, (10, 14, 842, 130), "BẾN XE MIỀN ĐÔNG", f_bx_main, (16, 72, 166), 2, (10, 46, 118))
    draw_centered(da, (836, 24, 1006, 134), "Mới", f_bx_moi, (176, 190, 212))
    draw_centered(da, (832, 20, 1002, 130), "Mới", f_bx_moi, (22, 92, 198), 2, (12, 54, 132))
    # Night backlit halo glow on BXMD Moi fascia lettering (deep rich royal-blue so daylight stays bold!)
    de.rectangle([6, 6, 1018, 138], fill=(16, 22, 32))
    draw_centered(de, (10, 14, 842, 130), "BẾN XE MIỀN ĐÔNG", f_bx_main, (22, 92, 224), 2, (48, 126, 246))
    draw_centered(de, (832, 20, 1002, 130), "Mới", f_bx_moi, (30, 114, 240), 2, (64, 148, 255))

    # 0B (x: 0..1024, y: 148..280): BXMD Gate Portal Sign "CONG BEN XE MIEN DONG MOI"
    da.rectangle([0, 148, 1024, 280], fill=(16, 68, 158))
    de.rectangle([4, 152, 1020, 276], fill=(14, 52, 126))
    da.rectangle([0, 148, 1024, 158], fill=(246, 248, 252))
    da.rectangle([0, 270, 1024, 280], fill=(246, 194, 40))
    de.rectangle([4, 270, 1020, 278], fill=(210, 164, 34))
    draw_centered(da, (20, 158, 1004, 224), "CỔNG BẾN XE MIỀN ĐÔNG MỚI", get_font(48, True), (255, 255, 255), 2, (8, 36, 92))
    draw_centered(de, (20, 158, 1004, 224), "CỔNG BẾN XE MIỀN ĐÔNG MỚI", get_font(48, True), (240, 248, 255))
    draw_centered(da, (20, 224, 1004, 268), "LỐI VÀO / RA XE KHÁCH LIÊN TỈNH  -  TP. THỦ ĐỨC", get_font(24, True), (255, 226, 98))
    draw_centered(de, (20, 224, 1004, 268), "LỐI VÀO / RA XE KHÁCH LIÊN TỈNH  -  TP. THỦ ĐỨC", get_font(24, True), (235, 204, 82))

    # 0C (x: 0..1024, y: 284..416): Repair Garage Fascia "GARA O TO BINH AN - SUA CHUA XE KHACH"
    da.rectangle([0, 284, 1024, 366], fill=(192, 24, 24))
    da.rectangle([0, 366, 1024, 416], fill=(16, 64, 152))
    de.rectangle([4, 288, 1020, 364], fill=(132, 20, 16))
    de.rectangle([4, 366, 1020, 412], fill=(18, 56, 130))
    da.rectangle([4, 288, 1020, 412], outline=(250, 206, 48), width=6)
    de.rectangle([4, 288, 1020, 412], outline=(220, 178, 38), width=4)
    # Original gear emblem on left
    da.ellipse([24, 298, 114, 388], fill=(248, 202, 42), outline=(255, 255, 255), width=4)
    da.ellipse([48, 322, 90, 364], fill=(192, 24, 24), outline=(255, 255, 255), width=3)
    de.ellipse([26, 300, 112, 386], fill=(210, 168, 32))
    draw_centered(da, (124, 290, 1004, 362), "GARA Ô TÔ BÌNH AN", get_font(56, True), (255, 232, 68), 3, (108, 10, 10))
    draw_centered(de, (124, 290, 1004, 362), "GARA Ô TÔ BÌNH AN", get_font(56, True), (255, 224, 62))
    draw_centered(da, (124, 366, 1004, 412), "SỬA CHỮA XE KHÁCH  -  ĐỒNG SƠN  -  LỐP 24/7", get_font(25, True), (255, 255, 255))
    draw_centered(de, (124, 366, 1004, 412), "SỬA CHỮA XE KHÁCH  -  ĐỒNG SƠN  -  LỐP 24/7", get_font(25, True), (235, 244, 255))

    # 0D (x: 0..1024, y: 420..512): 4 Hanging BXMD Boarding Bay Destination Boards (256px each)
    bay_boards = [
        (0,   "CỬA 1 - 2", "ĐÀ LẠT"),
        (256, "CỬA 3 - 4", "NHA TRANG"),
        (512, "CỬA 5 - 6", "PHAN THIẾT"),
        (768, "CỬA 7 - 8", "VŨNG TÀU"),
    ]
    for bx, gate_lbl, dest_lbl in bay_boards:
        da.rectangle([bx + 2, 422, bx + 254, 510], fill=(16, 74, 164), outline=(238, 244, 252), width=4)
        de.rectangle([bx + 6, 426, bx + 250, 506], fill=(16, 58, 130))
        da.rectangle([bx + 6, 426, bx + 250, 456], fill=(244, 188, 34))
        de.rectangle([bx + 6, 426, bx + 250, 456], fill=(208, 158, 28))
        draw_centered(da, (bx + 8, 426, bx + 248, 456), gate_lbl, get_font(22, True), (18, 34, 64))
        draw_centered(de, (bx + 8, 426, bx + 248, 456), gate_lbl, get_font(22, True), (24, 40, 72))
        draw_centered(da, (bx + 8, 458, bx + 248, 506), dest_lbl, get_font(32, True), (255, 255, 255))
        draw_centered(de, (bx + 8, 458, bx + 248, 506), dest_lbl, get_font(32, True), (242, 248, 255))

    # 0E (x: 1024..1536, y: 0..512): Modern Gridded Blue-Silver Glass Curtain Wall (BXMD Moi & Showrooms)
    da.rectangle([1024, 0, 1536, 512], fill=(224, 232, 240))
    for gy in range(4):
        for gx in range(4):
            px0 = 1024 + gx * 128 + 6
            py0 = gy * 128 + 6
            px1 = px0 + 116
            py1 = py0 + 116
            # Silvery sky-blue architectural glass reflection gradient
            pane_col = (118, 154, 178) if (gy < 2) else (84, 122, 148)
            da.rectangle([px0, py0, px1, py1], fill=pane_col, outline=(236, 242, 246), width=3)
            # Subtle interior floor slab band behind glass & sky reflection streak
            da.rectangle([px0 + 4, py0 + 4, px1 - 4, py0 + 24], fill=(42, 64, 82))
            da.polygon([(px0 + 10, py1 - 4), (px0 + 52, py0 + 12), (px0 + 78, py0 + 12), (px0 + 36, py1 - 4)], fill=(154, 188, 208))
            # Night interior warm-white lobby illumination through glass curtain wall
            if gy >= 1:
                em_pane = (112, 108, 92) if (gy == 3 or (gx + gy) % 2 == 0) else (58, 66, 76)
                de.rectangle([px0 + 6, py0 + 26, px1 - 6, py1 - 6], fill=em_pane)

    # 0F-left (x: 1536..1792, y: 0..256): Pure-White Architectural Alucobond Panel (BXMD Moi)
    da.rectangle([1536, 0, 1792, 256], fill=(244, 246, 249))
    for sx in (1600, 1664, 1728):
        da.line([(sx, 0), (sx, 256)], fill=(222, 228, 234), width=2)
    for sy in (64, 128, 192):
        da.line([(1536, sy), (1792, sy)], fill=(224, 230, 236), width=2)

    # 0F-right (x: 1792..2048, y: 0..256): Translucent Blue-Silver Ribbed Skylight Glass Grid
    da.rectangle([1792, 0, 2048, 256], fill=(166, 194, 212))
    for rx in range(1800, 2048, 16):
        da.line([(rx, 0), (rx, 256)], fill=(138, 168, 188), width=3)
        da.line([(rx + 4, 0), (rx + 4, 256)], fill=(202, 222, 236), width=2)
    for ry in (64, 128, 192):
        da.line([(1792, ry), (2048, ry)], fill=(230, 236, 242), width=5)

    # 0G-TL (x: 1536..1792, y: 256..384): Security Guardhouse "TRAM BAO VE"
    da.rectangle([1536, 256, 1792, 384], fill=(236, 240, 244))
    da.rectangle([1536, 256, 1792, 296], fill=(18, 76, 168))
    de.rectangle([1540, 260, 1788, 294], fill=(18, 60, 132))
    draw_centered(da, (1540, 258, 1788, 294), "TRẠM BẢO VỆ", get_font(26, True), (255, 255, 255))
    draw_centered(de, (1540, 258, 1788, 294), "TRẠM BẢO VỆ", get_font(26, True), (236, 244, 255))
    da.rectangle([1556, 304, 1772, 368], fill=(64, 96, 118), outline=(212, 220, 228), width=4)
    de.rectangle([1560, 308, 1768, 364], fill=(142, 128, 86))

    # 0G-TR (x: 1792..2048, y: 256..384): Blue Street Name Sign (top) + Galvanized Utility Cabinet (bot)
    # Street sign (1792..2048, 256..316)
    da.rectangle([1794, 258, 2046, 314], fill=(16, 78, 168), outline=(246, 248, 252), width=5)
    draw_centered(da, (1798, 260, 2042, 294), "XA LỘ HÀ NỘI", get_font(26, True), (255, 255, 255))
    draw_centered(da, (1798, 292, 2042, 312), "TP. THỦ ĐỨC", get_font(14, True), (222, 236, 252))
    # Utility cabinet door (1792..2048, 320..384)
    da.rectangle([1794, 320, 2046, 384], fill=(168, 176, 184), outline=(104, 110, 118), width=4)
    da.line([(1920, 322), (1920, 382)], fill=(96, 102, 110), width=3)
    da.polygon([(1856, 330), (1874, 358), (1838, 358)], fill=(246, 206, 32), outline=(24, 24, 24))
    draw_centered(da, (1926, 332, 2040, 372), "TỦ ĐIỆN", get_font(20, True), (32, 36, 42))

    # 0G-BL (x: 1536..1792, y: 384..512): Red-White Diagonal Boom Arm Stripes (strictly clipped to tile!)
    boom_tile = Image.new("RGB", (256, 128), (246, 248, 250))
    db_t = ImageDraw.Draw(boom_tile)
    for sx in range(-96, 320, 48):
        db_t.polygon([(sx, 128), (sx + 24, 128), (sx + 68, 0), (sx + 44, 0)], fill=(208, 26, 26))
    alb.paste(boom_tile, (1536, 384))

    # 0G-BR (x: 1792..2048, y: 384..512): Yellow-Black Diagonal Safety Hazard Stripes (strictly clipped to tile!)
    haz_tile = Image.new("RGB", (256, 128), (244, 198, 26))
    dh_t = ImageDraw.Draw(haz_tile)
    for sx in range(-96, 320, 48):
        dh_t.polygon([(sx, 128), (sx + 24, 128), (sx + 68, 0), (sx + 44, 0)], fill=(28, 30, 34))
    alb.paste(haz_tile, (1792, 384))

    # -----------------------------------------------------------------------
    # ROW 1 (y: 512..1024): 4 Modern HCMC & Corner Storefronts (512x512 each)
    # -----------------------------------------------------------------------
    def draw_modern_storefront(x0: int, y0: int, sign_bg, sign_fg, sign_t1, sign_t2, wall_col, glass_tint, warm_em, title_left_pad: int = 16, title_sz: int = 34):
        # Upper Signboard (y0+4 .. y0+124)
        da.rectangle([x0, y0, x0 + 512, y0 + 512], fill=wall_col)
        da.rectangle([x0 + 6, y0 + 6, x0 + 506, y0 + 122], fill=sign_bg, outline=(238, 240, 244), width=4)
        de.rectangle([x0 + 10, y0 + 10, x0 + 502, y0 + 118], fill=tuple(max(12, int(c * 0.65)) for c in sign_bg))
        draw_centered(da, (x0 + title_left_pad, y0 + 14, x0 + 496, y0 + 76), sign_t1, get_font(title_sz, True), sign_fg)
        draw_centered(de, (x0 + title_left_pad, y0 + 14, x0 + 496, y0 + 76), sign_t1, get_font(title_sz, True), sign_fg)
        draw_centered(da, (x0 + title_left_pad, y0 + 76, x0 + 496, y0 + 114), sign_t2, get_font(19, True), (242, 246, 250))
        draw_centered(de, (x0 + title_left_pad, y0 + 76, x0 + 496, y0 + 114), sign_t2, get_font(19, True), (218, 226, 236))
        # Lower Floor-to-Ceiling Glass Storefront (y0+134 .. y0+504)
        da.rectangle([x0 + 28, y0 + 140, x0 + 484, y0 + 498], fill=glass_tint, outline=(62, 68, 76), width=6)
        de.rectangle([x0 + 36, y0 + 148, x0 + 476, y0 + 490], fill=warm_em)
        # Interior shelves/columns silhouette + bright glass double doors
        for mx in (x0 + 150, x0 + 256, x0 + 362):
            da.line([(mx, y0 + 140), (mx, y0 + 498)], fill=(48, 54, 62), width=6)
        da.line([(x0 + 28, y0 + 220), (x0 + 484, y0 + 220)], fill=(48, 54, 62), width=5)
        # Diagonal glass specular reflection
        da.polygon([(x0 + 56, y0 + 492), (x0 + 168, y0 + 146), (x0 + 216, y0 + 146), (x0 + 104, y0 + 492)],
                   fill=tuple(min(255, c + 36) for c in glass_tint))
        # Door handles & base kickplate
        da.rectangle([x0 + 28, y0 + 468, x0 + 484, y0 + 498], fill=(82, 88, 96))
        da.rectangle([x0 + 236, y0 + 332, x0 + 244, y0 + 398], fill=(224, 230, 236))
        da.rectangle([x0 + 268, y0 + 332, x0 + 276, y0 + 398], fill=(224, 230, 236))

    # 1A (0..512, 512..1024): Modern White/Glass Showroom
    draw_modern_storefront(
        0, 512, (32, 38, 48), (246, 210, 92),
        "SHOWROOM NỘI THẤT", "ĐÈN TRANG TRÍ  |  SOFA CAO CẤP",
        (240, 242, 245), (96, 128, 146), (178, 152, 102),
    )
    # 1B (512..1024, 512..1024): Modern Pharmacy (100% original non-trademarked name!)
    draw_modern_storefront(
        512, 512, (16, 134, 86), (255, 255, 255),
        "NHÀ THUỐC BÌNH MINH", "ĐẠT CHUẨN GPP  |  PHỤC VỤ 24H",
        (236, 242, 238), (118, 158, 152), (168, 212, 188),
        title_left_pad=72, title_sz=30,
    )
    # Crisp white pharmacy cross emblem cleanly on left of 1B sign (zero text overlap!)
    da.rectangle([528, 534, 574, 580], fill=(255, 255, 255))
    da.rectangle([544, 540, 558, 574], fill=(16, 134, 86))
    da.rectangle([534, 550, 568, 564], fill=(16, 134, 86))
    de.rectangle([530, 536, 572, 578], fill=(230, 255, 240))
    de.rectangle([544, 540, 558, 574], fill=(16, 120, 74))
    de.rectangle([534, 550, 568, 564], fill=(16, 120, 74))

    # 1C (1024..1536, 512..1024): Warm Ochre/Terracotta Corner Cafe
    draw_modern_storefront(
        1024, 512, (148, 62, 32), (255, 232, 146),
        "CÀ PHÊ GÓC PHỐ", "PHIN SỮA ĐÁ  |  TRÀ TRÁI CÂY",
        (224, 184, 136), (114, 92, 74), (212, 156, 78),
    )
    # 1D (1536..2048, 512..1024): Modern Bank / Office Branch (100% original!)
    draw_modern_storefront(
        1536, 512, (16, 62, 142), (255, 224, 86),
        "NGÂN HÀNG ĐẠI VIỆT", "PHÒNG GIAO DỊCH THỦ ĐỨC  |  ATM",
        (228, 234, 242), (68, 102, 136), (138, 168, 204),
    )

    # -----------------------------------------------------------------------
    # ROW 2 (y: 1024..1536): 4 Suburban Street Shops (512x512 each)
    # -----------------------------------------------------------------------
    def draw_suburban_shop(x0: int, y0: int, sign_bg, sign_fg, sign_t1, sign_t2, wall_col, inner_col, accent_col, shutter=False):
        da.rectangle([x0, y0, x0 + 512, y0 + 512], fill=wall_col)
        # Bold weathered VN roadside signboard (y0+6 .. y0+128)
        da.rectangle([x0 + 6, y0 + 6, x0 + 506, y0 + 126], fill=sign_bg, outline=(255, 240, 188), width=4)
        de.rectangle([x0 + 10, y0 + 10, x0 + 502, y0 + 122], fill=tuple(max(12, int(c * 0.65)) for c in sign_bg))
        draw_centered(da, (x0 + 18, y0 + 14, x0 + 494, y0 + 78), sign_t1, get_font(34, True), sign_fg, 2, (24, 18, 14))
        draw_centered(de, (x0 + 18, y0 + 14, x0 + 494, y0 + 78), sign_t1, get_font(34, True), sign_fg)
        draw_centered(da, (x0 + 18, y0 + 78, x0 + 494, y0 + 118), sign_t2, get_font(20, True), (255, 255, 255))
        draw_centered(de, (x0 + 18, y0 + 78, x0 + 494, y0 + 118), sign_t2, get_font(20, True), (232, 236, 240))
        # Open street shop bay with ceramic wainscoting & interior counter/equipment
        da.rectangle([x0 + 34, y0 + 144, x0 + 478, y0 + 504], fill=inner_col, outline=(86, 82, 74), width=5)
        da.rectangle([x0 + 38, y0 + 360, x0 + 474, y0 + 500], fill=accent_col)
        if shutter:
            # Corrugated half-open steel rolling shutter + neatly stacked material bags inside frame
            for sy in range(y0 + 148, y0 + 318, 12):
                da.rectangle([x0 + 38, sy, x0 + 474, sy + 7], fill=(146, 154, 162))
                da.rectangle([x0 + 38, sy + 7, x0 + 474, sy + 12], fill=(112, 118, 126))
            for bx in range(x0 + 56, x0 + 380, 102):
                da.rectangle([bx, y0 + 382, bx + 86, y0 + 494], fill=(196, 176, 146), outline=(112, 96, 76), width=2)
            de.rectangle([x0 + 56, y0 + 322, x0 + 456, y0 + 354], fill=(182, 172, 146))
        else:
            # Fluorescent tube bar glowing brightly inside shopfront
            da.rectangle([x0 + 96, y0 + 164, x0 + 416, y0 + 180], fill=(252, 250, 238))
            de.rectangle([x0 + 68, y0 + 158, x0 + 444, y0 + 430], fill=(142, 132, 102))
            de.rectangle([x0 + 96, y0 + 164, x0 + 416, y0 + 182], fill=(255, 250, 232))
            # Display counter / food cabinet / tire stack silhouette
            da.rectangle([x0 + 64, y0 + 306, x0 + 236, y0 + 494], fill=(176, 194, 206), outline=(88, 96, 104), width=4)
            da.rectangle([x0 + 272, y0 + 356, x0 + 448, y0 + 494], fill=(124, 92, 64), outline=(72, 52, 34), width=3)

    # 2A (0..512, 1024..1536): COM TAM
    draw_suburban_shop(
        0, 1024, (206, 46, 22), (255, 236, 86),
        "CƠM TẤM SƯỜN NƯỚNG", "SƯỜN - BÌ - CHẢ  |  BÌNH DÂN",
        (228, 214, 186), (178, 168, 146), (132, 162, 154), shutter=False,
    )
    # 2B (512..1024, 1024..1536): CA PHE VONG
    draw_suburban_shop(
        512, 1024, (22, 118, 62), (255, 236, 124),
        "CÀ PHÊ VÕNG", "NƯỚC MÍA  -  GIẢI KHÁT  -  NGHỈ TRƯA",
        (232, 216, 166), (146, 128, 104), (108, 138, 116), shutter=False,
    )
    # 2C (1024..1536, 1024..1536): VA VO - RUA XE
    draw_suburban_shop(
        1024, 1024, (242, 188, 26), (182, 20, 20),
        "VÁ VỎ - RỬA XE", "BƠM HƠI  |  THAY NHỚT  |  CỨU HỘ",
        (194, 198, 202), (102, 108, 114), (72, 78, 86), shutter=False,
    )
    # Tire stack detail inside 2C
    for ty in range(1410, 1510, 22):
        da.rounded_rectangle([1312, ty, 1438, ty + 18], radius=6, fill=(32, 34, 38), outline=(56, 60, 66), width=2)
    # 2D (1536..2048, 1024..1536): VAT LIEU XAY DUNG
    draw_suburban_shop(
        1536, 1024, (20, 74, 156), (255, 226, 68),
        "VẬT LIỆU XÂY DỰNG", "XI MĂNG - SẮT THÉP - CÁT ĐÁ",
        (206, 208, 210), (124, 126, 130), (148, 144, 136), shutter=True,
    )

    # -----------------------------------------------------------------------
    # ROW 3 (y: 1536..2048): Apartment Loggia, Factory, Awnings, Vertical Signs, Swatches
    # -----------------------------------------------------------------------

    # 3A (x: 0..512, y: 1536..2048): 7-Story VN Residential Apartment Loggia Balcony Bay (2x2 grid)
    da.rectangle([0, 1536, 512, 2048], fill=(230, 222, 208))
    for r_idx in range(2):
        for c_idx in range(2):
            bx0 = c_idx * 256
            by0 = 1536 + r_idx * 256
            # Horizontal concrete floor slab band
            da.rectangle([bx0, by0 + 228, bx0 + 256, by0 + 256], fill=(208, 202, 192))
            # Recessed shaded loggia alcove
            da.rectangle([bx0 + 22, by0 + 22, bx0 + 234, by0 + 226], fill=(142, 138, 132), outline=(188, 182, 174), width=3)
            # Sliding balcony glass doors
            da.rectangle([bx0 + 36, by0 + 34, bx0 + 168, by0 + 216], fill=(58, 78, 94), outline=(218, 222, 226), width=4)
            da.line([(bx0 + 102, by0 + 34), (bx0 + 102, by0 + 216)], fill=(218, 222, 226), width=4)
            # Warm lit apartments at night (varied pattern!)
            if (r_idx + c_idx) % 2 == 0:
                de.rectangle([bx0 + 40, by0 + 38, bx0 + 164, by0 + 210], fill=(210, 166, 92))
            else:
                de.rectangle([bx0 + 40, by0 + 38, bx0 + 164, by0 + 210], fill=(42, 48, 56))
            # Compact AC condenser box tucked on right of loggia
            da.rectangle([bx0 + 178, by0 + 132, bx0 + 224, by0 + 174], fill=(224, 226, 228), outline=(142, 146, 150), width=2)
            da.ellipse([bx0 + 186, by0 + 140, bx0 + 210, by0 + 164], fill=(76, 80, 86))
            # Dark gray steel balcony balustrade across lower half
            da.rectangle([bx0 + 20, by0 + 148, bx0 + 236, by0 + 156], fill=(54, 58, 64))
            for rx in range(bx0 + 28, bx0 + 232, 18):
                da.line([(rx, by0 + 156), (rx, by0 + 226)], fill=(58, 62, 68), width=3)

    # 3B-top (x: 512..1024, y: 1536..1792): Blue-White Corrugated Industrial Factory Wall
    da.rectangle([512, 1536, 1024, 1792], fill=(226, 232, 238))
    for cx in range(512, 1024, 14):
        da.rectangle([cx, 1536, cx + 6, 1792], fill=(240, 244, 248))
        da.rectangle([cx + 7, 1536, cx + 11, 1792], fill=(198, 206, 216))
    # Bold cobalt-blue horizontal factory corporate ribbon & clerestory skylight band
    da.rectangle([512, 1624, 1024, 1672], fill=(22, 86, 168))
    for wx in range(532, 1004, 118):
        da.rectangle([wx, 1556, wx + 92, 1608], fill=(104, 144, 172), outline=(66, 78, 90), width=3)
        de.rectangle([wx + 4, 1560, wx + 88, 1604], fill=(166, 174, 162))
    # Lower concrete factory dado band
    da.rectangle([512, 1736, 1024, 1792], fill=(154, 158, 162))

    # 3B-BL (x: 512..768, y: 1792..2048): Silver-Blue Corrugated Barrel Factory Roof
    da.rectangle([512, 1792, 768, 2048], fill=(182, 198, 214))
    for rx in range(512, 768, 12):
        da.rectangle([rx, 1792, rx + 5, 2048], fill=(206, 220, 234))
        da.rectangle([rx + 6, 1792, rx + 9, 2048], fill=(148, 166, 184))
    for ry in (1856, 1920, 1984):
        da.line([(512, ry), (768, ry)], fill=(134, 150, 168), width=2)

    # 3B-BR (x: 768..1024, y: 1792..2048): Terracotta Corrugated Tin Roof Sheet
    da.rectangle([768, 1792, 1024, 2048], fill=(166, 62, 42))
    for rx in range(768, 1024, 12):
        da.rectangle([rx, 1792, rx + 5, 2048], fill=(188, 78, 54))
        da.rectangle([rx + 6, 1792, rx + 9, 2048], fill=(128, 42, 28))

    # 3C-top (x: 1024..1536, y: 1536..1792): 3 Colorful Striped Retractable Awnings (mai hien di dong)
    awn_specs = [
        (1024, 1194, (206, 36, 36), (246, 246, 244)),   # Red & White
        (1194, 1365, (24, 96, 186), (246, 248, 252)),   # Blue & White (also sidewalk cafe umbrella!)
        (1365, 1536, (26, 138, 68), (246, 208, 46)),    # Green & Yellow
    ]
    for ax0, ax1, c1, c2 in awn_specs:
        stripe_w = 24
        idx = 0
        for sx in range(ax0, ax1, stripe_w):
            col = c1 if (idx % 2 == 0) else c2
            da.rectangle([sx, 1536, min(ax1, sx + stripe_w), 1792], fill=col)
            idx += 1
        # Subtle scalloped awning valance border along bottom edge
        da.rectangle([ax0, 1770, ax1, 1792], fill=c1)

    # 3C-bot (x: 1024..1536, y: 1792..2048): 4 Bright Vertical Hanging Signs (bien vay, 128x256 each)
    vsigns = [
        (1024, (198, 28, 28),  (255, 232, 72),  ["CƠM", "TẤM", "NƯỚNG"]),
        (1152, (16, 128, 82),  (255, 255, 255), ["NHÀ", "THUỐC", "24H"]),
        (1280, (142, 58, 26),  (255, 230, 128), ["CÀ", "PHÊ", "NGON"]),
        (1408, (240, 184, 24), (178, 20, 20),   ["VÁ", "VỎ", "XE"]),
    ]
    for vx0, bg, fg, lines in vsigns:
        da.rectangle([vx0 + 4, 1796, vx0 + 124, 2044], fill=bg, outline=(252, 252, 248), width=5)
        de.rectangle([vx0 + 8, 1800, vx0 + 120, 2040], fill=tuple(max(18, int(c * 0.78)) for c in bg))
        for li, line_txt in enumerate(lines):
            ly0 = 1814 + li * 74
            fsz = 22 if len(line_txt) >= 5 else 27
            draw_centered(da, (vx0 + 8, ly0, vx0 + 120, ly0 + 68), line_txt, get_font(fsz, True), fg)
            draw_centered(de, (vx0 + 8, ly0, vx0 + 120, ly0 + 68), line_txt, get_font(fsz, True), fg)

    # 3D-top-left (x: 1536..1792, y: 1536..1860): Warm Ochre/Terracotta Saigon Corner Facade
    da.rectangle([1536, 1536, 1792, 1860], fill=(214, 166, 108))
    da.rectangle([1536, 1536, 1792, 1558], fill=(238, 224, 198))  # Molded cornice trim
    da.rectangle([1536, 1838, 1792, 1860], fill=(184, 134, 82))
    for wx in (1564, 1680):
        da.rounded_rectangle([wx, 1584, wx + 84, 1804], radius=38, fill=(52, 74, 82), outline=(238, 226, 204), width=5)
        de.rounded_rectangle([wx + 8, 1592, wx + 76, 1796], radius=32, fill=(196, 150, 82))
        da.line([(wx + 42, 1586), (wx + 42, 1802)], fill=(238, 226, 204), width=4)
        da.line([(wx + 4, 1692), (wx + 80, 1692)], fill=(238, 226, 204), width=4)

    # 3D-top-right (x: 1792..2048, y: 1536..1860): Modern White-Glass Showroom Upper Facade
    da.rectangle([1792, 1536, 2048, 1860], fill=(238, 242, 246))
    for wx in (1810, 1934):
        da.rectangle([wx, 1564, wx + 96, 1824], fill=(64, 102, 126), outline=(176, 186, 196), width=4)
        da.polygon([(wx + 8, 1818), (wx + 44, 1570), (wx + 66, 1570), (wx + 30, 1818)], fill=(102, 144, 168))
        de.rectangle([wx + 6, 1570, wx + 90, 1818], fill=(138, 148, 142))
    da.rectangle([1792, 1536, 2048, 1554], fill=(208, 214, 222))

    # 3D-bottom swatch strip (x: 1536..2048, y: 1860..2048): 8 Utility/Workshop/Sidewalk Swatches (64px wide each)
    swatches = [
        (1536, (218, 224, 232), (0, 0, 0),       "inox"),      # Shiny stainless-steel Inox (water tanks & benches)
        (1600, (194, 34, 34),   (0, 0, 0),       "red"),       # Red tool cabinet / oil drum / plastic stool
        (1664, (24, 88, 174),   (0, 0, 0),       "blue"),      # Royal blue trim / oil drum / plastic stool
        (1728, (202, 92, 48),   (0, 0, 0),       "terra"),     # Terracotta stair-core accent stripe
        (1792, (28, 142, 76),   (0, 0, 0),       "green"),     # Emerald trash bin / accent
        (1856, (148, 152, 156), (0, 0, 0),       "concrete"),  # Concrete gray / workshop plinth
        (1920, (36, 38, 42),    (0, 0, 0),       "darksteel"), # Dark steel / rubber tires / telecom coil
        (1984, (255, 248, 226), (255, 242, 198), "led"),       # Warm white LED ceiling tubes!
    ]
    for sx0, col_a, col_e, tag in swatches:
        da.rectangle([sx0, 1860, sx0 + 64, 2048], fill=col_a)
        if tag == "inox":
            # Brushed metallic specular sheen bands for shiny rooftop water tanks!
            da.rectangle([sx0 + 12, 1860, sx0 + 26, 2048], fill=(246, 250, 254))
            da.rectangle([sx0 + 38, 1860, sx0 + 48, 2048], fill=(186, 194, 204))
            for iy in range(1876, 2044, 24):
                da.line([(sx0, iy), (sx0 + 64, iy)], fill=(172, 180, 190), width=2)
        elif tag == "red":
            # Drawer seams for red workshop tool cabinets
            for dy in range(1890, 2040, 32):
                da.line([(sx0 + 6, dy), (sx0 + 58, dy)], fill=(138, 18, 18), width=3)
                da.line([(sx0 + 20, dy - 10), (sx0 + 44, dy - 10)], fill=(228, 232, 236), width=3)
        elif tag == "concrete":
            for cy in range(1884, 2044, 40):
                da.line([(sx0, cy), (sx0 + 64, cy)], fill=(132, 136, 140), width=2)
        if any(c > 0 for c in col_e):
            de.rectangle([sx0 + 2, 1862, sx0 + 62, 2046], fill=col_e)

    # Crisp LANCZOS downsample + mild unsharp on albedo for readable Vietnamese lettering at 1024x1024
    alb_1024 = resize_sq(alb, 1024).filter(ImageFilter.UnsharpMask(radius=0.75, percent=45, threshold=2))
    emi_256 = resize_sq(emi, 256)

    p_alb = os.path.join(TEX_DIR, "vn_buildings_variety_albedo.jpg")
    p_emi = os.path.join(TEX_DIR, "vn_buildings_variety_emissive.png")
    save_jpeg_clean(alb_1024, p_alb, quality=88)
    save_png_clean(emi_256, p_emi)
    print(f"[TEX] Built vn_buildings_variety_albedo.jpg (1024x1024) & emissive.png (256x256)")
    return [p_alb, p_emi]


# ===========================================================================
# PART 2: BLENDER 5.3 REV 3 GLB BUILDERS (12 Upgraded/New Assets)
# ===========================================================================
def build_all_rev3_glbs() -> list:
    """Build and export all 12 v0.2.0 Rev 3 Living City GLBs via Blender 5.3."""
    import bmesh
    import bpy

    if SCRIPT_DIR not in sys.path:
        sys.path.insert(0, SCRIPT_DIR)
    import glb_common as gc

    req_tex = ("vn_buildings_variety_albedo.jpg", "vn_buildings_variety_emissive.png")
    if any(not os.path.isfile(os.path.join(TEX_DIR, fn)) for fn in req_tex):
        print("[REV3] Missing variety textures; invoking system Python to generate them...")
        subprocess.check_call(["python", os.path.abspath(__file__), "--textures-only"])

    # --- UV Rects for vn_buildings_variety_* (2048 master reference) ---
    UV_V_BXMD_SIGN   = gc.uv_rect(   4,    4, 1020,  140, 2048, 2)
    UV_V_GATE_SIGN   = gc.uv_rect(   4,  152, 1020,  276, 2048, 2)
    UV_V_GARA_SIGN   = gc.uv_rect(   4,  288, 1020,  412, 2048, 2)
    UV_V_BAY_1       = gc.uv_rect(   4,  424,  252,  508, 2048, 2)
    UV_V_BAY_2       = gc.uv_rect( 260,  424,  508,  508, 2048, 2)
    UV_V_BAY_3       = gc.uv_rect( 516,  424,  764,  508, 2048, 2)
    UV_V_BAY_4       = gc.uv_rect( 772,  424, 1020,  508, 2048, 2)
    UV_V_GLASS_CW    = gc.uv_rect(1028,    4, 1532,  508, 2048, 3)
    UV_V_WHITE_ALU   = gc.uv_rect(1540,    4, 1788,  252, 2048, 3)
    UV_V_SKYLIGHT    = gc.uv_rect(1796,    4, 2044,  252, 2048, 3)
    UV_V_GUARDHOUSE  = gc.uv_rect(1540,  260, 1788,  380, 2048, 2)
    UV_V_STREET_SIGN = gc.uv_rect(1796,  260, 2044,  312, 2048, 2)
    UV_V_ELEC_CAB    = gc.uv_rect(1796,  322, 2044,  382, 2048, 2)
    UV_V_BOOM_STRIPE = gc.uv_rect(1540,  388, 1788,  508, 2048, 3)
    UV_V_HAZ_STRIPE  = gc.uv_rect(1796,  388, 2044,  508, 2048, 3)

    # Row 1: Modern storefronts (sign + lower shopfront)
    UV_V_SIGN_SHOW   = gc.uv_rect(   6,  518,  506,  634, 2048, 2)
    UV_V_SHOP_SHOW   = gc.uv_rect(   4,  642,  508, 1020, 2048, 3)
    UV_V_SIGN_PHARM  = gc.uv_rect( 518,  518, 1018,  634, 2048, 2)
    UV_V_SHOP_PHARM  = gc.uv_rect( 516,  642, 1020, 1020, 2048, 3)
    UV_V_SIGN_CAFE   = gc.uv_rect(1030,  518, 1530,  634, 2048, 2)
    UV_V_SHOP_CAFE   = gc.uv_rect(1028,  642, 1532, 1020, 2048, 3)
    UV_V_SIGN_BANK   = gc.uv_rect(1542,  518, 2042,  634, 2048, 2)
    UV_V_SHOP_BANK   = gc.uv_rect(1540,  642, 2044, 1020, 2048, 3)

    # Row 2: Suburban shops (sign + lower shopfront)
    UV_V_SIGN_COM    = gc.uv_rect(   6, 1030,  506, 1150, 2048, 2)
    UV_V_SHOP_COM    = gc.uv_rect(   4, 1156,  508, 1532, 2048, 3)
    UV_V_SIGN_VONG   = gc.uv_rect( 518, 1030, 1018, 1150, 2048, 2)
    UV_V_SHOP_VONG   = gc.uv_rect( 516, 1156, 1020, 1532, 2048, 3)
    UV_V_SIGN_VAVO   = gc.uv_rect(1030, 1030, 1530, 1150, 2048, 2)
    UV_V_SHOP_VAVO   = gc.uv_rect(1028, 1156, 1532, 1532, 2048, 3)
    UV_V_SIGN_VLXD   = gc.uv_rect(1542, 1030, 2042, 1150, 2048, 2)
    UV_V_SHOP_VLXD   = gc.uv_rect(1540, 1156, 2044, 1532, 2048, 3)

    # Row 3: Apartment, Factory, Awnings, Vertical Signs, Facades & Swatches
    UV_V_APT_LOGGIA  = gc.uv_rect(   4, 1540,  508, 2044, 2048, 3)
    UV_V_FACT_WALL   = gc.uv_rect( 516, 1540, 1020, 1788, 2048, 3)
    UV_V_ROOF_SILVER = gc.uv_rect( 516, 1796,  764, 2044, 2048, 3)
    UV_V_ROOF_TERRA  = gc.uv_rect( 772, 1796, 1020, 2044, 2048, 3)
    UV_V_AWN_RED     = gc.uv_rect(1028, 1540, 1190, 1788, 2048, 3)
    UV_V_AWN_BLUE    = gc.uv_rect(1198, 1540, 1361, 1788, 2048, 3)
    UV_V_AWN_GREEN   = gc.uv_rect(1369, 1540, 1532, 1788, 2048, 3)
    UV_V_VSIGN_COM   = gc.uv_rect(1028, 1798, 1148, 2042, 2048, 2)
    UV_V_VSIGN_PHARM = gc.uv_rect(1156, 1798, 1276, 2042, 2048, 2)
    UV_V_VSIGN_CAFE  = gc.uv_rect(1284, 1798, 1404, 2042, 2048, 2)
    UV_V_VSIGN_VAVO  = gc.uv_rect(1412, 1798, 1532, 2042, 2048, 2)
    UV_V_FAC_OCHRE   = gc.uv_rect(1540, 1540, 1788, 1856, 2048, 3)
    UV_V_FAC_MODGLS  = gc.uv_rect(1796, 1540, 2044, 1856, 2048, 3)
    UV_V_SW_INOX     = gc.uv_rect(1540, 1866, 1596, 2042, 2048, 2)
    UV_V_SW_RED      = gc.uv_rect(1604, 1866, 1660, 2042, 2048, 2)
    UV_V_SW_BLUE     = gc.uv_rect(1668, 1866, 1724, 2042, 2048, 2)
    UV_V_SW_TERRA    = gc.uv_rect(1732, 1866, 1788, 2042, 2048, 2)
    UV_V_SW_GREEN    = gc.uv_rect(1796, 1866, 1852, 2042, 2048, 2)
    UV_V_SW_CONC     = gc.uv_rect(1860, 1866, 1916, 2042, 2048, 2)
    UV_V_SW_DARK     = gc.uv_rect(1924, 1866, 1980, 2042, 2048, 2)
    UV_V_SW_LED      = gc.uv_rect(1988, 1866, 2044, 2042, 2048, 2)

    # --- Reused Building Atlas UV Rects (2048x2048 vn_buildings_atlas_*) ---
    UV_SIGN_PHO         = gc.uv_rect(  10,   12,  502,  148, 2048, 3)
    UV_SIGN_CAFE        = gc.uv_rect( 522,   12, 1014,  148, 2048, 3)
    UV_SIGN_GROCERY     = gc.uv_rect(1034,   12, 1526,  148, 2048, 3)
    UV_SIGN_COMTAM      = gc.uv_rect(1546,   12, 2038,  132, 2048, 3)
    UV_SHOP_PHO_LOW     = gc.uv_rect(   4,  208,  508,  508, 2048, 3)
    UV_SHOP_CAFE_LOW    = gc.uv_rect( 516,  154, 1020,  508, 2048, 3)
    UV_SHOP_GROCERY_LOW = gc.uv_rect(1028,  154, 1532,  508, 2048, 3)
    UV_SHOP_COMTAM_LOW  = gc.uv_rect(1540,  136, 2044,  356, 2048, 3)
    UV_FAC_CREAM        = gc.uv_rect(   0,  512,  512, 1024, 2048, 4)
    UV_FAC_TILED        = gc.uv_rect( 512,  512, 1024, 1024, 2048, 4)
    UV_FAC_MINT         = gc.uv_rect(1024,  512, 1536, 1024, 2048, 4)
    UV_FAC_OCHRE        = gc.uv_rect(1536,  512, 2048, 1024, 2048, 4)
    UV_ROOF_BLUE        = gc.uv_rect(   0, 1024,  512, 1536, 2048, 4)
    UV_ROOF_RED         = gc.uv_rect( 512, 1024, 1024, 1536, 2048, 4)
    UV_WALL_CEMENT      = gc.uv_rect(   0, 1536,  512, 2048, 2048, 4)
    UV_WALL_STUCCO      = gc.uv_rect( 512, 1536, 1024, 2048, 2048, 4)
    UV_TRIM_INOX        = gc.uv_rect(1536, 1536, 2048, 1660, 2048, 4)
    UV_TRIM_IRON        = gc.uv_rect(1536, 1668, 2048, 1788, 2048, 4)
    UV_TRIM_CONC        = gc.uv_rect(1536, 1796, 2048, 1916, 2048, 4)
    UV_TRIM_GLOW        = gc.uv_rect(1536, 1924, 2048, 2044, 2048, 4)

    # --- Reused Street Props Atlas UV Rects (1024 reference) ---
    UV_TL_DARK  = gc.uv_rect(646, 162, 766, 246, 1024, 2)
    UV_TL_STEEL = gc.uv_rect(646, 256, 766, 334, 1024, 2)

    # --- Material Factories ---
    def make_variety_mat(name: str = "mat_vn_buildings_variety", emission_strength: float = 0.92, metallic: float = 0.08, roughness: float = 0.56):
        return gc.make_pbr_mat(
            name=name,
            albedo_file="vn_buildings_variety_albedo.jpg",
            emissive_file="vn_buildings_variety_emissive.png",
            metallic=metallic,
            roughness=roughness,
            emission_strength=emission_strength,
        )

    def make_buildings_atlas_mat(emission_strength: float = 0.65):
        return gc.make_pbr_mat(
            name="mat_vn_buildings_atlas",
            albedo_file="vn_buildings_atlas_albedo.jpg",
            normal_file="vn_buildings_atlas_normal.png",
            orm_file="vn_buildings_atlas_orm.png",
            emissive_file="vn_buildings_atlas_emissive.png",
            emission_strength=emission_strength,
            normal_strength=0.90,
        )

    def make_street_props_mat(name: str = "mat_street_props", emission_strength: float = 0.0, metallic: float = 0.28, roughness: float = 0.42):
        return gc.make_pbr_mat(
            name=name,
            albedo_file="vn_street_props_atlas_albedo.jpg",
            emissive_file="vn_street_props_atlas_emissive.png" if emission_strength > 0.0 else None,
            metallic=metallic,
            roughness=roughness,
            emission_strength=emission_strength,
        )

    def make_led_mat(name: str = "mat_warm_led_strip", strength: float = 2.6):
        return gc.make_pbr_mat(
            name=name,
            albedo_file=None,
            base_color=(1.0, 0.97, 0.88, 1.0),
            metallic=0.0,
            roughness=0.22,
            emission_color=(1.0, 0.95, 0.82, 1.0),
            emission_strength=strength,
        )

    # --- Reusable Architectural Helpers ---
    def add_retractable_awning(bm, cx: float, y_back: float, y_front: float, z_back: float, z_front: float, width: float, uv_top, mat_idx: int, uv_under):
        """Sloped Vietnamese retractable canvas awning (mai hien di dong) with front valance."""
        hw = width * 0.5
        gc.bm_add_quad_g(bm, (cx - hw, y_front, z_front), (cx + hw, y_front, z_front),
                         (cx + hw, y_back, z_back), (cx - hw, y_back, z_back), uv_top, mat_idx)
        gc.bm_add_quad_g(bm, (cx - hw, y_front - 0.24, z_front), (cx + hw, y_front - 0.24, z_front),
                         (cx + hw, y_front, z_front), (cx - hw, y_front, z_front), uv_top, mat_idx)
        gc.bm_add_quad_g(bm, (cx - hw, y_back - 0.06, z_back), (cx + hw, y_back - 0.06, z_back),
                         (cx + hw, y_front - 0.06, z_front), (cx - hw, y_front - 0.06, z_front), uv_under, mat_idx)

    def add_vertical_sign(bm, x: float, y_center: float, z_wall: float, proj: float, height: float, uv_sign, mat_idx: int, uv_frame):
        """Projecting vertical Vietnamese hanging sign (bien vay) readable on both -X and +X faces."""
        zc = z_wall + proj * 0.5 + 0.14
        # Slim steel mounting brackets
        gc.bm_add_box_uv_g(bm, (x, y_center + height * 0.36, z_wall + 0.10), (0.04, 0.04, 0.22), mat_idx, uv_frame)
        gc.bm_add_box_uv_g(bm, (x, y_center - height * 0.36, z_wall + 0.10), (0.04, 0.04, 0.22), mat_idx, uv_frame)
        gc.bm_add_box_uv_g(
            bm, (x, y_center, zc), (0.12, height, proj), mat_idx,
            uv_left=uv_sign, uv_right=uv_sign,
            uv_front=uv_frame, uv_back=uv_frame,
            uv_top=uv_frame, uv_bottom=uv_frame,
        )

    def add_inox_water_tank(bm, cx: float, y_base: float, cz: float, mat_idx: int, uv_inox, uv_frame):
        """Iconic shiny cylindrical stainless-steel VN rooftop water tank (bon nuoc inox)."""
        gc.bm_add_box_uv_g(bm, (cx, y_base + 0.28, cz), (0.76, 0.56, 1.06), mat_idx, uv_frame, skip_bottom=True)
        gc.bm_add_cyl_uv_g(bm, (cx, y_base + 0.96, cz), 0.46, 0.46, 1.42, axis_g="Z", segs=8, mat_idx=mat_idx, uv_box=uv_inox)

    def add_balcony_compact(bm, cx: float, y_slab: float, z_wall: float, width: float, proj: float, mat_idx: int, uv_slab, uv_rail, uv_panel=None):
        zc = z_wall + proj * 0.5
        rail_h = 0.88
        z_out = z_wall + proj - 0.04
        gc.bm_add_box_uv_g(bm, (cx, y_slab + 0.08, zc), (width, 0.16, proj), mat_idx, uv_slab)
        gc.bm_add_box_uv_g(bm, (cx, y_slab + 0.16 + rail_h, z_out), (width, 0.06, 0.06), mat_idx, uv_rail)
        if uv_panel is not None:
            gc.bm_add_box_uv_g(bm, (cx, y_slab + 0.16 + rail_h * 0.48, z_out), (width - 0.10, rail_h - 0.12, 0.04), mat_idx, uv_panel)
        else:
            gc.bm_add_box_uv_g(bm, (cx, y_slab + 0.26, z_out), (width, 0.045, 0.045), mat_idx, uv_rail)
            hw = width * 0.5
            for px in (cx - hw + 0.06, cx - hw * 0.34, cx + hw * 0.34, cx + hw - 0.06):
                gc.bm_add_box_uv_g(bm, (px, y_slab + 0.16 + rail_h * 0.5, z_out), (0.045, rail_h, 0.045), mat_idx, uv_rail)

    def add_pitched_roof(bm, cx: float, y_eave: float, y_ridge: float, cz: float, width: float, depth: float, mat_idx: int, uv_roof, uv_gable, uv_trim):
        hw = width * 0.5
        hd = depth * 0.5 + 0.28
        z_f, z_b = cz + hd, cz - hd
        gc.bm_add_quad_g(bm, (cx - hw, y_eave, z_f), (cx + hw, y_eave, z_f),
                         (cx + hw, y_ridge, cz), (cx - hw, y_ridge, cz), uv_roof, mat_idx)
        gc.bm_add_quad_g(bm, (cx + hw, y_eave, z_b), (cx - hw, y_eave, z_b),
                         (cx - hw, y_ridge, cz), (cx + hw, y_ridge, cz), uv_roof, mat_idx)
        gc.bm_add_quad_g(bm, (cx - hw, y_eave - 0.10, z_f), (cx + hw, y_eave - 0.10, z_f),
                         (cx + hw, y_eave, z_f), (cx - hw, y_eave, z_f), uv_trim, mat_idx)
        gc.bm_add_quad_g(bm, (cx + hw, y_eave - 0.10, z_b), (cx - hw, y_eave - 0.10, z_b),
                         (cx - hw, y_eave, z_b), (cx + hw, y_eave, z_b), uv_trim, mat_idx)
        uv_layer = bm.loops.layers.uv.verify()
        u0, v0, u1, v1 = uv_gable
        whd = depth * 0.5
        for pts in (
            [(cx + hw, y_eave, cz + whd), (cx + hw, y_eave, cz - whd), (cx + hw, y_ridge - 0.02, cz)],
            [(cx - hw, y_eave, cz - whd), (cx - hw, y_eave, cz + whd), (cx - hw, y_ridge - 0.02, cz)],
        ):
            f = bm.faces.new([bm.verts.new(gc.g2b(*p)) for p in pts])
            f.material_index = mat_idx
            for lp, uv in zip(f.loops, ((u0, v0), (u1, v0), (0.5 * (u0 + u1), v1))):
                lp[uv_layer].uv = uv

    # -----------------------------------------------------------------------
    # 1. hero_bxmd_moi_terminal.glb (UPGRADED — Street-View Authentic sv_ref_03/05/10)
    #    54m W pure-white airport terminal + recessed gridded blue-silver glass curtain wall
    #    + bold royal-blue "BEN XE MIEN DONG Moi" fascia + waffle skylight roof grid
    #    + slim steel-and-glass front canopy (Y >= 5.85m!) + flanking steel-pillar boarding wings
    #    + hanging blue route boards + waiting benches! Drive apron Z > +3.2 strictly clear < Y=5.85m!
    # -----------------------------------------------------------------------
    def build_bxmd_moi_terminal():
        gc.clear_scene_safely()
        m_var = make_variety_mat("mat_bxmd_variety", emission_strength=0.78, metallic=0.14, roughness=0.38)  # mat 0
        m_led = make_led_mat("mat_bxmd_canopy_led", strength=2.6)  # mat 1
        bm = bmesh.new()

        # Raised white granite podium under hall core & inner boarding curb (Z: -11.5..+3.1, Y: 0..0.32m)
        gc.bm_add_box_uv_g(bm, (0.0, 0.16, -4.20), (54.0, 0.32, 14.60), 0, UV_V_SW_CONC, skip_bottom=True)

        # Recessed Full-Height Gridded Blue-Silver Glass Curtain Wall Core (X: -20.6..+20.6, Z: -11.2..+1.95, Y: 0.32..11.6m)
        # Tiled in 4 clean bays across front +Z so the architectural glass grid looks razor-sharp like sv_ref_03!
        gc.bm_add_box_uv_g(
            bm, (0.0, 5.96, -4.65), (41.2, 11.28, 13.10), 0,
            uv_front=UV_V_GLASS_CW, uv_back=UV_V_GLASS_CW,
            uv_left=UV_V_WHITE_ALU, uv_right=UV_V_WHITE_ALU,
            uv_top=UV_V_WHITE_ALU, skip_bottom=True,
        )
        # 5 crisp front glass curtain wall sub-bays slightly proud (+Z = +1.96) for high-res grid density
        for bi in range(5):
            bx0 = -20.5 + bi * 8.2
            bxc = bx0 + 4.1
            gc.bm_add_quad_g(bm, (bx0, 0.35, 1.98), (bx0 + 8.2, 0.35, 1.98),
                             (bx0 + 8.2, 11.55, 1.98), (bx0, 11.55, 1.98), UV_V_GLASS_CW, 0)
        # Crisp white vertical structural piers & horizontal floor-slab mullions across the recessed glass curtain wall
        for mx in (-20.5, -16.4, -12.3, -8.2, -4.1, 0.0, 4.1, 8.2, 12.3, 16.4, 20.5):
            gc.bm_add_box_uv_g(bm, (mx, 5.95, 2.08), (0.34, 11.30, 0.42), 0, UV_V_WHITE_ALU, skip_bottom=True)
        for fy in (4.10, 7.80):
            gc.bm_add_box_uv_g(bm, (0.0, fy, 2.10), (41.2, 0.32, 0.44), 0, UV_V_WHITE_ALU)

        # Pure-White Architectural Outer Portal Wings (X: -27.0..-20.4 & +20.4..+27.0, Z: -11.5..+2.8, Y: 0.32..14.5m)
        # Signature clean airport monolith silhouette from sv_ref_03.png & sv_ref_10.png!
        for side in (-1.0, 1.0):
            wx = side * 23.70
            gc.bm_add_box_uv_g(bm, (wx, 7.41, -4.35), (6.60, 14.18, 14.30), 0, UV_V_WHITE_ALU, skip_bottom=True)
            # Subtle recessed architectural shadow frame on wing face & outer side wall
            gc.bm_add_box_uv_g(bm, (wx, 8.60, 2.83), (4.60, 7.60, 0.08), 0, UV_V_SW_CONC)
            # Ground-floor glazed colonnade pass-through openings on wing sides
            gc.bm_add_box_uv_g(bm, (side * 27.03, 2.15, -4.20), (0.08, 3.60, 11.40), 0, UV_V_GLASS_CW)

        # Bold Pure-White Upper Roof Fascia Beam spanning full 54.0m (Y: 11.45..14.50m, Z: +1.70..+2.82m)
        gc.bm_add_box_uv_g(bm, (0.0, 12.975, 2.26), (54.0, 3.05, 1.12), 0, UV_V_WHITE_ALU)
        # Rear & side perimeter roof parapet walls enclosing the waffle skylight roof
        gc.bm_add_box_uv_g(bm, (0.0, 13.00, -11.10), (54.0, 3.00, 0.80), 0, UV_V_WHITE_ALU)
        # Bold Royal-Blue "BEN XE MIEN DONG Moi" Roof-Fascia Signage on Front +Z (sv_ref_03 & sv_ref_10!)
        gc.bm_add_quad_g(bm, (-14.5, 11.75, 2.85), (14.5, 11.75, 2.85),
                         (14.5, 14.20, 2.85), (-14.5, 14.20, 2.85), UV_V_BXMD_SIGN, 0)

        # Iconic Airport Waffle Roof Skylight Grid (sv_ref_10.png, Y: 13.35..14.50m across X:-20.6..+20.6, Z:-10.7..+1.7)
        # Main roof deck slab at Y = 13.35m
        gc.bm_add_box_uv_g(bm, (0.0, 12.50, -4.50), (41.4, 1.60, 12.40), 0, UV_V_WHITE_ALU)
        # Transverse white concrete waffle roof beams (7 beams)
        for wx in (-18.0, -12.0, -6.0, 0.0, 6.0, 12.0, 18.0):
            gc.bm_add_box_uv_g(bm, (wx, 13.95, -4.50), (0.65, 1.10, 12.40), 0, UV_V_WHITE_ALU)
        # Longitudinal white concrete waffle roof beams (3 beams)
        for wz in (-8.2, -4.5, -0.8):
            gc.bm_add_box_uv_g(bm, (0.0, 13.95, wz), (41.2, 1.10, 0.65), 0, UV_V_WHITE_ALU)
        # Raised blue-silver skylight glass louver roofs over 6 alternating waffle bays
        for sx in (-15.0, -3.0, 9.0):
            for sz in (-6.35, -2.65):
                gc.bm_add_box_uv_g(
                    bm, (sx, 14.42, sz), (5.20, 0.24, 3.05), 0,
                    uv_top=UV_V_SKYLIGHT, uv_front=UV_V_WHITE_ALU, uv_back=UV_V_WHITE_ALU,
                    uv_left=UV_V_WHITE_ALU, uv_right=UV_V_WHITE_ALU, skip_bottom=True,
                )

        # Slim Steel-and-Glass Front Entrance Canopy (X: -20.8..+20.8, Z: +2.0..+10.5m, underside strictly Y = 5.88m >= 5.80m!)
        # Keep drive apron Z > +3.2m 100% CLEAR below Y = 5.85m!
        gc.bm_add_box_uv_g(
            bm, (0.0, 6.02, 6.25), (41.6, 0.28, 8.50), 0,
            uv_top=UV_V_SKYLIGHT, uv_bottom=UV_V_SKYLIGHT,
            uv_front=UV_V_WHITE_ALU, uv_back=UV_V_WHITE_ALU,
            uv_left=UV_V_WHITE_ALU, uv_right=UV_V_WHITE_ALU,
        )
        # Royal-blue sleek front canopy accent lip at Z = +10.52m
        gc.bm_add_box_uv_g(bm, (0.0, 6.02, 10.52), (41.6, 0.14, 0.05), 0, UV_V_SW_BLUE)
        # Steel outrigger canopy beams & diagonal tension tie-rods anchoring cleanly to facade (all Y >= 5.88m!)
        for cx in (-18.0, -12.0, -6.0, 0.0, 6.0, 12.0, 18.0):
            gc.bm_add_box_uv_g(bm, (cx, 5.92, 6.25), (0.16, 0.16, 8.30), 0, UV_V_SW_INOX)
            gc.bm_add_beam_g(bm, (cx, 7.85, 2.25), (cx, 6.14, 8.80), 0.07, 0, UV_V_SW_INOX)
            # Slender vertical white-steel colonnade columns tucked strictly along inner curb line Z = +2.85m (<= 3.1m!)
            gc.bm_add_cyl_uv_g(bm, (cx, 3.10, 2.85), 0.18, 0.16, 5.60, axis_g="Y", segs=8, mat_idx=0, uv_box=UV_V_WHITE_ALU)
        # Warm glowing LED downlight strips beneath front canopy (Y = 5.86m >= 5.80m!)
        for lx in (-15.0, -5.0, 5.0, 15.0):
            gc.bm_add_box_uv_g(bm, (lx, 5.86, 6.80), (7.60, 0.05, 0.26), 1, (0.0, 0.0, 1.0, 1.0))

        # 4 Hanging Blue Route Destination Boards under front canopy / inner curb line (Y = 5.92..6.55? Wait:
        # Place prominent route boards tucked safely at Z = +2.98m (strictly <= 3.1m, Y = 4.65..5.40m) AND facing +Z!)
        bay_uvs = [UV_V_BAY_1, UV_V_BAY_2, UV_V_BAY_3, UV_V_BAY_4]
        for bx, buv in zip((-15.0, -5.0, 5.0, 15.0), bay_uvs):
            gc.bm_add_box_uv_g(
                bm, (bx, 5.05, 2.98), (3.40, 0.78, 0.16), 0,
                uv_front=buv, uv_back=buv,
                uv_left=UV_V_SW_BLUE, uv_right=UV_V_SW_BLUE,
                uv_top=UV_V_SW_BLUE, uv_bottom=UV_V_SW_BLUE,
            )

        # Two Covered Steel-Pillar Passenger Boarding Bay Wings (sv_ref_05.png!)
        # Flanking Left (X: -36.5..-27.0) and Right (X: +27.0..+36.5) strictly at Z in [-8.6..+3.1m]
        # with high cantilevered eave overhang (Z: +3.1..+6.8m at Y >= 5.88m!) -> Z > +3.2m stays 100% clear < Y=5.85m!
        for side_idx, side in enumerate((-1.0, 1.0)):
            x_in = side * 27.0
            x_out = side * 36.6
            xc = 0.5 * (x_in + x_out)
            bw = abs(x_out - x_in)  # 9.6m wide wing
            # Raised passenger waiting curb platform (Z: -8.2..+2.95m, Y: 0.0..0.24m)
            gc.bm_add_box_uv_g(bm, (xc, 0.12, -2.625), (bw, 0.24, 11.15), 0, UV_V_SW_CONC, skip_bottom=True)
            # Galvanized steel boarding pillars tucked strictly inside Z <= +2.75m (Y: 0.24..5.95m)
            for px in (side * 29.2, side * 35.6):
                for pz in (-7.4, -2.4, 2.65):
                    gc.bm_add_cyl_uv_g(bm, (px, 3.10, pz), 0.14, 0.14, 5.72, axis_g="Y", segs=8, mat_idx=0, uv_box=UV_V_SW_INOX)
            # Sloped steel-sheet boarding wing roof (Y >= 5.88m everywhere, reaching Z: -8.6..+6.6m!)
            gc.bm_add_box_uv_g(
                bm, (xc, 6.08, -1.00), (bw + 0.4, 0.36, 15.20), 0,
                uv_top=UV_V_ROOF_SILVER, uv_bottom=UV_V_SW_INOX,
                uv_front=UV_V_SW_BLUE, uv_back=UV_V_WHITE_ALU,
                uv_left=UV_V_WHITE_ALU, uv_right=UV_V_WHITE_ALU,
            )
            # Warm LED boarding bay ceiling strip at Y = 5.88m
            gc.bm_add_box_uv_g(bm, (xc, 5.88, -1.00), (bw - 1.6, 0.05, 11.00), 1, (0.0, 0.0, 1.0, 1.0))
            # Hanging blue route destination boards under each boarding wing (Z = +2.70m, Y = 4.55..5.30m)
            buv_wing = UV_V_BAY_1 if side < 0 else UV_V_BAY_4
            gc.bm_add_box_uv_g(
                bm, (xc, 4.92, 2.70), (3.20, 0.74, 0.16), 0,
                uv_front=buv_wing, uv_back=buv_wing,
                uv_left=UV_V_SW_BLUE, uv_right=UV_V_SW_BLUE,
                uv_top=UV_V_SW_BLUE, uv_bottom=UV_V_SW_BLUE,
            )
            # Stainless-steel passenger waiting benches on the raised curb (Z = -4.8 and Z = +0.2, strictly Z <= 2.9m!)
            for bz in (-4.8, 0.2):
                gc.bm_add_box_uv_g(bm, (xc, 0.68, bz), (3.60, 0.08, 0.52), 0, UV_V_SW_INOX)
                gc.bm_add_box_uv_g(bm, (xc, 1.04, bz - 0.24), (3.60, 0.38, 0.06), 0, UV_V_SW_INOX)
                for lx in (xc - 1.4, xc, xc + 1.4):
                    gc.bm_add_box_uv_g(bm, (lx, 0.44, bz), (0.08, 0.42, 0.44), 0, UV_V_SW_DARK)

        # Front concourse stainless waiting benches tucked flush along inner curb (Z = +2.45m, strictly <= 3.1m)
        for bx in (-13.5, -4.5, 4.5, 13.5):
            gc.bm_add_box_uv_g(bm, (bx, 0.72, 2.45), (3.20, 0.08, 0.48), 0, UV_V_SW_INOX)
            gc.bm_add_box_uv_g(bm, (bx, 1.06, 2.22), (3.20, 0.36, 0.06), 0, UV_V_SW_INOX)

        out_path = os.path.join(LANDMARKS_DIR, "hero_bxmd_moi_terminal.glb")
        return gc.export_world_glb(
            "Hero_BXMD_Moi_Terminal", bm, [m_var, m_led], out_path,
            smooth=False, recalc_normals=False,
        )

    # -----------------------------------------------------------------------
    # 2. hero_bxmd_gate.glb (NEW — Wide Modern White & Royal-Blue Terminal Portal Arch)
    #    X in [-10.5..+10.5], Z in [-2.6..+2.6], Y_min = 0.0, <= 2,200 tris
    #    CRITICAL CLEARANCE: |X| <= 7.0m (14.0m W) and Y: 0.0..6.35m MUST HAVE ZERO GEOMETRY!
    # -----------------------------------------------------------------------
    def build_bxmd_gate():
        gc.clear_scene_safely()
        m_var = make_variety_mat("mat_bxmd_gate_variety", emission_strength=1.45, metallic=0.18, roughness=0.38)  # mat 0
        m_led = make_led_mat("mat_bxmd_gate_led", strength=2.6)  # mat 1
        bm = bmesh.new()

        # 1. Twin Structural Portal Arch Legs & Space-Truss Uprights strictly at |X| in [7.25..7.68m] (|X| > 7.05m!)
        for side in (-1.0, 1.0):
            x_col = side * 7.46
            # Heavy white clad twin portal piers at Z = -0.82 and Z = +0.82 (Y: 0.0..8.35m)
            for cz in (-0.82, 0.82):
                gc.bm_add_box_uv_g(bm, (x_col, 4.175, cz), (0.42, 8.35, 0.42), 0, UV_V_WHITE_ALU, skip_bottom=True)
            # Royal-blue diagonal truss webbing bracing the twin portal legs (Y = 1.2..6.5m)
            for yi in range(4):
                y0 = 1.2 + yi * 1.3
                y1 = y0 + 1.3
                gc.bm_add_beam_g(bm, (x_col, y0, -0.78), (x_col, y1,  0.78), 0.11, 0, UV_V_SW_BLUE)
                gc.bm_add_beam_g(bm, (x_col, y0,  0.78), (x_col, y1, -0.78), 0.11, 0, UV_V_SW_BLUE)
            # Outer buttress pier at |X| = 10.18m supporting outer truss overhang (Y: 0.0..8.35m)
            gc.bm_add_box_uv_g(bm, (side * 10.18, 4.175, 0.0), (0.48, 8.35, 0.80), 0, UV_V_WHITE_ALU, skip_bottom=True)

            # 2. Security Guardhouse "TRAM BAO VE" strictly at |X| in [7.76..10.12m], Z in [-2.05..+2.05m], Y: 0..3.45m
            xg = side * 8.94
            gc.bm_add_box_uv_g(
                bm, (xg, 1.56, 0.0), (2.34, 3.12, 4.00), 0,
                uv_front=UV_V_GUARDHOUSE, uv_back=UV_V_GUARDHOUSE,
                uv_left=UV_V_GUARDHOUSE, uv_right=UV_V_GUARDHOUSE,
                uv_top=UV_V_WHITE_ALU, skip_bottom=True,
            )
            # Cantilevered guardhouse rain canopy staying strictly at |X| >= 7.62m!
            gc.bm_add_box_uv_g(bm, (side * 9.04, 3.26, 0.0), (2.82, 0.28, 4.80), 0, UV_V_SW_BLUE)

            # 3. Raised Vertical Red-White Boom Arm strictly at |X| >= 7.12m (ZERO geometry in |X| <= 7.05m!)
            # Motorized barrier cabinet at |X| = 7.42m (|X| in [7.24..7.60m]), Z = +1.35m, Y = 0.0..1.08m
            gc.bm_add_box_uv_g(bm, (side * 7.42, 0.54, 1.35), (0.36, 1.08, 0.36), 0, UV_V_SW_BLUE, skip_bottom=True)
            # Raised vertical red-white striped barrier boom arm at |X| = 7.18m (|X| in [7.13..7.23m], Y: 0.86..4.45m)
            gc.bm_add_box_uv_g(bm, (side * 7.18, 2.66, 1.35), (0.09, 3.58, 0.11), 0, UV_V_BOOM_STRIPE)

            # 4. Yellow-Black Protective Safety Bollards at |X| = 7.38m (|X| >= 7.29m!), Z = -2.25, -1.45, +2.25m
            for bz in (-2.25, -1.45, 2.25):
                gc.bm_add_cyl_uv_g(bm, (side * 7.38, 0.48, bz), 0.09, 0.09, 0.96, axis_g="Y", segs=8, mat_idx=0, uv_box=UV_V_HAZ_STRIPE)

        # 5. Overhead White & Royal-Blue Space-Truss Portal Arch Beam strictly at Y: 6.42..8.55m (>= 6.35m clear!)
        # Top & Bottom main chord beams spanning X: -10.5..+10.5
        for cz in (-0.92, 0.92):
            gc.bm_add_box_uv_g(bm, (0.0, 6.54, cz), (21.0, 0.24, 0.24), 0, UV_V_WHITE_ALU)
            gc.bm_add_box_uv_g(bm, (0.0, 8.28, cz), (21.0, 0.26, 0.26), 0, UV_V_WHITE_ALU)
        # Sleek curved-edge architectural white roof canopy crown capping the gate truss (Y = 8.38..8.62m, Z: -2.4..+2.4m)
        gc.bm_add_box_uv_g(bm, (0.0, 8.50, 0.0), (21.0, 0.24, 4.80), 0, UV_V_WHITE_ALU)
        gc.bm_add_box_uv_g(bm, (0.0, 8.42, 2.42), (21.0, 0.16, 0.06), 0, UV_V_SW_BLUE)
        gc.bm_add_box_uv_g(bm, (0.0, 8.42, -2.42), (21.0, 0.16, 0.06), 0, UV_V_SW_BLUE)
        # Overhead exposed steel truss diagonal struts along both ends & center
        for ix in range(-9, 9, 2):
            gc.bm_add_beam_g(bm, (float(ix), 6.56, 0.0), (float(ix + 2), 8.26, 0.0), 0.11, 0, UV_V_SW_INOX)
        # Bold Illuminated "CONG BEN XE MIEN DONG MOI" Signboard on BOTH +Z AND -Z faces (Y = 6.62..8.22m!)
        gc.bm_add_box_uv_g(
            bm, (0.0, 7.42, 0.0), (16.20, 1.60, 2.24), 0,
            uv_front=UV_V_GATE_SIGN, uv_back=UV_V_GATE_SIGN,
            uv_left=UV_V_SW_BLUE, uv_right=UV_V_SW_BLUE,
            uv_top=UV_V_WHITE_ALU, uv_bottom=UV_V_WHITE_ALU,
        )
        # Warm glowing underside gateway LED tubes (Y = 6.42m >= 6.35m!)
        for lx in (-4.2, 0.0, 4.2):
            gc.bm_add_box_uv_g(bm, (lx, 6.43, 0.0), (3.00, 0.05, 0.28), 1, (0.0, 0.0, 1.0, 1.0))

        out_path = os.path.join(LANDMARKS_DIR, "hero_bxmd_gate.glb")
        return gc.export_world_glb(
            "Hero_BXMD_Gate", bm, [m_var, m_led], out_path,
            smooth=False, recalc_normals=False,
        )

    # -----------------------------------------------------------------------
    # 3. hero_vn_repair_garage.glb (NEW — Authentic Heavy Coach Repair Workshop)
    #    X in [-12.0..+12.0], Z in [-9.5..+9.5], Y_min = 0.0, <= 3,200 tris
    #    CRITICAL DRIVE-THROUGH CLEARANCE: X in [-4.6..+4.6] (9.2m W) and Y: 0.0..5.85m
    #    MUST HAVE ZERO GEOMETRY INSIDE!
    # -----------------------------------------------------------------------
    def build_vn_repair_garage():
        gc.clear_scene_safely()
        m_var = make_variety_mat("mat_vn_garage_variety", emission_strength=1.35, metallic=0.16, roughness=0.46)  # mat 0
        m_led = make_led_mat("mat_garage_ceiling_led", strength=2.7)  # mat 1
        bm = bmesh.new()

        # 1. Heavy Steel Portal Columns strictly outside drive-through bay (X = -11.75, -5.00, +5.00, +11.75m!)
        #    Note: inner face of +-5.00m columns (width 0.36m) is at |X| = 4.82m (> 4.65m!)
        for cx in (-11.75, -5.00, 5.00, 11.75):
            for cz in (-8.80, -3.00, 3.00, 8.80):
                # Concrete column boot (Y: 0.0..0.80m) + blue steel H-column (Y: 0.80..6.15m)
                gc.bm_add_box_uv_g(bm, (cx, 0.40, cz), (0.44, 0.80, 0.44), 0, UV_V_HAZ_STRIPE, skip_bottom=True)
                gc.bm_add_box_uv_g(bm, (cx, 3.475, cz), (0.34, 5.35, 0.34), 0, UV_V_SW_BLUE)
        # Yellow-black low safety lane guide curbs strictly outside |X| >= 4.78m (Y: 0.0..0.14m)
        for sx in (-4.96, 4.96):
            gc.bm_add_box_uv_g(bm, (sx, 0.07, 0.0), (0.34, 0.14, 18.20), 0, UV_V_HAZ_STRIPE, skip_bottom=True)

        # 2. Outer Corrugated Blue-White Steel Side Walls (X = -11.90m and X = +11.90m, Y: 0.0..6.15m)
        for side in (-1.0, 1.0):
            gc.bm_add_box_uv_g(
                bm, (side * 11.90, 3.075, 0.0), (0.20, 6.15, 19.00), 0,
                uv_left=UV_V_FACT_WALL, uv_right=UV_V_FACT_WALL,
                uv_front=UV_V_SW_BLUE, uv_back=UV_V_SW_BLUE,
                uv_top=UV_V_SW_BLUE, skip_bottom=True,
            )

        # 3. High-Bay Arched/Pitched Corrugated Blue-Silver Steel Roof strictly at Y >= 6.02..8.80m!
        n_rx = 8
        xs_r = [-12.0 + 24.0 * (i / n_rx) for i in range(n_rx + 1)]
        ys_r = [6.15 + 2.65 * math.cos(0.5 * math.pi * (x / 12.0)) for x in xs_r]
        for i in range(n_rx):
            xa, xb = xs_r[i], xs_r[i + 1]
            ya, yb = ys_r[i], ys_r[i + 1]
            uv_r = UV_V_SKYLIGHT if (i in (2, 5)) else UV_V_ROOF_SILVER
            # Outer roof top (+Y) and underside soffit (-Y)
            gc.bm_add_quad_g(bm, (xa, ya,  9.50), (xb, yb,  9.50), (xb, yb, -9.50), (xa, ya, -9.50), uv_r, 0)
            gc.bm_add_quad_g(bm, (xb, yb - 0.12,  9.50), (xa, ya - 0.12,  9.50), (xa, ya - 0.12, -9.50), (xb, yb - 0.12, -9.50), UV_V_SW_CONC, 0)
        # Exposed steel roof trusses at Z = -8.8, -3.0, +3.0, +8.8m (bottom chord strictly at Y = 6.04m >= 5.95m!)
        for tz in (-8.80, -3.00, 3.00, 8.80):
            gc.bm_add_box_uv_g(bm, (0.0, 6.10, tz), (23.6, 0.18, 0.16), 0, UV_V_SW_DARK)
            for tx in (-8.4, -4.8, 0.0, 4.8, 8.4):
                ty_top = 6.15 + 2.65 * math.cos(0.5 * math.pi * (tx / 12.0)) - 0.14
                if ty_top > 6.35:
                    gc.bm_add_beam_g(bm, (tx, 6.16, tz), (tx, ty_top, tz), 0.10, 0, UV_V_SW_DARK)

        # 4. Arched Blue Gable End Spandrels + Flush Red-Yellow-Blue Signboard Fascia
        #    "GARA O TO BINH AN - SUA CHUA XE KHACH" on BOTH +Z and -Z strictly inside roof arch (Y >= 5.98m)!
        for i in range(n_rx):
            xa, xb = xs_r[i], xs_r[i + 1]
            ya, yb = ys_r[i], ys_r[i + 1]
            gc.bm_add_quad_g(bm, (xa, 6.00,  9.36), (xb, 6.00,  9.36), (xb, yb,  9.36), (xa, ya,  9.36), UV_V_SW_BLUE, 0)
            gc.bm_add_quad_g(bm, (xb, 6.00, -9.36), (xa, 6.00, -9.36), (xa, ya, -9.36), (xb, yb, -9.36), UV_V_SW_BLUE, 0)
        for ez in (-9.46, 9.46):
            # Width 17.6m (X:-8.8..+8.8, where arch height >= 7.22m) x 1.24m H (Y = 5.98..7.22m) sits 100% flush inside arch!
            gc.bm_add_box_uv_g(
                bm, (0.0, 6.60, ez), (17.60, 1.24, 0.20), 0,
                uv_front=UV_V_GARA_SIGN, uv_back=UV_V_GARA_SIGN,
                uv_left=UV_V_SW_RED, uv_right=UV_V_SW_RED,
                uv_top=UV_V_SW_RED, uv_bottom=UV_V_SW_BLUE,
            )

        # 5. Warm Emissive LED Workshop Ceiling Tubes (Y = 5.98m >= 5.85m!)
        for lx in (-8.3, 0.0, 8.3):
            for lz in (-4.4, 4.4):
                gc.bm_add_box_uv_g(bm, (lx, 5.98, lz), (0.34, 0.08, 4.40), 1, (0.0, 0.0, 1.0, 1.0))

        # 6. LEFT BAY (X in [-11.8..-5.20]): Office Room, Red Tool Cabinets, Air Compressor & Tire Rack
        # Workshop Office Room (X: -11.7..-6.8, Z: -8.9..-2.4, Y: 0.0..3.60m)
        gc.bm_add_box_uv_g(
            bm, (-9.25, 1.80, -5.65), (4.90, 3.60, 6.50), 0,
            uv_front=UV_V_SHOP_SHOW, uv_back=UV_V_WHITE_ALU,
            uv_left=UV_V_WHITE_ALU, uv_right=UV_V_GLASS_CW,
            uv_top=UV_V_SW_CONC, skip_bottom=True,
        )
        # Red Rolling Workshop Tool Cabinets (X: -11.0..-9.8, Z: +0.6..+4.4)
        for tz in (1.2, 2.8, 4.4):
            gc.bm_add_box_uv_g(bm, (-10.45, 0.62, tz), (0.95, 1.24, 1.32), 0, UV_V_SW_RED, uv_top=UV_V_SW_DARK, skip_bottom=True)
        # Heavy Industrial Red Air Compressor Tank at (-6.8, 0.65, +5.6)
        gc.bm_add_cyl_uv_g(bm, (-6.80, 0.66, 5.60), 0.34, 0.34, 1.55, axis_g="Z", segs=8, mat_idx=0, uv_box=UV_V_SW_RED)
        gc.bm_add_box_uv_g(bm, (-6.80, 0.18, 5.60), (0.64, 0.36, 1.32), 0, UV_V_SW_DARK, skip_bottom=True)
        # Steel Tire Rack along rear-left front bay (X = -11.0, Z = +6.6)
        gc.bm_add_box_uv_g(bm, (-11.0, 1.45, 7.0), (1.10, 2.90, 2.80), 0, UV_V_SW_BLUE, skip_bottom=True)
        for tz in (6.15, 7.00, 7.85):
            gc.bm_add_cyl_uv_g(bm, (-10.6, 0.56, tz), 0.50, 0.50, 0.36, axis_g="Z", segs=8, mat_idx=0, uv_box=UV_V_SW_DARK)
            gc.bm_add_cyl_uv_g(bm, (-10.6, 1.72, tz), 0.50, 0.50, 0.36, axis_g="Z", segs=8, mat_idx=0, uv_box=UV_V_SW_DARK)

        # 7. RIGHT BAY (X in [+5.20..+11.8]): Stacked Truck/Bus Tires, Blue/Red Oil Drums, Spare Parts Shelving
        # 3 Stacks of Heavy Coach/Truck Tires (X = +6.8..+8.4, Z = -5.0, +0.2, +5.0)
        for tx, tz, cnt in ((7.2, -5.2, 4), (7.6, -3.6, 3), (7.2, 4.8, 4)):
            for ti in range(cnt):
                gc.bm_add_cyl_uv_g(bm, (tx, 0.19 + ti * 0.38, tz), 0.52, 0.52, 0.36, axis_g="Y", segs=10, mat_idx=0, uv_box=UV_V_SW_DARK)
        # 6 Blue & Red 200L Oil Drums clustered cleanly at X = +9.8..+10.9, Z = -6.8..-2.2
        drums = [
            (9.8, -6.2, UV_V_SW_BLUE), (10.7, -6.2, UV_V_SW_RED),
            (9.8, -5.1, UV_V_SW_RED),  (10.7, -5.1, UV_V_SW_BLUE),
            (9.8, -4.0, UV_V_SW_BLUE), (10.7, -4.0, UV_V_SW_RED),
        ]
        for dx, dz, duv in drums:
            gc.bm_add_cyl_uv_g(bm, (dx, 0.48, dz), 0.31, 0.31, 0.96, axis_g="Y", segs=8, mat_idx=0, uv_box=duv)
        # Heavy Industrial Spare-Parts Shelving Racks along East wall (X = +10.8, Z = +0.5..+7.6)
        for sz in (1.4, 5.2):
            # 4 rack upright posts + 3 shelving decks
            for px in (10.2, 11.4):
                for pz in (sz - 1.4, sz + 1.4):
                    gc.bm_add_box_uv_g(bm, (px, 1.50, pz), (0.10, 3.00, 0.10), 0, UV_V_SW_BLUE, skip_bottom=True)
            for sy in (0.75, 1.75, 2.75):
                gc.bm_add_box_uv_g(bm, (10.8, sy, sz), (1.28, 0.09, 2.95), 0, UV_V_SW_CONC)
                # Spare parts boxes sitting on shelves
                gc.bm_add_box_uv_g(bm, (10.8, sy + 0.28, sz - 0.65), (0.88, 0.46, 0.92), 0, UV_V_SW_TERRA)
                gc.bm_add_box_uv_g(bm, (10.8, sy + 0.24, sz + 0.65), (0.84, 0.38, 0.84), 0, UV_V_SW_RED)

        out_path = os.path.join(LANDMARKS_DIR, "hero_vn_repair_garage.glb")
        return gc.export_world_glb(
            "Hero_VN_Repair_Garage", bm, [m_var, m_led], out_path,
            smooth=False, recalc_normals=False,
        )

    # -----------------------------------------------------------------------
    # 4. kit_vn_shophouse_row_a.glb (UPGRADED — Classic Saigon 4-Unit Row)
    #    27.6m W (X: -13.8..+13.8) x 10.4m D (Z: -5.2..+5.2), varied heights 9.5..14.5m, <= 1,450 tris
    #    Features: sloped striped retractable awnings, vertical projecting shop signs (bien vay),
    #    steel balconies, AC outdoor units & shiny cylindrical stainless-steel rooftop water tanks!
    # -----------------------------------------------------------------------
    def build_shophouse_row_a():
        gc.clear_scene_safely()
        m_atl = make_buildings_atlas_mat(0.68)  # mat 0: classic Saigon facades & storefronts
        m_var = make_variety_mat("mat_vn_buildings_variety", emission_strength=0.95)  # mat 1: striped awnings, vertical signs & Inox tanks
        bm = bmesh.new()

        Z_BACK = -5.20
        Z_FRONT = 3.85
        D_BODY = Z_FRONT - Z_BACK  # 9.05m
        CZ_BODY = 0.5 * (Z_BACK + Z_FRONT)

        # 4 varied contiguous classic Saigon units spanning X: -13.8 .. +13.8 (27.6m W)
        # Heights: ~9.6m, ~12.4m, ~14.5m, ~11.2m
        units = [
            # (x0, x1, floors, fh, uv_shop, uv_sign, uv_fac, uv_awn1, uv_vsign1, roof_style, uv_roof, has_tank)
            (-13.8,  -7.0, 2, 3.20, UV_SHOP_GROCERY_LOW, UV_SIGN_GROCERY, UV_FAC_MINT,  UV_V_AWN_BLUE,  UV_V_VSIGN_PHARM, "pitched", UV_ROOF_RED,  True),
            ( -7.0,  -0.1, 3, 3.05, UV_SHOP_PHO_LOW,     UV_SIGN_PHO,     UV_FAC_CREAM, UV_V_AWN_RED,   UV_V_VSIGN_COM,   "pitched", UV_ROOF_BLUE, True),
            ( -0.1,   6.9, 4, 2.75, UV_SHOP_CAFE_LOW,    UV_SIGN_CAFE,    UV_FAC_TILED, UV_V_AWN_GREEN, UV_V_VSIGN_CAFE,  "modern",  UV_ROOF_BLUE, True),
            (  6.9,  13.8, 3, 2.90, UV_SHOP_COMTAM_LOW,  UV_SIGN_COMTAM,  UV_FAC_OCHRE, UV_V_AWN_RED,   UV_V_VSIGN_VAVO,  "pitched", UV_ROOF_RED,  False),
        ]

        for idx, (x0, x1, floors, fh, uv_shop, uv_sign, uv_fac, uv_awn1, uv_vsign1, roof_style, uv_roof, has_tank) in enumerate(units):
            w = x1 - x0
            cx = 0.5 * (x0 + x1)
            gh = 3.20
            # Ground floor shopfront (mat 0)
            gc.bm_add_box_uv_g(
                bm, (cx, gh * 0.5, CZ_BODY), (w, gh, D_BODY), 0,
                uv_front=uv_shop, uv_back=UV_WALL_STUCCO,
                uv_left=UV_WALL_CEMENT, uv_right=UV_WALL_CEMENT, skip_bottom=True, skip_top=True,
            )
            # Bold horizontal shop signboard
            gc.bm_add_box_uv_g(
                bm, (cx, 2.88, Z_FRONT + 0.14), (w - 0.10, 0.72, 0.24), 0,
                uv_front=uv_sign, uv_back=UV_TRIM_IRON, uv_left=UV_TRIM_IRON,
                uv_right=UV_TRIM_IRON, uv_top=UV_TRIM_IRON, uv_bottom=UV_TRIM_GLOW,
            )
            # Sloped colorful striped retractable awning reaching Z = +5.20m (10.40m total depth!)
            add_retractable_awning(bm, cx, 2.52, 2.12, Z_FRONT, 5.20, w - 0.16, uv_awn1, 1, UV_V_SW_CONC)
            # Vertical projecting shop sign (bien vay) mounted cleanly at edge of facade
            vx = (x1 - 0.28) if (idx % 2 == 0) else (x0 + 0.28)
            add_vertical_sign(bm, vx, 4.30, Z_FRONT, 0.78, 1.56, uv_vsign1, 1, UV_V_SW_DARK)

            # Upper stories
            y_cur = gh
            for fi in range(floors - 1):
                gc.bm_add_box_uv_g(
                    bm, (cx, y_cur + fh * 0.5, CZ_BODY), (w, fh, D_BODY), 0,
                    uv_front=uv_fac, uv_back=UV_WALL_STUCCO,
                    uv_left=UV_WALL_CEMENT, uv_right=UV_WALL_CEMENT,
                    uv_top=UV_TRIM_CONC, skip_bottom=True,
                )
                add_balcony_compact(
                    bm, cx, y_cur + 0.02, Z_FRONT, w - 0.42, 0.76, 0,
                    UV_TRIM_CONC, UV_TRIM_IRON, UV_TRIM_IRON if roof_style == "modern" else None,
                )
                if fi == 0:
                    # AC outdoor unit
                    gc.bm_add_box_uv_g(bm, (cx + w * 0.34, y_cur + 1.38, Z_FRONT + 0.16), (0.68, 0.48, 0.26), 0, UV_TRIM_CONC)
                y_cur += fh

            # Roof crown & shiny cylindrical Inox rooftop water tanks!
            if roof_style == "modern":
                # 3.20 + 3*2.75 = 11.45 -> terrace parapet + stair penthouse reaching ~14.4m
                gc.bm_add_box_uv_g(bm, (cx, y_cur + 0.40, Z_FRONT - 0.12), (w, 0.80, 0.24), 0, UV_TRIM_CONC)
                gc.bm_add_box_uv_g(bm, (cx, y_cur + 0.40, Z_BACK + 0.12), (w, 0.80, 0.24), 0, UV_TRIM_CONC)
                gc.bm_add_box_uv_g(bm, (cx - 0.8, y_cur + 1.45, -1.90), (3.40, 2.90, 4.20), 0, UV_WALL_STUCCO, uv_top=UV_ROOF_BLUE)
                if has_tank:
                    add_inox_water_tank(bm, cx + 1.95, y_cur + 0.02, -3.20, 1, UV_V_SW_INOX, UV_V_SW_DARK)
            else:
                add_pitched_roof(bm, cx, y_cur, y_cur + 1.55, CZ_BODY, w, D_BODY, 0, uv_roof, UV_WALL_CEMENT, UV_TRIM_CONC)
                if has_tank:
                    add_inox_water_tank(bm, cx - 1.10, y_cur + 0.02, Z_BACK + 1.85, 1, UV_V_SW_INOX, UV_V_SW_DARK)

        out_path = os.path.join(BUILDINGS_DIR, "kit_vn_shophouse_row_a.glb")
        return gc.export_world_glb(
            "Kit_VN_Shophouse_Row_A", bm, [m_atl, m_var], out_path,
            smooth=False, recalc_normals=False,
            orm_mat_map={"mat_vn_buildings_atlas": "vn_buildings_atlas_orm.png"},
        )

    # -----------------------------------------------------------------------
    # 5. kit_vn_shophouse_row_b.glb (UPGRADED — Modern HCMC 4-Unit Showroom/Cafe/Bank Row)
    #    27.6m W (X: -13.8..+13.8) x 10.4m D (Z: -5.2..+5.2), single material vn_buildings_variety_*!
    #    Recessed balconies, glass storefronts, varied parapets & rooftop stainless water tanks, <= 1,450 tris
    # -----------------------------------------------------------------------
    def build_shophouse_row_b():
        gc.clear_scene_safely()
        m_var = make_variety_mat("mat_vn_buildings_variety", emission_strength=1.05, metallic=0.12, roughness=0.44)
        bm = bmesh.new()

        Z_BACK = -5.20
        Z_FRONT = 3.95
        D_BODY = Z_FRONT - Z_BACK
        CZ_BODY = 0.5 * (Z_BACK + Z_FRONT)

        units = [
            # (x0, x1, floors, fh, uv_shop, uv_sign, uv_fac, uv_awn, uv_vsign, has_penthouse, has_tank)
            (-13.8,  -7.0, 4, 2.95, UV_V_SHOP_SHOW,  UV_V_SIGN_SHOW,  UV_V_FAC_MODGLS, UV_V_AWN_BLUE,  None,             False, True),
            ( -7.0,  -0.1, 3, 3.00, UV_V_SHOP_PHARM, UV_V_SIGN_PHARM, UV_V_APT_LOGGIA, UV_V_AWN_GREEN, UV_V_VSIGN_PHARM, False, False),
            ( -0.1,   6.9, 4, 3.05, UV_V_SHOP_BANK,  UV_V_SIGN_BANK,  UV_V_GLASS_CW,   None,           None,             True,  True),
            (  6.9,  13.8, 3, 3.10, UV_V_SHOP_CAFE,  UV_V_SIGN_CAFE,  UV_V_FAC_OCHRE,  UV_V_AWN_RED,   UV_V_VSIGN_CAFE,  False, True),
        ]

        for idx, (x0, x1, floors, fh, uv_shop, uv_sign, uv_fac, uv_awn, uv_vsign, has_pent, has_tank) in enumerate(units):
            w = x1 - x0
            cx = 0.5 * (x0 + x1)
            gh = 3.45
            # Modern high-ceiling ground floor storefront
            gc.bm_add_box_uv_g(
                bm, (cx, gh * 0.5, CZ_BODY), (w, gh, D_BODY), 0,
                uv_front=uv_shop, uv_back=UV_V_SW_CONC,
                uv_left=UV_V_WHITE_ALU, uv_right=UV_V_WHITE_ALU, skip_bottom=True, skip_top=True,
            )
            # Sleek illuminated commercial fascia box
            gc.bm_add_box_uv_g(
                bm, (cx, 3.12, Z_FRONT + 0.16), (w - 0.08, 0.78, 0.28), 0,
                uv_front=uv_sign, uv_back=UV_V_SW_DARK, uv_left=UV_V_SW_DARK,
                uv_right=UV_V_SW_DARK, uv_top=UV_V_WHITE_ALU, uv_bottom=UV_V_SW_LED,
            )
            if uv_awn is not None:
                add_retractable_awning(bm, cx, 2.72, 2.34, Z_FRONT, 5.20, w - 0.24, uv_awn, 0, UV_V_SW_CONC)
            else:
                # Sleek modern glass entrance canopy for Bank unit (Z: +3.95..+5.18)
                gc.bm_add_box_uv_g(
                    bm, (cx, 2.86, 4.56), (w - 0.30, 0.16, 1.22), 0,
                    uv_front=UV_V_WHITE_ALU, uv_back=UV_V_WHITE_ALU,
                    uv_left=UV_V_WHITE_ALU, uv_right=UV_V_WHITE_ALU,
                    uv_top=UV_V_SKYLIGHT, uv_bottom=UV_V_SKYLIGHT,
                )

            if uv_vsign is not None:
                vx = (x1 - 0.26) if (idx % 2 == 1) else (x0 + 0.26)
                add_vertical_sign(bm, vx, 4.55, Z_FRONT, 0.76, 1.54, uv_vsign, 0, UV_V_SW_DARK)

            # Upper stories with recessed balcony bays & architectural fin frames
            y_cur = gh
            for fi in range(floors - 1):
                # Main recessed upper box (recessed 0.38m behind party-wall piers for real depth!)
                gc.bm_add_box_uv_g(
                    bm, (cx, y_cur + fh * 0.5, CZ_BODY - 0.18), (w - 0.44, fh, D_BODY - 0.36), 0,
                    uv_front=uv_fac, uv_back=UV_V_SW_CONC,
                    uv_left=UV_V_WHITE_ALU, uv_right=UV_V_WHITE_ALU,
                    uv_top=UV_V_SW_CONC, skip_bottom=True,
                )
                # Protruding modern architectural cheek piers framing the recessed balcony
                for px in (x0 + 0.14, x1 - 0.14):
                    gc.bm_add_box_uv_g(bm, (px, y_cur + fh * 0.5, CZ_BODY), (0.28, fh, D_BODY), 0, UV_V_WHITE_ALU, skip_bottom=True)
                # Horizontal floor slab lip + glass/steel balcony rail
                add_balcony_compact(bm, cx, y_cur + 0.02, Z_FRONT - 0.36, w - 0.48, 0.74, 0, UV_V_WHITE_ALU, UV_V_SW_INOX, UV_V_SKYLIGHT)
                y_cur += fh

            # Varied modern rooftop parapets, penthouse & stainless water tanks
            par_h = 0.95 if (idx % 2 == 0) else 0.65
            gc.bm_add_box_uv_g(bm, (cx, y_cur + par_h * 0.5, Z_FRONT - 0.14), (w, par_h, 0.28), 0, UV_V_WHITE_ALU)
            gc.bm_add_box_uv_g(bm, (cx, y_cur + 0.45, Z_BACK + 0.14), (w, 0.90, 0.28), 0, UV_V_SW_CONC)
            if has_pent:
                gc.bm_add_box_uv_g(
                    bm, (cx, y_cur + 1.15, -1.65), (3.80, 2.30, 4.40), 0,
                    uv_front=UV_V_GLASS_CW, uv_back=UV_V_WHITE_ALU,
                    uv_left=UV_V_WHITE_ALU, uv_right=UV_V_WHITE_ALU,
                    uv_top=UV_V_SW_CONC, skip_bottom=True,
                )
            if has_tank:
                add_inox_water_tank(bm, cx + 1.55, y_cur + 0.02, -3.45, 0, UV_V_SW_INOX, UV_V_SW_DARK)

        out_path = os.path.join(BUILDINGS_DIR, "kit_vn_shophouse_row_b.glb")
        return gc.export_world_glb(
            "Kit_VN_Shophouse_Row_B", bm, [m_var], out_path,
            smooth=False, recalc_normals=False,
        )

    # -----------------------------------------------------------------------
    # 6. kit_vn_shophouse_row_c.glb (NEW — Suburban Thu Duc / Binh An / Bien Hoa 5-Unit Row)
    #    27.6m W (X: -13.8..+13.8) x 10.2m D (Z: -5.1..+5.1), mixed 1-2 story (5.2..9.0m tall)
    #    Terracotta & blue corrugated pitched tin roofs, wide 2.0m front rain canopies at Y=3.1m,
    #    brick front columns, colorful VN shop signs & rooftop Inox water tanks, <= 1,450 tris
    # -----------------------------------------------------------------------
    def build_shophouse_row_c():
        gc.clear_scene_safely()
        m_var = make_variety_mat("mat_vn_buildings_variety", emission_strength=0.98, metallic=0.10, roughness=0.56)
        bm = bmesh.new()

        Z_BACK = -5.10
        Z_FRONT = 3.10     # Main wall at Z = +3.10; 2.0m rain canopy reaches Z = +5.10m (10.2m D exact!)
        D_BODY = Z_FRONT - Z_BACK  # 8.20m
        CZ_BODY = 0.5 * (Z_BACK + Z_FRONT)

        # 5 varied suburban 1-2 story street shops spanning X: -13.8..+13.8 (5.52m each)
        units = [
            (-13.80,  -8.28, 1, 3.60, UV_V_SHOP_COM,   UV_V_SIGN_COM,   UV_V_FAC_OCHRE,  UV_V_ROOF_TERRA,  UV_V_AWN_RED,   UV_V_VSIGN_COM,   False),
            ( -8.28,  -2.76, 2, 3.25, UV_V_SHOP_VONG,  UV_V_SIGN_VONG,  UV_V_APT_LOGGIA, UV_V_ROOF_SILVER, UV_V_AWN_GREEN, UV_V_VSIGN_CAFE,  True),
            ( -2.76,   2.76, 1, 3.90, UV_V_SHOP_VAVO,  UV_V_SIGN_VAVO,  UV_V_FACT_WALL,  UV_V_ROOF_TERRA,  UV_V_AWN_BLUE,  UV_V_VSIGN_VAVO,  False),
            (  2.76,   8.28, 2, 3.30, UV_V_SHOP_VLXD,  UV_V_SIGN_VLXD,  UV_V_FAC_MODGLS, UV_V_ROOF_SILVER, UV_V_AWN_BLUE,  None,             True),
            (  8.28,  13.80, 1, 3.70, UV_V_SHOP_PHARM, UV_V_SIGN_PHARM, UV_V_FAC_OCHRE,  UV_V_ROOF_TERRA,  UV_V_AWN_GREEN, UV_V_VSIGN_PHARM, True),
        ]

        for idx, (x0, x1, floors, gh, uv_shop, uv_sign, uv_fac, uv_roof, uv_awn, uv_vsign, has_tank) in enumerate(units):
            w = x1 - x0
            cx = 0.5 * (x0 + x1)
            # Ground-floor shop volume
            gc.bm_add_box_uv_g(
                bm, (cx, gh * 0.5, CZ_BODY), (w, gh, D_BODY), 0,
                uv_front=uv_shop, uv_back=UV_V_SW_CONC,
                uv_left=UV_V_SW_CONC, uv_right=UV_V_SW_CONC, skip_bottom=True, skip_top=True,
            )
            # Wide 2.0m Front Tin Rain Canopy overhang at Y = 3.10m (sloping 3.38m -> 2.92m over Z: 3.10..5.10m)
            add_retractable_awning(bm, cx, 3.40, 2.95, Z_FRONT, 5.10, w - 0.04, uv_roof if (idx % 2 == 0) else uv_awn, 0, UV_V_SW_CONC)
            # Bold Vietnamese shop signboard mounted right on the front canopy beam (Z = +5.04m, Y = 3.05..3.78m!)
            gc.bm_add_box_uv_g(
                bm, (cx, 3.42, 4.98), (w - 0.14, 0.74, 0.22), 0,
                uv_front=uv_sign, uv_back=UV_V_SW_DARK, uv_left=UV_V_SW_DARK,
                uv_right=UV_V_SW_DARK, uv_top=UV_V_SW_DARK, uv_bottom=UV_V_SW_LED,
            )
            # Brick/concrete front veranda columns along sidewalk edge (Z = +4.90m, Y = 0.0..3.05m)
            for px in (x0 + 0.18, x1 - 0.18):
                gc.bm_add_box_uv_g(bm, (px, 1.52, 4.90), (0.26, 3.04, 0.26), 0, UV_V_SW_TERRA if (idx % 2 == 0) else UV_V_WHITE_ALU, skip_bottom=True)

            if uv_vsign is not None:
                add_vertical_sign(bm, x1 - 0.22, 2.45, 4.92, 0.62, 1.24, uv_vsign, 0, UV_V_SW_DARK)

            # Optional 2nd floor + pitched corrugated tin roof (total height 5.2..9.0m!)
            y_cur = gh
            if floors == 2:
                fh = 3.10
                gc.bm_add_box_uv_g(
                    bm, (cx, y_cur + fh * 0.5, CZ_BODY), (w, fh, D_BODY), 0,
                    uv_front=uv_fac, uv_back=UV_V_SW_CONC,
                    uv_left=UV_V_SW_CONC, uv_right=UV_V_SW_CONC,
                    uv_top=UV_V_SW_CONC, skip_bottom=True,
                )
                add_balcony_compact(bm, cx, y_cur + 0.04, Z_FRONT, w - 0.36, 0.78, 0, UV_V_SW_CONC, UV_V_SW_DARK)
                y_cur += fh

            ridge_h = 1.65 if floors == 1 else 1.55
            add_pitched_roof(bm, cx, y_cur, min(8.95, y_cur + ridge_h), CZ_BODY, w, D_BODY, 0, uv_roof, UV_V_SW_CONC, UV_V_SW_CONC)
            if has_tank:
                # Rooftop stainless steel water tank mounted neatly on rear roof deck!
                add_inox_water_tank(bm, cx - 0.90, y_cur + 0.02, Z_BACK + 1.65, 0, UV_V_SW_INOX, UV_V_SW_DARK)

        out_path = os.path.join(BUILDINGS_DIR, "kit_vn_shophouse_row_c.glb")
        return gc.export_world_glb(
            "Kit_VN_Shophouse_Row_C", bm, [m_var], out_path,
            smooth=False, recalc_normals=False,
        )

    # -----------------------------------------------------------------------
    # 7. kit_vn_corner_building.glb (NEW — Chamfered 4-Story VN Corner Intersection Building)
    #    12.4m x 12.4m x 15.5m (X: -6.2..+6.2, Z: -6.2..+6.2, front +Z & chamfered +Z/+X corner)
    #    Wrap-around corner balconies, ground-floor corner canopy, rooftop billboard frame, <= 1,450 tris
    # -----------------------------------------------------------------------
    def build_corner_building():
        gc.clear_scene_safely()
        m_var = make_variety_mat("mat_vn_buildings_variety", emission_strength=1.05, metallic=0.10, roughness=0.50)
        bm = bmesh.new()

        def add_chamfer_prism(y0: float, y1: float, inset: float, uv_z, uv_x, uv_ch, uv_back, uv_top, cap_top: bool = True):
            # 5-corner CCW polygon in Godot (x, z) with chamfered front-right (+X, +Z) corner!
            a = 5.45 - inset
            ch = 2.65  # Chamfer cut size
            # Order around perimeter CCW looking from +Y (right-hand outward normals):
            # Wait: check bm_add_quad_g(p_bl, p_br, p_tr, p_tl): normal = (p_br - p_bl) x (+Y)!
            # For +Z face: p_bl=(-a, +a), p_br=(a-ch, +a) -> dir=(+1,0) -> (+1,0,0)x(0,1,0) = (0,0,+1) = +Z outward!
            # So perimeter order for OUTWARD normals is: (-a, a) -> (a-ch, a) -> (a, a-ch) -> (a, -a) -> (-a, -a)!
            pts = [
                (-a, a),          # 0: front-left
                (a - ch, a),      # 1: front-chamfer start
                (a, a - ch),      # 2: chamfer-right end
                (a, -a),          # 3: rear-right
                (-a, -a),         # 4: rear-left
            ]
            seg_uvs = [uv_z, uv_ch, uv_x, uv_back, uv_back]
            for i in range(5):
                x0, z0 = pts[i]
                x1, z1 = pts[(i + 1) % 5]
                gc.bm_add_quad_g(bm, (x0, y0, z0), (x1, y0, z1), (x1, y1, z1), (x0, y1, z0), seg_uvs[i], 0)
            if cap_top:
                uv_layer = bm.loops.layers.uv.verify()
                u0, v0, u1, v1 = uv_top
                # Top cap outward +Y needs CCW viewed from +Y -> in Godot (+X right, +Z down): reversed(pts)!
                top_v = [bm.verts.new(gc.g2b(x, y1, z)) for (x, z) in reversed(pts)]
                ft = bm.faces.new(top_v)
                ft.material_index = 0
                for lp in ft.loops:
                    lp[uv_layer].uv = (0.5 * (u0 + u1), 0.5 * (v0 + v1))

        # Ground Floor (Y = 0.0..3.60m): Corner Cafe (+Z) & Pharmacy (+X & chamfer!)
        add_chamfer_prism(0.0, 3.60, 0.0, UV_V_SHOP_CAFE, UV_V_SHOP_PHARM, UV_V_SHOP_CAFE, UV_V_SW_CONC, UV_V_SW_CONC, cap_top=False)
        # Bold wrap-around ground-floor corner signboards & rain canopy (reaching out to +-6.20m!)
        # +Z canopy & sign
        gc.bm_add_box_uv_g(bm, (-1.35, 3.35, 5.82), (8.20, 0.68, 0.76), 0, uv_front=UV_V_SIGN_CAFE, uv_back=UV_V_SW_DARK, uv_top=UV_V_AWN_RED, uv_bottom=UV_V_SW_LED)
        # +X canopy & sign
        gc.bm_add_box_uv_g(bm, (5.82, 3.35, -1.35), (0.76, 0.68, 8.20), 0, uv_right=UV_V_SIGN_PHARM, uv_left=UV_V_SW_DARK, uv_top=UV_V_AWN_GREEN, uv_bottom=UV_V_SW_LED)
        # Diagonal 45-deg corner chamfer canopy slab spanning (+2.75, +6.18) to (+6.18, +2.75)
        gc.bm_add_quad_g(bm, (2.75, 3.68, 6.18), (6.18, 3.68, 2.75), (5.45, 3.68, 2.80), (2.80, 3.68, 5.45), UV_V_WHITE_ALU, 0)
        gc.bm_add_quad_g(bm, (2.75, 3.02, 6.18), (6.18, 3.02, 2.75), (6.18, 3.68, 2.75), (2.75, 3.68, 6.18), UV_V_SIGN_CAFE, 0)
        gc.bm_add_quad_g(bm, (6.18, 3.02, 2.75), (2.75, 3.02, 6.18), (2.80, 3.02, 5.45), (5.45, 3.02, 2.80), UV_V_SW_LED, 0)

        # Floors 2, 3, 4 (Y = 3.60..12.60m, 3.00m each) with wrap-around corner balconies!
        for fi in range(3):
            y0 = 3.60 + fi * 3.00
            y1 = y0 + 3.00
            add_chamfer_prism(y0, y1, 0.0, UV_V_FAC_OCHRE, UV_V_FAC_OCHRE, UV_V_FAC_MODGLS, UV_V_SW_CONC, UV_V_SW_CONC, cap_top=(fi == 2))
            # Wrap-around cantilevered balcony slab + rail along +Z, chamfer, and +X (reaching out to 6.15m!)
            add_chamfer_prism(y0 + 0.02, y0 + 0.18, -0.70, UV_V_WHITE_ALU, UV_V_WHITE_ALU, UV_V_WHITE_ALU, UV_V_SW_CONC, UV_V_SW_CONC, cap_top=True)
            # Corner balustrade outer rail ribbon at Y = y0+0.18 .. y0+1.06 along the 3 street-facing sides
            b_a = 6.12
            b_ch = 2.95
            b_pts = [(-b_a + 0.12, b_a), (b_a - b_ch, b_a), (b_a, b_a - b_ch), (b_a, -b_a + 0.12)]
            for bi in range(3):
                bx0, bz0 = b_pts[bi]
                bx1, bz1 = b_pts[bi + 1]
                # Top handrail beam + translucent balcony parapet screen
                gc.bm_add_beam_g(bm, (bx0, y0 + 1.06, bz0), (bx1, y0 + 1.06, bz1), 0.07, 0, UV_V_SW_DARK)
                gc.bm_add_quad_g(bm, (bx0, y0 + 0.18, bz0), (bx1, y0 + 0.18, bz1), (bx1, y0 + 1.02, bz1), (bx0, y0 + 1.02, bz0), UV_V_SKYLIGHT, 0)

        # Roof Parapet (Y = 12.60..13.35m)
        add_chamfer_prism(12.60, 13.35, -0.05, UV_V_WHITE_ALU, UV_V_WHITE_ALU, UV_V_WHITE_ALU, UV_V_WHITE_ALU, UV_V_SW_CONC, cap_top=False)
        # Rooftop Metal Billboard Frame strictly BEHIND the angled billboard face (Y = 13.35..15.48m!)
        for bx, bz in ((1.45, 4.95), (4.95, 1.45), (3.20, 3.20)):
            gc.bm_add_beam_g(bm, (bx, 12.60, bz), (bx, 15.46, bz), 0.14, 0, UV_V_SW_DARK)
            gc.bm_add_beam_g(bm, (bx - 1.5, 12.60, bz - 1.5), (bx, 15.10, bz), 0.10, 0, UV_V_SW_DARK)
        # Illuminated rooftop corner billboard board (facing diagonal +X/+Z, cleanly in front of steel posts!)
        gc.bm_add_quad_g(bm, (1.20, 13.45, 5.45), (5.45, 13.45, 1.20), (5.45, 15.45, 1.20), (1.20, 15.45, 5.45), UV_V_SIGN_SHOW, 0)
        gc.bm_add_quad_g(bm, (5.45, 13.45, 1.20), (1.20, 13.45, 5.45), (1.20, 15.45, 5.45), (5.45, 15.45, 1.20), UV_V_SW_DARK, 0)
        # Rooftop stainless water tank tucked cleanly on rear roof corner
        add_inox_water_tank(bm, -2.80, 12.62, -2.80, 0, UV_V_SW_INOX, UV_V_SW_DARK)

        out_path = os.path.join(BUILDINGS_DIR, "kit_vn_corner_building.glb")
        return gc.export_world_glb(
            "Kit_VN_Corner_Building", bm, [m_var], out_path,
            smooth=False, recalc_normals=False,
        )

    # -----------------------------------------------------------------------
    # 8. kit_vn_factory_compound.glb (NEW — Arched Blue-White Industrial Factory Hall)
    #    26.0m W (X: -13..+13) x 16.0m D (Z: -8..+8) x 10.6m H, front +Z, <= 1,450 tris
    #    Inspired directly by sv_ref_06.png arched blue-white factories!
    # -----------------------------------------------------------------------
    def build_factory_compound():
        gc.clear_scene_safely()
        m_var = make_variety_mat("mat_vn_buildings_variety", emission_strength=0.85, metallic=0.18, roughness=0.46)
        bm = bmesh.new()

        # Main Industrial Hall Core (26.0m W X:-13.0..+13.0, Z:-8.0..+6.4 = 14.4m D, eaves Y = 7.20m)
        Z_BACK = -8.00
        Z_FRONT = 6.40
        D_HALL = Z_FRONT - Z_BACK
        CZ_HALL = 0.5 * (Z_BACK + Z_FRONT)

        # Lower concrete dado plinth (Y: 0.0..2.10m) + upper blue-white corrugated siding (Y: 2.10..7.20m)
        gc.bm_add_box_uv_g(
            bm, (0.0, 1.05, CZ_HALL), (26.0, 2.10, D_HALL), 0,
            uv_front=UV_V_SW_CONC, uv_back=UV_V_SW_CONC,
            uv_left=UV_V_SW_CONC, uv_right=UV_V_SW_CONC, skip_bottom=True, skip_top=True,
        )
        gc.bm_add_box_uv_g(
            bm, (0.0, 4.65, CZ_HALL), (26.0, 5.10, D_HALL), 0,
            uv_front=UV_V_FACT_WALL, uv_back=UV_V_FACT_WALL,
            uv_left=UV_V_FACT_WALL, uv_right=UV_V_FACT_WALL, skip_bottom=True, skip_top=True,
        )
        # Exterior steel structural wall pilasters along front & sides
        for px in (-12.85, -6.4, 0.0, 6.4, 12.85):
            gc.bm_add_box_uv_g(bm, (px, 3.60, Z_FRONT + 0.08), (0.34, 7.20, 0.20), 0, UV_V_SW_BLUE, skip_bottom=True)

        # Curved Barrel Corrugated Steel Arch Roof (10 segments across X: -13.0..+13.0, Y: 7.20..9.95m!)
        n_seg = 10
        xs = [-13.0 + 26.0 * (i / n_seg) for i in range(n_seg + 1)]
        ys = [7.20 + 2.75 * math.sin(math.pi * (i / n_seg)) for i in range(n_seg + 1)]
        for i in range(n_seg):
            xa, xb = xs[i], xs[i + 1]
            ya, yb = ys[i], ys[i + 1]
            uv_r = UV_V_SKYLIGHT if (i in (2, 7)) else UV_V_ROOF_SILVER
            # Arch roof skin (+Y outward)
            gc.bm_add_quad_g(bm, (xa, ya, Z_FRONT + 0.35), (xb, yb, Z_FRONT + 0.35),
                             (xb, yb, Z_BACK - 0.35), (xa, ya, Z_BACK - 0.35), uv_r, 0)
            # Front (+Z) and Rear (-Z) curved gable spandrel walls closing the barrel vault cleanly!
            gc.bm_add_quad_g(bm, (xa, 7.20, Z_FRONT), (xb, 7.20, Z_FRONT), (xb, yb, Z_FRONT), (xa, ya, Z_FRONT), UV_V_SW_BLUE, 0)
            gc.bm_add_quad_g(bm, (xb, 7.20, Z_BACK), (xa, 7.20, Z_BACK), (xa, ya, Z_BACK), (xb, yb, Z_BACK), UV_V_SW_BLUE, 0)

        # Continuous Raised Louvered Industrial Ridge Vent running along roof crown (Y: 9.85..10.60m!)
        gc.bm_add_box_uv_g(
            bm, (0.0, 10.22, CZ_HALL), (2.40, 0.74, D_HALL - 1.20), 0,
            uv_left=UV_V_FACT_WALL, uv_right=UV_V_FACT_WALL,
            uv_front=UV_V_SW_BLUE, uv_back=UV_V_SW_BLUE,
            uv_top=UV_V_ROOF_SILVER, skip_bottom=True,
        )

        # Front +Z Double Roller-Shutter Loading Bays + Wide Cantilevered Loading Bay Awning (reaching Z = +8.00m!)
        for bx in (-4.4, 2.2):
            # Loading bay roller shutter recess
            gc.bm_add_box_uv_g(bm, (bx, 2.15, Z_FRONT + 0.08), (4.60, 4.30, 0.16), 0, UV_V_SHOP_VLXD, skip_bottom=True)
            # Yellow-black dock bumper bollards
            for dx in (-2.45, 2.45):
                gc.bm_add_box_uv_g(bm, (bx + dx, 0.55, Z_FRONT + 0.25), (0.26, 1.10, 0.26), 0, UV_V_HAZ_STRIPE, skip_bottom=True)
        # Cantilevered Loading Bay Steel Rain Awning (X: -8.2..+6.0, Z: +6.40..+8.00m, Y = 4.65 -> 4.35m)
        add_retractable_awning(bm, -1.10, 4.78, 4.38, Z_FRONT, 8.00, 14.20, UV_V_SW_BLUE, 0, UV_V_SW_CONC)
        for sx in (-7.4, -1.1, 5.2):
            gc.bm_add_beam_g(bm, (sx, 6.10, Z_FRONT), (sx, 4.52, 7.82), 0.10, 0, UV_V_SW_INOX)

        # Factory Office Annex on Front-Right (+X side, X: +7.4..+12.8, Z: +6.40..+7.90m, Y: 0.0..3.60m)
        gc.bm_add_box_uv_g(
            bm, (10.10, 1.80, 7.15), (5.40, 3.60, 1.50), 0,
            uv_front=UV_V_GLASS_CW, uv_left=UV_V_WHITE_ALU, uv_right=UV_V_WHITE_ALU,
            uv_top=UV_V_SW_BLUE, skip_bottom=True,
        )

        out_path = os.path.join(BUILDINGS_DIR, "kit_vn_factory_compound.glb")
        return gc.export_world_glb(
            "Kit_VN_Factory_Compound", bm, [m_var], out_path,
            smooth=False, recalc_normals=False,
        )

    # -----------------------------------------------------------------------
    # 9. kit_vn_apartment_midrise.glb (NEW — 7-Story Detailed VN Apartment Block)
    #    22.0m W (X: -11..+11) x 13.0m D (Z: -6.5..+6.5) x 24.5m H, front +Z, <= 1,450 tris
    #    Recessed loggia balconies, colorful vertical stair-core accent stripe,
    #    ground-floor shophouses & rooftop stainless water tanks + elevator penthouse!
    # -----------------------------------------------------------------------
    def build_apartment_midrise():
        gc.clear_scene_safely()
        m_var = make_variety_mat("mat_vn_buildings_variety", emission_strength=1.05, metallic=0.10, roughness=0.48)
        bm = bmesh.new()

        # 1. Ground-Floor Commercial Shophouse Podium (22.0m W X:-11..+11, Z:-6.5..+6.0, Y: 0.0..3.60m)
        podium_shops = [
            (-7.35, 7.30, UV_V_SHOP_SHOW,  UV_V_SIGN_SHOW),
            ( 0.00, 7.40, UV_V_SHOP_BANK,  UV_V_SIGN_BANK),
            ( 7.35, 7.30, UV_V_SHOP_PHARM, UV_V_SIGN_PHARM),
        ]
        for px, pw, u_sh, u_sg in podium_shops:
            gc.bm_add_box_uv_g(
                bm, (px, 1.80, -0.25), (pw, 3.60, 12.50), 0,
                uv_front=u_sh, uv_back=UV_V_SW_CONC,
                uv_left=UV_V_WHITE_ALU, uv_right=UV_V_WHITE_ALU, skip_bottom=True, skip_top=True,
            )
            gc.bm_add_box_uv_g(
                bm, (px, 3.24, 6.18), (pw - 0.16, 0.72, 0.34), 0,
                uv_front=u_sg, uv_back=UV_V_SW_DARK, uv_top=UV_V_WHITE_ALU, uv_bottom=UV_V_SW_LED,
            )
        # Podium cornice slab projecting to Z = +6.50m (13.0m total depth!)
        gc.bm_add_box_uv_g(bm, (0.0, 3.72, 0.0), (22.0, 0.28, 13.00), 0, UV_V_WHITE_ALU)

        # 2. 6 Upper Residential Stories (Floors 2..7: Y = 3.86..21.86m, 3.0m/floor!)
        #    Stacked as 3 crisp 2-story blocks per wing so 2x2 UV_V_APT_LOGGIA aligns 1:1 with every balcony slab!
        for wing_x in (-6.60, 6.60):
            for bi in range(3):
                y_blk = 3.86 + bi * 6.00
                gc.bm_add_box_uv_g(
                    bm, (wing_x, y_blk + 3.00, -0.50), (8.60, 6.00, 11.60), 0,
                    uv_front=UV_V_APT_LOGGIA, uv_back=UV_V_APT_LOGGIA,
                    uv_left=UV_V_WHITE_ALU, uv_right=UV_V_WHITE_ALU,
                    uv_top=UV_V_SW_CONC, skip_bottom=True, skip_top=(bi < 2),
                )
            # Architectural side vertical fin walls framing recessed loggia bays (projecting to Z = +6.15m)
            for fx in (wing_x - 4.18, wing_x, wing_x + 4.18):
                gc.bm_add_box_uv_g(bm, (fx, 12.86, 5.72), (0.28, 18.00, 0.88), 0, UV_V_WHITE_ALU, skip_bottom=True)
            # 6 horizontal projecting balcony loggia floor ledges + sleek dark steel balcony rails
            for fl in range(6):
                yf = 3.86 + fl * 3.00
                gc.bm_add_box_uv_g(bm, (wing_x, yf + 0.10, 5.74), (8.64, 0.20, 0.92), 0, UV_V_WHITE_ALU)
                gc.bm_add_box_uv_g(bm, (wing_x, yf + 1.06, 6.14), (8.40, 0.07, 0.07), 0, UV_V_SW_DARK)
                gc.bm_add_box_uv_g(bm, (wing_x, yf + 0.60, 6.14), (8.20, 0.82, 0.04), 0, UV_V_SKYLIGHT)

        # 3. Central Colorful Vertical Stair-Core Accent Tower (X: -2.30..+2.30, Z: -6.40..+6.40, Y: 3.86..24.50m!)
        gc.bm_add_box_uv_g(
            bm, (0.0, 14.18, 0.0), (4.60, 20.64, 12.80), 0,
            uv_front=UV_V_SW_TERRA, uv_back=UV_V_SW_TERRA,
            uv_left=UV_V_WHITE_ALU, uv_right=UV_V_WHITE_ALU,
            uv_top=UV_V_SW_CONC, skip_bottom=True,
        )
        # 6 stacked 1-story glazed stairwell curtain-wall bays (zero vertical UV stretch!)
        for fl in range(6):
            yf_c = 5.45 + fl * 3.00
            gc.bm_add_quad_g(bm, (-1.10, yf_c - 1.38, 6.45), (1.10, yf_c - 1.38, 6.45),
                             (1.10, yf_c + 1.38, 6.45), (-1.10, yf_c + 1.38, 6.45), UV_V_GLASS_CW, 0)
        # Bold white framing accent stripes flanking the vertical stairwell glass
        for sx in (-1.38, 1.38):
            gc.bm_add_box_uv_g(bm, (sx, 14.18, 6.45), (0.36, 20.50, 0.14), 0, UV_V_WHITE_ALU)

        # 4. Rooftop Parapet Crown (Y: 21.86..22.85m), Elevator Penthouse & Twin Stainless Water Tanks!
        gc.bm_add_box_uv_g(bm, (0.0, 22.35, 6.08), (22.0, 1.00, 0.30), 0, UV_V_WHITE_ALU)
        gc.bm_add_box_uv_g(bm, (0.0, 22.35, -6.20), (22.0, 1.00, 0.30), 0, UV_V_WHITE_ALU)
        # Twin shiny cylindrical Inox rooftop water tanks on left & right roof decks (Y = 21.88..23.3m)
        add_inox_water_tank(bm, -6.80, 21.88, -2.60, 0, UV_V_SW_INOX, UV_V_SW_DARK)
        add_inox_water_tank(bm,  6.80, 21.88, -2.60, 0, UV_V_SW_INOX, UV_V_SW_DARK)

        out_path = os.path.join(BUILDINGS_DIR, "kit_vn_apartment_midrise.glb")
        return gc.export_world_glb(
            "Kit_VN_Apartment_Midrise", bm, [m_var], out_path,
            smooth=False, recalc_normals=False,
        )

    # -----------------------------------------------------------------------
    # 10. prop_vn_utility_pole.glb (UPGRADED — Authentic VN Centrifugal Concrete Pole)
    #     <= 550 tris, Y = 0.0..9.5m, single material mat_vn_buildings_variety (1 DC!)
    #     Double galvanized cross-arms at Y = 8.4m & 7.7m (X in [-0.95..+0.95]),
    #     6 white ceramic insulators, circular rolled black telecom fiber coil at Y = 5.95m,
    #     yellow-black base warning bands Y = 0.0..1.5m!
    # -----------------------------------------------------------------------
    def build_utility_pole():
        gc.clear_scene_safely()
        m_var = make_variety_mat("mat_vn_buildings_variety", emission_strength=1.8, metallic=0.18, roughness=0.52)
        bm = bmesh.new()

        # Lower yellow-black warning banded concrete pole base (Y = 0.0..1.50m)
        gc.bm_add_cyl_uv_g(bm, (0.0, 0.75, 0.0), 0.175, 0.160, 1.50, axis_g="Y", segs=10, mat_idx=0, uv_box=UV_V_HAZ_STRIPE)
        # Upper tapered gray centrifugal concrete pole shaft (Y = 1.50..9.50m)
        gc.bm_add_cyl_uv_g(bm, (0.0, 5.50, 0.0), 0.160, 0.098, 8.00, axis_g="Y", segs=10, mat_idx=0, uv_box=UV_V_SW_CONC)

        # Double Galvanized Steel Cross-Arms at EXACT Y = 8.40m & Y = 7.70m (X in [-0.95..+0.95m])
        for cy in (8.40, 7.70):
            gc.bm_add_box_uv_g(bm, (0.0, cy, 0.0), (1.90, 0.09, 0.09), 0, UV_V_SW_INOX)
            # Diagonal galvanized V-braces supporting cross-arm
            gc.bm_add_beam_g(bm, (0.0, cy - 0.46, 0.0), (-0.64, cy - 0.03, 0.0), 0.042, 0, UV_V_SW_INOX)
            gc.bm_add_beam_g(bm, (0.0, cy - 0.46, 0.0), ( 0.64, cy - 0.03, 0.0), 0.042, 0, UV_V_SW_INOX)
            # 3 White Ceramic Pin Insulators (su cach dien) perched atop each cross-arm
            for ix in (-0.82, 0.0, 0.82):
                gc.bm_add_cyl_uv_g(bm, (ix, cy + 0.13, 0.0), 0.055, 0.036, 0.17, axis_g="Y", segs=7, mat_idx=0, uv_box=UV_V_WHITE_ALU)

        # Iconic Vietnamese Circular Rolled Black Telecom Fiber Coil (cuon cap) at EXACT Y = 5.95m!
        # Modeled as a closed 8-sided octagonal black cable torus loop strapped cleanly onto the +Z/+X side of pole
        coil_r = 0.28
        coil_cy = 5.95
        coil_z = 0.24
        coil_pts = []
        for si in range(9):
            ang = 2.0 * math.pi * (si / 8.0)
            coil_pts.append((math.cos(ang) * coil_r, coil_cy + math.sin(ang) * coil_r, coil_z))
        gc.bm_add_tube_uv_g(bm, coil_pts, 0.048, segs=6, mat_idx=0, uv_box=UV_V_SW_DARK, cap=False)
        # Telecom cable clamp bracket + junction box below coil (Y = 4.95m)
        gc.bm_add_box_uv_g(bm, (0.0, 5.95, 0.14), (0.14, 0.14, 0.22), 0, UV_V_SW_INOX)
        gc.bm_add_box_uv_g(bm, (0.0, 4.95, 0.20), (0.32, 0.46, 0.22), 0, UV_V_ELEC_CAB)

        # Slim Street-Lamp Arm facing -Z at Y = 6.95..7.55m with glowing LED head
        arm_pts = [(0.0, 6.95, -0.10), (0.0, 7.32, -0.46), (0.0, 7.56, -1.04), (0.0, 7.64, -1.58)]
        gc.bm_add_tube_uv_g(bm, arm_pts, [0.044, 0.038, 0.034, 0.030], segs=6, mat_idx=0, uv_box=UV_V_SW_INOX, cap=True)
        gc.bm_add_box_uv_g(bm, (0.0, 7.65, -1.72), (0.26, 0.09, 0.48), 0, UV_V_SW_INOX)
        gc.bm_add_box_uv_g(bm, (0.0, 7.59, -1.72), (0.18, 0.03, 0.36), 0, UV_V_SW_LED)

        out_path = os.path.join(PROPS_DIR, "prop_vn_utility_pole.glb")
        return gc.export_world_glb(
            "Prop_VN_UtilityPole", bm, [m_var], out_path,
            smooth=False, recalc_normals=False,
        )

    # -----------------------------------------------------------------------
    # 11. prop_vn_traffic_light.glb (UPGRADED — Dual-Material Live Countdown Signal Gantry)
    #     <= 450 tris, arm_clear >= 5.38m, EXACTLY 2 MATERIALS:
    #       - Material 0 ("mat_street_props"): Pole X=0, cantilever arm along -X (0..-5.0m, Y>=5.38m),
    #         dark steel signal housings & protective sun visors for BOTH overhead head (X=-3.4m, Y~5.75..6.0m)
    #         and side head (X=-0.65m, Y=3.50m).
    #       - Material 1 ("mat_traffic_countdown_live"): Flat glowing display face quads mounted cleanly
    #         inside visors facing BOTH -Z AND +Z with EXACT glTF UV (V=0 TOP, V=1 BOTTOM):
    #           * Left 3-lens vertical box (0.40m W x 1.08m H): U in [0.02..0.40], V in [0.02..0.98]
    #           * Right 2-digit countdown box (0.56m W x 0.78m H): U in [0.46..0.98], V in [0.08..0.92]
    # -----------------------------------------------------------------------
    def build_traffic_light():
        gc.clear_scene_safely()
        m_props = make_street_props_mat("mat_street_props", emission_strength=0.0, metallic=0.28, roughness=0.40)  # mat 0
        m_live = gc.make_pbr_mat(
            name="mat_traffic_countdown_live",
            albedo_file=None,
            base_color=(0.06, 0.08, 0.09, 1.0),
            metallic=0.05,
            roughness=0.25,
            emission_color=(0.18, 0.92, 0.42, 1.0),
            emission_strength=1.8,
        )  # mat 1
        bm = bmesh.new()

        # Exact glTF UV -> Blender UV conversion: glTF V = 1.0 - Blender v!
        # Required glTF V_top = 0.02 -> Blender v_top = 0.98; glTF V_bot = 0.98 -> Blender v_bot = 0.02
        UV_LIVE_LENS  = (0.02, 0.02, 0.40, 0.98)  # (u0, v_bot_bl, u1, v_top_bl) -> glTF U[0.02..0.40], V_top=0.02, V_bot=0.98
        UV_LIVE_COUNT = (0.46, 0.08, 0.98, 0.92)  # (u0, v_bot_bl, u1, v_top_bl) -> glTF U[0.46..0.98], V_top=0.08, V_bot=0.92

        def add_signal_head_assembly(x_center: float, y_center: float, scale_s: float = 1.0):
            """Mount dual-faced (+Z & -Z) 3-lens + 2-digit countdown housings, visors & live display quads."""
            lens_w = 0.40 * scale_s
            lens_h = 1.08 * scale_s
            cnt_w  = 0.56 * scale_s
            cnt_h  = 0.78 * scale_s
            pad    = 0.04 * scale_s
            gap    = 0.04 * scale_s
            depth  = 0.24 * scale_s
            visor_d = 0.20 * scale_s

            # Position 3-lens box on -X (viewer LEFT from +Z) and 2-digit countdown on +X (viewer RIGHT from +Z)
            box_lens_w = lens_w + 2.0 * pad
            box_lens_h = lens_h + 2.0 * pad
            box_cnt_w  = cnt_w + 2.0 * pad
            box_cnt_h  = cnt_h + 2.0 * pad
            total_w    = box_lens_w + gap + box_cnt_w
            x_lens     = x_center - total_w * 0.5 + box_lens_w * 0.5
            x_cnt      = x_center + total_w * 0.5 - box_cnt_w * 0.5

            # Dark steel signal housings (Material 0)
            gc.bm_add_box_uv_g(bm, (x_lens, y_center, 0.0), (box_lens_w, box_lens_h, depth), 0, UV_TL_DARK)
            gc.bm_add_box_uv_g(bm, (x_cnt,  y_center, 0.0), (box_cnt_w,  box_cnt_h,  depth), 0, UV_TL_DARK)
            # Connecting horizontal steel bridge bracket between the two housings
            gc.bm_add_box_uv_g(bm, (0.5 * (x_lens + x_cnt), y_center, 0.0), (gap + 0.08, 0.14 * scale_s, depth * 0.7), 0, UV_TL_STEEL)

            # Protective sun visor hoods + glowing Material 1 display quads on BOTH +Z AND -Z!
            z_face = depth * 0.5 + 0.008
            for z_dir in (1.0, -1.0):
                zf = z_dir * z_face
                zv = z_dir * (depth * 0.5 + visor_d * 0.5)
                # Top protective visors over 3-lens box (3 stacked lens hoods) and countdown box
                for vy_off in (lens_h * 0.34, 0.0, -lens_h * 0.34):
                    gc.bm_add_box_uv_g(bm, (x_lens, y_center + vy_off + lens_h * 0.15, zv), (lens_w + 0.02, 0.03 * scale_s, visor_d), 0, UV_TL_DARK)
                gc.bm_add_box_uv_g(bm, (x_cnt, y_center + cnt_h * 0.5 + 0.02, zv), (cnt_w + 0.04, 0.035 * scale_s, visor_d), 0, UV_TL_DARK)

                # Material 1 ("mat_traffic_countdown_live") flat display quads!
                # Ensure readable left-to-right U AND top-to-bottom V on BOTH +Z and -Z faces!
                lx0, lx1 = x_lens - lens_w * 0.5, x_lens + lens_w * 0.5
                ly0, ly1 = y_center - lens_h * 0.5, y_center + lens_h * 0.5
                cx0, cx1 = x_cnt - cnt_w * 0.5, x_cnt + cnt_w * 0.5
                cy0, cy1 = y_center - cnt_h * 0.5, y_center + cnt_h * 0.5
                if z_dir > 0.0:
                    # +Z outward normal: viewer at +Z sees left=minX, right=maxX
                    gc.bm_add_quad_g(bm, (lx0, ly0, zf), (lx1, ly0, zf), (lx1, ly1, zf), (lx0, ly1, zf), UV_LIVE_LENS, 1)
                    gc.bm_add_quad_g(bm, (cx0, cy0, zf), (cx1, cy0, zf), (cx1, cy1, zf), (cx0, cy1, zf), UV_LIVE_COUNT, 1)
                else:
                    # -Z outward normal: viewer at -Z sees left=maxX, right=minX -> countdown reads FORWARD left-to-right!
                    gc.bm_add_quad_g(bm, (lx1, ly0, zf), (lx0, ly0, zf), (lx0, ly1, zf), (lx1, ly1, zf), UV_LIVE_LENS, 1)
                    gc.bm_add_quad_g(bm, (cx1, cy0, zf), (cx0, cy0, zf), (cx0, cy1, zf), (cx1, cy1, zf), UV_LIVE_COUNT, 1)

        # Steel mounting flange base flush at Y = 0.0..0.12m (X = 0)
        gc.bm_add_box_uv_g(bm, (0.0, 0.06, 0.0), (0.48, 0.12, 0.48), 0, UV_TL_STEEL, skip_bottom=True)
        # Main vertical galvanized octagonal pole at X = 0 (Y = 0.12..6.85m)
        gc.bm_add_cyl_uv_g(bm, (0.0, 3.485, 0.0), 0.14, 0.098, 6.73, axis_g="Y", segs=8, mat_idx=0, uv_box=UV_TL_STEEL)

        # Horizontal cantilevered arm extending along -X (X = 0.0..-5.00m) at Y = 6.02m (underside Y = 5.95m >= 5.38m!)
        gc.bm_add_cyl_uv_g(bm, (-2.50, 6.02, 0.0), 0.072, 0.056, 5.00, axis_g="X", segs=8, mat_idx=0, uv_box=UV_TL_STEEL)
        # Diagonal upper steel tie-rod strut from pole top (Y = 6.72) to arm (-1.85, 6.05)
        gc.bm_add_beam_g(bm, (-0.08, 6.72, 0.0), (-1.85, 6.05, 0.0), 0.055, 0, UV_TL_STEEL)

        # Overhead Dual-Faced Signal Head at X = -3.40m, Y_center = 6.02m (bottom strictly Y = 5.44m >= 5.38m!)
        add_signal_head_assembly(x_center=-3.40, y_center=6.02, scale_s=1.0)

        # Side Dual-Faced Signal Head on short horizontal bracket at X = -0.65m, Y = 3.50m (compact 0.72x scale -> X in [-1.06..-0.24])
        gc.bm_add_box_uv_g(bm, (-0.48, 3.50, 0.0), (0.96, 0.08, 0.08), 0, UV_TL_STEEL)
        add_signal_head_assembly(x_center=-0.65, y_center=3.50, scale_s=0.72)

        out_path = os.path.join(PROPS_DIR, "prop_vn_traffic_light.glb")
        return gc.export_world_glb(
            "Prop_VN_TrafficLight", bm, [m_props, m_live], out_path,
            smooth=False, recalc_normals=False,
        )

    # -----------------------------------------------------------------------
    # 12. prop_vn_sidewalk_life.glb (NEW — Authentic Vietnamese Sidewalk Street-Life Cluster)
    #     <= 450 tris, X in [-2.1..+2.1], Z in [-1.0..+1.0], Y = 0.0..2.75m, single material!
    #     Blue-white striped cafe sun umbrella + 2 low plastic tables & 4 blue/red plastic stools,
    #     galvanized electrical cabinet (tu dien), 2 black-yellow concrete bollards,
    #     green trash bin, and blue VN street-name pole!
    # -----------------------------------------------------------------------
    def build_sidewalk_life():
        gc.clear_scene_safely()
        m_var = make_variety_mat("mat_vn_buildings_variety", emission_strength=0.45, metallic=0.14, roughness=0.52)
        bm = bmesh.new()

        # 1. Blue-White Striped Sidewalk Cafe Sun Umbrella (X = -0.88, Z = -0.05, r = 0.94m, Y = 0..2.46m)
        ux, uz = -0.88, -0.05
        gc.bm_add_cyl_uv_g(bm, (ux, 0.07, uz), 0.22, 0.18, 0.14, axis_g="Y", segs=8, mat_idx=0, uv_box=UV_V_SW_CONC)
        gc.bm_add_cyl_uv_g(bm, (ux, 1.24, uz), 0.028, 0.024, 2.20, axis_g="Y", segs=6, mat_idx=0, uv_box=UV_V_SW_INOX)
        # 8-sided sloped striped octagonal umbrella canopy (Y_eave = 2.02m, Y_apex = 2.46m)
        uv_layer = bm.loops.layers.uv.verify()
        u0, v0, u1, v1 = UV_V_AWN_BLUE
        r_umb = 0.94
        apex_v = bm.verts.new(gc.g2b(ux, 2.46, uz))
        rim_v = [
            bm.verts.new(gc.g2b(ux + math.cos(2.0 * math.pi * i / 8.0) * r_umb, 2.02, uz + math.sin(2.0 * math.pi * i / 8.0) * r_umb))
            for i in range(8)
        ]
        # Top & underside triangular facets (CULL_BACK opaque safe!)
        for i in range(8):
            inext = (i + 1) % 8
            f_top = bm.faces.new((rim_v[inext], rim_v[i], apex_v))
            f_top.material_index = 0
            for lp, uv in zip(f_top.loops, ((u0, v0), (u1, v0), (0.5 * (u0 + u1), v1))):
                lp[uv_layer].uv = uv
        # Underside slightly lowered apex so CULL_BACK shows striped underside looking up!
        apex_b = bm.verts.new(gc.g2b(ux, 2.41, uz))
        rim_b = [
            bm.verts.new(gc.g2b(ux + math.cos(2.0 * math.pi * i / 8.0) * r_umb, 1.99, uz + math.sin(2.0 * math.pi * i / 8.0) * r_umb))
            for i in range(8)
        ]
        for i in range(8):
            inext = (i + 1) % 8
            f_bot = bm.faces.new((rim_b[i], rim_b[inext], apex_b))
            f_bot.material_index = 0
            for lp, uv in zip(f_bot.loops, ((u0, v0), (u1, v0), (0.5 * (u0 + u1), v1))):
                lp[uv_layer].uv = uv

        # 2. Two Low Vietnamese Plastic Tables & 4 Blue/Red Plastic Stools under/beside umbrella
        def add_plastic_table(tx: float, tz: float, uv_col):
            gc.bm_add_box_uv_g(bm, (tx, 0.49, tz), (0.56, 0.04, 0.42), 0, uv_col)
            for lx in (-0.23, 0.23):
                for lz in (-0.16, 0.16):
                    gc.bm_add_box_uv_g(bm, (tx + lx, 0.235, tz + lz), (0.04, 0.47, 0.04), 0, uv_col, skip_bottom=True)

        def add_plastic_stool(sx: float, sz: float, uv_col):
            # Compact stackable tapered Vietnamese plastic stool (0.28m W x 0.30m H)
            gc.bm_add_box_uv_g(bm, (sx, 0.29, sz), (0.28, 0.04, 0.28), 0, uv_col)
            gc.bm_add_box_uv_g(bm, (sx, 0.135, sz), (0.24, 0.27, 0.24), 0, uv_col, skip_bottom=True, skip_top=True)

        add_plastic_table(-1.26, 0.12, UV_V_SW_BLUE)
        add_plastic_table(-0.42, 0.18, UV_V_SW_RED)
        add_plastic_stool(-1.66, 0.12, UV_V_SW_RED)
        add_plastic_stool(-1.22, -0.34, UV_V_SW_BLUE)
        add_plastic_stool(-0.42, -0.30, UV_V_SW_RED)
        add_plastic_stool(-0.02, 0.24, UV_V_SW_BLUE)

        # 3. Galvanized Electrical Utility Cabinet (Tu Dien Luc) at X = +0.62, Z = -0.34
        gc.bm_add_box_uv_g(bm, (0.62, 0.14, -0.34), (0.78, 0.28, 0.54), 0, UV_V_SW_CONC, skip_bottom=True)
        gc.bm_add_box_uv_g(
            bm, (0.62, 0.94, -0.34), (0.70, 1.32, 0.46), 0,
            uv_front=UV_V_ELEC_CAB, uv_back=UV_V_SW_INOX,
            uv_left=UV_V_SW_INOX, uv_right=UV_V_SW_INOX,
            uv_top=UV_V_SW_INOX, skip_bottom=True,
        )

        # 4. Green Municipal Sidewalk Trash Bin at X = +1.34, Z = -0.30
        gc.bm_add_box_uv_g(bm, (1.34, 0.38, -0.30), (0.42, 0.76, 0.40), 0, UV_V_SW_GREEN, skip_bottom=True)
        gc.bm_add_box_uv_g(bm, (1.34, 0.84, -0.30), (0.44, 0.18, 0.42), 0, UV_V_SW_GREEN)

        # 5. Two Black-Yellow Concrete Sidewalk Bollards along curb line (Z = +0.76m)
        for bx in (-1.86, 1.86):
            gc.bm_add_cyl_uv_g(bm, (bx, 0.41, 0.76), 0.085, 0.080, 0.82, axis_g="Y", segs=8, mat_idx=0, uv_box=UV_V_HAZ_STRIPE)

        # 6. Blue Vietnamese Street-Name Pole ("XA LO HA NOI") at X = +1.76, Z = -0.44 (max Y = 2.72m <= 2.75m!)
        gc.bm_add_cyl_uv_g(bm, (1.76, 1.35, -0.44), 0.036, 0.032, 2.70, axis_g="Y", segs=6, mat_idx=0, uv_box=UV_V_SW_INOX)
        gc.bm_add_box_uv_g(
            bm, (1.76, 2.55, -0.44), (0.64, 0.28, 0.05), 0,
            uv_front=UV_V_STREET_SIGN, uv_back=UV_V_STREET_SIGN,
            uv_left=UV_V_SW_BLUE, uv_right=UV_V_SW_BLUE,
            uv_top=UV_V_SW_BLUE, uv_bottom=UV_V_SW_BLUE,
        )

        out_path = os.path.join(PROPS_DIR, "prop_vn_sidewalk_life.glb")
        return gc.export_world_glb(
            "Prop_VN_SidewalkLife", bm, [m_var], out_path,
            smooth=False, recalc_normals=False,
        )

    builders = [
        build_bxmd_moi_terminal,
        build_bxmd_gate,
        build_vn_repair_garage,
        build_shophouse_row_a,
        build_shophouse_row_b,
        build_shophouse_row_c,
        build_corner_building,
        build_factory_compound,
        build_apartment_midrise,
        build_utility_pole,
        build_traffic_light,
        build_sidewalk_life,
    ]
    results = []
    for fn in builders:
        results.append(fn())
    gc.clear_scene_safely()
    total_kb = sum(r["bytes"] for r in results) / 1024.0
    print(f"\n[REV3 DONE] Built {len(results)}/12 Rev 3 GLBs ({total_kb:.1f} KB total).")
    return results


# ===========================================================================
# PART 3: OPTIONAL CYCLES QA CONTACT SHEET RENDERER (_staging/world_vn_qa/)
# ===========================================================================
def render_rev3_qa_sheets():
    """Re-import all 12 Rev 3 GLBs & render Day/Night QA sheets strictly to _staging/world_vn_qa/."""
    import bpy
    from mathutils import Vector

    if SCRIPT_DIR not in sys.path:
        sys.path.insert(0, SCRIPT_DIR)
    import glb_common as gc

    os.makedirs(QA_DIR, exist_ok=True)

    def setup_scene(sun_energy: float = 3.2, sky_col=(0.45, 0.62, 0.85)):
        gc.clear_scene_safely()
        scene = bpy.context.scene
        scene.render.engine = "CYCLES"
        scene.cycles.device = "CPU"
        scene.cycles.samples = 16
        scene.cycles.use_denoising = True
        scene.render.resolution_x = 1280
        scene.render.resolution_y = 720
        scene.render.resolution_percentage = 100
        scene.render.image_settings.file_format = "PNG"
        scene.view_settings.view_transform = "AgX"
        scene.view_settings.exposure = 0.0
        scene.world = bpy.data.worlds.new("QA_Rev3_World")
        scene.world.use_nodes = True
        nt = scene.world.node_tree
        nt.nodes.clear()
        bg = nt.nodes.new("ShaderNodeBackground")
        bg.inputs["Color"].default_value = (*sky_col, 1.0)
        bg.inputs["Strength"].default_value = 0.85 if sun_energy > 1.0 else 0.18
        out = nt.nodes.new("ShaderNodeOutputWorld")
        nt.links.new(bg.outputs["Background"], out.inputs["Surface"])

        l_data = bpy.data.lights.new("Sun", type="SUN")
        l_data.energy = sun_energy
        l_obj = bpy.data.objects.new("Sun", l_data)
        bpy.context.collection.objects.link(l_obj)
        l_obj.rotation_euler = (math.radians(52), math.radians(16), math.radians(-32))

        bpy.ops.mesh.primitive_plane_add(size=260.0, location=(0.0, 0.0, -0.01))
        gnd = bpy.context.active_object
        gm = bpy.data.materials.new("QA_Ground")
        gm.use_nodes = True
        gm.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.26, 0.28, 0.27, 1.0)
        gm.node_tree.nodes["Principled BSDF"].inputs["Roughness"].default_value = 0.90
        gnd.data.materials.append(gm)

    def import_glb(rel_path: str, loc_b=(0.0, 0.0, 0.0), rot_z_deg: float = 0.0):
        full = os.path.join(WORLD_VN_DIR, *rel_path.split("/"))
        before = set(bpy.data.objects)
        bpy.ops.import_scene.gltf(filepath=full)
        added = [o for o in bpy.data.objects if o not in before]
        for r in [o for o in added if o.parent is None]:
            r.rotation_mode = "XYZ"
            r.location = Vector(loc_b)
            r.rotation_euler.z += math.radians(rot_z_deg)

    def render_cam(cam_loc, target, fname: str, lens: float = 35.0):
        cd = bpy.data.cameras.new("QA_Cam")
        cd.lens = lens
        cd.clip_end = 500.0
        cam = bpy.data.objects.new("QA_Cam", cd)
        bpy.context.collection.objects.link(cam)
        cam.location = Vector(cam_loc)
        cam.rotation_euler = (Vector(target) - cam.location).to_track_quat("-Z", "Y").to_euler()
        bpy.context.scene.camera = cam
        out_p = os.path.join(QA_DIR, fname)
        bpy.context.scene.render.filepath = out_p
        bpy.ops.render.render(write_still=True)
        bpy.data.objects.remove(cam, do_unlink=True)
        print(f"[QA RENDER] Saved {out_p}")

    # Sheet 1 & 2: Hero Landmarks (BXMD Moi Terminal, BXMD Gate, Repair Garage) Day & Night
    for tag, sun_e, sky_c in (("day", 3.2, (0.45, 0.64, 0.88)), ("night", 0.06, (0.015, 0.025, 0.05))):
        setup_scene(sun_energy=sun_e, sky_col=sky_c)
        import_glb("landmarks/hero_bxmd_moi_terminal.glb", (-26.0, 8.0, 0.0))
        import_glb("landmarks/hero_bxmd_gate.glb", (26.0, -6.0, 0.0))
        import_glb("landmarks/hero_vn_repair_garage.glb", (56.0, 6.0, 0.0))
        render_cam((16.0, -82.0, 17.5), (12.0, 4.0, 6.5), f"rev3_qa_01_heroes_{tag}.png", lens=31.0)

    # Sheet 3: Shophouse Rows A, B, C Lineup (Day)
    setup_scene(sun_energy=3.3)
    import_glb("buildings/kit_vn_shophouse_row_a.glb", (-30.0, 0.0, 0.0))
    import_glb("buildings/kit_vn_shophouse_row_b.glb", (  0.0, 0.0, 0.0))
    import_glb("buildings/kit_vn_shophouse_row_c.glb", ( 30.0, 0.0, 0.0))
    render_cam((2.0, -68.0, 13.5), (0.0, 0.0, 6.5), "rev3_qa_02_rows_abc.png", lens=32.0)

    # Sheet 4: Corner Building, Factory Compound & 7-Story Apartment Midrise (Day)
    setup_scene(sun_energy=3.3)
    import_glb("buildings/kit_vn_corner_building.glb", (-28.0, 0.0, 0.0), rot_z_deg=-25.0)
    import_glb("buildings/kit_vn_factory_compound.glb", (  0.0, 0.0, 0.0))
    import_glb("buildings/kit_vn_apartment_midrise.glb", ( 29.0, 0.0, 0.0))
    render_cam((4.0, -66.0, 16.0), (2.0, 0.0, 10.0), "rev3_qa_03_corner_factory_apt.png", lens=32.0)

    # Sheet 5: Street Props Close-Up (Utility Pole, Dual-Mat Traffic Light +Z/-Z, Sidewalk Life)
    setup_scene(sun_energy=3.2)
    import_glb("props/prop_vn_utility_pole.glb", (-6.2, 0.0, 0.0))
    import_glb("props/prop_vn_traffic_light.glb", ( 0.8, 0.0, 0.0))
    import_glb("props/prop_vn_traffic_light.glb", ( 3.4, 3.0, 0.0), rot_z_deg=180.0)
    import_glb("props/prop_vn_sidewalk_life.glb", ( 6.4, -1.0, 0.0))
    render_cam((0.5, -17.5, 4.6), (0.4, 0.0, 3.6), "rev3_qa_04_props_detail.png", lens=34.0)
    gc.clear_scene_safely()


def main():
    args = sys.argv[1:]
    if "--" in args:
        args = args[args.index("--") + 1:]

    in_blender = False
    try:
        import bpy  # noqa: F401
        in_blender = True
    except ImportError:
        in_blender = False

    if "--textures-only" in args or not in_blender:
        generate_variety_textures()
        if not in_blender and "--textures-only" not in args:
            print("[INFO] System Python mode complete (2 variety textures generated).")
            print("[INFO] Run inside Blender 5.3 to build all 12 Rev 3 GLBs.")
        return

    if "--qa-renders" in args:
        render_rev3_qa_sheets()
        return

    build_all_rev3_glbs()


if __name__ == "__main__":
    main()
