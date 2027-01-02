#!/usr/bin/env python3
"""Photographic 360x180 Volumetric Beer-Powder Cloud Skybox Renderer (v0.1.28 TOE3 Overhaul).

Renders three zero-noise, seamless 2048x1024 equirectangular tropical Vietnam skyboxes
using a physically-based 3D volumetric cloud raymarcher on a curved Earth shell
(R_earth = 6371 km, convective cumulus deck 1.45..4.35 km, high-altitude cirrus 8.8 km):
  - Multi-octave 3D periodic Perlin-Worley cauliflower billows + 3D Worley detail erosion
  - Energy-conserving multi-octave Beer-Powder sunlight scattering (3 scattering orders)
  - Dual-lobe Henyey-Greenstein Mie forward/back scattering (bright sunlit tops & golden rims)
  - Crisp TOE3 cerulean Day sky (~30% fair-weather cumulus), dramatic golden-hour Sunset,
    and authentic deep urban-tropical Night with fine 1px pinpoint stars
  - Physical aerial perspective & clean lower-hemisphere transition

Outputs (ICC-free baseline JPEG q88, subsampling=0):
  - assets/textures/sky/sky_vn_day.jpg
  - assets/textures/sky/sky_vn_sunset.jpg
  - assets/textures/sky/sky_vn_night.jpg

Usage:
  python tools/pipeline/render_v017_skyboxes.py
  python tools/pipeline/render_v017_skyboxes.py --only day
"""

import argparse
import math
import os
import time
import numpy as np
from PIL import Image

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
SKY_OUT_DIR = os.path.join(REPO_ROOT, "assets", "textures", "sky")


# =============================================================================
# PERIODIC 2D & 3D PERLIN-WORLEY VOLUME GENERATORS (EXACT TOROIDAL WRAP)
# =============================================================================
def quintic(t: np.ndarray) -> np.ndarray:
    return t * t * t * (t * (t * 6.0 - 15.0) + 10.0)


