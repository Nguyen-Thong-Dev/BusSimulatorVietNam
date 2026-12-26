#!/usr/bin/env python3
"""v0.2.0 Gold Living City Asset Kit Builder (ADR-0008 Rev 2).

Portable dual-mode builder (ZERO hardcoded paths, ZERO forbidden emojis,
NEVER calls bpy.ops.wm.read_factory_settings()):
  1. System Python mode (with Pillow + NumPy):
       python tools/blender/world_vn/build_city_kit_v2.py
     Generates 3 strictly Square PoT textures in assets/world_vn/textures/:
       - vn_street_props_atlas_albedo.jpg    (512x512 ICC-free baseline JPEG q=88)
       - vn_street_props_atlas_emissive.png  (256x256 sRGB PNG night glow)
       - vn_treeline_curtain_rgba.png        (512x512 RGBA PNG, seamlessly tileable horizontally,
                                              alpha-edge dilated for alphaMode=MASK)
  2. Blender 5.3 mode (headless CLI or Blender MCP):
       blender --background --python tools/blender/world_vn/build_city_kit_v2.py
     Generates 10 modular GLBs (base Y=0.0, front +Z, CULL_BACK, external shared URIs):
       - assets/world_vn/buildings/kit_vn_shophouse_row_a.glb     (<= 1,350 tris)
       - assets/world_vn/buildings/kit_vn_shophouse_row_b.glb     (<= 1,350 tris)
       - assets/world_vn/landmarks/hero_metro_suoi_tien.glb       (<= 4,200 tris)
       - assets/world_vn/landmarks/hero_pedestrian_overpass.glb   (<= 1,800 tris, >= 6.2m clear)
       - assets/world_vn/props/prop_vn_traffic_light.glb          (<= 380 tris, >= 5.3m clear)
       - assets/world_vn/props/prop_vn_bus_shelter.glb            (<= 350 tris)
       - assets/world_vn/props/prop_vn_billboard.glb              (<= 260 tris)
       - assets/world_vn/props/prop_vn_median_lamp.glb            (<= 260 tris, mat_lamp_emissive)
       - assets/world_vn/props/prop_vn_parked_coach.glb           (<= 650 tris)
       - assets/world_vn/props/prop_vn_parked_street.glb          (<= 580 tris)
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
FONT_BOLD = os.path.join(REPO_ROOT, "assets", "fonts", "BeVietnamPro-Bold.ttf")
FONT_SEMI = os.path.join(REPO_ROOT, "assets", "fonts", "BeVietnamPro-SemiBold.ttf")

for _d in (TEX_DIR, BUILDINGS_DIR, LANDMARKS_DIR, PROPS_DIR):
    os.makedirs(_d, exist_ok=True)


# ===========================================================================
# PART 1: PROCEDURAL SQUARE POT TEXTURES (System Python + Pillow + NumPy)
# ===========================================================================
def generate_city_kit_textures() -> list:
    """Generate the 3 new v0.2.0 Gold Living City square PoT textures."""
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

    def draw_centered_text(draw, box, text: str, font, fill, stroke_w: int = 0, stroke_fill=(0, 0, 0)):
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

    def dilate_alpha_edges_wrap_x(rgba: np.ndarray, iterations: int = 16) -> np.ndarray:
        """Bleed opaque RGB into alpha==0 pixels (wrapping horizontally, clamping vertically)."""
        out = rgba.copy()
        rgb = out[:, :, :3].astype(np.float32)
        mask = out[:, :, 3] > 28
        h, w = mask.shape
        for _ in range(iterations):
            if mask.all():
                break
            acc_rgb = np.zeros_like(rgb)
            acc_cnt = np.zeros((h, w), dtype=np.float32)
            for dy, dx in ((-1, 0), (1, 0), (0, -1), (0, 1), (-1, -1), (-1, 1), (1, -1), (1, 1)):
                # Horizontal wrap for seamless tileability; clamp vertically so top doesn't bleed from bottom
                mx = np.roll(mask, dx, axis=1)
                rx = np.roll(rgb, dx, axis=1)
                if dy == -1:
                    s_mask = np.vstack([mx[1:], mx[-1:]])
                    s_rgb = np.vstack([rx[1:], rx[-1:]])
                elif dy == 1:
                    s_mask = np.vstack([mx[:1], mx[:-1]])
                    s_rgb = np.vstack([rx[:1], rx[:-1]])
                else:
                    s_mask = mx
                    s_rgb = rx
                acc_rgb += s_rgb * s_mask[:, :, None]
                acc_cnt += s_mask.astype(np.float32)
            fill = (~mask) & (acc_cnt > 0.5)
            if not fill.any():
                break
            rgb[fill] = acc_rgb[fill] / acc_cnt[fill, None]
            mask = mask | fill
        out[:, :, :3] = np.clip(rgb, 0, 255).astype(np.uint8)
        return out

    # -----------------------------------------------------------------------
    # TEXTURE 1 & 2: vn_street_props_atlas_albedo.jpg (512) & emissive.png (256)
    # Supersampled at 1024x1024 for crisp Vietnamese signage & fine details
    # -----------------------------------------------------------------------
    S = 1024
    albedo = Image.new("RGB", (S, S), (36, 40, 46))
    emissive = Image.new("RGB", (S, S), (0, 0, 0))
    da = ImageDraw.Draw(albedo)
    de = ImageDraw.Draw(emissive)

    # === QUADRANT TOP-LEFT (x: 0..512, y: 0..512 | u: 0..0.5, v: 0.5..1.0) ===
    # Billboard 1 (upper half y: 0..256): VN-OIL | DAU DIESEL 0.05S - BEN BI MOI NEO DUONG
    da.rectangle([0, 0, 512, 256], fill=(182, 22, 22))
    de.rectangle([4, 4, 508, 252], fill=(120, 18, 14))
    # Subtle warm sunset-gold lower ribbon & diagonal speed stripe
    da.polygon([(0, 190), (512, 168), (512, 256), (0, 256)], fill=(238, 174, 24))
    de.polygon([(4, 192), (508, 170), (508, 252), (4, 252)], fill=(185, 132, 18))
    da.rectangle([4, 4, 508, 252], outline=(248, 212, 76), width=6)
    # Original geometric fuel-drop emblem on left
    da.ellipse([20, 36, 114, 130], fill=(248, 192, 34), outline=(255, 255, 255), width=5)
    da.polygon([(67, 50), (90, 92), (67, 118), (44, 92)], fill=(188, 24, 22))
    de.ellipse([20, 36, 114, 130], fill=(224, 168, 28), outline=(255, 255, 255), width=4)
    de.polygon([(67, 50), (90, 92), (67, 118), (44, 92)], fill=(148, 20, 16))
    draw_centered_text(da, (124, 22, 496, 94), "VN-OIL  |  DIESEL 0.05S", get_font(27, True), (255, 255, 255), 2, (90, 10, 10))
    draw_centered_text(de, (124, 22, 496, 94), "VN-OIL  |  DIESEL 0.05S", get_font(27, True), (255, 252, 242))
    draw_centered_text(da, (124, 96, 496, 158), "DẦU DIESEL SẠCH CHUẨN QUỐC TẾ", get_font(19, True), (255, 238, 146))
    draw_centered_text(de, (124, 96, 496, 158), "DẦU DIESEL SẠCH CHUẨN QUỐC TẾ", get_font(19, True), (240, 215, 112))
    draw_centered_text(da, (18, 188, 494, 242), "BỀN BỈ MỌI NẺO ĐƯỜNG  -  PHỤC VỤ 24/24", get_font(19, True), (36, 18, 12))
    draw_centered_text(de, (18, 188, 494, 242), "BỀN BỈ MỌI NẺO ĐƯỜNG  -  PHỤC VỤ 24/24", get_font(19, True), (48, 24, 10))

    # Billboard 2 (lower half y: 256..512): DA LAT NGAN HOA | TUYEN SAI GON - DA LAT
    da.rectangle([0, 256, 512, 512], fill=(12, 82, 86))
    de.rectangle([4, 260, 508, 508], fill=(10, 66, 72))
    # Stylized misty Central Highlands mountain ridge + warm golden amber sunset glow
    da.ellipse([364, 282, 466, 384], fill=(244, 174, 46))
    de.ellipse([364, 282, 466, 384], fill=(230, 152, 32))
    da.polygon([(4, 444), (118, 366), (222, 424), (350, 344), (508, 426), (508, 508), (4, 508)], fill=(10, 56, 54))
    de.polygon([(4, 444), (118, 366), (222, 424), (350, 344), (508, 426), (508, 508), (4, 508)], fill=(8, 42, 44))
    da.rectangle([4, 440, 508, 508], fill=(224, 134, 26))
    de.rectangle([4, 440, 508, 508], fill=(186, 108, 20))
    da.rectangle([4, 260, 508, 508], outline=(245, 202, 88), width=6)
    draw_centered_text(da, (14, 276, 420, 356), "ĐÀ LẠT NGÀN HOA", get_font(38, True), (255, 236, 128), 2, (8, 44, 46))
    draw_centered_text(de, (14, 276, 420, 356), "ĐÀ LẠT NGÀN HOA", get_font(38, True), (255, 230, 118))
    draw_centered_text(da, (14, 358, 456, 422), "TUYẾN SÀI GÒN - ĐÀ LẠT  |  300 KM", get_font(22, True), (236, 252, 248))
    draw_centered_text(de, (14, 358, 456, 422), "TUYẾN SÀI GÒN - ĐÀ LẠT  |  300 KM", get_font(22, True), (200, 238, 234))
    draw_centered_text(da, (14, 446, 498, 500), "XE KHÁCH VIỆT  -  GIƯỜNG NẰM CAO CẤP", get_font(21, True), (255, 255, 255))
    draw_centered_text(de, (14, 446, 498, 500), "XE KHÁCH VIỆT  -  GIƯỜNG NẰM CAO CẤP", get_font(21, True), (242, 244, 240))

    # === QUADRANT TOP-RIGHT (x: 512..1024, y: 0..512 | u: 0.5..1.0, v: 0.5..1.0) ===
    # Traffic Light 3-Aspect Vertical Signal Face (x: 516..636, y: 6..336)
    da.rectangle([512, 0, 1024, 512], fill=(44, 48, 54))
    da.rounded_rectangle([516, 6, 636, 336], radius=14, fill=(28, 30, 34), outline=(18, 20, 24), width=5)
    # 3 circular signal lenses: Red (top), Yellow (mid), Bright Active Green (bottom)
    lenses = [
        (576, 64, (156, 26, 24), (112, 16, 12)),     # Red lens (rich ruby)
        (576, 171, (176, 128, 22), (96, 68, 10)),    # Amber lens
        (576, 278, (36, 242, 118), (64, 255, 138)),  # Bright glowing active Green GO lens!
    ]
    for cx, cy, col_a, col_e in lenses:
        da.ellipse([cx - 44, cy - 44, cx + 44, cy + 44], fill=(14, 16, 18))
        da.ellipse([cx - 38, cy - 38, cx + 38, cy + 38], fill=col_a)
        da.ellipse([cx - 22, cy - 22, cx + 10, cy + 10], fill=(min(255, col_a[0] + 45), min(255, col_a[1] + 45), min(255, col_a[2] + 45)))
        de.ellipse([cx - 36, cy - 36, cx + 36, cy + 36], fill=col_e)

    # Digital Countdown "28" LED Panel (x: 644..768, y: 6..152)
    da.rounded_rectangle([644, 6, 768, 152], radius=10, fill=(14, 18, 20), outline=(72, 78, 86), width=4)
    de.rounded_rectangle([650, 12, 762, 146], radius=8, fill=(6, 22, 14))
    draw_centered_text(da, (648, 16, 764, 142), "28", get_font(82, True), (52, 252, 124))
    draw_centered_text(de, (648, 16, 764, 142), "28", get_font(82, True), (72, 255, 140))

    # Charcoal Traffic Light Housing & Galvanized Pole Swatches
    da.rectangle([644, 160, 768, 248], fill=(38, 42, 48), outline=(24, 26, 30), width=3)
    da.rectangle([644, 254, 768, 336], fill=(166, 174, 182), outline=(126, 134, 142), width=3)
    for gy in range(262, 332, 12):
        da.line([(646, gy), (766, gy)], fill=(150, 158, 166), width=2)

    # HCMC Blue Bus Shelter Route Board (x: 776..1018, y: 6..336)
    da.rectangle([776, 6, 1018, 336], fill=(238, 244, 250), outline=(20, 78, 164), width=6)
    de.rectangle([782, 12, 1012, 330], fill=(108, 128, 150))
    da.rectangle([782, 12, 1012, 92], fill=(16, 86, 176))
    de.rectangle([782, 12, 1012, 92], fill=(24, 96, 188))
    draw_centered_text(da, (786, 16, 1008, 56), "TRẠM XE BUÝT TP.HCM", get_font(16, True), (255, 255, 255))
    draw_centered_text(de, (786, 16, 1008, 56), "TRẠM XE BUÝT TP.HCM", get_font(16, True), (242, 248, 255))
    draw_centered_text(da, (786, 54, 1008, 88), "TUYẾN 150  |  TUYẾN 56", get_font(15, True), (255, 224, 72))
    draw_centered_text(de, (786, 54, 1008, 88), "TUYẾN 150  |  TUYẾN 56", get_font(15, True), (248, 214, 64))
    # Route schematic line with glowing route stops
    da.line([(812, 118), (812, 298)], fill=(18, 114, 206), width=8)
    de.line([(812, 118), (812, 298)], fill=(38, 146, 232), width=6)
    stops = [
        (124, "BX MIỀN ĐÔNG MỚI"),
        (178, "GA SUỐI TIÊN"),
        (232, "NGÃ TƯ THỦ ĐỨC"),
        (286, "CẦU SÀI GÒN"),
    ]
    f_stop = get_font(14, True)
    for sy, sname in stops:
        da.ellipse([802, sy - 10, 822, sy + 10], fill=(242, 176, 26), outline=(16, 74, 156), width=3)
        de.ellipse([803, sy - 9, 821, sy + 9], fill=(240, 176, 32))
        da.text((832, sy - 9), sname, font=f_stop, fill=(24, 34, 48))
        de.text((832, sy - 9), sname, font=f_stop, fill=(32, 46, 62))
    da.rectangle([782, 308, 1012, 330], fill=(24, 134, 82))
    draw_centered_text(da, (786, 308, 1008, 330), "05:00 - 21:30  |  10 PHÚT/CHUYẾN", get_font(11, True), (255, 255, 255))

    # HCMC Bus Shelter Blue Roof Fascia (x: 516..836, y: 344..422)
    da.rectangle([516, 344, 836, 422], fill=(16, 84, 174), outline=(238, 244, 252), width=3)
    de.rectangle([520, 348, 832, 418], fill=(14, 62, 128))
    da.rectangle([516, 408, 836, 422], fill=(242, 184, 32))
    draw_centered_text(da, (526, 350, 826, 404), "NHÀ CHỜ XE BUÝT  |  TP.HCM", get_font(18, True), (255, 255, 255))
    draw_centered_text(de, (526, 350, 826, 404), "NHÀ CHỜ XE BUÝT  |  TP.HCM", get_font(18, True), (230, 242, 255))

    # Tinted Shelter Glass Panel (x: 842..1018, y: 344..422)
    da.rectangle([842, 344, 1018, 422], fill=(56, 98, 126), outline=(176, 186, 196), width=4)
    da.polygon([(856, 418), (904, 348), (928, 348), (880, 418)], fill=(86, 136, 166))
    da.polygon([(944, 418), (982, 348), (996, 348), (958, 418)], fill=(78, 126, 156))

    # Metro Line 1 Station Signboard Strip (x: 516..904, y: 428..506) — reused by hero_metro_suoi_tien.glb (+0 B VRAM!)
    # Deep Metro Cobalt-Blue background + crisp high-contrast WHITE lettering (razor sharp both Day AND Night!)
    da.rectangle([516, 428, 904, 506], fill=(14, 68, 148), outline=(232, 242, 252), width=4)
    de.rectangle([520, 432, 900, 502], fill=(16, 42, 86))
    da.rectangle([520, 432, 608, 502], fill=(238, 244, 252))
    de.rectangle([520, 432, 608, 502], fill=(175, 206, 238))
    draw_centered_text(da, (520, 434, 608, 474), "M1", get_font(30, True), (14, 68, 148))
    draw_centered_text(de, (520, 434, 608, 474), "M1", get_font(30, True), (18, 58, 132))
    draw_centered_text(da, (520, 472, 608, 500), "METRO 1", get_font(13, True), (20, 62, 128))
    draw_centered_text(de, (520, 472, 608, 500), "METRO 1", get_font(13, True), (24, 66, 134))
    draw_centered_text(da, (612, 434, 898, 472), "GA BẾN XE SUỐI TIÊN", get_font(24, True), (255, 255, 255))
    draw_centered_text(de, (612, 434, 898, 472), "GA BẾN XE SUỐI TIÊN", get_font(24, True), (235, 246, 255))
    draw_centered_text(da, (612, 472, 898, 500), "TUYẾN METRO SỐ 1  |  BẾN THÀNH - SUỐI TIÊN", get_font(12, True), (246, 214, 88))
    draw_centered_text(de, (612, 472, 898, 500), "TUYẾN METRO SỐ 1  |  BẾN THÀNH - SUỐI TIÊN", get_font(12, True), (195, 168, 62))

    # Dark Matte Rubber / Tire Tread Swatch (x: 910..1018, y: 428..506)
    da.rectangle([910, 428, 1018, 506], fill=(32, 34, 38))
    for rx in range(918, 1014, 14):
        da.line([(rx, 430), (rx, 504)], fill=(22, 24, 28), width=4)

    # === QUADRANT BOTTOM-LEFT (x: 0..512, y: 512..1024 | u: 0..0.5, v: 0..0.5) ===
    da.rectangle([0, 512, 512, 1024], fill=(224, 228, 232))

    # Parked Touring Coach Side Livery (x: 4..508, y: 516..686) — Original White / Sky-Blue / Orange
    da.rectangle([4, 516, 508, 686], fill=(240, 243, 246))
    # Tinted panoramic passenger window band (y: 528..602)
    da.rectangle([16, 528, 496, 602], fill=(24, 38, 48), outline=(16, 22, 28), width=3)
    # Subtle window glass reflections & vertical structural pillars
    for wx in range(64, 480, 58):
        da.rectangle([wx - 4, 528, wx + 4, 602], fill=(18, 24, 30))
        da.polygon([(wx + 8, 598), (wx + 24, 532), (wx + 36, 532), (wx + 20, 598)], fill=(42, 64, 78))
    # Warm subtle night cabin glow behind passenger windows
    de.rectangle([22, 534, 490, 596], fill=(56, 46, 30))
    # Sky-blue & vibrant orange dynamic swooshes along mid-body (y: 604..646)
    da.polygon([(4, 604), (508, 604), (508, 636), (4, 644)], fill=(18, 126, 206))
    da.polygon([(4, 636), (508, 624), (508, 648), (4, 654)], fill=(238, 114, 24))
    draw_centered_text(da, (100, 604, 412, 634), "XE KHÁCH VIỆT  |  EXPRESS 45", get_font(20, True), (255, 255, 255))
    # Lower silver-white luggage bays & seams (y: 652..686)
    da.rectangle([4, 652, 508, 686], fill=(214, 220, 226))
    for lx in (96, 198, 300, 402):
        da.line([(lx, 652), (lx, 686)], fill=(120, 128, 136), width=3)
    # Amber side marker dots
    for mx in (42, 256, 470):
        da.rectangle([mx - 6, 672, mx + 6, 680], fill=(246, 178, 30))
        de.rectangle([mx - 6, 672, mx + 6, 680], fill=(240, 162, 22))

    # Coach Front Fascia (x: 4..174, y: 692..862)
    da.rectangle([4, 692, 174, 862], fill=(238, 242, 246))
    da.rectangle([10, 698, 168, 720], fill=(18, 126, 206))
    # LED Destination board
    da.rectangle([30, 702, 148, 718], fill=(16, 20, 24))
    draw_centered_text(da, (30, 702, 148, 718), "SÀI GÒN - ĐÀ LẠT", get_font(11, True), (255, 198, 48))
    draw_centered_text(de, (30, 702, 148, 718), "SÀI GÒN - ĐÀ LẠT", get_font(11, True), (242, 172, 34))
    # Panoramic front windshield
    da.rectangle([12, 722, 166, 796], fill=(24, 38, 50), outline=(14, 18, 22), width=3)
    da.polygon([(24, 792), (62, 726), (92, 726), (54, 792)], fill=(46, 68, 84))
    # Front nose accent + original geometric diamond badge + headlights + bumper
    da.rectangle([4, 798, 174, 816], fill=(238, 114, 24))
    da.polygon([(89, 800), (102, 809), (89, 818), (76, 809)], fill=(250, 252, 255))
    da.rectangle([4, 818, 174, 862], fill=(224, 230, 236))
    # Headlights (left & right) glowing cleanly
    for hx0, hx1 in ((12, 46), (132, 166)):
        da.rounded_rectangle([hx0, 824, hx1, 842], radius=5, fill=(248, 246, 228), outline=(72, 78, 86), width=2)
        de.rounded_rectangle([hx0 + 2, 826, hx1 - 2, 840], radius=4, fill=(235, 224, 182))
    # Center radiator grille & yellow Vietnamese commercial plate
    da.rectangle([54, 822, 124, 842], fill=(42, 46, 52))
    da.rectangle([62, 845, 116, 858], fill=(244, 198, 32), outline=(24, 24, 24), width=1)

    # Coach Rear Panel (x: 180..350, y: 692..862)
    da.rectangle([180, 692, 350, 862], fill=(236, 240, 244))
    da.rectangle([186, 698, 344, 718], fill=(18, 126, 206))
    # Upper red marker lamps
    for rx in (194, 332):
        da.rectangle([rx, 702, rx + 10, 712], fill=(232, 34, 30))
        de.rectangle([rx, 702, rx + 10, 712], fill=(220, 32, 24))
    da.rectangle([194, 724, 336, 774], fill=(24, 36, 46), outline=(18, 22, 26), width=3)
    da.rectangle([180, 780, 350, 808], fill=(238, 114, 24))
    draw_centered_text(da, (186, 782, 344, 806), "XE KHÁCH VIỆT", get_font(16, True), (255, 255, 255))
    # Rear crimson taillights + engine cooling vents + yellow plate
    for tx0, tx1 in ((188, 214), (316, 342)):
        da.rounded_rectangle([tx0, 816, tx1, 848], radius=4, fill=(208, 24, 24), outline=(48, 20, 20), width=2)
        de.rounded_rectangle([tx0 + 2, 818, tx1 - 2, 846], radius=3, fill=(215, 28, 22))
    for vy in range(818, 846, 6):
        da.line([(224, vy), (306, vy)], fill=(86, 92, 98), width=2)
    da.rectangle([238, 848, 292, 860], fill=(244, 198, 32), outline=(24, 24, 24), width=1)

    # Coach Roof & AC Pod Swatch (x: 356..508, y: 692..774)
    da.rectangle([356, 692, 508, 774], fill=(232, 236, 240), outline=(186, 194, 202), width=3)
    for ay in range(704, 766, 12):
        da.line([(372, ay), (492, ay)], fill=(154, 162, 170), width=3)

    # Rubber Tread & Alloy Wheel Rim Swatches (x: 356..508, y: 780..862)
    da.rectangle([356, 780, 420, 862], fill=(32, 34, 38))
    da.rectangle([424, 780, 508, 862], fill=(30, 32, 36))
    wcx, wcy = 466, 821
    da.ellipse([wcx - 38, wcy - 38, wcx + 38, wcy + 38], fill=(26, 28, 32), outline=(44, 48, 52), width=3)
    da.ellipse([wcx - 24, wcy - 24, wcx + 24, wcy + 24], fill=(184, 192, 200), outline=(104, 110, 118), width=3)
    da.ellipse([wcx - 9, wcy - 9, wcx + 9, wcy + 9], fill=(122, 128, 136))

    # Parked Vietnamese Sedan Panels (x: 4..304, y: 868..1020)
    # Sedan Side (4..212, 868..962): Pearl silver body + tinted side cabin glass
    da.rectangle([4, 868, 212, 962], fill=(208, 214, 220))
    da.polygon([(46, 908), (74, 876), (156, 876), (186, 908)], fill=(28, 42, 54), outline=(22, 26, 30))
    da.line([(114, 876), (114, 908)], fill=(24, 28, 32), width=4)
    da.line([(114, 910), (114, 956)], fill=(142, 148, 154), width=2)
    da.rectangle([4, 948, 212, 962], fill=(54, 58, 64))
    # Sedan Front (4..104, 966..1020)
    da.rectangle([4, 966, 104, 1020], fill=(206, 212, 218))
    da.rectangle([32, 984, 76, 1004], fill=(36, 40, 46))
    for sx0, sx1 in ((8, 28), (80, 100)):
        da.rectangle([sx0, 982, sx1, 998], fill=(246, 244, 224))
        de.rectangle([sx0 + 1, 984, sx1 - 1, 996], fill=(175, 168, 136))
    # Sedan Rear (108..212, 966..1020)
    da.rectangle([108, 966, 212, 1020], fill=(204, 210, 216))
    for sx0, sx1 in ((114, 136), (184, 206)):
        da.rectangle([sx0, 980, sx1, 996], fill=(204, 28, 28))
        de.rectangle([sx0 + 1, 982, sx1 - 1, 994], fill=(165, 22, 20))
    da.rectangle([146, 994, 174, 1008], fill=(242, 244, 246), outline=(42, 46, 52), width=1)
    # Sedan Roof / Hood Metallic Silver (218..304, 868..962)
    da.rectangle([218, 868, 304, 962], fill=(214, 220, 226), outline=(168, 174, 182), width=2)

    # Parked Vietnamese Motorbikes / Scooters (x: 218..508, y: 868..1020)
    # Crimson scooter body fairing (310..408, 868..962)
    da.rectangle([310, 868, 408, 962], fill=(176, 28, 34))
    da.rectangle([310, 928, 408, 962], fill=(38, 42, 48))
    da.line([(316, 916), (402, 900)], fill=(238, 240, 244), width=5)
    # Ocean-blue/pearl scooter body fairing (412..508, 868..962)
    da.rectangle([412, 868, 508, 962], fill=(26, 98, 164))
    da.rectangle([412, 928, 508, 962], fill=(224, 228, 232))
    da.line([(418, 914), (502, 898)], fill=(242, 184, 38), width=5)
    # Scooter Headlight & Front Shield (218..360, 966..1020)
    da.rectangle([218, 966, 360, 1020], fill=(46, 50, 56))
    da.rounded_rectangle([264, 974, 314, 1002], radius=8, fill=(244, 244, 228))
    de.rounded_rectangle([268, 978, 310, 998], radius=6, fill=(140, 134, 106))
    # Scooter Black Leather Seat (366..508, 966..1020)
    da.rectangle([366, 966, 508, 1020], fill=(34, 36, 40))

    # === QUADRANT BOTTOM-RIGHT (x: 512..1024, y: 512..1024 | u: 0.5..1.0, v: 0..0.5) ===
    # Clean 2x2 Corrugated Colorful Shipping Container Side Panels (ICD Tan Van & Cang Dong Nai!)
    containers = [
        (512, 512, (164, 34, 34), "VN-TRANS", "40FT"),        # Crimson Red
        (768, 512, (24, 86, 146), "SAIGON PORT", "40HC"),     # Ocean Blue
        (512, 768, (186, 86, 34), "DONG NAI CARGO", "40FT"),  # Rust Orange
        (768, 768, (26, 114, 116), "MEKONG LINE", "40HC"),    # Steel Teal
    ]
    for cx0, cy0, base_c, brand_txt, code_txt in containers:
        cw, ch = 256, 256
        da.rectangle([cx0, cy0, cx0 + cw, cy0 + ch], fill=base_c)
        # Vertical trapezoidal steel corrugation ribs (bright crest + shadowed trough)
        dark_c = tuple(max(0, c - 38) for c in base_c)
        lite_c = tuple(min(255, c + 28) for c in base_c)
        for rx in range(cx0 + 12, cx0 + cw - 12, 14):
            da.rectangle([rx, cy0 + 16, rx + 5, cy0 + ch - 16], fill=lite_c)
            da.rectangle([rx + 6, cy0 + 16, rx + 10, cy0 + ch - 16], fill=dark_c)
        # Top & bottom structural box rails + heavy corner castings
        rail_c = tuple(max(0, c - 22) for c in base_c)
        da.rectangle([cx0, cy0, cx0 + cw, cy0 + 18], fill=rail_c)
        da.rectangle([cx0, cy0 + ch - 18, cx0 + cw, cy0 + ch], fill=rail_c)
        da.rectangle([cx0, cy0, cx0 + 12, cy0 + ch], fill=rail_c)
        da.rectangle([cx0 + cw - 12, cy0, cx0 + cw, cy0 + ch], fill=rail_c)
        for bx in (cx0 + 2, cx0 + cw - 16):
            for by in (cy0 + 2, cy0 + ch - 16):
                da.rectangle([bx, by, bx + 14, by + 14], fill=(64, 68, 74))
        # Crisp white shipping stencil lettering across corrugations
        draw_centered_text(da, (cx0 + 16, cy0 + 82, cx0 + cw - 16, cy0 + 144), brand_txt, get_font(24, True), (242, 244, 246), 1, dark_c)
        draw_centered_text(da, (cx0 + 16, cy0 + 144, cx0 + cw - 16, cy0 + 188), f"VN-C {code_txt}", get_font(16, True), (232, 232, 224))
        # Subtle weathering rust/dust near base
        da.rectangle([cx0 + 12, cy0 + ch - 26, cx0 + cw - 12, cy0 + ch - 18], fill=dark_c)

    # Subtle micro-grain on opaque panels & unsharp mask for crisp readable text at 512x512
    albedo_512 = resize_sq(albedo, 512).filter(ImageFilter.UnsharpMask(radius=0.7, percent=40, threshold=2))
    emissive_256 = resize_sq(emissive, 256)

    p_props_alb = os.path.join(TEX_DIR, "vn_street_props_atlas_albedo.jpg")
    p_props_em = os.path.join(TEX_DIR, "vn_street_props_atlas_emissive.png")
    save_jpeg_clean(albedo_512, p_props_alb, quality=88)
    save_png_clean(emissive_256, p_props_em)
    print(f"[TEX] Built vn_street_props_atlas_albedo.jpg (512x512) & emissive.png (256x256)")

    # -----------------------------------------------------------------------
    # TEXTURE 3: vn_treeline_curtain_rgba.png (512x512 RGBA PNG, seamless X!)
    # Lush Vietnamese tropical rainforest canopy wall + coconut palm silhouettes
    # Blender UV v=0.0 -> Pillow y=1024 (ground), v=1.0 -> Pillow y=0 (sky)
    # -----------------------------------------------------------------------
    T = 1024
    rng = np.random.default_rng(2026)
    curtain = Image.new("RGBA", (T, T), (36, 72, 28, 0))
    dc = ImageDraw.Draw(curtain)

    def draw_poly_wrap(pts, fill):
        for off in (-T, 0, T):
            dc.polygon([(x + off, y) for (x, y) in pts], fill=fill)

    def draw_ellipse_wrap(cx, cy, rx, ry, fill):
        for off in (-T, 0, T):
            dc.ellipse([cx + off - rx, cy - ry, cx + off + rx, cy + ry], fill=fill)

    def draw_line_wrap(p0, p1, fill, width):
        for off in (-T, 0, T):
            dc.line([(p0[0] + off, p0[1]), (p1[0] + off, p1[1])], fill=fill, width=width)

    def draw_leaf_wrap(cx, cy, rx, ry, ang_deg, fill):
        ca = math.cos(math.radians(ang_deg))
        sa = math.sin(math.radians(ang_deg))
        pts = []
        for i in range(10):
            a = 2.0 * math.pi * i / 10.0
            lx = math.cos(a) * rx * (1.0 + 0.16 * math.cos(a))
            ly = math.sin(a) * ry * (1.0 - 0.14 * abs(math.cos(a)))
            pts.append((cx + lx * ca - ly * sa, cy + lx * sa + ly * ca))
        draw_poly_wrap(pts, fill)

    # Layer 1: Solid opaque dark tropical forest understory from ground (y=1024, v=0.0) up to y=360 (v=0.65)
    # Subtle sinusoidal undulating ridge at top of base wall so skyline is organically varied
    base_top_pts = []
    for xi in range(0, T + 1, 16):
        ang = 2.0 * math.pi * (xi / T)
        top_y = 335.0 + 44.0 * math.sin(ang * 2.0 + 0.5) + 28.0 * math.cos(ang * 3.0 - 0.8) + 16.0 * math.sin(ang * 5.0)
        base_top_pts.append((xi, top_y))
    wall_poly = [(0, T)] + base_top_pts + [(T, T)]
    dc.polygon(wall_poly, fill=(24, 52, 22, 255))

    # Subtle shaded forest trunks & understory bands near ground (y=580..1024)
    for _ in range(42):
        tx = rng.uniform(0, T)
        tw = rng.uniform(10, 26)
        ty_top = rng.uniform(480, 680)
        col_t = (int(rng.integers(32, 52)), int(rng.integers(36, 52)), int(rng.integers(24, 34)), 255)
        draw_poly_wrap([(tx - tw * 0.5, T), (tx + tw * 0.5, T), (tx + tw * 0.35, ty_top), (tx - tw * 0.35, ty_top)], col_t)

    # Layer 2: Back-row tall rainforest broadleaf crowns breaking silhouette (y=180..440, v=0.57..0.82)
    back_greens = [(32, 68, 28, 255), (38, 76, 30, 255), (28, 60, 24, 255), (44, 84, 34, 255)]
    for bi in range(18):
        cx = (bi / 18.0) * T + rng.uniform(-24, 24)
        cy = rng.uniform(245, 390)
        rad = rng.uniform(68, 118)
        col = back_greens[int(rng.integers(0, len(back_greens)))]
        draw_ellipse_wrap(cx, cy, rad * 1.15, rad * 0.92, col)
        # Leafy crown fringe cluster around each dome top for crisp organic silhouette!
        for _ in range(28):
            a = rng.uniform(-math.pi * 1.05, 0.05)
            rr = rng.uniform(rad * 0.55, rad * 1.08)
            lx = cx + math.cos(a) * rr * 1.12
            ly = max(125.0, cy + math.sin(a) * rr * 0.90)
            draw_leaf_wrap(lx, ly, rng.uniform(20, 34), rng.uniform(12, 22), rng.uniform(0, 180), col)

    # Layer 3: Iconic Taller Vietnamese Coconut Palm Fronds breaking top skyline (v=0.72..0.94 -> y=56..295!)
    # Strictly keeps y=0..38 transparent (alpha=0) so zero hard top-edge flat clipping!
    palm_specs = [
        (132.0, 204.0, 144.0, -8.0),
        (438.0, 178.0, 158.0, 10.0),
        (764.0, 196.0, 150.0, -6.0),
        (946.0, 224.0, 130.0, 12.0),
    ]
    for px, py_crown, frond_r, lean_x in palm_specs:
        # Curved slender coconut palm trunk descending seamlessly into canopy wall
        trunk_pts = [
            (px - 10 + lean_x * 1.8, 560),
            (px + 10 + lean_x * 1.8, 560),
            (px + 6, py_crown + 12),
            (px - 6, py_crown + 12),
        ]
        draw_poly_wrap(trunk_pts, (62, 54, 42, 255))
        # 10 lush arching pinnate coconut palm fronds fanning naturally around crown (zero top-edge cut!)
        n_fronds = 10
        for fi in range(n_fronds):
            ang = -math.pi + (2.0 * math.pi * fi / n_fronds) + rng.uniform(-0.10, 0.10)
            flen = frond_r * rng.uniform(0.84, 1.04)
            dx = math.cos(ang)
            dy = math.sin(ang) * 0.56 - 0.12
            ex = px + dx * flen
            ey = max(84.0, py_crown + dy * flen + abs(dx) * 48.0)
            mx = 0.5 * (px + ex)
            my = max(70.0, 0.5 * (py_crown + ey) - 30.0)
            f_col = (54, 104, 38, 255) if (fi % 2 == 0) else (68, 118, 44, 255)
            prev_p = (px, py_crown)
            n_seg = 12
            for si in range(1, n_seg + 1):
                t = si / n_seg
                bx = (1 - t) ** 2 * px + 2 * (1 - t) * t * mx + t ** 2 * ex
                by = max(62.0, (1 - t) ** 2 * py_crown + 2 * (1 - t) * t * my + t ** 2 * ey)
                draw_line_wrap(prev_p, (bx, by), (78, 124, 48, 255), max(3, int(7 * (1.0 - 0.5 * t))))
                prev_p = (bx, by)
                leaf_l = (24.0 + 26.0 * math.sin(t * math.pi)) * (1.0 - 0.22 * t)
                for side in (-1.0, 1.0):
                    lang = math.atan2(by - py_crown, bx - px) + side * 0.85
                    tip_x = bx + math.cos(lang) * leaf_l * 0.62
                    tip_y = max(56.0, by + abs(math.sin(lang)) * leaf_l * 0.90 + 6.0)
                    draw_poly_wrap(
                        [(bx - 3, by), (bx + 3, by), (tip_x, tip_y)],
                        f_col,
                    )

    # Layer 4: Mid & Foreground Sun-Warmed Lush Emerald/Olive Broadleaf Foliage Clusters (y=260..1020)
    mid_greens = [
        (42, 84, 32, 255), (52, 98, 38, 255), (64, 114, 44, 255),
        (36, 74, 28, 255), (74, 124, 48, 255), (48, 90, 34, 255),
    ]
    # Mid-height rich canopy puffs + fine botanical secondary leaves for high-frequency detail
    for _ in range(420):
        cx = rng.uniform(0, T)
        cy = rng.uniform(310, 995)
        height_t = max(0.0, min(1.0, (980.0 - cy) / 680.0))
        base = list(mid_greens[int(rng.integers(0, len(mid_greens)))])
        base[0] = int(max(18, min(124, base[0] * (0.68 + 0.52 * height_t))))
        base[1] = int(max(38, min(152, base[1] * (0.68 + 0.50 * height_t))))
        base[2] = int(max(14, min(72, base[2] * (0.70 + 0.40 * height_t))))
        draw_leaf_wrap(cx, cy, rng.uniform(22, 42), rng.uniform(14, 26), rng.uniform(0, 180), tuple(base))
    for _ in range(650):
        cx = rng.uniform(0, T)
        cy = rng.uniform(295, 1005)
        height_t = max(0.0, min(1.0, (990.0 - cy) / 700.0))
        base = list(mid_greens[int(rng.integers(0, len(mid_greens)))])
        base[0] = int(max(16, min(132, base[0] * (0.62 + 0.62 * height_t))))
        base[1] = int(max(34, min(162, base[1] * (0.64 + 0.58 * height_t))))
        base[2] = int(max(12, min(76, base[2] * (0.66 + 0.44 * height_t))))
        draw_leaf_wrap(cx, cy, rng.uniform(10, 20), rng.uniform(6, 13), rng.uniform(0, 180), tuple(base))

    # Ground-hugging dense dark fern/shrub border at v=0..0.18 (y=840..1024) ensuring 100% solid base
    for _ in range(220):
        cx = rng.uniform(0, T)
        cy = rng.uniform(860, 1020)
        col_g = (int(rng.integers(24, 46)), int(rng.integers(52, 82)), int(rng.integers(20, 34)), 255)
        draw_leaf_wrap(cx, cy, rng.uniform(24, 44), rng.uniform(16, 28), rng.uniform(0, 180), col_g)

    # Guarantee 100% opaque base strip (y=988..1024) & 100% clear sky top border (y=0..24)
    arr_c = np.asarray(curtain).copy()
    arr_c[988:, :, 3] = 255
    arr_c[:24, :, 3] = 0

    # Alpha-edge dilation BEFORE and AFTER 1024->512 downsample to eliminate dark mipmap fringes!
    arr_dil_hi = dilate_alpha_edges_wrap_x(arr_c, iterations=18)
    img_512 = resize_sq(Image.fromarray(arr_dil_hi, mode="RGBA"), 512)
    arr_512 = np.asarray(img_512).copy()
    # Keep top 10px strictly alpha=0 and bottom 16px strictly alpha=255 after Lanczos
    arr_512[:10, :, 3] = 0
    arr_512[-16:, :, 3] = 255
    arr_512 = dilate_alpha_edges_wrap_x(arr_512, iterations=14)

    p_curtain = os.path.join(TEX_DIR, "vn_treeline_curtain_rgba.png")
    save_png_clean(Image.fromarray(arr_512, mode="RGBA"), p_curtain)
    print(f"[TEX] Built vn_treeline_curtain_rgba.png (512x512 RGBA, seamless X, edge-dilated)")

    return [p_props_alb, p_props_em, p_curtain]


# ===========================================================================
# PART 2: BLENDER 5.3 GLB BUILDERS (10 Modular City Kit v2 Assets)
# ===========================================================================
def build_all_city_kit_glbs() -> list:
    """Build and export all 10 v0.2.0 Gold Living City GLBs via Blender 5.3."""
    import bmesh
    import bpy

    if SCRIPT_DIR not in sys.path:
        sys.path.insert(0, SCRIPT_DIR)
    import glb_common as gc

    # Ensure the 3 new textures exist before creating Blender materials
    req_new_tex = (
        "vn_street_props_atlas_albedo.jpg",
        "vn_street_props_atlas_emissive.png",
        "vn_treeline_curtain_rgba.png",
    )
    if any(not os.path.isfile(os.path.join(TEX_DIR, fn)) for fn in req_new_tex):
        print("[CITY KIT V2] Missing new textures; invoking system Python to generate them...")
        subprocess.check_call(["python", os.path.abspath(__file__), "--textures-only"])

    # --- Reused Building Atlas UV Rects (2048x2048 vn_buildings_atlas_*) ---
    UV_SIGN_PHO         = gc.uv_rect(  10,   12,  502,  148, 2048, 3)
    UV_SIGN_CAFE        = gc.uv_rect( 522,   12, 1014,  148, 2048, 3)
    UV_SIGN_GROCERY     = gc.uv_rect(1034,   12, 1526,  148, 2048, 3)
    UV_SIGN_COMTAM      = gc.uv_rect(1546,   12, 2038,  132, 2048, 3)
    UV_SIGN_GARA        = gc.uv_rect(1542,  364, 2042,  506, 2048, 3)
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
    UV_AWN_GREEN        = gc.uv_rect(1024, 1536, 1536, 1788, 2048, 4)
    UV_AWN_ZINC         = gc.uv_rect(1024, 1796, 1536, 2048, 2048, 4)
    UV_TRIM_INOX        = gc.uv_rect(1536, 1536, 2048, 1660, 2048, 4)
    UV_TRIM_IRON        = gc.uv_rect(1536, 1668, 2048, 1788, 2048, 4)
    UV_TRIM_CONC        = gc.uv_rect(1536, 1796, 2048, 1916, 2048, 4)
    UV_TRIM_GLOW        = gc.uv_rect(1536, 1924, 2048, 2044, 2048, 4)

    # --- Reused Concrete Arch & Landmarks Signs UV Rects (1024x1024) ---
    UV_CONC_FORM   = gc.uv_rect(  0,   0, 512, 512, 1024, 4)
    UV_GLASS_CW    = gc.uv_rect(512,   0,1024, 512, 1024, 4)
    UV_ASPH_DECK   = gc.uv_rect(  0, 512, 384,1024, 1024, 4)
    UV_ALUC_SILVER = gc.uv_rect(384, 512, 512,1024, 1024, 4)
    UV_STEEL_GALV  = gc.uv_rect(512, 512,1024, 768, 1024, 4)
    UV_LED_WARM    = gc.uv_rect(768, 768,1024, 896, 1024, 4)
    UV_NAVY_TRIM   = gc.uv_rect(  8,   8,  64,  64, 1024, 1)
    UV_SIGN_GATES  = gc.uv_rect(  0, 184,1024, 310, 1024, 3)

    # --- New Street Props Atlas UV Rects (1024 reference -> 512x512 albedo / 256x256 emissive) ---
    UV_BB_VNOIL       = gc.uv_rect(  4,   4, 508, 252, 1024, 3)
    UV_BB_DALAT       = gc.uv_rect(  4, 260, 508, 508, 1024, 3)
    UV_TL_HEAD        = gc.uv_rect(516,   6, 636, 336, 1024, 2)
    UV_TL_COUNT       = gc.uv_rect(644,   6, 768, 152, 1024, 2)
    UV_TL_DARK        = gc.uv_rect(646, 162, 766, 246, 1024, 2)
    UV_TL_STEEL       = gc.uv_rect(646, 256, 766, 334, 1024, 2)
    UV_SHELTER_BOARD  = gc.uv_rect(776,   6,1018, 336, 1024, 2)
    UV_SHELTER_FASCIA = gc.uv_rect(516, 344, 836, 422, 1024, 2)
    UV_SHELTER_GLASS  = gc.uv_rect(842, 344,1018, 422, 1024, 2)
    UV_METRO_SIGN     = gc.uv_rect(516, 428, 904, 506, 1024, 2)
    UV_RUBBER_DARK    = gc.uv_rect(912, 430,1016, 504, 1024, 2)
    UV_COACH_SIDE     = gc.uv_rect(  4, 516, 508, 686, 1024, 2)
    UV_COACH_FRONT    = gc.uv_rect(  4, 692, 174, 862, 1024, 2)
    UV_COACH_WINDSH   = gc.uv_rect(  4, 692, 174, 798, 1024, 2)
    UV_COACH_BUMPER   = gc.uv_rect(  4, 798, 174, 862, 1024, 2)
    UV_COACH_REAR     = gc.uv_rect(180, 692, 350, 862, 1024, 2)
    UV_COACH_ROOF     = gc.uv_rect(356, 692, 508, 774, 1024, 2)
    UV_WHEEL_TREAD    = gc.uv_rect(358, 782, 418, 860, 1024, 2)
    UV_WHEEL_RIM      = gc.uv_rect(426, 782, 506, 860, 1024, 2)
    UV_SEDAN_SIDE     = gc.uv_rect(  4, 868, 212, 962, 1024, 2)
    UV_SEDAN_LOWER    = gc.uv_rect(  4, 912, 212, 962, 1024, 2)
    UV_SEDAN_GLASS    = gc.uv_rect( 48, 874, 184, 908, 1024, 2)
    UV_SEDAN_FRONT    = gc.uv_rect(  4, 966, 104,1020, 1024, 2)
    UV_SEDAN_REAR     = gc.uv_rect(108, 966, 212,1020, 1024, 2)
    UV_SEDAN_TOP      = gc.uv_rect(218, 868, 304, 962, 1024, 2)
    UV_MOTO_RED       = gc.uv_rect(310, 868, 408, 962, 1024, 2)
    UV_MOTO_BLUE      = gc.uv_rect(412, 868, 508, 962, 1024, 2)
    UV_MOTO_FRONT     = gc.uv_rect(218, 966, 360,1020, 1024, 2)
    UV_MOTO_SEAT      = gc.uv_rect(366, 966, 508,1020, 1024, 2)

    # --- Material Factories ---
    def make_buildings_mat():
        return gc.make_pbr_mat(
            name="mat_vn_buildings_atlas",
            albedo_file="vn_buildings_atlas_albedo.jpg",
            normal_file="vn_buildings_atlas_normal.png",
            orm_file="vn_buildings_atlas_orm.png",
            emissive_file="vn_buildings_atlas_emissive.png",
            emission_strength=0.62,
            normal_strength=0.90,
        )

    def make_arch_mat(emission_strength: float = 1.05):
        return gc.make_pbr_mat(
            name="mat_vn_concrete_arch",
            albedo_file="vn_concrete_arch_albedo.jpg",
            normal_file="vn_concrete_arch_normal.png",
            orm_file="vn_concrete_arch_orm.png",
            emissive_file="vn_concrete_arch_emissive.png",
            emission_strength=emission_strength,
            normal_strength=0.85,
        )

    def make_signs_mat(emission_strength: float = 1.65):
        return gc.make_pbr_mat(
            name="mat_vn_landmarks_signs",
            albedo_file="vn_landmarks_signs_albedo.jpg",
            emissive_file="vn_landmarks_signs_emissive.png",
            metallic=0.12,
            roughness=0.34,
            emission_strength=emission_strength,
        )

    def make_street_props_mat(emission_strength: float = 1.85, metallic: float = 0.14, roughness: float = 0.42):
        return gc.make_pbr_mat(
            name="mat_vn_street_props_atlas",
            albedo_file="vn_street_props_atlas_albedo.jpg",
            emissive_file="vn_street_props_atlas_emissive.png",
            metallic=metallic,
            roughness=roughness,
            emission_strength=emission_strength,
        )

    def make_lamp_emissive_mat(name: str = "mat_lamp_emissive", strength: float = 2.4):
        """Untextured warm LED emissive material compatible with RoadMaterialsFactory.bind_lamp_emissive_to_prop_mesh."""
        return gc.make_pbr_mat(
            name=name,
            albedo_file=None,
            base_color=(1.0, 0.95, 0.84, 1.0),
            metallic=0.0,
            roughness=0.22,
            emission_color=(1.0, 0.92, 0.74, 1.0),
            emission_strength=strength,
        )

    # --- Low-Poly Building Row Helper Primitives ---
    def add_row_awning(bm, cx: float, y_back: float, y_front: float, z_back: float, z_front: float, width: float, uv_top):
        hw = width * 0.5
        gc.bm_add_quad_g(bm, (cx - hw, y_front, z_front), (cx + hw, y_front, z_front),
                         (cx + hw, y_back, z_back), (cx - hw, y_back, z_back), uv_top, 0)
        gc.bm_add_quad_g(bm, (cx - hw, y_front - 0.22, z_front), (cx + hw, y_front - 0.22, z_front),
                         (cx + hw, y_front, z_front), (cx - hw, y_front, z_front), uv_top, 0)
        gc.bm_add_quad_g(bm, (cx - hw, y_back - 0.08, z_back), (cx + hw, y_back - 0.08, z_back),
                         (cx + hw, y_front - 0.08, z_front), (cx - hw, y_front - 0.08, z_front), UV_TRIM_CONC, 0)

    def add_compact_balcony(bm, cx: float, y_slab: float, z_wall: float, width: float, proj: float = 0.78, glass_style: bool = False):
        """Crisp low-poly balcony slab + iron/glass balustrade (keeps 4-5 unit rows strictly <= 1,350 tris!)."""
        zc = z_wall + proj * 0.5
        rail_h = 0.88
        z_out = z_wall + proj - 0.04
        gc.bm_add_box_uv_g(bm, (cx, y_slab + 0.08, zc), (width, 0.16, proj), 0, UV_TRIM_CONC)
        uv_top_bar = UV_TRIM_INOX if glass_style else UV_TRIM_IRON
        gc.bm_add_box_uv_g(bm, (cx, y_slab + 0.16 + rail_h, z_out), (width, 0.06, 0.06), 0, uv_top_bar)
        if glass_style:
            gc.bm_add_box_uv_g(bm, (cx, y_slab + 0.16 + rail_h * 0.48, z_out), (width - 0.10, rail_h - 0.12, 0.04), 0, UV_TRIM_IRON)
        else:
            gc.bm_add_box_uv_g(bm, (cx, y_slab + 0.24, z_out), (width, 0.045, 0.045), 0, UV_TRIM_IRON)
            hw = width * 0.5
            for px in (cx - hw + 0.05, cx - hw * 0.35, cx + hw * 0.35, cx + hw - 0.05):
                gc.bm_add_box_uv_g(bm, (px, y_slab + 0.16 + rail_h * 0.5, z_out), (0.045, rail_h, 0.045), 0, UV_TRIM_IRON)

    def add_row_pitched_roof(bm, cx: float, y_eave: float, y_ridge: float, cz: float, width: float, depth: float, uv_roof, uv_gable):
        hw = width * 0.5
        hd = depth * 0.5 + 0.32
        z_f, z_b = cz + hd, cz - hd
        gc.bm_add_quad_g(bm, (cx - hw, y_eave, z_f), (cx + hw, y_eave, z_f),
                         (cx + hw, y_ridge, cz), (cx - hw, y_ridge, cz), uv_roof, 0)
        gc.bm_add_quad_g(bm, (cx + hw, y_eave, z_b), (cx - hw, y_eave, z_b),
                         (cx - hw, y_ridge, cz), (cx + hw, y_ridge, cz), uv_roof, 0)
        gc.bm_add_quad_g(bm, (cx - hw, y_eave - 0.10, z_f), (cx + hw, y_eave - 0.10, z_f),
                         (cx + hw, y_eave, z_f), (cx - hw, y_eave, z_f), UV_TRIM_CONC, 0)
        gc.bm_add_quad_g(bm, (cx + hw, y_eave - 0.10, z_b), (cx - hw, y_eave - 0.10, z_b),
                         (cx - hw, y_eave, z_b), (cx + hw, y_eave, z_b), UV_TRIM_CONC, 0)
        uv_layer = bm.loops.layers.uv.verify()
        u0, v0, u1, v1 = uv_gable
        whd = depth * 0.5
        for side_x, pts in (
            (cx + hw, [(cx + hw, y_eave, cz + whd), (cx + hw, y_eave, cz - whd), (cx + hw, y_ridge - 0.03, cz)]),
            (cx - hw, [(cx - hw, y_eave, cz - whd), (cx - hw, y_eave, cz + whd), (cx - hw, y_ridge - 0.03, cz)]),
        ):
            f = bm.faces.new([bm.verts.new(gc.g2b(*p)) for p in pts])
            f.material_index = 0
            for lp, uv in zip(f.loops, ((u0, v0), (u1, v0), (0.5 * (u0 + u1), v1))):
                lp[uv_layer].uv = uv

    def add_inox_tank_compact(bm, cx: float, y_base: float, cz: float):
        gc.bm_add_box_uv_g(bm, (cx, y_base + 0.28, cz), (0.76, 0.56, 1.05), 0, UV_TRIM_IRON, skip_bottom=True)
        gc.bm_add_cyl_uv_g(bm, (cx, y_base + 0.94, cz), 0.44, 0.44, 1.36, axis_g="Z", segs=8, mat_idx=0, uv_box=UV_TRIM_INOX)

    # -----------------------------------------------------------------------
    # 1. kit_vn_shophouse_row_a.glb — 4 Contiguous Wall-to-Wall Nha Ong Shophouses
    #    26.0m W (X: -13..+13) x 11.5m H x 10.5m D (Z: -5.25..+5.25), <= 1,350 tris
    # -----------------------------------------------------------------------
    def build_shophouse_row_a():
        gc.clear_scene_safely()
        mat = make_buildings_mat()
        bm = bmesh.new()

        # 4 contiguous wall-to-wall units summing strictly to X: -13.0 .. +13.0 (26.0m W)
        # Main rear wall Z = -5.25, main front facade Z = +3.95 (depth 9.20m); awnings reach Z = +5.25 (10.50m total D!)
        Z_BACK = -5.25
        Z_FRONT = 3.95
        D_BODY = Z_FRONT - Z_BACK
        CZ_BODY = 0.5 * (Z_BACK + Z_FRONT)

        units = [
            # (x0, x1, floors, floor_h, uv_shop, uv_sign, uv_fac, uv_awn, roof_style, uv_roof, has_tank)
            (-13.0, -6.6, 2, 3.05, UV_SHOP_GROCERY_LOW, UV_SIGN_GROCERY, UV_FAC_MINT,  UV_AWN_ZINC,  "pitched", UV_ROOF_RED,  False),
            ( -6.6,  0.0, 3, 2.95, UV_SHOP_PHO_LOW,     UV_SIGN_PHO,     UV_FAC_CREAM, UV_AWN_GREEN, "pitched", UV_ROOF_BLUE, True),
            (  0.0,  6.4, 4, 2.60, UV_SHOP_CAFE_LOW,    UV_SIGN_CAFE,    UV_FAC_TILED, UV_AWN_ZINC,  "modern",  UV_ROOF_BLUE, False),
            (  6.4, 13.0, 3, 2.90, UV_SHOP_COMTAM_LOW,  UV_SIGN_COMTAM,  UV_FAC_OCHRE, UV_AWN_GREEN, "pitched", UV_ROOF_RED,  True),
        ]

        for x0, x1, floors, fh, uv_shop, uv_sign, uv_fac, uv_awn, roof_style, uv_roof, has_tank in units:
            w = x1 - x0
            cx = 0.5 * (x0 + x1)
            gh = 3.15
            # Ground floor shopfront
            gc.bm_add_box_uv_g(
                bm, (cx, gh * 0.5, CZ_BODY), (w, gh, D_BODY), 0,
                uv_front=uv_shop, uv_back=UV_WALL_STUCCO,
                uv_left=UV_WALL_CEMENT, uv_right=UV_WALL_CEMENT, skip_bottom=True, skip_top=True,
            )
            # Bold Vietnamese commercial signboard (Y = 2.52..3.22, flush below 2F balcony)
            gc.bm_add_box_uv_g(
                bm, (cx, 2.86, Z_FRONT + 0.14), (w - 0.08, 0.72, 0.24), 0,
                uv_front=uv_sign, uv_back=UV_TRIM_IRON, uv_left=UV_TRIM_IRON,
                uv_right=UV_TRIM_IRON, uv_top=UV_TRIM_IRON, uv_bottom=UV_TRIM_GLOW,
            )
            # Projecting colorful shopfront awning reaching Z = +5.25
            add_row_awning(bm, cx, 2.50, 2.12, Z_FRONT, 5.25, w - 0.16, uv_awn)

            # Upper floors
            y_cur = gh
            for fi in range(floors - 1):
                gc.bm_add_box_uv_g(
                    bm, (cx, y_cur + fh * 0.5, CZ_BODY), (w, fh, D_BODY), 0,
                    uv_front=uv_fac, uv_back=UV_WALL_STUCCO,
                    uv_left=UV_WALL_CEMENT, uv_right=UV_WALL_CEMENT,
                    uv_top=UV_TRIM_CONC, skip_bottom=True,
                )
                if roof_style == "modern":
                    add_compact_balcony(bm, cx, y_cur + 0.02, Z_FRONT, w - 0.36, proj=0.72, glass_style=True)
                elif fi == 0 or floors >= 3:
                    add_compact_balcony(bm, cx, y_cur + 0.02, Z_FRONT, w - 0.34, proj=0.80, glass_style=False)
                # Subtle AC outdoor unit on alternating floor
                if fi == 0:
                    gc.bm_add_box_uv_g(bm, (cx + w * 0.34, y_cur + 1.32, Z_FRONT + 0.16), (0.66, 0.46, 0.26), 0, UV_TRIM_CONC)
                y_cur += fh

            # Roof crown (strictly capped <= 11.50m)
            if roof_style == "modern":
                # Modern terrace parapet up to Y = 11.50m exact (3.15 + 3*2.60 = 10.95 -> parapet 0.55m = 11.50m!)
                gc.bm_add_box_uv_g(bm, (cx, y_cur + 0.275, Z_FRONT - 0.10), (w, 0.55, 0.24), 0, UV_TRIM_CONC)
                gc.bm_add_box_uv_g(bm, (cx, y_cur + 0.275, Z_BACK + 0.10), (w, 0.55, 0.24), 0, UV_TRIM_CONC)
                for pz in (Z_FRONT - 0.65, Z_FRONT - 1.35):
                    gc.bm_add_box_uv_g(bm, (cx, y_cur + 0.48, pz), (w - 0.20, 0.10, 0.14), 0, UV_TRIM_IRON)
            else:
                ridge_y = min(11.35, y_cur + 1.25)
                add_row_pitched_roof(bm, cx, y_cur, ridge_y, CZ_BODY, w, D_BODY, uv_roof, UV_WALL_CEMENT)
                if has_tank:
                    add_inox_tank_compact(bm, cx - 0.80, y_cur + 0.02, Z_BACK + 1.85)

        out_path = os.path.join(BUILDINGS_DIR, "kit_vn_shophouse_row_a.glb")
        return gc.export_world_glb(
            "Kit_VN_Shophouse_Row_A", bm, [mat], out_path,
            smooth=False, recalc_normals=False,
            orm_mat_map={"mat_vn_buildings_atlas": "vn_buildings_atlas_orm.png"},
        )

    # -----------------------------------------------------------------------
    # 2. kit_vn_shophouse_row_b.glb — 5 Contiguous Wall-to-Wall Shophouses + Compound Wall
    #    28.0m W (X: -14..+14) x 13.5m H x 10.5m D (Z: -5.25..+5.25), <= 1,350 tris
    # -----------------------------------------------------------------------
    def build_shophouse_row_b():
        gc.clear_scene_safely()
        mat = make_buildings_mat()
        bm = bmesh.new()

        Z_BACK = -5.25
        Z_FRONT = 3.95
        D_BODY = Z_FRONT - Z_BACK
        CZ_BODY = 0.5 * (Z_BACK + Z_FRONT)

        # 5 contiguous wall-to-wall shophouses spanning X: -14.0..+12.2 + 1.8m side compound wall (+12.2..+14.0)
        # Heights staggered: 3, 2, 4 (13.5m), 3, 2.5 floors!
        units = [
            (-14.0, -8.8, 3, 3.00, UV_SHOP_PHO_LOW,     UV_SIGN_PHO,     UV_FAC_OCHRE, UV_AWN_GREEN, "pitched",  UV_ROOF_BLUE, False),
            ( -8.8, -3.6, 2, 3.10, UV_SHOP_GROCERY_LOW, UV_SIGN_GROCERY, UV_FAC_MINT,  UV_AWN_ZINC,  "pitched",  UV_ROOF_RED,  True),
            ( -3.6,  2.0, 4, 3.00, UV_SHOP_CAFE_LOW,    UV_SIGN_CAFE,    UV_FAC_TILED, UV_AWN_ZINC,  "modern4",  UV_ROOF_BLUE, True),
            (  2.0,  7.2, 3, 3.05, UV_SHOP_COMTAM_LOW,  UV_SIGN_COMTAM,  UV_FAC_CREAM, UV_AWN_GREEN, "pitched",  UV_ROOF_BLUE, False),
            (  7.2, 12.2, 2, 2.95, UV_SHOP_GROCERY_LOW, UV_SIGN_GARA,    UV_FAC_OCHRE, UV_AWN_ZINC,  "terrace25",UV_ROOF_RED,  False),
        ]

        for x0, x1, floors, fh, uv_shop, uv_sign, uv_fac, uv_awn, roof_style, uv_roof, has_tank in units:
            w = x1 - x0
            cx = 0.5 * (x0 + x1)
            gh = 3.20
            gc.bm_add_box_uv_g(
                bm, (cx, gh * 0.5, CZ_BODY), (w, gh, D_BODY), 0,
                uv_front=uv_shop, uv_back=UV_WALL_STUCCO,
                uv_left=UV_WALL_CEMENT, uv_right=UV_WALL_CEMENT, skip_bottom=True, skip_top=True,
            )
            gc.bm_add_box_uv_g(
                bm, (cx, 2.90, Z_FRONT + 0.14), (w - 0.08, 0.74, 0.24), 0,
                uv_front=uv_sign, uv_back=UV_TRIM_IRON, uv_left=UV_TRIM_IRON,
                uv_right=UV_TRIM_IRON, uv_top=UV_TRIM_IRON, uv_bottom=UV_TRIM_GLOW,
            )
            add_row_awning(bm, cx, 2.54, 2.16, Z_FRONT, 5.25, w - 0.14, uv_awn)

            y_cur = gh
            for fi in range(floors - 1):
                gc.bm_add_box_uv_g(
                    bm, (cx, y_cur + fh * 0.5, CZ_BODY), (w, fh, D_BODY), 0,
                    uv_front=uv_fac, uv_back=UV_WALL_STUCCO,
                    uv_left=UV_WALL_CEMENT, uv_right=UV_WALL_CEMENT,
                    uv_top=UV_TRIM_CONC, skip_bottom=True,
                )
                is_glass = (roof_style == "modern4")
                add_compact_balcony(bm, cx, y_cur + 0.02, Z_FRONT, w - 0.34, proj=0.72, glass_style=is_glass)
                if fi == 0:
                    gc.bm_add_box_uv_g(bm, (cx - w * 0.32, y_cur + 1.38, Z_FRONT + 0.16), (0.64, 0.44, 0.26), 0, UV_TRIM_CONC)
                y_cur += fh

            if roof_style == "modern4":
                # 3.20 + 3*3.00 = 12.20m -> parapet + rooftop stair penthouse reaching exact Y = 13.50m
                gc.bm_add_box_uv_g(bm, (cx, y_cur + 0.32, Z_FRONT - 0.12), (w, 0.64, 0.24), 0, UV_TRIM_CONC)
                gc.bm_add_box_uv_g(bm, (cx, y_cur + 0.65, -2.10), (2.80, 1.30, 3.60), 0, UV_WALL_STUCCO, uv_top=UV_ROOF_BLUE)
                if has_tank:
                    add_inox_tank_compact(bm, cx + 1.45, y_cur + 0.02, -3.55)
            elif roof_style == "terrace25":
                # 2.5-floor Vietnamese san thuong: rear half-story room (Y = 6.15..8.55) + front roof terrace + red awning!
                gc.bm_add_box_uv_g(bm, (cx, y_cur + 1.20, -2.45), (w, 2.40, 5.60), 0,
                                   uv_front=UV_FAC_OCHRE, uv_back=UV_WALL_STUCCO,
                                   uv_left=UV_WALL_CEMENT, uv_right=UV_WALL_CEMENT, uv_top=UV_ROOF_RED)
                gc.bm_add_box_uv_g(bm, (cx, y_cur + 0.46, Z_FRONT - 0.10), (w, 0.92, 0.20), 0, UV_TRIM_CONC)
                add_row_awning(bm, cx, y_cur + 2.38, y_cur + 1.98, 0.35, Z_FRONT + 0.10, w - 0.10, UV_ROOF_RED)
            else:
                add_row_pitched_roof(bm, cx, y_cur, y_cur + 1.25, CZ_BODY, w, D_BODY, uv_roof, UV_WALL_CEMENT)
                if has_tank:
                    add_inox_tank_compact(bm, cx + 0.90, y_cur + 0.02, Z_BACK + 1.90)

        # Side Concrete Compound Wall & Iron Side Gate (X: +12.2 .. +14.0, Y: 0.0..2.60m, strictly inside X <= +14.0!)
        gc.bm_add_box_uv_g(bm, (13.10, 1.30, Z_FRONT - 0.20), (1.80, 2.60, 0.28), 0, UV_WALL_CEMENT, skip_bottom=True)
        gc.bm_add_box_uv_g(bm, (13.10, 1.18, Z_FRONT - 0.05), (1.28, 2.26, 0.08), 0, UV_TRIM_IRON, skip_bottom=True)
        gc.bm_add_box_uv_g(bm, (13.84, 1.25, CZ_BODY), (0.28, 2.50, D_BODY), 0, UV_WALL_CEMENT, skip_bottom=True)
        gc.bm_add_box_uv_g(bm, (13.82, 2.55, CZ_BODY), (0.36, 0.12, D_BODY + 0.04), 0, UV_TRIM_CONC)
        # Keep total row B height strictly <= 13.50m (clamp tank top if needed)
        for v in bm.verts:
            if v.co.z > 13.50:
                v.co.z = 13.50

        out_path = os.path.join(BUILDINGS_DIR, "kit_vn_shophouse_row_b.glb")
        return gc.export_world_glb(
            "Kit_VN_Shophouse_Row_B", bm, [mat], out_path,
            smooth=False, recalc_normals=False,
            orm_mat_map={"mat_vn_buildings_atlas": "vn_buildings_atlas_orm.png"},
        )

    # -----------------------------------------------------------------------
    # 3. hero_metro_suoi_tien.glb — Authentic Ga Ben xe Suoi Tien (Metro Line 1)
    #    88.0m L (Z: -44..+44) x 19.0m W (X: -9.5..+9.5) x 16.2m H, <= 4,200 tris
    # -----------------------------------------------------------------------
    def build_metro_suoi_tien():
        gc.clear_scene_safely()
        m_arch = make_arch_mat(emission_strength=1.25)   # mat_idx = 0 (vn_concrete_arch_*)
        m_sign = make_signs_mat(emission_strength=1.65)  # mat_idx = 1 (vn_landmarks_signs_*)
        m_prop = make_street_props_mat(emission_strength=1.95, metallic=0.10, roughness=0.32)  # mat_idx = 2 (GA SUOI TIEN sign)
        m_led  = make_lamp_emissive_mat("mat_metro_ceiling_led", strength=2.4)  # mat_idx = 3 (+0 B VRAM)
        bm = bmesh.new()

        HALF_L = 44.0  # 88.0m total length along Z

        # 1. 5 Flared Monumental Concrete T-Piers (Y = 0.0 .. 7.50m) along Z = -34, -17, 0, +17, +34
        for pz in (-34.0, -17.0, 0.0, 17.0, 34.0):
            # Grounded concrete plinth base flush at Y = 0.0..0.75m
            gc.bm_add_box_uv_g(bm, (0.0, 0.375, pz), (3.80, 0.75, 2.80), 0, UV_CONC_FORM, skip_bottom=True)
            # Sculpted central pier column (Y = 0.75..5.60m)
            gc.bm_add_box_uv_g(bm, (0.0, 3.175, pz), (2.50, 4.85, 2.00), 0, UV_CONC_FORM)
            # Lower flared haunch of T-crosshead (Y = 5.60..6.55m, widening to 9.2m)
            gc.bm_add_box_uv_g(bm, (0.0, 6.075, pz), (9.20, 0.95, 2.20), 0, UV_CONC_FORM)
            # Upper wide cantilevered T-hammerhead cap (Y = 6.55..7.50m, X: -7.2..+7.2 = 14.4m wide!)
            gc.bm_add_box_uv_g(bm, (0.0, 7.025, pz), (14.40, 0.95, 2.50), 0, UV_CONC_FORM)

        # Elevated Central Ticketing Concourse Suspended Mezzanine (Z: -14..+14, Y = 4.30..7.50m, clear 4.3m underneath!)
        gc.bm_add_box_uv_g(
            bm, (0.0, 5.90, 0.0), (13.60, 3.20, 26.0), 0,
            uv_front=UV_GLASS_CW, uv_back=UV_GLASS_CW,
            uv_left=UV_GLASS_CW, uv_right=UV_GLASS_CW,
            uv_top=UV_CONC_FORM, uv_bottom=UV_CONC_FORM,
        )
        # Silver aluminum trim bands on mezzanine
        gc.bm_add_box_uv_g(bm, (0.0, 4.42, 0.0), (14.00, 0.28, 26.4), 0, UV_ALUC_SILVER)

        # 2. Elevated Twin Box-Girder Viaduct & Main Platform Deck (Z: -44..+44, Y = 6.65..8.15m)
        for gx in (-4.80, 4.80):
            gc.bm_add_box_uv_g(bm, (gx, 7.05, 0.0), (3.20, 0.85, 88.0), 0, UV_CONC_FORM)
        # Main station platform deck slab (Y = 7.50..8.15m, X: -8.60..+8.60 = 17.2m wide)
        gc.bm_add_box_uv_g(
            bm, (0.0, 7.825, 0.0), (17.20, 0.65, 88.0), 0,
            uv_front=UV_ALUC_SILVER, uv_back=UV_ALUC_SILVER,
            uv_left=UV_ALUC_SILVER, uv_right=UV_ALUC_SILVER,
            uv_top=UV_ASPH_DECK, uv_bottom=UV_CONC_FORM,
        )
        # Raised Metro center island platform inside station (X: -3.2..+3.2, Y = 8.15..9.15m)
        gc.bm_add_box_uv_g(bm, (0.0, 8.65, 0.0), (6.40, 1.00, 82.0), 0, UV_CONC_FORM, skip_bottom=True)

        # 3. Glazed Concourse Side Curtain Walls & Side Acoustic Parapets (|X| = 8.45..8.75, Y = 8.15..12.60m)
        for side in (-1.0, 1.0):
            # Lower brushed-aluminum composite acoustic skirt (Y = 8.15..9.55m)
            gc.bm_add_box_uv_g(bm, (side * 8.58, 8.85, 0.0), (0.34, 1.40, 86.0), 0, UV_ALUC_SILVER)
            # Metro Blue horizontal accent stripe (Y = 9.55..9.95m)
            gc.bm_add_box_uv_g(bm, (side * 8.66, 9.75, 0.0), (0.22, 0.40, 86.0), 1, UV_NAVY_TRIM)
            # Continuous Tinted Blue-Teal Glazed Concourse Side Windows (Y = 9.95..12.50m, 4 tiled panels per side)
            for si in range(4):
                z0 = -42.0 + 21.0 * si
                z1 = z0 + 21.0
                zm = 0.5 * (z0 + z1)
                gc.bm_add_box_uv_g(
                    bm, (side * 8.52, 11.22, zm), (0.20, 2.55, 20.80), 0,
                    uv_left=UV_GLASS_CW, uv_right=UV_GLASS_CW,
                    uv_front=UV_ALUC_SILVER, uv_back=UV_ALUC_SILVER,
                    uv_top=UV_ALUC_SILVER, uv_bottom=UV_ALUC_SILVER,
                )

        # 4. 9 Sculpted Structural Steel Arch Portal Ribs along Z = -40..+40 (every 10m)
        for rz in range(-40, 41, 10):
            for side in (-1.0, 1.0):
                # Inclined architectural steel exterior column rising from deck edge to curved roof eave
                gc.bm_add_beam_g(bm, (side * 8.65, 7.80, rz), (side * 9.15, 12.65, rz), 0.34, 0, UV_STEEL_GALV)
                # Bracing strut from pier/deck to upper roof arch
                gc.bm_add_beam_g(bm, (side * 7.80, 8.10, rz), (side * 6.20, 14.40, rz), 0.24, 0, UV_STEEL_GALV)

        # 5. Sweeping Curved Aerodynamic White/Silver Steel Roof (88.0m L x 19.0m W, Y = 12.50..16.20m!)
        # Iconic vaulted gull-wing profile across X: -9.50 .. +9.50 (10 segments across X x 4 longitudinal bays)
        n_rx = 10
        n_rz = 4
        x_prof = [-9.50 + 19.0 * (i / n_rx) for i in range(n_rx + 1)]
        # Smooth aerodynamic arch: eaves at Y=12.55m (|X|=9.5), soaring smoothly to Y=16.20m at crown X=0!
        y_top_prof = [12.55 + 3.65 * (math.cos(0.5 * math.pi * (x / 9.50)) ** 0.82) for x in x_prof]
        y_bot_prof = [yt - (0.38 + 0.28 * math.cos(0.5 * math.pi * (x / 9.50))) for x, yt in zip(x_prof, y_top_prof)]

        for iz in range(n_rz):
            z0 = -HALF_L + (2.0 * HALF_L) * (iz / n_rz)
            z1 = -HALF_L + (2.0 * HALF_L) * ((iz + 1) / n_rz)
            # Subtle graceful downward taper at the extreme station noses (|Z|=44)
            t0 = -0.35 if abs(z0) > 43.0 else 0.0
            t1 = -0.35 if abs(z1) > 43.0 else 0.0
            for ix in range(n_rx):
                xa, xb = x_prof[ix], x_prof[ix + 1]
                # Upper aerodynamic silver roof skin (facing +Y)
                uv_r = UV_GLASS_CW if (4 <= ix <= 5) else UV_ALUC_SILVER  # Central skylight clerestory spine!
                gc.bm_add_quad_g(
                    bm, (xa, y_top_prof[ix] + t1, z1), (xb, y_top_prof[ix + 1] + t1, z1),
                    (xb, y_top_prof[ix + 1] + t0, z0), (xa, y_top_prof[ix] + t0, z0),
                    uv_r, 0,
                )
                # Underside vaulted soffit ceiling (facing -Y)
                gc.bm_add_quad_g(
                    bm, (xb, y_bot_prof[ix + 1] + t1, z1), (xa, y_bot_prof[ix] + t1, z1),
                    (xa, y_bot_prof[ix] + t0, z0), (xb, y_bot_prof[ix + 1] + t0, z0),
                    UV_ALUC_SILVER, 0,
                )
            # Side outer eaves closing lips at X = -9.5 and X = +9.5
            gc.bm_add_quad_g(
                bm, (x_prof[-1], y_bot_prof[-1] + t1, z1), (x_prof[-1], y_bot_prof[-1] + t0, z0),
                (x_prof[-1], y_top_prof[-1] + t0, z0), (x_prof[-1], y_top_prof[-1] + t1, z1),
                UV_ALUC_SILVER, 0,
            )
            gc.bm_add_quad_g(
                bm, (x_prof[0], y_bot_prof[0] + t0, z0), (x_prof[0], y_bot_prof[0] + t1, z1),
                (x_prof[0], y_top_prof[0] + t1, z1), (x_prof[0], y_top_prof[0] + t0, z0),
                UV_ALUC_SILVER, 0,
            )

        # Close aerodynamic front (+Z=44) and back (-Z=-44) roof arch end-caps!
        for z_end, flip in ((HALF_L, False), (-HALF_L, True)):
            t_end = -0.35
            for ix in range(n_rx):
                xa, xb = x_prof[ix], x_prof[ix + 1]
                pts = [
                    (xa, y_bot_prof[ix] + t_end, z_end),
                    (xb, y_bot_prof[ix + 1] + t_end, z_end),
                    (xb, y_top_prof[ix + 1] + t_end, z_end),
                    (xa, y_top_prof[ix] + t_end, z_end),
                ]
                if flip:
                    pts = [pts[1], pts[0], pts[3], pts[2]]
                gc.bm_add_quad_g(bm, pts[0], pts[1], pts[2], pts[3], UV_ALUC_SILVER, 0)

        # 6. Blue-White "GA BEN XE SUOI TIEN - TUYEN METRO 1" Illuminated Signage Boards
        #    Mounted proudly OUTSIDE the exterior steel portal ribs (|X| = 9.32m -> 0 rib overlap!)
        for side in (-1.0, 1.0):
            for sz_off in (-18.0, 18.0):
                gc.bm_add_box_uv_g(
                    bm, (side * 9.32, 11.75, sz_off), (0.34, 1.65, 16.50), 2,
                    uv_left=UV_METRO_SIGN, uv_right=UV_METRO_SIGN,
                    uv_front=UV_TL_STEEL, uv_back=UV_TL_STEEL,
                    uv_top=UV_TL_STEEL, uv_bottom=UV_TL_STEEL,
                )
        for end_z in (-HALF_L + 0.25, HALF_L - 0.25):
            gc.bm_add_box_uv_g(
                bm, (0.0, 11.70, end_z), (14.40, 1.55, 0.36), 2,
                uv_front=UV_METRO_SIGN, uv_back=UV_METRO_SIGN,
                uv_left=UV_TL_STEEL, uv_right=UV_TL_STEEL,
                uv_top=UV_TL_STEEL, uv_bottom=UV_TL_STEEL,
            )
            # Subtle route-gate blue info band above platform portal using vn_landmarks_signs_*
            gc.bm_add_box_uv_g(
                bm, (0.0, 10.45, end_z), (11.20, 0.72, 0.28), 1,
                uv_front=UV_SIGN_GATES, uv_back=UV_SIGN_GATES,
                uv_left=UV_NAVY_TRIM, uv_right=UV_NAVY_TRIM,
                uv_top=UV_NAVY_TRIM, uv_bottom=UV_NAVY_TRIM,
            )

        # 7. Warm Emissive Ceiling Light Strips running full station length for dramatic night silhouette!
        for lx in (-4.40, 0.0, 4.40):
            ly = 12.45 + 3.15 * (math.cos(0.5 * math.pi * (lx / 9.50)) ** 0.82)
            gc.bm_add_box_uv_g(bm, (lx, ly, 0.0), (0.52, 0.10, 80.0), 3, (0.0, 0.0, 1.0, 1.0))
        # Concourse exterior under-deck warm soffit accent strips (Y = 7.45m)
        for lx in (-6.60, 6.60):
            gc.bm_add_box_uv_g(bm, (lx, 7.42, 0.0), (0.34, 0.08, 76.0), 3, (0.0, 0.0, 1.0, 1.0))

        out_path = os.path.join(LANDMARKS_DIR, "hero_metro_suoi_tien.glb")
        return gc.export_world_glb(
            "Hero_Metro_SuoiTien", bm, [m_arch, m_sign, m_prop, m_led], out_path,
            smooth=False, recalc_normals=False,
            orm_mat_map={"mat_vn_concrete_arch": "vn_concrete_arch_orm.png"},
        )

    # -----------------------------------------------------------------------
    # 4. hero_pedestrian_overpass.glb — Xa Lo Ha Noi Curved-Steel-Arch Pedestrian Overpass
    #    34.0m W (X: -17..+17), DECK BOTTOM strictly Y >= 6.35m (>= 6.20m!) across X: -14.5..+14.5,
    #    Staircase towers strictly at |X| >= 15.20m, <= 1,800 tris
    # -----------------------------------------------------------------------
    def build_pedestrian_overpass():
        gc.clear_scene_safely()
        m_arch = make_arch_mat(emission_strength=1.35)  # mat_idx = 0 (vn_concrete_arch_*)
        m_led  = make_lamp_emissive_mat("mat_overpass_walkway_led", strength=2.3)  # mat_idx = 1 (+0 B VRAM)
        bm = bmesh.new()

        # 1. Main Span Pedestrian Deck Box-Girder (2 bays X:-15.30..0 and 0..+15.30, underside strictly Y=6.35m >= 6.20m!)
        Y_BOT = 6.35
        Y_WALK = 6.95
        WALK_HW = 1.65  # 3.30m clear pedestrian deck width along Z
        for dx_c in (-7.65, 7.65):
            gc.bm_add_box_uv_g(
                bm, (dx_c, 0.5 * (Y_BOT + Y_WALK), 0.0), (15.30, Y_WALK - Y_BOT, 2.0 * WALK_HW), 0,
                uv_front=UV_ALUC_SILVER, uv_back=UV_ALUC_SILVER,
                uv_left=UV_CONC_FORM, uv_right=UV_CONC_FORM,
                uv_top=UV_ASPH_DECK, uv_bottom=UV_CONC_FORM,
            )

        # 2. Perforated Steel Guardrails along both sides (+Z and -Z, Y = 6.95..8.18m)
        for z_sign in (-1.0, 1.0):
            gz = z_sign * (WALK_HW - 0.06)
            # Top & mid tubular stainless handrails
            gc.bm_add_box_uv_g(bm, (0.0, Y_WALK + 1.20, gz), (30.40, 0.08, 0.08), 0, UV_STEEL_GALV)
            gc.bm_add_box_uv_g(bm, (0.0, Y_WALK + 0.62, gz), (30.40, 0.06, 0.06), 0, UV_STEEL_GALV)
            # Perforated lower metallic mesh screen panel (glazed/steel grid appearance)
            gc.bm_add_box_uv_g(bm, (0.0, Y_WALK + 0.56, gz), (30.20, 0.96, 0.04), 0, UV_GLASS_CW)
            # Vertical guardrail posts every 3.0m
            for px in range(-15, 16, 3):
                gc.bm_add_box_uv_g(bm, (float(px), Y_WALK + 0.62, gz), (0.08, 1.24, 0.08), 0, UV_STEEL_GALV)

        # 3. Twin Sweeping Curved Steel Tied Arches + Canopy Ribs + Sun Shelter Roof!
        #    Arches spring from X = +-15.10, Y = 6.90m up to graceful crown Y = 10.65m at X = 0
        n_arch = 10
        arch_xs = [-15.10 + 30.20 * (i / n_arch) for i in range(n_arch + 1)]
        arch_ys = [6.90 + 3.75 * math.cos(0.5 * math.pi * (x / 15.10)) for x in arch_xs]
        # Curved overhead canopy roof stays >= 9.25m across center span, sloping smoothly to Y=9.55 at ends
        roof_ys = [9.50 + 0.95 * math.cos(0.5 * math.pi * (x / 15.10)) for x in arch_xs]

        for z_sign in (-1.0, 1.0):
            az = z_sign * (WALK_HW + 0.06)
            for i in range(n_arch):
                gc.bm_add_beam_g(bm, (arch_xs[i], arch_ys[i], az), (arch_xs[i + 1], arch_ys[i + 1], az), 0.24, 0, UV_STEEL_GALV)
            # Vertical tension hangers connecting main arch to deck at interior stations
            for i in range(1, n_arch):
                if arch_ys[i] > Y_WALK + 0.85:
                    gc.bm_add_beam_g(bm, (arch_xs[i], Y_WALK, az), (arch_xs[i], arch_ys[i], az), 0.075, 0, UV_STEEL_GALV)

        # Curved transverse steel canopy ribs & segmented aerodynamic aluminum/glass sun roof!
        for i in range(1, n_arch):
            rx = arch_xs[i]
            ry_eave = roof_ys[i] - 0.35
            ry_mid = roof_ys[i] + 0.22
            # 2-segment arched canopy rib across Z
            gc.bm_add_beam_g(bm, (rx, ry_eave, -WALK_HW - 0.18), (rx, ry_mid, 0.0), 0.11, 0, UV_STEEL_GALV)
            gc.bm_add_beam_g(bm, (rx, ry_mid, 0.0), (rx, ry_eave,  WALK_HW + 0.18), 0.11, 0, UV_STEEL_GALV)

        for i in range(1, n_arch - 1):
            xa, xb = arch_xs[i], arch_xs[i + 1]
            ya_e, yb_e = roof_ys[i] - 0.32, roof_ys[i + 1] - 0.32
            ya_m, yb_m = roof_ys[i] + 0.24, roof_ys[i + 1] + 0.24
            ze = WALK_HW + 0.24
            # Front (+Z) & Rear (-Z) translucent curved canopy panels (top + underside)
            gc.bm_add_quad_g(bm, (xa, ya_e, ze), (xb, yb_e, ze), (xb, yb_m, 0.0), (xa, ya_m, 0.0), UV_ALUC_SILVER, 0)
            gc.bm_add_quad_g(bm, (xb, yb_e, -ze), (xa, ya_e, -ze), (xa, ya_m, 0.0), (xb, yb_m, 0.0), UV_ALUC_SILVER, 0)
            gc.bm_add_quad_g(bm, (xa, ya_m - 0.07, 0.0), (xb, yb_m - 0.07, 0.0), (xb, yb_e - 0.07, ze), (xa, ya_e - 0.07, ze), UV_CONC_FORM, 0)
            gc.bm_add_quad_g(bm, (xb, yb_m - 0.07, 0.0), (xa, ya_m - 0.07, 0.0), (xa, ya_e - 0.07, -ze), (xb, yb_e - 0.07, -ze), UV_CONC_FORM, 0)

        # Warm glowing night walkway LED ceiling spine strip along underside of canopy!
        gc.bm_add_box_uv_g(bm, (0.0, 9.75, 0.0), (24.0, 0.08, 0.32), 1, (0.0, 0.0, 1.0, 1.0))

        # 4. Outer Concrete/Steel Staircase Towers strictly at |X| >= 15.20m (X in [-17.0..-15.25] & [+15.25..+17.0])
        #    Leaves >= 30.50m unobstructed width beneath deck (far beyond X: -14.5..+14.5!)
        for side in (-1.0, 1.0):
            x_in = side * 15.25
            x_out = side * 17.00
            xc = 0.5 * (x_in + x_out)  # +-16.125m
            tw = abs(x_out - x_in)     # 1.75m wide tower/stairwell

            # Twin heavy concrete structural pier columns supporting deck & landing (Y = 0.0..6.95m)
            for cz in (-1.15, 1.15):
                gc.bm_add_box_uv_g(bm, (xc, 3.475, cz), (1.35, 6.95, 0.72), 0, UV_CONC_FORM, skip_bottom=True)
            # Upper stairwell landing slab (Y = 6.35..6.95m, Z: -1.65..+1.65)
            gc.bm_add_box_uv_g(bm, (xc, 6.65, 0.0), (tw, 0.60, 3.30), 0, UV_CONC_FORM)
            # Outer landing parapet guardrail
            gc.bm_add_box_uv_g(bm, (x_out - side * 0.06, 7.55, 0.0), (0.12, 1.20, 3.30), 0, UV_STEEL_GALV)

            # Stepped Pedestrians Staircase Flight descending smoothly from upper landing (Z=+1.65, Y=6.95)
            # down to mid-landing (Z=+5.40, Y=3.50) and back/forward to flush ground (Z=+9.10, Y=0.0) —
            # wait: keep compact footprint Z in [-5.8..+5.8] with two-flight U/Z stair or single sleek ramp flight!
            # Single clean architectural descending stair flight running along +Z (Z: +1.65..+8.20) or dual flights!
            # Let's build a sleek 2-run switchback/side-by-side stair strictly inside |X| in [15.25..17.00], Z: -5.4..+5.4:
            # Upper flight descends from (Z=+1.5, Y=6.95) -> mid landing (Z=+5.2, Y=3.50),
            # Lower flight descends from (Z=+5.2, Y=3.50) -> ground exit (Z=+1.5, Y=0.0) — clean & compact!
            # Clean intermediate concrete support pier strictly underneath midpoint of sloping stair beam (Z = +5.15)
            gc.bm_add_box_uv_g(bm, (xc, 1.55, 5.15), (tw * 0.82, 3.10, 0.65), 0, UV_CONC_FORM, skip_bottom=True)

            # 4 stepped inclined stair beam segments descending cleanly from Z=+1.65 (Y=6.90) to Z=+8.65 (Y=0.0)
            n_st = 4
            for si in range(n_st):
                t0, t1 = si / n_st, (si + 1) / n_st
                z0_s = 1.65 + 7.00 * t0
                z1_s = 1.65 + 7.00 * t1
                y_hi = 6.90 * (1.0 - t0)
                y_lo = 6.90 * (1.0 - t1)
                yc_s = 0.5 * (y_hi + y_lo)
                # Sloped stair slab segment (4-sided inclined box via quad extrusion)
                # Actually bm_add_beam_g with width tw works cleanly, or angled stepped quads!
                # Let's use crisp inclined stair tread deck + side guardrails!
                th = 0.42
                xa, xb = min(x_in, x_out), max(x_in, x_out)
                # Top sloped tread face (+Y/+Z)
                gc.bm_add_quad_g(bm, (xa, y_lo, z1_s), (xb, y_lo, z1_s), (xb, y_hi, z0_s), (xa, y_hi, z0_s), UV_ASPH_DECK, 0)
                # Underside soffit face (-Y/-Z)
                gc.bm_add_quad_g(bm, (xa, max(0.0, y_hi - th), z0_s), (xb, max(0.0, y_hi - th), z0_s),
                                 (xb, max(0.0, y_lo - th), z1_s), (xa, max(0.0, y_lo - th), z1_s), UV_CONC_FORM, 0)
                # Left & Right stair stringer cheeks
                gc.bm_add_quad_g(bm, (xb, max(0.0, y_lo - th), z1_s), (xb, max(0.0, y_hi - th), z0_s),
                                 (xb, y_hi, z0_s), (xb, y_lo, z1_s), UV_CONC_FORM, 0)
                gc.bm_add_quad_g(bm, (xa, max(0.0, y_hi - th), z0_s), (xa, max(0.0, y_lo - th), z1_s),
                                 (xa, y_lo, z1_s), (xa, y_hi, z0_s), UV_CONC_FORM, 0)
            # Ground step pad flush at Y = 0.0 (Z: +8.45..+9.15)
            gc.bm_add_box_uv_g(bm, (xc, 0.08, 8.80), (tw, 0.16, 0.70), 0, UV_CONC_FORM, skip_bottom=True)
            # Twin sloped stair handrails
            for rx in (min(x_in, x_out) + 0.08, max(x_in, x_out) - 0.08):
                gc.bm_add_beam_g(bm, (rx, 7.95, 1.65), (rx, 1.08, 8.65), 0.075, 0, UV_STEEL_GALV)

        out_path = os.path.join(LANDMARKS_DIR, "hero_pedestrian_overpass.glb")
        return gc.export_world_glb(
            "Hero_Pedestrian_Overpass", bm, [m_arch, m_led], out_path,
            smooth=False, recalc_normals=False,
            orm_mat_map={"mat_vn_concrete_arch": "vn_concrete_arch_orm.png"},
        )

    # -----------------------------------------------------------------------
    # 5. prop_vn_traffic_light.glb — Cantilevered Vietnamese Intersection Traffic Signal
    #    Vertical galvanized pole (0, 0..6.5, 0), horizontal arm X: 0..5.2m at Y=5.6m (>=5.3m clear!)
    #    2 dual-faced signal heads (+Z & -Z) + digital "28" countdown, <= 380 tris
    # -----------------------------------------------------------------------
    def build_traffic_light():
        gc.clear_scene_safely()
        mat = make_street_props_mat(emission_strength=2.2, metallic=0.25, roughness=0.38)
        bm = bmesh.new()

        # Steel mounting flange base flush at Y = 0.0..0.12m
        gc.bm_add_box_uv_g(bm, (0.0, 0.06, 0.0), (0.48, 0.12, 0.48), 0, UV_TL_STEEL, skip_bottom=True)
        # Main vertical galvanized octagonal pole (Y = 0.12..6.50m)
        gc.bm_add_cyl_uv_g(bm, (0.0, 3.31, 0.0), 0.135, 0.095, 6.38, axis_g="Y", segs=8, mat_idx=0, uv_box=UV_TL_STEEL)

        # Horizontal cantilevered arm reaching +X (0.0 .. 5.20m) at Y = 5.62m (underside Y = 5.55m >= 5.30m!)
        gc.bm_add_cyl_uv_g(bm, (2.60, 5.62, 0.0), 0.072, 0.056, 5.20, axis_g="X", segs=8, mat_idx=0, uv_box=UV_TL_STEEL)
        # Diagonal upper tension gusset tie-bar from pole top (Y=6.32) to arm (X=1.60, Y=5.65)
        gc.bm_add_beam_g(bm, (0.08, 6.32, 0.0), (1.60, 5.65, 0.0), 0.055, 0, UV_TL_STEEL)

        # Two Dual-Faced Signal Heads (Red/Yellow/Green + glowing "28" countdown) at X = 2.65m and X = 4.65m
        # Mounted cleanly with bottom edge strictly at Y = 5.38m (>= 5.30m clear headroom across entire arm!)
        for hx in (2.65, 4.65):
            # 3-aspect vertical signal box (0.36m W x 1.02m H x 0.28m D, Y = 5.38..6.40m)
            gc.bm_add_box_uv_g(
                bm, (hx, 5.89, 0.0), (0.36, 1.02, 0.28), 0,
                uv_front=UV_TL_HEAD, uv_back=UV_TL_HEAD,
                uv_left=UV_TL_DARK, uv_right=UV_TL_DARK,
                uv_top=UV_TL_DARK, uv_bottom=UV_TL_DARK,
            )
            # Slim glare visors on top of head facing +Z and -Z (Y = 6.36..6.42m)
            for z_dir in (-1.0, 1.0):
                gc.bm_add_box_uv_g(bm, (hx, 6.38, z_dir * 0.22), (0.36, 0.05, 0.18), 0, UV_TL_DARK)
            # Adjacent digital "28" LED countdown display box (0.42m W x 0.50m H x 0.22m D, Y = 5.60..6.10m)
            gc.bm_add_box_uv_g(
                bm, (hx - 0.44, 5.85, 0.0), (0.42, 0.50, 0.22), 0,
                uv_front=UV_TL_COUNT, uv_back=UV_TL_COUNT,
                uv_left=UV_TL_DARK, uv_right=UV_TL_DARK,
                uv_top=UV_TL_DARK, uv_bottom=UV_TL_DARK,
            )

        # Compact pedestrian/sidewalk repeater signal mounted directly on the pole at X=0.0, Y=3.35..4.15m
        gc.bm_add_box_uv_g(
            bm, (0.0, 3.75, 0.18), (0.28, 0.80, 0.20), 0,
            uv_front=UV_TL_HEAD, uv_back=UV_TL_DARK,
            uv_left=UV_TL_DARK, uv_right=UV_TL_DARK,
            uv_top=UV_TL_DARK, uv_bottom=UV_TL_DARK,
        )

        out_path = os.path.join(PROPS_DIR, "prop_vn_traffic_light.glb")
        return gc.export_world_glb(
            "Prop_VN_TrafficLight", bm, [mat], out_path,
            smooth=False, recalc_normals=False,
        )

    # -----------------------------------------------------------------------
    # 6. prop_vn_bus_shelter.glb — Modern HCMC Blue-Roof Steel/Glass Bus Shelter
    #    6.0m W (X: -3..+3) x 2.2m D (Z: -1.1..+1.1) x 2.9m H, open toward +Z, <= 350 tris
    # -----------------------------------------------------------------------
    def build_bus_shelter():
        gc.clear_scene_safely()
        mat = make_street_props_mat(emission_strength=1.55, metallic=0.22, roughness=0.36)
        bm = bmesh.new()

        # 4 slim galvanized vertical support columns along rear (Z = -0.96, Y = 0.0..2.65m)
        for px in (-2.85, -0.95, 0.95, 2.85):
            gc.bm_add_box_uv_g(bm, (px, 1.325, -0.96), (0.10, 2.65, 0.10), 0, UV_TL_STEEL, skip_bottom=True)
            # Cantilevered roof support rib reaching forward to Z = +1.05
            gc.bm_add_beam_g(bm, (px, 2.55, -0.96), (px, 2.74, 1.02), 0.08, 0, UV_TL_STEEL)

        # Modern HCMC Curved/Cantilevered Cobalt-Blue Shelter Roof (6.0m W x 2.2m D, Y = 2.62..2.90m)
        gc.bm_add_box_uv_g(
            bm, (0.0, 2.76, 0.0), (6.00, 0.28, 2.20), 0,
            uv_front=UV_SHELTER_FASCIA, uv_back=UV_SHELTER_FASCIA,
            uv_left=UV_SHELTER_FASCIA, uv_right=UV_SHELTER_FASCIA,
            uv_top=UV_TL_STEEL, uv_bottom=UV_TL_STEEL,
        )

        # Rear tempered glass wind-screen bays (3 panels between rear columns, Z = -0.96, Y = 0.36..2.46m)
        for bx in (-1.90, 0.0, 1.90):
            gc.bm_add_box_uv_g(bm, (bx, 1.41, -0.96), (1.80, 2.10, 0.04), 0, UV_SHELTER_GLASS)
        # Bottom & top rear steel framing rails
        gc.bm_add_box_uv_g(bm, (0.0, 0.34, -0.96), (5.80, 0.06, 0.08), 0, UV_TL_STEEL)
        gc.bm_add_box_uv_g(bm, (0.0, 2.48, -0.96), (5.80, 0.06, 0.08), 0, UV_TL_STEEL)

        # Side Illuminated HCMC Bus Route Map Lightbox at X = -2.86m (Z: -0.92..+0.78, Y = 0.30..2.52m)
        gc.bm_add_box_uv_g(
            bm, (-2.86, 1.41, -0.07), (0.18, 2.22, 1.70), 0,
            uv_left=UV_SHELTER_BOARD, uv_right=UV_SHELTER_BOARD,
            uv_front=UV_TL_DARK, uv_back=UV_TL_DARK,
            uv_top=UV_TL_DARK, uv_bottom=UV_TL_DARK,
        )
        # Support leg under route lightbox flush at Y = 0.0
        gc.bm_add_box_uv_g(bm, (-2.86, 0.15, 0.68), (0.12, 0.30, 0.12), 0, UV_TL_STEEL, skip_bottom=True)

        # Stainless-steel waiting bench (X: -1.65..+2.35 = 4.0m W, seat Y=0.48m, backrest Y=0.86m)
        gc.bm_add_box_uv_g(bm, (0.35, 0.48, -0.52), (4.00, 0.07, 0.46), 0, UV_TL_STEEL)
        gc.bm_add_box_uv_g(bm, (0.35, 0.84, -0.74), (4.00, 0.34, 0.06), 0, UV_TL_STEEL)
        for lx in (-1.30, 0.35, 2.00):
            gc.bm_add_box_uv_g(bm, (lx, 0.24, -0.52), (0.07, 0.48, 0.38), 0, UV_TL_DARK, skip_bottom=True)

        out_path = os.path.join(PROPS_DIR, "prop_vn_bus_shelter.glb")
        return gc.export_world_glb(
            "Prop_VN_BusShelter", bm, [mat], out_path,
            smooth=False, recalc_normals=False,
        )

    # -----------------------------------------------------------------------
    # 7. prop_vn_billboard.glb — Vietnamese Unipole Steel Highway Billboard
    #    0.6m steel column Y: 0..6.0m, double-sided 8.4m x 3.8m board at Y: 5.8..9.6m, <= 260 tris
    # -----------------------------------------------------------------------
    def build_billboard():
        gc.clear_scene_safely()
        mat = make_street_props_mat(emission_strength=1.70, metallic=0.18, roughness=0.38)
        bm = bmesh.new()

        # Concrete foundation plinth flush at Y = 0.0..0.40m
        gc.bm_add_box_uv_g(bm, (0.0, 0.20, 0.0), (1.40, 0.40, 1.40), 0, UV_TL_DARK, skip_bottom=True)
        # Main 0.60m diameter (r=0.30m) cylindrical steel unipole column (Y = 0.40..6.00m)
        gc.bm_add_cyl_uv_g(bm, (0.0, 3.20, 0.0), 0.30, 0.28, 5.60, axis_g="Y", segs=10, mat_idx=0, uv_box=UV_TL_STEEL)
        # Horizontal structural steel mounting crossbeam under billboard (Y = 5.62..5.86m)
        gc.bm_add_box_uv_g(bm, (0.0, 5.74, 0.0), (7.60, 0.24, 0.56), 0, UV_TL_STEEL)

        # Double-sided illuminated 8.4m W x 3.8m H billboard box (Y = 5.80..9.60m)
        # +Z face: VN-OIL Diesel | -Z face: Da Lat Ngan Hoa
        gc.bm_add_box_uv_g(
            bm, (0.0, 7.70, 0.0), (8.40, 3.80, 0.62), 0,
            uv_front=UV_BB_VNOIL, uv_back=UV_BB_DALAT,
            uv_left=UV_TL_DARK, uv_right=UV_TL_DARK,
            uv_top=UV_TL_DARK, uv_bottom=UV_TL_DARK,
        )
        # Top maintenance lighting brackets cleanly ABOVE the Y=9.60m board top (zero board face overlap!)
        for lx in (-2.80, 0.0, 2.80):
            for z_dir in (-1.0, 1.0):
                gc.bm_add_box_uv_g(bm, (lx, 9.72, z_dir * 0.68), (0.34, 0.08, 0.84), 0, UV_TL_STEEL)

        out_path = os.path.join(PROPS_DIR, "prop_vn_billboard.glb")
        return gc.export_world_glb(
            "Prop_VN_Billboard", bm, [mat], out_path,
            smooth=False, recalc_normals=False,
        )

    # -----------------------------------------------------------------------
    # 8. prop_vn_median_lamp.glb — Tall Twin-Arm Boulevard Streetlamp
    #    Y: 0..8.6m, symmetrical curved arms X = +-1.6m, glowing LED heads at Y=8.4m
    #    Reuses vn_concrete_arch_* + mat_lamp_emissive compatible head (+0 B VRAM), <= 260 tris
    # -----------------------------------------------------------------------
    def build_median_lamp():
        gc.clear_scene_safely()
        m_arch = make_arch_mat(emission_strength=1.2)                # mat_idx = 0 (vn_concrete_arch_*)
        m_lamp = make_lamp_emissive_mat("mat_lamp_emissive", 2.4)    # mat_idx = 1 (auto-bound by RoadMaterialsFactory!)
        bm = bmesh.new()

        # Protective concrete median collar base flush at Y = 0.0..0.46m
        gc.bm_add_box_uv_g(bm, (0.0, 0.23, 0.0), (0.38, 0.46, 0.38), 0, UV_CONC_FORM, skip_bottom=True)
        # Tapered octagonal galvanized boulevard mast (Y = 0.46..7.65m)
        gc.bm_add_cyl_uv_g(bm, (0.0, 4.055, 0.0), 0.11, 0.062, 7.19, axis_g="Y", segs=8, mat_idx=0, uv_box=UV_STEEL_GALV)
        # Decorative upper finial cap at Y = 7.75m
        gc.bm_add_cyl_uv_g(bm, (0.0, 7.76, 0.0), 0.072, 0.040, 0.24, axis_g="Y", segs=6, mat_idx=0, uv_box=UV_ALUC_SILVER)

        # Symmetrical Curved Twin Galvanized Arms reaching X = -1.60m and +1.60m, peaking at Y = 8.60m
        for side in (-1.0, 1.0):
            arm_pts = [
                (0.0, 7.25, 0.0),
                (side * 0.45, 7.95, 0.0),
                (side * 1.05, 8.46, 0.0),
                (side * 1.56, 8.54, 0.0),
            ]
            gc.bm_add_tube_uv_g(bm, arm_pts, [0.046, 0.040, 0.035, 0.030], segs=6, mat_idx=0, uv_box=UV_STEEL_GALV, cap=True)
            # Sleek LED cobra luminaire head centered at X = +-1.60m, Y = 8.48m (max Y <= 8.60m)
            gc.bm_add_box_uv_g(bm, (side * 1.60, 8.50, 0.0), (0.52, 0.11, 0.26), 0, UV_ALUC_SILVER)
            # Glowing downward LED diffuser plate using mat_lamp_emissive (mat_idx = 1)!
            gc.bm_add_box_uv_g(bm, (side * 1.60, 8.42, 0.0), (0.40, 0.05, 0.20), 1, (0.0, 0.0, 1.0, 1.0))

        out_path = os.path.join(PROPS_DIR, "prop_vn_median_lamp.glb")
        return gc.export_world_glb(
            "Prop_VN_MedianLamp", bm, [m_arch, m_lamp], out_path,
            smooth=False, recalc_normals=False,
            orm_mat_map={"mat_vn_concrete_arch": "vn_concrete_arch_orm.png"},
        )

    # -----------------------------------------------------------------------
    # 9. prop_vn_parked_coach.glb — Static Low-Poly Vietnamese 45-Seat Touring Coach
    #    2.55m W x 3.55m H x 12.0m L (front +Z, grounded at Y=0), <= 650 tris
    # -----------------------------------------------------------------------
    def build_parked_coach():
        gc.clear_scene_safely()
        mat = make_street_props_mat(emission_strength=1.35, metallic=0.16, roughness=0.30)
        bm = bmesh.new()

        # Sculpted aerodynamic coach unibody shell (W = 2.46m body + mirrors to 2.55m, L = 12.0m Z:-6.0..+6.0, Y: 0.42..3.55m)
        # Main cabin body (Z: -5.65 .. +5.15, Y: 0.42..3.12, W=2.46m) + crowned upper roof bevel (Y: 3.12..3.28)
        gc.bm_add_box_uv_g(
            bm, (0.0, 1.77, -0.25), (2.46, 2.70, 10.80), 0,
            uv_front=UV_COACH_FRONT, uv_back=UV_COACH_REAR,
            uv_left=UV_COACH_SIDE, uv_right=UV_COACH_SIDE,
            uv_top=UV_COACH_ROOF, uv_bottom=UV_RUBBER_DARK,
        )
        # Crowned upper roof cap (tapered chamfered top Y = 3.12..3.28m)
        gc.bm_add_box_uv_g(bm, (0.0, 3.20, -0.25), (2.22, 0.16, 10.50), 0, UV_COACH_ROOF, skip_bottom=True)

        # Sculpted aerodynamic raked front nose & windshield visor (Z: +5.15..+6.00)
        # Lower front bumper & headlight fascia (Y = 0.44..1.45, Z: +5.15..+6.00)
        gc.bm_add_box_uv_g(
            bm, (0.0, 0.945, 5.575), (2.40, 1.01, 0.85), 0,
            uv_front=UV_COACH_BUMPER, uv_back=UV_RUBBER_DARK,
            uv_left=UV_COACH_ROOF, uv_right=UV_COACH_ROOF,
            uv_top=UV_COACH_ROOF, uv_bottom=UV_RUBBER_DARK,
        )
        # Raked upper panoramic windshield wedge (Z=+5.96, Y=1.45 sloping back to Z=+5.15, Y=3.12)
        hw_f = 1.20
        gc.bm_add_quad_g(bm, (-hw_f, 1.45, 5.96), (hw_f, 1.45, 5.96), (hw_f, 3.12, 5.15), (-hw_f, 3.12, 5.15), UV_COACH_WINDSH, 0)
        # Proper side triangles closing raked windshield cheeks (+X and -X)
        uv_layer = bm.loops.layers.uv.verify()
        u0, v0, u1, v1 = UV_COACH_ROOF
        for pts in (
            [( hw_f, 1.45, 5.96), ( hw_f, 1.45, 5.15), ( hw_f, 3.12, 5.15)],
            [(-hw_f, 1.45, 5.15), (-hw_f, 1.45, 5.96), (-hw_f, 3.12, 5.15)],
        ):
            f = bm.faces.new([bm.verts.new(gc.g2b(*p)) for p in pts])
            f.material_index = 0
            for lp, uv in zip(f.loops, ((u0, v0), (u1, v0), (u1, v1))):
                lp[uv_layer].uv = uv

        # Rear tapered transom cap (Z: -6.00..-5.65)
        gc.bm_add_box_uv_g(
            bm, (0.0, 1.82, -5.825), (2.40, 2.66, 0.35), 0,
            uv_front=UV_COACH_ROOF, uv_back=UV_COACH_REAR,
            uv_left=UV_COACH_ROOF, uv_right=UV_COACH_ROOF,
            uv_top=UV_COACH_ROOF, uv_bottom=UV_RUBBER_DARK,
        )

        # Aerodynamic White/Silver Roof AC Pod (Y = 3.26..3.55m exact, Z: -1.8..+2.0)
        gc.bm_add_box_uv_g(bm, (0.0, 3.405, 0.10), (1.78, 0.29, 3.80), 0, UV_COACH_ROOF, skip_bottom=True)

        # Iconic Twin Vietnamese Rabbit-Ear Side Mirrors (within total width <= 2.55m -> outer edge +-1.275m)
        for sx in (-1.0, 1.0):
            gc.bm_add_beam_g(bm, (sx * 1.16, 2.32, 5.45), (sx * 1.24, 2.18, 5.92), 0.045, 0, UV_TL_DARK)
            gc.bm_add_box_uv_g(bm, (sx * 1.235, 1.98, 5.92), (0.08, 0.38, 0.12), 0, UV_TL_DARK)

        # 4 Grounded Heavy-Coach Wheels flush at Y = 0.0 (10-seg radius 0.50m, center at 0.50*cos(18 deg) = 0.4755m!)
        # Front axle Z = +3.35m, Rear dual-width axle Z = -2.85m
        w_rad = 0.50
        w_cy = w_rad * math.cos(math.pi / 10.0)
        wheel_specs = [
            (-1.08, 3.35, 0.28),
            ( 1.08, 3.35, 0.28),
            (-1.00, -2.85, 0.46),
            ( 1.00, -2.85, 0.46),
        ]
        for wx, wz, ww in wheel_specs:
            # Cylindrical tire body along X with alloy rim UV on circular caps
            faces = gc.bm_add_cyl_uv_g(bm, (wx, w_cy, wz), w_rad, w_rad, ww, axis_g="X", segs=10, mat_idx=0, uv_box=UV_WHEEL_TREAD)
            # Map outer/inner circular end-caps to UV_WHEEL_RIM!
            ru0, rv0, ru1, rv1 = UV_WHEEL_RIM
            for f in faces:
                if len(f.verts) > 4:  # circular end-cap polygon
                    for lp in f.loops:
                        co_g_y = lp.vert.co.z
                        co_g_z = -lp.vert.co.y
                        du = (co_g_z - wz) / (2.0 * w_rad) + 0.5
                        dv = (co_g_y - w_cy) / (2.0 * w_rad) + 0.5
                        lp[uv_layer].uv = (ru0 + (ru1 - ru0) * du, rv0 + (rv1 - rv0) * dv)

        # Ensure exact ground contact Y = 0.000
        min_z = min(v.co.z for v in bm.verts)
        if abs(min_z) > 1e-4:
            for v in bm.verts:
                v.co.z = max(0.0, v.co.z - min_z)

        out_path = os.path.join(PROPS_DIR, "prop_vn_parked_coach.glb")
        return gc.export_world_glb(
            "Prop_VN_ParkedCoach", bm, [mat], out_path,
            smooth=False, recalc_normals=False,
        )

    # -----------------------------------------------------------------------
    # 10. prop_vn_parked_street.glb — Roadside Static Vehicle Cluster
    #     6.5m along X (-3.25..+3.25) x 2.1m deep (Z: -1.05..+1.05), grounded at Y=0
    #     1 compact parked VN sedan + 2 parked motorbikes/scooters, <= 580 tris
    # -----------------------------------------------------------------------
    def build_parked_street():
        gc.clear_scene_safely()
        mat = make_street_props_mat(emission_strength=1.15, metallic=0.18, roughness=0.34)
        bm = bmesh.new()
        uv_layer = bm.loops.layers.uv.verify()

        def add_wheel_x(cx, cy, cz, r, w, segs=8):
            faces = gc.bm_add_cyl_uv_g(bm, (cx, cy, cz), r, r, w, axis_g="Z", segs=segs, mat_idx=0, uv_box=UV_WHEEL_TREAD)
            ru0, rv0, ru1, rv1 = UV_WHEEL_RIM
            for f in faces:
                if len(f.verts) > 4:
                    for lp in f.loops:
                        du = (lp.vert.co.x - cx) / (2.0 * r) + 0.5
                        dv = (lp.vert.co.z - cy) / (2.0 * r) + 0.5
                        lp[uv_layer].uv = (ru0 + (ru1 - ru0) * du, rv0 + (rv1 - rv0) * dv)

        # --- A. Compact Parked Vietnamese Sedan (X: -3.25 .. +1.05 = 4.30m L, W = 1.72m Z:-0.86..+0.86, H = 1.46m) ---
        # Front faces +X (parked parallel to curb!)
        sx_c = -1.10
        # Lower sedan hull (clean metallic silver doors + dark skirt, Y = 0.28..0.86m)
        gc.bm_add_box_uv_g(
            bm, (sx_c, 0.57, 0.0), (4.30, 0.58, 1.72), 0,
            uv_front=UV_SEDAN_LOWER, uv_back=UV_SEDAN_LOWER,
            uv_left=UV_SEDAN_REAR, uv_right=UV_SEDAN_FRONT,
            uv_top=UV_SEDAN_TOP, uv_bottom=UV_RUBBER_DARK,
        )
        # Sculpted tapered greenhouse cabin (X: -2.35..+0.05 = 2.40m L, Y = 0.86..1.46m, tapered roof!)
        # Bottom ring (Y=0.86): x in [-2.35, +0.05], z in [-0.78, +0.78]
        # Top ring (Y=1.46):    x in [-1.95, -0.45], z in [-0.64, +0.64]
        x0b, x1b, z0b, z1b, yb = -2.35,  0.05, -0.78, 0.78, 0.86
        x0t, x1t, z0t, z1t, yt = -1.95, -0.45, -0.64, 0.64, 1.46
        # Right windshield (+X)
        gc.bm_add_quad_g(bm, (x1b, yb, z1b), (x1b, yb, z0b), (x1t, yt, z0t), (x1t, yt, z1t), UV_SHELTER_GLASS, 0)
        # Left rear glass (-X)
        gc.bm_add_quad_g(bm, (x0b, yb, z0b), (x0b, yb, z1b), (x0t, yt, z1t), (x0t, yt, z0t), UV_SHELTER_GLASS, 0)
        # Front side (+Z) & Back side (-Z) cabin windows (clean tinted glass + B-pillar!)
        gc.bm_add_quad_g(bm, (x0b, yb, z1b), (x1b, yb, z1b), (x1t, yt, z1t), (x0t, yt, z1t), UV_SEDAN_GLASS, 0)
        gc.bm_add_quad_g(bm, (x1b, yb, z0b), (x0b, yb, z0b), (x0t, yt, z0t), (x1t, yt, z0t), UV_SEDAN_GLASS, 0)
        # Cabin roof (+Y)
        gc.bm_add_quad_g(bm, (x0t, yt, z1t), (x1t, yt, z1t), (x1t, yt, z0t), (x0t, yt, z0t), UV_SEDAN_TOP, 0)
        # 4 Sedan wheels grounded flush at Y = 0.0 (r = 0.30m)
        for wx in (-2.42, 0.22):
            for wz in (-0.80, 0.80):
                add_wheel_x(wx, 0.30, wz, 0.30, 0.18, segs=8)

        # --- B. Two Parked Vietnamese Motorbikes / Scooters at X = +1.92m and X = +2.85m ---
        # Parked neatly nose-in/slightly angled toward sidewalk, strictly inside X <= +3.25 and |Z| <= 1.05!
        def add_scooter(cx: float, cz: float, yaw_deg: float, uv_body):
            cyaw = math.cos(math.radians(yaw_deg))
            syaw = math.sin(math.radians(yaw_deg))

            def xf(lx, ly, lz):
                return (cx + lx * cyaw - lz * syaw, ly, cz + lx * syaw + lz * cyaw)

            def add_rot_box(lc, lsz, uv_all, uv_f=None):
                lx0, lx1 = lc[0] - lsz[0] * 0.5, lc[0] + lsz[0] * 0.5
                ly0, ly1 = lc[1] - lsz[1] * 0.5, lc[1] + lsz[1] * 0.5
                lz0, lz1 = lc[2] - lsz[2] * 0.5, lc[2] + lsz[2] * 0.5
                uf = uv_f or uv_all
                # +Z front, -Z back, +X right, -X left, +Y top
                gc.bm_add_quad_g(bm, xf(lx0, ly0, lz1), xf(lx1, ly0, lz1), xf(lx1, ly1, lz1), xf(lx0, ly1, lz1), uf, 0)
                gc.bm_add_quad_g(bm, xf(lx1, ly0, lz0), xf(lx0, ly0, lz0), xf(lx0, ly1, lz0), xf(lx1, ly1, lz0), uv_all, 0)
                gc.bm_add_quad_g(bm, xf(lx1, ly0, lz1), xf(lx1, ly0, lz0), xf(lx1, ly1, lz0), xf(lx1, ly1, lz1), uv_all, 0)
                gc.bm_add_quad_g(bm, xf(lx0, ly0, lz0), xf(lx0, ly0, lz1), xf(lx0, ly1, lz1), xf(lx0, ly1, lz0), uv_all, 0)
                gc.bm_add_quad_g(bm, xf(lx0, ly1, lz1), xf(lx1, ly1, lz1), xf(lx1, ly1, lz0), xf(lx0, ly1, lz0), uv_all, 0)

            # Front & Rear tires grounded at Y=0.0 (r = 0.24m -> blocky 6-sided/box tire for crisp ultra-low-poly look)
            for wz in (-0.56, 0.58):
                add_rot_box((0.0, 0.24, wz), (0.11, 0.48, 0.48), UV_WHEEL_RIM)
            # Step-through floorboard deck
            add_rot_box((0.0, 0.30, 0.04), (0.38, 0.12, 0.64), UV_MOTO_SEAT)
            # Rear scooter body fairing & tail
            add_rot_box((0.0, 0.56, -0.34), (0.40, 0.34, 0.72), uv_body)
            # Black vinyl scooter seat
            add_rot_box((0.0, 0.78, -0.26), (0.32, 0.14, 0.66), UV_MOTO_SEAT)
            # Front legshield fairing (nose toward +Z)
            add_rot_box((0.0, 0.64, 0.48), (0.40, 0.64, 0.26), uv_body, uv_f=UV_MOTO_FRONT)
            # Handlebar & headlight cowl nacelle
            add_rot_box((0.0, 1.02, 0.42), (0.64, 0.14, 0.18), uv_body, uv_f=UV_MOTO_FRONT)

        # Scooter 1 (crimson red) & Scooter 2 (ocean blue) neatly parked side-by-side at +X end!
        add_scooter(1.95, 0.04, 12.0, UV_MOTO_RED)
        add_scooter(2.82, -0.04, -8.0, UV_MOTO_BLUE)

        for v in bm.verts:
            if v.co.z < 0.0:
                v.co.z = 0.0

        out_path = os.path.join(PROPS_DIR, "prop_vn_parked_street.glb")
        return gc.export_world_glb(
            "Prop_VN_ParkedStreet", bm, [mat], out_path,
            smooth=False, recalc_normals=False,
        )

    print("=== Building v0.2.0 Gold Living City Asset Kit (10 GLBs) ===")
    results = [
        build_shophouse_row_a(),
        build_shophouse_row_b(),
        build_metro_suoi_tien(),
        build_pedestrian_overpass(),
        build_traffic_light(),
        build_bus_shelter(),
        build_billboard(),
        build_median_lamp(),
        build_parked_coach(),
        build_parked_street(),
    ]
    tot_kb = sum(r["bytes"] for r in results) / 1024.0
    tot_tris = sum(r["tris"] for r in results)
    print(f"=== COMPLETE: {len(results)} GLBs | total_tris={tot_tris} | payload={tot_kb/1024.0:.2f} MB ===")
    return results


def main():
    in_blender = False
    try:
        import bpy  # noqa: F401
        in_blender = True
    except ImportError:
        in_blender = False

    if "--textures-only" in sys.argv or not in_blender:
        generate_city_kit_textures()
        if not in_blender:
            print("[INFO] Run inside Blender 5.3 to export all 10 GLBs.")
        return

    build_all_city_kit_glbs()


if __name__ == "__main__":
    main()
