#!/usr/bin/env python3
"""v0.1.5 High-Craft Interior PBR Textures, Switch Icons, Route LED Matrix & Upgraded Livery Generator.

Outputs (strictly inside Wave 2A Write Whitelist):
  - assets/textures/interior/dash_grain_albedo.jpg       (512x512 ICC-free baseline JPEG q88)
  - assets/textures/interior/dash_trim_wood.jpg          (512x512 ICC-free baseline JPEG q88)
  - assets/textures/interior/dash_trim_carbon.jpg        (512x512 ICC-free baseline JPEG q88)
  - assets/textures/interior/cockpit_switches.png        (512x256 lossless PNG, 4x2 backlit ISO icons)
  - assets/textures/interior/led_route_dalat.png         (512x128 lossless PNG, glowing amber LED matrix)
  - assets/textures/liveries/vn_sleeper_40_default.png   (2048x2048 lossless PNG, upgraded automotive details)
  - assets/textures/liveries/vn_sleeper_40_template.png  (2048x2048 lossless PNG, frozen 1:1 UV blueprint)
  - %TEMP%/bsvn_dash_gauges.png                          (1024x512 lossless PNG embedded into GLB)
"""

import math
import os
import sys
import tempfile
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
INTERIOR_DIR = os.path.join(REPO_ROOT, "assets", "textures", "interior")
LIVERY_DIR = os.path.join(REPO_ROOT, "assets", "textures", "liveries")
TEMP_GAUGES = os.path.join(tempfile.gettempdir(), "bsvn_dash_gauges.png")

os.makedirs(INTERIOR_DIR, exist_ok=True)
os.makedirs(LIVERY_DIR, exist_ok=True)

# Frozen Livery UV Atlas Specification (ART_BIBLE.md Section 4 — DO NOT CHANGE!)
LIVERY_SIZE = 2048
PX_PER_M = 140.0
BUS_L = 12.18
BUS_W = 2.50
BUS_H = 3.58
UV_ZONES = {
    "LEFT":  (172,   24, 172 + int(round(BUS_L * PX_PER_M)),   24 + int(round(BUS_H * PX_PER_M))),
    "RIGHT": (172,  557, 172 + int(round(BUS_L * PX_PER_M)),  557 + int(round(BUS_H * PX_PER_M))),
    "ROOF":  (172, 1090, 172 + int(round(BUS_L * PX_PER_M)), 1090 + int(round(BUS_W * PX_PER_M))),
    "FRONT": (220, 1476, 220 + int(round(BUS_W * PX_PER_M)), 1476 + int(round(BUS_H * PX_PER_M))),
    "REAR":  (680, 1476, 680 + int(round(BUS_W * PX_PER_M)), 1476 + int(round(BUS_H * PX_PER_M))),
    "ACPOD": (1140, 1476, 1520, 1780),
}


def load_font(size: int, bold: bool = True) -> ImageFont.FreeTypeFont:
    candidates = [
        "C:/Windows/Fonts/segoeuib.ttf" if bold else "C:/Windows/Fonts/segoeui.ttf",
        "C:/Windows/Fonts/arialbd.ttf" if bold else "C:/Windows/Fonts/arial.ttf",
        "C:/Windows/Fonts/calibrib.ttf" if bold else "C:/Windows/Fonts/calibri.ttf",
    ]
    for path in candidates:
        if os.path.isfile(path):
            try:
                return ImageFont.truetype(path, size)
            except OSError:
                pass
    return ImageFont.load_default()


def save_clean_jpeg(img: Image.Image, path: str, quality: int = 88) -> None:
    """Save ICC-free baseline JPEG (subsampling=0, progressive=False)."""
    img.convert("RGB").save(path, format="JPEG", quality=quality, subsampling=0, optimize=True, progressive=False)


def tileable_value_noise(size: int, period: int, rng: np.random.Generator) -> np.ndarray:
    grid = rng.random((period, period), dtype=np.float32)
    coords = np.linspace(0.0, period, size, endpoint=False, dtype=np.float32)
    i0 = np.floor(coords).astype(np.int32) % period
    i1 = (i0 + 1) % period
    f = coords - np.floor(coords)
    u = f * f * f * (f * (f * 6.0 - 15.0) + 10.0)
    u_x = u[None, :]
    u_y = u[:, None]
    v00 = grid[i0[:, None], i0[None, :]]
    v10 = grid[i0[:, None], i1[None, :]]
    v01 = grid[i1[:, None], i0[None, :]]
    v11 = grid[i1[:, None], i1[None, :]]
    return (v00 * (1.0 - u_x) + v10 * u_x) * (1.0 - u_y) + (v01 * (1.0 - u_x) + v11 * u_x) * u_y


def tileable_fbm(size: int, periods: list[int], weights: list[float], seed: int) -> np.ndarray:
    rng = np.random.default_rng(seed)
    acc = np.zeros((size, size), dtype=np.float32)
    wsum = 0.0
    for p, w in zip(periods, weights):
        acc += tileable_value_noise(size, p, rng) * w
        wsum += w
    return acc / max(wsum, 1e-6)


