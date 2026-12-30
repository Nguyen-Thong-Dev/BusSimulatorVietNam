#!/usr/bin/env python3
"""Stage-19B QL.20 Authentic Vietnamese Market-Town Signboard, Striped Tarp & Open Shopfront Atlas Compiler.

Compiles 1 crisp, vibrant, subtly weathered 1024x1024 Square PoT baseline ICC-free JPEG:
  assets/world_vn/textures/vn_ql20_town_signs_albedo.jpg

Authority: ADR-0006 & ADR-0008 Rev 6.2/6.4/6.5
  - 100% Secular & Brand-Free: ZERO real brands, ZERO political/party/religious slogans or flags.
  - Razor-sharp Vietnamese diacritics via BeVietnamPro-Bold / Segoe UI Bold / Arial Bold.
  - Sun-calibrated physical sRGB palette (brightest whites/yellows <= 232/255) so textured PBR
    materials with baseColorFactor <= 0.84 stay crisp & vivid while passing Rev 6.2 p95 sRGB <= 0.85.

Exact UV Layout (1024x1024; Pixel Y=0 top -> V=1.0, Pixel Y=1024 bottom -> V=0.0):
  Top 768 px (4 rows x 2 cols, each 512x192 px):
    Row 0 (Y   0..192, V 0.8125..1.0000):
      Col 0 (X   0..512, U 0.0..0.5): TAP HOA TONG HOP (Red/Yellow)
      Col 1 (X 512..1024,U 0.5..1.0): VAT LIEU XAY DUNG (Navy Blue/White)
    Row 1 (Y 192..384, V 0.6250..0.8125):
      Col 0 (X   0..512, U 0.0..0.5): PHO BO - BUN BO HUE (Forest Green/Gold)
      Col 1 (X 512..1024,U 0.5..1.0): CA PHE VONG - GIAI KHAT (Warm Coffee Brown/Cream)
    Row 2 (Y 384..576, V 0.4375..0.6250):
      Col 0 (X   0..512, U 0.0..0.5): SUA XE MAY - VA VO 24/24 (Orange/Dark Blue)
      Col 1 (X 512..1024,U 0.5..1.0): NHA THUOC DAT CHUAN (Teal/White)
    Row 3 (Y 576..768, V 0.2500..0.4375):
      Col 0 (X   0..512, U 0.0..0.5): DIEN NUOC - DO GIA DUNG (Bright Yellow/Crimson)
      Col 1 (X 512..1024,U 0.5..1.0): TRAI CAY SAU RIENG - CHOM CHOM (Leaf Green/Orange)

  Bottom 256 px (1 row x 4 tiles, each 256x256 px, Y 768..1024, V 0.0000..0.2500):
    Tile 1 (X   0..256, U 0.00..0.25): Blue-and-white striped Vietnamese vinyl rain tarp
    Tile 2 (X 256..512, U 0.25..0.50): Orange-and-white striped Vietnamese vinyl rain tarp
    Tile 3 (X 512..768, U 0.50..0.75): Red-and-yellow striped Vietnamese shop tarp
    Tile 4 (X 768..1024,U 0.75..1.00): Warm welcoming lit OPEN Vietnamese shopfront interior
"""

import math
import os
import struct
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFont

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
REPO_ROOT = os.path.abspath(os.path.join(SCRIPT_DIR, "..", "..", ".."))
OUT_DIR = os.path.join(REPO_ROOT, "assets", "world_vn", "textures")
OUT_PATH = os.path.join(OUT_DIR, "vn_ql20_town_signs_albedo.jpg")

FONT_CANDIDATES_BOLD = (
    os.path.join(REPO_ROOT, "assets", "fonts", "BeVietnamPro-Bold.ttf"),
    r"C:\Windows\Fonts\segoeuib.ttf",
    r"C:\Windows\Fonts\arialbd.ttf",
)
FONT_CANDIDATES_SEMI = (
    os.path.join(REPO_ROOT, "assets", "fonts", "BeVietnamPro-SemiBold.ttf"),
    r"C:\Windows\Fonts\segoeuib.ttf",
    r"C:\Windows\Fonts\segoeui.ttf",
    r"C:\Windows\Fonts\arialbd.ttf",
)


