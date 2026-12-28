#!/usr/bin/env python3
"""v0.2.1 Rev 4 Photorealistic PBR Texture Compiler for Bus Simulator Viet Nam (ADR-0008 Rev 4).

Compiles Nano Banana photorealistic architectural/foliage sheets + Poly Haven CC0 photogrammetry
scans (stored strictly in gitignored _staging/world_vn_pbr_src/) into 22 VRAM-optimized Square
Power-of-Two PBR maps inside assets/world_vn/textures/ (ZERO Pillow cartoon facades!).

Outputs (22 Square PoT maps, ~10.50 MB estimated 8bpp BPTC/ASTC + mips VRAM):
  - vn_facades_res_{albedo.jpg(1024), normal.png(512), orm.png(256), emissive.png(256)}
  - vn_facades_com_{albedo.jpg(1024), normal.png(512), orm.png(256), emissive.png(256)}
  - vn_transit_arch_{albedo.jpg(1024), normal.png(512), orm.png(256), emissive.png(256)}
  - vn_materials_roof_{albedo.jpg(1024), normal.png(512), orm.png(256)}
  - vn_signs_props_{albedo.jpg(1024), emissive.png(256)}
  - vn_foliage_atlas_rgba.png(1024)  [alphaMode=MASK, magenta-keyed + color-bleed edge dilated]
  - vn_foliage_bark_{albedo.jpg(512), normal.png(256)}
  - vn_sidewalk_brick_{albedo.jpg(512), normal.png(256)}
"""

import math
import os
import sys
import numpy as np
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
REPO_ROOT = os.path.abspath(os.path.join(SCRIPT_DIR, "..", "..", ".."))
SRC_DIR = os.path.join(REPO_ROOT, "_staging", "world_vn_pbr_src")
PH_DIR = os.path.join(SRC_DIR, "polyhaven")
OUT_DIR = os.path.join(REPO_ROOT, "assets", "world_vn", "textures")
FONT_BOLD = os.path.join(REPO_ROOT, "assets", "fonts", "BeVietnamPro-Bold.ttf")
FONT_SEMI = os.path.join(REPO_ROOT, "assets", "fonts", "BeVietnamPro-SemiBold.ttf")

os.makedirs(OUT_DIR, exist_ok=True)


def get_font(size: int, bold: bool = True):
    for p in (FONT_BOLD if bold else FONT_SEMI, FONT_SEMI, "DejaVuSans-Bold.ttf", "arialbd.ttf"):
        try:
            if p and (os.path.isfile(p) or not os.path.isabs(p)):
                return ImageFont.truetype(p, size)
        except OSError:
            continue
    return ImageFont.load_default()


def load_rgb(path: str, dim: int = None) -> Image.Image:
    im = Image.open(path).convert("RGB")
    if dim is not None and im.size != (dim, dim):
        im = im.resize((dim, dim), Image.Resampling.LANCZOS)
    return im


def load_ph(asset: str, kind: str, dim: int) -> Image.Image:
    for ext in ("jpg", "png"):
        p = os.path.join(PH_DIR, asset, f"{asset}_{kind}.{ext}")
        if os.path.isfile(p):
            return load_rgb(p, dim)
    raise FileNotFoundError(f"Missing Poly Haven CC0 map: {asset}_{kind}")


def save_jpg(im: Image.Image, name: str, q: int = 88) -> str:
    w, h = im.size
    assert w == h and (w & (w - 1)) == 0, f"Non-PoT {name}: {w}x{h}"
    p = os.path.join(OUT_DIR, name)
    im.convert("RGB").save(p, format="JPEG", quality=q, subsampling=0, optimize=True, progressive=False)
    return p


def save_png(im: Image.Image, name: str) -> str:
    w, h = im.size
    assert w == h and (w & (w - 1)) == 0, f"Non-PoT {name}: {w}x{h}"
    p = os.path.join(OUT_DIR, name)
    im.save(p, format="PNG", optimize=True)
    return p


def _bilateral_filter_gray(
    img: np.ndarray,
    radius: int = 2,
    sigma_s: float = 1.5,
    sigma_r: float = 0.06,
    passes: int = 2,
) -> np.ndarray:
    """Edge-preserving bilateral filter (pure NumPy) that flattens paint stains & JPEG grain
    while keeping crisp window reveals, masonry joints & corrugated ribs."""
    out = img.astype(np.float32, copy=True)
    inv_2s2 = 1.0 / (2.0 * sigma_s * sigma_s)
    inv_2r2 = 1.0 / (2.0 * sigma_r * sigma_r)
    h, w = out.shape
    for _ in range(passes):
        pad = np.pad(out, radius, mode="edge")
        num = np.zeros_like(out)
        den = np.zeros_like(out)
        for dy in range(-radius, radius + 1):
            for dx in range(-radius, radius + 1):
                ws = math.exp(-(dx * dx + dy * dy) * inv_2s2)
                nb = pad[radius + dy : radius + dy + h, radius + dx : radius + dx + w]
                diff = nb - out
                wr = np.exp(-(diff * diff) * inv_2r2)
                wt = ws * wr
                num += nb * wt
                den += wt
        out = num / np.maximum(den, 1e-8)
    return out