def smoothstep(e0: float, e1: float, x: np.ndarray) -> np.ndarray:
    diff = e1 - e0
    t = np.clip((x - e0) / diff, 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def periodic_noise_2d(h: int, w: int, py: int, px: int, seed: int) -> np.ndarray:
    rng = np.random.default_rng(seed)
    g = rng.uniform(0.0, 1.0, size=(py, px)).astype(np.float32)
    ys = (np.arange(h, dtype=np.float32) / float(h)) * py
    xs = (np.arange(w, dtype=np.float32) / float(w)) * px
    iy0 = np.floor(ys).astype(np.int32) % py
    ix0 = np.floor(xs).astype(np.int32) % px
    iy1 = (iy0 + 1) % py
    ix1 = (ix0 + 1) % px
    fy = quintic(ys - np.floor(ys))[:, None]
    fx = quintic(xs - np.floor(xs))[None, :]
    v00 = g[iy0[:, None], ix0[None, :]]
    v10 = g[iy0[:, None], ix1[None, :]]
    v01 = g[iy1[:, None], ix0[None, :]]
    v11 = g[iy1[:, None], ix1[None, :]]
    return (v00 * (1.0 - fx) + v10 * fx) * (1.0 - fy) + (v01 * (1.0 - fx) + v11 * fx) * fy


def periodic_fbm_2d(h: int, w: int, base_p: int, octaves: int, persistence: float, seed: int) -> np.ndarray:
    out = np.zeros((h, w), dtype=np.float32)
    amp = 1.0
    amp_sum = 0.0
    p = base_p
    for i in range(octaves):
        out += amp * periodic_noise_2d(h, w, p, p, seed + i * 71)
        amp_sum += amp
        amp *= persistence
        p *= 2
    return out / amp_sum


def periodic_noise_3d(nz: int, ny: int, nx: int, pz: int, py: int, px: int, seed: int) -> np.ndarray:
    rng = np.random.default_rng(seed)
    g = rng.uniform(0.0, 1.0, size=(pz, py, px)).astype(np.float32)
    zs = (np.arange(nz, dtype=np.float32) / float(nz)) * pz
    ys = (np.arange(ny, dtype=np.float32) / float(ny)) * py
    xs = (np.arange(nx, dtype=np.float32) / float(nx)) * px
    iz0 = np.floor(zs).astype(np.int32) % pz
    iy0 = np.floor(ys).astype(np.int32) % py
    ix0 = np.floor(xs).astype(np.int32) % px
    iz1 = (iz0 + 1) % pz
    iy1 = (iy0 + 1) % py
    ix1 = (ix0 + 1) % px
    fz = quintic(zs - np.floor(zs))[:, None, None]
    fy = quintic(ys - np.floor(ys))[None, :, None]
    fx = quintic(xs - np.floor(xs))[None, None, :]

    c000 = g[iz0[:, None, None], iy0[None, :, None], ix0[None, None, :]]
    c100 = g[iz0[:, None, None], iy0[None, :, None], ix1[None, None, :]]
    c010 = g[iz0[:, None, None], iy1[None, :, None], ix0[None, None, :]]
    c110 = g[iz0[:, None, None], iy1[None, :, None], ix1[None, None, :]]
    c001 = g[iz1[:, None, None], iy0[None, :, None], ix0[None, None, :]]
    c101 = g[iz1[:, None, None], iy0[None, :, None], ix1[None, None, :]]
    c011 = g[iz1[:, None, None], iy1[None, :, None], ix0[None, None, :]]
    c111 = g[iz1[:, None, None], iy1[None, :, None], ix1[None, None, :]]

    c00 = c000 * (1.0 - fx) + c100 * fx
    c10 = c010 * (1.0 - fx) + c110 * fx
    c01 = c001 * (1.0 - fx) + c101 * fx
    c11 = c011 * (1.0 - fx) + c111 * fx
    c0 = c00 * (1.0 - fy) + c10 * fy
    c1 = c01 * (1.0 - fy) + c11 * fy
    return c0 * (1.0 - fz) + c1 * fz


def periodic_worley_3d_inv(nz: int, ny: int, nx: int, pz: int, py: int, px: int, seed: int) -> np.ndarray:
    """Exact 3D periodic inverted Worley F1 (cauliflower cumulus puffs in [0..1])."""
    rng = np.random.default_rng(seed)
    oz = rng.uniform(0.05, 0.95, size=(pz, py, px)).astype(np.float32)
    oy = rng.uniform(0.05, 0.95, size=(pz, py, px)).astype(np.float32)
    ox = rng.uniform(0.05, 0.95, size=(pz, py, px)).astype(np.float32)

    gz = (np.arange(nz, dtype=np.float32) + 0.5) / float(nz) * pz
    gy = (np.arange(ny, dtype=np.float32) + 0.5) / float(ny) * py
    gx = (np.arange(nx, dtype=np.float32) + 0.5) / float(nx) * px

    bz = np.floor(gz).astype(np.int32)[:, None, None]
    by = np.floor(gy).astype(np.int32)[None, :, None]
    bx = np.floor(gx).astype(np.int32)[None, None, :]
    fz = (gz - np.floor(gz))[:, None, None]
    fy = (gy - np.floor(gy))[None, :, None]
    fx = (gx - np.floor(gx))[None, None, :]

    min_d2 = np.full((nz, ny, nx), 1e9, dtype=np.float32)
    for dz_i in (-1, 0, 1):
        cz = (bz + dz_i) % pz
        for dy_i in (-1, 0, 1):
            cy = (by + dy_i) % py
            for dx_i in (-1, 0, 1):
                cx = (bx + dx_i) % px
                pz_d = dz_i + oz[cz, cy, cx] - fz
                py_d = dy_i + oy[cz, cy, cx] - fy
                px_d = dx_i + ox[cz, cy, cx] - fx
                d2 = pz_d * pz_d + py_d * py_d + px_d * px_d
                min_d2 = np.minimum(min_d2, d2)

    d = np.sqrt(np.maximum(min_d2, 0.0))
    return np.clip(1.0 - d * 0.92, 0.0, 1.0)


def build_cloud_volumes(seed_base: int) -> tuple[np.ndarray, np.ndarray]:
    """Build reusable 3D Perlin-Worley cumulus base volume & high-freq Worley detail volume."""
    t0 = time.time()
    # Base shape volume: 48 (Z) x 96 (Y) x 96 (X)
    nz, ny, nx = 48, 96, 96
    p_fbm = (
        0.54 * periodic_noise_3d(nz, ny, nx, 4, 6, 6, seed_base + 1)
        + 0.30 * periodic_noise_3d(nz, ny, nx, 8, 12, 12, seed_base + 2)
        + 0.16 * periodic_noise_3d(nz, ny, nx, 16, 24, 24, seed_base + 3)
    )
    w_fbm = (
        0.58 * periodic_worley_3d_inv(nz, ny, nx, 4, 6, 6, seed_base + 11)
        + 0.28 * periodic_worley_3d_inv(nz, ny, nx, 8, 12, 12, seed_base + 12)
        + 0.14 * periodic_worley_3d_inv(nz, ny, nx, 12, 18, 18, seed_base + 13)
    )
    # Schneider Perlin-Worley cauliflower blend
    base_vol = np.clip((p_fbm - (1.0 - w_fbm) * 0.48) / (1.0 - (1.0 - w_fbm) * 0.48 + 1e-5), 0.0, 1.0)
    base_vol = np.clip(0.55 * base_vol + 0.45 * w_fbm, 0.0, 1.0).astype(np.float32)

    # High-frequency Worley cauliflower edge erosion volume: 56 x 56 x 56
    nd = 56
    detail_vol = (
        0.56 * periodic_worley_3d_inv(nd, nd, nd, 4, 4, 4, seed_base + 21)
        + 0.29 * periodic_worley_3d_inv(nd, nd, nd, 8, 8, 8, seed_base + 22)
        + 0.15 * periodic_worley_3d_inv(nd, nd, nd, 14, 14, 14, seed_base + 23)
    ).astype(np.float32)

    print(f"[SKY-VOL] Generated 3D Perlin-Worley cloud volumes in {time.time() - t0:.2f}s")
    return base_vol, detail_vol


def build_weather_maps(seed: int, cov_shift: float) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Build seamless 2D macro weather coverage, cumulus tower height, and stretched cirrus maps."""
    S = 256
    u = (np.arange(S, dtype=np.float32) + 0.5)[None, :] / float(S)
    v = (np.arange(S, dtype=np.float32) + 0.5)[:, None] / float(S)

    wu = periodic_fbm_2d(S, S, 3, 3, 0.52, seed + 1) - 0.5
    wv = periodic_fbm_2d(S, S, 3, 3, 0.52, seed + 2) - 0.5

    raw_macro = periodic_fbm_2d(S, S, 3, 4, 0.54, seed + 3)
    raw_med = periodic_fbm_2d(S, S, 6, 4, 0.56, seed + 4)

    # Domain-warp weather fields periodically
    cov_a = sample_2d(raw_macro, u + wu * 0.15, v + wv * 0.15)
    cov_b = sample_2d(raw_med, u - wu * 0.09, v + wv * 0.09)
    cov_raw = 0.60 * cov_a + 0.40 * cov_b
    # Crisp open tropical sky windows (~46-52% open blue sky, rich mid-sky cumulus fields!)
    coverage = smoothstep(0.35 + cov_shift, 0.65 + cov_shift, cov_raw)

    # Cloud type: mixes fair-weather flat cumulus humilis with towering cumulus mediocris
    ctype = smoothstep(0.24, 0.72, periodic_fbm_2d(S, S, 4, 3, 0.50, seed + 5))

    # High-altitude stretched feathery cirrus filaments
    c_wu = periodic_fbm_2d(S, S, 3, 3, 0.55, seed + 6) - 0.5
    c_wv = periodic_fbm_2d(S, S, 3, 3, 0.55, seed + 7) - 0.5
    c_fine = periodic_fbm_2d(S, S, 4, 5, 0.62, seed + 8)
    c_streak = sample_2d(c_fine, u * 1.0 + c_wu * 0.22, v * 3.0 + c_wv * 0.22)
    cirrus = smoothstep(0.56, 0.80, c_streak) * smoothstep(0.35, 0.65, periodic_fbm_2d(S, S, 2, 3, 0.5, seed + 9))

    return coverage.astype(np.float32), ctype.astype(np.float32), cirrus.astype(np.float32)


def sample_2d(tex: np.ndarray, u: np.ndarray, v: np.ndarray) -> np.ndarray:
    h, w = tex.shape
    fx = (u % 1.0) * w
    fy = (v % 1.0) * h
    x0 = np.floor(fx).astype(np.int32) % w
    y0 = np.floor(fy).astype(np.int32) % h
    x1 = (x0 + 1) % w
    y1 = (y0 + 1) % h
    tx = fx - np.floor(fx)
    ty = fy - np.floor(fy)
    return (
        (tex[y0, x0] * (1.0 - tx) + tex[y0, x1] * tx) * (1.0 - ty)
        + (tex[y1, x0] * (1.0 - tx) + tex[y1, x1] * tx) * ty
    )


def sample_3d(vol: np.ndarray, u: np.ndarray, v: np.ndarray, w_coord: np.ndarray) -> np.ndarray:
    nz, ny, nx = vol.shape
    fx = (u % 1.0) * nx
    fy = (v % 1.0) * ny
    fz = (w_coord % 1.0) * nz
    x0 = np.floor(fx).astype(np.int32) % nx
    y0 = np.floor(fy).astype(np.int32) % ny
    z0 = np.floor(fz).astype(np.int32) % nz
    x1 = (x0 + 1) % nx
    y1 = (y0 + 1) % ny
    z1 = (z0 + 1) % nz
    tx = fx - np.floor(fx)
    ty = fy - np.floor(fy)
    tz = fz - np.floor(fz)

    c00 = vol[z0, y0, x0] * (1.0 - tx) + vol[z0, y0, x1] * tx
    c10 = vol[z0, y1, x0] * (1.0 - tx) + vol[z0, y1, x1] * tx
    c01 = vol[z1, y0, x0] * (1.0 - tx) + vol[z1, y0, x1] * tx
    c11 = vol[z1, y1, x0] * (1.0 - tx) + vol[z1, y1, x1] * tx
    c0 = c00 * (1.0 - ty) + c10 * ty
    c1 = c01 * (1.0 - ty) + c11 * ty
    return c0 * (1.0 - tz) + c1 * tz


# =============================================================================
# PHYSICAL VOLUMETRIC CUMULUS DENSITY & BEER-POWDER SCATTERING
# =============================================================================
R_EARTH = 6371.0
R_BOT = R_EARTH + 1.45   # 1.45 km convective LCL base
R_TOP = R_EARTH + 4.35   # 4.35 km towering tropical cumulus top
R_CIRRUS = R_EARTH + 8.80
CLOUD_THICK = R_TOP - R_BOT


def ray_sphere_pos_hit(dy: np.ndarray, r_obs: float, r_sphere: float) -> np.ndarray:
    """Positive distance t from observer at (0, r_obs, 0) along unit ray with up-component dy to sphere r_sphere."""
    # |O + t*D|^2 = r_obs^2 + 2*r_obs*dy*t + t^2 = r_sphere^2
    b = r_obs * dy
    c = r_obs * r_obs - r_sphere * r_sphere
    disc = np.maximum(b * b - c, 0.0)
    return np.maximum(-b + np.sqrt(disc), 0.0)


def hg_phase(cos_theta: np.ndarray, g: float) -> np.ndarray:
    g2 = g * g
    return (1.0 - g2) / (4.0 * math.pi * np.power(np.maximum(1.0 + g2 - 2.0 * g * cos_theta, 0.04), 1.5))


def dual_lobe_hg(cos_theta: np.ndarray, g_fwd: float, g_back: float, w_fwd: float = 0.75) -> np.ndarray:
    return w_fwd * hg_phase(cos_theta, g_fwd) + (1.0 - w_fwd) * hg_phase(cos_theta, g_back)


def eval_cloud_density(
    px: np.ndarray,
    py: np.ndarray,
    pz: np.ndarray,
    base_vol: np.ndarray,
    detail_vol: np.ndarray,
    cov_map: np.ndarray,
    ctype_map: np.ndarray,
    weather_tile_km: float,
    base_tile_km: float,
    detail_tile_km: float,
    density_mult: float,
    use_detail: bool = True,
) -> tuple[np.ndarray, np.ndarray]:
    """Evaluate physically-shaped Perlin-Worley cumulus density at 3D planetary coordinates (px, py, pz)."""
    r = np.sqrt(px * px + py * py + pz * pz)
    h = np.clip((r - R_BOT) / CLOUD_THICK, 0.0, 1.0)

    # Weather coverage & cloud tower height
    wu = px / weather_tile_km
    wv = pz / weather_tile_km
    cov = sample_2d(cov_map, wu, wv)
    ctype = sample_2d(ctype_map, wu, wv)

    # Convective LCL flat base + domed towering cumulus top (small clouds stay low, big clouds tower!)
    h_max = 0.24 + 0.74 * np.clip(cov * 0.7 + ctype * 0.5, 0.0, 1.0)
    h_bot = smoothstep(0.0, 0.13, h)
    h_top = np.clip((h_max - h) / np.maximum(0.18, h_max * 0.58), 0.0, 1.0)
    h_top = h_top * h_top * (3.0 - 2.0 * h_top)
    h_grad = h_bot * h_top

    # Sample 3D Perlin-Worley cauliflower billow volume with gentle wind shear tilt
    bu = (px + h * 0.55) / base_tile_km
    bv = (pz - h * 0.35) / base_tile_km
    bw = h * 0.95
    base_n = sample_3d(base_vol, bu, bv, bw)

    # Remap base cauliflower shape by coverage * height envelope (crisp puffy cumulus islands!)
    base_d = np.clip(base_n * h_grad * (0.46 + 1.12 * cov) - (1.0 - cov) * 0.28, 0.0, 1.0)

    if use_detail:
        # High-frequency Worley cauliflower edge erosion (creates crisp fluffy florets & wisps!)
        du = (px + h * 0.90) / detail_tile_km
        dv = (pz - h * 0.65) / detail_tile_km
        dw = h * 2.4
        det_n = sample_3d(detail_vol, du, dv, dw)
        # Stronger wispy erosion near base & outer cloud edges, puffier domes near tops
        erode_w = 0.38 * (1.0 - 0.36 * h)
        d = np.clip((base_d - (1.0 - det_n) * erode_w) / (1.0 - erode_w * 0.68), 0.0, 1.0)
    else:
        d = np.clip(base_d * 0.88, 0.0, 1.0)

    # Solid convective core with fluffy tapered edges
    d = np.power(d, 0.92) * density_mult
    return d, h


# =============================================================================
# ANALYTIC PHYSICAL TROPICAL SKY BACKGROUND & AERIAL PERSPECTIVE
# =============================================================================
def eval_atmosphere_bg(
    dx: np.ndarray,
    dy: np.ndarray,
    dz: np.ndarray,
    sun_dir: np.ndarray,
    preset: str,
) -> tuple[np.ndarray, np.ndarray]:
    """Return linear-space tropical sky RGB (H, W, 3) and horizon mist RGB (H, W, 3)."""
    sin_el = np.clip(dy, 0.0, 1.0)
    cos_sun = np.clip(dx * sun_dir[0] + dy * sun_dir[1] + dz * sun_dir[2], -1.0, 1.0)

    # Azimuth alignment with sun for warm horizon asymmetry on Sunset
    sun_horiz_len = max(1e-5, math.hypot(float(sun_dir[0]), float(sun_dir[2])))
    shx = float(sun_dir[0]) / sun_horiz_len
    shz = float(sun_dir[2]) / sun_horiz_len
    ray_h_len = np.maximum(1e-5, np.sqrt(dx * dx + dz * dz))
    cos_az = (dx * shx + dz * shz) / ray_h_len
    sun_side = np.clip(0.5 + 0.5 * cos_az, 0.0, 1.0)

    if preset == "day":
        # Crystal-clear TOE3 sunlit tropical sky: deep cerulean zenith -> radiant azure mid -> clean pale sky-blue horizon
        zenith = np.array([0.016, 0.145, 0.640], dtype=np.float32)
        midsky = np.array([0.095, 0.375, 0.880], dtype=np.float32)
        horiz = np.array([0.380, 0.640, 0.900], dtype=np.float32)

        t_mid = np.power(sin_el, 0.42)
        t_zen = np.power(sin_el, 1.05)
        sky = horiz[None, None, :] * (1.0 - t_mid[:, :, None]) + midsky[None, None, :] * t_mid[:, :, None]
        sky = sky * (1.0 - t_zen[:, :, None]) + zenith[None, None, :] * t_zen[:, :, None]

        # Restrained clean atmospheric Mie solar scatter halo (keeps open sky vivid azure)
        mie_wide = np.power(np.clip(cos_sun, 0.0, 1.0), 6.0) * 0.14
        mie_tight = np.power(np.clip(cos_sun, 0.0, 1.0), 32.0) * 0.22
        sky += (mie_wide + mie_tight)[:, :, None] * np.array([0.98, 0.92, 0.80], dtype=np.float32)[None, None, :]
        haze_col = np.broadcast_to(horiz[None, None, :], sky.shape).copy()

    elif preset == "sunset":
        # Dramatic TOE3 golden-hour sunset: deep royal-indigo zenith -> rich rose-coral/amber mid -> fiery golden-orange horizon
        zenith = np.array([0.016, 0.044, 0.215], dtype=np.float32)
        mid_warm = np.array([0.680, 0.265, 0.185], dtype=np.float32)
        mid_cool = np.array([0.105, 0.135, 0.335], dtype=np.float32)
        horiz_warm = np.array([1.320, 0.500, 0.120], dtype=np.float32)
        horiz_cool = np.array([0.260, 0.190, 0.285], dtype=np.float32)

        sw = np.power(sun_side, 1.40)[:, :, None]
        horiz_dir = horiz_cool[None, None, :] * (1.0 - sw) + horiz_warm[None, None, :] * sw
        mid_dir = mid_cool[None, None, :] * (1.0 - sw) + mid_warm[None, None, :] * sw

        t_mid = np.power(sin_el, 0.35)
        t_zen = np.power(sin_el, 0.88)
        sky = horiz_dir * (1.0 - t_mid[:, :, None]) + mid_dir * t_mid[:, :, None]
        sky = sky * (1.0 - t_zen[:, :, None]) + zenith[None, None, :] * t_zen[:, :, None]

        # Vibrant warm golden-amber solar twilight glow near horizon
        mie_wide = np.power(np.clip(cos_sun, 0.0, 1.0), 4.0) * 0.50 * np.exp(-sin_el * 2.1)
        mie_core = np.power(np.clip(cos_sun, 0.0, 1.0), 18.0) * 0.72 * np.exp(-sin_el * 1.4)
        sky += (mie_wide + mie_core)[:, :, None] * np.array([1.15, 0.54, 0.16], dtype=np.float32)[None, None, :]
        haze_col = horiz_dir * 0.86 + np.array([0.06, 0.035, 0.025], dtype=np.float32)[None, None, :]

    else:  # night
        # Authentic deep urban-tropical night sky (headlights & city windows pop!)
        zenith = np.array([0.0022, 0.0060, 0.0220], dtype=np.float32)
        midsky = np.array([0.0068, 0.0155, 0.0410], dtype=np.float32)
        horiz = np.array([0.0205, 0.0355, 0.0720], dtype=np.float32)

        t_mid = np.power(sin_el, 0.44)
        t_zen = np.power(sin_el, 1.05)
        sky = horiz[None, None, :] * (1.0 - t_mid[:, :, None]) + midsky[None, None, :] * t_mid[:, :, None]
        sky = sky * (1.0 - t_zen[:, :, None]) + zenith[None, None, :] * t_zen[:, :, None]

        # Subtle restrained cool moonlight halo
        moon_glow = np.power(np.clip(cos_sun, 0.0, 1.0), 10.0) * 0.016 + np.power(np.clip(cos_sun, 0.0, 1.0), 40.0) * 0.024
        sky += moon_glow[:, :, None] * np.array([0.42, 0.60, 0.95], dtype=np.float32)[None, None, :]
        haze_col = np.broadcast_to(horiz[None, None, :], sky.shape).copy()

    return sky.astype(np.float32), haze_col.astype(np.float32)


# =============================================================================
# TONE MAPPING & NIGHT STARFIELD
# =============================================================================
def aces_filmic(lin_rgb: np.ndarray) -> np.ndarray:
    x = np.maximum(lin_rgb, 0.0)
    a, b, c, d, e = 2.51, 0.03, 2.43, 0.59, 0.14
    return np.clip((x * (a * x + b)) / (x * (c * x + d) + e), 0.0, 1.0)


def lin_to_srgb(x: np.ndarray) -> np.ndarray:
    x = np.clip(x, 0.0, 1.0)
    return np.where(x <= 0.0031308, 12.92 * x, 1.055 * np.power(x, 1.0 / 2.4) - 0.055)


def add_night_starfield(lin_sky: np.ndarray, cloud_trans: np.ndarray) -> np.ndarray:
    """Add crisp blackbody multi-magnitude starfield + subtle Milky Way strictly through clear sky openings."""
    h, w, _ = lin_sky.shape
    out = lin_sky.copy()

    y_idx = np.arange(h, dtype=np.float32)
    x_idx = np.arange(w, dtype=np.float32)
    lat = (0.5 - (y_idx + 0.5) / h) * math.pi
    lon = ((x_idx + 0.5) / w) * 2.0 * math.pi

    sin_lat = np.sin(lat)[:, None]
    cos_lat = np.cos(lat)[:, None]
    atm_vis = np.clip((sin_lat - 0.05) / 0.20, 0.0, 1.0) ** 1.25
    clear_sky = np.clip(cloud_trans, 0.0, 1.0) ** 1.4
    star_mask = atm_vis * clear_sky

    # Subtle Milky Way galactic band (seamless 3D spherical coordinates)
    dx = cos_lat * np.cos(lon)[None, :]
    dy = np.broadcast_to(sin_lat, (h, w))
    dz = cos_lat * np.sin(lon)[None, :]
    gn = np.array([0.48, 0.72, -0.50], dtype=np.float32)
    gn /= np.linalg.norm(gn)
    g_dist = np.abs(dx * gn[0] + dy * gn[1] + dz * gn[2])
    mw_band = np.exp(-((g_dist / 0.16) ** 2))
    mw_mod = 0.55 + 0.25 * np.sin(dx * 5.2 + dz * 4.1 - dy * 3.0) + 0.20 * np.cos(dz * 9.3 - dx * 6.7 + dy * 5.5)
    mw_glow = (mw_band * np.clip(mw_mod, 0.0, 1.0) * star_mask)[:, :, None]
    out += mw_glow * np.array([0.0030, 0.0045, 0.0080], dtype=np.float32)[None, None, :]

    # 2,400 uniform-on-upper-hemisphere natural fine 1px pinpoint stars ONLY (zero cartoon blobs!)
    rng = np.random.default_rng(2026028)
    n_stars = 2400
    u_y = rng.uniform(0.08, 0.996, size=n_stars)
    u_lon = rng.uniform(0.0, 2.0 * math.pi, size=n_stars)
    s_lat = np.arcsin(u_y)
    py = (0.5 - s_lat / math.pi) * h - 0.5
    px = (u_lon / (2.0 * math.pi)) * w - 0.5

    mag_u = rng.uniform(0.0, 1.0, size=n_stars)
    # Realistic subtle pinpoint intensity (~0.35x scaled vs legacy so stars never look oversized/cartoonish)
    brightness = 0.010 + 0.24 * (mag_u ** 6.4)

    temp_u = rng.uniform(0.0, 1.0, size=n_stars)
    star_cols = np.empty((n_stars, 3), dtype=np.float32)
    for i in range(n_stars):
        t = temp_u[i]
        if t < 0.36:
            star_cols[i] = (0.76, 0.88, 1.00)
        elif t < 0.74:
            star_cols[i] = (0.97, 0.98, 1.00)
        elif t < 0.90:
            star_cols[i] = (1.00, 0.92, 0.80)
        else:
            star_cols[i] = (1.00, 0.80, 0.62)

    for i in range(n_stars):
        ix = int(round(px[i])) % w
        iy = int(round(py[i]))
        if iy < 2 or iy >= h - 2:
            continue
        vis = float(star_mask[iy, ix])
        if vis < 0.06:
            continue
        b = float(brightness[i]) * vis
        out[iy, ix] += star_cols[i] * b

    return out


# =============================================================================
# FULL 360x180 VOLUMETRIC SKYBOX RENDERER
# =============================================================================
def render_preset(
    preset: str,
    width: int,
    height: int,
    base_vol: np.ndarray,
    detail_vol: np.ndarray,
) -> dict:
    t0 = time.time()

    cfg = {
        "day": {
            "sun_elev_deg": 48.0,
            "sun_azim_deg": 125.0,
            "sun_color": np.array([5.15, 4.96, 4.58], dtype=np.float32),
            "amb_top": np.array([0.56, 0.76, 1.08], dtype=np.float32),
            "amb_bot": np.array([0.21, 0.34, 0.56], dtype=np.float32),
            "cirrus_col": np.array([1.22, 1.24, 1.26], dtype=np.float32),
            "cirrus_alpha": 0.16,
            "density_mult": 3.15,
            "cov_shift": 0.068,
            "weather_tile_km": 17.0,
            "base_tile_km": 4.6,
            "detail_tile_km": 1.30,
            "vis_km": 95.0,
            "cloud_far_km": 58.0,
            "cloud_fade_km": 26.0,
            "elev_clear_lo": 0.025,
            "elev_clear_hi": 0.135,
            "haze_band_strength": 0.24,
            "haze_band_decay": 0.036,
            "g_fwd": 0.68,
            "g_back": -0.22,
            "seed": 3100,
            "exposure": 0.94,
            "sat_boost": 1.15,
            "nadir_srgb": np.array([0.28, 0.31, 0.34], dtype=np.float32),
        },
        "sunset": {
            "sun_elev_deg": 10.5,
            "sun_azim_deg": 162.0,
            "sun_color": np.array([6.25, 2.38, 0.64], dtype=np.float32),
            "amb_top": np.array([0.22, 0.20, 0.48], dtype=np.float32),
            "amb_bot": np.array([0.14, 0.09, 0.22], dtype=np.float32),
            "cirrus_col": np.array([1.72, 0.86, 0.40], dtype=np.float32),
            "cirrus_alpha": 0.30,
            "density_mult": 2.75,
            "cov_shift": 0.038,
            "weather_tile_km": 17.5,
            "base_tile_km": 4.9,
            "detail_tile_km": 1.35,
            "vis_km": 72.0,
            "cloud_far_km": 64.0,
            "cloud_fade_km": 30.0,
            "elev_clear_lo": 0.016,
            "elev_clear_hi": 0.095,
            "haze_band_strength": 0.32,
            "haze_band_decay": 0.040,
            "g_fwd": 0.78,
            "g_back": -0.20,
            "seed": 4200,
            "exposure": 0.92,
            "sat_boost": 1.16,
            "nadir_srgb": np.array([0.18, 0.14, 0.16], dtype=np.float32),
        },
        "night": {
            "sun_elev_deg": 42.0,
            "sun_azim_deg": 235.0,
            "sun_color": np.array([0.24, 0.35, 0.56], dtype=np.float32),
            "amb_top": np.array([0.024, 0.044, 0.090], dtype=np.float32),
            "amb_bot": np.array([0.009, 0.018, 0.040], dtype=np.float32),
            "cirrus_col": np.array([0.060, 0.095, 0.160], dtype=np.float32),
            "cirrus_alpha": 0.12,
            "density_mult": 1.75,
            "cov_shift": 0.095,
            "weather_tile_km": 18.5,
            "base_tile_km": 5.2,
            "detail_tile_km": 1.45,
            "vis_km": 75.0,
            "cloud_far_km": 54.0,
            "cloud_fade_km": 24.0,
            "elev_clear_lo": 0.032,
            "elev_clear_hi": 0.145,
            "haze_band_strength": 0.26,
            "haze_band_decay": 0.038,
            "g_fwd": 0.62,
            "g_back": -0.18,
            "seed": 5300,
            "exposure": 1.08,
            "sat_boost": 1.04,
            "nadir_srgb": np.array([0.038, 0.052, 0.084], dtype=np.float32),
        },
    }[preset]

    cov_map, ctype_map, cirrus_map = build_weather_maps(cfg["seed"], cfg["cov_shift"])

    elev = math.radians(cfg["sun_elev_deg"])
    azim = math.radians(cfg["sun_azim_deg"])
    sun_dir = np.array(
        [math.cos(elev) * math.cos(azim), math.sin(elev), math.cos(elev) * math.sin(azim)],
        dtype=np.float32,
    )

    # Full equirectangular ray grid
    y_idx = np.arange(height, dtype=np.float32)
    x_idx = np.arange(width, dtype=np.float32)
    lat = (0.5 - (y_idx + 0.5) / float(height)) * math.pi  # +pi/2 (top) .. -pi/2 (bottom)
    lon = ((x_idx + 0.5) / float(width)) * 2.0 * math.pi

    cos_lat = np.cos(lat)[:, None]
    sin_lat = np.sin(lat)[:, None]
    dx_full = (cos_lat * np.cos(lon)[None, :]).astype(np.float32)
    dy_full = np.broadcast_to(sin_lat, (height, width)).astype(np.float32)
    dz_full = (cos_lat * np.sin(lon)[None, :]).astype(np.float32)

    # Base atmosphere & horizon mist
    lin_img, haze_full = eval_atmosphere_bg(dx_full, dy_full, dz_full, sun_dir, preset)
    cloud_trans_full = np.ones((height, width), dtype=np.float32)

    # Raymarch upper hemisphere strips (y in 0 .. height//2)
    r_obs = R_EARTH + 0.05
    y_horizon = height // 2
    n_steps = 44
    sun_steps = (0.14, 0.34, 0.68, 1.25, 2.20, 3.60)
    sun_ds = (0.18, 0.26, 0.44, 0.72, 1.15, 1.65)
    strip_h = 16

    for y0 in range(0, y_horizon, strip_h):
        y1 = min(y_horizon, y0 + strip_h)
        dx = dx_full[y0:y1, :]
        dy = dy_full[y0:y1, :]
        dz = dz_full[y0:y1, :]
        bg_strip = lin_img[y0:y1, :, :]
        haze_strip = haze_full[y0:y1, :, :]

        # Exact ray-sphere entry/exit for planetary cumulus shell
        t_start = ray_sphere_pos_hit(dy, r_obs, R_BOT)
        t_end = np.minimum(ray_sphere_pos_hit(dy, r_obs, R_TOP), cfg["cloud_far_km"])
        valid_ray = (dy > 0.005) & (t_end > t_start + 0.05)
        elev_clear = smoothstep(cfg["elev_clear_lo"], cfg["elev_clear_hi"], dy)

        # High-altitude feathery cirrus hit behind cumulus deck
        t_cir = np.minimum(ray_sphere_pos_hit(dy, r_obs, R_CIRRUS), 110.0)
        cx_p = dx * t_cir
        cz_p = dz * t_cir
        cir_val = sample_2d(cirrus_map, cx_p / 46.0, cz_p / 46.0)
        cir_fade = smoothstep(0.03, 0.22, dy) * np.exp(-t_cir / 95.0)
        cir_a = np.clip(cir_val * cfg["cirrus_alpha"] * cir_fade, 0.0, 0.65)
        bg_with_cirrus = bg_strip * (1.0 - cir_a[:, :, None]) + cfg["cirrus_col"][None, None, :] * cir_a[:, :, None]

        # Precompute multi-octave phase functions for this strip
        cos_th = dx * sun_dir[0] + dy * sun_dir[1] + dz * sun_dir[2]
        ph0 = dual_lobe_hg(cos_th, cfg["g_fwd"], cfg["g_back"], 0.74)
        ph1 = dual_lobe_hg(cos_th, cfg["g_fwd"] * 0.46, cfg["g_back"] * 0.46, 0.70)
        ph2 = dual_lobe_hg(cos_th, cfg["g_fwd"] * 0.16, cfg["g_back"] * 0.16, 0.65)

        # Accumulators
        accum_rgb = np.zeros_like(bg_strip)
        trans = np.ones((y1 - y0, width), dtype=np.float32)

        # Blue-noise-like deterministic step jitter (eliminates marching slice artifacts cleanly!)
        j_hash = np.sin(dx * 129.1 + dz * 311.7 + dy * 74.3) * 43758.5453
        jitter = (j_hash - np.floor(j_hash)).astype(np.float32)

        dt_step = np.where(valid_ray, (t_end - t_start) / float(n_steps), 0.0)

        for si in range(n_steps):
            t_cur = t_start + (si + jitter) * dt_step
            px = dx * t_cur
            py = r_obs + dy * t_cur
            pz = dz * t_cur

            dens, h_frac = eval_cloud_density(
                px, py, pz,
                base_vol, detail_vol, cov_map, ctype_map,
                cfg["weather_tile_km"], cfg["base_tile_km"], cfg["detail_tile_km"],
                cfg["density_mult"],
                use_detail=True,
            )
            # Horizon distance fade (keeps 6..25 deg cockpit sky crisp with separated clouds)
            dist_fade = smoothstep(cfg["cloud_far_km"], cfg["cloud_fade_km"], t_cur) * (0.25 + 0.75 * elev_clear)
            dens = np.where(valid_ray & (trans > 0.015), dens * dist_fade, 0.0)

            active = dens > 0.0025
            if not np.any(active):
                continue

            # Sparse sun-shadow light march ONLY on active cloud voxels!
            apx = px[active]
            apy = py[active]
            apz = pz[active]
            adens = dens[active]
            ah = h_frac[active]
            at = t_cur[active]
            ads = dt_step[active]

            tau_sun = np.zeros_like(adens)
            for s_dist, s_w in zip(sun_steps, sun_ds):
                spx = apx + sun_dir[0] * s_dist
                spy = apy + sun_dir[1] * s_dist
                spz = apz + sun_dir[2] * s_dist
                sd, _ = eval_cloud_density(
                    spx, spy, spz,
                    base_vol, detail_vol, cov_map, ctype_map,
                    cfg["weather_tile_km"], cfg["base_tile_km"], cfg["detail_tile_km"],
                    cfg["density_mult"],
                    use_detail=False,
                )
                tau_sun += sd * s_w

            # 3-octave energy-conserving multiple scattering (Oz / MSFS formulation)
            sc = (
                1.00 * np.exp(-tau_sun * 1.10) * ph0[active]
                + 0.42 * np.exp(-tau_sun * 0.38) * ph1[active]
                + 0.18 * np.exp(-tau_sun * 0.13) * ph2[active]
            )
            # Beer-Powder crisp snowy cauliflower edges
            powder = 0.68 + 0.32 * (1.0 - np.exp(-tau_sun * 2.2))
            direct_l = (sc * powder)[:, None] * cfg["sun_color"][None, :]

            # Sculpted sky + ground-bounce ambient scattering (rich silver-blue bellies, zero black!)
            h_blend = np.power(np.clip(ah, 0.0, 1.0), 0.85)[:, None]
            sky_amb = cfg["amb_bot"][None, :] * (1.0 - h_blend) + cfg["amb_top"][None, :] * h_blend
            amb_occ = (0.36 + 0.64 * np.exp(-adens * 0.62) * (0.45 + 0.55 * ah))[:, None]
            local_rad = direct_l + sky_amb * amb_occ

            # Physical aerial perspective along camera-to-cloud distance
            air_t = np.exp(-at / cfg["vis_km"])[:, None]
            local_rad = local_rad * air_t + haze_strip[active] * (1.0 - air_t)

            # Analytical energy-conserving step transmittance
            step_tau = adens * ads
            step_tr = np.exp(-step_tau)
            step_alpha = (1.0 - step_tr)[:, None]

            cur_tr = trans[active][:, None]
            accum_rgb[active] += cur_tr * step_alpha * local_rad
            trans[active] *= step_tr

        lin_img[y0:y1, :, :] = accum_rgb + bg_with_cirrus * trans[:, :, None]
        cloud_trans_full[y0:y1, :] = trans

    # Composite realistic starfield + subtle Milky Way on Night strictly through clear sky openings
    if preset == "night":
        lin_img = add_night_starfield(lin_img, cloud_trans_full)

    # Filmic ACES tonemapping -> sRGB
    srgb = lin_to_srgb(aces_filmic(lin_img * cfg["exposure"]))

    # Gentle saturation refinement while strictly avoiding upper-hemisphere clipping (> 0.98)
    lum = 0.2126 * srgb[:, :, 0] + 0.7152 * srgb[:, :, 1] + 0.0722 * srgb[:, :, 2]
    srgb = np.clip(lum[:, :, None] + (srgb - lum[:, :, None]) * cfg["sat_boost"], 0.0, 0.974)

    # Calibrate horizon mist & seamless lower-hemisphere transition matching Environment.fog_light_color
    haze_srgb_row = lin_to_srgb(aces_filmic(haze_full[y_horizon - 1, :, :] * cfg["exposure"]))  # (W, 3)
    # Soft atmospheric horizon mist right around elevation 0..4 deg (preserves crisp blue above horizon)
    sin_lat_1d = np.sin(lat)
    haze_band = np.exp(-np.maximum(sin_lat_1d, 0.0) / cfg["haze_band_decay"]) * cfg["haze_band_strength"]
    srgb = srgb * (1.0 - haze_band[:, None, None]) + haze_srgb_row[None, :, :] * haze_band[:, None, None]

    # Smooth lower hemisphere gradient matching exact horizon row across lat=0
    below = np.clip((-sin_lat_1d) / 0.85, 0.0, 1.0) ** 0.72
    lower_grad = (
        haze_srgb_row[None, :, :] * (1.0 - below[:, None, None])
        + cfg["nadir_srgb"][None, None, :] * below[:, None, None]
    )
    lower_mask = smoothstep(0.014, -0.026, sin_lat_1d)
    srgb = srgb * (1.0 - lower_mask[:, None, None]) + lower_grad * lower_mask[:, None, None]

    # Save ICC-free baseline JPEG q88, subsampling=0
    out_jpg = os.path.join(SKY_OUT_DIR, f"sky_vn_{preset}.jpg")
    os.makedirs(SKY_OUT_DIR, exist_ok=True)
    u8 = np.clip(np.round(srgb * 255.0), 0, 255).astype(np.uint8)
    Image.fromarray(u8, mode="RGB").save(
        out_jpg, format="JPEG", quality=88, subsampling=0, optimize=True, progressive=False
    )

    # Verification metrics
    chk = np.asarray(Image.open(out_jpg).convert("RGB"), dtype=np.float32) / 255.0
    up = chk[: y_horizon, :, :]
    luma_all = float((0.2126 * chk[:, :, 0] + 0.7152 * chk[:, :, 1] + 0.0722 * chk[:, :, 2]).mean())
    luma_up = float((0.2126 * up[:, :, 0] + 0.7152 * up[:, :, 1] + 0.0722 * up[:, :, 2]).mean())
    up_clip = float(np.mean(np.max(up, axis=2) > 0.98) * 100.0)
    up_cmax = np.max(up, axis=2)
    up_cmin = np.min(up, axis=2)
    up_sat = float(np.mean(np.where(up_cmax > 1e-5, (up_cmax - up_cmin) / np.maximum(up_cmax, 1e-5), 0.0)))
    cloud_cov = float(np.mean(cloud_trans_full[:y_horizon, :] < 0.85) * 100.0)
    wrap_mae = float(np.mean(np.abs(chk[:, 0, :] - chk[:, -1, :])))
    size_kb = os.path.getsize(out_jpg) / 1024.0
    dt = time.time() - t0
    print(
        f"[SKY] Rendered {os.path.basename(out_jpg)} ({width}x{height}, {size_kb:.1f} KB) in {dt:.1f}s | "
        f"luma={luma_all:.3f} up_luma={luma_up:.3f} up_sat={up_sat:.3f} cloud_cov={cloud_cov:.1f}% "
        f"up_clip>0.98={up_clip:.2f}% wrapX={wrap_mae:.4f}",
        flush=True,
    )
    return {
        "path": out_jpg,
        "size_kb": size_kb,
        "mean_luma": luma_all,
        "upper_luma": luma_up,
        "upper_sat": up_sat,
        "cloud_cov_pct": cloud_cov,
        "upper_clipped_pct": up_clip,
        "wrap_mae": wrap_mae,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Render v0.1.7 volumetric tropical cloud skyboxes")
    parser.add_argument("--only", choices=["day", "sunset", "night"], default=None)
    parser.add_argument("--width", type=int, default=2048)
    parser.add_argument("--height", type=int, default=1024)
    args = parser.parse_args()

    base_vol, detail_vol = build_cloud_volumes(seed_base=2017)
    presets = [args.only] if args.only else ["day", "sunset", "night"]
    for p in presets:
        render_preset(p, args.width, args.height, base_vol, detail_vol)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
