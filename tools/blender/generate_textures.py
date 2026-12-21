#!/usr/bin/env python3
"""Procedural PBR, Livery UV, Icon, Cockpit Gauge, QCVN Sign & Foliage Texture Generator.

Outputs:
  - assets/textures/liveries/vn_sleeper_40_template.png (2048x2048 PNG)
  - assets/textures/liveries/vn_sleeper_40_default.png  (2048x2048 PNG)
  - assets/textures/icon_bsvn_1024.png                  (1024x1024 PNG)
  - assets/textures/world/asphalt_albedo.jpg            (1024x1024 ICC-free baseline JPEG q88)
  - assets/textures/world/asphalt_roughness.png         (512x512 lossless L PNG, 205-235)
  - assets/textures/world/grass_tropical_albedo.jpg     (512x512 ICC-free baseline JPEG q88)
  - assets/textures/world/rock_cliff_albedo.jpg         (512x512 ICC-free baseline JPEG q88)
  - tools/blender/_tex_cache/*.png|*.jpg                (embedded into GLBs, not shipped loose)
"""

import math
import os
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
TEX_DIR = os.path.join(REPO_ROOT, "assets", "textures")
LIVERY_DIR = os.path.join(TEX_DIR, "liveries")
WORLD_DIR = os.path.join(TEX_DIR, "world")
CACHE_DIR = os.path.join(os.path.dirname(__file__), "_tex_cache")

for d in (TEX_DIR, LIVERY_DIR, WORLD_DIR, CACHE_DIR):
    os.makedirs(d, exist_ok=True)


# ---------------------------------------------------------------------------
# Shared Livery UV Atlas Specification (140 px / meter, 2048x2048)
# ---------------------------------------------------------------------------
LIVERY_SIZE = 2048
PX_PER_M = 140.0
BUS_L = 12.18
BUS_W = 2.50
BUS_H = 3.58

# Image pixel rectangles (x0, y0, x1, y1) top-down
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
    """Save ICC-free baseline JPEG (no progressive, subsampling=0)."""
    rgb = img.convert("RGB")
    rgb.save(path, format="JPEG", quality=quality, subsampling=0, optimize=True, progressive=False)


def tileable_value_noise(size: int, period: int, rng: np.random.Generator) -> np.ndarray:
    """Smooth periodic 2D value noise in [0, 1] that tiles seamlessly."""
    grid = rng.random((period, period), dtype=np.float32)
    coords = np.linspace(0.0, period, size, endpoint=False, dtype=np.float32)
    i0 = np.floor(coords).astype(np.int32) % period
    i1 = (i0 + 1) % period
    f = coords - np.floor(coords)
    # Quintic smoothstep
    u = f * f * f * (f * (f * 6.0 - 15.0) + 10.0)
    u_x = u[None, :]
    u_y = u[:, None]
    v00 = grid[i0[:, None], i0[None, :]]
    v10 = grid[i0[:, None], i1[None, :]]
    v01 = grid[i1[:, None], i0[None, :]]
    v11 = grid[i1[:, None], i1[None, :]]
    vx0 = v00 * (1.0 - u_x) + v10 * u_x
    vx1 = v01 * (1.0 - u_x) + v11 * u_x
    return vx0 * (1.0 - u_y) + vx1 * u_y


def tileable_fbm(size: int, periods: list[int], weights: list[float], seed: int) -> np.ndarray:
    rng = np.random.default_rng(seed)
    acc = np.zeros((size, size), dtype=np.float32)
    wsum = 0.0
    for p, w in zip(periods, weights):
        acc += tileable_value_noise(size, p, rng) * w
        wsum += w
    return acc / max(wsum, 1e-6)


def dilate_rgb_alpha(rgba: np.ndarray, iterations: int = 12) -> np.ndarray:
    """Dilate RGB color outward from opaque pixels into alpha=0 pixels to kill mipmap dark halos."""
    out = rgba.copy()
    rgb = out[:, :, :3].astype(np.float32)
    mask = out[:, :, 3] > 20
    for _ in range(iterations):
        if np.all(mask):
            break
        sum_rgb = np.zeros_like(rgb)
        cnt = np.zeros(mask.shape, dtype=np.float32)
        for dy, dx in ((-1, 0), (1, 0), (0, -1), (0, 1), (-1, -1), (-1, 1), (1, -1), (1, 1)):
            sm = np.roll(np.roll(mask, dy, axis=0), dx, axis=1)
            sr = np.roll(np.roll(rgb, dy, axis=0), dx, axis=1)
            sum_rgb += sr * sm[:, :, None]
            cnt += sm.astype(np.float32)
        fill = (~mask) & (cnt > 0.0)
        rgb[fill] = sum_rgb[fill] / cnt[fill, None]
        mask = mask | fill
    out[:, :, :3] = np.clip(rgb, 0, 255).astype(np.uint8)
    return out