def derive_clean_architectural_normal(
    im_rgb: Image.Image,
    dim: int = 512,
    strength: float = 0.75,
    flat_thresh: float = 0.022,
    max_slope: float = 0.34,
) -> Image.Image:
    """Rev 6.4 edge-preserving noise-suppressed OpenGL tangent-space architectural normal compiler.

    Flattens flat-wall paint blotches, rain stains & JPEG grain to smooth (128,128,255) while
    preserving bounded crisp relief on window reveals, masonry joints & corrugated ribs.
    """
    rgb = np.asarray(im_rgb.resize((dim, dim), Image.Resampling.LANCZOS).convert("RGB"), dtype=np.float32) / 255.0
    g = 0.299 * rgb[:, :, 0] + 0.587 * rgb[:, :, 1] + 0.114 * rgb[:, :, 2]
    gf = _bilateral_filter_gray(g, radius=2, sigma_s=1.5, sigma_r=0.06, passes=2)
    p = np.pad(gf, 1, mode="edge")
    gx = ((p[:-2, 2:] + 2.0 * p[1:-1, 2:] + p[2:, 2:]) - (p[:-2, :-2] + 2.0 * p[1:-1, :-2] + p[2:, :-2])) * 0.25
    gy = ((p[2:, :-2] + 2.0 * p[2:, 1:-1] + p[2:, 2:]) - (p[:-2, :-2] + 2.0 * p[:-2, 1:-1] + p[:-2, 2:])) * 0.25
    mag = np.hypot(gx, gy)
    eff_mag = np.maximum(0.0, mag - flat_thresh)
    ratio = eff_mag / np.maximum(mag, 1e-8)
    sx = -gx * ratio * strength
    sy = gy * ratio * strength  # OpenGL +Y up
    smag = np.hypot(sx, sy)
    scapped = max_slope * np.tanh(smag / max_slope)
    sscale = scapped / np.maximum(smag, 1e-8)
    nx = sx * sscale
    ny = sy * sscale
    nz = np.ones_like(nx)
    inv = 1.0 / np.sqrt(nx * nx + ny * ny + nz * nz + 1e-8)
    rgb_out = np.stack([nx * inv * 0.5 + 0.5, ny * inv * 0.5 + 0.5, nz * inv * 0.5 + 0.5], axis=-1)
    return Image.fromarray(np.rint(np.clip(rgb_out * 255.0, 0.0, 255.0)).astype(np.uint8), mode="RGB")


def derive_normal_from_albedo(im_rgb: Image.Image, dim: int, strength: float = 0.75, flat_thresh: float = 0.022) -> Image.Image:
    """Backward-compatible wrapper invoking Rev 6.4 clean edge-preserving normal derivation."""
    return derive_clean_architectural_normal(im_rgb, dim=dim, strength=strength, flat_thresh=flat_thresh)


def damp_scanned_normal(im_rgb: Image.Image, dim: int, slope_gain: float = 0.55, max_slope: float = 0.34) -> Image.Image:
    """Calibrate Poly Haven CC0 scanned OpenGL normal slopes with smooth tanh clamping."""
    im = im_rgb.resize((dim, dim), Image.Resampling.LANCZOS).convert("RGB")
    arr = np.asarray(im, dtype=np.float32) / 255.0 * 2.0 - 1.0
    nz0 = np.maximum(arr[:, :, 2], 0.15)
    sx = (arr[:, :, 0] / nz0) * slope_gain
    sy = (arr[:, :, 1] / nz0) * slope_gain
    smag = np.hypot(sx, sy)
    scapped = max_slope * np.tanh(smag / max_slope)
    sscale = scapped / np.maximum(smag, 1e-8)
    nx = sx * sscale
    ny = sy * sscale
    nz = np.ones_like(nx)
    inv = 1.0 / np.sqrt(nx * nx + ny * ny + nz * nz + 1e-8)
    out = np.stack([nx * inv * 0.5 + 0.5, ny * inv * 0.5 + 0.5, nz * inv * 0.5 + 0.5], axis=-1)
    return Image.fromarray(np.rint(np.clip(out * 255.0, 0.0, 255.0)).astype(np.uint8), mode="RGB")


def renormalize_normal(im_rgb: Image.Image, dim: int) -> Image.Image:
    return damp_scanned_normal(im_rgb, dim, slope_gain=0.85, max_slope=0.38)