# ---------------------------------------------------------------------------
# 1. Interior PBR Textures (512x512 JPEG q88 + Switch Icons + LED Matrix)
# ---------------------------------------------------------------------------
def generate_calibrated_dash_and_carbon() -> None:
    """Regenerate ONLY dash_grain_albedo.jpg (sRGB mean 0.37-0.41) & dash_trim_carbon.jpg (0.30/0.56 weave)."""
    print("[TEX] Generating calibrated v0.1.5 dash_grain_albedo.jpg & dash_trim_carbon.jpg...")
    sz = 512

    # 1A. Calibrated Automotive Slate-Charcoal Pebbled Dashboard Grain (mean sRGB 0.38-0.40 -> linear ~0.12-0.135)
    rng = np.random.default_rng(910)
    macro = tileable_fbm(sz, [4, 10, 24], [0.45, 0.35, 0.20], seed=910)
    pebble1 = tileable_fbm(sz, [64, 128], [0.55, 0.45], seed=911)
    pebble2 = tileable_fbm(sz, [128, 256], [0.50, 0.50], seed=912)
    ridge = 1.0 - np.abs(2.0 * pebble1 - 1.0)
    ridge = np.power(np.clip(ridge, 0.0, 1.0), 0.72)
    fine = rng.normal(0.0, 2.8, (sz, sz)).astype(np.float32)
    # Target mean ~100/255 (sRGB 0.392) with tactile micro-pebble contrast [71..118]
    val = 71.0 + macro * 14.0 + ridge * 24.0 + pebble2 * 10.0 + fine
    r = np.clip(val * 0.96, 66, 134).astype(np.uint8)
    g = np.clip(val * 1.00, 68, 138).astype(np.uint8)
    b = np.clip(val * 1.06, 72, 146).astype(np.uint8)
    dash_rgb = np.stack([r, g, b], axis=-1)
    mean_dash = float(np.mean(0.2126 * r + 0.7152 * g + 0.0722 * b) / 255.0)
    save_clean_jpeg(Image.fromarray(dash_rgb, "RGB"),
                    os.path.join(INTERIOR_DIR, "dash_grain_albedo.jpg"), quality=88)
    print(f"      dash_grain_albedo.jpg saved (512x512, mean_srgb={mean_dash:.3f})")

    # 1C. High-Contrast Glossy 2x2 Twill Woven Carbon Fiber (0.30 dark graphite / 0.56 metallic silver-grey!)
    yy, xx = np.mgrid[0:sz, 0:sz].astype(np.float32)
    cell = 16.0
    gx = xx / cell
    gy = yy / cell
    ix = np.floor(gx).astype(np.int32)
    iy = np.floor(gy).astype(np.int32)
    fx = gx - ix
    fy = gy - iy
    horiz_top = ((ix + iy) % 4) < 2
    tow_h = np.sin(fy * math.pi) * (0.76 + 0.24 * np.sin(fx * math.pi))
    tow_v = np.sin(fx * math.pi) * (0.72 + 0.28 * np.sin(fy * math.pi))
    fil_h = 0.05 * np.sin(fy * math.pi * 6.0)
    fil_v = 0.05 * np.sin(fx * math.pi * 6.0)
    # Bright metallic silver-grey horizontal weave (~143 peak, ~128 mean) vs dark graphite vertical weave (~76 mean)
    lum = np.where(horiz_top, 108.0 + tow_h * 52.0 + fil_h * 22.0, 56.0 + tow_v * 34.0 + fil_v * 18.0)
    cr = np.clip(lum * 0.96, 46, 174).astype(np.uint8)
    cg = np.clip(lum * 1.00, 48, 178).astype(np.uint8)
    cb = np.clip(lum * 1.06, 52, 188).astype(np.uint8)
    carb_rgb = np.stack([cr, cg, cb], axis=-1)
    mean_carb = float(np.mean(0.2126 * cr + 0.7152 * cg + 0.0722 * cb) / 255.0)
    save_clean_jpeg(Image.fromarray(carb_rgb, "RGB"),
                    os.path.join(INTERIOR_DIR, "dash_trim_carbon.jpg"), quality=88)
    print(f"      dash_trim_carbon.jpg saved (512x512, mean_srgb={mean_carb:.3f})")


