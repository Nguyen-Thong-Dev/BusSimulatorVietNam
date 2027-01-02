#!/usr/bin/env python3
"""Procedural Square PoT PBR Texture Generator for Bus Simulator Viet Nam (v0.2.0).

Generates 14 strictly Square Power-of-Two VRAM-optimized textures in assets/world_vn/textures/:
  Building Atlas (shared across all 5 modular VN buildings):
    1. vn_buildings_atlas_albedo.jpg      (1024x1024 sRGB, ICC-free Baseline JPEG q=88, 4:4:4)
    2. vn_buildings_atlas_normal.png      (512x512 Non-Color OpenGL tangent-space normal)
    3. vn_buildings_atlas_orm.png         (512x512 Non-Color R=AO, G=Roughness, B=Metallic)
    4. vn_buildings_atlas_emissive.png    (512x512 sRGB night windows & backlit signage)
  Hero Landmarks, Fuel, Barrier & QCVN Gantry:
    5. vn_landmarks_signs_albedo.jpg      (1024x1024 sRGB: BXMD Moi, VN-OIL, Fuel Pumps, Barrier)
    6. vn_landmarks_signs_emissive.png    (512x512 sRGB bright night glow for terminal/fuel/totem)
    7. vn_qcvn_gantry_albedo.jpg          (1024x1024 sRGB: QCVN 41:2019 highway overhead boards)
    8. vn_qcvn_gantry_emissive.png        (512x512 sRGB retro-reflective night glow)
    9. vn_concrete_arch_albedo.jpg        (512x512 sRGB: bridge girder, deck, glass, metal, pole)
   10. vn_concrete_arch_normal.png        (512x512 Non-Color architectural normal map)
   11. vn_concrete_arch_orm.png           (256x256 Non-Color R=AO, G=Roughness, B=Metallic)
   12. vn_concrete_arch_emissive.png      (256x256 sRGB warm terminal/kiosk & LED glow)
  Lowland Biome Foliage:
   13. vn_foliage_atlas_rgba.png          (512x512 sRGB+Alpha PNG w/ edge dilation for alphaMode=MASK)
   14. vn_foliage_bark_albedo.jpg         (256x256 sRGB tropical bark + banana pseudostem)

Requires system Python with Pillow + NumPy. Zero forbidden emojis. 100% ADR-0006 original commercial names.
"""

import math
import os
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
OUT_DIR = os.path.join(REPO_ROOT, "assets", "world_vn", "textures")
FONT_BOLD = os.path.join(REPO_ROOT, "assets", "fonts", "BeVietnamPro-Bold.ttf")
FONT_SEMI = os.path.join(REPO_ROOT, "assets", "fonts", "BeVietnamPro-SemiBold.ttf")

os.makedirs(OUT_DIR, exist_ok=True)


def get_font(size: int, bold: bool = True):
    """Load bundled BeVietnamPro font with portable fallback to ImageFont.load_default()."""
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


def resize_square(img: Image.Image, target_size: int) -> Image.Image:
    """Cleanly downsample a square texture to target_size using high-quality LANCZOS."""
    if img.size == (target_size, target_size):
        return img
    return img.resize((target_size, target_size), resample=Image.Resampling.LANCZOS)


def resize_normal_map(img_rgb: Image.Image, target_size: int) -> Image.Image:
    """Downsample an OpenGL tangent-space Normal map and strictly re-normalize unit vectors."""
    resized = resize_square(img_rgb.convert("RGB"), target_size)
    arr = np.asarray(resized, dtype=np.float32) / 255.0 * 2.0 - 1.0
    arr[:, :, 2] = np.maximum(arr[:, :, 2], 0.05)
    inv_len = 1.0 / np.sqrt(np.sum(arr * arr, axis=-1, keepdims=True) + 1e-8)
    unit_rgb = np.clip((arr * inv_len * 0.5 + 0.5) * 255.0, 0.0, 255.0).astype(np.uint8)
    return Image.fromarray(unit_rgb, mode="RGB")


def save_jpeg_clean(img_rgb: Image.Image, path: str, quality: int = 88) -> None:
    """Save ICC-free Baseline JPEG (quality=88, subsampling=0) strictly Square PoT."""
    w, h = img_rgb.size
    assert w == h and (w & (w - 1)) == 0, f"Non-square/non-PoT texture {path}: {w}x{h}"
    rgb = img_rgb.convert("RGB")
    rgb.save(path, format="JPEG", quality=quality, subsampling=0, optimize=True, progressive=False)


def save_png_clean(img: Image.Image, path: str) -> None:
    """Save lossless Square PoT PNG."""
    w, h = img.size
    assert w == h and (w & (w - 1)) == 0, f"Non-square/non-PoT texture {path}: {w}x{h}"
    img.save(path, format="PNG", optimize=True)


def fbm_noise(h: int, w: int, seed: int = 42, octaves=(16, 32, 64, 128)) -> np.ndarray:
    """Fast deterministic multi-octave tileable value noise in [0, 1]."""
    rng = np.random.default_rng(seed)
    acc = np.zeros((h, w), dtype=np.float32)
    weight_sum = 0.0
    for idx, grid in enumerate(octaves):
        gh = max(2, min(h, grid))
        gw = max(2, min(w, grid))
        base = rng.random((gh, gw), dtype=np.float32)
        pil_n = Image.fromarray((base * 255.0).astype(np.uint8), mode="L").resize(
            (w, h), resample=Image.Resampling.BICUBIC
        )
        wt = 0.55 ** idx
        acc += (np.asarray(pil_n, dtype=np.float32) / 255.0) * wt
        weight_sum += wt
    return np.clip(acc / max(weight_sum, 1e-6), 0.0, 1.0)


def height_to_normal(hmap: np.ndarray, strength: float = 2.5, wrap: bool = False) -> Image.Image:
    """Convert top-down 2D heightmap [0..1] to OpenGL tangent-space Normal RGB PNG."""
    if wrap:
        dx = 0.5 * (np.roll(hmap, -1, axis=1) - np.roll(hmap, 1, axis=1))
        dy_down = 0.5 * (np.roll(hmap, -1, axis=0) - np.roll(hmap, 1, axis=0))
    else:
        dx = np.zeros_like(hmap, dtype=np.float32)
        dy_down = np.zeros_like(hmap, dtype=np.float32)
        dx[:, 1:-1] = 0.5 * (hmap[:, 2:] - hmap[:, :-2])
        dy_down[1:-1, :] = 0.5 * (hmap[2:, :] - hmap[:-2, :])
    nx = -dx * strength
    ny = dy_down * strength
    nz = np.ones_like(hmap, dtype=np.float32)
    inv_len = 1.0 / np.sqrt(nx * nx + ny * ny + nz * nz + 1e-8)
    rgb = np.stack([
        (nx * inv_len * 0.5 + 0.5) * 255.0,
        (ny * inv_len * 0.5 + 0.5) * 255.0,
        (nz * inv_len * 0.5 + 0.5) * 255.0,
    ], axis=-1)
    return Image.fromarray(np.clip(rgb, 0, 255).astype(np.uint8), mode="RGB")


def dilate_alpha_edges(rgba: np.ndarray, iterations: int = 16) -> np.ndarray:
    """Bleed opaque RGB into alpha==0 pixels to prevent dark mipmap halos on MASK foliage."""
    out = rgba.copy()
    rgb = out[:, :, :3].astype(np.float32)
    mask = out[:, :, 3] > 24
    for _ in range(iterations):
        if mask.all():
            break
        acc_rgb = np.zeros_like(rgb)
        acc_cnt = np.zeros(mask.shape, dtype=np.float32)
        for dy, dx in ((-1, 0), (1, 0), (0, -1), (0, 1), (-1, -1), (-1, 1), (1, -1), (1, 1)):
            s_mask = np.roll(np.roll(mask, dy, axis=0), dx, axis=1)
            s_rgb = np.roll(np.roll(rgb, dy, axis=0), dx, axis=1)
            acc_rgb += s_rgb * s_mask[:, :, None]
            acc_cnt += s_mask.astype(np.float32)
        fill = (~mask) & (acc_cnt > 0.5)
        if not fill.any():
            break
        rgb[fill] = acc_rgb[fill] / acc_cnt[fill, None]
        mask = mask | fill
    out[:, :, :3] = np.clip(rgb, 0, 255).astype(np.uint8)
    return out


def draw_centered_text(draw: ImageDraw.ImageDraw, box, text: str, font, fill, stroke_w=0, stroke_fill=(0, 0, 0)):
    x0, y0, x1, y1 = box
    bbox = draw.textbbox((0, 0), text, font=font, stroke_width=stroke_w)
    tw = bbox[2] - bbox[0]
    th = bbox[3] - bbox[1]
    tx = x0 + (x1 - x0 - tw) * 0.5 - bbox[0]
    ty = y0 + (y1 - y0 - th) * 0.5 - bbox[1]
    draw.text((tx, ty), text, font=font, fill=fill, stroke_width=stroke_w, stroke_fill=stroke_fill)


def add_stucco_grain(arr_rgb: np.ndarray, noise: np.ndarray, box, amp: float = 14.0, streak: bool = True):
    x0, y0, x1, y1 = box
    sub = arr_rgb[y0:y1, x0:x1].astype(np.float32)
    n = (noise[y0:y1, x0:x1] - 0.5) * amp
    sub += n[:, :, None]
    if streak:
        h = y1 - y0
        w = x1 - x0
        yy = np.linspace(0.0, 1.0, h, dtype=np.float32)[:, None]
        # Subtle tropical rain streaks near top & damp near bottom
        col_n = noise[y0:y0 + 1, x0:x1]
        top_stain = np.exp(-yy * 8.0) * (0.4 + 0.6 * col_n) * -18.0
        bot_stain = np.exp(-(1.0 - yy) * 10.0) * (0.4 + 0.6 * col_n) * -14.0
        sub += (top_stain + bot_stain)[:, :, None]
    arr_rgb[y0:y1, x0:x1] = np.clip(sub, 0, 255).astype(np.uint8)