def derive_facade_orm_emissive(im_rgb: Image.Image, orm_dim: int, emi_dim: int, mode: str) -> tuple:
    """Estimate physically plausible ORM (R=AO, G=Roughness, B=Metallic) & subtle warm night emissive."""
    arr = np.asarray(im_rgb.resize((orm_dim, orm_dim), Image.Resampling.LANCZOS), dtype=np.float32) / 255.0
    r, g, b = arr[:, :, 0], arr[:, :, 1], arr[:, :, 2]
    lum = 0.299 * r + 0.587 * g + 0.114 * b
    sat = np.max(arr, axis=-1) - np.min(arr, axis=-1)

    # Dark recessed openings / glass detection
    is_glass = (lum < 0.30) & (b >= r * 0.88) & (sat < 0.22)
    is_metal = (sat < 0.10) & (lum > 0.36) & (lum < 0.72)

    ao = np.clip(0.68 + 0.32 * np.sqrt(np.clip(lum, 0.0, 1.0)), 0.62, 1.0)
    rough = np.full_like(lum, 0.84)
    rough = np.where(is_metal, 0.42, rough)
    rough = np.where(is_glass, 0.14, rough)
    metal = np.where(is_metal, 0.35, 0.02)

    if mode == "transit":
        h2 = orm_dim // 2
        # TL white Alu panels: satin smooth
        rough[:h2, :h2] = 0.34
        metal[:h2, :h2] = 0.38
        # TR glass curtain wall: reflective glass vs silver mullions
        tr_glass = lum[:h2, h2:] < 0.48
        rough[:h2, h2:] = np.where(tr_glass, 0.10, 0.30)
        metal[:h2, h2:] = np.where(tr_glass, 0.05, 0.65)
        # BL cobalt Alu + perforated metal
        rough[h2:, :h2] = 0.36
        metal[h2:, :h2] = 0.48
        # BR weathered MSE precast concrete
        rough[h2:, h2:] = 0.88
        metal[h2:, h2:] = 0.0

    orm = Image.fromarray(np.clip(np.stack([ao, rough, metal], axis=-1) * 255.0, 0, 255).astype(np.uint8), "RGB")

    # Warm architectural night glow strictly on recessed glass panes
    earr = np.asarray(im_rgb.resize((emi_dim, emi_dim), Image.Resampling.LANCZOS), dtype=np.float32) / 255.0
    er, eg, eb = earr[:, :, 0], earr[:, :, 1], earr[:, :, 2]
    elum = 0.299 * er + 0.587 * eg + 0.114 * eb
    esat = np.max(earr, axis=-1) - np.min(earr, axis=-1)
    emi = np.zeros((emi_dim, emi_dim, 3), dtype=np.float32)
    h2 = emi_dim // 2
    if mode == "transit":
        # Soft cool-warm modern airport terminal hall glow inside TR curtain glass
        pane = (elum[:h2, h2:] < 0.42) & (esat[:h2, h2:] < 0.22)
        emi[:h2, h2:, 0] = np.where(pane, 0.72, 0.0)
        emi[:h2, h2:, 1] = np.where(pane, 0.76, 0.0)
        emi[:h2, h2:, 2] = np.where(pane, 0.84, 0.0)
    else:
        pane = (elum < 0.26) & (esat < 0.18)
        # Keep workshop/rolling-shutter quadrant darker so nights look natural & varied
        if mode == "com":
            pane[h2:, h2:] = False  # workshop steel door stays unlit
        emi[:, :, 0] = np.where(pane, 0.88, 0.0)
        emi[:, :, 1] = np.where(pane, 0.72, 0.0)
        emi[:, :, 2] = np.where(pane, 0.44, 0.0)
    emi_img = Image.fromarray(np.clip(emi * 255.0, 0, 255).astype(np.uint8), "RGB").filter(ImageFilter.GaussianBlur(0.8))
    return orm, emi_img


def tint_image(im: Image.Image, tint_rgb: tuple, blend: float = 0.55) -> Image.Image:
    arr = np.asarray(im, dtype=np.float32) / 255.0
    t = np.array(tint_rgb, dtype=np.float32).reshape(1, 1, 3)
    # Luminance-preserving tint so scanned surface detail stays 100% crisp
    lum = (0.299 * arr[:, :, 0] + 0.587 * arr[:, :, 1] + 0.114 * arr[:, :, 2])[:, :, None]
    tinted = np.clip(lum * t * 1.45, 0.0, 1.0)
    out = arr * (1.0 - blend) + tinted * blend
    return Image.fromarray(np.clip(out * 255.0, 0, 255).astype(np.uint8), "RGB")