def load_font(size: int, bold: bool = True) -> ImageFont.FreeTypeFont:
    cands = FONT_CANDIDATES_BOLD if bold else FONT_CANDIDATES_SEMI
    for fp in cands:
        if os.path.isfile(fp):
            try:
                return ImageFont.truetype(fp, int(size))
            except OSError:
                continue
    raise FileNotFoundError(f"No Vietnamese TrueType font found in {cands}")


def fit_font(draw: ImageDraw.ImageDraw, text: str, max_w: int, start_size: int, min_size: int = 13, bold: bool = True):
    sz = int(start_size)
    while sz >= min_size:
        f = load_font(sz, bold=bold)
        bb = draw.textbbox((0, 0), text, font=f)
        if (bb[2] - bb[0]) <= max_w:
            return f
        sz -= 1
    return load_font(min_size, bold=bold)


def draw_centered_text(
    draw: ImageDraw.ImageDraw,
    cx: int,
    cy: int,
    text: str,
    font,
    fill: tuple,
    shadow_fill: tuple = None,
    shadow_off: tuple = (2, 2),
) -> None:
    bb = draw.textbbox((0, 0), text, font=font)
    tw = bb[2] - bb[0]
    th = bb[3] - bb[1]
    tx = int(round(cx - tw * 0.5 - bb[0]))
    ty = int(round(cy - th * 0.5 - bb[1]))
    if shadow_fill is not None:
        draw.text((tx + shadow_off[0], ty + shadow_off[1]), text, font=font, fill=shadow_fill)
    draw.text((tx, ty), text, font=font, fill=fill)


def add_outdoor_sign_weathering(panel: Image.Image, seed: int = 0) -> Image.Image:
    """Apply subtle outdoor Vietnamese vinyl/aluminum micro-grain and top-edge dust weathering."""
    arr = np.asarray(panel, dtype=np.float32)
    h, w, _ = arr.shape
    rng = np.random.default_rng(seed)

    # Subtle brushed aluminum / taut vinyl micro-texture (+/- 3.5%)
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    fine = rng.normal(0.0, 2.2, size=(h, w, 1)).astype(np.float32)
    horiz_rib = (np.sin(yy * (2.0 * math.pi / 16.0)) * 1.4)[:, :, None]
    # Gentle outdoor top rain-streak patina along the top 22 px only (keeps text razor crisp!)
    streak_x = 0.5 + 0.5 * np.sin(xx * 0.14 + seed * 1.7) * np.cos(xx * 0.061 - seed * 0.9)
    top_fade = np.clip(1.0 - yy / 26.0, 0.0, 1.0) ** 1.7
    bot_fade = np.clip((yy - (h - 14.0)) / 14.0, 0.0, 1.0) ** 1.5
    dust_mul = 1.0 - (0.095 * top_fade * (0.55 + 0.45 * streak_x) + 0.055 * bot_fade)
    # Soft sunlit center-top sheen across the taut signboard face
    sheen = 1.0 + 0.03 * np.sin((xx / max(1.0, w)) * math.pi) * np.sin((yy / max(1.0, h)) * math.pi)

    out = arr * dust_mul[:, :, None] * sheen[:, :, None] + fine + horiz_rib
    out = np.clip(out, 0.0, 232.0)  # Sun-calibrated physical sRGB cap (ADR-0008 Rev 6.2)
    return Image.fromarray(out.astype(np.uint8), "RGB")