def generate_interior_textures() -> None:
    print("[TEX] Generating v0.1.5 high-craft interior PBR & backlit UI textures...")
    sz = 512
    generate_calibrated_dash_and_carbon()

    # 1B. Luxury Glossy Burled Walnut Wood Trim Inlay (dash_trim_wood.jpg)
    yy, xx = np.mgrid[0:sz, 0:sz].astype(np.float32)
    xn = xx / sz * 2.0 * math.pi
    yn = yy / sz * 2.0 * math.pi
    warp1 = tileable_fbm(sz, [4, 8, 16, 32], [0.45, 0.28, 0.17, 0.10], seed=920)
    warp2 = tileable_fbm(sz, [6, 14, 28], [0.50, 0.30, 0.20], seed=921)
    rings = np.sin(5.0 * yn + 2.0 * xn * 0.0 + warp1 * 13.5 + 1.8 * np.sin(2.0 * xn + warp2 * 4.0))
    burl = np.sin(3.0 * xn + warp2 * 11.0) * np.cos(3.0 * yn + warp1 * 9.0)
    fiber = tileable_fbm(sz, [16, 64, 160], [0.3, 0.4, 0.3], seed=922)
    grain = 0.5 + 0.34 * rings + 0.16 * burl
    grain = np.clip(grain * 0.85 + fiber * 0.22, 0.0, 1.0)
    wr = np.clip(38.0 + np.power(grain, 0.85) * 124.0, 24, 178).astype(np.uint8)
    wg = np.clip(18.0 + np.power(grain, 1.15) * 68.0,  12, 102).astype(np.uint8)
    wb = np.clip(9.0  + np.power(grain, 1.45) * 28.0,   6,  48).astype(np.uint8)
    save_clean_jpeg(Image.fromarray(np.stack([wr, wg, wb], axis=-1), "RGB"),
                    os.path.join(INTERIOR_DIR, "dash_trim_wood.jpg"), quality=88)
    print("      dash_trim_wood.jpg saved (512x512)")

    # 1D. 4x2 Backlit Automotive Switch Icon Sheet (cockpit_switches.png, 512x256 supersampled from 1024x512)
    sw = Image.new("RGB", (1024, 512), (24, 28, 34))
    sd = ImageDraw.Draw(sw)

    # 8 cells of 256x256 (supersampled 2x -> 128x128 final)
    # Row 0: Headlights, HighBeam, Hazard, Wiper
    # Row 1: DoorFront, DoorMid, ParkingBrake, Retarder
    led_colors = [
        (42, 232, 122),   # 0,0 Headlights (emerald green)
        (46, 152, 255),   # 1,0 HighBeam (cobalt blue)
        (255, 56, 48),    # 2,0 Hazard (crimson red)
        (92, 224, 248),   # 3,0 Wiper (ice cyan)
        (252, 146, 44),   # 0,1 DoorFront (sunset orange)
        (250, 204, 54),   # 1,1 DoorMid (golden amber)
        (255, 52, 58),    # 2,1 ParkingBrake (warning red)
        (178, 114, 255),  # 3,1 Retarder (violet-blue)
    ]

    white = (242, 246, 250)
    soft_w = (196, 206, 216)

    for idx in range(8):
        col_i = idx % 4
        row_i = idx // 4
        x0, y0 = col_i * 256, row_i * 256
        cx, cy = x0 + 128, y0 + 144

        # Recessed sculpted rocker paddle shading + subtle border
        sd.rounded_rectangle([x0 + 10, y0 + 10, x0 + 246, y0 + 246], radius=22,
                             fill=(30, 35, 42), outline=(62, 70, 82), width=4)
        sd.rounded_rectangle([x0 + 20, y0 + 20, x0 + 236, y0 + 236], radius=16,
                             fill=(22, 26, 32), outline=(44, 52, 62), width=2)
        # Top glowing LED status bar strip
        sd.rounded_rectangle([x0 + 54, y0 + 34, x0 + 202, y0 + 54], radius=9, fill=led_colors[idx])

        # Draw crisp backlit ISO pictogram centered at (cx, cy)
        if idx == 0:  # Headlights (low beam dome + 3 downward slanted rays)
            sd.chord([cx - 10, cy - 42, cx + 68, cy + 42], 270, 90, fill=None, outline=white, width=10)
            sd.line([(cx + 28, cy - 42), (cx + 28, cy + 42)], fill=white, width=10)
            for ry in (-26, 0, 26):
                sd.line([(cx - 56, cy + ry + 14), (cx - 12, cy + ry - 4)], fill=white, width=9)
        elif idx == 1:  # HighBeam (dome + 4 straight horizontal rays)
            sd.chord([cx - 10, cy - 42, cx + 68, cy + 42], 270, 90, fill=None, outline=white, width=10)
            sd.line([(cx + 28, cy - 42), (cx + 28, cy + 42)], fill=white, width=10)
            for ry in (-30, -10, 10, 30):
                sd.line([(cx - 58, cy + ry), (cx - 12, cy + ry)], fill=white, width=9)
        elif idx == 2:  # Hazard (double concentric warning triangle in vivid red-white)
            t_out = [(cx, cy - 52), (cx + 58, cy + 44), (cx - 58, cy + 44)]
            t_in  = [(cx, cy - 22), (cx + 30, cy + 28), (cx - 30, cy + 28)]
            sd.polygon(t_out, outline=(255, 72, 62), width=10)
            sd.polygon(t_in, outline=white, width=6)
        elif idx == 3:  # Wiper (curved windshield fan + angled wiper arm)
            sd.arc([cx - 64, cy - 44, cx + 64, cy + 84], 210, 330, fill=white, width=9)
            sd.arc([cx - 30, cy - 8, cx + 30, cy + 52], 210, 330, fill=soft_w, width=6)
            sd.line([(cx - 55, cy + 6), (cx - 26, cy + 28)], fill=white, width=8)
            sd.line([(cx + 55, cy + 6), (cx + 26, cy + 28)], fill=white, width=8)
            sd.line([(cx, cy + 36), (cx + 28, cy - 36)], fill=white, width=9)
            sd.ellipse([cx - 10, cy + 26, cx + 10, cy + 46], fill=white)
        elif idx == 4:  # DoorFront (bus door leaf + outward open arrows + "1")
            sd.rounded_rectangle([cx - 48, cy - 44, cx + 10, cy + 46], radius=6, outline=white, width=8)
            sd.rectangle([cx - 36, cy - 32, cx - 2, cy + 4], outline=soft_w, width=5)
            sd.line([(cx + 22, cy - 6), (cx + 58, cy - 6)], fill=white, width=8)
            sd.polygon([(cx + 66, cy - 6), (cx + 46, cy - 22), (cx + 46, cy + 10)], fill=white)
            sd.text((cx + 24, cy + 14), "1", fill=led_colors[idx], font=load_font(42, True))
        elif idx == 5:  # DoorMid (bus door leaf + outward open arrows + "2")
            sd.rounded_rectangle([cx - 48, cy - 44, cx + 10, cy + 46], radius=6, outline=white, width=8)
            sd.rectangle([cx - 36, cy - 32, cx - 2, cy + 4], outline=soft_w, width=5)
            sd.line([(cx + 22, cy - 6), (cx + 58, cy - 6)], fill=white, width=8)
            sd.polygon([(cx + 66, cy - 6), (cx + 46, cy - 22), (cx + 46, cy + 10)], fill=white)
            sd.text((cx + 24, cy + 14), "2", fill=led_colors[idx], font=load_font(42, True))
        elif idx == 6:  # ParkingBrake (( P ) ISO symbol)
            sd.ellipse([cx - 42, cy - 42, cx + 42, cy + 42], outline=white, width=9)
            sd.arc([cx - 58, cy - 52, cx + 58, cy + 52], 140, 220, fill=white, width=9)
            sd.arc([cx - 58, cy - 52, cx + 58, cy + 52], 320, 40, fill=white, width=9)
            fp = load_font(62, True)
            bb = sd.textbbox((0, 0), "P", font=fp)
            sd.text((cx - (bb[2] - bb[0]) * 0.5 - bb[0], cy - (bb[3] - bb[1]) * 0.5 - bb[1]), "P", fill=white, font=fp)
        elif idx == 7:  # Retarder (exhaust retarder rotor ring + "RET")
            sd.ellipse([cx - 46, cy - 46, cx + 46, cy + 46], outline=white, width=8)
            sd.line([(cx - 42, cy - 12), (cx + 42, cy - 12)], fill=soft_w, width=5)
            sd.line([(cx - 42, cy + 16), (cx + 42, cy + 16)], fill=soft_w, width=5)
            fr = load_font(34, True)
            bb = sd.textbbox((0, 0), "RET", font=fr)
            sd.text((cx - (bb[2] - bb[0]) * 0.5 - bb[0], cy - (bb[3] - bb[1]) * 0.5 - bb[1]), "RET", fill=white, font=fr)

    sw_final = sw.resize((512, 256), Image.Resampling.LANCZOS)
    sw_final.save(os.path.join(INTERIOR_DIR, "cockpit_switches.png"), format="PNG", optimize=True)
    print("      cockpit_switches.png saved (512x256)")

    # 1E. Glowing Amber-Orange Dot-Matrix Route LED Sign ("TP.HCM - DA LAT", 512x128 PNG)
    lw, lh = 512, 128
    # Render text onto crisp low-res dot-matrix grid (128 x 32 LED diodes -> 4x4 px per diode!)
    gw, gh = 128, 32
    mask_img = Image.new("L", (gw, gh), 0)
    md = ImageDraw.Draw(mask_img)
    f_led = load_font(15, bold=True)
    route_txt = "TP.HCM - DA LAT"
    bb = md.textbbox((0, 0), route_txt, font=f_led)
    tw, th = bb[2] - bb[0], bb[3] - bb[1]
    md.text(((gw - tw) * 0.5 - bb[0], (gh - th) * 0.5 - bb[1]), route_txt, fill=255, font=f_led)
    # Decorative corner LED border dots
    for dx in range(4, gw - 4, 4):
        md.point((dx, 2), fill=160)
        md.point((dx, gh - 3), fill=160)
    grid = np.array(mask_img, dtype=np.float32) / 255.0

    # Paint dark LED matrix board + glowing circular amber diodes + soft warm halo
    led_arr = np.zeros((lh, lw, 3), dtype=np.float32)
    led_arr[:] = (10.0, 12.0, 14.0)  # deep matte black LED PCB board

    # Draw unlit subtle matrix diode dots + bright active glowing amber-orange LED dots
    yy_l, xx_l = np.mgrid[0:lh, 0:lw]
    cell_x = (xx_l % 4) - 1.5
    cell_y = (yy_l % 4) - 1.5
    dist_dot = np.sqrt(cell_x * cell_x + cell_y * cell_y)
    diode_shape = np.clip(1.0 - dist_dot / 1.85, 0.0, 1.0)

    gx_idx = np.clip(xx_l // 4, 0, gw - 1)
    gy_idx = np.clip(yy_l // 4, 0, gh - 1)
    active = grid[gy_idx, gx_idx]

    # Subtle unlit dark-gray diode matrix
    led_arr += diode_shape[:, :, None] * np.array([10.0, 11.0, 12.0])
    # Active vivid glowing amber-orange LED core (hot gold-white center, deep amber edge)
    core = np.power(diode_shape, 0.75) * active
    led_arr[:, :, 0] += core * 255.0
    led_arr[:, :, 1] += core * 156.0
    led_arr[:, :, 2] += core * 28.0

    led_img = Image.fromarray(np.clip(led_arr, 0, 255).astype(np.uint8), "RGB")
    # Subtle warm bloom pass for authentic nighttime LED readability
    glow = led_img.filter(ImageFilter.GaussianBlur(radius=2.2))
    out_led = np.clip(np.array(led_img, dtype=np.float32) + np.array(glow, dtype=np.float32) * 0.45, 0, 255).astype(np.uint8)
    led_final = Image.fromarray(out_led, "RGB")
    dr_l = ImageDraw.Draw(led_final)
    dr_l.rectangle([0, 0, lw - 1, lh - 1], outline=(38, 44, 52), width=3)
    led_final.save(os.path.join(INTERIOR_DIR, "led_route_dalat.png"), format="PNG", optimize=True)
    print("      led_route_dalat.png saved (512x128)")


# ---------------------------------------------------------------------------
# 2. High-Craft Upgraded Livery (2048x2048, Frozen ART_BIBLE Section 4 Atlas)
# ---------------------------------------------------------------------------
def _side_px(zone_name: str, z_m: float, y_m: float) -> tuple[int, int]:
    x0, y0, x1, y1 = UV_ZONES[zone_name]
    px = x0 + ((z_m + BUS_L * 0.5) if zone_name == "LEFT" else (BUS_L * 0.5 - z_m)) * PX_PER_M
    py = y1 - y_m * PX_PER_M
    return int(round(px)), int(round(py))


def _front_px(x_m: float, y_m: float) -> tuple[int, int]:
    x0, y0, x1, y1 = UV_ZONES["FRONT"]
    return int(round(x0 + (BUS_W * 0.5 - x_m) * PX_PER_M)), int(round(y1 - y_m * PX_PER_M))


def _rear_px(x_m: float, y_m: float) -> tuple[int, int]:
    x0, y0, x1, y1 = UV_ZONES["REAR"]
    return int(round(x0 + (x_m + BUS_W * 0.5) * PX_PER_M)), int(round(y1 - y_m * PX_PER_M))


def _roof_px(z_m: float, x_m: float) -> tuple[int, int]:
    x0, y0, x1, y1 = UV_ZONES["ROOF"]
    return int(round(x0 + (z_m + BUS_L * 0.5) * PX_PER_M)), int(round(y0 + (BUS_W * 0.5 - x_m) * PX_PER_M))


def generate_upgraded_liveries() -> None:
    print("[TEX] Generating upgraded high-craft 2048x2048 livery & blueprint template...")
    base_col = (240, 243, 246)
    col_teal_deep = (11, 74, 84)
    col_teal_dark = (14, 96, 108)
    col_teal = (22, 138, 148)
    col_teal_hi = (56, 178, 186)
    col_orange = (234, 90, 24)
    col_orange_hi = (248, 134, 38)
    col_gold = (238, 184, 58)
    col_skirt = (20, 40, 54)
    col_chrome = (208, 216, 224)
    col_seam_dark = (42, 54, 66)
    col_seam_hi = (250, 252, 254)

    liv = Image.new("RGB", (LIVERY_SIZE, LIVERY_SIZE), base_col)
    ld = ImageDraw.Draw(liv)
    B = 10

    for side in ("LEFT", "RIGHT"):
        x0, y0, x1, y1 = UV_ZONES[side]
        ld.rectangle([x0 - B, y0 - B, x1 + B, y1 + B], fill=base_col)

        # Lower deep graphite-navy stone-guard rocker skirt (y = 0.0..0.56m) + silver trim strip
        sy_top = _side_px(side, 0.0, 0.56)[1]
        ld.rectangle([x0 - B, sy_top, x1 + B, y1 + B], fill=col_skirt)
        ld.rectangle([x0 - B, sy_top - 4, x1 + B, sy_top], fill=col_chrome)

        # Upper roof crown accent stripe (y = 3.24..3.58m)
        ry_bot = _side_px(side, 0.0, 3.28)[1]
        ld.rectangle([x0 - B, y0 - B, x1 + B, ry_bot], fill=col_teal_deep)
        ry_gold = _side_px(side, 0.0, 3.23)[1]
        ld.rectangle([x0 - B, ry_bot, x1 + B, ry_gold], fill=col_orange)

        # Dynamic flowing modern VN luxury coach swoop graphics (Sunset Orange + Deep Teal + Gold)
        teal_ribbon = [
            (-6.15, 0.56), (-4.20, 0.68), (-1.10, 1.00), (2.40, 1.44),
            (5.10, 2.02),  (6.15, 2.48),  (6.15, 1.40),  (4.40, 1.04),
            (0.60, 0.70),  (-3.20, 0.54), (-6.15, 0.48),
        ]
        ld.polygon([_side_px(side, z, y) for z, y in teal_ribbon], fill=col_teal)

        teal_fin = [
            (2.80, 1.56), (4.65, 2.18), (6.15, 3.28), (6.15, 2.34), (4.55, 1.66), (2.20, 1.36),
        ]
        ld.polygon([_side_px(side, z, y) for z, y in teal_fin], fill=col_teal_dark)

        orange_wave = [
            (-6.15, 0.94), (-4.20, 1.06), (-1.40, 1.42), (1.80, 1.68),
            (4.80, 1.76),  (6.15, 1.62),  (6.15, 1.16),  (4.40, 1.30),
            (1.40, 1.22),  (-1.80, 0.96), (-4.50, 0.76), (-6.15, 0.68),
        ]
        ld.polygon([_side_px(side, z, y) for z, y in orange_wave], fill=col_orange)

        orange_hi = [
            (-6.15, 1.02), (-3.80, 1.14), (-1.00, 1.50), (2.20, 1.74),
            (5.20, 1.82),  (6.15, 1.68),  (6.15, 1.54),  (4.90, 1.66),
            (1.90, 1.60),  (-1.20, 1.36), (-4.00, 1.00), (-6.15, 0.90),
        ]
        ld.polygon([_side_px(side, z, y) for z, y in orange_hi], fill=col_orange_hi)

        gold_line = [
            (-6.15, 1.15), (-3.50, 1.27), (-0.60, 1.59), (2.60, 1.83), (6.15, 1.89),
            (6.15, 1.82),  (2.60, 1.76),  (-0.60, 1.52), (-3.50, 1.20), (-6.15, 1.08),
        ]
        ld.polygon([_side_px(side, z, y) for z, y in gold_line], fill=col_gold)

        # Dark flush black-ceramic window surround band + chrome lower beltline pinstripe
        win_bg_a = _side_px(side, -4.65 if side == "LEFT" else 5.42, 3.10)
        win_bg_b = _side_px(side, 5.42 if side == "LEFT" else -4.65, 1.74)
        wx0, wy0 = min(win_bg_a[0], win_bg_b[0]), min(win_bg_a[1], win_bg_b[1])
        wx1, wy1 = max(win_bg_a[0], win_bg_b[0]), max(win_bg_a[1], win_bg_b[1])
        ld.rectangle([wx0, wy0, wx1, wy1], fill=(20, 28, 36))
        ld.rectangle([wx0, wy1, wx1, wy1 + 5], fill=col_chrome)

        # Crisp automotive panel seam lines & recessed luggage bay hatches with bevel shadow + highlight!
        bays = ((-2.28, -0.96), (-0.92, 0.38), (0.42, 1.72)) if side == "LEFT" else ((-2.28, -1.02), (0.18, 1.72))
        for z_a, z_b in bays:
            p0 = _side_px(side, z_a, 1.34)
            p1 = _side_px(side, z_b, 0.46)
            rx0, ry0 = min(p0[0], p1[0]), min(p0[1], p1[1])
            rx1, ry1 = max(p0[0], p1[0]), max(p0[1], p1[1])
            # Bevel groove: dark recessed seam + subtle 1px highlight edge
            ld.rectangle([rx0 + 2, ry0 + 2, rx1 - 2, ry1 - 2], outline=(168, 182, 194), width=1)
            ld.rectangle([rx0, ry0, rx1, ry1], outline=col_seam_dark, width=3)
            # Lower latch pocket shadow + chrome handle
            mx = (rx0 + rx1) // 2
            ld.rounded_rectangle([mx - 18, ry1 - 22, mx + 18, ry1 - 6], radius=3, fill=(24, 32, 40), outline=(88, 102, 116), width=1)
            ld.rectangle([mx - 12, ry1 - 16, mx + 12, ry1 - 11], fill=col_chrome)

        # Vertical coach body expansion joints (authentic modern VN 12.2m sleeper coach sheet-metal seams)
        for jz in (-4.18, -2.55, 2.08, 3.68, 5.28):
            ja = _side_px(side, jz, 1.72)
            jb = _side_px(side, jz, 0.40)
            ld.line([ja, jb], fill=(72, 86, 98), width=2)
            ld.line([(ja[0] + 2, ja[1]), (jb[0] + 2, jb[1])], fill=(216, 224, 232), width=1)

        # Side amber marker lamp decals along lower belt
        for mz in (-4.85, -1.60, 1.15, 4.45):
            mc = _side_px(side, mz, 0.66)
            ld.rounded_rectangle([mc[0] - 10, mc[1] - 4, mc[0] + 10, mc[1] + 4], radius=2,
                                 fill=(248, 162, 32), outline=(48, 36, 24), width=1)

        # Original clean geometric VIETBUS 120S emblem plaque (100% IP-clean!)
        brand_font = load_font(34, bold=True)
        sub_font = load_font(17, bold=True)
        tx, ty = _side_px(side, -2.55 if side == "LEFT" else 2.75, 1.70)
        ld.rounded_rectangle([tx - 54, ty - 6, tx + 278, ty + 58], radius=10,
                             fill=(14, 38, 52), outline=col_gold, width=2)
        for ci, ccol in enumerate((col_orange, col_gold, col_teal_hi)):
            ox = tx - 42 + ci * 12
            ld.polygon([(ox, ty + 42), (ox + 9, ty + 42), (ox + 20, ty + 10), (ox + 11, ty + 10)], fill=ccol)
        ld.text((tx + 6, ty - 1), "VIETBUS 120S", fill=(248, 250, 252), font=brand_font)
        ld.text((tx + 8, ty + 35), "SLEEPER EXPRESS", fill=(246, 206, 118), font=sub_font)

        badge_font = load_font(30, bold=True)
        bx, by = _side_px(side, 4.35 if side == "LEFT" else 5.15, 1.66)
        ld.rounded_rectangle([bx - 8, by - 4, bx + 92, by + 38], radius=8,
                             fill=(18, 42, 56), outline=col_gold, width=2)
        ld.text((bx + 6, by), "120S", fill=(248, 250, 252), font=badge_font)

    # --- ROOF PANEL ---
    rx0, ry0, rx1, ry1 = UV_ZONES["ROOF"]
    ld.rectangle([rx0 - B, ry0 - B, rx1 + B, ry1 + B], fill=base_col)
    ld.rectangle([rx0 - B, ry0 - B, rx1 + B, ry0 + 36], fill=col_teal_deep)
    ld.rectangle([rx0 - B, ry1 - 36, rx1 + B, ry1 + B], fill=col_teal_deep)
    ld.rectangle([rx0 + 40, (ry0 + ry1) // 2 - 22, rx1 - 40, (ry0 + ry1) // 2 + 22], fill=col_orange)
    ld.rectangle([rx0 + 40, (ry0 + ry1) // 2 - 27, rx1 - 40, (ry0 + ry1) // 2 - 22], fill=col_gold)
    ld.rectangle([rx0 + 40, (ry0 + ry1) // 2 + 22, rx1 - 40, (ry0 + ry1) // 2 + 27], fill=col_gold)
    for hz in (-2.4, 2.8):
        ha = _roof_px(hz - 0.36, 0.34)
        hb = _roof_px(hz + 0.36, -0.34)
        ld.rectangle([min(ha[0], hb[0]), min(ha[1], hb[1]), max(ha[0], hb[0]), max(ha[1], hb[1])],
                     fill=(226, 232, 238), outline=(108, 122, 136), width=3)

    # --- FRONT FASCIA ---
    fx0, fy0, fx1, fy1 = UV_ZONES["FRONT"]
    ld.rectangle([fx0 - B, fy0 - B, fx1 + B, fy1 + B], fill=base_col)
    brow_y = _front_px(0.0, 3.12)[1]
    ld.rectangle([fx0 - B, fy0 - B, fx1 + B, brow_y], fill=col_teal_deep)
    ld.rectangle([fx0 + 24, brow_y - 16, fx1 - 24, brow_y - 6], fill=col_orange)
    ld.text((fx0 + 80, fy0 + 14), "VIETBUS 120S", fill=(244, 248, 252), font=load_font(22, True))
    # Sculpted modern coach V-fascia below windshield
    f_mask = [
        _front_px(1.25, 1.24), _front_px(0.56, 1.04), _front_px(-0.56, 1.04), _front_px(-1.25, 1.24),
        _front_px(-1.25, 0.62), _front_px(1.25, 0.62),
    ]
    ld.polygon(f_mask, fill=col_teal_dark)
    f_orange = [
        _front_px(1.25, 1.18), _front_px(0.52, 0.96), _front_px(-0.52, 0.96), _front_px(-1.25, 1.18),
        _front_px(-1.25, 1.02), _front_px(-0.50, 0.84), _front_px(0.50, 0.84), _front_px(1.25, 1.02),
    ]
    ld.polygon(f_orange, fill=col_orange)
    bumper_y = _front_px(0.0, 0.60)[1]
    ld.rectangle([fx0 - B, bumper_y, fx1 + B, fy1 + B], fill=col_skirt)
    # Front bumper seam + subtle gold chevron trim
    ld.line([(fx0, bumper_y), (fx1, bumper_y)], fill=col_chrome, width=3)

    # --- REAR PANEL ---
    bx0, by0, bx1, by1 = UV_ZONES["REAR"]
    ld.rectangle([bx0 - B, by0 - B, bx1 + B, by1 + B], fill=base_col)
    r_top_y = _rear_px(0.0, 3.16)[1]
    ld.rectangle([bx0 - B, by0 - B, bx1 + B, r_top_y], fill=col_teal_deep)
    r_mid_a = _rear_px(-1.25, 2.48)[1]
    r_mid_b = _rear_px(1.25, 1.60)[1]
    ld.rectangle([bx0 - B, r_mid_a, bx1 + B, r_mid_b], fill=col_teal)
    r_or_a = _rear_px(-1.25, 1.60)[1]
    r_or_b = _rear_px(1.25, 1.16)[1]
    ld.rectangle([bx0 - B, r_or_a, bx1 + B, r_or_b], fill=col_orange)
    r_bumper = _rear_px(0.0, 0.60)[1]
    ld.rectangle([bx0 - B, r_bumper, bx1 + B, by1 + B], fill=col_skirt)
    ld.line([(bx0, r_bumper), (bx1, r_bumper)], fill=col_chrome, width=3)
    # Rear louvered engine bay panel seams
    ev0 = _rear_px(-0.88, 1.12)
    ev1 = _rear_px(0.88, 0.68)
    ld.rectangle([ev0[0], ev0[1], ev1[0], ev1[1]], fill=(28, 38, 46), outline=(140, 152, 162), width=2)
    for vy in range(ev0[1] + 8, ev1[1] - 4, 8):
        ld.line([(ev0[0] + 10, vy), (ev1[0] - 10, vy)], fill=(68, 80, 92), width=2)
    ld.text((bx0 + 82, by0 + 178), "VIETBUS 120S", fill=(248, 250, 252), font=load_font(26, True))

    # --- ROOF AC POD ---
    ax0, ay0, ax1, ay1 = UV_ZONES["ACPOD"]
    ld.rectangle([ax0 - B, ay0 - B, ax1 + B, ay1 + B], fill=(236, 240, 244))
    ld.rectangle([ax0 + 20, ay0 + 22, ax1 - 20, ay0 + 50], fill=col_teal)
    ld.rectangle([ax0 + 20, ay1 - 50, ax1 - 20, ay1 - 22], fill=col_orange)
    for fx in (ax0 + 95, (ax0 + ax1) // 2, ax1 - 95):
        fy = (ay0 + ay1) // 2
        ld.ellipse([fx - 42, fy - 42, fx + 42, fy + 42], fill=(38, 46, 54), outline=(146, 158, 168), width=3)

    liv.save(os.path.join(LIVERY_DIR, "vn_sleeper_40_default.png"), format="PNG", optimize=True)
    print("      vn_sleeper_40_default.png upgraded (2048x2048)")

    # --- Matching Blueprint Template (frozen zones + crisp community guide) ---
    tpl = Image.new("RGB", (LIVERY_SIZE, LIVERY_SIZE), (232, 237, 242))
    dr = ImageDraw.Draw(tpl)
    for g in range(0, LIVERY_SIZE, 64):
        col = (214, 222, 230) if g % 256 != 0 else (194, 206, 218)
        dr.line([(g, 0), (g, LIVERY_SIZE)], fill=col, width=1)
        dr.line([(0, g), (LIVERY_SIZE, g)], fill=col, width=1)

    font_big = load_font(34, True)
    font_med = load_font(22, True)
    font_sm = load_font(17, False)
    zone_labels = {
        "LEFT":  ("LEFT SIDE (DRIVER SIDE)   <-- FRONT (-Z) | REAR (+Z) -->", (245, 248, 251)),
        "RIGHT": ("RIGHT SIDE (DOOR SIDE)    <-- REAR (+Z) | FRONT (-Z) -->", (245, 248, 251)),
        "ROOF":  ("ROOF PANEL                <-- FRONT (-Z) | REAR (+Z) -->", (242, 247, 248)),
        "FRONT": ("FRONT", (248, 246, 242)),
        "REAR":  ("REAR", (248, 246, 242)),
        "ACPOD": ("ROOF AC POD", (242, 246, 249)),
    }
    for zname, rect in UV_ZONES.items():
        x0, y0, x1, y1 = rect
        label, fill = zone_labels[zname]
        dr.rectangle([x0 - 10, y0 - 10, x1 + 10, y1 + 10], outline=(145, 165, 185), width=2)
        dr.rectangle([x0, y0, x1, y1], fill=fill, outline=(28, 56, 84), width=3)
        dr.text((x0 + 12, y0 + 8), label, fill=(24, 54, 82), font=font_med if zname in ("LEFT", "RIGHT", "ROOF") else font_sm)

    for side in ("LEFT", "RIGHT"):
        p0 = _side_px(side, -4.55 if side == "LEFT" else 5.35, 3.06)
        p1 = _side_px(side, 5.35 if side == "LEFT" else -4.55, 1.80)
        dr.rectangle([min(p0[0], p1[0]), min(p0[1], p1[1]), max(p0[0], p1[0]), max(p0[1], p1[1])],
                     fill=(212, 224, 234), outline=(58, 92, 122), width=2)
        dr.text((min(p0[0], p1[0]) + 18, min(p0[1], p1[1]) + 12), "SIDE WINDOWS (FLUSH GLASS)", fill=(70, 98, 124), font=font_sm)
        bays = ((-2.28, -0.96), (-0.92, 0.38), (0.42, 1.72)) if side == "LEFT" else ((-2.28, -1.02), (0.18, 1.72))
        for z_a, z_b in bays:
            a = _side_px(side, z_a, 1.34)
            b = _side_px(side, z_b, 0.46)
            dr.rectangle([min(a[0], b[0]), min(a[1], b[1]), max(a[0], b[0]), max(a[1], b[1])], outline=(110, 130, 148), width=2)
        for wz in (-3.35, 2.85):
            cx, cy = _side_px(side, wz, 0.51)
            r_px = int(round(0.59 * PX_PER_M))
            dr.pieslice([cx - r_px, cy - r_px, cx + r_px, cy + r_px], 180, 360, fill=(200, 206, 212), outline=(45, 58, 72), width=3)
        if side == "RIGHT":
            for dz_a, dz_b, dlabel in ((-5.45, -4.45, "FRONT DOOR"), (-0.85, 0.05, "MID DOOR")):
                a = _side_px(side, dz_a, 2.94)
                b = _side_px(side, dz_b, 0.36)
                dr.rectangle([min(a[0], b[0]), min(a[1], b[1]), max(a[0], b[0]), max(a[1], b[1])], outline=(180, 72, 28), width=3)
                dr.text((min(a[0], b[0]) + 6, max(a[1], b[1]) - 26), dlabel, fill=(180, 72, 28), font=font_sm)

    wf0, wf1 = _front_px(1.12, 3.12), _front_px(-1.12, 1.44)
    dr.rectangle([min(wf0[0], wf1[0]), min(wf0[1], wf1[1]), max(wf0[0], wf1[0]), max(wf0[1], wf1[1])],
                 fill=(210, 224, 236), outline=(58, 92, 122), width=2)
    dr.text((min(wf0[0], wf1[0]) + 48, min(wf0[1], wf1[1]) + 80), "WINDSHIELD", fill=(60, 88, 114), font=font_med)
    eg0, eg1 = _rear_px(-0.92, 1.38), _rear_px(0.92, 0.58)
    dr.rectangle([eg0[0], eg0[1], eg1[0], eg1[1]], fill=(215, 220, 226), outline=(80, 96, 110), width=2)
    dr.text((eg0[0] + 45, eg0[1] + 42), "ENGINE GRILLE", fill=(70, 84, 98), font=font_sm)

    lx0, ly0, lx1, ly1 = 1560, 1476, 1980, 1977
    dr.rectangle([lx0, ly0, lx1, ly1], fill=(24, 42, 58), outline=(234, 91, 26), width=4)
    dr.text((lx0 + 22, ly0 + 24), "VIETBUS 120S", fill=(255, 255, 255), font=font_big)
    dr.text((lx0 + 22, ly0 + 68), "UNIBODY LIVERY TEMPLATE", fill=(244, 148, 52), font=font_med)
    cy = ly0 + 118
    for line in (
        "Bus ID: vn_sleeper_40 (v0.1.5)",
        "Resolution: 2048 x 2048 PNG",
        "Scale: 140 px / meter (1:1)",
        "Material Slot: livery_body",
        "",
        "HOW TO PAINT:",
        "1. Paint inside solid boxes.",
        "2. Keep ~10px edge bleed.",
        "3. Save as PNG (<=2048px).",
        "4. Load in Garage -> Livery.",
        "",
        "Bus Simulator Viet Nam",
        "Original Community Format",
    ):
        dr.text((lx0 + 22, cy), line, fill=(218, 228, 236), font=font_sm)
        cy += 27
    tpl.save(os.path.join(LIVERY_DIR, "vn_sleeper_40_template.png"), format="PNG", optimize=True)
    print("      vn_sleeper_40_template.png upgraded (2048x2048)")


# ---------------------------------------------------------------------------
# 3. High-Craft Metallic-Bezel Speed/RPM Instrument Cluster Face (%TEMP%)
# ---------------------------------------------------------------------------
def generate_crisp_gauges() -> None:
    gw, gh = 1024, 512
    gimg = Image.new("RGB", (gw, gh), (14, 18, 24))
    gd = ImageDraw.Draw(gimg)
    f_num = load_font(30, True)
    f_lbl = load_font(22, True)

    def draw_dial(cx: int, cy: int, radius: int, max_val: int, step: int, unit: str, red_from: float, green_range=None):
        # Outer brushed silver metallic bezel ring + recessed dial well
        gd.ellipse([cx - radius - 8, cy - radius - 8, cx + radius + 8, cy + radius + 8],
                   fill=(18, 22, 28), outline=(176, 188, 200), width=7)
        gd.ellipse([cx - radius, cy - radius, cx + radius, cy + radius],
                   fill=(12, 16, 22), outline=(66, 80, 94), width=4)
        start_deg, sweep_deg = 135.0, 270.0
        if green_range is not None:
            a0 = start_deg + (green_range[0] / max_val) * sweep_deg
            a1 = start_deg + (green_range[1] / max_val) * sweep_deg
            gd.arc([cx - radius + 22, cy - radius + 22, cx + radius - 22, cy + radius - 22], a0, a1, fill=(44, 200, 118), width=11)
        ra0 = start_deg + (red_from / max_val) * sweep_deg
        gd.arc([cx - radius + 22, cy - radius + 22, cx + radius - 22, cy + radius - 22], ra0, start_deg + sweep_deg, fill=(232, 50, 42), width=11)

        maj_count = max_val // step
        substeps = maj_count * 2
        for i in range(substeps + 1):
            frac = i / substeps
            ang = math.radians(start_deg + frac * sweep_deg)
            is_maj = (i % 2 == 0)
            r_out = radius - 16
            r_in = radius - (42 if is_maj else 28)
            col = (244, 248, 252) if frac * max_val < red_from else (242, 72, 62)
            gd.line([(cx + math.cos(ang) * r_in, cy + math.sin(ang) * r_in),
                     (cx + math.cos(ang) * r_out, cy + math.sin(ang) * r_out)], fill=col, width=5 if is_maj else 2)
            if is_maj:
                val = int(round(frac * max_val))
                tx = cx + math.cos(ang) * (radius - 68)
                ty = cy + math.sin(ang) * (radius - 68)
                txt = str(val)
                bb = gd.textbbox((0, 0), txt, font=f_num)
                gd.text((tx - (bb[2] - bb[0]) * 0.5 - bb[0], ty - (bb[3] - bb[1]) * 0.5 - bb[1]), txt, fill=col, font=f_num)

        bb = gd.textbbox((0, 0), unit, font=f_lbl)
        gd.text((cx - (bb[2] - bb[0]) * 0.5 - bb[0], cy + 72), unit, fill=(196, 214, 230), font=f_lbl)
        gd.ellipse([cx - 18, cy - 18, cx + 18, cy + 18], fill=(32, 40, 48), outline=(186, 198, 210), width=3)

    # Dial centers spaced cleanly outside the 0.100m central LCD window!
    draw_dial(228, 256, 200, 140, 20, "km/h", red_from=100.0)
    draw_dial(796, 256, 200, 30, 5, "x100 RPM", red_from=24.0, green_range=(10.0, 18.0))
    # Dark framed center LCD bay bezel
    gd.rounded_rectangle([438, 72, 586, 440], radius=12, fill=(8, 12, 18), outline=(74, 92, 108), width=4)
    gimg.save(TEMP_GAUGES, format="PNG", optimize=True)
    print(f"      {TEMP_GAUGES} saved (1024x512)")


if __name__ == "__main__":
    if "--only-dash-carbon" in sys.argv:
        generate_calibrated_dash_and_carbon()
        generate_crisp_gauges()
    else:
        generate_interior_textures()
        generate_upgraded_liveries()
        generate_crisp_gauges()
    print("[DONE] Requested v0.1.5 textures generated cleanly.")