def compile_foliage_atlas(src_path: str, dim: int = 1024) -> Image.Image:
    """Chroma-key pure #FF00FF magenta cleanly while preserving coral-pink Bougainvillea petals
    and applying multi-pass color-bleed edge dilation (zero purple halo under mipmaps!)."""
    im = load_rgb(src_path, dim)
    arr = np.asarray(im, dtype=np.float32)
    r, g, b = arr[:, :, 0], arr[:, :, 1], arr[:, :, 2]

    # Pure #FF00FF magenta has BOTH high R and high B and very low G (dist from pure magenta).
    # Coral-pink Bougainvillea petals have much lower B (<155) and higher G (>65) -> 100% protected!
    h2 = dim // 2
    mag_score = np.minimum(r, b) - g * 1.35
    is_bg = (mag_score > 78.0) & (b > 145.0) & (r > 145.0) & (g < 135.0)
    # Bottom-right quadrant is bark in source; replace BR with a second rotated shade-tree cluster
    # so ALL 4 quadrants of vn_foliage_atlas_rgba.png are lush foliage clusters!
    alpha = np.where(is_bg, 0, 255).astype(np.uint8)

    # Despill magenta fringe strictly on foliage quadrants:
    # - TL & TR (pure green leaves/palms): aggressively neutralize any magenta bleed between thin leaflets
    # - BL (Bougainvillea): protect coral-pink flowers (R>170, B<160) while removing magenta fringes
    arr_clean = arr.copy()
    g_mask = np.ones((dim, dim), dtype=bool)
    g_mask[h2:, :h2] = False  # BL has coral-pink Bougainvillea flowers
    fringe_green = (~is_bg) & g_mask & (b > g * 0.85) & (r > g * 0.78)
    fringe_bl = (~is_bg) & (~g_mask) & (b > g + 22.0) & (r > g + 22.0) & (b > 145.0)
    fringe = fringe_green | fringe_bl
    arr_clean[:, :, 0] = np.where(fringe, np.minimum(r, g * 0.82 + 8.0), r)
    arr_clean[:, :, 2] = np.where(fringe, np.minimum(b, g * 0.62 + 6.0), b)
    # Also turn very thin inner magenta pinhole pixels inside TR palm fronds transparent
    pinhole_tr = np.zeros((dim, dim), dtype=bool)
    pinhole_tr[:h2, h2:] = (np.minimum(r[:h2, h2:], b[:h2, h2:]) - g[:h2, h2:] * 1.12 > 34.0) & (b[:h2, h2:] > 105.0)
    alpha = np.where(pinhole_tr, 0, alpha).astype(np.uint8)

    # Copy flipped + slightly warmer-green shade cluster into BR quadrant (replacing bark tile)
    tl_rgb = arr_clean[:h2, :h2].copy()
    tl_a = alpha[:h2, :h2].copy()
    br_rgb = np.rot90(tl_rgb, 1)
    br_rgb[:, :, 0] = np.clip(br_rgb[:, :, 0] * 1.06, 0, 255)
    br_rgb[:, :, 1] = np.clip(br_rgb[:, :, 1] * 1.04, 0, 255)
    arr_clean[h2:, h2:] = br_rgb
    alpha[h2:, h2:] = np.rot90(tl_a, 1)

    # Fill ALL transparent background pixels FIRST with natural deep tropical forest green
    # BEFORE multi-pass edge dilation so GPU mipmaps (Mip 1..6) NEVER average #FF00FF magenta!
    rgb_dil = arr_clean.copy()
    bg_fill = np.zeros_like(rgb_dil)
    bg_fill[:, :, 0] = 44.0
    bg_fill[:, :, 1] = 82.0
    bg_fill[:, :, 2] = 34.0
    # Slightly richer warmer green on palm quadrant (TR)
    bg_fill[:h2, h2:, 0] = 52.0
    bg_fill[:h2, h2:, 1] = 90.0
    bg_fill[:h2, h2:, 2] = 38.0
    valid = alpha > 128
    rgb_dil = np.where(valid[:, :, None], rgb_dil, bg_fill)
    for _ in range(18):
        if np.all(valid):
            break
        acc = np.zeros_like(rgb_dil)
        cnt = np.zeros(valid.shape, dtype=np.float32)
        for dy, dx in ((-1, 0), (1, 0), (0, -1), (0, 1), (-1, -1), (-1, 1), (1, -1), (1, 1)):
            sv = np.roll(np.roll(valid, dy, axis=0), dx, axis=1)
            sr = np.roll(np.roll(rgb_dil, dy, axis=0), dx, axis=1)
            m = sv & (~valid)
            acc += sr * m[:, :, None]
            cnt += m.astype(np.float32)
        upd = cnt > 0
        rgb_dil = np.where(upd[:, :, None], acc / np.maximum(cnt[:, :, None], 1.0), rgb_dil)
        valid = valid | upd

    rgba = np.concatenate([np.clip(rgb_dil, 0, 255).astype(np.uint8), alpha[:, :, None]], axis=-1)
    return Image.fromarray(rgba, mode="RGBA")


