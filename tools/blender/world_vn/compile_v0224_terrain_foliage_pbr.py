#!/usr/bin/env python3
"""v0.2.24 Pre-Release Photo-Real Terrain PBR & Upgraded 2048 Rainforest Foliage Atlas Compiler.

Authority: ADR-0008 Rev 6.2 / Rev 6.4 / Rev 6.6.
Compiles 6 photo-real Square PoT textures (+0 MB extra VRAM; upgrades existing slots in place):
  1. assets/textures/world/dirt_laterite_albedo.jpg   (1024x1024 sRGB JPEG q=90, seamless basalt laterite)
  2. assets/textures/world/grass_tropical_albedo.jpg  (1024x1024 sRGB JPEG q=90, seamless VN olive-moss grass)
  3. assets/textures/world/rock_cliff_albedo.jpg      (1024x1024 sRGB JPEG q=90, seamless cool granite-basalt cliff)
  4. assets/textures/world/rock_cliff_normal.png      (512x512 RGB OpenGL +Y normal, mean_slope <= 0.08, HQ import)
  5. assets/textures/world/terrain_detail_normal.png  (512x512 RGB OpenGL +Y normal, mean_slope <= 0.06, HQ import)
  6. assets/world_vn/textures/vn_foliage_atlas_rgba.png (2048x2048 RGBA PNG, 4-quadrant preserved, 48px alpha-dilated)

Plus updates compress/high_quality=true on rock_cliff_normal.png.import and terrain_detail_normal.png.import,
and saves visual QA inspection sheets strictly into gitignored _staging/v0224_overhaul_qa/:
  - _staging/v0224_overhaul_qa/qa_terrain_pbr_sheet.png
  - _staging/v0224_overhaul_qa/qa_foliage_atlas_check.png
"""

from __future__ import annotations

import colorsys
import math
import os
import shutil
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
REPO_ROOT = os.path.abspath(os.path.join(SCRIPT_DIR, "..", "..", ".."))
SRC_DIR = os.path.join(REPO_ROOT, "_staging", "terrain_pbr_src")
WORLD_TEX_DIR = os.path.join(REPO_ROOT, "assets", "textures", "world")
WORLD_VN_TEX_DIR = os.path.join(REPO_ROOT, "assets", "world_vn", "textures")
QA_DIR = os.path.join(REPO_ROOT, "_staging", "v0224_overhaul_qa")

os.makedirs(WORLD_TEX_DIR, exist_ok=True)
os.makedirs(WORLD_VN_TEX_DIR, exist_ok=True)
os.makedirs(QA_DIR, exist_ok=True)


# ===========================================================================
# SHARED SEAMLESS TILING, CALIBRATION & NORMAL HELPERS
# ===========================================================================

def _load_rgb_f32(path: str, size: int = 1024) -> np.ndarray:
    if not os.path.isfile(path):
        raise FileNotFoundError(f"Missing PBR source texture: {path}")
    with Image.open(path) as im:
        rgb = im.convert("RGB")
        if rgb.size != (size, size):
            rgb = rgb.resize((size, size), Image.Resampling.LANCZOS)
        return np.asarray(rgb, dtype=np.float32) / 255.0