# ---------------------------------------------------------------------------
# 1. Seamless World PBR Textures
# ---------------------------------------------------------------------------
def generate_world_textures() -> None:
    print("[TEX] Generating seamless world PBR textures...")

    # 1A. Asphalt Albedo (1024x1024, mean luma ~0.34, NOT pitch black)
    sz = 1024
    rng = np.random.default_rng(101)
    macro = tileable_fbm(sz, [4, 8, 16, 32], [0.35, 0.30, 0.20, 0.15], seed=101)
    fine = tileable_fbm(sz, [64, 128, 256], [0.45, 0.35, 0.20], seed=102)
    speckle = rng.normal(0.0, 1.0, (sz, sz)).astype(np.float32)
    # Slight crushed stone bright specks + dark bitumen pores
    bright_grit = np.clip((speckle - 1.1) * 0.14, 0.0, 0.22)
    dark_pore = np.clip((-speckle - 1.2) * 0.08, 0.0, 0.12)

    # Subtle weathered longitudinal streaks (very gentle so tiling stays clean)
    x_norm = np.linspace(0.0, 2.0 * math.pi, sz, endpoint=False, dtype=np.float32)
    wear = 0.022 * np.sin(2.0 * x_norm)[None, :] + 0.014 * np.cos(4.0 * x_norm + 0.7)[None, :]

    base_luma = 0.335 + (macro - 0.5) * 0.075 + (fine - 0.5) * 0.095 + bright_grit - dark_pore + wear
    base_luma = np.clip(base_luma, 0.20, 0.54)

    # Slight warm mineral tint in sunlit highland asphalt
    warm = tileable_fbm(sz, [8, 24], [0.6, 0.4], seed=103) - 0.5
    r = np.clip((base_luma + warm * 0.018 + 0.005) * 255.0, 0, 255).astype(np.uint8)
    g = np.clip((base_luma + warm * 0.010 + 0.004) * 255.0, 0, 255).astype(np.uint8)
    b = np.clip((base_luma - warm * 0.012 + 0.010) * 255.0, 0, 255).astype(np.uint8)
    asphalt_rgb = np.stack([r, g, b], axis=-1)
    mean_luma = float(np.mean(0.2126 * r + 0.7152 * g + 0.0722 * b) / 255.0)
    save_clean_jpeg(Image.fromarray(asphalt_rgb, "RGB"), os.path.join(WORLD_DIR, "asphalt_albedo.jpg"), quality=88)
    print(f"      asphalt_albedo.jpg saved (1024x1024, mean_luma={mean_luma:.3f})")

    # 1B. Asphalt Roughness (512x512 lossless grayscale PNG, values ~205-235)
    rsz = 512
    rmacro = tileable_fbm(rsz, [4, 12, 32, 96], [0.30, 0.25, 0.25, 0.20], seed=104)
    rnoise = np.random.default_rng(105).uniform(-4.0, 4.0, (rsz, rsz)).astype(np.float32)
    rough = np.clip(208.0 + rmacro * 26.0 + rnoise, 204.0, 236.0).astype(np.uint8)
    Image.fromarray(rough, "L").save(os.path.join(WORLD_DIR, "asphalt_roughness.png"), format="PNG", optimize=True)
    print(f"      asphalt_roughness.png saved (512x512, min={rough.min()}, max={rough.max()}, mean={rough.mean():.1f})")

    # 1C. Tropical Hillside Grass Albedo (512x512 JPEG q88)
    gsz = 512
    g_macro = tileable_fbm(gsz, [4, 8, 16], [0.45, 0.35, 0.20], seed=201)
    g_mid = tileable_fbm(gsz, [32, 64, 128], [0.45, 0.35, 0.20], seed=202)
    g_blade = tileable_fbm(gsz, [96, 192], [0.55, 0.45], seed=203)
    # Blend lush tropical olive-green with sunlit warm yellow-green tips & subtle laterite earth patches
    earth_mask = np.clip((0.28 - g_macro) * 3.0, 0.0, 0.32)
    sun_tip = np.clip((g_blade - 0.48) * 1.4, 0.0, 0.45)

    gr_r = 78.0 + g_macro * 32.0 + g_mid * 24.0 + sun_tip * 42.0 + earth_mask * 55.0
    gr_g = 114.0 + g_macro * 36.0 + g_mid * 30.0 + sun_tip * 34.0 - earth_mask * 22.0
    gr_b = 50.0 + g_macro * 16.0 + g_mid * 12.0 + sun_tip * 8.0 + earth_mask * 6.0
    grass_rgb = np.stack([
        np.clip(gr_r, 38, 178),
        np.clip(gr_g, 64, 200),
        np.clip(gr_b, 28, 115),
    ], axis=-1).astype(np.uint8)
    save_clean_jpeg(Image.fromarray(grass_rgb, "RGB"), os.path.join(WORLD_DIR, "grass_tropical_albedo.jpg"), quality=88)
    print("      grass_tropical_albedo.jpg saved (512x512)")

    # 1D. Highland Rock Cliff Albedo (512x512 JPEG q88, sharp faceted laterite-granite rock cut)
    csz = 512
    y_norm = np.linspace(0.0, 2.0 * math.pi, csz, endpoint=False, dtype=np.float32)[:, None]
    x_norm = np.linspace(0.0, 2.0 * math.pi, csz, endpoint=False, dtype=np.float32)[None, :]
    warp = tileable_fbm(csz, [4, 12, 32], [0.50, 0.30, 0.20], seed=301)
    # Ridged angular rock strata + micro rock cleavage grain
    r1 = 1.0 - np.abs(2.0 * tileable_fbm(csz, [8, 16, 32], [0.45, 0.35, 0.20], seed=305) - 1.0)
    r2 = 1.0 - np.abs(2.0 * tileable_fbm(csz, [32, 64, 128], [0.45, 0.35, 0.20], seed=306) - 1.0)
    strata = np.abs(np.sin(2.0 * y_norm + warp * 4.4))
    strata_fine = np.abs(np.sin(7.0 * y_norm + warp * 6.0 + 0.4 * np.sin(2.0 * x_norm)))
    grain = tileable_fbm(csz, [64, 128, 256], [0.40, 0.35, 0.25], seed=307)
    crevice = np.clip((0.26 - np.minimum(r1, strata_fine)) * 3.0, 0.0, 0.72)
    laterite = tileable_fbm(csz, [4, 12, 24], [0.5, 0.3, 0.2], seed=303)
    moss = np.clip((tileable_fbm(csz, [6, 18, 48], [0.45, 0.35, 0.20], seed=304) - 0.72) * 3.0, 0.0, 0.38)

    # Faceted highland granite-ochre-laterite cliff rock
    shade = 0.74 + r1 * 0.20 + r2 * 0.14 + (grain - 0.5) * 0.22 + strata * 0.10
    rk_r = (118.0 + laterite * 48.0) * shade * (1.0 - crevice * 0.55) * (1.0 - moss * 0.40) + moss * 62.0
    rk_g = (106.0 + laterite * 24.0) * shade * (1.0 - crevice * 0.58) * (1.0 - moss * 0.20) + moss * 88.0
    rk_b = (94.0  + laterite * 4.0)  * shade * (1.0 - crevice * 0.60) * (1.0 - moss * 0.45) + moss * 40.0
    rock_rgb = np.stack([
        np.clip(rk_r, 34, 208),
        np.clip(rk_g, 30, 192),
        np.clip(rk_b, 26, 174),
    ], axis=-1).astype(np.uint8)
    save_clean_jpeg(Image.fromarray(rock_rgb, "RGB"), os.path.join(WORLD_DIR, "rock_cliff_albedo.jpg"), quality=88)
    print("      rock_cliff_albedo.jpg saved (512x512)")


# ---------------------------------------------------------------------------
# 2. Custom Livery UV Template + Default Original VN Sleeper Colorway
# ---------------------------------------------------------------------------
def _side_px(zone_name: str, z_m: float, y_m: float) -> tuple[int, int]:
    """Map Godot (z, y) in meters into pixel (x, y) of LEFT or RIGHT UV zone."""
    x0, y0, x1, y1 = UV_ZONES[zone_name]
    if zone_name == "LEFT":
        px = x0 + (z_m + BUS_L * 0.5) * PX_PER_M
    else:
        px = x0 + (BUS_L * 0.5 - z_m) * PX_PER_M
    py = y1 - y_m * PX_PER_M
    return int(round(px)), int(round(py))


def _front_px(x_m: float, y_m: float) -> tuple[int, int]:
    x0, y0, x1, y1 = UV_ZONES["FRONT"]
    px = x0 + (BUS_W * 0.5 - x_m) * PX_PER_M
    py = y1 - y_m * PX_PER_M
    return int(round(px)), int(round(py))


def _rear_px(x_m: float, y_m: float) -> tuple[int, int]:
    x0, y0, x1, y1 = UV_ZONES["REAR"]
    px = x0 + (x_m + BUS_W * 0.5) * PX_PER_M
    py = y1 - y_m * PX_PER_M
    return int(round(px)), int(round(py))


def _roof_px(z_m: float, x_m: float) -> tuple[int, int]:
    x0, y0, x1, y1 = UV_ZONES["ROOF"]
    px = x0 + (z_m + BUS_L * 0.5) * PX_PER_M
    py = y0 + (BUS_W * 0.5 - x_m) * PX_PER_M
    return int(round(px)), int(round(py))