def draw_centered(draw, box, text: str, font, fill, stroke_w: int = 0, stroke_fill=(0, 0, 0)):
    x0, y0, x1, y1 = box
    bb = draw.textbbox((0, 0), text, font=font, stroke_width=stroke_w)
    tw, th = bb[2] - bb[0], bb[3] - bb[1]
    tx = x0 + (x1 - x0 - tw) * 0.5 - bb[0]
    ty = y0 + (y1 - y0 - th) * 0.5 - bb[1]
    draw.text((tx, ty), text, font=font, fill=fill, stroke_width=stroke_w, stroke_fill=stroke_fill)


def compile_signs_props_sheet(dim: int = 1024) -> tuple:
    """Composite crisp Vietnamese landmark, QCVN 80/60 highway, and local shop signs
    directly onto real Poly Haven scanned metal & concrete substrates."""
    S = 2048
    metal_base = load_ph("box_profile_metal_sheet", "diffuse", 1024)
    conc_base = load_ph("concrete_wall_008", "diffuse", 1024)

    alb = Image.new("RGB", (S, S), (225, 228, 232))
    emi = Image.new("RGB", (S, S), (0, 0, 0))
    # Subtle real metal grain across canvas
    alb.paste(conc_base, (0, 0))
    alb.paste(conc_base, (1024, 0))
    alb.paste(metal_base, (0, 1024))
    alb.paste(metal_base, (1024, 1024))

    da = ImageDraw.Draw(alb)
    de = ImageDraw.Draw(emi)

    # --- ROW 0 (y: 0..384): BXMD Moi Pure-White Alu Fascia & Royal-Blue Lettering ---
    # UV v=0..0.1875: BXMD Main Terminal Signage
    da.rectangle([0, 0, 2048, 384], fill=(242, 245, 248))
    for vx in range(128, 2048, 128):
        da.line([(vx, 0), (vx, 384)], fill=(212, 218, 226), width=3)
    f_bx = get_font(124, True)
    draw_centered(da, [40, 20, 2008, 220], "BẾN XE MIỀN ĐÔNG MỚI", f_bx, (18, 84, 178), 3, (12, 54, 124))
    draw_centered(de, [40, 20, 2008, 220], "BẾN XE MIỀN ĐÔNG MỚI", f_bx, (70, 165, 255))
    f_sub = get_font(54, False)
    draw_centered(da, [40, 235, 2008, 345], "NEW MIEN DONG BUS TERMINAL  |  TP. HỒ CHÍ MINH", f_sub, (52, 74, 108))

    # --- ROW 1 (y: 384..768): Ga Metro Suoi Tien & QCVN Highway Portal Gantry ---
    # Left (x: 0..1024): Metro Line 1 Station Board
    da.rectangle([0, 384, 1024, 768], fill=(16, 78, 164))
    da.rectangle([16, 400, 1008, 752], outline=(235, 244, 255), width=8)
    da.rounded_rectangle([42, 442, 206, 610], radius=22, fill=(238, 244, 252))
    draw_centered(da, [42, 442, 206, 610], "M1", get_font(78, True), (16, 78, 164))
    draw_centered(da, [222, 432, 992, 560], "GA BẾN XE SUỐI TIÊN", get_font(62, True), (246, 250, 255))
    draw_centered(da, [222, 570, 992, 650], "SUOI TIEN TERMINAL STATION", get_font(38, False), (186, 218, 252))
    draw_centered(de, [222, 432, 992, 560], "GA BẾN XE SUỐI TIÊN", get_font(62, True), (195, 225, 255))

    # Right (x: 1024..2048): QCVN 41:2019 Xa Lo Ha Noi Overhead Highway Gantry + 80/60 Speed Plates
    da.rectangle([1024, 384, 2048, 768], fill=(14, 96, 54))
    da.rectangle([1040, 400, 2032, 752], outline=(244, 248, 244), width=10)
    da.rounded_rectangle([1360, 420, 1712, 496], radius=12, fill=(242, 206, 24), outline=(22, 22, 22), width=5)
    draw_centered(da, [1360, 420, 1712, 496], "QL1A", get_font(56, True), (18, 18, 18))
    draw_centered(da, [1060, 506, 2012, 608], "XA LỘ HÀ NỘI  -  ĐỒNG NAI", get_font(58, True), (248, 250, 248))
    draw_centered(da, [1060, 616, 2012, 690], "CẦU ĐỒNG NAI 3.2 KM   |   BIÊN HÒA 4.5 KM", get_font(34, False), (225, 242, 228))
    draw_centered(de, [1060, 506, 2012, 608], "XA LỘ HÀ NỘI  -  ĐỒNG NAI", get_font(58, True), (140, 195, 155))

    # --- ROW 2 (y: 768..1280): QCVN Speed Plates (80 / 60) + BXMD Gate + Boarding Bay Signs ---
    # 2A (x: 0..512, y: 768..1280): QCVN 80 km/h Lane Sign (exact match to step_94_shot_1_stop5!)
    da.rectangle([0, 768, 512, 1280], fill=(238, 240, 244))
    da.ellipse([56, 800, 456, 1200], fill=(248, 248, 250), outline=(210, 28, 24), width=42)
    draw_centered(da, [56, 800, 456, 1200], "80", get_font(184, True), (18, 20, 24))
    draw_centered(de, [56, 800, 456, 1200], "80", get_font(184, True), (140, 140, 140))

    # 2B (x: 512..1024, y: 768..1280): QCVN 60 km/h Lane Sign
    da.rectangle([512, 768, 1024, 1280], fill=(238, 240, 244))
    da.ellipse([568, 800, 968, 1200], fill=(248, 248, 250), outline=(210, 28, 24), width=42)
    draw_centered(da, [568, 800, 968, 1200], "60", get_font(184, True), (18, 20, 24))
    draw_centered(de, [568, 800, 968, 1200], "60", get_font(184, True), (140, 140, 140))

    # 2C (x: 1024..2048, y: 768..1024): BXMD Gate Arch Banner
    da.rectangle([1024, 768, 2048, 1024], fill=(14, 72, 152))
    da.rectangle([1038, 782, 2034, 1010], outline=(242, 202, 40), width=8)
    draw_centered(da, [1048, 796, 2024, 922], "CỔNG BẾN XE MIỀN ĐÔNG MỚI", get_font(56, True), (250, 252, 255))
    draw_centered(da, [1048, 924, 2024, 996], "LỐI RA XE KHÁCH  |  TỐC ĐỘ TỐI ĐA 20 KM/H", get_font(32, False), (252, 218, 92))
    draw_centered(de, [1048, 796, 2024, 922], "CỔNG BẾN XE MIỀN ĐÔNG MỚI", get_font(56, True), (180, 220, 255))

    # 2D (x: 1024..2048, y: 1024..1280): Roadwork Barrier Red/White Chevrons + Stop Sign (strictly clipped >=1024!)
    bar_tile = Image.new("RGB", (1024, 256), (236, 238, 240))
    db = ImageDraw.Draw(bar_tile)
    for sx in range(-64, 1120, 160):
        db.polygon([(sx, 0), (sx + 80, 0), (sx + 20, 256), (sx - 60, 256)], fill=(208, 32, 28))
    db.rectangle([176, 62, 848, 194], fill=(246, 204, 24), outline=(22, 22, 22), width=6)
    draw_centered(db, [176, 62, 848, 194], "CÔNG TRƯỜNG PHÍA TRƯỚC", get_font(44, True), (20, 20, 20))
    alb.paste(bar_tile, (1024, 1024))

    # --- ROW 3 (y: 1280..2048): Authentic Vietnamese Commercial & Yard Signboards (ADR-0006 Original Names) ---
    boards = [
        ([0, 1280, 1024, 1536], (186, 26, 24), (250, 244, 220), "SHOWROOM Ô TÔ THỦ ĐỨC", "MUA BÁN - BẢO DƯỠNG - PHỤ TÙNG CHÍNH HÃNG", (255, 190, 160)),
        ([1024, 1280, 2048, 1536], (232, 236, 240), (186, 24, 24), "BÃI CƠ GIỚI 68 - BÌNH AN", "CHUYÊN MÁY ĐÀO - XE CUỐC - THIẾT BỊ CÔNG TRÌNH", (200, 180, 160)),
        ([0, 1536, 1024, 1792], (16, 82, 148), (250, 220, 68), "SẮT THÉP XÂY DỰNG ĐỒNG NAI", "TÔN LẠNH - XÀ GỒ - VẬT LIỆU XÂY DỰNG", (200, 210, 120)),
        ([1024, 1536, 2048, 1792], (22, 104, 58), (248, 250, 246), "NHÀ THUỐC - CÀ PHÊ SÀI GÒN", "PHỤC VỤ 24/7  |  ĐIỂM DỪNG XE BUÝT", (140, 220, 165)),
        ([0, 1792, 1024, 2048], (18, 66, 134), (246, 250, 255), "BỆNH VIỆN ĐA KHOA CƠ SỞ 2", "KHU KHÁM BỆNH & CẤP CỨU 24/24", (150, 200, 255)),
        ([1024, 1792, 2048, 2048], (226, 122, 18), (255, 252, 244), "CỬA 1-8: ĐÀ LẠT - NHA TRANG", "PHAN THIẾT - VŨNG TÀU - BÌNH ĐỊNH", (255, 196, 110)),
    ]
    for box, bg, fg, t1, t2, glow in boards:
        x0, y0, x1, y1 = box
        da.rectangle(box, fill=bg)
        da.rectangle([x0 + 10, y0 + 10, x1 - 10, y1 - 10], outline=fg, width=5)
        draw_centered(da, [x0 + 24, y0 + 28, x1 - 24, y0 + 150], t1, get_font(54, True), fg)
        draw_centered(da, [x0 + 24, y0 + 154, x1 - 24, y1 - 24], t2, get_font(30, False), fg)
        draw_centered(de, [x0 + 24, y0 + 28, x1 - 24, y0 + 150], t1, get_font(54, True), glow)

    # Blend subtle real weathering grain over signboards so they never look like sterile flat paint
    grain = np.asarray(conc_base.resize((S, S), Image.Resampling.BILINEAR), dtype=np.float32) / 255.0
    a_arr = np.asarray(alb, dtype=np.float32) / 255.0
    a_arr = np.clip(a_arr * (0.90 + 0.16 * grain), 0.0, 1.0)
    alb_final = Image.fromarray((a_arr * 255.0).astype(np.uint8), "RGB").resize((dim, dim), Image.Resampling.LANCZOS)
    emi_final = emi.resize((256, 256), Image.Resampling.LANCZOS)
    return alb_final, emi_final