def render_sign_panel(
    title: str,
    subtitle: str,
    bg_top: tuple,
    bg_bot: tuple,
    band_col: tuple,
    border_col: tuple,
    inner_border_col: tuple,
    title_col: tuple,
    title_shadow: tuple,
    sub_col: tuple,
    seed: int,
    icon_kind: str = None,
) -> Image.Image:
    """Render one crisp 512x192 Vietnamese QL.20 commercial shop signboard."""
    w, h = 512, 192
    # Vertical subtle studio gradient for outdoor signboard depth
    y_t = np.linspace(0.0, 1.0, h, dtype=np.float32)[:, None, None]
    c0 = np.array(bg_top, dtype=np.float32)[None, None, :]
    c1 = np.array(bg_bot, dtype=np.float32)[None, None, :]
    grad = np.broadcast_to(c0 * (1.0 - y_t) + c1 * y_t, (h, w, 3)).astype(np.uint8)
    panel = Image.fromarray(grad, "RGB")
    d = ImageDraw.Draw(panel)

    # Lower contrasting ribbon band for crisp subtitle readability
    band_y0 = 122
    d.rectangle([8, band_y0, w - 9, h - 9], fill=band_col)
    d.line([10, band_y0, w - 11, band_y0], fill=border_col, width=3)

    # Outer brushed aluminum frame + bold colored inner double border
    d.rectangle([0, 0, w - 1, h - 1], outline=(146, 152, 156), width=5)
    d.rectangle([6, 6, w - 7, h - 7], outline=border_col, width=4)
    d.rectangle([13, 13, w - 14, h - 14], outline=inner_border_col, width=2)

    # Corner metal frame rivet dots (authentic Vietnamese iron-frame Hiflex signboard)
    for rx, ry in ((11, 11), (w - 12, 11), (11, h - 12), (w - 12, h - 12)):
        d.ellipse([rx - 3, ry - 3, rx + 3, ry + 3], fill=(185, 190, 194), outline=(72, 78, 84))

    # Optional neutral geometric pharmacy / repair / orchard emblem on left
    text_cx = w // 2
    max_title_w = w - 44
    if icon_kind == "pharmacy":
        # Neutral standard VN pharmacy plus-cross emblem (zero brand marks)
        ix, iy = 42, 66
        d.rounded_rectangle([ix - 20, iy - 20, ix + 20, iy + 20], radius=6, fill=(224, 230, 228), outline=border_col, width=2)
        d.rectangle([ix - 5, iy - 13, ix + 5, iy + 13], fill=(18, 128, 118))
        d.rectangle([ix - 13, iy - 5, ix + 13, iy + 5], fill=(18, 128, 118))
        text_cx = w // 2 + 28
        max_title_w = w - 110
    elif icon_kind == "fruit":
        # Subtle decorative gold diamond accents flanking title
        for dx in (22, w - 22):
            d.polygon([(dx, 58), (dx + 6, 66), (dx, 74), (dx - 6, 66)], fill=border_col)
        max_title_w = w - 66

    f_title = fit_font(d, title, max_w=max_title_w, start_size=36, min_size=22, bold=True)
    f_sub = fit_font(d, subtitle, max_w=w - 40, start_size=19, min_size=13, bold=False)

    draw_centered_text(d, text_cx, 66, title, f_title, fill=title_col, shadow_fill=title_shadow, shadow_off=(2, 2))
    draw_centered_text(d, w // 2, 152, subtitle, f_sub, fill=sub_col, shadow_fill=None)

    return add_outdoor_sign_weathering(panel, seed=seed)


def render_striped_tarp_tile(col_a: tuple, col_b: tuple, n_stripes: int = 8, seed: int = 100) -> Image.Image:
    """Render a 256x256 seamless-X woven Vietnamese striped vinyl rain tarp (bat soc)."""
    sz = 256
    arr = np.zeros((sz, sz, 3), dtype=np.float32)
    yy, xx = np.mgrid[0:sz, 0:sz].astype(np.float32)

    stripe_w = sz / float(n_stripes)
    stripe_idx = np.floor(xx / stripe_w).astype(np.int32)
    is_a = (stripe_idx % 2) == 0

    # Soft anti-aliased stripe boundary + woven tarpaulin cross-hatch texture
    for c in range(3):
        arr[:, :, c] = np.where(is_a, float(col_a[c]), float(col_b[c]))

    # Subtle woven polyethylene cross-weave + fabric drape waves
    weave = 1.0 + 0.025 * np.sin(xx * (2.0 * math.pi / 4.0)) * np.sin(yy * (2.0 * math.pi / 4.0))
    drape = 1.0 + 0.045 * np.sin(xx * (2.0 * math.pi / stripe_w) + 0.5)
    # Subtle rain-faded top / dusty bottom valance hem with stitched seam line
    grad_y = 0.94 + 0.08 * np.sin((yy / sz) * math.pi)
    rng = np.random.default_rng(seed)
    grain = rng.normal(0.0, 2.0, size=(sz, sz, 1)).astype(np.float32)

    arr = arr * weave[:, :, None] * drape[:, :, None] * grad_y[:, :, None] + grain

    # Horizontal heat-welded seam band near lower valance (Y = 216..226)
    arr[218:223, :, :] *= 0.78
    arr[223:226, :, :] *= 1.06

    # Clean scalloped / hemmed lower edge shadow (Y = 248..256)
    arr[248:, :, :] *= 0.84

    arr = np.clip(arr, 0.0, 228.0)
    im = Image.fromarray(arr.astype(np.uint8), "RGB")
    d = ImageDraw.Draw(im)
    # Small metal reinforcement eyelets along lower hem every 64 px
    for ex in (32, 96, 160, 224):
        d.ellipse([ex - 4, 234, ex + 4, 242], fill=(72, 76, 80), outline=(176, 180, 184))
    return im


def render_open_shopfront_interior_tile(seed: int = 404) -> Image.Image:
    """Render Tile 4 (256x256): Photorealistic warm-lit OPEN Vietnamese shopfront interior.

    Softly shaded ceiling fluorescent tube, cream painted interior walls with perspective depth,
    warmly stocked shelving racks with shaded packaging & bottles (zero harsh cartoon outlines),
    glass-front aluminum counter (tu kinh) with sunlit highlights, and clean ceramic tile floor.
    """
    from PIL import ImageFilter

    sz = 256
    im = Image.new("RGB", (sz, sz), (176, 160, 134))
    d = ImageDraw.Draw(im)

    # 1. Perspective Ceiling, Warm Cream Back Wall & Side Return Walls
    d.rectangle([0, 0, sz, 40], fill=(170, 162, 142))
    d.rectangle([0, 40, sz, 198], fill=(192, 178, 146))
    # Side wall perspective shading (smooth depth cue into recessed interior)
    d.polygon([(0, 0), (24, 40), (24, 198), (0, 256)], fill=(142, 132, 110))
    d.polygon([(sz, 0), (sz - 24, 40), (sz - 24, 198), (sz, 256)], fill=(142, 132, 110))
    # Ceiling fluorescent tube fixture + soft light halo
    d.rectangle([42, 10, 214, 24], fill=(214, 206, 184))
    d.rectangle([48, 13, 208, 21], fill=(232, 228, 210))

    # Ceramic checkered Vietnamese tile floor (soft grout lines, no harsh black)
    d.rectangle([0, 198, sz, sz], fill=(168, 158, 140))
    tile_cols = 8
    for row_i, (y0, y1) in enumerate(((198, 212), (212, 232), (232, 256))):
        for ci in range(tile_cols):
            x0 = int(ci * (sz / tile_cols))
            x1 = int((ci + 1) * (sz / tile_cols))
            col = (188, 180, 162) if ((row_i + ci) % 2 == 0) else (154, 144, 128)
            d.rectangle([x0, y0, x1, y1], fill=col, outline=(136, 128, 116))

    # 2. Stocked Wooden/Steel Wall Shelving Rack (X 26..230, Y 46..162) — soft shaded goods!
    d.rectangle([26, 46, 230, 164], fill=(104, 88, 68))
    shelf_ys = (48, 76, 104, 132, 160)
    rng = np.random.default_rng(seed)
    item_palette = [
        (188, 52, 44),   # Red snack/spice box
        (208, 170, 48),  # Yellow noodle/oil pack
        (48, 130, 72),   # Green tea/bottle pack
        (46, 104, 168),  # Blue drink/household pack
        (204, 106, 42),  # Orange beverage carton
        (206, 198, 178), # Cream milk/rice jar
        (152, 68, 108),  # Plum/berry snack bag
        (58, 138, 134),  # Teal household box
    ]
    for si in range(len(shelf_ys) - 1):
        y_top = shelf_ys[si] + 4
        y_bot = shelf_ys[si + 1] - 2
        # Soft recessed shelf cavity + under-shelf shadow band
        d.rectangle([30, y_top - 2, 226, y_bot], fill=(74, 62, 50))
        d.rectangle([30, y_top - 2, 226, y_top + 4], fill=(54, 46, 38))
        cx = 33
        while cx < 216:
            iw = int(rng.integers(9, 18))
            if cx + iw > 224:
                iw = 224 - cx
            ih = int(rng.integers(int((y_bot - y_top) * 0.60), int(y_bot - y_top)))
            col = item_palette[int(rng.integers(0, len(item_palette)))]
            iy0 = y_bot - ih
            # Soft shaded packaging body (lighter left highlight, darker right shade)
            hi_col = tuple(min(228, int(c * 1.12)) for c in col)
            sh_col = tuple(max(24, int(c * 0.76)) for c in col)
            d.rectangle([cx, iy0, cx + iw - 1, y_bot], fill=col)
            d.rectangle([cx, iy0, cx + max(2, iw // 4), y_bot], fill=hi_col)
            d.rectangle([cx + iw - max(2, iw // 4), iy0, cx + iw - 1, y_bot], fill=sh_col)
            # Subtle neutral label band across item (zero brand text!)
            ly0 = iy0 + max(2, ih // 3)
            ly1 = min(y_bot - 2, ly0 + max(3, ih // 4))
            lbl_col = (218, 212, 196) if (col[0] + col[1] + col[2]) < 410 else (158, 46, 38)
            d.rectangle([cx + 2, ly0, cx + iw - 3, ly1], fill=lbl_col)
            cx += iw + 2
        # Shaded wooden shelf plank
        d.rectangle([26, y_bot, 230, y_bot + 3], fill=(162, 130, 88))
        d.rectangle([26, y_bot + 3, 230, y_bot + 5], fill=(92, 72, 48))

    # Vertical shelf stanchions
    for vx in (28, 94, 162, 228):
        d.rectangle([vx - 2, 46, vx + 2, 164], fill=(84, 70, 54))

    # 3. Warm Foreground Aluminum & Glass Shop Counter (tu kinh, Y 162..218) + Countertop Displays
    # Subtle floor contact shadow beneath counter
    d.rectangle([16, 214, 240, 222], fill=(102, 92, 78))
    # Aluminum counter body
    d.rectangle([18, 164, 238, 216], fill=(176, 170, 158))
    d.rectangle([18, 164, 238, 167], fill=(208, 204, 194))
    # Glass display cabinet upper bay (soft tinted glass over warm interior goods)
    d.rectangle([24, 169, 152, 194], fill=(122, 142, 140))
    for gi, gx in enumerate((30, 50, 70, 92, 114, 134)):
        gcol = item_palette[(gi * 3 + 1) % len(item_palette)]
        d.rectangle([gx, 178, gx + 14, 192], fill=gcol)
    # Soft diagonal glass reflection streak
    d.line([36, 193, 58, 170], fill=(198, 212, 210), width=3)
    d.line([106, 193, 128, 170], fill=(198, 212, 210), width=2)
    # Lower painted teal-green wooden counter front + right wooden service desk
    d.rectangle([24, 197, 152, 213], fill=(64, 114, 106))
    d.rectangle([158, 169, 232, 213], fill=(148, 116, 80))
    # Countertop red drink crate, warm fruit bowl, tea thermos & glass candy jars
    d.rectangle([166, 148, 202, 165], fill=(184, 48, 42))
    d.rectangle([168, 151, 200, 154], fill=(208, 84, 72))
    d.ellipse([205, 149, 230, 165], fill=(206, 140, 42))
    d.rectangle([34, 146, 52, 164], fill=(202, 190, 162))
    d.rectangle([58, 150, 74, 164], fill=(56, 132, 84))

    # Slight photographic anti-alias soften so pixel edges feel like a real recessed shop photo
    im = im.filter(ImageFilter.GaussianBlur(radius=0.55))

    # 4. Warm Overhead Radial Lighting Falloff + Subtle Natural Camera Grain
    arr = np.asarray(im, dtype=np.float32)
    yy, xx = np.mgrid[0:sz, 0:sz].astype(np.float32)
    dx = (xx - 128.0) / 140.0
    dy = (yy - 66.0) / 180.0
    dist2 = dx * dx + dy * dy
    warm_glow = np.clip(1.18 - 0.42 * dist2, 0.68, 1.18)
    # Soft incandescent halo directly below ceiling tube
    tube_halo = 0.14 * np.exp(-((yy - 24.0) / 30.0) ** 2 - ((xx - 128.0) / 96.0) ** 2)
    tint = np.array([1.05, 1.00, 0.90], dtype=np.float32)[None, None, :]
    noise = rng.normal(0.0, 2.2, size=(sz, sz, 1)).astype(np.float32)
    out = np.clip(arr * (warm_glow + tube_halo)[:, :, None] * tint + noise, 0.0, 230.0)
    return Image.fromarray(out.astype(np.uint8), "RGB")


def verify_baseline_no_icc_jpeg(path: str) -> None:
    with open(path, "rb") as f:
        data = f.read()
    assert data.startswith(b"\xff\xd8"), f"Bad JPEG SOI: {path}"
    assert b"ICC_PROFILE" not in data, f"ICC_PROFILE embedded in {path}"
    i = 2
    found_sof0 = False
    while i < len(data) - 4:
        if data[i] != 0xFF:
            i += 1
            continue
        while i < len(data) and data[i] == 0xFF:
            i += 1
        marker = data[i]
        i += 1
        if marker in (0xD8, 0xD9, 0x01) or (0xD0 <= marker <= 0xD7):
            continue
        if marker == 0xDA:
            break
        seg_len = struct.unpack_from(">H", data, i)[0]
        if marker == 0xC0:
            found_sof0 = True
        elif marker == 0xC2:
            raise AssertionError(f"Progressive JPEG SOF2 forbidden: {path}")
        i += seg_len
    assert found_sof0, f"Missing baseline SOF0 in {path}"


def compile_atlas() -> str:
    os.makedirs(OUT_DIR, exist_ok=True)
    atlas = Image.new("RGB", (1024, 1024), (60, 60, 60))

    # 8 Authentic Vibrant Vietnamese QL.20 Shop Signboards (Top 768 px: 4 rows x 2 cols, 512x192 px each)
    sign_specs = [
        # Row 0 Col 0: Red/Yellow
        (
            0, 0,
            "T\u1ea0P H\u00d3A T\u1ed4NG H\u1ee2P",
            "B\u00c1CH H\u00d3A \u2022 N\u01af\u1edaC GI\u1ea2I KH\u00c1T \u2022 GIA V\u1eca",
            (188, 30, 28), (154, 22, 22), (126, 18, 18),
            (230, 194, 42), (222, 206, 128),
            (232, 202, 46), (82, 10, 10), (230, 226, 214),
            11, None,
        ),
        # Row 0 Col 1: Navy Blue/White
        (
            1, 0,
            "V\u1eacT LI\u1ec6U X\u00c2Y D\u1ef0NG",
            "XI M\u0102NG \u2022 S\u1eaeT TH\u00c9P \u2022 G\u1ea0CH MEN \u2022 T\u00d4N L\u1ea0NH",
            (24, 68, 134), (16, 48, 102), (14, 38, 82),
            (224, 228, 230), (112, 174, 222),
            (230, 232, 232), (10, 24, 52), (230, 202, 72),
            22, None,
        ),
        # Row 1 Col 0: Forest Green/Gold
        (
            0, 1,
            "PH\u1ede B\u00d2 - B\u00daN B\u00d2 HU\u1ebe",
            "C\u01a0M T\u1ea4M \u2022 H\u1ee6 TI\u1ebeU \u2022 B\u00c1NH M\u00cc S\u00c1NG",
            (24, 102, 54), (16, 74, 38), (14, 58, 30),
            (226, 188, 56), (164, 194, 122),
            (232, 200, 66), (8, 36, 18), (230, 226, 210),
            33, None,
        ),
        # Row 1 Col 1: Warm Coffee Brown/Cream
        (
            1, 1,
            "C\u00c0 PH\u00ca V\u00d5NG - GI\u1ea2I KH\u00c1T",
            "TR\u00c0 \u0110\u00c1 \u2022 N\u01af\u1edaC M\u00cdA \u2022 NGH\u1ec8 CH\u00c2N",
            (92, 52, 28), (64, 36, 18), (48, 26, 14),
            (220, 192, 134), (168, 130, 82),
            (232, 220, 192), (32, 16, 8), (226, 202, 132),
            44, None,
        ),
        # Row 2 Col 0: Orange/Dark Blue
        (
            0, 2,
            "S\u1eecA XE M\u00c1Y - V\u00c1 V\u1ece 24/24",
            "THAY NH\u1edaT \u2022 R\u1eecA XE \u2022 PH\u1ee4 T\u00d9NG",
            (212, 92, 24), (186, 72, 18), (22, 48, 94),
            (228, 224, 206), (26, 56, 106),
            (232, 232, 226), (92, 34, 8), (232, 208, 98),
            55, None,
        ),
        # Row 2 Col 1: Teal/White
        (
            1, 2,
            "NH\u00c0 THU\u1ed0C \u0110\u1ea0T CHU\u1ea8N",
            "D\u01af\u1ee2C PH\u1ea8M \u2022 CH\u0102M S\u00d3C S\u1ee8C KH\u1eceE",
            (18, 126, 126), (14, 98, 102), (224, 228, 226),
            (226, 230, 228), (118, 196, 190),
            (232, 232, 230), (8, 56, 58), (16, 94, 98),
            66, "pharmacy",
        ),
        # Row 3 Col 0: Bright Yellow/Crimson
        (
            0, 3,
            "\u0110I\u1ec6N N\u01af\u1edaC - \u0110\u1ed2 GIA D\u1ee4NG",
            "\u1ed0NG NH\u1ef0A \u2022 B\u00d3NG \u0110\u00c8N \u2022 M\u00c1Y B\u01a0M",
            (224, 184, 42), (206, 162, 30), (176, 28, 28),
            (176, 28, 28), (230, 214, 128),
            (172, 22, 24), (230, 214, 128), (232, 228, 214),
            77, None,
        ),
        # Row 3 Col 1: Leaf Green/Orange
        (
            1, 3,
            "TR\u00c1I C\u00c2Y S\u1ea6U RI\u00caNG - CH\u00d4M CH\u00d4M",
            "\u0110\u1eb6C S\u1ea2N V\u01af\u1edcN NH\u00c0 \u2022 T\u01af\u01a0I M\u1ed6I NG\u00c0Y",
            (46, 124, 48), (32, 98, 36), (206, 94, 24),
            (230, 192, 54), (166, 206, 118),
            (232, 214, 94), (16, 52, 18), (232, 228, 216),
            88, "fruit",
        ),
    ]

    for col, row, title, subtitle, bg_t, bg_b, band, bdr, ibdr, tcol, tsh, scol, sd, ikind in sign_specs:
        panel = render_sign_panel(
            title=title, subtitle=subtitle,
            bg_top=bg_t, bg_bot=bg_b, band_col=band,
            border_col=bdr, inner_border_col=ibdr,
            title_col=tcol, title_shadow=tsh, sub_col=scol,
            seed=sd, icon_kind=ikind,
        )
        atlas.paste(panel, (col * 512, row * 192))

    # Bottom 256 px (1 row x 4 tiles, 256x256 px each): 3 Striped Vinyl Tarps + 1 Warm Open Shopfront Interior
    tile_1 = render_striped_tarp_tile((26, 98, 182), (222, 224, 220), n_stripes=8, seed=101)   # Blue-white
    tile_2 = render_striped_tarp_tile((216, 92, 26), (224, 222, 214), n_stripes=8, seed=202)   # Orange-white
    tile_3 = render_striped_tarp_tile((192, 36, 32), (224, 186, 40), n_stripes=8, seed=303)    # Red-yellow
    tile_4 = render_open_shopfront_interior_tile(seed=404)                                     # Warm open shop interior

    atlas.paste(tile_1, (0, 768))
    atlas.paste(tile_2, (256, 768))
    atlas.paste(tile_3, (512, 768))
    atlas.paste(tile_4, (768, 768))

    atlas.save(OUT_PATH, format="JPEG", quality=88, subsampling=0, optimize=True, progressive=False)
    verify_baseline_no_icc_jpeg(OUT_PATH)

    sz_kb = os.path.getsize(OUT_PATH) / 1024.0
    arr = np.asarray(atlas, dtype=np.float32) / 255.0
    p95 = float(np.percentile(arr.max(axis=2), 95))
    print(f"[OK] Compiled {OUT_PATH} | 1024x1024 | {sz_kb:.1f} KB | raw_p95_sRGB={p95:.3f} | baseline ICC-free JPEG")
    return OUT_PATH


if __name__ == "__main__":
    compile_atlas()