# ===========================================================================
# 1. SHARED 2048x2048 VIETNAMESE BUILDINGS PBR ATLAS
# ===========================================================================
def build_vn_buildings_atlas():
    S = 2048
    T = 512
    albedo = Image.new("RGB", (S, S), (195, 185, 168))
    emissive = Image.new("RGB", (S, S), (0, 0, 0))
    # Heightmap [0..1] for normal map
    hmap = np.full((S, S), 0.50, dtype=np.float32)
    # ORM: R=AO (235), G=Roughness (210 ~ 0.82), B=Metallic (0)
    orm = np.zeros((S, S, 3), dtype=np.uint8)
    orm[:, :, 0] = 235
    orm[:, :, 1] = 212
    orm[:, :, 2] = 0

    da = ImageDraw.Draw(albedo)
    de = ImageDraw.Draw(emissive)

    noise = fbm_noise(S, S, seed=101, octaves=(24, 64, 160, 384))

    def set_orm(x0, y0, x1, y1, ao=None, rough=None, metal=None):
        if ao is not None:
            orm[y0:y1, x0:x1, 0] = ao
        if rough is not None:
            orm[y0:y1, x0:x1, 1] = rough
        if metal is not None:
            orm[y0:y1, x0:x1, 2] = metal

    def set_h(x0, y0, x1, y1, val):
        hmap[y0:y1, x0:x1] = val

    # -----------------------------------------------------------------------
    # ROW 0 (y=0..512): Ground-Floor VN Shopfronts
    # -----------------------------------------------------------------------

    # --- Tile (0,0): PHO GIA TRUYEN ---
    x0, y0 = 0, 0
    da.rectangle([x0, y0, x0 + T, y0 + T], fill=(214, 202, 180))
    # Crimson signboard
    da.rectangle([x0 + 10, y0 + 12, x0 + T - 10, y0 + 148], fill=(168, 22, 24), outline=(238, 198, 72), width=5)
    de.rectangle([x0 + 16, y0 + 18, x0 + T - 16, y0 + 142], fill=(95, 16, 14))
    f_big = get_font(44, True)
    f_sub = get_font(19, False)
    draw_centered_text(da, (x0 + 16, y0 + 22, x0 + T - 16, y0 + 96), "PHỞ GIA TRUYỀN", f_big, (255, 232, 92), 2, (80, 10, 10))
    draw_centered_text(de, (x0 + 16, y0 + 22, x0 + T - 16, y0 + 96), "PHỞ GIA TRUYỀN", f_big, (230, 195, 70))
    draw_centered_text(da, (x0 + 16, y0 + 96, x0 + T - 16, y0 + 138), "TÁI - NẠM - GẦU  |  ĐẶC SẢN SÀI GÒN", f_sub, (250, 244, 230))
    draw_centered_text(de, (x0 + 16, y0 + 96, x0 + T - 16, y0 + 138), "TÁI - NẠM - GẦU  |  ĐẶC SẢN SÀI GÒN", f_sub, (180, 170, 150))
    set_orm(x0 + 10, y0 + 12, x0 + T - 10, y0 + 148, ao=245, rough=105, metal=15)
    set_h(x0 + 10, y0 + 12, x0 + T - 10, y0 + 148, 0.72)

    # Striped green-white awning valence
    for sx in range(0, T, 32):
        col = (26, 108, 62) if (sx // 32) % 2 == 0 else (232, 232, 222)
        da.rectangle([x0 + sx, y0 + 150, min(x0 + T, x0 + sx + 32), y0 + 206], fill=col)
    set_h(x0, y0 + 150, x0 + T, y0 + 206, 0.65)
    # Recessed bright shop interior
    da.rectangle([x0 + 34, y0 + 210, x0 + T - 34, y0 + 486], fill=(116, 134, 132))
    da.rectangle([x0 + 42, y0 + 218, x0 + T - 42, y0 + 375], fill=(228, 218, 192))
    da.rectangle([x0 + 42, y0 + 375, x0 + T - 42, y0 + 486], fill=(142, 166, 158))
    # Warm night fluorescent shopfront interior
    de.rectangle([x0 + 46, y0 + 222, x0 + T - 46, y0 + 465], fill=(195, 168, 118))
    # Stainless noodle cart & glass display cabinet
    da.rectangle([x0 + 70, y0 + 318, x0 + 230, y0 + 482], fill=(178, 186, 192), outline=(88, 94, 102), width=3)
    da.rectangle([x0 + 78, y0 + 326, x0 + 222, y0 + 402], fill=(198, 224, 230), outline=(92, 98, 104), width=2)
    # Folded iron accordion gate on sides
    for gx in (x0 + 36, x0 + T - 68):
        da.rectangle([gx, y0 + 210, gx + 32, y0 + 486], fill=(56, 86, 78))
        for gy in range(y0 + 216, y0 + 480, 26):
            da.line([(gx + 2, gy), (gx + 30, gy + 20)], fill=(34, 52, 48), width=3)
            da.line([(gx + 30, gy), (gx + 2, gy + 20)], fill=(34, 52, 48), width=3)
    da.rectangle([x0, y0 + 486, x0 + T, y0 + T], fill=(156, 152, 144))
    set_h(x0 + 34, y0 + 210, x0 + T - 34, y0 + 486, 0.25)
    set_orm(x0 + 34, y0 + 210, x0 + T - 34, y0 + 486, ao=170, rough=95, metal=40)

    # --- Tile (1,0): CA PHE CAO NGUYEN ---
    x0, y0 = T, 0
    da.rectangle([x0, y0, x0 + T, y0 + T], fill=(196, 190, 180))
    # Espresso & gold cafe fascia
    da.rectangle([x0 + 10, y0 + 12, x0 + T - 10, y0 + 148], fill=(48, 32, 24), outline=(212, 162, 74), width=5)
    de.rectangle([x0 + 16, y0 + 18, x0 + T - 16, y0 + 142], fill=(38, 24, 14))
    draw_centered_text(da, (x0 + 14, y0 + 22, x0 + T - 14, y0 + 96), "CÀ PHÊ CAO NGUYÊN", get_font(38, True), (242, 202, 114))
    draw_centered_text(de, (x0 + 14, y0 + 22, x0 + T - 14, y0 + 96), "CÀ PHÊ CAO NGUYÊN", get_font(38, True), (235, 182, 85))
    draw_centered_text(da, (x0 + 14, y0 + 96, x0 + T - 14, y0 + 138), "PHIN SỮA ĐÁ  |  TRÀ ĐÀO  |  TAKE AWAY", f_sub, (226, 212, 188))
    draw_centered_text(de, (x0 + 14, y0 + 96, x0 + T - 14, y0 + 138), "PHIN SỮA ĐÁ  |  TRÀ ĐÀO  |  TAKE AWAY", f_sub, (150, 130, 95))
    set_orm(x0 + 10, y0 + 12, x0 + T - 10, y0 + 148, ao=245, rough=120, metal=30)
    set_h(x0 + 10, y0 + 12, x0 + T - 10, y0 + 148, 0.72)

    # Timber slat trim strip
    da.rectangle([x0 + 12, y0 + 150, x0 + T - 12, y0 + 198], fill=(118, 74, 42))
    for tx in range(x0 + 18, x0 + T - 12, 14):
        da.line([(tx, y0 + 150), (tx, y0 + 198)], fill=(72, 42, 22), width=3)
    # Dark-bronze glass storefront with warm cafe interior
    da.rectangle([x0 + 28, y0 + 202, x0 + T - 28, y0 + 486], fill=(56, 46, 40), outline=(36, 32, 30), width=8)
    for px0, px1 in ((x0 + 38, x0 + 180), (x0 + 190, x0 + 322), (x0 + 332, x0 + T - 38)):
        da.rectangle([px0, y0 + 212, px1, y0 + 476], fill=(92, 76, 62))
        da.rectangle([px0 + 6, y0 + 220, px1 - 6, y0 + 420], fill=(154, 120, 82))
        de.rectangle([px0 + 8, y0 + 224, px1 - 8, y0 + 458], fill=(215, 152, 72))
        # Pendant lamp warm spot
        cx = (px0 + px1) // 2
        da.ellipse([cx - 18, y0 + 244, cx + 18, y0 + 276], fill=(248, 226, 168))
        de.ellipse([cx - 22, y0 + 242, cx + 22, y0 + 280], fill=(255, 220, 130))
    da.rectangle([x0, y0 + 486, x0 + T, y0 + T], fill=(142, 138, 132))
    set_h(x0 + 28, y0 + 202, x0 + T - 28, y0 + 486, 0.30)
    set_orm(x0 + 28, y0 + 202, x0 + T - 28, y0 + 486, ao=190, rough=42, metal=75)

    # --- Tile (2,0): TAP HOA PHUONG NAM + Roller Shutter ---
    x0, y0 = 2 * T, 0
    da.rectangle([x0, y0, x0 + T, y0 + T], fill=(198, 206, 200))
    da.rectangle([x0 + 10, y0 + 12, x0 + T - 10, y0 + 148], fill=(22, 82, 156), outline=(245, 208, 56), width=5)
    de.rectangle([x0 + 16, y0 + 18, x0 + T - 16, y0 + 142], fill=(18, 58, 112))
    draw_centered_text(da, (x0 + 12, y0 + 20, x0 + T - 12, y0 + 96), "TẠP HÓA PHƯƠNG NAM", get_font(36, True), (255, 226, 72))
    draw_centered_text(de, (x0 + 12, y0 + 20, x0 + T - 12, y0 + 96), "TẠP HÓA PHƯƠNG NAM", get_font(36, True), (230, 202, 72))
    draw_centered_text(da, (x0 + 14, y0 + 96, x0 + T - 14, y0 + 138), "NƯỚC GIẢI KHÁT  |  BÁNH KẸO  |  ĐỒ DÙNG", f_sub, (242, 248, 255))
    set_h(x0 + 10, y0 + 12, x0 + T - 10, y0 + 148, 0.72)
    set_orm(x0 + 10, y0 + 12, x0 + T - 10, y0 + 148, ao=245, rough=110, metal=20)

    # Half-down corrugated Vietnamese mint-grey roller shutter + bright lower display
    da.rectangle([x0 + 30, y0 + 162, x0 + T - 30, y0 + 340], fill=(142, 168, 162), outline=(88, 102, 98), width=4)
    for ry in range(y0 + 170, y0 + 336, 12):
        da.line([(x0 + 32, ry), (x0 + T - 32, ry)], fill=(112, 134, 130), width=3)
        hmap[ry:ry + 4, x0 + 32:x0 + T - 32] = 0.62
        hmap[ry + 4:ry + 12, x0 + 32:x0 + T - 32] = 0.48
    set_orm(x0 + 30, y0 + 162, x0 + T - 30, y0 + 340, ao=210, rough=125, metal=150)
    # Open lower grocery display (warm/cool bright glow)
    da.rectangle([x0 + 30, y0 + 340, x0 + T - 30, y0 + 486], fill=(214, 218, 212))
    de.rectangle([x0 + 36, y0 + 346, x0 + T - 36, y0 + 474], fill=(170, 178, 160))
    # Colorful product shelf rows
    shelf_cols = [(186, 56, 48), (44, 128, 86), (222, 172, 48), (46, 106, 174)]
    for si, sy in enumerate((364, 404, 444)):
        da.rectangle([x0 + 46, y0 + sy, x0 + T - 46, y0 + sy + 8], fill=(110, 114, 118))
        for bx in range(x0 + 54, x0 + T - 68, 36):
            da.rectangle([bx, y0 + sy - 24, bx + 26, y0 + sy], fill=shelf_cols[(bx // 36 + si) % 4])
    da.rectangle([x0, y0 + 486, x0 + T, y0 + T], fill=(148, 148, 142))

    # --- Tile (3,0): COM TAM SAI GON (top 360px) + GARA O TO VIET (bottom 152px) ---
    x0, y0 = 3 * T, 0
    da.rectangle([x0, y0, x0 + T, y0 + 360], fill=(224, 206, 174))
    da.rectangle([x0 + 10, y0 + 12, x0 + T - 10, y0 + 132], fill=(208, 118, 24), outline=(34, 96, 52), width=5)
    de.rectangle([x0 + 16, y0 + 18, x0 + T - 16, y0 + 126], fill=(120, 66, 12))
    draw_centered_text(da, (x0 + 14, y0 + 20, x0 + T - 14, y0 + 84), "CƠM TẤM SÀI GÒN", get_font(40, True), (255, 250, 232), 2, (92, 42, 10))
    draw_centered_text(de, (x0 + 14, y0 + 20, x0 + T - 14, y0 + 84), "CƠM TẤM SÀI GÒN", get_font(40, True), (235, 215, 165))
    draw_centered_text(da, (x0 + 14, y0 + 84, x0 + T - 14, y0 + 124), "SƯỜN BÌ CHẢ  |  CƠM TRƯA BÌNH DÂN", f_sub, (255, 242, 184))
    # Bright tiled eatery window/entry with interior depth & counter silhouette
    da.rectangle([x0 + 30, y0 + 140, x0 + T - 30, y0 + 350], fill=(196, 186, 162), outline=(112, 102, 88), width=5)
    de.rectangle([x0 + 38, y0 + 148, x0 + T - 38, y0 + 342], fill=(190, 162, 108))
    da.rectangle([x0 + 38, y0 + 148, x0 + T - 38, y0 + 178], fill=(150, 138, 114))
    da.rectangle([x0 + 44, y0 + 258, x0 + T - 44, y0 + 342], fill=(146, 168, 158))
    da.rectangle([x0 + 62, y0 + 224, x0 + 216, y0 + 340], fill=(176, 186, 190), outline=(88, 96, 100), width=3)
    da.rectangle([x0 + 248, y0 + 248, x0 + 436, y0 + 340], fill=(122, 88, 54), outline=(74, 52, 32), width=3)
    # Bottom industrial sign strip: GARA O TO VIET (y=364..504)
    da.rectangle([x0, y0 + 360, x0 + T, y0 + T], fill=(28, 42, 64))
    da.rectangle([x0 + 8, y0 + 368, x0 + T - 8, y0 + 502], fill=(22, 66, 134), outline=(228, 54, 42), width=6)
    de.rectangle([x0 + 16, y0 + 376, x0 + T - 16, y0 + 494], fill=(16, 42, 86))
    draw_centered_text(da, (x0 + 16, y0 + 376, x0 + T - 16, y0 + 446), "GARA Ô TÔ VIỆT", get_font(44, True), (255, 255, 255))
    draw_centered_text(de, (x0 + 16, y0 + 376, x0 + T - 16, y0 + 446), "GARA Ô TÔ VIỆT", get_font(44, True), (215, 228, 245))
    draw_centered_text(da, (x0 + 16, y0 + 448, x0 + T - 16, y0 + 492), "SỬA CHỮA - ĐỒNG SƠN - LỐP XE TẢI & KHÁCH", get_font(18, False), (255, 218, 86))
    set_h(x0 + 8, y0 + 368, x0 + T - 8, y0 + 502, 0.72)

    # -----------------------------------------------------------------------
    # ROW 1 (y=512..1024): Upper-Story Vietnamese Nha Ong Facades
    # -----------------------------------------------------------------------

    # --- Tile (0,1): Classic Saigon Cream-Ochre Stucco + Green Louvers + Wrought Iron Balcony ---
    x0, y0 = 0, T
    da.rectangle([x0, y0, x0 + T, y0 + T], fill=(218, 198, 158))
    # Upper concrete cornice & rain-drip molding
    da.rectangle([x0, y0, x0 + T, y0 + 34], fill=(232, 224, 206))
    da.rectangle([x0, y0 + 34, x0 + T, y0 + 44], fill=(164, 148, 118))
    set_h(x0, y0, x0 + T, y0 + 34, 0.75)
    # Recessed balcony doorway with twin green louvered shutters
    da.rectangle([x0 + 82, y0 + 84, x0 + 340, y0 + 412], fill=(54, 62, 58), outline=(232, 226, 212), width=10)
    # Transom warm glowing glass
    da.rectangle([x0 + 92, y0 + 94, x0 + 330, y0 + 150], fill=(148, 162, 154))
    de.rectangle([x0 + 98, y0 + 100, x0 + 324, y0 + 144], fill=(205, 165, 92))
    # Twin green wooden louvered door panels
    for dx0, dx1 in ((x0 + 96, x0 + 206), (x0 + 216, x0 + 326)):
        da.rectangle([dx0, y0 + 156, dx1, y0 + 402], fill=(42, 108, 78), outline=(28, 72, 52), width=4)
        for ly in range(y0 + 170, y0 + 312, 12):
            da.line([(dx0 + 12, ly), (dx1 - 12, ly)], fill=(24, 64, 46), width=4)
            hmap[ly:ly + 4, dx0 + 12:dx1 - 12] = 0.62
        # Lower wood panel
        da.rectangle([dx0 + 12, y0 + 322, dx1 - 12, y0 + 390], fill=(34, 88, 64), outline=(24, 60, 44), width=3)
    # White AC outdoor condenser unit mounted on right wall (classic Saigon detail!)
    da.rectangle([x0 + 372, y0 + 206, x0 + 472, y0 + 286], fill=(224, 224, 218), outline=(146, 148, 144), width=3)
    da.ellipse([x0 + 388, y0 + 218, x0 + 448, y0 + 276], fill=(72, 76, 80), outline=(120, 124, 128), width=2)
    set_h(x0 + 372, y0 + 206, x0 + 472, y0 + 286, 0.78)
    # Ornate wrought-iron balcony railing across lower third (y=340..476)
    da.rectangle([x0, y0 + 468, x0 + T, y0 + T], fill=(182, 174, 158))
    da.rectangle([x0 + 18, y0 + 344, x0 + T - 18, y0 + 356], fill=(42, 46, 50))
    da.rectangle([x0 + 18, y0 + 458, x0 + T - 18, y0 + 468], fill=(42, 46, 50))
    for rx in range(x0 + 26, x0 + T - 20, 26):
        da.rectangle([rx, y0 + 354, rx + 6, y0 + 462], fill=(44, 48, 52))
    set_orm(x0 + 18, y0 + 344, x0 + T - 18, y0 + 468, ao=210, rough=110, metal=170)
    set_h(x0 + 82, y0 + 84, x0 + 340, y0 + 412, 0.30)

    # --- Tile (1,1): Modern Ceramic-Tiled 4-Story Saigon Facade ---
    x0, y0 = T, T
    da.rectangle([x0, y0, x0 + T, y0 + T], fill=(224, 222, 216))
    # Fine ceramic wall tile grid
    for ty in range(y0, y0 + T, 32):
        da.line([(x0, ty), (x0 + T, ty)], fill=(192, 190, 184), width=2)
        hmap[ty:ty + 2, x0:x0 + T] = 0.42
    for tx in range(x0, x0 + T, 64):
        da.line([(tx, y0), (tx, y0 + T)], fill=(198, 196, 190), width=1)
    set_orm(x0, y0, x0 + T, y0 + T, ao=238, rough=118, metal=10)
    # Dark-anthracite concrete frame bands
    da.rectangle([x0, y0, x0 + T, y0 + 36], fill=(82, 86, 92))
    da.rectangle([x0, y0 + 466, x0 + T, y0 + T], fill=(92, 96, 102))
    # Tall modern bronze-aluminum sliding glass balcony door (warm glow at night!)
    da.rectangle([x0 + 56, y0 + 68, x0 + T - 56, y0 + 458], fill=(42, 46, 52))
    for gx0, gx1 in ((x0 + 68, x0 + 250), (x0 + 262, x0 + T - 68)):
        da.rectangle([gx0, y0 + 80, gx1, y0 + 448], fill=(74, 96, 114))
        # Subtle warm interior drapery gradient
        da.rectangle([gx0 + 10, y0 + 92, gx1 - 10, y0 + 340], fill=(104, 126, 140))
        de.rectangle([gx0 + 10, y0 + 92, gx1 - 10, y0 + 410], fill=(210, 172, 108))
    set_orm(x0 + 68, y0 + 80, x0 + T - 68, y0 + 448, ao=215, rough=36, metal=85)
    set_h(x0 + 56, y0 + 68, x0 + T - 56, y0 + 458, 0.28)
    # Tempered glass & stainless balustrade across bottom (y=346..464)
    da.rectangle([x0 + 24, y0 + 346, x0 + T - 24, y0 + 356], fill=(198, 204, 210))
    da.rectangle([x0 + 24, y0 + 356, x0 + T - 24, y0 + 462], fill=(116, 146, 158))
    set_orm(x0 + 24, y0 + 346, x0 + T - 24, y0 + 356, ao=240, rough=50, metal=220)

    # --- Tile (2,1): Suburban Pastel Mint Stucco + Security-Bar Window ---
    x0, y0 = 2 * T, T
    da.rectangle([x0, y0, x0 + T, y0 + T], fill=(186, 206, 194))
    da.rectangle([x0, y0, x0 + T, y0 + 32], fill=(228, 232, 228))
    da.rectangle([x0, y0 + 476, x0 + T, y0 + T], fill=(164, 178, 168))
    # Concrete rain-hood lintel (o vang) above window
    da.rectangle([x0 + 66, y0 + 104, x0 + T - 66, y0 + 134], fill=(228, 232, 226), outline=(146, 156, 148), width=3)
    set_h(x0 + 66, y0 + 104, x0 + T - 66, y0 + 134, 0.80)
    # Wide aluminum sliding window + white steel anti-burglar grid
    da.rectangle([x0 + 84, y0 + 140, x0 + T - 84, y0 + 356], fill=(56, 74, 86), outline=(228, 234, 236), width=8)
    da.rectangle([x0 + 96, y0 + 152, x0 + 250, y0 + 344], fill=(74, 96, 108))
    da.rectangle([x0 + 262, y0 + 152, x0 + T - 96, y0 + 344], fill=(64, 84, 96))
    # Half of windows warm-lit at night
    de.rectangle([x0 + 98, y0 + 156, x0 + 248, y0 + 340], fill=(188, 158, 96))
    for bx in range(x0 + 114, x0 + T - 100, 34):
        da.line([(bx, y0 + 150), (bx, y0 + 346)], fill=(216, 222, 224), width=3)
    for by in range(y0 + 188, y0 + 340, 42):
        da.line([(x0 + 94, by), (x0 + T - 94, by)], fill=(216, 222, 224), width=3)
    set_h(x0 + 84, y0 + 140, x0 + T - 84, y0 + 356, 0.28)
    set_orm(x0 + 84, y0 + 140, x0 + T - 84, y0 + 356, ao=195, rough=52, metal=70)

    # --- Tile (3,1): Corner Warm Ochre-Terracotta Stucco + Twin Windows ---
    x0, y0 = 3 * T, T
    da.rectangle([x0, y0, x0 + T, y0 + T], fill=(214, 174, 128))
    # Corner architectural white pilasters on left/right edges
    da.rectangle([x0, y0, x0 + 44, y0 + T], fill=(236, 228, 212))
    da.rectangle([x0 + T - 44, y0, x0 + T, y0 + T], fill=(236, 228, 212))
    da.rectangle([x0, y0, x0 + T, y0 + 34], fill=(236, 228, 212))
    da.rectangle([x0, y0 + 474, x0 + T, y0 + T], fill=(236, 228, 212))
    set_h(x0, y0, x0 + 44, y0 + T, 0.66)
    set_h(x0 + T - 44, y0, x0 + T, y0 + T, 0.66)
    # Twin tall windows with dark-brown trim & Juliette rails
    for wx0, wx1, lit in ((x0 + 78, x0 + 236, True), (x0 + 276, x0 + 434, False)):
        da.rectangle([wx0, y0 + 106, wx1, y0 + 386], fill=(64, 78, 88), outline=(238, 232, 220), width=8)
        da.line([((wx0 + wx1) // 2, y0 + 114), ((wx0 + wx1) // 2, y0 + 378)], fill=(92, 62, 42), width=6)
        da.line([(wx0 + 8, y0 + 216), (wx1 - 8, y0 + 216)], fill=(92, 62, 42), width=5)
        if lit:
            de.rectangle([wx0 + 10, y0 + 116, wx1 - 10, y0 + 374], fill=(210, 162, 86))
        # Juliette iron guard bars on lower window
        for rx in range(wx0 + 16, wx1 - 12, 22):
            da.line([(rx, y0 + 298), (rx, y0 + 382)], fill=(38, 36, 36), width=4)
        da.line([(wx0 + 6, y0 + 298), (wx1 - 6, y0 + 298)], fill=(38, 36, 36), width=5)
        set_h(wx0, y0 + 106, wx1, y0 + 386, 0.30)
        set_orm(wx0, y0 + 106, wx1, y0 + 386, ao=200, rough=50, metal=70)

    # -----------------------------------------------------------------------
    # ROW 2 (y=1024..1536): Corrugated Roofs & Industrial Warehouse Siding
    # -----------------------------------------------------------------------

    # --- Tile (0,2): Blue Corrugated Steel Roof (Ton Xanh Duong) ---
    x0, y0 = 0, 2 * T
    xx = np.arange(T, dtype=np.float32)
    wave = 0.5 + 0.5 * np.sin(xx * (2.0 * math.pi / 24.0))
    albedo_arr = np.asarray(albedo)
    # Temporarily paint wave via draw or direct array later; let's store directly after PIL draws
    da.rectangle([x0, y0, x0 + T, y0 + T], fill=(42, 92, 152))
    set_orm(x0, y0, x0 + T, y0 + T, ao=228, rough=112, metal=175)

    # --- Tile (1,2): Terracotta Red Corrugated / Tile Roof (Ton Do) ---
    x0, y0 = T, 2 * T
    da.rectangle([x0, y0, x0 + T, y0 + T], fill=(158, 56, 40))
    set_orm(x0, y0, x0 + T, y0 + T, ao=224, rough=138, metal=115)

    # --- Tile (2,2): Suburban Warehouse Corrugated Wall + Clerestory Windows ---
    x0, y0 = 2 * T, 2 * T
    # Upper galvanized ribbed wall
    da.rectangle([x0, y0, x0 + T, y0 + 340], fill=(198, 204, 210))
    # Cobalt industrial horizontal stripe
    da.rectangle([x0, y0 + 150, x0 + T, y0 + 206], fill=(32, 76, 138))
    # Translucent clerestory workshop windows (glow at night)
    for wx in range(x0 + 24, x0 + T - 40, 120):
        da.rectangle([wx, y0 + 54, wx + 92, y0 + 132], fill=(122, 148, 162), outline=(66, 74, 82), width=4)
        de.rectangle([wx + 4, y0 + 58, wx + 88, y0 + 128], fill=(185, 195, 175))
    # Lower weathered concrete masonry plinth
    da.rectangle([x0, y0 + 340, x0 + T, y0 + T], fill=(156, 158, 154))
    for cy in range(y0 + 368, y0 + T, 28):
        da.line([(x0, cy), (x0 + T, cy)], fill=(134, 136, 132), width=2)
    set_orm(x0, y0, x0 + T, y0 + 340, ao=225, rough=122, metal=155)
    set_orm(x0, y0 + 340, x0 + T, y0 + T, ao=215, rough=220, metal=0)

    # --- Tile (3,2): Warehouse Twin Steel Roller Bay Doors ---
    x0, y0 = 3 * T, 2 * T
    da.rectangle([x0, y0, x0 + T, y0 + T], fill=(166, 168, 166))
    for dx0, dx1 in ((x0 + 26, x0 + 242), (x0 + 270, x0 + T - 26)):
        da.rectangle([dx0, y0 + 78, dx1, y0 + 492], fill=(136, 144, 152), outline=(68, 74, 80), width=6)
        for ry in range(y0 + 90, y0 + 484, 14):
            da.line([(dx0 + 4, ry), (dx1 - 4, ry)], fill=(104, 112, 118), width=3)
            hmap[ry:ry + 4, dx0 + 4:dx1 - 4] = 0.62
        # Yellow-black industrial hazard bumper bar at bottom
        da.rectangle([dx0 + 4, y0 + 458, dx1 - 4, y0 + 488], fill=(224, 178, 38))
        for hx in range(dx0 + 8, dx1 - 12, 28):
            da.polygon([(hx, y0 + 488), (hx + 14, y0 + 488), (hx + 22, y0 + 458), (hx + 8, y0 + 458)], fill=(34, 34, 34))
        # Overhead security light bar
        da.rectangle([(dx0 + dx1) // 2 - 38, y0 + 40, (dx0 + dx1) // 2 + 38, y0 + 58], fill=(235, 240, 242))
        de.rectangle([(dx0 + dx1) // 2 - 34, y0 + 42, (dx0 + dx1) // 2 + 34, y0 + 56], fill=(230, 225, 195))
    set_orm(x0 + 26, y0 + 78, x0 + T - 26, y0 + 492, ao=210, rough=128, metal=165)

    # -----------------------------------------------------------------------
    # ROW 3 (y=1536..2048): Side/Rear Walls, Awnings, Architectural Trim
    # -----------------------------------------------------------------------

    # --- Tile (0,3): Classic Weathered Bare Cement Party Wall (Tuong Hong Nha Ong) ---
    x0, y0 = 0, 3 * T
    da.rectangle([x0, y0, x0 + T, y0 + T], fill=(166, 166, 162))
    # Horizontal concrete floor-slab pour seams
    for fy in (y0 + 168, y0 + 340):
        da.rectangle([x0, fy - 4, x0 + T, fy + 4], fill=(142, 142, 138))
        hmap[fy - 3:fy + 3, x0:x0 + T] = 0.40
    # 2 small recessed ventilation windows
    for vx, vy in ((x0 + 116, y0 + 68), (x0 + 318, y0 + 236)):
        da.rectangle([vx, vy, vx + 74, vy + 52], fill=(64, 72, 74), outline=(138, 138, 134), width=4)
        for ly in range(vy + 10, vy + 46, 10):
            da.line([(vx + 6, ly), (vx + 68, ly)], fill=(116, 122, 124), width=2)
    set_orm(x0, y0, x0 + T, y0 + T, ao=220, rough=232, metal=0)

    # --- Tile (1,3): Warm Cream-Sand Stucco Side/Rear Wall ---
    x0, y0 = T, 3 * T
    da.rectangle([x0, y0, x0 + T, y0 + T], fill=(214, 200, 174))
    for fy in (y0 + 168, y0 + 340):
        da.rectangle([x0, fy - 5, x0 + T, fy + 5], fill=(230, 222, 206))
        hmap[fy - 5:fy + 5, x0:x0 + T] = 0.60
    for vx, vy, lit in ((x0 + 96, y0 + 58, True), (x0 + 316, y0 + 224, False)):
        da.rectangle([vx, vy, vx + 96, vy + 82], fill=(66, 78, 86), outline=(234, 228, 214), width=6)
        if lit:
            de.rectangle([vx + 8, vy + 8, vx + 88, vy + 74], fill=(178, 146, 86))
    set_orm(x0, y0, x0 + T, y0 + T, ao=232, rough=218, metal=0)

    # --- Tile (2,3): Awnings (Top: Green/Cream Canvas, Bottom: Galvanized Zinc) ---
    x0, y0 = 2 * T, 3 * T
    for sx in range(0, T, 32):
        col = (24, 104, 58) if (sx // 32) % 2 == 0 else (232, 228, 212)
        da.rectangle([x0 + sx, y0, min(x0 + T, x0 + sx + 32), y0 + 256], fill=col)
    da.rectangle([x0, y0 + 256, x0 + T, y0 + T], fill=(168, 174, 178))
    set_orm(x0, y0, x0 + T, y0 + 256, ao=230, rough=205, metal=0)
    set_orm(x0, y0 + 256, x0 + T, y0 + T, ao=220, rough=128, metal=175)

    # --- Tile (3,3): Architectural Trim Strips (Inox Tank, Iron, Concrete, Glow Soffit) ---
    x0, y0 = 3 * T, 3 * T
    # Inox rooftop water tank
    da.rectangle([x0, y0, x0 + T, y0 + 128], fill=(208, 214, 220))
    for ry in range(y0 + 16, y0 + 120, 22):
        da.line([(x0, ry), (x0 + T, ry)], fill=(166, 174, 182), width=3)
    set_orm(x0, y0, x0 + T, y0 + 128, ao=245, rough=62, metal=230)
    # Dark wrought iron & balcony steel
    da.rectangle([x0, y0 + 128, x0 + T, y0 + 256], fill=(54, 58, 64))
    set_orm(x0, y0 + 128, x0 + T, y0 + 256, ao=220, rough=115, metal=185)
    # Concrete cornice / plinth
    da.rectangle([x0, y0 + 256, x0 + T, y0 + 384], fill=(176, 174, 168))
    set_orm(x0, y0 + 256, x0 + T, y0 + 384, ao=220, rough=228, metal=0)
    # Warm-white emissive shopfront soffit / sign trim
    da.rectangle([x0, y0 + 384, x0 + T, y0 + T], fill=(246, 238, 214))
    de.rectangle([x0, y0 + 384, x0 + T, y0 + T], fill=(215, 195, 145))
    set_orm(x0, y0 + 384, x0 + T, y0 + T, ao=255, rough=80, metal=0)

    # -----------------------------------------------------------------------
    # Apply Procedural Corrugation & Stucco Weathering via NumPy!
    # -----------------------------------------------------------------------
    arr = np.asarray(albedo).copy()

    # Corrugated blue roof (0,2)
    xx = np.arange(T, dtype=np.float32)
    rib = np.sin(xx * (2.0 * math.pi / 20.0))
    r_sub = arr[2 * T:3 * T, 0:T].astype(np.float32)
    r_sub += rib[None, :, None] * 18.0 + (noise[2 * T:3 * T, 0:T, None] - 0.5) * 16.0
    # Horizontal roof sheet overlap seam
    for sy in (2 * T + 170, 2 * T + 340):
        r_sub[sy - 2 * T:sy - 2 * T + 4, :, :] -= 22.0
    arr[2 * T:3 * T, 0:T] = np.clip(r_sub, 0, 255).astype(np.uint8)
    hmap[2 * T:3 * T, 0:T] = 0.5 + 0.24 * rib[None, :]

    # Terracotta red corrugated tile roof (1,2)
    yy = np.arange(T, dtype=np.float32)
    step_y = (yy % 42.0) / 42.0
    rib_r = np.sin(xx * (2.0 * math.pi / 26.0))
    r_sub2 = arr[2 * T:3 * T, T:2 * T].astype(np.float32)
    r_sub2 += rib_r[None, :, None] * 18.0 - (1.0 - step_y[:, None, None]) * 18.0 + (noise[2 * T:3 * T, T:2 * T, None] - 0.5) * 16.0
    arr[2 * T:3 * T, T:2 * T] = np.clip(r_sub2, 0, 255).astype(np.uint8)
    hmap[2 * T:3 * T, T:2 * T] = 0.5 + 0.20 * rib_r[None, :] + 0.14 * step_y[:, None]

    # Warehouse vertical ribbed steel siding (2,2 upper 340px)
    rib_w = np.sin(xx * (2.0 * math.pi / 16.0))
    w_sub = arr[2 * T:2 * T + 340, 2 * T:3 * T].astype(np.float32)
    w_sub += rib_w[None, :, None] * 11.0
    arr[2 * T:2 * T + 340, 2 * T:3 * T] = np.clip(w_sub, 0, 255).astype(np.uint8)
    hmap[2 * T:2 * T + 340, 2 * T:3 * T] = 0.5 + 0.16 * rib_w[None, :]

    # Galvanized zinc awning bottom half of (2,3)
    z_sub = arr[3 * T + 256:4 * T, 2 * T:3 * T].astype(np.float32)
    z_sub += rib[None, :, None] * 16.0 + (noise[3 * T + 256:4 * T, 2 * T:3 * T, None] - 0.5) * 20.0
    arr[3 * T + 256:4 * T, 2 * T:3 * T] = np.clip(z_sub, 0, 255).astype(np.uint8)
    hmap[3 * T + 256:4 * T, 2 * T:3 * T] = 0.5 + 0.22 * rib[None, :]

    # Stucco grain & tropical weathering on walls
    for box, amp, st in (
        ((0, T, T, 2 * T), 16.0, True),
        ((2 * T, T, 3 * T, 2 * T), 15.0, True),
        ((3 * T, T, 4 * T, 2 * T), 16.0, True),
        ((0, 3 * T, T, 4 * T), 26.0, True),
        ((T, 3 * T, 2 * T, 4 * T), 18.0, True),
        ((3 * T, 3 * T + 256, 4 * T, 3 * T + 384), 20.0, False),
    ):
        add_stucco_grain(arr, noise, box, amp=amp, streak=st)

    # Subtle micro-relief noise in heightmap
    hmap = np.clip(hmap + (noise - 0.5) * 0.04, 0.0, 1.0)

    albedo_out = resize_square(Image.fromarray(arr, mode="RGB"), 1024)
    # Mild unsharp mask on top shopfront row (y=0..256 at 1024x1024) for razor-crisp Vietnamese signage
    sign_band = albedo_out.crop((0, 0, 1024, 256)).filter(
        ImageFilter.UnsharpMask(radius=0.8, percent=45, threshold=2)
    )
    albedo_out.paste(sign_band, (0, 0))
    normal_out = resize_normal_map(height_to_normal(hmap, strength=3.4, wrap=False), 512)
    orm_out = resize_square(Image.fromarray(orm, mode="RGB"), 512)
    emissive_out = resize_square(emissive, 512)

    save_jpeg_clean(albedo_out, os.path.join(OUT_DIR, "vn_buildings_atlas_albedo.jpg"), quality=88)
    save_png_clean(normal_out, os.path.join(OUT_DIR, "vn_buildings_atlas_normal.png"))
    save_png_clean(orm_out, os.path.join(OUT_DIR, "vn_buildings_atlas_orm.png"))
    save_png_clean(emissive_out, os.path.join(OUT_DIR, "vn_buildings_atlas_emissive.png"))
    print("[TEX] Built vn_buildings_atlas: albedo 1024x1024 + normal/orm/emissive 512x512")


# ===========================================================================
# 2. HERO LANDMARKS, FUEL STATION & BARRIER SIGNAGE ATLAS (1024x1024)
# ===========================================================================
def build_landmarks_signs_atlas():
    S = 1024
    albedo = Image.new("RGB", (S, S), (28, 38, 56))
    emissive = Image.new("RGB", (S, S), (0, 0, 0))
    da = ImageDraw.Draw(albedo)
    de = ImageDraw.Draw(emissive)

    # Band 0 (y=0..180): BEN XE MIEN DONG MOI Hero Rooftop Fascia Sign
    da.rectangle([0, 0, S, 180], fill=(14, 52, 108))
    da.rectangle([0, 162, S, 180], fill=(232, 178, 44))
    de.rectangle([0, 164, S, 178], fill=(175, 130, 28))
    draw_centered_text(da, (16, 16, S - 16, 114), "BẾN XE MIỀN ĐÔNG MỚI", get_font(70, True), (255, 255, 255))
    draw_centered_text(de, (16, 16, S - 16, 114), "BẾN XE MIỀN ĐÔNG MỚI", get_font(70, True), (245, 248, 255))
    draw_centered_text(da, (16, 112, S - 16, 158), "TP. THỦ ĐỨC  |  GA HÀNH KHÁCH LIÊN TỈNH", get_font(26, False), (242, 210, 108))
    draw_centered_text(de, (16, 112, S - 16, 158), "TP. THỦ ĐỨC  |  GA HÀNH KHÁCH LIÊN TỈNH", get_font(26, False), (190, 160, 75))

    # Band 1 (y=184..310): Terminal Bay Gate Strip (CONG 1 .. CONG 4)
    da.rectangle([0, 184, S, 310], fill=(20, 74, 132))
    for i, label in enumerate(("CỔNG 1 - ĐÀ LẠT", "CỔNG 2 - NHA TRANG", "CỔNG 3 - ĐÀ NẴNG", "CỔNG 4 - HÀ NỘI")):
        gx0 = i * 256 + 6
        gx1 = (i + 1) * 256 - 6
        da.rectangle([gx0, 194, gx1, 300], fill=(14, 92, 158), outline=(228, 238, 248), width=3)
        draw_centered_text(da, (gx0 + 4, 200, gx1 - 4, 260), label, get_font(20, True), (255, 255, 255))
        draw_centered_text(de, (gx0 + 4, 200, gx1 - 4, 260), label, get_font(20, True), (200, 225, 255))
        draw_centered_text(da, (gx0 + 4, 258, gx1 - 4, 294), "XE KHÁCH GIƯỜNG NẰM", get_font(15, False), (250, 218, 92))

    # Band 2 (y=314..492): VN-OIL Red-Amber Gas Station Canopy Fascia (100% ADR-0006 original!)
    # Internally backlit acrylic lightbox (rich crimson & warm gold so daylight stays saturated & night glows brightly!)
    da.rectangle([0, 314, S, 492], fill=(196, 26, 24))
    de.rectangle([0, 314, S, 456], fill=(148, 22, 16))
    da.rectangle([0, 456, S, 492], fill=(242, 174, 26))
    de.rectangle([0, 456, S, 492], fill=(198, 140, 24))
    # Stylized geometric fuel-drop emblem (original)
    da.ellipse([36, 336, 136, 436], fill=(248, 192, 34), outline=(255, 255, 255), width=5)
    da.polygon([(86, 352), (112, 398), (86, 424), (60, 398)], fill=(196, 26, 24))
    de.ellipse([36, 336, 136, 436], fill=(232, 176, 34), outline=(255, 255, 255), width=5)
    de.polygon([(86, 352), (112, 398), (86, 424), (60, 398)], fill=(168, 26, 18))
    draw_centered_text(da, (150, 322, S - 30, 408), "VN-OIL  |  XĂNG DẦU VIỆT NAM", get_font(50, True), (255, 255, 255))
    draw_centered_text(de, (150, 322, S - 30, 408), "VN-OIL  |  XĂNG DẦU VIỆT NAM", get_font(50, True), (255, 255, 252))
    draw_centered_text(da, (150, 404, S - 30, 452), "TRẠM DẦU DIESEL 0.05S  -  PHỤC VỤ 24/24", get_font(24, False), (255, 238, 162))
    draw_centered_text(de, (150, 404, S - 30, 452), "TRẠM DẦU DIESEL 0.05S  -  PHỤC VỤ 24/24", get_font(24, False), (250, 230, 128))

    # Band 3 Left (x=0..340, y=500..1024): VN-OIL Price Totem Board (bright night lightbox + LED numerals!)
    da.rectangle([0, 500, 340, S], fill=(26, 34, 46))
    de.rectangle([0, 500, 340, S], fill=(42, 52, 66))
    da.rectangle([10, 510, 330, 628], fill=(196, 26, 24), outline=(242, 174, 26), width=4)
    de.rectangle([10, 510, 330, 628], fill=(158, 24, 18), outline=(232, 168, 32), width=4)
    draw_centered_text(da, (14, 518, 326, 586), "VN-OIL", get_font(56, True), (255, 255, 255))
    draw_centered_text(de, (14, 518, 326, 586), "VN-OIL", get_font(56, True), (255, 255, 255))
    draw_centered_text(da, (14, 584, 326, 622), "BÌNH AN - QL1A", get_font(22, True), (255, 224, 96))
    draw_centered_text(de, (14, 584, 326, 622), "BÌNH AN - QL1A", get_font(22, True), (255, 232, 112))
    fuels = [
        ("DIESEL 0.05S", "20.850", (245, 198, 46), (255, 214, 64)),
        ("RON 95-III", "22.420", (92, 236, 128), (110, 252, 146)),
        ("E5 RON 92", "21.310", (112, 212, 255), (128, 226, 255)),
    ]
    for idx, (fname, price, led_col, led_em) in enumerate(fuels):
        fy0 = 646 + idx * 116
        da.rectangle([16, fy0, 324, fy0 + 102], fill=(16, 20, 26), outline=(74, 82, 92), width=3)
        de.rectangle([16, fy0, 324, fy0 + 102], fill=(26, 36, 46), outline=(92, 104, 118), width=3)
        draw_centered_text(da, (20, fy0 + 6, 320, fy0 + 42), fname, get_font(22, True), (235, 238, 242))
        draw_centered_text(de, (20, fy0 + 6, 320, fy0 + 42), fname, get_font(22, True), (232, 238, 246))
        draw_centered_text(da, (20, fy0 + 42, 320, fy0 + 96), price + " VND", get_font(36, True), led_col)
        draw_centered_text(de, (20, fy0 + 42, 320, fy0 + 96), price + " VND", get_font(36, True), led_em)

    # Band 3 Mid (x=348..668, y=500..1024): Diesel Pump Dispenser Face (warm canopy-lit night readability!)
    da.rectangle([348, 500, 668, S], fill=(228, 230, 234))
    de.rectangle([348, 500, 668, S], fill=(72, 74, 78))
    da.rectangle([358, 512, 658, 594], fill=(196, 26, 24))
    de.rectangle([358, 512, 658, 594], fill=(154, 24, 18))
    draw_centered_text(da, (362, 516, 654, 590), "DIESEL 0.05S", get_font(34, True), (255, 232, 92))
    draw_centered_text(de, (362, 516, 654, 590), "DIESEL 0.05S", get_font(34, True), (255, 238, 108))
    # Backlit digital meter display
    da.rectangle([376, 616, 640, 764], fill=(22, 32, 30), outline=(92, 98, 106), width=5)
    de.rectangle([376, 616, 640, 764], fill=(30, 66, 52), outline=(88, 96, 104), width=5)
    draw_centered_text(da, (386, 632, 630, 690), "000.000 VND", get_font(30, True), (120, 245, 160))
    draw_centered_text(de, (386, 632, 630, 690), "000.000 VND", get_font(30, True), (135, 255, 175))
    draw_centered_text(da, (386, 694, 630, 746), "000.00 LÍT", get_font(28, True), (242, 212, 92))
    draw_centered_text(de, (386, 694, 630, 746), "000.00 LÍT", get_font(28, True), (255, 224, 96))
    # Lower metallic pump cabinet panel
    da.rectangle([368, 792, 648, 1004], fill=(182, 188, 196), outline=(120, 126, 134), width=4)
    de.rectangle([368, 792, 648, 1004], fill=(56, 60, 66), outline=(86, 92, 98), width=4)
    da.rectangle([380, 824, 636, 886], fill=(242, 174, 26))
    de.rectangle([380, 824, 636, 886], fill=(182, 134, 28))
    draw_centered_text(da, (384, 828, 632, 882), "VN-OIL  BƠM XE KHÁCH", get_font(18, True), (32, 24, 20))
    draw_centered_text(de, (384, 828, 632, 882), "VN-OIL  BƠM XE KHÁCH", get_font(18, True), (38, 28, 20))

    # Band 3 Right (x=676..1024, y=500..1024): Roadwork Barrier Warning Board + Red-White Stripes
    # Top half (y=500..756): Yellow-Red QCVN Roadwork Sign Panel
    da.rectangle([676, 500, S, 756], fill=(242, 196, 26), outline=(196, 24, 24), width=12)
    de.rectangle([688, 512, S - 12, 744], fill=(95, 76, 10))
    draw_centered_text(da, (692, 526, S - 16, 608), "CÔNG TRƯỜNG", get_font(38, True), (186, 18, 18))
    draw_centered_text(de, (692, 526, S - 16, 608), "CÔNG TRƯỜNG", get_font(38, True), (165, 24, 18))
    draw_centered_text(da, (692, 606, S - 16, 678), "ĐANG THI CÔNG", get_font(34, True), (22, 22, 24))
    draw_centered_text(da, (692, 678, S - 16, 738), "GIẢM TỐC ĐỘ  |  QUAY ĐẦU XE", get_font(20, True), (22, 22, 24))

    # Bottom half (y=764..1024): High-Contrast Red-White Diagonal Roadwork Stripes (strictly clipped!)
    sw, sh = S - 676, S - 764
    stripe_a = Image.new("RGB", (sw, sh), (242, 244, 246))
    stripe_e = Image.new("RGB", (sw, sh), (64, 64, 64))
    dsa = ImageDraw.Draw(stripe_a)
    dse = ImageDraw.Draw(stripe_e)
    for sx in range(-sh, sw + sh, 84):
        poly = [(sx, sh), (sx + 42, sh), (sx + 42 + sh // 2, 0), (sx + sh // 2, 0)]
        dsa.polygon(poly, fill=(208, 24, 24))
        dse.polygon(poly, fill=(85, 12, 12))
    albedo.paste(stripe_a, (676, 764))
    emissive.paste(stripe_e, (676, 764))

    save_jpeg_clean(albedo, os.path.join(OUT_DIR, "vn_landmarks_signs_albedo.jpg"), quality=88)
    save_png_clean(resize_square(emissive, 512), os.path.join(OUT_DIR, "vn_landmarks_signs_emissive.png"))
    print("[TEX] Built vn_landmarks_signs: albedo 1024x1024 + emissive 512x512")


# ===========================================================================
# 3. QCVN 41:2019 OVERHEAD HIGHWAY GANTRY SIGN ATLAS (1024x1024)
# ===========================================================================
def build_qcvn_gantry_atlas():
    S = 1024
    albedo = Image.new("RGB", (S, S), (12, 72, 152))
    emissive = Image.new("RGB", (S, S), (0, 0, 0))
    da = ImageDraw.Draw(albedo)
    de = ImageDraw.Draw(emissive)

    def draw_down_arrow(draw_a, draw_e, cx, cy, scale=1.0):
        pts = [
            (cx - 12 * scale, cy - 36 * scale),
            (cx + 12 * scale, cy - 36 * scale),
            (cx + 12 * scale, cy + 4 * scale),
            (cx + 28 * scale, cy + 4 * scale),
            (cx, cy + 38 * scale),
            (cx - 28 * scale, cy + 4 * scale),
            (cx - 12 * scale, cy + 4 * scale),
        ]
        draw_a.polygon(pts, fill=(250, 252, 255))
        draw_e.polygon(pts, fill=(130, 138, 145))

    def draw_up_arrow(draw_a, draw_e, cx, cy, scale=1.0):
        pts = [
            (cx, cy - 38 * scale),
            (cx + 28 * scale, cy - 4 * scale),
            (cx + 12 * scale, cy - 4 * scale),
            (cx + 12 * scale, cy + 36 * scale),
            (cx - 12 * scale, cy + 36 * scale),
            (cx - 12 * scale, cy - 4 * scale),
            (cx - 28 * scale, cy - 4 * scale),
        ]
        draw_a.polygon(pts, fill=(250, 252, 255))
        draw_e.polygon(pts, fill=(130, 138, 145))

    # Panel 0 (Top Left, x=0..512, y=0..512): Blue QCVN Urban Arterial — XA LO HA NOI - QL1A
    da.rectangle([8, 8, 504, 504], fill=(12, 78, 162), outline=(248, 250, 255), width=10)
    de.rectangle([18, 18, 494, 494], fill=(4, 22, 48))
    # Yellow QL1A highway route shield
    da.rounded_rectangle([176, 36, 336, 108], radius=14, fill=(244, 198, 28), outline=(24, 24, 24), width=5)
    draw_centered_text(da, (176, 38, 336, 106), "QL1A", get_font(42, True), (20, 20, 22))
    draw_centered_text(de, (176, 38, 336, 106), "QL1A", get_font(42, True), (125, 102, 16))
    draw_centered_text(da, (24, 128, 488, 220), "XA LỘ HÀ NỘI", get_font(56, True), (255, 255, 255))
    draw_centered_text(de, (24, 128, 488, 220), "XA LỘ HÀ NỘI", get_font(56, True), (145, 152, 160))
    draw_centered_text(da, (24, 226, 488, 304), "LÀN XE Ô TÔ - XE KHÁCH", get_font(30, True), (235, 245, 255))
    draw_centered_text(de, (24, 226, 488, 304), "LÀN XE Ô TÔ - XE KHÁCH", get_font(30, True), (115, 125, 138))
    # Horizontal divider & 2 lane downward arrows
    da.line([(48, 336), (464, 336)], fill=(240, 246, 255), width=5)
    draw_down_arrow(da, de, 168, 418, 1.15)
    draw_down_arrow(da, de, 344, 418, 1.15)

    # Panel 1 (Top Right, x=512..1024, y=0..512): Green QCVN Intercity Highway — CAU DONG NAI / BIEN HOA - DA LAT
    da.rectangle([520, 8, 1016, 504], fill=(14, 114, 62), outline=(248, 250, 255), width=10)
    de.rectangle([530, 18, 1006, 494], fill=(4, 34, 18))
    draw_centered_text(da, (536, 36, 1000, 128), "CẦU ĐỒNG NAI", get_font(54, True), (255, 255, 255))
    draw_centered_text(de, (536, 36, 1000, 128), "CẦU ĐỒNG NAI", get_font(54, True), (145, 155, 148))
    da.line([(556, 150), (980, 150)], fill=(240, 248, 244), width=5)
    draw_centered_text(da, (536, 168, 1000, 252), "BIÊN HÒA - ĐÀ LẠT", get_font(46, True), (255, 232, 86))
    draw_centered_text(de, (536, 168, 1000, 252), "BIÊN HÒA - ĐÀ LẠT", get_font(46, True), (150, 136, 45))
    draw_centered_text(da, (536, 260, 1000, 324), "QL1A  -  CT01  -  QL20", get_font(30, True), (240, 250, 245))
    draw_up_arrow(da, de, 768, 416, 1.2)

    # Panel 2 (Bottom Wide, x=0..1024, y=512..1024): CHAO MUNG DEN TINH DONG NAI + Welcome Banner
    da.rectangle([8, 520, 1016, 1016], fill=(12, 86, 156), outline=(248, 250, 255), width=10)
    da.rectangle([22, 534, 1002, 1002], fill=(14, 98, 172), outline=(244, 198, 46), width=5)
    de.rectangle([28, 540, 996, 996], fill=(6, 26, 48))
    draw_centered_text(da, (40, 566, 984, 680), "CHÀO MỪNG ĐẾN TỈNH ĐỒNG NAI", get_font(54, True), (255, 232, 76))
    draw_centered_text(de, (40, 566, 984, 680), "CHÀO MỪNG ĐẾN TỈNH ĐỒNG NAI", get_font(54, True), (185, 165, 52))
    da.line([(120, 706), (904, 706)], fill=(244, 198, 46), width=4)
    draw_centered_text(da, (40, 730, 984, 830), "CẦU ĐỒNG NAI  |  BIÊN HÒA - ĐÀ LẠT", get_font(42, True), (255, 255, 255))
    draw_centered_text(de, (40, 730, 984, 830), "CẦU ĐỒNG NAI  |  BIÊN HÒA - ĐÀ LẠT", get_font(42, True), (150, 156, 164))
    draw_centered_text(da, (40, 846, 984, 938), "THƯỢNG LỘ BÌNH AN  -  TUÂN THỦ TỐC ĐỘ", get_font(30, False), (222, 240, 255))
    draw_centered_text(de, (40, 846, 984, 938), "THƯỢNG LỘ BÌNH AN  -  TUÂN THỦ TỐC ĐỘ", get_font(30, False), (112, 128, 145))

    save_jpeg_clean(albedo, os.path.join(OUT_DIR, "vn_qcvn_gantry_albedo.jpg"), quality=88)
    save_png_clean(resize_square(emissive, 512), os.path.join(OUT_DIR, "vn_qcvn_gantry_emissive.png"))
    print("[TEX] Built vn_qcvn_gantry: albedo 1024x1024 + emissive 512x512")


# ===========================================================================
# 4. ARCHITECTURAL CONCRETE, BRIDGE, CURTAIN-WALL GLASS & METAL ATLAS (1024x1024)
# ===========================================================================
def build_concrete_arch_atlas():
    S = 1024
    H = 512
    albedo = Image.new("RGB", (S, S), (168, 170, 168))
    emissive = Image.new("RGB", (S, S), (0, 0, 0))
    hmap = np.full((S, S), 0.50, dtype=np.float32)
    orm = np.zeros((S, S, 3), dtype=np.uint8)
    orm[:, :, 0] = 232
    orm[:, :, 1] = 210
    orm[:, :, 2] = 0

    da = ImageDraw.Draw(albedo)
    de = ImageDraw.Draw(emissive)
    noise = fbm_noise(S, S, seed=303, octaves=(16, 48, 128, 256))

    # Quadrant (0,0) [0..512, 0..512]: Prestressed Bridge & Architectural Concrete (formwork seams + subtle stains)
    da.rectangle([0, 0, H, H], fill=(176, 178, 174))
    for fy in range(64, H, 128):
        da.line([(0, fy), (H, fy)], fill=(144, 146, 142), width=3)
        hmap[fy - 1:fy + 2, 0:H] = 0.36
    for fx in range(128, H, 128):
        da.line([(fx, 0), (fx, H)], fill=(154, 156, 152), width=2)
        hmap[0:H, fx - 1:fx + 1] = 0.40
    # Tie-rod formwork dimples
    for ty in range(32, H, 64):
        for tx in range(32, H, 64):
            da.ellipse([tx - 3, ty - 3, tx + 3, ty + 3], fill=(132, 134, 130))
    orm[0:H, 0:H, 0] = 228
    orm[0:H, 0:H, 1] = 222
    orm[0:H, 0:H, 2] = 0

    # Quadrant (1,0) [512..1024, 0..512]: Modern Terminal Blue-Teal Glass Curtain Wall (BXMD Moi!)
    da.rectangle([H, 0, S, H], fill=(38, 66, 86))
    # 4x4 architectural glass panes with aluminum mullions + subtle warm-lit interior rooms!
    rng = np.random.default_rng(77)
    for gy in range(4):
        for gx in range(4):
            px0 = H + gx * 128 + 6
            py0 = gy * 128 + 6
            px1 = H + (gx + 1) * 128 - 6
            py1 = (gy + 1) * 128 - 6
            shade = int(rng.integers(-8, 10))
            da.rectangle([px0, py0, px1, py1], fill=(46 + shade, 88 + shade, 114 + shade))
            # Interior ceiling slab shadow + warm terminal interior lighting band
            da.rectangle([px0 + 4, py0 + 6, px1 - 4, py0 + 34], fill=(32, 54, 72))
            if (gx + gy) % 2 == 0 or gy >= 2:
                # Warm backlit terminal concourse & gas station kiosk glow at night (keeps rich blue-teal glass in daylight!)
                warm = (196, 162, 108) if gy >= 2 else (132, 156, 178)
                de.rectangle([px0 + 6, py0 + 26, px1 - 6, py1 - 10], fill=warm)
                da.rectangle([px0 + 6, py0 + 36, px1 - 6, py1 - 24], fill=(56 + shade, 96 + shade, 118 + shade))
            else:
                de.rectangle([px0 + 6, py0 + 30, px1 - 6, py1 - 14], fill=(52, 70, 86))
            hmap[py0:py1, px0:px1] = 0.44
    # Brushed silver aluminum mullions
    for m in range(0, 513, 128):
        x = H + min(m, 506)
        da.rectangle([max(H, x - 5), 0, min(S, x + 5), H], fill=(176, 184, 192))
        da.rectangle([H, max(0, m - 5), S, min(H, m + 5)], fill=(176, 184, 192))
        hmap[0:H, max(H, x - 5):min(S, x + 5)] = 0.72
        hmap[max(0, m - 5):min(H, m + 5), H:S] = 0.72
    orm[0:H, H:S, 0] = 240
    orm[0:H, H:S, 1] = 34   # Glossy modern curtain-wall glass!
    orm[0:H, H:S, 2] = 75

    # Quadrant (0,1) [0..512, 512..1024]: Bridge Asphalt Deck + Concrete Sidewalk + Expansion Joint
    # Left 384px: Weathered bridge asphalt deck with subtle lane markings
    da.rectangle([0, H, 384, S], fill=(94, 96, 98))
    # White dashed center & solid edge stripe hints
    da.rectangle([10, H, 22, S], fill=(216, 216, 212))
    da.rectangle([362, H, 374, S], fill=(216, 216, 212))
    da.rectangle([188, H, 196, S], fill=(224, 186, 56))
    orm[H:S, 0:384, 0] = 225
    orm[H:S, 0:384, 1] = 216
    orm[H:S, 0:384, 2] = 0
    # Right 128px (x=384..512): Galvanized steel + silver-white aluminum composite canopy cladding
    da.rectangle([384, H, H, S], fill=(208, 214, 220))
    for py in range(H + 64, S, 64):
        da.line([(384, py), (H, py)], fill=(166, 174, 182), width=2)
        hmap[py - 1:py + 1, 384:H] = 0.38
    orm[H:S, 384:H, 0] = 238
    orm[H:S, 384:H, 1] = 88
    orm[H:S, 384:H, 2] = 195

    # Quadrant (1,1) [512..1024, 512..1024]: Brushed Steel / Concrete Utility Pole / Warm LED Emissive Strip
    # Top half (y=512..768): Galvanized steel truss & railing texture
    da.rectangle([H, H, S, H + 256], fill=(162, 168, 174))
    orm[H:H + 256, H:S, 0] = 232
    orm[H:H + 256, H:S, 1] = 96
    orm[H:H + 256, H:S, 2] = 215
    # Bottom-left (x=512..768, y=768..1024): VN Concrete Utility Pole w/ lower black-white warning bands
    da.rectangle([H, H + 256, H + 256, S], fill=(168, 168, 164))
    for bi, by in enumerate(range(H + 416, S, 24)):
        col = (232, 232, 228) if bi % 2 == 0 else (38, 40, 44)
        da.rectangle([H, by, H + 256, min(S, by + 24)], fill=col)
    orm[H + 256:S, H:H + 256, 0] = 224
    orm[H + 256:S, H:H + 256, 1] = 226
    orm[H + 256:S, H:H + 256, 2] = 0
    # Bottom-right (x=768..1024, y=768..1024): Bright Warm Canopy Downlight & Amber Beacon Emissive
    da.rectangle([H + 256, H + 256, S, H + 384], fill=(252, 246, 228))
    de.rectangle([H + 256, H + 256, S, H + 384], fill=(255, 246, 224))
    da.rectangle([H + 256, H + 384, S, S], fill=(252, 168, 28))
    de.rectangle([H + 256, H + 384, S, S], fill=(255, 174, 34))
    orm[H + 256:S, H + 256:S, 0] = 255
    orm[H + 256:S, H + 256:S, 1] = 45
    orm[H + 256:S, H + 256:S, 2] = 0

    arr = np.asarray(albedo).copy()
    add_stucco_grain(arr, noise, (0, 0, H, H), amp=24.0, streak=True)
    add_stucco_grain(arr, noise, (0, H, 384, S), amp=26.0, streak=False)
    add_stucco_grain(arr, noise, (H, H + 256, H + 256, S), amp=18.0, streak=False)
    hmap = np.clip(hmap + (noise - 0.5) * 0.08, 0.0, 1.0)

    save_jpeg_clean(resize_square(Image.fromarray(arr, mode="RGB"), 512), os.path.join(OUT_DIR, "vn_concrete_arch_albedo.jpg"), quality=88)
    save_png_clean(resize_normal_map(height_to_normal(hmap, strength=3.0, wrap=False), 512), os.path.join(OUT_DIR, "vn_concrete_arch_normal.png"))
    save_png_clean(resize_square(Image.fromarray(orm, mode="RGB"), 256), os.path.join(OUT_DIR, "vn_concrete_arch_orm.png"))
    save_png_clean(resize_square(emissive, 256), os.path.join(OUT_DIR, "vn_concrete_arch_emissive.png"))
    print("[TEX] Built vn_concrete_arch: albedo/normal 512x512 + orm/emissive 256x256")


# ===========================================================================
# 5. LOWLAND BIOME FOLIAGE ATLAS (1024x1024 RGBA MASK + 512x512 BARK)
# ===========================================================================
def build_foliage_textures():
    S = 1024
    H = 512
    img = Image.new("RGBA", (S, S), (48, 86, 36, 0))
    d = ImageDraw.Draw(img)
    rng = np.random.default_rng(505)

    def draw_leaf_oval(cx, cy, rx, ry, ang_deg, col):
        pts = []
        ca = math.cos(math.radians(ang_deg))
        sa = math.sin(math.radians(ang_deg))
        for i in range(14):
            a = 2.0 * math.pi * i / 14.0
            # Pointed tropical leaf contour
            lx = math.cos(a) * rx * (1.0 + 0.18 * math.cos(a))
            ly = math.sin(a) * ry * (1.0 - 0.15 * abs(math.cos(a)))
            px = cx + lx * ca - ly * sa
            py = cy + lx * sa + ly * ca
            pts.append((px, py))
        d.polygon(pts, fill=col)

    # --- Quadrant (0,0) [0..512, 0..512]: Saigon Urban Shade Tree Leafy Branch Cluster ---
    # Woody branching twigs tucked completely inside the leafy cluster (zero dangling lower sticks!)
    branches = [
        ((256, 365), (256, 152), 10),
        ((256, 335), (150, 260), 7),
        ((256, 330), (362, 255), 7),
        ((256, 275), (164, 162), 6),
        ((256, 268), (354, 156), 6),
    ]
    for p0, p1, w in branches:
        d.line([p0, p1], fill=(78, 56, 38, 255), width=w)
    # Dense cohesive olive-emerald tropical shade leaves clustered around branch nodes (zero stray floaters!)
    leaf_palette = [
        (44, 84, 34, 255), (54, 98, 40, 255), (66, 112, 44, 255),
        (36, 72, 28, 255), (76, 122, 50, 255), (58, 94, 38, 255),
    ]
    cluster_centers = [
        (256, 142, 74), (176, 186, 72), (336, 182, 72),
        (124, 268, 66), (388, 264, 66), (256, 248, 86),
        (192, 306, 62), (320, 302, 62),
    ]
    for layer in range(2):
        for ccx, ccy, crad in cluster_centers:
            for _ in range(16):
                a = rng.uniform(0.0, 2.0 * math.pi)
                r = rng.uniform(0.0, crad * (0.95 if layer == 0 else 0.78))
                cx = max(32.0, min(H - 32.0, ccx + math.cos(a) * r))
                cy = max(32.0, min(H - 56.0, ccy + math.sin(a) * r * 0.88))
                col = list(leaf_palette[int(rng.integers(0, len(leaf_palette)))])
                if layer == 0:
                    col[0] = max(22, col[0] - 12)
                    col[1] = max(44, col[1] - 16)
                    col[2] = max(16, col[2] - 8)
                else:
                    # Sun-warmed upper canopy highlight
                    sun = max(0.0, (290.0 - cy) / 260.0)
                    col[0] = min(118, int(col[0] + 10 + sun * 18))
                    col[1] = min(154, int(col[1] + 14 + sun * 22))
                draw_leaf_oval(cx, cy, rng.uniform(22, 34), rng.uniform(11, 18), rng.uniform(0, 180), tuple(col))

    # --- Quadrant (1,0) [512..1024, 0..512]: Lush Continuous Tropical Banana Leaf Blade ---
    # Mostly solid rich-green paddle blade with organic curved contour + only 5 realistic wind-torn notches!
    cx_b = H + 256
    wind_notches_l = [(0.26, 0.030, 0.55), (0.52, 0.032, 0.72), (0.76, 0.028, 0.48)]
    wind_notches_r = [(0.38, 0.030, 0.65), (0.68, 0.030, 0.58)]

    def banana_half_width(t: float) -> float:
        # Smooth organic paddle leaf tapering gracefully at base (t=0) and pointed tip (t=1)
        return 192.0 * (math.sin(max(0.0, min(1.0, t)) * math.pi) ** 0.68) * (1.0 - 0.14 * t)

    for side, notches in ((-1, wind_notches_l), (1, wind_notches_r)):
        pts = [(cx_b, 478.0)]
        n_steps = 72
        for si in range(n_steps + 1):
            t = si / n_steps
            yy_p = 478.0 - t * 452.0
            hw = banana_half_width(t)
            # Check wind tear notch
            for nt_c, nt_w, nt_depth in notches:
                if abs(t - nt_c) < nt_w:
                    u = 1.0 - abs(t - nt_c) / nt_w
                    hw *= (1.0 - nt_depth * (u ** 0.7))
            pts.append((cx_b + side * hw, yy_p))
        pts.append((cx_b, 24.0))
        base_col = (64, 124, 42, 255) if side == -1 else (74, 136, 48, 255)
        d.polygon(pts, fill=base_col)
        # Fine diagonal parallel banana veins + subtle light/dark rib stripes
        for vi in range(3, 68, 2):
            t = vi / 72.0
            yy_p = 478.0 - t * 452.0
            hw = banana_half_width(t) * 0.94
            skip = any(abs(t - nt_c) < nt_w * 1.1 for nt_c, nt_w, _ in notches)
            if skip or hw < 14.0:
                continue
            v_col = (88, 148, 54, 255) if (vi % 4 == 1) else (52, 108, 34, 255)
            d.line([(cx_b + side * 6, yy_p), (cx_b + side * hw, yy_p - hw * 0.14)], fill=v_col, width=2)
    # Pale yellow-green central midrib stalk tapering cleanly to the tip
    d.polygon([(cx_b - 12, 504), (cx_b + 12, 504), (cx_b + 3, 28), (cx_b - 3, 28)], fill=(138, 174, 72, 255))
    d.line([(cx_b, 504), (cx_b, 32)], fill=(166, 194, 92, 255), width=3)

    # --- Quadrant (0,1) [0..512, 512..1024]: Tropical Roadside Shrub / Arching Elephant Grass + Bougainvillea ---
    # Gracefully arching blades tapering strictly to sharp 1px points!
    for fi in range(38):
        frac = (fi / 37.0) - 0.5
        base_x = 256.0 + frac * 140.0
        arch_dir = frac * 2.0
        tip_x = max(24.0, min(H - 24.0, 256.0 + arch_dir * 235.0 + rng.uniform(-18, 18)))
        tip_y = H + 76.0 + (abs(arch_dir) ** 1.4) * 185.0 + rng.uniform(-22, 34)
        mid_x = 0.5 * (base_x + tip_x) - arch_dir * 18.0
        mid_y = 0.5 * (S - 18.0 + tip_y) - 72.0
        col = leaf_palette[int(rng.integers(0, len(leaf_palette)))]
        pts_l, pts_r = [], []
        for s in range(11):
            t = s / 10.0
            bx = (1 - t) ** 2 * base_x + 2 * (1 - t) * t * mid_x + t ** 2 * tip_x
            by = (1 - t) ** 2 * (S - 12.0) + 2 * (1 - t) * t * mid_y + t ** 2 * tip_y
            # Tangent perpendicular width tapering cleanly to 0 at tip (t=1.0)!
            hw = ((1.0 - t) ** 1.15) * 14.0
            pts_l.append((bx - hw, by))
            pts_r.append((bx + hw, by))
        d.polygon(pts_l + list(reversed(pts_r)), fill=col)
    # Lush broad tropical bush leaves nestled around the heart of the clump (no floating outside!)
    for _ in range(58):
        a = rng.uniform(-math.pi * 0.92, -math.pi * 0.08)
        r = rng.uniform(25.0, 178.0)
        cx = max(48.0, min(H - 48.0, 256.0 + math.cos(a) * r * 1.12))
        cy = max(H + 120.0, min(S - 32.0, S - 46.0 + math.sin(a) * r * 1.35))
        col = leaf_palette[int(rng.integers(0, len(leaf_palette)))]
        draw_leaf_oval(cx, cy, rng.uniform(24, 38), rng.uniform(12, 20), rng.uniform(0, 180), col)
    # Tropical bougainvillea / ixora blossom clusters nestled inside upper foliage
    flower_cols = [(196, 48, 102, 255), (218, 68, 120, 255), (226, 122, 48, 255)]
    for _ in range(16):
        fx = rng.uniform(108, H - 108)
        fy = rng.uniform(H + 146, H + 300)
        fc = flower_cols[int(rng.integers(0, len(flower_cols)))]
        for ox, oy in ((-6, -4), (5, -5), (0, 5), (-4, 4)):
            d.ellipse([fx + ox - 5, fy + oy - 5, fx + ox + 5, fy + oy + 5], fill=fc)

    # --- Quadrant (1,1) [512..1024, 512..1024]: Dense Cohesive Inner Canopy Cluster (Depth Filler) ---
    for _ in range(210):
        ang = rng.uniform(0.0, 2.0 * math.pi)
        rad = (rng.uniform(0.0, 1.0) ** 0.72) * 204.0
        cx = H + 256.0 + math.cos(ang) * rad
        cy = H + 256.0 + math.sin(ang) * rad
        col = leaf_palette[int(rng.integers(0, len(leaf_palette)))]
        draw_leaf_oval(cx, cy, rng.uniform(24, 40), rng.uniform(13, 22), rng.uniform(0, 180), col)

    # Apply alpha-edge dilation before AND after 1024->512 downsample to eliminate dark mipmap halos!
    rgba_arr = np.asarray(img).copy()
    rgba_dilated_hi = dilate_alpha_edges(rgba_arr, iterations=18)
    img_512 = resize_square(Image.fromarray(rgba_dilated_hi, mode="RGBA"), 512)
    rgba_dilated_512 = dilate_alpha_edges(np.asarray(img_512).copy(), iterations=12)
    save_png_clean(Image.fromarray(rgba_dilated_512, mode="RGBA"), os.path.join(OUT_DIR, "vn_foliage_atlas_rgba.png"))

    # --- 256x256 Bark & Banana Pseudostem Albedo (supersampled from 512x512) ---
    B = 512
    bark = np.zeros((B, B, 3), dtype=np.float32)
    bn = fbm_noise(B, B, seed=606, octaves=(16, 48, 128))
    xx = np.arange(B, dtype=np.float32)
    # Left half (0..256): Furrowed tropical brown-grey tree bark
    furrow = np.sin(xx[:256] * (2.0 * math.pi / 18.0)) * 16.0
    bark[:, :256, 0] = 88.0 + furrow[None, :] + (bn[:, :256] - 0.5) * 34.0
    bark[:, :256, 1] = 72.0 + furrow[None, :] * 0.85 + (bn[:, :256] - 0.5) * 28.0
    bark[:, :256, 2] = 56.0 + furrow[None, :] * 0.70 + (bn[:, :256] - 0.5) * 24.0
    # Right half (256..512): Fibrous olive-green / dried-brown banana pseudostem sheath
    yy = np.arange(B, dtype=np.float32)
    sheath = np.sin(yy[:, None] * (2.0 * math.pi / 64.0) + xx[None, 256:] * 0.04) * 14.0
    bark[:, 256:, 0] = 98.0 + sheath + (bn[:, 256:] - 0.5) * 28.0
    bark[:, 256:, 1] = 114.0 + sheath * 0.9 + (bn[:, 256:] - 0.5) * 28.0
    bark[:, 256:, 2] = 62.0 + sheath * 0.5 + (bn[:, 256:] - 0.5) * 20.0
    bark_256 = resize_square(Image.fromarray(np.clip(bark, 0, 255).astype(np.uint8), mode="RGB"), 256)
    save_jpeg_clean(bark_256, os.path.join(OUT_DIR, "vn_foliage_bark_albedo.jpg"), quality=88)
    print("[TEX] Built 512x512 vn_foliage_atlas_rgba.png (edge-dilated) + 256x256 vn_foliage_bark_albedo.jpg")


def main():
    build_vn_buildings_atlas()
    build_landmarks_signs_atlas()
    build_qcvn_gantry_atlas()
    build_concrete_arch_atlas()
    build_foliage_textures()
    total_kb = 0.0
    print("\n--- Generated Square PoT World VN Textures ---")
    for fn in sorted(os.listdir(OUT_DIR)):
        if not fn.lower().endswith((".png", ".jpg", ".jpeg")):
            continue
        fp = os.path.join(OUT_DIR, fn)
        if not os.path.isfile(fp):
            continue
        im = Image.open(fp)
        sz_kb = os.path.getsize(fp) / 1024.0
        total_kb += sz_kb
        print(f"  {fn:38s} | {im.size[0]:4d}x{im.size[1]:4d} | {im.mode:4s} | {sz_kb:7.1f} KB")
    print(f"TOTAL TEXTURES: {total_kb / 1024.0:.2f} MB")


if __name__ == "__main__":
    main()