def main():
    normals_only = "--normals-only" in sys.argv
    print("=== COMPILING PHOTOREALISTIC MOBILE PBR TEXTURES (ADR-0008 Rev 6.4) ===")

    # 1-4: Residential Shophouse Photorealistic PBR
    res_alb = load_rgb(os.path.join(SRC_DIR, "pbr_vn_shophouse_facades.jpg"), 1024)
    save_png(derive_clean_architectural_normal(res_alb, 512, strength=0.75, flat_thresh=0.022), "vn_facades_res_normal.png")
    if not normals_only:
        save_jpg(res_alb, "vn_facades_res_albedo.jpg", 88)
        res_orm, res_emi = derive_facade_orm_emissive(res_alb, 256, 256, "res")
        save_png(res_orm, "vn_facades_res_orm.png")
        save_png(res_emi, "vn_facades_res_emissive.png")

    # 5-8: Commercial / Hospital / Corner Cafe / Workshop Photorealistic PBR
    com_alb = load_rgb(os.path.join(SRC_DIR, "pbr_vn_commercial_facades_b.jpg"), 1024)
    save_png(derive_clean_architectural_normal(com_alb, 512, strength=0.75, flat_thresh=0.022), "vn_facades_com_normal.png")
    if not normals_only:
        save_jpg(com_alb, "vn_facades_com_albedo.jpg", 88)
        com_orm, com_emi = derive_facade_orm_emissive(com_alb, 256, 256, "com")
        save_png(com_orm, "vn_facades_com_orm.png")
        save_png(com_emi, "vn_facades_com_emissive.png")

    # 9-12: Transit Architecture (BXMD White Alu, Curtain Glass, Metro Blue+Louver, MSE Wall)
    tr_alb = load_rgb(os.path.join(SRC_DIR, "pbr_vn_metro_bxmd_arch.jpg"), 1024)
    save_png(derive_clean_architectural_normal(tr_alb, 512, strength=0.75, flat_thresh=0.022), "vn_transit_arch_normal.png")
    if not normals_only:
        save_jpg(tr_alb, "vn_transit_arch_albedo.jpg", 89)
        tr_orm, tr_emi = derive_facade_orm_emissive(tr_alb, 256, 256, "transit")
        save_png(tr_orm, "vn_transit_arch_orm.png")
        save_png(tr_emi, "vn_transit_arch_emissive.png")

    # 13-15: 2x2 Poly Haven CC0 Scanned Roofs, Plaster, Corrugated Fences & Concrete
    mat_nor = Image.new("RGB", (512, 512))
    mat_nor.paste(damp_scanned_normal(load_ph("painted_plaster_wall", "nor_gl", 256), 256, 0.55, 0.16), (0, 0))
    mat_nor.paste(damp_scanned_normal(load_ph("clay_roof_tiles_02", "nor_gl", 256), 256, 0.18, 0.30), (256, 0))
    mat_nor.paste(damp_scanned_normal(load_ph("corrugated_iron_02", "nor_gl", 256), 256, 0.34, 0.28), (0, 256))
    br_nor = Image.new("RGB", (256, 256))
    br_nor.paste(damp_scanned_normal(load_ph("concrete_wall_008", "nor_gl", 256), 256, 0.75, 0.16).crop((0, 0, 256, 128)), (0, 0))
    br_nor.paste(damp_scanned_normal(load_ph("box_profile_metal_sheet", "nor_gl", 256), 256, 0.24, 0.28).crop((0, 128, 256, 256)), (0, 128))
    mat_nor.paste(br_nor, (256, 256))
    save_png(mat_nor, "vn_materials_roof_normal.png")

    if not normals_only:
        mat_alb = Image.new("RGB", (1024, 1024))
        mat_orm = Image.new("RGB", (256, 256))
        mat_alb.paste(load_ph("painted_plaster_wall", "diffuse", 512), (0, 0))
        mat_orm.paste(load_ph("painted_plaster_wall", "arm", 128), (0, 0))
        mat_alb.paste(load_ph("clay_roof_tiles_02", "diffuse", 512), (512, 0))
        mat_orm.paste(load_ph("clay_roof_tiles_02", "arm", 128), (128, 0))
        corr_d = load_ph("corrugated_iron_02", "diffuse", 512)
        corr_green = tint_image(corr_d, (0.34, 0.56, 0.44), 0.72)
        bl_alb = Image.new("RGB", (512, 512))
        bl_alb.paste(corr_green.crop((0, 0, 256, 512)), (0, 0))
        bl_alb.paste(corr_d.crop((256, 0, 512, 512)), (256, 0))
        mat_alb.paste(bl_alb, (0, 512))
        mat_orm.paste(load_ph("corrugated_iron_02", "arm", 128), (0, 128))
        conc_d = load_ph("concrete_wall_008", "diffuse", 512)
        box_d = tint_image(load_ph("box_profile_metal_sheet", "diffuse", 512), (0.18, 0.44, 0.78), 0.78)
        br_alb = Image.new("RGB", (512, 512))
        br_alb.paste(conc_d.crop((0, 0, 512, 256)), (0, 0))
        br_alb.paste(box_d.crop((0, 256, 512, 512)), (0, 256))
        mat_alb.paste(br_alb, (512, 512))
        br_orm = Image.new("RGB", (128, 128))
        br_orm.paste(load_ph("concrete_wall_008", "arm", 128).crop((0, 0, 128, 64)), (0, 0))
        br_orm.paste(load_ph("box_profile_metal_sheet", "arm", 128).crop((0, 64, 128, 128)), (0, 64))
        mat_orm.paste(br_orm, (128, 128))
        save_jpg(mat_alb, "vn_materials_roof_albedo.jpg", 88)
        save_png(mat_orm, "vn_materials_roof_orm.png")

        # 16-17: Vietnamese Landmark & QCVN Signs Sheet
        s_alb, s_emi = compile_signs_props_sheet(1024)
        save_jpg(s_alb, "vn_signs_props_albedo.jpg", 88)
        save_png(s_emi, "vn_signs_props_emissive.png")

        # 18: Photorealistic Tropical Foliage Atlas (RGBA MASK, zero magenta halo)
        fol_rgba = compile_foliage_atlas(os.path.join(SRC_DIR, "pbr_vn_tropical_foliage.jpg"), 1024)
        save_png(fol_rgba, "vn_foliage_atlas_rgba.png")

    # 19-20: Poly Haven CC0 Scanned Tropical Bark (Platanus + Palm)
    bk_nor = Image.new("RGB", (256, 256))
    bk_nor.paste(damp_scanned_normal(load_ph("bark_platanus", "nor_gl", 256), 256, 0.65, 0.55).crop((0, 0, 128, 256)), (0, 0))
    bk_nor.paste(damp_scanned_normal(load_ph("palm_tree_bark", "nor_gl", 256), 256, 0.65, 0.55).crop((0, 0, 128, 256)), (128, 0))
    save_png(bk_nor, "vn_foliage_bark_normal.png")
    if not normals_only:
        bk_alb = Image.new("RGB", (512, 512))
        bk_alb.paste(load_ph("bark_platanus", "diffuse", 512).crop((0, 0, 256, 512)), (0, 0))
        bk_alb.paste(load_ph("palm_tree_bark", "diffuse", 512).crop((0, 0, 256, 512)), (256, 0))
        save_jpg(bk_alb, "vn_foliage_bark_albedo.jpg", 86)

    # 21-22: Saigon Pink-Terracotta Interlocking Sidewalk Bricks (gach con sau do hong)
    save_png(damp_scanned_normal(load_ph("brick_pavement_03", "nor_gl", 256), 256, 0.90, 0.34), "vn_sidewalk_brick_normal.png")
    if not normals_only:
        sw_d = tint_image(load_ph("brick_pavement_03", "diffuse", 512), (0.78, 0.48, 0.44), 0.52)
        sw_d = ImageEnhance.Contrast(sw_d).enhance(1.06)
        save_jpg(sw_d, "vn_sidewalk_brick_albedo.jpg", 88)

    # Summary & VRAM calculation (8bpp BPTC/ASTC + 1.333x mipmaps)
    files = sorted(f for f in os.listdir(OUT_DIR) if f.endswith((".jpg", ".png")))
    tot_disk = 0
    tot_vram = 0.0
    for f in files:
        p = os.path.join(OUT_DIR, f)
        sz = os.path.getsize(p)
        tot_disk += sz
        with Image.open(p) as im:
            w, h = im.size
        vram_mb = (w * h * 1.3333) / (1024.0 * 1024.0)
        tot_vram += vram_mb
        print(f"  OK {f:34s} | {w:4d}x{h:<4d} | {sz/1024:6.1f} KB | ~{vram_mb:.2f} MB VRAM")
    print(f"TOTAL: {len(files)} photorealistic PBR textures | Disk={tot_disk/1048576:.2f} MB | Est VRAM={tot_vram:.2f} MB")


if __name__ == "__main__":
    main()