def _make_seamless_diamond(arr: np.ndarray) -> np.ndarray:
    """100% seamless wrap-around tile using raised-cosine half-shift diamond cross-blend (0 visible seams)."""
    h, w, _ = arr.shape
    rolled = np.roll(np.roll(arr, h // 2, axis=0), w // 2, axis=1)
    yy = np.linspace(-1.0, 1.0, h, endpoint=False, dtype=np.float32)[:, None]
    xx = np.linspace(-1.0, 1.0, w, endpoint=False, dtype=np.float32)[None, :]
    # Raised-cosine separable window peaking at center (1.0) and smoothly reaching 0.0 on all 4 borders
    wy = 0.5 * (1.0 + np.cos(np.pi * yy))
    wx = 0.5 * (1.0 + np.cos(np.pi * xx))
    w_center = (wx * wy)
    w_shifted = np.roll(np.roll(w_center, h // 2, axis=0), w // 2, axis=1)
    # Power-sharpen weights slightly to minimize mid-transition ghosting while remaining C1 seamless
    wc = np.power(np.clip(w_center, 0.0, 1.0), 1.65)
    ws = np.power(np.clip(w_shifted, 0.0, 1.0), 1.65)
    denom = np.maximum(wc + ws, 1e-6)
    alpha = (wc / denom)[:, :, None]
    return arr * alpha + rolled * (1.0 - alpha)


def _edge_seam_diff(arr: np.ndarray) -> tuple[float, float]:
    """Measure mean absolute L1 jump across horizontal & vertical wrap boundaries."""
    dx = float(np.abs(arr[:, 0, :] - arr[:, -1, :]).mean())
    dy = float(np.abs(arr[0, :, :] - arr[-1, :, :]).mean())
    return dx, dy


def _luma(arr: np.ndarray) -> np.ndarray:
    return 0.2126 * arr[:, :, 0] + 0.7152 * arr[:, :, 1] + 0.0722 * arr[:, :, 2]


def _save_srgb_jpg(arr_f32: np.ndarray, out_path: str, quality: int = 90) -> dict:
    u8 = np.clip(np.round(arr_f32 * 255.0), 0, 255).astype(np.uint8)
    im = Image.fromarray(u8, "RGB")
    # Baseline ICC-free JPEG, subsampling=0 (4:4:4 chroma) for crisp detail
    im.save(out_path, "JPEG", quality=quality, subsampling=0, optimize=True, progressive=False)
    f = u8.astype(np.float32) / 255.0
    lm = _luma(f)
    sx, sy = _edge_seam_diff(f)
    stats = {
        "kb": round(os.path.getsize(out_path) / 1024.0, 1),
        "mean_luma": round(float(lm.mean()), 4),
        "p95_srgb": round(float(np.percentile(f.max(axis=2), 95)), 4),
        "seam_xy": (round(sx, 4), round(sy, 4)),
    }
    print(f"  [TERRAIN JPG] {os.path.basename(out_path):28s} | {im.size[0]}x{im.size[1]} | {stats['kb']:6.1f} KB | "
          f"luma={stats['mean_luma']:.3f} | p95={stats['p95_srgb']:.3f} | seam={stats['seam_xy']}")
    return stats


def _compile_opengl_normal(src_path: str, out_path: str, out_size: int, target_mean_slope: float, blur_r: float) -> dict:
    with Image.open(src_path) as im:
        rgb = im.convert("RGB").resize((out_size, out_size), Image.Resampling.LANCZOS)
        if blur_r > 0.0:
            # Periodic wrap pad before Gaussian blur so borders remain 100% seamless!
            arr0 = np.asarray(rgb, dtype=np.uint8)
            pad = 8
            padded = np.pad(arr0, ((pad, pad), (pad, pad), (0, 0)), mode="wrap")
            pim = Image.fromarray(padded, "RGB").filter(ImageFilter.GaussianBlur(radius=blur_r))
            rgb = Image.fromarray(np.asarray(pim, dtype=np.uint8)[pad:-pad, pad:-pad, :], "RGB")

    arr = np.asarray(rgb, dtype=np.float32) / 255.0
    nx = arr[:, :, 0] * 2.0 - 1.0
    ny = arr[:, :, 1] * 2.0 - 1.0
    nz = np.maximum(0.15, arr[:, :, 2] * 2.0 - 1.0)
    # Re-normalize input tangent vector first
    ln = np.sqrt(nx * nx + ny * ny + nz * nz)
    nx /= ln
    ny /= ln
    nz /= ln

    cur_slope = float(np.hypot(nx, ny).mean())
    scale = min(1.0, float(target_mean_slope) / max(1e-5, cur_slope))
    nx *= scale
    ny *= scale
    nz = np.sqrt(np.clip(1.0 - nx * nx - ny * ny, 0.08, 1.0))
    ln2 = np.sqrt(nx * nx + ny * ny + nz * nz)
    nx /= ln2
    ny /= ln2
    nz /= ln2

    out_rgb = np.stack([nx * 0.5 + 0.5, ny * 0.5 + 0.5, nz * 0.5 + 0.5], axis=-1)
    u8 = np.clip(np.round(out_rgb * 255.0), 0, 255).astype(np.uint8)
    Image.fromarray(u8, "RGB").save(out_path, "PNG", optimize=True)

    # Measure quantized final OpenGL mean slope (exact verify_world_vn_assets formula)
    qnx = (u8[:, :, 0].astype(np.float32) / 255.0) * 2.0 - 1.0
    qny = (u8[:, :, 1].astype(np.float32) / 255.0) * 2.0 - 1.0
    final_slope = float(np.hypot(qnx, qny).mean())
    kb = round(os.path.getsize(out_path) / 1024.0, 1)
    print(f"  [TERRAIN NRM] {os.path.basename(out_path):28s} | {out_size}x{out_size} | {kb:6.1f} KB | "
          f"raw_slope={cur_slope:.4f} -> final_slope={final_slope:.4f}")
    return {"kb": kb, "mean_slope": round(final_slope, 4)}


def _set_import_high_quality(import_path: str) -> None:
    if not os.path.isfile(import_path):
        raise FileNotFoundError(f"Missing .import file: {import_path}")
    txt = open(import_path, "r", encoding="utf-8").read()
    if "compress/high_quality=false" in txt:
        txt = txt.replace("compress/high_quality=false", "compress/high_quality=true")
    elif "compress/high_quality=true" not in txt:
        txt = txt.replace("compress/mode=2", "compress/mode=2\ncompress/high_quality=true")
    with open(import_path, "w", encoding="utf-8", newline="\n") as f:
        f.write(txt)
    print(f"  [IMPORT HQ]   {os.path.basename(import_path)} -> compress/high_quality=true")


# ===========================================================================
# 1..5: PHOTO-REAL TERRAIN PBR TEXTURES
# ===========================================================================

def compile_terrain_pbrs() -> dict:
    print("=== COMPILING 5 PHOTO-REAL TERRAIN PBR TEXTURES (assets/textures/world/) ===")
    out = {}

    # 1. dirt_laterite_albedo.jpg (1024x1024): damp dark Tay Nguyen basalt laterite + 15% soft vertical rain rills
    soil = _load_rgb_f32(os.path.join(SRC_DIR, "src_vn_laterite_basalt_soil.jpg"), 1024)
    excav = _load_rgb_f32(os.path.join(SRC_DIR, "excavated_soil_wall_diffuse.jpg"), 1024)

    # Extract subtle vertical rainwater erosion-rill luminance modulation from excavated_soil_wall_diffuse
    exc_l = _luma(excav)
    exc_im = Image.fromarray(np.clip(exc_l * 255.0, 0, 255).astype(np.uint8), "L")
    # Vertical streak emphasis: blur vertically more gently than horizontally? Wait: rills run vertically,
    # so mild vertical blur preserves continuous vertical rill channels while removing horizontal grit!
    exc_pad = np.pad(np.asarray(exc_im, dtype=np.uint8), ((12, 12), (12, 12)), mode="wrap")
    exc_blur = np.asarray(Image.fromarray(exc_pad, "L").filter(ImageFilter.GaussianBlur(radius=4.5)), dtype=np.float32)[12:-12, 12:-12] / 255.0
    exc_ratio = exc_blur / max(0.05, float(exc_blur.mean()))
    rill_mod = 1.0 + 0.15 * np.clip(exc_ratio - 1.0, -0.45, 0.45)

    laterite = soil * rill_mod[:, :, None]
    # Enforce 100% seamless wrap-around tile edges via feathered diamond blend
    laterite = _make_seamless_diamond(laterite)
    # Calibrate to rich authentic dark damp Tay Nguyen basalt laterite brown-red (mean luma ~0.23-0.27, 0 bright orange cast)
    cur_l = float(_luma(laterite).mean())
    target_l = 0.255
    laterite = np.clip(laterite * (target_l / max(0.05, cur_l)), 0.0, 1.0)
    # Gentle earthy iron-oxide basalt richness without cartoon orange (keep B grounded, subtle warm R)
    laterite[:, :, 0] = np.clip(laterite[:, :, 0] * 1.04, 0.04, 0.72)
    laterite[:, :, 1] = np.clip(laterite[:, :, 1] * 0.97, 0.03, 0.60)
    laterite[:, :, 2] = np.clip(laterite[:, :, 2] * 0.92, 0.02, 0.50)
    # Re-center mean luma strictly into [0.22..0.28]
    cur_l2 = float(_luma(laterite).mean())
    laterite = np.clip(laterite * (0.250 / max(0.05, cur_l2)), 0.02, 0.74)
    out["dirt_laterite"] = _save_srgb_jpg(laterite, os.path.join(WORLD_TEX_DIR, "dirt_laterite_albedo.jpg"), quality=90)

    # 2. grass_tropical_albedo.jpg (1024x1024): 80% grass_ground + 20% leafy_grass (both already seamless Poly Haven CC0!)
    g_base = _load_rgb_f32(os.path.join(SRC_DIR, "grass_ground_diffuse.jpg"), 1024)
    g_leaf = _load_rgb_f32(os.path.join(SRC_DIR, "leafy_grass_diffuse.jpg"), 1024)
    # High-frequency leaf-litter injection + direct 80/20 blend
    grass = 0.80 * g_base + 0.20 * g_leaf
    # Gently shift toward authentic lush Vietnam tropical olive-moss grass (never neon, rich damp humus variety)
    gl = _luma(grass)[:, :, None]
    # Lift lush olive-green subtly while muting dry yellowish-straw washout
    r_g = grass[:, :, 0] * 0.86
    g_g = grass[:, :, 1] * 1.06
    b_g = grass[:, :, 2] * 0.78
    grass_vn = np.stack([r_g, g_g, b_g], axis=-1)
    # Preserve natural contrast & calibrate mean luma ~0.275 (strictly inside [0.24..0.31])
    cur_gl = float(_luma(grass_vn).mean())
    grass_vn = np.clip(grass_vn * (0.275 / max(0.05, cur_gl)), 0.03, 0.72)
    out["grass_tropical"] = _save_srgb_jpg(grass_vn, os.path.join(WORLD_TEX_DIR, "grass_tropical_albedo.jpg"), quality=90)

    # 3. rock_cliff_albedo.jpg (1024x1024): Poly Haven rock_face_diffuse neutralized ~48% toward cool highland granite-basalt
    rock = _load_rgb_f32(os.path.join(SRC_DIR, "rock_face_diffuse.jpg"), 1024)
    rl = _luma(rock)[:, :, None]
    # Cool weathered highland granite-basalt neutral target (matching vn_dabachong_granite_albedo.jpg)
    cool_grey = np.concatenate([rl * 0.96, rl * 0.99, rl * 1.04], axis=2)
    rock_vn = rock * 0.52 + cool_grey * 0.48
    # Lift contrast slightly for crisp highland basalt fractures and lock mean luma ~0.30 (inside [0.26..0.34])
    cur_rl = float(_luma(rock_vn).mean())
    rock_vn = np.clip(rock_vn * (0.300 / max(0.05, cur_rl)), 0.04, 0.76)
    out["rock_cliff"] = _save_srgb_jpg(rock_vn, os.path.join(WORLD_TEX_DIR, "rock_cliff_albedo.jpg"), quality=90)

    # 4. rock_cliff_normal.png (512x512, OpenGL +Y, mean_slope <= 0.08) + HQ .import
    out["rock_cliff_normal"] = _compile_opengl_normal(
        os.path.join(SRC_DIR, "rock_face_nor_gl.jpg"),
        os.path.join(WORLD_TEX_DIR, "rock_cliff_normal.png"),
        out_size=512, target_mean_slope=0.070, blur_r=0.75,
    )
    _set_import_high_quality(os.path.join(WORLD_TEX_DIR, "rock_cliff_normal.png.import"))

    # 5. terrain_detail_normal.png (512x512, OpenGL +Y, mean_slope <= 0.06) + HQ .import
    out["terrain_detail_normal"] = _compile_opengl_normal(
        os.path.join(SRC_DIR, "grass_ground_nor_gl.jpg"),
        os.path.join(WORLD_TEX_DIR, "terrain_detail_normal.png"),
        out_size=512, target_mean_slope=0.050, blur_r=0.85,
    )
    _set_import_high_quality(os.path.join(WORLD_TEX_DIR, "terrain_detail_normal.png.import"))

    return out


# ===========================================================================
# 6: UPGRADED 2048x2048 PHOTO-REAL RAINFOREST FOLIAGE ATLAS (4-QUADRANT PRESERVED)
# ===========================================================================

def _extract_bough_from_white(sub_rgb_f32: np.ndarray, target_box: int = 920, quad_size: int = 1024, deepen_b: bool = False) -> tuple[np.ndarray, np.ndarray]:
    """Extract crisp alpha-matted rainforest leaf bough from pure #FFFFFF background with ZERO white halos.

    Returns (rgb_u8 [1024,1024,3], alpha_u8 [1024,1024]).
    """
    r = sub_rgb_f32[:, :, 0]
    g = sub_rgb_f32[:, :, 1]
    b = sub_rgb_f32[:, :, 2]
    min_c = np.minimum(np.minimum(r, g), b)
    max_c = np.maximum(np.maximum(r, g), b)
    chroma = max_c - min_c

    # Blue-weighted distance from pure white (1, 1, 1):
    # White/pale-grey JPEG background has tiny distance AND tiny chroma; foliage leaves ALWAYS absorb blue!
    dist_w = np.sqrt(((1.0 - r) * 0.95) ** 2 + ((1.0 - g) * 0.90) ** 2 + ((1.0 - b) * 1.35) ** 2)

    # Crisp smooth alpha ramp: strictly 0 on pure/near-white background, smoothly 1 on opaque leaf body
    a = np.clip((dist_w - 0.115) / (0.345 - 0.115), 0.0, 1.0)
    # Suppress any low-chroma light-grey JPEG shadow artifacts near white background
    grey_bg = (min_c > 0.80) & (chroma < 0.09)
    a = np.where(grey_bg, 0.0, a)
    # Strengthen leaf interiors so sunlit micro-leaf highlights never punch alpha holes
    a = np.clip(np.power(a, 0.85), 0.0, 1.0)
    # Hard kill ultra-faint dust alpha < 0.08
    a = np.where(a < 0.08, 0.0, a)

    # COLOR DECONTAMINATION: solve C_obs = a * C_fg + (1 - a) * 1.0 for semi-transparent edge pixels!
    # Prevents ANY white/grey bright fringe around individual micro-leaves!
    a_safe = np.maximum(a, 0.25)[:, :, None]
    fg = (sub_rgb_f32 - (1.0 - a[:, :, None]) * 1.0) / a_safe
    fg = np.clip(fg, 0.0, 1.0)

    # Pull very thin edge borders (0 < a < 0.72) cleanly toward dark natural rainforest olive #2A3C1E
    dark_olive = np.array([42.0 / 255.0, 60.0 / 255.0, 30.0 / 255.0], dtype=np.float32)[None, None, :]
    edge_blend = np.clip((0.72 - a) / 0.64, 0.0, 1.0)[:, :, None]
    fg = fg * (1.0 - 0.78 * edge_blend) + dark_olive * (0.78 * edge_blend)
    # Also eliminate any remaining bright low-chroma fringe pixels on edges
    fg_min = fg.min(axis=2)
    fg_chr = fg.max(axis=2) - fg_min
    pale_edge = (a < 0.94) & (fg_min > 0.45) & (fg_chr < 0.14)
    fg = np.where(pale_edge[:, :, None], dark_olive, fg)

    # Rich natural tropical calibration (deepen midtones slightly so sunlit canopy looks dense & lush, never washed-out!)
    if deepen_b:
        # Cluster B: deeper highland pine-moss / rainforest olive tone for rich 2-tone canopy variety
        fg = np.power(np.clip(fg, 1e-4, 1.0), 1.12)
        fg[:, :, 0] *= 0.86
        fg[:, :, 1] *= 0.95
        fg[:, :, 2] *= 0.82
    else:
        # Cluster A: rich warm-olive tropical hardwood rainforest bough
        fg = np.power(np.clip(fg, 1e-4, 1.0), 1.06)
        fg[:, :, 0] *= 0.94
        fg[:, :, 1] *= 0.98
        fg[:, :, 2] *= 0.88
    fg = np.clip(fg, 0.02, 0.78)

    # Tightly crop non-transparent bounding box & scale cleanly to fill ~920x920 centered inside 1024x1024!
    ys, xs = np.where(a >= 0.15)
    assert len(xs) > 1000, "Failed extracting bough from white background!"
    y0, y1 = int(ys.min()), int(ys.max()) + 1
    x0, x1 = int(xs.min()), int(xs.max()) + 1

    crop_rgba = np.dstack([
        np.clip(np.round(fg[y0:y1, x0:x1] * 255.0), 0, 255).astype(np.uint8),
        np.clip(np.round(a[y0:y1, x0:x1] * 255.0), 0, 255).astype(np.uint8),
    ])
    cw, ch = x1 - x0, y1 - y0
    sc = float(target_box) / float(max(cw, ch))
    nw = max(16, int(round(cw * sc)))
    nh = max(16, int(round(ch * sc)))

    # Premultiply-free clean resize: resize RGB and Alpha cleanly, then re-clamp zero-alpha RGB
    im_rgb = Image.fromarray(crop_rgba[:, :, :3], "RGB").resize((nw, nh), Image.Resampling.LANCZOS)
    im_a = Image.fromarray(crop_rgba[:, :, 3], "L").resize((nw, nh), Image.Resampling.LANCZOS)

    out_rgb = np.full((quad_size, quad_size, 3), (42, 60, 30), dtype=np.uint8)
    out_a = np.zeros((quad_size, quad_size), dtype=np.uint8)
    ox = (quad_size - nw) // 2
    oy = (quad_size - nh) // 2
    out_rgb[oy:oy + nh, ox:ox + nw, :] = np.asarray(im_rgb, dtype=np.uint8)
    out_a[oy:oy + nh, ox:ox + nw] = np.asarray(im_a, dtype=np.uint8)
    # Re-clean tiny alpha < 16 after LANCZOS ringing
    out_a = np.where(out_a < 16, 0, out_a).astype(np.uint8)
    return out_rgb, out_a


def _alpha_dilate_48px(rgb_u8: np.ndarray, alpha_u8: np.ndarray, passes: int = 48) -> np.ndarray:
    """Fast 48-pixel iterative nearest-opaque RGB dilation over alpha < 200 pixels (ZERO pale mipmap halo!)."""
    out = rgb_u8.copy()
    # Seed dilation ONLY from solidly opaque non-pale interior leaf pixels so pale border pixels never bleed outward!
    min_c = out.min(axis=2)
    max_c = out.max(axis=2)
    pale_fringe = (min_c > 125) & ((max_c - min_c) < 35)
    valid = (alpha_u8 >= 205) & (~pale_fringe)
    # Pre-fill transparent/fringe regions with deep natural rainforest olive #2A3C1E
    out[alpha_u8 < 16] = (42, 60, 30)

    offsets = ((-1, 0), (1, 0), (0, -1), (0, 1), (-1, -1), (-1, 1), (1, -1), (1, 1))
    cur_rgb = out.astype(np.float32)
    cur_val = valid.copy()

    for _ in range(int(passes)):
        need = ~cur_val
        if not np.any(need):
            break
        acc_c = np.zeros_like(cur_rgb)
        acc_n = np.zeros(cur_val.shape, dtype=np.float32)
        for dy, dx in offsets:
            sh_v = np.roll(np.roll(cur_val, dy, axis=0), dx, axis=1)
            if dy == -1:
                sh_v[-1, :] = False
            elif dy == 1:
                sh_v[0, :] = False
            if dx == -1:
                sh_v[:, -1] = False
            elif dx == 1:
                sh_v[:, 0] = False
            sh_c = np.roll(np.roll(cur_rgb, dy, axis=0), dx, axis=1)
            m = (need & sh_v).astype(np.float32)
            acc_c += sh_c * m[:, :, None]
            acc_n += m
        fill = acc_n > 0.5
        if not np.any(fill):
            break
        cur_rgb[fill] = acc_c[fill] / acc_n[fill, None]
        cur_val[fill] = True

    # Keep solidly opaque interior pixels intact; slightly deepen dilated transparent halo for rich distant mips!
    is_trans = alpha_u8 < 128
    dark_olive = np.array([42.0, 60.0, 30.0], dtype=np.float32)[None, None, :]
    cur_rgb[is_trans] = cur_rgb[is_trans] * 0.72 + dark_olive[0, 0] * 0.28
    return np.clip(np.round(cur_rgb), 0, 255).astype(np.uint8)


def compile_foliage_atlas() -> dict:
    print("\n=== COMPILING UPGRADED 2048x2048 RAINFOREST FOLIAGE ATLAS (vn_foliage_atlas_rgba.png) ===")
    atlas_path = os.path.join(WORLD_VN_TEX_DIR, "vn_foliage_atlas_rgba.png")
    backup_path = os.path.join(QA_DIR, "backup_orig_vn_foliage_atlas_rgba.png")
    if not os.path.isfile(backup_path):
        shutil.copy2(atlas_path, backup_path)
        print(f"  [BACKUP] Saved original atlas for TR/BL preservation -> {backup_path}")

    # Load original atlas for exact TR (Palm) & BL (Bougainvillea) preservation
    with Image.open(backup_path) as im_orig:
        orig_rgba = np.asarray(im_orig.convert("RGBA").resize((2048, 2048), Image.Resampling.LANCZOS), dtype=np.uint8)

    # Load bespoke photo-real 2-cluster rainforest boughs on #FFFFFF background
    with Image.open(os.path.join(SRC_DIR, "src_vn_rainforest_foliage_boughs.jpg")) as im_src:
        src_rgb = np.asarray(im_src.convert("RGB"), dtype=np.float32) / 255.0
    sh, sw, _ = src_rgb.shape
    mid_x = sw // 2

    # 1. Top-Left [0..1024, 0..1024] (UV_FOL_LEAF_A): Left tropical hardwood rainforest bough
    tl_rgb, tl_a = _extract_bough_from_white(src_rgb[:, :mid_x, :], target_box=920, quad_size=1024, deepen_b=False)

    # 2. Bottom-Right [1024..2048, 1024..2048] (UV_FOL_LEAF_B): Right delicate rainforest bough (deeper highland olive)
    br_rgb, br_a = _extract_bough_from_white(src_rgb[:, mid_x:, :], target_box=920, quad_size=1024, deepen_b=True)

    # 3. Top-Right [1024..2048, 0..1024] (UV_FOL_PALM): Preserve exact palm alpha/geometry, deepen olive-moss contrast (-10% washout)
    tr_orig = orig_rgba[0:1024, 1024:2048, :]
    tr_a = tr_orig[:, :, 3].copy()
    tr_f = tr_orig[:, :, :3].astype(np.float32) / 255.0
    tr_f = np.power(np.clip(tr_f, 1e-4, 1.0), 1.12)
    tr_f[:, :, 0] *= 0.90
    tr_f[:, :, 1] *= 0.92
    tr_f[:, :, 2] *= 0.84
    tr_rgb = np.clip(np.round(tr_f * 255.0), 0, 255).astype(np.uint8)

    # 4. Bottom-Left [0..1024, 1024..2048] (UV_FOL_BOUGAINVILLEA): Preserve exact alpha/flowers, deepen leaves -8% while keeping magenta blooms crisp!
    bl_orig = orig_rgba[1024:2048, 0:1024, :]
    bl_a = bl_orig[:, :, 3].copy()
    bl_f = bl_orig[:, :, :3].astype(np.float32) / 255.0
    is_leaf = (bl_f[:, :, 1] > bl_f[:, :, 0] + 0.025)
    bl_deep = np.power(np.clip(bl_f, 1e-4, 1.0), 1.08) * 0.92
    bl_out = np.where(is_leaf[:, :, None], bl_deep, bl_f)
    bl_rgb = np.clip(np.round(bl_out * 255.0), 0, 255).astype(np.uint8)

    # Assemble 2048x2048 RGBA canvas
    full_rgb = np.zeros((2048, 2048, 3), dtype=np.uint8)
    full_a = np.zeros((2048, 2048), dtype=np.uint8)
    full_rgb[0:1024, 0:1024] = tl_rgb
    full_a[0:1024, 0:1024] = tl_a
    full_rgb[0:1024, 1024:2048] = tr_rgb
    full_a[0:1024, 1024:2048] = tr_a
    full_rgb[1024:2048, 0:1024] = bl_rgb
    full_a[1024:2048, 0:1024] = bl_a
    full_rgb[1024:2048, 1024:2048] = br_rgb
    full_a[1024:2048, 1024:2048] = br_a

    # Mandatory 48 px Alpha-Dilation pass over ALL transparent pixels (zero white mipmap halos at 400 m!)
    dilated_rgb = _alpha_dilate_48px(full_rgb, full_a, passes=48)
    out_rgba = np.dstack([dilated_rgb, full_a])
    Image.fromarray(out_rgba, "RGBA").save(atlas_path, "PNG", optimize=True)

    # Quality metrics check on opaque pixels + alpha==0 background
    op_mask = full_a >= 128
    op_rgb = dilated_rgb[op_mask].astype(np.float32) / 255.0
    p95_srgb = float(np.percentile(op_rgb.max(axis=1), 95))
    mean_luma = float((0.2126 * op_rgb[:, 0] + 0.7152 * op_rgb[:, 1] + 0.0722 * op_rgb[:, 2]).mean())
    # Sample HSV saturation across 10k opaque pixels
    step = max(1, len(op_rgb) // 10000)
    sats = [colorsys.rgb_to_hsv(float(c[0]), float(c[1]), float(c[2]))[1] for c in op_rgb[::step]]
    mean_sat = sum(sats) / max(1, len(sats))
    z_mask = full_a == 0
    z_mean_g = float(dilated_rgb[z_mask, 1].mean())
    z_white_frac = float(((dilated_rgb[z_mask, 0] > 200) & (dilated_rgb[z_mask, 1] > 200) & (dilated_rgb[z_mask, 2] > 200)).mean())
    # Check edge pixels (16 <= a < 128) for any bright white bleed
    edge_mask = (full_a >= 16) & (full_a < 128)
    edge_white_frac = float(((dilated_rgb[edge_mask, 0] > 180) & (dilated_rgb[edge_mask, 1] > 180) & (dilated_rgb[edge_mask, 2] > 180)).mean()) if np.any(edge_mask) else 0.0

    kb = round(os.path.getsize(atlas_path) / 1024.0, 1)
    print(f"  [FOLIAGE PNG] vn_foliage_atlas_rgba.png    | 2048x2048 | {kb:6.1f} KB | "
          f"luma={mean_luma:.3f} | p95={p95_srgb:.3f} | mean_sat={mean_sat:.3f} | "
          f"z_mean_g={z_mean_g:.1f} | z_white={z_white_frac*100:.2f}% | edge_white={edge_white_frac*100:.2f}%")
    assert p95_srgb <= 0.85, f"Foliage atlas too bright: p95={p95_srgb:.3f}"
    assert mean_sat <= 0.62, f"Foliage atlas too saturated: mean_sat={mean_sat:.3f}"
    assert z_white_frac < 0.001 and edge_white_frac < 0.005, f"White halo detected: z={z_white_frac}, edge={edge_white_frac}"
    return {
        "kb": kb,
        "mean_luma": round(mean_luma, 4),
        "p95_srgb": round(p95_srgb, 4),
        "mean_sat": round(mean_sat, 4),
        "edge_white_pct": round(edge_white_frac * 100.0, 3),
    }


# ===========================================================================
# VISUAL QA PREVIEW SHEETS (STRICTLY IN _staging/v0224_overhaul_qa/)
# ===========================================================================

def render_pbr_qa_sheets() -> None:
    print("\n=== RENDERING VISUAL QA SHEETS INTO _staging/v0224_overhaul_qa/ ===")

    # 1. qa_terrain_pbr_sheet.png (1800x1200): 3x2 grid showing 2x2 tiled seamless previews of all 3 albedos + 2 normals + color swatch!
    sheet = Image.new("RGB", (1800, 1200), (24, 26, 28))
    draw = ImageDraw.Draw(sheet)

    def _tile2x2(path: str, sz: int = 560) -> Image.Image:
        with Image.open(path) as im:
            half = im.convert("RGB").resize((sz // 2, sz // 2), Image.Resampling.LANCZOS)
        out = Image.new("RGB", (sz, sz))
        for ry in (0, sz // 2):
            for rx in (0, sz // 2):
                out.paste(half, (rx, ry))
        return out

    tiles = [
        ("dirt_laterite_albedo.jpg (2x2 seamless)",  os.path.join(WORLD_TEX_DIR, "dirt_laterite_albedo.jpg"), 0, 0),
        ("grass_tropical_albedo.jpg (2x2 seamless)", os.path.join(WORLD_TEX_DIR, "grass_tropical_albedo.jpg"), 1, 0),
        ("rock_cliff_albedo.jpg (2x2 seamless)",     os.path.join(WORLD_TEX_DIR, "rock_cliff_albedo.jpg"), 2, 0),
        ("rock_cliff_normal.png (2x2 seamless)",     os.path.join(WORLD_TEX_DIR, "rock_cliff_normal.png"), 0, 1),
        ("terrain_detail_normal.png (2x2 seamless)", os.path.join(WORLD_TEX_DIR, "terrain_detail_normal.png"), 1, 1),
        ("vn_dabachong_granite ref (for blend check)", os.path.join(WORLD_VN_TEX_DIR, "vn_dabachong_granite_albedo.jpg"), 2, 1),
    ]
    for label, fp, cx, cy in tiles:
        x0 = cx * 600 + 20
        y0 = cy * 600 + 32
        sheet.paste(_tile2x2(fp, 560), (x0, y0))
        draw.rectangle([x0, y0 - 26, x0 + 560, y0], fill=(18, 20, 22))
        draw.text((x0 + 8, y0 - 20), label, fill=(230, 232, 228))

    out_t = os.path.join(QA_DIR, "qa_terrain_pbr_sheet.png")
    sheet.save(out_t, "PNG", optimize=True)
    print(f"  [QA SHEET] Saved -> {out_t}")

    # 2. qa_foliage_atlas_check.png (1800x900): Left = composited over DARK sky/shadow bg (catches ANY white halo immediately!),
    #    Middle = composited over BRIGHT cyan sky bg, Right = raw dilated RGB buffer (verifies 48px dilation!).
    with Image.open(os.path.join(WORLD_VN_TEX_DIR, "vn_foliage_atlas_rgba.png")) as im_a:
        im_rgba_full = im_a.convert("RGBA")
        # Resize RGB and Alpha separately so Pillow does not premultiply alpha==0 dilated pixels to black!
        rgb_600 = np.asarray(im_rgba_full.convert("RGB").resize((600, 600), Image.Resampling.LANCZOS), dtype=np.float32) / 255.0
        a_600 = np.asarray(im_rgba_full.getchannel("A").resize((600, 600), Image.Resampling.LANCZOS), dtype=np.float32)[:, :, None] / 255.0
    rgb = rgb_600
    a = a_600

    dark_bg = np.full_like(rgb, (0.06, 0.08, 0.10))
    sky_bg = np.full_like(rgb, (0.48, 0.72, 0.88))
    comp_dark = np.clip((rgb * a + dark_bg * (1.0 - a)) * 255.0, 0, 255).astype(np.uint8)
    comp_sky = np.clip((rgb * a + sky_bg * (1.0 - a)) * 255.0, 0, 255).astype(np.uint8)
    raw_dil = np.clip(rgb * 255.0, 0, 255).astype(np.uint8)

    # Also include 2x zoomed close-up crops of TL & BR leaf borders on dark background at the bottom (300px strip)
    with Image.open(os.path.join(WORLD_VN_TEX_DIR, "vn_foliage_atlas_rgba.png")) as im_full:
        full_arr = np.asarray(im_full.convert("RGBA"), dtype=np.float32) / 255.0
    z_tl = full_arr[120:420, 120:720]     # 600x300 1:1 native pixel zoom on TL leaf outer edge!
    z_br = full_arr[1140:1440, 1140:1740] # 600x300 1:1 native pixel zoom on BR leaf outer edge!
    z_tr = full_arr[80:380, 1140:1740]    # 600x300 1:1 native pixel zoom on TR palm fronds!

    def _comp_dark_strip(patch: np.ndarray) -> Image.Image:
        pr, pa = patch[:, :, :3], patch[:, :, 3:4]
        bg = np.full_like(pr, (0.05, 0.07, 0.09))
        return Image.fromarray(np.clip((pr * pa + bg * (1.0 - pa)) * 255.0, 0, 255).astype(np.uint8), "RGB")

    f_sheet = Image.new("RGB", (1800, 940), (18, 20, 22))
    fd = ImageDraw.Draw(f_sheet)
    f_sheet.paste(Image.fromarray(comp_dark, "RGB"), (0, 28))
    f_sheet.paste(Image.fromarray(comp_sky, "RGB"), (600, 28))
    f_sheet.paste(Image.fromarray(raw_dil, "RGB"), (1200, 28))
    fd.text((10, 8), "1. 2048 Atlas over DARK BG (zero white halo check)", fill=(230, 232, 228))
    fd.text((610, 8), "2. 2048 Atlas over SKY BG (silhouette & color balance)", fill=(230, 232, 228))
    fd.text((1210, 8), "3. Raw 48px Alpha-Dilated RGB Buffer (zero white mip bleed)", fill=(230, 232, 228))

    f_sheet.paste(_comp_dark_strip(z_tl), (0, 640))
    f_sheet.paste(_comp_dark_strip(z_br), (600, 640))
    f_sheet.paste(_comp_dark_strip(z_tr), (1200, 640))
    fd.text((10, 628), "1:1 Native Zoom TL (Cluster A edge)", fill=(220, 228, 200))
    fd.text((610, 628), "1:1 Native Zoom BR (Cluster B edge)", fill=(220, 228, 200))
    fd.text((1210, 628), "1:1 Native Zoom TR (Palm enriched)", fill=(220, 228, 200))

    out_f = os.path.join(QA_DIR, "qa_foliage_atlas_check.png")
    f_sheet.save(out_f, "PNG", optimize=True)
    print(f"  [QA SHEET] Saved -> {out_f}")


def main() -> int:
    compile_terrain_pbrs()
    compile_foliage_atlas()
    render_pbr_qa_sheets()
    print("\n[DONE] Task A Terrain PBRs & 2048 Foliage Atlas compiled cleanly!")
    return 0


if __name__ == "__main__":
    sys.exit(main())
