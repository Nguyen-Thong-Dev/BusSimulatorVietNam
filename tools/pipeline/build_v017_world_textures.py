#!/usr/bin/env python3
"""Reproducible High-Craft World PBR & Vehicle Contact AO Texture Pipeline (v0.1.28 TOE3 Overhaul).

Generates 15 seamless photographic-grade PBR textures into assets/textures/:
  World PBR (assets/textures/world/):
    - asphalt_albedo.jpg           (1024x1024, ICC-free baseline JPEG q88, mean_luma 0.20..0.28)
    - asphalt_normal.png           (1024x1024, lossless RGB OpenGL +Y tangent-space normal)
    - asphalt_rough_puddle.png     (512x512, lossless RGB: R=dry rough [192..236], G=puddle [0..255], B=wear [195..255])
    - asphalt_roughness.png        (512x512, lossless L grayscale backward-compat copy of R)
    - yard_concrete_albedo.jpg     (1024x1024, JPEG q88, mean_luma 0.42..0.52)
    - yard_concrete_normal.png     (512x512, lossless RGB normal)
    - sidewalk_terrazzo_albedo.jpg (512x512, JPEG q88, mean_luma 0.48..0.56)
    - sidewalk_terrazzo_normal.png (512x512, lossless RGB normal)
    - curb_concrete_albedo.jpg     (512x512, JPEG q88, seamless U: 50% off-white / 50% charcoal-black + grime)
    - grass_tropical_albedo.jpg    (1024x1024, JPEG q88, mean_luma 0.25..0.34, mean HSV sat <= 0.43)
    - dirt_laterite_albedo.jpg     (512x512, JPEG q88, mean_luma 0.30..0.40)
    - rock_cliff_albedo.jpg        (1024x1024, JPEG q88, mean_luma 0.30..0.44, fractured basalt/granite strata)
    - rock_cliff_normal.png        (512x512, lossless RGB normal)
    - terrain_detail_normal.png    (512x512, lossless RGB normal)
  Vehicle Contact AO (assets/textures/vehicles/):
    - bus_contact_ao.png           (512x512 Square PoT, lossless RGBA8 pure black RGB, border >=16px alpha==0)

Usage:
  python tools/pipeline/build_v017_world_textures.py
  python tools/pipeline/build_v017_world_textures.py --only asphalt yard grass dirt rock terrain_normal contact_ao
"""

import argparse
import math
import os
import time
import numpy as np
from PIL import Image

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
WORLD_DIR = os.path.join(REPO_ROOT, "assets", "textures", "world")
VEH_DIR = os.path.join(REPO_ROOT, "assets", "textures", "vehicles")


# =============================================================================
# SHARED SEAMLESS MATHEMATICAL & IMAGE UTILITIES
# =============================================================================
def save_clean_jpeg(rgb_f32: np.ndarray, path: str, quality: int = 88) -> None:
    os.makedirs(os.path.dirname(path), exist_ok=True)
    u8 = np.clip(np.round(rgb_f32 * 255.0), 0, 255).astype(np.uint8)
    im = Image.fromarray(u8, mode="RGB")
    im.save(path, format="JPEG", quality=quality, subsampling=0, optimize=True, progressive=False)


def save_lossless_png(arr_u8: np.ndarray, path: str, mode: str = "RGB") -> None:
    os.makedirs(os.path.dirname(path), exist_ok=True)
    im = Image.fromarray(arr_u8, mode=mode)
    im.save(path, format="PNG", optimize=True)


def downsample_rgb(rgb_f32: np.ndarray, target_h: int, target_w: int) -> np.ndarray:
    u8 = np.clip(np.round(rgb_f32 * 255.0), 0, 255).astype(np.uint8)
    im = Image.fromarray(u8, mode="RGB").resize((target_w, target_h), Image.Resampling.LANCZOS)
    return np.asarray(im, dtype=np.float32) / 255.0


def downsample_gray(arr_f32: np.ndarray, target_h: int, target_w: int) -> np.ndarray:
    # Box/Lanczos float downsample preserving exact seamlessness via periodic padding
    pad = 8
    padded = np.pad(arr_f32, ((pad, pad), (pad, pad)), mode="wrap")
    ph, pw = padded.shape
    scale_h = target_h / float(arr_f32.shape[0])
    scale_w = target_w / float(arr_f32.shape[1])
    out_ph = int(round(ph * scale_h))
    out_pw = int(round(pw * scale_w))
    im = Image.fromarray(padded.astype(np.float32), mode="F").resize(
        (out_pw, out_ph), Image.Resampling.LANCZOS
    )
    res = np.asarray(im, dtype=np.float32)
    off_h = int(round(pad * scale_h))
    off_w = int(round(pad * scale_w))
    return res[off_h : off_h + target_h, off_w : off_w + target_w].copy()


def luma_rgb(rgb: np.ndarray) -> np.ndarray:
    return 0.2126 * rgb[:, :, 0] + 0.7152 * rgb[:, :, 1] + 0.0722 * rgb[:, :, 2]


def calibrate_luma(rgb: np.ndarray, target_mean: float, lo: float = 0.03, hi: float = 0.96) -> np.ndarray:
    cur = float(luma_rgb(rgb).mean())
    if cur < 1e-4:
        return rgb
    ratio = target_mean / cur
    out = np.clip(rgb * ratio, lo, hi)
    # Second refinement pass in case clamping shifted mean slightly
    cur2 = float(luma_rgb(out).mean())
    if abs(cur2 - target_mean) > 0.004 and cur2 > 1e-4:
        out = np.clip(out * (target_mean / cur2), lo, hi)
    return out