def generate_livery_textures() -> None:
    print("[TEX] Generating 2048x2048 custom livery template & default colorway...")

    # --- 2A. UV TEMPLATE PNG ---
    tpl = Image.new("RGB", (LIVERY_SIZE, LIVERY_SIZE), (232, 237, 242))
    dr = ImageDraw.Draw(tpl)

    # Subtle 64px UV grid
    for g in range(0, LIVERY_SIZE, 64):
        col = (214, 222, 230) if g % 256 != 0 else (194, 206, 218)
        dr.line([(g, 0), (g, LIVERY_SIZE)], fill=col, width=1)
        dr.line([(0, g), (LIVERY_SIZE, g)], fill=col, width=1)

    font_big = load_font(34, bold=True)
    font_med = load_font(22, bold=True)
    font_sm = load_font(17, bold=False)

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
        # Bleed margin frame (12px)
        dr.rectangle([x0 - 10, y0 - 10, x1 + 10, y1 + 10], outline=(145, 165, 185), width=2)
        dr.rectangle([x0, y0, x1, y1], fill=fill, outline=(28, 56, 84), width=3)
        dr.text((x0 + 12, y0 + 8), label, fill=(24, 54, 82), font=font_med if zname in ("LEFT", "RIGHT", "ROOF") else font_sm)

    # Draw architectural guide outlines on LEFT and RIGHT sides (windows, wheel arches, luggage bays, doors)
    for side in ("LEFT", "RIGHT"):
        # Side panoramic window band (y=1.82..3.06, z=-4.55..+5.35)
        p0 = _side_px(side, -4.55 if side == "LEFT" else 5.35, 3.06)
        p1 = _side_px(side, 5.35 if side == "LEFT" else -4.55, 1.82)
        dr.rectangle([min(p0[0], p1[0]), min(p0[1], p1[1]), max(p0[0], p1[0]), max(p0[1], p1[1])],
                     fill=(212, 224, 234), outline=(58, 92, 122), width=2)
        dr.text((min(p0[0], p1[0]) + 18, min(p0[1], p1[1]) + 12), "SIDE WINDOWS (GLASS)", fill=(70, 98, 124), font=font_sm)

        # Lower luggage bay hatches (LEFT: 3 full bays; RIGHT: 2 bays flanking mid door at z=-0.40)
        bays = ((-2.20, -0.95), (-0.90, 0.35), (0.40, 1.65)) if side == "LEFT" else ((-2.20, -1.00), (0.18, 1.65))
        for z_a, z_b in bays:
            a = _side_px(side, z_a, 1.32)
            b = _side_px(side, z_b, 0.48)
            dr.rectangle([min(a[0], b[0]), min(a[1], b[1]), max(a[0], b[0]), max(a[1], b[1])],
                         outline=(110, 130, 148), width=2)

        # Wheel arches (front z=-3.35, rear z=+2.85, r=0.60)
        for wz in (-3.35, 2.85):
            cx, cy = _side_px(side, wz, 0.51)
            r_px = int(round(0.60 * PX_PER_M))
            dr.pieslice([cx - r_px, cy - r_px, cx + r_px, cy + r_px], 180, 360, fill=(200, 206, 212), outline=(45, 58, 72), width=3)

        # Door guides on RIGHT side
        if side == "RIGHT":
            for dz_a, dz_b, dlabel in ((-5.45, -4.45, "FRONT DOOR"), (-0.85, 0.05, "MID DOOR")):
                a = _side_px(side, dz_a, 2.75)
                b = _side_px(side, dz_b, 0.32)
                dr.rectangle([min(a[0], b[0]), min(a[1], b[1]), max(a[0], b[0]), max(a[1], b[1])],
                             outline=(180, 72, 28), width=3)
                dr.text((min(a[0], b[0]) + 6, max(a[1], b[1]) - 26), dlabel, fill=(180, 72, 28), font=font_sm)

    # Front windshield & headlamp guides
    wf0 = _front_px(1.12, 3.12)
    wf1 = _front_px(-1.12, 1.38)
    dr.rectangle([min(wf0[0], wf1[0]), min(wf0[1], wf1[1]), max(wf0[0], wf1[0]), max(wf0[1], wf1[1])],
                 fill=(210, 224, 236), outline=(58, 92, 122), width=2)
    dr.text((min(wf0[0], wf1[0]) + 48, min(wf0[1], wf1[1]) + 80), "WINDSHIELD", fill=(60, 88, 114), font=font_med)
    for hx in (-0.92, 0.92):
        hc = _front_px(hx, 0.95)
        dr.rectangle([hc[0] - 28, hc[1] - 14, hc[0] + 28, hc[1] + 14], outline=(200, 90, 20), width=2)

    # Rear engine vents & tail lights guides
    eg0 = _rear_px(-0.98, 1.45)
    eg1 = _rear_px(0.98, 0.55)
    dr.rectangle([eg0[0], eg0[1], eg1[0], eg1[1]], fill=(215, 220, 226), outline=(80, 96, 110), width=2)
    dr.text((eg0[0] + 45, eg0[1] + 42), "ENGINE GRILLE", fill=(70, 84, 98), font=font_sm)

    # Legend card bottom right
    lx0, ly0, lx1, ly1 = 1560, 1476, 1980, 1977
    dr.rectangle([lx0, ly0, lx1, ly1], fill=(24, 42, 58), outline=(234, 91, 26), width=4)
    dr.text((lx0 + 22, ly0 + 24), "VIETBUS 120S", fill=(255, 255, 255), font=font_big)
    dr.text((lx0 + 22, ly0 + 68), "CUSTOM LIVERY UV TEMPLATE", fill=(244, 148, 52), font=font_med)
    legend_lines = [
        "Bus ID: vn_sleeper_40",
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
    ]
    cy = ly0 + 118
    for line in legend_lines:
        dr.text((lx0 + 22, cy), line, fill=(218, 228, 236), font=font_sm)
        cy += 27

    tpl.save(os.path.join(LIVERY_DIR, "vn_sleeper_40_template.png"), format="PNG", optimize=True)
    print("      vn_sleeper_40_template.png saved (2048x2048)")

    # --- 2B. DEFAULT ORIGINAL COLORWAY (White / Sunset Orange / Deep Teal) ---
    # Base pearl-white automotive paint (luminance ~0.92 so sunlit speculars do not clip!)
    base_col = (238, 241, 244)
    col_teal_dark = (14, 92, 102)
    col_teal = (22, 134, 144)
    col_teal_light = (52, 174, 180)
    col_orange = (232, 92, 26)
    col_orange_hi = (246, 132, 38)
    col_gold = (234, 178, 54)
    col_skirt = (22, 46, 62)
    col_seam = (182, 190, 198)

    liv = Image.new("RGB", (LIVERY_SIZE, LIVERY_SIZE), base_col)
    ld = ImageDraw.Draw(liv)

    # Paint both LEFT and RIGHT sides with matching non-mirrored dynamic Vietnam coach graphics
    B = 10
    for side in ("LEFT", "RIGHT"):
        x0, y0, x1, y1 = UV_ZONES[side]
        ld.rectangle([x0 - B, y0 - B, x1 + B, y1 + B], fill=base_col)

        # Lower deep navy-teal rocker skirt (y = 0.0 .. 0.62m)
        sy_top = _side_px(side, 0.0, 0.62)[1]
        ld.rectangle([x0 - B, sy_top, x1 + B, y1 + B], fill=col_skirt)

        # Subtle metallic roof crown accent stripe (y = 3.22 .. 3.58m)
        ry_bot = _side_px(side, 0.0, 3.28)[1]
        ld.rectangle([x0 - B, y0 - B, x1 + B, ry_bot], fill=col_teal_dark)
        ry_gold = _side_px(side, 0.0, 3.22)[1]
        ld.rectangle([x0 - B, ry_bot, x1 + B, ry_gold], fill=col_orange)

        # Dynamic sweeping Sunset Orange + Deep Teal speed ribbons along body flanks!
        teal_ribbon = [
            (-6.15, 0.62), (-4.40, 0.72), (-1.20, 1.02), (2.40, 1.44),
            (5.10, 1.98),  (6.15, 2.40),  (6.15, 1.42),  (4.40, 1.05),
            (0.60, 0.72),  (-3.20, 0.56), (-6.15, 0.50),
        ]
        ld.polygon([_side_px(side, z, y) for z, y in teal_ribbon], fill=col_teal)

        # Brighter upper teal swoop near rear fin
        teal_fin = [
            (2.80, 1.56), (4.70, 2.15), (6.15, 3.28), (6.15, 2.34), (4.60, 1.68), (2.20, 1.36),
        ]
        ld.polygon([_side_px(side, z, y) for z, y in teal_fin], fill=col_teal_dark)

        # Signature Sunset Orange primary wave stripe sweeping nose -> rear flank
        orange_wave = [
            (-6.15, 0.96), (-4.20, 1.08), (-1.40, 1.42), (1.80, 1.68),
            (4.80, 1.76),  (6.15, 1.62),  (6.15, 1.18),  (4.40, 1.32),
            (1.40, 1.24),  (-1.80, 0.98), (-4.50, 0.78), (-6.15, 0.70),
        ]
        ld.polygon([_side_px(side, z, y) for z, y in orange_wave], fill=col_orange)

        # Warm amber-orange highlight crest
        orange_hi = [
            (-6.15, 1.04), (-3.80, 1.16), (-1.00, 1.50), (2.20, 1.74),
            (5.20, 1.82),  (6.15, 1.68),  (6.15, 1.56),  (4.90, 1.66),
            (1.90, 1.60),  (-1.20, 1.36), (-4.00, 1.02), (-6.15, 0.92),
        ]
        ld.polygon([_side_px(side, z, y) for z, y in orange_hi], fill=col_orange_hi)

        # Crisp gold pin-stripe accent separating orange & white
        gold_line = [
            (-6.15, 1.16), (-3.50, 1.28), (-0.60, 1.60), (2.60, 1.84), (6.15, 1.90),
            (6.15, 1.82),  (2.60, 1.76),  (-0.60, 1.52), (-3.50, 1.20), (-6.15, 1.08),
        ]
        ld.polygon([_side_px(side, z, y) for z, y in gold_line], fill=col_gold)

        # Dark tinted window-frame surround paint band (sleek modern coach flush glass look)
        win_bg_a = _side_px(side, -4.65 if side == "LEFT" else 5.45, 3.12)
        win_bg_b = _side_px(side, 5.45 if side == "LEFT" else -4.65, 1.76)
        ld.rectangle([min(win_bg_a[0], win_bg_b[0]), min(win_bg_a[1], win_bg_b[1]),
                      max(win_bg_a[0], win_bg_b[0]), max(win_bg_a[1], win_bg_b[1])],
                     fill=(26, 36, 46))

        # Subtle painted luggage bay hatch panel lines & recessed handles (matching door clearance!)
        bays = ((-2.22, -0.94), (-0.90, 0.36), (0.40, 1.66)) if side == "LEFT" else ((-2.22, -1.00), (0.18, 1.66))
        for z_a, z_b in bays:
            p0 = _side_px(side, z_a, 1.26)
            p1 = _side_px(side, z_b, 0.48)
            rx0, ry0 = min(p0[0], p1[0]), min(p0[1], p1[1])
            rx1, ry1 = max(p0[0], p1[0]), max(p0[1], p1[1])
            ld.rectangle([rx0, ry0, rx1, ry1], outline=(52, 68, 80), width=3)
            mx = (rx0 + rx1) // 2
            ld.rectangle([mx - 14, ry1 - 18, mx + 14, ry1 - 8], fill=(32, 42, 50))

        # Original non-trademarked brand plaque cleanly centered on clean flank band above luggage bays
        brand_font = load_font(34, bold=True)
        sub_font = load_font(17, bold=True)
        if side == "LEFT":
            tx, ty = _side_px(side, -2.55, 1.72)
        else:
            tx, ty = _side_px(side, 2.75, 1.72)
        # Clean dark-teal rounded pill plate so text pops with crisp contrast & zero line clash!
        ld.rounded_rectangle([tx - 54, ty - 6, tx + 278, ty + 58], radius=10, fill=(16, 44, 58), outline=col_gold, width=2)
        for ci, ccol in enumerate((col_orange, col_gold, col_teal_light)):
            ox = tx - 42 + ci * 12
            ld.polygon([(ox, ty + 42), (ox + 9, ty + 42), (ox + 20, ty + 10), (ox + 11, ty + 10)], fill=ccol)
        ld.text((tx + 6, ty - 1), "VIETBUS 120S", fill=(248, 250, 252), font=brand_font)
        ld.text((tx + 8, ty + 35), "SLEEPER EXPRESS", fill=(246, 206, 118), font=sub_font)

        # Clean rear coach class number badge "120S" near rear quarter
        badge_font = load_font(30, bold=True)
        bx, by = _side_px(side, 4.35 if side == "LEFT" else 5.15, 1.68)
        ld.rounded_rectangle([bx - 8, by - 4, bx + 92, by + 38], radius=8, fill=(20, 44, 58), outline=col_gold, width=2)
        ld.text((bx + 6, by), "120S", fill=(248, 250, 252), font=badge_font)

    # --- ROOF PANEL ---
    rx0, ry0, rx1, ry1 = UV_ZONES["ROOF"]
    ld.rectangle([rx0 - B, ry0 - B, rx1 + B, ry1 + B], fill=base_col)
    ld.rectangle([rx0 - B, ry0 - B, rx1 + B, ry0 + 36], fill=col_teal_dark)
    ld.rectangle([rx0 - B, ry1 - 36, rx1 + B, ry1 + B], fill=col_teal_dark)
    ld.rectangle([rx0 + 40, (ry0 + ry1) // 2 - 22, rx1 - 40, (ry0 + ry1) // 2 + 22], fill=col_orange)
    ld.rectangle([rx0 + 40, (ry0 + ry1) // 2 - 28, rx1 - 40, (ry0 + ry1) // 2 - 22], fill=col_gold)
    ld.rectangle([rx0 + 40, (ry0 + ry1) // 2 + 22, rx1 - 40, (ry0 + ry1) // 2 + 28], fill=col_gold)
    # Emergency roof hatch outlines
    for hz in (-1.6, 2.2):
        ha = _roof_px(hz - 0.38, 0.36)
        hb = _roof_px(hz + 0.38, -0.36)
        ld.rectangle([min(ha[0], hb[0]), min(ha[1], hb[1]), max(ha[0], hb[0]), max(ha[1], hb[1])],
                     fill=(224, 230, 236), outline=(120, 134, 148), width=3)

    # --- FRONT FASCIA ---
    fx0, fy0, fx1, fy1 = UV_ZONES["FRONT"]
    ld.rectangle([fx0 - 16, fy0 - 16, fx1 + 16, fy1 + 16], fill=base_col)
    # Upper teal destination brow above windshield (y = 3.12..3.58)
    brow_y = _front_px(0.0, 3.12)[1]
    ld.rectangle([fx0 - 16, fy0 - 16, fx1 + 16, brow_y], fill=col_teal_dark)
    # Glowing amber-orange roof brow accent bar
    ld.rectangle([fx0 + 28, brow_y - 16, fx1 - 28, brow_y - 6], fill=col_orange)
    # Front fascia V-grille teal & orange aerodynamic mask below windshield (y = 0.55..1.35)
    f_mask = [
        _front_px(1.25, 1.24), _front_px(0.58, 1.02), _front_px(-0.58, 1.02), _front_px(-1.25, 1.24),
        _front_px(-1.25, 0.62), _front_px(1.25, 0.62),
    ]
    ld.polygon(f_mask, fill=col_teal_dark)
    # Orange sweeping V-chevron across nose
    f_orange = [
        _front_px(1.25, 1.16), _front_px(0.52, 0.94), _front_px(-0.52, 0.94), _front_px(-1.25, 1.16),
        _front_px(-1.25, 0.96), _front_px(-0.48, 0.78), _front_px(0.48, 0.78), _front_px(1.25, 0.96),
    ]
    ld.polygon(f_orange, fill=col_orange)
    # Lower dark bumper skirt
    bumper_y = _front_px(0.0, 0.62)[1]
    ld.rectangle([fx0 - 16, bumper_y, fx1 + 16, fy1 + 16], fill=col_skirt)
    # Original geometric nose badge (no real-world brand!)
    ncx, ncy = _front_px(0.0, 1.14)
    ld.polygon([(ncx, ncy - 18), (ncx + 28, ncy), (ncx, ncy + 18), (ncx - 28, ncy)], fill=col_gold, outline=(248, 250, 252), width=2)
    ld.polygon([(ncx, ncy - 10), (ncx + 15, ncy), (ncx, ncy + 10), (ncx - 15, ncy)], fill=col_teal_dark)
    # Front brow clean lettering
    brow_font = load_font(22, bold=True)
    ld.text((fx0 + 78, fy0 + 16), "VIETBUS 120S", fill=(244, 248, 252), font=brow_font)

    # --- REAR PANEL ---
    bx0, by0, bx1, by1 = UV_ZONES["REAR"]
    ld.rectangle([bx0 - 16, by0 - 16, bx1 + 16, by1 + 16], fill=base_col)
    r_top_y = _rear_px(0.0, 3.15)[1]
    ld.rectangle([bx0 - 16, by0 - 16, bx1 + 16, r_top_y], fill=col_teal_dark)
    # Rear upper swoop matching side fin
    r_mid_a = _rear_px(-1.25, 2.48)[1]
    r_mid_b = _rear_px(1.25, 1.62)[1]
    ld.rectangle([bx0 - 16, r_mid_a, bx1 + 16, r_mid_b], fill=col_teal)
    r_or_a = _rear_px(-1.25, 1.62)[1]
    r_or_b = _rear_px(1.25, 1.18)[1]
    ld.rectangle([bx0 - 16, r_or_a, bx1 + 16, r_or_b], fill=col_orange)
    r_bumper = _rear_px(0.0, 0.62)[1]
    ld.rectangle([bx0 - 16, r_bumper, bx1 + 16, by1 + 16], fill=col_skirt)
    # Rear louvered engine deck vents (painted shading + louvers)
    ev0 = _rear_px(-0.88, 1.12)
    ev1 = _rear_px(0.88, 0.68)
    ld.rectangle([ev0[0], ev0[1], ev1[0], ev1[1]], fill=(32, 42, 50), outline=(140, 152, 162), width=2)
    for vy in range(ev0[1] + 8, ev1[1] - 4, 8):
        ld.line([(ev0[0] + 10, vy), (ev1[0] - 10, vy)], fill=(68, 80, 92), width=2)
    # Clean rear nameplate & VN-style original yellow commercial plate placeholder ("51B-120.40")
    ld.text((bx0 + 82, by0 + 178), "VIETBUS 120S", fill=(248, 250, 252), font=load_font(26, bold=True))
    pl_c = _rear_px(0.0, 0.48)
    ld.rounded_rectangle([pl_c[0] - 46, pl_c[1] - 16, pl_c[0] + 46, pl_c[1] + 16], radius=4, fill=(242, 198, 42), outline=(24, 24, 24), width=2)
    ld.text((pl_c[0] - 38, pl_c[1] - 11), "51B-12040", fill=(20, 20, 24), font=load_font(15, bold=True))

    # --- ROOF AC POD ---
    ax0, ay0, ax1, ay1 = UV_ZONES["ACPOD"]
    ld.rectangle([ax0 - 16, ay0 - 16, ax1 + 16, ay1 + 16], fill=(232, 236, 240))
    ld.rectangle([ax0 + 20, ay0 + 24, ax1 - 20, ay0 + 54], fill=col_teal)
    ld.rectangle([ax0 + 20, ay1 - 54, ax1 - 20, ay1 - 24], fill=col_orange)
    # Condenser fan grille vents
    for fx in (ax0 + 95, (ax0 + ax1) // 2, ax1 - 95):
        fy = (ay0 + ay1) // 2
        ld.ellipse([fx - 42, fy - 42, fx + 42, fy + 42], fill=(42, 52, 60), outline=(140, 150, 160), width=3)

    liv.save(os.path.join(LIVERY_DIR, "vn_sleeper_40_default.png"), format="PNG", optimize=True)
    print("      vn_sleeper_40_default.png saved (2048x2048)")


# ---------------------------------------------------------------------------
# 3. Stylized App Icon (1024x1024 PNG, supersampled from 2048x2048)
# ---------------------------------------------------------------------------
def generate_app_icon() -> None:
    print("[TEX] Generating 1024x1024 stylized App Icon...")
    S = 2048
    img = Image.new("RGB", (S, S), (12, 58, 72))
    arr = np.zeros((S, S, 3), dtype=np.float32)

    # Rich tropical teal-to-amber highland sunset sky gradient
    yy = np.linspace(0.0, 1.0, S, dtype=np.float32)[:, None]
    xx = np.linspace(0.0, 1.0, S, dtype=np.float32)[None, :]
    # Radial warm sun glow positioned upper-right behind coach silhouette
    dist = np.sqrt((xx - 0.72) ** 2 + (yy - 0.34) ** 2)
    sun_glow = np.exp(-dist * dist * 5.2)

    # Sky vertical gradient: deep tropical teal top -> turquoise mid -> golden amber horizon -> deep asphalt navy bottom
    top_c = np.array([10.0, 62.0, 78.0])
    mid_c = np.array([22.0, 128.0, 134.0])
    hor_c = np.array([242.0, 146.0, 56.0])
    t1 = np.clip(yy / 0.52, 0.0, 1.0)[:, :, None]
    t2 = np.clip((yy - 0.38) / 0.30, 0.0, 1.0)[:, :, None]
    sky = top_c * (1.0 - t1) + mid_c * t1
    sky = sky * (1.0 - t2) + hor_c * t2
    sky = sky + sun_glow[:, :, None] * np.array([64.0, 48.0, 12.0])
    arr[:] = np.clip(sky, 0, 255)

    img = Image.fromarray(arr.astype(np.uint8), "RGB")
    dr = ImageDraw.Draw(img)

    # Sun disc
    dr.ellipse([1250, 420, 1690, 860], fill=(255, 224, 138))

    # Distant Vietnam highland mountain pass ridges (layered atmospheric teal-indigo)
    dr.polygon([(0, 1180), (240, 910), (540, 1020), (880, 760), (1240, 980), (1620, 810), (2048, 990), (2048, 1500), (0, 1500)],
               fill=(18, 86, 96))
    dr.polygon([(0, 1260), (360, 1040), (740, 1170), (1180, 960), (1560, 1120), (2048, 970), (2048, 1620), (0, 1620)],
               fill=(14, 62, 74))

    # Curved sweeping Vietnam highway asphalt ribbon in lower third
    dr.polygon([(0, 1430), (2048, 1280), (2048, 2048), (0, 2048)], fill=(28, 36, 46))
    dr.polygon([(0, 1520), (2048, 1350), (2048, 2048), (0, 2048)], fill=(38, 46, 56))
    # Perspective golden dashed road lane markings
    dr.polygon([(140, 1980), (390, 1890), (450, 1920), (200, 2020)], fill=(244, 196, 62))
    dr.polygon([(580, 1815), (790, 1745), (840, 1768), (630, 1842)], fill=(244, 196, 62))

    # Soft ground contact shadow beneath coach
    dr.polygon([(210, 1665), (1260, 1775), (1865, 1520), (1680, 1450), (310, 1560)], fill=(14, 20, 28))

    # --- BOLD MODERN VN SLEEPER COACH FRONT-3/4 SILHOUETTE ---
    # Tires & dark wheel arches
    # Front-left tire
    dr.rounded_rectangle([395, 1465, 540, 1695], radius=48, fill=(20, 24, 30))
    # Front-right tire
    dr.rounded_rectangle([1215, 1530, 1365, 1760], radius=54, fill=(18, 22, 28))
    dr.ellipse([1255, 1575, 1350, 1720], fill=(162, 174, 186), outline=(56, 66, 76), width=10)
    # Rear-right tire
    dr.rounded_rectangle([1560, 1425, 1695, 1615], radius=44, fill=(18, 22, 28))
    dr.ellipse([1590, 1455, 1675, 1585], fill=(146, 158, 170), outline=(52, 62, 72), width=8)

    # Rooftop AC Pod (aligned smoothly parallel to coach roofline perspective!)
    dr.polygon([(780, 470), (1495, 675), (1475, 745), (755, 550)], fill=(230, 236, 242), outline=(14, 72, 82), width=8)
    dr.polygon([(798, 494), (1476, 690), (1468, 718), (786, 524)], fill=(234, 94, 26))

    # Right Side Flank of Coach (perspective receding to upper-right)
    dr.polygon([
        (1140, 540), (1825, 775), (1845, 1455), (1185, 1685),
    ], fill=(224, 230, 236))
    # Right side teal & sunset-orange swoop graphics
    dr.polygon([
        (1180, 1290), (1840, 1140), (1845, 1455), (1185, 1685),
    ], fill=(18, 108, 118))
    dr.polygon([
        (1180, 1250), (1840, 1075), (1842, 1225), (1182, 1445),
    ], fill=(234, 94, 26))
    dr.polygon([
        (1180, 1220), (1840, 1048), (1840, 1082), (1180, 1258),
    ], fill=(246, 192, 62))
    # Right side panoramic tinted sleeper windows
    dr.polygon([
        (1225, 695), (1795, 868), (1802, 1110), (1232, 1215),
    ], fill=(22, 46, 60))
    for t in (0.22, 0.46, 0.72):
        x_top = int(1225 + (1795 - 1225) * t)
        y_top = int(695 + (868 - 695) * t)
        x_bot = int(1232 + (1802 - 1232) * t)
        y_bot = int(1215 + (1110 - 1215) * t)
        dr.line([(x_top, y_top), (x_bot, y_bot)], fill=(12, 26, 36), width=12)
    dr.polygon([(1255, 740), (1765, 895), (1768, 965), (1258, 845)], fill=(48, 116, 128))

    # Front Sculpted Aerodynamic Shell (smooth rounded roof corners & tapered brow!)
    dr.polygon([
        (460, 495), (1115, 530), (1185, 585), (1210, 665), (1205, 1665),
        (1160, 1692), (378, 1565), (342, 1525), (340, 645), (375, 555),
    ], fill=(242, 245, 248))

    # Upper teal aerodynamic roof brow (curved)
    dr.polygon([
        (460, 495), (1115, 530), (1180, 582), (1195, 646), (355, 616), (378, 552),
    ], fill=(14, 92, 102))
    # Orange brow accent bar
    dr.polygon([(465, 588), (1095, 616), (1105, 640), (455, 612)], fill=(238, 102, 28))

    # Wide 1-Piece Panoramic Tinted Windshield
    dr.polygon([
        (385, 655), (1160, 682), (1168, 1205), (372, 1142),
    ], fill=(18, 42, 56))
    # Crisp diagonal glass sky highlight reflection
    dr.polygon([(435, 682), (760, 694), (565, 1125), (402, 1112)], fill=(46, 108, 120))
    dr.polygon([(830, 698), (935, 702), (745, 1142), (650, 1134)], fill=(34, 82, 94))
    # Stylized wipers on bottom windshield
    dr.line([(720, 1140), (485, 1040)], fill=(16, 22, 28), width=14)
    dr.line([(780, 1148), (1055, 1068)], fill=(16, 22, 28), width=14)

    # Swan-neck long bus mirrors extending dramatically from front corners!
    # Left mirror arm & housing
    dr.line([(365, 765), (235, 725), (218, 810)], fill=(22, 30, 38), width=22)
    dr.rounded_rectangle([176, 795, 256, 1020], radius=24, fill=(22, 34, 44), outline=(232, 92, 26), width=8)
    # Right mirror arm & housing
    dr.line([(1185, 785), (1325, 760), (1345, 845)], fill=(22, 30, 38), width=22)
    dr.rounded_rectangle([1306, 835, 1392, 1075], radius=24, fill=(22, 34, 44), outline=(232, 92, 26), width=8)

    # Sculpted Front Nose Fascia (Teal V-mask + Sunset Orange chevron + LED headlamps)
    dr.polygon([
        (356, 1205), (1196, 1265), (1200, 1520), (350, 1418),
    ], fill=(16, 96, 106))
    dr.polygon([
        (356, 1235), (620, 1335), (935, 1358), (1196, 1295),
        (1198, 1380), (925, 1445), (610, 1420), (352, 1320),
    ], fill=(236, 94, 26))
    # Original diamond geometric emblem on nose center
    dr.polygon([(775, 1260), (835, 1315), (775, 1370), (715, 1315)], fill=(246, 192, 62), outline=(248, 250, 252), width=8)
    dr.polygon([(775, 1284), (808, 1315), (775, 1346), (742, 1315)], fill=(14, 88, 98))

    # Lower bumper skirt + air intake grille
    dr.polygon([(345, 1415), (1205, 1520), (1205, 1685), (345, 1555)], fill=(22, 38, 50))
    dr.polygon([(555, 1480), (1005, 1538), (995, 1615), (565, 1555)], fill=(14, 22, 30))

    # Glowing Xenon LED Headlamps (crisp modern angular DRL signature!)
    # Left headlamp
    dr.polygon([(390, 1355), (545, 1395), (530, 1465), (382, 1422)], fill=(255, 250, 224))
    dr.polygon([(405, 1372), (530, 1405), (522, 1442), (398, 1408)], fill=(255, 255, 255))
    # Right headlamp
    dr.polygon([(1010, 1442), (1170, 1445), (1172, 1518), (1022, 1512)], fill=(255, 250, 224))
    dr.polygon([(1024, 1458), (1156, 1462), (1158, 1498), (1032, 1494)], fill=(255, 255, 255))

    # Subtle outer vignette frame accent (clean full-bleed for iOS/Android icon masking)
    icon_1024 = img.resize((1024, 1024), Image.Resampling.LANCZOS)
    icon_1024.save(os.path.join(TEX_DIR, "icon_bsvn_1024.png"), format="PNG", optimize=True)
    print("      icon_bsvn_1024.png saved (1024x1024)")


# ---------------------------------------------------------------------------
# 4. Embedded Cache Textures (Cockpit Gauges, QCVN Signs, Palm Frond & Bark)
# ---------------------------------------------------------------------------
def generate_cache_textures() -> None:
    print("[TEX] Generating embedded cockpit gauge, QCVN sign, and palm foliage textures...")

    # --- 4A. Cockpit Gauge Cluster Face (1024x512 PNG, white-on-dark readable day & night) ---
    gw, gh = 1024, 512
    gimg = Image.new("RGB", (gw, gh), (18, 22, 28))
    gd = ImageDraw.Draw(gimg)

    f_num = load_font(30, bold=True)
    f_lbl = load_font(22, bold=True)

    def draw_dial(cx: int, cy: int, radius: int, max_val: int, step: int, unit: str, red_from: float, green_range=None):
        gd.ellipse([cx - radius, cy - radius, cx + radius, cy + radius], fill=(14, 18, 24), outline=(140, 154, 168), width=6)
        gd.ellipse([cx - radius + 10, cy - radius + 10, cx + radius - 10, cy + radius - 10], outline=(48, 62, 74), width=3)
        start_deg = 135.0
        sweep_deg = 270.0
        # Optional green eco arc (for RPM)
        if green_range is not None:
            a0 = start_deg + (green_range[0] / max_val) * sweep_deg
            a1 = start_deg + (green_range[1] / max_val) * sweep_deg
            gd.arc([cx - radius + 24, cy - radius + 24, cx + radius - 24, cy + radius - 24], a0, a1, fill=(44, 186, 112), width=10)
        # Redline arc
        ra0 = start_deg + (red_from / max_val) * sweep_deg
        ra1 = start_deg + sweep_deg
        gd.arc([cx - radius + 24, cy - radius + 24, cx + radius - 24, cy + radius - 24], ra0, ra1, fill=(224, 52, 44), width=10)

        # Minor & major ticks (exact major multiples of step, 2 subdivisions per major step)
        maj_count = max_val // step
        substeps = maj_count * 2
        for i in range(substeps + 1):
            frac = i / substeps
            ang = math.radians(start_deg + frac * sweep_deg)
            is_maj = (i % 2 == 0)
            r_out = radius - 18
            r_in = radius - (42 if is_maj else 30)
            col = (242, 246, 250) if frac * max_val < red_from else (238, 72, 62)
            gd.line([(cx + math.cos(ang) * r_in, cy + math.sin(ang) * r_in),
                     (cx + math.cos(ang) * r_out, cy + math.sin(ang) * r_out)], fill=col, width=5 if is_maj else 2)
            if is_maj:
                val = int(round(frac * max_val))
                tx = cx + math.cos(ang) * (radius - 68)
                ty = cy + math.sin(ang) * (radius - 68)
                txt = str(val)
                bb = gd.textbbox((0, 0), txt, font=f_num)
                tw, th = bb[2] - bb[0], bb[3] - bb[1]
                gd.text((tx - tw * 0.5, ty - th * 0.5), txt, fill=col, font=f_num)

        bb = gd.textbbox((0, 0), unit, font=f_lbl)
        gd.text((cx - (bb[2] - bb[0]) * 0.5, cy + 72), unit, fill=(198, 214, 228), font=f_lbl)
        # Center pivot cap
        gd.ellipse([cx - 18, cy - 18, cx + 18, cy + 18], fill=(38, 46, 54), outline=(180, 192, 204), width=3)

    # Left dial: Speedometer 0..140 km/h (center x=240, y=256)
    draw_dial(240, 256, 206, 140, 20, "km/h", red_from=100.0)
    # Right dial: Tachometer 0..30 x100 RPM (center x=784, y=256)
    draw_dial(784, 256, 206, 30, 5, "x100 RPM", red_from=24.0, green_range=(10.0, 18.0))

    # Center warning indicator bezel area (behind Dash_LCD_Surface)
    gd.rounded_rectangle([466, 92, 558, 420], radius=12, fill=(10, 14, 20), outline=(66, 82, 96), width=3)
    gd.text((480, 114), "AIR", fill=(86, 202, 214), font=load_font(20, True))
    gd.text((476, 376), "TEMP", fill=(238, 168, 56), font=load_font(18, True))

    gimg.save(os.path.join(CACHE_DIR, "dash_gauges.png"), format="PNG", optimize=True)

    # --- 4B. QCVN 41:2019 Steep Descent 10% + Speed Limit 40 Sign Texture (512x512 PNG) ---
    # Top half (y=0..256): W.219 Yellow-Red-Black Steep Descent 10% triangle
    # Bottom half (y=256..512): R.127 Speed Limit 40 circle
    sq = Image.new("RGB", (512, 512), (218, 222, 226))
    sd = ImageDraw.Draw(sq)
    # Top warning triangle (UV top half: v in 0.5..1.0)
    tri_outer = [(256, 16), (484, 240), (28, 240)]
    tri_inner = [(256, 54), (442, 220), (70, 220)]
    sd.polygon(tri_outer, fill=(214, 34, 34))
    sd.polygon(tri_inner, fill=(246, 198, 22))
    # Steep 10% wedge graphic
    sd.polygon([(118, 212), (394, 212), (146, 154)], fill=(20, 20, 22))
    sd.text((214, 96), "10%", fill=(20, 20, 22), font=load_font(52, True))

    # Bottom circular 40 km/h sign (UV bottom half: v in 0.0..0.5)
    sd.ellipse([136, 266, 376, 506], fill=(214, 34, 34))
    sd.ellipse([162, 292, 350, 480], fill=(246, 248, 250))
    txt40 = "40"
    f40 = load_font(112, True)
    b40 = sd.textbbox((0, 0), txt40, font=f40)
    tw40, th40 = b40[2] - b40[0], b40[3] - b40[1]
    sd.text((256 - tw40 * 0.5 - b40[0], 386 - th40 * 0.5 - b40[1]), txt40, fill=(18, 18, 20), font=f40)
    sq.save(os.path.join(CACHE_DIR, "qcvn_steep.png"), format="PNG", optimize=True)

    # --- 4C. QCVN 41:2019 Sharp Curve + Red-White Chevron Board Texture (512x512 PNG) ---
    sc = Image.new("RGB", (512, 512), (242, 244, 246))
    cd = ImageDraw.Draw(sc)
    # Top half: W.201 Sharp Curve Triangle
    cd.polygon([(256, 16), (484, 240), (28, 240)], fill=(214, 34, 34))
    cd.polygon([(256, 54), (442, 220), (70, 220)], fill=(246, 198, 22))
    # Smooth bold hairpin black arrow with rounded elbow joints
    pts = [(206, 208), (206, 134), (274, 112), (308, 146)]
    cd.line(pts, fill=(18, 18, 20), width=22)
    for px, py in pts[1:-1]:
        cd.ellipse([px - 11, py - 11, px + 11, py + 11], fill=(18, 18, 20))
    cd.polygon([(336, 174), (272, 166), (320, 112)], fill=(18, 18, 20))
    # Bottom half: High-contrast Red & White Chevron Board (y=256..512)
    cd.rectangle([0, 256, 512, 512], fill=(244, 246, 248))
    for cx in (-128, 32, 192, 352):
        cd.polygon([(cx, 256), (cx + 84, 256), (cx + 164, 384), (cx + 84, 512), (cx, 512), (cx + 80, 384)],
                   fill=(216, 34, 34))
    sc.save(os.path.join(CACHE_DIR, "qcvn_curve.png"), format="PNG", optimize=True)

    # --- 4D. Tropical Coconut Palm Frond Alpha-Dilated RGBA PNG (512x1024) ---
    generate_palm_frond_texture(os.path.join(CACHE_DIR, "palm_frond.png"))

    # --- 4E. Ringed Coconut Palm Trunk Bark (512x512 JPEG) ---
    bsz = 512
    yy = np.linspace(0.0, 2.0 * math.pi, bsz, endpoint=False, dtype=np.float32)[:, None]
    noise_b = tileable_fbm(bsz, [8, 24, 64], [0.4, 0.35, 0.25], seed=808)
    rings = 0.5 + 0.5 * np.sin(18.0 * yy + noise_b * 2.2)
    fiber = tileable_fbm(bsz, [64, 128], [0.5, 0.5], seed=809)
    br = np.clip(98.0 + rings * 34.0 + (fiber - 0.5) * 28.0, 48, 168)
    bg = np.clip(84.0 + rings * 28.0 + (fiber - 0.5) * 24.0, 40, 148)
    bb = np.clip(68.0 + rings * 22.0 + (fiber - 0.5) * 20.0, 32, 122)
    bark_rgb = np.stack([br, bg, bb], axis=-1).astype(np.uint8)
    save_clean_jpeg(Image.fromarray(bark_rgb, "RGB"), os.path.join(CACHE_DIR, "palm_bark.jpg"), quality=88)
    print("      Cache textures saved to tools/blender/_tex_cache/")


def generate_palm_frond_texture(out_path: str) -> float:
    """Generate lush tropical coconut palm frond RGBA PNG (512x1024, 48-58% opaque alpha, RGB edge-dilated)."""
    fw, fh = 512, 1024
    frond = Image.new("RGBA", (fw, fh), (0, 0, 0, 0))
    fd = ImageDraw.Draw(frond)
    rng = np.random.default_rng(707)

    # Sturdy tapered central rachis (stem) from base y=1016 to tip y=20
    stem_pts = [
        (fw // 2 - 17, fh - 8),
        (fw // 2 + 17, fh - 8),
        (fw // 2 + 5, 20),
        (fw // 2 - 5, 20),
    ]
    fd.polygon(stem_pts, fill=(98, 122, 48, 255))
    fd.line([(fw // 2, fh - 10), (fw // 2, 24)], fill=(124, 146, 62, 255), width=5)

    # 38 pairs of lush arching tropical coconut palm leaflets along both sides of rachis:
    # Dense overlapping inner crown (~52% opaque alpha -> survives 120m+ mipmaps!) tapering into feathery drooping tips!
    n_pairs = 38
    for i in range(n_pairs):
        t = i / (n_pairs - 1)  # 0 at base, 1 at tip
        y_base = int(984 - t * 934)
        env = math.sin(math.pow(t, 0.72) * math.pi * 0.90 + 0.20)
        # Natural organic length variation so outer palm silhouette looks breezy & authentic (not geometric!)
        len_jit = float(rng.uniform(0.92, 1.08))
        length = int((116 + env * 164) * len_jit)
        # Wide overlapping inner blade tapering into crisp separated feathery tips!
        w_base = int(20 + env * 15)
        w_mid = int(14 + env * 9)
        for side in (-1, 1):
            ang_deg = 36 + (1.0 - t) * 28 + float(rng.uniform(-4.5, 4.5))
            ang = math.radians(ang_deg)
            x0 = fw // 2 + side * 3
            x_q1 = x0 + side * int(math.sin(ang) * length * 0.34)
            y_q1 = y_base - int(math.cos(ang) * length * 0.30)
            x_mid = x0 + side * int(math.sin(ang) * length * 0.68)
            y_mid = y_base - int(math.cos(ang) * length * 0.46) + int(env * 14)
            x_tip = x0 + side * int(math.sin(ang) * length)
            y_tip = y_base - int(math.cos(ang) * length * 0.52) + int(env * 46)

            # Natural sunlit Vietnam coastal palm green (rich olive-emerald, zero neon)
            g_var = int(rng.integers(-16, 18))
            col_main = (
                int(np.clip(54 + t * 22 + g_var * 0.45, 34, 114)),
                int(np.clip(108 + t * 24 + g_var, 74, 158)),
                int(np.clip(36 + g_var * 0.30, 22, 66)),
                255,
            )
            col_hi = (
                min(255, col_main[0] + 24),
                min(255, col_main[1] + 28),
                min(255, col_main[2] + 10),
                255,
            )
            col_sh = (
                max(18, col_main[0] - 15),
                max(36, col_main[1] - 20),
                max(14, col_main[2] - 8),
                255,
            )
            poly = [
                (x0, y_base + int(w_base * 0.60)),
                (x_q1, y_q1 + int(w_base * 0.85)),
                (x_mid, y_mid + int(w_mid * 0.72)),
                (x_tip, y_tip),
                (x_mid, y_mid - int(w_mid * 0.46)),
                (x_q1, y_q1 - int(w_base * 0.52)),
                (x0, y_base - int(w_base * 0.48)),
            ]
            fd.polygon(poly, fill=col_main)
            fd.line([(x0, y_base + 3), (x_q1, y_q1 + 3), (x_mid, y_mid + 2)], fill=col_sh, width=3)
            fd.line([(x0, y_base), (x_q1, y_q1), (x_mid, y_mid), (x_tip, y_tip)], fill=col_hi, width=2)

    # Crown-tip terminal tuft pair so frond tip stays crisp and lush
    for side in (-1, 1):
        fd.polygon(
            [
                (fw // 2, 54),
                (fw // 2 + side * 34, 24),
                (fw // 2 + side * 56, 8),
                (fw // 2 + side * 18, 38),
            ],
            fill=(74, 130, 44, 255),
        )

    # Dilate RGB outward into transparent pixels (24 passes) to guarantee zero dark mipmap halos!
    frond_np = np.array(frond, dtype=np.uint8)
    frond_np = dilate_rgb_alpha(frond_np, iterations=24)
    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    Image.fromarray(frond_np, "RGBA").save(out_path, format="PNG", optimize=True)
    opaque_pct = float(np.mean(frond_np[:, :, 3] >= 128) * 100.0)
    print(f"[PALM] Saved {out_path} ({fw}x{fh} RGBA, opaque_alpha={opaque_pct:.1f}%)")
    return opaque_pct


if __name__ == "__main__":
    generate_world_textures()
    generate_livery_textures()
    generate_app_icon()
    generate_cache_textures()
    print("[DONE] All textures generated successfully.")