def smoothstep(edge0: float, edge1: float, x: np.ndarray) -> np.ndarray:
    """Standard GLSL smoothstep supporting both ascending (edge0 < edge1) and descending (edge0 > edge1) ramps."""
    diff = edge1 - edge0
    if abs(diff) < 1e-6:
        return (x >= edge1).astype(np.float32) if diff >= 0.0 else (x <= edge1).astype(np.float32)
    t = np.clip((x - edge0) / diff, 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def quintic(t: np.ndarray) -> np.ndarray:
    return t * t * t * (t * (t * 6.0 - 15.0) + 10.0)


def periodic_value_noise(h: int, w: int, py: int, px: int, seed: int) -> np.ndarray:
    """Exact tileable periodic quintic value noise on a (py, px) lattice."""
    rng = np.random.default_rng(seed)
    grid = rng.uniform(0.0, 1.0, size=(py, px)).astype(np.float32)

    ys = (np.arange(h, dtype=np.float32) / float(h)) * py
    xs = (np.arange(w, dtype=np.float32) / float(w)) * px
    iy0 = np.floor(ys).astype(np.int32) % py
    ix0 = np.floor(xs).astype(np.int32) % px
    iy1 = (iy0 + 1) % py
    ix1 = (ix0 + 1) % px

    fy = quintic(ys - np.floor(ys))[:, None]
    fx = quintic(xs - np.floor(xs))[None, :]

    v00 = grid[iy0[:, None], ix0[None, :]]
    v10 = grid[iy0[:, None], ix1[None, :]]
    v01 = grid[iy1[:, None], ix0[None, :]]
    v11 = grid[iy1[:, None], ix1[None, :]]

    top = v00 * (1.0 - fx) + v10 * fx
    bot = v01 * (1.0 - fx) + v11 * fx
    return top * (1.0 - fy) + bot * fy


def periodic_fbm(
    h: int,
    w: int,
    base_py: int,
    base_px: int,
    octaves: int = 5,
    persistence: float = 0.5,
    seed: int = 100,
) -> np.ndarray:
    total = np.zeros((h, w), dtype=np.float32)
    amp = 1.0
    amp_sum = 0.0
    py, px = base_py, base_px
    for i in range(octaves):
        if py > h or px > w:
            break
        total += amp * periodic_value_noise(h, w, py, px, seed + i * 97)
        amp_sum += amp
        amp *= persistence
        py *= 2
        px *= 2
    return total / max(1e-6, amp_sum)


def periodic_sample_bilinear(field: np.ndarray, u_norm: np.ndarray, v_norm: np.ndarray) -> np.ndarray:
    """Periodic bilinear sampling of a 2D array with normalized UV coords in any real range."""
    h, w = field.shape
    fx = (u_norm % 1.0) * w
    fy = (v_norm % 1.0) * h
    x0 = np.floor(fx).astype(np.int32) % w
    y0 = np.floor(fy).astype(np.int32) % h
    x1 = (x0 + 1) % w
    y1 = (y0 + 1) % h
    tx = fx - np.floor(fx)
    ty = fy - np.floor(fy)
    v00 = field[y0, x0]
    v10 = field[y0, x1]
    v01 = field[y1, x0]
    v11 = field[y1, x1]
    return (v00 * (1.0 - tx) + v10 * tx) * (1.0 - ty) + (v01 * (1.0 - tx) + v11 * tx) * ty


def periodic_voronoi(
    h: int,
    w: int,
    ny: int,
    nx: int,
    jitter: float = 0.90,
    seed: int = 42,
    warp_u: np.ndarray | None = None,
    warp_v: np.ndarray | None = None,
) -> dict:
    """Exact toroidal 2D Voronoi returning f1, f2, edge (f2-f1), cell_id, local_dx, local_dy."""
    rng = np.random.default_rng(seed)
    off_y = 0.5 + (rng.uniform(-0.5, 0.5, size=(ny, nx)).astype(np.float32) * jitter)
    off_x = 0.5 + (rng.uniform(-0.5, 0.5, size=(ny, nx)).astype(np.float32) * jitter)

    if warp_u is None:
        u = (np.arange(w, dtype=np.float32) + 0.5)[None, :] / float(w)
        v = (np.arange(h, dtype=np.float32) + 0.5)[:, None] / float(h)
        gx = np.broadcast_to(u * nx, (h, w))
        gy = np.broadcast_to(v * ny, (h, w))
    else:
        gx = (warp_u % 1.0) * nx
        gy = (warp_v % 1.0) * ny

    base_ix = np.floor(gx).astype(np.int32)
    base_iy = np.floor(gy).astype(np.int32)
    frac_x = gx - base_ix
    frac_y = gy - base_iy

    d1 = np.full((h, w), 1e9, dtype=np.float32)
    d2 = np.full((h, w), 1e9, dtype=np.float32)
    cid = np.zeros((h, w), dtype=np.int32)
    best_dx = np.zeros((h, w), dtype=np.float32)
    best_dy = np.zeros((h, w), dtype=np.float32)

    for dy_i in (-1, 0, 1):
        cy = (base_iy + dy_i) % ny
        for dx_i in (-1, 0, 1):
            cx = (base_ix + dx_i) % nx
            px = dx_i + off_x[cy, cx] - frac_x
            py = dy_i + off_y[cy, cx] - frac_y
            dist2 = px * px + py * py

            closer1 = dist2 < d1
            closer2 = (~closer1) & (dist2 < d2)

            d2 = np.where(closer1, d1, np.where(closer2, dist2, d2))
            d1 = np.where(closer1, dist2, d1)
            cid = np.where(closer1, cy * nx + cx, cid)
            best_dx = np.where(closer1, -px, best_dx)
            best_dy = np.where(closer1, -py, best_dy)

    f1 = np.sqrt(np.maximum(d1, 0.0))
    f2 = np.sqrt(np.maximum(d2, 0.0))
    return {
        "f1": f1,
        "f2": f2,
        "edge": f2 - f1,
        "cell_id": cid,
        "dx": best_dx,
        "dy": best_dy,
        "n_cells": ny * nx,
    }


def periodic_blur(arr: np.ndarray, passes: int = 2) -> np.ndarray:
    """Fast separable 3-tap binomial periodic blur (exact wrap, zero border seam)."""
    out = arr.astype(np.float32, copy=True)
    for _ in range(passes):
        out = 0.25 * np.roll(out, 1, axis=1) + 0.50 * out + 0.25 * np.roll(out, -1, axis=1)
        out = 0.25 * np.roll(out, 1, axis=0) + 0.50 * out + 0.25 * np.roll(out, -1, axis=0)
    return out


def height_to_opengl_normal(height: np.ndarray, strength: float = 2.5) -> np.ndarray:
    """Convert seamless 2D heightfield to OpenGL +Y tangent-space RGB uint8 normal map."""
    h = height.astype(np.float32)
    # Periodic Scharr 3x3 gradient operator (crisp isotropic derivatives, zero seam)
    h_tl = np.roll(np.roll(h, 1, axis=0), 1, axis=1)
    h_tc = np.roll(h, 1, axis=0)
    h_tr = np.roll(np.roll(h, 1, axis=0), -1, axis=1)
    h_ml = np.roll(h, 1, axis=1)
    h_mr = np.roll(h, -1, axis=1)
    h_bl = np.roll(np.roll(h, -1, axis=0), 1, axis=1)
    h_bc = np.roll(h, -1, axis=0)
    h_br = np.roll(np.roll(h, -1, axis=0), -1, axis=1)

    dh_dx = ((3.0 * h_tr + 10.0 * h_mr + 3.0 * h_br) - (3.0 * h_tl + 10.0 * h_ml + 3.0 * h_bl)) / 32.0
    dh_dy = ((3.0 * h_bl + 10.0 * h_bc + 3.0 * h_br) - (3.0 * h_tl + 10.0 * h_tc + 3.0 * h_tr)) / 32.0

    # OpenGL +Y tangent space: +U = right (+x), +V = up (-y)
    # Therefore nx = -dH/dx * strength, ny = +dH/dy * strength, nz = 1.0
    nx = -dh_dx * strength
    ny = dh_dy * strength
    nz = np.ones_like(nx)
    inv_len = 1.0 / np.sqrt(nx * nx + ny * ny + nz * nz + 1e-8)
    nx *= inv_len
    ny *= inv_len
    nz *= inv_len

    rgb = np.stack([nx * 0.5 + 0.5, ny * 0.5 + 0.5, nz * 0.5 + 0.5], axis=-1)
    return np.clip(np.round(rgb * 255.0), 0, 255).astype(np.uint8)


def make_uv_grid(h: int, w: int) -> tuple[np.ndarray, np.ndarray]:
    u = np.broadcast_to((np.arange(w, dtype=np.float32) + 0.5)[None, :] / float(w), (h, w))
    v = np.broadcast_to((np.arange(h, dtype=np.float32) + 0.5)[:, None] / float(h), (h, w))
    return u, v


# =============================================================================
# 1. HIGHWAY BASALT ASPHALT (albedo 1024, normal 1024, rough_puddle 512, rough 512)
# =============================================================================
def build_asphalt() -> None:
    t0 = time.time()
    S = 1024
    u, v = make_uv_grid(S, S)

    # Dark compacted Vietnamese highway crushed basalt/quartz aggregate (high local stone-vs-binder contrast!)
    v_coarse = periodic_voronoi(S, S, 148, 148, jitter=0.95, seed=101)
    v_med = periodic_voronoi(S, S, 265, 265, jitter=0.96, seed=202)

    rng1 = np.random.default_rng(111)
    # Stone chips range ~0.28..0.46 over dark ~0.14..0.20 bitumen binder
    stone_tone1 = rng1.normal(0.32, 0.068, size=v_coarse["n_cells"]).astype(np.float32)
    # ~7% crisp quartz/feldspar/granite aggregate glint specs
    bright_mask1 = rng1.uniform(0.0, 1.0, size=v_coarse["n_cells"]) > 0.93
    stone_tone1 = np.where(bright_mask1, rng1.uniform(0.42, 0.54, size=v_coarse["n_cells"]), stone_tone1)
    stone_tone1 = np.clip(stone_tone1, 0.16, 0.56).astype(np.float32)
    stone_warm1 = rng1.uniform(-0.032, 0.036, size=v_coarse["n_cells"]).astype(np.float32)
    stone_h1 = rng1.uniform(0.55, 1.0, size=v_coarse["n_cells"]).astype(np.float32)

    rng2 = np.random.default_rng(222)
    stone_tone2 = rng2.normal(0.28, 0.056, size=v_med["n_cells"]).astype(np.float32)
    bright_mask2 = rng2.uniform(0.0, 1.0, size=v_med["n_cells"]) > 0.95
    stone_tone2 = np.where(bright_mask2, rng2.uniform(0.38, 0.48, size=v_med["n_cells"]), stone_tone2)
    stone_tone2 = np.clip(stone_tone2, 0.15, 0.50).astype(np.float32)
    stone_h2 = rng2.uniform(0.38, 0.92, size=v_med["n_cells"]).astype(np.float32)

    # Tight compacted angular basalt chips + fine high-frequency mineral grain
    crown1 = smoothstep(0.07, 0.25, v_coarse["edge"])
    crown2 = smoothstep(0.06, 0.24, v_med["edge"])
    keep1 = (rng1.uniform(0.0, 1.0, size=v_coarse["n_cells"]) > 0.34).astype(np.float32)
    mask1 = crown1 * keep1[v_coarse["cell_id"]]
    mask2 = crown2 * (1.0 - mask1 * 0.72)

    c1_val = stone_tone1[v_coarse["cell_id"]]
    c1_w = stone_warm1[v_coarse["cell_id"]]
    c2_val = stone_tone2[v_med["cell_id"]]

    # Controlled ultra-fine mineral sand/bitumen micro-grain (sharp tooth without seam jump)
    rng_px = np.random.default_rng(309)
    micro_grain = rng_px.normal(0.0, 0.018, size=(S, S)).astype(np.float32)
    sand_fbm = periodic_fbm(S, S, 64, 64, octaves=4, persistence=0.64, seed=312)

    # Deep bitumen pores & micro-pitting between crushed basalt stones
    pore_noise = periodic_fbm(S, S, 48, 48, octaves=4, persistence=0.62, seed=404)
    pores = smoothstep(0.37, 0.21, pore_noise) * (1.0 - mask1 * 0.78)

    # Physical heightfield of aggregate & pores (crisp relief for raking TOE3 sunlight)
    h_stones = (
        0.34
        + 0.42 * mask1 * stone_h1[v_coarse["cell_id"]]
        + 0.25 * mask2 * stone_h2[v_med["cell_id"]]
        + 0.14 * (sand_fbm - 0.5)
        + 0.35 * micro_grain
        - 0.26 * pores
    )

    # Macro highway wear + subtle darker repaired asphalt patches
    macro_wear = periodic_fbm(S, S, 3, 3, octaves=4, persistence=0.50, seed=505)
    fine_dust = periodic_fbm(S, S, 16, 16, octaves=4, persistence=0.55, seed=606)
    pwu = (periodic_fbm(S, S, 3, 3, octaves=3, persistence=0.52, seed=511) - 0.5) * 0.14
    pwv = (periodic_fbm(S, S, 3, 3, octaves=3, persistence=0.52, seed=512) - 0.5) * 0.14
    patch_raw = periodic_sample_bilinear(periodic_fbm(S, S, 2, 2, octaves=3, persistence=0.52, seed=513), u + pwu, v + pwv)
    repair_patch = smoothstep(0.56, 0.72, patch_raw)

    # Sharper organic branching dark tar-sealed highway cracks
    wu = periodic_fbm(S, S, 5, 5, octaves=4, persistence=0.58, seed=707) - 0.5
    wv = periodic_fbm(S, S, 5, 5, octaves=4, persistence=0.58, seed=708) - 0.5
    v_crack = periodic_voronoi(S, S, 4, 4, jitter=0.92, seed=709, warp_u=u + wu * 0.17, warp_v=v + wv * 0.17)
    crack_zone = smoothstep(0.43, 0.68, periodic_fbm(S, S, 2, 2, octaves=3, persistence=0.5, seed=710))
    crack_core = smoothstep(0.012, 0.0022, v_crack["edge"]) * crack_zone
    crack_tar_halo = smoothstep(0.042, 0.0085, v_crack["edge"]) * crack_zone * 0.68

    # Combine heightfield
    height = h_stones - 0.52 * crack_core + 0.03 * crack_tar_halo + 0.04 * (macro_wear - 0.5)

    # Compose authentic dark compacted Vietnamese highway basalt bitumen
    bitumen_base = 0.165 + 0.042 * (sand_fbm - 0.5) + 0.025 * (fine_dust - 0.5)
    gray = bitumen_base
    gray = gray * (1.0 - mask2 * 0.54) + c2_val * (mask2 * 0.54)
    gray = gray * (1.0 - mask1 * 0.72) + c1_val * (mask1 * 0.72)
    gray += micro_grain
    gray *= 1.0 - 0.28 * pores
    gray *= 0.90 + 0.18 * macro_wear
    gray *= 1.0 - 0.13 * repair_patch
    # Sharper dark tar-sealed cracks & glossy-black bitumen sealant halo
    gray *= 1.0 - 0.28 * crack_tar_halo
    gray *= 1.0 - 0.66 * crack_core

    r = gray * (1.012 + c1_w * mask1 * 0.75)
    g = gray * (1.000 + c1_w * mask1 * 0.25)
    b = gray * (0.986 - c1_w * mask1 * 0.55)
    rgb = np.stack([r, g, b], axis=-1)
    rgb = calibrate_luma(rgb, target_mean=0.235, lo=0.05, hi=0.50)

    save_clean_jpeg(rgb, os.path.join(WORLD_DIR, "asphalt_albedo.jpg"), quality=88)

    # Crisper Tangent-space OpenGL +Y Normal Map (1024x1024)
    normal_u8 = height_to_opengl_normal(height, strength=4.2)
    save_lossless_png(normal_u8, os.path.join(WORLD_DIR, "asphalt_normal.png"), mode="RGB")

    # Packed asphalt_rough_puddle.png (512x512 RGB)
    # R: dry roughness strictly [192..236]
    rough_1024 = (
        227.0
        - 24.0 * mask1
        - 10.0 * mask2
        + 9.0 * pores
        - 22.0 * crack_tar_halo
        - 6.0 * repair_patch
        + 10.0 * (fine_dust - 0.5)
    )
    rough_512 = downsample_gray(rough_1024, 512, 512)
    r_ch = np.clip(np.round(rough_512), 192, 236).astype(np.uint8)

    # G: organic shallow puddle depression mask [0..255] (32-40% coverage > 128, sharper natural shores)
    u5, v5 = make_uv_grid(512, 512)
    pwu5 = periodic_fbm(512, 512, 2, 2, octaves=3, persistence=0.55, seed=811) - 0.5
    pwv5 = periodic_fbm(512, 512, 2, 2, octaves=3, persistence=0.55, seed=812) - 0.5
    basin_base = periodic_fbm(512, 512, 2, 2, octaves=4, persistence=0.54, seed=813)
    basin = periodic_sample_bilinear(basin_base, u5 + pwu5 * 0.14, v5 + pwv5 * 0.14)
    stone_512 = downsample_gray(h_stones, 512, 512)
    puddle_field = basin - 0.08 * (stone_512 - 0.5)
    q_edge = float(np.percentile(puddle_field, 64.0))
    puddle_norm = smoothstep(q_edge - 0.060, q_edge + 0.052, puddle_field)
    g_ch = np.clip(np.round(puddle_norm * 255.0), 0, 255).astype(np.uint8)

    # B: macro asphalt wear/patch [195..255]
    wear_blend = macro_wear * (1.0 - 0.25 * repair_patch)
    wear_512 = downsample_gray(wear_blend, 512, 512)
    wear_norm = (wear_512 - wear_512.min()) / max(1e-5, wear_512.max() - wear_512.min())
    b_ch = np.clip(np.round(196.0 + 58.0 * wear_norm), 195, 255).astype(np.uint8)

    rp_rgb = np.stack([r_ch, g_ch, b_ch], axis=-1)
    save_lossless_png(rp_rgb, os.path.join(WORLD_DIR, "asphalt_rough_puddle.png"), mode="RGB")
    save_lossless_png(r_ch, os.path.join(WORLD_DIR, "asphalt_roughness.png"), mode="L")
    cov = float(np.mean(g_ch > 128) * 100.0)
    print(f"[WORLD] Built asphalt suite in {time.time() - t0:.2f}s (luma={luma_rgb(rgb).mean():.3f}, puddle_cov={cov:.1f}%)")


# =============================================================================
# 2. TERMINAL CONCRETE APRON (yard_concrete_albedo 1024, normal 512)
# =============================================================================
def build_yard_concrete(write_normal: bool = True) -> None:
    t0 = time.time()
    S = 1024
    u, v = make_uv_grid(S, S)

    # 2x2 poured concrete slabs (seams at u = 0.0, 0.5 and v = 0.0, 0.5)
    slab_ix = (u >= 0.5).astype(np.int32)
    slab_iy = (v >= 0.5).astype(np.int32)
    slab_id = slab_iy * 2 + slab_ix
    slab_tones = np.array([0.555, 0.532, 0.520, 0.548], dtype=np.float32)
    slab_warm = np.array([0.008, -0.004, 0.004, -0.006], dtype=np.float32)

    # Distance to nearest 2x2 expansion seam (periodic!)
    du = np.minimum(np.abs(u - 0.5), np.minimum(u, 1.0 - u))
    dv = np.minimum(np.abs(v - 0.5), np.minimum(v, 1.0 - v))
    d_seam = np.minimum(du, dv)

    # Organic spalled/chipped concrete edge erosion along seams
    chip_n = periodic_fbm(S, S, 24, 24, octaves=4, persistence=0.60, seed=901)
    d_seam_warped = d_seam + (chip_n - 0.5) * 0.0042

    joint_recess = smoothstep(0.0065, 0.0022, d_seam_warped)  # deep dark sand-filled joint
    joint_chamfer = smoothstep(0.015, 0.005, d_seam_warped)   # beveled worn shoulder
    joint_ao = smoothstep(0.024, 0.003, d_seam_warped)

    # Anisotropic fine broom-finish concrete texture + fine mineral sand aggregate + crisp micro-pinholes
    broom_x = periodic_fbm(S, S, 16, 128, octaves=3, persistence=0.55, seed=902)
    broom_y = periodic_fbm(S, S, 128, 16, octaves=3, persistence=0.55, seed=903)
    broom = np.where((slab_id % 2) == 0, broom_x, broom_y)
    sand_grain = periodic_fbm(S, S, 64, 64, octaves=4, persistence=0.65, seed=904)
    rng_c = np.random.default_rng(918)
    micro_sand = rng_c.normal(0.0, 0.018, size=(S, S)).astype(np.float32)
    macro_patina = periodic_fbm(S, S, 3, 3, octaves=4, persistence=0.50, seed=905)
    # Fine poured-concrete air pinholes (tiny 2-4px pits, NOT large blotches!)
    pinhole_n = periodic_fbm(S, S, 140, 140, octaves=3, persistence=0.65, seed=906)
    pores = smoothstep(0.24, 0.14, pinhole_n) * 0.75
    # Subtle mottled rain-wash cement aggregate discoloration
    mottle = periodic_fbm(S, S, 12, 12, octaves=4, persistence=0.55, seed=919)

    # Subtle diagonal stress hairline crack inside one slab
    wu = periodic_fbm(S, S, 6, 6, octaves=3, persistence=0.55, seed=907) - 0.5
    wv = periodic_fbm(S, S, 6, 6, octaves=3, persistence=0.55, seed=908) - 0.5
    v_cr = periodic_voronoi(S, S, 3, 3, jitter=0.90, seed=909, warp_u=u + wu * 0.12, warp_v=v + wv * 0.12)
    cr_mask = smoothstep(0.62, 0.80, periodic_fbm(S, S, 2, 2, octaves=2, persistence=0.5, seed=910))
    hairline = smoothstep(0.008, 0.0015, v_cr["edge"]) * cr_mask

    # Subtle terminal bus rubber tire-dust scuffs & faint aged diesel/oil drips
    tire_n = periodic_fbm(S, S, 4, 4, octaves=3, persistence=0.5, seed=911)
    tire_band = np.exp(-(((u - 0.28 + 0.05 * np.sin(v * 2.0 * math.pi)) / 0.065) ** 2))
    tire_band += np.exp(-(((u - 0.74 + 0.04 * np.cos(v * 2.0 * math.pi)) / 0.075) ** 2))
    tire_scuff = np.clip(tire_band * smoothstep(0.38, 0.72, tire_n), 0.0, 1.0) * 0.11

    oil_raw = periodic_fbm(S, S, 5, 5, octaves=4, persistence=0.58, seed=912)
    oil_stain = smoothstep(0.75, 0.89, oil_raw) * 0.14

    # Physical heightfield (crisper broom grit & micro-relief, softer joint depth)
    height = (
        0.72
        + 0.095 * (broom - 0.5)
        + 0.128 * (sand_grain - 0.5)
        + 0.32 * micro_sand
        - 0.18 * pores
        - 0.11 * joint_chamfer
        - 0.34 * joint_recess
        - 0.20 * hairline
    )

    # Compose richer sunlit weathered concrete albedo (warmer natural cement, softer subtle joints)
    base = slab_tones[slab_id]
    base *= 0.89 + 0.20 * macro_patina
    base *= 0.94 + 0.12 * mottle
    base += 0.062 * (sand_grain - 0.5) + 0.038 * (broom - 0.5) + micro_sand
    base -= 0.12 * pores
    base *= 1.0 - tire_scuff * 1.15 - oil_stain
    base *= 1.0 - 0.055 * joint_ao - 0.16 * joint_recess - 0.20 * hairline

    # Warm natural cement tone + dusty sand settled inside subtle expansion seams
    w_t = slab_warm[slab_id]
    r = base * (1.045 + w_t) + joint_recess * 0.042
    g = base * (1.015 + w_t * 0.4) + joint_recess * 0.035
    b = base * (0.945 - w_t * 0.5) + joint_recess * 0.025 - oil_stain * 0.015
    rgb = np.stack([r, g, b], axis=-1)
    rgb = calibrate_luma(rgb, target_mean=0.465, lo=0.12, hi=0.78)

    save_clean_jpeg(rgb, os.path.join(WORLD_DIR, "yard_concrete_albedo.jpg"), quality=88)

    if write_normal:
        h512 = downsample_gray(height, 512, 512)
        normal_u8 = height_to_opengl_normal(h512, strength=3.6)
        save_lossless_png(normal_u8, os.path.join(WORLD_DIR, "yard_concrete_normal.png"), mode="RGB")
    print(f"[WORLD] Built yard_concrete in {time.time() - t0:.2f}s (luma={luma_rgb(rgb).mean():.3f}, write_normal={write_normal})")


# =============================================================================
# 3. VIETNAMESE TERRAZZO SIDEWALK (512 albedo + 512 normal, rendered at 1024)
# =============================================================================
def build_sidewalk_terrazzo() -> None:
    t0 = time.time()
    S = 1024
    u, v = make_uv_grid(S, S)

    # 4x4 grid of classic Vietnamese urban grooved terrazzo sidewalk tiles (gach terrazzo 4 o)
    N = 4
    tu = (u * N) % 1.0
    tv = (v * N) % 1.0
    tile_ix = np.floor(u * N).astype(np.int32) % N
    tile_iy = np.floor(v * N).astype(np.int32) % N
    tile_id = tile_iy * N + tile_ix

    rng = np.random.default_rng(1201)
    tile_tone = rng.uniform(0.49, 0.57, size=N * N).astype(np.float32)
    tile_warm = rng.uniform(-0.018, 0.022, size=N * N).astype(np.float32)

    # Subtle micro-wear edge noise
    edge_n = (periodic_fbm(S, S, 32, 32, octaves=3, persistence=0.55, seed=1202) - 0.5) * 0.008

    # Distance to outer tile mortar border (tu=0/1, tv=0/1)
    d_outer_u = np.minimum(tu, 1.0 - tu)
    d_outer_v = np.minimum(tv, 1.0 - tv)
    d_outer = np.minimum(d_outer_u, d_outer_v) + edge_n * 0.6

    # Authentic Vietnamese inner chamfered drainage grooves:
    # 1) Cross grooves dividing each tile into 4 sub-squares (tu=0.5, tv=0.5)
    # 2) Classic inner perimeter frame groove at 0.085 from tile edge
    d_cross = np.minimum(np.abs(tu - 0.5), np.abs(tv - 0.5)) + edge_n * 0.4
    d_frame = np.abs(np.minimum(d_outer_u, d_outer_v) - 0.11) + edge_n * 0.35
    in_inner_field = (d_outer_u > 0.11) & (d_outer_v > 0.11)
    d_cross_masked = np.where(in_inner_field, d_cross, 1.0)

    # Mortar joint (outer border) & V-groove channels (inner grooves)
    mortar = smoothstep(0.024, 0.010, d_outer)
    outer_bevel = smoothstep(0.048, 0.020, d_outer)
    inner_groove = np.maximum(
        smoothstep(0.022, 0.006, d_cross_masked),
        smoothstep(0.018, 0.005, d_frame),
    ) * (1.0 - mortar)

    # Terrazzo crushed marble/granite aggregate chips embedded inside cement surface
    v_chip1 = periodic_voronoi(S, S, 96, 96, jitter=0.92, seed=1203)
    v_chip2 = periodic_voronoi(S, S, 180, 180, jitter=0.95, seed=1204)
    rng_c = np.random.default_rng(1205)
    chip_keep = (rng_c.uniform(0.0, 1.0, size=v_chip1["n_cells"]) > 0.42).astype(np.float32)
    chip_col_r = rng_c.choice(np.array([0.34, 0.46, 0.64, 0.74, 0.58], dtype=np.float32), size=v_chip1["n_cells"])
    chip_col_g = chip_col_r * rng_c.uniform(0.95, 1.02, size=v_chip1["n_cells"]).astype(np.float32)
    chip_col_b = chip_col_r * rng_c.uniform(0.88, 1.00, size=v_chip1["n_cells"]).astype(np.float32)
    chip_mask = smoothstep(0.14, 0.28, v_chip1["edge"]) * chip_keep[v_chip1["cell_id"]]

    fine_grain = periodic_fbm(S, S, 40, 40, octaves=4, persistence=0.60, seed=1206)
    patina = periodic_fbm(S, S, 4, 4, octaves=4, persistence=0.52, seed=1207)

    # Physical heightfield
    height = (
        0.78
        + 0.035 * chip_mask
        + 0.03 * (fine_grain - 0.5)
        - 0.14 * outer_bevel
        - 0.44 * mortar
        - 0.30 * inner_groove
    )

    # Compose muted warm grey/sandstone Vietnamese terrazzo cement albedo
    base = tile_tone[tile_id] * (0.91 + 0.17 * patina) + 0.04 * (fine_grain - 0.5)
    wt = tile_warm[tile_id]
    r = base * (1.04 + wt)
    g = base * (1.01 + wt * 0.4)
    b = base * (0.94 - wt * 0.5)

    # Blend terrazzo stone flecks onto flat tile faces
    chip_blend = chip_mask * 0.42 * (1.0 - mortar) * (1.0 - inner_groove)
    r = r * (1.0 - chip_blend) + chip_col_r[v_chip1["cell_id"]] * chip_blend
    g = g * (1.0 - chip_blend) + chip_col_g[v_chip1["cell_id"]] * chip_blend
    b = b * (1.0 - chip_blend) + chip_col_b[v_chip1["cell_id"]] * chip_blend

    # Dusty warm sand settled in mortar joints & drainage grooves + AO darkening
    sand_r, sand_g, sand_b = 0.46, 0.41, 0.34
    groove_dust = np.clip(inner_groove * 0.55 + mortar * 0.78, 0.0, 0.85)
    r = r * (1.0 - groove_dust * 0.65) + sand_r * (groove_dust * 0.45)
    g = g * (1.0 - groove_dust * 0.65) + sand_g * (groove_dust * 0.45)
    b = b * (1.0 - groove_dust * 0.65) + sand_b * (groove_dust * 0.45)

    # Subtle ambient occlusion in deepest mortar crevices
    ao = 1.0 - 0.32 * mortar - 0.22 * inner_groove
    rgb1024 = np.stack([r * ao, g * ao, b * ao], axis=-1)
    rgb512 = downsample_rgb(rgb1024, 512, 512)
    rgb512 = calibrate_luma(rgb512, target_mean=0.520, lo=0.14, hi=0.82)

    save_clean_jpeg(rgb512, os.path.join(WORLD_DIR, "sidewalk_terrazzo_albedo.jpg"), quality=88)

    h512 = downsample_gray(height, 512, 512)
    normal_u8 = height_to_opengl_normal(h512, strength=3.4)
    save_lossless_png(normal_u8, os.path.join(WORLD_DIR, "sidewalk_terrazzo_normal.png"), mode="RGB")
    print(f"[WORLD] Built sidewalk_terrazzo in {time.time() - t0:.2f}s (luma={luma_rgb(rgb512).mean():.3f})")


# =============================================================================
# 4. VIETNAMESE BLACK-WHITE PAINTED CURB (curb_concrete_albedo.jpg 512)
# =============================================================================
def build_curb_concrete() -> None:
    t0 = time.time()
    S = 512
    u, v = make_uv_grid(S, S)

    # Underlying poured concrete texture (seamless in U!)
    conc_macro = periodic_fbm(S, S, 4, 4, octaves=4, persistence=0.52, seed=1401)
    conc_grain = periodic_fbm(S, S, 24, 24, octaves=4, persistence=0.60, seed=1402)
    pores = smoothstep(0.27, 0.14, periodic_fbm(S, S, 48, 48, octaves=3, persistence=0.62, seed=1403))

    raw_conc_l = 0.47 + 0.08 * (conc_macro - 0.5) + 0.07 * (conc_grain - 0.5) - 0.14 * pores
    raw_conc = np.stack([raw_conc_l * 1.03, raw_conc_l * 1.00, raw_conc_l * 0.94], axis=-1)

    # Distance to the 50% paint boundary (u=0.5) and wrap boundary (u=0.0/1.0)
    d_bound = np.minimum(np.abs(u - 0.5), np.minimum(u, 1.0 - u))
    # Subtle organic brush/stencil irregularity along boundary (seamless in U!)
    edge_jagged = (periodic_fbm(S, S, 16, 16, octaves=4, persistence=0.60, seed=1404) - 0.5) * 0.010
    # Left 50% (u in [0..0.5]) off-white, right 50% (u in [0.5..1.0]) charcoal-black
    dist_w = np.minimum(u, 0.5 - u)  # >0 on left half, <0 on right half
    white_fac = smoothstep(-0.005, 0.005, dist_w + edge_jagged * 0.55)

    # Weathered warm off-white paint vs weathered charcoal-black paint
    paint_w = np.stack(
        [
            0.80 + 0.06 * (conc_macro - 0.5) + 0.04 * (conc_grain - 0.5),
            0.78 + 0.06 * (conc_macro - 0.5) + 0.04 * (conc_grain - 0.5),
            0.74 + 0.05 * (conc_macro - 0.5) + 0.04 * (conc_grain - 0.5),
        ],
        axis=-1,
    )
    paint_b = np.stack(
        [
            0.18 + 0.04 * (conc_macro - 0.5) + 0.03 * (conc_grain - 0.5),
            0.185 + 0.04 * (conc_macro - 0.5) + 0.03 * (conc_grain - 0.5),
            0.195 + 0.04 * (conc_macro - 0.5) + 0.03 * (conc_grain - 0.5),
        ],
        axis=-1,
    )
    painted = paint_b * (1.0 - white_fac[:, :, None]) + paint_w * white_fac[:, :, None]

    # Chipped / flaked paint along the 50% boundary & beveled nose exposing bare concrete
    flake_n = periodic_fbm(S, S, 18, 18, octaves=4, persistence=0.62, seed=1405)
    bound_chip = smoothstep(0.048, 0.003, d_bound) * smoothstep(0.46, 0.68, flake_n)
    bevel_band = np.exp(-(((v - 0.30) / 0.13) ** 2))
    scrape_chip = bevel_band * smoothstep(0.66, 0.80, flake_n) * 0.85
    chip_mask = np.clip(np.maximum(bound_chip, scrape_chip) + pores * 0.45, 0.0, 0.90)

    rgb = painted * (1.0 - chip_mask[:, :, None]) + raw_conc * chip_mask[:, :, None]

    # Subtle concrete block joint seam right at u=0.5 and u=0/1
    seam_ao = smoothstep(0.012, 0.002, d_bound) * 0.28
    rgb *= 1.0 - seam_ao[:, :, None]

    # Subtle rubber tire rub scuffs on white half
    scuff_n = periodic_fbm(S, S, 6, 12, octaves=3, persistence=0.55, seed=1406)
    scuff = bevel_band * smoothstep(0.66, 0.86, scuff_n) * white_fac * 0.24
    rgb = rgb * (1.0 - scuff[:, :, None]) + np.array([0.24, 0.24, 0.24], dtype=np.float32) * scuff[:, :, None]

    # Reddish-brown Vietnamese roadside splash grime along bottom edge (high v near bottom!)
    splash_n = periodic_fbm(S, S, 10, 14, octaves=4, persistence=0.60, seed=1407)
    bottom_grad = smoothstep(0.64, 0.98, v + (splash_n - 0.5) * 0.18)
    splash_droplets = smoothstep(0.55, 0.92, v) * smoothstep(0.58, 0.78, splash_n) * 0.55
    grime_amt = np.clip(bottom_grad * 0.62 + splash_droplets, 0.0, 0.78)
    grime_col = np.array([0.38, 0.27, 0.20], dtype=np.float32)
    rgb = rgb * (1.0 - grime_amt[:, :, None]) + grime_col[None, None, :] * grime_amt[:, :, None]

    # Very light weather dust at top edge (low v)
    top_dust = smoothstep(0.14, 0.0, v) * 0.14 * conc_macro
    rgb = rgb * (1.0 - top_dust[:, :, None]) + np.array([0.48, 0.46, 0.42], dtype=np.float32) * top_dust[:, :, None]

    rgb = np.clip(rgb, 0.08, 0.86)
    save_clean_jpeg(rgb, os.path.join(WORLD_DIR, "curb_concrete_albedo.jpg"), quality=88)
    print(f"[WORLD] Built curb_concrete in {time.time() - t0:.2f}s (luma={luma_rgb(rgb).mean():.3f})")


# =============================================================================
# 5. DESATURATED TROPICAL OLIVE GRASS (1024x1024, true individual blades + thatch)
# =============================================================================
def build_grass_tropical() -> None:
    t0 = time.time()
    S = 1024

    # Layer 1: Dark earthy tropical soil & matted dead thatch base (100% seamless)
    soil_macro = periodic_fbm(S, S, 4, 4, octaves=4, persistence=0.55, seed=1601)
    soil_micro = periodic_fbm(S, S, 32, 32, octaves=4, persistence=0.62, seed=1602)
    thatch_n = periodic_fbm(S, S, 64, 16, octaves=3, persistence=0.58, seed=1603)

    canvas = np.zeros((S, S, 3), dtype=np.float32)
    # Deeper dark humic tropical soil & shaded root base (anchors vibrant olive-emerald tufts!)
    canvas[:, :, 0] = 0.13 + 0.05 * soil_macro + 0.04 * soil_micro + 0.02 * thatch_n
    canvas[:, :, 1] = 0.15 + 0.05 * soil_macro + 0.04 * soil_micro + 0.02 * thatch_n
    canvas[:, :, 2] = 0.08 + 0.03 * soil_macro + 0.02 * soil_micro

    # Macro vegetation health / dry-patch modulation map (natural roadside tufts & worn spots)
    clump_map = periodic_fbm(S, S, 5, 5, octaves=3, persistence=0.55, seed=1604)
    dry_zone_map = periodic_fbm(S, S, 4, 4, octaves=3, persistence=0.52, seed=1605)

    # Layer 2: Vectorized toroidal rendering of 64,000 individual curved olive-emerald grass blades!
    # Rendered in 3 depth tiers: dark shaded root blades -> rich tropical emerald-olive tufts -> sunlit blade tips
    rng = np.random.default_rng(1607)

    # Generate tuft centers so grass forms authentic Southeast Asian clumping tufts (not uniform static!)
    n_tufts = 950
    tuft_x = rng.uniform(0.0, S, size=n_tufts).astype(np.float32)
    tuft_y = rng.uniform(0.0, S, size=n_tufts).astype(np.float32)
    tuft_rad = rng.uniform(8.0, 26.0, size=n_tufts).astype(np.float32)

    tiers = [
        # (count, len_lo, len_hi, width_px, shadow_str, base_rgb_range, tip_rgb_range, dry_prob)
        (
            23000,
            10.0,
            24.0,
            2.1,
            0.40,
            (0.12, 0.19, 0.09),
            (0.24, 0.34, 0.14),
            0.12,
        ),
        (
            25000,
            12.0,
            30.0,
            1.7,
            0.34,
            (0.17, 0.27, 0.11),
            (0.32, 0.43, 0.18),
            0.15,
        ),
        (
            17000,
            10.0,
            26.0,
            1.3,
            0.26,
            (0.22, 0.34, 0.14),
            (0.41, 0.51, 0.23),
            0.18,
        ),
    ]

    # Soft directional breeze bias so blades flow organically rather than purely isotropic fuzz
    wind_base = 0.42  # radians (~24 deg)

    for tier_idx, (count, l_lo, l_hi, w_px, sh_str, base_col, tip_col, dry_prob) in enumerate(tiers):
        # 70% anchored near clumps, 30% scattered fill
        use_tuft = rng.uniform(0.0, 1.0, size=count) < 0.70
        t_ids = rng.integers(0, n_tufts, size=count)
        ang_off = rng.uniform(0.0, 2.0 * math.pi, size=count).astype(np.float32)
        rad_off = rng.uniform(0.0, 1.0, size=count).astype(np.float32) ** 0.7 * tuft_rad[t_ids]
        x0 = np.where(use_tuft, (tuft_x[t_ids] + np.cos(ang_off) * rad_off) % S, rng.uniform(0.0, S, size=count))
        y0 = np.where(use_tuft, (tuft_y[t_ids] + np.sin(ang_off) * rad_off) % S, rng.uniform(0.0, S, size=count))

        # Natural clumping density variation revealing dark shaded roots between lush tufts
        ix_chk = x0.astype(np.int32) % S
        iy_chk = y0.astype(np.int32) % S
        keep = rng.uniform(0.0, 1.0, size=count) < (0.48 + 0.68 * clump_map[iy_chk, ix_chk])
        x0 = x0[keep].astype(np.float32)
        y0 = y0[keep].astype(np.float32)
        n_b = x0.shape[0]

        lengths = rng.uniform(l_lo, l_hi, size=n_b).astype(np.float32)
        # Blade angle radiates slightly outward from clump + subtle breeze + full 360 organic spread
        angles = wind_base + rng.normal(0.0, 1.35, size=n_b).astype(np.float32)
        curv = rng.normal(0.0, 0.45, size=n_b).astype(np.float32)

        # Pick rich olive-emerald vs dry sun-baked straw color per blade
        dry_local = dry_zone_map[y0.astype(np.int32) % S, x0.astype(np.int32) % S]
        is_dry = rng.uniform(0.0, 1.0, size=n_b) < (dry_prob * (0.65 + 0.75 * dry_local))
        jit = rng.uniform(0.85, 1.15, size=(n_b, 1)).astype(np.float32)

        b_col = np.empty((n_b, 3), dtype=np.float32)
        t_col = np.empty((n_b, 3), dtype=np.float32)
        b_col[~is_dry] = np.array(base_col, dtype=np.float32)
        t_col[~is_dry] = np.array(tip_col, dtype=np.float32)
        # Dry straw/ochre stalks (natural sun-warmed khaki)
        b_col[is_dry] = np.array([0.28, 0.25, 0.15], dtype=np.float32)
        t_col[is_dry] = np.array([0.48, 0.43, 0.26], dtype=np.float32)
        b_col *= jit
        t_col *= jit

        # Stamp blades in vectorized steps along t in [0..1]
        n_steps = 12
        ts = np.linspace(0.0, 1.0, n_steps, dtype=np.float32)
        dx_dir = np.cos(angles)
        dy_dir = np.sin(angles)
        nx_dir = -dy_dir
        ny_dir = dx_dir

        for si, t in enumerate(ts):
            bend = curv * (t * t) * lengths * 0.28
            bx = x0 + dx_dir * (t * lengths) + nx_dir * bend
            by = y0 + dy_dir * (t * lengths) + ny_dir * bend

            # Blade shadow cast slightly down-right (+2, +2)
            sx = np.floor(bx + 1.8).astype(np.int32) % S
            sy = np.floor(by + 1.8).astype(np.int32) % S
            canvas[sy, sx] *= 1.0 - sh_str * (1.0 - 0.4 * t)

            # Tapered blade color from shaded root to sunlit tip
            col = b_col * (1.0 - t) + t_col * t
            ix = np.floor(bx).astype(np.int32) % S
            iy = np.floor(by).astype(np.int32) % S
            alpha_c = 0.84 * (1.0 - 0.25 * t)
            canvas[iy, ix] = canvas[iy, ix] * (1.0 - alpha_c) + col * alpha_c

            # Width thickening near base/mid of each blade
            if w_px > 1.4 and t < 0.72:
                ix2 = np.floor(bx + nx_dir * 0.95).astype(np.int32) % S
                iy2 = np.floor(by + ny_dir * 0.95).astype(np.int32) % S
                a2 = alpha_c * 0.62
                canvas[iy2, ix2] = canvas[iy2, ix2] * (1.0 - a2) + (col * 0.93) * a2

    # Gentle periodic anti-aliasing pass (eliminates 1px mobile mipmap shimmer while keeping crisp blades)
    canvas = canvas * 0.68 + periodic_blur(canvas, passes=1) * 0.32

    # Natural sunlit clump-shadow macro variation
    dust_var = periodic_fbm(S, S, 4, 4, octaves=3, persistence=0.5, seed=1608)
    canvas *= 0.88 + 0.24 * dust_var[:, :, None]

    # Enforce authentic sunlit tropical olive-emerald saturation (target ~0.390, strictly <= 0.43 post-JPEG!)
    cmax = np.max(canvas, axis=2)
    cmin = np.min(canvas, axis=2)
    cur_sat = float(np.mean((cmax - cmin) / np.maximum(cmax, 1e-5)))
    target_sat = 0.390
    if cur_sat > target_sat:
        lum = luma_rgb(canvas)[:, :, None]
        desat_factor = target_sat / cur_sat
        canvas = np.clip(lum + (canvas - lum) * desat_factor, 0.0, 1.0)

    # Strict luminance calibration inside 0.25..0.34 (target 0.285)
    rgb = calibrate_luma(canvas, target_mean=0.285, lo=0.05, hi=0.62)

    # Re-check HSV saturation after calibration and clamp strictly <= 0.405 pre-JPEG
    cmax2 = np.max(rgb, axis=2)
    cmin2 = np.min(rgb, axis=2)
    final_sat = float(np.mean((cmax2 - cmin2) / np.maximum(cmax2, 1e-5)))
    if final_sat > 0.405:
        lum2 = luma_rgb(rgb)[:, :, None]
        rgb = np.clip(lum2 + (rgb - lum2) * (0.390 / final_sat), 0.05, 0.62)
        rgb = calibrate_luma(rgb, target_mean=0.285, lo=0.05, hi=0.62)
        cmax2 = np.max(rgb, axis=2)
        cmin2 = np.min(rgb, axis=2)
        final_sat = float(np.mean((cmax2 - cmin2) / np.maximum(cmax2, 1e-5)))
    save_clean_jpeg(rgb, os.path.join(WORLD_DIR, "grass_tropical_albedo.jpg"), quality=88)
    print(
        f"[WORLD] Built grass_tropical in {time.time() - t0:.2f}s "
        f"(luma={luma_rgb(rgb).mean():.3f}, mean_hsv_sat={final_sat:.3f})"
    )


# =============================================================================
# 6. RED LATERITE DIRT & GRAVEL VERGE (dirt_laterite_albedo.jpg 512)
# =============================================================================
def build_dirt_laterite() -> None:
    t0 = time.time()
    S = 1024  # Generate at 1024 and Lanczos-downsample to 512 for razor-crisp pebbles!
    u, v = make_uv_grid(S, S)

    # Compacted Vietnamese red-ochre laterite clay soil
    soil_macro = periodic_fbm(S, S, 3, 3, octaves=4, persistence=0.55, seed=1801)
    soil_med = periodic_fbm(S, S, 12, 12, octaves=4, persistence=0.58, seed=1802)
    soil_fine = periodic_fbm(S, S, 48, 48, octaves=4, persistence=0.62, seed=1803)

    # Subtle rain-erosion micro-rills & dusty wheel-edge compaction streaks
    rills = periodic_fbm(S, S, 6, 24, octaves=3, persistence=0.55, seed=1804)

    # Deeper warm Central Highlands iron-rich red-ochre laterite palette
    r = 0.46 + 0.12 * (soil_macro - 0.5) + 0.08 * (soil_med - 0.5) + 0.07 * (soil_fine - 0.5) + 0.03 * (rills - 0.5)
    g = 0.26 + 0.08 * (soil_macro - 0.5) + 0.06 * (soil_med - 0.5) + 0.05 * (soil_fine - 0.5) + 0.02 * (rills - 0.5)
    b = 0.15 + 0.05 * (soil_macro - 0.5) + 0.04 * (soil_med - 0.5) + 0.04 * (soil_fine - 0.5)
    rgb = np.stack([r, g, b], axis=-1)

    # Multi-scale angular grey-tan crushed gravel pebbles embedded in the red laterite!
    pebble_layers = [
        # (grid_n, occupancy, shadow_w, size_cut, seed)
        (96, 0.42, 0.20, 0.18, 1810),   # fine grit & sand pebbles
        (44, 0.30, 0.26, 0.24, 1820),   # medium crushed gravel
        (22, 0.19, 0.32, 0.28, 1830),   # larger angular verge stones
    ]

    for grid_n, occ, sh_w, edge_cut, seed in pebble_layers:
        wu = (periodic_fbm(S, S, 8, 8, octaves=2, persistence=0.5, seed=seed + 1) - 0.5) * 0.025
        wv = (periodic_fbm(S, S, 8, 8, octaves=2, persistence=0.5, seed=seed + 2) - 0.5) * 0.025
        vo = periodic_voronoi(S, S, grid_n, grid_n, jitter=0.90, seed=seed, warp_u=u + wu, warp_v=v + wv)
        rng = np.random.default_rng(seed + 5)

        n_c = vo["n_cells"]
        keep = (rng.uniform(0.0, 1.0, size=n_c) < occ).astype(np.float32)
        # Angular dusty road-base stone colors (warm basalt-grey, dusty sandstone, red-ochre laterite nodule; zero blue cast!)
        p_type = rng.uniform(0.0, 1.0, size=n_c)
        pr = np.where(
            p_type < 0.42,
            rng.uniform(0.42, 0.56, n_c),
            np.where(p_type < 0.76, rng.uniform(0.50, 0.64, n_c), rng.uniform(0.48, 0.60, n_c)),
        ).astype(np.float32)
        pg = np.where(
            p_type < 0.42,
            pr * rng.uniform(0.91, 0.96, n_c),
            np.where(p_type < 0.76, pr * rng.uniform(0.82, 0.90, n_c), pr * rng.uniform(0.66, 0.76, n_c)),
        ).astype(np.float32)
        pb = np.where(
            p_type < 0.42,
            pg * rng.uniform(0.86, 0.93, n_c),
            np.where(p_type < 0.76, pg * rng.uniform(0.75, 0.84, n_c), pg * rng.uniform(0.62, 0.74, n_c)),
        ).astype(np.float32)

        # Crisp angular pebble silhouette & soft embedded contact shadow halo
        peb_mask = smoothstep(edge_cut, edge_cut + 0.08, vo["edge"]) * smoothstep(0.48, 0.24, vo["f1"]) * keep[vo["cell_id"]]
        shadow_halo = smoothstep(edge_cut - 0.06, edge_cut + 0.06, vo["edge"]) * smoothstep(0.54, 0.30, vo["f1"]) * keep[vo["cell_id"]]
        shadow_only = np.clip(shadow_halo - peb_mask, 0.0, 1.0)

        # Directional 3D pebble facet shading (lit from top-left) + warm laterite dust coating
        lit = np.clip(1.0 - 0.40 * vo["dx"] - 0.45 * vo["dy"], 0.70, 1.22)
        dust_coat = 0.22 + 0.45 * (1.0 - smoothstep(edge_cut + 0.04, edge_cut + 0.16, vo["edge"]))

        rgb *= 1.0 - (shadow_only * sh_w)[:, :, None]
        p_col = np.stack(
            [
                pr[vo["cell_id"]] * lit,
                pg[vo["cell_id"]] * lit,
                pb[vo["cell_id"]] * lit,
            ],
            axis=-1,
        )
        p_col = p_col * (1.0 - dust_coat[:, :, None]) + np.array([0.49, 0.31, 0.20], dtype=np.float32) * dust_coat[:, :, None]
        rgb = rgb * (1.0 - peb_mask[:, :, None]) + p_col * peb_mask[:, :, None]

    # Add fine compacted sandy soil grit across the whole verge for crisp macro-photography feel
    rng_g = np.random.default_rng(1840)
    rgb += rng_g.normal(0.0, 0.018, size=(S, S, 1)).astype(np.float32)

    rgb512 = downsample_rgb(rgb, 512, 512)
    rgb512 = calibrate_luma(rgb512, target_mean=0.345, lo=0.08, hi=0.72)
    save_clean_jpeg(rgb512, os.path.join(WORLD_DIR, "dirt_laterite_albedo.jpg"), quality=88)
    print(f"[WORLD] Built dirt_laterite in {time.time() - t0:.2f}s (luma={luma_rgb(rgb512).mean():.3f})")


# =============================================================================
# 7. CENTRAL HIGHLANDS GRANITE / LATERITE CUT-BANK ROCK CLIFF (1024 + 512 normal)
#    ZERO horizontal sine-wave stripes! Multi-scale interlocking angular fractured granite!
# =============================================================================
def build_rock_cliff(write_normal: bool = True) -> None:
    t0 = time.time()
    S = 1024
    u, v = make_uv_grid(S, S)

    # Jagged crystalline fracture warp (angular stepped rock breaks, NOT smooth bubbles!)
    jagged_u = (periodic_fbm(S, S, 5, 5, octaves=4, persistence=0.60, seed=2101) - 0.5) * 0.11
    jagged_v = (periodic_fbm(S, S, 5, 5, octaves=4, persistence=0.60, seed=2102) - 0.5) * 0.11
    fine_wu = (periodic_fbm(S, S, 18, 18, octaves=3, persistence=0.62, seed=2103) - 0.5) * 0.028
    fine_wv = (periodic_fbm(S, S, 18, 18, octaves=3, persistence=0.62, seed=2104) - 0.5) * 0.028

    u_w = u + jagged_u + fine_wu
    v_w = v + jagged_v + fine_wv

    # Layer 1: Broad interlocking angular granite cliff masses (anisotropic 4x7 slabs)
    v_mass = periodic_voronoi(S, S, 4, 7, jitter=0.92, seed=2108, warp_u=u_w, warp_v=v_w)
    rng_a = np.random.default_rng(2109)
    na = v_mass["n_cells"]
    a_height = rng_a.uniform(0.36, 0.98, size=na).astype(np.float32)
    a_tx = rng_a.uniform(-0.32, 0.32, size=na).astype(np.float32)
    a_ty = rng_a.uniform(-0.36, 0.36, size=na).astype(np.float32)
    # Authentic weathered highland granite palette (strictly neutral-warm: R >= G >= B, ZERO purple!)
    a_r = rng_a.uniform(0.44, 0.58, size=na).astype(np.float32)
    a_g = a_r * rng_a.uniform(0.92, 0.98, size=na).astype(np.float32)
    a_b = a_g * rng_a.uniform(0.86, 0.96, size=na).astype(np.float32)

    cid_a = v_mass["cell_id"]
    bevel_a = smoothstep(0.015, 0.11, v_mass["edge"])
    crevice_a = smoothstep(0.048, 0.008, v_mass["edge"])
    plane_a = np.clip(a_height[cid_a] + a_tx[cid_a] * v_mass["dx"] + a_ty[cid_a] * v_mass["dy"], 0.12, 1.05)
    h_mass = plane_a * (0.24 + 0.76 * bevel_a)

    # Layer 2: Cross-sheared angular boulders (8x6 asymmetric fracture planes!)
    v_big = periodic_voronoi(S, S, 8, 6, jitter=0.90, seed=2110, warp_u=u + jagged_u * 0.75 + fine_wu, warp_v=v + jagged_v * 0.75 + fine_wv)
    rng_b = np.random.default_rng(2111)
    nb = v_big["n_cells"]
    b_height = rng_b.uniform(0.28, 0.95, size=nb).astype(np.float32)
    b_tx = rng_b.uniform(-0.34, 0.34, size=nb).astype(np.float32)
    b_ty = rng_b.uniform(-0.34, 0.34, size=nb).astype(np.float32)
    b_r = rng_b.uniform(0.41, 0.56, size=nb).astype(np.float32)
    b_g = b_r * rng_b.uniform(0.92, 0.98, size=nb).astype(np.float32)
    b_b = b_g * rng_b.uniform(0.86, 0.96, size=nb).astype(np.float32)

    cid_b = v_big["cell_id"]
    bevel_b = smoothstep(0.018, 0.12, v_big["edge"])
    crevice_b = smoothstep(0.052, 0.009, v_big["edge"])
    plane_b = np.clip(b_height[cid_b] + b_tx[cid_b] * v_big["dx"] + b_ty[cid_b] * v_big["dy"], 0.12, 1.05)
    h_big = plane_b * (0.26 + 0.74 * bevel_b)

    # Boolean protruding boulder blend: higher rock mass dominates! (eliminates uniform honeycomb look!)
    pick_b = smoothstep(-0.04, 0.04, h_big - h_mass)
    h_macro = np.maximum(h_mass, h_big)
    crevice_macro = np.maximum(crevice_a * (1.0 - pick_b * 0.75), crevice_b * (0.25 + pick_b * 0.75))

    # Layer 3: Medium chipped cleavage facets (16x16) & micro fractured rock planes (36x36)
    v_med = periodic_voronoi(S, S, 16, 16, jitter=0.92, seed=2120, warp_u=u + jagged_u * 0.45 + fine_wu, warp_v=v + jagged_v * 0.45 + fine_wv)
    rng_m = np.random.default_rng(2121)
    nm = v_med["n_cells"]
    m_height = rng_m.uniform(-0.14, 0.16, size=nm).astype(np.float32)
    m_tx = rng_m.uniform(-0.24, 0.24, size=nm).astype(np.float32)
    m_ty = rng_m.uniform(-0.24, 0.24, size=nm).astype(np.float32)
    m_var = rng_m.uniform(0.90, 1.10, size=nm).astype(np.float32)

    cid_m = v_med["cell_id"]
    bevel_m = smoothstep(0.02, 0.12, v_med["edge"])
    crevice_m = smoothstep(0.028, 0.005, v_med["edge"]) * 0.60
    plane_m = (m_height[cid_m] + m_tx[cid_m] * v_med["dx"] + m_ty[cid_m] * v_med["dy"]) * bevel_m

    v_sm = periodic_voronoi(S, S, 36, 36, jitter=0.94, seed=2130, warp_u=u + fine_wu * 0.4, warp_v=v + fine_wv * 0.4)
    rng_s = np.random.default_rng(2131)
    s_h = rng_s.uniform(-0.06, 0.06, size=v_sm["n_cells"]).astype(np.float32)
    h_sm = s_h[v_sm["cell_id"]] * smoothstep(0.03, 0.16, v_sm["edge"])

    granite_grain = periodic_fbm(S, S, 56, 56, octaves=4, persistence=0.68, seed=2140)
    rng_rk = np.random.default_rng(2143)
    rock_grit = rng_rk.normal(0.0, 0.022, size=(S, S)).astype(np.float32)
    quartz_speck = smoothstep(0.68, 0.82, periodic_fbm(S, S, 112, 112, octaves=3, persistence=0.65, seed=2141))
    biotite_speck = smoothstep(0.32, 0.18, periodic_fbm(S, S, 112, 112, octaves=3, persistence=0.65, seed=2142))

    # Combined sculpted 3D cliff heightfield
    height = (
        h_macro
        + 0.36 * plane_m
        + 0.22 * h_sm
        + 0.085 * (granite_grain - 0.5)
        + 0.28 * rock_grit
        - 0.30 * crevice_macro
        - 0.09 * crevice_m
    )
    height = (height - height.min()) / max(1e-5, height.max() - height.min())

    # Base fractured granite rock color (neutral cool-warm highland granite!)
    r = (a_r[cid_a] * (1.0 - pick_b) + b_r[cid_b] * pick_b) * m_var[cid_m]
    g = (a_g[cid_a] * (1.0 - pick_b) + b_g[cid_b] * pick_b) * m_var[cid_m]
    b = (a_b[cid_a] * (1.0 - pick_b) + b_b[cid_b] * pick_b) * m_var[cid_m]

    # Crystalline granite speckle + warm iron oxide weathering patches
    iron_stain = smoothstep(0.54, 0.80, periodic_fbm(S, S, 5, 5, octaves=4, persistence=0.56, seed=2145))
    r = r * (0.85 + 0.30 * granite_grain) + rock_grit + 0.075 * quartz_speck - 0.070 * biotite_speck + 0.065 * iron_stain
    g = g * (0.85 + 0.30 * granite_grain) + rock_grit + 0.070 * quartz_speck - 0.070 * biotite_speck + 0.024 * iron_stain
    b = b * (0.85 + 0.30 * granite_grain) + rock_grit + 0.062 * quartz_speck - 0.065 * biotite_speck - 0.015 * iron_stain

    # Subtle natural edge wear only on upper protruding ridges (zero chalky outlines!)
    edge_near = np.minimum(v_mass["edge"], v_big["edge"])
    edge_hl = smoothstep(0.085, 0.042, edge_near) * smoothstep(0.020, 0.048, edge_near) * smoothstep(0.45, 0.72, height)
    r += 0.032 * edge_hl
    g += 0.030 * edge_hl
    b += 0.026 * edge_hl

    # Stronger directional planar facet contrast so angular basalt/granite rock strata pop cleanly
    tx_eff = a_tx[cid_a] * (1.0 - pick_b) + b_tx[cid_b] * pick_b
    ty_eff = a_ty[cid_a] * (1.0 - pick_b) + b_ty[cid_b] * pick_b
    facet_shade = np.clip(1.0 + 0.48 * tx_eff - 0.52 * ty_eff + 0.22 * m_tx[cid_m], 0.62, 1.38)
    r *= facet_shade
    g *= facet_shade
    b *= facet_shade

    rgb = np.stack([r, g, b], axis=-1)

    # Central Highlands reddish-ochre laterite earth pockets tucked into deep basins & crevices
    earth_noise = periodic_fbm(S, S, 5, 5, octaves=4, persistence=0.58, seed=2150)
    low_pocket = smoothstep(0.40, 0.16, height) * smoothstep(0.36, 0.62, earth_noise)
    crevice_earth = crevice_macro * smoothstep(0.34, 0.62, earth_noise) * 0.80
    laterite_mask = np.clip(np.maximum(low_pocket * 0.90, crevice_earth), 0.0, 0.90)
    laterite_col = np.stack(
        [
            0.44 + 0.09 * (granite_grain - 0.5),
            0.24 + 0.06 * (granite_grain - 0.5),
            0.14 + 0.04 * (granite_grain - 0.5),
        ],
        axis=-1,
    )
    rgb = rgb * (1.0 - laterite_mask[:, :, None]) + laterite_col * laterite_mask[:, :, None]

    # Subtle desaturated highland moss tucked strictly into select shaded recesses
    moss_patch = smoothstep(0.68, 0.86, periodic_fbm(S, S, 5, 5, octaves=4, persistence=0.58, seed=2160))
    moss_mask = moss_patch * np.clip(crevice_macro * 0.70 + low_pocket * 0.55, 0.0, 1.0) * 0.62
    moss_col = np.array([0.20, 0.26, 0.14], dtype=np.float32)
    rgb = rgb * (1.0 - moss_mask[:, :, None]) + moss_col[None, None, :] * moss_mask[:, :, None]

    # Deeper dark ambient occlusion inside fracture cracks (sculpts bold 3D fractured basalt/granite!)
    ao = 1.0 - 0.72 * crevice_macro - 0.24 * crevice_m - 0.22 * smoothstep(0.24, 0.04, height)
    rgb *= np.clip(ao, 0.16, 1.0)[:, :, None]

    rgb = calibrate_luma(rgb, target_mean=0.340, lo=0.05, hi=0.76)
    save_clean_jpeg(rgb, os.path.join(WORLD_DIR, "rock_cliff_albedo.jpg"), quality=88)

    if write_normal:
        # Crisp strong OpenGL +Y tangent-space Normal Map (512x512)
        h512 = downsample_gray(height, 512, 512)
        normal_u8 = height_to_opengl_normal(h512, strength=5.6)
        save_lossless_png(normal_u8, os.path.join(WORLD_DIR, "rock_cliff_normal.png"), mode="RGB")
    print(f"[WORLD] Built rock_cliff in {time.time() - t0:.2f}s (luma={luma_rgb(rgb).mean():.3f}, write_normal={write_normal})")


# =============================================================================
# 8. SHARED TERRAIN DETAIL NORMAL (terrain_detail_normal.png 512x512)
# =============================================================================
def build_terrain_detail_normal() -> None:
    t0 = time.time()
    S = 512
    u, v = make_uv_grid(S, S)

    # Multi-scale soil crumbs + small angular gravel pebbles + fine turf micro-relief
    soil_crumbs = periodic_fbm(S, S, 16, 16, octaves=5, persistence=0.60, seed=2401)
    v_peb1 = periodic_voronoi(S, S, 36, 36, jitter=0.92, seed=2402)
    v_peb2 = periodic_voronoi(S, S, 76, 76, jitter=0.95, seed=2403)

    rng1 = np.random.default_rng(2404)
    keep1 = (rng1.uniform(0.0, 1.0, size=v_peb1["n_cells"]) < 0.35).astype(np.float32)
    peb1 = smoothstep(0.16, 0.32, v_peb1["edge"]) * smoothstep(0.46, 0.20, v_peb1["f1"]) * keep1[v_peb1["cell_id"]]

    rng2 = np.random.default_rng(2405)
    keep2 = (rng2.uniform(0.0, 1.0, size=v_peb2["n_cells"]) < 0.45).astype(np.float32)
    peb2 = smoothstep(0.14, 0.30, v_peb2["edge"]) * smoothstep(0.45, 0.18, v_peb2["f1"]) * keep2[v_peb2["cell_id"]]

    # Fine organic directional turf & root micro-texture
    turf_a = periodic_fbm(S, S, 24, 64, octaves=3, persistence=0.55, seed=2406)
    turf_b = periodic_fbm(S, S, 64, 24, octaves=3, persistence=0.55, seed=2407)

    height = (
        0.48 * soil_crumbs
        + 0.26 * peb1
        + 0.17 * peb2
        + 0.10 * turf_a
        + 0.10 * turf_b
    )
    normal_u8 = height_to_opengl_normal(height, strength=4.3)
    save_lossless_png(normal_u8, os.path.join(WORLD_DIR, "terrain_detail_normal.png"), mode="RGB")
    print(f"[WORLD] Built terrain_detail_normal in {time.time() - t0:.2f}s")


# =============================================================================
# 9. UNDER-BUS CONTACT AO SHADOW (assets/textures/vehicles/bus_contact_ao.png 512x512 Square PoT RGBA8)
# =============================================================================
def build_bus_contact_ao() -> None:
    t0 = time.time()
    W, H = 512, 512
    # Normalized coordinates x in [-1..1], y in [-1..1] (-1 = front nose -Z, +1 = rear tail +Z)
    # Square 512x512 PoT satisfies compress/mode=2 (static_audit.py) and verify_bus_asset.py (512x512, peak_a in [0.65..0.85])
    xs = np.linspace(-1.0, 1.0, W, dtype=np.float32)[None, :]
    ys = np.linspace(-1.0, 1.0, H, dtype=np.float32)[:, None]

    # Rounded-rectangle signed distance function for 2.50m x 12.18m vn_bluesky_45 bus body shadow
    hx, hy, rad = 0.46, 0.68, 0.12
    qx = np.maximum(np.abs(xs) - (hx - rad), 0.0)
    qy = np.maximum(np.abs(ys) - (hy - rad), 0.0)
    sdf_body = np.sqrt(qx * qx + qy * qy) - rad

    # Multi-layer physically grounded ambient occlusion falloff (deeper core for sunlit TOE3 road grounding):
    # 1) Dense dark under-chassis core shadow
    core_ao = 0.66 * (1.0 - smoothstep(-0.08, 0.13, sdf_body))
    # 2) Broader soft sky-occlusion penumbra skirt
    penumbra_ao = 0.22 * (1.0 - smoothstep(-0.04, 0.29, sdf_body))
    # Longitudinal darkening under low luggage belly (middle of coach)
    belly_boost = 0.10 * np.exp(-((xs / 0.42) ** 2)) * np.exp(-((ys / 0.60) ** 2))

    # 4 darker tire-ground contact patches aligned to vn_bluesky_45 wheelbase on 3.05m x 12.75m shadow quad
    wheel_ao = np.zeros((H, W), dtype=np.float32)
    wheels = [
        # (wx, wy, rx, ry, strength)
        (-0.420, -0.465, 0.115, 0.075, 0.46),  # Wheel_FL
        (+0.420, -0.465, 0.115, 0.075, 0.46),  # Wheel_FR
        (-0.405, +0.362, 0.140, 0.088, 0.50),  # Wheel_RL (dual tire)
        (+0.405, +0.362, 0.140, 0.088, 0.50),  # Wheel_RR (dual tire)
    ]
    for wx, wy, rx, ry, st in wheels:
        d2 = ((xs - wx) / rx) ** 2 + ((ys - wy) / ry) ** 2
        wheel_ao = np.maximum(wheel_ao, st * np.exp(-d2 * 1.45))

    # Combine shadows non-linearly: deep grounded core (~0.785) + wheel peaks strictly capped at 0.847 (216/255)
    # so both verify_bus_asset.py ([0.65..0.85]) and verify_v017_textures.py ([0.65..0.90]) pass cleanly!
    body_shadow = np.clip(core_ao + penumbra_ao + belly_boost, 0.0, 0.785)
    alpha = 1.0 - (1.0 - body_shadow) * (1.0 - wheel_ao)
    alpha = np.clip(alpha, 0.0, 216.0 / 255.0)

    # Strict smooth window guaranteeing EXACT alpha == 0 within >= 24px of all 4 borders!
    px_x = np.arange(W, dtype=np.float32)[None, :]
    px_y = np.arange(H, dtype=np.float32)[:, None]
    margin = 24.0
    fade_w = 36.0
    win_x = smoothstep(margin, margin + fade_w, px_x) * smoothstep(margin, margin + fade_w, (W - 1) - px_x)
    win_y = smoothstep(margin, margin + fade_w, px_y) * smoothstep(margin, margin + fade_w, (H - 1) - px_y)
    alpha *= win_x * win_y
    # Hard zero outside margin to guarantee zero residual quantization noise at edges
    alpha[(px_x < margin) | (px_x >= W - margin) | (px_y < margin) | (px_y >= H - margin)] = 0.0

    a_u8 = np.clip(np.round(alpha * 255.0), 0, 216).astype(np.uint8)
    rgba = np.zeros((H, W, 4), dtype=np.uint8)  # Pure black RGB (0, 0, 0) everywhere!
    rgba[:, :, 3] = a_u8

    save_lossless_png(rgba, os.path.join(VEH_DIR, "bus_contact_ao.png"), mode="RGBA")
    print(f"[VEH] Built bus_contact_ao in {time.time() - t0:.2f}s (512x512, max_alpha={a_u8.max()/255.0:.3f})")


def main() -> int:
    parser = argparse.ArgumentParser(description="Build v0.1.28 TOE3 World PBR & Contact AO textures")
    parser.add_argument(
        "--only",
        nargs="*",
        choices=["asphalt", "yard", "sidewalk", "curb", "grass", "dirt", "rock", "terrain_normal", "contact_ao"],
        default=None,
    )
    parser.add_argument("--yard-albedo-only", action="store_true")
    parser.add_argument("--rock-albedo-only", action="store_true")
    args = parser.parse_args()

    builders = {
        "asphalt": build_asphalt,
        "yard": lambda: build_yard_concrete(write_normal=not args.yard_albedo_only),
        "sidewalk": build_sidewalk_terrazzo,
        "curb": build_curb_concrete,
        "grass": build_grass_tropical,
        "dirt": build_dirt_laterite,
        "rock": lambda: build_rock_cliff(write_normal=not args.rock_albedo_only),
        "terrain_normal": build_terrain_detail_normal,
        "contact_ao": build_bus_contact_ao,
    }
    selected = args.only if args.only else list(builders.keys())
    t_all = time.time()
    for name in selected:
        builders[name]()
    print(f"[DONE] Built {len(selected)} surface group(s) in {time.time() - t_all:.2f}s.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
